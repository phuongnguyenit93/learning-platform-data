# Key custodian — Safeguarding and operating cryptographic keys

## 1. Who is a key custodian and why is this role important?

A **key custodian** is an individual, team, or organizational function **entrusted with safeguarding, technically administering, and maintaining controls over cryptographic key material** within an authorized scope. Key custodians typically operate or administer systems that store and use keys, such as **KMS (Key Management Service)**, **HSM (Hardware Security Module)**, keystores, secret managers, hardware devices, and procedures for key backup, rotation, recovery, or destruction.

For example, an enterprise has a `billing-invoice-signer` service that uses a private key to sign invoices. The **key owner** in the billing domain decides that the key is used only to sign production invoices, defines its cryptoperiod, and sets revocation criteria. The **key custodian** in the key management team ensures the private key is generated inside an appropriate HSM, assigned the proper identifier, granted least-privilege access to the approved workload, monitored for state, and rotated per procedure. The **key user** is the signing service authorized to call the `Sign` API after invoice content is approved.

A common misconception: **A key custodian is not the business owner of the key, does not inherently have permission to view plaintext private keys, and is not inherently authorized to sign or decrypt arbitrary data.**

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this role spans the key lifecycle **from generation, provisioning, storage, usage, and rotation through revocation and destruction**, connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

> **Core principle:** **Custodianship is the responsibility to protect and operate keys under approved policy, not unlimited authority to use every secret.** An organization must separate **who decides the purpose**, **who operates the safeguards**, **who performs cryptographic operations**, and **who performs independent verification**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **key custodian**, **key owner**, **key user**, **security reviewer**, and **auditor**.
2. Design permission boundaries with KMS/HSM, key inventory governance, and lifecycle management.
3. Explain how custodians participate in key generation, storage, provisioning, backup, rotation, suspension, and destruction.
4. Understand the enforcement of **separation of duties**, dual control, key ceremonies, and auditing where required.
5. Apply the responsibility model to **DEK/KEK**, digital signing keys, HMAC keys, private agreement keys, and recovery keys.

## 2. Distinguishing key custodian from related roles

Actual job titles vary: *key administrator*, *HSM operator*, *cryptographic officer*, *key manager*, or an operations team. Avoid equating all of these titles automatically, because granular permissions depend on policy and product capabilities.

| Role | Questions they are responsible for | Example decisions/actions |
| --- | --- | --- |
| **Key owner** | **Why** does the key exist, what data does it protect, and what risk is accepted? | Approve purpose, cryptoperiod, scope, rotation, and recovery authorization |
| **Key custodian** | How is the key **generated, safeguarded, provisioned, maintained, and destroyed** per approval? | Configure key policies, create resources in HSM/KMS, run backups, execute rotation |
| **Key user / cryptographic operator** | Who uses the key to perform **business cryptographic operations**? | Workloads authorized to call `Encrypt`, `Sign`, `GenerateMac`, `Unwrap` within scope |
| **Application owner** | Does the app use the right key/version/protocol and handle results properly? | Design signing flows, AAD, nonces, caching, rollover, and error handling |
| **Security reviewer / approver** | Do the design and exceptions meet security requirements? | Evaluate algorithms, IAM, separation of duties, incidents, and policies |
| **Auditor** | Is there evidence that decisions and actual operations comply with policy? | Reconcile key inventory, audit logs, approvals, and rotation records |
| **Incident responder** | What must be isolated, how, and how fast upon suspected compromise? | Suspend keys, revoke grants, assess exposed data, require key replacement |
| **Cloud/HSM provider** | Which technical features and guarantees does the infrastructure provide? | Operate modules, key generation APIs, material protection within service scope |

**A key owner may also act as custodian in a small organization**, but when risk is high, role separation or **compensating controls** should be evaluated. Even if both roles sit in the same department, **approval and execution should have independent evidence commensurate with risk**.

### Example of a decision boundary

If a system owner requests `Decrypt` permission for a customer support service:

- The **key owner** determines whether reading the data is permitted by business rules, along with scope and conditions.
- The **security reviewer** assesses risk and requires MFA, tenant restrictions, monitoring, or additional approvals.
- The **key custodian** configures the IAM/key policy to match the decision, tests out-of-scope denial, and stores evidence.
- The **application** is responsible for not automatically decrypting data solely because the KMS API allows it.
- The **auditor** checks alignment between decisions and actual key usage events.

Never let a custodian grant permissions to themselves and call `Decrypt` to "inspect data" without authorization and approval.

## 3. RACI and separation of duties in key management

**RACI** is a way to assign responsibilities: **Responsible** executes the work, **Accountable** owns the final decision, **Consulted** provides input beforehand, and **Informed** is notified of outcomes.

The following table is a **reference model**, not a mandatory standard for every company:

| Activity | Key owner | Key custodian | Key user / App owner | Security reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| Define purpose/data scope | **A** | C | **R/C** | C | I |
| Select algorithm and cryptoperiod | **A** | **R/C** | C | **C/R** | I |
| Generate/create key resource | A | **R** | I | C | I |
| Configure key policy and IAM | **A** | **R** | C | C | I |
| Use key for production signing/encryption | A for policy | I | **R** | C when needed | I |
| Approve rotation | **A** | **R** to implement | C | C | I |
| Execute emergency suspend | I/A per runbook | **R** | R to isolate app | **A/R** for response | I |
| Approve post-incident resume | **A** | R to apply | C | **C/A** per procedure | I |
| Backup/restore key material | A per policy | **R** | C | C | I |
| Approve key destruction | **A** | R to execute | C confirm deps | C | I |
| Review logs and compliance | I | C | C | C | **R** |

Do not treat a RACI cell as an **IAM permission**. Someone responsible for **oversight** does not automatically gain access to raw key material, and someone **Responsible for rotation** cannot unilaterally approve permanent destruction.

### What does separation of duties protect against?

It reduces the ability of one person or account to execute the entire chain:

~~~text
Self-create key -> Self-modify key policy -> Self-grant Decrypt/Sign
-> Self-use secret -> Self-delete or alter audit logs
~~~

An appropriately designed **separation of duties** makes undetected privilege abuse harder and enables post-incident decision review.

Understand its limitations, however: two distinct login accounts **are not two independent controls** if both credentials are controlled by the same administrator. Dual control is meaningful only when **identities, authenticators, permissions, and approval workflows are genuinely independent**.

## 4. Custodian responsibilities across key lifecycle phases

~~~mermaid
flowchart TD
    A[Key owner approves purpose and policy] --> B[Custodian creates/receives key material]
    B --> C[Register inventory and protect in KMS/HSM]
    C --> D[Pre-activation: check IAM, policy, usage readiness]
    D --> E[Active: monitor and support operations]
    E --> F{Risk or due?}
    F -->|Planned rotation| G[Create v2 and controlled cutover]
    F -->|Suspected compromise| H[Suspend/isolate and respond]
    G --> I[Deactivated: handle legacy data/signatures]
    H --> J[Replace key or resume per assessment]
    J --> I
    I --> K{Dependencies and retention ended?}
    K -->|No| L[Maintain minimal legacy access and review]
    L --> K
    K -->|Yes| M[Approve and certify destruction]
~~~

Names such as **Pre-activation, Active, Suspended, Deactivated, Compromised, and Destroyed** are **logical** states. Not every KMS supports each of these names as a resource state; custodians must map them to enforced permissions and operations according to **provider semantics**.

| Phase | Key custodian responsibilities | Evidence to retain |
| --- | --- | --- |
| **Create/Import** | Verify algorithm, randomness source, creation location, export controls | Key ID/version, request, provenance, HSM/KMS event |
| **Pre-activation** | Block production usage before approval; verify IAM and metadata | Negative test, policy version, activation approval |
| **Active** | Maintain least privilege, state, backup/DR, logging, and monitoring | Key usage audits, periodic reviews, owner |
| **Rotation** | Create v2, prepare clients, cutover, migration, and retirement | Key version, rewrap/re-encrypt progress, test results |
| **Suspended** | Apply isolation controls, verify actual blocking | Incident ID, grant changes, denial evidence |
| **Deactivated** | Stop new use, retain authorized legacy operations if required | Dependency inventory, data restore/verify evidence |
| **Compromised** | Coordinate investigation, replace keys, revoke permissions and trust | Timeline, impact scope, response actions |
| **Destroyed** | Destroy per procedure, check backups/replicas | Approval, provider evidence, destruction record |

### Do not equate KMS state with business state

A key marked `Enabled` in KMS may still **not be active for business use** because the key owner has not approved activation. A `Deactivated` key may still be needed to `Decrypt` legacy data; if the custodian disables the entire resource, the application may lose access.

The custodian's job is to **enforce granular policy**, not merely toggle a resource switch based on state names.

## 5. Key generation: custodians are accountable for source quality

Secure keys must be **generated using an appropriate entropy source and cryptographic mechanism**. Custodians are responsible for operating, selecting the environment, and verifying evidence of this process per the approved design.

### Pre-creation checks

1. **Key type / algorithm:** Do AES-256, RSA, EC P-256, X25519, HMAC key, KEK, or DEK match the purpose and product capabilities?
2. **Randomness source:** Approved HSM/KMS CSPRNG/DRBG or provider; never use timestamps, fixed seeds, simulated PRNGs, or predictable data to generate secrets.
3. **Generation location:** Generate **inside HSM/KMS** when private key export must be restricted; if importing key material, assess **provenance** and protection during transit.
4. **Key usage:** Enable only `Sign`, `Decrypt`, `Wrap`, `DeriveKey`, etc., matching function and policy.
5. **Export policy:** Non-exportable where supported and aligned with objectives; never export keys for convenience.
6. **Identification:** Key ID/version, owner, environment, purpose, cryptoperiod, and dependency inventory.
7. **Testing:** Verify configuration and provider features without exporting the private key to a file to "prove the key exists."

### Key ceremonies and multiple witnesses

In high-assurance environments such as CA signing, HSM master/root keys, or special key recovery, organizations may conduct a **key ceremony**: an operational session following a pre-approved script with independent roles, logs/evidence, and failure-handling rules.

**Dual control**, **split knowledge**, and **M-of-N/threshold** are related but **not synonymous**:

- **Dual control:** A sensitive operation requires participation or approval from at least two authorized parties.
- **Split knowledge:** No single individual holds enough secret information to reconstruct the entire key under a procedure designed for this method.
- **M-of-N/threshold:** Requires a minimum number out of a total set of members/shares or tokens to execute an action under a specific mechanism.
- **Audit witness:** A witness/auditor observes and records event evidence without necessarily holding a key share.

**Not every KMS/cloud HSM supports key shares or M-of-N thresholds in the same way.** Never manually slice an AES key's bytes into segments and claim split knowledge; use an evaluated mechanism and corresponding governance procedure.

## 6. Storage, material protection, and permission separation in KMS/HSM

### 6.1. Why safeguarding keys does not mean reading keys

With a **non-exportable private signing key**, a custodian can configure state, IAM, and certificates without **ever possessing the plaintext private key**. Similarly, for a KEK managed in KMS, applications can use authorized APIs without receiving the raw KEK.

This separation reduces leakage risk from admin workstations, support tickets, logs, or unmanaged backups.

### 6.2. Permission groups that typically require separation

| Permission group | Example operations | Who typically needs it |
| --- | --- | --- |
| **Key administration** | Create, update policy, enable/disable, schedule deletion | Authorized custodian |
| **Key usage** | Encrypt, Decrypt, Sign, GenerateMac, DeriveKey | Purpose-specific workload/key user |
| **Grant management** | Create/revoke grants for principals | Policy-constrained admin |
| **Key export/import** | Import material or export when product permits | Special tightly controlled procedures only |
| **Recovery/backup** | Backup, restore, replicate via supported mechanisms | Dedicated custodian/recovery role |
| **Approval** | Approve purpose changes, rotation, sensitive permission grants | Key owner or independent approver |
| **Audit review** | Read logs, inspect anomalous usage | Auditor/security reviewer |

**Indirect permission trap:** An admin might lack direct `Decrypt` permission yet hold permission to **modify policies/grants** to grant themselves `Decrypt`. Therefore, **self-escalation paths** must be controlled, not just the role's current action list.

### 6.3. Protecting configurations and secrets

Custodians must ensure:

- Key policies, IAM roles, HSM partitions, and trust settings follow **least privilege**.
- Administrative access requires MFA/strong authenticators and temporary privileges where appropriate.
- Key administration follows **change control**, review, and versioned history.
- Raw private keys, HMAC secrets, DEKs/KEKs, and RNG seeds never appear in wikis, code repositories, logs, tickets, CI output, or chat.
- Metadata such as key ID, owner, purpose, algorithm, and policy reference are kept separate from secret material.
- Key export or backup copying occurs only if policy and product permit, with restricted transport paths, access controls, and auditing.

### KMS is not a substitute for application design

If a custodian configures KMS to block `Encrypt` while the application still caches a plaintext DEK, encryption/decryption operations may continue **without calling KMS**. Conversely, a non-exportable key stops private key extraction, yet a workload with `Sign` permission can still sign unauthorized content if business approval checks are missing.

Therefore, custodians must coordinate with application owners to understand **actual usage paths**, especially caches, sessions, queued jobs, and dependent consumers.

## 7. Key inventory and metadata managed by custodians

A **key inventory** is a critical operational tool to know which keys the organization holds, where they live, who uses them, and what depends on them. Custodians are typically responsible for keeping **technical metadata accurate**, while **purpose and risk acceptance** remain within the key owner's approval authority.

### Sample record

~~~yaml
keyId: "billing-invoice-signing-v2"
keyVersion: "v2"
purpose: "INVOICE_SIGNATURE"
environment: "production"
tenantScope: "billing"
algorithm: "ECDSA-P256-SHA256"
keyMaterialLocation: "HSM key handle / provider resource ID"
exportPolicy: "NON_EXPORTABLE"
lifecycleState: "ACTIVE"
createdAtUtc: "2030-01-02T08:00:00Z"
activatedAtUtc: "2030-01-10T00:00:00Z"
newUseUntilUtc: "2031-01-10T00:00:00Z"
owner: "billing-key-owner"
custodian: "platform-key-management"
approvedWorkload: "billing-invoice-signer"
approvedOperations:
  - "Sign"
keyPolicyVersion: "hsm-policy-v4"
certificateReference: "cert-record-id"
rotationPlanReference: "rotation-record-id"
recoveryPolicyReference: "approved-recovery-policy"
lastReviewReference: "security-review-id"
auditCorrelationReference: "key-create-event-id"
~~~

This record is a **structural example only**, not runnable cloud KMS YAML. **Never store private keys or raw symmetric keys** in the inventory.

### Field groups and their significance

| Group | Suggested information | Why the custodian needs it |
| --- | --- | --- |
| **Identity** | Key ID/version, provider resource ID, alias history | Avoid acting on the wrong version |
| **Purpose** | Purpose, data domain, tenant, environment | Prevent out-of-scope key usage |
| **Cryptography** | Algorithm, key type, key usage, export policy | Ensure functional correctness |
| **Governance** | Owner, custodian, approval, IAM/key policy | Know who decides and who executes |
| **Lifecycle** | State, cryptoperiod, rotation, destruction eligibility | Avoid overdue use or premature deletion |
| **Dependencies** | Wrapped DEK versions, ciphertexts, clients/certs/trust, backups | Preserve decryption/verification capability |
| **Audit** | Created by, policy changes, last review, audit references | Reconcile reality against approvals |

A key **lacking an owner or purpose** should not be treated as fully valid simply because KMS reports `Enabled`. The custodian must flag the key for remediation and require owner confirmation.

## 8. Key provisioning and distribution: delivering to the right target

**Distribution** responsibility does not simply mean sending a key file to whoever needs it. In modern environments, many approaches **do not require distributing raw key material**.

### 8.1. For public keys and certificates

Public verification keys are typically published via JWKS, PKI, or a designed trust channel. Custodians may execute certificate/metadata distribution per approval; recipients must still **verify the trusted source, key ID, hostname/identity, and policy**.

### 8.2. For symmetric keys/DEKs/KEKs

Prefer granting **permission to call KMS/HSM APIs** over distributing plaintext keys. If a DEK must enter application memory for AES-GCM, the design must minimize plaintext lifetime, enforce least privilege, govern caching, prevent logging, and prepare clearing/revocation according to risk goals.

### 8.3. For HMAC secrets shared with partners

Some protocols require both sender and receiver to hold **the same HMAC key**. In that case, the custodian needs a protected secret distribution channel, versioning, partner scoping, and receipt verification per policy. Never send secrets over unmonitored email/chat and "delete the message" as if that made it safe.

### 8.4. For ECDH/X25519

**Private agreement keys must not be sent to partners** in standard ECDH; parties exchange **authenticated public keys** to compute a shared secret. Custodians manage static agreement keys per policy and coordinate with application owners on **peer authentication, curves, key usage, and cryptoperiod**.

**Ephemeral ECDHE keys** are usually generated by the protocol per handshake and are short-lived; custodians may oversee **configuration and providers**, rather than manually approving each session's private key.

## 9. Operating key usage: a key custodian is not a key user

A sound architecture can include three control gates:

~~~mermaid
flowchart TD
    U[Workload requests key usage] --> B[Business approval and data scope]
    B --> P[Application gate: purpose, tenant, state, key version]
    P -->|Fail| D[Deny and audit]
    P -->|Pass| K[KMS/HSM: principal, operation, policy, key state]
    K -->|Fail| D
    K -->|Pass| C[Cryptographic operation]
    C --> L[Audit by key ID, caller, operation, result]
    D --> L
    O[Key owner approves purpose] --> P
    S[Key custodian governs policy/rotation] --> K
    A[Auditor reads evidence] --> L
~~~

The **custodian** ensures provider/IAM layers and key state are enforced; the **application owner/key user** ensures business input semantics and protocol compliance.

For example, an HSM does not inherently know whether a document submitted to `Sign` is an approved final invoice. A key custodian **should not be granted permission to sign arbitrary digests to "test on behalf of the app."** Testing can be done with sample data or specially approved workflows.

### Protection rules during key usage

- Workloads have permissions only on **the exact key ID/version**, environment, and tenant required.
- Never silently fall back to an old or test key when a call is denied.
- Never print secrets into logs, metric labels, exceptions, heap dumps, or artifacts.
- Restrict write access to metadata/state sources; callers must not declare a key `ACTIVE` themselves.
- Upon a suspend decision, handle grants, caches, sessions, and in-flight requests.
- Log sufficient audit details to trace operations without recording raw plaintext or private material.

## 10. Custodian's role in DEK/KEK rotation

### 10.1. Envelope encryption has two key tiers

In **envelope encryption**, a **random DEK** encrypts data (commonly via AES-GCM), while a **KEK** protects the DEK via wrap/unwrap or an appropriate KMS mechanism. Custodians are responsible for helping systems keep these two roles clearly separated.

~~~mermaid
flowchart LR
    Plain[Plaintext invoice] --> Enc[AES-GCM using random DEK]
    DEK[DEK] --> Enc
    Enc --> Stored[(Ciphertext + nonce + tag + key version)]
    DEK --> Wrap[Wrap DEK]
    KEK[KEK in KMS/HSM] --> Wrap
    Wrap --> Stored
    Stored --> Read[Reader: fetch wrapped DEK of matching version]
    Read --> Unwrap[Unwrap via KMS/HSM per policy]
    KEK --> Unwrap
    Unwrap --> Dec[AEAD Decrypt and verify tag]
~~~

### 10.2. When rotating a KEK

A custodian can:

1. Generate `KEK-v2` in KMS/HSM and configure its policy and owner.
2. Ensure `KEK-v2` is not used in production before approval/cutover.
3. Coordinate deploying **readers that support the new key version** before writers switch to v2.
4. Enable **new Wrap operations with v2** and stop new Wraps with v1 per policy.
5. Execute/monitor **DEK rewrap** or provider-supported migration mechanisms.
6. Reconcile wrapped DEKs, backups, and archives still dependent on v1 before retirement/destruction.

**Rewrap** can preserve the existing DEK and ciphertext. However, if **the DEK has been exposed**, wrapping that same DEK under a different KEK **does not restore confidentiality** of historical data.

### 10.3. When rotating a DEK

When replacing a **DEK that directly encrypts data**, existing ciphertexts may need to be **re-encrypted** with updated nonces, AAD, tags, and key IDs. Under AES-GCM, **nonces must never repeat under the same key**.

The custodian is accountable for **key and permission protection**; the application/data owner is accountable for data migration correctness and content verification.

### 10.4. KMS automatic rotation policies

Some KMS services can automatically rotate **backing key material** inside a logical key resource, but this **does not automatically re-encrypt all ciphertexts in a database**, nor does it automatically replace external private signing keys or partner keys.

Custodians must clearly understand the distinction between **logical resource**, **material version**, **application key version**, and **alias** in their specific product.

## 11. Signing keys, PKI, HMAC, and agreement keys: distinct responsibilities

### 11.1. Private signing keys

For ECDSA/RSA-PSS/Ed25519 keys signing invoices or artifacts:

- Generate key pairs from a secure source, ideally within the required protection boundary.
- Restrict private key export permissions and limit `Sign` to authorized workloads.
- Distribute public keys/certificates; verify purpose, chain, and key usage per policy.
- Track cryptoperiod, certificates, timestamps, and plans for **retaining verification data for old signatures**.
- Upon suspected compromise, isolate permissions and assess issued signatures and potential forgery.

**Public-key verification** generally does not require the retired private signing key; therefore, do not delete old certificates simply because the signing key was rotated.

### 11.2. HMAC keys

HMAC uses **the same secret** for tag generation and verification. When rotating a webhook key, the custodian must coordinate delivering the new secret to sender/receiver, key versioning, grace periods, and retry handling. Unlike digital signature verification, **HMAC verification still requires the secret**.

A partner holding a compromised HMAC key can forge MACs within the scope of that secret; merely stopping new MAC generation with the old key **does not prevent receivers from still accepting it**.

### 11.3. Private ECDH/X25519 keys

Custodians oversee static agreement keys, `DeriveKey` permissions, curves, and authenticated public key distribution. **Plain ECDH does not inherently prevent man-in-the-middle attacks**; peer authentication and transcript binding belong to the protocol/application.

For ephemeral ECDHE keys, governance focuses on **protocol configuration, RNG, provider, testing, and response**, rather than storing per-handshake private scalars in long-term inventory.

### 11.4. Recovery and password-derived keys

If a KEK is derived from a password, **resetting a login password does not automatically recover the old KEK**. The custodian must coordinate with the data owner on recovery wraps or an independent recovery path per policy, rather than creating an uncontrolled "master password."

Recovery and backup keys are highly sensitive: `Unwrap` permissions may require MFA, independent approval, narrow scope, and clear auditing.

## 12. Backup, restore, and disaster recovery under custodian responsibility

**Keys can be lost even while data remains.** If a KEK is destroyed and dependent wrapped DEKs have no unwrapping path, encrypted data can become unrecoverable. Conversely, poorly protected backups can create uncontrolled copies of key material.

### Questions to answer before backing up

1. **Is the key exportable?** An HSM/KMS may only allow backup/replication via proprietary mechanisms; not every non-exportable key can be downloaded as a file.
2. **What is backed up?** Key material, key handles, wrapped keys, metadata, certificates, IAM/policies, grants, or product-specific recovery media?
3. **Who holds and opens backups?** Are dual control, key shares, or recovery officers required per risk level?
4. **Where is it restored?** Same HSM cluster, same account/region, or a different DR device; what are trust conditions and key usage rules?
5. **How is restore proven?** Test in an authorized environment using sample data and appropriate operations without exporting plaintext keys.
6. **Retention and destruction:** When deleting a primary key, do backups/replicas still retain material or dependent wrapped DEKs?

### Recovery is not a default permission for every custodian

Do not grant `Decrypt` or `Unwrap` to an operator simply because they run backups. If the organization requires **break-glass**, the procedure should use a dedicated identity, strong authentication, approval, limits on duration, data, and operation count, and independent auditing.

### Restoring can alter the trust context

Restoring key material to a DR environment requires reviewing **identities, tenants, IAM, policies, providers, certificates, and copies**. Just because a key uses AES-256 does not mean a backup can be safely restored anywhere AES is available.

## 13. Suspension, compromise, and destruction: incident response duties

A key custodian must know how to **suspend without permanently destroying**, and when to escalate a situation to **compromise response**.

### 13.1. Suspend and disable

When risk indicators appear, the custodian may run `DisableKey`, modify grants/IAM, or block operations per KMS/HSM mechanisms—**strictly within authorized scope**. Afterward, they must:

- Verify blocking effectiveness using safe negative tests.
- Check whether **plaintext DEKs remain in caches** or issued session/traffic keys persist.
- Assess availability impact: disabling a KEK can render thousands of records unable to unwrap.
- Distinguish blocking **new `Sign`** from preserving **historical signature `Verify`** via public keys.

### 13.2. If key material is compromised

**Merely changing state to `Suspended` does not make stolen copies of a key disappear.** The organization must:

1. Isolate access paths and affected identities.
2. Determine whether the adversary obtained raw keys, KMS credentials, ciphertexts, wrapped DEKs, or signed outputs.
3. Generate new key material from a trusted source as needed; never reuse a compromised key.
4. Review historical data/signatures/tokens/sessions dependent on the key.
5. Rewrap or re-encrypt as appropriate—**if the DEK is exposed, rewrapping alone is insufficient**.
6. Revoke certificates, grants, JWKS trust, or replace partner secrets as applicable.
7. Preserve evidence, notify the key owner/security/partners, and act per organizational requirements.

### 13.3. Destroy is a sensitive operation

Key destruction must rely on **key owner approval, cleared dependencies, retention, backups, and recoverability checks**. Custodians should not use DeleteKey to "quickly resolve" an incident while data remains that cannot be opened with another key.

Verify provider semantics for **pending deletion**, **scheduled deletion**, **permanent destruction**, and recoverability. A deleted alias or a `Disabled` resource does not mean key material has been destroyed.

## 14. Key ceremony procedures and dual control for high risk

In environments involving HSM root keys, CA private signing keys, or special recovery secrets, the custodian may serve as **lead operator** of a key ceremony without holding exclusive knowledge of the secret.

### Example preparation flow

~~~mermaid
sequenceDiagram
    participant Owner as Key owner
    participant Sec as Security reviewer
    participant Cust as Key custodian
    participant HSM as HSM/KMS
    participant Audit as Witness / Auditor
    Owner->>Sec: Approve purpose and key ceremony plan
    Sec-->>Cust: Algorithm, role, environment, and control criteria
    Cust->>Audit: Notify schedule, participants, checklist
    Audit-->>Cust: Confirm entry controls
    Cust->>HSM: Generate key per approved mechanism
    HSM-->>Cust: Key handle/public metadata, no secret export
    Cust->>HSM: Apply policy and usage restrictions
    Audit->>Audit: Record verification log, serial/time/approval
    Cust->>Owner: Report key ID, outcome, and evidence
    Owner-->>Cust: Authorize activation in separate workflow
~~~

### What must be proven

- **Participants:** identities, permissions, roles, and independence.
- **Environment:** HSM/firmware/provider, policy, and verified configuration state.
- **Operations:** key type, parameters, key ID, purpose, export restrictions, key usage.
- **Evidence:** minutes, test evidence, reference IDs, and integrity-protected audits.
- **Exceptions/failures:** who can halt, rollback, handling of partially created keys, and notifications.

Never write private key values or key shares into unprotected minutes. Do not assume screen recordings displaying secrets are good evidence; they can create additional leakage risk.

## 15. Audit: what must a custodian prove?

**Having operational responsibility** does not mean exposing secrets in audit logs. Useful audits should record **decisions, identities, key metadata, and outcomes** at an investigative level without disclosing key material.

### Illustrative event sample

~~~yaml
eventType: "KEY_ROTATION_APPLIED"
keyId: "billing-kek-v3"
keyVersion: "v3"
purpose: "DEK_KEY_WRAPPING"
environment: "production"
requestedBy: "billing-data-owner"
approvedBy: "security-approver"
executedBy: "kms-custodian-a"
sourceState: "PRE_ACTIVATION"
targetState: "ACTIVE"
effectiveAtUtc: "2030-03-01T00:00:00Z"
changeTicketRef: "change-record-id"
policyRevision: "kms-policy-r12"
providerResult: "SUCCESS"
negativeTestRef: "deny-test-id"
dependentKeyMigrationRef: "rewrap-progress-id"
correlationId: "request-id"
~~~

This sample **is not a standard API schema**; fields must match real provider events and identity/approval systems.

### Events that must be audited

| Event | Purpose |
| --- | --- |
| `KEY_CREATED` / `KEY_IMPORTED` | Know creation origin and configuration |
| `POLICY_CHANGED` / `GRANT_CHANGED` | Detect permission modifications and escalation paths |
| `KEY_ACTIVATED` / `KEY_SUSPENDED` | Trace usability state changes |
| `KEY_ROTATED` / `ALIAS_CHANGED` | Distinguish material change from routing change |
| `SIGN` / `DECRYPT` / `UNWRAP` | Detect anomalous usage within provider support |
| `BREAK_GLASS_GRANTED` | Control special recovery privileges |
| `BACKUP_CREATED` / `RESTORE_TESTED` | Reconcile DR readiness |
| `KEY_DELETION_SCHEDULED` / `KEY_DESTROYED` | Prove destruction prerequisites and execution |

### Metrics to help detect risk

- Count of active keys **missing owner/custodian/purpose**.
- Count of grants exceeding approved permissions or allowing self-escalation.
- Count of keys due for rotation or past cryptoperiod still used to create new data.
- Anomalous `Sign`, `Decrypt`, `Unwrap` counts by key ID, workload, region, or tenant.
- Count of `Suspended` keys still recording successful operations after block time.
- Count of wrapped DEKs/backups/certificates still depending on keys scheduled for destruction.
- Restore/negative test pass rate and time since last review.

**Never treat the absence of KMS API calls as proof of no dependencies**: DEKs may still sit in caches or backups, and historical signatures still require public keys/certificates for verification.

## 16. Java 11+ example: separating custodian and key user permissions

The following example simulates a **policy gate** over metadata: the custodian is permitted to **execute rotation with independent key owner approval**, while the **signing workload** may only use an `ACTIVE` key with purpose `INVOICE_SIGNATURE`. The custodian **does not automatically have `Sign` permission**, and the key user **cannot administer the key**.

This illustrates separation of duties logic only; it **does not generate real keys or call KMS/HSM**. Production requires real IAM/approvals and must never trust objects constructed by clients.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class KeyCustodianSeparationDemo {
    enum Role {
        KEY_OWNER,
        KEY_CUSTODIAN,
        KEY_USER,
        AUDITOR
    }

    enum KeyState {
        PRE_ACTIVATION,
        ACTIVE,
        SUSPENDED,
        DEACTIVATED,
        COMPROMISED,
        DESTROYED
    }

    enum Action {
        ROTATE,
        SIGN
    }

    static final class Actor {
        final String identity;
        final Role role;

        Actor(String identity, Role role) {
            this.identity = Objects.requireNonNull(identity);
            this.role = Objects.requireNonNull(role);
        }
    }

    static final class KeyRecord {
        final String keyId;
        final String purpose;
        final String approvedSigner;
        final KeyState state;
        final Instant newUseUntil;

        KeyRecord(String keyId, String purpose, String approvedSigner,
                  KeyState state, Instant newUseUntil) {
            this.keyId = Objects.requireNonNull(keyId);
            this.purpose = Objects.requireNonNull(purpose);
            this.approvedSigner = Objects.requireNonNull(approvedSigner);
            this.state = Objects.requireNonNull(state);
            this.newUseUntil = Objects.requireNonNull(newUseUntil);
        }
    }

    static final class Approval {
        final String keyId;
        final Action action;
        final String requestedBy;
        final Actor approver;
        final Instant expiresAt;

        Approval(String keyId, Action action, String requestedBy,
                 Actor approver, Instant expiresAt) {
            this.keyId = Objects.requireNonNull(keyId);
            this.action = Objects.requireNonNull(action);
            this.requestedBy = Objects.requireNonNull(requestedBy);
            this.approver = Objects.requireNonNull(approver);
            this.expiresAt = Objects.requireNonNull(expiresAt);
        }
    }

    static void requireRotationAuthorization(
            Actor custodian, KeyRecord key, Approval approval, Clock clock) {
        Objects.requireNonNull(custodian);
        Objects.requireNonNull(key);
        Objects.requireNonNull(approval);
        Objects.requireNonNull(clock);

        // Key users are not allowed to self-administer keys.
        if (custodian.role != Role.KEY_CUSTODIAN) {
            throw new SecurityException("Custodian role required");
        }
        // Illustrative policy: the owner must separately approve ROTATE.
        if (approval.action != Action.ROTATE
                || !approval.keyId.equals(key.keyId)
                || approval.approver.role != Role.KEY_OWNER
                || approval.approver.identity.equals(custodian.identity)
                || !approval.requestedBy.equals(custodian.identity)
                || !clock.instant().isBefore(approval.expiresAt)) {
            throw new SecurityException("Independent approval required");
        }
        if (key.state == KeyState.COMPROMISED
                || key.state == KeyState.DESTROYED) {
            throw new SecurityException("Use incident workflow");
        }

        // Still requires verifying trusted system approval and KMS state.
    }

    static void requireInvoiceSignAuthorization(
            Actor caller, KeyRecord key, Clock clock) {
        Objects.requireNonNull(caller);
        Objects.requireNonNull(key);
        Objects.requireNonNull(clock);

        if (caller.role != Role.KEY_USER
                || !caller.identity.equals(key.approvedSigner)
                || !"INVOICE_SIGNATURE".equals(key.purpose)
                || key.state != KeyState.ACTIVE
                || !clock.instant().isBefore(key.newUseUntil)) {
            throw new SecurityException("SIGN not authorized");
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2030-03-01T12:00:00Z"), ZoneOffset.UTC);
        KeyRecord key = new KeyRecord(
                "billing-signing-v2", "INVOICE_SIGNATURE",
                "billing-invoice-signer", KeyState.ACTIVE,
                Instant.parse("2031-01-01T00:00:00Z"));
        Actor custodian = new Actor("kms-admin-a", Role.KEY_CUSTODIAN);
        Actor owner = new Actor("billing-key-owner", Role.KEY_OWNER);
        Actor signer = new Actor("billing-invoice-signer", Role.KEY_USER);

        Approval rotateApproval = new Approval(
                key.keyId, Action.ROTATE, custodian.identity,
                owner, Instant.parse("2030-03-02T00:00:00Z"));

        requireRotationAuthorization(
                custodian, key, rotateApproval, clock);
        System.out.println("Custodian rotation: approved");

        requireInvoiceSignAuthorization(signer, key, clock);
        System.out.println("Workload SIGN: allowed");

        try {
            requireInvoiceSignAuthorization(custodian, key, clock);
            throw new AssertionError("Custodian must not SIGN by default");
        } catch (SecurityException expected) {
            System.out.println("Custodian SIGN: denied");
        }

        try {
            requireRotationAuthorization(
                    signer, key, rotateApproval, clock);
            throw new AssertionError("Signer must not ROTATE");
        } catch (SecurityException expected) {
            System.out.println("Workload ROTATE: denied");
        }
    }
}
~~~

**Expected output:**

~~~text
Custodian rotation: approved
Workload SIGN: allowed
Custodian SIGN: denied
Workload ROTATE: denied
~~~

### What the example correctly illustrates

- The custodian only executes **approved rotation** and does not decide purpose independently.
- The workload authorized for **invoice signing** cannot administer the key lifecycle.
- Approvals must bind to **the exact key ID, action, requester, and expiration**.
- `COMPROMISED` keys are excluded from routine rotation workflows and routed to incident handling.

### What must be added before production

1. **Trusted identity and approval sources**, strong auth/MFA, digital signatures or tamper-resistant decision mechanisms; never accept a caller-constructed `Actor(Role.KEY_OWNER)`.
2. **KMS/HSM policies** directly blocking `Sign` for custodians and admin permissions for workloads; verify whether an admin can self-grant permissions.
3. **Purpose, tenant, environment, cryptoperiod**, provider state, and key material version verified against authoritative sources.
4. **Consistent state machine**: revisions, idempotency, and TOCTOU controls between approval and policy enforcement.
5. **Key replacement workflow**: creating the new key, preflight, cutover, data/certificate migration, and legacy access; `requireRotationAuthorization` **does not perform rotation**.
6. **Preventing out-of-policy usage**: a key user with `Sign` permission still needs business authorization on invoice contents.
7. **Logging and monitoring**: approval ID, key ID, principal, operation, result, and policy version, without logging key material.
8. **Independent break-glass and incident response policies**, preventing bypass using a single role.

## 17. Case study: invoice signing key and custodian in a real workflow

An enterprise uses `billing-invoice-signer` to sign invoices with private key `billing-signing-v1` stored in an HSM. The organization wants to transition to `billing-signing-v2`.

### Assignments

- **Key owner (Billing):** approves key replacement, authorized signing subjects, cryptoperiod, and cutover timing.
- **Key custodian (Platform Security):** generates v2 inside the HSM, configures permissions, updates the key inventory, runs security checks, and operates cutover.
- **PKI/Trust team:** issues/distributes the appropriate certificate or public verification key.
- **Application owner:** implements key version selection, verifies invoice approval flow, and handles signing errors.
- **Security reviewer:** reviews separation of duties, algorithms, HSM controls, and rollback plan.
- **Auditor:** reconciles decisions, event logs, and rollout outcomes.

### Implementation flow

~~~mermaid
sequenceDiagram
    participant Owner as Billing key owner
    participant Cust as Key custodian
    participant HSM as HSM
    participant App as Invoice signer
    participant Ver as Invoice verifier
    participant Audit as Auditor
    Owner->>Cust: Approve rotation and v2 purpose
    Cust->>HSM: Generate signing-v2, non-exportable if supported
    HSM-->>Cust: Key ID + public key
    Cust->>Ver: Distribute v2 metadata/certificate
    Ver-->>Cust: Ready to verify key v2
    Cust->>HSM: Apply policy, negative tests
    Cust->>Owner: Report preflight and request activation
    Owner-->>Cust: Approve cutover
    Cust->>App: Update routing to key v2 via control plane
    App->>HSM: Sign with approved workload identity
    HSM-->>App: Signature using key v2
    Cust->>HSM: Stop new Sign with v1 per policy
    Cust->>Audit: Cutover results + key inventory + logs
    Note over Ver: Continue verifying historical v1 signatures when permitted
~~~

### Two mistakes to avoid

**Mistake 1 — Granting the custodian `Sign` permission to test.** Operations staff could inadvertently become authorized business signers. Prevent this by testing with an approved test key/source or a controlled integration test function with proper auditing, rather than granting unconditional production `Sign`.

**Mistake 2 — Deleting v1 immediately after cutover.** Key v1 may no longer be used for new signatures, yet historical signatures still need public keys/certificates/evidence and applications may still have in-flight documents. **Inventory dependencies** and enforce retention before destroying the private key.

## 18. Case study: custodian handling an overly broad KEK grant incident

Suppose a test application service account unexpectedly holds `Unwrap` permission on a **production KEK** that wraps DEKs for multiple customers. This may indicate an IAM misconfiguration or privilege abuse.

### Appropriate response steps

1. **Detect and record:** KMS audit shows the test identity calling `Unwrap` on `billing-kek-v3`.
2. **Isolate:** Responders/custodians revoke the grant or suspend the key per scope and authority, while reviewing related principals.
3. **Assess impact:** Determine whether raw DEKs were returned, which customers depend on them, and whether plaintext DEKs reside in caches.
4. **Preserve availability where justified:** If risk is confined to a single grant, revoking that grant may be less disruptive than disabling the entire KEK; base the decision on urgency.
5. **Investigate:** Reconcile owner approvals against effective policy, identify who modified IAM, and trace which records were unwrapped.
6. **Replace keys when needed:** If the KEK/DEK was exposed, determine whether to rewrap or re-encrypt; never conflate the two.
7. **Restore and approve:** Re-enable only validated permissions after verification; record policy/approval snapshots, negative tests, and logs.
8. **Lessons learned:** Add alerts for cross-environment grants, restrict grant creation, check self-escalation paths, and schedule reconciliations.

### Why rotating the KEK alone is insufficient

If an attacker already obtained **plaintext DEKs** via an `Unwrap` call, rewrapping those DEKs under a new KEK does not stop them from using their copied DEKs. Historical data/ciphertexts must be evaluated and **DEKs replaced with re-encryption** where required, alongside investigation and incident obligations.

### Why disabling the KEK alone is insufficient

Applications may still hold plaintext DEKs in RAM/cache and continue decrypting **without calling KMS**. Meanwhile, other services may lose access because they need fresh unwraps. Custodians must combine control-plane actions, IAM, cache containment, and coordination with application owners rather than treating a single disable call as complete.

## 19. Common mistakes regarding the key custodian role

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Calling the custodian the owner and self-approving purpose | Missing business accountability and independent control | RACI, owner approval, permission limits |
| Granting custodians unnecessary `Sign/Decrypt` rights | Potential out-of-purpose signing/decryption | Separate admin and usage IAM |
| Admin lacks `Decrypt` but can edit policy to grant it | Indirect privilege escalation | Control policy/grant changes, dual control |
| Recording private keys in inventory for "completeness" | Secret leakage and expanded attack surface | Store only key ID/handle/metadata |
| Generating keys with a weak PRNG then importing into HSM | Key material remains predictable | Generate from trusted CSPRNG/DRBG |
| Sharing the same key for signing and key agreement | Mixed purposes and blast radius | Separate key usage/material by design |
| Assuming HSM non-exportable prevents all abuse | Signing oracle may still exist | Business approval, IAM, and auditing |
| Treating KMS `Enabled` as owner-approved | Key used pre-activation or for wrong purpose | Lifecycle policy gate + provider enforcement |
| Believing `DisableKey` erases all DEK copies | Cached DEKs may continue working | Cache/session containment |
| Destroying old KEK as soon as new KEK is created | Unable to unwrap legacy DEKs/backups | Rewrap, dependency, and retention checks |
| Only rewrapping when a DEK is exposed | Old ciphertexts remain decryptable | Re-encrypt and assess data impact |
| Dropping certificates/public keys of retired signing keys | Unable to verify historical signatures | Retain verification evidence |
| Allowing one person to create, approve, and destroy keys unmonitored | Easy abuse and poor forensics | Dual control/separation commensurate with risk |
| Manually slicing key bytes into pieces to "split knowledge" | Does not achieve secure split knowledge | Use evaluated threshold/sharing schemes |
| Accepting approval strings directly from clients | Role spoofing and unauthorized access | Trusted source of truth, signed/verified decisions |
| Checking only KMS APIs without business workflow checks | Unauthorized payloads may be signed/decrypted | Policy gates at both application and provider |
| Never testing backup restores | Recovery plan may fail in an outage | DR drills with authorized keys/data |
| Ignoring aliases/key versions during rotation | Wrong key used; legacy reads fail | Versioned inventory and cutover audits |
| Purging audits post-incident to reduce log volume | Loss of evidence and traceability | Audit retention and integrity protection |
| Having no handover runbook when owner/custodian leaves | No one can approve or administer keys | Transfer accountability, access, and inventory |

## 20. Checklist for key custodian operations

Before assuming custodianship or reviewing a key management system, verify:

1. **Assignments:** Are key owner, custodian, key user, security reviewer, and auditor clearly defined and policy-authorized?
2. **Purpose:** Does each key specify purpose, data domain, tenant, environment, approved operations, and cryptoperiod?
3. **Key inventory:** Does it record key ID/version, provider resource, algorithm, location, backups, dependencies, and approval refs without storing secrets?
4. **Generation source:** Are CSPRNG/DRBG, key types, and import/export policies evaluated?
5. **HSM/KMS:** Are module configuration, key types, key policies, states, grants, and DR semantics accurately understood?
6. **Separation of duties:** Can an admin self-grant `Sign/Decrypt/Unwrap`? Do high-risk operations require independent approval/dual control?
7. **Admin credentials:** Are MFA or strong authenticators, least privilege, temporary access, and break-glass limits enforced?
8. **Pre-activation:** Is pre-approval production usage blocked at the provider, not just via a database flag?
9. **Production usage:** Are workloads restricted to exact key/version, purpose, tenant, environment, and operation, with application business approval?
10. **Symmetric:** For AES-GCM, are non-repeating nonces, proper tags/AAD, DEK/KEK separation, and dependency inventory enforced?
11. **Asymmetric:** For RSA/ECC signing keys, are public key/certificate distribution, proper key usage, and long-term verification covered?
12. **HMAC/ECDH:** Are shared secrets distributed strictly to authorized partners, and do agreement keys use peer authentication and proper KDFs?
13. **Rotation:** Are schedules/risk triggers, preflight, cutover, rewrap/re-encrypt, rollback, and minimal legacy access in place?
14. **Backup/DR:** Are restore tests, provider-supported mechanisms, and recovery key access controls verified?
15. **Suspend:** Can principals/grants/keys be isolated rapidly, accounting for caches, sessions, and in-flight operations?
16. **Compromise:** Do procedures distinguish compromised IAM credentials, exposed KEKs, exposed DEKs, exposed private signing keys, and historical data impact?
17. **Destroy:** Are approvals, absence of dependent wrapped DEKs/backups, deletion logs, and retention criteria verified?
18. **Audit:** Are identity, operation, policy change, key ID/version, result, and approvals logged without key material?
19. **Monitoring:** Are alerts configured for anomalous grants, out-of-cryptoperiod use, new use while suspended, and keys missing owners/custodians?
20. **Staff changes:** Is there a process to revoke departing custodian access, transfer HSM roles, lock hardware tokens, and update RACI?
21. **Negative tests:** Is it proven that workloads cannot call admin APIs and custodians cannot invoke signing/decryption APIs outside policy?
22. **Periodic review:** Do owners and custodians jointly review purpose, permissions, states, DR, and dependencies before declaring keys healthy?

### Key takeaways

A **key custodian** is the person or group **entrusted with safeguarding and technically operating cryptographic keys**, ensuring key material and usage permissions are controlled under policy. The **key owner decides purpose and risk**, the **key user performs business operations**, and **auditors/security reviewers** verify compliance and evidence. Custodians must understand **the key lifecycle, KMS/HSM, IAM, entropy, key inventory, rotation, backup/restore, suspension, compromise, and destruction**, while coordinating with applications handling **DEKs/KEKs, digital signatures, HMAC, ECDH, and recovery keys**. This role delivers maximum value when administrative privileges **do not inherently become `Sign`, `Decrypt`, or `Unwrap` permissions**, when approval and execution are separated according to risk, and when every decision is **verifiable through audits**. Protecting keys is not just protecting a secret file: it is responsibly operating **the entire system of controls surrounding the keys**.
