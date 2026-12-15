# End of Stream and Reading Fewer Bytes Than Requested

## 1. What is EOF?

EOF (End Of File or End Of Stream) is the state where a stream has no more data to read. In Java, for `InputStream`, a call to `read()` returns:

- A value from `0` to `255` if a byte was read. The result is an integer so that `-1` can be reserved as the end-of-stream signal.
- `-1` if the end of the stream has been reached and no more bytes remain to return.

For `read(byte[] buffer, int offset, int length)`, the result is the actual number of bytes read. If no bytes can be read because EOF was reached, the method returns `-1`. If `length == 0`, the method returns `0` by contract, even if the stream is already at EOF.

EOF is not a byte with value `-1`. A byte with binary value `11111111` is returned as the integer `255`; `-1` is a distinct signal indicating no more data.

## 2. A Single read May Return Fewer Bytes Than Requested

The call:

```java
int count = input.read(buffer, 0, buffer.length);
```

requests up to `buffer.length` bytes and does not guarantee filling the entire buffer. The method may return a positive number smaller than the requested length. This is normal for file streams, network streams, pipes, and data sources that deliver data in chunks.

For example, when requesting 5 bytes, successive reads may return 2, 2, and 1. Only the following read returns `-1` once the source is exhausted.

Therefore, you must never assume a single `read(byte[])` fills the buffer. If you are processing a fixed-length protocol, binary data, or a structure requiring a full count of bytes, you must keep reading until enough bytes are obtained or EOF is confirmed.

## 3. Proper Reading Loop

A common approach is to track the count of bytes received and keep reading into the remaining empty part of the buffer:

```java
byte[] buffer = new byte[expectedLength];
int offset = 0;

while (offset < buffer.length) {
    int count = input.read(buffer, offset, buffer.length - offset);

    if (count == -1) {
        throw new EOFException("Not enough bytes");
    }

    offset += count;
}
```

Under the standard `InputStream` contract, when `length > 0`, a read attempts to read at least one byte, waiting for data, EOF, or an exception. Only the `length == 0` case returns 0 immediately. When working with non-blocking APIs such as `ReadableByteChannel`, the rules differ: a read operation may return 0 when no data is currently available; in that case you must handle readiness waiting via the channel/selector model rather than blindly applying an InputStream loop.

With Java 9 or later, `InputStream.readNBytes` can replace the manual loop when you want to read up to a specific number of bytes.

## 4. readNBytes: Reading Until Full or EOF

Java 9 added two `InputStream.readNBytes` overloads.

### readNBytes(byte[] b, int off, int len)

The method reads at most `len` bytes into the array region starting at `off`. It continues reading until `len` bytes have been read, EOF is encountered, or an I/O error occurs. The return value is the actual number of bytes read.

```java
byte[] buffer = new byte[8];
int count = input.readNBytes(buffer, 0, buffer.length);

if (count < buffer.length) {
    System.out.println("EOF before the buffer was filled");
}
```

If the source only has 5 bytes left, the method returns 5, and the remaining 3 positions in the buffer must not be treated as newly read data. Always use the `count` value to determine the valid portion of the buffer.

### readNBytes(int len)

This overload allocates and returns an array containing at most `len` bytes:

```java
byte[] data = input.readNBytes(8);
System.out.println(data.length);
```

If the stream has fewer than 8 bytes remaining before EOF, the returned array is shorter than 8 bytes. If the stream is already at EOF, the result is an empty array. If `len` is negative, the method throws `IllegalArgumentException`.

Key point: `readNBytes` attempts to read the requested amount, but it cannot invent more data when the source ends. Therefore, it does not throw `EOFException` simply because fewer bytes than requested were read.

### When an Exact Byte Count Is Required

If the data format requires exactly `expectedLength` bytes, check the returned count:

```java
byte[] data = input.readNBytes(expectedLength);

if (data.length != expectedLength) {
    throw new EOFException("Expected " + expectedLength
            + " bytes but received " + data.length);
}
```

Or use `DataInputStream.readFully`, which is designed to fill the buffer or throw `EOFException` if insufficient data is available:

```java
DataInputStream dataInput = new DataInputStream(input);
byte[] data = new byte[expectedLength];
dataInput.readFully(data);
```

Choose the approach that expresses the contract clearly: reading at most N bytes and accepting short data, or requiring an exact size.

## 5. readAllBytes and transferTo

Java 9 also added two utility methods for processing the remaining data of a stream.

### readAllBytes

`readAllBytes()` reads all remaining bytes until EOF and returns an array:

```java
byte[] all = input.readAllBytes();
```

This method is convenient when the source is small and bounded in size. It is not suitable for very large streams or streams without a clear end point because all data must reside in memory; allocating an overly large array can cause `OutOfMemoryError`.

### transferTo

`transferTo(OutputStream out)` reads the remaining bytes from input and writes them directly to output until EOF. The method returns the total number of bytes transferred:

```java
long transferred = input.transferTo(output);
```

This avoids manually allocating a buffer and writing a standard copy loop. It still reads until EOF, so it can wait indefinitely if the source never ends. The method does not close input or output; ownership and stream closing remain with the calling code.

### Quick Comparison

| Method | Result | When the source ends early |
|---|---|---|
| `read(byte[], off, len)` | Byte count of a single read | May return a positive number less than `len`; a later read returns `-1` |
| `readNBytes(b, off, len)` | Byte count read after attempting to fill the target region | Returns a byte count smaller than `len` |
| `readNBytes(len)` | Array of at most `len` bytes | Returns an array shorter than `len` |
| `readAllBytes()` | Array containing all remaining bytes | Returns an array with the remainder, possibly empty |
| `transferTo(out)` | Total number of bytes transferred | Stops at EOF and returns total byte count |

The methods above do not close streams themselves. If the calling method owns the resource, use try-with-resources or an appropriate lifecycle management mechanism.

## 6. available() Is Not a Way to Check EOF

`InputStream.available()` returns an estimate of the number of bytes that can be read (or skipped) without blocking. It does not tell you the total remaining bytes in the stream and is not a reliable way to check for EOF.

Avoid writing:

```java
if (input.available() == 0) {
    // You cannot conclude that EOF has been reached.
}
```

With sockets or waiting data sources, `available() == 0` usually only means no bytes are currently ready to be read without blocking. More data may arrive later.

The proper way to detect EOF is to perform a read operation and check for `-1` (or check the byte count returned by `readNBytes` when expecting a specific amount of data).

## 7. Runnable Example: Partial Reads, EOF, and Java 9 APIs

The program below uses a wrapper that allows at most 2 bytes per `read` call. This makes it easy to observe that a single read can return fewer bytes than requested. `readNBytes`, `readAllBytes`, and `transferTo` are then tested on the same data.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

public class StreamEofDemo {
    private static final class ChunkedInputStream extends FilterInputStream {
        private final int maxChunk;

        ChunkedInputStream(InputStream input, int maxChunk) {
            super(input);
            this.maxChunk = maxChunk;
        }

        @Override
        public int read(byte[] buffer, int offset, int length)
                throws IOException {
            return super.read(buffer, offset, Math.min(length, maxChunk));
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] source = {10, 20, 30, 40, 50};

        try (InputStream input = new ChunkedInputStream(
                new ByteArrayInputStream(source), 2)) {
            byte[] buffer = new byte[5];
            int first = input.read(buffer, 0, buffer.length);
            int second = input.read(buffer, 0, buffer.length);
            int third = input.read(buffer, 0, buffer.length);
            int eof = input.read(buffer, 0, buffer.length);
            System.out.println("read counts = "
                    + first + ", " + second + ", " + third);
            System.out.println("EOF result = " + eof);
        }

        try (InputStream input = new ChunkedInputStream(
                new ByteArrayInputStream(source), 2)) {
            byte[] buffer = new byte[7];
            int count = input.readNBytes(buffer, 0, buffer.length);
            System.out.println("readNBytes count = " + count);
            System.out.println("readNBytes data = "
                    + Arrays.toString(Arrays.copyOf(buffer, count)));
        }

        try (InputStream input = new ByteArrayInputStream(source)) {
            byte[] result = input.readNBytes(7);
            System.out.println("short readNBytes length = " + result.length);
            System.out.println("short readNBytes data = "
                    + Arrays.toString(result));
        }

        try (InputStream input = new ByteArrayInputStream(source)) {
            System.out.println("readAllBytes = "
                    + Arrays.toString(input.readAllBytes()));
        }

        try (InputStream input = new ByteArrayInputStream(source);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            long transferred = input.transferTo(output);
            System.out.println("transferred = " + transferred);
            System.out.println("transferTo data = "
                    + Arrays.toString(output.toByteArray()));
        }
    }
}
```

Save the source code in `StreamEofDemo.java`, compile, and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all StreamEofDemo.java
java StreamEofDemo
```

Output:

```text
read counts = 2, 2, 1
EOF result = -1
readNBytes count = 5
readNBytes data = [10, 20, 30, 40, 50]
short readNBytes length = 5
short readNBytes data = [10, 20, 30, 40, 50]
readAllBytes = [10, 20, 30, 40, 50]
transferred = 5
transferTo data = [10, 20, 30, 40, 50]
```

The first three reads return 2, 2, and 1 bytes. The next call returns `-1`, confirming EOF. `readNBytes` loops reads underneath to collect data until 7 bytes or EOF; since the source only has 5 bytes, it returns 5. `readAllBytes` and `transferTo` both process the remainder up to EOF.

## 8. Reading Text: Distinguishing Bytes and Characters

`InputStream` reads bytes. When the content is text, one character can occupy multiple bytes in a charset such as UTF-8. You must not treat the number of bytes read as the number of characters received.

Use `InputStreamReader` with an explicit charset to decode bytes into characters, then use `Reader` or `BufferedReader` to process text:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

For `Reader`, the value `-1` also signals EOF when reading characters or character arrays. However, the returned count is measured in UTF-16 code units (`char`), not the number of UTF-8 bytes in the original source.

## 9. Common Mistakes

- **Assuming a single read fills the buffer:** corrupts data handling when the source provides only a partial chunk.
- **Treating 0 as EOF:** for `InputStream`, EOF is signaled by `-1` when the requested length is greater than `0`; `0` means a zero-length request under the standard contract.
- **Using available() to infer size or EOF:** this value is only an estimate of bytes readable without blocking.
- **Using readAllBytes for large or infinite streams:** all data must be held in a single array.
- **Forgetting to check the actual byte count from readNBytes:** if an exact length is needed, compare the received count against the expected length.
- **Confusing readNBytes with readFully:** `readNBytes` allows returning a short result at EOF; `DataInputStream.readFully` throws `EOFException` if insufficient data is available.
- **Closing streams too early:** close only after all read operations finish; the Java 9 utility methods do not close streams automatically.
- **Confusing bytes with characters:** use an explicit charset and a Reader for text data.

## 10. Stream Handling Checklist

1. Can the source terminate before supplying enough data?
2. Does the code handle `-1` and check the actual byte count?
3. If a fixed size is needed, are you using a loop, `readNBytes` with a length check, or `readFully`?
4. Is `available()` being misused anywhere?
5. Can the source be very large or never terminate? If so, avoid `readAllBytes` and consider buffered processing.
6. Are streams closed at the place that owns the resources?
7. If reading text, are the charset and byte/character boundaries handled properly?

EOF is the end-of-stream signal, whereas a read returning fewer bytes than requested is normal behavior. Rely on the return value and each API's contract to decide whether to continue reading, accept short data, or report an error for insufficient data.