# Operator responsibility: responsibilities of operators in cryptographic key management

> **Chapter:** Roles and responsibilities  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

In a secure system, choosing AES-GCM, RSA-PSS, Ed25519, KMS, or HSM solves only **part** of the problem. Keys can still be misused, become unrecoverable, or leak if an operator grants overly broad permissions, skips approvals, deletes keys with active dependent data, re-enables compromised keys, or accidentally logs secrets.

**Operator responsibility** is the set of duties held by an individual, team, or workload assigned to **execute and monitor key operations** under approved policy. Those duties include verifying preconditions before changes, executing tasks within proper authority and scope, maintaining cryptographic service continuity, recording evidence, detecting drift, coordinating incident response, and handing over verifiable state.

An operator is not the **data owner**, the **risk approver**, or the holder of **all secret keys**. A secure system requires clear permission and accountability boundaries across roles; exact divisions depend on organizational size, governance model, and KMS/HSM capabilities.

This lesson falls under **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**: managing the key lifecycle from **generation → provisioning → storage → usage → rotation → revocation → destruction**, tied to symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

After this lesson, you will be able to:

- Identify **what an operator is responsible for doing, what they cannot decide unilaterally**, and which roles they coordinate with.
- Apply **least privilege, separation of duties, dual control, four-eyes, break-glass**, and temporary privilege management.
- Author operational runbooks for **DEKs/KEKs, private signing keys, HMAC keys, KEM keys**, permission policies, and key lifecycles.
- Explain duties around checking **key inventory, cryptoperiods, key versions, data dependencies, and recoverability** prior to rotation or destruction.
- Design auditing and monitoring that prove **who did what, on which key, under which approval, and with what actual outcome**.
- Classify actions during incidents involving **key material exposure, Sign/Decrypt abuse, IAM misconfigurations, nonce reuse, or KMS outages**.
- Read a Java 17 example demonstrating precondition and approval checks for a key change, and understand why demos **do not replace** production authorization/KMS mechanisms.

## 1. Who is an operator in a key management system?

A **key operator** is an authorized principal **performing operational actions** within a defined scope. This may be an engineer in platform/security operations, an HSM operator, an on-call responder, or an automated **pipeline/workload identity** running scheduled rotations.

Examples of operator tasks:

- Confirming a KMS key object is ready and its policy has not drifted from standards.
- Executing an approved rotation and verifying the actual key ID on newly written records.
- Applying or revoking grants per valid change tickets.
- Reconciling key inventory against KMS/HSM and flagging keys missing owners or past cryptoperiods.
- Running restore drills and verifying legacy data remains decryptable.
- During incidents, executing containment actions from a runbook and handing evidence to the incident commander.

Actions **not automatically within an operator's authority**:

- Unilaterally deciding which keys should be destroyed regardless of owners and retention.
- Self-approving private key export or bypassing two-person controls.
- Using operational privileges to read customer plaintext or sign business payloads on behalf of authorized approvers.
- Altering audit logs to "clear alerts" or adjusting key creation timestamps for reporting.
- Declaring a system compliant with a security standard solely because the KMS console shows a key as `Enabled`.

**One individual may hold multiple roles in a small organization**, yet tasks requiring **independent checks** and actions barred from self-approval must be explicitly defined. Job titles alone never suffice as proof of authorization.

### 1.1. Responsibility, authority, and accountability differ

| Concept | Primary question | Example |
|---|---|---|
| **Responsibility** | Who executes and verifies the operational step? | Operator applies grants, runs canaries, monitors errors |
| **Authority** | Who is authorized to make decisions or grant permissions? | Security approver authorizes activating a private signing key |
| **Accountability** | Who holds final accountability for policy and outcomes? | Key owner owns purpose, cryptoperiod, and risk |
| **Evidence** | How do we verify execution succeeded properly? | Approval ID, audit event, key ID, test decrypt/verify, epoch |

An operator may be responsible for **executing a plan**, while ultimate accountability for **key purpose and acceptable risk** usually belongs to the key owner or designated governance authority.

## 2. Role map: who must an operator coordinate with?

| Role | Common responsibilities | Critical boundary |
|---|---|---|
| **Key owner / system owner** | Defines purpose, dependent data, retention, risk tolerance, usage deadlines | Does not necessarily get to export private keys |
| **Security approver / policy owner** | Approves algorithms, key usage policies, sensitive permissions, and exceptions | Does not automatically grant key usage rights |
| **Key custodian / HSM custodian** | Holds/recovers key components per procedure, dual control when applied | Cannot self-approve business transactions |
| **Key operator / platform operations** | Executes runbooks, configures settings, runs cutover, monitors, controlled rollback | Cannot self-approve high-risk tasks |
| **Application owner / data owner** | Classifies data, verifies object authorization, performs business testing | Cannot use another tenant's keys |
| **Crypto service / workload identity** | Calls Encrypt/Decrypt, Sign, Wrap/Unwrap under explicit permissions | Cannot modify or destroy keys by default |
| **Auditor / compliance reviewer** | Reviews metadata, approvals, key access, remediation history | Needs no raw secrets or Decrypt/Sign to audit |
| **Incident commander / security responder** | Determines response scope and sequence during incidents | Must coordinate with owner before irreversible destructive steps |

Role names vary across companies. Many HSMs separate **Security Officer, Crypto Officer, and User**; cloud KMS offerings use IAM/resource policies and service roles. What matters is that **actual effective permissions** align with duties rather than just having neat account labels.

### 2.1. Illustrative RACI for selected operations

In the table below:

- **R (Responsible):** executes the work.
- **A (Accountable):** holds accountability for outcomes and approves direction.
- **C (Consulted):** provides input.
- **I (Informed):** receives updates.

| Activity | Key owner | Security approver | Operator | App/data owner | Auditor |
|---|---|---|---|---|---|
| Define purpose/cryptoperiod | **A** | C | C | **R** | I |
| Review key policy and algorithms | C | **A/R** | C | C | I |
| Generate approved key | A | C | **R** | I | I |
| Activate/cut over key version | **A** | C | **R** | C | I |
| Test historical Decrypt/Verify | A | I | R | **R** | I |
| Scheduled rotation | **A** | C | **R** | C | I |
| Destroy key material post-retention | **A** | C | **R** | C | I |
| Audit and evidence review | C | A | C | C | **R** |
| Handle key compromise | A within scope | **R** | **R** containment | C/R recovery | I |

This table is an **organizational example only**; each activity should have **one clear A**. During severe incidents, an incident commander may hold overarching coordination authority under incident procedures rather than locking every decision behind "key owner decides everything."

### 2.2. Are operator and key custodian the same?

Not by default. A **custodian** may hold key shares, recover material inside an HSM, or participate in M-of-N ceremonies. An **operator** may manage alias routing, check states, run rotation jobs, and watch telemetry while **never seeing a raw key**.

Good designs allow most routine operations to rely solely on **key handles, key IDs, states, and policy versions**, avoiding secret material export. The more sensitive a custodian's privileges, the stricter the procedures and independent oversight required.

## 3. Foundations of duty: least privilege and separation of duties

**Least privilege**: grant only the permissions required for the task, scoped to exact key IDs, exact operations, and needed duration.

**Separation of duties (SoD)**: divide steps that create conflicts of interest or concentrated power—for example, **request → approve → execute → audit**.

**Dual control/four-eyes**: dangerous operations require **independent participation/approval** by at least two distinct people or principals per policy. This is an organizational or technical control; an "approval" granted by the same actor to themselves fails independence.

### 3.1. Least-privilege matrix by operation category

| Operation category | What operators may typically need | Should be separated/denied by default |
|---|---|---|
| **Key metadata** | Describe/List keys, read key usage, policy version, and state | Reading raw private keys/KEKs/DEKs |
| **Key creation** | Invoke KeyGen within an approved plan | Creating keys outside approved policies/algorithm allowlists |
| **IAM/grants** | Apply approved, policy-validated grants | Self-granting admin Export/Decrypt across all keys |
| **Lifecycle** | Activate/retire/rotate per runbook | Immediately destroying keys that still have dependent data |
| **Runtime usage** | Test using synthetic test data and permitted key IDs | Decrypting customer data without object authorization |
| **Signing operations** | Inspect Sign service, audits, public key trust | Arbitrarily signing invoices/payment orders |
| **Audit/logs** | Read operational telemetry | Modifying/deleting evidence or logging secrets to debug |
| **Emergency actions** | Containment under break-glass/incident authorization | Retaining emergency privileges indefinitely |

### 3.2. Role-based and attribute-based controls

- **RBAC:** binds permissions to roles such as `kms-key-operator`, `signing-service`, or `key-auditor`.
- **ABAC:** conditions access on attributes like environment, tenant, project, purpose, key tags, data class, and request state.
- **Resource/key policies:** constrain access directly on **a key object** using provider-supported conditions.
- **Application authorization:** checks whether the caller is permitted on the specific **invoice, user account, or object**.

Operators must understand **effective permissions** across all of these layers. Never look at a single IAM file and assume every key path is locked down; legacy grants, secondary service accounts, admin groups, or direct KMS paths may exist.

### 3.3. Non-exportable does not mean impossible to abuse

An HSM can keep a private signing key non-exportable. Yet if a compromised workload holds `Sign` permission for **arbitrary digests**, an attacker can still produce valid signatures without ever extracting the raw private key.

Similarly, a principal holding `Decrypt`, `UnwrapKey`, or `Decapsulate` can be abused as a **decryption oracle**. Operators must constrain permissions by **action, key ID, and business context**, while monitoring anomalous usage.

## 4. Four principles operators must uphold

### 4.1. Never arbitrarily export or handle raw key material

Default rule: **operators work with key references**, never raw AES DEKs, HMAC keys, KEKs, KEM private keys, or private signing keys.

When procedures require importing, backing up, or restoring key material, use **wrapping/secure transport, HSM ceremonies, dual control, or threshold procedures**. Never copy raw keys through clipboards, emails, tickets, chat, or terminal logs.

### 4.2. Every change requires clear identity and approval

Before running a policy-altering command, the operator must verify:

- Who requested it and **who approved it**?
- Which key ID/ARN/handle, in which account/project/region/tenant?
- Which operation, algorithm, key purpose, and **current state**?
- Does the change apply to new keys or historical data/signatures?
- Is there a **safe recovery plan** if something fails?
- Where will execution evidence be stored?

Never treat a generic ticket saying "allow KMS operations" as blanket permanent authorization across all keys.

### 4.3. Verify before, verify after

Never mark work complete solely because an API returns HTTP 200. After changing an alias or key policy, operators must verify **real usage paths**: do new records carry the right key version; can consumers Verify signatures; does legacy Decrypt still work; are any unexpected Denied errors appearing?

### 4.4. Every operation must be traceable

Minimum audit fields include **actor/workload identity, key ID/version, action, timestamp, approval ID, policy version, request/correlation ID, before/after states, and outcome**. Never place key material or customer plaintext in logs.

An unlogged action might succeed technically yet **fail to provide safe operational evidence** under policy.

## 5. Responsibilities during key generation, import, and registration

### 5.1. Key generation (KeyGen)

Before creating a key, the operator verifies:

1. **Purpose**: data encryption, DEK wrapping, digital signing, HMAC, KEM, key agreement, or another specific purpose.
2. **Algorithm and parameter set**: AES-256, RSA-PSS, Ed25519, X25519, ML-KEM-768, etc., matching design.
3. **Randomness source**: KeyGen uses an approved CSPRNG/HSM source; never seed from time or PID.
4. **Exportability**: must the key be non-exportable; does the HSM/keystore enforce this at creation time?
5. **Cryptoperiod**: activation time, stop-new-use date, legacy Decrypt/Verify window, and retention deadline.
6. **Owner and inventory**: key ID/version, environment, tenant, source/provenance, createdAt, and policy ID.

In HSMs, many attributes **cannot be changed after KeyGen**. If a key is created with the wrong key type, do not try to "fix" it via application labels; evaluate **creating a new compliant key**.

### 5.2. Import/BYOK: import time differs from generation time

A key imported from a legacy HSM into a new KMS does not become **newly generated key material**. Operators must record separately:

```text
keyObjectCreatedAt  = timestamp when target resource was created
materialGeneratedAt = original KeyGen timestamp, if evidenced
materialImportedAt  = timestamp of import into current provider
origin              = IMPORTED
sourceSystem        = legacy-hsm / verified source
```

If `materialGeneratedAt` is unknown, record **UNKNOWN** rather than using the import date to evaluate key age. Operators must also check **expiration of imported material, restore permissions, key wrapping origins, and prevention of lingering raw key copies**.

### 5.3. Inventory registration is not activation

A key object created and registered in inventory may remain in **PRE_ACTIVE** state. The operator must finish preflight, approvals, and runtime permission checks before the key participates in production operations.

Core fields to track:

| Group | Useful metadata |
|---|---|
| **Identity** | Provider key ID/handle, logical name, material version where available |
| **Ownership** | Owner service/team, environment, tenant/project |
| **Cryptography** | Key type, algorithm, parameter set, allowed operations |
| **Provenance** | Generated/imported/restored, time source, event ID |
| **Lifecycle** | Pre-active, active, retired/disabled, compromised, pending deletion |
| **Dependencies** | Dependent data/DEKs/signatures/certificates |
| **Governance** | Policy version, approval ID, audit correlation, backup/retention |

**Never use createdAt as a key ID**; multiple keys may be created at the same timestamp, and providers may rotate material beneath a single logical key object.

## 6. Responsibilities during key activation and usage authorization

**Activate** brings a key into scope as **permitted to perform a cryptographic action per policy**. It differs from `Create`, `Import`, `Enable`, and `Publish public key`.

Operators must distinguish:

- **Provider state:** does KMS/HSM currently accept operations on the key object?
- **Application lifecycle state:** may the application select this key for **new operations**?
- **Key usage policy:** which principals may use the key, for which purpose/tenant/object, and until when?
- **Trust readiness:** have verifiers/recipients received the new public key/certificate from a trusted source?

### 6.1. Pre-activation preflight

| Criterion | Required evidence |
|---|---|
| Correct key spec/algorithm | KMS/HSM DescribeKey/metadata or equivalent check |
| Correct owner, purpose, environment | Registry record + approval |
| Least-privilege key policy/IAM | Effective-permission review, negative tests |
| Encrypt/Decrypt or Sign/Verify functionality | Integration test with test data |
| KMS quota, latency, and monitoring | KMS/HSM API dashboards/tests |
| Public key/certificate trust (if applicable) | Verifier readiness or rollout plan |
| Legacy record compatibility | Decrypt/Verify test against old keys |
| Rollback and post-cutover data | Plan retaining exact key IDs/versions on outputs |

### 6.2. Enabled state alone is insufficient

If a KMS key is `Enabled` while the registry lists `PRE_ACTIVE`, a workload holding direct IAM `Encrypt` access can still use the key **if KMS does not enforce application flags**. Operators must never treat application state flags as blocking all call paths.

### 6.3. When activating a digital signing key

When activating a private key for `Sign`, the operator must verify:

- The new public key/certificate or JWKS has been **published via a trusted source**.
- Verifiers know the **issuer → key ID/algorithm** mapping and verification rules.
- The signer signs **only approved purposes/content**, never arbitrary digests from untrusted clients.
- The old key remains available for **historical Verify** for an appropriate duration, unless compromise forces urgent revocation.

**A mathematically valid signature does not guarantee the transaction was approved or the issuer is trusted.**

## 7. Responsibilities operating DEK/KEK and envelope encryption

**Envelope encryption** uses a **DEK (data-encryption key)** to encrypt data and a **KEK (key-encryption key)** to wrap/protect the DEK. This provides crucial separation: an operator administering the KEK does not automatically hold permission to **read the contents** of every record wrapped under that KEK.

```mermaid
flowchart TD
    OWNER["Data/Key owner: purpose, retention, policy"] --> PLAN["Approved change plan"]
    SEC["Security approver"] --> PLAN
    PLAN --> OP["Operator: verify, deploy, observe"]
    OP --> KMS["KMS/HSM: protect KEK / grants"]
    WRITER["Authorized encryption workload"] --> DEK["Generate/receive DEK"]
    KMS --> WRAP["Wrap DEK"]
    DEK --> WRAP
    DEK --> ENC["AES-GCM Encrypt with valid nonce"]
    DATA["Plaintext per object authorization"] --> ENC
    ENC --> RECORD["Data ciphertext + tag + nonce"]
    WRAP --> WDEK["Wrapped DEK + KEK ID"]
    RECORD --> STORE["Encrypted object"]
    WDEK --> STORE
    OP --> AUDIT["Audit: key ID, policy, cutover, usage"]
```

### 7.1. Operator permission boundaries for DEKs

For per-object DEKs:

- Operators govern **key issuance rules, algorithms, nonce budgets, lifecycle, and monitoring**, without needing to see raw DEKs.
- Encryption workloads may hold raw plaintext DEKs briefly in memory when required by APIs, avoiding logs/dumps or unintended channels.
- Record metadata must retain **key ID/version, wrapped DEK, nonce, tag, and required AAD** for future decryption.
- Independent encryptions under the same DEK must obey AEAD nonce constraints; under AES-GCM, **never reuse a `(key, nonce)` pair**.
- When multiple writer nodes share a DEK, **total encryptions across all nodes** must stay within the accepted safety budget.

Operators must never resolve nonce reuse by **rotating the KEK while keeping the affected DEK** and declaring safety. The flaw lies in the ciphertext's DEK/nonce pair; generating a fresh DEK and re-encrypting data may be needed under incident procedures.

### 7.2. Permission boundaries for KEKs

A KEK may protect thousands or millions of DEKs, making exposure or `Unwrap/Decrypt` abuse devastating. Operators must:

- Scope **key ID, principal, operation, and tenant/environment** on KMS APIs.
- Separate **key administrators** from **data readers/decryptors** when required by governance.
- Validate **encryption context/AAD** and tenant mappings in trusted layers rather than blindly accepting caller-supplied context.
- Monitor spikes in `Decrypt`, `UnwrapKey`, and `GenerateDataKey` per principal and scope.
- Maintain a **rewrap** plan during KEK rotation and preserve historical data readability.

### 7.3. Rewrap, re-encrypt, and rotate are distinct operations

| Operation | What changes? | What does not change automatically? |
|---|---|---|
| **Rotate KEK** | Material/version used for new wraps | Previously wrapped DEKs and data ciphertexts |
| **Rewrap DEK** | Wrapped DEK and KEK metadata | Raw DEK and data ciphertext may stay identical |
| **Rotate DEK + re-encrypt** | DEK, data ciphertext, nonce/tag, key metadata | Underlying verified business values remain unchanged |
| **Switch key alias** | Key selection routing for new requests | Existing records are not re-encrypted automatically |

Operators must confirm the **actual change objective** from owner/security plans, rather than equating "rotation complete" with updating an alias pointer.

## 8. Responsibilities during rotation and key version cutover

**Rotation** introduces new key material/versions into active use while phasing out old keys by purpose. Across distributed systems, this is a **distributed operation**, not a single API call.

### 8.1. Prepare → Publish → Cutover → Observe pattern

```mermaid
sequenceDiagram
    participant O as Key owner / Security
    participant P as Operator
    participant K as KMS/HSM
    participant R as Key registry/alias
    participant A as Application workers
    O->>P: Approved rotation plan + expected key version
    P->>K: Create/validate new key per plan
    K-->>P: Key ID + metadata, no raw key needed
    P->>R: Register key v2 PRE_ACTIVE
    P->>A: Prepare consumers, verify trust/format
    A-->>P: Readiness + canary test
    P->>R: Conditional cutover (expected epoch)
    R-->>A: Active key v2 for new operations
    A-->>P: Evidence: outputs show key ID v2
    P-->>O: Status and error report
    Note over P,A: v1 may remain enabled for historical Decrypt/Verify
```

**Before cutover**, operators verify:

1. Does the new key have the right algorithm, parameter set, purpose, and provider key usage?
2. Does the runtime role hold permission for the new key without excess scope?
3. Are signer or recipient public keys/JWKS/certificates trusted by consumers?
4. Do record formats capture **key ID/version in outputs** to distinguish old vs. new data/signatures?
5. Have **legacy Decrypt/Verify** and **new-key round-trip** tests passed?
6. Have KMS quotas, regional availability, alias/cache propagation, and alarms been verified?
7. Are approval, expected epoch, and safe rollback criteria established?

### 8.2. Cutover and multi-node consistency

Across multi-writer clusters, updating an alias or registry does not mean every node has switched to the new key. Operators must monitor **actual key IDs on newly produced ciphertexts/signatures**, not merely a `currentKey=v2` flag.

If policy requires all new usage to move to v2 at epoch 45, writers still on epoch 44 may need to **pause new writes** or operate within an **approved overlap window**. Never assume every node observes state changes instantaneously.

### 8.3. Bounded rollback

Suppose v2 causes decryption errors on newly written records. Rolling new usage back to v1 may be acceptable **if v1 remains secure and within its permitted cryptoperiod**. However:

- Records already encrypted under v2 still need key v2 to read; never overwrite metadata to claim v1.
- If v2 suffered compromise or severe nonce reuse, treat it as a cryptographic incident rather than merely shifting traffic.
- If **v1 was compromised**, never re-enable Sign/Encrypt under v1 merely to preserve compatibility.
- Operators cannot unilaterally "legitimize" a policy-violating rollback through an unapproved change.

## 9. Retiring, revoking, disabling, and destroying: critical duties

The actions **retire, revoke, disable, and destroy** carry distinct effects and must be kept separate:

| Action | Operational meaning | Risks to evaluate |
|---|---|---|
| **Retire for new use** | Stop creating new ciphertexts/signatures/MACs with the key | Old data may still require Decrypt/Verify |
| **Revoke grants/permissions** | Stop a principal from using the key | Key still exists; if raw bytes leaked, revoking access does not recall copies |
| **Disable key object** | Provider blocks some or all operations | May block **historical Decrypt/Unwrap as well** |
| **Revoke certificate/trust** | Verifiers cease trusting per policy | Can affect historical certificates/signatures depending on context |
| **Schedule deletion** | Queue key destruction per provider mechanism | If dependencies are unresolved, causes permanent loss |
| **Destroy key material** | Destroy key material per procedure | Dependent ciphertexts become unreadable without alternate keys/paths |

**Stopping new data creation does not automatically mean stopping decryption of old data.** A key retired from Encrypt may remain needed for Decrypt until migration/retention finishes. A public verification key may remain needed to Verify historical signatures even after its private signing key stops signing.

### 9.1. What must an operator prove before destruction?

Destruction checklist:

- Key ID/version, material type, and **owner** are confirmed.
- Approvals for this **hard/irreversible** action are present with proper separation of duties.
- Dependent **ciphertexts, wrapped DEKs, KEM encapsulations, signatures, and backups** have been checked.
- Evidence of migration/rewrap/re-encrypt or completed legal retention exists.
- Restore/decrypt/verify tests via the new path pass for retained data.
- DR sites, replicas, HSM backups, imported material copies, and key escrow have been accounted for.
- Audit/change ticket exists and provider deletion semantics are verified.

A successful key-deletion API call **does not prove every copy on older machines is gone**. Conversely, a key merely disabled in a provider **does not mean its material has been destroyed**.

### 9.2. If a key is compromised

When a private key, DEK, KEK, or HMAC secret is exposed, operators **must never re-enable the key** after resetting workload credentials. Coordinate with security/owners to:

1. Halt new use and revoke compromised permissions.
2. Assess exposed data, records, signatures, tokens, and material copies.
3. Generate new keys/trust and migrate/re-encrypt per risk.
4. Evaluate revoking tokens/certificates or remediating read/forged data.
5. Preserve investigative evidence and destroy only under approved procedures.

**No API can un-copy plaintext already exfiltrated or private key bytes already leaked.**

## 10. Backup, escrow, restore, and disaster recovery

A core operational duty is balancing two opposing risks:

- **Key exposure** from excessive copies, broad storage permissions, or weak backup protection.
- **Permanent data loss** from being unable to recover keys protecting records still within retention.

### 10.1. Backing up the right artifacts

In KMS/HSM systems, backups may cover **metadata/policies, key hierarchies, wrapped DEKs, key handles, or protected key material copies** per provider capabilities. Not every non-exportable key can be exported as a portable backup file; recoverability depends on generation origin, key type, policy, and service design.

Operators must clearly understand:

- Which keys have **provider-managed backups** and their cross-region/restore constraints.
- Which keys are **imported key material** requiring approved external origin/escrow.
- Which **KEK** and version metadata wrapped DEKs require to unwrap.
- Whether a DR region restore uses identical material or creates a new key object, requiring key ID mapping.
- Whether **retired** key versions remain needed to open older backups.

### 10.2. Dual control and M-of-N

For critical key recovery rituals, organizations may employ **M-of-N key shares / threshold controls**: requiring at least \(M\) out of \(N\) custodians holding distinct shares under a properly designed scheme.

**Do not conflate**:

- **Two-person approval:** two people approve a request.
- **Dual control:** technical execution requires independent participation.
- **M-of-N secret sharing:** mathematically splitting material/recovery capability into shares with a threshold.

Two people sharing **one common HSM root password** do not constitute M-of-N and fail to prevent a single person from copying that password.

### 10.3. Restore tests must verify end-to-end

A restore test merely reporting "KMS key object exists" is inadequate. Tests should verify:

1. The key is available with the exact algorithm, ID/version, and purpose.
2. A test record containing **wrapped DEK + ciphertext + nonce/tag/AAD** from backup decrypts properly.
3. Legacy data/signatures process per policy without opening overly broad admin rights.
4. DR IAM and workload identities match narrow scope rather than letting every service Unwrap.
5. Audits log the restore and test key usage without recording raw secrets.
6. The drill does not corrupt production data or reset nonce/counter state upon snapshot restore.

### 10.4. Snapshots and random number generators

Cloning VMs/containers carrying RNG/nonce counter state **can** replay identical sequences or repeat counters in certain designs. Operators must assess **fork/restore safety** of their runtime rather than assuming every OS/JVM either fails or handles every snapshot safely.

If RNG/nonce state safety after restore cannot be proven, **re-initialize properly or issue a fresh key for subsequent encryptions** per policy. Restoring the same DEK while resetting a counter to 0 can cause catastrophic AES-GCM nonce reuse.

## 11. Inventory, cryptoperiod, and dependency governance

**Key inventory** lets operators know which keys exist, where they live, who owns them, which material versions exist, and whether continued use is permitted.

### 11.1. Critical metadata fields

| Field | How operators use it |
|---|---|
| **Key ID / provider handle** | Select exact key instead of relying on ambiguous aliases |
| **Material version / algorithm** | Identify which ciphertexts/signatures depend on which version |
| **Owner / purpose / tenant / environment** | Enforce scope and include right stakeholders in approvals |
| **Created/generated/importedAt** | Assess material age and provenance; avoid mistaking import date for KeyGen |
| **Activated / stopNewUse / retiredAt** | Enforce cryptoperiods for generating new outputs |
| **Last observed usage** | Detect workloads still hitting legacy keys (observational only if logs are incomplete) |
| **Policy/grant reference** | Reconcile effective permissions |
| **Dependent data / backups / public trust** | Plan migration before disable/destroy |
| **Evidence / approval / audit IDs** | Reconstruct timelines and audit changes |

### 11.2. Cryptoperiod is not identical to key age

A key may be generated months before Activation. To evaluate properly, distinguish:

- **Key material age:** measured from actual KeyGen where evidenced.
- **Originator-use period:** window during which the key may create new ciphertexts/signatures/MACs.
- **Recipient-use period:** window during which Decrypt/Verify on legacy outputs remains needed.

If an imported key's original KeyGen timestamp is unknown, record **UNKNOWN** and flag for review rather than substituting the import date to claim "the key is fresh."

### 11.3. Never rely solely on key age for destruction

A brand-new DEK created today might already suffer nonce reuse; an old signing private key's history may still require verification long after retirement. Operators must consider **algorithm, key budget, provenance, compromise status, retention, and dependent data**, not merely `now - createdAt`.

## 12. Monitoring, auditing, and shift handoffs

Operators are responsible for ensuring **operational signals** detect unexpected key usage, not just KMS API errors.

### 12.1. Signals to monitor

| Signal | Operational question |
|---|---|
| Sudden spike in Sign/GenerateMac | Is there a signing/MAC oracle or compromised workload? |
| Unusual Decrypt/Unwrap/Decapsulate surge | Unauthorized data access or mis-scoped batch job? |
| Policy/grant change outside change window | Who opened access, and was it approved? |
| Writers still using retired key for new Encrypt | Cache/alias drift or direct KMS call path? |
| Rising AEAD tag/AAD errors | Wrong metadata, tampered ciphertext, or key mismatch? |
| Nonce/key budget nearing threshold | Need to rotate/split DEK before limit? |
| KMS/HSM latency/quota/availability degradation | Should services shed load or fail over to approved DR per runbook? |
| Key missing owner or provenance | Who owns decisions and approvals for this key? |
| Legacy decrypt still hitting key slated for deletion | How many objects remain unmigrated? |
| Trust/JWKS/certificate propagation failure | Will verifiers reject new signatures? |

### 12.2. Example audit event

```json
{
  "eventType": "KEY_OPERATOR_ACTION",
  "timestamp": "2026-11-28T09:10:00Z",
  "operatorIdentity": "platform-key-operator-prod",
  "operation": "ACTIVATE_KEY_VERSION",
  "logicalPurpose": "orders-data-encryption",
  "keyId": "orders-dek-v13",
  "previousKeyId": "orders-dek-v12",
  "expectedEpoch": 42,
  "newEpoch": 43,
  "approvalId": "change-2026-184",
  "policyVersion": "orders-key-policy-v7",
  "environment": "production",
  "result": "SUCCESS",
  "verification": "CANARY_OK"
}
```

This JSON is illustrative. Production auditing requires **trusted identity sources**, restricted read/write permissions, sufficient retention, and failure handling for delayed/dropped events. Never log raw secrets, private keys, session tokens, or customer data in tickets/logs.

### 12.3. Shift handoff

A good handoff covers:

- Key IDs/versions and tasks **completed / pending / blocked**.
- Change tickets/approvals and **current registry state/epoch**.
- Open alerts, KMS quotas, retired keys still receiving traffic, and upcoming expirations.
- Which traffic cut over, which regions remain stale, and how to check actual key IDs.
- Urgent items requiring owner/security/on-call escalation.
- **Permitted** rollback paths and **prohibited** actions (e.g., never re-enabling a compromised key).

Never paste admin passwords, HSM PINs, or raw key shares into handoff messages. Provide **controlled procedure/access locations** instead of secrets.

## 13. HSM ceremonies, key custody, and key material controls

Certain operations on **root keys, master keys, key shares, or imported private keys** require stronger assurance than clicking an API in a dashboard. Organizations may run a **key ceremony**: a witnessed procedure with controlled media, multiple independent roles, evidence capture, and reconciliation.

### 13.1. When is a key ceremony needed?

Depending on policy and risk, consider it for:

- Generating or recovering a **root of trust**, HSM master/wrapping key, or org-wide key.
- Establishing **M-of-N** recovery shares and handing over custodian roles.
- Importing/restoring sensitive key material across HSMs or management domains.
- Modifying HSM security domains, partition ownership, root credentials, or trust settings.
- Decommissioning/migrating hardware holding key material under control.

Not every per-object DEK needs a manual ceremony: policy-governed, audited automation fits short-lived operational keys. Ceremonies apply based on **security scope and product capabilities**, not merely whether a key is named "master."

### 13.2. Operator preparation

| Before session | During session | After session |
|---|---|---|
| Approvals, participant roster, and roles | Authenticate participants and permissions | Verify key ID/attributes and outcome |
| Approved HSM health/firmware and config | Follow step order; never skip witnesses | Store evidence in restricted repository |
| Failure/recovery script and abort criteria | Log events, times, results without raw secrets | Test recovery path and availability |
| Confirm destination and algorithm | Prevent one person from collecting all shares if barred | Close temporary privileges; inventory media/devices |

If a ceremony fails midway, the operator must **halt in a predefined safe state**, rather than improvising operations that might accidentally export or destroy keys. Any approved exceptions must be documented.

### 13.3. Responsibilities when HSM reports a key as non-exportable

A `non-extractable` attribute restricts exporting raw keys through normal APIs. Still ask:

1. Were copies previously exported/imported?
2. Can other backup or key-wrapping mechanisms still produce copies?
3. Which principals hold permission to **use the key** for Sign/Decrypt/Unwrap?
4. Are there clone/restore APIs across security domains?
5. When deleting a key on one module, do replicas/backups remain?

**Key material confidentiality** and **authorized key usage** are separate control boundaries. An HSM does not replace transaction approval policies, IAM, or monitoring of signed content.

## 14. On-call, break-glass, and incident response

During emergencies, an operator may need **temporary elevated privileges** to stop ongoing exploitation, repair KMS routing, or restore decryption. Yet break-glass is never standing unlimited admin access.

### 14.1. Break-glass privilege design

A procedure may include:

- **Clear triggers:** KMS outage, suspected key compromise, failed rotation, or loss of decryption on critical data.
- **Dedicated identity/JIT access:** enabled only for a bounded window on narrow keys and actions.
- **Strong authentication:** MFA or organization-mandated access conditions.
- **Independent approval/recording:** for urgent incidents requiring immediate containment, allow minimal pre-authorized action followed by mandatory post-review if permitted by policy.
- **Logging/monitoring:** capture privilege activation, grant updates, key usage, alias swaps, and revocation.
- **Auto-expiry:** revoke emergency rights when the approved window or incident ends.

Never hardcode break-glass passwords in source, share them in unsecure chats, or leave an emergency role capable of deleting keys after an incident concludes.

### 14.2. Distinguishing operational errors from compromises

| Situation | Primary risk | Operator response |
|---|---|---|
| **KMS AccessDenied** post-cutover | IAM/grant/propagation issue | Reconcile effective access; never open wildcard permissions |
| **KMS unavailable/quota exceeded** | Encrypt/Decrypt/Sign outage | Shed load and execute approved failover/DR; never export raw keys for "temporary use" |
| **Private key exposed** | Adversary can Sign/Decrypt outside KMS | Halt new use, replace key/trust, investigate historical data/signatures |
| **Sign workload compromised, key non-exportable** | Signing oracle | Revoke principal/grants/sessions; investigate issued signatures |
| **AES-GCM nonce reuse under same DEK** | Can break confidentiality/integrity | Stop Encrypt with DEK, replace DEK, scope/re-encrypt |
| **Imported KEK fails unwrap post-restore** | Data unreadable | Pause migration, inspect valid backup/handle/policy |
| **New JWKS public key untrusted by verifiers** | New JWTs/signatures rejected | Check publish/issuer/kid/caches; never re-enable compromised private key |
| **Key accidentally deleted** | Potential permanent data loss | Trigger incident/DR procedure; avoid further actions that destroy evidence |

### 14.3. When may an operator act first?

If an encryption path is actively producing duplicate nonces, **halting new usage immediately** may be pre-approved containment in the runbook. By contrast, **destroying a KEK** that could render years of data unreadable demands owner/security sign-off and migration/retention evidence.

Urgency **never turns an irreversible operation into a low-risk one**. Separate **stopping ongoing damage** from **deleting keys/data**.

## 15. Operator runbook: standard workflow for a key change

An actionable runbook needs **clear inputs, valid actions, stop conditions, verification checkpoints, evidence, and handover owners**—not just "rotate key over the weekend."

### Phase A — Intake and request validation

1. Authenticate **change requester**, key owner, and security approver per policy.
2. Confirm **exact key ID/ARN/handle**, account/project, region, tenant, environment, and material version.
3. State explicit **action**: CREATE, ACTIVATE, UPDATE_GRANT, ROTATE, RETIRE, REWRAP, REENCRYPT, or DESTROY.
4. Record **why/impact/approval ID**, policy version, and execution window.
5. Verify approvers are **independent** from the operator when dual control applies.

### Phase B — Mandatory preflight

6. Read provider state and key registry; confirm expected key version/epoch has not drifted.
7. Verify key purpose, algorithm, key usage, IAM grants, and KMS/HSM readiness in the right environment.
8. Identify **dependent ciphertexts, wrapped DEKs, verifiers/certificates/JWKS, backups, and legacy data**.
9. Test positive/negative paths: Encrypt/Decrypt, Sign/Verify, or Decaps/AEAD with test data; verify unauthorized principals fail.
10. Verify monitoring, auditing, quotas, networking, DR readiness, and rollback conditions.

### Phase C — Controlled execution

11. Apply changes strictly within **approved scope**; never widen actions/key IDs when an API errors.
12. When updating an active key pointer, use **expected version/epoch/CAS** or transactional coordination so two operators cannot overwrite each other.
13. When updating IAM/grants, observe **effective permissions** post-propagation, including lingering legacy grants.
14. Across multi-region/pod fleets, run canaries or controlled rollouts; inspect **actual key IDs** on outputs, not just aliases.
15. Record audit correlation/operation IDs and before/after state. Keep raw secrets out of debug output.

### Phase D — Readback and handover

16. Read back registry, KMS/HSM metadata, aliases/grants/policies to verify exact changes.
17. Confirm **new** traffic uses the valid key version and legacy Decrypt/Verify still operates where needed.
18. Review errors, latency, denied calls, nonce/key budgets, and trust/tenant anomalies.
19. If checks fail, **halt/recover per approved runbook**, never improvising out-of-policy fixes.
20. Report to key owner/approvers; update inventory and remaining dependency tasks.

### 15.1. Completion criteria

A change may be marked **COMPLETED** when:

| Criterion | Must verify |
|---|---|
| **Authorization** | Valid approval, right role, separation of duties satisfied |
| **Scope** | Exact key ID, account, region, tenant, operation |
| **Cryptographic behavior** | Right key type/algorithm; Encrypt/Decrypt or Sign/Verify succeeds |
| **Negative tests** | Unauthorized callers/operations are genuinely denied |
| **Continuity** | Legacy ciphertexts/signatures are handled or safely planned |
| **State and readback** | Provider/registry match approved state |
| **Audit evidence** | Logs, approvals, policy versions, operation IDs, outcomes recorded |
| **Handoff** | Owner knows key version/cryptoperiod and remaining work |

**An API returning success does not mean the entire system changed safely.** For long migrations, the **cutover** step may finish while **rewrap/re-encrypt/retention** work stays open; report status honestly.

## 16. Illustrative policy-as-code for an operator-executed change

The YAML below is an **educational format**, not a cloud KMS IAM policy or CLI syntax:

```yaml
schemaVersion: 1
planId: "activate-orders-dek-v13"
operation: "ACTIVATE_FOR_NEW_ENCRYPT"
environment: "production"
owner: "orders-security"
target:
  logicalPurpose: "orders-data-encryption"
  keyId: "orders-dek-v13"
  algorithm: "AES-256-GCM"
expectedState:
  activeKeyId: "orders-dek-v12"
  registryEpoch: 42
approval:
  minIndependentApprovers: 2
  prohibitSelfApproval: true
  binding: "planId + keyId + operation + environment + expectedEpoch"
  expiresAt: "2026-11-28T14:00:00Z"
preflight:
  requireKmsKeyAvailable: true
  requireIamLeastPrivilege: true
  requireCanaryRoundTrip: true
  requireLegacyDecryptTest: true
  requireAuditSinkReady: true
runtimeLimits:
  enforceAesGcmNoncePolicy: true
  enforceDekUsageBudget: true
rollback:
  allowedOnlyIfPreviousKeySafe: true
  preserveActualKeyIdOnCiphertext: true
audit:
  requiredFields: [actor, planId, keyId, expectedEpoch, newEpoch, result]
```

Intent expressed in YAML must become **real enforcement**: real owner approvals, properly scoped KMS/HSM permissions, non-bypassable operator boundaries, and atomic registry updates where needed. A YAML file stating `prohibitSelfApproval: true` **does not by itself stop** someone from spoofing an approver identity.

### 16.1. Binding approvals to the exact change

An approval must never be just "I agree to rotate." Bind approvals to:

- **Plan ID and canonical plan digest** or equivalent content versioning.
- **Key ID/version, operation, account/environment, tenant/region**.
- **Expected current state/epoch**, preventing stale plans from applying after state has shifted.
- **Expiration timestamp** and approver identity from a trusted identity provider.
- Approval **revocation/cancellation** state if supported.

When scope or key ID changes, **prior approvals must not carry over automatically** to the revised plan. This is especially critical when granting extra `Decrypt` permissions or destroying keys.

## 17. Java 17: simulating operator responsibility checks prior to key activation

The code below simulates an **in-memory state coordinator** demonstrating these principles:

1. The operator may execute only a **specific, unexpired plan**.
2. The plan must have **preflight PASS**.
3. **Two independent approvals** are required, prohibiting self-approval and binding to **the exact plan digest**.
4. Current state must still match **expected key ID and epoch**.
5. The active key pointer updates via **compare-and-swap** within a single process.

**This is not a production key management service**—it calls no KMS/HSM, authenticates no approvers from an identity provider, verifies no digital signatures on approvals, and proves no key material protection. Use it to study **control logic**, never to authorize KMS permissions automatically.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public final class OperatorResponsibilityDemo {
    enum KeyState { PRE_ACTIVE, ACTIVE, RETIRED, COMPROMISED }

    record Plan(
            String id,
            String canonicalDigest,
            String operation,
            String environment,
            String targetKeyId,
            String expectedOldKeyId,
            long expectedEpoch,
            Instant expiresAt) {}

    // Represents an approval already verified by a trusted system;
    // never let callers submit and assert approvers themselves.
    record Approval(
            String approverId,
            String planId,
            String planDigest,
            Instant expiresAt) {}

    record Snapshot(
            String activeKeyId,
            long epoch,
            Map<String, KeyState> keyStates) {}

    static final class Controller {
        private final AtomicReference<Snapshot> current;
        private final Clock clock;

        Controller(Snapshot initial, Clock clock) {
            this.current = new AtomicReference<>(initial);
            this.clock = clock;
        }

        synchronized Snapshot activate(
                Plan plan,
                List<Approval> approvals,
                String operatorId,
                boolean verifiedPreflight) {
            Instant now = clock.instant();

            if (!verifiedPreflight
                    || !"ACTIVATE_FOR_NEW_ENCRYPT".equals(plan.operation())
                    || !"production".equals(plan.environment())
                    || !now.isBefore(plan.expiresAt())) {
                throw new SecurityException("Invalid or expired plan");
            }

            long independentApprovers = approvals.stream()
                    .filter(a -> a.planId().equals(plan.id()))
                    .filter(a -> a.planDigest()
                            .equals(plan.canonicalDigest()))
                    .filter(a -> now.isBefore(a.expiresAt()))
                    .map(Approval::approverId)
                    .filter(id -> !id.equals(operatorId))
                    .distinct()
                    .count();

            if (independentApprovers < 2) {
                throw new SecurityException(
                        "Two independent approvals required"
                );
            }

            // Single-JVM CAS. Production requires durable registries
            // plus separate transaction/audit/outbox handling.
            while (true) {
                Snapshot before = current.get();
                if (before.epoch() != plan.expectedEpoch()
                        || !before.activeKeyId()
                                .equals(plan.expectedOldKeyId())
                        || before.keyStates().get(plan.targetKeyId())
                                != KeyState.PRE_ACTIVE
                        || before.keyStates().get(
                                plan.expectedOldKeyId())
                                != KeyState.ACTIVE) {
                    throw new IllegalStateException(
                            "Stale plan or key state mismatch"
                    );
                }

                Map<String, KeyState> nextStates =
                        new HashMap<>(before.keyStates());
                nextStates.put(
                        plan.expectedOldKeyId(), KeyState.RETIRED
                );
                nextStates.put(
                        plan.targetKeyId(), KeyState.ACTIVE
                );
                Snapshot after = new Snapshot(
                        plan.targetKeyId(),
                        before.epoch() + 1,
                        Map.copyOf(nextStates)
                );
                if (current.compareAndSet(before, after)) {
                    // Production: emit audit with correlation/approval,
                    // verify actual KMS grants and canary.
                    return after;
                }
            }
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T09:00:00Z"),
                ZoneOffset.UTC
        );
        Controller controller = new Controller(
                new Snapshot(
                        "orders-dek-v12", 42L,
                        Map.of(
                                "orders-dek-v12", KeyState.ACTIVE,
                                "orders-dek-v13", KeyState.PRE_ACTIVE
                        )
                ),
                clock
        );

        Plan plan = new Plan(
                "plan-184", "digest-of-approved-plan",
                "ACTIVATE_FOR_NEW_ENCRYPT", "production",
                "orders-dek-v13", "orders-dek-v12", 42L,
                Instant.parse("2026-11-28T14:00:00Z")
        );
        List<Approval> approvals = List.of(
                new Approval(
                        "security-approver-1",
                        plan.id(), plan.canonicalDigest(),
                        Instant.parse("2026-11-28T12:00:00Z")
                ),
                new Approval(
                        "key-owner-2",
                        plan.id(), plan.canonicalDigest(),
                        Instant.parse("2026-11-28T12:00:00Z")
                )
        );

        Snapshot result = controller.activate(
                plan, approvals, "operator-3", true
        );
        System.out.println("Active key: " + result.activeKeyId());
        System.out.println("New epoch: " + result.epoch());
        System.out.println("Old key state: " +
                result.keyStates().get("orders-dek-v12"));
    }
}
```

Expected output:

```text
Active key: orders-dek-v13
New epoch: 43
Old key state: RETIRED
```

### 17.1. What is demonstrated?

- **Approval bound to plan**: changing key ID or canonical digest requires evaluating a separate plan.
- **SoD**: the operator does not count as an approver; the two approver IDs must differ.
- **Time-bounded authorization**: expired plans/approvals lose validity.
- **Preflight gate**: no key switch occurs before readiness is verified.
- **Conditional transition**: refuses plans with stale epochs or target keys not in PRE_ACTIVE.
- **Retire for new use**: key v12 leaves ACTIVE in the registry without being destroyed.

### 17.2. Important security limitations

1. `Approval` in the demo is a simulated trusted record. Real systems must **authenticate approver identities, roles, signatures/approvals in a trusted workflow, and revocation status**, never trusting an operator-supplied list.
2. `canonicalDigest` in the demo is not computed over a **canonically serialized plan**; production must bind complete plan contents and prevent post-approval edits.
3. `AtomicReference` and `synchronized` coordinate only **one process**. Multi-pod/region deployments need durable registries, CAS/transactions, or appropriate consensus protocols.
4. Updating the registry **does not mean KMS grants/aliases updated**. Reconciliation, idempotency, transactional outboxes, or distributed workflows are needed for partial states.
5. **IAM, KMS/HSM, key type/algorithm, tenant, nonce budgets, readback, audit sinks, and dependent data** are not checked here.
6. Users are not shown raw keys; while good in concept, this is not enforced solely because the demo skips reading key bytes.
7. A valid approval on an activation plan **does not authorize `EXPORT` or `DESTROY`**; those actions require separate policies and controls.

**Never run this program directly in production.** Real implementations depend on provider semantics, threat models, approval authorities, and organizational transaction/audit infrastructure.

## 18. Scenario: operator disables an old KEK too early

A platform operates:

- **KEK v4** in KMS protecting DEKs of customer records.
- **Per-object DEKs** wrapped under KEK v4.
- **KEK v5** freshly created and active to wrap DEKs of new records.
- A data store containing millions of older records still referencing KEK v4.

After cutting over new writes smoothly, the operator sees the alias points to KEK v5 and **disables KEK v4 immediately** to "finish rotation."

### 18.1. Consequences

New records work normally. However, when a reader opens an older object, it must **unwrap the DEK under KEK v4** and gets rejected by KMS because the key is disabled. If backups also contain DEKs wrapped under v4 with no recovery path, historical data becomes inaccessible too.

**A disabled KMS key does not mean the ciphertext data is corrupted**; the issue is blocked access/capability to unwrap the DEK. Still, if the operator proceeds to destroy v4 before migrating, the damage may become **irreversible**.

### 18.2. What must the operator do?

1. **Halt further changes**, preserving key ID, disable timestamp, and approval plan evidence.
2. Determine whether this is a **policy/cutover mistake** or whether v4 is suspected compromised.
3. If v4 remains **safe**, owners/security may approve **restoring legacy unwrap capability** within controlled bounds rather than granting wildcard Decrypt.
4. Count DEKs/objects still dependent on v4; plan **rewrap** under v5 or an approved migration path.
5. Test recovery with a sample record; reconcile **key ID, wrapped DEK, AAD, and output**.
6. Retire/destroy v4 only once dependency inventory, retention, and restore tests pass.
7. Update runbooks to require **legacy-decrypt evidence before disabling** and alert on "retired key with active dependencies."

If v4 **was exposed**, handling differs: never simply re-enable it for all principals. Coordinate containment, key replacement, historical data assessment, and migration/risk trade-offs with the incident commander.

### 18.3. Post-incident RACI review

- **Operator:** accountable for executed actions, truthful timeline, halting damage, and running approved remediation.
- **Key owner:** confirms data retention obligations and acceptable disruption levels.
- **Security:** determines whether compromise occurred and whether legacy use may resume.
- **Application/data owner:** verifies actual decryption and data integrity.
- **Auditor/postmortem reviewer:** verifies approvals, policies, root causes, and corrective actions.

Operator accountability **does not vanish** just because a ticket said "disable key"; equally, blaming the operator alone for missing dependency checks makes little sense if the approval workflow and inventory failed to require them.

## 19. Scenario: signing service with overly broad permissions

An invoice-signing private key is held non-exportable inside an HSM. The signing service is allowed to call `Sign` on any arbitrary byte string, and its public-facing endpoint checks only that callers are logged in. An attacker compromises one caller account and submits fraudulent content to sign.

### 19.1. Why doesn't the HSM solve this automatically?

The HSM protects the private key material as designed, yet **the requested `Sign` call is valid at the API level**. If the application fails to verify **content, approval state, purpose, and requester**, fraudulent signatures will still be issued.

### 19.2. Remediation roles

| Party | Appropriate action |
|---|---|
| **Operator** | Restrict/revoke abused Sign permissions per incident runbook; collect KMS/HSM logs |
| **Security/incident commander** | Investigate scope; decide key rotation/trust response |
| **Application owner** | Enforce signing **approved canonical invoice payloads**, never arbitrary raw digests |
| **Key owner** | Approve purpose, key scope, and enforce key separation from JWT/software signing |
| **Auditor** | Reconcile issued signatures against approval evidence; review SoD conditions |

Operators should not redesign signature schemes or rewrite canonical payload formats on guesswork during an incident. Operational actions are **halting Sign/revoking principals and preserving evidence**; protocol and business authorization changes require owner/security review.

## 20. Anti-patterns in operator responsibilities

| Wrong practice | Why is it dangerous? | Proper practice |
|---|---|---|
| One admin requests, approves, executes, and audits every operation | Zero independent control | Separate duties; dual control for sensitive actions |
| Operator role granted `Decrypt/Sign/Export/Destroy` across all keys | Huge blast radius if credentials leak | Least privilege by key ID, operation, environment |
| Operator borrows someone else's account for extra permissions | Destroys accountability and audit identity | Individual/workload identities, JIT privileges |
| Storing HSM PIN/private key in tickets/chat | Leaks secrets outside control boundaries | Protected key handles, secret stores, ceremonies |
| Opening `kms:*` to fix AccessDenied | Enables policy bypass or data abuse | Find root cause; grant exact action/resource via approval |
| Assuming `Enabled` means app uses the right new key | Stale aliases/caches/trust/lifecycle | Verify actual output key IDs and readback tests |
| Disabling old KEK as soon as alias changes | Legacy DEKs still need Unwrap | Dependency inventory, policy decrypt-only, migration |
| Using Key CreationDate as material birth date for imports | Misreports cryptoperiod | Separate KeyGen/import/object creation and provenance |
| Deleting signing private key upon new-sign expiration | Breaks required verification/recovery design | Retention, public-key history, trusted timestamps if needed |
| Calling KEK rotation a replacement of DEKs/ciphertexts | Misunderstands protection scope | Distinguish rewrap from re-encrypt |
| Fixing nonce reuse by "using new nonces going forward" | Old ciphertexts remain at risk | Replace DEK, evaluate/re-encrypt, incident response |
| Rolling back to a compromised key | Leaves forged Sign/Decrypt risk active | Fresh key/trust; never reuse exposed material |
| Break-glass with permanent permissions | Emergency access becomes a standing backdoor | JIT, TTL, MFA, auditing, and revocation |
| Two approvals from one person using two accounts | No genuine independence | Verify identities and SoD from trusted sources |
| Testing only happy paths | Direct KMS grants or tenant bypasses may lurk | Negative tests and effective-permission checks |
| Omitting evidence after KMS changes | Unable to reconstruct incident timelines | Key ID, actor, plan, approval, epoch, request ID |
| Logging DEKs/KEM shared secrets to debug | Logs become an insecure key store | Log metadata or reference hashes only where appropriate |
| Treating DR restore as fresh KeyGen | Resets material age and nonce state wrongly | Track lineage, separate restoreAt, check RNG/counters |
| Skipping shift handoffs mid-migration | Next operator deletes old keys prematurely | Clear handoff of dependencies and open states |

## 21. Operator checklist before, during, and after every key change

**A. Before execution**

- [ ] Confirm **exact key ID/handle, material version, account/project, region, tenant, environment**.
- [ ] Confirm **purpose, algorithm/key type, KMS/HSM capability, and cryptoperiod**.
- [ ] Confirm clear **key owner, security approver, and operator identity**; apply SoD/dual control if required.
- [ ] Verify approval is valid and bound to exact action, scope, expected state/epoch, and plan version.
- [ ] Inspect **effective IAM/grants** and direct API call paths, not just policy docs.
- [ ] Know which **DEKs/KEKs, ciphertexts, signatures, tokens, HMAC tags, KEM encapsulations, and backups** are affected.
- [ ] Prepare preflight/negative tests and verify provider key material availability.
- [ ] Have a **recovery plan that does not leak keys** and respects retention before destroying material.
- [ ] Ensure audit sink and monitoring are ready, with request/correlation IDs prepared.

**B. During execution**

- [ ] Follow exact runbook steps within **approved scope**.
- [ ] Never add wildcard permissions to "quickly fix" authorization errors.
- [ ] For KeyGen/import, use only approved RNG/providers/ceremonies; never export raw secrets.
- [ ] When changing aliases/active keys, use **version/epoch/CAS or proper coordination**.
- [ ] For Encrypt, ensure **key ID/nonce/AAD/tag** are valid; for Sign, **purpose/approval/trust** are valid.
- [ ] When changing KEKs, distinguish **new wraps/rewraps** from **re-encrypting data with a new DEK**.
- [ ] Before disable/destroy, verify **legacy Decrypt/Verify and dependency inventory**.
- [ ] Record required audit metadata without writing private keys, DEKs, KEKs, peppers, or shared secrets.

**C. After execution**

- [ ] Read back key registry, provider state, IAM/grants/aliases, and verify **exact key version used in practice**.
- [ ] Test **Encrypt/Decrypt, Sign/Verify, HMAC, or KEM** for exact purpose and deployment region.
- [ ] Test paths that **must be denied** for wrong principals/tenants or retired keys.
- [ ] Confirm historical data/signatures remain readable/verifiable where needed.
- [ ] Monitor KMS/HSM errors, key budgets, policy drift, JWKS/certificate propagation, and quotas.
- [ ] Report completed/pending items, responsible owners, and unauthorized actions clearly.
- [ ] Revoke temporary rights, close break-glass access, and retain evidence per retention.

**D. Before an irreversible decision**

- [ ] Hold evidence that **no ciphertexts, wrapped DEKs, or signatures/backups** depend on the key being destroyed, or valid recovery exists.
- [ ] Reconcile material copies across HSM/DR/legacy systems against destruction policy.
- [ ] Confirm exact authority and two-person approval/ceremony if mandated.
- [ ] Be able to explain the exact impact if the **provider destroys material permanently**.
- [ ] Never destroy keys merely to tidy up dashboards or clear key-age alerts.

## 22. Self-check questions and answers

**1. Is an operator the same as a key owner or security approver?**  
Not by default. The operator executes and verifies tasks within authority; the key owner defines purpose/risk/dependencies; the security approver approves policies or sensitive permissions. One person may wear multiple hats but must still respect policy SoD.

**2. Is a non-exportable HSM key enough to prevent operators from signing unauthorized messages?**  
No. If operators or workloads hold `Sign` permission on arbitrary inputs, they can use the HSM as a **signing oracle**. Permissions and input content/approval checks are required before the operation.

**3. Does KMS key `Enabled` mean the application has safely activated the key?**  
No. You must also check business state, IAM, key routing, expiration, verifier trust, application authorization, and actual output key IDs.

**4. After the KEK alias switches to v5, can the operator immediately destroy v4?**  
Not if **DEKs wrapped under v4**, backups, or historical records remain. Inventory dependencies and rewrap/migrate or finish retention before destroying.

**5. When a private signing key is compromised, may teams roll back to it to reduce production errors?**  
No. Exposed keys can be used externally by attackers. Replace key/trust and remediate affected signatures/tokens per incident response.

**6. Why don't two people knowing one shared HSM master PIN equal M-of-N secret sharing?**  
Because each person holds **the entire secret** and could act alone if given the chance. M-of-N requires material/authority to be cryptographically or procedurally split with a threshold; two approvals alone also do not create secret sharing.

**7. If an operator can read key IDs and metadata, do they need Decrypt access to customer data to run audits?**  
Normally no. Metadata and audit events suffice for monitoring; plaintext access is granted only with explicit business/investigative justification and authority.

**8. Might a DEK generated today already need to stop encrypting?**  
Yes. If it exceeded its key budget or suffered **AES-GCM nonce reuse**, young age does not preserve security. Investigate and replace the DEK per incident procedures.

**9. Why must operators observe actual key IDs on new records post-cutover?**  
Because alias/config updates may not have propagated to every writer; some nodes may still cache the old key. **Actual key ID** verifies version cutover really happened.

**10. Why is revoking IAM insufficient when a raw private key has leaked?**  
Because the attacker holds a copy of the secret bytes usable outside KMS. Evaluate **key replacement/trust revocation/migration** and impacted data.

**11. If an operator sees ongoing nonce reuse, should they immediately destroy the key?**  
Not automatically. The priority is **stopping further flawed ciphertexts**, preserving evidence, replacing the DEK, and assessing data; premature destruction can break decryption/migration or forensics.

**12. Does an approval to "activate key v13" permit the operator to export that key?**  
No. Approvals must bind **action and scope**; `ACTIVATE` is neither `EXPORT` nor `DESTROY`.

**13. Why must a DR key restore never be treated as a fresh KeyGen?**  
Because it may restore **the exact same old material**. Track provenance, restore matching key/version, check decryption, and guard against RNG/counter state replay from snapshots.

**14. When Key Management Service returns AccessDenied, should an operator grant `kms:*` to fix it quickly?**  
No. Identify the exact policy/principal/key ID/action and apply least privilege per approval; wildcards can expose Sign/Decrypt/Destroy unintendedly.

**15. Why is a successful KMS operation not proof the work is complete?**  
Because application layers, caches, verifiers, IAM, historical data, quotas, and monitoring also matter. Completion requires **readback + canary/negative tests + audits + handover**.

**16. For an HMAC key, can verifiers be given Verify-only like an Ed25519 public key?**  
Not fully. Anyone holding a **raw HMAC key** can forge MACs. An HSM/KMS may separate GenerateMac/VerifyMac APIs by permission, yet secret distribution and actual provider behavior must still be safeguarded.

**17. Must an operator understand differences among KEM, digital signatures, and password salts?**  
Yes. KEM private keys perform Decapsulate, signing keys perform Sign, whereas password salts are usually **non-secret** and not HSM Sign/Decrypt keys. Confusing purposes leads to wrong permissions or storage.

**18. When audits show no unusual Decrypt events, can we conclude no abuse occurred?**  
Not if auditing is incomplete, raw key copies exist, or unlogged API paths remain. Note **evidence limitations** and evaluate alternate access paths.

**19. Why shouldn't someone executing a high-risk rotation self-approve it?**  
SoD prevents one individual from both authorizing and executing a change without independent review. Risks such as **wrong keys, overly broad permissions, or deleting unmigrated keys** require independent approval/verification.

**20. Is ultimate blame for an accidentally destroyed key always solely on the operator?**  
Never assume so mechanically. The operator is accountable for actions in their role; owners, approvers, workflow designers, and inventory owners also hold respective accountability. Postmortems must examine **decisions, permissions, missing controls, and evidence**, rather than scapegoating one person.

## 23. Quick glossary

| Term | Meaning and role |
|---|---|
| **Operator** | Principal executing/monitoring key tasks under permissions and runbooks |
| **Key owner** | Principal accountable for purpose, dependent data, and lifecycle policies |
| **Key custodian** | Role safeguarding, recovering, or transporting key material per procedures |
| **Least privilege** | Granting minimum permissions for exact key/action/scope/time |
| **SoD** | Separation of duties: isolating conflicting tasks |
| **Dual control / four-eyes** | Actions requiring independent control or participation by multiple people |
| **M-of-N** | Recovery/authorization scheme requiring \(M\) of \(N\) parties |
| **Break-glass** | Emergency access path, bounded in time/scope and audited |
| **DEK / KEK** | Data-encryption key / key-encryption key |
| **KMS/HSM** | Service/hardware module protecting keys and operations per capabilities |
| **Key inventory** | Registry tracking key ID/version, owner, purpose, provenance, lifecycle, dependencies |
| **Cryptoperiod** | Time window during which a key may be used for a specific purpose |
| **Rewrap** | Changing the wrapping/protection layer over a DEK without necessarily changing data ciphertext |
| **Re-encrypt** | Encrypting data anew under fresh key/nonce/tag design |
| **Nonce** | Value governed by algorithm rules; never repeated under the same AES-GCM key |
| **Grant / IAM** | Provider mechanism authorizing key operations |
| **Policy drift** | Divergence between effective permissions/enforcement and approved policy |
| **Key compromise** | Loss of key material confidentiality/control or unauthorized scope usage |
| **Audit trail** | Evidence chain showing who did what, when, and with what outcome |

## 24. Key takeaways

**Operator responsibility is not "having admin rights to do anything," but executing an authorized portion of the key management lifecycle with clear preconditions, evidence, and accountability.** Operators must respect boundaries among **executors, approvers, data owners, key material custodians, and auditors**, upholding **least privilege, separation of duties, dual control, and controlled break-glass access**.

In critical operations, the sound sequence is **confirm key ID and purpose → verify approval/expected state → inspect KMS/HSM, IAM, and dependent data → execute within scope → readback/canary/negative tests → audit and hand over**. For DEKs/KEKs, operators must distinguish **rewrap from re-encrypt**; for signing keys, verify **public-key trust and signable content**; for KEMs, scope **Decapsulate**; and for backup/DR and key destruction, safeguard both **key confidentiality and data recoverability**.

The core of safe operations is **never using stronger permissions than needed, never treating API success as full proof, never re-enabling compromised keys, and never destroying keys without knowing which data still depends on them**. Operator responsibility is fulfilled when every action is **authorized, purpose-bound, verifiable, recoverable, and honestly recorded** across the entire cryptographic key lifecycle.
