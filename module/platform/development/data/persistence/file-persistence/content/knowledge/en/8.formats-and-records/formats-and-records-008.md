# Bounding Record Lengths and Checking Overflow in Size Calculations

When storing multiple records in a file, an application typically needs to know how many bytes each record occupies so it can read exact boundaries and locate the next record. A common approach writes a length prefix before the payload. While flexible, the length field itself is input data: it can be corrupted, truncated, or maliciously crafted to hold an enormous value.

If an application trusts a length directly and allocates memory or computes offsets, an unexpected value can trigger `OutOfMemoryError`, integer overflow, misaligned boundaries, skipped records, or out-of-bounds writes. Record format design must therefore define size limits and validate all arithmetic before allocating memory or performing I/O.

## 1. Record Length Is Part of the Format Contract

A record can be structured as follows:

```text
+----------------+----------------------+------------------+
| Length (4 byte)| Payload (N byte)     | Checksum (4 byte)|
+----------------+----------------------+------------------+
```

The `Length` field specifies the payload byte count, not necessarily character or element counts. The format must explicitly define:

- Width of the length field: 2, 4, or 8 bytes.
- Byte order: big-endian or little-endian.
- Whether the length field is signed or unsigned.
- Whether length measures payload only, header, checksum, or the entire record.
- Whether an empty record is valid.
- Maximum allowed value per format version and application config.
- How out-of-bounds lengths or short payloads are handled.

Without a clear contract, two program versions can interpret the same file differently. For example, if one treats `Length` as payload bytes while another includes checksum bytes, offsets for every subsequent record will shift.

### Byte Length Differs from Character Length

For UTF-8 text, byte count does not equal `String.length()`. `String.length()` counts UTF-16 code units, whereas file format length fields normally count encoded bytes.

```java
import java.nio.charset.StandardCharsets;

String value = "Tiếng Việt";
int characterUnits = value.length();
int encodedBytes = value.getBytes(StandardCharsets.UTF_8).length;
```

When writing, encode first and use the resulting byte array's length as the length prefix. When reading, read the exact byte count specified by the length field before decoding with the designated charset. Never use character counts to slice a UTF-8 byte region.

## 2. Why Can Size Calculations Overflow?

Java integer types have finite value ranges:

| Type | Value Range |
|---|---|
| `int` | -2,147,483,648 to 2,147,483,647 |
| `long` | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Standard integer addition and multiplication do not raise errors on overflow. Results can wrap around to negative numbers or unexpectedly small positive values.

Example:

```java
int headerBytes = 16;
int payloadBytes = Integer.MAX_VALUE - 8;
int totalBytes = headerBytes + payloadBytes; // int overflow
```

If `totalBytes` is passed to allocate a buffer or calculate an offset, the program receives a bogus size. Likewise, `recordCount * recordSize` can overflow even when both operands are positive.

Calculations requiring overflow checks include:

- `headerLength + payloadLength + checksumLength`.
- `recordIndex * recordSize`.
- `filePosition + recordLength`.
- `elementCount * bytesPerElement` for fixed-size arrays or tables.
- Narrowing `long` to `int` for `ByteBuffer.allocate` or array creation.
- Adding padding, alignment, or metadata to payload sizes.

## 3. Using Overflow-Checked Arithmetic

Java provides `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact`. These throw `ArithmeticException` whenever a result overflows the type's range.

```java
final class RecordLayout {
    static long checkedRecordSize(
            long headerBytes,
            long payloadBytes,
            long checksumBytes) {
        if (headerBytes < 0 || payloadBytes < 0 || checksumBytes < 0) {
            throw new IllegalArgumentException("Lengths must be non-negative");
        }

        long withPayload = Math.addExact(headerBytes, payloadBytes);
        return Math.addExact(withPayload, checksumBytes);
    }
}
```

For a fixed-size record region:

```java
static long checkedRegionSize(long recordCount, long recordSize) {
    if (recordCount < 0 || recordSize < 0) {
        throw new IllegalArgumentException("Values must be non-negative");
    }
    return Math.multiplyExact(recordCount, recordSize);
}
```

`Math.*Exact` catches arithmetic overflow, but does not replace business-limit checks. A result within `long` range may still be far too large for memory allocation or permitted storage quotas. Therefore, apply two steps: verify arithmetic does not overflow, then verify the result lies within configured limits.

When converting a result to `int`, use `Math.toIntExact` instead of a narrowing cast:

```java
import java.nio.ByteBuffer;

long payloadLength = 100;
long totalBytes = RecordLayout.checkedRecordSize(8, payloadLength, 4);
int bufferSize = Math.toIntExact(totalBytes);
ByteBuffer buffer = ByteBuffer.allocate(bufferSize);
```

`Math.toIntExact` throws `ArithmeticException` if the value does not fit in an `int`. A cast like `(int) totalBytes` silently discards upper bits and produces an unrelated size.

## 4. Bounding Sizes Before Allocation

Never pass a length read from a file straight into memory allocation. Enforce a maximum limit aligned with domain requirements and application resources.

```java
import java.io.IOException;

static int validatePayloadLength(long payloadLength, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }
    if (payloadLength < 0) {
        throw new IOException("Negative payload length");
    }
    if (payloadLength > maxPayloadBytes) {
        throw new IOException("Payload exceeds configured limit");
    }
    return Math.toIntExact(payloadLength);
}
```

The limit should be small enough to protect the heap yet large enough for legitimate data. No single maximum fits all applications. Base it on real record sizes, concurrent reader counts, heap capacity, and parser processing behavior.

For large records, avoid requiring a single byte array holding the entire payload. Read in chunks, stream-process, or spool to a temporary file. Even when streaming, bound total byte count so a single record cannot run indefinitely.

### Aggregate Limits Matter More Than Per-Record Limits

A file can hold millions of small records. Even if every individual record is below `maxRecordBytes`, the total record count or aggregate size can still exhaust resources.

Consider separate bounds for:

- `maxRecordBytes`: maximum bytes in a single record.
- `maxRecords`: maximum records accepted in a single read or file.
- `maxFileBytes`: maximum file size per domain rules.
- `maxTotalPayloadBytes`: maximum cumulative payload for a batch or snapshot.
- `maxNestingDepth`: maximum nesting depth for structured payloads.

Check these limits incrementally during reading rather than waiting until the entire dataset has been allocated or parsed.

## 5. Reading Length Prefixes Safely

Suppose a format uses a 4-byte big-endian signed integer header for payload length. First read the full header, validate length and limits, and only then allocate the payload buffer.

```java
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;

static byte[] readRecord(DataInputStream input, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }

    int first = input.read();
    if (first == -1) {
        return null; // Clean EOF at record boundary
    }

    byte[] tail = new byte[3];
    input.readFully(tail); // EOF here means truncated header
    int length = (first << 24)
        | ((tail[0] & 0xff) << 16)
        | ((tail[1] & 0xff) << 8)
        | (tail[2] & 0xff);

    if (length < 0 || length > maxPayloadBytes) {
        throw new IOException("Invalid payload length: " + length);
    }

    byte[] payload = new byte[length];
    input.readFully(payload); // EOF here means truncated payload
    return payload;
}
```

Here, EOF before the first byte signals normal end-of-stream; EOF after a header or payload starts indicates an incomplete record. Using `readFully` guarantees a partial payload shorter than the declared length is never returned.

If the format uses an **unsigned** 4-byte length field, do not read directly into a signed `int` and treat negative values as negative lengths. Convert with `Integer.toUnsignedLong` first, check bounds, and then convert to `int`:

```java
static int checkedUnsignedLength(int rawLength, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }
    long length = Integer.toUnsignedLong(rawLength);
    if (length > maxPayloadBytes) {
        throw new IOException("Unsigned payload length exceeds limit: " + length);
    }
    return Math.toIntExact(length);
}
```

Never allocate based on an unsigned value prior to validation. A 32-bit unsigned value can exceed the maximum size of a Java array.

## 6. Checking Offsets and Remaining File Size

When reading records by position, besides checking length, verify the record region fits within the file's size.

```java
import java.io.EOFException;
import java.io.IOException;

static long checkedRecordEnd(
        long fileSize,
        long recordPosition,
        long headerBytes,
        long payloadBytes,
        long trailerBytes) throws IOException {
    if (fileSize < 0 || recordPosition < 0
            || headerBytes < 0 || payloadBytes < 0 || trailerBytes < 0) {
        throw new IOException("Negative size or position");
    }
    if (recordPosition > fileSize) {
        throw new EOFException("Record starts beyond end of file");
    }

    final long totalBytes;
    final long end;
    try {
        totalBytes = Math.addExact(
            Math.addExact(headerBytes, payloadBytes), trailerBytes);
        end = Math.addExact(recordPosition, totalBytes);
    } catch (ArithmeticException overflow) {
        throw new IOException("Record size or end offset overflow", overflow);
    }

    if (end > fileSize) {
        throw new EOFException("Record extends beyond end of file");
    }
    return end;
}
```

An equivalent check computes `remaining = fileSize - recordPosition` after verifying `recordPosition <= fileSize`, then compares total record size against `remaining`. Never compute `recordPosition + length` with unchecked addition because it can overflow before comparison.

File size can change if another process is writing. Checking `channel.size()` only captures a snapshot at the moment of the call. With concurrent writers, use locking or a snapshot protocol to prevent data from shifting between checking bounds and reading the payload.

## 7. Calculating Region Sizes and Record Offsets

For formats with a file header and fixed-size records:

\[
recordOffset = fileHeaderSize + recordIndex \times recordSize
\]

Validate each operand and use exact arithmetic:

```java
static long recordOffset(
        long fileHeaderSize,
        long recordIndex,
        long recordSize) {
    if (fileHeaderSize < 0 || recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }

    long relative = Math.multiplyExact(recordIndex, recordSize);
    return Math.addExact(fileHeaderSize, relative);
}
```

To calculate the expected size of `count` records:

```java
static long expectedFileSize(long headerSize, long count, long recordSize) {
    if (headerSize < 0 || count < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid file layout");
    }
    return Math.addExact(headerSize, Math.multiplyExact(count, recordSize));
}
```

After computing the size, compare it against file limits and storage capacity. `long` has a vast range, but not every filesystem or API supports file sizes up to `Long.MAX_VALUE`.

## 8. Encoding Payloads and Measuring Exact Byte Length

When the payload is text, encode before writing the length prefix. Example with UTF-8:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static byte[] encodeText(String value, int maxPayloadBytes) throws IOException {
    if (value == null || maxPayloadBytes < 0) {
        throw new IllegalArgumentException("Value and payload limit are required");
    }
    byte[] payload = value.getBytes(StandardCharsets.UTF_8);
    if (payload.length > maxPayloadBytes) {
        throw new IOException("Encoded text exceeds payload limit");
    }
    return payload;
}
```

`String.getBytes(Charset)` is convenient for creating byte arrays, though with some charsets unmappable characters are silently replaced. If lossless encoding is required, configure a `CharsetEncoder` with `CodingErrorAction.REPORT` and measure the encoded byte count.

Example of strict encoding:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeUtf8Strict(String value) throws CharacterCodingException {
    var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
    return encoder.encode(CharBuffer.wrap(value));
}
```

After encoding, `ByteBuffer.remaining()` holds the exact payload byte count ready to write. Check this byte count against limits before building the header. Never use `value.length()` as a length prefix.

Example writing an encoded payload to a file with a 4-byte header:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static void writeRecordAt(
        FileChannel channel,
        long position,
        byte[] payload,
        int maxRecordBytes) throws IOException {
    if (position < 0 || payload == null || maxRecordBytes < Integer.BYTES) {
        throw new IllegalArgumentException("Invalid position or record limit");
    }

    long totalBytes = Math.addExact((long) Integer.BYTES, payload.length);
    if (totalBytes > maxRecordBytes) {
        throw new IOException("Record exceeds configured limit");
    }
    // Check end offset before writing to avoid overflow mid-operation.
    Math.addExact(position, totalBytes);

    ByteBuffer header = ByteBuffer.allocate(Integer.BYTES)
        .order(ByteOrder.BIG_ENDIAN);
    header.putInt(payload.length).flip();
    writeFullyAt(channel, header, position);

    long payloadPosition = Math.addExact(position, Integer.BYTES);
    writeFullyAt(channel, ByteBuffer.wrap(payload), payloadPosition);
}

static void writeFullyAt(FileChannel channel, ByteBuffer source, long position)
        throws IOException {
    if (position < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Positional write made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

This snippet uses a signed 4-byte length and bounds total record size including the header. It checks for overflow before writing, though the two separate writes for header and payload can still stop mid-way. For atomic record publication, write to a temporary region/file and use a suitable commit protocol; size checks do not substitute for atomicity.

Note that `DataOutputStream.writeUTF` uses Modified UTF-8 with its own 16-bit length limit of 65,535 bytes. It is not equivalent to an arbitrary length-prefixed UTF-8 format. If using `writeUTF`, conform strictly to Java's Modified UTF-8 format; for cross-language compatibility, define your own explicit encoding and length prefix.

## 9. Sizing Arrays and Nested Structures

Overflow does not occur only in length prefixes. For example, a record containing `itemCount` items of 12 bytes each:

```java
static long checkedItemsBytes(long itemCount, long bytesPerItem) {
    if (itemCount < 0 || bytesPerItem < 0) {
        throw new IllegalArgumentException("Negative count or element size");
    }
    return Math.multiplyExact(itemCount, bytesPerItem);
}
```

If each item also holds nested strings or sub-arrays, accumulate total sizes using `Math.addExact`. Validate item counts before creating collections or arrays; an oversized count can exhaust memory even when individual elements are tiny.

For nested structures, enforce both maximum depth and cumulative byte budgets. Checking fields individually is insufficient: a payload with thousands of fields—each under its individual limit—can still exceed total memory bounds.

## 10. Handling Length Errors and Recovery

When encountering an invalid length, never try to keep reading by guessing where the next record begins. If a length prefix is corrupted, payload boundaries are unreliable. Skipping an arbitrary number of bytes can trick the parser into interpreting payload data as a new header.

A sound handling policy includes:

1. Reject the record if length is negative, exceeds bounds, or causes offset overflow.
2. Preserve the source file intact for investigation; never overwrite original data with partially parsed output.
3. Log offset, length value, format version, and rejection reason; avoid logging sensitive payload content.
4. If records contain per-record checksums or magic numbers, verify them to confirm boundaries before proceeding.
5. For critical snapshots, retain the previous version or recover from a verified backup.
6. Resume reading after an error only when the format defines an explicit, tested resynchronization mechanism.

A record with a passing checksum can still violate business length limits. Conversely, a checksum mismatch does not pinpoint which byte changed. Checksums, size limits, and semantic validation complement one another; none replaces the others.

## 11. Testing Boundaries and Overflow

Test values right at the boundaries, not just typical cases:

| Input | Expected Result |
|---|---|
| Length equal to 0 | Accepted or rejected per published format spec |
| Length at maximum limit | Processed if aggregate limits also permit |
| Length one byte over limit | Rejected before allocation |
| Negative length in signed format | Rejected |
| Unsigned 32-bit field with high bit set | Converted to `long`, compared against limit before narrowing |
| Partial header bytes at EOF | Reported as truncated header |
| Payload shorter than declared length | Reported as truncated record |
| `header + payload + trailer` overflow | Detected by `Math.addExact` |
| `count * recordSize` overflow | Detected by `Math.multiplyExact` |
| Offset + total length overflow | Rejected before reading/writing |
| Valid `long` size exceeding `int` | Rejected by `Math.toIntExact` before buffer allocation |
| Batch total exceeds limit despite valid records | Rejected or halted before resource exhaustion |

Example JUnit tests for addition and multiplication:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RecordSizeTest {
    @Test
    void calculatesNormalRecordSize() {
        assertEquals(116, RecordLayout.checkedRecordSize(8, 100, 8));
    }

    @Test
    void rejectsAdditionOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.addExact(Long.MAX_VALUE, 1));
    }

    @Test
    void rejectsMultiplicationOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.multiplyExact(Long.MAX_VALUE, 2));
    }

    @Test
    void rejectsLongToIntOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
    }
}
```

These tests verify arithmetic checks. Also add file integration tests: write records, read back, truncate headers/payloads, corrupt lengths, corrupt checksums, and restart after partial writes.

## 12. Record Size Design Checklist

- Has the format specified whether length is measured in bytes or characters?
- Are width, signedness, and byte order of the length field defined?
- Are maximum limits set per record, per file, and per batch?
- Is length validated before allocating memory?
- Do all additions, multiplications, and offset calculations use overflow-checked arithmetic?
- Is `long`-to-`int` narrowing checked before creating arrays or `ByteBuffer`?
- Is `recordPosition + recordSize` verified within file size without overflowing?
- Is EOF at a record boundary distinguished from EOF mid-header or mid-payload?
- Are aggregate resource budgets enforced for collections and nested structures?
- When an invalid length is encountered, does the application preserve source data and follow explicit recovery/resync rules?
- Are boundary values, overflows, and mid-record crashes tested?

## Conclusion

Record lengths govern how parsers locate boundaries, allocate memory, and compute offsets. Every length field must be checked for signedness, bounds, and completeness before use. Use `Math.addExact`, `Math.multiplyExact`, and `Math.toIntExact` to catch overflow, then enforce application resource limits. On read, confirm the record span fits within the file size and distinguish valid EOF from truncated data. These checks protect file formats against corrupted data, malformed inputs, and arithmetic bugs before they compromise durable data.
