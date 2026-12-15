# KDF

A **Key Derivation Function (KDF)** is a function that derives keys: it takes an input secret or initial keying material, combines it with parameters such as a salt and contextual information, and produces one or more keys of specified length. A KDF converts an input secret into keys suitable for specific cryptographic purposes while separating keys used for different functions.

In the Java Cryptography Architecture (JCA), KDFs connect multiple components: `SecureRandom` creates salts, `SecretKeyFactory` supports password-based derivation mechanisms such as PBKDF2, `KeyAgreement` produces shared secrets such as ECDH, `Mac` supplies HMAC as the foundation for HKDF, and `Cipher` uses derived keys for encryption or decryption. Choosing the right KDF is vital in key management because a suitable KDF increases password-guessing costs, isolates keys by context, and transforms raw secrets into manageable keys.

## 1. What Problem Does a KDF Solve?

An input secret is not always a suitable key to feed directly into an encryption algorithm. For example:

- Human-chosen passwords typically have low entropy and are easy to guess. A password-based KDF is needed to make every password guess consume significant resources.
- ECDH yields a shared secret between two parties. That secret must pass through a KDF to produce session keys with explicit length, context, and purpose.
- A root key may need to produce separate subkeys for data encryption, authentication, or individual tenants. A KDF can produce distinct outputs from the same input material.
- A protocol may need separate keys for two traffic directions or multiple phases. Deriving by label and context prevents reusing the same key across different purposes.

A KDF is a deterministic transformation: the same inputs and parameters always produce the same output. A KDF does not create additional entropy out of a weak secret. It can slow down password guessing or reshape high-entropy keying material, but it cannot turn a guessable password into a strong secret merely by increasing output length.

## 2. Role of KDFs in the Java Cryptography Architecture

JCA organizes API classes by function. A KDF is distinct from random key generation or key agreement.

| JCA Component | Role | Relationship to KDF |
|---|---|---|
| `SecureRandom` | Generates cryptographic random data | Generates unique salts; can also generate independent random keys |
| `SecretKeyFactory` | Converts `KeySpec` to `SecretKey` | Provides password-based derivation algorithms such as PBKDF2 |
| `KeyAgreement` | Computes shared secrets between parties, e.g., ECDH | Output is typically input keying material for a subsequent KDF |
| `Mac` | Creates message authentication codes, typically HMAC | Building block to implement HKDF when a suitable provider or API does not expose it directly |
| `SecretKeySpec` | Wraps a byte array into a key object with an algorithm name | Can convert derived bytes into an AES or HMAC key |
| `Cipher` | Encryption and decryption | Consumes the output keys from a KDF |
| `MessageDigest` | Computes hash functions | Can be used inside cryptographic constructions, but calling SHA-256 alone does not constitute a secure KDF |
| `KeyGenerator` | Generates random keys for algorithms | Used when a fresh random key is needed; does not replace a KDF when deriving from an existing secret |

These classes obtain implementations from providers. Algorithm support, algorithm names, and guarantees depend on the JDK, provider, and deployment configuration. Always check the actual environment rather than assuming every Java runtime provides the same algorithm list.

## 3. Common Components of a KDF

A KDF may use the following components:

- **Input Keying Material (IKM):** the input secret. This can be a password, an ECDH shared secret, or a high-entropy root key.
- **Salt:** additional data, typically non-secret, generated randomly or per algorithm requirements. A salt ensures identical passwords do not yield identical outputs across registrations and thwarts precomputed lookup tables.
- **Iteration count or cost parameter:** parameters controlling computational cost. For password KDFs, higher cost makes testing many passwords more resource-intensive, within operational limits.
- **Memory cost and parallelism:** critical parameters for hardware-resistant specialized KDFs such as Argon2id or scrypt.
- **Info or context:** data describing the key's purpose, such as protocol name, version, role, tenant, or traffic direction. HKDF uses the `info` field to isolate outputs by context.
- **Output length:** desired output length. Must match the target algorithm and should not request more output than necessary.

Salt and info usually do not need to be kept secret, but must be stored or reconstructed identically whenever re-deriving keys. Passwords, IKM, intermediate keys, and KDF outputs can be sensitive data; never write them to logs or telemetry.

A salt is not a nonce. A salt is a parameter to key derivation; a nonce is an input to a specific encryption operation and usually must satisfy per-key uniqueness rules. Never substitute one for the other merely because both can be public data.

## 4. Two Primary Categories of KDFs

### 4.1. Password-Based KDFs

Password-based KDFs (PBKDFs) are designed for low-entropy inputs such as passwords. They deliberately consume CPU time—and for some algorithms, significant memory—to raise the cost of each password guess.

Common algorithms:

| Algorithm | Characteristics | Use Cases and Notes |
|---|---|---|
| PBKDF2 | Iterates a pseudorandom function, typically HMAC, for a configurable count | Broadly supported across the Java ecosystem and standards; requires a strong PRF, unique salt, and calibrated iteration count |
| scrypt | Memory-hard design requiring substantial memory | Reduces advantages of specialized hardware; requires calibrating memory, CPU cost, and parallelism |
| Argon2id | Memory-hard password KDF combining properties of Argon2i and Argon2d | Often preferred for new systems when supported by trusted libraries/providers and allowed by policy |
| bcrypt | Password hashing scheme with a cost factor, widely used in legacy systems | Suitable for password verification in supporting ecosystems; input length limits and password handling depend on implementation |

PBKDF2 offers broad compatibility and is commonly available through `SecretKeyFactory`. Argon2id or scrypt may be preferable when resistance against specialized hardware attacks is needed, though they often require additional libraries or providers. Do not implement memory-hard algorithms manually in application code.

### 4.2. KDFs for High-Entropy Keying Material

This category takes inputs that already have high entropy, such as an ECDH shared secret or a random root key. The KDF produces output keys of specific lengths and purposes.

**HKDF** is a common example, defined in RFC 5869 and built on HMAC. HKDF has two stages:

1. **Extract:** combines IKM with a salt to produce a pseudorandom key (PRK).
2. **Expand:** uses the PRK along with `info` and block counters to produce outputs of the required length.

HKDF is useful after ECDH or when deriving multiple subkeys from a root secret. It is not designed to resist password guessing. If the input is a password, apply a password KDF first; never use HKDF in place of PBKDF2, scrypt, or Argon2id.

## 5. Choosing a KDF by Input Source

The input source determines algorithm selection:

| Input Source | Appropriate KDF | Notes |
|---|---|---|
| User password | Argon2id, scrypt, or PBKDF2 per compatibility/policy requirements | Use a unique salt, tune cost appropriately, and store parameters for re-verification |
| ECDH shared secret | HKDF with an appropriate HMAC | Do not use ECDH secrets directly as AES keys; bind protocol and roles in info |
| Random root key | HKDF or system-standardized KDF | Isolate subkeys by purpose, version, and tenant |
| Key managed by KMS/HSM | KDF or derivation operation supported by the service | Prefer keeping root keys inside the protection boundary; verify APIs and export policies |
| Low-entropy data that is not a password | Assess threat model and apply an appropriate mechanism | Do not default to HKDF if input is guessable |

When multiple keys are needed, use a KDF that supports multiple outputs or derive separately by label. Never slice an arbitrary byte string and use fragments across different protocols without explicit separation rules.

## 6. Using PBKDF2 in Java with SecretKeyFactory

`PBEKeySpec` carries the password and PBKDF2 parameters; `SecretKeyFactory` performs the derivation. The example below illustrates deriving a 256-bit AES key from a password. A fresh salt must be generated per secret or encrypted object and stored with encryption metadata so the key can be re-derived.

```java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class PasswordKdf {
    private PasswordKdf() {}

    public static SecretKey deriveAesKey(
            char[] password,
            byte[] salt,
            int iterations) throws GeneralSecurityException {

        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Password is required");
        }
        if (salt == null || salt.length < 16) {
            throw new IllegalArgumentException("Use a unique random salt of at least 16 bytes");
        }
        if (iterations < 1) {
            throw new IllegalArgumentException("Iterations must be positive");
        }

        PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, 256);
        byte[] encoded = null;
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            encoded = factory.generateSecret(spec).getEncoded();
            return new SecretKeySpec(encoded, "AES");
        } finally {
            spec.clearPassword();
            if (encoded != null) {
                Arrays.fill(encoded, (byte) 0);
            }
        }
    }
}
```

The snippet illustrates API usage and clearing intermediate byte copies created by the method. The caller remains responsible for clearing the input `char[]` array once no longer needed. `SecretKeySpec` retains a copy of the key for usage, so limit its lifetime and access scope. Never convert passwords into `String`, because strings are immutable and cannot be actively overwritten by the application.

The iteration count in the example is passed intentionally from server configuration. Calibrate cost on actual deployment hardware against real login traffic; never copy an outdated constant across systems. Accept only parameters within server-enforced policy—never accept arbitrary iteration counts from clients, as excessively large values can exhaust CPU. When verifying passwords, use the exact salt, algorithm, PRF, iteration count, and length stored for that record. Compare results using a constant-time comparison method such as `MessageDigest.isEqual` instead of looping byte by byte and stopping at the first mismatch.

## 7. Generating and Storing Salts Properly

Salts should be generated with `SecureRandom`, long enough for algorithm requirements, and unique per password or derived object. Example:

```java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();
byte[] salt = new byte[16];
random.nextBytes(salt);
```

Salts do not need to be secret. When storing password verification data or encrypted data, store sufficient metadata to reproduce the output:

- Algorithm name and format version.
- Salt.
- PRF or hash used, if selectable by the algorithm.
- Iteration count or cost/memory/parallelism parameters.
- Output length.
- Reference to policy version if parameters are centrally managed.

Never reuse a single fixed salt across all users. Never treat a salt as a secret or substitute a salt for a pepper. A pepper is an additional secret protected separately by the system; if used, it must be managed inside a KMS/HSM or suitable secret store with rotation and recovery procedures.

## 8. HKDF and Shared Secrets from ECDH

In a key exchange protocol, two parties can use ECDH to establish a shared secret. The ECDH result serves as IKM for HKDF. `info` should bind the output to the communication session, party identities or roles, algorithm, protocol version, and traffic direction per protocol design.

Example derivation labels:

| Context Label | Purpose |
|---|---|
| `app-v1/client-to-server/aes-256-gcm` | Encryption key for client-to-server traffic |
| `app-v1/server-to-client/aes-256-gcm` | Encryption key for server-to-client traffic |
| `app-v1/exporter` | Keying material dedicated to the protocol's exporter feature |

Both parties must encode context fields using the exact same canonical format to prevent discrepancies from ambiguous concatenation. Never place mutable or untrusted party-controlled inputs into `info` without authenticating and binding them to the protocol transcript.

In JCA, `Mac.getInstance("HmacSHA256")` provides HMAC as the building block for HKDF. Some JDK versions or providers include dedicated KDF APIs; availability and algorithm names must be checked against runtime documentation. When using an external library for HKDF, choose a maintained library tested against standard test vectors and approved by the organization. Avoid writing custom HKDF implementations in application code unless justified and backed by cryptographic verification capability.

## 9. Purpose Separation and Domain Separation

A common mistake is reusing the same key across multiple functions simply because the key is "already available." Doing so can introduce unintended cross-protocol interactions or amplify the impact of a key compromise.

Domain separation is the principle of using distinct labels and contexts to derive cryptographically independent outputs for different purposes. For example, from a high-entropy IKM, a system can derive an encryption key, an authentication key, and directional keys using distinct `info` strings. Label formats should include namespace, version, role, and purpose to avoid collisions across components.

Do not use the same KDF output for both AES and HMAC. If a protocol needs both encryption and authentication, prefer an AEAD mode such as AES-GCM or ChaCha20-Poly1305 per policy; if the protocol genuinely requires two independent keys, derive each separately with distinct labels. Key separation does not replace identity authentication or sound protocol design.

## 10. Using a KDF to Protect Data with Passwords

When users need to encrypt data using a password, a common design is:

1. Generate a random DEK using `SecureRandom`.
2. Encrypt the data with the DEK using an AEAD mode.
3. Run a password KDF with the password and a unique salt to derive a KEK.
4. Wrap the DEK using the KEK; store ciphertext, nonce, salt, KDF parameters, and wrapped DEK.
5. When opening data, re-derive the KEK from the password and metadata, then unwrap the DEK.

This decouples data encryption keys from passwords. When changing the password, the DEK can be rewrapped under the new KEK without re-encrypting the entire dataset. The design must explicitly specify how metadata is authenticated and how errors are handled to avoid oracles or information leakage.

```mermaid
flowchart TD
    P[User password] --> K[Password KDF]
    S[Salt and cost parameters] --> K
    K --> W[KEK]
    R[SecureRandom] --> D[Random DEK]
    D --> E[Encrypt data with AEAD]
    D --> B[Wrap DEK with KEK]
    W --> B
    E --> C[Ciphertext and nonce]
    B --> M[Wrapped DEK]
    K --> N[Store KDF metadata]
```

Do not use a password directly as an AES key. Nor should you run a password KDF once and reuse the exact same output across all files without per-object isolation. Use a dedicated random DEK per object or an explicitly managed key hierarchy.

## 11. Parameter Management and KDF Upgrades

KDF parameters are part of both the data format and security policy. When changing algorithms or cost parameters, the system must know how to read legacy records and have an upgrade plan.

- Choose cost based on benchmarks on real hardware while setting limits to prevent resource exhaustion under concurrent logins.
- Store algorithm and parameters alongside each record; never rely on library defaults that might change after upgrades.
- Upon successful login, if legacy parameters are weaker than current policy, re-derive and update the stored record through an upgrade workflow.
- Support format versioning to distinguish legacy PBKDF2 from Argon2id or newer configurations.
- Enforce input and resource limits to prevent attackers from sending excessive cost parameters causing denial of service.
- Monitor processing latency, provider errors, and upgrade rates to catch misconfigurations.

Do not arbitrarily lower parameters just to speed things up. If performance falls short, evaluate implementation tuning, rate limiting, capacity scaling, or authentication architecture changes before weakening the KDF.

## 12. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using standalone SHA-256 to store passwords | Attackers can test passwords very rapidly | Use a password KDF with salt and calibrated cost |
| Using the same salt for all users | Identical passwords produce identical outputs, aiding precomputation attacks | Generate a unique random salt per record |
| Using HKDF directly on passwords | Does not slow down password guessing | Apply Argon2id, scrypt, or PBKDF2 first |
| Using an ECDH secret directly as an encryption key | Skips normalization and context binding | Apply a standard KDF such as HKDF after KeyAgreement |
| Using one output for multiple purposes | Couples functions and expands compromise blast radius | Apply domain separation or derive separate outputs |
| Logging passwords, IKM, or derived keys | Creates uncontrolled secret copies | Scrub sensitive data and log only necessary metadata |
| Setting cost too low | Password guessing remains inexpensive | Measure and update parameters per policy |
| Setting cost excessively high without bounds | Easily causes CPU/memory exhaustion under load | Calibrate, rate-limit, and bound input parameters |
| Failing to store KDF metadata | Unable to re-derive keys or verify passwords later | Store salt, algorithm, parameters, and format version |
| Implementing cryptographic algorithms manually | Prone to subtle bugs or test-vector incompatibility | Use verified APIs/providers/libraries |

## 13. KDF Implementation Checklist in Java

Before deploying a KDF in a system, verify:

- [ ] Input is identified as a password, ECDH secret, or random root key.
- [ ] The right KDF family is selected for the entropy level and threat model.
- [ ] Salts are generated with `SecureRandom`, sufficiently long, and unique per object.
- [ ] Cost parameters are calibrated and stored with metadata.
- [ ] Outputs have only the required length and are bound to the target algorithm.
- [ ] Keys for different purposes are isolated via domain separation.
- [ ] Passwords and intermediate key material copies have short lifetimes; secrets are never logged.
- [ ] Providers and algorithms are verified on the actual deployment JDK.
- [ ] A plan exists to verify legacy records and upgrade KDF parameters.
- [ ] Resource limits and concurrency controls exist for CPU/memory-intensive derivations.

A KDF is the bridge between input secrets and keys used across the system. When selecting the right algorithm, parameters, salt, and context, Java applications can derive keys consistently, hinder password guessing, and isolate cryptographic purposes. Ultimate effectiveness still depends on input quality, root key protection, deployed providers, and key lifecycle governance.
