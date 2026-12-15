# Key Generation Parameters — Cryptographic Key Generation Parameters

In the **Key generation** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **key generation parameters** are the set of input choices that determine **which algorithm generates a cryptographic key, at what security level, from which random source, within which trust domain, and for what permitted purposes**. The same "create key" call might yield an AES-256 DEK, an RSA key pair, an Ed25519 signing key, an X25519 key-agreement key, or an ML-KEM recipient key; each requires **distinct parameters and validations**.

Core point: **a long key does not automatically mean a secure key**. A sufficiently long RSA private key created from a predictable random source can be compromised; a strong random AES-256 key reused with duplicate nonces in AES-GCM can still cause catastrophe; an Ed25519 key pair cannot arbitrarily substitute for an X25519 key just because both relate to Curve25519. Conversely, a standards-compliant parameter set entered with the wrong purpose, lacking lifecycle governance, or allowing arbitrary export will still fail to protect the system.

This lesson connects key generation parameter choices with **symmetric/asymmetric cryptography, digital signatures, KDFs, KMS/HSM, envelope encryption, IAM, auditing, and the key lifecycle from generation, provisioning, storage, usage, rotation, revocation to destruction**. The goal is to understand both **cryptographic parameters** and **accompanying governance policies**, without confusing key-generation parameters with downstream encryption, signing, or storage parameters.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **algorithm**, **security strength**, **key length**, **key pair parameters**, **CSPRNG/entropy**, **provider/origin**, **usage purpose**, and **policy metadata**.
- Select the proper generation type for **AES**, **HMAC**, **RSA**, **NIST EC**, **X25519**, **Ed25519**, and recognize characteristics of **ML-KEM** parameter sets.
- Explain why RSA, ECC, and AES key sizes cannot be compared directly by bit count.
- Know which parameters belong to **key generation** versus **RSA-OAEP/PSS**, **ECDSA**, **AES-GCM**, **HKDF**, **password hashing**, or usage-time policies.
- Design key creation requests in **KMS/HSM** with appropriate purpose, security level, key origin, exportability, key ID, owner, cryptoperiod, and permissions.
- Use **Java 17 JCA/JCE** to generate AES/HMAC secrets and RSA/EC/Ed25519/X25519 key pairs via standard APIs; understand provider limits.
- Establish workflows for **parameter validation, negative tests, provenance, auditing, rotation**, and handling random-source or provider failures.

## 2. The Big Picture: What Do "Key Generation Parameters" Include?

A key generation request usually contains two layers of information:

1. **Core cryptographic parameters:** algorithm/key type, size or standard parameter set, curve/group, exponent where applicable, random/DRBG source, and algorithm choices actually accepted by the API.
2. **Key governance context:** purpose, owner, tenant, environment, key usage, expiration, exportability, key origin, provider, key alias/version, backup/recovery policy, creation permissions, and usage permissions.

The second layer **is not necessarily a direct mathematical input to the KeyGen function**. However, if the system does not record and enforce this layer, a key may be mathematically valid yet **misused or uncontrolled** across its lifecycle.

| Parameter Group | Examples | Impact |
| --- | --- | --- |
| **Algorithm/key type** | AES, HmacSHA256, RSA, Ed25519, X25519, ML-KEM. | Determines which primitive class the key serves. |
| **Key size/parameter set** | AES-256, RSA-3072, P-256, ML-KEM-768. | Determines security-level tier, size, and performance. |
| **Algorithm-specific** | RSA public exponent, EC named curve, KEM parameter set. | Ensures valid mathematical structure and compatibility. |
| **Random source** | CSPRNG, DRBG/provider, entropy source. | Governs unpredictability of private/secret keys. |
| **Origin/storage** | HSM-generated, software-generated, imported. | Defines trust boundaries and key exportability. |
| **Permitted operations** | Encrypt, Decrypt, Wrap, Sign, Verify, Derive, Decapsulate. | Prevents out-of-purpose key misuse. |
| **Administrative metadata** | owner, tenant, cryptoperiod, key ID/version. | Supports inventory, access control, rotation, auditing, and destruction. |

### 2.1. Do Not Confuse Key Generation with Crypto Operations

Examples:

```text
AES key generation:
  KeyGen(AES, keySize=256, CSPRNG) -> secretKey

AES-GCM encryption:
  Encrypt(secretKey, nonce, plaintext, AAD) -> ciphertext + tag

RSA key generation:
  KeyGen(RSA, modulusBits=3072, exponent=65537, CSPRNG) -> (public, private)

RSA-OAEP encryption/key transport:
  Encrypt(publicKey, OAEP hash/MGF parameters, plaintext) -> ciphertext

Ed25519 key generation:
  KeyGen(Ed25519, secure provider randomness) -> (public, private)

Ed25519 signing:
  Sign(privateKey, message) -> signature
```

**An AES-GCM nonce is not an AES key-generation parameter.** **OAEP digest/MGF** are not RSA pair-generation parameters; they belong to encryption/decryption. **RSA-PSS salt length**, **ECDSA hash**, **HKDF info**, and **JWT key ID** likewise serve different layers, even though they may appear together in an application's "crypto profile."

## 3. Security Strength Differs from Key Length

**Security strength** is typically expressed as equivalent attack effort, such as 128-bit or 256-bit under a given security model. **Key length** is merely the bit count of key material, not an across-the-board security measure for every cryptosystem.

Illustrative guide for classical systems:

| Algorithm Family | Example Key / Parameter Set | Commonly Associated Classical Security Level |
| --- | --- | --- |
| **Symmetric** | AES-128 | Roughly **128-bit** against ideal brute force. |
| **Symmetric** | AES-256 | Roughly **256-bit** against ideal brute force. |
| **RSA** | 2048-bit modulus | Roughly **112-bit** per common reference tables; not equivalent to AES-256. |
| **RSA** | 3072-bit modulus | Roughly **128-bit** per common reference tables. |
| **ECC** | NIST P-256 | Roughly **128-bit** for classical discrete logarithm. |
| **ECC** | NIST P-384 | Roughly **192-bit** classical. |
| **ECC** | NIST P-521 | Roughly **256-bit** classical. |
| **X25519 / Ed25519** | 255-bit group/algorithm | Commonly chosen for roughly **128-bit** classical security. |

This table is a **conceptual comparison**, not a guarantee that every protocol reaches that level. Real security also depends on **scheme, implementation, public-key validation, hash/KDF, provider config, data volume, and operational risks**. ML-KEM security is stated as a post-quantum **security category**, not casually converted into RSA/AES bit counts in this table.

### 3.1. Setting Security Targets

Before choosing `RSA-3072` or `P-256`, an organization must answer:

- Which adversaries must be resisted, how sensitive is the data, and how long must it stay confidential?
- Are only classical attacks considered, or also **harvest-now-decrypt-later** and post-quantum transition?
- Is the algorithm permitted by **policy, industry standards, KMS/HSM modes, and runtime environment**?
- Does the key/parameter set satisfy partner interoperability requirements?
- What are the rotation/migration capabilities and library support?

**Do not bump RSA to arbitrary multi-thousand-bit sizes just for "longer is better"** while ignoring performance, API limits, compatibility, and policy bounds. Nor pick a weak algorithm just for faster key generation.

## 4. Randomness Source: CSPRNG, Entropy, and DRBG

For many primitives, security depends directly on **unpredictability of the secret/private key**. This is the first prerequisite to check—even before key length.

### 4.1. Entropy and CSPRNG

- **Entropy source:** source of input unpredictability (often OS/hardware managed) used to initialize and refresh random state.
- **CSPRNG:** cryptographic pseudorandom generator; outputs resist prediction when state and seed are properly managed.
- **DRBG:** well-specified deterministic random bit generation mechanism operating with seed/entropy and reseeding.
- **Java `SecureRandom`:** abstraction supplying cryptographic random bits through a provider; quality and behavior depend on provider/config/runtime.

```mermaid
flowchart TD
    E["Entropy source / OS or device"] --> I["Secure DRBG/CSPRNG initialization"]
    I --> G["Provider key generation"]
    G --> A["AES / HMAC secret"]
    G --> R["RSA / ECC key pair"]
    G --> P["KEM / signature key pair"]
    A --> K["Store/hold key in trust domain"]
    R --> K
    P --> K
    K --> L["Register keyId, purpose, permissions, lifecycle, audit"]
```

Never use:

- `java.util.Random`, `Math.random()`, or ordinary UUIDs as **key-byte generation sources**.
- Timestamps, sequence numbers, MAC addresses, ordinary passwords, or hashes of predictable values as sole seeds.
- A fixed seed to reproduce the same private key in production.
- A manually created file of "random bytes" from an operator lacking entropy assurance.

Incorrect example:

```java
// INSECURE: anti-pattern example, never use in production.
java.util.Random weak = new java.util.Random(123456L);
byte[] key = new byte[32];
weak.nextBytes(key);
```

Here, **32 bytes** cannot save security: an attacker knowing or guessing the seed can reconstruct the key.

### 4.2. Seed and Reseed

A **DRBG** maintains internal state; its security relies on input entropy, update/reseed mechanisms, and design output limits. Modern OSes/crypto providers handle most of this; applications should not roll their own DRBGs or log seeds.

Especially critical for:

- VMs/containers **cloned from snapshots** without properly refreshing random state.
- Early-boot, IoT, or entropy-constrained environments.
- HSMs with health tests, faulty random sources, or temporary operational lockouts.
- Systems generating massive key/session secret volumes across many nodes.

**Never "fix" missing provider entropy by substituting a predictable seed.** If the random mechanism fails requirements, **fail closed**, report the error, log it, and fix the environment/provider.

### 4.3. Java SecureRandom: Dos and Don'ts

```java
java.security.SecureRandom rng = new java.security.SecureRandom();

byte[] nonce = new byte[12];
rng.nextBytes(nonce);

// Use rng in KeyGenerator / KeyPairGenerator,
// never print bytes, never set a fixed seed to "sync" keys.
```

`SecureRandom.getInstanceStrong()` may pick an algorithm/provider with different blocking behavior or cost than `new SecureRandom()`. **Do not assume "Strong" fits every hot path**; base your choice on policy, environment, and provider. Keys inside an HSM should generally be created **via an in-HSM KeyGen API** rather than generating bytes in Java and importing them, if non-exportability is required.

## 5. Symmetric Key Generation Parameters: AES and DEK/KEK

For **AES**, the core parameter is **key length**:

| AES Key Size | Bytes | Notes |
| --- | ---: | --- |
| AES-128 | 16 | Use when threat model and policy permit. |
| AES-192 | 24 | Less common in app configs; verify provider support. |
| AES-256 | 32 | Common when higher protection margins and policies demand it. |

All three share the same **128-bit** block size, regardless of key length. `AES-256` does not mean AES uses a 256-bit block size.

### 5.1. DEK and KEK Have Distinct Roles

- **DEK — Data Encryption Key:** used directly or via AEAD to encrypt data.
- **KEK — Key Encryption Key:** used to protect/wrap DEKs; typically managed inside KMS/HSM.

Both keys can be **AES-256**, yet that never justifies reusing one secret for both encrypting payloads and wrapping keys. **Separate key purpose**, restrict permissions, and scope data domains by design.

```text
CSPRNG/KMS ----> DEK AES-256  ------> AES-GCM encrypt payload
           |
           +---- KEK AES-256 ------> Wrap/Encrypt DEK via permitted mechanism

Store alongside data:
  ciphertext + authentication tag + nonce
  wrapped DEK + actual KEK key reference + algorithm/version metadata
```

**Key size is a key-generation parameter**, whereas **96-bit AES-GCM nonces**, AAD, and tag lengths are encryption-operation parameters. Never merge nonces into key material or assume nonces must be secret.

### 5.2. How Do AES-GCM Nonces Relate to Key Generation Policy?

A securely generated AES key can still be misused if **nonces repeat with the same key**. Therefore, a key-generation profile should **link** to a **usage profile** specifying:

- Who may encrypt with the key, and within which object/tenant scope?
- How nonces are generated via unique counters or controlled allocators?
- Limits on encryption count, total data volume, and message sizes?
- When multiple writers share a key, who guarantees zero nonce collisions?
- When the usage/nonce budget is reached, is the key rotated before its cryptoperiod expires?

A randomly generated 12-byte nonce works well in many configs if invocation counts and collision probabilities are properly bounded; **never assume collisions are impossible** at high volume. In high-throughput distributed systems, consider protocol-level unique nonce allocation mechanisms.

### 5.3. Example Policy for a New DEK

```yaml
# HYPOTHETICAL schema for documentation; not a universal KMS config.
keyType: SYMMETRIC
algorithm: AES
keySizeBits: 256
purpose: ENCRYPT_DATA
origin: KMS_GENERATED
exportable: false
tenantScope: billing-prod
keyUsage:
  - ENCRYPT
  - DECRYPT
rotationPolicy: per-object-or-bounded-usage
```

Depending on the API, `exportable: false` may be **infeasible for a DEK that must be returned in plaintext to the application**. Some KMSs keep KEKs non-exportable while returning plaintext DEKs from `GenerateDataKey`; some HSMs perform all cryptographic operations inside the hardware. **Do not apply one flag blindly to every key type without checking the provider.**

## 6. HMAC Key: Secret Size Is Not Digest Length

For **HMAC-SHA256**, two things are easily confused:

- **Digest/tag output:** SHA-256 outputs 256 bits; tags may have protocol truncation rules.
- **Secret HMAC key:** a high-entropy secret bitstring generated from a CSPRNG/KMS at an appropriate size/policy.

An HMAC key may be longer or shorter than the hash block size; HMAC specifies internal key normalization rules. However, **a short, predictable key does not become secure just because HMAC uses SHA-256**. In many systems, generating a **256-bit random key** for HmacSHA256 is reasonable when policy/providers support it.

**Never use a user password as a raw HMAC key** when a strong secret is required. If derived from a password, use a password-based KDF with suitable salt and cost, keeping in mind strength remains bounded by password entropy.

### 6.1. Do Not Share HMAC Secrets Across Multiple Purposes

Example functions:

```text
webhook-partner-A: HMAC secret v3
webhook-partner-B: HMAC secret v2
session-ticket:    separate HMAC secret
audit-message:     separate HMAC secret or domain-separated derived key
```

Keeping secrets separate or applying **KDFs with domain separation** limits blast radius if one party is compromised. Use key IDs/versions, rotation, anti-replay, and partner scoping; `VerifyMac` remains sensitive because anyone holding the raw HMAC key can forge new tags.

## 7. RSA Key Pair: Modulus and Public Exponent

Critical parameters when generating an RSA key pair include:

- **Modulus size** `nBits`: e.g., 2048 or 3072 depending on policy/protection lifetime and environment.
- **Public exponent** `e`: common and widely accepted is **65537**.
- **Secure random source** to generate primes per vetted KeyGen algorithms.
- **Provider, key format, and usage policy**: RSA-OAEP key transport vs. RSA-PSS signing, non-exportability, and cryptoperiod.

```text
RSA keygen (conceptual):
  choose secret random primes p, q meeting standard algorithm criteria
  n = p * q
  choose suitable public exponent e
  compute private exponent and private key parameters per algorithm

  public key  = (n, e)
  private key = secret RSA material (including d and optionally CRT params)
```

**Never write prime-selection or primality testing in application code.** Use a trusted provider's KeyPairGenerator or HSM RSA generation.

### 7.1. Key Size and Security Targets

RSA-2048 still appears in many environments where policy allows it, yet **it is not a 128-bit classical security level**. When roughly 128-bit classical equivalence is required per standard tables, **RSA-3072** is a commonly considered baseline. Choose modulus size according to **current organizational policy, applicable standards, and data lifetime**, not merely article examples.

Larger moduli increase key-generation, signing/decryption costs, and public-key/signature sizes. Where higher security is required and supported, ECC or post-quantum standards offer different trade-offs; evaluate **the entire protocol**.

### 7.2. Parameters That Do Not Belong to RSA KeyGen

| Parameter | Which Operation Does It Belong To? |
| --- | --- |
| `nBits` and public exponent `e` | **RSA key generation**. |
| OAEP digest, MGF1 digest, OAEP label | **RSA-OAEP encrypt/decrypt or key transport**. |
| PSS message digest, MGF, salt length | **RSA-PSS sign/verify**. |
| Wrapped DEK | Input to key transport/wrapping operation, **not** an RSA KeyGen parameter. |
| Key ID, tenant, IAM, retention | **Key lifecycle and governance**. |

Never label an RSA key pair "good for everything" and share one private key casually across **RSA-OAEP decryption and RSA-PSS signing**. Separating key purposes, capabilities, and pairs mitigates cross-protocol risks.

## 8. Elliptic-Curve Key Pairs: Pick the Right Curve and Primitive

For ECC, key generation needs a **specific group/curve**. Groups differ in mathematical structure, algorithms, encoding, and usage models.

| Type | Java/JCA Example | Primary Purpose | Notes |
| --- | --- | --- | --- |
| **NIST EC** | `EC` + `secp256r1` | ECDSA or ECDH per policy. | Use named curves; avoid explicit arbitrary curve parameters unless needed. |
| **NIST EC** | `EC` + `secp384r1` | ECDSA/ECDH at higher classical security level. | Check provider and algorithm requirements. |
| **X25519** | `X25519` | **Key agreement** (XDH). | Not the Ed25519 signature algorithm. |
| **Ed25519** | `Ed25519` | **Digital signature** (EdDSA). | Not X25519 KEM/DH and not used as a raw ECDH key. |
| **X448 / Ed448** | Corresponding group/algorithm when supported. | Key agreement / signature. | Provider and policy must support exact names. |

### 8.1. Do Not Treat All "Curve25519" Keys as Interchangeable

**Ed25519** and **X25519** are two distinct algorithms with **different key formatting/interpretation and usage rules**. Shared curve lineage does not permit copying raw key bytes to reuse one private key for both signing and key exchange.

In design:

- Pick `Ed25519` for digital signatures and keep the private signing key per policy.
- Pick `X25519` when ECDH/key agreement is needed in a proper protocol.
- For ECDH, peer public keys/inputs must follow spec; the protocol must reject invalid outputs such as an **X25519 all-zero shared secret**.
- Derive keys from the shared secret via a protocol KDF/key schedule; **never use raw ECDH output for every purpose**.
- Public keys must be **authenticated/bound to identity**, or an attacker can substitute public keys in a man-in-the-middle attack.

### 8.2. ECDSA Signing Randomness Differs from ECC Key-Generation Randomness

For ECDSA, randomness during **signing** (the per-signature ephemeral secret/nonce) is just as critical as key generation. If an ECDSA nonce repeats or is predictable, the private key can be recovered. Some schemes use standardized deterministic nonce generation to reduce risk, yet **that never justifies using a fixed seed to generate the private key itself**.

**Ed25519** uses a different signature computation than ECDSA, yet **private key generation still requires secure entropy**. Separate **KeyGen** and **Sign** policies during testing.

## 9. Post-Quantum Key Encapsulation: ML-KEM and Parameter Sets

**ML-KEM**, standardized in **FIPS 203**, is a module-lattice-based post-quantum **Key Encapsulation Mechanism**. It uses **named parameter sets**, not a scalar choice like RSA `keySize=3072`.

| ML-KEM Parameter Set | Public Encapsulation Key | Encapsulation Ciphertext | Shared Secret |
| --- | ---: | ---: | ---: |
| **ML-KEM-512** | 800 bytes | 768 bytes | 32 bytes |
| **ML-KEM-768** | 1184 bytes | 1088 bytes | 32 bytes |
| **ML-KEM-1024** | 1568 bytes | 1568 bytes | 32 bytes |

These byte sizes describe the **standard encodings** of public keys/ciphertexts/shared secrets, not security strength in bits. Parameter sets correspond to different **security categories** in the standard; selection depends on policy, threat model, performance, network size, and ecosystem compatibility.

```text
ML-KEM KeyGen(parameterSet) -> (encapsulationKey, decapsulationKey)
ML-KEM Encaps(encapsulationKey) -> (ciphertext, sharedSecret)
ML-KEM Decaps(decapsulationKey, ciphertext) -> sharedSecret
```

**ML-KEM is not a digital signature algorithm.** Post-quantum signatures belong to separate families, such as **ML-DSA** per **FIPS 204** with **ML-DSA-44/65/87** parameter sets. Never call an ML-KEM API expecting signatures, nor mix algorithms and non-standard formats manually.

### 9.1. JDK/Provider Support and Compatibility

**Standard Java 17 JCA/JCE must not be assumed to bundle ML-KEM or a unified KEM API out of the box.** Using ML-KEM requires selecting an evaluated **provider/library/JDK version** supporting the exact algorithm, parameter set, encoding, and protocol.

Checklist:

1. Does the provider implement true **ML-KEM** rather than an incompatible similar-sounding draft/variant?
2. Do parameter sets and public/private key encodings match the standard?
3. Where is the private decapsulation key stored, is it exportable, and does KMS/HSM support the operation?
4. Does the decapsulation API handle invalid ciphertexts and **implicit rejection** per spec?
5. Does the upper protocol authenticate public keys, apply KDF/AEAD, prevent downgrades, and track key ID/version?
6. When transitioning to classical + PQ hybrids, are the combiner and protocol specified/evaluated?

**Never hand-roll ML-KEM using simplified demo math and deploy it to production.**

## 10. KDFs, Passwords, and Inputs That Are Not Raw Key Generation

Not every "key" is created by drawing 32 random bytes. Systems may need to **derive** keys from an input secret or password. These mechanisms differ from generating a fresh standalone secret.

### 10.1. HKDF — Deriving Keys from Input Keying Material

**HKDF** takes input keying material with sufficient entropy to derive multiple domain-separated key materials. Inputs can include:

- **Input Key Material (IKM):** shared secret from ECDH/KEM or a suitable root secret.
- **Salt:** value for the extract step per spec; not a private key.
- **Info/context:** protocol identifier, version, purpose, tenant, or transmission direction per design.
- **Desired output length:** output bytes needed for the target algorithm; within KDF limits.

```text
ss = KeyAgreement / KEM shared secret
prk = HKDF-Extract(salt, ss)

keyEnc = HKDF-Expand(prk, info="app-v1|encrypt|tenant-A", 32 bytes)
keyMac = HKDF-Expand(prk, info="app-v1|mac|tenant-A", 32 bytes)
```

This is a **conceptual diagram**; in a real protocol use the exact **key schedule and `info` encoding specified**, rather than inventing ambiguous string concatenations. HKDF cannot turn weak or predictable inputs into higher-entropy secrets.

### 10.2. Password-Based KDFs

Passwords typically carry **far less entropy than 128/256-bit random keys**. If an application must derive keys from a password, use an appropriate password-based KDF such as **Argon2id**, **scrypt**, or **PBKDF2** where policy/compatibility dictates.

Typical parameters:

| Parameter | Meaning |
| --- | --- |
| **Salt** | Distinct value per password/verifier; usually non-secret. |
| **Memory cost** | RAM requirement for memory-hard functions like Argon2id/scrypt. |
| **Time/iteration cost** | Computational work factor; tune to system and risk. |
| **Parallelism** | Thread/lane count when supported by algorithm. |
| **Derived-key length** | Output length needed for valid purpose. |
| **Algorithm/version** | Enables migrating/rehashing when policies evolve. |
| **Pepper** (if used) | Separate secret protected inside secret store/KMS/HSM. |

Never call `SHA-256(password)` a strong AES-256 key merely because the digest is 256 bits. **Password entropy remains the weak link**, requiring brute-force defenses and separate password/pepper management.

### 10.3. Distinguishing Salt, Nonce, IV, and Seed

| Value | When Generated? | Needs Secrecy? | Rule to Remember |
| --- | --- | --- | --- |
| **Random key** | KeyGen, or derived key when applying a KDF. | **Yes**. | CSPRNG/entropy and proper key policy. |
| **CSPRNG seed/state** | DRBG initialization/management. | Sensitive and must be protected. | Never set fixed values in production. |
| **Password salt** | When creating password verifier or password KDF per policy. | Usually **no**. | Ensure distinct/unique values; store with verifier. |
| **AES-GCM nonce/IV** | **Each encryption** per key/scheme. | Usually no. | **Never reuse under the same key**. |
| **HKDF info/context** | When deriving keys per purpose/protocol. | Not necessarily. | Clear encoding and domain separation. |
| **Key ID** | When registering key/version. | Usually no. | Not a secret or self-standing proof of identity. |

## 11. Key Origin, Exportability, and Trust Environments

For the exact same algorithm, **where the key is created** determines different risk profiles.

| Origin | Benefits | Risks / Questions to Examine |
| --- | --- | --- |
| **HSM-generated non-exportable** | Private/secret key never leaves module in plaintext per policy. | Authorized workloads can still abuse `Sign`/`Decrypt`; depends on device backup/HA. |
| **Cloud KMS-generated** | Centralized IAM, key policies, auditing, and rotation. | Does provider API support desired algorithm and state? How broad are usage rights? |
| **Software-generated in Java** | Easy integration, flexible, fast app-side generation. | Key bytes/private keys live in process memory; must protect secrets and keystores. |
| **Imported key material** | Supports migration or interop with external systems. | Entropy source, export rights, wrapping transport, provenance, pre-import exposure. |
| **Derived from a master key** | Supports domain separation / key hierarchy via KDF. | Root key compromise affects many derived keys; must version and bind context. |

**Never equate "KMS creates keys" with "nobody can ever extract any secret."** Some services issue **plaintext DEKs** via `GenerateDataKey` for app encryption while keeping the KEK non-exportable. Document explicitly **which key types are exportable** and at which stages plaintext secrets may exist.

### 11.1. Non-Exportable Does Not Automatically Guarantee Business Data Safety

Suppose an HSM holds a non-exportable private signing key. If a signer account is stolen and holds `Sign` permission on the key, the attacker can create signatures **through the HSM**. This shows:

- **Key secrecy** and **operation authorization** are two distinct problems.
- Security officers / key admins must restrict grants/roles.
- Business applications must authenticate payload content and requesters prior to signing.
- Audits must track actor, request, key ID, purpose, and detect anomalies.

Likewise, if an account holds `Decrypt` on a multi-tenant KEK, blocking KEK export inside the HSM will not stop an attacker from calling the API to unwrap many DEKs.

### 11.2. Key Backup and Recovery

If a key is non-exportable, applications **must not assume raw private keys can be saved to backup files**. Use **KMS/HSM-supported backup/restore/replication mechanisms**, or plan data re-encryption to new keys before switching devices/providers.

Setting `exportable=false` in policy without running **restore drills** risks permanent data loss if an HSM fails or a KMS account closes.

## 12. Designing a Key Generation Request / Profile

A key-creation service should accept requests **approved or constrained by trusted profiles**. Never let clients pick weak algorithms arbitrarily or grant themselves private-key export rights.

**Illustrative** schema example, not standard AWS/Azure/Google/HSM syntax:

```json
{
  "profileId": "billing-prod-dek-v3",
  "owner": "billing-security",
  "tenantScope": "billing",
  "environment": "production",
  "keyType": "SYMMETRIC",
  "algorithm": "AES",
  "keySizeBits": 256,
  "securityTarget": "organization-approved",
  "purpose": "encrypt-invoice",
  "origin": "approved-kms",
  "exportabilityPolicy": "provider-controlled",
  "permittedOperations": ["ENCRYPT", "DECRYPT"],
  "activatedAt": "2026-12-01T00:00:00Z",
  "protectionExpiresAt": "2027-12-01T00:00:00Z",
  "rotationPolicy": "per-object-or-usage-budget",
  "usageBudgetRef": "policies/aes-gcm-prod-v2",
  "keyAdminRole": "billing-key-admin",
  "cryptoUserRole": "billing-writer-reader-separated",
  "policyVersion": 3
}
```

Distinguish:

- **Core KeyGen parameters:** `algorithm=AES`, `keySizeBits=256`, provider CSPRNG/HSM.
- **Usage policies:** `owner`, `purpose`, `permittedOperations`, `tenantScope`.
- **Lifecycle:** `activatedAt`, `protectionExpiresAt`, rotation, and key status.
- **Cipher behavior:** `usageBudgetRef`, describing AES-GCM nonce/tag/AAD policies.

These JSON fields are **functional examples**, insufficient on their own for a public-facing API. Production requires versioned schemas, profile allowlists, server-side validation, a source of truth, approvals, and auditing.

### 12.1. Concrete Profiles for Specific Key Types

| Key Profile | KeyGen Parameters | Post-Creation Usage |
| --- | --- | --- |
| `aes256-dek` | AES, 256-bit, approved CSPRNG/provider. | AES-GCM with protocol nonce/AAD/tag; bounded usage. |
| `hmac-sha256-partner` | HmacSHA256, high-entropy random secret, policy key size. | MAC with message format, anti-replay, and per-partner key ID. |
| `rsa-pss-signing` | RSA 3072-bit, e=65537, approved provider. | RSA-PSS profile with separate digest/MGF/salt length. |
| `ecdsa-p256` | EC, named curve P-256. | ECDSA digest and signature/encoding per protocol. |
| `ed25519-signing` | Ed25519 provider KeyGen. | Ed25519 signatures, trusted public verification key. |
| `x25519-agreement` | X25519 provider KeyGen. | ECDH/XDH + KDF/context, peer public-key binding. |
| `ml-kem-768-recipient` | ML-KEM-768 parameter set per FIPS 203. | Encaps/Decaps, KDF/AEAD, recipient authentication per protocol. |

**"Security strength = 128" is not a sufficient input** for a provider to guess everything. Key type/algorithm/parameter set must still be specified explicitly.

## 13. Java 17: Generating AES, HMAC, RSA, EC, Ed25519, and X25519 Keys

The example below uses JCA/JCE APIs included in **Java 17**. For specific algorithms, runtime execution depends on **installed providers, policy configuration, JDK build, and operating mode**. The code executes in-process to illustrate KeyGen; in production, prefer KMS/HSM where trust boundaries demand it.

**The code never logs raw key bytes/private keys, never uses fixed seeds, and never exports keys.**

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.RSAKeyGenParameterSpec;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyGenerationParametersDemo {

    static final SecureRandom RNG = new SecureRandom();

    static SecretKey newAes256() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static SecretKey newHmacSha256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static KeyPair newRsa3072() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(new RSAKeyGenParameterSpec(
                3072, RSAKeyGenParameterSpec.F4), RNG);
        return generator.generateKeyPair();
    }

    static KeyPair newEcdsaP256() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"), RNG);
        return generator.generateKeyPair();
    }

    static KeyPair newEd25519() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        // Algorithm has a fixed parameter set implied by the name Ed25519.
        return generator.generateKeyPair();
    }

    static KeyPair newX25519() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        // Used for key agreement, not Ed25519 signatures.
        return generator.generateKeyPair();
    }

    static boolean verifyEd25519Pair(KeyPair pair) throws Exception {
        byte[] message = "key-generation-self-test"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        SecretKey aes = newAes256();
        SecretKey mac = newHmacSha256Key();
        KeyPair rsa = newRsa3072();
        KeyPair p256 = newEcdsaP256();
        KeyPair ed25519 = newEd25519();
        KeyPair x25519 = newX25519();

        // Print algorithm names, NEVER print raw secrets or private keys.
        System.out.println("AES key algorithm: " + aes.getAlgorithm());
        System.out.println("HMAC key algorithm: " + mac.getAlgorithm());
        System.out.println("RSA public algorithm: " +
                rsa.getPublic().getAlgorithm());
        System.out.println("EC public algorithm: " +
                p256.getPublic().getAlgorithm());
        System.out.println("Ed25519 sign/verify self-test: " +
                verifyEd25519Pair(ed25519));
        System.out.println("X25519 public algorithm: " +
                x25519.getPublic().getAlgorithm());
    }
}
```

### 13.1. Explaining Each Parameter

1. `KeyGenerator.getInstance("AES")` selects the secret-key algorithm; `init(256, RNG)` specifies **256-bit key length** and the CSPRNG.
2. `KeyGenerator.getInstance("HmacSHA256")` chooses a **secret key for MAC**; `init(256, RNG)` illustrates key size without replacing message formatting or anti-replay policies.
3. `KeyPairGenerator.getInstance("RSA")` plus `RSAKeyGenParameterSpec(3072, F4)` fixes the modulus size and public exponent **65537**.
4. `KeyPairGenerator.getInstance("EC")` plus `ECGenParameterSpec("secp256r1")` picks **named curve P-256**, avoiding using a bare size "256" to stand for any ECC curve.
5. `Ed25519` selects a signature algorithm with a named preset parameter set; do not pass `ECGenParameterSpec("secp256r1")` to "configure" Ed25519.
6. `X25519` selects a key-agreement algorithm; not a signing key.
7. `verifyEd25519Pair` uses a non-sensitive test message to verify the public/private key pair operates, yet **is not a comprehensive proof of secure implementation**.
8. Code depends on the runtime provider; if the provider lacks support or policy forbids the config, the application must **fail closed**. Never silently fall back to weaker algorithms.

### 13.2. Limitations of the Example

- Private/secret keys generated in the JVM may exist in process memory; they **lack HSM non-exportable guarantees**.
- `SecureRandom` is a provider-backed abstraction, not proof that every entropy source satisfies every policy.
- This code generates keys in RAM for learning, **lacking key registry, IAM, cryptoperiods, tenant isolation, backups, secure deletion, or auditing**.
- Never call `getEncoded()` and log it to "check if the key looks right." If the provider permits export, doing so leaks the secret.
- A sign/verify self-test covers one functional slice; production requires provider validation, policy enforcement, negative tests, and wrong-key/tampered-data tests.
- When running in a FIPS-required mode, verify the **actual approved module/provider and configuration**, never assuming "JDK 17" implies certified compliance.
- Java 17 must not be assumed to bundle ML-KEM/ML-DSA. This lesson does not invent post-quantum APIs unsupported by the environment.

### 13.3. Why Not Serialize a Newly Created Private Key to JSON Immediately?

A "generate key then write private key to JSON" step easily defeats initial security goals:

- raw private keys can leak via logs, crash dumps, backups, and telemetry;
- JSON/Base64 is not encryption;
- key ID/trust metadata can be mixed up or tampered with;
- the key lifecycle lacks clear rotation/restore/deletion permissions;

In production, use **designed keystores, HSMs/KMSs, or secret storage**, permitting key export **only with documented justification and approval**; any export requires wrapping/encryption and access controls as a separate workflow.

## 14. Validating Parameters Before Calling KeyGen

A key-generation system must not let users pass arbitrary `algorithm` and `keySizeBits` straight to the provider. It needs **approved key-generation profiles**, validation, and fail-closed policies.

```mermaid
flowchart TD
    A["Key generation request"] --> B["Authenticate workload / admin"]
    B --> C["Load approved profile by ID"]
    C --> D{"Algorithm + parameter set allowlisted?"}
    D -->|"No"| R["DENY + audit"]
    D -->|"Yes"| E{"Purpose/tenant/owner and approval valid?"}
    E -->|"No"| R
    E -->|"Yes"| F["Select KMS/HSM or JCA provider per policy"]
    F --> G{"Random source, provider, capability ready?"}
    G -->|"No"| R
    G -->|"Yes"| H["KeyGen with standard parameters"]
    H --> I["Verify key reference and functional result"]
    I --> J["Register actual key ID/version, lifecycle, IAM"]
    J --> K["Audit + manage backup/rotation"]
```

### 14.1. Validation by Key Type

| Key Type | Minimum Checks |
| --- | --- |
| **AES secret** | Allowlist AES and key sizes, random source, key origin, `Encrypt/Decrypt` or `Wrap/Unwrap` rights. |
| **HMAC secret** | Digest algorithm and key size, entropy, purpose/partner isolation, and anti-replay profile. |
| **RSA key pair** | Modulus size policy, public exponent, provider, exact signing/encryption scheme at usage time. |
| **EC key pair** | Named curve allowlist, provider support, right key usages; public key input validation per protocol. |
| **Ed25519/X25519** | Match exact algorithm to signature/key agreement, check encoding/key ID, and protocol. |
| **ML-KEM** | Parameter set, exact FIPS 203 variant/provider, encoding, decapsulation behavior, and protocol suite. |
| **Derived key** | KDF algorithm, IKM entropy, salt, info/domain separation, output length, and key hierarchy. |

**Never implement "curve name not in allowlist, so try a weaker curve."** Any algorithm fallback must be policy-defined, protected against downgrades, and proven security-compatible.

### 14.2. Checks That Cannot Be Done by KeyGen Alone

A key pair can be generated properly yet the system still fails because:

- Public keys were distributed over an untrusted channel and substituted.
- Private `Sign` keys have overly broad permissions for unauthorized accounts.
- AES-GCM repeats nonces or omits authentication-tag verification.
- A KEM is treated as if it automatically authenticates the sender.
- Key ID/version is omitted from ciphertexts/wrapped DEKs, breaking decryption after rotation.
- Deactivated keys can still create new protections because policy exists only in the registry.
- Backups are not inventoried before destroying a KEK.

Therefore, validation must span **from generation through registration, usage, and destruction**.

## 15. Key Generation Parameters in KMS/HSM

An administrative key-creation request might look like this:

```text
Request:
  principal: approved-key-admin
  operation: GenerateKey
  profile: billing-prod-kek-v4
  keyType: symmetric
  algorithm: AES-256 (supported by provider)
  usage: WRAP/UNWRAP
  keyOrigin: provider-generated
  exportability: non-exportable per provider capability
  owner: billing-security
  tenantScope: billing-prod
  policyVersion: 12
  approvalRef: change-0248

Provider response:
  actualKeyId: provider-specific-immutable-reference
  providerState: created/active per workflow
  algorithm + version + audit operation reference
```

This is a **logical workflow**, not the exact request schema of a specific KMS. Some providers use symmetric keys only with `Encrypt/Decrypt` operations to wrap DEKs; not every service exposes a separate `WRAP` API or per-request `exportability` flag.

### 15.1. Distinguishing Algorithm, Mode, and State

When creating a key in KMS:

- **Algorithm**: AES, RSA, EC, HMAC, or other provider-supported algorithm.
- **Key spec/parameter set**: size, curve, exponent, type.
- **Permitted operations**: data-plane or management-plane capabilities per IAM.
- **Key material origin**: generated/imported/derived depending on provider.
- **Key state**: pending, active, disabled, scheduled deletion... depending on system.
- **Cryptoperiod**: cutoff after which the key may not create new protections per policy.
- **Backup/retention**: recoverability and historical data handling.

**Key state is not a mathematical parameter of KeyGen**, yet it determines **whether the key should be allowed for use**. Never treat "created successfully" as an automatic green light to issue production ciphertexts/signatures.

### 15.2. Questions to Ask Your KMS/HSM Provider

1. Does it support the exact approved algorithm and parameter set?
2. Within which boundary do RNG/DRBG, keygen, and key validation run?
3. Is key material **non-exportable** under the deployed mode/configuration?
4. How do key backup/replication/recovery work, and who can execute them?
5. Does key policy separate `Sign`, `Decrypt`, `GenerateMac`, `Wrap/Unwrap`, `Decapsulate`, and admin operations?
6. Where are key ID/version/attestation/provenance and audits recorded?
7. On provider unavailability/entropy failure, how does the API fail? Are forbidden fallbacks disabled?
8. Is there a state permitting **historical decrypt** while blocking **new encrypt** after the cryptoperiod?
9. How are rotation, key aliases, scheduled deletion, and dependent-data checks supported?
10. Does the provider natively support **ML-KEM** or PQ algorithms, or only via an external library?

Read the authorized provider documentation during **actual deployment**; never guess capabilities from product marketing names.

## 16. Designing Tests and Negative Tests

An effective test suite must verify both **success paths** and invalid configurations.

| Test Scenario | Expected Outcome |
| --- | --- |
| Profile-approved AES-256 | KeyGen succeeds, right key reference/algorithm, no secret logged. |
| Request AES-40 or unlisted size | Rejected before KeyGen. |
| RSA modulus size below policy minimum | Rejected; no silent fallback. |
| RSA public exponent outside allowlist | Rejected or clear policy error. |
| Unapproved ECC curve | Rejected; never switched to another curve without approval. |
| Attempt to use Ed25519 private key for X25519 agreement | API/protocol rejects mismatched key type. |
| Random provider error or unready state | Fail closed; never fall back to timestamps/weak random. |
| KMS lacks algorithm/parameter set support | Returns error; never falls back to less secure algorithm. |
| Metadata-only principal requests key creation | Denied, audited, returns no material. |
| Create key in tenant A attempting to attach to tenant B | Denied by IAM/ownership. |
| Deactivated key requested for new encryption/signing | Denied at enforcement point. |
| Export requested on non-exportable signing key | Denied; triggers alert if appropriate. |
| KeyGen succeeds yet registry/audit write fails | Workflow detects and resolves inconsistent state. |
| Wrong key pair or tampered public key | Sign/verify or agreement test fails properly. |
| After rotation, old backup needs old key version | Restore/drill succeeds with valid permissions or follows migration plan. |

### 16.1. Test/Audit Evidence

Record **without secrets**:

- Profile ID, algorithm, parameter set/size, provider, key origin.
- Actual key ID/version, public key fingerprint if appropriate, key purpose, owner.
- Actor, approval/change ID, timestamp, outcome, provider operation ID.
- Key state, policy version, policy security level, functional check evidence.
- Discrepancies between registry and KMS/HSM, entropy/provider errors, and remediation actions.

**Never record** seeds, raw key bytes, private keys, plaintext DEKs, HMAC secrets, or shared secrets. Hashing key material directly does not automatically make logging it safe; fingerprints belong only to **public keys or explicitly publishable data** by design.

## 17. Key Generation and the Key Lifecycle

Generating a key is **a starting point**, not the end of security management.

```mermaid
sequenceDiagram
    autonumber
    participant Owner as Key Owner
    participant Sec as Security/Approver
    participant Gen as Key Generation Service
    participant KMS as KMS/HSM
    participant Reg as Key Registry
    participant Work as Authorized Workload
    Owner->>Sec: Request key purpose/security target/lifetime
    Sec-->>Gen: Approved generation profile
    Gen->>KMS: KeyGen(algorithm, parameters, origin/policy)
    KMS-->>Gen: actualKeyId + metadata/provenance
    Gen->>Reg: Register key/version/state/owner/cryptoperiod
    Reg-->>Work: Key reference and granted permissions
    Work->>KMS: Purpose-matched crypto operation
    KMS-->>Work: Result per API
    Note over Owner,Reg: Track usage, rotation, and dependencies
    Sec->>Reg: Deactivate/retire per policy
    Note over KMS,Reg: Historical decrypt/verify, backup/retention
    Sec->>KMS: Destroy once dependencies and legal holds clear
```

### 17.1. Policy-Compliant Creation Fails Without Metadata

Before activating, ensure:

- **Unique actual key ID/version**: avoid relying solely on a `current` alias.
- Exact **algorithm/parameter set**, including provider origin.
- **Owner/tenant/environment/purpose** and permitted operations.
- **Cryptoperiod**: `activatedAt`, `protectionExpiresAt`, rotation due date.
- **Recovery/retention**: data dependencies, backups, and restore capability.
- **IAM/key policy**: who may create, administer, sign, encrypt, decrypt, wrap, destroy.
- **Audit**: request, approval, actor, provider operation reference.
- **Lifecycle state**: pre-active/active/deactivated/compromised/archived/destroyed per design.

If inventory registration fails after KMS successfully creates a key, never leave an **orphan key** unattended. Implement idempotency, reconciliation, and policy-driven cleanup workflows; never log or export secrets to "recover" manually.

### 17.2. Rotation and Legacy Data Security

Suppose a new KEK is generated with proper AES-256 parameters, while old data remains wrapped under the old KEK. Decide between:

- **Rewrap:** same DEK rewrapped under the new KEK; payload ciphertext can stay intact.
- **Re-encrypt:** generate a fresh DEK, re-encrypt payloads with fresh nonces/tags.

If an **old DEK was compromised**, rewrapping does not erase the adversary's knowledge of that DEK. If an **old KEK was compromised**, captured wrapped DEKs may already be opened. New key generation **does not automatically restore historical secrecy**; trigger incident response and assess impacted data.

## 18. Scenario: Java Application Handling Invoices, Tokens, and Webhooks

A payment platform requires three key groups:

**A. Invoice encryption**

- Key profile `billing-aes-dek` selects a fresh **AES-256 secret** generated from an appropriate random source.
- Key profile `billing-kek` selects a KEK inside KMS/HSM capable of wrapping/unwrapping DEKs with dedicated permissions and cryptoperiod.
- Writer uses **AES-GCM** with protocol nonce/AAD/tag, storing wrapped DEK, actual KEK ref, and key ID/version.
- Recovery workflows hold read permissions for historical data; never encrypt new data under old DEKs outside policy.

**B. Identity token signing**

- Key profile `jwt-ed25519` selects **Ed25519** for signing, with a non-exportable private key where provider-supported.
- Public keys are published from a trusted source; verifiers check issuer, audience, token expiry, and allowed algorithms.
- Rotation requires **publish-before-use**, separating the new-signing cutoff from the window still needing verification of old tokens.
- Never use the signing key for X25519 agreement or HMAC.

**C. Partner webhooks**

- Key profile `partner-hmac` creates a separate **HMAC-SHA256** secret per partner.
- Attach key ID/version, rollover windows, secret-provisioning rights, and secure distribution channels.
- MAC protects a message format carrying timestamp/nonce/request ID; receivers enforce anti-replay.
- Partner A's HMAC secret is never shared with Partner B.

### 18.1. Comparison Configuration Table

| Service | KeyGen Parameters | Additional Policy Needed |
| --- | --- | --- |
| Invoices | AES-256 DEK, KMS-managed KEK. | AEAD nonce/tag, tenant scope, DEK/KEK rotation, restore. |
| JWT | Ed25519 key pair. | `Sign` grants, JWKS, `kid`, issuer trust, token TTL, audit. |
| Webhooks | Random HmacSHA256 secret. | Key distribution, anti-replay, partner isolation, overlap window. |
| ECDH internal channel | X25519 key pair. | Peer authentication, key schedule/HKDF, ephemeral key lifetime. |
| Post-quantum messaging | Approved ML-KEM parameter set. | KDF/AEAD, recipient trust, key storage, PQ/hybrid protocol. |

**You cannot "standardize" on a single key type for every service** while preserving proper cryptographic guarantees and governance.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using `Random` or timestamp seeds for AES keys. | Keys are predictable despite 256-bit length. | Approved CSPRNG/DRBG/provider with health/failure handling. |
| Treating key length as security strength across all algorithms. | Compares RSA-2048 to AES-256 inaccurately. | Choose algorithms and security levels from proper tables/threat models. |
| Omitting RSA public exponent/parameter profiles. | Relies on provider defaults that may violate policy. | Specify approved specs and verify provider behavior. |
| Generating ECC with arbitrary client-supplied curve names. | Weak/incompatible curves or downgrade attacks. | Allowlist named curves and algorithm/key usages. |
| Using an Ed25519 key pair as an X25519 key pair. | Mixes primitives and violates protocols. | Generate separate keys; validate type and purpose. |
| Treating RSA-OAEP padding hashes as RSA keygen parameters. | Confuses algorithmic layers, misconfigures operations. | Separate KeyGen parameters from operation parameters. |
| Treating AES-GCM nonce as a secret created once at keygen. | Reuses nonces across multiple encryptions. | Generate/allocate nonces **per operation**, guaranteeing per-key uniqueness. |
| Reusing one AES secret as both DEK and KEK. | Increases cross-protocol risk and blast radius. | Separate key purposes and key hierarchy. |
| Hashing a password with SHA-256 and calling it a strong AES-256 key. | Low password entropy allows easy brute force. | Password KDF with salt/cost plus threat-model assessment. |
| Concatenating shared secrets and hashing without a protocol. | Lacks domain separation and security proofs. | Specified key schedules/combiners with downgrade protection. |
| Picking ML-KEM-768 with a non-compliant/incompatible provider encoding. | Breaks interoperability or invalidates security claims. | Verify FIPS 203 variants, parameters, and protocols. |
| Logging raw private keys/HMAC secrets to audits for verification. | Exposes key material through logs and backups. | Store only metadata/provenance and appropriate public evidence. |
| Skipping IAM on `Sign`/`Decrypt` for non-exportable keys. | Compromised workloads still abuse APIs. | Least privilege, business authorization, audits/alerts. |
| Not checking KMS/HSM algorithm support. | Broken fallbacks or unusable keys. | Policy-based provider capability negotiation, fail closed. |
| Creating keys without storing actual key ID/version. | Unable to decrypt/switch keys properly after rotation. | Registry and envelope metadata. |
| Deleting old KEK immediately after new KEK KeyGen succeeds. | Old backups/wrapped DEKs become unopenable. | Dependency inventory, rewrapping, restore drills. |
| Not tracking invocation counts on AES-GCM keys. | Nonce collision / usage-limit risk before expiration. | Usage budgets and rotation triggers. |
| Treating `SecureRandom.getInstanceStrong()` as a FIPS guarantee. | Misjudges provider/operating mode. | Inspect actual module/provider, mode, and compliance requirements. |

## 20. Checklist Before Using a Newly Generated Key

1. **Purpose:** Is the key for Encrypt, Wrap, Sign, MAC, Agreement, KEM, or Derive?
2. **Algorithm:** Are the algorithm and parameter set on the organization's allowlist/standards?
3. **Security level:** Do key length, RSA modulus, ECC curve, or ML-KEM set match the threat model?
4. **Entropy:** Do CSPRNG/DRBG or provider RNG have proper initialization/reseeding and fail-closed behavior?
5. **Algorithm-specific parameters:** Were RSA exponent, EC named curve, and ML-KEM parameter set verified?
6. **Layer separation:** Are nonce/IV, OAEP/PSS, HKDF context, and AEAD tags configured **at usage time**, distinct from KeyGen?
7. **Provider:** Does KMS/HSM/JCA support the policy-required algorithm, format, and operations?
8. **Origin/exportability:** Is it clear whether private/secret keys leave HSM/KMS, with valid import/backup/restore paths?
9. **No secret leakage:** Are logs, heap dumps, CI pipelines, configs, and test outputs free of raw keys?
10. **Key profile:** Are owner, tenant, purpose, environment, allowed operations, and policy version explicit?
11. **Key ID/version:** Is the actual immutable key reference registered and recorded in ciphertext/signature metadata?
12. **IAM:** Are Generate, Sign, Encrypt, Decrypt, Wrap, Export, and Destroy segregated under least privilege?
13. **Key validation:** Are key-pair tests/validations, provider error paths, and negative tests in place?
14. **Usage budget:** Are invocation/byte caps, AES-GCM nonce strategies, and cryptoperiods defined?
15. **Rotation:** Are there plans for key replacement, public-key rollout, historical decrypt/verify, and rewrapping/re-encryption?
16. **Recovery:** Can key backups/replicas or restore paths be tested, especially for non-exportable keys?
17. **Audit:** Are requester/creator/approver, provider operation IDs, and key metadata logged without exposing secrets?
18. **Compromise:** Is there a playbook if the random provider is weak, a key leaks, or an actor is over-privileged?
19. **Destruction:** Are old keys destroyed only after dependent data, retention, and legal holds clear?
20. **Crypto agility:** If an algorithm or provider changes, can we migrate without losing data or breaking trust?

## 21. Self-Check Questions

1. Which core parameters does a key generation request need? Which fields are purely administrative metadata?
2. Why does a 2048-bit RSA modulus not make RSA stronger than a 256-bit AES key?
3. When choosing an RSA signing key, how do `nBits` and public exponent `e` relate to KeyGen, and which step owns `PSS salt length`?
4. Why are `secp256r1` and `Ed25519` not interchangeable simply because both involve ECC?
5. What is an X25519 private key used for? Why not pass it straight to the Ed25519 `Sign` API?
6. Why do `SecureRandom` and the entropy source matter more than merely passing `keySize=256`?
7. If an application clones multiple VMs from a snapshot, what RNG state risks must be evaluated?
8. Is a 96-bit AES-GCM nonce an AES key-generation parameter or a per-encryption parameter? What happens if a nonce repeats under the same key?
9. In envelope encryption, why should DEK and KEK have separate key purposes/lifecycles even though both are AES-256?
10. Does a 256-bit HMAC-SHA256 secret derived from a guessable password automatically achieve 256-bit security?
11. How do HKDF salt/info differ from password salts, AES-GCM nonces, and DRBG seeds?
12. What are the standard ML-KEM parameter sets called? Why cannot ML-KEM substitute for ML-DSA signing?
13. Why must Java 17 not be assumed to support ML-KEM merely because `KeyPairGenerator` exists?
14. If a key is non-exportable inside an HSM, can a workload still abuse `Sign` or `Decrypt`?
15. When KMS creates a key successfully yet registry persistence fails, how must the system handle the "orphan key"?
16. Which tests prove a system does not fall back to weak algorithms when a provider fails?
17. If an RSA public key is unauthenticated, does good RSA-OAEP stop an attacker from substituting the recipient key?
18. If a DEK is compromised, does creating a new KEK and rewrapping the old DEK restore lost confidentiality?
19. Why do proper KeyGen parameters not replace key inventory, cryptoperiods, IAM, and auditing?
20. If asked to select profiles for signatures, partner webhook HMACs, and key exchange, how would you choose three distinct algorithms/parameter sets and verify interop?

**Remember:** **Key generation parameters establish a key's cryptographic foundation, yet do not by themselves secure the entire system**. Select the exact **algorithm, security strength, parameter set, and CSPRNG/DRBG**, separate KeyGen from nonce/KDF/signature parameters, explicitly record **purpose, key origin, exportability, and policy**, protect keys inside **KMS/HSM** where appropriate, enforce **IAM/auditing**, and design **rotation, backup, deactivation, incident response, and destruction** from the moment a key is created.
