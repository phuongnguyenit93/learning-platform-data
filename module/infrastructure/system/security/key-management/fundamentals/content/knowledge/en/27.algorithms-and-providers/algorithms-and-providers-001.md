# Cryptographic Algorithm Selection

Cryptographic algorithm selection is the decision of choosing the primitive, mode of operation, parameters, and implementation that fit the data protection purpose, threat model, compatibility requirements, and key lifecycle. A strong algorithm can still produce a weak system if used in the wrong mode, with reused nonces, misconfigured Key Usage, an unapproved provider, or keys retained longer than necessary.

In cryptographic key management, algorithm selection must be tied to how keys are generated, stored, distributed, used, rotated, revoked, and destroyed. AES-GCM requires per-key nonce management; RSA-OAEP requires explicit padding and hash parameters; digital signatures require separating signing keys from encryption keys; password hashing requires dedicated KDFs; and HSMs/KMS only support a specific set of mechanisms. Therefore, no single algorithm fits every operation.

This lesson establishes a use-case-driven decision-making approach, compares algorithm families, explains key lengths and parameters, covers JCA provider selection in Java, addresses compatibility and crypto agility, and provides implementation examples and policy verification. Its scope falls within the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module: protecting keys throughout their entire lifecycle and understanding the risks of improper key management.

## 1. Algorithms, Modes, Providers, and Protocols Are Different Layers

When reading a cryptographic configuration, distinguish the following components:

| Component | Meaning | Examples |
|---|---|---|
| Primitive/algorithm | Underlying cryptographic operation | AES, RSA, SHA-256, ECDSA |
| Mode or scheme | How a primitive is used for a specific purpose | GCM, XTS, OAEP, PSS |
| Parameters | Parameters determining behavior and security level | Key size, nonce, tag length, curve, salt, iteration count |
| Protocol | Rules for message exchange, algorithm negotiation, and error handling | TLS 1.3, SSH, CMS, JOSE |
| Provider/implementation | Software or module executing the cryptographic API | SunJCE, SunEC, SunPKCS11, HSM provider |
| Key object | Managed key material and metadata | AES key version, RSA private key, EC key pair |

For example, `AES/GCM/NoPadding` is a transformation in JCA: AES is the primitive, GCM is the authenticated encryption mode, and `NoPadding` describes how the API represents the transformation. It still requires an AES key, a nonce, a tag, and optionally Additional Authenticated Data (AAD). Recording only `AES` in an inventory is insufficient to accurately reproduce the operation.

Similarly, `SHA256withRSA` is a signing service name in JCA, whereas `RSASSA-PSS` is a signature scheme with PSS parameters. The provider determines which implementation is used; the protocol's algorithm determines how two parties exchange and interpret data. These layers must be recorded separately in policy and audit logs.

## 2. Start from Purpose and Threat Model

Do not choose an algorithm before defining what needs protection. Describe the data, threat actors, impact of key compromise, required protection duration, and deployment environment.

Questions to answer:

1. Do you need to protect confidentiality, integrity, authenticity, non-repudiation, or multiple properties simultaneously?
2. Is the data a message, file, volume, backup, stream, password, or key material?
3. Who creates the data, and who needs to read, verify, or decrypt it?
4. Do the keys reside in the application, KMS, HSM, TPM, user device, or across multiple regions?
5. How long must the data be protected; is decryption or historical verification needed after key rotation?
6. Are there standards, certifications, jurisdictions, interoperability requirements, or mandatory algorithms?
7. Does the system have CPU, latency, memory, bandwidth, firmware, or legacy device constraints?
8. If a provider or algorithm is unavailable, must the system fail closed, switch to an approved backup implementation, or pause transactions?

For example, a data storage service needing confidentiality and integrity typically uses AEAD with symmetric keys. An artifact signing system requires digital signatures and a private signing key with very narrow permissions. A password database requires slow, salted password hashing; do not use AES or SHA-256 directly to store passwords. An HSM may hold a KEK without necessarily encrypting the entire payload inside the HSM.

## 3. Algorithm Selection Matrix by Use Case

The following table provides initial guidance. Specific implementations must be verified against organizational policy, applicable standards, provider capabilities, and protocols.

| Use case | Typically suitable choice | What needs to be managed |
|---|---|---|
| Message/file encryption with integrity | AES-GCM or ChaCha20-Poly1305 | Non-repeating nonce under the same key, tag, AAD, key version |
| Sector/disk encryption | AES-XTS per storage standards | Two key components, data unit/tweak; do not use for arbitrary messages |
| Symmetric key wrapping | AES-KW or AES-KWP; or wrapping mechanism supported by KMS/HSM | KEK purpose, key attributes, context, and backup |
| Protocol key exchange | ECDHE/X25519 or hybrid mechanism supported by the protocol | Ephemeral key, transcript, downgrade protection, and KDF |
| Key encryption for legacy compatibility | RSA-OAEP with explicitly specified hash/parameters | RSA key purpose, padding, label, ciphertext size |
| Digital signatures | RSA-PSS, ECDSA, or Ed25519 depending on ecosystem | Dedicated signing key, parameters, certificate EKU, timestamp |
| MAC for messages with shared secret | HMAC-SHA-256/384 or CMAC in AES ecosystems | Shared secret, key separation, constant-time compare |
| Public data hashing | SHA-256, SHA-384, SHA-512, or SHA-3 per policy | Collision requirements, encoding, and domain separation |
| Key derivation from shared secret | HKDF | Salt, info/context, and key separation by purpose |
| Key derivation from password | PBKDF2 when compatibility is required; Argon2id/scrypt when supported | Unique salt, cost parameters, migration, and rate limiting |
| Random number generation | `SecureRandom` or approved DRBG | Entropy source, reseed, provider, and fork/process behavior |

Do not choose an algorithm merely because it has a popular name or is supported by a library. Specify the exact primitive, scheme/mode, parameters, key type, provider, and how the system verifies results.

The decision process can be represented as follows:

```mermaid
flowchart TD
    A[Identify data and threat model] --> B[Choose goal: encrypt, sign, MAC, hash, or derive]
    B --> C[Select standard primitive and scheme/mode]
    C --> D[Choose key type, size, and parameters]
    D --> E[Check against policy and protection lifetime]
    E --> F[Verify JCA provider / KMS / HSM]
    F --> G{Exact profile supported?}
    G -->|No| H[Choose another approved profile or stop]
    G -->|Yes| I[Run positive, negative, and interoperability tests]
    I --> J[Register metadata and lifecycle in inventory]
```

## 4. Symmetric Encryption and AEAD

Symmetric encryption uses the same secret key or scheme-related keys to encrypt and decrypt. It suits large data volumes because it is typically fast and easy to deploy at high throughput. In return, users must protect the key and control how keys are distributed to authorized components.

### 4.1. AES-GCM

AES-GCM is an authenticated encryption with associated data (AEAD) mode. It provides confidentiality and checks the integrity/authenticity of both the ciphertext and AAD. AAD is not encrypted but is authenticated; it can contain tenant ID, record ID, schema version, or purpose to bind the ciphertext to its context.

Factors that must be managed:

- AES key with a policy-approved length, typically 128 or 256 bits.
- Nonce/IV must be unique under the same key per GCM requirements. A 96-bit nonce is a common choice.
- Authentication tag typically uses a 128-bit length; only shorten it if standards and policy permit.
- AAD must be canonically serialized, independent of field order or ambiguous representations.
- When tag verification fails, do not return partial plaintext to the caller.
- Sufficient metadata must be stored for decryption: algorithm ID, key version, nonce, tag/ciphertext representation, and AAD context required for reconstruction.

Duplicate nonces under the same AES-GCM key can leak information and break authentication guarantees. Do not generate nonces from a simple timestamp or unsynchronized counters across multiple instances. A random 96-bit nonce has a collision probability that increases with the number of invocations; the design must adhere to standard/provider invocation limits and data scale. For multi-writer systems, consider safely partitioned counters/sequences, per-writer keys, or rotating keys before reaching thresholds.

### 4.2. ChaCha20-Poly1305

ChaCha20-Poly1305 is also an AEAD, often useful on platforms lacking AES hardware acceleration or in protocol ecosystems that support it. Nonces must likewise follow the per-key uniqueness requirement. Do not replace AES-GCM with ChaCha20-Poly1305 merely by changing the algorithm name; storage formats, protocol negotiation, providers, and compatible clients must support it.

### 4.3. When Is AEAD Not Used?

In new systems, AEAD is usually the default choice for data encryption. If compatibility with unauthenticated modes such as CBC is required, design Encrypt-then-MAC with a separate key, authenticate the ciphertext before decrypting, and avoid error/response-pattern oracles. Do not use standalone CBC or CTR as if they inherently protect integrity.

### 4.4. AES-XTS and Data at Rest

AES-XTS is designed for sector/block storage encryption. It does not provide authentication like AEAD, so it is unsuitable for encrypting arbitrary messages or records if the application needs to detect tampering. Do not use the same mode for disk encryption and API payload encryption solely to simplify configuration.

## 5. Key Wrapping and Protecting Key Material

Key wrapping protects another key during storage or transit. The protected key is typically called the target key/DEK; the key used to wrap it is called the KEK. AES-KW and AES-KWP are standard wrapping mechanisms. KMS/HSM may also provide dedicated wrap/unwrap operations per policy.

Choose a wrapping mechanism according to requirements:

- AES-KW fits key material whose size and structure meet the scheme's conditions.
- AES-KWP adds padding to support more flexible input lengths per the standard.
- AEAD wrapping can be useful when the design requires AAD/context, but must use a well-defined format and protocol rather than inventing a custom scheme.
- RSA-OAEP can be used for key transport in environments requiring public-key encryption, but is not a general choice for encrypting large data.

Do not use the same key for payload encryption, key wrapping, signing, and MAC unless policy has a proven separation design. Each purpose should have its own key or separate key derivation context. Metadata must link the wrapped key to the KEK ID/version and corresponding data/context.

With envelope encryption, the application typically encrypts the payload using a DEK and wraps the DEK using a KEK in KMS/HSM. If KEK rotation only requires replacing the DEK's protection layer, the DEK can be rewrapped; re-encrypting the payload is not strictly necessary. If a DEK is compromised or nonce/data encryption has issues, evaluate re-encrypting the data with a new DEK.

## 6. Asymmetric Cryptography: Encryption and Key Agreement

Asymmetric cryptography uses a public/private key pair. Different use cases require different schemes; not every RSA/ECC key is shared across encryption, key exchange, and signatures.

### 6.1. RSA-OAEP

RSA-OAEP is an RSA encryption scheme with safer padding than raw RSA and PKCS#1 v1.5 encryption in new designs. If used for interoperability, specify the hash, MGF1 hash, label, and plaintext size limits. Do not use RSA directly to encrypt large files or payloads; typically use hybrid encryption: generate a symmetric DEK, encrypt data with AEAD, then protect the DEK with RSA-OAEP or an appropriate KMS mechanism.

Do not use raw RSA. Do not use a single private signing key to simultaneously decrypt data if policy and the ecosystem allow separating the two purposes. Certificate Key Usage and inventory must accurately reflect the purpose.

### 6.2. ECDH, ECDHE, and X25519

Key agreement allows two parties to establish a shared secret without sending the secret directly. ECDHE uses ephemeral keys to support forward secrecy in appropriate protocols. X25519 is a popular key agreement option in supported ecosystems.

A raw shared secret should not be used directly as an AES key. Pass it through a KDF such as HKDF, using salt/context and `info` to derive separate keys for encryption, MAC, or each communication direction. Do not build a custom key exchange protocol if TLS or a standard, tested protocol meets requirements.

### 6.3. Hybrid Encryption

Hybrid encryption combines public-key cryptography to establish/protect a key and symmetric AEAD to encrypt the payload. This is a common model because symmetric encryption handles large data efficiently, while public-key cryptography solves key distribution or agreement.

When selecting a hybrid scheme, you must manage the public-key algorithm, KDF, AEAD, key encapsulation/transport metadata, AAD, version, and rotation process. Do not manually stitch primitives together if standard protocols such as TLS, CMS, or HPKE meet requirements.

## 7. Digital Signatures and Verification

Digital signatures provide authenticity and integrity for signed data; they do not encrypt data on their own. The private signing key must be protected, the public key/certificate must be verified per trust policy, and the data format to be signed must have unambiguous canonicalization.

| Scheme | Characteristics | Points of attention |
|---|---|---|
| RSA-PSS | RSA signature with probabilistic salt and explicit parameters | Select hash, MGF1, salt length, and trailer per profile |
| ECDSA | Signature over an elliptic curve | Signing nonce must be secure; random/nonce flaws can leak the private key |
| Ed25519 | EdDSA signature with fixed scheme parameters | Check support across JDK, provider, certificate ecosystem, and protocol |
| RSA PKCS#1 v1.5 signature | May still be needed for interoperability | Use correct hash and profile; avoid for new systems if policy requires PSS |

Do not confuse `SHA256withRSA` with RSA-PSS: the JCA name `SHA256withRSA` typically represents RSASSA-PKCS1-v1_5. For PSS, use `RSASSA-PSS` and configure `PSSParameterSpec` per policy. Do not use the same key for signing and encryption merely because both use RSA.

With ECDSA, the implementation must ensure secure signing nonces, such as high-quality random nonces or deterministic nonces per verified standards/implementations. Do not implement ECDSA yourself or manage nonces manually in typical applications.

## 8. Hash, MAC, and Password Hashing

Hash, MAC, and password hashing all produce fixed or nearly fixed-length outputs, yet serve different purposes.

| Primitive | Has secret key? | Used for | Examples |
|---|---|---|---|
| Cryptographic hash | No | Digest, integrity reference, fingerprint | SHA-256, SHA-384, SHA-3 |
| MAC | Yes | Integrity/authenticity between parties sharing a secret | HMAC-SHA-256, AES-CMAC |
| Password hashing/KDF | May not require a secret beyond password and salt | Storing passwords to resist offline guessing | Argon2id, scrypt, PBKDF2 |

### 8.1. Hash Functions

SHA-256, SHA-384, SHA-512, and SHA-3 are common hash choices. MD5 and SHA-1 are unsuitable for digital signatures or use cases requiring collision resistance. A hash alone does not prove origin; an attacker can alter both the data and the digest without a MAC, signature, or trusted channel.

### 8.2. HMAC and CMAC

HMAC combines a hash with a secret key to produce a MAC. CMAC uses a block cipher such as AES. MAC is suitable when parties share a secret and need to verify a message has not been modified by someone without the key. MAC comparisons must use an appropriate constant-time function; do not compare using logic that can leak the position of a mismatched byte.

Do not use `SHA256(secret || message)` as an ad-hoc substitute for HMAC; simple concatenation constructs can suffer from length-extension or encoding/context bugs. Use standard HMAC or a protocol-specified MAC.

### 8.3. Password Hashing

Passwords have low entropy and are frequently subjected to mass guessing. Storing `SHA-256(password)` is not slow enough to resist brute force. Use a password hashing function with a unique salt per password and cost parameters tuned to system capacity. Argon2id or scrypt are typically suitable for new applications if libraries and policy support them; PBKDF2 may be required for standardized or compatible environments.

Salt is not a secret; it prevents shared precomputed/rainbow tables and causes identical passwords to yield different hashes. Pepper is an additional secret that can be stored in KMS/HSM or a secret manager; it does not replace salt and requires rotation/recovery procedures. When cost parameters change, upgrade hashes upon user login or per migration policy.

## 9. KDF and Key Separation

A KDF (Key Derivation Function) transforms an input secret into one or more keys according to context. A shared secret, password, or hash output should not be used directly as an encryption key when the design calls for a KDF.

| KDF | Use case | Notes |
|---|---|---|
| HKDF | Deriving keys from a high-entropy shared secret | Extract/expand, salt, and info must reflect context |
| PBKDF2 | Deriving keys from passwords; compatibility with standardized systems | Iteration count and PRF must follow current policy |
| Argon2id | Password hashing and password-based derivation | Memory/time/parallelism must be tuned and DoS-bounded |
| scrypt | Memory-hard password-based KDF | Configure appropriate cost and resource limits |

The `info` or context in HKDF should distinguish purpose, protocol, tenant, direction, and version. Do not use the same output for encryption and MAC without key separation. For password-based KDFs, the salt must be unique and stored with the output; do not run a slow KDF on every packet or request if a key can be safely derived once.

## 10. Key Length and Security Strength

Key lengths cannot be compared directly across algorithm families. AES-128 and EC P-256 typically correspond to roughly 128 bits of classical security, whereas RSA-2048 is typically estimated around 112 bits. RSA requires much larger key sizes to achieve the same security level as elliptic curves; hash output length also does not equate exactly to security strength.

Common reference benchmarks:

| Algorithm family | Commonly seen parameters | Notes |
|---|---|---|
| AES | 128 or 256 bits | Choose based on policy, protection duration, and ecosystem requirements |
| RSA | 2048 or 3072 bits or higher per policy | RSA-2048 is often viewed as a common minimum in many current systems; long-term requirements may be higher |
| ECC | P-256 or P-384 in NIST ecosystems | Curve and provider must be compatible; do not choose unapproved curves |
| X25519 | Curve25519 over a 255-bit field | Roughly 128-bit security level, not 255-bit; use per supported protocol and policy |
| SHA-256 | 256-bit digest | Collision security approximately 128 bits per birthday bound |
| SHA-384/SHA-512 | 384/512-bit digest | Choose per protocol, signature profile, and long-term requirements |

These benchmarks do not replace formal policy. Consult current guidelines such as NIST SP 800-57/800-131A, industry mandates, and organizational baselines to determine permitted parameters, deprecation dates, and transition timelines. Consider how long data must remain confidential: data valuable for 20 years may require different protection levels and post-quantum plans than data lasting a few hours.

For quick comparison by classical security strength, common benchmarks are roughly 128 bits for AES-128, roughly 112 bits for RSA-2048, roughly 128 bits for RSA-3072, roughly 128 bits for EC P-256, and roughly 192 bits for EC P-384. These are estimates under current models; do not use this table in place of standard profiles or post-quantum assessments.

## 11. Nonce, IV, Salt, and AAD

These values are often stored alongside ciphertext but serve different roles:

| Value | Role | Must be secret? | Core rule |
|---|---|---|---|
| Nonce | Single-use value or per mode rules | Usually no | Never reuse under the conditions of the algorithm/key |
| IV | Initialization parameter for a mode | Usually no | Generate properly per standard; do not assume every IV can be arbitrarily random |
| Salt | Randomizes KDF/password hashing | No | Unique/sufficiently random per scheme, stored with the result |
| AAD | Metadata authenticated but not encrypted in AEAD | No | Canonical and must be reproduced identically upon decryption |
| Tag | AEAD/MAC authentication proof | No | Must be verified before accepting plaintext |

Nonce and IV are not synonymous in every scheme. Some modes require non-repeating IVs, some require unpredictable IVs, and some use counters. Follow the specific standard rather than using one generic generator for everything. A password hashing salt is not an AES-GCM nonce.

## 12. Insecure Algorithms or Algorithms to Avoid

The following choices are unsuitable for new designs or may only be retained during controlled migrations:

- DES and RC4: no longer provide adequate security levels.
- 3DES/TDEA: deprecated or restricted in many modern policies; do not use for new systems.
- MD5 and SHA-1: do not use for digital signatures or collision-resistance requirements.
- Raw/no-padding RSA: do not use; standard schemes such as OAEP or PSS are required.
- RSA PKCS#1 v1.5 encryption: avoid in new designs; if forced by legacy, must have oracle-resistant handling and a migration plan.
- AES-ECB: leaks plaintext structure; do not use to encrypt application data.
- Unauthenticated CBC/CTR: does not protect integrity; requires a standard MAC and safe composition if AEAD migration is not yet possible.
- Single-round password hashing: too fast, vulnerable to offline guessing.
- Custom ciphers, custom padding, or ad-hoc primitive composition: hard to verify and prone to protocol flaws.
- `Math.random()` or timestamps as a key/nonce source: not a suitable CSPRNG.

Do not merely search for algorithm name strings in source code to conclude security. Inspect the mode, parameters, provider, key length, nonce generation, fallbacks, certificate profiles, and data encrypted by earlier versions.

## 13. Provider Selection in Java JCA/JCE

Java exposes cryptographic APIs through JCA/JCE and providers. `Cipher.getInstance`, `Signature.getInstance`, `Mac.getInstance`, `KeyGenerator.getInstance`, and `MessageDigest.getInstance` may choose an implementation according to registered provider order if no provider is specified.

Commonly encountered providers:

| Provider | General role | What to verify |
|---|---|---|
| SunJCE | Many common ciphers, MACs, and key generators in the JDK | Algorithm/mode/parameters present in the running JDK |
| SunEC | Elliptic-curve and related services | Curve, signature/key agreement, and JDK version |
| SUN | Several digests, signatures, and foundational services | Specific services and runtime constraints |
| SunPKCS11 | Bridge to PKCS#11 modules/HSMs | Native library, slot/token, mechanism mapping, and object attributes |
| Third-party providers | Additional algorithms or interoperability | Origin, version, security review, support, and FIPS status if required |

Do not treat a provider's name as a security certification. FIPS requirements must verify the exact cryptographic module, version, operational mode, boundary, and certified configuration; calling a provider with "FIPS" in its name is insufficient.

### 13.1. Default Provider vs. Explicitly Specified Provider

When calling `Cipher.getInstance("AES/GCM/NoPadding")`, JCA searches providers in registration order. While convenient, this can cause the implementation to shift when the JDK, dependencies, or provider order change.

If policy requires a specific provider, specify it explicitly after checking that it exists and supports the transformation. With an HSM, use the configured provider, e.g., `SunPKCS11-HSM`, and verify operations are actually sent to the token. Do not let the application silently fall back to software when non-exportable hardware keys are required.

Hardcoding a provider can reduce portability; therefore, deployments should declare a per-environment provider allowlist and test compatibility when upgrading the JDK or HSM firmware. Do not arbitrarily alter JVM-wide provider order, as it can affect every library.

### 13.2. Provider Fallback

Fallback should only occur between approved implementations with equivalent security properties. If an HSM does not support a required mechanism, the system should report an explicit error or use a pre-approved backup path. Do not automatically use a private key file or software provider merely to "keep the service running" when the HSM fails.

Fallback can also introduce differences in serialization, signature encoding, error handling, or random sources. Test cross-provider interoperability and log the actual provider/version in audits.

## 14. Java Example: Checking Provider and Transformation

The following example requires a specific provider, checks the service before creating the cipher, and fails if the provider lacks the transformation. The name `SunJCE` illustrates a typical JDK provider; real systems must use a policy-approved provider.

```java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

public final class ProviderSelection {
    private ProviderSelection() {}

    public static Cipher newAesGcmCipher() throws Exception {
        Provider provider = Security.getProvider("SunJCE");
        if (provider == null) {
            throw new IllegalStateException(
                "Approved provider is unavailable: SunJCE"
            );
        }

        Provider.Service service = provider.getService(
            "Cipher", "AES/GCM/NoPadding"
        );
        if (service == null) {
            throw new IllegalStateException(
                "Provider does not support AES/GCM/NoPadding"
            );
        }

        return Cipher.getInstance("AES/GCM/NoPadding", provider);
    }
}
```

`getService` returning a service only proves the provider advertises that service. It does not prove every key size, tag length, parameter, or HSM mechanism works. Initialize with the exact keys/parameters and test on the actual runtime.

## 15. Java Example: AES-GCM with AAD

The following example generates an AES key for a single run, encrypts, and decrypts a message using AES-GCM. It illustrates storing the nonce with the ciphertext and authenticating AAD. In production, the key must come from KMS/HSM or a key management layer; nonces must be issued by a uniqueness manager per key rather than using this simple random generation snippet as a strategy for heavy workloads or multiple writers.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public record Encrypted(byte[] nonce, byte[] ciphertextAndTag) {}

    public static SecretKey newKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        return generator.generateKey();
    }

    public static Encrypted encrypt(
            SecretKey key, byte[] plaintext, byte[] aad) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        new SecureRandom().nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Encrypted(nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey key, Encrypted encrypted, byte[] aad) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, encrypted.nonce()));
        cipher.updateAAD(aad);
        return cipher.doFinal(encrypted.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newKey();
        byte[] aad = "tenant=acme;record=42;v=1"
            .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "invoice data"
            .getBytes(StandardCharsets.UTF_8);

        Encrypted encrypted = encrypt(key, plaintext, aad);
        byte[] recovered = decrypt(key, encrypted, aad);
        System.out.println(new String(recovered, StandardCharsets.UTF_8));
    }
}
```

`Cipher.doFinal` in GCM mode returns the ciphertext concatenated with the authentication tag per the API/provider. If the AAD, nonce, key, or tag is incorrect, decryption must fail. Do not handle exceptions by returning an empty plaintext or bypassing authentication.

Generating a random 96-bit nonce illustrates a single encryption call. Production requires managing key invocation counts, collision probability, cross-process nonce distribution, and GCM limits. If uniqueness cannot be guaranteed, generate per-writer/per-partition keys or use a consistent nonce allocator; rotate keys upon reaching policy limits.

## 16. Java Example: RSA-PSS Signature

When a new RSA signature is required, RSA-PSS is typically preferred by policy over PKCS#1 v1.5. Hash, MGF1 hash, salt length, and trailer field must be configured consistently between signer and verifier.

```java
import java.security.PrivateKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RsaPssSigning {
    private static final PSSParameterSpec PSS_SHA256 =
        new PSSParameterSpec(
            "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
            32, PSSParameterSpec.TRAILER_FIELD_BC
        );

    public static byte[] sign(PrivateKey key, byte[] message)
            throws Exception {
        Signature signature = Signature.getInstance("RSASSA-PSS");
        signature.setParameter(PSS_SHA256);
        signature.initSign(key);
        signature.update(message);
        return signature.sign();
    }
}
```

The example assumes the provider supports RSASSA-PSS with this parameter set and an appropriate RSA key. If the private key resides in an HSM, verify the provider and token support the corresponding mechanism/parameters. Do not silently switch to `SHA256withRSA` when PSS is unavailable; that is a scheme change requiring policy approval.

## 17. Algorithm Selection in KMS/HSM

KMS/HSMs often restrict algorithms, key sizes, modes, mechanisms, and key attributes. Before designing an application, obtain the capability list for the exact provider/service, API version, firmware, and region. Do not assume an HSM supports every algorithm present in the JDK.

Points to verify:

- Are the key type and key size/curve supported for generation/import?
- Are the exact mode and parameters supported, such as GCM tag length or OAEP MGF1 hash?
- Can non-exportable keys be created and restricted to sign/decrypt/wrap/unwrap?
- Does the HSM perform full AEAD or only the primitive; how are AAD and nonces passed?
- Are key objects replicated/backed up along with their attributes?
- Does the provider fall back to software; how do you confirm operations actually run in the HSM?
- Are operation IDs, key ID/version, principal, and results audited?
- Do quota, latency, sessions, throughput, and failover meet workload demands?

Some KMS services only manage KEKs and offer wrap/unwrap or encrypt/decrypt APIs; payload encryption may run in the application using a DEK. An HSM may support AES-GCM while limiting message or session sizes. Design around actual semantics, not just service names.

## 18. Purpose Separation and Key Hierarchy

A key should have a clear purpose and must not be reused arbitrarily across protocols. Purpose separation reduces blast radius and avoids cross-protocol attacks.

Example role separation:

| Key role | Typical algorithm | Permissions/operations |
|---|---|---|
| Data Encryption Key (DEK) | AES-128/256-GCM | Encrypt/decrypt a data scope |
| Key Encryption Key (KEK) | AES-KW/KWP or KMS key | Wrap/unwrap DEKs |
| Signing key | RSA-PSS, ECDSA, or Ed25519 | Sign; public key used to verify |
| TLS key agreement | ECDHE/X25519 per protocol | Key agreement, typically ephemeral |
| MAC key | HMAC-SHA-256/384 or AES-CMAC | MAC generation/verification |
| Password pepper | Secret key in KMS/HSM | Combined with password hashing per design |
| CA signing key | RSA-PSS/ECDSA per PKI policy | Sign certificates/CRLs per CA role |

Do not use a CA key to sign application artifacts, do not use a TLS private key as a key wrapping key, and do not use one AES key for both payload encryption and as a KEK. If multiple subkeys must be derived, use a standard KDF with distinct contexts and record the derivation version.

## 19. Crypto Agility and Versioning

Crypto agility is the controlled ability to change algorithms, parameters, providers, or key versions when vulnerabilities, standard changes, compatibility needs, or cryptographic advances arise. It does not mean an application automatically selects a weaker algorithm upon encountering errors.

A crypto-agile design requires:

- Storing algorithm ID, mode/scheme, parameter set, and format version alongside ciphertext/signature metadata.
- Storing immutable key ID and version; do not store only an alias whose target can change.
- Decoupling the data format from a specific provider's implementation.
- Maintaining a policy-driven algorithm allowlist and active/deprecated/forbidden states.
- Supporting reading legacy data within an approved window while writing new data with the new algorithm/key version.
- Having a migration plan, interoperability tests, rollback plan, and migration closure criteria.
- Tracking cryptoperiod expiration, key invocation counts, and compromise events.

Example record metadata:

```json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyId": "orders-data-kek",
  "keyVersion": "v7",
  "nonceEncoding": "base64url",
  "nonce": "AAECAwQFBgcICQoL",
  "tagBits": 128,
  "aadSchema": "orders-record-v2",
  "providerPolicy": "approved-kms-profile-3"
}
```

The nonce value in the example illustrates metadata structure only, not a recommendation to reuse a fixed nonce. Production nonces must be freshly generated per encryption per mode/key policy. Never store secret keys in metadata; `keyId`/`keyVersion` are references only.

## 20. Deprecation, Compromise, and Migration

Algorithms may be retired due to cryptanalysis, standard updates, dropped provider support, or parameters failing policy. Distinguish between:

- **Deprecated:** do not use for new data; reading legacy data may still be needed during a transition period.
- **Forbidden:** prohibited; usage must be blocked or placed under a controlled exception if legally/legacy mandated.
- **Compromised key:** key material or credentials were exposed; must be handled via incident response rather than merely switching algorithms on the next write.
- **Weak implementation/provider:** the primitive may be sound, but the implementation/configuration is insecure; switch providers or versions.

During migration, a dual-read/single-write model is common: the system reads both old and new versions while only creating new data with the approved algorithm/key version. Migration must verify ciphertext integrity, AAD, nonces, key references, backups, replicas, and retention. If an old key is compromised, do not continue trusting new data encrypted under that key simply because migration is underway.

Do not delete old keys immediately upon stopping encryption. Historical data may still require decryption, signatures may still require verification, and backups may still depend on them. Clearly define decrypt-only/verify-only states, permissions, deadlines, and destruction conditions.

## 21. Post-Quantum and Transition Readiness

Sufficiently powerful future quantum computers may impact public-key systems based on factoring or discrete logarithms, such as RSA and ECC. Symmetric cryptography and hashes are affected differently; increasing key size can be part of a strategy but does not replace a public-key transition plan.

Organizations should inventory where RSA/ECC are used: TLS, certificates, code signing, document signing, key transport, VPN, SSH, backups, and HSMs. Classify data by required confidentiality duration to identify "harvest now, decrypt later" risks.

NIST has standardized post-quantum algorithms such as ML-KEM (FIPS 203) for key encapsulation, and ML-DSA (FIPS 204) and SLH-DSA (FIPS 205) for digital signatures. Adopting them must rely on supported protocols, providers, HSMs, certificate ecosystems, and policy. Do not deploy a new algorithm directly into production merely because the standard was published.

During the transition, hybrid key establishment combining classical and post-quantum algorithms per standard protocols may be needed. Do not manually concatenate two shared secrets or invent a custom hybrid handshake; use vetted implementations and profiles. Inventory must record versions and algorithms for future migration.

## 22. Configuration-Driven Algorithm Policy

A policy can describe allowed algorithms by use case, provider, and status. The YAML example below illustrates organization structure, not a standard Java or KMS schema.

```yaml
crypto_policy:
  version: 3
  default_action: DENY
  algorithms:
    data_encryption:
      allowed:
        - id: AES-256-GCM
          key_bits: 256
          nonce_bits: 96
          tag_bits: 128
          status: ACTIVE
        - id: AES-128-GCM
          key_bits: 128
          nonce_bits: 96
          tag_bits: 128
          status: ACTIVE
    signing:
      allowed:
        - id: RSASSA-PSS-SHA256
          min_rsa_bits: 3072
          status: ACTIVE
        - id: ECDSA-P256-SHA256
          status: ACTIVE
    hashing:
      allowed:
        - SHA-256
        - SHA-384
    forbidden:
      - DES
      - RC4
      - MD5
      - SHA-1
      - RSA-NO-PADDING
  providers:
    production:
      allowlist:
        - SunJCE
        - SunPKCS11-HSM
  fallback:
    automatic: false
```

Real policies require version control, approval, testing, and multi-layer enforcement. Do not rely on a YAML file if the application does not actually load and enforce it. Every exception must have an owner, justification, scope, expiration date, and retirement plan.

## 23. Testing Algorithm Selection

Testing must prove the right algorithm is used, parameters are controlled, the provider is correct, and invalid operations are rejected.

| Group | Test | Expected result |
|---|---|---|
| Allowlist | Request an approved algorithm | Initialization and operation succeed |
| Denylist | Request DES, RC4, MD5, or forbidden mode | Fail explicitly without fallback |
| Provider | Approved provider lacks transformation | Stop or use an approved fallback |
| Key size | Key size below policy | Reject on generation/import or use |
| AEAD nonce | Repeated nonce under the same key | Nonce allocator prevents reuse; test catches the error |
| AEAD tag | Modified ciphertext/tag/AAD | Decryption fails and returns no plaintext |
| Context binding | Altered tenant/record AAD | Authentication fails |
| Signature | Altered message or public key | Verification fails |
| PSS parameters | Mismatched hash/MGF1/salt length | Verification fails or policy rejects |
| KDF | Wrong salt/cost/context | No accidental profile misuse; controlled migration |
| HSM | Unsupported mechanism | Returns error; does not use software key outside policy |
| Interoperability | Two supported providers/implementations | Data created and verified compatibly |
| Migration | Read old data, write new data | Correct key version and no loss of recovery capability |
| Audit | Log operation metadata | Includes key ID/version, algorithm, provider, and result; leaks no secrets |

Do not test only the happy path. Negative tests uncover unintended fallbacks, bypassed authentication, downgrades, and context-binding bugs.

## 24. Common Mistakes in Algorithm Selection

- **Choosing AES without choosing a mode:** the primitive alone does not specify how confidentiality/integrity are provided.
- **Using AES-GCM but reusing nonces:** can break confidentiality and authenticity.
- **Using CBC/CTR without MAC:** ciphertext can be tampered with without proper detection.
- **Using SHA-256 for passwords:** too fast to resist offline guessing.
- **Using a hash instead of HMAC:** lacks secret authentication and risks structural flaws.
- **Using raw RSA or PKCS#1 v1.5 encryption in new designs:** schemes do not meet modern baselines.
- **Using the same key for signing and encryption:** expands blast radius and causes policy conflicts.
- **Using `Math.random()`:** not a CSPRNG for keys/nonces.
- **Checking only key length:** ignores curve, mode, nonce, tag, parameters, and provider.
- **Using default provider without inventory:** implementation can shift when runtime changes.
- **Falling back to software on HSM failure:** violates the expected security boundary.
- **Assuming FIPS from provider name alone:** ignores certified module/version/operational mode.
- **Not storing algorithm metadata:** legacy data becomes hard to decrypt or verify post-migration.
- **Deleting old keys too early:** historical data or old signatures lose processing capability.
- **Inventing hybrid/PQC protocols:** introduces new interoperability and downgrade flaws.

## 25. Practical Scenario: Selecting Algorithms for an Orders Service

An Orders service stores transaction data, needs mTLS with Inventory, signs several critical events, and protects DEKs with KMS. The team does not pick a single key for all functions. They separate into roles:

- Payloads are encrypted using an AES-GCM DEK; AAD binds tenant ID, order ID, and schema version.
- DEKs are wrapped using an AES KEK in KMS; inventory records the KEK ID/version and wrapped DEK.
- mTLS uses workload certificates with a dedicated key pair; the TLS library performs key agreement per protocol.
- Event signing uses a dedicated signing key with an RSA-PSS or ECDSA profile supported by consumers.
- SHA-256 hashing is used for content fingerprints; HMAC-SHA-256 is used for message authentication between two components sharing a secret.

During review, the team discovers one legacy consumer only supports RSA PKCS#1 v1.5 signatures. They do not silently downgrade the signer to a weaker scheme. Instead, they establish a time-bound compatibility profile, isolate the key, restrict the consumer, and create a migration plan to move to PSS. Production providers are allowlisted; the HSM holds signing keys and KEKs; the application does not fall back to a local private key file when the HSM is unavailable.

Upon KEK rotation, the team rewraps DEKs and leaves payload ciphertexts intact if the DEKs remain safe. Upon signing key rotation, a new certificate is issued, consumers update trust/verification keys, and the old key is kept in verify-only state for the required retention window. The inventory records the algorithm, parameters, provider, key version, and status for each purpose.

## 26. Decision Checklist

- [ ] Protection goal and threat model are defined.
- [ ] Primitive, mode/scheme, protocol, and provider are clearly distinguished.
- [ ] Algorithm matches the use case: AEAD, signature, MAC, KDF, hash, or key wrap.
- [ ] Key size/curve and parameters meet policy and data protection lifetime.
- [ ] Nonce/IV/salt/AAD are managed per the algorithm's exact semantics.
- [ ] Key purposes are separated; DEK, KEK, signing key, MAC key, and CA key are never mixed.
- [ ] Provider and version are allowlisted; actual mechanisms have been verified.
- [ ] HSM/KMS supports the exact algorithm, parameters, attributes, and throughput.
- [ ] No fallback to unapproved implementations exists.
- [ ] FIPS or certification requirements are verified against the exact module and operational mode.
- [ ] Algorithm ID, parameters, provider, key ID/version, and format version are recorded in inventory.
- [ ] Deprecation, rotation, migration, rollback, and destruction plans are in place.
- [ ] Historical data remains decryptable/verifiable within permitted retention windows.
- [ ] Crypto agility plan and post-quantum assessment match data protection lifetime.
- [ ] Negative tests verify tag, AAD, signature, provider, key size, and fallback behavior.
- [ ] Audits log actor, operation, algorithm, provider, key version, and result without leaking secrets.

## 27. Self-Check Questions

1. Distinguish primitive, mode, parameter, protocol, and provider using the AES-GCM example.
2. Why must algorithm selection start from the use case and threat model?
3. What properties does AEAD provide, and how is AAD processed?
4. Why must an AES-GCM nonce never repeat under the same key?
5. What type of data does AES-XTS suit, and what property does it lack compared to AEAD?
6. When are AES-KW/KWP used, and what are the roles of KEK and DEK?
7. Why should RSA not be used directly to encrypt large payloads?
8. Distinguish RSA-OAEP and RSA-PSS.
9. Why must an ECDH shared secret pass through HKDF?
10. How do hash, HMAC, and password hashing differ?
11. Why is direct SHA-256 unsuitable for storing passwords?
12. How do salt and pepper differ?
13. Why can key lengths of AES, RSA, and ECC not be compared directly?
14. What roles do nonce, IV, salt, AAD, and tag play?
15. What risks can the default JCA provider create when the runtime changes?
16. When must a provider be explicitly specified, and when must fallback be prohibited?
17. Why is a provider name insufficient to prove FIPS validation?
18. What metadata must crypto agility store?
19. When an old key transitions to decrypt-only or verify-only, what are the destruction conditions?
20. What should an organization prepare for post-quantum transition?

## 28. Reference Standards

When designing or updating policy, read the current versions of standards and guidelines applicable to your environment:

- NIST SP 800-57 Part 1: Recommendation for Key Management — guidance on key management and usage lifetimes.
- NIST SP 800-131A: Transitioning the Use of Cryptographic Algorithms and Key Lengths — transitioning algorithms and key lengths.
- NIST SP 800-38D: Galois/Counter Mode (GCM) — rules for using AES-GCM.
- NIST FIPS 197: Advanced Encryption Standard (AES).
- RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function (HKDF).
- RFC 8017: PKCS #1 — RSA Cryptography Specifications, including OAEP and PSS.
- RFC 8446: The Transport Layer Security (TLS) Protocol Version 1.3.
- RFC 9106: Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications.
- NIST FIPS 203, 204, and 205: ML-KEM, ML-DSA, and SLH-DSA.

Standards provide technical rules; the organization must still define applicable policies, approved providers, implementation methods, and transition schedules. Do not merely list standard names in documentation without checking versions, profiles, and runtime configurations.

Good cryptographic algorithm selection is a decision that can be explained, tested, and evolved over time. When use case, parameters, provider, key purpose, and lifecycle are linked in inventory, an organization can use cryptography consistently, detect weak configurations, transition as standards evolve, and retain the ability to decrypt or verify historical data per policy.
