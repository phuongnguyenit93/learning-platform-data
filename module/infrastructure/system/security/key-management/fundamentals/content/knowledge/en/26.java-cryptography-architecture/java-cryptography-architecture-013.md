# KeyGenerator

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `javax.crypto.KeyGenerator` in the Java Cryptography Architecture (JCA).
- Distinguish generating a new secret key via `KeyGenerator` from generating an asymmetric key pair, importing keys, and deriving keys from passwords or other secrets.
- Select an appropriate algorithm, key size, provider, and `SecureRandom` when initializing the generator.
- Generate AES, HMAC, and other provider-supported secret keys while understanding each algorithm's limits.
- Use `SecretKey` in AES-GCM and store keys in KeyStore, HSM, or KMS according to architecture.
- Manage purpose, version, rotation, backup, access control, and destruction for generated keys.
- Identify configuration errors, unintended key exports, and differences between software providers and HSM/KMS providers.

## 1. What is KeyGenerator?

`javax.crypto.KeyGenerator` is a JCA engine class used to generate secret keys for symmetric cryptographic algorithms. The application requests a generator by algorithm name, configures key size or required parameters, and calls `generateKey()` to obtain a `SecretKey` object.

Basic example:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey key = generator.generateKey();
```

KeyGenerator frees applications from manually generating a byte array and guessing how to convert it into a valid key. The provider is responsible for generating key material according to the selected algorithm and implementation.

In key management, KeyGenerator often participates in creating DEKs or HMAC keys. After generation, the application must still decide where the key is stored, who is authorized to use it, what data depends on it, and when it must be rotated or destroyed.

## 2. Where Does KeyGenerator Fit in JCA?

JCA provides a unified API for cryptographic operations. `KeyGenerator` is the application-facing API; algorithm implementations are supplied by providers through `KeyGeneratorSpi`.

```mermaid
flowchart TD
    APP[Java application] --> KG[KeyGenerator API]
    KG --> SPI[KeyGeneratorSpi]
    SPI --> P[JCA Provider]
    P --> R[SecureRandom / entropy source]
    P --> K[SecretKey implementation]
    K --> STORE[KeyStore / HSM / KMS workflow]
```

A provider may generate keys in software, inside a token, or inside an HSM. The returned `SecretKey` object may hold exportable key bytes or simply serve as an opaque handle referencing a key protected inside hardware.

Commonly used APIs:

| API | Role |
|---|---|
| `KeyGenerator.getInstance(algorithm)` | Obtains a generator for the algorithm from the selected provider |
| `KeyGenerator.getInstance(algorithm, provider)` | Selects a specific provider |
| `init(int keysize)` | Initializes with key size in bits |
| `init(int keysize, SecureRandom random)` | Specifies key size and random source |
| `init(SecureRandom random)` | Uses provider defaults with the specified random source |
| `init(AlgorithmParameterSpec params)` | Initializes with algorithm parameters if supported by the provider |
| `init(AlgorithmParameterSpec params, SecureRandom random)` | Specifies both parameters and random source |
| `generateKey()` | Generates and returns a `SecretKey` |
| `getAlgorithm()` / `getProvider()` | Inspects the actual algorithm and provider |

## 3. What Types of Keys Does KeyGenerator Create?

KeyGenerator primarily creates shared secret keys for symmetric algorithms or MACs. For example:

- AES keys for encrypting and decrypting data.
- HMAC keys for creating and verifying message authentication codes.
- ChaCha20 keys if supported by the provider.
- Secret keys for other algorithms registered by the provider.

KeyGenerator does not create public/private key pairs such as RSA or EC. For asymmetric algorithms, use `KeyPairGenerator`.

| Need | Suitable API |
|---|---|
| Generate an AES key | `KeyGenerator.getInstance("AES")` |
| Generate an HMAC key | `KeyGenerator.getInstance("HmacSHA256")` |
| Generate a ChaCha20 key | `KeyGenerator.getInstance("ChaCha20")` if supported by provider |
| Generate an RSA key pair | `KeyPairGenerator.getInstance("RSA")` |
| Generate an EC key pair | `KeyPairGenerator.getInstance("EC")` |
| Derive a key from a password | `SecretKeyFactory` with an appropriate KDF, e.g., PBKDF2 |

## 4. KeyGenerator, KeyPairGenerator, and SecretKeyFactory

These three APIs serve distinct purposes:

| API | Primary Inputs | Output | Use Case |
|---|---|---|---|
| `KeyGenerator` | Algorithm, key size/parameters, SecureRandom | New `SecretKey` | AES, HMAC, symmetric secret keys |
| `KeyPairGenerator` | Algorithm, key size/parameters, SecureRandom | `KeyPair` with public/private keys | RSA, EC, and asymmetric algorithms |
| `SecretKeyFactory` | `KeySpec` or provider-supported material | `SecretKey` created/converted from key specification | PBKDF2, representation conversion, or provider-specific import |

Never use `KeyGenerator` to create a key from a password by treating the password as a seed. Passwords typically have low entropy and require a dedicated KDF with salt, cost parameters, and proper policy.

## 5. Obtaining a KeyGenerator Instance

Obtain a generator by algorithm:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
```

Select a specific provider when required by the system:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES", provider);
```

Or select a provider by name:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES", "SunJCE");
```

The provider name in the example depends on the JDK and environment. Do not assume every runtime includes `SunJCE`, or that every provider supports the same algorithms and key sizes. Specifying a nonexistent provider throws `NoSuchProviderException`; an unsupported algorithm throws `NoSuchAlgorithmException`.

In production, provider selection must be controlled via configuration, dependencies, and security policy. Never silently downgrade to another provider when a required provider is unavailable without explicit approval.

## 6. Initializing with Key Size

`init(int keysize)` accepts key size in bits. For example, AES supports standard sizes of 128, 192, and 256 bits across common Java providers.

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey key = generator.generateKey();
```

Key size must be chosen according to algorithm, security baseline, policy, and interoperability. Not every algorithm permits every size. A provider may reject an invalid key size with `InvalidParameterException` or a corresponding error.

Do not assume larger key sizes are always better. Select the exact size per standards and algorithm requirements; oversized keys can hurt interoperability or add overhead without corresponding benefit.

## 7. Initializing with SecureRandom

`SecureRandom` can be supplied at initialization:

```java
SecureRandom secureRandom = new SecureRandom();
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, secureRandom);
SecretKey key = generator.generateKey();
```

SecureRandom supplies randomness for key generation. Never use `Random`, `ThreadLocalRandom`, timestamps, or fixed seeds to generate production keys.

Typically, applications can let the provider manage seeding via `new SecureRandom()`. Do not call `setSeed(System.currentTimeMillis())`; that data is predictable and can weaken initialization depending on implementation.

## 8. Initializing with AlgorithmParameterSpec

Some algorithms or providers require parameters beyond key size. The API accepts an `AlgorithmParameterSpec`:

```java
generator.init(parameterSpec, secureRandom);
```

Accepted parameter spec types depend on the algorithm and provider. Not every KeyGenerator supports a specific parameter spec. If the provider does not understand the parameters, it may throw `InvalidAlgorithmParameterException`.

For AES, parameters such as GCM nonce/tag length belong to `Cipher` configuration during encryption, not to AES key generation. Do not confuse key generation parameters with encryption operation parameters.

## 9. Omitting Explicit Initialization: Provider Defaults

If `generateKey()` is called without calling `init`, the provider may apply algorithm default parameters. Defaults can vary across providers or JDK versions.

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
SecretKey key = generator.generateKey();
```

This snippet may run, but production code should initialize explicitly whenever key size or parameters form part of security policy. Writing `init(256, secureRandom)` makes intent and requirements clear during review.

Do not rely on defaults if interoperability across multiple providers, HSMs, or runtimes is required.

## 10. Generating AES Keys

AES is a widely used symmetric block cipher. Standard key sizes are 128, 192, and 256 bits. Example creating an AES-256 key:

```java
KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
aesGenerator.init(256, new SecureRandom());
SecretKey aesKey = aesGenerator.generateKey();
```

The key is used with `Cipher` using an appropriate transformation, such as `AES/GCM/NoPadding`. KeyGenerator only produces the key; it does not determine mode, nonce, tag length, AAD, or ciphertext storage formatting.

Do not use AES-ECB for new business data. For authenticated data encryption, AES-GCM is a common choice provided nonces are properly managed and usage limits are enforced.

## 11. Generating HMAC Keys

HMAC uses a shared secret key to create and verify MACs. Keys can be generated via KeyGenerator:

```java
KeyGenerator hmacGenerator = KeyGenerator.getInstance("HmacSHA256");
hmacGenerator.init(256, new SecureRandom());
SecretKey hmacKey = hmacGenerator.generateKey();
```

Key size should follow policy and HMAC algorithm requirements. HMAC-SHA-256 typically uses a high-entropy key; never use user passwords directly as HMAC keys.

Never reuse the same key for both AES encryption and HMAC. Separating purposes reduces key-reuse risk, simplifies access control, and enables independent rotation.

## 12. Generating ChaCha20 Keys

Some Java providers support `KeyGenerator` for ChaCha20:

```java
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256, new SecureRandom());
SecretKey key = generator.generateKey();
```

ChaCha20 uses a 256-bit key. Nonces/counters are supplied when initializing the cipher via corresponding APIs such as `ChaCha20ParameterSpec`; they are not generated alongside the key by KeyGenerator.

Support depends on the JDK/provider. Verify algorithm availability in the deployment environment before relying on it.

## 13. KeyGenerator Does Not Generate Nonces or IVs

Keys and nonces/IVs are distinct types of data. KeyGenerator generates secret keys. Nonces/IVs are generated or managed when performing encryption.

Example with AES-GCM:

```java
byte[] nonce = new byte[12];
secureRandom.nextBytes(nonce);
GCMParameterSpec parameters = new GCMParameterSpec(128, nonce);
cipher.init(Cipher.ENCRYPT_MODE, aesKey, parameters);
```

A 96-bit GCM nonce is commonly used. Nonces do not need to be secret, but must be unique under the same key per GCM requirements. When using random nonces, enforce encryption count limits and collision bounds; high-volume workloads may require securely managed nonce counters.

Never invoke `KeyGenerator` to "generate an IV." Nor should a key be reused as a nonce or vice versa.

## 14. Java 17 Example: Generating an AES Key and Encrypting with AES-GCM

The example below generates an AES-256 key, creates a 12-byte nonce, encrypts data with AES-GCM, and verifies via decryption. AAD binds the ciphertext to context.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyGeneratorAesGcmDemo {
    private KeyGeneratorAesGcmDemo() {}

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, random);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] aad = "tenant=42;record=invoice-9001"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "amount=125000;currency=VND"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        encryptor.updateAAD(aad);
        byte[] ciphertextAndTag = encryptor.doFinal(plaintext);

        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        decryptor.updateAAD(aad);
        byte[] recovered = decryptor.doFinal(ciphertextAndTag);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("Plaintext verification failed");
        }

        System.out.println("Key algorithm: " + key.getAlgorithm());
        System.out.println("Nonce length: " + nonce.length);
        System.out.println("Ciphertext and tag length: " + ciphertextAndTag.length);
        System.out.println("AES-GCM round trip succeeded");

        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
    }
}
```

This is an API learning example, not production storage code. In real systems, ciphertexts must be stored with the nonce, tag (appended here in `doFinal` output), and necessary metadata. Keys must be stored in KeyStore/HSM/KMS; never write raw keys to logs or databases. Buffer cleanup only reduces the lifetime of certain in-memory copies and does not guarantee the JVM erases all copies.

## 15. KeyGenerator and SecureRandom

KeyGenerator can use the provider's own random source if the caller omits `SecureRandom`. When explicit control over the random source is needed, pass an instance chosen per policy.

Guidelines:

- Use SecureRandom, never a general-purpose PRNG.
- Never self-seed with timestamps, counters, or fixed values.
- Avoid creating a new SecureRandom for every key unnecessarily; evaluate lifecycle and provider.
- Record algorithm/provider details for configuration diagnostics, never seeds or key outputs.
- Never downgrade to a weak generator when the requested provider is unavailable.

SecureRandom supplies randomness; KeyGenerator applies that randomness to key generation per algorithm/provider.

## 16. Key Size and Security Strength

Key size is the bit length of the key representation. Actual security strength also depends on the algorithm, cryptographic construction, mode, implementation, and other constraints.

| Algorithm | Common Key Sizes | Notes |
|---|---:|---|
| AES | 128, 192, 256 bits | Select per security policy and compatibility |
| HMAC-SHA-256 | Configurable; 256 bits is common | Key must have high entropy; never use passwords directly |
| ChaCha20 | 256 bits | Nonce/counter configured on Cipher |
| DES | 56 effective bits | Obsolete; never use for new systems |
| 3DES | 112/168 nominal bits depending on variant | Deprecated/restricted in modern standards and new systems |

Do not pick legacy algorithms merely because a provider still supports them. Check organizational baselines, applicable standards, and peer compatibility.

## 17. AlgorithmParameterSpec Is Not Cipher Parameters

`KeyGenerator.init(AlgorithmParameterSpec, SecureRandom)` configures key generation when required by an algorithm/provider. By contrast, `Cipher.init(...)` configures a specific encryption/decryption operation.

For example:

- AES key size belongs to KeyGenerator.
- GCM nonce and tag length belong to `GCMParameterSpec` during Cipher initialization.
- ChaCha20 nonce/counter belong to `ChaCha20ParameterSpec` during Cipher initialization.
- RSA OAEP parameters belong to `OAEPParameterSpec` when configuring Cipher, not AES key generation.

Confusing these two parameter layers can break code or create false security assumptions.

## 18. Providers and Compatibility

An algorithm name may be supported by multiple providers. Providers can differ in key sizes, parameter specs, key encodings, import/export capabilities, performance, and error reporting.

When choosing a provider, check:

- Is the algorithm supported?
- Which key sizes are accepted?
- Can SecureRandom or parameters be supplied?
- Is the returned key exportable?
- Does it support storing keys in a KeyStore or token?
- Can the key object be used with a different Cipher provider?
- Is the provider approved for compliance requirements?
- How does it behave when the device or service is unavailable?

Never assume a `SecretKey` generated by provider A works directly with Cipher on provider B. Test interoperability on the exact target runtime and hardware.

## 19. KeyGenerator and HSM/PKCS#11

An HSM can expose KeyGenerator through a PKCS#11 provider or a specialized provider. Keys are then generated inside the HSM and returned as opaque `SecretKey` handles.

Points to verify:

- Does the HSM support the required algorithm and key size?
- In which token, slot, and partition is the key created?
- Is the object persisted across restarts?
- Does the key carry a non-extractable attribute?
- Who is authorized to create, use, back up, rotate, and destroy keys?
- Does the HSM have suitable HA, backups, quorum, and auditing?
- Can the key handle be used across multiple nodes or provider sessions?

Not every HSM/provider supports identical capabilities. `KeyGenerator.getInstance("AES", pkcs11Provider)` succeeding does not by itself prove the key is persisted or satisfies non-exportability policy.

## 20. getEncoded Can Return null

With software providers, `SecretKey.getEncoded()` usually returns a byte array containing the key encoding. With opaque or non-exportable keys, the method may return `null`.

```java
byte[] encoded = secretKey.getEncoded();
if (encoded == null) {
    // Key is not available as an exportable byte representation.
}
```

`null` is not necessarily an error. It can indicate the provider intentionally forbids exporting key material. When non-exportability is required, never call export APIs to force retrieving raw bytes; use Cipher/Signature or provider APIs to run operations within the protection boundary.

Never put key bytes in logs, exceptions, telemetry, databases, or temporary files for "debugging."

## 21. KeyGenerator and KeyStore

After generating a key, the application can store it in a KeyStore if the provider supports `SecretKeyEntry`:

```java
KeyStore keyStore = KeyStore.getInstance("JCEKS");
keyStore.load(null, storePassword);

KeyStore.SecretKeyEntry entry = new KeyStore.SecretKeyEntry(secretKey);
KeyStore.ProtectionParameter protection =
        new KeyStore.PasswordProtection(entryPassword);

keyStore.setEntry("payments-aes-v1", entry, protection);
keyStore.store(outputStream, storePassword);
```

KeyGenerator and KeyStore solve two separate problems: KeyGenerator generates keys; KeyStore manages storing and retrieving entries. The KeyStore type/provider must support secret keys. A software KeyStore still depends on passwords, filesystem permissions, and host protection; it is not equivalent to an HSM.

## 22. KeyGenerator and KMS

A KMS can generate keys directly inside its service or expose APIs to generate data keys. In envelope encryption, applications often receive a short-lived plaintext DEK alongside a wrapped DEK for storage, while the KEK remains inside the KMS.

There is no need to generate a key locally with KeyGenerator and upload it to KMS if the KMS already provides a suitable data-key generation API. If the organization uses BYOK/import, explicitly define the entropy source, import workflow, key origin, and control over original key material copies.

| Model | Key Generation Method | Management Location |
|---|---|---|
| Software local | `KeyGenerator` in JVM | Protected KeyStore/secret storage |
| HSM-backed | KeyGenerator provider generates inside HSM | HSM object, often opaque/non-exportable |
| KMS-generated | KMS API generates key or DEK | KMS manages key material and policy |
| BYOK/import | Generated externally then imported per workflow | KMS/HSM post-import, plus controls on original copy |

Never download a raw KEK from KMS into the JVM if the goal is keeping the KEK non-exportable. Use wrap/unwrap or encryption/decryption APIs according to architecture.

## 23. Key Generation vs. Key Derivation

KeyGenerator creates fresh keys using randomness. Key derivation produces keys from an input secret, such as a password or master secret, via a KDF.

| Need | Appropriate Tool |
|---|---|
| Create a fresh independent AES key | `KeyGenerator` |
| Derive a key from a user password | PBKDF2, scrypt, Argon2, or approved KDF |
| Derive subkeys from a master secret | HKDF or protocol-compliant KDF |
| Generate an RSA/EC key pair | `KeyPairGenerator` |
| Import formatted key material | Supported import provider/API, e.g., `SecretKeyFactory` and `KeySpec` |

Never hash a password once and use the output as an AES key. Passwords have low entropy and require a KDF with a salt and suitable work factor. Never build HKDF/PBKDF manually by concatenating hashes.

## 24. Purpose Separation and Key Metadata

KeyGenerator only returns a `SecretKey`; it does not enforce business policy. Applications must attach metadata to keys:

- Key ID, alias, and version.
- Algorithm, key size, and provider.
- Purpose: data encryption, HMAC, wrapping, or permitted usage.
- Owner, service, tenant, and environment.
- Creation time, cryptoperiod, and status.
- Exportability, extractability, or HSM attributes where applicable.
- Data/ciphertexts dependent on the key.
- Backup, rotation, revocation, and destruction plans.

Never share a single AES key across multiple tenants or multiple purposes merely to reduce key count. Isolating keys by purpose and data boundary reduces blast radius.

## 25. Rotating Keys Generated by KeyGenerator

When rotating, create a new key under a new version instead of overwriting the old key. A simple model:

```text
payments-aes-v1 -> decrypt historical data
payments-aes-v2 -> encrypt new data and decrypt v2 data
```

A typical workflow includes:

1. Generate a new key via KeyGenerator or KMS/HSM.
2. Store the key under a new alias/version.
3. Update writers to use the new key.
4. Have readers select the key from the ciphertext's version metadata.
5. Re-encrypt historical data or rewrap DEKs if envelope encryption allows.
6. Test backup/restore and reconcile dependencies.
7. Retire/destroy the old key only once no data or backups depend on it.

During transition, use dual-read/single-write: capable of reading old and new versions while writing only with the new version. Never delete the old key immediately after switching writers.

## 26. Error Handling and Provider Failures

Common errors:

| Error | Possible Cause | Remediation |
|---|---|---|
| `NoSuchAlgorithmException` | Provider lacks the algorithm | Check JDK/provider and algorithm name |
| `NoSuchProviderException` | Provider name does not exist | Verify provider registration and configuration |
| `InvalidParameterException` | Invalid key size or parameter | Check algorithm/provider limits |
| `InvalidAlgorithmParameterException` | Provider does not support parameter spec | Use algorithm-appropriate parameters or another approved provider |
| `ProviderException` | Internal provider or device error | Check HSM/KMS/provider health and audits |
| Key is non-exportable | Key is opaque/non-extractable | Execute operations via the provider; do not force export |

Never fall back to `Random`, fixed keys, or weak providers when KeyGenerator fails. For production key generation, treat provider errors as security/operational failures and raise alerts.

## 27. Concurrency and KeyGenerator Lifecycle

Do not assume every `KeyGenerator` implementation is thread-safe when called concurrently on a single instance. Instantiate per operation or synchronize explicitly depending on overhead and provider.

Principles:

- Do not share a mutable generator across threads unless thread-safety is verified.
- Never call `init` again on an instance actively used by another thread.
- Separate configurations by algorithm/key size/purpose.
- With HSMs, evaluate session, slot, and concurrent operation limits.
- Measure latency and throughput against the real provider; never optimize by weakening randomness quality.

KeyGenerator is generally not an object that needs to be long-lived. You can create the generator, configure it, generate the key, and discard the instance per application lifecycle.

## 28. Testing KeyGenerator

Test suites should verify:

- The provider supports the expected algorithm and key size.
- `generateKey()` returns a key with the expected algorithm.
- For exportable software keys, encoded length matches expectations.
- Generated keys differ across repeated calls; no hardcoded or fixed seed behavior exists.
- AES-GCM round trips succeed with unique nonces.
- Modifying AAD or ciphertext causes authentication failure.
- KeyStore can store and read keys if file-based KeyStore is used.
- HSM keys carry expected extractability, persistence, and policy attributes.
- Provider failure does not trigger weak fallbacks.
- Rotation preserves reading old data while writers use only the new version.

Statistical checks or comparing two generated keys for inequality do not prove a CSPRNG is secure. Evaluating randomness requires inspecting the provider, entropy source, algorithm, and validation.

## 29. Example: Inspecting Generator Configuration

You can record algorithm and provider details to aid operations:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, new SecureRandom());

System.out.println("Algorithm: " + generator.getAlgorithm());
System.out.println("Provider: " + generator.getProvider().getName());
```

Never log key bytes, seeds, or passwords. Provider details help investigate differences across local, test, and production environments. If compliance requirements apply, reconcile this metadata against approved providers/modules.

## 30. Anti-Patterns to Avoid

1. **Building AES keys from timestamps or counters.** Keys become predictable.
2. **Using `Random` instead of SecureRandom.** Fails cryptographic requirements.
3. **Omitting `init` when policy requires a specific key size.** Output depends on provider defaults.
4. **Using KeyGenerator to create RSA key pairs.** Must use KeyPairGenerator.
5. **Using KeyGenerator to generate GCM nonces.** Nonces belong to encryption operations and require per-key uniqueness.
6. **Using the same key for AES and HMAC.** Violates purpose separation.
7. **Using passwords directly as keys.** Requires a proper KDF or random key generation.
8. **Writing `getEncoded()` to logs or databases.** Creates uncontrolled key material copies.
9. **Assuming HSMs always support every algorithm/key size.** Capabilities depend on device and provider.
10. **Assuming `SecretKey` is always exportable.** Opaque keys can return `null` from `getEncoded()`.
11. **Overwriting old keys during rotation.** Can lose the ability to decrypt historical data.
12. **Falling back to weak providers when an approved provider fails.** Breaks security policy enforcement.

## 31. Case Study: Creating a DEK for Payment Data

A Java service needs to encrypt payment fields using AES-GCM. The team generates an AES-256 DEK using KeyGenerator and SecureRandom, scoping the key to a defined dataset. Each ciphertext stores nonce, tag, and key version so readers select the right key on decryption.

Initially, keys were stored in a software KeyStore with restricted filesystem permissions. As the system scaled across multiple instances, the team migrated to envelope encryption: KMS manages the KEK, DEKs are created via KMS APIs, and wrapped DEKs are stored alongside metadata. Applications retain plaintext DEKs only for the duration required.

During rotation, writers adopt the new DEK; readers continue decrypting historical data by key version. The team tests backup restore, migration, and dependencies before retiring old keys. This case illustrates that KeyGenerator only solves key creation; storage architecture and lifecycle govern overall security.

## 32. Implementation Checklist

- [ ] Use `KeyGenerator` for symmetric secret keys; use `KeyPairGenerator` for asymmetric key pairs.
- [ ] Select an approved algorithm and appropriate provider.
- [ ] Explicitly initialize key size/parameters per policy.
- [ ] Use SecureRandom or a provider-managed random source.
- [ ] Never self-seed with timestamps, counters, or fixed values.
- [ ] Test provider support on the production JDK and environment.
- [ ] Isolate keys by purpose, tenant, service, and environment.
- [ ] Never confuse key generation with nonce/IV generation or KDFs.
- [ ] Store keys in KeyStore/HSM/KMS per protection requirements.
- [ ] Handle opaque/non-exportable keys without attempting to force raw byte export.
- [ ] Attach key ID, version, owner, algorithm, purpose, and cryptoperiod.
- [ ] Implement rotation, dual-read/single-write, and retention for older keys.
- [ ] Test backup/restore, concurrency, and provider failure handling.
- [ ] Never log key material, seeds, or secret tokens.
- [ ] Maintain revoke/disable/retire/destroy procedures and verify dependencies.

## 33. Self-Check Questions

**1. What is KeyGenerator used for?**

It creates secret keys for symmetric or MAC algorithms based on the selected algorithm and provider.

**2. Does KeyGenerator create RSA key pairs?**

No. RSA/EC use `KeyPairGenerator`; KeyGenerator produces `SecretKey`.

**3. How does KeyGenerator differ from SecretKeyFactory?**

KeyGenerator creates new keys from randomness; SecretKeyFactory creates or converts keys from key specifications/material per provider.

**4. What does `init(256)` mean?**

It requests the generator to produce a 256-bit key if supported by the algorithm/provider.

**5. Why pass SecureRandom to KeyGenerator?**

To explicitly specify the randomness source used in key generation and satisfy application policy.

**6. What happens if init is not called?**

The provider may apply default parameters; behavior can vary across providers, so production should configure explicitly.

**7. Does KeyGenerator generate AES-GCM nonces?**

No. It generates the AES key; nonces are generated/managed separately when initializing Cipher.

**8. Why avoid using the same key for AES and HMAC?**

Purpose separation reduces key reuse, limits blast radius, and enables independent rotation.

**9. What is the common ChaCha20 key size?**

256 bits; nonce/counter are configured on Cipher via the corresponding API.

**10. What does `getEncoded()` returning null mean?**

The key may be opaque or non-exportable; the provider can still operate with the key via a handle.

**11. When should an HSM provider be used?**

When keys must be created and kept in hardware, enforcing non-exportability, auditing, or hardware access controls.

**12. Does KeyGenerator replace KMS?**

No. KMS manages key lifecycles, policies, and centralized operations; KeyGenerator only creates secret keys via a provider.

**13. Should keys be created by hashing a password?**

No. Use a dedicated KDF with a salt and suitable work factor when deriving from a password.

**14. Does a GCM nonce need to be secret?**

No, but it must be unique per key and stored alongside the ciphertext.

**15. Why store key version with ciphertext?**

So readers identify the right key after rotation and avoid decrypting with the wrong key.

**16. Can old keys be overwritten during rotation?**

Not if historical data still depends on the old key. Use new versions and retain old keys until dependencies end.

**17. How can providers differ?**

Algorithms, key sizes, parameters, key encodings, exportability, performance, persistence, and errors.

**18. Is KeyGenerator thread-safe?**

Do not assume every implementation is safe for concurrent multi-threaded use; create instances per operation or synchronize per provider.

**19. Can KeyGenerator be used to derive HKDF?**

No. HKDF is a KDF; use an API/library/provider supporting standard KDFs instead of KeyGenerator.

**20. Does KeyGenerator complete the key management lifecycle?**

No. After key creation, storage, access control, metadata, backup, rotation, revocation, and destruction are still required.

## 34. Conclusion

`KeyGenerator` is the JCA API for generating new secret keys for symmetric algorithms such as AES and HMAC. Applications select an algorithm/provider, initialize key size or parameters alongside a `SecureRandom` source, and obtain a `SecretKey` from `generateKey()`.

KeyGenerator addresses only the key creation step. A secure system must still distinguish key generation from key derivation and nonce generation, protect keys in KeyStore/HSM/KMS, restrict purposes, manage versions and rotation, test providers, protect backups, and verify dependencies before retiring or destroying keys. When non-exportable keys or centralized governance are required, let the HSM/KMS generate and retain keys within the appropriate boundary rather than bringing raw key material into the JVM.
