# Testing Empty, Large, Invalid-Length, and Checksum-Corrupted Records

File stores typically write data as frames or records containing a header, payload, and checksum/CRC. The parser must handle valid data as well as truncated data, tampered lengths, oversized payloads, and mismatched checksums. This is a critical trust boundary: files can be corrupted by crashes, storage faults, write bugs, incompatible format versions, or intentionally crafted inputs.

A safe parser never allocates memory using an unverified length, never treats mid-record EOF as normal termination, never ignores checksum mismatches, and never silently alters data upon detecting an error. Test suites must prove that boundary cases are classified clearly, do not trigger excessive allocations, do not hang, do not misread the next record, and do not corrupt committed state.

## Distinguishing empty records from empty files

Two scenarios carry different meanings:

- **Empty file:** contains zero bytes. If the file is expected to hold exactly one record, this is a missing-record error. When reading a multi-record log, EOF on a record boundary may be a normal termination.
- **Record with an empty payload:** the frame still has a header, length equal to 0, and a valid checksum. This can be a valid record, such as a tombstone, heartbeat, or payloadless event.

Do not use a payload length of 0 to represent a missing file. If the application permits empty records, the parser must verify the header and CRC just like any other record.

| Input | Expected outcome |
|---|---|
| Zero-byte file where API requires one record | `EMPTY_FILE` |
| Log stream hits EOF cleanly at record boundary | Normal termination |
| Valid frame with payload length = 0 | Valid record if permitted by schema |
| Partial header followed by EOF | `TRUNCATED_HEADER` |
| Valid header, payload missing bytes | `TRUNCATED_PAYLOAD` |
| Complete payload, CRC missing bytes | `TRUNCATED_CHECKSUM` |

If the business schema forbids empty payloads, that is a schema-layer validation error, distinct from a framing error. Keeping the two layers separate improves root-cause diagnosis.

## Designing a frame with length and CRC

For a clear testing baseline, use an illustrative format:

| Field | Size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Identifies the file format |
| Version | 1 byte | Framing version |
| Flags | 1 byte | Defined flags |
| Payload length | 4 bytes | Payload byte count, big-endian |
| Sequence | 8 bytes | Record sequence, non-negative |
| Payload | 0 to 1 MiB | Record content |
| CRC32C | 4 bytes | CRC over header and payload |

The header is 18 bytes and the CRC trailer is 4 bytes. The maximum payload limit in this example is 1 MiB. This is a format bound enforced by the application, not a bound inferred from the file itself.

~~~text
+----------+---------+-------+---------------+----------+---------+---------+
| Magic 4B | Ver 1B  |Flags  | Length 4B     | Seq 8B   |Payload  | CRC 4B  |
+----------+---------+-------+---------------+----------+---------+---------+
|<-------------------- Header 18 bytes ---------------->|           |
~~~

`CRC32C` detects accidental byte errors. It is not a cryptographic hash and does not defend against an active attacker modifying the payload and recomputing the CRC. If data origin authentication against an adversary capable of altering files is needed, use an HMAC or digital signature over metadata/payload per the threat model.

The CRC must be computed over the exact same byte range by writer and reader. In this format, the CRC covers the entire header (magic/version/flags/length/sequence) and payload; it excludes the CRC field itself.

## Errors the parser must detect

### Negative or invalid length

If a length is read into a signed Java `int`, any value with the high bit set becomes negative. The parser must reject it before allocating. If the format uses unsigned lengths, read into a `long` and check bounds before casting to `int`.

### Out-of-bounds length

Never call `allocate(length)` immediately after reading the header. Check negative length, format limits, configured limits, and resource limits first. A file can declare a multi-gigabyte payload while actually containing only a few bytes; if the parser allocates before validating, a corrupted record can trigger `OutOfMemoryError`.

### Truncated records

EOF mid-header, mid-payload, or mid-checksum represent distinct failures. Never treat every EOF as normal log termination. Only EOF encountered before reading any byte of a new header is a clean record boundary.

### Trailing bytes or multiple records

A snapshot file defined to hold a single record must reject trailing bytes after the frame. An append-only log can contain consecutive frames, so a log parser reads the next frame rather than treating the remainder as trailing garbage. The rule depends on the file's contract.

### Checksum mismatch

A bad CRC can result from a modified payload, modified header, partial write, or hardware fault. Never return the payload to the caller as a valid record. Record the offset/sequence and classify the error; in a log, never skip over a corrupted mid-log record and continue replaying later events.

## Safe validation order

A parser should execute steps in order:

1. Read the fixed-size header completely; if EOF occurs before the first byte, return clean EOF; if EOF occurs later, report a truncated header.
2. Validate magic and version.
3. Validate that flags are supported.
4. Read length and sequence.
5. Reject negative length, length exceeding `MAX_PAYLOAD`, and invalid sequence.
6. Compute total required size using `long` or overflow-checked arithmetic.
7. Only after the checks above, allocate the payload buffer.
8. Read the full payload; EOF mid-payload is a truncated payload.
9. Read the full CRC; EOF mid-CRC is a truncated checksum.
10. Recompute the CRC and compare.
11. Return the record only after the CRC matches.
12. Apply schema/semantic validation at the next layer.

Never let the parser allocate based on a file-supplied length before bounds checking. Never deserialize arbitrary objects from a byte stream. Parse bounded primitives and validate schemas before instantiating domain objects.

## Java example: bounded parser with error classification

The following code uses blocking channels, big-endian byte order, and `CRC32C`. `readNext` returns `null` only when EOF occurs before the first byte of a new header. All mid-frame EOF conditions throw `CorruptRecordException`.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.ReadableByteChannel;
import java.util.zip.CRC32C;

record StoredRecord(long sequence, byte[] payload) {
    StoredRecord {
        if (payload == null) {
            throw new IllegalArgumentException("payload must not be null");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class CorruptRecordException extends IOException {
    private final String code;

    CorruptRecordException(String code, String message) {
        super(message);
        this.code = code;
    }

    String code() {
        return code;
    }
}

final class RecordCodec {
    static final int MAGIC = 0x46505231;
    static final byte VERSION = 1;
    static final byte FLAGS = 0;
    static final int HEADER_SIZE = 18;
    static final int CRC_SIZE = 4;
    static final int MAX_PAYLOAD = 1024 * 1024;

    private RecordCodec() {}

    static byte[] encode(long sequence, byte[] payload)
            throws IOException {
        if (sequence < 0 || payload == null
                || payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid record");
        }

        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        header.putInt(MAGIC);
        header.put(VERSION);
        header.put(FLAGS);
        header.putInt(payload.length);
        header.putLong(sequence);

        byte[] headerBytes = header.array();
        CRC32C crc = new CRC32C();
        crc.update(headerBytes, 0, headerBytes.length);
        crc.update(payload, 0, payload.length);

        int frameSize = Math.addExact(
            Math.addExact(HEADER_SIZE, payload.length), CRC_SIZE);
        ByteBuffer frame = ByteBuffer.allocate(frameSize)
            .order(ByteOrder.BIG_ENDIAN);
        frame.put(headerBytes);
        frame.put(payload);
        frame.putInt((int) crc.getValue());
        return frame.array();
    }

    static StoredRecord readNext(ReadableByteChannel channel)
            throws IOException {
        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE);
        readHeaderOrCleanEof(channel, header);
        if (header.position() == 0) {
            return null;
        }
        header.flip();

        byte[] headerBytes = new byte[HEADER_SIZE];
        header.get(headerBytes);
        ByteBuffer fields = ByteBuffer.wrap(headerBytes)
            .order(ByteOrder.BIG_ENDIAN);

        int magic = fields.getInt();
        byte version = fields.get();
        byte flags = fields.get();
        int payloadLength = fields.getInt();
        long sequence = fields.getLong();

        if (magic != MAGIC) {
            throw new CorruptRecordException("BAD_MAGIC", "Invalid magic");
        }
        if (version != VERSION) {
            throw new CorruptRecordException(
                "UNSUPPORTED_VERSION", "Unsupported version");
        }
        if (flags != FLAGS) {
            throw new CorruptRecordException(
                "UNSUPPORTED_FLAGS", "Unsupported flags");
        }
        if (payloadLength < 0) {
            throw new CorruptRecordException(
                "NEGATIVE_LENGTH", "Negative payload length");
        }
        if (payloadLength > MAX_PAYLOAD) {
            throw new CorruptRecordException(
                "PAYLOAD_TOO_LARGE", "Payload exceeds format limit");
        }
        if (sequence < 0) {
            throw new CorruptRecordException(
                "INVALID_SEQUENCE", "Negative sequence");
        }

        // Allocate only after length has been validated.
        ByteBuffer payloadBuffer = ByteBuffer.allocate(payloadLength);
        readFully(channel, payloadBuffer, "TRUNCATED_PAYLOAD");
        byte[] payload = payloadBuffer.array();

        ByteBuffer crcBuffer = ByteBuffer.allocate(CRC_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, crcBuffer, "TRUNCATED_CHECKSUM");
        crcBuffer.flip();
        int storedCrc = crcBuffer.getInt();

        CRC32C crc = new CRC32C();
        crc.update(headerBytes, 0, headerBytes.length);
        crc.update(payload, 0, payload.length);
        if ((int) crc.getValue() != storedCrc) {
            throw new CorruptRecordException(
                "CHECKSUM_MISMATCH", "CRC32C mismatch");
        }

        return new StoredRecord(sequence, payload);
    }

    static StoredRecord readSingle(ReadableByteChannel channel)
            throws IOException {
        StoredRecord record = readNext(channel);
        if (record == null) {
            throw new CorruptRecordException(
                "EMPTY_FILE", "File contains no records");
        }

        ByteBuffer extra = ByteBuffer.allocate(1);
        while (true) {
            int count = channel.read(extra);
            if (count < 0) {
                return record;
            }
            if (count > 0) {
                throw new CorruptRecordException(
                    "TRAILING_BYTES", "File has bytes after the single record");
            }
            Thread.yield();
        }
    }

    private static void readHeaderOrCleanEof(
            ReadableByteChannel channel,
            ByteBuffer header) throws IOException {
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                if (header.position() == 0) {
                    return;
                }
                throw new CorruptRecordException(
                    "TRUNCATED_HEADER", "EOF inside header");
            }
            if (count == 0) {
                Thread.yield();
            }
        }
    }

    private static void readFully(
            ReadableByteChannel channel,
            ByteBuffer target,
            String eofCode) throws IOException {
        while (target.hasRemaining()) {
            int count = channel.read(target);
            if (count < 0) {
                throw new CorruptRecordException(
                    eofCode, "EOF before reading full field");
            }
            if (count == 0) {
                Thread.yield();
            }
        }
    }
}
~~~

This parser uses a fixed 1 MiB payload limit and accepts only `flags == 0`. In a real format, the limit may come from configuration, but a hard upper bound is mandatory. Passed channels must be blocking channels; for non-blocking channels, integrate a selector/deadline rather than spinning indefinitely when `read` returns 0.

`readNext` serves multi-frame logs; a clean EOF at a frame boundary returns `null`. `readSingle` serves files defined to hold exactly one frame and rejects trailing bytes. At the file layer, callers must still decide whether an empty file is valid per contract.

## Why validate length before allocating?

Suppose a header declares a payload length of 2,000,000,000 bytes while the file contains only the 18-byte header. If the parser allocates using that value before checking, a tiny file can exhaust the heap or throw `OutOfMemoryError`.

Rules:

- Reject negative lengths.
- Reject lengths greater than the format limit.
- If the format uses unsigned lengths, read into a `long` and compare against the limit before casting.
- Compute total sizes using `long` or `Math.addExact`.
- Bound record counts, total bytes, and parse time if files can be very large.
- Never trust `Content-Length`, file size, or external metadata in place of intra-frame validation.

When parsing from a byte array, compare expected frame length against remaining bytes before slicing or copying. When parsing from a channel, read the full header first, check length, and only then allocate the payload.

## JUnit 5 test suite

Tests should verify both error codes and resource behavior. Asserting merely that an `IOException` was thrown is not enough: the parser might reject for the wrong reason, over-allocate before failing, or treat a truncated tail as clean EOF.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.Channels;
import java.nio.channels.ReadableByteChannel;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class RecordCodecTest {
    private static CorruptRecordException expectCode(
            String code, ThrowingRunnable action) throws Exception {
        CorruptRecordException error =
            assertThrows(CorruptRecordException.class, action::run);
        assertEquals(code, error.code());
        return error;
    }

    @Test
    void acceptsValidEmptyPayload() throws Exception {
        byte[] encoded = RecordCodec.encode(7, new byte[0]);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(7, record.sequence());
            assertEquals(0, record.payload().length);
        }
    }

    @Test
    void rejectsEmptyFileWhenOneRecordIsRequired() throws Exception {
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(new byte[0]))) {
            expectCode("EMPTY_FILE", () -> RecordCodec.readSingle(channel));
        }
    }

    @Test
    void rejectsNegativeLengthBeforeReadingPayload() throws Exception {
        byte[] header = headerWithLength(-1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(header))) {
            expectCode("NEGATIVE_LENGTH", () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsOversizedLengthBeforePayloadAllocation() throws Exception {
        byte[] header = headerWithLength(RecordCodec.MAX_PAYLOAD + 1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(header))) {
            expectCode(
                "PAYLOAD_TOO_LARGE",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedHeader() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3});
        byte[] truncated = Arrays.copyOf(valid, 9);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_HEADER",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedPayload() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3, 4});
        byte[] truncated = Arrays.copyOf(
            valid, RecordCodec.HEADER_SIZE + 2);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_PAYLOAD",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedChecksum() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3});
        byte[] truncated = Arrays.copyOf(valid, valid.length - 2);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_CHECKSUM",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsCorruptedPayloadChecksum() throws Exception {
        byte[] encoded = RecordCodec.encode(2, new byte[] {10, 20, 30});
        encoded[RecordCodec.HEADER_SIZE + 1] ^= 0x40;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsHeaderMutationEvenWhenFieldsRemainValid() throws Exception {
        byte[] encoded = RecordCodec.encode(2, new byte[] {10, 20, 30});
        // Flip the low byte of sequence: sequence stays non-negative, but the old CRC fails.
        encoded[RecordCodec.HEADER_SIZE - 1] ^= 0x01;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsCorruptedChecksumField() throws Exception {
        byte[] encoded = RecordCodec.encode(5, new byte[] {6, 7});
        encoded[encoded.length - 1] ^= 0x20;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void readsMultipleFramesAndAcceptsCleanEofAtBoundary() throws Exception {
        byte[] first = RecordCodec.encode(1, new byte[] {1});
        byte[] second = RecordCodec.encode(2, new byte[] {2, 3});
        byte[] stream = ByteBuffer.allocate(first.length + second.length)
            .put(first)
            .put(second)
            .array();

        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(stream))) {
            assertEquals(1, RecordCodec.readNext(channel).sequence());
            assertEquals(2, RecordCodec.readNext(channel).sequence());
            assertNull(RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsUnsupportedVersion() throws Exception {
        byte[] encoded = RecordCodec.encode(4, new byte[] {1});
        encoded[4] = (byte) (RecordCodec.VERSION + 1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "UNSUPPORTED_VERSION",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTrailingBytesInSingleRecordFile() throws Exception {
        byte[] frame = RecordCodec.encode(3, new byte[] {9});
        byte[] withExtra = Arrays.copyOf(frame, frame.length + 1);
        withExtra[withExtra.length - 1] = 0x55;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(withExtra))) {
            expectCode(
                "TRAILING_BYTES",
                () -> RecordCodec.readSingle(channel));
        }
    }

    @Test
    void acceptsMaximumPayload() throws Exception {
        byte[] payload = new byte[RecordCodec.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 0x2A);
        byte[] encoded = RecordCodec.encode(9, payload);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(payload.length, record.payload().length);
            assertArrayEquals(payload, record.payload());
        }
    }

    @Test
    void readsHeaderWhenChannelReturnsOnlySmallFragments() throws Exception {
        byte[] encoded = RecordCodec.encode(11, new byte[] {4, 5, 6});
        try (ReadableByteChannel channel = new FragmentedChannel(encoded, 2)) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(11, record.sequence());
            assertArrayEquals(new byte[] {4, 5, 6}, record.payload());
        }
    }

    private static byte[] headerWithLength(int length) {
        return ByteBuffer.allocate(RecordCodec.HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN)
            .putInt(RecordCodec.MAGIC)
            .put(RecordCodec.VERSION)
            .put(RecordCodec.FLAGS)
            .putInt(length)
            .putLong(1)
            .array();
    }

    @FunctionalInterface
    interface ThrowingRunnable {
        void run() throws Exception;
    }

    static final class FragmentedChannel implements ReadableByteChannel {
        private final byte[] data;
        private final int maxChunk;
        private int offset;
        private boolean open = true;

        FragmentedChannel(byte[] data, int maxChunk) {
            this.data = data.clone();
            this.maxChunk = maxChunk;
        }

        @Override
        public int read(ByteBuffer target) {
            if (!open) {
                throw new IllegalStateException("Channel is closed");
            }
            if (offset == data.length) {
                return -1;
            }
            int count = Math.min(
                Math.min(maxChunk, target.remaining()),
                data.length - offset);
            target.put(data, offset, count);
            offset += count;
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
    }
}
~~~

These tests illustrate the format above; when applying them to a project, swap in fixtures matching the actual wire format while keeping assertions on validation order. The oversized-length test supplies only the header yet expects `PAYLOAD_TOO_LARGE`, proving that the parser does not attempt to read or allocate the payload before enforcing the limit.

## Testing real files with a temporary directory

Unit tests on byte arrays/channels verify the parser. Add integration tests with real files to check sizes, EOF, `force`, and file-opening behavior:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordFileTest {
    @TempDir
    Path temp;

    @Test
    void readsValidFrameFromFile() throws Exception {
        Path file = temp.resolve("record.bin");
        byte[] frame = RecordCodec.encode(12, new byte[] {1, 2});
        try (FileChannel writer = FileChannel.open(
                file,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer bytes = ByteBuffer.wrap(frame);
            while (bytes.hasRemaining()) {
                writer.write(bytes);
            }
            writer.force(true);
        }

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(12, record.sequence());
            assertArrayEquals(new byte[] {1, 2}, record.payload());
        }
    }

    @Test
    void detectsEmptyFile() throws Exception {
        Path file = temp.resolve("empty.bin");
        Files.createFile(file);

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            CorruptRecordException error = assertThrows(
                CorruptRecordException.class,
                () -> RecordCodec.readSingle(channel));
            assertEquals("EMPTY_FILE", error.code());
        }
    }

    @Test
    void detectsTruncatedTailAfterRestart() throws Exception {
        Path file = temp.resolve("tail.bin");
        byte[] frame = RecordCodec.encode(13, new byte[] {7, 8, 9});
        Files.write(file, java.util.Arrays.copyOf(frame, frame.length - 1));

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            CorruptRecordException error = assertThrows(
                CorruptRecordException.class,
                () -> RecordCodec.readSingle(channel));
            assertEquals("TRUNCATED_CHECKSUM", error.code());
        }
    }
}
~~~

Never use production directories in tests. Each test needs an isolated temporary directory so it does not depend on execution order or overwrite other data.

## Testing length mismatches and overflow

Length mismatches take several forms:

- Header declares a negative length.
- Header declares a length greater than `MAX_PAYLOAD`.
- Header declares a valid length, but the actual payload is shorter.
- File has the full payload length, but lacks the CRC.
- File has a valid frame followed by trailing bytes under a single-record contract.
- Log file has a valid frame followed by an incomplete tail frame.

If the format uses an unsigned 32-bit length, the maximum wire-format value can exceed `Integer.MAX_VALUE`. Read into a `long`:

~~~java
long unsignedLength = Integer.toUnsignedLong(buffer.getInt());
if (unsignedLength > MAX_PAYLOAD) {
    throw new CorruptRecordException(
        "PAYLOAD_TOO_LARGE", "Payload exceeds limit");
}
int payloadLength = Math.toIntExact(unsignedLength);
~~~

When computing expected frame size:

~~~java
long expected = Math.addExact(
    Math.addExact((long) HEADER_SIZE, payloadLength),
    CRC_SIZE);
~~~

Using `long` and `Math.addExact` detects overflow before converting to `int` or allocating. Even if `MAX_PAYLOAD` is currently small, checked arithmetic protects against future format changes.

## Testing CRC and checksums

From a valid frame, construct variants:

1. Flip a bit in magic; expect `BAD_MAGIC`.
2. Change version to an unsupported value; expect `UNSUPPORTED_VERSION`.
3. Change flags to an undefined value; expect `UNSUPPORTED_FLAGS`.
4. Flip a payload byte; expect `CHECKSUM_MISMATCH`.
5. Flip a sequence or length byte while keeping it syntactically valid; CRC must mismatch.
6. Flip a byte in the CRC field; expect `CHECKSUM_MISMATCH`.
7. Truncate the last one to three bytes of the CRC; expect `TRUNCATED_CHECKSUM`.
8. Write a CRC over the payload alone while omitting the header; the parser must detect it since the contract covers the header.

The CRC must be verified before passing the payload to the business layer. If the parser needs to stream large payloads, it can compute the CRC incrementally in chunks while reading, yet still withhold publishing the record to the caller until the final checksum succeeds.

## Testing large records and resource limits

Test at least:

- Payload size 0.
- Small payload.
- Payload of exact `MAX_PAYLOAD`.
- Payload of `MAX_PAYLOAD + 1`.
- Negative length.
- Multiple consecutive records forming a large total stream.
- Large declared record truncated right after the header.
- Many small frames producing a very high record count.

In addition to correctness, monitor:

- Heap/direct memory before and after parsing.
- Allocation counts and GC pauses.
- Parse time for a `MAX_PAYLOAD` record.
- Parse time for a long stream.
- Behavior when the channel reads slowly or returns small fragments.
- Parser not retaining more concurrent payloads than configured limits allow.

Do not test huge payloads by actually allocating gigabytes in CI. For oversized lengths, supply only a synthetic header to verify the parser rejects before allocating. Max-valid tests should use a small, stable format limit.

## Fuzzing and property-based testing

Binary parsers are strong candidates for fuzz testing because inputs can be mutated byte-by-byte:

- Truncate files at every offset from 0 to frame length.
- Mutate each byte of the header, payload, and CRC.
- Set length to `-1`, `0`, `MAX`, `MAX + 1`, and boundary values.
- Concatenate multiple frames and slice in the middle of an arbitrary frame.
- Concatenate valid frames with garbage bytes.
- Generate duplicate, decreasing, or out-of-range sequence numbers.
- Generate random payloads and round-trip encode/decode them.

Key properties:

~~~text
decode(encode(sequence, payload)) == (sequence, payload)

For all payload length <= MAX_PAYLOAD:
  encode produces a frame with a valid CRC.

For all length > MAX_PAYLOAD or negative length:
  parser rejects before allocating payload.

For any incomplete prefix of a frame:
  parser reports truncated, never returning a bogus record.

For any byte mutation within the CRC-covered range:
  parser never returns the record as valid data.
~~~

Run fuzzers in isolated processes with time and memory limits. Save failing seeds to create regression tests. If the parser reads external files, fuzz both the byte-level parser and the file-opening, manifest-verification, and error-handling pipeline.

## Testing crashes mid-record-write

Writers often emit the header, payload, and CRC across multiple write calls. A crash can occur after each step:

1. No bytes written yet.
2. Partial header written.
3. Full header written, no payload yet.
4. Partial payload written.
5. Full payload written, no CRC yet.
6. CRC written, not yet forced.
7. File forced, checkpoint/manifest not yet committed.
8. Checkpoint committed, response not yet returned to caller.

After restart, the parser must distinguish incomplete records from committed records. For an append-only log, if only an uncommitted tail is truncated and the checkpoint confirms that record was never committed, recovery may truncate back to the last committed offset per the protocol. If a checksum fails mid-log or the checkpoint says the record was committed, do not silently truncate and drop data; route to recovery/repair per policy.

Place fault-injection hooks after each write/force/checkpoint step. Each test terminates the process or simulates a crash, launches a new process, scans the log, and verifies:

- No uncommitted record is returned as committed.
- Every committed record remains present with a valid checksum.
- Sequences are never duplicated or skipped outside rules.
- Recovery never advances beyond the durable checkpoint.
- Incomplete tails are handled per the defined policy.

## Error classification and system behavior

Do not collapse all errors into a generic `IOException` and continue reading:

| Error code | Detected condition | Typical action |
|---|---|---|
| `EMPTY_FILE` | File requires one record but has zero bytes | Inspect metadata/manifest |
| `BAD_MAGIC` | File does not match expected format | Reject parsing |
| `UNSUPPORTED_VERSION` | Unsupported format version | Use compatible reader or migrate |
| `NEGATIVE_LENGTH` | Signed length is negative | Quarantine record/file |
| `PAYLOAD_TOO_LARGE` | Length exceeds hard limit | Reject before allocation, audit |
| `TRUNCATED_HEADER` | EOF inside header | Tail recovery only if uncommitted |
| `TRUNCATED_PAYLOAD` | EOF inside payload | Do not return record |
| `TRUNCATED_CHECKSUM` | EOF inside CRC | Do not return record |
| `CHECKSUM_MISMATCH` | CRC mismatch | Quarantine, verify replica/backup |
| `TRAILING_BYTES` | Single-record file has extra bytes | Reject file or inspect format |
| `INVALID_SEQUENCE` | Invalid sequence | Stop replay and investigate |

In multi-record logs, distinguish tail errors from mid-log errors. A tail error may be an incomplete write if the protocol allows it; a mid-log error usually indicates committed data corruption or a format mismatch in the parser. Never skip a corrupted frame and continue applying subsequent events when correctness depends on ordering.

## Pitfalls in the test suite itself to avoid

- Testing empty payloads without testing empty files.
- Testing oversized lengths without verifying the error occurs before allocation.
- Reusing a single valid frame for all truncated header/payload/checksum cases.
- Asserting only the exception type without asserting the error code.
- Corrupting the CRC while accidentally breaking the length/header earlier, preventing the test from reaching the checksum branch.
- Failing to test channels that return partial reads.
- Using an all-zero repeating payload for every benchmark and fuzz fixture.
- Letting the parser skip checksum-failed records and testing only by counting remaining records.
- Testing cleanup by deleting real files inside a shared storage root.
- Not running crash-durability tests across a process restart.

Each test should isolate one primary failure to prove the parser takes the intended branch. Combined-fault tests may be added to verify validation precedence, but they do not replace single-fault tests.

## Pre-release parser checklist

- [ ] Format has clearly defined magic, version, length, and checksum.
- [ ] Hard upper bounds exist for payloads and total resources.
- [ ] Lengths are validated before allocation.
- [ ] Clean EOF is accepted only on record boundaries.
- [ ] Empty payloads and empty files are distinguished.
- [ ] Truncated headers, payloads, and checksums have distinct error codes.
- [ ] CRC covers the exact header and payload specified by the format.
- [ ] Checksum mismatches never return data to callers.
- [ ] Single-record files reject trailing bytes.
- [ ] Log parsers support multiple frames and distinguish tail vs. mid-log corruption.
- [ ] Partial reads are handled with read-fully loops.
- [ ] Fuzz/property tests enforce CPU and memory bounds.
- [ ] Crash tests verify checkpoints and committed records after restart.
- [ ] Error codes, offsets, and sequences are logged without exposing sensitive payloads.

## Conclusion

Testing empty, large, invalid-length, and checksum-corrupted records must cover the format, parser, resources, and recovery. An empty file differs from a record with payload length 0; clean EOF is valid only on record boundaries. Parsers must validate magic/version/flags, reject negative or out-of-bounds lengths prior to allocation, read the full payload and CRC, and only then return the record. Tests should include truncated headers/payloads/checksums, trailing bytes, partial reads, CRC mismatches, maximum payloads, fuzzing, and crashes at each write point. When committed records are corrupted, halt and recover from a trusted source; never ignore checksums or patch lengths to keep going.
