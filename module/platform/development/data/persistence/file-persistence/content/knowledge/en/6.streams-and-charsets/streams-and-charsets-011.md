# Reading and Writing Binary Data with Explicit Types and Byte Order

When persisting data in binary form, an application writes bytes directly instead of converting content into human-readable text. This suits structured records, numeric data, index files, program-to-program interchange formats, or data requiring compact, predictable representation sizes. However, a sequence of bytes does not self-describe which bytes form an integer, whether that integer is signed, how many bytes it uses, or in what order they are arranged.

A reliable binary format must explicitly define field layout, data types, sizes, numeric representations, byte order (endianness), string encoding, length handling, and versioning. In Java, you can implement these conventions using byte streams, `DataInputStream`, `DataOutputStream`, `ByteBuffer`, and `FileChannel`.

After this lesson, you will be able to:

- Distinguish binary data from text data and explain why explicit byte formatting is required.
- Choose appropriate field types and sizes for records.
- Explain big-endian and little-endian byte order.
- Write and read primitive types using `DataOutputStream` and `DataInputStream`.
- Set byte order explicitly when working with `ByteBuffer`.
- Handle short reads, invalid field lengths, and truncated data.
- Design headers, versions, and validation rules so a format can evolve safely.

## 1. What is binary data?

Computers store and transmit data as bytes. One byte consists of eight bits, representing 256 distinct values from `0` to `255`. The meaning of a byte sequence depends on the convention the program uses to interpret it.

For example, four bytes:

    00 00 01 2C

could be interpreted as:

- A 32-bit integer with value `300`, if big-endian.
- A sequence of four control characters or characters under some charset.
- Four independent one-byte fields.
- Part of an image, audio stream, or another binary format.

There is no unique interpretation without knowing the format. Two programs exchange data accurately only when they agree on how bytes are partitioned and how each field is interpreted.

### 1.1. Text vs. binary

For text, an application converts characters to bytes using a charset such as UTF-8. For example, the character `A` encodes to byte `41` in hexadecimal. On read, the program must use the exact same charset convention to decode.

For binary data, the program writes bytes directly representing integers, floating-point numbers, flags, type codes, or arbitrary byte payloads. Never route numeric values through text representations if the format specifies a concrete binary encoding.

A file can contain both kinds of fields. For example, a header may hold a magic number and binary integers while a name field is encoded in UTF-8. The format must specify the exact boundary and encoding of each field.

### 1.2. A binary format is a contract

A binary format is a contract between writer and reader. The contract should answer:

- In what order do fields appear?
- How many bytes does each field take?
- Are integers signed or unsigned?
- Do multi-byte numbers use big-endian or little-endian?
- Which representation do floating-point numbers use?
- Which charset do strings use, and is length counted in bytes or characters?
- Does a record include a header, version, total length, or checksum?
- How does the reader handle unsupported versions, missing fields, or trailing extra bytes?

If these questions go unanswered, the format easily develops implicit ties to one Java implementation and becomes hard to keep compatible across application versions or other programming languages.

## 2. Choosing field types and sizes

Every field needs a well-defined representation. Do not merely write "number" or "string" in format documentation; specify bit width, signedness, and encoding rules.

| Meaning | Common representation | Size | Notes |
| --- | --- | ---: | --- |
| Flags or small codes | 8-bit integer | 1 byte | Specify valid range and unused bits |
| Small counts | 16-bit integer | 2 bytes | Specify signed or unsigned |
| 32-bit counters or codes | 32-bit integer | 4 bytes | Java `int` is signed |
| Timestamps or large values | 64-bit integer | 8 bytes | Define units, e.g., milliseconds |
| Fractional measurements | IEEE 754 binary32 or binary64 | 4 or 8 bytes | Use `float` or `double` per precision needs |
| Strings | Bytes in chosen charset | Variable | Specify length framing and decode-error policy |
| Arbitrary data | Byte sequence | Variable | Specify length, bounds, and field semantics |

Java provides primitives `byte`, `short`, `int`, `long`, `float`, `double`, `char`, and `boolean`. These primitives do not form a complete schema on their own. The format must still specify how each value is written and read back.

### 2.1. Signed integers

Java's `short`, `int`, and `long` use two's complement representation. For a 32-bit field, signed values range over:

\[
-2^{31} \leq n \leq 2^{31}-1
\]

If a format specifies a 32-bit signed integer, use `writeInt` and `readInt`. If a format specifies an 8-bit or 16-bit unsigned integer, Java provides read methods such as `readUnsignedByte` and `readUnsignedShort`, returning results as `int`.

For example, a byte whose highest bit is `1` is interpreted by Java's `byte` as negative. If that byte is an 8-bit unsigned code, widen it to the range `0..255`:

    int value = Byte.toUnsignedInt((byte) 0xE2);
    System.out.println(value); // 226

For 32-bit unsigned integers, widen `int` to `long`:

    long unsignedValue = Integer.toUnsignedLong(rawInt);

Never interpret an unsigned field as a smaller signed type and ignore overflow.

### 2.2. Floating-point numbers

Java represents `float` as IEEE 754 binary32 and `double` as IEEE 754 binary64. When writing floating-point values, the format should state bit width and rules for special values such as NaN, positive infinity, negative infinity, and negative zero.

When business logic handles currency or values requiring exact comparison in minor units, store integers such as cents or smallest currency units rather than `float`/`double`. For instance, storing `amountMinorUnits` as `long` avoids binary rounding errors in financial calculations.

### 2.3. Boolean and char

`DataOutput.writeBoolean` writes one byte: `1` for true and `0` for false. On read, `DataInput.readBoolean` treats any non-zero byte as true. If the format mandates accepting strictly `0` and `1`, the reader must inspect the raw byte itself rather than calling `readBoolean` alone.

Java's `char` is a 16-bit UTF-16 code unit, which does not always correspond to a complete Unicode character. If a field stores text, specify a charset and byte length, typically UTF-8. If a format genuinely requires a 16-bit UTF-16 code unit, specify byte order explicitly.

## 3. Byte order: big-endian and little-endian

A multi-byte field must specify whether the most significant byte is written first or last. This rule is called byte order (endianness).

- **Big-endian:** the most significant byte is written first.
- **Little-endian:** the least significant byte is written first.

Consider the 32-bit value `0x01020304` in hexadecimal:

| Order | Byte 1 | Byte 2 | Byte 3 | Byte 4 |
| --- | --- | --- | --- | --- |
| Big-endian | `01` | `02` | `03` | `04` |
| Little-endian | `04` | `03` | `02` | `01` |

Byte order affects only how bytes are ordered inside a multi-byte value. It does not reverse the entire file or reorder fields within a record.

### 3.1. Choosing one convention for the format

No byte order is universally right for all formats. Many network protocols and file formats choose big-endian; some formats or data structures choose little-endian. What matters is that the format mandates a single convention.

Never use the CPU's native byte order as a file convention. The same file must read identically on machines with different architectures. Specify `BIG_ENDIAN` or `LITTLE_ENDIAN` in the specification and configure APIs accordingly.

### 3.2. Single-byte fields have no endianness

A single byte has no internal byte order to swap, so endianness does not apply to one-byte fields. It still applies to 16-, 32-, and 64-bit fields or other multi-byte values.

If a record contains a one-byte `version` field, a one-byte `flags` field, and an eight-byte `timestamp` field, byte order only needs to be specified for `timestamp`; field ordering within the record must still be defined separately.

## 4. Reading and writing bytes with InputStream and OutputStream

`InputStream` reads byte data; `OutputStream` writes byte data. These are the appropriate base classes when the format manages its own byte layout.

Example writing a byte array:

    byte[] header = {
        0x52, 0x45, 0x43, 0x31
    };

    try (OutputStream out = Files.newOutputStream(path)) {
        out.write(header);
    }

Example reading data:

    try (InputStream in = Files.newInputStream(path)) {
        byte[] buffer = new byte[4096];
        int count;
        while ((count = in.read(buffer)) != -1) {
            processBytes(buffer, 0, count);
        }
    }

`InputStream.read(byte[])` may return fewer bytes than the array length even before reaching the end of the stream. The reader must process only the exact number of bytes returned. Never assume a single `read` call fills the buffer.

### 4.1. Reading an entire field

If a format requires exactly N bytes for a field, loop until enough bytes are read or EOF occurs:

    static void readExactly(InputStream in, byte[] target)
            throws IOException {
        int offset = 0;
        while (offset < target.length) {
            int count = in.read(target, offset, target.length - offset);
            if (count < 0) {
                throw new EOFException("Data was truncated");
            }
            offset += count;
        }
    }

With `DataInput`, you can use `readFully(byte[])`, which keeps reading until enough bytes arrive or throws `EOFException`.

### 4.2. Distinguishing EOF from truncated data

EOF can be normal when a file ends right at a record boundary, or an error when a file ends mid-field. The format must tell the reader whether more data is expected.

For instance, if a file contains strictly one record, missing bytes in the header or payload indicate corrupted data. If a file holds a sequence of records, provide a record count, total length, or header-reading rule that lets the reader detect EOF cleanly at record boundaries.

Never use `InputStream.available()` to determine remaining file bytes or decide whether reading is finished. That method only estimates bytes readable without blocking.

## 5. Using DataOutputStream and DataInputStream

`DataOutputStream` and `DataInputStream` provide methods to write and read primitive data types according to Java conventions. Multi-byte numeric methods on `DataOutput` write in big-endian; the matching `DataInput` methods read in the same order.

Common method pairs:

| Write | Read | Byte count |
| --- | --- | ---: |
| `writeByte` | `readByte` or `readUnsignedByte` | 1 |
| `writeShort` | `readShort` or `readUnsignedShort` | 2 |
| `writeInt` | `readInt` | 4 |
| `writeLong` | `readLong` | 8 |
| `writeFloat` | `readFloat` | 4 |
| `writeDouble` | `readDouble` | 8 |
| `writeBoolean` | `readBoolean` | 1 |

Example:

    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(path)))) {
        out.writeInt(300);
        out.writeLong(1_700_000_000_000L);
        out.writeBoolean(true);
    }

    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        int count = in.readInt();
        long createdAt = in.readLong();
        boolean active = in.readBoolean();
    }

The reader must invoke methods in the exact order and types used by the writer. If the writer calls `writeLong` but the reader calls `readInt`, all subsequent bytes will be misaligned across field boundaries.

### 5.1. DataOutputStream always writes multi-byte numbers in big-endian

`DataOutputStream` has no option to switch to little-endian. That is a fixed contract for `writeShort`, `writeInt`, `writeLong`, `writeFloat`, and `writeDouble`.

If the format requires big-endian, this is a straightforward choice. If the format requires little-endian, use `ByteBuffer` with `ByteOrder.LITTLE_ENDIAN` or encode individual bytes manually with tested logic.

### 5.2. Be careful with writeUTF

`DataOutputStream.writeUTF` does not write standard UTF-8 strings. It uses **Modified UTF-8** with a Java-defined 16-bit length prefix. Modified UTF-8 encodes null characters and UTF-16 code units differently.

`DataInputStream.readUTF` reads that exact format. Both methods are appropriate when both sides explicitly agree on Java Modified UTF-8, but should never be used as a general-purpose UTF-8 writer for interoperating with external systems.

When standard UTF-8 is required, encode the string to bytes using `StandardCharsets.UTF_8`, write the byte length per your chosen convention, and then write the byte array.

## 6. Example of a structured binary record format

Suppose an application needs to persist simple payment records. We define version 1 of the format as follows:

| Field | Format type | Size | Convention |
| --- | --- | ---: | --- |
| Magic | 32-bit integer | 4 bytes | Value `0x52454331` (ASCII `REC1`), big-endian |
| Version | Unsigned 8-bit | 1 byte | Currently `1` |
| Flags | Unsigned 8-bit | 1 byte | Undefined bits must be `0` |
| ID length | Unsigned 16-bit | 2 bytes | Big-endian, counted in UTF-8 bytes |
| Created at | Signed 64-bit | 8 bytes | Milliseconds since Unix epoch, big-endian |
| Amount | Signed 64-bit | 8 bytes | Minor currency units, big-endian |
| ID | UTF-8 bytes | Per ID length | Standard UTF-8, no null terminator |

The fixed header is 24 bytes long. Following the header is the ID string with the byte length stored in `ID length`.

### 6.1. Writing a record

The following code uses `DataOutput` to make field order explicit. `DataOutputStream` implements this interface and writes multi-byte values in big-endian.

    static final int MAGIC = 0x52454331;
    static final int VERSION = 1;
    static final int MAX_ID_BYTES = 1024;

    static void writeRecord(
            DataOutput out,
            String id,
            long createdAtEpochMillis,
            long amountMinorUnits) throws IOException {

        byte[] idBytes = id.getBytes(StandardCharsets.UTF_8);
        if (idBytes.length == 0 || idBytes.length > MAX_ID_BYTES) {
            throw new IOException("Invalid ID length");
        }

        out.writeInt(MAGIC);
        out.writeByte(VERSION);
        out.writeByte(0); // Flags currently unused
        out.writeShort(idBytes.length);
        out.writeLong(createdAtEpochMillis);
        out.writeLong(amountMinorUnits);
        out.write(idBytes);
    }

Calling code owns and closes the stream:

    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(path)))) {
        writeRecord(out, "customer-001", 1_700_000_000_000L, 2599L);
    }

Length is computed from `idBytes.length`—the UTF-8 byte count, not the Java string's character count. A single character can span multiple bytes in UTF-8.

### 6.2. Reading and validating a record

When reading data from a file, validate magic, version, flags, and length before using those fields. Never allocate an array from an unchecked arbitrary length read from a file.

    static BinaryRecord readRecord(DataInput in) throws IOException {
        int magic = in.readInt();
        if (magic != MAGIC) {
            throw new IOException("Invalid magic number");
        }

        int version = in.readUnsignedByte();
        if (version != VERSION) {
            throw new IOException("Unsupported version: " + version);
        }

        int flags = in.readUnsignedByte();
        if (flags != 0) {
            throw new IOException("Unsupported flags present");
        }

        int idLength = in.readUnsignedShort();
        if (idLength == 0 || idLength > MAX_ID_BYTES) {
            throw new IOException("Invalid ID length: " + idLength);
        }

        long createdAtEpochMillis = in.readLong();
        long amountMinorUnits = in.readLong();

        byte[] idBytes = new byte[idLength];
        in.readFully(idBytes);

        String id;
        try {
            id = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(idBytes))
                .toString();
        } catch (CharacterCodingException e) {
            throw new IOException("ID is not valid UTF-8", e);
        }

        return new BinaryRecord(id, createdAtEpochMillis, amountMinorUnits);
    }

This code assumes `BinaryRecord` is an application domain type with a constructor taking the three parsed values. Required imports for the example include:

    import java.io.DataInput;
    import java.io.DataOutput;
    import java.io.IOException;
    import java.nio.ByteBuffer;
    import java.nio.charset.CharacterCodingException;
    import java.nio.charset.CodingErrorAction;
    import java.nio.charset.StandardCharsets;

`readFully` ensures all bytes of the ID are read. If the file ends mid-ID, the method throws `EOFException`, detecting a truncated record rather than silently creating an incomplete string.

### 6.3. Reading a record from a file

    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        BinaryRecord record = readRecord(in);
        System.out.println(record);
    }

This example reads a single record. If a file holds a sequence of records, the format needs rules to determine boundaries and counts. You can store a record count in the header, store a total byte length per record, or use a container format with explicit framing.

## 7. Using ByteBuffer to specify byte order

`ByteBuffer` lets you read and write multiple numeric types directly within a buffer. The default byte order of `ByteBuffer` is big-endian; always set it explicitly so the code reflects the format contract.

Example writing an int and a long in little-endian:

    ByteBuffer buffer = ByteBuffer.allocate(12)
        .order(ByteOrder.LITTLE_ENDIAN);

    buffer.putInt(0x01020304);
    buffer.putLong(123456789L);

    buffer.flip();

After `flip()`, the buffer switches from write mode to read mode. You can read values back in the same order:

    int magic = buffer.getInt();
    long value = buffer.getLong();

`putInt`, `putLong`, `getInt`, and `getLong` honor the byte order currently configured on the buffer. If writer and reader use different byte orders, decoded values will be wrong even when the byte count matches.

### 7.1. Concrete byte example

    ByteBuffer big = ByteBuffer.allocate(4)
        .order(ByteOrder.BIG_ENDIAN);
    big.putInt(0x01020304);

    ByteBuffer little = ByteBuffer.allocate(4)
        .order(ByteOrder.LITTLE_ENDIAN);
    little.putInt(0x01020304);

After writing, the bytes in each buffer are:

| Buffer | Byte contents |
| --- | --- |
| Big-endian | `01 02 03 04` |
| Little-endian | `04 03 02 01` |

This serves as a simple test vector to verify byte order. You can call `buffer.get(index)` to inspect individual bytes without altering the current read position.

### 7.2. Position, limit, and flip

`ByteBuffer` tracks three key metrics:

- `capacity`: total buffer capacity.
- `position`: next index to read or write.
- `limit`: current bound of readable data or writable space.

After writing data into the buffer, call `flip()` to set limit to position and reset position to `0`. After reading, call `clear()` to prepare the entire buffer for reuse, or `compact()` to retain unread data and shift it to the start of the buffer.

Reading a multi-byte type when the buffer lacks enough remaining data throws `BufferUnderflowException`. Writing past the limit throws `BufferOverflowException`. Check available bytes or buffer layout before operating.

## 8. Combining ByteBuffer with FileChannel

`FileChannel` supports reading and writing data via `ByteBuffer`. This API is useful when controlling file offsets, processing blocks, or integrating with data synchronization.

Example writing a 12-byte big-endian header:

    ByteBuffer header = ByteBuffer.allocate(12)
        .order(ByteOrder.BIG_ENDIAN);
    header.putInt(0x52454331);
    header.putInt(1); // Version or type code defined as 32-bit
    header.putInt(300);
    header.flip();

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        while (header.hasRemaining()) {
            channel.write(header);
        }
    }

A single `FileChannel.write` call may write fewer bytes than remain. The `while (header.hasRemaining())` loop continues until the full buffer is written.

Example reading an entire header:

    ByteBuffer header = ByteBuffer.allocate(12)
        .order(ByteOrder.BIG_ENDIAN);

    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new EOFException("Header was truncated");
            }
        }
    }

    header.flip();
    int magic = header.getInt();
    int version = header.getInt();
    int recordCount = header.getInt();

The loop above assumes blocking `FileChannel` file reads. With non-blocking channels, `read` can return `0` when no data is ready; the application must coordinate with a selector or wait mechanism instead of spinning in a tight busy loop.

### 8.1. Reading a variable-length field

Suppose the header specifies a payload of `payloadLength` bytes. Before allocating, validate bounds:

    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Invalid payload length");
    }

    ByteBuffer payload = ByteBuffer.allocate(payloadLength);
    while (payload.hasRemaining()) {
        int count = channel.read(payload);
        if (count < 0) {
            throw new EOFException("Payload was truncated");
        }
    }
    payload.flip();

Limits must derive from format requirements and application resource budgets. Never pass a raw length read from an untrusted file straight into an array or buffer allocation.

## 9. Conventions for strings and variable-length fields

Strings have no single universal binary representation. A format must specify:

1. Charset, such as UTF-8.
2. Whether length is measured in bytes or characters.
3. Whether length uses a fixed-width field or a variable-length encoding.
4. Maximum accepted length.
5. How malformed byte sequences are handled.

A common approach uses a 16-bit or 32-bit length prefix followed by UTF-8 bytes:

    byte[] textBytes = text.getBytes(StandardCharsets.UTF_8);
    if (textBytes.length > MAX_TEXT_BYTES) {
        throw new IOException("String too long");
    }

    out.writeInt(textBytes.length); // 32-bit big-endian length
    out.write(textBytes);

The reader must validate length before allocating:

    int length = in.readInt();
    if (length < 0 || length > MAX_TEXT_BYTES) {
        throw new IOException("Invalid string length");
    }

    byte[] textBytes = new byte[length];
    in.readFully(textBytes);
    String text = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(textBytes))
        .toString();

The decoding snippet can throw `CharacterCodingException`; the enclosing method should declare it or translate it into an appropriate format error.

When using a 16-bit unsigned length field, check that the value lies in `0..65535` before calling `writeShort`. `writeShort` writes the low 16 bits; it does not automatically reject values exceeding the format's unsigned range.

## 10. Headers, versions, and compatibility

A long-lived binary format should include a header so readers can identify the data and determine how to interpret it.

A header typically includes:

- **Magic number:** a fixed byte sequence or integer identifying the file type.
- **Version:** format version number.
- **Flags:** defined feature toggle bits.
- **Record count or total length:** when data boundaries must be bounded upfront.
- **Checksum or hash:** when the format requires corruption detection.

The reader should verify the magic number before interpreting subsequent fields. If a version is unsupported, fail with a clear error or dispatch to an implemented compatibility reader. Never guess the format from file size or attempt to keep reading with the current schema.

When evolving a format:

- Preserve the meaning of previously published fields.
- Use reserved bits strictly according to defined rules.
- Define how readers handle unknown fields.
- Never alter byte order between versions without an explicit indicator.
- For breaking changes, increment the version or define a new container format.

Even a versioned format needs a compatibility policy: whether newer applications read older versions, what older applications do upon encountering a newer version, and whether data migrations are safe if interrupted.

## 11. Verifying correctness of binary data

Round-trip testing (write then read back) is necessary but insufficient. If both writer and reader share the same bug regarding byte order or field width, round-trip tests still pass while the file remains incompatible with other systems.

Include the following test categories:

### 11.1. Fixed byte test vectors

Pick an easily recognizable value such as `0x01020304`, write down the expected bytes beforehand, and compare against actual output:

    byte[] expected = {
        0x01, 0x02, 0x03, 0x04
    };

    ByteBuffer buffer = ByteBuffer.allocate(4)
        .order(ByteOrder.BIG_ENDIAN);
    buffer.putInt(0x01020304);

    if (!Arrays.equals(expected, buffer.array())) {
        throw new AssertionError("Wrong byte order");
    }

Fixed test vectors catch cases where writer and reader accidentally agree on the wrong convention.

### 11.2. Boundary cases

Test values at the boundaries of each data type:

- `0`, `1`, maximum and minimum signed integer values.
- Maximum unsigned value permitted by the format.
- Empty strings, max-length strings, and strings with multi-byte UTF-8 characters.
- Empty payloads and payloads at the allowed limit.
- Special floating-point values if supported by the format.

### 11.3. Malformed data and truncated files

The reader must be tested against:

- Incorrect magic numbers.
- Unsupported versions.
- Flags with undefined bits set.
- Negative lengths, oversized lengths, or lengths exceeding remaining bytes.
- Invalid UTF-8 sequences.
- Files ending mid-header or mid-payload.
- Trailing extra bytes after the final record if disallowed by the format.

These scenarios must produce explicit format errors. Avoid falling back to defaults or returning seemingly valid records with missing fields.

### 11.4. Cross-implementation compatibility tests

If files are exchanged with external applications, create independent test vectors or a reference program in another language. Both implementations must parse the same fixed byte sequence to identical values. This is especially critical for unsigned integers, floating-point numbers, charsets, and endianness.

## 12. Binary I/O and file durability

A valid byte format does not by itself guarantee atomic writes or crash durability. Distinguish three problem layers:

- **Format:** whether bytes are interpreted accurately per the schema.
- **Integrity:** whether content is missing, altered, or corrupted.
- **Durability:** whether data is synced to the device and can survive crashes.

For critical records, the persistence workflow can write binary content to a temporary file, verify the result, call an appropriate synchronization mechanism on `FileChannel` when high durability is required, and move the temporary file to the target name with `ATOMIC_MOVE` if supported by the provider. Rename atomicity and power-loss durability are separate guarantees; verify behavior on the target OS, filesystem, and storage hardware.

Checksums or hashes detect unexpected content modifications. However, checksums cannot repair corrupted data and do not replace backups. Backups must preserve all bytes, necessary metadata, and version details so data can be read back with an appropriate decoder.

## 13. Putting it together: writing and reading a little-endian header

This short example illustrates writing a header with `ByteBuffer` in little-endian and reading it back using the same convention:

    import java.nio.ByteBuffer;
    import java.nio.ByteOrder;

    public class LittleEndianHeader {
        public static void main(String[] args) {
            ByteBuffer output = ByteBuffer.allocate(8)
                .order(ByteOrder.LITTLE_ENDIAN);

            output.putInt(0x01020304);
            output.putInt(300);

            byte[] bytes = output.array();

            ByteBuffer input = ByteBuffer.wrap(bytes)
                .order(ByteOrder.LITTLE_ENDIAN);

            int marker = input.getInt();
            int count = input.getInt();

            System.out.printf("marker=%08X, count=%d%n", marker, count);
        }
    }

If you change the reading buffer's byte order to big-endian, the read values change. This demonstrates that byte order is part of the format and must be configured consistently across all readers and writers.

## 14. Key principles to remember

- Treat a binary format as an explicit byte contract between writer and reader.
- Document type, bit width, signedness, field ordering, and byte order.
- Endianness governs only byte ordering within a multi-byte value.
- `DataOutputStream` and `DataInputStream` use big-endian for primitive methods.
- Use `ByteBuffer.order(ByteOrder.BIG_ENDIAN)` or `LITTLE_ENDIAN` to make the convention explicit.
- Never assume a single `InputStream.read` or `FileChannel.read` returns enough data.
- Use `readFully` or a loop to obtain all defined bytes.
- Validate lengths before allocating memory or reading payloads.
- Specify charset and byte length for strings; never confuse `writeUTF` with standard UTF-8.
- Use magic numbers, versions, flags, and checksums when formats require identification, evolution, or corruption checks.
- Test using fixed byte vectors, boundary values, malformed data, and independent readers.
- Distinguish format correctness from write atomicity and file durability.

When data types and byte order are defined explicitly, binary files can be read reliably across runs, application versions, and platforms. This lays the foundation for building Java data stores that support dependable inspection, migration, backup, and recovery.
