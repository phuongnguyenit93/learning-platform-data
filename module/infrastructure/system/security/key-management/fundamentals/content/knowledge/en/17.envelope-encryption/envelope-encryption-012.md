# Envelope Integrity — Guaranteeing Integrity in Envelope Encryption

In the **Envelope encryption** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **envelope integrity** is the set of assurances enabling the system to detect and reject **encrypted data, wrapped data keys, or the bindings between them being altered, swapped, or used in the wrong context**. When designing envelope encryption, merely asking "does the ciphertext hide the plaintext?" is not enough. You must also ask: *is the ciphertext still intact, does the unwrapped DEK belong to this object, was the tenant metadata swapped, was the record rolled back to a revoked version, and who is genuinely authorized to request decryption?*

A typical envelope contains **data ciphertext**, **wrapped DEK (Data Encryption Key)**, and **metadata** to select the right key, algorithm, version, tenant, object, and context. The **KEK (Key Encryption Key)** protects the DEK and usually resides inside **KMS/HSM**. Integrity must therefore be controlled **across multiple layers**: the data, the wrapped key material, cross-layer relationships, and trusted state external to the envelope.

**Core point:** **AEAD** (such as AES-GCM) detects tampering with ciphertext, tags, and bound **AAD**; **key wrapping** provides DEK integrity verification according to the scheme. However, **a valid old envelope can still pass AEAD verification if replayed/rolled back**, and a caller permitted to call KMS is not automatically authorized to read business data. No "magic tag" replaces **trusted registries, IAM, authorization, anti-rollback, auditing, and key lifecycle management**.

This lesson connects envelope integrity with **symmetric/asymmetric cryptography, digital signatures, KMS/HSM, access control, auditing, and the key lifecycle from generation, provisioning, storage, usage, rotation, to revocation and destruction**, matching the module's scope.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **confidentiality**, **integrity**, **authenticity**, **freshness**, and **authorization** in an envelope model.
- Identify components needing protection: **payload ciphertext/tag**, **wrapped DEK/tag**, **nonce**, **algorithm/schema**, **key ID**, **tenant/object/version**, and **key policy**.
- Explain how **AEAD/AAD**, **AES Key Wrap/KWP**, or **KMS encryption context** support integrity, along with each mechanism's limits.
- Design separate **data AAD** and **wrap AAD** to enable **KEK rewrap without necessarily re-encrypting the payload**.
- Detect **key substitution, ciphertext swapping, metadata tampering, cross-tenant confusion, downgrades, and rollbacks**.
- Understand why both **KMS key policies** and **object-level authorization** are necessary even when ciphertext/tags are valid.
- Build a **Java 17** example using two-layer AES-GCM, testing ciphertext modification, metadata swapping, version checks, and rewrap.
- Design a plan for negative testing, monitoring, incident response, and protecting copies/backups before key destruction.

## 2. Recap of Envelope Encryption Architecture

Envelope encryption separates two purposes:

- **DEK**: the key used to encrypt/decrypt **content**.
- **KEK**: the key used to **protect the DEK** via key wrap, AEAD, or an equivalent key management API.

```mermaid
flowchart TD
    P["Plaintext"] --> A["AEAD Encrypt with DEK"]
    D["Securely generated DEK"] --> A
    D --> B["Wrap/Encrypt DEK"]
    K["KEK in KMS/HSM"] --> B
    A --> C["Data ciphertext + data nonce/tag"]
    B --> W["Wrapped DEK + wrap metadata/tag"]
    C --> E["Envelope record"]
    W --> E
    M["Tenant/object/version/key reference"] --> E
    E --> R["Authenticated reader"]
    R --> U["KMS unwrap + policy"]
    U --> V["AEAD decrypt + validate context"]
```

In a model using **AES-GCM for both layers**, we can write:

\[
(C_d,T_d) = \operatorname{GCM.Enc}(DEK,N_d,P,A_d)
\]

\[
(C_k,T_k) = \operatorname{GCM.Enc}(KEK,N_k,DEK,A_k)
\]

Where:

- \(P\): plaintext; \(C_d,T_d\): payload ciphertext and data tag.
- \(C_k,T_k\): DEK ciphertext and wrapping-layer tag.
- \(N_d\), \(N_k\): nonces belonging to **two distinct encryption operations**.
- \(A_d\): **data AAD**, usually bound to immutable payload identity and version.
- \(A_k\): **wrap AAD**, usually bound to DEK identity, owner, and the actual KEK.

This is **one implementation**, not the only definition. If using **AES-KW (RFC 3394)** or **AES-KWP (RFC 5649)**, the wrap layer checks integrity and formats keys differently from AES-GCM, without GCM nonce/tag parameters like the example above. With KMS `GenerateDataKey`, the provider may return a plaintext DEK for immediate processing alongside an encrypted DEK for storage.

**Note:** payload encryption must complete and authenticate properly **before the application trusts or outputs plaintext on the read path**. In streaming workflows, never emit unverified chunks while using a scheme that validates whole-message integrity only at the end.

## 3. What Integrity Is — and What It Is Not

### 3.1. Five Frequently Confused Properties

| Property | Question | Does the Envelope Guarantee It Automatically? |
| --- | --- | --- |
| **Confidentiality** | Can someone holding only the stored file read the plaintext? | Possible, when DEK/KEK are secure and the scheme is sound. |
| **Cryptographic integrity** | Is modification of ciphertext, AAD, or wrapped key detected? | Possible, via AEAD/tag or an integrity-checked wrapping scheme. |
| **Key-based authenticity** | Was the data created or accepted by a party **holding the right key**? | AEAD proves possession among secret-sharing parties, not an independent author identity. |
| **Freshness / anti-rollback** | Is this **the latest permitted version**? | **Not automatically**; requires an external trusted version/state source. |
| **Authorization** | Is the caller allowed to read that specific object and tenant? | **No**; requires IAM and business checks. |

Another property is **non-repudiation** (under its applicable model). **An AES-GCM tag is not a digital signature**: anyone holding the same DEK can produce a valid tag; a tag does not independently prove a specific signer created the document.

### 3.2. Integrity Must Be Defined Over the "Right Object"

Suppose a ciphertext was validly encrypted for invoice A. If an attacker leaves the ciphertext untouched and **copies the entire envelope A into invoice B's slot**, tag verification can still pass if the system trusts identity fields written inside the envelope.

Therefore, what needs protection is not merely *"these bytes were not modified"*, but rather:

> "These bytes belong to **the right tenant, the right object, the right version, the right key purpose**, requested by **an authorized caller**, and remain **valid under current state**."

That is **relationship integrity**, not merely field-by-field integrity.

## 4. Integrity Layers in an Envelope

A sound envelope typically has these layers:

| Layer | Target to Protect | Primary Mechanism | Limits to Remember |
| --- | --- | --- | --- |
| **L1 — Payload integrity** | Decrypted plaintext matches ciphertext/tag and data AAD. | AEAD such as AES-GCM. | Does not confirm the record is the latest or the caller is authorized. |
| **L2 — Wrapped-DEK integrity** | Recovered DEK is the key material protected under the right KEK. | AES-KW/KWP, AEAD, KMS wrapper. | Does not automatically prove the DEK belongs to the payload without binding. |
| **L3 — Context/binding integrity** | Tenant, object, `contentVersion`, `dataKeyId`, purpose, KEK ref. | AAD, authenticated metadata, trusted mapping. | Mutable fields or fields outside AAD still need other controls. |
| **L4 — State/freshness integrity** | Active version, revocation status, anti-rollback. | Trusted registry, monotonic revision, manifest/transaction. | Cannot be inferred from an isolated record's tag alone. |
| **L5 — Access/accountability** | Who can unwrap, view data, change policy, rotate, or delete. | IAM/KMS, business authz, audit. | Non-exportable keys can still be abused via APIs. |

### 4.1. Three Questions to Check on Decrypt

1. **Was the DEK opened properly?** Did the wrap layer verify cleanly with the right KEK, context, key version, and key purpose?
2. **Is the payload still authentic?** Did the data layer verify tag/AAD and match DEK, nonce, and ciphertext?
3. **Is returning data permitted?** Did the trusted registry confirm tenant/object/version, is the caller authorized, and is the record not revoked or rolled back?

All three must **PASS**. If question 1 or 2 fails, never "try decrypting with other keys" by trial-and-error outside policy. If question 3 fails, **never return plaintext**, even if cryptographic verification succeeded.

## 5. AES-GCM and Payload Integrity

**AES-GCM** is an **Authenticated Encryption with Associated Data (AEAD)** mode. Given key, nonce, plaintext, and AAD, it produces ciphertext and an authentication tag. On decryption, if any authenticated part changed, Java's `Cipher.doFinal` fails with the appropriate authentication error when the tag is invalid.

### 5.1. What Roles Do Ciphertext, Tag, and AAD Play?

```text
AEAD Encrypt:
  key       = DEK
  nonce     = N_data
  plaintext = business data bytes
  AAD       = canonical tenantId/objectId/version/dataKeyId
  result    = ciphertext + authenticationTag

AEAD Decrypt:
  reuse matching key, nonce, ciphertext/tag, and AAD
  -> accept plaintext only if authentication PASSES
```

- **Ciphertext** carries the encrypted content.
- **Tag** detects alterations to ciphertext/AAD under the cryptographic model while the secret remains secure.
- **AAD** is **authenticated but not encrypted**. Tenant/object IDs in AAD may remain visible in metadata.
- **Nonce** is typically not secret, yet **must never repeat under the same key in AES-GCM**. A wrong nonce usually fails tag verification; repeating a nonce during encryption can break guarantees much more severely.
- **Key** must be the right DEK from a proper entropy source/algorithm.

### 5.2. Never Treat an Authentication Tag as an Arbitrary Checksum

An unkeyed checksum or hash detects **accidental storage corruption**, whereas an attacker modifying both ciphertext and checksum can bypass it. An **AEAD tag** is tied to a **secret key**, providing different protection guarantees.

On the other hand, **an AES-GCM tag does not replace a digital signature**. Anyone holding the DEK or able to invoke matching encryption can create new ciphertexts/tags; it gives no independent proof of a single author.

### 5.3. Why Is the Nonce an Integrity Requirement?

When GCM reuses **the same nonce with the same DEK** across multiple messages, both confidentiality and authentication guarantees can break down. **A nonce violation cannot be cured by increasing tag length** or simply adding more AAD.

Hence, even in a lesson focused on integrity, the architecture still requires:

- A **per-DEK unique** nonce allocation policy across all writers/regions.
- Invocation caps, data-volume bounds, cryptoperiods, and key-rotation triggers.
- Never reusing counter state after a crash/restore or VM clone.
- When using random nonces, evaluating **collision probability and total message count**; never claiming "96 bits can never collide".
- For large files, using a chunking/streaming scheme designed so every chunk carries an authenticated nonce/sequence rather than emitting unauthenticated plaintext chunks.

## 6. Integrity of the Wrapped DEK

A wrapped DEK needs more than secrecy; the system must detect when **a wrapped key was altered or used in the wrong context**.

### 6.1. DEK Protection Mechanisms

| Mechanism | High-Level Operation | Integrity |
| --- | --- | --- |
| **AES Key Wrap (RFC 3394)** | Wraps key material using a dedicated wrapping algorithm. | Includes wrap-mechanism integrity check; not arbitrary AES-GCM tags/AAD. |
| **AES Key Wrap with Padding (RFC 5649)** | Wraps inputs whose lengths are not necessarily aligned to wrap blocks. | Includes structural/integrity verification per scheme. |
| **AES-GCM wrap** | Encrypts raw DEK with KEK via AEAD. | Authenticates ciphertext, tag, and wrap AAD; requires nonce uniqueness under KEK. |
| **KMS Encrypt/Decrypt** | Provider protects and recovers key material via API. | Depends on provider's algorithm, ciphertext format, and encryption context. |
| **KMS GenerateDataKey** | Provider returns a fresh DEK and encrypted DEK. | Requires matching API contract, key policy, and encryption context. |
| **RSA-OAEP / KEM-based wrapping** | Protects a secret for a recipient public key. | Integrity/decapsulation per scheme; **does not authenticate sender identity by itself**. |

**Never use AES-ECB to encrypt a DEK** merely because a DEK happens to fit an exact multiple of AES blocks. Use an approved key-wrap/AEAD scheme with proper protection guarantees.

### 6.2. A Valid Wrapped DEK Can Still Belong to the Wrong Payload

Suppose there are two records:

```text
Record A:
  dataCiphertext_A, dataAAD_A, wrappedDEK_A

Record B:
  dataCiphertext_B, dataAAD_B, wrappedDEK_B
```

An attacker replaces `wrappedDEK_A` with `wrappedDEK_B`:

- If the DEKs differ, **payload AEAD** generally fails under the wrong DEK.
- However, do not rely entirely on "keys happen to differ" to stop swapping.
- If a DEK is shared across objects/tenants or some metadata is unbound, **loose binding** opens context/authorization flaws.
- If both B's ciphertext and B's wrapped DEK are copied into A's slot, B's internal tag checks can PASS — making **trusted object identity and anti-rollback** critical.

Therefore, bind **data AAD** to stable payload identity and **wrap AAD** to DEK/record identity, then verify both against **trusted sources** on read.

### 6.3. Wrap Nonces Differ from Payload Nonces

If both data encryption and DEK wrapping use AES-GCM:

```text
dataNonce:
  belongs to payload encryption under the DEK
wrapNonce:
  belongs to DEK encryption under the KEK

Requirements:
  uniqueness of dataNonce per DEK
  uniqueness of wrapNonce per KEK
```

One KEK can wrap **millions of DEKs**, so wrap-layer nonce allocation and usage budgets must be designed separately. When the provider supports **AES-KW/KWP** or KMS-managed wrapping, consider the advantages of key-material-specific schemes instead of forcing self-managed AES-GCM nonces everywhere.

## 7. Protecting Metadata: Which Fields Must Be Bound?

A sample envelope record used in this lesson:

```json
{
  "schemaVersion": 3,
  "tenantId": "merchant-17",
  "objectId": "invoice-0092",
  "contentVersion": 8,
  "dataAlgorithm": "AES-256-GCM",
  "dataKeyId": "dek/invoice-0092/v2",
  "dataNonce": "<base64url-12-byte-nonce>",
  "dataCiphertextAndTag": "<base64url-ciphertext-plus-tag>",
  "wrappingAlgorithm": "provider-managed",
  "actualKekRef": "kms/billing/kek-v5",
  "wrappedDek": "<base64url-wrapped-key>",
  "wrapVersion": 4,
  "policyVersion": 15
}
```

This is an **illustrative schema**, not a validated standard. Base64URL encoding represents data and **provides zero confidentiality** on unencrypted fields.

### 7.1. Classifying Fields in the Envelope

| Field | Security Role | How to Handle |
| --- | --- | --- |
| `schemaVersion` | Parsing rules and valid algorithm set. | Allowlist; if it affects interpretation, authenticate/bind properly. |
| `tenantId` | Data and IAM boundary. | Authenticate in AAD and check against trusted identity/registry. |
| `objectId` | Binds payload to its object. | Data/wrap binding; never trust client assertions. |
| `contentVersion` | Distinguishes payload versions. | Data AAD and trusted current version for anti-rollback. |
| `dataKeyId` | Identifies DEK/data group. | Binding to prevent wrong-key usage; cross-check registry. |
| `dataAlgorithm` | Data encryption scheme. | Pick from allowlist; bind via authenticated header. |
| `dataNonce` | Data AEAD parameter. | Preserve exact value, length, and encrypt-time uniqueness. |
| `dataCiphertextAndTag` | Secret payload and tag. | Fully verify before trusting plaintext. |
| `wrappingAlgorithm` | DEK-wrapping scheme. | Allowlist and authenticated metadata; no arbitrary fallback. |
| `actualKekRef` | Actual versioned KEK reference. | Wrap AAD/trusted mapping; not dynamic aliases alone. |
| `wrappedDek` | Ciphertext/key-wrap output of DEK. | Unwrap checks integrity, context, and exact key. |
| `wrapVersion` | Wrapper version mutable on rewrap. | Wrap binding/registry; omit from data AAD if independent rewrap is needed. |
| `policyVersion` | Audit / governance decisions. | Trusted policy state; never treat self-declared JSON fields as authority. |

**Fields left unbound or unchecked against trusted mappings become attack surfaces.** Never claim all metadata is authenticated simply because the payload uses AES-GCM.

### 7.2. Data AAD: Bound to Immutable Payload Attributes

For an invoice record, a sound data AAD is:

```text
dataAAD = canonicalEncode(
  "data-envelope:v3",
  schemaVersionForData,
  tenantId,
  objectId,
  contentVersion,
  dataKeyId,
  dataAlgorithm
)
```

These fields define **the object and its content**; when payload is unchanged, they normally stay fixed. When these metadata values change, the ciphertext/tag become invalid—precisely serving tamper detection.

### 7.3. Wrap AAD: Bound to the Key Management Layer

```text
wrapAAD = canonicalEncode(
  "wrapped-dek:v3",
  tenantId,
  objectId,
  contentVersion,
  dataKeyId,
  actualKekRef,
  wrappingAlgorithm,
  wrapVersion
)
```

When **rewrapping the DEK under a new KEK**, `actualKekRef` or `wrapVersion` changes. Produce a new wrapped DEK/tag under the **new wrap AAD**; payload and data AAD can remain untouched.

**Key design rule:** avoid putting **metadata mutated by KEK rotation** such as `actualKekRef` or `wrapVersion` into **data AAD** if rewrap without payload re-encryption is required. Conversely, never turn AAD separation into a gap: **both layers must include immutable linking identifiers**, and the registry must verify their relationship.

### 7.4. Why Is Domain Separation Needed?

If one secret/key hierarchy serves multiple purposes or metadata could be interpreted in multiple contexts, separate contexts with **domain labels**:

```text
"data-envelope:v3" ≠ "wrapped-dek:v3"
"invoice:v1" ≠ "payroll:v1"
"tenant-A" ≠ "tenant-B"
```

These labels prevent **cross-protocol/context confusion** when identical serialization layouts could represent distinct objects. Yet domain labels **do not replace key/purpose separation**; where policy requires, use distinct DEKs/KEKs per tenant and domain.

## 8. Canonicalization: Integrity Authenticates Bytes, Not "Meaning"

AEAD takes **an exact byte sequence for AAD**. Two visually similar strings encoded differently produce different tags; without clear boundaries during concatenation, distinct tuples can occasionally yield identical byte sequences.

Example of ambiguous concatenation:

```text
Concatenation without lengths:
  ["ab", "c"]  -> "abc"
  ["a", "bc"]  -> "abc"   (context collision)

Concatenation with length-prefix:
  (2,"ab")(1,"c")
  (1,"a")(2,"bc")        (distinct)
```

A solid format should:

1. Define **field ordering, data types, and encoding** (e.g., UTF-8).
2. Include **explicit lengths** or a rigorously specified canonical serialization.
3. Distinguish integers from strings, null values from empty strings, and schema versions.
4. Apply consistent Unicode normalization and identifier comparison rules where applicable.
5. Never depend on JSON object key order, whitespace, or ambiguous timestamp formats.
6. Bound size/depth/field count before parsing to prevent DoS.
7. If adding **critical fields** in a new version, specify how older clients behave: **fail closed** when encountering unrecognized security-affecting attributes.

**Never hash arbitrary JSON and call it "canonical integrity"** when writer and reader serializers may differ. That can render valid data undecryptable or create hard-to-audit ambiguities.

## 9. Integrity Does Not Automatically Prevent Rollback and Replay

### 9.1. Why Can an Old Record Still Have a Valid Tag?

Suppose:

```text
Version 8 (current):
  invoice-92 was updated; envelope E8 has a valid tag

Version 6 (superseded):
  envelope E6 also has a valid tag from earlier

Attacker with write access to object store:
  replaces E8 with E6
```

**Both E6 and E8 can pass AEAD verification.** The algorithm lacks extrinsic knowledge of **which version is currently active**. The object name or `contentVersion` stored inside an old envelope is replayed right along with that envelope.

### 9.2. Anti-Rollback Mechanisms

- **Trusted registry/database** holding current version or minimum accepted version, updated conditionally (CAS/transaction).
- **Monotonic counter** or sequence protected outside storage that an attacker can alter.
- **Signed manifest or checkpoint** when whole-collection integrity is needed; public keys/trust anchors must be protected separately.
- **Append-only/tamper-evident audit** protecting event-chain integrity within architectural scope.
- **Policy state** recording when a key/record was revoked, expired, compromised, or deleted.
- **Replay defense** when data represents messages/transactions: request IDs, timestamp/windows, processed nonce/message IDs, and idempotency.

**Crucially:** if an attacker compromises **both the object store and the trusted registry**, the system cannot stop rollbacks relying solely on properties stored inside that same compromised trust domain. Define trust boundaries and store independent state accordingly.

### 9.3. Distinguishing Request Replay from Data Rollback

- **Request replay:** resubmitting a previously valid request or ciphertext to an API to repeat an action; defend via protocol-level replay protection.
- **Data rollback:** replacing stored state with a valid older copy; defend via trusted versions/state.
- **Reordering chunks:** permuting encrypted chunks; defend by authenticating **chunk index/order/total length/finalization** in streaming designs.

Individual per-chunk AEAD tags do not by themselves prove **no chunks are missing from the whole file** unless the manifest, ordering, and chunk count are authenticated.

## 10. Threat Model: Common Envelope Tampering Attacks

| Attacker Action | With "Confidentiality-Only" Encryption | Required Control |
| --- | --- | --- |
| Flip one ciphertext byte | May produce corrupted/arbitrary plaintext. | AEAD tag verification. |
| Alter/strip authentication tag | Cannot accept record as valid. | Fail closed, full tag validation. |
| Alter `dataNonce` | Inconsistent decryption or severe risk if nonce management is weak. | Validate nonce, tag, and uniqueness policy. |
| Alter `wrappedDek` | Uses wrong key or fails. | Key wrap integrity + data AEAD. |
| Swap `actualKekRef` | Selects wrong KEK or crosses domains. | Wrap AAD, trusted key mapping, IAM. |
| Swap `tenantId`/`objectId` | Data misattributed to wrong tenant/object. | Data/wrap AAD + trusted object authorization. |
| Copy entire envelope B into A's slot | B's internal tag may still verify. | External expected identity + trusted registry. |
| Replay valid older envelope version | Tag can still verify. | Monotonic version, revocation state / anti-rollback. |
| Change `dataAlgorithm` to weak cipher | Possible downgrade if parser is overly permissive. | Algorithm allowlist, authenticated schema/version. |
| Inject unknown fields | Two systems may interpret metadata differently. | Strict versioned schema, critical-field rules. |
| Update `current` alias after rotation | Wrong unwrap or key not found. | Actual key ID/version, trusted mapping. |
| Compromise workload with broad `Decrypt` | Mass unwrapping of valid DEKs. | IAM least privilege, business authz, anomaly detection. |
| Compromise key registry | Alters current version / allowed tenant. | Separation of duties, transaction integrity, independent audit, admin limits. |
| Change AAD encoding between writer/reader | Legacy data fails decryption or misparses. | Canonical encoding, versioning, compatibility tests. |

Some attacks target **DoS** rather than leaking plaintext directly. Integrity policies must cover them too: size checks, retry caps, alerts, and never returning detailed cryptographic failures that form an oracle.

## 11. KMS/HSM and Key Management Layer Integrity

**KMS/HSM** typically holds KEKs or executes managed-key operations, yet **no two providers offer an identical integrity-protection API**.

### 11.1. KMS Encryption Context

Some KMS services let callers pass **encryption context / associated data** on encrypt/unwrap. Logical example:

```json
{
  "tenantId": "merchant-17",
  "objectId": "invoice-0092",
  "purpose": "dek-wrap:v3",
  "dataKeyId": "dek/invoice-0092/v2"
}
```

If the provider cryptographically binds this context to the ciphertext under its mechanism, **unwrap must supply the exact matching context** to succeed. However:

- Encryption context is generally **not secret**; never store sensitive plaintext there.
- **Syntax, support, and canonicalization** vary by provider.
- Some KMS services record context in audit logs, exposing it to log readers.
- A matching context does not prove the caller holds **business permission** on the object.
- Never build context solely from unverified client JSON; match against trusted identity/registry.

### 11.2. Do Not Equate Integrity with Key Non-Exportability

A non-exportable KEK inside KMS/HSM restricts **extracting raw key material**. Yet if a service holds `Decrypt` permission on that KEK, an attacker compromising that service can still unwrap any DEK whose ciphertext they possess.

Therefore:

- **Key secrecy:** blocks extracting/leaking the KEK.
- **Key operation authorization:** limits who can unwrap, with which context, how often, and when.
- **Data authorization:** verifies the caller may read the real object/tenant.
- **Envelope integrity:** checks ciphertext/metadata match the authorized context.

These are **complementary controls**, not pick-one-of-four options.

### 11.3. Actual Key References Matter More Than Dynamic Aliases

If an envelope stores only `alias/current-billing-key`, after rotation that alias points to the new KEK while historical wrapped DEKs remain under the old KEK. Store **actual immutable KEK key IDs/versions** or a ciphertext format/provider metadata sufficient to resolve historical keys.

**Never trust** an `actualKekRef` field in JSON merely because it looks like a KMS identifier; validate its mapping to tenant/purpose and allowed usage **at a trusted source**.

## 12. Multi-Tenancy and Data Boundary Integrity

Suppose a service handles tenant A and tenant B, holding unwrap permissions on both KEK-A and KEK-B to serve multiple customers. Client A attempts to submit an envelope containing B's key reference or ciphertext.

**Proper verification flow:**

1. Authenticate caller identity and map it to **tenant A** from server-side session/token claims.
2. Fetch object ID and record via an **access-controlled query**, not blindly from client metadata.
3. Verify envelope tenant/object/version match the trusted record.
4. Verify key reference belongs to **allowlisted keys** for that tenant, purpose, and cryptoperiod.
5. Construct data AAD and wrap AAD from **the exact trusted context**.
6. Further constrain via KMS IAM/encryption context if supported by the provider.
7. If any check fails, deny **before returning plaintext**.

```mermaid
flowchart TD
    R["Caller requests to read object"] --> I["Authn: who is requesting?"]
    I --> O{"Object/tenant authz PASS?"}
    O -->|"No"| X["DENY + audit"]
    O -->|"Yes"| S["Fetch expected identity/version from trusted registry"]
    S --> M{"Envelope metadata matches expected state?"}
    M -->|"No"| X
    M -->|"Yes"| K["Select KEK via allowlist + KMS IAM/context"]
    K --> U{"Unwrap DEK integrity PASS?"}
    U -->|"No"| X
    U -->|"Yes"| D{"Data AEAD tag + AAD PASS?"}
    D -->|"No"| X
    D -->|"Yes"| P["Return authorized plaintext + audit"]
```

**Never use "unwrap succeeded" as the sole condition for releasing data.** One KMS role may access many objects, while business authorization determines **which object may actually be read**.

## 13. Key Rotation and Integrity: Designing Rewrap Without Breaking Payload

One reason to adopt envelope encryption is **replacing the KEK without re-encrypting the payload**, while the DEK and payload encryption remain trustworthy.

### 13.1. Two Separate AAD Domains

```text
DATA (immutable when only changing KEK):
  dataCiphertext, dataNonce, dataTag
  dataAAD = tenant + object + contentVersion + dataKeyId + dataAlgorithm

WRAP (changes when changing KEK):
  wrappedDEK, wrapMetadata
  wrapAAD = tenant + object + contentVersion + dataKeyId
          + actualKekRef + wrapVersion
```

During rewrap:

- Unwrap the old DEK under the old KEK with **the exact old context**.
- Wrap **the same DEK** under the new KEK with **the new wrap AAD**.
- Atomically update wrapped DEK and KEK reference together.
- **Keep data ciphertext, dataNonce, dataTag, and dataAAD unchanged** if payload did not change.
- Validate record identity/content version from trusted registry; guard publication against partial updates.
- Maintain audits/idempotency and a backup/DR plan.

If data AAD binds `actualKekRef`, rotating the KEK **breaks the data tag** unless the payload is re-encrypted/re-tagged per protocol. That can be an intentional design choice, but never claim "rewrap leaves data untouched" if your schema tightly coupled both layers that way.

### 13.2. Rewrap Does Not Automatically Re-verify All Data

A rewrap touching only the **DEK** can succeed even if the payload ciphertext was previously corrupted/tampered. Distinguish:

- **Key-level migration success:** new KEK can open the DEK.
- **End-to-end data integrity success:** payload decrypts with **valid AAD/tag**.
- **Operational correctness:** trusted registry, active version, permissions, and backups are synchronized.

Depending on cost and policy, migration may verify payloads via sampling or full sweeps; state explicitly **the assurance level** of each step. Never mark "data validated" solely because KMS `ReEncrypt` succeeded.

### 13.3. Re-encrypting with a New DEK

If the **DEK is compromised** or you need to change algorithm/usage scope, you may need to generate a **new DEK**, re-encrypt the payload with a new nonce/tag, and wrap the new DEK. This typically updates **`dataKeyId`, `contentVersion`, `dataAAD`**, and the manifest.

**Rewrap** only swaps protection over **the same DEK**. It does not erase the key from an attacker's memory, so it cannot restore confidentiality of ciphertexts an attacker already obtained.

## 14. Integrity with Streaming, Large Files, and Chunked Encryption

For multi-GB files, a single AEAD call over the whole file may fail memory/streaming limits. **Splitting a file into chunks** requires additional structures protecting **ordering and completeness**.

### 14.1. What Must Be Authenticated per Chunk

A well-designed scheme can bind into each chunk's AAD:

```text
domain = "file-chunk:v2"
fileId = trusted file identity
tenantId = trusted tenant
chunkIndex = 0,1,2,...
chunkCount / finalChunkMarker
contentVersion
algorithm/nonce strategy ID
```

**Authenticating chunks individually is insufficient** if an attacker can **drop the final chunk, reorder chunks, or replay an old chunk** while the application treats the result as a complete file. Verify **an authenticated manifest**, total length, chunk count, positions, and final markers per design.

### 14.2. Streaming Decryption Requires Caution

Some streaming APIs emit **provisional plaintext chunks before the final tag is verified**. Never send that plaintext to clients or trigger side effects if the scheme has not yet authenticated the whole message.

Options include:

- Authenticated chunking with per-chunk tags plus **manifest/ordering validation**.
- Writing temporary plaintext into isolation, publishing only after verification completes.
- Using a vetted streaming AEAD library/format rather than inventing ad-hoc GCM chunk splitting.

Nonce generation must maintain **uniqueness for every chunk under the same DEK**; chunk sequence numbers or per-chunk derived keys must follow the protocol rather than arbitrarily reusing nonces.

## 15. Java 17: Demonstrating Two-Layer Integrity and Tamper Tests

The Java snippet below uses **AES-256-GCM** for both data encryption and DEK wrapping. It is for **instructional use**: in production, KEKs belong inside **KMS/HSM** with authorized wrap/unwrap calls rather than keeping raw KEKs inside JVM memory as in the demo.

**Properties demonstrated:**

- Payload tag authenticates **data AAD** over tenant/object/content version/DEK ID.
- Wrapped-DEK tag authenticates **wrap AAD** including KEK reference.
- Readers receive **expected identity from a trusted source**, not blindly trusting envelope metadata.
- Altering ciphertext or mis-scoping metadata fails.
- A **rewrap** to a new KEK keeps data ciphertext unchanged while updating the wrapped DEK layer.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeIntegrityDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int DEK_BYTES = 32;

    record Identity(
            String tenantId, String objectId,
            long contentVersion, String dataKeyId) {
        Identity {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(objectId);
            Objects.requireNonNull(dataKeyId);
            if (contentVersion < 1) {
                throw new IllegalArgumentException("Invalid version");
            }
        }
    }

    record Blob(byte[] nonce, byte[] ciphertextAndTag) {
        Blob {
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(ciphertextAndTag);
            if (nonce.length != NONCE_BYTES
                    || ciphertextAndTag.length < 16) {
                throw new IllegalArgumentException("Invalid AEAD blob");
            }
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }
        @Override public byte[] nonce() {
            return nonce.clone();
        }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    record Envelope(
            Identity identity, String actualKekRef,
            Blob data, Blob wrappedDek) {}

    static SecretKey newAes256() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    // Length-prefixed encoding, never un-delimited string concatenation.
    static byte[] encode(String domain, String... fields)
            throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            put(out, domain);
            for (String field : fields) {
                put(out, field);
            }
        }
        return bytes.toByteArray();
    }

    static void put(DataOutputStream out, String field)
            throws Exception {
        byte[] b = Objects.requireNonNull(field)
                .getBytes(StandardCharsets.UTF_8);
        if (b.length == 0 || b.length > 256) {
            throw new IllegalArgumentException("Invalid field");
        }
        out.writeInt(b.length);
        out.write(b);
    }

    static byte[] dataAad(Identity id) throws Exception {
        return encode("data:v1",
                id.tenantId(), id.objectId(),
                Long.toString(id.contentVersion()), id.dataKeyId());
    }

    static byte[] wrapAad(Identity id, String kekRef)
            throws Exception {
        return encode("wrap:v1",
                id.tenantId(), id.objectId(),
                Long.toString(id.contentVersion()),
                id.dataKeyId(), kekRef);
    }

    static Blob seal(SecretKey key, byte[] clear, byte[] aad)
            throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return new Blob(nonce, cipher.doFinal(clear));
    }

    static byte[] open(SecretKey key, Blob blob, byte[] aad)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, blob.nonce()));
        cipher.updateAAD(aad);
        return cipher.doFinal(blob.ciphertextAndTag());
    }

    static Envelope encrypt(
            Identity id, String kekRef,
            byte[] plaintext, SecretKey demoKek) throws Exception {
        SecretKey dek = newAes256();
        Blob data = seal(dek, plaintext, dataAad(id));

        // Demo has plaintext DEK in JVM. Production prefers KMS.
        byte[] rawDek = dek.getEncoded();
        if (rawDek == null || rawDek.length != DEK_BYTES) {
            throw new SecurityException("DEK not exportable");
        }
        try {
            Blob wrapped = seal(demoKek, rawDek, wrapAad(id, kekRef));
            return new Envelope(id, kekRef, data, wrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] decrypt(
            Envelope envelope, Identity expected,
            String trustedKekRef, SecretKey authorizedKek)
            throws Exception {
        // expected & trustedKekRef must come from trusted registry/IAM.
        if (!envelope.identity().equals(expected)
                || !envelope.actualKekRef().equals(trustedKekRef)) {
            throw new SecurityException("Envelope identity mismatch");
        }

        byte[] rawDek = open(authorizedKek, envelope.wrappedDek(),
                wrapAad(expected, trustedKekRef));
        try {
            if (rawDek.length != DEK_BYTES) {
                throw new SecurityException("Invalid DEK size");
            }
            SecretKey dek = new SecretKeySpec(rawDek, "AES");
            return open(dek, envelope.data(), dataAad(expected));
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static Envelope rewrap(
            Envelope original, Identity expected,
            String oldKekRef, SecretKey oldKek,
            String newKekRef, SecretKey newKek) throws Exception {
        if (!original.identity().equals(expected)
                || !original.actualKekRef().equals(oldKekRef)) {
            throw new SecurityException("Old key reference mismatch");
        }

        byte[] rawDek = open(oldKek, original.wrappedDek(),
                wrapAad(expected, oldKekRef));
        try {
            Blob newWrapped = seal(newKek, rawDek,
                    wrapAad(expected, newKekRef));

            // Payload data/tag stay unchanged during rewrap only.
            return new Envelope(
                    expected, newKekRef, original.data(), newWrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey oldKek = newAes256(); // Demo only
        SecretKey newKek = newAes256();

        Identity id = new Identity(
                "tenant-A", "invoice-42", 3, "dek/invoice-42/v1");
        byte[] message = "Hoa don hop le".getBytes(StandardCharsets.UTF_8);

        Envelope first = encrypt(id, "kek-v1", message, oldKek);
        byte[] restored = decrypt(first, id, "kek-v1", oldKek);
        System.out.println("Valid round-trip: " +
                Arrays.equals(message, restored)); // true

        // Modify ciphertext while keeping old tag: must be rejected.
        byte[] changed = first.data().ciphertextAndTag();
        changed[0] ^= 1;
        Envelope tampered = new Envelope(
                first.identity(), first.actualKekRef(),
                new Blob(first.data().nonce(), changed),
                first.wrappedDek());
        try {
            decrypt(tampered, id, "kek-v1", oldKek);
            throw new AssertionError("Tampering was accepted");
        } catch (AEADBadTagException expectedTagFailure) {
            System.out.println("Data tampering rejected: true");
        }

        // Trusted registry requires version 4; v3 record is invalid.
        Identity expectedNewVersion = new Identity(
                "tenant-A", "invoice-42", 4, "dek/invoice-42/v1");
        try {
            decrypt(first, expectedNewVersion, "kek-v1", oldKek);
            throw new AssertionError("Rollback was accepted");
        } catch (SecurityException expectedPolicyFailure) {
            System.out.println("Old version rejected by registry: true");
        }

        // Rewrap KEK while preserving payload, data nonce, and data tag.
        Envelope migrated = rewrap(first, id,
                "kek-v1", oldKek, "kek-v2", newKek);
        byte[] after = decrypt(migrated, id, "kek-v2", newKek);
        System.out.println("Rewrap still decrypts: " +
                Arrays.equals(message, after));
        System.out.println("Payload unchanged: " +
                Arrays.equals(
                        first.data().ciphertextAndTag(),
                        migrated.data().ciphertextAndTag()));

        Arrays.fill(message, (byte) 0);
        Arrays.fill(restored, (byte) 0);
        Arrays.fill(after, (byte) 0);
    }
}
```

Expected output:

```text
Valid round-trip: true
Data tampering rejected: true
Old version rejected by registry: true
Rewrap still decrypts: true
Payload unchanged: true
```

### 15.1. What Was Demonstrated?

- **Modifying payload ciphertext** causes AES-GCM authentication to fail.
- **Stale versions** are blocked via an `expectedNewVersion` value simulating **a trusted registry**; **GCM does not detect rollbacks on its own**.
- **Rewrap** swaps the KEK reference and wrapped DEK; payload ciphertext/tag stay unchanged because data AAD holds only immutable fields.
- `Blob` clones byte arrays to reduce caller mutation after creation. That is **not** a general defense against process compromise.
- `encode` uses length-prefixing for consistent AAD, preserving field order and boundaries.
- `decrypt` requires caller/registry to supply expected identity and an authorized KEK ref rather than reading fields blindly from an untrusted envelope.

### 15.2. What the Example Does **Not** Satisfy for Production

1. **Real KEK:** the demo KEK lives in JVM memory without non-exportable KMS/HSM protection. Replace wrap/unwrap with provider APIs carrying IAM and context.
2. **Business authorization:** `expected` is a placeholder for trusted mappings. Production must verify caller, owner, tenant, object state, and purpose.
3. **True anti-rollback:** the demo has no registry/transaction/monotonic version; it merely shows where expected version comparison occurs.
4. **Persistent storage:** lacks serialization/parse schemas, file ACLs, database transactions, atomic publish, or file size limits.
5. **Nonce discipline:** calling 96-bit `SecureRandom` per encrypt is illustrative; real deployments need per-key invocation caps, collision analysis, and multi-node uniqueness guarantees.
6. **Algorithm agility:** the demo hardcodes AES-256-GCM without handling algorithm migrations or versioned policies.
7. **KMS failures:** lacks quotas, backoff, incident alerts, circuit breakers, audits, or DR.
8. **Key erasure:** `Arrays.fill` only reduces lifetime of some array copies; `SecretKeySpec` and Java providers may hold internal copies.
9. **Key compromise:** a valid tag does not prove data predated key leakage; an attacker holding the key can forge valid tags.
10. **Audit:** no operation/key ID or policy logging; production needs audits free of DEKs, KEKs, or sensitive plaintext.

**Never copy the demo verbatim as a production crypto subsystem.** Favor vetted libraries/formats, proper KMS/HSM APIs, and negative tests at real deployment boundaries.

## 16. Negative Testing for Envelope Integrity

A good test suite verifies more than "round-trip decrypts cleanly". Actively test diverse tampering vectors and distinguish **cryptographic failures** from **policy failures**.

| Test Case | Expected Outcome | Detection Layer |
| --- | --- | --- |
| Flip 1 byte in payload ciphertext | Reject, return no plaintext. | Data AEAD tag. |
| Truncate or alter data authentication tag | Reject. | Data AEAD parse/tag. |
| Alter data nonce | Reject under right AAD/key. | Data AEAD. |
| Alter wrapped DEK | Reject immediately at unwrap or data AEAD. | Wrap integrity / payload. |
| Alter wrap nonce/tag | Reject; no fallback. | Wrapping scheme. |
| Change tenant ID from A to B | Reject when checking expected context. | Registry/authz + AAD. |
| Change object ID | Reject. | Registry/authz + AAD. |
| Modify data key ID | Reject if binding is proper. | AAD + registry. |
| Swap actual KEK ref | Reject or KMS denies. | Trusted key mapping + wrap AAD/IAM. |
| Copy object B's ciphertext into A | Reject despite B's tag being valid. | Expected identity + data AAD. |
| Replay full envelope v6 when active is v8 | Reject. | Trusted version / anti-rollback. |
| Envelope v3 claims banned algorithm | Reject before decryption. | Schema/algorithm allowlist. |
| Unrecognized critical field included | Reject. | Strict parser/version policy. |
| Rewrap KEK v1 to v2 | Payload unchanged while new wrapped DEK is valid. | Migration integration test. |
| Post-rewrap attempt with only old KEK | Unwrap disallowed per policy. | KMS + wrap context. |
| Caller has KMS `Decrypt` without object read permission | Reject. | Business authorization. |
| Replay already-processed transaction message | Reject/deduplicate. | Replay tracking / idempotency. |
| Streaming file drops final chunk | Reject whole file. | Authenticated manifest / final marker. |
| KMS outage/timeout | Fail closed, bounded retries. | Operational policy. |
| Key compromised/deactivated | Act per incident/cryptoperiod policy. | IAM/KMS/registry. |

### 16.1. How to Classify System Errors

- **Bad input/format:** invalid size, schema, encoding, or algorithm.
- **Authentication failure:** mismatched tag, wrapped key integrity, or AAD.
- **Authorization failure:** unauthorized caller/tenant/object/key scope.
- **Freshness failure:** stale version or revoked object.
- **Availability failure:** KMS/storage/provider unavailable.

To untrusted clients, **avoid returning granular details distinguishing cryptographic failures** that could form an oracle. Internal logs should include correlation IDs, key references, and security events without raw keys/plaintext, with log tamper protection.

### 16.2. Watch Out for Downgrade Resistance

When decrypting legacy records:

- Never auto-select a weak mode just because client payload sends `dataAlgorithm`.
- Each `schemaVersion` has an **algorithm/parameter allowlist** and a historical-decrypt policy.
- Never accept arbitrary tag lengths or truncate tags outside policy.
- If the protocol defines critical fields, older clients that fail to understand them must **reject**, not ignore.
- Store evidence that an object was validly created while the algorithm/key was permitted, without **trusting client-reported timestamps**.

## 17. Key Lifecycle, Cryptoperiod, and Integrity

Envelope integrity is directly affected whenever **key states or usage permissions change**.

| Stage | What Must Be Guaranteed |
| --- | --- |
| **Generate** | DEK/KEK generated via proper CSPRNG/HSM, matching algorithm/purpose. |
| **Activate/Provision** | KEK ref/usage/tenant registered and granted properly. |
| **Encrypt/Wrap** | Consistent AEAD, nonce, AAD, trusted metadata, and audit. |
| **Read/Unwrap** | Policy, KMS key state, object authz, tag, and current version PASS. |
| **Rotate KEK** | Rewrap with new KEK, atomically update wrap metadata, preserve data integrity. |
| **Rotate DEK** | Re-encrypt payload, update data nonce/tag/AAD/version, test end-to-end. |
| **Deactivate** | Forbid new protection with old key; manage authorized historical reads if needed. |
| **Compromised** | Never trust AEAD tags as proof "data was definitely not forged"; assess scope. |
| **Archive/Backup** | Backups retain full wrapped DEK, KEK ref, encryption context, and trusted metadata. |
| **Destroy** | Destroy only after resolving dependencies, retention, legal holds, and gathering evidence. |

### 17.1. Integrity When Metadata/Versions Change

When **rewrapping** without altering payload, updating wrap metadata **does not necessarily** bump the data's `contentVersion`, yet requires a separate **wrap revision / manifest revision** to govern atomic updates and anti-rollback. Conversely, when **re-encrypting payload** with a new DEK, data identity/version and AAD usually change.

An architecture may maintain separate counters:

```text
contentVersion:
  changes when plaintext content or data-encryption identity changes

wrapRevision:
  changes when wrapped DEK / KEK ref is migrated

trustedRecordRevision:
  counter outside the object store preventing rollback of the whole envelope
```

This is **one way to structure it**, not the only standard rule. Choose a model consistent across DB, object storage, KMS, backups, caches, and legal policies.

### 17.2. Never Destroy a KEK While Historical Wrapped DEKs Remain

If an old invoice holds a `wrappedDek` under KEK-v3, destroying KEK-v3 before rewrapping/restores complete can render the invoice **undecryptable**, even though ciphertext and tag remain intact.

Hence **integrity PASS does not imply availability PASS**. A system needs both **tamper protection** and **key retrievability** throughout the lifecycle.

## 18. Integrating Digital Signatures, MACs, and Manifest Integrity

An AEAD tag typically authenticates data among parties **sharing or using the same secret**. If the organization needs **third-party origin verification** or tamper detection against a party authorized to encrypt, an additional layer may be necessary.

### 18.1. Digital Signatures for Manifests

One model:

```text
Envelope:
  ciphertext + wrapped DEK + authenticated metadata

Manifest:
  object identity
  content/version
  digest or commitment to the envelope
  policy/trust reference

Signature:
  sign manifest with a separate private signing key
  verifier uses trusted public key/trust chain
```

Define **which fields belong in the manifest**. If the manifest signs `wrappedDek` and `actualKekRef`, every rewrap may require **re-signing the manifest**. To allow rewrap without affecting payload signatures, separate **a fixed data manifest** from **a separately versioned/signed key-wrap manifest**.

**Never use an AES DEK as a private signing key.** Digital signatures have distinct key types, trust models, cryptoperiods, and verification workflows.

### 18.2. Can HMAC Replace a Signature?

HMAC can protect manifest integrity between parties sharing the secret. However, **anyone holding the HMAC secret can forge a new MAC**, so HMAC does not establish independent origin proof the way an appropriate public-key signature scheme does.

Nor do MACs/signatures prevent rollbacks if **an older record carries a valid MAC/signature**; current state or freshness policies remain necessary.

## 19. Backups, DR, Replication, and Integrity

An envelope with an intact tag cannot necessarily be restored if **the KEK was deleted, the provider key version is gone, or encryption context was lost**.

### 19.1. Manifests for Backups

Backups must preserve enough state:

- Ciphertext, data nonce/tag, wrapped DEK, and wrapping details.
- Actual KEK key ID/version, provider/region if applicable, data algorithm, and schema version.
- Authenticated metadata to reconstruct data/wrap AAD.
- Trusted record identity and snapshot/version state.
- Dependencies on historical KEKs, crypto policies, and retention.
- Evidence of restore tests, ownership, and approvals.

A backup carrying wrapped DEKs without **the exact encryption context** may fail to unwrap even when the KEK still exists.

### 19.2. What Restore Drills Must Test

1. Recover an object and its metadata from backup.
2. Restore trusted identity/version/manifest from an approved source.
3. Verify the historical KEK or valid replica and KMS permissions.
4. Unwrap DEK with exact context, decrypt payload, and **verify tag**.
5. Run negative tests with wrong KEK, wrong tenant, wrong object, tampered tag, and stale backups.
6. Ensure restore does not grant new `Encrypt/Wrap` rights on deactivated keys outside policy.
7. Reconcile object counts, snapshot integrity, restore outcomes, and audits.
8. When a backup holds a valid older version, determine whether **it is an approved restore or a forbidden rollback**; DR workflows may carry special privileges that must be recorded.

### 19.3. Integrity in Multi-Region Replication

For multi-region setups:

- Regions must agree on **key references, replication policies, encryption contexts, and trust mappings**.
- Never assume a KEK ref in region A works automatically in region B.
- Address replication lag, object version conflicts, and event ordering.
- If multiple regions write, nonces for any shared DEK must be globally unique.
- Audit cross-region migrations/rotations and test decryption inside the actual failover region.

## 20. Monitoring, Auditing, and Incident Response

### 20.1. What Should Be Logged?

| Event | Suggested Audit Fields |
| --- | --- |
| `ENVELOPE_CREATED` | actor, tenant, objectId, dataKeyId, KEK ref, algorithm, policyVersion, result. |
| `DEK_WRAPPED` / `UNWRAPPED` | requestId, key version, context hash/reference, outcome. |
| `DATA_AEAD_FAILURE` | object ref, tenant, policy version, correlation ID, failure class. |
| `WRAP_INTEGRITY_FAILURE` | actualKekRef, encrypted-DEK ref, context, provider error class. |
| `ENVELOPE_METADATA_MISMATCH` | expected vs observed identity/version (with sensitive details redacted). |
| `ROLLBACK_REJECTED` | trusted current version, attempted version, and source. |
| `REWRAP_STARTED/COMPLETED` | old/new KEK ref, wrapRevision, job ID, item count, outcome. |
| `KEY_POLICY_CHANGED` | principal, changeId, approvals, scope, old/new policy version. |
| `KEY_COMPROMISE_DECLARED` | incident ref, key scope, actions, and recovery state. |

Logs **must not contain** raw DEKs, raw KEKs, plaintext, private keys, secret-bearing tokens, or unnecessary encrypted key payloads. When context correlation is needed, log **sanitized metadata** or privacy-compliant hashes/references rather than turning logs into sensitive data stores.

### 20.2. Useful Metrics

- Rate of AEAD/tag validation failures by service/tenant/key version.
- Rate of KMS unwrap failures broken down by permission, wrong context, key state, and outage.
- Count of **metadata mismatches** or cross-tenant access attempts.
- Count of rollback rejections or version conflicts.
- Rewrap progress, unmigrated record count, and backups still depending on old KEKs.
- Per-DEK/KEK nonce/usage budgets where tracked.
- Algorithm/profile changes and key policy edits outside change windows.
- Restore drill success rate following rotation.
- Time to isolate compromised principals/keys upon detection.

**A single tag failure does not prove an active attack**: it can stem from corruption, wrong key references, serialization bugs, or skewed deploys. Investigate based on signals rather than "fixing" it by disabling integrity checks.

### 20.3. When Tampering or Compromise Is Detected

1. **Stop returning plaintext** on failing paths; never fall back to unauthenticated modes.
2. Record correlation ID, data source, key ref, version, and timestamp; preserve evidence.
3. Classify whether the fault is **data integrity, wrap integrity, metadata mismatch, rollback, or provider outage**.
4. Quarantine affected objects/workloads or credentials to contain blast radius.
5. Inspect KMS logs, object-store versions, deployments, IAM grants, and the trusted registry.
6. If **DEK leaked**, reassess payload confidentiality; rewrap does not make leaked secrets safe again.
7. If **KEK leaked**, assess all wrapped DEKs the attacker could have collected; rotating KEK alone is insufficient.
8. If **a workload with unwrap rights was compromised**, investigate abused valid calls even if the KEK is non-exportable.
9. After remediation, verify restores/re-encryption/rewrapping per policy, update inventory and audit, and do not delete evidence prematurely.

## 21. Synthesis Scenario: Safely Rewrapping Digital Invoices

A Java system stores per-tenant invoices using **per-object AES-GCM DEKs** and KEKs in KMS.

### 21.1. On Invoice Creation

- Writer verifies tenant and invoice creation rights.
- Service generates a DEK and encrypts the payload with data AAD covering `tenantId`, `invoiceId`, `contentVersion`, and `dataKeyId`.
- KMS generates or wraps the DEK under KEK-v4 using policy-compliant encryption context.
- Envelope is persisted with data nonce/tag and wrapped DEK; registry records **expected version** and actual KEK ref.

### 21.2. On Read

- Reader selects only authorized invoices via trusted queries.
- Registry supplies expected tenant/invoice/version/key scope.
- Envelope fields must match expected values; unwrap with exact context.
- AES-GCM decryption must verify the tag; on failure, **return no data**.
- Logs hold only metadata and outcome, never plaintext/DEK.

### 21.3. When Rotating KEK-v4 to KEK-v5

- New writes use v5; writers stop wrapping under v4.
- Batch rewrap old DEKs to v5; **keep payload ciphertext/data AAD untouched** when DEK/data do not change.
- Wrap revision and actual KEK ref update consistently via transactions/atomic publication.
- Readers still verify data tag and current version before returning plaintext.
- Backups and DR are tested before considering v4 deletion.

### 21.4. When an Attacker Tampers with Object Storage

| Attack | Expected Result |
| --- | --- |
| Modify invoice ciphertext | **Data AEAD fails**. |
| Modify wrapped DEK | **Unwrap or payload AEAD fails**. |
| Change tenant ID | **Trusted identity or AAD fails**. |
| Copy full envelope B into A's slot | **Expected object identity fails**. |
| Restore old invoice version with valid tag | **Trusted version / anti-rollback fails**. |
| Swap wrap metadata post-migration | **Wrap AAD or trusted key mapping fails**. |

**Scenario takeaway:** integrity is a **multi-layer verification chain**, not merely calling `Cipher.doFinal` and returning bytes.

## 22. Anti-Patterns and Consequences

| Anti-Pattern | Consequence | Right Approach |
| --- | --- | --- |
| Encrypting with AES-CBC without proper MAC/integrity. | Ciphertext can be altered undetected. | Standard AEAD or properly verified authenticated encryption. |
| Skipping GCM authentication tag on decrypt. | Accepts unauthenticated plaintext. | Return plaintext only after tag verification PASSES. |
| Wrapping DEKs with AES-ECB. | Lacks proper key-wrap/integrity assurances. | AES-KW/KWP, AEAD, or approved KMS APIs. |
| Repeating GCM nonces under the same DEK or KEK. | Can break confidentiality/integrity. | Per-key nonce uniqueness and usage budgets. |
| Authenticating payload without authenticating wrapped DEK. | No key-layer integrity check; swapping/errors hard to analyze. | Integrity-checked wrapping scheme with context. |
| Trusting client-supplied `tenantId` for authorization. | Cross-tenant decryption / confused deputy. | Trusted identity and object-level authorization. |
| Placing metadata in JSON without putting it in AAD/checks. | Fields altered while tag still passes. | Authenticated metadata and trusted registry. |
| Putting KEK ref in data AAD despite wanting independent rewrap. | Rewrap invalidates payload tags. | Separate immutable data AAD from wrap AAD. |
| Using ambiguous string concatenation for AAD. | Context collisions / serialization mismatches. | Length-prefix / canonical encoding. |
| Assuming GCM tags stop full-row rollbacks. | Valid older copies can be replayed. | Trusted version and monotonic state. |
| Treating successful KMS decrypt as permission to read object. | KMS IAM may be broader than business permissions. | Business authz before returning plaintext. |
| Storing `alias=current` as historical key ID. | Rotation breaks finding the exact KEK. | Actual key ref/version and reconciliation. |
| Assuming rewrap rotated the DEK. | Misjudges exposure risk of leaked secrets. | Re-encrypt with a new DEK when needed. |
| Deleting old KEK immediately after cutover of new writes. | Historical backups/wrapped DEKs become unopenable. | Dependency inventory, migration, and restore drills. |
| Chunking files without authenticating order/final chunk. | Dropped/reordered chunks accepted as valid. | Authenticated manifest/index/final marker. |
| Logging DEK/plaintext or sensitive encryption context. | Leaks data via telemetry. | Log sanitized necessary metadata only. |
| Disabling integrity verification during KMS errors. | Turns availability glitches into security holes. | Fail closed, DR, and incident workflows. |
| Dropping granular IAM because KMS KEK is non-exportable. | Attackers with unwrap access still extract DEKs. | Scoped key policies, tenant scope, authz, and audit. |
| Skipping algorithm/schema version checks. | Downgrade or parser ambiguity. | Strict allowlists and authenticated formats. |
| Putting anti-rollback registry in the same trust domain as object store. | Compromise of both lets attackers alter current version. | Place state/approvals/evidence in proper trust boundaries. |

## 23. Envelope Integrity Design Checklist

1. **Threat model:** how far can attackers read, alter, delete, or roll back the object store, key registry, or IAM?
2. **Payload AEAD:** does the data cipher enforce full integrity and tag verification?
3. **Nonce:** is `dataNonce` unique per DEK, and `wrapNonce` unique per KEK if wrapping uses GCM?
4. **Wrap integrity:** does the DEK wrapper verify integrity per its scheme?
5. **Key separation:** are DEKs and KEKs separated in purpose, origin, and permissions?
6. **Schema:** are version, algorithm, nonce, tag, wrapped DEK, and actual key ref complete and validated?
7. **Data AAD:** does it bind immutable payload fields: tenant/object/content version/`dataKeyId`?
8. **Wrap AAD:** does it bind tenant/object/DEK ID/KEK ref and wrap version?
9. **AAD encoding:** are fields canonicalized with deterministic length/type/order?
10. **Cross-layer binding:** do readers confirm the DEK/wrapped record matches the right payload and trusted object?
11. **External identity:** do expected tenant/object/version come from a trusted source rather than file/client?
12. **Authorization:** does the caller hold both KMS permission **and** business permission on the object?
13. **Anti-rollback:** are current version and revocation states protected outside attacker control?
14. **Algorithm policy:** are only valid profiles permitted with zero downgrade on errors?
15. **Streaming:** are chunk order/count/final markers authenticated without releasing unverified plaintext?
16. **Rewrap:** does it update wrap metadata without breaking data AAD, with atomic publish and migration audits?
17. **Key rotation:** is KEK rewrap cleanly distinguished from DEK/data re-encryption?
18. **Availability:** do backups preserve key refs/contexts, and do restore drills test decryption after rotation?
19. **KMS/HSM:** are actual capabilities, encryption contexts, IAM/grants, and provider semantics verified?
20. **Caching:** do DEK caches enforce TTLs/usage budgets, tenant scoping, and incident invalidation?
21. **Audit:** are tag failures, metadata mismatches, rollbacks, rewraps, and policy edits logged without secrets?
22. **Compromise:** are runbooks ready for DEK/KEK/workload compromise and past-data impact?
23. **Destruction:** are KEKs blocked from deletion while dependent wrapped DEKs/backups/legal holds exist?
24. **Tests:** are comprehensive negative tests present for tampering, swapping, replay, migration, wrong context, and KMS outages?

## 24. Self-Check Questions

1. In envelope encryption, how do **payload integrity**, **wrapped DEK integrity**, and **metadata integrity** differ?
2. What guarantees does AEAD provide, and why is an AEAD tag not a digital signature by itself?
3. Why can a ciphertext/tag be cryptographically valid yet still not be the valid current record?
4. Which fields should data AAD contain when designing for KEK rewrap without altering payloads?
5. Which fields should wrap AAD contain to limit key substitution and wrong key references?
6. What happens if `actualKekRef` is inside data AAD and the system rotates the KEK?
7. Why do `["ab","c"]` and `["a","bc"]` cause issues if AAD uses lengthless string concatenation?
8. How does repeating a GCM nonce impact confidentiality and integrity?
9. Does AES-KW/KWP resemble AES-GCM wrap regarding nonces, tags, and AAD?
10. If an attacker swaps full envelope B into A's location, why can B's tag still pass?
11. To prevent rollbacks, what state must the system keep outside the envelope and in what trust boundary?
12. How does KMS encryption context help, and does it replace business object read authorization?
13. Does a non-exportable KEK in an HSM stop a compromised workload that holds `Decrypt` permission?
14. Does rewrapping KEK-v1 to KEK-v2 change the DEK or data ciphertext? Which design choices change that answer?
15. If a DEK leaks, why doesn't rewrapping make old ciphertexts confidential again?
16. Why must backup restore drills verify KEK versions, encryption context, tags, and the trusted registry together?
17. When encrypting large files in chunks, what must be authenticated to prevent missing chunks, reordering, or truncation?
18. In the Java 17 demo, what mechanism rejects ciphertext modification and what mechanism rejects stale versions?
19. In a multi-tenant service, why must you never take the tenant ID from ciphertext JSON as the authorization authority?
20. What advantages does digitally signing a manifest have over AEAD alone? Can rewrap trigger re-signing?
21. If payload tag verification fails after a deploy, which legitimate non-attack root causes should be investigated?
22. How can rewraps be audited without storing raw DEKs or plaintext in logs?
23. Why does integrity PASS not mean availability PASS if the KEK has already been destroyed?
24. Which negative tests would you prioritize before deploying envelope encryption for payment data?

**Key takeaway:** **Envelope integrity is more than "AES-GCM with a tag".** A secure design requires **authenticating payloads via AEAD**, **protecting wrapped DEKs via integrity-checked wrapping**, **binding metadata/DEK/payload via unambiguously encoded AAD**, and **verifying against trusted identity/version state** to defeat key substitution, cross-tenant confusion, replay, and rollback. **KMS/HSM, IAM, and business authorization** govern who may use keys; **rotation/rewrap, backups, auditing, and incident response** sustain security and recoverability across the full key lifecycle.
