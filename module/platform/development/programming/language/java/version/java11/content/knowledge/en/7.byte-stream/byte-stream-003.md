# Distinguishing Partial Reads from Protocol-Complete Reads (Java 11, Byte Stream)

## 1. The Problem: Bytes Per Read Differ from Message Length

When working with `InputStream`, especially streams from sockets, files, decompressors, or other I/O layers, **a single `read(...)` call does not mean an entire message has been received**.

Suppose a protocol specifies the next message has 5 bytes `HELLO`. A call:

```java
byte[] body = new byte[5];
int count = input.read(body);
```

may return `count = 2` with the two bytes `HE`. This is a **valid** read under the `InputStream.read(byte[])` contract: the method reads **up to** the number of bytes the buffer holds, without promising to fill the buffer. The remaining three bytes `LLO` must be read in subsequent calls.

Two concepts must be separated clearly:

- **Partial read:** a single API call receives `n` bytes, `0 < n < requested`, even though more bytes may remain in the data stream.
- **Protocol-complete read (complete frame/message read):** the program has collected the **exact set of bytes specified by the protocol** for one unit of data. Knowing when it is "complete" requires a message framing rule (*framing*): fixed byte count, length in a header, delimiter, connection close, or another frame encoding scheme.

For example, receiving 2/5 bytes means reading has progressed, yet the **5-byte frame is still incomplete**. Once 5/5 bytes are received, the frame is complete, even if the stream contains subsequent bytes belonging to another frame. On persistent connections, you must not wait for EOF to decide the current message is finished when the protocol defines its own length.

This applies to Java 11 and modern Java versions. Specifically, **Java 11** added the overload `InputStream.readNBytes(int len)` to read up to the requested byte limit without pre-allocating an array yourself.

## 2. Understanding the Contracts of Byte-Reading APIs

| API | Can it read fewer than requested? | Termination condition / result | Appropriate usage |
| --- | --- | --- | --- |
| `int read()` | Reads only one byte per call | Returns `0..255` or `-1` at EOF; may block waiting for data | Reading single bytes or simple structures |
| `int read(byte[] b)` | **Yes** | Returns actual bytes read, `-1` at EOF; buffer does not auto-fill | Reading in chunks, loops processing parts |
| `int read(byte[] b, int off, int len)` | **Yes** | Up to `len` bytes into position `off`; returns actual read, `-1` at EOF | Reading remaining bytes into remaining buffer space |
| `int readNBytes(byte[] b, int off, int len)` | **Yes, if EOF occurs first** | Attempts to read `len` bytes, EOF, or I/O error; returns actual bytes read (`0..len`) | Multiple reads to accumulate a known byte count |
| `byte[] readNBytes(int len)` | **Yes, if EOF occurs first** | Attempts to read `len`, EOF, or I/O error; returns array of length equal to bytes received | Small frames of known length, then checking `array.length` |
| `DataInputStream.readFully(byte[] b)` | Does not return partial as valid result | Reads full `b.length` or throws `EOFException` on early stream end | Fixed frames or length-known payloads |
| `DataInputStream.readFully(b, off, len)` | Same | Reads exact `len` or throws `EOFException` | Reading full amount into a buffer slice |
| `readAllBytes()` | Reads to EOF, unaware of frame length | Returns remaining bytes to EOF; may use lots of memory or wait very long | Finite sources of controlled size |
| `available()` | Not a read call | Estimates bytes readable immediately without blocking, **not remaining bytes** | Limited optimizations, never use as message boundary |

For a positive-length buffer, the standard contract of `read(b, off, len)` is to return at least one byte if not at EOF and no exception occurs; return `0` when `len == 0`. Never use `buffer.length` to measure received bytes: only the `count` returned by the method indicates the valid data slice.

**Important note:** `readNBytes(...)` is a tool that **attempts to read enough**; it **does not guarantee the protocol received enough** when input ends early. With the `byte[]` overload, you must check `bytes.length == expectedLength`. With the buffer-writing overload, you must check `count == expectedLength`. `DataInputStream.readFully` packages the short-read check and throws `EOFException` for you.

### What Does the Return Value of `read(...)` Tell You?

Suppose `read(buffer, 0, 5)`:

- Returns `5`: 5 bytes received, which may complete the protocol section needing 5 bytes.
- Returns `2`: 2 valid bytes are in `buffer[0]` and `buffer[1]`; you must keep accumulating if the protocol requires 5 bytes.
- Returns `-1`: reached **end of stream** (EOF) at this point. If the protocol still needs bytes, this is a truncated message; if the protocol defines EOF as message end, it may be a valid completion.
- Throws `IOException`: an I/O error occurred; must not be treated as normal EOF. If the error happened after a partial read, the stream/buffer state may no longer be suitable for continuing frame parsing without recovery rules.

Some implementations may **block** during a read call until data arrives, EOF is detected, or an error occurs. "Partial read" does not mean `read` always returns immediately if no bytes are available.

## 3. Protocol Principle: Byte Streams Do Not Carry Inherent Message Boundaries

Consider a logical byte stream:

```text
[HELLO][WORLD]
  frame1  frame2
```

Successive `read` calls may observe segments like:

```text
Call 1: [HE]
Call 2: [LLO]
Call 3: [W]
Call 4: [ORLD]
```

Or any other split permitted by the stream's contract. **The number of bytes returned per call is not the number of bytes belonging to one message.** This is especially critical for TCP: TCP provides an ordered byte stream, with no promise that one sender `write` maps to one receiver `read`. One message may arrive across multiple reads; multiple messages may also sit back-to-back in the stream.

Without a framing parser, `InputStream` cannot tell where `HELLO` ends and `WORLD` begins.

Common framing styles:

| Protocol style | How do you know it's complete? | Risks to handle |
| --- | --- | --- |
| **Fixed N bytes** | Exactly `N` bytes read | Early EOF; confusing end-of-frame padding |
| **Length-prefixed** | Read header, get `length`, then read exact `length` payload bytes | Short header, negative/excessive length, inconsistent endianness or length units |
| **Delimiter-terminated** | Encountered specified terminator, e.g., `LF` | Delimiter inside payload, escaping, byte encoding, length limit before delimiter |
| **EOF-delimited** | Sender closes/half-closes per protocol to mark message end | Unsuitable when keeping connection open for more messages without markers |
| **Chunked/structured framing** | Sequentially parse chunk headers and each chunk's byte count until protocol end marker | Miscounting bytes, missing chunks, resource caps, invalid parser state |

Choose the read algorithm based on the **protocol specification** first, then pick the Java API. Not every protocol should use `readNBytes(N)`: this API makes sense when `N` is known exactly. Delimiter protocols need a delimiter-scanning parser; hierarchical framed protocols need an appropriate stateful parser.

## 4. Example Reproducing Partial Reads with a Stream Returning at Most Two Bytes

`ByteArrayInputStream` may return all available bytes in one read, so it is not a good simulator for short reads. To test a parser, create a wrapper class that intentionally caps each `read(byte[], off, len)` at most two bytes:

```java
import java.io.ByteArrayInputStream;
import java.io.FilterInputStream;
import java.io.IOException;

final class ChunkedInputStream extends FilterInputStream {
    ChunkedInputStream(byte[] bytes) {
        super(new ByteArrayInputStream(bytes));
    }

    @Override
    public int read(byte[] buffer, int off, int len) throws IOException {
        if (len == 0) {
            return 0;
        }
        return super.read(buffer, off, Math.min(len, 2));
    }
}
```

This is a **test helper class**, not a network stream. With `byte[] raw = "HELLO!".getBytes(StandardCharsets.UTF_8)`:

```java
try (InputStream input = new ChunkedInputStream(raw)) {
    byte[] buffer = new byte[5];
    int count = input.read(buffer);

    System.out.println(count); // 2
    System.out.println(new String(
            buffer, 0, count, StandardCharsets.UTF_8)); // HE
}
```

We **requested up to 5 bytes** but received only **2 bytes**. That is not a parser bug or an `InputStream` bug. The mistake lies in writing code that assumes the buffer was filled.

What to do when you want all 5 bytes: accumulate across multiple reads or use an API that supports reading a byte count, then check the exact result. In both cases, distinguish temporary data shortage from **EOF** and **I/O errors**.

## 5. Reading Exactly N Bytes in Java 11

### 5.1. Using `InputStream.readNBytes(int)` and Checking Length

```java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static byte[] readExactly(InputStream input, int length)
        throws IOException {
    final int maxFrameBytes = 1024;

    if (length < 0 || length > maxFrameBytes) {
        throw new IOException("Invalid frame length: " + length);
    }

    byte[] bytes = input.readNBytes(length);

    if (bytes.length != length) {
        throw new EOFException(
                "Expected " + length + " bytes, got " + bytes.length);
    }

    return bytes;
}
```

This is a **method placed inside a class**, not a standalone program. `readNBytes(int)` was added in Java 11. It attempts to read `length` bytes and returns an array containing the bytes actually received, even on early EOF. Checking `bytes.length` turns the "incomplete frame" condition into an `EOFException` matching protocols requiring exact lengths.

In real systems, `maxFrameBytes` must be a limit determined by the protocol/business logic; **1024 is only an illustrative limit**. Never create a buffer directly from a client-supplied length without validating the value first, even with `readNBytes` available.

### 5.2. Using `readNBytes(byte[], off, len)` When You Have a Buffer

```java
byte[] body = new byte[5];
int received = input.readNBytes(body, 0, 5);

if (received != 5) {
    throw new EOFException(
            "Expected 5 bytes, got " + received);
}

// Only use body[0..4] after confirming received == 5
```

The buffer-writing overload exists since Java 9 and remains useful in Java 11+. On early EOF, it returns the bytes received rather than throwing `EOFException`. On a buffer with old data, slots outside the written region **are not cleared automatically**. Therefore, rely on `received` and never parse unconfirmed regions.

### 5.3. Using `DataInputStream.readFully(...)` When You Want the API to Throw EOFException

```java
import java.io.DataInputStream;
import java.io.EOFException;

DataInputStream data = new DataInputStream(input);
byte[] body = new byte[5];

data.readFully(body); // Completes 5 bytes or throws EOFException
```

`readFully` handles short reads and automatically throws `EOFException` if insufficient bytes exist before EOF. `readFully` itself **knows nothing about framing**; the caller still must decide the exact byte count needed and validate limits. Wrapping in `DataInputStream` does not alter the protocol or automatically parse length prefixes.

If `input` is owned by the caller (e.g., a socket used for multiple messages), you must clarify which component is responsible for closing the stream; closing the `DataInputStream` wrapper typically closes the underlying stream as well.

### 5.4. Writing a Loop When Progress Control Is Needed

```java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;

static void readFullyManually(
        InputStream input, byte[] dest, int off, int len)
        throws IOException {
    if (off < 0 || len < 0 || len > dest.length - off) {
        throw new IndexOutOfBoundsException();
    }

    int received = 0;
    while (received < len) {
        int n = input.read(dest, off + received, len - received);

        if (n == -1) {
            throw new EOFException(
                    "Expected " + len + " bytes, got " + received);
        }
        received += n;
    }
}
```

This loop **requests only the remaining missing bytes**, so it will not read into the next message. Under the standard `InputStream.read(byte[],off,len)` contract, when `len > 0`, the call returns a positive byte count or `-1` (or throws an exception); thus `received` advances or errors out. In a non-compliant custom adapter that repeatedly returns `0`, the loop could fail to make progress; that is an adapter bug to detect and fix.

Manual loops are useful when attaching progress metrics, enforcing an overall deadline, or integrating a multi-state parser. For simple cases, `readNBytes` or `readFully` is easier to read with less risk of offset errors.

## 6. Length Prefix: Read Header Then Read Payload

A simple binary frame design has the structure:

```text
+----------------------+-------------------------+
| Header: 4 byte int   | Payload: exactly L byte |
| L (big-endian)       | UTF-8 bytes             |
+----------------------+-------------------------+
```

Rules of the illustrative protocol:

1. Read exactly 4 header bytes.
2. Interpret the 32-bit signed integer in **big-endian** order as `L`.
3. Check `0 <= L <= MAX_FRAME_BYTES`.
4. Read **exactly L bytes**; missing bytes mean an invalid/incomplete message.
5. Decode content as UTF-8. Any subsequent bytes, if present, belong to the next frame/object.

`DataInputStream.readInt()` matches a big-endian header like `DataOutputStream.writeInt()`. **This is an example protocol**, not Java automatically choosing framing for all streams. When communicating with other systems, byte order, numeric types, header length, and encoding must match the protocol specification.

### Must Count Bytes, Not Characters

`String.length()` counts UTF-16 code units, not UTF-8 byte counts. For example, the Java string `"Xin ch\u00E0o"` (displayed as "Xin chào") has 8 UTF-16 units, but its UTF-8 encoding takes **9 bytes**. For a protocol expressing payload length in bytes:

```java
import java.nio.charset.StandardCharsets;

String text = "Xin ch\u00E0o";
byte[] payload = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length());    // 8
System.out.println(payload.length);   // 9
```

The sender must write `payload.length` into the header, not `text.length()`. The receiver reads the exact byte count before decoding UTF-8. Do not arbitrarily decode fragments immediately, because a multi-byte UTF-8 character may be split across two reads.

### Validate Length Before Allocating

If a client sends header `L = 2_147_483_647`, immediately calling `new byte[L]` or `readNBytes(L)` can cause severe memory exhaustion. The receiving logic must check `L < 0`, `L > MAX_FRAME_BYTES`, resource caps, and session state **before** allocating. Length 0 may be valid if the protocol allows empty payloads.

When parsing multiple frames on one stream, after reading exactly `L` bytes, do not wait for EOF: proceed to read the next frame's header per the protocol.

## 7. Complete Java 11+ Program: Partial Read, Exact Read, EOF, and Length Prefix

Save the full example below as **`PartialReadVsExactDemo.java`**:

```java
import java.io.*;
import java.nio.charset.StandardCharsets;

public class PartialReadVsExactDemo {
    private static final int MAX_FRAME = 1024;

    // Test stream: each read into buffer returns at most 2 bytes.
    static final class ChunkedInputStream extends FilterInputStream {
        ChunkedInputStream(byte[] bytes) {
            super(new ByteArrayInputStream(bytes));
        }

        @Override
        public int read(byte[] buffer, int off, int len)
                throws IOException {
            if (len == 0) {
                return 0;
            }
            return super.read(buffer, off, Math.min(len, 2));
        }
    }

    static byte[] readExactly(InputStream input, int length)
            throws IOException {
        if (length < 0 || length > MAX_FRAME) {
            throw new IOException("Invalid frame length: " + length);
        }

        byte[] bytes = input.readNBytes(length);
        if (bytes.length != length) {
            throw new EOFException(
                    "Expected " + length + " bytes, got " + bytes.length);
        }
        return bytes;
    }

    static byte[] encodeFrame(String text) throws IOException {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(payload.length);  // Header: big-endian int
            out.write(payload);             // Payload: UTF-8 bytes
            out.writeByte(127);             // Marker byte after payload
        }

        return buffer.toByteArray();
    }

    public static void main(String[] args) throws IOException {
        byte[] raw = "HELLO!".getBytes(StandardCharsets.UTF_8);

        // One read returns only 2 bytes even though buffer holds 5.
        try (InputStream input = new ChunkedInputStream(raw)) {
            byte[] buffer = new byte[5];
            int count = input.read(buffer);

            System.out.println("oneRead=" + count + ":" +
                    new String(buffer, 0, count, StandardCharsets.UTF_8));

            byte[] next = input.readNBytes(3);
            System.out.println("nextThree=" +
                    new String(next, StandardCharsets.UTF_8));

            int last = input.read();
            System.out.println("last=" + (char) last);
        }

        // readExactly gets exact 5 bytes, leaving "!" for later.
        try (InputStream input = new ChunkedInputStream(raw)) {
            byte[] exact = readExactly(input, 5);
            System.out.println("exact=" +
                    new String(exact, StandardCharsets.UTF_8));
            System.out.println("afterExact=" + (char) input.read());
        }

        // readNBytes into buffer can return fewer than 5 on EOF.
        try (InputStream input = new ChunkedInputStream(
                "ABC".getBytes(StandardCharsets.UTF_8))) {
            byte[] buffer = new byte[5];
            int count = input.readNBytes(buffer, 0, 5);

            System.out.println("shortRead=" + count + ":" +
                    new String(buffer, 0, count, StandardCharsets.UTF_8));
        }

        // Protocol requires 5 bytes: early EOF is an error.
        try (InputStream input = new ChunkedInputStream(
                "ABC".getBytes(StandardCharsets.UTF_8))) {
            try {
                readExactly(input, 5);
            } catch (EOFException ex) {
                System.out.println("incomplete=" + ex.getMessage());
            }
        }

        // Frame: 4-byte length + UTF-8 payload + marker 127.
        try (DataInputStream input = new DataInputStream(
                new ChunkedInputStream(encodeFrame("Xin ch\u00E0o")))) {
            int length = input.readInt();
            if (length < 0 || length > MAX_FRAME) {
                throw new IOException("Invalid frame length: " + length);
            }

            byte[] payload = new byte[length];
            input.readFully(payload);

            String decoded = new String(payload, StandardCharsets.UTF_8);
            System.out.println("frameLength=" + length);
            System.out.println("frameTextOK=" +
                    decoded.equals("Xin ch\u00E0o"));
            System.out.println("marker=" + input.readUnsignedByte());
        }
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 PartialReadVsExactDemo.java
java PartialReadVsExactDemo
```

Stdout:

```text
oneRead=2:HE
nextThree=LLO
last=!
exact=HELLO
afterExact=!
shortRead=3:ABC
incomplete=Expected 5 bytes, got 3
frameLength=9
frameTextOK=true
marker=127
```

**Explanation of output:**

- `oneRead=2:HE` proves a single `read(buffer)` does not guarantee filling the buffer; `nextThree=LLO` are the next three bytes and `last=!` remains after them.
- `exact=HELLO` proves `readNBytes(5)` in the helper accumulates all 5 bytes even though the source provides at most 2 bytes per call; `afterExact=!` shows it does not over-read into subsequent data.
- `shortRead=3:ABC` proves `readNBytes(buffer,0,5)` on early EOF can return 3 without throwing `EOFException`. When the *protocol* demands 5, `readExactly` turns that situation into `incomplete=...`.
- `frameLength=9` because the string contains `à` which takes 2 UTF-8 bytes. `DataInputStream.readInt()` reads the full header and `readFully` reads the exact 9-byte payload across multiple small reads.
- `frameTextOK=true` confirms decoding after collecting the full payload; `marker=127` proves the byte following the payload remains intact for the parser to read next.

This sample uses in-memory streams so results are deterministic and easy to run. On real networks, short reads can come from I/O layers or data arrival timing; never treat the 2-byte simulation result as a fixed assumption about TCP.

## 8. EOF, Timeout, and Missing Data: Distinguishing States Properly

A rigorous framing parser should distinguish:

| State | Example | Handling |
| --- | --- | --- |
| Full read completed | Received exact `L` payload bytes | Commit frame, move to next frame |
| Partial read, not EOF | `read` returns 2/5 | Continue reading missing portion |
| EOF after reading **complete** frames | No next frame header and protocol allows closing connection | End session per rules |
| EOF mid-header/payload | 4-byte header only got 2, or 5-byte payload only got 3 | Report truncated frame, typically `EOFException` |
| Socket read timeout | Peer failed to supply needed bytes within read timeout | Handle `SocketTimeoutException` per timeout policy; **do not** treat as EOF |
| Other I/O error | Connection reset, storage error, etc. | Preserve error info, handle/close resources appropriately; do not assume complete data |
| Invalid length prefix | `L < 0` or `L > max` | Reject before allocating/reading payload |

### `-1` Is Not a Message Boundary in Every Protocol

`-1` from `InputStream.read()` is stream **EOF**, not a signal that "one full frame has been read" unless the protocol genuinely defines frame end by the sender closing its write half. A connection can stay open after sending one frame to send subsequent frames.

For example, a server receives a 4-byte length prefix and exact `L` payload bytes: the frame is complete. Waiting for `-1` would make the server wait for the peer to close the connection, causing a hang if the peer is waiting for the server's response.

### Do Not Use `available()` to Measure Remaining Bytes

`available()` only estimates bytes readable without blocking **at the moment of the call**. It can return `0` even when the sender will send more data or data is in transit. Therefore:

```java
// WRONG: not a way to determine if a full frame was received
while (input.available() > 0) {
    // ...
}
```

Especially **do not** do `new byte[input.available()]` followed by a single `read` and treat the result as a complete message. With files or `ByteArrayInputStream`, it might "look right" in small tests, but it is not a general `InputStream` contract.

### Do Not Habitually Use `readAllBytes()` on Persistent Connections

`readAllBytes()` waits for EOF; it has no knowledge of frame length, delimiters, or protocol boundaries. If the peer sends one frame and keeps the socket open waiting for a reply, a receiver using `readAllBytes()` may wait until timeout or connection close. Furthermore, it can allocate excessive memory if the source is unbounded.

`readAllBytes()` is better suited for finite content where reading until EOF is expected and source/resource bounds exist, such as a small file of known size from a trusted scope.

## 9. Designing a Safe and Testable Parser

### 9.1. Length, Time, and Resource Limits

- **Frame limit:** validate the length prefix before allocating; set `MAX_FRAME_BYTES` per business rules. Also cap total frame count, total bytes per session, or ingestion rate when facing untrusted data.
- **Deadline/timeout:** full-read methods may keep waiting if the peer neither sends enough bytes nor closes the connection. With blocking `Socket`, consider `setSoTimeout(...)` for read timeouts; if a time limit is needed **for an entire frame**, an overall deadline is a separate policy—never assume each read timeout equals a whole-frame deadline.
- **Memory limit:** `readNBytes(int)` needs enough memory for the data it holds; for large payloads, process in bounded chunks and write to an appropriate destination rather than materializing everything.
- **Do not ignore IOException:** a mid-frame I/O error can leave the stream and buffer in an unrecoverable state; do not blindly keep parsing the same frame.

### 9.2. Protocol Measurement Unit Must Be Bytes

Binary protocol length prefixes are normally measured in **encoded payload bytes**. A single Unicode character may take multiple UTF-8 bytes; header byte order must also match on both sides. If a protocol specifies *code points*, *UTF-16 code units*, or element counts instead of bytes, follow that exact definition and do not equate it with `byte[].length`.

For strict UTF-8 decoding (where malformed data must be rejected), default `new String(bytes, StandardCharsets.UTF_8)` may replace bad bytes with a replacement character; in parsers requiring strict validation, use `CharsetDecoder` with `CodingErrorAction.REPORT` to catch invalid encoded data. This check runs **after reading all bytes of the frame**.

### 9.3. Delimiter Framing and Escaping Issues

For `\n`-delimited protocols, decide clearly:

- Is the delimiter part of the message content?
- Are internal `\n` bytes allowed inside payloads? If so, how are they escaped/quoted?
- What is the maximum length before hitting a delimiter?
- What charset encodes the data? Are byte cuts mid-multibyte character forbidden?

`BufferedReader.readLine()` is convenient for some line-based text protocols, but it strips line terminators and does not handle escaping, length limits, or binary payloads. Do not force arbitrary binary data into strings via `readLine()`.

### 9.4. One Stream, One Stateful Frame Parser

If multiple consumers concurrently read the same `InputStream` without synchronization and dispatching, each consumer may grab partial bytes of a frame meant for another consumer. Typically there should be **one owner of the parser/stream** that dispatches completed messages. Concurrent reading at the application layer must be explicitly designed around the protocol, not just calling `read` from multiple threads and stitching results.

### 9.5. Intentionally Testing Fragmented Scenarios

Even if the lesson runs smoothly on `ByteArrayInputStream`, production code should be tested with a wrapper making each `read` return 1 byte, 2 bytes, occasionally a full buffer, and EOF right in the middle of reading a header or payload. Verify the parser yields the exact same complete message regardless of how data is fragmented.

Additional cases to test: empty payload if protocol allows; negative length; oversized length; two consecutive frames; multi-byte UTF-8 split across reads; timeout/I/O errors; wrong-charset decoding; delimiter missing before the length limit.

## 10. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Buffer of length 1024 has only a few valid bytes | `read` is allowed to return fewer than requested | Use the actual `n` read, accumulate, or use `readNBytes`/`readFully` |
| `\0` characters or garbage at end of buffer appear | Parsing full `buffer.length` instead of `n` | Process only `buffer[0..n-1]`, checking `n` first |
| Short message received yet still processed | Using `readNBytes` without comparing `n`/`length` | Verify full byte count; throw `EOFException` on early EOF |
| Client/server hang waiting on each other | Receiver waits for EOF instead of reading protocol length | Rely on framing, apply timeouts/deadlines |
| One request merged with the next request | Reading past frame boundary or missing stateful parser | Consume only the exact bytes of the frame |
| Splitting one request in two because each `read` got few bytes | Treating each `read` call as one message | Read per frame definition, decoupled from read call count |
| `available() == 0` treated as EOF | Confusing non-blocking estimate with stream end | Use `read(...) == -1` for EOF; protocol counter for frame completion |
| Header length smaller than actual UTF-8 payload | Using `String.length()` instead of byte count | Encode first, write `payload.length` to header |
| Huge memory allocation | Trusting externally supplied length prefix | Validate length against limits before allocating |
| Ignoring timeout and restarting parse from scratch | Part of frame may already be consumed | Manage state/offset and explicit retry policy |

## 11. Self-Check (with Answers)

**1.** `byte[] b = new byte[10]; int n = in.read(b);` returns `n=3`. Is the API buggy for not filling the buffer?

**Answer:** No. `read` is permitted to return fewer bytes than requested. Only the first 3 bytes are valid for that call; if the protocol requires 10 bytes, keep reading.

**2.** `in.readNBytes(10)` returns a 7-byte array. Does Java throw `EOFException` by default?

**Answer:** No. The array-returning overload returns the bytes read when EOF occurs before 10. The caller must check `bytes.length == 10` if the protocol requires the full count.

**3.** What happens when calling `data.readFully(new byte[10])` on a stream with only 7 bytes?

**Answer:** `DataInputStream.readFully` throws `EOFException` when 10 bytes are not available before EOF.

**4.** After reading a 4-byte header and a 20-byte payload, the socket remains open. Is the frame complete?

**Answer:** If the specification states a frame consists of a 4-byte header and a 20-byte payload, **yes, it is complete**. EOF is not mandatory.

**5.** Can `available()==0` be used to conclude the sender has no more data?

**Answer:** No. `available()` does not reflect total incoming data or EOF in general.

**6.** The string `"Xin ch\u00E0o"` has `length() == 8` and UTF-8 byte length 9. If a length-prefix protocol stores byte count, what value is sent?

**Answer:** **9**, because the length unit is encoded payload bytes.

**7.** Why can `readAllBytes()` hang on persistent connections?

**Answer:** It requires EOF to finish normally; the sender may keep the connection open after the frame while waiting for a reply.

**8.** Can `readFully` be used directly for a protocol with newline-terminated payloads of unknown length?

**Answer:** Not directly, because `readFully` requires knowing how many bytes to read. You need a parser that detects the delimiter under the proper encoding/escape rules, with a length cap, completing the message upon meeting the protocol condition.

## Official Standards Still Applicable

- [Oracle Java SE 11: InputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html) — contracts for `read`, `readNBytes`, `available`, `readAllBytes`; `readNBytes(int)` overload introduced in Java 11.
- [Oracle Java SE 11: DataInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/DataInputStream.html) — `readFully`, `readInt`, and exceptions on missing bytes.
- [Oracle Java SE 11: DataOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/DataOutputStream.html) — writing payload bytes and primitives compatible with `DataInputStream`.
- [Oracle Java SE 11: Socket.setSoTimeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/Socket.html#setSoTimeout(int)) — bounding wait time for a blocking socket read.
- [Oracle Java SE 26: InputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html) — confirms byte-reading API semantics remain maintained in current JDKs.

**Core takeaway:** `read(...)` tells you **how many bytes this call received**; the protocol decides **when a message is complete**. To read completely, define framing, accumulate the exact byte count or marker, handle premature EOF, bound resources, and avoid over-reading into the next frame.
