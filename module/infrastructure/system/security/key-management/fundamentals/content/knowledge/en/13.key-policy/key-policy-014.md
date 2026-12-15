# Mapping policy to control: Turning key management policies into enforceable and auditable controls

> **Chapter:** Key policy  
> **Lesson:** Mapping policy to control  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation through revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key-protection systems.

## 1. Opening scenario: Having a policy yet still leaking keys

An enterprise writes a policy document:

> "Production data encryption keys must be securely protected, access-restricted, periodically rotated, and fully logged."

Yet in practice:

- A Java service can call `Decrypt` on every company KMS key.
- Decrypted DEKs are written into application error logs.
- CI/CD deploys key resources lacking owners or rotation policies.
- A KMS alias flips to a new key while millions of old wrapped DEKs remain uninventoried.
- KMS admin logs exist but expire after days, and nobody watches alerts.
- When a private signing key is suspected leaked, no runbook details which keys, certificates, sessions, and evidence must be revoked or preserved.

Thus **the policy exists**, yet technical and operational components **do not compel compliance**. The gap between "keys must be protected" and verifiable configs, tests, logs, and approvals is the problem of **policy-to-control mapping**.

**Mapping policy to control** translates each policy requirement into one or more **controls** having clear:

1. **Target and scope**: which keys, environments, and roles.
2. **Observable/measurable expected behavior**.
3. **Enforcement points**: KMS/HSM, IAM, applications, IaC, CI/CD, registries, or human workflows.
4. **Testing methods** and clear pass/fail conditions.
5. **Audit evidence** and change history.
6. **Accountable owner** and drift remediation plan.
7. **Exceptions** with expiry, risk tier, and approver.

The goal is not maximizing checkboxes, but ensuring critical security requirements have **genuinely operating controls**, exposing gaps, and assigning remediation owners.

### Learning objectives

After this lesson, you can:

- Distinguish **policy**, **standard**, **baseline**, **procedure**, **technical control**, **evidence**, and **test**.
- Classify controls into **preventive**, **detective**, **corrective/recovery**, and **compensating**.
- Design a traceability matrix `policy -> risk -> control -> enforcement -> test -> evidence -> owner`.
- Map requirements for key generation, entropy, key sizes, DEK/KEK, KMS/HSM, IAM, rotation, storage, revocation/destruction, and auditing into concrete safeguards.
- Spot limitations of controls relying solely on naming, tags, alerts, or periodic reports.
- Write Java 17 examples enforcing key policy during key usage.
- Build negative test cases, drift detection, exception governance, and control effectiveness proof.

---

## 2. From policy prose to verifiable behavior

### 2.1. Six concepts never to conflate

| Concept | Purpose | Example in key management |
|---|---|---|
| **Policy** | States organizational risk decisions/mandates: *what must be done*. | "Production private signing keys must never be exported in plaintext." |
| **Standard** | Mandates specific technical selections or conventions. | "New signing keys use parameter sets and algorithms approved by Crypto Policy." |
| **Baseline** | Consistent minimum configuration for a class of systems. | "Production KMS requires admin API auditing, least-privilege IAM, and policy-compliant deletion delays." |
| **Procedure / runbook** | Instructions on *who does what, in what sequence* in a situation. | "Workflow to rotate signing keys and halt issuance under old keys." |
| **Control** | Concrete safeguard preventing, detecting, or remediating a risk. | "HSM blocks private key export; IAM grants `Sign` only to identified workloads." |
| **Evidence / test** | Proves a control is configured and **actually works**. | "Non-exportable key spec, IAM evaluation, API deny tests, period audit events." |

A written document is **evidence that a policy exists**, not evidence the system **complies with** that policy. Similarly, a green dashboard means little unless you know **data sources, coverage, latency, and verification methods**.

### 2.2. Policy is often abstract; controls must be concrete

Policy example:

> "Only authorized services may use production data encryption keys."

To verify, you must specify:

- Which principal is **authorized**? In which environment, tenant, and account?
- Does **using keys** cover `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt`, `DescribeKey`, or a subset?
- Are **data keys** DEKs, KEKs, or both?
- Are rights enforced in IAM/KMS policy, applications, or gateways?
- Where is cross-tenant access denied?
- Are unauthorized KMS policy edits detected?
- Which test proves workload A cannot use tenant B's key?

A complete mapping might look like:

```text
Policy clause : KP-AUTH-01
Risk          : Cross-tenant decrypt / key abuse
Control       : IAM/KMS deny-by-default + tenant-bound authorization
Enforcement   : Workload identity + key resource + encryption context
Test          : Workload A attempts Decrypt on B's key -> DENIED
Evidence      : KMS policy snapshot, negative test, audit event
Owner         : Platform Security + Service Owner
Response      : Alert, revoke privilege, review blast radius
```

**Control names must describe testable behavior**, not generic labels like "AES security," "access management," or "ISO compliance."

### 2.3. Ask "when policy is violated, what happens?"

If policy says "DEKs must be generated securely" yet the control is just a wiki page advising developers to use `SecureRandom`, if a developer calls `java.util.Random`, does the system block it?

- Wiki only: **guidance/training**, not technical enforcement.
- CI rules + unit tests banning `Random` in keygen paths: **preventive control** during build, though bypasses may remain.
- Runtime allowing only approved KMS `GenerateDataKey`: **preventive control** at runtime.
- Detecting newly created DEKs lacking provenance: **detective control**.
- Discovering weak DEKs, minting new DEKs, and re-encrypting: **corrective control**.

Many requirements need **layered controls** rather than a single rule.

---

## 3. Classifying controls by timing and function

### 3.1. Preventive, detective, corrective, and compensating

| Category | When does it act? | Examples in key management | Limitations |
|---|---|---|---|
| **Preventive** | Before/at the moment a violation occurs. | IAM denies out-of-scope `Decrypt`; HSM blocks private key export; CI blocks banned algorithms. | Can be misconfigured, bypassed via alternate paths, or fail open. |
| **Detective** | Spots violations, drift, or suspicious behavior. | Alerts on KMS policy drift, export attempts, or overdue cryptoperiods. | Post-event detection; does not prevent initial impact. |
| **Corrective / recovery** | Acts post-detection to contain impact and recover. | Revoke grants, rotate DEKs, re-encrypt data, run DR drills, restore audits. | Cannot recall data already exfiltrated externally. |
| **Compensating** | Reduces risk when primary control is temporarily infeasible. | For legacy HSM lacking a feature: multi-party approvals, network isolation, heightened auditing, scoped expiry. | Requires risk acceptance; not inherently equal to primary control. |

One control can span categories depending on use. For example, collecting audit logs supports **detection**, while protecting and retaining them supports **forensics**. Yet **enabling logging** does not automatically mean **effective monitoring exists**.

### 3.2. Automated vs. controlled manual controls

**Automated:**

- KMS policies denying `Decrypt` to invalid principals.
- Key management APIs rejecting export on non-exportable keys.
- CI rejecting IaC lacking owner, key purpose, or deletion protection.
- Periodic inventory scanners flagging ownerless keys.
- Alerts on key policy edits outside maintenance windows.

**Controlled manual:**

- Reviewing and approving key policy exceptions.
- Governance boards approving root CA/certificate rotations.
- Signing off re-encryption plans for sensitive data.
- Executing key/backup restore drills.
- Assessing impact after a signing key compromise.

**Never dismiss manual controls as useless.** High-impact decisions—destroying keys, escrow, BYOK, or revoking signing keys—often require two-person approval. Still, assign accountable owners, forms, evidence, and SLAs.

### 3.3. One policy can need many controls; one control can serve many policies

For example:

```text
KP-KEY-01 (Key generation)
  -> CT-KEYGEN-01 KMS-generated DEKs
  -> CT-KEYGEN-02 approved CSPRNG fallback
  -> CT-KEYGEN-03 key-provenance inventory
  -> CT-KEYGEN-04 audit GenerateDataKey failures

KP-AUTH-01 (Least privilege)
  -> CT-IAM-01 KMS deny-by-default
  -> CT-IAM-02 app tenant authorization
  -> CT-IAM-03 IAM drift monitoring
```

A single control `CT-IAM-01` can serve **least privilege**, **segregation of duties**, and **tenant isolation**. Support **many-to-many relationships and stable IDs**, rather than forcing every policy into a 1:1 row.

---

## 4. Mapping framework: from requirement to evidence

### 4.1. Seven steps to build a mapping

```mermaid
flowchart TD
    A["1. Identified policy requirement"] --> B["2. Scoped risk / threat / asset"]
    B --> C["3. Measurable control objective"]
    C --> D["4. Preventive / detective / recovery controls"]
    D --> E["5. Enforcement points + owner"]
    E --> F["6. Test cases + evidence"]
    F --> G["7. Monitoring, exceptions, improvement"]
    G -->|"Policy or system changes"| A
```

**Step 1 — Identify policies.** Give every requirement an ID and version instead of fragile page numbers.

**Step 2 — Define risks.** Which threat is mitigated? DEK exposure, signature forgery, HSM export, missing audits, or unrecoverable data?

**Step 3 — Write control objectives.** State observable outcomes, never vague words like "secure."

**Step 4 — Select controls.** Place preventive/detective/corrective safeguards at the layers truly responsible.

**Step 5 — Assign enforcement points and owners.** KMS, IAM, CI, services, SIEM, registries, SRE, or operational workflows.

**Step 6 — Design tests.** Negative tests, unit/integration, IaC plans, KMS simulations, audit reconciliation, and drills.

**Step 7 — Maintain.** Monitor drift, exceptions, metrics, and policy updates as algorithms/platforms evolve.

### 4.2. Columns of a control mapping record

| Column | Content |
|---|---|
| `policyId`, `policyVersion` | Source policy and effective version. |
| `requirementId` | Individual testable requirement clause. |
| `riskId` / `threat` | Mitigated risk. |
| `assetScope` | KMS keys, HSM partitions, DEKs, private keys, backups, or apps. |
| `controlId` | Independent control ID stable across revisions. |
| `controlType` | PREVENTIVE / DETECTIVE / CORRECTIVE / COMPENSATING. |
| `controlObjective` | Target behavior and success criteria. |
| `implementation` | Specific API/policy/IaC/service/approval. |
| `enforcementPoint` | Where compliance is actually enforced. |
| `owner` and `reviewer` | Accountable operators/verifiers. |
| `evidenceSource` | KMS configs, audits, CI artifacts, tests, tickets. |
| `testCaseId` / `expectedResult` | Tests proving effective vs. ineffective behavior. |
| `frequency` | Per request, per deployment, daily, or event-driven. |
| `exceptionId`, `expiresAt` | Approved waiver, scope, and deadline. |
| `coverage` / `status` | Coverage scope, latest verification outcome, timestamp. |

Avoid cramming everything into one flat table in production. Separate `Policy`, `Requirement`, `Control`, `Implementation`, `Evidence`, `Test`, and `Exception` entities linked by immutable IDs.

### 4.3. Mapping completeness

A row containing only:

```text
Policy: Rotate keys
Control: KMS rotation enabled
```

**Is insufficient.** For DEKs stored outside KMS, enabling automatic KMS rotation may only rotate backing key material **inside KMS** without rewrapping DEKs or re-encrypting stored records. Specify **key tier**, **cryptoperiod**, **actions**, **evidence**, **data dependencies**, and real verification tests.

---

## 5. Sample matrix: twelve requirements mapped to controls

The table below is a **design example**; production policies must be approved per organizational needs and current standards.

| Policy requirement | Preventive control | Detective control | Corrective/recovery | Evidence / tests |
|---|---|---|---|---|
| **KP-01. New keys use approved generation sources** | KMS/HSM keygen; approved CSPRNGs | Inventory flags keys lacking origin/provenance | Fix source, mint fresh keys, re-encrypt/reissue as needed | Key creation events, provider metadata, source tests |
| **KP-02. Approved algorithms/key sizes** | Provisioning CI/KMS adapter allowlists | Key and certificate inventory scanners | Migrate, rotate, restrict legacy ops | IaC policy tests, key specs, exception records |
| **KP-03. Private signing keys non-exportable** | Non-exportable keys inside suitable HSM/KMS | Monitor export attempts and policy edits | Disable/revoke, create new key, investigate | Key specs, export-deny tests, audits |
| **KP-04. Least privilege on key operations** | IAM/KMS grants scoped by workload/operation | Policy drift, excessive-permission scans | Revoke grants, rotate creds, audit access | Access evaluations and negative tests |
| **KP-05. Tenant isolation** | App authorization + key resource/context bindings | Cross-tenant denial logs, adversarial tests | Isolate tenants, revoke access, scope data | Tests proving tenant A cannot Decrypt tenant B |
| **KP-06. DEKs wrapped at rest** | Envelope encryption under protected KEK | Schema/data-lineage scans, check wrapped DEKs | Rewrap/re-encrypt and remediate leaked data | Schemas, API tests, encryption context checks |
| **KP-07. Keys have owners and versions** | Provisioning mandates metadata + registry locks | Inventory flags missing owners/versions/drift | Assign owners, reconcile, block invalid creation | Inventory snapshots, reconciliation reports |
| **KP-08. Scoped and timely rotation** | Approved automated scheduled workflows | Cryptoperiod alerts + dependency reports | Tested rotate/rekey/rewrap/re-encrypt | Timelines, version histories, migration tests |
| **KP-09. Compromised keys revoked promptly** | Incident kill switches/permission blocks | SIEM and KMS anomaly signals | Revoke, rotate, reset sessions, forensics | IR runbooks, drills, audit chronologies |
| **KP-10. Controlled key deletion** | Approvals, retention/deletion delays, dependency gates | Alerts on delete scheduling, missing backups | Cancel deletion if possible, restore per policy | Approval tickets, KMS events, DR tests |
| **KP-11. Auditing and abuse detection** | Protect log ingestion and tamper/delete rights | Rules for abnormal Sign/Decrypt and policy changes | Investigate/contain/revoke | Immutable log stores, alert delivery tests |
| **KP-12. Backup/DR preserve key hierarchy** | Encrypted backups + key-version catalogs | Restore dependency and drift checks | Controlled recovery, rekey if needed | DR drills, restore verification, retention |

Some controls provide **defense in depth**; none eliminates 100% of risk alone. Document *residual risk* and fail-open/fail-closed behavior.

### 5.1. Choosing controls by key tier

"Rotate encryption keys" must specify **which tier**:

```text
DEK  : directly encrypts data.
KEK  : protects/wraps DEKs.
HMAC : authenticates requests/messages.
Signing private key: signs data, binds identity.
TLS traffic keys   : keys for transport sessions.
Recovery key       : unlocks recovery paths.
```

Rotating a **KEK** and rewrapping the same DEK does not raise entropy of a **weak DEK**. Replacing a signing key does not automatically sever active TLS sessions. Switching an alias does not necessarily replace key material. Purpose-specific mapping is mandatory.

---

## 6. From policy statements to controls with acceptance criteria

### 6.1. Writing structured requirements

Overly generic:

> "Keys must be secure and rotated regularly."

Mappable statement:

> "In production, enterprise KEKs scoped to `data-encryption` must have a confirmed owner, be generated inside an approved KMS/HSM, restrict `Decrypt/ReEncrypt` by workload identity, follow policy-defined cryptoperiods, and preserve historical ciphertext recoverability via key-version metadata."

Split into requirement IDs:

```text
KP-PROD-01: Approved key origin
KP-PROD-02: Key ownership + inventory
KP-PROD-03: Least-privilege cryptographic operations
KP-PROD-04: Rotation/cryptoperiod
KP-PROD-05: Historical ciphertext recoverability
```

Give each clause distinct measurable criteria rather than overloading one control.

### 6.2. Explicit scope and valid exceptions

Each requirement should specify:

- Scope: production only or all environments?
- Asset classes: KEK, DEK, signing key, HMAC secret, recovery key?
- Required operations: create/sign/encrypt/decrypt/verify/rotate/destroy?
- Deadlines or check cadence.
- Who holds authority to approve exceptions.
- Exception exit criteria and compensating controls.

For example, an old RSA public key might remain **strictly for verifying historical evidence**, while blocking new signatures from its private key version. Runtime controls must inspect **allowed operations**, not merely a `"legacy"` label.

### 6.3. Never substitute generic phrasing for a threat model

KMS key mandates for server-side SaaS differ from end-to-end encrypted apps:

- A SaaS backend may let authenticated workloads invoke KMS `Decrypt`.
- A zero-knowledge app may forbid servers from ever seeing raw DEKs.

Both satisfy "data is encrypted" while having opposite trust models. Mappings must state **who can use keys, where, and how**, not simply that ciphertexts exist.

---

## 7. Attaching controls to the right enforcement points

### 7.1. Defense-in-depth from provisioning to runtime

```mermaid
flowchart TB
    Policy["Approved crypto/key policy"] --> PaC["Policy-as-code / rule catalog"]
    PaC --> CI["CI / IaC guardrails"]
    CI --> Provision["KMS/HSM provisioning"]
    Provision --> Registry["Key inventory + version metadata"]
    Registry --> Auth["Workload identity + IAM/ABAC"]
    Auth --> App["Java service authorization"]
    App --> Crypto["KMS/HSM APIs + AEAD/Sign/MAC"]
    Crypto --> Store["Ciphertext/wrapped DEKs"]
    Provision --> Audit["Audit events"]
    Auth --> Audit
    App --> Audit
    Audit --> Detect["Monitoring + drift + alerts"]
    Detect --> Respond["Runbook / remediation / exception review"]
```

**Enforcement points** must match real capabilities:

- **CI/IaC:** reject non-compliant KMS declarations pre-deployment.
- **Control plane:** restrict who may create, disable, edit policies, or schedule destruction.
- **KMS/HSM data plane:** restrict key usage by principal and operation.
- **Applications:** enforce tenant, purpose, object ID, state, and request authorization.
- **Registry:** block retired key versions and detect metadata drift.
- **SIEM:** catch anomalous usage even if runtime controls are bypassed.

A KMS knowing only key ID and IAM principal **cannot know all business rules**, such as "does this invoice actually belong to merchant X?" Applications/authorization services must enforce that check.

### 7.2. Place controls as close to the risk as possible

Example policy "private signing keys must not be exported":

- **Strong:** generated and held non-exportable inside a trusted HSM where APIs disallow export.
- **Weaker:** app code holds software private keys with a coding convention "don't call `getEncoded`."
- **Detective:** alerts whenever a PEM private key file appears.
- **Corrective:** revoke/replace key when raw private key exposure is suspected.

When policy mandates non-exportability, naming checks or code reviews **do not substitute** for HSM enforcement. Document trust boundaries and provider limits clearly.

### 7.3. Close bypass paths around control points

An enterprise uses KMS for keygen yet lets some services generate DEKs via `java.util.Random`. The control "all keys come from KMS" has a bypass despite a tidy KMS inventory.

Inventory **every key generation and usage path**:

```text
KMS GenerateDataKey
JCA KeyGenerator / SecureRandom
HSM GenerateKey
Import/BYOK
Passphrase-derived KEK
Secrets managers and externally issued keys
```

A control covering 70% of key paths cannot report "100% compliant" system-wide.

---

## 8. Mapping key generation policies to real controls

### 8.1. Policy: new keys require trusted sources

**Requirement KP-GEN-01:**

> "Production DEKs must originate from an approved CSPRNG/KMS/HSM; never seed from timestamps, `java.util.Random`, or static values."

**Controls:**

1. KMS/HSM provisioning allows only approved generation origins.
2. Java crypto helpers use `KeyGenerator`/`SecureRandom` securely in flows permitted local DEK creation.
3. Static analysis/CI flags standard PRNG calls on cryptographic keygen paths.
4. Key creation inventory records `keyOrigin`, `provider`, `keyPurpose`, `creationTime`.
5. Monitor keygen errors, provider entropy failures, and resource anomalies.
6. Upon detecting weak keygen: halt issuance, isolate, regenerate keys, re-encrypt/reissue by impact.

**Acceptance tests:**

```text
Given: service configured to generate DEKs with java.util.Random
When : CI policy gate runs
Then : build fails in workflows requiring cryptographic keygen

Given: app lacks GenerateDataKey permission in production
When : calling KMS GenerateDataKey
Then : API returns AccessDenied and logs an audit event
```

Static analysis carries false positives/negatives; pair build checks with runtime IAM controls.

### 8.2. Policy: permitted key algorithms and key sizes

**Requirement KP-ALG-01:**

> "Newly created keys must use algorithms/parameter sets approved for their purpose and time period."

Controls include:

- Pre-`CreateKey`/`GenerateKey` validation.
- Provider configuration allowlists.
- Inventory scanners verifying `algorithm`, `keyLength`, `parameterSet`, `allowedOperations`.
- Blocking legacy keys from signing or encrypting **new** data when disallowed.
- Scoped, owner- and deadline-bound exceptions for historical verify/decrypt.

**Never implement:** `if (keyBits >= 256) permit`. RSA-3072, AES-256, P-256, and Ed25519 carry very different meanings. Policy engines must understand **algorithm families** and **purposes**.

### 8.3. Policy: key purpose separation

**Requirement KP-PURPOSE-01:**

> "Signing keys must not substitute for DEKs; HMAC keys must not act as AES keys; KEKs are not general-purpose data keys."

Controls:

- Provider key spec/usage attributes where supported.
- API/service-specific operation allowlists.
- KDF domain separation when deriving subkeys from a high-entropy root secret.
- Registry storing `purpose`, `algorithm`, `allowedOperations`.
- Unit/integration tests attempting to decrypt with signing keys and vice versa.

The goal is **forbidding cross-purpose material reuse**, shrinking compromise impact and curbing confused deputy flaws.

---

## 9. Mapping storage and envelope encryption requirements

### 9.1. Requirement: DEKs never stored plaintext alongside data

**Policy KP-STORAGE-01:**

> "DEKs encrypting stored data must be wrapped under protected KEKs; never persist raw DEKs in databases or app logs."

Architecture:

```mermaid
flowchart LR
    RNG["CSPRNG / KMS GenerateDataKey"] --> DEK["Secret DEK"]
    DEK --> AEAD["AEAD encrypts plaintext"]
    AEAD --> C["Ciphertext + nonce + tag"]
    KEK["KMS/HSM KEK"] --> Wrap["Wrap/Encrypt DEK"]
    DEK --> Wrap
    Wrap --> W["Wrapped DEK + key ID/version"]
    C --> DB["Database/object storage"]
    W --> DB
```

**Controls across layers:**

- Preventive: non-exportable KMS KEK per policy; only needed workloads hold `Decrypt`/`ReEncrypt`.
- Preventive: crypto wrappers keep raw DEKs out of serialized DB entities.
- Preventive: database permissions never replace key-unwrap permissions.
- Detective: schema/data-lineage reviews, secret scanning, log redaction checks, orphaned wrapper inventories.
- Corrective: rotate/re-encrypt if raw DEKs leak; rewrap if only the KEK rotates and DEKs stay trustworthy.

**Acceptance tests:**

- Raw keys never appear in DB rows or test log artifacts.
- Ciphertexts decrypt only with matching key ref/version and AAD; wrong contexts fail.
- Unauthorized workloads cannot unwrap DEKs.
- DR restores decrypt valid historical records.

### 9.2. Policy cannot say only "AES-256 suffices"

AES-256-GCM loses guarantees if nonces repeat under one key, AAD/tenant checks are skipped, or secrets hit logs.

Add supporting controls:

```text
CTR-NONCE: never reuse GCM nonces under the same DEK.
CTR-AAD:   bind tenant/object/purpose from authenticated context.
CTR-LOG:   never log raw DEKs/KEKs/secrets or sensitive nonce state.
CTR-USE:   cap data volume/encrypt counts per DEK by design.
```

**Unique GCM nonces alone do not prevent replaying old ciphertexts.** Receiver replay defense needs sequences, versions, or business state.

### 9.3. Passphrase change policy is not DEK rotation

When passphrases derive KEKs wrapping DEKs:

```text
old passphrase -> KDF -> KEK_old -> unwrap DEK
new passphrase -> KDF -> KEK_new -> rewrap same DEK
```

**Rewrapping** alone preserves data ciphertexts if the DEK wasn't exposed. If the DEK was weak/leaked, rewrapping under a strong KEK **fixes nothing**; generate a fresh DEK, re-encrypt data, and audit old snapshots.

Mappings must distinguish triggers for **rewrapping** vs. **DEK rotation/re-encryption** and their completion proof.

---

## 10. Mapping KMS/HSM access control and tenant isolation

### 10.1. Least-privilege policy

**Requirement KP-IAM-01:**

> "Each workload may invoke only needed cryptographic operations on key resources within its granted scope and allowed environment."

Controls live in:

- Cloud IAM/workload identities.
- KMS key policies, grants, encryption context conditions.
- HSM partitions/roles, quorum approvals, non-exportable flags.
- Application layer: mapping principals to tenants and key purposes.
- Alerts on unapproved new grants or access-denied spikes.

**Never grant permissions solely by alias name.** Aliases shift targets, and untrusted request inputs can trick apps into hitting out-of-scope keys.

### 10.2. Illustrative permission matrix

| Principal | Permitted | Prohibited |
|---|---|---|
| `orders-writer` | `GenerateDataKey` or `Encrypt` with dedicated KEK, tenant-scoped DEK | Export KEK, DisableKey, Decrypt all tenants' keys |
| `orders-reader` | `Decrypt` wrapped DEK for verified tenant/object | Alter key policy or sign JWTs |
| `identity-signer` | `Sign` with approved issuer signing key | `Decrypt` payment data, export private key |
| `key-admin` | Manage lifecycle under approval | Implicitly read business plaintext without cause |
| `auditor` | Read metadata/logs and policy results | `Decrypt`, `Sign`, delete or alter audit evidence |
| `recovery-operator` | Approved, time- and scope-limited recovery | Indefinite recovery rights, self-approval |

### 10.3. Cross-tenant negative test

```text
Principal: orders-service of tenant-A
Key:       key-wrap of tenant-B
Request:   KMS Decrypt of B's ciphertext/DEK
Expected:  DENIED

Reasons:
  1. App authorization derives tenant from authenticated session.
  2. Registry binds keyId to matching tenant/scope.
  3. KMS/IAM further constrains resources/context.
  4. Audit records denial and alerts if thresholds trip.
```

Never trust client-sent `tenantId` alone, as clients forge headers. KMS lacks business tenant models unless explicitly mapped via resources/contexts, so **apps and KMS must collaborate**.

### 10.4. SoD and two-person approval

High-risk actions:

- Exporting/importing key material.
- Editing KMS key policies or privileged grants.
- Disabling/deleting root keys shared across systems.
- Recovering tenant-wide recovery keys.
- Replacing root CAs or high-impact signing certificates.

Enforce **separation of duties (SoD)** and two independent approvers. Checking merely "two approve clicks occurred" fails independence if both came from one principal or one person holds two roles.

---

## 11. Mapping rotation, cryptoperiods, revocation, and destruction

### 11.1. Cryptoperiods and triggers

**Requirement KP-LIFE-01:**

> "Keys must enforce cryptoperiods and replacement triggers governed by purpose, risk tier, usage volume, compromise status, and data retention."

Controls:

- Registry mandates `createdAt`, `activateAt`, `rotateBy`, `allowedOperations`, `owner`.
- Scheduled jobs alert owners before deadlines.
- Rotation workflows include testing and approvals where required.
- Policy blocks new signatures/encryptions on versions past **new-use expiry**, while allowing conditional historical verify/decrypt.
- Incident response triggers unscheduled rotation on key exposure or weak RNGs.

**No "rotate every 90 days" fits all keys.** Lifetimes must follow crypto policy and key/vendor specifics.

### 11.2. Key state transition matrix

| State | New Encrypt/Sign | Historical Decrypt/Verify | Governance action |
|---|---|---|---|
| `PRE_ACTIVE` | No, unless approved testing | Policy-dependent | Validate metadata, prepare cutover |
| `ACTIVE` | Permitted per grants & algorithms | Permitted per grants | Monitor cryptoperiod |
| `DECRYPT_ONLY` / `VERIFY_ONLY` | No | Allowed within retention window | Finish migration and retention |
| `SUSPENDED` | No | Based on pause rationale/policy; usually blocked | Investigate/review |
| `COMPROMISED` | No | Only under strict incident workflow, if any | Revoke/replace/assess historical data |
| `DESTROY_PENDING` | No | Cautious per policy | Verify dependencies/approvals |
| `DESTROYED` | No | Secrets/private keys gone | Retain evidence, address unreadable data |

State names illustrate registry design; real providers expose differing states that require careful mapping.

### 11.3. KEK vs. DEK rotation require different evidence

**KEK rotation:**

```text
KEK-v3 -> KEK-v4
DEK-A can stay unchanged
Old WrappedDEK -> New WrappedDEK
Content ciphertext: may stay unchanged
```

Evidence:

- New KEK version provisioned.
- Scoped wrappers rewrapped and **verified unwrappable**.
- Record key references updated appropriately.
- Backup/DR recoverability intact.
- Old KEK restricted per policy.

**DEK rotation:**

```text
DEK-A -> DEK-B
Content ciphertext must be re-encrypted under DEK-B when replacing data keys.
```

Evidence:

- New DEK from trusted generation source.
- Payloads re-encrypted and integrity-checked.
- Records/metadata/counters transitioned.
- Retention planned for old data/backups.
- Old keys preserved until dependencies finish.

### 11.4. Deletion gate

Before scheduling deletion, check:

```text
keyState permits deletion?
valid owner/approvals?
keyVersions still protecting ciphertexts?
historical signatures/certs needing verification?
backups and DR still dependent?
retention/legal holds active?
recovery plan tested?
```

**Never delete a key just because an "expired" alert fired.** Destroying a KEK/private key can permanently lock out data and evidence.

---

## 12. Mapping auditing, monitoring, and evidence governance

### 12.1. "Enabling logging" is not a complete control

Requirement:

> "High-risk key management operations must be logged, protected, and monitored for abuse."

Sample mapping:

| Aspect | Control |
|---|---|
| **Collection** | Audit events for key creation, rotation, disabling, policy/grant changes, anomalous usage. |
| **Identity** | Capture principal, workload, resource key ID/version, operation, timestamp, result. |
| **Protection** | Least-privilege audit storage, tamper/delete protection per mandates, explicit retention. |
| **Correlation** | Correlation IDs tying app requests, CI changes, and approvals together. |
| **Detection** | Rules for `Decrypt` spikes, out-of-scope grants, unscheduled disables. |
| **Response** | On-call alerts, escalations, and runbooks. |
| **Verification** | Inject safe synthetic events confirming end-to-end logging, parsing, and alerting. |

Never log raw keys, passphrases, DEKs, HMAC secrets, session keys, plaintext, or recovery secrets. Even metadata can be sensitive and needs access control.

### 12.2. Design effectiveness vs. operating effectiveness

**Design effectiveness:** does the control reduce risk as designed?

E.g., a KMS policy denying cross-tenant `Decrypt` using properly supported conditions.

**Operating effectiveness:** did the control **actually work throughout the audit period**?

Check:

- Did every in-scope workload use the policy?
- Were there unapproved exceptions/bypasses?
- Did negative tests run on deployments and IAM edits?
- Did `AccessDenied` events fire accurately?
- Did responders handle alerts within SLAs?

A policy existing on one key does not prove other keys carry the same policy.

### 12.3. High-quality evidence

Include:

```text
controlId
requirementId/policyVersion
resourceId/keyVersion
environment/tenant scope
testId
timestamp
result (PASS / FAIL / UNKNOWN / EXEMPTED)
source (KMS API/CI/test)
artifact reference + integrity information
owner/reviewer
exception ID (if applicable)
```

Protect audit evidence integrity, restrict modifications/deletions, and enforce retention. Never assume "tamper-proof" just because logs sit in object storage; actual resistance depends on permissions and immutability settings.

### 12.4. Configuration evidence alone cannot prove runtime behavior

For example:

```text
KMS key has tag owner=security
```

This proves only metadata—not that:

- That owner actively takes accountability.
- Unauthorized users are blocked.
- The key cannot be exported elsewhere.
- The key rotates on time.
- Historical data remains decryptable.

Pair config snapshots with **negative tests, provenance checks, event evidence, and usage reconciliation**.

---

## 13. Policy-as-code: making requirements machine-checkable

### 13.1. Illustrative YAML rule catalog

This is a **lesson format example**, not native syntax for any specific policy engine or KMS.

```yaml
policyId: key-management-baseline
version: 1
scope:
  environments: [prod]
  assetTypes: [KEK, SIGNING_KEY, DEK]
requirements:
  - requirementId: KP-KEY-01
    statement: Production KEKs must be non-exportable.
    controlIds: [CT-KEK-EXPORT-01, CT-KEK-EXPORT-02]

  - requirementId: KP-ALG-01
    statement: New keys must use approved algorithms per purpose.
    controlIds: [CT-ALGORITHM-ADMISSION]

  - requirementId: KP-IAM-01
    statement: Decrypt must be limited to authorized workloads.
    controlIds: [CT-KMS-IAM, CT-APP-TENANT-AUTH]

controls:
  - controlId: CT-KEK-EXPORT-01
    type: PREVENTIVE
    enforcementPoint: KMS_OR_HSM_PROVISIONING
    expected: exportable == false
    owner: platform-security
    evidence: kms-key-spec-readback

  - controlId: CT-KEK-EXPORT-02
    type: DETECTIVE
    enforcementPoint: INVENTORY_RECONCILIATION
    expected: every-prod-KEK-is-non-exportable
    owner: security-operations
    evidence: signed-scan-report

  - controlId: CT-KMS-IAM
    type: PREVENTIVE
    enforcementPoint: KMS_KEY_POLICY
    expected: unauthorized-decrypt-is-denied
    owner: platform-security
    evidence: negative-authorization-test

  - controlId: CT-APP-TENANT-AUTH
    type: PREVENTIVE
    enforcementPoint: JAVA_SERVICE
    expected: cross-tenant-key-use-is-denied
    owner: orders-team
    evidence: integration-test
```

A rule written in YAML **does not enforce itself**. You need active parsers/validators, control-plane gates, CI checks, runtime guards, and evidence collectors.

### 13.2. Never build authorization rules solely on tags

Checks like:

```text
if tags["keyPurpose"] == "sign":
    allow Sign
```

fail because tags can be edited or fall out of sync with real key state/rights. Tags help classification and auditing, yet **authorization must bind to trusted principals, resources, key specs, states, and policies**, never tags alone.

### 13.3. Policy-as-code integration points

| Layer | Example check | Failure behavior |
|---|---|---|
| Pull request / IaC | Block creating KMS keys missing owner, algorithm, or environment | Fail merge/plan on mandatory policy |
| CI build | Reject crypto helpers with wrong algorithms/PRNGs | Fail build displaying rule ID |
| Admission/deploy | Reject workloads receiving non-compliant wildcard KMS policies | Deny deploy or require exception |
| Key provisioning | Allow key creation only with approved specs/purposes | Reject creation; log rationale |
| Runtime service | Block principals from Decrypt/Sign outside tenant/purpose | Deny prior to KMS call; audit |
| KMS/HSM | Resource policies restrict APIs and key usage | Provider denies directly |
| Continuous monitoring | Detect key state, IAM, or metadata drift | Alert and open remediation workflow |

Failing to reach the policy engine **should not auto-permit** high-security actions. Still, design fail-closed strategies, caching, and availability upfront to avoid uncontrolled outages.

---

## 14. Java 17: Application-layer key policy guard

The snippet below implements an **authorization layer inside a Java service** prior to calling KMS. It does not replace KMS IAM; it shows **mapping policy requirements into explicit deny conditions** with reason codes and test cases.

Assumptions:

- `Principal` originates from **verified session/mTLS/identity tokens**, never arbitrary client JSON.
- `KeyMetadata` comes from a **trusted registry/KMS metadata source**, never directly from callers.
- Tenant context comes from the authorization layer.
- KMS/HSM still enforce their own permissions; app checks serve as defense in depth.
- `exportable=false` is illustrative metadata; production requires provider-level guarantees.

```java
import java.util.Objects;
import java.util.Set;

public final class KeyPolicyGuardDemo {

    enum KeyPurpose {
        DATA_ENCRYPTION, KEY_WRAP, DIGITAL_SIGNATURE, MESSAGE_AUTH
    }

    enum Operation {
        ENCRYPT, DECRYPT, SIGN, MAC, DESTROY
    }

    enum KeyState {
        ACTIVE, DECRYPT_ONLY, VERIFY_ONLY, DISABLED, DESTROY_PENDING
    }

    record Principal(
            String id,
            String tenantId,
            String environment,
            Set<Operation> allowedOperations) {
        Principal {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(environment);
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    record KeyMetadata(
            String keyId,
            String tenantId,
            String environment,
            KeyPurpose purpose,
            String algorithm,
            int keyBits,
            boolean exportable,
            KeyState state) {
        KeyMetadata {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(environment);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(state);
        }
    }

    record Decision(boolean permitted, String reasonCode) {
        static Decision allow() {
            return new Decision(true, "ALLOW");
        }
        static Decision deny(String reason) {
            return new Decision(false, reason);
        }
    }

    static Decision authorize(
            Principal principal,
            KeyMetadata key,
            Operation operation,
            String authorizedTenant,
            String deploymentEnvironment) {

        if (principal == null || key == null || operation == null) {
            return Decision.deny("INVALID_CONTEXT");
        }

        // authorizedTenant and deploymentEnvironment must come from
        // server-side authenticated context, NEVER client claims.
        if (!principal.tenantId().equals(authorizedTenant)
                || !key.tenantId().equals(authorizedTenant)) {
            return Decision.deny("CROSS_TENANT_DENIED");
        }

        if (!principal.environment().equals(deploymentEnvironment)
                || !key.environment().equals(deploymentEnvironment)) {
            return Decision.deny("CROSS_ENVIRONMENT_DENIED");
        }

        if (!principal.allowedOperations().contains(operation)) {
            return Decision.deny("OPERATION_NOT_GRANTED");
        }

        if (key.state() == KeyState.DISABLED
                || key.state() == KeyState.DESTROY_PENDING) {
            return Decision.deny("KEY_NOT_USABLE");
        }

        // Illustrative policy choice in this lesson:
        // production KEKs must not be exportable.
        if (key.purpose() == KeyPurpose.KEY_WRAP
                && key.exportable()) {
            return Decision.deny("EXPORTABLE_KEK_DENIED");
        }

        if (!algorithmPermitted(key)) {
            return Decision.deny("ALGORITHM_POLICY_DENIED");
        }

        if (operation == Operation.DESTROY) {
            // Role permission alone is insufficient: requires separate
            // approvals and dependent data/evidence checks.
            return Decision.deny("REQUIRES_DESTROY_WORKFLOW");
        }

        if (operation == Operation.SIGN) {
            if (key.purpose() != KeyPurpose.DIGITAL_SIGNATURE
                    || key.state() != KeyState.ACTIVE) {
                return Decision.deny("SIGN_KEY_POLICY_DENIED");
            }
        } else if (operation == Operation.MAC) {
            if (key.purpose() != KeyPurpose.MESSAGE_AUTH
                    || key.state() != KeyState.ACTIVE) {
                return Decision.deny("MAC_KEY_POLICY_DENIED");
            }
        } else if (operation == Operation.ENCRYPT) {
            if (key.purpose() != KeyPurpose.DATA_ENCRYPTION
                    || key.state() != KeyState.ACTIVE) {
                return Decision.deny("ENCRYPT_KEY_POLICY_DENIED");
            }
        } else if (operation == Operation.DECRYPT) {
            boolean allowedPurpose =
                    key.purpose() == KeyPurpose.DATA_ENCRYPTION
                    || key.purpose() == KeyPurpose.KEY_WRAP;
            boolean allowedState =
                    key.state() == KeyState.ACTIVE
                    || key.state() == KeyState.DECRYPT_ONLY;
            if (!allowedPurpose || !allowedState) {
                return Decision.deny("DECRYPT_KEY_POLICY_DENIED");
            }
        }

        return Decision.allow();
    }

    private static boolean algorithmPermitted(KeyMetadata key) {
        // Illustrative catalog; production must version and separate
        // key purposes and detailed cryptographic operations.
        return switch (key.purpose()) {
            case DATA_ENCRYPTION, KEY_WRAP ->
                    key.algorithm().equals("AES")
                    && (key.keyBits() == 128 || key.keyBits() == 256);
            case DIGITAL_SIGNATURE ->
                    (key.algorithm().equals("Ed25519")
                        && key.keyBits() == 0)
                    || (key.algorithm().equals("RSA-PSS")
                        && key.keyBits() >= 3072);
            case MESSAGE_AUTH ->
                    key.algorithm().equals("HmacSHA256")
                    && key.keyBits() >= 256;
        };
    }

    public static void main(String[] args) {
        Principal orders = new Principal(
                "orders-service", "tenant-a", "prod",
                Set.of(Operation.ENCRYPT, Operation.DECRYPT));

        KeyMetadata dekA = new KeyMetadata(
                "dek-a-v2", "tenant-a", "prod",
                KeyPurpose.DATA_ENCRYPTION,
                "AES", 256, false, KeyState.ACTIVE);

        KeyMetadata dekB = new KeyMetadata(
                "dek-b-v1", "tenant-b", "prod",
                KeyPurpose.DATA_ENCRYPTION,
                "AES", 256, false, KeyState.ACTIVE);

        KeyMetadata oldDek = new KeyMetadata(
                "dek-a-v1", "tenant-a", "prod",
                KeyPurpose.DATA_ENCRYPTION,
                "AES", 256, false, KeyState.DECRYPT_ONLY);

        print("Encrypt own DEK",
                authorize(orders, dekA, Operation.ENCRYPT,
                        "tenant-a", "prod"));
        print("Cross-tenant decrypt",
                authorize(orders, dekB, Operation.DECRYPT,
                        "tenant-a", "prod"));
        print("Encrypt with retired DEK",
                authorize(orders, oldDek, Operation.ENCRYPT,
                        "tenant-a", "prod"));
        print("Decrypt historical data",
                authorize(orders, oldDek, Operation.DECRYPT,
                        "tenant-a", "prod"));
        print("Unauthorized signing",
                authorize(orders, dekA, Operation.SIGN,
                        "tenant-a", "prod"));
    }

    private static void print(String name, Decision decision) {
        System.out.println(name + ": "
                + decision.reasonCode());
    }
}
```

### 14.1. Expected output

```text
Encrypt own DEK: ALLOW
Cross-tenant decrypt: CROSS_TENANT_DENIED
Encrypt with retired DEK: ENCRYPT_KEY_POLICY_DENIED
Decrypt historical data: ALLOW
Unauthorized signing: OPERATION_NOT_GRANTED
```

This is the logical expected output; **it is not a production compile/test report**.

### 14.2. Mapping each code branch to requirements

| Code path | Requirement | Illustrative Control ID | Negative test |
|---|---|---|---|
| Tenant check | KP-IAM-02 | CT-APP-TENANT-AUTH | Tenant A using key B denied |
| Environment check | KP-IAM-03 | CT-APP-ENV-BOUNDARY | Dev workload blocked from prod key |
| Allowed operations | KP-IAM-01 | CT-APP-OPERATION-GUARD | Ungranted `SIGN` denied |
| Key state check | KP-LIFE-01 | CT-APP-KEY-STATE | Disabled key denied |
| Non-exportable KEK check | KP-STORAGE-02 | CT-KEK-EXPORT-METADATA | Exportable KEK denied |
| Algorithm policy | KP-ALG-01 | CT-ALG-ADMISSION | RSA-PSS below threshold denied |
| Destroy workflow gate | KP-DELETE-01 | CT-DESTROY-APPROVAL | Direct destroy denied |
| Decrypt-only state | KP-LIFE-02 | CT-HISTORICAL-DECRYPT | Old DEK blocked from new encrypt |

**Crucial point:** this code only **reads metadata** to return allow/deny. Setting `exportable=false` cannot prove an HSM key is actually non-exportable; verify provider attributes and behavior. Nor can it stop a workload holding broad credentials from calling KMS directly. Runtime IAM/KMS policies and network controls must still block bypass paths.

### 14.3. Limitations to keep in mind

- No authentication: `Principal` is assumed trustworthy.
- No real KMS API, token validation, audit pipeline, cache consistency, or permission revocation.
- Does not fully specify rules for `GenerateDataKey`, `ReEncrypt`, `Verify`, `GenerateMac`, or all key states.
- `keyBits=0` for Ed25519 is a **demo convention** avoiding guessing security strength from PEM sizes; production should use `parameterSet`.
- `AES 128/256` is an example policy; evaluate real algorithms/modes/nonces/AAD and required strengths separately.
- No time-based cryptoperiod rules or evidence/test collection.
- Does not handle multi-tenant storage object IDs or business-operation permissions.
- No exception or emergency override handling.
- Does not replace KMS/HSM IAM, true export blocks, approval workflows, or operator controls.

---

## 15. Testing controls: beyond happy paths

### 15.1. Key policy test pyramid

```mermaid
flowchart TB
    U["Unit: rule evaluation, parsers, reason codes"] --> I["Integration: KMS/registry, IAM negative tests"]
    I --> E["End-to-end: encrypt/decrypt, rotate, audit"]
    E --> R["Resilience: failover, policy engine offline, DR, rollback"]
```

**Unit tests** catch policy engine logic bugs. Yet a unit test mocking KMS `AccessDenied` does not prove production IAM is configured right.

**Integration tests** in realistic test environments must test unauthorized principals, forbidden key states, and invalid metadata.

**End-to-end tests** prove data protection, accurate metadata, context-bound decryption, audit capture, and lossless rotation.

**Resilience tests** verify behavior when registry/KMS/SIEM fail, policies change mid-request, nodes sync, or backups restore.

### 15.2. Mandatory negative test suite

| Test ID | Condition | Expectation |
|---|---|---|
| `T-AUTH-01` | Service A calls `Decrypt` on tenant B's key | Deny, audit |
| `T-AUTH-02` | Dev workload uses prod key | Deny |
| `T-ALG-01` | Create signing key with unapproved algorithm/size | Provisioning rejects |
| `T-KEY-01` | Signing key used for AES data decrypt | Deny |
| `T-STATE-01` | `DISABLED` key calls `Sign` | Deny |
| `T-STATE-02` | Old DEK `DECRYPT_ONLY` calls `Encrypt` | Deny |
| `T-HSM-01` | Attempt exporting non-exportable private key | Provider denies |
| `T-LOG-01` | KMS key policy altered without approval | Alerts right owner |
| `T-DR-01` | Restore old data backup | Right key version and clean decrypt/verify |
| `T-DELETE-01` | Request destroying KEK with dependent ciphertexts | Workflow blocks |
| `T-NONCE-01` | Reuse AES-GCM nonce under same DEK in implementation test | Reuse prevented by design |
| `T-FAIL-01` | Policy service times out on privileged request | Does not auto-permit |
| `T-ROTATE-01` | Alias cutover leaves unmigrated wrapped DEKs | Detector flags outstanding dependencies |

### 15.3. Traits of a reliable test

Tests should record:

```text
policyId/requirementId/controlId
testId + version
test environment
principal/role tested
key resource ID/version
action and request context
actualResult, expectedResult
timestamp, log correlation
PASS/FAIL/UNKNOWN
evidenceArtifactRef
```

For `AccessDenied` tests, confirm the call actually reached the **exact scoped KMS key/resource**. If a test fails at the gateway due to a typoed URL, it has not proven KMS IAM denial works.

### 15.4. Testing without exposing real secrets

When testing dangerous paths:

- Use test accounts/environments; avoid touching or exporting production private keys.
- Use non-sensitive synthetic data.
- Use authorized provider APIs to inspect attributes.
- For destructive workflows, test on dependency-free keys or via simulation/two-person approvals.
- Never test "try exporting a production private key to see if it's blocked" if an unlocked config could actually leak it.
- Tag audit test events cleanly to avoid triggering false-alarm incidents.

---

## 16. Proving control coverage and effectiveness

### 16.1. What does "100% policies mapped" actually mean?

Having 20 requirements each linked to at least one control ID yields **100% mapping coverage**. Remaining questions:

- Are controls deployed across all in-scope assets?
- Can preventive controls be bypassed?
- Are detective alerts handled?
- How fresh is the latest evidence?
- Are any expired exceptions unresolved?
- Are any keys/versions missing from inventory?

**Mapping coverage does not equal operating effectiveness.**

### 16.2. Useful KPIs

| Metric | Meaning | Notes |
|---|---|---|
| `% requirements mapped` | Share of requirements linked to controls. | Measures design completeness only. |
| `% assets covered` | Share of in-scope keys/workloads with active enforcement. | Needs reliable inventory; don't miss BYOK/app keys. |
| `% key versions verified` | Share of keys with fresh metadata/provider evidence. | Surface Unknown explicitly; never count as pass. |
| `% preventive negative tests passing` | Share of unauthorized-action denial tests passing. | Break down by key type, environment, and tenant. |
| `policy drift MTTR` | Mean time to remediate drift. | Needs timestamps and clear incident definitions. |
| `exceptions expired` | Overdue unresolved exceptions. | Trigger proper escalations. |
| `keys past cryptoperiod` | Keys exceeding approved usage thresholds. | Separate new Sign/Encrypt from historical Verify/Decrypt. |
| `audit delivery lag` | Delay delivering audit events. | Vital for timely abuse detection. |
| `DR decrypt success rate` | Ability to recover retained encrypted data. | Test against authorized realistic backups. |

Avoid aggregate numbers masking missing controls in **production**. Report by risk tier and high-blast-radius keys.

### 16.3. UNKNOWN differs from PASS

If HSM metadata cannot be queried during an audit window:

```text
Control: CT-HSM-NONEXPORT
Status: UNKNOWN
Reason: Provider metadata unavailable
```

Never default to `PASS` simply because attributes matched last week, nor assume compromise immediately. `UNKNOWN` needs investigation and may restrict key operations per policy and risk.

### 16.4. Drift detection

```text
Day T0:
  Key K configured non-exportable; Sign granted only to identity-signer.

Day T1:
  New IAM grant opens Sign to another workload.

Day T2:
  IaC scan sees zero changes because grant was added manually.
```

Checking only CI misses T1. Run continuous reconciliation against **live** KMS/IAM and audit out-of-band edits.

---

## 17. Exceptions: never treat bypasses as normal

### 17.1. What does a valid exception require?

Suppose `Archive Service` must still verify legacy RSA signatures during retention. That permission needs:

```text
exceptionId: EX-KEY-0042
requirementId: KP-ALG-01
affectedAssets: [archive-verifier-key-v2]
allowedOperation: VERIFY_HISTORICAL
disallowedOperations: [SIGN_NEW]
riskOwner: archive-security-owner
reason: retain signed records during migration
approvedBy: authorized-risk-approver
expiresAt: defined-date
compensatingControls: restricted endpoints + heightened audit
remediationPlan: migrate verification and retire dependency
```

This record is an illustrative model, not a real exception.

Scope exceptions **quantitatively** by key ID/version, principal, environment, operation, and timeframe. Avoid blanket waivers like "all legacy keys bypass policy until further notice."

### 17.2. Limits of compensating controls

If a legacy HSM lacks non-exportability needed under updated policy, added monitoring or approvals reduce likelihood yet **cannot erase material-export risk**.

Document:

- Unmet primary control.
- Residual risk and rationale.
- Applied compensating controls.
- Replacement plan, accountable owner, and end date.
- Evidence that compensating controls run.

### 17.3. Break-glass and emergency access

Some organizations provide emergency data recovery paths. Policy mapping must ensure:

- Privileges open strictly within narrow time and scope bounds.
- Identities/approvals are clearly recorded.
- Actions are audited and tagged as emergency.
- Privileges revoke automatically or via approved workflow.
- Mandatory post-review inspects all touched ciphertexts/DEKs.
- No admin holds permanent blanket rights to export/Decrypt everything.

**Break-glass never bypasses logging and authorization.**

---

## 18. Case study: mapping key policy for a payment system

### 18.1. Architecture

A platform includes:

- Java 17 `Payment Service` processing transactions and tokenizing selected fields.
- `Ledger Service` receiving authenticated events.
- KMS/HSM managing KEKs and private signing keys.
- Dedicated DEKs per record group or object per architecture.
- Multi-tenant merchants with isolated permissions.
- Databases storing ciphertexts, wrapped DEKs, and key-version metadata.
- CI/IaC, key inventory, SIEM, and backup/DR.

### 18.2. Business requirements and risks

Assets:

| Asset | Risk | Related requirements |
|---|---|---|
| Payment DEK | Financial data exposure | Keygen, envelope encryption, tenant isolation, rotation |
| KMS KEK | Unwrapping multiple DEKs | Least privilege, HSM/KMS protection, auditing, deletion gates |
| Signing key | Forging events or evidence | Non-exportable, Sign IAM, cert/key versioning, incident response |
| HMAC webhook key | Webhook forgery and replay | Key separation, rotation, MAC verification, nonce/idempotency |
| Key registry | Selecting wrong key/tenant, rollback | Immutable IDs/versions, RBAC, integrity, drift detection |
| Backups | Data loss post-deletion | Dependency catalog, DR restore tests, retention |

### 18.3. Mapping five critical risks

**R1 — Cross-tenant decrypt**

```text
Policy        : KP-IAM-02
Preventive    : server tenant authorization + KMS resource/context restrictions
Detective     : denial/abnormal Decrypt audit
Recovery      : revoke grant, audit affected data, rotate if compromised
Test          : tenant-A tries to decrypt tenant-B DEK -> DENY
Owner         : Payments + Platform Security
```

**R2 — Signing key export**

```text
Policy        : KP-SIGN-01
Preventive    : key non-exportable at HSM + restricted Sign grants
Detective     : export attempt + grant/config drift alert
Recovery      : revoke compromised credential/key; issue new signing key
Test          : safe provider metadata and export-deny verification
Owner         : PKI/Key Custodian
```

**R3 — Incorrect DEK rotation**

```text
Policy        : KP-LIFE-01
Preventive    : workflow distinguishes rewrap vs re-encrypt; dependency check
Detective     : inventory finds ciphertext using retired DEK/key version
Recovery      : data migration, restore/reconcile if records unreadable
Test          : historical and newly encrypted records remain readable
Owner         : Data Platform + Service Owner
```

**R4 — Missing audit**

```text
Policy        : KP-AUDIT-01
Preventive    : logging configured and protected from routine deletion
Detective     : event pipeline heartbeat, missing-events alert
Recovery      : restore pipeline, reconstruct supported evidence where possible
Test          : synthetic control-plane change event reaches SIEM and alert
Owner         : Security Operations
```

**R5 — Uncontrolled key deletion**

```text
Policy        : KP-DELETE-01
Preventive    : approval quorum + deletion delay + dependency gate
Detective     : immediate alert on ScheduleDeletion
Recovery      : cancel pending deletion, DR plan if possible
Test          : deletion blocked while active ciphertext references key
Owner         : Key Custodian + Compliance Owner
```

### 18.4. Responsibility diagram

```mermaid
flowchart LR
    Risk["Risk/Crypto policy owner"] --> Rules["Policy rule catalog"]
    Rules --> Platform["Platform Security: KMS/IAM/IaC"]
    Rules --> App["Service owners: tenant/authz/crypto use"]
    Rules --> Ops["SRE/Key Custodian: rotation, DR"]
    Platform --> Evidence["Evidence store + audit"]
    App --> Evidence
    Ops --> Evidence
    Evidence --> SecOps["Security Operations: detection + response"]
    SecOps --> Risk
```

Risk/policy sets standards and acceptance levels; platform implements KMS/IAM; app teams enforce business context; SRE runs operations/DR; Security Operations monitors, detects, and investigates. **No single team owns every control alone.**

### 18.5. Release testing

Before deploying:

1. CI confirms IaC grants no wildcard `Decrypt` and includes key metadata.
2. Unit tests exercise policy engine positive/negative paths.
3. Integration tests verify cross-tenant denial on test resources.
4. Crypto tests check AEAD AAD, nonces, and wrapped DEKs.
5. Rotation tests run on sample data, including restoring old ciphertexts.
6. Audit checks verify SIEM event delivery and alerts on policy changes/denials.
7. Exception register confirms zero expired waivers.
8. Deployment gates pass only when **mandatory** controls carry valid evidence.

You rarely need destructive production KMS tests to prove compliance; define safe evidence rigor and explicit test scopes.

---

## 19. Common policy-to-control mapping mistakes

| Mistake | Why it fails | Fix |
|---|---|---|
| Policy merely says "protect keys" | No measurable behavior | Split requirements by asset, action, scope |
| Mapping every policy to "security review" | Unclear what is prevented or tested | Assign control ID, owner, enforcement, test, evidence |
| Relying solely on docs/wikis | Developers can skip them | Add preventive CI/runtime/KMS and detective controls |
| Checking IaC without runtime drift | Manual changes slip past | Continuous reconciliation + event monitoring |
| Self-asserted `nonExportable=true` tag | Does not ensure provider blocks export | Check verified key specs and negative provider tests |
| Authorizing crypto ops from naming policy | Client-sent names or mutable aliases | Use identity, IAM, context, immutable key references |
| KMS logs with zero alerting | Slow detection or ignored alerts | Alert rules, owners, escalations, end-to-end tests |
| Using AES-256 without nonce/AAD controls | Operational flaws break AEAD | Nonce uniqueness, AAD binding, and tests |
| Equating KMS rotation with rewrapping all DEKs | External data keeps old dependencies | Dependency inventories and migration evidence |
| Rewrapping leaked DEKs and claiming safety | Attackers still hold old DEKs | DEK rotation + re-encryption/incident response |
| Deleting keys merely for hitting age limits | Breaks ciphertexts/backups or evidence | Deletion gates and DR drills |
| Granting auditors `Decrypt` to verify keys | Widens blast radius | Read-only metadata and dedicated test roles |
| Exceptions without expirations | Bypasses turn permanent | Time-bound exceptions + remediation |
| Reporting PASS when inventory API fails | No fresh evidence | Report UNKNOWN, escalate, apply risk policy |
| Testing only happy paths | Never verifies denials hold | Negative/abuse tests and fail-closed checks |
| Omitting policy versions from evidence | Unclear which baseline applied | Policy/versioned control catalog |
| Overlapping controls with no single owner | Remediation stalls on errors | RACI, single accountable owner |
| Counting mapped controls only | Ignores effectiveness | Measure coverage, enforcement, tests, incident metrics |
| Ignoring backup/DR on rotation | Risks unrecoverable data | Historical decrypt/verify and recovery drills |

---

## 20. Production checklist: mapping policy to control

### Policy standardization

- [ ] Policy ID, version, owner, and scope defined.
- [ ] Every requirement uses concrete wording, avoiding unmeasurable "secure" or "adequate."
- [ ] Assets classified: DEKs, KEKs, signing keys, HMACs, KMS/HSM, backups.
- [ ] Threat models and risk owners established for critical controls.
- [ ] Algorithms, key sizes, purposes, and cryptoperiods aligned with current standards.

### Control implementation

- [ ] Every requirement links to suitable preventive/detective/corrective controls.
- [ ] Clear enforcement points: KMS/HSM, IAM, apps, CI/IaC, registries.
- [ ] No obvious bypasses like unauthorized direct KMS calls.
- [ ] Tenant/context and key purpose sourced from trusted authority.
- [ ] Non-exportability, allowed operations, and key states enforced by providers where required.
- [ ] DEKs wrapped under KEKs; raw keys excluded from logs.
- [ ] Rewrap, re-encrypt, rotate, and revoke distinct across workflows.
- [ ] Key deletion gated by approvals, retention, and dependencies.
- [ ] Control failures default to fail-closed or approved availability paths.

### Testing and evidence

- [ ] Test IDs, expected results, and actual results logged for critical controls.
- [ ] Negative tests cover cross-tenant, key states, wrong purpose, unauthorized operations.
- [ ] Audit events verified end-to-end into SIEM and responder alerts.
- [ ] Inventory covers key versions, aliases, and ciphertext dependencies.
- [ ] Evidence includes source, timestamps, integrity protection, and retention.
- [ ] Outcomes distinguish PASS, FAIL, UNKNOWN, EXEMPTED.
- [ ] DR drills and historical decrypt/verify tested.
- [ ] Post-deployment drift monitoring active.

### Operations and governance

- [ ] Control owners/reviewers assigned with escalation paths.
- [ ] Control mappings update when threat models, KMS providers, or policies shift.
- [ ] Exceptions include scope, approvals, expiry, compensating controls, and remediation plans.
- [ ] Metrics track coverage, control effectiveness, drift MTTR, and overdue rotations.
- [ ] Runbooks ready for leaked keys, weak RNGs, KMS outages, IAM compromises, and key deletion.
- [ ] Audit and access records exclude raw secrets/private keys.
- [ ] Never equate "mapped" with "deployed and verified."

---

## 21. Self-check questions

**Q1.** A document states "production keys must be protected." Why is that not yet a technical control?

**Hint:** Missing resource, operation, enforcement point, test, evidence, owner, and failure behavior.

**Q2.** A KMS key carries tag `exportable=false`. Does that prove its private key cannot be exported?

**Hint:** No. Requires provider-enforced non-exportability attributes/mechanisms and supporting evidence.

**Q3.** Why isn't a CI IaC scan enough to prove IAM stays secure?

**Hint:** Grants can be edited out-of-band; runtime reconciliation and drift audits are required.

**Q4.** Give one preventive, one detective, and one corrective control for DEK exposure.

**Hint:** KMS/least privilege + wrapped DEK; unusual-access alerts; DEK rotation/re-encryption and incident response.

**Q5.** Why might KMS key rotation leave database DEKs unrotated?

**Hint:** DEKs/wrapped DEKs sit outside KMS; new aliases/versions do not rewrite external wrappers or ciphertexts automatically.

**Q6.** When testing cross-tenant Decrypt, what proves the control actually works?

**Hint:** Testing on real key/resource targets, tenant A identity, tenant B resolved from trusted sources, observing denial and audit logs.

**Q7.** Why test `DECRYPT_ONLY` separately from `ACTIVE`?

**Hint:** Allows reading historical data while blocking new encryptions under retired keys per policy.

**Q8.** Why is "enabling logging" insufficient as a detective control?

**Hint:** Needs log protection, correlation rules, alerts, owners, escalations, and delivery tests.

**Q9.** A control shows PASS yet KMS metadata APIs failed for three days. What conclusion fits?

**Hint:** Never emit a fresh PASS; mark missing evidence/UNKNOWN and handle per risk policy.

**Q10.** Before deleting a KEK past its cryptoperiod, why check dependencies?

**Hint:** Old data/backups may still hold wrapped DEKs under that KEK; premature deletion breaks decryption.

**Q11.** Which fields does a sound exception need?

**Hint:** Impacted requirement/control, key IDs, environment, operations, risk owner, approval, expiry, compensating controls, remediation plan.

**Q12.** If the app's policy engine permits a call yet KMS IAM denies it, does the request succeed?

**Hint:** No. Every enforcing layer must permit it; app guards never replace provider authorization.

**Q13.** Why do policies checking key length without algorithm family easily go wrong?

**Hint:** 256-bit AES, 3072-bit RSA modulus, and P-256 ECC do not share security strength per raw bit; purpose/mode/padding matter too.

**Q14.** When a raw DEK leaks, does rewrapping it under a new KEK protect future confidentiality of existing data?

**Hint:** No. Mint a fresh DEK and re-encrypt per scope; already-copied data may remain unrecoverable from attackers.

**Q15.** What is the difference between mapping coverage and operating effectiveness?

**Hint:** Coverage measures whether requirements have assigned controls; operating effectiveness measures whether controls are actually deployed and working throughout the period.

---

## 22. Summary: Policy only has value when controls shape behavior

**Mapping policy to control** is not pasting a compliance checklist at the back of a doc. It means engineering a **continuous evidence chain**:

```text
Policy requirement
   -> risk/control objective
   -> preventive/detective/corrective implementation
   -> enforcement point + accountable owner
   -> tests (especially negative tests)
   -> evidence + monitoring
   -> exceptions/remediation/continuous improvement
```

For **key management**, that chain must accurately span **key types and real lifecycles**: DEKs, KEKs, HMACs, signing keys, key establishment, KMS/HSM, IAM, envelope encryption, metadata, rotation, revocation, destruction, backups, and auditing.

A strong control unambiguously answers:

1. **What is prohibited/mandated?**
2. **Which mechanism actually prevents or detects it?**
3. **Who owns operation and remediation?**
4. **Which tests prove it works?**
5. **Which trusted, current evidence substantiates it?**
6. **When it fails, what must systems and people do?**

Only with those answers can an organization turn written key management policies into **verifiable, risk-governed, continuously improvable engineering systems**.

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — purpose classification, lifecycles, cryptoperiods, and key protection.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — design and requirements of key management systems.
- **NIST SP 800-131A**, *Transitioning the Use of Cryptographic Algorithms and Key Lengths* — algorithm evaluation and policy transitions.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — selecting, assessing, and maintaining controls.
- **NIST SP 800-37 Rev. 2**, *Risk Management Framework for Information Systems and Organizations* — linking risk, control assessment, and continuous monitoring.
- **ISO/IEC 27001 and ISO/IEC 27002** — security governance frameworks, risk-based control selection, and implementation.
- **OWASP Key Management Cheat Sheet** — practices for key management, access control, rotation, and key material protection.
- **OWASP Cryptographic Storage Cheat Sheet** and **Secrets Management Cheat Sheet** — implementing controls for stored cryptography and secrets.
