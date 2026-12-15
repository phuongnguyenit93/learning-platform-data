# Runbook key recovery

A key recovery runbook is a controlled operational procedure to restore the usability of cryptographic keys after an outage or incident impacting the key service, HSM, account, region, key metadata, or access permissions. The objective is restoring services and data in a prioritized order while guaranteeing the right key material, version, security boundary, and audit evidence.

Key recovery is not equivalent to generating a new key with the same algorithm. For encrypted data, the original key material or an equivalent copy may be the sole requirement for decryption. Permanently losing an encryption key without recoverable backups/replicas/wrapped keys can make data unrecoverable. Conversely, if a key was compromised, restoring the old copy back into active use can reintroduce the attacker; containment, rotation, and re-encryption must follow the incident plan instead.

The runbook must clearly separate **access recovery**, **key material recovery**, **policy/metadata recovery**, **KMS/HSM service recovery**, and **compromised key replacement**. Each has distinct procedures, approvals, RTO/RPO, and evidence requirements. This lesson covers operations from activation to incident closure, spanning KMS, HSM, envelope encryption, certificates/signing keys, backups, quorum, verification, and drills.

## 1. Objectives and scope of the runbook

Use this runbook when one or more of the following occur:

- KMS or HSM unavailable, or region, partition, network, or account failure.
- Key disabled, policy altered, or valid principal lost usage permissions.
- Key metadata, aliases, grants, or version references lost or corrupted.
- Key material deleted, corrupted, or unreachable from the primary service.
- HSM cluster, security domain, or backup appliance needs restoration.
- Backup keys or key-encryption hierarchy require restoration.
- Applications cannot unwrap DEKs to read historical data.
- Key compromised and requires moving to a new key to continue operations.
- Loss of account/tenant administrative access or recovery credentials.

The runbook covers key encryption keys (KEKs), data encryption keys (DEKs), symmetric keys, asymmetric private keys, HMAC keys, signing keys, CA keys, and key references in KMS/HSM. Procedures also cover Secret Manager when bootstrap secrets or credentials needed for recovery are lost.

The runbook does not replace full recovery workflows for databases, applications, networking, or identity providers. It defines key-related dependencies so other infrastructure runbooks invoke the right steps and owners.

## 2. Concepts to distinguish before recovery

| Concept | Meaning | Questions during an incident |
|---|---|---|
| Key material | Actual cryptographic value of the key | Does a valid copy of the material still exist? |
| Key object | Key object in KMS/HSM comprising material or handle, attributes, and metadata | Does the object still exist, in the right state and partition? |
| Key reference | Key ID, ARN, alias, URI, or handle used to invoke the service | Does the reference point to the right key/version? |
| Key metadata | Algorithm, purpose, owner, version, policy, creation time, and tags | Is there a backup or another source of truth for metadata? |
| Key policy/grant | Administrative and usage permissions on the key | Is the error key loss or authorization? |
| Replica | Copy for HA/region failover per service semantics | Is the replica in sync and usable? |
| Backup | Recovery copy via supported mechanisms | Does the backup match the right security domain and pass restore tests? |
| Wrapped DEK | DEK encrypted by a KEK | Are the KEK/version/context needed to unwrap still available? |
| Recovery credential | Credential or share unlocking recovery privileges | Is quorum met with the right custodians? |
| Rotation | Replacing material/versions per lifecycle | Do we need a new key or just restored access to the old key? |
| Re-encryption | Decrypting with the old key and encrypting with a new key | Is it needed due to compromise or migration? |

An alias pointing to a key is not a backup of the key. A metadata export lacking key material cannot recover a lost key either. Replication protects against regional failures, yet does not necessarily protect against accidental deletion or compromises replicated to the replica.

## 3. Safety principles during recovery

Every recovery action must obey these principles:

1. **Classify the incident before acting:** distinguish availability, access/policy, material loss, corruption, and compromise.
2. **Preserve evidence:** retain audits, request IDs, key states, policy versions, HSM events, and timelines before making changes.
3. **Never create a replacement key assuming legacy data will decrypt:** a new key is not equivalent to the old key.
4. **Respect security boundaries:** HSM keys must be restored via backup/restore processes supported by the vendor and security policy.
5. **Separation of duties:** requester, approver, custodian, and operator must be separated according to risk level.
6. **Quorum/dual control:** recovery keys or HSM backup shares may only be used under defined M-of-N thresholds.
7. **Fail closed:** stop if shares are missing, fingerprints mismatch, context is wrong, or keys cannot be verified.
8. **Verify before cutover:** verify identity, algorithm, key version, certificates, decrypt/verify, and audits.
9. **Keep secrets out of logs:** never record PINs, passwords, raw keys, recovery shares, plaintext DEKs, or private keys.
10. **Close incidents with evidence:** update inventory, permissions, backup status, owners, and restore test outcomes.

Never use this runbook to bypass approval controls or export keys outside boundaries merely to recover faster. If documented procedures do not fit the actual incident, halt at a safe state and escalate to the incident commander/security owner.

## 4. Scenario classification and primary handling

| Scenario | Symptoms | Primary handling approach |
|---|---|---|
| KMS service/region outage | API timeouts, service health incident, multiple workloads impacted | Fail over to tested endpoint/replica; monitor consistency and quotas |
| HSM partition/device unavailable | Token/slot unavailable, session/login errors | Inspect cluster/partition; fail over per vendor procedure or restore HSM |
| Authorization/policy failure | `AccessDenied`, key still exists and other operations succeed | Restore policy/grants from approved baseline; do not restore key material |
| Alias/version reference error | Alias mispoints or consumers target nonexistent version | Restore mapping with approval, verify actual key ID |
| Key accidentally disabled | Key exists but state blocks operations | Verify changes/audits; re-enable upon approval if uncompromised |
| Key pending deletion | Key in pending deletion or scheduled deletion | Verify deletion window and dependencies; cancel deletion upon approval if supported |
| Key material lost/corrupted | Cannot unwrap/decrypt; replica/backup is sole source | Restore material or key object from valid source |
| Wrapped DEK fails to unwrap | KEK/version/context mismatch or corrupt DEK blob | Inspect metadata, context, KEK version, and backups; never try random keys |
| Private signing key lost | Cannot sign with active key/certificate | Restore HSM backup or create new key pair/certificate per PKI plan |
| Key compromise | Material/credentials exposed or operations abused | Contain, revoke, rotate; assess re-encryption/revocation, never restore old key for ongoing use |
| Account/control-plane lockout | Cannot reach KMS admin or recovery roles | Trigger independent account recovery/break-glass procedure |

If the incident type is still undetermined, treat it as a security incident potentially involving compromise and avoid destructive operations.

## 5. Roles and responsibilities

Recovery requires clear decision-makers and technical operators. Avoid letting one individual request, approve, recover, and validate the entire process.

| Role | Responsibility |
|---|---|
| Incident commander | Activates runbook, sets severity, coordinates timeline, and prioritizes services |
| Key owner/data owner | Confirms purpose, dependent data, RTO/RPO, and disable/rotation impact |
| Security approver | Approves recovery scope, evaluates compromise risk and separation of duties |
| KMS/HSM operator | Performs technical actions per vendor procedure and policy |
| Recovery custodians | Provide shares/credentials per quorum and record custody |
| Application/service owner | Validates consumers, key references, decrypt/sign, and readiness |
| Auditor/SOC | Preserves audit evidence, monitors privileged access, and conducts post-review |
| Communications lead | Reports status and impact to relevant stakeholders |

In smaller environments, one person may hold multiple roles, yet sensitive actions still require independent approval per policy. Recovery custodians must never send shares over chat, email, or tickets.

## 6. Activation criteria and incident severity

Activate the runbook when any of the following occur:

- Production services cannot encrypt/decrypt/sign due to a key dependency.
- The RTO of a key service or application is threatened.
- Keys or HSM partitions cannot recover via normal operational steps.
- Evidence exists of lost access, lost key material, corruption, or compromise.
- Backups, quorum, break-glass, or cross-region recovery is required.

| Level | Suggested criteria | Coordination |
|---|---|---|
| SEV-1 | Multiple production services cannot access data; large blast-radius key compromise; CA/root signing impacted | Incident commander, security lead, key owner, and on-call infrastructure immediately |
| SEV-2 | One critical service/dataset impacted; primary recovery path non-functional | Service owner and KMS/HSM operator; security approver engaged |
| SEV-3 | One workload or non-production environment impacted; approved workaround exists | Owner resolves via change/incident workflow |
| Planned recovery | Drills, migrations, restore tests, or backup checks | Change owner, custodians, and auditors on schedule |

Final severity depends on data classification, tenant count, data readability, outage duration, and compromise scope. Never downgrade severity solely because a replica exists; verify the replica actually works.

## 7. Prerequisites before recovery

Operational runbooks must link to a trusted inventory containing at least:

- Key ID, alias, and version/material version.
- Key type, algorithm, key size/curve, and purpose.
- Owner, service, tenant/domain, environment, and data classification.
- KMS account/project, region, HSM cluster/partition/slot, and security domain reference.
- Current state, cryptoperiod, rotation policy, and prior states if any.
- Consumers/workloads, key references, endpoints, and dependency map.
- Key policies, grants, role bindings, and approvers.
- Backup/replica locations, backup timestamps, versions, and restore procedures.
- Recovery quorum, custodian list, and secure contact channels.
- Wrapped DEK format, encryption context schema, nonce/tag, and ciphertext format version.
- Certificate chain, serial/fingerprint, validity, CRL/OCSP, and public key archive if signing key.
- RTO/RPO, retention, legal holds, and destruction constraints.

Never put raw keys, PINs, recovery shares, or passwords into inventory. Inventory stores references, metadata, owners, and paths to protected custody procedures only.

## 8. RTO, RPO, and recovery priority order

RTO (Recovery Time Objective) is the target time to restore service; RPO (Recovery Point Objective) is the acceptable data or state loss over time. For key management, RPO covers key material, metadata, policies, grants, aliases, and audit state.

Illustrative targets for organizations to calibrate:

| Component | Illustrative RTO | Illustrative RPO | Notes |
|---|---:|---:|---|
| KMS API for critical workloads | 30 minutes | Per service replication semantics | Do not infer zero RPO automatically from multi-region |
| HSM signing partition | 1 hour | Zero loss of properly backed-up/replicated key objects | May require quorum and vendor procedures |
| Key policy/grant metadata | 1 hour | 15 minutes or per change log | Requires versions and approval evidence |
| Alias/key reference mapping | 30 minutes | 15 minutes | Wrong mapping can cause using the wrong key |
| Wrapped DEK metadata | Per data service RTO | Per transaction durability | Losing wrapped DEKs can render records unreadable |
| CA signing service | Per PKI business continuity | Zero loss of issued key/certificate state | Requires PKI-specific recovery plan |

These figures only illustrate target-setting. Owners must approve targets based on business impact, provider SLAs, recovery tests, and application dependencies. Never set RTO shorter than the real time needed for quorum, restore, validation, and rollout.

Typical recovery order: identity/control plane needed for recovery → KMS/HSM endpoints → key objects/material → policies/grants → key references/aliases → application integration → data and consumers. However, if the primary identity provider is compromised or unavailable, a pre-designed independent recovery identity path is required.

## 9. Runbook activation procedure

When an incident is confirmed, execute sequentially:

1. Create an incident/change record and appoint an incident commander.
2. Record detection time, service/tenant, key ID/version, and symptoms.
3. Classify the incident: availability, access/policy, reference, material loss, corruption, or compromise.
4. Identify key owner, data owner, custodians, KMS/HSM operator, and approvers.
5. Read inventory and dependency map to identify impacted consumers and data.
6. Collect audit evidence before modifying state/policies where possible.
7. Check KMS/HSM status, region, network, identity, quotas, and service health.
8. Choose the recovery path: failover, policy restore, re-enable, backup restore, quorum recovery, or key replacement.
9. Evaluate risks of each option, especially data loss or reusing a compromised key.
10. Obtain approval per severity and recovery policy.
11. Execute step-by-step, logging operator, timestamp, request ID, and result.
12. Run independent validation before cutover.
13. Shift traffic via canary/controlled rollout and monitor.
14. Close the incident after owners confirm service/data/key state and complete audits.

If evidence reveals compromise, switch to the containment and replacement branch in Section 20. Never use the restore branch to return a compromised key to active state.

## 10. Step 1: preserve evidence and scope impact

Before altering key states, policies, or aliases, collect:

- KMS audit events, HSM audits, IAM/identity events, and control-plane change logs.
- Key state, key ID/version, policy snapshots, and grant lists.
- Current alias mappings and metadata.
- Request IDs, correlation IDs, error codes, and timestamps.
- Redacted application logs, deployment versions, and workload identities.
- Backup/replica metadata and latest snapshot timestamps.
- Alerts or incident evidence that triggered the runbook.

Save evidence in an integrity- and access-protected incident store. Never export key material to "check if it's still there." Never screenshot or copy PINs/shares into incident tickets.

Scoping must answer: which keys are affected, which data/tenants depend on them, which operations failed, whether unauthorized operations succeeded, whether key material shows exposure indicators, and whether replicas/backups are impacted.

## 11. Step 2: check KMS/HSM and dependencies

Inspect in order to avoid unnecessary restores:

1. Health/status of the KMS service and region/endpoint.
2. Network path, private endpoints, DNS, TLS certificates, and firewalls.
3. Workload identity, token expiration, federation, and IAM authorization.
4. Quotas, throttling, API versions, and SDK/provider compatibility.
5. Key state: enabled, disabled, pending deletion, suspended, or compromised. If pending deletion, check cancellation window and approvals before acting; if permanently deleted, proceed only if a service-supported recovery mechanism exists.
6. Key policies, grants, permission boundaries, and organization policies.
7. Alias/reference mappings, versions, and key object attributes.
8. HSM cluster, partitions, slots, token presence, logins/sessions, and supported mechanisms.
9. Whether the audit pipeline is recording complete events.

If the failure stems solely from an expired token, network issue, or bad policy, fix that specific layer. Do not restore key material when key objects remain intact. If the KMS provider reports a service incident, use tested failover paths and monitor consistency semantics.

## 12. Step 3: choose the recovery path

```mermaid
flowchart TD
    A[Key operation fails] --> B{Signs of compromise?}
    B -->|Yes| C[Contain identity and key use]
    C --> D[Assess key replacement / re-encryption]
    B -->|No| E{Key object still exists?}
    E -->|Yes| F{Access, state, or service error?}
    F -->|Access/policy| G[Restore approved policy/grants]
    F -->|Accidentally disabled| H[Re-enable after approval]
    F -->|Service/region| I[Fail over endpoint/replica]
    E -->|No or corrupt material| J{Valid backup/replica exists?}
    J -->|Yes| K[Restore per KMS/HSM procedure]
    J -->|No| L[Assess permanent data loss risk]
    G --> M[Validate key identity and operations]
    H --> M
    I --> M
    K --> M
    D --> N[Issue new key + migration]
    L --> O[Escalate to data owner and incident commander]
    M --> P[Canary and monitor]
    N --> P
```

Do not proceed if key IDs, fingerprints, key purposes, or backup provenance mismatch. If a backup has never passed a restore test, treat recoverability as unproven and escalate per policy.

## 13. KMS recovery: service or region outage

When the KMS API is unavailable without losing key material:

1. Confirm the incident from provider status and internal telemetry.
2. Check backup endpoints/regions and key replication state.
3. Confirm workload identities hold permissions at the backup endpoint.
4. Confirm key ID/replica mappings and encryption context semantics.
5. Check quotas, throttling, and rate limits before shifting load.
6. Run test operations using test keys or approved canary records.
7. Shift a small group of workloads to the backup endpoint.
8. Monitor error rates, latency, decrypt/sign outcomes, and audit events.
9. Expand traffic once validation passes; keep a rollback path.
10. When primary recovers, fail back under a change plan rather than switching immediately.

Multi-region keys or replicas carry differing semantics across providers. Verify key IDs, versions, policies, grants, rotation states, encryption contexts, and audit visibility in the target region. Never assume replicas automatically mirror policies or support every operation.

If a provider-managed service disallows user material restoration, recovery may simply mean switching endpoints/regions or engaging vendor support under contract. Document provider responsibility boundaries in the runbook.

## 14. Policy, grant, and alias recovery

If the key exists yet workloads get `AccessDenied`, inspect policies before making changes.

1. Compare current policy against the approved version in the source of truth.
2. Verify required principals and actions; never add wildcards as a quick fix.
3. Check explicit denies, organization policies, session policies, and grant constraints.
4. Check whether aliases point to the right key ID/version.
5. Restore policies via an approved change with peer review.
6. Test allow and deny permissions with a test principal.
7. Run small-scope test operations and verify audits.
8. Monitor propagation across regions/replicas/caches.

Never copy policies across environments when principals, accounts, regions, or resource ARNs differ. Never grant `Decrypt`, `Sign`, `PutKeyPolicy`, or `ScheduleDeletion` broader than required. If no controlled baseline exists for the original policy, stop and ask owners/security to define the intended state.

## 15. Recovering key material from KMS backups

Key material backup/restore capabilities depend on the KMS. Some services forbid exporting key material and manage durability and replication internally. Some support imported key material or dedicated backup/restore mechanisms. Never apply file-backup procedures across all KMS platforms.

Before restoring, verify:

- Backup source, creation time, key ID/reference, and version.
- Whether the backup belongs to the right account, region, HSM security domain, or tenant.
- Integrity/authenticity of backup metadata and manifests.
- Key type, algorithm, size/curve, usage attributes, and exportability.
- Whether the backup was taken prior to corruption/compromise.
- Which quorum/custodians or provider support are required.
- Whether policies and grants restore automatically or must be re-applied.
- Whether restore creates a new key ID or preserves references, and what consumers must update.

Perform restores using official vendor APIs/tools or tested procedures. Never decrypt backup blobs manually, copy HSM files, or use unsupported tools. Post-restore, verify key fingerprints/public keys or run appropriate test operations; for non-exportable symmetric keys, use known-answer/known-ciphertext tests inside an approved test boundary instead of reading raw keys.

## 16. HSM recovery with quorum and security domains

HSM backups typically bind to a security domain, cluster, partition, or backup appliance. Restoring may require M-of-N recovery shares, security officer roles, or witnessed ceremonies.

Operational rules:

- Verify exact model, firmware, security domain, and backup set.
- Confirm minimum custodian counts and individual identities.
- Follow approved ceremony, dual control, and evidence forms.
- Never concentrate all shares on one person or one computer.
- Never photograph, scan, copy, or send shares over unapproved channels.
- Enter shares into the HSM/backup device strictly per vendor instructions.
- Check tamper status, audit state, clocks, and roles post-restore.
- Verify key object attributes: sensitive, non-extractable, and usage flags.
- Log custodians, witnesses, device serials, backup IDs, and operation references; never log share values.

Never lower M-of-N thresholds mid-incident to make recovery easier. If custodians are missing or shares are invalid, escalate per recovery governance; never mix shares from another backup set.

## 17. Recovering DEKs and envelope encryption

In envelope encryption, data is typically encrypted with a DEK while a KEK protects the DEK. When applications fail to read records, pinpoint whether the error lies in the ciphertext, wrapped DEK, KEK, key version, or encryption context.

### 17.1. Checking metadata before unwrapping

Verify these fields:

- Algorithm/mode and format version.
- Key ID/version of the wrapping KEK.
- Wrapped DEK integrity and encoding.
- Nonce/IV and authentication tag.
- AAD schema and context (tenant, record ID, purpose).
- Record ID, tenant reference, and data schema version.
- KMS region/endpoint and `Decrypt`/`UnwrapKey` permissions.

Never brute-force multiple keys or contexts against production records. Doing so creates audit noise, increases abuse risk, and obscures root causes. Use an approved test copy or canary record.

### 17.2. KEK rotation while DEK remains safe

If only the old KEK needs replacement and DEKs are uncompromised, re-wrap DEKs with the new KEK. Payload ciphertexts stay unchanged if the format, AEAD key, and metadata remain valid.

Procedure:

1. Identify all wrapped DEKs using the old KEK/version.
2. Confirm the old KEK still functions and is uncompromised.
3. Create/activate the new KEK and policies for the rewrap workflow.
4. Unwrap DEKs inside controlled memory.
5. Wrap DEKs with the new KEK and matching context.
6. Atomically write new wrapped DEKs with new key IDs/versions in a safe transaction.
7. Sample-read and verify AEAD tags/AAD.
8. Monitor coverage; retire the old KEK only when zero dependencies remain.

Never log plaintext DEKs. If rewrapping fails mid-way, keep old wrapped DEKs until new copies are verified and transactions commit.

### 17.3. Compromised or lost DEKs

If a DEK is exposed, re-wrapping the DEK with a new KEK does not resolve it because the attacker already holds the DEK. Generate a new DEK, decrypt data with the old DEK if safe, and re-encrypt with the new DEK. If a DEK is lost without recoverable backups/replicas, corresponding data may become unreadable.

Upon key compromise, also assess ciphertext copies, accessed plaintext, backups, and data exports. Key rotation does not retract plaintext an attacker has already copied.

## 18. Recovering asymmetric keys, signing keys, and certificates

For asymmetric keys, private and public keys play distinct roles. Recovery depends on purpose:

| Purpose | Recovery concern | Handling approach |
|---|---|---|
| Data decryption | Old private key needed to decrypt ciphertexts | Restore the exact private key or accept data loss; cannot substitute a new key pair |
| Artifact/document signing | Old private key creates new signatures; public key verifies historical signatures | Restore if safe; if lost/compromised, create new key pair and update trust/consumers |
| CA signing | CA private key impacts trust chains and certificate issuance | HSM ceremony, CA backup, revocation/CRL/OCSP, and PKI incident plan |
| TLS/mTLS identity | Private key tied to certificate and workload identity | Restore per policy or issue new certificate/key pair; update endpoints and trust |
| Key agreement | Private key may be needed for historical sessions/data per protocol | Evaluate protocol semantics, forward secrecy, and ability to establish new keys |

If a signing key is lost without compromise, you can issue a new key pair/certificate and resume signing; old signatures still require public key/certificate archives, timestamps, and validation evidence. If a private key is compromised, revoke the certificate or update trust per PKI policy; issuing a new certificate does not automatically invalidate old signatures.

Never import a private key from backup into a new HSM if security domains, key attributes, or vendor procedures are incompatible. For CA root keys, every recovery action must follow dedicated ceremonies and approvals.

## 19. Credential recovery and account lockout

The KMS/HSM may still be healthy while operators lose admin access due to IdP outages, expired credentials, deleted role bindings, or locked accounts. This is an access recovery incident, not key material loss.

Check:

- Are workload identities still active; were operator identities revoked?
- Are tokens, certificates, federation trusts, and MFA dependencies valid?
- Are break-glass roles/accounts functional and monitored?
- Is dual control/quorum available to restore admin paths?
- Are organization policies or SCPs blocking recovery roles too?
- Are provider/account recovery channels accessible?

Break-glass credentials must be protected independently of the failing dependency and used strictly per procedure. Never store passwords/PINs in runbooks or tickets. Post-recovery, rotate used credentials, revoke sessions, review roles/policies, and inspect audits.

## 20. Dedicated branch: compromised keys

Compromise differs from lost access. If an attacker holds raw key material, restoring the old copy cannot restore secrecy. If an attacker only hijacked a workload identity, the key material may still be safe while usage permissions must be revoked.

Action sequence:

1. Preserve audits and bound compromise timing/scope.
2. Revoke hijacked sessions, tokens, workload identities, or grants.
3. Block suspect operations; disable the key if incident authority deems necessary after impact assessment.
4. Determine whether key material was exportable or accessed outside boundaries.
5. Generate a new key with verified purpose, policy, and owner.
6. For signing/certificate keys: revoke certificates or update trust, issue new identities.
7. For KEKs: create a new KEK and re-wrap DEKs if DEKs are safe.
8. For DEKs: re-encrypt data with new DEKs where possible.
9. For HMAC keys: replace keys at both producers/consumers and manage a controlled dual-verify window.
10. Verify backups/replicas do not re-activate the compromised key.
11. Retire/destroy the old key per incident, retention, and forensic requirements.
12. Confirm no consumers still use the old key and audits recorded migration.

Never restore a pre-incident backup containing compromised key material back into active state. Backups may be kept for forensic/legal holds, but must be isolated and tagged `compromised`.

## 21. Post-recovery validation

Do not treat `200 OK` API responses or `Enabled` key states as sufficient. Perform independent checks:

- Key ID/reference and version match inventory.
- Key type, algorithm, size/curve, purpose, and attributes match.
- Policies/grants give only required permissions; no unexpected wildcards.
- Principal/workload identities are accurate and able to run required operations.
- Deny tests for out-of-scope principals/actions/resources/contexts still block.
- Encrypt/decrypt or sign/verify tests pass using approved test vectors/canaries.
- AEAD tags and AAD verify; invalid tags never return plaintext.
- Wrapped DEKs unwrap under the right KEK/version/context.
- Certificate chains, validity, EKU, revocation, and public key mappings match if PKI applies.
- HSM object attributes and audit operations comply with policy.
- Audit events emit, ingest, and correlate with request IDs.
- Backup/replica states and recovery metadata are updated.

Tests must use synthetic data/test keys or approved canaries. Never use production keys to generate fixed vectors, export raw keys for comparison, or log plaintext.

## 22. Cutover and traffic restoration

After validation, shift workloads progressively:

1. Select a canary workload/tenant within approved scope.
2. Update key references/endpoints/secret versions via the config control plane.
3. Verify the workload uses the right principal and key version.
4. Run read/write or sign/verify tests per use case.
5. Monitor error rates, latency, KMS quotas, HSM sessions, and audits.
6. Expand workload groups through rollout gates.
7. Inspect backlogs, retries, and data created during the outage.
8. Fail back to primary only after consistency, policies, and key states are verified.

Never let two key versions accept writes unexpectedly if format metadata cannot distinguish versions. If using dual-read/single-write, explicitly specify the write version and old-version read deadline.

## 23. Rollback and stop conditions

Rollback does not always mean reverting to an old key. For normal outages, endpoints can switch back once primary recovers. For compromises, never revert to the old key simply because the new key causes errors.

Halt recovery and escalate if:

- Backup provenance or integrity cannot be verified.
- Fingerprints/public keys/certificates mismatch inventory.
- Quorum is insufficient or custodian identities are invalid.
- Key purpose or data owner cannot be identified.
- Restore alters exportability or key usage attributes outside policy.
- Indicators suggest the key/backup is compromised.
- New policies grant broader permissions or auditing is down.
- Decrypt/sign/verify tests are inconsistent.
- There is a risk of overwriting good backups with faulty ones.
- Consumers still using old keys/versions cannot be identified.

In these cases, hold the system in a safe state, preserve evidence, and let the incident commander choose an alternative or accept data loss per governance.

## 24. Example shift-handoff checklist

```text
Incident ID:
Severity:
Incident commander:
Key owner / data owner:
Security approver:
KMS/HSM operator:
Recovery custodians / witnesses:

Affected service / tenant:
Key ID / version:
Key purpose / algorithm:
KMS account / region or HSM partition:
Current key state:
Suspected cause: availability / access / metadata / material loss / corruption / compromise
Compromise suspected: yes / no / unknown

Evidence preserved: yes / no
Backup ID / timestamp / provenance:
Quorum verified: yes / no / not applicable
Recovery path approved:
Policy and key identity validated: yes / no
Test operation passed: yes / no
Negative authorization test passed: yes / no
Audit event verified: yes / no
Canary rollout result:
Consumer coverage:
Rollback/stop condition:

Approvals and timestamps:
Operator actions and request IDs:
Final key state:
RTO achieved:
Data loss / RPO assessment:
Follow-up actions / owners:
```

This is a metadata capture form. Never enter PINs, recovery shares, passwords, raw keys, plaintext DEKs, or secret contents into forms or tickets.

## 25. Safe recovery automation

Automation reduces operator mistakes yet must constrain actions and preserve approvals for sensitive steps.

Suitable for automation:

- Gathering key metadata, service health, region status, and audit references.
- Inspecting inventories, dependency maps, and backup age.
- Diffing current policies against approved baselines.
- Checking quorum readiness without reading/displaying shares.
- Running test operations with test keys/canaries.
- Creating incident timelines, tickets, and owner alerts.
- Rolling out endpoints/configs to canaries post-approval.
- Tracking consumer coverage and key version usage.

Never automate uncontrolled:

- Exporting private/symmetric keys or printing recovery material.
- Bypassing quorum, dual control, or approvals.
- Restoring backups without provenance verification.
- Bulk disabling/deleting keys from a single anomaly.
- Re-activating compromised keys.
- Deleting backups/audit evidence to free disk space.

Automation needs idempotency, bounded retries, timeouts, auditing, approval tokens, expirations, and stop conditions. If an API times out after an operation that may have succeeded, query status by request ID before repeating `CreateKey`, `RestoreKey`, `ScheduleDeletion`, or state transitions.

## 26. Java example: state-based recovery orchestration

The snippet below illustrates orchestration with explicit states. It calls no vendor-specific APIs and does not handle key material directly.

```java
enum RecoveryState {
    DETECTED,
    CLASSIFIED,
    APPROVED,
    RESTORED,
    VALIDATED,
    CANARY,
    COMPLETED,
    STOPPED
}

enum RecoveryCause {
    SERVICE_OUTAGE,
    ACCESS_POLICY,
    REFERENCE_ERROR,
    MATERIAL_LOSS,
    CORRUPTION,
    COMPROMISE
}

record RecoveryCase(
    String incidentId,
    String keyId,
    String keyVersion,
    RecoveryCause cause,
    RecoveryState state,
    String approvalRef
) {}

interface RecoveryGateway {
    void failover(RecoveryCase recoveryCase);
    void restoreApprovedBackup(RecoveryCase recoveryCase);
    void restorePolicy(RecoveryCase recoveryCase);
    void restoreReference(RecoveryCase recoveryCase);
    void validateKeyIdentity(RecoveryCase recoveryCase);
    void runCanary(RecoveryCase recoveryCase);
    void containCompromisedKey(RecoveryCase recoveryCase);
}

final class KeyRecoveryOrchestrator {
    private final RecoveryGateway gateway;

    KeyRecoveryOrchestrator(RecoveryGateway gateway) {
        this.gateway = gateway;
    }

    RecoveryState execute(RecoveryCase recoveryCase) {
        if (recoveryCase == null || recoveryCase.approvalRef() == null) {
            return RecoveryState.STOPPED;
        }

        try {
            switch (recoveryCase.cause()) {
                case COMPROMISE -> {
                    gateway.containCompromisedKey(recoveryCase);
                    return RecoveryState.STOPPED;
                }
                case SERVICE_OUTAGE -> gateway.failover(recoveryCase);
                case ACCESS_POLICY -> gateway.restorePolicy(recoveryCase);
                case REFERENCE_ERROR -> gateway.restoreReference(recoveryCase);
                case MATERIAL_LOSS, CORRUPTION ->
                    gateway.restoreApprovedBackup(recoveryCase);
            }

            gateway.validateKeyIdentity(recoveryCase);
            gateway.runCanary(recoveryCase);
            return RecoveryState.COMPLETED;
        } catch (RuntimeException failure) {
            return RecoveryState.STOPPED;
        }
    }
}
```

This illustrates a simple orchestration branch, not a production implementation. `approvalRef` must be verified against an approval service; checking non-null alone is insufficient. The gateway must enforce idempotency, authorization, quorum, backup provenance, auditing, and state transitions. The compromise branch contains and stops so the incident commander executes replacement/re-encryption under a dedicated playbook; it never auto-restores the old key.

The example uses `record` and arrow `switch`, suitable for Java 17 or later. Interfaces are abstractions showing decision order; production implementations need approval checks, state transitions, timeouts, and safe retries.

## 27. Periodic backup and restore testing

Backups only have value when they restore the right keys, attributes, and permissions under realistic conditions. A backup file with a fresh timestamp does not prove restore works.

Test plans should include:

- Verifying backup coverage by key class, region, HSM domain, and owner.
- Checking backup integrity/provenance and access permissions.
- Restoring in an isolated environment per vendor procedure.
- Verifying key ID/version mappings and attributes post-restore.
- Checking whether policies/grants/aliases restore automatically or need re-applying.
- Running decryption tests with separately stored canary ciphertexts.
- Running sign/verify tests with test certificates or public key archives.
- Verifying quorum and custodian participation.
- Measuring actual elapsed time against RTO.
- Checking audits, evidence, rollback, and post-test cleanup.

Never run restore tests by replacing active production keys. Use isolated accounts/partitions or vendor-sanctioned workflows. Never create extra raw key exports outside the backup boundary.

## 28. Post-incident review and closing the runbook

Once service recovers:

1. Confirm service and data owners verify business functionality.
2. Confirm key states, policies, versions, and consumer inventory.
3. Confirm every workload uses the right endpoint/key version.
4. Reconcile achieved RTO/RPO and lost/inaccessible data.
5. Verify KMS/HSM and application audit events were ingested.
6. Revoke break-glass sessions, credentials, and temporary grants.
7. Handle temporary backup/restore artifacts per retention and evidence policies.
8. Update key inventory, backup manifests, owners, and recovery contacts.
9. Create action items for root causes, automation, and detection gaps.
10. Conduct a post-incident review and update the runbook with versioning/approval.

Do not mark recovery complete simply because the KMS API works again. Verify data readability, proper purpose alignment, complete auditing, and revocation of temporary privileges.

## 29. Common mistakes during key recovery

- **Creating a new key expecting to decrypt legacy data:** new keys do not replace old material.
- **Confusing replicas with backups:** deletions or compromises can replicate across replicas.
- **Failing to separate access failure from material loss:** restoring the wrong layer increases risk.
- **Restoring compromised keys:** re-enables attackers to use old keys.
- **Not checking backup provenance:** risks restoring the wrong backup or tampered backups.
- **Bypassing quorum/dual control:** recovery shares may leak or apply to wrong security domains.
- **Failing to restore policies/grants:** material exists yet workloads still cannot use it.
- **Not verifying aliases/versions:** applications may target the wrong key.
- **Re-wrapping DEKs when DEKs were compromised:** attackers still hold the old DEKs.
- **Conflating rewrapping with re-encryption:** payloads remain protected by exposed DEKs.
- **Disabling keys too early:** breaks decryption/verification and lengthens outages.
- **Ignoring historical certificates/signatures:** loses verification capability for older artifacts.
- **Not testing restores:** discovers unusable backups mid-disaster.
- **Non-idempotent recovery retries:** creates duplicate keys or erratic state transitions.
- **Writing recovery shares/PINs into tickets:** introduces another exposure path for key material.
- **Closing incidents solely when APIs respond:** data, audits, or consumers may remain broken.

## 30. Key recovery runbook checklist

- [ ] Incident commander, key owner, data owner, security approver, and operator are assigned.
- [ ] Incident classified as outage, access/policy, reference, material loss, corruption, or compromise.
- [ ] Audits, key states, policies, grants, aliases, and request IDs are preserved.
- [ ] Inventory identifies key ID/version, purpose, owner, consumers, and data dependencies.
- [ ] RTO/RPO and data impact are assessed.
- [ ] KMS/HSM health, region, network, identity, quotas, and tokens are checked.
- [ ] Right recovery path chosen; material is not restored for pure policy/network failures.
- [ ] Backup provenance, integrity, timestamp, domain, and quorum are verified.
- [ ] Approvals/dual control/quorum comply with policy.
- [ ] Zero PINs, passwords, raw keys, DEKs, or recovery shares in logs/tickets.
- [ ] Key identity, algorithm, attributes, version, and policies verified post-restore.
- [ ] Envelope metadata, KEK version, wrapped DEK, AAD, and context checked.
- [ ] Certificates/public keys, revocation, and historical verification checked where applicable.
- [ ] Both positive operation tests and negative authorization tests PASS.
- [ ] KMS/HSM and application audit events confirmed.
- [ ] Canary rollout, monitoring, failback, and rollback/stop conditions are ready.
- [ ] Temporary credentials/grants revoked post-recovery.
- [ ] Backup/restore tests and post-incident action items documented.

## 31. Self-check questions

1. How does key recovery differ from key rotation and key replacement?
2. Why does creating a new key fail to decrypt ciphertexts encrypted under an old key?
3. Distinguish key material, key object, key reference, metadata, replica, and backup.
4. Why don't replicas necessarily protect against accidental deletion or compromise?
5. Which roles must participate in recovery and why is separation of duties required?
6. Beyond key material, which components must RTO/RPO for key management consider?
7. When should you fail over a KMS region versus restore a key?
8. Why must audits be preserved before altering policies or key states?
9. What principles must govern HSM recovery shares?
10. What does an M-of-N quorum protect, and why must thresholds not be lowered during an incident?
11. During KEK rotation with safe DEKs, how does rewrap differ from re-encryption?
12. When a DEK is compromised, why is rewrap alone insufficient?
13. How must signing key recovery handle certificates and historical signatures?
14. Why shouldn't key compromise follow the restore branch to keep using the old key?
15. Which validations must pass before cutting over traffic?
16. Which conditions require halting recovery and escalating?
17. What idempotency and approval controls does recovery automation need?
18. What must backup/restore drills verify beyond checking that backup files exist?
19. Which temporary credentials/grants must be revoked after recovery?
20. Which evidence permits the incident commander to close a key recovery incident?

A key recovery runbook must restore the exact key and permissions within the proper security boundary while preserving decryptability, verifiability, and auditability. By accurately classifying incidents, preserving evidence, using tested backups/quorums, validating key identity prior to cutover, and separating compromise workflows from restore workflows, organizations can recover services cleanly without turning recovery into a new key leak or abuse vector.
