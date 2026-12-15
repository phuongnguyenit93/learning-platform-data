# Re-wrapping: Changing the Key Protection Layer Without Re-encrypting Data

## 1. The Problem: When a KEK Reaches Its Cryptoperiod, Must Millions of Records Be Re-encrypted?

A Java system stores ten million sensitive records. Each record is encrypted with its own **Data Encryption Key (DEK)** using **AES-GCM**. Each DEK itself is encrypted under a **Key Encryption Key (KEK)** stored in KMS/HSM. At scheduled rotation time, the organization wants to stop using KEK-v1 to protect new DEKs and switch to KEK-v2.

Two very different options exist:

- Decrypt all data and **re-encrypt with new DEKs**. This alters data ciphertexts, consumes heavy I/O, increases plaintext memory residency, and demands complex migration controls.
- Unwrap each DEK under KEK-v1, then **wrap the same DEK** under KEK-v2. When designed properly, **data ciphertext, data nonce, and data tag stay untouched**.

The second option is **re-wrapping**, the topic of this lesson.

**Re-wrapping** transforms a **wrapped key material** representation from an older key-protection layer to a newer key-protection layer, or an approved wrapping profile/metadata, **without intentionally changing the underlying wrapped key material itself**. Under envelope encryption, the typical operation looks like:

~~~text
Before:
  DEK --------AES-GCM encrypt data-------> ciphertext-data
   |
   +--------Wrap with KEK-v1-------------> wrapped-DEK-v1

After re-wrapping:
  SAME DEK ---AES-GCM encrypt data-------> SAME ciphertext-data
   |
   +--------Wrap with KEK-v2-------------> wrapped-DEK-v2
~~~

Re-wrapping enables **KEK rotation**, restricts old KEKs from new operations, assists KMS/HSM provider transitions in some cases, updates wrapping profiles, and strengthens key-hierarchy lifecycle governance.

However, **re-wrapping does not turn an old DEK into a new DEK**, does not revoke an attacker's ability to decrypt if they already possess the DEK, and does not neutralize old wrapped DEKs copied alongside a compromised old KEK.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects key lifecycle, **cryptoperiods**, AES-GCM, key hierarchies, envelope encryption, KMS/HSM, IAM, auditing, backup/restore, rotation, and incident response.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **re-wrapping, re-encryption, re-keying, key rotation, key import, and KMS ReEncrypt**.
2. Explain why re-wrapping preserves data ciphertext and the conditions under which it cannot.
3. Describe the **DEK–KEK** key hierarchy, trust boundaries, and where plaintext DEKs may surface.
4. Design sufficient envelope metadata covering **old/new KEK references, key versions, wrapping algorithms, nonces/tags, context/AAD, and data formats**.
5. Plan KEK rotation incorporating **cryptoperiods, old-key read policies, migration, rollbacks, backups, and key destruction gates**.
6. Know when to choose **KMS/HSM-native rewrap** versus application-mediated unwrap/wrap and their respective risks.
7. Analyze **atomicity, retry/idempotency, dual-wrapped DEKs, concurrent writes, and migration high-watermarks**.
8. Understand **compromise response**: why rewrapping is insufficient when a DEK or KEK-v1 leaked alongside historical data.
9. Read a **Java 17** example using an AES-GCM data DEK and AES-GCM wrapping under two distinct KEKs, verifying rewrap leaves data ciphertext unchanged.
10. Apply checklists, production scenarios, and self-check questions to evaluate security.

## 2. Terminology: Which Layer Does Re-wrapping Change?

| Component | Role | Changes during KEK rewrap? |
| --- | --- | --- |
| **Plaintext data** | Data being protected | **Need not** be read when rewrapping DEK alone |
| **DEK material** | Key encrypting/decrypting data | **No**; retains exact raw key bytes |
| **Data ciphertext** | Data encrypted under DEK | **No**, if format and data-AAD stay independent of KEK version |
| **Data nonce and tag** | AEAD values of data layer | **No**, when data ciphertext is not re-encrypted |
| **KEK material** | Key protecting the DEK | **Can change** from KEK-v1 to KEK-v2 |
| **Wrapped DEK** | DEK wrapped under a KEK | **Yes**, typically a new blob |
| **Wrap nonce/tag/IV** | Cryptographic metadata of wrapping layer | **May change** per mechanism; allocate fresh nonce for GCM |
| **KEK ID/version** | Identifies which key performs Unwrap | **Yes**, must update atomically with blob |
| **Wrap context/AAD** | Binds purpose, tenant, key ID, version | **May change**; must reconstruct and verify |
| **DEK cryptoperiod/usage history** | Age and invocation count of DEK | **Never resets** because DEK stays identical |
| **KEK cryptoperiod** | Allowed KEK Wrap/Unwrap timeline per policy | Governed by **each KEK version's** lifecycle |

### 2.1. Three Terms Frequently Conflated

**KEK rotation:** moving from an old KEK to a new KEK for new wrapping operations. Re-wrapping old DEKs can accompany rotation, though not every system rewraps all DEKs immediately.

**DEK rotation/re-keying:** generating fresh DEK material, normally requiring **decrypting old data and re-encrypting** under the new DEK or via an approved migration path.

**Re-encryption** carries two meanings depending on context:

- In the **data plane**, it means decrypting and re-encrypting application data using a new DEK.
- In some **KMS APIs named ReEncrypt**, it simply moves a **data key's ciphertext** from a source key to a destination key—which is **rewrapping** in envelope encryption terminology.

Therefore **never deduce behavior from API names alone**. Inspect whether inputs represent a **wrapped DEK** or **full data ciphertext**.

### 2.2. Rewrapping Does Not Change Key Ownership

An organization can rewrap a DEK under a new KEK while still managing the identical ciphertext and dataset. That is a change in **key custody/protection**, not a transfer of tenant ownership or a grant of access to new principals. Business permissions and trust bindings still require independent verification.

## 3. KEK and DEK Lifecycle Diagram

~~~mermaid
flowchart TD
    SOURCE["Approved DEK generation"] --> DATA["AES-GCM data ciphertext"]
    SOURCE --> W1["Wrapped DEK under KEK-v1"]
    W1 --> STORE[("Envelope storage")]
    DATA --> STORE
    K1["KEK-v1 cryptoperiod ending"] --> NEW["Create and validate KEK-v2"]
    NEW --> CUT["Switch NEW wrapping operations to KEK-v2"]
    CUT --> MIG["Rewrap existing DEKs KEK-v1 to KEK-v2"]
    STORE --> MIG
    MIG --> VERIFY["Verify wrapped blob + unchanged data ciphertext"]
    VERIFY --> RET["Old KEK-v1: restricted legacy Unwrap"]
    RET --> BACKUP["Inventory backups / restore tests / rollback window"]
    BACKUP --> DEL{"Any dependency on KEK-v1?"}
    DEL -->|Yes| RET
    DEL -->|No and approved| DEST["Controlled retirement / destruction"]
~~~

Separate two timelines:

- **KEK operational cryptoperiod:** until when can the KEK **Wrap new DEKs**? Can it still **Unwrap historical DEKs** during transition?
- **DEK operational cryptoperiod:** until when can the DEK **Encrypt new data**? Until when can that DEK **Decrypt old data**?

Durations must specify **operation and use case**. A KEK can stop wrapping new keys while still unwrapping legacy keys if key state, provider, or IAM supports it. Not every KMS offers a native "decrypt-only" key state; often IAM/grants, key selectors, or service policies must enforce it.

### 3.1. KEK Rotation Differs from DEK Replacement

Example:

~~~text
DEK-17:
  original generation: Day D0
  data Encrypt invocations: 400,000

KEK-v1:
  wraps DEK-17 until Day D1

KEK-v2:
  rewraps SAME DEK-17 at Day D1+1

DEK-17 still holds identical bytes and all 400,000 prior uses.
~~~

**Never reset nonce counters, data usage counts, or DEK cryptoperiods** after rewrap. If an AES-GCM DEK exceeded usage limits or suffered nonce reuse, handle **DEK replacement and data re-encryption** rather than merely rotating the KEK wrapper.

## 4. Conditions Required to Keep Data Ciphertext Unchanged

A typical envelope:

~~~json
{
  "formatVersion": 2,
  "tenantId": "tenant-A",
  "objectId": "invoice-154",
  "dataProfile": "AES-256-GCM",
  "dataNonce": "<base64 nonce>",
  "dataCiphertextAndTag": "<base64 data blob>",
  "wrappedDek": {
    "kekRef": "kms://key-v1",
    "wrappingProfile": "KMS-APPROVED",
    "ciphertext": "<base64 wrapped DEK>"
  },
  "contextSchema": "billing-envelope-v2"
}
~~~

This is illustrative metadata containing no raw secrets.

To rewrap **without modifying `dataCiphertextAndTag`**, guarantee:

1. **Identical DEK material:** never generate a new DEK when rewrapping.
2. **Identical data ciphertext, nonce, tag**, and data AEAD profile.
3. **Data AAD excludes mutable wrapping fields**, like the new KEK version; otherwise changing headers invalidates the data tag.
4. If data AAD includes an **envelope generation/version**, clarify whether it is an *immutable data-format version* or a *mutable wrapping version*. Never overload one ambiguous version field for both.
5. **Wrapping-layer context** builds cleanly for KEK-v2 and new metadata.
6. **Key reference resolvers** map old/new key IDs strictly to trusted material without letting clients pick arbitrary KEKs.
7. Record/version **anti-rollback** handles replays of older envelopes post-migration.

### 4.1. Domain Separation Between Data AAD and Wrap Context

~~~text
AAD-data (unchanged during rewrap):
  data-format-v2 | tenant-A | invoice-154 | data-purpose

AAD-wrap-v1:
  wrap-dek-v1 | tenant-A | invoice-154 | kek-id-v1

AAD-wrap-v2:
  wrap-dek-v1 | tenant-A | invoice-154 | kek-id-v2
~~~

If data AAD encoded the old KEK ID while business requirements demand switching the header's KEK ID, data may require **re-encryption or an explicit format migration**; you cannot mutate AAD of an already-authenticated ciphertext and keep the tag valid.

### 4.2. Storing Wrapped DEK Alone Is Insufficient

To unlock data years later, envelopes/registries must store **key ID/version, wrapping profile, encryption context/AAD, wrap nonce/tag (if any), data nonce/tag/AAD schema, ciphertext, format version, and material access rights**. Intact ciphertext remains unrecoverable if supporting metadata is lost.

## 5. Rewrap Flow from KEK-v1 to KEK-v2

~~~mermaid
sequenceDiagram
    participant P as Migration orchestrator
    participant DB as Envelope storage
    participant K as KMS/HSM
    participant A as Audit/evidence
    P->>DB: Read key metadata + wrappedDEK-v1
    P->>P: Authorize tenant/object and verify trusted key refs
    P->>K: Rewrap(oldKey, newKey, wrappedDEK, contexts)
    Note over K: Native operation if provider supports it
    K-->>P: New wrappedDEK-v2 + key reference
    P->>P: Validate new envelope metadata and unchanged data fields
    P->>DB: Atomic compare-and-swap update wrapping fields
    DB-->>P: Version updated / conflict
    P->>A: Audit success, source and destination refs, no secrets
    Note over P,K: On client-mediated paths, plaintext DEK can enter application RAM
~~~

### 5.1. Per-Record Steps

1. Identify the **record/object** and confirm migration service authorization.
2. Load envelope revision plus **old wrapped DEK, KEK ref, and wrapping context**.
3. Validate key ID/material version against **trusted policies/registries** instead of blindly trusting stored headers.
4. Call provider **Unwrap/Decrypt** on the source key blob or execute native key rewrap.
5. Wrap the **same DEK** under the new KEK with target wrapping profile/context.
6. Build new envelope metadata and swap the **wrapped blob and wrapping key reference atomically**.
7. Verify the new key unwraps and the DEK still decrypts authorized **test/reference data**.
8. Record audit evidence, progress state, and checkpoints.
9. Monitor failures and retries; never skip failed records and claim full completion.

### 5.2. Source and Target Key IDs Must Be Explicit

Never rely on friendly aliases alone. An alias can switch target between two API calls. Migration should pin **immutable source key ID/version** and **immutable destination key ID/version** per the approved plan, eliminating TOCTOU races where supported.

### 5.3. Rewrap Can Avoid Touching Data Plaintext

When operating only on wrapped DEKs, migration **does not decrypt bulk payload data**. With KMS-native rewrap, providers unwrap and re-wrap key blobs **inside their managed boundary** so clients never touch raw DEKs. Always verify exact provider contracts, supported keys, grants, contexts, and limits.

## 6. Implementation Models: Local, KMS-Native, and HSM-to-HSM

| Model | Where does plaintext DEK appear? | When appropriate? | Notes |
| --- | --- | --- | --- |
| **Native KMS rewrap/re-encrypt key blob** | Inside KMS/provider boundary per API | Provider supports converting key blobs across keys | Check API semantics, authz, source/destination contexts |
| **Client-mediated Unwrap → Wrap** | Migration app RAM | Native rewrap absent; policy allows transient raw DEK | Larger attack surface; limit secret lifetime and logs |
| **HSM-internal UnwrapKey + WrapKey** | Inside cryptographic module | Material must stay non-exportable in HSM | Check vendor mechanisms, attributes, partition rules |
| **Secure HSM-to-HSM key migration** | Protected within approved key block/transport | Moving boundaries/providers without raw key export | Trust, attestation, quorum, and features vary |
| **Password-derived KEK rewrap** | Per client-side architecture | Rotating a password protecting a DEK | Validate KDF params, salts, password strength, recovery/backups |
| **Asymmetric wrapping public key rotation** | Depends on workflow decrypting/re-encrypting small DEK | Public-key-wrapped DEKs need a new key pair | New recipient trust, RSA-OAEP/EC approved protocols |

### 6.1. Native KMS APIs Have No Universal Naming

One provider names encrypted-data-key conversion **ReEncrypt**. Another exposes only **Decrypt + Encrypt**, or **WrapKey/UnwrapKey**.

Verify:

- Is input **data ciphertext** or an **encrypted DEK**?
- What are exact source and target key references?
- Are distinct **source encryption contexts** and **target encryption contexts** required?
- How does the provider package wrapping nonce/tag metadata?
- Does the API support cross-region, cross-account, or cross-partition keys?
- Does the call ever expose plaintext DEKs to the client?
- What are quotas, access logs, failure modes, and billing?
- Can it rewrap blobs with unknown versions or disabled keys?

**Never invoke a `ReEncrypt` API and falsely announce the entire data table was re-encrypted.**

### 6.2. Client-Mediated Paths

If DEKs must enter migration application memory:

- Run workloads in hardened environments with **time-bounded IAM** and strict network controls.
- Use authenticated Unwrap/Decrypt APIs—never strip tags or AAD.
- Minimize DEK lifetime in RAM and block debug dumps/logging.
- Allocate a **fresh nonce** when wrapping under KEK-v2 if required by mode.
- Avoid caching thousands of DEKs long-term solely for throughput.
- Prepare an incident plan because compromising a migration host could expose many DEKs.
- Do not treat `Arrays.fill(byte[])` as guaranteed zeroization across JVM/provider copies.

### 6.3. Private Signing Keys and Rewrap Limits

Rewrapping a private key inside PKCS#8/keystores replaces container passwords/KEKs **without altering private signing key bytes**. However, many HSM key objects are non-extractable and **cannot export in wrapped form**; check vendor mechanisms and policies. To rotate signer identity, **generate a new private key and update public trust**, rather than rewrapping containers.

### 6.4. Password-Based Envelopes

When a DEK is wrapped by a **KEK derived from a password**, changing passwords can execute:

- Run the old KDF (Argon2id/scrypt/PBKDF2 per profile) to derive the **old KEK**.
- Perform authenticated Unwrap of the DEK.
- Generate a random salt and approved KDF parameters to derive the **new KEK**.
- Wrap the identical DEK under the new KEK and atomically update metadata.

This **preserves data ciphertext**, yet wrong passwords or lost wrapping metadata lose access to the DEK. **Changing passwords never protects old envelopes previously copied alongside the old password.** Never use raw passwords or `SHA-256(password)` directly as a KEK.

## 7. Wrapping Mechanisms and Constraints

Re-wrapping logically executes two steps, even when combined into one opaque provider call:

~~~text
DEK = AuthenticatedUnwrap(
  oldKEK, oldWrappedDEK, oldWrappingContext
)

newWrappedDEK = AuthenticatedWrap(
  newKEK, SAME DEK, newWrappingContext
)
~~~

The invariant is **identical DEK material**, not key name or length. Unwrap integrity checks must succeed; if tags, OAEP padding, or key-block integrity fail, **fail closed** without trying weaker ciphers.

| Wrapping mechanism | Used for | Conditions to verify |
| --- | --- | --- |
| **KMS native ReEncrypt/rewrap** | Converting encrypted key blobs between KMS keys | API semantics, grants, source/target contexts, provider boundaries |
| **AES-KW / AES-KWP** | Wrapping key material with dedicated primitives | Key size, usage purpose, wrapping profile, integrity |
| **AES-GCM** | AEAD wrapping DEKs under KEK + AAD | Unique wrap nonce per KEK, tag verification, context |
| **RSA-OAEP** | Wrapping small DEKs to trusted encryption public keys | Recipient trust, hash/MGF/label, payload size bounds |
| **HSM secure key block** | Module-to-module import/export | Allowed mechanisms, attestation, wrapping domains, quorum |

**Never wrap DEKs using AES-ECB, unauthenticated CBC, XOR, one-way hashes, or Base64** and call it secure re-wrapping.

### 7.1. Nonces and Usage Limits at Two Distinct Layers

If a KEK wraps multiple DEKs using AES-GCM, **every wrap encryption under that KEK requires a unique wrap nonce** per profile. Data nonces under the DEK occupy their own domain:

~~~text
Data layer:
  DEK + nonce-data + AAD-data -> data ciphertext + data tag

Wrapping layer:
  KEK + nonce-wrap + AAD-wrap -> wrapped DEK + wrap tag
~~~

When rewrapping millions of DEKs, assess **usage limits, IV collision probabilities, quotas, restarts/failovers, and distributed nonce allocation**. A random 96-bit GCM IV is not infinitely safe at massive scale. When KMS uses AES-KW/KWP or proprietary mechanisms, apply **that exact mechanism's limits** rather than importing GCM assumptions blindly.

### 7.2. Confirming Same-DEK Equivalence Without Logging Raw Keys

You can execute an **approved functional test**: the newly wrapped DEK must unlock a test ciphertext encrypted under the old DEK with exact nonce/AAD/tag. Or rely on KMS/HSM-native rewrap guarantees backed by provider audit evidence and authorized sample reads.

**Never export raw DEKs/KEKs just to hash them or log KCVs** if doing so weakens the security boundary. Any KCV/fingerprint usage requires design review and approval; KCVs prove neither entropy, provenance, nor authorization.

## 8. Rewrap and Cryptoperiods: Two Timelines

A KEK can cease **new Wraps** on Day D1 while continuing **legacy Unwraps** during migration/retention. An old DEK can stop **new Encrypts** while continuing **historical Decrypts**.

~~~text
D0     : KEK-v1 ACTIVE_FOR_WRAP
D1     : Activate KEK-v2 for NEW Wrap
D1..D2 : Rewrap wrapped DEKs v1 -> v2
D2..D3 : Old KEK-v1 restricted to approved legacy Unwrap
D3     : Dependency inventory + backup restore checks
D4     : Controlled destruction only when safe and approved
~~~

Not all providers support a native "decrypt-only" key state; enforcing it often relies on **KMS IAM, alias routing, application policy, or scoped grants**.

### 8.1. Common Triggers

| Trigger | Decision path |
| --- | --- |
| **KEK reaches new-Wrap limit** | Mint new KEK version, rewrap old DEKs per policy |
| **KMS/HSM/region transition** | Rewrap if secure transfer and compatible wrapping formats exist |
| **Password change protecting DEK** | Derive new KEK via KDF profile, rewrap same DEK |
| **Wrapping algorithm upgrade** | Rewrap under approved migration; verify key attributes/metadata |
| **KEK-v1 exposed** | Never assume rewrap suffices; evaluate old wrapped blobs and data impact |
| **DEK exposed or GCM nonce reused** | **Replace DEK + re-encrypt data**, never KEK swap alone |
| **IAM misuse** | Lock down grants, audit Unwrap/Decrypt calls and accessed DEKs |
| **Imported key material expiring** | Rewrap/restore/migrate ahead of expiry with backup coverage |
| **Data retention expires** | Execute dedicated key/data destruction checks against dependencies |

**Cryptoperiods are not merely cron schedules.** Usage caps, compromised keys, source-copy leaks, and key states can require immediate action ahead of schedule.

### 8.2. Never Reset DEK Usage Counters After Rewrap

If DEK-v7 already encrypted 300,000 objects, rewrapping it under KEK-v2 leaves its raw bytes intact. **AES-GCM nonce history and DEK cryptoperiod still belong to DEK-v7.** To get a fresh encryption budget from fresh material, mint **DEK-v8** and re-encrypt data/workloads appropriately.

## 9. Phased Production Rewrap Workflow

### 9.1. Preflight

1. **Inventory** all DEKs wrapped under KEK-v1, including cold tiers and backups.
2. Identify **source key ID/version, wrapping algorithm/context**, data formats, and tenant boundaries.
3. **Generate/validate KEK-v2** inside the approved security boundary; confirm owner/custodian, algorithm, usage, state, and non-exportability.
4. Select **native KMS rewrap vs. client-mediated**, assessing raw DEK exposure.
5. Approve **IAM migration principals**, time-bounded grants, and operation scopes.
6. Prepare **atomic metadata updates** and rollback/retry strategies.
7. Define **old-KEK dependency windows**, cryptoperiods, backup retention, and planned destruction gates.
8. Estimate request volumes, throughput, KMS quotas/rates, billing, and scan costs.
9. Define **verification evidence** and success gates separate from raw job metrics.
10. Obtain owner approval, security sign-off, and anomaly failure alerts.

### 9.2. Cut Over New Writes

Once KEK-v2 is ready, route **new DEK wrapping** to v2. If stale writers emit v1 blobs after migration scanning ends, **orphan legacy blobs** slip past migration.

- Source active KEK references strictly from trusted registries/config versions.
- Monitor Wrap operations hitting KEK-v1 post-cutover; alert/block per policy.
- Inspect queued/offline writers, retry jobs, and caches.
- Never allow user-supplied key IDs to select KEKs.
- Keep rollbacks bounded; never silently downgrade to weaker KEKs.

### 9.3. Batch Migration

Per record:

1. Read **envelope revision, old keyRef, old wrapped DEK, wrapping context**.
2. Verify resource/tenant, key ID, and algorithm against sources of truth.
3. Run **KMS-native rewrap** or verified Unwrap → Wrap.
4. Build **new wrapped DEK, new KEK ref, and new wrapping context/version**.
5. Persist all updates **atomically via optimistic concurrency**.
6. On CAS loss, reload the record; never clobber concurrent writes.
7. Save audit events, correlation IDs, and checkpoints post-commit.
8. Retry idempotently; allocate **fresh wrap nonces** if re-wrapping via AES-GCM.
9. Reconcile remaining v1 counts, unresolved errors, and coverage.

### 9.4. Verify and Retire

- Sample-test Decrypt with KEK-v2 and **expected data AAD**.
- Confirm **data ciphertext/nonce/tag stayed unchanged** where rewrap-only applies.
- Audit backups/offline archives still tied to KEK-v1; run restore tests with exact key versions.
- Review KMS IAM/grants, old-key states, replication, and caches.
- Retire/destroy KEK-v1 only when zero valid dependencies remain, backed by approvals and audit logs.

## 10. Atomic Metadata Updates and Idempotent Retries

### 10.1. Half-Finished Update Bugs

If the initial envelope is:

~~~text
wrappedDek = ciphertext under KEK-v1
kekRef = KEK-v1
~~~

and a worker updates `kekRef` first and crashes:

~~~text
wrappedDek = ciphertext under KEK-v1
kekRef = KEK-v2  <-- mismatch, unreadable
~~~

**Wrapped DEK + KEK ID/version + wrapping profile/context must update as one atomic unit.**

### 10.2. Optimistic Locking Example

~~~sql
-- PSEUDO SQL: syntax/transactions vary by storage engine.
UPDATE encrypted_objects
SET wrapped_dek = :wrapped_v2,
    kek_ref = :kek_v2,
    wrap_context_version = :context_v2,
    envelope_revision = envelope_revision + 1
WHERE tenant_id = :tenant
  AND object_id = :object
  AND envelope_revision = :observed_revision
  AND kek_ref = :expected_kek_v1;
~~~

Count completion only after transaction commit. If 0 rows update or state is ambiguous, **reload actual DB state** prior to retrying; never blindly overwrite payloads/ciphertexts.

### 10.3. Two Workers Rewrapping Simultaneously

Workers A and B may both load v1 and generate **two distinct wrapped blobs under v2** with different wrap nonces. Only one CAS succeeds. The loser discards its blob and reloads state. Both wrapping invocations still count toward **KEK-v2 usage caps**; never recycle the nonce.

### 10.4. Retries After Timeouts

If KMS rewrap succeeds yet DB update times out:

- The record may have committed v2 or stayed at v1.
- If v2 and metadata validate, mark completed based on trusted state.
- If still v1, rewrap again per provider policy without reusing prior nonces.
- On unexpected states, route to reconciliation rather than brute-forcing every key to find a match.

Include **migration plan ID, record ID, source revision, source KEK version, and target KEK version** in idempotency keys. That governs workflow deduplication, **not cryptographic GCM nonce uniqueness**.

## 11. Dual-Wrapped DEKs: When to Keep Both v1 and v2?

During major migrations, schemas might briefly store two blobs:

~~~json
{
  "dataCiphertextAndTag": "<unchanged>",
  "dataNonce": "<unchanged>",
  "envelopeRevision": 28,
  "wrappingCandidates": [
    {"kekRef": "kms://KEK-v1", "state": "LEGACY_READ_ONLY", "blob": "<old>"},
    {"kekRef": "kms://KEK-v2", "state": "PREFERRED", "blob": "<new>"}
  ]
}
~~~

Pros: supports rollback/recovery across an approved transition window. Cons: prolongs old-KEK unwrap reachability, complicates metadata/code, and **does nothing to mitigate risk if the old KEK leaked**.

**Never iterate over every KEK in the system until unwrap passes.** Select keys via trusted registries, allowlists, state checks, expirations, and audits. If an old blob fails tag verification, **reject** without falling back to weaker algorithms or other tenants.

Every dual-wrap plan requires explicit removal deadlines, tight old-key grants, and cleanup gates to prevent "permanent dual-wrapping."

## 12. KMS/HSM, IAM, and Separation of Duties

| Role | Scoped privileges needed | Should NOT have by default |
| --- | --- | --- |
| **Application writer** | Wrap under active KEK-v2 | Unwrap historical DEKs or mutate KMS policy |
| **Application reader** | Unwrap exact DEK after business authz | Bulk rewrap or Export KEK |
| **Migration worker** | Time-bounded KMS ReEncrypt/Unwrap/Wrap between v1/v2 | Broad data Decrypt/Sign, permanent rights |
| **Key owner** | Approve purpose, cryptoperiod, cutover | Raw KEK/DEK access |
| **Key custodian** | Manage key lifecycle/recovery under change control | Business plaintext or audit deletion |
| **KMS administrator** | Adjust key state/policy/grants with approval | Unilateral Decrypt across keys |
| **Security reviewer/auditor** | Inspect metadata, grants, evidence | Unwrap, Sign, Export |

Audit **effective IAM** including key resource policies, role assumptions, grants, `CreateGrant/ChangePolicy`, and cross-account paths. **Non-exportable KEKs do not prevent API abuse:** any workload holding Decrypt/Unwrap rights might obtain plaintext DEKs if APIs expose them.

### 12.1. Encryption Context and Business Authorization

If KMS mandates tenant/purpose contexts, construct them from **trusted session/resource registries**. Source and target contexts can differ; data AAD remains a separate domain. Rewrapping never grants tenant B access to tenant A's invoices simply because both share a KEK.

### 12.2. Approvals and Auditing

High-risk roots/KEKs may demand **dual control, quorum, key ceremonies**, and independent reviews. Never let one identity create a new KEK, self-grant Unwrap, execute migration, destroy the old KEK, and delete evidence.

## 13. Backups, Recovery, and Pre-Destruction Verification for Old KEKs

Even after primary DB rewrap completes, KEK-v1 may remain critical for:

- Object storage snapshots and cold archives.
- Offline backups not yet restored/rotated.
- CDC streams/replicas lagging behind metadata changes.
- Stale writer queues or export packages.
- Legacy schemas/clients holding v1 wrapped DEKs.
- Imported key material expirations or missing DR-region keys.

A restorable backup set needs at minimum:

~~~text
data ciphertext + data nonce/tag + AAD/schema
wrapped DEK + wrapping context/profile + KEK ID/version
trusted key mapping + authorization to Unwrap
source KEK material intact or valid recovery path
~~~

**Matching backup checksums never prove Decrypt works.** Restore drills must unwrap real DEKs and verify data authentication tags against authorized test records.

Before destroying KEK-v1:

1. Inventory all DEKs, backups, and key dependencies.
2. Confirm KEK-v2 paths work everywhere required.
3. Test recovery and cutover rollback paths.
4. Confirm zero producers still mint old wrapping blobs.
5. Check legal holds, retention, imported-key expiries, and provider deletion waiting periods.
6. Secure owner/custodian/security sign-off, audit logs, and post-deletion alerts.

**Deleting a shared KEK to erase one object breaks every dataset sharing that KEK.** Crypto-shredding must cover old KEK/DEK copies, caches, exported plaintexts, and snapshots.

## 14. Java 17: Rewrapping the Same DEK While Preserving Data Ciphertext

### 14.1. Example Purpose

The Java 17 snippet uses standard JCA/JCE to simulate:

1. Generating an **AES-256 DEK** and **two distinct AES-256 KEKs**.
2. Encrypting data with **DEK + AES-GCM** using tenant/object-bound data AAD.
3. **Wrapping the DEK under KEK-v1** via AES-GCM with separate wrap nonce and wrap AAD.
4. Reading data cleanly by unwrapping the DEK under KEK-v1.
5. **Unwrapping the identical DEK** under KEK-v1 and **re-wrapping** it under KEK-v2.
6. Confirming **data ciphertext/nonce/tag stay invariant**, while only the wrapped blob, KEK ref, and revision update.
7. Reading data cleanly under KEK-v2; confirming wrong tenants and tampered wrap tags fail.

**Intentional scope note:** Raw KEKs live inside the JVM rather than a **non-exportable KMS/HSM**. Sensitive production apps should call native provider rewrap/`WrapKey`/`UnwrapKey` APIs per policy instead of handling raw KEKs in process memory.

### 14.2. Standalone Java Source

Save the sample as `KeyRewrappingDemo.java` in your lab environment rather than adding it into STEP 4 module sources.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class KeyRewrappingDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int DEK_BYTES = 32;

    // Byte arrays are cloned when constructed/read.
    // Production should also impose serialized size limits.
    record GcmBlob(byte[] nonce, byte[] ciphertextAndTag) {
        GcmBlob {
            if (nonce == null || nonce.length != NONCE_BYTES
                    || ciphertextAndTag == null
                    || ciphertextAndTag.length < TAG_BITS / 8) {
                throw new IllegalArgumentException(
                    "Invalid GCM blob");
            }
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    record WrappedDek(String kekId, GcmBlob blob) {}

    record Envelope(
            String tenantId,
            String objectId,
            GcmBlob dataBlob,
            WrappedDek wrappedDek,
            long revision) {}

    private static void require(boolean ok, String reason) {
        if (!ok) {
            throw new SecurityException(reason);
        }
    }

    private static SecretKey aes256() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    private static byte[] nonce() {
        byte[] result = new byte[NONCE_BYTES];
        RNG.nextBytes(result);
        return result;
    }

    // Length-prefixed UTF-8 prevents ambiguous concatenation.
    private static byte[] aad(
            String domain, String tenant,
            String object, String context) throws Exception {

        ByteArrayOutputStream buffer =
            new ByteArrayOutputStream();
        try (DataOutputStream out =
                new DataOutputStream(buffer)) {
            for (String value : new String[] {
                    domain, tenant, object, context }) {
                byte[] bytes =
                    value.getBytes(StandardCharsets.UTF_8);
                out.writeInt(bytes.length);
                out.write(bytes);
            }
        }
        return buffer.toByteArray();
    }

    private static GcmBlob encryptAead(
            SecretKey key, byte[] plaintext,
            byte[] associatedData) throws Exception {
        byte[] iv = nonce();
        Cipher cipher =
            Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(associatedData);
        return new GcmBlob(iv, cipher.doFinal(plaintext));
    }

    private static byte[] decryptAead(
            SecretKey key, GcmBlob blob,
            byte[] associatedData) throws Exception {
        Cipher cipher =
            Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, blob.nonce()));
        cipher.updateAAD(associatedData);
        return cipher.doFinal(blob.ciphertextAndTag());
    }

    private static WrappedDek wrap(
            byte[] rawDek, SecretKey kek, String kekId,
            String tenant, String object) throws Exception {
        require(rawDek != null
                && rawDek.length == DEK_BYTES,
            "Unexpected DEK size");

        GcmBlob blob = encryptAead(
            kek, rawDek,
            aad("wrap-dek-v1", tenant, object, kekId));
        return new WrappedDek(kekId, blob);
    }

    private static byte[] unwrap(
            WrappedDek wrapped, SecretKey kek,
            String approvedKekId,
            String tenant, String object) throws Exception {
        require(wrapped != null
                && approvedKekId.equals(wrapped.kekId()),
            "Unapproved wrapping key reference");

        byte[] raw = decryptAead(kek, wrapped.blob(),
            aad("wrap-dek-v1", tenant, object, approvedKekId));
        if (raw.length != DEK_BYTES) {
            Arrays.fill(raw, (byte) 0);
            throw new SecurityException("Invalid DEK length");
        }
        return raw;
    }

    private static void checkContext(
            Envelope envelope, String tenant, String object) {
        require(envelope != null
                && tenant.equals(envelope.tenantId())
                && object.equals(envelope.objectId()),
            "Wrong trusted tenant/object context");
    }

    static Envelope encryptData(
            byte[] plaintext, SecretKey dek,
            SecretKey kek, String kekId,
            String tenant, String object) throws Exception {

        // Business authorization must happen before this call.
        GcmBlob data = encryptAead(dek, plaintext,
            aad("billing-data-v1", tenant, object, "AES-256-GCM"));
        byte[] rawDek = dek.getEncoded(); // Demo-only.
        require(rawDek != null, "DEK not exportable in demo");
        try {
            WrappedDek wrapped = wrap(
                rawDek, kek, kekId, tenant, object);
            return new Envelope(
                tenant, object, data, wrapped, 1L);
        } finally {
            Arrays.fill(rawDek, (byte) 0); // Best effort.
        }
    }

    static Envelope rewrap(
            Envelope old, SecretKey oldKek, String oldId,
            SecretKey newKek, String newId,
            String trustedTenant, String trustedObject)
            throws Exception {

        checkContext(old, trustedTenant, trustedObject);
        require(!oldId.equals(newId),
            "New KEK reference must differ");

        byte[] rawDek = unwrap(
            old.wrappedDek(), oldKek, oldId,
            trustedTenant, trustedObject);
        try {
            WrappedDek newWrapped = wrap(
                rawDek, newKek, newId,
                trustedTenant, trustedObject);

            // No data decrypt. Same data nonce/tag/ciphertext.
            // Storage must atomically update wrapped blob + ref.
            return new Envelope(
                old.tenantId(), old.objectId(),
                old.dataBlob(), newWrapped,
                old.revision() + 1);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] decryptData(
            Envelope envelope, SecretKey kek,
            String expectedKekId,
            String trustedTenant, String trustedObject)
            throws Exception {

        checkContext(envelope, trustedTenant, trustedObject);
        byte[] rawDek = unwrap(
            envelope.wrappedDek(), kek, expectedKekId,
            trustedTenant, trustedObject);
        try {
            SecretKey dataKey = new SecretKeySpec(rawDek, "AES");
            return decryptAead(dataKey, envelope.dataBlob(),
                aad("billing-data-v1", trustedTenant,
                    trustedObject, "AES-256-GCM"));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey dek = aes256();
        SecretKey kekV1 = aes256();
        SecretKey kekV2 = aes256();

        String tenant = "tenant-A";
        String object = "invoice-154";
        byte[] plaintext = "non-sensitive-demo-data"
            .getBytes(StandardCharsets.UTF_8);

        Envelope before = encryptData(
            plaintext, dek, kekV1, "billing-kek-v1",
            tenant, object);

        byte[] firstRead = decryptData(
            before, kekV1, "billing-kek-v1", tenant, object);
        require(MessageDigest.isEqual(plaintext, firstRead),
            "Initial Decrypt mismatch");

        Envelope after = rewrap(
            before, kekV1, "billing-kek-v1",
            kekV2, "billing-kek-v2", tenant, object);

        require(Arrays.equals(
                before.dataBlob().ciphertextAndTag(),
                after.dataBlob().ciphertextAndTag()),
            "Data ciphertext unexpectedly changed");
        require(Arrays.equals(
                before.dataBlob().nonce(),
                after.dataBlob().nonce()),
            "Data nonce unexpectedly changed");

        byte[] secondRead = decryptData(
            after, kekV2, "billing-kek-v2", tenant, object);
        require(MessageDigest.isEqual(plaintext, secondRead),
            "Data Decrypt after rewrap mismatch");
        require(after.revision() == before.revision() + 1,
            "Revision was not incremented");

        System.out.println("Old KEK Decrypt: PASS");
        System.out.println("New KEK Decrypt: PASS");
        System.out.println("Data ciphertext unchanged: PASS");

        try {
            decryptData(after, kekV2, "billing-kek-v2",
                "tenant-B", object);
            throw new AssertionError("Cross-tenant access");
        } catch (SecurityException expected) {
            System.out.println("Wrong tenant: REJECTED");
        }

        GcmBlob originalWrap = after.wrappedDek().blob();
        byte[] modifiedBytes = originalWrap.ciphertextAndTag();
        modifiedBytes[modifiedBytes.length - 1] ^= 1;
        Envelope tampered = new Envelope(
            after.tenantId(), after.objectId(),
            after.dataBlob(),
            new WrappedDek("billing-kek-v2", new GcmBlob(
                originalWrap.nonce(), modifiedBytes)),
            after.revision());

        try {
            decryptData(tampered, kekV2, "billing-kek-v2",
                tenant, object);
            throw new AssertionError("Tampered wrapped DEK");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampered wrap tag: REJECTED");
        }

        // Never log raw DEK/KEK or production plaintext.
    }
}
~~~

Expected output:

~~~text
Old KEK Decrypt: PASS
New KEK Decrypt: PASS
Data ciphertext unchanged: PASS
Wrong tenant: REJECTED
Tampered wrap tag: REJECTED
~~~

### 14.3. What Does the Example Get Right?

- **DEK and KEK serve separate purposes** and never reuse identical raw bytes.
- **Rewrap preserves the same DEK**, avoiding data ciphertext decryption during migration.
- **A fresh wrap nonce** is allocated for every key material wrap under a GCM KEK.
- **Data AAD stays invariant**, separate from **wrap AAD** carrying the new KEK reference.
- **Envelope revision** increments post-rewrap without resetting DEK usage history.
- **Negative tests** verify wrong tenants and tampered wrap tags fail.
- **No secrets logged**; app-held raw DEK byte arrays are best-effort zeroed.

### 14.4. Limitations of the Example

**This program is not a production encryption library or KMS SDK.**

1. Raw KEKs sit inside the JVM. Sensitive production setups should use native KMS/HSM operations keeping KEKs non-exportable.
2. `getEncoded`, `SecretKeySpec`, and providers may keep **DEK copies on heap/native memory**; `Arrays.fill` cannot guarantee total erasure.
3. 96-bit random GCM wrapping nonces illustrate small counts only; they do not prove infinite collision safety at scale.
4. Omits **IAM, provider key states, active cryptoperiods, key inventories, and KMS encryption contexts**.
5. Omits **real DB transactions/CAS** to commit wrapping metadata atomically.
6. Omits **replay/rollback ledgers**, serialized envelope caps, and rate limits.
7. Does not model **distributed cache invalidation, offline backups, or streaming data**.
8. Proves neither RNG entropy sources nor approved provider certifications.
9. Omits **DEK rotation/re-encryption** when a raw DEK leaks.
10. Business authorization before crypto is **assumed** via `trustedTenant`/object; AAD never replaces business permissions.

## 15. Acceptance Gates and Post-Rewrap Evidence

A migration job reporting "100% success" is insufficient if it only tallies HTTP 200s.

| Gate | Requirement | Evidence |
| --- | --- | --- |
| **Source** | Exact KEK-v1 and old wrapping context | Trusted inventory/key IDs |
| **Destination** | KEK-v2 matches algorithm, state, usage | Provider key attributes and approvals |
| **Cryptography** | Same DEK material unwraps under v2 | Native provider evidence / functional test |
| **Data invariance** | Data ciphertext and nonce/tag untouched | Authorized metadata checks |
| **Tenant/purpose binding** | Context matches exact resource/tenant | Business authz + AAD/KMS context review |
| **Atomicity** | Key ref/context/blob/version update in one transaction | DB CAS / commit audits |
| **Coverage** | Zero in-scope records or archives skipped | Checkpoints and failed-record inventory |
| **Recovery** | Backups v1/v2 restore per policy | Restore test results |
| **Lifecycle** | Old/new KEK grants and cryptoperiods accurate | IAM snapshot + owner review |
| **Audit** | Evidence captures principal, timestamp, source/target IDs | Protected event refs |

### 15.1. Conclusions You Must NOT Draw

- Unchanged data ciphertext does **not** prove the old KEK never leaked.
- A decryptable ciphertext does **not** prove the caller is authorized.
- A KMS `Enabled` v2 key does **not** mean grants or cryptoperiods were reviewed.
- 100% migration of the primary DB does **not** mean backups/offline assets are safe.
- A key working today does **not** guarantee imported material persists past expiry.
- Matching backup hashes do **not** prove key material needed to unwrap still exists.

## 16. AEAD Prevents Tampering but Not Rollback

Suppose an attacker captures envelope revision 41 using KEK-v1 before rewrap creates revision 42 under KEK-v2. If the attacker alters storage and restores revision 41, **the old authentication tag still verifies**.

To defend freshness when your threat model demands it:

- Maintain trusted object revision/sequence ledgers outside attacker rollback reach.
- Drive key selection/allowlists from migration state rather than trying every KEK on tag errors.
- Disable old Wraps and constrain old Unwraps on production paths.
- Integrity-protect audit trails and key-policy revision logs.
- Distinguish **approved historical backup restores** from **stale replays in live APIs**.
- Use external state witnesses or vetted anti-rollback protections where higher assurance is needed.

**Rewrap alone does not stop replays or rollbacks.**

## 17. Threat Model: What Re-wrapping Solves vs. Does Not Solve

| Scenario | How rewrap helps | Limits and follow-up actions |
| --- | --- | --- |
| **KEK hits rotation schedule, no leak** | Shifts DEK protection to new KEK; data ciphertext unchanged | Check backups, old key state, IAM, restores |
| **Raw DEK leaked** | Does not restore confidentiality | **New DEK + re-encrypt data** and assess exfiltration |
| **Raw KEK-v1 leaked with old wrapped DEKs** | Protects current DB copies under KEK-v2 going forward | Attackers can still open **old copies**; consider replacing DEKs/data per risk |
| **KMS Unwrap API abused** | Reduces future exposure on old KEK via IAM/rotation | Audit which DEKs/plaintexts were unwrapped; tighten grants |
| **Migration service compromised** | Native KMS rewrap cuts raw DEK exposure if API omits plaintext | Rewrap rights remain sensitive; enforce IAM/time bounds/audits |
| **DB ciphertexts copied, KEK stays secret** | Wrapped DEKs still shield data keys | Metadata may leak info; watch backups and future key compromises |
| **Wrong source key ID/context** | Nothing; must fail closed | Trusted key registry, context checks, zero fallback |
| **Data GCM nonce reuse** | Nothing | DEK replacement, re-encryption, incident review |
| **Valid old envelope replayed** | Does not stop rollback | External revision/anti-rollback controls and old-path bounds |
| **KMS unavailable mid-migration** | Does not create availability | Checkpointed resume, backoff, safe degraded mode |
| **Old KEK deleted prematurely** | New blobs remain readable | Old backups fail Unwrap; test restore before deletion |
| **Alias moved unexpectedly mid-job** | Nothing; risks wrong-key migration | Pin immutable key versions, approvals, CAS |
| **Tenant B receives Tenant A's wrapped DEK** | AAD/context flags context mismatch | Enforce resource-level business authz/IAM |
| **Non-exportable source HSM key** | Provider-native HSM rewrap may support if mechanism matches | Never break non-extractability solely for migration convenience |
| **Old password guessed from backup** | New password KEK shields newly saved copies | Copied old backups remain decryptable; cannot recall stolen copies |

### 17.1. Old Wrapped Blobs Are Sensitive Artifacts

A wrapped DEK is not a raw key, yet an older blob **remains valuable to anyone holding the old KEK**. Therefore:

- Avoid echoing blobs into logs, tickets, or unnecessary exports.
- Protect key ID/version and tenant-mapping metadata.
- Track how long older snapshots persist.
- When suspecting a KEK leak, determine if attackers also captured **old wrapped DEKs and ciphertexts**.
- Never claim rewrapping "revokes decryption across all historical copies."

### 17.2. Rewrap Is Not Always Risk-Cheaper Than Data Re-encryption

If data ciphertext was produced using a **weak DEK, bad nonce, deprecated cipher, or exposed key**, rewrap swaps only the outer wrapper. Switching to a stronger KEK **adds zero entropy to the DEK** and fixes no flaw in data-layer encryption.

**Choose rewrap versus re-encryption from your threat model**, not compute cost alone.

## 18. Scenario A: KEK-v1 Expires Across 12 Million Records

### Context

`BillingService` stores millions of invoices, each using its own DEK wrapped under a shared KEK-v1. KEK-v1 reaches its **new-Wrap** expiration with no signs of material compromise.

### Proper Process

1. Generate **KEK-v2** inside KMS/HSM matching approved profiles.
2. Verify key state, owner/custodian, IAM, and capacity.
3. Cut over new DEK wrapping to KEK-v2.
4. Batch-rewrap legacy DEKs with checkpoints, preferring native KMS APIs.
5. Atomically update each record's **wrappedDEK + KEK reference/context + revision**.
6. Leave data ciphertexts, nonces, and tags unchanged.
7. Reconcile residual old blobs, failures, and offline snapshots.
8. Test restoring old and new backups; retire KEK-v1 only after dependency review.

### Common Mistakes

- Touching bulk data plaintext unnecessarily when DEKs need no replacement.
- Changing only the header's key ID without cryptographic rewrapping.
- Reporting 12 million API calls as 100% migrated while records hit CAS conflicts.
- Deleting KEK-v1 before backups rewrapped or old-restore retention ended.

**Takeaway:** Rewrapping saves immense data-plane I/O, yet **metadata integrity, IAM, and backup dependencies** remain mandatory.

## 19. Scenario B: KEK-v1 Leaks Alongside Encrypted Data Snapshots

### Context

An attacker extracts raw KEK-v1 via an unauthorized export alongside storage snapshots containing **wrapped DEK-v1 + data ciphertext**. Ops generates KEK-v2 and rewraps every DEK in the primary database.

### What Is vs. Is Not Protected

- **New wrapped DEKs** in the primary DB enjoy KEK-v2 protection as long as KEK-v2 remains secret.
- Holding **old KEK-v1 + old wrapped DEKs**, the attacker can still unwrap matching DEKs from the stolen snapshot.
- If the attacker already obtained raw DEKs or plaintexts, no key rotation makes them "forget."
- Changing the KEK never changes DEK bytes, so copied data ciphertexts remain decryptable with those DEKs.

### Response

1. Contain the source of KEK compromise and related credentials/grants.
2. Inventory old wrapped blobs, data copies, DEK scopes, and exposed records.
3. Decide whether to **replace DEKs and re-encrypt** live data and retained backups.
4. Inspect KMS Decrypt/Unwrap audit logs and role activity.
5. Plan key retirement/destruction balancing backup recovery obligations.
6. Execute breach notifications and impact mitigation per regulations and business risk.

**Never declare "compromise remediated" simply from 100% rewrap completion.**

## 20. Scenario C: Two Migration Workers Overwrite Metadata

### Context

Workers A and B simultaneously read record revision 18 under KEK-v1. Both call KMS rewrap and obtain `wrappedDEK-v2`. Worker A writes v2 successfully. Slower worker B writes from its stale snapshot and overwrites a newer business update on that record.

### Why Is This Dangerous?

- If updates rewrite full rows, worker B can overwrite new ciphertext with **old data ciphertext**.
- Desynchronized `keyRef`/context vs. wrapped blob leaves the record **undecryptable**.
- Retrying worker B with old blobs after another schema migration can **downgrade** records.
- Reusing the same wrap nonce during AES-GCM retries risks violating nonce uniqueness under that KEK.

### Remediation

- Separate wrapping columns from data columns or use predicated transactions.
- Enforce **envelope_revision + expected source KEK** inside CAS.
- Losing workers must reload state rather than overwriting blindly.
- Mark tasks complete only after commit succeeds.
- Audit correlation IDs, per-record states, and retry reasons.
- Route unresolved conflicts to a reconciliation queue.

**Valid wrapped ciphertext is useless if storage commits break consistency.**

## 21. Scenario D: KEK-v1 Is Destroyed While 5-Year Backups Still Need It

### Context

After cutting over to KEK-v2, dashboards read zero `wrapped-DEK-v1` records in the primary DB. An administrator destroys KEK-v1. Six months later, DR recovery encounters an offline snapshot holding wrapped DEKs under KEK-v1, with zero key recovery path remaining.

### Consequences

- Data ciphertexts in the snapshot still pass storage checksums.
- AES-GCM itself remains unbroken.
- Yet **plaintext DEKs cannot be recovered** because KEK-v1 can no longer unwrap them.
- The backup becomes unusable, causing severe data loss.

### Prevention

1. Dependency inventories covering **data stores, archives, replicas, and backups**.
2. Real restore drills validating **wrapped DEK + KEK version + context + data nonce/tag/AAD**.
3. Owner/custodian approvals before destruction plus pending-deletion alerts.
4. Keep legacy KEKs under strict controls while retention requires them.
5. If policy demands deleting an old key, migrate/rewrap dependent backups first.
6. Retain audit evidence proving zero remaining dependencies.

**Key retirement and destruction cannot be decided by clicking a button based on a single DB dashboard.**

## 22. Scenario E: Rotating a User's DEK-Protecting Password

### Context

An application encrypts client-side data under a DEK wrapped with a KEK derived from the user's password using **Argon2id** (or an approved KDF). The user changes passwords.

### Proper Rewrap Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client application
    participant S as Encrypted storage
    U->>C: Authorized password change
    C->>S: Read old wrapped DEK + KDF params + ciphertext
    S-->>C: Envelope
    C->>C: Derive old KEK and authenticated Unwrap DEK
    C->>C: New random salt + approved KDF params -> new KEK
    C->>C: Authenticated Wrap SAME DEK under new KEK
    C->>S: Atomic update wrapped DEK + salt + KDF params + version
    C-->>U: Password wrapping updated
    Note over C,S: Data ciphertext can remain unchanged
~~~

Conditions:

- Preserve complete KDF salts, cost parameters, versions, encryption contexts, and wrap nonces/tags across old/new envelopes.
- Never treat a raw password or `SHA-256(password)` directly as a KEK.
- Separate **login authentication credentials** from **data-wrapping keys**; never use login hashes/verifiers as DEKs.
- If an attacker captured old envelopes and knew the old password, current rewrap **cannot revoke that old copy**.
- If an old password is lost in a zero-knowledge system without recovery keys, the DEK cannot unlock; warn users clearly beforehand.
- Session auth and password-change authorization operate independently of the unwrap primitive.

## 23. Anti-Patterns in Re-wrapping

| Anti-pattern | Harm | Right approach |
| --- | --- | --- |
| **Editing only `kekId` in header** | Wrapped DEK still relies on old KEK | Authenticated Unwrap/Wrap or native key-blob ReEncrypt |
| **Confusing KMS ReEncrypt with data re-encrypt** | Neither raw DEK nor data ciphertext rotates | Check API payloads and semantics |
| **Rewrapping a leaked DEK and calling it safe** | Attacker still knows raw DEK | Mint new DEK, re-encrypt per incident review |
| **Resetting DEK usage count after KEK rotation** | Key/nonce history did not change | Track per-DEK material version counters |
| **Data AAD embedding a mutable KEK ID** | Data GCM tag fails despite unchanged ciphertext | Separate immutable data AAD from wrap metadata |
| **Dropping v1 wrapping context** | Legacy DEKs fail to Unwrap | Version wrapping contexts and metadata |
| **Trusting aliases over key material refs** | TOCTOU and wrong-key migrations | Immutable source/destination key versions |
| **Brute-forcing all KEKs on Unwrap errors** | Cross-tenant/key confusion | Trusted registry, allowlists, state enforcement |
| **Logging raw DEKs to compare equivalence** | Heightened key compromise risk | Functional/provider proof without exposing secrets |
| **Client-unwrapping on poorly hardened hosts** | Exposes plaintext DEKs mid-migration | Use native KMS/HSM rewrap where supported |
| **Skipping IAM review because KEK is non-exportable** | Attackers invoke Unwrap/Decrypt APIs | Enforce least-privilege grants and reviews |
| **Reusing wrap nonces on AES-GCM retries** | Breaks AEAD under KEK | Allocate unique nonce per Encrypt |
| **Non-atomic blob and keyRef updates** | Unreadable data or mismatched metadata | Single transaction / CAS |
| **Blind retries overwriting rows** | Lost updates / downgrades | Idempotency and revision predicates |
| **Equating 100% primary DB migration with full coverage** | Misses offline backups | Dependency scans + restore tests |
| **Deleting old KEK immediately post-cutover** | Legacy records/backups unrecoverable | Controlled retirement/destruction gates |
| **Stale workers still wrapping with KEK-v1** | Legacy population keeps expanding | Active-version admission enforcement |
| **Permanent dual-wrapping** | Extends old-KEK dependency and risk | Enforced expiry and cleanup milestones |
| **Ignoring KMS imported material expiry** | Imported keys vanish when needed for restores | Expiry monitoring and recovery plans |
| **Rewrapping to delete one object under shared KEK** | Collateral impact across co-tenants/objects | Per-object DEKs / crypto-erasure policy |
| **Treating valid tags as anti-rollback** | Replaying older valid envelopes succeeds | Revision/anti-rollback ledgers |
| **Unbounded migration worker privileges** | Single credential theft leaks vast DEK sets | Scoped/time-bound grants and audits |
| **Treating any output success as proof** | Missing provenance and trust evidence | Provider audits + approvals + readback checks |

## 24. Secure Re-wrapping Implementation Checklist

### Defining Goals and Scope

1. Clearly distinguish KEK rotation, DEK re-encryption, and DEK compromise?
2. Explicitly verify the **DEK material** stays unchanged across rewrap?
3. Source/destination keys resolve via immutable key ID/version?
4. Approved algorithm/wrapping profile, cryptoperiod, and purpose confirmed?
5. Confirmed whether data ciphertext/nonce/tag/AAD stay untouched?
6. Verified data AAD does not bind mutable KEK references?
7. Old/new wrapping contexts/AAD cleanly versioned?
8. Complete inventory across wrapped DEKs, records, tenants, and backups?
9. Decided between native KMS/HSM rewrap vs. client-mediated path?
10. Assessed everywhere raw DEK appears and minimized secret residency?

### Cryptography and Access Control

11. Authenticated Unwrap must PASS prior to wrapping under new KEK?
12. Bad tags/OAEP/key blobs fail closed without weak fallbacks?
13. If wrapping with AES-GCM, fresh wrap nonces allocated per profile?
14. KEK Wrap invocations counted and capped per policy?
15. Raw KEKs never encrypt bulk data outside key-wrapping purpose?
16. DEK/KEK material kept independent with unmixed usage counters?
17. Raw KEKs/DEKs never exported solely for tests when prohibited by policy?
18. KMS encryption contexts built strictly from trusted resources?
19. Tenant/business authorization checked prior to crypto operations?
20. Least-privilege IAM scoping exact key IDs, actions, services, and regions?
21. Migration grants time-bounded with independent approval?
22. Separation of duties across `CreateGrant/ChangePolicy/Destroy`?
23. KMS/HSM key states, origins, and non-exportability reviewed?
24. Verified KMS `ReEncrypt` converts key blobs rather than raw data?

### Migration and Consistency

25. New-write cutover to KEK-v2 enforced?
26. Stale offline writers/queues emitting v1 detected and handled?
27. Wrapped blob + KEK ref/context + revision committed atomically?
28. Optimistic CAS prevents concurrent migration lost updates?
29. Idempotent retries never blindly overwrite newer records?
30. AES-GCM wrap retries never recycle previously used nonces?
31. Checkpoints and reconciliation queues handle failed/conflicted items?
32. **Residual old-KEK population** tracked across full scope?
33. Dual-wrapped DEK phases include firm cleanup schedules and expiries?
34. Anti-rollback/version controls enforced if threat model demands?
35. Verified rewrap kept data ciphertext/nonce/tag invariant?
36. Tested authorized Unwrap/Decrypt of test data under KEK-v2?
37. Quotas, rates, latency, costs, and outage backoffs handled?

### Lifecycle, Recovery, and Incidents

38. Separated active Wrap cryptoperiod from legacy Unwrap period?
39. Retained KEK-v1 for backup/restore per policy while required?
40. Backup dependency index complete, including cold archives?
41. Restore drills verify DEK Unwrap and data AEAD tags?
42. Tracked imported-material expiries and provider deletion waits?
43. Blocked destroying old KEKs until owner/custodian/security sign-off?
44. Ready with DEK replacement/re-encrypt plan if raw DEK leaks?
45. Ready to scope attacker-copied old blobs if raw KEK leaks?
46. Ready to investigate unwrapped DEKs/plaintexts if IAM is abused?
47. Audited events across source KMS, destination KMS, and migration service?
48. Confirmed zero raw DEKs/KEKs, passwords, or plaintext in evidence logs?
49. Monitoring anomalous post-cutover Unwrap/Decrypt patterns?
50. Captured post-migration sign-off and accidental-deletion recovery runbooks?

## 25. Self-Check Questions

**Question 1.** How does re-wrapping differ from data re-encryption?

**Answer:** Rewrap changes only the protection layer around the **same DEK** using a new KEK, preserving data ciphertext/nonce/tag. Data re-encryption mints a new DEK or profile to create fresh data ciphertext.

**Question 2.** During KEK-v1 → v2 rewrap, must data plaintext be decrypted?

**Answer:** No, if rewrap handles only encrypted DEKs and data format/AAD does not depend on the KEK version. Native KMS APIs can transform key blobs strictly inside provider boundaries.

**Question 3.** Does a successful rewrap give the DEK a fresh AES-GCM nonce budget?

**Answer:** No. Raw DEK bytes and cryptographic history stay unchanged. Fresh encryption budgets require generating a **new DEK** and re-encrypting data where appropriate.

**Question 4.** Why must `kekRef` and wrapped DEK update atomically?

**Answer:** If metadata claims KEK-v2 while the blob remains wrapped under v1, Unwrap fails and data becomes unreadable. Atomic transactions/CAS and version predicates prevent mismatch.

**Question 5.** Does a KMS API named `ReEncrypt` always re-encrypt data ciphertext?

**Answer:** No. Many APIs only rewrap **encrypted data key blobs** between KMS keys. Verify the provider contract and exact payloads.

**Question 6.** If raw KEK-v1 and old wrapped DEKs were copied together, does rewrapping the main DB solve everything?

**Answer:** No. Attackers can unwrap the copied blobs. Assess DEK/data impact, generate fresh DEKs and re-encrypt as needed; key rotation cannot recall stolen data.

**Question 7.** If a raw DEK leaked, is rewrapping under a stronger KEK enough?

**Answer:** No. That identical DEK still decrypts older ciphertexts. Execute **new DEK + re-encrypt** alongside incident containment.

**Question 8.** If data AAD embeds KEK version, can data ciphertext always stay intact during KEK rotation?

**Answer:** No. If the KEK version authenticated by the data tag must change, the existing data tag breaks. Separate **immutable data AAD** from **mutable wrapping metadata**, or design an explicit format migration.

**Question 9.** Why never try all KEKs when Unwrap fails?

**Answer:** It blurs key/tenant mappings and opens cross-tenant confusion, downgrades, or oracle vectors. Rely on **trusted registries, allowlists, and key states**; fail closed on bad tags.

**Question 10.** Does making KEK-v2 non-exportable stop principals holding Unwrap grants from obtaining the DEK?

**Answer:** Not by default. Providers may return plaintext DEKs through authorized APIs. Enforce least-privilege IAM, business authorization, and auditing.

**Question 11.** A migration worker produces `wrappedDEK-v2` cleanly, then hits a CAS conflict. Should it force an overwrite?

**Answer:** No. Reload the record, inspect source revisions and key states, and retry idempotently—allocating a fresh nonce if wrapping again under AES-GCM.

**Question 12.** Does rewrap inherently block replaying a valid older envelope?

**Answer:** No. Older tags remain cryptographically valid at older revisions. Implement **anti-rollback state/ledgers and key-policy bounds** when required by your threat model.

**Question 13.** Even at 100% KEK-v2 in the primary DB, why not destroy KEK-v1 right away?

**Answer:** Backups, offline snapshots, or lagging writers may still hold `wrappedDEK-v1`. Run dependency reviews, restore tests, and secure owner approval first.

**Question 14.** Must active Wrap and legacy Unwrap cryptoperiods end on the exact same date?

**Answer:** No. An old KEK can stop protecting new keys while still unwrapping old records under policy. Control those rights separately via IAM/state.

**Question 15.** With a password-wrapped DEK, can changing passwords leave data ciphertext unchanged?

**Answer:** Yes. Unwrap the DEK with the old password-derived KEK, derive a new KEK using a fresh salt and KDF, and wrap the identical DEK. Copied old backups remain unlockable with the old password, however.

**Question 16.** Does seeing a KMS key as `Enabled` prove migration compliance?

**Answer:** No. Check cryptoperiods, grants, source/target bindings, data/backup coverage, evidence, and recovery readiness.

**Question 17.** When KEK-v1 is compromised, is dual-wrapping old/new always beneficial?

**Answer:** No. Keeping old blobs extends exposure if attackers hold KEK-v1. Weigh compromise scope against recovery obligations.

**Question 18.** Why must rewrapping many DEKs under an AES-GCM KEK manage nonces carefully?

**Answer:** Each Wrap is an AEAD Encrypt sharing that KEK; nonce reuse compromises confidentiality/integrity. Obey GCM invocation caps and unique-IV provisioning.

**Question 19.** Does verifying checksums on backup ciphertexts prove restorability?

**Answer:** No. You also need KEK material/versions, wrapped DEKs, contexts, data nonces/tags/AAD, and Unwrap privileges; run real Decrypt tests within scope.

**Question 20.** When is a production rewrap project truly done?

**Answer:** When **old/new key material refs align, wrapped blobs verify, atomic migrations pass checks, data ciphertext stayed policy-compliant, all dependencies and backup restores pass, IAM/audits check out, and old-key lifecycle has owner approval**.

## 26. Summary

**Re-wrapping changes a DEK's protection wrapper without needing to rotate the DEK or re-encrypt bulk data.** It fits scheduled KEK cryptoperiod rotations, wrapping profile upgrades, password changes wrapping a DEK, or custody transitions where APIs/providers support it.

Its core value lies in **slashing data-plane I/O and plaintext exposure** while decoupling key management from bulk encryption. Yet soundness holds only when **identical DEKs, authenticated wrapping, accurate nonces/contexts/AAD, trusted key IDs/versions, atomic metadata commits, least-privilege IAM, and backup/restore dependencies** are strictly maintained.

In Java, dual-layer AES-GCM and rewrapping are straightforward to prototype inside one JVM to grasp primitives, whereas production should prefer **KMS/HSM-native rewrap** where available, keeping raw KEKs inside security boundaries with full operational evidence. If a **DEK or old KEK alongside wrapped data leaked**, evaluate data re-encryption and incident response—rewrapping alone cannot claw back copied secrets.

**Successful re-wrapping is more than producing a new wrapped DEK: it is a verifiable, recoverable key-lifecycle transition that neither loses data nor hides ongoing old-key risks.**
