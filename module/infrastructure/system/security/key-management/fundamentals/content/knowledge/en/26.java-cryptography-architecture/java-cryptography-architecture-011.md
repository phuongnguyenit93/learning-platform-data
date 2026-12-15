# SecretKeyFactory

In the **Java Cryptography Architecture** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains SecretKeyFactory and how Java creates, derives, or translates secret keys through JCA. SecretKeyFactory frequently appears in password-based key derivation flows such as PBKDF2, when an application needs to turn a password into a key of appropriate length for a cryptographic algorithm. Understanding its exact role prevents confusing it with KeyGenerator, KeyFactory, or key storage in KeyStore/KMS.

## 1. What is SecretKeyFactory?

**SecretKeyFactory** is an engine class in the Java Cryptography Architecture, located in the javax.crypto package. It provides an interface to convert a KeySpec into a SecretKey object, extract a KeySpec from a SecretKey, or translate a key into a format supported by the current provider.

Primary operations:

- **generateSecret(KeySpec):** creates a SecretKey object from a key specification. For example, using PBEKeySpec to derive a key with PBKDF2.
- **getKeySpec(SecretKey, Class):** extracts a requested specification from a key, if permitted by the provider and key.
- **translateKey(SecretKey):** converts a key into a form the current SecretKeyFactory/provider can handle.

SecretKeyFactory does not generate fresh random keys the way KeyGenerator does. It processes an existing input or specification, such as a password, salt, KDF parameters, or supplied key material. Specific capabilities depend on the algorithm and provider.

For example, an application can request:

~~~java
SecretKeyFactory factory =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
~~~

It then passes a PBEKeySpec containing the password, salt, iteration count, and key length to generate the derived key. The application uses this key for encryption or, in a password storage design, uses the derived output as a password verifier.

## 2. Role of SecretKeyFactory in JCA

JCA provides engine classes with distinct responsibilities. SecretKeyFactory is one of the JCE engines, alongside Cipher, Mac, KeyGenerator, and KeyAgreement.

| Component | Role | Example |
|---|---|---|
| SecretKeyFactory | Creates/converts SecretKey from KeySpec | PBKDF2WithHmacSHA256 |
| KeyGenerator | Generates new secret keys, typically using cryptographic randomness | AES |
| KeyFactory | Creates or converts asymmetric keys | RSA, EC |
| Cipher | Encrypts and decrypts data | AES/GCM/NoPadding |
| Mac | Creates and verifies message authentication codes | HmacSHA256 |
| KeyAgreement | Produces a shared secret from key agreement | ECDH |
| KeyStore | Stores and retrieves key/certificate entries | PKCS12, JKS, PKCS11 |

The usage flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Password or KeySpec] --> B[SecretKeyFactory]
    C[Provider] --> B
    B --> D[SecretKey]
    D --> E[Cipher or Mac]
    F[KeyGenerator] --> G[Random SecretKey]
    G --> E
    H[KeyStore / KMS / HSM] -->|Stores or provides key handle| E
~~~

SecretKeyFactory handles creating or converting the key. Cipher performs the actual encryption/decryption; KeyStore or KMS/HSM handles storage and access control. An application may combine these components in a single workflow.

## 3. SecretKey, KeySpec, and SecretKeyFactory

These three concepts form the core model of the API:

- **SecretKey:** interface representing a secret key used in symmetric or related algorithms.
- **KeySpec:** specification describing a key or input data to construct a key. It may hold raw key bytes, a password, and derivation parameters.
- **SecretKeyFactory:** engine that accepts a KeySpec and builds a SecretKey, or performs translation per provider capabilities.

Common KeySpecs:

| KeySpec | Contents | Use Case |
|---|---|---|
| PBEKeySpec | Password, salt, iteration count, and key length | Password-based key derivation, e.g., PBKDF2 |
| SecretKeySpec | Raw key bytes and algorithm name | Representing existing key bytes as a SecretKey, e.g., AES |
| DESKeySpec | Key bytes for DES | Legacy system compatibility; DES is unsuitable for new designs |
| DESedeKeySpec | Key bytes for Triple DES | Legacy system compatibility per policy |

Not every provider supports every KeySpec or algorithm. Nor does a KeySpec guarantee input data is secure: SecretKeySpec can wrap arbitrary bytes, yet the application must ensure those bytes represent a valid, properly generated key of appropriate length.

## 4. Distinguishing SecretKeyFactory from KeyGenerator and KeyFactory

The API names look similar, but their purposes differ:

| API | Key Type | Typical Input Source | Output |
|---|---|---|---|
| SecretKeyFactory | Secret key | PBEKeySpec, SecretKeySpec, or other KeySpec | SecretKey |
| KeyGenerator | Secret key | Algorithm, key size, and SecureRandom | Newly generated SecretKey |
| KeyFactory | Asymmetric public/private keys | X509EncodedKeySpec, PKCS8EncodedKeySpec, or suitable spec | PublicKey or PrivateKey |

Examples:

- Generating a random AES key for a new encryption session: use KeyGenerator.
- Deriving an AES key from a user password: use SecretKeyFactory with PBKDF2.
- Creating an RSA PublicKey from X.509-encoded data: use KeyFactory.

Do not use PBKDF2 as a substitute for a random key generator when the system already has a suitable cryptographic entropy source. Password-based KDFs are designed to increase password-guessing cost; they do not replace a CSPRNG.

## 5. Providers and SecretKeyFactorySpi

SecretKeyFactory is the high-level API. Providers supply implementations through the SPI, specifically the SecretKeyFactorySpi class. A provider may support one KDF algorithm while lacking another or lacking support for all KeySpec types.

SPI methods map directly to core operations:

| SPI Method | Responsibility |
|---|---|
| engineGenerateSecret(KeySpec) | Creates a SecretKey from a KeySpec |
| engineGetKeySpec(SecretKey, Class) | Returns a KeySpec compatible with the key |
| engineTranslateKey(SecretKey) | Converts a key into a form usable by the provider |

JCA locates a provider offering a SecretKeyFactory service for the requested algorithm. You can let the runtime select a provider by priority order or specify a provider explicitly if the application has clear requirements.

~~~java
SecretKeyFactory factory =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");

System.out.println("Algorithm: " + factory.getAlgorithm());
System.out.println("Provider: " + factory.getProvider().getName());
~~~

Do not assume every JDK or provider offers the same algorithm list. Before deploying, check the exact runtime version, provider, algorithm policies, and hardware environment.

## 6. PBKDF2 and PBEKeySpec

PBKDF2 (Password-Based Key Derivation Function 2) is a KDF that uses a password, salt, iteration count, and output length to produce a derived key. Repeating the function raises the cost per password guess, making bulk guessing attacks more resource-intensive.

Key inputs:

- **Password:** user-supplied character password or managed input secret.
- **Salt:** unique random value per record or derivation; the salt does not need to be secret.
- **Iteration count:** number of iterations; higher values make derivation more time-consuming.
- **Key length:** number of output bits to generate.
- **PRF:** pseudorandom function used by PBKDF2, such as HMAC-SHA-256.

PBEKeySpec carries these parameters to SecretKeyFactory:

~~~java
PBEKeySpec spec = new PBEKeySpec(
        passwordChars,
        salt,
        iterationCount,
        256
);
SecretKeyFactory factory =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
SecretKey derivedKey = factory.generateSecret(spec);
~~~

Iteration count must not be chosen arbitrarily or copied as a fixed constant without benchmarking on the deployment environment. Follow current policy, benchmark on real hardware, enforce resource limits, and store parameters alongside algorithm version to support future upgrades. Salts should be generated with SecureRandom, be sufficiently long, and never be reused across accounts or records.

PBKDF2 is suitable when broad compatibility or specific standards compliance is required. For password storage, dedicated GPU-resistant functions such as Argon2id or scrypt may be preferable if policy and available libraries allow. Do not treat PBKDF2 as the default choice for every KDF problem.

## 7. Example: Deriving an AES Key from a Password

The example below uses SecretKeyFactory with PBKDF2WithHmacSHA256 to derive a 256-bit AES key. The iterationCount value must come from benchmarked and verified policy configuration; the example does not hardcode a universal constant for all systems.

~~~java
import java.util.Arrays;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class PasswordKeyDerivation {
    public static SecretKey deriveAesKey(
            char[] password,
            byte[] salt,
            int iterationCount) throws Exception {

        if (password == null || salt == null || salt.length < 16) {
            throw new IllegalArgumentException("Invalid password or salt");
        }
        if (iterationCount <= 0) {
            throw new IllegalArgumentException("Invalid iteration count");
        }

        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterationCount, 256);
        byte[] encoded = null;
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            SecretKey derived = factory.generateSecret(spec);
            encoded = derived.getEncoded();
            if (encoded == null || encoded.length != 32) {
                throw new IllegalStateException(
                        "Provider did not return an exportable 256-bit key");
            }
            return new SecretKeySpec(encoded, "AES");
        } finally {
            spec.clearPassword();
            if (encoded != null) {
                Arrays.fill(encoded, (byte) 0);
            }
        }
    }
}
~~~

SecretKeySpec copies the key bytes when instantiated. The intermediate encoded array is cleared in finally to reduce the window during which the application holds an extra copy. This does not guarantee that every copy in the heap, provider, or native memory has been physically erased. PBEKeySpec also retains an internal copy of the password, so call clearPassword after use.

The method above does not clear the caller-supplied password array because ownership belongs to the caller. The caller must decide when to clear its array after completion. Avoid converting passwords to String because Strings are immutable and cannot be proactively cleared.

If a provider returns a non-exportable SecretKey, getEncoded() may return null. In that case, a SecretKeySpec cannot be built from raw bytes as shown. Use a provider-supported flow or keep operations inside the HSM/KMS rather than attempting to force-export key material against policy.

## 8. Using PBKDF2 for Password Storage

When storing user passwords, the goal is storing a verifier to compare at login, not storing passwords or keys to decrypt passwords later. Applications can use SecretKeyFactory to compute a derived value from the password and store:

- Algorithm/KDF name and PRF.
- Unique per-account salt.
- Iteration count or cost parameters.
- Output length.
- Derived value (verifier).
- Format version to support parameter upgrades.

During login, the application reads the metadata, re-derives from the entered password, and compares outputs in a timing-resistant manner. Never use a single global salt, never store plaintext passwords, and never log verifiers.

~~~java
import java.security.MessageDigest;
import java.util.Arrays;

public final class PasswordVerifier {
    public static boolean matches(byte[] expected, byte[] candidate) {
        return MessageDigest.isEqual(expected, candidate);
    }
}
~~~

This snippet only illustrates the JDK's constant-time comparison; computing candidate requires using the exact stored KDF, salt, PRF, iteration count, and key length. If legacy parameters no longer meet policy, upon successful authentication the system can re-derive and store an updated verifier using current parameters via an upgrade workflow.

Password storage and password-based encryption may both use PBKDF2, yet they have different goals. In password storage, the output is a verifier for comparison. In encryption, the output acts as a key for Cipher and requires managing nonces/IVs, tags, data identifiers, and key lifecycles.

## 9. Deriving Keys from a Master Secret and HKDF

Not every KDF input is a password. When the input is a high-entropy random master secret, systems typically use an appropriate KDF such as HKDF to derive purpose-specific subkeys. HKDF comprises extract and expand steps, using salt and context info to isolate keys by application, tenant, or function.

PBKDF2 is built to handle potentially low-entropy inputs such as passwords by raising guessing cost. Running PBKDF2 on a random master key does not automatically improve security; it may simply add unnecessary overhead. Choose the KDF based on input type and standard requirements.

Availability of a SecretKeyFactory API for a specific KDF algorithm depends on the provider. Do not assume HKDF or every PBKDF2 variant exists in every JDK. Inspect providers and use a maintained library/implementation if the required algorithm is absent from the runtime.

## 10. getKeySpec and translateKey

Beyond generateSecret, SecretKeyFactory provides two conversion operations.

**getKeySpec** asks the provider to represent a SecretKey as a specific KeySpec. This can be useful when exporting key material or storing an appropriate representation, yet it can also expose raw key bytes. If a key is designed to be non-exportable, the provider may reject the call or refuse the requested spec type.

**translateKey** converts a SecretKey into a form supported by the current factory/provider. It helps when interoperating across providers, but is not a key wrapping, backup, or network transport mechanism. Translating keys may require accessing key material depending on the provider and key type.

Example checking exportability:

~~~java
byte[] encoded = secretKey.getEncoded();
if (encoded == null) {
    // Provider does not expose raw key bytes.
    // Continue using the key handle via the provider if supported.
}
~~~

Never call getEncoded merely for debugging or logging. For sensitive keys, export key material only with approved justification, protective controls, and plans to wipe temporary copies.

## 11. SecretKeyFactory and SecretKeySpec

SecretKeySpec is a wrapper that turns existing raw key bytes into a SecretKey object for a specified algorithm. It does not derive keys, check entropy sources, or generate secure keys on its own.

Example:

~~~java
byte[] keyBytes = obtainKeyBytesFromApprovedSource();
SecretKey aesKey = new SecretKeySpec(keyBytes, "AES");
~~~

This snippet is valid only if keyBytes were properly generated and protected, match a valid AES key length, and come from an approved provisioning source. If the input is a password, never pass raw password bytes directly into SecretKeySpec as an AES key. Use a KDF such as PBKDF2 or another appropriate mechanism.

SecretKeyFactory may accept SecretKeySpec as a KeySpec in supporting providers, though it is not always necessary. With existing raw key bytes, instantiating SecretKeySpec directly is usually clearer. For password-based derivation or provider-specific translation, use SecretKeyFactory.

## 12. SecretKeyFactory and KeyStore/KMS/HSM

SecretKeyFactory is not a key store and does not manage access control, rotation, backup, or destruction. After creating a SecretKey, the application must decide where to store it and how it is used.

| Component | Responsibility |
|---|---|
| SecretKeyFactory | Derives or translates secret keys |
| KeyStore | Stores and retrieves entries per supported provider and store type |
| KMS | Manages key lifecycle, policies, versions, auditing, and service-level cryptographic operations |
| HSM | Protects key material inside hardware and executes cryptographic operations per policy |
| Cipher/Mac | Consumes keys for encryption/decryption or message authentication |

In software, SecretKeyFactory can return exportable keys passed to Cipher. With HSM/KMS, providers may support handle-based keys or in-device derivation services. Not every HSM provider implements SecretKeyFactory for every KDF.

If keys must remain non-exportable, do not call getEncoded or getKeySpec to try retrieving raw keys. Use provider APIs to derive or consume keys inside the device, while verifying policies, operation permissions, and auditing.

## 13. Common Errors and Handling

| Error | Possible Cause | Troubleshooting |
|---|---|---|
| NoSuchAlgorithmException | Provider does not support the KDF/algorithm name | Verify standard names, JDK, provider, and policy |
| NoSuchProviderException | Specified provider is not installed or recognized | Check provider configuration and deployment environment |
| InvalidKeySpecException | Wrong KeySpec type, invalid parameters, or unsupported by provider | Inspect KeySpec, salt, iteration count, and key length |
| InvalidKeyException | SecretKey incompatible with target provider or algorithm | Check algorithm, key length, and translation support |
| getEncoded returns null | Key is non-exportable or provider does not expose encoding | Use key handle via provider; do not force export |
| Derived outputs differ | Different salt, PRF, iteration count, key length, or password handling rules | Store full metadata and normalize encoding per policy |
| Performance too slow | Iteration count too high or excessive concurrent derivations | Benchmark, enforce resource limits, and adjust policy intentionally |
| Derived key unusable with Cipher | Incompatible algorithm/key representation | Construct SecretKey with exact algorithm or use directly supporting provider |

Do not catch all errors and silently downgrade to a weaker algorithm or lower iteration count. When a KDF is unavailable, sensitive operations should fail safely and trigger a configuration alert.

## 14. Security Risks When Using SecretKeyFactory

- **Fixed or reused salts:** causes accounts with identical passwords to yield identical verifiers, aiding precomputation attacks.
- **Low iteration counts:** lowers an attacker's password-guessing cost.
- **Using passwords directly as keys:** skips KDF protection and lacks guaranteed length/entropy.
- **Choosing the wrong KDF:** using a password KDF for a random master secret or vice versa without justification.
- **Leaking passwords/derived keys:** logs, exceptions, or dumps can expose sensitive inputs and outputs.
- **Failing to store metadata:** makes it impossible to re-verify verifiers or decrypt data after parameter updates.
- **Unnecessary key export:** getEncoded/getKeySpec creates extra copies of key material.
- **Failing to clear temporary copies:** passwords and byte arrays linger longer than needed.
- **Omitting resource limits:** CPU-intensive KDFs can be abused for resource exhaustion via concurrent logins.
- **Assuming SecretKeyFactory stores keys:** the factory only creates/converts; applications must still protect and manage the resulting lifecycle.

When processing password inputs, rate-limit requests and bound concurrent KDF executions to prevent denial of service. KDF parameters must be strong enough while benchmarked so the system sustains legitimate load.

## 15. Lifecycle of a Derived Key

Keys produced by SecretKeyFactory remain cryptographic keys and must be managed like any other key:

1. **Define purpose:** password verifier, AES key, or purpose-specific subkey.
2. **Choose KDF:** based on input entropy, applicable standards, and provider support.
3. **Generate salt/context:** use appropriate values, unique per object and non-secret if specified by the algorithm.
4. **Derive:** invoke SecretKeyFactory with policy-approved parameters.
5. **Use:** pass SecretKey to Cipher/Mac or store verifier alongside metadata.
6. **Store:** protect keys or verifiers; never log key material.
7. **Upgrade:** when policy changes, re-derive after successful authentication or re-encrypt data per plan.
8. **Destroy:** eliminate key byte arrays, SecretKey objects, and dependent data when no longer needed; if keys are reproducible from a password/master secret, address both the source and metadata per destruction goals.

For password verifiers, upgrades can typically occur at successful login: verify with old parameters, then generate and save a new verifier with current parameters. For data encryption keys, you cannot simply change the salt or iteration count and discard the old key while ciphertexts still require decryption. Retain decryption capability or re-encrypt data before destroying.

## 16. Application Flow Example: Encrypting Data with a Derived Key

A desktop application needs to encrypt a file using a user-entered password. Conceptual workflow:

1. Generate a fresh random salt for the encryption operation.
2. Use SecretKeyFactory with PBKDF2 to derive an AES key from the password and salt.
3. Generate a fresh, unique nonce for AES-GCM encryption.
4. Use Cipher to encrypt the file and authenticate metadata with AAD if appropriate.
5. Store salt, KDF parameters, nonce, ciphertext, and authentication tag alongside version metadata.
6. When opening the file, read metadata, re-derive the key with exact parameters, and verify the tag before using plaintext.
7. When changing the password, derive a new key and re-encrypt the data or use an appropriate envelope design.

In server systems, do not use a user password directly as a master key across multiple accounts' data. Design key separation, access control, and recovery. When using KMS/HSM, generate random DEKs wrapped by a KEK; password KDFs solve a different problem from centralized KEK management.

## 17. SecretKeyFactory Usage Checklist

- [ ] Clearly identified the purpose: password verifier, password-based encryption, or key conversion.
- [ ] Selected SecretKeyFactory rather than KeyGenerator/KeyFactory appropriate to the task.
- [ ] Verified algorithm name and provider on the exact deployment JDK.
- [ ] PBEKeySpec uses appropriate password, salt, iteration count, and key length.
- [ ] Salts are randomly generated and unique per object/derivation.
- [ ] KDF parameters are benchmarked, stored in metadata, and covered by an upgrade plan.
- [ ] Passwords are never used directly as key bytes.
- [ ] Passwords and intermediate byte arrays have minimal lifetimes and are cleared when possible.
- [ ] Do not call getEncoded/getKeySpec unless exporting key material is required.
- [ ] Non-exportable keys are used via appropriate provider/HSM/KMS mechanisms.
- [ ] Password verifiers are compared in constant time and never stored in plaintext.
- [ ] KDF workloads enforce rate limits and concurrency caps.
- [ ] Rotation, recovery, retention, and destruction of derived keys are defined.

SecretKeyFactory is the engine class used to create or convert secret keys from key specifications through JCA providers. It is especially useful for PBKDF2 and password-based derivation flows, though it does not replace KeyGenerator, Cipher, or a key management system. By selecting the right KDF, persisting full parameters, minimizing export, and governing the resulting lifecycle, Java applications can derive keys consistently while protecting passwords and key material.
