# Testing Backup and Restore with Verified Data

A backup workflow is trustworthy only when restored data is readable, structurally valid, and preserves business meaning at the chosen recovery point. A backup job exiting with code 0 or copying every file does not prove the system can recover. Files may be missing, checksums may fail, snapshots may be inconsistent, WAL chains may be broken, indexes may point to wrong offsets, or the current application may fail to understand the backed-up schema.

Backup and restore testing requires a pre-verified reference dataset. This dataset serves as a test oracle: after backup and restore, the system compares bytes, records, references, sequences, and business invariants against the expected state. If tests only restore and sample a few files, they can miss lost records, double-applied transactions, or resurrected deleted data.

This lesson builds an end-to-end testing strategy for Java file persistence: generating verified data, capturing consistent snapshots, verifying backup artifacts, restoring into staging, replaying journals, reconciling data, injecting faults, checking version compatibility, and measuring RPO/RTO. Tests must run in isolated, repeatable environments and emit clear evidence prior to allowing cutover.

## 1. Objectives of backup and restore testing

A comprehensive test suite must answer:

- Does the backup contain the exact committed data as of the recovery point?
- Is the snapshot consistent across data, indexes, manifests, and metadata?
- Does the WAL/journal contain all segments in proper order for replay?
- Do restored files match expected sizes and checksums?
- Do records parse cleanly, match schema, and avoid truncation?
- Do referential integrity, key uniqueness, and business invariants still hold?
- Are uncommitted transactions properly excluded?
- Are committed transactions restored exactly once?
- Do the application and migration tools support the restored schema/format?
- Are corrupted backups, missing files, missing keys, or mid-restore crashes detected and kept in a safe state?
- Does restore meet committed RPO/RTO targets?
- After restore, can the system resume writes, take another backup, and restore again?

Never collapse everything into a single "restore succeeded" assertion. Layer verification to pinpoint whether failures lie in artifacts, storage formats, logical data, compatibility, or operations.

## 2. Distinguishing backup jobs, backup artifacts, and restore drills

| Activity | What is verified | What remains unproven |
|---|---|---|
| Backup job test | Job runs, creates output, writes manifest | Whether output restores cleanly |
| Artifact verification | Files complete, sizes/hashes/signatures valid | Whether records and business state are consistent |
| Restore test | Store can be reconstructed from backup and WAL | Whether data matches oracle and app is compatible |
| Restore drill | Full procedure from selecting backup to serving | Resilience to rare faults unless fault-injected |
| Disaster recovery exercise | People, infrastructure, keys, runbooks, time targets | Coverage of every future failure mode |

Backup job tests are necessary yet never replace restore drills. A backup is considered recoverable only after being restored and verified through a defined procedure.

## 3. Verified data as the test oracle

A test oracle is an independent source describing the correct outcome the test compares against. For file storage, build the oracle before backing up and store it outside the area being backed up and restored.

A record fixture can include:

- Logical key or record ID.
- Schema version.
- Revision or sequence.
- Canonical payload.
- Payload length.
- Expected digest.
- References to other records.
- Expected business status.

Example:

~~~text
recordId = order-000042
schemaVersion = 3
revision = 17
commitSequence = 820042
payload = canonical bytes
sha256 = digest(payload)
references = [customer-0007, product-0012]
state = COMMITTED
~~~

Never derive the oracle solely by reading back the restored backup itself. If expected values come from the artifact under test, symmetric bugs can exist on both sides and still pass.

## 4. Building reproducible fixtures

Fixtures must fix seeds and deterministic generation rules. Avoid current timestamps, unsaved random UUIDs, or unstable iteration orders when comparing results across runs.

A fixture suite can include:

- Small records, large records, and empty records if permitted by schema.
- Keys at maximum length boundaries.
- Unicode, Vietnamese diacritics, and escaped characters.
- Numeric min/max and decimal boundary values.
- Records with null/optional fields.
- Records referencing other records.
- Tombstone/deleted records.
- Multiple supported schema versions.
- Records across multiple partitions or segments.
- Multi-record transactions that must commit atomically.

Save an oracle manifest with record counts, sequence ranges, logical bytes, and digests. When byte-for-byte verification is required, save per-file/record digests; when semantic verification is required, save the expected model and invariants.

## 5. Two oracle layers: byte and logical

| Layer | Example assertions | Detects |
|---|---|---|
| Byte-level | File SHA-256, record CRC, payload digest | Bad copies, bit flips, truncation |
| Structural | Header, length, framing, sequence, footer | Missing records, shifted offsets, partial tails |
| Logical | Keys, fields, references, state transitions | Semantically wrong data |
| Transactional | Commit sequences, atomic groups, deduplication | Missing or double-applied transactions |
| Operational | Generation, schema, key ID, RPO/RTO | Inability to serve or meet recovery policies |

A file with a valid SHA-256 can still contain bad data if bad data was backed up initially. Conversely, byte representations may change while the logical model remains equivalent after migration. Explicitly distinguish tests needing byte equality from tests needing semantic equality.

## 6. Generating test datasets and saving expected digests in Java

Streaming SHA-256 helper suitable for large files:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

This example uses `HexFormat`, requiring JDK 17 or later. On older JDKs, use a tested hex encoder. Never load entire files into `byte[]` solely to compute hashes.

When creating fixtures:

1. Use the real production writer to serialize records.
2. Force/commit per the real protocol.
3. Read back via an independent reader.
4. Build the expected model and digests.
5. Write the oracle into test resources or a separate manifest file.
6. Treat fixtures as immutable throughout the test.

Do not assemble fixture bytes manually differently from the production writer when testing the real format. Still, keep a few hand-crafted byte fixtures to test parsers against malformed inputs that the production writer cannot emit.

## 7. Creating verified datasets with transactions and sequences

A useful fixture models mutation history:

~~~text
S=100: snapshot baseline
101: create customer-7          COMMITTED
102: create order-42            COMMITTED
103: update inventory-3         COMMITTED
104: begin transaction T9
105: write order-43              PENDING_COMMIT
106: write inventory-4           PENDING_COMMIT
107: commit T9                   COMMITTED
108: delete legacy-order-2       COMMITTED (tombstone)
109: begin transaction T11
110: partial record              NOT COMMITTED
~~~

Tests must know which transactions committed at each target sequence. Restoring through 109 must apply T9 because its commit marker sits at 107; T11 must not be applied because it started without a commit marker. Uncommitted writes must be discarded or kept in a recovery area per format.

Never use timestamps as the sole oracle for transaction order. Sequences/LSNs and commit markers are primary authorities whenever provided by the storage protocol.

## 8. Capturing consistent snapshots with active writers

Online backups must define a snapshot point `S` and how changes after `S` are captured:

- Quiesce writers while capturing.
- Use filesystem snapshots.
- Use immutable generations.
- Capture data at `S` and replay WAL from `S+1`.

Tests must run writers concurrently with backups and prove backups never contain half-committed transactions. If one transaction updates two records, restore must never see only one half committed.

Scenario:

1. Create baseline dataset up to sequence `S`.
2. Start backup snapshot.
3. Writer continues committing transactions from `S+1` onward.
4. Include multi-record transactions and commit markers.
5. Complete backup.
6. Restore snapshot and replay WAL to target `T`.
7. Compare against oracle at `T`.

If the backup contract promises only snapshot `S`, data after `S` must not be required. If it promises snapshot + WAL through `T`, verify every commit up to `T` appears exactly once.

## 9. Checking consistency across data, index, and manifest

Backups can end up holding new data files paired with an old index, or manifests referencing non-existent generations. Tests should verify:

- Data segments and indexes share the same generation or compatible watermarks.
- Manifest lists all required files.
- Index offsets and lengths stay within file bounds.
- Keys in the index match keys read from records.
- Segment sequence ranges neither overlap erroneously nor contain unexplained gaps.
- Record counts in footers match parsed record counts.
- Checkpoints never exceed committed sequences.
- All catalog references resolve to valid targets.
- Tombstone/deletion ledgers are preserved in the backup set.

If indexes are rebuildable, test both paths: restoring the index from backup and rebuilding the index from data. Both must yield identical logical lookups per contract.

## 10. Verifying backup artifacts before restoring

Before starting restore:

1. Verify manifest signature/MAC if present.
2. Verify backup ID, store ID, and base backup.
3. Verify file list, sizes, and checksums.
4. Verify incremental chain continuity.
5. Verify WAL segment ranges.
6. Verify schema, format, codec, and key IDs.
7. Verify zero path-traversal entries or duplicate paths.
8. Confirm the source backup is immutable or pinned throughout copying.

Never restore a backup artifact with an unauthenticated manifest and trust checksums inside that same artifact as sole proof. Checksums catch byte discrepancies relative to the manifest; manifest signatures/MACs authenticate manifest origin when keys are protected.

## 11. Restoring into a staging directory

Every restore test should use an isolated temporary directory:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path staging = Files.createTempDirectory("restore-test-");
~~~

Never point tests at active production storage. Use controlled test fixtures or backup copies. Afterward, clean up staging per policy; when investigating crash recovery, staging artifacts may be retained tagged with the test run ID.

Separate stages:

- Copy/restore files.
- Verify file bytes.
- Parse and validate records.
- Replay WAL.
- Rebuild/verify indexes.
- Compare logical state against oracle.
- Check compatibility.
- Publish test generation or start test app.

Separation makes tests pinpoint the exact failing stage.

## 12. Testing copies and checksums after restore

JUnit 5 example comparing a restored file against an expected digest:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class RestoredArtifactTest {
    @Test
    void restoredSegmentMatchesVerifiedFixture() throws Exception {
        Path restored = Path.of("target/test-restore/data/segment-01.dat");
        String expectedSha256 =
                "replace-with-digest-from-independent-fixture-manifest";

        assertEquals(expectedSha256, sha256(restored));
    }
}
~~~

The path and digest above are placeholders; real tests load fixtures from reviewed test resources. Never compute the expected digest from the restored file inside the same test and compare it against itself.

Beyond checksums, verify file sizes and entry types. For large files, stream hashes and cap concurrent verifiers to avoid exhausting I/O.

## 12.1. Round-trip test framework with an oracle

The interfaces below abstract an application's test harness, making the verified data source, backup, restore, and verification steps explicit; concrete implementations invoke the project's writer, backup service, and recovery code.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;

record RestoreOracle(
        long targetSequence,
        String logicalDigest,
        Map<String, String> recordDigests) {}

record VerificationReport(
        boolean passed,
        long replayedThroughSequence,
        String logicalDigest,
        Map<String, String> recordDigests) {}

interface VerifiedFixture {
    RestoreOracle create(Path sourceStore) throws IOException;
}

interface BackupHarness {
    Path createBackup(Path sourceStore, Path backupDirectory,
                      long targetSequence) throws IOException;
}

interface RestoreHarness {
    void restore(Path backup, Path stagingStore,
                 long targetSequence) throws IOException;
}

interface StoreVerifier {
    VerificationReport verify(Path restoredStore,
                              RestoreOracle oracle) throws IOException;
}
~~~

A JUnit test using these abstractions:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class BackupRestoreRoundTripTest {
    @TempDir
    Path temp;

    @Test
    void restoredStoreMatchesIndependentOracle() throws Exception {
        Path source = Files.createDirectory(temp.resolve("source"));
        Path backupDirectory =
                Files.createDirectory(temp.resolve("backup"));
        Path staging = temp.resolve("restored");

        RestoreOracle oracle = fixture.create(source);
        Path backup = backupHarness.createBackup(
                source, backupDirectory, oracle.targetSequence());

        restoreHarness.restore(
                backup, staging, oracle.targetSequence());

        VerificationReport report = verifier.verify(staging, oracle);
        assertTrue(report.passed());
        assertEquals(oracle.targetSequence(),
                report.replayedThroughSequence());
        assertEquals(oracle.logicalDigest(), report.logicalDigest());
        assertEquals(oracle.recordDigests(), report.recordDigests());
    }
}
~~~

`fixture`, `backupHarness`, `restoreHarness`, and `verifier` are injected or initialized during test setup. The oracle is built from the committed source store and verified before backup; the verifier reads the restored store. Neither shares output files to compute expected digests.

## 13. Testing record framing and truncated data

Create controlled corrupted copies:

- Truncate inside a header.
- Truncate after header before full payload length.
- Truncate mid-payload.
- Truncate checksum/footer.
- Encode length larger than remaining bytes.
- Encode negative length or overflowing `offset + length`.
- Alter magic/version.
- Flip a payload byte while keeping the old checksum.

Expected outcomes:

- Parser distinguishes clean EOF from partial records.
- Incomplete records are never returned as valid.
- Unbounded length-based buffers are never allocated.
- Error reports include file, offset, and failure category.
- Recovery truncates tails only when permitted by protocol and backed by a last committed offset.
- Mid-log corruption is never skipped to continue replay.

## 14. Testing checksums and origin authentication

Separate these tests:

| Action | Outcome |
|---|---|
| Flip payload bit, keep checksum | Checksum mismatch |
| Flip header bit | Header/checksum/MAC verification fails |
| Alter payload and recompute CRC | CRC passes, yet MAC/signature fails if present |
| Alter file and update sidecar digest | Hash may pass; manifest signature/MAC must fail |
| Wrong HMAC key | Authentication fails |
| Wrong encryption key or altered GCM tag | Decryption/authentication fails |
| Swap manifest with valid older copy | Anti-rollback policy detects if trusted checkpoint exists |

Tests must confirm the verifier never recomputes tags to accept tampered data. Never treat CRC as tamper protection.

## 15. Testing incremental backup chains

Build a chain with a full base and multiple incrementals:

~~~text
Full F10: sequence 1..1000
    |
    v
Increment I11: 1001..1200
    |
    v
Increment I12: 1201..1500
    |
    v
Target: 1500
~~~

Test cases:

- Complete chain restores accurately to target.
- Missing `I11` halts restore or selects a recovery point before the gap.
- `I12` referencing the wrong base is rejected.
- Overlapping sequences with differing contents are caught.
- Duplicate segments are never replayed twice.
- Tampering with an incremental's manifest fails verification.
- Missing decryption key for the full base reports a missing dependency.

Never verify only the final incremental file. Verify the entire dependency chain.

## 16. Testing WAL replay and transaction atomicity

Test the WAL against the oracle at each target sequence:

1. Restore snapshot at `S`.
2. Replay to `T1` between two transactions.
3. Verify state at `T1`.
4. Replay further to `T2` past a multi-record commit.
5. Verify all records in that transaction appear together.
6. Replay the same WAL again if the protocol allows retries; results must not duplicate.

Verify:

- Transaction commit markers are present and valid.
- Uncommitted transactions are never applied.
- Sequences advance per rules.
- Duplicate transaction IDs are deduplicated.
- Checkpoints advance only after transaction outputs commit.
- Crashing after output but before checkpoint creates no duplicates on retry.

If WAL replay is not inherently idempotent, recovery requires an explicit transaction journal/checkpoint to identify already-committed operations.

## 17. Testing logical data after restore

Byte equality is insufficient. Compare logical state against the oracle:

- Record counts per partition.
- Key uniqueness.
- Critical field values.
- Foreign/reference key relationships.
- Revisions and commit sequences.
- Tombstones and deletion states.
- Business aggregates.
- Record ordering where required by semantics.
- Cross-record invariants within the same transaction.

For instance, if orders reference customers, every active order must have a matching customer. If inventory decreases when an order commits, both mutations must appear together or neither must appear.

Aggregates like total order counts or total balances catch mismatches, though two errors can cancel out. Combine aggregates with record-level and referential checks.

## 18. Testing tombstones and deleted data

Older backups can resurrect deleted records. Test:

1. Create record A.
2. Back up at sequence `S`.
3. Delete A and commit a tombstone at `S+1`.
4. Restore backup `S`.
5. Replay deletion ledger/WAL through `S+1`.
6. Verify A remains deleted.

If the system supports recreating the same logical ID, use revisions/generations so an old tombstone does not mistakenly delete a newly created object. Never rely solely on timestamps when official storage sequences exist.

## 19. Testing schema and application compatibility

Backups may originate from older application builds. Test matrix:

| Binary | Reads old schema | Reads new schema | Writes old schema | Writes new schema |
|---|---:|---:|---:|---:|
| App A | Yes | No | Yes | No |
| App B | Yes | Yes | Per policy | Yes |
| Migration tool | Yes | Yes | Does not write active | Creates new generation |

Cases:

- Binary supports the restored schema.
- Future schemas are explicitly rejected.
- Old binaries never overwrite new fields they do not understand.
- Missing codec/compression providers.
- Missing or revoked encryption key IDs.
- Incompatible index formats.
- Migrations from old schemas to current have golden fixtures.
- Migration retries leave second-run outputs unchanged.

Read compatibility and write compatibility must be tested separately. A binary able to read a new record cannot necessarily rewrite it without dropping fields.

## 20. Testing backup while writers are active

Use barriers/latches to control timing instead of arbitrary sleeps:

~~~text
Test thread                 Writer thread
-----------                 -------------
start backup
                            write record A
                            commit A
capture snapshot S
                            begin transaction B
                            write first half of B
                            commit B
finish backup
restore to target T
compare against oracle(T)
~~~

In practice, adjust ordering to pinpoint the exact snapshot point. The aim is producing states where writers are mid-transaction, committed yet uncheckpointed, and appending to the WAL after snapshot capture.

Assert that the backup captures a valid state per contract: multi-record transactions are never split, sequences have no disallowed gaps, and uncommitted records are absent.

## 21. Fault injection at every boundary

Backup/restore spans many failure-prone steps:

| Boundary | Fault to simulate | Expected outcome |
|---|---|---|
| Create temp file | Permission denied | Backup is never published |
| Write header | Short write/crash | Temp never treated as complete artifact |
| Write payload | Disk full | Partial file stays isolated in staging/temp |
| Write checksum | Crash | Manifest does not mark file verified |
| Force file | `IOException` | No durability ACK |
| Publish manifest | Atomic move failure | Old backup remains selected |
| Copy file during restore | Source disconnected | Restore stays `INCOMPLETE` |
| Verify checksum | Digest mismatch | No replay/cutover |
| WAL replay | Crash mid-transaction | Restart creates no duplicates |
| Rebuild index | Disk full | Staging generation unpublished |
| Publish `CURRENT` | Crash before/after move | Recovery determines active generation |
| Start application | Incompatible schema/key | Refuses write traffic |

Fault injection should use deterministic fault points and saved seeds so tests are reproducible.

## 22. Designing fault hooks

Abstract I/O boundaries so tests can inject faults:

~~~java
import java.io.IOException;

enum RestorePoint {
    AFTER_FILE_COPY,
    AFTER_FILE_FORCE,
    AFTER_CHECKSUM_VERIFY,
    AFTER_WAL_RECORD,
    AFTER_TRANSACTION_COMMIT,
    AFTER_INDEX_BUILD,
    BEFORE_PUBLISH,
    AFTER_PUBLISH
}

interface FaultHook {
    void hit(RestorePoint point) throws IOException;
}

final class NoFaultHook implements FaultHook {
    @Override
    public void hit(RestorePoint point) {
        // Production implementation does nothing.
    }
}
~~~

Test implementations can throw `IOException` at a point or terminate a child process. Never allow test hooks to be enabled from production requests; fault injection configuration must exist only in test profiles and be blocked in production builds/releases.

## 23. Process crash tests vs. power loss are two distinct levels

Failure types are not equivalent:

| Failure | Simulation | Limitation |
|---|---|---|
| Thrown exception | Fake I/O or wrappers | Process stays alive and can run cleanup |
| Process crash | Kill child JVM or `Runtime.halt()` | OS/page cache remain active |
| OS crash/VM reset | VM fault or host test | May lose non-durable data |
| Real power loss | Hardware test lab | Harder to repeat; hardware-dependent |

Calling `Runtime.halt()` inside a child JVM tests restart after process termination, yet does not prove power-loss durability. Testing `force()`/`fsync` requires OS/storage-level simulation when guarantees demand it.

Never call `System.exit()` or `Runtime.halt()` inside the main JUnit test runner JVM because it kills the entire suite. Run a separate child process passing the test case ID and staging path, then verify post-exit state.

## 24. Testing force and durability

Tests must establish the durability contract:

- At which steps is `FileChannel.force(true)` called?
- Are directory entries synced after renames per platform capabilities?
- Are backups ACKed before or after `force`?
- Does the storage provider guarantee equivalent durability?
- In what order are WAL and data files forced?

Spy/fake channels verify API call ordering, yet test only API invocation logic. Proving real persistence requires crash/reboot tests on the target filesystem and reading back afterward.

Never treat `force()` as a multi-file transaction. If a backup requires data + manifest to commit atomically, implement a publication protocol, intent marker, or generation pointer with a recovery state machine.

## 25. Testing restore idempotency

Execute the same restore/recovery repeatedly:

1. Restore backup into staging.
2. Replay WAL to target.
3. Save logical digest and sequence.
4. Restart recovery from the prior checkpoint.
5. Replay again per protocol.
6. Compare logical digests and record counts.

Results must exhibit zero duplicate records, zero regressed sequences, and zero lost tombstones. If each restore run creates a new generation ID, physical generation IDs may differ while logical contents remain equivalent.

Also test crashes at:

- After writing records but before checkpoint.
- After checkpoint but before publish.
- After publish but before updating the state ledger.

Recovery must reconcile actual files against the state ledger and complete idempotently.

## 26. Testing backup encryption and key recovery

For encrypted backups:

- Key IDs in manifests must resolve.
- Fetch keys from an isolated test key provider; never hard-code production secrets.
- Wrong keys must fail authentication/decryption.
- Mutating ciphertext or authentication tags must be detected.
- Key rotation must allow restoring older backups within retention windows.
- Key revocation must produce clear defined behavior.
- Nonces/IVs must never be reused under the same key when algorithms require uniqueness.
- Backup key recovery must be tested independently of backup data.

A byte-intact backup whose key is lost is unrecoverable. Restore drills must therefore verify key access procedures, permissions, and auditing as well.

## 27. Testing backup retention and incremental dependencies

Deleting a base backup while incrementals still depend on it breaks recoverability for the entire chain.

Test:

- Disallow deleting base backups while incrementals have active dependencies.
- Retention planners preserve full chains for all committed restore points.
- Once retention expires, chains prune in safe order.
- Backup catalogs update consistently with physical deletions.
- Crashes between catalog updates and file deletions recover cleanly.
- Restores pass for every restore point inside the retention window.

Never judge backup health by total file count or disk usage. Measure how many restore points are genuinely usable.

## 28. Measuring RPO and RTO in tests

RPO measures the gap between the last committed data before failure and the last recovered data, expressed in time or sequence:

\[
RPO_{\text{sequence}} =
S_{\text{last committed before failure}} -
S_{\text{last restored}}
\]

RTO measures elapsed time from operationally defined recovery initiation until the service passes health checks and accepts traffic:

\[
RTO = t_{\text{service ready}} - t_{\text{recovery start}}
\]

Standardize start/end definitions between tests and production runbooks. Break down timings separately for byte restore, WAL replay, index rebuild, verification, cutover, and warm-up.

Never measure copy speed alone. Fast byte copying paired with slow verification or giant index rebuilds still yields a high RTO.

## 29. Performance and scale testing

Run tests across multiple dataset sizes:

- Small datasets for every commit/CI run.
- Medium datasets for nightly runs.
- Near-production large datasets for release/restore drills.

Measure:

- Backup throughput (bytes/second).
- Restore throughput.
- Checksum throughput.
- WAL replay throughput.
- Index rebuild duration.
- Verification duration.
- Peak staging disk usage.
- Peak memory and file descriptors.
- RPO/RTO.
- Retry counts and I/O errors.

Backup and restore can amplify disk consumption due to temp files, checksum passes, index rebuilds, and concurrent generations. Budget capacity for source, staging, active generation, and quarantine/retention simultaneously.

## 30. Testing post-cutover and resuming writes

After publishing the restored store:

1. Boot the application with the verified binary.
2. Run read-only health checks.
3. Read representative keys across all partitions.
4. Verify the next sequence exceeds the recovery watermark.
5. Write a canary record in a test namespace.
6. Read it back and verify its digest.
7. Take a new backup from the restored generation.
8. Restore the new backup into a second staging area.
9. Compare logical state between both stores.

This second backup → restore cycle proves the system can continue operating after recovery rather than merely reading a static old snapshot.

## 31. Distinguishing PASS, WARNING, and FAIL

Verifiers should return structured statuses:

| Status | Meaning | Action |
|---|---|---|
| `PASS` | All required checks succeeded | Eligible for compatibility/cutover gate |
| `PASS_WITH_WARNINGS` | Required checks passed; policy-permitted warnings present | Review warnings |
| `INCOMPLETE` | Missing files, missing permissions, or unfinished scan | Block cutover |
| `CORRUPT` | Required checksum/framing/invariant failed | Halt or repair |
| `INCOMPATIBLE` | App/schema/codec/key incompatible | Select different binary/migration |
| `NEEDS_REPAIR` | Repairable via backup chain, WAL, or rebuild | Repair and re-verify |
| `FAILED` | Unclassified error or verifier failed to finish | Retain staging, investigate |

Never treat `INCOMPLETE` as `PASS` merely because checks run so far reported no errors. Uninspected data is not proof of correctness.

## 32. Testing restore when a dependency is missing or corrupt

Write dedicated tests for:

- Missing base backup.
- Missing incremental backup.
- Missing mid-chain WAL segment.
- Missing manifest.
- Invalid manifest signature.
- Missing encryption key.
- Unsupported schema version.
- Missing codec provider.
- Corrupted index with intact data.
- Corrupted data segment with intact index.
- Catalog referencing an object whose file is missing.

Outcomes must distinguish repairable errors from hard stops. For instance, an index can rebuild from verified data; missing committed data without replicas cannot be fabricated.

## 33. Restore tests must never mutate source backups

Backup artifacts must stay immutable during tests. Tests should:

- Hash source backups prior to restore.
- Restore into separate staging directories.
- Re-hash source backups after restore.
- Assert digests remain unchanged.
- Never replay WAL directly onto backup archives.
- Never run migrations in place on backups.

If backups sit in object storage, enable object versioning or immutable retention. For local files, apply read-only permissions and withhold write permissions from the restore process.

## 34. Retaining reports and test evidence

Each restore drill requires a report capturing:

- Test run ID.
- Backup ID and manifest digest.
- Store ID and recovery target.
- Dataset/oracle version.
- Application build and JDK version.
- Schema/format/codec/key IDs.
- File counts/bytes and checksum results.
- WAL replay start/end sequences.
- Record count and logical digest.
- Missing/extra record counts.
- Index/catalog/invariant results.
- RPO/RTO and per-stage durations.
- Fault-injection case and seed.
- `PASS`/`WARNING`/`FAIL` with reasons.

Reports must be archived to compare across runs. Never use full paths, secrets, or sensitive payloads as metric labels or log fields. Protect reports containing sensitive metadata.

## 35. Automation in CI and release pipelines

Tiered cadence:

| Cadence | Test suite |
|---|---|
| Every commit | Small fixtures, checksums, parsers, basic backup/restore |
| Pull request | Snapshot/WAL consistency, corruption, idempotency |
| Nightly | Incremental chains, concurrency, fault injection, medium datasets |
| Pre-release | Large datasets, compatibility matrix, key rotation, restore drills |
| Scheduled operations | Disaster recovery exercises, RPO/RTO, restores from real archived backups |

CI should build fixtures deterministically, use temp directories, bound resources, and clean up safely. Never accidentally connect to production buckets, production keys, or active storage paths.

When tests require process crashes, run child JVMs under a test profile and isolated directories. CI needs timeouts and child cleanup to avoid leaking lock files or orphan worker processes.

## 36. Testing on target filesystems and environments

Certain semantics depend on the filesystem/provider:

- Atomic moves and replacements.
- `FileChannel.force` and directory durability.
- `FileLock`/advisory locking.
- Case sensitivity and filename normalization.
- Permissions/ACLs.
- Rename/delete while files are open.
- Sparse files and allocated size.
- Network filesystem cache semantics.

Unit tests with in-memory providers do not prove behavior on NTFS, ext4, XFS, APFS, or network filesystems. Run integration tests on real supported filesystems and document the execution environment.

## 37. Test suite checklist

- Deterministic fixtures and independent oracle exist.
- Expected digests are never computed from the artifact under test.
- Both byte-level and logical-level assertions exist.
- Backup snapshots have clear recovery points/sequences.
- Writers run concurrently with backups in tests.
- Data/index/manifest match the same generation.
- Incremental chains and WAL replay are verified.
- Transaction commits/aborts and partial tails are tested.
- Corruption, truncation, and missing dependencies are fault-injected.
- Record schemas, codecs, encryption keys, and app compatibility are verified.
- Tombstones and deletion ledgers are replayed.
- Restore runs in isolated staging.
- Recovery retries/crashes are tested idempotently.
- Index rebuilds and business invariants are verified.
- Cutover enforces fencing and has rollback/forward-recovery plans.
- Post-cutover includes canary read/write and a backup round trip.
- RPO/RTO are measured under consistent definitions.
- Reports capture backup ID, target sequence, oracle version, and evidence.
- Tests execute on target filesystems/providers.

Testing backup and restore with verified data requires an independent oracle, an explicit recovery point, and multi-layered verification. Verify backup artifacts first, restore into staging, replay the WAL accurately, validate bytes/records/indexes/catalogs and business invariants, and verify application/schema/codec/key compatibility. Fault injection must cover write, `force`, publish, replay, and cutover boundaries; crash tests must separate process crashes from OS/power loss. Only when restored data matches the oracle, recovery state is idempotent, the application can resume writing, and RPO/RTO meet targets can a restore drill be considered passing.
