# Reading Until EOF Before Reaching Requested Bytes (Byte Stream — Java 11+)

## 1. The Problem: Requesting N Bytes When the Source Ends Early

When reading data from an `InputStream`, an application may **want to receive a specific number of bytes**, such as an 8-byte binary record, a 12-byte header, or a payload whose length was announced by a protocol. However, the source may end (**EOF — End Of File/Stream**) before providing all of those bytes.

For example, the stream contains only three ASCII bytes corresponding to `ABC`, while the program asks to read **5 bytes**. The right way to handle this depends on the data contract:

- **Read at most 5 bytes, accepting shorter remaining data:** receive the three bytes `A`, `B`, `C` and finish normally. `InputStream.readNBytes(5)` returns an array **of length 3**, without padding with 0 bytes to reach 5.
- **Require exactly 5 bytes:** a data field is missing; the program must detect the missing-data error, for instance by throwing `EOFException` when the result is shorter than expected or by using `DataInputStream.readFully(...)`.
- **Total byte count unknown upfront:** read chunks in a loop until the EOF signal is received, or use a read-all API when the data is small enough and properly bounded.

This is fundamental behavior for Java byte streams in use today. **EOF is not automatically an error**: EOF is the stream-termination condition. It becomes a business/protocol error when the data format **promises N bytes** and the source ends prematurely.

## 2. Different EOF Signals Across Methods

Common APIs in `java.io.InputStream` signal end-of-stream differently:

| Method | Result on EOF | What to understand |
| --- | --- | --- |
| `int read()` | Returns `-1` if no bytes remain before reading | If a byte exists, returns `0..255`; a byte of value 0 is not EOF |
| `int read(byte[] b)` | For a non-empty array, returns `-1` when no bytes can be read due to EOF | Can return **fewer bytes than `b.length`** even if stream is not at EOF |
| `int read(byte[] b, int off, int len)` | For `len > 0`, returns `-1` at EOF when zero bytes were read | A single call is not guaranteed to fill `len` bytes |
| `byte[] readNBytes(int len)` | Returns an array with **length less than `len`** if EOF occurs early; can be length `0` | Available since **Java 11**; reads until `len` bytes, EOF, or I/O error |
| `int readNBytes(byte[] b, int off, int len)` | Returns actual bytes read `0..len`; at EOF returns `0` if `len > 0` and no bytes remain | Available since **Java 9**, still used in Java 11+ |
| `void DataInputStream.readFully(byte[] b)` | Throws `EOFException` when insufficient bytes exist to fill the entire array | Appropriate when exact byte count is mandatory |
| `void DataInputStream.readFully(byte[] b, int off, int len)` | Throws `EOFException` if bytes run out before filling `len` bytes | Useful for fixed-length binary records |

**Core distinction:** a single `read(byte[], ...)` returning **fewer bytes than requested** is not enough to conclude EOF, because `read` is allowed to return early after receiving some bytes. Conversely, by `readNBytes(...)`'s contract, it waits until the requested amount is read, EOF is reached, or an exception is thrown; if it **returns fewer bytes than requested without throwing an exception**, the normal read case is that EOF has been reached.

**The `len == 0` case:** `readNBytes(0)` returns an empty array; `readNBytes(b, off, 0)` returns `0` without reading. Thus, a value of `0` does not prove EOF when 0 bytes were requested.

## 3. `readNBytes(int len)`: Receiving Only Available Bytes

Syntax:

```java
byte[] actual = input.readNBytes(expectedLength);
```

Characteristics:

1. `input` is an unclosed `InputStream`; `expectedLength` must be non-negative.
2. The method tries to read **at most `expectedLength` bytes**, waiting until fulfilled, EOF, or I/O error.
3. The returned array has length **equal to the bytes actually received**; on early EOF, the array is **shorter than requested**, with no padding.
4. If the stream is already at EOF and `expectedLength > 0`, returns an empty array `byte[0]`.
5. If all `expectedLength` bytes are read, the array has that exact length, but **this does not guarantee no bytes remain afterward**: more data may still be in the stream.
6. The method **does not automatically close** `InputStream` and may throw `IOException` or `OutOfMemoryError` on large allocation requests.

Compact example:

```java
byte[] source = {65, 66, 67}; // ASCII: A, B, C
try (java.io.InputStream in = new java.io.ByteArrayInputStream(source)) {
    byte[] data = in.readNBytes(5);
    System.out.println(java.util.Arrays.toString(data)); // [65, 66, 67]
    System.out.println(data.length);                      // 3
}
```

Here `len = 5` is a **cap on requested bytes**, not a promise that the resulting array is always length 5. The program must check `data.length` when subsequent logic requires the full count.

## 4. `readNBytes(byte[] b, int off, int len)`: Keeping the Buffer and Read Count

This overload writes into a byte array allocated by the caller:

```java
byte[] buffer = new byte[10];
int actualCount = input.readNBytes(buffer, 2, 5);
```

If it returns `3`, only `buffer[2]`, `buffer[3]`, `buffer[4]` are the three newly read valid bytes. The rest of the array, including unfilled positions in the requested region, **retains its previous values** on normal termination due to EOF. Never unconditionally process all 5 bytes, as doing so mixes in old data or default bytes.

Rules:

- `off` is the starting index in `buffer`; `len` is the **number of bytes to read**.
- The pair `off, len` must lie within array bounds (`off >= 0`, `len >= 0`, `len <= buffer.length - off`).
- During normal reading, the result is an integer in `0..len`. Unlike `read()`, this overload **does not return `-1` at EOF**.
- Passing `len = 0` returns `0` without consuming data; if `len > 0` and the stream is at EOF, it also returns `0`.
- If an `IOException` occurs, **do not assume** the buffer or stream position retains its pre-call state; some bytes may have been read/updated before the error occurred.

The main example in section 6 creates a buffer filled with dots (ASCII 46), reads 5 bytes from a source containing only `ABC` and gets `3`, then shows the exact unchanged buffer regions.

## 5. `read(byte[])` May Return Fewer Bytes Even Before EOF

A call to `read(buffer)` or `read(buffer, off, len)` **is not an operation that "guarantees reading exactly len bytes"**. It is allowed to return as soon as some bytes are received, depending on stream type and implementation.

For instance, in networking applications or custom stream classes, a read may receive 2 bytes even though more data remains. Seeing a return value smaller than the buffer length **is not** proof that EOF has been reached. Only `-1` is the EOF signal for `read(...)` with a positive length request.

A custom implementation in the example below limits each `read(byte[], off, len)` call to at most 2 bytes. Therefore:

- The first `read(buffer)` returns `2`, even though character `C` remains unread.
- The next `read()` returns `67` (code for `C`), proving the previous call had not reached EOF.
- If replaced by `readNBytes(5)` with a source containing only `ABC`, the API continues reading across calls and finally returns an array of length `3` upon hitting EOF.

**Consequence:** if you need exactly `N` bytes, you must not call `read(buffer)` just once and then use the entire buffer.

## 6. Complete Java 11 Program: Early EOF and Three Ways to Handle It

Create the file **`EarlyEofDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class EarlyEofDemo {
    static final byte[] PAYLOAD = "ABC".getBytes(StandardCharsets.US_ASCII);

    // Allow each read(byte[], off, len) call to receive at most 2 bytes.
    static class ChunkedInputStream extends FilterInputStream {
        ChunkedInputStream(byte[] data) {
            super(new ByteArrayInputStream(data));
        }

        @Override
        public int read(byte[] b, int off, int len) throws IOException {
            return super.read(b, off, Math.min(len, 2));
        }
    }

    // Contract: must receive all count bytes; otherwise throw an error.
    static byte[] requireExactly(InputStream in, int count) throws IOException {
        byte[] data = in.readNBytes(count);
        if (data.length != count) {
            throw new EOFException(
                    "Expected " + count + ", received " + data.length);
        }
        return data;
    }

    public static void main(String[] args) throws IOException {
        try (InputStream in = new ByteArrayInputStream(PAYLOAD)) {
            byte[] bytes = in.readNBytes(5);
            System.out.println("readNBytes(5): " + Arrays.toString(bytes));
            System.out.println("length: " + bytes.length);
            System.out.println("read() after EOF: " + in.read());
            System.out.println("readNBytes(5) after EOF: " + in.readNBytes(5).length);
        }

        try (InputStream in = new ByteArrayInputStream(PAYLOAD)) {
            byte[] buffer = new byte[6];
            Arrays.fill(buffer, (byte) '.');
            int count = in.readNBytes(buffer, 1, 5);
            System.out.println("buffered count: " + count);
            System.out.println("buffered content: " + Arrays.toString(buffer));
            System.out.println("buffered next: " + in.readNBytes(buffer, 1, 5));
        }

        try (InputStream in = new ChunkedInputStream(PAYLOAD)) {
            byte[] buffer = new byte[5];
            int count = in.read(buffer);
            System.out.println("single read: " + count);
            System.out.println("next byte: " + in.read());
        }

        try (InputStream in = new ChunkedInputStream(PAYLOAD)) {
            System.out.println(
                    "chunked readNBytes(5) length: " + in.readNBytes(5).length);
        }

        try (InputStream in = new ByteArrayInputStream(PAYLOAD)) {
            try {
                requireExactly(in, 5);
                System.out.println("exact: success");
            } catch (EOFException expected) {
                System.out.println("exact: " + expected.getMessage());
            }
        }

        try (DataInputStream in =
                     new DataInputStream(new ByteArrayInputStream(PAYLOAD))) {
            try {
                in.readFully(new byte[5]);
                System.out.println("readFully: success");
            } catch (EOFException expected) {
                System.out.println("readFully: EOFException");
            }
        }

        try (InputStream in = new ByteArrayInputStream(new byte[0])) {
            System.out.println("empty source readNBytes: " + in.readNBytes(5).length);
        }
    }
}
```

Compile and run with **JDK 11 or later**. If using a newer JDK, `--release 11` verifies Java 11 compilation compatibility:

```bash
javac --release 11 -encoding UTF-8 EarlyEofDemo.java
java EarlyEofDemo
```

**Exact output:**

```text
readNBytes(5): [65, 66, 67]
length: 3
read() after EOF: -1
readNBytes(5) after EOF: 0
buffered count: 3
buffered content: [46, 65, 66, 67, 46, 46]
buffered next: 0
single read: 2
next byte: 67
chunked readNBytes(5) length: 3
exact: Expected 5, received 3
readFully: EOFException
empty source readNBytes: 0
```

Explanation in order:

1. `PAYLOAD` contains three ASCII bytes `A=65`, `B=66`, `C=67`. `readNBytes(5)` returns exactly 3 bytes when EOF occurs; the subsequent `read()` returns `-1`, while `readNBytes(5)` after EOF returns an empty array (length `0`).
2. The buffer is filled with `'.'` corresponding to byte `46`. Calling `readNBytes(buffer, 1, 5)` updates only indices `1, 2, 3` to `65, 66, 67`; indices `0, 4, 5` remain `46`. The next call receives `0` because it is already at EOF.
3. `ChunkedInputStream` demonstrates a stream with **partial reads**: the first `read(buffer)` gets 2 bytes, even though byte `C` remains and the subsequent `read()` returns `67`.
4. `readNBytes(5)` continues reading across chunks, then returns an array of length 3 because EOF arrived before 5 bytes.
5. `requireExactly(...)` uses the array length to turn the "early EOF" event into an `EOFException` per the application contract. `DataInputStream.readFully` enforces the same "must have all bytes" policy without requiring manual length checks.
6. An empty stream returns an empty array on `readNBytes(5)`; this result is valid for a "read at most 5 bytes" operation, but represents missing data if the format mandates 5 bytes.

The example uses `ByteArrayInputStream` so results are deterministic and independent of operating system, files, or network. Conclusions about EOF/partial reads still apply to `FileInputStream` and many other `InputStream` types according to method contracts.

## 7. When Is Returning Fewer Bytes Valid, and When Must It Be Treated as an Error?

### 7.1. Fixed-Length Files or Payloads

For example, a binary protocol specifies that the first 4 bytes are a header. If EOF occurs before 4 bytes, it is **truncated data**. In that case, you can use:

```java
static byte[] readHeader(InputStream in) throws IOException {
    byte[] header = in.readNBytes(4);
    if (header.length != 4) {
        throw new EOFException(
                "Truncated header: expected 4 bytes, got " + header.length);
    }
    return header;
}
```

This is an illustrative method snippet; in a real file, you must include `import java.io.InputStream;`, `IOException`, and `EOFException`. Never pad with `0` bytes and treat it as valid data, because byte `0` could be a valid data value and padding would hide truncation.

If you already have an exact-sized buffer, `DataInputStream` also fits well:

```java
// Illustrative snippet where InputStream in and IOException handling exist.
DataInputStream data = new DataInputStream(in);
byte[] header = new byte[4];
data.readFully(header); // Throws EOFException if EOF arrives early.
```

When `readFully` throws an exception, part of the buffer may have been modified and stream bytes may have been consumed; **do not use that buffer as a complete record**.

### 7.2. Variable-Length Streams Where EOF Is Normal Termination

A buffered loop is suitable when reading to EOF without knowing the total byte count:

```java
// Illustrative code: process n valid bytes read in each iteration.
byte[] buffer = new byte[8192];
int n;
while ((n = input.read(buffer)) != -1) {
    if (n > 0) {
        // Process only buffer[0] through buffer[n - 1].
    }
}
```

The snippet above requires `input` to be a valid `InputStream` and replacing the comment with actual processing logic. Each iteration must process only the **`n` bytes just received**, not the entire buffer unconditionally.

For **small and trusted** streams, `input.readAllBytes()` may be more convenient; however, do not read unbounded, unknown-size data into memory. For large data or external sources, use a buffer and enforce appropriate memory/byte caps.

### 7.3. Choosing by Data Contract

| Data contract | Appropriate approach |
| --- | --- |
| "Give me **at most** `N` bytes, take whatever is available" | `readNBytes(N)`, then inspect `byte[].length` |
| "Fill into a buffer, need to know how many were actually read" | `readNBytes(buffer, off, N)`, process only `actual_count` |
| "Must have **exactly** `N` bytes" | `DataInputStream.readFully` or `readNBytes(N)` followed by length check, throwing `EOFException` if short |
| "Arbitrary chunks until EOF" | `read(buffer)` loop until `-1` |
| "Read entire small data known to be safe in size" | `readAllBytes()`, while mindful of memory |

## 8. Common Misconceptions and Fixes

| Misconception or common error | Correct behavior and fix |
| --- | --- |
| "`readNBytes(5)` always returns a 5-byte array" | May return shorter on early EOF; check `result.length` |
| "`read(buffer)` returning less than `buffer.length` means EOF" | Not necessarily; `read` may short-read when bytes remain; continue reading if needed |
| "All read methods return `-1` at EOF" | `read()`/`read(byte[])` use `-1`; `readNBytes(int)` uses short/empty array and buffer overload uses `0` |
| "`readNBytes` throws `EOFException` when bytes are missing" | Does not throw on early EOF alone; short result is normal per API |
| "`DataInputStream.readFully` returns bytes read" | Returns `void` if sufficient; throws `EOFException` if short |
| "Unwritten buffer slots are guaranteed to be 0" | Unwritten bytes keep old values; use exact `actualCount` |
| "`input.available() == 0` means EOF" | `available()` estimates non-blocking readable bytes, not a way to confirm EOF |
| "`read() == 0` means EOF" | `0` can be a valid data byte; `-1` is EOF for `read()` |
| "`readNBytes(0)` returning empty array means source is exhausted" | Requesting 0 bytes yields an empty result immediately, even when stream has data |
| "If `IOException` occurs, treat it like EOF" | `IOException` is an I/O error; stream/buffer may be partially modified, handle error and close stream |
| "`readAllBytes()` is always better than a loop" | Reading an entire stream into memory can consume huge RAM; use buffers for large or unbounded data |

## 9. Resource Management, I/O Errors, and Memory Limits

- Use `try-with-resources` to **close the stream** when done, especially with files and sockets. `readNBytes(...)` itself **does not close the stream**.
- `readNBytes(...)` is a **potentially blocking** operation until enough bytes arrive, EOF, or an I/O error. For network sources, consider timeouts and proper connection management to avoid waiting indefinitely.
- Never allocate a buffer from a length number read from external data **without bounds checking**. For example, a header declaring a multi-gigabyte payload could cause `readNBytes(len)` to consume excessive memory; validate `len` before reading.
- `readNBytes(int)` requires `len >= 0`; passing a negative number throws `IllegalArgumentException`. For the buffer overload, out-of-bounds `off` or `len` throws `IndexOutOfBoundsException`.
- If an `IOException` occurs while reading, part of the data may have been consumed and part of the buffer written. Do not blindly reuse old state; close the stream or follow a well-defined recovery policy.
- Do not confuse bytes read with Unicode characters. `InputStream` handles **bytes**, whereas converting to `String` requires specifying an encoding such as `UTF-8`. A byte segment ending mid-multibyte character may not form valid text, even if a positive number of bytes was read.

## 10. Review Questions

**Question 1:** A stream has only 3 bytes, yet `readNBytes(5)` is called. What is the result?  
**Answer:** A 3-byte array; it neither pads 2 bytes nor throws `EOFException` solely due to missing bytes.

**Question 2:** What does `readNBytes(buffer, 0, 5)` return when the stream is at EOF and `buffer` is large enough?  
**Answer:** `0`; it **does not return `-1`**.

**Question 3:** If `read(buffer)` returns `2` when `buffer.length == 5`, is the source definitely at EOF?  
**Answer:** No. It could just be a short read; keep reading per the contract if more bytes are needed.

**Question 4:** If a protocol requires exactly 16 bytes, what check should you perform?  
**Answer:** Use `readNBytes(16)` then check `result.length == 16`, or use `DataInputStream.readFully(new byte[16])`; missing bytes must be reported as truncated/incomplete.

**Question 5:** Does `readNBytes(0).length == 0` suffice to prove EOF?  
**Answer:** No. Calling with `len = 0` always reads zero bytes.

## 11. Takeaways

- **EOF is the stream's end-of-bytes condition**, not always an error; an error occurs when business logic requires **an exact specified length**.
- In Java 11+, `InputStream.readNBytes(int)` returns **an array of length equal to bytes actually received**, which may be **shorter than requested** on EOF.
- `InputStream.readNBytes(byte[], off, len)` returns **actual bytes read**; at EOF it is `0` for `len > 0`, and only the range `off ... off + count - 1` of the buffer holds newly read data.
- `read(byte[], ...)` can return short **before EOF**; only `-1` confirms EOF when requesting a positive byte count.
- When **exact byte count is required**, use `DataInputStream.readFully` or check the length and throw `EOFException`. When total length is unknown, loop `read` until `-1`.
- Always control **length caps, resources, I/O errors**, and byte encoding when handling byte streams.

**Official documentation (still current):** [Java 11 — InputStream, read and readNBytes](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html); [Java 11 — DataInputStream.readFully](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/DataInputStream.html); [Java 26 — InputStream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html).
