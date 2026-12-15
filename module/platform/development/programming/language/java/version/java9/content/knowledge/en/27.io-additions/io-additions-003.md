# Transferring Data to an OutputStream with InputStream.transferTo

## Objectives

After this lesson, you can:

- Use \`InputStream.transferTo(OutputStream)\` to transfer all bytes from a source to a destination.
- Understand when the method finishes, the returned \`long\` value, and the position of the source stream after a successful transfer.
- Properly manage the lifecycle of input and output streams.
- Recognize situations that may block or never reach EOF.
- Handle I/O errors and understand that the destination may have received partial data.
- Distinguish direct byte transfer from reading everything into memory or processing text by encoding.

## 1. What is transferTo?

Java 9 added the method \`transferTo(OutputStream out)\` to \`java.io.InputStream\`. The method reads bytes from the current input stream and writes them to the passed-in output stream in the exact order read:

~~~java
long transferred = input.transferTo(output);
~~~

Core contract:

- Transfers data until the input stream signals end of data (EOF).
- Returns the total number of bytes written to the output as a \`long\`.
- When the method returns normally, the input stream is at the end of the stream.
- The method does not close the input stream or the output stream.
- If an I/O error occurs, part of the data may already have been read or written before the exception is thrown.

\`transferTo\` is a byte-transfer operation. It does not decode characters, convert charsets, add newlines, or interpret file contents. This makes it suitable for binary files, images, archives, compressed data, or payloads that must preserve every byte verbatim.

Minimal example:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {

    long bytes = in.transferTo(out);
    System.out.println("Transferred: " + bytes);
}
~~~

Both streams are opened by the code above and closed when exiting the \`try\` block. Closing is the responsibility of the code that owns the resources; \`transferTo\` does not perform it automatically.

## 2. EOF Determines When Transfer Completes

\`transferTo\` does not take a byte-limit parameter. The method keeps reading and writing until \`read\` on the input stream returns \`-1\`, indicating EOF.

This creates an important difference between finite sources and non-terminating sources:

- For a regular file, EOF occurs once the entire file is read, so the operation can complete.
- For a \`ByteArrayInputStream\`, EOF occurs once the byte array is exhausted.
- For a socket or pipe, EOF usually occurs only when the sender closes its write side or the protocol ends the stream.
- For continuous or infinite sources, EOF may never occur; \`transferTo\` may keep blocking or run forever.

If you only want to transfer a specific number of bytes, \`transferTo\` is not a direct bounded API. Use a \`read\`/\`write\` loop with a counter or a byte-limiting wrapper. Do not call \`transferTo\` on a source without an end condition if the application expects the method to return.

## 3. Return Value Is a Byte Count of Type long

Signature:

~~~java
public long transferTo(OutputStream out) throws IOException
~~~

The return value is the total number of bytes written. The \`long\` type allows counting data sizes larger than the limit of \`int\`.

Do not confuse the byte count with:

- The number of characters in text.
- The number of lines.
- The number of \`read\` or \`write\` calls.
- The internal buffer size of the implementation.

If the input stream ends immediately at the start, the method returns \`0\`. If the source has 1,024 bytes and all are written successfully, the returned value is \`1024\`.

For UTF-8 text data, the byte count may differ from the character count. For example, a single Unicode character may be encoded as multiple bytes. \`transferTo\` only counts the bytes it transfers, not characters after decoding.

## 4. Managing the Lifecycle of Both Streams

\`transferTo\` closes neither stream. After a successful transfer, both input and output remain under the management of the code that created or received them.

Use try-with-resources when the current method owns both resources:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {

    long count = in.transferTo(out);
    out.flush();
    System.out.println(count);
}
~~~

A few notes:

- \`flush()\` pushes buffered data in the output stream down to the underlying layer. Call it explicitly if you need to observe data at the destination before closing the stream.
- When exiting try-with-resources, \`close()\` is called on both resources.
- If a stream was passed in by the caller and the caller still needs to use it, do not close it just because \`transferTo\` was called.
- Do not assume the method flushes the output automatically. Flush or close according to the application's requirements.
- If the output is a \`BufferedOutputStream\`, data may remain in the buffer until flushed or closed.

Do not close a stream too early. For example, if the output stream is a socket or a response body, closing it may terminate the connection or response that the caller still needs to use.

## 5. Complete Example: Transferring Bytes and Checking State

Create the file **TransferToDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;

public class TransferToDemo {

    private static final class TrackingInputStream
            extends ByteArrayInputStream {
        private boolean closed;

        TrackingInputStream(byte[] data) {
            super(data);
        }

        @Override
        public void close() {
            closed = true;
        }

        boolean isClosed() {
            return closed;
        }
    }

    private static final class TrackingOutputStream
            extends ByteArrayOutputStream {
        private boolean closed;
        private boolean flushed;

        @Override
        public void close() {
            closed = true;
        }

        @Override
        public void flush() throws IOException {
            flushed = true;
            super.flush();
        }

        boolean isClosed() {
            return closed;
        }

        boolean isFlushed() {
            return flushed;
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] sourceBytes = {0, 1, 2, 127, (byte) 128, (byte) 255};

        TrackingInputStream input =
                new TrackingInputStream(sourceBytes);
        TrackingOutputStream output =
                new TrackingOutputStream();

        long count = input.transferTo(output);
        byte[] copiedBytes = output.toByteArray();

        System.out.println("transferred = " + count);
        System.out.println("bytes equal = "
                + Arrays.equals(sourceBytes, copiedBytes));
        System.out.println("copied = " + Arrays.toString(copiedBytes));
        System.out.println("input at EOF = " + (input.read() == -1));
        System.out.println("input closed = " + input.isClosed());
        System.out.println("output closed = " + output.isClosed());
        System.out.println("output flushed = " + output.isFlushed());

        long emptyCount =
                new ByteArrayInputStream(new byte[0])
                        .transferTo(new ByteArrayOutputStream());
        System.out.println("empty transferred = " + emptyCount);
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out TransferToDemo.java
java -cp out TransferToDemo
~~~

Exact output:

~~~text
transferred = 6
bytes equal = true
copied = [0, 1, 2, 127, -128, -1]
input at EOF = true
input closed = false
output closed = false
output flushed = false
empty transferred = 0
~~~

The example uses byte values including 0 and values greater than 127 to verify that data is preserved at the byte level. Once the transfer finishes, input is at EOF, yet neither stream has been closed. With the default implementation used in this example, output has also not been flushed; code needs to flush or close when buffered data must be pushed to the destination.

## 6. Copying Files with transferTo

When you already have both streams, \`transferTo\` connects reading and writing without requiring a manual buffer loop:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public class FileTransfer {
    public static void main(String[] args) throws Exception {
        Path source = Paths.get("input.bin");
        Path target = Paths.get("output.bin");

        try (InputStream in = Files.newInputStream(source);
             OutputStream out = Files.newOutputStream(target)) {

            long bytes = in.transferTo(out);
            out.flush();
            System.out.println("Copied bytes: " + bytes);
        }
    }
}
~~~

\`Files.newOutputStream(target)\` by default creates the file if it does not exist and truncates an existing target file upon opening. Therefore, make sure the target path is correct and does not collide with the source file. If safer file replacement is needed, you can write to a temporary file and perform an appropriate move after the transfer succeeds.

The example above owns both streams, so it closes them with try-with-resources. If the transfer fails midway, the target file may contain partial data; the application must decide whether to delete the temporary file or retry.

## 7. Handling I/O Errors and Partially Transferred Data

The method declares \`throws IOException\`. Errors can occur when reading the source or writing to the destination:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {

    long count = in.transferTo(out);
    System.out.println("Transferred " + count + " bytes");
} catch (IOException ex) {
    System.err.println("Transfer failed: " + ex.getMessage());
    throw ex;
}
~~~

Never assume that an exception means no data was written. Before the error occurred:

- The input stream may have already read past some bytes.
- The output stream may have already written one or more chunks of data.
- The target file or target connection may be in an incomplete state.
- The method does not return the final byte count if it exits via an exception.

If reliable retry capability is needed, design an explicit protocol: write to a temporary file, verify size or checksum, and only then publish the complete file. For network streams, you need to know whether the protocol supports resume and how offsets are determined.

Close resources in \`finally\` or try-with-resources to release file descriptors, sockets, and related resources on both success and failure.

## 8. transferTo, readAllBytes, and a read/write Loop

| Approach | Suitable when | Points to note |
|---|---|---|
| \`input.transferTo(output)\` | Want to transfer the entire source until EOF | Does not close streams; may block until EOF |
| \`input.readAllBytes()\` then \`output.write(...)\` | Small data, need all bytes in memory | Consumes memory proportional to data size |
| \`read(buffer)\` / \`write(buffer)\` loop | Need a byte limit, progress reporting, cancellation, or per-chunk processing | Must handle EOF, buffer, and errors manually |

Example loop when you only want to transfer up to a certain number of bytes:

~~~java
static long transferAtMost(
        InputStream in, OutputStream out, long limit)
        throws IOException {

    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    byte[] buffer = new byte[8192];
    long total = 0;

    while (total < limit) {
        int requested = (int) Math.min(buffer.length, limit - total);
        int read = in.read(buffer, 0, requested);

        if (read == -1) {
            break;
        }

        out.write(buffer, 0, read);
        total += read;
    }

    return total;
}
~~~

This code stops when it reaches the limit or the source hits EOF. It does not close or flush the streams; the caller still manages resources. For custom streams, adhere to the \`read\` contract and handle I/O exceptions as usual.

## 9. Limitations to Remember

- \`transferTo\` reads until EOF and does not accept a maximum byte count parameter.
- It can block if the source waits for data or does not emit EOF.
- It is not a character-processing API; it performs no charset conversion.
- It does not guarantee a zero-copy strategy or a specific buffer size.
- It does not close the input or output stream automatically.
- Do not assume the output has been flushed when the method returns.
- If an error occurs, data may have been partially transferred.
- For very large sources, it avoids requiring the caller to hold all data in a single array by transferring as a stream; however, a concrete implementation may still use an internal buffer.

## 10. Common Mistakes

### Forgetting to close streams

\`transferTo\` does not close resources. Use try-with-resources if the method owns the streams.

### Thinking the method transfers only one buffer

The method continues until EOF. If you want a partial transfer, use a bounded loop or an appropriate wrapper.

### Calling on a source that never ends

If the source never emits EOF, the call may never return. You need timeouts, a terminating protocol, or an application-level byte limit.

### Assuming destination data has been flushed

The method should not be used in place of \`flush()\`. For buffered output, flush or close at the appropriate time.

### Using readAllBytes for large files

\`readAllBytes\` allocates an array holding the entire content. For large data, streaming transfer is usually more appropriate.

### Treating a failed transfer as leaving the destination untouched

An exception can occur after part of the data has been written. Use a temporary file or a resume mechanism if integrity is required.

### Using a byte API for text that needs encoding conversion

\`transferTo\` copies bytes as-is. If you need to read characters, normalize newlines, or change charsets, use Reader/Writer and specify the charset explicitly.

## 11. Checklist

- [ ] Identified whether the source has an EOF and when EOF occurs.
- [ ] Understood that \`transferTo\` transfers until EOF and returns a \`long\` byte count.
- [ ] Identified which code owns the input and output streams.
- [ ] Closed resources with try-with-resources where appropriate.
- [ ] Flushed output if data needs to be read or observed before closing.
- [ ] Accounted for cases where the source blocks or does not terminate.
- [ ] Accounted for the destination possibly having only partial data written on IOException.
- [ ] Chose \`transferTo\`, \`readAllBytes\`, or a buffer loop based on requirements.
- [ ] Preserved bytes verbatim when handling binary data.
- [ ] Used Reader/Writer when character and encoding processing is needed.
