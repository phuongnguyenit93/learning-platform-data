# Separation of duties (Duty separation in cryptographic key management)

## 1. What is separation of duties?

**Separation of duties (SoD)** is the principle of organizing responsibilities and permissions so that **no single individual, account, or system component can unilaterally complete an entire sensitive sequence of actions** without independent oversight controls.

In **cryptographic key management**, SoD prevents scenarios such as:

- One person **creating a key, self-approving it, exporting the plaintext key, altering the key policy, and deleting logs**.
- An administrator **self-granting KMS Decrypt**, reading data with that permission, and erasing the evidence.
- A service both **signing documents** and **approving the content to be signed**, without an independent business authorization source.
- An operator **destroying a KEK** without the data owner confirming that encrypted DEKs and backups have been migrated.

SoD is a **people, process, and technology control**, not a cryptographic algorithm. A system running AES-256, RSA, ECDSA, and an HSM remains vulnerable if all privileges concentrate in a single actor.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this topic spans the lifecycle **generate → provision → store → use → rotate → revoke → destroy**, connecting **KMS/HSM, DEK/KEK, envelope encryption, digital signatures, IAM, and auditing**.

**Goal:** whoever can **request** an action cannot automatically **approve** it, whoever **executes** it cannot **self-certify** correctness, and whoever **uses a key** cannot **alter the policy governing that key**.

~~~mermaid
flowchart LR
    Q["Change requester"] --> A["Independent approver"]
    A --> O["Operator / execution workflow"]
    O --> K["KMS/HSM executes operation"]
    K --> V["Independent verifier / control"]
    V --> L["Protected audit log"]
    L --> R["Periodic access recertification"]
~~~

The diagram shows **logical control roles**; it does not mandate one dedicated employee per box in every enterprise. What is mandatory is that **duty conflicts are identified, privileges do not concentrate beyond accepted risk, and compensating controls apply when full separation is impractical**.

## 2. Why is SoD critical for cryptographic keys?

Cryptographic keys are **points of concentrated power**: anyone holding or able to invoke a key can often decrypt, compute MACs, sign, or access dependent data.

| Asset | Risky privilege concentration | Potential outcome |
|---|---|---|
| **AES DEK** | Generate + read plaintext key + Decrypt data + alter audits | Sensitive data exposure and untraceable access |
| **KMS KEK** | ChangeKeyPolicy + Unwrap + ScheduleDeletion | Unwrapping many DEKs or destroying recoverability |
| **Private signing key** | Approve documents + Sign + alter business history | Cryptographically valid signatures on unauthorized content |
| **CA private key** | Issue identities + Sign certificates + add trust roots | Issuing fraudulent certificates trusted across systems |
| **HMAC/PSK secret** | Distribute secret + authorize verifiers + write logs | Impersonating a secret-sharing party |
| **Recovery key** | Store + retrieve + use + delete copies | Broad data unlocking with no second check |
| **IAM/KMS admin role** | Grant permissions + self-use + delete audits | Bypassing every control boundary |

### 2.1. Threat model

SoD mitigates risks from:

1. **Malicious insider abuse:** an authorized person misusing legitimate access.
2. **Credential compromise:** compromising one principal is insufficient to manipulate the whole workflow.
3. **Human error:** risky delete/rotate/revoke decisions are caught by another person or independent check.
4. **Workflow abuse:** technically valid cryptographic operations lacking business approval.
5. **Audit tampering:** the person causing an incident cannot easily erase tracks in a system they administer.

**Limitations:** SoD does not eliminate **collusion** among multiple people, logic bugs in approval systems, or an attacker compromising multiple accounts simultaneously. Therefore, combine it with MFA, IAM, HSMs, tamper-evident logging, monitoring, and drills.

## 3. SoD vs. least privilege, dual control, and split knowledge

These terms are related yet **do not replace one another**.

| Concept | Question addressed | Example |
|---|---|---|
| **Separation of duties** | Which duties **must not be fully controlled by one actor**? | Policy editor cannot self-approve policy edits |
| **Least privilege** | What **minimum permissions** does each actor need? | Service gets Encrypt only, never DeleteKey |
| **Dual control / four-eyes** | Does a sensitive action need **at least two independent people/controls**? | Two approvers required to create a recovery key backup |
| **Split knowledge** | Is a secret **divided into parts** so no one knows the whole? | Splitting a recovery secret into shares under a designed scheme |
| **Two-person integrity** | Can the operation run only when two authorized actors participate? | Enabling HSM recovery mode requires two people |
| **RBAC** | How are permissions assigned via roles? | Key operator, key owner, auditor |
| **ABAC** | How are permissions conditioned on attributes/context? | Production operator in team A with an active incident ticket |
| **PAM/JIT** | Are special privileges granted **temporarily** and monitored? | Granting Rotate access for one maintenance window |
| **Independent audit** | Is there verification outside the executor? | Auditor reads KMS events and registry logs independently |

**Distinction example:** Two people who both know a complete plaintext KEK and jointly click Approve implement **UI dual control**, yet **not split knowledge**. Conversely, splitting a secret into shares where **one person holds threshold shares** fails real SoD goals.

### 3.1. Dual control does not mean everything waits for two people

**GetPublicKey** or signature **Verify** should not require manual human approval every time. By contrast, **changing key policy, exporting keys, enabling recovery access, destroying KEKs, or modifying trust roots** carry high risk and warrant multi-layer controls.

Apply SoD **proportionally to risk**. Putting human approvers in front of every Encrypt call breaks availability; better practice separates **policy definition** from **routine operation execution** via IAM/KMS constraints.

## 4. Key roles

| Role | Responsibilities | Should not hold by default |
|---|---|---|
| **Accountable key owner** | Purpose, key classification, cryptoperiod, lifecycle decisions | Reading raw key material or bypassing policy unilaterally |
| **Data owner** | Which data, which tenant, retention, and recovery requirements | Direct HSM operations |
| **Key custodian / operator** | Operating KMS/HSM, backups, health, configuration | Self-approving all changes or Decrypting data |
| **Security policy administrator** | Authoring policies, governing key usage, risk reviews | Self-using every key under policies they authored |
| **IAM administrator** | Managing identities, permissions, grants, federation | Unrelated KMS Decrypt access |
| **Key creator / provisioning workflow** | Generating and registering keys and metadata | Activating keys unilaterally outside approvals |
| **Application cryptographic consumer** | Encrypt, Decrypt, Sign, Verify, Wrap/Unwrap per business rules | ChangeKeyPolicy, ExportKey, or ScheduleDelete |
| **Approver / change authority** | Approving high-risk changes against evidence | Self-executing/hiding operations |
| **Incident responder** | Containment, revocation, emergency restrictions | Permanent destruction without safeguards |
| **Auditor** | Inspecting events, evidence, policy exceptions | Administering and deleting own audit logs |
| **PKI/trust administrator** | Managing certificates, public trust, revocation | Signing arbitrary identities with CA private key out of process |
| **Recovery custodian** | Safeguarding shares or recovery paths | Reconstructing full secrets alone without prerequisites |

### 4.1. Owner vs. operator and consumer

The **owner** is accountable for *purpose and decisions*, the **operator** maintains infrastructure, and the **consumer** invokes authorized operations. For example, a payments team owns the KEK, platform infra operates KMS, Payment Service calls Wrap/Unwrap per permissions, and security monitors events.

Never designate a **service account** as owner simply because it calls Decrypt. Automation can be a **consumer**, while governance accountability requires a **human team/individual able to approve changes and respond to alerts**.

## 5. RACI matrix across the key lifecycle

**RACI** defines:

- **R – Responsible:** directly executes the work.
- **A – Accountable:** holds ultimate accountability and decision authority.
- **C – Consulted:** consulted before decisions.
- **I – Informed:** notified of outcomes.

This table is an **organizational example**, not fixed law. Every activity needs **one clear A role**; for sensitive actions, **R and A should not be the same person/account** unless approved compensating controls exist.

| Activity | Key owner | KMS operator | Security approver | App/data owner | Auditor |
|---|---|---|---|---|---|
| Define purpose/cryptoperiod | **A** | C | C | **R** | I |
| Generate key per policy | A | **R** | C | C | I |
| Approve Activate/ChangePolicy | C | R when executing | **A** | C | I |
| Grant Encrypt/Decrypt/Sign | A for need | R config | **A** for control if high-risk | C | I |
| Routine Encrypt/Decrypt | I | I | I | **A/R** via authorized service | I |
| Scheduled rotation | **A** | **R** | C | C/R cutover | I |
| Emergency suspend/revoke | C/A per policy | **R** | A or break-glass post-review | C | I |
| Backup/recovery paths | A | **R** | C/A if high-risk | C | I |
| Schedule destruction | A on dependencies | **R** | **A** on destructive approval | C | I |
| Audit and policy drift review | C | C | C | I | **A/R** |

An "A" cell does not grant API permissions automatically. **IAM/KMS grants** and **approval workflows** determine what a principal can technically execute.

### 5.1. RACI does not substitute for permission conflict checks

RACI is a responsibility document. It fails if two roles map to **the same person**, or if one principal can assign extra roles to itself. Therefore audit **real human identities, direct rights, inherited roles, group memberships, emergency rights, and service accounts**.

## 6. Classifying duty conflicts (SoD conflicts)

An **SoD conflict** occurs when an actor can combine permissions to form an attack path or an unmonitored operation.

| Permission combination | Why is it dangerous? | Recommended policy |
|---|---|---|
| **GenerateKey + ApproveActivation** | Self-create and push key into production | Separate approvers or independent automated policy gate |
| **ChangeKeyPolicy + Decrypt/Unwrap** | Open access for self and decrypt | Separate policy admin from data-plane consumers |
| **ExportKey + read data/backups** | Can extract both key and ciphertexts | Prohibit export or enforce strict dual control |
| **Sign + approve document content** | Forged documents bear valid cryptographic signatures | Separate business approval from cryptographic signing |
| **IssueCertificate + TrustRootManagement** | Self-issue and force system trust | Separate CA issuance, trust admin, and auditing |
| **ScheduleDelete/Destroy + approve destruction** | Destroy key without a second person | Independent approval + dependency checks |
| **RotateKey + un-audited key version mapping edit** | Can point alias to rogue material | Version pinning, change evidence, and reviews |
| **ChangeIAM + grant own privileged access** | Self-escalate via groups/roles | Escalation detection, PAM, and permission boundaries |
| **PerformCryptoOperation + edit audit logs** | Conceals misuse | Central immutable/tamper-evident audit managed independently |
| **Backup key material + unilateral restore** | Can restore secrets outside oversight | Separate recovery custodians, approvals, and monitoring |

### 6.1. Static SoD vs. dynamic SoD

- **Static SoD:** prohibits the same principal or person from simultaneously holding two conflicting roles, e.g., PolicyAdmin and PrivilegedDecryptor.
- **Dynamic SoD:** allows one person to hold two capabilities in separate contexts, while **prohibiting self-request and self-approval on the same operation**, or using both roles within the same session/workflow.

For example, a specialist may act as both developer and reviewer, yet **cannot approve a rotation request they created themselves**. This constraint binds to **identity and operation**, not merely role names.

### 6.2. Transitive conflicts

Someone lacking direct Decrypt permission who holds **ModifyIamRole** and can assign Decrypt to themselves still creates a risk. SoD checks must evaluate **privilege escalation and policy-editing rights**, not only current direct assignments.

## 7. SoD during key generation (Generate)

Proper key generation requires more than a CSPRNG and sound algorithm. It must prevent any single party from arbitrarily setting **key origin, purpose, owner, usage, and export policy** without oversight.

Reference flow:

~~~mermaid
sequenceDiagram
    participant O as Service/Data owner
    participant P as Policy approver
    participant W as Key provisioning workflow
    participant K as KMS/HSM
    participant A as Audit system

    O->>W: Request key: purpose, algorithm, owner
    W->>P: Validate classification, usage, policy
    P-->>W: Approve or reject with evidence
    W->>K: Generate key material within permitted scope
    K-->>W: Key reference/version and metadata
    W->>A: Event: approver, actor, key ID, result
    W-->>O: Key reference; never return disallowed secrets
~~~

Controls to enforce:

1. Requester specifies **purpose, key type, owner, and environment**.
2. Policy engine or independent approver checks algorithm, key size/curve, exportability, cryptoperiod, and data classification.
3. Workflow runs GenerateKey with permissions **scoped to exact provider/account/tenant**.
4. If signing private keys or KEKs must be non-exportable, verify the actual KMS/HSM boundary.
5. Register key ID/version, owner, and policy; audits **must never contain plaintext DEKs or private keys**.
6. Activate/grant usage only after required verification evidence is recorded.

**Never let the creator alter key origin or import a weak secret and declare it a safe new key.** KMS/HSM cannot add entropy to weak imported key material.

## 8. SoD in key provisioning and storage

### 8.1. Secret distribution differs from public key distribution

- **Symmetric keys, HMAC keys, plaintext DEKs, and private keys** must stay inside confidentiality boundaries, reaching only authorized consumers.
- **Public verification keys/certificates** may be public yet require a trusted source; replacing them in trust stores is sensitive even though public keys aren't secret.
- **KMS key IDs/aliases** are typically references rather than secrets, yet can reveal organizational metadata and still warrant appropriate view restrictions.

**SoD applies to distribution configurations too.** A developer must not unilaterally upload a new public key into every verifier's trust list without issuance evidence.

### 8.2. KMS/HSM and technical boundaries

An HSM can protect a private key from export, yet anyone holding **Sign** permission can still abuse signing if inputs aren't validated. Therefore separate:

- **Key administrator:** creates/organizes keys, configures policies.
- **Crypto user:** calls Sign/Decrypt/Wrap per purpose.
- **Security officer:** approves and reviews risky changes.
- **Auditor:** inspects events independently.
- **Recovery operator:** executes recovery under a separate policy.

Actual role names vary by HSM/KMS vendor. **Never assume a "Security Officer" has identical permissions across all HSMs**, or that every KMS natively supports API-level dual control. Verify actual capabilities, configurations, and active policies.

## 9. SoD in DEK/KEK usage and envelope encryption

**Envelope encryption** typically uses **DEKs** for data and **KEKs** to protect DEKs. SoD must hold across data owners, consumers, KEK owners, and KMS admins.

~~~mermaid
flowchart TD
    D["Data owner: policy and classification"] --> P["Approval + tenant authorization"]
    P --> A["Application: AES-GCM with DEK"]
    K["KMS/HSM: non-exportable KEK"] --> W["Wrap/Unwrap DEK per IAM"]
    W --> A
    A --> S["Ciphertext + nonce + tag + encrypted DEK"]
    I["IAM admin: manages roles"] --> W
    U["Independent audit team"] --> L["Audit KMS and business operations"]
    W --> L
    A --> L
~~~

### 9.1. Access separation example

| Actor | Should have | Should avoid |
|---|---|---|
| **Service Encryptor** | GenerateDataKey or Encrypt/Wrap within permitted tenant | DeleteKey, ChangeKeyPolicy, ExportKEK |
| **Service Decryptor** | Decrypt/Unwrap for business-authorized data | Self-adding grants, administering other tenants |
| **KMS key operator** | Manage key versions, health, approved rotations | Decrypting user business data |
| **Data owner** | Approve classification, retention, recovery scope | Unnecessary KMS Decrypt access |
| **Security approver** | Review policy changes, handle incidents | Reading plaintext keys |
| **Auditor** | Read audit metadata, findings, grants | Modifying/deleting logs or using KEKs |

In some KMS APIs, `GenerateDataKey` returns a **plaintext DEK to the application**. That does not inherently break SoD when allowed by architecture and properly scoped, provided the app governs **DEK RAM lifetime, logging, key scope, nonce uniqueness, and tenant authorization**.

### 9.2. KMS policy does not replace business authorization

KMS can confirm a service may call Decrypt, yet **does not know whether end user X may view invoice Y** without verified binding (such as encryption context plus business checks). **The service must authorize the user/tenant before calling KMS.**

If an app uses tenant A's key on tenant B's data, the flaw sits in data/authorization logic even if the key policy remained intact.

### 9.3. Nonces and secret usage

SoD does not prevent **AES-GCM nonce reuse**. Enforce nonce uniqueness per DEK, separate writers/counters, test retry/restore paths, and cap traffic volume. This is an independent cryptographic control paired with SoD.

## 10. SoD in digital signatures and PKI systems

Digital signatures require **two distinct authorizations**:

1. **Business authorization:** which content is approved to be signed, and who may approve it?
2. **Cryptographic authorization:** which principal may call Sign using which private key?

With only the second layer, a compromised service can invoke HSM Sign and create **mathematically valid signatures on unapproved documents**.

### 10.1. Document signing workflow with SoD

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant B as Business approver
    participant S as Signing service
    participant H as HSM
    participant V as Verifier/Audit

    U->>B: Submit document and transaction ID
    B-->>S: Verified approval evidence
    S->>S: Check amount, tenant, hash, approval scope
    S->>H: Sign content bound to the request
    H-->>S: Signature
    S-->>V: Document + signature + key ID + approval reference
    V->>V: Verify signature and policy/business rules
~~~

Approval evidence should **bind directly to the exact content or digest, version, purpose, identity, and expiration** so an approval for document A cannot be replayed on document B.

**Document approvers must not bypass checks by running the signing workflow directly**, and signers must not review transactions they issued themselves.

### 10.2. Separating PKI operations

For CA and certificate lifecycles, inspect conflicts between:

- Certificate requests and **identity verification**.
- Certificate content approval and **CA signing operations**.
- CA/trust-root config and **issuance auditing**.
- Public trust distribution and **issuer key replacement rights**.
- Certificate revocation and **incident records/data management**.

**Public keys are not secret**, yet injecting a rogue public key into a trust store tricks the system into trusting an impostor. Thus `ChangeTrustStore/PublishJWKS` carries far higher risk than `GetPublicKey/Verify`.

## 11. SoD in planned rotation

Rotation typically spans multiple people or services:

~~~mermaid
flowchart LR
    O["Owner proposes rotation"] --> P["Approver reviews plan"]
    P --> G["KMS operator generates v2"]
    G --> A["Activate after readiness checks"]
    A --> C["App team cuts over traffic"]
    C --> V["Independent verification"]
    V --> R["Retire v1, keep dependencies"]
    R --> D["Destruction approval when eligible"]
~~~

### 11.1. KEK rotation vs. DEK rotation

- **KEK rotation:** when old KEK material is uncompromised and envelope encryption supports it, DEKs can be **rewrapped** under the new KEK without necessarily re-encrypting all payloads.
- **DEK rotation:** generally requires **re-encrypting data** under a new DEK.
- **Signing key rotation:** requires publishing new public verification keys/certificates, updating verifiers, and handling historical signatures.

SoD must separate **requester and approver**, **KMS executor**, and **independent verifier confirming data/trust actually migrated**. Never destroy the old key simply because the operator saw GenerateKey succeed.

### 11.2. Executors must not self-certify destruction readiness

For example, someone running a rewrap script who self-declares "all DEKs migrated" may miss backups. The **data owner** or an independent inventory check must verify remaining encrypted DEKs, objects, archives, retention, and restore capability before approving destruction.

## 12. SoD in suspension, revocation, and destruction

These steps differ sharply in reversibility.

| Action | Risk | SoD control |
|---|---|---|
| **Suspend** | Can disrupt applications, though usually reversible per provider | Grant responders scoped authority, auditing, and post-condition checks |
| **Resume** | Can reopen an exposed path | Independent risk reviewer; never auto-restore REVOKED |
| **Revoke** | Withdraws access/trust across consumers, impacts transactions | Incident approval/post-review, trust propagation |
| **ScheduleDelete** | Starts countdown to destruction, impacts backups | Dependency clearance + independent approval |
| **Destroy** | Potential permanent data loss | Dual control, retention/backup review, provider evidence |

### 12.1. Never destroy while dependent DEKs remain

If a KEK is destroyed before all needed encrypted DEKs are rewrapped/migrated, the enterprise can lose valid data. Proper control is not merely "two people clicking Delete"; both need **independently verified dependency evidence**.

### 12.2. Revoking a signing key requires updating verifiers

Disabling a private key in an HSM **does not automatically invalidate its public verification key**. If the private key was copied, an attacker can sign outside the HSM. PKI/trust owners must manage certificate revocation, JWKS, trust stores, and caches; auditors verify propagation.

### 12.3. Mark DESTROYED only when genuinely destroyed

ScheduleDeletion and actual destruction may be separated by a provider waiting period. Never let callers self-set DESTROYED and delete logs. **Observed KMS/HSM state and backup handling evidence** must be confirmed, and never claim stolen external copies were remotely wiped.

## 13. Enforcing SoD with IAM, RBAC, ABAC, and policy boundaries

RACI/RBAC is the starting point; real enforcement lives in **API permissions, identities, and execution conditions**.

### 13.1. Separating roles across control plane and data plane

~~~text
Control plane:
  KeyPolicyAdmin: creates/edits policies, cannot Decrypt.
  KeyLifecycleOperator: rotates/disables per approval, cannot self-approve.
  IAMAdmin: assigns/governs roles, cannot self-use secrets.
  Auditor: reads audits, cannot delete logs.

Data plane:
  EncryptService: Encrypt / Wrap within valid scope.
  DecryptService: Decrypt / Unwrap for matching tenant.
  SigningService: Sign approved content.
  Verifier: Verify using trusted public keys.
~~~

This is a logical model. Granular permission separation **depends on the specific KMS/HSM and API**. Providers enforce permissions differently, so verify docs and run negative permission tests.

### 13.2. ABAC and context binding

A policy can bind operations to:

- **Environment/tenant:** production vs. staging; tenant A vs. tenant B.
- **Key purpose:** Encrypt, Decrypt, Sign, Wrap, Unwrap.
- **Source identity/workload:** service principal, workload identity, project, cluster.
- **Time and change context:** maintenance window, JIT privilege, approval reference.
- **Request context:** encryption context/AAD where supported by provider and verified by the app.
- **Device/network posture:** only when backed by trusted telemetry and policy.

**Never treat client-supplied fields as sources of truth.** For example, a client passing `approved=true` or `tenant=VIP` must never unlock KMS/app access without trusted authentication and authorization checks.

### 13.3. Look beyond role names

An account may **inherit** permissions across multiple groups, role assumptions, temporary credentials, or policy grants. Someone without direct Decrypt who can **edit IAM to grant themselves Decrypt** still creates an SoD breach. Audits must inspect **effective permissions and privilege escalation paths**.

## 14. Dual control and multi-party principles

**Dual control** requires at least two authorized actors to participate in a critical operation. In key management, this can take the form of **maker-checker** (one requests, another approves), **two-person operation** (two operators jointly act), or **n-of-m approval** (an approval threshold across eligible parties).

### 14.1. Actions typically requiring dual control

| Action | Why high risk? | Control form |
|---|---|---|
| Export plaintext key if permitted by policy | Secret copy can leave protection boundary | Independent approval, tight scope, full evidence |
| Edit key policy to grant Decrypt/Sign | Enables data/signature abuse | Maker-checker + policy diff inspection |
| Recover master/recovery key | Unlocks broad data or root authority | HSM M-of-N or multi-person workflow per capability |
| Modify CA/trust root | Can trick systems into trusting rogue identities | Independent approval and trust propagation checks |
| ScheduleDelete/Destroy KEK | Can render thousands of DEKs unrecoverable | Dependency clearance + dual approval |
| Revoke widely used signing key | Disrupts many verifiers and transactions | Incident authority + post-review per urgency |
| Modify SoD rules | Can dismantle controls themselves | Independent security policy governance, code review, auditing |

### 14.2. Verify two real people, not just two accounts

Two distinct user IDs may belong to one person or share one credential. When policy requires two independent humans, workflows must use **verified human identities** (such as a stable person ID from a directory), not merely comparing usernames.

Also verify:

- **Requester is not an approver** on the same change request.
- Both approvers hold **valid authority** at approval time.
- Approval binds to **key ID, material version, action, and change content**.
- An old approval cannot be replayed on another request.
- No one can **alter payloads post-approval** while skipping re-approval.
- Executors cannot **forge approvals** inside a system they control.

### 14.3. Approval quorum is not threshold cryptography

Requiring **two approval signatures** for DestroyKey does not split the key into two shares. An HSM may let one authorized role execute an API once the workflow collects enough approvals. By contrast, **threshold cryptography** mathematically distributes secrets or signing computation across parties under a specific protocol.

Clearly document whether the system uses **approval quorums**, **HSM operational quorums**, or **cryptographic thresholds**, because their security assumptions differ.

## 15. Split knowledge and managing recovery secrets

**Split knowledge** limits any single person from holding enough of a secret to control the system. It can be implemented with an evaluated secret-sharing scheme—such as **Shamir's Secret Sharing** in an appropriate design—or HSM-supported quorum/recovery features.

Conceptual example: a recovery secret is split into **5 shares** requiring **at least 3 shares** (3-of-5) to reconstruct. Under an ideal scheme, fewer than k shares yield no information to recover the value.

~~~text
Recovery secret (inside trust boundary)
                  |
         Split via 3-of-5 scheme
                  |
          +-------+-------+-------+-------+
          |       |       |       |       |
        Share1  Share2  Share3  Share4  Share5
          |       |       |       |       |
        PersonA PersonB PersonC PersonD PersonE

  Recovery: any 3 valid shares processed
  through an authenticated, audited recovery workflow.
~~~

### 15.1. Conditions for meaningful split knowledge

1. **Truly independent distribution:** shares are never stored together in one folder or vault readable by one person.
2. **Share protection:** each share has storage security, authentication, access logging, and loss handling.
3. **Reconstruction environment:** reconstruct only in authorized systems, minimizing plaintext lifetime and memory/log leakage.
4. **Distinct custodians:** prevent one person from accumulating multiple shares, including during org changes.
5. **Recovery drills:** periodically test recovery with safe test data/procedures, verifying thresholds and share-holder replacement.
6. **Boundaries:** successful reconstruction does not authorize using the secret for arbitrary purposes.

**Never roll your own Shamir/threshold code for production** without vetted libraries, distribution procedures, and security boundaries. Evaluate leakage risks during sharing, share replacement, storage, and in-RAM assembly.

### 15.2. HSM quorums vs. split knowledge

An HSM may require multiple operators to authenticate before unlocking a privileged function while **key material never leaves the HSM**. That provides strong dual control **without anyone holding plaintext KEK shares**. Never assume every HSM offers identical M-of-N features or role names.

### 15.3. When a recovery custodian leaves

Revoke access, replace share holders, or redistribute shares per approved procedure. Never email a copy of a share to the replacement. Every step requires **owner, inventory, approval, chain of custody, and auditing**.

## 16. Verifiable maker-checker workflow

An SoD workflow should be modeled as an **evidenced state machine**, not merely an "Approved" checkbox.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING: Verify input, identity, scope
    VALIDATING --> WAITING_APPROVAL: Policy compliant
    VALIDATING --> REJECTED: Missing rights or conflict
    WAITING_APPROVAL --> APPROVED: Quorum met and no self-approval
    WAITING_APPROVAL --> REJECTED: Denied / expired
    APPROVED --> EXECUTING: Dispatch to operator or workflow
    EXECUTING --> VERIFYING: Provider returns outcome
    VERIFYING --> COMPLETED: Readback and audit succeed
    VERIFYING --> REQUIRES_ATTENTION: Postconditions fail
    COMPLETED --> [*]
    REJECTED --> [*]
~~~

### 16.1. Evidence required per request

| Group | Suggested fields | Meaning |
|---|---|---|
| **Target** | provider, account, keyId, materialVersion | Exact material to change |
| **Action** | requestedAction, purpose, parameter digest | Distinguish ChangePolicy, Rotate, Revoke, Destroy |
| **Requester** | requesterPersonId, service principal, team | Prevent self-approval and verify owner |
| **Approvers** | approverPersonIds, roles, approval timestamps | Achieve independent quorum |
| **Approval** | policyVersion, signed request digest, expiresAt | Prevent replaying old approvals after edits |
| **Execution** | operator/service, operationId, expectedRevision | Idempotency and stale-request protection |
| **Outcome** | desiredState, observedProviderState, effectiveAt | Do not trust ACKs blindly |
| **Audit** | incident/change ID, evidenceRefs, audit event ID | Independent traceability |

Compute **request hashes/digests** over a **canonical representation** with unambiguous field delimiters, version, key ID, and parameters. Never hash a raw concatenated string without encoding and treat it as secure binding.

### 16.2. Approvals have a lifecycle

Approvals can **expire, be revoked, or become invalid** if scope, actors, or key state change. Before execution, recheck:

- Request content has not changed.
- Key version was not REVOKED/DESTROYED by another workflow.
- Approvers have not lost eligibility or changed roles per policy.
- Approval count remains sufficient and free of single-person duplicates.
- Data dependency/retention guards still hold.

When a guard changes, re-evaluate and re-approve if required by policy rather than acting on stale state.

## 17. Emergency privileges (break-glass) and SoD

SoD must never prevent the system from **halting an ongoing attack**. For instance, an exposed private signing key or a principal actively unwrapping DEKs without authorization needs immediate **emergency containment**.

The solution is **separating reversible blocking actions** from **irreversible destructive actions**.

| Emergency action | Reference approval level | Post-review |
|---|---|---|
| Revoke compromised session token/credential | Authorized responder, bounded scope | Immediate audit and incident review |
| Disable grant or Suspend key | Policy-governed break-glass, may skip two-person wait | Mandatory post-review and availability check |
| Revoke trust on compromised signing key | Incident authority coordinating with PKI/trust owner | Verify verifiers and client caches |
| Generate replacement key | Pre-approved operator/workflow for algorithm and scope | Audit and reconcile material/version |
| Delete/Destroy KEK/DEK | Never automated on a single alert | Dependency inventory, independent approval, provider confirmation |
| Restore permissions post-incident | Independent assessment; never auto-reactivate exposed material | Re-verify IAM/policies, evidence, and audits |

### 17.1. Break-glass policy must specify

- **Who can activate?** Strong identity, MFA, on-call/incident role.
- **When?** Incident ID, trigger, scope, severity.
- **What is allowed?** Only needed actions on exact key versions.
- **For how long?** Short TTL, JIT permissions auto-expire or are revoked.
- **Who monitors?** Auditor/SOC alerted; logs stored beyond responder edit reach.
- **Who reviews afterward?** Independent reviewer confirms purpose, actions, effectiveness, and residual risk.
- **Prohibitions?** Unilateral ExportKey, mass key destruction, deleting audits, bypassing retention.

### 17.2. Do not confuse "two people watching" with SoD enforcement

Two engineers sharing one super-admin login provide no independent attribution. Organizations need individual identities, separated permissions, audits, and technical blocks preventing solo execution without quorum.

## 18. SoD for service accounts, CI/CD, and automation

In Java/microservices stacks, many actions are executed by **pipelines and workload identities** rather than direct human clicks.

### 18.1. Easy-to-miss control bypass paths

- A CI token can **edit KMS policies**, deploy signers, and delete audit logs.
- A pipeline runs rotation and **self-approves outputs** with the same credential.
- A developer can modify **IaC policy** and merge straight into protected branches without code review.
- A workload holds **AssumeRole** to escalate from Encryptor to KeyAdmin.
- A Terraform/service principal holds **ScheduleDelete** across every key in an account.
- A test/staging principal holds access to a production KEK.

Enforce SoD across **every place privileges can originate**, including source control, CI/CD, secret stores, IaC, cloud IAM, KMS grants, and policy-management endpoints.

### 18.2. Recommended controls

| Control point | Design |
|---|---|
| **Source code / IaC** | Independent PR reviews; code owners for policy/crypto changes; protected branches |
| **Build pipeline** | Artifact provenance; separate build from production deploy approvals |
| **Production deployment** | JIT workload credentials; change/incident approvals for sensitive actions |
| **KMS resource creation** | Provisioner only Generates/Tags within scope; cannot Export/Delete |
| **IAM policy changes** | Policy-as-code tests, diff reviews, deny privilege escalation |
| **Crypto operations** | App workloads hold usage only; no admin permissions |
| **Audit** | Centralize logs to an independently administered system/team |
| **Environment segregation** | Separate production KEKs/private keys from test/staging; never share material |
| **Service account ownership** | Active human/team owner, rotation, and offboarding |

### 18.3. Self-escalation paths

Evaluate **effective permissions**: a user lacking direct Decrypt who can edit role policies and assume a role with Decrypt still breaches SoD. Audits must analyze **grant-creation rights, delegation rights, delegation chains, and session role combinations**.

## 19. Java 17: example checking conflicts and self-approval

The code below illustrates **policy decision logic** without touching real keys. It checks:

- Requester holds authority to request that action type.
- Approvers hold the `SECURITY_APPROVER` role.
- **No self-approval** by person ID, even across multiple accounts belonging to one human.
- Approvals bind to exact **request ID, key reference, change content (digest)**, and remain unexpired.
- **Destroy** requires **two independent approvers**, while ChangePolicy/Rotate require one approver in this illustrative model.
- **Emergency Suspend** allows an incident responder to initiate containment per policy, requiring post-review.

This code **does not accept roles, personId, or approvals from client-submitted JSON**; production must source them from authenticated identity providers/workflows.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class SeparationOfDutiesExample {

    enum Role {
        KEY_OWNER, KEY_OPERATOR, SECURITY_APPROVER,
        INCIDENT_RESPONDER, AUDITOR
    }

    enum Action {
        ROTATE, CHANGE_POLICY, DESTROY,
        EMERGENCY_SUSPEND
    }

    record Actor(
        String subjectId,
        String personId,
        Set<Role> roles
    ) {
        boolean has(Role role) {
            return roles != null && roles.contains(role);
        }
    }

    record ChangeRequest(
        String requestId,
        String keyRef,
        String changeDigest,
        Actor requester,
        Action action,
        Instant createdAt,
        String incidentId
    ) {}

    record Approval(
        String requestId,
        String keyRef,
        String changeDigest,
        Actor approver,
        Instant approvedAt
    ) {}

    record Decision(boolean allowed, String reason) {}

    private static boolean nonBlank(String value) {
        return value != null && !value.isBlank();
    }

    static Decision evaluate(
        ChangeRequest request,
        List<Approval> approvals,
        Instant now
    ) {
        if (request == null || request.requester() == null
                || request.action() == null
                || request.createdAt() == null
                || !nonBlank(request.requestId())
                || !nonBlank(request.keyRef())
                || !nonBlank(request.changeDigest())
                || !nonBlank(request.requester().personId())) {
            return new Decision(false, "Invalid request");
        }

        Actor requester = request.requester();

        // Emergency containment is a separately bounded permission.
        if (request.action() == Action.EMERGENCY_SUSPEND) {
            boolean ok = requester.has(Role.INCIDENT_RESPONDER)
                && nonBlank(request.incidentId());
            return new Decision(
                ok,
                ok ? "Emergency suspend: audit and review required"
                   : "Responder permission/incident missing"
            );
        }

        if (!requester.has(Role.KEY_OWNER)
                && !requester.has(Role.KEY_OPERATOR)) {
            return new Decision(false, "Requester not authorized");
        }

        int required = request.action() == Action.DESTROY ? 2 : 1;
        Set<String> independentApprovers = new HashSet<>();

        if (approvals != null) {
            for (Approval approval : approvals) {
                if (approval == null || approval.approver() == null
                        || approval.approvedAt() == null) {
                    continue;
                }

                Actor approver = approval.approver();
                if (!approver.has(Role.SECURITY_APPROVER)
                        || !nonBlank(approver.personId())) {
                    continue;
                }

                // Same human cannot self-approve, even via another login.
                if (approver.personId().equals(requester.personId())) {
                    continue;
                }

                // Exact request and approved content must match.
                if (!request.requestId().equals(approval.requestId())
                        || !request.keyRef().equals(approval.keyRef())
                        || !request.changeDigest()
                            .equals(approval.changeDigest())) {
                    continue;
                }

                // Example policy: approvals valid for at most two hours.
                Instant expiry = approval.approvedAt()
                    .plus(Duration.ofHours(2));
                if (approval.approvedAt().isBefore(request.createdAt())
                        || approval.approvedAt().isAfter(now)
                        || expiry.isBefore(now)) {
                    continue;
                }

                independentApprovers.add(approver.personId());
            }
        }

        if (independentApprovers.size() < required) {
            return new Decision(
                false, "Insufficient independent approvals"
            );
        }
        return new Decision(true, "Policy preconditions satisfied");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T02:00:00Z");

        Actor owner = new Actor(
            "account-owner-1", "person-001",
            Set.of(Role.KEY_OWNER)
        );
        Actor approver1 = new Actor(
            "account-reviewer-1", "person-002",
            Set.of(Role.SECURITY_APPROVER)
        );
        Actor approver2 = new Actor(
            "account-reviewer-2", "person-003",
            Set.of(Role.SECURITY_APPROVER)
        );

        ChangeRequest destroy = new ChangeRequest(
            "chg-1001",
            "kms/prod/payments-kek/v2",
            "sha256-of-canonical-approved-change",
            owner,
            Action.DESTROY,
            now.minus(Duration.ofMinutes(10)),
            null
        );

        Approval a1 = new Approval(
            destroy.requestId(), destroy.keyRef(),
            destroy.changeDigest(), approver1,
            now.minus(Duration.ofMinutes(5))
        );
        Approval a2 = new Approval(
            destroy.requestId(), destroy.keyRef(),
            destroy.changeDigest(), approver2,
            now.minus(Duration.ofMinutes(4))
        );

        Decision denied = evaluate(destroy, List.of(a1), now);
        Decision allowed = evaluate(
            destroy, List.of(a1, a2), now
        );

        if (denied.allowed() || !allowed.allowed()) {
            throw new IllegalStateException("SoD guard failed");
        }
        System.out.println("SoD decision guard OK");
    }
}
~~~

### 19.1. Boundaries and limitations of the example

This is only a **policy decision proposal**. *allowed* here means **certain SoD checks passed**, not immediate permission to delete a real key:

- Still must verify **runtime IAM**, owner, data classification, retention, legal holds, and backups.
- Approvals must be stored/retrieved from an **authenticated workflow**, bound to canonical payloads and tamper-protected.
- **Destroy** requires checking encrypted DEK/dependency graphs and recovery capability; two approvals never substitute for this.
- Requires **expected revision/CAS**, operation IDs, idempotency, provider readback, and auditing.
- Must stop an IAM admin from self-assigning `SECURITY_APPROVER` to bypass SoD.
- When one human holds multiple accounts, **personId** must come from a trusted identity directory, not caller input.
- Break-glass in the example **does not enforce** TTL, auditing, or post-review; production must add them.
- Never feed the example's output straight into KMS ScheduleDelete without a complete workflow.

### 19.2. Why "two approvers" is not enough

If both approvers sign an old request and an operator then swaps **keyRef** or expands the data scope slated for destruction, those approvals no longer apply. Approvers must bind to **exact request content and version**, and **guards must be rechecked at execution time**.

## 20. Auditing, policy-as-code, and detecting SoD conflicts

### 20.1. Audits must be independent of the executor

A key policy change event might look like:

~~~json
{
  "eventType": "KEY_POLICY_CHANGE",
  "operationId": "op-20261128-101",
  "keyRef": "kms/prod/payments-kek/v2",
  "requestedBy": "person-001",
  "approvedBy": ["person-002", "person-003"],
  "executedBy": "kms-lifecycle-workflow",
  "policyVersionBefore": 4,
  "policyVersionAfter": 5,
  "requestDigestRef": "approval-bound-change-digest",
  "reason": "Planned rotation",
  "providerResult": "CONFIRMED",
  "evidenceRefs": ["change-1001", "dependency-report-827"],
  "occurredAt": "2026-11-28T02:10:00Z"
}
~~~

This is an **illustrative schema**. Logs must trace **requester, approvers, executor, key version, policy diff, timestamp, provider outcome, and postconditions**, without storing plaintext DEKs/private keys, HMAC secrets, RNG seeds, or active bearer tokens.

### 20.2. Detecting role conflicts from IAM

An illustrative SQL query over normalized role assignments:

~~~sql
-- PostgreSQL-like example; role data must reflect
-- inherited/effective permissions before production use.
SELECT
    subject_id,
    COUNT(DISTINCT CASE
        WHEN role_name = 'KEY_POLICY_ADMIN'
        THEN role_name END) AS policy_admin_roles,
    COUNT(DISTINCT CASE
        WHEN role_name = 'PRIVILEGED_DECRYPTOR'
        THEN role_name END) AS decrypt_roles
FROM effective_role_assignment
WHERE environment = 'production'
GROUP BY subject_id
HAVING COUNT(DISTINCT CASE
           WHEN role_name = 'KEY_POLICY_ADMIN'
           THEN role_name END) > 0
   AND COUNT(DISTINCT CASE
           WHEN role_name = 'PRIVILEGED_DECRYPTOR'
           THEN role_name END) > 0;
~~~

**This query checks only one conflict pair at the subject level.** When one person holds multiple accounts, or with service identities, AssumeRole, delegated access, or grant-creation rights, analyze **person IDs, relationships, and privilege escalation paths** too.

### 20.3. Policy-as-code for SoD

A logical policy description might read (not direct config for any specific KMS):

~~~yaml
policy: cryptographic-key-separation-of-duties
version: 1
scope:
  environments: [production]
  keyCategories: [KEK, DEK, SIGNING, HMAC, RECOVERY]
conflictingRoles:
  - [KEY_POLICY_ADMIN, PRIVILEGED_DECRYPTOR]
  - [AUDIT_LOG_ADMIN, CRYPTO_OPERATOR]
  - [CA_ISSUER_ADMIN, TRUST_ROOT_ADMIN]
approvalRules:
  changeKeyPolicy:
    minimumIndependentApprovers: 1
    disallowRequesterApproval: true
  destroyKeyMaterial:
    minimumIndependentApprovers: 2
    requireDependencyClearance: true
    requireProviderDestructionEvidence: true
  emergencySuspend:
    allowAuthorizedResponder: true
    requireIncidentId: true
    requirePostIncidentReview: true
security:
  enforceEffectivePermissions: true
  requirePersonIdentity: true
  requireApprovalBoundToChangeDigest: true
  allowAutomaticPermanentDestroy: false
audit:
  separateAuditAdministration: true
  logSecretMaterial: false
~~~

**Warning:** a YAML file merely expresses intent; the system still needs **real enforcement** across IAM, workflows, KMS/HSM, source control, and applications. Never claim compliance simply because a policy file exists.

## 21. Testing SoD and control bypass paths

| Test scenario | Expected outcome |
|---|---|
| Developer requests GenerateKey within scope | Processed via workflow; does not auto-grant all key usage |
| Requester self-approves with the same account | Rejected |
| Requester uses a second account with same personId to approve | Rejected |
| Two valid approvers with distinct person IDs approve Destroy | Clears SoD step; **not yet sufficient for Destroy alone** |
| Approval bound to key v1 applied to v2 | Rejected |
| Request content altered post-approval | Approval invalidated |
| Approver loses role before execution | Re-evaluated per policy |
| Key operator holds ChangeKeyPolicy but not Decrypt | Cannot self-grant Decrypt |
| IAM admin attempts AssumeRole into Decryptor | Escalation path detected and blocked |
| App holding Encrypt only tries ScheduleDelete | Denied by KMS/IAM and audited |
| Signing service attempts to sign content lacking business approval | Denied by application workflow |
| Approver tries to alter audit evidence | Lacks permission; alert fires |
| HSM recovery requires quorum | Missing quorum blocks recovery |
| One person holds multiple recovery shares against policy | Finding raised and redistribution required |
| Service account lacks accountable owner | Finding raised; robots never serve as long-term owners |
| CI edits key policy and auto-merges | Blocked by branch protection/approval rules |
| Production KEK invoked from staging principal | Denied by policy |
| KEK rotated while encrypted DEKs remain in backups | Premature Destroy blocked |
| Signing key revoked while verifier still caches public key | Propagation flagged incomplete |
| Break-glass suspend by authorized responder | Blocks only permitted scope; audited and post-reviewed |
| Break-glass attempts ExportKey or out-of-policy Destroy | Rejected |
| Two workflows concurrently update key version | CAS/revision prevents stale operations |
| Provider API fails mid-workflow | Never marked COMPLETED without readback |
| Auditor runs review | Reads metadata only; zero plaintext secrets |
| Privilege holder changes | Old permissions revoked and role conflicts recertified |

Test **negative permissions**—proving that unauthorized actors **are genuinely denied** at IAM/KMS/HSM rather than just hiding a button in the UI.

## 22. Case study: invoicing platform using KMS and digital signatures

A Java platform stores invoices using **AES-GCM DEKs** wrapped under a **KMS KEK**. Approved invoices are signed with a **private signing key inside an HSM**. Three teams participate:

- **Payments team:** manages business rules, data, and requests.
- **Platform/Security:** operates KMS/HSM, IAM, and lifecycles.
- **Audit/Compliance:** reviews evidence and privilege changes.

### 22.1. Dangerous initial design

A single administrator could:

1. Create a new key.
2. Add Decrypt/Sign rights to their own account.
3. Read data and sign documents with those rights.
4. Edit verifier config to trust the new public key.
5. Delete audit events in the cloud account.
6. Destroy the old KEK without checking backups.

Even though AES-GCM, ECDSA, and the HSM operated soundly, **attack capability concentrated in one account**.

### 22.2. Redesigning with SoD

~~~mermaid
flowchart TD
    B["Business approver: approves transaction"] --> S["Signing workload: checks approval"]
    S --> H["HSM: Sign per key usage"]
    D["Data owner: retention policy"] --> R["Rotation request"]
    R --> A["Independent security approver"]
    A --> K["KMS operator: rotate/rewrap"]
    K --> V["Data owner checks restore + dependencies"]
    V --> X["Independent destruction approval"]
    IAM["IAM admin: least privilege"] --> K
    IAM --> S
    AUD["Separate audit: observes events"] --> L["KMS/HSM/workflow evidence"]
    H --> L
    K --> L
~~~

Specific changes:

- **Business approval** binds to invoice hash/content; the signer signs only after verifying approval.
- **Key operator** holds no production data Decrypt rights unless strictly justified.
- **Key-policy changes** are reviewed by an approver distinct from the requester.
- **KEK rotation** includes owner, migration, and encrypted DEK/backup checks.
- **Public trust/JWKS** distributes via an independently approved pipeline.
- **Audit logs** ship to an independent privilege domain, non-deletable by operators.
- **Break-glass** handles urgent blocking only, with TTL, auditing, and post-review.

### 22.3. When the signer account is compromised

1. Incident responder uses temporary access to **isolate the signer and block Sign**.
2. Security and key owner determine whether the private key exported and what the signer signed.
3. Generate a new signing key inside the HSM and approve activation.
4. PKI/trust owner updates verifiers, JWKS/caches, and revocation policy.
5. Data/application owners inspect affected invoices rather than blindly trusting valid signatures.
6. Auditor confirms the old signer path is blocked, audits are intact, and remaining exceptions have owners.

**Lesson:** SoD does not replace incident response; it limits damage from one compromised account and ensures permission/trust changes have independent oversight.

## 23. Tracking SoD effectiveness with operational metrics

| Metric | How measured | Purpose |
|---|---|---|
| **Open SoD conflicts** | Count of active privilege conflicts | Identify unresolved exposure |
| **High-risk toxic combinations** | Pairs like PolicyAdmin+Decryptor, Destroy+Approver | Prioritize abuse-path remediation |
| **Self-approval attempts** | Requests rejected because requester=approver | Spot misuse or broken workflows |
| **Effective-permissions coverage** | Evaluated principals / total principals in scope | Avoid false clean reports from missed IAM |
| **Privileged access duration** | Lifetime of JIT/break-glass privileges | Shrink standing elevated privileges |
| **Unreviewed break-glass uses** | Emergency events lacking post-review | Detect governance gaps |
| **Independent approval validity** | % approvals matching actor, scope, digest, TTL | Maker-checker quality |
| **Audit integrity coverage** | % KMS/HSM events shipped to independent audit | Reduce concealment risk |
| **Owner attestation freshness** | Active key owners attested on schedule | Prevent unowned keys |
| **Destruction dependency clearance** | % destructive requests backed by backup/DEK checks | Reduce data-loss risk |
| **Negative IAM test pass rate** | % unauthorized actions genuinely denied | Verify real enforcement |

**Do not optimize solely for approval count.** Fast approvals where requester and approver are the same human violate SoD. A strict policy riddled with **IAM backdoors** fails equally.

### 23.1. Periodic recertification

When employees leave, change teams, services retire, or roles change, review **group memberships, service principals, HSM operator roles, recovery custodians, emergency accounts, and policy exceptions**.

SoD is a **continuous** control, not a one-time RACI chart left untouched for years.

## 24. Exceptions in small organizations and collusion risks

A small organization may lack enough staff to split every role. That must never justify pretending "two accounts equal two independent people."

**Compensating controls** can include:

- Using **managed KMS/HSM** with key origin, non-exportability, and independent auditing.
- Periodic reviews **by someone outside the operational workflow** rather than self-checks.
- Enforcing **JIT privileges**, MFA, and recorded administrative sessions.
- Automating **policy-as-code negative tests** and privilege-escalation alerts.
- Isolating the **audit sink** in an account/system administered by another party.
- Protecting **destructive actions** with business/data owner sign-off outside ops.
- Tracking **time-bound risk exceptions** with owners, expiration, and remediation plans.

However, **compensating controls do not turn one person into two independent actors**. Explicitly document **residual risk and who accepts it**, never claiming full equivalence where deliberate fraud isn't prevented.

### 24.1. Guarding against collusion

Two colluding people can still approve fraudulent actions. Additional mitigations include **larger quorums, approver rotation, independent auditing, rate/volume limits, anomaly alerts, HSM non-exportability**, and tamper-resistant evidence. No fixed approver count guarantees zero collusion.

## 25. Self-check questions

**Q1. What problem does separation of duties solve?**

**Answer:** It stops a single actor from holding enough permissions to execute an entire sensitive chain without independent oversight—such as altering key policy, decrypting data, and deleting audits.

**Q2. Is SoD the same as least privilege?**

**Answer:** No. Least privilege limits how much access each actor holds; SoD separates duties that no single actor should control together. The two principles complement each other.

**Q3. How do dual control and split knowledge differ?**

**Answer:** Dual control requires multiple actors to participate in or approve an operation; split knowledge divides a secret or information so no one holds the whole. An approval quorum does not automatically constitute secret sharing.

**Q4. Why shouldn't KeyPolicyAdmin and Decryptor belong to the same principal?**

**Answer:** That actor could self-grant decryption and read data without purpose oversight. Separate policy control from data-plane usage or apply explicit compensating controls.

**Q5. Do two distinct accounts belonging to one person satisfy dual control?**

**Answer:** No, if policy requires two independent humans. Workflows must verify real human identities and block self-approval via secondary accounts.

**Q6. Why do signing keys inside an HSM still require business approval?**

**Answer:** An HSM validly signs whatever payload an authorized principal submits. A mathematically valid signature does not prove business approval of the content.

**Q7. Must a KMS operator also be the key owner?**

**Answer:** No. Operators run technical operations; owners are accountable for purpose, cryptoperiod, data scope, and lifecycle decisions.

**Q8. Why is having two people click DeleteKey insufficient for safety?**

**Answer:** Evidence that encrypted DEKs/backups/retention were handled and provider confirmation of destruction are also required. Two approvals never replace dependency checks.

**Q9. Should teams wait for two approvers before blocking an actively abused key?**

**Answer:** Not necessarily. Break-glass can let an incident responder block immediately under narrow scope, backed by auditing and post-review.

**Q10. How do static SoD and dynamic SoD differ?**

**Answer:** Static SoD bars one actor from holding conflicting roles simultaneously; dynamic SoD bars one actor from executing conflicting functions within a specific operation or session.

**Q11. Are owner tags in KMS enough to replace RACI and IAM enforcement?**

**Answer:** No. Tags are metadata needing verification, while RACI defines accountability and IAM/KMS enforce actual permissions.

**Q12. If someone can edit IAM and self-assign Decrypt, is there an SoD conflict?**

**Answer:** Yes. Evaluate effective permissions and self-escalation paths, not just current direct Decrypt grants.

**Q13. Why shouldn't auditors manage and delete the logs they inspect?**

**Answer:** It destroys independence and enables hiding incidents. Audits require separate permission boundaries and tamper/deletion protection.

**Q14. Does 3-of-5 split knowledge automatically prevent secret exposure?**

**Answer:** Not absolutely. It also depends on how shares are stored/distributed, the reconstruction environment, whether one person holds multiple shares, and collusion risk.

**Q15. Does SoD fix AES-GCM nonce reuse?**

**Answer:** Not directly. Nonce uniqueness per DEK must be enforced; SoD supports governance over implementation, reviews, and incident handling when flaws appear.

## 26. Checklist for applying SoD to a key management system

Before concluding a key management architecture has adequate SoD, verify:

- **Asset scope:** Are DEKs, KEKs, HMAC/PSKs, signing keys, CA keys, recovery keys, and key versions inventoried?
- **Ownership:** Are accountable key owners, data owners, custodians, consumers, and auditors identified?
- **RACI:** Are requesters, approvers, executors, and verifiers assigned for each lifecycle phase?
- **Static SoD:** Are conflicting role pairs blocked (ChangePolicy+Decrypt, ChangeAudit+CryptoOperations, ApproveDestroy+Destroy)?
- **Dynamic SoD:** Are requesters prevented from self-approving the same operation, even across multiple accounts?
- **Effective permissions:** Are inherited permissions, grants, role assumptions, and self-escalation evaluated?
- **Dual control:** Do high-risk actions require appropriate approvals/quorums bound to key ID/version and payload?
- **Split knowledge:** If recovery shares exist, are they independently protected with right thresholds, recovery procedures, and drills?
- **Generate/provision:** Are algorithms, entropy/CSPRNG, export policy, owner, and Activate approvals checked?
- **KMS/HSM:** Are key admins separated from crypto users, with providers enforcing restrictions and audits?
- **Envelope encryption:** Are KEK/DEK usage, IAM, tenant authorization, nonce uniqueness, and backups governed?
- **Signing:** Are business approval, private-key Sign, PKI/trust distribution, and independent verifiers separated?
- **Rotation:** Are fresh keys, consumer cutovers, encrypted DEK rewraps, and data re-encryption handled as needed?
- **Revocation/destruction:** Are emergency containment, dependency clearance, independent approval, and provider readback in place?
- **Automation:** Are CI/CD, IaC, service accounts, and staging blocked from self-granting production access?
- **Break-glass:** Are strong identities, JIT/TTL, tight scope, auditing, and post-review enforced?
- **Audit:** Are logs independent, tamper-resistant, and recording actor/approver/key ID/version/evidence without secrets?
- **Verification:** Are negative IAM tests, maker-checker tests, cache/trust checks, restore drills, and race conditions tested?
- **Exceptions:** Do any partial separations carry an owner, expiration, compensating controls, and documented residual risk?

**Key takeaway:** **Separation of duties** does not replace AES, RSA, digital signatures, or KMS/HSM features. It is the **accountability and permission control structure** ensuring no single party can unilaterally create, approve, misuse, revoke, or destroy critical keys without independent guardrails. Combined with **least privilege, dual control, split knowledge where fitting, IAM/RBAC/ABAC, key lifecycle governance, DEKs/KEKs, envelope encryption, PKI, auditing, and emergency break-glass**, SoD reduces both abuse and error across the entire key lifecycle.
