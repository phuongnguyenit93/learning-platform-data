# Key Length: Recording and Evaluating Key Lengths in a Key Inventory

> **Chapter:** Key inventory  
> **Lesson:** Key length  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — managing the cryptographic key lifecycle from creation, provisioning, storage, usage, rotation, and revocation to destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Why Must a Key Inventory Record Key Length?

An enterprise runs multiple Java services:

- `Order Service` encrypts orders using AES-GCM.
- `Payment Gateway` signs messages with RSA-PSS.
- `Webhook Verifier` authenticates requests with HMAC-SHA-256.
- `Archive Service` receives DEKs via a key-establishment mechanism.
- KMS/HSM safeguards KEKs and private keys and executes cryptographic operations.

During an inventory review, a report lists:

```text
key-001: 256 bit
key-002: 3072 bit
key-003: 256 bit
key-004: 256 bit
```

These numbers **cannot tell you** which keys are strong, which are weak, which algorithms are in play, or which keys need replacement. `3072 bit` could be an RSA modulus size, while `256 bit` might be an AES key, an elliptic-curve group size, an HMAC key length, or a KDF output length. They **do not mean the same thing**.

**Key length** describes the length of a piece of key material or an associated parameter, usually measured in **bits**. In a **key inventory**, always store **key length alongside algorithm, purpose, key type, parameters, version, and policy**.

> **Core principle:** Key length is a necessary attribute of a key, yet **insufficient to determine cryptographic strength**. You must evaluate *algorithm + parameter set + security strength + entropy + lifecycle + implementation*.

### After This Lesson, You Will Be Able To

1. Distinguish **key length**, **key size**, **security strength**, **entropy**, **digest/tag length**, and **encoding length**.
2. Correctly interpret sizes for AES, RSA, ECC/Ed25519/X25519, HMAC, and other cryptographic families.
3. Explain why a 3072-bit RSA key is not equivalent to a 3072-bit AES key.
4. Design inventory fields for key length, parameters, and source evidence.
5. Use Java 17 to inspect selected key metadata **without logging secret material**.
6. Spot weak keys, keys with unknown sizes, mismatched purposes, or keys nearing end of life.
7. Plan safe rotation/migration across KMS/HSM, DEK/KEK, ciphertexts, and digital signatures.
8. Apply appropriate IAM, auditing, and automated validation rules.

---

## 2. Commonly Confused Concepts

### 2.1. Key Length vs. Key Size

In many references, **key length** and **key size** are used nearly interchangeably for the size of a key or key parameter. Still, the unit and measured target must be unambiguous.

| Attribute | Example | Proper Interpretation |
|---|---|---|
| `symmetricKeyBits` | 256 | Actual AES key length is 256 bits (32 bytes). |
| `rsaModulusBits` | 3072 | RSA modulus length is ~3072 bits, not 3072 bits of security strength. |
| `ecGroup` | `secp256r1` | Elliptic curve group used; not simply an arbitrary 256-bit key string. |
| `ecOrderBits` | 256 | Bit length of the EC group order; not serialized key size. |
| `hmacKeyBits` | 256 | Length of secret key material for HMAC; distinct from tag length. |
| `digestBits` | 256 | SHA-256 output length; **not a key length**. |
| `tagBits` | 128 | Authentication tag length, e.g., AES-GCM; **not a key length**. |
| `encodedBytes` | 450 | Byte size of a PEM/DER encoding; never infer security strength from byte count. |

Therefore, avoid a single generic column `length=256` claiming to describe every key. If you must use a field named `keyLengthBits`, pair it with `keyType`, `algorithm`, `parameterSet`, and a clear definition of **what that length measures**.

### 2.2. Bits and Bytes

One byte equals 8 bits:

\[
\operatorname{bits}=8\times\operatorname{bytes}
\]

Examples:

| Bit Length | Corresponding Bytes | Context |
|---:|---:|---|
| 128 bits | 16 bytes | AES-128 key or 128-bit tag, depending on the field |
| 192 bits | 24 bytes | AES-192 key |
| 256 bits | 32 bytes | AES-256 key |
| 384 bits | 48 bytes | A 384-bit output |
| 512 bits | 64 bytes | SHA-512 digest length; not automatically a key length |

**Never store `32` as `keyLength` without units.** `32` could mean 32 bytes (256 bits) or 32 bits—a massive security difference.

### 2.3. Encoding Length Is Not Security Strength

A public key may be stored as:

```text
-----BEGIN PUBLIC KEY-----
...
-----END PUBLIC KEY-----
```

PEM typically Base64-encodes DER data and wraps it with header/footer lines. File size also includes algorithm OIDs, ASN.1 framing, and metadata. Thus:

```text
length(PEM file) != bit count of private/public key
length(Base64 string) != security strength
length(DER data) != RSA modulus size
```

To get RSA key size, read the **modulus bit length** from the public key object/API. For EC, read the **curve name and group parameters**. For KMS/HSM keys, rely on metadata from trusted provider APIs.

### 2.4. What Is Security Strength?

**Security strength** is commonly expressed in bits of equivalent security: the approximate computational work required to break a scheme under an assumed attack model and cryptographic assumptions.

Illustrative table of classical security strength for common schemes:

| Mechanism | Key Size / Parameter | Approximate Security Strength |
|---|---|---|
| AES-128 | 128-bit key | 128 bits |
| AES-192 | 192-bit key | 192 bits |
| AES-256 | 256-bit key | 256 bits |
| RSA | 2048-bit modulus | ~112 bits |
| RSA | 3072-bit modulus | ~128 bits |
| RSA | 7680-bit modulus | ~192 bits |
| RSA | 15360-bit modulus | ~256 bits |
| ECC on suitable group | ~256-bit group order | ~128 bits |
| ECC on suitable group | ~384-bit group order | ~192 bits |
| ECC on suitable group | ~521-bit group order | ~256 bits |
| Ed25519/X25519 | Dedicated parameter set | ~128 bits classically |

These are **approximate classical references assuming the algorithm, curve, and implementation meet assumptions**; they are not absolute security guarantees or universal legal compatibility tables. Emerging requirements, particularly post-quantum, must be evaluated against current standards and organizational policy.

**Wrong:** choosing RSA-2048 because `2048 > 256` and assuming it is stronger than AES-256.  
**Right:** comparing *security strength and purpose* within recognized frameworks while assessing deployment conditions.

### 2.5. Output Length Alone Does Not Increase Entropy

Suppose:

```text
passphrase = "password123"
KEK = PBKDF2(passphrase, salt, cost, 32 bytes)
```

`KEK` may be 256 bits long, yet its real unpredictability still hinges on the passphrase, the password KDF, and an attacker's offline cracking capability.

**You cannot claim a KEK holds 256 bits of entropy just because the output array is 32 bytes.** Similarly, hashing a timestamp with SHA-256 does not yield a strong AES-256 key.

---

## 3. Key Length by Algorithm Family

### 3.1. Symmetric AES Keys

AES per FIPS 197 uses keys of:

- **AES-128:** 128 bits (16 bytes).
- **AES-192:** 192 bits (24 bytes).
- **AES-256:** 256 bits (32 bytes).

All three are defined AES variants, each with distinct security margins and performance profiles.

```text
algorithm = AES
keyLengthBits = 256
mode = GCM
nonceLengthBits = 96
tagLengthBits = 128
```

In this example:

- `keyLengthBits=256` is the **AES key** length.
- `nonceLengthBits=96` is the nonce/IV size.
- `tagLengthBits=128` is the authentication tag length.

Never treat `tagLengthBits` or `nonceLengthBits` as another type of key length.

**AES-GCM does not inherently prevent replay.** It protects confidentiality and integrity of a ciphertext under a DEK, nonce, and AAD. Nonces must never repeat under the same key, yet an unmodified old ciphertext can still be replayed unless business state rejects it.

### 3.2. DES, 3DES, and Legacy Keys

A legacy system might report:

```text
DES key length: 64 bit
```

DES has **56 effective key bits**, with remaining bits serving as parity. Reading a 64-bit byte representation as 64-bit strength is incorrect.

Likewise, 3DES/TDEA key-material size and effective strength depend on keying options and security limits. These legacy algorithms are restricted or disallowed for new designs under modern policies.

In inventory, record:

```text
algorithm = DES or TDEA
keyType = symmetric
status = LEGACY_REMEDIATION
policyDecision = REPLACE
```

Migration must account for decrypting historical ciphertexts, backups, and compliance rules—never blindly delete legacy keys still needed for unmigrated data.

### 3.3. RSA Keys

For RSA, the standard metric is **modulus bit length**, e.g.:

```text
RSA modulusBits = 2048
RSA modulusBits = 3072
RSA modulusBits = 4096
```

RSA modulus length is neither private-key entropy nor 1:1 comparable with AES strength. Under standard benchmarks, RSA-2048 provides ~112-bit security and RSA-3072 provides ~128-bit security. RSA-4096 sits between standard levels and **should not casually be labeled 192-bit security**.

In key inventory, store:

```yaml
algorithm: RSA
keyClass: ASYMMETRIC_PRIVATE
modulusBits: 3072
publicExponent: 65537
purpose: SIGN
signatureScheme: RSASSA-PSS
hash: SHA-256
```

This is illustrative metadata. For RSA, **modulus size alone is insufficient**: evaluate padding, hash, valid exponent, key generation origin, private-key exportability, and key usage controls.

Distinguish:

- **RSA-PSS** for digital signatures.
- **RSA-OAEP** for encryption / small key-material transport.
- **RSA raw/NoPadding** is unsuitable for general-purpose secure designs.
- **PKCS#1 v1.5** exists for legacy compatibility and requires risk/standard evaluation.

A 3072-bit RSA key **does not secure** a system if the app uses broken padding, trusts unauthenticated public keys, or commits the private key to source control.

### 3.4. ECC, ECDSA, and ECDH

Elliptic-curve keys are best described by **group/curve name** rather than a single integer bit count:

| Group Name | Approximate Parameter | Classical Security Strength |
|---|---|---|
| `secp256r1` / P-256 | ~256-bit EC group | ~128 bits |
| `secp384r1` / P-384 | ~384-bit EC group | ~192 bits |
| `secp521r1` / P-521 | ~521-bit EC group | ~256 bits |
| Ed25519 | EdDSA parameter set | ~128 bits |
| X25519 | X25519 key-agreement parameter set | ~128 bits |

**ECC key size is not file size.** EC public keys can be stored compressed/uncompressed or wrapped in SPKI or certificates, producing very different byte sizes.

Avoid policies like:

```text
if keyLengthBits >= 256:
    allowEveryAlgorithm()
```

because `RSA-256` is nowhere near `AES-256`, and `P-256` differs completely from `RSA-256`. Evaluate **algorithm family + named parameter set**.

### 3.5. Ed25519 and X25519

The numbers in `Ed25519` and `X25519` **must never be read as 25519-bit keys**. They are scheme names tied to defined parameters.

- **Ed25519:** EdDSA-based digital signature algorithm.
- **X25519:** Montgomery-curve ECDH key-agreement scheme.

They are not interchangeable merely because both relate to Curve25519. A keypair intended for signing should not casually be used for key agreement.

Inventory should record:

```text
algorithm = Ed25519
keyPurpose = DIGITAL_SIGNATURE
parameterSet = Ed25519
```

or:

```text
algorithm = X25519
keyPurpose = KEY_AGREEMENT
parameterSet = X25519
```

**Never measure an Ed25519 PEM/DER file size and report it as the true key length.**

### 3.6. HMAC: Key Length Differs from Digest and Tag Length

HMAC-SHA-256 involves three easily confused lengths:

```text
algorithm = HmacSHA256
keyLengthBits = 256         # e.g., random 32-byte HMAC key
hashOutputBits = 256        # 32-byte SHA-256 digest
transmittedTagBits = 256    # full 32-byte tag, if protocol sends full tag
```

HMAC accepts keys of various lengths per its key-normalization rules. In many applications, a **random 256-bit HMAC key** is a clean choice; never pad a short password to 32 bytes and call it a strong 256-bit key.

Protocols may truncate HMAC tags within standard and policy bounds, yet key length and tag length remain **two separate attributes**. An overly short tag weakens forgery resistance even with a long secret key.

### 3.7. Finite-Field DH and Key Establishment

For finite-field Diffie–Hellman, record the group and modulus size along with subgroup order and domain parameters; a lone `dhKeyBits` integer is insufficient to assess strength.

For ECDH/X25519, record the **named group** and validate key shares properly rather than trusting serialized public-key length. Key-establishment security also depends on peer authentication, transcript binding, freshness, replay protection, and KDF.

### 3.8. Post-Quantum Cryptography: Parameter Set Names Are Not Key Lengths

Post-quantum algorithms have **public key**, **private key**, and **ciphertext/signature** sizes very different from RSA/ECC. Standardized families like **ML-KEM** (FIPS 203) and **ML-DSA** (FIPS 204) define named parameter sets and security categories.

**Never read a number inside a parameter set name as the private key bit count or exact security strength.** For PQC, inventory should capture:

- Standard algorithm, parameter set, and version.
- Key kind: public/private/seed or key handle.
- Serialized sizes (if tracked), **kept separate from security category**.
- Purpose and usage constraints; hybrid composition if applicable.
- Supporting provider/firmware and cryptoperiod/migration policy.

Post-quantum security strength **cannot simply be swapped into classical AES/RSA/ECC tables**. Follow active standards and transition guidance in force at evaluation time.

---

## 4. Key Length and Security Strength: Embedding into Policy

### 4.1. Practical Tiering Table

An organization may adopt illustrative policy tiers such as:

| Tier | Illustrative Target | Contextually Suitable Algorithms |
|---|---|---|
| **Modern baseline** | ~128-bit classical security | AES-128; RSA-3072; P-256; Ed25519/X25519 where appropriate |
| **High-value / long-lived data** | Higher margins per policy | AES-256, stronger EC groups, or PQC/hybrid per threat model |
| **Legacy needing migration** | Below baseline or deprecated by policy | RSA-1024, DES, many 3DES configs, disallowed algorithms |
| **Unknown/unverified** | Missing size, algorithm, or origin | Must collect/reconcile before asserting compliance |

This is an **illustrative table**, not an automatic approval list across all industries, laws, or timeframes. Policies must reflect standards, protection lifetimes, operating environments, threat models, certifications, and permitted algorithms.

### 4.2. Why Isn't RSA-2048 Always Banned Immediately?

Policies often include transition windows or permit legacy verification/decryption under explicit constraints. Distinguish:

- Generating new keys.
- Signing/encrypting new data.
- Verifying historical signatures.
- Decrypting old ciphertexts.
- Retaining or destroying keys per retention rules.

**Never take a simple threshold and auto-delete all RSA-2048 keys.** Analyze dependent systems, evidence retention lifetimes, allowed operations, and upgrade schedules.

### 4.3. Never Upgrade Key Length While Ignoring Mode and Context

AES-256-CBC does not gain authenticated encryption just because it shares a 256-bit key with AES-256-GCM. Similarly:

- RSA-3072 signing inside a flawed protocol remains vulnerable.
- HMAC-SHA-256 with a 256-bit key remains replayable without nonces or state.
- Unauthenticated P-256 ECDH remains vulnerable to MITM.
- 256-bit AES-GCM still breaks completely if a nonce is reused under the same key.

**Key size is one inventory attribute, not a comprehensive security evaluation.**

---

## 5. Metadata Fields Needed in a Key Inventory

### 5.1. Minimum Field Set

An inventory record can include:

| Field | Example | Meaning |
|---|---|---|
| `keyId` | `orders-dek-v7` | Unique ID within system scope. |
| `keyVersion` | `7` | Material version, distinct from alias. |
| `algorithm` | `AES`, `RSA`, `Ed25519` | Primary primitive. |
| `parameterSet` | `AES-256`, `secp256r1`, `ML-KEM-768` | Specific group/parameter set where applicable. |
| `keyType` | `SYMMETRIC`, `PUBLIC`, `PRIVATE` | Material/handle kind. |
| `lengthKind` | `SYMMETRIC_KEY_BITS`, `RSA_MODULUS_BITS` | **What the measurement represents**. |
| `keyLengthBits` | `256`, `3072` | Numeric value in bits, where meaningful. |
| `securityStrengthBits` | `128` | Estimated **per policy and algorithm**; never copied blindly from key length. |
| `keyPurpose` | `ENCRYPT`, `SIGN`, `HMAC`, `WRAP` | Approved usage purpose. |
| `keyOrigin` | `KMS_GENERATED`, `HSM_GENERATED`, `IMPORTED` | Generation/import provenance. |
| `exportPolicy` | `NON_EXPORTABLE` | Whether raw material can leave boundary. |
| `owner` | `orders-team` | Accountable unit. |
| `tenant/environment` | `tenant-42`, `prod` | Usage boundary. |
| `lifecycleState` | `ACTIVE`, `DISABLED`, `DESTROY_PENDING` | Lifecycle state. |
| `createdAt`, `rotateBy` | UTC ISO 8601 | Creation time and rotation deadline. |
| `sourceRef` | KMS key ARN/URI or handle | Metadata reference; **never contains raw key**. |
| `policyVersion` | `crypto-policy-2026-v3` | Evaluated policy version. |
| `lastVerifiedAt` | UTC ISO 8601 | Most recent verification timestamp. |

Not every field applies to every key. An Ed25519 key carries a parameter set name rather than an RSA-style integer modulus length. Some HSMs report `keySizeBits` under vendor conventions; normalize against raw metadata and `lengthKind`.

### 5.2. Example JSON Record

```json
{
  "keyId": "archive-signing-prod-v3",
  "keyVersion": "3",
  "algorithm": "RSA",
  "parameterSet": "RSA-3072",
  "keyType": "ASYMMETRIC_PRIVATE",
  "lengthKind": "RSA_MODULUS_BITS",
  "keyLengthBits": 3072,
  "securityStrengthBits": 128,
  "keyPurpose": "DIGITAL_SIGNATURE",
  "signatureScheme": "RSASSA-PSS",
  "owner": "archive-service",
  "environment": "prod",
  "keyOrigin": "HSM_GENERATED",
  "exportPolicy": "NON_EXPORTABLE",
  "lifecycleState": "ACTIVE",
  "createdAt": "2026-06-01T00:00:00Z",
  "rotateBy": "2027-06-01T00:00:00Z",
  "policyVersion": "crypto-policy-example-v1",
  "sourceRef": "kms://example/archive-signing-prod-v3",
  "lastVerifiedAt": "2026-11-28T00:00:00Z"
}
```

This is an **illustrative record**, not a real key or vendor KMS API schema. `securityStrengthBits=128` reflects an **approximate** classical equivalence for RSA-3072; compliance decisions require additional policy, signing scheme, and operational checks.

### 5.3. Never Store Raw Keys in the Inventory

**Inventory is a metadata catalog, not a duplicate secret store.**

Never store these fields in general lookup tables:

```text
privateKeyPem
secretKeyBase64
rawDek
passwordDerivedKek
hmacSecret
recoverySeed
```

Even raw public keys, if stored where required, need source validation, integrity, trust mapping, and metadata-leakage controls. For tracking keys, stick to **key IDs, public fingerprints, resource ARNs/URIs, or HSM object handles**.

### 5.4. Key ID and Alias Are Not Key Material

An alias such as:

```text
alias/orders-data-prod
```

can repoint from key version `v3` to `v4` upon rotation. Inventory must track **immutable key versions** to know which material historical ciphertexts or signatures actually depend on.

Some KMSes support automatic rotation without rewrapping externally stored DEKs; never assume all data migrated just because an alias moved.

---

## 6. Sources of Truth for Key Length

### 6.1. KMS/HSM Metadata

When keys live in a KMS/HSM:

1. Query metadata via **read-only** APIs under least privilege.
2. Record `algorithm`, `keySpec`, `keyUsage`, `keyState`, `origin`, `keyId/version`, and supported size fields.
3. Normalize into `lengthKind` and `keyLengthBits` where well-defined.
4. Record source, query timestamp, and `policyVersion`.
5. Never call `Decrypt`, `ExportKey`, or copy raw keys into inventory just to measure size.

**KMS APIs and fields vary widely.** Symmetric keys might appear as `SYMMETRIC_DEFAULT` or a vendor spec rather than literal `256`. Map specs strictly from **provider documentation**, never guesswork.

Non-exportable private keys can still have their parameters and metadata inspected without ever leaving the HSM.

### 6.2. Public Key Metadata

For RSA public keys, JCA exposes modulus bit length directly:

```java
RSAPublicKey pub = ...; // Retrieved and verified public key
int modulusBits = pub.getModulus().bitLength();
```

This is public algorithm metadata and needs no private key. Still, **reading `bitLength` alone does not verify trust chains or usage rights**.

For EC, inspect the provider-supported group/parameters:

```java
ECPublicKey pub = ...;
int orderBits = pub.getParams().getOrder().bitLength();
```

This shows only one group parameter. Policy enforcement must store the **trusted curve/group name**, verify it against the allowlist, and authenticate the public key's origin.

### 6.3. Should You Call `SecretKey.getEncoded()`?

In Java, `SecretKey.getEncoded()` can return raw key bytes if the provider allows it. HSM/KMS-backed or hardened providers return `null` because the key is **non-exportable**.

**Never use raw secret extraction as a default inventory method.** It puts sensitive copies onto the heap, into crash dumps or logs, and can violate export policies.

For symmetric keys:

- At creation, log the **requested size** and provider-confirmed metadata.
- In KMS/HSM, read sizes from **key spec metadata**.
- For externally imported keys, validate metadata/formats inside the authorized import workflow.
- If unverifiable, set `sizeVerificationState=UNKNOWN`—never guess from the algorithm name.

### 6.4. Is an X.509 Certificate Enough to Measure Strength?

Certificates hold public keys and useful metadata, yet:

- Public keys must be validated via chain and trust policy.
- Key usage and certificate purpose must align.
- RSA length or EC curve is only one factor.
- CA signatures, revocation status, and validity periods also affect trust.
- A certificate with a long key **does not prove** the private key is safely protected in an HSM.

---

## 7. Java 17: Safely Collecting Key-Length Metadata

The code below uses Java 17 JCA to **generate demo keys** and collect parameters:

- AES-256 via `KeyGenerator`, recording the **requested size**.
- RSA-3072 via `KeyPairGenerator`, reading the public key's **modulus bit length**.
- ECDSA P-256 via `KeyPairGenerator` with `ECGenParameterSpec`, reading **group order bit length**.
- Ed25519 via JCA, recording the **named parameter set** rather than estimating strength from PEM byte count.
- Never prints, serializes, or logs raw secret keys or private keys.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.interfaces.ECPublicKey;
import java.security.interfaces.EdECPublicKey;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.ECGenParameterSpec;

import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyLengthInventoryDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private KeyLengthInventoryDemo() {}

    public static void main(String[] args)
            throws GeneralSecurityException {

        // 1. Symmetric key: size comes from key-generation configuration.
        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        int requestedAesBits = 256;
        aesGenerator.init(requestedAesBits, RNG);
        SecretKey aesDek = aesGenerator.generateKey();

        System.out.println(
                "AES algorithm=" + aesDek.getAlgorithm()
                + ", requestedKeyBits=" + requestedAesBits);
        // Never call aesDek.getEncoded() just to print key material.

        // 2. RSA: modulus bit length read from PUBLIC key.
        KeyPairGenerator rsaGen = KeyPairGenerator.getInstance("RSA");
        rsaGen.initialize(3072, RNG);
        KeyPair rsaPair = rsaGen.generateKeyPair();

        RSAPublicKey rsaPublic =
                (RSAPublicKey) rsaPair.getPublic();
        System.out.println("RSA modulusBits="
                + rsaPublic.getModulus().bitLength());

        // 3. EC: group name + group order bit length.
        KeyPairGenerator ecGen = KeyPairGenerator.getInstance("EC");
        ecGen.initialize(new ECGenParameterSpec("secp256r1"), RNG);
        KeyPair ecPair = ecGen.generateKeyPair();

        ECPublicKey ecPublic = (ECPublicKey) ecPair.getPublic();
        System.out.println("EC group=secp256r1, orderBits="
                + ecPublic.getParams().getOrder().bitLength());

        // 4. Ed25519: record exact named parameter set.
        KeyPairGenerator edGen =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair edPair = edGen.generateKeyPair();

        EdECPublicKey edPublic =
                (EdECPublicKey) edPair.getPublic();
        System.out.println("EdDSA parameterSet="
                + edPublic.getParams().getName());
    }
}
```

### 7.1. Expected Output

```text
AES algorithm=AES, requestedKeyBits=256
RSA modulusBits=3072
EC group=secp256r1, orderBits=256
EdDSA parameterSet=Ed25519
```

These lines are **expected output on Java 17 with full provider support**; they do not claim production execution or testing.

### 7.2. What the Code Demonstrates

- `AES` requires bit length at initialization; inventory does not need to export raw keys to retrieve it.
- `RSA` public modulus reports modulus size.
- For `EC`, retain the curve name and never equate order bits with `securityStrengthBits`.
- `Ed25519` is an algorithm/parameter-set name; do not measure key bits from PEM length.

### 7.3. Example Limitations

- Keys are generated **in-JVM**, not in KMS/HSM; the demo does not model non-exportable keys.
- `requestedAesBits` reflects requested config; production must **confirm creation success and authoritative metadata**, not trust an unverified database string.
- The code omits certificates, key usage, cryptoperiods, IAM, security strength, PQC, and banned algorithms.
- It omits inventory DB persistence, schema validation, pagination, deduplication, and reconciliation.
- No rotation, key wrapping, KMS auditing, or lifecycle events.
- Never attempts `getEncoded()` on private/secret keys. **Do not add key extraction steps for inventory.**
- Runtime JCA providers must support RSA, EC P-256, and Ed25519.
- With HSM-backed JCA, key objects may be opaque handles whose metadata APIs are vendor-specific.

**Good pattern:** inventory **key metadata** and policy sources, never **secret key bytes**.

---

## 8. Policy Engine: Evaluating Key Length in Context

### 8.1. Why `if length < 256` Is Wrong

Suppose a policy engine checks:

```text
reject if keyLengthBits < 256
```

Flaws:

- Misses RSA-2048 (length > 256 yet classical security strength is only ~112).
- Fails to separate HMAC key bits from HMAC tag bits.
- Misses Ed25519/X25519 identified by named parameter sets.
- Fails to flag legacy algorithms properly.
- Cannot handle PQC security categories.
- Ignores whether the key is used to **sign new data**, **verify historical data**, **encrypt**, or **decrypt legacy records**.

### 8.2. Rules Must Depend on Algorithm, Purpose, and Time

Illustrative policy configuration:

```yaml
policyId: crypto-inventory-example-v1
purpose:
  ENCRYPT_NEW:
    AES:
      allowedKeyBits: [128, 192, 256]
  SIGN_NEW:
    RSA:
      minModulusBits: 3072
      allowedScheme: RSASSA-PSS
    ECDSA:
      allowedCurves: [secp256r1, secp384r1]
    EdDSA:
      allowedParameterSets: [Ed25519]
  VERIFY_LEGACY:
    requireExplicitException: true
```

This is solely an **illustrative policy for learning**, not a complete standard or recommendation. Allowing AES-128 or RSA-PSS depends on your risk posture, active standards, and protection lifetimes. Production policies must add encryption modes, hash/MGF rules, key usage, expiry, cryptoperiods, proof of origin, and lifecycle states.

### 8.3. Classifying Inventory Outcomes

A pipeline should distinguish these statuses:

| Status | When Applied | Action |
|---|---|---|
| `COMPLIANT` | Verified metadata satisfies current policy | Monitor lifecycle and review periodically |
| `NON_COMPLIANT` | Algorithm/size/use violates policy | Create remediation plan |
| `LEGACY_EXCEPTION` | Old key still needed for historical verify/decrypt | Restrict purpose and set exception deadline |
| `UNKNOWN` | Missing metadata or unverifiable source | Reconcile before approving compliance |
| `PENDING_MIGRATION` | Upgrade plan and owner assigned | Track deadlines and dependencies |
| `DISABLED` | Key blocked from new operations | Review retention and safe deletion |

**Unknown is never compliant.** Nor should legacy keys be treated as automatically malicious and deleted immediately while ciphertexts/signatures still depend on them.

---

## 9. Automated Discovery and Inventory Reconciliation

### 9.1. Where to Discover Key Metadata

Depending on enterprise architecture:

- KMS (keys, versions, aliases, usage policies).
- HSM partitions or object handles.
- Secrets manager: stored key records (never read secret values without authorization).
- Certificate inventory, PKI, and trust stores.
- Java keystore metadata (JKS/PKCS12) **when authorized**; never dump private material.
- Application configs holding only **key references**.
- DEK/wrapped-DEK metadata databases.
- CI/CD key provisioning and rotation logs.
- Backup/DR catalogs showing which historical ciphertexts depend on which keys.
- Workload identity and TLS endpoint metadata.

Not every password, OAuth token, or connection string is a **cryptographic key** fitting the same schema. Maintain complementary inventories for general secrets/credentials with appropriate attributes.

### 9.2. Conceptual Pipeline

```mermaid
flowchart LR
    KMS["KMS/HSM metadata"] --> Collect["Read-only collectors"]
    Cert["Certificate/public key metadata"] --> Collect
    App["Application key references"] --> Collect
    Backup["Encrypted-data dependencies"] --> Collect
    Collect --> Normalize["Normalize algorithm + lengthKind + units"]
    Normalize --> Dedup["Deduplicate keyId/version/source"]
    Dedup --> Policy["Policy evaluation"]
    Policy --> Inv["Inventory database"]
    Inv --> Audit["Reports + ownership + audit"]
    Inv --> Alerts["Rotation/migration alerts"]
```

**Read-only collectors** should run under dedicated least-privilege identities. They never need `Decrypt`, `ExportKey`, or `UpdateKeyPolicy` merely to inventory key sizes.

### 9.3. Reconciliation: Spotting Conflicting Metadata

Example:

```text
App declares:  key=orders-prod, algorithm=AES, bits=128
KMS metadata:  key=orders-prod-v3, keySpec=SYMMETRIC_256
```

Never arbitrarily pick the larger number or "auto-fix" without knowing which source is right. Instead:

1. Resolve the exact **key version** rather than a mutable alias.
2. Confirm **which key ARN/handle** the app actually calls.
3. Check whether the app reported the **DEK** size or the **KEK** size.
4. Reconcile KMS metadata against generated ciphertext formats.
5. Flag the mismatch, log an audit entry, and assign to the owner to verify.
6. Update inventory only after obtaining source evidence.

An AES-128 DEK can legitimately be **wrapped under an AES-256 KEK**; differing sizes do not automatically indicate an error. Inventory must distinguish **key objects** from **key-protection relationships**.

### 9.4. Example SQL Queries

Assuming a normalized table:

```sql
CREATE TABLE key_inventory (
    key_id VARCHAR(200) NOT NULL,
    key_version VARCHAR(40) NOT NULL,
    environment VARCHAR(40) NOT NULL,
    algorithm VARCHAR(80) NOT NULL,
    length_kind VARCHAR(80) NOT NULL,
    key_length_bits INTEGER,
    security_strength_bits INTEGER,
    key_purpose VARCHAR(80) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    verification_state VARCHAR(40) NOT NULL,
    rotate_by TIMESTAMP,
    PRIMARY KEY (key_id, key_version, environment)
);
```

Query finding keys lacking size data:

```sql
SELECT key_id, key_version, algorithm, length_kind
FROM key_inventory
WHERE key_length_bits IS NULL
  AND verification_state <> 'VERIFIED';
```

Query finding RSA candidates below 3072-bit modulus used for new signing:

```sql
SELECT key_id, key_version, key_length_bits
FROM key_inventory
WHERE algorithm = 'RSA'
  AND key_purpose = 'SIGN_NEW'
  AND key_length_bits < 3072;
```

**These are candidate-filtering queries for an example policy, not a complete compliance suite.** Some keys may record `key_purpose='DIGITAL_SIGNATURE'` instead of `SIGN_NEW`; standardize field enums and lifecycle phase rules across your system.

### 9.5. Key ID, Version, and Alias in Inventory

```text
alias/orders-data-prod -> key version v4
old ciphertext         -> wrappedDEK under key version v2
new ciphertext         -> wrappedDEK under key version v4
```

Maintaining only one row for the alias loses visibility into `v2` dependencies. Maintain relationships:

```text
keyVersion -> ciphertext/wrapped DEK dependencies
keyVersion -> signing/verifying dependencies
keyVersion -> status, owner, rotation plan
```

This is essential to rotate or destroy keys without losing historical decryption or signature verification.

---

## 10. Key Length Across the Key Lifecycle

### 10.1. Key Generation

**Questions:**

- Which algorithm/parameter set should be chosen?
- Which key length meets policy?
- Does the generator have sufficient entropy?
- Is the key generated inside the app, KMS, or HSM?
- Must it be non-exportable?
- Who is authorized to use it?

Example app requesting an AES-256 DEK:

```text
KMS.GenerateDataKey(keySpec = AES_256)
```

This means **requesting the service to issue an AES-256 DEK** per its API contract. Verify exact vendor field names; never assume all KMSes use `AES_256`.

### 10.2. Provisioning

Never distribute raw keys over chat, email, or plain config files. A strong key length cannot survive an insecure provisioning flow.

- Public keys: distribute via authenticated channels, trust registries, or certificates.
- Symmetric keys: provision under protected mechanisms and policies.
- DEKs: wrap with a KEK, preserving algorithm and key-version metadata.
- Private signing keys: restrict exportability and invoke KMS/HSM signing APIs where appropriate.

Inventory must track **distribution paths** without copying key material.

### 10.3. Storage and Usage

An AES-256 DEK may be wrapped under a KMS KEK. Inventory should record:

```text
DEK:
    algorithm: AES
    keyLengthBits: 256
    purpose: CONTENT_ENCRYPTION
    wrappedBy: kms-key-v4

KEK:
    keyId: kms-key-v4
    algorithm: AES
    keyLengthBits: 256
    purpose: KEY_WRAP
```

Never mistake the **KEK's key length** for the **DEK's key length**. A KMS-only report can miss application-generated DEKs completely unless backed by a **dependency inventory**.

### 10.4. Rotation

When policy tightens, determine precisely:

- Replace the **DEK** or only the **KEK/wrapping key**?
- Only **rewrap DEKs** or **re-encrypt data**?
- When replacing a signing key, must old public keys remain to verify historical signatures?
- Have backward compatibility, backups/DR, and key identifiers been checked?
- Which ciphertexts still rely on legacy sizes/algorithms?

Example upgrading from an AES-128 DEK to an AES-256 DEK:

```text
C_old = AES-GCM-Encrypt(DEK_128, plaintext, ...)
DEK_256 <- CSPRNG()
C_new = AES-GCM-Encrypt(DEK_256, plaintext, nonceNew, ...)
```

**Rewrapping the same `DEK_128` under a new KEK does not turn it into `DEK_256`.** Upgrading the content-encryption key itself requires generating a new DEK and re-encrypting the data.

### 10.5. Revocation and Destruction

When a key is no longer suitable:

- Block new Encrypt/Sign operations per purpose.
- Retain historical decrypt/verify access when policy allows and dependencies remain.
- Verify all copies, key versions, backups, and DR sites.
- Destroy private/secret keys per procedure after dependencies clear.
- Log destruction date, approver, and operational evidence.

**Destroying a key version can render encrypted data unrecoverable.** Inventory reveals the blast radius beforehand to avoid accidental deletion.

---

## 11. Key Length and Cryptoperiod

**Cryptoperiod** is the policy-defined window during which a key is authorized for specific operations. Key length informs risk, yet there is no simplistic rule like "double the key length, double the lifetime."

Factors to evaluate:

- Purpose: AES data encryption, RSA signing, HMAC, transport, KEK.
- Data volume and operation count under the same key.
- Nonce/IV limits and AEAD mode constraints.
- Data sensitivity and secrecy retention duration.
- Key exposure risk at runtime or during provisioning.
- Algorithm, threat environment, and regulatory mandates.
- Ability to execute rotation without losing historical data.

**Example:** AES-256 does not allow infinite nonces or zero rotation. RSA-4096 does not excuse keeping plaintext private keys indefinitely. A strong HMAC key must still stop honoring old tags if a partner is breached.

### 11.1. Long-Term Data Protection

Data requiring confidentiality for decades may need assessment against post-quantum threats, aging algorithms, and future adversary capabilities.

Merely editing a database column from `128` to `256` does not improve data protection. You must change algorithms/architectures, generate new keys, re-encrypt, and migrate ciphertexts.

### 11.2. Managing Legacy Exceptions

A key past its new-signature deadline may still need its public key to **verify old signatures**. Inventory should distinguish:

```text
allowedOperations = [VERIFY_HISTORICAL]
blockedOperations = [SIGN_NEW]
```

This is a policy example; never leave `Decrypt` or `Sign` open merely because a key remains retained for audit history.

---

## 12. IAM, KMS/HSM, and Auditing

### 12.1. Read-Only Inventory Collector

| Role | Should Be Permitted | Not Needed by Default |
|---|---|---|
| **Inventory Collector** | Read key metadata, versions, algorithms, key specs, states | `Decrypt`, `Sign`, `ExportKey`, policy edits |
| **Key Administrator** | Create/rotate/disable per approvals | Read business plaintext or arbitrarily export raw secrets |
| **Crypto Policy Owner** | Define allowed algorithms, strengths, and exceptions | Bulk access to enterprise data |
| **Service Workload** | Use exact keys for approved purpose and tenant | Admin rights across all keys/KMS |
| **Auditor** | View inventory, changes, logs, and evidence | Modify audits or extract raw private keys |
| **Recovery Operator** | Audited recovery per runbook | Standing privileges bypassing separation of duties |

Non-exportable HSMs curb private key extraction, yet cannot stop a workload with `Sign` access from abusing the key. Key inventory must correlate **key length** with **permissions and usage** to assess risk accurately.

### 12.2. Events Worth Auditing

- Key created, imported, or algorithm/key spec changed.
- New key version introduced or alias repointed.
- Key disabled, revoked, scheduled for deletion, or destroyed.
- `securityStrengthBits` or policy verdict updated.
- Legacy/unknown key discovered and exception decisions recorded.
- Permission changes to `Sign`, `Encrypt`, `Decrypt`, `GenerateDataKey`.
- Rotation completed while old ciphertext dependencies remain open.
- Loss of connectivity to KMS/HSM metadata sources or collector failures.

Never log raw secrets, DEKs, private keys, recovery seeds, or passphrases. Even key IDs and tenant IDs can be sensitive metadata, warranting access control and retention limits on audit logs.

### 12.3. Why Auditing Key Length Matters

An incident investigation may ask:

> Over the past month, which RSA keys below the policy modulus threshold were still used to sign new payloads?

If the inventory captures `algorithm`, `keyLengthBits`, `keyVersion`, `usage`, `createdAt`, `lastUsedAt`, and trusted audit trails, security can scope the impact quickly. With only `length=2048` and a mutable alias, identifying impacted apps and records is far harder.

---

## 13. Case Study: Standardizing Enterprise Key Inventory

### 13.1. Context

A Security team is inventorying a landscape with:

- 40 Java microservices.
- Hundreds of KMS keys and HSM key handles.
- mTLS certificates for internal traffic.
- DEKs stored as wrapped keys alongside millions of records.
- Legacy RSA keys and partner-supplied HMAC secrets.
- Backups/DR spanning multi-version encrypted data.

The team receives this table:

| ID | Raw Key Size |
|---|---:|
| `orders-kek` | 256 |
| `payment-sign` | 2048 |
| `billing-mtls` | 256 |
| `webhook-secret` | 32 |
| `archive-legacy` | 192 |

This table is **insufficient to evaluate** because it omits units (bits vs. bytes), algorithms, and exact purposes.

### 13.2. Analyzing Each Record

**`orders-kek = 256`:** Confirm whether it is an AES-256 KEK or 256 bytes of another object. If it is a KMS KEK, trace **which DEKs are wrapped** under each key version rather than assuming data keys are also 256 bits.

**`payment-sign = 2048`:** If it is a 2048-bit RSA modulus, classical security strength is ~112 bits. Policy for new signatures may demand more; review signing scheme, cryptoperiod, and migration schedule. Never delete the private key before verifying historical evidence plans.

**`billing-mtls = 256`:** If EC P-256, security strength is ~128 bits; also inspect certificate chain, key usage, expiration, and identity trust. Cannot assess from `256` alone.

**`webhook-secret = 32`:** Could be 32 random **bytes** (256-bit HMAC key) or a 32-**character** guessable password. Verify generation origin and length via valid metadata without asking partners to send raw secrets into the inventory.

**`archive-legacy = 192`:** Might be AES-192, or a 3DES key represented as 24 bytes. Confirm algorithm and key usage before judging.

### 13.3. Standardized Results

| Key | Algorithm / Parameter | Length Kind | Length | Initial Assessment |
|---|---|---|---:|---|
| `orders-kek` | AES | SYMMETRIC_KEY_BITS | 256 bits | Review policy/usage and data dependencies |
| `payment-sign` | RSA | RSA_MODULUS_BITS | 2048 bits | Migration candidate for new signing per example policy |
| `billing-mtls` | ECDSA P-256 | EC_GROUP_ORDER_BITS | ~256 bits | ~128-bit classical strength; inspect certificate |
| `webhook-secret` | HMAC-SHA-256 | HMAC_KEY_BITS | **Unknown** until unit/origin verified | Never auto-convert `32` to `256` |
| `archive-legacy` | Unknown | UNKNOWN | **Unknown** | Must identify algorithm before evaluating |

Key point: **Never backfill unknown values with plausible guesses.** `UNKNOWN` is an actionable governance state that prioritizes evidence collection.

### 13.4. Remediation Roadmap

```mermaid
flowchart TD
    A["Discover key metadata"] --> B["Normalize algorithm, kind, units"]
    B --> C{"Metadata verified?"}
    C -->|No| D["UNKNOWN -> assign owner to reconcile"]
    C -->|Yes| E["Evaluate purpose, key size, security strength"]
    E --> F{"Compliant with current policy?"}
    F -->|Yes| G["Monitor lifecycle + usage + dependencies"]
    F -->|No| H["Risk/exception + migration plan"]
    H --> I["Create new key + rewrap/re-encrypt/reissue as appropriate"]
    I --> J["Test legacy data/backup/DR"]
    J --> G
```

Remediation should never stop at bumping `minKeyBits` in config. Identify **algorithms and dependent data**, preserve needed decrypt/verify paths, and audit transitions.

### 13.5. Testing

- Add an RSA-2048 signing key → pipeline flags per policy.
- Add an AES-256 DEK → inventory records `256` bits and links wrapping KEK.
- Add an EC P-256 cert → does not misreport "256-bit security key."
- Add Ed25519 → stores named parameter set instead of PEM byte length.
- Add an HMAC key lacking size metadata → records `UNKNOWN`, never exports secret.
- Rotate KMS alias → preserves legacy key version records and dependencies.
- Restore from backup → inventory still resolves legacy data key versions.
- Collector loses metadata access → flags unverifiable source instead of declaring everything compliant.
- Legacy cipher exists → key restricted per policy without losing old data to hasty deletion.

---

## 14. Mistakes to Avoid

| Mistake | Why Wrong? | Fix |
|---|---|---|
| Storing `keyLength=32` without units | Ambiguous between 32 bits and 32 bytes | Store `keyLengthBits` and `lengthKind` |
| Comparing RSA-3072 vs. AES-256 by larger integer | Different families yield different security strengths | Compare standardized security strength |
| Using PEM file size as key length | Encoding includes overhead and metadata | Read modulus/group/spec via APIs |
| Treating SHA-256 digest length as HMAC key length | Digest and secret key are distinct | Track two separate fields |
| Treating 128-bit GCM tag as AES-128 key | Tag length is not key length | Track key, tag, and nonce separately |
| Assuming 256-bit password-derived KEK has 256-bit entropy | KDF adds cost, not entropy, to weak passwords | Govern passphrase and KDF policies |
| Using AES-256 with repeated GCM nonces | Key length does not excuse nonce reuse | Enforce nonce uniqueness |
| Recording `RSA` without padding/usage | Modulus size alone is insufficient | Add key purpose and OAEP/PSS params |
| Recording `EC-256` without curve name | Curves and parameter sets differ | Store named group and policy |
| Measuring Ed25519 via PEM bytes | Serialization does not reflect strength | Store parameter set |
| Applying one bit-length threshold to all algorithms | Wrong for RSA, ECC, HMAC, and PQC | Tailor policies per algorithm/purpose |
| Copying current alias as full history | Loses old key versions and ciphertext links | Persist immutable versions and references |
| Calling `getEncoded()` to audit raw keys | Exposes secrets and violates non-exportable rules | Use metadata APIs and verified sources |
| Guessing `UNKNOWN` means AES-256 | Masks weak keys | Flag unknown and assign owner |
| Rotating KEK and assuming DEK upgraded | Old DEK keeps original size | Generate new DEK and re-encrypt if needed |
| Deleting legacy keys immediately on policy change | Breaks legacy decryption/verification | Migration, backup tests, retention checks |
| Assuming strong key length replaces IAM | Authorized workloads can still misuse keys | Least privilege, auditing, approvals |
| Skipping inventory update after BYOK import | Stale key spec and origin | Verify import metadata and versions |

---

## 15. Production Checklist for the Key Length Field

### Metadata Collection

- [ ] Every record includes algorithm, key type, and purpose.
- [ ] `lengthKind` and explicit **bit** units are present.
- [ ] RSA modulus, EC group/parameters, symmetric keys, and HMAC keys are distinguished.
- [ ] Named parameter sets are recorded for Ed25519/X25519/PQC instead of estimating from PEM size.
- [ ] `sourceRef`, `lastVerifiedAt`, and verification state are tracked.
- [ ] Collectors use read-only APIs and never export private/secret keys.
- [ ] `UNKNOWN` metadata is never assumed `COMPLIANT`.

### Security Policy

- [ ] Security strength is evaluated per algorithm/parameters rather than copied from key length.
- [ ] Policies are versioned and separate new encrypt/sign from legacy verify/decrypt.
- [ ] Mode, padding, hash, nonce, KDF, and implementation are evaluated alongside key size.
- [ ] Cryptoperiods align with data sensitivity and usage volume.
- [ ] Legacy keys carry explicit exception owners, deadlines, and rationales.
- [ ] PQC/hybrid transition paths exist where threat models demand.

### Lifecycle and Operations

- [ ] Key ID, immutable version, alias, and owner are persisted.
- [ ] DEKs link to KEKs, ciphertexts, and backup dependencies.
- [ ] **Rewrap** is clearly separated from **re-encrypt** when upgrading key sizes.
- [ ] Rollback/DR tests run prior to disabling/deleting legacy keys.
- [ ] IAM separates collectors, administrators, sign/decrypt workloads, and auditors.
- [ ] Alerts trigger on weak strength, missing metadata, and overdue rotations.
- [ ] Audits capture creation, import, rotation, deletion, and policy verdicts.
- [ ] Zero raw key material appears in inventory, reports, or logs.

---

## 16. Self-Check Questions

**Q1.** Why is RSA-3072 not equivalent to a 3072-bit symmetric key?

**Hint:** `3072` is RSA's modulus size, whereas AES key bits measure symmetric secret bits; RSA-3072 provides roughly 128-bit classical security strength.

**Q2.** An HMAC-SHA-256 system uses 32-byte tags. Is the HMAC key guaranteed to be 32 bytes long?

**Hint:** No. Tag output length and secret key length are independent attributes.

**Q3.** Why shouldn't PEM byte size be used to determine an RSA key's size?

**Hint:** PEM/DER adds encoding overhead and algorithm framing. Read the public key's modulus directly.

**Q4.** AES-256-GCM uses a 12-byte nonce and 16-byte tag. What is the AES key length?

**Hint:** 256 bits (32 bytes). Nonce is 96 bits and tag is 128 bits; neither is key length.

**Q5.** Roughly what classical security strength does EC P-256 provide?

**Hint:** Around 128 bits with proper groups/implementations, not 256-bit security strength.

**Q6.** PBKDF2 derives 32 bytes from passphrase `"123456"`. Does it guarantee 256 bits of entropy?

**Hint:** No. Entropy depends on passphrase unpredictability; salt/KDF only increase attack cost.

**Q7.** An HSM non-exportable key does not support `getEncoded()`. Can you still inventory its length?

**Hint:** Yes, via provider/KMS/HSM-verified metadata and key specifications without exporting raw keys.

**Q8.** A key inventory stores only the current alias. What is the rotation risk?

**Hint:** Losing traceability to older material versions protecting historical ciphertexts or signatures.

**Q9.** Does upgrading an AES-128 KEK to an AES-256 KEK upgrade an AES-128 DEK to AES-256?

**Hint:** No. Rewrapping changes only the wrapping layer; replacing the DEK requires generating a new key and re-encrypting data.

**Q10.** Why is `keyLengthBits >= 256` flawed as a universal policy?

**Hint:** It conflates RSA moduli, EC groups, HMAC keys, and PQC parameter sets while ignoring purpose, mode, and security strength.

**Q11.** A legacy RSA-2048 mTLS certificate is still needed for historical verification, though barred from new sessions. How should the inventory handle it?

**Hint:** Separate `VERIFY_HISTORICAL` from `AUTH_NEW`, track policy exceptions and deadlines, and preserve needed public evidence.

**Q12.** Why can a secret key with strong key length still be compromised?

**Hint:** Weak IAM, raw key exports/logging, weak RNG seeds, memory compromise, or insecure storage/provisioning.

---

## 17. Takeaways

**Key length** is an essential attribute in a **key inventory**, yet alone it cannot determine security strength. Always specify **what is being measured**: AES secret bits, RSA modulus bits, EC named group/order, HMAC key bits, or a modern algorithm's parameter set.

Store length alongside **algorithm, purpose, key version, policy-evaluated security strength, generation origin, lifecycle state, usage permissions, and dependent data**. Even a long key fails if nonces repeat, private keys export, signing APIs are abused, or formats/algorithms are broken.

In professional key management, the goal is never compiling a list of big bit numbers, but reliably answering: **What data does this key protect? With which mechanism? At what security level? Who is authorized to use it? Can it be rotated or destroyed without losing historical data or evidence?**

### Foundational References

- **NIST SP 800-57 Part 1** — *Recommendation for Key Management*: security strength, key management, cryptoperiods, and lifecycles.
- **NIST SP 800-131A** — *Transitioning the Use of Cryptographic Algorithms and Key Lengths*: transition periods and algorithm limits.
- **FIPS 197** — *Advanced Encryption Standard (AES)*: AES-128, AES-192, and AES-256 keys.
- **FIPS 186-5** — *Digital Signature Standard*: signature schemes and cryptographic requirements.
- **RFC 8017** — *PKCS #1: RSA Cryptography Specifications*: RSA moduli and OAEP/PSS parameters.
- **RFC 7748** — *Elliptic Curves for Security*: X25519/X448.
- **RFC 8032** — *Edwards-Curve Digital Signature Algorithm*: Ed25519/Ed448.
- **RFC 2104** — *HMAC: Keyed-Hashing for Message Authentication*: MAC and key structure.
- **FIPS 203** and **FIPS 204** — ML-KEM and ML-DSA standards; parameter sets and security categories.
- **OWASP Key Management Cheat Sheet** and **OWASP Cryptographic Storage Cheat Sheet** — key governance and secure storage practices.
