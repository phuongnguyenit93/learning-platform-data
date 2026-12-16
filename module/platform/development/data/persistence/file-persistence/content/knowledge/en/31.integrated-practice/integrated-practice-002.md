# Writing and Reading Unicode, Decimal, and Date/Time Data

A real-world file store often has to store multiple data types within a single record: names of people or places containing diacritics and non-ASCII characters, monetary amounts or quantities requiring decimal precision, business dates, and the instant an event occurred. If you convert every value to a string using the machine's locale, use `double` for money, or store dates and times without a time zone, data can change meaning when moved across machines, across Java versions, or restored into another environment.

This lab builds a record containing a Unicode name, a `BigDecimal` value, a `LocalDate`, and an `Instant` accompanied by a `ZoneId` and the offset at write time. We define a versioned format with length bounds and CRC32C; encode strings as UTF-8; parse decimal numbers without floating point; represent dates and instants using unambiguous standards; and write immutable files via staging, `force`, and atomic move.

The expected outcome is that read-back data preserves the exact Unicode content, preserves the decimal value and scale per policy, keeps the exact business date, and distinguishes two instants that share the same local wall-clock time during a Daylight Saving Time (DST) transition.

## 1. Data Model to Persist

Illustrative record:

| Field | Java Type | Meaning |
|---|---|---|
| `name` | `String` | Display name, may contain Unicode |
| `amount` | `BigDecimal` | Exact decimal value |
| `businessDate` | `LocalDate` | Business calendar date, without time or time zone |
| `occurredAt` | `Instant` | Absolute point on the UTC timeline |
| `zoneId` | `ZoneId` | Regional time zone for display/rule evaluation |
| `originalOffset` | `ZoneOffset` | Actual offset at write time, for auditability |

Example:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

// 01:30 in New York occurs twice on the day DST ends.
// To select one occurrence unambiguously, this example specifies offset -04:00.
ZonedDateTime chosen = ZonedDateTime.ofLocal(
    LocalDateTime.of(2025, 11, 2, 1, 30),
    ZoneId.of("America/New_York"),
    ZoneOffset.ofHours(-4));

PersistedEntry entry = new PersistedEntry(
    "Nguyễn Ánh",
    new BigDecimal("125.300"),
    LocalDate.of(2025, 11, 2),
    chosen.toInstant(),
    chosen.getZone(),
    chosen.getOffset());
~~~

This snippet illustrates a disambiguated instant. In practice, never call an overload that picks an offset automatically if the business domain needs to distinguish the first and second occurrences of an overlapping hour; use an offset explicitly supplied by the user or protocol.

### Distinguishing Date/Time Types

- **`LocalDate`:** a calendar date such as `2026-12-09`; has no time and no time zone.
- **`LocalTime`:** a wall-clock time such as `09:30`; does not identify an absolute instant.
- **`LocalDateTime`:** a local date and time; may be ambiguous or nonexistent during DST transitions.
- **`Instant`:** a unique point on the UTC timeline.
- **`OffsetDateTime`:** a date and time with a fixed offset such as `+07:00`.
- **`ZonedDateTime`:** a date and time bound to a regional `ZoneId` such as `Asia/Ho_Chi_Minh`, applying time-zone rules.

Never store `LocalDateTime` and assume a unique `Instant` can be reconstructed from it. If data represents an event that occurred, store `Instant`. If you need the regional zone for display or scheduling, also store `ZoneId`. If you need the offset chosen at transaction time, store `ZoneOffset` as well.

## 2. Unicode and UTF-8 Rules

A Java `String` is a sequence of UTF-16 code units. When persisting to files, specify the encoding explicitly; do not rely on the JVM or OS default charset. UTF-8 is well suited for interchange formats because it represents all Unicode characters and is independent of Windows/Linux defaults.

Principles:

1. Serialize using `StandardCharsets.UTF_8`.
2. Store length as the UTF-8 byte count, not `String.length()`.
3. Enforce both byte limits and character/code-point limits per business rules.
4. When decoding, use a `CharsetDecoder` with `CodingErrorAction.REPORT` for malformed/unmappable input.
5. Never silently replace invalid characters with question marks or the replacement character.
6. Normalize Unicode only when the domain requires it; display names should typically preserve the exact string entered by the user.

Example names:

~~~text
Nguyễn Ánh
Đặng Thùy
München
東京
🌱 Café
~~~

Two Unicode strings can look identical while having different code-point representations, such as precomposed accented characters versus combining marks. If a name is display text, preserve the received bytes/code points. If a name is a comparison key, define a normalization form (usually NFC) and an explicit case-folding rule; never rely on filesystem rules as business rules.

A Java `String` can contain unpaired surrogates. A `CharsetEncoder` in `REPORT` mode rejects such strings instead of silently substituting them. This is the right behavior for persistent data that requires exact round-tripping.

## 3. Exact Decimal Numbers with BigDecimal

Never store money or quantities requiring decimal accuracy in `float`/`double`. Floating-point types use binary representations; many decimal numbers like `0.1` have no finite binary representation. Arithmetic can introduce rounding errors:

~~~java
System.out.println(0.1 + 0.2); // typically prints 0.30000000000000004
~~~

Construct `BigDecimal` from a string:

~~~java
BigDecimal amount = new BigDecimal("1234567890.1200");
~~~

Do not construct `BigDecimal` from a `double` if you need to preserve the user-entered decimal value:

~~~java
new BigDecimal(0.1);       // carries the binary approximation of double
new BigDecimal("0.1");     // exact according to the decimal string
~~~

`BigDecimal` consists of an unscaled value and a scale. `12.30` and `12.300` have the same numeric value but different scales; `equals()` considers scale as well, whereas `compareTo()` compares numeric value. The format must decide whether scale is semantically significant or purely presentational.

In this lab, the example policy is:

- Maximum precision of 38 digits.
- Scale from 0 to 12.
- No rounding during serialization or deserialization.
- Use `toPlainString()` to avoid exponent notation.
- Preserve trailing zeros if they are meaningful in the input, e.g., `12.300`.

When storing money by currency, the policy should tie to the currency code and its defined scale. Do not force scale 2 onto scientific quantities or all currencies indiscriminately.

## 4. Dates, Instants, and Time Zones

Business dates should store `LocalDate` as epoch days or an ISO-8601 string. Event instants should store `Instant` using epoch seconds and nano adjustment. `ZoneId` is stored as the regional zone ID, never just an abbreviation such as `PST` or `ICT` because abbreviations can be ambiguous.

To preserve context at write time, store:

- `Instant` epoch seconds.
- Nano adjustment in the range `0` to `999,999,999`.
- `ZoneId` such as `America/New_York` or `Asia/Ho_Chi_Minh`.
- Applied offset such as `-04:00` or `+07:00`.

`ZoneId` holds the region name; DST rules are updated by the time-zone database (`tzdb`). If time-zone laws change in the future, the same `Instant` and `ZoneId` might render to a different local time under a newer `tzdb`. Storing `originalOffset` preserves the offset used at transaction time; for strict legal/audit needs, you can also store the original local timestamp string and the `tzdb` version.

When creating a new record, extract `Instant`, `ZoneId`, and offset from the same `ZonedDateTime` as shown earlier so the three values are consistent at write time. When reading historical records, do not require the stored offset to match the current `tzdb` rules for that `ZoneId`; regional rules may have changed after the transaction date. The stored offset is evidence of the write, while `ZoneId` retains regional identity for display/calculation under current policy.

When accepting a `LocalDateTime` from a user, you must resolve DST gaps and overlaps:

- **Gap:** a local time that does not exist when clocks spring forward.
- **Overlap:** a local time that occurs twice when clocks fall back.

Do not let the application pick a default offset implicitly if the business domain requires an explicit choice. Require the offset/choice from the caller or apply a documented policy.

## 5. Defining a Versioned Binary Record

We use a simple frame:

| Field | Size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Format identifier |
| Version | 1 byte | Schema/wire format version |
| Payload length | 4 bytes | Payload byte count, big-endian |
| Payload | Up to 16 KiB | Record fields |
| CRC32C | 4 bytes | Accidental error check over header and payload |

Payload order:

1. Unicode name: 4-byte length + UTF-8 bytes.
2. `BigDecimal`: 4-byte length + ASCII decimal string.
3. `LocalDate`: 8-byte epoch day.
4. `Instant`: 8-byte epoch second + 4-byte nano.
5. `ZoneId`: 4-byte length + UTF-8 bytes.
6. Original offset: 4-byte total seconds.

~~~text
+----------+---------+----------------+---------------------------+---------+
| Magic 4B | Ver 1B  | Length 4B      | Payload                   | CRC 4B  |
+----------+---------+----------------+---------------------------+---------+
                                                |
                 +------------------------------+----------------------+
                 | name | amount | epochDay | epochSecond | nano       |
                 | zoneId | offsetSeconds                              |
                 +------------------------------------------------------+
~~~

CRC32C detects accidental byte corruption, not an attacker modifying data and recomputing the CRC. If tamper protection is required, use HMAC/signatures with separately managed keys. The CRC must cover the exact defined bytes: all of magic, version, length, and payload; excluding the CRC itself.

Length bounds are mandatory. The parser must validate frame length and each string length before allocating. Never read an untrusted length and immediately allocate.

## 6. Java Codec: Strict Encode and Decode

The following example uses Java 17 or newer (`CRC32C`, `record`, and modern APIs). The codec does not depend on the default locale and rejects malformed data.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.zip.CRC32C;

record PersistedEntry(
    String name,
    BigDecimal amount,
    LocalDate businessDate,
    Instant occurredAt,
    ZoneId zoneId,
    ZoneOffset originalOffset
) {
    PersistedEntry {
        Objects.requireNonNull(name);
        Objects.requireNonNull(amount);
        Objects.requireNonNull(businessDate);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(zoneId);
        Objects.requireNonNull(originalOffset);
        RecordCodec.validateAmount(amount);
    }
}

final class RecordCodec {
    static final int MAGIC = 0x46505231; // FPR1
    static final int VERSION = 1;
    static final int MAX_FRAME_BYTES = 16 * 1024;
    static final int MAX_NAME_BYTES = 4096;
    static final int MAX_AMOUNT_BYTES = 64;
    static final int MAX_ZONE_BYTES = 128;
    static final int HEADER_BYTES = 9;
    static final int CRC_BYTES = 4;

    private RecordCodec() {}

    static void validateAmount(BigDecimal amount) {
        if (amount.precision() > 38
                || amount.scale() < 0
                || amount.scale() > 12) {
            throw new IllegalArgumentException(
                "Amount must have precision <= 38 and scale from 0 to 12");
        }
    }

    static byte[] encode(PersistedEntry entry) throws IOException {
        ByteArrayOutputStream payloadBuffer = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBuffer)) {
            writeUtf8(payload, entry.name(), MAX_NAME_BYTES);

            validateAmount(entry.amount());
            writeUtf8(
                payload, entry.amount().toPlainString(), MAX_AMOUNT_BYTES);

            payload.writeLong(entry.businessDate().toEpochDay());
            payload.writeLong(entry.occurredAt().getEpochSecond());
            payload.writeInt(entry.occurredAt().getNano());
            writeUtf8(payload, entry.zoneId().getId(), MAX_ZONE_BYTES);
            payload.writeInt(entry.originalOffset().getTotalSeconds());
        }

        byte[] payload = payloadBuffer.toByteArray();
        int frameLength = Math.addExact(
            Math.addExact(HEADER_BYTES, payload.length), CRC_BYTES);
        if (frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame exceeds limit");
        }

        ByteArrayOutputStream frameBuffer = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBuffer)) {
            frame.writeInt(MAGIC);
            frame.writeByte(VERSION);
            frame.writeInt(payload.length);
            frame.write(payload);
        }

        byte[] covered = frameBuffer.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(covered, 0, covered.length);

        ByteArrayOutputStream result = new ByteArrayOutputStream();
        result.write(covered);
        try (DataOutputStream out = new DataOutputStream(result)) {
            out.writeInt((int) crc.getValue());
        }
        return result.toByteArray();
    }

    static PersistedEntry decode(byte[] frameBytes) throws IOException {
        if (frameBytes == null
                || frameBytes.length < HEADER_BYTES + CRC_BYTES
                || frameBytes.length > MAX_FRAME_BYTES) {
            throw new IOException("Invalid frame length");
        }

        try (DataInputStream frame = new DataInputStream(
                new ByteArrayInputStream(frameBytes))) {
            int magic = frame.readInt();
            int version = frame.readUnsignedByte();
            int payloadLength = frame.readInt();

            if (magic != MAGIC) {
                throw new IOException("Invalid magic");
            }
            if (version != VERSION) {
                throw new IOException("Unsupported version");
            }
            if (payloadLength < 0
                    || payloadLength > MAX_FRAME_BYTES - HEADER_BYTES - CRC_BYTES) {
                throw new IOException("Payload length exceeds limit");
            }

            int expectedFrameLength = Math.addExact(
                Math.addExact(HEADER_BYTES, payloadLength), CRC_BYTES);
            if (expectedFrameLength != frameBytes.length) {
                throw new IOException("Frame is truncated or has trailing bytes");
            }

            byte[] payloadBytes = frame.readNBytes(payloadLength);
            if (payloadBytes.length != payloadLength) {
                throw new IOException("Payload is truncated");
            }
            int storedCrc = frame.readInt();

            CRC32C crc = new CRC32C();
            crc.update(frameBytes, 0, frameBytes.length - CRC_BYTES);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("CRC32C mismatch");
            }

            try (DataInputStream payload = new DataInputStream(
                    new ByteArrayInputStream(payloadBytes))) {
                String name = readUtf8(payload, MAX_NAME_BYTES);
                String amountText = readUtf8(payload, MAX_AMOUNT_BYTES);
                BigDecimal amount;
                try {
                    if (!amountText.matches("-?(0|[1-9][0-9]*)(\\.[0-9]+)?")) {
                        throw new IllegalArgumentException(
                            "Decimal must use a period and no exponent");
                    }
                    amount = new BigDecimal(amountText);
                    validateAmount(amount);
                } catch (IllegalArgumentException invalid) {
                    throw new IOException("Invalid amount", invalid);
                }

                LocalDate businessDate;
                try {
                    businessDate = LocalDate.ofEpochDay(payload.readLong());
                } catch (RuntimeException invalid) {
                    throw new IOException("Invalid LocalDate", invalid);
                }
                long epochSecond = payload.readLong();
                int nano = payload.readInt();
                Instant occurredAt;
                if (nano < 0 || nano > 999_999_999) {
                    throw new IOException("Invalid nano adjustment");
                }
                try {
                    occurredAt = Instant.ofEpochSecond(epochSecond, nano);
                } catch (RuntimeException invalid) {
                    throw new IOException("Invalid Instant", invalid);
                }

                ZoneId zoneId;
                try {
                    zoneId = ZoneId.of(readUtf8(payload, MAX_ZONE_BYTES));
                } catch (RuntimeException invalid) {
                    throw new IOException("Invalid ZoneId", invalid);
                }

                ZoneOffset offset;
                try {
                    offset = ZoneOffset.ofTotalSeconds(payload.readInt());
                } catch (RuntimeException invalid) {
                    throw new IOException("Invalid ZoneOffset", invalid);
                }

                if (payload.available() != 0) {
                    throw new IOException("Payload has trailing bytes");
                }
                return new PersistedEntry(
                    name, amount, businessDate, occurredAt, zoneId, offset);
            }
        } catch (ArithmeticException invalidLength) {
            throw new IOException("Length overflow", invalidLength);
        }
    }

    private static void writeUtf8(
            DataOutputStream out, String value, int maxBytes)
            throws IOException {
        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        ByteBuffer encoded;
        try {
            encoded = encoder.encode(CharBuffer.wrap(value));
        } catch (CharacterCodingException malformed) {
            throw new IOException("String contains malformed UTF-16", malformed);
        }

        if (encoded.remaining() > maxBytes) {
            throw new IOException("String exceeds UTF-8 byte limit");
        }
        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readUtf8(
            DataInputStream in, int maxBytes) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > maxBytes) {
            throw new IOException("Invalid UTF-8 length");
        }
        byte[] bytes = in.readNBytes(length);
        if (bytes.length != length) {
            throw new IOException("UTF-8 field is truncated");
        }

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            return decoder.decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException malformed) {
            throw new IOException("Invalid UTF-8", malformed);
        }
    }
}
~~~

This codec bounds both the total frame and individual fields. The CRC is verified before parsing the payload into objects. String lengths are checked before reading bytes; the strict decoder rejects malformed UTF-8. `amount` is stored as an ASCII decimal string, avoiding conversion through `double` and keeping scale non-negative under the example policy.

In production code, separate exceptions into distinct error codes such as `BAD_MAGIC`, `UNSUPPORTED_VERSION`, `FRAME_TOO_LARGE`, `TRUNCATED_FIELD`, `INVALID_UTF8`, `INVALID_DECIMAL`, and `CHECKSUM_MISMATCH` so logging and recovery can classify failures accurately.

## 7. Writing Immutable Files Safely

Do not overwrite a file currently being read by readers. A simple approach is to create a new record file with a unique ID, write to a temp file in the same directory, `force` its contents, and then atomically move it to a non-existent target name.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

final class RecordFiles {
    private RecordFiles() {}

    static Path writeNew(
            Path recordsDirectory,
            byte[] frame) throws IOException {
        Files.createDirectories(recordsDirectory);
        Path parent = recordsDirectory.toRealPath();
        String fileName = "record-" + UUID.randomUUID() + ".bin";
        Path target = parent.resolve(fileName);
        Path temp = Files.createTempFile(parent, ".record-", ".tmp");
        boolean moved = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(frame);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            moved = true;
            return target;
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                "Filesystem does not support atomic move", unsupported);
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }

    static byte[] readBounded(Path file) throws IOException {
        try (var input = Files.newInputStream(file)) {
            byte[] bytes = input.readNBytes(RecordCodec.MAX_FRAME_BYTES + 1);
            if (bytes.length > RecordCodec.MAX_FRAME_BYTES) {
                throw new IOException("Record file exceeds limit");
            }
            return bytes;
        }
    }
}
~~~

This example uses UUID filenames and assumes the directory is managed exclusively by a trusted service. `FileChannel.force(true)` requests forcing file contents and metadata per the provider; it does not automatically sync the directory entry after the move. If the durability contract requires surviving a rename across power loss, a verified directory-sync adapter is needed on the deployment filesystem. Java NIO does not offer a single portable directory fsync across all OSes/providers.

If an existing logical record must be updated, use versioned immutable files and manifest/pointer publication under a transaction protocol. Do not replace open files by relying on differing delete/rename behavior between Windows and Linux.

## 8. Reading and Verifying Records

Reading a record must bound the bytes before decoding. The `readBounded` example above reads at most `MAX_FRAME_BYTES + 1` bytes; the 17 KiB-th byte proves the file exceeds the limit and causes rejection. Then call:

~~~java
byte[] bytes = RecordFiles.readBounded(path);
PersistedEntry entry = RecordCodec.decode(bytes);
~~~

If record files are referenced by a manifest, also verify the whole-file digest against the manifest before returning data to business logic. CRC32C detects accidental corruption inside the frame; the manifest digest verifies that the file matches the committed generation. If protection against intentional tampering is required, use HMAC or signatures.

Never auto-repair bad bytes, replace malformed UTF-8 characters with replacement characters, or parse bad decimals as zero. Doing so turns corrupted data into seemingly valid data.

## 9. Round-Trip Testing

Tests must verify not only display values, but also attributes that can be lost during serialization:

- Unicode with diacritics, CJK, and supplementary characters.
- Empty strings if allowed by the schema.
- `BigDecimal` with trailing zeros.
- Precision/scale at the boundary and beyond the limit.
- `LocalDate` on leap days and epoch boundaries.
- `Instant` with nano adjustments.
- Valid regional `ZoneId` and invalid zones.
- Valid offsets and out-of-range offsets.
- Truncated frames, oversized lengths, and invalid CRCs.
- Malformed UTF-8 and invalid UTF-16 surrogates.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.zip.CRC32C;
import org.junit.jupiter.api.Test;

class RecordCodecTest {
    @Test
    void roundTripsUnicodeDecimalAndDateTimeExactly() throws Exception {
        PersistedEntry original = new PersistedEntry(
            "Nguyễn Ánh 🌱 東京",
            new BigDecimal("1234567890.1200"),
            LocalDate.of(2024, 2, 29),
            Instant.parse("2025-11-02T05:30:00.123456789Z"),
            ZoneId.of("America/New_York"),
            ZoneOffset.ofHours(-4));

        byte[] encoded = RecordCodec.encode(original);
        PersistedEntry decoded = RecordCodec.decode(encoded);

        assertEquals(original.name(), decoded.name());
        assertEquals(0, original.amount().compareTo(decoded.amount()));
        assertEquals(original.amount().scale(), decoded.amount().scale());
        assertEquals(original.amount(), decoded.amount());
        assertEquals(original.businessDate(), decoded.businessDate());
        assertEquals(original.occurredAt(), decoded.occurredAt());
        assertEquals(original.zoneId(), decoded.zoneId());
        assertEquals(original.originalOffset(), decoded.originalOffset());
    }

    @Test
    void preservesTrailingZerosInDecimal() throws Exception {
        BigDecimal amount = new BigDecimal("12.300");
        PersistedEntry original = sample(amount);
        PersistedEntry decoded = RecordCodec.decode(
            RecordCodec.encode(original));

        assertEquals("12.300", decoded.amount().toPlainString());
        assertEquals(3, decoded.amount().scale());
    }

    @Test
    void rejectsExcessiveDecimalScale() {
        assertThrows(IllegalArgumentException.class,
            () -> sample(new BigDecimal("1.1234567890123")));
    }

    @Test
    void rejectsCorruptedFrame() throws Exception {
        byte[] encoded = RecordCodec.encode(sample(new BigDecimal("1.25")));
        encoded[encoded.length - 1] ^= 0x01;
        assertThrows(IOException.class, () -> RecordCodec.decode(encoded));
    }

    @Test
    void rejectsOversizedPayloadLengthBeforeParsingPayload() throws Exception {
        byte[] encoded = RecordCodec.encode(sample(new BigDecimal("1.25")));
        ByteBuffer.wrap(encoded).putInt(5, RecordCodec.MAX_FRAME_BYTES);
        assertThrows(IOException.class, () -> RecordCodec.decode(encoded));
    }

    @Test
    void rejectsUnpairedUtf16Surrogate() {
        String malformed = String.valueOf((char) 0xD800);
        PersistedEntry entry = new PersistedEntry(
            malformed,
            new BigDecimal("1.00"),
            LocalDate.of(2026, 12, 9),
            Instant.parse("2026-12-09T02:30:00Z"),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            ZoneOffset.ofHours(7));
        assertThrows(IOException.class, () -> RecordCodec.encode(entry));
    }

    @Test
    void rejectsMalformedUtf8EvenWhenFrameChecksumIsValid() throws Exception {
        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBytes)) {
            payload.writeInt(2);
            payload.write(new byte[] {(byte) 0xC3, 0x28});
            writeUtf8Fixture(payload, "1.00");
            payload.writeLong(LocalDate.of(2026, 12, 9).toEpochDay());
            payload.writeLong(Instant.parse("2026-12-09T02:30:00Z")
                .getEpochSecond());
            payload.writeInt(0);
            writeUtf8Fixture(payload, "Asia/Ho_Chi_Minh");
            payload.writeInt(7 * 3600);
        }

        ByteArrayOutputStream coveredBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(coveredBytes)) {
            frame.writeInt(RecordCodec.MAGIC);
            frame.writeByte(RecordCodec.VERSION);
            frame.writeInt(payloadBytes.size());
            frame.write(payloadBytes.toByteArray());
        }
        byte[] covered = coveredBytes.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(covered, 0, covered.length);
        ByteArrayOutputStream complete = new ByteArrayOutputStream();
        complete.write(covered);
        try (DataOutputStream trailer = new DataOutputStream(complete)) {
            trailer.writeInt((int) crc.getValue());
        }

        assertThrows(IOException.class,
            () -> RecordCodec.decode(complete.toByteArray()));
    }

    private static void writeUtf8Fixture(
            DataOutputStream out, String value) throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static PersistedEntry sample(BigDecimal amount) {
        return new PersistedEntry(
            "Café",
            amount,
            LocalDate.of(2026, 12, 9),
            Instant.parse("2026-12-09T02:30:00Z"),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            ZoneOffset.ofHours(7));
    }
}
~~~

### Testing Real File Reads and Writes

Codec unit tests prove encode/decode; the integration test below also exercises the path through a temporary filesystem:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordFilesIntegrationTest {
    @TempDir
    Path temp;

    @Test
    void writesAndReadsUnicodeDecimalAndDateTime() throws Exception {
        PersistedEntry expected = new PersistedEntry(
            "Đặng Thùy 🌱",
            new BigDecimal("987654321.4500"),
            LocalDate.of(2024, 2, 29),
            Instant.parse("2025-11-02T06:30:00.987654321Z"),
            ZoneId.of("America/New_York"),
            ZoneOffset.ofHours(-5));

        byte[] frame = RecordCodec.encode(expected);
        Path file = RecordFiles.writeNew(temp, frame);
        PersistedEntry actual = RecordCodec.decode(
            RecordFiles.readBounded(file));

        assertEquals(expected.name(), actual.name());
        assertEquals(expected.amount(), actual.amount());
        assertEquals(expected.amount().scale(), actual.amount().scale());
        assertEquals(expected.businessDate(), actual.businessDate());
        assertEquals(expected.occurredAt(), actual.occurredAt());
        assertEquals(expected.zoneId(), actual.zoneId());
        assertEquals(expected.originalOffset(), actual.originalOffset());
    }
}
~~~

This test runs on the runner's temporary filesystem. It checks the write/read API and format; it does not by itself prove directory entry durability across power loss. Power-loss durability testing requires fault injection or a real storage environment capable of simulating crashes.

## 10. Testing DST Overlaps and Gaps

In some regions, local times repeat or are skipped when DST shifts. Two events can both display `01:30` yet be two different `Instant`s:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.util.List;
import org.junit.jupiter.api.Test;

class DstTimeTest {
    @Test
    void distinguishesRepeatedLocalTimeDuringOverlap() {
        ZoneId newYork = ZoneId.of("America/New_York");
        LocalDateTime repeated = LocalDateTime.of(2025, 11, 2, 1, 30);
        ZoneRules rules = newYork.getRules();
        List<ZoneOffset> validOffsets = rules.getValidOffsets(repeated);
        assertEquals(2, validOffsets.size());

        ZonedDateTime first = ZonedDateTime.ofLocal(
            repeated, newYork, ZoneOffset.ofHours(-4));
        ZonedDateTime second = ZonedDateTime.ofLocal(
            repeated, newYork, ZoneOffset.ofHours(-5));

        assertNotEquals(first.toInstant(), second.toInstant());
        assertEquals(repeated, first.toLocalDateTime());
        assertEquals(repeated, second.toLocalDateTime());
        assertEquals(Instant.parse("2025-11-02T05:30:00Z"), first.toInstant());
        assertEquals(Instant.parse("2025-11-02T06:30:00Z"), second.toInstant());
    }

    @Test
    void detectsLocalTimeInsideDstGap() {
        LocalDateTime missing = LocalDateTime.of(2025, 3, 9, 2, 30);
        ZoneRules rules = ZoneId.of("America/New_York").getRules();
        assertTrue(rules.getValidOffsets(missing).isEmpty());
    }
}
~~~

When serializing, store `Instant`, `ZoneId`, and the corresponding offset for each event. If you only store the string `2025-11-02 01:30`, you cannot tell whether it is the first or second occurrence.

Business policy may reject nonexistent times, shift to the next valid instant, or ask the user to choose. Document that policy in the API and tests; do not let default library behavior become an implicit business rule.

## 11. Testing Malformed Unicode and Invalid Data

In addition to valid round-trips, test bad inputs:

| Case | Outcome |
|---|---|
| Truncated UTF-8 sequence | Decode error |
| Invalid UTF-8 continuation byte | Decode error |
| Java `String` with unpaired surrogate | Encode error |
| UTF-8 string exceeding byte limit | Encode error before writing |
| Decimal with locale comma | Reject if format requires period |
| Decimal with exponent outside policy | Reject or handle per explicit schema |
| Decimal precision/scale exceeding limits | Reject |
| Epoch day outside `LocalDate` range | Decode error |
| Nano adjustment outside `0..999999999` | Decode error |
| Unrecognized `ZoneId` | Decode error or policy-driven migration |
| Offset outside allowed range | Decode error |
| CRC mismatch | Do not return record to caller |
| Trailing bytes after payload | Decode error |

Never use locale-dependent `NumberFormat` to parse persistent decimals. The chosen format uses `BigDecimal(String)`, so the decimal separator is always a period and there are no thousands separators.

## 12. Versioning and Schema Evolution

When adding new fields, never arbitrarily change the order or meaning of old version fields. Increment the version and write a dedicated decoder:

~~~java
switch (version) {
    case 1 -> decodeV1(payload);
    case 2 -> decodeV2(payload);
    default -> throw new IOException("Unsupported record version");
}
~~~

Migration should read the old version, validate completely, convert to the domain object, encode the new version into a staging file, `force`, verify, and publish a new generation. Retain backups or old generations according to retention until migration is verified.

If you change the decimal policy (for example, from max scale 12 to scale 2), that is a schema/business change, not merely a parser change. You must decide whether to round or reject old records; never silently round data on read.

## 13. Complete Practice Workflow

1. **Create record:** accept Unicode name, decimal string, business date, `Instant`, `ZoneId`, and offset.
2. **Validate domain:** check nulls, name bounds, precision/scale, and time-zone policy.
3. **Encode:** use strict UTF-8, `BigDecimal.toPlainString`, epoch day, epoch second/nano, `ZoneId`, and offset.
4. **Frame:** write magic, version, payload length, payload, and CRC32C.
5. **Write staging:** create temp in the same directory, write all bytes, and `force` the file.
6. **Publish:** atomic move to a unique immutable name; fail if the provider does not support the requirement.
7. **Read bounded:** bound total bytes before decoding.
8. **Verify:** check manifest digest if present, frame length, magic/version, CRC, and each field.
9. **Round-trip:** compare Unicode, `BigDecimal` value and scale, date, and instant.
10. **Recover:** if the file is truncated or CRC fails, classify corruption; never repair silently.

## 14. Common Design Mistakes

- Using the default charset, making files environment-dependent.
- Using `String.length` as the UTF-8 byte length.
- Decoding with replacement characters and treating the data as valid.
- Using `double` for money or constructing `BigDecimal` from `double`.
- Failing to define scale, precision, and rounding policies.
- Storing local date-time without `ZoneId`/offset.
- Storing only time-zone abbreviations.
- Using the file's current timestamp as the business date.
- Allocating based on a length read from the file before checking limits.
- Using only CRC while claiming tamper resistance.
- Overwriting a file currently open by readers.
- Writing temp files on a different filesystem, moving, and assuming atomicity.
- Calling `force` only on the file while claiming the directory entry is definitely durable.
- Incrementing the version without keeping a decoder for older versions.

## 15. Acceptance Checklist

- [ ] UTF-8 encoding is explicitly specified.
- [ ] Malformed UTF-8 and malformed UTF-16 are rejected.
- [ ] String length is measured in bytes and has a hard limit.
- [ ] Unicode display text is preserved per policy.
- [ ] `BigDecimal` is constructed from strings, never via `double`.
- [ ] Precision, scale, and rounding policies are defined.
- [ ] Trailing zeros are preserved when scale is significant.
- [ ] `LocalDate` is separated from instants.
- [ ] `Instant` is stored for events that have occurred.
- [ ] `ZoneId` and original offset are stored when local context is needed.
- [ ] DST gaps/overlaps have policies and tests.
- [ ] Frames have magic, version, length, and checksums.
- [ ] Lengths are checked before allocation.
- [ ] Files are written to staging, forced, and published per verified capabilities.
- [ ] The read path has size bounds and strict validation.
- [ ] Round-trip tests cover Unicode, decimals, and date/time.
- [ ] Corruption tests never return invalid data to callers.

## Conclusion

Safely storing Unicode, decimal numbers, and date/time data requires a format that explicitly defines encoding, precision, and temporal semantics. Use strict UTF-8 with bounded byte lengths; construct `BigDecimal` from strings and define precision/scale; use `LocalDate` for business dates, `Instant` for points in time, and `ZoneId` plus offset to preserve time-zone context. Wrap fields in a versioned, length-bounded, CRC32C-checked frame; write to staging, `force`, and publish via atomic move according to filesystem capabilities; then read back and verify before passing data to business logic. Your test suite must prove exact round-trips and reject malformed data rather than silently transforming it.
