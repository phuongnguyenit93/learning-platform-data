# Post-Restore Data Reconciliation and Version Verification

Restoring a backup does not end when files are copied back to storage. A set of files may be readable yet missing segments, have mismatched checksums, have drifted generations, lack WAL segments, or contain a schema that the current application version cannot understand. Starting the application immediately after copying can cause the system to serve incomplete data or append new writes onto an unverified state, making recovery even harder.

After restore, both dimensions must be reconciled: whether the data is complete and consistent per the storage protocol, and whether the application version, schema, codecs, and metadata are compatible with the restored data. These checks must run inside an isolated staging area. Only when the manifest, checksums, records, indexes, journal, sequences, and compatibility all pass should the generation be published and the application allowed to resume writing.

This lesson presents the post-restore backup verification workflow for file-based storage in Java. Topics include backup manifests, checksums, WAL/replay, snapshots and generations, reconciling data/index/catalog, checking schemas and applications, handling missing data or version skew, repair, cutover, observability, and crash testing. The objective is to turn restore into an evidence-backed, repeatable process with a clear recovery path.

## 1. Successful copy alone is insufficient for restore

A copy command returning success only proves the copy operation completed at the API level. It does not prove:

- All required files in the backup set were copied.
- The files belong to the same snapshot or generation.
- Bytes on disk match bytes in the backup manifest.
- Files were not truncated or altered between backup and restore.
- The WAL or journal was replayed up to the right recovery point.
- Indexes and metadata point accurately to the data segments.
- Schemas, codecs, compression, and encryption keys remain supported.
- No records are duplicated, lost, or violating business invariants.
- The application can continue writing without corrupting the restored state.

Therefore, distinguish three states:

| State | Meaning |
|---|---|
| Copy complete | Copy operations have finished |
| Storage verified | Files, manifest, checksums, records, and internal relationships are verified |
| Ready to serve | Application is compatible, recovery is complete, and the generation is published |

Never jump directly from copy complete to ready to serve.

## 2. Defining the recovery point and recovery objective

Before restoring, determine the exact state to recover:

- Backup ID or snapshot ID.
- Snapshot timestamp.
- Required base backup and incremental chain.
- WAL/journal segments requiring replay.
- Last confirmed sequence, LSN, transaction ID, or commit index.
- Corresponding data/index/manifest generation.
- Application build and schema version used to produce the data.

RPO (Recovery Point Objective) describes the maximum acceptable data loss in time or commit sequence. RTO (Recovery Time Objective) describes the target duration for the service to resume operation. They are operational targets, not proof that any particular backup is valid.

A restore may select:

| Restore type | Recovery point |
|---|---|
| Snapshot restore | Exact state at a committed snapshot |
| Snapshot + WAL replay | Snapshot plus transactions committed after the snapshot up to a target sequence |
| Point-in-time recovery | State immediately preceding a chosen timestamp/transaction |
| Full generation restore | Complete data, index, and manifest of a published generation |

Never select WAL segments based solely on filenames or approximate timestamps. Use the manifest/sequence chain to determine contiguous segments and the exact database/store identity.

## 3. Separating the staging area from live serving storage

Do not restore over the active directory currently used by the application. Create a staging directory or a new generation:

~~~text
store/
  active/
    CURRENT
    generations/
      gen-41/
  restore-staging/
    restore-2026-12-09-001/
      backup/
      data/
      index/
      wal/
      manifest/
      verification/
  quarantine/
~~~

Staging must have separate permissions and must not be auto-discovered by production readers or writers. Only the restore process and verifier should have write permissions. The live serving application must not open files in staging.

Benefits:

- Inspection and recovery can be run repeatedly without impacting the active generation.
- Staging can be compared directly against the backup manifest.
- Staging can be halted or discarded if verification fails.
- Cutover can proceed by publishing the manifest/pointer per protocol.
- The old generation remains available for rollback within acceptable data-loss limits.

If staging resides on a different filesystem from the active store, atomic move across them may be unsupported. Copy completely to the target filesystem, force, and re-verify before publishing.

## 4. The backup manifest describes the backup set

Each backup set needs an immutable manifest containing at least:

- Backup ID and store ID.
- Backup type: full, incremental, or snapshot.
- Parent/base backup ID.
- Generation and snapshot sequence.
- Schema version and format version.
- Application build or writer compatibility level.
- Codec, compression, and encryption algorithm/key ID.
- File list, logical sizes, and checksums.
- WAL/journal range and segment ordering.
- Creation timestamp, completion state, and signature/MAC if present.

Condensed manifest example:

~~~yaml
backupId: backup-20261209-001
storeId: customer-store-01
kind: incremental
baseBackupId: backup-20261208-004
generation: 42
snapshotSequence: 820000
targetSequence: 824500
schemaVersion: 7
formatVersion: 3
writerBuild: app-5.8.2
codec: json-gzip
encryption:
  algorithm: AES-256-GCM
  keyId: backup-key-17
files:
  - path: data/segment-0042.dat
    size: 8388608
    sha256: 8a...
  - path: index/catalog.idx
    size: 262144
    sha256: 31...
wal:
  firstSequence: 820001
  lastSequence: 824500
  segments:
    - wal/wal-00091.log
    - wal/wal-00092.log
~~~

This is an illustrative schema example, not a standard Java format. Actual manifests must be versioned and origin-authenticated. Never trust a manifest taken from an unauthenticated archive if an attacker could alter both payloads and checksums.

## 5. Authenticating the manifest before reading payloads

Before copying or decrypting:

1. Verify the manifest's digital signature or MAC.
2. Verify the store ID matches the target environment.
3. Verify the backup ID and parent chain.
4. Verify schema/format versions are within supported policy.
5. Verify the encryption key ID is accessible via key management.
6. Verify the file list contains no absolute paths or path traversals.
7. Verify file paths contain no duplicates after canonicalization.
8. Verify file sizes and counts stay within limits.

Checksums only prove that payloads match the supplied checksum values. If an attacker can replace both payloads and the manifest, checksums do not prove origin. A signature/MAC and a trust anchor outside the backup set are required.

## 6. Validating paths inside the backup

A manifest or archive may contain unsafe paths. Never concatenate a path from the manifest onto the staging root and open it directly.

A minimal resolver:

~~~java
import java.nio.file.Path;

static Path resolveManifestPath(Path stagingRoot, String relativeName)
        throws java.io.IOException {
    Path root = stagingRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(relativeName);

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute backup path is forbidden");
    }
    for (Path part : relative) {
        String name = part.toString();
        if (name.isEmpty() || name.equals(".") || name.equals("..")
                || name.indexOf(':') >= 0 || name.indexOf('\\') >= 0) {
            throw new SecurityException("Invalid backup path component");
        }
    }

    Path resolved = root.resolve(relative).normalize();
    if (!resolved.startsWith(root) || resolved.equals(root)) {
        throw new SecurityException("Backup path escapes staging root");
    }
    return resolved;
}
~~~

This is a lexical check; when creating files, use `CREATE_NEW` and `NOFOLLOW_LINKS`, restrict staging directory writes solely to the restore process, and prevent adversaries from swapping parents. Under a threat model where adversaries can concurrently alter directories, use directory-relative operations and a provider supporting `SecureDirectoryStream`, as covered in the storage security section.

## 7. Verifying file count, sizes, and checksums

After copying, compare each file against the manifest:

- File exists.
- It is a regular file per policy.
- Logical size matches.
- SHA-256 or declared checksum algorithm matches.
- No mandatory file is missing.
- No files outside the manifest exist if disallowed by the backup format.
- No duplicate paths or collisions exist.

Streaming SHA-256 example:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int read;
        while ((read = input.read(buffer)) != -1) {
            digest.update(buffer, 0, read);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

This example requires JDK 17 because it uses `HexFormat`. On older JDKs, convert digests to hex strings with a dedicated, tested encoder.

Never read an entire file into `byte[]` just to compute a checksum. Streaming keeps memory stable for large files. For very large files, bound concurrency and buffer sizes so the verifier does not create excessive I/O or memory pressure on the system.

## 8. Re-verifying files after copying

Source and destination hashes must be computed over the exact same snapshot. If the backup source can still mutate, a source hash computed before copying and a destination hash computed after copying can differ because the source changed between reads.

Sound design:

- Backup source is immutable once the manifest commits.
- The manifest records checksums of the finalized snapshot bytes.
- Restore reads only a pinned source or a specific object version.
- The destination is created fresh inside staging.
- After copying, force the destination if durability requires it.
- Re-read the destination to verify its checksum.

If the backup source lives in object storage, use immutable object versions or ETag/version IDs per provider semantics; ETag is not always MD5.

## 9. Reconciling the backup chain

For incremental backups, restoring only the latest incremental file is impossible. You need the entire chain from the base full to the target:

~~~text
Full backup B100
       |
       v
Incremental B101
       |
       v
Incremental B102
       |
       v
Target sequence 824500
~~~

Verify:

- Each incremental points to the right base or parent.
- Store ID and generation lineage remain consistent with policy.
- Sequence ranges are contiguous or any gap is explicitly accounted for.
- No duplicate segments cover the same sequence with different contents.
- No WAL segment is missing between first and last sequence.
- Target sequence does not exceed committed data.
- Every manifest is authenticated and its checksums are valid.

If the chain has a gap, never skip the missing segment and press forward. Either pick an older recovery point, fetch the segment from another replica, or halt the restore and report missing data.

## 10. WAL and journal replay

Snapshots typically reflect state at a sequence `S`. The WAL/journal holds changes after `S`. To recover to target `T`:

1. Restore the snapshot at `S`.
2. Verify the snapshot and checkpoint.
3. Read the WAL in exact sequence order.
4. Discard uncommitted records per protocol.
5. Replay committed transactions up to `T`.
6. Verify the final sequence and commit marker.
7. Create a new checkpoint if required by the recovery protocol.
8. Force required data and metadata.

~~~text
Snapshot at S
    |
    v
Validate snapshot + manifest
    |
    v
Replay committed WAL S+1 ... T
    |
    v
Verify commit sequence == T
    |
    v
Build/rebuild indexes
    |
    v
Verify store invariants
~~~

WAL replay must be idempotent or record recovery markers so restarting after a crash never applies a transaction twice. When each record carries a transaction ID, sequence, and commit marker, recovery can distinguish committed records from an incomplete tail.

Never replay WAL segments solely by filename order. Use sequences/LSNs inside records and the manifest.

## 11. Distinguishing sequence, timestamp, and generation

These values answer different questions:

| Value | Meaning | Should not be used as |
|---|---|---|
| Timestamp | Creation or commit time per clock | Absolute commit ordering |
| Sequence/LSN | Position/order in the log | Schema version |
| Generation | Published snapshot/data/index version | Application build |
| Schema version | How records are interpreted | File format version |
| Format version | How bytes/framing are parsed | Business revision |
| Application build | Binary version | Compatibility guarantee |

Clocks can skew or jump backward; timestamps are not always sufficient to determine which transaction came first. Sequences/LSNs are far better suited for WAL ordering when allocated and committed by the storage protocol.

## 12. Reconciling manifest, data, index, and metadata

A store has multiple interdependent components:

- Data segments holding records.
- Indexes mapping keys to offsets or segments.
- Manifests identifying the active generation and files.
- Catalogs storing object metadata and schema versions.
- WAL/journal holding uncheckpointed transactions.
- Checkpoints recording recovery positions.

Components must belong to the same generation or have compatible watermarks. For example, an index from generation 42 must not point into data from generation 41 unless the format explicitly supports that relationship.

Verify:

- The manifest lists all files.
- Every file in the manifest exists with the right checksum.
- Index entries point to valid offsets.
- Offsets and lengths fall within file bounds.
- Record IDs and keys in the index match the actual records.
- No duplicate keys violate business rules.
- The catalog does not point to missing objects.
- Every mandatory object has a record.
- Checkpoints do not exceed the committed WAL sequence.
- WAL replay finishes at the expected target sequence.

If the index can be rebuilt from the source-of-truth data, restore the data first and then rebuild the index. However, verify data completeness and schema compatibility before using the new index.

## 13. Multi-level checksum verification

A whole-file checksum detects altered bytes but does not validate record structure or cross-file relationships.

Maintain multiple levels:

| Level | Checks |
|---|---|
| File | SHA-256/BLAKE3 or declared algorithm |
| Block/page | Per-block checksums to localize corruption |
| Record | Length, checksum, framing, schema version |
| Segment | Header, footer, sequence range, record count |
| Generation | Manifest, file list, parent generation, root hash |
| Logical store | Key uniqueness, referential integrity, business invariants |

Checksums do not replace MACs/signatures when origin authentication is needed. CRCs detect accidental errors well, but do not defend against an attacker deliberately modifying data.

## 14. Validating records after restore

After file-level verification passes, parse records using the known format:

- Valid magic numbers/headers.
- Non-negative lengths within file bounds.
- Records do not exceed size bounds.
- Record checksums match.
- Schema version is supported.
- Required fields are present.
- Correct encoding and byte order.
- Enums/flags contain no forbidden values.
- Valid sequences and record IDs.

Never trust lengths read from files. Use `Math.addExact()` when computing `offset + length` to prevent overflow. Never allocate buffers sized by an unbounded length, as a corrupted file could request gigabytes of memory.

If a record fails, log the file, offset, segment, and error type. Depending on the storage contract, halt the entire restore or quarantine the affected partition/segment. Never silently skip records if doing so alters data semantics.

## 15. Checking schema versions

The schema version describes record structure and semantics. After restore, determine:

- Which versions exist across each file/record.
- Lowest and highest versions present.
- Whether any version is unsupported by the application.
- Whether a migration path exists from old versions to current.
- Whether conversion loses data or is irreversible.
- Defaulting rules for new fields missing in old records.
- Whether deprecated old fields are preserved in raw bytes.

Do not assume every record in a store shares the same schema version. Append-only logs can contain multiple versions while migrations occur. The verifier should collect version statistics and check that every version falls within the compatibility policy.

## 16. Checking format version, codecs, and encryption

Schema is one layer among several format layers:

- Container/file format: headers, framing, footers.
- Record schema: fields and semantics.
- Compression codec: gzip, zstd, or custom codecs.
- Encryption format: algorithm, nonce/IV, tag, and key ID.
- Index format: page layout, key encoding, comparators.

An application may understand the schema yet fail to read the codec or encryption format. The manifest must declare each layer, and the verifier must confirm the required providers, algorithms, and keys are available.

Never change a key ID or encryption mode by hand-editing the manifest. If a key is gone, restore must stop or follow an approved key recovery/escrow process.

## 17. Application and data compatibility matrix

Build a compatibility matrix before launching the binary:

| Application | Reads V5 schema | Reads V6 schema | Reads V7 schema | Writes schema |
|---|---:|---:|---:|---|
| App 5.6 | Yes | No | No | V5 |
| App 5.7 | Yes | Yes | No | V5 or V6 per config |
| App 5.8 | Yes | Yes | Yes | V7 |

This is an illustrative example. Populate the matrix from actual contracts, never by guessing solely from application version numbers.

Beyond schemas, check:

- File format version.
- Index format.
- WAL record version.
- Codec/compression support.
- Encryption algorithms and key availability.
- Feature flags enabling new writers.
- Whether migration binaries can run on the restored data version.

Being able to read does not mean being safe to write. An older binary might read a new schema by ignoring unknown fields, yet strip those fields if it rewrites records. Check read compatibility and write compatibility separately.

## 18. Which binary should perform recovery?

Three common options:

### Use the exact version that created the backup

Suitable when reproducing the original environment and the old version remains supported and safe. Verify runtime, dependencies, codecs, and keys are still available.

### Use a newer version with a backward-compatible reader

Suitable when the new application can read old schemas and has tested migrations. Restore into staging, run the migration into a new generation, and verify before cutover.

### Use a dedicated migration tool

Suitable when the live serving binary should not carry legacy decoders/migrations or data must step across multiple versions. The migration tool must be explicitly versioned with audit logs, dry-run support, and a recovery protocol.

Never let a new binary automatically rewrite data during the initial verification read. Separate read-only verification from migration writes so the exact pre-change state is known.

## 19. Read-only verification before migration

A sound workflow typically has two phases:

1. **Read-only verification:** read, parse, hash, check invariants, and produce a report. Do not modify source payloads or manifests.
2. **Migration/recovery writes:** run only after the report passes or an approved error-handling plan exists; write into a new generation.

Benefits:

- Establishes a pre-migration baseline.
- Separates pre-existing corruption from migration-induced bugs.
- Allows re-running the verifier to compare before and after.
- Simplifies rollback vs. forward-recovery decisions.
- Prevents accidentally altering the source backup.

If WAL replay is mandatory to reach a consistent state, replay into a staging generation without modifying the original backup archive.

## 20. Checking application build and runtime

The manifest may record the writer build, yet not every build guarantees compatibility. Before cutover, verify:

- The application artifact passes checksum/signature checks.
- The JDK/runtime version sits within the supported range.
- The migration tool matches the exact version.
- Codec/encryption dependencies are present.
- Configuration specifies the right storage root and key IDs.
- Feature flags do not enable writer formats that consumers cannot read yet.
- Cluster nodes share the required compatibility level.

In rolling deployments, never allow old nodes to write schemas new nodes cannot read, or new nodes to write schemas old nodes cannot understand. If versions cannot switch simultaneously, use expand-contract: deploy supporting readers first, then enable the new writer schema.

## 21. Verifying indexes and rebuild capability

After restore, an index may:

- Match the generation and checksums.
- Have valid checksums yet point to wrong offsets due to manifest/index skew.
- Miss entries because the backup did not come from the same snapshot.
- Use an old index format that the current binary cannot read.

Verify the index via sampling or a full scan as required:

1. Parse page headers and checksums.
2. Verify key ordering/comparator consistency.
3. Verify offsets/lengths lie within data segments.
4. Read records at those offsets and compare keys.
5. Check for duplicate or missing keys.
6. Compare entry counts against a data scan.

If the index is derived data and rebuildable, rebuild it in staging after data verification passes. Then re-run reconciliation between the new index and the data. Never rebuild an index from unverified data.

## 22. Reconciling counts and logical relationships

File counts and byte counts are coarse checks. Domain-appropriate invariants are needed:

- Active object count in the catalog equals objects having records.
- Every foreign/reference key points to an existing object.
- Every segment in the manifest has a valid sequence range.
- No duplicate record IDs outside policy.
- Tombstones do not vanish prior to retention.
- Deleted objects do not reappear due to a missing deletion ledger.
- Total record counts per partition match the catalog.
- Domain balance/count/aggregate totals match authoritative reports if available.

Aggregates catch gross mismatches but do not replace record-level validation. Two distinct errors can cancel out and leave the total unchanged.

## 23. Handling tombstones and deletion ledgers

When restoring an older backup, data deleted after the backup timestamp can reappear. If the system maintains a deletion ledger or tombstones outside the data snapshot, replay them before publishing.

Verify:

- The deletion ledger has valid sequences and backup dependencies.
- All tombstones to apply fall after the snapshot sequence and not past the recovery target.
- Tombstones apply idempotently.
- Objects recreated with a new ID/revision are not accidentally deleted.
- Backup retention/legal holds are respected.
- Replicas/caches are synchronized per deletion policy.

Never rely solely on timestamps to decide whether a tombstone is newer than a record when the system has official sequences or revisions. Clock skew can invert ordering.

## 24. Detecting missing data and extra data

Reconciliation yields two categories:

| Category | Meaning | Action |
|---|---|---|
| Missing | Manifest/catalog references a file or record that does not exist | Halt or isolate affected scope; locate backup/replica/WAL |
| Extra | File/record exists with no current reference | Check temp files, old generations, backups, and leases before quarantining |

Extra files are not automatically errors; they can be crash orphans or files retained by policy. Missing items are more severe because they indicate potential data loss, though partial scans, unmounted volumes, or wrong path mappings must also be ruled out.

Do not delete extra files before restore finishes. Keep the report for comparison after WAL replay and index rebuild, as those steps may create new references.

## 25. Classifying verification results

A verifier should return a structured status:

| Status | Meaning | Allow cutover? |
|---|---|---|
| `PASS` | All mandatory checks pass | Yes, if operational checks also pass |
| `PASS_WITH_WARNINGS` | Mandatory checks pass, minor policy-acceptable discrepancies exist | Only when warnings are accepted |
| `INCOMPLETE` | Scan unfinished, missing permissions, or missing dependencies | No |
| `CORRUPT` | Checksums, framing, or mandatory invariants failed | No |
| `INCOMPATIBLE` | Binary/schema/codec/key incompatible | No |
| `NEEDS_REPAIR` | Recoverable via WAL/replica/index rebuild | Not yet; must repair then re-verify |
| `FAILED` | Unclassified error or verifier crashed | No |

Never turn `INCOMPLETE` into `PASS` simply because no errors were seen. Unobserved data does not mean valid data.

## 26. Example verification report output

~~~yaml
restoreId: restore-20261209-001
backupId: backup-20261209-001
storeId: customer-store-01
stagingGeneration: 42
snapshotSequence: 820000
replayedThroughSequence: 824500
applicationBuild: app-5.8.2
schemaVersions:
  min: 6
  max: 7
  unsupported: []
checks:
  manifestSignature: PASS
  fileCount: PASS
  fileSize: PASS
  fileChecksum: PASS
  walContinuity: PASS
  recordFraming: PASS
  indexReferences: PASS
  catalogIntegrity: PASS
  deletionLedger: PASS
  schemaCompatibility: PASS
warnings: []
status: PASS
~~~

The report must become immutable after completion, or carry revisions/audits if updated. Attach a checksum/signature if used as audit evidence. Never log merely `"restore OK"` without the restore ID and recovery point.

## 27. Restore state machine

~~~text
PLANNED
   |
   v
STAGING_CREATED
   |
   v
MANIFEST_VERIFIED
   |
   v
FILES_RESTORED
   |
   v
FILES_VERIFIED
   |
   v
WAL_REPLAYED
   |
   v
LOGICAL_VERIFIED
   |
   v
COMPATIBILITY_VERIFIED
   |
   v
READY_TO_PUBLISH
   |
   v
PUBLISHED
   |
   v
SERVING

Any failed mandatory check -> HOLD / FAILED
Repairable issue -> NEEDS_REPAIR -> VERIFY_AGAIN
~~~

Each state must record:

- Restore ID.
- Backup ID and manifest digest.
- Staging path/generation.
- Current state and state revision.
- Recovery target sequence.
- Application/schema compatibility result.
- Started/updated/completed timestamps.
- Error code and retry count.

State transitions must be idempotent. If the process restarts, it reads committed state and safely resumes or retries the step. Never mark `PUBLISHED` before the new pointer/manifest is durably published.

## 28. Recovery when a process crashes mid-restore

Crashes can occur:

- While copying a large file.
- After copying but before checksum verification.
- Mid-WAL replay.
- After replay but before checkpointing.
- During index rebuild.
- After writing a new manifest but before publishing `CURRENT`.
- After publishing but before recording restore state.

Design:

- Each file tracks copied/verified state.
- Destinations are created with `CREATE_NEW` or dedicated temp names.
- Partial files are never considered verified.
- WAL replay maintains sequence checkpoints and transaction IDs.
- Index rebuild creates its own generation.
- Publication uses intent/commit records or atomic manifest replacement.
- Recovery reconciles the state ledger with the filesystem to resolve crashes between two operations.

If the last committed step cannot be determined, keep the generation in staging and run the verifier/recovery; never auto-promote it to serving.

## 29. Repair: when to rebuild, when to halt?

Some issues are repairable:

| Discrepancy | Possible remediation |
|---|---|
| Corrupt index but intact data | Rebuild index in staging |
| Uncommitted WAL tail | Discard uncommitted tail per recovery protocol |
| Missing WAL segment with replica | Fetch segment from replica and verify checksum |
| Corrupted copied file | Re-copy from immutable backup source |
| Old schema with supported migration | Migrate into a new generation |
| Missing codec/key | Restore dependency/key before continuing |

Some issues require halting:

- Missing committed data with no backup/replica.
- Checksum mismatch with no trusted source copy.
- Invalid manifest signature.
- Unexplained sequence gap.
- Record framing corruption beyond repair.
- Store ID or encryption key mismatch.
- Incompatible version with no tested migration path.

Never modify bytes inside the original backup. Perform repairs in staging/a new generation while preserving the source for auditing or retries.

## 30. Post-restore migration

If schema upgrade is required:

1. Restore and verify the source schema first.
2. Select the migration tool and target schema version.
3. Create a separate target generation.
4. Transform deterministically and idempotently.
5. Record checkpoints by partition/record.
6. Verify counts, checksums, and business invariants.
7. Rebuild indexes for the target schema.
8. Generate a new manifest with schema/format versions.
9. Re-run the verifier on the target generation.
10. Publish only after compatibility checks pass.

Never mix migration with source verification. Keep the pre-migration report to know what issues existed in source data, and the post-migration report to confirm conversion introduced no new errors.

## 31. Cutover and generation publication

Once staging reaches `READY_TO_PUBLISH`:

1. Confirm the old writer has stopped or been fenced.
2. Ensure data/index/manifest belong to the same generation.
3. Force files and metadata per the durability contract.
4. Create the new manifest/pointer.
5. Publish `CURRENT` via atomic replacement if supported by the provider.
6. Re-read `CURRENT` and verify the generation.
7. Start readers on the new generation.
8. Enable writers only after all compatibility gates pass.
9. Retain the old generation per the rollback policy.

Never open writers before publication finishes. If an old writer could still write to the old generation, use a fencing token or maintenance barrier to prevent split-brain.

## 32. Post-cutover rollback

Application rollback and data rollback are two separate things:

- Application rollback: run the previous binary.
- Generation rollback: point `CURRENT` back to the old generation.
- Forward recovery: keep the new generation and fix the issue.

If new writes occurred after cutover, switching `CURRENT` back to the old generation can lose those writes. Determine:

- Is there a delta log since cutover?
- Can deltas be replayed onto the old generation?
- Can the new schema be reverse-migrated?
- Were there side effects outside the file store?
- Which readers are pinning the new generation?

Never execute a generation rollback without a plan to preserve post-cutover writes. When reverse migration is unsafe, forward recovery may be the only viable option.

## 33. Checks after the application starts

After cutover but before opening full traffic:

- Sample-read representative keys across multiple partitions.
- Run read-only health checks.
- Verify index lookups and sample full scans.
- Run a write/read round trip on an authorized canary object.
- Confirm new sequences begin after the recovery target.
- Verify no writer is still using the old generation.
- Monitor error rates, checksum errors, missing references, and latencies.
- Confirm a fresh backup can be taken from the restored generation.

Canary writes need a dedicated object or namespace cleanable per policy. Never use real business records for testing without a rollback plan.

## 34. Evidence and audit trail

Retain:

- Backup manifest and signature verification results.
- File checksum reports.
- WAL segment list and replay range.
- Record/index/catalog verification reports.
- Schema/format/application compatibility matrix.
- Migration report if applicable.
- Restore state transitions.
- Cutover timestamp and generation ID.
- Person or automation that approved publication.
- Warnings, exceptions, and repair actions.

Audit reports should carry correlation IDs and do not necessarily need sensitive full paths in every log. Protect reports against unauthorized modification and apply retention aligned with the restored data.

## 35. Metrics and alerts

Operational metrics:

- `restore_duration_seconds`
- `restore_files_total`
- `restore_bytes_total`
- `restore_file_checksum_failures_total`
- `restore_manifest_validation_failures_total`
- `restore_wal_replay_sequence`
- `restore_wal_replay_lag`
- `restore_record_parse_failures_total`
- `restore_missing_references_total`
- `restore_extra_files_total`
- `restore_schema_versions_total`
- `restore_unsupported_versions_total`
- `restore_index_rebuild_duration_seconds`
- `restore_verification_status`
- `restore_cutover_generation`
- `restore_post_cutover_errors_total`

Attach bounded-cardinality labels such as store ID, restore type, and stage. Never use full paths or record IDs as metric labels.

Alert if:

- Restore exceeds expected RTO.
- Checksum or manifest signature fails.
- WAL chain has a gap.
- Unsupported schema/codec/key appears.
- Missing references are non-zero.
- Verification is incomplete yet cutover is requested.
- Post-publish generation mismatches the manifest.
- A writer continues writing to the old generation.

## 36. Testing restore and reconciliation

### Manifest and file verification

- Valid/invalid manifest signatures.
- Missing mandatory file.
- Extra file inside backup namespace.
- File size mismatch.
- Single-bit checksum mismatch.
- Duplicate path after canonicalization.
- Path traversal in manifest/archive.
- Backup chain missing a parent or having a sequence gap.

### WAL and logical consistency

- Exact replay from `S` to `T`.
- Proper handling of uncommitted records at the tail.
- Crash mid-replay and restart without duplicating transactions.
- Checkpoint never exceeds committed sequence.
- Index offset out of file bounds is detected.
- Duplicate keys and missing references are reported.
- Post-snapshot tombstones are applied.
- Restore points before/after a transaction yield expected state.

### Compatibility

- Old schema versions supported by new readers.
- Future schemas explicitly rejected.
- Old binaries do not overwrite new fields.
- Missing codec/encryption key places restore on hold.
- Migrations are idempotent on retry.
- Incompatible index format and data schema are detected.

### Crash/cutover

- Crash after copy before checksum.
- Crash after WAL replay before checkpoint.
- Crash during index rebuild.
- Crash before/after publishing `CURRENT`.
- Old writer is fenced.
- Readers pinning the old generation are handled.
- Rollback with post-cutover write deltas.
- Taking a fresh backup from the restored store.

A restore drill must run in an isolated environment using controlled, real backups. Checking file existence or calling a restore API successfully is insufficient proof of recoverability.

## 37. Pre-serving checklist

- Backup ID, store ID, base chain, and recovery point are correct.
- Manifest signature/MAC is valid.
- All required files are present with matching sizes and checksums.
- No path traversal or duplicate paths exist.
- WAL/journal is contiguous and replayed to the target sequence.
- Checkpoints and commit markers are valid.
- Record framing, checksums, and schemas are verified.
- Data, index, catalog, and manifest share the same generation.
- Index references and offsets are valid.
- Tombstones/deletion ledger applied correctly.
- Zero remaining mandatory missing references.
- Extra files classified, not auto-deleted.
- Codecs, compression, encryption keys, and format versions supported.
- Application build meets required read/write compatibility.
- Migrations run separately and post-migration verifier passed.
- Restore report complete, never `INCOMPLETE`.
- Old writers stopped or fenced.
- `CURRENT`/pointer published and read back showing the exact generation.
- Post-cutover health checks and canary passed.
- Rollback/forward recovery plan ready and old generation retained per policy.

Post-restore data reconciliation and version verification serve as the safety gate between copying files and putting the application back into service. Restore into staging, authenticate the manifest and checksums, validate the backup chain/WAL, parse records, reconcile data/index/catalog/tombstones, and verify schema, format, codec, key, and application compatibility. Classify explicitly as `PASS`, `INCOMPLETE`, `CORRUPT`, `INCOMPATIBLE`, or `NEEDS_REPAIR`; keep anything uncertain in staging. Publish the generation only after recovery and verification pass, old writers are fenced, and the report holds complete evidence. A restore is truly complete only when the data is accurate, the application understands it properly, and the system can continue writing without destroying the recovered state.
