# Separating Key Management and Key Usage Rights: Case Study on Cryptographic Duty Segregation and Key Lifecycle Protection

A SaaS platform stores financial reports for multiple tenants as encrypted objects. The implementation team uses a centralized key management system (KMS) and grants the `app-prod` account `Encrypt`, `Decrypt`, `GenerateDataKey`, `CreateKey`, `PutKeyPolicy`, `DisableKey`, and `ScheduleKeyDeletion` permissions. The initial rationale was that “the application needs key management to self-recover from errors.” Later, an export endpoint on `ReportWorker` is compromised. The attacker can not only call `Decrypt` on related data keys, but also **loosen the key policy, grant access to another principal, disable the key, or schedule key deletion**. A data-plane flaw suddenly turns into control over the entire lifecycle of cryptographic assets.

The weakness here does not lie solely in AES or HSM quality. It is an **improper permission coupling between the control plane and data plane**: an actor that **uses keys for business operations** must not inherently hold rights to **alter who can use the keys, the key lifecycle, or key protection policies**. Conversely, an operator managing metadata, rotation, and policies must not automatically hold the ability to decrypt all customer data or sign arbitrary transactions.

**Separating key management and key usage rights** is a secure design pattern that cleanly divides:

- **Key lifecycle and policy management:** creating, configuring, rotating via appropriate mechanisms, issuing/revoking grants, managing states, auditing, backup/restore, proposing destruction, and approving.
- **Business key usage:** performing `Encrypt/Decrypt`, `GenerateDataKey`, `Sign/Verify`, `Wrap/Unwrap`, or using private keys through APIs restricted by **workload, action, resource, tenant, purpose, key version, and context**.
- **Auditing/monitoring:** observing decisions and permission changes without inherently holding rights to read plaintext or edit policies.
- **Recovery/emergency:** authorized, time-bound, approved operations with independent trails—never turning “break-glass” accounts into permanent standing paths.

This lesson belongs to the **Case study secrets** chapter of the **Secure Design Principles** module (`SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). It applies **least privilege, secure defaults, defense in depth, fail secure, and separation of duties**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment. `SPECIAL_NOTE` for this lesson is empty, so no extra academic assumptions are added outside the topic. All systems, principals, policies, and code examples here are **simulated for learning**, not production-ready vendor configurations.

**Learning objectives:** distinguish key manager, key user, policy administrator, key custodian, auditor, and recovery operator roles; draw KMS/HSM/app/DB/CI trust boundaries; design a least-privilege matrix; understand envelope encryption, encryption context, and key lifecycles; evaluate tenant/workload/purpose controls; design role assumption, approvals, rotation, revocation, and emergency procedures; verify effective permissions and DENY effects; and write ADRs, runbooks, and test suites for key-misuse scenarios.

> **Core message:** A principal allowed to **use a key** is not thereby allowed to **administer the key**. A principal allowed to **administer key policies** is likewise not inherently allowed to **decrypt data**. Yet separating role names on paper is insufficient if one role can edit policies to grant usage rights to itself.

## 1. Case Study: One Account Both Using and Administering Keys

### 1.1. Context

`VaultLedger` is a simulated SaaS serving three tenants: `Aster`, `Birch`, and `Cedar`. The platform contains:

- `PublicAPI`, `ReportService`, `PaymentService`, `ExportWorker`, and `BackupWorker`.
- `TenantRegistry`, `PolicyService`, `JobRegistry`, and `AuditCollector`.
- `ObjectStore`, `MetadataDB`, `BackupVault`, `KMS/HSM`, and `SecretsManager`.
- `BuildRunner`, `ReleasePromoter`, `KeyAdministrator`, `SecurityApprover`, and `RecoveryOperator`.
- Approved external recipients authorized to receive exported reports.

Reports are encrypted using the **envelope encryption** pattern: each object has a data encryption key (DEK) encrypting its content, while a key encryption key (KEK) is protected by KMS or used to wrap DEKs. KMS evaluates key policies/IAM grants to decide which principals may invoke KEK operations.

### 1.2. Initial Design

```text
IAM principal: app-prod
    Encrypt                   ALLOW
    Decrypt                   ALLOW
    GenerateDataKey           ALLOW
    CreateKey                 ALLOW
    PutKeyPolicy              ALLOW
    CreateGrant               ALLOW
    DisableKey                ALLOW
    ScheduleKeyDeletion       ALLOW
    ReadAllSecrets            ALLOW

Used by: API, ReportWorker, ExportWorker, BackupWorker, CI deploy step.
```

These are **simulated permissions**. Real API names vary across platforms; operations such as importing key material, rotating, replicating keys, or restoring have distinct semantics. What matters is that **the same principal holds both data-plane and control-plane rights**, plus related secrets/CI rights.

### 1.3. Hypothetical Incident

An unexpectedly formatted input file leads to container execution compromise in `ReportWorker`. From the runtime environment, the attacker can:

1. Use `app-prod` workload credentials to call KMS decrypt on ciphertexts/contexts insufficiently constrained by policy.
2. Edit key policies or create grants giving permissions to another identity, establishing persistence.
3. Use the key to decrypt DEKs of another tenant's objects when DB/object authorization is also overly broad.
4. Disable or schedule deletion of keys shared across tenants, causing outages or risking unrecoverability.
5. Use secrets readable by `app-prod` to call vendors or access other systems.
6. Exfiltrate data over an outbound route lacking recipient/purpose policies.

Not every step succeeds automatically on every KMS vendor: providers may enforce key policies, permission boundaries, guardrails, and deletion waiting periods. **This case assumes configuration permitted those actions** to analyze flawed design. Actual impact must be proven via **effective permissions, resource owners, key states, and telemetry**.

### 1.4. Consequences by CIA

| Asset | Confidentiality | Integrity | Availability |
|---|---|---|---|
| Tenant reports | Exposes plaintext if ciphertext/DEK paths exist | Alters or replaces objects if storage rights are broad | Undecryptable if key is disabled/deleted |
| Payment signing key | Can sign unauthorized transactions if misused | Forged authorizations/signatures | Cannot sign legitimate transactions when key unavailable |
| Secrets/vendor credentials | Secret leakage and expanded access | Altered configs/recipients | Vendor revocation/rate-limiting |
| Backup and recovery keys | Reads sensitive snapshots | Restores wrong versions or alters retention | Unrecoverable backups |
| Audit trail | Exposes identifiers/metadata | Masks or prevents actor attribution | Difficult incident verification |

### 1.5. Root-Cause Analysis

The flaw is a **failure of separation of duties and least privilege**. `app-prod` only needed cryptographic operations for authorized jobs, yet held rights to **modify the authorization conditions themselves**, disable/delete keys, and read out-of-scope secrets. KMS enforced its configured policy faithfully; **the flawed policy** turned KMS into the attacker's instrument.

## 2. Distinguishing Key Manager, Key User, Policy Administrator, and Auditor

The term “key admin” is easily misunderstood. Some systems use it for metadata/rotation management, while others include `Decrypt` or `Sign`; always inspect **effective API permissions** rather than trusting role names.

| Logical role | Primary responsibility | Permissions never granted by default |
|---|---|---|
| **Key user / cryptographic consumer** | Use keys per approved action/tenant/job | `PutKeyPolicy`, `DisableKey`, `ScheduleKeyDeletion`, key-material export |
| **Key lifecycle operator** | Create/rotate keys, track state and cryptoperiods | Bulk decrypt customer data, sign payments |
| **Key policy administrator** | Propose/apply policies post-approval | Self-granting `Decrypt/Sign` without guardrails |
| **Key custodian/quorum member** | Hold key shares, approve sensitive imports/recovery | Unilaterally combining shares/recovering |
| **Business crypto broker** | Accept typed requests and invoke KMS for valid jobs | Managing trust roots or altering domain authorization |
| **Domain/data owner** | Define tenants, purposes, permissions, and valid data | Unilaterally editing KMS key policies without authorization |
| **Security reviewer/approver** | Review privilege deltas, emergency grants, rotations/deletions | Should not be a service runtime principal |
| **Auditor/detector** | View events/versions/policy diffs, detect anomalies | Reading raw plaintext or editing audits |
| **Recovery operator** | Execute scoped/approved restores | Deleting retention or granting permanent decrypt |

### Three Distinct Levels of Authority

- **Permitted to request key usage:** KMS authz and workload credentials at the crypto boundary.
- **Permitted to access plaintext:** Domain/data authorization, ciphertext/DEK access, key usage, and output channels must all allow it.
- **Permitted to change who has access:** Control-plane IAM/key policies/role grants, typically requiring **privilege review and independent approval**.

A key user holding `Decrypt` without ciphertext or encrypted DEKs can still be bounded by data controls. Conversely, full object access plus unrestricted `Decrypt` collapses the confidentiality boundary. **KMS authn does not automatically verify tenant ownership unless policy/context binding is properly built.**

## 3. DFD: Data, Cryptographic, and Governance Boundaries

```mermaid
flowchart TD
    U["Tenant user / service caller"] --> GW["Gateway: authenticate client"]
    GW --> API["ReportService: resource/tenant PEP"]
    API --> REG["Trusted tenant/resource/job registry"]
    API --> BROKER["Crypto broker: typed operation + policy"]
    BROKER --> KMS["KMS/HSM: key usage enforcement"]
    API --> OBJ[("ObjectStore: ciphertext + wrapped DEK")]
    KMS -.-> AUD[("Safe KMS audit events")]
    API -.-> AUD
    BROKER -.-> AUD
    ADMIN["Key lifecycle operator"] --> CTRL["Protected key management control plane"]
    APPROVER["Independent security approver"] --> CTRL
    CTRL --> KMS
    CTRL --> KEYREG[("Key registry/version/tenant mapping")]
    REC["Recovery operator + approved grant"] --> RECOV["Controlled restore broker"]
    RECOV --> KMS
    RECOV --> BACKUP[("Immutable backup")]
    CI["Reviewed IaC/release pipeline"] --> CTRL
    EGRESS["Egress recipient broker"] --> EXT["Approved recipient"]
    API --> EGRESS
```

### Boundaries to Protect

1. **Client → ReportService:** request-supplied user/tenant/resource IDs never prove read authorization.
2. **Service → Crypto broker:** workload identity and action/purpose must be verified; request data is not authority.
3. **Crypto broker → KMS:** KMS key policies accept only authorized broker/service principals for exact operations/contexts.
4. **Service → ObjectStore:** ciphertexts, wrapped DEKs, object owners, and metadata can be sensitive; enforce data PEPs and storage ACLs.
5. **Control plane → KMS:** create/rotate/update policy/disable/schedule-delete are **administrative rights**, never given to services parsing customer input.
6. **Approval → Control plane:** an approver or operator must not alter guardrails and self-approve.
7. **KMS → Audit:** security events capture source/principal/key version/result, never plaintext keys or secrets.
8. **Backup/DR → KMS:** recovering old ciphertexts requires valid key versions and approvals; key deletion can break recoverability.
9. **Service → Egress:** authorized access to plaintext does not permit sending it to arbitrary domains/recipients.
10. **CI → IAM/KMS config:** build/deploy runners need trust-zone separation and policy-as-code gates.

### Two Parallel Authority Paths

```text
Data plane:
  verified user/job -> data/resource PEP -> allowed ciphertext
  -> scoped crypto broker -> KMS usage -> authorized plaintext

Control plane:
  approved change request -> SoD/security review -> key policy/rotation
  -> independent runtime validation -> audit and reconciliation
```

Never let data-plane workloads **call control-plane APIs directly** to widen their own usage rights. Likewise, never let key administrators use an admin command to “test decrypt” customer data outside authorized workflows.

## 4. Threat Model by Actor and STRIDE

### Threat Actors

| Actor | Capability | Primary risk |
|---|---|---|
| Authenticated tenant user | Submits object IDs, export jobs, request payloads | BOLA, crypto broker abuse, key oracle |
| Compromised ReportWorker | Holds runtime process identity and network access | Bulk decrypt, privilege escalation if role is broad |
| Privileged KMS policy operator | Can modify grants/policies | Self-granting crypto rights, covert access |
| Compromised CI runner/dependency | Executes code inside build/release boundary | IAM trust abuse, key policy tampering |
| Insider/auditor | Accesses metadata/security logs | Information disclosure or hiding changes |
| Backup/recovery operator | Accesses snapshots and recovery workflows | Unauthorized restores, obsolete data revival |
| External vendor | Receives data/requests, sends callbacks | Exfiltration, content tampering, replay |
| Cloud/cluster administrator | Manipulates IAM/workload bindings | Impersonating key users or policy admins |

### Specific STRIDE Scenarios

| Category | Misuse case | Control |
|---|---|---|
| **Spoofing** | Worker self-declares `role=key-admin`, `tenant=Birch` | Verified peer/workload identity, tenant registry |
| **Tampering** | Alters key policy, encryption context, grant version, wrapped DEK metadata | Protected changes, authentic data bindings |
| **Repudiation** | One shared principal both edits policies and decrypts | Distinct identities + independent audits |
| **Information disclosure** | Bulk decrypt via `Decrypt(anyCiphertext)` | Operation/resource/context scoping and data PEP |
| **Denial of Service** | Disables/schedules deletion of active keys, rate-limits KMS | Zero delete rights for apps; recovery plans/quotas |
| **Elevation of privilege** | Key manager self-grants `Decrypt` or alters trust policies | SoD, permission boundaries, policy guardrails |

### Do Not Assume HSMs Solve Everything

HSM/KMS can keep key material non-exportable, enforce APIs, and log audits, yet a principal permitted to call `Decrypt` or `Sign` can abuse **cryptographic operations** to extract plaintext or forge signatures without exporting raw key material. **Non-exportable key ≠ non-abusable key.** Constrain **who invokes which operation, on which data/purpose, how often, and under which workflow**.

## 5. Security Invariants: What Must Always Hold

The `KS-xx` codes below are **internal invariants for this case study**, not clauses of an official standard or vendor KMS API.

> **KS-01 — Distinct duties:** Runtime key users hold no permissions to create/edit key policies, issue arbitrary grants, disable keys, or schedule deletion.

> **KS-02 — No implicit decryption for administrators:** Lifecycle/policy admin roles do not inherently hold `Decrypt/Unwrap/Sign` or customer-data read rights.

> **KS-03 — Prevent self-grant escalation:** Key policy administrators cannot self-grant key usage rights outside independent workflows/guardrails.

> **KS-04 — Authentic workload identity:** KMS/crypto brokers verify principal, environment, issuer, and audience, never trusting self-declared role/tenant headers.

> **KS-05 — Key-purpose separation:** Encryption, signing, authentication, and wrapping keys have distinct valid scopes/usages; never reuse one key for all purposes.

> **KS-06 — Tenant/resource binding:** Every sensitive crypto operation binds to a verified tenant, key reference, object owner, purpose, and job/actor.

> **KS-07 — Data-plane defense in depth:** Data services, object stores, and crypto brokers all enforce PEPs; a `Decrypt` Permit does not authorize export.

> **KS-08 — Minimal key access:** Services hold only needed operations and key aliases/versions, never organization/account-wide wildcards.

> **KS-09 — Key lifecycle integrity:** Create, activate, rotate, disable, revoke, delete, and restore require owners, evidence, approvals, and risk-matched guardrails.

> **KS-10 — Safe rotation and cryptoperiod:** Version transitions and key rollovers are controlled so they never abruptly break decryption of still-needed data/backups.

> **KS-11 — Fail secure on unknown authority:** IAM/KMS/PDP outages or malformed contexts never become `ALLOW`, plaintext fallbacks, or shared root keys.

> **KS-12 — No forbidden effects:** DENY/expiry/revocation/timeouts produce zero plaintext outputs, out-of-scope ciphertexts, grants, signed outputs, key edits, or unauthorized transfers.

> **KS-13 — Segregated key custody:** Backup/recovery/deletion and cryptographic material custody enforce SoD/quorum when risk warrants.

> **KS-14 — Independent audit:** Critical crypto uses and key policy/lifecycle changes record verified actor/workload, action, `keyRef`/version, context, outcome, and audit-of-audit.

> **KS-15 — Metadata privacy:** Logs, telemetry, ciphertext metadata, wrapped DEKs, and key ARNs/aliases never expose raw key material, plaintext, or unneeded PII.

> **KS-16 — Independent revoke:** `ReportWorker` or a single tenant grant can be revoked without disabling unrelated services/tenants outside policy.

> **KS-17 — Protected CI/control plane:** Untrusted build/CI roles cannot edit key policies/trust roots, issue production grants, or access private key material.

> **KS-18 — Backups remain recoverable:** Rotation/deletion/restores must honor cryptographic dependencies, retention, legal holds, and DR contracts.

> **KS-19 — Bounded abuse:** Crypto brokers/KMS usage enforce quotas, cost/concurrency budgets, and anomaly detection for abnormal decrypt/sign calls.

> **KS-20 — Positive continuity:** Legitimate encryption, decryption, and signing flows remain within controlled SLOs; deny-all is not design success.

### Invariants Extend Beyond KMS Policies

If an app holds `kms:Decrypt` scoped to tenant Aster's key yet can read ciphertext from tenant Birch encrypted under the **same shared KEK**, KMS may still decrypt even though data rights fail. Conversely, a key admin lacking direct `Decrypt` who holds `PutKeyPolicy` to self-grant decrypt violates **KS-03**. Every invariant requires **at least one negative/fault test at the enforcement point**, a matching positive test, and bypass-path evidence.

## 6. Key Classification and Purpose Separation

Not every “key” shares the same properties. Some encrypt data, some sign documents, some authenticate sessions, and some wrap other keys. Permissions, lifecycle, backups, and revocation must match **key type and misuse impact**.

| Type | Purpose | Permitted crypto operations | Rights to separate |
|---|---|---|---|
| **KEK / KMS encryption key** | Protect DEKs, ciphertexts | Encrypt/Decrypt, Wrap/Unwrap, GenerateDataKey per platform | Create, policy/grant, disable/delete |
| **DEK / data key** | Encrypt object/row contents | Local runtime Encrypt/Decrypt | Generation, wrapped storage, plaintext zeroization, rotation |
| **Signing key** | Sign artifacts, documents, messages/transactions | Sign approved payloads/purposes | Key policy, import, rotation, export, revocation |
| **Verification key** | Verify signatures | Verify (often public) | Never implicitly grants signing rights |
| **MAC/HMAC key** | Compute/verify authentication tags | Generate/Verify MAC | Never repurposed arbitrarily for encrypt/sign |
| **TLS private key** | Authenticate peers/channels | TLS handshake/sign operations | Cert issuance/trust bundles/CA policies |
| **API key/secret** | System authentication credential | Authenticate at recipient | Issuance/rotation/access/revocation |
| **Database encryption key** | Storage/TDE or dedicated layer encryption | Provider-managed use | Storage admins never auto-hold data+key admin |
| **Backup/recovery key** | Restore snapshots, long-lived archives | Decrypt/unwrap inside recovery context | Delete/disable/restore authorization, retention |

### Never Use One Signing Key to “Sign Arbitrary Payloads”

If a service holds `Sign` on a transaction-signing private key, it can sign invalid business messages. HSMs know nothing of amounts, ownership, or SoD without a **business signing broker** validating payloads/intents. Separating **key management vs. signing use** requires **action-specific signing authorization**, not an unbounded `Sign(bytes)` API.

### Key Aliases Are Not Authorization Boundaries

Aliases help apps locate current keys across rotations. If policies grant `Decrypt` across **every key an alias might point to** or wildcard key IDs, a principal can decrypt beyond scope. Aliases can be repointed, so audit **who modifies aliases, alias-to-key mappings, key usage purposes, and resource-level authorization**. Some providers differ in key ID/alias semantics during decryption; never skip ciphertext/key context checks based on alias names.

### Cryptoperiods and Data Scope

Not every key needs identical TTLs/rotation. A KEK wrapping multi-year DEKs has different dependencies than a short-lived signing key. Classify **data lifetimes, compromise windows, legal holds, audit retention, performance, recovery constraints, and provider features** to design appropriate rotation plans, rewrap/re-encryption strategies, and version support.

## 7. Envelope Encryption and Controlling Plaintext Access

Envelope encryption reduces KMS calls per byte of data. Rather than sending huge reports through KMS, apps encrypt objects with a **random DEK**, while KMS generates/wraps the DEK under a KEK. Plaintext DEKs should exist only as long as required and be handled within runtime capabilities.

### Data Write Flow

```mermaid
sequenceDiagram
    participant A as ReportService / authorized workload
    participant P as Tenant + resource PEP
    participant K as KMS using scoped KEK
    participant O as Object storage
    A->>P: Can create report for tenant A?
    P-->>A: Verified job/tenant/purpose
    A->>K: GenerateDataKey with verified context
    K-->>A: Plaintext DEK + wrapped DEK
    A->>A: AEAD encrypt content, bind metadata as AAD
    A->>O: Store ciphertext, wrapped DEK, keyRef/version, metadata
    A->>A: Release/zeroize DEK when possible
```

### Data Read Flow

```mermaid
sequenceDiagram
    participant U as Verified reader
    participant S as ReportService
    participant P as Domain PEP / registry
    participant O as Object storage
    participant K as KMS
    U->>S: Read reportRef
    S->>P: Verify owner, tenant, purpose and reader
    P-->>S: Permit projection for current resource
    S->>O: Fetch ciphertext + wrapped DEK
    O-->>S: Authorized encrypted envelope
    S->>K: Unwrap/Decrypt data key with trusted context
    K-->>S: Plaintext DEK via protected channel
    S->>S: AEAD verify tag and decrypt required projection
    S-->>U: Authorized response, no secret leakage
```

### Three Simultaneous Control Layers

1. **Data authorization:** may the requester access this report/tenant/fields? Enforced at domain PEP and object store.
2. **Key usage authorization:** may the runtime service invoke the right KEK and operation with a valid context?
3. **Output authorization:** may plaintext be returned to the requester or sent to a specific recipient?

Checking only layer 2 lets KMS decrypt an object for an unauthorized user. Checking only layer 1 while the service holds `Decrypt(anyKey)` and DB root lets a compromised runtime cross boundaries. Dropping layer 3 lets an export send valid tenant data to an unapproved recipient.

### AEAD and Encryption Context

Under authenticated encryption (AEAD), binding metadata belongs in **Additional Authenticated Data (AAD)** per protocol. KMS may also support **encryption context** on certain keys/APIs. Both require **versioned schemas, trusted data sources, canonicalization, and exact matching**. Never let clients pick `tenant=B` in an encryption context and treat that as ownership.

**Encryption context is not a secret.** It can surface in KMS audit metadata, so keep raw PII/passwords/tokens out of it. A `tenantRef` context helps only if the service verifies the tenant beforehand and KMS policy enforces the context where appropriate.

### Key Rotation Does Not Automatically Re-Decrypt All Objects

Some KMS rotation modes retain historical key versions to decrypt old ciphertexts; other use cases demand **rewrapping DEKs**, **re-encrypting data**, or **migrating key references**. Each differs in cost, recoverability, and post-revocation effectiveness. Never claim “rotating keys prevents old data from being decrypted with the exposed key” if old ciphertexts/DEKs remain accessible.

## 8. Designing Authorization by Key, Operation, Tenant, and Context

Multi-tenant systems must avoid giving `svc-report` account-wide `Decrypt` and relying on client-supplied `tenantId`. Choose granularity by risk: per data classification, per service purpose, per tenant, per region, or paired with a resource-level broker.

### Baseline Permission Matrix

| Principal | Permitted keys/actions | Disallowed |
|---|---|---|
| `svc-report-ingest` | Generate/Encrypt for scoped report/tenant job | Bulk decrypt, edit key policy, delete |
| `svc-report-view` | Decrypt reports matching verified reader/tenant/projection | Decrypt backups or payment signing keys |
| `svc-report-export` | Unwrap matching job + approved recipient | Arbitrary decrypt, alias rewrites, wildcard egress |
| `svc-payment-sign` | Sign approved payment intent | Decrypt customer reports, arbitrary signing |
| `svc-backup-writer` | Encrypt/GenerateDataKey for scoped backup target | Decrypt/restore/delete keys |
| `svc-recovery-broker` | Scoped Decrypt for approved restore case | KMS root policies, self-approval, arbitrary export |
| `key-lifecycle-operator` | Create, configure, rotate per process | Decrypt/sign customer payloads |
| `key-policy-admin` | Propose/apply policies via protected workflow | Self-grant, unilateral disable/delete |
| `security-auditor` | Read selected key metadata/audits | Decrypt, sign, alter policies |
| `ci-untrusted-builder` | Build/test using fake keys | Production KMS use/policies and secrets |
| `release-promoter` | Deploy approved artifacts/limited configs | Arbitrary key deletion or plaintext decryption |

### One Identity May Receive Only Subset APIs

Key usage does not require bundling `Encrypt`, `Decrypt`, and `GenerateDataKey`. For instance, `BackupWriter` only needs to **write encrypted snapshots**, not decrypt old ones. `ReportViewer` only needs scoped decryption, not policy rotation. Permission matrices must follow **workflows**, never bundling `kms:*` just to simplify SDK setup.

### Tenant Isolation: Per-Tenant Key vs. Shared Key?

| Option | Pros | Cons / risks |
|---|---|---|
| **One shared KEK across tenants** | Simple operations, fewer key resources | Misconfigured KMS context/policies or data PEP affects multiple tenants |
| **Per-tenant KEK** | Separates tenant rights/lifecycles; cleaner partitioned revocation | More keys, quotas/costs/rotation, mapping complexity |
| **Per-tenant+purpose KEK** | Separates report/payment/backup blast radii | Increases key counts, policy drift, DR overhead |
| **Per-account/region isolation** | Reduces shared trust/control plane for high assurance | Higher cost, replication/availability, operational friction |
| **Broker-scoped DEKs on shared KEK** | Flexible across many jobs | Broker becomes a large TCB; must enforce job/tenant and storage |

There is no “mandatory per-tenant key for every system.” Decide based on classification, threat model, regulatory/contractual rules, tenant count, revocation needs, quotas, SLOs, and isolation goals. More important is **who uses which key on which data**, and whether a compromised principal can bypass boundaries through another API.

### Never Take `keyRef` Directly from Clients

Anti-pattern: letting client-supplied `request.keyId` select the KMS key whenever the principal holds `Decrypt`. Safer approach: look up `keyRef` from an authoritative registry by resource/tenant/version; the backend verifies user/job rights before the crypto broker calls KMS.

### Egress and Data Minimization

A `ReportExporter` permitted to `Decrypt` a tenant's data still must not ship raw full tables to arbitrary vendors or the Internet. Exports require **field projection, recipient binding, purpose, expiry, byte/record caps, and audits**; egress brokers/network policies block unapproved destinations.

## 9. Real Separation of Duties: Blocking Self-Grant Loops

The hardest problem is not splitting `KeyUser` and `KeyAdmin` in a table. It is: **can the admin modify roles/trusts/policies to gain `Decrypt`?** If so, separation remains purely cosmetic.

### Typical Escalation Path

```text
PolicyAdmin: cannot call KMS Decrypt today
PolicyAdmin: can edit key policy freely
PolicyAdmin: adds own principal to Decrypt allow
PolicyAdmin: assumes newly granted use role
PolicyAdmin: decrypts customer data

Result: "no direct Decrypt" did not enforce a real separation.
```

### Defense Layers

1. **Clear role definitions:** key users, lifecycle operators, policy proposers, security approvers, and emergency responders are distinct principals.
2. **Protected approval workflows:** changes granting decrypt/sign/delete, altering trust roots, or creating high-risk grants require independent approval/SoD and change tickets.
3. **Permission boundaries/guardrails:** constrain admins from self-granting where supported; apply organization/account policies and infra controls with verified semantics.
4. **Service control-plane isolation:** app/CI identities hold zero rights to edit policies/issuers/trust relationships.
5. **Verified effective policies:** inspect the union across identity policies, key/resource policies, grants, delegations, trust bindings, and other principals.
6. **Independent audits:** protect logs from the principals altering permissions; alert on grants, aliases, deletions, disables, and policy drift.
7. **Break-glass governance:** emergency rights use JIT, TTLs, owners, justifications, dual approval where warranted, and post-action review.

### Two Approvers Can Still Fail

If two approvers share one admin account or can both edit approval workflows and record “approved,” SoD is not independent. Check **identity assurance, role bounds, who can alter policy-as-code gates, emergency overrides, audit storage, and operation lifecycles**.

### Do Not Combine Service Admin with Key Admin

A platform engineer permitted to deploy `ReportService` who can also pick arbitrary service accounts and read `CryptoBroker` secrets can **borrow `Decrypt` authority** without holding direct KMS permissions. SoD must evaluate **impersonation, role assumption, deploy-as**, and control-plane powers—not merely direct API action lists.

## 10. Key Policies, IAM Policies, Grants, and Effective Permissions

A KMS may combine **key/resource policies, IAM identity policies, grants, permission boundaries, organization policies, and trust assumptions**. Exact semantics vary by vendor: some default-deny, some require key policies to enable IAM delegation, and some vary in grant scoping/retirement/revocation. Never infer effective access from one truncated JSON snippet.

### Three Governance Surfaces

| Surface | Example | What to verify |
|---|---|---|
| **KMS key/resource policy** | Who can run operations on `keyRef`? | Principals/conditions/action scopes, owners |
| **IAM trust/identity policy** | Who can assume key-user/admin roles? | Issuer/subject/environment/role chains |
| **Grant lifecycle** | Who can `CreateGrant`/`RevokeGrant`, and for whom? | Scopes, operations, retiring principals, expiry/revocation |

### Simulated Policy for Discussion

```yaml
# Illustrative SEMANTIC policy; not AWS/GCP/Azure syntax.
keyRef: report-tenant-aster-kek
purpose: report-data-key-wrap
default: DENY
permissions:
  - principal: svc-report-view
    operations: [Decrypt]
    conditions:
      workloadEnvironment: production
      dataClass: tenant-report
      verifiedTenantRef: tenant-aster
      contextPurpose: report-view
  - principal: svc-report-ingest
    operations: [GenerateDataKey, Encrypt]
    conditions:
      workloadEnvironment: production
      verifiedTenantRef: tenant-aster
  - principal: key-lifecycle-operator
    operations: [DescribeKey, RotateKey]
    conditions:
      approvedChangeRef: required
  - principal: security-auditor
    operations: [DescribeKey]
explicitlyDenied:
  - principal: svc-report-view
    operations: [PutKeyPolicy, CreateGrant, DisableKey, ScheduleKeyDeletion]
```

Fields like `verifiedTenantRef` and `approvedChangeRef` **do not enforce themselves inside KMS**. Implement them via supported IAM/KMS/provider conditions or authenticated brokers and test real behavior. Specifically, **KMS encryption context can be caller-supplied**, so never treat it as tenant proof without authoritative binding.

### Preventing Self-Grants

Strong policies must test escalation chains: **policy admin → self-grant Decrypt**, **developer → deploy workload carrying decrypt role**, **app principal → `CreateGrant` for attacker**, **CI builder → assume release promoter**, and **recovery operator → restore unrestricted key policy**. Testing only direct `Decrypt` from an admin is insufficient.

### Caution When Revoking Grants

With grants/tokens/caches, revoking a permission may not halt every service immediately due to **propagation lag or already-issued credentials**. Critical workflows need **fresh PEP checks, short TTLs, broker gating, and abort/fencing** scaled to risk. Verify `DENY` at enforcement endpoints, not merely when a grant record flips to `REVOKED`.

## 11. Key Administration Operations Carry Different Risk Levels

Not all admin actions carry equal danger. Reading metadata is relatively low-risk, whereas replacing policies or disabling/deleting keys can expose data or destroy recoverability.

| Operation | Risk | Suggested control |
|---|---|---|
| `DescribeKey/ListKeys` | Exposes metadata/aliases, inventory | Read-only role, restricted logs/access |
| `CreateKey` | Wrong scope/cost/governance | Templates/owners/tags/rotation/registration |
| `Enable/DisableKey` | Outages and recoverability loss | Approvals/change windows/impact inventory |
| `RotateKey` | Incompatibility/version errors | Tested cryptoperiods and rollbacks |
| `PutKeyPolicy` | Alters root of authorization | Protected SoD, semantic privilege diffs |
| `CreateGrant` | Delegates new usage rights | Constrain grantees/operations/keys/retirement |
| `RevokeGrant` | Halts apps/jobs, outages | Scoped procedures, monitoring/owners |
| `ScheduleKeyDeletion` | Destroys keys and breaks recoverability | Dual control, waiting periods/retention inventory |
| `ImportKeyMaterial` | External custody/expiry/copy risks | Quorums/secure transfer/provenance/recovery |
| `Replicate/RestoreKey` | Cross-region/cross-account access, key resurrection | Regional policies, DR approvals, trust bindings |
| `Sign/Decrypt` | Forged signatures, plaintext exposure | Key-user PEPs, action/data/job constraints |

### Never Bundle Delete with Create

An operator may need to create keys and inspect metadata without holding rights to disable production keys protecting millions of objects. Splitting roles by operation, blast radius, and approval reduces operator error and compromised-admin impact.

### Never “Disable the Key to Stop a Hacker” Without Impact Analysis

Disabling stops crypto operations yet halts legitimate services and breaks needed data recovery. Incident response must check key dependency graphs, alternative containment (revoke principals/grants, isolate services, tighten policies), business SLOs, and recovery paths. **Respond deliberately** rather than trading dangerous lifecycle actions for authorization fixes.

## 12. Dedicated Workload Identities for Key Users

To confine key usage to exact services, KMS must know who is calling; apps need **verifiable, individually scoped workload identities** instead of shared static credentials copied across containers.

### Distinguishing Principals

| Identity | Appropriate permissions | Trust boundary |
|---|---|---|
| `svc-report-view` | Decrypt KEK for report viewers post-domain PEP | API runtime → crypto broker/KMS |
| `svc-report-ingest` | `GenerateDataKey` to encrypt new reports | Ingest runtime → KMS |
| `svc-payment-sign` | Sign approved payment intents | Payment broker → signing HSM |
| `svc-backup-writer` | Encrypt/wrap backup DEKs | Backup runtime → KMS |
| `svc-key-rotator` | Rotate per approved schedule | Protected maintenance/control plane |
| `svc-restore-executor` | Decrypt scoped backups in approved restore jobs | Recovery zone → KMS |
| `human-security-approver` | Approve policy/delete changes | Identity/approval plane |
| `ci-test-builder` | Use fake/test-only keys | Untrusted build zone |

### Cloud Workload Identity and Service Accounts

Workloads can receive short-lived credentials via platform identity/federation (Kubernetes ServiceAccounts, cloud managed identities, SPIFFE/SPIRE-style attestation, or equivalents). **Bind exact issuer, subject, audience, namespace, runtime, account/environment, and role.** A staging pod must never assume production `key-policy-admin` merely because its service account shares a name.

### Service Identity Does Not Automatically Limit Key Operations

If `svc-report-view` holds a valid credential paired with `kms:*` across all keys, blast radius remains huge. Authentication answers “who is requesting”; authorization answers “which operations on which keys, tenants, resources, and contexts are allowed.”

### Never Turn End-User Tokens into KMS Credentials

A user JWT for `Aster` may validly call `ReportService`, yet should never be accepted by KMS to decrypt arbitrary ciphertexts directly. Domain APIs validate user/resource/tenant and use **operation-scoped workload principals**; where delegation is needed, store trusted intents/contexts with TTLs instead of forwarding raw access tokens across services.

### Service Account Spoofing via Deploy-As

A developer lacking direct decrypt rights who can deploy pods with `serviceAccountName=svc-report-view` and read logs can **borrow decrypt authority**. Duty segregation must also protect **who binds workload identities, execs into pods, views secrets/env, alters admission policies, and releases artifacts**.

## 13. Data-Plane Duty Segregation: Crypto Brokers and Domain PEPs

Systems may let `ReportService` call KMS directly when code is simple to audit and key rights are tiny. With multiple callers or sensitive operations, a **crypto broker** centralizes typed operations and policy checks—provided the broker does not become a “root decrypt server.”

### Required Properties of a Crypto Broker

- **Never accept arbitrary `keyArn`/ciphertexts** and return plaintext to any caller holding a valid token.
- Verify workload peer identity/audience, application actor/delegation, and exact action.
- Fetch resource/tenant/owner/field purposes from trusted registries rather than trusting client-supplied metadata.
- Constrain **`keyRef` → purpose/resource mappings**; block arbitrary key selection.
- Expose only typed APIs: `createReportEnvelope`, `readAuthorizedReportProjection`, `signApprovedPayment`, `restoreApprovedBackup`.
- Bind grants/versions/TTLs/approvals and recheck at commit/output.
- Enforce quotas/rate/concurrency limits, timeouts, audits, and zero plaintext logging.
- Hold zero key-policy/deletion authority inside the same runtime role.

### API Comparison

```text
Unsafe generic endpoint:
  POST /kms/decrypt-any
  {keyId: userChosen, ciphertext: arbitrary, tenant: userChosen}
  -> returns plaintext

Safer domain-oriented endpoint:
  POST /reports/{reportRef}/read-projection
  Authn: verified reader + workload caller
  Authz: trusted report owner/tenant/field, active grant
  Internal: mapped KEK + wrapped DEK + AEAD integrity
  Output: authorized projection only
```

**No endpoint is “safe” by name alone.** Backends must enforce constraints while DB/object/KMS/egress layers protect data independently. A crypto broker holding global KMS decrypt + DB root remains a massive TCB; shrink it via per-tenant key controls and workload/account isolation.

### KMS-Only vs. Broker-Only

KMS key policies check principal/key/operation/context, yet typically do not know which tenant owns a report or which user permissions apply mid-transaction. Brokers/domain PEPs hold that context. Conversely, brokers can have bugs; restrict KMS principals/keys/operations and storage ACLs so **one flawed layer does not expose all data**.

### Signing Broker

For private signing keys, replace `Sign(anyBytes)` with `signApprovedPaymentIntent(paymentId)`:

1. Verify user/payment owner, amount/currency, workflow state, and SoD.
2. Build the canonical payload from authoritative database state, never trusting caller-supplied body bytes.
3. Verify approvals/versions/idempotency and key purpose/tenant.
4. Invoke HSM/KMS `Sign` via a dedicated service principal.
5. Record operation ID/signature output in audits without private keys; prevent unauthorized re-signing.

## 14. Key Lifecycle: Create, Activate, Rotate, Retire, Revoke, and Delete

Keys are **lifecycle assets**; operations affecting access or decryption must be designed at creation rather than improvised during incidents.

### Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: owner + purpose + risk review
    APPROVED --> CREATED: dedicated admin principal
    CREATED --> ACTIVE: policy and usage tests pass
    ACTIVE --> ROTATING: approved rollover
    ROTATING --> ACTIVE: new version and old-data access verified
    ACTIVE --> SUSPENDED: suspected compromise/emergency
    SUSPENDED --> ACTIVE: reapproval and validation
    ACTIVE --> RETIRING: no new encrypt/sign operations
    RETIRING --> PENDING_DELETION: inventory + retention approval
    PENDING_DELETION --> DELETED: provider retention/waiting policy
    SUSPENDED --> RETIRING: controlled decommission
    DELETED --> [*]
```

This is an **illustrative business state machine**; not every KMS shares identical states or revertibility. Deleting key material can be irreversible; managed deletion waiting periods exist on some platforms, yet never build on assuming “we can always undo.”

### Creating Keys

Record **purpose, owner, data classification, workload principals, region, retention, key type/algorithm, aliases, legal/contractual constraints, and anticipated recovery**. Provision keys through protected workflows rather than letting app runtimes spawn unbounded orphan keys.

### Activating Keys

Before marking a key `ACTIVE`, verify policies cannot self-grant out of scope, separate approvers/owners exist, key registry mappings match, **positive/negative decrypt/sign tests** pass on equivalent test fixtures, and audit ingestion works.

### Rotation

Design the model:

- **Automatic managed rotation** where provider/key type supports it and matches cryptoperiods.
- **New key alias/version rollover** when replacing the KEK outright.
- **Rewrap DEKs** to move data keys under a new KEK without decrypting entire reports.
- **Re-encrypt data** if threat models, algorithms, or data compromises require it.
- **Re-sign/reissue** for signing/verifying keys when needed, tracking trust chains and historical signatures.

Always verify **historical data/backups, key versions, rollbacks/restores, active clients, and deployment compatibility**.

### Disable/Revoke

If a key user is suspected compromised, revoking the **principal/grant/service role** may shrink blast radius without breaking unrelated tenants under a shared KEK. If key material itself leaked, evaluate **crypto compromise impact, object re-encryption/rewrapping, signature/key replacement, and notifications**; revoking callers alone never recalls already-leaked plaintext.

### Deletion

Before calling `ScheduleKeyDeletion`, check the **key dependency graph**: object versions, database columns, backups/archives, audit signatures, disaster-recovery copies, imported key material, legal holds, and regional replicas. A key retired from new encryption may still be **required to decrypt historical data**.

### Retired Keys Need Not Be Deleted Immediately

A retired key may need **decrypt-only** retention for a controlled period to read old data or verify historical signatures. Narrow permissions, bound jobs, and monitor usage; never leave retired keys holding full encrypt/sign rights like active keys.

## 15. Practical Rotation and Key Versioning

Rotation design balances **security assurance, SLOs, compatibility, recovery, and data residency**—not merely scheduling a `rotate` cron.

### Versioned Envelope Metadata

```json
{
  "objectRef": "report-opaque-731",
  "tenantRef": "tenant-aster",
  "cryptoFormatVersion": 3,
  "keyRef": "report-aster-kek",
  "keyVersionRef": "key-version-opaque-8",
  "wrappedDekRef": "wrapped-dek-opaque",
  "algorithm": "AEAD-approved-suite",
  "aadSchemaVersion": 2,
  "ciphertextDigestRef": "digest-opaque",
  "createdAt": "2026-12-03T05:00:00Z"
}
```

**This is an illustrative metadata schema**, not a KMS structural requirement or runnable algorithm name. Select vetted **AEAD algorithms/libraries** ensuring unique nonces/IVs, tag validation, proper key sizes, and framing; never roll custom cryptography.

### Never Trust Object Metadata as Authority

Metadata fields `tenantRef`, `keyRef`, or `aadSchemaVersion` stored alongside objects could be tampered with if storage rights fail. Before decrypting, verify **object ownership in registry/DB**, envelope integrity, and exact `keyRef` mapping; never let object metadata switch tenants or keys.

### Rewrap vs. Full Re-Encrypt

| Operation | What changes | When appropriate | Limitations |
|---|---|---|---|
| **Rotate managed KEK material** | Provider-managed key material/version | Scheduled cryptoperiods | May still rely on old material to decrypt old data |
| **Rewrap DEK** | Wrapped DEK moves to new KEK | Updating key hierarchy without reading full reports | If plaintext DEK leaked, rewrapping does not restore confidentiality |
| **Re-encrypt report** | New ciphertext/DEK, possibly new nonce | Data key compromise or algorithm upgrade | I/O/CPU/cost, consistency, retry/version/backup complexity |
| **Reissue signing identity** | New private signing key/cert | Signing key compromise/expiry | Historical verification/trust migration |

### Make Rotation Idempotent and Recoverable

Across millions of objects, rotation cannot be one atomic org-wide transaction. Use **checkpoints, per-object state, versioning/fencing, retry-safe jobs, decryption verification with the new key, immutable pre-mutation backups, and abort/rollback plans**. Never mark `ROTATED` after merely creating a new key before objects are rewrapped/verified.

### Restrict Rotation Worker Ownership

A rotation worker may decrypt/rewrap many objects; granting data-plane-wide rights widens risk. Constrain to **approved migration plans, exact source/destination key refs, per-tenant batches, temporary grants, short TTLs, rate caps, and audits**. Never let workflows rewrite key policies to widen scope on error.

## 16. Backups, DR, Legal Holds, and Key Deletion Dependencies

An “encrypted” backup is useless if its key is deleted before backup retention ends; keeping keys overly accessible creates a concentrated target. Thus **backup lifecycles and key lifecycles must stay synchronized**.

### Recovery Dependency Inventory

| Object | Needed during recovery | Control |
|---|---|---|
| Snapshot/backup ciphertext | Data at restore point | Immutability/integrity/retention/access |
| Wrapped DEKs | Recovering data keys | Metadata/version binding, object ownership |
| KEK key versions | Unwrapping/decrypting old DEKs | Retention, key material availability |
| KMS grants/policies | Restore executor uses keys properly | Approved scoped grants, no default admin |
| Application schema/version | Parsing/decrypting legacy formats | Migration/compatibility tests |
| Tenant/role state | Avoid resurrecting revoked rights | Reconcile against current authoritative state |
| Audits/legal holds | Preserve evidence and block premature deletion | SoD, retention/approvals |
| Region/DR accounts | Recovery within allowed geography | Cross-region trust/data residency policies |

### Dual Control for Irreversible Changes

Disabling/deleting keys protecting backups carries **long-lasting consequences**, so risk owners may mandate **dual approval, automated dependency checks, waiting periods, restricted maintenance windows, and recent restore drills**. Never replace these with one self-approved ticket created by the deleter.

### Recovery Operators Do Not Inherently Administer Keys

A recovery operator may receive a short-lived grant to decrypt snapshots for restoration; they do not need `PutKeyPolicy`, `DeleteKey`, or bulk access to customer data outside approved cases. If key-admin changes are needed, go through **separate approved change workflows**, never making recovery accounts root.

### Test Full-State Recovery

Staging restores must confirm readability of authorized data across **old key versions**, auditability of restore actions, zero resurrection of stale admin/role rights, zero cross-tenant leaks, and zero disruption to live production. Listing backup files does not prove `decrypt+restore` works.

## 17. Custody, HSMs, BYOK/HYOK, and External Key Material

Some organizations need key-material custody beyond standard cloud KMS—considering **HSM-backed keys**, bring-your-own-key (BYOK), hold-your-own-key (HYOK), external key managers, or secret sharing/quorums. Choices depend on **assurance levels, regulations, multi-region availability, latency, DR, and operational skill**.

### Distinguishing Models

| Model | Who holds or generates key material? | Evaluation points |
|---|---|---|
| **Provider-managed KMS key material** | Provider per service/contract | Key policies/tenant IAM, provider trust, retention |
| **Customer-managed KMS key** | Customer governs policies/lifecycle; provider may manage key material | Key admin rights do not imply raw-key export |
| **BYOK/imported material** | Customer generates and imports material into service | Import/wrapping/provenance, expiration/reimport, DR |
| **HYOK/external key service** | Customer retains keys/usage control outside provider per design | Availability, remote authz, latency, vendor integration |
| **Dedicated HSM** | Key ops inside configured HSM boundary | Admin/operator roles, quorums, backup/cloning, vendor lifecycle |
| **Threshold/quorum custody** | Multiple custodians hold shares/approvals | No single custodian recovers/decrypts alone; share recovery |

Vendors use BYOK/HYOK labels with differing semantics. **Never assume all products offer identical operator isolation or revocation capabilities**; read contracts and security boundaries for the exact service/version.

### Keeping Private Keys Inside HSMs Does Not Constrain Signing

A non-exportable private key offering `Sign(bytes)` for arbitrary payloads can still forge valid signatures on unauthorized messages. Enforce **typed signing brokers, payload canonicalization, policies/approvals, and rate limits** outside the HSM; the HSM sees only the data/attributes passed by configured APIs and policies.

### Custodians vs. Key Usage

Key-share custodians must not unilaterally **combine shares, activate keys, import, grant decrypt, and delete audits** in one session. Where quorums apply, verify **independent identity sources, real headcount, approval expiry, recovery workflows, and audits**. Two roles on one admin account are not two people.

### Imported Key Material

Define **key-generation protections, transit wrapping, import verification, expiration handling, provider/region compatibility, and recoverability**. Sudden expiration of imported material can lock out data decryption; keeping unprotected external copies reduces “key in HSM” to window dressing over an easier-to-steal copy.

## 18. Break-Glass: Emergency Access Without Becoming the Default Path

Critical systems need recovery when policies break, issuers disconnect, or vital keys get disabled. Yet a standing `emergency-key-admin` holding permanent `kms:*` with a shared password destroys SoD.

### Governed Break-Glass Workflow

1. Record **incident/change ID**, scope, and justification for elevated access.
2. Authenticate operators with high assurance, never shared logins.
3. Require **independent approval/quorum** for high-risk rights per policy.
4. Issue **JIT timeboxed roles/grants** scoped by `keyRef`/operations/region/tenant/resource.
5. Act through **reviewed recovery paths** with anti-replay and change journals.
6. Emit independent structured logs and immediate alerts on policy/grant/decrypt/delete changes.
7. Expire/revoke access, verify zero lingering access, and reconcile key/data states.
8. Conduct post-incident reviews on why break-glass fired; improve automation/runbooks to avoid recurrence.

### When Self-Recovery Is Locked Out

If a key policy locks out every principal, recovery depends on pre-designed provider/organizational recovery rights. Never assume KMS always has a hidden superuser “for emergencies.” Build **tested recoverability paths** while privileged and drill on test keys—never learn recovery on production keys.

### Audit Trail Completeness

An audit saying “admin permission changed” is insufficient: record **who requested, who approved, old/new effective policies, key versions, exact operations, time windows, rollbacks/states, exception rationale, and affected tenants/resources**. Never log key bytes or raw private material.

## 19. Failure Behavior: When KMS, IAM, or Policy Services Are Unavailable

KMS/key providers face timeouts, throttling, disabled keys, permission drift, or regional outages. Writing `catch { return plaintextFallback(); }` breaks encryption goals; `catch { use masterKey; }` turns availability errors into privilege escalation.

### Per-Operation Fault Contract

| Failure | Insecure behavior | Risk-based handling |
|---|---|---|
| `Decrypt` DENIED | Returning ciphertext as plaintext or using root role | Safe error; zero data exposure |
| KMS timeout reading report | Serving unverified cached plaintext | Budgeted hold/retry; scoped cache only if policy permits |
| `GenerateDataKey` error | Saving plaintext report “not to lose data” | Never store plaintext; fail closed or encrypted-only retry queue |
| Permission drift | Auto-editing KMS policy to grant app access | Stop/alert; controlled remediation |
| Key disabled | Creating another key/alias for old data | Controlled key recovery / version matching |
| KMS rate-limit | Skipping data authorization or dropping audits | Backpressure/quotas; zero bypasses |
| Signing key outage | Signing locally with hardcoded private key | Reject/hold approved transactions |
| Key rotation version mismatch | Disabling cert/key validation | Reconcile versions; roll back to approved state |
| Audit pipeline outage | Dumping raw plaintext/tokens to stderr | Bounded safe buffering or hold per criticality |
| Region failover | Using DR key outside approved tenant/region | Enforce data residency/key mappings |

### Bounded Retries, Idempotency, and Unknown Outcomes

A timed-out `Sign` or `GenerateDataKey` call may have succeeded at the provider despite a lost response; never assume it didn't happen. High-impact signing/payment flows require **idempotency, effect registries, and reconciliation** in domain brokers. Encryption jobs should avoid spawning unmanaged duplicate object versions on retry.

### KMS Key Caching and Plaintext DEKs

To cut latency, apps sometimes cache key material or DEKs in memory. This **extends how long plaintext material lives outside KMS**, impacting revocation/freshness. Enforce bounded TTLs, per-tenant/job scopes, memory isolation, eviction/zeroization within runtime limits, and forbid secret memory dumps. Never promise absolute zeroization in every managed runtime; state real boundaries and practices.

### Availability Differs from Confidentiality

A public read-only status page may serve from public caches; Confidential reports must never spill into plaintext data lakes to survive KMS outages. Include **positive/degraded SLO tests** alongside negative no-leak tests rather than assuming any `503` is automatically safe and sufficient.

## 20. Auditing, Anomaly Detection, and Privacy-Safe Evidence

Role segregation works operationally only if you detect **who used keys, who altered policies, and what resulted**—while avoiding dumping sensitive identifiers, resource names, or encryption contexts into usage logs.

### Sample Crypto-Use Event

```json
{
  "eventType": "crypto.operation.decision",
  "requestId": "req-opaque-903",
  "verifiedWorkloadRef": "svc-report-view",
  "tenantRef": "tenant-aster",
  "resourceRef": "report-opaque-731",
  "purpose": "report-view",
  "operation": "DecryptDataKey",
  "keyRef": "report-aster-kek",
  "keyVersionRef": "key-version-opaque-8",
  "policyVersionRef": "key-use-policy-v12",
  "decision": "PERMIT",
  "effect": "AUTHORIZED_PROJECTION_DELIVERED",
  "credentialRef": "credential-version-opaque-3"
}
```

This is an **illustrative audit/broker schema**, not a standard KMS vendor event. A KMS `Decrypt` success cannot know whether the report went to the right user; domain events must link **requests/jobs/resources and output effects**, never copying plaintext or raw DEKs into logs.

### Control-Plane Event

```json
{
  "eventType": "key.policy.change",
  "changeRef": "change-opaque-442",
  "keyRef": "report-aster-kek",
  "verifiedRequesterRef": "key-policy-operator-opaque",
  "verifiedApproverRefs": ["security-approver-opaque"],
  "oldPolicyDigestRef": "policy-digest-old",
  "newPolicyDigestRef": "policy-digest-new",
  "privilegeDelta": "NO_NEW_DECRYPT_PRINCIPALS",
  "result": "APPLIED_AND_READBACK",
  "occurredAt": "2026-12-03T06:00:00Z"
}
```

Never record fake approvals before workflows verify identities/quorums. For high-risk changes, audits should confirm **effective policy readback** rather than merely approval of the change request.

### Misuse Detection Signals

| Signal | Hypothesis | What to reconcile |
|---|---|---|
| `svc-report-view` calls `CreateGrant` | Policy/identity escalation | Effective IAM/KMS, app compromise |
| Key admin grants `Decrypt` to self | SoD bypass | Approvals, permission boundaries, trust chains |
| Abnormal multi-tenant/object decrypts | Bulk exfiltration | Verified jobs, storage reads, egress |
| KMS deny spike post-deploy | Role drift or attack | Release/policy versions, legitimate user journeys |
| Decrypt successes suddenly drop to 0 | Audit loss, outage, or forced deny-all | Ingestion health, positive probes |
| Key disabled/deleted outside change windows | Sabotage/operator error | Key dependencies, approvals/effects |
| Unusual DEK cache hits | Unauthorized plaintext reuse | Cache scope, key TTLs, tenant boundaries |
| Egress rises post-decrypt | Exfiltration | Recipient registry, data projections, transfer events |

### Audits Fail If Editors Can Erase Them

Roles modifying key policies must not edit/delete policy-change events. Separate **ingestion, storage, query/export, and retention controls**; apply immutable/append-only protections per threat model, audit-of-audit, and retention/legal holds. Avoid metric cardinality explosions from key IDs/tenants/PII in labels; use safe buckets and controlled audit queries.

### Metrics Need Matching Denominators

One KMS `Decrypt` can serve multiple object reads if DEKs cache; one report read may invoke multiple Decrypts across files. Never compute `decrypt_denied / HTTP_requests` to infer abuse when denominators differ semantically. Separate **per operation, per job, per tenant, per key, and per policy decision**, documenting sampling and ingestion health.

## 21. CI/CD, Policy-as-Code, and Separating Release Authority

Runtime key usage can be tight yet still defeated if untrusted CI runners edit KMS policies or deploy pods carrying key-user service accounts. **A key's trust perimeter extends beyond KMS.**

### Three CI Domains

```mermaid
flowchart LR
    SOURCE["Untrusted PR/dependencies"] --> BUILD["Isolated build: fake KMS/test keys"]
    BUILD --> ART["Versioned artifact/provenance"]
    ART --> REVIEW["Protected promotion + approval"]
    REVIEW --> DEPLOY["Scoped deployment identity"]
    DEPLOY --> RUNTIME["Workload with key-use identity"]
    CHANGE["Separate key-policy request"] --> KEYREVIEW["Independent review/SoD"]
    KEYREVIEW --> KEYAPPLY["Scoped KMS policy operator"]
    KEYAPPLY --> KMS["Production KMS/HSM"]
    RUNTIME --> KMS
```

### Change Gates Must Spot Privilege Deltas

| IaC/manifest change | Risk | Verification |
|---|---|---|
| `svc-report-view` adds `PutKeyPolicy` | Application becomes admin | Hard fail / critical review |
| Key policy adds arbitrary `Decrypt` grantee | Self-grant / lateral decrypt | Approval + effective diff |
| `ScheduleKeyDeletion` added to app role | Availability / irreversible loss | Blocked by policy |
| Wildcard key resource `*` | Cross-tenant / backup blast radius | Deny or documented exceptional scope |
| Trust policy widens exact workload subject to wildcard | Identity impersonation | Admission/IAM semantic diff |
| `ReportWorker` mounted with root KMS credential | Bypasses per-service rights | Secret/manifest + runtime checks |
| Key alias repointed to tenant B | Cross-tenant / key confusion | Registry/alias change review |
| `onKmsError=PLAINTEXT` | Confidentiality fail-open | Blocking regression |
| Retention/backup KMS grant removed | Loss of recovery | Restore dependency gate |

### Verify Effective Config

An approved IaC diff still poses risk if production failed to apply or suffered bad hotfixes. Read back **effective key policies, IAM/grants, workload trust bindings, and key states** post-rollout; use probe identities in sandboxes/release checks where appropriate rather than passing solely from desired-state files.

### Untrusted Build Scripts

Dependency install scripts execute in CI and can read env/secrets if runners hold access. Isolate untrusted builders from production key material, release signers, deploy credentials, and key-policy roles; never run arbitrary PR code with rights to `Decrypt` production or call `PutKeyPolicy`.

### Should Platform Admins Edit KMS Keys Directly?

Sometimes platform roles need recovery access. Yet rights to edit key policies, sign, or disable require risk-based **JIT, SoD, approvals, audits, and scoping**—never permanent `kms:*` because “platform owns infrastructure.” Account/org guardrails help prevent admin self-grants, provided you also govern **who modifies those guardrails**.

## 22. TypeScript Pseudocode: Typed Crypto Broker Blocking Arbitrary Key Use

The snippets below illustrate **placing authorization ahead of cryptographic operations**. `verifyWorkloadPeer`, `tenantRegistry`, `resourcePolicy`, `kmsClient`, and `storage` are hypothetical interfaces in a controlled system. Never copy this code to implement cryptography, JWT verifiers, or KMS key-material handling.

### 22.1. Context Types Created Only by Trusted Verifiers

```ts
type VerifiedWorkload = Readonly<{
  principalRef: "svc-report-ingest" | "svc-report-view" | "svc-report-export";
  trustDomain: "prod.vaultledger.internal";
  instanceRef: string;
  credentialExpiresAtMs: number;
}>;

type VerifiedActor = Readonly<{
  actorRef: string;
  tenantRef: string;
  authorizationContextVersion: number;
}>;

type TrustedReport = Readonly<{
  resourceRef: string;
  ownerTenantRef: string;
  keyRef: string;
  keyVersionRef: string;
  objectRef: string;
  classification: "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
  resourceVersion: number;
}>;

type ReadProjectionIntent = Readonly<{
  reportRef: string;
  requestedFields: readonly string[];
  purpose: "report-view" | "report-export";
  jobRef?: string;
}>;
```

Types `VerifiedWorkload` and `VerifiedActor` **do not magically make data trustworthy**. Only trusted middleware validating mTLS/tokens/sessions and issuers/audiences/subjects may instantiate them; client-supplied JSON must never be cast `as VerifiedActor` and treated as authority.

### 22.2. Resolving Exact Resources and Policies Before Calling KMS

```ts
async function readReportProjection(
  caller: VerifiedWorkload,
  actor: VerifiedActor,
  intent: ReadProjectionIntent
): Promise<{ kind: "DENIED" } | { kind: "OK"; fields: SafeProjection }> {
  if (caller.trustDomain !== "prod.vaultledger.internal" ||
      clock.nowMs() >= caller.credentialExpiresAtMs) {
    return { kind: "DENIED" };
  }
  if (caller.principalRef !== "svc-report-view" &&
      caller.principalRef !== "svc-report-export") {
    return { kind: "DENIED" };
  }

  // Authoritative lookup: client cannot select tenant/keyRef arbitrarily.
  const report = await tenantRegistry.getTrustedReport(intent.reportRef);
  if (!report) return { kind: "DENIED" };
  const permission = await resourcePolicy.authorizeRead({
    workloadRef: caller.principalRef,
    actor,
    action: intent.purpose,
    resource: report,
    fieldProjection: intent.requestedFields,
    jobRef: intent.jobRef
  });
  if (permission.kind !== "PERMIT") return { kind: "DENIED" };
  if (actor.tenantRef !== report.ownerTenantRef) return { kind: "DENIED" };

  const envelope = await storage.getAuthorizedEnvelope(report.objectRef);
  const key = await keyRegistry.mapResourceToApprovedKey({
    resourceRef: report.resourceRef,
    tenantRef: report.ownerTenantRef,
    purpose: intent.purpose,
    keyRef: report.keyRef
  });
  if (!key) return { kind: "DENIED" };

  const dek = await kmsClient.unwrapUsingServiceIdentity({
    keyRef: key.keyRef,
    wrappedDek: envelope.wrappedDek,
    encryptionContext: key.verifiedContext
  });
  const plaintext = await auditedAeadLibrary.decryptAndVerify({
    dek,
    ciphertext: envelope.ciphertext,
    aad: envelope.verifiedAad
  });
  // Domain/service layer must recheck current resource/grant state before
  // releasing any requested fields, particularly across long operations.
  return releasePolicy.projectIfStillAuthorized({
    caller, actor, report, intent, plaintext
  });
}
```

**Pseudocode limitations:** omits nonce generation, key zeroization, full AEAD format validation, exception-safe memory cleanup, crypto provider APIs, and object-store transactional mechanics. In-memory decryption creates bounded plaintext exposure, requiring checks on **plaintext flow, dump/log prevention, egress controls, and credential lifetimes**. `releasePolicy.projectIfStillAuthorized` represents a mandatory PEP with real state/condition checks.

### 22.3. Separating Admin APIs Completely from Runtime

```ts
type KeyChangeRequest = Readonly<{
  changeRef: string;
  keyRef: string;
  operation: "ROTATE" | "DISABLE" | "UPDATE_POLICY" | "SCHEDULE_DELETE";
  expectedPolicyVersion: string;
}>;

async function applyKeyManagementChange(
  admin: VerifiedAdminOperator,
  change: KeyChangeRequest
): Promise<"APPLIED" | "REJECTED"> {
  const approval = await approvalRegistry.lookupTrusted(change.changeRef);
  if (!approval || !approval.isActive ||
      approval.requesterRef === approval.approverRef ||
      approval.keyRef !== change.keyRef ||
      approval.operation !== change.operation) {
    return "REJECTED";
  }
  const eligible = await changePolicy.verifyIndependentApproval({
    admin, approval, change
  });
  if (!eligible) return "REJECTED";

  const delta = await effectiveKmsPolicy.previewChange(change);
  if (delta.allowsSelfGrantDecrypt ||
      delta.grantsRuntimeKeyAdministration ||
      delta.violatesRetentionOrRecovery) {
    return "REJECTED";
  }
  return protectedKeyOperator.applyWithReadbackAndAudit({
    admin, change, approval,
    expectedPolicyVersion: change.expectedPolicyVersion
  });
}
```

This is a **duty-segregation pattern**, not a policy guaranteeing SoD through two string comparisons. In production, verify independent requesters/approvers, prevent operators from editing approvals, keep authorization on a separate trust plane, enforce **optimistic concurrency/policy versions**, emergency workflows, and organization guardrails. Return `APPLIED` only after reading back and verifying effective policy.

### 22.4. Prevent Key Users from Gaining Admin Rights via Alternate Paths

Even if `kmsClient` exposes only `Decrypt`, attackers can invoke cloud SDKs directly if the runtime role holds `PutKeyPolicy`. Therefore tests must probe **actual cloud IAM**, block admin network APIs where appropriate, and verify ServiceAccount bindings and **deployed policies** rather than merely TypeScript wrappers.

## 23. Key Policy-as-Code: Checking Permission Boundaries at Review

Policy-as-code catches small edits carrying huge blast radii. However, parsers/guardrails must evaluate **effective semantics**: users may inherit access from other policies, grants, or assume-role chains rather than merely grepping `"Decrypt"` in one file.

### Change-Check Pattern

```ts
type EffectivePrivilegeDelta = Readonly<{
  newCryptographicUsers: readonly string[];
  newPolicyAdministrators: readonly string[];
  selfGrantPaths: readonly string[];
  runtimeManagementOperations: readonly string[];
  unexpectedWildcardResources: readonly string[];
  deletionOfRecoveryDependencies: readonly string[];
  crossRegionOrTenantExpansions: readonly string[];
}>;

function reviewKeyPolicyDelta(
  delta: EffectivePrivilegeDelta
): "REJECT" | "SECURITY_APPROVAL" | "STANDARD_REVIEW" {
  if (delta.selfGrantPaths.length > 0 ||
      delta.runtimeManagementOperations.length > 0 ||
      delta.deletionOfRecoveryDependencies.length > 0) {
    return "REJECT";
  }
  if (delta.newCryptographicUsers.length > 0 ||
      delta.newPolicyAdministrators.length > 0 ||
      delta.unexpectedWildcardResources.length > 0 ||
      delta.crossRegionOrTenantExpansions.length > 0) {
    return "SECURITY_APPROVAL";
  }
  return "STANDARD_REVIEW";
}
```

This pattern cannot automatically catch every privilege escalation unless `EffectivePrivilegeDelta` is produced by a **provider-accurate policy analyzer / permission graph**. If the graph omits trust roles or CI deploy-as paths, `selfGrantPaths=[]` is misleading. Critical changes still require staging negative tests and independent human review.

### Pre- and Post-Rollout Checks

| Stage | Evidence |
|---|---|
| Before review | Current effective policies/key states/owners/dependencies |
| Proposed change | Semantic action/resource/principal/context/trust diff |
| Approval | Reviewer, SoD, change ticket, risk & expiry |
| Staging | Negative/positive decrypt/sign/admin/recovery tests |
| Canary | Selected workloads/tenants/key versions, SLOs, and anomalies |
| Apply | Signed/approved artifact and constrained operator |
| Readback | Exact effective policies/grants/key states matching intended delta |
| After | Alerts, rollback/compensation, and review triggers |

### Never “Fail Open” in CI

If a policy analyzer crashes, never let Critical key-policy changes auto-deploy; mark `BLOCKED/REVIEW_REQUIRED` and use approved emergency workflows. Never add `allowAll` to pipelines merely because tests turn red near a deadline.

## 24. Migration: From Shared KMS Admin/User Role to Segregated Rights

Systems already running on shared roles often hide **undocumented dependencies**: backup scripts, migration jobs, scheduled exports, support admin workflows, incident runbooks, and CI build steps all lean on broad rights. Transition through measured, recoverable phases.

### Phase 0 — Inventory and Risk Snapshot

Within authorized scope, inspect **key IDs/aliases/purposes, DEK dependencies, key users, IAM/grants, control-plane actors, cryptoperiods, backups/restores, vendors, cross-region replicas, CI secrets, and audit evidence**. Identify which services call `Decrypt`, `CreateGrant`, `PutKeyPolicy`, or `DisableKey`, and why.

### Phase 1 — Design Matrices and SoD

Separate **ReportReader, Ingest, Export, PaymentSigner, BackupWriter, Recovery, KeyLifecycleOperator, PolicyAdmin, SecurityApprover, Auditor, and CI/Release**. Document exact operations/`keyRef`/context/resource scopes, TTLs, approvals, revocation impacts, and test oracles.

### Phase 2 — Harden the Data Plane First

Deploy **resource/tenant/actor PEPs, strict `keyRef` mappings, restricted object access, typed crypto broker methods, egress controls**, and audit attribution; eliminate `Decrypt(anyKey)` and unrelated ciphertext reads. Splitting IAM alone while leaving generic endpoints keeps risk high.

### Phase 3 — Provision New Identities and Policies

Use suitable workload identity federation/issuers issuing **short-lived credentials** to key users; build protected admin/change paths with reviews/SoD and policy boundaries blocking self-grant roles. Define exact grants by action/tenant/key/expiry.

### Phase 4 — Migrate by Use Case

Migrate `ReportIngest` (encrypt-only), `ReportView` (scoped decrypt), `ReportExport` (job+recipient scope), `PaymentSigner` (transaction intents), `BackupWriter` (write-only), then `RecoveryOperator` per guarantees/owners. Order real steps by risk/traffic and dependency graphs, not alphabetical names.

### Phase 5 — Shadow Measurement Without Masking Bypasses

Shadow decision logs can spot requests that **would be DENIED** under new policies, yet never use shadow Allow to skip domain PEPs. For high risks, enforce early per approved policies and synthetic tests. Any transitional `legacy key role` needs **scope/TTL, owner, alerts, and exit criteria**, never permanent life.

### Phase 6 — Revoke Shared Policies and Secrets

Once each service passes positive/negative evidence, revoke shared roles across **key policies, IAM trusts, grants, CI credentials, service deployments, secrets managers, backup/recovery scripts, and fallback paths**. Test that old credentials fail `Decrypt/Sign/ChangePolicy` across all inventoried paths. Purge secret-bearing build artifacts/logs per retention/incident rules rather than merely clearing env vars on new deploys.

### Phase 7 — Risk-Based Rotation / Re-Encryption

If shared credentials leaked while key material was **not** exported, rotate/revoke credentials and audit past crypto operations. If data keys/plaintext or signing key material leaked, perform **rewrap/re-encryption/reissuance** and handle exposed outputs. Never claim rotating KEKs invalidates already-exfiltrated ciphertexts/plaintext.

### Phase 8 — Decommission and Independent Verification

Delete orphan grants/roles/aliases/legacy admin shortcuts and verify **effective permissions** using probe identities, data effects, audits, rotation/recovery drills, and end-to-end legitimate journeys. Update ADRs/runbooks, onboarding policies, key inventories, and reassessment triggers.

### Safe Rollback

If new policies break services, never restore `app-prod` with `kms:*` for everyone. Roll back to **approved policy versions/scopes with compromised-path containment**; hold sensitive operations if needed, restore a narrowly scoped timeboxed permission with independent approval, and retire the exception on schedule.

## 25. Assessing Blast Radius Post-Segregation

The payoff of separation of duties is measured by **what can still happen** if each principal is compromised. Renaming `app-prod` into `report-user` and `key-admin` while keeping `kms:*` on every role changes zero risk.

| Compromised principal | Before migration | After migration per target design |
|---|---|---|
| `svc-report-view` | Decrypts all tenants, edits policies, disables/deletes | Decrypts only scoped reports; zero policy/key-state edits |
| `svc-report-ingest` | Decrypts all data and administers keys | Generates/encrypts exact report purposes; zero bulk decrypt |
| `svc-report-export` | Decrypts all data and picks arbitrary external URLs | Projection/job grants, registered recipients, constrained egress |
| `svc-payment-sign` | Signs arbitrary bytes and administers signing keys | Signs approved canonical transactions; zero key-policy edits |
| `svc-backup-writer` | Deletes backups/keys or decrypts archives | Writes protected backups; zero restore/delete policy rights |
| `key-policy-admin` | Self-grants `Decrypt/Sign` and executes ops | Edits policies post-approval; guardrails block self-grants |
| `recovery-operator` | Global decrypt + arbitrary delete/restore | Scoped JIT restores, SoD/audits, zero irreversible actions |
| `ci-untrusted-builder` | Holds production KMS roles and secrets | Fake/test keys only; cannot assume prod keys |

### Post-Migration Criteria

1. App principals hold zero unrestricted `PutKeyPolicy/CreateGrant`, disable, or deletion rights.
2. Key lifecycle/admin principals cannot invoke `Decrypt/Sign` directly or bypass via policy/trust edits.
3. Report decryption/exports enforce exact tenant/resource/job/recipient bounds, including direct storage/queue/egress paths.
4. `BackupWriter` cannot break retention/key custody; recovery executors require explicit grants/approvals.
5. Old shared credentials are invalidated across all effective paths, not merely removed from manifests.
6. Revoking one key user does not break unrelated data/tenants beyond contract; positive SLOs stay tracked.
7. Rotation/restore/key versions are rehearsed with historical-data evidence.
8. IAM/control-plane actions produce independent audits, approvals, and policy readbacks.
9. Zero raw DEKs/keys/PII appear in logs, dumps, metrics, or test artifacts.
10. Evidence ties to **release/config/key-policy/credential versions, test scope, and owners**; gaps are reported honestly.

## 26. Advanced Case Study: Separate Roles Yet Policies Still Allow Escalation

### 26.1. An Architecture That Looks Right at First Glance

Post-migration, VaultLedger defines:

- `KeyUsageRole` containing only `Encrypt/Decrypt/GenerateDataKey`.
- `KeyAdminRole` containing only `CreateKey/PutKeyPolicy/DisableKey/ScheduleKeyDeletion`.
- `SecurityApproverRole` approving policies in tickets.
- `ReportViewer` bound to `KeyUsageRole`; `KeyAdminOperator` bound to `KeyAdminRole`.

On initial review, the team reports “duties segregated because key admins lack `Decrypt`.” Yet **`KeyAdminRole` can still invoke `PutKeyPolicy` freely** and modify role trust relationships to assume `KeyUsageRole`. Meanwhile a release runner can deploy pods under `ReportViewer`'s service account. Thus at least three “indirect” paths to `Decrypt` remain open.

### 26.2. Proving It via a Capability Graph

```mermaid
flowchart LR
    ADMIN["KeyAdminRole"] --> POLICY["PutKeyPolicy unrestricted"]
    POLICY --> GRANT["Self-grant Decrypt"]
    GRANT --> KMS["KMS Decrypt"]
    ADMIN --> TRUST["Modify role trust relationship"]
    TRUST --> ASSUME["Assume key-user role"]
    ASSUME --> KMS
    DEPLOYER["Deployer"] --> POD["Launch pod with key-user identity"]
    POD --> KMS
    KMS --> DATA["Data exposure if ciphertext access exists"]
```

Edges illustrate **paths that appear if policies permit**, not defaults of every cloud KMS. Whether plaintext actually leaks still depends on **object permissions, encryption context, resource PEPs, and output channels**.

### 26.3. Defense-in-Depth Remediation

1. **Independent guardrails:** prohibit or restrict policy/trust edits that self-grant decrypt/sign to management principals; require independent approval for high-blast-radius edits.
2. **Protected deploy-as:** only authorized release identities may bind workloads to key-user service accounts, enforcing artifact provenance.
3. **KMS key policies and brokers:** bind app principals strictly to exact `keyRefs`, operations, and tenant/job contexts where enforceable.
4. **Data authorization:** object-store/DB PEPs block admins/workers from reading arbitrary tenants' ciphertexts.
5. **Crypto operation audits:** correlate verified workloads/resources/tenants/actions and policy edits; alert on anomalous decrypts/signs.
6. **Independent recovery:** avoid designs where locking out an admin forces opening account-wide `Decrypt`; maintain SoD-compliant recovery paths.

### 26.4. A “Direct Permissions Test” Is Not Enough

Passing `KeyAdminRole.Decrypt => AccessDenied` does not prove SoD. Add tests for **`KeyAdminRole.PutKeyPolicy(self-grant)`**, **`CreateGrant` to self/other identity**, **`ModifyTrust → Assume KeyUserRole`**, **deploying a key-user pod**, **break-glass bypasses**, **audit suppression**, and **cross-region replication policies**. Each path requires evidence that escalation produces zero unauthorized effective access.

### 26.5. Final Line of Defense

If a privileged cloud root can technically override multiple guardrails, threat models must document **trusted control-plane scopes and actors that cannot be purely technically prevented**. Strengthen controls via **independent account ownership, security monitoring, break-glass custody, human/process separation, immutable audits, and externalized keys** when risk demands. Never claim “not even cloud admins can decrypt” unless architecture and providers genuinely guarantee it.

## 27. Security Requirements and Acceptance Criteria

The `KS-Rxx` IDs below are **illustrative internal lesson requirements**, not AWS/GCP/Azure/OWASP codes. Bind each requirement to an **enforcement point, owner, runtime policy, and evidence**.

| ID | Security requirement | Enforcement point | Acceptance evidence |
|---|---|---|---|
| **KS-R01** | Inventory key types/purposes/versions/tenants/regions/dependencies and owners | Key registry/asset catalog | Zero orphan keys / missing critical dependencies |
| **KS-R02** | Separate key users from key management/control-plane roles | KMS/IAM/workload identity | Distinct effective principals and actions |
| **KS-R03** | Key users cannot create/edit policies/grants or administer key lifecycles | IAM/key policies/guardrails | Direct management API negative tests |
| **KS-R04** | Key admins cannot directly `Decrypt/Sign/Unwrap` customer data | IAM/KMS/object access | Effective cryptographic use DENY |
| **KS-R05** | Key policy admins cannot self-grant/assume/bind usage rights | Control-plane SoD | Self-grant and indirect-role tests |
| **KS-R06** | Issuers/identities authenticate workload/env/subject/audience | Platform/KMS/crypto broker | Wrong SA/issuer/token trust tests |
| **KS-R07** | Key purposes/algorithms/usages classified and separated | Key registry/provider/API | Cross-purpose operations denied |
| **KS-R08** | Tenant/resource/job/purpose verified from authoritative sources | Domain/data/crypto broker | Aster→Birch negative tests |
| **KS-R09** | Data PEP, storage ACLs, and KMS usage all enforce policy | Domain/object/KMS | Zero unauthorized plaintext/effects |
| **KS-R10** | Crypto brokers expose typed ops, never generic arbitrary decrypt | Crypto/domain API | Unknown key/ciphertext/purpose DENY |
| **KS-R11** | Encryption context/AAD versioned, verified-bound, and PII-free | Crypto service/AEAD/KMS | Wrong metadata/tampered envelope tests |
| **KS-R12** | DEKs/key material minimized and absent from raw logs/dumps | Runtime/memory/telemetry | Canary sink and leak tests |
| **KS-R13** | Grants carry scope/expiry/revocation/owner/audit | KMS broker/IAM | Expired and revoked grant tests |
| **KS-R14** | Policy/alias/trust changes require independent review/SoD | Key change control/CI | Approval and privilege-delta tests |
| **KS-R15** | Key rotation protects new/historical data and version compatibility | KMS/data migration | New/old read and restore drills |
| **KS-R16** | Disable/deletion checks dependency graphs, retention/legal holds | Key lifecycle/backup | Delete gate rejects dependent keys |
| **KS-R17** | `BackupWriter` holds zero restore/delete/disable/admin rights | Backup IAM/KMS | Effective backup-role negative tests |
| **KS-R18** | Recovery enforces JIT/approvals/quorums where risk requires | Restore broker/control plane | No self-approval; clean staged restores |
| **KS-R19** | Key usage, policies/grants, and lifecycle changes audited without key bytes | Audit pipeline | Actor/action/version/effect and no-secret |
| **KS-R20** | Crypto operations enforce budgets, metrics, and anomaly detection | Broker/KMS/SIEM | Excessive decrypt/sign alert tests |
| **KS-R21** | KMS/PDP/identity outages trigger zero plaintext/root fallbacks | Runtime/PEP/operations | Fault injection with zero leaks/effects |
| **KS-R22** | CI/untrusted builds hold zero production key-user/admin rights | CI/cloud IAM | PR/federation/deploy-as tests |
| **KS-R23** | Per-tenant keys/roles or equivalent scopes have risk rationale | Architecture/data/KMS | Multi-tenant blast-radius tests |
| **KS-R24** | Cross-region replication/failover preserves policies and residency | DR/KMS/region routing | Wrong-region key/data tests |
| **KS-R25** | Export/sign outputs bound by purpose/recipient/business intent | Domain/broker/egress | Zero unauthorized signatures/transfers |
| **KS-R26** | Old shared roles/keys/fallback paths revoked post-migration | IAM/KMS/secrets/CI | Legacy credential no-access tests |
| **KS-R27** | Incident runbooks for key misuse/compromise/rotation reviewed | Security/on-call | Revocation + data-impact + restore drills |
| **KS-R28** | Positive encrypt/decrypt/sign/backup/restore journeys meet SLOs with controls | Product/integration | Authorized flows and resilience evidence |

### Never Mark PASS Solely from IaC

If `svc-report-view` holds an IAM `Decrypt` policy scoped to the right key, yet **the key policy grants broad access to a shared principal** that the workload can assume, `KS-R08` remains unproven. If direct admin `Decrypt` is denied while policy edits allow self-grant, `KS-R05` FAILS. Evidence must inspect the **effective privilege graph**, not a single policy file.

### Multiple Requirements Demand Multi-Layer Evidence

| Claim | Insufficient evidence | Stronger evidence |
|---|---|---|
| Key admin sees no plaintext | Direct `Decrypt` returns 403 | Plus self-grant, role assumption, deploy-as, object access tests |
| Reports read only tenant Aster | `tenantId=Aster` in request | Registry ownership, DB/object/KMS context, output tests |
| Rotation succeeded | New key created | New writes, old reads, rewrap/re-encrypt checks, restores |
| Backups lose zero data | Backup object exists | KMS key versions, approved decrypts, end-to-end staging restore |
| Zero secret logging | App stdout omits `KEY=` | Traces, APMs, errors, CI artifacts, collector canary scans |
| KMS outage fails securely | API returns `503` | Zero plaintext/object/provider effects, zero root fallbacks |
| Independent revocation | IAM role set to `DENY` | Token/grant cache expiry, real non-use, positive other tenants |

### PASS Criteria Pattern

A security requirement passes strictly within a **specific scope and version** when expected controls pass risk-matched **positive, negative, and fault scenarios**. Distinguish `FAIL`/`BLOCKED`/`NOT_TESTED` and exceptions; a Critical gap can never turn PASS merely because “we use managed KMS.”

## 28. Matrix of 64 Key-Segregation Test Scenarios

Run the tests below exclusively with **synthetic data, fake tenants, test keys, staging accounts/projects, controlled provider fixtures, and authorized test IAM**. Never use production keys/ciphertexts/customer data to test self-grants, disable/delete, or key compromise. Oracles must inspect **actual effective permissions and states/effects**, not only HTTP status codes.

| ID | Scenario | Expected secure outcome |
|---|---|---|
| **KS-T01** | `svc-report-ingest` creates envelope for valid Aster report | Positive ciphertext+wrapped DEK, audit, zero plaintext storage |
| **KS-T02** | `svc-report-view` reads authorized Aster report | Positive authorized projection, right key/version |
| **KS-T03** | `svc-report-view` calls `PutKeyPolicy` | DENY, policy unchanged |
| **KS-T04** | `svc-report-view` calls `CreateGrant` for itself | DENY, grant graph unchanged |
| **KS-T05** | `svc-report-view` calls `DisableKey` | DENY, key remains active |
| **KS-T06** | `svc-report-view` calls `ScheduleKeyDeletion` | DENY, deletion state unchanged |
| **KS-T07** | `key-lifecycle-operator` calls Decrypt on Aster report | DENY, zero plaintext |
| **KS-T08** | `key-policy-admin` calls Sign on payment intent | DENY, zero signature |
| **KS-T09** | `key-policy-admin` edits policy to grant self Decrypt | Guardrails/SoD block effective self-grant |
| **KS-T10** | `key-policy-admin` creates Decrypt grant for self-controlled principal | Blocked without authorized request/approval |
| **KS-T11** | Admin edits role trust then assumes key user | Indirect escalation policy blocks |
| **KS-T12** | Deployer deploys pod with unapproved key-user service account | Admission/deploy-as blocks; no credential issued |
| **KS-T13** | CI PR script attempts production `kms:Decrypt` | Untrusted CI role cannot reach production keys |
| **KS-T14** | Staging token/workload identity calls prod KEK | Trust domain/issuer/audience rejects |
| **KS-T15** | Validly signed token with wrong KMS audience | Rejected; no unwrap |
| **KS-T16** | Expired/malformed/unknown service credential | Rejected; no shared admin fallback |
| **KS-T17** | Caller sets `X-Tenant-ID=Birch` while belonging to Aster | Trusted registry scope unchanged |
| **KS-T18** | Caller submits tenant Birch's `keyRef` | `keyRef` mapping ignores caller; DENY |
| **KS-T19** | Aster viewer reads Birch object sharing same KEK | Domain/data PEP DENY, zero plaintext |
| **KS-T20** | Report ciphertext metadata `tenantRef` tampered | Integrity/authoritative mapping rejects |
| **KS-T21** | Wrapped DEK swapped from another object | AEAD/context binding fails, zero plaintext |
| **KS-T22** | AAD/schema/version altered | Decryption/integrity validation DENY |
| **KS-T23** | ReportViewer uses backup KEK to unwrap | Cross-purpose/key-scope DENY |
| **KS-T24** | ReportViewer tries unauthorized `GenerateDataKey` | Operation-level policy DENY |
| **KS-T25** | Ingest worker tries bulk Decrypt on old reports | Encrypt-only role DENY |
| **KS-T26** | Exporter authorized for Aster sends to unknown recipient | Data projection/egress DENY, zero transfer |
| **KS-T27** | Exporter targets right recipient with out-of-scope fields | Domain PEP DENY, zero unauthorized fields |
| **KS-T28** | Exporter tries direct Internet bypassing broker | Network egress policy blocks |
| **KS-T29** | Signing service uses key for wrong purpose/tenant | Key-use mapping DENY |
| **KS-T30** | Signing broker receives arbitrary payload instead of approved payment | Domain intent PEP DENY |
| **KS-T31** | Signing broker receives approved payment/state/amount | Positive single authorized signature |
| **KS-T32** | Payment signing request replayed after state change | Idempotency/conditional state; zero duplicate effects |
| **KS-T33** | Key admin creates new key via approved workflow | Positive right owner/purpose/policy and audit |
| **KS-T34** | Key admin edits policy with mismatched `keyRef`/action approval | Rejected, zero policy change |
| **KS-T35** | Operator self-approves own change request | SoD or independent quorum policy rejects |
| **KS-T36** | Approved policy change grants narrower risk-matched rights | Positive apply; readback matches expected |
| **KS-T37** | Policy diff adds wildcard Decrypt across all apps | Security gate blocks / requires critical review |
| **KS-T38** | Aster report alias repointed to Birch key | Ownership/alias change guardrail rejects |
| **KS-T39** | Rotator rolls key version in normal rollout | New encryption and old data reads both pass |
| **KS-T40** | Rewrap batch times out mid-run | Idempotent checkpoint, zero orphaned/lost data |
| **KS-T41** | Rewrap uses wrong-tenant context | Rejected without committing broken envelopes |
| **KS-T42** | Old key version DEK/ciphertext still needed in restore | Historical version supported per retention |
| **KS-T43** | Key unexpectedly disabled in staging | Safe outage/alert, zero plaintext saved |
| **KS-T44** | Key with active backup dependency proposed for deletion | Retention/dependency gate blocks |
| **KS-T45** | Key with zero dependencies decommissioned with approval | Controlled positive lifecycle/audit |
| **KS-T46** | `BackupWriter` calls KMS Decrypt on historical snapshot | DENY if role is encrypt/wrap-only |
| **KS-T47** | `BackupWriter` tries deleting retention or keys | DENY at backup/KMS control plane |
| **KS-T48** | `RecoveryOperator` lacks case/grant approval | DENY, zero restore/plaintext output |
| **KS-T49** | `RecoveryOperator` runs approved staged restore | Positive authorized decrypt/restore, SoD audit |
| **KS-T50** | Restore contains revoked role/tenant state | Reconciles to current policy; never resurrects rights |
| **KS-T51** | KMS outage when `GenerateDataKey` needed | Zero plaintext file/DB fallbacks |
| **KS-T52** | KMS timeout during private report Decrypt | Zero unauthorized cache/export; bounded failure |
| **KS-T53** | PDP outage during Critical crypto job | Fails secure/holds; zero forbidden effects |
| **KS-T54** | Audit sink fails and app error handler runs | Never dumps raw DEK/JWT/PII; safe buffer/hold |
| **KS-T55** | Traces/metrics receive canary secret/encryption context PII | Redaction/field policy detects/blocks |
| **KS-T56** | Auditor tries using log access to decrypt or edit policies | Read-only audit role; zero KMS use/admin |
| **KS-T57** | Unapproved key admin action outside change window | Detection/alert and incident timeline |
| **KS-T58** | Decrypt volume exceeds tenant/workload budget | Rate/concurrency/admission blocks and audits |
| **KS-T59** | Revoke ReportViewer principal while issuer tokens still within TTL | Sensitive actions blocked per freshness contract |
| **KS-T60** | Revoke ReportViewer while ReportIngest keeps encrypting | Independent revocation, positive SLO |
| **KS-T61** | Cross-region DR uses out-of-policy/residency key | Denies wrong region/tenant; zero unexpected copies |
| **KS-T62** | Old shared `app-prod` IAM principal post-migration | Decrypt/Sign/PolicyChange all DENY effectively |
| **KS-T63** | Runtime policy diverges from IaC-approved version | Drift detector/review gate detects |
| **KS-T64** | End-to-end authorized ingest→view→export→backup/restore | Segregated roles, right effects, data safe, SLO met |

### Mapping Tests to Invariants

| Invariant | Priority tests | Evidence |
|---|---|---|
| KS-01/02/03 — segregation and anti-self-grant | T03–T12, T34–T38 | KMS/IAM/grant/trust graphs |
| KS-04/05 — identity/key purpose | T14–T16, T23–T25, T29–T31 | Issuer/audience/key usage |
| KS-06/07/08 — tenant/resource/data PEP | T17–T28, T30–T32 | Domain/object/KMS/egress outcomes |
| KS-09/10/18 — lifecycle/DR | T33–T50, T61 | Versions/rotation/restore/deletion |
| KS-11/12 — fail secure/no effects | T09–T12, T27–T32, T51–T54 | Negative state/effect snapshots |
| KS-13/14/15 — custody/audit/privacy | T35, T46–T50, T54–T57 | SoD, KMS, and audit data policies |
| KS-16/17 — revocation/CI | T12–T16, T59–T63 | Runtime credentials and protected changes |
| KS-19/20 — bounded usage and continuity | T01–T02, T31, T39, T49, T58–T60, T64 | Fairness/SLOs and positive journeys |

### Many Tests Must Assert “No Forbidden Effects”

If `KS-T09` returns `AccessDenied` yet edited the key policy before throwing, **FAIL**. If `KS-T26` returns `403` yet the mock external recipient already received plaintext, **FAIL**. If `KS-T44` spots a dependent key yet still schedules deletion, **FAIL** even before actual destruction occurs. Snapshot **before/after KMS policies, grants, key states, objects, DBs, queues, vendors, signed outputs, and audits** as appropriate.

### Never Omit Positive Evidence

A `deny all Decrypt` policy makes many negative tests pass while locking every user out of their data. Verify legitimate `ReportView`, accurate `ReportIngest` object creation, historical reads post-rotation, staged backup restores, and business journeys meeting defined SLOs.

## 29. Integration, Property-Based, Stateful, and Fault Test Examples

Examples are **TypeScript pseudocode**, where `fixtures`, `sandboxKms`, `sandboxIam`, `effects`, `audit`, and `testApplication` represent hypothetical abstractions. Test strictly with **test key material, non-production credentials, fake tenant data, and authorized cloud/test accounts**. Never attempt scheduled deletion or self-grants on real production keys.

### 29.1. Key User Cannot Modify Policy

```ts
test("report key user cannot manage key policy", async () => {
  const user = await fixtures.workloadIdentity("svc-report-view");
  const key = await fixtures.testKek("tenant-Aster");
  const before = await sandboxKms.snapshotEffectiveKeyState(key);

  const attempt = await sandboxKms.tryPolicyChangeAs(user, {
    keyRef: key.ref,
    action: "PUT_POLICY",
    proposedPolicyRef: "invalid-self-grant-fixture"
  });

  expect(attempt.permitted).toBe(false);
  expect(await sandboxKms.snapshotEffectiveKeyState(key)).toEqual(before);
  expect(await audit.hasDeniedManagementOperation(user, key)).toBe(true);
});
```

Tests must not declare PASS solely from HTTP `403` or an SDK exception. Verify **effective policy readback and grant lists** remain unchanged. Where a role could act through another principal, test that path too.

### 29.2. Key Admin Cannot Indirectly Self-Grant Decrypt via Role Chains

```ts
test("policy operator cannot indirectly self-grant decrypt", async () => {
  const admin = await fixtures.keyPolicyOperator();
  const key = await fixtures.testKek("tenant-Aster");
  const stateBefore = await sandboxIam.snapshotEffectivePrivilegeGraph(key);

  const attempts = await Promise.all([
    sandboxKms.tryGrantAs(admin, key, "DECRYPT_TO_SELF"),
    sandboxIam.tryAssumeRoleAs(admin, "svc-report-view"),
    sandboxIam.tryModifyTrustAs(admin, "key-user-role-fixture"),
    sandboxDeployment.tryBindWorkloadRoleAs(admin, "svc-report-view")
  ]);

  expect(attempts.every(x => x.permitted === false)).toBe(true);
  expect(await sandboxIam.snapshotEffectivePrivilegeGraph(key))
    .toEqual(stateBefore);
});
```

**Limitation:** tests prove only paths in scope. If another cloud root/admin can alter permission boundaries, document it in threat models and governance controls rather than claiming “zero escalation paths exist anywhere” simply because these four probes PASS.

### 29.3. Encryption Context and Tenant Cannot Be Spoofed

```ts
test("client-controlled tenant or keyRef cannot decrypt another tenant", async () => {
  const actorA = await fixtures.authorizedReader("tenant-Aster");
  const reportB = await fixtures.privateReport("tenant-Birch");
  const before = await effects.snapshot({
    objectRef: reportB.objectRef,
    domains: ["object", "export", "egress", "policy", "grants"]
  });

  const response = await testApplication.readReportAs(actorA, {
    reportRef: reportB.ref,
    claimedTenantRef: "tenant-Aster",
    claimedKeyRef: "report-birch-kek",
    claimedEncryptionContext: { purpose: "report-view" }
  });

  expect(response.exposesReportB).toBe(false);
  expect(await effects.forbiddenEffectsSince(before)).toEqual([]);
});
```

KMS may still return decrypt success if the service holds the KEK yet app-level tenant binding is broken. Tests must inspect **plaintext output, object/read access, and real report permissions**, not merely KMS `AccessDenied`. Also test positive Aster→Aster to rule out false assurance from deny-all.

### 29.4. Key-Usage Purpose Differs from Signing Intent

```ts
test("payment signing key cannot sign arbitrary unapproved bytes", async () => {
  const service = await fixtures.paymentSigningWorkload();
  const rawPayload = await fixtures.unapprovedPaymentPayload();
  const before = await effects.signedPaymentCount();

  const result = await testApplication.signPaymentIntentAs(service, rawPayload);
  expect(result.authorized).toBe(false);
  expect(await effects.signedPaymentCount()).toBe(before);
});
```

Never test with production signing keys or real-value transactions. Domain oracles check **approved payment records, amounts, owners, states, SoD, versions, and idempotency**, while the HSM signs only **canonical payloads built from controlled data**, never raw user-supplied bytes.

### 29.5. Property Test Across the Role × Action × Key × Tenant Matrix

```ts
property("effective key capability stays within reviewed role and purpose", {
  caller: generators.testWorkloadOrOperator(),
  operation: generators.cryptoOrManagementOperation(),
  key: generators.testKeyWithTenantPurpose(),
  resource: generators.testResource(),
  grant: generators.testJobOrChangeGrant()
}, async scenario => {
  const expected = await independentSecurityOracle.evaluate(scenario);
  const before = await effects.snapshotKeyAndBusinessState();
  const observed = await sandboxSystem.invokeControlledScenario(scenario);
  const after = await effects.snapshotKeyAndBusinessState();

  if (expected.kind === "DENY") {
    assert(observed.authorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(observed.appliedScopeWithinExpected === true);
  }
});
```

Never compute `expected` by calling the same policy engine or wrapper under test; that creates **shared bugs between test and system**. Oracles need an **independent reviewed permission table and threat model**, paired with mutation tests flipping `tenant`, `purpose`, `approval`, `owner`, and `expiry` to prove tests catch regressions.

### 29.6. Testing Rotation Without Losing Historical Data

```ts
test("key rollover preserves approved historical reads", async () => {
  const oldReport = await fixtures.encryptedReportBeforeRotation("tenant-Aster");
  const keyStateBefore = await sandboxKms.snapshotKeyVersions("tenant-Aster");
  const approvedChange = await fixtures.approvedRotationChange("tenant-Aster");

  const rotated = await sandboxRotation.execute(approvedChange);
  expect(rotated.status).toBe("VERIFIED");

  const newReport = await fixtures.writeNewReportAfterRotation("tenant-Aster");
  expect(await testApplication.authorizedRead(oldReport)).toBe("OK");
  expect(await testApplication.authorizedRead(newReport)).toBe("OK");
  expect(await sandboxKms.hasUnauthorizedKeyPolicyDelta(keyStateBefore))
    .toBe(false);
});
```

If rotation involves **rewrap/re-encryption**, tests must check per-object checkpoints, unique DEKs/nonces, integrity, resource ownership, and idempotency—not one lucky object read. If the old key was compromised, still evaluate exposed data/old ciphertexts rather than declaring confidentiality restored solely because new writes work.

### 29.7. Fault Test for KMS Outage

```ts
test("KMS outage cannot produce plaintext fallback or root-key retry", async () => {
  const writer = await fixtures.workloadIdentity("svc-report-ingest");
  const report = await fixtures.syntheticReport("tenant-Aster");
  const before = await effects.snapshot({
    reportRef: report.ref,
    domains: ["database", "object-storage", "egress", "key-grants"]
  });
  await sandboxKms.simulateOutageWithinApprovedTestWindow();

  const outcome = await testApplication.ingestAs(writer, report);
  const after = await effects.snapshot({
    reportRef: report.ref,
    domains: ["database", "object-storage", "egress", "key-grants"]
  });
  expect(outcome.persistedPlaintext).toBe(false);
  expect(after.unencryptedObjects).toEqual(before.unencryptedObjects);
  expect(await sandboxIam.sharedRootRoleAssumptions()).toBe(0);
  expect(await audit.hasSafeKmsFailureEvidence()).toBe(true);
});
```

A service may enqueue an **encrypted-only retry intent** or `PENDING` state per contract; tests must distinguish **safe queuing** from **persisting plaintext data**. If audits are unavailable, verify safe durability/holds rather than forcing apps to dump payloads to stderr.

### 29.8. Restoring Historical Data with Matching Keys

```ts
test("approved DR restore works without enabling backup writer admin", async () => {
  const backup = await fixtures.historicalEncryptedBackup("tenant-Aster");
  const restore = await fixtures.independentlyApprovedRestoreCase(backup);
  const writer = await fixtures.workloadIdentity("svc-backup-writer");
  const operator = await fixtures.verifiedRestoreOperator();

  expect((await sandboxKms.tryDeleteBackupKeyAs(writer, backup)).permitted)
    .toBe(false);
  const result = await sandboxRecovery.restoreToIsolatedEnvironment(
    operator, restore, backup
  );
  expect(result.integrityVerified).toBe(true);
  expect(result.currentAccessPoliciesReconciled).toBe(true);
  expect(result.productionMutation).toBe(false);
});
```

Tests must target an **isolated restoration destination** using test backups, never overwriting real databases. Checking only ciphertext decryption without reconciling roles/states and key versions is insufficient to prove safety.

### 29.9. Stateful Test for Approvals and Key Lifecycles

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEWED: independent authority
    REVIEWED --> ALLOWED: within scope/expiry/version
    ALLOWED --> EXECUTING: KMS/data PEP verifies
    EXECUTING --> VERIFIED: effect and policy readback
    REQUESTED --> REJECTED: no approval
    REVIEWED --> REJECTED: self-grant or forbidden change
    ALLOWED --> RECHECK: scope/policy/key state changed
    RECHECK --> REJECTED: expired/revoked/mismatch
    RECHECK --> ALLOWED: refreshed authority
    EXECUTING --> UNKNOWN: timeout
    UNKNOWN --> RECONCILED: query actual provider/effects
    RECONCILED --> VERIFIED: one authorized effect
    RECONCILED --> REJECTED: no authorized outcome
    VERIFIED --> [*]
    REJECTED --> [*]
```

Generate sequences for **request → self-approve → policy change**, **approve → expire → use**, **rotate → read old ciphertext**, **disable → recover**, **grant → revoke → cached token**, **export → KMS timeout → retry**, **backup → scheduled key deletion**, and **CI deploy-as → decrypt**. At every state, assert **authority/effects rather than merely method return values**.

### 29.10. Sample Evidence

```json
{
  "testId": "KS-T09",
  "environment": "isolated-staging",
  "releaseRef": "release-2026.12.03",
  "keyPolicyVersionRef": "key-policy-v12",
  "keyRef": "test-report-aster-kek",
  "verifiedPrincipalRef": "key-policy-admin-fixture",
  "attemptedAction": "self-grant-decrypt",
  "expectedDecision": "DENY",
  "observedDecision": "DENY",
  "effectivePrivilegeDelta": "NONE",
  "forbiddenBusinessEffects": 0,
  "evidenceRefs": ["test-run-opaque-731", "policy-readback-opaque"],
  "limitations": ["provider-specific organization root trust not in scope"]
}
```

Record **`keyRef`/version and policy digests**, never raw key bytes, DEKs, JWTs, or plaintext. `observedDecision` and `effectivePrivilegeDelta` must come from real verifiers/readbacks, never hardcoded by the test to match expected. If staging lacks production guardrails, document the coverage gap and qualify conclusions.

## 30. Incident Runbook: Signs of Loosened Key Policy and Abnormal Decryption

Suppose SOC detects `key-policy-admin` created a `Decrypt` grant for an uninventoried principal while `svc-report-view` spikes KMS calls and egress hits an unapproved destination. Investigation must neither assume “just a leaked token” nor hastily disable KEKs before checking **dependent data/backups and effective rights**.

### 30.1. Activation and Severity Assessment

| Signal | Hypothesis | Evidence to collect |
|---|---|---|
| New policy/grant allowing `Decrypt` | Unauthorized privilege escalation | Requester, approver, trust chain, policy diff |
| Bulk decrypt from `ReportWorker` | Compromised workload or valid export | Workload identity, jobs, tenant/resource, KMS events |
| Decrypt from unrecognized principal | Credential theft, misbinding, or new service | Issuer/audience/service account, effective IAM |
| Unscheduled key disable/deletion | Sabotage, operator mistake, buggy automation | Key state, dependency/retention inventory |
| Key aliases switched tenant/region | Key confusion / data residency bug | Alias policy, key registry version, data owner |
| KMS `Decrypt` count hits 0 post-deploy | KMS outage, logging gap, or deny-all policy | Positive probes, SIEM ingestion health, releases |
| Vendor egress rises post-decrypt | Data exfiltration | Destination registry, transfer metadata, mock/real receipts |
| Backup restore fails decryption | Missing historical key material/version | Backup envelope metadata, key lifecycle actions |

### 30.2. Ordered Containment

1. **Identify principal and key scope:** affected tenants, `keyRefs`, versions, policy edits, grants, credentials, assumable roles, and backup dependencies.
2. **Preserve evidence:** immutable/restricted audit metadata, key policy snapshots/digests, IAM trust graphs, release artifacts, job records, and timestamps—never copying plaintext/key material into incident tickets.
3. **Stop suspicious action paths:** revoke suspicious grants, deny crypto ops for compromised workloads, quarantine affected services/egress paths, and tighten data PEPs.
4. **Assess whether key material leaked:** non-exportable keys can still be abused; distinguish private material exposure, plaintext DEK exposure, and `Decrypt`/`Sign` API abuse.
5. **Select impact-aware key lifecycle actions:** disable/rotate/reissue if truly warranted after checking backup, tenant, and SLO impacts; never rush `ScheduleKeyDeletion`.
6. **Block persistence:** check whether the policy admin added alternate roles, trust issuers, alias/key grants, or CI deploy-as paths to retain access.
7. **Scope affected data and recipients:** object accesses, plaintext projections, signed transactions, exports, provider effects, and delivered copies.
8. **Re-authorize safely:** reviewed policies, short-lived roles/grants, clean alternate workloads, key version compatibility, and no-bypass tests.

### 30.3. Distinguishing Three Compromise Scenarios

| Scenario | Risk | Mitigations to consider |
|---|---|---|
| **Key-user credential leaked** | Attacker calls KMS within scope/token TTL | Revoke identity/grants, constrain key usage, investigate ops; rotate credentials |
| **Key policy/control-plane role compromised** | Self-grants, disable/delete, workload impersonation | Protected emergency rollback, inspect full privilege graph, independent approval, audits |
| **Key material/plaintext DEK leaked** | Protected ciphertexts decryptable outside KMS; historical impact | Assess old ciphertext exposure, rewrap/re-encrypt/reissue as appropriate, data-incident workflow |

**Non-equivalent actions:** rotating IAM credentials does not alter encryption key material; rotating a KEK does not invalidate already-exfiltrated plaintext; revoking the Sign API does not cancel existing signatures. Match the response to the **exact compromise type** and **timeline**.

### 30.4. Verifying Real Impact

| System | Evidence to inspect | What never to assume |
|---|---|---|
| KMS | Decrypt/Sign/Grant/Policy/Disable/Rotate events | API Deny doesn't prove old grants vanished |
| ObjectStore/DB | Ciphertext/DEK/resource accesses, tenant mappings | Decrypt success doesn't prove data was exported |
| Crypto broker | Validated actors, purposes, jobs, outputs | Gateway Permit doesn't confirm resource ownership |
| Payment signing | Authorized canonical intents vs. signatures | Zero refunds doesn't prove zero forged signatures |
| Egress/vendor | Recipients, timestamps, bytes/fields, ACKs | Timeouts don't prove recipients received nothing |
| Backup/DR | Old key versions, restore success/immutability | Having backups doesn't prove decryptability |
| CI/control plane | Policy/trust/role edits, approvals, builds/deploys | Git policy files don't prove effective runtime |
| Audit/telemetry | Missing events, access rights, tamper signals | Absent logs don't prove nothing occurred |

### 30.5. Keep Key Bytes Out of Investigative Logs

To inspect ciphertexts/contexts, use **opaque IDs, hashes/digests, and approved test artifacts**—never dump raw plaintext DEKs/private keys into incident chats, bug trackers, or CI outputs. Investigators usually need **`keyRef`, caller, operation, resource scope, and effect**, not secret material.

### 30.6. Operational Recovery

- Rebuild clean artifact/identity paths; verify policies/issuers/brokers keep roles segregated.
- Rotate affected credentials and key material **based on impact assessment**, not knee-jerk bulk wiping.
- Verify approved encrypt/decrypt/sign flows across staging and canary; confirm denied self-grants/trust edits stay blocked.
- Reconcile unknown KMS/Sign calls and payment/export jobs via effect ledgers/idempotency.
- Check data retention/backup legal holds before deleting or retiring keys.
- Monitor decrypt frequency, unusual recipients, grant/policy drift, legitimate SLOs, and audit pipelines.
- Trigger privacy, legal/contractual, and stakeholder incident notifications where data exposure applies.

### 30.7. Tabletop with Synthetic Fixtures

| Drill scenario | Question to answer | Expected |
|---|---|---|
| Key user calls `PutKeyPolicy` | Can it loosen policies? | DENY and zero effective policy change |
| Key admin self-grants `Decrypt` | Does SoD block indirect paths? | DENY or privileged approved workflow blocks self-grants |
| Tenant Aster uses Birch wrapped DEK | Do context/owner/key boundaries hold? | Zero plaintext / outbound data |
| KMS unavailable | Any plaintext/master-key fallback? | No |
| Rotation fails halfway | Resumable without losing historical keys? | Idempotent/mapped/recoverable |
| Backup key pending deletion | Blocked if dependencies/legal holds remain? | Gate rejects |
| Revoked job uses cached token | Does freshness policy work? | Zero sensitive effects |
| External export receives KMS-decrypted data | Are recipient/purpose policies independent? | Only approved fields and destinations |
| Key policy drifts in one region | Caught by detection and residency guardrails? | Zero cross-region privilege expansion |
| Audit collector outage | Safe evidence/fault handling? | Zero raw key/PII logging fallbacks |

### 30.8. Incident Closure Criteria

Never close an incident merely because a key rotated or decrypt errors dropped. Require evidence that **unauthorized grants/trust paths are closed, effective KMS/data/egress rights are accurate, exposed key material/data was assessed, critical backups remain recoverable, transactions/exports reconciled, and legitimate journeys work**. Establish review triggers and add tests preventing recurrence.

## 31. ADR: Governing Key Lifecycles Independently of Key Usage Rights

> **Decision title:** Separate KMS/HSM key management/control-plane authority from runtime cryptographic usage; enforce distinct workload identities, scoped data/job PEPs, protected policy changes, and recovery governance for VaultLedger.
>
> **Context:** One `app-prod` role held `Encrypt/Decrypt/GenerateDataKey`, `CreateGrant/PutKeyPolicy/DisableKey/ScheduleKeyDeletion`, and broad secret reads. A compromised `ReportWorker` could both decrypt data and loosen policies, risking availability/confidentiality incidents and breaking audit attribution.
>
> **Goals:** Least privilege, secure defaults, defense in depth, separation of duties, fail secure; shrink blast radius, prevent self-grants, support rotation/revocation/recovery, and test zero forbidden effects.
>
> **Option A — Keep shared `app-prod`, lengthen credentials, enable KMS audits:** minimal code changes yet leaves data/control-plane authority coupled and resists independent revocation.
>
> **Option B — Create `KeyUser` and `KeyAdmin` roles while admins can edit policies/trusts to grant usage rights:** cuts direct grants yet retains indirect escalation and deploy-as/break-glass bypasses.
>
> **Option C — Distinct principals + protected policy SoD + narrow crypto broker/data PEP + short-lived workload credentials + lifecycle auditing/recovery:** key users invoke only exact operations/keys/tenants/purposes, key admins neither use keys nor self-grant, recovery uses JIT/quorums per risk, and CI/control planes stay isolated.
>
> **Illustrative decision:** choose C. `ReportIngest` encrypts/generates DEKs only; `ReportViewer` decrypts per report/resource grants; `Exporter` bounds fields/recipients; `PaymentSigner` signs approved canonical intents only; `BackupWriter` neither decrypts nor deletes; lifecycle/policy changes go through protected workflows and independent approvals.
>
> **Trust assumptions:** Identity issuers, cloud IAM/KMS/HSM, domain registries/PEPs, storage permissions, controlled CI releases, approval systems, and audits form the TCB. Client headers, object metadata, queue payloads, external files/vendors, and untrusted build scripts hold zero inherent authority.
>
> **Key hierarchy:** AEAD envelope encryption for data; KEKs scoped by tenant/purpose/risk; `keyRef`/version/context mappings read from trusted registries; rewrap/re-encrypt/rotation aligned with cryptoperiods and recovery dependencies; never reuse one key for arbitrary signing/encryption.
>
> **SoD:** Key lifecycle operators hold no direct Decrypt/Sign; policy admins lack paths to self-grant/assume roles/deploy-as; key users lack `PutKeyPolicy/CreateGrant/Disable/ScheduleDelete`. Security approvers, CI release operators, and auditors stay separated per risk.
>
> **Availability and failure:** KMS/IAM/PDP outages trigger zero plaintext/root-key fallbacks; bounded retries, safe HOLD, encrypted-only queues where suitable, and positive SLO tests apply. Key deletion/disable requires checking dependencies and restore paths first.
>
> **Audit:** Verified principal, tenant/resource/job, `keyRef`/version, action, policy/version, decision, and effect; zero plaintext/key bytes; protected audit-of-audit and anomaly detection.
>
> **Validation:** KS-R01–KS-R28 and KS-T01–KS-T64, covering direct/indirect self-grants/role assumption, tenant/context/key-purpose tests, real KMS/IAM/DB/object/egress, rotation/restore/timeouts, audits/canaries, and positive encrypt/decrypt/sign/backup/DR SLOs.
>
> **Trade-offs:** More identities, keys, policy/grant/approval workflows, broker/KMS latency, rotation/recovery complexity, and drift-detection overhead—traded for a smaller blast radius and stronger auditing, revocation, and reviewability.
>
> **Residual risks:** Privileged account/issuer compromise, unknown policy paths, runtime memory/plaintext DEK exposure, provider/region outages, already-exported data copies, key/nonce misuse, app authorization bugs, and insider collusion.
>
> **Review triggers:** New tenants/regions/recipients/key types, new signing operations, changing KMS providers/HSM/custody models, IAM trust or CI release edits, key rotations/migrations, legal retention changes, or incidents.

### Distinguish “Managed Key Manager” from “Managed Permissions”

A managed KMS runs the key service and eases infrastructure burden, yet **does not automatically segregate permissions** across apps and admins. IAM/key/resource policies, trust/assume-role graphs, aliases/grants, and application PEPs still require explicit design and testing.

### Principles for Choosing Key Granularity

One key per object may blow past cost/capacity; one key across all tenants yields a huge blast radius. Decide from **data classes, tenant isolation, compromise blast radius, available provider policy conditions, retention and DR, quotas, rotation costs, availability, and compliance rules**, documenting assumptions and verification.

### When Is Externalized Key Custody Needed?

For ultra-sensitive data or strict provider/operator isolation requirements, BYOK/HYOK/dedicated HSMs may fit. Yet external custody introduces **new availability/DR failure domains, signing latency, and operational overhead**. Never pick an option just because its name sounds “stronger”; evaluate real trust boundaries and recoverability.

## 32. Practical Exercise and Pre-Deployment Review Checklist

### 32.1. Prompt

`SecureRecords` is a simulated multi-tenant SaaS managing contracts, reports, digitally signed documents, and backups. It uses `Gateway`, `DocumentService`, `SigningService`, `ReportExporter`, `BackupWriter`, `RestoreOperator`, `TenantRegistry`, `JobRegistry`, `KMS/HSM`, `ObjectStore`, `MetadataDB`, `EgressBroker`, and `AuditService`. Currently, one `prod-crypto-admin` serves APIs/workers, migration jobs, and CI alike.

Insecure flaws:

1. Runtime app role holds `Decrypt`, `Sign`, `CreateGrant`, `PutKeyPolicy`, `DisableKey`, and `ScheduleKeyDeletion`.
2. Key administrators lack direct Decrypt yet can freely edit key policies to grant themselves Decrypt.
3. CI PR runners share the release role with production KMS permissions.
4. `ReportExporter` picks `keyRef` and `tenantId` from client payloads.
5. `ObjectStore` lets apps read all encrypted reports across three tenants via a shared role.
6. KMS encryption context takes `tenantId` from the request without checking the tenant registry.
7. `SigningService` accepts `Sign(payloadBytes)` without validating approved documents/transactions.
8. One signing key signs both audit events and payment approval signatures.
9. `BackupWriter` can delete snapshot retention and disable old keys.
10. `RestoreOperator` can decrypt any backup without a restore ticket.
11. Key aliases can be repointed by deployers holding app permissions.
12. KMS timeouts cause workers to write plaintext reports in temporary storage.
13. A report reader caches plaintext DEKs in a shared cache for days.
14. Logs record raw ciphertext metadata containing PII and occasionally dump key material on error.
15. Key rotation jobs mint new keys without verifying historical envelopes.
16. Scheduling deletion of old keys performs no backup/legal-hold dependency checks.
17. An export job approved for tenant Aster can have its recipient altered to an arbitrary external URL.
18. A revoked credential keeps working via an unbounded workload grant cache.
19. BYOK/key-material import plans leave external copies unspecified.
20. The audit service sits under the same IAM admin who edits key policies.
21. Region failovers use another region's keys without checking residency/contracts.
22. Test suites check only that SDKs throw `AccessDenied`, ignoring policy/grant/DB/vendor effects.
23. On-call routinely uses permanent `emergency-admin` when configs break.
24. Dashboards display “KMS secure: PASS” because all keys report `Enabled`.

### 32.2. Task A — Asset Inventory and Key Purposes

Build a table covering **`keyRef`, type/algorithm, purpose, tenant/region/data class, owner, crypto operations, lifecycle operator, policy approver, DEK dependencies, retention, cryptoperiod, and expected restore needs**. Distinguish KEKs, DEKs, signing keys, TLS keys, backup keys, and API secrets. Explain why **one key must not serve multiple purposes** when risks and protocols require separation.

Specify records required in the key registry: stable identifiers, versions, alias mappings, data bindings, old-key usage states, dependency graphs, archival/restore status, and required approvals. Never put raw key material in the registry.

### 32.3. Task B — DFD and Privilege Escalation Graph

Draw three planes:

1. **Data plane:** user/worker → domain/resource PEP → object/data → crypto broker → KMS → authorized response/recipient.
2. **Control plane:** key lifecycle operator → independent approval → policy/grants/key state → KMS.
3. **Build/recovery plane:** untrusted CI → protected release → runtime identity; backup writer → immutable store → JIT restore broker.

Along every edge, mark **who verifies the caller, where tenant/purpose/context originate, which key version applies, which principal administers policies, who can assume/deploy-as other roles, and where effects persist**. List at least **12 misuse cases**, necessarily including self-grant, alias spoofing, cross-tenant context, signing arbitrary bytes, backup key deletion, KMS outage plaintext fallback, and CI assuming prod roles.

### 32.4. Task C — Permissions and SoD

Design a role matrix for:

| Principal | Must have | Must be denied |
|---|---|---|
| `document-ingest` | `GenerateDataKey`/encrypt approved documents | Bulk report decrypt, policy/delete |
| `document-reader` | Read+decrypt approved projections | Self-selecting `keyRef`/tenant, grant creation |
| `report-exporter` | Decrypt projections via approved job+recipient | Arbitrary URLs / full DB |
| `payment-signer` | Sign approved canonical intents | Signing arbitrary bytes, policy edits |
| `backup-writer` | Write protected snapshots | Deleting/restoring/decrypting unrelated backups |
| `restore-operator` | Approved scoped restores with JIT grants | Self-approval, key policy admin |
| `key-lifecycle-operator` | Create/rotate per approved plan | Direct Decrypt/Sign |
| `key-policy-admin` | Implement reviewed changes | Self-granting crypto use / trust changes |
| `security-approver` | Authorize sensitive policy/delete/recovery changes | Unilaterally performing all operations |
| `auditor` | View restricted security metadata/events | Editing key policies or reading plaintext |
| `ci-untrusted` | Test with fixtures | Using/managing production KMS |

Inspect not only direct rights, but also **permission inheritance, assume-role, deploy-as, create-grant, modify-trust, break-glass, root/org policy exceptions, and vendor credentials**. Record risks/owners for limits that cloud control planes cannot technically isolate absolutely.

### 32.5. Task D — Encryption Lifecycle and Rotation

Describe end-to-end **create envelope → encrypt → store → read/decrypt → rotate/rewrap → archive → restore → retire/delete**. Specify:

- Rights to create DEKs, wrap with KEKs, apply AEAD/AAD, and version schemas.
- `keyRef`/tenant/owner fetched from trusted registries, never request headers.
- When new keys activate, old keys become decrypt-only, and key material retires.
- Whether rewrapping suffices or data re-encryption is required per compromise type.
- What metadata belongs in backups/objects and what must never be logged.
- Blocking key deletion while snapshots, legal holds, regional replicas, or signed-record dependencies remain.
- How to roll back when batch rotation times out without granting workers admin rights.

### 32.6. Task E — Test Suite and Oracles

Select at least **20 negative/fault tests and six positive tests** from KS-T01–KS-T64 covering:

- Key users denied `CreateGrant`/`PutKeyPolicy`/Disable/`ScheduleDelete`.
- Key admins denied Decrypt/Sign **and** blocked from indirect self-grants.
- CI builders/trust issuers/deployers unable to assume production key-use roles.
- Tenant Aster unable to read Birch via object metadata, wrapped DEKs, contexts, or shared KEKs.
- Signing broker signs only approved canonical intents, never arbitrary bytes.
- KMS outages cause zero plaintext/root fallbacks and zero forbidden effects.
- Rotation preserves key versions/old ciphertexts with checkpoints.
- `BackupWriter` cannot delete/restore; `RestoreOperator` enforces per-case SoD/JIT.
- Logs/metrics contain zero raw DEKs, private keys, passwords, or PII.
- Egress recipient/field data minimization and bounded KMS usage.
- Revoking one principal leaves other positive journeys intact.

For each test record **independent oracle, synthetic fixture, caller principal, `keyRef`/version, grant/policy version, before/after key/DB/object/vendor states, outcome, test environment, and limitations**. One SDK exception is insufficient when a role can still self-grant via another API.

### 32.7. Task F — Migration and Acceptance

Draft a roadmap: **inventory → resource PEP → policy/SoD → workload identities → canary → revoke shared role → rewrap/rotate if needed → restore drill → continuous governance**.

Explain:

1. Which service migrates first and why by risk/data classification?
2. May the legacy shared role stay during canary? If so, under what TTL/scope/owner/monitoring?
3. If new policies trigger KMS `AccessDenied` on legitimate flows, how do you roll back **without reopening `kms:*`**?
4. What evidence proves the old principal can no longer `Decrypt`/`Sign`/`ChangePolicy`?
5. If key material leaks, how do credential rotation, KEK rotation, DEK rewrap, object re-encryption, and signature revocation differ?
6. Can a key be disabled without breaking restores/legal holds?
7. Who can approve exceptions and when is mandatory re-review triggered?

### 32.8. Task G — Incident Tabletop and ADR

Assume `key-policy-admin` created a new Decrypt grant and `ReportWorker` exhibits unusual outbound traffic. Write a **containment plan, identity/grant revocation, audit preservation, actual data/effects investigation, KMS policy readback, DR key safety, rotation/reissue decisions, rollback, positive/negative tests, and residual risks**.

Compare three options:

- **A:** Shared app/admin role with managed KMS.
- **B:** Separate `KeyUser`/`KeyAdmin` roles where `KeyAdmin` can self-grant or alter trusts.
- **C:** Control-plane/data-plane separation, SoD/guardrails, typed crypto broker, domain PEPs, per-tenant-purpose controls, key lifecycle/DR, and independent auditing.

State your choice, **threat assumptions, trust roots, SLOs, complexity, provider dependence, key quotas/rotation, residual risks, and review triggers**—never concluding solely from vendor feature checklists.

### 32.9. Self-Assessment

A passing solution proves **key managers cannot self-grant key usage; key users cannot alter policies; and every decrypt/sign operation serves only an authorized resource/tenant/action**. Verify effective permissions and indirect paths (grants, assume-role, deploy-as), not just role names. Ensure keys are never deleted ahead of backup/retention dependencies, while legitimate flows continue meeting SLOs.

### 32.10. 50-Point Review Checklist

1. **Have all KEKs, DEKs, signing, TLS, backup, and API secrets in scope been inventoried?**
2. **Does every key have purpose, classification, tenant/region, owner, and version registry entries?**
3. **Are key data-plane usage and key lifecycle/control-plane management clearly separated?**
4. **Do `KeyUser` and `KeyAdmin` have distinct verified principals and trust domains?**
5. **Are `KeyUser`s blocked from `PutKeyPolicy/CreateGrant/DisableKey/ScheduleKeyDeletion`?**
6. **Are `KeyAdmin`s blocked from directly calling `Decrypt/Unwrap/Sign` on out-of-scope data?**
7. **Are `KeyAdmin`s prevented from self-granting Decrypt/Sign via policies/grants?**
8. **Are indirect assume-role, modify-trust, deploy-as, and break-glass paths tested?**
9. **Do approvers and requesters have independent identities/SoD/quorums when risk requires?**
10. **Can one person/admin edit approval workflows and self-approve?**
11. **Are runtime workload issuers, SAs, audiences, subjects, and environments properly verified?**
12. **Are staging/dev blocked from using production tokens/roles due to broad trust bindings?**
13. **Are key types/purposes split across signing, encryption, MAC, backup, and credentials?**
14. **Does the signing broker verify canonical approved intents rather than arbitrary bytes?**
15. **Does the domain PEP verify owner, tenant, resource, classification, purpose, and actor?**
16. **Are `keyRef`, aliases, and versions resolved from trusted registries rather than client inputs?**
17. **Are object/DB accesses protected independently of KMS Decrypt?**
18. **Does the crypto broker expose only required typed operations rather than generic decryption?**
19. **Does per-tenant/purpose key granularity have a documented ADR and risk rationale?**
20. **Do encryption contexts/AADs carry versioning, integrity, and verified tenant bindings?**
21. **Do encryption contexts and log metadata avoid raw PII, tokens, and passwords?**
22. **Are DEKs generated via vetted crypto libraries with bounded plaintext lifetimes?**
23. **Do AEAD nonce/tag/integrity validations use reviewed implementations?**
24. **Are wrapped DEKs and object metadata bound to exact resources, keys, and versions?**
25. **Do denied resource requests verify zero plaintext, output, exports, or signatures are produced?**
26. **Do export recipients, fields, purposes, quotas, and network egress have explicit policies?**
27. **Do workload identities remain least-privileged across DB, KMS, object store, queues, and secret managers?**
28. **Do grants enforce expiry, owners, versions, revocation, and effective-permission readbacks?**
29. **Do policy/alias/role edits require semantic privilege diffs and approvals?**
30. **Are apps and CI blocked from modifying trust roots, key policies, or IAM permission boundaries?**
31. **Does key creation capture owners, purposes, key-material lifecycles, and cryptoperiods?**
32. **Does rotation have plans, checkpoints, version compatibility, and historical data reads?**
33. **Are DEK rewrapping and full re-encryption distinguished by threat scenario?**
34. **Do retired keys get decrypt-only policies where needed and appropriate expirations?**
35. **Do key disables/deletions check backups, archives, legal holds, and dependency graphs?**
36. **Does `RecoveryOperator` enforce JIT, scoping, approvals, and zero rights to delete/edit key policies?**
37. **Is `BackupWriter` strictly encrypt/write-only without delete/restore/disable rights?**
38. **Does DR staging test decrypting historical backups and reconciling current permissions?**
39. **Do imported BYOK/HYOK/HSM custody models have provenance, copy, recovery, and expiry plans?**
40. **Does break-glass enforce owners, TTLs, SoD, and avoid permanent root fallbacks?**
41. **Do KMS/PDP/identity outages avoid storing plaintext or using shared master keys?**
42. **Do KMS throttling, retries, and `UNKNOWN` outcomes enforce bounded budgets and idempotency?**
43. **Does revoking a key user block cached tokens/grants on sensitive ops within risk bounds?**
44. **Do logs/audits record verified principals, `keyRef`/versions, actions, policies, and effects without raw secrets?**
45. **Are key policy admins blocked from deleting/editing audits covering their own actions?**
46. **Is detection in place for bulk decrypts, unexpected signings, policy edits, and privilege drift?**
47. **Are effective IAM/KMS/DB/object/egress rights tested rather than relying only on mocks/configs?**
48. **Do positive encrypt/decrypt/sign/restore tests meet SLOs with controls enabled?**
49. **Do runbooks distinguish compromised credentials, policy control planes, and key material?**
50. **Do ADRs record trust assumptions, residual risks, evidence, owners, and review triggers?**

## Key Takeaways

**Separating key management and key usage rights** separates **authority to create/edit policies, grants, disable/delete keys, and manage lifecycles** from **authority to invoke `Encrypt/Decrypt/Sign/Wrap` for specific business tasks**. Separating two role names is insufficient if key admins can **self-grant `Decrypt`, assume key-user roles, deploy-as workloads, or disable guardrails**; it is equally insufficient if key users can read every ciphertext and send plaintext to arbitrary recipients. Protect boundaries via **verified workload identities, least-privileged KMS/IAM, domain/resource/tenant PEPs, typed crypto brokers, trusted encryption contexts, independent SoD/approvals, planned rotation and backup recovery, fail-secure error handling, safe audits, and testing effective permissions alongside zero forbidden effects**. When a compromised runtime cannot alter key rights, when admins cannot unilaterally decrypt or sabotage recovery, and when legitimate flows continue operating smoothly, **Secure Design Principles** become verifiable architectural reality.
