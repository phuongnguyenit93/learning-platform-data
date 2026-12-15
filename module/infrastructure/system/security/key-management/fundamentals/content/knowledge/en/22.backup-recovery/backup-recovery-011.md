# Restore Testing

A backup is only valuable when an organization can restore it at the right time, within the right scope, and while continuing to protect cryptographic secrets. In a key management system, restore testing must demonstrate that multiple components work together: key material or key objects in the KMS/HSM, metadata and access policies, wrapped data encryption keys (DEKs), ciphertext, application configuration, and key lifecycle state. Merely confirming that a backup file exists or that a backup command returned success does not prove the system can decrypt data after an incident.

Restore testing is the controlled recovery from a selected backup into an authorized environment, followed by verification of integrity, usability, and security constraints. This activity connects directly to the entire key lifecycle: key generation and provisioning, storage in KMS/HSM, usage for encryption or signing, rotation, revocation, permission revocation, and key material destruction. The goal is to restore service when needed without accidentally returning an expired, revoked, or compromised key to an active state.

## 1. Why Must Restore Be Tested?

Backups may be missing, corrupted, encrypted under an inaccessible key, or out of sync with backed-up data. An HSM may restore a key object yet lack permission configurations; a data store may restore ciphertext yet lack the KEK version used to unwrap the DEK; a KMS may restore key material while the application alias points to a different version. These errors often appear only when the restoration procedure is actually executed.

Restore testing helps answer critical operational questions:

- Can the exact backup be retrieved and its origin and integrity verified?
- Can authorized personnel recover keys through quorum or dual control workflows?
- Does the restored key have the right version, algorithm, purpose, and lifecycle state?
- Can DEKs be unwrapped and data decrypted using the right AAD or context?
- Does the service recover within committed RTO and RPO targets?
- Are revocations, compromise events, and destruction requests that occurred after the backup timestamp re-applied?
- Does the system continue to deny unauthorized operations after restoration?

A solid test must verify both happy paths and denial cases. If a revoked key can still sign or encrypt new data after a restore, the test has uncovered a severe security flaw even if sample decryption succeeded.

## 2. Defining Exact Backup and Restore Scope

No single file represents the entire state of key management. Before planning, enumerate components and their dependency relationships.

| Component | Content to Protect or Recreate | What to Verify During Restore |
|---|---|---|
| Key material or key object | Symmetric keys, private keys, key objects in KMS/HSM, or references to external keys | Correct version, security domain, algorithm, and state; do not assume every key can be exported |
| Key metadata | `key_id`, version, fingerprint, purpose, cryptoperiod, owner, custodian, parent/child relationships | Do not confuse aliases with version identifiers; preserve linkage to ciphertext and workloads |
| Access policies | IAM, roles, grants, policies, quorum, and admin permissions | Restore to current approved baseline; avoid restoring previously revoked permissions |
| KMS/HSM configuration | Partition, backup domain, provider references, cluster config, and required connectivity | Compatibility with provider backup/restore mechanisms; verify hardware status and security domain |
| DEKs and wrapped DEKs | DEKs stored in protected zones or DEKs wrapped by a KEK | Exact DEK can be unwrapped; context, tenant, and KEK version match |
| Encrypted data | Ciphertext, nonce/IV, tag, AAD, format, and record metadata | Data and key versions restored from consistent points |
| PKI and digital signatures | CA keys, certificate database, serial numbers, CRL/OCSP state, trust chain, and timestamp evidence | Key/certificate relationships and revocation state restored; do not resurrect revoked certificates |
| Logs and events | Audit logs, rotation, revocation, compromise, destroy, and approvals | Events occurring after the backup timestamp can be replayed or reconciled |
| Application configuration | Key references, alias mappings, endpoints, algorithms, and ciphertext formats | Application calls exact key version and handles errors safely when keys are unavailable |

Scope varies by architecture. A managed KMS service may provide availability, replication, or internal recovery mechanisms; users may not be permitted to export key material. For self-managed HSMs, backups may depend on backup domains, compatible hardware, and multi-person secret-holding workflows. For external key managers, connectivity to the external key-holding system must also be tested. Use provider-supported mechanisms and verify product-specific limits; do not assume a server snapshot can replace cryptographic HSM backup.

### 2.1. Distinguishing Key Backup from Data Backup

Data backups usually store ciphertext along with nonces, tags, and metadata needed to read the data. Key backups store or protect access to key material and key objects. Both backup types must have explicit version linkages. If a data backup references KEK `v12` while the key backup only contains `v11`, the restore process may fail to unwrap DEKs.

With envelope encryption, applications typically encrypt data using a DEK, then wrap the DEK with a KEK. Wrapped DEKs can be stored with ciphertext, yet the KEK required for unwrapping must still be protected independently. If only ciphertext and wrapped DEKs exist while the KEK is lost, data still cannot be decrypted. If only the KEK is restored while wrapped DEKs, nonces, tags, or AAD are missing, full decryption cannot be reconstructed either.

### 2.2. Protecting Backups of Keys Themselves

Do not store plaintext key material in regular backups, logs, source repositories, or ticket systems. If key material must be backed up, use protection mechanisms designed for that key type, such as HSM secure backup, wrapping with an independent backup key, or controlled escrow procedures. The key protecting backups must have its own trust domain and recovery plan; encrypting a backup with the sole key being backed up creates a circular dependency.

For root keys or critical backup keys, dual control, split knowledge, and M-of-N quorum may apply. No single individual may unilaterally obtain enough components to restore. Secret shares must be distributed, stored, and inventoried per procedure; quorum testing should use actual share holders or approved rehearsal procedures without recording secret shares into minutes.

## 3. Setting RPO and RTO Targets for Keys and Data

RPO (Recovery Point Objective) is the acceptable amount of data or state loss measured in time. RTO (Recovery Time Objective) is the target duration to restore a service. Do not apply a single number across the entire system if components have varying criticality.

| Component | Questions for Setting RPO | Questions for Setting RTO |
|---|---|---|
| KMS/HSM and key metadata | How many creation, rotation, grant, or state-change events can be tolerated as lost? | How soon must encryption/decryption or signing operations be restored? |
| Revocation and audit events | Can a revocation or compromise event be tolerated as missed? | How soon must blocking states and audit evidence be re-applied? |
| Wrapped DEKs and ciphertext | How many latest transactions or records can be lost? | How soon must data be readable or writable again? |
| PKI and digital signatures | How many certificate, serial, or revocation-state changes can be lost? | How soon must signature verification or authorized CA operations be restored? |
| IAM and configuration | Which policy version can be restored while still meeting current controls? | How soon must least-privilege permissions be restored for services? |

The RPO of revocation events usually needs to be tighter than that of ordinary configuration. If a backup was taken before a key was compromised or revoked, restoring that snapshot without replaying newer events can reintroduce a dangerous state. Therefore, event logs must be protected and current state must be reconciled independently of snapshots.

RTO must account for approval requests, quorum assembly, HSM preparation, metadata restoration, policy enforcement, decryption testing, and application recovery. Do not measure only how long a single import or restore command runs. RPO/RTO must be measured during drills and adjusted whenever architecture, key count, data volume, or approval workflows change.

## 4. Preparing a Restore Test

Before execution, define test objectives, scope, accountable owners, environment, backup point, and pass criteria. The plan must be detailed enough for another team to repeat and evaluate results.

Key preparation conditions:

1. **Approval and role assignment:** identify requester, operator, quorum holders, independent verifier, and risk acceptor. Do not let one person both perform restoration and self-approve sensitive outcomes.
2. **Isolated environment:** use a dedicated account, network, HSM partition, or KMS project for recovery testing. Block unnecessary connections to production; prevent test applications from overwriting real data or policies.
3. **Selected backup:** record ID, timestamp, storage location, backup type, incremental chain if any, tool version, and retention state. Choose a copy representative of realistic scenarios, including an older backup point if testing point-in-time recovery.
4. **Integrity evidence:** verify the manifest, signatures, or checksums per design. The manifest must link the backup to key versions, data, timestamps, and schema versions.
5. **Test dataset:** prepare sample ciphertexts, nonces/IVs, tags, AAD, and expected outputs. Use synthetic or approved data; do not put sensitive plaintext into logs or unauthorized environments.
6. **Permission recovery workflow:** prepare a list of least-privilege permissions and approvers. Do not restore full legacy admin permissions just to make the test run faster.
7. **Stop conditions:** define immediate halt criteria, such as detecting an untrusted backup source, wrong security domain, key fingerprint mismatch, restore commands capable of impacting production, or exposed secrets.
8. **Cleanup plan:** define how to disable and destroy test key objects, erase temporary data, and revoke credentials after completion.

Do not use a restore test for ad-hoc experimentation on production. If a production failover drill is needed, use a separate runbook, approvals, blast-radius limits, and a verified rollback mechanism.

## 5. Step-by-Step Restore Testing Procedure

### Step 1: Record Initial State

Save the test ID, participants, scope, start time, RPO/RTO targets, key ID/version, provider, backup ID, and dependencies. Record the current lifecycle state from an authoritative management source. This allows before-and-after comparison and reveals changes occurring while the test is running.

### Step 2: Select and Verify the Backup

Read the manifest and verify signatures or checksums using a trust anchor independent of the backup storage location. Check that the backup belongs to the right system, tenant or security domain, timestamp, and incremental chain. Verify the backup has not been replaced or past retention expiry.

Checksums detect data modification when the reference value is protected. An unauthenticated checksum can be altered by an attacker alongside the backup. Therefore, critical manifests should be signed or authenticated with an independent key and stored in a controlled area. Verification results must log reference IDs and statuses without putting secrets into logs.

### Step 3: Prepare the Recovery Domain and Quorum

Initialize the HSM/KMS recovery environment per provider guidelines. Verify compatible firmware, software versions, backup domain, partition, and configuration. If multiple secret holders are required, execute the quorum workflow and log who participated, timestamps, and approval outcomes without storing secret shares.

Do not lower quorum thresholds or temporarily bypass dual control to shorten RTO. If secret holders or compatible hardware are missing, record this as a recoverability failure and handle it according to the approved contingency plan.

### Step 4: Restore Key Objects and Metadata

Restore key objects or connect to the key service using supported mechanisms. Cross-check version identifiers, fingerprints or public keys, algorithms, purposes, creation timestamps, and states. Newly restored keys should remain in a restricted or isolated state until policy reconciliation and lifecycle event checks finish.

Do not rely solely on aliases as proof. Aliases may have been repointed to newer versions after the backup was created. Inventory must map aliases, key IDs, and specific versions. If the provider assigns a new resource reference after restoration, store the mapping between the new reference and the old logical identifier per organizational conventions.

### Step 5: Apply Current Policies and Identities

Restore policy metadata from the backup for reference, then reconcile against the current effective IAM and policy baseline. Grant least-privilege permissions for required test operations; separate key object administration from key usage permissions. Review old grants, decommissioned service accounts, temporary roles, and credentials that may have been revoked.

Backup policies may contain permissions removed after the backup timestamp. Do not apply them verbatim without comparing against current state. Test both allowed operations and operations that must be denied—for instance, a workload allowed only to decrypt data belonging to its own tenant and denied key material export.

### Step 6: Replay Post-Backup Events

Cross-check the snapshot against an independent audit log or event ledger. Find events occurring after the backup point: rotation, suspension, revocation, compromise, owner changes, grant revocations, destruction requests, or trust anchor changes. Re-apply events following defined ordering and processing rules.

This step is especially critical. A snapshot prior to revocation may show the key in an `ACTIVE` state. If the key was revoked after the snapshot, restoration must not reactivate it. A pre-destruction snapshot may also hold a copy of key material intentionally deleted for crypto-erasure. Authoritative tombstones or destruction events must prevent old copies from being reused against policy.

### Step 7: Restore Data and Dependencies

Restore ciphertext, nonce/IV, tag, AAD, wrapped DEKs, and required metadata from the chosen consistency point. Verify every wrapped DEK references the correct KEK version. If data and key metadata were backed up at different timestamps, prove version compatibility; do not guess key versions from current aliases.

For PKI, restore the certificate database, serial numbers, CRL/OCSP states, chains, and timestamp info per CA procedures. Verify that restoration does not erase certificates revoked after the snapshot. For digital signatures, distinguish new signing capability via the private key from historical signature verification via the public key and timestamp evidence.

### Step 8: Run Cryptographic Verification

Perform checks appropriate to the key type:

- **Symmetric keys:** decrypt a known test ciphertext, supplying the exact nonce/IV, tag, and AAD; compare output against the expected value or digest of the test plaintext.
- **AEAD keys:** in addition to the success case, flip one bit in the ciphertext, tag, or AAD and confirm the operation is rejected. Unauthenticated plaintext must never be returned.
- **Asymmetric key pairs:** use the restored private key to sign a test message, then verify with the corresponding public key; cross-check fingerprint and certificate chain.
- **Wrapping keys:** unwrap a test DEK under the exact context; confirm contexts for another tenant or purpose are rejected.
- **HSM:** verify self-tests, partition state, non-exportable attributes, and configured usage constraints. Use vendor-provided verification mechanisms; do not export raw keys merely to compare them.
- **Access controls:** confirm valid principals can perform intended operations and unauthorized principals are denied.

A KCV (Key Check Value) or fingerprint helps detect wrong keys, but does not replace decryption, signature verification, and policy checks. Do not expose check values in a way that facilitates inferring key material; store them per metadata and audit policies.

### Step 9: Application Integration Testing and RTO/RPO Measurement

Start the test workload against the restored key reference. Test business flows as required: reading historical data, writing new data under the current key version, KMS/HSM error handling, retries, timeouts, and caching. Measure duration from the start of the recovery workflow until service criteria are met—not merely the time to restore the key object.

Compare restored data against the selected backup point to determine actual RPO. Record missing records or events, if any. If an operation only succeeds by using overly broad administrative permissions, the test fails security criteria even if the application runs.

### Step 10: Isolation, Cleanup, and Evidence Archival

After testing, disable or destroy test key objects per plan, revoke temporary credentials, delete test data, and confirm no network/access path remains from the test environment to production. If retaining evidence, store only metadata, redacted logs, test results, manifest references, and approvals. Do not store plaintext, raw keys, recovery shares, or tokens in reports.

## 6. Essential Cryptographic Checks

Restore testing should not stop when the provider reports `SUCCESS`. Each property must be checked against targets.

| Check | Execution Method | Pass Criteria |
|---|---|---|
| Backup provenance | Verify manifest signature or MAC via an independent trust anchor | Manifest is valid, matches the right system and exact backup ID |
| Integrity | Verify checksums/hashes of components and backup chain | No missing components or unexpected discrepancies |
| Exact key version | Cross-check key ID, version, fingerprint, or public key | Matches inventory and data references |
| Sample decryption | Decrypt test ciphertext with nonce, tag, and AAD | Plaintext or digest matches known result |
| AEAD authentication | Test invalid tag or AAD | Operation fails and returns no unauthenticated plaintext |
| Signing key pair | Sign with private key, verify with public key | Signature is valid and certificate chain is correct |
| Permissions | Test authorized principal and unauthorized principal | Permitted actions succeed; unauthorized actions are denied |
| Lifecycle state | Check revoked, compromised, or destroyed keys | Not improperly transitioned back to active state |
| Service recoverability | Run smoke test through application | Business flow meets criteria and RTO/RPO |

Test vectors must be managed as sensitive test data. Generate vectors through a controlled process, keep expected results independent of the backup under test, and avoid using real production data. When a test requires decrypting an old data sample, specify the key version, context, and policy authorizing use of that key.

## 7. Recovering Systems Using Envelope Encryption

Envelope encryption creates a dependency chain: data is encrypted by a DEK; the DEK is wrapped by a KEK; applications need metadata to locate the KEK and the context required for unwrapping. Restore must verify this entire chain.

```mermaid
flowchart TD
    A[Select data backup and key metadata] --> B[Verify manifest and consistency point]
    B --> C[Restore KMS or HSM]
    C --> D[Reconcile KEK version and policy]
    D --> E[Replay rotation, revoke, and destroy events]
    E --> F[Restore wrapped DEK and ciphertext]
    F --> G[Unwrap DEK with exact context]
    G --> H[Decrypt ciphertext and verify AEAD]
    H --> I[Test permissions and application]
    I --> J[Store evidence, clean up environment]
```

Suppose a record has ciphertext encrypted with `DEK-42`, and this DEK is wrapped by `KEK-7`. The data backup stores ciphertext, nonce, tag, AAD, and wrapped DEK; the KMS/HSM backup must enable recovery or valid access to `KEK-7`. If the organization rotated to `KEK-8`, inventory must specify within what scope `KEK-7` is still allowed to unwrap. If `KEK-7` is compromised or destroyed, unwrapping cannot be automatically permitted merely because an old backup still exists.

When only the KEK changes and the DEK remains safe, the DEK can be rewrapped under the new KEK without re-encrypting all ciphertext. When the DEK is compromised, rewrapping the old DEK does not remove risk; a new DEK must be generated and data re-encrypted per plan. Tests should distinguish these two cases to prove recovery does not violate data protection policies.

## 8. Handling Revocation, Compromise, and Crypto-Erasure During Restore

Restore is a moment when old states can easily resurface. Three scenarios require dedicated handling.

**Key revoked after backup timestamp:** restore the key object into an isolated state, read the latest event ledger, and re-apply `REVOKED` or equivalent status. If policy allows decrypting legacy data during a transition period, grant decrypt/unwrap permissions strictly scoped by scope and duration. Do not automatically re-grant encrypt/sign permissions.

**Compromised key:** do not return that key copy to normal operation. Backups may hold the same exposed secret, so the backup itself must be treated as potentially affected. Restore service with a new key, evaluate related DEKs/KEKs and ciphertexts, revoke credentials, investigate access scope, and use the old key copy only in an investigative or special recovery environment if approved. If data must be decrypted for migration, require a risk decision, access limits, and dedicated auditing.

**Intentionally destroyed key:** if destruction was performed for crypto-erasure or to fulfill data deletion requirements, do not restore old key material copies to make data readable again. Event ledgers or tombstones must block old snapshots from reversing destruction decisions. If destruction was accidental and the organization holds authority to recover, treat it as an approved exception, verify retention requirements, and document full justification.

One implementation approach is maintaining an append-only lifecycle event ledger with sequence numbers or verifying signatures, stored independently of snapshots. Upon restore, the system takes the snapshot as a starting point and reconciles newer events. Authoritative event sources and conflict resolution rules must be defined before an incident happens.

## 9. Test Scenarios to Rehearse

| Scenario | Objective | Evidence to Collect |
|---|---|---|
| Loss of a key version | Restore exact version and read dependent data | Key fingerprint/version, decryption outcome, recovery duration |
| Loss of an HSM or partition | Recover via secure backup or spare device under quorum | Quorum record, HSM self-test, partition state, sign/decrypt test |
| Accidental key object deletion | Restore or recreate per provider-supported mechanisms | Deletion event, backup ID, resource reference mapping, post-restore policy |
| Loss of a region or KMS endpoint | Fail over to recovery region and verify application | Endpoint, permissions, latency, RTO/RPO, and smoke test results |
| Corrupted backup or missing incremental | Detect before use and pick another valid copy | Manifest verification, checksum errors, backup chain, and copy selection decision |
| Loss of admin credentials | Execute controlled break-glass and quorum | Approvals, participating identities, grant/revocation timestamps |
| Snapshot older than revoke event | Prove restore does not reactivate key | Event replay, final state, negative test for encrypt/sign |
| Snapshot older than destroy event | Prevent restoration of intentionally destroyed key | Tombstone, event sequence, proof key is not reused |
| Suspected compromise | Recover with new key and keep old key isolated | Incident link, policy denial, key replacement, affected data checks |
| CA or signing key recovery | Restore signing/verification capability and certificate state | Key pair match, certificate DB, CRL/OCSP, and test signature |
| Time skew between data and key backups | Verify version compatibility and consistency | Timestamped manifests, dependency map, sample decryption results |
| Ransomware or online backup deletion | Recover from immutable/offline copy and verify origin | Immutability evidence, access rights, manifest signature, and restore test |

Not every scenario needs to run in every drill. Build a schedule based on criticality and risk; compromise, revocation, and root-permission recovery scenarios should be rehearsed periodically because they are easily overlooked in ordinary backup tests.

## 10. Example Test Plan

The example below describes metadata for a test. Names, IDs, and values are illustrative only; it contains no key material or credentials.

```yaml
restore_test:
  test_id: KMS-RESTORE-DRILL-07
  scope:
    service: customer-data-encryption
    provider: kms-hsm-recovery-environment
    key_id: customer-data-kek
    key_version: "v8"
    data_set: synthetic-customer-records
  backup:
    backup_id: backup-2026-11-20T020000Z
    created_at: "2026-11-20T02:00:00Z"
    manifest_signature_check: required
    consistency_point: snapshot-2026-11-20-0200
  objectives:
    rpo_minutes: 60
    rto_minutes: 120
  controls:
    isolated_environment: true
    quorum_required: true
    production_network_access: false
    apply_latest_revocation_events: true
    restore_keys_disabled_until_verified: true
  tests:
    - verify_backup_manifest
    - restore_key_version
    - reconcile_lifecycle_events
    - unwrap_test_dek
    - decrypt_known_ciphertext
    - reject_modified_aad
    - verify_access_denied_for_unapproved_principal
    - application_smoke_test
  acceptance:
    key_version_matches: true
    crypto_tests_pass: true
    revoked_keys_remain_blocked: true
    measured_rto_within_target: true
    measured_rpo_within_target: true
  cleanup:
    disable_test_key_objects: true
    revoke_temporary_credentials: true
    remove_test_data: true
```

The `restore_keys_disabled_until_verified` field is a convention in this illustrative plan, not a built-in property in every KMS. Actual enforcement depends on the provider, HSM, and application architecture. Similarly, `apply_latest_revocation_events` must be backed by an authoritative event source, not merely a flag in a config file.

## 11. Example Post-Restore Verification Flow

The pseudocode below illustrates the verification sequence. Functions are abstract names, not APIs of a specific KMS/HSM.

```text
function verifyRestore(plan):
    assert plan.environment.isolated
    assert verifySignedManifest(plan.backup.manifest)

    restored = restoreKeyObjects(plan.backup, restrictedState=true)
    assert matchKeyVersions(restored, plan.expectedKeyVersions)

    events = loadAuthoritativeEventsAfter(plan.backup.consistencyPoint)
    applyLifecycleEvents(restored, events)
    applyCurrentAccessBaseline(restored)

    assert revokedAndCompromisedKeysRemainBlocked(restored)

    dek = unwrapTestDek(
        restored.keyVersion,
        plan.testVector.wrappedDek,
        plan.testVector.context
    )
    plaintext = decryptAead(
        dek,
        plan.testVector.ciphertext,
        plan.testVector.nonce,
        plan.testVector.tag,
        plan.testVector.aad
    )
    assert digest(plaintext) == plan.testVector.expectedDigest

    assert modifiedAadIsRejected(dek, plan.testVector)
    assert unauthorizedPrincipalIsDenied(restored)
    result = runApplicationSmokeTests(plan.application)

    recordEvidence(plan, restored, events, result)
    cleanupRecoveryEnvironment(plan)
    return evaluateRpoRtoAndAcceptance(plan, result)
```

In real implementations, handle errors at every step, ensure cleanup always runs on test failure, validate caller permissions, prevent replay, and record individual component states. Do not let verification functions accidentally log plaintext or secrets. If restoring a key version fails, stop steps depending on it and clearly record the unverified scope.

## 12. Result Evaluation and Audit Evidence

A test must yield an explicit outcome: `PASS`, `FAIL`, or `PARTIAL`, noting which criteria passed and which failed. Do not mark `PASS` merely because the restore command returned success.

Evidence should include:

- Test ID, scope, participants, approvals, and execution timestamp.
- Backup ID, manifest reference, signature/checksum verification results, and consistency point.
- Key ID/version, fingerprint or public key reference, provider response, and HSM/KMS state.
- Outcomes of lifecycle event replay, policy reconciliation, and negative authorization tests.
- Outcomes of decryption, AEAD tamper tests, sign/verify, or key-type-appropriate checks.
- Measured RTO/RPO, encountered errors, retry counts, and quorum wait times.
- Cleanup evidence, revocation of temporary credentials, and confirmation no test key objects remain.
- Remediation actions, owner, deadline, and retest results.

Do not include raw keys, recovery shares, passwords, tokens, sensitive plaintext, or personal data in evidence. Use reference IDs, digests, redacted logs, and test outcomes. Store evidence where appropriate access controls, retention periods, and auditing apply.

Useful metrics include test pass rate, actual recovery time versus RTO, RPO variance, percentage of backups with valid manifests, percentage of key versions with complete dependency mappings, count of out-of-sync consumers, and failures caused by quorum or credentials. A failed test remains valuable if errors are logged, assigned an owner, and retested after remediation.

## 13. Common Mistakes and Fixes

- **Only checking that the backup exists:** add actual restoration and cryptographic testing with known sample data.
- **Key and data backups not from the same consistency point:** create manifests linking key version, wrapped DEK, and data snapshot; verify compatibility before opening service.
- **Losing the key used to open backups:** design an independent recovery root, quorum, and rehearse restoring the backup key itself.
- **Restoring old policies:** compare against current baseline, grant only least privilege, and test denied principals.
- **Using aliases instead of versions:** store immutable identifiers and verify fingerprints or public key references.
- **Not replaying revocations:** use an independent event ledger, reconcile events newer than the snapshot, and verify keys remain blocked.
- **Returning compromised keys to operation:** isolate old copies, generate replacement keys, and reassess dependent DEKs, ciphertexts, credentials, and data.
- **Restoring crypto-erased keys:** use tombstones or authoritative destroy events to block old snapshots from resurrecting key material.
- **Omitting AAD or context:** store all required metadata and verify wrong tenant, wrong purpose, or wrong resource is rejected.
- **Testing only happy paths:** add negative tests for bad tags/AAD, unauthorized principals, and operations on revoked key versions.
- **Not measuring RTO/RPO:** measure the entire workflow, including quorum, approvals, policy, checks, and application.
- **Not cleaning up the environment:** revoke credentials, destroy test key objects, and confirm connections to production are closed.
- **Evidence containing secrets:** redact logs, store only references and verification results, and audit access permissions to the evidence store.

## 14. Practical Scenario: Restoring a Data-Reading Service After a Regional Outage

A customer-record storage service uses a dedicated DEK per data group. DEKs are wrapped with a KEK in a regional KMS. Data and wrapped DEKs are periodically backed up to a standby region; key metadata, policies, and audit events are backed up via a separate mechanism. When the primary region fails, operations must restore data-reading capability in the standby region.

The team begins by verifying the backup manifest and consistency point, then recovers the key service following provider procedures. Key versions are loaded in a restricted state. Inventory shows KEK `v5` had rotated to `v6` prior to the outage, while `v5` was only allowed to unwrap certain legacy DEKs during a transition window. An independent audit ledger shows an administrative grant was revoked after the snapshot. The team re-applies the rotation and grant revocation before granting permissions to workloads.

Next, the team restores ciphertext and wrapped DEKs from the same consistency point, verifies context per tenant, and runs decryption tests with synthetic data. A test vector with tampered AAD must fail; a service account from another tenant must also be rejected during unwrap. Finally, the application reads sample records, writes new data using the current KEK version, and no operation uses `v5` to create new data.

Results are accepted only when recovery duration and data loss fall within RTO/RPO, revoked grants remain blocked, and evidence contains no key material. If any of these checks fail, the team may keep the service in restricted mode while resolving discrepancies; do not open full traffic merely because the KMS is available.

## 15. Pre-Closure Checklist for a Test

- [ ] Clear objective, scope, owner, verifier, and approval exist.
- [ ] Exact backup ID, consistency point, and required backup chain were selected.
- [ ] Manifest verified via an independent trust anchor; no missing or mismatched components.
- [ ] Recovery environment isolated and unable to overwrite production.
- [ ] Quorum, dual control, and recovery credentials executed per procedure.
- [ ] Key ID, version, fingerprint, algorithm, and purpose match inventory.
- [ ] Current policies applied; legacy permissions and revoked credentials are not restored.
- [ ] Post-snapshot rotation, revocation, compromise, and destruction events reconciled or replayed.
- [ ] Wrapped DEK, KEK version, ciphertext, nonce, tag, and AAD match the same context.
- [ ] Decryption, sign/verify, or appropriate cryptographic checks succeeded.
- [ ] Negative tests confirm invalid tag/AAD and unauthorized principals are denied.
- [ ] Compromised or crypto-erased keys are not returned to active state.
- [ ] Application passes smoke tests and measured RTO/RPO fall within targets.
- [ ] Temporary credentials, test key objects, and test data cleaned up.
- [ ] Evidence contains no key material, recovery shares, tokens, or sensitive plaintext.
- [ ] All findings have owners, remediation deadlines, and retest schedules.

Restore testing is complete only when proving three things: the organization can restore the exact required keys and data, the latest security states remain enforced, and the service returns within committed time limits. Repeat tests on schedule and after major changes to KMS/HSM, key hierarchies, policies, or backup workflows to ensure recoverability remains valid.
