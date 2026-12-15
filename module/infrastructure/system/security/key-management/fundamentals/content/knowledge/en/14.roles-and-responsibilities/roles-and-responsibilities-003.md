# Security administrator: The security administration role in cryptographic key management

An e-commerce platform operates three system groups: **Billing Service** signs invoices, **Customer Data Service** encrypts records using AES-GCM, and **Identity Service** signs access tokens. Keys are managed in KMS/HSM. When developers need permissions granted to a new service, when a key reaches its rotation deadline, or when credential exposure is discovered, **who is allowed to modify access policies and key states?** Should that person inherently be allowed to export private keys, decrypt every customer record, or sign invoices on behalf of Billing Service?

A **security administrator** is the role accountable for **establishing, enforcing, or administering the policies that protect cryptographic systems** within an assigned scope: access control, trust boundaries, key protection configurations, approval workflows, monitoring, and incident response. In sound designs, **policy administration permissions do not automatically grant permission to use or view key material**. Someone may be authorized to suspend a suspected compromised key without being allowed to call **Decrypt** to read customer data; a workload may be allowed to **Sign** without being allowed to alter policies to escalate its own privileges.

Within the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects the security administrator role to the key lifecycle—**generation, provisioning, storage, usage, rotation, revocation, and destruction**—and links symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing. Job titles differ across organizations and providers; what matters is that **authorities, responsibilities, boundaries, and control enforcement points** are explicitly defined.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what a **security administrator** does—and must not inherently be permitted to do—in a key management system.
2. Distinguish **security administrator**, **key owner**, **key custodian**, **KMS/HSM operator**, **crypto user/workload**, **auditor**, and **incident responder**.
3. Build **RACI** matrices and **separation of duties** for Create, Grant, Revoke, Sign, Decrypt, Rotate, Disable, Backup, and Destroy operations.
4. Design policies incorporating **least privilege**, **deny by default**, **dual control/four-eyes**, and time-bounded **break-glass** access.
5. Tie administrative controls to **key identifier/version, purpose, tenant, environment, cryptoperiod, and lifecycle state**.
6. Author runbooks for provisioning, rotation, recovery, and incident response with an **audit trail** and execution evidence.
7. Understand a Java 17 example enforcing **roles, scopes, duty separation, and crypto permissions** without confusing demo code with real KMS policies.

## 2. Core responsibilities of a security administrator

First, distinguish two operational planes:

- **Control plane:** creating/modifying access rules, managing policies, configuring boundaries, approving changes, suspending keys, or scheduling rotations.
- **Data plane:** actively using keys to **Encrypt, Decrypt, Sign, Verify, GenerateMac, Wrap, Unwrap, or DeriveKey**.

The security administrator primarily executes or oversees **control-plane operations**. Holding broad control-plane authority does not authorize bypassing data-plane checks, nor does it protect keys if an administrator can **grant themselves `Decrypt`** without independent approval.

~~~mermaid
flowchart TD
    SA["Security administrator"] --> CP["Control plane: policy, role, lifecycle, review"]
    KO["Key owner"] --> AP["Approve business purpose and scope"]
    AP --> CP
    CP --> IAM["IAM/key policy and KMS/HSM attributes"]
    W["Authenticated workload"] --> DP["Data plane: Encrypt / Decrypt / Sign"]
    IAM --> DP
    DP --> K["KMS/HSM or crypto service execution"]
    CP --> AUD["Audit events"]
    DP --> AUD
    AU["Independent auditor"] --> AUD
~~~

### 2.1. Typical tasks belonging to the security administrator

| Responsibility area | Specific tasks | Required evidence |
|---|---|---|
| **Cryptographic policy** | Define algorithms, key sizes/curves, purposes, exportability, storage locations, cryptoperiods | Policy ID/version, approvals, effective dates |
| **IAM and authorization** | Grant/revoke permissions by principal, key ID/version, tenant, action | Grant/revoke requests, actor, approver, scope |
| **Key storage controls** | Mandate KMS/HSM, non-exportable when needed, key wrapping, environment isolation | Provider/config/attributes, test results |
| **Separation of duties** | Prevent one individual from both altering policies and self-using/self-approving risky permissions | RACI, role bindings, SoD checks |
| **Lifecycle controls** | Coordinate Activate, Suspend, Rotate, Retire, Destroy per policy | State transitions, reasons, effective times |
| **Audit and monitoring** | Ensure sufficient metadata logging, alert on anomalous operations | Audit trails, alerts, review reports |
| **Incident management** | Urgently block abuse, contain keys/credentials, support rotate/revoke | Incident ID, timeline, decisions and actions |
| **Compliance and architecture** | Review designs against security baselines and organizational requirements | Design reviews, risk acceptances, test evidence |
| **Recoverability** | Require backup/restore, key continuity, governance of recovery permissions | Restore drills, dependency inventories, approvals |

**The security administrator does not necessarily execute every command in the table directly.** In many organizations, the security administrator **defines/approves policy**, while a **KMS platform operator** applies infrastructure changes per ticket and someone else verifies the outcome. Exact role boundaries are an organizational decision, not merely UI labels.

### 2.2. Permissions that should not be granted by default

- **Exporting raw KEKs, root keys, or private signing keys:** expands key material exposure; prefer non-exportable where appropriate.
- **Decrypting all customer data:** IAM administration authority does not imply a need to read plaintext.
- **Arbitrarily signing invoices/documents:** requires business checks and dedicated workload identity; avoid turning admin rights into a *signing oracle*.
- **Self-granting CryptoUse and self-approving:** breaks **separation of duties**.
- **Administering keys while deleting/modifying one's own audit trail:** destroys independent investigative capability.
- **Destroying production keys without a dependency review:** risks permanent loss of long-term data.
- **Sharing credentials or root secrets between test and production:** collapses protection boundaries.

Do not misread this as "a security administrator never has data-plane permissions in any product." Certain recovery mechanisms or small organizations may require special permissions. When needed, enforce **transparent exceptions, narrow scope, independent approval, expiration, monitoring, and post-use revocation**.

## 3. Role separation: who owns a key and who uses it?

The titles below form an **organizational reference model**, not a standard role set imposed across every KMS/HSM.

| Role | Primary responsibility | Should not have by default |
|---|---|---|
| **Security administrator** | Security policies, IAM guardrails, changes, and incidents | Decrypt/Sign/Export raw keys merely for being an admin |
| **Key owner / business owner** | Decides purpose, classification, data ownership, access needs, and retention | Direct HSM operations, altering security baselines unilaterally |
| **Key custodian** | Responsible for holding, distributing, or operating material safeguards per org model | Unlimited permission to read the owner's business data |
| **KMS/HSM platform operator** | Operates HSM partitions, availability, provider config, and maintenance | Reading raw private keys or arbitrarily granting usage rights |
| **Cryptographic user / workload** | Calls Encrypt/Decrypt/Sign/Unwrap per service identity and scope | ChangePolicy, Export, Destroy, self-grant |
| **Developer/application owner** | Implements clients, algorithms, error handling, key references, and testing | Receiving production secrets in source code or debug output |
| **Independent auditor** | Reconciles key inventory, audit events, policies, and evidence | Signing or decrypting with production keys |
| **Incident responder** | Investigates, isolates, restricts permissions, executes emergency runbooks | Unbounded time limits on break-glass permissions |
| **Recovery/backup custodian** | Maintains backups/restores within security domains and approvals | Exporting raw material or restoring outside approved environments |

The **key custodian** and **key purpose decision-maker (owner)** may be different individuals. An application acts as a **principal** executing operations, while the key owner is a team accountable for business governance. Policies must describe both **human roles** and **machine identities**, rather than reusing one admin account for everything.

### 3.1. Separation of duties example

Granting **Unwrap** permission to Customer Data Service may require:

1. **Application owner** submits a request specifying tenant, key family, operation, and justification.
2. **Key owner** confirms the data and business scope belong to the service.
3. **Security administrator** checks least privilege rules, key state, environment, expiration, and SoD conflicts.
4. **KMS operator** or authorized automation deploys the approved change.
5. **Independent auditor** traces the decision record and verifies effective runtime permissions.

**Never assign every step to a single "super-admin" account** merely for speed. If one individual can self-approve, modify policies, and hide audit records, storing a non-exportable key in KMS still fails to stop **Decrypt/Sign API** abuse.

## 4. RACI matrix for key management operations

**R (Responsible)** executes; **A (Accountable)** owns the final decision; **C (Consulted)** is consulted; **I (Informed)** is notified. The RACI below is a **design example** to adapt based on organization size, provider capabilities, and policy.

Abbreviations: **SA** = Security administrator; **KO** = Key owner; **OP** = KMS/HSM operator; **WU** = Workload owner/crypto user; **AU** = Auditor; **IR** = Incident responder.

| Activity | SA | KO | OP | WU | AU | IR |
|---|---|---|---|---|---|---|
| Issue storage/algorithm/IAM baselines | **A/R** | C | C | C | C | I |
| Request new key by purpose | C | **A** | R | R | I | I |
| Provision key and policy after approval | **A** | C | **R** | I | I | I |
| Grant Encrypt/Sign/Unwrap permissions | **R** | **A** | C | C | I | I |
| Run business Encrypt/Decrypt/Sign | I | **A** | I | **R** | I | I |
| Review IAM, grants, and key usage | **A/R** | C | C | C | C | I |
| Planned rotation | **A** | C | **R** | R | I | I |
| Emergency suspend/revoke credentials | **A** | C | R | I | I | **R** |
| Decide data migration/re-encryption | C | **A** | C | **R** | I | C |
| Destroy key material post dependency review | **A** | C | **R** | C | I | C |
| Independent audit and evidence check | C | I | I | I | **A/R** | C |

**Limitations of RACI:** An "A" in the table does not grant technical permissions automatically. An **approval chain** may also include Legal, Compliance, Privacy, or two approvers for sensitive actions. The organization must translate this table into **role assignments, IAM bindings, provider controls, ticket workflows, and audit logs**.

### 4.1. Dual control and split knowledge

Two frequently confused concepts:

- **Dual control (two-person/four-eyes):** a sensitive action completes only when **at least two independent principals** participate/approve per policy.
- **Split knowledge:** no single person possesses enough information to reconstruct a secret divided under a securely designed scheme.

Dual control on a **DestroyKey** operation does not automatically mean key material is secret-shared. Split knowledge does not automatically guarantee separated IAM on the **Decrypt** API. If threshold cryptography or secret sharing is required, use a **verified scheme**, rather than splitting a KEK string in half and calling it secure.

## 5. Access control policy: roles, actions, objects, and context

A key usage authorization rule should be expressed as a decision over multiple dimensions:

~~~text
Decision = Authorize(
    authenticatedPrincipal,
    principalRoles,
    operation,
    keyId + keyVersion,
    keyType + keyPurpose,
    keyLifecycleState,
    tenant + resource + environment,
    policyVersion + approval + time
)
~~~

The system should allow access only when **all required conditions are satisfied**. A principal holding the security administrator role does not inherently gain `Sign` or `Decrypt` merely from administrative privileges.

### 5.1. Permission separation example

| Action | Security admin | Billing Service | Customer Service | Auditor |
|---|---|---|---|---|
| **Read key metadata/state** | Within admin scope | Only keys it uses | Only keys it uses | Controlled read-only |
| **Manage key policy/grants** | Per approved workflow | **Deny** | **Deny** | **Deny** |
| **Sign with billing private key** | **Deny by default** | **Allow** per purpose & business check | Deny | Deny |
| **Decrypt/Unwrap customer DEK** | **Deny by default** | Deny | **Allow** per tenant/record | Deny |
| **Export raw private key/KEK** | **Deny by default** | Deny | Deny | Deny |
| **Suspend key** | Allow with authority and reason | Deny | Deny | Deny |
| **Destroy key** | Only with approval/dual control | Deny | Deny | Deny |
| **Read audit events** | By function | Service-scoped | Service-scoped | **Read-only** by scope |

Authorization must be enforced at **KMS/HSM/key services** and business layers—not only in an admin UI. **Key policies** and **IAM roles** interact: if one layer is overly permissive or allows a bypass path, evaluate whether all conditions can be circumvented.

### 5.2. Least privilege over time and scope

- **Principal:** dedicated workload identity; avoid shared admin accounts or long-lived credentials wherever possible.
- **Key scope:** explicit key ID/version, provider account/partition, tenant, and environment.
- **Operation:** grant only Sign, Decrypt, Wrap, Unwrap, or DeriveKey actually required.
- **Purpose:** never use a signing private key for decryption merely because the key type supports another mechanism.
- **Resource context:** verify the caller's permission on the record/tenant before invoking KMS.
- **TTL:** temporary privileges expire, are revocable, and do not auto-renew without review.
- **Monitoring:** audit every permission grant and sensitive operation; detect anomalies.

If an API accepts a **keyId** in a request, `keyId` is merely a lookup identifier, **not a bearer credential**. Admins must ensure the system cannot become a *confused deputy* where a service with broad KMS access is tricked into decrypting another tenant's data.

### 5.3. Illustrative policy model

~~~yaml
policyId: key-admin-governance-v1
environment: production
defaultDecision: DENY
rules:
  - subjectRole: SECURITY_ADMINISTRATOR
    actions: [READ_KEY_METADATA, PROPOSE_POLICY, SUSPEND_KEY]
    keyScope: approved-application-keys
    rawKeyExport: DENY
    cryptographicUse: DENY
  - subjectRole: BILLING_WORKLOAD
    actions: [SIGN]
    keyPurpose: BILLING_SIGNATURE
    tenantIsolation: REQUIRED
    keyState: ACTIVE
  - subjectRole: CUSTOMER_DATA_WORKLOAD
    actions: [UNWRAP]
    keyPurpose: DATA_KEY_PROTECTION
    tenantIsolation: REQUIRED
    keyState: ACTIVE
  - subjectRole: INDEPENDENT_AUDITOR
    actions: [READ_AUDIT, READ_KEY_METADATA]
    cryptographicUse: DENY
highRiskChanges:
  actions: [GRANT_UNWRAP, ENABLE_KEY_EXPORT, DESTROY_KEY]
  independentApproval: REQUIRED
  ticketAndReason: REQUIRED
  immutableAuditRecord: REQUIRED
breakGlass:
  scope: LIMITED
  expiry: REQUIRED
  postUseReview: REQUIRED
~~~

This is **pseudo-policy for instructional purposes**, **not valid syntax for AWS KMS, Azure Key Vault, Google Cloud KMS, or PKCS#11**. Real product tooling uses differing roles, conditions, policy documents, permission boundaries, and grants. Before deployment, verify that rules are **accurately mapped** to real enforcement points.

## 6. Security administrator's role across key lifecycle stages

A key does not merely exist in an Active state. Creation, usage within its cryptoperiod, suspension, rotation, recovery, and destruction each involve distinct security decisions. The security administrator helps define **the conditions for every state transition**.

~~~mermaid
flowchart TD
    A["Request key: owner, purpose, risk tier"] --> B["Security review: algorithm, storage, IAM"]
    B --> C["Generate/Import in approved provider"]
    C --> D["Register key ID, version, state, dependencies"]
    D --> E["Approve + Activate"]
    E --> F["Use within cryptoperiod with audit"]
    F --> G{"Rotation or security alert?"}
    G -->|"Periodic"| H["Rotate key / update active reference"]
    G -->|"Suspected incident"| S["Suspend + incident review"]
    H --> I["Migrate/Rewrap/Re-encrypt as needed"]
    S --> J{"Key compromised?"}
    J -->|"No, after verification"| E
    J -->|"Yes or untrusted"| I
    I --> K["Retire per dependency/retention"]
    K --> L["Approve destruction and verify backups"]
    L --> M["Destroy + keep audit/tombstone"]
~~~

This diagram is an **illustrative governance model**. Not every KMS supports all of these states or transitions in this exact sequence. Once a key **is confirmed compromised**, returning to Active is not a normal recovery branch; **key material replacement**, revocation, and historical data assessment are required.

### 6.1. Key generation: creating compliant keys within proper boundaries

The security administrator must verify:

1. **Purpose:** AES-256-GCM for data encryption, HMAC keys for MACs, Ed25519/ECDSA/RSA-PSS for signing, KEKs for wrapping. Never allow "one key for everything" merely to reduce key count.
2. **Entropy source:** Approved CSPRNG/provider and sufficiently strong generation parameters. A random key ID never substitutes for entropy in the key material itself.
3. **Creation location:** Inside KMS/HSM if policy requires non-exportable; approved import workflow and material protection if generated externally.
4. **Attributes:** key ID/version, algorithm, allowed usage, owner, tenant, environment, exportability, cryptoperiod.
5. **Isolation:** clear boundaries separating staging/prod, customers/tenants, services, and key purposes.
6. **Evidence:** creation event, requester, approver, provider/key handle, and verification results.

**Never allow someone to generate a private key, label it non-exportable on paper, and keep a raw copy outside KMS.** When a private key was generated outside the trust boundary, its lineage and external copies must be examined before declaring it non-exportable.

### 6.2. Provisioning: granting permissions and distributing key references

Generating a key does not mean it is ready for use. Provisioning requires:

- Authenticating the **workload identity** and workload owner.
- Approving **key scope, purpose, tenant, and operation** per contract.
- Providing a **key reference/handle** rather than sending raw KEKs/private keys when unnecessary.
- Ensuring metadata/trust anchors/JWKS are published through trusted sources.
- Separating **ManagePolicy** from **Sign/Decrypt** and from **ReadAudit/DeleteAudit**.
- Validating with **negative tests**: a service granted Sign must be denied when attempting Export/Decrypt/Destroy.

A key alias such as **billing-current** can help select the version for new operations. The security administrator must require applications to store the **actual key ID/version** in ciphertext/signature metadata so historical operations remain unaffected when the alias shifts.

### 6.3. Storage: deciding who can access key material

For **root KEKs** and **private signing keys**, policies typically favor **KMS/HSM with export controls**, appropriate key attributes, and backup/restore within approved security domains. For **plaintext DEKs** used in local AES-GCM, policies must specify where material appears in process memory, caches, logs, dumps, and cleanup timing.

The security administrator should inspect **both**:

| Asset | Confidentiality controls | Use controls |
|---|---|---|
| Root key/KEK | No unauthorized raw export; storage boundary, secure backup | Only Wrap/Unwrap/Derive within scope and approval |
| Private signing key | Non-exportable if required; no PEMs in Git/images | Sign only business-approved messages |
| HMAC key | Appropriate secret store/KMS, no logging | Only GenerateMac/VerifyMac per purpose |
| Plaintext DEK | Never stored alongside ciphertext; short TTL; cache/dump policy | Only Encrypt/Decrypt for matching tenant/record |
| Public verification key | Integrity, provenance, issuer/cert trust | Never accept arbitrary attacker-supplied kid/URL |
| KDF root/PRK/derived key | Isolated root; short-lived PRK/OKM | DeriveKey only for permitted purpose/tenant |

**Do not equate protecting key bytes with protecting key operations.** A KMS holding a non-exportable KEK can still be abused if a service role holds permission to **Unwrap every wrapped DEK**.

### 6.4. Operation: monitoring legitimate key usage

The security administrator must ensure logging metadata and appropriate usage limits:

- **Sign:** which principal signed, key ID/version, purpose, request ID, policy and business decisions.
- **Decrypt/Unwrap:** workload and tenant, allowed datasets, anomalous rates, and permission expiration.
- **GenerateMac/VerifyMac:** distinguish MAC generation from verification; enforce protocol-level replay protection.
- **DeriveKey:** who can derive from root, **info/context** scope, and whether callers can arbitrarily specify another tenant.
- **AES-GCM:** **unique nonce per DEK** must be enforced by application/protocol; admins oversee usage limits and key rotation.
- **Public-key Verify:** policies on trust stores, JWKS issuers, certificate revocation, and legacy key acceptance windows.

Never log plaintext, root keys, PRKs/OKMs, raw DEKs, private keys, or bearer tokens just to measure key usage. To detect anomalies, rely on **bounded metadata**, tokenized references, and access-controlled audit systems.

### 6.5. Rotation: rotation policy tailored to key type

| Target | Impact of rotation | Security administrator role |
|---|---|---|
| **KEK** | May require rewrapping DEKs; ciphertext payloads may remain unchanged if AAD/schema match | Approve new key, grants, migration, and old key retirement deadline |
| **DEK** | Data needing new key protection requires decryption/re-encryption | Define dependencies, encryption scope, and control migration |
| **Private signing key** | New signatures use new version; old public key may remain needed for Verify | Govern JWKS/certificate publication, trust, and revocation |
| **HMAC key** | New tags use new key; verifiers may need to accept old tags briefly | Define grace period and replay protection |
| **KDF root** | New derived keys change; legacy data cannot be read directly with the new root | Version KDF/salt/info, design recovery/migration |

**Rewrapping a DEK does not fix an exposed DEK.** Changing the KEK while retaining the same DEK still allows an adversary holding that DEK to decrypt data. If a signing private key is exposed, blocking KMS Sign does not invalidate offline copies; trust and historical signature chains must be addressed.

### 6.6. Suspension, revocation, and destruction

Security administrators typically have authority to **execute or request emergency suspend/disable** per runbook. However:

- **Suspend** preserves material, temporarily blocks operations per policy, and allows resumption after investigation.
- **Revoke** may involve key usage, certificate trust, tokens/sessions, or principal permissions; it is not a single uniform operation across all systems.
- **Compromised** indicates material or usage permissions are no longer trustworthy; never merely flip state back to Active.
- **Destroy** requires verifying dependencies, backups, escrow, retention/legal hold, recoverability, and approvals.

A **retired** key may still need to Decrypt old data or Verify signatures; a key **suspended due to suspected compromise** may be blocked from Decrypt as well. Exact rules depend on policy and provider capabilities. Never reduce the entire lifecycle to a single **enabled** boolean.

## 7. Permission separation across KMS/HSM and applications

KMS/HSM is a **critical enforcement point**, yet it does not understand all business rules. The security administrator must define clear boundaries across IAM, key policies, applications, and cryptographic providers.

~~~mermaid
sequenceDiagram
    participant App as Business workload
    participant API as AuthN/AuthZ layer
    participant KM as Key policy / KMS
    participant AUD as Audit service
    App->>API: Request operation, resourceId, keyRef
    API->>API: Authenticate identity + tenant/resource authZ
    API->>KM: Crypto operation with validated keyId/version/purpose
    KM->>KM: Verify key state, key policy, IAM, and allowed operation
    KM-->>API: Result or Denied
    API->>AUD: principal, keyRef, operation, decision, requestId
    API-->>App: Permitted result / appropriate error
    Note over API,KM: Policy admin rights do not imply default decryption access
~~~

### 7.1. Separation example in digital signatures

Suppose **Billing Service** must sign invoices using an Ed25519 private key in an HSM:

1. **Billing owner** approves rules determining which invoices may be issued.
2. **Security administrator** approves Sign permission scope bound to workload identity, key ID/version, and purpose **BILLING_SIGNATURE**.
3. **KMS operator** deploys the approved key/policy.
4. **Billing Service** performs business validation and submits exact signing input to the crypto provider.
5. **HSM/KMS** performs Sign only when corresponding key state and permissions are valid.
6. **Auditor** can trace approvals and Sign events without retrieving the private key.

If the security administrator can **edit policy to impersonate Billing Service** without independent approval, SoD fails. If Billing Service performs inadequate business validation, KMS can still be abused as a signing oracle even though the private key never leaves the HSM.

### 7.2. Separation example in envelope encryption

**Customer Data Service** uses AES-GCM with random DEKs, while the KEK is protected inside KMS:

~~~text
Customer Data Service:
  - Authorized to access authenticated records
  - Authorized for GenerateDataKey/Unwrap scoped to tenant/resource
  - Uses short-lived plaintext DEK for AES-GCM

KMS/HSM:
  - Holds KEK per policy, potentially non-exportable
  - Enforces principal, key state, key usage
  - Audits Wrap/Unwrap

Security administrator:
  - Issues tenant isolation rules and grants
  - Does not inherently have permission to read records or plaintext DEKs
  - Reviews usage, cache/TTL, and incident response
~~~

Database records may store **ciphertext + nonce + tag + wrapped DEK + keyRef**. Records must never store **plaintext DEK** merely for easier recovery. However, once a DEK enters JVM memory, suspending the KEK in KMS **does not automatically purge cached DEKs**. Administrators must define **cache invalidation, workload stop/revoke, and when state changes truly take effect**.

### 7.3. KDF roots and derivation permissions

A root secret with HKDF can generate multiple derived keys via **salt/info**. **Domain separation** keeps outputs for distinct purposes cryptographically separate when used correctly, yet if a workload holds arbitrary **DeriveKey** rights from the root, it could derive keys belonging to other tenants.

The security administrator must ensure:

- Every DeriveKey request binds **principal + tenant + purpose + version** from trusted sources.
- **Info** is unambiguously encoded and versioned.
- Root/PRK cannot be exported outside policy; derived key caches are bounded.
- When the root is suspected compromised, changing info labels does not substitute for rotating the root.

Never use **HKDF(password)** as a login password-hashing mechanism: human passwords typically have low entropy and require Argon2id/scrypt/PBKDF2 per policy.

## 8. Workflow for approving key permission and state changes

Security administrators should not alter policies directly without **a request trail and review criteria**.

~~~mermaid
sequenceDiagram
    participant Req as Application/Key owner
    participant SA as Security administrator
    participant AP as Independent approver
    participant OP as Provisioning automation
    participant KM as KMS/HSM
    participant AU as Audit
    Req->>SA: Request: keyRef, principal, action, tenant, purpose, ticket
    SA->>SA: Check least privilege, state, conflicts, expiry
    SA->>AP: Review high-risk change
    AP-->>SA: Approve/Reject under distinct identity
    alt Approved
        SA->>OP: Execute versioned policy change
        OP->>KM: Update grant/state per provider
        KM-->>OP: Enforcement result
        OP->>AU: Actor, approver, keyRef, before/after, outcome
        OP-->>Req: Access ready / specific error
    else Denied
        SA->>AU: Denied + reason + ticket
        SA-->>Req: Denied
    end
~~~

A well-formed request specifies **principal**, **key ID/version**, **operation**, **tenant/environment**, **business purpose**, **effective duration**, **reason/ticket**, **approver**, and **risk bounds**. For emergency actions like suspending a suspected compromised key, organizations may authorize security administrators to act **immediately under pre-approved emergency authority**, followed by mandatory post-action review and auditing. Routine approvals should not delay urgent containment, yet unlogged actions must never be allowed.

### 8.1. Fail closed and post-deployment verification

A policy change succeeding on the control plane is not guaranteed to be active across the entire data plane. Verify:

1. KMS/HSM returns the updated state/grant for the exact key ID/version.
2. Authorized workloads can perform **the exact intended operation** and no extras.
3. Unauthorized workloads are **genuinely denied**, including on direct API paths.
4. Stale caches/sessions, other regions, and in-flight requests have documented bounds.
5. Audit events record consistent actor, approver, revision, and outcome.

If policy cannot be read or KMS temporarily loses connectivity, **never automatically fall back** to a default raw key or bypass IAM. Recovery paths must be separately approved procedures.

### 8.2. Break-glass procedure

During severe incidents, temporary elevated access beyond routine permissions may be needed. A break-glass design must enforce:

- **Dedicated identity** with strong authentication; never long-lived shared secrets.
- **Minimal scope:** explicit key reference, operation, tenant, environment, and timeframe.
- **Approval/dual control** per incident class and policy, except immediate containment with dedicated post-action audit.
- **Immediate alerting and auditing** to Security/SOC upon activation.
- **Automatic expiry/revocation** upon completion, verifying no broad privileges linger.
- **Post-incident review** determining root cause and accountability, preserving evidence.

**Break-glass does not mean permitting export of root KEKs or plaintext private keys.** Most incidents can be resolved via **suspend, rotate, grant updates, restoring KMS key handles/backups**, or controlled migration.

## 9. Java 17: policy gate for security administrator and crypto workloads

The following example demonstrates **separating security administration rights from key usage rights**. It models:

- Security administrators may propose or review **policy changes** but **do not inherently have `Sign` permission**.
- Only a **crypto workload** matching tenant, purpose, and granted permissions may invoke operations.
- High-risk changes **GRANT_USE** or **DESTROY** require **independent Key owner approval**.
- Emergency key suspension is an **administrative** operation requiring a ticket and reason.
- **SUSPENDED state** blocks cryptographic operations under a **deny-by-default** policy pattern.

The code evaluates **metadata and decisions only**; it **contains no private keys or DEKs**, performs no Sign/Decrypt, and writes no KMS policies. In production, KMS/HSM IAM/key policies, identity providers, and audit services must enforce and record decisions. Booleans representing external checks **do not replace real authentication**.

~~~java
import java.util.Set;

public final class SecurityAdministratorDemo {
    enum Role {
        SECURITY_ADMINISTRATOR, KEY_OWNER,
        CRYPTO_WORKLOAD, INDEPENDENT_AUDITOR
    }

    enum CryptoOperation {
        SIGN, DECRYPT, ENCRYPT, UNWRAP, GENERATE_MAC
    }

    enum AdminAction {
        GRANT_USE, SUSPEND, DESTROY
    }

    enum State {
        ACTIVE, SUSPENDED, RETIRED, DESTROYED
    }

    enum Storage {
        HSM, APPROVED_KMS, PLAINTEXT_FILE
    }

    record Actor(
            String principalId, Role role, String tenantId) {
        Actor {
            if (principalId == null || principalId.isBlank()
                    || role == null || tenantId == null
                    || tenantId.isBlank()) {
                throw new IllegalArgumentException("Invalid actor");
            }
        }
    }

    record KeyInfo(
            String keyId, int version, String tenantId,
            String purpose, State state, Storage storage,
            boolean rawExportAllowed,
            Set<CryptoOperation> allowedOperations) {
        KeyInfo {
            if (keyId == null || keyId.isBlank() || version < 1
                    || tenantId == null || tenantId.isBlank()
                    || purpose == null || purpose.isBlank()
                    || state == null || storage == null
                    || allowedOperations == null) {
                throw new IllegalArgumentException("Invalid key metadata");
            }
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    record Decision(boolean allowed, String reason) {}

    // Authorization demo only; not KMS enforcement.
    static Decision authorizeCrypto(
            Actor caller, KeyInfo key, CryptoOperation operation,
            boolean iamAuthorized, boolean resourceAuthorized) {
        if (caller.role() != Role.CRYPTO_WORKLOAD) {
            return new Decision(false, "ADMIN_OR_OTHER_ROLE_NO_CRYPTO");
        }
        if (!caller.tenantId().equals(key.tenantId())
                || !iamAuthorized || !resourceAuthorized) {
            return new Decision(false, "TENANT_OR_IAM_DENIED");
        }
        if (key.state() != State.ACTIVE) {
            return new Decision(false, "KEY_NOT_ACTIVE");
        }
        if (!key.allowedOperations().contains(operation)) {
            return new Decision(false, "KEY_PURPOSE_DENIED");
        }
        if (key.storage() == Storage.PLAINTEXT_FILE
                || key.rawExportAllowed()) {
            // Illustrative rule for critical private signing keys.
            return new Decision(false, "STORAGE_POLICY_DENIED");
        }
        return new Decision(true, "ALLOW_CRYPTO_OPERATION");
    }

    // Reviews a high-risk change; does NOT execute the change.
    static Decision reviewHighRiskChange(
            Actor proposer, Actor approver, KeyInfo key,
            AdminAction action, String ticket,
            boolean dependenciesReviewed) {
        if (proposer.role() != Role.SECURITY_ADMINISTRATOR) {
            return new Decision(false, "ADMIN_ROLE_REQUIRED");
        }
        if (approver.role() != Role.KEY_OWNER
                || proposer.principalId().equals(approver.principalId())) {
            return new Decision(false, "INDEPENDENT_APPROVAL_REQUIRED");
        }
        if (!proposer.tenantId().equals(key.tenantId())
                || !approver.tenantId().equals(key.tenantId())) {
            return new Decision(false, "TENANT_SCOPE_DENIED");
        }
        if (ticket == null || ticket.isBlank()) {
            return new Decision(false, "TICKET_REQUIRED");
        }
        if (action != AdminAction.GRANT_USE
                && action != AdminAction.DESTROY) {
            return new Decision(false, "WRONG_APPROVAL_WORKFLOW");
        }
        if (action == AdminAction.DESTROY) {
            if (!dependenciesReviewed || key.state() == State.ACTIVE) {
                return new Decision(false, "DEPENDENCIES_OR_STATE_DENIED");
            }
        }
        return new Decision(true, "APPROVED_FOR_IMPLEMENTATION");
    }

    // Emergency suspend is permitted per runbook with ticket/audit.
    static Decision reviewEmergencySuspend(
            Actor admin, KeyInfo key, String incidentId) {
        if (admin.role() != Role.SECURITY_ADMINISTRATOR
                || !admin.tenantId().equals(key.tenantId())) {
            return new Decision(false, "ADMIN_SCOPE_DENIED");
        }
        if (incidentId == null || incidentId.isBlank()) {
            return new Decision(false, "INCIDENT_ID_REQUIRED");
        }
        if (key.state() != State.ACTIVE) {
            return new Decision(false, "INVALID_STATE_TRANSITION");
        }
        return new Decision(true, "SUSPEND_REQUEST_ALLOWED");
    }

    static void show(String label, Decision result) {
        System.out.println(label + ": " + result.allowed()
                + " / " + result.reason());
    }

    public static void main(String[] args) {
        Actor securityAdmin = new Actor(
                "security-admin-1", Role.SECURITY_ADMINISTRATOR,
                "tenant-42");
        Actor keyOwner = new Actor(
                "billing-owner", Role.KEY_OWNER, "tenant-42");
        Actor billingService = new Actor(
                "billing-service", Role.CRYPTO_WORKLOAD, "tenant-42");
        Actor otherTenantService = new Actor(
                "other-service", Role.CRYPTO_WORKLOAD, "tenant-OTHER");

        KeyInfo signingKey = new KeyInfo(
                "billing-sign-v3", 3, "tenant-42", "BILLING_SIGNATURE",
                State.ACTIVE, Storage.HSM, false,
                Set.of(CryptoOperation.SIGN));

        show("Billing service Sign",
                authorizeCrypto(billingService, signingKey,
                        CryptoOperation.SIGN, true, true));
        show("Security administrator Sign",
                authorizeCrypto(securityAdmin, signingKey,
                        CryptoOperation.SIGN, true, true));
        show("Other tenant Sign",
                authorizeCrypto(otherTenantService, signingKey,
                        CryptoOperation.SIGN, true, true));
        show("Wrong crypto operation",
                authorizeCrypto(billingService, signingKey,
                        CryptoOperation.DECRYPT, true, true));

        show("Admin self-approval",
                reviewHighRiskChange(securityAdmin, securityAdmin,
                        signingKey, AdminAction.GRANT_USE,
                        "SEC-123", false));
        show("Independent approval",
                reviewHighRiskChange(securityAdmin, keyOwner,
                        signingKey, AdminAction.GRANT_USE,
                        "SEC-123", false));
        show("Emergency suspend",
                reviewEmergencySuspend(
                        securityAdmin, signingKey, "INC-456"));

        KeyInfo suspended = new KeyInfo(
                signingKey.keyId(), signingKey.version(),
                signingKey.tenantId(), signingKey.purpose(),
                State.SUSPENDED, signingKey.storage(),
                signingKey.rawExportAllowed(),
                signingKey.allowedOperations());
        show("Sign after suspend",
                authorizeCrypto(billingService, suspended,
                        CryptoOperation.SIGN, true, true));
        show("Destroy without dependency review",
                reviewHighRiskChange(securityAdmin, keyOwner, suspended,
                        AdminAction.DESTROY, "SEC-789", false));
    }
}
~~~

Save as **SecurityAdministratorDemo.java** and run with **JDK 17+**:

~~~bash
javac SecurityAdministratorDemo.java
java SecurityAdministratorDemo
~~~

Expected output:

~~~text
Billing service Sign: true / ALLOW_CRYPTO_OPERATION
Security administrator Sign: false / ADMIN_OR_OTHER_ROLE_NO_CRYPTO
Other tenant Sign: false / TENANT_OR_IAM_DENIED
Wrong crypto operation: false / KEY_PURPOSE_DENIED
Admin self-approval: false / INDEPENDENT_APPROVAL_REQUIRED
Independent approval: true / APPROVED_FOR_IMPLEMENTATION
Emergency suspend: true / SUSPEND_REQUEST_ALLOWED
Sign after suspend: false / KEY_NOT_ACTIVE
Destroy without dependency review: false / DEPENDENCIES_OR_STATE_DENIED
~~~

### 9.1. What the demo proves

- **Security admin is an administrative role**, lacking default Sign permission.
- **Even when a caller claims IAM authorization**, tenant and role must still match in this model.
- **Purpose-specific operations** do not automatically cross from Sign to Decrypt.
- **Self-approval** is denied; a distinct Key owner is required to review the proposal.
- **Suspended** blocks cryptographic operations in a fail-closed model.
- **Destroy** can proceed through workflow only after dependency review and appropriate state.

### 9.2. What the demo does not yet guarantee in production

1. **No real identity verification:** principalId/role/tenantId are plain passed inputs. Provider identities, token validation, and session security must be implemented separately.
2. **No real IAM/KMS:** no actual KeyPolicy, Grant, Sign, or Destroy calls occur. Returning **APPROVED_FOR_IMPLEMENTATION** only indicates the request satisfies demo rules.
3. **No organizational guarantee of independent four-eyes:** two distinct principalId strings could still be controlled by one person. Real identity systems and independence checks are required.
4. **No persistence/concurrency:** distributed state and policy require revisions, event ordering, transactions, and concurrency protection.
5. **No workload attestation or token scoping:** a workload permitted to Sign must still verify business rules so it does not sign unintended payloads.
6. **No durable audit:** production must log changes and usage to an independent sink; the demo only prints check results.
7. **Decrypt-only/verify-only not handled:** Retired/Suspended/Compromised states have policy-specific rules that must not be loosened casually.
8. **Cannot block already-exported secrets:** local DEKs, session keys, or private keys outside KMS may remain usable even when the original key is Suspended.
9. **Storage policy illustrates critical signing keys only:** do not blindly apply identical non-exportable/operation rules to every DEK, public key, or HMAC key.
10. **Not a substitute for security testing:** verify data-plane enforcement, direct API bypasses, key versions, audits, backups, and incident response.

## 10. Incident response: what does the security administrator do during a key incident?

A security administrator must help the organization answer **which keys or usage permissions are affected, what emergency actions are required, who owns recovery, and what evidence proves the incident is resolved**. Never simply swap an alias or create a new key and declare victory.

### 10.1. Scenario A: Workload credential with Unwrap permission is exposed

Suppose **Customer Data Service** uses KMS to Unwrap DEKs and decrypt with AES-GCM. Service credentials are found inside an unauthorized repository.

**Illustrative runbook:**

1. **Open incident:** record incident ID, detection timestamp, key IDs/versions, tenants, and affected service identity.
2. **Isolate credentials:** revoke tokens/credentials, disable associated role grants, or suspend the workload per risk level. If temporarily blocking the KMS key is needed, assess impact on data and services.
3. **Review audits:** inspect Decrypt/Unwrap calls, request IDs, principals, key references, and the suspicious window. Never load raw keys or plaintext into investigative systems.
4. **Check exported material:** determine which plaintext DEKs were issued, cache TTLs, instance counts, and whether an adversary could have collected ciphertexts.
5. **Contain blast radius:** narrow grants by tenant, purpose, and key version; protect other workloads sharing the role.
6. **Select migration:** if only credentials leaked with no evidence of DEK exfiltration, remediate per risk; if **DEKs were exposed**, evaluate rotating DEKs and re-encrypting data.
7. **Recover:** issue fresh appropriately scoped identities/credentials, run allow/deny tests, restore traffic under monitoring.
8. **Post-incident review:** review root cause, IAM design, cache policy, anomaly detection, and improvement plan.

**Rewrapping DEKs with a new KEK does not remediate exposed plaintext DEKs.** The security administrator must coordinate with the key owner to decide data impact and re-encryption scope.

### 10.2. Scenario B: Private signing key suspected of unauthorized export

Suppose a JWT signing private key is suspected of being exported from an HSM or an old PEM file is found inside a CI artifact.

- **Immediately:** identify key ID/version and trust status, stop new Sign calls on the affected path, and revoke at-risk credentials.
- **Investigate:** was key material actually exported, or was Sign permission abused? Which signatures/tokens could have been generated?
- **Replace key:** generate a new signing key in an approved provider; never reuse the old seed or private key.
- **Update verifiers:** issuer policy, JWKS, certificate/trust chain, cache durations, token revocation, and session invalidation.
- **Handle history:** pre-incident signatures **do not automatically lose mathematical validity**, yet trust acceptance depends on timestamps, evidence, revocation policy, and business/legal requirements.
- **Review:** separate CI artifact read access from production permissions, inspect secret scanning, and check key export controls.

**Merely disabling Sign in KMS does not stop offline signing if the adversary already holds the private key.** The security administrator must address **trust distribution** and issued tokens/sessions, not just KMS state.

### 10.3. Scenario C: Key loss or KMS unavailability

Availability incidents **differ** from secret compromise incidents. If KMS becomes unavailable:

- Never invent a **default DEK** or hardcode a fallback KEK in code.
- Identify **key/version and ciphertext dependencies** to avoid using the wrong key.
- Execute approved **HA/DR, replication, or secure backup/restore**; keep restore rights separated from data reading rights.
- If rotations occurred and only a new alias was stored, verify historical decryption using actual key references.
- Avoid **destroying keys** simply because they show zero traffic; an infrequently used key may still be needed for multi-year archives.
- For emergency recovery, enforce **scope, approval, TTL, and auditing** even under service restoration pressure.

**Never cite availability to bypass secrecy or IAM.** The security administrator must balance **confidentiality, integrity, and availability** using pre-tested procedures.

## 11. Auditing and measuring effectiveness

The security administrator's role does not end once policies are deployed. **Audit evidence** must suffice to independently reconstruct *who changed permissions, why, when the change took effect, who used the key, and what happened*.

### 11.1. Events to record

| Event | Essential metadata | Must not record |
|---|---|---|
| **Create/ImportKey** | actor, key ID/version, key purpose, tenant, provider, approval | Raw key bytes, private-key seed |
| **Grant/Revoke** | principal, scope, operation, ticket, approver, policy revision | Secret credentials/tokens |
| **Sign/Decrypt/Unwrap** | principal, key ref, operation, tenant, request ID, result | Plaintext, DEK, sensitive payloads |
| **Rotate/AliasChange** | old/new reference, owner, effective time, migration status | Raw KEK/DEK |
| **Suspend/Disable** | incident/reason, actor, state revision, effective region | Private key, root secret |
| **Backup/Restore** | security domain, approval, provider outcome, restore-test ID | Raw backup secret unless contractually mandated |
| **DestroyKey** | dependency review, legal/retention status, approvals, provider evidence | Destroyed material or invalid copies |
| **BreakGlassActivation** | actor, approvers, key scope, TTL, actions, post-review | Emergency support secrets |

Audit logs must have **integrity, access controls, and retention** independent of anyone who can modify key policies. A security administrator or operator must not be able to **delete/alter their own traces** undetected.

### 11.2. Audit metadata is not completely harmless

Key IDs, tenant IDs, environment names, customer names, or resource paths can reveal operational structure and customer information. Logs must be protected by IAM and appropriate retention while minimizing unnecessary PII. In multi-tenant systems, **an auditor authorized to read metadata** does not automatically gain access to every tenant's sensitive data.

### 11.3. Suggested operational metrics

- **Count of keys lacking owner/purpose/cryptoperiod** in inventory.
- **Count of service roles with Decrypt/Sign/Unwrap permissions broader** than approved scope.
- **Percentage of key policy changes backed by a ticket, independent approver, and audit event**.
- **Count of production keys in improper states** or overdue for rotation.
- **Count of break-glass activations**, their scope/TTL, and post-event review completion rate.
- **Count of out-of-policy raw key exports or key backups** detected.
- **Count of keys with missing version mappings or alias drift** between registry and KMS.
- **Count of successful restore tests** using sample data and exact key versions.
- **Time to detect and revoke compromised credentials holding sign/decrypt rights** during incidents.
- **Count of stale unused permissions** and progress toward least-privilege revocation.

Metrics must be interpreted alongside **risk and coverage**. For example, "zero KeyExport audit events" does not prove a private key isn't sitting in Git or backups; external surfaces outside the provider must also be checked.

## 12. Threat model: when the security administrator role is poorly designed

| Mistake | Risk | Mitigation |
|---|---|---|
| Sharing one admin account across multiple people | No accountability; compromised credential has wide impact | Individual/workload identities, MFA, and auditing |
| Security admin self-grants **Decrypt** and self-approves | Breaks SoD, unauthorized customer data access | Independent approval, permission boundary, detection |
| Admin can **delete their own audit logs** | Loss of forensic evidence | Independent audit store, immutable/append-only by design |
| Managing policies only through a UI | Callers can bypass the UI and call KMS directly | Enforcement at KMS/HSM/crypto gateway |
| Sign permissions unbound from business checks | Compromised workload becomes a signing oracle | Business authorization, scope, rate limits, and auditing |
| Tenant-wide/prod-wide Unwrap permission | Cross-tenant exposure, confused deputy | Fine-grained grants, resource authorization |
| Storing only aliases without key versions | Rotation breaks historical decryption/verification | Immutable key references, migration plan |
| Key material in Git, images, or logs | Secrets copied outside KMS/HSM | No raw export; secret scanning and rotation on exposure |
| Caching plaintext DEKs too long | Revocation does not block offline usage | TTL, invalidation, workload shutdown |
| Reusing nonces with AES-GCM keys | Loss of confidentiality/integrity despite strong IAM | Nonce uniqueness per DEK, invocation limits |
| HKDF root granting arbitrary DeriveKey context | Keys for other tenants can be derived | Context allowlist, authenticated tenant, key hierarchy |
| Break-glass without expiration or auditing | "Exceptions" become permanent privileges | TTL, scope, approval, and post-incident review |
| Destroying KEK before archive rewrap/decrypt | Unrecoverable data loss | Dependency inventory, backup/restore drills |
| Rewrapping an exposed DEK and treating it as safe | Adversary still holds plaintext DEK | Evaluate DEK replacement, re-encryption, incident scope |
| Only disabling KMS when private key was exported | Adversary still signs offline | Revoke trust, rotate keys, revoke tokens/sessions |
| Unmonitored centralized admin rights | One credential holds system-wide blast radius | Hierarchy by environment/tenant, SoD, alerting |
| Altering role bindings during KMS outage as a "temporary fix" | Fail-open, lost boundaries and audits | Controlled recovery, never bypass KMS policies |
| Failing to review access after staff role changes | Lingering privileges | JML lifecycle, periodic access reviews, revocation |

**The security administrator is also a subject requiring controls.** The goal is not "blindly trusting admins," but minimizing blast radius if an administrative account, person, or automation is compromised or makes a mistake.

## 13. Case study: multi-tenant platform and an improper permission request

Suppose a system includes **Payment Service**, **Identity Service**, **Customer Data Service**, **Security Admin Console**, **KMS**, and **SIEM/Audit**. An engineer requests granting Customer Data Service permission to **Decrypt all production KEKs** to quickly clear a backlog.

### 13.1. Unsafe design

~~~text
role=customer-data-svc
allow=["kms:Decrypt", "kms:Unwrap", "kms:ManageKey"]
resources=["*"]

Request applied immediately by admin.
No key owner review.
No ticket or key version recorded.
~~~

Issues:

1. **Resources="*"** expands blast radius to unrelated tenants and services.
2. **ManageKey** is unnecessary for a data-decrypting workload.
3. Caller-supplied key IDs could let the service access records belonging to unauthorized tenants.
4. Without proper approval/audit, it is unclear who accepted the risk.
5. If credentials are stolen, an adversary gains a broad Decrypt/Unwrap path despite non-exportable KEKs.

### 13.2. Security administrator's proposed flow

1. **Gather requirements:** identify which tenants, data, volume, duration, and owners the backlog covers.
2. **Architecture review:** check whether per-record Unwrap is needed or a dedicated service with resource constraints fits better.
3. **Least-privilege policy:** restrict to approved tenant key references/versions, needed operations, and effective window.
4. **Independent Key owner approval:** data/key owner confirms business scope; security administrator verifies rules and SoD.
5. **Provisioning via automation:** update versioned KMS policies/grants without handing raw KEKs/DEKs to ops.
6. **Negative tests:** verify the workload is denied for other tenants' keys, wrong purposes, Export, Destroy, and stale versions.
7. **Audit:** record request, approval, policy diff, key ID/version, data-plane usage, and outcomes.
8. **Operations:** govern AES-GCM nonces, DEK cache TTL, and performance without spawning extra key copies to "avoid KMS calls."
9. **Expiry/review:** automatically revoke temporary privileges after the backlog completes, reconcile grants, and retain evidence.
10. **Response:** if unexpected Decrypt calls appear, suspend credentials or keys per runbook, contain scope, and assess data impact.

### 13.3. Desired outcome

The backlog is cleared without **granting excessive admin or decryption privileges**, while maintaining proof of who approved permissions and which key versions were used. When KEK/DEK rotation or incident response is needed, inventory and audits pinpoint exact **datasets, workloads, and key dependencies**.

**Limitation:** This example does not prescribe a specific IAM configuration. Every provider differs on resource semantics, aliases, key versions, encryption contexts, and grants. Test against the real provider before deployment rather than relying solely on pseudo-policy files or Java code.

## 14. Security administrator's pre-production checklist

1. **Ownership:** Does each key family/version have an explicit key owner, security administrator, operator, and incident contact?
2. **RACI:** Who requests, approves, deploys, uses, audits, and destroys keys? Can anyone self-approve?
3. **Identity:** Do users/workloads have distinct identities with strong authentication, avoiding shared super-admin credentials?
4. **Least privilege:** Are grants restricted by keyRef/version, environment, tenant, purpose, operation, TTL, and resource?
5. **Separation of duties:** Are policy administration permissions separated from raw key export, Sign/Decrypt, and audit deletion?
6. **Key generation:** Are algorithms, entropy sources, providers, key sizes, and key purposes approved?
7. **Storage:** Are roots/KEKs/private keys held in approved KMS/HSM where appropriate, with verified export controls and backup domains?
8. **DEK/cache:** Are wrapped DEKs stored properly, and do in-memory plaintext DEKs have scope/TTL/cleanup and dump limits?
9. **AAD/nonce:** Does AES-GCM enforce unique nonces per DEK and bind AAD/metadata properly?
10. **Signing:** Are public keys published from trusted sources, with plans for JWKS/certificate rotation and trust policies?
11. **KDF:** Does DeriveKey prevent callers from choosing arbitrary tenants/purposes or unauthorized root secrets?
12. **Lifecycle states:** Do Active, Suspended, Retired, Compromised, and Destroyed have clear operation policies and effective times?
13. **Rotation:** Do DEK, KEK, signing, HMAC, and root keys have suitable migration, versioning, and dependency reviews?
14. **Audit:** Are actor, approver, key ID/version, operation, decision, reason, and ticket logged without raw secrets?
15. **Independent auditor:** Can auditors reconcile records without signing/decrypting or altering logs?
16. **Break-glass:** Does it enforce approvals, tight scope, expiration, alerts, and post-use review?
17. **DR/recovery:** Are backup/restore tested, and are retention and key material destruction controlled?
18. **Incident response:** Are runbooks ready for credential leaks, key compromise, API abuse, nonce reuse, and KMS outages?
19. **Policy drift:** Are key registries, KMS/HSM states, aliases/grants, and active workloads reconciled?
20. **Negative tests:** Have tests verified blocking admin self-Sign, wrong-key workload calls, cross-tenant calls, and direct API bypasses?

### Self-check questions

**Q1.** Is the security administrator always allowed to view raw private keys and decrypt all data?

**Answer:** **No.** Administering security policies is distinct from using key material. Executing Sign/Decrypt/Export requires separate authorization and least privilege.

**Q2.** If KMS keeps a private key non-exportable, can workload Sign authorization checks be skipped?

**Answer:** **No.** Callers could still ask KMS to sign unauthorized payloads. IAM, business authorization, purpose checks, rate limits, and auditing remain necessary.

**Q3.** Should a key owner propose, self-approve, and deploy production Decrypt permissions?

**Answer:** **No.** High-risk permissions require separation of duties and independent approval per policy to reduce abuse and misjudgment.

**Q4.** Does dual control mean splitting a KEK into two halves?

**Answer:** **No.** Dual control requires multiple parties to participate in a decision or operation; split knowledge is a specific method of dividing knowledge of a secret.

**Q5.** If the security administrator changes a KEK's state to SUSPENDED, do plaintext DEKs cached in the JVM disappear automatically?

**Answer:** **No.** Cache TTL/invalidation, sessions/workloads, and external copies must be managed. True state enforcement boundaries must be understood.

**Q6.** Does rewrapping an exposed DEK with a new KEK make the DEK safe again?

**Answer:** **No.** The adversary still holds the exposed DEK; replacing the DEK, re-encrypting data, and assessing affected ciphertexts are necessary.

**Q7.** Why must a security administrator care about AES-GCM nonces even without directly encrypting data?

**Answer:** Because policies on cryptoperiod, key usage limits, and multi-instance architecture directly affect nonce collision risk. Nonce sources and uniqueness strategies must be governed at the application/protocol layer.

**Q8.** An Ed25519 signature still verifies successfully after its private key was suspended. Can we conclude the signing event is legitimate?

**Answer:** **No.** Verification proves mathematical validity against the public key, whereas trust decisions depend on issuer, timestamps, key state, policy, and incident evidence.

**Q9.** Should an auditor with audit-log read access also be granted key policy administration rights "to inspect more easily"?

**Answer:** **Not by default.** Independent auditing requires restricting the ability to alter audited configurations. Appropriately scoped read-only access can be granted instead.

**Q10.** If a user supplies another tenant's key ID, is a service with broad IAM Unwrap permission safe to execute it immediately?

**Answer:** **No.** Tenant and resource permissions must be verified from trusted identity sources alongside purpose, key version, and caller authorization; never treat a key ID as an authorization token.

**Q11.** When KMS goes down, can a hardcoded raw KEK be used as a fallback to keep transactions flowing?

**Answer:** **No.** That creates a storage/IAM bypass and secret exposure. Approved, controlled, and audited HA/DR or recovery procedures are required.

**Q12.** Is issuing a YAML policy file enough to fulfill the security administrator's responsibilities?

**Answer:** **No.** Policies must be mapped and verified at KMS/HSM/crypto gateways, with negative tests, auditing, rotation, backup/restore, drift checks, and incident response.

**Core takeaway:** **The security administrator protects key management systems by governing policies, permissions, trust boundaries, lifecycle transitions, and audit evidence—not by holding permission to use every key.** Sound designs separate **security administrators, key owners, operators, workloads, and auditors**, enforce **least privilege, deny by default, independent approval, and controlled break-glass**, and enforce policies across KMS/HSM and applications. Only when combined with **envelope encryption, digital signatures, KDFs, rotation, backups, revocation, and key destruction** can an organization govern key material end-to-end and limit damage when incidents strike.
