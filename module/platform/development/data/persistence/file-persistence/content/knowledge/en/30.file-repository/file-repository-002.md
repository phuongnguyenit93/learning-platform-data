# Building Encoders and Decoders with Format Validation

A file-based repository needs an encoder and decoder that clearly define how domain data is converted into bytes and how bytes are restored into records. If the writer and reader disagree on headers, versions, byte order, record lengths, checksums, or size limits, a file may be written successfully yet fail to read back, or a corrupted file may be accepted as valid data.

A codec must do more than call `putInt()` and `getInt()`. It must verify magic bytes and versions, reject unsupported features, validate lengths before allocation, read complete byte counts, detect truncation, verify checksums, validate record types, and protect sequence invariants. The encoder must likewise produce output matching the same contract, enforce size bounds, and publish files only after writing, forcing, and verification complete.

This lesson belongs to the DATA_PERSISTENCE_FILE_PERSISTENCE module: designing durable file-based data persistence in Java via `Path`, `Files`, record formats, and directory organization. The codec is the foundation for atomic writes, integrity checks, versioning, backups, and recovery; therefore, the format must be stable, testable, and independent of in-memory object layouts.

After this lesson, learners can:

- Design a binary format with magic bytes, version, header, and record framing.
- Build encode/decode APIs with explicit contracts.
- Specify byte order, numeric types, flags, and string encoding.
- Validate lengths and limits before allocating memory.
- Read/write full byte counts on channels and detect zero-progress.
- Compute and verify CRC32C over the exact target byte ranges.
- Distinguish structural, integrity, schema, and business-invariant errors.
- Handle unsupported versions and record types.
- Share a common codec across repository, validator, backup, and restore components.
- Write temp files, force, validate, and publish following a commit protocol.
- Build golden vectors, round-trip, mutation, and property tests.

## 1. Roles of the Encoder and Decoder

The encoder converts the storage model into bytes according to a published format. The decoder performs the reverse and must reject bytes that violate the format.

A good codec exhibits these properties:

- Deterministic: identical data and version produce identical byte output if the format requires canonical encoding.
- Bounded: never allocates or processes beyond defined limits.
- Strict: never silently skips unrecognized bytes or required fields.
- Versioned: aware of format versions and compatibility policies.
- Verifiable: capable of validating framing, checksums, and invariants.
- Symmetric: the encoder produces the exact format the decoder understands.

The encoder should not decide transaction commits. It only produces bytes; the repository is responsible for forcing and publishing according to the durability protocol.

## 2. Separating Model, Payload Codec, and File Codec

Divide responsibilities into three layers:

| Component | Responsibility |
| --- | --- |
| Domain/storage model | Represents the record the application needs |
| Payload codec | Encodes fields for each record type |
| File codec | Header, framing, version, length, checksum, and EOF |

For instance, `UserRecord` can be encoded by `UserPayloadCodec`. `FileCodec` adds the record type, sequence, length, and CRC32C. This separation allows controlled payload schema changes without rewriting header and checksum logic.

Do not dump raw Java object memory layouts or arbitrarily serialize domain object graphs. Object layouts can change across JDKs, class versions, and runtimes; file formats must remain independent of such changes.

## 3. Sample Format Definition Used in This Lesson

For concrete examples, this lesson uses a simple binary format:

**File header: 28 bytes**

| Field | Bytes | Meaning |
| --- | ---: | --- |
| Magic | 4 | Identifies the file store |
| Major version | 2 | Unsigned 16-bit |
| Minor version | 2 | Unsigned 16-bit |
| Flags | 4 | Unsigned 32-bit feature flags |
| Payload length | 8 | Non-negative signed 64-bit, total bytes of record region |
| Record count | 4 | Unsigned 32-bit |
| Header CRC32C | 4 | Unsigned 32-bit CRC of the first 24 bytes |

**Record prefix: 16 bytes**

| Field | Bytes | Meaning |
| --- | ---: | --- |
| Type | 1 | Unsigned 8-bit record type |
| Flags | 1 | Unsigned 8-bit flags |
| Reserved | 2 | Unsigned 16-bit, must be 0 in this version |
| Payload length | 4 | Non-negative signed 32-bit, payload byte count |
| Sequence | 8 | Non-negative signed 64-bit, record sequence number |

Following the prefix is the payload of the declared length, followed by a 4-byte CRC32C computed over the entire prefix and payload. All integers use `BIG_ENDIAN`. Payload length excludes the record prefix and CRC.

This is an illustrative format. In production, the specification must fix every offset, signedness, reserved bit, checksum coverage, and EOF policy.

## 4. Magic Bytes and File Identification

Magic bytes distinguish a store file from unrelated files or misread files. The decoder must verify magic bytes before processing lengths or payloads.

If the magic bytes do not match:

- Report error `FORMAT_MAGIC_INVALID`.
- Do not attempt to guess the format from the file extension.
- Do not switch automatically to another parser without an explicitly configured registry.
- Keep the file intact for investigation.

Magic bytes are not an origin authentication mechanism. An attacker can copy magic bytes into a forged file; checksums, signatures, and trust boundaries serve separate roles.

## 5. Versions and Feature Flags

The major version defines structural compatibility. The minor version is used only for compatible changes under a published policy. Feature flags describe payload or record features that the reader must understand.

The decoder must:

1. Read major/minor versions.
2. Reject unsupported major versions.
3. Check minor versions against the compatibility matrix.
4. Reject unknown required flags.
5. Ignore unknown optional flags only when permitted by the format.

Never assume higher versions are always compatible. Validator and restore tools must apply the exact same policy so one tool never reports a file valid while the application rejects it.

## 6. Byte Order and Numeric Representation

Byte order must be specified explicitly. Java's `ByteBuffer` defaults to `BIG_ENDIAN`, yet calling `order()` clarifies the contract:

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

The specification must define:

- Bit width of each integer.
- Signed vs. unsigned.
- Byte order.
- Representation of booleans, enums, and flags.
- Reserved values.
- Overflow and out-of-range rules.

For example, the sample format uses unsigned interpretation for the 32-bit CRC32C, stored in a Java `int`. When comparing, convert to `long` via `Integer.toUnsignedLong()`.

## 7. Record Type Registry

Do not read class names from a file and instantiate objects via reflection. Use an explicit registry:

    enum RecordType {
        USER((byte) 1),
        INDEX_ENTRY((byte) 2),
        TOMBSTONE((byte) 3);

        final byte code;

        RecordType(byte code) {
            this.code = code;
        }
    }

The decoder maps codes to registered payload codecs. Unknown record types must be rejected unless the format explicitly defines an optional record class that can be safely skipped.

## 8. Limits Are Part of the Codec Contract

Required limits include:

- `MAX_FILE_BYTES`.
- `MAX_RECORD_BYTES`.
- `MAX_RECORD_COUNT`.
- `MAX_HEADER_BYTES`.
- `MAX_STRING_BYTES`.
- `MAX_COLLECTION_ITEMS`.
- Maximum total decoded bytes.

Example:

    final class CodecLimits {
        static final long MAX_FILE_BYTES = 512L * 1024 * 1024;
        static final long MAX_PAYLOAD_BYTES = MAX_FILE_BYTES - 28;
        static final int MAX_RECORD_BYTES = 8 * 1024 * 1024;
        static final long MAX_RECORD_COUNT = 5_000_000L;
    }

Numbers are illustrative. Real limits must reflect valid data sizes, memory budgets, latency, and threat models. Validator, reader, and restore tools must share the same policy or versioned documented policies.

## 9. Checking Lengths Before Allocation

Never allocate based on an unvalidated length:

    int length = input.readInt();
    byte[] payload = new byte[length];

A corrupted file can declare a negative length, an enormous length, or trigger overflow when summing header, payload, and checksum sizes.

Safe sequence:

1. Read the fixed header into a fixed-size buffer.
2. Parse the length.
3. Verify length is non-negative.
4. Verify length does not exceed `MAX_RECORD_BYTES`.
5. Use `Math.addExact()` to compute total sizes.
6. Compare against remaining bytes or file size if available.
7. Only then allocate bounded buffers or stream the payload.

For large files, do not load everything into a byte array. Use a streaming channel with bounded buffers.

## 10. Encode/Decode APIs with Explicit Contracts

An API can separate:

    interface FileCodec {
        void encode(
            FileChannel output,
            Iterable<StoredRecord> records
        ) throws IOException;

        DecodedFile decode(
            FileChannel input,
            CodecLimits limits
        ) throws IOException;
    }

Channel ownership must be documented. The example above does not close the channel; the caller manages `try-with-resources`. This lets the repository keep the channel open to force or coordinate with locks.

For large files, replace `Iterable` with an `Iterator` or `Stream` that has a clear lifecycle. Never hold all records in RAM just to encode one file.

## 11. Reading Complete Bytes from a Channel

`ReadableByteChannel.read()` may read fewer bytes than requested. The decoder must loop until the buffer is full or EOF is reached:

    static void readFully(
            ReadableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("File was truncated");
            }
            if (count == 0) {
                if (++zeroProgress > 16) {
                    throw new IOException("Channel made no progress");
                }
                Thread.yield();
            } else {
                zeroProgress = 0;
            }
        }
    }

The zero-progress limit prevents an infinite loop if a provider or test double repeatedly returns 0. For non-blocking channels, design around readiness/selectors rather than this simple blocking loop.

## 12. Writing Complete Bytes

`WritableByteChannel.write()` may also write fewer bytes than remain in the buffer:

    static void writeFully(
            WritableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                if (++zeroProgress > 16) {
                    throw new IOException("Channel made no progress");
                }
                Thread.yield();
            } else {
                zeroProgress = 0;
            }
        }
    }

Do not treat a single `write()` returning without throwing an exception as having written the entire payload. Tests must simulate short writes and zero-progress.

## 13. Computing Header CRC32C

The header CRC covers the first 24 bytes: magic, version, flags, payload length, and record count. The CRC field itself is excluded from the hashed region.

    static int crc32c(byte[] bytes, int offset, int length) {
        CRC32C crc = new CRC32C();
        crc.update(bytes, offset, length);
        return (int) crc.getValue();
    }

`CRC32C` is available in JDK 9 and later. If a module must run on an older runtime, use a verified compatible `CRC32C` implementation or upgrade the runtime; do not substitute `CRC32` while keeping the same format identifier.

When encoding:

1. Write the first 24 bytes into a buffer.
2. Obtain a byte array or duplicate containing those exact 24 bytes.
3. Compute CRC32C.
4. Write the CRC into the last 4 bytes.

When decoding, recompute over the same 24 bytes and compare. If the two sides disagree on coverage despite using the same algorithm, every file will fail validation or corruption will go undetected.

## 14. Record CRC32C

The record CRC covers the 16-byte prefix plus the payload. The 4-byte CRC field is excluded from the hashed region.

    static int recordCrc(byte[] prefix, byte[] payload) {
        CRC32C crc = new CRC32C();
        crc.update(prefix, 0, prefix.length);
        crc.update(payload, 0, payload.length);
        return (int) crc.getValue();
    }

For very large payloads, update the CRC in chunks rather than assembling one huge array. CRC32C detects accidental errors; it does not defend against an attacker who can alter the payload and recompute the CRC.

## 15. When Is a Digest or MAC Needed?

Choose integrity primitives based on the threat model:

| Mechanism | Purpose |
| --- | --- |
| CRC32C | Low-cost detection of accidental byte errors |
| SHA-256 | Content digest for comparison or artifact identification |
| HMAC | Integrity authentication using a secret key |
| Digital signature | Origin verification using a public key |

Do not call a CRC a signature. If both the manifest and file lie within an attacker's write boundary, a checksum stored beside the file does not prove origin.

## 16. Decoding Headers in Order

The decoder reads the exact 28-byte header, checking CRC and versions before processing the payload:

    static FileHeader decodeHeader(
            ReadableByteChannel channel,
            CodecLimits limits) throws IOException {

        ByteBuffer raw = ByteBuffer.allocate(28)
            .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, raw);
        raw.flip();

        byte[] bytes = new byte[28];
        raw.get(bytes);

        ByteBuffer fields = ByteBuffer.wrap(bytes)
            .order(ByteOrder.BIG_ENDIAN);

        byte[] magic = new byte[4];
        fields.get(magic);
        if (!Arrays.equals(magic, MAGIC)) {
            throw new FormatException("FORMAT_MAGIC_INVALID");
        }

        int major = Short.toUnsignedInt(fields.getShort());
        int minor = Short.toUnsignedInt(fields.getShort());
        long flags = Integer.toUnsignedLong(fields.getInt());
        long payloadLength = fields.getLong();
        long recordCount = Integer.toUnsignedLong(fields.getInt());
        long expectedCrc = Integer.toUnsignedLong(fields.getInt());

        long actualCrc = Integer.toUnsignedLong(
            crc32c(bytes, 0, 24)
        );
        if (actualCrc != expectedCrc) {
            throw new FormatException("HEADER_CHECKSUM_MISMATCH");
        }

        validateVersionAndFlags(major, minor, flags);
        if (payloadLength < 0
                || payloadLength > limits.maxPayloadBytes
                || recordCount > limits.maxRecordCount) {
            throw new FormatException("HEADER_LIMIT_EXCEEDED");
        }

        return new FileHeader(
            major, minor, flags, payloadLength, recordCount
        );
    }

This is a condensed example; `MAGIC`, `FormatException`, `FileHeader`, and `CodecLimits` are application types. When using `FileChannel`, compare the file size against `HEADER_BYTES + payloadLength` via `Math.addExact()` before deeper parsing.

## 17. Decoding Records

For each record:

1. Read the complete 16-byte prefix.
2. Parse type, flags, reserved, payload length, and sequence.
3. Reject unsupported reserved bits.
4. Validate record length.
5. Read payload and CRC.
6. Compute CRC over raw prefix and payload.
7. Compare CRC.
8. Dispatch via the record type registry.
9. Validate payload schema and logical rules.

Do not dispatch before the checksum passes. If a payload codec constructs objects prior to checksum verification, those objects must never enter application state or trigger side effects.

## 18. Validating Sequence and Record Count

The header declares a record count. The decoder must count the actual records and verify they match. Sequences must obey defined rules, such as monotonic growth or valid record-type-specific gaps.

Do not assume sequences start at 1 unless the format says so. Do not substitute timestamps for sequences when transaction ordering is required.

After the last record:

- Actual record count must equal header count.
- Consumed bytes must equal payload length.
- EOF must match the policy.
- No trailing bytes may exist outside the format.

This detects misreported header counts, missing records, and extra bytes.

## 19. Unknown Record Types and Reserved Flags

If a type is missing from the registry:

- Reject by default.
- Skip only when the format version defines that record as optional and framing allows skipping.
- Never skip transaction records, tombstones, or metadata affecting recovery.

Reserved bits must equal 0 in the current version. When adding features, increment the version or define compatible bits. Never let individual tools interpret reserved bits arbitrarily.

## 20. UTF-8 String Encoding

The format must mandate UTF-8 and specify invalid-byte handling. Java's `String.getBytes(UTF_8)` may silently replace malformed surrogate sequences depending on the API path; if strict validation is required, use `CharsetEncoder` with `CodingErrorAction.REPORT`.

When decoding, use `CharsetDecoder` with `REPORT` to reject malformed or unmappable input:

    CharsetDecoder decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

Limit byte length before decoding. Limiting character count after decoding may also be necessary since byte counts and UTF-16 code units differ.

## 21. Null, Empty, and Default Must Be Distinct

The format must distinguish:

- Field absent.
- Field present with length 0.
- Field with value `null`.
- Field with default value.

Do not use length 0 to represent `null` unless the format explicitly specifies it. For optional fields, use a presence flag or field tag. As schemas evolve, default rules must remain stable so old and new readers interpret the same data identically.

## 22. Payload Codecs by Record Type

Example registry:

    interface PayloadCodec<T> {
        byte[] encode(T value) throws IOException;
        T decode(ByteBuffer payload) throws IOException;
    }

The registry maps codes to known codecs:

    Map<Byte, PayloadCodec<?>> codecs = new HashMap<>();
    codecs.put(USER_CODE, userCodec);
    codecs.put(INDEX_CODE, indexCodec);

Never load classes by name from a file. Each codec must validate its own field lengths, enum ranges, nullability, and trailing bytes within the payload.

## 23. Never Accept Payload Trailing Bytes Accidentally

After decoding a payload, verify the buffer was consumed exactly as specified by the schema:

    if (payloadBuffer.hasRemaining()) {
        throw new FormatException("PAYLOAD_TRAILING_BYTES");
    }

If the schema supports extension fields, the parser must read tag/length pairs and enforce the unknown-field policy. Never ignore leftover bytes just to make a test pass.

## 24. Bounded Record Encoding

The encoder must validate payloads before writing:

- Payload is non-null if required by the schema.
- Payload length does not exceed `MAX_RECORD_BYTES`.
- Record type has a registered codec.
- Flags contain only supported bits.
- Sequence is valid.
- Total payload does not exceed `MAX_FILE_BYTES`.

A record payload can be encoded into a byte array when limits are small and bounded. For large payloads, use a streaming encoder and update checksums in chunks.

## 25. Writing the Header When Payload Length Is Unknown Ahead of Time

If the file header contains total payload length and record count, the encoder can:

1. Create a new temp file.
2. Write a 28-byte placeholder header.
3. Encode each record sequentially while counting bytes and records.
4. Check total limits.
5. Build the final header and CRC.
6. Overwrite the header at offset 0.
7. Force the temp file.
8. Validate the temp file using the decoder.
9. Publish via atomic replace according to the repository protocol.

The placeholder exists only in the staging file. If the process crashes before writing the final header, the file is unreferenced by the manifest and not considered committed.

## 26. Streaming Encoder on FileChannel

Pseudocode:

    channel.position(HEADER_BYTES);
    long payloadBytes = 0;
    long recordCount = 0;

    for (StoredRecord record : records) {
        ByteBuffer encoded = encodeRecord(record, limits);
        int size = encoded.remaining();
        payloadBytes = Math.addExact(payloadBytes, size);

        if (payloadBytes > limits.maxPayloadBytes) {
            throw new FormatException("FILE_LIMIT_EXCEEDED");
        }

        writeFully(channel, encoded);
        recordCount++;
    }

    ByteBuffer header = encodeHeader(payloadBytes, recordCount);
    channel.position(0);
    writeFully(channel, header);
    channel.force(true);

This is a skeleton; production code must verify `recordCount` stays within limits, handle exceptions/closing, validate the output via the decoder, and publish temp files only after validation. Never write directly to active files.

## 27. Decoders Should Have No Side Effects

A decoder should be a pure transformation from bytes to records or validation events. It should never:

- Write other files.
- Update active indexes.
- Call external services.
- Send messages.
- Publish records to the repository before checksum/schema validation succeeds.

Restore flows may pass a `RecordConsumer` that writes to staging, but the consumer should only be invoked after the current record passes framing and checksum checks. Publishing the entire store happens only after all validations and transaction checks succeed.

## 28. Classifying Codec Errors

Use stable error codes:

| Code | Meaning |
| --- | --- |
| `FORMAT_MAGIC_INVALID` | Magic bytes mismatch |
| `FORMAT_VERSION_UNSUPPORTED` | Unsupported major/minor version |
| `FORMAT_FLAGS_UNSUPPORTED` | Unknown required feature flag present |
| `FORMAT_LENGTH_INVALID` | Negative, overflowing, or limit-exceeding length |
| `FORMAT_TRUNCATED` | EOF before boundary |
| `HEADER_CHECKSUM_MISMATCH` | Header CRC mismatch |
| `RECORD_CHECKSUM_MISMATCH` | Record CRC mismatch |
| `RECORD_TYPE_UNKNOWN` | Type missing from registry |
| `RECORD_SEQUENCE_INVALID` | Sequence violates rules |
| `PAYLOAD_SCHEMA_INVALID` | Payload violates schema |
| `PAYLOAD_TRAILING_BYTES` | Unexplained leftover bytes |
| `FILE_TRAILING_BYTES` | Extra bytes outside file framing |

Do not use exception messages as API contracts. Exceptions should carry the error code, file ID, record index, and byte offset; avoid logging sensitive payloads.

## 29. Integrating the Codec with the Repository

The repository is responsible for:

- Resolving `Path` inside the storage root according to policy.
- Opening files with `FileChannel`.
- Holding appropriate locks or generation pins.
- Calling the codec.
- Verifying file identity and metadata where needed.
- Forcing and publishing per the commit protocol.
- Recording audits/metrics.

The codec is responsible for:

- Interpreting bytes.
- Validating format/version/length/checksum.
- Encoding/decoding payloads.
- Reporting structured errors.

Separating these responsibilities allows testing the codec without a real filesystem and testing the repository by injecting I/O failures.

## 30. Safely Reading Files from a Path

Open a `FileChannel` for `READ` and use the same handle to inspect size and decode:

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {

        long size = channel.size();
        if (size < HEADER_BYTES || size > limits.maxFileBytes) {
            throw new FormatException("FILE_SIZE_INVALID");
        }

        DecodedFile decoded = codec.decode(channel, limits);
    }

This avoids some races between `Files.size(path)` and reopening the path. If writers can mutate the same file, an immutable generation or lock/pin protocol is still required. Checking file size does not replace payload length validation.

## 31. Safe Writing via Temp File and Atomic Publish

A repository flow:

1. Create a unique temp file in the same directory as the target.
2. Encode using the codec.
3. Force the temp file.
4. Read back the temp file using a decoder enforcing the same format contract.
5. Verify record count, sequence, and digest.
6. Atomically move the temp file to a generation name or update the manifest/pointer.
7. Sync directory metadata if the durability contract and platform allow.
8. Return success only after the commit point.

If `ATOMIC_MOVE` is unsupported, do not silently copy and delete while claiming atomicity. Use a designed generation/manifest protocol or reject the operation.

## 32. Golden Byte Vectors

Golden vectors are fixed byte files paired with expected decoded results. They detect unintended encoder changes.

At minimum, include:

- Minimal valid header.
- One record per type.
- Multiple records and sequences.
- Integer boundary values.
- Valid UTF-8 strings.
- Optional and empty fields.
- Supported legacy versions.
- Valid file checksums.

Encoder tests must compare byte output against golden vectors. Decoder tests must read independent golden vectors rather than only decoding output produced by the current encoder.

## 33. Round-Trip Tests and Independent Oracles

Round-trip:

    model -> encode -> bytes -> decode -> model

Round-trip tests only prove the encoder and decoder agree with each other. If both use the wrong offset or checksum coverage, tests still pass.

Therefore, independent oracles are required:

- Golden bytes constructed directly from the specification.
- Explicitly written expected field values.
- Test vectors from another reference implementation if available.
- Independent assertions verifying offsets and lengths.

Compare logical models and byte representations strictly against the contract.

## 34. Mutation and Corruption Tests

Construct corrupted fixtures by mutating:

- Magic bytes.
- Major/minor version.
- Flags/reserved bits.
- Header length/payload length.
- Record type.
- Record sequence.
- Payload bytes.
- Header/record CRC.
- EOF mid-header/prefix/payload/CRC.
- Trailing bytes.

Each mutation needs an expected error code and byte offset. Never assert only a generic `IOException`.

## 35. Property-Based and Fuzz Testing

Property tests can generate valid records within bounds and verify:

- `Decode(Encode(model))` equals `model`.
- Encoding the same model produces identical bytes when canonical.
- Decoding never exceeds limits.
- Arbitrary or malformed input never crashes or OOMs the process.
- The parser always makes progress or returns a bounded error.

Fuzz tests should run inside a process with memory/time budgets. Record seeds and failing inputs for reproduction. Never fuzz directly against production data files.

## 36. Testing Limits and Integer Overflow

Cases to test:

- Length equals 0.
- Length equals `MAX_RECORD_BYTES`.
- Length exceeds limit by one byte.
- Negative length.
- `headerLength + payloadLength` overflow.
- Record count exceeding limits.
- Total payload exceeding `MAX_FILE_BYTES`.
- File smaller than header.
- File size larger than declared total.

Use `Math.addExact()` and check signed/unsigned conversions. Never cast a `long` to `int` before verifying it lies within the `int` range.

## 37. Version Compatibility Tests

Build a matrix:

| Reader | File | Outcome |
| --- | --- | --- |
| v1 | v1 | Read |
| v1 | v2 major | Reject |
| v2 | v1 | Read via adapter if supported |
| v2 | v2 minor optional feature | Read according to policy |
| v2 | Unknown required flag | Reject |

Validator, backup, and restore tools must share the compatibility policy. An opaque backup may copy unrecognized artifacts, but must record status `COPIED_UNVERIFIED`, never `VALID`.

## 38. Streaming Tests for Large Files

Verify:

- Memory usage does not grow with total file size.
- Buffers are bounded.
- Largest valid record is read and written.
- Oversized records are rejected before allocation.
- Short reads/writes are handled.
- Channel errors mid-payload are reported accurately.
- Checksums are updated in chunks.

Use bounded-volume large test data and monitor duration. Never fill up disks or create unbounded files on shared runners.

## 39. Crash Tests at Commit Boundaries

Inject crashes:

- While writing payload.
- After writing records but before writing final header.
- After writing header but before force.
- After force but before validation.
- After validation but before publish.
- After move/pointer commit but before response.

After restart:

- Uncommitted temp files are never read as active.
- Old target remains valid if commit has not occurred.
- New generation is adopted if the commit point occurred and metadata is valid.
- Retries do not produce duplicate generations.
- Recovery identifies state via manifest/journal.

## 40. Codec Construction Checklist

- [ ] Byte format specification and versions are documented.
- [ ] Magic, header size, byte order, and field widths are fixed.
- [ ] Record framing specifies explicit length and sequence.
- [ ] Checksum coverage is precisely defined.
- [ ] Limits are validated before allocation.
- [ ] `readFully`/`writeFully` handle short I/O and zero-progress.
- [ ] Policies exist for unknown versions, types, and flags.
- [ ] Rules exist for UTF-8 and null/empty/default values.
- [ ] Payload codecs do not load classes by name from files.
- [ ] Decoders produce no side effects prior to validation.
- [ ] Error codes and byte offsets are clearly reported.
- [ ] Repository manages locks, force, and commit points.
- [ ] Temp files are validated before publication.
- [ ] Golden vectors and independent oracles exist.
- [ ] Mutation, fuzz, limit, and crash tests are executed.

A reliable encoder and decoder require an explicit format contract, ordered byte validation, and bounds on all input resources. The encoder must produce bytes matching the published version and framing; the decoder must verify header, length, checksum, record type, sequence, and schema before admitting data into the repository. Once verified with golden vectors, mutation, fuzz, and crash tests, the repository can rely on the codec for atomic writes, backups, and recovery without divergent interpretations of the data.
