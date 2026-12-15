# Dual control — Two-person control in cryptographic key management

## 1. What is dual control?

**Dual control** (*two-person control* or the *four-eyes principle*) is a governance mechanism requiring **at least two authorized, policy-independent principals to participate in or approve a sensitive action** before that action is executed.

In cryptographic key management, dual control may apply when **initializing an HSM**, generating or replacing root keys, modifying KMS governance policies, importing/exporting key material, activating recovery paths, executing emergency revocation, rotating critical keys, changing permission holders, and destroying keys. One person may initiate a request, yet **cannot unilaterally complete** the full execution path when policy mandates multiple parties.

For example, the Billing system stores data with DEKs wrapped by a KEK in KMS. An administrator wants to destroy `billing-kek-v3`. If deletion rights rest in one person's hands, a single mistake could make millions of records and backups unreadable. With dual control, the system requires **one requester and one independent approver** after verifying dependent DEKs; only once criteria pass may an authorized workflow execute destruction per the provider's mechanism.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, dual control belongs to the **Roles and responsibilities** chapter: it connects the **key owner's** policies, the **key custodian's** operations, **key user** permissions, and security/auditor checks across the entire lifecycle—**generation, provisioning, storage, usage, rotation, revocation, and destruction**. It applies across symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

> **Principle:** Dual control is meaningful only when **one person cannot bypass the approval mechanism via another technical path**. Two approval signatures in a ticket create zero security if one admin can self-grant permissions, alter the workflow, export the key, or erase logs.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **dual control**, **separation of duties**, **dual authorization**, **split knowledge**, and **M-of-N/threshold**.
2. Identify which key management operations truly require two people and which should be automated under policy.
3. Design approvals bound to **exact key ID/version, operation, scope, executor, and expiration**.
4. Understand how to enforce dual control across **IAM/PAM, control planes, KMS/HSM, and audited workflows**.
5. Assess risks across **DEKs/KEKs, signing keys, HMAC, ECDH, recovery keys, and key destruction**.
6. Design tests, monitoring, and runbooks for administrative privilege abuse.

## 2. Dual control does not mean "two accounts"

Two account names appearing in a log **do not prove two independent humans**. The following cases **fail dual control objectives**:

- One employee controls two admin accounts and logs in twice to self-approve.
- The requester holds permission to edit `approvedBy` in the database or add themselves to the approver group.
- An admin can edit IAM/key policy first and then directly call `Decrypt`, `Sign`, `Export`, or `ScheduleDeletion`.
- Two distinct approver names are emitted by one unmanaged service account/automation.
- The UI demands two people, while **direct provider APIs** bypass the workflow.
- An approval can be replayed for another key, another action, or an updated policy revision.

**Independence** here does not necessarily mean two completely separate corporate divisions in every case; it means **no single actor can unilaterally satisfy the conditions required to complete the operation** under the chosen permission model.

### Distinguishing participants and identity sources

Both approvers must be **authenticated** with accountable personal identities, ideally via MFA or strong authentication matching risk. If the system permits delegation, delegation must be recorded and **must never let one individual approve twice**.

Permissions to edit approver groups, IdP settings, workflow code, and key policies are also **indirect escalation paths** that must be controlled.

## 3. Comparing dual control, separation of duties, and split knowledge

These terms frequently appear together yet **solve different risks**.

| Concept | Mechanism | Primary protection | Does not automatically guarantee |
|---|---|---|---|
| **Dual control** | Requires at least two authorized people to participate or approve | Prevents one person from finishing sensitive actions alone | Does not necessarily split secrets or block all APIs |
| **Separation of duties (SoD)** | Separates request, approval, execution, usage, and audit roles | Prevents conflicts of interest / end-to-end self-control | Does not mean every operation needs two concurrent people |
| **Dual authorization** | Two separate authorization decisions verified by workflow | Enforces permissions pre-operation | Insufficient if the executor can bypass |
| **Split knowledge** | Secret is divided/represented so no one holds the whole | Reduces risk of one person knowing enough secret | Does not prove two valid approvals exist |
| **M-of-N / threshold** | Requires at least M of N shares/participants per designed scheme | Enforces threshold for recovery/crypto operations | Does not check purpose, business approval, or audit |
| **Two-person integrity** | Two people oversee or confirm sensitive actions | Detects improper actions, increases accountability | Does not block bypasses without enforcement |
| **Key ceremony** | Scripted key operation with roles, controls, and evidence | Auditable workflow for special operations | Does not inherently require threshold or split knowledge |

### 3.1. Dual control vs. split knowledge

**Dual control** may simply require two people to authorize an HSM operation; the private key may **never be exported** in plaintext. **Split knowledge** focuses on ensuring **no single person knows enough secret material**.

A system may implement both, only one, or neither depending on risk. Never use these terms interchangeably in policy.

### 3.2. Dual control vs. M-of-N

**M-of-N** is a threshold mechanism—e.g., needing at least 3 of 5 people/devices/shares to trigger recovery. **Dual control** in many organizations specifies a minimum of two people, though actual designs may require more or mandate two distinct roles.

Specifically, **never invent split knowledge by cutting an AES key string into two text halves** and calling it a secure secret-sharing scheme. Use evaluated key-sharing/threshold mechanisms matching security constraints and product support.

### 3.3. Dual control vs. routine peer review

A pull request requiring two reviewers reduces configuration risk, yet **falls short** if an admin can modify production policies directly outside the pipeline. Control **both approval paths and execution paths**.

## 4. When should dual control be required?

Do not force two people to approve **every AES-GCM Encrypt** or every TLS handshake: that is unworkable, harms availability, and targets the wrong risk. Instead, dual control fits **administrative actions with wide blast radius or difficult reversibility**.

| Action | Might require dual control? | Why |
|---|---|---|
| Creating or activating critical root/master keys in HSM | **Often yes in high-risk environments** | Establishes trust boundaries and long-lived authority |
| Importing/exporting sensitive key material if permitted | **Strictly evaluate** | Keys may leave protected boundaries |
| Editing key policy/grants to give broad `Decrypt` | **May require** | Admins could self-escalate |
| Restoring KEK/DEK from backup or recovery mechanisms | **Often yes if high risk** | Opens access to sensitive data |
| Replacing critical CA/TSA/firmware/release signing keys | **Often strictly controlled** | Impacts multi-party trust |
| Destroying a KEK with dependent historical data | **Strongly recommended** | Can cause irreversible data loss |
| Changing production signing key routing alias | **Risk-dependent** | Could issue outputs under wrong key |
| Generating random DEK per record via authorized API | **Usually not per call** | Handle via automated policy, IAM, and audit |
| Verifying signature with public key | **Usually not** | Does not use private key |
| ECDHE ephemeral key per TLS handshake | **No** | Handled by protocol under approved policy |
| Read-only log and inventory monitoring | **Usually not** | Scoped read permissions suffice |
| Emergency suspend operation | **May allow one responder per runbook** | Response speed may outweigh waiting for approval |

**There is no universal "mandatory" table for all KMS/HSMs.** Base decisions on data classification, threat models, internal controls, applicable standards, and platform capabilities.

### Rules for choosing control levels

- **High impact, hard to reverse:** two people or a stronger threshold.
- **Permissions enabling secret export/exposure:** evaluate **self-policy-editing** paths too.
- **Routine, tightly scoped tasks:** grant workload permissions and safe automation; apply dual control at **workflow/policy approval**, not per API call.
- **Active incidents:** allow **rapid isolation** under pre-prepared responder rights, while keeping permission restoration or permanent destruction separately controlled.

## 5. Role separation: owner, custodian, executor, approver, and auditor

Dual control works only when **who decides** and **who executes** are unmistakable.

| Role | Accountable for | Should not have by default |
|---|---|---|
| **Key owner** | Approving purpose, risk level, cryptoperiod, replacement/destruction/recovery | Self-decrypting or exporting raw keys |
| **Key custodian** | Generating, safeguarding, configuring HSM/KMS, IAM, backups, executing per approval | Self-approving actions they execute or signing business data |
| **Security approver/reviewer** | Independent evaluation, approving exceptions and sensitive operations | Altering audits or using private keys |
| **Key user / workload** | Calling `Encrypt`, `Sign`, `DeriveKey`, `Unwrap` within granted scope | Modifying policy or destroying keys |
| **Control-plane executor** | Executing only requests verified to hold sufficient approvals | Altering payloads, skipping checks, or minting approvals |
| **Auditor** | Reconciling approvals, operations, and actual outcomes | Modifying logs or reading secrets |
| **Incident responder** | Rapid containment under emergency rights with evidence capture | Re-enabling compromised keys without review |

### An illustrative RACI

| Task | Key owner | Custodian | Security | Application owner | Auditor |
|---|---|---|---|---|---|
| Define purpose and risk tier | **A** | C | C | R/C | I |
| Design dual-control rules | **A** | R | **R/C** | C | I |
| Create KEK/HSM resource | A per policy | **R** | C | I | I |
| Propose key destruction | **A** | R | C | C confirm dependencies | I |
| Independently approve key destruction | A | Must not self-approve own execution | **R/C** | C | I |
| Execute destruction once eligible | I | **R** via workflow | C | I | I |
| Inspect evidence | I | C | C | C | **R** |

Letters **R/A/C/I** are suggestive RACI markers, not IAM settings. Real policies must avoid **one person holding A, holding R, and holding permission to alter evidence** for high-risk actions.

## 6. End-to-end dual control execution model

A common design uses a **requester**, **two policy-compliant approvers**, and an **executor** restricted to running only approved requests. In some models, the requester or executor may count as one of the two if policy permits; what matters is **at least two independent actors** and nobody able to complete the action solo.

~~~mermaid
sequenceDiagram
    participant Requester as Requester
    participant CP as Control plane
    participant Owner as Key owner
    participant Security as Security approver
    participant Executor as Workflow executor
    participant KMS as KMS/HSM
    participant Audit as Audit
    Requester->>CP: Create request: keyId, version, operation, scope
    CP->>CP: Validate policy, lock payload/revision
    CP->>Owner: Request approval
    CP->>Security: Request independent approval
    Owner-->>CP: Approval bound to request digest and expiry
    Security-->>CP: Approval bound to same request digest and expiry
    CP->>CP: Verify two distinct identities, valid roles, unexpired
    CP->>Executor: Executable command, idempotency key
    Executor->>KMS: Call exact approved operation/resource
    KMS-->>Executor: Provider outcome
    Executor->>Audit: Record decision, operation, outcome, policy revision
    Executor-->>CP: Completed/failed status
~~~

This diagram is a **conceptual architecture**. Not every KMS provides native APIs accepting **two approval tokens**. When KMS sees only one IAM principal, design the control plane, IAM/PAM, credential limits, and networking so **zero direct bypass paths exist**.

### Six essential protection layers

1. **Identity:** Both approvers are accountable individuals with appropriate authentication and authority.
2. **Immutable request:** Approvals bind to **one specific action payload**, not a vague "general consent."
3. **Independent approval:** Non-overlapping identities, no prohibited self-approval, exact roles, no shared credentials.
4. **Enforcement:** The system **refuses execution** before approvals complete; backends/providers have no shortcuts.
5. **State synchronization:** Recheck latest key/version/policy and preconditions immediately before execution to block races.
6. **Audit and reconciliation:** Record **approval decisions**, **actual provider actions**, and **outcomes**.

## 7. Approvals must bind to the exact request

An approval like "I consent for the KMS team to proceed" **is too vague** for operations risking data loss or secret exposure.

### Metadata to bind

| Field | Meaning | Risk if omitted |
|---|---|---|
| `requestId` | Unique request identifier | Cannot prevent approval replay |
| `action` | `ROTATE`, `UNWRAP_FOR_RECOVERY`, `DISABLE`, `DESTROY`… | Approve one action, execute another |
| `keyId` and `keyVersion` | Exact resource/material | Command hits the wrong key |
| `purpose` | Approved purpose | Key used out of function |
| `environment`, `tenant`, `dataScope` | Usage or data boundary | Opens cross-tenant access |
| `parameters` | Operation details, windows, key policy, or recipients | Payload edited post-approval |
| `policyRevision` | Policy version evaluated | Old approval applied under altered rules |
| `expectedKeyState/revision` | State that must still match | Races with concurrent suspend/rotate |
| `requestedBy` and `executedBy` | Proposer/executor roles | Cannot verify SoD |
| `approvedBy` and `approverRole` | Two actors and their authorities | "Two approvals" generated by one person |
| `expiresAt` and `consumedAt` | Validity and single-use | Replay or indefinite reuse |

### Content integrity

Use a **canonical encoding** over request fields to derive a **request digest** or verifiable identifier. Approvals must bind to **the exact digest, policy revision, and request ID**.

A hash alone does not prove who approved. It requires **trusted approval sources**, strong authenticated sessions, tamper-resistant record storage, and restricted write access; some architectures use digital signatures over requests or approval decisions.

### Preventing TOCTOU

**Time-of-check/time-of-use (TOCTOU)** occurs when conditions held at approval time yet shifted before execution.

Example: The owner approves destroying `kek-v1` after reports show zero dependent wrapped DEKs. Before the destroy job runs, an older worker wraps a fresh DEK under `kek-v1`. Acting blindly on the stale approval destroys data.

**Block legacy writers**, verify **latest state/dependencies**, and use revision/compare-and-swap or consistent locking prior to execution. Dual control **does not replace dependency checks**.

## 8. Enforcing dual control in KMS/HSM

### 8.1. KMS does not automatically understand all approval workflows

Cloud KMS services support **IAM policies, grants, key states, auditing, managed rotation, and access conditions**. Yet they **do not necessarily offer native "two-person approval for every Decrypt or DeleteKey."**

Designs may combine:

- **PAM/JIT access:** sensitive admin privileges are granted to executors only for approved requests and windows.
- **Workflow control plane:** only a dedicated workload holds permissions for high-risk APIs; that workload verifies two approvals before calling KMS.
- **IAM deny/guardrails:** bar standing staff from self-granting `Decrypt`, `Sign`, `Export`, or altering policies outside approved paths.
- **Event/audit reconciliation:** reconcile real KMS calls against request IDs and approval decisions.
- **Account hierarchy/boundaries:** restrict root/break-glass privileges using product-appropriate organizational controls.

**If an admin can immediately edit IAM to grant themselves executor rights**, UI approval becomes theater. Inspect indirect privileges like `PutKeyPolicy`, grant management, role trust edits, workflow code changes, and token minting.

### 8.2. HSMs and key ceremonies

Some HSMs or security modules support **separate roles, quorums, multi-person authentication, M-of-N activation, or split knowledge**. Exact availability, algorithms, share storage, and what "two-person" means are **product-specific**.

Key custodians must read HSM docs and **never assume `CKA_SIGN`/`CKA_DECRYPT` in PKCS#11 automatically creates dual control**. Key-usage attributes restrict operation types, whereas multi-person requirements usually rely on separate governance or quorum mechanisms.

### 8.3. Block at the actual enforcement point

~~~mermaid
flowchart TD
    R[Sensitive key operation request] --> I[Identity + policy check]
    I --> P[Lock request payload and revision]
    P --> A[Independent approval #1]
    P --> B[Independent approval #2]
    A --> Q{Valid roles, distinct identities, unexpired?}
    B --> Q
    Q -->|No| Deny[Reject and audit]
    Q -->|Yes| Recheck[Final state, policy, dependency recheck]
    Recheck -->|Invalid or drifted| Deny
    Recheck -->|Pass| E[Scoped executor calls KMS/HSM]
    E --> K[KMS/HSM enforces IAM and key state]
    K --> Audit[Provider event + approval reconciliation]
    Deny --> Audit
~~~

**Never check only in the UI.** Users can call APIs directly, alter requests via automation, or switch credentials. Enforcement must sit at **the control plane and actual permission boundaries**, with all privilege-change paths governed.

## 9. Dual control and the key lifecycle

Different key states pose different risks, so **do not apply an identical process** to every transition.

| Phase/state | Sensitive action | Suggested control |
|---|---|---|
| **Pre-activation** | Activating root/CA/recovery keys or broad key usage | Owner approval + independent security check |
| **Active** | Editing IAM/grants or opening `Sign/Decrypt/Unwrap` | SoD and dual control per risk tier |
| **Rotation** | Creating v2, cutting over alias/key version, retiring v1 | Approver distinct from executor, preflight, and audit |
| **Suspended** | Temporary lock upon anomaly | Responders may isolate rapidly per runbook |
| **Resume** | Restoring rights post-investigation | Independent review, evidence key material stays trustworthy |
| **Deactivated** | Allowing legacy decrypt/verify | Narrow permissions, expiration, and approved justification |
| **Compromised** | Replacing key, revoking trust, handling legacy data | Incident workflow; never merely re-enable old key |
| **Destroyed** | Destroying key material, potentially irreversible | Dual approval, dependency check, retention, and audit |

### Suspended does not mean compromised

A key may be **precautiously** suspended during investigation. If raw private keys or DEKs were copied, two people approving `Enable` **does not make the key safe again**. Replace material, address historical data/signatures, and revoke trust per policy.

### Destroy requires more than two signatures

A key may be destroyed only when **zero dependent data or backups remain under retention**. Two approvers cannot turn destroying a KEK still wrapping thousands of DEKs into a safe action. Require **technical check results** alongside business decisions.

## 10. Dual control for DEKs/KEKs and envelope encryption

In **envelope encryption**, **DEKs** encrypt data using symmetric algorithms like AES-GCM; **KEKs** wrap/unwrap DEKs via KMS/HSM. These key types carry very different **blast radii**.

~~~mermaid
flowchart LR
    P[Invoice data] --> Enc[AES-GCM with DEK]
    D[CSPRNG-generated DEK] --> Enc
    Enc --> DB[(Ciphertext + nonce + tag + key version)]
    D --> W[Wrap DEK]
    K[KEK in KMS/HSM] --> W
    W --> DB
    Req[KEK restore/rotate/destroy request] --> Ctrl[Dual-control workflow]
    Ctrl -->|Approvals + checks pass| K
    Ctrl -->|Missing conditions| Deny[Reject]
~~~

### 10.1. For DEKs

Do not require two human approvals for **each per-record DEK generation** when workloads operate under approved policy. Dual control may be required when:

- Exporting or recovering **raw DEKs** from a special protection zone.
- Changing policy to permit bulk decryption of sensitive datasets.
- Destroying DEK sets protecting large datasets or backups.
- Migrating DEKs out of an enforced boundary, if permitted.

DEKs living in RAM/caches can keep operating even after a KEK is disabled. Dual control on KMS operations **does not automatically purge issued plaintext DEKs**; manage caches, sessions, workload IAM, and isolation mechanisms.

### 10.2. For KEKs

A KEK may wrap many DEKs, so altering `Unwrap`, changing key policies, or destroying a KEK has massive impact. Maintain a **dependency inventory**: which DEKs are wrapped under which KEK/version, which backups still need the old key, and which services may unwrap.

**Rewrap:** transitions DEK wrapping from KEK v1 to v2; DEK and ciphertext may stay unchanged.

**Re-encrypt:** replaces the data-encrypting DEK and creates fresh ciphertext/nonce/tag per protocol.

If a **plaintext DEK was exposed**, rewrapping under KEK v2 does not restore confidentiality; evaluate re-encryption and historical impact.

### 10.3. Dual control example for recovery

A recovery operator must unwrap DEKs from backups to restore customer records. The workflow may mandate:

1. **Data owner** confirms target data, justification, recipients, and scope.
2. **Security approver** validates conditions and time limits.
3. **Custodian/executor** uses temporary recovery access to `Unwrap` exact keys and data.
4. **Audit** logs key ID, purpose, identities, request digest, and outcomes without logging raw DEKs.

If the platform only exposes a generic `Decrypt` call, upper control layers **must block unbounded grants** and protect where plaintext lands.

## 11. Dual control in digital signatures, PKI, and software releases

### 11.1. Non-exportable signing keys can still be abused

An HSM private signing key may be **non-exportable**. Yet anyone holding `Sign` permission can sign unauthorized payloads if **input payloads and business workflows** aren't governed—the *signing oracle* risk.

For **CA root keys, firmware signing keys, release signing keys**, or high-risk transaction signers, dual control may cover:

- Activating or opening `Sign` permissions for an operational session.
- Approving release manifests or digests to be signed.
- Modifying key policies, HSM roles, or certificates.
- Rotating signing keys, revoking old keys, and updating trust.
- Executing sensitive key ceremonies.

**Both approvers must approve the exact artifact/digest or command set**, never a vague "allow signing today" letting an executor sign arbitrary payloads.

### 11.2. Distinguishing approvals from digital signatures

A digital signature on an approval decision provides **authentication and integrity** for that decision, yet **does not automatically prove the signer held authority** or independence from the requester. Verify the approver's **identity, role, key usage, expiration, trust, and policy**.

Conversely, dual control can run via **strongly authenticated workflows and immutable logs** without every approval necessarily being an individual PKI signature; choice depends on evidentiary requirements.

### 11.3. Protecting historical signatures

Suspending/rotating a private key **does not erase** already-issued signatures. Public keys/certificates, CRL/OCSP, timestamps, or **long-term validation** mechanisms may still need retention per policy. If a private key is compromised, evaluate signatures against timestamps and evidence rather than relying solely on mathematical `Verify`.

### 11.4. JWTs, JWKS, and key IDs

For JWT signing keys, dual control may guard **key rotation, JWKS trust edits, and high-risk token-signing permissions**. Verifiers must still validate `issuer`, `audience`, algorithms, and trusted key sources. Never let attackers use token `kid` or URL headers to force selection of untrusted public keys.

## 12. HMAC, ECDH, and high-frequency key usage

### 12.1. HMAC keys shared across parties

HMAC uses the same secret to create and verify MACs. When provisioning a **partner HMAC key** or rotating webhook keys, two people may approve **partner, scope, expiration, and delivery channel**—without needing two humans per webhook payload.

If an HMAC secret leaks, attackers can forge tags within that key's scope; rotation must coordinate sender and receiver. **A periodic approval schedule does not replace anti-replay and HMAC key versioning.**

### 12.2. Static ECDH/X25519 keys

For static agreement keys, dual control may guard **registering new public peers**, changing trust anchors, rotating private agreement keys, or granting `DeriveKey` to apps. **Plain ECDH does not authenticate peers**; IAM and approvals must pair with protocols authenticating public keys/transcripts.

### 12.3. Ephemeral ECDHE keys

In TLS or standard AKE protocols, ephemeral ECDH keys generate per session/handshake. **Never demand two employees manually approve each key agreement.** Apply dual control to **trust configurations, providers, cipher-suite policies, static authentication private keys, and system policy**, while secure protocols handle per-session operations.

### 12.4. Password-derived KEKs and recovery

If a user forgets a password used to derive a KEK, **resetting their login password does not recover the old KEK**. If the organization holds a recovery KEK to unwrap DEKs, dual control can protect **recovery `Unwrap`** alongside MFA, data quotas, auditing, and notifications.

If a service advertises **end-to-end encryption / zero-knowledge**, disclose the model truthfully: a recovery KEK accessible to operators represents a **technical data-recovery capability**, incompatible with claiming no server-side party can ever decrypt under any circumstance.

## 13. Key ceremony: what must two people do?

A **key ceremony** is a scripted procedure to create, activate, import, back up, recover, or destroy keys with defined roles, controls, and evidence. It fits **root CAs, HSM master keys, TSA signing keys, recovery root keys**, and high-risk assets.

### Before the ceremony

- **Owner** approves purpose, key type, algorithm, cryptoperiod, and plan.
- **Security reviewer** verifies threat model, dual control rules, any M-of-N/split-knowledge criteria, and error handling.
- **Custodian** prepares HSM, approved firmware/configuration, operator roles, and permitted connectivity.
- **Witness/Auditor** prepares evidence capture, serial numbers, timestamps, roles, and tests.
- Define explicitly who can **halt**, **retry**, **destroy half-created keys**, or declare an incident.

### During the ceremony

~~~mermaid
sequenceDiagram
    participant Owner as Key owner
    participant Sec as Security approver
    participant Cust as Key custodian
    participant HSM as HSM
    participant Audit as Witness/Auditor
    Owner->>Cust: Ceremony order with purpose and key spec
    Sec->>Cust: Independent approval for exact operation
    Cust->>HSM: Authenticate role and generate/configure key
    HSM-->>Cust: Key handle/public metadata + status
    Cust->>HSM: Set usage/export restrictions and policy
    Cust->>Audit: Outcome, key ID, provider evidence
    Audit-->>Owner: Minutes and any deviations
    Owner->>Cust: Approve activation in separate step
~~~

This diagram does not replace **native HSM dual control if the device mandates hardware quorums**. If an operation can run outside the ceremony under a single admin, locate and close that bypass path.

### After the ceremony

- Verify key ID/handle, algorithm, state, key usage, and export restrictions.
- Reconcile HSM logs with minutes and approvals.
- Archive evidence in tamper-restricted, retention-governed storage.
- Enable production usage only after **pre-activation gates** clear.
- Never capture raw secrets or key shares in screenshots, tickets, or minutes.

## 14. Example dual-control policy by risk tier

Large systems should not apply identical rules to every key. Use **risk tiers** with explicit scopes and expirations.

| Risk tier | Example keys/actions | Suggested approval pattern |
|---|---|---|
| **Standard** | API-driven DEK creation for authorized workloads | Automated policy, IAM least privilege, auditing |
| **Elevated** | Rotating production KEKs, opening broad grants | Owner + independent approver, restricted executor |
| **Critical** | Root CA/TSA/release keys, changing trust roots | Two mandatory roles, ceremony or provider quorum as needed |
| **Recovery** | Unwrapping sensitive recovery keys | Data owner + security, data/time limits |
| **Destructive** | Destroying KEK/root keys or backups holding key material | Two approvals or stronger controls, dependency check, grace period |
| **Emergency containment** | Locking an actively abused credential quickly | One authorized responder can block immediately, audited and post-reviewed |
| **Emergency re-enable** | Resuming a suspended key post-incident | Independent review and evidence key remains trustworthy |

These are **design patterns**, not a universal headcount mandate per category. Certain actions require more than two people or physical share holders depending on HSM/PKI/policy.

### Exceptions must not become standing bypasses

When an organization permits **break-glass** access during KMS/HSM outages, procedures need:

- Pre-authorized activation criteria and identities.
- Narrowest possible scope, **short TTL**, independent auditing, and alerts.
- Restrictions to specific data/key IDs/operations—never default "region-wide superadmin."
- Post-incident approval and anomaly investigation.
- Credential revocation and review of all actions taken.

An always-open, unmonitored break-glass path **nullifies the entire dual-control architecture**.

## 15. Sample metadata for a dual-approved request

A conceptual record might look like:

~~~yaml
requestId: "key-change-2030-0042"
action: "ROTATE_KEK"
key:
  id: "billing-kek-v3"
  version: "v3"
  purpose: "DEK_KEY_WRAPPING"
  environment: "production"
  tenantScope: "billing"
expectedState: "ACTIVE"
expectedPolicyRevision: 27
requestedBy: "kms-operator-a"
reason: "scheduled-rotation"
approvedParameters:
  targetKeyId: "billing-kek-v4"
  newUseCutoverAtUtc: "2030-05-10T00:00:00Z"
  prohibitOldWrapAfterCutover: true
  preserveLegacyUnwrap: true
approvalRequirements:
  requiredDistinctPeople: 2
  requiredRoles:
    - "KEY_OWNER"
    - "SECURITY_APPROVER"
  prohibitRequesterSelfApproval: true
approvals:
  - identity: "billing-key-owner"
    role: "KEY_OWNER"
    requestDigestRef: "digest-of-canonical-request"
    approvedAtUtc: "2030-05-01T09:00:00Z"
    expiresAtUtc: "2030-05-08T09:00:00Z"
  - identity: "security-reviewer-b"
    role: "SECURITY_APPROVER"
    requestDigestRef: "digest-of-canonical-request"
    approvedAtUtc: "2030-05-01T10:00:00Z"
    expiresAtUtc: "2030-05-08T10:00:00Z"
execution:
  executorIdentity: "kms-workflow-executor"
  idempotencyKey: "rotate-billing-kek-v3-to-v4"
  status: "PENDING"
  dependentKeyMigrationPlanRef: "rewrap-plan-id"
  auditCorrelationId: "audit-request-id"
~~~

**This is illustrative metadata only**: approval fields gain no trustworthiness simply by sitting inside an arbitrary YAML document. Real systems must emit approvals from protected identity/decision sources, bind them to immutable requests, and verify them at the executor.

### Why check policy revision?

If a request was created under `policyRevision=27` yet policy updated to revision 29 banning an operation, the executor **must not assume the old approval remains valid**. Rules may mandate **re-approval** or a predefined transition strategy.

### Replay protection and single use

Approvals must not be "forever tickets." Once consumed, the workflow must mark the request **consumed** or complete idempotently while rejecting payload edits. Network retries may only re-run **the exact locked request**, never swapping `keyId` while reusing an old approval.

## 16. Java 11+: policy gate illustrating two independent approvals

The following code simulates only **metadata validation for a sensitive rotation request**. It **generates no keys, modifies no IAM, calls no KMS/HSM, executes no rotation, and mints/authenticates no approvals**. Its goal is illustrating these checks: matching action and key, **two independent people in two roles**, no self-approval, unexpired validity, and matching request fingerprint/policy revision.

For brevity, `requestFingerprint` represents an **immutable value generated by the workflow**. Production requires canonical serialization, integrity-checked digests or equivalent identifiers, and **trusted approval sources**, never accepting arbitrary client fingerprints.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.HashSet;

public final class DualControlPolicyDemo {

    enum Role {
        KEY_OWNER, SECURITY_APPROVER, KEY_CUSTODIAN
    }

    enum Action {
        ROTATE_KEK, UNWRAP_FOR_RECOVERY, DESTROY_KEY
    }

    static final class Request {
        final String requestId;
        final Action action;
        final String keyId;
        final long policyRevision;
        final String requestedBy;
        final String requestFingerprint;
        final Instant expiresAt;

        Request(String requestId, Action action, String keyId,
                long policyRevision, String requestedBy,
                String requestFingerprint, Instant expiresAt) {
            this.requestId = Objects.requireNonNull(requestId);
            this.action = Objects.requireNonNull(action);
            this.keyId = Objects.requireNonNull(keyId);
            this.policyRevision = policyRevision;
            this.requestedBy = Objects.requireNonNull(requestedBy);
            this.requestFingerprint = Objects.requireNonNull(requestFingerprint);
            this.expiresAt = Objects.requireNonNull(expiresAt);
        }
    }

    static final class Approval {
        final String approverId;
        final Role role;
        final String requestFingerprint;
        final Instant expiresAt;

        Approval(String approverId, Role role,
                 String requestFingerprint, Instant expiresAt) {
            this.approverId = Objects.requireNonNull(approverId);
            this.role = Objects.requireNonNull(role);
            this.requestFingerprint = Objects.requireNonNull(requestFingerprint);
            this.expiresAt = Objects.requireNonNull(expiresAt);
        }
    }

    static void requireTwoIndependentApprovals(
            Request request, List<Approval> approvals,
            String executorId, long currentPolicyRevision, Clock clock) {

        Objects.requireNonNull(request);
        Objects.requireNonNull(approvals);
        Objects.requireNonNull(executorId);
        Objects.requireNonNull(clock);
        Instant now = clock.instant();

        if (request.policyRevision != currentPolicyRevision
                || request.policyRevision < 0
                || !now.isBefore(request.expiresAt)) {
            throw new SecurityException("Stale request or policy");
        }
        if (request.action != Action.ROTATE_KEK) {
            throw new SecurityException("Wrong action for workflow");
        }
        if (approvals.size() != 2) {
            throw new SecurityException("Exactly two approvals required here");
        }

        Set<String> distinctPeople = new HashSet<>();
        Set<Role> distinctRoles = new HashSet<>();

        for (Approval approval : approvals) {
            if (approval == null
                    || !now.isBefore(approval.expiresAt)
                    || !request.requestFingerprint.equals(
                            approval.requestFingerprint)
                    || approval.approverId.equals(request.requestedBy)
                    || approval.approverId.equals(executorId)
                    || !distinctPeople.add(approval.approverId)
                    || !distinctRoles.add(approval.role)) {
                throw new SecurityException("Invalid/duplicate approval");
            }
        }

        if (!distinctRoles.contains(Role.KEY_OWNER)
                || !distinctRoles.contains(Role.SECURITY_APPROVER)) {
            throw new SecurityException("Required roles missing");
        }

        // Production: control plane must verify approval origin,
        // identity/MFA, approver's actual permissions, key ID/version,
        // IMMUTABLE payload fingerprint, revision, and idempotency.
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2030-05-02T12:00:00Z"), ZoneOffset.UTC);
        Instant validUntil = Instant.parse("2030-05-03T00:00:00Z");

        Request request = new Request(
                "rotate-0042", Action.ROTATE_KEK, "billing-kek-v3",
                27L, "kms-operator-a", "trusted-fingerprint-0042",
                validUntil);

        Approval owner = new Approval(
                "billing-key-owner", Role.KEY_OWNER,
                "trusted-fingerprint-0042", validUntil);
        Approval security = new Approval(
                "security-reviewer-b", Role.SECURITY_APPROVER,
                "trusted-fingerprint-0042", validUntil);

        requireTwoIndependentApprovals(
                request, List.of(owner, security),
                "kms-workflow-executor", 27L, clock);
        System.out.println("Two independent approvals: accepted");

        try {
            requireTwoIndependentApprovals(
                    request, List.of(owner, owner),
                    "kms-workflow-executor", 27L, clock);
            throw new AssertionError("Duplicate must fail");
        } catch (SecurityException expected) {
            System.out.println("Duplicate approver: denied");
        }

        try {
            requireTwoIndependentApprovals(
                    request, List.of(owner, security),
                    "kms-workflow-executor", 28L, clock);
            throw new AssertionError("Stale policy must fail");
        } catch (SecurityException expected) {
            System.out.println("Changed policy revision: denied");
        }

        Approval wrongScope = new Approval(
                "security-reviewer-b", Role.SECURITY_APPROVER,
                "fingerprint-for-another-key", validUntil);
        try {
            requireTwoIndependentApprovals(
                    request, List.of(owner, wrongScope),
                    "kms-workflow-executor", 27L, clock);
            throw new AssertionError("Wrong payload must fail");
        } catch (SecurityException expected) {
            System.out.println("Approval for another request: denied");
        }
    }
}
~~~

**Expected output:**

~~~text
Two independent approvals: accepted
Duplicate approver: denied
Changed policy revision: denied
Approval for another request: denied
~~~

### What the example demonstrates

- Approvals must come from **two distinct identities** holding **both mandatory roles**.
- Neither the requester nor the executor may supply an approval when policy requires independence.
- Expired approvals or approvals under a different policy revision are rejected.
- Request fingerprints must match so an approval from another key/action cannot be reused.

### Code limitations

1. `Approval` objects are **simulated**, not authenticated via IdP, digital signatures, sessions, or trusted workflows. Clients could forge two objects and pass if deployed verbatim in production.
2. `requestFingerprint` is just an illustrative string, **not a hash computed over a canonical request**. Bind `keyId`, **key version**, action, parameters, scope, policy revision, and requester.
3. The example does not check `executorId`'s role in IAM or whether one human controls multiple identities.
4. No **atomic consumption/idempotency** or race handling among approvals, key state, and KMS calls.
5. No **data dependency checks**, cryptoperiod, HSM state, or rollback checks.
6. No policy for **actions other than** `ROTATE_KEK` or 3-of-5 quorum rules.
7. Does not call KMS/HSM for **enforcement**. Anyone holding direct provider API access can bypass if IAM is misconfigured.

**This is an exercise in authorization logic, not a complete production approval system.**

## 17. Case study: dual control when destroying a production KEK

### Context

The Billing service rotated its KEK from `kek-v3` to `kek-v4`. The key custodian requests **destroying v3** to eliminate retired material. The database contains DEK records wrapped under both versions; off-region backups may still rely on v3.

### Desired workflow

1. **Custodian submits request** `DESTROY_KEY` for exact key ID/version, reason, and expected state.
2. **Application/data owner** produces evidence that no wrapped DEKs or backups require v3 and writers stopped using v3.
3. **Key owner** approves destruction based on retention and business accountability.
4. **Independent security approver** verifies the key is deactivated, dependencies are cleared, and no incident/legal hold blocks destruction.
5. **Executor** checks policy revision, provider deletion rules, latest dependencies, and valid approvals.
6. **HSM/KMS** runs deletion/destruction per service semantics: e.g., scheduled deletion, grace window, or dedicated material zeroization.
7. **Auditor** reconciles provider events, timestamps, key versions, and evidence to confirm no wrong key was deleted via alias confusion.

### What can still go wrong even with two approvers

Suppose a legacy writer wrapped a new DEK under `kek-v3` after approvers inspected the dependency report. If the workflow fails to recheck **new-use paths and dependencies** immediately before deletion, destruction still causes data loss.

If a cloud KMS uses **scheduled deletion**, two approvals merely move the key into pending deletion; material is not yet destroyed until the **completion event** and provider state reconciliation arrive.

### Takeaway

Dual control is a **necessary governance condition**, yet **never replaces technical checks, data consistency, retention, or backups**.

## 18. Case study: dual control for release artifact signing

A CI/CD pipeline builds artifacts and manifests. The private signing key `release-signing-v5` sits non-exportably inside an HSM. An attacker compromising a service account might submit a malicious artifact's digest to `Sign`.

### Approval model

- **Build system** produces artifacts, SBOM/manifest, and digests inside a controlled pipeline.
- **Release owner** approves the exact version, channel, and artifact set.
- **Independent security/release approver** verifies provenance, policy, and absence of anomalies.
- **Signing executor** accepts **only the digest of the approved artifact set**, validates live approvals, then calls the HSM.
- **Verifiers/consumers** check signature, key ID, trust, metadata, and release channel policy.

~~~mermaid
flowchart TD
    Artifact[Build artifact + canonical manifest] --> Digest[Protected digest/ID]
    Digest --> R[Release approval]
    Digest --> S[Independent security approval]
    R --> Gate{Two approvals match artifact, version, TTL?}
    S --> Gate
    Gate -->|No| Deny[Deny sign + audit]
    Gate -->|Yes| Exec[Least-privilege signing executor]
    Exec --> HSM[HSM Sign exact digest]
    HSM --> Record[Signature + manifest + audit]
~~~

### Why isn't `CKA_SIGN=true` enough?

The HSM knows a key is permitted to `Sign` yet **does not know whether a digest belongs to an approved release**. If a service account holds arbitrary signing rights, a non-exportable private key can still be abused as a signing oracle.

Dual control over the **artifact digest** constrains signing; pair it with build provenance verification, protection against post-approval manifest edits, HSM IAM, and trusted distribution.

### What about old signatures?

When rotating signing keys, older releases may still require public keys/certificates and verification evidence. Never purge historical verification material solely because the private key retired. If a key leaks, evaluate trust/revocation/impact across distributed artifacts.

## 19. Case study: data recovery via a recovery KEK

### Scenario

A support team must recover encrypted invoice records for a customer. The system maintains a **recovery KEK** in KMS to unwrap DEKs when normal paths fail. This path exposes highly sensitive data.

### Control flow

1. Customer or authorized representative initiates recovery per procedure.
2. **Data owner** verifies identity and exact scope: tenant, records, purpose, and recipients.
3. **Security approver** evaluates preconditions and abuse risk using MFA/step-up per risk tier.
4. Workflow issues temporary `Unwrap` access to the executor for **exact key ID and dataset**, instead of system-wide grants.
5. Executor processes data inside a restricted environment, protecting DEKs/KEKs/plaintext as permitted.
6. Upon completion, access is revoked; audits record **request ID, owner, approvers, key ID, record count, timestamps, and outcomes**, never plaintext/DEKs.
7. Trigger notifications and post-reviews per policy, especially when recovery operates outside data-owner paths.

### Special risks

If an attacker can self-approve both steps via two accounts, or self-grant `kms:Decrypt` via policy editing, dual control collapses.

If raw DEKs leak during recovery, rewrapping under a new KEK **does not recall copied DEKs**. Evaluate re-encryption, exposed data scope, and incident response.

## 20. Auditing and detecting dual-control bypasses

A system with multiple approvals yet lacking independent audits still cannot prove constraints held.

### Events to log

| Event | Minimum contents | Must never log |
|---|---|---|
| `KEY_ACTION_REQUESTED` | Request ID, actor, action, key ID/version, policy revision | Raw private keys/DEKs/KEKs |
| `APPROVAL_GRANTED` | Approver identity/role, timestamp, request digest, TTL | Credentials/MFA secrets |
| `APPROVAL_DENIED` | Denial reason within safe exposure bounds | Excessive sensitive client detail |
| `APPROVAL_EXPIRED` | Request ID and deadline | Secrets |
| `POLICY_CHANGED` | Editor, diff, before/after revisions | Access tokens |
| `KEY_ACTION_EXECUTED` | Executor, provider API, key ID, outcome, idempotency ID | Plaintext and key material |
| `BREAK_GLASS_USED` | Criteria, temp rights, identity, TTL, review | Raw recovery keys |
| `KEY_DESTRUCTION_COMPLETED` | Provider evidence, final state, approval refs | Key copies in logs |

### Signals requiring alerts

- Same identity or control factor used for both approval steps.
- Approval tied to a mismatched request fingerprint or replayed on another key.
- Provider logs `Delete`, `Decrypt`, `Export`, `Sign`, or policy edit **without a matching approved request**.
- Admin self-grants IAM permissions immediately after workflow rejection.
- Executor invokes permissions outside the granted window.
- Key state or policy revision changes between approval and execution.
- Break-glass becomes routine operational practice.
- Destruction executes while dependency inventory still shows dependent data.

**Reconcile approval logs with provider logs.** A workflow may log "Approved" while the KMS call failed or never ran; conversely, a provider command may run via a bypass unknown to the workflow.

## 21. Testing and threat modeling for dual control

### 21.1. Critical negative tests

1. **Single approval only:** System must reject.
2. **Two approvals from same identity:** Must reject.
3. **Requester self-approves when barred by policy:** Must reject.
4. **Wrong pair of roles:** e.g., two custodians cannot substitute for owner + security when mandated.
5. **Expired approval:** Must reject.
6. **Different key ID/version or tenant:** Must reject even if requests appear similar.
7. **Payload modified post-approval:** Must invalidate and require re-approval.
8. **Policy revision shifted:** Must recheck rather than blindly honoring old approvals.
9. **Replay/duplicate execution:** Only safe idempotent retry of the valid task; never execute twice unintendedly.
10. **Direct provider call:** Unapproved principals cannot bypass the control plane.
11. **Admin edits IAM/roles/approval store:** Blocked or guarded by equivalent controls.
12. **Alias changed mid-flight:** Executor never touches wrong key material.
13. **Key suspended/compromised pre-execution:** Must re-evaluate.
14. **New data dependency appears post-check:** Block destruction until resolved.
15. **Network failure mid-execution:** Workflow avoids ambiguous state on whether rotation/destruction occurred.

### 21.2. Threat modeling must include insiders

Threats are not solely external attackers. Account for:

- **Insiders** holding KMS or IdP privileges.
- Engineers able to merge/deploy workflow pipeline code.
- Audit/log pipeline administrators.
- Broadly privileged service accounts susceptible to compromise.
- Staff able to reset MFA or assign approver roles.
- Holders of poorly protected HSM quorum tokens/key shares.
- Departed personnel whose permissions or authenticators weren't revoked.

### 21.3. Never trade away availability blindly

If a data-rescue or vulnerability-containment task stalls because an approver is away, build **valid fallback procedures** (backup approvers, on-call rotations, pre-defined break-glass). Avoid pressuring operators into sharing accounts or leaving superadmin rights permanently open.

**Security and availability must be designed together**, backed by pre-incident drills.

## 22. Common mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Two approval checkboxes yet one human controls both accounts | Dual control exists only on paper | Independent identities, MFA, delegation controls |
| Counting two clicks from the same approver | No second party | Unique person/role checks |
| Approval unbound from key ID/version | Approval shifted to another key | Canonical request fingerprint |
| Blanket approval "to do anything" | Access exceeds intended scope | Scope by operation, tenant, TTL, payload |
| Letting admins edit the approval DB directly | Easy decision forgery | Integrity-protected approval store and IAM |
| Letting custodians self-grant `Sign/Decrypt` via policy | Bypass SoD | Block indirect/self-escalation rights |
| Checking only in the UI | Direct APIs remain open | Enforce at control plane/provider |
| Assuming PKCS#11 key usage equals dual control | HSM still accepts single-caller calls | Use supported quorums/workflows |
| Two approvers skipping dependency checks before Destroy | Data loss | Block writers, verify retention/backups |
| Unbound revision/timestamps | Stale approvals used under new policy | Revalidate, TTL, one-time use |
| Splitting keys by slicing byte strings | Fails split knowledge | Standard threshold/sharing schemes |
| Requiring two approvals for every Encrypt | Unworkable, adds little real safety | Apply dual control to policy edits and high-risk ops |
| Always forcing approval wait before emergency suspend | Delays containment of abuse | Emergency containment role + post-review |
| Assuming non-exportable HSM keys cannot be abused | Signing oracle, Decrypt oracle | Business approval, IAM, auditing |
| Ignoring offboarding | Departed staff retain approval tokens/roles | Offboarding and credential rotation |
| Logging approvals without provider events | Cannot prove real execution | Cross-check KMS/HSM audits |
| Permanent break-glass privileges | Standing open backdoor | TTL, scope, reporting, revocation |
| Two people approving resume of an exposed key | Does not restore confidentiality | Replace key material and handle incident |
| Destroying key post-rewrap while old backups persist | Backups become unrestorable | Dependency inventory and DR drills |
| Treating dual control as purely manual ceremony | Misses automation and APIs | Design end-to-end enforcement |

## 23. Checklist for deploying dual control in production

1. **Scope:** Which operations require dual control? Are they mapped to key purpose, risk tier, data, and environment?
2. **Identity:** Are both approvers truly independent, accountable, and strongly authenticated?
3. **Roles:** Are specific pairs such as owner + security, custodian + security, or approved quorums enforced?
4. **SoD:** Are requester, executor, key user, and auditor separated from approvers?
5. **Indirect privileges:** Can anyone self-grant `Decrypt/Sign/Export`, edit IAM/key policies, role trusts, or workflow code to bypass?
6. **Request binding:** Do approvals bind to action, key ID/version, purpose, tenant, data scope, parameters, and policy revision?
7. **Canonicalization:** Is the payload immutable and the request digest/ID protected from tampering?
8. **TTL/replay:** Do approvals expire, enforce single-use/idempotency, and invalidate when policy shifts?
9. **Final recheck:** Are state, cryptoperiod, version, data dependencies, and incident status rechecked right before calling the provider?
10. **Provider enforcement:** Do KMS/HSM/IAM block direct calls outside the workflow and self-escalation?
11. **Key generation:** For root/CA/recovery keys, are key ceremonies, approved RNG/DRBGs, and HSM boundaries in place?
12. **Split knowledge:** If M-of-N or secret sharing is used, are standard mechanisms and independent share custody enforced?
13. **DEK/KEK:** Are `Unwrap`, backups, rewrap, re-encrypt, and Destroy classified by risk?
14. **Signing:** Are artifact/digest contents, signing oracles, certs/JWKS, and signature history controlled?
15. **HMAC/ECDH:** Does dual control govern distribution/trust/rotation without slowing every webhook or TLS handshake?
16. **Recovery:** Do recovery workflows enforce proper approver roles, least privilege, tenant/time limits, and auditing?
17. **Emergency:** Are rapid suspend, backup approvers, short-lived break-glass, and post-reviews established?
18. **Consistency:** Do workflows enforce revisions, transactions/idempotency, race controls, and failure recovery?
19. **Evidence:** Can approval logs and provider actions reconcile with integrity/retention protection and zero leaked key material?
20. **Negative tests:** Have duplicate identities, wrong roles, expiration, altered keys/payloads, and direct provider bypasses been tested?
21. **Retirement:** Before deletion, are dependency inventory, backup/DR drills, and genuine destruction approvals completed?
22. **Offboarding:** Are privileges/tokens of departing approvers or custodians revoked and backup pools updated?
23. **Periodic review:** Are dual-control exceptions, superadmin rights, and break-glass activations reviewed?
24. **Outcome:** Can you prove **no single individual can complete high-risk operations** through any managed path?

### Key takeaways

**Dual control** requires **two authorized, independent principals to jointly participate in or authorize sensitive operations**, especially when governing **root keys, KEKs, private signing keys, HSMs, recovery, and destruction**. It **differs from separation of duties, split knowledge, and M-of-N**, though these mechanisms complement one another. What matters is not the number of signatures in a ticket, but **identity independence, request immutability, non-bypassable KMS/HSM enforcement, fresh precondition checks, and reconcilable audits**. Across the key lifecycle, dual control stops one person from unilaterally generating, provisioning, using, rotating, recovering, or destroying keys; it must work alongside **CSPRNGs, IAM least privilege, DEKs/KEKs in envelope encryption, digital signatures, KDFs, rotation, suspension, revocation, and historical data retention**. An effective dual-control policy both **prevents abuse** and **enables operations and incident response** along pre-designed, tested paths.
