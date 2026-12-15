# Reading Up to N Bytes into a Buffer with `InputStream.readNBytes(byte[], int, int)`

`InputStream.readNBytes(byte[], int, int)` reads up to the requested number of bytes from a stream and writes them directly into a region of a `byte` array provided by the program. The method returns the actual number of bytes read, so the caller knows exactly which part of the buffer contains new data.

This method was added in Java 9 and remains a current API. It is suitable when a buffer already exists, when you need to limit the number of bytes read, or when you want to avoid allocating a new array for every read. The key point is that the method attempts to fill the requested region; if it hits EOF before enough bytes are read, it returns the number of bytes it was able to read.

## 1. Signature and Parameter Meanings

Method signature:

```java
public int readNBytes(byte[] b, int off, int len) throws IOException
```

| Parameter | Meaning |
| --- | --- |
| `b` | Destination array receiving the byte data |
| `off` | Starting index for writing in the array |
| `len` | Maximum number of bytes to read and write |

The return value is the actual number of bytes written into the array, in the range from `0` to `len`. The writable region is the half-open interval `[off, off + len)`. The method does not write outside this region and does not clear the remaining elements of the array.

For example, with `off = 2` and `len = 4`, data can only be written at indices 2, 3, 4, and 5. If only 3 bytes are read before EOF, the method returns `3`; the caller should only process indices 2 through 4.

## 2. Reading Mechanism and EOF Handling

When `len` is greater than 0, the method blocks until one of the following conditions occurs:

- `len` bytes have been read.
- End of stream (EOF) is detected.
- An I/O error occurs and an `IOException` is thrown.

This differs from a single call to `read(byte[], off, len)`: `read` may return fewer than `len` bytes even when the stream has not ended. `readNBytes` keeps reading to fill the requested region as long as data remains, until the byte count is reached or EOF is encountered.

For example, if 8 bytes are requested but the stream only has 5 bytes left, `readNBytes` writes 5 bytes and returns `5`. It does not throw `EOFException` merely because fewer than 8 bytes were available. If the stream is already at EOF before reading begins, the result is `0`.

When `len == 0`, no bytes are read and the method returns `0`. This case does not need to wait for data from the stream.

## 3. Using an Offset to Write into Part of a Buffer

The following example uses an array initialized with sentinel values `-1`. Data is read starting at index 1, while the rest outside the write region remains unchanged:

```java
byte[] buffer = {-1, -1, -1, -1, -1};
try (InputStream input = new ByteArrayInputStream(new byte[] {10, 20, 30})) {
    int count = input.readNBytes(buffer, 1, 4);
    System.out.println("Bytes read: " + count);
    System.out.println("Buffer: " + Arrays.toString(buffer));
}
```

The stream only has 3 bytes, while the call requests at most 4 bytes. Output:

```text
Bytes read: 3
Buffer: [-1, 10, 20, 30, -1]
```

The `-1` values at indices 0 and 4 are untouched. Only the three positions starting at `off = 1` receive data. In Java, `byte` is a signed integer type; negative values when displayed by `Arrays.toString()` still represent bytes with the same bit pattern.

## 4. Reading Up To N Does Not Mean Reading Exactly N

`readNBytes` is designed to read *at most* the requested number of bytes. If the stream ends early, the returned byte count is less than `len`. The caller must always check the result when the business logic requires the full amount of data.

For example, when reading a fixed-length 4-byte header:

```java
byte[] header = new byte[4];
int count = input.readNBytes(header, 0, header.length);
if (count != header.length) {
    throw new EOFException("Header has fewer than 4 bytes");
}
```

You must not assume the entire `header` was written just because the call returned normally. If only 2 bytes were read, the remaining two bytes may still hold old values in the array. Only the range `[off, off + count)` is guaranteed to contain new data from that call.

You can encapsulate the exact-read rule into a helper:

```java
static void readExactly(InputStream input, byte[] buffer,
                        int offset, int length) throws IOException {
    int count = input.readNBytes(buffer, offset, length);
    if (count != length) {
        throw new EOFException(
                "Expected " + length + " bytes, got " + count
        );
    }
}
```

This helper turns early EOF into an explicit error as required by the application. `readNBytes` itself preserves its contract of reading up to N bytes and returning the actual count.

## 5. Complete Java Example

The following program demonstrates reading at an offset, EOF before enough bytes, a zero-length request, reading exact data, and rejecting an invalid index range.

Create the file `ReadNBytesBufferDemo.java`:

```java
import java.io.ByteArrayInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

public class ReadNBytesBufferDemo {
    private static void readExactly(InputStream input, byte[] buffer,
                                    int offset, int length) throws IOException {
        int count = input.readNBytes(buffer, offset, length);
        if (count != length) {
            throw new EOFException("Expected " + length + " bytes, got " + count);
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] buffer = {-1, -1, -1, -1, -1};
        try (InputStream input = new ByteArrayInputStream(new byte[] {10, 20, 30})) {
            int count = input.readNBytes(buffer, 1, 4);
            System.out.println("Bytes read: " + count);
            System.out.println("Buffer: " + Arrays.toString(buffer));
            System.out.println("Bytes after EOF: " + input.readNBytes(buffer, 0, 2));
            System.out.println("Zero-length read: " + input.readNBytes(buffer, buffer.length, 0));
        }

        byte[] exact = new byte[5];
        try (InputStream input = new ByteArrayInputStream(new byte[] {1, 2, 3, 4, 5})) {
            readExactly(input, exact, 0, exact.length);
            System.out.println("Exact buffer: " + Arrays.toString(exact));
        }

        try (InputStream input = new ByteArrayInputStream(new byte[] {1, 2})) {
            try {
                readExactly(input, new byte[3], 0, 3);
            } catch (EOFException ex) {
                System.out.println("Short input rejected");
            }
        }

        try (InputStream input = new ByteArrayInputStream(new byte[] {1})) {
            try {
                input.readNBytes(buffer, -1, 1);
            } catch (IndexOutOfBoundsException ex) {
                System.out.println("Invalid range rejected");
            }
        }
    }
}
```

Compile with JDK 9 or later:

```bash
javac --release 9 -Xlint:all ReadNBytesBufferDemo.java
java ReadNBytesBufferDemo
```

Stdout output:

```text
Bytes read: 3
Buffer: [-1, 10, 20, 30, -1]
Bytes after EOF: 0
Zero-length read: 0
Exact buffer: [1, 2, 3, 4, 5]
Short input rejected
Invalid range rejected
```

`ByteArrayInputStream` keeps the example deterministic and independent of files or the network. With a file, socket, or another I/O source, wait time and the likelihood of an `IOException` depend on the actual source.

## 6. Parameter Validation and Exceptions

- If `b` is `null`, the method throws `NullPointerException`.
- If `off` is negative, `len` is negative, or the range `[off, off + len)` exceeds the array length, the method throws `IndexOutOfBoundsException`.
- If an error occurs during reading, the method may throw `IOException`.
- If `len == 0` and the index range is valid, the method returns `0` without reading data.

Do not compute `off + len` and check it with a single naive comparison if the addition could overflow an integer. The API contract validates the index range; when writing your own validation, you can use `Objects.checkFromIndexSize(off, len, b.length)` from Java 9 to enforce the same rule.

If an `IOException` occurs after some data has been read, the stream may have advanced and the buffer may have been partially modified. Do not assume a failed operation restores the previous read position or array contents.

## 7. Comparison with Other Read Methods

| Method | Result | When suitable |
| --- | --- | --- |
| `read(byte[], off, len)` | Byte count of a single read; may be less than `len` | Reading step by step and managing the loop yourself |
| `readNBytes(byte[], off, len)` | Actual byte count read into an existing array region, attempting to read `len` or until EOF | Bounded read into a pre-allocated buffer |
| `readNBytes(len)` | New array containing up to `len` bytes | Wanting a new array with the read data |
| `readAllBytes()` | New array containing all remaining bytes until EOF | Finite source small enough to hold in memory |

`readNBytes(byte[], off, len)` does not allocate a new result array, but the caller must manage the buffer and the valid byte count. `readNBytes(len)` is more convenient when you want a separate array, while `readAllBytes()` can consume a lot of memory if the source is large or has no clear bound.

The method does not close the stream. The caller manages the lifecycle of the `InputStream`, typically with try-with-resources when the caller owns that stream. It also does not set a timeout; for sockets, configure a timeout on the socket or corresponding source if you need to bound waiting time.

## 8. Notes When Reading Binary Data

**Always use the returned byte count.** When reusing a buffer, do not process the entire array if the read returned only a partial count. For example, with `off = 4` and `count = 3`, only the three bytes at indices 4 through 6 belong to the new data.

**Do not confuse bytes with characters.** `readNBytes` reads raw bytes. If the data is UTF-8 text, it must be decoded with the appropriate charset; a byte limit may split a multi-byte character in the middle, so you must not assume each byte corresponds to one character.

**Do not treat early EOF as complete data.** For formats with fixed-length fields or length prefixes, check `count` before parsing headers or payloads. If an exact number of bytes is required, turn early EOF into `EOFException` as in the helper above.

**Consider the requested size.** `readNBytes` writes into an existing array so it does not allocate an array of size `len` itself, but the destination region must still be valid and large enough. If `len` comes from external input, validate business limits before reading to avoid waiting too long or processing unintended amounts of data.

`InputStream.readNBytes(byte[], int, int)` is the current choice since Java 9 for bounded reads into a buffer region. Use the return value as the valid data boundary, check for EOF when exact bytes are required, and let the caller manage stream closing and I/O source timeouts.