# Simulating a Partially Written Trailing Record and Recovering Valid Data

In a file store backed by an append-only log, a process can stop mid-write while appending a record. The file may then contain several complete records at the start and a trailing record with only a header or partial payload. If the application treats the entire file as corrupt, previously committed data loses availability. If it skips bad bytes and arbitrarily resumes scanning, it may misinterpret payload bytes as a new record and corrupt sequences or business state.

This lab simulates a WAL containing two valid records and a third partially written record. Learners scan the file by framing and checksum, identify the last byte guaranteed valid, preserve the original file intact as evidence, build a recovery generation containing only the valid portion, re-verify that generation, and only then publish it. This workflow discards only a trailing portion lacking the declared length of bytes; a complete record with a bad checksum, bad sequence, or bad schema must be classified as corruption and halt for investigation.

This lesson belongs to the DATA_PERSISTENCE_FILE_PERSISTENCE module: designing durable file persistence in Java using `Path`, `Files`, record formats, and directory organization. The lab integrates append, `writeFully`, `force`, checksums, recovery, atomic publication, backups, idempotency, and crash testing into a repeatable process.

After this lesson, learners can:

- Describe the failure mode when a process stops mid-record append.
- Design frames with magic, sequence, type, length, and checksums.
- Distinguish a truncated tail from corruption inside a complete frame.
- Scan a WAL and determine `lastGoodOffset`.
- Recover complete records without modifying the original file.
- Build and verify a recovery generation in staging.
- Publish a new generation via a manifest/commit point.
- Handle transactions with unknown outcomes and retry using idempotency keys.
- Write fault-injection tests for multiple crash points.
- Verify post-recovery data using checksums and business invariants.

## 1. Practice Scenario

A profile store application uses a journal file. Every change is appended as a record. The writer writes the full frame, calls `force(true)`, and then acknowledges request success.

A fault-injection harness stops the writer at `AFTER_PARTIAL_PAYLOAD` of record sequence 103, before writing the frame CRC, calling `force`, or sending ACK. The file retains:

- A valid journal header.
- Complete record 101 with a valid checksum.
- Complete record 102 with a valid checksum.
- Prefix of record 103 declaring a 512-byte payload.
- Only 173 payload bytes written for record 103; no checksum yet.
- EOF immediately after those 173 bytes.

The objective is to recover a journal containing records 101 and 102, preserve the original file with the partial tail for investigation, and ensure record 103 is not treated as committed.

## 2. Storage Model

The store directory can be organized as:

    store/
      CURRENT
      generations/
        journal-000041.wal
        journal-000042.wal
      quarantine/
      staging/
      backup/

`CURRENT` points to the active manifest/generation. During recovery, build a new generation in `staging`, verify it, and publish by updating the manifest or pointer. Never modify the original generation file in place.

In a small lab, a single WAL file suffices for simulation. In a real system, checkpoints, segment rotation, manifests, and backup chains must be factored into the recovery point.

## 3. Journal Commit Rules

Explicitly define when a record is considered committed:

1. The writer holds exclusive append authority.
2. The writer writes the full prefix, payload, and checksum.
3. The writer calls `FileChannel.force(true)` per the durability contract.
4. Only after `force` succeeds does the application ACK the request.

If the process dies between writing and forcing, the record may be incomplete or non-durable. If `force` completed but the process died before sending ACK, the record may have committed even though the client received no response. Thus payloads need a stable `operationId` so retries do not create duplicate transactions.

A frame with complete bytes and a valid checksum is a replay candidate under this format, yet bytes on disk alone do not prove the original writer called `force` or sent ACK. If recovery chooses to replay that frame, the new recovery generation will `force` and publish that change; the operation can become committed even though the caller never received an ACK. Hence recovery must retain operation IDs for reconciliation and deduplicating retries.

## 4. File Header Format

The lab uses a fixed 16-byte header, with all integers in `BIG_ENDIAN`:

| Field | Size | Rule |
| --- | ---: | --- |
| Magic | 4 bytes | ASCII `FLOG` |
| Major version | 2 bytes | Unsigned 16-bit |
| Minor version | 2 bytes | Unsigned 16-bit |
| Header length | 4 bytes | Signed 32-bit, equal to 16 |
| Header CRC32C | 4 bytes | CRC of the first 12 bytes |

The decoder must verify magic, version, header length, and CRC before scanning frames. A missing header or bad header checksum is a file-header error; never interpret it as an empty journal.

## 5. Record Frame Format

Each frame consists of a 24-byte prefix, payload, and 4-byte CRC32C:

| Field | Size | Rule |
| --- | ---: | --- |
| Frame magic | 4 bytes | ASCII `FRM1` |
| Sequence | 8 bytes | Positive signed 64-bit, contiguous |
| Type | 1 byte | Record type code |
| Flags | 1 byte | Defined bits only |
| Reserved | 2 bytes | Must be 0 in this version |
| Payload length | 4 bytes | Non-negative signed 32-bit |
| Prefix CRC32C | 4 bytes | CRC of the first 20 bytes of prefix |
| Payload | N bytes | Record data |
| Frame CRC32C | 4 bytes | CRC of the entire 24-byte prefix and payload |

Total frame size is `24 + payloadLength + 4`. The prefix CRC lets us validate header fields—especially payload length—before trusting them. The frame CRC checks the entire prefix plus payload. Neither CRC field covers itself.

## 6. Payload Example

A `PUT_PROFILE` record may contain:

- `operationId`: 16-byte UUID.
- `profileIdLength`: unsigned 16-bit.
- `profileId`: UTF-8, schema-bounded.
- `valueLength`: non-negative signed 32-bit.
- `value`: bounded UTF-8 or binary payload.

A `DELETE_PROFILE` record may contain only the operation ID and profile ID. Record type determines the payload codec. Never read class names from files to instantiate objects via reflection.

## 7. Input Bounds

Example bounds for the lab:

    static final int HEADER_BYTES = 16;
    static final int PREFIX_BYTES = 24;
    static final int CRC_BYTES = 4;
    static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    static final long MAX_FILE_BYTES = 4L * 1024 * 1024 * 1024;
    static final long MAX_RECORDS = 50_000_000L;

These bounds are illustrative configuration only. Production systems must size them per workload and memory budget. Check lengths before allocating or reading payloads. Use `Math.addExact()` to detect overflow when computing frame lengths.

## 8. Why Keep the Original File Intact?

The original file is forensic evidence showing the exact byte where the writer stopped. Truncating in place as soon as a tail is detected can:

- Destroy evidence of the partial payload.
- Prevent comparison against backups.
- Prevent subsequent recovery runs from verifying the original decision.
- Cause further damage if the tail diagnosis was mistaken.

The lab workflow never modifies the source file. It creates a recovery copy containing bytes from the start of the file up to `lastGoodOffset`, then validates and publishes that copy as a new generation.

## 9. Preparing Safe Writer Appends

Only one writer may append at a time. Coordinate via:

- In-JVM locking to serialize threads.
- `FileLock` or a lock service to coordinate processes.
- Writer epoch/fencing tokens when failover exists.
- Sequences allocated under the same writer coordinator.

Never delete a lock file to release a lock. All writers must obey the same protocol and verify fencing tokens at commit boundaries.

## 10. Writing All Bytes Before Force

`FileChannel.write()` may write fewer bytes than remain in the buffer. Writers must loop until the buffer drains:

    static void writeFully(
            FileChannel channel,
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

After writing prefix, payload, and CRC, the writer calls `force(true)`. If `write`, `force`, or `close` fails, never return a success ACK. Errors on `close` may surface late and must be preserved in the exception chain.

## 11. Appending a Frame

Append sequence:

1. Validate model and payload.
2. Encode payload within bounds.
3. Allocate the next sequence under the writer lock.
4. Build prefix with sequence/type/flags/length.
5. Compute prefix CRC32C over the first 20 prefix bytes.
6. Compute frame CRC32C over the 24-byte prefix plus payload.
7. Write full prefix, payload, and frame CRC.
8. `force` the channel per durability contract.
9. Emit audit/metrics and ACK the request.

Even if a channel is opened at append position, writer coordination is still required. Never let multiple processes read `size()` and write independently without locking/fencing.

## 12. Fault Injection for the Final Record

Create a test writer capable of stopping after a configured byte count:

    enum StopPoint {
        AFTER_PREFIX,
        AFTER_PARTIAL_PAYLOAD,
        BEFORE_CRC,
        AFTER_FULL_FRAME_BEFORE_FORCE,
        AFTER_FORCE_BEFORE_ACK
    }

The test writer accepts `stopAfterBytes` or a callback hook. Do not use `Runtime.halt()` in routine unit tests when a channel wrapper can simulate it; real process crashes should live in dedicated integration tests.

For the primary scenario, write records 101 and 102 completely, then write record 103's prefix plus the first 173 payload bytes and close/terminate the process.

## 13. Pre-Recovery Fixture

Example inventory:

| Component | Offset | Actual Bytes | Status |
| --- | ---: | ---: | --- |
| Header | 0 | 16 | Valid |
| Frame 101 | 16 | 24 + 80 + 4 = 108 | Valid |
| Frame 102 | 124 | 24 + 120 + 4 = 148 | Valid |
| Prefix 103 | 272 | 24 | Valid, prefix CRC valid |
| Payload 103 | 296 | 173 | Short of 512 |
| Frame CRC 103 | 808 expected | 0 | Not written |

The actual file is 469 bytes: `16 + 108 + 148 + 24 + 173`. Frame 103 requires 540 bytes total, yet only 197 bytes exist from offset 272 to EOF.

`lastGoodOffset` must be `272`, the start of frame 103. The recovery copy keeps the header and the first two frames.

## 14. Distinguishing an Incomplete Tail from Corruption

This is the most critical rule:

| Condition at Next Boundary | Classification | Action |
| --- | --- | --- |
| EOF before 24-byte prefix completes | Trailing prefix unverified due to insufficient bytes for CRC | Do not auto-truncate; requires independent proof append did not commit |
| Full prefix bytes but prefix CRC invalid | Corruption/format error | Halt, preserve evidence |
| Valid prefix, payload/frame CRC missing per length | Partially written trailing frame | Discard only when proven sequence was not ACKed/committed; if `UNKNOWN`, `NEEDS_REVIEW` |
| Prefix CRC valid but magic/type/flags invalid | Corruption/format error | Halt, preserve evidence |
| Negative or out-of-bounds length | Corruption/invalid input | Halt, do not auto-truncate |
| Invalid sequence | Corruption/log gap | Halt, investigate |
| Full frame bytes but CRC invalid | Integrity failure | Halt, do not auto-truncate |
| Payload passes CRC but fails schema | Schema/data error | Halt, do not auto-truncate |

Missing payload/trailer bytes after a full prefix with a valid prefix CRC constitute only an incomplete-tail candidate, not automatic permission to discard. Before recovering, cross-check commit receipts, the last-acknowledged sequence, or a durable operation journal to prove that sequence was never ACKed/committed. If the sequence was ACKed, or its commit state remains `UNKNOWN`, keep the source intact and transition to `NEEDS_REVIEW`/backup recovery; never lose an acknowledged write. If the trailing prefix is shorter than 24 bytes, the scanner cannot verify length or sequence and must likewise default to `NEEDS_REVIEW`. Discard a tail only when independent evidence proves the append never committed, the source is fenced, and no other writer exists. A complete frame with a bad checksum may be bit rot or mid-file damage; never silently discard it.

## 15. Scan Algorithm

The scanner proceeds in order:

1. Verify the file header.
2. Initialize offset after header and expected sequence.
3. If remaining bytes are less than prefix size, return `PARTIAL_PREFIX_UNVERIFIED`; allow recovery only with independent proof that the append did not commit.
4. Read the 24-byte prefix, verify prefix CRC, then validate magic/type/flags/length/sequence.
5. Compute frame length via checked addition.
6. If EOF occurs before full frame length, record `INCOMPLETE_TAIL_CANDIDATE`; permit tail removal only after reconciling against receipts/last-acknowledged sequence to prove the record was never ACKed/committed.
7. If enough bytes exist, stream-compute CRC and compare with stored CRC.
8. Validate payload schema/invariants.
9. Update `lastGoodOffset` only once all checks pass.
10. Repeat until EOF or error.

The scanner never modifies the file and never skips a bad frame to look for subsequent frames.

## 16. Reading Exact Bytes at an Offset

Read with explicit offsets so the scanner never depends on channel position:

    static boolean readFullyAt(
            FileChannel channel,
            ByteBuffer target,
            long startOffset) throws IOException {

        long position = startOffset;
        int zeroProgress = 0;
        while (target.hasRemaining()) {
            int count = channel.read(target, position);
            if (count < 0) {
                return false;
            }
            if (count == 0) {
                if (++zeroProgress > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
            } else {
                position += count;
                zeroProgress = 0;
            }
        }
        return true;
    }

The method returns `false` if EOF arrives before filling the buffer. On a frozen source snapshot, an unexpected EOF in a region supposedly containing full bytes must be recorded as an I/O error or external source mutation, never guessed away.

## 17. Scanning Prefixes and Checking Lengths

Pseudocode:

    long offset = HEADER_BYTES;
    long lastGoodOffset = HEADER_BYTES;
    long expectedSequence = firstSequence;

    while (offset < fileSize) {
        long remaining = fileSize - offset;
        if (remaining < PREFIX_BYTES) {
            return partialPrefixUnverified(lastGoodOffset, offset, fileSize);
        }

        byte[] rawPrefix = readPrefixAt(channel, offset);
        verifyPrefixCrc(rawPrefix);
        FramePrefix prefix = decodePrefix(rawPrefix);
        validateMagicTypeFlagsAndSequence(prefix, expectedSequence);

        long frameBytes = Math.addExact(
            (long) PREFIX_BYTES + CRC_BYTES,
            (long) prefix.payloadLength()
        );

        if (remaining < frameBytes) {
            return incompleteTail(lastGoodOffset, offset, fileSize);
        }

        verifyPayloadAndCrc(channel, offset, prefix, rawPrefix);
        validatePayloadSchema(channel, offset, prefix);

        offset = Math.addExact(offset, frameBytes);
        lastGoodOffset = offset;
        expectedSequence = Math.addExact(expectedSequence, 1L);
    }

    return cleanEnd(lastGoodOffset);

`readPrefixAt`, `decodePrefix`, `verifyPayloadAndCrc`, and the result types are application helpers. The key invariant is updating `lastGoodOffset` only after the entire frame passes every check.

## 18. Streaming CRC Calculation

Prefix CRC covers the first 20 bytes of the prefix. Verify it before parsing lengths:

    static void verifyPrefixCrc(byte[] prefix) throws IOException {
        if (prefix.length != PREFIX_BYTES) {
            throw new IOException("Invalid prefix length");
        }
        CRC32C crc = new CRC32C();
        crc.update(prefix, 0, 20);

        int stored = ByteBuffer.wrap(prefix, 20, 4)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();
        if ((int) crc.getValue() != stored) {
            throw new IOException("WAL_PREFIX_CHECKSUM_MISMATCH");
        }
    }

Prefix CRC covers the first 20 prefix bytes. Once prefix CRC passes, the frame CRC covers the entire 24-byte prefix plus payload. There is no need to load the entire payload into RAM:

    CRC32C crc = new CRC32C();
    crc.update(rawPrefix, 0, rawPrefix.length);

    long payloadOffset = frameOffset + PREFIX_BYTES;
    long remaining = payloadLength;
    ByteBuffer chunk = ByteBuffer.allocate(64 * 1024);

    while (remaining > 0) {
        int wanted = (int) Math.min(chunk.capacity(), remaining);
        chunk.clear();
        chunk.limit(wanted);
        if (!readFullyAt(channel, chunk, payloadOffset)) {
            throw new EOFException("Payload is truncated");
        }
        chunk.flip();
        crc.update(chunk);
        payloadOffset += wanted;
        remaining -= wanted;
    }

`CRC32C.update(ByteBuffer)` was added in JDK 9. If the module supports older runtimes, use a tested compatible CRC32C implementation; never swap algorithms while keeping the same format identifier.

After the payload, read the 4-byte `BIG_ENDIAN` CRC and compare against `(int) crc.getValue()`. Proceed to schema validation only if they match.

## 19. Handling Sequences and Payload Schemas

In the sample WAL, sequences must advance contiguously:

    nextSequence = previousSequence + 1

Use `Math.addExact()` to detect overflow when incrementing sequence. If a protocol permits sequence gaps, explicitly define which record types produce valid gaps and how recovery proves no log entries were lost.

Payload validation must verify:

- Record type has a codec.
- Each field's length is within bounds.
- Valid UTF-8 if UTF-8 is used.
- Operation ID and record ID match format rules.
- No trailing bytes outside the schema.
- Business invariants of the record hold.

A passing checksum proves only that bytes did not change relative to that checksum; it does not prove the payload is business-valid.

## 20. Scan Results and lastGoodOffset

The scan result should capture:

- Store ID and generation ID.
- File size at scan time.
- Header version.
- Valid record count.
- First/last valid sequences.
- `lastGoodOffset`.
- Tail byte count.
- Status `CLEAN` or `INCOMPLETE_TAIL`.
- Corruption/error code if any.

Do not use a single `valid` boolean. You must distinguish a cleanly terminated file from one with a partial tail and from one with corruption.

## 21. When Must Tails Not Be Auto-Truncated?

Never auto-truncate when:

- The header is invalid or missing.
- The trailing prefix is shorter than 24 bytes and lacks independent evidence proving the append did not commit.
- The trailing frame is incomplete yet the sequence was ACKed or commit state remains `UNKNOWN`.
- The prefix is complete but magic/type/flags are invalid.
- Length exceeds bounds or causes overflow.
- Sequences are non-contiguous.
- Full frame bytes exist but the checksum is wrong.
- Payload schema/invariants fail.
- An I/O read error occurs or the source changes mid-scan.
- It is unknown which generation the file belongs to.

In such cases, preserve the source, mark `QUARANTINED`/`NEEDS_REVIEW`, and recover from backup or an approved recovery protocol. Never search for the next magic bytes and skip invalid bytes, as that can hide lost records.

## 22. Creating the Recovery Copy

When scanning returns `INCOMPLETE_TAIL_CANDIDATE` or `PARTIAL_PREFIX_UNVERIFIED`, all preceding frames are valid, and independent evidence proves the tail sequence was never ACKed/committed:

1. Keep the source read-only.
2. Create a new file using `CREATE_NEW` in `staging`.
3. Copy the exact byte range `[0, lastGoodOffset)`.
4. `force` the destination file.
5. Close the channel.
6. Re-scan the recovery copy.
7. Verify the recovery copy ends cleanly with matching sequences.

Never truncate the source in place in this lab. The recovery copy must receive a new generation ID and record provenance linking to the source generation.

## 23. Copying the Valid Prefix in Chunks

Example helper to copy a prefix:

    static void copyPrefix(
            FileChannel source,
            FileChannel target,
            long validLength) throws IOException {

        long position = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

        while (position < validLength) {
            int wanted = (int) Math.min(
                buffer.capacity(), validLength - position
            );
            buffer.clear();
            buffer.limit(wanted);

            if (!readFullyAt(source, buffer, position)) {
                throw new EOFException("Source shorter than scan result");
            }
            buffer.flip();
            writeFully(target, buffer);
            position += wanted;
        }
        target.force(true);
    }

`writeFully` must handle short writes and bounded zero-progress. `validLength` comes from the scan result of the same source snapshot; never recompute it by pattern scanning bytes.

## 24. Revalidating the Recovery Copy

After copying, run an independent scanner over the new file:

- Header valid.
- No incomplete tail.
- Record count equals pre-recovery scanned record count.
- Last sequence equals the last valid sequence of the source.
- File size equals `lastGoodOffset` exactly.
- Both CRC and payload schema pass.
- Business invariants hold.

Expected fixture verification:

| Check | Source | Recovery Copy |
| --- | --- | --- |
| Header | Valid | Valid |
| Record 101 | Valid | Valid |
| Record 102 | Valid | Valid |
| Record 103 | Incomplete tail | Absent |
| EOF | Mid-frame 103 | Exact boundary |
| Last sequence | 102 | 102 |

Never publish if the recovery copy still has a tail, a checksum mismatch, or a sequence error.

## 25. Publishing the Recovery Generation

Once the recovery copy is verified:

1. Assign a non-colliding new generation name.
2. Write a temporary manifest referencing that generation.
3. Record source generation, source digest, `lastGoodOffset`, last sequence, record count, and discarded byte count in the manifest.
4. `force` the generation and temporary manifest.
5. Publish manifest/`CURRENT` via the atomic commit protocol.
6. Sync directory metadata if supported and required by the platform contract.
7. Only after the commit point is the new generation considered active.

Never delete the source or quarantined files. Keep the source for backups, audit, and investigation per retention policy.

## 26. Meaning of Discarded Bytes

In the fixture, discarded bytes are the entirety of frame 103 from offset 272 to EOF, comprising the prefix, partial payload, and nonexistent frame CRC. Do not keep the 173 payload bytes as a separate record because the payload is incomplete and lacks a complete checksum.

Explicitly record:

- `discardedStartOffset = 272`
- `discardedBytes = sourceSize - 272`
- `lastGoodSequence = 102`
- `incompleteSequence = 103`

Never destroy the evidence; discarding simply means the recovery generation excludes the tail from active state.

## 27. Complete Trailing Record with Invalid Checksum

This case differs from the fixture:

- Complete prefix with valid prefix CRC.
- Full payload length present.
- CRC field present.
- Recomputed CRC mismatches.

Never treat this automatically as an incomplete tail. It could be bit rot, hardware failure, memory corruption, or a torn write with full length but bad contents. Keep the source, report an integrity failure, and invoke controlled backup/repair protocols.

Only an explicitly specified, evidenced, and approved policy may handle a trailing checksum mismatch differently. The lab default is to halt.

## 28. Complete Trailing Record with Valid Checksum and Unclear ACK

A process can die after writing the full frame CRC but before `force`, or after `force(true)` but before sending ACK. If a complete frame with a valid CRC appears in the snapshot, the scanner can only conclude the bytes form a valid frame; it cannot infer the original `force`/ACK from the file alone. This lab's recovery policy chooses to replay valid frames into the new generation and `force` that generation prior to publication. Consequently, an operation may become committed during recovery even if the caller never got an ACK; if a frame is incomplete in the snapshot, it must not be replayed.

Solution:

- Every request carries a stable operation ID.
- WAL records include the operation ID.
- Recovery reconstructs applied operation IDs.
- Retries with the same operation ID return the committed result instead of appending a duplicate.
- Provide an API/status lookup so clients can reconcile ambiguous outcomes.

Never infer from a client timeout that a transaction did not commit. Nor infer from a valid frame CRC that the request was ACKed; receipts/commit metadata and operation IDs are the basis for reconciliation.

## 29. Rebuilding Application State

Once a clean WAL exists:

1. Load a valid snapshot/checkpoint if present.
2. Verify checkpoint sequence.
3. Replay post-checkpoint frames in sequence order.
4. Apply operation ID/idempotency rules.
5. Rebuild derived indexes if indexes are rebuildable.
6. Verify record counts, sequences, and business invariants.
7. Write a new snapshot if required by the recovery protocol.

Never assume a parseable WAL implies valid application state. Logical verification after replay is essential.

## 30. Writer Coordination During Recovery

Recovery requires the writer gate closed. Prevent applications or background jobs from appending to the source while scanning/copying.

Sequence:

- Fence the old writer.
- Close channels and finish handle lifecycles.
- Capture a source snapshot or ensure the source is immutable.
- Scan the source.
- Copy the recovery prefix.
- Validate and publish.
- Issue a new epoch/fencing token.
- Open the writer on the recovered generation.

If the source can mutate between scan and copy, `lastGoodOffset` is no longer trustworthy. Compare file identity/size/digest or use an immutable snapshot to guarantee the exact same source.

## 31. Backup Before and After Recovery

Before recovery, preserve the original source and take a forensic copy/backup where possible. After recovery:

- Back up the recovered generation.
- Write a manifest linking the source and recovered generation.
- Record the recovery point and final sequence.
- Verify a restore rehearsal from the new backup.
- Never retire source/quarantine before retention allows.

Backups must be taken from a committed generation, never by copying a file being mutated by a writer.

## 32. Audit and Metrics

Record at minimum:

- Recovery ID and operator.
- Source/target generation.
- Source size and digest.
- Last good offset.
- Last good sequence.
- Incomplete frame sequence.
- Tail byte count.
- Number of records scanned/replayed.
- Checksum/schema failures.
- Scan/copy/validate/publish durations.
- Commit point and final outcome.

Do not log sensitive payloads. Use stable error codes such as `WAL_TAIL_INCOMPLETE`, `WAL_CHECKSUM_MISMATCH`, `WAL_SEQUENCE_GAP`, and `WAL_HEADER_INVALID`.

## 33. Basic Fixture Testing

Create fixtures for:

| Fixture | Expected Outcome |
| --- | --- |
| Header + no records | Clean empty journal if format permits |
| Header + 1 valid frame | Clean |
| Header + multiple valid frames | Clean |
| Tail shorter than prefix | `PARTIAL_PREFIX_UNVERIFIED`; requires independent evidence or `NEEDS_REVIEW` |
| Full prefix bytes but invalid prefix CRC | Corruption |
| Valid prefix + missing payload | Incomplete tail |
| Full payload + missing CRC | Incomplete tail |
| Incomplete tail yet receipt shows ACKed | `NEEDS_REVIEW`; do not auto-truncate |
| Incomplete tail and commit state `UNKNOWN` | `NEEDS_REVIEW` |
| Full frame + bad CRC | Corruption |
| Sequence gap | Corruption |
| Negative/oversized length | Invalid frame |
| Bad magic at boundary | Corruption |
| Bad header CRC | Header corruption |
| Bad payload schema | Schema failure |

Each fixture needs an expected status, error code, `lastGoodOffset`, and final sequence. Never merely assert a generic `IOException`.

## 34. Fault Injection Across Write Points

Inject crashes or `IOException`s:

- After file creation, before header.
- Mid-header.
- After frame prefix.
- Mid-payload.
- After payload, before CRC.
- After CRC, before `force`.
- During `force`.
- After `force`, before ACK.
- After recovery copy, before manifest publication.
- After publication, before response.

Verify each point yields a deterministic state. In particular, never return ACK before `force` and never let `CURRENT` reference an unvalidated generation.

## 35. Testing Source File Immutability

Recovery tests must:

1. Write the source fixture.
2. Compute source digest before recovery.
3. Scan and create the recovery copy.
4. Verify source digest is unchanged after recovery.
5. Verify the recovery copy's size equals `lastGoodOffset`.
6. Verify the source still contains the tail bytes.
7. Verify the new manifest points to the recovery generation.

This proves the procedure preserves forensic evidence and updates the active generation solely through the commit protocol.

## 36. Testing Crash/Restart and Retries

After recovery:

- Restart the reader and open the new generation.
- Re-read records 101/102.
- Verify record 103 does not appear as committed.
- Retry record 103's operation ID if the client had an unclear outcome.
- Verify no duplicate is created.
- Append a new record 103 with the policy-compliant sequence.
- `force` and restart again to verify durability.

If record 103 had actually been forced before ACK, the fixture must reflect a complete frame with a valid CRC; never discard it merely because the client timed out.

## 37. Lab Acceptance Criteria

The lab passes when:

- Scanner verifies the header and all complete frames.
- `lastGoodOffset` equals the start of the frame with valid prefix CRC but missing payload/trailer in the main fixture.
- Prefixes under 24 bytes are not auto-truncated without uncommitted-append evidence.
- The first two records are preserved byte-for-byte.
- The tail is never interpreted as a valid record.
- The source is unmodified.
- The recovery copy ends cleanly at a frame boundary.
- Record count and sequence are verified.
- The new manifest includes provenance and commit point.
- Replayed application state satisfies invariants.
- Retries create no duplicates.
- Record 103 in the fixture is confirmed un-ACKed at the fault-injection point.
- Tails whose sequence was ACKed or whose commit state is `UNKNOWN` are not auto-discarded.
- Corruption in a complete frame halts recovery.

## 38. Valid-Prefix Recovery Runbook

1. Close the writer gate and fence all writers.
2. Preserve the source and operational logs.
3. Verify store ID, file header, and generation.
4. Scan the WAL by framing, length, sequence, and CRC.
5. If a trailing prefix is complete with valid prefix CRC but payload/trailer is missing, record offset and byte count; cross-check receipts/last-acknowledged sequence. Proceed only if proven un-ACKed/uncommitted; if ACKed or `UNKNOWN`, transition to `NEEDS_REVIEW`. If the prefix itself is incomplete, independent uncommitted-append evidence is likewise required.
6. If corruption occurs in a complete frame, halt and escalate to quarantine/backup recovery.
7. Copy prefix `[0, lastGoodOffset)` to a new generation.
8. `force` and re-scan the recovery copy.
9. Replay state and verify business invariants.
10. Write provenance manifest and publish via commit protocol.
11. Retain source/quarantine per retention policy.
12. Open a new writer with a new fencing token and monitor canary checks.

## 39. Final Checklist

- [ ] Writer ACKs only after `force` succeeds.
- [ ] File format includes header, frame magic, sequence, length, prefix CRC, and frame CRC.
- [ ] Lengths are validated before allocation.
- [ ] Scanner distinguishes incomplete tails from corruption.
- [ ] `lastGoodOffset` updates only after a complete valid frame.
- [ ] Never skip a bad frame to look for the next frame.
- [ ] Original file remains unmodified.
- [ ] Recovery copy contains only the valid prefix.
- [ ] Recovery copy is forced and revalidated.
- [ ] Manifest records source, offset, sequence, and new generation.
- [ ] Publication has an explicit commit point.
- [ ] Replay checks operation IDs and business invariants.
- [ ] Crashes, partial writes, CRC mismatches, and retries are all tested.

Simulating a partially written trailing record verifies how a file store protects completed records when a process stops mid-append. Determine `lastGoodOffset` via framing, length, sequence, and checksum; keep the source intact; create a recovery copy solely from the valid prefix; and validate, replay, and publish the new generation. Only a trailing incomplete tail may be handled this way. Complete frames with invalid checksums, sequences, or schemas must halt for investigation so recovery never turns corruption into seemingly valid data.
