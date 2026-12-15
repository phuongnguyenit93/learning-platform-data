# FileChannel Offset, Length, and Ownership

When working with large files, downloaded files, or binary data, an application often needs to read or write only a specific byte region rather than loading the entire file into memory. FileChannel provides I/O operations by absolute position, allowing you to specify a starting offset and process the required number of bytes. To use the API correctly, you must distinguish the position within the file from the state of a ByteBuffer, handle cases where I/O does not complete in a single call, and clearly define which component is responsible for closing the channel.

FileChannel is a stable NIO API available since Java 1.4 and continues to be supported in JDK 26. It is not a new Java 26 feature, nor is it preview or incubator. It can be used directly in Java 26 projects without preview flags.

## 1. Position and Length Model

FileChannel treats a file as a sequence of bytes. In positional read/write and transfer operations, positions and data counts are measured in bytes, not characters, lines, or Java elements. There is one easy-to-confuse exception: the overloads read(ByteBuffer[] dsts, int offset, int length) and write(ByteBuffer[] srcs, int offset, int length) use offset as the starting index in the buffer array and length as the maximum number of buffers to process; those two parameters are not file byte offsets or byte lengths.

- **Offset** is the starting byte position measured from the beginning of the file.
- **Length** is the number of bytes to process starting from offset.
- **End offset** is the position immediately following the data region, typically calculated as offset + length.
- **Channel position** is the current cursor of the FileChannel, used by read/write operations that do not pass an explicit position.
- **ByteBuffer position/limit** defines the region of data currently available to read from or write to in the buffer.

A file region is commonly expressed as a half-open interval:

~~~text
[offset, offset + length)
~~~

For example, offset 100 and length 20 means processing bytes at positions 100 through 119. The byte at position 120 lies outside that region.

| Concept | Unit | Role |
|---|---|---|
| File offset | Bytes, long type | Starting position in the file |
| Length/count | Bytes, typically long or int depending on API | Maximum number of bytes to process |
| FileChannel.position() | Bytes | Current position of the channel |
| ByteBuffer.position() | Byte elements in buffer | Next read/write position in the buffer |
| ByteBuffer.limit() | Byte elements in buffer | End boundary of the readable/writable region |
| ByteBuffer.remaining() | Bytes | Number of bytes remaining between position and limit |

Do not equate the file offset with the ByteBuffer position. For instance, the file offset might be 4,000,000 while ByteBuffer.position() is 0. The two values belong to two different position spaces.

## 2. Two Groups of Read and Write Operations

FileChannel provides two primary styles of operations.

### 2.1. Relative I/O: Using the Current Channel Position

~~~java
int bytesRead = channel.read(buffer);
int bytesWritten = channel.write(buffer);
~~~

These operations start at channel.position(). After reading or writing, the channel position advances by the actual number of bytes processed.

You can set the position with:

~~~java
channel.position(1024);
~~~

Afterward, the next read or write begins at byte 1024. This suits sequential processing or random access when a single thread controls the channel position.

### 2.2. Positional I/O: Passing the Offset Directly

~~~java
int bytesRead = channel.read(buffer, fileOffset);
int bytesWritten = channel.write(buffer, fileOffset);
~~~

These two methods start at fileOffset and do not modify channel.position(). This is the right choice when reading or writing a specific file region without disturbing the current sequential position.

Example:

~~~java
long originalPosition = channel.position();

ByteBuffer header = ByteBuffer.allocate(16);
int count = channel.read(header, 0);

System.out.println("Bytes read: " + count);
System.out.println("Channel position: " + channel.position());
System.out.println("Unchanged: " + (channel.position() == originalPosition));
~~~

If the channel is at position 500, reading at offset 0 still does not move the channel to position 16. Positional operations neither use nor update the channel position.

### 2.3. Do Not Confuse Scattering and Gathering I/O Offset/Length

FileChannel also has overloads accepting a ByteBuffer array:

~~~java
long count = channel.read(buffers, 1, 2);
long written = channel.write(buffers, 1, 2);
~~~

Here offset = 1 is the starting buffer index in the array, and length = 2 is the maximum number of buffers to process. These operations use the current channel.position() and advance it by the total bytes actually read or written. They do not specify a byte position in the file. This offset/length convention differs from read(buffer, fileOffset) and write(buffer, fileOffset).

### 2.4. Which Style Should You Choose?

| Scenario | Suitable Approach |
|---|---|
| Reading a file from start to end | Relative read/write |
| Reading a header at a fixed offset | Positional read |
| Updating a byte region without altering the sequential position | Positional write |
| Multiple tasks reading different regions of the same file | Positional I/O |
| Copying a file segment to another channel | transferTo or transferFrom |
| Processing a file sequentially in one thread | Relative I/O or positional I/O with self-managed offset |

FileChannel is safe for use by multiple threads, though operations that depend on the channel position or modify file size are coordinated so they do not run concurrently in conflicting ways. Operations taking an explicit offset may proceed concurrently depending on the implementation. Even so, if multiple tasks write to overlapping byte ranges, the application must still design its own coordination rules.

## 3. ByteBuffer Position, Limit, and Flip

A common mistake is confusing the position inside the buffer with the position inside the file. ByteBuffer maintains its own state:

- capacity: the maximum capacity of the buffer.
- position: the index used by the next get/put operation.
- limit: the boundary beyond which get/put operations cannot go.
- remaining: limit minus position.

When putting data into a buffer to write to a file, the buffer is typically in write mode. After putting data, call flip() to switch to reading data from the buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] { 10, 20, 30, 40 });

System.out.println(buffer.position()); // 4
System.out.println(buffer.limit());    // 8

buffer.flip();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 4
System.out.println(buffer.remaining()); // 4
~~~

When FileChannel writes a buffer, it reads bytes from buffer.position() up to buffer.limit(). After each write, buffer.position() advances by the number of bytes actually written.

When FileChannel reads into a buffer, it writes bytes starting at buffer.position() and advances position. After reading finishes, call flip() to read the received data:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(32);

int count = channel.read(buffer, 0);

buffer.flip();
while (buffer.hasRemaining()) {
    System.out.print(buffer.get() + " ");
}
~~~

If you need to reuse the buffer for a subsequent read, clear() resets position to 0 and limit to capacity. clear() does not erase data in memory; it only resets the buffer state.

## 4. Practicing Writing and Reading a Byte Region by Offset

Create a file named FileChannelRangeDemo.java. The example below writes a prefix and UTF-8 content to a file, then reads back the exact byte region of the content.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FileChannelRangeDemo {

    static void writeFully(
            FileChannel channel,
            long offset,
            ByteBuffer source
    ) throws IOException {
        if (offset < 0) {
            throw new IllegalArgumentException("offset must be non-negative");
        }

        Math.addExact(offset, (long) source.remaining());

        long filePosition = offset;

        while (source.hasRemaining()) {
            int written = channel.write(source, filePosition);

            if (written == 0) {
                Thread.onSpinWait();
                continue;
            }

            filePosition += written;
        }
    }

    static ByteBuffer readExactly(
            FileChannel channel,
            long offset,
            int length
    ) throws IOException {
        if (offset < 0 || length < 0) {
            throw new IllegalArgumentException("offset and length must be non-negative");
        }

        if (length == 0) {
            return ByteBuffer.allocate(0);
        }

        long end = Math.addExact(offset, (long) length);
        if (end > channel.size()) {
            throw new EOFException("Requested range exceeds current file size");
        }

        ByteBuffer destination = ByteBuffer.allocate(length);
        long filePosition = offset;

        while (destination.hasRemaining()) {
            int read = channel.read(destination, filePosition);

            if (read < 0) {
                throw new EOFException("File ended before the requested range was read");
            }

            if (read == 0) {
                Thread.onSpinWait();
                continue;
            }

            filePosition += read;
        }

        destination.flip();
        return destination;
    }

    public static void main(String[] args) throws IOException {
        Path path = Path.of("range-demo.bin");

        byte[] prefix = "HEADER|".getBytes(StandardCharsets.UTF_8);
        byte[] message = "Xin chào Java 26".getBytes(StandardCharsets.UTF_8);

        long messageOffset = prefix.length;
        int messageLength = message.length;

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING
        )) {
            writeFully(channel, 0, ByteBuffer.wrap(prefix));
            writeFully(
                channel,
                messageOffset,
                ByteBuffer.wrap(message)
            );

            System.out.println("File size: " + channel.size());
            System.out.println("Channel position: " + channel.position());

            ByteBuffer result = readExactly(
                channel,
                messageOffset,
                messageLength
            );

            byte[] bytes = new byte[result.remaining()];
            result.get(bytes);

            System.out.println(
                new String(bytes, StandardCharsets.UTF_8)
            );
        }
    }
}
~~~

Compile and run:

~~~sh
javac FileChannelRangeDemo.java
java FileChannelRangeDemo
~~~

Expected output:

~~~text
File size: 24
Channel position: 0
Xin chào Java 26
~~~

The file length in this example is measured in UTF-8 bytes. Vietnamese strings contain characters that can occupy multiple bytes, so do not use String.length() to compute file offsets or lengths. Convert the string to a byte[] using a specific charset and take the byte array's length.

The helpers in this example have two responsibilities:

- writeFully keeps writing until the ByteBuffer has no remaining data. The file offset advances by the actual number of bytes written.
- readExactly keeps reading until the requested number of bytes is received. If the file is shorter than the requested region, the helper throws EOFException instead of silently returning incomplete data.

FileChannel is a blocking channel. With data remaining in the buffer, a single call may still process fewer bytes than requested; thus looping on hasRemaining is necessary. Handling a 0 return avoids assuming every call makes forward progress in a single invocation.

## 5. Offset and Length with UTF-8 Data

FileChannel offsets and lengths are always byte offsets. They do not represent character indices in a String.

Example:

~~~java
String text = "AéViệt";
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length());
System.out.println(utf8.length);
~~~

The two values differ because non-ASCII characters are typically encoded as multiple bytes in UTF-8. An application reading a text segment from a file must know the encoding and encoding boundaries. Never arbitrarily slice bytes in the middle of a multi-byte sequence and decode it as a standalone string.

For structured text files, byte offsets should come from the file format or from the encoding process itself. If you only want to read by lines or characters, higher-level APIs like Files.newBufferedReader are more appropriate; FileChannel is useful when the format or performance requirements demand byte-level access.

## 6. Reading the Exact Length and Handling EOF

A single read call does not guarantee that the buffer will be filled. The return value must be checked:

| Return Value | Meaning |
|---|---|
| Positive number | Actual number of bytes read |
| 0 | No bytes were read in that call |
| -1 | End of file reached for the read position |

With positional reads, if the offset is greater than or equal to the file size, the method returns -1. If fewer bytes remain than the desired length, the call may return only the remaining bytes.

There are two common read policies:

- **Read at most length bytes**: read up to length bytes, accepting a shorter result when EOF is reached.
- **Read exactly length bytes**: require the full byte count; if EOF occurs before enough data is read, report an error.

The readExactly helper above implements the second policy. When reading a file that might be modified concurrently by another process, checking size upfront is only an early check; the loop must still handle EOF because the file size can change afterward.

For buffers larger than the int limit or gigabyte-scale files, do not allocate one giant ByteBuffer just to read a region. Split the work into appropriately sized chunks, track the current offset, and loop until the full length is processed or EOF is reached.

## 7. Writing by Offset and Updating Files

Positional writes start from the specified offset and do not change channel.position(). The file size grows if writing past EOF.

~~~java
ByteBuffer update = ByteBuffer.wrap(
    "READY".getBytes(StandardCharsets.UTF_8)
);

writeFully(channel, 128, update);
~~~

If the current file is shorter than 128 bytes, the write operation can extend the file. According to the specification, bytes between the old EOF and the new write position have unspecified values; do not rely on them to store meaningful data. If you need padding with defined contents, explicitly write those bytes.

Several important rules:

- Do not use a negative offset.
- Check offset + length addition for integer overflow.
- Verify file open permissions: READ for reading, WRITE for writing.
- Loop to write the full buffer when all data must be written.
- Avoid APPEND when writing by offset. When a channel is in append mode, positional write behavior is unspecified by the specification.
- Use TRUNCATE_EXISTING only when you genuinely want to discard existing contents upon opening the file.

truncate(newSize) shrinks the file only when newSize is less than the current size. If newSize is greater than or equal to the file size, the file is not extended. If the channel position is greater than newSize after truncation, the position is moved back to newSize.

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE
)) {
    long oldSize = channel.size();
    channel.truncate(1024);
    System.out.println("Old size: " + oldSize);
    System.out.println("New size: " + channel.size());
}
~~~

truncate discards data at the end of the file. Do not call it in an update flow without clearly establishing the new size and its consequences.

## 8. Copying a File Region with transferTo

When transferring a byte region from a FileChannel to another WritableByteChannel, transferTo can leverage operating system and filesystem optimizations.

~~~java
long transferred = source.transferTo(
    sourceOffset,
    requestedLength,
    target
);
~~~

Parameters:

- sourceOffset: starting offset in the source file.
- requestedLength: maximum number of bytes to transfer.
- target: destination channel opened for writing.

transferTo does not modify the source's channel position. The method may transfer fewer bytes than requestedLength or return 0, depending on channel state and platform. Therefore, when you need to transfer an entire region, loop and update both the offset and remaining byte count:

~~~java
static long transferFully(
        FileChannel source,
        long offset,
        long length,
        java.nio.channels.WritableByteChannel target
) throws IOException {
    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException("offset and length must be non-negative");
    }

    Math.addExact(offset, length);

    long position = offset;
    long remaining = length;
    long total = 0;

    while (remaining > 0) {
        long count = source.transferTo(position, remaining, target);

        if (count == 0) {
            break;
        }

        position += count;
        remaining -= count;
        total += count;
    }

    return total;
}
~~~

The method returns the actual number of bytes transferred. If the result is less than length, the caller must determine why: EOF on the source, target not accepting more data, or platform I/O conditions. Never assume transferTo always transfers all data in a single call.

## 9. Ownership and Closing FileChannel

FileChannel is a system resource, so a single place must be responsible for closing it. The standard pattern is for the component that opens the channel to own its lifecycle and use try-with-resources:

~~~java
Path path = Path.of("data.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ
)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    int count = channel.read(buffer, 0);
    System.out.println("Read: " + count);
}
~~~

Upon leaving the try block, the channel is closed even if an exception occurs. Do not rely on garbage collection to release file descriptors; GC timing is nondeterministic and is not a resource management mechanism.

### 9.1. Owner and Borrower Convention

A maintainable convention in a codebase:

- **Owner** is the component that calls FileChannel.open and is responsible for closing the channel.
- **Borrower** is a function receiving a FileChannel from outside to do work; that function must not close the channel unless the API contract explicitly states ownership is transferred.
- When the owner passes the channel to multiple functions, those functions operate only while the channel remains open.
- Do not retain a reference to the channel for use after the owner has exited try-with-resources.

Example of a function that only borrows the channel:

~~~java
static long readHeader(
        FileChannel channel,
        ByteBuffer header
) throws IOException {
    return channel.read(header, 0);
}
~~~

This function does not close the channel. The caller retains ownership and manages the lifecycle:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ
)) {
    ByteBuffer header = ByteBuffer.allocate(16);
    readHeader(channel, header);
}
~~~

Java does not have an ownership type system that lets the compiler prevent every accidental resource close. Therefore, API conventions and try-with-resources scopes must be designed clearly.

### 9.2. Stream Wrappers Can Also Close the Channel

Channels.newInputStream(channel) and Channels.newOutputStream(channel) create streams backed by a channel. Closing the wrapper stream also closes the underlying channel.

~~~java
FileChannel channel = FileChannel.open(
    path,
    StandardOpenOption.READ
);

try (var input = java.nio.channels.Channels.newInputStream(channel)) {
    input.transferTo(System.out);
}

// The channel was closed along with the input stream.
System.out.println(channel.isOpen()); // false
~~~

Do not place both the wrapper and the channel in two independent try-with-resources blocks unless ownership is clearly designed. Closing the wrapper closes the channel; closing the channel a second time is normally harmless, yet two independent owners make code harder to understand and risk closing the resource prematurely.

When converting between byte channels and streams, clarify which wrapper is responsible for closing the channel. Read the Javadoc of the corresponding Channels method because each adapter's closing behavior is explicitly documented.

### 9.3. Channels Obtained from Streams or RandomAccessFile

A FileChannel can be obtained from FileInputStream, FileOutputStream, or RandomAccessFile via getChannel(). In that case, the channel and the source object share file state. Position or content changes through one side are reflected on the other; closing the channel also closes the source object.

For new code, it is usually better to open directly with FileChannel.open(Path, OpenOption...) so file open permissions and resource lifecycles are explicit. Use getChannel() only when integrating with an existing stream or RandomAccessFile managed under an established contract.

## 10. Using FileChannel After Downloading a File with HttpClient

In an HTTP Client application, BodyHandlers.ofFile(Path) can write the response body directly to a file. Once the request completes successfully, you can open a FileChannel to read a header or a specific byte region without loading the entire file into heap memory.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;

public class DownloadAndInspect {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://example.com/archive.bin");
        Path destination = Path.of("archive.bin");

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofMinutes(2))
            .GET()
            .build();

        HttpResponse<Path> response;

        try (HttpClient client = HttpClient.newHttpClient()) {
            response = client.send(
                request,
                HttpResponse.BodyHandlers.ofFile(destination)
            );
        }

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Unexpected HTTP status: " + response.statusCode()
            );
        }

        try (FileChannel channel = FileChannel.open(
                response.body(),
                StandardOpenOption.READ
        )) {
            ByteBuffer header = ByteBuffer.allocate(32);
            int count = channel.read(header, 0);

            System.out.println("Downloaded bytes: " + channel.size());
            System.out.println("Header bytes read: " + count);
        }
    }
}
~~~

BodyHandlers.ofFile manages writing the response body according to the HTTP Client's mechanics. Open the FileChannel only after the response completes to read the downloaded file. For safe downloads in production environments, add status validation, size limits, temporary file handling, and target file replacement according to application policy.

This example does not assume HTTP/3. The HTTP Client may use whichever HTTP version is negotiated or selected by configuration. Using FileChannel to read a downloaded file is independent of the HTTP protocol that transported the response.

## 11. Concurrency and Consistency

FileChannel is safe for concurrent use by multiple threads, but you must distinguish object-level thread safety from the correctness of data operations.

- Relative read/write operations share the channel position. If multiple threads move the position or perform relative I/O concurrently, the operation order may not match application logic.
- Positional read/write operations do not alter the channel position, making them better suited when tasks operate on independent byte regions.
- Two positional writes to the same region can still overwrite each other's data; partition work or synchronize at the application layer.
- A FileChannel can be closed from another thread. Pending I/O may terminate with an exception related to channel closure or interruption.
- FileChannel locks lock file regions to coordinate with other processes; do not use them as a locking mechanism between threads within the same JVM.

If multiple threads write to non-overlapping offsets, positional I/O avoids contention over the channel position. However, if they also update metadata or file size together, the application still needs to control ordering and atomicity according to data requirements.

## 12. Common Errors and How to Fix Them

| Symptom | Cause | Resolution |
|---|---|---|
| Reading the wrong data region | Using ByteBuffer.position as the file offset | Pass a separate file offset to positional read/write |
| Buffer writes empty data to file | Forgot to put data or buffer is already at the end position | Check remaining and buffer state before writing |
| Reading buffer yields no data | Forgot flip after reading from the channel | Call flip before getting data |
| Only part of the buffer is written | A single write does not guarantee writing everything | Loop until source.hasRemaining() is false |
| Read returns fewer bytes than length | EOF reached before enough bytes or file changed | Choose read-at-most or read-exactly policy and check the result |
| Vietnamese text becomes corrupted | Computing offsets by character count instead of UTF-8 bytes | Compute offset/length from byte[] encoded with the same charset |
| Channel position changes unexpectedly | Using relative I/O where positional I/O is needed | Use read(buffer, offset) or write(buffer, offset) |
| ClosedChannelException | Using the channel after the owner or wrapper closed it | Review try-with-resources scopes and ownership conventions |
| Writing to end of file instead of offset | Channel opened in append mode | Do not combine APPEND with positional writes |
| End of file lost | Using TRUNCATE_EXISTING or truncating to the wrong size | Check open options and size before writing |
| File transfer transfers fewer bytes | transferTo may transfer less than count | Loop, update position/remaining, and check for EOF |
| Multiple threads overwrite each other | Write ranges overlap or shared state is uncoordinated | Partition offsets or synchronize at the application layer |

## 13. Pre-Production Checklist for FileChannel

- [ ] Both offset and length are understood as byte counts.
- [ ] Decided between relative I/O and positional I/O.
- [ ] File offset is not confused with ByteBuffer.position().
- [ ] Buffer is flipped before reading received data.
- [ ] Loops handle partial reads/writes and EOF.
- [ ] Addition of offset + length is checked for overflow when inputs come from external sources.
- [ ] Charset is explicitly specified when handling text.
- [ ] Open options grant only necessary permissions and do not accidentally truncate or append.
- [ ] One clear owner is responsible for closing FileChannel.
- [ ] Wrapper streams are treated as capable of closing the underlying channel.
- [ ] Concurrent operations do not unintentionally overwrite overlapping data regions.
- [ ] For transferTo/transferFrom, partial transfers are handled.
- [ ] The project uses the stable FileChannel API without enabling preview or incubator features.

## References

- [Java SE 26 FileChannel API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html): file position, positional I/O, size, truncate, transfer, concurrency, and stream relationships.
- [Java SE 26 ByteBuffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): capacity, position, limit, remaining, flip, and buffer state.
- [Java SE 26 Channels API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Channels.html): converting between channels and streams, including resource-closing rules.
- [Java SE 26 StandardOpenOption API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardOpenOption.html): file open options.
- [Java SE 26 HttpResponse.BodyHandlers API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): writing response bodies to files with the HTTP Client.
