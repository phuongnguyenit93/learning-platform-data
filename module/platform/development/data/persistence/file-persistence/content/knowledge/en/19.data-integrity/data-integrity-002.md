# Validating Signatures, Versions, and Declared Sizes

Before reading the contents of a storage file, an application needs to determine whether the file matches the expected format, whether the structural version is supported, and whether declared sizes fall within safe bounds. Deserializing an unvalidated file immediately can cause the application to misread the format, allocate excessive memory, read past record boundaries, or interpret legacy data under a new schema.

A safe read pipeline begins with identification markers (magic/signature), proceeds with format version and header length, then verifies payload length, size limits, checksums, and record structure. Only after these checks pass should the payload be handed to deserialization or migration.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based storage in Java using `Path`, `Files`, record formats, and directory organization. Validating signatures, versions, and declared sizes is part of integrity control, recovery, and backup: applications must detect malformed data before overwriting, truncating, or publishing it as valid state.

After completing this lesson, learners will be able to:

- Explain the roles of magic bytes, format version, and header length.
- Distinguish file format versions from business schema versions.
- Verify declared lengths against actual file size.
- Detect negative numbers, integer overflows, truncated headers, and incomplete payloads.
- Enforce limits on files, records, strings, element counts, and structural nesting depth.
- Verify checksums before deserializing.
- Handle older versions, newer versions, and extension fields in a controlled manner.
- Read files using `FileChannel`/`ByteBuffer` without loading all data into RAM.
- Design tests for truncated files, byte corruption, invalid lengths, and incompatible headers.

## 1. Why Validate Before Deserializing?

A file ending in `.dat`, `.bin`, or `.json` does not prove its contents conform to the format. A file may:

- Have been partially written when a process died.
- Have been replaced by a file from another module or version.
- Have been truncated during copy or restore.
- Have a valid header whose payload length was altered.
- Have a record length exceeding the remaining data.
- Contain a newer version that older software does not understand.
- Have some bytes corrupted due to device or transfer errors.
- Have been crafted intentionally to make the application allocate huge memory or loop excessively.

Deserializing before validating increases risk. An invalid length can trigger an `OutOfMemoryError`; an overflowing offset can cause the parser to read the wrong region; an incompatible version can cause fields to be misinterpreted without a clear exception.

The processing order should be:

    Path/file identity
        -> magic/signature
        -> format version
        -> header length and flags
        -> declared length and bounds
        -> file size and record boundaries
        -> checksum/integrity
        -> structural validation
        -> deserialize
        -> schema migration (if required)
        -> publish/use

Each step may use only data verified to the required extent by preceding steps.

## 2. Three Identification Layers to Distinguish

A file format typically includes at least three types of identification metadata:

| Layer | Example | Question Answered |
| --- | --- | --- |
| Magic/signature | 4 fixed bytes at start of file | Is this the file type this parser understands? |
| Format version | Major/minor or format revision | Are byte encoding and header layout compatible? |
| Schema version | Version of the business data structure | Are fields and business semantics compatible? |

Format version changes when physical representation changes, such as changing byte order, header layout, or record framing. Schema version changes when business data structure changes, such as adding a `customerTier` field or changing the meaning of `status`.

Both versions can evolve independently. A file with a supported format version can still contain a schema version the application does not yet understand. Conversely, the same business schema may be stored in two different formats.

## 3. Magic Bytes and Format Signatures

Magic bytes are a fixed sequence of bytes at a defined location, usually the beginning of the file. Example:

    46 50 44 42

These bytes correspond to the ASCII characters `FPDB`. In Java this can be declared as:

    private static final byte[] MAGIC = {
        0x46, 0x50, 0x44, 0x42
    };

When reading, compare byte by byte. Do not convert to a `String` and compare if the format specifies binary bytes; character encoding conversion can alter data or produce replacement characters.

Magic bytes should be distinctive enough to avoid confusion with other files. Four bytes may suffice for a simple internal format; systems requiring stronger protection against misidentification can use longer signatures and header checksums.

Magic is not an origin-authentication mechanism. Anyone creating a file can easily copy the magic bytes. It only helps identify the format and detect certain classes of wrong-target files.

## 4. The Header Is the Parser's Contract

The header should describe how to read the rest of the file:

- Magic/signature.
- Format major and minor versions.
- Header length.
- Flags or feature bits.
- Payload length.
- Header and payload checksums if required by the format.
- Schema version or store identity.
- Reserved fields with explicit rules.

The header needs a fixed layout, a defined byte order, and a size limit. Do not use default Java object serialization as a long-term contract if you need control over format, compatibility, and pre-deserialization validation.

### 4.1. Example 32-Byte Header Layout

An illustrative format may define:

| Offset | Size | Field | Rules |
| --- | ---: | --- | --- |
| 0 | 4 | Magic | ASCII bytes FPDB |
| 4 | 2 | Major version | Unsigned 16-bit |
| 6 | 2 | Minor version | Unsigned 16-bit |
| 8 | 4 | Header length | Unsigned 32-bit |
| 12 | 4 | Flags | Bit field |
| 16 | 8 | Payload length | Signed 64-bit, must be non-negative |
| 24 | 4 | Payload CRC32C | Payload checksum |
| 28 | 4 | Header CRC32C | Checksum of full header with this field set to 0 |

All integers use big-endian byte order. Minimum header size is 32 bytes; versions with extensions may be longer but must not exceed a configured limit, such as 4096 bytes.

This is an illustrative format for learning design principles, not a mandatory standard for every application. If an existing format is already published, follow its current layout and version policy.

## 5. Check Magic Before Interpreting Other Fields

The parser should read only the minimum bytes needed to verify the signature:

    static void verifyMagic(ByteBuffer header) throws IOException {
        for (byte expected : MAGIC) {
            if (!header.hasRemaining()) {
                throw new EOFException("Header truncated before magic");
            }
            if (header.get() != expected) {
                throw new IOException("Invalid magic/signature");
            }
        }
    }

If the file is shorter than the magic length, the header is truncated. If enough bytes are present but do not match, it is the wrong format or corrupted data. Record these two cases differently for diagnostics.

Do not try multiple parsers arbitrarily until one "succeeds". If multiple formats must be supported, use an explicit registry keyed by signature/version and restrict allowed parsers.

## 6. Format Version: Major and Minor

A common policy:

- Major version changes when the format is no longer backward compatible.
- Minor version increments when compatible features are added per defined rules.

Example:

    major = 2
    minor = 4

A parser can accept major 2 and minor versions 0 through 4. Upon encountering major 3, an older parser should reject with an unsupported-version error instead of attempting to interpret it with the old layout.

A higher minor version can be accepted only if the format clearly defines how to skip optional extensions. If minor 5 adds a flag that changes payload semantics in a way older parsers do not understand, continuing to read is unsafe.

Do not compare versions as strings like `"2.10"` vs `"2.9"`; compare numeric components or a defined version encoding.

## 7. Format Version Differs from Schema Version

Example:

    formatVersion = 2.4
    schemaVersion = 7

Format 2.4 describes how bytes, headers, and records are stored. Schema 7 describes the business fields inside the payload.

When opening a file:

1. Verify format version.
2. Parse payload per format.
3. Verify schema version.
4. Select the appropriate schema reader or migration.
5. Publish data only after migration completes and is validated.

Do not run schema migration before the format parser confirms payload framing and lengths. Migration cannot fix a truncated file or invalid offsets.

## 8. Header Length and Extension Fields

Header length allows extending the header without breaking the payload offset. The parser needs to:

- Reject header lengths smaller than the minimum size.
- Reject header lengths larger than the configured limit.
- Verify the file actually contains enough header bytes.
- Verify the checksum over the exact defined byte range.
- Parse known fields.
- Skip optional extensions per version rules.
- Reject extensions carrying a critical flag that the parser does not understand.

Do not use header length directly as an array allocation size before checking bounds. An unsigned 32-bit value can far exceed the memory allowed for the application.

If the format uses TLV (type-length-value), each TLV entry also needs length, limit, and remaining-header checks before reading its value.

## 9. Flags and Reserved Fields

Flags enable features such as compression, encryption, or checksum modes. The parser must know:

- Which bits are defined.
- Which bits are mandatory to understand.
- Which bits can be ignored.
- Which bit combinations are invalid.

For example, if bit 0 means the payload is compressed and bit 1 means the payload is encrypted, the parser must not decompress before handling the encryption mode, or vice versa. Transformation order must be specified by the format.

Reserved fields should be written as 0 and current parsers should validate them per policy. If a reserved field is non-zero, it may indicate a newer format or a corrupted file. Do not ignore it arbitrarily if ignoring it could misinterpret the payload.

## 10. Declared Length vs. Actual Size

Payload length is self-declared data in the file. It is untrusted until compared against actual size and application limits.

For a format with one header and one payload:

    expectedFileSize = headerLength + payloadLength

Verify:

- `payloadLength` is non-negative.
- `payloadLength` does not exceed `MAX_PAYLOAD_BYTES`.
- `headerLength` is within the valid range.
- Addition does not overflow.
- `expectedFileSize` matches actual size if the format does not allow a trailer.

If the format has a trailer or padding, the specification must state minimum/maximum sizes and how to locate the trailer. Do not accept arbitrary trailing bytes merely because the payload parsed.

## 11. Avoiding Integer Overflow and Wrong Unsigned Conversions

A dangerous bug:

    long expected = headerLength + payloadLength;

If the addition overflows, `expected` can become negative or smaller than the actual value. Use `Math.addExact`:

    long expected;
    try {
        expected = Math.addExact(headerLength, payloadLength);
    } catch (ArithmeticException e) {
        throw new IOException("Declared size overflow", e);
    }

For an unsigned 32-bit value stored in a Java `int`:

    long headerLength = Integer.toUnsignedLong(rawHeaderLength);

Do not cast `rawHeaderLength` directly to `int` and use it as an array size. Java array lengths are signed `int`; configured limits must be below the array limit and fit the heap.

For unsigned 64-bit values, Java `long` cannot represent the full range. If a format uses unsigned 64-bit, special parsing and comparison logic are required; if values beyond `Long.MAX_VALUE` are unnecessary, specify payload length as signed non-negative 64-bit for simplicity and clarity.

## 12. Size Limits Are Part of the Format Contract

Do not rely only on the current file size. A file may declare a payload larger than the physical file, or be legitimately large yet exceed the application's memory budget.

Set explicit limits:

| Component | Example Limit | Reason |
| --- | ---: | --- |
| Header | 4 KiB | Prevents abnormal header bloat |
| Payload | 256 MiB | Limit for an illustrative snapshot format |
| Record | 8 MiB | Prevents one record from consuming excessive memory |
| String | 1 MiB UTF-8 | Limits decoding allocation |
| Record count | 10 million | Limits CPU and structural overhead |
| Collection entries | Per domain | Prevents unbounded element counts |

These numbers are examples only. Choose limits based on workload, heap, storage capacity, and business requirements. Put limits into versioned configuration or clear policy rather than letting each parser pick a different threshold.

## 13. Comparing Against `Files.size` and `FileChannel.size`

`Files.size(path)` retrieves the size from the provider at call time. `FileChannel.size()` retrieves the size through the open channel. If the file can be mutated concurrently, the two values may differ or change after the check.

For an already-published immutable file, you can:

1. Open the channel.
2. Read the size from the channel.
3. Parse the header from the same channel.
4. Check expected size against the read size.
5. Keep the file immutable throughout reading.

For files with active writers, locking or a snapshot/version mechanism is needed so readers do not read a file while it is being truncated or replaced. Checking size once does not eliminate races if the file can still change.

## 14. Detecting Truncated Headers and Payloads

Distinguish these cases:

| Case | Symptom |
| --- | --- |
| Empty file | Zero bytes present |
| Header truncated | Fewer bytes than minimum header size |
| Header extension truncated | Base header present, but fewer bytes than declared `headerLength` |
| Payload truncated | File shorter than `headerLength + payloadLength` |
| Unexpected trailing bytes | File longer than allowed by the format |
| Record truncated | Record length exceeds remaining payload bytes |

The parser should return errors with specific positions and categories. Never return an empty object or default values when a file is truncated, as doing so can cause the application to overwrite valid data with incomplete state.

## 15. Record Framing and Length-Prefixing

If a payload contains multiple records, each record needs framing to establish boundaries:

    recordLength
    recordType
    recordVersion
    recordChecksum
    recordPayload

Before reading the payload:

1. Verify enough bytes remain for the record header.
2. Read `recordLength` and verify it is non-negative.
3. Verify `recordLength` does not exceed `MAX_RECORD_BYTES`.
4. Verify `recordLength` does not exceed remaining payload bytes.
5. Read or stream the exact number of bytes.
6. Verify checksum.
7. Verify type/version.
8. Deserialize record payload.

Do not use the length-prefix directly as a `byte[]` size before validating it. For large records, stream processing keeps memory bounded.

## 16. Header and Payload Checksums

Checksums help detect unintended modifications:

- Header checksum detects modified magic/version/length/flags.
- Payload checksum detects modified or partially written content.
- Record checksum helps pinpoint the corrupted record region.

Checksums need an exact byte scope. For example, the header checksum is computed over the entire header after setting the checksum field to 0. The payload checksum is computed over the exact `payloadLength` bytes starting right after the header.

CRC32C is fast and suitable for detecting random errors. SHA-256 produces a stronger fingerprint at higher CPU cost. No unkeyed checksum authenticates the file creator; if protection against intentional tampering is needed, use MACs or digital signatures with separately managed keys.

## 17. Never Deserialize Before Checksum Passes

Safe order:

    read header
    validate magic/version/length
    validate header checksum
    validate file size
    stream payload and validate payload checksum
    parse record boundaries
    deserialize

If the payload is too large to hold in RAM, you can:

- Stream through checksum verification first, then reopen and deserialize in streaming mode.
- Copy the payload to a dedicated staging file, verify the hash, and parse from staging.
- Use a streaming parser with explicit limits.

Never place half-parsed objects into live application state. Deserialize into temporary objects, verify invariants, and only then publish.

## 18. Java Example: Reading the Full Header with `FileChannel`

`FileChannel.read` may read fewer bytes than requested. Loop until the buffer is full or EOF is reached:

    static void readFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroReads = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("File ended mid-header");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("FileChannel made no read progress");
                }
                Thread.yield();
            } else {
                zeroReads = 0;
            }
        }
    }

On regular file channels, `read` normally makes progress; custom providers may require appropriate timeouts or retry policies. This example uses a limit of 16 consecutive zero-progress reads to prevent infinite loops; adjust according to the provider if its contract allows longer wait states.

## 19. Java Example: Validating Header and Size

The illustrative code below assumes the 32-byte header format from Section 4.1, big-endian byte order, a maximum header extension of 4096 bytes, and signed non-negative 64-bit payload length.

    static Header readAndValidateHeader(
            FileChannel channel) throws IOException {

        final int BASE_HEADER = 32;
        final long MAX_HEADER = 4096;
        final long MAX_PAYLOAD = 256L * 1024 * 1024;

        long actualFileSize = channel.size();
        if (actualFileSize < BASE_HEADER) {
            throw new EOFException("File shorter than minimum header");
        }

        byte[] baseBytes = new byte[BASE_HEADER];
        ByteBuffer base = ByteBuffer.wrap(baseBytes)
            .order(ByteOrder.BIG_ENDIAN);
        channel.position(0);
        readFully(channel, base);

        ByteBuffer fields = ByteBuffer.wrap(baseBytes)
            .order(ByteOrder.BIG_ENDIAN);

        for (byte expected : MAGIC) {
            if (fields.get() != expected) {
                throw new IOException("Invalid magic");
            }
        }

        int major = Short.toUnsignedInt(fields.getShort());
        int minor = Short.toUnsignedInt(fields.getShort());
        long headerLength = Integer.toUnsignedLong(fields.getInt());
        int flags = fields.getInt();
        long payloadLength = fields.getLong();
        long payloadCrc = Integer.toUnsignedLong(fields.getInt());
        long headerCrc = Integer.toUnsignedLong(fields.getInt());

        if (major != SUPPORTED_MAJOR) {
            throw new IOException("Unsupported format major: " + major);
        }
        if (minor > SUPPORTED_MINOR && !supportsUnknownMinorExtensions()) {
            throw new IOException("Unsupported format minor: " + minor);
        }
        if (headerLength < BASE_HEADER || headerLength > MAX_HEADER) {
            throw new IOException("Header length out of bounds");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
            throw new IOException("Payload length out of bounds");
        }
        validateFlags(flags);

        long expectedFileSize;
        try {
            expectedFileSize = Math.addExact(headerLength, payloadLength);
        } catch (ArithmeticException e) {
            throw new IOException("File length overflow", e);
        }

        if (expectedFileSize != actualFileSize) {
            throw new IOException("File size does not match header");
        }

        byte[] fullHeader = new byte[(int) headerLength];
        ByteBuffer all = ByteBuffer.wrap(fullHeader);
        channel.position(0);
        readFully(channel, all);
        ByteBuffer.wrap(fullHeader).order(ByteOrder.BIG_ENDIAN)
            .putInt(28, 0);
        verifyHeaderCrc(fullHeader, headerCrc);

        return new Header(
            major, minor, headerLength, flags,
            payloadLength, payloadCrc
        );
    }

Constants and helpers `SUPPORTED_MAJOR`, `SUPPORTED_MINOR`, `MAGIC`, `validateFlags`, `supportsUnknownMinorExtensions`, `verifyHeaderCrc`, and record `Header` are part of the implementation. The `Header` record declaration uses Java 16+ syntax; for Java 8 or Java 11, use a regular immutable class. The function must run on a channel opened in `READ` mode. In production code, verify the header checksum before trusting extension bytes; this example only uses the bounded base fields to determine the maximum size before reading the full header.

If a writer can modify the file concurrently, hold an immutable generation or appropriate lock throughout the entire read. Do not treat a single `channel.size()` call as a snapshot if a writer can still modify the same file.

## 20. Java Example: Streaming Payload Checksum

After the header is verified and the file size matches, compute CRC32C over the payload:

    static long crc32cPayload(
            FileChannel channel,
            long headerLength,
            long payloadLength) throws IOException {

        CRC32C crc = new CRC32C();
        ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
        channel.position(headerLength);

        long remaining = payloadLength;
        int zeroReads = 0;
        while (remaining > 0) {
            buffer.clear();
            buffer.limit((int) Math.min(buffer.capacity(), remaining));
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("Payload truncated");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("FileChannel made no progress reading payload");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            crc.update(buffer.array(), 0, count);
            remaining -= count;
        }

        return crc.getValue();
    }

    long actualPayloadCrc = crc32cPayload(
        channel, header.headerLength(), header.payloadLength()
    );
    if (actualPayloadCrc != header.payloadCrc()) {
        throw new IOException("Payload checksum mismatch");
    }

`CRC32C` was introduced in Java 9. For Java 8, use `CRC32` or a checksum library matching the defined format. Never change checksum algorithms without incrementing the version or providing an algorithm-identification mechanism.

## 21. Trailing Bytes and Padding

If the format specifies that the file ends immediately after the payload, actual size must equal `headerLength + payloadLength`. If a trailer is permitted, the header must declare it or the format must define the trailer precisely.

Do not ignore extra bytes merely because the parser finished reading the payload. Extra bytes may be:

- Another record not yet understood by the parser.
- An ignored footer or signature.
- Partially written data or two files accidentally concatenated.
- A sign that the file was modified.

If the format supports trailing extensions, the parser must determine the extension's type and length, enforce limits, verify checksums, and follow version policy. Do not let older parsers silently skip data that could affect semantics.

## 22. Forward Compatibility and Unknown Fields

To support extensible formats, TLV or field IDs can be used:

    type
    length
    value

An older parser can skip non-critical fields after verifying that the length stays within the remaining region. For critical fields, the parser must reject if it does not understand them.

One encoding approach is to reserve one bit in `type` as a critical flag:

- `critical = 0`: an unaware parser may skip by length.
- `critical = 1`: an unaware parser must reject.

This rule must be defined from the outset. Never assume an unknown field is non-critical.

## 23. Version Migration and Preserving Original Files

When encountering a supported older version, the migration process should:

1. Open the source file in read mode.
2. Verify magic, format version, length, and checksum.
3. Deserialize using the parser matching the old version.
4. Validate invariants of the old schema.
5. Transform to the new model.
6. Serialize to a temporary file/new generation.
7. Validate the output with the new version's parser.
8. Publish via atomic replace or manifest/pointer.
9. Retain the old version per retention/backup policy.

Do not edit the header version of an old file to pretend it is a new format. Changing the version without converting layout and payload can cause the new parser to misread bytes.

If the version is too new, refuse to overwrite. Preserve the file, report unsupported version, and require compatible software or an appropriate migration tool.

## 24. Path Validation and Resource Limits

If a header or manifest contains file names:

- Accept only relative paths per format.
- Normalize and verify the path stays inside the allowed root.
- Reject path traversal such as `../`.
- Define a symbolic link policy.
- Limit file count and total size.
- Never open a file by an unverified path.

For compressed payloads, verify both compressed length and uncompressed length. A small file can decompress into massive data. Enforce compression ratio limits, total decompressed bytes, record count, and processing time limits.

For strings, verify byte length before UTF-8 decoding and limit character count after decoding. Never assume byte count equals character count.

## 25. Checking Whether a File Changed During Read

If a writer can modify a file in place, a parser might read an old header and a new payload. The best approach is to read immutable generations or use a shared lock protocol.

If immutability cannot be guaranteed:

- Open a single channel.
- Acquire a lock per protocol.
- Read size and header through that channel.
- Verify checksums and record boundaries.
- Re-check version/identity before publishing data into state.
- Release the lock after completion.

Comparing size and timestamp before/after can detect some changes, but it is not a complete synchronization mechanism. Timestamps have varying resolution and semantics across filesystems; a file can change and return to the same size.

## 26. Error Classification So Recovery Does Not Destroy Data

The parser should distinguish these errors:

| Error | Interpretation | Action |
| --- | --- | --- |
| Wrong magic | Wrong file type or corrupted header | Preserve file, check source/format |
| Unsupported major | Parser does not understand layout | Do not overwrite; use compatible reader |
| Unsupported critical flag | Required feature not yet supported | Reject read |
| Header truncated | Partially written file or incomplete copy | Preserve original, check backup/log |
| Length out of bounds | Corrupted file or untrusted data | Refuse allocation/deserialization |
| Size mismatch | Truncated file or unexpected extra bytes | Investigate framing and commit state |
| Header checksum mismatch | Header metadata altered | Do not trust length/version |
| Payload checksum mismatch | Content corrupted | Do not publish payload |
| Record gap/duplicate | Incorrect ordering or completeness | Recover per log protocol |
| Schema unsupported | Format readable but model incompatible | Migration or compatible reader version |

Do not collapse every failure into a generic "file corrupt" error. Error codes, offsets, and affected fields help determine whether the issue stems from format, crash, storage, or incompatibility.

## 27. Testing Malformed Input

Create valid fixtures, then produce mutated copies:

- One byte wrong in magic.
- Unsupported major version.
- Higher minor version with an unknown critical flag.
- Header length equal to 0, smaller than base header, or exceeding limit.
- Negative payload length.
- Payload length greater than `MAX_PAYLOAD`.
- `headerLength + payloadLength` causing overflow.
- File shorter than header.
- Truncated header extension.
- Payload truncated by one byte.
- File with trailing bytes disallowed by the format.
- Invalid header checksum.
- Invalid payload checksum.
- Record length greater than remaining payload.
- Record count exceeding limit.
- Invalid UTF-8 or excessive string length.
- Compression bomb exceeding uncompressed limit.

Each test should verify:

1. The parser returns a specific error.
2. No allocation exceeds limits.
3. Unverified payloads are not deserialized.
4. The source file is neither modified nor truncated.
5. Partial state is not published.
6. Diagnostic logs contain required path/offset/field info without leaking sensitive data.

## 28. Testing Version Compatibility

Maintain fixture suites for each version:

| Fixture | Old Parser | Current Parser | New Parser |
| --- | --- | --- | --- |
| Older supported major format | Per policy | Read/migrate | Read/migrate |
| Current major format | May reject | Read | Read |
| Future major format | Reject | Reject | Read if supported |
| Minor with optional field | Skip per policy | Read | Read |
| Unknown critical field | Reject | Reject | Read if known |
| Old schema | Migrate if supported | Migrate | Migrate |
| Future schema | Reject or explicit read-only | Reject or explicit read-only | Read if supported |

Do not rely on fixtures generated solely by the parser under test as your only proof. Having independent fixtures or golden files helps catch bugs when writer and reader change together under the same flawed assumption.

## 29. Operational Observability

When the parser rejects a file, emit structured logs:

- Store/file identity.
- Format major/minor.
- Header length and payload length if verified.
- Actual file size.
- Error offset.
- Error category.
- Parser version.
- Transaction/generation ID if present.

Do not log the entire payload or secret information. You can log a hash or a sanitized portion of the header to aid investigation.

Useful metrics:

- Files rejected for wrong magic.
- Files with unsupported version.
- Length out-of-bounds count.
- Checksum mismatch count.
- Truncated header/payload count.
- Migration success/failure count.
- Largest file/record size processed.
- Parse and checksum duration.

Tracking error trends helps identify storage devices or deployment pipelines producing incompatible files.

## 30. Checklist Before Accepting a File

- [ ] Correct store/file identity and path stays within allowed root.
- [ ] All magic bytes read and match signature.
- [ ] Format major version is supported.
- [ ] Minor version and unknown extensions obey compatibility policy.
- [ ] Header length is within limits.
- [ ] Flags and reserved fields are valid.
- [ ] Payload length is non-negative and within limits.
- [ ] Size additions use overflow checks.
- [ ] Actual size matches the format.
- [ ] Header checksum is valid.
- [ ] Payload checksum is valid.
- [ ] Record length/count and framing are valid.
- [ ] Strings, collections, compression, and nesting are within limits.
- [ ] Schema version is supported or has a migration path.
- [ ] Deserialize into temporary objects and verify invariants.
- [ ] Publish state only after all validations pass.
- [ ] Original file is preserved if corruption or unsupported version is detected.

Validating signatures, versions, and declared sizes establishes a clean boundary between untrusted bytes and interpretable data. When the parser verifies magic, version, length, limits, checksums, and framing before deserializing, the application reduces the risk of misreading formats, over-allocating memory, or publishing incomplete state—while preserving the original file for recovery and investigation whenever validation fails.
