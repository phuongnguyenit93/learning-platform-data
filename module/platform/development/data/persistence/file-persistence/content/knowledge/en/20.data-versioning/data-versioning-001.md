# Versioning File Headers and Record Structures

A data file can exist for many years while the application, schema, and business interpretation continuously change. If a file does not self-describe its version, a new program may misread old bytes; an old program may interpret new fields according to the wrong layout; an interrupted upgrade may leave half the file in the old schema and half the file in the new schema.

Versioning must be designed directly into the storage format. The file header indicates which format is being used, records can carry their own schema version, and the manifest/index has an independent version and generation. The reader must check the version, size, and limits before allocating memory or interpreting the payload. The writer needs a recoverable upgrade process, typically using copy-on-write, verifying the new file before publishing it.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable data storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, fsync, inter-process locking, integrity verification, crash recovery, backup, and testing to protect data when the application encounters errors. The examples use Java 11 or later; codecs and business schemas are components supplied by the application.

## Objectives

After this lesson, you can:

- Distinguish between file format version, record schema version, manifest version, and index version.
- Design a header with magic bytes, version, header length, flags, generation, and checksum.
- Design record framing with length, type, schema version, and payload.
- Choose byte order, encoding, and numeric representation that are stable across platforms.
- Validate version and size before parsing or allocating memory.
- Support new fields, unknown fields, new enums, and old record versions.
- Define read/write compatibility policies and schema upgrades.
- Perform migrations using temporary files, force, validation, and atomic publication.
- Recover when a migration is interrupted mid-way.
- Build a compatibility test suite and corrupted-data tests.

## 1. Why Must File Formats Be Versioned?

Suppose the first version of an application stores customer records in the following byte order:

~~~text
customerId | nameLength | nameBytes | active
~~~

A later version needs to add an email and an update timestamp:

~~~text
customerId | nameLength | nameBytes | emailLength | emailBytes
           | active | updatedAt
~~~

If an old reader continues reading bytes according to the old layout, it may interpret `emailLength` as `active`, or misread email bytes as the next field. The file still exists, and the size may be valid, but the meaning of the data has been misinterpreted.

A durable format needs to answer immediately from the header:

- Is this the exact file type the reader expects?
- Which format version was the file created with?
- How many bytes long is the header, and are there any extensions?
- Which byte order and encoding does the payload use?
- Which generation does the file belong to?
- How many records are there, or how is record framing organized?
- Does the header/payload have a checksum or any integrity metadata?

Each record may also need its own schema version, especially when a log file contains records written at different times or when migration is performed gradually.

## 2. Distinguishing Types of Versions

Do not use a single `version` field for everything. The following versions have different lifecycles and purposes:

| Version type | Description | Example |
|---|---|---|
| File format version | How bytes are interpreted at the file level: header, framing, byte order, checksum placement | `formatMajor=2`, `formatMinor=1`. |
| Record schema version | How the payload of a record type is interpreted | `customerSchema=4`. |
| Manifest version | Structure of metadata listing files/generations | `manifestVersion=3`. |
| Index format version | Layout and storage algorithm of the index | `indexFormatVersion=5`. |
| Build algorithm version | Rules for normalizing or building the index | `normalizerVersion=2`. |
| Application version | Deployed software version | `appVersion=7.8.0`. |
| Generation | A published data snapshot/generation | `generation=120`. |

Application version `7.8.0` can read file format major 1, record schema 2, and manifest version 3. Do not infer the file format version from the application version or directory name.

### When to Increment the File Format Version?

Increment the file format version when changing how bytes are read at the file level, for example:

- Changing the byte order.
- Changing the position or size of fixed header fields.
- Changing how records are framed.
- Changing checksum placement or how the checksum is computed.
- Changing compression/encryption in a way that prevents old readers from determining payload boundaries.

### When to Increment the Record Schema Version?

Increment the record schema version when the payload of a record type changes, for example:

- Adding an optional field.
- Adding a required field with a default/migration rule.
- Changing how timestamps or decimals are represented.
- Changing the semantics of a field.
- Removing a field after a deprecation period.

A payload change does not necessarily require changing the file format if framing remains unchanged and the record schema version sufficiently describes the difference.

## 3. Designing a Self-Describing Header

A header typically contains magic bytes to identify the file type, version, header length, and metadata needed for validation before reading records.

For example, a header with a fixed 36-byte prefix and a minimum size of 40 bytes, using big-endian:

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 8 bytes | Magic | Identifies the file type, e.g., `FPSTORE1`. |
| 8 | 2 bytes | Format major | Incompatible version. |
| 10 | 2 bytes | Format minor | Compatible change by convention. |
| 12 | 4 bytes | Header length | Total header length, including extensions and checksum. |
| 16 | 4 bytes | Flags | Defined compression, encryption, or capability bits. |
| 20 | 8 bytes | Generation | Data generation. |
| 28 | 8 bytes | Record count | Number of records, if the format requires declaring it upfront. |
| 36 or after extensions | 4 bytes | Header CRC32C | Located at the end of the header; if there are no extensions, starts at offset 36. |

This is an example layout, not a universal standard. Once released, do not change field offsets or meanings within the same major version.

### Magic Bytes

Magic bytes help distinguish data files from text files, index files, or files belonging to other applications. Choose a sufficiently distinctive string with a fixed length that does not depend on the default encoding.

The reader must reject a mismatched magic value. Do not attempt to parse a file of unknown type just because the first few bytes happen to resemble a valid value.

### Major and Minor

A common convention:

- Major changes when an old reader cannot safely interpret the new format.
- Minor changes when adding compatible capabilities, such as optional extensions that old readers can skip.

This convention only holds if the reader actually knows how to skip unknown extensions. If a new minor version adds a required flag that old readers do not understand, old readers must reject it instead of continuing as if the flag were absent.

### Header Length and Extensions

Header length allows extending the header without having to change the first record's position by a fixed constant. The reader:

1. Reads the fixed prefix sufficient to learn the header length.
2. Checks that the header length is within the allowed range.
3. Reads the remaining part of the header.
4. Verifies the checksum and extensions.
5. Only then computes the offset of the first record.

Extensions should have an ID/type and length so that readers can skip unknown optional extensions. An extension with a critical/required flag that the reader does not support must cause the file to be rejected.

## 4. Validating the Header with Java NIO

The following example reads the fixed header, verifies the magic bytes, and checks the length bounds before allocating the full header buffer:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class FileHeader {
    static final int FIXED_PREFIX_SIZE = 36;
    static final int MIN_HEADER_SIZE = 40;
    static final int MAX_HEADER_SIZE = 64 * 1024;
    static final byte[] MAGIC =
            "FPSTORE1".getBytes(StandardCharsets.US_ASCII);

    final int major;
    final int minor;
    final int headerLength;
    final long flags;
    final long generation;
    final long recordCount;

    FileHeader(int major, int minor, int headerLength,
               long flags, long generation, long recordCount) {
        this.major = major;
        this.minor = minor;
        this.headerLength = headerLength;
        this.flags = flags;
        this.generation = generation;
        this.recordCount = recordCount;
    }
}

void readFully(FileChannel channel, ByteBuffer target, long position)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target, position);
        if (count < 0) {
            throw new EOFException("Truncated file");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        position += count;
    }
}

FileHeader readHeader(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        if (channel.size() < FileHeader.MIN_HEADER_SIZE) {
            throw new IOException("File is shorter than the minimum header");
        }

        ByteBuffer fixed = ByteBuffer.allocate(FileHeader.FIXED_PREFIX_SIZE)
                .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, fixed, 0);
        fixed.flip();

        byte[] magic = new byte[8];
        fixed.get(magic);
        if (!java.util.Arrays.equals(magic, FileHeader.MAGIC)) {
            throw new IOException("Unrecognized file magic");
        }

        int major = Short.toUnsignedInt(fixed.getShort());
        int minor = Short.toUnsignedInt(fixed.getShort());
        long headerLengthValue = Integer.toUnsignedLong(fixed.getInt());
        long flags = Integer.toUnsignedLong(fixed.getInt());
        long generation = fixed.getLong();
        long recordCount = fixed.getLong();

        if (headerLengthValue < FileHeader.MIN_HEADER_SIZE
                || headerLengthValue > FileHeader.MAX_HEADER_SIZE) {
            throw new IOException("Invalid header length");
        }
        if (generation < 0 || recordCount < 0) {
            throw new IOException("Negative generation or record count");
        }

        int headerLength = Math.toIntExact(headerLengthValue);
        if (channel.size() < headerLength) {
            throw new EOFException("Truncated extended header");
        }

        ByteBuffer complete = ByteBuffer.allocate(headerLength);
        readFully(channel, complete, 0);
        byte[] headerBytes = complete.array();

        int expectedHeaderCrc = ByteBuffer.wrap(
                headerBytes, headerLength - Integer.BYTES, Integer.BYTES)
                .order(ByteOrder.BIG_ENDIAN).getInt();
        verifyHeaderCrc(headerBytes, expectedHeaderCrc);
        validateHeaderExtensions(headerBytes,
                FileHeader.FIXED_PREFIX_SIZE, headerLength - Integer.BYTES);

        return new FileHeader(major, minor, headerLength,
                flags, generation, recordCount);
    }
}
~~~

`verifyHeaderCrc` computes CRC32C over the entire header excluding the final 4 checksum bytes; `validateHeaderExtensions` reads TLVs from offset 36 up to right before the checksum. These are helpers implemented by the application according to the published format. Do not skip the checksum just because the helper has not been implemented yet.

Example checksum implementation:

~~~java
import java.io.IOException;
import java.util.zip.CRC32C;

void verifyHeaderCrc(byte[] headerBytes, int expectedCrc)
        throws IOException {
    if (headerBytes.length < FileHeader.MIN_HEADER_SIZE) {
        throw new IOException("Header is too short for CRC32C");
    }

    CRC32C crc = new CRC32C();
    crc.update(headerBytes, 0, headerBytes.length - Integer.BYTES);
    long expectedUnsigned = Integer.toUnsignedLong(expectedCrc);
    if (crc.getValue() != expectedUnsigned) {
        throw new IOException("Header CRC32C mismatch");
    }
}
~~~

The CRC is stored as an unsigned 32-bit integer in the last 4 bytes in big-endian order. `CRC32C` is available in Java 9 and later. For records, apply the same principle over the envelope and payload bytes, excluding the final 4 checksum bytes of the record.

`readFully` uses positional reads so it does not depend on the channel's current position. For a regular file, a read operation with available data normally makes progress; if the provider returns 0 while the buffer still has bytes to read, the example chooses to report an error instead of spinning indefinitely.

## 5. Checking Version Before Parsing Payload

After the header is verified:

1. Check whether `major` is within the set supported by the reader.
2. Check whether `minor` and flags contain any unsupported required capabilities.
3. Determine byte order, compression, and encryption mode.
4. Determine record framing.
5. Only then read the first record.

Example policy:

~~~java
void requireSupportedFormat(FileHeader header) throws IOException {
    if (header.major != 1) {
        throw new IOException("Unsupported file format major: " + header.major);
    }
    if (header.minor > 2) {
        // Only accept a newer minor if the contract allows ignoring
        // all extensions/flags of that minor version.
        throw new IOException("Unsupported file format minor: " + header.minor);
    }
}
~~~

This snippet chooses a strict policy: rejecting newer minor versions. Another reader may accept a newer minor if the format guarantees that minor changes are always additive and the reader can skip unknown extensions. The decision should be clearly stated in the compatibility contract rather than relying on an assumption that minor versions are always safe.

Do not parse the payload and only later discover an unsupported major version. When the format is incompatible, the reader should reject early and leave the file intact for migration or an appropriately versioned tool to handle.

## 6. Designing Record Framing

A file with multiple records needs a way to determine record boundaries so the reader can:

- Read sequentially.
- Skip unknown record types if permitted.
- Detect truncated records.
- Check length before allocating.
- Recover up to the last valid record if the format defines tail recovery rules.

An example envelope:

~~~text
+----------------------+-------------------------------+
| recordLength (4 B)   | Number of bytes after length  |
+----------------------+-------------------------------+
| recordType (2 B)     | Record type                   |
| schemaVersion (2 B)  | Payload version               |
| flags (4 B)          | Critical/compression/etc.     |
| recordId (16 B)      | Stable ID                     |
| payload (...)        | Schema-specific data          |
| recordCRC32C (4 B)   | Envelope/payload checksum     |
+----------------------+-------------------------------+
~~~

Conventions in the example:

- `recordLength` does not include the 4-byte length prefix itself.
- A minimum record must be large enough to hold the fixed fields and checksum.
- Payload length is derived from `recordLength` after subtracting the fixed envelope.
- All multi-byte numbers use big-endian.
- `recordType` and `schemaVersion` are unsigned 16-bit integers.
- `flags` is an unsigned 32-bit bit field.
- `recordCRC32C` is computed over the bytes from `recordType` to the end of `payload`; it excludes the length prefix and the checksum field itself.

Do not change the definition of length across versions without incrementing the file format major version or having a separate versioned framing mechanism.

## 7. Safe Length and Offset Validation

A length stored in a file is untrusted data. If used directly for allocation:

~~~java
byte[] payload = new byte[recordLength];
~~~

a corrupted file can request gigabytes of allocation or cause an `OutOfMemoryError`. Before allocating, check:

- Record length is non-negative under the chosen representation.
- Length is not smaller than the minimum envelope.
- Length does not exceed `MAX_RECORD_SIZE`.
- `recordStart + prefixSize + recordLength` does not overflow.
- End offset does not exceed the file size/snapshot boundary.
- Payload length is non-negative after subtracting header and checksum.
- Record count does not exceed manifest or configured limits.

Example:

~~~java
long checkedRecordEnd(long recordStart, long recordLength,
                      long fileSize, long maxRecordSize)
        throws IOException {
    if (recordStart < 0 || fileSize < 0
            || recordLength < 0 || recordLength > maxRecordSize) {
        throw new IOException("Record length is outside the allowed range");
    }

    final long end;
    try {
        end = Math.addExact(recordStart,
                Math.addExact(Integer.BYTES, recordLength));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    if (end > fileSize) {
        throw new EOFException("Record extends beyond end of file");
    }
    return end;
}
~~~

`MAX_RECORD_SIZE` should come from a configuration/format contract with a reasonable bound. Do not use `fileSize` as the sole limit: a file may be very large while a single record still exceeds what the application can handle.

If an offset is computed from `recordIndex * recordSize`, use `Math.multiplyExact` and `Math.addExact`. Do not let a `long` multiplication overflow and produce a negative offset or point to the wrong region of the file.

With the envelope in the previous section, the record body has at least 24 bytes of fixed metadata and 4 bytes of checksum. The reader must check the length before reading metadata or payload:

~~~java
long readRecordBodyLength(FileChannel channel, long recordStart,
                          long fileSize, long maxRecordSize)
        throws IOException {
    if (recordStart < 0 || maxRecordSize < 28) {
        throw new IOException("Invalid record offset or configured record limit");
    }
    ByteBuffer prefix = ByteBuffer.allocate(Integer.BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    readFully(channel, prefix, recordStart);
    prefix.flip();

    long recordLength = Integer.toUnsignedLong(prefix.getInt());
    long minimumBody = 24L + Integer.BYTES;
    if (recordLength < minimumBody) {
        throw new IOException("Record is shorter than its envelope");
    }

    long end = checkedRecordEnd(recordStart, recordLength,
            fileSize, maxRecordSize);
    return end - recordStart - Integer.BYTES;
}
~~~

The return value is the number of bytes in the record body after the length prefix. The reader can then read the 24 bytes of fixed metadata, compute the payload length as `bodyLength - 24 - 4`, and read the payload and checksum. Verify the checksum before converting the payload into a business object. In a real implementation, both payload length and total record count must be bounded.

## 8. Per-Record Payload Versioning

An append-only file can contain multiple schema versions:

~~~text
File format major=1
  record 1: type=CUSTOMER, schema=1
  record 2: type=ORDER,    schema=2
  record 3: type=CUSTOMER, schema=3
  record 4: type=ORDER,    schema=2
~~~

The reader selects the parser based on the `(recordType, schemaVersion)` pair, not on the current application version.

Advantages:

- Individual records can be upgraded when rewritten.
- No need to rewrite the entire journal just to add a field.
- Readers can read both old and new data in the same file.
- Migration can proceed gradually if semantics allow.

Disadvantages:

- The reader must retain parsers for all existing schema versions.
- Index/rebuild must handle multiple schemas.
- If an old version is retired, a clear migration/retention policy is required.
- Schema cannot be inferred solely from record length because fields may have variable sizes.

For a compacted snapshot, you can require all records to be upgraded to a canonical schema version before publishing the new generation.

## 9. Field IDs and TLV for Extensible Payloads

If a payload is an untagged sequential series of fields, inserting a field in the middle can cause old readers to misread all subsequent fields. One solution is to use TLV (Type-Length-Value):

~~~text
fieldId (2 B) | wireType (1 B) | flags (1 B) | length (4 B) | value (...)
~~~

Each field has a stable ID. The reader reads the length and skips an unknown field if it is optional. If the critical flag is set and the reader does not understand it, it must reject the record.

Example:

~~~text
1: CUSTOMER_ID (required)
2: DISPLAY_NAME (required)
3: EMAIL (optional)
4: UPDATED_AT_EPOCH_MILLIS (optional)
5: LOCALE (optional)
~~~

Evolution rules:

- Never reuse a released field ID.
- Never change the wire type of an existing field ID.
- Add new fields under new IDs.
- Old readers only skip non-critical fields.
- New readers supply a default when an optional field is absent.
- New required fields need an explicit migration/default before writers emit them.
- Do not change semantics while keeping the same field ID; create a new field or a new schema version.

TLV does not automatically solve all compatibility issues. If a new field changes business invariants or old readers cannot handle it properly, it must be marked critical or require a new version.

## 10. Unknown Fields and Round-Trip Preservation

An old reader may encounter fields it does not understand. There are two policies:

### Ignore When Reading

The reader uses known fields and skips unknown optional fields by length. Suitable when the reader only needs to display or process a subset of the data.

### Preserve When Writing Back

If an old reader reads and rewrites a record, dropping unknown fields can lose data created by a newer version. If the application requires round-trip preservation, it must retain the raw bytes of unknown fields or keep raw extensions and write them back out.

For example: a tool edits `displayName` but does not understand a new `riskAttributes` field. If it re-serializes only the known fields, `riskAttributes` is deleted even though the user did not request it.

Choose the policy by use case:

- Read-only tooling can ignore optional fields.
- Read-modify-write tooling should preserve unknown fields or refuse edits if it cannot preserve them.
- Canonical writers can migrate records to the new schema and remove deprecated fields according to the migration plan.

## 11. Enums and New Values

Enums also require compatibility rules. Suppose the initial status is:

~~~text
0 = NEW
1 = PAID
2 = CANCELLED
~~~

A new version adds:

~~~text
3 = REFUNDED
~~~

An old reader should not coerce value 3 to `NEW` or `null` and continue writing. Safe approaches:

- Preserve unknown numeric enum values if round-trip is needed.
- Reject business operations that require understanding the semantics of the new value.
- Have a dedicated display fallback if only displaying.
- Never reuse a released numeric code.
- Mark the enum/field critical if not understanding it would corrupt business logic.

Java's `Enum.valueOf()` throws `IllegalArgumentException` on unknown names. For storage formats, you can parse into a wrapper that preserves both the raw code and the known value instead of losing the code.

## 12. Encoding and Byte Order Must Be Explicit

Do not use the machine's default charset:

~~~java
byte[] bytes = text.getBytes();
~~~

The default encoding can differ across environments. Use explicit UTF-8:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

With `ByteBuffer`, set byte order explicitly:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(64)
        .order(ByteOrder.BIG_ENDIAN);
~~~

Do not rely on the default byte order of code or the host machine. Document the byte order in the format specification and keep it stable within the same format major version.

Other conventions:

- Strings should have a byte length prefix, not a Java character count.
- Validate length before constructing a `String`.
- Do not use the default locale to format numbers/dates.
- Timestamps should have a clear unit and timezone, such as UTC epoch milliseconds.
- Business decimals need exact representation, such as integer minor units or canonical decimal strings.
- Distinguish absent fields, null fields, and empty fields if the business requires it.
- Booleans should only use defined byte values, such as 0/1; reject other values.

## 13. Flags, Compression, and Encryption

Header flags can describe capabilities:

~~~text
bit 0: payload compressed
bit 1: payload encrypted
bit 2: record checksums enabled
bit 3: unknown extension is critical
~~~

Only define bits in a fixed registry. Unknown bits must have rules:

- Optional bit: reader may ignore if semantics do not affect how the rest is parsed.
- Critical bit: unsupported readers must reject.

If the payload is compressed, specify the codec ID, compressed length, uncompressed length, and decompression limits. Do not trust the uncompressed length stored in the file; enforce limits to prevent decompression bombs.

If the payload is encrypted, the header needs to describe the algorithm/key identifier/nonce format per protocol. Do not store secret keys in the file. The integrity/authentication tag must be verified before using plaintext. CRC detects accidental corruption, not intentional tampering; use AEAD or MAC/signatures when authentication is required.

## 14. Read and Write Compatibility Policies

Compatibility must be defined per reader/writer pair:

| Reader | Old file | Additive new file | New major file |
|---|---|---|---|
| Old reader | Reads if parser still exists | Only safe to read if new extensions/fields can be skipped and semantics are unchanged | Reject. |
| New reader | Reads via old parser or migration | Reads according to new version | Reads if parser exists and policy supports it. |
| Old writer | Can write old format | Must not overwrite new file unless preserving new fields | Cannot write. |
| New writer | Can read and upgrade | Writes new schema per policy | Only release once all readers/consumers support it. |

In particular, an old reader may be able to read a new file, yet an old writer can still corrupt data if it re-serializes and drops unknown fields. Therefore, **read compatibility does not automatically imply write compatibility**.

### Rolling Upgrade

When multiple instances run different versions:

1. Upgrade readers first so all instances understand the upcoming format/schema.
2. Verify no old writers remain that can write the old format or drop new fields.
3. Enable the feature flag for new writers to emit the new fields/format.
4. Monitor the ratio of file/schema versions.
5. Only remove old parsers after the migration and retention window have completed.

If compatibility across all readers cannot be guaranteed, create a new generation while keeping the old generation for rollback.

## 15. Schema Migration: Read-Old, Write-New

There are three common strategies:

### Read-Old, Write-New

Readers support both old and new schemas. When an old record is updated, the writer writes it back in the new schema. Suitable when data is accessed gradually and does not need immediate full migration.

### Background Migration

A job reads old records, converts them to the new schema, writes to staging, and verifies. The job has checkpoints to resume after a crash. Readers can read both schemas during migration.

### Full Generation Rewrite

Creates a new generation containing all schema-migrated data, verifies counts/checksums/invariants, and publishes the pointer. The old generation is retained per retention policy for rollback.

Do not modify bytes in an active file in place if migration can be interrupted mid-way. Copy-on-write keeps the old copy intact until the new copy is complete.

## 16. Safe Migration Workflow with Copy-on-Write

~~~text
Old generation (G)
       |
       v
Read and parse using old version
       |
       v
Convert records to new schema
       |
       v
Write new generation (G+1)
       |
       v
Force payload and manifest
       |
       v
Validate checksums/counts/invariants
       |
       v
Atomic publish CURRENT -> G+1
       |
       v
Retain G per retention/rollback policy
~~~

Steps:

1. Acquire a migration lock or confirm there is only one migration owner.
2. Pin the immutable source generation.
3. Create staging/new generation on the same filesystem as the publish area.
4. Read each record according to its schema version.
5. Convert using an explicitly versioned migration function.
6. Write new records and force according to the durability contract.
7. Rebuild indexes from new records; do not copy old indexes if layout/semantics changed.
8. Write the new manifest with format/schema/index versions and checksums.
9. Validate the entire generation.
10. Write and force a temporary pointer.
11. Atomically move the pointer to `CURRENT`.
12. Record migration completion evidence; retain the old generation long enough.

If a crash occurs before step 11, `CURRENT` still points to the old generation. The unpublished new generation can be verified to resume or cleaned up per policy. If a crash occurs after step 11, startup reads the pointer, verifies the new generation, and continues. Do not pick the highest generation solely by directory name.

## 17. Migration Functions Must Be Deterministic and Testable

A migration should be an explicit conversion function:

~~~java
CustomerV1 migrateV1ToV2(CustomerV1 oldRecord) {
    return new CustomerV1(
            oldRecord.id(),
            oldRecord.name(),
            null,                 // email was absent in old schema
            oldRecord.active(),
            2                     // new schema version
    );
}
~~~

The example above only illustrates the idea. The `email=null` default rule must be acceptable to the business. If email is required, migration needs to retrieve it from another trusted source or place the record into a state requiring remediation; do not fabricate dummy values.

A migration should have:

- Input schema version and output schema version.
- Rules for missing/null/default fields.
- Rules for normalizing data and handling invalid values.
- A way to preserve unknown fields if needed.
- Counters for migrated/skipped/rejected records.
- Checkpoints to resume after a crash.
- A version for the migration algorithm itself.
- Idempotency checks or isolated staging generations to prevent mutual overwrites.

Avoid migrations that depend on current wall-clock time, host locale, or unstable directory traversal order. If external data must be used, record the snapshot/version of that source so the same inputs produce the same results.

## 18. Do Not Silently Change Semantics

A field can keep the same byte type while changing meaning:

- `amount` from VND units to thousands of VND.
- `createdAt` from local time to UTC.
- `status=2` from CANCELLED to REFUNDED.
- `path` from a relative path to an absolute path.

The reader still parses successfully but misunderstands the business meaning. This is a schema/semantic change requiring versioning and migration, not a minor change just because field size did not change.

For money, specify currency and scale. For timestamps, specify epoch unit/timezone. For paths, specify the root and resolution rules. For enums, do not reuse codes.

## 19. Versioning Append-Only Files and Record Logs

Append-only logs often hold records from multiple writer versions. One approach:

- The file header describes framing version and byte order.
- Each record contains type, schema version, sequence, payload length, and checksum.
- The reader dispatches the parser by record type + schema version.
- Unknown optional record types can be skipped by length.
- Unknown critical record types cause the reader to reject recovery if skipping them would alter state.

If record length or checksum is invalid:

- For a crash-truncated tail, recovery may stop at the last valid record per the recovery contract.
- For mid-log corruption, do not silently skip and continue as if nothing happened; require checkpoint/backup or incident handling.
- Do not interpret an incomplete tail as a committed record.

Record framing needs sequence and transaction ID so recovery can detect duplicates, gaps, and which transaction a record belongs to.

## 20. Manifest and Index Also Need Independent Versions

Not only record payloads need versions. Manifests can change structure when adding checksum algorithms, partition lists, or generation predecessors. Indexes can change layout when changing comparators, normalization, or offset encodings.

Example manifest:

~~~json
{
  "manifestVersion": 3,
  "fileFormatMajor": 1,
  "generation": 120,
  "recordSchemaVersions": {
    "CUSTOMER": [2, 3],
    "ORDER": [4]
  },
  "indexes": [
    {
      "name": "by-customer",
      "formatVersion": 5,
      "buildAlgorithmVersion": 2,
      "sourceGeneration": 120
    }
  ]
}
~~~

The reader must check the manifest version before parsing new fields. If the manifest is not understood, do not guess layout from field names. An index version that does not match the source generation needs rebuilding or migration; do not attach an index from another generation simply because the file exists.

## 21. Version Compatibility Testing

A test matrix should cover:

| Data | Old reader | New reader | Old writer | New writer |
|---|---|---|---|---|
| Old version file | Reads properly | Reads or migrates | Writes per old schema | Reads and upgrades. |
| New file with optional fields only | Skips per policy | Reads all fields | Must not drop fields on rewrite | Writes new schema. |
| New major file | Rejects clearly | Reads if supported | Does not write | Writes if format selected. |
| Unknown critical field | Rejects | Rejects if not yet supported | Does not blindly rewrite | Handles per schema. |
| Unknown optional field | Skips or preserves | Reads per parser | Preserves if round-trip | Keeps per policy. |
| Truncated / bad-CRC file | Reports corruption/truncated | Reports corruption/truncated | Does not overwrite automatically | Controlled recovery/migration. |

### Golden Files

Keep a set of sample files generated by each released writer version. Test new readers against all golden files still within the retention/support window. Do not only test files generated by current code, because such tests do not detect backward-compatibility regressions.

### Property and Corruption Tests

- Flip each header byte and verify checksum/magic/version errors are detected.
- Truncate the file at every significant offset.
- Set header length, record length, and count above limits.
- Create offsets that cause overflow.
- Add unknown optional/critical fields.
- Change enum codes to unknown values.
- Create malformed UTF-8 strings or mismatched lengths.
- Create records with unsupported schema versions.
- Run migration twice and verify stable results per transaction/generation.
- Interrupt migration before and after publication and run recovery.

Fuzz the parser with untrusted inputs, bounding time and memory. The parser must reject malformed data with controlled exceptions, never hanging or allocating unbounded memory.

## 22. Common Mistakes

### Storing Only the Application Version

Application version does not accurately describe byte layout. Record file format and schema versions separately.

### Changing Fields Without Incrementing Schema Version

Old readers may parse successfully but misinterpret semantics. Increment schema version or create a new field ID.

### Using Default Charset / Byte Order

Files can differ across machines. Explicitly specify UTF-8 and byte order.

### Trusting Lengths from the File

Corrupted lengths can cause OOM or out-of-bounds reads. Check limits and overflow before allocating.

### Reusing Field IDs or Enum Codes

Old readers may interpret new values under old meanings. Never reuse released identifiers.

### Dropping Unknown Fields When Rewriting Records

Old tools can delete data created by new writers. Preserve unknown fields or reject writes.

### Migrating Directly in Active Files

Crashes can leave old and new records mixed. Use staging/generation and atomic publication.

### Checking Only That Parsing Succeeds

Successful parsing does not prove checksums, references, or business invariants are valid. Run full validation before publication.

### Removing Old Parsers Too Early

Old backups may still need restoring. Retain readers/migration paths for every version within the retention window.

## 23. Design Workflow

1. List file types and record types, determining which versions belong to format, schema, manifest, and index.
2. Define magic, byte order, encoding, header length, flags, and checksum.
3. Define record framing, length bounds, type ID, and schema version.
4. Establish rules for field IDs, unknown fields, enums, and defaults.
5. Write a compatibility matrix for readers/writers and rolling upgrades.
6. Implement a parser that checks header/length/version before reading payloads.
7. Write migration functions with explicit input/output versions and deterministic rules.
8. Migrate via staging/copy-on-write; force and validate before publication.
9. Retain old generations and old parsers per retention/rollback policy.
10. Maintain golden files, corruption tests, and migration fault injection.

## Practice Exercise

Design a customer file format with a header containing 8-byte magic, format major/minor, header length, flags, generation, record count, and CRC32C. Each record has a length prefix, record type, schema version, flags, ID, and payload. Specify big-endian, UTF-8, and maximum header/record limits.

Write a Java parser using `FileChannel` and `ByteBuffer`. The parser must verify magic, version, header length, checksum, record length, and offset overflow before parsing the payload. Create sample files for schema versions 1, 2, and 3; verify that the new reader reads supported versions and rejects incompatible versions.

Next, add `email` and `updatedAt` fields via TLV with new field IDs. Test unknown optional fields, unknown critical fields, unknown enum codes, and an old reader reading and rewriting a record. Verify that unknown data is preserved or the write operation is rejected.

Finally, implement a generation migration from an old schema to a new schema: pin the source generation, convert records, write/force payloads, build the index, write the manifest, verify checksum/count/invariants, and atomically publish the pointer. Inject crashes before and after publication, run recovery, and prove the old generation remains intact when migration has not committed.
