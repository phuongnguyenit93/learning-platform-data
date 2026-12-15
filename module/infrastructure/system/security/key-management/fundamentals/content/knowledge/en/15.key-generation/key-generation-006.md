# Key Generation Ceremony: Secure and Auditable Cryptographic Key Creation

> **Chapter:** Key generation  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

An organization can generate an AES key in a few lines of code or click **Create key** in a KMS console. Yet when a key serves as a **root of trust**—protecting millions of data-encryption keys (DEKs), signing CA certificates, signing software releases, or guarding high-value secrets—the question is not merely *"were random bytes created?"* The organization must also prove: **who approved it, who participated, which device created the key, whether the generation method is trustworthy, who can use or recover it, whether key material ever left the protected boundary, and what evidence will survive for audits years later?**

That is the goal of a **key generation ceremony**: a **planned, approved, controlled, and evidence-logged technical and organizational procedure** to create a critical key or key set with defined assurances of generation source, control rights, confidentiality, accountability, and recoverability.

A ceremony cannot turn a weak algorithm into a strong one. If entropy is poor, the device is compromised, or post-creation permissions are overly broad, having two witnesses in the room will not save the key. Conversely, ephemeral keys or per-object DEKs should generally be generated **automatically via CSPRNG/KMS/HSM** rather than staging manual ceremonies for every key. **Ceremony rigor must match the impact of key compromise, loss, or misuse.**

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson links key ceremonies to the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, access control, and auditing.

After this lesson, you will be able to:

- Distinguish **automated KeyGen**, **key ceremony**, **key import/restore**, **backup**, and **key activation**.
- Build a **threat model, plan, RACI, and stop conditions** before generating a critical key.
- Accurately apply **least privilege, separation of duties, dual control, split knowledge, and M-of-N** without treating them as synonyms.
- Organize controls for **HSM/KMS, entropy/CSPRNG, key provenance, tamper evidence, key attributes, chain of custody, and auditing**.
- Explain differences among ceremonies for **CA signing keys**, **KEKs/master wrapping keys**, **private signing keys**, and **recipient KEM keys**.
- Design **backup/restore drills, activation, rotation, and destruction** accounting for dependent data and secret lifetimes.
- Handle failures, evidence discrepancies, suspected compromise, and key replacement per runbooks.
- Read a Java 17 example illustrating **ceremony authorization gates**, understanding clearly where software checks cannot replace HSMs and organizational processes.

## 1. What Is a Key Generation Ceremony?

A key generation ceremony is **a controlled sequence of activities** to generate new key material when assurance needs exceed an ordinary KeyGen call. A ceremony may include:

1. Deciding **purpose, algorithm, cryptoperiod, and risk scope**.
2. Confirming authority and **independent participants**.
3. Preparing **devices, firmware, configuration, and venue**.
4. Verifying **randomness/entropy** methods and operation permissions.
5. Generating the key via an evaluated **CSPRNG/HSM** or key-generation process.
6. Confirming **key ID, key attributes, algorithm, public key/fingerprint**, and results.
7. Protecting/backing up the key per policy without leaking raw secrets.
8. Recording **minutes, logs, signatures/approvals, and chain of custody**.
9. Handing off the key in **PRE_ACTIVE** or another approved state; activating it for live use is a separate decision.

Crucial point: the ceremony is the **process** surrounding the cryptographic operation. **KeyGen** is the act of generating key material; one ceremony may run KeyGen only once, yet needs multiple pre- and post-steps to prove that event was valid.

### 1.1. How Does a Ceremony Differ from a Normal KeyGen API Call?

| Aspect | Ordinary KeyGen | Key Generation Ceremony |
|---|---|---|
| Primary goal | Generate a key with the right algorithm from a suitable random source | Generate a key **with verifiable evidence** of authority, conditions, participants, device, and controls |
| Participants | Usually only workload/automation | May involve operator, key custodian, security approver, witness, auditor |
| Evidence | Provider response and audit event | Runbook, approvals, event IDs, attestation/metadata, witness signatures, reconciliation |
| Scope | Per-object DEKs, session keys, automated service keys | Root CA, root KEK/HSM domain, high-impact signing keys, compliance-mandated keys |
| Permissions & custody | KMS/HSM policies and IAM | Often adds SoD, dual control, physical custody, threshold recovery |
| Output state | Provider/API dependent | Key material + metadata/record handed off in a well-defined state, potentially **not yet active** |

Never infer "the key was created in a ceremony, so it is definitely non-exportable, uncompromised, and certified." Those claims hold only when **devices, policies, operations, and evidence** substantiate them.

### 1.2. Two Common Ceremony Types

**Root/independent key generation ceremony:** an HSM creates a root CA private key, root wrapping key, signing key, or other critical new key material. Focuses on **fresh generation source**, key attributes, and custody.

**Key deployment/migration/recovery ceremony:** importing an existing key, restoring a backup, or distributing protected key material. It may apply similar controls, yet **must never be logged as a fresh KeyGen** if merely moving the same bytes to another environment. Separating ceremony types keeps inventory from wrongly resetting key-material age.

## 2. When Is a Ceremony Necessary?

Do not stage a multi-person ceremony for every TLS session key. Decisions should follow **threat model and actual impact**.

| Key Type | High-Assurance Ceremony Likely Needed? | Rationale |
|---|---|---|
| **Offline root CA signing key** | Often strongly warranted | Compromise/errors can undermine an entire PKI trust chain |
| **HSM root/master wrapping key, security-domain init** | Often per HSM guidance and policy | Protects many downstream keys; initial setup can define security boundaries |
| **High-impact code/release signing key** | Depends on threat model and governance | Forged signatures may be trusted ecosystem-wide |
| **High-value document/financial signing private key** | Per policy, contractual, or compliance mandates | Fraudulent transaction and liability risks |
| **KEK protecting many DEKs or multiple tenants** | May warrant stricter procedures | Compromise/loss has wide blast radius |
| **Imported key/BYOK from legacy systems** | May require an import ceremony | Must prove provenance, custody, and zero raw-key exposure |
| **Fresh per-object AES DEK** | Usually **no manual ceremony needed** | Should use automated KeyGen via proper CSPRNG/KMS, metadata, and policy |
| **Ephemeral DH/TLS traffic keys** | Usually **no** | Automatically generated/derived per protocol, short-lived |
| **Long-lived KEM recipient key for critical archives** | May be needed | Private key compromise can expose past encapsulations/ciphertexts |

**No single threshold applies to all organizations.** Domains like PKI, finance/payments, large-scale data protection, or regulatory regimes may mandate specific procedures/standards. Check the exact **scope and version of applicable standards** rather than claiming every HSM key needs an identical ceremony.

### 2.1. Questions for Selecting Assurance Levels

- If the key is **compromised**, who can Sign/Decrypt/Unwrap or spoof identities?
- If the key is **lost/destroyed**, which data becomes permanently unrecoverable?
- How many **DEKs/ciphertexts/certificates/tokens** depend on it?
- Does the key require **non-exportability**, dual control, in-HSM backup, or multiple custodians?
- Can it be generated automatically with **equivalent reliability and auditability**?
- What evidence will audits, third parties, or investigations require years later?

A good ceremony defines **concrete control objectives**, avoiding "witness theater" that lacks genuine secret boundaries.

## 3. Ceremony Outputs: Keys and Evidence

A successful ceremony typically produces **two sets of outputs**:

**Cryptographic outputs:**

- Key material or key pair created **within the approved boundary**.
- Explicit key ID/handle/material version; compliant algorithm, key size/parameter set, purpose, and export policy.
- Public key / certificate signing request / fingerprint for asymmetric pairs.
- Post-creation key state, e.g., **PRE_ACTIVE**; usage grants may not be issued yet.
- Backup/wrapped key record or recovery path, if policy requires.

**Control and audit outputs:**

- Approved plan/runbook version and approver identities.
- Participant roster, independent roles, and scope of responsibilities.
- Device/partition ID, configuration, attestation, or state evidence.
- Timestamps, event IDs, operation IDs, before/after state, and per-step outcomes.
- Log of deviations, pauses/restarts, exceptions, and supplemental approvals.
- Plans for activation, rotation, restore, and destruction tied to dependency inventory.

**Never record raw keys to prove KeyGen happened.** Placing secrets into minutes or screenshots destroys the core security objective.

### 3.1. Trust Boundary Diagram

```mermaid
flowchart TD
    OWNER["Key owner: purpose, cryptoperiod"] --> PLAN["Plan + change approval"]
    SECURITY["Independent security approver"] --> PLAN
    OP["Operator and custodian"] --> VERIFY["Preflight: identity, HSM, policy, entropy"]
    PLAN --> VERIFY
    VERIFY --> GATE{"Criteria met?"}
    GATE -->|"No"| STOP["STOP + log reason, do not generate key"]
    GATE -->|"Yes"| KEYGEN["Approved HSM/CSPRNG: KeyGen"]
    KEYGEN --> KEY["Key material inside protected boundary"]
    KEYGEN --> META["Key ID, public key, attributes, event ID"]
    KEY --> BACKUP["Secure backup/escrow if required"]
    META --> AUDIT["Minutes + signatures + audit"]
    BACKUP --> AUDIT
    AUDIT --> REG["Key inventory: PRE_ACTIVE"]
    REG --> USE["Separate activation after usage policy check"]
```

Notice that the **key-material path differs from the audit-metadata path**. Operators usually need only key IDs and attributes, never raw bytes. Any secret backup must travel exclusively **within its dedicated protected path**, avoiding logs, clipboards, or temp files.

## 4. Threat Model: Which Risks Does a Ceremony Counter?

Without a threat model, a ceremony can obsess over room layout while overlooking root privileges in the HSM or swapped key sources.

| Threat | Consequence | Required Controls |
|---|---|---|
| **Insider creates/exports keys without authorization** | Secret copies exist outside the system | Least privilege, SoD, dual control, non-exportable where appropriate |
| **Wrong HSM device/partition** | Key generated in unmanaged location or wrong tenant | Verify device ID, partition, firmware/config from trusted source |
| **Weak entropy or faulty RNG** | Predictable or correlated keys | Evaluated CSPRNG/DRBG, vendor health tests/evidence |
| **Wrong firmware or key attributes** | Key becomes exportable or misused | Change control, verified state, key usage attributes |
| **Public key/CSR substitution** | Certificates/trust bind to attacker's key | Bind key ID, public key fingerprint, authenticated publication source |
| **Secrets captured on screen/logs/photos/video** | Raw material or shares leaked | Prohibit secret capture, audit metadata, camera/witness controls |
| **One person controls all key shares** | Defeats split knowledge/M-of-N | Independent custody, quorum verification, recovery-path checks |
| **Backup cannot be restored** | Data loss if HSM fails | Restore drills with test data and permission policies |
| **Key used before activation** | Unapproved signing/encryption | PRE_ACTIVE, deny-tested IAM/grants, monitored cutover |
| **Ceremony records altered/deleted** | Unable to prove who did what | Signed/append-only audit, multiple log sources and custody |
| **Rollback/restore to stale nonce state** | AEAD (key, nonce) reuse | Post-restore nonce/counter management, key rotation as needed |
| **Key destroyed before migration** | Unable to open legacy DEKs/data | Dependency inventory, retention, and dual-approval destruction |

### 4.1. What a Ceremony Does Not Guarantee by Itself

- Does not prove an implementation is **constant-time** or free of side channels.
- Does not make an obsolete algorithm secure merely because an HSM generated it.
- Does not create **forward secrecy** for static private keys.
- Does not stop an app holding `Sign` permission from signing fraudulent payloads without business approvals.
- Does not fix **AES-GCM nonce reuse** once a DEK enters service.
- Does not revoke key bytes already exported before the ceremony.

Ceremonies must tie into **key usage policies, IAM, cryptographic protocols, key inventory, and incident response**, rather than standing isolated from the system.

## 5. Roles and Responsibilities in a Ceremony

One person may handle multiple tasks, yet **sensitive decisions must have clear authority boundaries**.

| Role | Typical Responsibilities | Not Automatically Granted |
|---|---|---|
| **Key owner / system owner** | Define purpose, cryptoperiod, recovery needs, and dependent data | Access/export of raw private key |
| **Security approver / ceremony authority** | Approve design, assurance level, exceptions, policies | Running business Sign/Decrypt operations |
| **Ceremony operator** | Prepare, execute runbook, reconcile states, and report | Self-approving, exporting, or destroying any key |
| **HSM security officer / custodian** | Control partitions, key shares, recovery access per policy | Reading all customer data |
| **Independent witness / auditor** | Observe exact sequence, log evidence and anomalies | Holding key shares or unnecessary admin rights |
| **Application/PKI owner** | Verify public-key trust, interoperability, and consumption | Changing HSM attributes outside approval |
| **Incident responder** | Containment and suspected compromise handling per runbook | Unconditional key destruction |

### 5.1. Illustrative RACI

R = Responsible (executes), A = Accountable (ultimately owns), C = Consulted, I = Informed.

| Activity | Key Owner | Security Authority | Operator | Custodian | Witness |
|---|---|---|---|---|---|
| Choose purpose/cryptoperiod | **A** | C | C | I | I |
| Approve key ceremony plan | C | **A** | R drafts and submits | C | I |
| Prepare HSM/partition | I | A for policy | **R** | **R** custody | C |
| Execute approved KeyGen | A for objective | C | **R** | R per HSM | **I/observes** |
| Backup/escrow if required | A | C | R coordinates | **R** custody | I |
| Sign off minutes and evidence | I | A for controls | R | C | **R** attests observation |
| Activate key for production | **A** | C | **R** per separate plan | I | I |

This table is an **organizational template**. Not every company has these exact titles; what matters is **one clear Accountable owner**, required independence, and evidence of actual enforced permissions.

### 5.2. Separating Requester, Approver, Executor, and Witness

If the same person:

1. Submits a key request with `EXPORT` rights.
2. Approves it themselves.
3. Executes it themselves.
4. Edits the logs themselves.

then effectively no independent control exists. Even two separate accounts belonging to **the same human** fail SoD when policy requires two independent identities.

Dual control can be **technically enforced** by distinct HSM roles/tokens or via approval/two-person execution workflows; evaluate the concrete assurance of your chosen mechanism.

## 6. Dual Control, Split Knowledge, and M-of-N: Not One Concept

These three terms are frequently conflated, yet protect different properties.

| Mechanism | Meaning | Must Not Infer |
|---|---|---|
| **Dual control** | Sensitive operation requires at least two independent subjects or coordinated controls | That the secret data itself was split into two halves |
| **Four-eyes / two-person approval** | Two people independently review/approve before execution | That two approvals stop someone who already holds full admin/root credentials |
| **Split knowledge** | No single person holds the entire secret when splitting is required | That any ad-hoc "cut string in half" is secure/compliant |
| **M-of-N / threshold** | At least \(M\) of \(N\) shares/participants required to recover or authorize per scheme | That two people both knowing the full PIN equals M-of-N |
| **Separation of duties** | Separates conflicting tasks/permissions | That a policy document automatically enforces HSM permissions |

### 6.1. Example: 3-of-5 Threshold

Five key custodians receive **five independent recovery shares/capabilities** under an evaluated scheme. Recovery requires at least **three** participants; neither one nor two possess enough information to reconstruct under the scheme's assumptions. Shares must be distributed **securely with chain of custody and isolated environments**.

```text
Recovery shares: S1, S2, S3, S4, S5
Policy: at least 3 of 5 shares required per designed scheme.

S1 + S2                => Insufficient
S1 + S3 + S5           => Meets threshold if shares are valid
One person photographs S1-S5 => Split custody objective defeated
```

This is a **conceptual illustration**, not an instruction to manually split plaintext keys by hand. HSMs may use **smartcards/tokens, quorum authorization, recovery key shares, threshold cryptography, or vendor-specific mechanisms**; always use evaluated device protocols and capabilities rather than inventing custom secret-splitting math.

### 6.2. Approval Quorum Differs from Cryptographic Quorum

A ticketing workflow requiring 2/3 approvals validates **human decision**. An HSM requiring 2/3 smartcards to unlock a partition enforces **hardware control** over that operation. They complement each other yet **are not equivalent**.

The same holds for key backups: storing two copies of the same full private key in two safes is not secret sharing.

## 7. Preparing a Ceremony: Plan, Scope, and Stop Conditions

A key ceremony needs a **pre-approved plan**. The plan must be detailed enough that operators and witnesses know *what is being done, where, which conditions are mandatory, and when to stop*.

### 7.1. Minimum Plan Components

| Group | Content Specified |
|---|---|
| **Purpose & scope** | Root CA, KEK, code-signing key, recipient KEM key; environment/tenant/region |
| **Cryptographic spec** | Algorithm, key size/curve/parameter set, key usage, intended cryptoperiod |
| **Device & boundary** | HSM/partition ID, version, status, key generation path, exportability |
| **Participants** | Operator, custodian, approver, witness; identities/independence criteria |
| **Physical/logical security** | Room, access rights, remote sessions, permitted admin hosts, camera/recording rules |
| **Randomness** | Device RNG/DRBG source, appropriate health/entropy evidence |
| **Key attributes** | Purpose, allowed operations, non-exportability, sensitivity, backup/restore policy |
| **Artifacts** | Key ID, public key, fingerprint/CSR, backup handle, signed audit record |
| **Start/stop criteria** | When execution may start; which anomalies force an immediate halt |
| **Recovery** | Failure handling, partial key creation, cleanup, bounded rollback |
| **Post-ceremony** | Inventory, activation, owner handoff, cryptoperiod, review |

### 7.2. Stop Conditions

Conditions to include:

- Unable to verify the **device/partition** or compliant configuration state.
- Missing required independent participant, or witness cannot observe critical steps.
- Mismatched **algorithm, key size, usage attributes**, exportability, or purpose.
- RNG/DRBG health check fails or HSM reports **tamper/security alarm**.
- Signs that logs/screenshare/clipboard may expose secrets or key shares.
- Approval expired or plan was modified after sign-off.
- KeyGen or backup outcome/idempotency is uncertain; unclear how many keys were created.
- Unlisted commands appear in execution needing special privileges or bypassing independence.

Upon stopping, do not "try a few more commands" under a shared admin account. Preserve **current-state evidence**, determine which key objects exist, and obtain fresh approval before proceeding. If a key was generated yet rejected, follow a policy plan to **retire, quarantine, or destroy it** rather than leaving active orphan keys outside inventory.

### 7.3. Verifying Plan Integrity

An approval should bind to the **canonical plan version/digest**, key purpose, algorithm, environment, HSM boundary, and expected state. If an operator flips `nonExportable=true` to `false` after approval, **the old approval no longer covers** the modified plan.

Never trust a raw `approved=true` flag sent by the operator. Rely on **verified workflow identities, role checks, and protected audit logs**.

## 8. Physical Environment, Devices, and Chain of Custody

Ceremonies may occur in a **secure room**, on an **HSM cluster**, or as a **remote ceremony** with differing assurances and evidence. Physical controls matter whenever key shares/tokens/devices can be stolen or recorded.

### 8.1. Before Opening the Session

- Verify participant identities against the approved roster; log **entry/exit times** and roles.
- Verify HSM serial/asset ID, partition/slot ID, tamper state, admin software, and permitted configuration.
- Use managed **admin workstations** and identifiable personal/service accounts—never anonymous shared root.
- Enforce policies on **cameras, screens, phones, USB drives, clipboards, temp files**; record only non-secret evidence.
- Verify KMS/HSM audit sinks and evidence stores are **ready and protected against tampering/deletion** per policy.
- If shares/cards are involved, verify **identifiers, tamper seals, custodians, and transfer logs** without displaying secrets.

Do not insist every ceremony requires an air-gapped vault. Cloud HSMs or managed KMS services often require online ceremonies grounded in IAM, attestation/metadata, and audits; pick assurances fitting your **threat model and provider capabilities**.

### 8.2. Chain of Custody

**Chain of custody** is the evidence trail proving who held, transferred, when, and in what seal state a device, key share, smartcard, backup token, or key carrier remained.

Example for a recovery token:

```text
Token ID: recovery-card-04
Custodian before: custodian-B
Transfer approved by: security-authority
Transferred at (UTC): 2026-11-28T08:15:00Z
Custodian after: custodian-D
Seal/device status: verified
Evidence reference: ceremony-kg-2026-014/transfer-04
```

**Never record smartcard PINs, plaintext key shares, or token secrets** in custody logs. Card/token IDs are metadata, not key content.

### 8.3. Remote Ceremonies and Cloud KMS

When keys are created inside cloud KMS, operators cannot directly inspect physical HSMs. Compensating evidence may include:

- Account/project, region, key ID, and key spec from provider APIs.
- Cloud audit events authenticating actors/approvals.
- Key usage policies and published/verified non-exportability guarantees.
- Protection tier (provider-managed/service-managed, HSM-backed where applicable).
- Explicit limits on verifying provider RNG/firmware/physical custody.

**Never state in ceremony minutes that you personally witnessed physical entropy generation inside a cloud HSM** if you only observed an API response. Evidence must distinguish **provider assertions** from direct operator observations.

## 9. HSM Preflight: Preparing the Key Protection Boundary

An **HSM (Hardware Security Module)** executes cryptographic operations and manages key material inside a designed boundary. Yet a single HSM can hold multiple partitions, roles, key attributes, and capabilities.

### 9.1. Items to Confirm

1. **Exact device/partition:** asset ID, security domain, and environment match the plan.
2. **Health/status:** healthy and tamper-free indicators; compliant firmware/config/patch levels.
3. **Key generation source:** algorithm and CSPRNG/DRBG match approved deployment model.
4. **Roles:** operators/custodians hold minimal necessary rights; export/backdoor recovery paths restricted.
5. **Key attributes:** `sensitive`, `extractable`, `sign`, `decrypt`, `derive`, or API equivalents.
6. **Persistent storage:** persistence of key handles, replicas/backups, failure modes, and deletion policies.
7. **Auditing:** KeyGen/import/backup/change events logged with identity and outcome.
8. **Key naming:** avoid collisions; assign stable key IDs/versions without relying on timestamps as unique IDs.

Attribute names like `extractable` are **illustrative of PKCS#11-style interfaces**, not verbatim across every KMS/HSM. What matters is the **enforced post-creation capability**.

### 9.2. Non-Exportable Is a Design Choice, Not a Cosmetic Label

If a key must be non-exportable, enforce that attribute at generation time and verify it via supported interfaces. You cannot generate an AES key inside an app, write it to disk, import it into an HSM, and claim **it never left the HSM**.

Non-exportable does not mean **non-abusable**: a principal holding `Sign` or `Decrypt` can still abuse the HSM without extracting bytes. Design usage permissions and payload approvals separately.

### 9.3. Cloud KMS Key Creation Differs from Self-Managed HSM Ceremonies

In cloud KMS:

- The provider may generate material per key spec and handle backup/rotation depending on the service.
- Key-creation APIs may allocate a **key object before material import** in external-key models.
- Automatic rotation under a logical key ID can swap backing material without altering object creation timestamps.
- Not every provider allows key export, granular RNG attestation, or direct HSM partition access.

Operators should record **the exact verification depth the provider exposes** rather than simulating physical ceremony steps on an API that lacks those signals.

## 10. Entropy, CSPRNG, DRBG, and Randomness Evidence

Key strength depends not just on key size; keys must be **generated from an appropriate cryptographic random source**.

### 10.1. Why Never Use Time, PID, or `Random`?

Anti-pattern example:

```java
// NEVER USE TO GENERATE CRYPTOGRAPHIC KEYS!
long predictable = System.currentTimeMillis();
java.util.Random weak = new java.util.Random(predictable);
byte[] fakeKey = new byte[32];
weak.nextBytes(fakeKey);
```

A predictable seed shrinks the attacker's search space; a 32-byte array length **does not create 256 bits of entropy**. An AES-256 key only resists guessing when its key material was properly generated.

### 10.2. Suitable Generation Sources

- **HSM KeyGen:** device generates material via approved/evaluated RNG/DRBG; usually the right choice for non-exportable root/master keys.
- **KMS-managed key generation:** use provider key/data-key APIs while understanding key origin, exportability, and semantics.
- **Java SecureRandom/CSPRNG:** suitable for certain application secrets when architecture permits raw keys in memory; **never substitutes for an HSM ceremony** for keys required to be non-exportable.
- **External/imported entropy:** only when planned and supported by the HSM/API; control provenance, integrity, and custody.

**CSPRNG** stands for cryptographically secure pseudorandom number generator; **DRBG** stands for deterministic random bit generator. Both depend on initial entropy/seeding and reseed/health mechanisms by design. A DRBG can safely produce large outputs under its assumptions, yet does not generate fresh physical entropy per byte.

### 10.3. What Should a Ceremony Prove About RNG?

Never record **seeds or internal random state** to "prove randomness."

Appropriate evidence includes:

- Selected device/provider details, key-generation mode, and cryptographic module status.
- Device-reported **self-test/RNG health** status.
- Relevant module/firmware certifications/evaluations where required by policy.
- KeyGen event ID, verified key spec/algorithm, and outcome.
- Escalation procedures for RNG faults, device tamper, or unavailable entropy.

A homemade "randomness test" over 100 output bytes **does not prove an HSM RNG is secure**. Rely on evaluated entropy/DRBG architectures and credible vendor/expert evidence—never swap verification for a pretty histogram.

### 10.4. Distinguish Seeds from Key Material

A **seed** can be a secret input to a DRBG/KDF producing key material. If the seed leaks, keys generated or derived from it may be at risk depending on design. Therefore:

- Never export/log seeds for "auditability."
- Never arbitrarily reuse seeds across environments or ceremonies.
- Never assume bumping key size to 256 bits compensates for a low-entropy seed.
- When multiple parties contribute entropy, use an **evaluated combiner/construction**; never "mix" by concatenating and hashing and claim insider resistance.

## 11. Executing KeyGen: General Sequence

In a real ceremony, KeyGen normally runs **only after prerequisites are recorded as met**.

```mermaid
sequenceDiagram
    participant O as Owner / approver
    participant W as Witness / auditor
    participant C as Operator / custodian
    participant H as HSM/KMS
    participant I as Inventory / audit
    O->>C: Approved canonical plan + scope
    W->>C: Confirm identities, device, and preflight
    C->>H: Check HSM state, algorithm, key attributes
    H-->>C: Metadata/self-test status
    W->>C: Record preflight PASS
    C->>H: KeyGen with exact purpose, algorithm, attributes
    H-->>C: Key ID + public key if asymmetric + event ID
    C->>H: Readback key attributes/handle
    H-->>C: Confirm metadata, key material not exported
    C->>I: Store key registry PRE_ACTIVE + provenance
    W->>I: Sign/confirm evidence per workflow
    I-->>O: Results and post-ceremony checklist
```

### 11.1. Clarifying Each Step

**Step 1 — Confirm scope.** Operator reads aloud key type, algorithm, purpose, environment, and expected state. If someone proposes an RSA signing key when the approved plan specifies an AES KEK, **stop**—never improvise changes.

**Step 2 — Verify boundary.** Right HSM/partition/tenant; state and roles satisfy policy. Verify non-exportable or backup/restore profiles per design.

**Step 3 — Generate.** Invoke the proper KeyGen operation. Never print raw private/symmetric key bytes. If an API generates key material outside the HSM, log the **assurance change** and obtain corresponding approval.

**Step 4 — Readback.** Read **key handle, algorithm, key usage attributes, exportability, created/generated timestamp, and event ID** as supported by the provider. For key pairs, retrieve **public key** and fingerprint to link certs/CSRs.

**Step 5 — Register.** Record key ID/version and provenance in inventory; mark state **PRE_ACTIVE** unless a separate pre-approved activation plan exists.

**Step 6 — Protect/backup.** If policy demands key backup/escrow, use the HSM/provider's protected mechanism. Never copy secrets outside the boundary just because "we need a backup."

**Step 7 — Sign off.** Operator and witness attest strictly to what they actually observed, noting any deviations. Hand off to owner and activation controller for separate rollout.

### 11.2. What If KeyGen Returns a Timeout?

**Never blindly retry immediately with the same identifier** before determining whether the first call already created a key. KeyGen may have succeeded inside the HSM while the response dropped; non-idempotent retries spawn orphan keys.

Required actions:

1. Query key registry/HSM audits using **operation ID, key label, or request ID** if device supports it.
2. Determine whether an object was created; avoid collisions or legitimizing unverified material.
3. If inconclusive, mark **INDETERMINATE** and pause for reconciliation.
4. When retry is truly needed, use a new plan/correlation ID or designed idempotency rules, fully audited.

### 11.3. Never Use a Key While Still PRE_ACTIVE

Completing KeyGen **does not mean** workloads may start calling `Encrypt` or `Sign`. Key usage must wait for IAM, purpose, trusted public-key distribution, and activation checks.

If a provider key is created Enabled while the registry says PRE_ACTIVE, a workload holding a direct grant **could still call KMS successfully**. Ensure application state and **effective IAM/HSM permissions** leave no bypass.

## 12. Public Keys, Fingerprints, and Certificates After KeyGen

For asymmetric pairs, the private key stays inside the planned protection boundary while the public key can be published. Yet **a public key does not carry identity on its own**.

### 12.1. Items to Verify

- Public key came directly from the newly created key object or an appropriately assured provider source.
- **Fingerprint** is computed over a clearly defined encoding (e.g., DER SubjectPublicKeyInfo per protocol) and bound to the right key ID/version.
- Algorithm/curve/key length/parameter set matches the plan.
- If generating a **CSR**, verify the CSR uses the exact public key and valid proof-of-possession signature per workflow.
- Certificate issuance / trust publication / activation are **separate steps** with distinct authorities.
- Verifiers/recipients obtain public keys via **authenticated sources** (PKI, key registry, trust store, pinning...).

**Never grab a public key fingerprint from an unauthenticated email and assume it pairs with a private key in your HSM** without verifiable mapping evidence.

### 12.2. Root CA and Signing Keys Differ from KEM Keys

| Key | Target Operation | Post-KeyGen Verification |
|---|---|---|
| **Root CA signing key** | Sign CA certificates per policy | Key type/signing scheme, CA controls, CSR/certificate/trust-anchor plan |
| **Code signing key** | Sign artifacts/releases per approval | Purpose, release provenance, verifier trust, and signing endpoint |
| **KEM recipient key** | Recipient Decaps; sender Encaps with public key | KEM parameter set, public key authenticity, private key access, long-term exposure |
| **ECDH/X25519 key** | Key agreement per protocol | Curve/key usage, ephemeral/static lifecycle, and protocol authentication |

**ML-KEM** is a post-quantum key-encapsulation mechanism, not **ML-DSA** digital signatures. A ceremony for an ML-KEM recipient private key must specify the exact **FIPS 203 parameter set, algorithm/encoding, and supporting library/HSM**; never relabel an X25519 key as ML-KEM.

## 13. Ceremony Pattern A: Generating an Offline Root CA Signing Key

A **Root CA private key** can serve as the trust anchor of a PKI. High risk: a single signature from a leaked private key allows issuing trusted ecosystem certificates depending on trust stores/policies. Thus root CAs often consider **offline HSMs, separation of duties, witnesses, physical protections, and tightly gated signing**.

This is an **illustrative scenario**, not a mandatory profile for every CA or vendor-specific HSM manual.

### 13.1. Preparation

1. **CA owner** defines issuance policy, cryptoperiod, approved signing algorithm, root certificate profile, and audit requirements.
2. **Security authority** approves HSM boundary, custodians/quorum, lifetimes, and offline or equivalent isolation environment.
3. **Operator** checks device, roles, firmware/config, auditing, and key-handle persistence.
4. **Witness** verifies participant roster and stop conditions before KeyGen.
5. Responsible teams confirm **backup/restore** procedures and root-key compromise response plans.

### 13.2. Execution

```text
Ceremony plan ID: root-ca-gen-2026-01
Expected key purpose: CA_CERTIFICATE_SIGNING
Expected key boundary: offline CA HSM partition
Export policy: non-exportable (if HSM/recovery mechanism supports)

1) Authenticate HSM/partition and device status.
2) Verify roles and quorum per plan.
3) Invoke HSM KeyPairGenerate with approved algorithm.
4) Save key handle/key ID; verify key usage attributes.
5) Extract permitted public key and fingerprint.
6) Generate CSR/certificate under separate CA workflow.
7) Record audit, key inventory, and signed minutes.
8) Return HSM to offline or defined operational state.
```

**Never export the private key to compare fingerprints.** The public key can be read; evidence linking private key to public key comes from HSM KeyGen events/handles, test signatures, or proof-of-possession per workflow.

### 13.3. Notes on Root Certificates and Key Lifetime

- **Key generation time**, **certificate issuance time**, **certificate notBefore/notAfter**, and **activation time** are not identical.
- A root certificate may be self-signed per PKI policy, yet certificate creation does not prove when the key material was generated.
- Public root certificates must enter trust stores via proper channels and policies; never trust a cert solely because its self-signature verifies.
- Certificate expiration or replacement does not automatically require **immediately destroying the private key** if legacy signature verification, rollback, or policy recovery needs remain. Conversely, holding private keys indefinitely widens blast radius; make an explicit retention decision.
- On root key compromise, do not merely rotate the key object: execute **PKI incident response**, evaluating chains, issued certificates, trust anchors, and notifications/revocation.

### 13.4. Audit Plan for Offline Keys

An offline root key sees rare use, yet **every use carries high impact**. Subordinate CA/CRL signings may require dedicated ceremonies per policy. Logs must capture **operation ID, approvals, identities, target certificate profile, and non-secret fingerprints/digests**, never private keys or passphrases.

## 14. Ceremony Pattern B: Generating a KEK / Master Wrapping Key

A **KEK (key-encryption key)** protects DEKs. A root KEK can guard entire branches of a key hierarchy; losing it can render stored data unrecoverable, while leaking the key or Unwrap permissions causes wide exposure.

### 14.1. Protection Scope

A typical **envelope encryption** design:

```mermaid
flowchart TD
    CER["Ceremony: KeyGen KEK-v1 inside HSM/KMS"] --> KEK["KEK-v1: protected key ID/handle"]
    APP["Authorized application"] --> DEK["Fresh DEK from CSPRNG/KMS"]
    DATA["Permitted plaintext"] --> ENC["AES-GCM Encrypt"]
    DEK --> ENC
    N["Non-repeating nonce per DEK"] --> ENC
    KEK --> WRAP["Wrap DEK under KEK-v1"]
    DEK --> WRAP
    WRAP --> WRAPPED["Wrapped DEK + KEK key ID"]
    ENC --> CT["Data ciphertext + tag + nonce + AAD"]
    CT --> REC["Encrypted record"]
    WRAPPED --> REC
```

A ceremony may create **top-level KEKs** under custodian control. Per-object DEKs generate automatically per policy; you do not convene four people every time an object is encrypted.

### 14.2. KEK KeyGen Requirements

- Symmetric/wrapping key spec and **key usage attributes** match scheme/provider.
- KEK is **non-exportable** or backed up/wrapped strictly via approved mechanisms.
- Key ID/handle registered in inventory with owner, cryptoperiod, and policy.
- **Wrap** workloads and **Unwrap** workloads hold separate permissions where design permits.
- Retention model tracks which KEK each historical dataset needs to **unwrap legacy DEKs**.
- **Migration/rewrap**, backup, and restore plans exist to prevent permanent data loss.

### 14.3. Why Backup and Recoverability Matter

Suppose KEK-v1 inside the HSM is destroyed while 100 million encrypted records still reference `wrappedDekKeyId=KEK-v1`. Without remaining KEK material or an authorized recovery path, DEKs cannot be opened to decrypt data.

Conversely, scattering plaintext KEK backups creates severe leakage risks. Ceremonies must resolve **availability and confidentiality simultaneously**, such as through evaluated HSM backup/wrapping/recovery domains, IAM/quorums, and restore drills.

### 14.4. Key Versioning After Rotation

When KEK-v2 is created later:

```text
KEK-v1:
  generatedAt: t1
  new-wrap use: RETIRED after cutover
  legacy-unwrap: still needed for unmigrated wrapped DEKs

KEK-v2:
  generatedAt: t2
  new-wrap use: ACTIVE after approval

Rewrap DEK from v1 to v2:
  updates wrapped DEK and KEK metadata;
  does not alter plaintext DEK or data ciphertext.
```

**Never overwrite DEK-v1's creation timestamp with KEK-v2's creation time.** KeyGen ceremonies and migrations are distinct events.

## 15. Ceremony Pattern C: Software Release or Document Signing Keys

A code-signing key authorizes publishing artifacts trusted by distribution pipelines; an invoice-signing key produces binding document signatures.

### 15.1. Differences from Root CA and KEK

| Property | Digital Signing Key | KEK |
|---|---|---|
| Material | Private/public key pair | Usually symmetric key |
| Primary operation | `Sign`; verifiers run `Verify` | `Wrap/Unwrap` or equivalent |
| Misuse risk | Forging valid signatures for unapproved content | Opening DEKs and indirectly reading data |
| Binding evidence | Public key fingerprint, trust/CA/JWKS, proof-of-possession | Key ID, wrapped-key scheme, dependency inventory |
| Post-rotation | Verifiers may still need old public keys | Legacy data may still need old KEKs to Unwrap |

### 15.2. Before Handing Over a Signing Key to a Signer

Generating the private key in an HSM alone does not secure the signer:

- Release systems must sign only approved **artifacts, release manifests, or canonicalized invoice bytes**.
- Approvals must bind **exact digests and artifact identities**; never let callers submit arbitrary digests for blind signing.
- Public keys/certificates reach verifiers via a **trusted source**.
- Key ID, algorithm, and certificate KU/EKU match purpose.
- Signer IAM grants only `Sign` on required keys, never `Export/Destroy`.
- Audits record requester, digest reference where appropriate, approval, key ID, and result; never log private keys.

A **non-exportable** HSM key can still be abused as a **signing oracle** if the signing endpoint is compromised. That is a post-ceremony risk requiring continuous key-usage policy enforcement.

### 15.3. Never Share One Private Key Across Multiple Trust Domains

Separate **code signing**, **JWT signing**, **invoice signing**, and **CA signing** by purpose. A key supporting a signing algorithm at the primitive level is not automatically permitted across every business function. Reuse widens compromise impact and complicates rotation/trust management.

## 16. Backups, Recovery Key Shares, and Restore Drills

Ceremonies often establish **recovery readiness**; understand precisely what material is backed up:

- Key object metadata and policies/configs.
- Key material as an HSM/KMS-supported **wrapped/backup blob**.
- Controlled M-of-N key-recovery shares.
- Public keys/certificates/CSRs and key inventory (non-secret).
- Dependent wrapped DEKs and data ciphertexts.

### 16.1. Backup Success Does Not Guarantee Restore Success

A backup file existing on disk does not prove data can be decrypted. Ceremonies should mandate a **restore drill** in a protected test environment:

1. Verify backup provenance and restore authorization policy.
2. Restore exact material or key handle/mapping per provider/HSM.
3. Verify key algorithm, attributes, and scope usability.
4. Test unwrapping a **test DEK** and decrypting a **test ciphertext** with stored nonce/AAD/tag.
5. Verify private signing keys can sign a test payload and Verify under the matching public key, if applicable.
6. Confirm unauthorized principals remain denied.
7. Revoke temporary privileges, purge test data per policy, and record evidence.

Never run restore drills against **unauthorized production plaintext**. Importing secrets into a different HSM may also alter the security boundary and requires explicit approval.

### 16.2. M-of-N and Real Independence

Shareholders may use **separate smartcards/tokens and individual PINs**, physically separated vaults, or HSM equivalents.

Pitfalls to avoid:

- Five cards held by one person in one safe → destroys independence despite claiming 3-of-5.
- Shares photographed during the ceremony → bypasses the cryptographic quorum unexpectedly.
- Backup blobs lacking version/provider metadata → restore cannot identify the right key.
- Recovery keys guarded by a shared password sent over chat → split knowledge becomes theater.
- Not realizing a backup holds the **same old material** → wrongly resets key age on restore.

### 16.3. Destroying Key Shares and Backups

When retiring/destroying keys, account for **all copies and recovery media**. Deleting a key object from one HSM partition does not necessarily purge backup blobs, replicated material, or smartcard shares.

Conversely, **destroying recovery tokens too early** can permanently block recovery while data must still be retained. Destruction workflows need complete inventories and authorized approvals.

## 17. Activation, Cryptoperiod, and Rotation After a Ceremony

A ceremony concludes within the scope of **KeyGen + custody/evidence**; activating the key for production Encrypt/Sign/Unwrap can be a **separate change**.

### 17.1. Distinguishing Key Timestamps

| Timestamp | Meaning | Must Not Confuse With |
|---|---|---|
| `keyObjectCreatedAt` | Provider allocates key management object | Always when material was generated |
| `materialGeneratedAt` | HSM/CSPRNG generates material with evidence | Import/restore date |
| `inventoryRegisteredAt` | Inventory first records key | Proof KeyGen just happened |
| `ceremonyCompletedAt` | Ceremony steps and sign-off finish | Production activation date |
| `activatedAt` | Key authorized for use per purpose/policy | Material creation timestamp |
| `firstObservedUseAt` | First logged valid cryptographic operation | Absolute first use if audits had gaps |
| `stopNewUseAt` | Halt creating new ciphertexts/signatures/MACs | Key destruction date |
| `destroyedAt` | Material confirmed destroyed per provider/procedure | Date an IAM grant was revoked |

### 17.2. Cryptoperiods Do Not Start Identically for Every Policy

If policy governs **material age**, it may count from `materialGeneratedAt`. If policy governs **originator usage duration**, it may rely on `activatedAt` and `stopNewUseAt`.

**Originator-use period**: window permitting generation of new ciphertexts/signatures/MACs.

**Recipient-use period**: window needed to process/decrypt/verify historical outputs.

Never mark a key "expired" and disable all operations while data retention remains unassessed. Setting a provider key to Disabled can block legacy Decrypt calls.

### 17.3. Version Management and Rollback

A ceremony creating key-v2 does not automatically move aliases off key-v1. Cutover plans should include:

- Conditional, audited updates to active pointers/epochs.
- New writers recording the **actual key ID/version** in ciphertexts.
- Verifiers trusting new public keys/certificates prior to switching signing keys.
- Legacy decrypt/verify kept operational per policy.
- During rollbacks, never re-enable a compromised key for new use.

**Rolling back an alias does not undo already-written ciphertexts.** Any output encrypted under v2 still needs v2 to decrypt until migrated.

## 18. Ceremony Runbook from Preparation to Handoff

A runbook must be specific enough that everyone knows the **start criteria, actions, expected outputs, stop conditions, and evidence**—never just "create HSM root key."

### Phase A — Request and Approval

1. **Key owner** submits request detailing purpose, threat model, data classification, algorithm/parameter set, lifetime, and blast radius.
2. **Security authority** approves design, HSM/KMS requirements, custody, quorum, and export/backup rules.
3. **Ceremony manager** locks canonical plan version/digest, time window, participant roster, venue, or approved remote setup.
4. Approvers sign off on the **exact plan**, without self-approval by operators where SoD applies.
5. Define **expected device/inventory state**, stop conditions, recovery steps, and emergency contacts.

### Phase B — Environment Preflight

6. Verify operator/custodian/witness identities, granted roles, and independence.
7. Verify HSM/partition/slot, firmware/config, tamper/health state, and RNG source per approved evidence.
8. Verify key type/usage/exportability, KeyGen API/scheme, and policies enforced at creation time.
9. Verify audit sinks, log integrity, request IDs, time synchronization, and evidence checklist.
10. If cards/tokens/shares are used, verify chain of custody and quorum attendance.
11. Witness records **PRE-FLIGHT PASS** or **STOP** with reason.

### Phase C — Execute KeyGen

12. Operator restates key spec, target partition, and upcoming action; verifies plan remained unmodified.
13. If preflight passed, execute **exact KeyGen scheme** per evaluated device/library docs.
14. Record **operation ID/key handle** without printing private/symmetric keys, seeds, or shares.
15. **Readback** metadata: algorithm, size/curve, key usage, sensitivity, exportability, key version, and state.
16. For asymmetric keys, extract public key/fingerprint from a trusted source and bind to handle.
17. If outcome is uncertain, **pause and reconcile**; never blindly retry KeyGen without confirming prior outcome.

### Phase D — Protect and Validate

18. Execute backup/escrow per HSM/provider rules; if unbackupable, explicitly record accepted recovery policy.
19. Test usability via **test keys or controlled test operations** per purpose. Never use production plaintext as proof.
20. Confirm the key lacks unauthorized grants and is not selected for production traffic while PRE_ACTIVE.
21. Register key/material version, provenance, creation time, provider handle, and owner in inventory.
22. Verify fingerprint/CSR/trust publication plan for key pairs; verify DEK/KEK scheme for wrapping keys.

### Phase E — Sign-Off and Handoff

23. Operator records outcome, deviations, event IDs, revoked temporary grants, and exact key state.
24. Witness/auditor confirms steps directly observed; participants sign off per workflow.
25. Key owner receives key inventory record, cryptoperiod, activation plan, and recovery/rotation plan.
26. Archive evidence per retention and access policy; close privileged/temporary sessions.
27. If downstream steps remain (CSR issuance, cert publication, alias cutover), **never equate ceremony completion with production activation**.

### 18.1. Decision Gates

```mermaid
flowchart TD
    START["Request + approved canonical plan"] --> PPL{"Participants / approvals valid?"}
    PPL -->|"No"| STOP["STOP + audit + notify"]
    PPL -->|"Yes"| HSM{"HSM/entropy/attributes/audit pass preflight?"}
    HSM -->|"No"| STOP
    HSM -->|"Yes"| GEN["KeyGen inside approved boundary"]
    GEN --> RESULT{"Outcome determinable?"}
    RESULT -->|"No"| RECON["INDETERMINATE: reconcile KeyGen events"]
    RECON --> STOP
    RESULT -->|"Yes"| READ["Readback metadata/key ID, check purpose"]
    READ --> MATCH{"Matches plan?"}
    MATCH -->|"No"| STOP
    MATCH -->|"Yes"| BACK["Backup/restore/test per policy"]
    BACK --> LOG["Inventory + signed evidence"]
    LOG --> PRE["PRE_ACTIVE / await separate activation"]
```

**Never make deleting a newly created key an automatic step in every STOP branch.** If a key might have been created, investigate ownership, state, and handle orphaned material under proper authorization/approvals.

## 19. Secret-Free Ceremony Plan Template

**Design-level** YAML example, not vendor-specific HSM or KMS syntax:

```yaml
schemaVersion: 1
planId: "root-kek-generation-2026-014"
planVersion: "3"
planDigest: "<digest-of-canonical-approved-plan>"
environment: "production"
keyOwner: "security-key-management"
purpose: "root-key-wrapping"

keySpec:
  keyClass: "SYMMETRIC"
  algorithm: "AES"
  sizeBits: 256
  usage: ["WRAP_KEY", "UNWRAP_KEY"]
  storageBoundary: "approved-hsm-partition"
  exportPolicy: "NON_EXPORTABLE_EXCEPT_APPROVED_BACKUP_MECHANISM"
  lifecycleAfterCeremony: "PRE_ACTIVE"

device:
  expectedDeviceId: "hsm-device-07"
  expectedPartitionId: "key-root-prod"
  requireTamperFree: true
  requireHealthyRngStatus: true
  requireVerifiedConfig: true

governance:
  minIndependentApprovers: 2
  requireIndependentWitness: true
  prohibitOperatorSelfApproval: true
  approvalExpiresAt: "2026-11-28T14:00:00Z"
  participantsSource: "trusted-identity-and-ceremony-roster"
  requireChainOfCustody: true

preflight:
  keyInventoryNoCollision: true
  auditSinkReady: true
  documentedStopConditions: true
  recoveryPlanApproved: true

evidence:
  recordKeyHandle: true
  recordKeyAttributes: true
  recordProviderEventId: true
  recordRawSecret: false
  recordKeyShares: false
  requireReadback: true
  requireWitnessSignoff: true

postCeremony:
  registerKeyInventory: true
  activateAutomatically: false
  backupPolicy: "approved-hsm-recovery-procedure"
  nextChange: "separately-approved-activation"
```

### 19.1. Warnings on Configuration Fields

A file stating `requireHealthyRngStatus: true` does not prove the RNG is healthy. The system must query **trusted devices/sources** and reconcile status. Likewise, `minIndependentApprovers: 2` matters only if approvals are **authenticated to real identities** and bound to the exact plan.

`exportPolicy` must translate into enforceable, verifiable key attributes: editing a YAML file cannot turn a previously exported key into "never left the HSM."

### 19.2. Key-Type-Specific Plan Fields

For a **root CA**, include certificate profile, trusted public-key distribution, and offline signing policy.

For a **KEM key**, include algorithm/parameter set, public key authentication, and Decapsulate permissions.

For a **KEK**, include Wrap/Unwrap scheme, DEK inventory, backup/restore, and migration.

For **code signing**, include approved artifact/manifest policy, supply-chain provenance, verifier trust, and key separation.

Never reuse an AES wrapping key profile to create an ECDSA private signing key simply because both operations are called "KeyGen."

## 20. Ceremony Minutes and Secret-Free Evidence

An audit record might look like:

```json
{
  "eventType": "KEY_GENERATION_CEREMONY_COMPLETED",
  "planId": "root-kek-generation-2026-014",
  "planDigestRef": "approved-plan-sha256-ref",
  "ceremonyId": "ceremony-kg-2026-014",
  "startedAt": "2026-11-28T09:00:00Z",
  "completedAt": "2026-11-28T09:18:00Z",
  "operatorIdentity": "key-operator-prod",
  "witnessIdentities": ["auditor-a"],
  "approvalRefs": ["approval-541", "approval-542"],
  "hsmDeviceId": "hsm-device-07",
  "partitionId": "key-root-prod",
  "keyId": "root-kek-v3",
  "keyAlgorithm": "AES-256",
  "keyPurpose": "WRAP_UNWRAP",
  "keyMaterialOrigin": "GENERATED_IN_HSM",
  "lifecycleState": "PRE_ACTIVE",
  "exportPolicyVerified": true,
  "readbackResult": "PASS",
  "backupPlanStatus": "RECOVERY_EVIDENCE_RECORDED",
  "providerOperationId": "hsm-event-1789",
  "result": "SUCCESS",
  "secretMaterialLogged": false
}
```

**This is a sample JSON schema**; IDs and timestamps are illustrative. Never trust a `secretMaterialLogged: false` flag if the admin host ran a terminal/session recorder capturing raw shares. Real assurance comes from **output controls, DLP, role separation, environment hardening, and audit reviews**.

### 20.1. Classifying Evidence

| Category | Examples | Should It Be Retained? |
|---|---|---|
| **Public/non-secret** | Public key, key ID, algorithm, version | Yes, per inventory rules |
| **Restricted metadata** | Participant identities, HSM serial, device/tenant mapping, operation IDs | Yes, with access controls and retention |
| **Sensitive governance** | Signed approvals, custodian handovers, recovery locations | Yes, with tightly restricted access |
| **Secret material** | Raw private key, AES KEK, RNG seed, HSM PIN, key shares | **Never** place in minutes/ordinary audits |

A certificate/public key may be public, yet custody details, HSM locations, or recovery procedures can remain **security-sensitive information**.

### 20.2. Sign-Off Does Not Erase Exceptions

If a step deviated from the plan, document the **deviation** explicitly: which step, why, who approved the exception, and assurance impact.

Never alter minutes to claim preflight passed when failures actually occurred. Distinguish **COMPLETED_WITH_EXCEPTION** from **COMPLETED** per organizational standards; if a deviation broke mandatory prerequisites, record **STOP/FAILED** rather than marking success.

## 21. Java 17: Demonstrating Authorization Gates Before Permitting KeyGen

The example below uses **Java 17 records, `Instant`, `Clock`, and a mock HSM port** to illustrate **ceremony control gates**. It performs no real AES/RSA generation and connects to no HSM; **never use it as production operational code**.

Technical goals:

- Accept only a **pre-defined plan** matching purpose/algorithm/device/partition.
- Prevent **operator self-approval**; require **two independent approvers** and a witness distinct from the operator.
- Approvals must match the **plan digest** and remain unexpired.
- Preflight checks for HSM, RNG, key attributes, auditing, and custody must pass before calling the KeyGen port.
- HSM output is checked for **key handle/algorithm/attributes**, without exporting raw key material.
- Real deployments must add **identity validation, durable auditing, idempotency, device attestation, transactions, and policy enforcement**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class KeyCeremonyGateDemo {
    record Plan(
            String planId,
            String approvedDigest,
            String operatorIdentity,
            String expectedDeviceId,
            String expectedPartition,
            String purpose,
            String algorithm,
            Instant validUntil) {}

    // Approvals in this demo represent data ALREADY AUTHENTICATED
    // by a trusted workflow system; callers must never forge them.
    record Approval(
            String approverId,
            String planId,
            String approvedDigest,
            Instant validUntil) {}

    record PreflightEvidence(
            String deviceId,
            String partitionId,
            boolean deviceHealthOk,
            boolean rngHealthOk,
            boolean keyPolicyOk,
            boolean auditReady,
            boolean custodyVerified) {}

    record KeyReference(
            String keyId,
            String algorithm,
            String purpose,
            boolean extractable) {}

    // A real HSM port must enforce permissions, KeyGen API,
    // attributes, errors, and idempotency per provider.
    interface KeyGeneratorPort {
        KeyReference generateNonExportableKey(Plan plan);
    }

    // FAKE: creates no raw key, simulates no HSM guarantees.
    static final class FakeHsmPort implements KeyGeneratorPort {
        @Override
        public KeyReference generateNonExportableKey(Plan plan) {
            return new KeyReference(
                    "demo-key-reference-001",
                    plan.algorithm(), plan.purpose(), false
            );
        }
    }

    static KeyReference perform(
            Plan plan,
            List<Approval> approvals,
            String independentWitnessId,
            PreflightEvidence evidence,
            KeyGeneratorPort hsm,
            Clock clock) {

        Objects.requireNonNull(plan);
        Objects.requireNonNull(approvals);
        Objects.requireNonNull(evidence);
        Objects.requireNonNull(hsm);
        Objects.requireNonNull(clock);

        Instant now = clock.instant();
        if (plan.operatorIdentity().isBlank()
                || plan.approvedDigest().isBlank()
                || !now.isBefore(plan.validUntil())) {
            throw new SecurityException("Invalid or expired plan");
        }
        if (!"ROOT_KEY_WRAPPING".equals(plan.purpose())
                || !"AES-256".equals(plan.algorithm())) {
            throw new SecurityException("Key purpose/spec not approved");
        }
        if (independentWitnessId == null
                || independentWitnessId.isBlank()
                || independentWitnessId.equals(
                        plan.operatorIdentity())) {
            throw new SecurityException("Independent witness required");
        }

        long independentApprovals = approvals.stream()
                .filter(a -> a.planId().equals(plan.planId()))
                .filter(a -> a.approvedDigest()
                        .equals(plan.approvedDigest()))
                .filter(a -> now.isBefore(a.validUntil()))
                .map(Approval::approverId)
                .filter(id -> !id.equals(plan.operatorIdentity()))
                .distinct()
                .count();
        if (independentApprovals < 2) {
            throw new SecurityException(
                    "Two independent approvals required");
        }

        if (!evidence.deviceId().equals(
                    plan.expectedDeviceId())
                || !evidence.partitionId().equals(
                    plan.expectedPartition())
                || !evidence.deviceHealthOk()
                || !evidence.rngHealthOk()
                || !evidence.keyPolicyOk()
                || !evidence.auditReady()
                || !evidence.custodyVerified()) {
            throw new SecurityException(
                    "Preflight did not pass");
        }

        // Do not call HSM before gates PASS.
        KeyReference created = hsm.generateNonExportableKey(plan);
        if (created == null || created.keyId() == null
                || created.keyId().isBlank()
                || !created.algorithm().equals(plan.algorithm())
                || !created.purpose().equals(plan.purpose())
                || created.extractable()) {
            throw new IllegalStateException(
                    "Readback conflicts with approved plan");
        }

        // Production: must persist audit and PRE_ACTIVE registry,
        // handling the state where KeyGen succeeded yet audit failed.
        return created;
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T09:00:00Z"),
                ZoneOffset.UTC);

        Plan plan = new Plan(
                "ceremony-2026-014",
                "approved-plan-digest-ref",
                "operator-01",
                "hsm-07", "partition-root-prod",
                "ROOT_KEY_WRAPPING", "AES-256",
                Instant.parse("2026-11-28T14:00:00Z"));

        List<Approval> approvals = List.of(
                new Approval("security-approver-01",
                        plan.planId(), plan.approvedDigest(),
                        Instant.parse("2026-11-28T12:00:00Z")),
                new Approval("key-owner-02",
                        plan.planId(), plan.approvedDigest(),
                        Instant.parse("2026-11-28T12:00:00Z")));

        PreflightEvidence evidence = new PreflightEvidence(
                "hsm-07", "partition-root-prod",
                true, true, true, true, true);

        KeyReference reference = perform(
                plan, approvals, "witness-03",
                evidence, new FakeHsmPort(), clock);

        System.out.println("Key reference: " + reference.keyId());
        System.out.println("Algorithm: " + reference.algorithm());
        System.out.println("Extractable: " + reference.extractable());
        // No raw secret exists to print.
    }
}
```

### 21.1. Why Is This Demo Not a Real Ceremony?

| Demo Component | Real-World Requirement |
|---|---|
| `Approval` records | Workflow authenticating real identities, permissions, revocation status, and canonical plan digest |
| String `independentWitnessId` | Independent identity verification and proof the witness actually observed |
| `PreflightEvidence(true,...)` | Reconciling HSM/audit/entropy/firmware state from trusted sources |
| `FakeHsmPort` | Real provider/HSM implementation executing KeyGen and protecting material |
| `KeyReference.extractable()` | HSM enforcing and returning trustworthy metadata about key attributes |
| Return from `perform` | Durable stateful workflow, tamper-evident auditing, inventory, and distributed error handling |

No boolean inside an app can force a physical HSM key to be non-exportable if the key object was created wrongly. Proper **approval semantics, quorums, and KeyGen device boundaries** must be enforced externally to this code.

### 21.2. How Does Java SecureRandom Differ from HSM KeyGen?

To contrast, here is a Java 17 example generating an AES key in application memory:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class LocalAesKeyGenExample {
    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, new SecureRandom());
        SecretKey key = generator.generateKey();

        // Never print getEncoded(), never log raw keys.
        System.out.println("Algorithm: " + key.getAlgorithm());
        // This example does NOT perform an HSM ceremony,
        // does NOT guarantee the key is non-exportable,
        // and is NOT an option for production root KEKs.
    }
}
```

This is **local KeyGen via JCA**, not an in-HSM key-creation API. Even with `SecureRandom`, secret bytes can appear in heap/provider memory and require memory/log/dump controls. When a non-exportable HSM key is required, use an approved HSM/KMS path rather than generating in the app first and labeling it "safely created in HSM."

## 22. Incidents During a Ceremony: Halt, Contain, and Handle Evidence

Not every incident means key material leaked. Yet when **assurance cannot be proven**, the ceremony must not proceed normally.

### 22.1. Scenario A — HSM Health/RNG Check Fails

**Signs:** device reports a failure or operator cannot obtain trustworthy health status per plan.

**Actions:**

1. Do not run new KeyGen or activate unverified keys.
2. Preserve event IDs, device status, and participant identities—but **never extract seeds/secrets** to "debug."
3. Engage authorized HSM/vendor/security personnel per procedure.
4. Resume only once preflight passes or under a **newly approved plan**; never disable health checks to force key creation.

### 22.2. Scenario B — KeyGen Times Out with Unknown State

**Signs:** client times out after sending a request to the HSM.

**Actions:** keep the operation ID, reconcile inventory/key handles/provider audits, and mark **INDETERMINATE** until resolved. Never blindly retry under the same label assuming failure; an unrecorded key object may already exist.

### 22.3. Scenario C — Photo/Video Captures a Key Share

**Signs:** smartcard PIN, key share, or raw key appears on a recorded screen, temp file, or clipboard.

**Actions:** halt distribution of the file/device, preserve forensic evidence per incident process, and treat the **secret as potentially compromised**. Where compromise is plausible, replace affected shares/keys, trust bindings, and impacted data. **Deleting the photo does not revoke copies that left controlled custody.**

### 22.4. Scenario D — Key Created with Wrong Exportability/Purpose

**Signs:** readback shows `extractable=true` despite the plan demanding non-exportable, or mismatched key type.

**Actions:** do not activate the key and do not alter minutes; log the deviation and evaluate the created object. Depending on HSM mutability, you will likely **generate a new key** with proper attributes and retire/destroy the faulty key under approval.

### 22.5. Scenario E — Plan Modified or Missing Independent Participant

If the operator uses a secondary account for a second approval, or modifies the plan post-approval, SoD has broken. Halt immediately, audit identity/workflow controls, and fix permissions. Never treat "two approval rows" as proof of two independent people.

### 22.6. Scenario F — Signs of Key Abuse After the Ceremony

A properly generated HSM signing key can still sign fraudulent payloads if the service endpoint lacks object/business authorization. Actions:

- Revoke compromised Sign grants/sessions and isolate the workload.
- Gather key ID, action, timestamps, signing request IDs, and approval history.
- Assess issued signatures and potential trust/key replacement.
- Fix policy gates and negative tests rather than merely re-running the ceremony.

**A ceremony provides stronger assurances for creation and custody; usage policies must still protect operations.**

### 22.7. General Incident Flow

```mermaid
flowchart TD
    DETECT["Detect failure / suspected compromise"] --> HALT["Halt affected step + restrict permissions"]
    HALT --> EVID["Preserve plan, audit, key IDs, chain of custody"]
    EVID --> CLASS{"Key created? Material exposure risk?"}
    CLASS -->|"KeyGen uncertain"| RECON["Reconcile HSM/key inventory, no blind retry"]
    CLASS -->|"Material/trust exposure risk"| CONTAIN["Incident response: replace key, trust, assess outputs"]
    CLASS -->|"Config mismatch only"| PLAN["Adjust plan/attrs with fresh approval"]
    RECON --> REVIEW["Security/key owner review"]
    CONTAIN --> REVIEW
    PLAN --> REVIEW
    REVIEW --> NEXT{"Cleared to proceed?"}
    NEXT -->|"No"| RETIRE["Retire/cleanup per policy, audit"]
    NEXT -->|"Yes"| NEW["Execute approved plan, re-run preflight"]
```

## 23. Case Study: Root KEK Ceremony and Restore Risks

An enterprise stores years of customer data with envelope encryption. One **root KEK** inside an HSM protects branch KEKs, which protect millions of DEKs. Security runs a ceremony to generate a new root KEK.

### 23.1. Initial Design

- Key owner approves **root wrapping** purpose, cryptoperiod, and dependent data.
- Security authority selects HSM partition, custodian quorum, and non-exportable policy.
- Operator executes KeyGen, receiving only the key handle, and verifies attributes.
- Witness confirms preflight, KeyGen event, and sign-off.
- Backup/recovery uses HSM-designed mechanisms without writing raw KEKs to documents.
- New root KEK remains **PRE_ACTIVE** until migration/activation plans are approved.

### 23.2. Latent Incident

The backup plan stated "recovery blob saved," yet nobody ever **tested restoring** into a controlled environment. Two years later, an HSM fails. The recovery blob cannot be loaded because a security-domain key is missing or a custodian card was destroyed. The root KEK is unrecoverable despite previous ceremony minutes reading "backup completed."

### 23.3. Lessons and Remediation

A successful ceremony must deliver **restore assurance**, not merely **backup file exists**:

1. Record **format/provider/version** and dependencies of the recovery mechanism.
2. Protect custodians, shares, and chain of custody; plan personnel turnover and card replacement.
3. Run periodic **restore drills** with test data under proper permissions without exposing raw keys.
4. Keep key/version mappings and verify **unwrapping/decrypting a test DEK** via the recovery path.
5. On HSM/firmware upgrades, verify compatibility with recovery artifacts.
6. Before destroying an old root KEK, verify zero dependent branch KEKs/DEKs/backups remain.

This balances **confidentiality** and **availability**: you cannot solve key loss by scattering raw root KEKs everywhere, nor eliminate leak risk by wiping every recovery path while data still requires retention.

## 24. Anti-Patterns: Ceremonies That Create False Security

| Anti-Pattern | Why Dangerous | Proper Practice |
|---|---|---|
| Calling a KeyGen API once and naming it a "ceremony" | Lacks evidence of authority, personnel, device, and custody | Approved plan, preflight, readback, evidence, and sign-off |
| Two people in the room yet one holds all admin PINs/shares | Dual control/split knowledge can be bypassed | Genuine privilege separation and enforced quorums |
| Two approval accounts belonging to the same human | Lacks independence | Identities/roles from trusted IdP, enforced SoD |
| Manually splitting a private key into two text halves | Not evaluated secret sharing | HSM-supported recovery/threshold schemes |
| Photographing private keys or key shares for the minutes | Minutes become a secret leakage vector | Record key ID, attributes, public fingerprint, event IDs |
| Generating root KEK with `Random`/time/PID | Key is predictable | Policy-compliant CSPRNG/HSM KeyGen |
| Claiming a clean histogram proves good entropy | Naive checks cannot prove RNG security | Rely on RNG architecture/health/proper evaluations |
| Generating a mandatory non-exportable key in the app then importing it | Secret already existed outside HSM | Generate directly inside HSM boundary per plan |
| Treating non-exportable HSM keys as immune to signing oracles | Principals can still call Sign without authorization | Usage policy, business approvals, IAM, and auditing |
| Skipping device/partition ID verification | Key generated in wrong tenant/HSM | Preflight device identity and expected state |
| Lacking stop conditions | Operator pushes forward despite tamper alarms or wrong plan | STOP/INDETERMINATE branches and fresh approvals |
| Immediately retrying KeyGen after timeout | Can spawn duplicate orphan keys | Reconcile events/handles and idempotency plan |
| Inferring material generation time from certificate issuance | Certificate issuance differs from KeyGen | Separate KeyGen, CSR/certificate, and activation timestamps |
| Pairing an unauthenticated emailed public key with an HSM key | Can bind mismatched private/public keys | Fingerprints and evidence directly from key handle/provider |
| Recording "everything PASS" despite skipping preflight | Falsifies audit integrity | Deviations, witnesses, and honest signed evidence |
| Treating backup blob existence as sufficient | May fail restore in DR | Restore drills and dependency inventory |
| Putting raw KEK into CI/CD secrets for easy deploy | Large key exposure surface | Key handles, HSM/KMS, protected operations |
| Deleting old key right after generating new key | Legacy data may still need Decrypt/Unwrap | Migrate/rewrap/re-encrypt, retention, and verification |
| Rotating KEK and assuming DEKs changed | DEKs and data ciphertexts do not change automatically | Distinguish key hierarchy and migration types |
| Activating key immediately on KeyGen success | IAM/trust/consumers may not be ready | PRE_ACTIVE + separate activation plan |
| Sharing one private key across CA, JWT, and code signing | Compromise spreads across trust domains | Key separation by purpose |
| Keeping ceremony privileges indefinitely | Admin credentials are easy to abuse after event | JIT, timebound grants, revocation, and auditing |
| Lacking key inventory/material versions | Unknown which key protects which data | Provenance, key ID, owner, cryptoperiod, and dependency graph |
| Neglecting snapshot/nonce reuse after DR | May reuse (key,nonce) under AES-GCM | Restore-safe nonce/key strategy |
| Not checking effective KMS/HSM grants after sign-off | Can bypass PRE_ACTIVE or export unintentionally | Effective permissions + negative tests |

## 25. Ready-to-Use Ceremony Checklist

**A. Planning and governance**

- [ ] Defined **purpose, key type, algorithm/parameter set, cryptoperiod, owner, environment, and blast radius**.
- [ ] Approved plan version/digest, expiration, and authorized approvers.
- [ ] Operator, custodian, and independent witness identities verified.
- [ ] SoD, dual control, or M-of-N matched to risk—not merely two accounts of the same person.
- [ ] Threat model, stop conditions, and handling for indeterminate KeyGen results defined.
- [ ] Checked whether ceremony must meet specific contractual/PKI/compliance standards and verified exact scope.

**B. Devices, randomness source, and custody**

- [ ] Verified exact HSM/device/partition/security domain, firmware/config, and tamper/health status.
- [ ] Approved RNG/CSPRNG/DRBG method with appropriate evidence without logging seeds.
- [ ] Key export/sensitive/usage attributes applied at creation and readable via readback.
- [ ] No out-of-design backup/export paths; root secrets never printed onscreen or logged.
- [ ] Smartcards/shares/tokens inventoried, tamper-sealed, and chain of custody clear.
- [ ] Remote/cloud KMS ceremonies clearly separate **what the provider asserts** from **what the operator directly witnessed**.

**C. KeyGen and readback**

- [ ] KeyGen runs only after preflight PASS and valid approvals.
- [ ] Recorded operation/request ID, key ID/handle, algorithm, material origin, key attributes, and timestamps.
- [ ] Never exported raw private/symmetric keys merely to prove key creation.
- [ ] Public key/fingerprint/CSR accurately bound to key handle for key pairs.
- [ ] Any KeyGen timeout/partial result reconciled prior to retry.
- [ ] Key placed in **PRE_ACTIVE** or approved usage state, never implicitly live for production.

**D. Backups, recovery, and lifecycle**

- [ ] Backup/escrow (if needed) uses approved provider/HSM schemes without exposing raw secrets.
- [ ] Restore drill executed with test data verifying exact key/algorithm/attributes.
- [ ] Plans for custodian turnover, DR region/backup compatibility, and quotas/availability.
- [ ] Key inventory holds owner, key ID/version, key generation time, provenance, policy, and dependencies.
- [ ] Separate plans for activation, cryptoperiod, key usage, trust publication, and rotation.
- [ ] Old keys retired/destroyed only after checking dependent ciphertexts, wrapped DEKs, certificates, and backups.

**E. Audit and sign-off**

- [ ] Minutes record roles/identities, plan ID/digest, device ID, key handle, timestamps, and outcomes.
- [ ] Logs/evidence protected against tampering/deletion, with access control and retention.
- [ ] Never recorded raw DEKs/KEKs, private keys, seeds, HSM PINs, or key shares.
- [ ] Witness attested strictly to observed steps; deviations/exceptions stated honestly.
- [ ] Temporary privileges revoked; key handed over to owner/activation controller.
- [ ] Unfinished items marked **PENDING** rather than labeling the entire lifecycle COMPLETED.

## 26. Self-Check Questions

**1. Does a key generation ceremony differ from calling `KeyGenerator.generateKey()`?**  
Yes. KeyGen creates key material; a ceremony adds **authorization, device boundaries, custody, checks, independent personnel, and evidence** when higher assurance is required.

**2. Is a manual ceremony needed for every TLS session key or per-object DEK?**  
Not normally. Generate/derive them via **CSPRNG/KMS or standard protocols** with proper policies and audits. Manual ceremonies fit keys with high impact and higher assurance needs.

**3. Why is a non-exportable HSM key insufficient on its own?**  
Because a principal can still abuse **Sign, Decrypt, or Unwrap** permissions if granted too broadly. Non-exportable protects material from one class of export; it does not replace business authorization.

**4. If two people both hold copies of the full master key, is that split knowledge?**  
No. Each person holds the entire secret; true splitting requires a designed threshold scheme or HSM-enforced quorum.

**5. Does a 2/3 approval in ticketing equal M-of-N cryptographic secret sharing?**  
No. Approvals govern human decisions; cryptographic thresholds govern key-material use/recovery per scheme.

**6. Should HSM PINs or key shares be recorded in ceremony minutes for easier auditing?**  
No. Audits need metadata and action evidence, not raw secrets. Minutes holding secrets become another critical key vault and can defeat the ceremony's purpose.

**7. When an HSM KeyGen times out, should the operator immediately rerun the same command?**  
Not by default. The key may already exist. **Reconcile key handles/audits/operation IDs**, marking INDETERMINATE if unclear to avoid orphan keys.

**8. When creating a private signing key, can the public key be published?**  
Yes, when aligned with use case and policy; yet you must **authenticate the source and bind** the public key/fingerprint to the HSM private key via evidence. A public key does not prove issuer identity by itself.

**9. A CA certificate has `notBefore` today; does that guarantee the private key was generated today?**  
No. Key material generation time and certificate issuance/validity are separate events. An existing key can be reused across new certificates if policy permits.

**10. Why is generating a root KEK with time-based seeding and AES-256 insufficient?**  
Time is predictable and lacks sufficient entropy. **AES key length cannot cure a weak generation source.**

**11. Does an HSM succeeding on KeyGen API prove the RNG is always healthy?**  
Do not infer solely from API success. You need health/operational evidence and environment-appropriate generation evaluation.

**12. Does a completed key ceremony mean the key is already Active in production?**  
No. The key may be **PRE_ACTIVE**, awaiting IAM grants, trust distribution, policy review, and controlled cutover.

**13. Does the existence of a backup blob prove a key can be restored?**  
No. Key shares, security-domain material, permissions, or provider compatibility may be missing. Run a **restore drill** with test data.

**14. When rotating a KEK, are old DEKs automatically regenerated?**  
No. **Rewrapping DEKs** changes the wrapping layer without altering raw DEKs; changing DEKs requires generating fresh material and re-encrypting per design.

**15. Should an old root KEK be destroyed right after creating a new root KEK?**  
Not while dependent branch KEKs/DEKs/ciphertexts/backups remain. Inventory, migrate, check retention, and test recovery before destruction.

**16. In cloud KMS, can an operator prove they directly observed the HSM's physical entropy source?**  
Usually not when interacting solely via APIs. Report **provider assertions, metadata, and observation limits** accurately without fabricating direct evidence.

**17. If a key share is caught on video, is deleting the video sufficient?**  
No. Copies may exist; assess compromise scope and handle shares/keys per incident response.

**18. Does a key ceremony's goal involve operator accountability?**  
Yes. Operators **execute** per plan and record evidence, while key owners/security authorities **decide/approve** purpose, risk, and permissions; witnesses/custodians add independent checks.

**19. If original generation time is lost during an import, can you set `materialGeneratedAt=importedAt`?**  
No. Only the import time is certain; generation time must remain **UNKNOWN** if evidence is missing.

**20. Why is reading "KeyGen succeeded" in a log insufficient?**  
Because you have not verified key attributes, device/partition, usage permissions, backup/recovery, inventory, approval evidence, and end-to-end functional operation per purpose.

## 27. Quick Glossary and Conclusion

| Term | Meaning |
|---|---|
| **Key generation ceremony** | Controlled key-creation workflow governing people, devices, permissions, evidence, and post-checks |
| **KeyGen** | Operation generating key material/key pair under an algorithm |
| **Entropy source** | Physical/system source supplying unpredictability to seed an RNG/DRBG |
| **CSPRNG / DRBG** | Cryptographic pseudorandom generator / deterministic random bit generator |
| **HSM/KMS** | Device/service protecting keys and executing key-management operations per capability |
| **Key custodian** | Person/mechanism holding key-recovery shares or recovery authority |
| **Dual control / SoD** | Multi-party execution control; separation of duties reducing conflicts/excessive rights |
| **Split knowledge / M-of-N** | Splitting secrets/recovery rights by design with a minimum threshold |
| **Chain of custody** | Evidence trail showing who held/transferred devices, tokens, shares, and seal state |
| **Non-exportable** | Attribute restricting key-material export per API/design; does not eliminate permission abuse |
| **Key provenance** | Origin/history trail of KeyGen, import, restore, or replication |
| **Key inventory** | Catalog of key IDs/versions, owners, algorithms, lifecycles, dependencies, and evidence |
| **PRE_ACTIVE** | Key created/imported yet not yet permitted for new-use per policy |
| **Originator-use period** | Window during which a key may create new ciphertexts/signatures/MACs |
| **Recipient-use period** | Window during which a key remains needed to Decrypt/Verify historical outputs |
| **KEK/DEK** | Key wrapping/protecting DEKs and key encrypting actual data |
| **Rewrap / reencrypt** | Changing DEK wrapping layer / changing DEK and data ciphertext |
| **Readback** | Reading back key attributes, handle, state, and evidence after an operation |
| **INDETERMINATE** | Unable to determine whether KeyGen succeeded; must reconcile |
| **Restore drill** | Controlled exercise proving keys and data can be recovered |

**A key generation ceremony is a governance mechanism with cryptographic elements, not administrative theater.** Its goal is not only creating a strong key, but producing **trustworthy evidence that the key was generated in the right place, by the right people, with the right algorithm and permissions**, uncompromised by the process, recoverable if policy requires, and backed by clear audit history.

A sound flow is **threat model → approved plan → independent roles/quorum → HSM/entropy preflight → KeyGen → attribute readback → custody/backup/restore assurance → inventory/sign-off → separate activation → cryptoperiod and rotation management**. Each step requires **stop conditions, accountable actors, evidence sources, and anomaly handling**.

In **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, a key generation ceremony is merely the lifecycle's starting point. Post-KeyGen, the system must still guard **Encrypt/Decrypt/Wrap/Unwrap/Sign/Decapsulate rights**, manage DEKs/KEKs, public-key trust sources, nonces/AEAD, usage policies, auditing, and historical readability. A ceremony proves valuable when **assurances are accurately scoped, evidence is verifiable, and key material remains safely controlled from creation through destruction**.
