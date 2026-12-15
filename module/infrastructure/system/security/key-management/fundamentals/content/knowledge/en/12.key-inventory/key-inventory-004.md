# Key Custodian: Safeguarding Cryptographic Keys in a Key Inventory System

## 1. Why Do We Need a Key Custodian?

Suppose an enterprise has three critical types of keys:

- **KEK** (*Key Encryption Key*) in an HSM/KMS protecting multiple **DEKs** for customer data.
- **Private signing key** used to sign Java application releases and partner messages.
- **HMAC key** used to authenticate events between services.

Each key has a clear identifier and algorithm, yet no one can accurately answer:

> Who is responsible for safeguarding the key? Who approves granting permissions, rotating, importing/exporting, or destroying the key? If an administrator leaves, the KMS provider experiences an outage, or a backup copy must be restored, who is authorized and which procedure applies?

These gaps do not lie in AES, HMAC, or RSA. They are **governance and accountability gaps over key material**.

A **key custodian** is a **person, team, or role assigned the responsibility of maintaining secure control over a cryptographic key or its protection boundary**, per organizational policy. In many systems, the custodian executes or coordinates **onboarding, safekeeping, access control, backup/recovery, handover, reconciliation, incident handling, and key destruction**, yet is **not implicitly** the data owner, the sole approver of every action, or someone permitted to use the key to decrypt or sign data.

Key point:

> **Custody is the responsibility of safekeeping and control; it does not automatically grant permission to view raw keys, invoke all cryptographic operations, or unilaterally decide the key's purpose.**

In a **key inventory**, the **custodian** field anchors a key to concrete operational accountability. Without this accountability, rotation, revocation, auditing, or recovery workflows often break down across staffing or deployment changes.

### A Concrete Scenario

A service is compromised and gains the ability to call **KMS Decrypt** across all DEKs. Even though the KEK inside the HSM is **non-exportable**, an attacker can still request decryption via the API if permissions were granted too broadly.

In this situation, the custodian must ensure **key policies, grants, workload identities, alerts, and revocation procedures** are strictly controlled. Simply stating "the key is in an HSM so it's safe" misses half the picture.

### Learning Objectives

After this lesson, you will be able to:

1. Explain **key custodian** and distinguish it from **key owner, key administrator, key user, security officer, and auditor**.
2. Identify which **inventory metadata** fields are needed to trace custodial accountability **without storing secrets in the inventory**.
3. Understand **custody models**: keys in HSM/KMS, secret vaults, offline storage, backups, or hardware devices.
4. Appropriately apply **least privilege, separation of duties, dual control, split knowledge, and quorum**.
5. Design workflows for **custodian registration, onboarding, handover, usage, backup, rotation, revocation, and destruction**.
6. Separate **custody of key material** from **approving key usage** and **business authorization over data**.
7. Recognize operational incidents: custodian departure, lost recovery shares, leaked backups, KMS privilege abuse, ownerless keys, and premature key deletion.
8. Read a **Java 17** example modeling key inventory and pre-operation policy gates, and understand why application logic does not replace real IAM/KMS/HSM enforcement.
9. Recommend audit evidence, metrics, and response procedures for a key management system.

## 2. Where Does Key Custodian Sit in a Key Inventory?

A **key inventory** is a controlled catalog of keys existing in a system: what they are used for, who is accountable, where they are kept, what version/state they are in, and what data still depends on them.

An inventory record typically **contains only metadata**, never the secret bytes of the key.

~~~text
Key inventory
  ├─ Key ID / version
  ├─ Key type / algorithm / purpose
  ├─ Owner (business accountability)
  ├─ Custodian (custodial operations team)
  ├─ Storage / KMS-HSM reference
  ├─ Access policy / principals / key usage
  ├─ Lifecycle state / cryptoperiod
  ├─ Rotation / revocation / destruction policy
  ├─ Backup / recovery dependencies
  └─ Audit evidence / approval references
~~~

### 2.1. How Custodian and Key Owner Differ

The **key owner** is accountable for defining the key's **purpose, risk tolerance, protected data, and policy**. For instance, the payments division specifies that a signing key may sign only **payment settlement manifests**.

The **key custodian** is accountable for protecting and operating the key under approved policies. For instance, the HSM operations team ensures the private key stays in the right partition, remains non-exportable, permits `Sign` calls only from authorized principals, and has a key recovery policy and audit logging.

| Aspect | Key Owner | Key Custodian |
| --- | --- | --- |
| Define which data/business workflow the key protects | **Primary accountability** | Advises on technical feasibility |
| Accept risk and approve purpose/cryptoperiod | Per organizational policy | Executes and reports |
| Hold key material or safeguard storage boundaries | Not by default | **Core responsibility** |
| Propose/execute backup, recovery, and rotation | Approves requests and risk | Organizes execution under granted privileges |
| Grant Decrypt/Sign/Unwrap permissions | Approves business access per workflow | Enforces policies/grants after approval |
| Recover from key loss | Decides business requirement and impact | Coordinates technical steps/reconciliation per runbook |
| Answer audits regarding ownership | Yes | Yes, for custody and operational evidence |

**There is no universal rule requiring the two roles to always be two different people.** However, for high-risk keys, **separating duties** between the approver and the technical operator reduces the risk of one individual self-approving, executing, and concealing actions.

### 2.2. Custodian vs. Key Administrator, Key User, and Auditor

| Role | Typical Responsibilities | Should Not Automatically Possess |
| --- | --- | --- |
| **Key owner** | Protection goals, data classification, policy, change approvals | Default export of private keys/DEKs |
| **Key custodian** | Safekeeping, custody procedures, handovers, backup/recovery, reconciliation | Unilateral authority to change all key purposes |
| **Key administrator** | Executes admin tasks per ticket/approval: create, grant, rotate, disable | Blanket decryption of all data simply for being admin |
| **Key user / workload** | Executes **Encrypt, Decrypt, Sign, Verify, MAC, Wrap** within app scope | Authority to modify key policies or destroy keys |
| **Security officer / approver** | Approves sensitive changes, monitors compliance and separation of duties | Raw key material unless strictly required |
| **Auditor** | Reconciles inventory against system logs, policies, and lifecycle evidence | Permission to Sign/Decrypt/Unwrap or alter audit logs |
| **Recovery operator** | Performs recovery under approved emergency procedures | Permanent unbounded access to all keys |

One person may combine roles in small organizations, yet permissions to **approve, execute, independently verify, and delete evidence** must never be concentrated in one account when risk requires cross-checks.

### 2.3. Is the Custodian an Individual or a Team?

In the inventory, record clearly:

- **Custodian team/role** bearing durable accountability, e.g., `crypto-operations`.
- **Primary custodian** and **backup custodian** designated in the authorization directory (updating as personnel change).
- **Manager/escalation path**, on-call schedule, or transfer mechanism.
- **Ticket/approval reference** for custody changes.

Never list a single personal email address and consider operational continuity solved. When staff leave, change teams, or lose access, **update both the inventory and IAM simultaneously**.

Personal contact details can reside in HR/ticketing directories; the inventory needs only durable references for traceability. Minimize unnecessary replication of personal data.

## 3. Key Custody Models

"Holding a key" spans multiple levels. Not every custodian **sees plaintext keys**.

### 3.1. KMS/HSM Managed Custody

This is the primary model in enterprise systems:

- **KMS/HSM** holds or manages **KEKs, private signing keys, HMAC keys**, and other keys as supported by the platform.
- Keys can be flagged **non-exportable** at the feature or policy layer.
- **Custodian** maintains key state, policies, grants, backup/recovery procedures, and incident handling.
- **Workload** is granted permission to call specific APIs such as `GenerateDataKey`, `Encrypt`, `Decrypt`, `Sign`, `VerifyMac`, or `Wrap/Unwrap`.
- **Audit** logs key ID, principal, action, outcome, and policy changes.

**Non-exportable does not mean impossible to abuse.** A principal with broad `Sign` access can still request forged signatures. A principal with broad `Decrypt/Unwrap` access can still obtain plaintext or DEKs via APIs without ever exporting the **KEK**.

### 3.2. Custody in Software Keystores or Secret Managers

A key may live in a **keystore, secret manager, or runtime environment** instead of an HSM.

Risk increases when:

- Keys are exported as `byte[]`, PEM private keys, or environment variables.
- Secrets end up in crash dumps, logs, config files, or container images.
- Backups copy plaintext keys without independent encryption or authorization boundaries.
- A CI/CD account can read all production secrets.

The custodian must govern **secret sources, read permissions, distribution flows, logs/backups, retention, and rotation**—not only resting storage.

### 3.3. Offline or Physical Custody

In some organizations, root keys, HSM recovery materials, or emergency shares are stored **offline**:

- Hardware tokens/devices inside controlled vaults.
- Recovery shares held by independent custodians.
- Encrypted backups, tamper-evident seals, or serialized physical media.
- Chain-of-custody ledgers recording recipients and witnesses.

Considerations include:

- Physical vault access controls, holders, and tamper evidence.
- Authorized media inventories, serial numbers, and sealing timestamps.
- Geographic separation so one disaster cannot destroy every copy.
- Verified recoverability, rather than merely assuming "a backup exists."
- Applicable legal, data-residency, or key-export regulations.

### 3.4. Custody Must Not Be Inferred from Vendor Name

Using a "cloud KMS" does not automatically clarify **who is accountable** for each piece:

| Question | Must Be Explicitly Defined |
| --- | --- |
| Who operates the HSM hardware and infrastructure? | Often the cloud/service provider |
| Who can modify IAM grants and key policies? | Organization teams/accounts or provider, depending on setup |
| Who owns risk and determines cryptoperiods? | The organization's key owner / security policy |
| Who manages recovery, tickets, and reconciliation? | Designated internal custodian |
| Who can invoke Decrypt/Sign? | Policy-authorized workloads/principals |
| Who audits usage? | Security/auditors and logging infrastructure |

Never put a cloud vendor's name in the **custodian** field and leave internal accountability blank. Shared responsibility models must be spelled out concretely in both inventory and procedures.

## 4. Designing Key Inventory Records with Custodian

### 4.1. Data to Capture

An inventory record should enable operators to answer:

**Which key? Used for what? Owned by whom? Safeguarded by whom? Stored where? Usable by whom? In what state? When to rotate/destroy? Which backups still depend on it?**

| Metadata Group | Illustrative Fields | Custodian's Role |
| --- | --- | --- |
| **Identity** | key ID, key version, alias, provider resource reference | Reconcile exact material and version |
| **Classification** | symmetric/asymmetric/HMAC/root, algorithm, key size | Ensure key type matches primitive |
| **Business** | service, data classification, environment, tenant scope, purpose | Coordinate with owners and app permissions |
| **Governance** | ownerTeam, custodianTeam, backupCustodian, escalation | Prevent ownerless or unguarded keys |
| **Usage** | allowed operations, principals, grant/policy reference | Enforce least-privilege grants |
| **Storage** | HSM/KMS/keystore reference, region/partition, exportability | Protect storage location and key material |
| **Lifecycle** | creation/activation/expiry, state, rotate date, retirement | Execute timely state transitions |
| **Recovery** | backup reference, recovery policy, quorum, restore test date | Ensure recoverability or explicitly document non-recoverability |
| **Dependency** | wrapped DEKs, datasets, signing verifiers, certificates | Prevent destroying keys with live dependencies |
| **Evidence** | change ticket, approval IDs, audit log references | Prove changes were authorized |

You can add a `custodyMode` field distinguishing `HSM_MANAGED`, `KMS_MANAGED`, `SOFTWARE_KEYSTORE`, `OFFLINE_RECOVERY`, or similar models. These values are **illustrative conventions**, not mandatory universal enums.

### 4.2. Illustrative Inventory Record

~~~json
{
  "inventorySchemaVersion": 1,
  "keyId": "billing-kek-prod-v3",
  "keyVersion": "v3",
  "algorithm": "AES-256",
  "keyClass": "KEK",
  "purpose": "wrap-billing-deks",
  "service": "billing",
  "environment": "production",
  "tenantScope": "billing-production",
  "ownerTeam": "billing-platform",
  "custodianTeam": "cryptography-operations",
  "backupCustodianTeam": "security-recovery",
  "custodyMode": "KMS_MANAGED",
  "materialReference": "kms:billing-production/billing-kek-prod-v3",
  "exportable": false,
  "allowedOperations": ["Wrap", "Unwrap"],
  "state": "ACTIVE",
  "activatedAt": "2026-10-01T00:00:00Z",
  "reviewDueAt": "2027-01-01T00:00:00Z",
  "rotationPolicyRef": "key-policy/billing-kek",
  "accessPolicyRef": "iam-policy/billing-key-usage",
  "recoveryPolicyRef": "recovery-plan/billing-prod",
  "lastRestoreTestRef": "change/restore-test-example",
  "lastApprovalRef": "change/key-activation-example"
}
~~~

All values in this record are **fictitious example data**. Identifiers are **not raw keys, passwords, recovery shares, or tokens**.

**Never store in the inventory:**

- Raw AES keys, plaintext KEKs/DEKs, HMAC secrets.
- Private signing key PEMs, HSM root secrets, or recovery shares.
- Passwords, passphrases, peppers, or access tokens.
- Customer data or plaintext protected by the key.
- Backup files containing readable key material.

A key ID is not a cryptographic secret, yet it can still reveal **internal infrastructure topology**. Enforce appropriate read access on the inventory to avoid needlessly exposing architectural maps.

### 4.3. Can a Key Have Multiple Custodians?

Some cases call for multiple roles:

- **Primary custodian:** primary operational accountability for the key.
- **Backup/secondary custodian:** ensures continuity when the primary is unavailable.
- **Separate recovery custodians:** each holds a distinct recovery share under secret-sharing or independent custody.
- **Provider custodian:** scope where the vendor operates underlying infrastructure per contract.

However, clearly define **who is accountable**, who executes actions, and who independently verifies. If multiple teams are listed as "co-custodians" with no decision or escalation owner, the key can effectively become orphaned.

## 5. Chain of Custody

**Chain of custody** is the ability to trace which entity controlled a key or recovery material, across every transfer and under what conditions.

It is especially critical for:

- Keys imported into an HSM from external sources.
- Root/KEK backups and recovery shares.
- Hardware tokens, smart cards, and offline media.
- Custodian changes due to transfers, departures, or provider migrations.
- Investigations into suspected unauthorized access or key loss.

### 5.1. Initial Onboarding Workflow

~~~mermaid
flowchart TD
    A["Owner requests bringing key under management"] --> B["Define purpose, classification, risk"]
    B --> C["Assign primary and backup custodian"]
    C --> D["Approve key creation/import per policy"]
    D --> E["Generate or import inside trust boundary"]
    E --> F["Verify key ID, usage, exportability, state"]
    F --> G["Record inventory + custody/approval evidence"]
    G --> H["Verify IAM grants, audit, and recovery plan"]
    H --> I["Activate upon approval"]
~~~

For **non-exportable** keys generated inside a KMS/HSM, custodians typically **never handle raw key bytes**. The chain of custody is then the **chain of policy and system control**: who was authorized to create, use, alter, or delete the key, backed by KMS/IAM/audit evidence.

### 5.2. Custodianship Handover Workflow

When changing the accountable person/team:

1. Identify **key ID/version, owner, purpose, sensitivity, and current state**.
2. The owner or authorized approver approves the **new custodian** per policy.
3. Reconcile **permissions lists** and administrative paths across KMS/HSM, secret managers, ticketing, vaults, and recovery systems.
4. Grant least-privilege access to the new custodian; verify runbook execution readiness.
5. Revoke **roles, tokens, physical access, smart cards, or recovery credentials** of the outgoing custodian once no longer needed.
6. Update the inventory: primary/backup, escalation, location/partition, key policy version, and approval reference.
7. Log audit details: who handed over, who accepted, timestamp, and verification evidence.
8. Double-check whether the **former custodian retains operational access** via inherited IAM groups, shared service accounts, or long-lived tokens.

**Simply changing `custodianTeam` in JSON does not complete a handover.** Actual access rights and recovery materials must transfer in the same controlled process.

### 5.3. What Should a Custody Log Record?

An event record may include:

~~~json
{
  "eventType": "KEY_CUSTODY_TRANSFER",
  "keyId": "billing-kek-prod-v3",
  "eventTime": "2026-11-28T02:00:00Z",
  "fromRole": "cryptography-operations",
  "toRole": "security-recovery",
  "approvedChangeRef": "change/custody-transfer-example",
  "iamPolicyReviewRef": "audit/policy-review-example",
  "result": "SUCCESS"
}
~~~

This is an example event structure and does not mandate full personal identities or key contents. In production, events require **authenticated-source evidence** with integrity and durability; never treat an arbitrary client-submitted JSON payload as trustworthy audit evidence.

### 5.4. Periodic Custody Checks

Custodians or auditors should reconcile:

- Does the key inventory match live keys in KMS/HSM?
- Are there **orphan** keys missing an owner or custodian?
- Are keys disabled/destroyed in provider yet still marked ACTIVE in inventory?
- Were new keys created manually outside registration workflows?
- Are temporary IAM grants still lingering unrevoked?
- Are backup/recovery shares lacking active valid custodians?
- Are keys overdue for rotation or policy review?
- Do departed personnel still hold console, API, or physical access?

Reconciliation never requires exporting raw keys from an HSM; it relies on **metadata, access policies, status, and audit evidence**.

## 6. Separation of Duties, Dual Control, and Split Knowledge

For high-risk keys, no single individual should be able to **propose, approve, export a key, and erase traces**.

### 6.1. Separation of Duties (SoD)

**Separation of duties** splits conflicting privileges:

- Owner approves purpose and access boundaries.
- Custodian safeguards and administers per approved requests.
- Workloads invoke only authorized crypto operations.
- Auditors inspect evidence without modifying key policies or audit logs.

For example, the account that **signs releases** should not also hold permission to **swap the verifier's public verification key/trust store** and **delete audit logs** wherever roles can be separated.

### 6.2. Dual Control

**Dual control** typically requires **two independent actors** for sensitive operations, such as:

- Creating/importing root signing keys or top-tier KEKs.
- Approving key policy updates enabling export or broad Decrypt access.
- Restoring an HSM from backup or triggering emergency recovery.
- Permanently destroying keys that still have data dependencies.
- Out-of-band custody transfers.

For example, a change may require **owner approval + custodian execution**, plus a second security sign-off depending on risk tier.

**Two people sharing one common password and typing it sequentially is not effective dual control.** Independence of approvals, resistance to bypass, and auditable verification must hold.

### 6.3. Split Knowledge and Quorum

**Split knowledge** divides a secret or recovery authority into parts so no single party holds **enough to reconstruct the secret**. **Threshold secret sharing** can require **m of n** valid shares to recover.

~~~text
High-level recovery material
       |
   Approved secret-sharing scheme
       |
       +--> Share 1: Custodian A
       +--> Share 2: Custodian B
       +--> Share 3: Custodian C

Example policy: requires 2 of 3 shares to recover.
~~~

**Quorum** can also operate via **multi-signature approvals** without exporting or splitting raw keys. These two models are **not synonymous**:

| Mechanism | What Is Split / Divided? | Key Considerations |
| --- | --- | --- |
| **Dual approval** | Authority to approve an action | Must verify independence and block self-approval |
| **Quorum of operators** | Authority to trigger sensitive operations | Supported natively by some HSMs/approval systems |
| **Secret sharing (m-of-n)** | Secret recovery material | Requires standard algorithms, separate share storage, and testing |
| **Multi-person physical access** | Physical entry to devices/media | Does not by itself prove raw keys were not copied |

**Never split a key by slicing 32 bytes into chunks and calling it standard secret sharing.** Losing one slice prevents recovery, and naive byte splitting lacks the security properties of true threshold schemes. Use standardized HSM/vendor-supported mechanisms or vetted designs.

### 6.4. Governing Recovery Shares

When using recovery shares, custodians must ensure:

1. Every share is cataloged with identifier, owner, issuance time, protection method, and holder.
2. Shares are stored **independently** across locations, holders, and access controls—never placing all shares in a vault one account can unlock.
3. A **rotate/replace/revoke** schedule applies whenever a custodian leaves or a share is suspected compromised.
4. A **controlled recovery procedure and periodic testing** exist.
5. Shares are never photographed or sent over chat, email, logs, or insecure clipboards.
6. Only metadata and operational evidence go into the inventory—**never share values**.
7. A contingency plan exists if one share is damaged or unreachable while remaining within threshold.

### 6.5. Over-Control Carries Operational Risk

If recovering a critical system requires four custodians yet only three are reachable during a holiday, downtime can drag on even when no key was compromised.

Designs must balance:

- **Security:** prevent one person from unilaterally recovering, exporting, or destroying keys.
- **Availability:** ensure enough authorized people/quorum members can respond in emergencies.
- **Accountability:** track who participated, who verified, and what evidence was captured.
- **Recovery testability:** prove recovery works without exposing raw keys.

Never keep an uninventoried, unaudited "break-glass master key" as a shortcut for availability.

## 7. Key Ceremony: The Custodian's Role in Sensitive Operations

A **key ceremony** is a prepared, controlled procedure to generate, import, activate, back up, recover, transfer, or destroy exceptionally high-value key material. Short-lived DEKs do not require manual ceremonies; apply ceremonies proportionally to **key classification and risk policy**.

### 7.1. Before the Ceremony

- Owner specifies **purpose, affected data, algorithm, key length, lifetime, and recovery requirements**.
- Custodian defines **HSM partition, key attributes, exportability, policy, and authorized workstations**.
- Designate **operators, approvers, and witnesses**, checking for role conflicts.
- Verify hardware, firmware/infrastructure compliance, and audit logging status.
- Prepare the **runbook, ticket, rollback/abort plan**, and failure handling steps.
- Confirm that **key IDs/public-key fingerprints** and metadata can be recorded without capturing raw secrets.

### 7.2. During the Ceremony

~~~mermaid
sequenceDiagram
    participant O as Key owner
    participant C as Key custodian
    participant A as Independent approver
    participant H as HSM/KMS
    participant L as Audit log
    O->>A: Request high-risk key creation/import
    A-->>C: Approval and operation scope
    C->>H: Execute per approved runbook
    H-->>C: Key reference + key attributes
    C->>C: Verify state, exportability, allowed operations
    C->>L: Log ticket, key ID, actor, policy, and outcome
    C-->>O: Hand over key reference and status
    Note over O,H: Raw keys or recovery shares never enter tickets/logs
~~~

If the HSM enforces quorum or smart cards, each operator performs only their assigned steps. On failure or anomaly, **halt and follow the runbook**—never bypass controls or transfer raw keys over side channels.

### 7.3. After the Ceremony

- Reconcile inventory against live HSM/KMS keys.
- Verify **allowed operations**, IAM grants, cryptoperiod, version, and backup/recovery metadata.
- Confirm actors retain no lingering elevated permissions afterward.
- Record **evidence references** alongside approvers, operators, and independent witnesses.
- Notify the owner that the key is **ready for activation**; do not use it before formal sign-off.
- Evaluate whether root/KEK/signing keys need **backup or restore tests** per policy.

**Certificates and verification keys may be public**, yet adding a new public key to a trust store must still be controlled like a security change. An attacker does not need the real private key if they can trick a verifier into trusting a forged public key they planted.

## 8. Custodian in Key Usage and IAM

The *Use key* phase primarily belongs to **workloads**. Custodians must ensure workloads can perform only their authorized functions.

### 8.1. Illustrative Permission Matrix

| Role | Encrypt / GenerateDataKey | Decrypt / Unwrap | Sign | Manage Key Policy | View Audit |
| --- | --- | --- | --- | --- | --- |
| **Billing writer** | Yes, within permitted data scope | No by default | No | No | Limited metadata |
| **Billing reader** | No by default | Only authorized records/tenants | No | No | Limited metadata |
| **Release signer** | No | No | Only signing key per purpose & approval | No | Own Sign outcomes |
| **Key custodian** | No by default | No by default | No by default | Ticket-scoped, narrow, with SoD | Custody metadata |
| **Key owner** | No by default | No by default | No by default | Approves policy | Status/risk |
| **Security auditor** | No | No | No | No | Controlled read-only |

A key custodian **should not receive Decrypt, GenerateMac, Sign, or Export** merely for "watching over the key." If an operational task genuinely requires such access, grant **task-scoped, environment-scoped, time-bound, approved** privileges separately.

### 8.2. KMS Policy and IAM Are Distinct Layers

- **IAM / identity:** which principal is requesting the operation.
- **Key policy / resource grants:** which actions that principal may perform on a specific **key ID/version**.
- **Business authorization:** whether that principal may act on a specific **tenant, invoice, user, or release manifest**.
- **Custody governance:** who approves permissions, who executes changes, and who reconciles periodically.

**A successful KMS Decrypt call does not prove the caller is authorized to read every tenant's data.** The KMS may have no knowledge of record ownership; the application layer must enforce it.

### 8.3. KMS Encryption Context and AAD

Some KMSes accept an **encryption context** on encrypt/decrypt/wrap calls to bind metadata like service, environment, or tenant. This can serve as an additional access condition.

~~~json
{
  "service": "billing",
  "environment": "production",
  "tenantId": "tenant-A",
  "purpose": "invoice-dek"
}
~~~

Notes:

- Context is **typically not secret** and may appear in audit logs; never put passwords or tokens inside it.
- Context must come from **verified trusted context**, never raw client-supplied JSON.
- **KMS context protecting a wrapped DEK does not replace AES-GCM AAD at the data layer.**
- Support and enforcement semantics **depend on the provider/key type**; never assume an imagined API works uniformly across all KMSes.

Custodians must know **which policies rely on context** and explain the exact **Encrypt/Decrypt/Unwrap** context flow during audits.

### 8.4. Signing Keys and Verification Keys

Private signing keys may stay protected inside an HSM while public verification keys are distributed to clients.

Custodians must manage:

- Scope and **Sign** permissions per purpose.
- Published public keys/certificates, **key IDs, versions, and trust sources**.
- **Signing key rotation and revocation** workflows and verifier updates.
- **Key substitution** risks, where a trust store's public verification key gets swapped.
- Historical manifests or tokens signed under older versions that still require verification.

**The key custodian is not implicitly the "business signer."** Content approvers must validate business payloads prior to signing; an HSM guarantees only that the key obeys configured APIs and policies, not that every signed message is business-valid.

### 8.5. Cryptography Does Not Replace Tenant Authorization

Even when an HSM keeps a key non-exportable, if an app decrypts multi-tenant data under a shared KEK, the custodian must collaborate with **owners and application teams** to verify:

1. Proper principal authentication.
2. Tenant/resource authorization.
3. Correct key ID and KMS context selection.
4. AES-GCM AAD binding record/tenant where appropriate.
5. Never consuming plaintext before authentication tag verification.
6. Audit trails capturing operations and targets without leaking secrets.

A custodian monitoring only KMS call counts without reconciling **purpose and business policy** will miss many key-misuse scenarios.

## 9. Backup, Escrow, and Recoverability

### 9.1. Backing Up Key Material Differs from Backing Up Data

A system can have complete ciphertext backups yet fail to recover plaintext if **required KEKs/DEKs are lost**. Custodians must manage **dependencies** between keys and data.

| Component | Needed for Recovery? | Risk If Missing |
| --- | --- | --- |
| **Ciphertext + tag** | Yes | Loss of encrypted content |
| **Data nonce/IV and AAD/schema metadata** | Yes when required by mechanism | Cannot decrypt or authenticate |
| **Wrapped DEK** | Yes in envelope encryption | No path to unwrap DEK |
| **KEK/key version** | Yes if wrapped DEK depends on it | Cannot unwrap |
| **KMS encryption context** | Must be reconstructed accurately per API | KMS rejects unwrap |
| **Key backup/recovery material** | Depends on custody model | May be unable to re-establish required keys |
| **Trust/certificate evidence for signatures** | May be required for long-term records | Cannot verify signer identity/status at signing time |
| **Approval/runbook references** | Essential for controlled recovery | Emergency actions lack traceability |

**Key backup does not mean exporting raw keys.** Many platforms provide managed backup/replication within governed boundaries or impose strict limits. A non-exportable key cannot simply be backed up by dumping bytes; never alter exportability just to take backups.

### 9.2. Escrow and Recovery Require Policy

**Key escrow** allows a trusted entity/mechanism to retain recovery or access capability under defined rules. Not every architecture allows escrow—especially **zero-knowledge** models designed so providers cannot decrypt user data.

Before designing recovery, owners and custodians must agree on:

- Who can initiate recovery and who approves it?
- Does recovery require a quorum?
- Where do recovery materials live and how are they protected?
- Are tenant confidentiality and legal boundaries preserved?
- Could losing one custodian or one site block recovery?
- How long do backup/escrow copies live and how are they destroyed?
- Can legacy recovery paths be revoked if suspected compromised?

Never embed an uninventoried, uncontrolled **master password** in source code able to unlock every DEK.

### 9.3. Restore Tests Must Verify Keys Too

A realistic restore test must confirm:

1. Backup resources come from the right version/store.
2. KMS/HSM key IDs and states are available per policy.
3. Wrapped DEKs unwrap using the **exact KEK and context**.
4. Ciphertexts decrypt with the right nonce, tag, and AAD.
5. Recovered data matches original contents/metadata without cross-tenant leaks.
6. Recovery operations are audited.
7. Temporary restore privileges are revoked after the drill.

**A matching hash on a backup file does not prove it can be decrypted.** A hash proves only that backup bytes match a reference; valid keys and authenticated context are still required.

## 10. Rotation, Revocation, and Destruction: The Custodian's Duties

### 10.1. Rotation Covers Distinct Processes

| Key Type | Typical Impact of Rotation | Custodian's Role |
| --- | --- | --- |
| **KEK** | Changes wrapping/unwrapping key; may require rewrap | Track versions, grants, backup dependencies; execute per approval |
| **DEK** | Creates new DEK; may require data re-encryption | Partner with owner/app; track usage and migration |
| **Private signing key** | Switches signer to new key; publishes new verification key | Manage trust distribution, overlap, and old-key retirement |
| **HMAC key** | Generates MAC with new key; verifies old key within bounded window | Manage key IDs, verification windows, replay prevention |
| **Root/IKM** | Impacts many derived keys | Inventory blast radius, coordinate domain-by-domain migration |
| **TLS cert/signing credential** | Authenticates future connections | Coordinate trust/cert lifecycle; never confuse with DB DEKs |

Never mandate "rotate all keys" without understanding how **state, usage, dependencies, and migration paths** differ across key types.

### 10.2. Rewrap Differs from Re-Encrypt

~~~text
Legacy data:
  plaintext --DEK-v1--> ciphertext-v1
  DEK-v1 --KEK-v1--> wrapped-DEK-v1

Rewrap only:
  DEK-v1 --KEK-v2--> wrapped-DEK-v2
  ciphertext-v1 can remain unchanged

Re-encrypt:
  plaintext --DEK-v2 + new nonce--> ciphertext-v2
  DEK-v2 --KEK-v2--> wrapped-DEK-v2
~~~

Custodians must ensure **legacy decryption paths are not removed prematurely** while data or backups still depend on them, while also not leaving legacy Encrypt/Sign permissions open indefinitely after policy stops new usage.

Some organizations implement **decrypt-only/verify-only** states at the policy layer for older keys. Native KMS/HSM support varies; map states accurately.

### 10.3. Revocation on Suspected Compromise

Distinguish clearly:

- **Key material compromise:** attacker obtained raw DEK/KEK/HMAC/private key bytes.
- **Key usage compromise:** attacker gained permission to invoke Decrypt/Sign/Unwrap APIs.
- **Custodian account compromise:** attacker can alter grants, policies, rotation, or recovery.
- **Recovery share compromise:** one or enough threshold shares leaked.
- **Trust compromise:** public verification key or trust anchor was substituted.

Each demands a distinct response plan. A **non-exportable** key does not eliminate **key usage compromise**.

### 10.4. Key Destruction May Be Irreversible

Before destroying or scheduling deletion:

1. Owner confirms **retention and recovery needs** are satisfied.
2. Custodian inventories all dependent **wrapped DEKs, ciphertexts, backups, and key versions**.
3. An auditor or independent approver reviews the evidence.
4. Confirm the key has ceased creating new data or signatures.
5. Reconcile migration/rewrap/re-encrypt status and restore tests as appropriate.
6. Follow policy on **deletion approvals, waiting periods, quorum, and retention**.
7. Log outcomes and update the inventory.
8. Check whether copies of recovery materials must be destroyed separately.

Never destroy a KEK merely because **the app already switched to a new KEK**. Years-old backups may still contain DEKs wrapped under the old KEK.

## 11. Java 17 Example: Inventory and Pre-Operation Policy Gate

This example models the **key custodian as a custodial role executing approved changes**. It contains **no raw keys** and requires no specific KMS SDK.

Goals demonstrated:

- **Key metadata** tracks owner, custodian, purpose, tenant scope, state, and allowed operations.
- **Key custodian** may **Rotate** after approval, yet cannot decrypt data by default.
- **Application writer/reader** permissions vary by key state and tenant.
- **Auditor** can inspect metadata but cannot execute crypto operations.
- **Export** is denied on keys declared non-exportable.

> **Key assumption:** `Principal` and `ApprovalEvidence` in this example come **authenticated from trusted identity/approval systems**. Never read roles or approvals from client-supplied JSON and trust them. In production, enforce policy inside **IAM/KMS/HSM** alongside business authorization; a Java check outside the KMS cannot stop a credential that already holds direct KMS permissions.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class KeyCustodianPolicyDemo {

    enum Role {
        KEY_OWNER, KEY_CUSTODIAN,
        APP_WRITER, APP_READER, SECURITY_AUDITOR
    }

    enum Operation {
        ENCRYPT, DECRYPT, ROTATE, DISABLE, EXPORT
    }

    enum State {
        ACTIVE, READ_ONLY, SUSPENDED, DESTROYED
    }

    record Principal(
            String id, Role role, String tenant, boolean authenticated) {}

    record InventoryKey(
            String keyId, String keyType, String ownerTeam,
            String custodianTeam, String tenantScope,
            State state, Set<Operation> allowedOperations,
            boolean exportable, String kmsReference) {

        InventoryKey {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(keyType);
            Objects.requireNonNull(ownerTeam);
            Objects.requireNonNull(custodianTeam);
            Objects.requireNonNull(tenantScope);
            Objects.requireNonNull(state);
            Objects.requireNonNull(kmsReference);
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    // In production, approvals must come from an authenticated workflow;
    // never accept this object directly from an untrusted request.
    record ApprovalEvidence(
            String keyId, Operation operation,
            String approvedByPrincipal, Role approvedByRole,
            boolean valid) {}

    private static void deny() {
        throw new SecurityException("Key operation denied");
    }

    private static boolean isApproved(
            InventoryKey key, Principal actor,
            Operation operation, ApprovalEvidence approval) {

        return approval != null
            && approval.valid()
            && key.keyId().equals(approval.keyId())
            && approval.operation() == operation
            && approval.approvedByRole() == Role.KEY_OWNER
            && !actor.id().equals(approval.approvedByPrincipal());
    }

    public static void requireAllowed(
            Principal actor, InventoryKey key,
            Operation operation, ApprovalEvidence approval) {

        Objects.requireNonNull(actor);
        Objects.requireNonNull(key);
        Objects.requireNonNull(operation);

        if (!actor.authenticated()
                || actor.id() == null || actor.id().isBlank()) {
            deny();
        }

        // Non-exportable keys must not export material per demo policy.
        if (operation == Operation.EXPORT && !key.exportable()) {
            deny();
        }

        if (!key.allowedOperations().contains(operation)
                || key.state() == State.DESTROYED
                || key.state() == State.SUSPENDED) {
            deny();
        }

        switch (operation) {
            case ENCRYPT -> {
                if (key.state() != State.ACTIVE
                        || actor.role() != Role.APP_WRITER
                        || !key.tenantScope().equals(actor.tenant())) {
                    deny();
                }
            }

            case DECRYPT -> {
                if (actor.role() != Role.APP_READER
                        || !key.tenantScope().equals(actor.tenant())) {
                    deny();
                }
                // READ_ONLY permits reading historical data only.
                if (key.state() != State.ACTIVE
                        && key.state() != State.READ_ONLY) {
                    deny();
                }
            }

            case ROTATE, DISABLE -> {
                if (actor.role() != Role.KEY_CUSTODIAN
                        || !isApproved(key, actor, operation, approval)) {
                    deny();
                }
            }

            case EXPORT -> deny(); // Demo forbids all export operations.
        }
    }

    private static void test(
            String name, Principal actor, InventoryKey key,
            Operation action, ApprovalEvidence approval) {

        try {
            requireAllowed(actor, key, action, approval);
            System.out.println(name + ": ALLOWED");
        } catch (SecurityException ex) {
            System.out.println(name + ": DENIED");
        }
    }

    public static void main(String[] args) {
        InventoryKey key = new InventoryKey(
            "billing-dek-scope-v3",
            "AES-256-GCM data key reference",
            "billing-platform",
            "crypto-operations",
            "tenant-A",
            State.ACTIVE,
            EnumSet.of(
                Operation.ENCRYPT, Operation.DECRYPT,
                Operation.ROTATE, Operation.DISABLE),
            false,
            "kms:billing-prod/key-reference"
        );

        Principal writer = new Principal(
            "billing-writer", Role.APP_WRITER, "tenant-A", true);
        Principal readerB = new Principal(
            "billing-reader-b", Role.APP_READER, "tenant-B", true);
        Principal custodian = new Principal(
            "crypto-operator", Role.KEY_CUSTODIAN, "ops", true);
        Principal auditor = new Principal(
            "security-auditor", Role.SECURITY_AUDITOR, "ops", true);

        ApprovalEvidence trustedApproval = new ApprovalEvidence(
            key.keyId(), Operation.ROTATE,
            "billing-owner", Role.KEY_OWNER, true);

        test("Writer encrypt", writer, key,
            Operation.ENCRYPT, null);
        test("Other tenant decrypt", readerB, key,
            Operation.DECRYPT, null);
        test("Custodian decrypt", custodian, key,
            Operation.DECRYPT, null);
        test("Custodian rotate without approval", custodian, key,
            Operation.ROTATE, null);
        test("Custodian rotate approved", custodian, key,
            Operation.ROTATE, trustedApproval);
        test("Auditor export", auditor, key,
            Operation.EXPORT, null);
    }
}
~~~

Expected output:

~~~text
Writer encrypt: ALLOWED
Other tenant decrypt: DENIED
Custodian decrypt: DENIED
Custodian rotate without approval: DENIED
Custodian rotate approved: ALLOWED
Auditor export: DENIED
~~~

### 11.1. What the Code Demonstrates

1. **Inventory metadata contains no secrets**: `kmsReference` is only a reference identifier.
2. **Owner and custodian are separate roles**: owner approves, custodian executes rotation only with independent approval.
3. **Custodian role cannot Decrypt**: safeguarding keys differs from reading business data.
4. **Tenant isolation**: tenant B's reader cannot use tenant A's key.
5. **Key state**: `READ_ONLY` allows Decrypt per demo policy; blocks new Encrypt.
6. **Non-exportable**: export is blocked in policy; production must also configure HSM/KMS to prevent key extraction.
7. **Fail closed**: denies by default unless all conditions are met.
8. **Record-level metadata immutability**: `Set.copyOf` prevents callers from mutating `allowedOperations` after construction.

### 11.2. Essential Limitations to Remember

- `ApprovalEvidence.valid` is only a **simulated flag**. Production requires a **verified approval artifact** bound to actor, key, operation, expiration, ticket, usage state, and anti-replay; never trust `valid=true` supplied by a caller.
- The example does not connect to a **KMS SDK** and cannot stop someone holding direct KMS credentials from calling the API. Real controls must be **enforced by IAM/key policies/grants**.
- The example omits **per-invoice ID authorization**, context/AAD, quotas, rate limits, and provider-native authorization mechanisms.
- `READ_ONLY` is an **illustrative application-layer state**, not a universal native KMS state.
- The demo does not perform real rotation, update inventory, or emit trustworthy audit records.
- The demo does not model key versions or granular crypto operations; extend per real use case and never use untrusted input key IDs to reach other keys.

Never use `KeyCustodianPolicyDemo` as a **production security library**. It only illustrates the checks that should precede KMS/HSM API calls.

## 12. Auditing and Evidence of Custody Controls

A capable custodian must be able to explain **what was done, under which approval, on which key, when, and under what conditions**.

### 12.1. Minimum Events to Audit

| Event Group | Examples |
| --- | --- |
| **Key registration** | Key created/imported, who approved, who holds custody |
| **Custody assignment/transfer** | Assigning/changing primary, backup, and recovery custodians |
| **Access change** | Creating/modifying grants, roles, policies, service principals |
| **Crypto use** | GenerateDataKey, Encrypt, Decrypt, Sign, VerifyMac, Unwrap |
| **Lifecycle change** | Enable/Disable, rotate, retire, schedule deletion, destroy |
| **Recovery** | Initiation, approval, quorum, restore tests, outcomes |
| **Incident** | Unusual AccessDenied, usage anomalies, suspected key/credential compromise |
| **Inventory reconciliation** | Keys missing metadata, orphans, live state diverging from inventory |

Logs should typically record **timestamp, key ID/version, principal, action, policy/approval reference, request ID, outcome, and minimal necessary metadata**.

**Never log** raw keys, plaintext DEKs/KEKs, private signing keys, HMAC secrets, recovery shares, passwords, tokens, or sensitive plaintext. KMS encryption context may appear in audits; keep confidential data out of context.

### 12.2. Audit Logs Also Need Custody and Integrity

If an attacker holds `Decrypt` or `UpdatePolicy` rights and can also erase logs, determining blast radius becomes extremely difficult. Enforce:

- Dedicated log pipelines or audit stores protected against unauthorized modification/deletion.
- Separation between key administration rights and audit/retention administration rights.
- Restricted log viewing permissions because even metadata can be sensitive.
- Synchronized timestamps, correlation IDs, and risk/compliance-aligned retention.
- Reconciling KMS/HSM logs against **tickets, inventory, and IAM changes**.
- Periodic monitoring of overdue reviews/rotations and granted privileges.

**Audit trails are not direct preventive controls**: policies and IAM must enforce limits prior to execution. Auditing supports detection, forensics, and continuous improvement.

### 12.3. Governance Metrics Worth Tracking

- Percentage of keys with **valid owners and custodians**.
- Count of **orphan** keys, keys lacking recovery plans, or keys overdue for review.
- Count of keys/grants **diverging between inventory and KMS/HSM**.
- Number of custody transfers where the outgoing custodian's permissions remained unrevoked.
- Count of keys nearing end of cryptoperiod or operating outside policy.
- **Restore test success rate** across keys/datasets requiring recoverability.
- Frequency of **break-glass** usage and time to revoke temporary access.
- Number of policy/grant changes lacking independent approval.
- Rates of Key Usage Errors, AccessDenied, anomalous Sign/Decrypt, and unapproved key imports.

Do not target "every key has a raw backup" if your system has ephemeral session keys or non-exportable keys that must not be backed up raw. The right target is **every key has a recovery/destruction policy suited to its purpose**.

## 13. Practical Scenario: Changing the Custodian of a Production KEK

### Context

A KEK named **billing-kek-prod-v3** wraps millions of DEKs. Its primary custodian belonged to CryptoOps; the assigned engineer is moving to another department. The key owner wants to transfer custody to **Security Platform** without disrupting `PaymentService`.

### Safe Execution Plan

1. **Owner confirms scope:** which data the KEK protects, key state/version, criticality, cryptoperiod, and backups.
2. **Designate new custodian** and alternate; open an approved ticket.
3. **Inventory legacy access:** console access, KMS key policies, IAM groups, service accounts, break-glass credentials, and recovery materials.
4. **Grant bounded new permissions:** new custodian receives necessary management permissions, **not implicit Unwrap over all DEKs**.
5. **Verify state and recovery:** confirm key remains non-exportable, authorized workloads still unwrap old DEKs, and backup/recovery plans remain valid.
6. **Revoke outgoing custodian permissions:** remove admin groups/rights, revoke tokens/smart cards, replace recovery shares if policy requires.
7. **Update inventory:** owner, custodian, backup, escalation, `approvalRef`, `reviewDueAt`, and handover date.
8. **Independent audit:** security/auditor reconciles live policy against the ticket and inventory record.
9. **Post-transfer monitoring:** watch for Decrypt/Unwrap abuse, unexpected AccessDenied, and operational regressions.

~~~mermaid
flowchart TD
    A["Owner approves custody transfer"] --> B["Reconcile key and current grants"]
    B --> C["Grant bounded permissions to new custodian"]
    C --> D["Verify state, recovery, proper usage"]
    D --> E["Revoke outgoing custodian permissions"]
    E --> F["Update inventory and chain-of-custody evidence"]
    F --> G["Auditor independently verifies"]
    G --> H["Monitor changes and close ticket"]
~~~

### Decisions to Avoid

**Never export the KEK to a file and hand it to the new team** simply because custody changed. If the KEK resides non-exportably in KMS/HSM, transfer happens through **permissions and accountability**, not copying key bytes.

**Do not mandate KEK rotation on every custody change** absent compromise indicators or policy requirements. Transferring administrative access is often enough; however, if the outgoing custodian held **recovery shares or secrets usable outside IAM**, evaluate appropriate rotation/reconstitution.

**Do not disable KMS permissions for read/write application workloads** while revoking only the outgoing custodian's admin rights, unless incident response requires it. Distinguish operational principals from business principals.

## 14. Incident Scenario: Compromised Custodian Account

A key custodian's account is compromised by an attacker. Logs show requests to modify grants and inspect KEK metadata. There is no evidence the raw KEK was exported.

### 14.1. Questions That Must Be Answered

- Did the account hold permission to **add IAM grants for Decrypt/Sign/Unwrap**?
- Could the attacker create a **service principal** or alter policies to use the key indirectly?
- Did they access backup/recovery materials, hardware tokens, or vaults?
- Which KMS operations succeeded or were denied?
- Were any applications or tenants newly granted permissions?
- Is the HSM truly non-exportable and was the policy intact?
- Were any keys/versions/aliases repointed, causing applications to pick the wrong key?
- Could the same account delete or alter audit logs?
- Which sessions/tokens remain valid in secondary systems?

### 14.2. Response Steps

1. **Disable and revoke active sessions/credentials** of the suspected account.
2. **Freeze high-risk key policy changes** within the investigation boundary.
3. Preserve audit logs, IAM grant history, and key inventory snapshots.
4. Reconcile permissions, key states, and aliases against approved baselines.
5. Revoke suspicious grants; assess what **Decrypt/Unwrap/Sign** calls could have occurred.
6. Inspect recovery shares, backups, certificates/trust stores, and dependent custodians.
7. Decide on **rotation/rekey/re-encrypt** based on **key type and exposure scope**, not solely on whether raw bytes were exportable.
8. Update custodian/approval chains, enforce separation of duties, and patch the exploited process.
9. Verify live operations, audits, and recovery afterward.

**Non-exportable keys do not rule out key usage compromise.** An attacker may never learn KEK bytes yet still invoke the API to extract plaintext DEKs or forge signatures if they granted themselves access.

### 14.3. Distinguishing Material Compromise from Permission Compromise

| Incident | Potential Impact | Typical Response |
| --- | --- | --- |
| **Raw DEK exposed** | Data encrypted under that DEK | Generate new DEK / re-encrypt; investigate copies |
| **Raw KEK exposed** | Wrapped DEKs can be unwrapped | Replace KEK; assess replacing DEKs and affected data |
| **KMS Unwrap permission hijacked** | DEKs can be retrieved via API | Revoke access; analyze key-use logs and accessed data |
| **Private signing key exposed** | Forged signatures and identity spoofing | Revoke/rotate; notify verifiers; assess artifacts |
| **Sign permission hijacked** | Forged signatures still possible even if non-exportable | Disable grant; investigate issued signatures |
| **Recovery shares exposed** | Key can be reconstructed if threshold met | Replace shares/keys per policy; review all custodians |
| **Trust store altered** | Verifiers trust forged public keys | Restore trust; audit verified contents |
| **Key accidentally deleted** | Data loss / inability to decrypt | Restore from valid backups or manage data loss |

## 15. Common Key Custodian Mistakes

| Mistake | Why It Is Dangerous | Prevention |
| --- | --- | --- |
| **Omitting custodian from inventory** | Nobody accountable for recovery/rotation | Mandate custodian and backup per criticality |
| **Custodian also holds all Decrypt/Sign rights** | One compromised account exposes broad data | SoD, least privilege, duty-specific grants |
| **Confusing owner with custodian** | Business decisions and safekeeping blur | Explicit RACI and roles |
| **Updating custodian name without revoking old IAM** | Legacy privileges persist | Handover workflow with live reconciliation |
| **Storing raw keys/recovery shares in inventory** | Inventory breach equals full key breach | Store only metadata and references |
| **Assuming non-exportable means unabusable** | Decrypt/Sign APIs can still be abused | Usage controls, audit, business authorization |
| **One custodian holding all recovery shares** | Defeats split knowledge and quorum | Separate storage and independent access controls |
| **Ad-hoc splitting of raw keys** | Lacks proper threshold secret-sharing guarantees | Use approved standardized mechanisms |
| **Never testing restores** | Backups may fail during real incidents | Realistic recovery drills covering keys and ciphertexts |
| **Rotating keys without updating inventory** | Stale versions, states, and dependencies | Automated metadata reconciliation |
| **Deleting old KEKs too early** | Legacy backups/data become unrecoverable | Dependency mapping and pre-destruction approvals |
| **Letting clients pick arbitrary key IDs** | Access to other tenants' keys | Select keys from trusted policy and identity |
| **Equating KMS policy with business authorization** | Valid Decrypt on wrong tenant's data | IAM + app authorization + AAD |
| **Allowing key admins to delete audit logs** | Conceals abuse during investigations | Separate audit privileges and tamper-evident logs |
| **Routing all changes through a shared admin account** | Destroys individual accountability and SoD | Individual identities, approvals, session logging |
| **No succession plan when primary leaves** | Key becomes an operational single point of failure | Backup custodian and succession workflow |
| **Trusting arbitrary submitted fingerprints/public keys** | Forged signatures paired with attacker verification keys | Managed trust stores, certificates, and JWKS |
| **Ignoring cryptoperiods** | Old keys keep protecting new ciphertexts/signatures | Lifecycle state and enforced expiration policies |

## 16. Key Custodian Implementation Checklist

1. **Key inventory:** Does every key list ID/version, purpose, algorithm, environment, and storage reference?
2. **Ownership:** Has a business-accountable owner been assigned and accepted responsibility?
3. **Custodianship:** Are primary custodian, backup/escalation, and active status established?
4. **Custody mode:** Is the key in KMS/HSM, keystore, vault, or offline backup? Who accesses each boundary?
5. **Material vs. reference:** Is the inventory free of raw keys, private keys, tokens, and recovery shares?
6. **Key policy:** Are allowed operations, principals, and grants recorded or referenced?
7. **Separation of duties:** Are owner, executor, approver, and auditor free of dangerous privilege conflicts?
8. **Dual control:** Do high-risk root/KEK/signing operations require independent approval per policy?
9. **Split knowledge/quorum:** If recovery shares exist, are they stored independently and reconstructed via standard mechanisms?
10. **Key ceremony:** Do creation/import/recovery/destruction events follow runbooks with actors, controls, and evidence?
11. **Access review:** Have outgoing custodians' and departed employees' privileges been revoked?
12. **Key state:** Does inventory match actual Enabled/Disabled/PendingDeletion and key versions?
13. **Cryptoperiod:** Are activation, expiry, rotation/review deadlines, and decrypt-only states tracked?
14. **Business authorization:** Are Decrypt/Sign/Unwrap checked against tenant/resource and purpose?
15. **Context:** Do encryption context, KMS grants, and AAD come from trusted sources rather than raw client input?
16. **Backup/restore:** Are recovery plans, key dependencies, and data-at-rest restore test results documented?
17. **Secret hygiene:** Are raw DEKs/KEKs, private keys, and recovery shares kept out of logs, chat, CI secrets, and inventory?
18. **Monitoring:** Are alerts active for policy changes, new grants, anomalous calls, orphan keys, and overdue reviews?
19. **Incident response:** Does the plan distinguish key-material compromise from key-usage/policy compromise?
20. **Revocation:** Can you rapidly disable principal access, swap keys/trust, and assess impact?
21. **Destruction:** Are dependency inventory, destruction approval, retention, and independent verification enforced?
22. **Handoff:** Do custodian changes update registry, IAM, recovery materials, and audits together?
23. **Audit integrity:** Are key administrators blocked from unilaterally deleting abuse evidence?
24. **Testing:** Have you simulated staff departure, missing backup custodians, lost shares, cross-tenant attempts, restores, and rotations?
25. **Governance:** Do owners and custodians run periodic policy reviews and prune excessive grants?

## 17. Self-Check Questions

**Q1.** Is a key custodian permitted by default to Decrypt all data using keys they manage?

**Answer:** No. The custodian's role is **safekeeping and control**. Decrypt/Sign/Unwrap permissions must follow IAM and specific operational needs, never coming automatically from the custodian label.

**Q2.** What is the most important distinction between a key owner and a key custodian?

**Answer:** The owner is accountable for the key's **business purpose, policy, and risk**; the custodian is accountable for **secure custody and operations** under approved policies. Separating them reduces privilege conflicts.

**Q3.** Why should inventory store `kmsReference` rather than raw KEKs or private signing keys?

**Answer:** Inventory is for governance traceability, not secret storage. Storing raw keys lets anyone with inventory read access copy or misuse key material, defeating KMS/HSM protection boundaries.

**Q4.** An HSM stores a KEK as non-exportable. If an attacker compromises a principal with `Unwrap`, is data completely safe?

**Answer:** No. Depending on the architecture, the attacker can abuse `Unwrap/Decrypt` APIs to obtain DEKs or plaintext without ever exporting the KEK. Least privilege, monitoring, grant revocation, and business authorization are still vital.

**Q5.** Why isn't updating `custodianTeam` in the inventory enough to complete a handover?

**Answer:** The outgoing custodian may still retain IAM grants, tokens, smart cards, or recovery shares. Handover completes only when actual access is updated/revoked, recovery plans are verified, and evidence is logged.

**Q6.** Are dual control and split knowledge the same thing?

**Answer:** No. Dual control requires **multiple independent actors to authorize/execute an action**; split knowledge divides a secret so no single party can reconstruct the whole. A design may employ either or both.

**Q7.** Why shouldn't you split an AES key in half, hand each half to a person, and call it standard "threshold secret sharing"?

**Answer:** Slicing bytes merely splits material mechanically without the security properties of a vetted threshold scheme, and losing either half makes recovery impossible. Use standardized or HSM-supported schemes.

**Q8.** You have a ciphertext backup whose SHA-256 hash matches. If the sole KEK needed to unwrap its DEK was destroyed, can you restore it?

**Answer:** Not reliably—often impossible. A hash verifies backup bytes, not key recovery. Protect key dependencies and test restoring DEKs, KEKs, and context together.

**Q9.** Does KEK rotation force re-encrypting all data under a new DEK?

**Answer:** No. You can **rewrap the same DEK** under a new KEK without touching data ciphertexts. Re-encryption is evaluated separately if the DEK or data was compromised.

**Q10.** A custodian leaves the organization. If their IAM role was deleted yet they still possess an offline recovery share, has access been fully revoked?

**Answer:** Not necessarily. Evaluate **recovery materials**, remaining shares/quorums, share rotation or re-keying per policy, and reconcile all access paths.

**Q11.** Should a key custodian be able to self-approve and execute root key destruction and delete audit logs?

**Answer:** Never in systems requiring cross-checks. Destroying high-tier keys typically requires owner/security approval, scoped operator execution, and independent audit evidence; losing a root key can be unrecoverable.

**Q12.** If a private signing key sits inside a KMS/HSM, do you still need to manage public verification keys and trust stores?

**Answer:** Yes. Verifiers need **public keys authenticated for the right issuer/purpose**. An attacker does not need the real signing key if they can swap the public key in the verifier's trust store.

**Q13.** Should a key custodian target "all keys have raw backups" or "all keys have an appropriate recovery/destruction policy"?

**Answer:** The latter. Ephemeral session keys should not be backed up, and many non-exportable keys cannot be backed up raw. What matters is matching risk, recoverability, and policy to **each key type**.

**Q14.** A principal has KMS permission on a DEK, yet lacks business authorization to read tenant B's invoices. KMS Decrypt succeeds on record B. May the app return plaintext?

**Answer:** No. KMS/IAM verifies key access, not every record-level business rule. The application must still verify principal–tenant–resource authorization and valid AAD/context.

**Q15.** What must a custodian do upon discovering a signing key past its cryptoperiod is still creating new signatures?

**Answer:** Check policy and owner, block out-of-policy `Sign` calls, shift the signer to an authorized key, evaluate issued signatures, update inventory/trust, and log an audit/incident per severity.

**Q16.** When a custodian account is suspected compromised yet no raw key export appears in logs, can you conclude "no compromise occurred"?

**Answer:** No. An attacker could have altered grants, called Sign/Unwrap APIs, tampered with trust stores, or touched recovery materials. Investigate **key usage and policy compromise**, not just raw key exfiltration.

## Conclusion

**A key custodian is the operational guardian and controller of accountability for cryptographic keys**, turning a key inventory into a living governance tool rather than a passive list of IDs. Secure key management requires a **clear owner, accountable custodian, proper storage boundaries, least-privilege operation rights, and verifiable audit evidence**.

In Java systems utilizing **KMS/HSM, DEK/KEK, digital signatures, HMAC, key agreement, and envelope encryption**, custodians rarely need to read raw keys. Their mandate is to sustain **chain of custody, IAM grants, dual control where needed, recovery, rotation, revocation, destruction, and audits** across changing staff, applications, and key versions.

**Keeping keys safe is not just keeping key bytes secret; it is knowing who is accountable, who holds cryptographic usage rights, who can change controls, and how to prove every lifecycle step was executed properly.**
