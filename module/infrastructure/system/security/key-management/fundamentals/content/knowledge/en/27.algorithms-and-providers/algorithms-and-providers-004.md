# Transformation

In the **Algorithm and Provider** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains transformations in the Java Cryptography Architecture (JCA/JCE). A transformation describes the algorithm and how it is configured when an application uses Cipher to encrypt, decrypt, or wrap keys. Choosing the right transformation explicitly specifies the algorithm, mode, and padding; omitting parts or choosing poorly can leave the application dependent on provider defaults, leak data structure, or fail to guarantee integrity.

## 1. What Is a Transformation?

In JCA, a **transformation** is a string specifying how a Cipher object performs a cryptographic transformation. For many block cipher algorithms, a transformation has the form:

~~~text
algorithm/mode/padding
~~~

The three components mean:

- **Algorithm:** the cryptographic algorithm, e.g., AES or RSA.
- **Mode:** the algorithm's mode of operation, e.g., GCM, CBC, or CTR.
- **Padding:** how input data not aligned to block size is handled, or an asymmetric-specific padding scheme.

Example:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

This string instructs Cipher to use AES, GCM mode, and no block padding. GCM is an authenticated encryption mode providing both confidentiality and tamper detection. NoPadding is appropriate because GCM handles arbitrary-length data.

A transformation is an algorithm configuration for Cipher; it is not a key, not a certificate, and not a standalone algorithm. Keys, IVs/nonces, tag lengths, and other parameters must still be supplied properly when initializing Cipher.

## 2. Transformations in JCA/JCE

An application obtains a Cipher object via getInstance. JCA looks up a provider whose Cipher service supports the requested transformation and returns an engine object to the application.

~~~mermaid
flowchart TD
    A[Java Application] --> B[Cipher.getInstance]
    C[Transformation string] --> B
    B --> D[Provider lookup]
    D --> E[Provider supporting Cipher]
    E --> F[Cipher SPI implementation]
    G[Key and AlgorithmParameterSpec] --> H[Cipher.init]
    F --> H
    H --> I[update / doFinal]
    I --> J[Ciphertext or Plaintext]
~~~

Typical steps:

1. Select a complete transformation per security requirements.
2. Call Cipher.getInstance with the transformation.
3. Verify the selected provider if the environment requires a specific provider.
4. Prepare appropriate keys and parameters, such as GCMParameterSpec or IvParameterSpec.
5. Call init with ENCRYPT_MODE, DECRYPT_MODE, WRAP_MODE, or UNWRAP_MODE.
6. Supply data via update and finish via doFinal.
7. Persist metadata needed for future decryption; never store key material alongside ciphertext.

Cipher is a stateful object and should not be used concurrently by multiple threads. Create or initialize separate instances per operation according to application design.

## 3. Algorithm, Mode, and Padding

The three parts of a transformation address three distinct questions.

| Component | Question | Examples |
|---|---|---|
| Algorithm | Which algorithm family is used? | AES, RSA |
| Mode | How is the block cipher operated? | GCM, CBC, CTR |
| Padding | How is data handled when length mismatches or a scheme requires padding? | NoPadding, PKCS5Padding, OAEP |

Not every algorithm uses all three components identically. AES generally requires mode and padding in its transformation. RSA is not a symmetric block cipher, so RSA transformation strings often include an ECB segment by JCA/provider convention; ECB here does not mean RSA runs in ECB mode like AES.

Some algorithms such as ChaCha20-Poly1305 may be advertised by providers using transformation names that do not follow the three-part pattern. Use the exact standard name supported by your JDK/provider and do not assume every algorithm must carry mode/padding.

## 4. Why Specify the Full Transformation?

Calling Cipher with only an algorithm name, for example:

~~~java
Cipher cipher = Cipher.getInstance("AES");
~~~

allows the provider to pick a default mode and padding. Default choices can vary across providers or versions, making behavior ambiguous and hard to control across multi-environment deployments.

For AES, an incomplete transformation may result in an unsuitable configuration, such as ECB. ECB encrypts each block independently; identical plaintext blocks yield identical ciphertext blocks under the same key, revealing data patterns. Never use ECB for general application data.

Always write the full transformation explicitly:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

Full specification makes mode/padding clear to readers, avoids relying on defaults, and simplifies code review, testing, and policy enforcement. Even so, a full transformation alone is not enough: the application must still supply proper nonces/IVs, manage keys properly, and handle authentication errors safely.

## 5. Common Modes

The mode defines how a block cipher processes data longer than one block. Each mode has specific requirements for IV/nonce, integrity, and usage.

| Mode | Characteristics | Security notes |
|---|---|---|
| ECB | Each block encrypted independently | Leaks repeating patterns; avoid for general data |
| CBC | Current block depends on previous block and IV | Needs random/unpredictable IV; provides no built-in authentication |
| CTR | Generates keystream from counter and XORs with plaintext | Never reuse nonce/counter under the same key; no built-in authentication |
| GCM | AEAD mode combining encryption and authentication tag | Nonce must be unique under the same key; verify tag before using plaintext |
| CCM | AEAD mode using counter and CBC-MAC | Requires nonce and tag length within standard/provider limits |

For new designs, prefer authenticated encryption like AES-GCM when appropriate for the environment and provider. If an unauthenticated mode like CBC or CTR is mandated for compatibility, add a MAC following a vetted design—typically Encrypt-then-MAC—and verify the MAC before decrypting data.

## 6. Padding and Data Length Handling

Padding appends data so the input meets the requirements of an algorithm or scheme.

| Padding | Meaning | Notes |
|---|---|---|
| NoPadding | Adds no block padding | Used with modes handling arbitrary lengths like GCM/CTR or pre-aligned inputs |
| PKCS5Padding | Padding following PKCS rules named this way by JCA | Common with AES/CBC; for AES's 16-byte block size, behavior matches PKCS#7 rules |
| OAEP | Padding scheme for RSA encryption | Preferred for new RSA encryption instead of PKCS#1 v1.5 when policy permits |
| PKCS1Padding | RSA PKCS#1 v1.5 scheme | Retain only when legacy compatibility is mandatory and risks are assessed |

NoPadding does not inherently make data more or less secure; its meaning depends on the mode. GCM needs no block padding. CBC with NoPadding requires plaintext length to be a multiple of block size, otherwise the operation fails.

PKCS5Padding is a common Java transformation name. AES has a 128-bit block size, so applied padding follows the generalized rule commonly called PKCS#7. Do not confuse padding names with encryption algorithms or data authentication mechanisms.

## 7. Algorithm Parameters: IV, Nonce, Tag, and Parameter Specs

A transformation specifies how an algorithm operates. Many modes also require per-encryption parameters:

- **IV (Initialization Vector):** initialization value used by modes such as CBC.
- **Nonce:** single-use value required by modes such as GCM or CTR.
- **Authentication tag:** authentication data used to detect ciphertext/AAD tampering in AEAD.
- **AAD (Additional Authenticated Data):** metadata that is authenticated but not encrypted.
- **Parameter spec:** Java object describing parameters, e.g., GCMParameterSpec, IvParameterSpec, or OAEPParameterSpec.

These parameters generally do not need to be secret, but must be stored or transmitted alongside ciphertext for decryption. They must be generated, validated, and managed per the algorithm's rules.

| Transformation | Typical parameter spec | What must be guaranteed |
|---|---|---|
| AES/GCM/NoPadding | GCMParameterSpec | Unique nonce under the same key and proper tag length |
| AES/CBC/PKCS5Padding | IvParameterSpec | Random and unpredictable IV |
| AES/CTR/NoPadding | IvParameterSpec | Non-repeating counter/nonce under the same key |
| RSA/ECB/OAEPWithSHA-256AndMGF1Padding | OAEPParameterSpec | Consistent hash, MGF1 digest, and PSource between both parties |

Never reuse an IV/nonce when the mode requires a fresh value per encryption. Especially with GCM, reusing a nonce under the same key can break both confidentiality and authentication with severe consequences.

## 8. Example: AES-GCM Encryption and Decryption

AES-GCM is a popular choice for encrypting new data because it provides authenticated encryption. The following example uses a 96-bit nonce and a 128-bit tag. The application must ensure nonces never collide under the same key; high-volume systems need an explicit nonce uniqueness strategy rather than relying on random generation without evaluating scale.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcm {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public static final class Encrypted {
        public final byte[] nonce;
        public final byte[] ciphertextAndTag;

        public Encrypted(byte[] nonce, byte[] ciphertextAndTag) {
            this.nonce = nonce;
            this.ciphertextAndTag = ciphertextAndTag;
        }
    }

    public static Encrypted encrypt(
            byte[] plaintext,
            byte[] aad,
            SecretKey key,
            SecureRandom random) throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        if (aad != null) {
            cipher.updateAAD(aad);
        }

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Encrypted(nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(
            Encrypted encrypted,
            byte[] aad,
            SecretKey key) throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, encrypted.nonce));
        if (aad != null) {
            cipher.updateAAD(aad);
        }

        // doFinal verifies the authentication tag before returning plaintext.
        return cipher.doFinal(encrypted.ciphertextAndTag);
    }
}
~~~

GCM output ciphertext in Java typically appends the authentication tag at the end. The application must persist the nonce with ciphertextAndTag. The nonce is not secret; do not discard it because the recipient needs the exact same nonce to decrypt.

AAD can be a tenant ID, record ID, schema version, or other metadata needing authentication. The decrypting side must supply the exact same AAD. If the tag is invalid, doFinal throws an authentication error, typically AEADBadTagException. The application must reject the data and never process unverified plaintext.

The example uses SecureRandom to generate random nonces. Systems encrypting massive volumes under one key must design and monitor uniqueness within GCM bounds, such as using partitioned counters or a standardized nonce strategy. Never reuse a nonce under the same key even for different plaintexts.

## 9. Example: AES-CBC in Compatibility Systems

AES/CBC/PKCS5Padding may still appear in legacy systems:

~~~java
Cipher cipher = Cipher.getInstance("AES/CBC/PKCS5Padding");
cipher.init(Cipher.ENCRYPT_MODE, aesKey, new IvParameterSpec(iv));
byte[] ciphertext = cipher.doFinal(plaintext);
~~~

The IV must match AES's block size and be generated randomly from a secure source for each encryption. The IV can be stored alongside ciphertext but must never be reused with the same key.

CBC does not provide an authentication tag. With CBC alone, an attacker can modify ciphertext and trigger unintended decryption behavior. Compatible designs must add a MAC using a separate key and apply Encrypt-then-MAC: verify the MAC before decrypting. Whenever the protocol can be changed, migrate to an AEAD such as GCM rather than designing custom authentication.

Never expose detailed padding errors to interfaces or channels that could be abused as a padding oracle. Decryption errors must be handled uniformly without leaking internal state distinctions.

## 10. Example: RSA-OAEP and Explicit Parameters

RSA-OAEP is typically used to encrypt small amounts of data, such as a symmetric key (key wrapping or key transport). Do not use RSA to directly encrypt large files; use hybrid encryption: AES-GCM encrypts data, and RSA-OAEP protects the DEK.

Common transformation name:

~~~java
Cipher cipher = Cipher.getInstance(
        "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
~~~

For RSA, the ECB part in the transformation name is a JCA/provider naming convention and does not mean RSA uses ECB mode like AES. To avoid default differences across providers for the MGF1 digest, pass an explicit OAEPParameterSpec:

~~~java
import java.security.GeneralSecurityException;
import java.security.PublicKey;
import java.security.spec.MGF1ParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class RsaOaep {
    public static byte[] encryptKey(
            byte[] keyMaterial, PublicKey publicKey)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance(
                "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        OAEPParameterSpec parameters = new OAEPParameterSpec(
                "SHA-256",
                "MGF1",
                MGF1ParameterSpec.SHA256,
                PSource.PSpecified.DEFAULT);
        cipher.init(Cipher.ENCRYPT_MODE, publicKey, parameters);
        return cipher.doFinal(keyMaterial);
    }
}
~~~

The decrypting side must use identical OAEP parameters and the matching private key. Confirm the provider supports the exact combination of transformation and parameters; do not rely on default MGF1 digests. RSA-OAEP data size is bounded by modulus, hash, and padding, so this example should only be used for small key material.

## 11. WRAP_MODE and UNWRAP_MODE

Cipher also supports key wrapping and unwrapping modes:

- **WRAP_MODE:** uses a key wrapping key to protect another key.
- **UNWRAP_MODE:** unwraps a wrapped key and reconstructs the Key object.

~~~java
Cipher wrapper = Cipher.getInstance("AESWrap");
wrapper.init(Cipher.WRAP_MODE, wrappingKey);
byte[] wrappedKey = wrapper.wrap(dataEncryptionKey);
~~~

Transformation names and AESWrap support depend on the provider. Choose key wrapping mechanisms per standards and policy; do not treat arbitrary normal Cipher encryption as a safe wrapping mechanism for all key types.

In envelope encryption architectures, the DEK encrypts data while the KEK protects the DEK. Applications can use KMS/HSM to wrap/unwrap DEKs, store wrapped DEKs alongside ciphertext, and keep KEKs within the protection boundary. Cipher transformations do not replace KEK management procedures, access permissions, rotation, or backup.

## 12. Providers and Transformation Support

Not every provider supports every transformation. Actual support depends on:

- JDK and runtime version.
- Installed providers and priority order.
- Specific algorithm, mode, padding, and parameters.
- Runtime security policy.
- HSM/token hardware and firmware if the provider delegates operations to hardware.

Verify the selected provider:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
System.out.println(cipher.getAlgorithm());
System.out.println(cipher.getProvider().getName());
~~~

You can specify a provider when explicitly required:

~~~java
Cipher cipher = Cipher.getInstance(
        "AES/GCM/NoPadding", "SunJCE");
~~~

Provider names in examples depend on the JDK. Specifying a provider makes behavior more deterministic but adds deployment coupling; verify the provider exists on all target environments. Never add an unverified provider solely to make a transformation resolve.

## 13. Selecting Transformations by Scenario

| Scenario | Common choice | What to verify |
|---|---|---|
| New application data encryption | AES/GCM/NoPadding | Nonce uniqueness, tag, AAD, and key lifecycle |
| Legacy system using CBC | AES/CBC/PKCS5Padding | Random IV, Encrypt-then-MAC, and migration plan |
| Encrypting DEK with public key | RSA/ECB/OAEPWithSHA-256AndMGF1Padding | Explicit OAEP parameters, key size, and small input size |
| Wrapping AES keys | AESWrap or wrapping mechanism provided by KMS/HSM | Wrapping standard, supported key types, and unwrap permissions |
| AEAD stream cipher | ChaCha20-Poly1305 if supported by provider | Nonce uniqueness and tag verification |

These are guiding examples, not a list of transformations guaranteed on every JDK. Always check provider documentation, algorithm policies, and compatibility between encryptors and decryptors.

## 14. Storing Metadata for Future Decryption

To decrypt stored data, the system must know the transformation and parameters used. Metadata typically includes:

- Transformation name and ciphertext format version.
- Key ID or key version, never key material.
- IV/nonce.
- Authentication tag if the format does not bundle the tag with ciphertext.
- AAD or instructions to reconstruct AAD.
- Ciphertext and encoding details.
- KDF/salt details if the key is derived from a password.

Metadata must be authenticated or bound into AAD to prevent attackers from altering the algorithm, key ID, version, or object context. Never let untrusted data pick a weak transformation or unapproved provider. Maintain a transformation allowlist and explicit versioning.

Never store private/secret keys alongside ciphertext merely for convenience. Keys must reside in a KeyStore, KMS, HSM, or corresponding protection mechanism; data records only store identifiers and necessary public parameters.

## 15. Transformation Rotation and Migration

When migrating from an old transformation to a new one, ensure old data remains decryptable during the transition.

A migration process may include:

1. Inventory existing data, transformations, providers, key IDs, and versions.
2. Document the reason for change: weak mode, outdated padding, obsolete provider, or new policy.
3. Define the new format including transformation, nonce/IV, tag, AAD, and key version.
4. Generate or select new key versions per key management procedures.
5. Re-encrypt data using the new transformation, or rewrap DEKs if only replacing the KEK.
6. Verify decryption, tag authentication, and integrity on sample data.
7. Deploy readers supporting both old and new formats during the transition period.
8. Monitor conversion progress and handle backups.
9. Retire support for the old transformation once no dependent data remains and policy permits.

Never delete old keys before data, backups, and replicas are migrated or past retention. If the old algorithm is compromised, assess the incident and restrict ongoing use; a normal migration schedule may not be fast enough.

## 16. Common Errors

| Error | Common cause | Handling |
|---|---|---|
| NoSuchAlgorithmException | Provider lacks transformation or algorithm | Check name, JDK, provider, and policy |
| NoSuchPaddingException | Requested padding unsupported by provider | Select appropriate padding and check compatibility |
| InvalidKeyException | Wrong key type/length or rejected by provider | Check key algorithm, key size, and key origin |
| InvalidAlgorithmParameterException | Invalid IV, nonce, tag length, or OAEP parameters | Check parameter spec and algorithm bounds |
| GCM authentication failure | Mismatched ciphertext, tag, nonce, key, or AAD | Reject data; inspect metadata and ciphertext origin |
| BadPaddingException | Wrong key, corrupted data, or invalid padding | Do not leak error details to untrusted parties; check encryption flow |
| Results differ across environments | Different providers/default parameters | Specify transformation and parameters explicitly; test real providers |
| TLS/application incompatibility | Client/server using different algorithms or formats | Align policy, transformation, and data versions |

Never catch an error and automatically retry ECB, weak padding, or an unapproved provider. Such fallback can turn a configuration error into a cryptographic vulnerability. When a transformation is unavailable, sensitive operations should fail safely and trigger alerts.

## 17. Security Principles When Using Transformations

- Specify complete transformations; avoid relying on default modes/paddings.
- Never use ECB for general application data.
- Prefer AEAD such as AES-GCM when appropriate.
- Never reuse a GCM nonce or counter in a way that violates per-key uniqueness.
- Use sufficiently strong tags and verify tags before using plaintext.
- If using CBC/CTR, add separate authentication following a reviewed design.
- For new RSA encryption, prefer OAEP and pass explicit parameters.
- Do not encrypt large data directly with RSA; use hybrid encryption.
- Store transformation, key ID/version, IV/nonce, and required metadata alongside ciphertext.
- Authenticate metadata or bind context data into AAD.
- Use trusted providers and verify support on the exact runtime.
- Never log keys, passwords, plaintext, or secret data.
- Maintain a migration plan when algorithms, modes, or policies change.

## 18. Transformation Review Checklist

- [ ] Transformation explicitly names algorithm, mode, and padding where required by the algorithm.
- [ ] Transformation is supported by target providers and JDK.
- [ ] ECB is not used for general data.
- [ ] AEAD is preferred when both confidentiality and integrity are needed.
- [ ] Nonce/IV are generated and managed per mode requirements.
- [ ] GCM tag is verified before using plaintext.
- [ ] AAD is reconstructed consistently and protected against tampering.
- [ ] CBC/CTR uses a separate MAC if still required.
- [ ] RSA-OAEP specifies explicit hash/MGF1 parameters and handles small data only.
- [ ] Key ID, version, and transformation are stored in authenticated metadata.
- [ ] No automatic fallback to weak algorithms or modes exists.
- [ ] Rotation, migration, backups, and legacy data retention are accounted for.

A transformation specifies how Cipher executes an algorithm via its algorithm, mode, and padding. Choosing an explicit transformation makes cryptographic behavior reviewable and consistent across providers, though applications must still properly manage IVs/nonces, tags, AAD, keys, and metadata. For new data, prefer AEAD; for legacy systems, establish controlled migration plans and preserve recovery capabilities until all dependent data is handled.
