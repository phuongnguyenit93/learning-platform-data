# Detecting Missing, Duplicate, and Out-of-Order Records

A file-based data store can still open even when its contents are missing a record, contain the same record twice, or store records out of order. These faults are dangerous because parsers may read every file cleanly, per-record checksums may still validate, and the application may return seemingly normal results. To detect them, the system needs explicit record identification and ordering rules, a reference watermark specifying what data ought to exist, and a sequence-wide verification step before publishing or consuming data.

In Java file-based durable storage, a common pattern tags each record with a stream ID, sequence number, and event ID; frames records with lengths and checksums; records the committed watermark in a manifest or checkpoint; and validates gaps, duplicates, and ordering when reading segments or rebuilding indexes. This lesson covers how to design those identifiers, detect all three error classes, handle inconsistent data, and write tests that prevent silently accepting faulty data.

## 1. Three Error Classes to Distinguish

| Error | Symptom | Example |
|---|---|---|
| Missing record | A sequence within the expected range does not appear | Contains 100, 101, 103; missing 102 |
| Duplicate record | Same sequence or same event ID appears multiple times | Two records both carry sequence 103 |
| Out-of-order | Physical order in the log disagrees with committed logical order | File contains 100, 102, 101 |

All three errors can occur together. For example, the sequence `100, 102, 102, 101` has a duplicated sequence and non-increasing physical order; even after deduplicating, sequence 101 still appears later than expected. Therefore, you cannot rely on a single metric such as record count to conclude data is intact.

A record can also have corrupted content while keeping the right sequence. Ordering checks do not replace checksums, and checksums do not prove sequence completeness.

## 2. Detecting Missing Records Requires Knowing the Expected Range

If a file contains sequences 100, 101, 103, you can conclude 102 is missing only when you know the expected range includes 102. That range is typically established by:

- `firstSequence`: initial sequence of the segment or stream.
- `committedThrough`: highest committed watermark.
- `expectedCount`: expected number of records in the range.
- `manifest`: list of segments with sequence ranges.
- `checkpoint`: previously verified position.
- `skip marker`: proof of a sequence intentionally skipped per protocol.

Knowing only the maximum sequence present in the file is insufficient. If the writer never allocated sequence 102, its absence is not data loss. Only when sequence 102 was committed or confirmed in the watermark is its absence a gap requiring investigation.

Therefore, sequences and watermarks must be persisted durably per protocol. Never substitute `lastModifiedTime`, file counts, or system clock time as proof.

## 3. Sequence Scope

Sequences must have a defined scope. Common choices:

- One global sequence for the entire store.
- One sequence per stream.
- One sequence per partition or shard.
- One sequence per transaction log.

If two partitions both have sequence 10, that does not mean they are the same record. Never compare sequences across independent streams.

A record should carry both stream ID and sequence:

~~~java
record RecordKey(String streamId, long sequence) {
}
~~~

`streamId` identifies the logical sequence chain; `sequence` identifies position within that chain. If a stream spans multiple segments, sequences continue across segments unless the manifest explicitly defines a new epoch.

If sequences must be reset, increment the epoch or create a new stream ID. Never reset a sequence back to 0 within the same stream without an epoch identifier, or old and new records will collide on keys.

## 4. Distinguishing Sequence, Event ID, and Timestamp

These three fields solve three distinct problems:

| Field | Used For | Should Not Be Used For |
|---|---|---|
| Sequence | Logical order within a stream | Globally identifying an event if sequence scope is not global |
| Event ID | Identifying the same event across retries/replication | Ordering events |
| Timestamp | Business time or recording time | Proving absolute commit order |

System clocks can drift, jump backward, or lack resolution. Two events can share a timestamp; an earlier event may also reach storage later. Use writer-allocated sequences under a serialization protocol to determine commit order. Use stable event IDs to identify retries.

Example:

~~~text
eventId = order-8f2a-paid
streamId = orders-eu
sequence = 9124
timestamp = 2026-12-09T04:12:30Z
~~~

If the same event is resent, the event ID stays the same. If a new event arrives, it receives a new sequence in the corresponding stream.

## 5. Designing the Record Envelope

A framed record format helps detect missing bytes, corrupted records, and boundary misalignment:

~~~text
+---------+---------+--------------+-----------+-----------+
| magic   | version | headerLength | payloadLen| flags     |
+---------+---------+--------------+-----------+-----------+
| streamId | sequence | eventId | transactionId             |
+-----------------------------------------------------------+
| payload bytes                                             |
+-----------------------------------------------------------+
| CRC32C(header + payload)                                  |
+-----------------------------------------------------------+
~~~

Fields to include:

- Magic bytes to identify record type.
- Format version to decode the right schema.
- Bounded header length and payload length.
- Stream ID and sequence.
- Event ID or idempotency key.
- Transaction ID if the record belongs to a multi-record transaction.
- Payload.
- Checksum covering header and payload per defined rules.

The parser must validate lengths before allocating memory, avoid integer overflow, and reject records exceeding configured limits. If declared length exceeds remaining bytes, it may be an incomplete tail write; if the error sits mid-segment in a sealed segment, it is corruption requiring halt or quarantine.

## 6. Distinguishing Checksums from Sequence Checks

A checksum answers: "Do the bytes read match the bytes for which the checksum was written?" It does not answer: "Are all required records present?"

For example, records 101 and 103 both have valid CRCs while record 102 is missing. Every remaining record passes checksum verification; only sequence-range checking catches the gap.

Conversely, record 102 may sit in its exact spot yet have a flipped bit in its payload. Continuous sequences cannot detect that; checksums catch it.

Hence, multiple validation layers are needed:

1. Framing and lengths.
2. Per-record checksums.
3. Sequence and event IDs.
4. Segment counts, ranges, and watermarks.
5. Cross-record logical relationships.
6. Segment or manifest checksums.

CRC32C suits accidental error detection. When authentication against intentional tampering is needed, use MACs or digital signatures and protect keys; plain CRC and SHA-256 do not prove origin if an attacker can modify both content and checksum.

Example computing CRC32C in Java 9 or later:

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] headerAndPayload) {
    CRC32C checksum = new CRC32C();
    checksum.update(headerAndPayload, 0, headerAndPayload.length);
    return checksum.getValue();
}
~~~

Writer and reader must compute over the exact same byte range and order. If the checksum covers the header, define precisely which header fields are included and exclude the checksum field itself from the hashed input.

## 7. Detecting Gaps in an Append-Only Log

For a log designed to append strictly increasing sequences, the reader can maintain `expectedSequence`. Each next record must carry the exact expected sequence:

~~~text
expected = 100

read 100 -> OK, expected = 101
read 101 -> OK, expected = 102
read 103 -> GAP: missing 102
read 104 -> continue recording
~~~

Encountering a sequence greater than `expected` indicates a gap. Encountering a sequence less than `expected` indicates a duplicate or out-of-order record. To tell those two apart, the reader must track seen sequences or compare event IDs and digests.

Never silently bump `expected` past a gap and suppress the warning. Scanning may continue to collect diagnostics, yet the segment must not be marked valid until the gap is explained or repaired.

## 8. Detecting Physical Out-of-Order Records

In an append-only stream, on-disk byte order normally matches sequence order. During scanning:

~~~text
100, 101, 102, 103  -> valid
100, 102, 101, 103  -> physical out-of-order
100, 101, 101, 102  -> duplicate sequence
~~~

If the writer uses multiple threads, serialize sequence allocation and record append together. Allocating sequences first and letting threads write concurrently can produce physical order differing from logical order. Use a single writer thread, a single lock spanning sequence allocation and append, or per-writer streams/segments merged via an ordered protocol.

If the format permits out-of-order writes, simple append-only checks do not apply. Instead, sort by sequence and detect duplicates and gaps over the collected dataset; physical order should still be preserved for auditing if meaningful.

## 9. Detecting Duplicates by Sequence and Event ID

Check these two keys separately:

- Duplicate sequence in the same stream: two records competing for the same logical slot.
- Duplicate event ID: the same event written multiple times, possibly at different sequences.

Cases:

| Case | Interpretation |
|---|---|
| Same sequence, same event ID, same digest | Possible duplicate write retry; still handle per idempotency policy |
| Same sequence, different event ID | Severe sequence conflict |
| Same sequence, same event ID, different digest | Same identifiers with differing payload; corruption or protocol violation |
| Different sequence, same event ID, same digest | Duplicate delivery written at two positions |
| Different sequence, same event ID, different digest | Misused event ID or altered data |

Never auto-delete a duplicate record solely because its payload matches. Check event ID, transaction ID, and commit state. Two distinct business events with identical bytes are not necessarily the same event.

## 10. Example: Inspecting a Sequence Range in Java

The following code illustrates inspecting data already parsed into record metadata. It checks physical ordering, duplicate sequences, duplicate event IDs, checksums, and gaps across a known range:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;

final class IntegrityInspector {

record ParsedRecord(
        String streamId,
        long sequence,
        String eventId,
        String payloadDigest,
        boolean checksumValid) {
    ParsedRecord {
        Objects.requireNonNull(streamId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(payloadDigest);
    }
}

record SequenceGap(long first, long last) {
}

record IntegrityReport(
        List<SequenceGap> missing,
        List<Long> duplicateSequences,
        List<Long> sequenceConflicts,
        List<Long> outOfOrderSequences,
        List<String> duplicateEventIds,
        List<String> eventIdConflicts,
        List<Long> checksumFailures,
        List<Long> outOfRange) {
}

static IntegrityReport inspect(
        List<ParsedRecord> records,
        String expectedStream,
        long firstExpected,
        long committedThrough) {

    Objects.requireNonNull(expectedStream);
    if (firstExpected < 0
            || committedThrough < firstExpected
            || committedThrough == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid sequence range");
    }

    TreeSet<Long> uniqueSequences = new TreeSet<>();
    Map<Long, String> digestBySequence = new HashMap<>();
    Map<Long, String> eventIdBySequence = new HashMap<>();
    Map<String, String> digestByEventId = new HashMap<>();
    List<Long> duplicateSequences = new ArrayList<>();
    List<Long> sequenceConflicts = new ArrayList<>();
    List<Long> outOfOrder = new ArrayList<>();
    List<String> duplicateEventIds = new ArrayList<>();
    List<String> eventIdConflicts = new ArrayList<>();
    List<Long> checksumFailures = new ArrayList<>();
    List<Long> outOfRange = new ArrayList<>();
    Long previousPhysicalSequence = null;

    for (ParsedRecord record : records) {
        if (!expectedStream.equals(record.streamId())) {
            throw new IllegalArgumentException("Record belongs to another stream");
        }

        long sequence = record.sequence();
        if (sequence < firstExpected || sequence > committedThrough
                || sequence == Long.MAX_VALUE) {
            outOfRange.add(sequence);
            continue;
        }

        if (previousPhysicalSequence != null
                && sequence < previousPhysicalSequence) {
            outOfOrder.add(sequence);
        }
        previousPhysicalSequence = sequence;

        String oldDigest = digestBySequence.putIfAbsent(
                sequence, record.payloadDigest());
        String oldEventId = eventIdBySequence.putIfAbsent(
                sequence, record.eventId());
        if (oldDigest != null) {
            duplicateSequences.add(sequence);
            if (!oldDigest.equals(record.payloadDigest())
                    || !oldEventId.equals(record.eventId())) {
                sequenceConflicts.add(sequence);
            }
        }
        uniqueSequences.add(sequence);

        String oldEventDigest = digestByEventId.putIfAbsent(
                record.eventId(), record.payloadDigest());
        if (oldEventDigest != null) {
            duplicateEventIds.add(record.eventId());
            if (!oldEventDigest.equals(record.payloadDigest())) {
                eventIdConflicts.add(record.eventId());
            }
        }

        if (!record.checksumValid()) {
            checksumFailures.add(sequence);
        }
    }

    List<SequenceGap> missing = new ArrayList<>();
    long expected = firstExpected;
    for (long sequence : uniqueSequences) {
        if (sequence > expected) {
            missing.add(new SequenceGap(expected, sequence - 1));
        }
        if (sequence >= expected) {
            expected = sequence + 1;
        }
    }
    if (expected <= committedThrough) {
        missing.add(new SequenceGap(expected, committedThrough));
    }

    return new IntegrityReport(
            List.copyOf(missing),
            List.copyOf(duplicateSequences),
            List.copyOf(sequenceConflicts),
            List.copyOf(outOfOrder),
            List.copyOf(duplicateEventIds),
            List.copyOf(eventIdConflicts),
            List.copyOf(checksumFailures),
            List.copyOf(outOfRange));
}
}
~~~

This example uses `record` and `List.copyOf`, requiring Java 16 or later. `payloadDigest` must be computed from the read payload rather than trusting a self-declared file value. `sequenceConflicts` and `eventIdConflicts` distinguish identical-ID conflicts with differing payloads from matching-digest duplicates. The gap loop computes raw missing sequences; if the protocol supports skip markers, the caller must verify markers and exclude legitimately skipped ranges before classifying gaps as missing records.

This snippet holds metadata for the whole range in memory, suitable for a moderately sized segment. For very large logs, scan in streaming fashion, spill sequences to external structures, or partition so all records are not held in heap.

## 11. Checking Sequences in Very Large Logs

A `TreeSet` or `HashMap` across all records can consume substantial heap. Alternatives:

- **Strict streaming:** if the file must increase strictly, keep only `expectedSequence`, the previous sequence, and a small recent set for duplicate detection; halt on error.
- **Windowed `BitSet`:** useful when sequences fall within a bounded range at high density.
- **Sorted runs:** write `(sequence, eventId)` pairs as sorted runs, then merge runs to detect duplicates and gaps.
- **Partitioning:** split data by stream or shard and inspect each scope independently.
- **External sort:** suited for out-of-order imports larger than memory.

If you only need to verify a strict append-only log, streaming is simplest. If you need to verify an import file that may arrive out of order, collect and sort sequences before concluding gaps exist.

## 12. Intentionally Skipped Sequences

Not every gap is data loss. Some protocols allocate sequence numbers before commit; an aborted transaction can leave an unused sequence. When permitted, record proof:

- A `SKIP` record or tombstone for the skipped sequence.
- An abort marker carrying transaction ID and sequence.
- A manifest declaring `skippedRanges` with reasons.
- Or a rule allocating sequences only upon commit, avoiding gaps from uncommitted transactions.

Example:

~~~text
100 DATA
101 DATA
102 SKIP (transaction tx-102 aborted)
103 DATA
~~~

Here 102 is not a lost business record if the `SKIP` marker is valid per protocol. The validator must verify the marker and reason rather than blindly ignoring any missing number.

If a manifest declares skipped ranges, verify those ranges do not overlap actual records and do not exceed the watermark. Never accept user-edited `skippedRanges` without checksums, signatures, or an authoritative source.

## 13. Watermarks and High-Water Marks

A watermark defines the committed or confirmed complete range. Example:

~~~json
{
  "streamId": "orders-eu",
  "firstSequence": 100,
  "committedThrough": 150,
  "recordCount": 51
}
~~~

If sequences run continuously from 100 to 150, the expected count is 51. If skip markers exist, `recordCount` may be lower and the manifest must declare the skipped ranges.

Never compute `max(sequence)` from the data and treat it as `committedThrough`. If the last record is lost, `max(sequence)` drops accordingly and a trailing gap vanishes from the check. The watermark must be stored independently in commit metadata or a published manifest.

## 14. Verifying Across Consecutive Segments

A large stream is commonly split into multiple segments:

~~~text
segment-0001: 100..199
segment-0002: 200..299
segment-0003: 300..349
~~~

The manifest should record:

| Segment | First Sequence | Last Sequence | Count | Status |
|---|---:|---:|---:|---|
| 0001 | 100 | 199 | 100 | Sealed |
| 0002 | 200 | 299 | 100 | Sealed |
| 0003 | 300 | 349 | 50 | Active |

The validator checks:

- Segment ranges do not overlap.
- Each next segment starts right after the previous one, aside from declared skip ranges.
- Counts match ranges after accounting for skip markers.
- Segment checksums match the manifest.
- Only the final active segment may have an incomplete tail per protocol.
- Sealed segments must not change after manifest publication.

If `segment-0002` goes missing, the manifest or inventory must detect that range `200..299` lacks a file. Scanning only remaining files and taking min/max can miss the vanished segment.

## 15. Distinguishing Incomplete Tails from Mid-Log Gaps

In an append-only log, a process crash can leave the last record partially written:

~~~text
100 complete
101 complete
102 partial header/payload
EOF
~~~

If the protocol guarantees writers append only at the end and record 102 never committed, recovery can keep the valid log up to 101, isolate trailing bytes, and continue per the designed procedure.

A different scenario:

~~~text
100 complete
101 missing
102 complete
103 complete
~~~

This is not an incomplete tail. It is a gap inside the committed range and requires investigation. Never truncate everything after it to hide the error; nor fabricate a dummy record 101.

If the log's commit watermark is 103, gap 101 must be treated as an integrity error. If the watermark is only 100, records 102 and 103 may be unpublished data or from another branch; verify generation before use.

## 16. Ensuring Writers Do Not Introduce Duplicates or Out-of-Order Records

Reader-side detection is a line of defense. Writers must also prevent bugs at the source:

- Allocate sequences under the same lock or sequencer.
- Append records in exact sequence order.
- Write complete records with framing and partial-write handling.
- Force per durability policy before publishing the watermark.
- Use stable event IDs on retries.
- Advance the committed watermark only after records commit.
- Across multiple writers, share one sequencer or isolate streams explicitly.

If multiple threads write to the same `FileChannel`, coordinate them so bytes of two records never interleave. Locking sequence allocation without locking the append can still produce wrong physical order.

Across multiple processes, an in-JVM `ReentrantLock` is insufficient. Use a stable lock file with `FileLock` or an inter-process sequencing mechanism suited to the deployment filesystem.

## 17. Handling Duplicate Deliveries on Retry

Retries are a legitimate reason the same event arrives multiple times. Use an idempotency key:

1. Caller generates a stable event ID.
2. Writer checks whether the event ID is already committed.
3. If already committed with the same digest, return the prior result without appending again.
4. If absent, allocate a new sequence and write the record.
5. Update the event ID index in the same transaction or generation.

If the event ID already exists with a different payload, return a conflict and preserve both pieces of evidence for investigation. Never overwrite the old event.

The event ID index must be built from committed data with a generation matching the log. If the index is lost, rebuild from the log; never use a stale cache to enforce uniqueness without verifying generation alignment.

## 18. Handling Out-of-Order Data During Import or Merge

Imports from multiple sources may arrive out of order. Reordering is acceptable if the protocol explicitly permits it:

1. Read records and verify framing/checksums.
2. Validate stream ID, sequence range, and event ID.
3. Write records into staging.
4. Sort by stream ID and sequence.
5. Detect duplicates/conflicts.
6. Detect gaps against the watermark.
7. Only after validation passes, build sorted segments and the manifest.

Never edit live segments in place to re-sort them. Build a new generation, verify it, and publish via manifest. If source data lacks reliable sequences, define a deterministic business ordering rule; never invent order from filenames or arrival time.

## 19. Detecting Faults Across Multiple Sources

When replicas or backups exist, compare:

- Committed sequence ranges on each replica.
- Event IDs and payload digests.
- Segment checksums.
- Manifest generations and watermarks.
- Hash chains or Merkle roots if used.

A replica with watermark 150 that holds records only up to 149 may be missing the final record or have incomplete replication. A replica with watermark 149 lacking 150 may simply lag behind the latest commit. Compare within the same stream, epoch, and commit history.

Never automatically pick the replica with the most records. That replica might contain duplicates or uncommitted records. Choose the recovery source based on verified commit metadata, checksums, and validated sequence history.

## 20. Checking Hash Chains and Their Limits

A log can chain each record to the hash of the preceding record:

~~~text
H0 = hash(header0 + payload0)
H1 = hash(H0 + header1 + payload1)
H2 = hash(H1 + header2 + payload2)
~~~

If a record is modified or inserted/deleted mid-log, subsequent hashes fail to match when verified against a trusted anchor. However:

- A hash chain does not prove the tail was not truncated without an expected head hash or external watermark.
- An attacker able to edit both chain and anchor can recompute the entire chain.
- Hash chains do not replace event IDs, sequences, and framing checksums.

The head hash can be stored in a protected manifest or digitally signed checkpoint. For systems needing only accidental error detection, CRC32C plus segment/manifest checksums may suffice; match protection strength to the threat model.

## 21. Policies When Missing, Duplicate, or Out-of-Order Records Are Found

Not every error should be auto-repaired. Policy options:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Strict fail | Do not publish index/snapshot; service stays not-ready | Data requires completeness and auditability |
| Read-only degraded | Allow reading verified ranges, block writes | Partial serving is safe within clear bounds |
| Quarantine segment | Isolate faulty segment and retain evidence | Repair and audit workflows exist |
| Restore from backup/replica | Recover missing range from verified source | Trusted backup/replica available |
| Rebuild from event source | Reconstruct log from ordered/idempotent source | Upstream source remains complete |

Duplicates may be removed only after verifying both records share the same event via idempotency key and digest. Gaps must be backfilled from an authoritative source or accounted for by valid skip markers. Out-of-order imports can be sorted in an import staging area if permitted by protocol; never silently reorder a committed log.

## 22. Repairs Must Produce a New Generation

When published data must be repaired:

1. Preserve old segments and manifest untouched for auditing.
2. Record the incident ID and faulty range.
3. Obtain replacement records from a backup, replica, or authoritative source.
4. Verify sequences, event IDs, checksums, and business relationships.
5. Build new segments/generation in a staging area.
6. Write the new manifest, recording repair provenance and watermark.
7. Verify the full affected range and adjacent ranges.
8. Publish the new generation via commit pointer.
9. Retain the old generation per retention policy.

Never open a sealed segment and patch it in place. Modifying an old segment destroys the ability to reconstruct exact pre-repair state and can break active readers.

## 23. Do Not Confuse Physical Duplicates with Business Duplicates

Two records with identical payloads are not necessarily duplicates. For instance, two separate orders can buy the same item for the same amount. Conversely, the same event ID may serialize differently due to non-deterministic fields or format version changes.

Deduplication rules should rely on:

- Producer-generated stable event ID.
- Stream ID or tenant scope.
- Transaction ID if the event belongs to a transaction.
- Payload digest after versioned canonicalization.
- Commit status and record origin.

Never use payload hash as a unique key if two legitimate events can share identical content. Never treat an event ID as globally unique without prefixing `tenantId` if uniqueness is actually tenant-scoped.

## 24. Verifying the Manifest Before Opening Readers

A segment manifest might contain:

~~~json
{
  "manifestVersion": 1,
  "streamId": "orders-eu",
  "epoch": 4,
  "committedThrough": 349,
  "segments": [
    {
      "path": "segment-0001.log",
      "firstSequence": 100,
      "lastSequence": 199,
      "recordCount": 100,
      "sha256": "..."
    },
    {
      "path": "segment-0002.log",
      "firstSequence": 200,
      "lastSequence": 299,
      "recordCount": 100,
      "sha256": "..."
    },
    {
      "path": "segment-0003.log",
      "firstSequence": 300,
      "lastSequence": 349,
      "recordCount": 50,
      "sha256": "..."
    }
  ]
}
~~~

Readers should verify:

- Stream ID and epoch consistency.
- Segment paths remain inside the allowed root.
- Ranges do not overlap.
- Gaps appear only with valid skip markers.
- Record counts match ranges after accounting for skips.
- Final `lastSequence` matches `committedThrough`.
- Segment checksums pass.
- Sealed segments remain unchanged after manifest publication.

If the manifest lists only surviving segments without expected ranges or an independent watermark, losing an entire segment can go unnoticed. The manifest must reflect the confirmed committed range.

## 25. Readiness and Index Construction

Do not publish indexes or mark a service `READY` until integrity validation passes:

~~~text
Read CURRENT / manifest
       |
       v
Verify segment files and checksums
       |
       v
Scan framing and parse records
       |
       v
Check sequence, gaps, duplicates, order
       |
       v
Check cross-record invariants
       |
       v
Build immutable index snapshot
       |
       v
Publish index and mark READY
~~~

If validation fails, keep the candidate index unpublished. In degraded mode, the index must mark unservable ranges explicitly so callers never mistake partial results for complete data.

Indexes should carry `streamId`, `epoch`, and `committedThrough`. When data generation advances, stale indexes must not be used to claim whether newer sequences exist.

## 26. Testing Missing, Duplicate, and Out-of-Order Detection

A test suite should cover:

- Continuous sequences from `firstExpected` through `committedThrough`.
- A single missing record in the middle.
- Missing trailing record while watermark still includes it.
- Duplicate sequence with identical payload.
- Duplicate sequence with differing payload.
- Duplicate event ID at two sequences.
- Duplicate event ID with differing payload.
- Out-of-order records with no missing sequences.
- Combined missing and duplicate records.
- Valid skip markers and invalid skip markers.
- Segment missing from manifest inventory.
- Two segments with overlapping sequence ranges.
- Gap between two segments.
- Invalid record checksum.
- Invalid segment checksum.
- File truncated at tail.
- File truncated mid-sealed segment.
- Watermark lower or higher than actual data.
- Two partitions sharing sequence numbers under different stream IDs.
- Sequence reset without changing epoch.
- Multi-file import whose filename sort order differs from sequence order.

Tests should verify both classification results and service behavior: strict fail, degraded, quarantine, or repair. In particular, the trailing-missing-record test must prove that an independent watermark catches the gap; computing `max(sequence)` from the file would miss it.

## 27. Observability and Diagnostics

Useful metrics:

| Metric | Meaning |
|---|---|
| `records_scanned` | Total records scanned |
| `sequence_gaps` | Number of gaps detected |
| `missing_sequence_count` | Total missing sequences inside committed range |
| `duplicate_sequences` | Sequences appearing multiple times |
| `duplicate_event_ids` | Repeated event IDs |
| `out_of_order_records` | Physically out-of-order records |
| `checksum_failures` | Record/segment checksum failures |
| `invalid_record_frames` | Unparseable frames |
| `active_watermark` | Watermark currently verified |
| `integrity_validation_duration` | Validation duration |
| `quarantined_segments` | Segments isolated in quarantine |

Logs should record stream ID, epoch, segment ID, sequence range, masked event ID if needed, transaction ID, checksum, and incident ID. Never log full sensitive payloads.

When reporting large gaps, log compact ranges such as `102..109` rather than emitting one log line per missing sequence. Bound diagnostic output so a single faulty file cannot generate millions of log lines.

## 28. Common Pitfalls

- **Counting records only:** matching counts can still hide a duplicate plus a missing record. Verify sequences and event IDs.
- **Using max sequence as watermark:** losing the last record hides the gap under this flawed check. Store `committedThrough` independently.
- **Ordering by timestamp:** clocks skew and events arrive late. Use stream-scoped sequences.
- **Comparing sequences across streams:** independent sequences do not share a namespace. Always include `streamId`/epoch.
- **Ignoring gaps assuming sequences can skip:** require skip markers or explicit protocol rules for skippable numbers.
- **Auto-deleting duplicates:** can delete two legitimate events or mask conflicts. Check event ID, digest, and transaction.
- **Silently reordering committed logs:** alters observed history. Import/rebuild in a new generation with an audit trail.
- **Checking CRCs only:** checksums do not detect dropped records when remaining records are intact.
- **Checking segments only individually:** misses gaps or overlaps across segment boundaries.
- **Patching sealed segments in place:** breaks auditability and can corrupt active readers. Produce a new generation.
- **Marking `READY` before validation:** requests can read incomplete or wrong indexes. Publish indexes only after validation.

## 29. Recommended Operational Procedure

An integrity verification workflow can proceed as:

1. Read manifest and obtain `streamId`, `epoch`, `firstSequence`, and `committedThrough`.
2. Verify segment list, ranges, counts, and checksums.
3. Read each record with bounded framing.
4. Verify CRC/checksum and schema.
5. Confirm sequences belong to the right stream and epoch.
6. Detect duplicate sequences and duplicate event IDs.
7. Verify physical ordering if the stream requires append-only order.
8. Compute gaps within the committed range, accounting for valid skip markers.
9. Verify cross-record business relationships.
10. Classify faults as corruption, conflict, gap, duplicate, or out-of-order.
11. Apply strict fail, degraded, quarantine, or restore per policy.
12. If repairing, produce new segments/generation with audit metadata.
13. Build an immutable index from verified data.
14. Publish the index and open readiness once watermark and generation align.
15. Emit metrics, incidents, and validation outcomes.

## Conclusion

Detecting missing, duplicate, or out-of-order records requires an explicit identification and commit protocol. Sequences need stream/epoch scoping and independent watermarks; event IDs detect retries; framing and checksums verify byte integrity. Validators verify physical order, duplicate sequences, duplicate event IDs, gaps inside committed ranges, and cross-segment boundaries. Gaps are acceptable only with valid skip markers; deduplication applies only when idempotency keys and contents confirm the same event. When published data is faulty, preserve evidence, recover from trusted sources, and build a new generation rather than editing sealed segments in place.
