# Mapping Business Keys to Files, Segments, and Byte Offsets

When data is stored across multiple files or segments, an application needs a way to find the right record without scanning the entire data store. An **index** solves this by mapping a business key, such as `customerId`, `orderId`, or `documentKey`, to the physical location containing the record.

A physical location typically consists of three parts: **segment ID**, **byte offset**, and **record length**. The segment ID identifies the file or segment; the offset tells which byte in the file the record starts at; the length defines the byte range to read. The index can additionally store generation, version, checksum, or status to detect stale pointers and invalid data.

In Java, this lookup combines `Path`, `FileChannel`, positional I/O, clearly framed record formats, and an appropriate index structure. This lesson focuses on designing stable mappings, reading exact bytes, maintaining consistency between segments and indexes, and detecting stale or corrupted indexes.

Examples use `record` and `String.formatted()`, suitable for Java 16 and later. `CRC32C` has been available since Java 9.

## 1. Why Map Business Keys to Physical Locations?

Suppose a data store holds millions of orders. If every lookup for `orderId = "ORD-2026-0042"` had to open and scan every file, lookup time would grow with total data size. Instead, an index stores the location of each key:

```text
orders/
  segments/
    segment-000041.dat
    segment-000042.dat
    segment-000043.dat
  index/
    orders.idx
```

An illustrative entry:

```json
{
  "businessKey": "ORD-2026-0042",
  "segmentId": 42,
  "offset": 8192,
  "recordLength": 276,
  "generation": 7
}
```

On lookup, the application:

1. Normalizes the business key according to defined rules.
2. Finds the corresponding entry in the index.
3. Determines the right segment file from `segmentId`.
4. Opens the segment and reads `recordLength` bytes starting at `offset`.
5. Parses the framing and verifies the key inside the record, version, and checksum.
6. Returns the payload if the record is valid.

The index is a fast path to the data. It does not replace verifying the record at the target location.

## 2. Separating Business Keys from Physical Locations

A business key represents the logical identity of data. A physical location describes where the data currently sits on disk. These two concepts must be kept separate:

| Component | Example | Lifecycle |
|---|---|---|
| Business key | `customer-9182`, `order-0042` | Typically stable throughout the entity's lifecycle |
| Segment ID | `42` | Stable until the segment is retired and replaced |
| Byte offset | `8192` | Valid only within the exact segment and generation |
| Record length | `276` bytes | Describes the record size at that location |
| Generation/version | `7` | Increments when the record or storage layout is replaced |

Do not use an offset as an entity ID. During compaction or rewrite, the same record may move from segment 42, offset 8192 to segment 57, offset 120. The business key remains unchanged; the index is updated to point to the new location.

At a minimum, an index entry should identify:

- The full key or sufficient data to verify the key.
- Segment ID or segment key.
- Offset in bytes.
- Record length or a way to determine the end boundary.
- Version/generation if the store supports updates, compaction, or snapshots.

Depending on the format, it may also store checksum, record type, flags, entity version, and commit timestamp. Avoid placing arbitrary externally supplied paths into the index; store a segment ID and construct the path from a trusted root directory.

## 3. Defining Offsets Precisely

An offset is the number of bytes from the start of the file, starting at 0. It is not the character count, line number, record number, or position in a Java string.

Example:

```text
Segment 42

byte 0                                                     byte 8192
  |                                                            |
  v                                                            v
  +----------------+----------------+--------------------------+
  | Record A       | Record B       | Record C                 |
  +----------------+----------------+--------------------------+
  offset 0         offset 120       offset 8192
```

If text data contains multi-byte UTF-8 characters, `String.length()` does not tell how many bytes were written. Offsets must be computed from actual encoded bytes. For binary records, offsets must follow the published byte layout, including header, key, payload, checksum, and padding if any.

Specify clearly:

- Does the offset point to the first byte of the header or the first byte of the payload?
- Does the entry length include the header and checksum, or only the payload?
- Is the offset measured from the start of the segment or from the start of an inner data region?
- Does the segment have a global header; if so, is that header included in offsets?
- What is the byte order of integers in the record?

In this lesson's examples, `offset` always points to the first byte of the record header in the segment; `recordLength` covers the entire header, key, payload, and checksum. A single contract ensures writers, readers, index builders, and recovery calculate positions identically.

## 4. Choosing a Segment Structure

There are several ways to organize data:

| Model | Storage Layout | When Suitable |
|---|---|---|
| One file per entity | Filename derived from key | Small entity counts needing direct access |
| One large file with sequential records | Each record has header and length | High append rates, reducing file counts |
| Multiple segments | Splits records into files with distinct IDs | Needed for rotation, backup, compaction, and file size limits |
| Hash-sharded by key | Keys partitioned into segment groups or index shards | Needed for data partitioning and narrower lookup scope |

With append-only segments, writers append new records to the end of the current segment. When a segment reaches its size limit, the application seals it and creates a new segment. The index maps each key to the segment containing the current version of the record.

Example naming convention:

```java
import java.nio.file.Path;

static Path segmentPath(Path segmentRoot, long segmentId) {
    if (segmentId < 0) {
        throw new IllegalArgumentException("segmentId must be non-negative");
    }
    return segmentRoot.resolve("segment-%06d.dat".formatted(segmentId));
}
```

Filenames are built from validated integers rather than concatenating path strings taken from an index or request. This reduces path traversal risk and keeps all segments within the configured root.

If segment counts are very large, directories can be subdivided by prefix or shard, such as `segments/00/segment-000042.dat`. The rule mapping segment IDs to directories must be deterministic and used uniformly by writers, readers, backup, and recovery.

## 5. Designing Record Framing

An index can read at an offset accurately only if records have a deterministic format. A variable-length record needs framing so readers know how long the header is, how long the key is, and where the payload ends.

Example simple binary format using big-endian byte order:

| Field | Size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Identifies the record type |
| Format version | 2 bytes | Layout version |
| Flags | 2 bytes | Record status or type |
| Key length | 4 bytes | UTF-8 byte length of the key |
| Payload length | 4 bytes | Byte length of the payload |
| Key bytes | Variable | Encoded business key |
| Payload bytes | Variable | Record content |
| CRC32C | 4 bytes | Accidental error check over header and body |

The fixed header in this example is 16 bytes. Total record length is:

\[
L = 16 + K + P + 4
\]

Where `K` is key length and `P` is payload length, both in bytes. Record writers must check bounds before allocating buffers or writing data.

CRC32C detects accidental byte corruption. To protect against intentional tampering, use a MAC or digital signature; checksums are not a security authentication mechanism.

## 6. Normalizing Business Keys Before Indexing

An index works properly only when writers and readers produce the same key representation. For instance, if keys are case-insensitive, `Customer-A` and `customer-a` must be normalized into the same key per business rules.

Decisions to specify explicitly:

- Is it case-sensitive?
- Is leading/trailing whitespace trimmed?
- Is Unicode normalized to NFC/NFKC?
- Are diacritics or equivalent characters distinguished?
- Which locale is used for case-folding rules?
- Is key byte encoding UTF-8 or another format?
- Does the key have a maximum byte length?

Simple normalization example:

```java
import java.text.Normalizer;
import java.util.Locale;

static String canonicalCustomerKey(String input) {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("Customer key is required");
    }
    String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
    return normalized.trim().toLowerCase(Locale.ROOT);
}
```

Do not arbitrarily apply `trim()` or `toLowerCase()` if business rules distinguish those values. For example, order codes may be case-sensitive; identifiers issued by an external system may require preserving exact bytes. Canonicalization is part of the schema, not an arbitrary utility convenience.

Never use `String.hashCode()` as a unique key. Hashes can collide; hash indexes must handle collisions by storing or verifying the full key.

## 7. Structure of an Index Entry

A logical entry can be represented as follows:

```java
record IndexEntry(
        String businessKey,
        long segmentId,
        long offset,
        long recordLength,
        long generation) {

    IndexEntry {
        if (businessKey == null || businessKey.isEmpty()) {
            throw new IllegalArgumentException("businessKey is required");
        }
        if (segmentId < 0 || offset < 0 || recordLength <= 0 || generation < 0) {
            throw new IllegalArgumentException("Invalid physical location");
        }
        Math.addExact(offset, recordLength);
    }
}
```

Indexes can be organized as:

- Hash index: fast average key lookup, suited for exact lookups.
- B-tree or sorted index: supports range queries and ordered key traversal.
- Sparse index: stores a subset of milestone keys/offsets to shrink index size; readers locate the nearest milestone and scan a slice of the segment.
- Sharded index: partitions the key space to reduce update scope and contention.

No single structure is optimal for every workload. If only exact-key lookups are needed, a hash index usually fits. If range, prefix, or ordered queries are required, an ordered structure is more suitable.

## 8. Hash Partitioning and Collisions

With multiple index shards, a shard can be selected based on the hash of the canonical key:

```java
static int shardFor(String canonicalKey, int shardCount) {
    if (shardCount <= 0) {
        throw new IllegalArgumentException("shardCount must be positive");
    }
    return Math.floorMod(canonicalKey.hashCode(), shardCount);
}
```

This is only a sharding example within a fixed configuration version. If `shardCount` changes, most keys may move to different shards. That requires migration or versioned consistent hashing; you cannot change the shard count and read the index under the new rule while data still sits under the old layout.

A hash is not an identity. Once a bucket is found, compare the full canonical key to handle collisions. Even when using a stronger hash like SHA-256 as a compact key, still retain the full key or have a collision verification mechanism as required for correctness.

## 9. Reading Records with Positional I/O

`FileChannel.read(buffer, position)` reads from the specified offset without modifying the channel's shared position. This helps when multiple readers access different records in the same segment. However, positional I/O does not make a record consistent if a writer modifies those bytes concurrently; immutable segments or locks/leases are still required.

Full read helper:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(
        FileChannel channel,
        ByteBuffer destination,
        long position) throws IOException {
    if (position < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Unexpected end of segment");
        }
        if (count == 0) {
            throw new IOException("Positional read made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

Do not assume a single `read` fills the buffer. Reaching EOF before filling all bytes indicates a truncated record or an invalid index pointer. Zero progress is treated as an error to avoid infinite loops.

## 10. Validating Offsets and Bounds Before Allocation

An index can be corrupted, stale, or tampered with. Never allocate memory based on a length read from an index or file header before validating bounds.

Basic conditions:

- `segmentId`, `offset`, and `recordLength` must be non-negative; length must be greater than 0.
- `offset + recordLength` must not overflow.
- The end offset must not exceed `FileChannel.size()`.
- Record length must not exceed the configured limit.
- Key length and payload length must not exceed their individual limits.
- Summing header + key + payload + checksum must use checked arithmetic.
- Total size must convert to `int` via `Math.toIntExact()` before allocating a `ByteBuffer`.

Example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;

static int checkedRecordLength(
        long offset,
        long recordLength,
        long fileSize,
        int maxRecordBytes) throws IOException {
    if (offset < 0 || recordLength <= 0 || fileSize < 0 || maxRecordBytes <= 0) {
        throw new IllegalArgumentException("Invalid index bounds");
    }

    long end = Math.addExact(offset, recordLength);
    if (recordLength > maxRecordBytes || end > fileSize) {
        throw new IOException("Index entry is outside the segment bounds");
    }
    return Math.toIntExact(recordLength);
}
```

Never use ordinary `offset + recordLength` addition if values come from untrusted data. Overflow can bypass bounds checks. `Math.addExact()` throws `ArithmeticException` when the sum cannot be represented as a `long`; callers should translate it into an appropriate format or index error.

## 11. Example: Reading a Record and Verifying the Key

The following example uses the 16-byte header layout described above. The index entry points to the start of the header and includes the total record length. The reader checks segment bounds, magic, version, key/payload lengths, full key, and CRC32C before returning the payload.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class SegmentReader {
    private static final int MAGIC = 0x46505231;
    private static final short FORMAT_VERSION = 1;
    private static final int HEADER_BYTES = 16;
    private static final int CRC_BYTES = 4;
    private static final int MAX_KEY_BYTES = 4096;
    private static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    private static final int MAX_RECORD_BYTES =
        HEADER_BYTES + MAX_KEY_BYTES + MAX_PAYLOAD_BYTES + CRC_BYTES;

    static byte[] readPayload(
            Path segmentPath,
            IndexEntry entry) throws IOException {
        try (FileChannel channel = FileChannel.open(
                segmentPath, StandardOpenOption.READ)) {
            long fileSize = channel.size();
            int expectedLength = checkedRecordLength(
                entry.offset(), entry.recordLength(), fileSize, MAX_RECORD_BYTES);

            ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);
            readFullyAt(channel, header, entry.offset());
            header.flip();

            byte[] headerBytes = new byte[HEADER_BYTES];
            header.asReadOnlyBuffer().get(headerBytes);

            int magic = header.getInt();
            short version = header.getShort();
            short flags = header.getShort();
            int keyLength = header.getInt();
            int payloadLength = header.getInt();

            if (magic != MAGIC || version != FORMAT_VERSION) {
                throw new IOException("Unknown segment record format");
            }
            if (flags != 0) {
                throw new IOException("Unsupported record flags");
            }
            if (keyLength <= 0 || keyLength > MAX_KEY_BYTES
                    || payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
                throw new IOException("Invalid key or payload length");
            }

            long calculatedLength = Math.addExact(
                Math.addExact((long) HEADER_BYTES, keyLength),
                Math.addExact((long) payloadLength, CRC_BYTES));
            if (calculatedLength != expectedLength) {
                throw new IOException("Index length does not match record header");
            }

            int bodyAndCrcLength = Math.toIntExact(
                Math.addExact((long) keyLength + payloadLength, CRC_BYTES));
            ByteBuffer bodyAndCrc = ByteBuffer.allocate(bodyAndCrcLength);
            long bodyOffset = Math.addExact(entry.offset(), HEADER_BYTES);
            readFullyAt(channel, bodyAndCrc, bodyOffset);

            byte[] body = bodyAndCrc.array();
            int dataLength = Math.addExact(keyLength, payloadLength);
            int storedCrc = ByteBuffer.wrap(body, dataLength, CRC_BYTES)
                .order(ByteOrder.BIG_ENDIAN)
                .getInt();

            CRC32C crc = new CRC32C();
            crc.update(headerBytes, 0, headerBytes.length);
            crc.update(body, 0, dataLength);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("Record checksum mismatch");
            }

            String storedKey = decodeUtf8Strict(Arrays.copyOfRange(
                body, 0, keyLength));
            if (!storedKey.equals(entry.businessKey())) {
                throw new IOException("Index key does not match record key");
            }

            return Arrays.copyOfRange(body, keyLength, dataLength);
        } catch (ArithmeticException overflow) {
            throw new IOException("Record offset or length overflow", overflow);
        }
    }

    private static String decodeUtf8Strict(byte[] bytes) throws IOException {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new IOException("Invalid UTF-8 key in segment", invalidUtf8);
        }
    }

    private static int checkedRecordLength(
            long offset,
            long length,
            long fileSize,
            int maximum) throws IOException {
        if (offset < 0 || length <= 0 || length > maximum) {
            throw new IOException("Invalid index location");
        }
        long end = Math.addExact(offset, length);
        if (end > fileSize) {
            throw new EOFException("Index entry exceeds segment size");
        }
        return Math.toIntExact(length);
    }

    private static void readFullyAt(
            FileChannel channel,
            ByteBuffer destination,
            long position) throws IOException {
        while (destination.hasRemaining()) {
            int count = channel.read(destination, position);
            if (count < 0) {
                throw new EOFException("Truncated segment record");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            position = Math.addExact(position, count);
        }
    }
}
```

This is an illustrative codec and pointer check; in a real project, constants, record types, and helpers should reside in a shared format module used across writers, readers, and recovery. `checkedRecordLength` returns an `int` to demonstrate safe narrowing; the caller uses the validated entry length to allocate the body buffer.

## 12. Validating Segment IDs and Constructing Safe Paths

Do not read `segmentPath` directly from an index entry if the index could be corrupted or come from an untrusted source. A value such as `../../outside/file` could trick a reader into opening a file outside the data store.

Instead, store an integer segment ID or an ID with a restricted grammar:

```java
import java.nio.file.Path;

static Path resolveSegment(Path trustedRoot, long segmentId) {
    if (segmentId < 0) {
        throw new IllegalArgumentException("Invalid segment id");
    }
    Path root = trustedRoot.toAbsolutePath().normalize();
    Path resolved = root.resolve("segment-%06d.dat".formatted(segmentId))
        .normalize();
    if (!resolved.startsWith(root)) {
        throw new IllegalArgumentException("Segment path escaped storage root");
    }
    return resolved;
}
```

`startsWith` checks path-component relationships after normalization, not string prefix matching. In environments with symbolic links or directories modifiable by other actors, permission controls and real path/file identity checks are also needed per the application's security model.

## 13. Maintaining the Index When Appending Records

With append-only segments, update ordering is critical. Segments store records; the index points to those records' locations. A simple protocol:

1. Acquire an exclusive lock for the writer or shard.
2. Determine the current offset from the segment size.
3. Encode the record and compute its total byte length.
4. Append all bytes to the segment.
5. Call `force(true)` on the segment if the record must be durable before the index publishes it.
6. Update the index entry pointing to the segment, offset, and length.
7. Force/publish the index according to the index storage protocol.
8. Update any cache and release the lock.

If a crash occurs after step 5 but before step 6, the segment has the new record while the index does not yet point to it. That record can be recovered via index replay/rebuild. If the index is published before the segment record is durable, the index may point to nonexistent or truncated bytes after a crash.

Therefore, if the index can be rebuilt from segments, segments should be the authoritative source of truth and the index the derived structure. When stronger multi-file transaction semantics are required, use a journal/manifest or a generation-based commit protocol.

## 14. Example: Appending a Record and Capturing the Offset

The offset must be obtained and the record appended under the same writer lock. If multiple writers call `channel.size()` concurrently and then write, both may receive the same offset or interleave appends depending on channel open mode and provider.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record AppendedLocation(long offset, long length) {}

static AppendedLocation appendBytes(
        Path segment,
        byte[] encodedRecord) throws IOException {
    try (FileChannel channel = FileChannel.open(
            segment,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.READ)) {
        long offset = channel.size();
        ByteBuffer source = ByteBuffer.wrap(encodedRecord);
        long position = offset;

        while (source.hasRemaining()) {
            int count = channel.write(source, position);
            if (count == 0) {
                throw new IOException("Append made no progress");
            }
            position = Math.addExact(position, count);
        }

        channel.force(true);
        return new AppendedLocation(offset, encodedRecord.length);
    }
}
```

The function above assumes the caller already holds a shared exclusive lock across writers and that `encodedRecord` has been validated. It uses positional writes to control the offset; it does not provide exclusivity by itself. Without a lock, two callers could select the same offset before either completes.

Do not rely solely on `StandardOpenOption.APPEND` to produce index offsets in a multi-writer environment. Append mode delegates write positioning to the provider, but the application still needs a protocol to obtain exact offsets and ensure records are neither interleaved nor mis-indexed.

## 15. Index Updates and Crash Handling

Segments and indexes are usually separate files, so no single atomic move turns both into an atomic transaction. Define the state after every crash point:

| Crash Point | Segment | Index | Recovery |
|---|---|---|---|
| Before append | No new record | Unchanged | Use current index |
| Mid-append | May have incomplete tail record | Unchanged | Scan tail, verify framing/checksum, and truncate incomplete portion if protocol allows |
| After append/force, before index update | New record complete | Missing entry | Replay segment and add missing entry |
| Mid-write of temporary index | Segment has record | Old primary index; temp index may be incomplete | Discard temp index, rebuild or retry |
| After index publish | Segment and index requested to commit in order | Entry points to record | Verify generation/checksum on startup |
| Index points to invalid record | Missing record, bad CRC, or past EOF | Dangling entry | Mark index corrupted and rebuild from authoritative source |

If the index is stored in a separate file, you can use safe replace for the index: write the new index generation to a temp file, force, validate, and atomically move to the active name. A manifest can record segment and index generations so recovery knows they belong to the same snapshot.

## 16. Updating and Deleting Business Keys

When an entity is updated, the index usually needs to point to the newest record. In an append-only design, modifying the old record in place is unnecessary; writers append a new version and replace the index entry for that key.

When deleting an entity, a tombstone or delete record is needed so replay knows the key was removed. If you only delete the entry from the index while the old record remains in a segment, rebuilding the index from segments could resurrect the entity. A tombstone must carry a sequence/version to establish ordering relative to prior records.

A version-selection rule:

- Each key has a monotonically increasing entity version.
- The index points only to the latest committed version.
- Replay applies records in sequence/transaction order.
- A tombstone has a higher version than the deleted version.
- Old records are reclaimed only when snapshots, backups, and readers no longer need them.

With multiple writers, version checks must occur under a lock or equivalent commit protocol to prevent two writers from issuing the same entity version.

## 17. Segment Rotation and Index Entries

When the current segment reaches its size limit, a writer can:

1. Stop appending to the current segment under an exclusive lock.
2. Force and close the segment.
3. Record metadata indicating the segment is sealed.
4. Allocate a new segment ID and switch the writer to it.
5. Continue appending records to the new segment.

Index entries for older records still point to old segments. Readers can open both sealed and active segments. Sealed segments should be immutable so readers do not encounter content changes while reading.

If segment IDs were reused, old entries could point to the wrong file. Therefore, segment IDs should be unique across the store or paired with a generation/UUID to distinguish creations.

## 18. Compaction and Record Relocation

Compaction gathers live records from multiple segments into new segments, removing old versions and expired tombstones. Because offsets change, the index must be rebuilt or updated for the new generation.

A safe procedure can:

1. Capture the index generation and input segment list.
2. Write live records into new segments.
3. Build a new index generation pointing to the new offsets.
4. Force the new segments and temporary index.
5. Validate every new entry by reading back the record, comparing keys, and verifying checksums.
6. Publish the new manifest/generation as the cutover point.
7. Wait until readers/backups no longer use the old generation.
8. Delete old segments once retention and leases allow.

Never delete old segments right after writing a new index in memory. Readers may still hold old entries or open file handles. Use immutable generations, leases, or grace periods to determine when reclamation is safe.

## 19. Stale Indexes, Dangling Pointers, and Rebuilds

An index entry can be wrong in several ways:

- Segment ID does not exist.
- Negative offset or offset past file size.
- Record length too large or overflows when added.
- Header lacks valid magic/version.
- Key inside the record does not match the index key.
- Checksum mismatch.
- Entry points to an old version while a newer record has committed.
- Entry points to a segment deleted by compaction.

When an error is detected, never return a payload as if the lookup succeeded. Depending on severity, the application can:

- Return a corruption error to the caller and record key/segment/offset.
- Mark the index shard as needing rebuild.
- Fall back to reading from the authoritative source if available.
- Scan segments by sequence and checksum to rebuild the index.
- Quarantine the corrupted segment for investigation rather than automatically deleting original data.

If segments are the authoritative source, rebuild the index by scanning valid records in commit order and keeping the latest version of each key. If segments lack clear sequences or tombstones, determining the right version may be ambiguous; log formats must contain sufficient metadata for recovery.

## 20. Lookup Performance and Index Costs

Indexes avoid scanning entire segments, yet the index itself incurs memory, I/O, and update costs:

| Lookup Method | Typical Cost | Considerations |
|---|---|---|
| Sequential scan | Scales with total bytes/records | Simple, fits small stores or rebuilds |
| In-RAM hash index | Near O(1) average lookup | Consumes RAM; requires loading/rebuilding and persistence |
| On-disk hash index | Low random I/O if well designed | Bucket splits, overflow, and collisions |
| B-tree/sorted index | O(log n) and range scan | Page updates, split/merge, complex recovery |
| Sparse index | Less metadata | Must scan a slice after locating milestone |
| Sharded index | Reduces contention and per-shard footprint | Key distribution, migration, and shard management |

Measure read amplification (bytes read to retrieve one payload), write amplification (extra bytes written to update indexes), and cache hit ratio. An overly large index can slow cold starts; an overly sparse index can force lookups to scan many records.

## 21. Testing Key-to-Segment/Offset Mapping

Tests should cover both lookup outcomes and pointer validity:

| Scenario | Expected Outcome |
|---|---|
| Valid key and accurate entry | Reads exact payload |
| Two keys with hash collision | Compares full key, returns exact record |
| Key with multi-byte Unicode | Offset and length calculated in bytes, reads back exact key |
| Negative offset or zero length | Rejects entry |
| Offset + length overflow | Reports index/format corruption |
| End offset exceeds file size | Reports EOF or dangling pointer |
| Wrong header magic/version | Rejects record |
| Key in record differs from index key | Marks index inconsistent |
| Invalid CRC32C | Reports corruption, does not return payload |
| Missing segment | Reports dangling pointer or triggers rebuild |
| Crash after append before index | Recovery adds entry from committed record |
| Incomplete temporary index | Preserves old primary index, rebuilds or retries |
| Compaction in progress | Readers continue using valid generation |
| Tombstone newer than old record | Lookup returns deleted status |
| Forged segment ID with path traversal | Cannot open files outside storage root |

Consider property-based tests generating random keys, payloads, record lengths, and offsets within limits; encoding then decoding must yield identical keys/payloads. Add fuzz tests for header lengths and untrusted index entries to confirm no oversized allocations or arithmetic overflows occur.

## 22. Observing and Operating Indexes

Monitor these metrics:

- Index entry count and segment record count.
- Lookup hit/miss ratio and fallback scan count.
- Dangling pointers, checksum mismatches, and key mismatches.
- Index size per shard and startup load duration.
- Old records, tombstones, and reclaimable bytes.
- Rebuild/compaction duration and I/O volume.
- Current generation of segments, indexes, and manifest.
- Reader retries caused by retired generations.

Error logs should contain masked or hashed keys per security policy, segment ID, offset, record length, generation, and transaction ID. Never log sensitive payloads in diagnostic logs.

A verify/dry-run mode can scan the index, read the record at each pointer, and report errors without altering data. Before running an actual rebuild or compaction, retain a recoverable snapshot/backup and record the source generation.

## 23. Index Design and Review Checklist

- Are business key canonicalization rules defined and versioned?
- Does the index store segment ID, byte offset, and record length under an explicit contract?
- Does offset point to the header or payload; which fields are included in record length?
- Do records carry magic, version, length, key, and checksum?
- Are key/payload/record bounds enforced prior to allocation?
- Do all offset/end/length calculations use checked arithmetic?
- Do readers use positional I/O and handle partial reads/EOF?
- Do readers verify that the key inside the record matches the index key?
- Are segment IDs converted into safe paths inside a trusted root?
- Do writers force segments before publishing index entries?
- Do indexes and segments have generations/manifests or a recovery protocol?
- Do tombstones and entity versions prevent deleted records from resurrecting on rebuild?
- Does compaction wait until readers/backups finish with old generations before deleting segments?
- Are collisions, Unicode, corruption, overflow, crashes, and multi-writer concurrency tested?
- Are there metrics for stale pointers, rebuilds, and read amplification?

## Conclusion

Mapping business keys to segments and byte offsets creates a direct lookup path without scanning the entire store. To keep mappings reliable, separate keys from physical locations, define offsets in bytes and explicit record framing, store segment ID/offset/length/generation in the index, and verify keys and checksums on read. Writers must commit records in segments before publishing index entries; recovery must handle records that were appended but not yet indexed. When compaction moves records, publish a new index generation and delete old segments only after readers no longer use them. An index is a derived structure requiring validation and rebuild capability, not standalone proof that data at a location is always valid.
