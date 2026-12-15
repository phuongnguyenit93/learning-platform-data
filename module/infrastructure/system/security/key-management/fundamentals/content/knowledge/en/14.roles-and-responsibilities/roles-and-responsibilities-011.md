# Quorum approval

> **Chapter:** Roles and responsibilities  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is quorum approval?

**Quorum approval (approval by a minimum number of authorized authorities)** is a mechanism requiring a **sufficient and properly qualified set of independent approvers** to consent before a system allows a sensitive change or cryptographic operation to proceed. The rule is typically expressed as **M-of-N**: at least **M** out of **N** eligible individuals/units must approve, alongside additional constraints on roles, scope, expiration, and independence.

Example: an organization designates three people authorized to review destroying a **root KEK** (Key Encryption Key); policy requires **2-of-3**, including **at least one person from Security**. A request bearing two signatures from the same person does not satisfy quorum; two valid individuals both in operations also fail if the mandatory Security role is absent. Even once two people approve, the action **is not necessarily permitted** if the key/version, dependent data, deadline, or KMS/HSM policy is no longer valid.

The objective is reducing the risk of **a single individual or single account** unilaterally generating a root key, altering policies, exporting/deleting keys, reactivating a dangerous key, or making decisions that cause data loss. Quorum approval is an **authority and workflow control**; it does not mathematically strengthen the key and cannot protect anything if an execution path can **bypass the entire approval mechanism**.

### Real-world example

A payment application stores data encrypted under DEKs (Data Encryption Keys), with DEKs wrapped by a KEK in KMS. When planning to **destroy an old KEK version**, the Key owner requires confirmation that all dependent wrapped DEKs and backups have been handled. Security reviews the risk; the custodian confirms KMS/HSM state. Only once quorum and preflight pass does the system permit executing the planned command.

**Not every cryptographic operation requires human approval.** Requiring two people to click a button for every `Decrypt` API request is impractical in most systems. Quorum normally governs **high-risk administrative operations**; valid runtime operations are governed by IAM, application logic, and pre-approved policy.

### Learning objectives

- Understand **M-of-N**, role constraints, identity verification, and approver independence.
- Distinguish **quorum approval**, **dual control**, **multi-factor authentication**, **split knowledge**, **Shamir secret sharing**, **threshold cryptography**, and **distributed consensus quorums**.
- Design approvals for **generation, import/export, activation, rotation, revocation, destruction, and IAM/KMS/HSM policy edits**.
- Allocate roles among **key owner, security approver, custodian, data owner, executor, and auditor**.
- Enforce **request binding, approval expiry, replay protection, policy versioning, auditing**, and anti-bypass controls.
- Apply a **Java 17** example and recognize the limitations of application-level quorum checks.

## 2. Understanding M-of-N: not just counting "Approve" clicks

Suppose the eligible approver group has **N = 5** members. A **3-of-5** policy demands at least three **distinct, valid identities**, yet a secure configuration must also answer:

1. Are all five currently **authorized** for this key and action?
2. Do the three represent **all mandatory roles**?
3. Was each strongly authenticated and **making an independent decision**?
4. Do all three decisions approve **the exact same request/version/parameters**?
5. Are they still valid at **execution time**?
6. Are the requester or executor barred from counting as approvers?
7. Is there any direct API path letting the action run even if quorum fails?

| Policy example | Meaning | Additional checks needed |
| --- | --- | --- |
| **2-of-3** | At least two of three eligible parties | Independent identities, exact same request, unexpired |
| **3-of-5** | At least three of five eligible parties | Eligible approver roster and per-person revocation |
| **2-of-3 + Security required** | Count met plus at least one Security approver | Security member cannot double-approve under two hats |
| **Key owner + Security approver** | Both required roles consent | Two distinct humans, not two IAM groups on one account |
| **2-of-3 custodians + 1 data owner** | Two key custodians and one data owner | Explicit rules on member/group counting and dependency scope |

**Quorum count** differs from **role constraints**. A policy can require a minimum headcount, mandate one or more specific roles, and forbid certain conflicting pairs simultaneously.

### 2.1. One person with multiple accounts is still one person

If an engineer owns two service accounts and submits two approvals using both accounts, that **does not constitute two independent approvals**. Decisions must tie to **verified real human identities (or authorized organizational identities)** backed by strong MFA/passkeys, group checks, and anti-impersonation controls. Two MFA prompts answered by the same person **do not equal two approvers**.

### 2.2. Do not turn quorum into contextless voting

A quorum decision is not "a majority in a chat channel agreed" if unauthorized members voted or scope was vague. An approval must bind to **exact key ID/version, action, resource/tenant scope, parameters, policy revision, and expiration**. Editing a request post-approval must **invalidate prior approvals**.

### 2.3. Quorum raises abuse cost but does not eliminate collusion

Two independent individuals can still suffer simultaneous account compromise or collude. Quorum **reduces single-person failure**, rather than guaranteeing defense against a large enough colluding group. For ultra-sensitive root keys, combine **role diversity, hardware-backed authentication, independent auditing, key ceremonies, short time bounds, and execution-path controls**.

## 3. Quorum approval vs. similar mechanisms

Terms like "multi-party," "two-person rule," and "M-of-N" appear in both **governance** and **cryptography**, yet must never be conflated.

| Mechanism | Guaranteed when configured right | Not guaranteed by itself |
| --- | --- | --- |
| **Quorum approval (workflow)** | Sufficient authorized decisions precede the action | Key bytes split into shares; KMS blocking bypass paths |
| **Dual control / two-person rule** | Action requires at least two independent principals | Flexible M-of-N rules or threshold cryptographic protection of material |
| **Separation of duties** | Separates requester, approver, operator, auditor | That a command met quorum if request checks are missing |
| **Multi-factor authentication (MFA)** | One identity proves multiple authentication factors | That **multiple people** approved |
| **Split knowledge** | No single party knows the full secret per split scheme | An approval workflow tied to key usage and cryptoperiod |
| **Shamir secret sharing (k-of-n)** | Secret can reconstruct from k valid shares per scheme | Parties approving a command; preventing post-reconstruction export |
| **Threshold signature / threshold cryptography** | Multiple parties jointly compute operations without assembling raw private key in one place (when designed so) | Authenticating business intent, tenant, or requester |
| **Distributed consensus quorum** | Enough nodes agree in a distributed protocol | Enough authorized humans consented to delete a key |

### 3.1. Clarifying examples

An HSM holds a **non-exportable private key**. Security configures a workflow requiring **2-of-3 approvers** before calling `ScheduleDeletion`; this is **quorum approval**. The private key stays intact inside the HSM and is never split into pieces.

Another system splits a **recovery secret** into five shares requiring three shares to reconstruct. That is **3-of-5 secret sharing**. Holding enough shares **does not mean** the holder is authorized to use the secret to sign or decrypt unless the system also validates request/policy.

A **threshold signing** scheme may require two members to jointly produce a signature without ever reconstructing the private key outside controlled shares. That is an extra **cryptographic** property; authorization prior to signing is still required.

**Conclusion:** whenever someone says "3-of-5 quorum," always ask: **three human approvers, three recovery shares, or three participants in a cryptographic computation?**

## 4. Roles and responsibilities in key approvals

The **key owner** owns purpose, policy, cryptoperiod, and operational impact; the **custodian** operates key-protecting infrastructure; the **security approver** evaluates risk and compliance; the **data owner** confirms data impact; and the **auditor** verifies evidence.

| Role | Responsibility on high-risk requests | Permissions not granted by default |
| --- | --- | --- |
| **Requester / initiator** | Submits request with justification, key ID/version, impact, and rollback | Self-approving own request |
| **Key owner** | Governs purpose, dependent data, cryptoperiod, and change scope | Holding all `Sign`, `Decrypt`, `ExportKey`, `DeleteKey` |
| **Security approver** | Assesses incidents, baselines, policy, and security impact | Executing commands directly outside controlled paths |
| **Data owner** | Confirms retention, backups, and data-loss/recovery risk | Granting rights on signing private keys or root KEKs |
| **Key custodian / KMS operator** | Prepares and executes policy-compliant APIs; verifies state | Self-approving deletion of keys they operate |
| **Approval service** | Verifies identities, eligibility, request binding, quorum/expiry | Storing raw private keys or making business decisions for owners |
| **Execution broker** | Invokes KMS/HSM APIs once valid authorization holds | Bypassing policy via unchecked privileged accounts |
| **Auditor / monitoring** | Inspects provenance, integrity, and execution outcomes | Modifying/deleting audits or re-enabling revoked keys |
| **Incident commander** | Triggers authorized emergency containment commands | Destroying keys before recovery checks unless explicitly permitted |

**RACI** clarifies: **R** executes directly, **A** holds final accountability, **C** is consulted, and **I** is informed. Quorum defines **which approvers count**; the two concepts relate closely yet are distinct.

### Reference RACI

| Action | Key owner | Security | Custodian | Data owner | Auditor |
| --- | --- | --- | --- | --- | --- |
| Approve root KEK generation profile | **A** | C / independent approver | R | C | I |
| Generate private signing key in HSM | **A** | Independent approver if policy mandates | **R** | C | I |
| Scheduled primary KEK cutover | **A** | C / approver per risk tier | **R** | C | I |
| Emergency revoke `Sign` on compromise | C | **A** | **R** | I | I |
| Destroy KEK after confirming zero backup deps | **A** | Independent approver | **R** | **C / confirm** | I |
| Audit decisions and exceptions | C | C | C | I | **R** |

**Never derive IAM permissions straight from A/R columns.** RACI defines accountability, whereas API permissions must be configured separately and tested—especially for destructive calls.

## 5. Operations needing quorum vs. operations that shouldn't be needlessly blocked

**Risk-based policies** decide which actions need one, two, three, or more approvers. The thresholds below are **design examples only**, not mandatory rules from any standard or cloud vendor.

| Activity | Governance suggestion | Rationale |
| --- | --- | --- |
| Generate **root KEK / root signing key** | Owner + Security quorum or M-of-N ceremony | Wide impact and potentially long lifetime |
| **Import/BYOK** sensitive private keys | Quorum, generation source and import controls | Key may have existed outside boundaries; needs traceability |
| Edit IAM/key policy expanding `Decrypt/Sign/Export` | Independent quorum | Permission edits can defeat all other control layers |
| Export or back up raw keys when permitted by policy | Strict quorum, controlled channel | Risk of key material copying |
| Switch **primary KEK** on tested rotation | Risk-tiered approval or pre-approved automation | Avoid downtime waiting for manual clicks every time |
| Destroy key version with dependent data | Quorum + backup/restore confirmation | Risk of irreversible data loss |
| Revoke privileges of a compromised principal | **Emergency containment per runbook** | Do not wait for quorum while attacker continues acting |
| Create **ephemeral TLS session keys** | Automated via standard protocols | Never require human sign-off per session |
| Routine data encryption/decryption API calls | IAM, tenant authorization, and key usage policy | Per-request quorum rarely fits; rare ultra-high-risk exceptions only |
| Assess backups and crypto-erasure | Quorum for destroy step, data-owner sign-off | Distinguish revocation from irreversible destruction |

### Protecting changes to the quorum policy itself

If any single admin can lower a threshold from **3-of-5 down to 1-of-1**, every prior quorum becomes theater. Therefore, **edits to approver lists, thresholds, role constraints, key policies, root trust anchors, and execution broker permissions** must be guarded by controls **at least as strong as what they govern**, or by independent oversight systems.

An effective model uses **versioned policies, two-person reviews on changes, independent pre-deploy checks, immutable auditing, and verification of effective KMS/HSM permissions**.

## 6. Approving **exactly what**? Request binding

Quorum means nothing unless all approvals reference **the exact same semantically immutable change**. A request should specify:

| Field | Purpose |
| --- | --- |
| `requestId` | Unique identifier supporting idempotency |
| `keyId` and **`keyVersion`** | Points to exact key material; never rely solely on a `current` alias |
| `action` | `CREATE_ROOT`, `ROTATE_KEK`, `EXPORT`, `SCHEDULE_DESTROY`... |
| `tenant/environment/region` | Constrains target and workload scope |
| `requestedBy`, `executor` | Enforces role separation from approvers |
| `parameters` | Algorithm, scope, deletion delay, policy delta, approval dependencies |
| `policyId` / `policyRevision` | Approves under exact rule version |
| `createdAt`, `expiresAt` | Prevents approvals from living indefinitely |
| `intentDigest` | Fingerprint of a **canonical, unambiguous** request representation |
| `evidenceRefs` | Preflight outputs, backup dependency reports, impact assessments |

**Changing one meaningful byte of a request must require re-approval.** For instance, approving **destroy `kek-v4` after 30 days** must never let an executor flip parameters to **destroy `kek-v3` immediately** or widen scope across all tenants.

### 6.1. Binding digests are not automatic signatures

A **SHA-256 digest** can be computed over a canonicalized request with **explicit field lengths** and policy revision. Digests detect tampered requests when reconciling approvals, yet **a public digest does not authenticate who approved**. Approvals must be backed by **identity services, signatures/MACs, secure sessions, or trusted state stores** per architecture.

Never naively concatenate strings like `keyId + action + parameters` where values can collide ambiguously. Use **deterministic serialization** covering every decision-relevant field.

### 6.2. Approvals expire and go stale

Each approval should carry:

- Identity and role **authenticated at approval time** and rechecked for eligibility at execution per policy.
- Request ID and **intent digest** matching the stored record.
- Issue timestamp, **expiration**, and cancellation status if withdrawn by the reviewer.
- **Policy version** and key state valid at execution time.

If a key was revoked, policy changed, an owner left the organization, or dependent data shifted materially, never reuse an old approval to legitimize a new operation.

## 7. Execution architecture: the approval service must block real actions

A common architecture uses an **approval workflow** for decisions and an **execution broker** holding scoped permissions to invoke KMS/HSM.

~~~mermaid
sequenceDiagram
    participant Req as Requester
    participant WF as Approval service
    participant IAM as Identity / policy source
    participant Owner as Key owner approver
    participant Sec as Security approver
    participant Exec as Execution broker
    participant KMS as KMS / HSM
    participant Audit as Audit log
    Req->>WF: Submit request with key/version/action/parameters
    WF->>IAM: Verify requester and active policy
    IAM-->>WF: Policy revision + approver eligibility
    WF->>Owner: Send immutable request digest for review
    Owner->>WF: Authenticated approval
    WF->>Sec: Send same request digest for review
    Sec->>WF: Authenticated approval
    WF->>WF: Verify quorum, distinct identities, roles, expiry
    WF->>Exec: Short-lived, single-use, scoped permit token
    Exec->>IAM: Revalidate policy/rights and key state
    IAM-->>Exec: Latest permit/deny
    Exec->>KMS: Execute exact approved action + key version
    KMS-->>Exec: Result / actual state
    Exec->>Audit: Record execution result, request ID, key/version
    Exec-->>WF: Receipt + reconciliation status
~~~

**This diagram is a logical model**, not a universal KMS API. The "Permit token" must feature **anti-forgery, short lifetime, single-use, and binding to action/key/version**; a client-supplied `approved=true` boolean can be trivially forged.

### 7.1. Zero direct bypass paths

If a workload can call `DeleteKey` directly via its own IAM permissions, web-UI quorum **protects nothing**. Sensitive operations must be restricted so **only the authorized broker or native HSM multi-party controls** can execute them. Simultaneously protect **credential issuance and IAM modifications on the broker**, blocking admins from editing policies to route around it.

### 7.2. KMS/HSM platforms vary in capability

Some HSMs provide **native multi-person authorization, key ceremony quorums, or hardware-protected tokens/roles**. Many managed KMS services offer only **IAM/key policies** without native M-of-N approval workflows on every API. When native quorum is unavailable, combine **approval service + broker + IAM direct-access deny**, test for bypasses, and constrain administrative overrides.

**Meeting an approval quorum never proves a key is non-extractable.** Verify key class, generation boundary, export policy, and actual HSM/KMS capabilities.

### 7.3. Blocking TOCTOU

**TOCTOU (time-of-check to time-of-use)** arises when a request is approved under older state/policy yet **key state/version or permissions shift** before calling KMS. The broker must recheck **policy revision, key state, pending deletion, expected version, and parameter constraints** right at execution.

For database state updates, use **compare-and-swap/version checks or transactions** to claim a request exactly once. Because KMS is an **external service** lacking cross-system transactions by default, implement **idempotency, reconciliation, actual-state verification, and recovery for ambiguous errors**.

## 8. Separation of duties, independence, and emergency privileges

**Separation of duties (SoD)** requires more than two `Approve` buttons. Separate:

- **Requester:** proposes and supplies rationale, scope, key reference, and impact.
- **Approver:** evaluates without incentives or permissions to rubber-stamp own requests.
- **Executor:** runs only after the policy engine authorizes execution.
- **Auditor:** reconciles evidence without permission to alter or erase history.

Strict policies may bar **requesters/executors from counting toward quorum**, require approvers from **Security and Key owner** to be distinct humans, or add **data owner** sign-off before destroying a KEK still referenced by backups. Rules calibrate to operation/risk class.

### 8.1. Guarding against collusion and compromise

Risk-reduction measures include:

1. **Identity proofing and strong MFA**; never count two accounts controlled by one person as two members.
2. **Role diversity**: mandate members from separate governance domains, not just one ops team.
3. **Signed/authenticated approvals** bound to request digests and anti-replay challenges.
4. **Short expirations**, revocable approval status, non-transferability across requests.
5. **Anomaly alerts** when the same pair always approves destructive actions or approves suspiciously fast.
6. **Independent immutable auditing**, reviewing overrides and policy edits.

Quorum does not replace code reviews, security training, change management, or abuse monitoring.

### 8.2. "Break-glass" during incidents

If a private signing key is suspected compromised and an attacker is forging signatures, waiting for three approvers across three time zones **prolongs damage**. Therefore design an **emergency containment path**: Incident commander/IR holds authority to **immediately suspend `Sign`, revoke principals/sessions, or block access** per runbook, without waiting for the full quorum of **permanent destruction**.

Break-glass must:

- Cover only **approved actions and targets** (e.g., disabling a signing path, never unilateral key export).
- Use strongly protected emergency identities, **short TTL**, immediate alerts, and immutable logs.
- Require **post-incident review and approval** to address aftermath, preventing standing permanent emergency access.
- Be **drilled**; never allow shortcuts re-enabling confirmed-compromised keys without risk review.

**Rapid containment and permanent key destruction are different decision tiers.** Never cite emergency urgency to skip backup/retention checks on a destructive call that could erase legitimate data.

## 9. Threshold cryptography and Shamir: related yet distinct from approval quorums

For root secrets or recovery keys, organizations may use **Shamir Secret Sharing (SSS)**: splitting a secret into **n shares** such that at least **k shares** are needed to reconstruct it per design. In an ideal scheme, fewer than k shares reveal no information to recover the secret.

### 9.1. Mathematical idea

Over a suitable finite field, the dealer picks a random polynomial of degree `k-1`:

\[
f(x) = s + a_1x + a_2x^2 + \cdots + a_{k-1}x^{k-1},
\]

where `s = f(0)` is the secret and the `i`-th share is `(i, f(i))`. From **k distinct points**, interpolation recovers `f(0)`. Coefficients, finite fields, and randomness sources must follow rigorous standards; this explains the principle, **not a guide to writing custom secret sharing from scratch**.

| Aspect | M-of-N workflow approval | k-of-n secret sharing |
| --- | --- | --- |
| What is controlled | Authority to execute a specific action | Ability to reconstruct a secret |
| Criteria | Approvers, roles, deadlines, action/key version | Valid shares, at least k pieces |
| Can audit "why action was approved"? | Yes, when workflow is well-designed | Does not inherently capture business intent |
| Must raw key appear upon use? | Not necessarily | **Reconstruction can expose secret** unless boundary is guarded |
| Best suited for | Approving rotate, export, delete, policy edits | Recovery/escrow under trust model |

### 9.2. Threshold signatures and key ceremonies

A **threshold signature scheme** lets multiple parties jointly sign **without ever assembling the full private key in one party's RAM**, depending on algorithm/implementation. This **differs** from gathering k shares and reconstructing the private key on a regular server to sign.

A **key ceremony** for a root of trust may combine **dual control, split knowledge, smart cards, HSM roles, tamper-evident evidence, quorum approvals, and threshold cryptography**. Each solves **a distinct problem**:

- Quorum approval: who decides initialization/recovery/deletion?
- HSM/non-extractability: within what boundary does key material stay?
- Split knowledge/threshold: can one party hold or wield the entire key?
- Audit: how do we prove decisions and operations happened properly?

Never treat "three shares assembled" as proof that a recovery request was **approved by Security and the owner**.

## 10. Quorum approval across every key lifecycle phase

Quorum must be **designed end-to-end across the key lifecycle**, not bolted solely onto `Delete`.

~~~mermaid
flowchart TD
    Plan[Key owner defines purpose, risk, and policy] --> Request[Create immutable change request]
    Request --> Quorum{Quorum/roles/expiry satisfied?}
    Quorum -->|No| Denied[Reject, audit, do not execute]
    Quorum -->|Yes| Preflight[Revalidate policy, state, dependencies]
    Preflight -->|Fail| Denied
    Preflight -->|Pass| Exec[Execution broker / KMS-HSM]
    Exec --> Evidence[Actual state + audit receipt]
    Evidence --> Stage{Key lifecycle stage}
    Stage --> Generate[Generation / Import]
    Stage --> Activate[Activation / Policy change]
    Stage --> Rotate[Rotation / Rewrap]
    Stage --> Revoke[Revoke / Containment]
    Stage --> Destroy[Destruction / Crypto-erasure]
~~~

### 10.1. Generation and import

**Root KEKs**, long-lived private signing keys, or shared multi-system keys may require quorum prior to generation. Approvals should bind to **algorithm, key size/curve, provider/HSM boundary, exportability, usage, and owner**.

If policy requires a private key to be **generated non-exportably inside an HSM**, quorum approval to "create a key" **does not authorize** generating a key with `KeyPairGenerator` on a laptop and importing it. Technical attributes still must be enforced by KMS/HSM.

### 10.2. Activation and primary switch

When promoting a key version to **Active**, check `activationAt`, cryptoperiod, trust/public-key distribution, IAM, and consumer readiness. When shifting primary/alias from `v4` to `v5`, the approval must **bind the exact target version** and conditions for stopping new protections under `v4`. Never let executors redirect the alias to a different version post-approval.

### 10.3. Rotation

Routine rotation may be **automated under an approved policy**. Quorum should protect **approving rotation policy, algorithm shifts, root key replacements, or wide-impact cutovers**, rather than forcing human approval on every DEK generation.

In envelope encryption, **rewrapping DEKs** under a new KEK can suffice for routine KEK rotation; if **a DEK was exposed**, evaluate **new DEKs and re-encryption**. Quorum reviewers must inspect backup/dependency check outputs, not just a "rotation succeeded" status line.

### 10.4. Revocation and compromise

Upon key exposure, **halt dangerous `Sign/Decrypt/Unwrap` rights immediately** under delegated emergency IR authority. Quorum approvals may still govern **replacing trust roots**, long-lived keys, or broad data remediation; never let a slow M-of-N process delay containment while an attacker is active.

**Revoke** does not erase raw keys an attacker already extracted. If both KEK and wrapped DEKs were exfiltrated, rewrapping current copies does not delete old ones; assess impact on DEKs and ciphertexts.

### 10.5. Destruction

Destroying a KEK can render **backups and ciphertexts unrecoverable**; verify thoroughly:

- Exact **key ID/version**, never a dynamic alias.
- Zero remaining DEKs, wrapped DEKs, archives, or backups requiring this key—or explicit approval for intentional crypto-erasure.
- Data owner confirms retention and legal holds.
- Restore tests or migration evidence per runbook.
- Provider deletion waiting period and cancellation semantics understood.

An approval for **`SCHEDULE_DESTROY` does not automatically authorize `DELETE_IMMEDIATELY`**. Where providers use PendingDeletion, verify exact key/version and actual state afterward.

## 11. DEK, KEK, and quorum in envelope encryption

### Why does a KEK warrant special quorum?

In **envelope encryption**, DEKs encrypt data and KEKs wrap DEKs. A **high-tier KEK** may protect millions of records across many DEKs and backups. **Export, Disable, Rotate, and Destroy** on a KEK reach far beyond one record, fitting a **risk-based quorum policy**.

~~~mermaid
flowchart LR
    Data[Data owner: data, retention, legal hold] --> Preflight[Dependency preflight]
    Owner[Key owner: lifecycle, key version] --> Quorum[Quorum approval]
    Security[Security approver] --> Quorum
    Preflight --> Quorum
    Quorum --> Broker[Execution broker]
    Broker --> KMS[KMS/HSM managing KEK]
    KMS --> DEKs[Wrapped DEKs + version references]
    DEKs --> CT[(Ciphertexts / backups)]
    Broker --> Audit[Audit + reconciliation]
    Quorum --> Audit
~~~

### Risk-based policy examples

- **Encrypting new records with DEKs:** no per-record quorum; apps enforce tenant authorization and nonce uniqueness.
- **Generating DEKs per approved profile:** usually automated via KMS/appropriate KeyGenerator.
- **Scheduled primary KEK switch:** approval per risk tier or authorized automation with canary/rollback.
- **Policy edit enabling KEK export:** strict quorum, or outright prohibition if policy bans export.
- **Destroying root KEK:** M-of-N with Security and owner, plus **data owner sign-off on backups/dependencies**.

**Never treat quorum as an IAM substitute:** a successful KMS `Unwrap` does not authorize reading another tenant's record. Apps enforce resource authorization, while broker/KMS enforce key usage/identity.

## 12. Quorum for private signing keys, PKI, and trust

For private signing keys backing invoices, transactions, or CAs, two layers exist:

1. **Key material governance:** generate, import, rotate, export, destroy, grant `Sign`.
2. **Trust governance:** issue certificates, update JWKS/public key registries, swap trust anchors, revoke certificates, evaluate historical signatures.

Quorum in layer (1) **does not automatically update** verifiers in layer (2). If a private key leaks, systems may have to **block new signing** at the HSM and **revoke trust/certificates** at CA/registries while pushing updates to client caches.

**Mathematically valid signatures do not prove legitimate transactions.** For historical documents, `Signature.verify() == true` cannot tell whether a signature preceded compromise or carried business approval. **Trusted timestamps**, certificate chains, CRL/OCSP status, and historical trust policies are needed.

### CA key ceremonies

Actions like generating root CA keys, enabling root signing, swapping trust anchors, or exporting recovery shares carry **very high risk**. A key ceremony may mandate:

- Approved HSM, participants with defined roles.
- M-of-N approvals and/or physical smart cards/shares per design.
- Minutes, independent witnesses, key attribute checks, and auditing.
- Separate approval per action; never treat "approval to create a CA key" as blanket permission to sign arbitrary future certificates.

**Never build custom threshold signing protocols** to replace standard products or vetted services; the signing security model must be reviewed alongside application/PKI architecture.

## 13. Policy-as-code and audit event samples

The example below illustrates configuration for **destroying a KEK**. This is a **conceptual schema**, not direct config for any cloud KMS:

~~~json
{
  "policyId": "critical-kek-change",
  "revision": 24,
  "action": "SCHEDULE_DESTROY",
  "keyClass": "ROOT_KEK",
  "environment": "production",
  "minimumDistinctApprovers": 3,
  "eligibleRoles": [
    "KEY_OWNER",
    "SECURITY",
    "DATA_GOVERNANCE",
    "PLATFORM_CUSTODIAN"
  ],
  "requiredRoles": ["SECURITY", "KEY_OWNER"],
  "forbidRequesterAsApprover": true,
  "forbidExecutorAsApprover": true,
  "requestTtlMinutes": 30,
  "approvalTtlMinutes": 15,
  "requireExactKeyVersion": true,
  "requireDataDependencyCheck": true,
  "requireBackupRestoreEvidence": true,
  "defaultAction": "DENY",
  "directProviderApiAccess": "BROKER_ONLY"
}
~~~

This example requires **3 distinct approvers**, including **at least one `SECURITY` and one `KEY_OWNER`**, excluding requester and executor from quorum. It also requires **preflight evidence**; without backup evidence, **3 approvals still cannot execute**.

### Reference audit event

~~~json
{
  "eventType": "KEY_CHANGE_EXECUTED",
  "requestId": "chg-2026-01128",
  "action": "SCHEDULE_DESTROY",
  "keyId": "billing-root-kek",
  "keyVersion": "v4",
  "requestDigest": "sha256:example-digest-not-real",
  "policyRevision": 24,
  "quorumRequired": 3,
  "quorumSatisfied": true,
  "requiredRolesSatisfied": true,
  "preflightEvidenceRef": "backup-check-2026-98",
  "executionPrincipal": "kms-execution-broker",
  "providerResult": "PENDING_DELETION",
  "recordedAt": "2026-11-28T10:20:00Z"
}
~~~

**Never log raw DEKs/KEKs/private keys** to audit quorum. Log **request ID, version, action, approver identities as needed, policy revision, outcome, evidence, and correlation ID**. Audits require integrity protection, access controls, and proper retention.

### Preventing sensitive metadata leaks

Approver rosters, key references, tenant IDs, and permission layouts can be **sensitive metadata**. Never expose complete approval histories or infrastructure maps to unauthorized parties simply because raw keys aren't in the audit.

## 14. Java 17: checking quorum before permitting administrative action

The snippet below is an **illustrative policy gate** that does not call KMS/HSM directly. It verifies:

1. Request specifies key/version, action, tenant, requester, executor, and **policy revision**.
2. Approvals match **request ID and digest of canonical fields**, preventing altered actions/parameters.
3. Each approver counts **once**, holds a **valid role**, and differs from requester/executor.
4. **minimumDistinct** and **requiredRoles** are met.
5. Request/approvals are unexpired and all approvals come from a **trusted authentication service**.

The example uses SHA-256 as a **request intent fingerprint**, not an identity authentication mechanism. `proofVerified` in demo data represents **verified proof supplied by a trusted approval service**; never let clients set it to `true` in production.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QuorumApprovalDemo {
    enum Action { CREATE_ROOT, ROTATE_KEK, SCHEDULE_DESTROY }

    record ChangeRequest(
            String id, String keyRef, String tenant, Action action,
            String canonicalParameters, String requesterId,
            String executorId, long policyRevision,
            Instant createdAt, Instant deadline) {}

    record Approval(
            String requestId, String intentDigest, String approverId,
            String role, Instant approvedAt, Instant expiresAt,
            boolean proofVerified) {}

    record Policy(
            int minimumDistinct, Set<String> allowedRoles,
            Set<String> requiredRoles, Duration maximumRequestTtl) {
        Policy {
            if (minimumDistinct < 2 || allowedRoles == null
                    || requiredRoles == null
                    || maximumRequestTtl == null
                    || !allowedRoles.containsAll(requiredRoles)
                    || maximumRequestTtl.isZero()
                    || maximumRequestTtl.isNegative()) {
                throw new IllegalArgumentException("Invalid quorum policy");
            }
            allowedRoles = Set.copyOf(allowedRoles);
            requiredRoles = Set.copyOf(requiredRoles);
        }
    }

    // Length-prefix each field to prevent concatenation ambiguity.
    static String digest(ChangeRequest r) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        String[] fields = {
                r.id(), r.keyRef(), r.tenant(), r.action().name(),
                r.canonicalParameters(), r.requesterId(), r.executorId(),
                Long.toString(r.policyRevision()),
                r.createdAt().toString(), r.deadline().toString()
        };
        for (String field : fields) {
            byte[] data = field.getBytes(StandardCharsets.UTF_8);
            md.update(ByteBuffer.allocate(4).putInt(data.length).array());
            md.update(data);
        }
        return HexFormat.of().formatHex(md.digest());
    }

    static boolean hasQuorum(
            ChangeRequest req, List<Approval> approvals, Policy policy,
            Map<String, String> trustedRoleByIdentity,
            long currentPolicyRevision, Instant now) throws Exception {
        if (req == null || approvals == null || policy == null
                || trustedRoleByIdentity == null || now == null
                || req.id() == null || req.id().isBlank()
                || req.keyRef() == null || req.keyRef().isBlank()
                || req.tenant() == null || req.tenant().isBlank()
                || req.action() == null || req.canonicalParameters() == null
                || req.requesterId() == null || req.executorId() == null
                || req.requesterId().equals(req.executorId())
                || req.createdAt() == null || req.deadline() == null
                || req.policyRevision() != currentPolicyRevision
                || now.isBefore(req.createdAt())
                || !now.isBefore(req.deadline())
                || !req.deadline().isAfter(req.createdAt())
                || Duration.between(req.createdAt(), req.deadline())
                        .compareTo(policy.maximumRequestTtl()) > 0) {
            return false;
        }

        String intent = digest(req);
        Set<String> people = new HashSet<>();
        Set<String> roles = new HashSet<>();

        for (Approval a : approvals) {
            if (a == null || a.approverId() == null || a.role() == null
                    || a.approvedAt() == null || a.expiresAt() == null
                    || !a.proofVerified()
                    || !req.id().equals(a.requestId())
                    || !intent.equals(a.intentDigest())
                    || req.requesterId().equals(a.approverId())
                    || req.executorId().equals(a.approverId())
                    || !policy.allowedRoles().contains(a.role())
                    || !a.role().equals(
                            trustedRoleByIdentity.get(a.approverId()))
                    || a.approvedAt().isBefore(req.createdAt())
                    || a.approvedAt().isAfter(now)
                    || !a.expiresAt().isAfter(now)
                    || !people.add(a.approverId())) {
                return false; // deny on malformed/replayed/duplicate approval
            }
            roles.add(a.role());
        }
        return people.size() >= policy.minimumDistinct()
                && roles.containsAll(policy.requiredRoles());
    }

    public static void main(String[] args) throws Exception {
        Instant now = Instant.parse("2026-11-28T10:00:00Z");
        Policy policy = new Policy(
                2,
                Set.of("KEY_OWNER", "SECURITY", "DATA_GOVERNANCE"),
                Set.of("SECURITY"),
                Duration.ofMinutes(30));
        ChangeRequest request = new ChangeRequest(
                "change-101", "billing-kek/v4", "production/billing",
                Action.SCHEDULE_DESTROY,
                "delayDays=30;backupCheck=backup-88",
                "requester-1", "kms-broker", 24,
                now.minusSeconds(120), now.plusSeconds(600));
        String intent = digest(request);
        Map<String, String> trustedRoles = Map.of(
                "alice", "KEY_OWNER", "bob", "SECURITY",
                "charlie", "DATA_GOVERNANCE");

        Approval a = new Approval(
                request.id(), intent, "alice", "KEY_OWNER",
                now.minusSeconds(90), now.plusSeconds(300), true);
        Approval b = new Approval(
                request.id(), intent, "bob", "SECURITY",
                now.minusSeconds(60), now.plusSeconds(300), true);

        if (!hasQuorum(request, List.of(a, b), policy,
                trustedRoles, 24, now)) {
            throw new AssertionError("Expected valid 2-of-3 quorum");
        }
        if (hasQuorum(request, List.of(a, a), policy,
                trustedRoles, 24, now)) {
            throw new AssertionError("Duplicate approver was counted");
        }
        if (hasQuorum(request, List.of(a), policy,
                trustedRoles, 24, now)) {
            throw new AssertionError("One approval cannot satisfy quorum");
        }

        // Same approvals but mutated parameters -> digest mismatch.
        ChangeRequest mutated = new ChangeRequest(
                request.id(), request.keyRef(), request.tenant(),
                request.action(), "delayDays=0;backupCheck=none",
                request.requesterId(), request.executorId(),
                request.policyRevision(),
                request.createdAt(), request.deadline());
        if (hasQuorum(mutated, List.of(a, b), policy,
                trustedRoles, 24, now)) {
            throw new AssertionError("Changed request was accepted");
        }
        if (hasQuorum(request, List.of(a, b), policy,
                trustedRoles, 25, now)) {
            throw new AssertionError("Stale policy revision accepted");
        }

        System.out.println("Quorum policy demo: PASS");
        // Production: NO KMS call yet; still needs IAM, approval proof,
        // preflight, atomic claim, single-use permit, and reconciliation.
    }
}
~~~

### 14.1. Analyzing guarantees and limitations

**What the demo proves:** distinct approvers, role constraints, matching intent digests, expirations, requester/executor exclusion, and rejecting stale policy revisions.

**What the demo does not prove:** per-approval MFA/signatures, identity-to-person mapping, recently offboarded approvers, cross-org role diversity, backup/dependency checks, KMS permissions, key state at execution, atomic single-use claims, or HSM status. Those must be enforced by **trusted services and KMS/HSM call sites**.

In particular, `trustedRoleByIdentity` must come from a **governed identity provider**, not a client map; `canonicalParameters` must be **server-canonicalized**, rejecting multiple encodings of one action; and `proofVerified` must never come straight from a caller. Real systems should issue **cryptographically protected permits** bound to requests with replay resistance and independent logging.

### 14.2. Why not export raw keys to verify quorum?

Never export private keys or KEKs to "prove approval worked." The broker can read **operation results, key IDs/versions, and provider-returned states**. For non-extractable keys, verify **export-denial behavior** without accidentally pushing key material into logs/debug output.

## 15. Common pitfalls in quorum implementation

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Two accounts of one human counted as two approvers | Defeats independence | Map to verified human/unit, block self-approval |
| Counting two clicks without role checks | Misses mandatory Security/data owner | Enforce role/org constraints alongside count |
| Approvals unbound from key version and parameters | Replay across requests or altered scope | Canonical intent digest, key ID/version, policy revision |
| Honoring expired or revoked approvals | Accepts invalidated decisions | TTL, revocation, revalidation at execution |
| Requester or executor self-approving | Conflict of interest | SoD, independent identities, dual control |
| Admin able to lower threshold at will | Bypasses all quorum controls | Guard policy/quorum edits with equal or stronger controls |
| KMS API still callable directly | Workflow is UI decoration only | IAM deny direct access, execution broker/HSM controls |
| Client sending `approved=true` | Trivially forged decisions | Authenticated approvals, tamper-resistant permit tokens |
| Not rechecking key state at execution | TOCTOU, acting on revoked keys | Revalidate right before KMS call, check actual state |
| No idempotency/atomic claim | Retries run twice or delete at wrong time | Transactions/CAS, request ID, reconciliation |
| Quorum on every `Decrypt` request | Bottlenecks and hurts availability | Risk-based policy; IAM/runtime authZ for routine calls |
| Quorum blocking emergency containment | Attackers keep causing harm while waiting | Narrow emergency disable/revoke with post-review |
| Treating 3-of-5 Shamir like 3 approvals | Skips secret-usage authorization | Separate threshold recovery from approval workflows |
| Sharing KEK across tenants with no inventory | Unknown blast radius on destroy/revoke | Clear scope, wrapped DEK lists, backup dependencies |
| Destroying KEK on quorum without checking backups | Irreversible data loss | Quorum + mandatory dependency/restore preflight |
| Skipping `Sign` authZ because KMS/HSM key is non-exportable | API abused for forged signatures | Authorize operation, principal, transaction context |
| Logging key material to prove operation | Expands secret breach | Log metadata, outcome, and minimal evidence only |

## 16. Auditing, monitoring, and negative testing

Quorum is insufficient without **proof** it executed. Every request should emit a minimal **event trail**:

~~~text
REQUEST_CREATED
  -> APPROVER_ELIGIBILITY_CHECKED
  -> APPROVAL_RECORDED (identity / role / digest / expiry)
  -> QUORUM_VERIFIED
  -> DEPENDENCY_PREFLIGHT_PASSED
  -> EXECUTION_PERMIT_ISSUED (one-time / scope)
  -> KMS_OPERATION_ATTEMPTED
  -> KMS_ACTUAL_STATE_VERIFIED
  -> REQUEST_CLOSED / EXCEPTION_RECONCILED
~~~

### Recommended negative tests

| Test | Expected |
| --- | --- |
| **1-of-2** or **2-of-3** insufficient | Denied |
| One approver approves twice under two accounts | Not counted as two independent people |
| Headcount met but missing mandatory **Security** | Denied |
| Requester matches an approver | Denied when policy bars self-approval |
| `keyVersion` or `deleteAt` altered post-approval | Digest mismatch; re-approval required |
| Expired approval / changed policy revision | Denied; re-evaluation required |
| Approver loses rights post-approval | Revalidate eligibility; deny per policy |
| Direct API calls `DeleteKey` bypassing broker | Blocked by IAM/HSM |
| Broker receives already-used permit | Replay rejected |
| KMS returns ambiguous error after destructive call | Reconcile state; never retry blindly |
| Backups still depend on key slated for destroy | Preflight blocks even with full quorum |
| Incident commander uses emergency rights to export key | Denied for exceeding emergency scope |

### Valuable metrics

- **Quorum bypass attempts:** admin calls invoked without a valid permit.
- **Approval latency** by action and risk class; alert on abnormally fast or stalled approvals.
- **Policy revision mismatches** and invalidated approvals.
- **Pending requests** expired, missing approvers, or failing quorum.
- **KMS reconciliation failures** post-destructive operations.
- **Emergency overrides**, targets, TTLs, and post-review status.
- **Key inventory drift**: request approved for version X while action hit version Y.
- **Dependency failures**: backups/DEKs still relying on keys slated for deletion.

**Audits are not a storage bin for raw private keys, KEKs/DEKs, PSKs, or plaintext.** Auditors need only identities, targets, approval evidence, outcomes, and request-to-operation links.

## 17. Real-world scenario: destroying a KEK in a multi-tenant payment platform

A payment platform uses **AES-GCM** to encrypt data with DEKs; DEKs are wrapped by KEK `billing-root-kek/v4` in KMS/HSM. The team wants to destroy `v4` after migrating to `v5`.

### Context and policy

Key inventory shows `v4` passed its **originator-usage period**, yet multi-year backups may still hold dependent wrapped DEKs. Policy mandates **3-of-4 approvers**, including **Key owner and Security**, plus **confirmation of zero backup dependencies**. `SCHEDULE_DESTROY` is clearly distinguished from **disable**, **revoke**, and **immediate destroy**.

### Phase 1 — Create request

A **change coordinator** (requester, excluded from quorum and not the executor) submits a request per the Key owner's plan specifying `keyId=billing-root-kek`, `version=v4`, `action=SCHEDULE_DESTROY`, waiting period, policy revision, tenant list, and DEK/backup check results. The workflow records a **canonical configuration digest** and locks edits post-submission.

### Phase 2 — Independent approval

Key owner, Security, and a Data Governance/KMS ops member authenticate their identities and roles. The requester is excluded if barred by policy. If any approver loses eligibility while pending, approvals are revalidated before execution.

### Phase 3 — Discovering unmigrated backups

Tenant B's backups still hold a wrapped DEK under `v4`. Despite **three approvals**, dependency preflight **blocks destruction**. The team runs rewrapping/restore checks or decides retention handling; while data must be retained, decryption capability must never be destroyed just because "3-of-4 passed."

### Phase 4 — Controlled execution

Once dependencies clear, approvals refresh if request/parameters changed. The broker checks **exact key version, state, and policy revision**, then calls the API under scoped IAM. After the response, the broker verifies KMS state (such as `PendingDeletion` if the provider uses it), logs the audit receipt, and notifies stakeholders.

### Phase 5 — Separate emergency scenario

Meanwhile, a separate HSM signer is suspected compromised and an attacker is issuing forged signatures. Security **does not use the KEK destroy request** to handle this. The Incident commander follows a **separate containment runbook** to block `Sign` and revoke affected principals/certificates before investigating, rotating, and running follow-up approvals.

**Lesson:** quorum approval prevents solo mistakes, yet delivers safety only when paired with **exact scope, dependency checks, IAM enforcement, key state, and rapid incident response**.

## 18. Quorum approval design checklist

- [ ] Are operations classified by **risk tier**, clarifying when human approvers vs. automation apply?
- [ ] Does policy define **M-of-N**, eligible identities, required roles, and SoD rules explicitly?
- [ ] Are two accounts belonging to one human **barred** from counting as two independent approvers?
- [ ] Are requester, executor, key owner, security approver, custodian, and auditor duties separated?
- [ ] Do approvals bind to **exact key ID/version, action, parameters, tenant/environment, and policy revision**?
- [ ] Does the canonical request digest use a deterministic, unambiguous encoding with authenticated approval proof?
- [ ] Do approvals and requests enforce **TTL**, revocation, revalidation, and replay protection?
- [ ] Does the broker enforce **single-use permits**, idempotency, execution state, and reconciliation?
- [ ] Do IAM/KMS/HSM **block direct API calls** to sensitive operations outside approved workflows?
- [ ] Are edits to thresholds, approver lists, and policies protected at least as strongly as the actions they govern?
- [ ] Are non-extractability and HSM generation boundaries **provider-enforced**, not merely declared?
- [ ] For DEKs/KEKs, are **envelope encryption, versioning, AAD/nonce strategy, and backup dependency inventory** in place?
- [ ] For signing private keys, are **PKI/JWKS/trust, key usage, revocation, and historical verification** workflows established?
- [ ] Does destruction quorum include **data owner sign-off, restore tests, and retention/legal hold** checks?
- [ ] Upon compromise, is **emergency containment** tightly scoped and subject to post-incident review?
- [ ] Are state, policy revision, and eligibility **rechecked at execution**, preventing TOCTOU/stale caches?
- [ ] Have insufficient quorum, duplicate identities, missing roles, altered requests, expiry, direct bypasses, and retries been tested?
- [ ] Does auditing trace **approved intent → broker permit → KMS actual outcome** without logging raw keys?
- [ ] Have **collusion, availability, vacations/offboarding, offline nodes, and emergency overrides** been addressed?

## 19. Self-check questions

**1. What does "2-of-3 quorum approval" mean?**  
At least two of three eligible parties must approve the exact same request with independent identities and matching role/scope/time constraints. Two approvals from the same person fail.

**2. Are M-of-N approvals the same as Shamir secret sharing?**  
No. Approvals are authorized decisions; Shamir k-of-n reconstructs a secret from enough shares. They can work together without replacing one another.

**3. Why might two valid approvers still not be enough?**  
Policy may require a mandatory role, backup preflight, exact key version, IAM enforcement, or an unchanged policy revision.

**4. Why doesn't a request digest replace approver authentication?**  
Because a SHA-256 digest only identifies content; anyone can compute it. Verified approval proof bound to identity from a trusted service is required.

**5. Does a non-exportable HSM key eliminate the need for quorum approval on `Sign`?**  
No. A principal holding `Sign` can abuse the API without extracting private key bytes; calling rights and business context must be protected.

**6. If KMS IAM still lets admins call `DeleteKey` directly, is a quorum workflow effective?**  
Not reliably. Admins can bypass the workflow; protect elevated privileges, constrain execution paths, and test direct bypasses.

**7. Why shouldn't quorum block emergency containment of forged signatures?**  
Waiting on multiple approvers worsens damage; use a narrow, authorized containment runbook with immediate auditing, separated from permanent destruction.

**8. Is 3-of-4 quorum enough to delete a KEK while backups still hold wrapped DEKs?**  
No. Dependencies, retention, and recovery tests must be satisfied; quorum never makes a destructive mistake safe.

**9. What is the TOCTOU risk in key approvals?**  
Policy or state was valid at approval time yet shifted before execution. The broker must revalidate and bind exact version/action right at execution.

**10. Should lowering a policy from 3-of-5 to 1-of-1 be controlled?**  
Yes. If an admin can unilaterally cut the threshold, the entire quorum barrier collapses; edits require equally strong or stronger independent oversight.

## Key takeaways

**Quorum approval requires both sufficient numbers and the right roles of authorized parties before executing high-risk cryptographic operations or policy edits.** It curtails single-person errors and abuse, yet **does not equal splitting keys into shares or threshold cryptography**, nor does it replace **MFA, IAM, HSM non-extractability, dependency checks, and auditing**. A sound design binds approvals to **exact request/key version, intent digest, identity, role, deadline, and policy revision**, blocks direct KMS/HSM bypass paths, revalidates prior to execution, and provides **emergency containment** so attackers cannot keep causing harm. Across the entire key lifecycle—**generation, provisioning, activation, usage, rotation, revocation, and destruction**—coordinate **Key owners, Security, custodians, data owners, execution brokers, and auditors**, connecting **DEKs/KEKs, envelope encryption, digital signatures/PKI, key inventories, cryptoperiods, and backups** so M-of-N genuinely protects the system rather than serving as two "Approve" buttons on a UI.
