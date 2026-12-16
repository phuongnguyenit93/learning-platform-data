# Testing Bidirectional Serialization and Business Invariants

A file-based storage system must prove two things: data that is encoded and then decoded preserves its intended meaning, and state read back from disk still satisfies business rules. Simply checking that a file exists or that its byte count has not changed after writing is not enough. A file can be syntactically valid yet contain a negative balance, an invalid status, missing references, or mutually inconsistent records.

**Bidirectional serialization testing** (round-trip testing) verifies the path from objects to bytes and from bytes back to objects. **Business invariant testing** verifies that data after parsing, persistence, restart, or recovery still meets the conditions required by the application.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, learners design durable file-based storage in Java using `Path`, `Files`, record formats, and directory layouts. Therefore, tests must exercise the codec, file I/O, and recovery procedures together. This article explains how to define a round-trip contract, choose appropriate equality semantics, build fixtures, test malformed data, verify format compatibility, and protect cross-record invariants.

## 1. Why is bidirectional testing needed?

A record typically flows through a chain:

~~~text
Object in memory
       |
       v
  Encoder / Serializer
       |
       v
Bytes per file format
       |
       v
  File / Segment / Journal
       |
       v
  Decoder / Deserializer
       |
       v
Object after reading
       |
       v
Business validation
~~~

Each step can corrupt data in a different way:

- The encoder writes the wrong field or uses the wrong order.
- The decoder reads at the wrong offset or with the wrong data type.
- Relying on the platform default charset alters bytes across machines.
- Decimal numbers are rounded or change scale.
- Timestamps lose precision or are interpreted in a different timezone.
- Enums are persisted by ordinal and change meaning when enum order changes.
- An invalid header length causes the decoder to allocate excessive memory.
- A file is truncated or has flipped bits, yet the parser still constructs an object.
- Parsed data is syntactically valid but violates business rules.
- Individual records are valid on their own, yet contradict other records.

A test that only calls serialize and then deserialize on the same object can miss bugs in the file-writing layer, atomic replace, checksums, journals, and recovery. Tests are needed at each layer, along with at least some end-to-end tests going through real files.

## 2. Defining the round-trip contract

Given `encode` and `decode`:

- `encode`: `Object → byte[]`
- `decode`: `byte[] → Object`

The basic check is:

\[
decode(encode(x)) \equiv x
\]

Equivalence here means **contractual equivalence**, not necessarily that the two objects share identity or always produce identical bytes.

For example:
- ID, owner, status, and version must be preserved unchanged.
- `BigDecimal` may need to preserve scale if scale is part of the format.
- If the domain cares only about numeric value, `12.0` and `12.00` may be considered equivalent.
- A `Map` may not need to preserve order if the format does not guarantee ordering.
- A timestamp may only have millisecond precision if the format specifies that; if the domain requires nanoseconds, precision must not be silently truncated.

The round-trip contract must explicitly state which fields must be preserved verbatim, which are canonicalized, and which are recomputed from other data.

### 2.1. Two directions to verify

**Object → bytes → object**

~~~text
x -> encode(x) -> bytes -> decode(bytes) -> x'
assert equivalent(x, x')
~~~

This check catches dropped fields, changed types, charset mismatches, wrong scales, or corrupted timestamps.

**Bytes → object → bytes**

~~~text
bytes -> decode(bytes) -> x -> encode(x) -> bytes'
assert canonical(bytes) == bytes'
~~~

This check is useful when the format defines a canonical representation. If the format allows multiple byte representations for the same meaning, direct byte comparison may be too strict; in that case, compare objects after canonicalization or compare normalized fields.

### 2.2. Round-trip tests do not prove business correctness

If both the encoder and decoder make the same mistake, they can cancel each other out. For example, both might accidentally write and read `amount` in place of `fee`. The round-trip test still passes because data comes back matching the original object in the wrong slots, yet the format is incompatible with other consumers or older versions.

Therefore, add:
- Golden fixtures with independently verified bytes.
- Tests reading files created by previous versions.
- Tests reading files created by other implementations, if any exist.
- Business invariant tests after decoding.
- Migration and recovery tests on real persisted files.

## 3. Distinguishing byte equality, object equality, and semantic equality

Three forms of equality are frequently confused:

| Form | Compares | Appropriate when |
|---|---|---|
| Byte equality | Two byte sequences match bit-for-bit | Canonical formats, checksums, golden files |
| Object equality | `equals`/`hashCode` or field-by-field equality | DTOs with well-defined equality contracts |
| Semantic equality | Equivalent business meaning | Normalization, derived fields, or precision policies apply |

`BigDecimal` example:

~~~java
new BigDecimal("12.0").equals(new BigDecimal("12.00")) // false
new BigDecimal("12.0").compareTo(new BigDecimal("12.00")) == 0 // true
~~~

If the format guarantees scale preservation, use `equals`. If the domain only cares about monetary value normalized to currency scale, canonicalize before comparing and verify the currency.

Do not use a single generic `deepEquals` across all record types when fields require distinct comparison rules.

## 4. Designing a testable file format

A file format should clearly define:

- Magic number to identify the file type.
- Format version.
- Record type or schema identifier.
- Frame or payload length.
- Byte order rules.
- Charset.
- Representation of null and optional fields.
- Representation of numbers, timestamps, and enums.
- Checksum or integrity field.
- Limits on lengths, element counts, and record size.
- Handling of unknown fields and unsupported versions.

Example frame structure:

~~~text
+------------+---------+-------------+----------------+----------+
| Magic (4B) | Version | Payload Len | Payload        | CRC32C   |
+------------+---------+-------------+----------------+----------+
| 4 bytes    | 2 bytes | 4 bytes     | N bytes        | 4 bytes  |
+------------+---------+-------------+----------------+----------+
~~~

The decoder must validate the header and length limits before allocating buffers. Never trust a length read from a file because the file may be corrupted or tampered with.

Checksums detect accidental corruption. If protection against intentional tampering is required, use a MAC or signature with a protected key; a checksum is not a data-origin authentication mechanism.

## 5. Choosing stable field representations

### 5.1. Strings and charsets

Always specify a charset explicitly, typically UTF-8:

~~~java
byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);
~~~

When reading untrusted data, use `CharsetDecoder` with the malformed-input action set to `REPORT` to reject invalid UTF-8 bytes rather than silently substituting a replacement character.

Never rely on the machine's default charset. The same file must decode identically on environments with different locales or default charsets.

`DataOutputStream.writeUTF` uses Modified UTF-8 and caps encoded length at 65,535 bytes. If the file format needs standard UTF-8, long strings, or interoperability with other systems, write an explicit length prefix and UTF-8 bytes instead of relying on `writeUTF`.

Java native serialization via `ObjectOutputStream`/`ObjectInputStream` is generally a poor choice for long-lived durable file formats: its representation is tightly coupled to class definitions, `serialVersionUID`, and object graphs; class changes can cause hard-to-manage compatibility breaks. Deserializing untrusted data also carries gadget-chain risks. If reading legacy native serialization is unavoidable, use an `ObjectInputFilter` with an allowlist restricting classes as well as depth/reference/array limits; do not expose that stream to arbitrary data. For new formats, prefer explicit schemas, versioning, and length checks.

### 5.2. Integers and decimals

- Fix byte order, such as big-endian.
- Check for overflow during type conversions.
- Do not use `float`/`double` for money when exact decimal arithmetic is required.
- For `BigDecimal`, explicitly define whether scale is preserved or normalized.
- Bound precision and scale according to the business domain.

Money can be stored as integer minor units if the currency has a fixed scale rule. If using `BigDecimal`, store the unscaled value and scale or a canonical decimal representation.

### 5.3. Time

Use `Instant` when an absolute point in time is needed. Store epoch seconds and nano adjustment, or a canonical representation with defined precision.

If storing `LocalDateTime`, a timezone/zone policy must exist in the business layer because `LocalDateTime` alone does not define an absolute instant.

Test cases:
- Before and after UTC midnight.
- Positive and negative offsets.
- DST transitions.
- Nanosecond or millisecond boundaries.
- Pre- and post-epoch values if allowed by the format.

### 5.4. Enums and status

Never store an enum's ordinal as a durable identifier:

~~~java
enum State {
    ACTIVE, FROZEN, CLOSED
}
~~~

Inserting a new enum constant in the middle shifts the ordinals of subsequent constants. Store stable codes such as `"active"`, `"frozen"`, `"closed"`, or reserved numeric codes that are never reused.

The decoder must have an explicit policy for unknown codes: reject, preserve as an unknown value, or quarantine the record. Never silently map an unknown status to `ACTIVE`.

### 5.5. Null, missing, and default

Distinguish between:
- A field absent in an older version.
- A field present with a `null` value.
- A field with a default value.
- An empty field.
- A field unsupported by the reader.

These states can carry different business meanings. When adding a new field, define the default for legacy records and test migration.

## 6. Example record and business invariants

Suppose a file store persists accounts:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

enum AccountStatus {
    ACTIVE, FROZEN, CLOSED
}

record AccountRecord(
    String accountId,
    String ownerId,
    BigDecimal balance,
    String currency,
    Instant updatedAt,
    AccountStatus status,
    long version
) {}
~~~

Example invariants:
- `accountId` and `ownerId` are non-blank.
- `balance` is non-null, with precision and scale within bounds.
- `currency` is a supported code.
- `updatedAt` is non-null.
- `status` belongs to the valid set of states.
- `version` is non-negative and monotonically increasing.
- `CLOSED` accounts cannot accept new debit transactions.
- If overdraft is disallowed, `balance` is non-negative.

Place validation in constructors/factories or the domain layer so invalid objects are hard to construct. However, the decoder must still validate inputs because old or modified files may contain invalid values.

In this example, the codec checks conditions required for the format and safe object construction. Rules like disallowing a negative balance depend on product policy, so they belong in a separate domain validator executed both after decoding and before business commit. If the system permits overdrafts, a negative balance can be a valid state.

## 7. Example versioned and checksummed codec

The example below illustrates a simple frame for `AccountRecord`. It uses length-prefixed UTF-8, stable enum codes, unscaled value + scale for `BigDecimal`, seconds/nanos for `Instant`, and `CRC32C` verification.

This is an illustrative format for learning how to test. A real system must lock down domain-specific bounds, schema evolution, and transaction protocols before releasing a format.

~~~java
import java.io.*;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.*;
import java.nio.file.*;
import java.time.Instant;
import java.util.zip.CRC32C;

final class AccountCodec {
    private static final int MAGIC = 0x41434354;
    private static final short VERSION = 1;
    private static final int MAX_STRING_BYTES = 4096;
    private static final int MAX_INTEGER_BYTES = 64;
    private static final int MAX_FRAME_BYTES = 64 * 1024;

    static byte[] encode(AccountRecord record) throws IOException {
        validate(record);

        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(payloadBytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);

            writeString(out, record.accountId());
            writeString(out, record.ownerId());

            BigDecimal amount = record.balance();
            out.writeInt(amount.scale());
            byte[] unscaled = amount.unscaledValue().toByteArray();
            out.writeInt(unscaled.length);
            out.write(unscaled);

            writeString(out, record.currency());
            out.writeLong(record.updatedAt().getEpochSecond());
            out.writeInt(record.updatedAt().getNano());
            writeString(out, statusCode(record.status()));
            out.writeLong(record.version());
        }

        byte[] payload = payloadBytes.toByteArray();
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame exceeds maximum size");
        }

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        frameBytes.write(payload);
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt((int) crc.getValue());
        }
        return frameBytes.toByteArray();
    }

    static AccountRecord decode(byte[] frameBytes) throws IOException {
        if (frameBytes == null
                || frameBytes.length < 10
                || frameBytes.length > MAX_FRAME_BYTES + 4) {
            throw new IOException("Invalid frame length");
        }

        int payloadLength = frameBytes.length - Integer.BYTES;
        CRC32C crc = new CRC32C();
        crc.update(frameBytes, 0, payloadLength);

        int storedCrc = ByteBuffer.wrap(
            frameBytes, payloadLength, Integer.BYTES
        ).getInt();

        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C mismatch");
        }

        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(frameBytes, 0, payloadLength))) {

            if (in.readInt() != MAGIC) {
                throw new IOException("Invalid magic number");
            }

            short version = in.readShort();
            if (version != VERSION) {
                throw new IOException("Unsupported format version: " + version);
            }

            String accountId = readString(in);
            String ownerId = readString(in);

            int scale = in.readInt();
            if (scale < -18 || scale > 18) {
                throw new IOException("Scale out of bounds");
            }

            int integerLength = in.readInt();
            if (integerLength <= 0 || integerLength > MAX_INTEGER_BYTES) {
                throw new IOException("Invalid unscaled integer length");
            }

            byte[] unscaledBytes = new byte[integerLength];
            in.readFully(unscaledBytes);
            BigDecimal balance =
                new BigDecimal(new BigInteger(unscaledBytes), scale);

            String currency = readString(in);
            long epochSecond = in.readLong();
            int nano = in.readInt();
            if (nano < 0 || nano > 999_999_999) {
                throw new IOException("Nano adjustment out of range");
            }

            Instant updatedAt;
            try {
                updatedAt = Instant.ofEpochSecond(epochSecond, nano);
            } catch (RuntimeException ex) {
                throw new IOException("Invalid Instant", ex);
            }

            AccountStatus status = parseStatus(readString(in));
            long recordVersion = in.readLong();

            if (in.available() != 0) {
                throw new IOException("Trailing bytes in frame");
            }

            AccountRecord record = new AccountRecord(
                accountId, ownerId, balance, currency,
                updatedAt, status, recordVersion
            );
            validate(record);
            return record;
        } catch (EOFException ex) {
            throw new IOException("Truncated frame", ex);
        }
    }

    private static void writeString(DataOutputStream out, String value)
            throws IOException {
        ByteBuffer encoded;
        try {
            encoded = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        } catch (CharacterCodingException ex) {
            throw new IOException("String is not valid Unicode", ex);
        }

        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        if (bytes.length > MAX_STRING_BYTES) {
            throw new IOException("String exceeds maximum length");
        }
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readString(DataInputStream in) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > MAX_STRING_BYTES) {
            throw new IOException("Invalid string length");
        }

        byte[] bytes = new byte[length];
        in.readFully(bytes);

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        try {
            return decoder.decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException ex) {
            throw new IOException("Invalid UTF-8", ex);
        }
    }

    private static String statusCode(AccountStatus status) {
        return switch (status) {
            case ACTIVE -> "active";
            case FROZEN -> "frozen";
            case CLOSED -> "closed";
        };
    }

    private static AccountStatus parseStatus(String code)
            throws IOException {
        return switch (code) {
            case "active" -> AccountStatus.ACTIVE;
            case "frozen" -> AccountStatus.FROZEN;
            case "closed" -> AccountStatus.CLOSED;
            default -> throw new IOException("Unsupported status code");
        };
    }

    private static void validate(AccountRecord record) throws IOException {
        if (record == null
                || record.accountId() == null || record.accountId().isBlank()
                || record.ownerId() == null || record.ownerId().isBlank()
                || record.balance() == null
                || record.currency() == null
                || record.updatedAt() == null
                || record.status() == null
                || record.version() < 0) {
            throw new IOException("Account record is missing required fields");
        }

        if (record.balance().precision() > 38
                || record.balance().scale() < -18
                || record.balance().scale() > 18) {
            throw new IOException("Balance exceeds format bounds");
        }

        if (!record.currency().matches("[A-Z]{3}")) {
            throw new IOException("Invalid currency code");
        }
    }
}
~~~

This example uses switch expressions, requiring Java 14 or later; records require Java 16 or later. On Java 11, replace records with immutable classes and switch expressions with switch statements. `CRC32C` has been available since Java 9.

Notes:
- The illustrative code enforces scale and precision bounds; a real domain must define bounds per currency.
- The example does not yet define a migration reader for older versions.
- `CRC32C` detects random byte errors, not an active attacker modifying both payload and checksum.
- If the format permits unknown fields or extensions, you cannot simply reject all trailing bytes; an explicit schema policy is required.
- Frame size is bounded before allocating buffers to prevent length bombs.

## 8. Basic round-trip testing

For a valid record, assert semantic equality after encode/decode.

~~~java
@Test
void accountRoundTripPreservesAllFields() throws Exception {
    AccountRecord original = new AccountRecord(
        "acc-100",
        "user-42",
        new BigDecimal("1250.50"),
        "USD",
        Instant.parse("2026-12-09T04:30:15.123456789Z"),
        AccountStatus.ACTIVE,
        7L
    );

    byte[] bytes = AccountCodec.encode(original);
    AccountRecord decoded = AccountCodec.decode(bytes);

    assertEquals(original.accountId(), decoded.accountId());
    assertEquals(original.ownerId(), decoded.ownerId());
    assertEquals(0, original.balance().compareTo(decoded.balance()));
    assertEquals(original.balance().scale(), decoded.balance().scale());
    assertEquals(original.currency(), decoded.currency());
    assertEquals(original.updatedAt(), decoded.updatedAt());
    assertEquals(original.status(), decoded.status());
    assertEquals(original.version(), decoded.version());
}
~~~

Do not test only a single default object. Create fixtures for:
- ASCII and Unicode strings.
- Empty strings where permitted.
- Negative, zero, and boundary numeric values.
- Decimals with varying scales.
- Timestamps with non-zero nanoseconds.
- Every valid enum code.
- Present and absent optional fields.
- Empty collections and collections at the maximum bound.
- Records near the maximum frame size.

## 9. Round-trip tests for canonical bytes

If the encoder produces a canonical representation, you can verify:

~~~java
@Test
void canonicalEncodingIsStable() throws Exception {
    AccountRecord original = sampleAccount();

    byte[] first = AccountCodec.encode(original);
    AccountRecord decoded = AccountCodec.decode(first);
    byte[] second = AccountCodec.encode(decoded);

    assertArrayEquals(first, second);
}
~~~

This test catches non-deterministic encoders, changing field order, or unintended timestamp/decimal normalization.

Do not apply byte equality if the format allows unordered maps, flexibly ordered optional fields, or multiple representations with identical meaning. In those cases, test semantic equality and the canonicalization contract separately.

## 10. Golden fixtures and independent encoder/decoder tests

A golden fixture is a byte sequence created and reviewed independently, accompanied by a description of the expected fields.

~~~text
fixtures/
  account-v1-active.bin
  account-v1-frozen.bin
  account-v1-unicode.bin
  account-v1-zero-balance.bin
  account-v1-max-length.bin
~~~

Fixture reading test:
1. Load bytes from the fixture.
2. Decode with the current implementation.
3. Compare each field against the expected values defined in the test.
4. Encode the object and compare against the fixture if the format is canonical.

Golden fixtures detect symmetric bugs when both the encoder and decoder change together in an incompatible way. Do not generate a fixture using the very implementation under test and treat it as authoritative by default; review the format spec or use an independent implementation.

## 11. Testing business invariants

Round-trip tests may pass even when the data is wrong in business terms—for instance, a record with a negative balance, a non-existent owner, or a regressed version.

An invariant is a condition that must hold across every valid state. Invariants can be grouped into:

**Field-level invariants**
- Non-blank ID.
- Amount within range.
- Valid timestamp.
- Non-negative version.
- String within length limits.

**Record-level invariants**
- A `CLOSED` account cannot accept new debits.
- A record cannot have both `deletedAt` and `ACTIVE` status.
- Certain document types must have an owner.
- Non-negative balance if the product does not support overdrafts.

**Cross-record invariants**
- Unique IDs.
- Every foreign reference points to an existing record.
- Parent and child belong to the same tenant if policy requires it.
- Sequences do not repeat or go backward.
- Total debits and credits balance per ledger rules.
- A transaction has a single commit outcome.

**Store-level invariants**
- Manifest points to an existing generation.
- Indexes never point out of file bounds or into the middle of a record.
- Record count matches the summary.
- Journal sequence does not exceed the committed high-water mark.
- Checksums and digests match.
- No two generations share an ID with conflicting contents.

## 12. Where should business validation live?

Do not validate only at the UI or API layer. Data may come from:
- Legacy files.
- Backup restores.
- Migrations.
- Imports.
- Background jobs.
- Operational tools.
- Another application version.

Layer responsibilities:

| Layer | Checks |
|---|---|
| Decoder | Structure, length, magic, version, encoding, and checksum |
| Domain constructor/factory | Field- and record-level invariants |
| Repository/store validator | Unique IDs, references, sequences, and consistency |
| Recovery/restore validator | Store-wide invariants after replay |
| API/service | Authorization and business preconditions for new operations |

The decoder should not enforce all business rules on its own because it may only see one record at a time. However, the decoder must reject invalid structures, and the domain layer must reject invalid records before admitting them to active state.

## 13. Testing invariants after real file reads and writes

In-memory codec tests are not enough. A test going through the repository is needed:

~~~java
@Test
void persistedRecordRoundTripPreservesBusinessState() throws Exception {
    Path file = tempDir.resolve("accounts.dat");
    AccountRecord original = sampleAccount();

    accountStore.write(file, original);
    AccountRecord restored = accountStore.read(file);

    assertAccountEquivalent(original, restored);
    assertTrue(restored.balance().signum() >= 0);
    assertTrue(restored.version() >= 0);
}
~~~

This test assumes `accountStore` implements framing and atomic writes. It should also verify:
- The file is published properly.
- No temp files remain after success.
- Temp files are cleaned up or quarantined after failure.
- Reading after a restart still returns the correct record.
- Checksums and lengths are verified.
- Records are never returned from an uncommitted manifest or generation.

If the repository stores multiple records, read the entire store and execute store-level invariant checks after writes.

## 14. Property-based testing

Example-based tests check only hand-picked values. Property-based testing generates varied inputs using generators to uncover edge combinations the test author did not anticipate.

Useful properties:

- For all valid records `x`: `decode(encode(x))` is equivalent to `x`.
- For arbitrary non-conforming bytes: the decoder rejects them in a controlled manner.
- Encoding an object does not mutate the object's state.
- Normalizing twice gives the same result as normalizing once.
- Version never decreases after an update.
- After any sequence of valid operations, all invariants still hold.
- Decoding never reads past frame boundaries.

Pseudo-code:

~~~java
@Property
void everyValidAccountSurvivesRoundTrip(
        @ForAll("validAccounts") AccountRecord account) throws Exception {

    AccountRecord decoded =
        AccountCodec.decode(AccountCodec.encode(account));

    assertAccountEquivalent(account, decoded);
}
~~~

Generators must produce domain-valid data. Separate generators for valid data and near-valid/invalid data to exercise both paths.

You can use jqwik, QuickTheories, or another property-based testing tool. If the project has no such library, write deterministic generators with a fixed seed and print the seed on failure for reproducibility.

## 15. Boundary testing

Boundary values often uncover bugs more effectively than many typical examples.

| Field | Cases to test |
|---|---|
| String | Empty, one byte, exact max, max + 1, multi-byte Unicode |
| Length | -1, 0, exact payload length, larger than file, exceeding max |
| Decimal | Zero, negative, max precision, min/max scale, out of range |
| Timestamp | Epoch, pre-epoch, nano 0, nano 999999999, out-of-range values |
| Version | 0, 1, max supported, negative, future version |
| Enum | All known codes, unknown code, empty code |
| Collection | Empty, 1 element, max, max + 1, duplicate keys |
| File | Empty, header-only, missing checksum, trailing bytes, mid-field truncation |

The `max + 1` test must verify that the decoder rejects the input before allocating a large buffer.

## 16. Corruption and malformed-input testing

A corrupted file may contain:
- Wrong magic number.
- Unsupported version.
- Negative or oversized length.
- Invalid UTF-8.
- Truncated decimal bytes.
- Out-of-range nanos.
- Unknown enum code.
- Bad CRC.
- Missing bytes in a frame.
- Trailing bytes not allowed by the format.
- Multiple frames where the second frame is corrupted.

Tests should verify:
- The decoder throws an exception of the expected type and message.
- No partially valid object is returned.
- Read-only operations never modify the source file.
- Unbounded length-based allocations never occur.
- No infinite loops occur on EOF or zero-progress reads.
- The repository never publishes corrupted records into the index or manifest.

Do not test only single-bit flips. Truncate files at multiple offsets, replace lengths with boundary values, and construct frames with valid checksums but invalid business fields.

## 17. Fuzzing the decoder

Fuzzing feeds arbitrary byte sequences into the decoder to find crashes, hangs, allocation bugs, or out-of-bounds parser reads.

A simple fuzz harness calls the decoder with arbitrary input:

~~~java
static void fuzzOneInput(byte[] input) {
    try {
        AccountCodec.decode(input);
    } catch (IOException expected) {
        // Invalid input is rejected.
    }
}
~~~

Fuzz tests should monitor for:
- No `OutOfMemoryError` from length bombs.
- No infinite loops.
- No unchecked exceptions triggered by input.
- No array index or arithmetic overflow.
- No object returned for invalid frames.
- Decode latency bounded proportionally to input size.

In real fuzzing, enforce input size limits, timeouts, and memory limits. Save failing seeds/corpora as regression tests.

## 18. Testing schema compatibility and format versions

Files can outlive the application version that wrote them. Therefore, tests must cover:
- New reader reading old files.
- New writer creating files handled by old readers per the defined policy.
- New fields having valid defaults when reading old versions.
- Unknown fields ignored or preserved per the contract.
- Unknown enum codes never coerced into a dangerous default state.
- Migrations preserving precision and identity.
- Whether rolling back the application can read written data or requires a format downgrade.

Golden fixtures should be kept in the repository as long-term compatibility artifacts. When changing the format, add new fixtures while retaining old fixtures for all still-supported versions.

Do not bump the format version merely for internal implementation changes when bytes remain identical. Conversely, if byte layout or semantics change, version the format.

## 19. Testing migration and canonicalization

Migrations may change representation while preserving semantics per the contract.

For example:
- Version 1 stores millisecond timestamps.
- Version 2 stores epoch seconds and nanoseconds.
- Version 1 stores status ordinals.
- Version 2 stores stable status codes.
- Version 1 lacks currency; version 2 requires currency.

Migration tests must:
1. Read an old-version fixture.
2. Run the converter.
3. Verify preserved fields.
4. Verify defaults for new fields.
5. Verify business invariants.
6. Write the new version.
7. Read it back with the new reader.
8. Compare semantic state before and after.

If normalization alters representation, define the canonical form. For instance, trim whitespace only when allowed by the domain; never automatically lowercase IDs or alter Unicode normalization if doing so could collapse two distinct IDs into one.

## 20. Testing cross-record invariants

Some rules can only be checked across multiple records:

**Uniqueness**
- No two accounts share an `accountId`.
- No two transactions share an idempotency key within the defined spatial/temporal scope.

**Referential integrity**
- Every `ownerId` references an existing user.
- Every child record references a valid parent.
- References do not cross tenant boundaries.

**Ordering**
- Sequences increase monotonically.
- New versions are greater than old versions.
- Journals do not contain two commits with the same transaction sequence.

**Ledger**
- Total debits and credits balance per currency.
- Snapshot balances match balances obtained by replaying events.
- No events appear after `CLOSED` status if policy forbids it.

Example ledger check:

~~~java
static void assertBalanced(
        BigDecimal totalDebits,
        BigDecimal totalCredits) {
    if (totalDebits.compareTo(totalCredits) != 0) {
        throw new IllegalStateException("Ledger is unbalanced");
    }
}
~~~

With multiple currencies, group by currency and apply per-currency precision/rounding policies. Never sum USD and EUR into a single total to check balance.

## 21. Metamorphic testing for business operations

Metamorphic tests check relationships between runs or input transformations when knowing the exact full output beforehand is difficult.

Examples:
- Writing and reading back a record does not change total record count.
- Encode/decode does not alter total balances.
- Rebuilding an index from data files yields the same lookup results as the old index.
- Replaying the same journal twice under idempotent recovery yields the same state.
- Reordering inputs does not change the result if business logic is order-independent.
- Running compaction and rescanning yields the same active record set.
- Snapshotting and restoring yields the same logical state at the high-water mark.

Metamorphic relations must fit the domain. If event ordering is meaningful, never assume reordering preserves results.

## 22. Testing crashes, atomic writes, and recovery

Correct serialization alone does not guarantee safe file publication. Inject faults around these points:
- Before creating temp file.
- After creating temp file.
- Between writing header and payload.
- Between payload and checksum.
- After forcing file.
- Before atomic move.
- After move but before updating manifest.
- Between updating data and index.
- During journal replay.

After each crash point:
1. Restart the store.
2. Run recovery.
3. Read all accessible records.
4. Check checksums and format.
5. Run business invariants.
6. Determine which transactions committed and which must roll back.
7. Verify no duplicates or loss of committed records.

Do not test only in-process exceptions. Some faults must be simulated by killing the process or cutting power in a dedicated test environment to verify persistence semantics.

## 23. Testing concurrency and consistency

When multiple threads or processes operate concurrently:
- Two writers must not create duplicate IDs.
- Version checks must detect lost updates.
- Readers must not observe half-written records.
- Index and data must belong to the same generation or follow a recovery protocol.
- `FileLock` must be used over the proper scope.
- Atomic replace must never expose temp files to readers.
- Retries must not apply a transaction twice.

Write barrier-based tests where multiple writers update the same record concurrently. Verify that one of the chosen policies is enforced: serialization via locking, version-based compare-and-swap, or conflict rejection.

Never use `Thread.sleep` to assume ordering. Use `CountDownLatch`, `CyclicBarrier`, or synchronization primitives to construct repeatable schedules.

## 24. Testing after backup and restore

Backup/restore must preserve both serialization contracts and business invariants:

- Backups are created from committed generations.
- Manifests record schema/format versions.
- Digests match after copying.
- Restored data is readable by the expected reader.
- Journal replay stops at a valid high-water mark.
- Deletion ledgers are applied.
- Rebuilt indexes match the data.
- Record counts and business invariants hold.
- Deleted records do not reappear.
- Records committed before the high-water mark are not lost.

A backup with valid checksums can still contain invalid business state if the snapshot was taken mid-transaction or a prior logic bug existed. Therefore, restore verification must include both integrity and semantic validation.

## 25. Categorizing tests by tier

| Test tier | Goal | Examples |
|---|---|---|
| Unit codec | Encode/decode individual fields | Round-trip, enum, decimal, time |
| Format conformance | Adhere to layout/version | Golden fixtures, byte order, magic |
| Negative parser | Reject malformed bytes | Truncation, length bomb, bad CRC |
| Domain validation | Record-level invariants | Balance, status, owner |
| Repository integration | Read/write real files | Atomic write, restart, checksum |
| Store consistency | Cross-record invariants | Unique IDs, references, ledger |
| Recovery | Recover after crashes | Journal replay, temp cleanup |
| Concurrency | Multiple writers/readers | Locks, version conflicts |
| Migration | Version compatibility | Old fixtures, converters |
| Backup/restore | Reconstruct generations | Manifest, digest, business checks |

Each tier can run at a different cadence. Unit codec tests can run on every commit; crash tests or restore drills can run on pipelines or scheduled cadences.

## 26. Organizing test data

Use descriptive fixture names:
- `account-v1-active.bin`
- `account-v1-frozen.bin`
- `account-v1-unicode.bin`
- `account-v1-negative-balance.bin`
- `account-v1-truncated.bin`
- `account-v1-invalid-crc.bin`
- `account-v2-with-currency.bin`

Include metadata:
- Format version.
- Fixture creation source.
- Expected decoded values or expected error.
- Fixture digest if integrity protection is needed.
- Test purpose.
- Application version that produced the fixture.

Never use real production data in fixtures. Use synthetic data free of personal information or secrets.

## 27. Common testing mistakes

- Testing encode without testing decode.
- Testing only round-trip, allowing symmetric encoder/decoder bugs to pass.
- Asserting byte equality when the format is not canonical.
- Skipping Unicode and charset tests.
- Using enum ordinals.
- Using `float`/`double` for money.
- Not bounding lengths before allocation.
- Not testing mid-field truncation.
- Not testing older versions.
- Validating only single records while ignoring store-wide invariants.
- Testing codecs only in memory without real files.
- Skipping crashes across multiple files.
- Skipping restart and recovery tests.
- Skipping backup/restore tests.
- Using overly simplistic sample data.
- Discarding seeds from property/fuzz tests, making failures hard to reproduce.

## 28. Checklist for every file format

- Has magic, version, and record type.
- Has defined byte order and charset.
- Has rules for null, missing, and default values.
- Uses stable enum codes.
- Decimals and timestamps have precision policies.
- Lengths are checked before allocation.
- Has an appropriate checksum or integrity mechanism.
- Decoder rejects malformed inputs cleanly.
- Round-trip tests cover every field.
- Golden fixtures protect compatibility.
- Migration tests preserve semantic state.
- Business invariants are checked after decoding.
- Repository tests exercise real files.
- Recovery tests verify post-crash state.

## 29. Checklist for business invariants

- Express invariants as assertable conditions.
- Identify field-, record-, cross-record-, and store-level invariants.
- Check at domain boundaries and after recovery.
- Maintain generators for both valid and invalid data.
- Test boundaries and overflow.
- Test uniqueness, referential integrity, and sequences.
- Test state before/after migration.
- Test idempotent replay.
- Test backup restore and deletion replay.
- Document which invariants require transactions or locks under concurrent writers.

## 30. Principles to uphold in source code

- Define the round-trip contract before writing the codec.
- Distinguish byte equality, object equality, and semantic equality.
- Use stable charsets, byte orders, and enum codes.
- Never trust lengths or versions read from files.
- Bound sizes for strings, collections, decimals, and frames.
- Never let a parser construct partially valid objects.
- Test both object-to-bytes-to-object and bytes-to-object-to-bytes.
- Use golden fixtures to catch symmetric encoder/decoder bugs.
- Use property-based and fuzz testing for broad input combinations.
- Enforce business invariants at record, cross-record, and store levels.
- Test against real files, after restarts, during recovery, and across restores.
- Version formats and retain old fixtures for compatibility.
- Do not treat checksums as proof against intentional tampering.
- Save seeds/corpora from randomized tests to reproduce failures.
- Publish generations only after data and invariants are verified.

Bidirectional serialization testing proves that records move from objects to bytes and back according to contract. Business invariant testing proves that this data remains valid within the application and store context. By combining round-trip tests, golden fixtures, property/fuzz tests, corruption checks, compatibility tests, file integration tests, and recovery tests, a system can catch both format and domain-state errors before bad data is served or propagated into backups.
