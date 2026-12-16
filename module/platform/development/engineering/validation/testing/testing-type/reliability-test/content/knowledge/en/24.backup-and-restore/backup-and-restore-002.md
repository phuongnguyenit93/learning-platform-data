# Verifying That Backups Are Readable and Usable for Restore

A system reporting "backup completed" does not prove that data can be restored after an incident. A backup file may exist yet be truncated, fail checksum validation, miss a segment in an incremental chain, use an incompatible format, or be encrypted with a key the operations team can no longer access. Even when a restore tool finishes running, the restored data may still lack transactions, contain broken relationships, or be insufficient for the application to function.

Therefore, backups must be tested at two distinct levels: **reading and verifying the artifact**; and **using that artifact to perform a restore, then verifying the data and application**. This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module and focuses on how to prove a backup is genuinely usable, relating to recovery objectives, data consistency, RTO/RPO, and reliability testing evidence.

## 1. Existing, Readable, and Restorable Backups Are Three Different States

A reliable backup process must pass multiple stages:

1. **Created:** the tool generates the artifact and reports completion.
2. **Located:** the artifact is found at the expected storage location, matching the right backup and timestamp.
3. **Readable:** the format can be opened and read by a compatible parser or backup tool.
4. **Integrity verified:** size, checksum, manifest, and dependent components match the recorded metadata.
5. **Restorable:** the tool can decrypt, decompress, process the backup chain, and materialize data into a recovery target.
6. **Consistent:** the restored data satisfies technical and business constraints.
7. **Usable:** the application can connect, read/write per contract, and complete critical user journeys.

Success at one step does not automatically prove the subsequent steps. For example, a valid checksum only indicates that the current bytes match the stored checksum; it does not prove the backup contains sufficient transaction logs or can be restored by the current tool version. Likewise, a restore command exiting successfully does not prove business data is complete.

| Check Level | Question | Evidence |
|---|---|---|
| Artifact exists | Is it the right backup, right timestamp, and right location? | Backup ID, object path, timestamp, size |
| Readable | Are the format and structure recognized? | Parser/backup tool reads manifest and metadata successfully |
| Integrity | Is the artifact corrupted or missing parts? | Checksum, manifest, part count, and chain validation |
| Restorable | Can it be decrypted, decompressed, and materialized? | Restore log, job status, duration, and restore target |
| Data accurate | Do records and relationships meet requirements? | Counts, logical checksums, transaction ledger, invariants |
| Application usable | Do user journeys work after restore? | Smoke tests, synthetic transactions, SLIs, and application logs |

## 2. Identifying the Backup Type and Required Dependencies

Before testing, determine which backup type is in use, as each has different recovery mechanics and failure modes.

- **Full backup:** contains a complete copy of the data at a point in time according to the tool's mechanism. Restore typically starts from one primary artifact, though accompanying config, schemas, keys, or metadata may still be needed.
- **Incremental backup:** contains only changes since a previous backup point. Restoring to a point in time requires the base backup and all mandatory incremental segments in the chain.
- **Differential backup:** contains changes since the most recent full backup. Restore requires the full backup and the corresponding differential.
- **Snapshot:** a point-in-time capture of volume, filesystem, or storage state. Understand whether the snapshot is database/application-consistent or merely crash-consistent.
- **Transaction log/WAL/binlog archive:** records changes for point-in-time recovery. Requires checking log sequence continuity and its relationship to the base backup.
- **Application-level export:** data exported via API or logical format. Requires verifying schema, encoding, import order, and business constraints.

For chain-dependent backups, an individual artifact may be readable yet insufficient for restore. For instance, a full backup succeeds, but a missing intermediate incremental segment or transaction log prevents reconstructing the desired state. Checks must therefore cover the full dependency chain and the ability to retrieve every component from storage.

A backup manifest should describe:

- Backup ID, backup type, start/end timestamps, and data scope.
- ID of the full/base backup and related incrementals/differentials.
- Required transaction log range, sequence, or checkpoint.
- Database, backup tool, format, and schema versions.
- Compression/encryption algorithms and required key reference/version.
- List of parts/objects, sizes, and checksums.
- Job status, warnings, and initial validation results.

## 3. Verifying Artifact Readability and Integrity

Readability checks should start from metadata and then open/read the artifact with a compatible tool. Do not rely solely on filenames, extensions, or job status.

Common steps:

1. Locate the backup by ID and confirm the timestamp, data scope, backup type, and storage location.
2. Verify the manifest contains all parts/objects and chain dependencies.
3. Verify actual size against metadata; detect empty, truncated, or missing-part files.
4. Recompute the checksum/hash per tool specifications and compare it against the value recorded at backup time.
5. Use a compatible backup tool version to read metadata, list contents, or run verify/check mode if supported.
6. Check that the full/incremental/log chain is continuous and properly ordered.
7. Record results, tool version, timestamp, backup ID, and any errors.

**Checksums and hashes have limitations.** They detect byte changes or corruption relative to a reference value. If the checksum is stored alongside the artifact and modified together with it, it does not independently prove origin or authenticity. For tamper resistance, apply write access controls, signatures, or appropriate authentication mechanisms.

Readability verification must also confirm storage accessibility. An artifact may be valid yet un-downloadable due to IAM permissions, network paths, object locks, quotas, or expired credentials. Record the time to locate and retrieve the artifact as well, since it directly impacts RTO.

## 4. Checking Encryption, Compression, and Access Permissions

Backups are frequently compressed and/or encrypted to save space and protect data. This introduces additional dependencies to verify:

- Are the exact compression algorithm and format supported by the restore tool?
- Can the artifact be fully decompressed without mid-stream truncation or missing dictionaries?
- Do the key reference and key version still exist, have granted permissions, and remain accessible in the recovery workflow?
- Are secrets or keys stored outside the backup via a secure mechanism with an access recovery procedure?
- Are artifact read and decryption permissions controlled, audited, and role-restricted?
- When key rotation occurs, can older backups still be decrypted throughout the retention window?

Never record keys, passwords, tokens, or secrets in manifests, logs, or test documentation. Store only the key reference, version/identifier, and access verification result. If a backup was encrypted with a deleted or unrecoverable key, the artifact may remain byte-intact yet completely unusable.

## 5. Test Restore in an Isolated Environment

Being able to read a backup still does not prove the restore procedure succeeds. Perform a real restore into an isolated test target with compatible configuration and sufficient resources.

The restore environment must:

- Never overwrite or alter production data.
- Have compatible database/runtime/restore tool versions for the backup.
- Have sufficient storage capacity for artifacts, decompressed data, indexes, logs, and temporary files.
- Have controlled access to storage and keys per procedure.
- Have the network and dependencies required to test the application, without sending notifications or transactions to live systems.
- Use dedicated identifiers for test data and test tenants to prevent mixing with production.

General restore sequence:

```mermaid
flowchart TD
    A[Select backup and target timestamp] --> B[Check manifest and dependency chain]
    B --> C[Read, checksum, and verify artifact]
    C --> D{Artifact valid?}
    D -->|No| X[Record FAIL and investigate]
    D -->|Yes| E[Prepare isolated restore environment]
    E --> F[Decrypt / decompress]
    F --> G[Restore full/base and incremental/log parts]
    G --> H[Verify database and data]
    H --> I[Start application and run smoke tests]
    I --> J[Reconcile, measure RTO/RPO, and store evidence]
```

If the restore fails, isolate whether the error lies in the artifact, chain, key, tool version, resources, permissions, or target configuration. Do not modify the original backup during investigation; preserve the artifact and logs so the test can be reproduced.

## 6. Verifying Data After Restore

A technically successful restore does not guarantee accurate data. Verification must progress from structure to business rules.

**Structure and metadata checks:**

- Database/schema created properly and migration version matches.
- Tables, collections, partitions, indexes, constraints, and sequences exist.
- Encoding, collation, timezone, and data types are preserved accurately.
- Required permissions, roles, and ownership are restored per policy.

**Completeness and integrity checks:**

- Compare record counts by table/partition or critical scope.
- Compare logical checksums/hashes over a normalized dataset where applicable.
- Check primary keys, foreign keys, uniqueness, and cross-references.
- Reconcile transaction IDs or ledgers against an independent authoritative source.
- Check that sequences/events have no gaps within the recovery range.

**Business checks:**

- Order statuses align with payments and inventory.
- Transactions acknowledged prior to the incident exist according to RPO requirements.
- No duplicate records or operations resulted from replay.
- Data freshness and ordering conform to the application's contract.
- Critical user journeys can both read and write in the restored environment.

Do not compare total record counts alone. One missing record and one duplicate record can leave the total count unchanged. Use identifier keys, partition ranges, timestamps, invariants, and authoritative data sources to detect discrepancies.

## 7. Verifying Backup Usability Across Restore Versions and Tools

Backups are often retained longer than the lifecycle of the application or tool version that created them. Verify:

- Can the current restore tool read backup formats created by older versions?
- Is restoring with an intermediate version before upgrading required?
- Can schemas and migrations be applied in a valid sequence?
- Are database extensions/plugins, collations, or features available in the target environment?
- Does the backup depend on an external catalog, encryption key, compression dictionary, or configuration file outside the artifact?
- Can recovery succeed if a storage region or account becomes unavailable?

Maintain a compatibility matrix for critical backup tool, database, and format versions. When upgrading, test restoring both newly created backups and older backups still within retention. A backup created today may restore cleanly with the current tool, while a backup from months ago may become incompatible after multiple upgrades.

## 8. Measuring RTO and RPO Through an Actual Restore

**RTO (Recovery Time Objective)** is the target time to bring a service back to an acceptable operating level. In a backup/restore test, recovery time may include:

1. Detecting the need to restore and identifying the appropriate backup.
2. Locating, authorizing, and downloading artifacts from storage.
3. Decrypting, decompressing, and verifying the chain.
4. Restoring data and replaying transaction logs if applicable.
5. Initializing the application, checking dependencies, and running smoke tests.
6. Reconciling data and confirming journeys meet SLI/SLO.

Define in advance where RTO ends. If the contract requires the service to operate with consistent data, measuring only until the database reports restore complete is insufficient.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss. To verify it, determine the timestamp of the base backup/snapshot and the last recoverable transaction log, then compare against transactions acknowledged before the incident. Do not infer RPO solely from when the backup file was created; inspect the actual consistent data point after restore.

For example, if the base backup was created at 01:00 and archive logs can replay continuously up to 01:47, the effective recovery point may be close to 01:47 if the chain and data are verified. If a log segment from 01:35 to 01:40 is missing, restore may only reach the point prior to that gap. This is an illustrative example; actual results depend on tool and transaction log semantics.

Record separately:

- Time from restore start to database readiness.
- Time until the application passes smoke tests and meets SLI/SLO.
- Time until data is reconciled and confirmed consistent.
- The last recovered data point and any missing transactions.

## 9. Backup Verification Schedule and Sample Scope

A backup being readable today does not prove every backup in retention is usable. Choose a risk-based verification strategy:

- **Every backup:** verify job status, size, manifest, checksum, and metadata readability.
- **Periodic schedule:** test-restore a representative set of backups into an isolated environment.
- **After major changes:** re-verify when upgrading databases, backup tools, formats, encryption keys, storage, or schemas.
- **Across retention:** sample both recent backups and older backups still required to detect compatibility drift over time.
- **Across failure domains:** test retrieving backups from another region/account/storage replica to verify accessibility during a single-domain outage.
- **Before policy changes:** test the restore procedure before reducing retention, rotating/deleting keys, or retiring old tool versions.

Test samples must include the full backup and associated incremental/log chains, rather than selecting a single standalone file. For very large datasets, tiered verification levels may be used, while still keeping a schedule for full restores to prove the end-to-end process.

## 10. Designing PASS, FAIL, and INCONCLUSIVE Criteria

- **PASS:** artifact is accurate, manifest/chain valid, checksum and metadata read succeed; restore to an isolated environment completes; data and application pass checks; RTO/RPO are within targets; evidence is complete.
- **FAIL:** artifact is missing/corrupt, chain is incomplete, decryption fails, restore fails, data violates invariants, or RTO/RPO exceeds targets with valid evidence.
- **INCONCLUSIVE:** invalid restore environment, missing test access permissions, incompatible test tooling outside product scope, unavailable reconciliation source, or missing telemetry preventing a conclusion; no other mandatory violations have been verified.

If a checksum fails or a mandatory segment in the backup chain is missing, that is a FAIL for backup integrity/restore criteria. If the test environment runs out of disk space due to harness misconfiguration and the artifact cannot be evaluated, it may be INCONCLUSIVE. If restore completes yet acknowledged transactions are missing per independent reconciliation, the result is FAIL even if the restore log reports success.

## 11. Evidence to Retain for Each Check

An auditable report should retain:

- Backup ID, backup type, timestamp, retention class, and storage location.
- Manifest, part/chain list, sizes, and verified checksums.
- Backup tool, database, format versions, and restore configuration.
- Key reference/version and decryption access check results; never store secret values.
- Run ID, target environment, topology, and restore resources.
- Timeline of artifact download, verification, decryption, restore, log replay, application startup, and data validation.
- Tool logs, errors, warnings, resource metrics, and storage consumed.
- Schema, count, invariant, transaction reconciliation, and smoke test results.
- Measured RTO duration, RPO data point, and detected discrepancies.
- PASS/FAIL/INCONCLUSIVE verdict, verifier, and follow-up actions.

Evidence must be traceable to the specific backup ID and restore run. Do not merely take a dashboard screenshot or save a "backup successful" line; retain manifests, logs, and reconciliation results per retention policy.

## 12. Hands-On Example: Restoring a Full Backup and Transaction Logs

Suppose an order service runs nightly full backups and archives transaction logs continuously. The team must prove backups are readable and restorable to the nearest point before a simulated incident.

**Preparation:** select a backup ID, record the manifest, database/tool versions, key reference, and required transaction log range. Provision an isolated restore environment with compatible versions, adequate capacity, and no connections to production payment/notification systems.

**Artifact verification:** confirm object existence, size, checksum, manifest, and continuous log chain. Use a compatible tool to read metadata and verify contents. If a log segment is missing, stop claiming recovery to the target time and log the chain error.

**Restore:** decrypt/decompress, materialize the full backup, replay logs to the target point, and record step durations. Keep production workloads out of scope; run only test data against the restored environment.

**Validation:** check schemas/indexes/constraints, order counts by range, acknowledged transaction IDs, payment/order relationships, and invariants. Run order-reading journeys and create a new test transaction to verify the application can use the restored data.

**Recovery measurement:** record start time, database ready, application ready, SLI threshold met, and data reconciliation completed. Compare against RTO; reconcile the last acknowledged transaction against the recovery point to calculate RPO.

If the artifact is readable but log replay fails, the backup fails to meet the target-point restore objective. If restore completes yet acknowledged transactions are missing, the result is FAIL. If the restore environment halts due to a test host failure before the artifact can be evaluated, the result may be INCONCLUSIVE and must be re-run with a valid environment.

## 13. Backup and Restore Test Plan Template

The template below describes a single test run. Replace placeholders with approved values and do not put secrets into the file.

```yaml
backup_restore_validation:
  test_run_id: backup-restore-check-001
  backup:
    backup_id: approved-backup-id
    type: full_plus_transaction_logs
    created_at: approved-timestamp
    manifest: manifest-reference
    artifact_parts: expected-part-list
    checksum_method: approved-method
    encryption_key_reference: key-reference-only
  compatibility:
    database_version: approved-compatible-version
    backup_tool_version: approved-tool-version
    schema_version: approved-schema-version
  restore_target:
    environment: isolated-restore-test
    production_connections_disabled: true
    capacity_profile: approved-capacity
  validation:
    - artifact_readable
    - checksum_and_chain_valid
    - decryption_succeeds
    - restore_completes
    - schema_and_constraints_valid
    - acknowledged_transactions_reconciled
    - application_smoke_test_passes
  recovery_targets:
    rto: approved_target
    rpo: approved_target
  evidence:
    - backup_manifest
    - integrity_report
    - restore_log
    - transaction_reconciliation
    - application_smoke_test
  result: pending
```

## 14. Common Mistakes

- **Relying solely on backup job status.** A job reporting success does not prove the artifact is readable or restorable.
- **Checking only file existence.** Checksums, manifests, part counts, and chain validation are required.
- **Checking only checksums.** Checksums do not prove the chain is complete, keys remain usable, or business data is accurate.
- **Reading metadata without an actual restore.** Fails to uncover decryption, compatibility, log replay, resource, or target configuration errors.
- **Testing restore in production.** Risks overwriting or mixing data; use an isolated environment.
- **Ignoring older backups.** Decryption capability or compatibility may be lost within the retention period.
- **Overlooking keys and permissions.** Artifacts may be intact yet impossible to decrypt or download when needed.
- **Comparing only total record counts.** Can miss simultaneous data loss and duplication; check keys and invariants.
- **Treating database ready as recovery complete.** Must verify the application, SLIs/SLOs, queues, and data.
- **Measuring RTO from when the restore command finishes.** Must define the milestone where the service genuinely satisfies its contract.
- **Failing to retain evidence.** Makes it impossible to audit which backup was used, with which tool, and what the outcome was.

A reliable backup is one that can be located, read, integrity-verified, decrypted, and restored in an appropriate environment; post-restore data must be accurate and the application must be usable. Periodically testing both artifacts and the recovery workflow, measuring RTO/RPO, and retaining evidence per backup ID enables teams to catch gaps early before a real incident occurs.
