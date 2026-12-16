# Keeping Validation, Backup, and Restore Sharing the Same Format Rules

A file store typically has multiple data-reading paths: the application reads records to serve requests, a validator scans files to detect corruption, backup reads generations to create copies, and restore reads backups to rebuild the store. If each path defines its own header offsets, versions, lengths, checksums, or compatibility rules, they can reach contradictory conclusions. The validator might accept a file that restore rejects; backup might skip records the application needs; restore might interpret bytes under a different version than the writer used.

The solution is defining a single format contract and sharing parsers, bounds, checksum rules, schema policies, and conformance test fixtures across all consumers. Validators, backup tools, and restore tools serve distinct operational goals, yet must agree on how bytes are interpreted. Backup must preserve committed artifacts; restore must verify artifacts before publishing; and the validator must report the exact failures readers and restore will encounter.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module: designing durable file persistence in Java using `Path`, `Files`, record formats, and directory organization. The format contract must align with atomic writes, forcing, integrity verification, versioning, backups, and crash recovery so operational tools never inadvertently alter data meaning.

After this lesson, you will be able to:

- Design a format contract as the authoritative source for writers, readers, validators, backup, and restore.
- Standardize byte order, magic bytes, versions, headers, record framing, and checksum coverage.
- Use size limits and streaming parsers to prevent unbounded allocations.
- Distinguish structural, integrity, schema, and business invariant validation.
- Establish explicit version compatibility policies.
- Back up committed files/generations without unintended byte modifications.
- Write backup manifests recording sizes, digests, format versions, and dependencies.
- Restore into staging, validate, and publish via safe commit points.
- Build a shared conformance fixture suite for all tools.
- Test corruption, version mismatches, partial writes, backup chains, and recovery.

## 1. One Format Contract, Multiple Consumers

The format contract is the specification and implementation defining exactly what every byte means. Components that must share the contract:

| Component | Responsibility |
| --- | --- |
| Writer | Produce bytes matching a supported format and version |
| Reader | Parse bytes according to contract and bounds |
| Validator | Check the exact same framing, versions, checksums, and schemas |
| Backup | Select committed artifacts, copy, and verify per contract |
| Restore | Verify backups, re-parse format, and rebuild the store with exact semantics |
| Recovery | Select consistent generations, checkpoints, and log ranges |
| Migration | Convert format versions safely while preserving rollback sources |

Never let validators, backup tools, and restore tools duplicate offsets or checksum algorithms with separate constants. All of them should invoke a shared format library or a tested reference implementation.

## 2. Separating the Format Contract from the Application Model

The on-disk format is a durable persistence protocol. Domain objects evolve with application needs, while byte formats require independent versioning and compatibility rules.

For instance, a `UserRecord` class may be renamed or split across multiple classes without requiring changes to the on-disk record schema.

Separate:

- Domain model: objects used by business logic.
- Storage DTOs: data structures mapped to the format.
- Format codec: byte encoding and decoding.
- Validation policy: enforced limits and invariants.
- Backup/restore orchestration: selecting artifacts, copying, and publishing.

Never serialize arbitrary domain object graphs as a long-term format. An explicit format allows restore tools to read data even after application class models change.

## 3. A Testable Format Specification

The specification must document:

- Magic bytes and file type.
- Major/minor format versions.
- Byte order.
- Header length and required fields.
- Record types, flags, and record lengths.
- String encodings.
- Checksum algorithm and exact hashed byte ranges.
- Maximum file, record, string, and collection sizes.
- Policies for unknown fields and records.
- Compression/encryption envelopes if used.
- Commit markers, manifests, and dependencies.

Every field must specify its offset or order, width, signedness, byte order, and semantics. Avoid vague wording such as “length is the byte size of the record” without stating whether it includes headers or checksums.

The specification should include golden byte fixtures so Java code, operational utilities, and other implementations verify identical outputs.

## 4. File Layout Example

A record store file might use this illustrative layout:

| Field | Size | Rule |
| --- | ---: | --- |
| Magic | 4 bytes | Identifies file type |
| Major version | 2 bytes | Incremented on incompatible format changes |
| Minor version | 2 bytes | Backward-compatible additions per policy |
| Header length | 4 bytes | Covers defined header fields |
| Flags | 4 bytes | Declared feature bits |
| Payload length | 8 bytes | Payload bytes excluding header |
| Header checksum | 4 bytes | Checksum over the designated header range |
| Payload | N bytes | Sequence of framed records |

This is only an example. Other systems may use footers or external manifests. What matters is that every consumer applies the same definitions for offsets, lengths, versions, and checksums.

## 5. Fixed Byte Order and Numeric Types

Java `ByteBuffer` defaults to `BIG_ENDIAN`, yet code should set it explicitly so formats never depend on buffer state:

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

The specification must define:

- Whether integers are signed or unsigned.
- 2/4/8-byte widths.
- Byte order.
- Representations for enums and flags.
- Handling of reserved values.

Never write Java object memory layouts directly to files. In-memory layouts are unstable across JDKs, architectures, and application versions.

## 6. Record Framing

A payload may contain sequential records. Each record needs unambiguous boundaries:

    +------------+-------+------------+--------------+----------+
    | type (1B)  | flags | length (4B)| sequence (8B)| payload  |
    +------------+-------+------------+--------------+----------+
                                                        |
                                                        v
                                                checksum (4B)

The specification must state whether `length` covers only `payload` or the full record, which fields `checksum` covers, and whether records have alignment or padding.

Framing enables parsers to detect truncated records, invalid lengths, and trailing garbage. Never rely solely on reading until EOF when the format must distinguish valid EOF from a truncated final record.

## 7. Size Limits Are Part of Format Policy

Parsers must validate limits before allocating memory:

- Maximum file size.
- Maximum header length.
- Maximum record length.
- Maximum record count.
- Maximum string/byte field length.
- Maximum nesting depth for nested payloads.
- Maximum total decoded bytes.

Example:

    final class FormatLimits {
        static final long MAX_FILE_BYTES = 1L << 30;
        static final int MAX_HEADER_BYTES = 4096;
        static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;
        static final long MAX_RECORDS = 10_000_000L;
    }

These numbers are illustrative. Real limits must reflect workload, memory budgets, backup sizes, and threat models. Validators and restore must share identical limits or an explicitly versioned policy; never make a validator more permissive than the production reader.

## 8. Streaming Parsers and Length Checks Before Allocation

Never read a length from a file and immediately allocate a byte array without validation:

    int length = input.readInt();
    byte[] payload = new byte[length];

If `length` is negative, excessive, or overflows when adding headers/checksums, the parser can crash or over-allocate.

Safe sequence:

1. Read the full fixed header.
2. Parse magic, version, flags, and length.
3. Validate length against bounds.
4. Check size additions for integer overflow.
5. Verify enough remaining bytes exist per framing when file size is known.
6. Stream payload in bounded chunks or buffers.
7. Compute checksums incrementally while reading.
8. Verify record boundaries and EOF policy.

Streaming lets validators and backups process large files with bounded memory.

## 9. One Shared Parser for Validator and Restore

Design a shared format reading API:

    interface FormatReader {
        FileHeader readHeader(ReadableByteChannel channel)
            throws IOException;

        void readRecords(
            ReadableByteChannel channel,
            FileHeader header,
            RecordConsumer consumer
        ) throws IOException;
    }

The validator can pass a consumer that counts records and checks invariants. Restore can pass a consumer that writes records into a staging store. Both get identical framing, length, and checksum behavior.

If restore adds semantic checks, it layers them after parsing; it must never reinterpret byte layouts independently.

## 10. Distinguishing Validation Layers

Validation should be layered:

| Layer | Checks | Example failure |
| --- | --- | --- |
| Container/file | Magic, version, header length | Wrong file type |
| Structural | Record framing, length, EOF | Truncated record |
| Integrity | CRC/digest/signature | Modified bytes |
| Schema | Fields/types/required features | Unsupported version |
| Logical | Sequences, references, uniqueness | Duplicate record ID |
| Transactional | Commit markers, checkpoints, WAL continuity | Uncommitted transaction |
| Operational | Dependencies, keys, manifests, permissions | Cannot restore/cut over |

A file with a valid checksum can still contain logically invalid records. A parseable file may still belong to an uncommitted transaction.

## 11. Checksum Coverage Must Match Everywhere

Checksums are meaningful only if every consumer hashes the exact same byte ranges:

- Does the header checksum cover magic, version, and length?
- Does the record checksum cover type, flags, sequence, and payload?
- Does the file digest include the footer?
- Does the manifest digest cover file names and generation IDs?

Specify the algorithm, byte order of checksum fields, and comparison rules.

CRC32C works well for detecting accidental corruption cheaply. SHA-256 provides stronger content digests. MACs or digital signatures are required when authenticating origin or defending against deliberate tampering. Never call a CRC a signature, and never treat a checksum stored beside a file as defense against an attacker who can modify both.

## 12. Shared Checksum Implementation

Do not copy checksum formulas across validator, backup, and restore modules. Provide one shared helper or codec:

    interface DigestCalculator {
        void update(ByteBuffer bytes);
        byte[] finish();
    }

The helper must standardize:

- Algorithm and provider.
- Covered byte ranges.
- Reset/reuse rules.
- Digest length.
- Manifest encoding format.
- Constant-time comparison when digests act as authentication tags.

For plain CRCs detecting random corruption, constant-time comparison is usually unnecessary; for MACs or authentication tags, use constant-time comparison APIs to prevent timing leaks.

## 13. Format Versioning and Compatibility Policy

Define major and minor semantics explicitly:

- Major version: incompatible changes; older readers must reject.
- Minor version: strictly compatible additions per published rules.
- Feature flags: enable specific capabilities; readers must reject unrecognized required flags.

Never assume a newer version is always readable. Readers must verify versions before parsing payloads.

Policy example:

| Reader | File | Outcome |
| --- | --- | --- |
| v1 | v1 | Read normally |
| v1 | v2 major | Reject explicitly |
| v2 | v1 | Read via compatibility adapter if supported |
| v2 | v2 minor with new optional field | Skip field per rules if permitted |
| v2 | Unknown required feature | Reject |

Validators, backup, and restore must report consistent compatibility statuses. Backups may archive older-version bytes without interpreting payloads, yet restore requires a compatible reader or migration before opening the store.

## 14. Unknown Fields and Unknown Records

The specification must distinguish:

- Unknown optional fields: may be skipped if framing/lengths permit.
- Unknown required fields: must reject because the reader cannot preserve semantics.
- Unknown record types: skip only when the format declares them optional and irrelevant to transactions/invariants.
- Unknown feature flags: reject if marked required.

Never silently ignore unknown records just so a validator reports PASS. Doing so could allow restore to discard data required by newer application versions.

## 15. Canonical Encoding and Deterministic Output

If the same logical state can encode into multiple byte representations, file checksums can differ even for logically identical data. This affects deduplication, signatures, golden fixtures, and backup comparisons.

When deterministic encoding is needed, specify:

- Field ordering.
- Record ordering when no natural sequence exists.
- String/Unicode normalization.
- Encoding of null/empty/default values.
- Floating-point formatting rules if any.
- Rules for reserved bits and padding.

Never reorder records if ordering carries transactional or replay meaning.

## 16. Structural Validation Does Not Replace Business Invariants

After parsing, verify:

- Unique record IDs.
- Sequences increment per rules.
- References point to existing records.
- Indexes match authoritative records.
- Tombstones and versions do not conflict.
- Checkpoints do not exceed applied logs.
- Transaction commit markers cover the right records.

The validator uses the same format reader yet must also receive the same logical validation rules restore enforces before publishing. If a validator only parses framing, name its result `STRUCTURE_VALID` rather than `STORE_VALID`.

## 17. Backups Must Define Exactly What Is Copied

A backup may take different forms:

- Byte-level copy of an immutable generation.
- Consistent multi-file snapshot.
- Logical export of parsed records.
- Full backup plus incremental/WAL archives.

These are not equivalent. Byte copies preserve committed artifact bytes verbatim. Logical exports generate new artifacts under an export schema and require separate validation.

Never call a copy of a file actively mutated by a writer a consistent backup. Backups must pin generations or use snapshot barriers/consistent cuts per protocol.

## 18. Byte-Preserving Backups Never Reserialize

For a byte-level backup:

1. Select a committed generation from the manifest.
2. Pin the generation so cleanup cannot delete it during copying.
3. Copy bytes to backup staging.
4. Compute digests of both source and destination.
5. Verify sizes and digests match.
6. Write the backup manifest.
7. Force artifacts and manifest per durability contract.
8. Publish the backup set via a commit point.
9. Release the pin once the backup commits.

Never parse and reserialize inside a byte-preserving backup path. Reserialization can alter field order, padding, encoding, or versions and break byte-for-byte comparison with the source.

## 19. Backup Manifests Are Part of the Format Contract

A backup manifest should record:

- Backup set ID and manifest format version.
- Store ID and generation ID.
- Relative file paths, sizes, and digests.
- Original file format major/minor versions.
- Checkpoint/LSN and WAL range.
- Dependencies between snapshots and log segments.
- Compression/encryption algorithms and key identifiers.
- Tool/application version that produced the backup.
- Timestamp and verification status.

Manifests need checksums or signatures per the threat model. If an attacker could alter both artifacts and the manifest together, plain digests do not authenticate origin; consider signing manifests or keeping catalogs in a separate trust domain.

## 20. Backup Artifacts vs. Backup Envelopes

When compressing or encrypting backups, separate:

- Original format: the file store's bytes.
- Backup envelope: compression, encryption, nonce/IV, key ID, and envelope version.
- Backup manifest: relationships among artifacts, source generation, and recovery metadata.

Typical pipeline:

    original bytes -> compress -> encrypt -> backup object

Restore runs in reverse:

    backup object -> authenticate/decrypt -> decompress -> original bytes

Verify digests of encrypted objects and digests of original bytes at their respective layers. Never compare a ciphertext digest against an internal checksum of the original file.

## 21. Validators Must Verify to the Level Backup/Restore Promise

Define explicit result levels:

| Status | Meaning |
| --- | --- |
| `STRUCTURE_VALID` | Headers and framing valid |
| `INTEGRITY_VALID` | Checksums/digests pass |
| `SCHEMA_SUPPORTED` | Versions and features supported |
| `LOGIC_VALID` | Record/store invariants pass |
| `RECOVERY_READY` | Dependencies and WAL/checkpoints sufficient to restore |

Never use a single boolean `valid=true` across all levels. Backup catalogs must distinguish “copied” from “verified”; restore must know whether a store can actually open rather than merely decrypt bytes.

## 22. Restore Must Share Parsers and Limits

Restore should invoke the shared format reader and validator:

1. Verify the backup manifest.
2. Verify artifact digests.
3. Decrypt/decompress into staging within bounds.
4. Check original file sizes.
5. Parse headers/versions with the shared reader.
6. Validate record framing and checksums.
7. Verify schema and logical invariants.
8. Replay WAL if needed.
9. Verify transaction/checkpoint consistency.
10. Publish the generation once all checks pass.

Never make the restore parser more permissive than the production validator. If restore must support legacy versions, register and test compatibility adapters explicitly.

## 23. Restore Staging and Atomic Publishing

Never extract directly over an active store:

    backup source
        |
        v
    isolated staging directory
        |
        v
    decrypt / decompress
        |
        v
    shared format validation
        |
        v
    WAL replay and invariant checks
        |
        v
    force and write manifest
        |
        v
    atomic publish / CURRENT switch

Staging requires sufficient free space and must reside on a `FileStore` compatible with the commit strategy. When publishing uses atomic moves, source and target must share the same filesystem per verified capabilities. Never delete the active store before staging is verified and committed.

## 24. Shared Code: FormatSpec

An immutable class can hold shared constants and limits:

    final class FormatSpec {
        static final byte[] MAGIC = {
            'F', 'S', 'T', 'R'
        };
        static final int MAJOR = 1;
        static final int MINOR = 0;
        static final ByteOrder BYTE_ORDER = ByteOrder.BIG_ENDIAN;
        static final int HEADER_BYTES = 28;
        static final long MAX_FILE_BYTES = 1L << 30;
        static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;

        private FormatSpec() {}
    }

This illustrates where the contract lives. In production, prevent callers from mutating the `MAGIC` array by returning defensive copies or using individual byte constants. Each version needs its own spec/codec instead of mutating shared constants and breaking older readers.

## 25. Shared Code: Reading Complete Buffers and Checking Record Lengths

A helper to fill a fixed-size buffer:

    static void readFully(
            ReadableByteChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("Truncated record");
            }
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

After parsing length:

    if (recordLength < 0
            || recordLength > FormatSpec.MAX_RECORD_BYTES) {
        throw new IOException("Record length out of bounds");
    }

Before summing sizes:

    long total = Math.addExact(
        headerLength,
        Math.addExact(recordLength, checksumLength)
    );

`Math.addExact` catches integer overflow. For large files, prefer streaming payloads rather than allocating a single byte array the size of the entire file.

## 26. Shared Code: Categorized Validation Results

Never return a lone boolean:

    enum ValidationLevel {
        STRUCTURE,
        INTEGRITY,
        SCHEMA,
        LOGICAL,
        RECOVERY_READY
    }

    final class ValidationReport {
        final ValidationLevel highestLevel;
        final List<ValidationIssue> issues;

        ValidationReport(
                ValidationLevel highestLevel,
                List<ValidationIssue> issues) {
            this.highestLevel = highestLevel;
            this.issues = Collections.unmodifiableList(
                new ArrayList<>(issues)
            );
        }
    }

`ValidationIssue` should include a stable error code, file/record ID, byte offset, and severity. Never place sensitive payloads into messages. Consumers can branch on codes, yet must never reinterpret the byte format independently.

## 27. Shared Library or Shared Executable?

Two models exist:

**Shared library:** the application, validator, backup, and restore all depend on the same codec/validation module. Pros: type-safe with no cross-process drift; requires keeping dependency versions aligned.

**Reference validator executable/service:** tools submit artifacts to a canonical validator. Pros: centralized policy; requires managing service versioning, availability, trust boundaries, and large-file handling.

You can combine both: a shared library for codecs/parsers plus a mandatory conformance test suite across all consumers. Avoid copy-pasting implementations across repositories.

## 28. Schema Evolution and Migration

When changing the format:

1. Create a new version/spec.
2. Define the compatibility matrix.
3. Add readers or adapters for older versions if needed.
4. Add golden fixtures for both old and new versions.
5. Test validator, backup, and restore against all fixtures.
6. Run migrations on a copy.
7. Validate output using the new-version reader.
8. Publish the new generation past a commit point.
9. Retain source backups per retention policy.

Never let backup tools upgrade format versions while copying. Byte-preserving backups preserve sources verbatim; migration is a separate operation with explicit output formats and provenance.

## 29. Shared Compatibility Matrix

Maintain a versioned policy table:

| Format | App reader | Validator | Backup | Restore |
| --- | --- | --- | --- | --- |
| v1 | Read/write per policy | Validate v1 | Copy v1 | Restore v1 |
| v2 | v1 adapter if supported | Validate v1/v2 | Byte-copy version | Restore v2 or migrate |
| Unknown major | Reject | Unsupported | May archive opaquely if policy permits | Never publish |
| Unknown required feature | Reject | Reject | Do not report verified | Reject |

Opaque backups of an unrecognized format can only be labeled `archived`/`copied`, never semantically verified. Record that distinction explicitly in the catalog.

## 30. Golden Fixtures and Conformance Suites

Build canonical fixtures:

- Minimal valid file.
- Multi-record file.
- Every supported record type.
- Every major/minor version.
- Optional fields and features.
- Unknown optional vs. unknown required items.
- Valid and invalid checksums.
- Truncations at header, record, and footer boundaries.
- Negative lengths, overflows, and out-of-bounds lengths.
- Out-of-order record sequences.
- Files with trailing bytes under each EOF policy.

Each fixture has an expected outcome and digest checked into test source control. Writers, validators, backup, and restore must run the same fixture suite or equivalent contract tests.

## 31. Independent Round-Trip Tests

Round-trip:

    logical records
        -> writer
        -> file bytes
        -> validator
        -> backup
        -> restore
        -> reader
        -> logical records

Compare outputs against an independent oracle derived from the input fixtures rather than invoking the same serializer to generate expected outputs. If writer and reader share a bug, a naive self-round-trip still passes.

Verify:

- Logical records and sequences.
- File sizes and digests for byte-preserving backups.
- Manifests and dependencies.
- Checkpoint and WAL replay.
- Post-restore business invariants.

## 32. Corruption and Mutation Tests

Controlled byte mutations:

- Corrupt magic/version.
- Alter header length or payload length.
- Alter types or flags.
- Truncate files at every boundary.
- Mutate payloads without updating checksums.
- Mutate checksums.
- Append trailing bytes.
- Duplicate or reorder sequences.

Validator and restore must produce matching outcomes under the same policy. If the validator reports integrity valid while restore rejects the same artifact, that difference must trace to an explicit validation layer—never unexpected behavior.

## 33. Testing That Backups Never Mutate Sources

Before backup:

- Pin the committed generation.
- Record source sizes and digests.
- Record manifest version and checkpoint.

After backup:

- Verify source sizes and digests remain unchanged.
- Verify destination sizes and digests match.
- Verify the backup manifest matches the source version.
- Verify the backup set publishes only after all artifacts are complete.
- Release the pin after commit.

Inject failures during copy, checksum, manifest write, `force`, and publish. Incomplete backups must never appear as complete backups; sources must remain untouched.

## 34. Testing That Restore Enforces the Same Rules as Validator

Run the same artifacts through both validator and restore:

- Valid fixtures pass both at the advertised levels.
- Corrupted fixtures fail at the exact same boundaries.
- Unsupported versions yield identical compatibility statuses.
- Files exceeding limits fail before unbounded allocation.
- Restore never publishes when logical/transactional validation fails.

Restore may add business checks, yet core format and integrity rules must be shared. Reports should separate `STRUCTURE_VALID`, `INTEGRITY_VALID`, `LOGIC_VALID`, and `RECOVERY_READY`.

## 35. Testing Incremental Backups and Dependency Chains

Incremental backups must record base generations and change ranges:

- Base snapshot ID and digest.
- Previous backup ID.
- Start and end WAL/log sequences.
- Segment list and checksums.
- Schema/format version.
- Dependency chain.

Test:

- Missing incremental segment.
- Chain pointing to wrong base.
- WAL gap or overlap.
- Segment with modified digest.
- Applying an incremental backup twice during restore.
- Stopping restore mid-way and retrying.

Restore must detect broken chains and never publish incomplete state. Retries must be idempotent or execute in fresh staging.

## 36. Manifest Integrity and Provenance

The manifest protects relationships among:

- Store/generation IDs.
- File paths and digests.
- Format versions.
- Checkpoints/sequences.
- Backup sets and dependencies.

If the threat model includes attackers able to modify backups, sign manifests with an independently protected key or store catalogs in a separate trust domain. Verify signatures before trusting paths, algorithms, or dependencies listed in the manifest.

Never allow untrusted manifests to dictate arbitrary filesystem paths. Resolve paths strictly beneath the backup root per policy, rejecting traversal and out-of-scope symlinks.

## 37. Compression, Encryption, and Format Boundaries

Set bounds on both sides:

- Ciphertext/object size.
- Plaintext size after decryption/decompression.
- Maximum decompression ratio.
- CPU/time budgets.
- Supported key IDs and algorithms.

A tiny artifact can decompress into massive output. Never allocate based on unverified uncompressed lengths. After decrypting/decompressing, run the shared format parser on the original bytes.

If encryption keys are missing or authentication tags fail, halt restore. Never turn decryption errors into empty files.

## 38. Shared Error Taxonomy

Use stable error codes:

| Code | Meaning | Action |
| --- | --- | --- |
| `FORMAT_MAGIC_INVALID` | Wrong file type | Reject |
| `FORMAT_VERSION_UNSUPPORTED` | Unsupported version | Select compatible reader/migration |
| `FORMAT_LENGTH_INVALID` | Invalid or out-of-bounds length | Reject and preserve evidence |
| `FORMAT_TRUNCATED` | EOF before boundary | Corruption |
| `CHECKSUM_MISMATCH` | Integrity failure | Quarantine/restore |
| `UNKNOWN_REQUIRED_FEATURE` | Reader does not recognize required feature | Reject |
| `SCHEMA_INVALID` | Invalid fields or types | Reject |
| `LOGICAL_INVARIANT_FAILED` | Conflicting logical data | Do not publish |
| `BACKUP_DEPENDENCY_MISSING` | Missing base/log/key | Backup set not restore-ready |
| `RESTORE_PUBLISH_FAILED` | Staging did not commit | Retain active store |

Validator, backup, and restore should emit identical error codes for identical root causes. Log operation ID, file ID, offset, and version; automation must never parse message strings.

## 39. Observability and Audit

Record:

- Format major/minor versions.
- Reader/writer/tool versions.
- File/generation/backup IDs.
- Validation levels and issue codes.
- Bytes scanned/copied/restored.
- Checksum algorithms and digest identifiers.
- Recovery checkpoints and WAL ranges.
- Stage durations and outcomes.
- Manifest signature verification results.

Never log payloads or secrets. For large artifacts, log chunked progress and emit verified status only once the entire file or chain passes all checks.

## 40. Shared Format Contract Checklist

- [ ] Versioned format specification exists with explicit field offsets, lengths, and byte order.
- [ ] Writer, reader, and validator share one codec or reference implementation.
- [ ] Bounds are defined and checked prior to allocation.
- [ ] Checksum coverage and algorithms match everywhere.
- [ ] Policies exist for unknown fields, records, and features.
- [ ] Schema and logical invariants are cleanly layered.
- [ ] Backups select committed generations and pin them while copying.
- [ ] Byte-preserving backups never reserialize sources.
- [ ] Backup manifests record digests, versions, and dependencies.
- [ ] Compression/encryption envelopes have independent limits and versions.
- [ ] Restore verifies artifacts and runs the shared parser.
- [ ] Restore stages in isolation and publishes only after validation passes.
- [ ] Compatibility matrix and migrations are tested.
- [ ] Golden fixtures are shared by validator, backup, and restore.
- [ ] Corruption, truncation, length overflow, and chain gaps are tested.
- [ ] Backup/restore retries and crash recovery are verified.
- [ ] Error codes and validation levels are consistent.
- [ ] Source artifacts remain untouched during backup.

Keeping validators, backups, and restore sharing the same format rules starts with an explicit versioned format contract covering framing, bounds, and integrity rules. Validators and restore must share core parsers and policies; backups must preserve committed artifacts verbatim and emit manifests capturing complete provenance, versions, and dependencies. When every consumer runs against shared conformance fixtures and restore publishes only after integrity, schema, transactional, and invariant checks pass, the system prevents tools from interpreting the exact same data in conflicting ways.
