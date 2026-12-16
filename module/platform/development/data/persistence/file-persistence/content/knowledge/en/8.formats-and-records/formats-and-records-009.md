# Designing Checksums for Records and Data Blocks

## Lesson Objectives

When an application saves data to files, content can become truncated, unexpectedly altered, or corrupted during writes, copies, and recovery. An integrity check detects those alterations before the application trusts and uses the data.

A **checksum** is a value computed from a byte sequence using a deterministic algorithm. On read, the application recomputes the value and compares it against the stored checksum. If the two values differ, the data no longer matches the content verified when it was written.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, checksums are commonly applied to records, data blocks, append logs, backup files, or metadata. Proper design requires specifying which bytes are protected, which algorithm fits, where the checksum is stored, and how the application responds when verification fails.

This lesson covers:

- Distinguishing checksums, cryptographic hashes, MACs, and digital signatures.
- Defining the covered byte range within a record or block.
- Designing layouts with version, length, and checksum.
- Computing CRC32C and SHA-256 in Java.
- Verifying data via streaming without loading entire blocks into memory.
- Handling checksum mismatches, missing data, and truncated records.
- Managing algorithm and key transitions.
- Building an integrity test matrix.

Java examples target Java 11 or later. The `CRC32C` API was introduced in Java 9.

## 1. Data Integrity and Checksums

**Integrity** answers the question: does the data read back still match the data previously written or confirmed?

For instance, an account record holds a balance of 125000. If a byte is flipped by a storage fault, the decoded value becomes something else. With a checksum, the application detects that the current bytes no longer match the stored checksum.

Checksums are useful for detecting:

- Unexpectedly altered bytes.
- Truncated or incomplete records.
- Errors during file copying or transmission.
- A block written or read incorrectly.
- Various forms of hardware or software data corruption.

Checksums do not automatically guarantee:

- Compliance with business rules.
- Durable persistence onto physical storage media.
- That a record belongs to the expected entity unless identifiers are checked.
- Protection against intentional modification by someone able to recompute the checksum.

Combine checksums with parsing, business validation, atomic writes, locking, and backups as required by the application.

### Distinguishing Related Concepts

| Concept | Purpose | Secret Key? | Detects Accidental Errors? | Resists Intentional Tampering? |
|---|---|---:|---:|---:|
| Checksum / CRC | Detect byte errors | No | Yes | No |
| Cryptographic hash | Produce high collision-resistant digest | No | Yes | No, if an attacker can replace both data and digest |
| MAC / HMAC | Authenticate data with a shared secret | Yes | Yes | Yes, if the key is protected |
| Digital signature | Verify data using public-key cryptography | Private signing key | Yes | Yes, if the private key is protected |

A valid checksum proves only that the current bytes match the current checksum. If an actor modifies both payload and checksum, an unkeyed CRC or hash can simply be recomputed.

## 2. Choosing the Right Algorithm

Do not use a single algorithm for every purpose. Choose based on the faults to detect, threat model, data size, and processing cost.

| Algorithm / Mechanism | Characteristics | Suitable Use Cases |
|---|---|---|
| CRC32 | 32-bit CRC, fast, widespread | Legacy formats or systems mandating CRC32 |
| CRC32C | 32-bit CRC using Castagnoli polynomial, often hardware-accelerated | Detecting accidental corruption in records, blocks, or logs |
| SHA-256 | 256-bit cryptographic hash | Digests for files, backup contents, or content fingerprinting |
| HMAC-SHA-256 | MAC based on SHA-256 and a secret key | Authenticating records across components sharing a key |
| Digital signature | Sign with private key, verify with public key | Data needing origin verification where recipients lack a shared secret |

### CRC32 and CRC32C

CRC (Cyclic Redundancy Check) is designed to detect bit errors and certain burst error patterns based on polynomial properties. CRCs are fast with low storage overhead. CRC32C uses the Castagnoli variant and is directly supported by `java.util.zip.CRC32C`.

CRC32C produces a 32-bit value. In Java, `getValue()` returns a non-negative `long` representing the unsigned 32-bit value.

CRCs suit accidental corruption, not defense against an active attacker. If untrusted actors can modify the file, use HMAC, digital signatures, or authenticated encryption.

### SHA-256

SHA-256 produces a 256-bit digest. Digests can verify backup files or detect whether content changed.

Unkeyed hashes do not authenticate origin. If both data and digest reside where an attacker can modify them, the attacker can compute a new digest for altered data.

### HMAC and Digital Signatures

HMAC-SHA-256 uses a secret key shared between creator and verifier. Parties without the key cannot readily forge a valid MAC for modified content.

Digital signatures sign with a private key and verify with a public key. Recipients need not hold a shared secret with the issuer. Signatures suit distributed data bundles, updates, or artifacts requiring publisher verification.

Secret keys and private keys must be managed separately from data files. Never store keys alongside backups or hardcode them in source code.

## 3. Defining the Protected Byte Range

Before computing a checksum, answer: exactly which bytes belong to the protected content?

A binary record might have this layout:

~~~text
+----------+---------+-------+--------------+----------+----------+
| Magic    | Version | Flags | PayloadLength| Sequence | Payload  |
+----------+---------+-------+--------------+----------+----------+
| 4 bytes  | 2 bytes | 2 B   | 4 bytes      | 8 bytes  | N bytes  |
+----------+---------+-------+--------------+----------+----------+
|                       Checksum (4 bytes)                       |
+-----------------------------------------------------------------+
~~~

A straightforward rule computes the checksum over the entire header and payload, storing the checksum in the trailer (record end). The checksum field itself is excluded from its own calculation.

In this example, the checksum covers:

- Magic number to identify the format.
- Version to detect version tampering or mismatch.
- Flags to detect flag alterations.
- PayloadLength to detect length modifications.
- Sequence to detect substituted or reordered records when sequence is semantically significant.
- The entire payload.

The checksum excludes the four trailer bytes holding the checksum itself.

### Why Protect the Header?

If a checksum covers only the payload, corruption in length or version can cause the application to misread boundaries before checking the payload. Including the header lets the application detect header alterations once the record is read.

However, the application must still enforce length bounds before allocating memory. A checksum can be verified only after reading the bytes; it does not replace upfront input bounds validation.

### Include Logical Identifiers When Needed

If records might be copied across files or locations, consider including object ID, block index, tenant ID, or generation in the protected region. That detects swapping a valid record into a different slot or entity.

Avoid including physical file offsets if data may be relocated while remaining logically valid. Protect attributes that carry logical meaning under the format.

## 4. Serialization Rules Before Checksumming

Checksums are computed over bytes, not Java object concepts. Therefore, identical logical data must serialize to identical byte sequences if checksums are expected to be reproducible.

Key principles:

- Fix an explicit byte order, such as big-endian.
- Specify an explicit text charset, usually UTF-8.
- Define encodings for numbers, booleans, nulls, and optional fields.
- Specify field ordering if the format allows reordering fields.
- Define whitespace, newline, and BOM handling for text formats.
- Never use `Object.hashCode()` or `String.hashCode()` as a stored checksum.
- Never rely on host default charsets or unspecified map iteration orders.

For example, these two JSON documents share identical meaning but differ in bytes:

~~~json
{"id":"u-1","active":true}
~~~

~~~json
{
  "active": true,
  "id": "u-1"
}
~~~

If the checksum is computed over raw stored bytes, the two documents have different checksums. That is not a bug: the checksum validates the exact stored byte representation.

If the goal is a checksum over JSON semantics, the application needs a canonical serialization rule before hashing. Never strip whitespace or reorder fields ad hoc without specifying it.

## 5. Defining Checksum Layout and Versioning

A record format should define these properties:

| Property | Example | Why It Matters |
|---|---|---|
| Magic | `FPR1` | Identify the right record type |
| Format version | `1` | Select parser and layout |
| Checksum algorithm | `CRC32C` | Know how to recompute |
| Checksum width | `4 bytes` | Know trailer byte count |
| Byte order | Big-endian | Read/write numeric fields consistently |
| Coverage | Header + payload | Know protected byte range |
| Length limit | `4 MiB` | Prevent excessive allocations |
| Record sequence | Monotonic number | Detect missing or out-of-order records when needed |

Do not infer the algorithm solely from checksum width. Multiple algorithms share the same width or storage layout. Specify an algorithm ID or bind the algorithm to the format version.

If migrating from CRC32C to HMAC-SHA-256, introduce a new format version or explicit algorithm metadata. Readers must know how to handle older data during transition periods.

## 6. Computing CRC32C for a Record in Java

The following example uses a 20-byte big-endian header:

- Magic: 4 bytes.
- Version: 2 bytes.
- Flags: 2 bytes.
- Payload length: 4 bytes.
- Sequence: 8 bytes.

CRC32C covers the entire header and payload. The checksum is written as 4 big-endian bytes at the end of the record.

~~~java
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

static final int MAGIC = 0x46505231;
static final short FORMAT_VERSION = 1;
static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

static byte[] createHeader(long sequence, byte[] payload) {
    if (payload == null) {
        throw new IllegalArgumentException("Payload must not be null");
    }
    if (sequence < 0) {
        throw new IllegalArgumentException("Sequence must not be negative");
    }
    if (payload.length > MAX_PAYLOAD_BYTES) {
        throw new IllegalArgumentException("Payload is too large");
    }

    ByteBuffer header = ByteBuffer.allocate(20)
        .order(ByteOrder.BIG_ENDIAN);

    header.putInt(MAGIC);
    header.putShort(FORMAT_VERSION);
    header.putShort((short) 0); // Flags
    header.putInt(payload.length);
    header.putLong(sequence);

    return header.array();
}

static long calculateRecordCrc(byte[] header, byte[] payload) {
    CRC32C crc = new CRC32C();
    crc.update(header, 0, header.length);
    crc.update(payload, 0, payload.length);
    return crc.getValue();
}

static void writeRecord(
        OutputStream destination,
        long sequence,
        byte[] payload) throws IOException {

    byte[] header = createHeader(sequence, payload);
    long crcValue = calculateRecordCrc(header, payload);

    DataOutputStream output = new DataOutputStream(destination);
    output.write(header);
    output.write(payload);
    output.writeInt((int) crcValue);
}
~~~

`DataOutputStream.writeInt()` writes integers in big-endian order, matching the header's byte order. Casting the `long` checksum to `int` preserves the lower 32 bits; on read, convert the `int` back to unsigned `long` for comparison.

`writeRecord` does not close `destination`; stream ownership stays with the caller. The caller flushes or closes the stream in the appropriate resource management layer. For critical files, combine with temporary writes, syncing, and atomic publishing per durability requirements.

### Verifying the Checksum

Once the reader has read the header, payload, and four checksum bytes, verify as follows:

~~~java
import java.util.zip.CRC32C;

static boolean verifyRecordCrc(
        byte[] header,
        byte[] payload,
        int storedChecksum) {

    long expected = Integer.toUnsignedLong(storedChecksum);
    long actual = calculateRecordCrc(header, payload);

    return actual == expected;
}
~~~

`header` must be the exact 20 bytes read from the file, not a header reconstructed from unverified parsed fields. Rebuilding a header can mask original byte discrepancies.

Before allocating the payload, the reader must validate magic, version, and payload length against configured bounds. After reading the payload and trailer, verify CRC before passing the payload to a parser or active state.

## 7. Reading and Verifying Records in Proper Order

A safe reader should follow this sequence:

1. Read the first header byte to distinguish a clean EOF between records from the start of a new record.
2. Once a record starts, read the rest of the header completely.
3. Validate magic, version, flags, and length.
4. Reject negative or out-of-bounds lengths before allocating.
5. Read the full payload.
6. Read the full checksum trailer.
7. Recompute checksum over the exact header and payload bytes.
8. Compare checksums.
9. Parse payload and validate business rules only if the checksum matches.

If EOF occurs after partial header, payload, or trailer bytes, the record is truncated. Never treat every `EOFException` as a clean EOF. Clean EOF is valid only prior to the first byte of a new record in sequential record files.

### Never Use Data Before Verification

If a parser constructs domain objects and mutates application state before checksum verification, corrupted bytes can already affect the system. With checksummed records, verify bytes before deserializing, or parse into an unpublished staging area.

Checksums do not replace validation. After a checksum passes, the application still must validate schema, IDs, business versions, and data constraints.

## 8. Streaming Checksums for Large Data Blocks

You do not always need to load an entire block into a byte array. For large files, update the checksum incrementally in chunks.

Example computing CRC32C over a header and `payloadLength` stream bytes:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.util.zip.CRC32C;

static long calculateBlockCrc(
        byte[] header,
        InputStream payload,
        int payloadLength) throws IOException {

    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Invalid block length");
    }

    CRC32C crc = new CRC32C();
    crc.update(header, 0, header.length);

    byte[] buffer = new byte[8192];
    int remaining = payloadLength;

    while (remaining > 0) {
        int requested = Math.min(buffer.length, remaining);
        int count = payload.read(buffer, 0, requested);

        if (count == -1) {
            throw new EOFException("Truncated block");
        }

        crc.update(buffer, 0, count);
        remaining -= count;
    }

    return crc.getValue();
}
~~~

This method reads only the exact payload byte count. If the source ends early, it throws `EOFException`. The caller then reads the checksum trailer and compares values.

For blocks larger than this example's limit, choose an appropriate bound and manage resources carefully. Never trust `payloadLength` from a file before checking limits.

### Why Maintain Checksum State Across Chunks?

`CRC32C` maintains internal state. Each `update` call continues computing over subsequent bytes. The final checksum matches computing over the contiguous byte sequence, provided chunks are fed in exact order without skipping bytes.

Do not create a fresh CRC per chunk and compare individually if the format stores only a single whole-block checksum. Per-chunk checksums require a different format storing chunk boundaries and per-chunk checksums.

## 9. SHA-256 for Files or Blocks

When a cryptographic digest is needed, Java provides `MessageDigest`. SHA-256 can fingerprint a backup file or block content.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(InputStream input)
        throws IOException, NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        digest.update(buffer, 0, count);
    }

    return digest.digest();
}
~~~

This method reads until EOF and returns a 32-byte digest. If the format requires a fixed byte count, the caller must enforce length instead of relying solely on EOF. If the stream is part of a framed record, the digest must cover the exact bytes specified by the format, not necessarily just the payload.

Digests can be stored as raw 32 bytes or 64 hex characters. If using hex, specify lowercase/uppercase and consistent parsing rules.

### Comparing Digests

When comparing digests supplied externally, use `MessageDigest.isEqual(expected, actual)` rather than writing a loop that exits at the first differing byte. Ensure both arrays match the exact algorithm digest length.

SHA-256 uses no secret key. If an attacker can alter both a file and its companion digest file, the digest does not prove the content was not maliciously modified. Use HMAC or digital signatures when authentication is required.

## 10. HMAC-SHA-256 for Data Authentication

HMAC combines a cryptographic hash with a secret key. Only holders of the key can produce a valid MAC for new content.

Example computing HMAC-SHA-256:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

static byte[] calculateHmac(
        SecretKey secretKey,
        byte[] header,
        byte[] payload) throws GeneralSecurityException {

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(secretKey);
    mac.update(header);
    mac.update(payload);

    return mac.doFinal();
}
~~~

During verification, recompute the HMAC over the exact same bytes and compare against the stored tag:

~~~java
import java.security.MessageDigest;

static boolean verifyHmac(
        byte[] expectedTag,
        byte[] actualTag) {

    return MessageDigest.isEqual(expectedTag, actualTag);
}
~~~

In practice, the header should carry or bind a key ID and algorithm version. The key ID must lie within the authenticated region so an attacker cannot swap key selection metadata undetected.

### HMAC Key Management

- Never store secret keys beside the data files they protect.
- Use a secrets store or key management system suited to the deployment environment.
- Restrict key access by role.
- Maintain key rotation workflows and key version identifiers.
- Never log keys or HMAC key material.
- When verification fails, never fall back to trying arbitrary keys or bypassing checks.

HMAC authenticates data among parties sharing a secret. It does not let public recipients verify without access to the shared secret key.

## 11. Digital Signatures for Origin Verification

If data is created by one party and distributed to multiple consumers, digital signatures may fit better than HMAC. The publisher signs with a private key; recipients verify using a public key.

A signature normally covers the content digest or raw bytes under the chosen signature algorithm. Metadata such as algorithm ID, key ID, version, and context should also be bound into the signed data.

Digital signatures are useful for:

- Data bundles published to multiple systems.
- Backups transferred across organizations.
- Config files or manifests needing issuer verification.
- Long-lived archived artifacts verified later.

Digital signatures do not encrypt content. Anyone able to read the file can read the payload unless a separate encryption layer is applied. Signatures also do not replace version, length, and structural checks prior to use.

## 12. Checksum Scope: Per-Record, Per-Block, or Whole-File

Checksum granularity impacts error detection and recovery cost.

| Scope | Advantages | Limitations |
|---|---|---|
| Per-record | Pinpoints faulty record; independent reads | Adds per-record trailer overhead |
| Per-block | Fits large data; region-level read or recovery | Requires managing block index and boundaries |
| Whole-file | Simple verification for complete artifacts | Usually requires reading entire file; cannot pinpoint fault location |
| Multi-block manifest | Verifies block list and versions | Manifest itself must be protected and updated consistently |

### Per-Record Checksums

Suit logs or files with many independent records. When one record fails, the application can identify its exact sequence or offset.

### Per-Block Checksums

Suit large files, multi-part backups, or positionally accessed data. Each block can carry its own index, length, and checksum.

If a block is moved to another position, a payload-only checksum will not catch block swapping. When block position or identity matters, include block index, object ID, or generation in the protected region.

### Whole-File Checksums

Suit verifying a backup file after copying. However, they cannot show which block failed. If partial recovery is needed, combine block checksums with a whole-file digest.

### Merkle Trees

For huge datasets, a Merkle tree aggregates block hashes into a single root hash. Given a trusted root hash, any single block can be verified using a proof of sibling hashes without reading the whole file.

Merkle trees suit chunked storage, partial syncing, or verifying content from untrusted hosts without downloading everything. The root hash still must be protected by a signature, HMAC, or trusted channel if defending against intentional tampering.

## 13. Handling Checksum Mismatches

When a checksum mismatches, never continue using the payload as valid.

A proper handling workflow includes:

1. Stop parsing or publishing the current record.
2. Log file path, offset, record sequence, and algorithm version.
3. Distinguish checksum mismatch from truncated data or I/O errors.
4. Transition the record or file to an error/quarantine state per policy.
5. Attempt recovery from verified backups or prior generations.
6. In append-only logs, determine whether the error sits at an uncommitted tail or mid-log.
7. Never automatically recompute and overwrite a new checksum over existing bytes, as that legitimizes corrupted data.

### Never Recompute Checksums to Bypass Errors

When a checksum fails, recomputing and overwriting the trailer does not restore original content. It merely creates a matching checksum for whatever corrupted bytes happen to sit there.

Compute a new checksum only when content is reconstructed from a trusted source or produced by a validated update operation.

### Distinguish Checksum Errors from Business Errors

A valid checksum with a negative balance, duplicate ID, or illegal state is still business-invalid data. Conversely, a business-valid payload with a bad checksum must still be rejected until verified or recovered.

## 14. Integrity During Updates and Atomic Writes

Checksums detect altered data; they do not make writes atomic.

A safe file update workflow might be:

1. Build new header and payload bytes.
2. Compute checksum over the defined byte range.
3. Write header, payload, and checksum to a temporary file.
4. Read back or verify the temporary file if strict assurance is needed.
5. Call `FileChannel.force(true)` per durability requirements.
6. Publish the new file via `ATOMIC_MOVE` if supported by the filesystem.
7. At startup, verify the checksum before using the file.

If the process crashes while writing the temporary file, the active main file remains intact under the publish protocol. If a newly published file has an invalid checksum, transition to recovery; never assume new content is valid solely because rename succeeded.

In append-only logs, trailing record checksums catch partially written final records. Trim an incomplete tail only when format and commit rules permit. A checksum failure mid-log is a serious integrity fault, never a normal EOF.

## 15. Changing Algorithms and Format Migration

Checksum algorithms or coverage rules may evolve over time. For example, version 1 may use CRC32C while version 2 requires HMAC-SHA-256.

Do not swap algorithms and read all records the new way without metadata. Store:

- Format version.
- Checksum algorithm ID.
- Checksum width.
- Byte order if stored numerically.
- Coverage rules.
- Key ID or key version when using HMAC.
- Rules for handling legacy data.

### Migration Workflow

1. Specify old and new formats.
2. Implement a reader able to verify each version under its matching algorithm.
3. Validate old records before converting.
4. Encode bytes in the new format and compute the new checksum/MAC.
5. Write to a new generation or temporary file.
6. Verify all migrated data.
7. Publish the new version safely.
8. Retain backups and rollback capability until restore has been tested.

With HMAC, manage key versions. During key rotation, readers may retain older keys during transition windows to verify existing data, while writers sign only with the active key per policy. Do not keep retired keys indefinitely if security policy requires revocation.

## 16. Testing Checksum Algorithms and Coverage

Checksum tests must validate both algorithm behavior and layout design.

### Standard Test Vectors

For CRC32C, the ASCII byte sequence `123456789` has the standard CRC32C value `0xE3069283`. This is a useful test vector to catch wrong algorithm selection, input byte issues, or implementation bugs.

For SHA-256, use published standard test vectors. Do not test merely that computing twice on the same input yields equal results; a deterministic but broken implementation passes that check.

### Test Matrix

| Test Category | Scenario | Expected Result |
|---|---|---|
| Test vector | CRC32C of `123456789` | `0xE3069283` |
| Empty data | 0-byte payload | Matches algorithm and layout spec |
| Bit flip | Flip one bit in payload | Verification fails |
| Header corruption | Alter version, length, or sequence | Checksum fails after safe header read |
| Trailer corruption | Alter one checksum byte | Verification fails |
| Truncation | Drop one byte from header, payload, or trailer | Reports incomplete record |
| Wrong length | Length exceeds limit | Rejected before allocation |
| Wrong algorithm | Read record with wrong version's algorithm | Fails verification |
| Byte order | Write big-endian, read little-endian | Test catches convention mismatch |
| Chunk boundaries | Same data split across varying chunk sizes | Final checksum matches |
| Record swap | Swap two records/blocks carrying identifiers | Detected when ID/sequence is in protected scope |
| HMAC wrong key | Verify with a different key | MAC invalid |
| HMAC tampering | Modify payload while keeping old tag | Verification fails |
| Key rotation | Read legacy key-version record and write with current key | Reader picks matching key via metadata |
| Restore | Restore a verified backup | Digest/checksum and validation pass |

### Chunk-Boundary Testing

When computing checksums via streaming, test identical data split across 1-byte, 7-byte, 8192-byte, and random chunk sizes. The final result must remain identical as long as byte order is unchanged.

### Testing Faults at Every Boundary

Create a record and truncate it sequentially:

- Mid-magic.
- Mid-version or mid-flags.
- Mid-length.
- Mid-payload.
- Mid-checksum trailer.

The reader must distinguish clean EOF prior to a new record from truncated bytes after a record has begun.

## 17. Checksum Implementation Sequence

When adding checksums to a file format, follow this sequence:

1. Identify fault scope: accidental corruption vs. intentional tampering.
2. Select CRC32C, SHA-256, HMAC, or digital signatures based on the threat model.
3. Define byte serialization and byte order.
4. Specify exact header, metadata, and payload coverage.
5. Specify checksum/tag position, width, and byte order.
6. Enforce length limits before allocating or reading large blocks.
7. Stream checksums for large blocks.
8. Verify bytes before deserializing or publishing state.
9. Combine checksums with atomic writes, journals, and recovery.
10. Record algorithm ID, format version, and key version in metadata.
11. Write test vectors, bit-flip, truncation, wrong-key, and chunk-boundary tests.
12. Practice backup/restore to verify operational procedures.

## Design Checklist

Before deploying checksums, confirm:

- Is the goal detecting accidental faults or authenticating against tampering?
- Does the chosen algorithm fit the threat model?
- Which header fields, length, sequence, ID, and payload bytes are covered?
- Is the checksum trailer excluded from its own calculation?
- Are byte order and serialization explicitly specified?
- Is length bounded before memory allocation?
- Does the reader read the full record before verifying?
- Is the payload verified before deserialization or state mutation?
- Are CRCs/hashes never confused with HMACs or digital signatures?
- Are HMAC/private keys managed separately from data?
- Are algorithm ID, format version, and key version persisted?
- Are checksum mismatch handling and quarantine procedures defined?
- Is a truncated trailing record distinguished from mid-file checksum corruption?
- Are standard test vectors and boundary truncation tests present?
- Are backups checksummed and restore-tested?

## Conclusion

Checksums are an integral part of data format design, not an ad hoc field tacked onto the end of a file. Reliable fault detection requires specifying covered bytes, serialization, algorithm, byte order, and failure handling.

CRC32C fits detecting accidental corruption in records or blocks. SHA-256 produces cryptographic digests, though it does not authenticate origin if digests can be modified alongside data. When tamper resistance is required, use HMAC or digital signatures with securely managed keys.

Even after a checksum passes, applications must still check structure and business rules. Combining checksums with complete reads, size limits, atomic writes, journals, backups, and restore testing protects durable data throughout the application lifecycle.
