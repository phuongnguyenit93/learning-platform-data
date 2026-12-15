# Key Management Practices Statement (KMPS)

> **Chapter:** Key Management Fundamentals  
> **Scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understand and govern the entire cryptographic key lifecycle, from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **Key Management Practices Statement (KMPS)** is and why an organization needs this document when operating systems that use cryptographic keys.
2. Distinguish **Key Management Policy (KMP)**, **KMPS**, standard operating procedures (SOP/runbooks), and implementation evidence.
3. Author KMPS content for key types such as Data Encryption Keys (DEKs), Key Encryption Keys (KEKs), signing keys, TLS keys, and root keys in KMS/HSM.
4. Map each stage of the key lifecycle to controls, accountable parties, logs, and recovery mechanisms.
5. Spot KMPS documents that are overly generic, lack verifiability, or miss real operational risks.

## 2. What Is a KMPS?

A **Key Management Practices Statement** is a controlled description of **the practices an organization actually applies to manage cryptographic keys**. A KMPS explains how the organization implements its key management policy requirements through specific systems, procedures, and responsibilities, within which scope, and with what evidence.

For example, the statement "production encryption keys must be protected" is not enough for operators to know what to do or for auditors to know what to check. A KMPS clarifies: data-wrapping keys are managed in KMS; key usage permissions bind to workload identities; administrative accounts do not automatically hold data decryption rights; policy changes require approval; every sensitive API call is recorded in the centralized audit system.

A KMPS is a **commitment describing operational reality**, not a wish list. If the statement claims "separation of duties" while a single account can self-approve, export keys, delete logs, and destroy keys, the document does not reflect reality.

In a key management architecture, four documentation layers can be viewed as follows:

| Layer | Question Answered | Example |
| --- | --- | --- |
| **KMP — Policy** | *Which requirements must be met?* | Production keys must have an owner, restricted usage purposes, and auditing. |
| **KMPS — Practices Statement** | *How does the organization fulfill those requirements?* | Production KEKs are generated in KMS, only identified workloads receive usage rights, permission changes require approval, and audit logs are retained. |
| **SOP / runbook** | *What step-by-step actions do on-call operators take?* | Steps to request key creation, verify config, approve, activate, roll back, and handle errors. |
| **Evidence** | *How do we prove the above are actually happening?* | IAM/KMS configs, approval tickets, event logs, audit reports, and recovery drill records. |

A **Certificate Practice Statement (CPS)** in a PKI system focuses on the practices of a certificate-issuing organization such as a CA. A KMPS has broader scope over managing **key material** across systems: symmetric keys, asymmetric keys, signing keys, wrapping keys, backup keys, and related practices. An organization may need both if it manages PKI alongside other cryptographic systems.

### Why Is a KMPS Necessary?

- **Consistency:** Development, security, operations, and audit teams share one understanding of how keys are handled.
- **Accountability:** Clarity on who owns keys, who approves, who is allowed to use them, and who may change configurations.
- **Reduced single-person dependency:** Procedures do not live solely in the memory of whoever set up the KMS.
- **Auditing and continuous improvement:** Commitments can be checked against configurations, logs, tests, and approved exceptions.
- **Incident response:** When key compromise is suspected, the organization knows how to isolate, replace keys, re-encrypt, preserve evidence, and recover.

## 3. Defining Scope Before Writing

No single management approach fits all key types. For example, TLS keys protecting transport authentication differ from DEKs encrypting data at rest, and differ from private keys used to sign software releases. Therefore, a KMPS must state the **systems, key types, environments, and trust boundaries** it covers.

Minimum information to define:

| Attribute | What Must Be Stated? | Consequence if Omitted |
| --- | --- | --- |
| Systems/data | Which services, data classifications, dev/staging/prod environments | Test keys may be mixed up with production |
| Key types and purposes | DEK, KEK, signing, TLS, root keys; encryption, wrapping, or signing | A single key used across purposes, widening damage radius |
| Ownership | Accountable team, role, and point of contact | "Orphaned" keys with no one deciding replacement or destruction |
| Origin and storage | KMS, HSM, approved software cryptographic module; deployment regions | Unknown protection boundary or locations of key copies |
| Consuming systems | Service identities, applications, accounts, and required permissions | Overly broad decryption permissions |
| Lifecycle | Criteria for creation, activation, rotation, disabling, retention, destruction | Data becomes undecryptable or leaked keys remain usable |
| Dependencies | Backups, legacy data, other services, recovery regions | Deleting a key disrupts data recovery |
| Evidence | Logs, access policies, change requests, drill results | Inability to prove compliance |

A useful **key inventory** should include key reference ID, owner, type/purpose, data scope, consuming systems, custody location, state, creation/activation timestamps, lifetime policy, replacement schedule, legacy retention rules, recovery dependencies, and links to approval records. This inventory stores **metadata**; it must never serve as a store for plaintext secret keys.

### Trust Boundary Example

Suppose an ordering application encrypts shipping addresses in a database. Data resides in the DB, the application runs in a cluster, and the KEK resides in the KMS service. The KMPS must clearly specify the boundaries:

1. Workloads authenticate with their own identity before calling the KMS.
2. The KMS decides whether to permit wrapping/unwrapping DEKs.
3. Plaintext DEKs exist only in the memory of components authorized to encrypt/decrypt, for the duration needed; never logged or stored in the DB.
4. The DB stores only ciphertext, wrapped DEKs, and version/algorithm metadata required for decryption.
5. DB administrators do not automatically gain the ability to call KMS to decrypt.

If someone with full DB read access **also** has permission to call KMS for arbitrary decryption, the KMPS must identify this attack path and require restricting permissions by workload, data, context, and environment.

## 4. Core Sections of a KMPS

A KMPS is commonly organized into the following sections. Organizations may adjust section names, provided critical decisions are **specific enough to verify**.

| Section | Content to Cover |
| --- | --- |
| Document control | Document ID, version, owner, approver, effective date, review cycle, change process |
| Purpose and scope | Systems, data, environments, key types, applicable entities, and exceptions |
| Policy basis | Internal requirements, relevant legal/contractual obligations, applicable reference standards |
| Governance and authorization | Roles for creating, using, administering, approving, auditing; separation of duties, emergency access |
| Cryptographic design | Key purposes, approved algorithms/parameter sets, KMS/HSM solutions, key usage rules |
| Key lifecycle | Generation, provisioning, activation, storage, usage, backup, recovery, rotation, revocation, and destruction |
| Protection and distribution | Access control, transport channels, import/export, plaintext key protection, geographic regions |
| Monitoring and incident response | Logs, alerts, suspected compromise procedures, lost-key/KMS-outage response |
| Evidence and assessment | Compliance evidence, collectors, retention, periodic testing, and remediation of gaps |
| Exception approval | Rationale, risk assessment, approver, compensating controls, expiration date |

**Writing principle:** Every important statement should identify **subject + action + conditions/permissions + enforcement point + evidence**.

Example:

- Vague: "All important keys are well protected."
- Verifiable: "KEKs used for customer data in the prod environment are generated and kept in the approved KMS service; decryption permissions are granted only to registered service identities; all permission changes require an approved change ticket; key usage events and policy changes are sent to the audit system."

A KMPS **should not** include raw secret configuration values, credential paths, seeds, secrets, tokens, or key material inside the document. Reference resource IDs and secure evidence locations only.

## 5. Defining Roles and Responsibilities

Key management authorization must rely on **least privilege** and **separation of duties**. In real systems, roles may be combined or split depending on scale and risk, but the KMPS must state the choice and controls clearly.

| Role | Typical Responsibilities | Boundaries to Define |
| --- | --- | --- |
| **Data/System Owner** | Classifies data, approves key usage needs, decides data retention duration | No direct access to read keys simply by being system owner |
| **Key Custodian / KMS Administrator** | Provisions, configures, transitions key states per procedure | Does not automatically get permission to decrypt business data |
| **Security/Approver** | Approves controls, exceptions, high-risk key replacements, incident handling | Cannot unilaterally bypass audit trails |
| **Application/Workload Identity** | Calls encrypt, decrypt, sign/verify operations for intended purpose | Cannot modify policies, export keys, or delete keys |
| **Auditor/Monitor** | Reads evidence, inspects changes, detects anomalies | Read access to logs/configs does not mean key usage permission |
| **Incident Responder** | Isolates identities, disables keys, coordinates replacement and recovery | Emergency permissions must be time-bounded and reviewed post-incident |

For root keys, keys protecting large volumes of data, or high-value signing keys, **dual control** (two people participating/approving together) and **split knowledge** (no single individual holds the entire secret, when architecture requires) can be added. These two mechanisms differ: two people approving an operation does not mean key material itself is split into shares.

Emergency (**break-glass**) permissions must have activation criteria, validity windows, independent logging, notifications, and post-event review. An unmonitored full-privilege admin account cannot be treated as a safe emergency process.

## 6. Lifecycle Practice Statements

A good KMPS does not stop at "we have key rotation"; the document must describe actions and evidence at **each stage**.

| Stage | Practices to Describe | Verifiable Evidence |
| --- | --- | --- |
| **1. Request / generation** | Approve key purpose, classification, key type; generate via suitable CSPRNG or inside an approved system | Key provisioning request, algorithm config, key creation event |
| **2. Registration / provisioning** | Attach key ID, owner, environment, purpose, policy, and usage permissions | Key inventory, IAM/KMS config, ticket |
| **3. Distribution / activation** | Grant permissions to the right workload; if transferring key material, use approved protected channels/mechanisms | Permission grant logs, permission checks, handover records |
| **4. Storage** | Protect keys at rest; control exports, replicas, standby regions; manage root keys/KEKs | KMS/HSM policies, backup config, and export restrictions |
| **5. Usage** | Permit only intended operations; check identity and context; minimize plaintext key presence | KMS API logs, workload permission checks, test results |
| **6. Replacement / rotation** | Triggers for replacement by policy, risk, or incident; migrating data/apps to new key; rollback plan | Key replacement plan, key version logs, data verification results |
| **7. Suspension / revocation** | Suspected or retired keys must block new usage; assess impact on legacy data | Disable/revoke events, incident tickets, blocked-access logs |
| **8. Retention / recovery** | Identify which old keys remain needed to read data or verify signatures; protect stored copies and test recovery | Restore tests, dependency inventory, access logs |
| **9. Destruction** | Approval, dependency checks, destroying all remaining relevant copies per technical capability and retention rules | Approval records, destruction logs/events, confirmation sign-offs |

### 6.1. Key Generation and Algorithm Selection

The KMPS must require keys to be generated from a cryptographically suitable source of randomness via an organization-approved library or module. **Do not** use timestamps, sequential IDs, user passwords, or general-purpose random functions as keys.

For each key type, specify the algorithm family, permitted parameters/security strengths, intended purpose, and how transitions occur when an algorithm is deprecated. For instance:

- **Symmetric keys:** encrypt data using authenticated encryption algorithms and modes (e.g., AES-GCM with proper nonce rules); prevent nonce reuse under the same key when uniqueness is required.
- **Asymmetric keys:** distinguish key pairs for signing/verification from key pairs for key exchange or key wrapping; avoid reusing one key pair across multiple purposes.
- **Digital signing keys:** protect the private key inside an appropriate trust boundary; public keys and certificate metadata may need retention to verify legacy signatures.
- **TLS:** describe the management source for server private keys, certificates, renewal mechanisms, and access rights; do not conflate certificate renewal with rotating keys for data at rest.

Choose key lengths and algorithms according to the threat model, policies, and applicable regulations. The KMPS can cite organizational standards (e.g., NIST SP 800-57 guidance) while still specifying **actual configurations** and change control for the system.

### 6.2. Storage, Access, and Key Export Management

**KMS** provides key lifecycle management and usage policy functions. **HSM** is a dedicated device/module protecting cryptographic operations and key material beneath a defined security boundary. A KMS service may be backed by an HSM; that does not automatically imply every key and every system operation runs inside the HSM.

The KMPS should state:

1. Which key types are generated and held inside KMS/HSM, and which are imported externally; who is authorized to request operations.
2. Whether key material may be exported, under what conditions, and with what protection mechanism; who confirms and retains evidence.
3. Separation between **key resource administration**, **key usage**, and **reading encrypted data**.
4. How workloads authenticate (e.g., workload identity and short-lived credentials), scoped by environment, project, region, or encryption context.
5. How permissions are revoked when personnel change roles, workloads are compromised, or trust relationships expire.

For non-exportable keys, an overly broad "decrypt" API can still act as a **decryption oracle**: an attacker does not need the KEK bytes, only to abuse the service call permission. Hence "non-exportable" does not replace access control and monitoring.

### 6.3. Envelope Encryption: DEK and KEK

**Envelope encryption** splits responsibilities:

- **DEK (Data Encryption Key):** directly encrypts data.
- **KEK (Key Encryption Key):** wraps/protects the DEK; usually managed by KMS/HSM.
- **Wrapped DEK:** DEK encrypted/wrapped by the KEK; can be stored next to ciphertext if access control and metadata are sound.

~~~mermaid
flowchart TD
    A[Application with authorized identity] -->|Request DEK or unwrap DEK| B[KMS/HSM managing KEK]
    B -->|Check policy and perform key operation| A
    A -->|Use DEK in memory to encrypt| C[Ciphertext]
    A -->|Store wrapped DEK| D[Wrapped DEK]
    C --> E[(Data store)]
    D --> E
    E -->|Read ciphertext and wrapped DEK| A
~~~

In some models, the DEK generation API returns both the plaintext DEK and wrapped DEK to the application; in others, operations execute inside a trusted module. The KMPS must describe the **model actually used**, how plaintext DEK residence in memory is minimized, and how exposure via logs, crash dumps, telemetry, or caches is prevented.

Three commonly confused concepts:

| Operation | What Changes? | Does It Automatically Remediate All Key Compromise Risks? |
| --- | --- | --- |
| **Rotate KEK** | Creates/selects a new KEK version for subsequent key-wrapping operations | No. Old ciphertexts and old wrapped DEKs may still depend on the old KEK. |
| **Rewrap DEK** | Unwraps and rewraps the **same DEK** under the new KEK via a secure workflow | No. If the DEK itself leaked, data encrypted with that DEK remains at risk. |
| **Replace DEK and re-encrypt data** | Generates a new DEK, decrypts/re-encrypts data or replaces storage equivalently | Reduces reliance on the old DEK, yet data copies, backups, access rights, and incident evidence must still be handled. |

The KMPS must clarify how legacy data is read when rotating a KEK, whether rewrapping happens, how long old versions remain before removal, and how recoverability is verified. Never describe KEK rotation as a guarantee that all data has been re-encrypted.

### 6.4. Cryptoperiod, Rotation, and Incident-Driven Key Replacement

**Cryptoperiod** is the time span during which a key is authorized for one or more specific cryptographic functions. The duration **used for new encryption/signing** may differ from how long the key must be **retained to decrypt/verify legacy data**.

The KMPS should specify:

- Criteria for choosing lifetimes: data sensitivity, usage volume, algorithm, exposure level, retention obligations, and operational capability.
- Early replacement triggers: suspected workload compromise, privileged staff changes, secret exposure, misconfiguration, algorithm deprecation, or key management system changes.
- Replacement method: creating new key/version, granting permissions, shifting traffic, re-encrypting/rewrapping (if needed), verifying compatibility, retiring old key, revoking rights.
- Legacy key rules: permit only decrypting historical data if still needed, hold in a restricted state, block new data encryption.
- Mechanisms to detect overdue keys and record time-bounded exceptions.

**There is no single fixed rotation cycle appropriate for all key types.** For example, "replace KEK every 180 days" might be a decision in *one illustrative system's* KMPS, not a universal mandate. Rotating too frequently without testing and recovery plans can itself cause data loss.

### 6.5. Backup, Recovery, Long-Term Archival, and Destruction

**Keeping keys secret** and **recovering keys during incidents** are both vital. Evaluate the risk of losing keys: data still sits on disk yet may never be decryptable again.

The KMPS must describe recovery scenarios (region outage, accidental deletion, policy error, account lockout, KMS/HSM unavailability), copy protection methods, recovery approvers, drill steps, and how sample data is verified post-recovery. Some HSM/KMS keys **forbid exporting material**; in those cases, availability plans may rely on provider-supported redundancy, replication, or recovery workflows rather than exporting raw key bytes externally.

For digital signing keys, keeping information to **verify old signatures** differs from continuing to permit **creating new signatures**. Revoked private signing keys should no longer sign; historical verification may require public keys, certificates, certificate-status evidence, and signing timestamps.

Before destroying a key, inspect primary data, backup data, snapshots, cross-region replicas, version history, and retention obligations. **Cryptographic erasure** is grounded only when data genuinely depends on that key and no other usable key copy remains; clicking "schedule deletion" in KMS does not prove all ciphertexts, key replicas, and caches have been addressed immediately.

### 6.6. Revocation: Describe Technical Consequences

**Disable/revoke** can prevent future key usage under the key management system's policies, yet it cannot recall data already decrypted or key bytes previously copied.

A clear KMPS must distinguish:

- **Symmetric key/DEK compromise:** determine the scope of affected ciphertexts, replace the DEK, and re-encrypt data requiring protection.
- **KEK or unwrap permission compromise:** lock/revoke access permissions, review usage history and DEKs potentially unwrapped; replace KEK/rewrap and potentially replace DEKs per incident analysis.
- **Private signing key compromise:** block new signing, revoke certificates if applicable, issue replacement keys/certificates, investigate anomalous signatures; do not assume all historical signatures are valid or invalid without assessment.
- **Workload identity compromise:** revoke tokens/credentials, update policies, and lock permissions; investigate whether the attacker invoked legitimate KMS APIs during compromise.

These actions must have owners, timelines, monitoring methods, and completion verification criteria.

## 7. Auditing, Monitoring, and Exception Handling

The KMPS should mandate events to record: key creation, permission grants/revocations, policy changes, import/export where permitted, encrypt/decrypt/sign/unwrap usage to the observable extent, disable, deletion scheduling, destruction, restore, and break-glass access.

For each event class, specify **timestamp, caller identity, key resource, action, outcome, call source, and correlation ID** when available. Logs must never contain plaintext key material, sensitive plaintext, or credentials. Logs must be protected from unauthorized modification/deletion, have a retention policy, and be queryable during investigations.

Indicators to monitor may include:

- A dev workload unexpectedly calling a prod key or requesting decryption from an unusual location.
- An identity never granted permission calling decrypt/unwrap repeatedly, or sharp spikes in error counts.
- Policy changes enabling a broader admin group to use keys.
- Key export requests, scheduled deletions, or key state transitions outside approved change windows.
- Missing audit logs during intervals when the system should have emitted events.

Not every provider offers identical log types or granularity across all APIs. The KMPS must reflect **actual monitoring capabilities**, identify observability gaps, and state compensating controls such as application-layer auditing or reconciliation checks.

### Incidents: Decision Model

~~~mermaid
flowchart TD
    A[Detect suspected key compromise or permission abuse] --> B[Classify key and identify related data and systems]
    B --> C[Block access permissions or disable key per response plan]
    C --> D[Preserve evidence, analyze timeframe and impact scope]
    D --> E{Only usage permission leaked or possible key material/DEK leak?}
    E -->|Usage permission| F[Revoke identity, review API call history]
    E -->|Possible key leak| G[Replace key, rewrap or re-encrypt per scope]
    F --> H[Verify recovery and monitor for recurrence]
    G --> H
    H --> I[Update KMPS, policies, runbooks, and evidence]
~~~

During incident handling, disabling a key may prevent services from decrypting valid data. Therefore, establish sensible isolation measures, decision authority, and prior recovery testing. Never ignore the risk of already-compromised data simply to prioritize availability.

**KMPS exceptions** must be explicitly governed: which requirement is unmet, scope, business justification, risk assessment, compensating controls, approver, expiration date, and person responsible for closing the exception. An exception does not turn an unimplemented practice into a fulfilled commitment.

## 8. Example: Condensed KMPS for an Ordering Application

This is a **hypothetical learning example**, not a mandatory rule for every system. The "OrderLab" application stores encrypted shipping addresses in a database. Workloads run on cloud infrastructure and use KMS to protect the KEK; data is encrypted with DEKs.

### 8.1. Sample Practices Statement

| ID | Commitment and Specific Implementation | Accountability | Evidence |
| --- | --- | --- | --- |
| KM-01 | Every KEK in prod has a managed ID, owner, environment, purpose, and consuming system in the key inventory | Security + System Owner | Key inventory reconciled against KMS resources |
| KM-02 | Prod KEKs are managed by an approved KMS; KEK material is not exported if disallowed by system, and policy forbids export requests | KMS Administrator | Key origin/policy config and audit check results |
| KM-03 | Each data object is encrypted with a DEK per app design; DB stores only ciphertext, wrapped DEK, and necessary metadata | Development Lead | Data model review, integration tests |
| KM-04 | Only the OrderLab-prod service identity may call unwrap/decrypt for the right key scope; dev/staging use separate keys | Security + Platform | IAM/KMS policies, positive/negative access tests |
| KM-05 | Key policy modification permissions are separated from business decryption rights; permission changes require approval and post-audit | Security Approver | Change tickets, IAM/KMS logs |
| KM-06 | Plaintext DEKs are held briefly in memory only when needed, never written to DB, logs, tracing, or config | Development Lead | Code review, log tests, secret leak scanning |
| KM-07 | Rotate KEKs on an internal policy schedule or earlier on incidents; maintain legacy transition plan and decryption tests | Key Owner + Platform | Schedule/change tickets, legacy data test results |
| KM-08 | On suspected DEK leak, scope affected data and replace DEK/re-encrypt per response plan; rewrap alone is insufficient | Incident Commander | Incident records, migration logs, checksum/integrity checks |
| KM-09 | Maintain capability to read valid data during disaster recovery and conduct periodic drills on test data | SRE + Data Owner | Drill results, restore logs |
| KM-10 | Key usage and policy change events feed centralized auditing; alert on risky changes and anomalous access | SOC/Platform | Log queries, alert rules, audit reports |
| KM-11 | Request key destruction only after confirming no data/copies need decryption and obtaining approval | Data Owner + Security | Dependency list and destruction approval ticket |
| KM-12 | Review KMPS upon architecture, KMS provider, or algorithm changes or post-incident, outside regular schedule | Document Owner | Version history, review minutes |

The example can also be expressed in condensed structured form:

~~~yaml
document:
  id: KMPS-ORDERLAB-PROD
  version: 1.0
  owner: Security Engineering
  scope: "OrderLab production, shipping address data"
  approval: "Security Owner + Data Owner"
key_classes:
  - id: orderlab-dek
    purpose: "Application data encryption"
    storage: "Plaintext only in application memory when needed"
    persisted_form: "Wrapped DEK"
  - id: orderlab-kek
    purpose: "Wrap/unwrap DEKs"
    custody: "Approved KMS, governed by prod-specific policy"
access:
  use_identity: "orderlab-prod workload identity"
  administrative_changes: "Requires approval and auditing"
lifecycle:
  key_rotation: "Per policy and risk events; legacy data tested"
  incident: "Revoke permissions, assess DEK exposure, replace/re-encrypt as needed"
  destruction: "Approved after verifying all recovery dependencies"
evidence:
  - "Key inventory and KMS policy"
  - "Audit logs and change records"
  - "Access, rotation, and recovery test results"
~~~

This template illustrates implementation direction yet is **not an approved KMPS**. In real adoption, fill in concrete values: KMS system, key IDs/references, algorithms/modes, version history, approval contacts, evidence retention windows, alert thresholds, cryptoperiod numbers, test results, and runbook links. Do not let phrases like "per policy" become permanent placeholders.

### 8.2. Sample Assessment Scenario

After deployment, an administrator proposes automatically rotating the KEK monthly and concludes "all legacy data is now protected by the new key." Inspection shows the DB still holds wrapped DEKs created by the old KEK version.

Findings to include in the assessment:

1. **Rotating to a new KEK is not enough to conclude legacy data is protected by the new KEK.** Verify how the KMS stores versions, how legacy data unwraps, and whether rewrapping occurred.
2. If an **old DEK leaked**, merely rewrapping it with the new KEK does not remove decryption capability from whoever already obtained that DEK. Generating new DEKs and re-encrypting affected data may be necessary.
3. Before retiring or destroying the old KEK version, test decrypting historical data, snapshots, and backups per the recovery plan.
4. The KMPS must state approvers, transition criteria, test evidence, and completion criteria, rather than just stating "auto rotation = enabled".

## 9. Verifying Whether the KMPS Matches Reality

A straightforward verification method walks sequentially from **commitment -> enforcement point -> evidence -> testing**.

| Statement in KMPS | What to Verify Against | How to Spot Deviations |
| --- | --- | --- |
| "Only prod workloads can decrypt" | KMS/IAM policies, real identities | Try calling with a staging workload or operator account |
| "Keys are non-exportable" | Key attributes, APIs, and export/backup rights | Inspect key creation/import policies and mechanisms |
| "Separation of duties exists" | Role matrix, effective permissions, IAM changes | Look for an identity that can both edit policies and decrypt/hide logs |
| "Safe key rotation" | Key versions, legacy data, backups, runbooks | Rehearse key replacement and decrypt pre/post datasets |
| "Recoverable" | Redundancy, restore permissions, DR scenarios | Test data restore under constrained permissions |
| "Full audit logging" | Audit config, log pipeline, alert rules | Trigger test events and verify all required fields |
| "Compliant key destruction" | Data dependencies, retention, deletion schedule, approval | Confirm no objects still require decryption with that key |

A practical review cycle includes:

1. **Sample keys and workloads:** pick high-risk keys, newly created keys, keys nearing expiration, and retired keys.
2. **Compare statements with current config:** permissions, key types, states, storage regions, logging status, alerts.
3. **Run negative tests:** unauthorized users cannot decrypt; workloads from other environments cannot cross-use keys; disabled keys cannot be used as designed.
4. **Conduct controlled drills:** replace keys, restore from backup, and process deletion requests; check impact on surviving data.
5. **Document findings:** gaps, risk levels, owners, remediation deadlines, exceptions, and KMPS updates required.

Auditing should not merely verify whether a KMPS file exists; what matters is **how accurately the statements match the actual implementation**.

## 10. Common Mistakes When Authoring or Operating a KMPS

| Mistake | Why Dangerous? | How to Fix |
| --- | --- | --- |
| Copying a policy verbatim as a KMPS | States requirements only, without describing implementation | Add enforcement systems, roles, conditions, and evidence |
| Writing "all keys live in HSM" while apps process plaintext DEKs | Hides where keys can actually leak | Diagram data flows and state each key's protection boundary |
| Checking only that automatic rotation is enabled | Misses legacy data, wrapped DEKs, backups, and leaked keys | Specify rewrap, re-encrypt, and recovery testing |
| Granting admin accounts both decrypt and policy-edit rights | Breaks separation of duties, raises abuse risk | Separate roles, restrict call conditions, and monitor |
| Not defining who owns each key | No one is accountable for replacement, recovery, or destruction | Use an inventory binding owners and lifecycles |
| Writing plaintext keys, tokens, or secrets into logs/docs | Turns evidence into a leak source | Store only metadata and safe references |
| Deleting keys because "there's no more traffic" | Legacy data, snapshots, or backups may become undecryptable | Check all dependencies before destruction |
| Failing to track exceptions | Non-compliant practices linger indefinitely | Record risk, expiration, compensating controls, and owner |
| Updating architecture without updating the KMPS | Commitments diverge from the real system | Make KMPS review part of architecture change workflows |

## 11. Self-Check Exercises

**Scenario A.** An organization's KMP requires "no single person may unilaterally export the root key." The KMPS states "we enforce dual control," yet the HSM still lets an admin account export key material in one single operation. Does it meet the requirement?

**Hint:** No. You must specify the mechanism enforcing dual control/split knowledge if applicable, verify effective permissions, approval workflow, and operation evidence. A written assertion does not replace technical controls.

**Scenario B.** A service's credential with permission to call KMS decrypt APIs is leaked. The KEK is marked non-exportable. Can we conclude data is safe?

**Hint:** No. Attackers can invoke the decryption API even without exporting the KEK. Revoke the credential, check logs and accessed data, review permissions, evaluate DEK/KEK replacement, and update the KMPS.

**Scenario C.** After disabling a private signing key, the system still needs to verify signatures on records issued last year. Must new signing permission be restored?

**Hint:** No. Separate new-signing rights from historical signature verification; retain public keys and related evidence per verification policy.

**Scenario D.** Operations has logs for key creation and deletion, but no logs for decrypt calls. The KMPS states "every key usage is logged." What is the assessment finding?

**Hint:** There is a discrepancy between the statement and observability. Check current KMS audit capabilities; update configuration, add application-layer auditing if needed, and correct the KMPS accurately.

## 12. Takeaways When Applying

**A KMPS turns key management policy into verifiable implementation statements.** A useful KMPS must answer: **which keys**, **for what purpose**, **who may operate**, **where keys reside**, **how they are protected and changed**, **what happens if lost or compromised**, and **what evidence confirms all of this**.

In particular, keep three overarching principles in mind:

1. **Key protection is more than hiding key bytes:** KMS calling rights, logs, workload identities, backups, and emergency procedures are also part of the security boundary.
2. **Lifecycle stages are interconnected:** rotating a KEK, rewrapping a DEK, replacing a DEK, revoking permissions, re-encrypting, and destroying a key are distinct operations with distinct consequences.
3. **Every claim must be verifiable:** the KMPS must reflect operational reality, be updated when systems change, and carry owners alongside evidence.

### Reference Documents for Deeper Study

- **NIST SP 800-57 Part 1:** general guidance on cryptographic key management, key types, cryptoperiods, and key lifecycles.
- **NIST SP 800-57 Part 2:** organizational key management practices, including relationships between policy, practice statements, and governance responsibilities.
- **NIST SP 800-130:** framework for designing cryptographic key management systems, helpful for defining system functions and boundaries.
- **RFC 3647:** framework for Certificate Policies and Certification Practice Statements in PKI, helpful for distinguishing a CPS from a KMPS.

Reference documents provide a mental framework; any applied KMPS must be reconciled against organizational policies, compliance requirements, and the actual capabilities of the managed systems.
