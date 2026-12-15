# Algorithm

## 1. What Is Algorithm in a Key Inventory?

In a **Key inventory**, **Algorithm** specifies **which cryptographic algorithm a key was generated for or is permitted to use**, along with associated parameters and constraints. It is a core attribute for verifying whether a key complies with security policies, remains compatible with consuming systems, and can be safely migrated or replaced.

For example, two records listing only `algorithm: AES` both lack enough detail to evaluate:

- The first key might be **AES-256** used in **GCM** with a 96-bit nonce and 128-bit authentication tag.
- The second key might be **AES-128** used in **ECB** or unauthenticated **CBC** without integrity protection.

Both involve AES, yet their **risk profile, data format, and migration plan differ drastically**. A reliable inventory must therefore capture **algorithm family, primitive/operation, parameters, allowed usage, and key version**, not just a generic name.

Similarly, recording only `RSA` fails to distinguish **RSA-PSS for signing**, **RSA-OAEP for encryption/wrapping**, or an unsuitable legacy scheme. With elliptic curves, `Ed25519` is for **digital signatures**, whereas `X25519` is for **key agreement**; they are not interchangeable merely because their names look alike.

This lesson belongs to the **Key inventory** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The overarching goal is understanding the key lifecycle from **creation, provisioning, storage, usage, and rotation to revocation and destruction**, uniting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing. Across that lifecycle, Algorithm metadata acts as a "verifiable technical label" enabling accurate key lookup, policy enforcement, misuse prevention, and **crypto agility** planning when algorithms must be upgraded.

After this lesson, you will be able to:

1. Distinguish **key algorithm**, **operation algorithm**, **cipher suite**, and **protocol algorithm identifier**.
2. Design algorithm metadata covering AES-GCM, HMAC, RSA, Ed25519, ECDSA, X25519, KEM, and KDFs.
3. Explain why **key size, curve, mode, padding, hash, tag, nonce policy, provider, and purpose** must be tracked where needed.
4. Check consistency across the key inventory, KMS/HSM APIs, Java applications, and emitted ciphertexts/signatures.
5. Build an **algorithm allowlist**, assess weak/legacy algorithms, and execute controlled algorithm migrations.
6. Distinguish **key rotation** from **algorithm migration** and determine their impact on historical data.
7. Read a Java 17+ example selecting cipher suites from **trusted metadata** instead of accepting arbitrary algorithms from requests.

## 2. A Single Algorithm Name Is Not a Complete Cryptographic Description

When inventorying, distinguish at least four layers:

| Layer | Question | Examples |
| --- | --- | --- |
| **Key type / key algorithm** | What kind of key material is this? | AES symmetric key, HMAC secret, RSA keypair, Ed25519 keypair, X25519 keypair, ML-KEM keypair. |
| **Cryptographic primitive / operation** | What operation is the key used for? | Encrypt/decrypt, sign/verify, wrap/unwrap, encapsulate/decapsulate, MAC, derive. |
| **Algorithm suite + parameters** | Which exact scheme and parameters apply? | AES-256-GCM, RSA-PSS with hash/MGF/salt policy, ECDSA with curve/hash, HPKE KEM/KDF/AEAD suite. |
| **Protocol/profile identifier** | How is the suite named on the wire or in an SDK? | `AES/GCM/NoPadding` in JCA; a KMS algorithm enum; JOSE `alg`; HPKE suite ID. |

A field `algorithm: RSA` describes only the **key family**. To verify an RSA-PSS signature, a verifier also needs the padding, hash, MGF, and salt configuration. To decrypt RSA-OAEP, a decryptor needs the matching OAEP parameters.

**Security cannot be inferred from library defaults alone.** `Cipher.getInstance("AES")` can depend on the provider or default mode/padding without explicitly documenting them. In production, applications must **explicitly specify** approved transformations.

### 2.1. Distinguishing Key Algorithm from Data-Layer Algorithm

Suppose `customer-data-kek:v4` is a 256-bit AES key in a KMS. The key may be permitted for specific wrap/unwrap or encrypt/decrypt calls per provider APIs. A concrete ciphertext still needs to capture:

```text
key reference: customer-data-kek / v4
key type: symmetric
algorithm family: AES
key size: 256 bits

per-envelope usage:
  wrapping algorithm: approved provider-specific wrap or AEAD
  wrapped DEK format/version: ...
  nonce/IV: ...
  auth tag: ...
  AAD/context: ...
```

Knowing only that the key is AES-256 **does not tell you** whether a ciphertext used AES-GCM, AES-KW, AES-KWP, or another scheme. Thus, the inventory describes **key-level allowed algorithms**, while each ciphertext, signature, or envelope must still carry or reference its **exact per-usage algorithm suite and parameters**.

### 2.2. Algorithm Identifier, Key ID, and Key Version Differ

- **Algorithm ID** defines cryptographic rules, e.g., `AES-256-GCM` or `Ed25519`.
- **Key ID** identifies a specific key object, e.g., `billing/prod/data-key`.
- **Key version** identifies the generation of key material, e.g., `v4`.
- **Provider key reference** is the actual resource identifier inside a KMS/HSM; syntax varies by vendor.
- **Ciphertext format version** versions the data-packaging layout, which can change even if algorithm and key stay constant.

For instance, `billing/prod/enc:v4` and `billing/prod/enc:v5` may share `AES-256-GCM` while holding **different key material**. Conversely, migrating from AES-GCM to another suite likely requires **new keys, a new format, and historical decryption support**, not just incrementing a version counter.

## 3. Algorithm Table for Key Inventory

An enterprise inventory spans many cryptographic families. The goal is classifying **each key's exact role**, rather than dumping every algorithm into a context-free list.

| Family / Algorithm | Key Type | Typical Purpose | Metadata to Clarify |
| --- | --- | --- | --- |
| **AES-GCM** | Secret symmetric key | AEAD encrypt/decrypt | Key bits, nonce strategy, tag length, AAD policy, usage. |
| **AES-KW / AES-KWP** | Secret symmetric KEK | Wrap/unwrap key material | Key bits, wrapping format, provider, purpose. |
| **HMAC-SHA256 / HMAC-SHA384** | Shared secret | MAC generate/verify | MAC hash, key strength, tag-length policy, version. |
| **RSA-PSS** | RSA private/public pair | Digital sign/verify | Modulus bits, hash, MGF, salt length, key usage. |
| **RSA-OAEP** | RSA private/public pair | Asymmetric encryption / key transport within permitted scope | Modulus bits, OAEP hash, MGF, label policy. |
| **ECDSA** | EC private/public pair | Digital sign/verify | Named curve, hash, signature encoding, canonical policy. |
| **Ed25519 / Ed448** | EdDSA private/public pair | Digital sign/verify | Exact variant/profile, key ID, public key format. |
| **X25519 / X448** | Key-agreement pair | ECDH / DHKEM in appropriate protocols | Curve, ephemeral/static use, protocol/KDF. |
| **ML-KEM** | Encapsulation/decapsulation keypair | Post-quantum shared secret establishment | Parameter set, KEM version, provider, ciphertext format. |
| **HKDF** | Derives from an input secret | Derive subkeys | Hash, salt/info/domain separation, source key reference. |
| **Argon2id / scrypt** | Password or low-entropy secret as input | Password hashing or password-based KDF | Version, memory/time/parallelism, salt, output usage. |
| **SHA-256 / SHA-3** | **Keyless** when used as a plain hash | Data hashing, digests, KDF/signature building blocks | Digest algorithm, purpose; does not become a key by itself. |

**Not every row is a "key algorithm" in the strict sense.** Plain SHA-256 uses no key; HKDF is a derivation algorithm; Argon2id targets password inputs. These algorithms appear as **metadata of a key-creation or data-formatting workflow**, rather than standalone key material types inside the key inventory.

### 3.1. Symmetric: AES Alone Does Not Specify Mode

For AES, the inventory should show:

- **Key length** (e.g., 128 or 256 bits per policy).
- **Purpose**: data encryption, key wrapping, or another approved use.
- **Permitted operations**: Encrypt, Decrypt, Wrap, Unwrap; scoped by service/tenant.
- **Mode / authenticated encryption**: e.g., GCM or other standardized/specified modes.
- **Nonce/IV policy**: mechanism guaranteeing **no nonce reuse under the same key** with AES-GCM.
- **Tag length and AAD**: per agreed profile.
- **Key lifecycle**: active for encrypt, decrypt-only, disabled, pending destruction, destroyed.

For example, `AES-256-GCM` commonly uses a **96-bit** nonce and **128-bit** tag, yet the inventory must explicitly record **the enforced policy** and ciphertexts must supply the nonce required for decryption. **Never reuse a nonce under the same AES-GCM key**; doing so can destroy both confidentiality and integrity.

**Never equate "AES-256" with whole-system security.** Exposed keys, repeated nonces, unbound AAD, or overly broad IAM remain critical vulnerabilities.

### 3.2. Asymmetric: RSA and EC Require Additional Parameters

For RSA, metadata typically includes:

- Modulus size, key usage, public/private nature.
- **RSA-PSS** vs. **RSA-OAEP**; never use bare `RSA` as the complete cipher/signature algorithm.
- Hash/MGF/salt policies or OAEP parameters.
- Provider, key encoding/reference, certificate chain where relevant.
- Cryptoperiod and policies distinguishing new algorithms from legacy data.

For ECDSA, record **curve** (e.g., an approved named curve), hash, and **signature encoding**. ASN.1 DER and raw `r||s` are not implicitly compatible; JWT/JOSE formats differ in encoding from traditional Java signature APIs.

For EdDSA, distinguish `Ed25519`, `Ed448`, and prehash/context variants if used by protocols. Never invoke raw `Ed25519` over prehashed data and treat it as Ed25519ph. For X25519, the purpose is key agreement, **not Ed25519 signatures**.

### 3.3. KEM and Post-Quantum Cryptography

A key inventory for systems using **KEM** should record:

- `keyType: kem-keypair` and appropriate `Encapsulate`/`Decapsulate` permissions.
- Algorithm/parameter set, e.g., **ML-KEM-768** where approved, or **DHKEM** with a specific curve.
- Public key, private key, and encapsulation ciphertext formats.
- Protocol-level **KDF/key schedule/AEAD ciphersuite**, not just the KEM name.
- Whether it is **hybrid classical + post-quantum** and how secrets are combined per standard.
- Purpose, state, version, and historical data still relying on the private decapsulation key.

An `ML-KEM` key alone does not completely specify `HPKE`. Hybrid protocols require metadata covering classical algorithm, post-quantum algorithm, combiner, and anti-downgrade rules.

## 4. Which Fields Belong in an Algorithm Inventory?

No single schema fits every KMS, yet governance records typically require at least these groups:

| Group | Suggested Fields | Why Needed? |
| --- | --- | --- |
| **Identity** | `keyId`, `version`, `provider`, `providerResourceId` | Separate logical keys from physical material in KMS/HSM. |
| **Algorithm** | `algorithmFamily`, `keyAlgorithm`, `algorithmSuite`, `parameters` | Capture exact key type, cipher suite, and constraints. |
| **Material** | `keyClass`, `keySizeBits`, `curve`, `origin`, `exportability` | Evaluate protection boundaries and compatibility. |
| **Purpose** | `purpose`, `allowedOperations`, `allowedSuites` | Prevent cross-purpose key misuse. |
| **Ownership** | `owner`, `service`, `environment`, `tenantScope` | Govern permissions, forensics, and blast radius. |
| **Lifecycle** | `createdAt`, `activatedAt`, `rotateBy`, `state`, `destroyAfter` | Manage cryptoperiods and destruction plans. |
| **Policy** | `policyId`, `policyVersion`, `complianceProfile`, `approvalRef` | Track applicable standards and approvers. |
| **Dependencies** | `dataReferences`, `envelopeVersions`, `consumerCount`, `backupDependencies` | Prevent data loss on destruction or migration. |
| **Observation** | `lastUsedAt`, `lastOperation`, `findings`, `auditRefs` | Spot idle keys, anomalies, and policy violations. |

**A key inventory is not a place to store private keys, raw DEKs/KEKs, seeds, passwords, peppers, or session tokens.** Store only **references, metadata, and evidence** needed for governance. For public keys/certificates, consider storing fingerprints/identifiers and trusted source locations per policy.

### 4.1. Separate "Declared" from "Observed" to Avoid False Confidence

A record might declare `allowedSuites: [AES-256-GCM]`, while live logs reveal an older service still calling AES-CBC. Maintain two evidence tracks:

- **Declared/configured**: KMS metadata, key policies, design docs, artifact descriptions.
- **Observed/validated**: config scans, telemetry, usage logs, test vectors, or app verification.

When two sources conflict, never quietly pick the nicer value; raise a **mismatch finding** with an owner and remediation task. An inventory earns its keep when it surfaces gaps where reality **diverges from intent**.

### 4.2. Never Treat Unauthenticated Input Algorithm Names as Policy

If a request sends:

```json
{
  "keyId": "tenant-a/payment-v4",
  "algorithm": "AES/CBC/PKCS5Padding",
  "payload": "..."
}
```

the backend must never execute a new mode solely because `algorithm` appeared in the request—especially when policy permits only AES-GCM. Partner/ciphertext metadata **can assist routing**, yet must be validated against the **algorithm allowlist, key registry, authenticated tenant/issuer, and format version**.

**Algorithms must be chosen from trusted configuration**, never negotiated at a sender's whim or downgraded without strict checks.

## 5. Sample Inventory for an AES-GCM Key in KMS

The following YAML is an **illustrative schema** for a key-version record; it is **not a live API** for any cloud KMS.

```yaml
keyId: billing/prod/invoice-data-kek
version: v4
owner: billing-platform
environment: production
tenantScope: tenant-billing
provider: approved-kms
providerResourceId: provider-specific-reference
keyClass: symmetric
keyAlgorithm: AES
keySizeBits: 256
algorithmFamily: symmetric-aead
allowedSuites:
  - AES-256-GCM
allowedOperations:
  - Encrypt
  - Decrypt
noncePolicy:
  perKeyUniquenessRequired: true
  preferredNonceBits: 96
tagPolicy:
  defaultTagBits: 128
usagePurpose: envelope-key-protection
keyOrigin: provider-generated
exportability: non-exportable
state: ACTIVE_FOR_ENCRYPT
createdAt: "2026-11-01T08:00:00Z"
rotateReviewAt: "2027-01-31T08:00:00Z"
policyId: key-policy-billing-v2
dependencyInventoryRef: inv-billing-kek-v4
```

Explanation:

1. **`keyAlgorithm: AES`** identifies the key material.
2. **`allowedSuites`** specifies permitted modes/suites; wrapping keys may require dedicated wrap suites rather than direct AEAD.
3. **`noncePolicy`** governs AES-GCM usage; not every KMS automatically enforces per-app nonce uniqueness.
4. **`usagePurpose`** clarifies the key protects DEKs in envelope encryption rather than directly encrypting entire invoices.
5. **`providerResourceId`** references the key without embedding material.
6. **`state`** reflects an organizationally defined lifecycle state mapped accurately to native KMS states.
7. **`dependencyInventoryRef`** links to dependent ciphertexts/wrapped DEKs—critical before destruction.

If the KMS uses a specialized wrap mechanism, record the **actual allowed wrapping suite**; never write AES-GCM into metadata merely because the key is 256 bits long.

### 5.1. Sample Inventory for an Ed25519 Key

```yaml
keyId: auth/prod/jwt-signing
version: v7
owner: identity-team
environment: production
keyClass: asymmetric
keyAlgorithm: Ed25519
algorithmFamily: digital-signature
algorithmSuite: Ed25519
allowedOperations:
  - Sign
  - Verify
privateKeyExportable: false
publicKeyRegistry: trusted-issuer-jwks
publicKeyId: auth-ed25519-v7
usagePurpose: jwt-access-token-signing
state: ACTIVE_FOR_SIGN
previousVersion: v6
previousVersionPolicy: verify-only-while-required
policyId: signature-policy-v4
```

`Verify` can run outside the KMS using published public keys. `Sign` must remain restricted to the identity service with least privilege; never grant `Sign` to a verifier just because it reads the public key. The record **contains no private key**.

At the JWT layer, `alg` and `kid` headers must match trusted issuer/JWKS policy; never trust unverified headers to expand the algorithm allowlist.

### 5.2. When Multiple Algorithms Span an Envelope

A data record often needs broader metadata than a key inventory record:

```json
{
  "formatVersion": 2,
  "contentEncryptionSuite": "AES-256-GCM",
  "dataNonce": "<base64url-nonce>",
  "keyWrappingSuite": "provider-approved-wrap-suite",
  "kekId": "billing/prod/invoice-data-kek",
  "kekVersion": "v4",
  "wrappedDek": "<base64url-wrapped-key>",
  "ciphertextAndTag": "<base64url-ciphertext>",
  "aadSchemaVersion": 1
}
```

Angle-bracket fields are placeholders, not valid ciphertexts. An **envelope** describes **how specific data was encrypted**; the key inventory describes **key capabilities, policies, and lifecycles**. Both must link cleanly, yet remain separate objects.

## 6. Algorithm Policy and Selecting Approved Algorithms

Organizations need an **algorithm policy** defining permitted algorithms/suites per purpose, environment, and sensitivity tier. The inventory must reveal **which keys violate current policy**.

Conceptual evaluation table:

| Purpose | Example Acceptable Suite Types | What to Avoid or Assess Separately |
| --- | --- | --- |
| Authenticated data encryption | AES-GCM with compliant profile and nonce policy | ECB; unauthenticated CBC; reused GCM nonces. |
| Key wrapping | AES-KW/KWP or approved KMS wrapping suite | Ad-hoc modes/padding lacking a clear contract. |
| Digital signatures | Ed25519, RSA-PSS, or ECDSA with approved parameters | Bare `RSA`/`EC` lacking padding/hash/curve; deprecated algorithms. |
| MAC | HMAC-SHA256 or standard MACs | Homemade `SHA256(secret || message)`. |
| Password hashing | Argon2id or approved password KDF | Direct `SHA-256(password)`, direct `HKDF(password)`. |
| Key agreement / KEM | Approved curves/KEMs and protocol key schedules | Using Ed25519 as X25519; ad-hoc hybrid secret concatenation. |
| KDF for high-entropy secrets | HKDF with context/domain separation | Reusing one derived key across unrelated domains. |

This list gives **examples of technical families**, not a blanket certification that every configuration satisfies every organization. Systems may face sector rules, FIPS validation requirements, long-term archival demands, or SDK/HSM/protocol constraints.

### 6.1. Conditional Acceptance and Legacy Decryption

A practical policy distinguishes:

- **Allowed for new operations**: permitted to generate new ciphertexts/signatures.
- **Allowed for legacy read/verify**: restricted to reading/verifying historical data during migration windows.
- **Deprecated**: requires a time-bound migration plan.
- **Prohibited**: disallowed under current policy.
- **Unknown/unverified**: insufficient metadata; investigate rather than assuming safety.

```mermaid
flowchart TD
    A["Key inventory record"] --> B["Normalize algorithm and params"]
    B --> C["Identify purpose, tenant, environment"]
    C --> D{"Matches new-use allowlist?"}
    D -- Yes --> E["Allow per IAM/key state"]
    D -- No --> F{"Conditionally allowed for legacy read?"}
    F -- Yes --> G["Read/verify only + migration plan"]
    F -- No --> H["Block + finding + owner"]
```

**Deprecated does not always mean cryptographically broken**, and **legacy read** is not a license to keep encrypting/signing new data indefinitely. Weigh real risk, historical retention needs, and migration deadlines.

### 6.2. FIPS, Standards, and Providers Are Not Interchangeable

If policy requires cryptography inside a **validated cryptographic module**, writing `AES-256` in an inventory **does not prove** the module, configuration, and operating mode comply.

You must verify the **provider/module**, validation certificate and scope, algorithm implementation, operational mode, settings, and runtime usage. A Java library or HSM supporting an algorithm does not automatically render every call FIPS-compliant.

Inventory records may track `complianceProfile`, `validationEvidenceRef`, and inspection dates, yet should avoid unsubstantiated flags like `fipsCompliant: true` without context and proof.

## 7. Collecting and Normalizing Algorithms Across Systems

In enterprises, inventories pull metadata from:

- **Cloud KMS**: key types, key specs, permitted operations, origins, versions/rotations, states, audits.
- **HSM**: key object attributes, mechanism IDs, exportability, partitions, token/slot identities.
- **Secret manager**: secret metadata/versions; **never guess** a secret is an AES or MAC key without evidence.
- **PKI/CA & cert stores**: public key algorithms, curves/moduli, signature algorithms, certificate validity/key usage.
- **Application config / Java**: declared algorithms, transformations, providers, runtime usage.
- **Ciphertext/envelope metadata**: algorithm suites, key IDs/versions, formats, nonce/tag parameters.
- **Source control / dependency inventory**: crypto libraries, key-generation code, deprecated APIs.
- **Audit/telemetry**: algorithms observed during Encrypt/Decrypt/Sign/Verify/Wrap/Decapsulate.

**Never read raw private keys or export secrets to "build an inventory."** Collect metadata through least-privilege read-only management APIs, and flag uncertainty whenever providers withhold details.

### 7.1. Creating Canonical Algorithm IDs

The same algorithm often carries different names across APIs:

| System / Layer | Example Representation | Normalization Requirement |
| --- | --- | --- |
| Java JCA | `AES/GCM/NoPadding` | Cipher transformation; omits key bits, nonce/tag policy. |
| Java JCA | `HmacSHA256` | MAC implementation name. |
| Java JCA | `RSASSA-PSS` | Signature algorithm; still requires PSS parameters. |
| Java JCA | `Ed25519` | Specific Ed25519 signature algorithm. |
| JOSE/JWS | `alg: EdDSA` in supported profiles | Header algorithm; also needs key type/curve and issuer policy. |
| KMS/HSM | Provider-specific algorithm enum/ID | Map to canonical suite while preserving original provider ID. |
| Crypto policy | `AES-256-GCM` | Canonical suite identifier per internal policy. |

A solid inventory retains **both original provider names and canonical names**, backed by a **versioned mapping table**. Never rely on case-insensitive string matching or arbitrary prefix stripping to equate algorithms.

For example, an app might report `AES` because `SecretKey.getAlgorithm()` returns only the key family. That is **incomplete data**, not proof the mode is GCM.

### 7.2. Never Backfill Unobserved Parameters with Defaults

If RSA padding or an AES-GCM record's tag length is unknown, mark it **UNKNOWN** and open a finding. Filling in `SHA-256` or `tag=128` to tidy up tables can mislead auditors.

Store `source`, `observedAt`, `confidence`, or `evidenceRef` for key assertions. When KMS configuration disagrees with live code, flag a **mismatch** for the owner to verify.

### 7.3. Tracking Drift and Changes

Collect on schedules or events to detect:

- Newly created keys using algorithms outside the allowlist.
- Provider default shifts, app transformation changes, or SDK upgrades.
- `Encrypt`/`Sign` permissions expanded onto legacy-only keys.
- Retired keys still generating new operations.
- New ciphertext formats emitted before legacy decoders support them.
- Owner/team changes leaving keys unowned.
- Last-used timestamps conflicting with retirement/destruction plans.

Never equate **no recent events** with **key definitively unused**: logs may be incomplete, batch jobs infrequent, cold archives dormant, or consumers offline.

## 8. Java 17 Example: Binding Algorithms to Key Inventory

Because JCA offers many algorithms and providers, applications need **deterministic cipher-suite selection rules** rather than passing request strings directly.

The example below illustrates AES-256-GCM only. It:

1. Defines a **trusted inventory** record with key ID, version, purpose, algorithm, and suite.
2. Permits only the policy-approved `AES/GCM/NoPadding` configuration.
3. Generates a key via CSPRNG/`KeyGenerator` for demo execution.
4. Generates a fresh nonce per encrypt operation.
5. Uses **AAD** to bind data to trusted metadata.
6. Decrypts using the **exact suite, key/version, and AAD**, rejecting tampered ciphertexts/tags.

**Production:** replace the in-process generated key with a key reference and appropriate KMS/HSM API/provider. Never export keys merely to inspect algorithm names.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AlgorithmInventoryDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String ALLOWED_SUITE = "AES-256-GCM";
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";

    record KeyMetadata(
        String keyId,
        String version,
        String keyAlgorithm,
        int keyBits,
        String suite,
        String purpose,
        boolean enabledForEncrypt
    ) {}

    record EncryptedRecord(
        String keyId,
        String version,
        String suite,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    static void checkPolicy(KeyMetadata metadata, SecretKey key) {
        if (!"invoice/prod/data-key".equals(metadata.keyId())
                || !"v4".equals(metadata.version())
                || !"AES".equals(metadata.keyAlgorithm())
                || metadata.keyBits() != 256
                || !ALLOWED_SUITE.equals(metadata.suite())
                || !"invoice-content".equals(metadata.purpose())
                || !metadata.enabledForEncrypt()
                || !"AES".equals(key.getAlgorithm())) {
            throw new SecurityException("Key policy mismatch");
        }
        // getAlgorithm() reveals only the key family; it does NOT prove
        // key size, mode, storage, owner, or KMS policy.
        // Metadata must come from a trusted registry/provider.
    }

    static byte[] aad(KeyMetadata m) {
        return ("v1|" + m.keyId() + "|" + m.version()
                + "|" + m.suite() + "|" + m.purpose())
                .getBytes(StandardCharsets.UTF_8);
    }

    static EncryptedRecord encrypt(
        KeyMetadata metadata, SecretKey key, byte[] plaintext
    ) throws Exception {
        checkPolicy(metadata, key);

        byte[] nonce = new byte[12];
        RNG.nextBytes(nonce); // Demo: random 96-bit nonce.

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad(metadata));
        byte[] encrypted = cipher.doFinal(plaintext);

        return new EncryptedRecord(
            metadata.keyId(), metadata.version(),
            metadata.suite(), nonce, encrypted
        );
    }

    static byte[] decrypt(
        KeyMetadata metadata, SecretKey key, EncryptedRecord data
    ) throws Exception {
        // Demo reuses the same metadata. Production needs a separate decrypt
        // policy for RETIRED versions without checking enabledForEncrypt.
        checkPolicy(metadata, key);

        if (!metadata.keyId().equals(data.keyId())
                || !metadata.version().equals(data.version())
                || !metadata.suite().equals(data.suite())
                || data.nonce() == null || data.nonce().length != 12
                || data.ciphertextAndTag() == null) {
            throw new SecurityException("Envelope metadata mismatch");
        }

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, data.nonce()));
        cipher.updateAAD(aad(metadata));
        return cipher.doFinal(data.ciphertextAndTag());
        // Invalid AEAD tag -> authentication failure; plaintext not returned.
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoKey = generator.generateKey();

        KeyMetadata trusted = new KeyMetadata(
            "invoice/prod/data-key", "v4", "AES",
            256, "AES-256-GCM", "invoice-content", true
        );

        byte[] input = "invoice-id=INV-008"
                .getBytes(StandardCharsets.UTF_8);
        EncryptedRecord data = encrypt(trusted, demoKey, input);
        byte[] recovered = decrypt(trusted, demoKey, data);
        System.out.println(
            new String(recovered, StandardCharsets.UTF_8)
        );
    }
}
```

### 8.1. Important Limitations of the Example

The example **illustrates algorithm binding**, not a production encryption module:

- **AES-GCM nonces:** random 96-bit nonces carry probabilistic collision bounds; high-volume systems need appropriate **nonce strategies and usage bounds** to avoid reuse under one key.
- **Key size:** `key.getAlgorithm()` does not prove a key is 256 bits. `getEncoded()` may return `null` on non-exportable keys, so **never** export keys just to measure length. Trust verified provisioning metadata.
- **Encrypt/decrypt policy:** the demo reuses `enabledForEncrypt`; production must separate `EncryptAllowed` from `DecryptLegacyAllowed` because retired keys still decrypt legacy records.
- **Trusted metadata:** `KeyMetadata` is constructed internally here; production must load it from a **trusted registry/KMS**, never trust values parsed from requests.
- **AAD serialization:** `v1|...` is purely for illustration. If metadata can contain `|` or free-form values, use unambiguous encoding (length-prefixed/canonical) and explicit format versioning.
- **Nonce storage/validation:** nonces must travel with ciphertexts; AEAD tags must be verified prior to using plaintext.
- **Resource safety:** bound payload sizes, handle errors cleanly, never log plaintext/secrets, and verify concurrency and provider behavior.
- **KMS/HSM:** KMS key policies and provider operations may live outside JCA; build tested adapters.
- **Rotation:** this demo shows only v4; real systems must decrypt v3 data per policy and support rewrap/re-encrypt plans.

### 8.2. Why Never Take the Algorithm from the Payload?

Bad pattern:

```java
// DO NOT DO THIS: request dictates transformation.
Cipher cipher = Cipher.getInstance(request.algorithm());
cipher.init(Cipher.DECRYPT_MODE, key);
```

Untrusted input can specify unapproved modes, mismatch decryption flows, invite downgrade attacks, or bypass AEAD authentication. Good designs select suites from a **configured allowlist and trusted key/version mapping**, then validate bound envelope metadata against them.

## 9. KMS/HSM, IAM, and Algorithm Auditing

A KMS/HSM both stores secrets and restricts **key types and operations**. However, providers vary in supported algorithms/parameters, and an API permission does not ensure app-layer metadata is accurate.

### 9.1. Permissions by Key Purpose and Operation

| Role | Appropriate Permissions | Should Not Hold by Default |
| --- | --- | --- |
| **Key creator / provisioning service** | Create keys using policy-approved algorithms and environments | Create any algorithm, or self-grant permissions unapproved. |
| **Encrypt service** | `Encrypt`/`Wrap` on exact key/tenant/suite | Blanket `Decrypt`, `Sign`, private key export. |
| **Decrypt service** | `Decrypt`/`Unwrap` on authorized resources | Alter algorithm allowlists or key policies. |
| **Signing service** | `Sign` on purpose-specific private signing key | Arbitrarily alter JWKS or revoke trust. |
| **Verifier** | Read trusted public keys/JWKS, execute verify | Private keys or signing rights. |
| **Security/key admin** | Approve algorithms, create/rotate/disable per workflow | Read business plaintext or grant outside policy. |
| **Auditor** | Read metadata, findings, usage, and change history | Export key material or alter policies. |

**Key purpose must bind to IAM and operations**, not sit as a descriptive text field. For example, a non-exportable private signing key in an HSM can still be abused if an identity holds overly broad `Sign` rights or signed payloads go unchecked.

### 9.2. Essential Audit Fields

An algorithm usage or change event should record:

```yaml
event: crypto.operation
time: "2026-11-28T09:00:00Z"
actor: billing-worker-prod
key_id: billing/prod/invoice-data-kek
key_version: v4
operation: Encrypt
algorithm_suite: AES-256-GCM
policy_version: crypto-policy-v5
result: success
request_id: req-0412
```

This is a **sample schema**, not a universal vendor default log format.

Exclude from audits: plaintext, raw DEKs/KEKs, private signing keys, shared secrets, full tokens, sensitive payloads, or key material copies. Log only metadata sufficient for investigation, with strict retention and log access controls.

### 9.3. Useful Alerts

- Key created with an **algorithm outside the allowlist**.
- Production key lacking **owner, purpose, key bits/curve**, or trusted metadata source.
- Key in `RETIRE_FOR_NEW_USE` receiving new `Encrypt`/`Sign` calls.
- Mismatch between KMS key/certificate algorithm and application expectations.
- Verifier receiving JWT `alg` or `kid` outside approved issuer/keysets.
- Envelope format/suite mismatched with key version.
- Nonce reuse indicators or spikes in AEAD authentication failures.
- Keys nearing cryptoperiod expiration or provider algorithm deprecation notices.
- Active key records lacking identified **ciphertext dependencies**.

## 10. Algorithm and Key Lifecycle

At every stage, algorithm metadata must drive concrete decisions.

| Stage | Required Actions for Algorithm Inventory |
| --- | --- |
| **Generate** | Select algorithm, key type/size/curve, provider, and entropy per policy. |
| **Register / provision** | Attach key ID, version, purpose, allowed suites, and owner. |
| **Store / protect** | Define exportability, HSM/KMS boundary, and wrap/encrypt policies. |
| **Use** | Enforce algorithm, key state, and context per operation; log audits. |
| **Rotate** | Replace key material on cryptoperiod while preserving version metadata. |
| **Migrate algorithm** | Provision new suite/key/format, transition senders and legacy data with verification. |
| **Disable / revoke** | Block operations or revoke trust; preserve historical paths per policy. |
| **Destroy** | Inventory dependent ciphertexts/backups/DEKs/signatures; verify destruction scope. |

### 10.1. Rotation Under the Same Algorithm

Example: `AES-256-GCM v3 → AES-256-GCM v4`:

- **Algorithm stays the same**, key material changes.
- New records use v4.
- Old records may still require v3 to decrypt/unwrap.
- DEKs may be rewrapped under v4 or re-encrypted depending on architecture—never assuming an alias update migrates data automatically.
- KMS/HSM policies and audits must reflect both the new version and legacy permissions.

### 10.2. Algorithm Migration

Suppose a legacy system uses **unauthenticated AES-CBC** and needs new data moved to **AES-GCM**:

1. Survey legacy records: key IDs/versions, IVs, padding, contents, tamper-detection gaps.
2. Assess risks of **decrypting unauthenticated legacy data**; never assume old ciphertexts were untampered.
3. Provision new keys and an approved **AES-GCM** format with explicit nonce policy, tag length, and AAD.
4. Cut over new encryption flows to the new suite; **forbid clients from selecting CBC** on new writes.
5. Migrate historical data via authorized pipelines, validate business records, and re-encrypt under the new suite.
6. Reconcile record counts, checksums/context, restore tests, and backup coverage.
7. Restrict/deprecate legacy CBC decryption once dependencies clear.
8. Destroy old keys only after retention, rollback/DR, and audits are resolved.

**Algorithm migration is never just changing an `algorithm` string in metadata**: ciphertexts embed specific modes, padding, tags/nonces, and security guarantees.

### 10.3. Migrating Digital Signatures or KEMs

For **RSA-PSS → Ed25519** or **classical KEM → ML-KEM/hybrid**, migration also requires:

- Checking capabilities of all **signers/verifiers** or **encapsulators/decapsulators**.
- Validating trust anchors, public key distribution, JWKS/certificate formats, and caching.
- Protocol binding of algorithm, key type, and version to defeat downgrade attacks.
- Transition windows supporting **historical signature verification** or **historical ciphertext decryption**.
- Handling clients or partners not yet supporting the new suite.
- Evaluating standards compliance, certifications, and HSM/provider performance.

Switching a private signing key to Ed25519 while old verifiers lack EdDSA support will cause new signatures to fail verification. Destroying old private KEM keys prematurely can make historical records un-decapsulatable.

## 11. Algorithm and Encryption Envelope Example

A typical envelope encryption flow includes:

```mermaid
flowchart TD
    C["Data to protect"] --> D["Random DEK + AEAD suite"]
    D --> CT["Ciphertext + nonce + tag"]
    K["KEK in KMS/HSM"] --> W["Wrap DEK via approved suite"]
    D --> W
    W --> WD["Wrapped DEK + key version"]
    WD --> ENV["Envelope metadata"]
    CT --> ENV
    INV["Key inventory: key ID/version, algorithm/usage"] --> ENV
```

**Key points to track in inventory:**

- **DEK:** encrypts content, typically symmetric AES; tracks key ID/format and mode per design.
- **KEK:** protects DEKs; wrapping/unwrapping algorithm may differ from content encryption.
- **Ciphertext:** stores nonce/AAD/tag/suite and key version reference.
- **KMS key:** granted Encrypt/Decrypt/Wrap/Unwrap per provider.
- **Backup/DR:** must retain ability to restore ciphertexts, wrapped DEKs, and active/legacy key versions together.

**Never record `algorithm: AES-256` for both DEK and KEK while ignoring that they execute distinct operations.** The inventory must capture enough detail to catch key misuse, plan rewraps or re-encrypts, and calculate blast radius upon compromise.

## 12. Case Study: Reviewing Key Inventory Before Crypto-Agility

### 12.1. Context

A company operates three services:

- `billing-api` encrypts invoices with AES-GCM, DEKs wrapped by KMS.
- `auth-service` signs JWTs with RSA-PSS and publishes public keys via JWKS.
- `device-gateway` runs a legacy app using RSA-OAEP to protect device session keys.

Initial inventory report:

| Key ID | Declared Algorithm | Declared Purpose | Issue |
| --- | --- | --- | --- |
| `billing/prod/kek` | AES | encrypt | Unclear wrap mode, key bits, and old versions. |
| `auth/prod/jwt-sign` | RSA | sign | Unclear RSA-PSS hash, MGF, modulus, JWKS/`kid`. |
| `gateway/prod/legacy-key` | RSA | decrypt | Unclear OAEP params, dependent devices, and backups. |

**These three rows alone cannot prove policy compliance** or guide safe retirement of old keys.

### 12.2. Improved Inventory

After collecting KMS metadata, app configs, ciphertext formats, and verifier policies:

| Key / Version | Key Algorithm + Params | Allowed Operation / Suite | Dependencies |
| --- | --- | --- | --- |
| `billing/prod/kek:v4` | AES-256 | Wrap/Unwrap using provider-approved suite | Live wrapped DEKs + backups per version. |
| `auth/prod/jwt-sign:v6` | RSA keypair, modulus and PSS params per profile | Sign JWT with approved RSA-PSS suite; verify via JWKS | Unexpired access tokens, verifier apps. |
| `gateway/prod/legacy-key:v2` | RSA keypair, device-specific OAEP params | Legacy-only Decrypt | Offline devices and historical archives. |

With this inventory, engineering can:

1. Identify keys requiring **algorithm/parameter review**.
2. Assign owners and deadlines for under-specified algorithms.
3. Close **new encryption** privileges on legacy versions per schedule.
4. Test new-algorithm support across consumers/verifiers.
5. Maintain legacy decryption/verification for required retention windows without data loss.
6. Reconcile backups and KMS state before scheduling destruction.
7. Document findings and remediation outcomes for audits.

### 12.3. Pitfall to Avoid

Suppose the team simply edits `algorithm=RSA` to `algorithm=Ed25519` on an existing key row in the inventory database. **Nothing changes in the actual key material**: an RSA keypair does not turn into Ed25519. Verifiers will apply the wrong algorithm, breaking the registry and historical signatures.

Likewise, renaming `AES-CBC` to `AES-GCM` on stored metadata does not conjure authentication tags or proper nonces. True crypto agility requires **generating new key material/formats and executing verified migrations**, not cosmetic metadata edits.

## 13. Common Mistakes When Managing Algorithms

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing only `algorithm: AES` | Mode, padding, tag, and nonce remain unknown. | Store key type and suite/params separately. |
| Storing only `RSA` | Wrong padding/hash or wrong operation. | Specify RSA-PSS, RSA-OAEP, modulus, and params. |
| Editing algorithm string in inventory to "upgrade" | Actual key material/ciphertexts stay unchanged. | Perform real migration with keys, formats, runtime tests. |
| Confusing `Ed25519` with `X25519` | Mixes signing and key agreement roles. | Classify explicitly by key purpose and algorithm. |
| Using default `Cipher.getInstance("AES")` | May pick unapproved mode/padding. | Use explicit transformations and allowlists. |
| Trusting `alg` from JWTs or requests | Algorithm confusion and downgrade attacks. | Bind issuer/key type/alg to trusted configs. |
| Tracking only new algorithms, ignoring legacy data | Key destruction breaks historical decrypt/verify. | Map versions → ciphertexts/backups/consumers. |
| Assuming larger key size always equals secure | Mode, nonce, custody, and IAM can still fail. | Evaluate entire suite and operational controls. |
| Backfilling UNKNOWN fields with defaults | Inventory falsely reports compliance. | Keep unknown/findings alongside evidence sources. |
| Ignoring provider/SDK compatibility | Migrations fail on legacy systems. | Build compatibility matrices and integration tests. |
| Assuming AES support in KMS means all modes | APIs and providers vary in support. | Verify key specs, permissions, and algorithm enums. |
| Storing raw private keys in inventory | Expands secret leakage surface. | Store only references/metadata with strict access control. |
| Reusing a DEK as an HMAC secret or signing key | Mixes purposes; widens compromise impact. | Separate keys by purpose with proper domain derivation. |
| Granting verifiers `Sign` access | Violates least privilege. | Share only public keys/verify under trust policy. |
| Setting `fipsCompliant=true` without proof | Unverifiable compliance claims. | Track module/provider/profile and validation evidence. |

## 14. Inventory Testing and Verification Matrix

| Category | Scenario | Expected Outcome |
| --- | --- | --- |
| **Required fields** | Key lacks algorithm/purpose/owner | Raise finding; never default to compliant. |
| **Normalization** | JCA/KMS use different names for the same suite | Versioned canonical mapping with evidence. |
| **Wrong operation** | Signing key used to decrypt | Blocked by key type/purpose/IAM. |
| **Wrong mode** | AES key used in ECB or disallowed CBC | Block new usage. |
| **AEAD parameters** | GCM nonce reused or wrong length | Monitored and rejected per policy; forbid reuse. |
| **RSA parameters** | RSA-PSS hash/MGF/salt mismatch | Verification fails or blocked prior to use. |
| **Curve/type mismatch** | Ed25519 key used as X25519 | Rejected. |
| **Header confusion** | JWT requests `alg=none` or non-allowlisted alg | Rejected; requests never control policy. |
| **Key version** | Ciphertext v3 decrypted using key v4 | Resolve exact version; avoid blind trial decryption. |
| **Legacy decrypt** | Retired key still needed to read archives | Decrypt/verify only per policy; block new encrypt/sign. |
| **Algorithm migration** | Migrating CBC → GCM | Explicit nonce/tag/AAD, format version, migration & restore tests. |
| **Provider mismatch** | KMS/HSM lacks target suite | Caught prior to cutover; never silently fall back. |
| **Unknown metadata** | Missing padding or curve | Never fabricate defaults; open finding with owner. |
| **Inventory freshness** | Key policy modified out of band | Detect drift, audit, alert. |
| **Crypto-erasure** | Destroying KEK with wrapped DEKs in backups | Block destruction; inventory and restore-test first. |
| **Signing compromise** | Private key leaked while verifier trusts public key | Execute revocation/trust update, not just rotation. |
| **Exportability** | Non-exportable key requested for inventory dump | Denied; query provider metadata APIs. |

## 15. Production Checklist for the Algorithm Field

1. **Definition:** Does `Algorithm` distinguish key algorithm, operation suite, and protocol profile?
2. **Key type:** Is it symmetric, asymmetric, MAC, KEM, or KDF output? Are plain hashes prevented from being misrecorded as keys?
3. **Parameters:** Are key size/curve/mode/padding/hash/MGF/tag/nonce/KDF context captured where relevant?
4. **Purpose:** Are Encrypt/Decrypt/Wrap/Sign/Verify/Encaps/Decaps scoped strictly to the key's purpose?
5. **Identifiers:** Do key ID, version, provider reference, and format version link cleanly to ciphertext/signature records?
6. **Metadata source:** Are fields verified from KMS/HSM, code, certificates, or runtime telemetry, with recorded confidence/freshness?
7. **Allowlist:** Does policy separate new operations from legacy read/verify, and distinguish deprecated/prohibited/unknown?
8. **IAM:** Do effective permissions align with algorithm, operation, and tenant?
9. **Provider:** Do JDK/JCA/KMS/HSM/SDKs and legacy devices support the exact suite, encoding, and parameters?
10. **Rotation:** Is material rotation within one algorithm clearly separated from migrating to a new algorithm?
11. **Migration:** Do ciphertexts, signatures, wrapped DEKs, and backups/DR have compatibility plans and restore tests?
12. **Crypto agility:** Is there a plan to swap algorithms as standards, threats, or post-quantum requirements evolve?
13. **Key protection:** Is the inventory guaranteed free of raw secrets, DEKs, peppers, or private keys?
14. **Auditing:** Can you query out-of-policy keys, last use, owners, findings, and configuration changes?
15. **Destruction:** Before destroying keys, can you prove all algorithm/key-version dependencies are resolved?
16. **Testing:** Have negative tests run for algorithm confusion, wrong key type/params, downgrade, and unknown suites?

**Takeaway:** In a **Key inventory**, **Algorithm** must never be a bare string like `AES`, `RSA`, or `EC`. It belongs alongside **key type, purpose, operation suite, parameters, key ID/version, provider, and observed usage evidence**. The more accurate your inventory, the better your system can **block key misuse, tighten IAM, plan rotations and crypto agility, preserve historical decrypt/verify paths, contain compromises, and safely destroy keys**. Strong algorithms deliver value only when implemented and governed properly throughout the entire key lifecycle.
