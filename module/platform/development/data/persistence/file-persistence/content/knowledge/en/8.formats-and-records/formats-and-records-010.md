# Detecting Partially Written Records and Unused Data Regions

In a file-based data store, not every byte in a file belongs to a valid record. An application can terminate mid-write, leaving an incomplete header or payload. A file can also contain deleted slots, reserved regions, gaps left during file extension, or unused pages. Reading every byte as if it were valid data can return bogus records, corrupt indexes, or overwrite live data.

Record format design must therefore answer two questions: how to determine whether a record was completely written, and how to separate active data regions from free regions eligible for reuse. In Java, these rules can be built atop `Path`, `Files`, `FileChannel`, and `ByteBuffer`, combining headers, lengths, checksums, sequence numbers, commit markers, bitmaps, or free lists.

This lesson explains how to detect incomplete records, distinguish an incomplete trailing write from mid-file corruption, and manage unused regions consistently during updates and recovery.

## 1. Why Can a File Contain Incomplete Data?

Writing a record typically involves multiple steps: writing header, writing payload, writing checksum, and updating confirmation metadata. If the process terminates, power fails, or storage fails mid-sequence, the file may hold only part of a record.

For example, a record format with length and payload:

~~~text
+----------------+---------------------------+
| Length: 4 byte | Payload: N byte           |
+----------------+---------------------------+
~~~

Suppose the header declares a 100-byte payload, but the process wrote only 42 bytes before stopping. The file has a syntactically valid header, yet lacks 100 payload bytes. The reader must recognize the incomplete record and stop at the previous valid boundary.

Common causes include:

- Process killed mid-write.
- Power loss or OS crash.
- Storage error or out-of-disk condition.
- Multiple separate I/O calls to write header and payload.
- Uncoordinated concurrent writes by multiple processes.
- Interrupted maintenance or compaction tasks.

Closing a stream or channel releases resources, but does not merge a multi-part write sequence into an atomic transaction. For critical data, the format must identify complete records and define startup recovery.

## 2. Designing an Inspectable Record Frame

A sequential record should carry enough structure for readers to determine boundaries, bound sizes, and verify integrity. Example:

~~~text
+----------+----------+------------+------------------+----------+------------+
| Magic    | Length   | Sequence   | Payload          | CRC32C   | Commit     |
| 4 byte   | 4 byte   | 8 byte     | N byte           | 4 byte   | 4 byte     |
+----------+----------+------------+------------------+----------+------------+
~~~

Role of each field:

| Field | Role |
|---|---|
| Magic | Identifies frame type and detects boundary misalignment |
| Length | Specifies payload byte count; must have a max bound |
| Sequence | Identifies record order or version |
| Payload | Business content |
| CRC32C | Detects many byte corruptions across header and payload |
| Commit marker | Additional indicator that the write reached publication |

Real formats must specify which bytes the checksum covers, byte order, frame version, magic value, and commit marker value. Readers must never trust length before checking that it is non-negative, within configured limits, and does not overflow frame size math.

CRC32C detects accidental faults, not intentional tampering. If data can be modified maliciously, use a MAC or digital signature with protected keys. A commit marker also does not turn the entire record into an atomic hardware write; it is one part of a detection and recovery protocol.

## 3. What Constitutes a Complete Record?

A record is valid only when every condition defined by the format holds. For the frame above, a reader can check in order:

1. Enough bytes exist to read the full fixed header.
2. Magic matches and version is supported.
3. Length lies within permitted bounds.
4. Total frame size calculation does not overflow.
5. Full payload, checksum, and commit marker fit within file bounds.
6. Checksum matches protected bytes.
7. Commit marker matches the specified constant.
8. Sequence number and business constraints satisfy store invariants.

Never rely on a single signal. Having enough bytes does not prove correctness; a valid checksum does not prove publication; a valid commit marker with a corrupted header does not form a valid record.

For fixed-size records, frame size is known up front. For variable-length records, read and validate length before allocating buffers or calculating end positions.

## 4. Distinguishing Incomplete Tails from Mid-File Corruption

When scanning a file sequentially, two very different situations arise:

- **Incomplete tail:** the reader hits a truncated header at EOF, or a valid header declares a frame extending past remaining bytes. This may result from an interrupted append.
- **Mid-file error:** the reader encounters invalid magic, length, checksum, or marker at an offset with more data following behind it. This indicates corruption, misaligned overwrites, or format errors.

Never automatically truncate a file at an arbitrary error offset. If the error lies mid-file, truncating there deletes valid records behind it. Even a checksum failure on a full-length trailing frame does not guarantee it was merely an interrupted write; the cause could be media corruption or software bugs.

A cautious policy:

| Situation | Initial Classification | Action |
|---|---|---|
| Too few bytes for final header | Incomplete tail | Record last valid end offset; handle per recovery policy |
| Final header valid but payload/trailer short | Incomplete tail | Do not apply record; consider truncating after locking and verifying |
| Full header but invalid magic or length | Format corruption or misaligned frame | Halt, preserve evidence, and investigate |
| Full frame but checksum mismatch | Invalid data | Do not silently skip; recover from journal/backup or specialized procedure |
| Wrong commit marker on final frame | Unconfirmed or corrupted record | Inspect commit protocol; do not assume deletion without evidence |
| Mid-file checksum mismatch | Severe data corruption | Halt scan and recover per policy |

Readers should return explicit statuses such as `COMPLETE`, `INCOMPLETE_TAIL`, or `CORRUPT_RECORD` instead of a bare boolean. That lets the recovery layer decide which actions are permitted.

## 5. Scanning Records and Tracking the Last Valid Offset

At startup, an application can scan a journal from a verified checkpoint or the start of the file. Each time a frame passes all checks, the reader updates the last valid offset and last sequence number. If the tail is incomplete, the application knows which region may require handling.

~~~text
Offset 0
  |
  v
+-----------+-----------+-----------+------------------+
| Valid     | Record 1  | Record 2  | Partial Record 3 |
| Header    | Valid     | Valid     | missing payload  |
+-----------+-----------+-----------+------------------+
                         ^
                         |
                  validEnd: boundary
                  after Record 2
~~~

General algorithm:

1. Capture file size when starting the scan, coordinating locks or snapshots so writers do not mutate the scanned region.
2. Start at a known valid offset, typically from a verified header or checkpoint.
3. Read the frame header; if EOF occurs mid-header at the tail, mark incomplete tail.
4. Validate magic, version, length, and size limits before allocating payload.
5. Compute frame size using overflow-checked arithmetic.
6. If the frame exceeds the captured file size, mark incomplete tail.
7. Read remaining bytes and verify checksum and commit marker.
8. Update `validEnd` and last sequence only when the frame passes all checks.
9. If an error occurs inside a frame fully contained within the file, classify as data corruption requiring investigation; never skip past it automatically.

Example length bounds check before computing frame end:

~~~java
static final int HEADER_BYTES = 16;
static final int TRAILER_BYTES = 8;
static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

static long frameEnd(long offset, int payloadLength) throws IOException {
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Invalid payload length");
    }

    try {
        long frameBytes = Math.addExact(
                Math.addExact((long) HEADER_BYTES, payloadLength),
                TRAILER_BYTES);
        return Math.addExact(offset, frameBytes);
    } catch (ArithmeticException e) {
        throw new IOException("Frame size overflow", e);
    }
}
~~~

This function computes only the frame boundary after reading the header. It does not validate checksum, marker, or payload content. Those checks must complete before admitting the record to business state.

## 6. Writing Records with a Commit Protocol

One way to structure an append log writes the body first, syncs, and then writes a trailing publication marker. General order:

1. Write header, sequence, and payload.
2. Write checksum over protected bytes.
3. Call `force(true)` to request syncing the body and necessary metadata.
4. Write the commit marker at the end of the frame.
5. Call `force(true)` again per durability requirements.
6. Report the record committed to the caller only after completion.

Flow:

~~~text
Write header + payload + checksum
              |
              v
          force(true)
              |
              v
        Write commit marker
              |
              v
          force(true)
              |
              v
        Publish record
~~~

Syncing the body before the marker helps prevent readers from seeing a durably synced marker ahead of the data it confirms. However, `FileChannel.force` does not guarantee absolute protection against every hardware, controller, firmware, or filesystem failure. A multi-byte marker is also not guaranteed to be written atomically across all hardware.

The commit marker must be checked alongside checksum, length, and sequence. If the marker is wrong, the record is not applied. If the marker is right but the checksum fails, the record remains invalid.

Example writing body then syncing before writing the marker:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(
        FileChannel channel, ByteBuffer source, long position)
        throws IOException {
    long offset = position;
    while (source.hasRemaining()) {
        int written = channel.write(source, offset);
        if (written <= 0) {
            throw new IOException("File write made no progress");
        }
        offset = Math.addExact(offset, written);
    }
}

static void appendFrame(
        FileChannel channel,
        ByteBuffer body,
        int commitMarker) throws IOException {
    long start = channel.size();
    int bodyLength = body.remaining();
    writeFully(channel, body, start);
    channel.force(true);

    ByteBuffer marker = ByteBuffer.allocate(Integer.BYTES);
    marker.putInt(commitMarker);
    marker.flip();
    writeFully(channel, marker, Math.addExact(start, bodyLength));
    channel.force(true);
}
~~~

This skeleton illustrates operation ordering, not a complete format. The caller must ensure `body` holds valid header, payload, and checksum, `bodyLength` is the remaining byte count before the marker, the marker lands at the right offset, and all writers share the same locking protocol. Verify marker offsets never overlap or leave unintended gaps.

When sharing a channel, obtaining `channel.size()`, writing the body, and writing the marker must lie within one locked region so two writers never choose the same end-of-file offset. A single dedicated writer is typically easier to manage.

## 7. Recovering an Incomplete Tail

After scanning, if the tail is confirmed to be an incomplete append, the application may:

- Leave the file intact and ignore the tail on read, if the format supports appending at a new segment or offset.
- Truncate the tail back to `validEnd` after acquiring an exclusive lock and confirming checkpoints and backups.
- Quarantine the trailing fragment for diagnostics and rebuild a clean journal from the valid prefix.

If choosing truncation:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

static void truncateIncompleteTail(
        FileChannel channel, long validEnd) throws IOException {
    if (validEnd < 0 || validEnd > channel.size()) {
        throw new IOException("Invalid recovery offset");
    }

    channel.truncate(validEnd);
    channel.force(true);
}
~~~

Call this only after confirming the tail is genuinely incomplete, holding locks against concurrent writers, and complying with evidence retention policies. Truncating shortens the file only; it cannot excise arbitrary regions mid-file.

Never truncate merely because a reader hits a checksum error. If a trailing frame has full byte length yet fails checksum, investigate the root cause and cross-check backups or journals. If the fault sits mid-file, truncating destroys valid trailing records.

## 8. What Are Unused Data Regions?

Unused regions are byte ranges or slots that currently hold no active business record. They appear in several models:

- Empty slots in a fixed-size record file.
- Deleted slots retained for reuse.
- Gaps between variable-length records after deletions.
- Spare pages reserved for updates or copy-on-write.
- Sparse holes created when extending or writing past EOF.
- Padding/reserved bytes in headers or records saved for future versions.

Not all zero-filled regions are empty slots. Zero can be valid data in IDs, counts, payloads, or checksums. Nor is every free region safe to overwrite; it might still be referenced by an index or active transaction.

Applications must maintain explicit metadata describing region state: bitmaps, free lists, slot statuses, generations, high-water marks, or page headers. Never infer state solely from raw zero bytes.

## 9. Empty Slots, Tombstones, and Free Lists

For fixed-size records, a clean design divides the file into equal-sized slots, each with a status field:

| Status | Meaning |
|---|---|
| `FREE` | Slot is available for a new record |
| `ACTIVE` | Slot contains a live record |
| `DELETED` | Record is logically deleted, awaiting reuse or compaction |
| `RESERVED` | Slot is reserved for special use or held by an active process |

A **tombstone** marks a record logically deleted. Tombstones inform readers and indexes that the record is no longer active, while deferring compaction or slot reuse. Never delete a record from an index before the deletion status is durably recorded per the store's protocol.

A **free list** tracks reusable slots. On deletion, the application marks the slot `DELETED`; after confirming durability and updating indexes consistently, the slot enters the free list. On insertion, the application pops a slot, writes the new record, and sets its status to `ACTIVE`.

A free list can live in the header, in a separate metadata file, or in dedicated slots within the data file. Either way, coordinate updates between slots and the free list. Crashing after marking a slot `FREE` but before removing old index references creates inconsistency.

Options to maintain consistency:

- Write a journal describing slot and free-list changes before applying them.
- Store bitmaps/free lists with checksums and generations, publishing new versions via atomic replacement.
- Support rebuilding the free list by scanning all slot statuses after a crash.
- Use a single writer and locking when allocating or freeing slots.

## 10. Bitmaps and High-Water Marks

A bitmap uses one bit per slot to track whether each slot is active or free—for instance, bit `1` for `ACTIVE` and bit `0` for `FREE`:

~~~text
Slot:    0 1 2 3 4 5 6 7
Bitmap:  1 1 0 1 0 0 1 0
         | |   |     |
         in use

Free slots: 2, 4, 5, 7
~~~

Bitmaps are more compact than free lists for many slots, though finding a free bit can slow down if scanning from the beginning. A search hint cursor or hierarchical bitmap speeds lookups. Bitmaps must carry size, version, and checksum or validation metadata.

A **high-water mark** is the highest offset or slot index the file has reached. In fixed-slot files, it separates logically allocated space from space beyond the active frontier. When an interior slot is freed, the high-water mark does not automatically shrink; that slot can be reused via the bitmap or free list.

The high-water mark is not the same as file size. A file can contain preallocated tail space beyond the high-water mark, or be logically extended without valid records at every offset. The header must specify whether the high-water mark counts bytes, slots, or sequences.

## 11. Sparse Holes and File Size

Some filesystems support sparse files: writing at an offset far past EOF can represent unwritten interior gaps as holes rather than allocating physical disk blocks for the entire span. Reading a hole normally returns zero bytes per filesystem semantics.

This creates an important distinction:

- **Logical file size:** the size reported by APIs like `Files.size`.
- **Physical allocation:** actual disk blocks allocated by the filesystem.
- **Unused record slots:** regions defined by the application format as holding no active record.

These three concepts are not equivalent. A file can have a large logical size while occupying few physical blocks due to sparse holes. A region of zero bytes could be a hole, an empty slot, or valid application data.

Java NIO offers no portable API to query exact sparse hole regions or punch holes across every filesystem. Physical preallocation also varies by provider and platform. Writing one byte at the end offset expands logical size without guaranteeing physical disk space is reserved across the gap.

Therefore, never treat `Files.size` as physical disk consumption, and never treat zero bytes as sole proof that a region is unused.

## 12. Reserved Bytes and Padding

Binary formats often leave unused bytes in headers or records for future extensibility. For example, a current header may use 20 bytes inside a 32-byte region, leaving 12 bytes reserved.

Document clear rules:

- Current readers may require reserved bytes to be zero, or ignore them per format specification.
- Writers must write deterministic values across all reserved bytes so stale bytes from reused slots do not leak.
- Future versions can assign meanings to reserved bytes, but must increment version and define compatibility rules.
- Never let old readers interpret new bytes arbitrarily if doing so could corrupt business state.

Alignment padding must also have explicit sizes and rules. Never let file offsets depend on how a compiler or JVM lays out an in-memory object; file formats must serialize explicitly.

## 13. Reusing Free Regions Safely

Before writing a new record into a free slot, ensure the slot is genuinely free and holds no active references. A typical workflow:

1. Lock allocation metadata and the slot region per shared protocol.
2. Verify the slot status is `FREE` with the expected generation.
3. Write the full new record, including status, ID, version, payload, and checksum; zero/fill padding and reserved bytes per rules.
4. Sync data per durability requirements.
5. Update the bitmap or free list to mark the slot `ACTIVE`.
6. Journal or publish updated metadata via a recoverable workflow.
7. Release the lock once state is consistent.

The exact ordering between writing the slot and updating the bitmap depends on the recovery protocol. Crashing after writing the slot but before updating the bitmap leaves new data in a slot marked `FREE`. Crashing after marking `ACTIVE` before finishing the write exposes an incomplete slot to readers. Journals, generations, or alternating metadata pages help detect and recover intermediate states.

Never overwrite only the payload while leaving old status, length, or checksum fields intact. A reused slot must be rewritten completely under the current format so leftover bytes from prior records cannot be misinterpreted.

## 14. Deleting Data and Free-Space Security

Marking a slot `DELETED` removes data logically only. Old bytes remain in the file until overwritten or compacted. For sensitive data, define an explicit policy:

- Should content be overwritten with neutral bytes before reuse?
- Should data be encrypted so key destruction prevents recovery?
- Do backups, snapshots, journals, and external replicas follow the same deletion policy?
- Who has permission to read freed regions?

Writing zeros over a region does not guarantee secure erasure on SSDs, wear-leveling drives, copy-on-write filesystems, or snapshots. Copies may persist elsewhere. When secure erasure is required, use storage-level mechanisms verified under security policy; never claim a Java overwrite pass guarantees physical erasure.

Even without special security mandates, rewriting an entire slot on reuse prevents leaking prior records via uninitialized reserved or payload fields.

## 15. Compaction to Reclaim Unused Space

In files with variable-length records, deleting records leaves gaps between live data. Free lists enable reusing gaps, yet files can still fragment and indexes grow complex.

Compaction builds a new file containing only active records while rebuilding indexes and allocation metadata:

~~~text
Before compaction:
+------+--------+------+--------+------+
| Live | Tomb.  | Live | Free   | Live |
+------+--------+------+--------+------+

After compaction:
+------+-------+------+
| Live | Live  | Live |
+------+-------+------+
       |
       +--> new index points to new offsets
~~~

A safe workflow typically includes:

1. Capture or lock a consistent snapshot of source data.
2. Iterate records, verify checksums, and copy only valid `ACTIVE` records.
3. Write the new file along with its new index and version/generation metadata.
4. Force the new file contents, read back to verify, and confirm expected records.
5. Publish the new file using recoverable replacement or a manifest/pointer update.
6. Delete the old file only after the new version is published and backup/retention rules allow.

If the application accepts concurrent writes during compaction, journal new mutations or pause writers during the final cutover. Otherwise, records written after the snapshot will be lost upon switching to the new file.

## 16. Testing Incomplete Records and Unused Regions

A test suite should deliberately construct intermediate states:

- Truncate files mid-header, mid-payload, mid-checksum, and mid-commit marker.
- Construct frames with negative, out-of-bounds, or size-overflowing lengths.
- Corrupt magic, sequence, checksum, or marker in both the final record and mid-file.
- Verify readers accept only complete records prior to a corrupted tail.
- Verify mid-file errors are never automatically truncated as incomplete tails.
- Create `FREE`, `ACTIVE`, `DELETED`, and `RESERVED` slots; confirm readers handle each properly.
- Corrupt bitmaps, free lists, or generation metadata; verify rebuild or recovery.
- Reuse slots holding prior payloads and verify all fields are overwritten.
- Simulate crashes between slot write, free-list update, and metadata publication.
- Run compaction concurrently with readers/writers under the designed protocol.
- Check logical size, `FileStore` usable space, and actual behavior on the deployment filesystem.

Crash tests should run on environments representative of real filesystems. Throwing simulated `IOException` in unit tests does not reproduce OS write reordering, device caches, or power-loss behavior.

## 17. Application Startup Handling Flow

A file-backed store can execute this startup sequence:

1. Acquire the recovery lock to prevent concurrent modification of journals or metadata.
2. Read the header; verify magic, version, size, and checksums.
3. Load verified checkpoints or allocation metadata.
4. Scan records since the checkpoint, checking lengths, boundaries, checksums, commit markers, and sequences.
5. Record `validEnd`, last sequence, and slot/free-list states.
6. If only an incomplete tail exists, apply policy to retain, quarantine, or truncate once preconditions pass.
7. If mid-file errors or inconsistent metadata appear, halt startup in safe mode and invoke specialized recovery.
8. Verify indexes and free lists; rebuild from valid records if permitted by design.
9. Open write services only after data and metadata are consistent.

Refusing writes until state is verified prevents turning a recoverable error into larger data loss.

## Conclusion

Detecting partially written records relies on frame structure, bounded lengths, checksums, sequences, and commit markers. A short trailing record can indicate an interrupted append; mid-file faults or full-length frames with invalid checksums indicate corruption requiring separate investigation. Unused regions must be managed via slot statuses, tombstones, bitmaps, free lists, or equivalent metadata—never inferred merely from zero bytes or file sizes. Combining commit protocols, locks, recovery, slot reuse, and compaction enables Java applications to maintain clean record boundaries and safeguard data across interrupted writes.
