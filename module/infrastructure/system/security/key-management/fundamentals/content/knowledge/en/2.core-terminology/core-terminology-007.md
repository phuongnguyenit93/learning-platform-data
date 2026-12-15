# Key Identifier

In the **Core Terminology** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, a *key identifier* (often abbreviated as **key ID**, sometimes **`kid`**) is a value used to **identify and reference a cryptographic key** within the scope defined by a key management system. Identifiers help applications locate the right key for encryption, decryption, signing, signature verification, rotation, and auditing. It connects symmetric and asymmetric cryptographic operations with KMS/HSM, envelope encryption, and access control.

Foundational point: **a key ID is not a key, contains no permission to use the key, and by itself does not prove a key is trustworthy**. Knowing `keyId` does not mean permission to decrypt; for digital signatures, knowing `kid` does not prove a signature or issuer is valid either.

## 1. Learning Objectives

After this lesson, you can:

- Explain what a key ID is, distinguishing it from **key material**, **alias**, **key version**, **key handle**, and **key fingerprint**.
- Identify the role of key IDs in **KMS/HSM**, data encryption with DEK/KEK, and **JWT/JWS/JWKS** using digital signatures.
- Design how to store and look up key identifiers so data remains readable/verifiable after rotation.
- Recognize security mistakes such as using an uncontrolled `kid` to look up keys, confusing identifier namespaces across tenants, or trusting unauthenticated public keys.

## 2. What Actually Is a Key Identifier?

Consider a key used to encrypt records of a payment application. A system might name that key with an illustrative identifier:

```text
keyId = "payments-prod-records-01"
```

The string above is only an **identifying label** within a defined management domain. It is not the 256 bits of the AES key itself and is insufficient to derive that AES key. The secret store, KMS, or HSM maps the identifier to a key object and enforces separate permissions for each action.

More precisely, a key ID has meaning within a specific **identifier scope** (*namespace*):

```text
(provider/account, region/cluster, environment, tenant, keyId)
                                -> managed key object
```

The components of the scope are architectural examples; each product has different naming and uniqueness rules. A name like `signing-key` may appear in both test and production environments, or even across two tenants, yet it **must never** accidentally point to the same key because of that.

An identifier can be a UUID string, URI, logical name, KMS-issued ID, or an attribute of a public key. There is no single mandatory universal key ID format across all protocols.

### What Does a Key ID Not Guarantee?

| What a Key ID Helps Do | What a Key ID Does **Not** Automatically Guarantee |
| --- | --- |
| Select an appropriate key/key object within the permitted lookup set. | Prove the caller has permission to use the key. |
| Associate ciphertext or signature with relevant key info. | Prove data has not been tampered with; this requires AEAD/MAC or a valid signature. |
| Assist routing to a historical key version or group. | Prove the key was generated securely or has not been compromised. |
| Tag audit logs, rotation events, and usage history. | Prove a public key belongs to a specific issuer. |

Therefore, a key ID usually **does not need to be secret**, yet it can still expose metadata such as project name, environment, tenant, or system structure. Avoid putting sensitive data into key names.

## 3. Distinguishing Closely Related Terms

| Term | Meaning | Illustrative Example | Key Difference |
| --- | --- | --- | --- |
| **Key material** | Bytes or mathematical objects constituting a key, such as an AES key or RSA/ECC private key. | 32 secret bytes for AES-256. | Must be kept secret for symmetric keys and private keys. |
| **Key ID** | Identifier to reference a key object. | `payments-prod-records-01`. | Not key material; uniqueness scope depends on the system. |
| **Key alias** | Human-friendly name or logical pointer to the current key. | `alias/payments/current`. | Can be repointed to a new key; some products treat aliases as valid API identifiers. |
| **Key version** | Version of key material within a key object/group when supported by the platform. | `version=7`. | Sometimes one key ID has multiple versions; sometimes rotation creates an entirely new key ID. |
| **Key handle** | Internal reference used when communicating with a token/HSM or library. | PKCS#11 object handle. | May only be valid within a session/token; not assumed to be a durable ID. |
| **Key fingerprint / thumbprint** | Hash digest of a canonicalized public key or certificate representation. | SHA-256 of SubjectPublicKeyInfo DER. | Used for matching/identification; does not replace trust chain verification. |
| **Key URI / resource name** | Structured resource name defined by a provider. | `kms://project/prod/keys/k-42` (hypothetical). | May contain account/project/region/version scope per provider convention. |

**Note on `kid`:** In JSON Web Key (JWK) and JOSE (JWS/JWE), `kid` is a string key identifier parameter used as a hint for key selection. It is **not guaranteed unique across the Internet**. It must be combined with a trusted key source, issuer, and application scope. In this lesson, `keyId` is the general term, while `kid` specifically denotes the naming common in JOSE protocols.

### Two Common Rotation Models

**Model A: one key ID, multiple versions of key material.**

```text
keyId = "k-accounts-01"
  version 1 -> key material v1 (old)
  version 2 -> key material v2 (old)
  version 3 -> key material v3 (active for new operations)
```

**Model B: each new key has its own key ID, with an alias pointing to the active key.**

```text
alias/payments/current -> keyId = "k-2026-11"
                         keyId = "k-2026-06" (retained to read old data)
```

Depending on the KMS, one or both models may be supported. Designs should not assume `keyId` always means a **version**, nor assume an alias always points to an immutable key object.

## 4. Where Do Key IDs Appear in Systems?

### 4.1. In KMS and HSM

A KMS typically manages a key record comprising an identifier, metadata, and permission policies. Applications perform operations like `Encrypt`, `Decrypt`, `GenerateDataKey`, `Sign`, and `Verify` by referencing an authorized key. When encrypting new data, applications can use the **current alias**; when decrypting historical data, they should rely on the **actual key/version reference attached to the ciphertext** or a self-describing ciphertext format supported by the KMS.

```text
Application -> KMS: "I want to encrypt with alias/payments/current"
KMS         -> IAM/policy: "Is this workload allowed to use the target key?"
KMS         -> Application: "Result + actual key identifier (if API returns it)"
```

In an HSM, `keyId`, labels, and handles can be completely different attributes. For instance, in PKCS#11, `CKA_ID` is a byte-array attribute used by applications/tokens to associate or locate objects; an object handle is assigned upon accessing an object and should not be arbitrarily persisted as a long-term identifier. `CKA_ID` or `CKA_LABEL` is not inherently unique: you must further constrain token, object type, and other identifying attributes.

### 4.2. In Envelope Encryption

Envelope encryption uses:

- **DEK** (*Data Encryption Key*) encrypts the actual data, typically with AES-GCM.
- **KEK** (*Key Encryption Key*) wraps the DEK; the KEK is typically managed by KMS/HSM.
- **Key ID** attached to the KEK object (and version if needed) to know how to request unwrapping the DEK later.

An encrypted record might store the following illustrative metadata:

```json
{
  "formatVersion": 1,
  "kekKeyId": "k-payments-prod-42",
  "kekVersion": "7",
  "wrappedDek": "<base64-ciphertext-of-DEK>",
  "algorithm": "AES-256-GCM",
  "nonce": "<base64-nonce>",
  "ciphertextAndTag": "<base64-ciphertext-and-tag>"
}
```

The fields and format above are a **design example**, not a mandatory return structure of any provider. Some wrapped DEKs already embed necessary metadata for KMS to auto-select the KEK, or the API does not expose version numbers externally. In that case, applications must follow the API contract rather than inventing `kekVersion`.

When reading old data, the decryption component uses the identifier to **select a candidate key**, yet still must pass KMS permissions, *encryption context* validation, and AEAD **authentication tag verification**. If any cryptographic check fails, never return plaintext.

```mermaid
sequenceDiagram
    participant App as Application service
    participant Store as Ciphertext store
    participant KMS as KMS/HSM
    App->>Store: Read encrypted record
    Store-->>App: keyId, wrappedDEK, nonce, ciphertext+tag
    App->>App: Check tenant, access permissions, and metadata
    App->>KMS: Unwrap wrappedDEK using appropriate key/version
    KMS->>KMS: Check policy and context
    KMS-->>App: Plaintext DEK if permitted
    App->>App: AEAD decrypt and verify authentication tag
    App-->>App: Return plaintext only when all checks pass
```

### 4.3. In JWT, JWS, and JWKS

With asymmetric digital signatures, one party signs a token with a **private key**; the recipient checks it with the corresponding **public key**. A JWS/JWT header can contain `kid` so the verifier picks the right public key from a trusted **JWKS** (*JSON Web Key Set*).

Illustrative header:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "auth-signing-2026-11"
}
```

The corresponding JWKS can publish multiple public keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "auth-signing-2026-11",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

The JSON snippet only illustrates the fields; `n` here is a placeholder, **not a valid RSA key** to run. A public JWKS should only contain the publishable key portion, never `d` or private key parameters.

Secure verification flow:

1. The application has configured a **trusted issuer** and the JWKS address allowed to be fetched from that issuer. The `kid` field in the token is **untrusted data**.
2. The application fetches the key list from the trusted source and selects the key matching `kid` **within the issuer's exact namespace**.
3. The application enforces allowed algorithms in configuration, rather than relying solely on the `alg` claimed by the token; check key type and purpose.
4. Verify the signature succeeds; then check relevant claims such as `iss`, `aud`, `exp`, `nbf` per policy. If no key is found or multiple ambiguous candidates exist, fail safely by rejecting rather than picking arbitrarily.

**Never use `kid` from a JWT as a URL or filename to open directly.** Also never automatically follow token-supplied `jku`/`x5u` to an arbitrary server: doing so can lead to attacker-controlled key selection, SSRF, or reading out-of-scope resources.

### 4.4. In Digital Certificates and Public Keys

An X.509 certificate has a serial number, subject, issuer, validity period, public key, and extensions. The **certificate serial number** is the certificate's identifier within the issuer's scope; it is not equivalent to the private key's key ID. **Subject Key Identifier (SKI)** typically helps reference the subject's public key, while **Authority Key Identifier (AKI)** can help identify the issuing CA's key during certificate chain building. These fields assist in **selecting related objects**, yet validation still requires checking certificate signatures, trust chain, validity period, key usage, and appropriate revocation status.

A **fingerprint** (e.g., SHA-256 over a canonicalized public representation) is also only a content identifier. A fingerprint matching a value stored in a trusted source can help confirm the right key; an unanchored fingerprint appearing freely in a message does not prove a key valid.

## 5. Designing Key Identifiers and Namespaces

Good key ID design helps systems swap keys easily while avoiding permission mix-ups:

| Criterion | Question to Answer | Recommendation |
| --- | --- | --- |
| Uniqueness scope | Is the ID globally unique across the system or only within one KMS/account/tenant? | Store enough scope to distinguish; enforce collision rules in the actual lookup namespace. |
| Stability | Does the ID stay unchanged when repointing an alias or rotating versions? | Separate *actual key identifier* from *pointer to active key*. |
| Historical retrievability | Can you still locate the key used for old ciphertexts/signatures? | Store a sufficiently specific reference or self-describing data per chosen API; define retention policy. |
| Exposure | What information does the ID contain? | Do not put secrets, personal data, or sensitive internal paths in IDs. |
| Validatability | Is the ID read from an internal data store or external input? | Bind to issuer/tenant/environment and an allowed key list. |
| Compatibility | Do other systems understand the ID format? | Define schema/encoding, length limits, comparison rules, metadata versions, and lookup errors. |
| Rotation | If an alias changes target, is old data affected? | Avoid storing only a dynamic alias as the sole info for decrypting the past. |

### Example Structure

```text
Namespace: (environment="prod", tenant="t-102", purpose="payment-data")
Alias:     "payment-data/current"      // can repoint target
Key ID:    "k-7f6e2c"                  // actual key reference
Version:   "v3"                        // if KMS has versions
```

If key names and aliases are passed into URLs, SQL, or file paths, you must use **parameterized APIs** and validate inputs against permitted formats. A key ID is identifying data, not executable code, an arbitrary path, or a permission granted to access resources.

Do not construct identifiers by hashing a **secret key** directly and publishing them broadly: hashing does not automatically protect low-entropy keys, and the process can leak unnecessary signals. If a public fingerprint is desired, use an appropriate public key format or a system-generated random identifier, depending on purpose.

## 6. Key Lookup During Encryption and Decryption

An envelope encryption design typically allows aliases to be used during **new encryption**, while keeping a reference to the **actual key version** for subsequent decryption.

```mermaid
flowchart TD
    A["Application needs to encrypt new data"] --> B["Determine configured alias"]
    B --> C["KMS checks IAM/policy"]
    C --> D["Generate DEK, wrap under current KEK"]
    D --> E["Store ciphertext, wrapped DEK, keyRef, and metadata"]
    F["Application needs to read old ciphertext"] --> G["Read metadata and check tenant"]
    G --> H["Look up key by appropriate keyRef/version"]
    H --> I["KMS checks permissions, unwraps DEK"]
    I --> J["AEAD verifies and returns plaintext"]
```

The following pseudocode illustrates **how to handle key IDs**, not mimicking the exact SDK of any specific KMS:

```text
encryptRecord(record, tenant):
    assert authorizer.canWrite(record, tenant)
    alias = config.kekAliasFor(tenant, "records")  // controlled configuration
    context = {"tenant": tenant.id, "purpose": "records"}
    (plainDek, wrappedDek, concreteKeyRef) =
        kms.generateDataKey(alias, context)
    try:
        nonce = secureRandom(12)                    // Example 96-bit IV for GCM
        aad = canonicalEncode(tenant.id, record.id, concreteKeyRef, 1)
        cipher = aesGcmEncrypt(plainDek, nonce, record.data, aad)
        save({
            recordId: record.id, tenantId: tenant.id,
            keyRef: concreteKeyRef, wrappedDek: wrappedDek,
            nonce: nonce, cipherAndTag: cipher, aadFormat: 1
        })
    finally:
        bestEffortWipe(plainDek)

decryptRecord(recordId, tenant):
    envelope = load(recordId)
    assert authorizer.canRead(recordId, tenant)
    assert envelope.tenantId == tenant.id
    keyRef = keyRegistry.resolveAllowedRef(
        tenant.id, "records", envelope.keyRef
    )
    assert keyRef != null
    context = {"tenant": tenant.id, "purpose": "records"}
    plainDek = kms.unwrap(envelope.wrappedDek, keyRef, context)
    try:
        aad = canonicalEncode(
            tenant.id, recordId, envelope.keyRef, envelope.aadFormat
        )
        return aesGcmDecryptAndVerify(
            plainDek, envelope.nonce, envelope.cipherAndTag, aad
        )
    finally:
        bestEffortWipe(plainDek)
```

This is pseudocode, not an immediately runnable Java example. In real implementations, you must agree on the AAD format at write and read time, including the corresponding schema version; `canonicalEncode` must produce the exact same byte sequence in both directions. Depending on the API, unwrapping may infer the key ID from the wrapped DEK automatically or require passing a key reference.

Key IDs also assist auditing when logged:

```text
2026-11-28T08:35:00Z action=Decrypt
actor=payment-api.prod keyRef=k-7f6e2c
tenant=t-102 outcome=Allowed requestId=req-3042
```

The sample log records only **reference and event**, without logging plaintext DEKs, private keys, full tokens, plaintext, or wrapped DEKs unnecessarily.

## 7. In What Ways Can Key IDs Go Wrong?

### 7.1. Looking Up the Wrong Key Across Tenants or Environments

Two namespaces both have the ID `orders-key`. If an application queries solely by that string, it can pick the wrong key or apply the wrong permissions. The fix is looking up by a **scoped composite key** such as `(account, environment, tenant, purpose, keyId)`, combined with IAM controls and encryption context.

### 7.2. Storing a Dynamic Alias as the Sole Reference

On day one, `alias/current` points to `key-A`; after rotation it points to `key-B`. If old ciphertexts only know the alias, decryption can route to the wrong key. You must store the actual key or a ciphertext format that the KMS can use to find the corresponding version. Do not assume all providers have identical recovery mechanisms.

### 7.3. Mistaking a Token's `kid` for a Trusted Identity

An attacker can write a header `{"kid":"attacker-key"}`. If the verifier arbitrarily fetches a key by this ID, the signature could be checked with an attacker-controlled key. Verifiers must only use keys belonging to a **configured and authenticated issuer**, permitted algorithms, and clear claim policies.

### 7.4. Inconsistent Key IDs Between Two Systems

System A interprets `kid` as a key name, while System B interprets it as a version number. The result is key lookup failures or, worse, verifying with a key from the wrong scope. Integration contracts must explicitly state format, namespace, encoding, case sensitivity, expiration rules, and how unknown IDs are handled.

### 7.5. Deleting a Key Thinking It Is No Longer Used

A key `k-2025` is no longer used for new encryption, yet still protects backups within their retention period. Destroying it can render backups unreadable. Before deleting, you must know where the key ID appears across ciphertext metadata, backups, signed records, audit logs, and recovery flows.

### 7.6. Assuming Changing an ID Means the Key Was Rotated

Merely renaming or creating a new alias **does not create new key material**. To rotate cryptographically, you must genuinely replace key material or versions via a supported mechanism, transition new operations, and handle historical data appropriately. Also distinguish **rewrapping DEKs** under a different KEK from **re-encrypting data** with a new DEK; if the DEK was exposed, rewrapping is insufficient to eliminate risk.

## 8. Relationship Between Key ID, Key State, and Lifecycle

A key identifier is the bridge for **tracking a key object** throughout its lifecycle. It does not replace operational state:

| Phase | How Key ID Is Used | What Must Be Ensured |
| --- | --- | --- |
| **Generation** | Assign a non-colliding ID within KMS scope or register the key object's ID. | Traceable owner, algorithm, purpose, and creation date without exposing key material. |
| **Activation/Provisioning** | Workloads only look up and use authorized IDs. | IAM/KMS policies restrict actions, tenant, environment, and context. |
| **Usage** | Attach appropriate ID/version into ciphertext or signature metadata. | Durable format and decryption/verification with the right algorithm. |
| **Rotation** | New alias points to active key, or increment version per KMS model. | New tasks use the new key; history remains decryptable or verifiable. |
| **Suspension/Revocation** | Rely on ID to identify key scope and impacted objects. | Block misuse; certificates additionally require trust revocation mechanisms. |
| **Destruction** | Use ID inventory to locate remaining dependent copies, ciphertexts, and backups. | Destroy only when retention, recovery, and incident response policies are met. |

Example with digital signatures: when a service creates a new signing key with `kid=sign-2026-11`, it starts signing new tokens with the new private key and publishes the corresponding public key in JWKS. During the transition period, JWKS may need to retain the old public key to verify unexpired tokens. Once past the validity window, publication of the old public key can cease per policy. Continuing to use the public key to **verify** does not mean the old private key is still allowed to **sign new tokens**. If the private key is compromised, incident response and revocation must handle it separately without waiting for normal expiration.

## 9. Checklist for Applying in Real Systems

Before introducing a key ID into a schema, API, or protocol, confirm:

1. **Scope:** At what level is the key ID guaranteed unique (provider/account/tenant/issuer/environment)?
2. **Origin:** Is the identifier KMS-generated, security-team-registered, or externally supplied? How much is each source trusted?
3. **Durability:** After rotation, alias repointing, and backup restore, can the system still find the exact old key/version?
4. **Authorization:** Is knowing the key ID confused with permission to use the key? Do IAM/policies accurately check both subject and action?
5. **Cryptographic info:** Are `algorithm`, nonce/IV, tag, key reference, wrapper metadata, and AAD format stored sufficiently for authenticated decryption?
6. **Digital signatures:** For JWS/JWT, is `kid` bound to a trusted issuer/JWKS, algorithm, claims, and key acceptance policy?
7. **Auditing:** Do event logs include key ID/version and outcome while avoiding secrets, plaintext, or unnecessary personal data?
8. **Revocation/Destruction:** Have all ciphertexts, backups, and verifiers still depending on this key been inventoried?

## 10. Self-Check Questions

1. Why can data not be decrypted with `keyId` alone? What ensures the caller is permitted to use the key?
2. If `alias/current` switches from key A to B, what must metadata of ciphertext created with A contain so it remains decryptable?
3. In JWT, what does `kid` help with? Why is a token with a matching `kid` in JWKS not automatically valid?
4. What is the difference between an HSM's `CKA_ID` or handle and a KMS key ID?
5. Why might a key retired from new encryption still need to be retained? What dependencies does the identifier help locate before destruction?

**Remember:** **A key ID is a tool for key routing and traceability, not proof of authentication or access permission.** Good design must bind the key ID to trust scope, usage policies, version metadata, and the lifecycle of the data the key protects.
