# Algorithm Parameters

In the Java Cryptography Architecture (JCA), **algorithm parameters** are supplementary configuration values required by a cryptographic algorithm to perform an operation correctly. They specify how an algorithm operates alongside a key, such as an IV or nonce for encryption, a salt and iteration count for password-based key derivation, an elliptic curve for key generation, or a hash and MGF for RSA-OAEP.

Parameters are usually not secret keys. However, certain parameters must be generated properly, bound to the right key, and persisted alongside cryptographic data so decryption or verification can occur later. For instance, AES-GCM requires a unique nonce per key; RSA-PSS requires both sides to agree on hash, MGF, salt length, and trailer field configurations.

JCA provides three key abstractions: **AlgorithmParameterSpec**, **AlgorithmParameters**, and **AlgorithmParameterGenerator**. Understanding their differences helps applications configure algorithms explicitly, stay compatible across providers, and avoid severe errors like nonce reuse or mismatched padding parameters.

## 1. What Are Algorithm Parameters?

A cryptographic operation typically needs more information than just an algorithm name and a key. In general terms:

- **Algorithm:** specifies the cryptographic mechanism, e.g., AES/GCM, RSA-OAEP, or RSASSA-PSS.
- **Key:** secret material or key pair used in the operation.
- **Parameters:** supplementary configuration required by the algorithm, such as IV, nonce, salt, curve, or padding parameters.
- **Input data:** plaintext, ciphertext, message to sign, or data to verify.

For example, AES-GCM uses an AES key and a nonce to encrypt while producing an authentication tag. Upon decryption, the recipient needs the exact key, exact nonce, exact tag, and exact Additional Authenticated Data (AAD) if present.

Parameters can be published alongside ciphertext. IVs, nonces, and salts usually do not need secrecy; they must be stored or transmitted accurately so the recipient can reconstruct the operation. Being public does not mean they can be arbitrarily reused or altered.

## 2. Three Parameter APIs in JCA

JCA splits describing, encoding/representing, and generating parameters into three APIs.

| API | Role | Typical usage |
|---|---|---|
| **AlgorithmParameterSpec** | Typed Java object holding parameters passed into engine APIs | GCMParameterSpec, IvParameterSpec, OAEPParameterSpec |
| **AlgorithmParameters** | Representation of a parameter set encoded or interpreted by a provider | Retrieving parameters from Cipher, serializing, and restoring |
| **AlgorithmParameterGenerator** | Generates a parameter set for algorithms requiring custom-generated parameters | Generating domain parameters for DH or DSA in compatible systems |

These three APIs are not interchangeable.

- AlgorithmParameterSpec is how an application describes parameters using a concrete Java class.
- AlgorithmParameters is an object managed by JCA/provider that can convert parameters into an encoded byte form for storage or exchange.
- AlgorithmParameterGenerator creates new parameters. It does not generate cryptographic keys.

In many scenarios, an application simply creates an AlgorithmParameterSpec and passes it to Cipher, Signature, or KeyPairGenerator. Not every algorithm needs AlgorithmParameters or AlgorithmParameterGenerator.

## 3. AlgorithmParameterSpec and Common Classes

**java.security.spec.AlgorithmParameterSpec** is a marker interface for objects describing algorithm parameters. Concrete classes typically reside in java.security.spec or javax.crypto.spec.

| Parameter class | Information described | Common algorithms / APIs |
|---|---|---|
| **IvParameterSpec** | Initialization Vector (IV) | AES-CBC and modes requiring an IV |
| **GCMParameterSpec** | Authentication tag length and IV/nonce | AES-GCM |
| **PBEParameterSpec** | Salt, iteration count, and optional nested parameters | Password-Based Encryption algorithms |
| **OAEPParameterSpec** | Hash, MGF, MGF parameters, and OAEP data source | RSA-OAEP |
| **PSSParameterSpec** | Hash, MGF, salt length, and trailer field | RSASSA-PSS |
| **MGF1ParameterSpec** | Hash used inside MGF1 | OAEP and PSS |
| **ECGenParameterSpec** | Name of elliptic curve parameter set | KeyPairGenerator for EC |
| **DHParameterSpec** | Diffie-Hellman domain parameters | KeyPairGenerator and KeyAgreement for DH |
| **ChaCha20ParameterSpec** | Nonce and block counter | ChaCha20 |

Exact class names and support depend on JDK version and provider. Verify the actual algorithm against deployed APIs and providers.

### 3.1. IV and Nonce

An IV is an initialization value used by certain encryption modes. A nonce is a value designed to be used only once within a defined context. In practice, terminology may vary by algorithm, but security requirements must obey the mode's specification.

For AES-CBC, the IV typically matches AES's block size, i.e., 16 bytes. The IV must be generated randomly and transmitted alongside ciphertext. CBC does not provide built-in data authentication; if CBC is used, the protocol must combine a secure authentication mechanism, such as properly designed Encrypt-then-MAC. For new applications, prefer AEAD when both encryption and authentication are needed.

For AES-GCM, a 96-bit (12-byte) nonce is common and recommended across many implementations. The nonce must be unique for a given key. Reusing a nonce with the same key can leak plaintext information and break GCM's authentication guarantees. Random nonce generation alone does not automatically guarantee absolute uniqueness; high-volume systems need a controllable, auditable nonce management strategy.

### 3.2. Salt and Iteration Count

A salt is a random or unique value added to password-based key derivation. Salts do not need secrecy and are typically stored alongside the derived output. Their purpose is to prevent the same password from yielding the same derived key across independent uses, while thwarting precomputed hash table reuse.

Iteration count controls the computational cost of certain KDFs. Too low a value weakens resistance against password guessing; too high a value increases CPU load and invites denial-of-service if input bounds are missing. Choose parameters per current recommendations and benchmark on deployment hardware.

Do not confuse salt with nonce. Salt is used in key derivation; nonce/IV is used in encryption or authentication operations. Both may be public, yet they carry different requirements.

## 4. GCMParameterSpec and AES-GCM

**GCMParameterSpec** specifies the authentication tag length and IV for Galois/Counter Mode. The tag length parameter is passed in bits, not bytes. For example, 128 corresponds to a 16-byte tag.

AES-GCM encryption example:

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmEncryption {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_LENGTH_BITS = 128;

    private AesGcmEncryption() {
    }

    public static byte[] encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] aad,
            byte[] nonce) throws GeneralSecurityException {

        if (nonce == null || nonce.length != NONCE_LENGTH) {
            throw new IllegalArgumentException("Nonce must be 12 bytes");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        GCMParameterSpec parameters =
            new GCMParameterSpec(TAG_LENGTH_BITS, nonce);

        cipher.init(Cipher.ENCRYPT_MODE, key, parameters);
        cipher.updateAAD(aad);

        // JCA returns ciphertext with the authentication tag appended at the end.
        return cipher.doFinal(plaintext);
    }

    public static byte[] newNonce() {
        byte[] nonce = new byte[NONCE_LENGTH];
        new SecureRandom().nextBytes(nonce);
        return nonce;
    }
}
~~~

The encrypt method accepts the nonce from the caller to make uniqueness responsibility explicit. The newNonce method illustrates generating a 12-byte random nonce; the application must guarantee it never reuses a nonce with the same key. High-throughput systems should design a per-key, deployment-scoped nonce allocator to avoid collisions across multiple instances.

AAD is additional data that is authenticated but not encrypted. AAD can carry metadata such as record identifier, tenant, format version, or key ID. The decryptor must provide the exact same AAD. If the tag is invalid or AAD differs, doFinal fails, typically throwing AEADBadTagException.

Decryption example:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmDecryption {
    private AesGcmDecryption() {
    }

    public static byte[] decrypt(
            SecretKey key,
            byte[] ciphertextAndTag,
            byte[] aad,
            byte[] nonce) throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        GCMParameterSpec parameters = new GCMParameterSpec(128, nonce);

        cipher.init(Cipher.DECRYPT_MODE, key, parameters);
        cipher.updateAAD(aad);

        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

Use plaintext only after doFinal completes successfully. With AEAD, unauthenticated decrypted data must never be passed to business logic. Never process partial plaintext before tag verification succeeds.

## 5. IvParameterSpec and CBC Mode

**IvParameterSpec** holds the bytes of an IV. The following example shows AES-CBC initialization:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public final class AesCbcEncryption {
    private AesCbcEncryption() {
    }

    public static byte[] encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] iv) throws GeneralSecurityException {

        if (iv == null || iv.length != 16) {
            throw new IllegalArgumentException("AES-CBC requires a 16-byte IV");
        }

        Cipher cipher = Cipher.getInstance("AES/CBC/PKCS5Padding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new IvParameterSpec(iv)
        );

        return cipher.doFinal(plaintext);
    }
}
~~~

This snippet illustrates IV configuration, not a complete storage design. The IV must be freshly generated and transmitted with ciphertext. CBC does not authenticate ciphertext; a properly designed MAC is required and must be verified before using plaintext. New systems should not rely on CBC alone without authentication. AES-GCM is generally preferable when authenticated encryption is needed.

## 6. OAEPParameterSpec for RSA-OAEP

RSA-OAEP is a padded asymmetric encryption scheme designed to protect small data, typically a session key or data encryption key. **OAEPParameterSpec** allows explicitly specifying:

- Hash function used in OAEP.
- Mask Generation Function (MGF), typically MGF1.
- Hash function used inside MGF1.
- PSource, typically PSpecified.DEFAULT.

Example configuring RSA-OAEP with SHA-256 and MGF1-SHA-256:

~~~java
import java.security.GeneralSecurityException;
import java.security.PublicKey;
import java.security.spec.MGF1ParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class RsaOaepEncryption {
    private RsaOaepEncryption() {
    }

    public static byte[] encrypt(
            PublicKey publicKey,
            byte[] keyMaterial) throws GeneralSecurityException {

        OAEPParameterSpec parameters = new OAEPParameterSpec(
            "SHA-256",
            "MGF1",
            MGF1ParameterSpec.SHA256,
            PSource.PSpecified.DEFAULT
        );

        Cipher cipher = Cipher.getInstance(
            "RSA/ECB/OAEPWithSHA-256AndMGF1Padding"
        );

        cipher.init(Cipher.ENCRYPT_MODE, publicKey, parameters);
        return cipher.doFinal(keyMaterial);
    }
}
~~~

All OAEP parameters must match between encryptor and decryptor. Some providers or default configurations may use a different MGF1 hash than the main OAEP hash. Therefore, relying on transformation name alone may not guarantee both sides share the same configuration; passing an explicit OAEPParameterSpec avoids relying on defaults.

RSA-OAEP limits plaintext size based on modulus and hash length. Never use it to directly encrypt large data. In envelope encryption, generate a symmetric data key, encrypt data with AEAD, then use RSA-OAEP or an approved key-wrapping mechanism to protect the data key.

## 7. PSSParameterSpec for RSA-PSS Signatures

RSA-PSS is a parameterized digital signature scheme. **PSSParameterSpec** describes hash, MGF, MGF parameters, salt length, and trailer field. These parameters must match between signer and verifier.

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RsaPssSigner {
    private RsaPssSigner() {
    }

    public static byte[] sign(
            PrivateKey privateKey,
            byte[] message) throws GeneralSecurityException {

        PSSParameterSpec parameters = new PSSParameterSpec(
            "SHA-256",
            "MGF1",
            MGF1ParameterSpec.SHA256,
            32,
            1
        );

        Signature signature = Signature.getInstance("RSASSA-PSS");
        signature.setParameter(parameters);
        signature.initSign(privateKey);
        signature.update(message);

        return signature.sign();
    }
}
~~~

In the example, the primary hash is SHA-256, MGF is MGF1 with SHA-256, salt length is 32 bytes, and trailer field is 1. The provider must support this parameter set. The verifier must configure the exact same parameter set before calling verify. Do not rely on provider defaults when a protocol requires explicit interoperability.

## 8. ECGenParameterSpec and Curve Parameters

**ECGenParameterSpec** identifies an elliptic curve parameter set by a standard or provider-supported name. It is typically passed to **KeyPairGenerator** when generating EC keys.

~~~java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;

public final class EcParametersExample {
    private EcParametersExample() {
    }

    public static KeyPair generate() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");

        ECGenParameterSpec parameters =
            new ECGenParameterSpec("secp256r1");

        generator.initialize(parameters, new SecureRandom());
        return generator.generateKeyPair();
    }
}
~~~

Curve parameters are public data but must be chosen per policy and protocol. Communicating parties must use compatible parameter sets. Never invent custom curves or accept peer-sent parameters without authenticating and validating them.

## 9. PBEParameterSpec, Salt, and KDFs

**PBEParameterSpec** holds salt and iteration count for Password-Based Encryption algorithms. Some algorithms also require nested parameters passed via the constructor accepting an additional AlgorithmParameterSpec argument.

Distinguish PBE cipher parameters from PBKDF2 key generation parameters:

- When using **SecretKeyFactory** with PBKDF2, **PBEKeySpec** holds password, salt, iteration count, and derived key length.
- When a password-based encryption algorithm requires parameters during Cipher initialization, **PBEParameterSpec** can supply salt and iteration count.
- Salt and iteration count are not secret keys. They are normally stored alongside ciphertext or metadata so the decryptor can re-derive the key under identical rules.

Example creating PBEParameterSpec:

~~~java
import java.security.SecureRandom;
import javax.crypto.spec.PBEParameterSpec;

byte[] salt = new byte[16];
new SecureRandom().nextBytes(salt);
int iterationCount = 210_000;

PBEParameterSpec parameters =
    new PBEParameterSpec(salt, iterationCount);
~~~

The iteration count in the example illustrates passing parameters only, not a universal recommendation across all KDFs or environments. Select iteration counts based on algorithm, current guidance, and hardware performance. For password hashing, use a dedicated password hashing/KDF function with calibrated parameters; never substitute a single fast hash round.

## 10. AlgorithmParameters: Representing and Restoring Parameters

**java.security.AlgorithmParameters** represents parameters already interpreted by a provider. It supports initialization from an AlgorithmParameterSpec or encoded bytes, and extracting a typed spec back out.

Key methods:

| Method | Role |
|---|---|
| **getInstance(algorithm)** | Obtain an AlgorithmParameters instance for an algorithm |
| **init(spec)** | Initialize from an AlgorithmParameterSpec |
| **init(encoded)** | Initialize from encoded parameter form |
| **getParameterSpec(type)** | Retrieve parameters as the requested spec class |
| **getEncoded()** | Obtain default byte representation |
| **getEncoded(format)** | Obtain representation in a supported format |
| **getAlgorithm()** | Parameter algorithm name |
| **getProvider()** | Provider supplying the implementation |

You can retrieve the parameters used by Cipher via **getParameters()**. For instance, after initializing Cipher for a parameterized mode, the application can store the parameter encoding alongside ciphertext for decryption.

~~~java
import java.security.AlgorithmParameters;
import java.security.GeneralSecurityException;
import javax.crypto.spec.GCMParameterSpec;

public final class ParameterEncoding {
    private ParameterEncoding() {
    }

    public static GCMParameterSpec restoreGcmParameters(
            AlgorithmParameters original) throws GeneralSecurityException {

        byte[] encoded = original.getEncoded();

        AlgorithmParameters restored = AlgorithmParameters.getInstance(
            original.getAlgorithm(),
            original.getProvider()
        );

        restored.init(encoded);
        return restored.getParameterSpec(GCMParameterSpec.class);
    }
}
~~~

The example assumes the provider returns AlgorithmParameters matching GCM and supports that encoding/decoding. Byte formats and parameter algorithm names depend on the provider; for cross-platform exchange, choose a standard format supported by all sides and run interoperability tests. Never assume every provider uses the exact same encoding.

Parameters such as nonce or IV are typically stored alongside ciphertext. Also persist necessary metadata like algorithm, format version, key ID, and tag length. Metadata influencing decryption must be authenticated via AAD or an equivalent integrity mechanism.

## 11. AlgorithmParameterGenerator: Generating Custom Parameters

Some algorithms require domain parameters to be generated or chosen before key generation. **AlgorithmParameterGenerator** is the engine class for creating **AlgorithmParameters** in such cases.

Example illustrating Diffie-Hellman parameter generation:

~~~java
import java.security.AlgorithmParameterGenerator;
import java.security.AlgorithmParameters;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.spec.DHParameterSpec;

public final class DhParameterExample {
    private DhParameterExample() {
    }

    public static DHParameterSpec generate() throws GeneralSecurityException {
        AlgorithmParameterGenerator generator =
            AlgorithmParameterGenerator.getInstance("DH");

        generator.init(2048, new SecureRandom());

        AlgorithmParameters parameters = generator.generateParameters();
        return parameters.getParameterSpec(DHParameterSpec.class);
    }
}
~~~

This snippet generates DH parameters rather than a key pair. Afterward, DHParameterSpec can be passed to KeyPairGenerator to generate corresponding key pairs. Generating fresh DH parameters can be slow; in many modern protocols, use approved and supported standardized groups rather than generating parameters per session.

Distinguish three steps:

1. **AlgorithmParameterGenerator** creates domain parameters if needed by the algorithm.
2. **KeyPairGenerator** uses those parameters to generate a key pair.
3. **KeyAgreement** uses one party's private key and the other party's public key to derive a shared secret.

## 12. Storing and Transmitting Parameters Safely

Parameters are typically persisted alongside encrypted data or signatures so the recipient can reconstruct the exact operation. A storage format may contain:

- Algorithm name and transformation.
- Data format version.
- Key ID or key version.
- IV/nonce or necessary public parameters.
- Ciphertext with authentication tag.
- Metadata requiring authentication via AAD.

Never store secret keys alongside parameters in a way that allows someone to obtain both without access control. IVs, nonces, and salts can usually be public, but must remain properly bound to the ciphertext and exact key version.

For AES-GCM encrypted data, storing the nonce adjacent to ciphertext is standard. The recipient needs the key ID to fetch the right key, the nonce to initialize GCM, and AAD to authenticate metadata. If an important metadata field can be altered without authentication, the application might decrypt with the wrong key or fall victim to context-substitution attacks.

For RSA-OAEP and RSA-PSS, parameters must be standardized in the protocol. Do not write only a generic algorithm name like RSA and let each provider pick differing default paddings or hashes.

## 13. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Confusing AlgorithmParameterSpec with AlgorithmParameters | Wrong types passed or difficulty storing/restoring parameters | Use Spec to configure APIs; Parameters to represent/encode parameters |
| Reusing GCM nonces under the same key | Can leak plaintext and break authentication | Maintain unique nonces per key |
| Treating IV/nonce as secret | Complex exchange logic without security gain | Expose when needed; focus on valid format and no reuse |
| Using CBC without a MAC | Ciphertext can be altered without reliable detection | Prefer AEAD or use properly designed authentication constructs |
| Specifying tag length in bytes | Misconfigured or incompatible GCM | GCMParameterSpec takes tag length in bits |
| Letting providers choose default OAEP/PSS parameters | Parties may use different hashes or MGFs | Pass explicit OAEPParameterSpec/PSSParameterSpec |
| Using salt as a nonce or vice versa | Fails specific requirements of KDFs or encryption modes | Choose parameters per the exact algorithm |
| Omitting required parameters alongside ciphertext | Unable to decrypt or verify later | Persist IV/nonce, salt, key ID, and metadata per schema |
| Assuming identical parameter encoding across providers | Cannot read data when switching providers | Use standard encodings and test cross-provider compatibility |
| Assuming AlgorithmParameterGenerator generates keys | Broken processing flow and API misuse | Use ParameterGenerator for parameters, KeyPairGenerator/KeyGenerator for keys |

## 14. Secure Implementation Principles

- Choose parameters per algorithm and protocol; do not rely on unverified defaults.
- Prefer AEAD such as AES-GCM when encryption and authentication are required.
- For GCM, use 96-bit nonces per common practice, sufficiently strong tags, and ensure nonces never repeat under the same key.
- For OAEP and PSS, explicitly specify hash, MGF, salt length, and required parameters.
- For EC, select standard named curves supported by providers and protocols.
- For PBE/KDF, choose random salts and appropriate iteration counts; bound input processing costs.
- Store public parameters alongside ciphertext while ensuring they bind to the right key ID and are authenticated where needed.
- Test parameter parsing across providers and JDK versions prior to environment changes.
- Never treat public parameters as freely reusable.
- Tie parameter generation, storage, usage, and retirement to system key management, auditing, and operational processes.

Algorithm parameters form part of the cryptographic configuration and directly impact compatibility and operation security. Java applications should express parameters explicitly using Spec classes, use AlgorithmParameters when storing or restoring encodings, and invoke AlgorithmParameterGenerator only when parameter generation is actually needed. This discipline keeps providers, keys, and cryptographic data aligned across the data protection lifecycle.
