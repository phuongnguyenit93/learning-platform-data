# Key Import: Bringing Cryptographic Keys Into a System Safely and Verifiably

## 1. Why Import a Key Instead of Always Generating a New One?

A Java platform is migrating payment encryption services from a self-managed data center to a **KMS/HSM** service. Legacy data was encrypted with DEKs under a **self-managed KEK**. To continue decrypting backups, the organization cannot simply generate a random new KEK and reuse the old key's name: historical ciphertexts still depend on the **original key material**.

In another scenario, an enterprise wants to retain control over generating key material, then **import** it into a cloud KMS under **Bring Your Own Key (BYOK)**. This may be an operational, contractual, or internal governance requirement. However, if engineers send a raw KEK over HTTP, save it in temporary files on a personal laptop, or fail to verify the public key used to wrap the imported key, the import process itself can compromise the security boundary.

**Key import** is the process of bringing **cryptographic key material generated or owned in another boundary** into a target key-management or usage system, along with the required **metadata, purpose, usage permissions, provenance evidence, and lifecycle plan**.

Key import **is not just copying a PEM file or calling an API**. A sound workflow must prove:

1. **Exact key material** from an approved source.
2. **Exact target system**, key reference, tenant, environment, and security boundary.
3. The key is protected for **confidentiality and integrity in transit**.
4. Key type, algorithm, key size, usage, and exportability match **cryptographic policy**.
5. No unintended permissions or copies remain after import.
6. The key is **functionally verified** via an appropriate mechanism before activation.
7. Owner, custodian, IAM, auditing, backup, expiry, and recovery are planned.
8. When an import fails, it neither **exposes raw keys** nor accidentally renders legacy data undecryptable.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key import bridges **key generation**, **key distribution**, **KMS/HSM custody**, **envelope encryption**, **rotation**, **recovery**, and **key destruction**.

### Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **key generation, key import, key export, key wrapping, key rewrap, key migration, and key rotation**.
- Explain the difference between **importing a public key**, **importing a symmetric/private secret**, and **importing a key reference**.
- Design BYOK/KMS/HSM flows with **trusted destination wrapping keys**, transport protection, import policies, and auditing.
- Identify the roles of **RSA-OAEP, AES-KW/AES-KWP, AEAD, PKCS#8, SPKI/X.509, PKCS#12, and PKCS#11** without confusing formats with protection mechanisms.
- Evaluate **provenance, entropy, type, usage, size, key pair consistency, non-exportability, and key ownership**.
- Understand the limitations of claiming **"the imported key is now non-exportable"** when the source still retains a raw copy.
- Assess risks of **key substitution, replay, wrong-region import, shared material, missing key versions, and expiration of imported material**.
- Design a Java 17 demo using a **trusted RSA-OAEP recipient public key** to transfer an AES-256 key generated at the source to a recipient, with negative tests.
- Establish **import acceptance gates, audit evidence, IAM/SoD, incident response, and rollback plans**.
- Distinguish being able to import a key from **having permission to use the key for Decrypt/Unwrap/Sign**.

## 2. Terms Frequently Confused

| Term | Nature | Key takeaway |
| --- | --- | --- |
| **Key generation** | Creating new key material from an approved generator | A new key cannot automatically decrypt ciphertexts created under an old key |
| **Key import** | Bringing existing material from another source into a target boundary | Requires protecting material in transit and verifying identity/purpose |
| **Key export** | Moving key material out of its original management system | May be prohibited; non-exportable keys must not be "temporarily exported" for convenience |
| **Key wrapping** | Protecting key material with a KEK or public wrapping key | Requires confidentiality, integrity, and exact recipient/context |
| **Unwrap** | Recovering key material inside an authorized boundary | May not return raw keys to applications if KMS/HSM imports directly |
| **Key reference import** | Registering an ID/handle/certificate/public key in a service | Does not necessarily import secret material |
| **Key migration** | Moving use cases, keys, and data across systems/providers | Often requires metadata, permissions, key versions, backups, and cutover |
| **Rewrap** | Replacing a DEK's protection layer with another KEK | Can leave data ciphertext unchanged |
| **Re-encrypt** | Decrypting and re-encrypting data under a different DEK | Changes data ciphertext; used when the DEK must change |
| **Key rotation** | Switching to a new key version/material for operations per policy | Does not equate to importing or deleting old material |
| **BYOK** | Organization generates/controls source material then imports into provider | Does not mean all operations/usage stay outside the provider |
| **HYOK** | "Hold Your Own Key" in certain product designs | Semantics vary by vendor; do not treat as a universal protocol name |

**Specifically:** Importing a **KEK** differs from importing a **DEK**. A KEK usually protects many DEKs, carrying a larger blast radius and recovery dependency. Importing a **private signing key** carries identity and non-repudiation/issuer controls distinct from importing an AES key.

### 2.1. Importing Material Differs from Importing an Alias

Registering a **public verification key**, adding a certificate to a trust store, or declaring a KMS key ID is **registering/importing a reference**; it does not mean a **private key** was imported. In project documentation, always distinguish:

- **Imported public material:** public RSA/Ed25519/ECDSA key, certificate, or JWKS.
- **Imported secret material:** AES/HMAC/KEK, private signing key, or static agreement secret.
- **Imported wrapped blob:** key material protected under a wrapping key; destination must understand and handle the format accurately.
- **Imported handle/reference:** merely an API address to a key residing in another provider.

Confusing these four cases easily leads teams to use the wrong API type or underestimate secret exposure risks.

## 3. Why Separate Source – Transfer – Destination Boundaries?

~~~mermaid
flowchart LR
    S["Approved source: KMS/HSM/key ceremony"] --> E["Export/wrap per permissions and policy"]
    E --> CH["Protected transfer: authenticated recipient + wrapped key"]
    CH --> V["Target KMS/HSM: verify import parameters"]
    V --> I["Import key material inside secure boundary"]
    I --> T["Validate key attrs/PCT + approve usage"]
    T --> A["Activate key for approved workload"]
    P["Policy + owner/custodian + SoD"] --> E
    P --> V
    L["Evidence + audit"] --- E
    L --- V
    L --- T
~~~

There are at least three places to analyze:

**Source:** Who generated the key? Is there evidence of CSPRNG/HSM, key attributes, and custodians? May the material be exported legally and per policy? How many unintended copies exist?

**Transfer channel:** Is the material **wrapped for the right destination** with a trusted public key/KEK, with integrity and freshness protection? Is it written to logs, tickets, clipboards, emails, CI artifacts, or shell history?

**Destination:** Does KMS/HSM actually import into the **right key ID, account/region/partition**, type/usage, and policy? Are the import token, wrapping key, expiration, and attestation verified? Who may use the key after import?

A TLS layer protects **client–server communication**, but does not verify that the **key blob contents** match the right recipient/key type, nor prevent copying at endpoints. Therefore, secret material typically requires **authenticated key wrapping at the application/protocol layer** alongside transport security, depending on KMS/HSM design.

### 3.1. Threat Model by Boundary

| Threat | Example | Required control |
| --- | --- | --- |
| **Key exfiltration at source** | Engineer exports AES KEK to a shared file | Export authorization, HSM wrapping, custody, evidence |
| **Recipient substitution** | Attacker swaps KMS public wrapping key | Trust anchor/pinning/attestation/verified provider response |
| **Key blob tampering** | Wrapped blob modified in transit | OAEP/key-wrap integrity, authenticated import protocol |
| **Replay / wrong target** | Sending account A's blob to account B | Bind key ID, request/token/context, freshness, policy |
| **Wrong key type/size** | Importing 128-bit key when profile requires 256-bit | Structural validation and explicit import metadata |
| **Unauthorized usage** | Import succeeds yet reporting role holds Decrypt | IAM effective-permission review, least privilege |
| **Source copy remains** | Raw KEK remains on backup laptop | Copy inventory, secure deletion policy, incident readiness |
| **Availability loss** | Imported material expires, KMS stops Decrypting | Expiry monitoring, re-import/recovery/rollback plan |
| **Wrong old key mapping** | Alias points to new key, backup needs old key | Key version mapping, rewrap/restore testing |
| **Trust store takeover** | Verifier public key gets replaced | Approval, key fingerprint, certificate/JWKS provenance |
| **Transport logging** | Secret appears in HTTP debug traces | No secret logging, restricted evidence refs |
| **Cross-tenant import** | Tenant B imports key into tenant A's namespace | Strong identity/resource scope, authorization |

### 3.2. Do Not Infer Security From an API Named "Secure Transfer"

An API named **ImportKeyMaterial** does not prove the system is secure. Reviewers need to know:

- Is the transmitted material plaintext, wrapped bytes, or a key block?
- Is the public wrapping key authenticated as belonging to the **right destination**?
- Does the wrapping algorithm fit the key type/size without downgrade?
- Does transport use TLS with identity validation?
- Is the import operation bound to **target key ID/version and authorization**?
- **Where** is the material unwrapped; is it exposed in application RAM?
- Does success create a **new version/key reference** or overwrite an old key?
- Does the provider restrict import key types/regions, origin/expiry, or re-import?
- Are there audit trails and rollback if destination import fails?

Without answers to these questions, you cannot claim "the key was distributed securely".

## 4. Importable Key Types and Risk Differences

### 4.1. Symmetric Keys: AES, DEK, and KEK

AES key material is typically a secret byte sequence of valid length for the AES profile. Yet receiving **exactly 32 bytes** does not prove it has 256 bits of entropy: it could come from a weak seed or already be exposed.

Evaluate:

- Entropy/CSPRNG source and generation timestamp.
- Key type, key length, use case, **DEK vs. KEK**.
- Destination's Encrypt, Decrypt, Wrap, Unwrap permissions.
- Whether raw material can be exported/re-imported.
- Key ID/version, ownership, data/backup dependencies.
- Nonce usage limits if the imported key was previously used with AES-GCM.

**Warning on nonce reuse:** When importing the **same AES-GCM key** into two services, both may independently generate nonces and accidentally **collide under the same key**. Importing identical material **does not automatically coordinate nonce strategies across replicas**. Especially for reused DEKs, define nonce allocation and usage bounds across all consumers.

### 4.2. KEKs and Root/Derivation Keys

Importing a KEK/root carries a large **blast radius** because one key can wrap or derive many DEKs. Require:

- Source provenance, escrow/recovery materials, and all copies.
- Key purpose separation: root/KEK must not encrypt data directly outside policy.
- Non-exportable policy at destination and Wrap/Unwrap/DeriveKey permissions.
- SoD/quorum/dual control for export/import.
- KMS/HSM attributes and post-import evidence.
- Dependency index: which wrapped DEKs or old ciphertext versions depend on this material?
- Destroy/suspend conditions if a source copy is compromised.

If an imported root key **was previously exposed**, placing a copy inside the target HSM does not make it secret again. You may need to generate a new root and re-derive/rekey affected data.

### 4.3. Private Signing Keys

Importing an Ed25519/ECDSA/RSA private signing key carries **identity spoofing** risk:

- Is moving the private signer across HSM partitions permitted?
- Does exporting from source violate non-exportability or certification requirements?
- Does the current public key/certificate actually match the private key after import?
- Is a Sign PCT/challenge tested under appropriate permissions?
- Do key purpose and allowed payloads/algorithms match?
- Are historical signatures, trust chains, certificate serial/key usages, and issuers maintained?
- Must identity/certificate be replaced or revoked if the source key is no longer secure?

**A signing pair returning Verify=true does not prove issuer identity** if the public key came from an untrusted source. Review both **private Sign access** and the **trusted verification key registry**.

### 4.4. HMAC Secrets

A legacy webhook system might import an HMAC key to continue verifying MAC tags. Unlike digital signatures, **any party holding the raw HMAC key can GenerateMac**. Consider whether the provider supports **GenerateMac and VerifyMac via API** without exporting secrets to verifiers when role separation is needed.

On import, define **old/new key IDs, acceptance windows for old tags, event timestamp/ID anti-replay, rate limits, and raw key copies**. HMAC has no public verification key in the asymmetric sense.

### 4.5. Asymmetric Public Keys and Certificates

**Public keys do not require confidentiality**, so importing them can be simpler than importing private keys. Yet **trusted origin** remains mandatory:

- RSA/EC/Ed25519 key parsed with exact algorithm, format, and parameters.
- Key accompanied by an authenticated certificate chain or registry entry.
- Fingerprint distributed via a trusted source, never solely via the payload being verified.
- Key usage/extended key usage, issuer/audience/hostname, and expiration verified per protocol.
- Revocation and rollover policies for public keys defined.
- Never allow attackers to specify **arbitrary URLs/JWKS** and treat fetched public keys as trusted.

### 4.6. Ephemeral Agreement/Session Keys

Typically, TLS 1.3 or X25519/ECDH ephemeral keys should be generated and used per an **approved protocol/key schedule**, never stored and re-imported as long-term keys. Transporting **session secrets** across systems can break **forward secrecy** expectations.

If a use case involves long-lived **PSK/shared secrets** to distribute, use an appropriate protocol/protection mechanism and account for replay, expiration, identity, and compromise blast radius. An **ECDH shared secret** does not become an AES key automatically without passing through an appropriate KDF/profile.

## 5. Key Import, BYOK, and Actual Control

**BYOK** means the organization controls or participates in generating key material and then imports it into the target service. It **does not automatically mean**:

- The provider cannot execute operations with the key.
- All secrets belong exclusively to the customer and never enter service RAM.
- The key can be immediately purged from all caches/backups.
- The source retains no copies after import.
- The target KMS supports equivalent reverse export or migration.
- An imported key is usable for every algorithm/tool.
- A "FIPS/HSM" claim covers the application and IAM as well.

### 5.1. Common Models

| Model | Where is the key generated? | Who executes operations? | Key risks/questions |
| --- | --- | --- | --- |
| **Provider-generated key** | Inside target KMS/HSM | Provider/KMS within offered boundary | Source control, privileges, recovery, and provider policy |
| **BYOK import into KMS** | Outside target KMS | Target KMS after import | Transfer path, source copies, expiry, re-import, and policy |
| **External key store / HYOK-like** | External key store per specific model | May require external key manager per operation | Availability/network/trust/dependency between two systems |
| **HSM-to-HSM secure migration** | Source HSM | Target HSM after approved transfer | Supported key blocks/wrapping domains, attestation, quorum |
| **Application key loading** | File/keystore/other provider | Application JVM/provider | Plaintext material in process, keystore passwords, host compromise |

Product names and exact support vary by provider; when designing, read the **official documentation for your exact KMS/HSM version**, rather than applying a single API sequence to all systems.

### 5.2. What Are the Limits of "Non-Exportable After Import"?

The target KMS/HSM may mark an imported key as **non-exportable**, meaning the **destination** blocks exporting material via its boundary APIs. However, if the source **already held the raw AES key** and still keeps backups, it can still be exposed at the source. Therefore:

1. Inventory everywhere the material existed during generation/export/import.
2. Verify access controls at source, temporary storage, and cleanup.
3. Decide whether source copies **must be retained per recovery policy** or destroyed under approval.
4. If keys must exist exclusively inside the target HSM from birth, **provider-generated non-exportable** or an appropriate secure generation workflow may fit better than raw-material BYOK.
5. Never use a destination non-exportable label to claim "the key never existed outside an HSM".

### 5.3. Re-Import and Expiry Can Cause Availability Loss

Some imported-material mechanisms use **expiring import tokens/wrapping keys**, key material expiration, or provider-specific **re-import** operations. Verify these parameters during design:

- Does token expiration affect **only the import operation** or the already-imported key material?
- Is **expiration** set on the material inside KMS?
- Does re-import require the **exact same key material**, key ID, or scheme?
- If material is purged from KMS while the app still holds ciphertexts, can it be recovered from source backups?
- Does the provider support desired import key types, key versions, and cross-region replication?
- Can origin/exportability be changed after creation?

**Do not assume imported keys persist forever in KMS.** Monitor key material expiration and recovery dependencies as a dedicated operational risk.

## 6. Phase 0: Deciding Whether to Import at All

Before touching key material, answer:

1. **Use case:** Why cannot a new key be generated at the destination? Is it to read legacy data or for governance?
2. **Data dependency:** Which ciphertexts, wrapped DEKs, signatures, or backups depend on the old key?
3. **Key type:** DEK, KEK, HMAC, signing, root, public verification, or certificate?
4. **Algorithm/length/usage:** Does destination support a compatible profile?
5. **Source custody:** Who holds the key, is export allowed, is there an HSM migration mechanism?
6. **Destination custody:** Who owns the target KMS key ID/account/region, and who can import or Sign/Decrypt?
7. **Transfer profile:** What are the approved wrapping scheme, recipient binding, and provenance?
8. **Lifecycle:** Is the key active, decrypt-only, verify-only, expired, revoked, or compromised?
9. **Rollback/recovery:** If import fails, can existing data still be read?
10. **Risk decision:** Does this create extra secret copies or widen the blast radius?

### 6.1. When to Choose Generate-and-Migrate

If a key cannot be exported or was compromised, instead of forcing raw material import, consider:

- Creating a **new KEK** in the target KMS.
- Opening data inside an **approved source boundary**.
- **Rewrapping DEKs** with the destination KEK without exposing plaintext keys beyond necessary boundaries.
- If the DEK is weak/exposed, generating a **new DEK and re-encrypting data**.
- Retaining the source key to restore legacy ciphertexts until migration completes, per policy.
- Verifying consistency and cutover before retirement.

**Never break a non-exportable key by exporting the private key against policy** just to reduce migration steps.

### 6.2. When Only Public Key Import Is Needed

If the goal is verifying webhooks or partner signatures, usually only an authenticated **public verification key or certificate** is needed. Do not ask partners to hand over their private signing key into your system.

The principle of **acquiring the least privilege/material required** applies right from the import decision stage.

## 7. Preparing Key Material: Provenance, Classification, and Validity

### 7.1. Generation Source Must Have Evidence

You cannot prove entropy simply by inspecting a byte sequence that "looks random". Collect:

- Key generation mechanism: approved HSM/provider/CSPRNG path.
- Algorithm, parameters, key length, and module version if required by policy.
- Creation timestamp and key ceremony/ticket references.
- Owner, custodian, and export authorizers.
- Key copy inventory and purpose of each copy.
- Original usage history if the key was already used.
- Key state, cryptoperiod, data dependencies, and compromise status.

**A 32-byte key may contain very little entropy** if derived from a timestamp or weak password. Importing and wrapping it with RSA-OAEP does not add entropy.

### 7.2. Format Validation by Key Class

| Key class | Structural conditions to check | Notes |
| --- | --- | --- |
| **AES** | 128/192/256-bit length per profile, usage, and origin | Never equate byte length with entropy |
| **HMAC** | Length/algorithm/entropy per profile and MAC semantics | Raw keys should not go to verify-only parties when APIs exist |
| **RSA public** | Modulus/exponent, SPKI X.509 encoding, params | Match OAEP/PSS purpose; reject arbitrary keys |
| **RSA private** | Private key format, matching public key, import policy | Non-exportable source may block export; avoid plaintext PEM |
| **EC public/private** | Named curve, point/domain validation, and pairwise consistency | Distinct across ECDSA/ECDH and X25519 |
| **Ed25519** | Named parameter set, public/private pair mapping | Do not use as X25519 key agreement |
| **X25519** | Key format, public input handling, and all-zero shared secret check | Do not treat shared secret directly as an AES key |
| **KEK/root** | Key type/purpose/length/custody and wrapping/derivation semantics | High blast radius, enforce SoD/quorum |
| **Wrapped key blob** | Wrapping profile, recipient ID, context, integrity | Never fall back to alternate unwrap modes on error |

### 7.3. Common Formats

- **SPKI / X.509 SubjectPublicKeyInfo:** standardized format representing public keys, typically read in JCA via `X509EncodedKeySpec`.
- **PKCS#8:** private key format; **unencrypted PKCS#8 DER is secret material**, not a secure transport mechanism.
- **Encrypted PKCS#8:** adds a protection layer to private keys per approved configuration; quality depends on password/KDF/algorithm.
- **PKCS#12:** container that can password-protect private keys/certificates; evaluate password protection and how it loads into processes.
- **PEM:** Base64 representation with headers/footers; **PEM itself does not encrypt**.
- **PKCS#11:** API for apps to use keys in tokens/HSMs; **not a file format for pasting raw keys**.
- **JWK/JWKS:** JSON key representation; many fields are public, yet **a JWK containing private parameters is a secret**.
- **KMS key blob/provider key block:** usually opaque and tied to provider/algorithm/target; never assume direct portability across providers.

**Remember to separate "format" from "protection"**: a valid PKCS#8/PEM private key can still exist in plaintext.

### 7.4. Key Check Value (KCV) Is Not a Security Certification

Some industries use a **KCV** or limited fingerprint to reconcile identical key material after transfer. However:

- KCV does not prove **entropy, provenance, recipient trust, or key usage**.
- KCV does not replace a MAC/digital signature protecting the full import message.
- KCV generation/length may leak information or fail to suit the key type; follow vetted profiles.
- Never invent `"KCV = a few bytes of AES-encrypting a zero block"` and treat it as complete cryptographic authentication proof.

Prefer **provider-verified integrity, signed attestation, trusted key IDs, and functional checks** per the import protocol. KCV, if used, is a supplementary signal, never the sole condition.

## 8. Phase 1: Identifying and Authenticating the Import Target

An extremely dangerous bug is wrapping a secret for the **wrong recipient's public key**. An attacker can swap the public wrapping key in a response, capture the wrapped blob, and decrypt it with their own private key.

### 8.1. Proving the Recipient Key Belongs to the Right KMS/HSM

Depending on the API, evidence sources can include:

- Pre-configured provider endpoints with TLS peer identity/certificate verification.
- Provider API returning **public wrapping key + import token** for a key-ID request.
- HSM or token certificate/attestation with verified signature and trust chain.
- Out-of-band approved **fingerprint** of the public wrapping key.
- Account/region/partition/key ID matched against the approved request, never taken from untrusted input.
- Freshness/expiration of the import token or challenge if supported by the provider.

**Never take a public key from an email, log, or partner request body** to wrap a DEK/KEK without trust binding. RSA-OAEP protects the secret **for whoever holds the corresponding private key**, so if the recipient public key belongs to an attacker, the math succeeds while security fails.

### 8.2. Binding the Import Request to the Exact Key Slot

Some KMS services require first:

1. Creating/registering the **target key resource** with appropriate origin/import mode.
2. Requesting a wrapping public key and import token for the **exact key ID**.
3. Wrapping the material with a provider-supported wrapping algorithm.
4. Submitting wrapped material, token, expiry option, and target key ID.
5. Inspecting key state/attributes after import.

This is a **conceptual model**, not the API contract of every cloud KMS. Some HSM platforms offer secure key block imports with different mechanics. Never copy field names verbatim or reuse key A's token to import into key B if prohibited by the vendor.

## 9. Phase 2: Wrapping the Key with the Right Algorithm

### 9.1. Why Key Wrapping Instead of Just Base64/TLS?

**Base64/PEM** is only encoding. Encoded data remains a secret if it contains a raw key. TLS protects the channel in transit, yet endpoints and loggers can still touch raw bytes.

An approved **wrapping protocol** limits the final recipient of the secret, protects blob integrity, and reduces exposure of material across intermediate systems. Still, if the source already held the plaintext key in memory, wrapping **does not erase the source copy**.

### 9.2. Common Options

| Mechanism | Purpose | What to evaluate |
| --- | --- | --- |
| **RSA-OAEP** | Wrap small secrets under recipient public key | Recipient trust, modulus/profile, hash/MGF1/label, payload size, token binding |
| **AES-KW** | Wrap key material using shared KEK | How KEK was distributed, key-wrap integrity, access control |
| **AES-KWP** | Wrap key material with padding | Right length/profile, distinguish from CBC/ECB padding |
| **AEAD (e.g., AES-GCM)** | Encrypt key bytes under KEK + AAD | Nonce uniqueness under KEK, tag verification, context binding |
| **HSM secure key block/protocol** | Import/export across boundaries with key usage/attributes | Supported mechanisms, approved wrapping domains, quorum, attestation |
| **Provider import API** | KMS accepts wrapped blob and token per policy | Specific provider's algorithm and key material constraints |

**Never treat the name "RSA" alone as sufficient:** encryption scheme, hash, MGF, label, key size, and provider API must align. **RSA-PSS is for signatures; RSA-OAEP is for encrypting/wrapping small payloads**—they are not interchangeable.

**RSA-OAEP does not authenticate the sender.** It protects key material for the holder of the target private key; sender identity and authority must be verified via independent **provenance, authenticated workflow, approval, and auditing**. Never treat unwrap success as proof that material came from an authorized key owner.

### 9.3. RSA-OAEP and the Input Size Formula

For an RSA modulus of length \(k\) bytes and OAEP using a hash output of length \(hLen\) bytes, plaintext length must satisfy:

\[
mLen \le k - 2hLen - 2.
\]

For example, RSA 3072-bit has \(k=384\) bytes and SHA-256 has \(hLen=32\) bytes, giving an OAEP limit of:

\[
mLen \le 384 - 64 - 2 = 318\ \text{bytes}.
\]

A raw 32-byte AES-256 key fits comfortably within this limit. **Never use RSA-OAEP to encrypt large files directly**; use envelope/hybrid encryption.

### 9.4. RSA-OAEP Imports Must Agree on Parameters

A common pitfall in Java/providers: the transformation name `OAEPWithSHA-256AndMGF1Padding` does not guarantee every provider uses the same **MGF1** hash. When defining a protocol, specify **digest, MGF digest, label/PSource, and key type** explicitly and match the target's exact documentation.

An illustrative profile:

~~~text
Recipient key: Verified RSA 3072-bit public encryption key
OAEP main digest: SHA-256
MGF: MGF1 with SHA-256
OAEP label: empty if required by approved protocol
Material: exact 32-byte AES-256 key in example
Recipient binding: trusted key ID + account/region + workflow import token
~~~

If the KMS requires a different profile, **you must use that exact profile** instead of forcing an illustrative snippet into a universal mechanism.

### 9.5. AEAD Wrapping Requires Two Separate Domains

If a KEK uses AES-GCM to wrap a DEK and the DEK uses AES-GCM to encrypt data:

~~~text
Key layer:
  KEK + nonceWrap + AADWrap -> wrappedDEK + tagWrap

Data layer:
  DEK + nonceData + AADData -> ciphertext + tagData
~~~

- **KEK and DEK are two distinct key materials.**
- Nonces at **each layer** must be unique under **that layer's own key**.
- `AADWrap` binds purpose, recipient, key class, tenant, or object/version per policy.
- `AADData` binds resource, tenant, and schema/purpose per use case.
- KMS encryption context is API-specific; **do not assume it equals `AADData`**.
- A valid tag does not prevent **replay/rollback** of an older valid wrapped blob.

### 9.6. Do Not Fall Back When Import Is Rejected

When OAEP unwrap/tag/key-block verification fails:

- Never try RSA PKCS#1 v1.5, ECB/CBC, or other modes just to "read it".
- Never accept an arbitrary key size and "pad with zero bytes".
- Never pull material from logs or other files to retry import without approval.
- Never destroy an existing key resource holding data when import fails.
- Log error code/audit metadata and place the blob in **controlled quarantine** if retention allows.

**Integrity failures must fail closed.** If legacy migration is needed, it must be a **separate workflow with scope, owner, and deadline**, not a fallback on security errors.

## 10. Phase 3: Executing Import and Verifying Target State

### 10.1. Conceptual KMS-Style BYOK Flow

~~~mermaid
sequenceDiagram
    participant O as Key owner / approver
    participant S as Source HSM / key custodian
    participant C as Import client
    participant K as Destination KMS / HSM
    participant A as Security auditor
    O->>C: Approved request + target key ID/profile
    C->>K: Request wrapping key / import parameters
    K-->>C: Wrapping public key + token + metadata
    C->>C: Authenticate destination / import params
    S->>C: Securely wrapped export workflow / approved material
    C->>C: Wrap raw key for authenticated destination
    C->>K: Import wrapped key + required token/context
    K->>K: Validate token, target, algorithm, key attributes
    K-->>C: Import status + key reference
    C->>K: Describe attributes / allowed operations / key state
    K-->>C: Key metadata and status
    C->>A: Evidence: key refs, events, not raw material
    O->>A: Approval / ownership / recovery plan
    Note over C,K: Production implementation may keep key material inside approved HSM boundaries
~~~

**Note:** In some HSM-to-HSM workflows, the source can wrap material **directly** for the destination's import wrapping key, so the application never sees the raw key. In other BYOK models, a source client temporarily holds the plaintext key to wrap it; this risk must be evaluated rather than hidden behind a diagram implying "everything stays safe inside the HSM".

### 10.2. Specific Steps

**Step 1 — Create/prepare target resource.** Identify target key ID or import slot, key spec/usage, origin, account/region, and approval. Verify destination supports importing that material type.

**Step 2 — Obtain trusted wrapping parameters.** Fetch recipient public key/token/algorithm per provider, verifying TLS/identity source, binding to target, and expiration. If the wrapping key cannot be authenticated, **stop**.

**Step 3 — Export or prepare material at source.** Only if permitted by policy, use HSM secure wrapping/key ceremony or an authorized export path. Never place raw keys in chat, email, clipboard, tickets, or long-lived CI variables.

**Step 4 — Wrap for destination.** Use a supported mechanism with exact OAEP/AES-KW/secure key block profile. Never switch algorithms based on feedback from an untrusted blob.

**Step 5 — Import inside destination boundary.** Send wrapped payload and mandatory parameters/tokens. Monitor errors and audit without retrying by exporting plaintext keys elsewhere.

**Step 6 — Verify actual material/attributes.** Inspect key state, algorithm, origin, exportability, allowed operations, imported material expiry, key reference, and region. When appropriate, perform a **functional test or pairwise consistency** within permitted scope.

**Step 7 — Register and approve activation.** Record inventory, owner/custodian, cryptoperiod, recovery/re-import obligations, IAM scope, and evidence.

**Step 8 — Controlled cutover.** Allow new workloads to use the key only after acceptance. For legacy data, test decrypt/verify/unwrap with exact key versions; do not retire the source prematurely.

### 10.3. When Receiving "Import Succeeded"

A success response only indicates the provider accepted an operation within its API scope. It **does not automatically confirm**:

- The material came from a good CSPRNG or was never exposed.
- The imported key matches the business purpose across the whole system.
- Exportability fields behave as expected.
- IAM grants are restricted only to necessary principals.
- A reliable recovery copy exists for expiry/region loss.
- Legacy ciphertexts use this exact key material.
- Public verification identities are authenticated.
- Copies at the source have been properly managed/deleted.

You need **post-import acceptance**, not just checking an exit code or HTTP 200.

### 10.4. Do Not Overwrite Active State with Reckless Re-Imports

For a key already ACTIVE or holding historical data, a second import might create a **new version**, **write to a target slot**, or **be rejected by the provider**. Never assume re-import always "replaces the key material of the current key ID" without impacting ciphertexts. Verify exact provider semantics and backup/rollback behavior.

## 11. Java 17 Example: Importing an AES-256 Key via RSA-OAEP with an Authenticated Recipient

### 11.1. Illustrative Problem

Suppose a **Source** generated an AES-256 key for educational demonstration. The **Destination** holds an RSA 3072-bit **transport/wrapping key pair** to receive key material. Source must:

1. Obtain the destination's public key from a trusted source.
2. Verify the **SHA-256 fingerprint** against a value approved over a trusted channel.
3. Verify RSA modulus size and import target ID.
4. Use **RSA-OAEP with SHA-256 + MGF1(SHA-256)** to wrap the 32-byte AES key.
5. Destination uses its corresponding private key to unwrap and verify size.
6. Test **AES-GCM encrypt/decrypt** with the key before/after transfer.
7. Modifying the wrapped blob or using another recipient's private key must **fail to import**.
8. Never print raw keys and best-effort zeroize temporary byte arrays.

**Purpose:** Demonstrates recipient-authenticated transport at the **key material** level and functional checks. This example **is not a KMS/HSM SDK**, does not implement real issuer certificate validation, nor production approval/audit workflows. Furthermore, the source AES key is an exportable local key, **not a non-exportable KEK**.

### 11.2. Complete Source Code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import javax.crypto.spec.SecretKeySpec;

public final class KeyImportDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private static final String TARGET_ID = "destination-import-key-1";
    private static final String PURPOSE = "demo-aes-dek";
    private static final int AES_BYTES = 32;
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    record ImportPacket(
            String targetId,
            String purpose,
            byte[] wrappedMaterial) {}

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new SecurityException(message);
        }
    }

    private static KeyPair createRecipientKeyPair() throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, RANDOM);
        return generator.generateKeyPair();
    }

    private static SecretKey newAesKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    private static byte[] sha256(byte[] input) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(input);
    }

    // Demo: fingerprint comes from trusted local registration.
    // Production: pin/fetch fingerprint via an independent trusted source
    // and verify certificate/attestation/import token per provider.
    private static PublicKey validatedRecipientKey(
            byte[] receivedSpkiDer,
            byte[] trustedFingerprint) throws Exception {

        byte[] actual = sha256(receivedSpkiDer);
        require(MessageDigest.isEqual(
                actual, trustedFingerprint),
            "Recipient wrapping public key is not trusted");

        PublicKey parsed = KeyFactory.getInstance("RSA")
            .generatePublic(new X509EncodedKeySpec(receivedSpkiDer));

        require(parsed instanceof RSAPublicKey,
            "Expected an RSA wrapping public key");
        RSAPublicKey rsaKey = (RSAPublicKey) parsed;
        require(rsaKey.getModulus().bitLength() >= 3072,
            "RSA wrapping key is below the approved size");
        return rsaKey;
    }

    // Bind OAEP label to the intended target and purpose in DEMO.
    // Real KMS imports often require an exact provider-specified
    // OAEP label; never invent a label for a real provider.
    private static OAEPParameterSpec oaepParams(
            String targetId, String purpose) {

        String label = "key-import-demo-v1|" +
            targetId + "|" + purpose;

        return new OAEPParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
            new PSource.PSpecified(
                label.getBytes(StandardCharsets.UTF_8)));
    }

    private static ImportPacket wrapForDestination(
            SecretKey sourceAesKey,
            PublicKey trustedRecipient,
            String targetId,
            String purpose) throws Exception {

        require(TARGET_ID.equals(targetId)
                && PURPOSE.equals(purpose),
            "Unapproved import target or purpose");
        require("AES".equalsIgnoreCase(
                sourceAesKey.getAlgorithm()),
            "Only AES source keys are allowed");

        // getEncoded is only for the demo's exportable key.
        // Never export raw keys from HSM/KeyStore when forbidden by policy.
        byte[] material = sourceAesKey.getEncoded();
        require(material != null,
            "Demo source key material is not exportable");

        try {
            require(material.length == AES_BYTES,
                "Demo requires AES-256 source material");
            Cipher transport = Cipher.getInstance(
                "RSA/ECB/OAEPPadding");
            transport.init(
                Cipher.ENCRYPT_MODE, trustedRecipient,
                oaepParams(targetId, purpose), RANDOM);

            byte[] wrapped = transport.doFinal(material);
            return new ImportPacket(targetId, purpose, wrapped);
        } finally {
            Arrays.fill(material, (byte) 0);
        }
    }

    private static SecretKey importAtDestination(
            ImportPacket packet,
            java.security.PrivateKey destinationPrivate,
            String approvedTarget,
            String approvedPurpose) throws Exception {

        require(packet != null
                && approvedTarget.equals(packet.targetId())
                && approvedPurpose.equals(packet.purpose()),
            "Import target/purpose mismatch");
        require(packet.wrappedMaterial() != null,
            "Missing wrapped material");

        Cipher transport = Cipher.getInstance(
            "RSA/ECB/OAEPPadding");
        transport.init(
            Cipher.DECRYPT_MODE, destinationPrivate,
            oaepParams(approvedTarget, approvedPurpose));

        byte[] material = transport.doFinal(
            packet.wrappedMaterial());

        try {
            require(material.length == AES_BYTES,
                "Imported key is not AES-256 material");

            // Local demo: SecretKeySpec copies raw key bytes.
            // Production HSM should import inside its boundary.
            return new SecretKeySpec(material, "AES");
        } finally {
            Arrays.fill(material, (byte) 0);
        }
    }

    private static byte[] nonce() {
        byte[] bytes = new byte[GCM_NONCE_BYTES];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    private static byte[] encryptTestData(
            SecretKey key, byte[] plaintext,
            byte[] iv, byte[] aad) throws Exception {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    private static byte[] decryptTestData(
            SecretKey key, byte[] ciphertextWithTag,
            byte[] iv, byte[] aad) throws Exception {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextWithTag);
    }

    public static void main(String[] args) throws Exception {
        // Two identities simulated in the same process for demo.
        // In reality they belong to two different security boundaries.
        KeyPair destination = createRecipientKeyPair();
        KeyPair unrelated = createRecipientKeyPair();
        SecretKey sourceKey = newAesKey();

        // Trusted fingerprint registered directly from the key
        // authorized by destination into the registry.
        byte[] destinationSpki =
            destination.getPublic().getEncoded();
        byte[] trustedFingerprint = sha256(destinationSpki);

        PublicKey trustedPublic = validatedRecipientKey(
            destinationSpki, trustedFingerprint);

        ImportPacket packet = wrapForDestination(
            sourceKey, trustedPublic, TARGET_ID, PURPOSE);

        SecretKey imported = importAtDestination(
            packet, destination.getPrivate(), TARGET_ID, PURPOSE);

        byte[] message =
            "public-demo-message-not-sensitive"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad = "demo|tenant-A|file-41"
            .getBytes(StandardCharsets.UTF_8);
        byte[] iv = nonce();

        byte[] ciphertext = encryptTestData(
            sourceKey, message, iv, aad);
        byte[] recovered = decryptTestData(
            imported, ciphertext, iv, aad);
        require(MessageDigest.isEqual(message, recovered),
            "Import did not preserve AES key functionality");

        System.out.println("Trusted recipient check: PASS");
        System.out.println("RSA-OAEP key import: PASS");
        System.out.println("AES-GCM test after import: PASS");

        // Negative test: holder of a DIFFERENT private key cannot unwrap.
        try {
            importAtDestination(packet, unrelated.getPrivate(),
                TARGET_ID, PURPOSE);
            throw new AssertionError(
                "Unrelated recipient decrypted the wrapped key");
        } catch (GeneralSecurityException expected) {
            System.out.println("Wrong recipient private key: REJECTED");
        }

        // Negative test: modifying RSA-OAEP ciphertext is rejected.
        byte[] tampered = packet.wrappedMaterial().clone();
        tampered[tampered.length - 1] ^= 1;
        ImportPacket modified =
            new ImportPacket(TARGET_ID, PURPOSE, tampered);

        try {
            importAtDestination(modified, destination.getPrivate(),
                TARGET_ID, PURPOSE);
            throw new AssertionError("Tampered key was imported");
        } catch (GeneralSecurityException expected) {
            System.out.println("Tampered wrapped key: REJECTED");
        }

        // Negative test: wrong target is rejected before unwrapping.
        try {
            importAtDestination(packet, destination.getPrivate(),
                "some-other-import-key", PURPOSE);
            throw new AssertionError("Wrong target was accepted");
        } catch (SecurityException expected) {
            System.out.println("Wrong target ID: REJECTED");
        }

        // Never log raw AES key or RSA private key.
    }
}
~~~

Expected output:

~~~text
Trusted recipient check: PASS
RSA-OAEP key import: PASS
AES-GCM test after import: PASS
Wrong recipient private key: REJECTED
Tampered wrapped key: REJECTED
Wrong target ID: REJECTED
~~~

### 11.3. Properties Demonstrated by the Example

1. **SPKI X.509** is parsed into an RSA public key via JCA.
2. **Fingerprint** is verified before using the recipient public key.
3. 3072-bit RSA is used to transport a **32-byte AES-256 key**, not to encrypt files.
4. **Both OAEP main hash and MGF1 hash** are explicitly specified as SHA-256 via `OAEPParameterSpec`.
5. **OAEP label** binds target/purpose within the demo scope; do not invent this label for real KMS imports.
6. **Recipient private key** must match the trusted public key.
7. Destination checks material length before constructing `SecretKeySpec`.
8. AES-GCM sanity test confirms the imported secret matches the pre-import secret.
9. Wrong recipient, wrong target ID, and tampered wrapped ciphertext are all rejected.
10. No need to export the RSA private key or print raw AES material for testing.
11. Temporary raw `byte[]` arrays are cleared **best-effort**, though JCA/providers may retain copies.
12. The import path does not automatically grant IAM rights to use the AES key to all callers.

### 11.4. What the Example Absolutely Does Not Prove

- **No real remote trust enrollment:** the trusted fingerprint in `main` is generated from a keypair in the same JVM. Production must fetch pins/certificates/attestation from a **configured trusted source**; taking both fingerprint and public key from the same untrusted request and comparing them has zero authentication value.
- **No KMS import token or key state:** does not bind tokens, expiration, account, region, provider key resource, or import quotas.
- **No HSM boundary:** plaintext AES key exists in RAM at source and destination; same-JVM source/destination is a simulation only.
- **Does not prove entropy:** SHA-256 fingerprint and OAEP only check/wrap data; the AES key still needs a trusted CSPRNG source.
- **No provider audit/approval:** does not record owner/custodian, IAM, SoD, recovery, expiry, or incident logs.
- **Does not check whether source material was previously exposed.**
- **No state replay/copy tracking** for multiple imports of the same material.
- **Does not prove the AES key is non-exportable after import.**
- **Does not verify nonce uniqueness across applications sharing the same AES key**; the sanity test creates only one nonce.
- **Does not prove data cipher validity across all historical data**; tests only one benign message.
- **Does not guarantee complete key erasure from heap/native memory**.
- **Does not apply HSM-specific key block formats, PKCS#11 imports, or real BYOK SDKs**.

If the target key must be **non-exportable**, real products usually need **HSM/KMS-native ImportKey/UnwrapKey** inside the boundary, rather than constructing `SecretKeySpec` from raw bytes as in the demo.

## 12. Java KeyStore, PKCS#11, and Certificate Import: Using the Right Abstraction Layer

### 12.1. Importing a Public Key with JCA

An RSA public key in **SubjectPublicKeyInfo DER** form can be parsed via:

~~~java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// SPKI DER bytes obtained from a trusted source.
// Valid structural parsing does not mean trusted identity.
PublicKey publicKey = KeyFactory.getInstance("RSA")
    .generatePublic(new X509EncodedKeySpec(trustedSpkiDer));
~~~

**Do not skip trust binding.** If certificate chain, hostname/issuer/usage validation is required, use **PKI/X.509 validation appropriate for the use case**. Parsing a key with `KeyFactory` **does not validate a CA/certificate**.

### 12.2. When Using KeyStore

JCA `KeyStore` provides an abstraction for keys/certificates, using **PKCS12** or HSM-backed providers. However:

- **PKCS#12** is a container; password protection depends on algorithm/PBE and secret handling.
- An **encrypted private key** cannot be considered secure if the password is stored hardcoded alongside the file.
- **Unencrypted PKCS#8 DER** holds plaintext private key material; never put it in a source repository.
- Importing a private key into a **software KeyStore** can place it in RAM/application process; it does not mean the key is non-exportable.
- Certificates in a KeyStore require explicit trust/issuer policies: a self-signed cert "added to the trust store" can become an application trust anchor.

**Do not assume every KeyStore in Java is an HSM.** Choose the provider and verify actual key handles/attributes per environment.

### 12.3. PKCS#11

**PKCS#11** defines an interface to cryptographic tokens/HSMs. With a PKCS#11-capable JCA provider, applications can use **key handles** to call Sign/Decrypt/Unwrap without raw key bytes.

However:

- Provider setup and token/PIN/session handling are **vendor- and environment-specific**.
- Permitted import/wrap mechanisms depend on the HSM's mechanism list and key attributes.
- A non-extractable key **cannot magically become extractable** by calling `getEncoded()`.
- HSMs may require **dual control/quorum** or secure key block formats.
- Never place HSM PINs/credentials in Java source, logs, or test fixtures.
- Review permissions for object creation, import/wrap/unwrap, export, destroy, and auditing.

**PKCS#11 is an interface**, not a single standard guaranteeing every key type can be imported into every HSM with the same command.

### 12.4. Imported Private Keys Used for Signing

For private signing keys, post-import may require a **pairwise consistency check**:

~~~text
Destination HSM private Sign(test challenge)
          |
          v
Trusted public verification key + Verify(signature)
          |
          +-- PASS -> valid key pair within operation scope
          +-- FAIL -> investigate alias/version/format/provider
~~~

**PCT does not prove the public key belongs to a partner's identity** and does not measure entropy. Key certificate/trust distribution must be approved separately.

## 13. Post-Import Acceptance Gates: Do Not Auto-Activate Newly Imported Keys

### 13.1. Six Check Categories

~~~mermaid
flowchart TD
    A["Provider import reports success"] --> P{"Policy/profile valid?"}
    P -->|No| Q["Quarantine + finding"]
    P -->|Yes| O{"Origin/provenance and transport evidence?"}
    O -->|No| Q
    O -->|Yes| T{"Key attributes/usage/exportability valid?"}
    T -->|No| Q
    T -->|Yes| F{"Functional check/PCT appropriate?"}
    F -->|No| Q
    F -->|Yes| IAM{"IAM/owner/custodian/recovery complete?"}
    IAM -->|No| Q
    IAM -->|Yes| E{"Audit evidence + approval?"}
    E -->|No| Q
    E -->|Yes| ACT["Activate for approved workload"]
~~~

| Gate | Passing criteria | Example evidence |
| --- | --- | --- |
| **Policy** | Key type/algorithm/size/purpose permitted | Approved import request, policy version |
| **Provenance/transport** | Source, recipient, wrapping/token, and integrity trustworthy | Attestation/custody record, provider logs |
| **Attributes** | Key ID/version, origin, exportability, usage/state accurate | DescribeKey/HSM object metadata |
| **Function** | Exact material or pairwise operation fits use case | Wrapped test DEK, challenge signature, test decrypt |
| **Governance** | Owner, custodian, least-privilege IAM, expiration/recovery | Inventory, effective grants, recovery plan |
| **Approval/audit** | Provenance evidence, authorized approvers | Audit event, change ticket, immutable manifest |

**Successful key import does not automatically move the key to ACTIVE at the business layer.** Even if the target KMS creates keys in an Enabled state, application/KMS policies must restrict production access until all gates pass.

### 13.2. Functional Checks by Key Type

| Key type | Potentially appropriate test | What must NOT be inferred |
| --- | --- | --- |
| **Imported AES DEK** | Decrypt a test ciphertext from source or controlled test challenge | Does not prove entropy or absence of source copies |
| **Imported KEK** | Unwrap a **test wrapped DEK** prepared per provider/profile | Does not prove all backups will restore |
| **HMAC secret** | Verify test MAC, reject modified message | Does not prove only the verifier holds the key |
| **Private Ed25519/RSA signing key** | Sign challenge and Verify with trusted public mapping | Does not prove signer trust solely from Verify=true |
| **Public verification key** | Parse/profile/trust chain and test signature from right source | Should not need or import the private key |
| **Root/derivation key** | HSM/provider attestation and allowed DeriveKey test where appropriate | Should not export master secret to test |
| **X25519 static key** | Provider key agreement check in approved test | Does not replace peer authentication/protocol review |

Not every provider supports testing raw operations before activation. When mandatory evidence is unavailable, record **NOT_EVALUATED/INSUFFICIENT_EVIDENCE**, never mark PASS just to make reports look clean.

### 13.3. Distinguishing KMS Key State from Business Readiness

Example:

~~~text
KMS key state        = ENABLED
Application registry = PENDING_VALIDATION
IAM production       = DENY import target pending approval

After acceptance:
KMS key state        = ENABLED
Application registry = ACTIVE
IAM production       = ALLOW exact key/action/context
~~~

This is an **architectural pattern**, not universal state names across all KMS products. Ensure applications cannot bypass the registry by calling KMS directly using overly broad credentials.

## 14. IAM, Dual Control, and Responsibilities During Import

### 14.1. Separating Proposer, Exporter, and Importer

| Role | Responsibilities | Permissions they should not hold automatically |
| --- | --- | --- |
| **Key owner** | Approves purpose, target, cryptoperiod, and risk | Raw secrets or permission to import any key |
| **Source custodian** | Manages source material, export/wrapping ceremony, audit | Permission to Decrypt all data at destination |
| **Destination custodian** | Creates target resource, imports per runbook, backup/recovery | Self-accept risk or read all plaintext |
| **KMS/HSM administrator** | Configures key policy, key state, and IAM per approval | Self-grant Decrypt/Sign and delete logs |
| **Application owner** | Defines workloads and required permissions, tests use cases | Arbitrarily swap private keys/trust |
| **Security reviewer** | Vets provenance, transport, attributes, IAM | Holding raw keys |
| **Risk/exception approver** | Accepts scoped/expiring exceptions | Bypassing audit or breaking non-exportable rules |
| **Auditor** | Verifies independent evidence and closure | Direct Import/Export if unnecessary |

### 14.2. Separation of Duties (SoD)

Dangerous combinations:

- **Export raw KEK + Import + self-approve.**
- **Import private signer + modify public trust registry + arbitrary Sign.**
- **Create/UpdateGrant + Decrypt imported key + delete audit logs.**
- **Destroy source key + break recovery backups + mark migration complete.**
- **Administer keys while acting as sole approver of exceptions.**

For critical root/KEK/signing keys, require **two-person control, split knowledge, M-of-N quorum, protected key ceremonies, and independent verification** per HSM design. **Dual approval** (splitting decision authority) is not automatically equivalent to **split knowledge** (splitting material/secret reconstruction capability).

### 14.3. Import Permission and Usage Permission Are Distinct

A workload needing only Encrypt/GenerateDataKey may not need ImportKeyMaterial or Unwrap on all historical DEKs. Conversely, someone authorized to import should not automatically gain Sign/Decrypt rights under that key.

Review effective permissions including identity policies, resource key policies, assumed roles, cross-account grants, session policies, and administrative escalation paths per provider.

### 14.4. KMS Encryption Context Does Not Replace Business Authorization

If importing a KEK for tenant A and subsequently Unwrapping DEKs:

- Key policy must restrict **principal/key/action**.
- Wrapping context/AAD must bind **purpose, tenant, and environment** per provider.
- Application still authenticates **principal–tenant–object** before calling KMS.
- Data ciphertext can use dedicated **data AAD** to bind objects.
- Callers must never take tenant from untrusted headers and assume authorization.

**Importing the right key into the right KMS does not make every subsequent use case safe automatically.**

## 15. Lifecycle of Imported Material: Expiration, Re-Import, Rotation, Destruction

### 15.1. Key Lifecycle Does Not Reset to Zero

A key that already existed at the source carries **age, usage history, cryptoperiod, and compromise history**. Importing does not turn it into "new cryptographic key material" with a brand-new lifecycle.

Example:

~~~text
2025: AES KEK-v1 generated in source HSM
2025–2026: KEK-v1 wraps new data per cryptoperiod
2026: Same material imported into destination KMS
2026: Destination continues Unwrapping legacy DEKs
2027: Migration complete, old KEK can retire/destroy
~~~

In this example, the import year **does not become the material's creation date** to extend its cryptoperiod. Record both **original generation time** and **destination import time**, where verifiable.

### 15.2. Imported Material Expiry Differs from Wrapping Token Expiry

Some providers enforce two expirations:

- **Wrapping key/import token expiry:** how long **an import request** can use those wrapping parameters.
- **Imported key material expiration:** when **imported material** becomes disabled/deleted per service configuration.

The two deadlines are not the same. If imported material expires in KMS while ciphertexts still depend on it, **Unwrap/Decrypt may fail** even though encrypted data remains intact.

Questions to answer:

1. Which expiry options does the provider support?
2. Can it be extended or re-imported, and which material is needed?
3. Is backup material still secure and properly permissioned?
4. On re-import, do key ID/alias/version change?
5. If source was destroyed, does a valid recovery path still exist?
6. Are there pre-expiry alerts, deletion locks, and restore tests?

Do not infer provider behavior from a field named `"expiresAt"` in unofficial documentation.

### 15.3. Import, Rewrap, and Re-Encrypt After Migration

~~~text
Case A — Import same KEK material:
    Old wrapped DEKs can continue to be opened if formats/providers
    are compatible and key references/attributes map properly.

Case B — Create new destination KEK:
    Unwrap old DEKs at source, Wrap again under destination KEK.
    Data ciphertext can remain unchanged -> rewrap.

Case C — DEK material exposed/weak:
    Create new DEK, Decrypt + Encrypt data into new ciphertext.
    -> re-encrypt.

Case D — Non-exportable private signing key:
    Create destination signing key and update trust/cert/verification
    per policy, instead of forcing source private key export.
~~~

Do not confuse **changing a KEK** with **changing a DEK**. Rewrapping the same DEK does not remediate an exposed raw DEK.

### 15.4. Rule Against Destroying the Source Too Early

Before a source KEK/private key is destroyed:

- Inventory remaining dependent data/signatures/backups.
- Verify key material actually transferred and **provider compatibility**.
- Run decrypt/verify/unwrap tests on representative samples.
- Test **restoring** from retained backups, including wrapped DEKs, nonces/tags/AAD, and context.
- Ensure rollback/cutover, concurrent writers, and key mappings are error-free.
- Obtain owner/custodian approval and independent audit.
- Destroy only after zero dependencies remain or approved recovery exists.

**An encrypted backup with a valid checksum is unusable if the key to unwrap its DEK is lost.**

## 16. Importing a KEK in Envelope Encryption

A common scenario is moving an **old KEK** into a new KMS to continue reading historical DEKs.

~~~mermaid
flowchart TD
    DATA["Old AES-GCM ciphertext"] --> PACKAGE["Envelope: nonce/tag/AAD + wrappedDEK + old KEK ref"]
    KOLD["Old KEK material at source"] --> IMPORT["Approved secure key import/migration"]
    IMPORT --> KNEW["Destination KMS key / key reference"]
    PACKAGE --> RESOLVE["Trusted mapping old ref -> destination key"]
    KNEW --> UN["KMS Unwrap old wrapped DEK if compatible"]
    RESOLVE --> UN
    UN --> DEK["DEK inside authorized boundary"]
    DEK --> READ["AES-GCM Decrypt + expected AAD"]
    READ --> VALID["Authenticated plaintext only"]
~~~

### 16.1. Compatibility Does Not Automatically Follow From Identical Key Bytes

To unwrap an old blob, you need:

- **Exact KEK material** or a valid migration path.
- **Exact wrapping algorithm**, IV/nonce/tag, padding/label, or provider-specific format.
- **Exact key ID/version mapping** and encryption context.
- **Proper key permissions and key state**.
- **Exact key attributes/purpose** for Unwrap.
- Sufficient metadata to reconstruct the exact context.
- Input controls preventing untrusted blobs from picking keys arbitrarily.

A blob created by provider A may be **opaque/provider-specific**, and might not unwrap in provider B just by importing the same raw KEK bytes. Sometimes you must **Unwrap at source and Wrap at destination** under an approved workflow rather than importing raw bytes.

### 16.2. Rewrap Can Avoid Importing a Raw KEK

If the source HSM blocks exporting roots/KEKs, a solution can be:

1. Source HSM **Unwraps the DEK** inside an authorized boundary.
2. Transfer the DEK to destination via secure key transfer or an approved rewrap path.
3. Destination KMS **Wraps the DEK** under a new KEK.
4. Update envelope metadata consistently.
5. Keep data ciphertext/nonce/tag unchanged.
6. Verify Decrypt capability and backup/rollback.

This remains a **key distribution workflow for DEKs**, while avoiding forcing export of a non-exportable source KEK. Never assume every pair of HSMs can transfer DEKs without exposing plaintext in between; verify the actual design.

### 16.3. Protecting Multi-Tenant Data

A shared KEK can wrap DEKs for multiple tenants. Importing it into a new KMS **does not automatically create tenant isolation**. Consider:

- Per-tenant KEKs or IAM-bound key scopes where required by the threat model.
- Business authorization `principal→tenant→object`.
- Trusted mapping from envelopes to key resources.
- Per-tenant/object context/AAD.
- Auditing Decrypt/Unwrap usage and rate limits.
- Never caching plaintext DEKs across tenants without isolation.

**KMS encryption context, AES-GCM data AAD, and IAM/business authorization are three complementary controls, not substitutes for one another.**

## 17. Auditing and Key Inventory After Import

### 17.1. Illustrative Key Inventory Record

~~~yaml
keyId: imported-billing-kek-example
keyClass: KEK
service: billing
environment: production
sourceOrigin: EXTERNAL_APPROVED_HSM
sourceKeyRef: "source-hsm://opaque-key-reference"
originalGenerationRef: "evidence://source-creation"
destinationProviderRef: "kms://account/region/imported-key"
destinationImportTime: "2026-11-28T03:00:00Z"
materialOriginType: EXTERNAL_IMPORT
approvedAlgorithmProfile: approved-kek-profile-v2
purpose: wrap-legacy-billing-deks
currentUse: UNWRAP_LEGACY_ONLY
nonExportableAtDestination: true
ownerRole: billing-platform
sourceCustodianRole: crypto-operations-source
destinationCustodianRole: crypto-operations-destination
importApprovalRef: "change://key-import-approved"
transportEvidenceRef: "evidence://wrapped-transfer-record"
keyAttributesEvidenceRef: "evidence://destination-attributes"
functionalEvidenceRef: "evidence://legacy-unwrap-test"
materialExpiryRef: "policy://imported-material-expiry"
recoveryPolicyRef: "policy://imported-key-recovery"
dependentDataIndexRef: "inventory://wrapped-dek-index"
status: PENDING_APPROVAL
~~~

This is **hypothetical metadata**. Never put **raw AES/KEK/DEK, private signing keys, HMAC secrets, HSM recovery shares, passwords, or usable secret import tokens** into the inventory.

### 17.2. Evidence Manifest for an Import

| Event | Evidence to retain per permissions |
| --- | --- |
| Request/approval | Key class, purpose, target ID, policy version, owner |
| Source generation/ownership | Source key reference, custody, provider/health evidence |
| Export/wrapping ceremony | Who/when/approved mechanism, transport profile |
| Recipient wrapping key | Trusted fingerprint/attestation, target, token expiry metadata |
| Import API call | Actor, target key ID, environment, success/error, request ID |
| Post-import attributes | Algorithm/size/usage/exportability/origin/state |
| PCT/functional test | Test ID/result on synthetic data, no raw keys |
| IAM grants | Effective access snapshot, approver, least privilege |
| Backup/recovery | Source copies, expiry monitoring, restore-test outcome |
| Activation/cutover | Policy decision, workload routing, rollback plan |
| Revoke/destroy | Dependency check, approval, and destruction evidence |

### 17.3. Do Not Leak Keys Trying to Prove "We Imported Properly"

Never attach:

- Unencrypted PEM/PKCS#8 private key files to tickets.
- Log lines containing hex/base64 AES KEKs.
- Live usable import tokens and authentication credentials.
- Certificate private keys or HSM recovery shares.
- JVM memory dumps containing raw DEKs/KEKs.
- Plaintext data to prove Decrypt succeeded.
- ECDH shared secrets or session traffic keys.

Instead use **opaque key references, provider signed/immutable audits, key attributes, test identifiers, redacted metadata, approvals, and evidence integrity**.

A **Key Check Value** or hash/fingerprint, if used, must follow an appropriate scheme, does not replace provenance evidence, and must not disclose excessive information.

### 17.4. Post-Import Events That Must Trigger Alerts

- Import into an account/region/partition outside policy.
- Broad Decrypt/Unwrap/Sign grants added when key becomes ACTIVE.
- Imported material or import token nearing expiration.
- Key ID/alias target changed without approval.
- Source key still has raw copies in unmanaged locations.
- Sudden Decrypt/Unwrap volume spikes after migration.
- Legacy wrapped DEKs failing to unwrap on restore.
- Provider key state moving to DISABLED/PENDING_DELETION unexpectedly.
- Unauthorized modifications to public signing/verification key registries.
- Re-import, export, destruction, or key material deletion outside change windows.

**Key import must come with lifecycle monitoring**, not end the first time the provider reports success.

## 18. Failed Imports or Suspected Key Exposure: How to Respond?

### 18.1. Triage Failure Before Retrying

~~~mermaid
flowchart TD
    F["Import failure / suspicious event"] --> B["Stop activation + preserve metadata/audit"]
    B --> D{"Issue category?"}
    D -->|"Wrong algorithm/size/format"| FORMAT["Check approved profile; reject invalid material"]
    D -->|"OAEP/tag/recipient mismatch"| TRANS["Check trusted recipient, token, wrapping params"]
    D -->|"IAM/approval mismatch"| IAM["Restrict grants, verify role and target"]
    D -->|"Material expired / lost"| REC["Recovery and re-import feasibility assessment"]
    D -->|"Suspected key exposure"| INC["Immediate incident response + scope assessment"]
    FORMAT --> Q["Quarantine until independent review"]
    TRANS --> Q
    IAM --> Q
    REC --> Q
    INC --> Q
    Q --> R{"Approved safe remediation?"}
    R -->|"Yes"| RET["New trusted wrapping params / re-import / migrate"]
    R -->|"No"| HOLD["Remain disabled; escalate and protect dependent data"]
    RET --> TEST["Revalidate key, IAM, restore, audit"]
    TEST --> A{"All gates pass?"}
    A -->|"Yes"| ACTIVE["Controlled activation"]
    A -->|"No"| HOLD
~~~

A failed import operation **does not automatically mean material was exposed**, nor does it prove no incident occurred. Gather evidence before deciding:

- **Key mismatch:** may stem from wrong wrapping public key, OAEP params/label, import token, or key material.
- **Expired token:** may simply require requesting fresh wrapping parameters; does not automatically imply raw key compromise.
- **Unsupported key type:** cannot be fixed by renaming labels; must select an approved mechanism/provider.
- **BadPadding/AEAD tag failure:** inspect blob integrity/recipient binding; never fall back to insecure padding.
- **Wrong account/region:** quarantine the key at the wrong target, check IAM, and inventory any existing copies.
- **Source secret unexpectedly visible:** treat as potential key material compromise; respond, rekey/re-encrypt.
- **Re-import rejected:** check provider constraints, source backups, key ID/versions, and recovery workflow.
- **Post-import data decrypt failure:** may be wrong key material, envelope format, AAD/context, nonce/tag, or wrong key mapping.

### 18.2. What NOT to Do When Import Fails

Never:

1. Try sending the **raw key directly** via an off-policy API.
2. Paste hex/Base64 keys into tickets asking another team to inspect.
3. Switch from RSA-OAEP to RSA PKCS#1 v1.5 simply because the provider returned an error.
4. Disable certificate validation to fetch the wrapping public key.
5. Brute-force every alias/KEK in production until one decrypts.
6. Reuse an expired import token or one belonging to another target.
7. Delete the source key because "destination import succeeded" without a restore test.
8. Keep using suspected compromised key material to protect new data.
9. Leave temporary import files and CI build artifacts containing raw secrets.
10. Declare PASS without sufficient evidence of origin, recipient, and usage.

### 18.3. Workflow If Raw Material May Have Been Exposed

If a raw KEK/DEK/private signer appeared in logs, file shares, or a compromised endpoint:

- **Containment:** isolate principals, pause import/usage, and preserve evidence.
- **Inventory:** identify where key material was generated, exported, wrapped, imported, and backed up.
- **Scope:** locate dependent data/ciphertexts, wrapped DEKs, signatures, tickets, and backups.
- **Risk:** is the key a DEK, KEK, root, signing, or HMAC key? What can the exposure let attackers read/forge?
- **Remediation:** may require **new DEK + re-encrypt**, **new KEK + rewrap**, **signing key rotation/trust update**, or **HMAC key replacement**, depending on scope.
- **Credential control:** fix the IAM/grants/transport pipeline that leaked the material.
- **Recovery:** avoid destroying old keys before valid data restore paths exist.
- **Audit:** record evidence and decision-makers without spreading raw secrets further.

**Rewrapping an exposed DEK under a new KEK does not make that DEK secure again.** Similarly, importing a suspected compromised raw KEK into a target HSM does not remove risks to copied ciphertexts and wrapped DEKs.

## 19. Real-World Scenario A: Attacker Substitutes Public Wrapping Key

### 19.1. Context

A team is performing a BYOK import of a KEK from a source HSM to a cloud KMS. The script fetches the public wrapping key from a URL specified by a deployment parameter without properly verifying hostname/certificate. An attacker alters the endpoint or response, serving their own RSA public key.

The script uses RSA-OAEP to wrap the KEK. The operation succeeds and yields valid ciphertext, **yet wrapped it for the attacker**.

### 19.2. Incident Analysis

- **RSA-OAEP worked properly:** OAEP does not decide who the trusted recipient is.
- **Broken TLS trust:** the script trusted an invalid endpoint, enabling key substitution.
- **Raw secret may be exposed to the attacker** if the attacker receives the ciphertext and holds the matching private key.
- The genuine KMS may reject the blob, yet its rejection **does not undo the key having been wrapped for the attacker**.

### 19.3. Proper Design

1. Fetch wrapping params only from **authenticated provider endpoints/SDKs** matching the right account/region/key ID.
2. Verify token/attestation or public key fingerprint via an **independent trusted source**.
3. Bind target/purpose/wrapping profile before exporting source material.
4. Never send wrapped blobs to unapproved endpoints.
5. Collect receipt/response evidence and source/destination audits.
6. If recipient substitution is suspected, **treat the secret as potentially compromised** and handle within incident scope; do not just retry the import.

**Lesson:** "Encrypted the secret before sending" is not enough; you must know precisely **for whom the secret was encrypted**.

## 20. Real-World Scenario B: Imported KEK Expires While Backups Still Depend on It

### 20.1. Context

An organization uses an imported KEK to unwrap DEKs for multi-year data. During import, the team sets an overly short **expiration** by confusing it with the wrapping token validity. The key works fine on day one, then the material expires in KMS.

When backup recovery is needed later, the system still has:

~~~text
data ciphertext + nonce/tag + AAD schema
wrapped DEK + KEK reference
valid backup checksum
~~~

Yet lacks **usable KEK material to Unwrap** at the destination.

### 20.2. Resolution and Prevention

- Distinguish **import token expiration** from **key material expiration**.
- Retain source backup material per policy, or verify a tested provider re-import path.
- Set pre-expiry alerts and protect against pending deletion.
- Maintain a **key dependency map** to datasets/backups/retention.
- Test restoring from representative backups, not just verifying hashes.
- Do not destroy the source HSM key until destination recovery and historical data are verified.
- If material can be purged, design a **migrate/rewrap** solution prior to that deadline.

An "accurate and secure" import can still become an **availability** incident if material lifecycle is neglected.

## 21. Real-World Scenario C: Non-Exportable Private Signing Key

### 21.1. Context

ReleaseService uses a non-exportable Ed25519 private signing key in a source HSM. The deployment team wants to move to a cloud KMS, yet the KMS offers no compatible workflow to transfer the **raw private key** from source HSM to destination while preserving the non-exportability boundary.

### 21.2. Do Not Break Policy Just to Keep the Old Key

Never:

- Forge a raw export path out of the HSM.
- Write the private key to an unencrypted PKCS#8 PEM on a laptop.
- Turn off the non-extractable attribute and treat it as a harmless change.
- Use shared credentials to export keys outside approval.
- Import the public key and claim the private signer was imported.

### 21.3. Reasonable Strategies

| Option | When appropriate? | What must be addressed |
| --- | --- | --- |
| **Keep source HSM for Signing** | Need to keep old identity and compatible provider remains operable | Latency, IAM, auditing, availability, expiry |
| **Secure HSM-to-HSM migration** | Both support approved mechanisms/attributes | Quorum, key blocks/trust, attestation, no raw material outside boundary |
| **Generate new signing key at target** | Cannot or may not export old private key | Update trust/certificates/JWKS, key IDs, historical verification of signed artifacts |
| **Phased use-case transition** | Old clients cannot update trust simultaneously | New signing key activation, old Verify-only policy, revocation plan |

**Historical signatures** may still require the old key's public verification key/trust evidence even after the private signing key stops generating new signatures. This is an **identity and trust rollover problem**, not merely importing bytes.

## 22. Real-World Scenario D: Importing the Same DEK in Two Places, Colliding Nonces

### 22.1. Context

Two independent data processing regions import the **same AES-256 DEK** to create ciphertexts. Both teams use AES-GCM with counter nonces starting at 0, with no nonce-space partitioning.

When both regions Encrypt concurrently:

~~~text
Region A:
    key = shared DEK; nonce = 000...001; plaintext = A
Region B:
    key = shared DEK; nonce = 000...001; plaintext = B
~~~

This is **nonce reuse under the same AES-GCM key**, even though the key import, length, and provider are all valid.

### 22.2. Impact and Remediation

- Nonce collision can severely undermine GCM **confidentiality and integrity**.
- Import success does not validate system-wide nonce strategies.
- Cannot be fixed merely by rotating the KEK wrapping the DEK; the raw **data key remains the same DEK**.
- Assess affected data/ciphertexts, generate **new DEKs**, and re-encrypt where appropriate.
- Architecture should use per-object/per-region DEKs or a provably safe nonce allocation strategy.
- Monitor key usage and cap Encrypt calls per DEK.

**Lesson:** Imported key material carries real usage history and operational domains. Each import cannot be treated as a fresh GCM nonce namespace.

## 23. Anti-Patterns When Implementing Key Import

| Mistake | Why is it dangerous? | Improvement |
| --- | --- | --- |
| **Sending raw AES/KEK via email/ticket** | Secret stored in multiple copies, hard to revoke | Secure wrapping and approved transfer paths |
| **Base64-encoding a key and calling it encrypted** | Base64 provides no confidentiality | AEAD/key wrap/RSA-OAEP per profile |
| **Trusting wrapping public key from arbitrary requests** | Key wrapped for attacker | Verified recipient/attestation/pinning |
| **Disabling TLS certificate validation** | MITM/key substitution | Endpoint identity validation |
| **Using ambiguous OAEP parameters** | Incompatibility, downgrade, import failures | Explicit hash/MGF/label profile |
| **Falling back to ECB/CBC/RSA v1.5** | Can cause key exposure or oracles | Fail closed, separate legacy migration |
| **Importing a key type unsupported by provider** | Failure/missing proper metadata | Capability check before export |
| **Renaming key IDs to hide mismatches** | Ciphertext/trust may resolve wrong key | Validate material, alias/version binding |
| **Importing a key while forgetting history/cryptoperiod** | Expired usage, ignored compromise history | Original generation/usage refs |
| **Thinking destination non-exportable erases source copy** | Raw key can still leak at source | Source custody/copy inventory |
| **Leaving temporary raw files on CI** | Artifacts/logs/backups leak keys | Controlled in-memory/HSM mechanisms |
| **Importer self-grants Decrypt and deletes logs** | Self-escalation and covering abuse | SoD, key policy reviews, immutable audits |
| **Importing keys and skipping PCT/functional tests** | Wrong material or wrong mapping | Test exact key type and trust |
| **Comparing KCV and assuming key is safe** | KCV does not prove entropy/trust | Provenance + cryptographic integrity |
| **Letting callers select tenant/key ID from headers** | Cross-tenant key misuse | Trusted policy/resource mapping |
| **Importing same GCM DEK across all regions** | Cross-region nonce collisions | Key/domain separation or nonce plan |
| **Not tracking imported material expiration** | KMS loses ability to open ciphertexts | Alerts, re-import/recovery |
| **Deleting source key immediately after Import=SUCCESS** | Old backups/ciphertexts unverified | Restore + dependency checks |
| **Confusing KEK import with DEK re-encryption** | Misjudges data-key exposure risk | Separate material import/rewrap/re-encrypt |
| **Assuming TLS transport protects key contents** | Raw keys can still leak at endpoints/logs | Wrap for authenticated recipient, minimize copies |
| **Assuming parseable public key means trusted** | Accepts fake signers | Certificate/JWKS provenance and issuer binding |
| **Importing PEM private key into source repository** | Secrets duplicated and hard to purge | HSM/secure keystore with lifecycle/approvals |
| **On import error, trying every alias until one works** | Key confusion and oracles | Trusted key mapping, quarantine |
| **No cutover/rollback plan** | Availability loss, inconsistent versions | Staged migration, atomic updates |
| **Accepting keys based solely on HTTP 200** | Misses IAM/provenance/recovery gaps | Multi-gate post-import review |

## 24. Secure Key Import Implementation Checklist

### Decision and Source Verification

1. Clarified **why import is necessary** instead of generating a new key at the destination?
2. Identified key class as **DEK, KEK, root, HMAC, private signer, public key**, or handle?
3. Distinguished **secret material import** from registering a public key/reference?
4. Approved owner/custodian and source generation provenance?
5. Verified material was generated via appropriate CSPRNG/HSM, with no weak seeds?
6. Verified algorithm, key length, curve, usage, format, and cryptoperiod?
7. Known where the material was previously used to Encrypt/Sign/Wrap?
8. Verified whether source key can be exported per policy or requires HSM-secure migration?
9. Inventoried raw copies, backups, escrow, and temporary files at source?
10. Performed impact analysis if the source key is suspected exposed or revoked?

### Destination, Transport, and Wrapping

11. Verified **target KMS/HSM account/region/partition/key ID**?
12. Confirmed destination supports importing that key type and profile?
13. Fetched public wrapping key/attestation from a **trusted source**?
14. Matched recipient fingerprint/chain/token against the approved target?
15. Checked import token/wrapping key freshness and binding?
16. Used exact AES-KW/KWP, RSA-OAEP, or provider secure key block?
17. Explicitly specified OAEP hash, MGF1, label, and wrapping parameters?
18. Avoided Base64/PEM raw secrets over chat/tickets/CI artifacts?
19. Enforced TLS peer authentication and endpoint/logging/credential protection?
20. Enforced confidentiality, integrity, and replay/target binding per protocol?
21. Failed closed on import failures without falling back to weak ciphers/padding?
22. Ensured the system does not demand exporting raw non-exportable keys against policy?

### Acceptance and Access Controls

23. Verified successful key import using provider metadata?
24. Confirmed algorithm, size, origin, exportability, and allowed operations match profile?
25. Ran appropriate PCT/functional sanity test using synthetic test data?
26. For private signers, verified trusted public key mapping?
27. For public verification keys, validated issuer/trust/expiry/revocation?
28. Recorded owner/custodian, service purpose, and key ID/version in inventory?
29. Scoped IAM effective grants strictly to required **principal–key–operation**?
30. Enforced SoD across Import/Export/CreateGrant/ChangePolicy?
31. Tracked imported material expiration/re-import obligations?
32. Enforced `principal–tenant–object` business authorization?
33. Distinguished KMS wrapping context from data AAD?
34. Prevented routing production traffic to the key prior to approval?
35. Retained evidence with source/time/scope/integrity, containing no raw secrets?

### Migration and Lifecycle

36. Cataloged source key's data/backup/signature dependencies?
37. Distinguished **same-material import**, **DEK rewrap**, and **DEK re-encrypt**?
38. Assessed data/DEK compromise if a KEK and wrapped DEKs were exposed?
39. Planned generating new DEKs and re-encrypting if DEKs are weak/exposed?
40. Controlled AES-GCM nonce uniqueness across all locations sharing a key?
41. Tested cutover/rollback, aliases/versions, and concurrent writers?
42. Tested restore with exact KEK/version, context, and nonce/tag/AAD?
43. Prevented destroying source keys before migration/recovery is verified?
44. Audited key import, Unwrap, usage, grants, expiration, and destruction?
45. Prepared quarantine/incident runbooks if keys are sent to the wrong recipient?

## 25. Self-Check Questions

**Question 1.** How does key import differ from key generation?

**Answer:** Generation creates new key material; import brings **existing material** into a target boundary. Import does not change key bytes, erase compromise history, or reset the cryptoperiod from zero.

**Question 2.** Why is an AES-256 key that is exactly 32 bytes long still not qualified for production import on its own?

**Answer:** Byte length does not prove **entropy source, ownership, purpose, exposure/usage history, allowed operations, non-exportability, or recovery**. Provenance and policy acceptance are required.

**Question 3.** Should private signing keys and public verification keys follow the same import workflow?

**Answer:** No. Public keys do not require secrecy, yet need **trust/identity binding**; private keys are secrets needing secure transfer/custody, Sign permissions, and pairwise consistency per policy.

**Question 4.** Does BYOK mean only a single copy of the imported key exists inside KMS?

**Answer:** No. The source may still retain material/backups. Non-exportability at the destination only protects within the destination's boundary; **source copies and custody** must still be managed.

**Question 5.** Does RSA-OAEP protect a raw KEK if an attacker substitutes the public wrapping key?

**Answer:** No. OAEP encrypts for the private key corresponding to the public key used. If that key belongs to an attacker, the attacker can unwrap it. Always **authenticate the recipient** before wrapping.

**Question 6.** Why must OAEP hash and MGF1 hash be specified separately?

**Answer:** Both components can be configured independently across providers. Parameter mismatches cause incompatible imports and can lead to dangerous fallbacks. Agree on **exact algorithms**, including the label.

**Question 7.** Is a PEM-formatted private key file necessarily encrypted?

**Answer:** Not necessarily. PEM is merely a Base64 encoding/container with headers; a PEM can hold an **unencrypted raw private key**. Check exact format and protection mechanisms.

**Question 8.** Does importing a KEK into a new KMS guarantee it can unwrap wrapped DEKs from the old provider?

**Answer:** No. Beyond raw material, you need **exact wrapping algorithm, padding/IV/tag, provider-specific blob format, context, and key version**. Opaque blobs may not be portable.

**Question 9.** When should you rewrap instead of importing an old KEK?

**Answer:** When you can **Unwrap DEKs at the source and Wrap them again under the destination KEK** via an authorized workflow, especially when the source KEK is non-exportable or to avoid multiplying KEK copies. Data ciphertexts can stay unchanged.

**Question 10.** Does rewrapping an old DEK under a new KEK remediate an exposed raw DEK?

**Answer:** No. An attacker holding the raw DEK can still decrypt old ciphertexts. Evaluate **creating a new DEK and re-encrypting**, not just replacing the wrapping layer.

**Question 11.** Does KMS returning `Import=SUCCESS` prove the key came from a good CSPRNG?

**Answer:** No. KMS only confirms the operation per its API contract. Entropy/provenance requires separate evidence.

**Question 12.** Does an expired import token mean the imported material inside KMS is deleted?

**Answer:** Not necessarily. Token expiry and **material expiration** are distinct concepts; exact semantics must be verified against the provider.

**Question 13.** Can the same AES-GCM DEK be used in two regions, each starting its nonce counter at 0?

**Answer:** Unsafe. Same key + colliding nonces across Encrypt calls create severe risk. Isolate keys/domains or use a properly designed nonce allocation strategy.

**Question 14.** Why can a verifier import a public key without needing the private key?

**Answer:** Digital signatures are **Verified with the public key** and Signed with the private key. Verify-only parties must never receive secret signing material; still check source trust/identity.

**Question 15.** Does non-exportable KMS prevent all key abuse?

**Answer:** No. A principal holding **Decrypt/Unwrap/Sign/GenerateMac** permissions can ask KMS to run unauthorized operations. Least privilege, business authorization, and auditing are required.

**Question 16.** Does a matching KCV prove the key was not exposed in transit?

**Answer:** No. A KCV is primarily a reconciliation signal per profile; it does not replace **recipient authentication, transport integrity, source custody, or incident checks**.

**Question 17.** Why should the source key not be deleted as soon as destination reports import succeeded?

**Answer:** Legacy data/backups may still depend on the key, the import may not yet be functionally tested, and recovery at destination might be missing. Require **restore tests, key dependency inventory, and owner approval**.

**Question 18.** A non-exportable source private signing key needs to move to the cloud. Must raw key export be forced?

**Answer:** No. You can **keep Sign at source, use HSM-to-HSM secure migration if supported, or generate a new signing key** and transition trust/certificates/JWKS under an approved plan.

**Question 19.** Why is a Java KeyStore holding a private key not automatically an HSM?

**Answer:** `KeyStore` is an abstraction; software PKCS#12 can hold private material in files/RAM. An HSM-backed provider enforces distinct boundaries and attributes. Verify the actual **provider and exportability**.

**Question 20.** What constitutes an accepted key import?

**Answer:** An import with **verified source/recipient/algorithm/target**, valid actual key attributes, scoped functional/trust checks, accurate IAM and owner/custodian, planned expiry/recovery/backups, and valid audit evidence and approvals. HTTP success alone is not enough.

## 26. Conclusion

**Key import is the process of transferring management authority and/or usage location of existing key material**, not a simple file upload. It demands assurances over **provenance, recipient trust, wrapping mechanisms, key types/usages, integrity, IAM, auditing, recovery, and lifecycle**.

In Java applications, JCA/JCE can simulate **RSA-OAEP wrapping of an AES-256 key, importing key bytes at the destination, and AES-GCM functional testing**, yet cannot replace **KMS/HSM-native key import, attestation, import tokens, key custody, or non-exportable guarantees**. In **KEK/DEK envelope encryption**, distinguish importing identical key material, rewrapping DEKs, and re-encrypting data; mistakes in key versions/context or premature destruction can render backups unrecoverable.

**A key is imported securely only when you know exactly where it came from, for whom it was wrapped, which boundaries it crossed, how its usage is governed, and the system can still verify both protection and data recoverability after the transfer.**
