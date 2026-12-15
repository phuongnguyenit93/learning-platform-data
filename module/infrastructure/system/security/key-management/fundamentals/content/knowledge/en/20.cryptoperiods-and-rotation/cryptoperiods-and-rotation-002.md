# Time-Based Rotation — Scheduling Key Replacement by Cryptoperiod

## 1. What is Time-Based Rotation?

**Time-based key rotation** is the process of **proactively introducing new key material into service according to a policy-defined schedule or time boundary**, while transitioning the old key to an appropriate state and handling remaining dependencies. For example, a system has a schedule to periodically review and replace signing keys; prior to the transition date, it generates a new private/public key pair, distributes the public key to verifiers, and thereafter signs new artifacts only with the new private key.

Rotation is not merely **renaming an alias**, **setting an expiration date on a dashboard**, **changing a keystore password**, or **updating an IAM policy**. A key rotation is cryptographically meaningful when **key material is replaced** or when the platform performs an equivalent material rotation with proper semantics; workloads must then use the new version for new operations.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic belongs to the **Cryptoperiods and rotation** chapter, connecting the key lifecycle **generation → distribution → storage → usage → rotation → revocation → destruction** with symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing.

A sound rotation design must answer:

1. **When** may new cryptographic operations no longer be created using the current key?
2. **Which key** is generated/replaced, from what randomness source, and inside what protection boundary?
3. **Which data, sessions, signatures, or recipients** still require the old key after the transition point?
4. **Who is authorized** to create keys, activate them, switch aliases, rewrap data, retire, and destroy keys?
5. **What evidence** proves that cutover, readback, revocation, and recovery succeeded?

> **Core Principle:** **Ending a cryptoperiod for new creation does not mean all uses of the old key are immediately prohibited.** New Encrypt/Sign permissions and historical Decrypt/Verify permissions must be defined separately based on algorithm, key type, and policy.

### 1.1. Simple Example

Suppose **Invoice Service** uses symmetric key **DEK-v1** to encrypt invoices. Policy requires using **DEK-v2** for new records after a defined interval. When the deadline arrives:

- **New encryption:** Use only DEK-v2 once v2 is activated.
- **Decrypting old invoices:** DEK-v1 may still be needed for data not yet re-encrypted.
- **Wrapped DEK and key ID:** Metadata must indicate which version protects each ciphertext.
- **Destroying DEK-v1:** Performed only when no valid dependencies remain or a verified migration/recovery plan is in place.

If the system deletes DEK-v1 immediately upon creating DEK-v2, old invoices can become **undecryptable**. Conversely, if it keeps encrypting new invoices with v1 because a cache did not refresh, rotation succeeded only administratively, not operationally.

## 2. How Do Cryptoperiod, Lifetime, Expiry, and Rotation Differ?

A **cryptoperiod** is the time span during which a key is **authorized for use to perform one or more defined cryptographic functions**, according to policy and purpose. A single key can have multiple **distinct usage phases** depending on originator and recipient roles.

| Term | Meaning | Example |
| --- | --- | --- |
| **Key generation time** | Time when key material is created | KMS creates key-v2 at 08:00 |
| **Activation time** | Time when the key is allowed for new functions | Key-v2 enabled for Sign at 10:00 |
| **Originator-usage period** | Phase when the key is used to **create new protection** | New Encrypt or Sign new documents |
| **Recipient-usage period** | Phase when the key is used to **process previously protected data** | Decrypt old ciphertext or Verify old signature |
| **Cryptoperiod** | Usage interval by function and policy | A schedule for a KEK to Wrap new DEKs |
| **Rotation deadline** | Policy milestone requiring transition to new key material | Cutover before period end |
| **Retirement** | Stopping key use for new creation; historical rights may remain | KEK-v1 only Unwraps old blobs |
| **Revocation/disable** | Blocking one or more operations due to policy or incident | Stopping Sign on a suspected compromised private key |
| **Destruction** | Eliminating key material per procedure | Destroying DEK after retention ends |
| **Certificate expiry** | PKI validity boundary of a certificate | TLS certificate expires; distinct from key material cryptoperiod |

### 2.1. Generation Time Is Not Necessarily Activation Time

A signing key pair can be generated ahead of the **cutover date** so verifiers can register the public key and test compatibility. Hence:

~~~text
key-v2 creation date  →  Testing and distributing public key-v2
                      →  Sign-v2 activation date
                      →  Sign-v2 expiration
                      →  Historical Verify phase (if policy allows)
                      →  Destroy private key-v2 when conditions are met
~~~

If policy calculates duration from **createdAt** while the scheduler calculates from **activatedAt**, schedules drift. Policy must define the **start anchor and period type**, storing them consistently in inventory.

### 2.2. Certificate Validity Is Not the Cryptoperiod Itself

A new certificate can be **reissued with the old public key** if procedures allow. Thus **renewing a certificate does not automatically replace the private key**. Conversely, when replacing a private key, a corresponding public key/certificate must be issued/registered, yet its validity period may differ from the key material lifetime and from how long relying parties trust historical signatures.

Specifically for TLS:

- **Certificate validity** governs identity verification conditions under PKI.
- **Private signing key use** determines whether the endpoint may use the key to authenticate new handshakes.
- **TLS traffic keys** are derived per handshake/session, not copies of the certificate private key.

Do not inspect only a certificate expiration date and conclude **every session key and every DEK has been rotated**.

### 2.3. Retirement Is Not Destruction

A key whose right to **Encrypt/Sign new data** has ended may still be required for **Decrypt/Verify**. Conversely, if a private key is **compromised**, policy may force blocking certain historical uses as well or re-evaluating signature trustworthiness.

Therefore, **manage state per operation**, rather than using a single `active=true` flag for all of Encrypt, Decrypt, Sign, Verify, and Unwrap.

## 3. Why Rotate on a Time Schedule?

Proactive rotation limits **the duration a key continues to be used for new operations**, makes key replacement a routine process, supports crypto agility, and reduces reliance on aging material. However, concrete security benefits depend on **key type, data volume, primitive, exposure status, and data retention length**.

### 3.1. Security Objectives

- **Bound key-material usage:** Prevent one key from creating new data/signatures indefinitely.
- **Limit temporal exposure:** If a key is exposed at a point in time, a new key limits future operations; old data may still be impacted.
- **Contain accumulated usage:** Track Encrypt/Sign counts, data volume, and nonce/message limits; rotate before dangerous thresholds.
- **Crypto agility:** Provide an opportunity to migrate algorithms, key sizes, KMS/HSM providers, or policies.
- **Control enforcement:** Force periodic review of IAM, owners, environments, key inventory, trust distribution, and DR.
- **Improve incident readiness:** Keep runbooks, key versioning, and safe rollback paths exercised.

### 3.2. Rotation Does Not Automatically Erase Past Risk

| Scenario | Where rotation helps | What rotation does not fix by itself |
| --- | --- | --- |
| Old raw DEK exposed | Use new DEK for new data | Does not make old ciphertexts or stolen raw DEK safe |
| Old raw KEK exposed | Stop Wrapping with old KEK, switch key domain | Does not invalidate copies of KEK/wrapped DEKs already stolen |
| Old private signing key exposed | Create new signer, stop Signing with v1 | Does not automatically make verifiers reject forged v1 signatures |
| Shared MAC key exposed | Move both sides to key v2 | Does not automatically invalidate forged HMAC tags created with v1 |
| Overly broad KMS IAM role | Rotation creates a grant-review checkpoint | Does not fix misconfigured permissions if policy stays unchanged |
| AES-GCM nonce reused | New key limits future incidents | Does not fix nonce reuse under the old DEK |
| Public key trust registry tampered | Opportunity to issue new key/trust safely | Does not restore issuer trust if the attacker still controls the registry |

**Never use "we rotated today" as proof that the system was unaffected by a key compromise yesterday.** You must investigate encrypted data, issued signatures, and exposed copies.

### 3.3. Rotation Must Accompany Inventory

You cannot know which keys to replace if you only have filenames or aliases. Each key should have:

- **Key ID, version, algorithm, key usage, and purpose**.
- **Owner, environment, tenant/data domain, workload principals**.
- **Creation/activation/rotation deadline** and period policy.
- **State per operation** such as SignActive/VerifyHistorical or WrapActive/UnwrapHistorical.
- **KMS/HSM/keystore reference**, export policy, and dependency graph.
- **List of dependent ciphertexts/wrapped DEKs, certificates, public-key recipients, or MAC keys**.
- **Backup/DR footprint, incident/change ID, and audit evidence**.

## 4. Choose Rotation Intervals by Risk, Not by Copying a Number

There is no fixed interval "safe for all keys." The proper interval depends on **primitive type, strength, usage volume, data, incident history, legal policies, and operational capability**. Industry standards/regulations may impose specific limits; verify the applicable version and system scope before placing them into policy.

| Criterion | Question | Impact on Schedule |
| --- | --- | --- |
| **Purpose** | Encrypt at rest, Sign JWT, TLS, HMAC, KEK, ephemeral session? | Different lifetimes and historical operations |
| **Data sensitivity** | PII, financial, legal evidence, or low-sensitivity data? | May require tighter rotation and controls |
| **Threat model** | DB leak, API abuse, raw key compromise, insider? | Requires emergency rotation alongside calendar schedule |
| **Algorithm strength** | Are algorithm/key size still adequate for the protection lifetime? | May require migrating algorithms ahead of schedule |
| **Usage limits** | How many Encrypt/Sign ops, bytes, nonces/IVs, and messages? | May force rotation **before** the calendar date |
| **Key distribution** | How many clients/partners/regions depend on it? | Needs preparation window and staged rollout |
| **Data retention** | How long must data remain readable? | Recipient/decryption period may exceed the Encrypt window |
| **Backup/DR** | Which old snapshots still hold wrapped DEKs/certs? | Must not destroy too early |
| **Operational risk** | Is rotation automated, idempotent, and tested? | Choose schedule without causing mass outages |
| **Provider semantics** | Does KMS auto-rotation replace material or only an alias? | Determines exact required actions |

### 4.1. Illustrative Schedule Policy Examples

The following values are **teaching examples**, not universal requirements from NIST, ISO, PCI, or any authority. Each organization must build an approved policy grounded in risk and applicable standards.

| Key Purpose | Illustrative Experimental Cadence | Additional Conditions |
| --- | --- | --- |
| **JWT signing key** | Review and replace on internal schedule, e.g., quarterly | Publish public key v2 before cutover, handle expiry/token caches |
| **AES KEK for envelopes** | Review annually or per KMS policy | Distinguish auto-material rotation from rewrapping wrapped DEKs |
| **Per-dataset AES DEK** | Replace at end of a data period or earlier by usage | AEAD nonce budget, volume, and retention |
| **Shared HMAC webhook secret** | Replace on schedule coordinated with partner | Bounded overlap, key ID, anti-replay |
| **TLS server private key/certificate** | Per dedicated certificate/PKI policy | Is it an actual re-key or merely certificate reissuance? |
| **Ephemeral TLS traffic/session keys** | Per protocol handshake/rekey | Do not run an app scheduler to rotate individual session keys |

**Do not treat example cadences as default production settings.** In particular, calendar-driven rotation **must never override** limits imposed by key usage/nonce bounds or emergency policies.

### 4.2. Policy Can Derive Deadlines from Multiple Sources

A rule might compute:

~~~text
rotationRequiredAt = earliest point among active limits:
  createdAt + maximumAgeFromCreation
  activatedAt + maximumActiveUsageDuration
  approvedAbsoluteCutoverDate
  cryptographicUsageLimitReached
  compliance/policyChangeDeadline
  incidentEmergencyDeadline
~~~

These conditions are **not always of the same time type**: usage counts and nonce exhaustion are **conditions**, not merely an Instant. In practice, the scheduler must observe both **clocks** and **metrics/state events**, not just wait for a nightly cron job.

### 4.3. Separate Key Creation Schedule from Cutover Schedule

When multiple recipients must prepare a public key or secret v2, provide:

- **Preparation window:** Create v2, test, grant permissions, and update verifiers.
- **Activation/cutover:** Moment when Sign/Encrypt/Wrap begins using v2.
- **Observation window:** Ensure no writers/senders remain on v1 out of policy.
- **Historical-use window:** For old Decrypt/Verify/Unwrap per policy.
- **Destruction eligibility:** Only after dependency review, retention, and approvals.

**Do not schedule generating v2 at the exact second v1 expires** if PKI/JWKS caches, offline partners, or HSM vetting steps must complete first.

## 5. Scheduled Rotation vs. Event-Driven Rotation

**Time-based rotation** is a **planned/proactive control**. **Event-driven rotation** responds to changes in the system or risk. Reliable systems typically combine both.

| Signal | Type | Response |
| --- | --- | --- |
| Policy cryptoperiod milestone reached | Time-based | Prepare cutover, replace key material, and verify results |
| Encrypt count/bytes/nonces near usage limit | Usage-based | Rotate earlier than calendar deadline |
| Key/certificate/algorithm no longer compliant | Policy-based | Algorithm/strength migration and update consumers |
| Staff/partner with secret access leaves organization | Access/risk change | Revoke access, evaluate rotating shared secrets |
| Raw key leak detected | Emergency | Containment, key replacement, data/trust impact assessment |
| HSM/KMS principal compromised | Emergency | Block grants, audit API abuse, consider scoped key rotation |
| Public trust/JWKS registry altered without authorization | Emergency | Restore trust source and investigate accepted signatures/keys |
| DR failover to another region | Operational | Verify key availability/identity; never ad-hoc emit raw KEK |

### 5.1. Due Date and Suspected Compromise Are Different Decision Paths

If a private signing key is leaked, you cannot say "wait three months until scheduled rotation." **Emergency revocation** is required based on risk level, along with a plan to distribute a new public key.

If it is merely a routine due date with no sign of compromise, a **bounded overlap** for old Verify or HMAC keys can be designed during transition if compliant with policy. **Never apply a normal planned-rotation acceptance window to a compromised key.**

### 5.2. Rotation Deadlines Must Be Enforced

A "key overdue" alert is a signal; **it does not by itself stop writers from using the old key**. Define clear policy for overdue keys:

- Block **new Encrypt/Sign/Wrap** with old material past the enforcement cutoff when security/business requires.
- Maintain **historical Decrypt/Verify/Unwrap** per policy.
- Alert or switch to a safe degraded mode without dropping protection.
- Allow exceptions only **with owner, expiry, approval, and audit**, never open-ended extensions.

**Never automatically fall back to a revoked v1** when v2/KMS fails. Availability failures must be handled via HA/DR and approved runbooks.

## 6. State Machine for Rotation Lifecycle

Systems may use different state names, but **clear per-operation semantics** are essential.

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Generate key and register metadata
    PRE_ACTIVE --> ACTIVE: Cutover approved
    ACTIVE --> RETIRED: Stop use for new-creation ops
    ACTIVE --> SUSPENDED: Incident / investigation
    SUSPENDED --> ACTIVE: Recovery approved when safe
    SUSPENDED --> REVOKED: Confirmed untrusted
    RETIRED --> REVOKED: Compromise detected
    RETIRED --> DESTROY_PENDING: Dependent data/evidence cleared
    REVOKED --> DESTROY_PENDING: Verify retention and recovery
    DESTROY_PENDING --> DESTROYED: Execute destruction and verify
    DESTROYED --> [*]
~~~

**This diagram depicts a policy model**, not the default semantics of any specific KMS. Providers may have **Enabled/Disabled, PendingDeletion, PendingImport, Unavailable**, or other states. During integration, map each actual provider state to allowed operations.

### 6.1. Permissions That Change by State

| State | New Encrypt/Sign/Wrap | Historical Decrypt/Verify/Unwrap | Conditions |
| --- | --- | --- | --- |
| **PRE_ACTIVE** | Usually no | Testing/provisioning within approved scope only | Not yet cut over |
| **ACTIVE** | Allowed per IAM/purpose | Per policy | Correct key version, algorithm, and principal |
| **RETIRED** | **No** | May be allowed | Old data/signatures and retention still exist |
| **SUSPENDED** | Blocked or restricted | Depends on risk and investigation goals | IR/Security decision |
| **REVOKED** | **No** | Usually restricted; historical Verify needs separate rules | Trust lost or disallowed |
| **DESTROY_PENDING** | **No** | Special recovery path only if approved | Deletion/retention checks running |
| **DESTROYED** | **No** | Destroyed key material unusable via that backend | Destruction evidence and copies evaluated |

**A public verification key may still be needed to verify historical signatures after the private signing key has been destroyed.** Conversely, when a private key is compromised, verifiers need additional **trust/revocation policy**; mathematical `Verify=true` **is not sufficient to accept**.

### 6.2. Separate `canCreate` and `canConsume`

A clean design defines two separate decisions:

~~~text
canCreateNewProtection(key, at, principal, purpose)
canConsumeHistoricalProtection(key, at, record, trustEvidence)
~~~

Where:

- **Create** covers Encrypt, Wrap, Sign, or generating new MACs.
- **Consume** covers Decrypt, Unwrap, Verify, or checking old MACs per profile.

Do not use a single `isActive(key)` function for both new creation and historical reads; that usually leads to one of two bugs: **losing access to old data** or **continuing to use an expired key to protect new data**.

### 6.3. Activation Must Leave an Auditable Anchor

An alias like **current-billing-signer** may point to key-v2 after cutover. Yet an alias is just a pointer; the system must record the **actual key ID/version used for each signature**. Storing only the alias makes it impossible to determine which key signed an old document once the alias moves.

For ciphertexts, the envelope must also contain the **key version or encrypted data key blob sufficient for KMS to identify the version**, not just the string "current."

## 7. Timeline for Executing a Controlled Rotation

Instead of just an "expiration date," treat rotation as a multi-phase **change procedure**.

~~~mermaid
flowchart TD
    DISCOVER["Inventory + dependency graph<br/>key ID, owner, consumers, backups"] --> POLICY["Evaluate cryptoperiod, usage limits<br/>and data scope"]
    POLICY --> NEW["Generate key material v2 within approved boundary"]
    NEW --> PREPARE["Prepare IAM/HSM policy,<br/>public trust, grants, code/schema"]
    PREPARE --> TEST["Test v2: Sign/Verify, Encrypt/Decrypt,<br/>KMS access and negative cases"]
    TEST --> GATE{"Approval + readiness<br/>met?"}
    GATE -->|"Not yet"| HOLD["Keep v1 per current policy;<br/>alert on deadline and resolve blockers"]
    HOLD --> PREPARE
    GATE -->|"Met"| CUTOVER["Atomic cutover: NEW operations use v2 only"]
    CUTOVER --> VERIFY["Readback: metadata, logs,<br/>consumer acknowledgements, error rates"]
    VERIFY --> DR{"Data, backups, DR<br/>and historical readers safe?"}
    DR -->|"Not yet"| MIGRATE["Rewrap/re-encrypt/adjust consumers<br/>per verified dependencies"]
    MIGRATE --> VERIFY
    DR -->|"Met"| RETIRE["Retire v1 for new-creation operations"]
    RETIRE --> DESTROY["Destroy only when retention, approvals<br/>and verification evidence are met"]
~~~

### 7.1. Phase 1 — Preparation

The **owner** compiles:

- Key consumers: services, pods, jobs, partners, mobile/offline clients.
- Key purpose and algorithm: AES DEK, KMS KEK, signing, HMAC, TLS identity.
- Reference locations: aliases, key resource IDs, certificates/JWKS, API config.
- Dependent data/signatures and copy lifetimes: databases, object stores, caches, backups, DR.
- Constraints: KMS quotas, latency, key activation / certificate issuance, and change windows.

### 7.2. Phase 2 — Generating and Testing the New Key

Key-v2 is generated via **CSPRNG/KMS/HSM** with proper parameters and strength. Never copy raw key-v1 and rename it, or merely reissue a certificate when policy requires **new material**.

Prepare:

- **Least-privilege grants** for the right environment/workload/operation.
- New public verification key/certificate if rotating a signing key.
- Key ID/version mapping and policy validation.
- Safe fallback/recovery plan if v2 cannot yet be used.

### 7.3. Phase 3 — Cutover

For writers/signers, key selection must rely **on authoritative state**:

~~~text
Before T_cutover:  New Encrypt/Sign/Wrap uses key-v1 (if still allowed)
At/after T_cutover: New Encrypt/Sign/Wrap uses key-v2
Historical reads:   Resolve key version recorded with old data
~~~

Across multiple instances, do not let each instance guess the "current key" from a cached config file. Use **atomic/consistently versioned control-plane state**, epoch checks, or proper coordination.

### 7.4. Phase 4 — Readback and Closure

A successful `Rotate` API call does not prove every workload switched. You must:

- Sample or reconcile **new data to confirm it uses only key-v2**.
- Check the rate of Sign/Encrypt/Wrap under v1 after the deadline.
- Test **historical Decrypt/Verify** across exact versions and authorized real data.
- Monitor errors, latency, certificate chains, and JWKS caches.
- Reconcile slow jobs, offline clients, DR, and backups.
- Record **change ID, cutover time, key ID/v1→v2, approvals, validation result**.

**Do not mark COMPLETED if a region or critical consumer still uses v1 outside the approved window.**

## 8. Originator-Usage and Recipient-Usage in Rotation

The distinction between **creating new protection** and **processing old data** is central to cryptoperiod management.

### 8.1. For AES DEK

- **Originator use:** Encrypt payloads with the DEK.
- **Recipient use:** Decrypt ciphertexts produced with the DEK.
- **At expiration:** Encrypt new data under a new DEK; old data continues decrypting with the old DEK while within retention and while the key remains trusted.

To destroy the old DEK, you must **re-encrypt** the data under a new DEK or confirm the ciphertexts are no longer needed. **Rewrapping the same old DEK** with a new KEK **does not change the DEK** and does not remove risks associated with the old DEK.

### 8.2. For KEK

- **Originator use:** Wrap new DEKs with the KEK.
- **Recipient use:** Unwrap existing wrapped DEKs.
- **At expiration:** Stop Wrapping with the old KEK; select KEK v2 for new wraps, but do not destroy KEK v1 while wrapped DEKs still need to be read.

Some KMS **automatic rotation** features swap **internal material of a logical KMS key** while still decrypting old blobs. In that case, an application **not automatically rewrapping** every encrypted DEK can be correct per provider semantics. Verify the actual service behavior rather than inferring from the label "auto rotate."

### 8.3. For Signing Keys

- **Originator use:** Create new signatures with the private signing key.
- **Recipient use:** Verify prior signatures with the public verification key.
- **At expiration:** Generate key pair v2, sign new items only with private v2; retain public v1/certificate/evidence for historical Verify per policy.

**Private signer v1 does not need to be retained just to verify old signatures.** However, verification data/timestamps/trust chains may need retention, and v1's compromise status can affect evaluating historical signatures.

### 8.4. For Shared HMAC Keys

HMAC uses **one secret** to generate and verify MACs. A transition period may allow verifiers to accept tags from v1 and v2, provided:

- Key ID/version routing is explicit.
- The v1 acceptance window is **bounded** in planned rotation.
- You do not try all HMAC keys indefinitely without bounds.
- HMAC itself **does not prevent replay**: MAC-covered timestamps/request IDs/nonces and anti-replay state are required.
- If secret v1 is compromised, continuing to accept HMAC v1 leaves room for forgery.

### 8.5. For Key Agreement / Traffic Keys

In TLS 1.3 or modern secure protocols, ephemeral key shares and traffic keys are established/managed within the **session protocol**. A scheduler rotating a KEK or JWT signing key **does not rotate traffic keys on active TLS connections**.

Never insert a cron job into TLS key-material generation to "rotate ephemeral keys monthly." Rely on the protocol's proper **handshake/key update/session lifecycle** and provider configuration.

## 9. Rotation in Envelope Encryption: KEK vs. DEK

**Envelope encryption** separates two layers of protection:

~~~text
Payload ciphertext = AEAD_Encrypt(DEK, plaintext, nonce, AAD)
Wrapped DEK        = Wrap(KEK, DEK)
Record metadata    = payloadAlg, nonce, tag, wrappedDEK, KEK ref/version, schema
~~~

When the KEK must change, two cases are frequently confused:

### 9.1. Rewrap When KEK Changes While DEK Remains Permitted

~~~text
Old: WrappedDEK_v1 = Wrap(KEK_v1, DEK_a)
New: WrappedDEK_v2 = Wrap(KEK_v2, DEK_a)
Payload ciphertext remains encrypted with DEK_a
~~~

Benefit: KEK or KMS policy can change **without forcing a full payload read and re-encryption**. However:

- **DEK_a does not change**; nonce usage, historical data, and raw DEK compromise status remain unchanged.
- An **atomic update** between the wrappedDEK blob and KEK reference/version is required.
- **Backups/DR** containing wrapped DEK v1 must be handled.
- Using **KMS ReEncrypt** on an encrypted data key blob may re-encrypt only the **DEK blob**, not the payload.

### 9.2. Re-Encrypt When the DEK Itself Must Change

~~~text
Old: C_old = AEAD_Encrypt(DEK_a, P, nonce_old, aad)
New: C_new = AEAD_Encrypt(DEK_b, P, nonce_new, aad_new)
New: WrappedDEK_b = Wrap(KEK_active, DEK_b)
~~~

This operation requires:

1. Valid authorization to open old data.
2. Generating a **new DEK_b** via CSPRNG/KMS.
3. Decrypting **C_old**, accepting plaintext only after verifying tag/AAD.
4. Re-encrypting with DEK_b using a fresh nonce and appropriate schema/context.
5. Persisting **C_new + nonce/tag + wrapped DEK_b + version** consistently.
6. Verifying reads and retiring/destroying the old path only with retention/backup evidence.

**Changing the KEK is not the answer whenever you want to shorten DEK lifetime.** Systems need **separate cryptoperiods for KEK and DEK**, plus a dependency graph between both layers.

### 9.3. KMS Automatic Rotation May Leave Ciphertexts Unchanged

A service may keep a logical key ID constant while rotating backing material for **new Encrypt/Wrap** and retaining old material for Decrypt/Unwrap. Conversely, another service may require creating a new resource and rewrapping data.

Therefore, verify:

- Which **material is actually replaced** by auto-rotation and at which layer?
- Do existing wrapped DEK blobs require immediate replacement?
- Which key ID/version is returned in ciphertext or metadata?
- Does **Disable/Delete** affect the entire logical key or only one material version?
- Do backups, multi-region copies, and import/export preserve decryption?

**Never state in policy "annual KMS auto-rotation = all DEKs and data were re-encrypted"** if the platform only replaces KEK material for new operations.

## 10. AES-GCM and Usage Limits: The Calendar Does Not Shield Nonces

Time-based rotation is part of key hygiene, but **AEAD nonce reuse** and encryption-count limits can be hit **before the deadline**.

### 10.1. Nonces Must Be Unique Under the Same Key

With **AES-GCM**, a nonce/IV **must never be reused under the same DEK**. If multiple instances share a DEK and each starts a counter at 0, nonce collisions can occur on day one even if policy rotates monthly.

Options to evaluate:

- **Per-object/message DEK** per threat model to bound Encrypt calls per DEK.
- **Uniqueness scheme** partitioning nonces/counters across writers under a vetted protocol.
- Bounds on **max messages, max bytes, and max time** per DEK.
- Monitor usage and rotate ahead of thresholds; do not wait for a cron job if limits are approaching.

**Rewrapping the KEK does not reset the DEK's nonce budget**, because the DEK did not change.

### 10.2. Random Nonces Still Require a Collision Probability Budget

Random 96-bit nonces for AES-GCM appear in many examples. Yet safety depends on **invocations per key, CSPRNG distribution quality, collision risk, and mode security bounds**.

You cannot assume "every Encrypt picks a random nonce so it will never collide." At high volume and long lifetimes, designs must calculate/bound usage per applicable standards or change the DEK model.

### 10.3. Rotation Must Trigger Earlier Than Usage Limits

An enforceable rule might be:

~~~text
Rotate when:
    now >= scheduledCutover
 OR encryptCount >= allowedCount
 OR encryptedBytes >= allowedBytes
 OR nonceAllocator signals exhaustion
 OR risk/incident forces emergency rotation
~~~

In practice, **allowedCount/allowedBytes** depend on primitive, mode, nonce construction, threat model, and standards; do not pick an arbitrary number. The KMS or cryptographic provider may impose its own limits.

### 10.4. Rotation Does Not Recover Tampered or Exposed Messages

If an attacker already exploited nonce reuse to leak information or forge tags on old ciphertexts, switching DEKs tomorrow **does not repair old data**. Investigate scope, re-verify data integrity where possible, consider re-encryption, and notify per policy.

## 11. Rotating Digital Signatures, JWT/JWKS, and TLS Certificates

Rotating a signing key over time is not just swapping a private key. The **public verification key must be properly distributed and trusted**, and old signatures/tokens need independent handling policies.

### 11.1. Planned Signing-Key Rotation

A recommended workflow:

1. **Generate private/public signing pair v2** with an approved algorithm/strength; keep private key in KMS/HSM if policy requires.
2. **Register public verification key v2** in PKI, certificate registry, or JWKS issuer **before cutover**.
3. **Verifier readiness:** Check that recipients have the trust source and can Verify v2; measure cache TTLs, region sync, and partners.
4. **Cutover:** Sign new artifacts only with private v2; record **key ID/version** in messages/tokens or metadata.
5. **Observe:** Track Verify errors, v1 Sign rates post-cutover, and un-updated consumers.
6. **Retire private v1:** Block new Sign; keep public v1 for historical Verify while policy and trust status permit.
7. **Destroy private v1** after approvals and confirming no legitimate signing need remains; retain verification evidence per retention.

~~~mermaid
sequenceDiagram
    participant AO as Application owner
    participant HSM as KMS/HSM signer
    participant TRUST as PKI / JWKS registry
    participant V as Verifier / partner
    AO->>HSM: Generate signing key pair v2
    HSM-->>AO: Key ID v2 + public material
    AO->>TRUST: Register trusted public key v2
    V->>TRUST: Refresh and validate issuer/key v2
    TRUST-->>V: Public key v2
    V-->>AO: Readiness/ack v2 if workflow requires
    AO->>HSM: Cut over new Sign from v1 to v2
    HSM-->>V: Signed message + key ID v2
    V->>V: Verify v2 and check issuer/audience/purpose
    AO->>HSM: Retire private v1 for new Sign
    Note over AO,V: Historical v1 Verify and revocation per separate policy
~~~

### 11.2. JWT Rotation Does Not Automatically Revoke Issued JWTs

A JWT signed with key-v1 may remain valid per **exp/aud/iss** after the signer switches to v2. In a planned rotation, the issuer may keep public-v1 in JWKS so verifiers can check unexpired tokens.

However, when private-v1 is **compromised**, an attacker can mint mathematically valid JWTs. Simply switching the signer to v2 **does not cause forged v1 JWTs to be rejected** by verifiers that still trust v1. You need a plan for **key revocation, cache invalidation, token/session invalidation, and scope assessment** matching the incident.

**Never treat the JWT header `kid` as a source of trust.** Verifiers must restrict issuer and allowed algorithms from trusted configuration; when v1 is revoked, never fall back to accepting v1-signed tokens just because JWKS caching failed.

### 11.3. Certificate Renewal Does Not Always Generate a New Key Pair

For TLS certificates, distinguish:

- **Renew/reissue certificate with the same key pair:** Certificate bytes/serial/validity change, but private material stays identical.
- **Rekey:** Generate a new key pair and issue a matching certificate; genuinely replaces private material.
- **Trust anchor rotation:** Replace CA/intermediate or trust roots; affects chain validation beyond the leaf certificate.

If policy requires rotating the private key periodically, **counting certificate renewals is not enough**. Require evidence of a new key pair, new key ID/fingerprint, and the application actually using it.

### 11.4. Application Reload and Active Connections

Replacing a keystore file or secret version on disk does not guarantee:

- The JVM reloaded its **KeyManager/SSLContext**.
- Existing TLS connections automatically re-established using certificate v2.
- Load balancers, sidecars, or proxies updated their private key/cert.
- Clients updated trust anchors/pins.

Runbooks must verify **new handshakes, presented certificate, service identity, and mTLS authorization**, while planning for connection draining or controlled restarts.

### 11.5. Long-Term Signatures and Timestamps

For documents needing verification over many years, planned signing rotation must preserve:

- **Original signed bytes** and signature bytes.
- Corresponding public verification key / certificate chain for that time.
- **Trusted signing-time information** when required by profile.
- Revocation/certificate validation evidence, algorithm profile, and historical trust policy.

Do not treat a timestamp embedded inside a signed message as a **trusted timestamp**: if the private key is compromised, an attacker can forge a signature with a self-declared timestamp. Use an appropriate evidence model.

## 12. Rotating Shared MAC/Secret Keys Across Multiple Parties

With HMAC or secrets shared between a service and partners, **both MAC generator and verifier know the raw secret**. Rotation requires tighter coordination than public-key verification because there is no "public HMAC key" to publish.

### 12.1. Distributing v2 to the Right Recipients

A workflow can include:

- Generating a **new MAC key-v2** via CSPRNG/secret manager, isolated by dev/test/prod and per partner as needed.
- Distributing via an **approved authenticated and protected channel**; never send Base64 raw keys carelessly over email.
- Each party verifying **key ID/version, purpose, activation date, expiry/overlap**.
- Sending an acknowledgement without exposing the raw key.
- Switching the MAC producer to v2 at cutover; the verifier selects keys by **authenticated key ID/context** and allowed time window.

### 12.2. Bounded Parallel Acceptance Window

In a planned rotation, a verifier may temporarily accept HMAC-v1 for messages **genuinely created before cutover** and HMAC-v2 for new messages, depending on the protocol.

**Note:** If messages lack a MAC-covered key ID/timestamp/nonce and anti-replay state, simply allowing "try both v1 and v2" lets attackers replay old messages or masks senders that failed to switch keys.

Rules:

1. Key ID is a routing label and must be bound to **MAC-protected content or trusted context**.
2. The overlap window has an absolute deadline.
3. Senders must not keep generating v1 MACs after cutover.
4. Replay/idempotency checks remain enforced.
5. If v1 is compromised, execute an **emergency cutoff** rather than planned overlap.

### 12.3. Why Not Keep v1 "Forever for Compatibility"?

If verifiers keep accepting MAC-v1 indefinitely, an attacker who knows secret-v1 can still forge valid tags. Rotation **fails to reduce past risk exposure** if verification trusts old keys forever.

When a partner cannot migrate on time, require a **scoped, approved exception** or vetted business transition mechanism; never silently extend the window.

## 13. Designing a Safe Rotation Scheduler

The scheduler is a trigger mechanism; **it is not the sole authority** deciding whether a key may be used. Usage authorization must be enforced by **key state/policy and at the point of cryptographic execution**.

### 13.1. Coordination Architecture

~~~mermaid
flowchart LR
    INVENTORY["Key inventory<br/>createdAt, activatedAt, deadline, state"] --> SCHED["Rotation scheduler<br/>time + usage signals"]
    METRICS["Usage/nonce/incident signals"] --> SCHED
    SCHED --> PLAN["Change request + policy validation"]
    PLAN --> LOCK["Rotation lease / idempotency key"]
    LOCK --> PROVISION["KMS/HSM Generate key-v2"]
    PROVISION --> APPROVAL["Approval + readiness gate"]
    APPROVAL --> CUTOVER["Atomic active-version update"]
    CUTOVER --> APPS["Writers / Signers / Consumers"]
    APPS --> VERIFY["Readback, negative tests, telemetry"]
    VERIFY --> RETIRE["Retire old for new operations"]
    RETIRE --> INVENTORY
    VERIFY --> AUDIT["Audit + incident/change record"]
~~~

A system may choose **timers/cron, workflow engines, event buses, or KMS-managed rotation**; it must prove:

- **No two competing rotations** unexpectedly create v2 and v3 due to duplicate scheduler runs.
- **Idempotent retries** after timeouts, partial successes, or leader failovers.
- **Atomic/consistent cutover** between versions and policy per backend.
- **Readback verification** confirming all writers/signers switched.
- **Out-of-band triggers** when a key is compromised or usage limits approach.
- **Audit approval** for sensitive steps such as Delete/ChangePolicy.

### 13.2. Do Not Use Mutable Aliases as the Entire History

Aliases such as **current-data-kek** or **current-jwt-signer** are useful for **new Encrypt/Sign**, but if old ciphertexts or signatures store only that alias, once the alias points to v2 you may not know **which version was used**.

Store a format such as:

~~~json
{
  "recordId": "invoice-42",
  "envelopeVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyRef": "kek-resource-id",
  "keyMaterialVersion": "v3-or-provider-opaque-reference",
  "nonce": "base64-of-nonce",
  "wrappedDek": "base64-of-encrypted-data-key",
  "ciphertextAndTag": "base64-of-payload"
}
~~~

**This is a metadata example, not a specific KMS schema.** Some managed KMSs embed internal version metadata inside the ciphertext blob, so applications may not receive a material version field; inventory and APIs must reflect real semantics. Never fabricate fake fields assuming the provider can decrypt using them.

### 13.3. Idempotency When Jobs Re-Run

Suppose the scheduler runs at 00:00, creates key-v2, then loses connectivity before persisting state. A retry at 00:05 must not create key-v3 just because **local status was not updated**.

A sound design uses:

- A stable **rotationRequestId** for the same key and rotation cycle.
- **Bounded leases/locks** so only one leader executes at a time.
- Reconciliation with KMS/HSM using **resource references**, not just local memory.
- If key-v2 already exists, verifying **algorithm/owner/purpose/state** before continuing.
- Cutting over only while **approvals/readiness** remain valid.
- CAS/optimistic concurrency when switching **activeVersion**.
- Audit logging even for rejected retries.

### 13.4. Clocks, Timezones, and DST

A common bug is scheduling "rotate on the 1st of every month at 00:00" while servers use different timezones or hit DST jumps/repeats.

Design recommendations:

- Store **UTC Instants** for createdAt, activatedAt, nextDueAt, and effectiveCutover.
- If business logic needs "start of month in a specific timezone," store an explicit **ZoneId and calendar rule**, converting to an Instant once per cycle.
- Specify how to handle **non-existent or ambiguous DST hours**; never rely on implicit container timezone defaults.
- Inject a **Clock** into code so boundary conditions can be tested precisely.
- Distinguish **Duration** (exact elapsed time) from **Period** (calendar months/years). Do not assume a "month" equals 30 days when policy means calendar start-of-month.

Vietnam currently uses Asia/Ho_Chi_Minh (UTC+07:00), yet multi-region systems should still store UTC and avoid designs tied to a fixed server timezone.

### 13.5. Time Sources and Clock Drift

A scheduler relying on a drifted local clock can execute cutover too early or too late. When key state carries legal/high sensitivity:

- Synchronize via NTP and monitor clock drift.
- Obtain effective time from an **authoritative control plane**.
- Avoid relying on timestamps supplied by unauthenticated clients.
- Use versions/epochs to ensure monotonic cutover across failovers.
- If time cannot be trusted, fail safely and alert per policy; never pick versions arbitrarily.

## 14. Sample Policy/Inventory for Time-Based Rotation

A policy should specify **milestones, permitted operations, and overdue behavior**, not merely an integer **rotationDays**.

~~~yaml
# CONCEPTUAL EXAMPLE - not a specific KMS API config.
keyId: billing-data-kek
owner: billing-platform
environment: production
purpose: wrap-invoice-dek
algorithmPolicy: approved-aes-key-wrapping
rotationPolicy:
  policyId: billing-kek-rotation-v2
  basis: activation-time
  plannedInterval: P6M           # 6 calendar months; internal example only
  zone: UTC
  prepareBefore: P14D
  usageLimitRequired: true       # actual bounds must be configured separately
  incidentOverride: true
  overdueBehavior: block-new-wrap
  historicalUnwrap: allow-if-retired-and-authorized
  requireApproval: true
  requireDRReadback: true
  destructionRequiresDependencyReview: true
activeKey:
  resourceRef: kms/billing/kek-v3
  materialVersion: provider-specific
  activatedAt: "2026-09-01T00:00:00Z"
  state: ACTIVE
pendingKey:
  resourceRef: kms/billing/kek-v4
  state: PRE_ACTIVE
  cutoverPlannedAt: "2027-03-01T00:00:00Z"
audit:
  recordPrincipalKeyVersionResult: true
  neverLogRawKey: true
~~~

**Note:** `P6M` here is a **six-month calendar period**, while `prepareBefore=P14D` is a duration/period per the policy engine's implementation. All fields are **illustrative**; never copy them straight into a KMS SDK assuming the KMS enforces them automatically.

### 14.1. Fields Needed in a Real Inventory

Beyond the policy above, the inventory should track:

- **Previous/current/next key references** with actual versions.
- **Creation/activation/retire/revoke/deletion timestamps** and differences between planned and actual.
- **Data dependencies**: encrypted objects, wrapped DEKs, client JWKS caches, certificates, backups.
- **IAM grants/consumers** and region/tenant ownership.
- **KMS provider semantics**: auto-material rotation, key ID alias rules, deletion waiting periods.
- **Change/incident IDs, approvers, cutover acknowledgements, and test evidence**.

**Never store raw KEKs, DEKs, HMAC secrets, or private signing keys** in the policy/inventory; it holds governance metadata and evidence, not another secret store.

## 15. Java 17: Deciding Whether a Key Is Due for Rotation

The following Java snippet illustrates a **policy gate for creating new protection**. It does not generate private signing keys, call a KMS, or replace a control plane; instead, it demonstrates how to:

- Use **Clock** and **Instant** to test right at the deadline.
- Distinguish **ACTIVE** from **RETIRED/REVOKED**.
- Evaluate both **time limits** and **usage limits**; reaching either condition stops new creation.
- Avoid falling back to the old key when the new key is not ready.
- Keep **historical Decrypt/Verify** separate from new Encrypt/Sign permission.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class RotationPolicyDemo {
    private RotationPolicyDemo() {}

    enum State { PRE_ACTIVE, ACTIVE, RETIRED, SUSPENDED, REVOKED }

    record KeyVersion(
            String keyId,
            String purpose,
            State state,
            Instant activatedAt,
            Instant originatorUseEndsAt,
            boolean historicalUseApproved
    ) {}

    record UsageSnapshot(
            long encryptOperations,
            long encryptedBytes
    ) {}

    record UsagePolicy(
            long maximumEncryptOperations,
            long maximumEncryptedBytes
    ) {}

    record Decision(
            boolean allowNewEncryption,
            boolean rotationRequired,
            String reason
    ) {}

    static Decision evaluateNewEncryption(
            KeyVersion key,
            UsageSnapshot usage,
            UsagePolicy limits,
            Clock clock
    ) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(usage);
        Objects.requireNonNull(limits);
        Objects.requireNonNull(clock);
        Instant now = clock.instant();

        if (!"invoice-data-encryption".equals(key.purpose())) {
            return new Decision(false, false, "PURPOSE_MISMATCH");
        }
        if (key.state() != State.ACTIVE) {
            return new Decision(false, false, "NOT_ACTIVE");
        }
        if (key.activatedAt() == null ||
                now.isBefore(key.activatedAt())) {
            return new Decision(false, false, "NOT_YET_EFFECTIVE");
        }
        if (key.originatorUseEndsAt() == null ||
                !now.isBefore(key.originatorUseEndsAt())) {
            return new Decision(false, true, "CRYPTOPERIOD_ENDED");
        }
        if (usage.encryptOperations() < 0 ||
                usage.encryptedBytes() < 0 ||
                limits.maximumEncryptOperations() <= 0 ||
                limits.maximumEncryptedBytes() <= 0) {
            return new Decision(false, false, "INVALID_USAGE_METADATA");
        }
        if (usage.encryptOperations() >=
                limits.maximumEncryptOperations() ||
                usage.encryptedBytes() >= limits.maximumEncryptedBytes()) {
            return new Decision(false, true, "USAGE_LIMIT_REACHED");
        }
        return new Decision(true, false, "ALLOWED");
    }

    static boolean allowHistoricalDecryption(
            KeyVersion key,
            boolean callerAuthorizedForRecord
    ) {
        return callerAuthorizedForRecord &&
                key.historicalUseApproved() &&
                (key.state() == State.ACTIVE ||
                 key.state() == State.RETIRED);
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        Instant activation = Instant.parse("2026-05-28T00:00:00Z");
        Instant deadline = activation.plus(Duration.ofDays(184));

        KeyVersion v1 = new KeyVersion(
                "invoice-dek-v1", "invoice-data-encryption",
                State.ACTIVE, activation, deadline, true);

        UsagePolicy limits = new UsagePolicy(
                100_000, 1_000_000_000L); // Demo thresholds only.
        UsageSnapshot used = new UsageSnapshot(1000, 4096);

        Decision atDeadline = evaluateNewEncryption(
                v1, used, limits, clock);
        System.out.println("New Encrypt allowed: " +
                atDeadline.allowNewEncryption());
        System.out.println("Rotation required: " +
                atDeadline.rotationRequired());
        System.out.println("Decision: " + atDeadline.reason());

        KeyVersion retired = new KeyVersion(
                v1.keyId(), v1.purpose(), State.RETIRED,
                v1.activatedAt(), v1.originatorUseEndsAt(), true);
        System.out.println("Historical Decrypt allowed: " +
                allowHistoricalDecryption(retired, true));
        System.out.println("Unauthorized Decrypt allowed: " +
                allowHistoricalDecryption(retired, false));
    }
}
~~~

**Important observation:** The code deliberately uses **184 days** instead of calling it "6 months," because **Duration** computes exact days/seconds, whereas a **calendar period** must use date/time APIs with an explicit `ZoneId`. Deadlines must be **pre-computed and persisted by the policy engine**, rather than letting every request re-interpret periods under implicit timezones.

### 15.1. Note on Output at the Example Boundary

In the example, activation is **2026-05-28T00:00:00Z**; adding **184 days** yields a deadline of **2026-11-28T00:00:00Z**. With the clock fixed right at the deadline, `now.isBefore(endAt)` is false.

Expected output:

~~~text
New Encrypt allowed: false
Rotation required: true
Decision: CRYPTOPERIOD_ENDED
Historical Decrypt allowed: true
Unauthorized Decrypt allowed: false
~~~

An application can enforce a policy that **stops Encrypt** right at the deadline while still permitting **Decrypt of old data** if the caller is authorized and the RETIRED key remains valid. Nothing implies that a REVOKED key is permitted for Decrypt.

### 15.2. Why Does the Code Not Call Rotate Directly?

An `evaluateNewEncryption` function only decides whether an operation is allowed. Creating/activating a new key requires:

- **Idempotent rotation workflow**, approvals, and concurrency locking.
- KMS/HSM `CreateKey`/`GenerateDataKey` appropriate for the material type.
- Key policies, grants, and `PRE_ACTIVE`/`ACTIVE` states.
- Consumer/readiness validation and auditing.
- Coordination across running regions/instances.

If every Java request seeing a deadline tried to "generate a key on the spot," concurrent requests would spawn floods of keys without inventory or consistent mapping.

### 15.3. Limitations of the Illustrative Model

1. **`UsageSnapshot` is not atomic** with Encrypt. Production must synchronize usage budgets or use a provider/encryption service guaranteeing concurrency-safe enforcement.
2. **A single Encrypt call could exceed max bytes** even when prior counts were small; forecast incoming payload bytes, bound inputs, and use reserve/commit semantics.
3. **Historical Decrypt** must also select the exact key version from the envelope, enforce tenant/resource authorization, and verify AEAD tag/AAD. The boolean above is only a policy gate.
4. **Local `KeyState` may drift from backend state.** Reconcile against KMS/HSM state and IAM rather than trusting only local records.
5. **`Duration.ofDays`** does not replace calendar month/year schedules or compliance policies.
6. **No nonce allocation or key material management** is present; this example demonstrates deadline logic, not an AES service.

## 16. Java 17: Selecting Key Versions for New Encrypt and Old Decrypt

Another vital requirement is **key version affinity**: ciphertexts encrypted under v1 must be read with v1 until re-encrypted, even after **new Encrypt** has switched to v2.

This example uses **AES-GCM** with in-memory generated key-v1/key-v2 to show the essence of version routing. **Do not use this as production KEK management code**: keys live in the JVM with no persistence, IAM, or KMS wrapping.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Map;
import java.util.Set;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class VersionedAeadDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private VersionedAeadDemo() {}

    record Envelope(
            String keyVersion,
            byte[] nonce,
            byte[] ciphertextAndTag
    ) {}

    static SecretKey freshAes256() throws Exception {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    static Envelope encryptNew(
            String activeVersion,
            byte[] plaintext,
            byte[] trustedAad,
            Map<String, SecretKey> keys,
            Set<String> allowedNewVersions
    ) throws Exception {
        if (!allowedNewVersions.contains(activeVersion)) {
            throw new SecurityException("Key not active for Encrypt");
        }
        SecretKey dek = keys.get(activeVersion);
        if (dek == null) {
            throw new SecurityException("Unknown active key");
        }
        byte[] nonce = new byte[12];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(trustedAad);
        return new Envelope(
                activeVersion, nonce, cipher.doFinal(plaintext));
    }

    static byte[] decryptHistorical(
            Envelope saved,
            byte[] expectedTrustedAad,
            Map<String, SecretKey> keys,
            Set<String> historicalReadVersions,
            boolean callerAuthorized
    ) throws Exception {
        if (!callerAuthorized ||
                !historicalReadVersions.contains(saved.keyVersion()) ||
                saved.nonce().length != 12) {
            throw new SecurityException("Historical read denied");
        }
        SecretKey dek = keys.get(saved.keyVersion());
        if (dek == null) {
            throw new SecurityException("Missing historical key");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(128, saved.nonce()));
        cipher.updateAAD(expectedTrustedAad);
        return cipher.doFinal(saved.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey v1 = freshAes256();
        SecretKey v2 = freshAes256();
        Map<String, SecretKey> inventory = Map.of(
                "dek-v1", v1, "dek-v2", v2);
        byte[] aad = "tenant-a/invoice-42/purpose=invoice-v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Old invoice"
                .getBytes(StandardCharsets.UTF_8);

        // Before cutover: new Encrypt uses v1 only.
        Envelope oldRecord = encryptNew(
                "dek-v1", plaintext, aad, inventory, Set.of("dek-v1"));

        // After cutover: new Encrypt uses v2 only, while v1 remains readable.
        Envelope newRecord = encryptNew(
                "dek-v2", plaintext, aad, inventory, Set.of("dek-v2"));

        byte[] oldPlain = decryptHistorical(
                oldRecord, aad, inventory, Set.of("dek-v1", "dek-v2"), true);
        byte[] newPlain = decryptHistorical(
                newRecord, aad, inventory, Set.of("dek-v1", "dek-v2"), true);

        System.out.println("Old version: " + oldRecord.keyVersion());
        System.out.println("New version: " + newRecord.keyVersion());
        System.out.println("Old readable: " +
                java.util.Arrays.equals(plaintext, oldPlain));
        System.out.println("New readable: " +
                java.util.Arrays.equals(plaintext, newPlain));
    }
}
~~~

Expected output:

~~~text
Old version: dek-v1
New version: dek-v2
Old readable: true
New readable: true
~~~

### 16.1. From Demo to Production

In a real environment:

- **DEKs should not sit in an unbounded shared `Map`.** Store wrapped DEKs alongside ciphertexts, keep KEKs in KMS/HSM, and restrict Unwrap permissions.
- **Key references/versions must be integrity-protected** and validated against an allowlist/tenant scope; never blindly trust client-supplied strings.
- **AAD must be built from authenticated metadata** (tenant/record/purpose), not an unauthorized request.
- **Nonce uniqueness under the same DEK** must be managed alongside usage limits and concurrency.
- **The demo's `Map` and `Set` are not durable policy authority**; use an evidenced control plane/IAM/KMS state.
- **Record byte arrays can be mutated**; production needs immutable envelopes/defensive copies, size bounds, and safe parsers.
- **Retiring v1 does not mean key-v1 can be deleted immediately**; wait until old data is re-encrypted or retention obligations expire.
- **`AEADBadTagException`** must reject plaintext; never retry under other keys or strip AAD just to make Decrypt succeed.

### 16.2. Time-Based Rotation and Re-Encryption Have Different Schedules

This code **only changes the key for new data**. If policy requires "after one year, all ciphertexts must also be re-encrypted with a new DEK," that is **a separate migration job**:

1. Locate records referencing DEK-v1.
2. Decrypt under authorization and verify tag/AAD.
3. Generate/operate DEK-v2 per policy with a fresh nonce.
4. Write the new envelope using a transaction/optimistic version lock.
5. Read back and reconcile backups/DR.
6. Delete DEK-v1 only when dependency review passes.

**Do not treat a job that switches the new-Encrypt alias as proof that all data has been re-encrypted.**

## 17. Multi-Tenant, Multi-Region, and Concurrent Rotation

An application with hundreds of tenants and multiple regions may run rotations concurrently; without a defined **scope**, a key change can cause broad outages or let one tenant use another tenant's key.

### 17.1. Choosing Policy Scope and Key Material Granularity

| Model | Advantages | Trade-offs |
| --- | --- | --- |
| **Per-object/record DEK** | Easy to bound blast radius and per-object lifecycle | More wrapped DEKs, metadata, and unwrap calls |
| **Per-tenant DEK** | Easy to schedule/revoke per tenant | Larger nonce/usage footprint and data dependencies |
| **Per-batch/data-domain DEK** | Balances cost and isolation | Requires clear record → DEK version mapping |
| **Dedicated KEK per tenant/domain** | Separate IAM/KMS scope, domain-by-domain migration | More key resources/policies, operational overhead |
| **Shared KEK with strict context and grants** | Fewer key resources | Larger blast radius; authorization is critical |
| **Signing pair per issuer/purpose** | Fewer mix-ups across JWT/receipt/release keys | Must manage multiple public key versions and consumer rollouts |

There is no absolute mandate that "every tenant must rotate monthly." Choosing **cryptoperiod and key scope** must derive from the threat model, retention, algorithm properties, and operational capability.

### 17.2. Avoiding Thundering Herds at the Same Deadline

If every tenant is scheduled for **the 1st of the month at 00:00**, the scheduler may simultaneously create thousands of KMS keys and burst unwrap/re-encrypt calls, hitting quotas/throttling and causing an outage.

Best practices:

- Stagger **preparation windows** and migration workloads across policy-permitted intervals.
- Bound concurrency, KMS/DB rates, and apply controlled retry/backoff.
- Prioritize keys **near usage limits, suspected compromised, or with heavy dependencies**.
- Use **absolute deadlines**: scheduling jitter must never push old material past its enforcement cutoff.
- Separate **cutover** (typically fast) from **rewrap/re-encrypt backlogs** (which can run longer).
- Track unfinished work; never declare all tenants rotated just because the scheduler has no new jobs queued.

### 17.3. Cross-Region Consistency

In multi-region systems, one region may switch writers to v2 while another still caches v1. When policy requires global cutover:

1. Publish **policy/version epoch** from an authoritative source.
2. Verify v2 is created, granted permissions, and usable in all required regions.
3. Block **Create with v1** once the epoch takes effect.
4. Record the **actual key material version used** alongside every ciphertext/signature.
5. Detect isolated instances or stale caches.
6. Respect **KMS regional key/replication differences**; never assume identical aliases share identical key material across regions.

**Consistency requirements depend on business needs:** Some systems accept a bounded transition window, while others require strict cutover. Policy, metadata, and tests must reflect that choice.

### 17.4. IAM and Tenant Scope

A principal permitted to **Decrypt with tenant A's KEK** is not automatically allowed to read all of tenant A's records, let alone tenant B's. Across key transitions, preserve:

- KMS/IAM grants scoped to the right resource, tenant, environment, and operation.
- Application authorization per record and data ownership.
- AEAD AAD/encryption context from trusted sources, never solely client-supplied.
- Key ID/version allowlists and unrevoked state for the requested operation.

Never use rotation to accidentally **widen permissions from KEK-v1 to KEK-v2** by granting temporary wildcard permissions and forgetting to revoke them.

## 18. Backups, DR, and Historical Data in the Rotation Lifecycle

Rotation is truly safe only if **ciphertexts and signatures that must be retained** remain processable after migration and disaster recovery.

### 18.1. Pre-Cutover Snapshots

Example:

~~~text
T0: Backup contains wrappedDEK under KEK-v1
T1: Production rewraps wrappedDEKs to KEK-v2
T2: Production stops using KEK-v1
T3: KEK-v1 is destroyed
T4: DR restores T0 backup
~~~

If data at T0 still needs recovery, yet KEK-v1 was destroyed with no alternative recovery mechanism, **DR restore can fail even though the backup is intact**. Destroying a KEK therefore depends on **all data copies and retention**, not just the active serving database.

### 18.2. Do Not Store Raw KEKs Outside Inventory "Just in Case"

A file holding an old raw KEK on a USB drive or internal ticket is not a valid DR strategy when policy mandates non-extractability. It undermines the KMS/HSM boundary and makes destruction/crypto-erasure unverifiable.

Depending on the environment, use:

- **Managed KMS recovery/replication** per provider semantics.
- **Approved HSM secure backup/quorum**.
- **Rewrapping backup data keys** or restoring/migrating encrypted data under controlled procedures.
- **Dedicated recovery key domains** when architecturally reviewed.
- Post-restore readback verification using **current key versions and trust**.

### 18.3. Restores Must Not Resurrect Revoked Keys

An old backup may contain:

- An alias pointing to compromised signer-v1.
- Unrevoked KMS IAM grants.
- Invalidated truststore/JWKS public-v1 entries.
- Stale `ACTIVE` key inventory states.
- Cached plaintext DEKs or old secret-manager versions.

On restore, reconcile against **current revocation epochs, tombstones, key states, and IAM policies** rather than blindly mounting a snapshot and opening traffic. A revoked key **must never revert to ACTIVE** because DR loaded old configuration data.

### 18.4. When Can an Old Key Be Destroyed?

Keep **destruction eligibility** independent from **rotation completed**. Typical checks include:

1. No new Encrypt/Sign/Wrap under the old key.
2. Still-needed ciphertexts/wrapped DEKs have been rewrapped/re-encrypted or retain an approved recovery path.
3. Historical signatures still requiring verification have sufficient public trust/certificate/timestamp evidence.
4. Backups/DR and copies of raw keys are inventoried.
5. Legal holds/retention do not prohibit destruction.
6. Owner and Security/KMS Admin approve per policy.
7. Actual KMS/HSM deletion state is verified; distinguish scheduled/pending from executed.

**Deleting a key does not delete data an attacker already obtained.** Crypto-shredding applies only within copies still under organizational control and when no other valid decryption paths remain.

## 19. When Rotation Fails: Fail Closed Without Losing Data

An automated rotation workflow can fail at any step. Classify failures and choose **safe behavior** rather than issuing an unconditional "roll back to v1."

| Failure | Risk | Handling |
| --- | --- | --- |
| **Failed to create key-v2** | Overdue or cutover not ready | Alert, idempotent retry; block new creation if policy requires |
| **v2 created without grants** | Writers/signers fail after cutover | Run permission readiness tests before activation |
| **Public-v2 has not reached verifiers** | New signatures cannot be verified | Prepare JWKS/cert distribution before cutover |
| **Alias changed but app caches v1** | Encrypt/Sign still uses v1 past deadline | Key version telemetry, invalidation, hard policy gate |
| **KMS throttling during bulk rewrap** | Timeouts and migration backlog | Concurrency caps, backoff, staggered workloads |
| **Non-atomic metadata update** | Wrapped DEK and KEK ref out of sync | Transaction/CAS, idempotent jobs, readback |
| **Data migration corrupts AAD/tag** | Unreadable data or integrity failure | Block publishing bad records, keep valid ones, investigate thoroughly |
| **Service offline during cutover** | Uses old version upon returning | Startup reconciliation, minimum epoch enforcement |
| **DR restore from old snapshot** | Old key grants/trust resurrected | Reconcile key state with current control plane |
| **Clock drift or DST** | Rotation executes off-schedule | UTC Instant, ZoneId policy, monitoring |
| **v1 compromised during planned overlap** | Attacker keeps exploiting v1 | Emergency revoke, drop planned overlap |
| **v1 destroyed prematurely** | Old data unreadable | Dependency preflight and recovery review |

### 19.1. Two Types of Rollback to Distinguish

**Operational rollback while v1 remains trusted:** If v2 is broken and policy permits, a controlled recovery in an **approved exception window** may be needed. Record approval, duration, and protected data.

**Security rollback to a compromised/revoked v1:** **Prohibited.** Move to v3 or a safe HA/DR path; never lower security protections just to let requests succeed.

### 19.2. Overdue Behavior Must Be Defined in Advance

A system may choose:

- **Fail closed:** Reject new Encrypt/Sign/Wrap with expired material. Suitable when policy strictly forbids exceeding deadlines.
- **Approved grace period:** Permit bounded v1 operations in an explicit window when v1 is **not suspected compromised**, with audit and owner approval.
- **Safe degraded mode:** Allow reading historical data per authorization while blocking new ciphertexts/signatures until v2 is ready.

Never **silently continue using an old key forever**, or fall back to a hardcoded key / test secret when KMS fails.

### 19.3. HSM/KMS Must Still Enforce State

If the app only checks deadlines in local config while a principal can still call KMS Sign/Encrypt on v1, an outdated or compromised service can bypass the local check. Enforce **IAM/key attributes/policies** at the controllable boundary while auditing unexpected calls.

Where an HSM cannot enforce deadlines natively, deploy an **authorization gateway or key service** backed by authoritative policy versions rather than relying on comments or local enums.

## 20. Incident-Driven Rotation and Key Compromise

Calendar schedules are not the only control. When new risk information emerges, **rotation deadlines must be shortened** or acted upon immediately via incident response.

### 20.1. Incident Classification

| Incident | Potential Impact Scope | Required Beyond Key Replacement |
| --- | --- | --- |
| **Raw DEK exposed** | Data encrypted under that DEK | Re-encrypt still-needed data, assess ciphertexts held by attacker |
| **Raw KEK exposed** | Many DEKs wrapped under that KEK | Replace KEK, assess old wrapped DEKs, possibly replace DEKs/re-encrypt |
| **KMS Unwrap grant abused** | DEKs the principal unwrapped or could unwrap | Revoke grant, investigate audit, restrict data access |
| **Private signing key exposed** | Forged signatures, affected tokens/documents | Distribute public-v2 and revocation to verifiers |
| **HSM Sign API abused** | Unauthorized signatures even if raw key unexported | Block principal, investigate signed content/frequency |
| **Shared MAC key exposed** | Partners/receivers may accept forged MACs | Distribute new key, anti-replay, stop trusting v1 |
| **Public trust registry altered** | Verifiers trust attacker's public key | Restore trust source, revoke rogue key, check sessions |
| **CSPRNG/DRBG flaw during generation** | Batch of keys may be weak from creation | Isolate generated keys, regenerate from trusted source |

### 20.2. Response Workflow

1. **Triage:** Identify key ID/version, algorithm, purpose, owner, environment, and compromise indicators.
2. **Containment:** Suspend risky Sign/Encrypt/Unwrap permissions or key trust; preserve audits.
3. **Scope:** Inventory dependent ciphertexts, wrapped DEKs, public-key consumers, signed tokens/documents, and backups.
4. **Replacement:** Generate a new key within a safe boundary; never copy old secrets.
5. **Distribution:** Update IAM grants, distribute public verification keys/certificates or MAC keys to authenticated recipients.
6. **Data remediation:** Rewrap **if only KEK policy changed**, re-encrypt **when DEK exposure demands it**, handle signatures/tokens per policy.
7. **Validation:** Run negative tests against the old key, verify readback, KMS operation logs, and consumer caches.
8. **Closure:** Preserve evidence, residual risk, and backup/DR handling conditions; never claim all copies were erased without evidence.

### 20.3. Why Planned Rotation Is Insufficient for Compromise

Suppose v1 is scheduled for replacement on Dec 1, but the raw key is stolen on Nov 20. Waiting until Dec 1 to create v2 lets the attacker **forge signatures or decrypt data** throughout the remaining window.

Even after Dec 1, if the attacker already holds the **raw key and old ciphertexts/tokens**, replacing material at the source **does not revoke external copies**. Evaluate **trust revocation, data access, and incident history**.

## 21. Case Study: Time-Based Rotation for a Java Invoicing Platform

A multi-tenant platform operates:

- **Billing API:** Creates and stores invoices encrypted with **AES-GCM DEKs**.
- **Envelope encryption:** DEKs are wrapped by a **KEK in managed KMS**.
- **Invoice Signing Service:** Signs issued invoices using a **private signing key in an HSM**.
- **Webhook Gateway:** Sends partner notifications with a **shared HMAC key** per policy.
- **Partner Verifiers:** Validate invoice signatures and authenticity using a **public verification key**.
- **SRE/Security/Data Owner:** Manage schedules, IAM grants, KMS, retention, incident response, and DR.

Key types do not share the same cryptoperiod merely because they appear in the same invoice flow:

| Key | New Operation | Historical Operation | Rotation Impact |
| --- | --- | --- | --- |
| **Invoice-domain DEK** | AES-GCM Encrypt | AES-GCM Decrypt | New data uses new DEK; old data needs a read path |
| **KMS KEK** | Wrap new encrypted data keys | Unwrap old blobs | May use KMS rotation or rewrap per provider |
| **Private invoice signer** | Sign new documents | Private key not needed for Verify | Public key/certificate v2 must be distributed |
| **Public verification key** | Verify v2 and history per policy | Verify v1 if trust/retention allows | Key registry, caches, and evidence history |
| **Shared webhook HMAC** | Generate new MACs | Check MAC v1 during bounded overlap | Both sides must cut over and prevent replay |
| **TLS ephemeral traffic key** | Per TLS session/key schedule | Per session lifecycle | Independent of KEK or JWT signer deadlines |

### 21.1. Planned Rotation Scenario

**Scenario:** Internal security policy schedules a KEK and signing-key cutover at the start of the next operational period, while DEK rotation additionally tracks usage. This is an **illustrative schedule**, not a mandatory standard cadence.

**Phase A — Two weeks before cutover**

1. Application owner inventories KEK-v3, signer-v7, DEK domains, ciphertexts, and partners.
2. KMS creates KEK-v4 or verifies approved rotation capability; HSM generates signing pair-v8.
3. IAM grants are prepared under **least privilege**, avoiding temporary wildcard admin rights.
4. Public signing key-v8 is published to the trusted registry/JWKS/certificate profile.
5. Partner verifiers test v8 and confirm readiness; webhook receivers prepare HMAC-v2 if applicable.
6. SRE dry-runs a sample set of encrypted data keys/records and DR restore.

**Phase B — Cutover**

1. Control plane publishes **rotation epoch 8** and its effective time as a UTC Instant.
2. **New Wraps** use KEK-v4 if policy/provider requires a new resource.
3. **New Signs** use private signer-v8; Sign with v7 is blocked.
4. **New Encrypts** use the active DEK per DEK policy; never assume rotating KEK replaced the DEK.
5. Writer instances record actual key ID/version; telemetry flags any instance still on v7/v3.

**Phase C — Post-cutover**

1. Verify v8 signatures at partners; read old data using exact versions.
2. Run rewrap backlog if required; every update uses concurrency control, readback, and auditing.
3. Reconcile snapshots/DR, data retention, and outstanding wrapped DEKs.
4. Retire key versions no longer used for new creation.
5. Do not destroy KEK-v3 until all recovery obligations have been resolved.

### 21.2. Failure: One Instance Still Caches key-v1

Suppose a Java pod fails to restart and continues using **signer-v7** after cutover. If private v7 remains HSM `ACTIVE` with broad IAM grants, the pod can still sign new artifacts even though the central registry lists v8.

Mitigations:

- HSM/key service blocks Sign under v7 past the policy deadline.
- Pod startup/readiness gates compare **minimum accepted epoch** against the control plane.
- Logs/metrics include **actual key version** per Sign.
- Alert on any Sign with v7 after cutover.
- Provide a safe retry path using signer-v8; never silently accept v7.

**Lesson:** Updating an alias in a config file is not proof that cryptoperiod is enforced where the private key lives.

### 21.3. Failure: Rewrap Completes on Primary but Not on Backup

If backup T0 still holds wrapped DEKs under KEK-v3, deleting KEK-v3 can break restores. The application owner must pull dependency lists and test DR, or maintain an approved recovery mechanism with explicit retention.

Never "solve" this by exporting raw KEK-v3 to an uncontrolled file. Controlling key copies is the entire reason for using a managed KMS/HSM.

### 21.4. Incident: Private signer-v7 Exposed Before Cutover

This is no longer a planned rotation:

1. IR isolates credentials/KMS grants and assesses raw-key exposure.
2. HSM/issuer halts Sign v7 and propagates revocation status to partner verifiers.
3. Activate signer-v8 or generate a new key inside a clean boundary per emergency policy.
4. Reconcile signatures/tokens issued during the suspected exposure window; do not look at key ID alone.
5. Review trusted timestamps/evidence for historical invoices.
6. Do not grant v7 a planned overlap just so legacy partners can keep verifying; apply incident-driven trust and timestamp evidence decisions.

## 22. Auditing and Metrics Proving Successful Rotation

Rotation requires **evidence**, not merely a status badge on a dashboard.

### 22.1. Recommended Audit Record Fields

| Field | Role |
| --- | --- |
| **rotationRequestId / changeId / incidentId** | Idempotency and approval source |
| **keyId, oldVersion, newVersion** | Identifies replaced material |
| **owner, environment, tenant, purpose** | Accountability scope |
| **algorithm / provider / storage boundary** | Cryptographic boundary verification |
| **cryptoperiodPolicyId / policyVersion** | Explains deadline and cutover rationale |
| **createdAt / activatedAt / retiredAt** | Actual timestamps, not only planned ones |
| **plannedDueAt / actualCutoverAt** | Measures lag and policy violations |
| **principal / approver / operation** | Separation of duties |
| **KMS/HSM response / key state** | Backend execution evidence |
| **consumer ack / instance versions** | Whether relying parties and writers transitioned |
| **rewrap/re-encrypt counts** | Records migrated vs. still outstanding |
| **backup/DR validation** | Proves recovery path |
| **revocation/destruction status** | Distinguishes queued, pending, completed |
| **exception/residual-risk record** | Avoids overstating completion beyond evidence |

**Never store raw private signing keys, DEKs, KEKs, MAC secrets, or plaintext data** in audit logs. Key IDs and context may carry business metadata, so classify and restrict read access as well.

### 22.2. Metrics to Measure

- **Rotation overdue count:** Keys past deadline for new-creation operations.
- **Key age by purpose:** Age distribution by key class and environment.
- **Time to cutover:** Delay from `scheduledDueAt` to actual cutover.
- **Old-key new-use count:** New Sign/Encrypt/Wrap operations still using old versions past deadline.
- **Consumer readiness coverage:** Share of partners/regions/instances able to consume v2.
- **Migration coverage:** Remaining wrapped DEKs/ciphertexts tied to old material.
- **KMS/HSM error rate and latency:** Errors/quotas/timeouts during migration.
- **Historical read success:** Old data still decrypting/verifying per policy.
- **Revocation propagation lag:** Delay until a compromised key is effectively blocked.
- **DR recovery coverage:** Proof of successful restore across retained data and key versions.
- **Unexpected grants/policy drift:** Unapproved permissions introduced during rotation.

### 22.3. Actionable Alerts

| Alert | Suggested Action |
| --- | --- |
| Key expiring within preparation window | Open ticket, generate v2, and test readiness |
| Deadline reached without v2 active | Block new operations per policy; escalate/incident |
| Old-key Sign after cutover | Isolate instance/grant, investigate unauthorized signing |
| Old-key Encrypt after cutover | Quarantine mis-encrypted new ciphertexts, fix writer, audit |
| Wrapped DEKs still use KEK pending destruction | Block deletion, complete recovery/migration |
| JWKS cache lacks public-v2 | Assist rollout or reschedule cutover with approval |
| Key v1 revoked yet DR restore activates it | Block traffic, reconcile trust/IAM state |
| Usage/nonce approaching limit ahead of deadline | Rotate urgently on usage without waiting for calendar |

**Thresholds must come from policy and operational telemetry**, rather than treating any warning level as a universal standard target.

## 23. Testing Time-Based Rotation

### 23.1. Time and State Test Matrix

| Test Case | Expected Result |
| --- | --- |
| **now immediately before deadline** | New creation permitted if state/usage/authorization are valid |
| **now exactly at deadline** | Old key denied for new creation per exclusive-end rule |
| **now after deadline** | Old key can no longer Encrypt/Sign/Wrap new data |
| **Key PRE_ACTIVE before cutover** | Not used for production new-creation operations |
| **Key RETIRED with valid historical ciphertext** | Decrypt permitted if policy and IAM allow |
| **Key REVOKED/compromised** | No new creation; Verify/Decrypt per trust/incident policy |
| **Clock skew or timezone change** | System uses UTC Instant/control plane without drifting deadlines |
| **Start-of-month schedule landing on DST transition** | ZoneId rule well-defined and conversion deterministic |
| **createdAt differs from activatedAt** | Deadline computed from policy-defined anchor |
| **Usage limit reached before deadline** | Stops/rotates ahead of calendar date |
| **Single request exceeds remaining bytes budget** | Does not Encrypt if reservation/budget is insufficient |
| **Missing key inventory state** | Never allows new creation with unknown key state |

### 23.2. Operational, Data, and Trust Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Scheduler receives same event twice | Idempotent; does not spawn multiple active keys |
| Two rotation workers run concurrently | Only one valid cutover; version/CAS stays consistent |
| v2 created then disconnect before inventory write | Reconciles KMS resource without unintentionally creating v3 |
| KMS-v2 grants not ready | Does not blindly cut over; readiness gate fails |
| One pod caches alias-v1 | Telemetry detects, local/hard policy gate blocks new-use |
| Rotating private signing key | Verifiers trust public-v2 from valid issuer before new signing |
| Old JWT key compromised | Revocation/invalidations and caches handled properly |
| Certificate renewed reusing private key | Does not report "rekey done" if policy needs new material |
| Planned HMAC key rotation | Sender and verifier switch to v2, bounded overlap, anti-replay |
| HMAC-v1 compromised during overlap | v1 no longer accepted on the planned schedule |
| KEK-v1 rewrap to KEK-v2 | Wrapped DEK blob/key reference changes, payload stays readable |
| DEK-v1 requires replacement | Re-encrypt payload with DEK-v2 using fresh nonce |
| AES-GCM tag/AAD tampered | Decrypt rejected, no bad fallback |
| Race on metadata/wrapped DEK update | CAS/transaction prevents mismatch |
| KMS outage during rotation | Fail closed / bounded retry, no hardcoded raw key |
| Primary succeeds, DR uses old snapshot | Recovery path can use right key or surfaces explicit blocker |
| Destroy key with remaining dependencies | Dependency/retention preflight denies |
| Restore IAM/JWKS from pre-revoke backup | Does not resurrect old trust/key state |

### 23.3. Empirical Verification Matters

**Unit testing `dueAt` is not enough.** You also need:

- **Clock-injection tests** for exact boundaries, timezones, and calendar months.
- **Integration tests** against real KMS/HSM/secret-manager APIs in an authorized test environment.
- **Negative tests** for retired/revoked keys, cross-tenant attempts, and algorithm mismatches.
- **Chaos/failure tests** for timeouts, KMS throttling, partial writes, and leader failover.
- **Restore drills** proving historical backups remain readable.
- **Canary rollouts** measuring which writers/consumers actually use v2.
- **Security incident tabletop exercises** testing shortened rotation timelines during compromise.

Do not mark "created key-v2 successfully" as final acceptance if the application still produces new ciphertexts under key-v1.

## 24. Common Pitfalls in Time-Based Rotation

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **One fixed period for all key types** | Ignores cryptoperiod and threat model | Policy per purpose, volume, algorithm, and retention |
| **Treating `dueAt` as mandatory destroy date** | Loses historical Decrypt/Verify capability | Separate originator period from recipient period |
| **Switching alias and claiming material rotated** | Alias might still point to old key | Verify key ID/fingerprint/material version |
| **Renewing a certificate and calling it rekey** | Private signing key may remain unchanged | Generate new pair and check provenance |
| **Rotating KEK and claiming all DEKs rotated** | Raw DEKs and nonce budgets stay unchanged | Separate KEK rewrap from DEK re-encryption |
| **Cron only, no deadline enforcement** | Old key keeps Encrypting/Signing forever | Policy gate at crypto execution point + telemetry |
| **Selecting key by current alias when Decrypting old data** | Fails to open v1 ciphertexts | Store exact version / wrapped key reference |
| **Deleting key v1 right after cutover** | Old backups/ciphertexts lose read path | Dependency inventory, migration, and retention |
| **Keeping key-v1 as fallback after revocation** | Attackers continue exploiting compromised secret | Emergency cutoff and safe DR |
| **Generating new key inside every request hitting deadline** | Races, duplicate versions, missing inventory | Scheduler with leases/idempotency/approvals |
| **Monthly cron job in implicit timezone** | Rotation slips by hours/days or DST | UTC Instant, ZoneId, and Calendar rules |
| **Counting a month as 30 days*** | Policy schedule drifts | Period/ZonedDateTime for calendar schedules |
| **Not counting Encrypts/nonces before deadline** | May exceed AEAD bounds | Usage-triggered rotation and budgets |
| **Shared DEK across writers starting counter at 0** | GCM nonce reuse | Designed nonce allocation or isolated DEK scope |
| **Interpreting KMS auto-rotation as DB re-encryption** | No real migration; false security assumptions | Verify provider semantics and blob versions |
| **Storing only alias, not actual key version** | Unable to trace data/signatures | Key ID/version in envelope, signature metadata, audit |
| **Not preparing verifiers before Sign-v2** | New tokens/documents rejected | Pre-publish trusted public v2, readiness tests |
| **Keeping JWT public-v1 forever after raw private v1 leak** | Forged signatures may still be accepted | Revocation propagation, cache invalidation |
| **HMAC verifier tries all keys indefinitely** | Old secret can still forge; hard to audit | Key ID, bounded overlap, anti-replay |
| **Granting temporary IAM wildcards for migration and forgetting** | Excessive privilege persists after rotation | Scoped grants, expiry, dual control, audit |
| **Omitting CAS during rewrap** | Metadata mismatch, unreadable data | Atomic update, optimistic locking, readback |
| **Destroying immediately once primary rotates** | DR/historical snapshots unreadable | Backup dependency checks and restore drills |
| **Checking only `status=WRITTEN/ROTATED` on dashboard** | Does not prove actual key usage shifted | Check KMS logs, ciphertext metadata, instance versions |
| **Logging raw keys or plaintext to debug rotation** | Creates new secret-leak vector | Log key ID, operation, result, and correlation |

## 25. Checklist for Reviewing Time-Based Rotation Policies

Before deploying or signing off, answer:

1. **Purpose:** Is this a DEK, KEK, signing key, TLS private key, shared MAC key, or session key?
2. **Cryptoperiod:** Are new-protection creation lifetime and old-data processing lifetime separated?
3. **Cadence basis:** Is the interval justified by threat model, algorithm, usage volume, data, and applicable policy?
4. **Time origin:** Is the deadline measured from createdAt, activatedAt, or an approved calendar anchor?
5. **Time representation:** Are effective instants stored in UTC `Instant`, with clear `ZoneId` and DST rules for calendar policies?
6. **Usage thresholds:** Are nonces/counts/bytes or provider limits tracked to force early rotation if needed?
7. **Emergency trigger:** Is there a path to shorten deadlines upon raw key leak, IAM abuse, weak algorithm, or compromise?
8. **Owners:** Are application owner, security approver, data owner, and KMS/HSM operator assigned?
9. **Key inventory:** Does it capture key ID/version, purpose, owner, state, environment, region, consumers, and dependencies?
10. **Material:** Is genuinely new key material generated when policy requires, rather than just changing an alias/certificate/password?
11. **Private material boundary:** Are HSM/KMS, non-exportability, and proper grants in place?
12. **Preflight:** Was v2 created, policy/IAM granted, Sign/Encrypt/Wrap tested, and negative cases verified?
13. **Verifier/recipient readiness:** Did public keys, certificates, JWKS, or HMAC secrets reach intended recipients?
14. **Cutover:** Is active version updated atomically/versioned, and do all writers/senders follow it?
15. **Old-key create operations:** Past the deadline, is v1 blocked for new Sign/Encrypt/Wrap?
16. **Historical use:** Are old Decrypt/Verify/Unwrap operations routed by exact key version and policy?
17. **Encryption metadata:** Do envelopes preserve wrapped DEK, nonce/tag, AAD/algorithm, and exact key reference?
18. **KEK/DEK separation:** Are auto KEK rotation, DEK rewrap, and payload re-encryption properly distinguished?
19. **Concurrent migration:** Do rotation jobs have leases, idempotency, retries, and CAS/transactions?
20. **Multi-tenant:** Are permissions/keys isolated by environment, tenant, and purpose, with record-level authorization?
21. **KMS capacity:** Are deadlines, KMS quotas, API latency, and batch backlogs planned together?
22. **Backup/DR:** Do old snapshots have a valid restore path before keys are destroyed?
23. **Revocation:** Are compromised keys blocked in KMS/HSM and across verifiers/caches?
24. **Rollback:** Is there a safe recovery plan that never resurrects a revoked key?
25. **Destruction:** Are retention/legal holds/dependency reviews and approvals verified before destruction?
26. **Audit:** Are planned/actual timestamps, old/new versions, approvers, operations, results, and incident links logged without exposing secrets?
27. **Monitoring:** Are there alerts for overdue keys, old-key new-use, migration backlogs, trust distribution lag, and KMS outages?
28. **Verification:** Are negative tests, readback, cross-region checks, and restore drills run for both planned and emergency rotations?
29. **Exceptions:** Does every grace period have an owner, expiry, scope limit, and evidence?
30. **Continuous review:** Are policies reviewed after incidents, algorithm/KMS provider changes, and data retention updates?

## 26. Takeaways

- **Time-based rotation** replaces **key material for new operations** under a governed cryptoperiod; it is not merely swapping an alias, password, or certificate.
- **Cryptoperiods carry per-operation semantics.** New Encrypt/Sign/Wrap must generally switch to v2 at cutover; historical Decrypt/Verify/Unwrap may still require v1 per policy.
- **Rotation intervals must derive from risk/algorithm/usage/retention and applicable standards**, rather than copying one number across all key types.
- **Scheduled deadlines do not replace usage limits**, especially AES-GCM nonce uniqueness per DEK and encryption-count caps.
- **KEK rotation, DEK rewrap, and payload re-encryption are distinct actions.** Rewrapping does not replace a DEK or eliminate risk from an already exposed raw DEK.
- **Signing-key rotation requires trusted public-key rollout.** JWKS/PKI/certificate caches and historical signatures must be planned; certificate renewal does not necessarily replace private material.
- **KMS automatic rotation follows provider-specific semantics.** Never assume it replaces all DEKs/ciphertexts or handles all retention obligations automatically.
- **Schedulers must be idempotent and versioned**, using unambiguous UTC anchors, multi-instance/multi-region coordination, readback, and post-cutover old-key controls.
- **Never destroy a key just because its new-creation deadline passed.** Backups, DR, wrapped DEKs, ciphertexts, and verification evidence may still depend on it.
- **Compromise incidents must trigger emergency rotation/revocation** without waiting for the schedule. Replacing a key does not revoke raw material already stolen by an attacker.
- **Audits and negative tests** must prove in practice that v1 no longer creates new protection, v2 is actively used, and old data remains safe per policy.

To evaluate **time-based rotation**, ask three questions: **"Under what conditions is this key due to stop creating new protection?", "Which ciphertexts, signatures, and recipients still depend on the old key?", and "What evidence proves all writers/signers switched to the new key without losing data or resurrecting a revoked key?"** Only when answered with **policy, key inventory, KMS/HSM state, key-version telemetry, and test results** does rotation become an operational and verifiable security control.
