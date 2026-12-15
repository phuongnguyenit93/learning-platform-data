# Key Owner and Key Custodian

## 1. Why Separate Accountability from Key Custody?

In a security system, **cryptographic keys** can be used to encrypt data (AES), protect other data keys, generate digital signatures (RSA, ECDSA, EdDSA), or authenticate between services. If a key leaks, is misused, is deleted prematurely, or cannot be recovered, consequences can include loss of data confidentiality, forged signatures, or inability to read legitimate data.

Key management is therefore not only about selecting algorithms and storage locations. A more important question is: **who has the authority to decide what a key is used for, and who is responsible for operating and protecting the key?** Two roles commonly used to answer this are **key owner** and **key custodian**.

For example, a payment system uses a key in KMS to protect sensitive information. The lead responsible for payment data must decide the intended purpose, which applications are permitted to decrypt, and data retention durations. The platform security team may be responsible for generating keys, configuring KMS, executing rotations, enforcing access controls, and recording audit logs. Without a clear boundary between these two groups, a permission change or key deletion operation can bypass both business controls and technical controls.

> **Core principle:** The key owner is accountable for **decisions and risks tied to the key**; the key custodian is responsible for **governing, safeguarding, and operating the key according to approved policy**. Specific job titles may vary across organizations; what matters is that responsibilities and authorities are documented in writing.

## 2. Who Is the Key Owner?

The **key owner (accountable key owner)** is the individual, team, or unit assigned ultimate accountability for a key or group of keys. In an enterprise, this may be a system owner, data owner, product owner, or delegated unit. The *owner* is not necessarily the person who generated the key, holds the key material, or has permission to view the key in plaintext.

Typical decisions made by a key owner include:

- **Purpose and usage scope:** What data the key encrypts, what message types it signs, and whether it is for production or testing; no arbitrary reuse for other purposes.
- **Classification and protection requirements:** The sensitivity tier of the data/key; whether KMS, HSM, non-exportable keys, additional authentication, or multi-party control are required.
- **Who is authorized to use it:** Confirming which services, systems, or groups have a legitimate business need to encrypt, decrypt, or sign; requiring approval for sensitive permission grants.
- **Lifecycle:** Approving activation, rotation schedule, retention time for legacy versions, replacement plans, revocation, retirement, and destruction once no data dependencies remain.
- **Risk and exceptions:** Deciding incident response actions upon suspected compromise; approving or escalating exceptions per policy; ensuring retention, audit, and business continuity obligations are met.

The owner must carry **accountability**: if asked why a service holds decryption permission, which data depends on a key, or why a key remains active, it must be clear who made the decision and where the corresponding approval evidence resides.

## 3. Who Is the Key Custodian?

The **key custodian (key safeguard/operator)** is the role tasked with **executing the protection and operation** of keys across their lifecycle. A custodian may be a KMS/HSM administrator, infrastructure security team, PKI operations team, or a designated set of individuals in a physical control procedure. A KMS service automates many storage operations, yet the organization still needs people or teams responsible for operating the service and configuring policies.

Typical responsibilities of a key custodian:

- Generating or importing keys per approved procedures; preferring creation inside KMS/HSM when avoiding key material export.
- Administering key stores, environment partitioning, versions, access policies, backups, and appropriate recovery plans.
- Granting, updating, or removing permissions **according to approved requests**; implementing least privilege and separating key administration rights from key usage rights.
- Executing rotation, version transitions, disabling, revocation, or key destruction following vetted runbooks.
- Monitoring key usage events, administrative actions, anomaly alerts, and audit evidence.
- Participating in incident response, recovery drills, and responsibility handovers during staff changes.

**Custodians do not automatically hold permission to read plaintext keys or decrypt business data.** For non-exportable keys in HSM/KMS, custodians can manage key policies and states without ever receiving the private key/plaintext key. Conversely, poorly designed administrative permissions can still allow a custodian to grant themselves decryption rights; therefore, both policy-modification rights and key-usage rights must be controlled.

## 4. Distinguishing the Two Roles and Related Roles

| Dimension | Key Owner | Key Custodian |
| --- | --- | --- |
| Focus | Policy, intended purpose, risk acceptance | Protection, technical operations, administration, and trail preservation |
| Question to answer | **Why and who is permitted to use the key?** | **How is the key safely held and operated?** |
| Typical authority | Approves requests, access scope, lifecycle changes | Implements KMS/HSM configs, lifecycle, and monitoring per approval |
| Access to key material | Not required | Not required; prefer non-exportable keys |
| During incidents | Prioritizes business needs and replacement scope, coordinates risk handling | Isolates keys, locks permissions, collects logs, executes remediation plan |
| Required evidence | Decisions/approvals, classification docs, usage lifetime | Change logs, KMS/HSM events, recovery test results |

Beyond these two roles, a system commonly includes:

| Role | Primary Responsibility | Example Permissions |
| --- | --- | --- |
| **Key user / cryptographic user** | Uses the key for authorized application functions | `Encrypt`, `Decrypt`, `Sign`, `Verify` within required scope |
| **Key administrator** | Executes technical configuration, typically within the custodian group | Lifecycle and configuration admin, without automatic decryption rights |
| **Security approver / reviewer** | Approves sensitive controls, reviews exceptions, verifies separation of duties | View requests, approve, check compliance |
| **Auditor** | Verifies validity of decisions and operation history | Read-only access to metadata and logs, cannot modify keys or policies |

One person may wear multiple hats in small systems, yet **should not simultaneously request, self-approve, grant permissions, and use a sensitive key**. High-assurance systems require separation of duties alongside independent approval.

### Separation of Duties, Dual Control, and Split Knowledge

- **Separation of duties:** No single individual controls the entire chain of deciding and executing a sensitive operation.
- **Dual control:** A critical operation requires participation or confirmation from at least two authorized individuals, such as modifying root administrative permissions or key-import ceremonies into an HSM.
- **Split knowledge:** Splitting a secret into multiple shares using a securely designed scheme; no single individual holds enough information to reconstruct the secret. This typically appears in specialized key ceremonies, not as a default requirement for every KMS key.

**Dual control is not synonymous with split knowledge.** Two people confirming a key destruction command is dual control, yet it does not mean the key itself was split into secret shares. If splitting shares, use an appropriate cryptographic scheme—do not naively chop a key string into segments and call it secure.

## 5. Applying Across Each Stage of the Key Lifecycle

One design approach treats the key owner as accountable for requirements and decisions, and the custodian as the verifiable implementer. The table below is an **example assignment**; organizations must adapt it to real permissions and processes.

| Stage | Key Owner | Key Custodian | Control / Evidence |
| --- | --- | --- | --- |
| **Proposal** | Defines data, purpose, sensitivity, lifetime | Advises on key type, KMS/HSM, technical constraints | Key record and approval |
| **Creation / import** | Approves policy and scope | Creates/imports via secure randomness inside appropriate protection boundary | Key creation audit event, non-exportable config |
| **Provisioning / activation** | Confirms permitted services and actions | Assigns specific permissions to service identities, sets constraints | Access grant decision, IAM/key policy, change log |
| **Storage / usage** | Monitors business needs and dependencies | Maintains KMS/HSM, protects metadata, monitors events | Operation logs; anomaly alerts; periodic permission reviews |
| **Rotation** | Selects timing, approves data compatibility plan | Creates new version/key, transitions apps, tests reading legacy data | Migration plan, test and rollback results |
| **Suspected compromise / revocation** | Decides replacement priority based on data impact | Restricts permissions, disables usage, creates replacement key, preserves evidence | Incident record, detection and remediation timestamps |
| **Retirement / destruction** | Confirms no dependencies, retention expired, no legal holds | Disables, waits safety period, destroys per procedure | Destruction approval, backup check, destruction log |

Do not use the single word "revocation" as a catch-all for every action. **Disabling** typically prevents key usage while preserving metadata and recoverability. **Revoking** key usage permissions or certificates has distinct meanings depending on the system (e.g., CRL/OCSP for digital certificates). **Key destruction** can be irreversible, leading to permanent loss of decryption capability; it must follow its own dedicated procedure.

### Notes by Key Type

- **Symmetric keys:** Anyone holding permission to decrypt with the key can access the corresponding encrypted data. Restrict KMS decryption call permissions, ciphertext access rights, and application plaintext access rights alike.
- **Asymmetric key pairs:** Public keys may be distributed widely per purpose; private keys must be protected. For signing keys, `Sign` permission is normally more sensitive than `Verify`; restrict the types of data signed and log usage.
- **Signing keys / certificates:** Rotating private keys and replacing certificates must consider validation of old signatures, trust chains, public key distribution, and historical signature verification rules. Destroying a private key too early can disrupt business operations or retention rules.
- **Key Encryption Keys (KEKs) and Data Encryption Keys (DEKs):** Owners must know which data depends on a KEK and how DEKs are recovered. Custodians must ensure old versions remain usable during transitions.

## 6. Practical Example: Encrypting Data with KMS and Envelope Encryption

Suppose `payment-api` stores transaction records in a database. The organization uses **envelope encryption**: data is encrypted with a **DEK** (Data Encryption Key); the DEK is wrapped with a **KEK** (Key Encryption Key) managed by KMS/HSM. The application stores data ciphertext and the wrapped DEK, without persisting plaintext DEKs long-term.

```mermaid
flowchart TD
    O[Key owner: payment system owner] -->|Approves purpose, permissions, lifecycle| P[Key usage policy]
    C[Key custodian: platform security team] -->|Implements and enforces controls| P
    P --> K[KMS/HSM holding KEK]
    A[payment-api: key user] -->|Authorized service identity| K
    K -->|Issues or unwraps DEK via permitted API| A
    A -->|Encrypts or decrypts inside app environment| D[(Encrypted data + wrapped DEK)]
    K --> L[(Key usage and admin logs)]
    C -->|Monitors| L
```

**Data write flow**, conceptually:

1. `payment-api` authenticates via its service identity and asks the KMS to issue a DEK; the KMS returns a plaintext DEK for the authorized session alongside a KEK-wrapped DEK.
2. The application uses the DEK to encrypt data with an authenticated algorithm, such as AES-GCM with a per-key unique nonce and appropriate Additional Authenticated Data (AAD) controls.
3. The application stores `ciphertext`, decryption details (e.g., nonce, tag, key ID/version, or encryption context), and the **wrapped DEK**. Never write plaintext DEKs to logs, databases, or config files.
4. The application minimizes how long the DEK stays in memory and clears controllable copies after use; memory clearing is not always strictly guaranteed by the runtime.

**Read flow**: the application reads ciphertext and wrapped DEK, calls KMS to unwrap the DEK if permitted, and decrypts data inside the process. `Decrypt` permission in KMS is sensitive: it can yield plaintext DEKs to read corresponding data. Thus you cannot rely solely on "the key sits in KMS" to conclude every application is safe.

Division of responsibilities in the example:

| Principal | Permitted To Do | Should Not Unilaterally Do |
| --- | --- | --- |
| **Payment system owner** | Specify data needing protection, confirm `payment-api` needs `GenerateDataKey`/`Decrypt`, approve changes | Extract plaintext KEK or grant themselves KMS permissions |
| **KMS custodian** | Create non-exportable KEK, configure policies, rotation, monitoring, protect backups per procedure | Grant themselves `Decrypt` to read payment records or bypass approvals |
| **`payment-api` identity** | Call required cryptographic APIs with the exact authorized key and context | Create/delete keys, edit policies, grant permissions to other services |
| **Auditor** | Read change history and relevant usage events | Decrypt business data, modify policies |

If KMS supports **encryption context** or equivalent constraints, attributes such as environment code, tenant, or data type can narrow permitted operations. Context must be verified against data and policies; client-declared values do not by themselves turn into user authentication.

### When Rotating a KEK, Can Legacy Data Still Be Read?

This depends on how the system manages **key versions**. Many KMS platforms retain old versions to decrypt previously wrapped DEKs; thus rotating KEK material may not require immediately re-encrypting all data. However, switching to a **brand-new KMS key**, changing systems, or destroying old versions may require **rewrapping DEKs** or re-encrypting data. The owner must approve compatibility requirements and version retention periods; the custodian must test reading legacy data before retiring old keys.

## 7. Designing Permissions So Roles Do Not Cross Boundaries

A common mistake is labeling "owner" and "custodian" in documentation while giving both full KMS administrative privileges. Separation then exists only on paper. Boundaries must be enforced through distinct identities, KMS policies, IAM/ABAC policies, approval workflows, and tamper-resistant logs.

**Reference least-privilege matrix** (API names vary by platform):

| Capability | Owner | Custodian | Application | Auditor |
| --- | :---: | :---: | :---: | :---: |
| View metadata, classification, and purpose | Yes | Yes | When needed | Yes |
| Approve permission grants / key destruction | Yes | Per separate workflow | No | Verify evidence |
| Create keys, rotate, disable | Not needed | Yes, per approval | No | No |
| Edit KMS policies / permissions | Not needed | Limited and independently controlled | No | No |
| Call `Encrypt` / `GenerateDataKey` | Per specific need | Not by default | Yes, within scope | No |
| Call `Decrypt` / `Sign` | Not by default | Not by default | Only when business requires | No |
| View audit logs | Relevant ones | Yes | Restricted | Yes, read-only |

On some platforms, **an administrator can edit a policy and then grant themselves key usage permissions**. Therefore, treat policy editing, grant creation, IAM modification, service identity impersonation, and log disabling as **privilege escalation** paths. Common countermeasures include independent approvals, restricting delegation/grant rights, separating admin accounts/roles, alerting on sensitive changes, and time-bounded temporary elevation mechanisms.

**Dual control** fits high-impact or irreversible operations such as specialized key material export/import, root governance policy changes, or scheduling destruction of a KEK protecting critical data. Not every routine cryptographic operation needs two approvers; that would hinder operations and create incentives to bypass the process.

## 8. Coordination Workflow Between Owner and Custodian

A simple yet auditable operational workflow:

1. **Key registration:** Owner submits a request specifying data, purpose, classification, environment, authorized principals, lifetime, and recovery requirements.
2. **Assessment:** Custodian or security team checks algorithm, storage location, KMS/HSM requirements, backup/recovery capability, and impact on related keys.
3. **Independent approval:** Authorized party confirms scope; specialized operations include additional approvers per policy.
4. **Provisioning:** Custodian creates the key, attaches metadata, grants least-privilege access, configures logging and alerts. Test and production keys remain separate.
5. **Verification:** Application tests required functions; tests denial for unauthorized identities; confirms operation history is logged.
6. **Periodic review:** Owner confirms which services still need which keys and permissions; custodian reviews events, excess grants, version states, and rotation plans.
7. **Decommissioning:** Owner confirms no remaining need and no dependent ciphertexts or retention mandates; custodian executes disabling, waiting period, and destruction per procedure, archiving evidence.

Every important key should have a **key inventory** minimally containing: key identifier and version, system/environment, purpose and algorithm type, data classification, current owner and custodian, authorized applications, storage location, creation/activation date, rotation cycle, revocation/destruction plan, dependent data, backup/DR status, and links to approvals. This registry never contains private keys, secrets, or plaintext DEKs.

### Emergency Procedure When Key Compromise Is Suspected

Suppose logs show an unfamiliar identity repeatedly calling decryption. The custodian must promptly restrict/quarantine related permissions, preserve logs, and alert incident response; the owner identifies potentially affected data and services, prioritizes business continuity, and approves key replacement. Technical steps may include disabling grants, rotating compromised credentials, creating a new key, migrating applications, rewrapping/re-encrypting data if needed, and assessing unauthorized data decryption.

Never **permanently delete a key immediately upon noticing an anomaly**: before knowing which data still depends on it, that action can destroy legitimate data and forensic evidence. Nor should you delay locking down abused permissions waiting for a meeting. Procedures should pre-authorize **emergency isolation** rights for custodians/incident responders, specify when to notify the owner, and require post-incident review.

## 9. Common Mistakes and Consequences

| Scenario | Risk | Remediation |
| --- | --- | --- |
| No owner assigned or owner changed departments | No one decides whether to retain, rotate, or destroy the key | Mandate owner in inventory; maintain handover and review processes |
| Custodian self-approves and grants themselves decryption rights | Unauthorized data access even though key sits in KMS | Separate approval, administration, and usage; monitor policy/grant changes |
| Sharing KMS administrative accounts | Cannot attribute changes to an individual | Individual identities, MFA, temporary elevation, and audit trails |
| Embedding private keys/DEKs in source code or logs | Leakage through repos, CI, backups | Generate/store keys via proper mechanisms; block export and scan for leaks |
| Rotating keys while ignoring legacy data | Unable to decrypt transactions, backups, or archived data | Map dependencies, test rewrap/restore, and retain needed versions |
| Keeping keys forever "just in case" | Increases exposure time and blast radius on compromise | Define cryptoperiods, retention durations, and review/destruction schedules |
| Destroying keys while dependent backups exist | Backups cannot be restored; risk of permanent data loss | Test recovery, check retention/legal holds before destruction |
| Monitoring only key-usage calls while ignoring policy edits | Attackers grant themselves rights and decrypt undetected | Alert on admin operations, grants, log disabling, and anomalous activity |

## 10. System Design Self-Assessment Checklist

Before placing a critical key into production, the team should be able to answer:

1. Who is the **key owner**, who is the **key custodian**, and who covers when they are unavailable?
2. Has the owner approved the **purpose**, **consuming applications**, **cryptographic operations**, and **lifetime**?
3. Can the custodian grant themselves `Decrypt` or `Sign`, edit IAM/grants, or disable logs? If so, what independent control prevents abuse?
4. Where is key material generated and stored? Which keys are exportable; which must stay inside KMS/HSM?
5. Is auditing enabled for **both key usage and permission/state changes**? Who monitors alerts and who holds emergency response authority?
6. When rotating or destroying a key, how will **legacy ciphertexts, backups, historical signatures**, and dependent services be handled?
7. Is there evidence of approvals, recovery testing, periodic reviews, and role handovers?

### Key Takeaway

The **key owner** is accountable for usage needs, policies, and risks of a key. The **key custodian** protects, administers, and operates the key in line with authorized decisions, using least privilege and auditable actions. This model works only when role boundaries are reflected in **actual KMS/HSM permissions, approval workflows, independent controls, and key lifecycle planning**.
