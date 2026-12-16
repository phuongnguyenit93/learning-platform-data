# Using Checksums to Detect Record and Segment Corruption

## 1. Why Does File Data Need Checksums?

A storage file is a sequence of bytes. After writing, bytes can be altered for many reasons: a process stops mid-write, device faults, filesystem bugs, incomplete copy transfers, software writing at the wrong offset, or unexpected data modification.

If an application checks only whether a file exists and can be read, it can admit corrupted data into business state without noticing. A record might have the expected byte count yet have an altered payload. A segment might be missing a middle section or have been spliced with another segment by mistake.

A **checksum** is a value computed from data contents. When reading back, the application recomputes the checksum and compares it with the stored value. If the two values do not match, the data has changed or was read incorrectly in a way the checksum can detect.

In durable file storage, checksums should be applied at least at two levels:

- **Record checksum:** checks each individual record, helping pinpoint exactly which record has an issue.
- **Segment checksum/digest:** checks an entire segment, helping detect missing records, reordering, mis-splicing, or corrupted segment metadata.

A checksum detects errors; it does not repair data on its own, does not guarantee data was forced to the storage device, and does not replace backups.

## 2. How Checksums, Hashes, and Data Authentication Differ

These terms are related but not synonymous:

| Mechanism | Purpose | Example |
| --- | --- | --- |
| Checksum/CRC | Detect accidental errors during byte storage or transfer | CRC32C |
| Cryptographic hash | Produce a fingerprint resistant to intentional collisions | SHA-256 |
| MAC | Verify content and authenticate creator holding a secret key | HMAC-SHA-256 |
| Digital signature | Verify content using a public key | RSA/ECDSA/EdDSA signatures |

CRC32C is fast and well suited for checking log records. SHA-256 is well suited for producing digests of segments or snapshots. If you need to detect someone intentionally altering both data and checksum, unkeyed CRCs or hashes are insufficient: the modifier can recompute the new value. In that case, MACs or digital signatures with proper key management are required.

Not every hash should be called a security checksum. The goal of this lesson is detecting unintended storage data corruption.

## 3. Choosing a Checksum Algorithm for Records

A record usually needs fast verification during append and replay. CRC32C is a common choice:

- Fast computation on binary data.
- Hardware-accelerated implementations on many platforms.
- Effective at detecting many random errors such as bit flips or altered bytes.
- Built into Java since version 9 via `java.util.zip.CRC32C`.

CRC32C produces a 32-bit value. Because output size is finite, collisions can still occur: two different inputs can produce the same CRC. Therefore, CRC32C is an error-detection mechanism, not absolute proof that content is intact.

If an application must run on Java 8, CRC32C is not in the standard JDK; upgrade the runtime or choose a project-supported library/algorithm. Never silently substitute CRC32 for CRC32C because the two algorithms produce different outputs and must be distinguished by format version or algorithm ID.

## 4. Defining Exactly Which Bytes Are Protected

A checksum is meaningful only when the format specifies which bytes it covers. For binary records, a structure like this can be used:

~~~text
+----------+---------+-------+----------+---------+----------+-------------+
| Magic    | Version | Flags | Sequence | Length  | Payload  | CRC32C      |
+----------+---------+-------+----------+---------+----------+-------------+
| Commit marker                                                        |
+------------------------------------------------------------------------+
~~~

Concrete example definition:

| Field | Size | Included in CRC32C? |
| --- | ---: | --- |
| Magic | 4 bytes | Yes |
| Version | 2 bytes | Yes |
| Flags | 2 bytes | Yes |
| Sequence | 8 bytes | Yes |
| Payload length | 4 bytes | Yes |
| Payload | N bytes | Yes |
| CRC32C | 4 bytes | No, this is the value to compare against |
| Commit marker | 4 bytes | Verified separately against a constant |

The header is 20 bytes and the trailer is 8 bytes, giving a total record size of:

\[
RecordSize = 20 + PayloadLength + 8
\]

All integers in this example are big-endian encoded. The checksum covers the header and payload, excluding the CRC field itself. The commit marker is compared separately; a higher-level segment digest will cover all record bytes, including both CRC and marker.

Another format may choose a different scope, but writer and reader must use the exact same fixed rule.

## 5. Do Not Checksum Only the Payload

If the checksum covers only the payload, control fields can be changed while the checksum still matches. For example:

- Sequence changes while payload remains unchanged.
- Payload length changes.
- Flags alter how payload is interpreted.
- Version is changed to a different schema.

Therefore, a record checksum should cover the fields that govern how data is interpreted, along with the payload. Magic can also be covered to protect format identification.

Do not include the checksum field itself. If there is a trailer marker, verify it separately or include it in checksum scope per a defined rule. Avoid writer and reader disagreeing on byte coverage.

## 6. Example: Encoding a Record with CRC32C in Java

The example below uses a 20-byte header, a maximum payload of 16 MiB, and an 8-byte trailer. CRC32C covers the entire header and payload:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class RecordCodec {
    static final int MAGIC = 0x464C4F47; // "FLOG"
    static final short VERSION = 1;
    static final int END_MARKER = 0x434F4D54; // "COMT"

    static final int HEADER_BYTES = 20;
    static final int TRAILER_BYTES = 8;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static byte[] encode(long sequence, byte[] payload)
            throws IOException {

        if (sequence <= 0) {
            throw new IOException("Sequence must be greater than 0");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("Payload invalid or exceeds limit");
        }

        final int totalBytes;
        try {
            totalBytes = Math.addExact(
                    Math.addExact(HEADER_BYTES, payload.length),
                    TRAILER_BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Record size overflow", e);
        }

        ByteBuffer record = ByteBuffer.allocate(totalBytes)
                .order(ByteOrder.BIG_ENDIAN);

        record.putInt(MAGIC);
        record.putShort(VERSION);
        record.putShort((short) 0); // Flags currently undefined.
        record.putLong(sequence);
        record.putInt(payload.length);
        record.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(record.array(), 0, HEADER_BYTES + payload.length);

        record.putInt((int) crc.getValue());
        record.putInt(END_MARKER);
        return record.array();
    }
}
~~~

The format bounds payload size so readers do not allocate unbounded memory if the length field is corrupted. `Math.addExact` detects overflow when computing total size.

The CRC is calculated after header and payload have been placed into the buffer, but before writing the CRC field and marker. The writer must use the exact byte order and scope defined.

## 7. Verifying CRC32C When Reading a Record

The reader needs to check lengths before allocating or accessing the payload. A verifier for a byte array containing exactly one record:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class RecordReader {
    static final class DecodedRecord {
        final long sequence;
        final byte[] payload;

        DecodedRecord(long sequence, byte[] payload) {
            this.sequence = sequence;
            this.payload = payload;
        }
    }

    static DecodedRecord decodeRecord(byte[] encoded) throws IOException {
        if (encoded == null
                || encoded.length < RecordCodec.HEADER_BYTES
                        + RecordCodec.TRAILER_BYTES) {
            throw new IOException("Record missing header or trailer");
        }

        ByteBuffer input = ByteBuffer.wrap(encoded)
                .order(ByteOrder.BIG_ENDIAN);

        int magic = input.getInt();
        short version = input.getShort();
        short flags = input.getShort();
        long sequence = input.getLong();
        int payloadLength = input.getInt();

        if (magic != RecordCodec.MAGIC) {
            throw new IOException("Invalid magic");
        }
        if (version != RecordCodec.VERSION) {
            throw new IOException("Unsupported record version");
        }
        if (flags != 0) {
            throw new IOException("Unsupported flags");
        }
        if (sequence <= 0) {
            throw new IOException("Invalid sequence");
        }
        if (payloadLength < 0
                || payloadLength > RecordCodec.MAX_PAYLOAD_BYTES) {
            throw new IOException("Invalid payload length");
        }

        long expectedSize = (long) RecordCodec.HEADER_BYTES
                + payloadLength + RecordCodec.TRAILER_BYTES;

        if (expectedSize != encoded.length) {
            throw new IOException("Record size does not match payload length");
        }

        int crcOffset = RecordCodec.HEADER_BYTES + payloadLength;
        int storedCrc = input.getInt(crcOffset);
        int marker = input.getInt(crcOffset + Integer.BYTES);

        CRC32C crc = new CRC32C();
        crc.update(encoded, 0, crcOffset);

        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C mismatch");
        }
        if (marker != RecordCodec.END_MARKER) {
            throw new IOException("Invalid commit marker");
        }

        byte[] payload = Arrays.copyOfRange(
                encoded, RecordCodec.HEADER_BYTES, crcOffset);

        return new DecodedRecord(sequence, payload);
    }
}
~~~

This is a codec example for a byte array holding a full record. When reading from a `FileChannel`, the scanner must read the full header first, verify length and limits, and only then read the rest. If EOF occurs before enough bytes are read, it is an incomplete trailing record; if enough bytes are present but CRC fails, it must be classified as corruption or a record error.

Do not deserialize or apply payload to state before checksum and framing are verified.

## 8. Handling Partial Writes and Partial Reads

A single call to `FileChannel.write()` can write fewer bytes than remain in the buffer. The writer must loop until the buffer is empty:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

final class ChannelWrites {
    static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {

        int zeroWrites = 0;

        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);

            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("No progress while writing");
                }
                Thread.yield();
                continue;
            }

            zeroWrites = 0;
        }
    }
}
~~~

The reader also needs to loop until enough bytes are read or EOF is reached. Never assume a single `read()` call returns the entire header or payload.

A checksum can verify only the exact bytes read. If bytes are missing, do not compute a checksum over partial data and treat it as a valid record.

If a write fails mid-record, mark the writer as needing recovery. Do not append the next record immediately after a partial fragment.

## 9. CRC32C Does Not Replace `force` and Commit Markers

These mechanisms solve distinct problems:

| Mechanism | Question Answered |
| --- | --- |
| Framing/length | Where does the record start and end? |
| Checksum | Do the bytes read match the bytes for which the checksum was computed? |
| Commit marker | Is the record structurally complete per format? |
| `FileChannel.force()` | Has the application requested syncing data per durability policy? |

A record with a valid CRC can still reside only in the page cache. A record with a valid marker does not prove it was forced. A forced record can still contain wrong payload data if the writer computed the checksum over wrong data initially.

Thus, the usual order is: build record, compute checksum, write fully, force per commit policy, and only then acknowledge durability to the caller.

## 10. Segment-Level Checksums

Record checksums detect per-record errors, but do not check the overall segment structure. A segment can suffer from:

- A complete record missing.
- A duplicated record.
- Two records swapped in order.
- Head and tail spliced from two different segments.
- Altered header/footer metadata.
- A middle section stripped out while remaining records still have valid CRCs.

A digest can be generated for the entire segment content. Example:

~~~text
+--------------------------------------+
| Segment header + header checksum     |
+--------------------------------------+
| Record 1 + record CRC + marker       |
+--------------------------------------+
| Record 2 + record CRC + marker       |
+--------------------------------------+
| ...                                  |
+--------------------------------------+
| Record N + record CRC + marker       |
+--------------------------------------+
| Segment footer                       |
| first/last sequence                  |
| record count / data byte count       |
| SHA-256 digest                       |
| footer checksum                      |
+--------------------------------------+
~~~

The segment digest is computed over header bytes and all record bytes in exact order, including record checksums and markers, but excluding the footer. The footer contains the digest, first/last sequence, record count, and total byte count. The footer should have its own checksum to detect footer metadata corruption.

When a reader scans a sealed segment, it verifies each record while updating the digest. At the end of the segment, the reader compares the recomputed digest with the digest in the footer.

## 11. Using SHA-256 for Segment Digests

SHA-256 produces a 256-bit digest, useful for identifying segment content and detecting modifications. Java provides it via `MessageDigest`:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

final class SegmentDigest {
    private final MessageDigest digest;

    SegmentDigest() {
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("JDK does not support SHA-256", e);
        }
    }

    void update(byte[] bytes) {
        digest.update(bytes);
    }

    byte[] finish() {
        return digest.digest();
    }
}
~~~

The writer updates the digest with the encoded header and each record's bytes in append order. When sealing the segment, it calls `finish()` to get the digest and writes it into the footer.

The reader creates a new digest, re-reads the exact bytes defined in the segment scope, and compares using `MessageDigest.isEqual(expected, actual)`.

Do not reuse the same `MessageDigest` for the next segment while forgetting to reset it. `digest()` finishes computation and resets state per the API; each segment should use its own digest instance or an explicit re-initialization.

## 12. Headers and Footers Must Also Be Protected

If only records are protected, headers or footers can still be modified without immediate detection. For example, a segment ID might be changed or the footer might declare the wrong final sequence.

A segment format should protect:

- Header: magic, format version, segment ID, first sequence, and flags.
- Footer: record count, first/last sequence, data byte count, and segment digest.
- Manifest: generation ID, segment names, sequence ranges, sizes, and checksums/digests.

CRC32C can be used for small headers/footers, and SHA-256 for the whole segment. When the reader verifies the footer, it must verify both the footer checksum and the segment digest.

Do not include the footer checksum field in the footer checksum itself. The byte scope must be precisely defined in the format specification.

## 13. How Checksums Detect Missing and Reordered Records

Suppose a segment has record sequences 100, 101, 102, and 103. A copy error drops record 102:

~~~text
Source:       100 -> 101 -> 102 -> 103
Faulty copy:  100 -> 101 --------> 103
~~~

The CRCs of records 100, 101, and 103 may still be valid because each individual record's content did not change. However, sequence checking detects missing 102; the segment digest also fails to match because the byte sequence changed.

If two records are swapped:

~~~text
Source:       100 -> 101 -> 102 -> 103
Faulty copy:  100 -> 102 -> 101 -> 103
~~~

Each record's CRC remains valid. Sequence order and segment digest detect the reordering.

Thus, record checksums, sequence validation, and segment digests complement one another. Do not rely on only one of the three.

## 14. Checksums Cannot Detect All Segment Loss or Substitution Alone

If an entire segment is deleted from a directory, you cannot compute the checksum of a file that no longer exists. Higher-level metadata such as a manifest is needed to know which segments must exist.

The manifest should list segment IDs, sequence ranges, sizes, and digests. At startup, the application reconciles the expected list against actual files to detect missing or extra segments.

If both manifest and segment are modified simultaneously, unkeyed checksums can be recomputed. For tamper resistance, a trusted anchor such as a MAC, digital signature, or digest stored in a separate trust domain is needed.

A hash chain can link the current segment to the previous segment's digest:

~~~text
H0 = hash(header_1 || segment 1 contents)
H1 = hash(H0 || header_2 || segment 2 contents)
H2 = hash(H1 || header_3 || segment 3 contents)
~~~

If the manifest stores the final digest in a trusted location, deleting or reordering segments can be detected. If an attacker can alter the entire chain and the anchor alike, a plain hash chain provides no authentication.

## 15. Distinguishing Incomplete Tails from Checksum Mismatches

After a crash, the scanner can encounter several situations:

| Condition | Interpretation |
| --- | --- |
| EOF before full header | Final record lacks a complete header |
| Valid header but missing payload/trailer per length | Tail may be truncated |
| Full bytes present but CRC32C fails | Record read completely, yet contents do not match checksum |
| Invalid marker | Record invalid or corrupted |
| Duplicate/skipped sequence | Possibly missing, duplicated, or reordered record |
| Missing segment footer | Segment was not completely sealed |
| Complete footer but digest mismatch | Segment content or metadata mismatch |

An incomplete trailing tail can be handled by truncating back to the offset of the last valid record under an exclusive lock and per recovery policy.

A full-length record with a bad CRC should not be skipped automatically. It may be caused by bit rot, mis-writes, torn writes, or mid-file corruption. Stop scanning, preserve evidence, and recover from a replica/backup or an approved salvage procedure.

Do not scan ahead for the next magic bytes to resynchronize after corruption. Payloads can contain those magic bytes and cause false boundary detection.

## 16. Scrubbing: Periodic Data Verification

If checksums are verified only when the application reads a record, rarely accessed segments can remain corrupted for a long time without anyone noticing.

**Scrubbing** is the process of periodically re-reading segments/snapshots, verifying record checksums, segment digests, sequences, and manifests. A scrubber helps detect bit rot or copy errors before data is needed.

A scrub workflow:

1. Take a snapshot of the segment list or pin the generation so retention does not delete files mid-read.
2. Read each sealed segment sequentially.
3. Verify header, record framing, CRC, and sequences.
4. Recompute segment digest and compare with footer.
5. Reconcile sizes and digests against the manifest.
6. Record results, faulty offsets, and segment IDs.
7. On error, mark the segment degraded/quarantined and alert.
8. Recover from a verified replica/backup if available.

Scrubbing consumes read I/O. It can be scheduled, bandwidth-throttled, and prioritized toward older or rarely read segments.

## 17. Detecting Corruption Differs from Repairing Data

A checksum tells you that data does not match, not what the right bytes should be. Repair requires a trustworthy copy source:

- Independent replica with a valid checksum.
- Backup verified via restore testing.
- Another snapshot with the same generation/sequence.
- A segment copy stored in a separate failure domain.

A repair procedure should:

1. Pause writes or isolate the affected data region.
2. Record segment ID, record sequence, and error offset.
3. Preserve the corrupted copy for investigation.
4. Locate a replica/backup with compatible generation and sequence.
5. Verify the replacement copy's checksum.
6. Publish the recovered copy via atomic publish.
7. Update the manifest after replacement data is ready.
8. Re-scrub the entire affected scope.

Do not auto-repair by taking payload from another record solely because the sequence matches; identity and copy provenance must be verified.

## 18. Verifying Checksums During Backup and Restore

Backups must preserve both data and checksum metadata. When copying:

- Compute source digest or read verified digest.
- Copy to a temporary file at the destination.
- Force the copy if the backup contract requires durability.
- Recompute checksum/digest at the destination.
- Compare against source.
- Publish the backup manifest after all components are verified.

During restore, do not trust the backup manifest blindly. Verify each segment and snapshot before admitting them into the live store.

If a copy is interrupted mid-transfer, the destination file may exist yet be missing bytes. Checking file size alone is insufficient; checksum and format validation must run before publication.

## 19. Checksums and Concurrency During Log Writes

If multiple writers append concurrently, ensure checksums are computed over the exact record bytes the writer actually writes. Do not split a record across multiple unsynchronized operations where bytes can interleave.

A writer should:

1. Allocate sequence under lock.
2. Serialize payload.
3. Encode header and payload.
4. Compute CRC over encoded bytes.
5. Hold the lock throughout `writeFully`.
6. Update segment digest in exact byte order.
7. Force per commit policy.
8. Only then acknowledge durability.

If write or force fails, do not keep using the in-memory digest as if the segment remains in sync with the file. Recovery must scan bytes on disk and rebuild the digest from valid records.

Across multiple processes, use a single writer or combine in-JVM locks with `FileLock` on a stable lock file. Checksums do not replace locks and do not prevent lost updates.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checksumming only the payload | Header/sequence/length can be altered | Cover control fields and payload |
| Unbounded payload length | Corrupted header causes excessive memory allocation | Validate limits before allocation |
| Unfixed byte order | Writer and reader compute different checksums | Specify big-endian/little-endian explicitly |
| Treating CRC as authentication | Someone altering data can recompute CRC | Use MAC/signatures for tamper resistance |
| Omitting footer checksum | Segment metadata can corrupt undetected | Protect footer separately |
| Checksumming only per record | Missing/reordered records can go undetected | Add sequence checks and segment digest |
| Checksumming only the segment | Hard to pinpoint corrupted record | Keep per-record CRC |
| Ignoring CRC mismatches | Wrong data enters state | Stop, quarantine, and recover |
| Truncating on every checksum error | May delete valid data after a corrupted region | Truncate only incomplete tails per policy |
| Skipping scrubs on old segments | Bit rot can persist unnoticed | Scrub periodically |
| Updating in-RAM digest and continuing after write failure | Digest no longer reflects bytes on disk | Recovery rebuilds digest |
| Treating valid checksum as durable data | Data loss possible after power loss | Force per commit policy |
| Not checking manifest | Missing segments go undetected | Reconcile inventory and digests |

## 21. Testing Checksums and Corruption Detection

A test suite should include:

| Scenario | What to Verify |
| --- | --- |
| Empty payload | CRC is still computed over header |
| Multi-byte UTF-8 payload | Length and CRC use encoded bytes |
| Flip one bit in payload | Record CRC mismatches |
| Alter sequence | CRC mismatches |
| Alter payload length | Reader rejects before huge allocation |
| Alter CRC field | Reader detects mismatch |
| Alter commit marker | Reader rejects record |
| Truncate file at each offset | Scanner classifies tail incomplete |
| Swap order of two records | Sequence and segment digest detect it |
| Remove a record mid-segment | Sequence range and digest detect it |
| Splice two different segments | Segment ID/digest/manifest mismatch |
| Alter footer | Footer checksum or digest validation fails |
| Backup copy missing bytes | Destination digest mismatches |
| Scrub old segments | Detects corruption even without business readers |
| Recovery after checksum mismatch | Neither silently skips record nor auto-truncates mid-file |

Fixtures can be created by copying a valid file and flipping a bit at a known offset. Do not mutate original fixtures used by other tests. Also test negative, over-limit, and overflowing lengths to ensure the scanner rejects safely.

## 22. End-to-End Integrity Control Flow from Write to Read

A standard flow:

~~~text
Serialize payload
       |
       v
Create header + sequence + length
       |
       v
Compute CRC32C of header and payload
       |
       v
Write CRC + commit marker
       |
       v
writeFully to log
       |
       v
force per durability policy
       |
       v
ACK caller
       |
       v
Reader verifies CRC before apply
       |
       v
Scrubber verifies segment digest periodically
~~~

At the segment level, when sealing:

1. Stop appending.
2. Compute digest over header and all record bytes in order.
3. Write footer containing sequence range, record count, byte count, and digest.
4. Write footer checksum.
5. Force segment.
6. Publish sealed name and update manifest per protocol.
7. Readers verify footer and digest before trusting the segment.

If an error occurs at any step, keep the old source and run recovery. Never publish a new segment or delete inputs before checksums/digests are verified.

## 23. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Does the record format have a checksum? | Clear CRC/checksum field |
| What is the protected byte scope? | Version, flags, sequence, length, and payload |
| Is byte order fixed? | Writer/reader agree |
| Is payload length bounded? | Checked before allocation |
| Does the reader verify before deserializing/applying? | Invalid data does not enter state |
| Is there a segment digest? | Detects missing, reordered, or spliced segments |
| Are header/footer protected? | Separate checksum or covered by digest |
| Does the manifest have inventory and digests? | Detects missing/extra segments |
| Are incomplete tails distinct from CRC mismatches? | Separate recovery policies |
| Is periodic scrubbing configured? | Detects corruption in cold data |
| Are replicas/backups available for repair? | Verified recovery sources exist |
| Is checksum confused with durability? | Force and ACK have separate contracts |
| Is tamper resistance required? | MAC/signature and key management if needed |
| Are bit flips, truncations, and reordering tested? | Corruption tests exist |
| Are backup/restore verified? | Digests checked at destination |

Record-level checksums detect modified records and isolate faulty regions; segment-level digests detect missing, reordered, or mis-spliced data across an entire segment. By defining byte scopes accurately, checking before deserializing, verifying footers/manifests, and scrubbing periodically, an application can detect corruption early. Repairing data requires a verified replica or backup; preventing tampering requires MACs/signatures; ensuring durability still requires `force` and a proper commit protocol.
