# Handling Undecodable Data Without Silent Skipping

When reading data from a file, an application must convert bytes into records, and then convert records into data the program understands. This process can fail due to truncated frames, bad checksums, invalid charsets, malformed payload syntax, unsupported schemas, or data violating business rules. If a reader catches the error and skips the record, the application may continue running with missing state without anyone noticing.

An undecodable record is an event that must be classified and recorded. The application must know which record failed, at which stage it failed, whether it can be retried, whether raw bytes can be quarantined, or whether the entire process must stop. Continuing to read is safe only when record boundaries remain trustworthy and business semantics permit processing the remaining data.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, data integrity relies on framing, charsets, record formats, checksums, schema versioning, recovery, and backups. This lesson focuses on detecting decoding failures, preserving evidence, handling failures intentionally, and preventing corrupted data from being silently skipped.

## 1. Decoding Is a Multi-Step Pipeline

Do not treat decoding as a single call such as converting bytes into a `String`. A durable record typically passes through these stages:

~~~text
File / segment
     |
     v
Read header and framing
     |
     v
Check length and limits
     |
     v
Verify checksum / authentication
     |
     v
Decompress if applicable, with size limits
     |
     v
Decode charset
     |
     v
Parse payload syntax
     |
     v
Validate schema and version
     |
     v
Validate domain rules
     |
     v
Apply record to state
~~~

Each step has different failure modes and recoverability. For example, a charset error indicates the payload bytes are not valid UTF-8; a schema error may indicate a record written by a newer application version; whereas a framing error leaves the reader unable to locate where the next record starts.

Record the failing stage rather than returning a generic message like "could not read data".

## 2. Distinguishing Error Categories

| Error Group | Examples | Typical Meaning | Initial Handling |
|---|---|---|---|
| I/O | Permission denied, device temporarily unavailable | Unable to read bytes from storage | Bounded retry or halt depending on severity |
| Framing | Negative length, truncated header, frame over limit | Cannot reliably determine record boundaries | Halt scan or quarantine remainder |
| Integrity | CRC/hash mismatch | Bytes changed, partially written, or misread | Preserve raw bytes, report error, repair/restore from backup |
| Charset | Malformed or unmappable UTF-8 | Bytes invalid under declared encoding | Do not silently substitute characters |
| Syntax | Malformed JSON/XML/CSV | Payload violates declared grammar | Quarantine record if boundaries are trustworthy |
| Schema | Unsupported version or field | Reader does not understand writer's format | Run migration/compatible reader or defer |
| Domain validation | Empty ID, disallowed negative number | Payload parsed cleanly yet fails business rules | Reject/quarantine per policy |
| Semantic conflict | Duplicate sequence, missing reference | Record conflicts with committed state | Halt or handle per explicit business rules |

Not every error is corruption. A record carrying a newer schema version may be completely valid even though the current reader does not support it yet. Conversely, a cleanly decoded UTF-8 string can still contain invalid business data.

## 3. Do Not Use Replacement Mode to Mask Invalid Bytes

Java can construct a `String` from bytes using a charset:

~~~java
String value = new String(bytes, StandardCharsets.UTF_8);
~~~

This constructor can replace malformed byte sequences with the replacement character `U+FFFD`. That helps for non-critical text display, yet is dangerous when reading durable data: two different byte payloads can collapse into the same string after substitution, obscuring the original error.

For records requiring exact preservation, use `CharsetDecoder` configured to report errors on invalid bytes. Never use `REPLACE` or `IGNORE` unless the format explicitly permits data loss.

## 4. Strict UTF-8 Decoding in Java

The following example configures the decoder to throw errors on malformed or unmappable UTF-8 input:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

A new decoder is created per decode call because `CharsetDecoder` is not designed for concurrent use across threads. If reusing a decoder, reset it properly and guarantee no concurrent access.

If the format declares a charset other than UTF-8, use that exact charset with the same `REPORT` policy. Never guess encodings based on display text or the host's default locale.

## 5. Charset Must Be Part of the Format

A text-bearing record needs an explicitly specified encoding. Example:

~~~text
magic        : 4 bytes
format       : 2 bytes
sequence     : 8 bytes
payloadLength: 4 bytes
charsetId    : 1 byte
payload      : N bytes
checksum     : 4 bytes
~~~

Format rules must specify:

- Whether the charset is fixed for the whole log or selected per record via `charsetId`.
- That length is measured in bytes, not character counts.
- Byte order for numeric fields.
- Which fields the checksum covers.
- Whether a BOM is allowed.
- Rules for handling malformed bytes.
- Schema version and cross-version compatibility rules.

If the format mandates UTF-8, readers must decode strictly as UTF-8. Do not try UTF-8 and automatically fall back to Windows-1252 or the OS default charset on error; doing so can disguise corruption as seemingly valid data.

## 6. Verify Framing and Checksum Before Parsing

Before decoding the payload, the reader must verify:

1. The full header has been read.
2. Magic and format version are supported.
3. Length is non-negative and within configured bounds.
4. Both payload and checksum have been fully read.
5. The checksum matches the bytes defined by the format.

If a frame lacks enough bytes at the end of the file, it may be an incomplete tail write. If an invalid length appears mid-log, the reader may have lost the ability to locate the next record boundary. These two cases must not be handled identically.

CRC32C or similar checksums detect accidental errors; they do not authenticate origin or protect against someone intentionally editing data and recomputing the checksum. When authentication is required, use MACs or signatures with proper key design.

## 7. Distinguishing Record Errors from I/O Errors

An `IOException` during reading does not necessarily mean the payload is malformed. Causes include:

- The file was deleted or renamed while the reader had it open.
- Permissions or ACLs changed.
- The storage device returned a transient error.
- The filesystem disconnected.
- The file was truncated by another process.
- The reader read the header but failed while reading the payload body.

Retries are appropriate only for errors identified as transient and when the read operation can be safely repeated. Never retry infinitely on a record with a bad checksum or malformed charset; the exact same input bytes will continue failing.

If an I/O error leaves the reader unsure which offset was reached, do not advance the checkpoint by guesswork. Close the channel, reopen per protocol, and verify offset/sequence before resuming.

## 8. How Charset, Syntax, Schema, and Domain Errors Differ

A payload can progress through layers like this:

~~~text
Bytes:        valid
UTF-8:        valid
JSON syntax:  valid
Schema v9:    reader only supports up to v7
Domain:       not yet checked
~~~

This is not a byte-level error. The reader may need an upgrade or a matching migration. Forcing an older schema parser on it can drop new fields or misinterpret semantics.

Another example:

~~~text
Bytes:        valid
UTF-8:        valid
JSON syntax:  valid
Schema v3:    supported
Domain:       accountId is empty, invalid
~~~

This is a validation error. Successful parsing does not grant permission to apply the record to state.

Attach errors to the exact failing stage so operators know whether to fix the writer, decoder, schema migration, or source data.

## 9. Unknown Versions and Forward Compatibility

When a reader encounters an unfamiliar schema or record type:

- Do not assume corruption if the format permits newer versions.
- Do not decode using a similar schema while dropping unrecognized fields.
- Preserve the raw frame and metadata so a newer reader can process it later.
- Halt replay if the record affects the state of subsequent records.
- Skip an unknown type only when the protocol explicitly defines it as non-state-mutating and the skip is audited.

Forward compatibility must be designed into the format—for instance, length-prefixed fields, field IDs, version migrations, or unknown-field preservation rules. You cannot create compatibility simply by catching every exception.

## 10. No Silent Skipping: Explicit Disposition Policies

After classifying the error, the application must choose an explicit disposition:

| Policy | When Appropriate | Mandatory Behavior |
|---|---|---|
| `STOP_AND_REPORT` | Record affects state, framing is broken, or commit state is unclear | Halt operation/replay, keep offset, report error |
| `RETRY` | I/O error identified as transient | Bounded retry with backoff, keep checkpoint unchanged |
| `QUARANTINE` | Trustworthy boundaries, faulty record can be isolated | Durably store raw bytes and metadata before advancing |
| `DEFER_UNSUPPORTED` | Newer unsupported schema/type | Retain record, flag incompatible reader version |
| `SKIP_WITH_AUDIT` | Only when business allows record loss and sequences stay intact | Write skip marker, reason, offset, and degraded status |
| `REPAIR_FROM_SOURCE` | Independent trustworthy data source exists | Recover via verified workflow, never patch bytes in place |

The safe default is stopping or quarantining. `SKIP_WITH_AUDIT` is an exception requiring explicit system-owner authorization; it must never serve as the default handler for every error.

## 11. When Can Reading Continue After an Error?

Continuing may be considered only if all of these conditions hold:

1. The current frame's header and length are valid.
2. The reader can determine the exact offset of the next frame.
3. The faulty record is independent of state built by prior records, or business rules define clear gap handling.
4. Sequences/gaps are recorded without falsifying the checkpoint.
5. Raw bytes and metadata have been durably saved if required by policy.
6. Callers or operators are aware the stream is in a degraded state.

If framing is broken, you do not know whether the next byte is a header or payload. Scanning forward for magic bytes in payloads can mistake matching byte sequences for a new boundary. In that case, halt scanning or quarantine the remainder per protocol.

In a strictly sequenced event log, skipping record `N` and applying `N+1` can corrupt state. Continue only if the application defines how to handle the sequence gap and can prove the resulting state remains valid.

## 12. Preserve Raw Bytes Before Quarantining

When a payload cannot be decoded, do not store only the exception message. Preserve enough evidence to inspect or re-decode with a newer reader:

- Exact raw frame or raw payload.
- Segment path and byte offset.
- Sequence or record ID if readable.
- Declared length and actual length.
- Format/schema/charset version if readable.
- Expected checksum and recomputed checksum.
- Failure stage and exception class.
- Reader build/version and detection timestamp.

Never write sensitive raw payloads into standard application logs. Quarantine storage needs ACLs, encryption at rest, retention, and auditing aligned with the stored data.

If raw frames are huge or contain secrets, store them in a protected quarantine area and log only a fingerprint/hash along with redacted metadata.

## 13. Quarantine Must Complete Before Advancing the Checkpoint

A safe ordering:

~~~text
Read frame at offset N
        |
        v
Detect decode failure
        |
        v
Write raw frame + metadata to quarantine
        |
        v
Force and publish quarantine artifact
        |
        v
Record audit/skip decision per policy
        |
        v
Advance checkpoint only if policy permits
~~~

If the application advances the checkpoint first and writes quarantine afterward, crashing between the two steps can cause the record to be permanently skipped with no remaining evidence.

If writing quarantine fails, keep the checkpoint at its previous position and report the error. On retry, use a deterministic quarantine ID—such as a hash of store ID, segment ID, offset, and raw frame checksum—to avoid creating unbounded duplicates of the same record.

## 14. Metadata for a Quarantine Record

A quarantine envelope might look like:

~~~json
{
  "quarantineVersion": 1,
  "source": {
    "segmentId": "segment-0008",
    "offset": 16384,
    "sequence": 9021
  },
  "decode": {
    "stage": "CHARSET",
    "charset": "UTF-8",
    "readerVersion": "2.4.1",
    "error": "MalformedInputException"
  },
  "integrity": {
    "declaredLength": 128,
    "actualLength": 128,
    "checksumValid": true
  },
  "rawPayload": "base64-encoded-bytes"
}
~~~

This is an illustrative structure; in practice, raw bytes can be stored in a separate binary section to avoid base64 size inflation. Never place secret content inside the `error` field or logs.

## 15. Example: Modeling Failure Context in Java

Example using `record`, requiring Java 16 or later:

~~~java
import java.nio.file.Path;

enum DecodeStage {
    FRAMING,
    CHECKSUM,
    DECOMPRESSION,
    CHARSET,
    SYNTAX,
    SCHEMA,
    DOMAIN
}

record DecodeContext(
        Path source,
        long offset,
        long sequence,
        int declaredLength,
        String formatVersion,
        String charsetName) {}

record DecodeFailure(
        DecodeStage stage,
        DecodeContext context,
        String errorCode,
        String exceptionType) {}
~~~

Failure context should use stable error codes so dashboards and alerts can group failures. Exception messages can vary across JDKs or libraries; do not treat raw message text as a machine-readable error code.

## 16. Wrapping Charset Errors with Context

The example below preserves the cause and attaches record location:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

final class RecordDecodeException extends Exception {
    private final DecodeContext context;
    private final DecodeStage stage;

    RecordDecodeException(
            DecodeContext context,
            DecodeStage stage,
            String message,
            Throwable cause) {
        super(message, cause);
        this.context = context;
        this.stage = stage;
    }

    DecodeContext context() {
        return context;
    }

    DecodeStage stage() {
        return stage;
    }
}

static String decodePayload(
        byte[] payload,
        DecodeContext context) throws RecordDecodeException {

    try {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(payload))
                .toString();
    } catch (CharacterCodingException exception) {
        throw new RecordDecodeException(
                context,
                DecodeStage.CHARSET,
                "Payload is not valid UTF-8",
                exception);
    }
}
~~~

This example assumes the format specifies UTF-8. If charset is stored in the header, resolve it from a defined allowlist of charset IDs; never pass an unvalidated charset name from the payload straight into a decoder.

## 17. Do Not Swallow Everything in One Catch and Continue

Dangerous pattern:

~~~java
try {
    processRecord(record);
} catch (Exception ignored) {
    // Continue to next record.
}
~~~

This pattern erases error type, offset, and commit status. It can also catch programming bugs, configuration errors, or I/O faults and leave the application running in a corrupted state.

Catch exceptions at the boundary capable of deciding policy:

- `CharacterCodingException`: charset error.
- Parser exception: payload syntax error.
- `UnsupportedSchemaException`: reader does not yet support version.
- `ChecksumMismatchException`: integrity error.
- `IOException`: storage or file read error.
- `DomainValidationException`: payload parsed cleanly yet violates business rules.

If no safe disposition can be determined, propagate the error or halt replay instead of swallowing it.

## 18. Sequence, Offset, and Checkpoints

A checkpoint indicates the position up to which the application believes processing finished. For valid records, the checkpoint advances only after state is durably applied per policy. For failed records, the checkpoint advances only once the handling decision has been durably recorded.

A checkpoint may store:

- Segment ID.
- Byte offset immediately following the last processed record.
- Last committed sequence.
- Generation/manifest version.
- Reader/schema version.

Do not store only the count of records read; with variable-length frames, byte offsets are needed to locate exact positions. When segments rotate, checkpoints must bind to the generation so an old offset is never applied to a different file.

If a record is quarantined and policy permits skipping, an audit marker must explicitly record the sequence gap. Never update the checkpoint as though the record applied cleanly.

## 19. Retries and Idempotency

A failure can happen after a record was applied yet before the checkpoint was persisted. On restart, the application may re-read that record. Therefore:

- Apply operations must be idempotent or carry transaction markers.
- Use record ID/sequence to detect already-applied records.
- Quarantine artifacts use deterministic IDs so retries do not create uncontrolled duplicates.
- Audit markers and checkpoints must commit under a consistent protocol.
- An `IOException` after commit may leave the caller uncertain of the outcome; check the transaction ID before re-applying.

Retries cannot fix deterministic data errors. Never infinitely retry malformed UTF-8 or unsupported schema versions; route them to quarantine/defer/stop policies.

## 20. Compressed and Encrypted Data

If payloads are compressed or encrypted, the pipeline needs clear ordering and limits:

- Verify frame length before allocation.
- Verify checksum or authentication tag per format.
- Decrypt per protocol; with authenticated encryption, consume plaintext only after tag verification passes.
- Decompress with output size bounds to defend against decompression bombs.
- Only then decode charset and parse payload.

An authentication failure differs from a charset failure. Never try alternative charsets to "rescue" a payload whose authentication tag failed. Never decompress untrusted data with unbounded output size.

## 21. Schema Migration and Controlled Repair

When failures stem from old/new schema versions, options include:

1. Upgrade the reader to support the version.
2. Apply an explicitly versioned migration function.
3. Retain raw records and await migration tooling.
4. Refuse to open the store if the version is incompatible and no safe migration exists.

Migrations should read old data, write new data into a separate generation, verify it, and publish via the commit protocol. Never patch faulty raw records in place, as doing so destroys evidence and breaks backup alignment.

When restoring from backup, record backup source, checkpoint, and checksums. After restore, run an integrity scan and verify records before allowing writers to resume.

## 22. Observability and Alerting

A durable system should track:

- Decode failures broken down by stage and error code.
- Records quarantined, deferred, retried, or skipped with audit.
- Segment/offset/sequence of the first failure.
- Error rates by schema/reader version.
- Checksum mismatches and framing failures.
- Age of the quarantine backlog.
- Replay halts caused by unknown commit states.
- Checkpoint lag and sequence gaps.

Alerts should distinguish an isolated error in a non-critical record from bursts of framing/checksum failures pointing to storage corruption. Never place raw payloads into metric labels or alerts.

## 23. Runbook When an Undecodable Record Is Detected

1. Record store ID, segment, offset, sequence, and reader version.
2. Identify whether the failure occurred at framing, checksum, charset, syntax, schema, or domain stage.
3. Preserve the raw frame if boundaries are readable.
4. Check whether the same segment shows repeated failures.
5. Compare checksums and bytes against independent backups if available.
6. Identify which writer version and format version produced the record.
7. Apply stop, retry, quarantine, defer, or repair per policy.
8. Never delete raw evidence before verifying restore/repair.
9. After repair, replay from a known checkpoint and verify sequence continuity.
10. Document root cause and required writer/reader fixes.

If multiple consecutive records are corrupted, halt the pipeline and inspect the device/filesystem, copy/restore procedures, serializer, and version compatibility. Never keep skipping record after record merely to lower visible error counts.

## 24. Testing Decode-Failure Handling

Tests should cover:

1. Valid and malformed UTF-8 at start, middle, and end of payload.
2. Invalid byte sequences report errors instead of substituting `U+FFFD`.
3. Unsupported charset ID.
4. Truncated header/length and over-limit length.
5. Bad checksum caught before parsing.
6. Payload with valid UTF-8 yet malformed syntax.
7. Valid syntax yet unsupported schema version.
8. Valid schema yet failing domain validation.
9. Unknown record type deferred or handled per policy.
10. Quarantine write/force/move failure; checkpoint must not advance.
11. Crash after quarantine publish before audit/checkpoint; retry produces no duplicate.
12. Crash after apply before checkpoint; replay does not double-apply.
13. Reader cannot continue when framing loses boundaries.
14. Skip-with-audit produces explicit gap marker and degraded status.
15. Raw bytes in quarantine match the source frame byte-for-byte.
16. Logs and metrics contain no sensitive payloads.

Tests should check both return results and side effects: checkpoints, journals, quarantine artifacts, audit markers, and reader state after failure.

## 25. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using `String` constructor and trusting all chars | Malformed bytes silently turn into `U+FFFD` | `CharsetDecoder` with `REPORT` |
| Guessing charsets on decode errors | Corrupted data can look valid | Charset must be specified by format |
| Catching `Exception` and continuing | Silent data loss and missing state | Classify exceptions and apply explicit disposition |
| Checking syntax only, skipping checksum | Payload may have been altered | Verify integrity before parsing |
| Treating unknown schema as corruption | Version incompatibility mishandled | Defer/migrate per schema policy |
| Quarantining after advancing checkpoint | Evidence can be lost on crash | Persist quarantine durably before checkpoint |
| Infinitely retrying deterministic errors | Wastes resources without progress | Separate retryable from permanent errors |
| Skipping sequenced record and applying next | Replay state can become invalid | Halt or record gap per policy |
| Writing raw payloads to logs | Sensitive data leakage | Protected quarantine, redacted metadata in logs |
| Relying on checksum against tampering | Attacker altering data can recompute checksum | Use MAC/signatures when authenticity is needed |

## 26. Implementation Checklist

- [ ] Format defines framing, byte order, charset, and schema version.
- [ ] Lengths and limits are checked before allocation.
- [ ] Checksum/authentication verified before parsing.
- [ ] Charset decoded using `REPORT` error actions.
- [ ] Errors classified by stage and stable error codes.
- [ ] Retryable I/O separated from deterministic decode failures.
- [ ] Exceptions are never caught and silently ignored.
- [ ] Explicit dispositions defined: stop, retry, quarantine, defer, or skip-with-audit.
- [ ] Continuing occurs only when boundaries and sequence semantics stay trustworthy.
- [ ] Raw frames with offset/sequence/checksum stored in protected quarantine.
- [ ] Quarantine completes before advancing checkpoint.
- [ ] Retries and recovery are idempotent by record/transaction ID.
- [ ] Metrics, alerts, retention, and runbook are in place.
- [ ] Malformed inputs, crash windows, checkpoints, and side effects are tested.

## 27. Self-Check

1. Why is `new String(bytes, UTF_8)` unsuitable for verifying durable UTF-8 payloads?
2. How does a framing failure differ from a charset failure in terms of locating the next record?
3. Why does a valid checksum not prove schema or domain validity?
4. How should an unknown schema version be handled differently from malformed bytes?
5. When is a reader allowed to continue after a faulty record?
6. Why must the raw frame be saved before advancing the checkpoint?
7. What can go wrong if record `N` is skipped and `N+1` is applied in an event log?
8. Which error types suit retries and which do not?
9. Why does quarantine require access controls and avoiding raw payloads in logs?
10. Which states should be verified after a repair or backup restore?

Undecodable data must become an observable, handled outcome—never a swallowed exception. Readers must verify framing and integrity, use the declared charset and schema, classify failures by stage, and select stop, retry, quarantine, defer, or skip-with-audit per policy. Preserving raw bytes and advancing checkpoints only after decisions are durably recorded enables investigation, repair, and replay without losing track of faulty data.
