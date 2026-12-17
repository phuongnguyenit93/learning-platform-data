# Privacy in Backups

## Learning Objectives

After this lesson, you can:

1. Explain why **backups also process and store personal data**, rather than being "out of scope" for privacy merely because users do not access them directly.
2. Distinguish backups, snapshots, replicas, archives, exports, immutable backups, and disaster recovery; identify privacy risks across each copy.
3. Map data and **trust boundaries** across backup creation, transit, encryption, storage, cross-region replication, key management, restoration, and destruction.
4. Apply **data minimization, purpose limitation, storage limitation, and access control** to backup policies while understanding practical limits of erasure/rectification requests on historical copies.
5. Design **encryption, key custody, separation of duties, privileged restore approvals, isolated recovery environments, access audits, and retention** proportionate to sensitivity.
6. Analyze tensions among **immutable/WORM retention**, ransomware protection, recovery objectives, and privacy; never claim "encrypted" equals "erased."
7. Design **deletion tombstones and post-restore re-deletion/reconciliation**, preventing data erased in production from resurrecting after disaster recovery.
8. Test backups and restores using synthetic data or isolated environments, measuring RPO/RTO, retention limits, authorization enforcement, and ensuring zero PII leakage via logs, artifacts, or support tooling.
9. Document trade-offs in ADRs and build a backup architecture review checklist satisfying secure design, least privilege, defense in depth, and privacy by design.

## 1. Scenario: Account Deleted Yet Data Returns After Restore

A SaaS service lets users delete their accounts and profile data. Production executes:

```text
Day 01: user-17 requests profile deletion
Day 02: Production DB deletes profile and avatar
Day 03: UI no longer displays the account
Day 07: Production DB crashes and is restored from Day 00 backup
Day 08: user-17, avatar, and email address reappear
```

Meanwhile:

- Object storage retains 12 previous avatar versions.
- One backup was replicated to another geographic region by default settings.
- Support staff can download entire backups to recover a single ticket.
- Backup encryption keys are shared with the production application.
- Old backups are kept indefinitely because "storage is cheap."
- Engineering marked the deletion request complete without planning for **copies outside production**.

From the UI, the data vanished. Across the data lifecycle, multiple copies survived. After restore, **data no longer valid for processing can return** and resume being processed or exported.

> **Principle:** A privacy-preserving system protects not only data actively serving requests. It must govern **copies at every stage**, especially when backups are created, retained, accessed, restored, or expired.

This **does not blindly require erasing single records immediately from every backup** in all cases. Handling depends on approved retention periods, legal/contractual obligations, storage mechanics, and verifiable erasure capabilities. Still, systems must know **where data lives, why it is kept, who can access it, when it expires, and how invalid records are blocked from resurrection**.

## 2. What Is Backup in Privacy by Design?

A **backup** is a collection of data copies and system state required to recover systems or information after loss, error, corruption, or attack. Backups can hold personal data, business secrets, credentials, access logs, and records deleted from production after the backup point.

**Privacy by design** requires addressing privacy risks when designing backup creation and usage flows, instead of waiting for an incident or deletion request to ask where backups live.

### 2.1. Non-Equivalent Concepts

| Concept | Purpose | Privacy Notes |
| --- | --- | --- |
| **Backup** | Recover data after incidents | May preserve history of deleted data |
| **Snapshot** | Point-in-time state capture | May hold PII, volumes, metadata, and secrets |
| **Incremental backup** | Stores changes since prior baseline | Deleting one piece can affect restore chains |
| **Replica** | Near-real-time copy for availability | Primary deletes may propagate; stale lag copies may persist |
| **Archive** | Long-term purposeful preservation | Retention differs from backups; never automatically indefinite |
| **Export** | Deliver data to a subject or system | Often carries separate access controls, links, and purposes |
| **WORM/immutable backup** | Prevent alteration/deletion for a locked window | Can conflict with early erasure requests |
| **Disaster recovery (DR)** | Restore service during major outages | Can revive stale data, roles, secrets, and policies |
| **Restore test copy** | Verify backup recoverability | Creates a new copy requiring protection and planned deletion |

**Replication does not replace backup.** A logical delete bug or ransomware can replicate rapidly. **Backups do not automatically ensure privacy.** A recovery copy downloadable by every developer remains a severe leak vector.

### 2.2. Properties Requiring Separate Evaluation

- **Confidentiality:** only authorized principals/workloads can read backup contents.
- **Integrity:** backups cannot be altered or forged outside policy.
- **Availability/recoverability:** recoverable within operational targets.
- **Retention/storage limitation:** kept only for approved durations and purposes.
- **Data minimization:** omit data unnecessary for recovery.
- **Purpose limitation:** backups are never repurposed arbitrarily for analytics, marketing, or dev.
- **Geographic/vendor constraints:** know where copies are stored, processed, restored, and who can access them.
- **Erasure/correction handling:** workflows addressing valid requests in production and copies.
- **Auditability:** creation, reads, decryption, restores, exports, and deletions are monitored.

A **strongly encrypted** backup lacking an expiration limit or with decryption keys held by every engineer **fails** these combined goals.

### 2.3. Lesson Scope

This lesson focuses on **architectural decisions and trust boundaries** for backups in multi-tenant systems. Specific statutes, mandatory retention durations, or erasure mechanics must be confirmed by legal/compliance teams and organizational policy; this is not a legal ruling for every country or industry.

## 3. Threat Model: Who Can Leak or Resurrect Data?

### 3.1. Assets to Protect

- Identifying data: names, emails, phone numbers, addresses, internal IDs.
- User-uploaded content: photos, documents, audio, video.
- Business-sensitive records: financial, health, contracts, behavioral histories.
- Credentials: session secrets, access tokens, API keys, private keys, backup encryption keys.
- Audits, logs, data lineage, object metadata, and search indexes linkable to users.
- Other tenants' data co-located inside full-database snapshots.
- **Privacy state**: deletion requests, legal holds, consent withdrawals, retention decisions, opt-out statuses.

### 3.2. Adversaries and Operational Mistakes

| Risk Source | Capability | Impact |
| --- | --- | --- |
| Compromised app service | Reads/creates backups or abuses process-attached credentials | Full-dataset exposure beyond app scope |
| Over-privileged backup operator | Restores backups to arbitrary targets | Copies PII into dev/test |
| Cloud/IAM administrator | Modifies storage policies, KMS grants, replication | Bypasses read/delete/geo restrictions |
| Insider/support account | Downloads full backup to fix one ticket | Violates data minimization |
| Attacker compromising CI/CD | Injects backup credentials into pipelines | Exfiltrates data via build artifacts |
| Third-party provider/subprocessor | Stores/accesses copies under contract | Cross-border, retention, and access risks |
| Ransomware attacker | Encrypts/deletes production and potentially backups | Availability loss, forcing reliance on older backups |
| Developer lacking sandbox | Restores production snapshot to laptop | Data leakage onto personal devices |
| Automation bug | Retains backups forever or deletes wrong key | Privacy loss or unrecoverable backups |
| DR operator | Restores snapshot predating user deletion | Resurrection of erased records and grants |
| Metadata leakage | Logs backup paths/URLs/owners | Reveals identity, tenant, or storage location |

### 3.3. Trust Boundaries

```mermaid
flowchart TB
    USER["User / privacy request"]
    PROD["Production app<br/>AuthN + AuthZ"]
    DB[("Production DB / object store")]
    PLAN["Backup controller<br/>separate workload identity"]
    KMS["Key service<br/>controlled decrypt grants"]
    VAULT[("Protected backup vault<br/>encryption + retention")]
    GEO[("Second region / account<br/>approved geography")]
    DR["Isolated restore environment"]
    GATE["Privacy re-application gate<br/>deletion + policy replay"]
    SERVE["Production promote / serve"]
    AUD[("Security audit + alerts")]
    USER --> PROD
    PROD --> DB
    DB --> PLAN
    PLAN --> KMS
    PLAN --> VAULT
    VAULT --> GEO
    VAULT --> DR
    KMS --> DR
    DR --> GATE
    GATE --> SERVE
    PLAN -. "operations audit" .-> AUD
    DR -. "restore audit" .-> AUD
    GATE -. "verification evidence" .-> AUD
```

Arrows into the vault and DR represent **conditional processing paths**. Application runtime should never hold direct `List/Read/Delete all backups` privileges. DR copies must not connect to production or serve users until policies are reapplied and verified.

### 3.4. Design Questions to Answer

1. Exactly which datasets, PII categories, secrets, and tenants reside inside backups?
2. Who triggers backups? Who can modify retention? Who can **decrypt or restore**?
3. Which keys encrypt backups, and who can issue decryption grants?
4. What metadata—filenames, paths, tenants, owners—leaks even when payloads are encrypted?
5. Which regions, accounts, providers, or contractors hold copies?
6. Do copies exist on laptops, CI caches, ticket attachments, dev environments, or test artifacts?
7. What happens when a user requests deletion and when an older snapshot is restored?
8. Are backups used for any purpose beyond disaster recovery?
9. Are backup read permissions **broader** than production read permissions?
10. Does evidence exist for deletion/expiry, restore drills, and privileged operation audits?

## 4. Data Inventory and Mapping All Copies

### 4.1. You Cannot Protect What You Do Not Know Exists

An application can span:

```text
Primary relational DB
  ├── automated full backup
  ├── incremental transaction/WAL backups
  ├── point-in-time recovery archive
  ├── read replicas
  ├── staging restore snapshots
  └── exported SQL dumps for support

Object storage
  ├── object versions
  ├── replication to second region
  ├── archived previous versions
  └── temporary multipart uploads

Additional surfaces
  ├── search indices / analytics warehouse
  ├── message queues and dead-letter queues
  ├── observability logs/traces
  ├── CI artifacts and local test fixtures
  └── provider and partner-managed copies
```

Not all items above are backups by product definition, yet **every one can preserve personal data after production deletes it**. Data inventories must cover backups alongside derived copies.

### 4.2. Minimum Metadata for a Backup Dataset

| Attribute | Example | Why Needed |
| --- | --- | --- |
| Dataset owner | Identity Team | Clear accountability |
| Classification | Confidential/PII | Governs permissions, storage, and transfers |
| Content scope | Profile DB, tenant-aware rows | Evaluates selective restore viability |
| Backup purpose | Disaster recovery | Prevents arbitrary analytics reuse |
| Backup method | Encrypted snapshots + PITR | Distinguishes retention/chain dependencies |
| Frequency | Per approved RPO target | Assesses volume and recovery points |
| Retention | Time-bounded policy class | Tracks expiry and destruction timing |
| Storage locations | Approved region/account/provider | Residency and vendor risk tracking |
| Key custody | KMS key ID + IAM grant policy | Defines who can decrypt |
| Restore permission | DR role + approval | Prevents unrestricted developer restores |
| Deletion handling | Tombstone/replay + expiry | Prevents resurrecting user data |
| Audit coverage | Create, list, decrypt, restore, delete | Detects abuse |
| Verification | Integrity + recovery drills | Proves copies actually work |

### 4.3. Classification Before Backup

One table can mix public info with highly sensitive columns. Never assume that because one database lives in one cluster, all rows share the **same retention, geography, or reader group**. Partitioning datasets or vaults by class is viable, weighed against recovery cost, transactional consistency, and omission risk.

### 4.4. Data Lineage and Accountability

A backup replicated across organizations needs lineage links:

```text
source dataset
  -> backup job ID
  -> encrypted object/snapshot IDs
  -> replication destination
  -> restore job/test environment
  -> expiry/deletion evidence
```

Lineage must update via **verified control-plane events**, not arbitrary user-chosen filenames. The copy catalog itself is sensitive because it reveals where critical data lives.

## 5. Data Minimization: Reducing PII Entering Backups

### 5.1. Back Up Enough to Recover, Not Necessarily "Every Byte"

Good backups must satisfy recovery objectives. Still:

- Debug logs holding tokens rarely need one-year backup retention.
- Caches rebuildable from primary sources may not need dedicated backups.
- Temporary uploads, expired sessions, and transient message bodies can be excluded if unneeded for recovery.
- Search indexes can be rebuilt, though **rebuild time, cost, and data residency issues** must be evaluated before excluding them.
- Application configs holding secrets should back up via dedicated secret-management workflows rather than copying plaintext into shared archives.

**Never drop data merely because it feels "less sensitive"** if doing so breaks RPO/RTO or corrupts business integrity. Data minimization must rest on verifiable recovery requirements.

### 5.2. Separating Data Classes with Different Lifecycles

Example:

```text
Customer account core    -> Backup class A, encrypted, short-to-medium retention
Business ledger          -> Backup class B, retention per approved obligations
Ephemeral session cache  -> Prefer regeneration/short lifespan
Audit security evidence  -> Separate retention/integrity/key policy
User media/attachments   -> Object-version/lifecycle policy by classification
Analytics derived views  -> Rebuild if requirements allow
```

Concrete durations **should never be copied blindly** from examples; follow owner decisions and applicable mandates.

### 5.3. Data at Rest Differs from Backup Metadata

Even when payloads are encrypted, snapshot names like `patient-hiv-list-region-X-2026` leak sensitive information. Name backups with **opaque IDs**, keeping sensitive mappings in an authorized, audited catalog.

### 5.4. Never Use Production Backups as "Realistic Test Data" for Development

Pulling production snapshots onto laptops or staging replicates PII into weakly protected environments. Prefer:

1. **Synthetic data** tailored to test cases.
2. Substantively anonymized datasets verified appropriate for context (beyond masking names).
3. If production data is strictly required under formal approval, use an **isolated, minimal-scope, encrypted, audited, TTL-bounded** environment blocking arbitrary outbound egress.

**Pseudonymization is not anonymization.** While records remain linkable to individuals, protective controls stay mandatory.

## 6. Privacy Requirements and Backup Processing Purposes

### 6.1. Purpose Limitation

Backups exist to restore service. A developer analyzing customer behavior by downloading backups lacks automatic authorization simply because "it's a copy of company data."

Distinguish roles:

- **Backup administrator:** runs creation, monitoring, and technical recovery.
- **Data owner:** governs data and authorized purposes.
- **Privacy/security owner:** enforces permissions, retention, deletion, and access conditions.
- **Incident responder:** holds scoped privileged access during verified cases.
- **Analytics team:** lacks default rights to treat raw backups as datasets.

### 6.2. Storage Limitation and Exceptions

Backups may need retention across several cycles for recovery and valid obligations. Yet "backup just in case" **is never justification to keep all copies forever**.

Policies should specify:

1. Concrete recovery or evidence preservation purposes.
2. Retention periods per data/backup class.
3. Retention start/end rules across full, incremental, and PITR tiers.
4. Approved storage regions, providers, and replica scopes.
5. Authorized extension and legal-hold procedures.
6. Destruction or access revocation upon expiry.
7. Lifecycle enforcement evidence and periodic audits.

### 6.3. Data Subject Rights Have No Single Generic Technical Answer

Requests to access, erase, rectify, or restrict data can face exceptions and timelines under specific laws, contracts, or industry rules. Neither claim that **every erasure request forces instant byte-level deletion in all immutable backups**, nor assume backups are always exempt.

Practical designs usually combine:

- Timely deletion or restriction on **active production** per request.
- Avoiding routine operational use of backups holding stale data.
- **Short, justified** backup retention where single-record edits are infeasible.
- **Post-restore re-deletion/reconciliation**, preserving newer privacy states.
- Verified destruction at expiry and clear documentation of limits.

Exact legal determinations rest with organizational legal/compliance owners; engineering supplies enforceable capabilities and evidence.

## 7. Backup Lifecycle: Create, Verify, Retain, Restore, and Expire

### 7.1. Reference Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLANNED: Classified backup policy
    PLANNED --> CREATING: Scheduled/approved operation
    CREATING --> FAILED: Backup operation failed
    CREATING --> VERIFYING: Snapshot persisted
    VERIFYING --> ACTIVE: Integrity + metadata checks pass
    VERIFYING --> QUARANTINED: Integrity/policy validation fails
    ACTIVE --> REPLICATING: Approved replication
    REPLICATING --> ACTIVE: Replica verified
    ACTIVE --> RESTORE_REQUESTED: Authorized disaster recovery
    RESTORE_REQUESTED --> RESTORE_ISOLATED: Grant + approval
    RESTORE_ISOLATED --> PRIVACY_RECONCILE: Recover into quarantine
    PRIVACY_RECONCILE --> ACTIVE: Restore complete, backup still retained
    ACTIVE --> EXPIRY_ELIGIBLE: Retention elapsed, no valid hold
    EXPIRY_ELIGIBLE --> DELETION_PENDING: Authorized lifecycle
    DELETION_PENDING --> DESTROYED: Deletion evidence + reconciliation
    QUARANTINED --> DELETION_PENDING: Approved remediation
    FAILED --> [*]
    DESTROYED --> [*]
```

This is a **conceptual model**. Real backups may remain held by legal holds, incremental dependencies, or repeated recovery needs. State `DESTROYED` must specify **scope**: which objects, replicas, versions, keys, metadata, and provider copies were handled—never assert every bit vanished worldwide.

### 7.2. Created Does Not Equal Complete

A backup job exits with HTTP 200 yet:

- Backed up the DB while skipping object attachments.
- Missed transaction logs needed for PITR.
- Wrote a snapshot file with a mismatched checksum.
- Omitted key version in encryption metadata.
- Never finished cross-region replication.
- Was never restore-tested to verify usability.

Thus **backup created** and **backup recoverable** are separate milestones. Every tier needs validation and risk-matched restore drills.

### 7.3. Restores Create New Copies Too

Restoring into staging creates **an additional copy** requiring:

- Owner/environment ID, purpose, and approval.
- Auto-expiry TTL, access scoping, and network egress controls.
- Minimum decryption grants and action logging.
- Privacy reapplication policy prior to use/serving.
- Cleanup of snapshots, temp volumes, copied objects, exports, and caches.

Forgotten restore test copies sitting around for months can pose greater risk than primary backups because test environments receive weaker monitoring.

### 7.4. Backup Job States Must Be Honest

```text
REQUESTED
  -> AUTHORIZED
  -> SNAPSHOTTING
  -> ENCRYPTING / UPLOADING
  -> PERSISTED
  -> INTEGRITY_VERIFIED
  -> RESTORE_TESTED (periodic evidence, not every run)

FAILED / UNKNOWN:
  -> no false "backup protected" claim
  -> alert and retry with bounded scope
```

When a write fails or status is unknown, never mark the backup successful just to keep dashboards green.

## 8. Retention Policy: Keep Enough to Recover, Not Forever

### 8.1. Distinguishing RPO, RTO, and Retention

- **RPO (Recovery Point Objective):** target maximum tolerable data loss window in a recovery scenario.
- **RTO (Recovery Time Objective):** target time to restore functional service.
- **Retention:** duration or version depth backups remain kept before becoming eligible for destruction.

These three metrics relate yet do not substitute for each other. Keeping daily backups for 2 years does not yield a **1-minute RPO**; snapshotting every minute does not require keeping every snapshot for years.

### 8.2. Illustrative Retention Math

Assume:

```text
Full backup: every 7 days
Incremental: daily
Point-in-time logs: kept for a shorter recovery window
Retention class: defined by policy owner
Cross-region replica: must obey identical purpose and geo limits
```

Deleting a full backup while incremental descendants rely on it breaks the restore chain. Lifecycle engines must understand the **dependency graph** and perform roll-ups or synthetic fulls where supported, rather than blindly deleting bases and assuming archives remain usable.

### 8.3. Commonly Forgotten Copy Surfaces

- Noncurrent object versions surviving after the current key is deleted.
- Aborted multipart uploads.
- Transaction logs / WAL / binlogs or PITR segments.
- Provider-managed automatic snapshots.
- Secondary backup copies inside recovery accounts.
- Backup manifests, indexes, and catalogs storing user IDs.
- Test-restored volumes and container snapshots.
- Offline backup media/tapes and escrowed exports.
- DLQs and retry payloads holding events/PII.

**Effective retention** equals the longest duration across any relevant copy path, unless separately authorized by law/policy for a distinct purpose.

### 8.4. Retention and Legal Holds

Legal holds can temporarily suspend destruction for defined obligations. They require:

1. A valid **authority and case/reference**.
2. Explicit scope of held data/copies.
3. Review, expiration, and release procedures.
4. Separation between subjects under investigation and hold modifiers where threat models require.
5. Auditing of reasons, durations, and edits.

Never let an application-user-supplied `legalHold=true` flag retain PII indefinitely; equally, never let automated lifecycle jobs purge records under active valid holds.

### 8.5. Policy-as-Code for Lifecycles

Policies should serve as **versioned inputs** to backup automation rather than unread wiki pages:

```yaml
# Illustrative internal contract, not cloud-provider syntax.
backupClass: pii-customer-profile
policyVersion: 4
purpose: disaster-recovery
classification: restricted
allowedStorageRegions:
  - approved-region-A
retention:
  days: 35
  legalHoldOverride: managed-by-privacy-team
encryption:
  required: true
  keyPolicyRef: privacy-backup-key-policy-v4
restore:
  requiresApproval: true
  environment: isolated-recovery
  privacyReconciliationRequired: true
  autoExpireTestCopiesHours: 24
```

**Numbers are illustrative only.** Retention durations, regions, and test-copy lifetimes require owner sign-off; YAML alone **enforces nothing** unless controllers validate and apply the policy.

### 8.6. Verify Rather Than Merely Configure

Checking once that a lifecycle rule exists is insufficient. Verify:

- Are expired copies genuinely purged?
- Do replicas and object versions share identical limits?
- Are objects kept past expiry due to job bugs, permissions, or policy drift?
- Are newly expired backups under active legal holds preserved accurately?
- Can backups within retention actually restore?
- Are control-plane audits emitted when admins edit retention or disable lifecycle rules?

## 9. Encryption: Reduces Exposure Risk, Does Not Replace Retention

### 9.1. Encrypting at Rest and in Transit

A backup pipeline must protect:

1. **In transit:** appropriate authenticated transport across DB, agent, vault, and replicas.
2. **At rest:** encryption for snapshots, object versions, and sensitive metadata where supported.
3. **During restore:** decrypted plaintext exists strictly within intended boundaries with restricted access and egress.
4. **Temporary files:** never leave plaintext SQL dumps on ephemeral disks, logs, or personal machines.
5. **Key management:** who can decrypt, rotate, revoke, and what happens if keys vanish.

TLS between production and the vault helps little if an engineer can run `backup download + kms decrypt` from an unmanaged laptop.

### 9.2. Conceptual Envelope Encryption Model

```mermaid
flowchart LR
    DATA["Backup data"]
    DEK["Random data encryption key (DEK)"]
    ENC["Encrypt backup using DEK"]
    KEK["KMS/HSM-protected wrapping key (KEK)"]
    WRAP["Wrap DEK under KEK"]
    B[("Encrypted backup + wrapped DEK")]
    POLICY["Identity + key use policy"]

    DATA --> ENC
    DEK --> ENC
    DEK --> WRAP
    KEK --> WRAP
    POLICY --> KEK
    ENC --> B
    WRAP --> B
```

**Envelope encryption** aids key management and rotation, yet does not automatically prove secure key custody or complete erasure. Algorithm, nonce, authentication, and tag handling must rely on reviewed libraries and approved modes—never roll custom crypto.

### 9.3. Encryption Key Scope Shapes Blast Radius

| Approach | Advantage | Risk / Limitation |
| --- | --- | --- |
| Single key for all backups | Simple | Key compromise exposes multiple datasets/tenants |
| Per-environment key | Isolates prod/test | Requires managing multiple keys and restore drills |
| Per-class/tenant key | Shrinks blast radius; aids selective controls | Increases rotation/recovery cost and complexity |
| Per-object/batch key | Finer isolation | Complicates metadata, catalogs, and key lifecycles |
| Customer-managed key | Stronger control in some cases | Provider semantics and recoverability depend on custody |

"Key per user" is not automatically optimal for every backup: DB pages, WALs, and incremental chains interleave multiple users, making key-based erasure ineffective unless storage partitioning is designed upfront.

### 9.4. Separation of Duties for Keys

Principals permitted to **create backups** rarely need permission to **decrypt and read all PII**. Principals running **restore tests** do not need permission to expose public endpoints or export restored datasets.

An architecture can separate:

```text
backup-job-writer:
  can create backup in approved vault
  cannot list/decrypt arbitrary historical backups

backup-restore-operator:
  can request restore to approved isolated target
  requires JIT grant/approval for decrypt
  cannot change retention/keys independently

privacy-security-reviewer:
  can inspect authorization/evidence
  cannot unilaterally download all data

key-admin:
  manages key lifecycle under SoD
  does not automatically receive PII read access
```

Effective permissions must inspect IAM inheritance, KMS grants, service identities, emergency roles, and CI/CD.

### 9.5. Crypto-Shredding Has Strict Limits

**Crypto-shredding** renders ciphertext unreadable by destroying required keys, assuming no copies of the keys or plaintext exist elsewhere. Yet:

- If backups share **DEKs/KEKs** across multiple users, destroying one user's key breaks recovery for others.
- If plaintext survives in another copy, key deletion fails to remove it.
- If keys exist in escrowed backups or plaintexts sit in caches, erasure claims are false.
- If keys are deleted accidentally, backups become unrecoverable while ciphertext lingers.

Therefore, never write `deleteKmsKey(userId)` as a generic erasure solution for full DB backups. Apply it only when **data/key partitioning, key custody, copies, and restore semantics** validate it.

### 9.6. Rotation Must Not Break Historical Restores

Rotating keys creates new key versions, yet older backups may still require unwrapping via historical keys or rewrapping workflows. Test:

- Backups created before rotation still restore throughout retention.
- Permissions do not expand unexpectedly post-rotation.
- Required key versions remain active for their needed lifespan.
- Retired/deleted keys never break readability of backups still under retention.
- Every decryption operation is audited with accurate principal and purpose.

## 10. Least Privilege for Backups and Restores

### 10.1. Backup APIs Are High-Sensitivity Functions

`CreateBackup` may sound less sensitive than `RestoreToExternalAccount` or `ReadPlaintextSnapshot`, depending on platform behavior: a "create backup" API allowing export into an attacker-chosen bucket equates to **data exfiltration**.

Review **actual API behavior and destination policies**, not just permission names.

### 10.2. Separating Operations

| Action | Appropriate Principal | Additional Controls |
| --- | --- | --- |
| Schedule backup | Backup controller | Approved dataset/policy; no arbitrary destination |
| Read backup metadata | Ops/security reader | Scoped; no PII inside names/paths |
| Change retention | Security/privacy policy role | SoD, approval, auditing |
| Change replication region | Data owner + privacy/security review | Residency and vendor validation |
| Download/decrypt | Narrow restore job identity | JIT, approved environment, MFA/approval |
| Restore production | Incident DR role | Case ID, isolation, privacy reconciliation |
| Restore into staging | Dedicated test role | Synthetic/masked data preferred |
| Delete expired backup | Controlled lifecycle role | Verify retention, holds, and dependencies |
| Remove legal hold | Separate authority | Review, tamper-evident audit |
| Modify KMS grants | Key admin | Approval + independent audit |

### 10.3. One Principal Reading All Backups Concentrates Risk

If automation runs as `BackupAdmin` shared by app runtimes and CI pipelines, a single compromise reads every tenant—including tenants the app runtime normally cannot touch. Separate the **backup write plane** from the **restore/decrypt plane**, restricting audiences and target environments.

### 10.4. Privileged Restore Does Not Equal Business Authorization

An SRE authorized to recover systems may handle broader data than regular users, yet that privilege never authorizes browsing personal profiles for unrelated reasons. Restrict operations to **restoring into controlled environments**, separating "recovery capability" from "interactive data browsing."

### 10.5. Private Networks Alone Are Not Trustworthy

A backup vault inside a private subnet remains reachable by any compromised workload holding network path and credentials. Enforce:

- IAM/ABAC scoped by principal and dataset.
- Independent encryption key authorization.
- Endpoint/service access policies and egress controls.
- Audits over read, restore, and decrypt operations.
- Recovery environment isolation.

### 10.6. Identity Propagation in Restore Jobs

A restore request carries:

```text
initiator    = verified-sre-12
approver     = security-owner-4
executor     = backup-restore-worker-prod
incidentId   = incident-901
datasetClass = restricted-customer-profile
target       = isolated-dr-env-7
purpose      = restore-test
expiresAt    = bounded deadline
```

Workers execute only if approvals/grants pass issuer, scope, audience, TTL, and state validation—never trust `approved=true` inside queue payloads.

## 11. Securing the Restore Environment: The Highest-Risk Phase

### 11.1. Why Restores Frequently Create Vulnerabilities

Production protects data with API authorization, tenant isolation, encryption, and DLP. When restoring a full database onto dev or test hosts, many of those controls **may be missing or misconfigured**. Stale records and old credentials also come back inside the new environment.

### 11.2. Quarantine Environment Before Promotion

```mermaid
flowchart TD
    REQ["Restore request + purpose/case"]
    AUTH{"Authorized scope,<br/>target, approval?"}
    DENY["Reject + audit"]
    SNAP["Select verified backup<br/>and key version"]
    ISO["Isolated restore sandbox<br/>network/egress blocked"]
    PRIV["Reapply current privacy state<br/>delete/tombstone/retention"]
    SEC["Reapply current security state<br/>IAM/secrets/policy"]
    VERIFY["Integrity + data validation<br/>security/privacy checks"]
    PROMOTE{"Authorized promotion?"}
    LIVE["Controlled production promotion"]
    DESTROY["Cleanup temp copies + audit"]
    REQ --> AUTH
    AUTH -->|"No"| DENY
    AUTH -->|"Yes"| SNAP
    SNAP --> ISO
    ISO --> PRIV
    PRIV --> SEC
    SEC --> VERIFY
    VERIFY --> PROMOTE
    PROMOTE -->|"Approved"| LIVE
    PROMOTE -->|"Rejected/test only"| DESTROY
```

For DR needing low RTO, automate these gates; never skip privacy reconciliation simply because recovery is urgent.

### 11.3. Network Isolation and Egress

Restore sandboxes must:

- Never expose public endpoints by default.
- Block outbound emails, payments, webhooks, and provider callbacks to prevent live side effects.
- Restrict access to internal production networks and tenant APIs.
- Use DR-provisioned secrets/credentials instead of automatically reviving old secrets.
- Block copying data from sandboxes onto laptops or unapproved accounts.
- Enforce TTLs, automated cleanup, and activity audits.

A restored `users` table contains real emails. If a sandbox worker runs scheduled notifications, real users receive spurious emails or data leaks externally—creating both a privacy incident and an operational failure.

### 11.4. Databases Can Contain Stale Roles and ACLs

Restores resurrect not only PII, but also:

- Deleted or suspended users.
- Old sessions and tokens.
- Revoked admin grants.
- Superseded consent or opt-out states.
- Rotated webhook credentials.
- Outdated DLP or policy configurations.

Apply **current authoritative security and privacy state** at appropriate boundaries. Never assume backup snapshots reflect current policy.

### 11.5. Restore Tests with Synthetic Data

If the goal is validating automation, schemas, or integrity, prefer synthetic or test-specific backups. Use production PII only when proving true recovery with no viable alternative—paired with formal approval, sandbox isolation, masking where feasible, access audits, and verified cleanup.

### 11.6. Restore Validation Is an Execution Criterion

A backup that "restores cleanly" yet post-restore:

- Brings back deleted PII,
- Reactivates revoked admins,
- Leaves old object links public,
- Calls real payment providers, or
- Fails to locate decryption key versions

has not achieved **privacy-safe recovery**. Tests must verify these post-restore invariants.

## 12. Privacy and Erasure: Do Not Let Backups Resurrect Records

### 12.1. The Timing Problem

```text
T0: Backup snapshot S0 contains user-17
T1: User requests deletion under valid policy
T2: Production deletes user-17 and updates derived copies
T3: Snapshot S0 remains within recovery retention
T4: Disaster strikes
T5: Restore S0 -> user-17 returns unless re-deletion runs
```

Never define "erasure complete" solely by the state of a production table. Maintain a trustworthy **record of deletion intent and completion** alongside mechanisms ensuring restores do not erase privacy updates made after the snapshot.

### 12.2. Deletion Ledger / Tombstone — Minimum Data

A **privacy deletion ledger** can record:

```json
{
  "subjectRef": "subject-opaque-17",
  "requestId": "privacy-request-901",
  "requestType": "ERASURE",
  "effectiveAt": "2026-12-03T04:00:00Z",
  "scopeVersion": 3,
  "dataClasses": ["profile", "user-media"],
  "legalBasisDecisionRef": "review-144",
  "status": "APPLIED_TO_ACTIVE_DATA",
  "ledgerSequence": 9011
}
```

This is a **conceptual schema**, carrying no universal legal status. Keep **as little PII as possible** in the ledger for reconciliation; even an opaque ID can be personal data if linkable to a person. Protect the ledger against rolling back alongside backups, unauthorized edits, and indefinite retention.

### 12.3. Post-Restore Re-Deletion Protocol

```text
1. Restore snapshot into an isolated environment before serving traffic.
2. Read the trusted privacy-deletion ledger with a high-water mark
   outside the blast radius of the old snapshot.
3. Determine the cutoff time/version of the restored snapshot.
4. Reconcile valid deletion, correction, and restriction requests
   after the cutoff, including pending outcomes.
5. Reapply erasures, obfuscations, access restrictions,
   consent withdrawals, and retention rules per scope.
6. Rebuild derived indexes/caches and revoke stale access links/grants.
7. Verify no invalid subjects or records remain under policy.
8. Log audits and obtain approval prior to promotion/serving.
```

**Critical Condition:** the ledger must survive and stay **more current** than the restored snapshot. If the ledger sits inside the same database and rolls back to S0, it will have no memory of user-17's deletion request at T1.

### 12.4. Re-Deletion Does Not Replace Expiring Old Backups

Replaying tombstones prevents reusing deleted data, yet **never justifies keeping PII-laden backups forever**. Retention must stay bounded and destroy copies on policy schedules.

### 12.5. Is "Delete from Backup Immediately" Feasible?

Feasibility depends on backup format:

- **Full immutable snapshot:** hard to edit/delete one row without creating a new backup and rewriting chains.
- **Incremental/WAL:** data spans historical segments; editing one segment can corrupt restore chains/integrity.
- **Per-user encrypted objects:** may support selective crypto-shredding if key isolation and copy inventories are designed properly.
- **Object versioning:** requires addressing noncurrent versions, replicas, and retention locks.
- **Application-level per-resource backups:** selective removal is easier, yet metadata, indexes, and attachments still need handling.

Never select a strategy by buzzword; evaluate **feasibility, recovery impact, legal limits, and residual data**.

### 12.6. Corrections and Restrictions Must Also Be Reapplied

Erasure is not the only request. If a user updates an address, withdraws consent, or restricts processing after a snapshot, restoring an older backup reverts the system to stale state. Privacy ledger and snapshot policies must include **rectifications and processing restrictions** per applicable rules instead of treating old rows as current.

### 12.7. Some Data Is Retained Under Valid Obligations

A business ledger or anti-fraud log may carry a different approved retention than user profiles. During re-deletion, never blindly wipe records required under authoritative decisions; enforce **scope, access limits, purpose, and retention** per class. When retention basis is unclear, review with the owner rather than guessing.

## 13. What Makes a Deletion Ledger Trustworthy?

### 13.1. The Ledger Must Be Independent of Restored Backups

A `deleted=true` column inside the primary DB is insufficient because restoring an old snapshot rolls back that flag. Maintain a **privacy state** source with independent durability/recovery or ability to rebuild from a more trusted authority.

The ledger can be a dedicated, protected event stream or record store featuring:

- **Monotonic sequence / high-water mark** tracking exact progress.
- Verified actor/authority, purpose, and decision status.
- Scoped data subject and data classes.
- Effective timestamp and state transitions.
- Idempotency keys for reapplication.
- Tamper-evident checkpoints/replication where threat models require.
- Retention policy for the ledger itself and rules to purge/anonymize metadata later.

**The ledger is not a "permanent list of everyone ever deleted."** Minimize it to preserve privacy state only as long as needed, with dedicated access control and lifecycle limits.

### 13.2. A Request Can Be Partially Complete

Example states:

```text
REQUEST_RECEIVED
  -> VALIDATING_SCOPE / IDENTITY
  -> APPROVED_FOR_ERASURE
  -> ACTIVE_DATA_ERASURE_IN_PROGRESS
  -> ACTIVE_DATA_ERASURE_APPLIED
  -> REPLICA_AND_DERIVED_COPY_RECONCILIATION
  -> BACKUP_RETENTION_TRACKING
  -> VERIFIED / EXCEPTION_HANDLED
```

Statuses must reflect **completed parts and remaining limits**, never marking every copy erased after deleting a single production row.

### 13.3. Restores Need a Safety Gate

```mermaid
sequenceDiagram
    participant O as DR Operator
    participant R as Restore Controller
    participant B as Backup Vault
    participant L as Trusted Privacy Ledger
    participant E as Isolated Environment
    participant V as Privacy/Security Verifier

    O->>R: Approved restore request
    R->>B: Read verified snapshot
    B-->>E: Restore encrypted data into quarantine
    R->>L: Fetch events after snapshot cutoff + high-water mark
    L-->>R: Verified privacy state events
    R->>E: Reapply deletes/restrictions/corrections
    R->>E: Revoke stale grants and rebuild derived data
    R->>V: Check coverage + resource scope + latest privacy state
    V-->>R: Verified or blocked (with evidence)
    R-->>O: Promotion allowed only after required checks
```

If the ledger is unavailable or its high-water mark cannot be verified, the response for sensitive data **must not be "promote anyway and fix later."** Define an approved fail-secure policy/risk stance, typically holding the environment isolated until trusted state recovers.

### 13.4. Reapplication Must Be Idempotent

If the restore controller retries, reapplying the same privacy event must never corrupt other records or trigger loops:

```text
apply(event subject-17, sequence 9011)
  -> mark subject-17 profile deleted in recovered dataset
  -> record applied high-water mark

retry(event subject-17, sequence 9011)
  -> no additional unintended effects
```

Never rely on client-sent `applied=true` flags. Controllers need trusted state, transactional/conditional updates, and checks across derived stores.

### 13.5. Snapshot Cutoffs Are Rarely Exact Wall-Clock Times

Backups can span tables captured at staggered instants or streaming writes. Relying solely on `backupCreatedAt` can straddle transactions and privacy updates across boundaries. Use **consistent snapshots / WAL positions, backup manifests, database LSNs/transaction sequences, or technology-appropriate cutoff protocols**, reconciling against a verifiable anchor.

### 13.6. Privacy of the Deletion Ledger Itself

A ledger listing deleted subjects reveals their activity. Enforce:

- Opaque subject references hiding direct names.
- Encryption, reader scoping, and minimized reason/metadata.
- Access audits and export restrictions.
- Retention matched strictly to restore-protection needs; never permanent without justification.
- Purge rules for ledger events once no backup capable of resurrecting those records remains under approved retention/holds.

## 14. Immutability, WORM, and Ransomware: Privacy Trade-Offs

### 14.1. Why Is WORM Useful?

Ransomware or privileged attackers can wipe or encrypt primary DBs and mutable backups. **Write-once/read-many (WORM) or object lock/retention** storage blocks certain deletions or edits during lock windows, bolstering recoverability.

Yet that same property blocks early erasure of PII-bearing backups. **Immutability protects recoverability and integrity—it does not prove retention compliance or solve erasure.**

### 14.2. Policies Must Be Concrete

Ask about the actual storage product:

1. Does retention lock apply per object version, snapshot, volume, or whole bucket?
2. Who can **bypass or shorten retention** under each lock mode?
3. When a legal hold is active, who has authority to release it?
4. Do policies carry over when **replicating** to another account or region?
5. Do lifecycle rules purge objects upon lock expiry, or are extra steps required?
6. How does key/admin deletion affect backup readability?
7. Do new copies created by restores inherit equivalent retention?
8. Can excessively long retention locks be avoided for data that does not need them?

Never assume `immutable=true` means the same thing across storage systems.

### 14.3. Ransomware Defense Does Not Require Infinite Retention

Designs can balance protection via:

- Reasonable retention matched to recovery risk.
- Immutable windows aligned with ransomware detection windows.
- Isolated vaults in separated cloud accounts.
- Frequent restore and integrity drills.
- Tiered backups for fast recovery and bounded longer preservation where allowed.
- Tight controls on backup delete, retention, and config edits instead of broad admin roles.

Retention must balance **ransomware detection windows, RPO/RTO, retention mandates, and privacy minimization**.

### 14.4. Post-Ransomware Restores and PII Resurrection Risk

During an incident, operators may pick an older snapshot predating user deletions because newer backups were compromised. DR workflows must still fetch **current privacy state** from an independent trusted source, or keep recovered data quarantined until reconciliation finishes.

### 14.5. Never "Delete Keys to Erase" Indiscriminately

If multiple tenants share one backup key, deleting that key for one user renders **all tenants' backups unrecoverable**, violating availability and other obligations. Key and data partitioning must be designed upfront rather than improvised manually without impact analysis.

## 15. Cross-Region Backups and Third Parties

### 15.1. Copying to Another Region Is Data Processing Transfer

When replicas or backups sit in another region:

- Data may incur distinct residency, transfer, and contractual constraints.
- Identify providers, subprocessors, access/support models, and encryption-key locations.
- Metadata or diagnostics may travel across borders even if primary payloads remain in-region.
- DR tests may copy data into regions production never touched.

**Never treat a region as "approved" simply because a cloud SDK picked it by default.** Regions and partners must belong to approved policies.

### 15.2. Policy-Drifting Replication Example

```text
Primary dataset: approved-region-A
Backup replication: default-region-B (unreviewed)
Restore test runner: shared-testing-region-C
Developer downloads object: unmanaged laptop
```

Encryption never legalizes arbitrary locations. Audit **every copy path**, spanning data planes, control-plane metadata, and support access.

### 15.3. Provider Contracts and Technical Evidence

Require:

- Documented data locations and approved subprocessors.
- Provider backup, retention, and deletion capabilities and commitments.
- Encryption/key custody models and customer access controls.
- Access logging, incident notification terms, and evidence.
- Export/recovery capabilities and post-termination cleanup timelines.
- Disclosure of provider-retained internal copies after tenant/app deletion, if any.

Never assume providers purge all internal replicas instantaneously after one `DELETE` API call; confirm exact service behavior and contract terms.

### 15.4. Hybrid and Offline Backups

Tape or offline media curb ransomware exposure yet complicate inventory, physical custody, shipping, retirement, and key control. Maintain chain of custody, encryption, expiry checks, secure disposal, and vendor destruction certificates when outsourced.

### 15.5. Both Backup Region and Restore Region Must Be Approved

A policy blocking creation outside approved regions yet permitting `RestoreSnapshot(..., targetRegion=any)` can be bypassed. Approval gates and PEPs must validate **source backup, target account/region, purpose, principal, and key grants** directly at restore APIs.

## 16. Metadata, Logs, Catalogs, and Backups of the Backup System Itself

### 16.1. Data Privacy Goes Beyond Payloads

Examples of leaking metadata:

- Tenant or customer names embedded in object paths.
- User IDs or emails inside backup manifests.
- Database table names like `sensitive_health_records`.
- Backup locations and sizes revealing major enterprise clients.
- Restore tickets naming individuals or erasure requests.
- KMS decrypt logs exposing which datasets were inspected.

### 16.2. Minimal Audit Event Schema

```json
{
  "eventType": "backup.restore.requested",
  "eventId": "evt-restore-901",
  "actorId": "sre-12",
  "executorId": "backup-restore-worker-prod",
  "purposeRef": "incident-901",
  "backupRef": "backup-opaque-817",
  "targetEnvironment": "isolated-dr-env-7",
  "targetRegionPolicy": "approved-region-A",
  "decision": "ALLOW",
  "approvalRef": "dr-approval-144",
  "policyVersion": "backup-policy-v4",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Never log access keys, full connection strings, raw user records, KMS plaintext secrets, or backup download URLs. An `ALLOW` event does not prove restore success; pair it with **execution outcomes**.

### 16.3. Audit Collectors Also Need Appropriate Retention

Backup logs can hold sensitive identifiers. Route them to security-controlled sinks with ACLs, purpose classification, and bounded retention—never retain every event forever "just in case." Where high integrity is needed, apply append-only/tamper-evident checkpoints per threat model while protecting the privacy of the evidence itself.

### 16.4. Protect Backup Catalogs from Enumeration

A `ListBackups` API open to all staff exposes existing customers and datasets. Readers require role-, tenant/dataset-class-scoped queries, pagination, and rate limits, with audits on privileged reads. Never treat backup metadata as public merely because payloads are encrypted.

### 16.5. "Backups of the Backup System"

Catalogs, deletion ledgers, key histories, and retention policies also need recovery plans. Yet if everything shares one snapshot, IAM domain, and region, an incident can wipe both **data and the memory of what was deleted**. Architect **independent critical control planes** and drill single-domain loss.

## 17. Integrity: Preventing Unauthorized Backup Tampering or Forgery

### 17.1. Encryption Differs from Integrity Verification

Some encryption modes include authentication tags, yet designs must verify **proper algorithms/modes and all metadata**. Simple checksums catch accidental corruption but fail against attackers able to alter both data and checksums.

Mechanisms matched to threat models:

- Authenticated encryption at backup creation.
- File/segment checksums to detect random corruption.
- Hash/Merkle manifests signed with keys isolated from storage writers.
- WORM/immutable retention aligned with actual provider semantics.
- Replication and independent integrity checks.
- Restore tests proving chains remain decryptable and readable.

### 17.2. What Does a Signed Manifest Need?

```json
{
  "manifestVersion": 2,
  "backupRef": "backup-opaque-817",
  "datasetClass": "customer-profile",
  "snapshotConsistencyRef": "db-lsn-example",
  "createdAt": "2026-12-03T04:00:00Z",
  "segmentCount": 40,
  "totalEncryptedBytes": 987654321,
  "digestAlgorithm": "SHA-256",
  "contentRoot": "illustrative-merkle-root",
  "encryptionKeyVersionRef": "backup-key-v4",
  "retentionPolicyVersion": 4,
  "signerKeyRef": "backup-manifest-signing-v2",
  "signature": "illustrative-signature"
}
```

This is a **conceptual schema**, not real digests or signatures. Signed values require canonical encoding, domain separation, and verification via security-reviewed libraries. `datasetClass` and metadata can also be sensitive and require scoped storage.

### 17.3. Trusted Manifests Must Be Independent

If an attacker can overwrite both backup objects **and** manifests/hashes in the same store, they can tamper with both to stay consistent. Signing keys or independent checkpoints must sit outside the storage writer's blast radius to detect malicious tampering.

### 17.4. Integrity Does Not Guarantee Absence of Deleted PII

A signed snapshot can be cryptographically intact yet still contain `user-17` prior to a deletion request. Integrity checks prove **"these bytes match the created backup,"** not **"current privacy rules are satisfied."** Keep those two verification gates distinct.

### 17.5. Guard Against Rollback Attacks

An attacker can swap a newer backup with an older snapshot **carrying a valid signature**. Maintain a backup catalog / high-water mark, latest policy/version, and approved recovery points so "valid signature" is never mistaken for "latest valid state."

### 17.6. Avoid Rolling Custom Cryptography

Never invent encryption via `SHA256(password + file)`, reuse static nonces, or "sign" files by storing hashes alongside plaintext and calling it authenticated storage. Use security-reviewed libraries/managed capabilities and test recovery and key rotation.

## 18. Backup Access Audits and Separation of Duties

### 18.1. Events to Monitor

| Event | Why Monitor |
| --- | --- |
| Backup policy changed | Detects loosened retention, regions, or access |
| Backup created/persisted/verified | Tracks actual recoverability |
| Backup listed/metadata read | Detects reconnaissance |
| Decrypt/key unwrap request | Signals potential plaintext access |
| Backup downloaded/exported | Exfiltration risk |
| Restore requested/approved/executed | Privileged action and target evidence |
| Test copy created/expired/deleted | Prevents lingering test environments |
| Replication target changed | Detects unauthorized cross-border transfers |
| Retention/hold modified | Prevents premature deletion or indefinite holding |
| Backup deletion/expiry performed | Lifecycle evidence |
| Privacy reconciliation passed/failed | Prevents data resurrection |
| Key rotated/revoked/deleted | Audits decrypt/restore readiness |
| Restore promoted to production | Critical side-effect milestone |

### 18.2. Distinguish Decision from Outcome

`backup.restore APPROVED` does not prove who restored successfully. `backup.restore COMPLETED` does not prove the privacy gate passed if reconciliation was skipped. Full log chain:

```text
RESTORE_REQUESTED
AUTHORIZATION_APPROVED
KMS_DECRYPT_GRANTED
RESTORE_ISOLATED_COMPLETED
PRIVACY_RECONCILIATION_PASSED
SECURITY_CONFIG_VALIDATED
PRODUCTION_PROMOTION_APPROVED
PRODUCTION_PROMOTION_COMPLETED
```

A `DENY` event must never accompany real side effects; if it does, treat it as an **enforcement violation** requiring investigation.

### 18.3. Prevent Admins from Editing All Evidence

Separation of duties may split:

- Backup operator: creates and monitors backups; cannot arbitrarily decrypt.
- Privacy authority: approves deletions and retention exceptions.
- Security approver: authorizes privileged restores.
- Key administrator: manages keys per approval; cannot read all backups directly.
- Audit verifier: inspects logs and integrity; cannot alter history.
- Platform root/emergency: controlled access audited via an independent control plane.

Role diagrams alone are insufficient; inspect **effective IAM, group inheritance, CI/CD delegations, bucket policies, and cloud account administrators**.

### 18.4. Break-Glass for Disaster Recovery

DR may require elevated privileges. Grants must:

- Tie to an incident/case ID and verified principal.
- Bound target environment/region, key scope, and time window.
- Follow pre-approved emergency approval or post-hoc review workflows.
- Emit independent audits, auto-expire, and undergo post-incident review.
- Never grant indefinite access to browse all copies.

### 18.5. Metadata Log Retention and Security

Backup access logs can reveal staff or customer behavioral patterns. Never place raw customer IDs in metric labels; apply role scoping and purpose-bound retention to security logs. Never retain all access details indefinitely by default.

## 19. Fail Securely: Backup/Restore Bugs Can Become Privacy Incidents

### 19.1. Failure Matrix

| Incident | Appropriate Behavior | Dangerous Anti-Pattern |
| --- | --- | --- |
| Backup policy service unavailable | Do not create copies outside approved policy; alert | Pick an arbitrary default bucket/region |
| KMS decrypt denied | Halt restore and obtain proper grant | Export plaintext from DB "to skip KMS" |
| Restore approval timeout | Keep pending/cancel per runbook | Treat SRE requests as auto-approved |
| Privacy deletion ledger unavailable | Hold sandbox isolated; block promotion needing re-deletion | Serve old snapshot immediately |
| Untrusted ledger high-water mark | Block/quarantine and investigate continuity | Trust backup wall-clock timestamp alone |
| Object integrity verification fails | Quarantine artifact; use trusted copy | Skip checksum/signature verification |
| Backup creation timeout | Record `UNKNOWN`/`FAILED`; bounded retry and reconcile | Report "backup protected" before persistence |
| Storage/vault full | Alert, manage capacity, protect mandatory recovery | Disable encryption or retention |
| Retention deletion fails | Alert on overdue copies and check permissions | Mark `DESTROYED` while objects survive |
| Key rotation fails | Keep key history per policy and remediate | Delete old key immediately, breaking backups |
| Restore worker crashes | Idempotent cleanup/restart; zero public exposure | Open dev endpoints onto unverified snapshots |
| Replication partitioned | Report replica lag; never claim all regions synced | Equate local success with global sync |
| Test env sends webhooks/emails | Block egress; remediate and log incident | Call live providers "for a quick test" |
| Partial privacy replay failure | Block promotion; preserve evidence and repair | Promote with unerased records |
| Retention/hold conflict | Escalate to authorized policy review | Arbitrarily drop holds or keep forever |
| Cross-region restore denied | Use approved target or fix policy | Temporarily disable residency guardrails |

### 19.2. Never Sacrifice Confidentiality for RTO

During urgent DR, teams may feel tempted to spin up production copies on public VMs or external storage to recover fast. Dropping egress or access controls can cause greater exposure than the original outage.

Pre-build **automated isolated restores + pre-approved JIT grants + current privacy-state replay**. When a control truly cannot run, follow a documented risk assessment and authority sign-off—never let emergencies erase all boundaries.

### 19.3. Fail-Closed Can Slow Availability

A fail-secure privacy gate can delay promotion. To limit availability impact:

- Replicate the **privacy state ledger** independently.
- Drill ledger availability during DR exercises.
- Optimize automated replay and verification speed.
- Use a granular **readiness gate** with explicit checks rather than an unverified boolean.
- Design degraded modes avoiding un-reconciled stale data where business logic permits.

**Never "solve" privacy delays by opening all data by default when controls fail.**

### 19.4. Correctness Under Retries and Partial Failures

When restore jobs retry, distinguish phases:

```text
RESTORE_SNAPSHOT_COMPLETED
PRIVACY_REPLAY_IN_PROGRESS
PRIVACY_REPLAY_COMPLETED
INDEX_REBUILD_COMPLETED
PROMOTION_NOT_YET_APPROVED
```

Losing connectivity after a step does not mean that step never ran. Use stable restore job IDs, conditional state transitions, idempotent reconciliation, and evidence refs instead of spawning endless duplicate copies on every timeout.

## 20. Cross-Tenant and Multi-Tenant Backups

### 20.1. Full Database Snapshots Usually Mix Tenants

Runtime APIs may restrict actors to tenant A's documents, yet a **shared database backup** holds tenants A, B, C, and system records together. Letting backup readers download the full snapshot causes a **massive scope expansion** over normal authorization.

### 20.2. Architectural Options

| Option | Strengths | Limitations |
| --- | --- | --- |
| Shared encrypted DB snapshot | Simple, full-system recovery | Hard to export/delete/restore per tenant; large blast radius |
| Per-tenant logical backup | Easy tenant scoping and restore | Higher cost, consistency, and shared-schema complexity |
| Per-class partitioned backup | Retention/keys matched to sensitivity | Needs cross-table transaction and dependency management |
| Per-tenant encryption keys | Shrinks blast radius; sometimes aids erasure | Fails if shared WAL/indexes/metadata still hold PII |
| Shared snapshot + isolated selective restore | Flexible if tooling supports it | Risk of cross-tenant leaks into restore sandboxes |

Not every app needs per-user backups if storage models disagree; pick based on **tenant isolation, recovery targets, erasure feasibility, and cost**.

### 20.3. Selective Restore Is Not Automatically Safe

An SRE restoring tenant A from a shared snapshot may still decrypt the entire DB. Keep the **restore backend** inside a protected boundary, filter outputs by authoritative tenant scope, verify exported datasets, and audit everything. Never hand raw global backups to tenant admins and ask them to filter.

### 20.4. Tenant Offboarding Must Address Related Copies

When a tenant terminates contracts:

- Identify all tenant-owned production and derived stores.
- Review snapshot/backup retention and valid exceptions.
- Prevent tenant data resurrection when restoring other tenants.
- Revoke access tokens, credentials, exports, and signed links.
- Track provider/region copies and deletion evidence.
- Communicate accurately **what was processed and remaining limits** per policy.

### 20.5. Avoid Cross-Tenant Keys and Metadata Disclosure

Backup manifests embedding tenant names in paths reveal customer lists to unauthorized readers. Use opaque backup IDs and protected catalogs. Key grants must never let one tenant admin unwrap a global backup key simply to access their own tenant's backup.

## 21. Secrets, Tokens, and Stale Configurations in Copies

### 21.1. Backups Can Hold Expired or Unrevoked Credentials

Sensitive secrets often caught in backups:

- Database passwords in config tables.
- API keys saved in system settings.
- Session and refresh tokens.
- Private signing keys or encrypted key material.
- Cloud instance identity caches.
- Webhook secrets or external provider credentials.
- Test or legacy passwords inside SQL dumps.

Many secrets **belong in dedicated secret services rather than database backups**, though secret services need their own recovery plans.

### 21.2. Restoring Stale Credentials Is a Severe Risk

Restored app configs might contain:

```text
PAYMENT_PROVIDER_API_KEY=old-production-secret
EMAIL_WEBHOOK_TARGET=production-user-list
OAUTH_SIGNING_KEY=retired-but-still-accepted-key
```

If test environments allow network egress, restored code calls real providers. If rotated keys reappear from snapshots, old **authentication paths may reopen** outside current policy.

### 21.3. Secret Re-Provisioning

Post-restore:

1. Never auto-activate old application secrets from snapshots.
2. Inject **environment-specific** credentials from current authorities.
3. Revoke/rotate affected keys if incidents warrant.
4. Validate trust anchors, key versions, and revoked tokens.
5. Keep outbound providers blocked until approved.
6. Audit secret reads/decryptions without logging plaintext.

### 21.4. Never Delete Backup Keys Before Checking Dependencies

Deleting keys can render data permanently unreadable, including data needed for recovery or mandatory retention. Manage key lifecycles alongside backup manifests, retention classes, and recovery drills. On compromise, evaluate blast radius and rotate/rewrap within platform capabilities instead of blindly deleting keys.

## 22. TypeScript Example: Restore Authorization and Privacy Gates

### 22.1. Request Contracts

```ts
type VerifiedOperator = Readonly<{
  id: string;
  workloadOrUser: "user" | "workload";
  organizationScope: string;
}>;

type BackupRef = Readonly<{
  id: string;
  datasetClass: string;
  sourceRegion: string;
  policyVersion: number;
  cutoffSequence: number;
  backupDigestRef: string;
}>;

type RestoreIntent = Readonly<{
  backupId: string;
  targetEnvironmentId: string;
  requestedPurpose: "DISASTER_RECOVERY" | "RESTORE_TEST";
  incidentOrChangeId: string;
  idempotencyKey: string;
}>;

type AuthorizedRestore = Readonly<{
  restoreJobId: string;
  backup: BackupRef;
  targetEnvironmentId: string;
  scope: string;
  grantRef: string;
  expiresAt: string;
}>;
```

These types describe design only. Never deserialize `VerifiedOperator` from user-submitted JSON; verify it via **runtime authentication**.

### 22.2. Admission Never Trusts Request Claims

```ts
async function requestRestore(
  actor: VerifiedOperator,
  intent: RestoreIntent
): Promise<{restoreJobId: string}> {
  const backup = await catalog.findVerified(intent.backupId);
  if (!backup) throw new NotFoundError();

  const target = await recoveryEnvironments.requireApprovedTarget(
    intent.targetEnvironmentId,
    backup.datasetClass,
    backup.sourceRegion
  );

  const decision = await restorePolicy.requireAllowed({
    actor,
    action: "backup.restore",
    backup,
    target,
    purpose: intent.requestedPurpose,
    caseRef: intent.incidentOrChangeId
  });

  const grant = await approvalAuthority.requireCurrentBoundApproval({
    actor,
    decision,
    backupId: backup.id,
    targetEnvironmentId: target.id,
    caseRef: intent.incidentOrChangeId
  });

  return await restoreJobLedger.atomicReserveAndEnqueue({
    actor,
    intent,
    backup,
    target,
    grant,
    isolationRequired: true,
    privacyReconciliationRequired: true
  });
}
```

**Architectural pseudocode:** `catalog`, `recoveryEnvironments`, `approvalAuthority`, and `restoreJobLedger` are undefined placeholders requiring real implementation and testing. Mandatory audits, quotas, callbacks, and exception policies are also required. Security **fails** if a REST handler calls this function while another CLI or queue path calls cloud restore APIs directly.

### 22.3. Execution-Time Revalidation

```ts
async function executeRestoreJob(jobId: string): Promise<void> {
  const job = await restoreJobLedger.claimByWorkerIdentity(jobId);

  await restorePolicy.requireValidExecutionGrant({
    workloadIdentity: runtimeIdentity.verifiedWorkload(),
    grantRef: job.grantRef,
    backupId: job.backup.id,
    targetEnvironmentId: job.targetEnvironmentId,
    currentTime: trustedClock.now()
  });

  const snapshot = await backupVault.verifyAndOpenInIsolation({
    backup: job.backup,
    targetEnvironmentId: job.targetEnvironmentId
  });

  const ledger = await privacyLedger.fetchTrustedChangesAfter({
    datasetClass: job.backup.datasetClass,
    cutoffSequence: job.backup.cutoffSequence
  });
  await privacyLedgerVerifier.requireIntegrityAndFreshness(ledger);

  const result = await privacyReplay.applyIdempotently({
    isolatedSnapshot: snapshot,
    events: ledger.events,
    targetWatermark: ledger.highWaterMark
  });
  if (!result.complete) {
    await restoreJobLedger.blockPromotion(jobId, result.reasonCode);
    throw new PrivacyReconciliationError(result.reasonCode);
  }

  await restoreSafetyVerifier.requireAllGates({
    jobId,
    snapshot,
    privacyWatermark: ledger.highWaterMark,
    egressBlocked: true,
    oldCredentialsDisabled: true
  });

  await restoreJobLedger.markReadyForIndependentPromotionApproval(jobId);
}
```

This is not a standalone executable program. Crucially, every `require...` check must verify **authority, versions, scope, and freshness**, block unauthorized workers, and never promote when `result.complete=false`. In live DR, handle **new events arriving in the privacy ledger during replay**: create a consistent barrier/freeze or replay up to an approved watermark at promotion time to prevent races with new deletion requests.

### 22.4. Never Trust a `privacyReplayed=true` Boolean

Anti-pattern:

```ts
// UNSAFE: Caller self-asserts privacy checks ran.
if (req.body.privacyReplayed === true) {
  return promoteRestoredDatabase(req.body.targetId);
}
```

Promotion must require **verified attestation/state** from an independent controller matching the exact restore job, watermark, dataset, target, and policy version. A caller-written record is never proof.

## 23. SQL: Handling Tombstones and Data Versions Post-Restore

### 23.1. Illustrative Active Data Table

```sql
CREATE TABLE customer_profiles (
  subject_ref       text PRIMARY KEY,
  tenant_ref        text NOT NULL,
  display_name      text,
  email_ciphertext  bytea,
  active            boolean NOT NULL DEFAULT true,
  data_version      bigint NOT NULL DEFAULT 1
);
```

This is a **simplified model**. Real schemas involve attachments, join tables, search indexes, and constraints; `email_ciphertext` is just a column name, not proof of sound encryption.

### 23.2. Applying Deletion by Subject Scope

```sql
-- Example inside an isolated restore transaction;
-- :verified_subject_ref must come from the trusted privacy ledger,
-- NEVER from an arbitrary request body.
UPDATE customer_profiles
SET active = false,
    display_name = NULL,
    email_ciphertext = NULL,
    data_version = data_version + 1
WHERE subject_ref = :verified_subject_ref
  AND tenant_ref = :verified_tenant_ref
  AND active = true
RETURNING subject_ref, data_version;
```

**Never mistake setting NULL via UPDATE for comprehensive physical deletion.** Data may survive in old DB pages, WALs, indexes, replicas, snapshots, or logs. Where policy mandates physical deletion, apply storage-appropriate cleanup. This SQL illustrates **reapplying privacy state to recovered active datasets prior to serving**.

### 23.3. Tracking Watermarks and Idempotency

```sql
CREATE TABLE privacy_replay_progress (
  restore_job_id       text NOT NULL,
  dataset_class        text NOT NULL,
  applied_sequence     bigint NOT NULL,
  verified_at          timestamptz NOT NULL,
  PRIMARY KEY (restore_job_id, dataset_class)
);

-- Inside a protected transaction/coordinator:
-- apply each trusted privacy event in sequence, then
-- atomically commit per-job progress to the same boundary.
```

Never allow CLI operators to pass `applied_sequence=999999` to skip events. Progress state must originate from the **trusted replay controller** with integrity/high-water mark checks and logging. A single DB transaction never covers object storage, index rebuilds, or external provider side effects on its own.

### 23.4. Rebuilding Derived Stores

If the main DB marks a user deleted while search indexes still return their name/email, privacy reconciliation is incomplete. Always:

- Rebuild or invalidate search indexes.
- Invalidate caches and CDN copies per capability/policy.
- Process object versions, attachments, and output artifacts.
- Revoke sessions, access grants, and old signed URLs.
- Inspect downstream jobs, queues, and provider stores.

Define **completeness for the exact recovery scope**, document unaddressed stores, and block promotion if mandatory preconditions fail.

## 24. Privacy Testing Matrix for Backups

Tests must prove **not just that backups exist**, but also right data, right scope, right retention, right access controls, recoverability, and **zero resurrection of disallowed data**.

### 24.1. Negative Tests: Permissions, Scope, Retention, and Deletion

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | Viewer calls `ListAllBackups` | `DENY`; zero tenant/dataset names leaked |
| 2 | Write-only app service tries to decrypt backup | Blocked by KMS/IAM |
| 3 | App runtime tries downloading raw full DB snapshot | Denied |
| 4 | Operator self-asserts `approved=true` in restore request | No authoritative grant → `DENY` |
| 5 | Operator changes target region post-approval | `DENY` or requires re-approval |
| 6 | Operator restores tenant A backup into unapproved account | Target/tenant policy `DENY` |
| 7 | Compromised RCE service tries altering retention lifecycle | Blocked by control plane / SoD |
| 8 | Restore worker uses wrong-audience credential | `DENY` |
| 9 | Approval expired or revoked | Restore neither created nor started |
| 10 | Developer downloads prod backup for local testing | Blocked by policy; attempt audited |
| 11 | Out-of-scope catalog reader | Sees no sensitive metadata |
| 12 | Backup download URL leaks into logs/tickets | Caught by schema/secret scanner; scope bounded |
| 13 | KMS decrypt grant overly broad post-rotation | Caught by IAM/policy tests |
| 14 | Key admin self-grants plaintext backup read | Caught by SoD / effective-permission tests |
| 15 | Plaintext backup written to shared temp folder | File-permission/cleanup test `FAIL`s |
| 16 | Backup job configured for unapproved region | Admission `DENY` |
| 17 | Replication picks new default region | Policy-drift alert and transfer block |
| 18 | Restore staging opens public network endpoint | Egress/ingress isolation check `FAIL`s |
| 19 | Restored worker emails real customers | Blocked by egress policy |
| 20 | Restored app uses old API key against provider | Old credentials disabled; zero side effects |
| 21 | Snapshot holds deleted user; ledger has post-cutoff event | Re-deletion mandatory before promotion |
| 22 | Restore controller skips one deletion event | Watermark/coverage check `FAIL`s |
| 23 | Privacy ledger rolls back with snapshot | Independent ledger/anchor detects or blocks |
| 24 | Ledger unavailable during DR | Sensitive data blocked from promotion |
| 25 | Ledger receives new event mid-replay | Promotion barrier/reconciliation resolves race |
| 26 | Replay same event twice | Idempotent; other records untouched |
| 27 | Privacy request applied only to profile DB | Derived index/object scans catch gaps |
| 28 | Current object deleted while noncurrent version survives | Inventory/lifecycle check detects |
| 29 | PITR/WAL holds deleted records | Retention/restore reconciliation handles per design |
| 30 | Valid legal hold blocked from premature lifecycle purge | Policy gate blocks and audits |
| 31 | Expired legal hold leaves backup kept forever | Lifecycle review / over-retention alert |
| 32 | Full backup deleted while incremental chain depends on it | Dependency/restore-test gate blocks |
| 33 | Backup tampered and internal checksum updated | Trusted signature/manifest check detects |
| 34 | Backup swapped with older validly signed snapshot | Caught by high-water mark & approved recovery-point check |
| 35 | Backup file spoofs `keyId`/`algorithm` | KMS/trusted manifest validation `FAIL`s |
| 36 | Restore uses wrong classification retention | Blocked by policy/owner review |
| 37 | User privacy state `CORRECTED` post-snapshot | Restore reapplies correction |
| 38 | User withdrew consent post-snapshot | Processing restriction/purpose enforced |
| 39 | Restore revives revoked admin privileges | Security-state reapplication blocks |
| 40 | Restore resurrects expired user sessions | Sessions invalidated / untrusted |
| 41 | Restore test copy exceeds TTL with lingering volumes/buckets | Cleanup alert and evidence |
| 42 | CI artifact contains SQL backup dump | Data-leak gate detects/blocks |
| 43 | Analyst queries backup for marketing | Purpose/authorization `DENY` |
| 44 | Signed backup URL has overly wide TTL | Config/policy test blocks |
| 45 | Failed restore job marked `SUCCESS` on dashboard | Outcome validation `FAIL`s |
| 46 | Backup encryption key lost prior to retention expiry | Recovery/key lifecycle test `FAIL`s |
| 47 | Backup expires while replica lingers | Detected by replica inventory/deletion reconciliation |
| 48 | Compromised worker deletes both primary and backups | Independent vault/SoD/immutability limits blast radius |
| 49 | Tenant A requests selective restore from shared snapshot | Tenant output scoping / isolation blocks B leakage |
| 50 | Logs embed user email inside object path | Blocked by metadata minimization / PII scanner |
| 51 | New policy shortens retention without reviewing legacy copies | Versioned review / migration test checks |
| 52 | Deletion verifier reads from stale snapshot | Alert on mismatch with trusted external privacy state |
| 53 | Restore controller injects arbitrary watermark | Blocked by authority / protected-ledger checks |
| 54 | Encrypted backup grants broad key access to support | Effective-permission review `FAIL`s |
| 55 | Restore copy left behind on developer VM | Discovery/catalog + TTL/cleanup alert |
| 56 | Provider confirms current object deleted without version proofs | Prohibits claiming complete destruction |
| 57 | Tenant A user accesses platform-wide backup manifest | Catalog access scope `DENY` |
| 58 | Automated DR failover skips privacy reconciliation | Readiness gate blocks promotion |
| 59 | Integrity verifier crashes while failure metric reads zero | Heartbeat/freshness alert fires |
| 60 | Policy allows unapproved actor to delete held object | Actual storage/IAM test `FAIL`s |

### 24.2. Positive Tests

1. Backups created on schedule with encryption, scoped datasets, and verified manifests.
2. Valid backup restores meet RPO/RTO targets inside approved sandboxes.
3. Restores decrypt backups strictly using authorized workers with audited JIT decrypt grants.
4. Retention-bounded backup classes purge on time absent valid holds, including replicas/versions per storage semantics.
5. Properly authorized legal holds preserve needed backups and release with audit trails.
6. Deletion events after backup cutoff replay before restored environments serve traffic.
7. Repeated privacy replay runs produce zero duplicate side effects or subject resurrections.
8. Restrictions and consent withdrawals reapply within policy scope.
9. Older backups remain decryptable and restorable after valid key rotations.
10. Restore test environments auto-delete after TTL, including temp volumes and artifacts.
11. Security auditors inspect authorized evidence without viewing unnecessary raw credentials/PII.
12. Tenant A selective restore exports A's data with zero Tenant B leakage.
13. Restores block with full incident alerts when trusted ledgers lack required high-water marks.
14. Valid policy edits pass review and roll out exact expected versions.
15. Single-region/account loss preserves sufficient backups, ledgers, and key history within threat models.
16. Deletion inventory accurately reports active, backup-held, expired, and unresolved states.

### 24.3. Verify Real Side Effects, Not Just HTTP Status

`POST /restore -> 403` does not prove no restore happened if the backend **provisioned a volume before checking permissions**.

Tests must assert:

- Zero temporary decrypted volumes created.
- Zero unintended restore jobs or KMS decrypt calls.
- Zero object reads or replications into unapproved regions.
- Zero live notifications or provider calls from restored apps.
- Zero production promotion while privacy gates fail.
- Zero PII copies leaked into logs, metrics, or CI artifacts.

### 24.4. Fault Injection Checkpoints

```text
T1: After AuthZ, before backup policy validation
T2: After snapshot persistence, before manifest integrity verification
T3: After encryption, before upload/replication ACK
T4: After backup persist, before catalog commit
T5: While retention job runs right as a legal hold is issued
T6: After restore grant approval, before KMS decrypt
T7: After decrypt, before sandbox isolation verification
T8: After snapshot recovery, before privacy ledger fetch
T9: After fetching ledger, before replaying deletion events
T10: Privacy ledger receives a new event between replay and promotion
T11: After replay, before index/cache rebuild
T12: After privacy gate PASS, before production promotion
T13: After promote, before audit completion receipt
T14: Concurrent key rotation and backup restore
T15: Region outage paired with control-plane account partition
T16: After primary object expiry/deletion, before replica/version cleanup
```

At every checkpoint, verify **failure state, retry/idempotency, cleanup, and privacy invariants**. Never default to `RECOVERED_OK` when policy reapplication completeness is unknown.

### 24.5. Mutation Tests

Inside an authorized sandbox, temporarily inject:

- Granting app roles broad `DownloadBackup` or `kms:Decrypt`.
- Removing the target-region allowlist.
- Replacing grant verification with `req.body.approved`.
- Skipping privacy replay before promotion.
- Recording `applied_sequence` before DB commit.
- Dropping a deletion tombstone while verifiers still report PASS.
- Skipping stale admin grant checks post-restore.
- Sharing one encryption key across unapproved environments.
- Changing lifecycle retention to never-expire.
- Dropping noncurrent object version cleanup checks.
- Enabling public egress on restore sandboxes.
- Disabling verifier heartbeats and privileged access audits.

Test suites and policy gates must **catch every mutation** violating its invariant. Never run mutations against production or unauthorized real customer data.

## 25. TypeScript Integration Tests: Backups and Privacy Reconciliation

### 25.1. Blocking Snapshot Promotion When Privacy State Is Missing

```ts
describe("backup restore privacy gate", () => {
  it("blocks promotion if deletion ledger is unavailable", async () => {
    const operator = await fixtureAuthorizedDrOperator();
    const backup = await fixtureBackupContaining("subject-17");
    const job = await restoreFixture.requestIsolatedRestore({
      actor: operator,
      backupId: backup.id,
      targetEnvironmentId: "isolated-dr-env"
    });

    await privacyLedgerSandbox.injectUnavailable();
    await restoreWorkerSandbox.run(job.id);

    const state = await restoreJobLedger.get(job.id);
    expect(state.privacyReconciliation).not.toBe("PASSED");
    expect(await productionRouting.isServing(job.id)).toBe(false);
    expect(await restoreSandbox.isExternallyReachable(job.id))
      .toBe(false);
  });

  it("reapplies post-snapshot deletion before promotion", async () => {
    const operator = await fixtureAuthorizedDrOperator();
    const backup = await fixtureBackupAtSequence(100);
    await privacyLedgerFixture.appendVerified({
      sequence: 105,
      subjectRef: "subject-17",
      action: "ERASE_PROFILE"
    });

    const job = await restoreFixture.requestIsolatedRestore({
      actor: operator,
      backupId: backup.id,
      targetEnvironmentId: "isolated-dr-env"
    });
    await restoreWorkerSandbox.run(job.id);

    const restoredProfile = await restoreSandbox.querySubject(
      job.id, "subject-17"
    );
    expect(restoredProfile.active).toBe(false);
    expect(restoredProfile.emailCiphertext).toBeNull();
    expect(await restoreJobLedger.appliedLedgerSequence(job.id))
      .toBeGreaterThanOrEqual(105);
  });
});
```

These are **integration test pseudocode**; real fixtures, sandbox APIs, and schemas depend on the target system. `toBeNull()` verifies only part of a profile; full verification must span object storage, indexes, sessions, consent, ACLs, and derived copies per target scope.

### 25.2. Testing Decryption Permissions and Target Regions

```ts
it("rejects a restore to an unapproved region without side effects", async () => {
  const actor = await fixtureAuthorizedDrOperator();
  const beforeDecrypts = await kmsAudit.countDecryptCalls();
  const beforeVolumes = await restoreSandbox.countVolumes();

  await expect(
    backupApi.as(actor).requestRestore({
      backupId: "backup-opaque-817",
      targetRegion: "unapproved-region-Z",
      incidentId: "incident-901",
      approved: true
    })
  ).rejects.toMatchObject({ status: 403 });

  expect(await kmsAudit.countDecryptCalls()).toBe(beforeDecrypts);
  expect(await restoreSandbox.countVolumes()).toBe(beforeVolumes);
});
```

This is a sample test, not standalone runnable code. Counting KMS calls only works cleanly inside an isolated sandbox, not across busy shared cloud accounts. Provider errors/timeouts may leave `UNKNOWN` states requiring reconciliation rather than assuming zero side effects.

### 25.3. Testing Against Real Accounts and Roles

Mocks cannot prove that IAM policies, KMS grants, or WORM deletion semantics are enforced by cloud providers. Security/integration validation suites should run against authorized **test accounts, regions, and buckets using synthetic data and real principal roles**, bounded by cost/quota caps, cleanup routines, and kill switches.

## 26. Monitoring and Metrics for Privacy-Safe Recovery

### 26.1. Operational Signals Worth Tracking

| Signal | Meaning |
| --- | --- |
| Last successful verified backup | Are recovery points protected? |
| Backup coverage per dataset | Is any mandatory dataset missed? |
| Snapshot integrity verification failures | Corruption, tampering, or serializer bugs |
| Restore drill success and duration | Capability to meet RTO/RPO |
| Backup objects over retention | Over-retention privacy risk |
| Replica lag / location policy drift | Cross-region or availability exposure |
| Unauthorized decrypt/restore attempts | Exfiltration or privilege abuse |
| Active legal holds by policy class | Explains extended retention |
| Restore sandbox older than TTL | Lingering test copies |
| Privacy ledger latest trusted watermark | Tracks current deletion/correction state |
| Restore applied watermark vs. trusted watermark | Detects incomplete replay |
| Promotion blocked on privacy gate | Confirms fail-secure operation |
| Key versions approaching retirement | Prevents breaking needed backup decryption |
| Provider/vendor deletion evidence gaps | Unverified copy destruction |
| Backup catalog reader/export activity | Detects anomalous enumeration |
| Deletion request backlog and reconciliation lag | Measures lifecycle responsiveness |

### 26.2. Minimal Yet Investigable Logging

Events can include opaque `backupId`, verified actor, purpose, target environment, region policy version, decision, and outcome. Never log raw snapshots, user emails, full connection strings, or KMS plaintext material.

Never use `subjectRef` or `backupId` as high-cardinality metric labels. Keep details in secured audit stores and limit metric labels to bounded dimensions like `backupClass`, `outcome`, `environment`, and `reasonFamily`.

### 26.3. "Zero Errors" Dashboards Can Mislead

If restore verifiers or privacy ledger reconcilers died silently, `verification_failures=0` means nothing. Monitor **heartbeats, last successful run, checkpoint freshness, expected inventory counts, and SLOs**.

### 26.4. When a Copy Exceeds Retention

Every backup past retention requires an owner and resolution case:

```text
OVER_RETENTION_DETECTED
  -> VERIFY hold/dependency/copy inventory
  -> IF legitimate hold: document authority and review
  -> ELSE: schedule controlled deletion
  -> VERIFY all scoped replicas/versions and update ledger
  -> AUDIT outcome
```

Never drop holds blindly without verifying authority, nor slap "legal" onto every backup to freeze lifecycles forever.

### 26.5. Privacy KPIs Do Not Replace Impact Assessments

Reducing backup copies or cutting retention lowers exposure, yet breaking legitimate recovery is a bad trade-off. Balance **verifiable recoverability, exposure surface, privacy request handling, and retention obligations**.

## 27. Practice Exercise: Backup Resurrects Deleted Customer in Multi-Tenant SaaS

### 27.1. Starting Architecture

A multi-tenant SaaS platform managing profiles and attachments uses:

```text
Web / Mobile
     |
     v
Application API --- Customer Profile DB --- PostgreSQL backups
     |                  |                     (full weekly, PITR daily)
     |                  |
     +---> Object Storage (attachments + object versions)
     |                        |
     |                        +-- cross-region replication
     |
     +---> Search Index / Analytics Warehouse
     |
     +---> Privacy Request API

Backup Controller:
  - production service account with broad IAM/KMS grants
  - copies DB snapshots to bucket in another account
  - keeps backups without effective expiry
  - metadata includes tenant and user email in object names

Support/Engineering:
  - can download backup for debugging
  - restores production data to shared staging account
  - staging can send email/webhooks to real customers

Disaster Recovery:
  - restores database from last valid snapshot
  - promotes endpoint when DB health check passes
  - no post-restore deletion/consent reconciliation
```

### 27.2. Incident Discovery

On Day 1, `subject-17` requests profile deletion; production DB rows are deleted and the API returns success. On Day 5, an older snapshot is restored after an incident. The deleted user reappears with email address and session metadata; a scheduled job emails them automatically.

Additional findings:

1. DB backups mix 300 tenants in one archive.
2. Old snapshot object versions survive without noncurrent lifecycle rules.
3. Production applications directly use the KMS backup key.
4. Support staff can trigger staging restores without approval.
5. Staging has outbound network access to production email/providers.
6. Retention lacks an owner and was extended indefinitely.
7. Backups replicate to a region outside the data residency policy.
8. Restore jobs log only `Restored successfully` with no subject/ledger coverage.
9. User deletions write solely to a column in the primary DB, not an independent privacy ledger.
10. Post-restore, an admin account revoked last month regains permissions.
11. Backup object paths embed user email and classification.
12. Provider-managed snapshots are missing from the inventory.
13. Test restored volumes sit abandoned for 90 days.
14. SQL dumps embed plaintext rotated provider secrets.
15. Backup archives have checksums, yet manifests/hashes sit in the same bucket under the same IAM role.
16. Old backups were never tested for decryption after key rotation.
17. Backup deletion workflows ignore replicas.
18. A legal hold sits in a ticket lacking authority records.
19. Zero evidence exists showing who read raw backups.
20. CI pipelines can export backups to arbitrary locations.

### 27.3. Architecture Tasks

1. Draw **data flows and trust boundaries** across primary DB, snapshots, WAL, object versions, replicas, staging, privacy ledger, KMS, and providers.
2. List **PII and secrets** residing in each store; assign owner, purpose, and retention class.
3. Distinguish **backups, replicas, PITR, archives, exports, and restore test copies** in the inventory.
4. Propose data minimization: what can be excluded from backups, and how does exclusion impact RPO/RTO?
5. Design backup policies by class, region, expiry, and holds, plus actual enforcement checks.
6. Design IAM roles for backup writer, restore worker, KMS key admin, retention controller, privacy reviewer, and independent auditor.
7. Identify permissions letting an app RCE download raw full backups and remove them.
8. Design encrypted backup/key scopes and assess key rotation/compromise impact.
9. Define an **isolated recovery** environment and network/provider egress controls.
10. Design an independent deletion ledger for `subject-17`, including high-water mark, scope, and retention.
11. Diagram re-deletion/restriction reconciliation when restoring snapshots predating erasure requests.
12. Define promotion gates: which checks must PASS before serving production?
13. Handle historical admin grants, sessions, consent, and webhook credentials during restore.
14. Design safe selective tenant restore without handing global snapshots to tenant admins.
15. Propose handling for expired backups, old object versions, replicas, and legal holds.
16. Design backup manifest/integrity verification and anti-rollback protection against stale snapshots.
17. Design access audits, restore outcome audits, and alerts for over-retention or ledger gaps.
18. Write 12 negative tests, 6 positive tests, and at least 4 fault-injection checkpoints.
19. Write an ADR explaining trade-offs between WORM ransomware defense and erasure/retention minimization.
20. Prove the design still meets **recovery objectives** rather than locking permissions down until nobody can recover.

### 27.4. Solution Direction: Data Flows and Roles

```mermaid
flowchart TB
    PROD["Production system / verified DSR workflow"]
    DB[("Primary DB + object store")]
    BACKUP["Backup controller<br/>write-only policy scope"]
    VAULT[("Encrypted immutable vault<br/>approved retention + region")]
    REPLICA[("Independent approved DR copy")]
    PRIV[("Protected privacy-state ledger<br/>separate recovery domain")]
    APPROVE["DR approval / JIT"]
    REC["Isolated restore sandbox"]
    REPLAY["Privacy + security reconciliation"]
    PROMOTE["Production promotion gate"]
    AUD[("Independent security audit")]

    PROD --> DB
    PROD --> PRIV
    DB --> BACKUP
    BACKUP --> VAULT
    VAULT --> REPLICA
    APPROVE --> REC
    VAULT --> REC
    PRIV --> REPLAY
    REC --> REPLAY
    REPLAY --> PROMOTE
    BACKUP -. "backup events" .-> AUD
    APPROVE -. "approval/access" .-> AUD
    REPLAY -. "verification result" .-> AUD
```

**Storage:** Production apps hold neither `BackupReadAll` nor `kms.DecryptBackupKey`. Backup writers write strictly to approved vaults; restore workers receive grants scoped to exact snapshot, target, and case. External anchors/manifests protect integrity per threat model.

**Retention:** Each dataset/class carries a bounded policy—never "keep forever." Lifecycles handle old versions, replicas, and recovery copies; legal holds require authority and review. Do not attempt impossible row-level edits inside full WORM backups if policy allows bounded retention; instead pair **short bounded backup retention + controlled restore re-deletion**, reviewed by accountable teams.

**Privacy state:** DSR workflows emit events when deletions, corrections, or opt-outs take effect into a ledger whose high-water mark lives independently of restored snapshots. Post-restore, controllers replay events past the cutoff, rebuild derived stores, confirm `user-17` stays inactive, revoke old grants, and block provider egress until verified.

**Audits:** Every `backup.restore/decrypt/export/retention.change` logs verified actor, purpose, scope, approval, decision, and outcome. Test restore evidence captures watermarks, pass/fail results, and cleanup proofs—never raw data or keys.

### 27.5. Residual Risks to Document

- Shared pages or transaction logs inside WORM backups retain historical rows until lock expiry.
- The ledger can be incomplete if deletion requests fail mid-commit; requires request-state management and validation.
- Providers may retain contractual copies/metadata outside direct control; document and obtain appropriate evidence.
- DR promotion can stall if the privacy ledger is unreachable; invest in ledger resilience and automated replay.
- Simultaneous compromise of keys or privileged cloud accounts bypasses controls; maintain SoD, alerts, and independent recovery material.
- Restored data can leak outside sandboxes if egress/network policies drift; test runtime behavior rather than relying solely on IaC reviews.

## 28. Roadmap to Upgrade Existing Backup Systems

### 28.1. Immediate Priorities

**Step 1 — Real inventory.** Map where backups, versions, replicas, provider-managed copies, staging restores, CI artifacts, and local dumps live. Classify PII/secrets and assign owners.

**Step 2 — Cut overly broad read/export access.** Separate application credentials from backup decrypt/restore rights; audit IAM inheritance and arbitrary restore targets.

**Step 3 — Lock down restore environments.** All test restores require isolated sandboxes, blocked outbound provider calls, TTLs, and synthetic data wherever viable.

**Step 4 — Policy-driven retention.** Define owned, approved classes, regions, copy counts, holds, and lifecycle rules without prematurely wiping needed recovery backups.

**Step 5 — Protect keys.** Enforce encryption, versioned key custody, separate backup/restore roles, rotation, and recovery proof.

### 28.2. Transforming Deletion and Restore Processes

**Step 6 — Build the privacy state ledger.** Establish authoritative intake, minimal subject refs, high-water marks, rollback isolation, retention, and access controls.

**Step 7 — Fix active/derived deletions.** Refactor deletion workflows for per-target progress, correction propagation, and honest completion criteria.

**Step 8 — Wire the restore controller.** Automatically reapply post-cutoff privacy/security state inside isolation with idempotency and explicit pending handling.

**Step 9 — Enforce promotion gates.** Block production cutover if the ledger is unavailable, replay is incomplete, old admin grants/secrets remain active, or sandbox isolation fails.

**Step 10 — Run DR drills.** Restore old backups containing deleted users; verify zero resurrected profiles/sessions, zero outbound emails, and zero cross-scope leaks.

### 28.3. Hardening Storage, Audits, and Operations

**Step 11 — Protect backup integrity.** Use manifests, authenticated encryption, and independent trusted signatures/checkpoints to catch corruption, tampering, and stale-snapshot rollbacks.

**Step 12 — Isolate the control plane.** Enforce effective privilege separation across backup writers, restore/decrypt operators, privacy reviewers, KMS admins, retention admins, and audit verifiers.

**Step 13 — Observability.** Track backup health, RPO/RTO, over-retention, unauthorized reads, restore ledger coverage, key lifecycles, and sandbox cleanup.

**Step 14 — Legacy cleanup.** Retire shared plaintext SQL dumps, ad-hoc dev restores, legacy backup endpoints, and unmanaged support exports, archiving cleanup evidence.

**Step 15 — Review and roll out.** Pilot in sandboxes with synthetic data, validate in real cloud accounts, measure impact on recovery targets, then roll out per class/region.

### 28.4. Rollbacks Must Not Reopen Vulnerabilities

When a new backup policy malfunctions, roll back to a **previously approved version** with bounded IAM/region/retention—never hand apps `BackupAdmin` or disable KMS. If the privacy ledger fails, never flip promotion gates open by default; recover the ledger or follow pre-designed, authority-approved fallbacks.

### 28.5. Historical Backups Cannot Rewrite the Past

If legacy backups lack provenance/integrity or contain raw tokens, signing manifests today only proves **contents from the signing point forward**, never that nobody read/modified them earlier or that no prior copies exist.

Document **legacy evidence gaps**, restrict access, rotate exposed credentials, and retire legacy copies under an approved migration policy.

## 29. Sample Architecture Decision Record (ADR)

```text
ADR-143: Privacy-safe backup retention and restore reconciliation

Context:
- Multi-tenant SaaS holds profile PII, attachments, audits, and object versions.
- Full/incremental/PITR backups can retain records deleted in production.
- Immutable backups defend against ransomware yet resist per-record deletion.
- DR restores from older snapshots can revive deleted PII, revoked permissions,
  old sessions, rotated webhook secrets, or changed consent states.
- Over-broad restore credentials, default region replication, and test restores
  risk replicating PII outside approved boundaries.

Goals:
- Meet business RPO/RTO and verify recoverability.
- Minimize and protect personal data across creation, storage, replication,
  key usage, reads/restores, expiry, and deletion.
- Never serve erased/restricted data violating current privacy state after
  restoring historical snapshots.
- Prevent unauthorized downloading, decrypting, or restoring of full backups.
- Maintain accountable owners and evidence for retention, holds, regions, and vendor copies.
- Protect backup metadata, logs, manifests, and restored copies equally.

Decision:
- Maintain a data/backup inventory by dataset, classification, purpose,
  retention, regions, key custody, copies, restore owner, and evidence.
- Exclude transient/rebuildable caches unnecessary for recovery once verified
  against recovery goals; classify retention by data group.
- Store snapshots and replicas solely in approved regions/vaults with
  encryption, minimized metadata, lifecycle expiry, and immutable windows
  aligned to ransomware threat models.
- Separate backup writers from restore/decrypt operators; enforce SoD,
  JIT/approvals, narrow scopes, and control-plane audits across key admins,
  retention/hold admins, privacy reviewers, and audit readers.
- Prohibit production runtimes and generic CI accounts from reading/exporting
  full backups or specifying arbitrary restore destinations.
- Govern versioned encryption keys and retain historical keys matching active
  backup retention; verify post-rotation recovery.
- Fulfill valid privacy requests across active datasets and record them in an
  authoritative, protected privacy-state ledger with a high-water mark outside
  the source snapshot's rollback domain.
- Restore strictly into isolated, egress-blocked sandboxes; idempotently replay
  post-cutoff deletion, correction, restriction, and consent events; rebuild
  derived stores and revoke stale sessions, grants, and credentials.
- Gate production promotion on safety/privacy verification against trusted
  watermarks and policy versions with independent approval and audit; never
  fail open when the ledger is unavailable.
- Bound WORM/immutable backups to the shortest justified duration, approved
  legal holds, and destruction schedules; when selective erasure is infeasible,
  ban routine reuse, re-delete on restore, and destroy copies at expiry.
- Apply authenticated encryption/manifest integrity and risk-matched drills.
  Never equate cryptographic integrity with privacy completeness.
- Audit verified actors, executors, cases, backup refs, targets, key/approval
  policies, and outcomes without logging raw PII or secrets.
- Monitor RPO/RTO, over-retention, replica/restore copies, key/decrypt events,
  sandbox expiration, and privacy replay gaps.
- Test using synthetic data and real IAM/KMS/provider semantics in approved
  sandboxes, including negative, concurrency, and fault-injection suites.

Alternatives Considered:
- Keep backups forever; let any engineer restore at will.
- Encrypt backups and treat encryption as full privacy compliance.
- Share one key across all backups and delete it on a single user request.
- Mutate/zero random bytes inside immutable full snapshots.
- Store the re-deletion ledger inside the same snapshot being restored.
- Skip privacy checks during urgent DR to optimize RTO.
- Keep zero backups to avoid retaining deleted data.
- Bounded retention + isolated restore + current privacy-state reconciliation +
  strict access/key controls (selected).

Rationale:
- Data minimization and bounded retention curb PII exposure window and surface.
- Access/key separation contains blast radius during app or CI compromise.
- Independent privacy ledgers prevent old snapshots from wiping request history.
- Quarantine and promotion gates stop un-reconciled data from serving users.
- Immutable retention and isolated copies defend against ransomware while
  lifecycle rules prevent unbounded accumulation.
- Control-plane audits, metadata hygiene, and recovery drills prove boundaries
  hold in practice rather than only on paper.

Trade-offs:
- Key authorization and privacy replay add overhead to RPO/RTO.
- Tracking high-water marks, cutoffs, schema versions, and derived stores adds
  complexity to DR controllers.
- The ledger becomes a critical dependency requiring replication and audits.
- WORM windows block immediate selective deletion, requiring legal/compliance
  sign-off and transparency around residual copies.
- Per-class/tenant backups and keys raise operational cost and complexity.
- Live PII restore tests need tight approval/isolation; synthetic tests may miss
  subtle production data quirks.
- Provider/replica deletion evidence may not be instantaneous.

Acceptance Criteria:
- Zero arbitrary full-backup read/decrypt/restore paths from app roles.
- Restores targeting unapproved regions/accounts or lacking approvals fail prior
  to KMS decryption or temporary volume creation.
- Zero production promotion if trusted privacy ledger is missing or replay and
  verification fail against cutoff/watermark.
- Users deleted or corrected post-snapshot never revert to active state; old
  grants, sessions, and consents are likewise reconciled.
- DR sandboxes emit zero live outbound emails/callbacks and clean up on TTL.
- Older backups within retention remain restorable across key rotations.
- Expired, unheld backups purge on schedule, verified across in-scope replicas,
  versions, and derived recovery copies.
- Corrupted, tampered, or rolled-back backups fail verification.
- Audits and alerts record decrypt, restore, retention, and hold changes, replay
  statuses, and verifier heartbeats without leaking raw PII/secrets.
- Tests verify recovery targets and privacy invariants—not just HTTP or flags.

Residual Risks:
- Historical records survive inside WORM/full backups until expiry; mitigated
  via approved retention, restricted access, and restore re-deletion.
- Simultaneous compromise of cloud owner, key admin, and ledger authority can
  bypass layers; mitigate with SoD and independent evidence.
- Provider-managed copies and legal mandates limit direct technical control;
  manage via contracts, owners, and realistic evidence.
- Older recovery points lose recent business updates; reconcile business and
  privacy events explicitly.
- Crypto-shredding fails wherever plaintext copies or shared keys persist;
  ground erasure claims in verified data/key/copy inventories.
```

## 30. Backup Privacy Review Checklist

### 30.1. Scope and Risk

- [ ] Inventoried primary DBs, snapshots, full/incremental/PITR, WALs, object versions, replicas, archives, and restored test copies.
- [ ] Classified PII, credentials, special categories, and sensitive metadata per backup class.
- [ ] Assigned data owners, security/privacy owners, and operators per dataset/policy.
- [ ] Documented backup purposes and explicitly prohibited uses.
- [ ] Obtained authoritative sign-off for RPO, RTO, retention, classes, and geographic scope.
- [ ] Threat model covers app RCE, insiders/support, backup admins, cloud/KMS admins, CI, and third-party providers.
- [ ] Diagrammed creation, transit, storage, replication, decryption, restoration, and expiry with trust boundaries.
- [ ] Catalog excludes nothing: provider-managed snapshots, offline copies, old versions, or CI/local dumps.
- [ ] Assessed cross-tenant risks where full DB backups co-mingle multiple customers.

### 30.2. Data Minimization, Purpose, and Retention

- [ ] Transient data and logs holding secrets are omitted if unneeded for recovery per policy.
- [ ] Recovery datasets stay consistent so exclusions never break RPO/RTO.
- [ ] Data classes carry distinct bounded retention instead of one indefinite default.
- [ ] Lifecycle deletion accounts for incremental/full chains and PITR dependencies.
- [ ] Object versions, noncurrent objects, multipart uploads, and replicas enforce lifecycles.
- [ ] Backup metadata names/paths use opaque IDs or ACL protection if sensitive.
- [ ] Legal holds require cases/approvals, owners, reviews, and release flows—never indefinite defaults.
- [ ] Over-retention alerts flag overdue copies, hold reasons, and remediation.
- [ ] Provider/subprocessor copies provide retention/deletion evidence within contract scope.
- [ ] Backups are blocked from unapproved analytics, marketing, or debugging use.
- [ ] Dev/test uses synthetic or justified minimized data rather than copying production snapshots.

### 30.3. Encryption and Keys

- [ ] Authenticated transport protects creation, replication, and restore hops.
- [ ] Encryption at rest and metadata protection match storage capabilities.
- [ ] Encryption uses reviewed libraries/managed features—never custom crypto.
- [ ] Key custody, DEK/KEK scoping, rotation, and trust history have accountable owners.
- [ ] App services lack default `kms:Decrypt` across historical backups.
- [ ] Restore operators use JIT/approvals to decrypt strictly for scoped cases/targets/datasets.
- [ ] Key admins lack default interactive read access to all backup PII unless authorized.
- [ ] Key rotation preserves decryptability for active-retention backups; verified via drills.
- [ ] Crypto-shredding claims are substantiated across all copies and key versions, not one API call.
- [ ] Key compromise runbooks cover rotation, revocation, rewrapping, impact analysis, and evidence.
- [ ] Secrets in restored configs and session stores are re-provisioned/revoked to current state.

### 30.4. IAM, Tenants, and Geography

- [ ] Distinct roles separate backup writers, restore/decrypt operators, retention/hold admins, privacy reviewers, KMS admins, and audit verifiers.
- [ ] Audited effective permissions across role inheritance, owners, emergency grants, resource policies, and CI/CD.
- [ ] Prevented arbitrary restore destinations or requester-picked buckets outside approved scope.
- [ ] Tenant admins cannot download global multi-tenant snapshots.
- [ ] Restores and selective exports run within boundaries enforcing resource authz and tenant isolation.
- [ ] Storage, replication, and restore regions align with approved policies, including metadata transfers.
- [ ] Authorized teams reviewed vendor/subprocessor and cross-border constraints.
- [ ] Recovery IAM avoids shared root credentials or long-lived generic admin keys where scoped options exist.
- [ ] Backup catalog/manifest readers enforce pagination, ACLs, and audits to curb tenant/dataset enumeration.
- [ ] Control-plane IAM, retention, and region edits trigger reviews, audits, and anomaly alerts.

### 30.5. Safe Restores and Privacy Reconciliation

- [ ] Restore requests capture verified actor, incident/change purpose, target, approval, TTL, and policy version.
- [ ] Workers validate runtime grants and scopes before decrypting/mounting snapshots.
- [ ] Restores open strictly inside isolated sandboxes blocking arbitrary public ingress/egress.
- [ ] Old secrets, sessions, webhooks, provider credentials, and revoked admin grants are disabled/updated.
- [ ] The privacy-state ledger or equivalent lives **independently of the restored snapshot**.
- [ ] Trusted snapshot cutoffs and ledger high-water marks exist—never relying solely on wall-clock times.
- [ ] Erasures, corrections, restrictions, and consent withdrawals replay idempotently within scope.
- [ ] Caches, indexes, object links, and derived data rebuild per policy post-replay.
- [ ] Concurrent privacy events during restore are handled via proven promotion barriers.
- [ ] Promotion blocks if the ledger is missing, integrity fails, or reconciliation is incomplete per policy.
- [ ] Security and privacy gates emit independent evidence/audits rather than trusting `privacyChecked=true`.
- [ ] Test restore copies carry owners, TTLs, auto-cleanup, and expiry audits.
- [ ] Zero live emails, payments, or webhooks emit from restore test environments.
- [ ] DR drills confirm zero resurrection of deleted profiles, revoked roles/sessions, or stale consents.

### 30.6. Integrity, Deletion, and Evidence

- [ ] Backup created, persisted, integrity verified, and restore tested are tracked as distinct statuses.
- [ ] Checksums, authenticated encryption, and manifest signatures match threat models.
- [ ] Trusted signatures, checkpoints, and manifests reside outside the blast radius of storage-tampering attackers.
- [ ] Rollbacks to older snapshots are detected or explicitly governed by recovery plans.
- [ ] WORM/immutable semantics, admin bypasses, retention, and object versions are verified empirically.
- [ ] Deletion evidence accounts for replicas and versions, not just current keys/objects.
- [ ] Legal holds block premature deletion and restore normal lifecycles upon release.
- [ ] Avoid promising "permanently deleted everywhere" without verifying providers, keys, and plaintext copies.
- [ ] Access, decrypt, restore, replication, policy edit, privacy replay, and promotion audits capture actor, executor, and outcome.
- [ ] Security audits omit raw PII, tokens, full backup URLs, KMS material, and private keys.
- [ ] Audit and backup verifiers emit heartbeats with interval alerts on missed runs.

### 30.7. Testing and Operations

- [ ] Negative tests against real IAM/KMS/target regions block unauthorized reads, decrypts, and restores.
- [ ] Tests restore older snapshots containing deleted/corrected/restricted subjects and prove zero improper serving.
- [ ] Tests verify ledger unavailability, corruption, rollback, or stale watermarks block promotion.
- [ ] Concurrency tests cover new privacy requests arriving right before final promotion.
- [ ] Retry/idempotency tests cover restore jobs, deletion replays, and provider side effects.
- [ ] Storage-semantic tests cover object versions, replicas, over-retention, and legal holds.
- [ ] Key rotation and historical key-version recovery tests cover older backups.
- [ ] Isolation tests verify disabled old secrets and TTL cleanup for restored environments.
- [ ] Restore drills prove RTO/RPO targets without bypassing privacy gates.
- [ ] Metrics track backup health, restore success, over-retention, replica drift, unauthorized decrypts, and ledger lag.
- [ ] Incident runbooks define owners, cases, fail-secure behavior, reviews, and chain of custody.
- [ ] ADRs document accepted trade-offs among ransomware/WORM, erasure, availability, and provider limits.

## 31. Self-Assessment Questions

1. Why do backups fall under privacy by design even though end users never access them directly?
2. How do backups, snapshots, replicas, archives, and exports differ in purpose and risk?
3. Can an encrypted backup be kept indefinitely automatically? Why or why not?
4. How does data minimization in backups lower exposure?
5. Why can dropping all WAL/incremental backups break recovery objectives?
6. How do RPO, RTO, and retention differ?
7. What PII and secrets can appear inside backup metadata or manifests?
8. Why can naming a backup with user emails or names leak data even when payloads are encrypted?
9. Which copies beyond primary DBs must a complete catalog track?
10. Why does "Delete current object" fail to prove old versions and replicas were erased?
11. How does per-tenant or per-class key scoping shrink blast radius?
12. How do encryption in transit, at rest, and authenticated integrity address distinct threats?
13. Why should backup writers lack permission to decrypt arbitrary historical backups?
14. Should KMS key admins automatically hold read rights over plaintext backups?
15. What is crypto-shredding, and what are its preconditions and limits?
16. Why can deleting a shared key to erase one user destroy multiple tenants' data?
17. How can key rotation render older backups unrecoverable?
18. What risks does a multi-tenant full DB snapshot pose for selective restores?
19. Why is a private subnet insufficient on its own to protect a backup vault?
20. Which constraints must cross-region backups and restores validate?
21. How can provider-managed snapshots survive after an app deletes an object?
22. What privacy trade-off does enabling WORM/immutability for ransomware protection introduce?
23. Does object versioning guarantee no principal can erase data?
24. Why must retention and holds have owners and reviews instead of arbitrary `legalHold=true` flags?
25. Does an encrypted backup with a valid checksum prove it complies with current privacy state?
26. How could an attacker roll back a signed backup manifest to an older valid snapshot?
27. What happens if you restore a backup predating a user's deletion request?
28. Why must the privacy-deletion ledger not reside solely inside the snapshot being restored?
29. What fields, sequence properties, and trust guarantees does a safe replay ledger need?
30. Which stores beyond `customer_profiles` must re-deletion update?
31. How do you ensure post-snapshot corrections and consent withdrawals are reapplied?
32. Why can a backup hold historical PII temporarily without authorizing reuse after restore?
33. How should fail-secure behavior be defined if the ledger is unavailable during DR?
34. How can a privacy replay controller fail if it relies solely on snapshot wall-clock cutoffs?
35. Why are consistent snapshot sequences/LSNs or trusted watermarks needed?
36. How can a race between a new privacy request and promotion resurrect data?
37. Why must reapplying deletion events be idempotent across worker retries?
38. Through which egress paths can an unchecked restore environment exfiltrate data?
39. Why must live emails, webhooks, and payment providers be disabled during restore tests?
40. How can restored sessions, roles, and old secrets trigger security or privacy incidents?
41. Distinguish restore approval, actual restore outcome, and privacy gate `PASS`.
42. Does an HTTP `403` on an unauthorized restore prove no temporary decrypted volume was created?
43. Why do backup access, decrypt, and retention edits require independent audits?
44. Which metrics catch over-retained backups and abandoned restore test copies?
45. Why can `integrity_failure_count=0` mean nothing if verifiers stop running?
46. How do approved legal holds affect erasure lifecycles without granting indefinite retention everywhere?
47. When a tenant terminates a contract, which data, copies, and grants must be handled?
48. Why should production snapshots never serve by default as development test data?
49. What strengths and limits do synthetic tests have versus live-data DR drills?
50. When backups and manifests/hashes sit under one attacker-controlled boundary, what breaks integrity?
51. Why does "backup creation succeeded" not mean "restore recoverable"?
52. Old restores can revive revoked credentials/roles—what gate prevents that?
53. When a legal hold is active and backup retention expires, how should lifecycles behave?
54. What recovery impacts follow losing an encryption key before retention expires?
55. Why test actual IAM/KMS/object-lock behavior in sandboxes instead of just reading configs?
56. In backup policy-as-code, which fields require review by data classification?
57. Why does blocking raw global snapshot downloads differ from bounding technical restores to approved targets?
58. Privacy-safe restores can add RTO latency—what designs mitigate impact without skipping re-deletion?
59. When detecting an overdue backup, how do you distinguish valid holds, chain dependencies, and lifecycle bugs?
60. Name at least five acceptance criteria and five residual risks for a privacy-safe backup ADR.

**Key Takeaway:** **Privacy in backups** means protecting **the entire lifecycle of copies**, not merely encrypting a dump file. Know where data resides, minimize unneeded backup data, enforce **justified retention**, govern regions and providers, separate backup writers from **decrypt/restore privileges**, protect metadata and keys, and apply immutability within realistic guarantees. During DR from older snapshots, **never expose recovered data directly**: replay privacy deletions, corrections, and restrictions from an independent trusted source, refresh policies and credentials, verify integrity, isolate egress, and validate outcomes before promotion. A sound architecture **recovers the system**, **never resurrects erased data or expands privileges**, and records verifiable evidence for every decision.
