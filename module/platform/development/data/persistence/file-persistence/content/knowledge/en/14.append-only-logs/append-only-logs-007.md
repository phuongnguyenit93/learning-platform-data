# Detecting and Skipping a Partially Written Tail During Recovery

An append-only log stores changes in order by appending new records to the end of a file. When an application stops abruptly during a write, the last record may contain only part of its header, payload, or checksum. If startup reads this incomplete data as a complete record, recovered state can become corrupted or the parser can lose alignment for everything that follows.

The safe recovery approach is to identify the boundaries of each record, replay only fully verified records, and stop at the incomplete tail. Once exclusive write access is held, the application can truncate the file back to the byte offset immediately after the last valid record so the next append starts cleanly on a valid boundary.

This lesson focuses on detecting and discarding a partially written tail. The most critical part is distinguishing a truncated final record from fully written data that became corrupted. Only the former may be automatically skipped and truncated; checksum errors or structural anomalies must be treated as corruption to avoid silently losing data.

## 1. Append-Only Logs and Partial-Write Scenarios

An append-only log typically consists of a contiguous sequence of records:

~~~text
+----------------+----------------+----------------+----------------+
| Record 1       | Record 2       | Record 3       | Record 4       |
| valid          | valid          | valid          | partial write  |
+----------------+----------------+----------------+----------------+
                                                   ^
                                                   Current EOF
~~~

An application can crash at any point while writing the last record:

- Only part of the header was written, so the payload length is unknown.
- The header is complete, but the payload was only partially written.
- The payload is complete, but the checksum has not finished writing.
- The checksum is complete, but the completion footer lacks enough bytes.
- The file already contains the whole record, yet the data was not forced to the storage device before the process or machine failed.

If the final record is incomplete, replay must preserve the state as of the preceding valid record. Never feed a partial payload into the state machine, update half a counter, or increment the sequence number as if the record had committed.

### Example

Suppose a log has three valid records, each delimited by a header, payload, checksum, and footer:

~~~text
Offset 0       Record 1 valid
Offset 128     Record 2 valid
Offset 256     Record 3 valid
Offset 384     Record 4: valid header
Offset 402     Record 4: only 37/100 payload bytes present
EOF 439
~~~

During recovery, the reader validates the first three records, sees that record 4 has a valid header, and detects that the remaining bytes in the file are insufficient for its payload, checksum, and footer. The reader stops replaying at offset 384. If holding exclusive write access, it truncates the log to offset 384 and resumes operations starting from record 4's sequence.

## 2. Records Must Have Explicit Framing

A parser cannot detect a truncated record unless the log format specifies where a record starts and how many bytes it requires. Therefore, records must have explicit framing.

An illustrative format used in this lesson:

| Component | Size | Role |
|---|---:|---|
| Magic | 4 bytes | Identifies the start of a record |
| Version | 2 bytes | Format version |
| Sequence | 8 bytes | Record order |
| Payload length | 4 bytes | Byte count of payload |
| Payload | Variable | Business content |
| CRC32C | 4 bytes | Detects altered payload/header |
| Footer magic | 4 bytes | End-of-record marker |
| Footer sequence | 8 bytes | Cross-checked against the header sequence |

All integers in this example use big-endian byte order. The header has a fixed size of 18 bytes; the footer is 12 bytes. A maximum payload limit must be defined upfront—for example, 16 MiB—so a corrupted header cannot cause recovery to allocate arbitrary amounts of memory.

CRC32C is computed over `version`, `sequence`, `payload length`, and `payload`. The footer is written after the checksum. A record is accepted only when:

1. The header has a supported magic and version.
2. Sequence matches the expected order.
3. Payload length is within bounds.
4. Enough bytes exist for the entire payload, checksum, and footer.
5. CRC32C matches the bytes read.
6. Footer magic and footer sequence are valid.

The footer marks the end of the frame, not independent proof that data is durable on the storage device. The writer must still call `force` according to the application's durability policy.

### Why Are Length, Checksum, and Footer All Needed?

- Length tells the parser how many bytes to read to reach the next record.
- Checksum detects modified or corrupted content.
- Footer detects records that did not finish writing their trailing bytes and confirms the parser is aligned on the exact boundary.
- Sequence detects duplicate, missing, or out-of-order records.

Do not rely solely on newline characters to delimit records if payloads can contain newlines or if encoding might split mid-character. Either a length-prefixed binary format or a properly escaped, checksummed text format can work, as long as the parser can identify boundaries and verify completeness.

## 3. Distinguishing an Incomplete Tail from Corruption

This is the most critical recovery decision. A log can end mid-record due to a crash, or it can be corrupted mid-file due to hardware faults, another program overwriting it, or a writer bug.

| Scan Condition | Handling |
|---|---|
| EOF right on a record boundary | Complete log |
| Fewer bytes remaining than fixed header size | Truncated final header; stop and discard tail |
| Valid header, but EOF before complete payload/checksum/footer | Truncated final record; stop and discard tail |
| Complete header, but invalid magic/version/length | Corruption; stop and report error |
| Complete frame length, but CRC32C mismatch | Corruption; do not auto-skip |
| Complete frame length, but invalid footer | Corruption; do not auto-skip |
| Wrong or skipped sequence | Corruption or wrong log generation; do not auto-skip |

A conservative policy treats a checksum mismatch as corruption even when that record sits at the end of the file. The trailing bytes might have been partially written, or the data might have corrupted after being written. Automatically truncating every trailing checksum error could silently erase a record that was previously acknowledged as valid.

If the format needs to further distinguish certain torn writes, you can add a header checksum, a sequenced footer with a commit marker, or separate commit metadata. Even then, a checksum mismatch on a full-length frame should enter an explicit quarantine/repair workflow rather than being treated as a normal EOF.

### Never Search for the Next Magic to Skip Mid-Log Errors

When a frame mid-file is corrupted, the parser usually no longer knows which subsequent bytes belong to which record. Scanning forward for the next magic bytes and resuming can mistake payload bytes for a header and produce untrustworthy state.

Safe recovery stops at the first invalid frame. Preserve the original file or copy the corrupted region for investigation; recover from backups, checkpoints, or format-aware repair tools. Never silently skip a mid-log record and replay subsequent records as if the event chain were unbroken.

## 4. Record Write Order So Recovery Can Recognize Partial Tails

Writers should write a record in strict framing order:

1. Determine the next sequence and finalize the payload.
2. Compute CRC32C over the header fields and payload.
3. Write the header.
4. Write the entire payload.
5. Write the checksum.
6. Write the footer last.
7. Call `force` per durability requirements before acknowledging the record as durably stored to the caller.

Each `FileChannel.write` call may write only part of the `ByteBuffer`. The writer must loop until the buffer is empty:

~~~java
static void writeFully(FileChannel channel, ByteBuffer source)
        throws IOException {
    while (source.hasRemaining()) {
        int written = channel.write(source);
        if (written == 0) {
            Thread.onSpinWait();
        }
    }
}
~~~

In real applications, the entire append cycle must be protected by a writer serialization mechanism. For multiple threads, use a JVM lock or a single writer thread. For multiple processes, use an inter-process locking mechanism suited to the filesystem. Positioning the channel at EOF and writing the frame must occur inside the same exclusive scope.

If a write fails mid-way, never append the next record directly after the partial fragment. The writer must stop, run recovery under exclusive ownership to locate the last-good offset and truncate the incomplete tail, and only then resume with the next sequence.

## 5. Recovery Algorithm: Replaying up to the Last-Good Offset

Recovery scans from byte offset 0 or from a checkpoint-verified offset. For each record, the parser reads the header first, validates length, and only then allocates the payload buffer. After reading the full frame, it verifies the checksum, footer, and sequence. Only after all verifications pass does it invoke replay.

Key variables:

- `currentOffset`: starting position of the record currently being inspected.
- `lastGoodOffset`: position immediately after the last valid record.
- `expectedSequence`: sequence the next record must carry.
- `fileSize`: log size at the start of the scan.
- `incompleteTail`: indicates EOF cut across the final frame.

~~~mermaid
flowchart TD
    A["Start at lastGoodOffset"] --> B{"More bytes in log?"}
    B -->|No| Z["Recovery complete"]
    B -->|Yes| C{"Full fixed header available?"}
    C -->|No| T["Mark incomplete tail"]
    C -->|Yes| D["Read and validate header"]
    D --> E{"Valid magic, version, sequence, length?"}
    E -->|No| X["Report corruption"]
    E -->|Yes| F{"Enough bytes for payload, CRC, footer?"}
    F -->|No| T
    F -->|Yes| G["Read payload and checksum"]
    G --> H{"Valid CRC and footer?"}
    H -->|No| X
    H -->|Yes| I["Replay record"]
    I --> J["Update lastGoodOffset and sequence"]
    J --> B
    T --> K["Stop replay at last valid record"]
    K --> L{"Exclusive write access held?"}
    L -->|Yes| M["Truncate to lastGoodOffset and force"]
    L -->|No| N["Read-only; block appends until tail is repaired"]
~~~

The prerequisite for truncation is that the writer has stopped and recovery holds exclusive write access to the log. If a writer keeps appending during the scan, file size and content can change between steps, making `lastGoodOffset` unreliable.

### Pseudocode

~~~text
lastGoodOffset = checkpointOffset
expectedSequence = checkpointNextSequence

while currentOffset < fileSize:
    if not enough bytes for header:
        incompleteTail = true
        break

    read header
    validate magic, version, sequence, and payloadLength

    if not enough bytes for payload + checksum + footer:
        incompleteTail = true
        break

    read payload, checksum, and footer
    validate checksum and footer
    replay verified record

    currentOffset += frameLength
    lastGoodOffset = currentOffset
    expectedSequence += 1

if incompleteTail:
    truncate(log, lastGoodOffset)
    force(log)
~~~

For checkpoints, verify that the checkpoint was committed and points to an exact record boundary. Never use an arbitrary offset or a sequence read from an unverified file. If the checkpoint is invalid, fall back to the start of the log or the defined recovery procedure.

## 6. Java Example: Reading Full Bytes and Verifying Checksums

The examples below use Java 17 or later. `FileChannel` supports positional reads, letting you read at an offset without mutating the channel's position. Recovery uses positional reads so offset math stays explicit and independent of implicit position state.

### Constants and Result Types

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.zip.CRC32C;

final class AppendLogRecovery {
    private static final int MAGIC = 0x4A4C4F47;         // JLOG
    private static final int FOOTER_MAGIC = 0x454E4421; // END!
    private static final short FORMAT_VERSION = 1;

    private static final int HEADER_BYTES =
        Integer.BYTES + Short.BYTES + Long.BYTES + Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;
    private static final int FOOTER_BYTES =
        Integer.BYTES + Long.BYTES;

    private static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    @FunctionalInterface
    interface RecordConsumer {
        void accept(long sequence, byte[] payload) throws IOException;
    }

    record RecoveryResult(
        long lastGoodOffset,
        long nextSequence,
        long recordsReplayed,
        boolean incompleteTailDiscarded
    ) {}

    static final class CorruptLogException extends IOException {
        CorruptLogException(String message) {
            super(message);
        }
    }
}
~~~

Sequences in this example start at 1. If the log is segmented or replayed from a checkpoint, the caller passes the verified next sequence as `firstExpectedSequence`.

### Reading a Full Buffer at a Specific Offset

`FileChannel.read` can return fewer bytes than requested. The function below keeps reading until the buffer is full or EOF is reached:

~~~java
static boolean readFully(
        FileChannel channel,
        ByteBuffer target,
        long position) throws IOException {

    while (target.hasRemaining()) {
        int count = channel.read(target, position);

        if (count < 0) {
            return false;
        }

        if (count == 0) {
            Thread.onSpinWait();
            continue;
        }

        position = Math.addExact(position, count);
    }

    return true;
}
~~~

A `false` return means EOF occurred before the buffer filled. It does not mean the checksum failed or the header is invalid. The caller must classify EOF based on where it was reading: missing header, payload, or footer bytes all indicate a truncated final record when no other writer is modifying the file during recovery.

### Computing CRC32C Consistently with the Writer

CRC is computed over `version`, `sequence`, `payload length`, and `payload`. Writer and reader must use the exact same byte order and field order:

~~~java
static int checksum(
        short version,
        long sequence,
        int payloadLength,
        byte[] payload) {

    ByteBuffer input = ByteBuffer.allocate(
        Short.BYTES + Long.BYTES + Integer.BYTES + payload.length
    ).order(ByteOrder.BIG_ENDIAN);

    input.putShort(version);
    input.putLong(sequence);
    input.putInt(payloadLength);
    input.put(payload);

    CRC32C crc = new CRC32C();
    crc.update(input.array(), 0, input.position());
    return (int) crc.getValue();
}
~~~

CRC32C detects accidental corruption with high probability, but is not an authentication code against intentional tampering. If the log resides in an environment where an adversary can modify content, a MAC or digital signature with separately managed keys is required.

### Scanning the Log and Truncating an Incomplete Tail

The method below illustrates a conservative policy:

- EOF inside the header or the rest of the frame is treated as an incomplete tail.
- A complete header with invalid magic, version, sequence, or length is corruption.
- A full-length frame with an invalid CRC32C or footer is corruption.
- A record is replayed only after all checks pass.
- When an incomplete tail is encountered, truncate to the offset after the last valid record and force file metadata changes.

~~~java
static RecoveryResult recover(
        Path logPath,
        long firstExpectedSequence,
        RecordConsumer consumer) throws IOException {

    Objects.requireNonNull(logPath, "logPath");
    Objects.requireNonNull(consumer, "consumer");

    if (firstExpectedSequence < 1) {
        throw new IllegalArgumentException(
            "firstExpectedSequence must be greater than 0"
        );
    }

    try (FileChannel channel = FileChannel.open(
            logPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long fileSize = channel.size();
        long offset = 0;
        long expectedSequence = firstExpectedSequence;
        long recordsReplayed = 0;
        boolean incompleteTail = false;

        while (offset < fileSize) {
            long remaining = fileSize - offset;

            if (remaining < HEADER_BYTES) {
                incompleteTail = true;
                break;
            }

            ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, header, offset)) {
                incompleteTail = true;
                break;
            }

            header.flip();

            int magic = header.getInt();
            short version = header.getShort();
            long sequence = header.getLong();
            int payloadLength = header.getInt();

            if (magic != MAGIC) {
                throw new CorruptLogException(
                    "Invalid magic at offset " + offset
                );
            }

            if (version != FORMAT_VERSION) {
                throw new CorruptLogException(
                    "Unsupported version at offset " + offset
                );
            }

            if (sequence != expectedSequence) {
                throw new CorruptLogException(
                    "Non-contiguous sequence at offset " + offset
                );
            }

            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
                throw new CorruptLogException(
                    "Invalid payload length at offset " + offset
                );
            }

            long frameLength = (long) HEADER_BYTES
                + payloadLength
                + CHECKSUM_BYTES
                + FOOTER_BYTES;

            if (remaining < frameLength) {
                incompleteTail = true;
                break;
            }

            long payloadOffset = Math.addExact(offset, HEADER_BYTES);
            byte[] payload = new byte[payloadLength];

            if (!readFully(
                    channel,
                    ByteBuffer.wrap(payload),
                    payloadOffset)) {
                incompleteTail = true;
                break;
            }

            long checksumOffset = Math.addExact(
                payloadOffset,
                payloadLength
            );

            ByteBuffer checksumBuffer = ByteBuffer.allocate(CHECKSUM_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, checksumBuffer, checksumOffset)) {
                incompleteTail = true;
                break;
            }

            checksumBuffer.flip();
            int storedChecksum = checksumBuffer.getInt();

            long footerOffset = Math.addExact(
                checksumOffset,
                CHECKSUM_BYTES
            );

            ByteBuffer footer = ByteBuffer.allocate(FOOTER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, footer, footerOffset)) {
                incompleteTail = true;
                break;
            }

            footer.flip();
            int footerMagic = footer.getInt();
            long footerSequence = footer.getLong();

            int actualChecksum = checksum(
                version,
                sequence,
                payloadLength,
                payload
            );

            if (storedChecksum != actualChecksum) {
                throw new CorruptLogException(
                    "CRC32C mismatch at offset " + offset
                );
            }

            if (footerMagic != FOOTER_MAGIC
                    || footerSequence != sequence) {
                throw new CorruptLogException(
                    "Invalid footer at offset " + offset
                );
            }

            // Replay only after the entire frame is verified.
            consumer.accept(sequence, payload);

            offset = Math.addExact(offset, frameLength);
            recordsReplayed = Math.addExact(recordsReplayed, 1);

            try {
                expectedSequence = Math.addExact(sequence, 1);
            } catch (ArithmeticException overflow) {
                throw new CorruptLogException(
                    "Sequence overflow after offset " + offset
                );
            }
        }

        if (incompleteTail) {
            channel.truncate(offset);
            channel.force(true);
        }

        return new RecoveryResult(
            offset,
            expectedSequence,
            recordsReplayed,
            incompleteTail
        );
    }
}
~~~

In production code, `readFully` and `checksum` live in the same class or a shared helper used by the writer as well. The example opens the log with `READ` and `WRITE` because it performs truncation. If you want a read-only audit, use a `READ`-only variant that returns `lastGoodOffset` and `incompleteTailDiscarded`, then let a write-privileged repair step perform truncation afterward.

Critical requirement: the caller must hold a stable exclusive lock before calling `recover`. Do not rely on in-JVM locks alone if other processes can open the log. `FileLock` is typically advisory and its behavior depends on the filesystem/provider; all writers must adhere to the same locking protocol.

### Replay Callbacks Must Have Explicit Semantics

`RecordConsumer` can update in-memory state, build an index, or feed events into a reducer. The callback only receives payloads after the frame has been verified, yet the callback itself can still fail mid-execution while applying business logic.

Therefore:

- Replay should be safely repeatable from a checkpoint or initial state.
- If the callback writes to another system, use an idempotency key derived from the log ID and sequence.
- Never advance the checkpoint before the corresponding state has been committed.
- If the callback throws an `IOException`, halt recovery and do not truncate the log merely because the callback failed.
- On restart, replay may revisit the last record applied before the crash; the reducer or checkpoint must handle that scenario.

There is no way for reading a single record to automatically form an atomic transaction between a log and an external database. You must design checkpoints, idempotency, or a transaction protocol across that boundary.
