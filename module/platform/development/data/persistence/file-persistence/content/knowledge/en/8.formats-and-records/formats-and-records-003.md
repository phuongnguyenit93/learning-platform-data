# Designing File Headers with Magic Signatures and Versioning

A durable data file needs to be sufficiently self-describing so that an application knows what kind of data it is reading, which format version produced it, and where the content starts. If an application stores only raw payloads without a header, the program must rely on filenames or external configuration to guess the format. When a file is renamed, copied mistakenly, or opened by another application version, guessing easily leads to misreading bytes and corrupting data.

A **file header** is a byte region at the beginning of a file containing the metadata needed to identify and interpret the data that follows. A well-designed header typically includes a *magic signature*, version numbers, header length, feature flags, payload length, and integrity check fields. The header must have a clear byte layout, sensible size limits, and predefined compatibility rules.

In Java, `ByteBuffer`, `FileChannel`, `RandomAccessFile`, or `DataInputStream`/`DataOutputStream` can read and write headers. The APIs provide byte operations only; the application is responsible for defining byte order, numeric types, value ranges, checksums, and how unsupported versions are handled.

## Why Do Files Need Headers?

Filenames and extensions are merely hints for users or tools. A file named `orders.dat` could hold JSON, binary records, compressed data, or partially written content. An extension does not prove internal structure.

A header helps an application answer these questions before parsing the payload:

- Was this file produced by the application's system?
- Which of the supported formats does this file belong to?
- Which version specifies the header and payload layout?
- How many bytes long is the payload, and is it within allowed limits?
- Was the file truncated or corrupted during storage?
- Are there flags indicating compression, encryption, or optional features?

Without a header, the application often has to try multiple parsers or depend on external metadata. That increases the risk of misinterpreting the format and makes schema upgrades difficult to control.

## Common Fields in a Header

A header does not need to store every conceivable piece of metadata. Every field should serve a concrete read, write, validation, or migration decision.

| Field | Purpose | Design Notes |
|---|---|---|
| Magic signature | Identify file type | Fixed byte sequence distinct from other formats |
| Major version | Indicate incompatible changes | Readers that do not understand the major version must reject or delegate to a matching reader |
| Minor version | Indicate compatible extensions | Skip extensions only if format rules allow |
| Header length | Locate start of payload | Validate bounds before allocating or seeking |
| Flags | Toggle features like compression or encryption | Clearly define mandatory bits and handling of unknown bits |
| Payload length | Determine content size | Use an adequately wide type and enforce maximum bounds |
| Checksum | Detect accidental corruption | Specify whether checksum covers header, payload, or both |
| Creation time / generation | Aid diagnostics or version management | Do not use machine clock time as a unique identifier |

Fields must have fixed widths and byte order. Never write `int` or `long` in a representation tied to another language's implementation details. With Java `ByteBuffer`, set `ByteOrder.BIG_ENDIAN` or `ByteOrder.LITTLE_ENDIAN` explicitly; with `DataOutput` and `RandomAccessFile`, integer methods like `writeInt()` write big-endian.

## Magic Signatures

A magic signature is a fixed sequence of bytes at the start of a file. When opening the file, the reader reads the exact signature byte count and compares it against the value defined by the format.

For example, an internal format might use 8 ASCII bytes:

```text
46 50 44 41 54 41 30 31
 F  P  D  A  T  A  0  1
```

In Java:

```java
private static final byte[] MAGIC = {
    0x46, 0x50, 0x44, 0x41, 0x54, 0x41, 0x30, 0x31
};
```

A magic signature should:

- Have a fixed length documented in the format specification.
- Use values specific to the format to avoid colliding with common file types.
- Be checked before interpreting remaining fields.
- Not depend on locale, default charset, or system case sensitivity.

Magic bytes only identify the format and detect opening the wrong file. They do not prove the file comes from a trusted source, prevent intentional tampering, or replace checksums or cryptographic signatures.

## Designing Format Versioning

A file's schema can outlive the application release that created it. Users might upgrade months later, restore old backups, or move files to a machine running a different software version. Therefore, the version in the header must describe the **on-disk data format**, not merely the application's release version.

A common convention uses two components:

- **Major version:** structural or semantic changes where older readers cannot interpret the data correctly.
- **Minor version:** compatible extensions under published rules, such as adding optional fields that older readers can safely skip.

This is a convention defined by the format system itself, not an automatic Java behavior. If a minor version introduces a flag that changes how the payload is decoded, older readers cannot arbitrarily ignore that flag. The format specification must distinguish required fields, optional fields, and disallowed bits.

Example read strategy:

| Version in File | Current Reader | Behavior |
|---|---|---|
| Supported older major | Has corresponding reader | Read or convert using older version rules |
| Current major, known minor | Directly supported | Read according to matching schema |
| Current major, newer minor | Unknown extensions | Continue only if format guarantees unknown parts are safely skippable; otherwise reject |
| Newer major | Unsupported | Reject explicitly; do not guess structure |
| Missing or invalid version | Schema unidentifiable | Report format error |

Never handle an unsupported version by reading the payload under the closest matching structure. Reading at wrong offsets can turn metadata bytes into content, corrupt data on re-write, or cause unexpected memory allocations.

## Example of a Concrete Header Layout

Suppose we build format `FPDATA01` for a binary payload. The version 1.0 header has a fixed 44-byte size:

| Offset | Size | Field | Type / Rule |
|---:|---:|---|---|
| 0 | 8 bytes | Magic | ASCII `FPDATA01` |
| 8 | 2 bytes | Major version | Unsigned, big-endian; value 1 |
| 10 | 2 bytes | Minor version | Unsigned, big-endian; value 0 |
| 12 | 4 bytes | Header length | Byte count; version 1.0 must equal 44 |
| 16 | 4 bytes | Flags | Undefined bits must be 0 |
| 20 | 8 bytes | Created at | Milliseconds since Unix epoch, big-endian |
| 28 | 8 bytes | Payload length | Payload byte count, big-endian |
| 36 | 4 bytes | Payload CRC32 | CRC32 of entire payload |
| 40 | 4 bytes | Header CRC32 | CRC32 of preceding 40 bytes |
| **Total** | **44 bytes** | | Payload begins at offset 44 |

```text
0                                                               43
+----------+-------+-------+--------------+-------+-------------+
| MAGIC(8) | MAJOR | MINOR | HEADER_LEN   | FLAGS | CREATED_AT |
+----------+-------+-------+--------------+-------+-------------+
| PAYLOAD_LENGTH (8) | PAYLOAD_CRC32 (4) | HEADER_CRC32 (4)      |
+--------------------+-------------------+-----------------------+
| PAYLOAD ...                                                   |
+---------------------------------------------------------------+
```

In this layout, the header CRC32 excludes the final CRC32 field itself. The payload CRC32 covers only the payload. On read, the application checks both checksums and confirms the file size matches the header.

### Why Keep Both Header Length and Payload Length?

`headerLength` indicates where the payload starts. If future versions add metadata fields, the header can grow without changing how the payload offset is located. `payloadLength` tells the reader where content ends, detects truncated files, and avoids reading unexpected trailing bytes.

Version 1.0 in this example requires `headerLength == 44`. A future version may permit a longer header, but must define extension layout, checksum coverage, and rules for skipping unknown fields. Do not increase `headerLength` without defining the meaning of the new bytes.

## Writing Headers in Java

The following snippet builds the 1.0 header with `ByteBuffer`. `CRC32` is built into `java.util.zip`; byte order is set explicitly so the format is platform-independent.

```java
private static final int HEADER_SIZE = 44;
private static final int HEADER_PREFIX_SIZE = 40;
private static final int MAJOR_VERSION = 1;
private static final int MINOR_VERSION = 0;

static long crc32(byte[] bytes, int offset, int length) {
    CRC32 crc = new CRC32();
    crc.update(bytes, offset, length);
    return crc.getValue();
}

static byte[] createHeader(byte[] payload, long createdAtMillis) {
    byte[] header = new byte[HEADER_SIZE];
    ByteBuffer buffer = ByteBuffer.wrap(header)
        .order(ByteOrder.BIG_ENDIAN);

    buffer.put(MAGIC);
    buffer.putShort((short) MAJOR_VERSION);
    buffer.putShort((short) MINOR_VERSION);
    buffer.putInt(HEADER_SIZE);
    buffer.putInt(0); // No flags defined in version 1.0.
    buffer.putLong(createdAtMillis);
    buffer.putLong(payload.length);
    buffer.putInt((int) crc32(payload, 0, payload.length));

    long headerCrc = crc32(header, 0, HEADER_PREFIX_SIZE);
    buffer.putInt((int) headerCrc);
    return header;
}
```

Version fields are written with `putShort`; values are bounded to the 16-bit range per the format's unsigned convention. Because Java `ByteBuffer` lacks a distinct `unsigned short` type, readers use `Short.toUnsignedInt()` to interpret them accurately.

`CRC32` detects many accidental errors such as bit flips or payload corruption. It does not prevent someone from deliberately modifying the payload and recomputing the CRC. If source authentication or tamper resistance is needed, use a MAC such as HMAC with a secret key or digital signatures; if confidentiality is required, use authenticated encryption such as AEAD with proper nonce and key management.

## Reading and Validating the Header Before the Payload

Readers must treat every byte in a file as untrusted data, even for files in internal directories. A file can be truncated, corrupted, produced by another version, or unexpectedly modified.

The validation order should be:

1. Ensure the file has at least the minimum header size.
2. Read the entire fixed header.
3. Verify the magic signature.
4. Read version, header length, flags, and payload length.
5. Reject unsupported versions or flags.
6. Verify header length and payload length are within bounds before allocating memory or seeking.
7. Verify the header CRC.
8. Verify the file size matches header and payload length.
9. Read the payload in chunks and verify the payload CRC.

Example verification reader for format 1.0:

```java
record FileHeader(
    int major,
    int minor,
    int flags,
    long createdAtMillis,
    long payloadLength,
    long payloadCrc32
) {}

static final long MAX_PAYLOAD_SIZE = 1L << 30; // 1 GiB
static final int KNOWN_FLAGS = 0;

static FileHeader readAndVerify(Path path) throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "r")) {
        long fileSize = file.length();
        if (fileSize < HEADER_SIZE) {
            throw new EOFException("File is shorter than minimum header");
        }

        byte[] header = new byte[HEADER_SIZE];
        file.readFully(header);
        ByteBuffer buffer = ByteBuffer.wrap(header)
            .order(ByteOrder.BIG_ENDIAN);

        byte[] magic = new byte[MAGIC.length];
        buffer.get(magic);
        if (!Arrays.equals(magic, MAGIC)) {
            throw new IOException("Invalid magic signature");
        }

        int major = Short.toUnsignedInt(buffer.getShort());
        int minor = Short.toUnsignedInt(buffer.getShort());
        int headerLength = buffer.getInt();
        int flags = buffer.getInt();
        long createdAtMillis = buffer.getLong();
        long payloadLength = buffer.getLong();
        long payloadCrc32 = Integer.toUnsignedLong(buffer.getInt());
        int storedHeaderCrc = buffer.getInt();

        if (major != MAJOR_VERSION || minor != MINOR_VERSION) {
            throw new IOException("Unsupported format version");
        }
        if (headerLength != HEADER_SIZE) {
            throw new IOException("Invalid header length for version 1.0");
        }
        if ((flags & ~KNOWN_FLAGS) != 0) {
            throw new IOException("File contains unsupported flags");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_SIZE) {
            throw new IOException("Payload length exceeds bounds");
        }

        long calculatedHeaderCrc = crc32(
            header, 0, HEADER_PREFIX_SIZE
        );
        if ((int) calculatedHeaderCrc != storedHeaderCrc) {
            throw new IOException("Header checksum mismatch");
        }

        if (payloadLength != fileSize - headerLength) {
            throw new IOException("File size does not match payload length");
        }

        CRC32 payloadCrc = new CRC32();
        byte[] chunk = new byte[8192];
        long remaining = payloadLength;
        while (remaining > 0) {
            int requested = (int) Math.min(chunk.length, remaining);
            int count = file.read(chunk, 0, requested);
            if (count < 0) {
                throw new EOFException("Truncated payload");
            }
            if (count == 0) {
                continue;
            }
            payloadCrc.update(chunk, 0, count);
            remaining -= count;
        }

        if (payloadCrc.getValue() != payloadCrc32) {
            throw new IOException("Payload checksum mismatch");
        }

        return new FileHeader(
            major, minor, flags, createdAtMillis,
            payloadLength, payloadCrc32
        );
    }
}
```

The example requires Java 16+ for `record`; `Short.toUnsignedInt()` and `Integer.toUnsignedLong()` date back to Java 8. `RandomAccessFile.readFully()` ensures the complete header is read or throws `EOFException`. The payload is verified in 8 KiB chunks so the entire payload does not need to fit in RAM. Because `RandomAccessFile` takes a `File`, `path.toFile()` only works with providers supporting conversion to `File`, typically the default filesystem; for custom providers, use `FileChannel` or provider-specific APIs.

In real applications, you may also need to handle `SecurityException`, file permissions, symbolic links, and concurrent file modifications. This function assumes no other writer modifies the file during verification. For consistent reads, use locks or appropriate snapshot/handle mechanisms; checksum checks do not produce an atomic snapshot.

## Safely Publishing New Files

Never write directly to the main filename when readers may open it concurrently. If the application stops between writing the header and payload, the main file might hold a new header with missing payload or vice versa.

A common workflow is:

1. Create a temporary file in the same directory as the destination.
2. Write the complete header and payload.
3. Call `FileChannel.force(true)` to request syncing file content and metadata.
4. Close the channel.
5. Move the temporary file to the published name using `ATOMIC_MOVE` if supported by the filesystem.
6. On failure, leave the old file intact and clean up the temporary file per policy.

```java
static void writeNewFile(Path target, byte[] payload) throws IOException {
    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, ".fpdata-", ".tmp");
    boolean published = false;
    try {
        byte[] header = createHeader(payload, System.currentTimeMillis());
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(header));
            writeFully(channel, ByteBuffer.wrap(payload));
            channel.force(true);
        }

        // Use a unique target name in an application-controlled directory.
        Files.move(temp, absoluteTarget, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

This example targets new files with unique destination names. `ATOMIC_MOVE` may not be supported; in that case `AtomicMoveNotSupportedException` is thrown, and the application must stop or follow an explicitly designed fallback. When the destination already exists, `ATOMIC_MOVE` behavior depends on the provider; do not assume `REPLACE_EXISTING` works identically across all filesystems. To replace an active version, you can write immutable generation-named data files and publish a small manifest via a separate atomic process.

Placing the temporary file in the same directory increases the likelihood of an atomic move because both paths usually reside on the same filesystem. `force(true)` requests syncing file content and metadata, but ensuring the renamed filename survives power loss may still depend on directory metadata syncing and platform capabilities. Java NIO does not provide a portable guarantee across every filesystem for those semantics.

## Designing Compatibility and Schema Upgrades

A versioned header is only useful if the application plans how to support older versions. Before releasing a format change, decide whether new readers read old files, whether new writers produce files older readers understand, and whether data needs migration.

### Compatibility Rules to Publish

- **Backward compatibility:** newer readers can read data created by older writers.
- **Forward compatibility:** older readers can read data created by newer writers, usually only when new extensions can be safely ignored.
- **Migration:** converting content from an old schema to a new schema with verification and recoverability.
- **Unknown fields:** specify whether unknown fields are ignored, preserved on rewrite, or rejected.
- **Reserved flags:** unused bits must hold a specified value, usually 0; readers must reject mandatory bits they do not understand.

Do not increment the minor version for a change that alters how the payload is decoded without older readers being able to detect it. If semantics are incompatible, increment the major version or assign a distinct schema identifier.

### Migration Is Not Just Changing the Version Number

Suppose version 1 stored timestamps in milliseconds, while version 2 stores epoch nanoseconds. Simply changing the major version field from 1 to 2 does not convert the data. A version 2 reader will misinterpret the old values.

A typical safe migration workflow is:

1. Read the old header and verify checksum, size, and schema.
2. Decode the payload using the old version's exact reader.
3. Transform to the new data model in memory or via streaming.
4. Write the new file to a temporary path with the new version header.
5. Read back and verify the new file.
6. Publish the new file atomically or update the generation manifest.
7. Delete the old version only after clear backup and recovery policies are met.

Retaining the old file until the new version is verified allows recovery if the application stops mid-migration. For large datasets, a journal or chunked migration may be needed, with well-defined commit points and crash resumption.

## Validating Header Data as Untrusted Input

Files can be corrupted by power loss, hardware faults, old software, user edits, or external sources. Readers must validate every field before using it to allocate memory, compute offsets, or select algorithms.

Key checks include:

- Magic must match exactly.
- Version must belong to the set supported by the reader.
- Header length must be greater than or equal to the minimum size and within configured limits.
- Payload length must be non-negative, within application bounds, and must not overflow when added to header length.
- Flags must not contain mandatory bits unknown to the reader.
- Reserved fields must match specification values.
- Checksums must match before data is used.
- Actual file size must match the declared layout; explicitly define whether trailing bytes are permitted.
- When payloads have internal structure, validate internal payload fields as well.

Never allocate `new byte[(int) payloadLength]` before checking payload length. A corrupted header can declare an enormous size, triggering `OutOfMemoryError` or resource exhaustion. For large payloads, read in chunks and enforce total data limits.

## Checksums, CRCs, and Cryptographic Authentication

Header checksums detect certain accidental corruptions. CRC32 is fast and widespread, fitting detection of unintentional transmission or storage faults. However, CRC is not a cryptographic hash; someone editing a file can recompute its CRC after modifying data.

| Mechanism | Detects Random Errors | Resists Intentional Tampering | When to Use |
|---|---:|---:|---|
| CRC32 | Good for many common byte errors | No | Detecting ordinary data corruption |
| SHA-256 | Very good | No if hash is stored alongside file without protection | Content identification or verifying hash from a trusted channel |
| HMAC | Yes | Yes, if secret key is protected | Authenticating data among components sharing a key |
| Digital signature | Yes | Yes, with private signing key and trusted public key check | Verifying publisher origin or file authenticity |
| AEAD | Yes | Yes | Encrypting and authenticating payload in a single operation |

If using HMAC or AEAD, the header must specify which fields are authenticated, key management, nonce, tag, and algorithm version. Never invent custom cryptographic primitives or reuse nonces improperly.

## Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Relying solely on `.dat` extension | Opening wrong file or misreading format | Check magic signature and version |
| Failing to specify byte order | Readers across languages/platforms disagree | Fix big-endian or little-endian in spec |
| Omitting header length | Cannot extend metadata without breaking payload offsets | Store header length and extension rules |
| Unbounded payload length | Excessive allocation or offset overflow | Validate limits before allocating/seeking |
| Ignoring unsupported versions | Decoding payload under wrong structure | Reject clearly or delegate to matching reader/migration |
| Treating CRC as a security signature | Tamperer can recompute checksum | Use HMAC/signature/AEAD when authentication is required |
| Checksumming payload only | Corrupted header leads reader to wrong offsets | Protect both header and payload |
| Writing directly to active file | Reader sees half-written header or payload | Write temp, force, and publish atomically |
| Changing version without migrating schema | Data misinterpreted | Migrate payloads per version |

## Pre-Finalization Format Checklist

- [ ] Magic signature has fixed length and explicit byte values.
- [ ] Major/minor versions have concrete compatibility rules.
- [ ] Byte order and bit width for every numeric field are defined.
- [ ] Header length, payload length, and max bounds are specified.
- [ ] Flags and reserved fields have rules for unknown bits.
- [ ] Checksum explicitly states the covered byte range.
- [ ] Reader validates header before allocating or reading payload.
- [ ] Truncated files, trailing bytes, and checksum mismatches are handled clearly.
- [ ] Migration plan and legacy-version reading support exist.
- [ ] Writer publishes complete files using a workflow suited to the filesystem.
- [ ] Tests cover corrupted headers, unknown versions, invalid lengths, and crashes mid-write.

## Conclusion

Headers make files self-describing regarding data type, schema version, size, and integrity status. Magic signatures identify formats; versions select the proper reader; header length and payload length define boundaries; flags describe features; checksums detect corruption. In Java, specify byte order explicitly, validate every field before use, bound sizes, and reject unknown versions. When writing, build the complete file in a temporary location, sync as required, and publish via an atomic operation supported by the filesystem. A solid format requires clear rules for reading, writing, compatibility, and migration so data stays usable across many application versions.
