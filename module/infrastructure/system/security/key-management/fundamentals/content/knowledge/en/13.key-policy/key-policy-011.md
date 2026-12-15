# Emergency compromise policy (Emergency response policy for cryptographic key compromise)

## 1. What is an emergency compromise policy?

**Emergency compromise policy** is the set of rules defining **when, who is authorized, what actions to take, in what sequence, and with what evidence** when a cryptographic key or **key usage capability** is exposed, suspected compromised, or abused. Policy must enable **halting ongoing damage immediately** without turning an emergency into irreversible key destruction or unaudited changes.

For example, a principal authorized to call KMS **Decrypt/Unwrap** is compromised. The KEK may remain non-exportable inside an HSM, yet the attacker uses KMS as a **decryption oracle**. Simply generating a new KEK without isolating the IAM principal and investigating which DEKs were unwrapped leaves data exposure ongoing.

In the **Key policy** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, emergency policy connects the lifecycle **generate, provision, store, use, rotate, revoke, and destroy** with AES/DEKs/KEKs, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

An enforceable policy must answer six questions:

1. **Trigger:** What signals move the organization into emergency response?
2. **Authority:** Who may block permissions immediately, and who approves irreversible actions?
3. **Scope:** Which key material, versions, data, tenants, consumers, and trust anchors are affected?
4. **Action:** In what order do isolation, suspension, rotation, rewrapping, re-encryption, or revocation occur?
5. **Verification:** Have KMS/HSM, apps, verifiers, caches, backups, and partners actually updated?
6. **Evidence:** Who decided, why, when, what resulted, and what residual risk remains?

> **Note:** Roles, severity tiers, and states in this lesson are reference design models. They are not default states or deadlines for every KMS, HSM, or legal regulation. Each organization must calibrate them to its algorithms, systems, data classification, and approved policies.

## 2. Compromise means more than stolen private keys

Distinguish **exposed key material** from **abused key usage permissions**, as responses differ.

| Situation type | Example | Primary risk |
|---|---|---|
| **Key-material exposure** | Private signing key or plaintext DEK appears in logs, images, or accessed copies | Adversary can use the copy outside KMS/HSM |
| **KMS/HSM API misuse** | Workload token compromised to call Sign, Decrypt, Unwrap | Non-exportable key is still misused unauthorizedly |
| **Unauthorized policy change** | Unknown grant/role granted Encrypt, Sign, or ChangeKeyPolicy | Expands who can use or alter policies |
| **Weak key generation** | Key generated from timestamps or fixed-seed CSPRNG | Key material is predictable even with no theft logs |
| **Algorithm/protocol misuse** | AES-GCM nonce reused with same DEK; flawed ECDSA nonce `k` | Can break confidentiality or authenticity without extracting private keys |
| **Trust compromise** | Public key/JWKS/truststore tampered or certificate mis-issued | Verifiers can accept forged signatures/identities |
| **Distribution/backup exposure** | Key placed in repo, CI artifacts, or mis-permissioned backup | Multiple hard-to-recall copies exist |
| **Suspected compromise** | Sign/Unwrap anomalies, signs of endpoint breach | Needs containment while investigating; avoid over-assuming |

Two questions to investigate independently:

- **Could key bytes have left the protection boundary?** If yes, `DisableKey` in KMS does not stop an adversary using their copy.
- **Could an actor have used the key via API without extracting bytes?** If yes, isolate IAM and audit processed transactions and data.

**Seeing zero `ExportKey` events does not prove a key never leaked.** Evaluate provider capabilities, export settings, existing copies, memory dumps, logs, backups, and observability gaps.

## 3. Assets and impact scope to investigate

| Asset | If compromised | Mandatory questions |
|---|---|---|
| **AES-GCM DEK** | Data under DEK can be decrypted; nonce bugs also hit integrity | Which datasets, key versions, nonces, tags, AAD, and backups? |
| **KEK/KMS key** | Many encrypted DEKs risk being unwrapped | How many tenants, DEKs, grants, API callers, and copies? |
| **HMAC/PSK secret** | Any secret holder can forge MACs | Which parties hold copies; can rotation be synchronized? |
| **Private signing key** | Forged signatures/tokens/vouchers can be minted | Which verifiers, certificates, JWKS, key IDs, and trust windows? |
| **CA/trust root/certificate** | Impersonation, mis-issuance, or trusting wrong identities | Which clients use old truststores or pins? |
| **RNG/DRBG state** | Multiple keys/tokens generated in the same window may be predictable | Since when, which hosts/VMs, which key versions? |
| **Recovery/backup key** | Can unlock multiple datasets and copies | Can recovery paths rotate without breaking legitimate data? |
| **IAM principal** | Multiple keys usable without exposing material | Which Sign/Decrypt/Unwrap calls ran, and were they authorized? |

**Identify the exact key material.** One key alias can shift from v1 to v2; two aliases can also point to the same material. Inventory should combine **provider, account/project, region, key ID, material version, algorithm, usage, origin, owner, and cryptoperiod**.

### 3.1. Blast radius is more than key count

One KEK protecting 10,000 DEKs can be riskier than many isolated DEKs. One signing key serving a shared issuer can hit numerous partners despite being a single key pair. Examine:

- **Data/tenant scope:** who loses confidentiality or decryption availability?
- **Permission scope:** who can Sign, Decrypt, Wrap/Unwrap, Rotate, and ChangePolicy?
- **Trust scope:** which verifiers/JWKS/CAs trust the associated public key?
- **Time scope:** when was the key created, used, and suspected breached; how long is historical data retained?
- **Uncontrolled copies:** where might plaintext keys, tokens, snapshots, and backups linger?

**Never delete a KEK merely because it is suspected compromised** before knowing which encrypted DEKs/backups depend on it; premature destruction can prevent recovering legitimate data.

## 4. Triggers and severity classification

Never write a policy containing just "when a key leaks." Define observable triggers and escalation paths.

| Trigger | Example indicator | Initial response |
|---|---|---|
| **Confirmed secret exposure** | Private key discovered in public repository | Isolate, block use, audit copies, prepare replacement key |
| **Credible suspected exposure** | Heap dump containing DEK saved outside policy | Preserve evidence, restrict permissions, verify scope |
| **Unauthorized Sign/Decrypt** | Anomalous calls by principal/region/tenant | Revoke credentials/grants and audit history |
| **Dangerous policy drift** | Grants or key policies broadened without approval | Block added permissions, reconcile change/audit logs |
| **Weak generation / entropy failure** | RNG producing secrets from fixed seed | Halt new secret generation and quarantine issued keys |
| **GCM nonce collision** | Duplicate `(key, nonce)` pair detected | Halt Encrypt under affected DEK and investigate confidentiality/integrity |
| **Trust compromise** | Issuer/JWKS public key modified unauthorizedly | Block untrusted keys, distribute authoritative trust info |

Illustrative severity levels:

| Level | Reference description | Response cadence |
|---|---|---|
| **Critical** | Production private key/KEK clearly exposed, Sign/Unwrap actively abused, multi-tenant impact | Immediate containment under break-glass authority; incident coordination |
| **High** | Credible exposure evidence, scope still uncertain | Temporarily restrict permissions, investigate, prepare rotation |
| **Elevated** | Small-scope policy drift or unexploited risk discovered | Review per risk SLA, apply compensating controls |
| **Monitoring** | Weak signal, no compromise proof yet | Log finding, gather data, escalate if new indicators appear |

Even a non-exportable key can trigger a **Critical** incident if an attacker holds broad Sign/Decrypt permissions. Never downgrade severity solely because the HSM prevents exporting the private key.

## 5. Policy principles

An emergency compromise policy should rest on:

1. **Contain first, recover safely:** block damage paths and preserve evidence; never rush to destroy.
2. **Least privilege and fail-safe:** emergency permissions are scoped and time-bound; never fall back to weak cryptography.
3. **Version-aware decisions:** target exact key material/version, owner, tenant, and consumers.
4. **Separate duties:** separate coordination, KMS/HSM execution, destruction approval, and independent verification.
5. **End-to-end revocation:** verify KMS/IAM, applications, verifiers, public trust, caches, and backups.
6. **Evidence-based closure:** mark complete only when post-conditions are verified, not upon HTTP 200/ACK.
7. **No silent reinstatement:** genuinely compromised keys must never auto-transition `REVOKED -> ACTIVE` when an incident closes.

**Operational principle:** preserving lawful data decryption and retention duties is part of security; yet availability must never excuse silently re-opening exposed Sign/Unwrap rights.

## 6. Roles, permissions, and break-glass

| Role | Primary responsibility | Not permitted automatically |
|---|---|---|
| **Incident commander** | Prioritizes containment, coordinates, escalates, approves recovery plan | Exporting plaintext DEKs or wiping arbitrary keys |
| **Security responder** | Validates indicators, requests suspend/revoke, investigates | Destroying key material without approval |
| **KMS/HSM operator** | Executes key policies, grants, rotation, reads provider state | Self-approving changes or deleting logs |
| **Accountable key owner** | Purpose, cryptoperiod, dependencies, risk acceptance | Implicitly decrypting/signing all data |
| **Data/application owner** | Data impact, migration, and service recovery | Bypassing key policy |
| **PKI/trust owner** | Updates certificates/JWKS/trust/CRL/OCSP | Using private signing key when only Verify is needed |
| **Independent auditor** | Checks evidence, post-review, and exceptions | Executing destructive operations |

### 6.1. Break-glass mechanism

**Break-glass** must enable halting an attack immediately under governance:

- Clear **trigger/incident ID**; record exact key ID/version, actor, and rationale.
- Strong identity, MFA, and **time-limited (TTL)** elevated access.
- **Minimal scope**: revoke grants or suspend a specific key version, never pre-grant delete-all across the entire key store.
- Independent auditing and alerts whenever emergency privileges activate; users cannot erase trails.
- Mandatory post-incident review and revocation of emergency access afterward.
- **Irreversible actions** typically require dependency inventories, independent approvals, and backup verification.

**Emergency disable** can run immediately with post-review. **Permanent destruction** should normally not be automated solely on initial alerts due to data-loss risk.

### 6.2. Keep break-glass from becoming a backdoor

An overly broad, unmonitored emergency account can itself become the breach vector. Audit credential lifecycles, secret storage, separation of duties, TTLs, operation scope, and complete request evidence.

## 7. Overall workflow: detection to incident closure

~~~mermaid
flowchart TD
    A["Alert or credible compromise signal"] --> B["Triage: key ID/version, owner, scope"]
    B --> C["Contain: IAM, grants, key usage, tokens/sessions"]
    C --> D["Preserve evidence, assess blast radius"]
    D --> E["Generate replacement and prepare consumers"]
    E --> F["Cut over: DEK/KEK, signer, trust, traffic"]
    F --> G["Revoke / retire old material"]
    G --> H["Verify KMS + app + verifiers + caches + backups"]
    H --> I["Restore service, monitor, post-mortem"]
    D --> J{"Evidence still missing?"}
    J -->|Yes| K["Hold containment and investigate further"]
    K --> D
~~~

This is a **logical flow**, not a strict sequential mandate: containment, replacement generation, investigation, and consumer prep can run in parallel per permissions and priority.

### 7.1. Pre-incident preparation

An emergency policy stalls without preparation:

- Key inventory with owner, type, key version, origin, usage, cryptoperiod, provider, tenant.
- Dependency map: KEK -> encrypted DEKs -> ciphertexts/backups; signing key -> certificates/JWKS -> verifiers.
- Tested break-glass IAM, independent logs, and on-call contacts.
- Dedicated runbooks for DEKs, KEKs, HMAC/PSKs, signing keys, TLS, and recovery keys.
- Verified GenerateKey/GenerateDataKey paths via CSPRNG/KMS/HSM.
- Safe cutover/rollback plans avoiding AES-GCM nonce reuse.
- Contacts for data owners, risk owners, compliance, and external partners if notification applies.

### 7.2. Phase 1 — Triage

Open an incident ID; record suspected start time, account/region, key material version, algorithm, owner, principals, services, KMS state, evidence, and confidence level.

Separate **observed facts** from **hypotheses**: an anomalous Decrypt error does not prove private key export, yet absent logs do not prove absence of abuse.

### 7.3. Phase 2 — Containment

Based on risk:

- Revoke compromised credentials/tokens/sessions and unauthorized KMS grants/key policies.
- Suspend/disable keys or block **new Sign/Encrypt/Wrap** at enforcement points.
- Isolate breached hosts/workloads, audit access paths and network controls.
- If signing trust is compromised, coordinate blocking trust in the old key at verifiers.
- Preserve recovery capability for required data under restricted authority; never destroy prematurely.
- **Never** generate temporary keys using `java.util.Random`, timestamps, or hard-coded secrets during KMS issues.

### 7.4. Phase 3 — Impact investigation

Read audits, inspect key origin/export policies, backups, data/ciphertext references, abnormal Sign/Decrypt/Unwrap calls, affected principals, consumers, and trust state.

**Never download plaintext private keys/DEKs to an investigator's laptop just to compare them when metadata and provider APIs suffice.** Investigation itself must never open another leak path.

### 7.5. Phase 4 — Rotation and migration

Generate **genuinely fresh key material** from strong sources, with IAM and owner permissions. Update producers/consumers; for DEKs consider re-encryption, for KEKs rewrap if appropriate, for signing keys distribute public trust, for HMAC synchronize all secret holders.

### 7.6. Phase 5 — Post-condition verification

Query KMS/HSM to confirm banned permissions are actually denied; reconcile app traffic, caches, verifiers, backups, and unmigrated records. Close the incident once **evidence** exists and **residual risk is remediated or accepted by proper authority**.

## 8. State machine during a compromise

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Generate / Import
    PRE_ACTIVE --> ACTIVE: Activate with guard
    ACTIVE --> SUSPENDED: Suspected compromise
    SUSPENDED --> REVOKED: Compromise/risk confirmed
    ACTIVE --> REVOKED: Emergency revoke
    SUSPENDED --> ACTIVE: Cleared + approval
    ACTIVE --> RETIRED: Planned rotation
    RETIRED --> REVOKED: Later discovery
    RETIRED --> PENDING_DELETION: Dependencies cleared
    REVOKED --> PENDING_DELETION: Evidence and recovery handled
    PENDING_DELETION --> DESTROYED: Provider confirms destruction
    DESTROYED --> [*]
~~~

This is an **illustrative model**, not a universal state list across providers. Real systems must separate **business lifecycle state**, **desired state**, **observed KMS/HSM state**, and **public trust propagation**.

| State | Meaning | Emergency action |
|---|---|---|
| **ACTIVE** | Authorized per purpose/cryptoperiod | Restrict permissions if risk surfaces |
| **SUSPENDED** | Temporarily blocked pending investigation | Block physically in KMS/IAM, not just UI |
| **REVOKED** | Permissions or trust withdrawn | Prevent key use; update verifiers/caches/partners as needed |
| **RETIRED** | Stopped for new data/signatures | Never substitute retire for compromise response when key is actively exposed |
| **PENDING_DELETION** | Scheduled for destruction after dependency checks | Never mark DESTROYED until actually destroyed |
| **DESTROYED** | Material destruction confirmed within managed scope | Never assume adversaries lost previously captured copies |

**REVOKED should never auto-revert to ACTIVE.** If an incident proves a false positive while SUSPENDED, resuming needs review and approval; for genuinely leaked material, minting a fresh key is normally safer.

## 9. Runbook for leaked or weakly generated DEKs

**DEKs (Data Encryption Keys)** directly encrypt data with AES-GCM or equivalent AEAD. When a plaintext DEK leaks:

1. Identify the DEK material version and all dependent datasets/objects/tenants/backups.
2. Block **new Encrypt** under the old DEK across all writers, including retries, batches, and multi-region services.
3. Generate an independent fresh DEK via CSPRNG/KMS per policy.
4. Re-encrypt data under the new DEK with proper algorithm/nonce/AAD/tag, verifying readback and integrity.
5. For AES-GCM, enforce **(DEK, nonce)** uniqueness across restarts/failovers and writers.
6. Retain legacy Decrypt under controlled recovery permissions while migration runs.
7. Check backups/retention and test restores before destroying the old DEK.
8. Assess data an adversary could have decrypted before rotation: **rotating keys does not un-leak disclosed info**.

**Never merely rewrap the old plaintext DEK** and call it DEK rotation. Rewrapping changes the DEK's lock, not the DEK material itself.

### 9.1. When AES-GCM nonces collide

Reusing a nonce with the same key can break confidentiality and authenticity. Halt encryption under the flawed setup, identify affected key/nonces/messages, and transition DEKs per evaluated plan. **Never edit the nonce field on old ciphertexts**: ciphertext and tag were computed against the original nonce.

## 10. Runbook for compromised KEK/KMS keys

A **KEK (Key Encryption Key)** can protect many DEKs in envelope encryption. Separate **KEK material exposure** from **API permission abuse**.

### 10.1. Only IAM/API misuse detected

- Isolate abused principals/sessions, grants, key policies, and network paths.
- Identify unauthorized **Unwrap/Decrypt/GenerateDataKey** calls and which DEKs/data may have been exposed.
- Check non-exportability policy, key origin, import/export history, and backups before concluding key bytes leaked.
- Evaluate whether DEKs unwrapped during the abuse window must be replaced and re-encrypted.
- Confirm old calls are rejected and update IAM across all relevant accounts/regions.

### 10.2. KEK material exposed

If an adversary holds the KEK and captured encrypted DEKs, they may unwrap DEKs depending on mechanism and metadata. Take these steps:

1. Generate a new KEK in a secure boundary and block continued use of the old KEK.
2. Inventory all affected encrypted DEKs, tenants, objects, snapshots, and backups.
3. **Never assume rewrapping alone suffices**: the adversary may already have unwrapped old DEKs or captured old encrypted DEKs plus the old KEK.
4. Evaluate generating fresh DEKs and **re-encrypting** potentially impacted data scopes.
5. Never destroy the old KEK before resolving recovery of legitimate data.
6. Revoke permissions and scrub copies; assess already-exposed data.

### 10.3. Planned rotation vs. compromise

If a KEK is uncompromised and rotation is purely routine, **rewrapping DEKs** may suffice when supported. Never apply that shortcut blindly to KEK/DEK compromise incidents.

## 11. Runbook for compromised private signing keys

Private signing keys signing JWTs, vouchers, releases, or certificates require action on **both sides: new-signing permissions and verifier trust**.

~~~mermaid
flowchart TD
    A["Private signing key at risk of exposure"] --> B["Block Sign and isolate IAM principal"]
    B --> C["Generate fresh key material"]
    C --> D["Distribute trusted public key/certificate"]
    D --> E["Cut signer over to new key version"]
    E --> F["Revoke trust in old key per policy"]
    F --> G["Verify JWKS, cert caches, and verifiers"]
    G --> H["Investigate historical signatures/tokens"]
    H --> I["Preserve evidence, destroy private key when eligible"]
~~~

Critical reminders:

- **Disabling in KMS** does not stop an adversary holding a copied private key from signing elsewhere.
- **Public keys still pass Verify mathematically** even after the private key is disabled or destroyed. Verifiers must enforce trust/issuer/certificate policies.
- Signatures produced via HSM while a **workload was compromised** may be cryptographically valid yet **business-unauthorized**.
- Evaluate historical signatures using **trusted creation timestamps, key/certificate status, audits, and legal obligations**. Never blindly label all past items forged or blindly trust all of them.
- Public verification keys/certificates may need to remain after private key destruction for forensics, retention, and historical checks.

### 11.1. JWT/JWS, `kid`, and JWKS caching

Switching the signer from v1 to v2 does not complete revocation if any service caches public key v1 and keeps accepting attacker-minted tokens. Verify **issuer, audience, expiration, algorithm allowlist, `kid` mapping, trusted JWKS source, cache TTL, and token revocation**.

**`kid` is only a key identifier**, not proof of identity or trust; never fetch public keys from untrusted token-specified locations.

## 12. Runbook for HMAC/PSK, TLS, and session keys

### 12.1. HMAC/shared secrets

When an HMAC/PSK secret leaks:

1. Inventory all secret holders, APIs/tenants, and versions.
2. Block or restrict accepting new MACs under the old key per risk.
3. Generate an independent fresh secret and distribute over authenticated channels.
4. Define a transition window only if needed, with anti-replay, tight scope, and short duration.
5. Purge old copies from secret managers, consumers, CI/deployments, and backups per procedure.

**Anyone knowing an HMAC key can create valid MACs**, so a valid MAC never proves which secret holder produced it.

### 12.2. TLS signing keys and ephemeral agreement

If a TLS certificate's signing private key leaks, attackers can impersonate new handshakes while clients still trust the old key. Issue new keys/certificates, update trust, and apply appropriate revocation mechanisms.

**Forward secrecy** from properly executed (EC)DHE sessions protects past traffic when *only* the long-term authentication key leaks later, yet **gives no guarantee** if ephemeral secrets, traffic keys, key logs, plaintext, or session state leaked. Investigate based on actual protocol and evidence.

### 12.3. Session tickets, PSKs, and tokens

Session resumption ticket keys/PSKs follow distinct lifecycles. Rotating a certificate alone does not invalidate active session tickets, bearer tokens, or credentials. Check **lifetimes, scopes, replay, acceptance of issued sessions, and storage locations**; revoke/rotate each component accordingly.

## 13. KMS/HSM, registry, and verifiers: three layers that must stay in sync

A key registry might mark **REVOKED** while:

- KMS still reports **Enabled** and IAM lets a principal call Decrypt.
- An app caches a **key reference** and keeps encrypting with the old DEK.
- JWT/TLS verifiers keep trusting the revoked **public key/certificate**.
- An offline batch job hasn't fetched the updated policy.
- Backups/recovery still hold copies of the KEK or dependent encrypted DEKs.

Therefore policy must separate:

| Component | State to observe | Emergency post-condition |
|---|---|---|
| **Registry/control plane** | desiredState, materialVersion, incident ID, revision | Exact target version and decided policy recorded |
| **KMS/HSM provider** | observed key state, grants, key policy, API outcomes | Prohibited operations actually denied |
| **IAM/workloads** | Tokens, roles, principals, key permissions, STS/sessions | Compromised identities can no longer use key |
| **Producers/encryptors/signers** | Key version used for new creation | No new data/signatures minted with suspected key |
| **Consumers/decryptors** | Key references, permissions, fallbacks, caches | Historical processing limited to approved recovery rights |
| **Verifiers/trust stores** | Public keys/JWKS/certificates, caches, issuer/trust policy | Never accept revoked keys for new operations |
| **Backups/DR** | Encrypted DEKs, old KEKs, key escrow | Valid recovery plan verified prior to destruction |

~~~mermaid
flowchart TD
    I["Incident command + security approval"] --> W["Transition workflow"]
    W --> R["Registry desired state / revision"]
    W --> K["KMS/HSM, IAM & grants"]
    W --> C["Application producers/consumers"]
    W --> V["PKI/JWKS/Verifier trust"]
    K --> O["Provider observed state"]
    C --> P["Key/version in active traffic"]
    V --> T["Trust propagation evidence"]
    O --> Q{"Post-conditions met?"}
    P --> Q
    T --> Q
    Q -->|No| E["Hold containment; retry & reconcile"]
    Q -->|Yes| A["Finalize + audit + approval"]
~~~

**Provider ACK does not mean transition completed.** If the provider blocks Sign while an issuer cache or client still trusts the exposed key, continue tracking **trust propagation**.

### 13.1. Mapping states to real provider capabilities

A KMS may offer only Enabled/Disabled/PendingDeletion, while applications need SUSPENDED/RETIRED/REVOKED. Never assume those names share identical semantics.

For instance, when a KEK is **RETIRED**, policy may forbid **new Wraps** while allowing **historical Unwraps** for certain workloads. If the provider lacks granular operation permissions, enforce via a trusted service layer, split key boundaries, or select an evaluated migration approach.

### 13.2. Disable does not replace trust revocation

For a stolen private signing key, disabling the Sign API only stops signing **via that provider**. Someone holding a copy can sign elsewhere. Coordinate updates across all systems **consuming and trusting the public key**.

## 14. Consistency, idempotency, and emergency precedence

Distributed systems easily hit conflicts:

- Normal rotation requests **ACTIVE -> RETIRED**.
- Emergency investigation requests **ACTIVE -> REVOKED**.
- A stale workflow retries **SUSPENDED -> ACTIVE**.
- An event bus delivers an old **ACTIVE** event after **REVOKED**.

Without overwrite protection, a dangerous key can be reactivated.

### 14.1. Expected revision and compare-and-swap

Each request carries key ID/version and **expectedStateRevision**. The registry updates via compare-and-swap:

~~~sql
-- Illustrative syntax; varies by DB and schema.
UPDATE key_version_registry
SET desired_state = :target_state,
    state_revision = state_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE key_id = :key_id
  AND material_version = :material_version
  AND desired_state = :expected_state
  AND state_revision = :expected_revision;
~~~

If zero rows update, **re-read state and re-evaluate guards**, never dropping the revision check to force an old request through.

### 14.2. Precedence: compromise overrides stale rotation

Once credible evidence sets REVOKED, a stale ACTIVATE event must never push the key back to ACTIVE. Use **monotonic incident versions, revisions, fencing tokens, or workflow precedence** to block stale writers. Never apply blind "last writer wins" to revocation.

### 14.3. Provider APIs and DBs do not share a single transaction

A KMS DisableKey call and a registry UPDATE cannot share an ACID transaction. Safe orchestration:

1. Create a **transition intent** with operation ID/idempotency key and event type.
2. Apply **deny on execution paths** as early as possible when restricting access.
3. Call KMS/IAM/PKI APIs with policy-compliant retries.
4. **Re-read observed state** after every critical change.
5. Finalize registry alongside audit/outbox once post-conditions pass.
6. Run a reconciler for operations stuck in APPLYING/VERIFYING too long.
7. On error, **stay fail-safe**—never roll back to ACTIVE.

Idempotency detects duplicate requests yet **does not guarantee exactly-once execution everywhere**. Retries must avoid creating extra key versions, deletion schedules, or unintended grants.

## 15. Policy patterns by compromise type

A **policy matrix** helps responders act quickly while still assessing blast radius and provider specifics.

| Event | First containment action | Replace material? | Migrate dependencies? | Revoke trust? |
|---|---|---|---|---|
| **Plaintext DEK leaked** | Block new Encrypt, isolate source | Usually new DEK | Usually re-encrypt affected data | Usually no public trust involved |
| **Plaintext KEK leaked** | Block Wrap/Unwrap, audit grants | New KEK; evaluate related DEKs | Rewrap, and re-encrypt if DEKs exposed | Indirectly, unless linked systems affected |
| **KMS principal breached** | Revoke credentials/grants/sessions | Depends on API misuse scope | Assess accessed DEKs/secrets | If Sign abused, check verifiers |
| **Private signing key leaked** | Disable Sign and block IAM | Yes | Issue new key, update signers | **Yes**, verifiers/certificates/JWKS |
| **HMAC/PSK leaked** | Block old MAC per risk, revoke credentials | Yes | Distribute fresh secret to all parties | Update key acceptance accordingly |
| **Weak RNG in window** | Stop GenerateKey from flawed source | Yes, for affected keys | Per key type/data | Yes if signing/public identity keys affected |
| **AES-GCM nonce reuse** | Block encrypt under flawed key | Usually fresh DEK | Evaluate re-encryption and affected data | Not a direct public-trust issue |
| **Trust store/JWKS tampered** | Block fake trust source, controlled rollback | Depends on signing key exposure | Refresh consumer caches | **Yes**, restore trust and identities |

**Never treat the table as an automated decision system.** Signing key incidents involving financial documents may impose legal steps on historical signatures. When a DEK was stolen, rotating keys does not undo already-decrypted plaintext copies.

## 16. Avoiding breaking recoverability during containment

A strong emergency policy balances **confidentiality vs. availability**.

### 16.1. Fail-safe vs. premature deletion

**Fail-safe:** if key policy cannot be verified or the provider fails, never fall back to weak keys or open unauthorized Sign/Decrypt rights.

**Avoid premature deletion:** if a KEK protects backups, destroying it immediately risks permanent data loss. **Disable and isolate** it, retain recovery under restricted privilege, inventory, and migrate before destroying.

### 16.2. Inventory before irreversible actions

Before ScheduleDelete/Destroy:

- How many **encrypted DEKs/ciphertexts** still depend on the KEK/DEK?
- Are there unmigrated **backup/archive/DR/offline** copies?
- Are there **legal holds, retention rules, or forensics** requiring the data/key?
- Does a signing key need **public keys/certificates/timestamps** kept for historical checks?
- Can **restores** succeed via replacement keys in a controlled test environment?
- Who approved destruction and who confirmed provider deletion?

**Scheduled deletion is not destruction.** Mark DESTROYED only after provider confirmation within managed scope. Nor can you "remotely destroy" copies an attacker already exfiltrated.

### 16.3. When business operations must pause temporarily

Containment outages may be necessary to halt ongoing losses. Re-opening services must rely on **verified new keys, permissions, and trust**, never solely because an availability metric dipped.

## 17. Auditing, forensic evidence, and protecting secrets during investigation

**Audits** prove two things: **what happened** and **whether mitigations actually took effect**.

Illustrative event:

~~~json
{
  "eventType": "KEY_EMERGENCY_CONTAINMENT",
  "incidentId": "SEC-2026-241",
  "operationId": "op-key-9381",
  "keyRef": "kms/prod-ap-southeast-1/payments-kek/v2",
  "signal": "UNAUTHORIZED_UNWRAP",
  "decision": "SUSPEND_KEY_AND_REVOKE_PRINCIPAL",
  "actor": "security-response-workflow",
  "approverRefs": ["approval-117"],
  "policyVersion": 3,
  "requestedAt": "2026-11-28T02:01:00Z",
  "providerConfirmedAt": "2026-11-28T02:01:25Z",
  "observedResult": "DISABLED",
  "consumerPropagation": "IN_PROGRESS"
}
~~~

This record is an **illustrative schema only**, not a universal service payload.

### 17.1. Metadata to capture

- **Key identity:** provider, account, region, ID/version, algorithm, key usage, origin.
- **Actor and permissions:** workload/identity, incident ID, reason, approval, break-glass use.
- **Changes:** before/after states, desired vs. observed provider state, policy/grant edits.
- **Timeline:** suspected leak, detection, containment, cutover, revocation, verification, and closure.
- **Dependencies:** encrypted DEKs/datasets, certificate/JWKS/consumer refs, backup scope.
- **Verification:** negative test outcomes, provider confirmations, trust propagation, exceptions, and residual risk.
- **Evidence integrity:** log source, timestamps, retention, access scope, and tamper protection.

### 17.2. What must never enter logs

Never log plaintext **DEKs, KEKs, private signing keys, ECDSA nonces `k`, HMAC secrets, RNG seeds/states, live bearer tokens**, or sensitive plaintext just for debugging. Every secret copy in logs becomes a fresh compromise vector.

A **public key** fingerprint can aid correlation, yet **does not prove identity** if the public key source is untrusted. Never hash low-entropy data without assessing brute-force recoverability.

### 17.3. Evidence of absence of activity

Seeing no Decrypt calls in audit logs **does not prove** zero abuse: log-read permissions may be incomplete, regions missed, retention too short, or key material used outside KMS. Reports must clearly state **coverage, timeframe, and evidence limitations**.

## 18. Policy-as-code: testable declaration template

Policy should be concrete enough to translate into IAM controls, workflows, and alerts. The template below is an **illustrative format for learning**, not direct import syntax for AWS/Azure/GCP KMS:

~~~yaml
policyName: key-compromise-emergency
policyVersion: 3
scope:
  environments: [production, staging]
  keyTypes: [DEK, KEK, HMAC, SIGNING, RECOVERY]
triggers:
  - CONFIRMED_SECRET_EXPOSURE
  - SUSPECTED_KEY_COMPROMISE
  - UNAUTHORIZED_SIGN_OR_UNWRAP
  - WEAK_KEY_GENERATION
  - CRYPTO_NONCE_MISUSE
  - TRUST_COMPROMISE
containment:
  requireIncidentId: true
  requireKeyMaterialVersion: true
  allowBreakGlassSuspend: true
  disableUnsafeOperations: true
  forbidWeakRandomFallback: true
recovery:
  replacementMustUseApprovedGenerator: true
  requireDataDependencyInventory: true
  requireConsumerTrustVerification: true
  verifyKmsObservedState: true
  allowAutomaticDestroy: false
destruction:
  requireDependencyClearance: true
  requireRetentionReview: true
  requireIndependentApproval: true
  requireProviderDestructionEvidence: true
audit:
  logSecretMaterial: false
  requireOperationId: true
  requireActorAndReason: true
  requirePostIncidentReview: true
~~~

**Policy-as-code is insufficient without enforcement.** Verify runtime actually blocks Sign/Decrypt or grants; KMS providers differ in APIs, states, scopes, and permissions. Never declare a key REVOKED just by updating a config file.

### 18.1. Guards at the destruction step

A workflow can block destruction if:

- Dependent DEKs/datasets/backups are not yet proven resolved.
- Independent risk-appropriate approvals are missing.
- The provider has not reported actual destruction.
- Another incident workflow is actively investigating the key material.
- The command targets an **alias** rather than an exact material version.

If any guard fails, keep the workflow in **PENDING/REVIEW**, never flipping straight to DESTROYED.

## 19. Java 17: modeling emergency response decisions

The example below is **pure policy decision logic**: given a signal and key metadata, it recommends actions for review. It **calls no KMS, disables no real keys, deletes no secrets, and performs no IAM authentication**, illustrating the split between the **decision layer** and the **privileged execution layer**.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class EmergencyCompromisePolicyExample {

    enum KeyKind { DEK, KEK, SIGNING, HMAC, RECOVERY }
    enum Signal {
        CONFIRMED_MATERIAL_EXPOSURE,
        SUSPECTED_COMPROMISE,
        API_MISUSE,
        WEAK_KEY_GENERATION,
        TRUST_COMPROMISE
    }
    enum Action {
        REVOKE_CALLER,
        SUSPEND_UNSAFE_USAGE,
        PRESERVE_EVIDENCE,
        INVENTORY_DEPENDENCIES,
        GENERATE_REPLACEMENT,
        REENCRYPT_DATA_REVIEW,
        REWRAP_DEK_REVIEW,
        REVOKE_VERIFIER_TRUST,
        DISTRIBUTE_NEW_SECRET,
        REQUIRE_MANUAL_APPROVAL
    }

    record KeyContext(
        String keyId,
        String materialVersion,
        KeyKind kind,
        boolean production,
        boolean dependenciesKnown,
        boolean exportedOrExposed
    ) {}

    record Incident(
        String incidentId,
        Signal signal,
        String reason
    ) {}

    record Decision(
        Set<Action> proposedActions,
        boolean destructiveActionAllowed,
        String explanation
    ) {}

    static Decision assess(KeyContext key, Incident incident) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(incident);
        if (key.keyId() == null || key.keyId().isBlank()
                || key.materialVersion() == null
                || key.materialVersion().isBlank()
                || incident.incidentId() == null
                || incident.incidentId().isBlank()
                || incident.reason() == null
                || incident.reason().isBlank()) {
            throw new IllegalArgumentException(
                "Incident, key identity and reason are required");
        }
        Objects.requireNonNull(key.kind());
        Objects.requireNonNull(incident.signal());

        EnumSet<Action> actions = EnumSet.of(
            Action.PRESERVE_EVIDENCE,
            Action.INVENTORY_DEPENDENCIES,
            Action.SUSPEND_UNSAFE_USAGE,
            Action.REQUIRE_MANUAL_APPROVAL
        );

        if (incident.signal() == Signal.API_MISUSE) {
            actions.add(Action.REVOKE_CALLER);
        }

        if (key.exportedOrExposed()
                || incident.signal()
                    == Signal.CONFIRMED_MATERIAL_EXPOSURE
                || incident.signal()
                    == Signal.WEAK_KEY_GENERATION) {
            actions.add(Action.GENERATE_REPLACEMENT);
        }

        switch (key.kind()) {
            case DEK -> actions.add(Action.REENCRYPT_DATA_REVIEW);
            case KEK -> actions.add(Action.REWRAP_DEK_REVIEW);
            case SIGNING -> {
                actions.add(Action.GENERATE_REPLACEMENT);
                actions.add(Action.REVOKE_VERIFIER_TRUST);
            }
            case HMAC -> actions.add(Action.DISTRIBUTE_NEW_SECRET);
            case RECOVERY -> actions.add(Action.GENERATE_REPLACEMENT);
        }

        if (incident.signal() == Signal.TRUST_COMPROMISE) {
            actions.add(Action.REVOKE_VERIFIER_TRUST);
        }

        // Destruction is NEVER automatically authorized by this engine.
        // Even if dependenciesKnown is true, approval and KMS evidence
        // must be checked by an independent destructive workflow.
        boolean destructiveActionAllowed = false;

        String explanation = key.dependenciesKnown()
            ? "Review evidence, approve replacement and verify cutover"
            : "Unknown dependencies: contain but do not destroy";

        return new Decision(
            Set.copyOf(actions),
            destructiveActionAllowed,
            explanation
        );
    }

    public static void main(String[] args) {
        KeyContext key = new KeyContext(
            "payments-kek", "v2", KeyKind.KEK,
            true, false, false);

        Incident incident = new Incident(
            "SEC-2026-241",
            Signal.API_MISUSE,
            "Unexpected Unwrap calls from compromised workload");

        Decision decision = assess(key, incident);
        if (!decision.proposedActions()
                .contains(Action.REVOKE_CALLER)
                || decision.destructiveActionAllowed()) {
            throw new IllegalStateException("Policy decision error");
        }
        System.out.println(decision.explanation());
    }
}
~~~

### 19.1. What the example illustrates

- Mandatory **key ID/material version**, signal, and incident reason.
- Every incident mandates **evidence preservation and dependency inventorying**.
- API misuse proposes **isolating the caller**.
- Actions tailor to key type: **DEK -> re-encrypt review; KEK -> rewrap review; SIGNING -> trust revocation; HMAC -> new secret distribution**.
- Never lets an engine **automatically destroy key material** from a signal alone.
- Actions are **proposals**, not proof that execution succeeded.

### 19.2. Why not let code call DisableKey directly?

A simple function cannot know all **IAM approvals, provider semantics, encrypted DEK dependencies, legal holds, trust propagation, and backups**. Production requires:

1. **IAM + policy guards** from trusted sources, never client-supplied approved booleans.
2. **Idempotency keys/incident IDs** preventing retries from duplicating operations.
3. **Optimistic locking** on revision and key version.
4. **KMS/HSM orchestration**, state readbacks, outbox/reconciliation.
5. Separating **emergency suspend** from **irreversible destruction**.
6. Independent auditing, negative tests, and consumer confirmation.
7. Real-system response workflows and severity definitions.

This example teaches separating **policy decision** from **policy enforcement**, not a production key governance system.

## 20. Operational targets, alerting, and residual risk

Metrics should not measure only "time to close ticket." Track real containment effectiveness:

| Metric | Interpretation |
|---|---|
| **Time to detect** | From first observable behavior to system detection |
| **Time to contain** | From detection to evidenced blocking of risky key usage paths |
| **Unverified revocations** | Keys requested revoked yet awaiting provider/consumer confirmation |
| **Stale verifier exposure** | Issuers/clients observed still trusting a compromised key |
| **Affected key versions** | Materials and versions inside blast radius |
| **Data migration completion** | Percentage of data/DEKs rewrapped or re-encrypted and verified |
| **Break-glass audits completed** | Emergency privilege invocations independently post-reviewed |
| **Residual risk exceptions** | Unremediated gaps, owners/approvals, and deadlines |
| **Backup restore assurance** | Verification that valid data restores cleanly post-key replacement |

**No fixed SLA fits every key.** Policy should set targets by data type, criticality, consumer count, and legal rules. A live transaction signing key demands faster action than an already-disabled test key, yet destroying it still demands stricter proof.

### 20.1. Tracking through real completion

If KMS succeeds while offline clients have not updated public trust, report **containment partly complete**, not "all systems secure." Any exception needs an **owner, validity deadline, compensating controls, and remediation plan**.

## 21. Case study A: Unwrap abuse in a multi-tenant platform

A Java platform stores datasets, each encrypted with an **AES-GCM DEK** wrapped under a **KMS KEK**. Monitoring spots workload A calling Unwrap in bulk outside its approved tenant.

### 21.1. Initial investigation

- **Fact:** abnormal API calls from an identified principal and key version.
- **Uncertainty:** no evidence the non-exportable KEK was exported; unknown which plaintext DEKs and data were accessed.
- **Risk:** adversary could have captured DEKs via those calls to decrypt harvested ciphertexts.

### 21.2. Policy execution

1. Isolate workload credentials, revoke grants, and check related principals.
2. Temporarily block risky Unwrap paths while keeping controlled recovery for needed data.
3. Inventory DEKs/datasets unwrapped inside the suspicion window via KMS audits and app logs.
4. Generate new key material as needed; evaluate replacing DEKs/re-encrypting at-risk datasets.
5. Rewrap DEKs under the new KEK where appropriate and plan for backups.
6. Confirm authorized services still decrypt post-cutover while the compromised principal remains denied.
7. Document residual risk for data potentially read prior to containment.

**Lesson:** rotating only the KEK or disabling only the principal cannot prove DEKs returned during the abuse window remain secret.

## 22. Case study B: leaked voucher-signing key

A service signs vouchers with private key **v3** inside an HSM. Evidence emerges that a copy of the private key was once exported and stored in an uncontrolled location.

### 22.1. Right response

1. Block Sign v3, isolate credentials/export paths, preserve evidence safely.
2. Generate signing key v4 from a trusted source, enforcing non-exportability and key usage.
3. Publish public key/certificate v4 via trusted channels.
4. Cut signer over to v4; update verifiers and algorithm acceptance policies.
5. Withdraw trust in v3 per CA/JWKS/issuer policy, monitoring caches and offline clients.
6. Investigate v3 vouchers issued during the suspicion window: timestamps, business approvals, signing logs.
7. Retain historical public key/evidence per retention; destroy private v3 when eligible without treating destruction as erasing the adversary's copy.

### 22.2. Mistakes to avoid

- Changing only **`kid`** while reusing the same private key material.
- Disabling v3 only in HSM without updating verifiers.
- Declaring every historical voucher forged merely because the key leaked later.
- Logging the private key to aid investigation.

## 23. Case study C: randomness bug creating weak keys

An older Java service version generated keys using **`java.util.Random`** seeded near startup time. Despite 256-bit AES length, seed entropy can be low.

**Emergency policy needed:**

1. Stop the buggy keygen code and **never fall back to weak seeds** if CSPRNG fails.
2. Identify deployment windows, hosts, tenants, all generated key material, and corresponding public keys.
3. Evaluate which DEKs/KEKs/signing/HMAC/credentials were generated during the buggy period.
4. Generate fresh key material using approved **SecureRandom/KeyGenerator or KMS/HSM**.
5. Migrate data, trust, and consumers per key type; watch backup and nonce states after restores.
6. For suspected weak signing keys, update verifiers/issuers and audit historical signatures.
7. Audit code reviews, pipelines/deployments, and VM snapshot/fork setups to prevent recurrence.

**Reseeding today does not strengthen weak keys generated yesterday.** Previously issued key versions must be tracked and replaced per risk scope.

## 24. Drill and emergency policy test matrix

| Test scenario | Expected outcome |
|---|---|
| DEK leaked, caller asks only to rewrap | Workflow warns DEK wasn't replaced; reviews re-encryption |
| Non-exportable KEK with compromised IAM Unwrap | Isolates principal and audits unwrapped DEKs |
| Private signing key leaked | Blocks Sign and revokes trust at verifiers |
| Certificate/JWKS cache holds old key | Does not report propagation complete |
| AES-GCM nonce reuse confirmed | Halts Encrypt under affected key, reviews impact |
| HMAC secret across multiple consumers | Issues new secret, verifies each consumer updated |
| RNG fails during GenerateKey | Never falls back to `java.util.Random`/timestamps |
| Unauthorized principal requests revoke | Denied and audited |
| Valid break-glass invocation | Restricts usage per scope, audits, and expires privileges on time |
| Break-glass demands immediate Destroy | Denied if missing approvals/dependency evidence |
| Concurrent rotate and revoke workflows | Revoke cannot be overwritten by stale requests |
| Retry with same operation ID after timeout | No duplicate destructive/grant changes |
| KMS Disable succeeds, registry update fails | Reconciliation catches mismatch; holds fail-safe |
| Registry REVOKED yet KMS still permits Sign | Test fails; mandates blocking at data plane |
| KMS disabled yet verifier accepts new sigs from leaked key | Reports trust unrevoked |
| KEK still has encrypted DEKs in backups | Blocked from destruction until dependencies clear |
| ScheduleDelete returns ACK | Does not mark DESTROYED until actual destruction confirmed |
| Historical signatures need checking | Public key/certificate and evidence retained per policy |
| Session tickets remain valid after TLS cert rotation | Assesses/rotates resumption secrets separately |
| Incident auditing | Includes key ID/version, actor, reason, approvals, outcomes, zero secrets |
| Offline client misses trust update | Logs residual risk and remediation plan |
| Post-containment recovery | Reopens only with verified keys/versions and permissions |

**Drills must span multi-account, multi-region, multi-instance, caches, offline jobs, backup/DR, and external providers.** Unit tests passing against a `REVOKED` enum do not prove every consumer stopped trusting the old key.

## 25. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Updating only `status=REVOKED` | KMS still lets APIs use key | Verify observed provider state and IAM |
| Destroying KEK right on incident alert | Breaks unwrapping legitimate data/backups | Contain first, inventory/rewrap/migrate before destroying |
| Equating HSM non-exportable with unabusable | Signing/decryption oracle via IAM | Distinguish key-material exposure from API misuse |
| Rewrapping leaked DEK and calling it safe | Adversary still holds plaintext DEK | Replace DEK and re-encrypt as needed |
| Changing only key alias | Old key material keeps running | Generate independent new version/material |
| Disabling signing key alone | Verifiers keep trusting stolen private key | Revoke public trust/certs and address caches |
| Deleting historical public keys and timestamps | Loses proof to check old signatures | Retain per policy |
| Ignoring JWTs/session tickets/tokens | Old credentials stay valid | Revoke/inspect each credential type |
| Writing plaintext keys to forensic logs | Creates new leak vector | Store metadata and protected evidence only |
| Keeping break-glass rights permanently | Opens new abuse path | TTL/MFA/auditing/post-review |
| Reopening key post-incident via stale workflow | Reactivates leaked key | Revisions, fencing, deny REVOKED -> ACTIVE |
| Ignoring caches/offline partners | Revocation stops at control plane | Track trust propagation and residual risk |
| Ignoring entropy sources and VM restores | Secrets stay weak/repeated | Audit RNGs, rotate affected keys |
| Not auditing `ChangedKeyPolicy` permissions | Blind to who opened dangerous grants | Independent IAM/KMS audits |
| Concluding zero risk from empty logs | Logs may be incomplete or key used off-KMS | State evidence limits explicitly |

## 26. Self-check questions

**Q1. How does an emergency compromise policy differ from routine rotation policy?**

**Answer:** Routine rotation plans orderly cutovers; emergency compromise policy prioritizes containment, blast-radius scoping, permission/trust withdrawal, key replacement, and incident verification while risk is live.

**Q2. Can a non-exportable KMS key still be abused?**

**Answer:** Yes. A compromised workload holding Sign/Decrypt/Unwrap rights can still compel KMS to execute unauthorized operations.

**Q3. Can you immediately delete a KEK when compromise is suspected?**

**Answer:** Not automatically. Assess encrypted DEKs, data, backups, and restore capability; execute containment ahead of destructive actions.

**Q4. Why is disabling a private signing key insufficient?**

**Answer:** Adversaries holding a private key copy can sign outside KMS, while verifiers may keep trusting the old public key. Revoke trust and verify propagation.

**Q5. Does rewrapping a DEK fix a leaked plaintext DEK?**

**Answer:** No. If the DEK leaked, attackers can still decrypt matching ciphertexts; usually evaluate DEK replacement and re-encryption.

**Q6. When may responders invoke break-glass?**

**Answer:** When emergency triggers are met, with strong identity, bounded permissions, independent auditing, and post-incident review per policy.

**Q7. What is the difference between SUSPENDED and REVOKED?**

**Answer:** SUSPENDED is a temporary pause during investigation that may resume after review; REVOKED marks withdrawn permissions/trust and compromised material should not auto-resume.

**Q8. Why must you read back observed KMS state?**

**Answer:** A registry desiredState or HTTP ACK does not prove the real KMS/HSM is rejecting forbidden operations.

**Q9. Are historical signatures automatically forged once a signing key leaks?**

**Answer:** No. Check evidence of signing time, trust policies, certificate state, and business logs; mathematical Verify alone is inconclusive.

**Q10. Does forward secrecy protect all past traffic if a TLS signing key leaks?**

**Answer:** Not unconditionally. It protects under specific protocol conditions when ephemeral/traffic secrets and plaintext were not exposed; examine the protocol and actual breach.

**Q11. After fixing a weak CSPRNG, do older keys automatically become strong?**

**Answer:** No. Inventory and replace keys minted by the weak source, and remediate dependent data/evidence.

**Q12. Why are operation IDs and revisions needed?**

**Answer:** For safe retries and preventing stale rotation/activation requests from overwriting newer REVOKED decisions.

**Q13. Should a policy engine automatically call DeleteKey on suspected compromise alerts?**

**Answer:** No. Destruction requires dependency, retention, approval, and provider evidence checks to avoid irreversible data loss.

**Q14. Does a JWT `kid` prove a public key is trustworthy?**

**Answer:** No. `kid` only aids lookup; trust must rest on trusted issuer/key distribution and full verification policy.

**Q15. When can a key-related incident be closed?**

**Answer:** When containment, key cutover, KMS/IAM enforcement, trust propagation, data migration, and auditing are verified within scope, and any remaining risks are documented and accepted by authorized owners.

## 27. Practical design checklist

Before approving an **emergency compromise policy**, verify:

- **Inventory:** key ID/material version, key type, owner, provider, environment, cryptoperiod, and origin identified?
- **Triggers:** confirmed/suspected exposure, API misuse, and trust/entropy/nonce failures clearly defined?
- **Scope:** DEKs, KEKs, ciphertexts, encrypted DEKs, tenants, backups, HMAC peers, signing verifiers, and active sessions mapped?
- **Roles:** incident commander, security responder, KMS/HSM operator, data owner, PKI owner, and auditor authorities clear?
- **Break-glass:** MFA, TTL, minimal rights, independent audit, and post-review ready?
- **Containment:** Sign/Encrypt/Unwrap APIs and IAM principals blockable at execution boundaries?
- **Replacement:** GenerateKey safely uses CSPRNG/KMS/HSM, never reusing old material or fake aliases?
- **Data migration:** clear rules when KEK rewrap suffices vs. replacing DEKs and re-encrypting?
- **Signing trust:** public keys/JWKS/certificates, CRL/OCSP, caches, offline clients, and history covered?
- **Protocols:** AES-GCM nonce uniqueness, HMAC rotation, TLS resumption, and token revocation accounted for?
- **Consistency:** desired/observed states, revisions, idempotency, outbox, retries, reconciliation, and stale-workflow fencing in place?
- **Destruction:** dependency inventory, backup/retention review, independent approval, and provider destruction evidence enforced?
- **Auditing:** actor, reason, policy version, operation ID, timestamps, and outcomes logged without secret material?
- **Verification:** negative tests run across KMS, applications, verifiers, caches, and restores?
- **Drills:** compromised DEK/KEK/signing/HMAC, VM rollback, network/KMS outage, and offline-client drills practiced?
- **Residual risk:** owners, deadlines, compensating controls, and accepted risk exceptions recorded where full coverage isn't immediate?

**Key takeaway:** **Emergency compromise policy** is not an "emergency delete key" button. It is a disciplined flow: **classify compromise -> isolate usage capability -> investigate dependencies -> generate safe material -> migrate data and trust -> verify enforcement -> govern evidence and residual risk**. A solid policy unites **KMS/HSM, DEK/KEK, envelope encryption, digital signatures, IAM, auditing, rotation, revocation, and destruction** to stop breaches and forgery without destroying legitimate data through rash actions.
