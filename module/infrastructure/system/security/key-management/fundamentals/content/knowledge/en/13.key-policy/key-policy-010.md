# Destruction policy

## 1. What is a destruction policy?

**Destruction policy** is the set of **rules, conditions, authorities, execution procedures, and evidence requirements** determining **when a cryptographic key or key version may be destroyed**, who may approve/execute it, what must be verified before the irreversible step, and how completion is confirmed.

A sound policy does not merely state "delete keys after 90 days." It must answer:

- **Why destroy?** End of retention, system decommissioning, intentional crypto-erasure, architectural change, or handling a compromised key?
- **What is being destroyed?** One key version, an entire key object, DEK, KEK, private signing key, HMAC secret, private KEM key, or copies located where?
- **What is the impact?** Which records, wrapped DEKs, snapshots, ciphertexts, tokens, signed documents, queues, and recovery systems still depend on it?
- **Who decides?** Data owner, security owner, key administrator, backup/DR owner, or compliance team?
- **Is it proven?** Do you have a reliable inventory, migration status, restore test results, retention/legal hold clearance, and target-bound approvals?
- **How is it executed?** Disable first, schedule a waiting window, verify zero ongoing writes, call the exact KMS/HSM API, and log audits?
- **What is the confirmation scope?** Only material inside KMS/HSM, or also imported/exported copies, caches, backups, and partners?

**Destruction policy** is the **rule set for deciding and enforcing controls**. **Destroyed state** is the **output state** once in-scope material is actually destroyed. They are related yet not interchangeable.

Example: KEK `customer-kek:v3` sits in `RETIRED` state because v4 now serves new encryption. Destruction policy may require **zero recoverable wrapped DEKs under v3, retained backups passing restore tests, two-party approval, and no legal hold**. If last year's snapshot still depends on v3, the decision must be **DENY/DEFER**, even though v3 no longer encrypts new data.

This lesson belongs to the **Key policy** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`: managing keys across **generation, provisioning, storage, usage, rotation, revocation, and destruction**, linking symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing. Destruction policy governs the end of life yet must be designed **right at key creation**, because recoverability, backups, and secret copies are decided very early.

### Learning objectives

After this lesson, you can:

1. Distinguish **disable, retire, revoke, schedule deletion, destroy, key zeroization, and cryptographic erasure**.
2. Establish **mandatory preconditions** for destruction by key type, purpose, cryptoperiod, and retention.
3. Design a **dependency inventory** linking key versions to DEKs/KEKs, data, backups, consuming systems, and recovery evidence.
4. Define **RACI/dual control**, KMS/HSM permissions, and safeguards against self-approval.
5. Apply a **two-stage workflow**: freeze new use, waiting window, verification, execution, and post-verification.
6. Distinguish **planned destruction** from **compromise response**, avoiding treating key deletion as restoring secrecy of leaked data.
7. Define policy-as-code, **fail closed** guards, time-bound exceptions, and auditing.
8. Read a Java 17 example of a **preflight decision engine** preceding real destroy APIs.

## 2. What falls inside and outside a destruction policy's scope?

Policy should clearly state **management scope**, **key types**, **execution targets**, and **data targets**.

| Target | Example | Impact if destroyed |
| --- | --- | --- |
| **DEK** | AES-256-GCM key encrypting individual files or tenants | Data under that DEK becomes undecryptable without another copy/recovery path. |
| **KEK / master wrapping key** | KMS key wrapping many DEKs | Can lose ability to unwrap **large numbers of DEKs**; large blast radius. |
| **HMAC/MAC key** | Shared secret creating/verifying webhook MACs | Can lose ability to create and verify historical tags. |
| **Private signing key** | Ed25519/RSA-PSS signing JWTs, documents, packages | Cannot create new signatures with destroyed material; old signatures still verify via public key. |
| **Private decapsulation/decryption key** | KEM/HPKE or decryption private key | Old encapsulations/ciphertexts may no longer open. |
| **Password pepper** | KMS/HSM secret supporting password verifiers | Older hashes/verifiers may become unverifiable without migration. |
| **Root/CA/attestation key** | Root of PKI, firmware signing, or trust hierarchy | Broad impact; needs specialized runbooks and preservation of verification evidence. |
| **Imported/external key material** | Key generated externally and imported into KMS | Must handle **origin/exported copies** elsewhere; the provider only governs its own scope. |

**A policy does not need to erase public keys indiscriminately.** Public verification keys, certificates, trusted timestamps, audit records, and key IDs often must outlive private signing keys to prove and verify historical events.

### 2.1. Key ID, alias, version, and material

- **Key ID** is the management resource identifier; a key may hold multiple versions.
- **Alias** is a mutable pointer, e.g., `payment-current`.
- **Key version** identifies a material generation; old envelopes may record `v3`.
- **Key material** is the actual cryptographic secret (or module state) enabling decrypt, unwrap, sign, decapsulate, or MAC creation.
- **Replica/copy** is another instance of the material or a path to reconstruct it, inside or outside the managed boundary.

**Deleting an alias or registry row does not prove material was destroyed.** Use the label "destroyed" strictly when the action renders material irrecoverable within a **declared scope**.

### 2.2. Confirmation scope must be accurate

You may report:

> "KMS confirmed key version v3 material was destroyed within the service scope at time T, under operation ID X."

Never claim:

> "Every key copy and every previously decrypted piece of data has vanished worldwide."

The second claim holds only if scope and evidence truly span every system; in distributed environments, proving that absolutely is hard.

## 3. Distinguishing lifecycle actions before mandating destruction

| State / operation | Governance meaning | Key material may still exist? | Reversible? |
| --- | --- | --- | --- |
| **Rotate** | Start using fresh key material for future operations | Both old and new typically remain | Can repoint new writes; does not auto-migrate old data to the new version. |
| **Retire** | Stop using old key for **new tasks**, keep historical read/verify as needed | Typically remains | Exceptions may apply per policy. |
| **Disable / Suspend** | Block calling the key via the management system | Typically remains | Can be re-enabled per permissions and process. |
| **Revoke / Distrust** | Change **trust or permission** status, e.g., revoking a signing certificate | May remain | Not deletion; validity and historical handling follow protocol. |
| **Schedule destruction / Pending deletion** | Queue future destruction | Provider-dependent; usually still retained in management layer | Some providers allow canceling before completion. |
| **Destroy / Zeroize material** | Eliminate secret material within defined scope | Gone from that scope | **Destroyed material itself cannot be resurrected.** |
| **Delete metadata/alias** | Delete name/reference/display resource | Inconclusive | Not proof of cryptographic erasure. |

**Never force one generic state machine onto every KMS/HSM.** One provider schedules deletion on the whole resource, another destroys individual versions, and HSMs use zeroization APIs. Policy definitions must **map to actual platform behavior**.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> RETIRED: Cut over to new key
    ACTIVE --> DISABLED: Isolate during incident
    RETIRED --> ELIGIBLE_REVIEW: Assess dependencies
    DISABLED --> ELIGIBLE_REVIEW: Investigate + retention
    ELIGIBLE_REVIEW --> BLOCKED: Remaining data/unmet conditions
    BLOCKED --> ELIGIBLE_REVIEW: Migration and fresh evidence
    ELIGIBLE_REVIEW --> APPROVED: Dual control
    APPROVED --> PENDING: Schedule destruction
    PENDING --> BLOCKED: Cancel if provider allows
    PENDING --> DESTROYED: Provider completes
    DESTROYED --> [*]
```

The diagram shows an **illustrative governance flow**. Recording `DESTROYED` requires confirming **destruction completed**, not just that the schedule command succeeded.

## 4. Policy mindset: condition-based decisions, not single dates

A solid destruction policy checks at least four condition groups:

1. **Business/legal eligibility:** does any legitimate business or legal obligation still require decryption, signing, or verification?
2. **Cryptographic dependencies:** do any data records, child keys, or backups still depend on the material slated for destruction?
3. **Authorization and change safety:** are actor, approvals, separation of duties, waiting window, and approval freshness valid?
4. **Execution and proof:** invoke the right provider API, track final state, and archive evidence with accurate scope.

Possible decisions:

- `ALLOW_SCHEDULE`: eligible to enter the destruction waiting window.
- `DENY`: hard stop failed; **do not invoke destructive API**.
- `DEFER`: missing evidence or awaiting migration/retention clearance.
- `REVIEW_REQUIRED`: needs exception assessment or legal/incident review.
- `DESTROYED_CONFIRMED`: provider confirmed in-scope material destroyed and audit complete.

**Never accept a user-sent boolean `canDestroy=true` as truth.** All inputs must originate from authoritative records and systems; a boolean may only represent the verified evaluation result.

### 4.1. Mandatory condition matrix

| Control | Policy rule | Minimum evidence | If unmet |
| --- | --- | --- | --- |
| **DEST-01 Exact target** | Target exact resource ID + **key version** + account/region | KMS Describe + bound change request | DENY |
| **DEST-02 Owner** | Identifiable key and data owners | CMDB/registry + approval | DEFER |
| **DEST-03 Purpose** | Approved destruction rationale and impact | Ticket and risk assessment | DENY |
| **DEST-04 No new use** | No new ciphertexts/signatures created with candidate key | IAM, producer config, audits | DEFER |
| **DEST-05 Dependencies** | No *retained* data readable only via this key | Fresh dependency graph | DENY/DEFER |
| **DEST-06 Backup/DR** | Retained backups validated restorable post-destruction | Restore test + backup inventory | DENY |
| **DEST-07 Retention/legal hold** | Zero unresolved retention obligations or legal holds | Clearance from authorized source | DENY |
| **DEST-08 Copies** | Evaluated exported/imported material, caches, and replicas | Custody/copy assessment | DEFER |
| **DEST-09 Separation of duties** | Independent approvals and proper executor rights | Authenticated approvals + IAM | DENY |
| **DEST-10 Fresh approvals** | Approvals unexpired and bound to exact target & snapshot | Versioned ticket + timestamp | DEFER |
| **DEST-11 Freeze & TOCTOU** | Prevent new dependencies after inventorying | Freeze + pre-execution revalidation | DEFER |
| **DEST-12 Waiting/cancel** | Honor waiting window and pre-destruction cancellation | Provider schedule op + alerts | DEFER |
| **DEST-13 Observability** | Auditing and anomaly detection for lingering use | KMS/HSM logs + correlation ID | DEFER |
| **DEST-14 Final confirmation** | Mark Destroyed only when provider confirms destruction | Authoritative state + operation ID | Do not mark "done" |
| **DEST-15 Scope statement** | Never claim beyond verified scope | Evidence report | REVIEW_REQUIRED |

Codes `DEST-xx` are **illustrative internal controls for learning and policy-as-code**, not official clause IDs from an external standard or cloud provider.

### 4.2. Hard stops vs. deferrable conditions

**Hard stop:** wrong target, insufficient permissions, active legal hold, mandatory retained data lacking recovery paths, risk of wiping an active production key. Never let a request enter the destruction queue merely with a warning log.

**Defer:** waiting for inventory sync, restore tests, or owner review. This does not mean eligibility passed, so **do not call destructive APIs**.

**Emergency exceptions** are valid only under an **authorized dedicated runbook** with risk rationale; never turn every hard stop into a `"force=true"` checkbox.

## 5. Data dependencies: the bedrock of destruction policy

**Keys don't only have callers; keys have dependent data.** Model the dependency graph:

```mermaid
flowchart LR
    K["KEK invoice/prod:v3"] --> D1["Wrapped DEK A"]
    K --> D2["Wrapped DEK B"]
    K --> D3["Wrapped DEK C"]
    D1 --> L["Live invoice DB"]
    D2 --> A["Cold archive"]
    D3 --> B["DR backup snapshot"]
    S1["invoice-reader"] -.-> K
    S2["monthly-exporter"] -.-> K
    S3["backup-restore"] -.-> K
```

Even after `invoice-writer` switches to v4 and stops writing under v3, these three datasets may still need v3 to **Unwrap**.

### 5.1. Sources you must check

- **Live data**: DB tables, object storage, files/records holding key IDs/versions.
- **DEK/key hierarchy**: wrapped keys, derived-key dependencies, KEK/master key layers.
- **Backups/snapshots**: copies kept under retention, offline media, or cold archives.
- **DR/cross-region**: replicas, standby clusters, backup infrastructure, physical media.
- **Batches/queues**: infrequent jobs, retried tasks, unprocessed messages.
- **External consumers**: partners, offline devices/agents, clients caching older public keys.
- **Caches/exports**: previously exported key material, DEKs in memory, files, external vaults.
- **Signatures & verification evidence**: public keys, certificates, trusted timestamps, CRL/OCSP per obligations.
- **Audit/legal**: artifacts required for forensics or transaction proof.

**Zero recent usage logs does not prove zero dependencies.** Archives may be read years later; backup services only restore during outages.

### 5.2. Distinguish "stopped for new use" from "no longer needed for old reads"

A **cryptoperiod** can include phases:

- **Originator-use period**: key may produce new ciphertexts/signatures.
- **Recipient-use period**: key remains needed to decrypt/verify existing data.

Depending on key type and applicable standards, both periods rarely end simultaneously. Transition a version to **legacy-read/decrypt-only** before destroying if historical data remains readable.

Example:

```yaml
key: invoice-kek/prod
new-use-version: v4
legacy-decrypt-versions:
  - v2
  - v3
candidate-for-destruction:
  - version: v1
    dependencyStatus: CLEARED
    restoreStatus: VERIFIED
```

This is a **policy sketch**, not a real KMS format. Never substitute this configuration for live IAM and data verification.

### 5.3. Retained backups are real blockers

Suppose the live DB rewrapped all DEKs to v4, yet backups still store DEKs wrapped under v3. If those backups ever need restoration, destroying v3 turns them into **unreadable backups**.

Policy must ask:

1. Which backups must remain recoverable?
2. Can they be safely **migrated/rewrapped**?
3. Did a **restore test** succeed against real backups using only the keys that will remain afterward?
4. When backups expire from retention, is there expiry evidence and compliant disposal?
5. Are offline or third-party copies included in inventory?

You don't always have to rewrap every backup if the policy goal is **intentional crypto-shredding** and retention permits; yet whenever data is declared still retained, destruction requires **evidence that recoverability stays intact**.

## 6. Cryptographic erasure: when does destroying a key count as deleting data?

**Cryptographic erasure (crypto-shredding)** renders ciphertexts **practically undecryptable** by destroying essential key material. It differs from **physical ciphertext erasure** and relies on sound assumptions about the encryption scheme.

```mermaid
flowchart TD
    P["Plaintext"] --> E["AEAD encrypt with random DEK"]
    K["DEK/valid recovery path"] --> E
    E --> C["Ciphertext remaining on disk/backup"]
    K --> X["Destroy all copies/recovery paths in scope"]
    X --> Y["No secret left for AEAD decrypt"]
    C --> Y
```

### 6.1. Conditions that must hold

A crypto-erasure policy must verify:

1. Data was encrypted using **approved algorithms, modes, and key strengths** (e.g., proper AEAD).
2. DEKs/KEKs have **sufficient entropy**; unrecoverable via weak seeds or guessable passwords.
3. No **plaintext DEKs** exist outside control, no wrapped DEKs remain unlockable by another KEK, and no unhandled backups/key escrow exist.
4. No **plaintext remains in logs, search indexes, thumbnails, exports, caches, temp files, or partner systems** if policy claims data deletion.
5. Recovery paths via KMS/HSM, DR, key replicas, and imported/exported material are evaluated within scope.
6. No severe scheme flaws (such as **AES-GCM nonce reuse**) invalidate confidentiality assumptions.
7. Workflow satisfies **retention/legal holds** and captures evidence.

**Deleting a cloud KEK copy does not erase exported DEKs or plaintext already copied by an attacker.** Thus, crypto-erasure is a scoped, conditional conclusion, never an unconditional blanket promise.

### 6.2. Blast radius by key type

| Key slated for destruction | Potential impact scope |
| --- | --- |
| **Per-object DEK** | One object or data partition under that DEK. |
| **KEK shared by many DEKs** | Thousands or millions of objects lacking alternate unwrap paths. |
| **Shared HMAC secret** | Multiple producers/verifiers and verification of historical MACs. |
| **Signing private key** | Halts new valid signatures within managed boundary; does not make past signatures mathematically false. |
| **Private KEM/decryption key** | Breaks decapsulation/decryption of historical stored items if no backup/alternate path remains. |
| **Root/master key** | Broad impact across child key hierarchies or trust chains. |

Policy must require **risk review by key type**. Never use a simple "count ciphertexts" checklist for signing private keys and KEKs while ignoring public verification evidence.

## 7. Policies for digital signatures, JWTs, MACs, and KEMs

### 7.1. Private signing keys and historical verification

For Ed25519, ECDSA, or RSA-PSS, the **private key** signs and the **public key** verifies. Destroying the private signing key:

- Stops **creating new signatures with the destroyed material** inside the managed boundary.
- **Does not make `Verify(publicKey, message, signature)` return false** for already-existing valid signatures.
- Does not erase forged signatures created **before** destruction if the signing key or `Sign` permission was compromised.
- May still require retaining public keys, X.509 certificates, CRL/OCSP, trusted timestamps, issuance metadata, or long-term signature evidence.

Policy should separate **signing material destruction** from **public verification material retention**. Never destroy verification evidence chains for issued documents while verification obligations remain.

### 7.2. JWT/JWS depends on verifier trust state

For signed JWT access tokens, destroying the private signing key **does not revoke already-issued tokens**: resource servers can keep verifying with the old public key in JWKS and accepting unexpired tokens.

To terminate trust in an old key, govern **issuer, key ID/`kid`, JWKS caches, denylists/introspection, expiration, and verifier trust policies** per protocol.

Especially when a private key leaks, **rotating + destroying at the issuer is not enough** if verifiers keep accepting attacker-forged tokens under the old public key.

### 7.3. HMAC/MAC keys

HMAC uses a shared secret for both MAC creation and verification. Destroying the entire HMAC secret can render historical records **unverifiable** unless alternative evidence or procedures exist.

Policy must specify secret retention duration, historical verification capability, separation between MAC generators and checkers inside KMS/HSM where supported, and when full material destruction may proceed.

### 7.4. Private KEM decapsulation keys

With KEM, recipients need the **private decapsulation key** to recover shared secrets from encapsulations. Premature destruction renders historical ciphertexts/envelopes unreadable. For a leaked static key, destroying the primary copy likewise fails to invalidate leaked copies.

Policy must inventory encapsulations, data envelopes, and backups; if needed, **re-encapsulate or rewrap DEKs** under a secure protocol. Never just overwrite `keyVersion` in metadata and pretend ciphertexts moved to a new key.

## 8. Permissions, dual control, and separation of duties

**Key destruction permissions** normally carry higher impact than reading metadata or routine key usage. Anyone holding `Decrypt` must not automatically hold `ScheduleDeletion` or `DestroyKeyVersion`; anyone executing destruction must not self-approve every precondition.

### 8.1. Roles and responsibilities

| Role | Responsibility | Must not unilaterally do |
| --- | --- | --- |
| **Key/service owner** | Propose destruction, document purpose and consumers | Bypass security/retention approvals. |
| **Data owner** | Confirm retained data, deadlines, and readability-loss impact | Delete key material directly without admin controls. |
| **Security owner** | Approve cryptographic controls, incident handling, blast radius | Alter evidence or approve on behalf of data owner. |
| **Backup/DR owner** | Verify backups, restores, replicas, and recovery conditions | Guess that backups are no longer needed. |
| **Legal/compliance** | Confirm legal hold/retention clearance when applicable | Override technical evidence. |
| **Key administrator** | Execute exact KMS/HSM APIs per permissions and tickets | Self-approve destruction without review. |
| **Auditor** | Evaluate workflow, events, scope, and outcomes | Read raw keys or invoke destructive APIs directly. |

Models may use **four-eyes / dual approval**, **just-in-time** privileges, or split policy and execution roles. Enforce these controls via real IAM/workflows rather than just names in meeting minutes.

### 8.2. Binding approvals to targets

A valid approval must bind:

- **Exact resource ID + exact key version**, tenant/account/region, and environment.
- **Reason**, risk tier, expected data scope, and planned timing.
- **Inventory snapshot ID** and hash/version of approved evidence.
- **Authenticated approver identities and roles**, approval timestamps, and validity expiry.
- **Change ticket**, operation ID, and execution permissions.

Broad approvals like "approve deleting all old billing keys" are unsafe. Whenever targets or inventory shift materially, **re-review** instead of reusing stale approvals.

### 8.3. IAM must not rely on client-side policy-as-code

A Java method returning `ALLOW` **does not replace** KMS key policies and IAM. If the executing service account can delete any key, bypassing the guard causes full damage.

Defense-in-depth design:

1. **Narrow IAM destruction permissions**, conditioned by resource/account.
2. Signed workflow approvals **executed only through controlled services**.
3. Gateways/workers verify tickets/evidence independently of caller assertions.
4. Provider audits/alerts on all schedule/cancel/destroy calls.
5. Foundation keys use dedicated **break-glass** rules with mandatory post-review.

## 9. Two-stage destruction workflow and preventing race conditions

Safe practice typically uses **prepare / execute**, plus an observation window if the provider supports it.

```mermaid
flowchart TD
    A["Change request for exact key/version"] --> B["Inventory + ownership + legal check"]
    B --> C{"Retained dependencies remain?"}
    C -- Yes --> D["DEFER: rewrap/re-encrypt/retention"]
    D --> B
    C -- No --> E["Restore test + external copies assessment"]
    E --> F{"Sufficient evidence?"}
    F -- No --> G["DEFER: gather evidence"]
    F -- Yes --> H["Dual approval + freeze new use"]
    H --> I["Revalidate immediately before action"]
    I --> J{"Did data or approvals change?"}
    J -- Yes --> K["DENY or re-review"]
    J -- No --> L["Schedule destruction per provider"]
    L --> M["Window + alerts + owner notifications"]
    M --> N{"New dependency detected?"}
    N -- Yes --> O["Cancel if still permitted"]
    N -- No --> P["Provider completes destruction"]
    P --> Q["Describe authoritative state + audit"]
    Q --> R["Close ticket with exact scope/evidence"]
```

### 9.1. Preparation phase: stop creating new dependencies on the key

Before destroying, **halt operations creating new data** under the old key version (Encrypt, Wrap, Sign, or Encapsulate per key type). You should:

- Cut producers over to the new key with verification.
- Keep old decrypt/verify active while retained data needs it.
- Alert if the candidate key receives new write traffic.
- Check key state and IAM across **producers, consumers, brokers, and batch jobs**.
- Isolate queues/jobs/retries that might flush delayed writes.

If a process creates a wrapped DEK under v3 right after inventory reported "0 dependencies," destroying v3 immediately breaks data. This is a **TOCTOU race (time-of-check to time-of-use)**. Policy must require **freeze + revalidation** right before scheduling or final destruction.

### 9.2. Waiting windows are not foolproof safety nets

Some KMS platforms support scheduling deletion after a waiting period, allowing **cancellation** before completion. Availability depends on provider, key type, and specific constraints.

Policy must specify:

- Permitted waiting duration/execution windows by risk and vendor contract.
- Owner notification lists and who holds cancellation authority.
- Monitoring for operations still referencing candidate keys.
- How newly discovered dependencies trigger **cancellation while still possible**.
- Behavior when a provider lacks pending deletion/cancellation.
- Criteria to declare final state once the waiting period elapses.

Never hard-code "all KMS platforms have a 7- or 30-day wait" into shared logic, and never treat a `schedule` call as completed destruction.

### 9.3. Post-execution checks must use authoritative sources

After the destructive call, collect:

1. Operation ID, executing identity, timestamp, API, and target.
2. **Authoritative state** from KMS/HSM confirming material/version was destroyed or no longer exists per contract.
3. Assessment evidence for replicas/imported material/external copies within scope.
4. Smoke test results designed to verify usage paths ceased (not just seeing `PermissionDenied`).
5. Ticket closure log, owner notification, record retention, and scope summary.

**A single `Decrypt` error does not prove destruction**: it could stem from Disabled state, IAM deny, wrong key ID, or network timeout.

## 10. Applying destruction policy to real KMS/HSM platforms

No universal `destroyKey()` API fits every environment. Only call APIs **published and tested for the provider**.

### 10.1. KMS-generated non-exportable keys

This is the cleanest model to govern: private material stays inside the KMS/HSM boundary without exporting to apps. Policy can reconcile key IDs/versions, replicas, provider states, IAM, and audits to verify destruction scope.

Still, **non-exportable does not prevent unauthorized API use**: compromised accounts holding `Sign`, `Decrypt`, `Unwrap`, or `Decapsulate` can still call the API. During incidents, assess **permission abuse** before deciding to destroy.

### 10.2. Imported key material / BYOK

If a key was generated externally and imported into KMS, copies may still exist:

- Original copy on the generating system.
- Source HSM backups.
- Temporary exports, build/provisioning hosts.
- Copies in other KMS platforms/regions/partners.

Deleting **imported material in one KMS** does not erase originals and exports elsewhere. Destruction policy requires a **custody inventory** and per-location confirmation. Where external copies cannot be verified, state scope limitations accurately and keep an open finding.

### 10.3. HSMs and key zeroization

In HSMs, zeroization, deleting a key object, wiping a partition, or device-level destruction carry **very different scopes**. Never use a device-wide wipe in place of destroying one key version if other keys would be affected.

Verify firmware/partitions, key attributes, backup/replication, dual control, audit events, recovery procedures, and module limits. Never infer from "FIPS validated" that every application delete satisfies full multi-copy erasure requirements.

### 10.4. Files/keystores inside applications

If a private key lived in files, Java KeyStores, volumes, containers, or VM snapshots, unlinking a file does not guarantee erasure across SSD wear-leveling, journals, snapshots, and backups. Apply **media sanitization** or crypto-erasure approved by policy and infrastructure.

In Java, `Arrays.fill(secretBytes, (byte) 0)` shortens secret residency **inside app-owned arrays**, yet the JVM/GC/native providers may hold copies. Never treat zeroing an array as proof the entire system destroyed the key.

### 10.5. Permission revocation vs. destruction

- `IAM Deny` stops an identity from using a key within an execution boundary.
- `Disable` blocks usage at the provider by state.
- `Revoke certificate/JWKS trust` alters signature acceptance policy.
- `Destroy` eliminates key material within managed scope.
- `Crypto-erasure` is the security outcome regarding **data decryptability** when preconditions hold.

Never substitute one operation for another without evaluating the true objective.

## 11. Planned destruction policy: recommended runbook

### Step 1 — State rationale and scope

Submit a request specifying key ID/version, key type, owner, region, environment, expected impact, target date, destruction reason, and datasets. Distinguish **migrating to retire technical debt** from **intentional crypto-erasure**.

### Step 2 — Bidirectional inventory

Query both **key -> services/operations** and **key -> encrypted data/backups/dependencies**. List producers, consumers, verifiers, gateways, batches/DR, external systems, and material copies. Never conclude non-use from recent-activity logs alone.

### Step 3 — Freeze new dependencies

Move new Encrypt/Wrap/Sign/Encapsulate traffic to the replacement key version as needed. Block legacy write paths via policy/IAM or application controls; retain Legacy Decrypt/Verify if obligations remain.

### Step 4 — Migrate and verify

- **Rewrap** DEKs if replacing only the KEK while the DEK stays trustworthy.
- **Re-encrypt** data with a fresh DEK if the data-encrypting key leaked or policy requires.
- Migrate verifiers/JWKS and key registries for digital signatures.
- Migrate ciphertexts/encapsulations when changing KEM/private decryption keys.
- Reconcile record counts, AEAD tags/AD, format version compatibility, and backup restores.

### Step 5 — Check data policies

Confirm retention, legal holds, partner contracts, archives, and forensic records. When obligations are unclear, pick **DEFER** rather than risking irreversible data loss.

### Step 6 — Validate approvals

Require independent approvals bound to exact version and inventory snapshot, checking executor IAM/principals. Execute destruction inside controlled workflows with change/break-glass logging.

### Step 7 — Schedule, monitor, destroy

Call the appropriate provider API and record the operation ID. If a waiting window exists, monitor and allow cancellation per process; if none exists, enforce stricter pre-execution approvals.

### Step 8 — Verify and close

Read back authoritative state, combine audit/custody evidence, and confirm scope. Store records for auditors; never log raw keys or sensitive data. Watch for lingering requests referencing the destroyed version to catch unmigrated callers.

## 12. Emergency destruction and key compromise response

A **compromised key** does not automatically mean destroying it immediately at any cost. Often the right priority is **isolating permissions**, preserving forensic evidence, and moving services to clean keys, rather than destroying the sole key needed to read legally retained data.

### 12.1. If an identity authorized to use the key is compromised

Suppose an HSM holds a **non-exportable** private signing key, yet a service account allowed to call `Sign` is breached.

Priority actions:

1. Revoke compromised sessions/credentials, grants, and IAM roles.
2. Preserve `Sign`/`Decrypt` logs and approvals/transcripts if available.
3. Assess timestamps and payloads of unauthorized operations.
4. Consider rotation, trust revocation, disabling, or destruction based on severity and evidence.
5. Verify all verifiers/consumers updated their policies.

Destroying the private key stops **signing through that HSM**, yet cannot erase already-issued signatures. To withdraw trust, update **public-key trust/issuer/certificate status** per protocol.

### 12.2. If key material was exported

If an adversary copied a DEK/KEK/private key:

- Destroying the KMS copy **does not erase the stolen copy**.
- Rewrapping the KEK **does not revoke an old DEK** the adversary holds.
- Rotating a signing key **does not erase forged signatures** already created by the attacker.
- Internal crypto-erasure **does not delete plaintext** the attacker already downloaded.

Incident response must cover **affected data and time windows, backups, key dependencies, verification trust, notifications, and legal duties**. You may need to re-encrypt under new DEKs, rotate tokens, revoke certificates, or migrate KEM key pairs.

### 12.3. What may emergency exceptions skip?

An authorized exception may **shorten workflow steps or waiting windows** if the provider allows, yet must never silently bypass foundational hard stops like verifying exact targets, execution authority, and informed data-loss sign-off.

| Scenario | Priority direction | Must not assume |
| --- | --- | --- |
| Signs of Sign-account breach, private key stays non-exportable | Block IAM/disable, investigate, rotate/revoke trust as needed | Never assume private material was exported without evidence. |
| KEK leaked, live data still needs reading | Isolate, move to new key, assess impact/rewrap/re-encrypt | Destroying old KEK does not re-secure already leaked data. |
| Key protecting data subject to valid deletion request | Check retention/backups/copied keys, execute scoped crypto-erasure | Deleting KEK in one place does not erase all copies. |
| HSM root key faces imminent severe abuse | Run emergency playbook, emergency approvals, and trust recovery | Never reflexively run a device-wide zeroize command. |

**Emergency processes** should be pre-built, including authorized identities, alternate approvers, evidence preservation, and post-review. Never design exceptions on the fly mid-attack.

## 13. Policy-as-code: expressing policy as verifiable data

Policies can be versioned and evaluated automatically, provided **enforcement consumes authenticated data** rather than trusting inputs from the destruction requester.

Illustrative YAML example:

```yaml
policyId: cryptographic-key-destruction
policyVersion: 3
scope:
  environments: [production, staging]
  targetGranularity: exact-key-version
defaults:
  decision: DENY
  newUseFrozen: required
  dependencyInventoryFreshnessHours: 24
  requireNoUnresolvedDependencies: true
  requireBackupRestoreEvidence: true
  requireRetentionClearance: true
  requireExternalCopyAssessment: true
  requireAuditLogging: true
approval:
  requiredDistinctRoles: [data-owner, security-owner]
  disallowSelfApproval: true
  maxApprovalAgeHours: 72
  bindTo:
    - resourceId
    - keyVersion
    - environment
    - inventorySnapshotId
execution:
  scheduleWhenProviderSupports: true
  revalidateImmediatelyBeforeSchedule: true
  waitForAuthoritativeDestroyedState: true
  requireProviderOperationId: true
reporting:
  retainEvidenceRef: true
  describeDestructionScope: true
  neverStoreRawKeyMaterial: true
emergency:
  requireApprovedRunbook: true
  preserveForensicEvidence: true
  additionalSecurityReview: true
```

**Values like 24 hours or 72 hours merely illustrate policy versioning**, not mandatory standards for every system. Organizations choose values based on threat model, data velocity, retention horizons, and provider features.

Policy-as-code promotes **consistency and auditing**, yet checking `dependencyInventoryFreshnessHours` in code does not guarantee the inventory is complete. You still need reliable discovery, owner review, and real-world reconciliation.

### 13.1. Keep evaluation state separate from key material state

A record may hold:

```json
{
  "requestId": "CHG-2026-0910",
  "target": {
    "resourceId": "invoice-kek/prod",
    "version": "v3",
    "environment": "production"
  },
  "policyVersion": 3,
  "preflightDecision": "DEFER",
  "blockers": [
    "BACKUP_STILL_REQUIRES_KEY",
    "RESTORE_EVIDENCE_MISSING"
  ],
  "providerMaterialState": "RETIRED",
  "destructionOperationId": null
}
```

Recording `DEFER` on a ticket must never alter KMS state to Destroyed. Even when policy yields `ALLOW_SCHEDULE`, that is only **permission to schedule**, not proof of destruction.

## 14. Java 17: destruction preflight decision engine example

The example below illustrates **policy blocking destruction based on exact target, retention, dependencies, approvals, and restore proof**. It intentionally **never calls KMS/HSM** and **destroys no keys**. Its result serves as a preflight layer preceding governance workflows with independent IAM and approvals.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class KeyDestructionPolicyDemo {

    enum MaterialState {
        ACTIVE, RETIRED, DISABLED,
        PENDING_DESTRUCTION, DESTROYED
    }

    enum DecisionType {
        DENY, DEFER, ALLOW_SCHEDULE
    }

    record KeyTarget(
        String resourceId,
        String version,
        String environment,
        MaterialState state
    ) {}

    record Dependency(
        String reference,
        boolean stillRequiredForReadOrRestore
    ) {}

    record Approval(
        String actorId,
        String role,
        Instant approvedAt
    ) {}

    record TrustedEvidence(
        String inventorySnapshotId,
        Instant inventoryObservedAt,
        boolean newUseFrozen,
        boolean retentionAndLegalHoldCleared,
        boolean backupRestoreValidated,
        boolean externalCopiesAssessed,
        List<Dependency> dependencies,
        List<Approval> approvals
    ) {}

    record Request(
        String resourceId,
        String version,
        String environment,
        String changeTicket,
        String requesterId
    ) {}

    record Evaluation(
        DecisionType decision,
        List<String> blockers
    ) {}

    static Evaluation evaluate(
        KeyTarget target,
        Request request,
        TrustedEvidence evidence,
        Instant now
    ) {
        List<String> blockers = new ArrayList<>();
        if (target == null || request == null
                || evidence == null || now == null) {
            return new Evaluation(
                DecisionType.DENY, List.of("Missing trusted input")
            );
        }

        if (!Objects.equals(target.resourceId(), request.resourceId())
                || !Objects.equals(target.version(), request.version())
                || !Objects.equals(target.environment(),
                                   request.environment())) {
            blockers.add("TARGET_MISMATCH");
        }

        if (target.state() != MaterialState.RETIRED
                && target.state() != MaterialState.DISABLED) {
            blockers.add("KEY_NOT_RETIRED_OR_DISABLED");
        }

        if (request.changeTicket() == null
                || request.changeTicket().isBlank()) {
            blockers.add("CHANGE_TICKET_MISSING");
        }

        if (!evidence.newUseFrozen()) {
            blockers.add("NEW_CRYPTO_USE_NOT_FROZEN");
        }

        if (!evidence.retentionAndLegalHoldCleared()) {
            blockers.add("RETENTION_OR_LEGAL_HOLD_UNRESOLVED");
        }

        if (!evidence.backupRestoreValidated()) {
            blockers.add("RESTORE_TEST_NOT_VERIFIED");
        }

        if (!evidence.externalCopiesAssessed()) {
            blockers.add("EXTERNAL_COPIES_NOT_ASSESSED");
        }

        if (evidence.inventorySnapshotId() == null
                || evidence.inventorySnapshotId().isBlank()
                || evidence.inventoryObservedAt() == null
                || evidence.inventoryObservedAt().isAfter(now)
                || Duration.between(
                    evidence.inventoryObservedAt(), now
                ).compareTo(Duration.ofHours(24)) > 0) {
            blockers.add("INVENTORY_NOT_CURRENT");
        }

        if (evidence.dependencies() == null) {
            blockers.add("DEPENDENCIES_UNKNOWN");
        } else {
            boolean stillRequired = evidence.dependencies()
                .stream()
                .anyMatch(Dependency::stillRequiredForReadOrRestore);
            if (stillRequired) {
                blockers.add("REQUIRED_DATA_DEPENDENCY_REMAINS");
            }
        }

        if (evidence.approvals() == null
                || request.requesterId() == null) {
            blockers.add("APPROVALS_UNKNOWN");
        } else {
            // Two roles must come from TWO independent actors, excluding requester.
            String dataOwner = null;
            String securityOwner = null;

            for (Approval a : evidence.approvals()) {
                if (a == null || a.actorId() == null
                        || a.role() == null || a.approvedAt() == null
                        || a.actorId().equals(request.requesterId())
                        || a.approvedAt().isAfter(now)
                        || Duration.between(a.approvedAt(), now)
                            .compareTo(Duration.ofHours(72)) > 0) {
                    continue;
                }
                if ("data-owner".equals(a.role())) {
                    dataOwner = a.actorId();
                } else if ("security-owner".equals(a.role())) {
                    securityOwner = a.actorId();
                }
            }

            if (dataOwner == null || securityOwner == null
                    || dataOwner.equals(securityOwner)) {
                blockers.add("DUAL_APPROVAL_MISSING");
            }
        }

        boolean hardStop = blockers.contains("TARGET_MISMATCH")
            || blockers.contains("KEY_NOT_RETIRED_OR_DISABLED")
            || blockers.contains("CHANGE_TICKET_MISSING")
            || blockers.contains("RETENTION_OR_LEGAL_HOLD_UNRESOLVED")
            || blockers.contains("DUAL_APPROVAL_MISSING");

        return blockers.isEmpty()
            ? new Evaluation(
                DecisionType.ALLOW_SCHEDULE, List.of()
            )
            : new Evaluation(
                hardStop ? DecisionType.DENY : DecisionType.DEFER,
                List.copyOf(blockers)
            );
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T09:00:00Z");

        KeyTarget target = new KeyTarget(
            "invoice-kek/prod", "v3", "production",
            MaterialState.RETIRED
        );

        Request request = new Request(
            "invoice-kek/prod", "v3", "production",
            "CHG-2026-0910", "key-operator"
        );

        TrustedEvidence evidence = new TrustedEvidence(
            "inventory-v3-2026-11-28",
            now.minusSeconds(3600),
            true,  // No new use
            true,  // Retention checked
            false, // Backup restore has NOT passed
            true,  // Copies assessed
            List.of(
                new Dependency("live-db", false),
                new Dependency("backup-october", true)
            ),
            List.of(
                new Approval("owner-1", "data-owner",
                             now.minusSeconds(7200)),
                new Approval("owner-2", "security-owner",
                             now.minusSeconds(7200))
            )
        );

        Evaluation result =
            evaluate(target, request, evidence, now);

        System.out.println(result.decision()); // DEFER
        result.blockers().forEach(System.out::println);
        // RESTORE_TEST_NOT_VERIFIED
        // REQUIRED_DATA_DEPENDENCY_REMAINS
        // No actual destroy or schedule action occurs.
    }
}
```

### 14.1. Meaning of the decision

Even though target v3 is `RETIRED`, two roles approved, and new-use is frozen, the outcome stays **DEFER** because:

- Last month's backup still depends on key v3.
- Restore tests for the retained dataset **have not been verified**.

**Never force the engine to return `ALLOW` by altering evidence fields without verification.** The organization must migrate/resolve retention and prove retained backups restore cleanly using only the keys planned to survive.

### 14.2. Limitations to address before production

- `TrustedEvidence` **must come from trusted sources**, never booleans filled in by callers.
- `Approval.actorId` and `role` must be authenticated by IAM/workflow systems and **bound to the exact key, version, ticket, and snapshot**. The example illustrates role/actor checks only.
- `TARGET_MISMATCH`, missing tickets, wrong states, missing dual approval, or unresolved legal holds classify as **DENY**; missing supplyable evidence returns **DEFER**. Real policy must verify every data source before deciding.
- Inventory freshness does not prove **completeness**; discovery evidence and owner review are needed.
- An empty `dependencies` input does not prove zero dependencies remain.
- After preflight, **TOCTOU** risk remains; freeze writes and revalidate right before scheduling.
- Never trust `MaterialState` from a request; read from KMS/HSM.
- Approvals must separate **requester, approvers, and executor** per organizational policy.
- Never equate `ALLOW_SCHEDULE` with `DESTROYED`; track provider operations and authoritative final states.
- KMS/HSM must still enforce IAM/service policies blocking API calls outside the workflow.
- Fail safely when inventory/evidence services are unreachable, logs are missing, or legal holds are ambiguous.

**This is a decision-logic illustration**, not a KMS SDK, production policy library, or legal compliance guarantee.

## 15. Audit trail, evidence, and policy retention

Destruction policy must specify **which evidence must be retained**, for how long, and who may access it. Evidence never needs to store secrets.

### 15.1. Minimum records

| Group | Content | Purpose |
| --- | --- | --- |
| **Request** | Exact target ID/version/region, rationale, owner, ticket | Proves scope and intent. |
| **Policy** | Policy ID/version, rule set, `ALLOW/DEFER/DENY` outcome | Reconstructs decision reasoning. |
| **Inventory** | Snapshot ID, dependencies, service consumers, backups, external copies | Proves data-loss evaluation. |
| **Migration** | Record counts moved, rewrap/re-encrypt results, validation | Proves retained data migrated. |
| **Restore** | Tested backups, timestamps, AEAD/business recovery results | Proves ongoing recoverability. |
| **Approvals** | Identity/role, timestamp, target binding, validity | Proves dual control. |
| **Provider action** | API, operation ID, actor, schedule time, final state | Confirms real KMS/HSM execution. |
| **Final attestation** | Scope, timestamp, limitations, external copies finding | Prevents overclaiming. |
| **Incident link** | Root cause/compromise window if applicable | Links key destruction to risk remediation. |

Academic event example:

```yaml
event: key.destruction.completed
key_resource: invoice-kek/prod
key_version: v3
environment: production
operation_id: kms-delete-operation-0910
decision_policy: destruction-policy-v3
change_ticket: CHG-2026-0910
inventory_snapshot: inventory-v3-2026-11-28
restore_evidence: dr-test-0910
approval_refs:
  - data-owner-approval
  - security-owner-approval
final_state: provider-confirmed-destroyed
confirmed_at: "2026-11-29T03:00:00Z"
scope: provider-managed-key-version
external_copy_review: completed-with-recorded-limitations
```

**Never log private keys, plaintext DEKs, shared secrets, passwords, tokens, plaintext, or temporary key exports.** Key IDs, service owners, and dependency graphs can also be sensitive, requiring dedicated access controls, integrity, retention, and auditing.

### 15.2. Policy metrics to track

- Percentage of destruction requests **DENIED/DEFERRED** due to remaining dependencies.
- Count of `RETIRED` key versions past cryptoperiod still holding readable data.
- Percentage of backups/DR with restore evidence for keys slated for destruction.
- Count of uninventoried external key copies/imported materials.
- Count of key destroy actions lacking tickets or dual approval.
- Count of pending operations canceled after discovering new dependencies.
- Elapsed time from `ALLOW_SCHEDULE` to `DESTROYED_CONFIRMED`.
- Count of consumers still calling candidate keys post-freeze/cutover.
- Count of emergency exceptions and post-review status.

Never treat "destroy as many keys as possible" as the sole metric. A good policy **blocks destruction at the right time** to prevent data loss or retention violations.

## 16. Case study: invoice system KEK destruction policy

### 16.1. Context

`invoice-archive-prod` encrypts each invoice with a random DEK under AES-256-GCM, then wraps each DEK with KMS KEK v3. After rotation, v4 handles new invoices.

```text
invoice:
  ciphertext + authentication tag
  data_nonce + aad_schema_version
  wrapped_dek
  kek_id = invoice-kek/prod
  kek_version = v3 or v4

KMS:
  invoice-kek/prod:v3 = RETIRED_FOR_NEW_USE
  invoice-kek/prod:v4 = ACTIVE_FOR_NEW_USE
```

Operations proposed destroying v3 after reporting the live database was "100% migrated."

### 16.2. Inventory uncovers unhandled dependencies

| Source | Finding | Policy impact |
| --- | --- | --- |
| Live database | Wrapped DEKs rewrapped to v4 | Necessary, not sufficient. |
| Retained prior-day backups | **v3**-wrapped DEKs still present | **BLOCKER** if restore remains required. |
| Batch exporter | No v3 activity for over a month | Does not prove zero dependencies. |
| DR offline copy | Not restore-tested with new key ring | **EVIDENCE MISSING**. |
| KMS audit | Unwrap v3 observed during DR drill | Raises priority to check real dependencies. |
| IAM | Writers lost Wrap v3 | New-use restriction moving in right direction. |

**Decision:** `DEFER`; do not schedule destruction.

### 16.3. Remediation per policy

1. Data owner and backup owner identify which snapshots must remain retained.
2. Where backups can migrate, run safe rewrap with AEAD/format checks without breaking backup chains.
3. Where backups will age out of retention, document decisions and expiry proof; never purge early.
4. Run restore drills on retained backups using only the key ring planned to survive destruction.
5. Confirm KMS logs zero new Write/Wrap traffic on v3 post-freeze.
6. Refresh inventory snapshot, approvals, and re-evaluate all DEST controls.
7. Once passed, schedule deletion per contract; monitor and verify final state.
8. Archive scoped final attestation without deleting audit metadata or verification evidence.

### 16.4. What if v3 was compromised?

When v3 **suffered material exposure**, policy shifts from routine migration to **incident response**:

- Block attackers from abusing KMS permissions and preserve evidence.
- Scope wrapped DEKs/ciphertexts the adversary could have captured.
- Switch to clean keys and evaluate whether **re-encrypting with new DEKs** is necessary.
- Weigh trade-offs between rapid destruction of the old key and retained data/backup obligations.
- Notify and audit per severity.

**Destroying v3 in KMS does not recall copied v3 material or previously decrypted plaintext.**

## 17. Common mistakes

| Mistake | Consequence | Right policy |
| --- | --- | --- |
| "Delete any key unused for 30 days" | Rare jobs/backups lose recoverability. | Inventory dependencies and retention. |
| Confusing `Disabled` with `Destroyed` | Falsely believing material was erased. | Query authoritative provider state. |
| Deleting alias and marking `destroyed=true` | Material may still exist. | Call and verify exact version/material APIs. |
| Destroying KEK right after rewrapping live DB | Old snapshots still need KEK. | Backup restore tests and full inventory. |
| Same admin requests and self-approves | Easy accidental wipe or abuse. | Dual control, narrow IAM, time-bound approvals. |
| Trusting `isApproved` boolean from request | Callers can forge fake proof. | Evidence/approvals from authoritative sources. |
| Ignoring imported/exported copies | Fails broad crypto-erasure goal. | Scoped custody assessment. |
| Treating scheduling as completed destruction | Misreporting during pending window. | Track `DESTROYED_CONFIRMED`. |
| Assessing first while services still write to v3 | TOCTOU leaves new data missing its key. | Freeze new use + revalidate. |
| Destroying signing private key and deleting public key/evidence | Breaks compliant verification of historical docs. | Retain verification evidence per policy. |
| Destroying signing key to revoke JWTs | Verifiers may still trust old public key. | Handle trust/JWKS/token revocation separately. |
| Destroying HMAC key without checking historical verify | Breaks historical MAC verification. | Cryptoperiods and dependency records. |
| Using KMS `PermissionDenied` as proof of deletion | Could just be IAM denial or Disabled state. | Describe state + audit + operation proof. |
| Destroying post-compromise and claiming data safe | Adversary may still hold key/plaintext copies. | Incident assessment, re-encryption as needed. |
| Relying on crypto-erasure despite weak crypto or nonce reuse | Secrecy assumptions fail. | Audit schemes, key entropy, and modes. |
| Putting key material in audit reports | Audit store becomes a new secret vault. | Store only metadata, evidence refs, and access controls. |
| Offering unrestricted "force delete" exception | Bypasses hard stops. | Emergency runbook with approvers, bounds, and post-review. |

## 18. Destruction policy test matrix

| Scenario | Expected result |
| --- | --- |
| Wrong resource ID, key version, or environment | **DENY**, never invoke KMS API. |
| Key Active for new encryption operations | **DEFER/DENY**, freeze new use first. |
| Missing data owner or key owner | **DEFER**, establish ownership. |
| Single approver or requester self-approving | **DENY**, require dual control. |
| Valid approval yet expired or mismatched snapshot | **DEFER**, seek fresh approval. |
| Inventory incomplete or stale | **DEFER**, refresh and re-review. |
| Live data holds wrapped DEKs under key | **DENY** until dependencies clear per goal. |
| Live data migrated, backups still need key | **DENY/DEFER**, never treat as finished. |
| Unresolved legal hold | **DENY**. |
| Restore test incomplete | **DEFER**, never treat as PASS. |
| Imported key with unhandled external copies | **DEFER** or state narrow scope per policy. |
| System keeps writing new ciphertexts after inventory | Block operation, refresh snapshot, re-evaluate. |
| Provider returns only `scheduled` | Do not mark `DESTROYED`; monitor pending state. |
| New dependency surfaces during pending deletion | Cancel if provider allows, investigate, and review. |
| Provider `Decrypt` errors while state is Disabled | Never conclude Destroyed. |
| Provider destroyed key while retained backup still needed it | Critical incident; handle data loss and post-mortem. |
| Private signing key destroyed, historical signatures remain | Retain needed public keys/certificates/timestamps. |
| JWT signed by old key still verifies | Enforce trust/revocation policy; destruction is not revocation. |
| KEK leaked prior to destruction | Never claim exfiltrated data is safe again. |
| Key copies in another region | Verify scope and replica/custody policy. |
| Destroy API invoked outside workflow | IAM/audit detects and blocks where feasible. |
| Report contains raw private key or DEK | Hygiene test fails; scrub secrets from audits. |

## 19. Production implementation checklist

Before approving a destruction policy or concrete destruction request:

1. **Scope:** Does policy cover DEKs, KEKs, HMACs, private signing/KEM keys, master/root keys, or imported material?
2. **Exact target:** Is the target an exact key ID/version, tenant, environment, and region—not just an alias?
3. **Intent:** Do you need Retire, Disable, Revoke, or Destroy? Are states confused?
4. **Data:** Does inventory map key versions to ciphertexts/wrapped DEKs, services, archives, batches, and consumers?
5. **Backup/DR:** Do all retained backups pass restore tests using only keys expected to remain?
6. **Cryptographic erasure:** When relying on key deletion, were all key copies, recovery paths, off-boundary plaintext, and scheme strength evaluated?
7. **Retention:** Are legal holds, record retention, investigations, and third-party obligations cleared?
8. **Signatures/MAC/KEM:** Are public verification evidence or historical read keys preserved as needed?
9. **IAM:** Does the executor account hold narrow permissions rather than general production admin rights?
10. **Approvals:** Do two independent parties approve, bound to exact target, fresh evidence, and zero self-approval?
11. **Freeze:** Do producers no longer create new records under the candidate key, with alerts if traffic appears?
12. **TOCTOU:** Are revalidation right before destructive calls and handling of mid-flight policy/target shifts implemented?
13. **Waiting window:** How does the provider handle schedule/cancel; are owners notified with clear timelines?
14. **Provider mapping:** Does the API destroy a key version or the whole resource; how are imported material/replicas handled?
15. **Emergency:** Does the compromise runbook separate permission isolation, trust rotation/revocation, and destruction?
16. **Post-check:** Are operation ID, authoritative final state, scope statement, and audit evidence captured?
17. **Auditing:** Can you trace from request through approvals, inventory, restores, provider action, and conclusion?
18. **Failures:** When evidence is missing, does it fail closed; if mis-destroyed, is an incident and impact plan ready?
19. **Drills:** Were blocked cases tested with **test** data and keys—never trying deletion on production keys?
20. **Record security:** Are raw secrets, key material, DEKs/KEKs, plaintext, and tokens kept out of audits?

**Key takeaway:** **Destruction policy** is not a "Delete key" button. It is a **governance and technical contract** specifying **which exact key may be destroyed, under what conditions, approved by whom, how dependent data/backups are handled, and what evidence confirms completion**. A solid workflow requires **dependency inventories, retention/legal reviews, dual control, freeze and revalidation, provider-accurate execution, full auditing, and honest scope reporting**. Timely destruction reduces risk and enables cryptographic erasure; poorly timed destruction causes irreversible data loss while **failing** to erase secrets or data already copied by attackers.
