# Handling Corrupted, Missing, or Inaccessible Backups

A backup is valuable only when it can be located, read, decrypted, and restored into consistent data within a timeframe that meets business requirements. A backup job reporting success does not prove the backup is usable during an incident. Files can suffer silent corruption, lose a segment, lose metadata, sit in an unreachable storage region, or depend on a misplaced encryption key.

In reliability testing, teams must proactively induce and handle these scenarios. The objective is early detection of unusable backups, selecting reliable alternative recovery sources, restoring within RTO/RPO bounds, and proving post-recovery data satisfies business invariants. This lesson belongs to the reliability testing module, focusing on SLIs/SLOs, fault injection, post-incident recoverability, and testing evidence.

## Learning Objectives

After completing this lesson, you will be able to:

- Distinguish corrupted backups, missing backups, and inaccessible backups based on symptoms and evidence.
- Verify integrity of individual files, manifests, metadata, full/incremental/differential chains, and recovery logs.
- Select alternative recovery sources when a backup or chain component is unusable.
- Design safe fault injection scenarios for storage errors, access permissions, encryption keys, catalogs, and data.
- Execute restores in isolated environments, verify application consistency, and measure RTO/RPO.
- Build SLIs/SLOs tracking real recoverability rather than only backup job status.

## 1. Recognizing the Three Failure Categories

These three categories can occur simultaneously yet must be classified separately because diagnosis and remediation differ.

| Category | Common Symptoms | Primary Risk |
|---|---|---|
| Corrupted backup | Hash mismatch, decompression/block-read errors, invalid signature, malformed format, restore halts midway | Data altered or cannot be read completely |
| Missing backup | Missing files, chunks, volumes, manifests, catalogs, WAL/binlogs, or a link in an incremental chain | Cannot reconstruct required state at the target timestamp |
| Inaccessible backup | Timeouts, DNS/network errors, access denied, bucket/vault unavailable, missing keys or credentials | Cannot retrieve data even though the backup may remain intact |

Never conclude a root cause solely from a generic message like "restore failed." Pinpoint which step failed: locating the backup, downloading data, verifying checksums, decrypting, assembling the chain, applying logs, starting services, or verifying post-restore data.

A backup with a valid checksum can still contain application data already corrupted prior to backup. Conversely, a restore failing due to missing permissions does not prove the backup file is corrupted. Distinguishing physical integrity, chain completeness, and logical data correctness is foundational to selecting the right recovery approach.

## 2. Components to Verify Before Restoring

A backup is rarely a single data file. Depending on technology, recovery may depend on:

- **Backup data:** files, blocks, snapshots, objects, volumes, or stored chunks.
- **Manifests and checksums:** component lists, sizes, ordering, identifiers, and integrity values.
- **Catalogs and metadata:** backup location details, backup type, timestamps, versions, dependency links, and retention policies.
- **Log chains:** WAL, transaction logs, binlogs, or journals required to recover to a specific point in time.
- **Keys and decryption details:** encryption keys, key-encryption keys, secrets, or key management services.
- **Recovery configuration:** software versions, schemas, compatibility parameters, device mappings, and service configs.
- **Permissions and access paths:** accounts, roles, network routes, endpoints, DNS, certificates, and repository access policies.

Before taking action, start an incident log containing run ID, backup ID, backup timestamp, target recovery timestamp, storage source, backup type, dependent components, observed error, and operator. This record keeps attempts distinct and prevents accidentally altering initial evidence.

### 2.1. Verifying the Backup Chain

Full backups usually serve as standalone starting points, while incremental backups require a base full and all incremental parts in order. Differential backups usually require a base full and the appropriate differential. Exact implementation varies by product, so consult manifests and system recovery guides rather than guessing from filenames alone.

For example, if the state to recover depends on `full-100`, `inc-101`, `inc-102`, and transaction logs up to time T, missing `inc-101` can prevent applying subsequent parts. `inc-102` cannot be treated as standalone if its format references blocks from prior parts.

```text
Full F100
   |
   +--> Incremental I101
            |
            +--> Incremental I102
                     |
                     +--> Transaction logs up to time T
```

Before restoring, verify:

1. A compatible base full exists for the chosen recovery point.
2. All mandatory incremental/differential components exist in exact order.
3. The manifest confirms matching identifiers, sizes, and dependency links.
4. Recovery logs are continuous up to the target timestamp with no unrecoverable gaps.
5. Software versions and backup formats are compatible with the restore tool.

If a mandatory link is missing, mark that chain ineligible for restoring to the chosen point. Pick another complete chain or an earlier recovery point backed by full evidence. Never stitch parts from different chains merely because filenames or timestamps look close.

## 3. Handling Corrupted Backups

### 3.1. Distinguishing Physical vs. Logical Corruption

Physical corruption is detectable via checksums, hashes, signatures, block read errors, decompression failures, or format errors. Logical corruption occurs when backed-up data was already inconsistent, accidentally deleted, encrypted by malware, or contained business bugs prior to backup. Checksum verification proves only that read bytes match recorded checksums; it does not prove data makes business sense.

For physical checks, compare each component's checksum against a trusted manifest. If manifests and data share the same storage where both could be altered together, verify signatures or independent metadata sources if supported. Check sizes, chunk counts, format versions, and decryptability. With repositories supporting server-side checksums, reconcile them against client-side checks per provider contracts.

### 3.2. Isolating Corrupted Copies and Finding Alternatives

When a corrupted backup is detected:

1. Record the backup ID, failing component, expected checksum, actual checksum, logs, and detection time.
2. Mark the backup or affected chain ineligible for restore so schedulers do not keep picking it as a valid source.
3. Preserve originals and investigative evidence; test against copies or in an isolated environment.
4. Locate an independent copy, the newest intact full backup, or a replica stored in another region/provider.
5. Re-verify the entire dependency chain and logs before starting restore from the alternative source.

Never overwrite a broken backup with new data while keeping the old identifier. Replacements must create a new version or backup ID with new manifests and checksums so audit history separates original copies from replacements.

If a chunk is corrupted in a deduplicated store or block-level backup, restore the chunk from another source only when exact contents and versions can be verified. Never fabricate dummy chunks, ignore read errors, or mark restore successful when the tool skipped mandatory data.

### 3.3. Choosing a Recovery Point When a Backup Is Corrupted

Pick a recovery point in verifiable priority order:

- An independent, complete backup chain recovering closest to RPO.
- An older intact full backup paired with continuous logs to an appropriate point.
- An independently verified copy in another storage region.
- A reproducible source or consistent replica, if evaluated and authorized as a recovery source.

If no source meets RPO, explicitly document the closest recoverable data point and data at risk of loss. Accepting RPO overruns must follow incident procedures and business authority. Never conceal data loss gaps by reporting restore success.

## 4. Handling Missing Backups

Missing backups can mean an entire backup is absent, files or chunks are missing, metadata is missing, keys are missing, or logs required to reach the target time are absent. Pinpoint exactly what is missing and whether it is mandatory for the chosen recovery path.

### 4.1. Missing Files or Chunks

Reconcile manifest component lists against actual repository inventory. Check whether objects were expired by lifecycle policies, transitioned to cold tiers, had incomplete multipart uploads, or reside in another region. If backups span multiple volumes, verify volume order and total count.

If a missing part can be retrieved from an independent copy, verify backup ID, version, size, and checksum before inserting it into the restore chain. If unrecoverable, disqualify that chain for the affected recovery point. An earlier full backup or timestamp may be selected, provided all dependencies are complete.

### 4.2. Missing Catalogs or Metadata

A lost catalog does not necessarily mean backup data is lost. However, without reliable metadata identifying backup types, order, versions, and dependencies, manually guessing file assemblies can cause bad restores.

Attempt to rebuild the catalog from independent metadata copies, signed manifests, or vendor-supported scan functions. After rebuilding, cross-check backup lists, identifiers, timestamps, and dependencies against another inventory source. Only use a rebuilt catalog once required relationships are verified.

### 4.3. Missing Transaction Logs or Log Gaps

To recover to a specific timestamp, databases may need continuous WAL, transaction logs, or binlogs following the full backup. If a log segment is missing, never assume subsequent logs can automatically bridge the database across the gap.

Identify the last continuously applicable log and corresponding data point. If the system maintains an independent log source, inspect and supplement missing segments from it. Otherwise, pick an earlier recovery point and calculate actual RPO. Post-restore, verify the last committed transaction and which transactions cannot be recovered.

### 4.4. Missing Encryption Keys or Secrets

Encrypted backups without decryption keys may be physically intact yet completely unusable. Verify key IDs, key versions, KMS/HSM access, rotation policies, key backups, and permission recovery workflows. Never write secret keys into logs or test documents.

Tests must prove on-call staff can obtain keys through approved procedures with an audit trail, without relying solely on one individual or a system residing in the same failure domain. If a key was permanently destroyed with no valid copy, document that the backup is undecryptable; no checksum tool can fix a lost key.

## 5. Handling Inaccessible Backups

When backups are inaccessible, first pinpoint which layer is failing. Diagnosis covers DNS, networking, endpoints, TLS/certificates, IAM/ACL permissions, expired accounts, rate limits, storage region outages, archive tier status, quotas, or key management services.

| Failure Layer | How to Check | Common Remediation |
|---|---|---|
| Network/DNS | Check name resolution, routes, firewalls, and endpoint connectivity | Restore routes or rules per approved changes |
| Authentication | Check service identities, tokens, expirations, and system clocks | Re-issue credentials via secret manager and review audits |
| Authorization | Check roles, bucket policies, ACLs, and read/decrypt permissions | Restore minimum required permissions |
| Certificates/TLS | Check certificate expiry, trust chains, and TLS configuration | Update certificates or trust stores per procedure |
| Storage tier | Check if objects sit in archive/cold tiers and rehydration times | Initiate rehydration; include wait time in RTO planning |
| Storage service/region | Check service status and alternate endpoints | Use verified independent copies or fallback regions |
| KMS/HSM | Check key IDs, decrypt permissions, and key service availability | Restore key access path per security procedures |

Never broaden permissions indiscriminately or disable safeguards just to push a restore command through. Test access with an account holding least-privilege permissions, recording changes, approvers, and outcomes. If storage requires rehydration time, measure that wait duration; a backup that cannot download in time may violate RTO even though the data is intact.

If the primary endpoint is unavailable, check copies in another region or provider. A copy qualifies as a fallback only after verifying access permissions, keys, metadata, and independent restorability. Replication can copy deletions or corrupted data too, so never assume a replica is automatically a clean backup.

## 6. Decision and Recovery Workflow

Apply a consistent workflow to avoid picking the wrong data source under time pressure.

### Step 1: Define Business Objectives

Document the service needing recovery, data scope, target data timestamp, data loss tolerance, and service restoration deadline. Translate these into agreed target recovery points, RPO, and RTO. Identify who holds authority to decide if targets cannot be met.

### Step 2: Inventory Usable Sources

Locate full backups, incrementals/differentials, snapshots, transaction logs, cross-region copies, and offline/immutable copies. For each source, record data age, completeness, checksums, metadata, decryptability, access permissions, and retrieval duration.

### Step 3: Verify Before Restoring

Check manifests, dependency chains, checksums, signatures if present, decryptability, and compatibility. If the tool has a verify or test-read mode, run it on a copy or without altering the source. Passing verify does not replace an actual restore.

### Step 4: Select Source and Document Trade-offs

Pick the source with the strongest evidence meeting the recovery point. If an older point must be used, calculate the loss gap relative to RPO. If alternative sources or manual steps are needed, document rationale, risks, and decision-maker. Never merge chains lacking proven dependency links.

### Step 5: Restore in an Isolated Environment

Restore into a test environment or isolated recovery zone before shifting production traffic. Preserve original backup sources, restrict access, prevent accidental connections to live systems, and stop automated jobs from overwriting investigative data. Verify versions, schemas, configurations, keys, and required dependencies.

### Step 6: Verify Data and Application

Verify physical integrity, data opening, record counts, referential constraints, last transactions, indexes, schemas, and business invariants. Start the application in test mode, run health checks and a defined suite of verification queries or transactions. For distributed data, reconcile related components to confirm snapshots or log chains form a consistent state.

### Step 7: Shift Service and Monitor

Shift traffic only once acceptance criteria pass and authorized owners approve. Monitor errors, latency, queues, newly generated data, and reconciliation metrics. Keep a rollback or cutover-halt plan ready if discrepancies appear after opening the service.

### Step 8: Retain Evidence and Improve

Save backup IDs, selected sources, manifests, check results, restore logs, start/end timestamps, last data point, reconciliation results, and approved exceptions. Document root causes and preventive actions such as fixing retention, backing up catalogs/keys, adding independent copies, or tuning alerts.

## 7. Fault Injection Testing for Backup/Restore

Tests should execute in controlled environments using synthetic data or copies without affecting production data. Each test requires stop conditions, fault scope, recovery criteria, and post-test verification. Never deliberately destroy the sole backup or lose the sole key just to simulate a fault.

| Scenario | Fault Injection Method | Expected Result |
|---|---|---|
| Altered backup file | Modify bytes in a test copy after checksum generation | Verify detects mismatch and excludes the copy as a valid source |
| Missing chunk | Remove one chunk from an incremental chain copy | Manifest or restore detects omission; system picks another chain or earlier point |
| Truncated backup | Interrupt upload or create an undersized test file | Job does not publish completion; restore does not mark success |
| Lost catalog | Hide test catalog while keeping independent metadata | Catalog rebuild procedure is verified prior to restore |
| Out-of-order incremental | Swap part ordering in test environment | Dependency validation rejects invalid chain |
| Broken transaction log | Remove a log segment from test copy | Tool determines last continuous point and reports actual RPO |
| Revoked read permission | Strip permissions from test restore account | Access error classified properly; alerts and permission recovery work |
| Unavailable storage endpoint | Block primary endpoint during controlled window | System switches to verified fallback or flags RTO breach |
| Object in archive tier | Move test object to a tier requiring rehydration | Rehydration time measured and included in recovery duration |
| Unavailable key | Use a test key ID lacking decrypt permission | Restore halts safely without leaking secrets and resumes once key restores |
| Expired certificate | Use an expired test certificate | TLS error recognized and handled per runbook |
| Logically bad data | Take test backup after an intentional accidental delete | Business checks catch bad data despite valid checksums |
| Mid-restore failure | Halt restore process midway and restart per guide | Safe resume or retry possible; no false completion announced |
| Replica copies corruption | Sync an intentionally altered test dataset to replica | Test shows replicas are not automatically clean backups |

### 7.1. Example: Incremental Chain Missing One Segment

Suppose a system has a full backup at 00:00, incrementals at 01:00, 02:00, and 03:00, plus transaction logs up to 03:45. The goal is recovering data close to 03:30. In a test environment, intentionally make the 02:00 incremental unreadable.

1. Run verify and record manifests for the full, each incremental, and logs.
2. Start restore to 03:30; confirm the tool catches the invalid 02:00 link and does not report completion.
3. Supply an independent copy of the 02:00 incremental with a matching checksum, then re-verify the whole chain.
4. If no replacement exists, pick the earliest recovery point with a complete chain; determine how far transaction logs apply continuously.
5. Restore into an isolated environment; inspect final transactions and business invariants.
6. Measure time spent locating alternatives, downloading data, restoring, and verifying; compare final data point against RPO.

Pass criteria are not merely the restore command exiting cleanly. The selected chain must be complete, data must pass logic checks, and reports must accurately state the final recovery timestamp.

### 7.2. Example: Backup Exists Yet Is Inaccessible

Suppose the manifest shows the full backup intact with verified checksums, yet the restore account receives access denied reading objects. Tests must prove the on-call team identifies the permission error, restores the exact least-privilege role via approval workflows, regains object access, and resumes restore. Measure both approval wait time and permission restoration time because they directly affect RTO.

Another variation is an object sitting in an archive tier. The system must recognize rehydration time, surface wait status, and update RTO forecasts. If wait time exceeds thresholds, the runbook must identify usable fallback sources and who decides to switch.

## 8. SLIs, SLOs, and Measuring Recoverability

The metric "backup job succeeded" fails to describe recoverability. Measure from backup creation through backup verification, and on to when data and applications actually work after restore.

| SLI | How to Measure | Meaning |
|---|---|---|
| Verified backup ratio | Backups passing checks / total backups due for checks | Reliability of the backup repository |
| Restore success ratio | Test restores meeting full criteria / total test restores | Practical usability of backups |
| Age of last verified restore | Time since the latest successful restore drill | How long the organization has gone without fresh recovery proof |
| Complete backup chain ratio | Recovery points with full dependencies / total checked points | Ability to pick valid recovery points |
| Time to detect bad backup | Time from fault emergence to system detection | Earliness of integrity controls |
| Time to retrieve backup | Time from access request to data ready for restore | Impact of network, permissions, and storage tier |
| Time from restore to app ready | Time from recovery start to health checks and business checks passing | Actual RTO |
| Post-restore data discrepancy | Count of failing invariants or reconciliations | Accuracy of recovered data |
| Usable independent backup sources | Count of copies accessible, decryptable, and restorable independently | Resilience against single-domain failures |

SLOs must reflect service requirements and data criticality. For instance, set an objective that every critical system passes at least one test restore per defined cycle, or that a specified percentage of verified recovery points meet RPO. Each SLO needs a measurement window, service scope, pass conditions, and an owner.

### 8.1. Measuring RTO

RTO is the maximum acceptable time to restore a service to a defined operating level. When measuring, record stages separately: detection and decision, locating backup source, permission/key recovery, rehydration or data download, restore, log application, data validation, application startup, and traffic shift.

The RTO endpoint must be defined business readiness, not merely when the restore command finishes. If the application cannot yet process transactions or data has not passed reconciliation, the service has not reached recovery conditions. Recording per-stage timestamps pinpoints where RTO budget is consumed most.

### 8.2. Measuring RPO

RPO is the maximum acceptable data loss tolerated after an incident. Record the timestamp of the last acknowledged transaction in restored data and compare against incident time or required data time per test definition. State timezones, time sources, and transaction types counted.

If missing logs restrict recovery to 02:15 when the goal was 03:00, report the gap explicitly. Do not infer RPO from backup file creation timestamps when the system relies on transaction logs or replication to reduce data loss. For multi-service systems, inspect each component's data point and confirm they form a compatible business state.

## 9. Safeguards to Reduce Corruption or Loss Risk

Preventive measures lower incident probability and improve fallback odds:

- Maintain multiple copies across distinct failure domains; consider the 3-2-1 rule and an offline or immutable copy suited to the threat model.
- Verify checksums on write, on read, and during periodic scrubs; store manifests and metadata independently.
- Enforce controlled retention and lifecycle policies; alert before deleting or tiering data needed for recovery chains.
- Protect backups with least privilege, MFA for admin actions, audit logs, and tamper/deletion protection where appropriate.
- Back up and drill recovery of catalogs, configurations, encryption keys, and repository access details.
- Monitor capacity, upload errors, chunk counts, replication lag, backup age, and transaction log continuity.
- Perform periodic test restores from actual sources, including fallback sources and alternate environments/regions.
- Keep runbooks accessible even when primary documentation or identity systems are down.

Immutable backups or replicas do not replace restore testing. Immutability protects against modification/deletion during retention per policy; it does not guarantee original contents are accurate, complete, or decryptable. Replicas boost availability yet can replicate logic bugs. Only a full restore and verification yields end-to-end recovery proof.

## 10. Evidence and Completion Criteria for a Test

An auditable restore report must record:

- Objectives, scope, environment, run ID, and operator.
- Target RPO/RTO, desired recovery point, and selection rationale.
- List of backup sources, identifiers, manifests, dependency chains, and checksum/signature results.
- Injected or observed faults, timestamps, affected components, and related logs.
- Decisions to disqualify faulty sources, pick alternatives, or accept older recovery points.
- Per-stage durations, final data timestamp, and application readiness timestamp.
- Logic check, data reconciliation, health check, and test transaction results.
- Deviations from RTO/RPO, approved exceptions, and remediation actions.

A test is marked passing only when:

1. The selected source has valid manifests and dependency chains; required components are readable and decryptable.
2. Restore completes without skipping mandatory data or hiding errors.
3. Post-restore data satisfies defined technical checks and business invariants.
4. Final data timestamp meets RPO and service readiness meets RTO, or exceptions are documented and approved per process.
5. Evidence suffices to reproduce the recovery path and justify every decision.

If no valid backup is found, recoverability fails and an incident response plan is required. If restore succeeds yet exceeds RTO or RPO, record the corresponding target miss. If manual steps are required to unlock or restore permissions, measure that duration and retain the audit trail; never exclude it merely because it happened outside the backup tool.

## 11. Consolidated Operational Workflow

When encountering an alert for corrupted, missing, or inaccessible backups, follow this sequence:

1. Classify the failure and isolate the failing step: inventory, access, read, verify, decrypt, chain assembly, log application, or application validation.
2. Preserve logs, manifests, and originals; record backup IDs, timestamps, and impact scope.
3. Check independent sources, catalogs, keys, and dependent components to identify which chains remain eligible.
4. Pick a recovery point meeting business requirements; estimate actual RPO and retrieval time upfront.
5. Restore in an isolated environment and verify data and applications against predefined criteria.
6. Shift services only after passing evidence and proper authorization; monitor reconciliation post-cutover.
7. Report actual RTO/RPO, root causes, invalid backup sources, and preventive actions.

Reliable backup capability is proven by recovering accurate data and returning services to operation when primary backup sources fail. Early detection of corrupted copies, understanding dependency chains, maintaining keys and permissions, keeping independent sources, and rehearsing restores with clear evidence enable organizations to handle corrupted, missing, and inaccessible backups alike.
