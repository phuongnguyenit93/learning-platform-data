# Rehearsing Recovery Instead of Just Checking Backup Job Success

## 1. A successful backup does not prove recoverability

A backup job can finish with status `SUCCESS` while the data remains unusable. Files may be missing, the manifest may mismatch, an incremental chain may be broken, decryption keys may no longer be accessible, or the backup format may be incompatible with the deployed application version.

A backup is valuable only when it can be restored to a valid data state within a timeframe acceptable to the business.

Distinguish three verification levels:

- **Backup job success:** the backup process completed per the job's logic.
- **Backup integrity verification:** objects, sizes, checksums, and metadata are readable and match the catalog.
- **Recovery validation:** data is restored, decrypted, replayed, and opened by the application; business invariants hold and the service meets RTO/RPO targets.

Only the third level proves the recovery procedure works in a concrete scenario. Checksum verification is essential, yet it does not prove the application can read the data or that cross-record transactions remain consistent.

## 2. What is a recovery drill?

A recovery drill is a controlled execution of all or part of the recovery procedure from backups. Its goal is to verify that people, documentation, access permissions, tools, data, and technical dependencies all work when recovery is needed.

A drill can start from an accidentally deleted file, a snapshot, a full data store, or a complete server loss scenario. Scope must be documented explicitly so results are not generalized beyond what was actually tested.

Examples:

- Restoring a deleted record or file.
- Restoring a segment and its associated index.
- Restoring a snapshot plus WAL up to a commit sequence.
- Rebuilding an entire data root on a new machine.
- Recovering after credentials or key versions are revoked.
- Restoring from an immutable backup after a simulated ransomware incident.

A rehearsal is not merely running a restore command. It must conclude with verifying the data and test-operating the application in the recovered environment.

## 3. Defining RPO and RTO before the drill

The two primary objectives:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed as the time between the newest recovered data point and the incident time.
- **RTO (Recovery Time Objective):** maximum time from starting recovery until the service returns to a defined operational level.

For instance, if RPO is 15 minutes, the recovered recovery point must not be older than 15 minutes relative to the incident time. If RTO is 2 hours, the service must be back accepting workload within 2 hours from the agreed start clock.

Do not measure file copy duration alone. RTO can include:

1. Detecting and scoping the incident.
2. Provisioning recovery hosts or volumes.
3. Retrieving backups and metadata.
4. Obtaining KMS/secret access.
5. Restoring data.
6. Replaying WAL or logs.
7. Verifying and starting the application.
8. Running smoke tests and shifting traffic.

Set RPO/RTO per data class or service when criticality differs. A rebuildable cache does not need the same targets as primary transaction data.

## 4. Clearly defining RTO measurement start and end milestones

RTO is meaningless if every drill uses a different clock boundary.

Define:

- `T0`: when the incident is declared or when the recovery team receives the assignment.
- `T1`: recovery environment is ready to receive data.
- `T2`: data restore and replay complete.
- `T3`: integrity and invariant checks pass.
- `T4`: application starts successfully in recovery mode.
- `T5`: business smoke tests pass and the service is declared ready.

RTO is typically measured as `T5` minus `T0`. Intermediate milestones reveal whether time is spent in infrastructure provisioning, data transfer, decryption, replay, or verification.

Never stop the clock as soon as the restore command returns exit code 0. If the application has not opened the store or cannot read/write test transactions yet, the service is not recovered.

## 5. Selecting drill scope by tier

A drill program can escalate in difficulty:

| Tier | Scope | Evidence required |
| --- | --- | --- |
| 1. File/object | A selected file or object | Exact content and metadata restored |
| 2. Component | A segment, snapshot, or index | Component read cleanly by the application |
| 3. Point-in-time | Backup plus WAL/logs to a chosen milestone | Data matches exact commit sequence and RPO |
| 4. Full service | Data root, config, key access, and application | Service runs in a new environment |
| 5. Disaster scenario | Loss of host/volume or storage region | Recovered per runbook within RTO/RPO |

Do not stop at Tier 1 drills and claim disaster recovery is proven. Higher tiers additionally test dependencies, networking, identity, key management, DNS, configuration, and cross-team coordination.

## 6. The recovery environment must be isolated

Restore drills need an independent target to avoid overwriting live data or exposing production data.

A reference layout:

~~~text
Production:
  /var/lib/app/data/
  /var/log/app/

Recovery drill:
  /srv/recovery-drills/drill-2026-12-09/
    restored-data/
    restored-config/
    reports/
    evidence/
    temporary/
~~~

The drill environment should have:

- A dedicated data root.
- Dedicated least-privilege identities.
- Network rules preventing accidental access to production endpoints.
- Approved KMS/test key access.
- No shared `CURRENT` paths, lock files, or live manifests.
- Resource quotas and limits.
- A post-drill cleanup policy while retaining required evidence.

Never run test restores directly onto the production data root. If a drill must use production data, obtain approvals, protect sensitive data, and enforce strict access controls on the recovery environment.

## 7. Backup data must include all components needed to recover

A file store backup is more than a collection of segment files. It may require:

- Data files and segments.
- Snapshots or checkpoints.
- Manifest identifying the current generation.
- WAL/append-only logs needing replay.
- Indexes or information to rebuild indexes.
- Schema/format versions.
- Commit sequences and transaction boundaries.
- Encryption envelopes, wrapped DEKs, and key references.
- Compatible configuration and application version.
- Backup chain and catalog metadata.

Without the manifest, the system may not know which segments belong to the same snapshot. Without the WAL, transactions after the checkpoint may be lost. Without key references or KMS access, ciphertext may remain undecryptable.

Backup documentation must state explicitly which components are backed up, which are regenerated, and which must be fetched from external systems.

## 8. Capturing application-consistent backups

Copying files while they are being written can produce an inconsistent backup set. For example, the manifest might be copied after publishing a new generation before a new segment is copied, or the WAL might be sliced mid-record.

Backups can be created via:

- Briefly quiescing writers and capturing a checkpoint.
- Application-level snapshots or immutable manifests.
- Filesystem snapshots with crash-consistent semantics paired with WAL replay.
- Immutable generations with commit sequences.
- A backup agent reading a sealed set of files.

A crash-consistent snapshot does not automatically equal an application-consistent snapshot. If the application updates multiple files per commit, the snapshot must preserve their relationship or retain sufficient logs for recovery.

Record the snapshot ID, manifest generation, checkpoint sequence, and WAL range in the backup catalog.

## 9. Understanding full, incremental, and differential backup chains

Common strategies:

| Type | Contents | Recovery requires |
| --- | --- | --- |
| Full | Complete data at one point | The full copy and related metadata |
| Incremental | Changes since the most recent backup | Base full and all incrementals in order |
| Differential | Changes since the most recent full | Base full and latest differential |
| Snapshot generation | An immutable generation | Manifest and objects belonging to that generation |
| WAL archive | Transaction logs after checkpoint | Base backup and contiguous logs up to recovery point |

Incrementals save space and backup duration at the cost of restore complexity. Missing a single link can render the whole chain unusable.

Recovery drills must test restoring from the exact chain structure the system relies on during incidents, not merely the easiest full backup. The catalog should store parent backup IDs, ranges, sequences, digests, and dependencies.

## 10. Verifying WAL continuity and commit sequences

For append-only logs or write-ahead logs, the recovery point depends on contiguous logs and valid records.

Verify:

- Checkpoint sequence of the base backup.
- First/last sequence of each WAL archive.
- No out-of-policy sequence gaps.
- No truncated records that recovery cannot handle.
- Valid commit markers and checksums.
- Exact replay ordering.
- Recovery stops cleanly at the target sequence or timestamp.

Do not splice log files solely by filename or modification time. Use sequences, generations, and header metadata. If gaps or checksum mismatches exist, the drill must report the bounded recovery point and recompute RPO.

## 11. Manifest and inventory are part of the backup

The manifest describes the set of objects forming a generation. An entry may record:

~~~json
{
  "backupId": "backup-2026-12-09-001",
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "checkpointSequence": 918273,
  "formatVersion": 4,
  "createdAt": "2026-12-09T03:30:00Z",
  "objects": [
    {
      "path": "segments/segment-000017.dat",
      "sizeBytes": 73400320,
      "sha256": "..."
    },
    {
      "path": "indexes/index-000017.dat",
      "sizeBytes": 1048576,
      "sha256": "..."
    }
  ]
}
~~~

The manifest needs integrity protection and must be backed up alongside the data it describes. The inventory should indicate which objects are full, incremental, WAL, metadata, or encryption envelopes.

If the manifest is lost while objects remain, an independent catalog or a verified reconstruction procedure may be needed. Never infer generations arbitrarily from filenames.

## 12. Verifying checksums before and after restore

Checksums detect missing or altered objects during backup, transfer, and restore.

Procedure:

1. Read the verified manifest.
2. Verify the object exists with the expected size.
3. Compute the digest on the backup source.
4. Restore the object to the isolated target.
5. Compute the digest on the restored file.
6. Compare against the digest in the manifest.
7. Record results per object.

Matching checksums between the backup source and restored copy prove exact byte fidelity under that digest. They do not prove the data is structurally valid or usable by the application.

If the manifest is untrusted, checksums inside it could also be altered. Protect the manifest with a signature, HMAC, or an independent catalog integrity boundary.

## 13. Java example: verifying restored files

The Java 17 example below verifies a file by relative path, size, and SHA-256. Run it against an isolated recovery target with no competing processes modifying files during verification.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record RestoreEntry(
        String relativePath,
        long expectedSize,
        String expectedSha256) {
}

final class RestoreVerifier {
    static void verify(Path configuredRoot, RestoreEntry entry)
            throws IOException {

        if (configuredRoot == null || entry == null
                || entry.relativePath() == null
                || entry.expectedSha256() == null) {
            throw new IllegalArgumentException("Missing verification details");
        }
        if (entry.relativePath().isBlank() || entry.expectedSize() < 0) {
            throw new IOException("Invalid path or size in manifest");
        }
        if (!configuredRoot.isAbsolute()
                || Files.isSymbolicLink(configuredRoot)) {
            throw new IOException("Invalid recovery root");
        }

        Path root = configuredRoot.toRealPath();
        Path relative = Path.of(entry.relativePath());

        if (relative.isAbsolute()) {
            throw new IOException("Manifest path must be relative");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new IOException("Manifest path escapes recovery root");
        }
        if (Files.isSymbolicLink(candidate)
                || !Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Object missing or not a regular file");
        }

        Path realFile = candidate.toRealPath();
        if (!realFile.startsWith(root)) {
            throw new IOException("Real object resides outside recovery root");
        }

        long actualSize = Files.size(realFile);
        if (actualSize != entry.expectedSize()) {
            throw new IOException("File size mismatch");
        }

        final byte[] expectedDigest;
        try {
            expectedDigest = HexFormat.of().parseHex(entry.expectedSha256());
        } catch (IllegalArgumentException invalidHex) {
            throw new IOException("SHA-256 in manifest is not valid hex", invalidHex);
        }
        if (expectedDigest.length != 32) {
            throw new IOException("SHA-256 in manifest must be 32 bytes");
        }

        byte[] actualDigest = sha256(realFile);
        if (!MessageDigest.isEqual(actualDigest, expectedDigest)) {
            throw new IOException("SHA-256 mismatch");
        }
    }

    private static byte[] sha256(Path file) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("JVM missing SHA-256", impossible);
        }

        byte[] buffer = new byte[64 * 1024];
        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    }
}
~~~

This is a single-object verifier, not a full restore engine. The manifest reader must bound path lengths, object counts, sizes, and digest formats before invoking the verifier. The target should be read-only or free of concurrent writers to prevent TOCTOU races during hashing.

For very large files, stream digests as shown rather than loading entire files into the heap. For chunked data, verify both the chunk manifest and overall structure.

## 14. Decrypting data in the recovery environment

If data is encrypted, restore needs both ciphertext and key access:

- Wrapped DEK.
- KEK ID and key version.
- Required encryption context or AAD.
- Identity permitted to unwrap.
- KMS endpoint/network access.
- Compatible algorithm and format version.

Never copy plaintext master keys into backups for restore convenience. Instead, grant the recovery identity least-privilege access to the key service through a controlled workflow.

Drills should also test scenarios where old key versions are disabled, credentials expired, or KMS is unavailable. If decryption fails, record it explicitly as a key-recovery blocker rather than concluding backup bytes are corrupted.

## 15. Restoring compatible configuration and application versions

Data may have valid checksums yet remain unopenable if compatible config or code is missing.

The recovery package must specify:

- Application version that produced the backup.
- Record/segment format version.
- Schema version and needed migrations.
- Storage root and filesystem configuration.
- Feature flags affecting read interpretation.
- Codecs, compression, and encryption algorithms.
- External dependencies like KMS, identity, DNS, and networking.
- Restore tool version and checksum verification method.

Never use production configurations containing live write endpoints inside a drill environment. Use dedicated configs pointing to `restored-data` and test dependencies.

If a migration must run, document whether it modifies data, whether it is idempotent, and how to roll back. Keep the originally restored copy read-only so the drill can be repeated.

## 16. Restore order for a file store

A general sequence:

~~~text
Provision recovery environment
        |
        v
Mount isolated target storage
        |
        v
Fetch backup catalog + manifest
        |
        v
Verify backup chain and objects
        |
        v
Restore data files + metadata
        |
        v
Grant KMS access and decrypt
        |
        v
Replay WAL to recovery point
        |
        v
Verify index / rebuild index
        |
        v
Open store with compatible application
        |
        v
Verify invariants + smoke test
        |
        v
Declare recovery ready
~~~

Actual order depends on architecture. If the manifest is encrypted, key access is needed earlier. If the index is rebuildable, it can be rebuilt after source data is verified. Runbooks must document dependencies and completion criteria for each step.

## 17. Distinguishing data restore from rebuilding regenerable data

Not every file requires backing up.

| Type | Recovery method |
| --- | --- |
| Primary data | Restore from backup |
| WAL needed for RPO | Restore and replay |
| Manifest/checkpoint | Restore or reconstruct per defined protocol |
| Rebuildable index | Rebuild from primary data |
| Cache | Re-warm or omit |
| Temporary files | Do not restore; clean up after recovery |
| Mandatory audit logs | Restore per retention and integrity policy |

Treat an index or metadata as rebuildable only if a tested rebuild procedure exists. If the manifest is a source of truth, never discard it like a cache.

In drills, measure primary data restore time separately from index rebuild time. Slow rebuilds can dominate RTO even when data restore is fast.

## 18. Point-in-time recovery

Point-in-time recovery (PITR) restores data to a chosen timestamp or commit sequence rather than simply taking the latest backup.

General workflow:

1. Select a full backup/checkpoint prior to the target.
2. Verify the incremental chain if present.
3. Identify contiguous WAL archives after the checkpoint.
4. Replay records in order.
5. Stop at the selected transaction boundary.
6. Handle in-flight transactions per the recovery protocol.
7. Write a recovery marker for the target sequence/time.
8. Verify application state and invariants.

File timestamps are insufficient for selecting a PITR point. Use commit sequences, transaction IDs, or timestamps recorded by the log protocol. Define UTC handling and how wall-clock timestamps map to commit boundaries clearly.

Drills must prove the target recovery point sits within RPO and excludes transactions after the requested cutoff.

## 19. Verifying consistency after replay

After restore and WAL replay, check storage-engine invariants:

- Record sequences have no duplicates or regressions.
- Every record has valid framing and checksum.
- Commit markers reference existing data.
- Manifest points to existing segments.
- Offsets/indexes fall within file bounds.
- Snapshot sequence does not exceed valid commit sequence.
- No committed record lacks a payload.
- Relationships across files in the same generation hold.

If the index was rebuilt, compare record counts, key ranges, and query results against expectations from the manifest or audit inventory.

Opening a file once without errors is insufficient. The recovery validator should separate structural validation from application-level validation.

## 20. Business checks, not just file checks

Once the application opens the store, execute smoke tests in the drill environment:

- Read known reference records.
- Look up records via indexes and verify payloads.
- Inspect transactions near the recovery point.
- Confirm no data exists past the target sequence.
- Perform a test write inside a test namespace if permitted by the environment.
- Close and reopen the store to verify the test write is durable.
- Run invariant checks and count reconciliations.

Use dedicated test objects or tenants. Never trigger real emails, webhooks, payments, or external side effects from a recovery environment.

If the application can only start in read-only mode during a drill, state that clearly; do not claim write-path recovery was proven without testing it.

## 21. Measuring actual RPO

Compute RPO from the last verified business data, not merely from backup timestamps.

Example:

- Simulated incident time: `10:00`.
- Backup checkpoint: `09:30`.
- WAL replay finishes at commit corresponding to `09:54`.
- Last verified transaction: `09:54`.
- Actual RPO: `6 minutes`.

If the WAL has a gap and recovery reaches only `09:40`, actual RPO is `20 minutes`. If the target was `15 minutes`, the drill failed even though the backup job reported success.

Record both expected recovery point and actual recovery point, the data source used to determine time, and any clock skew.

## 22. Measuring actual RTO

An RTO report should capture milestones:

| Milestone | Time | Elapsed interval |
| --- | --- | --- |
| T0: drill starts | 10:00 | — |
| Recovery environment ready | 10:12 | 12 minutes |
| Backup and metadata ready | 10:20 | 8 minutes |
| File restore complete | 10:48 | 28 minutes |
| WAL replay complete | 11:03 | 15 minutes |
| Validation complete | 11:18 | 15 minutes |
| Application ready | 11:25 | 7 minutes |

In this example, RTO is `85 minutes` with `T0` at `10:00` and `T5` at `11:25`. Compare against the predefined target. Never exclude approval waits, permission grants, or infrastructure provisioning from RTO if those steps will occur during a real incident.

## 23. Rehearsing different failure modes

A drill plan should cover multiple failure modes:

| Scenario | What must be proven |
| --- | --- |
| Accidental file deletion | Recover object without overwriting other data |
| Corrupted segment | Recover from backup and replay logs |
| Lost manifest | Retrieve fallback catalog or metadata |
| Missing WAL archive | Detect bounded recovery point |
| Total volume loss | Restore onto new storage |
| Host loss | Rebuild environment on another host |
| KMS unreachable | Identity/key provisioning procedure works |
| Disabled key version | Recover per key governance |
| Tampered backup | Detected by integrity verification |
| Simulated ransomware | Retrieve clean immutable copy in an isolated environment |
| Incompatible new schema | Use appropriate application version or migration |

You do not need destructive production chaos to test these scenarios. Use copies, sandboxes, test keys, and controlled fault injection.

## 24. Testing immutable backups and ransomware resilience

Immutable backups prevent a compromised account from altering/deleting backups during the retention period. Yet immutability does not guarantee the backup is restorable.

Drills must verify:

- The recovery identity can read immutable objects.
- Catalog and manifest are intact.
- Backup chain is complete.
- Malware scanning or clean-source verification procedures are applied.
- The restore target sits in an isolated network segment.
- Production credentials are revoked or unmounted in the drill environment.
- The recovered instance does not auto-connect to production write endpoints.

A backup already encrypted by ransomware or containing prior logical corruption can still be stored immutably. Identify a clean recovery point and check application-level integrity.

## 25. Protecting sensitive data during recovery drills

Restored copies may contain full production data. Therefore, the drill environment requires:

- Access restricted to named drill participants.
- Encrypted storage and networking.
- Access auditing.
- Data masking or anonymization if real data is unnecessary.
- No public endpoints.
- Isolation from production secrets and credentials.
- Teardown policy for the drill environment once required evidence is preserved.
- No plaintext payload data in logs or reports.

When using anonymized data, ensure transformation preserves properties needed for testing, such as record relationships, data sizes, and key distributions.

## 26. Recovery runbooks must be actionable

Runbooks must be specific enough that on-call engineers never have to guess:

- Recovery trigger conditions.
- Personnel authorized to declare an incident and approve recovery.
- Backup ID/recovery point selection criteria.
- Catalog and manifest locations.
- Storage targets and mount options.
- KMS identity, key ID/version, and permission-granting steps.
- Ordered restore and replay commands.
- How to verify checksums, record counts, and invariants.
- How to start the application in recovery mode.
- How to prevent accidental writes to production traffic.
- RPO/RTO acceptance criteria.
- How to switch service over or roll back.
- Contacts and escalation paths when a dependency fails.

Never embed plaintext secrets in runbooks. Use a secret manager or audited credential-issuance procedures.

Runbooks must carry versions and last-tested dates. A document never exercised in a drill is not proof of an executable procedure.

## 27. Post-drill evidence and reporting

Each drill should produce an immutable or integrity-protected report containing:

- Drill ID, timestamp, participants, and scenario.
- Backup ID, generation, and recovery point.
- Application, schema, and restore tool versions.
- Target environment and relevant configuration.
- Expected, restored, missing, and failed object counts.
- Checksum/integrity results.
- Decryption and key access results.
- WAL replay range and final sequence.
- Invariant and business smoke test results.
- Actual RPO/RTO vs. targets.
- Slow manual steps or lagging dependencies.
- Findings, owners, and due dates.

Do not save merely a screenshot of a `SUCCESS` job status. Preserve structured logs, reports, used manifests, and reproducible test results while scrubbing secrets and plaintext data from evidence.

## 28. Metrics for tracking recoverability

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `backup_last_success_timestamp` | Most recent successful backup |
| `backup_chain_verified` | Backup chain verified |
| `restore_drill_last_success_timestamp` | Most recent passing restore drill |
| `restore_objects_expected` | Expected object count |
| `restore_objects_verified` | Verified object count |
| `restore_checksum_failures_total` | Objects failing checksum |
| `restore_key_access_failures_total` | Key access failures |
| `restore_wal_replay_sequence` | Final replayed sequence |
| `restore_rpo_seconds` | Actual RPO |
| `restore_rto_seconds` | Actual RTO |
| `restore_validation_failures_total` | Validation failures |
| `restore_drill_findings_open` | Open findings remaining |

Never use a single metric like `backup_last_success` to represent recoverability. Track backup freshness, chain continuity, key availability, and recent restore outcomes together.

## 29. Drill schedule and remediation tracking

Drill cadence depends on criticality and rate of system change. A reference schedule:

- Weekly: automated verification of inventory, sample checksums, and backup chain continuity.
- Monthly: restore a subset of objects or a component.
- Quarterly: full restore in an isolated environment with RPO/RTO measurement.
- After major changes: re-drill whenever formats, encryption, KMS policies, backup providers, or recovery runbooks change.
- Annually or on demand: cross-team disaster scenario exercise.

Each finding needs severity, an owner, a due date, and closure evidence. If a drill fails, do not just re-run until green; identify root cause and verify the fix with a new drill.

## 30. Checklist before claiming recoverability is proven

| Question | Evidence required |
| --- | --- |
| Are RPO/RTO defined? | Clear targets and measurement rules |
| Does the drill have an isolated target? | Does not overwrite production |
| Is the backup consistent? | Valid snapshot/manifest/checkpoint |
| Is the backup chain complete? | Contiguous full/incremental/WAL |
| Are manifest/catalog available? | Verified inventory and generation |
| Are encryption keys accessible? | Successful unwrap and decryption |
| Do object checksums match? | Source/restore digests match |
| Did WAL replay stop at the right point? | Valid sequences and transaction boundaries |
| Are schema/format compatible? | Application opens the store |
| Do data invariants hold? | Structural and business validation |
| Does the application work? | Read/write smoke tests within scope |
| Are actual RPO/RTO met? | Timestamped records and report |
| Is the runbook actionable? | Executed successfully by on-call engineers |
| Do findings have owners and due dates? | Tracked through closure |
| Have multiple failure modes been drilled? | Evidence across tiers |

A successful backup job proves only that a task finished executing its own logic. A recovery drill tests the entire chain—from backup catalog, manifest, data, WAL, encryption keys, and configuration through to the application serving business workloads. Only by measuring actual RPO/RTO, verifying integrity and invariants, running in an isolated environment, and tracking findings to resolution does an organization gain trustworthy evidence that data can be recovered when an incident occurs.
