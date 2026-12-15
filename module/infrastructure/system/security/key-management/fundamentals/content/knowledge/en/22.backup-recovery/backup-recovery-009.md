# Recovery Authorization: Controlling Who Can Recover Keys and Data

> **Chapter:** Backup and recovery  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A customer-record storage service uses **envelope encryption**. Data is encrypted with DEKs, and DEKs are wrapped by KEKs inside KMS/HSM. After a primary region outage, operations must restore the database and key access in the DR region. If any operator can download backups, restore KEKs, grant Decrypt permissions, and read all data, recovery turns into a **privileged path bypassing tenant isolation**. Conversely, if every action requires a single person who is unavailable, the system misses its committed RTO.

**Recovery authorization** is the set of policies, identities, approvals, and technical controls governing **who is permitted to initiate, approve, execute, verify, and close a recovery operation**, scoped to specific **resources, data scope, key material, target environment, purpose, and duration**. Permission to restore a backup does not automatically grant permission to use keys; permission to recover keys does not automatically grant permission to read plaintext; DR operations rights do not automatically grant access across all tenants.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, recovery authorization aligns with the key lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**. It bridges backup/recovery with **symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, key custody, separation of duties, and auditing**. The goal is restoring authorized services and data without creating shortcuts to read unauthorized data.

After this lesson, you can:

- Distinguish **backup authorization, key recovery authorization, key-use authorization, and data/object authorization**.
- Define **who requests, who approves, who executes, and who verifies** a recovery, and why those roles must be separated.
- Design recovery request scopes across **incidents, backup sets, tenants, data classes, key purposes, key versions, regions, target environments, and TTLs**.
- Properly apply **M-of-N approval, dual control, split knowledge, break-glass, and just-in-time access**.
- Evaluate identities, devices, sessions, workload identities, approver independence, and collusion risks.
- Verify backup provenance/integrity, prevent rollback, and restore metadata needed to consume ciphertext.
- Distinguish **restoring key objects, restoring key material, re-enabling keys, importing/unwrapping recovery keys, replicating KMS keys, and rewrapping DEKs** per provider semantics.
- Build recovery workflows for **KEKs/DEKs, private signing keys, HMAC secrets, KEM recipient keys, and HSM backups**.
- Use a **Java 17 decision workflow** demonstrating bounded, fail-closed authorization without calling real key recovery/deletion APIs.
- Write runbooks, negative tests, audit evidence, case studies, and checklists proving secure recovery.

## 1. What Problems Does Recovery Authorization Solve?

Backups protect **availability of data or configuration copies** after loss. Cryptography protects **confidentiality, integrity, and authenticity** of data/keys. Recovery authorization governs **who is allowed to connect those capabilities back into operational usage**.

A backup may hold ciphertext, wrapped DEKs, tenant IDs, data classes, AAD schemas, and immutable key references. Operators holding storage restore permissions can restore ciphertext without reading plaintext. Key custodians can restore key services without automatically reading every customer's data. Application workloads should Decrypt only objects their principals are authorized to read. **Those decisions must remain independent.**

### 1.1. Four Distinct Permissions

| Permission | Permits | Does Not Automatically Permit |
|---|---|---|
| **Backup restore** | Restoring backup artifacts into an approved target | Using KEKs, unwrapping DEKs, or reading plaintext |
| **Key recovery** | Restoring key objects/material/replicas or recovery capability per provider | Decrypting all records protected by that key |
| **Key use** | Calling Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify within operation scope | Reading all objects or tenants |
| **Data/object access** | Reading/writing objects per ACL and business purpose | Changing key policies, exporting raw KEKs, or recovering root keys |

### 1.2. "Restorable" Differs from "Authorized to Restore"

A backup may be technically readable yet still disallowed from production restoration because it holds another tenant's data; retention/legal holds disallow it; the snapshot carries revoked policies/key states; provenance is untrusted; the requester lacks authority; or the target lacks required residency, isolation, and security controls.

**Technical feasibility is a prerequisite, not authorization.** Recovery can impact confidentiality, integrity, availability, and auditability all at once.

## 2. Recovery Threat Model

| Threat | Scenario | Primary Controls |
|---|---|---|
| **Privileged insider** | Operator restores tenant A backup then grants self read access | SoD, scoped approvals, independent auditing |
| **Compromised admin account** | Attacker uses break-glass role to recover keys/backups | Strong identity, phishing-resistant MFA, JIT, dual control |
| **Ransomware** | Malware deletes backups, alters retention or key policies | Immutable/offline backups, separate admin domains |
| **Rollback attack** | Old snapshot resurrects revoked grants or compromised keys | Monotonic epochs, signed manifests, reconciliation |
| **Cross-tenant restore** | Restoring A's data into B's environment or issuing wrong DEKs | Tenant-bound scope, object authorization, isolation tests |
| **Key substitution** | Replacing recovery keys with attacker-controlled keys | Authenticated key registries, fingerprints, custody ceremonies |
| **Approval collusion** | Two approvers share one compromised identity domain | Independent identities, role diversity, SoD |
| **Emergency bypass** | Break-glass role never expires or lacks auditing | TTL, alerting, post-use review, auto-revoke |
| **Backup poisoning** | Backup embeds malware, altered ciphertext, or malicious config | Provenance, integrity, scanning, isolated restore |
| **Evidence tampering** | Operator alters logs or approval records | Append-only auditing, external log sinks, signed evidence |

### 2.1. Trust Boundaries

- **Identity boundary:** authenticates humans, service accounts, and approvers.
- **Control plane:** IAM, KMS/HSM policies, backup catalog, and approval workflows.
- **Data plane:** backup bytes, ciphertext, wrapped DEKs, and plaintext.
- **Recovery environment:** isolated staging/clean room or DR production.
- **Audit boundary:** evidence store outside execution operators' edit/delete reach.

If one admin account can **alter the backup catalog, grant KMS permissions, read plaintext, and delete audit logs**, recovery authorization becomes largely meaningless.

### 2.2. Distinguishing Recovery Scenarios

| Incident | Authorization Question |
|---|---|
| Database loss | Who may restore the dataset and into which environment? |
| KMS availability loss | Who may fail over to another replica/provider/region? |
| Key accidentally disabled | Who may re-enable it and who verifies its state? |
| Key compromised | Should the old key be restored, or must a new key be generated? |
| HSM device/partition loss | Who may join the ceremony/restore backups? |
| Ransomware wipes backups | Which immutable copy is valid and who certifies the clean point? |
| Tenant requests restore | Who verifies tenant owner, retention, and object scope? |

## 3. Recovery Authorization Under Least Privilege

A request should bind to a **specific purpose** and the minimal scope necessary to recover.

### 3.1. Recovery Scope Attributes

| Attribute | Example | Purpose |
|---|---|---|
| Incident/request ID | `DR-2026-041` | Links rationale and evidence |
| Requester identity | `oncall-storage-prod` | Identifies initiator |
| Tenant/data owner | `tenant-A` | Blocks cross-tenant restoration |
| Backup set/snapshot | `orders-db-snap-2026-11-27T02` | Bounds artifacts |
| Data class | `CONFIDENTIAL` | Selects protection/approval tier |
| Key purpose | `DATA_KEY_WRAP` | Prevents confusing Encrypt vs. Sign keys |
| Key reference/version | `orders-kek-v7` | Identifies exact key material |
| Source region/account | `region-1/prod-account` | Provenance and residency |
| Target environment | `dr-prod-isolated` | Prevents restoring to wrong environment |
| Operations | `RESTORE_BACKUP, UNWRAP_DEK` | Limits APIs/operations |
| Object/dataset scope | `orders/tenant-A/partition-7` | Prevents system-wide privileges |
| Purpose | `service-recovery` | Distinguishes DR, forensics, legal hold |
| Validity window | 30 minutes per policy | Limits elevated privilege duration |
| Approval set | data owner + key custodian + security | Multi-party governance |

### 3.2. Never Use a Single `recoveryApproved=true` Flag Across All Actions

Approving a backup restore does not equate to approving **Unwrap DEK**. Separate approvals may apply for:

1. Restoring encrypted snapshots into isolated staging.
2. Using a specific key version to verify/decrypt selected records.
3. Promoting verified data into production.
4. Altering key policies/replication if recovery requires control-plane changes.

Separating approvals reduces excess privileges and creates clearer audit trails.

### 3.3. Scope Must Remain Immutable Post-Approval

If a request was approved for `tenant-A`, `snapshot-17`, `DR-STAGING`, operators cannot change it to `tenant-B`, `snapshot-18`, `PRODUCTION`. Material changes must open a **new request/version requiring fresh approval**. Use immutable request IDs, content digests, or signed approval records to catch modifications.

## 4. Roles, Separation of Duties, and Dual Control

| Role | Responsibility | Not Granted by Default |
|---|---|---|
| **Requester / Incident Commander** | Opens request, states incident, business impact, and scope | Authority to unilaterally restore keys or read all plaintext |
| **Data owner** | Confirms authority to recover data, tenant, retention, and purpose | Authority to export KEKs/HSM roots |
| **Key custodian** | Verifies key ID/version, custody, and recovery capability | Authority to unilaterally decide data access |
| **Security approver** | Evaluates threats, integrity, blast radius, and exceptions | Authority to alter evidence |
| **Compliance/legal** | Verifies legal holds, residency, contractual duties | Authority to use keys for unrelated purposes |
| **Recovery operator** | Executes approved operations within scope | Authority to alter scope or self-approve |
| **Verifier/auditor** | Inspects outcomes, evidence, and authorization | Unnecessary raw keys/plaintext |
| **KMS/HSM administrator** | Manages key resources, policies, and provider integrations | Authority to read all application objects |

### 4.1. Separation of Duties (SoD)

SoD stops one person from creating a request, self-approving it, executing it, and certifying success. High-risk recovery requires **at least two independent roles**. Separate usernames fail if credentials share one person or one automation pipeline; check identity providers, devices/sessions, admin groups, approval channels, and organizational independence.

### 4.2. Dual Control

Dual control requires two independent people participating together in sensitive operations. For instance, one initiates HSM backup restoration while another verifies the backup set and joins the ceremony. Dual control does not mean two people sharing one password.

### 4.3. M-of-N Approvals and Thresholds

For root keys, HSM backups, or large-blast-radius recoveries, organizations may mandate **M of N custodians** to approve/participate. Each approver must hold separate identities and credentials; never count multiple identities of one person toward quorum; maintain approver succession plans; bind approvals to scope, expiry, purpose, and auditing.

**M-of-N approval does not automatically mean every system must split raw keys into M-of-N shares.** Threshold cryptography, split knowledge, and approval quorums are distinct mechanisms.

### 4.4. Split Knowledge

Split knowledge guarantees no single individual knows/holds all information needed to reconstruct a secret. Recovery material can be split under vetted HSM/custody procedures. **Never manually slice AES key bytes into chunks** and claim security; use appropriate, verified threshold/split-knowledge mechanisms.

## 5. Identity Authentication and Approver Requirements

Recovery grants powerful temporary rights. Therefore **authenticating requesters and approvers** must match the risk level rather than trusting simple dashboard logins.

### 5.1. Identity Verification Layers

- **Human identity:** active employee account, role, and relationship to service/data owner.
- **Phishing-resistant MFA:** strong authentication per policy; avoid relying solely on phishable OTPs for root/high-impact actions.
- **Device/session posture:** managed admin workstation, appropriate session age and risk score, no token compromise indicators.
- **Workload identity:** service account bound to issuer, audience, subject, and environment; avoid arbitrary long-lived shared credentials.
- **Approver independence:** requesters never self-approve; approvers share no credentials/sessions or common automation identities.
- **Re-authentication:** root key/HSM backup recovery may require step-up re-auth right before execution.

### 5.2. Approvals Must Bind to Request Content

Approvers must see **the exact backup, tenant, key reference/version, target environment, operation, and TTL**. A generic "Approve recovery" button lacking explicit scope fails to establish meaningful authorization.

Approval records should include:

| Field | Purpose |
|---|---|
| Request ID + version | Immutable request binding |
| Request digest | Detects post-approval tampering |
| Approver identity/role | Identifies approver |
| Approval decision | Approve/deny/conditional |
| Approved scope | Backup, tenant, key version, operations, target |
| Valid-from / expires-at | Time bounding |
| Authentication context | MFA/device/session evidence per policy |
| Reason/comment | Rationale and exceptions |
| Timestamp + signature/audit ID | Proves timing and provenance |

### 5.3. Block Scope Changes via Post-Approval Edits

If an executor alters backup ID, tenant, region, or key version, digests mismatch. Workflows must **reject** and demand a new request version and fresh approvals. Never let operators "tweak a minor parameter" post-approval.

### 5.4. Approval Expiration

Approvals become invalid when:

- TTL elapses.
- Incident status or impact scope shifts.
- Keys are flagged compromised post-approval.
- Backup catalogs/manifests change.
- Target environment or region differs from the request.
- An approver is revoked or a session flagged risky.

**Old approvals are never permanent licenses.** Prior to execution, re-check current state and demand fresh approvals if conditions changed.

## 6. Break-Glass and Emergency Recovery

Break-glass is **controlled emergency access** when standard workflows cannot meet severe incidents or primary identity/approval systems go down. It is never an always-on, unaudited admin account.

### 6.1. When Might Break-Glass Be Needed?

- Primary regional identity provider suffers an outage, blocking standard approval flows.
- Severe outages take down core services requiring rapid key access restoration to meet RTO.
- HSM/KMS control planes fail, requiring failover to tested recovery sites/replicas.
- Incident Commander determines standard workflow delays pose greater risk within emergency policy bounds.

### 6.2. Mandatory Break-Glass Controls

1. **Eligibility:** restricted strictly to pre-designated personnel/roles.
2. **Strong authentication:** step-up auth, trusted admin devices/channels, session checks.
3. **Bounded scope:** strictly needed keys, backups, tenants, environments, and operations.
4. **Short TTL:** permissions auto-expire; never grant standing admin.
5. **Independent alerts:** notify SOC/IC/owners out-of-band outside the break-glass session.
6. **Session recording/auditing:** log actions and request IDs without logging raw keys/plaintext.
7. **Post-use review:** independent party inspects purpose, scope, actions, and revokes rights.
8. **Credential rotation:** rotate/revoke break-glass credentials on suspected exposure or per policy.

### 6.3. Break-Glass Does Not Skip All Approvals

Urgent incidents may still enforce an **emergency quorum** (e.g., IC + key custodian), followed by legal/security review per policy. Pre-define who holds authority, which limits may relax, which never relax, and mandatory post-audit evidence.

### 6.4. Never Use a Shared Break-Glass Account

Shared accounts destroy accountability. Use **named identities**, custodied emergency credentials, checkout/rotation, alerting, and dual-person controls where required. Never paste break-glass passwords into chats or runbooks.

## 7. Data Recovery Privileges and Key Recovery Privileges Must Stay Separate

This is a core boundary in recovery authorization.

### 7.1. Restoring Encrypted Backups Needs No Plaintext Access

Recovery operators can:

1. Fetch encrypted backups within exact scope.
2. Verify signatures/checksums/manifests and provenance.
3. Restore ciphertext, wrapped DEKs, and metadata into an **isolated recovery environment**.
4. Run integrity/consistency checks without opening sensitive data.
5. Route separate requests to key custodians to verify key availability.

Only when business/service validation requires reading data should an **application principal authorized on the object** invoke Decrypt. Operators never use root powers to browse the entire database.

### 7.2. Restoring Keys Does Not Grant Data Read Rights

A key custodian may restore key services or replicas, yet afterward:

- IAM grants must still be checked.
- Application identities must re-authenticate.
- Tenant/object ACLs remain enforced.
- Key usage must match purpose and encryption context.
- Ceremony executors receive no automatic Decrypt grants.

### 7.3. Restoring into a Clean Room

For ransomware or suspected compromise, prefer an **isolated clean room**:

- Environment with separate identities/networks/policies.
- Disconnected from production and outbound internet by default.
- Backups scanned for malware/configs and provenance verified.
- Key access constrained strictly to required keys/versions.
- Sensitive data blocked from exporting to operator workstations.
- Separate approval required prior to production promotion.

### 7.4. Never Use Recovery to Bypass Data Retention

Restoring an old snapshot can resurrect deleted records, withdrawn consents, revoked grants, or offboarded users. Post-restore, **reconcile against authoritative current state**: deletion tombstones, access revocations, tenant statuses, retention, and legal holds. Backups must never unilaterally restore revoked privileges.

## 8. KMS/HSM Recovery: Understanding Key Material Semantics

Not every KMS key can be "downloaded as a backup and re-imported". Some providers manage key material inside HSMs; others support imported key material, external key stores, replicas, or dedicated key backup workflows.

### 8.1. Operations That Must Not Be Equated

| Operation | Meaning | Recovery Authorization Must Verify |
|---|---|---|
| **Re-enable key** | Re-enables a disabled key if provider permits | Who has authority, why disabled, any compromise? |
| **Restore key object/metadata** | Restores resource/config/references | Do policies, aliases, grants, and actual key material exist? |
| **Restore HSM backup** | Loads partition/key backups via ceremony | Backup provenance, quorum, HSM domain, custodians |
| **Replicate KMS key** | Creates/restores replicas per provider | Region, material semantics, policies, and key versions |
| **Import key material** | Loads external material into a key resource | Origin, integrity, import wrapping key, expiry, custody |
| **Recover external key store** | Restores external system holding material | External HSM/vendor availability and trust |
| **Rewrap DEK** | Re-wraps DEK under another KEK | Permissions on exact DEK/object, context, and target key |
| **Re-encrypt data** | Encrypts data again with a fresh DEK | Data authorization, source/target key usage, atomic migration |

### 8.2. Key Material Is Not Metadata

Backing up **key policies, aliases, key IDs, or IAM configs** never restores raw key material. Conversely, having key material without metadata (algorithm, usage, version, context, owner, lifecycle) prevents safe key usage.

### 8.3. HSM Backups and Key Ceremonies

HSM backup/recovery may require:

- Compatible HSM model/firmware/partition.
- Backup encryption/wrapping keys and custody.
- M-of-N custodians, dual control, and split knowledge per vendor procedure.
- Tamper/attestation verification and chain of custody.
- Auditing ceremonies, participants, backup identifiers, and outcomes.

Never treat HSM backup files like ordinary data files or improvise split-knowledge workflows outside vetted guidance.

### 8.4. Provider-Managed Keys and Recovery Limits

A KMS provider may **prohibit exporting or restoring key material**. Recovery might rely on re-enabling, restoring replicas, support cases, or creating fresh keys and re-encrypting data. Verify **provider contracts/APIs and integration tests** rather than promising every deleted key is recoverable.

### 8.5. Compromised Keys Should Not Auto-Restore

If a key is suspected compromised, restoring original material can restore attacker capabilities. Clarify intent:

- **Availability recovery:** key was accidentally disabled with no compromise evidence.
- **Security recovery:** key was exposed/abused; replace keys and re-encrypt/rewrap.
- **Forensic preservation:** retain evidence/key references inside isolation without returning to active production.

Restoring an old key into production merely because it opens data is perilous when compromise remains unresolved.

## 9. Backup Provenance, Integrity, and Anti-Rollback

Authorization answers **who may use a backup**. It does not prove the backup is legitimate, untampered, and safe to restore.

### 9.1. Verifying Backups Before Restoration

Before admitting backups into recovery environments, check:

- **Origin:** created by an authorized service/account/region.
- **Manifest:** backup ID, timestamp, dataset, tenant, schema, and key references match the catalog.
- **Integrity:** checksums/hashes/signatures verified per design.
- **Authenticity:** manifest/signatures validated via a trusted anchor—never pulling public keys from unverified backups.
- **Completeness:** all required chunks/objects present without missing or mismatched versions.
- **Consistency:** database snapshots, object stores, transaction logs, and key metadata share the same recovery point.
- **Malware/configuration safety:** scanned/validated in isolation if the threat model demands it.

### 9.2. Checksums Do Not Replace Signatures or Trusted Sources

Hashes/checksums catch random corruption or edits when digests are protected. If attackers can replace both backups and checksums, checksums prove nothing about origin. Use **signed manifests, protected catalogs, append-only audits, or authenticated storage metadata** per threat model.

### 9.3. Preventing Rollback

An older snapshot can be cryptographically valid yet obsolete in authorization state:

- Users offboarded.
- Tenants revoked sharing permissions.
- Keys compromised and banned.
- Grants expired.
- Data deleted per retention.
- Signing certificates revoked.

Post-restore, compare against **authoritative current state** and apply newer tombstones/revocations. Never let old backups resurrect revoked permissions.

### 9.4. Monotonic Epochs and Signed Recovery Manifests

A manifest might store:

```json
{
  "backupId": "orders-snapshot-2026-11-27T02",
  "tenantId": "tenant-A",
  "dataset": "orders",
  "createdAt": "2026-11-27T02:00:00Z",
  "schemaVersion": 18,
  "policyEpoch": 42,
  "keyReferences": [
    "kms://prod/tenant-A/orders/kek-v7"
  ],
  "integrity": {
    "algorithm": "SHA-256",
    "digest": "<digest-from-protected-manifest>"
  },
  "manifestSignature": "<signature-reference>"
}
```

This is an illustrative format, not a universal standard. **Policy epochs** detect snapshots predating permission changes; signatures matter only when verifier keys/trust sources are independently authenticated. Never substitute manifests for object ACLs.

## 10. Envelope Encryption Recovery: From Backups to Controlled Plaintext

An encrypted record typically contains:

```text
plaintext
   | AES-GCM with DEK
   v
ciphertext + nonce + tag + AAD

DEK
   | Wrap with KEK in KMS/HSM
   v
wrapped DEK + immutable KEK reference
```

To recover data, you need **data ciphertext**, **wrapped DEKs**, **key references/versions**, **AAD schemas**, **nonces/tags**, and proper permissions. Restoring the database alone without metadata or key access fails.

### 10.1. Privilege-Layered Recovery Sequence

1. **Backup operator** restores encrypted bytes and metadata into an isolated target.
2. **Integrity verifier** validates manifests, chunk hashes, schemas, and snapshot consistency.
3. **Key custodian** confirms KEK objects/versions/replicas are usable per provider semantics.
4. **Security approver** confirms keys are uncompromised and operation scope is valid.
5. **Application identity** receives temporary, scoped Unwrap/Decrypt grants for exact tenant/object/purpose.
6. **Data verifier** validates AEAD tags, AAD, and business consistency.
7. **Promotion approver** approves promoting verified data to production.

No single step automatically hands full control to an operator.

### 10.2. AAD and Context Must Stay Intact

If the original AES-GCM record bound AAD holding tenant ID, object ID, data class, purpose, and revision, restoration must reconstruct the **exact canonical AAD**. Never drop AAD or iterate guesses until tags pass. On metadata mismatch, quarantine and investigate.

### 10.3. KMS Encryption Context Is an Extra Authorization Constraint

Some KMSs bind encryption context/associated metadata to cryptographic operations. Logical example:

```text
tenantId = tenant-A
objectId = order-771
purpose = ORDER_DATA_KEY_WRAP
backupSet = snapshot-2026-11-27
```

Use only context fields supported by the provider and enforced in policies. **Encryption context is generally non-secret** and never replaces application object authorization. Mismatched context must fail closed.

### 10.4. Rewrapping During Recovery

If an old KEK works yet should not remain active in DR, you can:

- Unwrap DEKs under approved recovery rights.
- Re-wrap under a recovery-domain KEK or new KEK.
- Atomically record new wrapped DEKs, immutable keyRefs, contexts, and record revisions.
- Verify new DEKs unwrap and original ciphertext decrypts/verifies cleanly.

If raw DEKs are suspected exposed, **rewrapping the same DEKs is insufficient**; evaluate re-encrypting with fresh DEKs.

### 10.5. Never Export Raw KEKs to "Simplify Restore"

Recovery operators should not download root KEKs onto workstations or file shares. Prefer provider-supported replicas/restores, HSM ceremonies, scoped Unwrap, or broker services. If a model mandates importing/exporting key material, enforce **dedicated custody procedures**, protected transport, split knowledge, approvals, and evidence per internal/provider standards.

## 11. Recovery Authorization by Tenant, Data Class, and Region

System-wide recovery requests are usually overly broad. Scope must preserve normal operational data boundaries.

### 11.1. Tenant Isolation

- Tenant A may restore only A's data into an approved target.
- Operators using shared platform roles do not automatically get plaintext access across all tenants.
- KMS context/key scopes must match tenant and purpose.
- Backup catalogs must block swapping tenant IDs or object mappings.
- Post-restore, apply current tenant statuses, revocations, and deletion tombstones.

### 11.2. Data Class Drives Approval Strictness

| Illustrative Data Class | Potential Recovery Controls |
|---|---|
| **PUBLIC** | Basic provenance/integrity and change control |
| **INTERNAL** | Workload identity, scoped operator, auditing |
| **CONFIDENTIAL** | Data-owner approval, tenant scope, key custodian, isolated staging |
| **RESTRICTED** | Dual control/quorum, stronger identity, HSM custody, explicit promotion approval |

This taxonomy is illustrative. Use real organizational policies; data class labels do not grant or revoke permissions by themselves.

### 11.3. Regions and Data Residency

Restoring to another region can alter:

- Where backup bytes and plaintext live.
- KMS/HSM key resources, replicas, and material provenance.
- Operator/processor privileges in the destination region.
- Residency, contractual controls, and legal holds.
- Audit storage locations and cross-region evidence rules.

Never assume copying a key ID to a DR region yields matching material or legal usage rights. Require provider-supported replication or approved migrations.

### 11.4. Target Environments Are Part of Authorization

Restoring into **isolated staging**, **forensic clean rooms**, and **production** carries distinct risk profiles. Requests must name targets, network boundaries, identity realms, encryption policies, and who can read plaintext. Changing targets post-approval alters scope and requires re-approval.

## 12. Recovery Authorization Across Key Types

| Key Purpose | What Recovery Protects | Must Verify |
|---|---|---|
| **KEK** | Key objects/material/replicas protecting DEKs | Provider semantics, key versions, IAM, wrapped DEK dependencies |
| **DEK** | Data keys or wrapped DEKs per object | Object scope, AAD, nonce/tag, raw DEK exposure |
| **Private signing key** | Signing capability or historical evidence | HSM custody, signer identity, certificate status, trust/incidents |
| **Public verification key** | Signature verification capability | Authenticity, certificate chain, historical trust evidence |
| **HMAC secret** | Generate/Verify MACs | Producer/consumer scope, shared-secret custody, replay protection |
| **KEM/RSA recipient key** | Opening envelopes addressed to recipients | Private key custody, package inventories, offline copies |
| **KDF root/master secret** | Regenerating derived keys | Derivation context/version, descendant inventory, purpose separation |
| **Backup encryption key** | Opening backup archives | Backup sets, recovery key custody, restore tests, retention |

### 12.1. Never Restore Signing Keys Solely to Read Signatures

Asymmetric signatures verify via public keys. If a private signing key was compromised or destroyed, **never recover the private key merely to verify legacy signatures**; retain public verification material and appropriate trust evidence.

### 12.2. HMAC and Shared Secrets

Verifying old messages via HMAC may still require the shared secret. However, restoring an HMAC secret also restores MAC-forging capability to whichever principal receives it. Consider **bounded verification services** instead of handing raw secrets to operators or users.

### 12.3. KDF Roots and Descendant Keys

Recovering a root/master secret can regenerate many derived keys. Authorization must specify **derivation context, version, salts/labels, descendant scope, and purpose**. Never grant root keys just to recover a single DEK when narrower paths exist.

## 13. Recovery Authorization Lifecycle: Request → Approve → Execute → Verify → Expire

Recovery authorization needs **explicit lifecycle states**, not merely an open ticket.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Requester submits scoped request
    Submitted --> Validating: Identity and evidence checks
    Validating --> Rejected: Invalid scope / unauthorized
    Validating --> AwaitingApproval: Prechecks pass
    AwaitingApproval --> Rejected: Approver denies
    AwaitingApproval --> Approved: Required quorum reached
    Approved --> Executing: JIT capability issued
    Executing --> Verifying: Restore/key operation completed
    Executing --> Failed: Operation failed
    Verifying --> Completed: Integrity and scope verified
    Verifying --> Quarantined: Integrity or authorization mismatch
    Approved --> Expired: TTL elapsed
    Executing --> Expired: Capability expires
    Completed --> Revoked: Temporary access removed
    Failed --> Revoked: Temporary access removed
    Quarantined --> Revoked: Access removed
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
```

### 13.1. States to Distinguish

| State | Meaning |
|---|---|
| **DRAFT** | Requester drafting request, inactive |
| **SUBMITTED** | Submitted with fixed scope/version |
| **VALIDATING** | Checking identity, evidence, policy, and backup provenance |
| **AWAITING_APPROVAL** | Pending independent approvers |
| **APPROVED** | Quorum met, execution privileges not yet issued |
| **EXECUTING** | Time-limited JIT capabilities granted |
| **VERIFYING** | Restore/crypto steps finished, under verification |
| **COMPLETED** | Scope, integrity, data/key access, and audits verified |
| **QUARANTINED** | Mismatch or risk detected; data isolated |
| **FAILED** | Operation failed; revoke permissions and remediate |
| **EXPIRED/REVOKED** | Temporary rights timed out or withdrawn |

### 13.2. Approval Does Not Grant Long-Lived Credentials

Once approved, workflows should issue **JIT roles/sessions/capabilities** scoped strictly to exact resources and operations with short TTLs. Upon completion or failure, revoke access; never leave recovery roles standing indefinitely.

### 13.3. Incident State Changes Can Invalidate Approvals

If a key is declared compromised post-approval, requests to restore the old key must return to **security review**. If backup catalogs flag snapshot tampering, block/quarantine the request. Authorization evaluates **state at execution time**, not solely at approval time.

### 13.4. Idempotency and Retries

Recoveries may retry on timeouts. Use operation IDs/idempotency keys and expected resource versions so retries never overwrite newer data, spawn stray key resources, leak unrevoked JIT sessions, or promote snapshots after cancellation. Retries must re-read **current authorization and target states** rather than blindly reusing old approvals.

## 14. Binding Authorization to Retention, Legal Holds, and Deletion Tombstones

Restoring an old snapshot can resurrect deleted data or revoked rights. Recovery must know **which data may legally persist and who currently holds access**.

### 14.1. Restore Must Never Roll Back Data Policies

Post-restore:

- Apply **deletion tombstones** recorded after the backup timestamp.
- Reconcile tenant statuses, user offboarding, and consent/revocations.
- Reconcile key grants, IAM policies, object ACLs, and data sharing grants.
- Verify retention/legal holds against the **authoritative current register**.
- Block old snapshots from recreating revoked user/service accounts or credentials.

### 14.2. Legal Holds Permit Retention Without Universal Read Access

Records under legal hold require preservation, yet that never gives recovery operators automatic Decrypt privileges. Use **custodian/forensic roles**, dedicated workflows, strict auditing, narrow purpose, and keep held data out of normal business flows.

### 14.3. Right to Delete and Crypto-Erasure

If objects were deleted per policy, restoring old snapshots must re-apply tombstones or deletion workflows. Never skip deletion simply because backups contain ciphertext. If using per-object DEKs and crypto-erasure, ensure **no raw DEKs/wrapped DEKs/recovery copies** remain recoverable outside permitted bounds.

### 14.4. Data Residency and Third-Party Processors

When backups sit in region A yet DR runs in region B, authorization must evaluate **where plaintext and key operations run**, not solely backup storage locations. If targets involve alternate providers/processors, review contracts, custody, and subprocessor terms.

## 15. Auditing and Evidence for Recovery Authorization

A recovery workflow reviewed months later must prove **who requested, who approved, who executed, over which scope, based on what evidence, and with what outcome**.

### 15.1. Minimum Audit Event

```json
{
  "eventType": "KEY_RECOVERY_AUTHORIZATION",
  "requestId": "DR-2026-041",
  "requestVersion": 3,
  "timestamp": "2026-11-28T04:15:00Z",
  "requester": "oncall-storage-prod",
  "approvers": [
    "data-owner-tenant-A",
    "key-custodian-prod",
    "security-approver"
  ],
  "tenantId": "tenant-A",
  "backupSet": "orders-snapshot-2026-11-27T02",
  "targetEnvironment": "dr-prod-isolated",
  "keyReference": "kms://prod/tenant-A/orders/kek-v7",
  "operations": ["RESTORE_BACKUP", "VERIFY_DECRYPT"],
  "policyEpoch": 42,
  "approvalDigest": "<signed-request-digest>",
  "ttlSeconds": 1800,
  "result": "APPROVED"
}
```

This is an **illustrative schema**, not a KMS standard format. Key references, tenant IDs, and approver identities may be sensitive metadata; control read permissions and retention.

### 15.2. Evidence Bundle

- Incident/request ID, purpose, and risk assessment.
- Backup manifest, provenance, integrity results, and snapshot timestamp.
- Immutable key references/material versions, key state, and provider capabilities.
- Request digest, approvals, approver identity context, and TTL.
- JIT role/session grants, operations, and provider request IDs.
- Restore target, environment isolation, and network policy.
- AEAD/tag/manifest validations and business consistency checks.
- Post-restore reconciliation of revocations/tombstones/retention.
- Temporary permission revocations and completion/failed status.

### 15.3. Audits Must Be Independent of Operators

Prevent recovery operators from editing/deleting **approval records, KMS logs, and restore evidence**. Use append-only/immutable log sinks or permission-separated audit systems. Signing evidence requires appropriate trust keys and retention; never log raw keys to prove key usage.

### 15.4. Never Log Plaintext or Key Material

Audits should record only **key IDs/versions, operations, principals, scopes, context references, timestamps, outcomes, and evidence IDs**. Raw DEKs/KEKs, private keys, HMAC secrets, recovery shares, and plaintext do not belong in audit logs.

## 16. Metrics and Alerts

| Signal | What Needs Investigation |
|---|---|
| Recovery request outside incident/change windows | Potential misuse or flawed workflow |
| One approver rubber-stamping too many emergency requests | Collusion/approval fatigue |
| Break-glass role active past TTL | Emergency privileges unrevoked |
| Request mutates tenant/backup/keyRef post-approval | Scope tampering |
| Recovery targeting production directly instead of isolated target | Promotion gate bypass |
| Old snapshot restore resurrects revoked grants | Rollback/reconciliation failure |
| KMS Unwrap from out-of-scope recovery principal | Excessive privilege |
| Backup manifest/signature mismatch | Backup poisoning or corruption |
| Key recovery from unapproved region/device | Custody/replication risk |
| Missing post-restore audit event | Broken evidence pipeline |
| Unexpired JIT session | Residual recovery access |
| Same person acting as requester and approver | SoD violation |

### 16.1. Metrics Do Not Replace Per-Request Checks

Dashboards show recovery counts, approval latencies, and restore success rates, yet every recovery still needs **scope, purpose, identity, approval, and evidence**. High success rates do not prove authorization security.

## 17. Java 17: Decision Workflow for Recovery Authorization

The example models **evaluating a request prior to issuing execution rights**. It calls no KMS/HSM, reads no backups, restores no keys, and mints no credentials.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Set;

public final class RecoveryAuthorizationDemo {
    enum Role { DATA_OWNER, KEY_CUSTODIAN, SECURITY_APPROVER }
    enum KeyState { ACTIVE, COMPROMISED, DESTROYED, UNKNOWN }
    enum Verdict { BLOCK, AUTHORIZED_FOR_SCOPED_EXECUTION }
    record Scope(String tenant, String backup, String keyRef,
                 String target, String purpose) {
        String canonical() {
            return tenant + "|" + backup + "|" + keyRef + "|"
                    + target + "|" + purpose;
        }
    }
    record Approval(String id, Role role, String scope,
                    Instant expiresAt, boolean strongAuth) {}
    record Evidence(boolean identity, boolean backupIntegrity,
                    boolean isolated, boolean retentionClear,
                    boolean revocationsReconciled, boolean keyCustody,
                    boolean incidentAuthorized, KeyState keyState) {}
    record Request(String requester, Scope scope, String digest,
                   Instant expiresAt, List<Approval> approvals,
                   Evidence evidence) {}

    static Verdict evaluate(Request r, Clock clock) {
        Instant now = clock.instant();
        if (r.scope() == null || r.evidence() == null
                || r.expiresAt() == null || !r.expiresAt().isAfter(now)) {
            return Verdict.BLOCK;
        }
        Evidence e = r.evidence();
        if (!e.identity() || !e.backupIntegrity() || !e.isolated()
                || !e.retentionClear() || !e.revocationsReconciled()
                || !e.keyCustody() || !e.incidentAuthorized()) {
            return Verdict.BLOCK;
        }
        if (e.keyState() == KeyState.COMPROMISED
                || e.keyState() == KeyState.DESTROYED
                || e.keyState() == KeyState.UNKNOWN) return Verdict.BLOCK;
        if (!r.scope().canonical().equals(r.digest())) return Verdict.BLOCK;

        Set<Role> required = Set.of(
                Role.DATA_OWNER, Role.KEY_CUSTODIAN, Role.SECURITY_APPROVER);
        var approved = new java.util.HashSet<Role>();
        var identities = new java.util.HashSet<String>();
        for (Approval a : r.approvals()) {
            if (a.id() == null || a.id().equals(r.requester())
                    || !identities.add(a.id())
                    || !r.scope().canonical().equals(a.scope())
                    || a.expiresAt() == null || !a.expiresAt().isAfter(now)
                    || !a.strongAuth()) return Verdict.BLOCK;
            approved.add(a.role());
        }
        return approved.containsAll(required) && identities.size() >= 3
                ? Verdict.AUTHORIZED_FOR_SCOPED_EXECUTION : Verdict.BLOCK;
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T05:00:00Z"),
                java.time.ZoneOffset.UTC);
        Instant now = clock.instant();
        Scope scope = new Scope("tenant-A", "snapshot-17",
                "kms://tenant-A/orders/kek-v7", "dr-staging",
                "disaster-recovery");
        Evidence evidence = new Evidence(
                true, true, true, true, true, true, true, KeyState.ACTIVE);
        List<Approval> approvals = List.of(
                new Approval("owner-1", Role.DATA_OWNER, scope.canonical(),
                        now.plusSeconds(600), true),
                new Approval("custodian-2", Role.KEY_CUSTODIAN, scope.canonical(),
                        now.plusSeconds(600), true),
                new Approval("security-3", Role.SECURITY_APPROVER, scope.canonical(),
                        now.plusSeconds(600), true));
        Request request = new Request("requester-9", scope,
                scope.canonical(), now.plusSeconds(300), approvals, evidence);
        System.out.println(evaluate(request, clock));
        Scope changed = new Scope("tenant-A", "snapshot-17",
                "kms://tenant-A/orders/kek-v7", "production",
                "disaster-recovery");
        Request tampered = new Request("requester-9", changed,
                scope.canonical(), now.plusSeconds(300), approvals, evidence);
        System.out.println(evaluate(tampered, clock));
    }
}
```

### 17.1. Expected Output

```text
AUTHORIZED_FOR_SCOPED_EXECUTION
BLOCK
```

### 17.2. Demo Limitations

- `Scope.canonical()` illustrates serialization only; production needs canonical encoding, cryptographic digests, and verified approval signatures.
- `Evidence` uses mocked flags; production pulls from backup catalogs, KMS/HSM, identity providers, legal registers, and provenance-backed audits.
- Demo does not verify organizational independence, hardware devices, MFA, HSM attestation, or provider recovery semantics.
- Demo issues no JIT credentials and **executes no restore/Decrypt**. Result is strictly a precheck, not permission to access plaintext.
- Never trust client-supplied request booleans as proof of approval; verify independent approvals, scopes, expiries, and signer identities.

## 18. Policy-as-Code for Recovery Authorization

The YAML below expresses control intent, not syntax for a specific KMS provider:

```yaml
schemaVersion: 1
policyId: "production-key-recovery-v2"
request:
  requireIncidentReference: true
  requireImmutableScope: true
  maxApprovalAgeMinutes: 30
  maxExecutionTtlMinutes: 30
  requesterMayApprove: false
scope:
  required: [tenantId, backupSetId, keyReference, keyPurpose,
             sourceRegion, targetEnvironment, operations]
  rejectScopeChangeAfterApproval: true
  rejectUnknownKeyVersion: true
approvals:
  requiredRoles: [DATA_OWNER, KEY_CUSTODIAN, SECURITY_APPROVER]
  requireDistinctIdentities: true
  requireStrongAuthentication: true
  requireScopeDigestMatch: true
preconditions:
  requireBackupProvenance: true
  requireBackupIntegrity: true
  requireTargetIsolation: true
  requireRetentionAndLegalReview: true
  requireCurrentRevocationReconciliation: true
  requireKeyCustodyVerification: true
  blockCompromisedKeyRestore: true
  rejectUnknownEvidence: true
execution:
  useJustInTimeAccess: true
  requireShortLivedSession: true
  separateBackupRestoreFromKeyUse: true
  separateKeyUseFromDataRead: true
  requirePostRestoreVerification: true
  requireTemporaryGrantRevocation: true
  allowAutomaticRootKeyExport: false
breakGlass:
  namedIdentitiesOnly: true
  requireIndependentAlert: true
  requirePostUseReview: true
  requireAutomaticExpiry: true
audit:
  appendOnly: true
  recordRequestDigest: true
  recordApprovalsAndScope: true
  recordProviderOperationIds: true
  neverLogRawKeyMaterial: true
```

### 18.1. Policy Does Not Enforce Permissions on Its Own

Fields such as `requireBackupIntegrity: true` only mean something when workflows pull evidence from backup catalogs/manifests and validate signatures/checksums. `separateBackupRestoreFromKeyUse: true` requires matching IAM roles, KMS policies, and API boundaries.

### 18.2. Deny-by-Default

If key version, target environment, tenant owner, approval status, or backup provenance is unknown, requests must **BLOCK/QUARANTINE**. Never fall back to defaults like "shared tenant", "current region", or "key alias current" to infer scope.

## 19. Recovery Authorization Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Request missing incident ID or requester identity | **BLOCK** |
| Requester self-approves or approvers share identity | **BLOCK** |
| Approval expired or scope digest mismatch | **BLOCK** |
| Unauthenticated backup manifest/provenance | **QUARANTINE** |
| Key state UNKNOWN or COMPROMISED | **BLOCK normal recovery** |
| Key DESTROYED and provider supports no restore | **BLOCK** |
| Target is production when approval covers only staging | **BLOCK** |
| Tenant A requests yet backup holds tenant B | **BLOCK** |
| Legal hold unverified | **BLOCK** |
| Old snapshot contains revoked grants | Quarantine, reconcile current state |
| Backup restores yet lacks Unwrap permission | Ciphertext restored; key operation **DENIED** |
| Key custodian restores key service yet lacks object ACL | Cannot read plaintext |
| KMS Unwrap context mismatches tenant/object | **DENY** |
| JIT session active beyond TTL | Revoke + alert |
| Restore succeeds yet AEAD tag fails | **QUARANTINE**, no promotion |
| Staging restore verified yet lacks promotion approval | No production promotion |
| Audit sink unavailable | Halt or use approved audit fallback |

### 19.1. Positive Tests

- Properly scoped requests with valid backup provenance/integrity and sufficient approvers advance to **scoped execution**.
- Backup operators restoring ciphertext without Decrypt grants fail at the key-use step.
- Key custodians restoring key services without data ACLs cannot read objects.
- Expired JIT permissions are revoked; new requests need fresh approvals.
- Clean-room restores preserve tenant isolation, revocations, and audit evidence.

### 19.2. Integration Tests

Unit tests with mocked booleans do not prove real IAM. Test actual identities/roles, KMS/HSM test keys, and backup fixtures; verify direct API calls, inherited grants, impersonation, session expiry, and cross-tenant denial.

## 20. Case Study A: Ransomware Damages Database and Targets the Recovery Path

An orders platform suffers ransomware corrupting the production database. The newest clean backup sits inside immutable storage. DEKs are wrapped by a KEK in KMS. The attacker also compromised an application platform admin account and tries to delete backups or grant broad Decrypt access.

### 20.1. Request and Controls

The Incident Commander opens a request scoped to tenant A's orders dataset, pre-ransomware snapshot, clean-room target in the DR region, verified KEK version, and short TTL. Operations include only restoring encrypted backups and verifying integrity; reading plaintext requires separate approval.

1. Security isolates the compromised admin identity and confirms all sessions/grants are gone.
2. Backup operator retrieves the immutable snapshot, checks signed manifests, provenance, and clean point.
3. Data owner confirms tenant/dataset/retention; key custodian confirms key state/material version.
4. Security approver confirms key is uncompromised and request scope is immutable.
5. Quorum approves prior to issuing JIT access.
6. Ciphertext restores into the clean room; disconnected from production networks.
7. Application identity Unwraps/Decrypts only verification targets; operators do not browse all data.
8. Reconcile grants, deletion tombstones, and IAM state newer than the snapshot.
9. Verifier confirms AEAD tags, business consistency, and absence of malware/tampered config.
10. Production promotion needs separate approval, followed by revoking all recovery grants.

### 20.2. Lesson

Restoring an old snapshot straight to production can resurrect **revoked service accounts, users, grants, or credentials**. Recovery finishes only after exact backup, tenant, target, key version, integrity, revocations, and auditing are verified.

## 21. Case Study B: Primary KMS Region Loses Availability

A payments application uses KMS in the primary region. The region suffers a prolonged outage; ciphertext and backups stay accessible yet workloads cannot Unwrap DEKs. The system's DR plan uses replicas/key services in a second region.

### 21.1. Authorization Decisions

- Who confirms the outage and authorizes DR activation?
- Do replicas share matching key material semantics/provider guarantees?
- Which principals may use replicas, in which region/account?
- Does data residency permit processing plaintext in the DR region?
- Do backup metadata and key references match replicas/versions?
- Must DEKs rewrap under a recovery KEK or simply switch endpoints?
- When the primary region returns, how are split-brain or key policy rollbacks prevented?

### 21.2. Safe Procedure

1. IC confirms incident and opens a scoped/epoched DR request.
2. Key custodian checks provider status, replica state, key versions, and recoverability.
3. Data owner/legal confirms destination region compliance.
4. Security approver checks IAM, target isolation, and blast radius.
5. Quorum grants JIT rights to DR workload identities.
6. Restore/verify using test objects and scoped production samples.
7. Monitor KMS operations, latency, failures, and access patterns.
8. On failback, use cutover epochs, drain writers, and reconcile key versions/grants before switching routes.

### 21.3. Lesson

Same-named key references across two regions may point to distinct material or resources. Only provider-supported replicas/verified material mappings prove compatibility. Operators do not need plaintext access merely because they coordinate failover.

## 22. Recovery Authorization Runbook

The runbook below is a reference workflow for controlled recovery. Tailor KMS/HSM/backup steps to your provider, key types, architecture, and policies.

### Phase A — Open Request and Define Scope

1. Create an **incident/request ID** and assign coordinator.
2. Authenticate requester, role, and session/device per risk policy.
3. Identify tenant/data owner, backup set, data class, key purpose, keyRef/version.
4. Record source account/region, target environment, operations, and purpose.
5. Define RTO/RPO requirements and recovery rationale.
6. Freeze scope via request version/digest; disallow silent edits.

**Gate A:** missing identity, scope, purpose, or key reference → **BLOCK**.

### Phase B — Verify Backup and Key Custody

7. Fetch manifest/catalog from trusted sources.
8. Verify provenance, signatures/checksums, completeness, and snapshot consistency.
9. Scan for malware/config tampering in clean room if threat model requires.
10. Verify key objects/material versions, provider semantics, key states, and custody.
11. Determine whether keys are compromised/retired/destroyed.
12. Check legal holds, retention, residency, and tenant ownership.

**Gate B:** untrusted backup, key state UNKNOWN/COMPROMISED, or failed legal checks → **BLOCK/QUARANTINE**.

### Phase C — Collect Independent Approvals

13. Data owner confirms authority to recover data and tenant.
14. Key custodian confirms key version/custody/recovery capability.
15. Security approver confirms threats, target isolation, key usage, and blast radius.
16. Legal/compliance joins for retention, legal holds, or special obligations.
17. Verify requester did not self-approve; approvers hold distinct identities/roles.
18. Verify scope digest, approval expiry, and strong authentication.

**Gate C:** insufficient quorum or scope mismatch → **BLOCK**.

### Phase D — Grant Access and Execute in Isolation

19. Issue **JIT role/session** with minimal TTL and operations.
20. Restore encrypted backups into isolated staging/clean room.
21. Run integrity, schema, malware/configuration, and consistency checks.
22. If Decrypt is needed, issue separate grants strictly to approved application identities and object scopes.
23. Use exact key versions/contexts/AAD; never export raw KEKs or plaintext DEKs outside custody policy.
24. Log provider request IDs, operation outcomes, and audit events.

**Gate D:** KMS context/AEAD/tag mismatch or target isolation failure → **QUARANTINE**, no promotion.

### Phase E — Verify, Reconcile, and Promote

25. Verify restored data against test/business invariants.
26. Reconcile deletion tombstones, grants/revocations, tenant statuses, and policy epochs newer than the backup.
27. Confirm key usage/IAM did not widen permissions past scope.
28. Data owner and promotion approver approve pushing data to production.
29. Execute cutover/failback with fencing, avoiding split-brain or stale writers.
30. Revoke JIT sessions/grants and confirm permissions expired.

**Gate E:** missing promotion approval or current-state reconciliation → keep out of production.

### Phase F — Closeout and Post-Review

31. Record completion/failure/quarantine status, timestamps, and evidence references.
32. Independent auditor reconciles request, approvals, provider operations, and data checks.
33. Close break-glass sessions; rotate emergency credentials if needed.
34. Update inventories, DR runbooks, RTO/RPO metrics, and lessons learned.
35. Confirm residual risks and owners for remaining action items.

### 22.1. Completion Criteria

Recovery marks **COMPLETED** only when backup provenance/integrity PASS; exact tenant, data class, key version, and target restored; key usage and object authorization verified independently; current revocations/tombstones/retention reconciled; data verified; JIT rights revoked; audit evidence and independent verification complete.

### 22.2. Stop Conditions

Halt or move to QUARANTINED if requester/approver identities fail verification; scope changes post-approval; backup manifest or key provenance fails; a compromised key is requested for active production; legal holds/residency/tenant ownership remain unclear; key references/material versions mismatch; AEAD tag/AAD/signature checks fail; or auditing/temporary permission revocation fails.

## 23. Anti-Patterns in Recovery Authorization

| Anti-Pattern | Risk | Proper Practice |
|---|---|---|
| Single admin can restore, Unwrap, and read all tenants | Recovery turns into exfiltration | Separate backup, key use, and object access |
| Request holds only an approved flag | Unknown who approved or over what scope | Approver identity + request digest + expiry |
| Requester self-approves | Self-authorization | SoD and independent quorum |
| Shared break-glass accounts | Zero accountability | Named identities, TTL, alerts, post-review |
| Restoring directly to production | Backup poisoning/rollback | Isolated staging and promotion gates |
| Trusting checksums stored beside backups | Attackers swap both | Signed manifests/protected catalogs |
| Assuming newest backup is always clean | Ransomware may reside inside snapshots | Clean-point analysis, scanning, restore tests |
| Restoring old snapshots while ignoring tombstones | Revoked users/grants resurrect | Reconcile authoritative current state |
| Key custodians reading plaintext | Custody escalates into data access | Application identity + object ACLs |
| Restoring compromised keys into active use | Restores attacker capability | Security recovery, replace keys, re-encrypt |
| Treating key policy backups as key material backups | Cannot use keys post-restore | Distinguish metadata/material/provider features |
| Copying key IDs to DR region assuming identical material | Decryption fails or uses wrong keys | Provider-supported replicas/verified mappings |
| Granting permanent recovery roles | Elevated privileges linger indefinitely | JIT/short TTL/auto-revoke |
| Changing target/tenant post-approval | Approval no longer covers action | Immutable scope and re-approval |
| Reusing backup restore approval for KMS Decrypt | Overly broad privileges | Operation-specific approvals |
| Ignoring legal holds/retention | Violates obligations or restores deleted data | Legal/data-owner reviews |
| Treating HSM backups like plain files | Breaks custody/tamper boundaries | Vendor ceremonies, M-of-N, auditing |
| Slicing key bytes arbitrarily into shares | Unproven threshold security | Vetted split-knowledge/threshold mechanisms |
| Omitting JIT sessions and provider request IDs from logs | Unauditable recovery | Append-only evidence |
| Letting operators edit/delete audits | Conceals misuse | Permission-separated/immutable audit sinks |
| Retrying restores infinitely with old approvals | Replay/stale authorization | Idempotency, expiry, state revalidation |
| Promoting data purely because decryption worked | Flawed schemas/tenants/business states | Data validation and promotion approvals |
| Handing raw KEKs to operators for DR convenience | Expands blast radius | KMS/HSM replicas, scoped unwraps, brokers |
| Restoring private signing keys solely to Verify | Opens unnecessary Sign surface | Public verification keys/trust archives |
| Failing to revoke break-glass post-recovery | Emergency access becomes permanent backdoor | Revoke + credential rotation + reviews |

## 24. Pre-, During-, and Post-Recovery Checklist

**A. Request and Scope**

- [ ] Incident/request ID, requester identity, and purpose verified.
- [ ] Tenant/data owner, backup set, data class, key purpose, and immutable keyRef/version explicit.
- [ ] Source region/account, target environment, and operations bounded.
- [ ] Scope digest/version locked; edits demand fresh approval.
- [ ] TTL/RTO/RPO and recovery rationale recorded.

**B. Identities and Approvals**

- [ ] Requesters/approvers use named identities, strong auth, and compliant sessions/devices.
- [ ] Requester does not self-approve; approvers are independent per SoD.
- [ ] Data owner, key custodian, Security, and Legal/Compliance approved their respective parts.
- [ ] Approvals bind exact scope digest, keyRef, target, operations, and expiry.
- [ ] Break-glass enforces eligibility, TTL, independent alerts, and post-use reviews.

**C. Backup and Key Integrity**

- [ ] Backup provenance, manifest signatures/checksums, completeness, and consistency PASS.
- [ ] Backups/targets scanned for malware/configuration in isolation where needed.
- [ ] Key material/versions/custody/provider recovery semantics verified.
- [ ] Compromised/disabled/destroyed keys classified; never auto-restore old keys.
- [ ] AAD, encryption contexts, nonces/tags, and key references preserved.

**D. Execution and Data Access**

- [ ] Backup restore, key recovery, key use, and data reads remain separate rights.
- [ ] JIT permissions carry TTLs and minimal operation/resource scopes.
- [ ] Restored into isolated staging/clean room prior to promotion.
- [ ] KMS/HSM operations use exact principals, keyRefs, contexts, and tenants.
- [ ] Operators never receive raw KEKs/plaintext outside custody policy.
- [ ] AEAD/signature/integrity and business checks completed.

**E. Post-Restore**

- [ ] Current revocations, deletion tombstones, tenant statuses, and retention reconciled.
- [ ] Region/residency and data processor permissions compliant.
- [ ] Separate promotion approval granted.
- [ ] Temporary roles/grants/sessions revoked and verified.
- [ ] Append-only audit evidence holds no raw keys/plaintext.
- [ ] Independent verifier confirms results and residual risks.

## 25. Self-Check Questions

**1. What is recovery authorization?**  
Policies defining who can request, approve, execute, and verify recovery within specific scopes, purposes, targets, and timeframes.

**2. Does permission to restore backups equal permission to Decrypt?**  
No. Restore may only move ciphertext into storage; Decrypt requires separate key-use authorization and object ACLs.

**3. Does permission to recover keys equal permission to read all data?**  
No. Key custodians manage key custody; application identities still require per-object/tenant authorization.

**4. Why is recovery a privileged action?**  
It can unlock data, restore revoked permissions, alter key policies, and impact both confidentiality and availability.

**5. Which attributes belong in a recovery scope?**  
Incident ID, requester, tenant, backup set, data class, keyRef/version, purpose, operations, source/target regions, TTL, and approvals.

**6. What does separation of duties prevent?**  
Prevents one individual from creating requests, self-approving, executing, and self-certifying outcomes.

**7. How does dual control differ from split knowledge?**  
Dual control requires multiple participants to authorize/perform actions; split knowledge splits secret info so no individual holds all of it.

**8. Is M-of-N approval always threshold cryptography?**  
No. Approval quorums and threshold key material are distinct mechanisms.

**9. Should break-glass be a shared admin account?**  
No. Use named identities, bounded scopes, TTLs, alerting, auditing, and post-reviews.

**10. When must restoration target a clean room?**  
During ransomware, suspected compromises, backup poisoning, or whenever snapshots need inspection before connecting to production.

**11. Why verify backup provenance?**  
To confirm backups came from trusted sources, match the right dataset/tenant, and were not substituted.

**12. Are checksums enough to prove backup authenticity?**  
No if attackers can alter both backups and checksums. Require protected manifests/signatures/catalogs.

**13. What is a rollback attack in recovery?**  
Restoring old snapshots to resurrect revoked grants, credentials, users, or policies.

**14. What must be reconciled post-restore?**  
Deletion tombstones, tenant statuses, user offboarding, consents, IAM grants, object ACLs, key states, and retention.

**15. Do identical KMS key IDs in two regions prove identical key material?**  
No. Require provider-supported replicas or verified material mappings.

**16. Is backing up key policies enough to recover keys?**  
No. Policies/aliases/metadata are not key material.

**17. Do provider-managed KMSs always permit exporting/restoring key material?**  
No. They may only support replicas/re-enabling/provider recovery; check specific semantics.

**18. Why not automatically restore compromised keys?**  
Because attackers may still hold raw material or retain usage capabilities.

**19. Is recovering private signing keys needed to Verify historical signatures?**  
Usually no; verification uses public keys and appropriate trust evidence.

**20. Why do recovery requests need immutable scope?**  
So operators cannot switch tenants, backups, key versions, or targets after approval.

**21. What are approval digests used for?**  
Binding approvals to request contents; tampering with scope invalidates the digest.

**22. What are the benefits of JIT access?**  
Grants permissions strictly for required windows and scopes, then automatically revokes them.

**23. Why check legal holds before restoring?**  
They may mandate preserving data without automatically granting operators plaintext read rights.

**24. How can restoring old snapshots violate privacy deletions?**  
They can restore previously deleted records; tombstones and deletion workflows must re-apply.

**25. Does encryption context replace object authorization?**  
No. Context binds crypto operations; applications must still authorize callers per object.

**26. If AEAD tags fail post-restore, should AAD be dropped to open data?**  
No. Quarantine and investigate metadata/keys/context; never drop integrity protection.

**27. What must recovery audits record?**  
Request/scope, approvers, keyRef, operations, provider request IDs, targets, outcomes, and evidence references; never raw keys/plaintext.

**28. When can staging promote to production?**  
After integrity/business checks, current-state reconciliation, tenant isolation tests, and separate promotion approval.

**29. What if JIT sessions remain active post-recovery?**  
That is residual privileged access; revoke, alert, and audit whether out-of-scope use occurred.

**30. What is the core principle of recovery authorization?**  
**Grant strictly the right people, the right permissions, the right backup/key/data scope, the right environment, and the right duration; separate restore, key use, and plaintext access; audit and verify every step.**

## 26. Quick Glossary and Conclusion

| Term | Meaning |
|---|---|
| **Recovery authorization** | Conditional rights to request/approve/execute/verify recovery |
| **Backup restore** | Returning backup artifacts to storage/targets |
| **Key recovery** | Restoring key objects/material/replicas or recovery capabilities |
| **Key use** | Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify within scope |
| **Data/object authorization** | Read/write permissions per tenant, owner, and purpose |
| **SoD** | Separation of Duties |
| **Dual control** | Two independent people jointly controlling an action |
| **M-of-N** | Quorum of M out of N custodians/approvers |
| **Split knowledge** | Dividing info/secrets among custodians |
| **Break-glass** | Scoped, time-bounded, audited emergency access |
| **JIT access** | Temporary permissions issued on demand |
| **Clean room** | Isolated environment for recovery/inspection |
| **Provenance** | Origin and custody chain of backups/keys |
| **Anti-rollback** | Blocking old snapshots from restoring revoked states/rights |
| **Deletion tombstone** | Record proving deletion, re-applied post-restore |
| **Envelope encryption** | Encrypting data with DEKs, wrapping DEKs with KEKs |
| **KMS/HSM** | Services/devices protecting key material and running crypto ops |
| **Immutable scope** | Scope locked post-approval without re-approval |
| **Promotion approval** | Dedicated approval before moving staging data to production |
| **Evidence bundle** | Records of requests, approvals, integrity, provider actions, and checks |

**Recovery authorization is the boundary between recoverability and authority to use recovered assets.** An operator may restore ciphertext without reading plaintext; key custodians may restore key services without accessing all tenants; application workloads may Unwrap/Decrypt solely objects matching their ACLs and purposes.

Across the **generation → provisioning → storage → usage → rotation → revocation → destruction** lifecycle, backup/recovery must uphold boundaries of key purpose, tenant, data class, region, and custody. Authenticate backup provenance/integrity, block rollbacks, enforce immutable approval scopes, SoD/dual control, JIT access, and independent auditing. With KMS/HSM, verify exact provider semantics rather than assuming uniform export, restore, or replication behavior.

A secure workflow concludes when **the exact backup is verified, the exact key version runs within exact scope, data passes checks, revocations/retention reconcile, temporary rights are revoked, and evidence resides independently**. Recovery is never a shortcut to broader permissions; it is a privileged workflow requiring end-to-end proof.
