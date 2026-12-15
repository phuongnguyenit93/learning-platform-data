# Key Owner — Ownership and Accountability for Cryptographic Keys

> **Chapter:** Key inventory  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from creation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **key owner** in key management and distinguish the accountable owner from **key custodian**, technical holder, key administrator, service owner, and data owner.
2. Explain why a **key inventory must assign a clear accountable person/team** for each key or controlled key group, even when keys reside in a KMS/HSM and are non-exportable.
3. Design an inventory record containing **owner, backup owner, key purpose, scope, custodian, state, cryptoperiod, data dependencies, version, policy, and audit**.
4. Apply **RACI**, least privilege, separation of duties, change approvals, and periodic reviews across key management workflows.
5. Assign responsibilities across the **create, provision, use, rotation, revocation, backup/DR, cryptographic erasure, and destruction** lifecycle.
6. Distinguish ownership across **DEK, KEK, master/root key, signing key, TLS private key, PSK, and pepper**.
7. Handle **ownerless keys**, team changes, ownership transfers, system decommissioning, and key compromise incidents.
8. Read **JSON, Java, and SQL** examples to detect inventory records missing owners, enforce policy checks, and organize operational work.

## 2. Who Is the Key Owner?

The **key owner** is the **entity assigned organizational accountability** for a cryptographic key or defined key scope. The key owner is responsible for ensuring the key has a valid purpose, appropriate users and systems are authorized, its lifecycle is managed, and risks are handled per policy.

In an enterprise, the key owner is typically **a stable role or business/engineering team**, paired with **a primary accountable individual and an alternate** under internal procedures. The key owner does not necessarily execute every KMS/HSM operation personally.

Examples:

- **Payments Security Owner** is accountable for payment-order signing keys.
- **Billing Platform Owner** is accountable for KEKs protecting invoice data.
- **Identity Security Owner** is accountable for access-token signing keys and their rotation policy.
- **PKI/Infrastructure Owner** is accountable for CA keys or a trust-anchor layer, with elevated approval gates given the broad impact.

These team names are **illustrative examples**, not a prescribed org chart. What matters is **who holds decision-making authority and who must respond during an incident**, not department labels.

### 2.1. Key Owner Does Not Mean Knowing the Key Bytes

This is the most common source of confusion:

- **Ownership** is accountability for purpose, scope, permissions, risk, rotation/revocation plans, and destruction.
- **Custody** is the safeguarding, operation, or technical control of key material.
- **Possession** is when a principal actually holds, reads, or retains key bytes or uses a key handle.
- **Usage permission** is authorization to invoke specific operations such as `Encrypt`, `Decrypt`, `Sign`, `Verify`, `Wrap`, or `Unwrap`.

A key owner may **lack `Decrypt` or key-material export permissions**—which is often the right design to reduce risk. Conversely, a workload with `Decrypt` access may **lack authority** to set cryptoperiods or approve key destruction.

> **Core governance question:** If a key is compromised, nearing expiration, or nobody knows where it is still used, **who must make the decision and ensure resolution is completed?**

If the inventory cannot answer this, the key is not fully governed.

## 3. Why Key Owner Is a Critical Field in Key Inventory

An organization may manage thousands of keys across AWS KMS, Google Cloud KMS, Azure Key Vault, HSMs, application keystores, service meshes, CI/CD, or PKI systems. **A technical list of keys cannot by itself state each key's business purpose and accountability.**

Lacking a clear owner leads to:

1. **Forgotten rotation:** nobody determines when to rotate keys or verify readability of legacy data.
2. **Overly broad permissions:** grants accumulate over years with no one approving or reviewing them.
3. **Unused keys lingering:** resources incur costs or widen the attack surface with nobody authorized to destroy them.
4. **Loss of recoverability:** KEKs/private keys get destroyed while backups still depend on them.
5. **Slow incident response:** SOC spots anomalous decryption access but cannot locate an owner to assess blast radius.
6. **Out-of-sync ownership changes:** a team shuts down while keys remain tied to a departed employee's email.
7. **Inability to prove controls:** when auditors ask "who approved and reviewed key usage?", the enterprise has only raw API logs.
8. **Concentration risk:** one master key protects multiple systems with no accountable group coordinating dependent parties.

A key inventory must therefore combine **technical metadata** (key ID, algorithm, location, state) with **governance metadata** (owner, purpose, approvals, review dates, dependencies, policy).

### 3.1. Example: "Key ID Present, Owner Missing"

```text
key-id: prod-payments-kek-2026
algorithm: AES-256
provider: managed KMS
state: ENABLED
last-used: recent
owner: null
```

This record cannot answer:

- Which team has authority to change policies or approve grants?
- Which DEKs and datasets does this key protect?
- If rotation is needed, who plans rewrapping and tests restores?
- If compromise is suspected, who decides whether data must be re-encrypted?
- Once unused, who has authority to approve destruction?

**Key ID serves APIs; owner serves accountability and decision-making. Both fields complement each other.**

## 4. Distinguishing Key Owner from Related Roles

| Role | Primary Responsibilities | Requires Access to Key Material? |
| --- | --- | --- |
| **Key owner** | Ultimate accountability for purpose, policy, lifecycle, risk, and approvals | **No** |
| **Backup/delegate owner** | Covers when the owner is unavailable within delegated authority | **No** |
| **Key custodian** | Safeguards, monitors, or performs operational key tasks per procedure | Architecture-dependent; prefer minimal permissions |
| **KMS/HSM administrator** | Operates platform, configures resources, supports backup/HA, assigned technical rights | Not implicitly granted export/decrypt |
| **Data owner** | Determines data classification, retention, and data processing rights | **No** |
| **Application/service owner** | Accountable for systems calling crypto APIs, integration, and service incidents | Only within required operational scope |
| **Security architect/policy owner** | Defines algorithm standards, cryptoperiods, access models, and controls | **No** |
| **IAM administrator** | Grants/modifies/revokes permissions per policy/approvals | Not implicitly granted key usage |
| **Auditor/SOC** | Monitors events, reviews controls, and investigates anomalies | **No** |
| **Incident commander** | Coordinates incident response across owners and stakeholders | Under controlled emergency authority |

One person may wear multiple hats in a small organization, yet **conflicts of interest and privilege boundaries must remain clear**. For high-impact keys, enforce separation of duties among those who **propose**, **approve**, and **execute** sensitive changes.

### 4.1. Key Owner Differs from an IAM Role Named "Owner"

A cloud product may name a permission or role `Owner`, `Key Administrator`, or `CryptoKey Encrypter/Decrypter`. Those are **provider-defined resource permissions**.

**Key owner in an inventory is an organizational governance concept.** Assigning a cloud `Owner` role to a service account does not make that service account an accountable business owner or grant it authority to approve key destruction.

Similarly, `createdBy` only records who created the resource at one moment; **the creator is not necessarily the current owner**.

### 4.2. Designate One Primary Accountable Owner

A single key can serve multiple systems. Establish **one formal primary accountability point** for lifecycle decisions while also listing **stakeholder/dependent owners** who must be consulted.

If "three owners share responsibility" with no final decision-maker, nobody may step up when destruction or an incident hits. A sound model includes:

- **Primary accountable owner**: a stably named team/role.
- **Named accountable person/on-call**: current point of contact and alternate.
- **Technical custodian**: team operating the KMS/HSM or secret manager.
- **Dependent data/application owners**: parties consulted whenever data impact occurs.
- **Security approver**: role approving exceptions/risks when policy requires.

## 5. What Decisions Must a Key Owner Make?

For ownership to act as a real control rather than a text field, the organization must define the owner's **decision rights and obligations**.

### 5.1. Before Key Creation

The owner must answer:

- What **purpose** does the key serve: data encryption, key wrapping, digital signing, MAC, TLS, or another task?
- Which data, applications, and tenants are protected?
- Does the key require **KMS/HSM, non-exportable, BYOK/HYOK**, or approved software storage?
- Which algorithms, strengths, key usages, lifetimes, and provisioning methods are allowed?
- Who is permitted to call `Encrypt`/`Decrypt`/`Sign`/`Unwrap` or alter policies?
- If compromised, lost, or revoked, which data and systems are affected?
- Are backup/DR and cross-provider portability required?
- Do the owner and backup owner hold sufficient authority for the key's risk tier?

### 5.2. During Active Use

The owner is accountable for ensuring:

1. The inventory reflects the **current purpose and owner**.
2. Access permissions are **approved, minimal, and periodically reviewed**.
3. Key state, expiration, cryptoperiod, and rotation plans are never neglected.
4. Major changes—export, import, disable, broad grants, multi-region replication, or scheduled deletion—have appropriate controls.
5. Operations teams maintain runbooks for KMS/HSM outages and key incidents.
6. Dependent apps understand ciphertext formats, wrapped DEKs, key references, and key versions.
7. Logs and execution evidence back up decisions—not merely promises in documentation.

### 5.3. Upon Retirement or Incident

The owner must participate in deciding:

- Is the key still required to **decrypt/verify historical data**?
- Which actions are needed: **rotate, rewrap, re-encrypt, revoke grant, disable, or destroy**?
- Must data owners, SOC, compliance, or customers be notified?
- Does ownership need to transfer when a service changes hands?
- When is destruction valid under retention rules and restore capabilities?

**Never equate "key is disabled" with "no remaining risk," or "non-exportable key" with "cannot be abused."**

## 6. Designing Owner Metadata in a Key Inventory

An inventory record should carry enough detail to **locate the owner, clarify accountability, assess blast radius, and drive lifecycle decisions**.

### 6.1. Essential Field Groups

| Group | Example Fields | Meaning |
| --- | --- | --- |
| **Identity** | `inventoryId`, `providerKeyId`, `version`, `keyAlias` | Point to the exact key; avoid confusing aliases with key material |
| **Organization** | `ownerTeamId`, `primaryContactId`, `backupOwnerId` | Identify accountability and alternate contacts |
| **Operations** | `custodianTeamId`, `platformOwnerId`, `supportQueue` | Know who executes technical changes |
| **Dependencies** | `applicationIds`, `dataAssetIds`, `tenantScope` | Assess impacted systems and datasets |
| **Purpose** | `keyPurpose`, `usageAllowlist`, `dataClassification` | Classify permitted cryptographic operations |
| **Cryptography** | `algorithm`, `keySizeOrCurve`, `provider`, `protectionBoundary` | Track strength and storage boundary |
| **State** | `state`, `enabledAt`, `retiredAt` | Track lifecycle; avoid mixing active/disabled/destroyed |
| **Schedule** | `createdAt`, `rotationDueAt`, `lastReviewAt` | Plan reviews and rotations |
| **Policy** | `policyRef`, `approvalTicket`, `exceptionRef` | Trace approval basis |
| **Recovery** | `backupPlanRef`, `restoreTestAt`, `retentionRef` | Prevent deleting keys still needed by backups |
| **Audit** | `lastAccessReviewAt`, `changeLogRef`, `incidentRef` | Prove decisions and historical events |
| **Scope** | `environment`, `region`, `trustDomain` | Prevent dev/prod mix-ups or cross-tenant leaks |

**Never store raw key material, private keys, seeds, PSKs, peppers, plaintext DEKs, or secret recovery materials inside the inventory.** Inventory stores **references and metadata**, not a duplicate secret vault.

### 6.2. Choosing Durable Owner Identifiers

Avoid recording only:

```text
owner: "Minh"
ownerEmail: "minh@example.invalid"
```

because emails and personnel change. Instead:

```text
ownerTeamId: "team-billing-platform"
primaryContactId: "employee-opaque-482"
backupOwnerTeamId: "team-security-operations"
supportQueue: "queue-billing-crypto"
```

These illustrative values must reconcile against an **actual directory/CMDB**. Durable team IDs tie ownership to an **organizational role**, while individual contacts/on-call rotations update cleanly via the directory.

A backup team **does not automatically hold admin privileges on all keys**: execution rights must follow RACI and defined delegation workflows.

### 6.3. An Alias Is Not a Key Version

An alias like `billing-kek-prod` can be repointed to another key during rotation. The inventory must distinguish:

- **Logical key / key family**: the asset at the business and policy level.
- **Concrete key resource / key material version**: the specific version capable of decrypting/verifying historical data.
- **Alias**: a provider-level reference whose target can change.
- **Ownership**: can be maintained at the key family level and inherited cleanly down to versions.

Do not record "owner of the alias" while neglecting historical key versions or resources no longer targeted by the alias yet still required for backups.

## 7. Example Inventory Record with Owner

```json
{
  "inventoryId": "cryptokey-100287",
  "provider": "managed-kms",
  "providerKeyRef": "kms://prod-region/keys/billing-kek-v4",
  "logicalKeyName": "billing-invoice-kek",
  "keyVersion": "4",
  "environment": "production",
  "tenantScope": "billing-tenants",
  "purpose": "wrap-dek",
  "keyType": "symmetric",
  "algorithm": "AES-256",
  "usageAllowlist": ["wrap", "unwrap"],
  "dataClassification": "confidential",
  "state": "enabled",
  "owner": {
    "ownerTeamId": "team-billing-platform",
    "primaryContactId": "employee-opaque-482",
    "backupOwnerTeamId": "team-security-operations",
    "approvalPolicyRef": "policy/crypto-ownership/v2"
  },
  "custodianTeamId": "team-kms-platform",
  "dependentApplications": ["billing-api", "invoice-archive"],
  "dependentDataAssets": ["invoices-v2"],
  "createdAt": "2026-07-01T09:00:00Z",
  "rotationDueAt": "2027-07-01T09:00:00Z",
  "lastOwnerReviewAt": "2026-10-01T09:00:00Z",
  "retentionPolicyRef": "retention/invoice-archive",
  "restoreRunbookRef": "runbook/restore-invoice-keys",
  "lastRestoreTestAt": "2026-09-15T10:00:00Z",
  "lastAccessReviewRef": "review/access/billing-kek-2026q3"
}
```

**This is an illustrative structure**, not a mandatory schema for any KMS product. Rotation periods and dates in the example are **not universal defaults**. URIs and IDs are fictitious placeholders for learning.

Principles to uphold:

1. **Separate owner and custodian**; never infer owner from the key creator.
2. Any mutable field requires **audit history** showing who changed it and why.
3. **Never contain plaintext key material.**
4. Key/version references must be exact enough for dependency inventorying.
5. `enabled` covers only part of the lifecycle; track **approved for new encryption** vs. **decrypt-only** when policy requires.
6. Reviews and rotations must generate **actionable tasks with owners**, not passive calendar dates.
7. If a key covers many assets, store dependencies as relational/CMDB links for querying and updates rather than a free-text description.

## 8. RACI Model for Key Owners

**RACI** assigns responsibilities as follows:

- **R — Responsible:** person/team directly executing the task.
- **A — Accountable:** person/team bearing ultimate accountability and approval authority per policy.
- **C — Consulted:** parties providing input before decisions.
- **I — Informed:** parties notified of outcomes.

Illustrative responsibility matrix for a data-protection key:

| Activity | Key Owner | Key Custodian / KMS Team | Data Owner | Security | SOC / Audit |
| --- | --- | --- | --- | --- | --- |
| Define key purpose and scope | **A** | C | **R** | C | I |
| Create key resource per approved request | **A** | **R** | C | C | I |
| Define algorithm/strength policy | C | C | C | **A/R** | I |
| Grant key usage per business need | **A** | **R** | C | C | I |
| Conduct periodic grant/usage review | **A** | R | C | C | I |
| Plan rotation | **A** | R | C | C | I |
| Execute rotation/rewrap | **A** | **R** | C | C | I |
| Coordinate impact assessment on suspected compromise | **A** | R | C | C | **R** |
| Decide key destruction after dependency reconciliation | **A** | R | C | C | I |
| Independent audit | I | C | I | C | **A/R** |

**This is an example for discussion**, not a mandatory authorization template. In real organizations, security, data owners, or risk committees may hold **A** for certain activities based on regulations, standards, or sensitivity tiers.

A solid RACI enforces **exactly one A per decision**, avoiding "everyone participates, nobody is ultimately accountable."

### 8.1. When Are Dual Control or Quorum Needed?

For CA root keys, broad-scope master keys, financial signing keys, or irreversible destruction actions, consider requiring:

- Two independent approvers/operators under **dual control**.
- M-of-N approvals or quorum within the HSM/KMS where supported.
- Separating the approver from the person executing the change.
- Restricted break-glass access with short TTLs and post-incident review.

Not every short-lived DEK requires a review board. Control strength should be **proportional to impact**, key volume, automation, and compliance obligations.

## 9. Key Lifecycle Viewed Through Owner Responsibilities

```mermaid
flowchart TD
    A["Need to protect data or signatures"] --> B["Define key owner, purpose, and scope"]
    B --> C["Approve policy and create key"]
    C --> D["Provision permissions and register in inventory"]
    D --> E["Use, monitor, review"]
    E --> F{"Rotation due / permission change / incident?"}
    F -->|"No"| E
    F -->|"Yes"| G["Owner assesses impact and approves plan"]
    G --> H["Custodian/workload executes change"]
    H --> I["Test decryption/verify and update inventory"]
    I --> J{"Remaining dependencies or retention?"}
    J -->|"Yes"| E
    J -->|"No"| K["Approve destruction, verify, and record audit"]
```

### 9.1. At Key Creation

- **Owner** confirms purpose, algorithm/key usage, dataset, and risk.
- **Custodian** creates the key in an approved KMS/HSM/provider.
- **Inventory** records key reference, owner, version, scope, policy, and support contacts.
- **Security** or designated approvers review policy exceptions.

**Never create keys first and "backfill the owner later for paperwork"** as a default habit. Especially for production keys, the owner should be established before granting usage permissions.

### 9.2. During Provisioning and Use

The owner must know **who has key usage permissions and why**, particularly:

- `Encrypt` vs. `Decrypt`: different exposure risks regarding plaintext.
- `Wrap` vs. `Unwrap`: different risks regarding DEK recovery.
- `Sign`: creates signature assertions with potentially high abuse impact.
- `Verify`: typically uses public keys and does not require the private key.
- `Export`: can enlarge the attack surface or violate policy.
- `Disable`/`Delete`: impacts availability and retention.
- `UpdatePolicy`/`Grant`: can expand privileges to other principals.

**The owner approves the permission scope, yet should not implicitly possess all those operational rights.**

### 9.3. During Periodic Reviews

Questions to answer:

1. Are the owner and backup owner still active in the organization?
2. Do the dependent applications and datasets still exist?
3. Are any permissions stale, principals inactive, or grants exceeding scope?
4. Is the key actively used for **new encryption**, restricted to **legacy decryption**, or completely idle?
5. Are cryptoperiod, rotation, or recovery tests due?
6. Are there approved exceptions requiring renewal or closure?
7. Have data classification, tenants, or regulatory requirements changed?

Reviews should leave **versioned evidence**: approver, date, scope, findings, remediation actions, and completion deadlines.

## 10. Key Ownership Across Cryptographic Asset Types

Owner roles shift with a key's **purpose and blast radius**, not merely its storage location.

| Key / Secret Type | Typically Appropriate Owner | Dependencies / Risks to Govern |
| --- | --- | --- |
| **DEK** | Data/application owner by key family and data scope | Specific data; nonce rules, encryption format, retention |
| **KEK** | Owner of the data-protection system, coordinated with security | May wrap many DEKs; large blast radius |
| **Master/root key** | Authorized senior crypto/PKI/security governance group | Multiple dependent systems; dual control required |
| **Private signing key** | Entity accountable for signing or release actions | Signature forgery, historical verification window, revocation |
| **TLS private key** | Service/workload owner; PKI custodian manages issuance | Peer identity, downtime if cert/key expires |
| **CA key / trust anchor** | PKI/security governance | Trust across many services; misissuance impact |
| **HMAC key** | Owner of the protocol/service using the MAC | Message authentication, key scope, rotation |
| **PSK** | Owner of the system/key-establishment protocol | Who knows the PSK, distribution, revocation on device compromise |
| **Pepper** | Identity/authentication service owner | Password verification and rotation difficulty |
| **Ephemeral session keys** | Service/protocol owner managing sessions at policy level | Usually no need for per-session inventory records |
| **Public verification key** | Owner of the corresponding identity/signature domain | Trusted distribution, versions, and historical verification |

### 10.1. Do You Need an Inventory Record for Every Per-File DEK?

Not every system should create manual governance records for **millions of ephemeral or per-object DEKs**. A hierarchical model works cleanly:

- **Key family/policy record:** owner of DEKs belonging to an app, tenant, or data class.
- **Concrete object metadata:** each file stores its wrapped DEK, key reference, algorithm, and version needed for decryption.
- **KEK/root key record:** governed individually due to high blast radius.
- **Automated discovery/audit:** counts DEKs, enforces policy, and reconciles dependencies.

The requirement is that the system can **trace back to an owner and handling workflow** for any data key when needed. Do not generate millions of manual owner records merely to inflate inventory counts with zero operational value.

### 10.2. Signing Key Owner Need Not Be the Signer

For a software release signing key:

- **Release Security Owner** may own key policy.
- **CI/CD workload** receives `Sign` permission within approved release pipelines.
- **HSM custodian** operates the key handle and hardware.
- **Code reviewer/release approver** approves the release contents.

Do not assign ownership to a CI/CD service account merely because it invokes `Sign`. Separate **key accountability**, **release approval**, and **signing execution workload**.

### 10.3. Do Public Keys Need an Owner When There Is No Secret?

Yes. Public keys are not confidential, yet **provenance and identity mapping** are critical. If a service's public key directory is tampered with, a sender could encrypt DEKs for an attacker. The owner is accountable for key registration, rotation, trust distribution, and scoped revocation.

## 11. Owners and Permission Policies in KMS/HSM

KMS/HSMs enforce parts of governance decisions, yet they do not infer business owners from raw key metadata.

### 11.1. Least-Privilege Permission Design

Example for a KEK protecting invoices:

| Principal | Permission | Rationale |
| --- | --- | --- |
| `billing-write-service` | `GenerateDataKey` or `Encrypt/Wrap` per design | Encrypting new data |
| `billing-read-service` | `Decrypt/Unwrap` within required scope | Reading invoices after authorization |
| `kms-platform-operator` | Approved operational admin, not implicit plaintext decrypt | Platform operations |
| `security-auditor` | Read-only policy/audit metadata | Auditing |
| `billing-key-owner` | Approves access/rotation requests in workflow | Accountability; runtime decrypt not required |

Scope access by **environment, tenant, key ID, purpose, and encryption context/AAD** where APIs support it, avoiding privileges broader than actual functionality. Exact API names vary by vendor; this table illustrates **security intent**, not universal IAM syntax.

### 11.2. Encryption Context Does Not Replace Authorization

A KMS may support **encryption context** to bind ciphertexts to metadata like service, environment, or tenant. Yet if a workload holds broad `Decrypt` access and populates context directly from an attacker's request, context alone cannot guarantee tenant isolation.

The owner must ensure:

- Context comes from **verified identity and object state**, not arbitrary input.
- IAM/grants scope keys and workloads tightly.
- The application verifies object ownership/permissions before unwrapping.
- KMS outputs are never returned freely to unauthorized clients.
- Context logging never leaks sensitive data.

### 11.3. Non-Exportable Keys Can Still Be Abused

A private key inside an HSM may be non-exportable. Nevertheless, a workload holding `Sign` can forge signatures; a workload holding `Decrypt/Unwrap` can recover DEKs.

Therefore, **the owner must govern key usage rights**, not merely "viewing key bytes." Implement rate limits, anomaly alerts, approvals for sensitive actions, and credential revocation when a workload is compromised.

## 12. How Owners Decide Rotation and Cryptoperiods

**Rotation** is not one uniform action across all keys. The key owner works with custodians and dependent owners to determine **targets and impact**.

### 12.1. Three Distinct Operations

| Action | What Changes? | What the Owner Must Verify |
| --- | --- | --- |
| **Rotate KEK/recipient key** | Key used to wrap/unwrap new versions | Does legacy data still depend on older versions? |
| **Rewrap DEK** | Same DEK wrapped under a new key | Is continuing to use the exact same DEK permissible? |
| **Re-encrypt with new DEK** | Swap DEK and re-encrypt data | Data volume, backups, throughput, availability, atomicity |
| **Rotate private signing key** | Signing key for new operations is replaced | Are historical public keys/certificates still needed for verification? |
| **Rotate TLS key/certificate** | Peer authentication credential changes | Trust, SANs, hostnames, expiration, and downtime |
| **Rotate PSK/pepper** | Authentication secret / hardening layer changes | Distribution, verifier migration, and login continuity |

**Rewrapping a DEK does not fix a compromised DEK.** If an attacker knows the old DEK bytes, they can still decrypt ciphertexts encrypted with that DEK even after rewrapping it under a new KEK.

### 12.2. Cryptoperiod Differs from Data Retention Period

A KEK may expire for **new encrypt/wrap** operations while still needing to remain active for **historical decrypt/unwrap** until all data migrates or retention ends.

Owners must distinguish:

- **Originator-usage period:** window allowed to create new ciphertexts/signatures per policy.
- **Recipient-usage period:** window still needed to decrypt/verify historical data per policy.
- **Disable/revoke:** blocking usage within defined scopes.
- **Destroy:** eliminating key usability after verifying dependencies.

Never destroy a key merely because "today is the scheduled rotation date." For high-risk keys, require explicit schedules, rehearsals, and approvals before execution.

### 12.3. Accountability for Restore Testing

Following rotation, the owner must ensure:

1. New data is encrypted/signed using the right key version.
2. Old data remains decryptable/verifiable per policy.
3. Snapshots/backups/DR retain sufficient metadata and historical key access.
4. Applications do not unexpectedly fall back to old aliases/keys.
5. Legacy permissions are progressively reduced and removed when safe.
6. Completion evidence and rollback/incident plans are documented.

## 13. Key Owner in the Incident Response Process

When SOC detects signs of key compromise or anomalous usage, there must be a **clear owner contact path**, rather than "asking around to see who remembers creating this key."

### 13.1. Division of Responsibilities During an Incident

```mermaid
sequenceDiagram
    autonumber
    participant SOC as SOC / Incident Team
    participant INV as Key inventory
    participant OWN as Key owner
    participant KMS as KMS/HSM custodian
    participant APP as Dependent application/data owners
    SOC->>INV: Look up key ID / alias / fingerprint
    INV-->>SOC: Owner, backups, scope, dependencies
    SOC->>OWN: Notify incident and initial scope
    OWN->>APP: Assess data, business impact, and blast radius
    OWN->>KMS: Request approved containment action
    KMS->>KMS: Restrict grants / disable / rotate per runbook
    KMS-->>SOC: Operation evidence and audit logs
    APP-->>OWN: Rewrap/re-encrypt/recovery results
    OWN-->>SOC: Confirm residual risk, plan, and sign-off
```

**During emergencies**, runbooks may authorize an incident commander or delegate to block access prior to standard owner approval. Explicitly define break-glass conditions, scope, evidence, duration, and post-incident review so owner approval never becomes a harmful bottleneck.

### 13.2. Actions Vary by Compromised Key Type

| Case | Risk | Owner Must Coordinate Decisions On |
| --- | --- | --- |
| **Plaintext DEK exposed** | Data encrypted under that DEK can be read | Replace DEK/re-encrypt within scope; handle copies/backups |
| **KEK exposed** | Multiple wrapped DEKs may be unwrapped | Isolate dependencies, replace KEK, assess impacted DEKs and data |
| **Private signing key exposed** | New signatures can be forged | Revoke/rotate, update trust, review historical signatures and timestamps |
| **TLS private key exposed** | Peer impersonation; channel/session risk per protocol | Rotate cert/key, revoke, review sessions and forward secrecy |
| **PSK exposed** | Any peer holding the PSK can be impersonated | Distribute new PSK, update mappings, revoke old PSK |
| **Pepper exposed** | Loses extra layer if DB leaks, raises password cracking risk | Rotate/version, assess resets and verifier impact |
| **Key deleted/lost without backup** | Permanent loss of valid decryption/verification | Assess DR/restore options, impact, and retention obligations |
| **Overly broad `Decrypt` grant** | Compromised workload can abuse key without export | Revoke grant, investigate all use events and accessed data |

**Simply rewrapping after a suspected KEK compromise does not prove old DEKs are safe**, because an attacker may already have unwrapped them. Decisions must weigh actual access paths, logs, exposure timing, and ciphertext/DEK scope.

### 13.3. Owners Must Receive Alerts on Time

The inventory should link to:

- Active support queues or on-call rotations.
- Backup owners.
- Escalation paths when an owner does not respond.
- Severity levels and triage SLAs aligned with key classification.
- Potentially impacted system/data owners.
- Incident runbooks and emergency authorizations.

A personal email address may serve as **supplementary contact info**, never as the **sole single point of failure** for emergency workflows.

## 14. Ownership Transfer During Organizational Changes

A common operational risk is that the person or team who created a key transfers, leaves the company, or a system changes hands. Leaving an old email in the owner field quickly turns the inventory stale.

### 14.1. Ownership Transfer Workflow

1. **Requester** proposes the transfer, citing key ID/family, rationale, and asset scope.
2. **New owner** confirms acceptance of accountability, key purpose, policy, dependencies, and open tasks.
3. **Security/data owners** approve if the change affects data governance or compliance boundaries.
4. **Custodian** updates the inventory and linked workflows/policies under authorized duties.
5. **IAM** is reviewed: the new owner does not implicitly gain decrypt/export rights; the old owner loses unneeded privileges.
6. **On-call/escalation** paths and runbooks are updated.
7. **Both parties reconcile** upcoming rotation due dates, legacy key versions, restore tests, open incidents, and pending approvals.
8. Record an **audit event** with effective timestamp, old owner, new owner, approver, and ticket.

### 14.2. Ownership Transfer Differs from Key Rotation

Administrative ownership changes **do not always require replacing key material**. However, if the former owner or team retained access to private keys/KEKs, evaluate revocation/rotation under the threat model.

Examples:

- An employee transfers teams without ever having read raw secrets: updating ownership and workflow permissions may suffice.
- A departing employee once held a plaintext private key or PSK copy: assess **retained secret risk**, likely requiring rotation/revocation.
- A service account is handed off between distinct tenants: evaluate trust boundaries, key scope, and key separation.

**Renaming the accountable owner does not invalidate old copies of key material or old credentials.**

## 15. Ownerless Keys: Keys Without Accountability

An **ownerless key** is a key resource that still exists in the environment yet lacks an identifiable, available, trustworthy owner—whether enabled, disabled, pending deletion, or still protecting wrapped DEKs.

### 15.1. Indicators of an Orphan Key

- `ownerTeamId` is blank, nonexistent, or points to a disbanded team.
- Only `createdBy` exists, pointing to a departed user account.
- Active key grants exist with no application/data owner acknowledging them.
- Aliases shifted multiple times, leaving nobody sure which objects depend on old key versions.
- Backups contain wrapped DEKs whose key is absent from the main inventory.
- A KMS/HSM key exists without tickets, policy, runbook, or review schedule.
- Ownership is assigned to a machine account lacking human organizational accountability.

### 15.2. Never Delete an Ownerless Key Immediately

When discovering an unowned key, **immediate deletion** can break production or render backups undecryptable. Safe procedure:

1. Flag governance status as **`owner_unassigned` or `ownership_review_required`** in inventory/workflow.
2. Enumerate key references, tags, grants, audit usage events, ciphertext/wrapped DEK dependencies, backups, and workloads.
3. Verify creation history, change tickets, and past managing teams; do not rely solely on requester-supplied tags.
4. Assign a **temporary accountable owner** per policy during investigation.
5. Assess whether to **block creating new ciphertexts** with the key while retaining historical decryption.
6. Only proceed to ownership transfer, rotation, or destruction after establishing purpose, dependencies, and a new owner.
7. Record evidence and closure deadlines.

### 15.3. Techniques for Finding an Owner When Metadata Is Missing

Helpful sources include:

- Current KMS resource tags/labels and policies.
- IAM principals, grants, and service accounts using the key.
- Audit logs: callers, workloads, roles, time windows, `Encrypt`/`Decrypt`/`Sign` actions.
- IaC repositories, CMDB, and deployment manifests in authorized governance systems.
- Alias mappings, key versions, object encryption metadata, and wrapped DEKs.
- Change records, runbooks, backup/DR docs, and tickets.

**Audit callers are only supporting evidence.** The principal calling `Decrypt` most often is **not automatically** the accountable owner; it might simply be an over-privileged batch job.

## 16. Periodically Reconciling Inventory Against KMS/HSM and Live Systems

Key inventories risk becoming "accurate on paper, stale in reality." Owners need a **reconciliation** mechanism:

```mermaid
flowchart TD
    A["Fetch key resources, versions, aliases from provider"] --> B["Match against inventory via stable key ID"]
    B --> C{"Valid owner and mapping?"}
    C -->|"No"| D["Create ownerless / stale owner finding"]
    C -->|"Yes"| E["Compare grants, usage, state, policy"]
    E --> F{"Drift or overdue review?"}
    F -->|"Yes"| G["Assign task to owner + custodian"]
    F -->|"No"| H["Record attestation evidence"]
    D --> G
    G --> I["Remediate, approve, and update inventory"]
    I --> H
```

### 16.1. Where Does the Source of Truth Live?

Within an organization:

- **Cloud KMS/HSM** is the source for live technical resource states.
- **Key inventory/CMDB** is the authoritative source for owner, purpose, dependencies, and governance.
- **IAM** is the source for active enforced permissions.
- **Ticketing/change management** is the source for approvals and exceptions.
- **Data catalog** is the source for data dependencies.

You do not need to force everything into one database, yet you must **define which system is authoritative for each field** and establish sync/reconciliation rules when conflicts arise.

### 16.2. Are Tags/Labels Enough?

Tags/labels help discovery and filtering, but they:

- Can be missing or mis-entered by creators.
- Are not always protected by strict policies if tag-edit permissions are broad.
- May hold stale emails or team names.
- Lack approval history and data dependency graphs.
- Do not prove who signed off on periodic reviews.

You can use an `ownerTeamId` tag as a **pointer to the registry**, then verify that the ID exists, the team is active, and the mapping aligns with key purpose.

### 16.3. Never Use "Last Used" as Sole Evidence for Destruction

A key showing no recent `Decrypt` events **does not mean** it is no longer needed. Backups or archives may only be restored months or years later. Audit logging might not have been enabled historically, or the provider might omit certain operation types.

Destruction decisions must examine **retention, backups, snapshots, archived signatures, consumer contracts, and dependencies**, not merely a low-usage chart.

## 17. SQL Examples: Detecting Missing Owners and Overdue Reviews

Suppose an organization maintains a metadata table **containing no key material**:

```sql
-- Illustrative schema. Never store DEKs/KEKs or private keys in this table.
CREATE TABLE key_inventory (
    inventory_id         VARCHAR(128) PRIMARY KEY,
    provider_key_id      VARCHAR(512) NOT NULL UNIQUE,
    logical_key_name     VARCHAR(255) NOT NULL,
    owner_team_id        VARCHAR(128),
    backup_owner_team_id VARCHAR(128),
    custodian_team_id    VARCHAR(128),
    lifecycle_state      VARCHAR(32) NOT NULL,
    purpose              VARCHAR(128) NOT NULL,
    environment          VARCHAR(32) NOT NULL,
    last_owner_review_at TIMESTAMP,
    rotation_due_at      TIMESTAMP,
    updated_at           TIMESTAMP NOT NULL
);

-- Organizational directory synced from an authoritative source.
CREATE TABLE organization_team (
    team_id    VARCHAR(128) PRIMARY KEY,
    is_active  BOOLEAN NOT NULL
);
```

### 17.1. Keys Missing or Assigned to an Inactive Owner

```sql
SELECT
    k.inventory_id,
    k.provider_key_id,
    k.owner_team_id,
    k.lifecycle_state,
    k.environment
FROM key_inventory AS k
LEFT JOIN organization_team AS t
       ON t.team_id = k.owner_team_id
WHERE
    k.owner_team_id IS NULL
    OR TRIM(k.owner_team_id) = ''
    OR t.team_id IS NULL
    OR t.is_active = FALSE;
```

This is an **anomaly detection query**, not a disable/delete action. Findings must trigger dependency investigation and assignment to a temporary owner per workflow.

### 17.2. Keys Overdue for Review or Rotation

```sql
-- 90 days is only an illustrative threshold for owner review policy.
SELECT
    inventory_id,
    provider_key_id,
    owner_team_id,
    last_owner_review_at,
    rotation_due_at
FROM key_inventory
WHERE lifecycle_state IN ('enabled', 'decrypt_only')
  AND (
       last_owner_review_at IS NULL
       OR last_owner_review_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
       OR rotation_due_at < CURRENT_TIMESTAMP
  );
```

**`INTERVAL '90 days'` illustrates PostgreSQL-compatible syntax**; adjust for SQL Server, MySQL, or other engines.

`rotation_due_at < CURRENT_TIMESTAMP` does not automatically prove a security violation: an approved exception or active rollover may be underway. The owner must verify **approvals/exceptions and remediation tasks** before concluding noncompliance.

### 17.3. Detecting Orphaned Dependencies

If an `encrypted_object_key_reference` table stores `provider_key_id` for encrypted objects, find references lacking an inventory record:

```sql
SELECT
    d.provider_key_id,
    COUNT(*) AS dependent_object_count
FROM encrypted_object_key_reference AS d
LEFT JOIN key_inventory AS k
       ON k.provider_key_id = d.provider_key_id
WHERE k.provider_key_id IS NULL
GROUP BY d.provider_key_id;
```

This is a relational pattern **assuming a dependency table exists in the real system**. Never build dependency tables by extracting plaintext DEKs; persist only **key references and data-classification-appropriate object identifiers**.

## 18. Java: Validating Owner Metadata Before Granting Key Usage

An inventory governance app can require valid owner metadata before permitting grant creation for production keys.

The Java 17 snippet below validates **only metadata and organizational status**; it does not call crypto APIs, touch private keys, or replace cloud IAM/KMS policies.

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.Set;

public final class KeyOwnershipPolicy {
    private KeyOwnershipPolicy() {}

    public enum State {
        PENDING_APPROVAL, ENABLED, DECRYPT_ONLY, DISABLED, DESTROYED
    }

    public record KeyRecord(
            String inventoryId,
            String providerKeyId,
            String environment,
            String purpose,
            String ownerTeamId,
            String backupOwnerTeamId,
            String custodianTeamId,
            State state,
            LocalDate lastOwnerReviewDate
    ) {
        public KeyRecord {
            inventoryId = required(inventoryId, "inventoryId");
            providerKeyId = required(providerKeyId, "providerKeyId");
            environment = required(environment, "environment");
            purpose = required(purpose, "purpose");
            ownerTeamId = required(ownerTeamId, "ownerTeamId");
            backupOwnerTeamId = required(
                backupOwnerTeamId, "backupOwnerTeamId");
            custodianTeamId = required(
                custodianTeamId, "custodianTeamId");
            Objects.requireNonNull(state, "state");
        }
    }

    public interface TeamDirectory {
        boolean isActiveTeam(String teamId);
    }

    private static final Set<String> ALLOWED_PURPOSES =
        Set.of("wrap-dek", "sign-tokens", "tls-identity",
               "encrypt-data", "verify-signatures");

    public static void requireReadyForProductionUse(
            KeyRecord record,
            TeamDirectory directory,
            LocalDate today,
            int maxReviewAgeDays) {

        Objects.requireNonNull(record);
        Objects.requireNonNull(directory);
        Objects.requireNonNull(today);

        if (!"production".equals(record.environment())) {
            throw new SecurityException("Not a production key record");
        }
        if (!ALLOWED_PURPOSES.contains(record.purpose())) {
            throw new SecurityException("Unapproved key purpose");
        }
        if (record.state() != State.ENABLED) {
            throw new SecurityException("Key not enabled for new use");
        }
        if (maxReviewAgeDays <= 0) {
            throw new IllegalArgumentException("Invalid review window");
        }

        requireActive(directory, record.ownerTeamId(), "owner");
        requireActive(directory, record.backupOwnerTeamId(), "backup owner");
        requireActive(directory, record.custodianTeamId(), "custodian");

        LocalDate reviewed = record.lastOwnerReviewDate();
        if (reviewed == null
                || reviewed.isAfter(today)
                || reviewed.isBefore(today.minusDays(maxReviewAgeDays))) {
            throw new SecurityException("Ownership review missing or stale");
        }

        // External enforcement must still check approvals, key grants,
        // algorithm, key usage, tenant/object scope, and KMS key state.
    }

    private static void requireActive(
            TeamDirectory directory, String teamId, String field) {
        if (!directory.isActiveTeam(teamId)) {
            throw new SecurityException("Inactive " + field);
        }
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }
}
```

### 18.1. Reading the Logic

- Records cannot be constructed with missing owner/backup/custodian IDs.
- Before approving new production usage, policy verifies active owner and supporting teams.
- Checks that the **review date** falls within the policy window.
- `DECRYPT_ONLY` keys cannot pass the **new ciphertext creation** check.
- Purpose must appear in the illustrative allowlist.
- Failures **fail closed** at the governance layer without provisioning new grants/configs.

### 18.2. Limitations of the Code

1. `TeamDirectory` is an illustrative interface. Real implementations must authenticate callers, query a trusted directory, handle caching and outages, and never trust client-supplied team IDs.
2. `maxReviewAgeDays` is not a universal constant; retrieve it from a **versioned policy**.
3. Metadata can be tampered with. Records and ownership decisions require **authorization, auditing, and tamper protection**.
4. Record checks alone never authorize `Decrypt`. You still need KMS IAM, app/tenant/object checks, and data handling policies.
5. Keys still needed for historical decryption may sit in `DECRYPT_ONLY`; do not reuse the "new use" gate to block legitimate historical reads.
6. For policy-automated keys, ownership checks may occur on the **parent key family/approved template**, with child records inheriting accountability under governed rules.

**Key ownership validation is a governance control, not a cryptographic primitive.**

## 19. Key Owners in Multi-Cloud, Multi-Tenant, and BYOK Environments

### 19.1. Multi-Cloud

An enterprise may store keys across multiple clouds/providers where role names, aliases, key states, and rotation mechanisms differ.

Standardize governance concepts:

- Organization-controlled `inventoryId`.
- `provider` and `providerKeyId` sufficient to locate the exact resource.
- `ownerTeamId` and `custodianTeamId` from the internal directory.
- `environment`, `region`, `tenantScope`, and `keyPurpose`.
- `dependentDataAssets` and `policyRef`.
- Mapping technical states onto internal governance states.

**Never assume identical alias names across two regions/clouds share the same key material.** The owner must confirm recoverability of ciphertexts/wrapped DEKs within each environment.

### 19.2. Multi-Tenant

Common models include:

1. **One shared KEK across tenants**, relying on strict application-level isolation and authorization policies.
2. **One KEK per tenant**, separating scope and supporting per-tenant revocation flows.
3. **Customer-managed keys (BYOK/CMEK)**, where the service provider uses keys under delegated grants.
4. **HYOK/External Key Manager**, depending on product capabilities.

In all models, distinguish:

- **Customer/data owner**: party governing their own data.
- **Contractual cryptographic key owner**: party accountable for key lifecycle/availability.
- **Technical custodian**: party executing or holding key material.
- **Service provider**: party operating the key-dependent application.
- **Emergency decision authority**: who can disable/revoke during an incident.

Never treat the label "customer-owned key" as automatic proof that the customer manages all permissions or that the provider cannot view plaintext data at runtime. **Shared responsibility models** must be reflected in contracts, architecture, and inventory.

### 19.3. Which Systems Are Impacted If a Customer Deletes Their Key?

If a customer has permission to disable/delete a BYOK key, the application may immediately lose the ability to decrypt associated data. The provider needs to know:

- Which key protects each tenant's DEKs/objects?
- How does key state affect online reads/writes, backups, and restores?
- Do retention rules or legal holds prevent destruction?
- Who gets notified and under what response SLA?
- Who handles operational fallout when a customer revokes a key?
- Is there a lawful, contractually compliant recovery path?

Key owners on each side may carry **different responsibilities**. The internal inventory still needs an **internal accountable owner** for system impact even when the customer controls the key material.

## 20. Metrics and Auditing Ownership Quality

To measure key inventory effectiveness, do not merely count "how many keys exist." Measure **accountability and enforceability**.

### 20.1. Useful Metrics

| Metric | Meaning |
| --- | --- |
| **Owner coverage** | Percentage of in-scope key families/resources with a valid owner |
| **Active owner coverage** | Percentage whose owner team remains active in the directory |
| **Backup coverage** | Percentage of keys with a confirmed backup owner/escalation path |
| **Review freshness** | Percentage of ownership/access reviews completed within policy window |
| **Rotation on-time** | Percentage of rotations/plans completed on time or holding valid exceptions |
| **Orphan backlog** | Count of ownerless keys and age of open findings |
| **Dependency mapping coverage** | Percentage of critical keys mapped to data/apps/backups |
| **Restore validation coverage** | Percentage of keys passing required historical data restore drills |
| **Incident owner response** | Time to reach owner and confirm impact assessment |
| **Privileged grant review** | Percentage of `Decrypt/Sign/Unwrap/Export` grants reviewed |
| **Destruction evidence** | Percentage of destruction requests backed by approval, dependency checks, and execution evidence |

A 100% owner coverage metric can **still be meaningless** if every key is assigned to an `unknown` team or an unmonitored shared account.

### 20.2. Illustrative Coverage Formula

\[
\text{Owner Coverage} =
\frac{\text{In-scope keys with valid and active owner}}
{\text{Total inventoried keys in scope}}
\times 100\%
\]

Clearly state the **denominator scope**: key families, concrete key resources, key versions, production vs. enterprise-wide, and whether ephemeral session keys are included.

When reporting **rotation compliance**, track approved exceptions separately rather than silently dropping them from the denominator to inflate percentages.

### 20.3. Audit Evidence

An evidence package may include:

- Inventory records and owner transfer history.
- Policies and approval tickets for key creation/rotation/retirement.
- KMS/HSM key states and grants.
- Owner-signed/confirmed access review attestations.
- Orphan-key remediation tickets.
- Restore test reports and dependency reconciliation outputs.
- Policy change, break-glass, disable/delete, and incident closure logs.

**Never use audit evidence collection as an excuse to copy private keys or plaintext DEKs** into auditing systems.

## 21. Case Study: The "Ownerless" Invoice KEK

### 21.1. Context

A SaaS company uses envelope encryption:

- Each invoice is encrypted with a **random DEK**.
- Each DEK is wrapped under a KMS **KEK**.
- The database stores invoice ciphertexts and wrapped DEKs.
- A legacy team created the KEK; the resource creator left the company.
- Inventory contains `createdBy`, yet `ownerTeamId` is blank.
- KMS logs record frequent `Unwrap` calls from production workloads and backup/restore jobs.

An audit asks who is accountable for the KEK, when it rotates, and who responds if the KMS key gets disabled. Nobody knows for sure.

### 21.2. Incorrect Approach

Operations checks recent `last used` timestamps, sets `ownerTeamId = "platform-admin"` to fill the blank field, and considers the issue closed. Another engineer suggests deleting the old key and creating a new one because "it has no owner."

Both responses miss vital steps:

- **Platform-admin** may only be a custodian, not the owner of the data or application.
- Deleting the old key could render **millions of wrapped DEKs un-unwrappable**.
- Simply editing the owner field does not establish who approves grants, rotations, or DR.
- There is no formal evidence of a new owner accepting accountability.

### 21.3. Proper Remediation

1. Open an `OWNER_UNASSIGNED` finding; do not destroy the key.
2. Using the KMS key ID, inventory, and audit logs, trace dependent apps and datasets.
3. Confirm **Billing Platform** holds business accountability for the KEK lifecycle.
4. Designate a **primary accountable owner**, backup, and custodian; obtain owner acceptance.
5. Review `Encrypt/Decrypt/Wrap/Unwrap` grants and active batch jobs.
6. Inspect cryptoperiods, key versions, and wrapped DEKs across databases/backups.
7. Plan rotation if needed; test **rewrap** and historical data readability.
8. Add support queue/escalation, runbook, and review schedule.
9. Record audit/tickets capturing ownership transfer and permission decisions.
10. Alert automatically whenever an owner team becomes inactive in the directory.

### 21.4. Post-Remediation Responsibility Map

```mermaid
flowchart LR
    K["Billing KEK in KMS"] --> O["Accountable owner: Billing Platform"]
    K --> C["Custodian: KMS Platform"]
    K --> D["Dependent data: invoices + backups"]
    O --> P["Approve policy, grants, and rotation"]
    C --> E["Execute per change ticket"]
    D --> R["Restore tests and retention"]
    P --> A["Audit & ownership review"]
    E --> A
    R --> A
```

**Key takeaway:** the goal is not merely populating the `owner` column, but **establishing decision-making, execution, and audit pathways** across the entire lifecycle.

## 22. Checklist for Assigning a Key to an Owner

| Question | Passing Indicator |
| --- | --- |
| Is the owner a stable team/role with a current point of contact? | Valid Team ID, primary contact assigned |
| Are backup owner and escalation path defined? | Alternate contact, support queue, SLA per policy |
| Has the owner confirmed purpose and scope? | Approved purpose/tenant/data classification record |
| Are custodian and platform clearly identified? | Assigned operations team, exact key resource |
| Are key ID, alias, and version distinguished? | Aliases not confused with key material copies |
| Do algorithm, key usage, and protection boundary fit policy? | Clear provider/config/profile and key policy |
| Who is allowed to Encrypt/Decrypt/Sign/Wrap/Unwrap? | Grants approved by owner and audited |
| Are dependent data/apps/backups mapped? | Blast radius queryable if key is lost or exposed |
| Are cryptoperiod, rotation, and last review valid? | Due dates or approved exceptions tracked |
| Is there an incident plan for DEK/KEK/private key compromise? | Rehearsed runbook and escalation |
| Have restores of old ciphertexts and key versions been tested? | Recent DR/restore evidence per policy |
| Is there a transfer workflow if the owner leaves/switches teams? | Tickets, reviewers, ownership history |
| Does destruction verify retention and historical data? | Gate before `Destroy`/`ScheduleDeletion` |
| Is the inventory free of secret key material? | Security review and DB access controls |
| Is inventory reconciled against KMS/HSM/CMDB/IAM? | Automated findings and owner attestation |
| Are approval and execution separated for sensitive keys? | RACI/dual control enforced where needed |

## 23. Self-Check Exercises

**Q1.** Someone creates a KMS KEK and later leaves the company. Can you assume they remain the current key owner?

**Hint:** No. `createdBy` records the creator at a point in time; ownership must belong to a current accountable role/team with active contacts and a handover process.

**Q2.** Why shouldn't a key owner implicitly hold `Decrypt` access to all data using their key?

**Hint:** Accountability does not equal permission to use key material. Least privilege and separation of duties limit blast radius and privilege abuse.

**Q3.** A KMS key has an alias, algorithm, enabled state, and creation date, while the inventory lacks an owner. Is this full lifecycle governance?

**Hint:** No. It still lacks an accountable owner, purpose/scope, data dependencies, permissions, rotation plan, backup/DR, and audit/approval records.

**Q4.** A KEK protects DEKs for three services. All three teams are labeled owners, with none holding final decision authority. What is the risk?

**Hint:** Diffused accountability. You need one primary accountable owner, with dependent owners consulted and a clear approval workflow.

**Q5.** A key version saw zero `Decrypt` calls in 18 months, yet backups still hold data encrypted with it. Can it be destroyed now?

**Hint:** No. Low usage does not prove zero dependencies. Reconcile retention, backups, restore tests, and destruction approvals first.

**Q6.** An app uses one DEK per file. Must you create separate owner tickets for millions of DEKs?

**Hint:** Not necessarily. Manage ownership at the key family/tenant/data-class level, inherit down to concrete DEKs, and retain enough metadata for traceability.

**Q7.** A team discovers a compromised KEK and only rewraps DEKs under a new KEK. Is that always sufficient?

**Hint:** No. An attacker may already have unwrapped old DEKs; assess DEK and data exposure, potentially requiring re-encryption under new DEKs.

**Q8.** A service account holds the cloud `Owner` role on a key. Is it the accountable key owner in the inventory?

**Hint:** No. A cloud role is a technical permission; the owner must be an accountable organizational role/team with clear approvers and escalation.

**Q9.** When transferring ownership from Team A to Team B, must you always generate new DEKs/KEKs?

**Hint:** No. Responsibility transfer differs from rotation. Assess what secrets/permissions the prior team held and rotate when the threat model demands it.

**Q10.** A key owner sits in Billing while Platform operates the KMS. Who is accountable for confirming old invoice rewraps and backup restores?

**Hint:** The owner is accountable for outcomes and decisions; Platform executes technical steps per RACI; data/app owners collaborate on testing.

**Q11.** A public key published in a key directory contains no secret. Does it still need an owner?

**Hint:** Yes. Identity binding, trust source, rotation, and public-key substitution risks still affect recipient security.

**Q12.** A system uses customer-managed BYOK. Can the service provider drop internal key owners completely?

**Hint:** No. Internal owners remain needed for dependencies, availability, customer support, handling customer key revocation, backups, and contractual duties.

**Q13.** If SOC spots a `Decrypt` spike and the owner does not respond, what process must exist?

**Hint:** Backup owner/on-call, escalation SLAs, and scoped/approved/post-audited break-glass procedures; incidents must not stall on one absent individual.

**Q14.** Can an `ownerTeamId` tag serve as proof that the owner approved an access grant?

**Hint:** No. A tag is metadata; approvals require workflows, authenticated identities, change logs, and attestation.

**Q15.** An ownerless key has `lastUsedAt` from yesterday. Can you automatically infer the top caller service is the owner?

**Hint:** No. The caller might be a batch job merely using the key without owning its lifecycle. Investigate dependencies, change history, and confirm ownership.

**Q16.** Why doesn't "key in HSM and non-exportable" eliminate the owner's control obligations?

**Hint:** `Sign/Decrypt` APIs can still be abused, grants altered, keys destroyed, rotations skipped, or data rendered unrecoverable. Ownership governs all those risks.

## 24. Takeaways

1. **Key owner is an organizational accountability role for a key**, not synonymous with resource creator, key-byte holder, or cloud `Owner` role.
2. **Inventory must link key IDs/versions to a stable owner, backup owner, custodian, purpose, scope, dependencies, and policy**, enabling rapid outreach during changes or incidents.
3. **Ownership must carry enforceable decision rights**: approving access, reviews, rotations, rewrap/re-encrypt, revocation, DR, destruction, and audits.
4. **RACI and separation of duties** keep accountable owners, KMS/HSM operators, and key-using workloads distinct; high-impact keys may require dual control.
5. **Key owners must understand asset nuances**: DEKs, KEKs, master/root keys, signing keys, TLS keys, PSKs, peppers, and public keys carry different risks, cryptoperiods, and dependencies.
6. **An ownerless key is an investigation finding, not a reason for immediate deletion.** Verify ciphertexts/wrapped DEKs, historical data, backups, and retention before destroying.
7. **Ownership transfer differs from key rotation.** Reassigning accountability does not automatically revoke old privileges or key material; assess impact and log history.
8. **KMS/HSM and inventory complement each other**: KMS protects keys and executes operations, while the owner ensures purpose, accountability, permissions, risks, and lifecycles are governed.
9. **Periodic reconciliation and attestation** prevent inventories from decaying as teams, cloud resources, or applications evolve.
10. **Measuring coverage alone is not enough**: confirm owners remain active, responsive, approving, resolving findings, testing restores, and proving controls in audits.

### References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key management roles and responsibilities, key classification, cryptoperiods, and lifecycles.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** organizational key governance, roles, policies, and operations.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** responsibility structures, components, and CKMS design decisions.
- **NIST SP 800-152 — A Profile for U.S. Federal Cryptographic Key Management Systems:** reference system model and applicable controls.
- **OWASP Key Management Cheat Sheet:** key generation, distribution, storage, use, rotation, revocation, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK scoping, key separation, and protecting encrypted data.
- **NIST SP 800-53 — Security and Privacy Controls:** access control, audit, configuration, and operational accountability control families.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management systems, access control, asset management, and applicable controls.

In real systems, **the ownership model must fit your org structure, legal constraints, KMS/HSM products, and data classification**. This lesson lays the foundation and inventory design patterns; subsequent specialist QA reviews can validate schemas, policies, and approval flows against your target platform.
