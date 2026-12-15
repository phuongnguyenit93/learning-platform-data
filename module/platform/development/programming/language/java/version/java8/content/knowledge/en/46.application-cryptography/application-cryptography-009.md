# Selecting Providers and Algorithms Under Current JDK Policies

## 1. Purpose and Context

Java provides standard cryptographic APIs through the **Java Cryptography Architecture (JCA)** and **Java Cryptography Extension (JCE)**. An application requests a service such as hashing, digital signing, encryption, MAC, or random number generation; the JDK locates a matching implementation among registered **Cryptographic Service Providers (CSPs)**.

Example:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
Signature signature = Signature.getInstance("Ed25519");
```

*Illustrative calls require corresponding imports and exception handling.*

When building cryptographic applications, there are two separate decisions:

- **Algorithm selection:** AES-GCM, ChaCha20-Poly1305, SHA-256, HmacSHA256, Ed25519, X25519, ML-KEM, etc.
- **Implementation/provider selection:** `SunJCE`, `SunEC`, `SUN`, `SunRsaSign`, `SunJSSE`, `SunPKCS11`, or third-party providers.

A provider does not make a weak algorithm secure. Equally, a strong algorithm does not help if a required provider is missing or violates policy in the deployment environment.

This lesson belongs to the **Application Cryptography** module, titled **"Selecting providers and algorithms under current JDK policies"**. The updated reference baseline is **Oracle JDK 27**, released on September 15, 2026. General-purpose API examples target Java 17+; post-quantum sections note newer JDK requirements. Content focuses strictly on active APIs and policies.

After this lesson, you can:

1. Understand engine classes, providers, preference order, and how JCA resolves implementations.
2. Use standard algorithm names rather than provider-specific aliases.
3. Know when to let JCA choose the provider and when to specify a provider for HSM/compliance.
4. Distinguish available algorithms, policy-permitted algorithms, and algorithms suited to the threat model.
5. Read JDK security properties and understand each property's scope.
6. Choose the right primitive: encryption, hash, MAC, signature, key agreement, KDF, password hashing, and `SecureRandom`.
7. Avoid ECB, nonce reuse, single-pass password hashing, non-cryptographic randomness, and custom protocols.
8. Understand ML-KEM/ML-DSA services and TLS hybrid key exchange in JDK 27.
9. Verify providers/algorithms on the actual target runtime instead of guessing from a JDK name.
10. Test, operate, and upgrade cryptography without re-enabling weak algorithms.

## 2. JCA, JCE, and Provider Architecture

JCA defines high-level APIs (*engine classes*). Providers supply concrete implementations for those engines.

| Engine / API | Purpose | Example Names |
| --- | --- | --- |
| `MessageDigest` | Unkeyed hashing | `SHA-256`, `SHA3-256` |
| `Mac` | Message Authentication Code | `HmacSHA256` |
| `Cipher` | Encryption/decryption | `AES/GCM/NoPadding`, `ChaCha20-Poly1305` |
| `Signature` | Signing and verification | `Ed25519`, `RSASSA-PSS`, `ML-DSA` |
| `SecureRandom` | Cryptographic random generation | `DRBG` |
| `KeyGenerator` | Generate secret keys | `AES`, `HmacSHA256` |
| `KeyPairGenerator` | Generate public/private key pairs | `RSA`, `Ed25519`, `X25519` |
| `KeyAgreement` | Agree on shared secrets | `X25519`, `ECDH` |
| `KEM` | Secret encapsulation/decapsulation | `ML-KEM` |
| `KDF` | Key derivation | `HKDF-SHA256` |
| `KeyStore` | Key/certificate storage | `PKCS12` |
| `CertPathValidator` | Certificate path validation | `PKIX` |

Basic flow:

```text
Application
   |
   | Cipher.getInstance("AES/GCM/NoPadding")
   v
JCA engine API
   |
   | search providers in preference order
   v
Provider with matching service
   |
   | initialize with key + parameters
   v
Implementation performs crypto operation
```

If multiple providers support an algorithm, calls that omit a provider select the first implementation in **provider preference order**. Thus two JDK vendors or environments may run different implementations despite identical code.

### 2.1. Common Providers in Oracle JDK 27

| Provider | Typical Services |
| --- | --- |
| `SUN` | `MessageDigest`, `SecureRandom`, certificates/paths, keystores, `ML-DSA` |
| `SunJCE` | `Cipher`, `MAC`, key generators, PBKDF2, HKDF, KEM |
| `SunEC` | Elliptic curves, EdDSA, XDH/`X25519`/`X448`, ECDH/ECDSA |
| `SunRsaSign` | RSA signature services |
| `SunJSSE` | TLS/DTLS |
| `SunPKCS11` | Bridge to native PKCS#11 modules, HSMs, or smart cards |
| `SunMSCAPI` | Integration with Windows crypto providers on supported environments |

This list is a reference for Oracle JDK 27. Do not assume every JDK vendor shares identical providers, provider names, or preference orders.

`SunPKCS11` is a **bridge**, not a self-contained implementation of all algorithms. It delegates JCA calls to the underlying PKCS#11 module. Algorithms and compliance status depend on the configured module/token.

## 3. Letting JCA Choose the Provider by Default

For general applications, typically call:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
Signature signer = Signature.getInstance("Ed25519");
MessageDigest digest = MessageDigest.getInstance("SHA-256");
```

JCA selects a matching provider according to preference order. This improves portability and allows the runtime to choose hardware/platform-optimized implementations.

Do not hard-code provider names into every call unless required:

```java
Cipher cipher = Cipher.getInstance(
        "AES/GCM/NoPadding", "SunJCE");
```

*Example solely illustrates the provider-specifying overload; not a default for general-purpose applications.*

### 3.1. When Must a Provider Be Specified?

Specifying a provider may be required when:

- Policy mandates a specific validated cryptographic module.
- Private keys reside in an HSM/smart card and must not be exported.
- The application must run against an organization-approved provider.
- A specific native provider or environment-tested implementation is required.

Example:

```java
Provider approved = Security.getProvider(configuredProviderName);
if (approved == null) {
    throw new IllegalStateException("Required provider is missing");
}
Signature signature = Signature.getInstance("Ed25519", approved);
```

*Snippet requires `configuredProviderName` from controlled deployment configuration.*

If the specified provider is absent, JCA will not automatically fall back to another provider. The call may throw `NoSuchProviderException` or `NoSuchAlgorithmException`.

**Compliance is not just a provider name.** Verify the exact module/version, certificate/validation status, approved mode, hardware, configuration, and permitted algorithm list. A FIPS-capable provider running outside approved mode does not automatically satisfy FIPS requirements.

### 3.2. Provider Order Is JVM-Wide State

`Security.getProviders()` returns registered providers in preference order. `Security.insertProviderAt`/`addProvider` can alter the list. This is process-wide state affecting many `getInstance` calls.

Never modify provider order per request. Configure providers once at startup, record JDK/provider versions, and test the entire application under that configuration.

## 4. Discovering Active Providers and Services

Do not guess providers from class names. Inspect the actual object:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
System.out.println(digest.getProvider().getName());
System.out.println(digest.getAlgorithm());
```

*Illustrative snippet.*

You can inspect services advertised by providers:

```java
for (Provider provider : Security.getProviders()) {
    for (Provider.Service service : provider.getServices()) {
        if ("Cipher".equals(service.getType())) {
            System.out.println(provider.getName()
                    + " -> " + service.getAlgorithm());
        }
    }
}
```

*Illustrative snippet; avoid dumping full service lists into production logs routinely.*

Save as `ProviderInventoryDemo.java`:

```java
import java.security.MessageDigest;
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

public class ProviderInventoryDemo {
    public static void main(String[] args) throws Exception {
        Provider[] providers = Security.getProviders();
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        Cipher gcm = Cipher.getInstance("AES/GCM/NoPadding");

        System.out.println("providersFound = " +
                (providers.length > 0));
        System.out.println("sha256Name = " + sha.getAlgorithm());
        System.out.println("sha256ProviderRegistered = " +
                (Security.getProvider(
                        sha.getProvider().getName()) != null));
        System.out.println("aesGcmProviderRegistered = " +
                (Security.getProvider(
                        gcm.getProvider().getName()) != null));
    }
}
```

```bash
javac ProviderInventoryDemo.java
java ProviderInventoryDemo
```

Stdout:

```text
providersFound = true
sha256Name = SHA-256
sha256ProviderRegistered = true
aesGcmProviderRegistered = true
```

Specific provider names are not hard-coded because the list depends on runtime. When troubleshooting, record the actual provider, JDK vendor/build, OS, provider config, and transformation in use.

## 5. Standard Algorithm Names and Cipher Transformations

Java Security Standard Algorithm Names defines the algorithm names used with JCA. Standard names are case-insensitive, yet using standard casing keeps code readable and portable.

Examples of standard names:

- Digest: `SHA-256`, `SHA-384`, `SHA3-256`.
- MAC: `HmacSHA256`, `HmacSHA384`.
- Signature: `Ed25519`, `Ed448`, `RSASSA-PSS`, `SHA256withECDSA`, `ML-DSA`.
- Key agreement: `X25519`, `X448`, `ECDH`.
- KEM: `ML-KEM`.
- KDF: `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`.
- SecureRandom: `DRBG`.
- Keystore: `PKCS12`.

Providers may support various aliases. Prefer standard names over implementation-specific aliases.

### 5.1. Cipher Transformations Must Be Fully Qualified

`Cipher.getInstance` typically accepts transformations of the form:

```text
algorithm/mode/padding
```

Examples:

```java
Cipher.getInstance("AES/GCM/NoPadding");
Cipher.getInstance("AES/CBC/PKCS5Padding");
```

*CBC should appear only in compatibility contexts with a separate authentication design.*

Never call `Cipher.getInstance("AES")` and rely on default modes. Defaults can vary by provider. Oracle JDK provider docs note that `SunJCE`/`SunPKCS11` may default to `ECB/PKCS5Padding` for many block ciphers when mode/padding are omitted.

**Never choose ECB for encrypting multi-block data.** ECB leaks plaintext patterns. For new applications, prefer authenticated encryption like AES-GCM or ChaCha20-Poly1305.

## 6. Choosing Algorithms by Purpose

| Need | Common Current Choice | Notes |
| --- | --- | --- |
| Symmetric encryption | `AES/GCM/NoPadding` or `ChaCha20-Poly1305` | AEAD, unique nonce per key |
| Hashing | `SHA-256`, `SHA-384`, `SHA3-256` | Unkeyed hashes do not authenticate origin |
| Message authentication | `HmacSHA256` or `HmacSHA384` | Secret key must be managed |
| Digital signatures | `Ed25519`, `RSASSA-PSS`, `SHA256withECDSA` | Per interoperability/policy |
| Key agreement | `X25519` or `ECDH` | Needs peer authentication and KDF |
| Subkey derivation | `HKDF-SHA256`/`HKDF-SHA384` | Input must have adequate entropy |
| Passwords | Password KDF such as Argon2id/PBKDF2 per policy | Unique salt, proper work factor |
| Post-quantum KEM | `ML-KEM` | Produces shared secret, does not encrypt payload directly |
| Post-quantum signature | `ML-DSA` | Peer/protocol must support it |
| Network connections | JSSE with `TLS`/`TLSv1.3` | Let TLS manage handshake and negotiation |

### 6.1. Hash, MAC, and Signature Do Not Substitute for Each Other

- **Hash:** anyone can compute a digest; does not prove who created the message.
- **HMAC:** uses a secret key to authenticate integrity and key possession.
- **Digital signature:** private key signs, public key verifies; suited for origin authentication and independent verification.

Never use `SHA-256(message)` in place of HMAC. An attacker can modify the message and recompute the public hash.

### 6.2. A Password Is Not a Random Key

Never store passwords via a single pass of `SHA-256(password)`. Passwords typically have low entropy and are vulnerable to offline guessing. Use a password hashing/KDF function with a random salt and sufficient work factor per policy, such as Argon2id via a vetted library or PBKDF2-HMAC-SHA-256 where required.

`HKDF` derives keys from high-entropy secrets and does not replace password hashing.

## 7. AEAD: AES-GCM and ChaCha20-Poly1305

AEAD (*Authenticated Encryption with Associated Data*) provides confidentiality and integrity/authentication. AAD is not encrypted yet is integrity-protected, suited for non-secret metadata like version, record type, or identifiers.

Two common choices on Oracle JDK 27:

- `AES/GCM/NoPadding`.
- `ChaCha20-Poly1305`.

**Never reuse the same nonce/IV with the same AES-GCM key.** Nonce reuse can break GCM confidentiality and authentication. 12 bytes (96 bits) is the standard IV size; a 128-bit tag is a common choice. High-volume encryption systems must enforce per-key usage limits and explicit nonce uniqueness designs.

```text
Key + unique nonce + AAD + plaintext
                 |
                 v
           AEAD encryption
                 |
          ciphertext + tag
                 |
                 v
       decrypt with right key,
           nonce, and AAD
                 |
         tag verification?
             /       \
           pass       fail
            |           |
        plaintext    reject
```

Save as `AesGcmRoundTripDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class AesGcmRoundTripDemo {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128, random);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] aad = "record-v1".getBytes(StandardCharsets.UTF_8);
        byte[] plain = "sensitive payload".getBytes(
                StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        encrypt.updateAAD(aad);
        byte[] ciphertext = encrypt.doFinal(plain);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        decrypt.updateAAD(aad);
        byte[] recovered = decrypt.doFinal(ciphertext);

        byte[] tampered = ciphertext.clone();
        tampered[0] ^= 1;
        boolean rejected = false;
        try {
            Cipher bad = Cipher.getInstance("AES/GCM/NoPadding");
            bad.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            bad.updateAAD(aad);
            bad.doFinal(tampered);
        } catch (AEADBadTagException expected) {
            rejected = true;
        }

        System.out.println("roundTrip = " +
                Arrays.equals(plain, recovered));
        System.out.println("tamperRejected = " + rejected);
        System.out.println("nonceBytes = " + nonce.length);
        System.out.println("tagBits = 128");
    }
}
```

```bash
javac AesGcmRoundTripDemo.java
java AesGcmRoundTripDemo
```

```text
roundTrip = true
tamperRejected = true
nonceBytes = 12
tagBits = 128
```

This is a single-encryption demo with a fresh key. Production requires designing nonce uniqueness across the entire scope of key usage: multiple processes, restarts, distributed writers, encryption caps, and key rotation.

### 7.1. ChaCha20-Poly1305

Save as `ChaCha20Poly1305Demo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaCha20Poly1305Demo {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256, random);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] aad = "header".getBytes(StandardCharsets.UTF_8);
        byte[] plain = "hello secure world".getBytes(
                StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("ChaCha20-Poly1305");
        encrypt.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        encrypt.updateAAD(aad);
        byte[] ciphertext = encrypt.doFinal(plain);

        Cipher decrypt = Cipher.getInstance("ChaCha20-Poly1305");
        decrypt.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        decrypt.updateAAD(aad);
        byte[] recovered = decrypt.doFinal(ciphertext);

        byte[] tampered = ciphertext.clone();
        tampered[tampered.length - 1] ^= 1;
        boolean rejected = false;
        try {
            Cipher bad = Cipher.getInstance("ChaCha20-Poly1305");
            bad.init(Cipher.DECRYPT_MODE, key,
                    new IvParameterSpec(nonce));
            bad.updateAAD(aad);
            bad.doFinal(tampered);
        } catch (AEADBadTagException expected) {
            rejected = true;
        }

        System.out.println("roundTrip = " +
                Arrays.equals(plain, recovered));
        System.out.println("tamperRejected = " + rejected);
        System.out.println("nonceBytes = " + nonce.length);
    }
}
```

```bash
javac ChaCha20Poly1305Demo.java
java ChaCha20Poly1305Demo
```

```text
roundTrip = true
tamperRejected = true
nonceBytes = 12
```

ChaCha20-Poly1305 also requires unique nonces per key. Choosing between AES-GCM and ChaCha20-Poly1305 depends on hardware, protocol interoperability, providers, and policy.

## 8. Hashing and HMAC

### 8.1. SHA-256 Digest

Save as `Sha256DigestDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public class Sha256DigestDemo {
    public static void main(String[] args) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest("abc".getBytes(StandardCharsets.UTF_8));

        System.out.println("algorithm = SHA-256");
        System.out.println("digestBytes = " + digest.length);
        System.out.println("knownVector = " +
                HexFormat.of().formatHex(digest).equals(
                "ba7816bf8f01cfea414140de5dae2223" +
                "b00361a396177a9cb410ff61f20015ad"));
    }
}
```

```bash
javac Sha256DigestDemo.java
java Sha256DigestDemo
```

```text
algorithm = SHA-256
digestBytes = 32
knownVector = true
```

Digests have no secret key. Use for checksums/fingerprints in suitable contexts; for message authentication use HMAC or signatures.

### 8.2. HMAC-SHA-256

Save as `HmacSha256Demo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public class HmacSha256Demo {
    public static void main(String[] args) throws Exception {
        SecretKey key = KeyGenerator.getInstance("HmacSHA256")
                .generateKey();
        byte[] message = "transfer:42".getBytes(
                StandardCharsets.UTF_8);

        Mac signer = Mac.getInstance("HmacSHA256");
        signer.init(key);
        byte[] tag = signer.doFinal(message);

        Mac verifier = Mac.getInstance("HmacSHA256");
        verifier.init(key);
        byte[] expected = verifier.doFinal(message);

        Mac wrong = Mac.getInstance("HmacSHA256");
        wrong.init(key);
        byte[] modified = wrong.doFinal(
                "transfer:43".getBytes(StandardCharsets.UTF_8));

        System.out.println("macBytes = " + tag.length);
        System.out.println("valid = " +
                MessageDigest.isEqual(tag, expected));
        System.out.println("modifiedMessageValid = " +
                MessageDigest.isEqual(tag, modified));
    }
}
```

```bash
javac HmacSha256Demo.java
java HmacSha256Demo
```

```text
macBytes = 32
valid = true
modifiedMessageValid = false
```

Production needs key management, rotation, and key separation. Never arbitrarily share the same key for AES encryption and HMAC. Use a KDF/context to derive independent subkeys when a protocol needs multiple purposes.

## 9. Digital Signatures: Ed25519 and RSA-PSS

Choose signature algorithms based on protocol, key lifecycle, interoperability, certificate ecosystem, and compliance:

- **Ed25519:** modern elliptic-curve signature with minimal configuration parameters.
- **RSASSA-PSS:** RSA signature with PSS padding; hash, MGF, and salt length must match on both ends.
- **ECDSA:** still widespread across certificates/protocols; choose curve/hash per policy.
- **ML-DSA:** post-quantum signature supported in current JDK 27 providers.

### 9.1. Ed25519

Save as `Ed25519SignatureDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class Ed25519SignatureDemo {
    private static boolean verify(
            KeyPair pair, byte[] message, byte[] bytes)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        return verifier.verify(bytes);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        byte[] message = "document-v1".getBytes(
                StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        byte[] modified = "document-v2".getBytes(
                StandardCharsets.UTF_8);

        System.out.println("signatureBytes = " + signature.length);
        System.out.println("verified = " +
                verify(pair, message, signature));
        System.out.println("modifiedRejected = " +
                !verify(pair, modified, signature));
    }
}
```

```bash
javac Ed25519SignatureDemo.java
java Ed25519SignatureDemo
```

```text
signatureBytes = 64
verified = true
modifiedRejected = true
```

Private keys must be protected; public keys must have verified provenance before being trusted. A mathematically valid signature under an untrusted public key **does not** prove signer identity.

### 9.2. RSASSA-PSS

Save as `RsaPssSignatureDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public class RsaPssSignatureDemo {
    private static final PSSParameterSpec PARAMS =
            new PSSParameterSpec("SHA-256", "MGF1",
                    MGF1ParameterSpec.SHA256, 32, 1);

    private static boolean verify(
            KeyPair pair, byte[] message, byte[] bytes)
            throws Exception {
        Signature verifier =
                Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(PARAMS);
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        return verifier.verify(bytes);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "signed-content".getBytes(
                StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(PARAMS);
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        System.out.println("signatureBytes = " + signature.length);
        System.out.println("verified = " +
                verify(pair, message, signature));
    }
}
```

```bash
javac RsaPssSignatureDemo.java
java RsaPssSignatureDemo
```

```text
signatureBytes = 256
verified = true
```

RSA 2048 in the example only illustrates the API. Actual key sizes must follow policy, data protection lifetime, certificate profiles, and partner requirements. Do not treat minimum thresholds in disabled-algorithm policies as recommendations for new designs.

## 10. Key Agreement and KDF

`X25519` or `ECDH` enables two parties to establish a shared secret. The shared secret should not be used directly as a key for every purpose. Pass it through a KDF such as HKDF with proper context to derive separate subkeys.

Save as `X25519AgreementDemo.java`:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import javax.crypto.KeyAgreement;

public class X25519AgreementDemo {
    private static byte[] agree(
            java.security.PrivateKey own,
            java.security.PublicKey peer) throws Exception {
        KeyAgreement agreement =
                KeyAgreement.getInstance("X25519");
        agreement.init(own);
        agreement.doPhase(peer, true);
        return agreement.generateSecret();
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair alice = generator.generateKeyPair();
        KeyPair bob = generator.generateKeyPair();

        byte[] aliceSecret = agree(
                alice.getPrivate(), bob.getPublic());
        byte[] bobSecret = agree(
                bob.getPrivate(), alice.getPublic());

        System.out.println("secretBytes = " + aliceSecret.length);
        System.out.println("sharedSecretEqual = " +
                MessageDigest.isEqual(aliceSecret, bobSecret));
    }
}
```

```bash
javac X25519AgreementDemo.java
java X25519AgreementDemo
```

```text
secretBytes = 32
sharedSecretEqual = true
```

This demo does not authenticate the peer's public key, does not itself prevent MITM, and does not bind a protocol transcript. Real protocols need certificates/signatures or an appropriate authentication mechanism.

### 10.1. HKDF

HKDF uses HMAC for extract/expand to derive keys from high-entropy secrets. It can generate distinct keys per transmission direction, protocol version, or purpose.

Oracle JDK 27 `SunJCE` lists `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. These are JDK/provider capabilities; verify other runtimes before deploying.

Never use HKDF to turn a weak password into a secure key. Passwords require a password KDF with work factor or memory cost.

### 10.2. PBKDF2 When Policy Requires It

Java providers can supply `PBKDF2WithHmacSHA256`. General flow:

```java
byte[] salt = new byte[16];
new SecureRandom().nextBytes(salt);

int iterations = configuredPasswordWorkFactor;
PBEKeySpec spec = new PBEKeySpec(
        passwordChars, salt, iterations, 256);

SecretKeyFactory factory =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
byte[] derived = factory.generateSecret(spec).getEncoded();
spec.clearPassword();
```

*Illustrative snippet. `configuredPasswordWorkFactor` must be chosen per policy and benchmarks; store salt, algorithm, and parameters/version alongside the password hash for verification and migration.*

Each password needs a unique random salt. Never hard-code salts, lock into an outdated iteration count forever, or invent custom password hashing algorithms.

## 11. `SecureRandom`

Use `SecureRandom` for key generation, nonces/IVs, salts, tokens, and challenges. Never use `java.util.Random` or `ThreadLocalRandom` for keys/tokens/salts/nonces.

Save as `SecureRandomSelectionDemo.java`:

```java
import java.security.SecureRandom;

public class SecureRandomSelectionDemo {
    public static void main(String[] args) {
        SecureRandom random = new SecureRandom();
        byte[] token = new byte[32];
        random.nextBytes(token);

        System.out.println("bytesGenerated = " + token.length);
        System.out.println("algorithmPresent = " +
                !random.getAlgorithm().isBlank());
        System.out.println("providerPresent = " +
                (random.getProvider() != null));
    }
}
```

```bash
javac SecureRandomSelectionDemo.java
java SecureRandomSelectionDemo
```

```text
bytesGenerated = 32
algorithmPresent = true
providerPresent = true
```

`new SecureRandom()` lets the runtime pick an implementation by provider preference. `SecureRandom.getInstanceStrong()` selects according to `securerandom.strongAlgorithms`; it may exhibit different latency/behavior. Choose per actual requirements and test on the deployment environment.

Never manually seed with timestamps, PIDs, fixed strings, or invented numbers. `SecureRandom` self-initializes entropy; `setSeed` is not a way to "add randomness" using a predictable value.

## 12. Post-Quantum Algorithms in JDK 27

Oracle JDK 27 provider documentation lists:

- **ML-KEM** for key encapsulation.
- **ML-DSA** for digital signatures.
- `ML-KEM-512`/`768`/`1024` and `ML-DSA-44`/`65`/`87`.
- Related KEM/KDF services for pairing with symmetric crypto.

These APIs are JDK/provider-dependent. Do not assume Java 17 or every JDK vendor supports them. Oracle/OpenJDK 24+ includes `ML-KEM` and `ML-DSA` in providers; JDK 27 continues support.

### 12.1. ML-KEM Creates a Shared Secret, Does Not Encrypt Payloads Directly

ML-KEM encapsulation produces an encapsulation and a shared secret. The receiver decapsulates using its private key to obtain the same secret. Then a KDF derives keys, and AEAD encrypts data.

```text
Receiver generates ML-KEM key pair
          |
          | sends public key
          v
Sender encapsulate(public key)
          |
          +--> encapsulation
          +--> shared secret
                    |
                    | KDF + context
                    v
                 AEAD key
                    |
                    v
               encrypt payload

Receiver decapsulate(private key, encapsulation)
          |
          v
      same shared secret
          |
          v
      same KDF + context
          |
          v
      AEAD decrypt + verify tag
```

Save as `PostQuantumAlgorithmsDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class PostQuantumAlgorithmsDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator kemGenerator =
                KeyPairGenerator.getInstance("ML-KEM");
        kemGenerator.initialize(
                new NamedParameterSpec("ML-KEM-768"));
        KeyPair recipient = kemGenerator.generateKeyPair();

        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulated encapsulated =
                kem.newEncapsulator(recipient.getPublic())
                        .encapsulate();
        SecretKey recovered =
                kem.newDecapsulator(recipient.getPrivate())
                        .decapsulate(encapsulated.encapsulation());

        KeyPairGenerator signatureGenerator =
                KeyPairGenerator.getInstance("ML-DSA");
        signatureGenerator.initialize(
                new NamedParameterSpec("ML-DSA-65"));
        KeyPair signerPair = signatureGenerator.generateKeyPair();

        byte[] message = "post-quantum-demo".getBytes(
                StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(signerPair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(signerPair.getPublic());
        verifier.update(message);

        System.out.println("kemSecretMatches = " +
                MessageDigest.isEqual(
                        encapsulated.key().getEncoded(),
                        recovered.getEncoded()));
        System.out.println("mlKemEncapsulationBytes = " +
                encapsulated.encapsulation().length);
        System.out.println("mlDsaVerified = " +
                verifier.verify(signature));
    }
}
```

```bash
javac PostQuantumAlgorithmsDemo.java
java PostQuantumAlgorithmsDemo
```

Stdout on Oracle/OpenJDK 24+ supporting ML-KEM/ML-DSA:

```text
kemSecretMatches = true
mlKemEncapsulationBytes = 1088
mlDsaVerified = true
```

The 1088-byte encapsulation size in the example corresponds to `ML-KEM-768`. The demo only exercises the API, not a production protocol. Production additionally needs public key authentication, protocol framing, KDF context, key rotation, interoperability, and error handling.

### 12.2. TLS Hybrid Key Exchange in JDK 27

Oracle JDK 27 JSSE supports post-quantum hybrid key exchange for TLS 1.3. The named group `X25519MLKEM768` is preferred by default; if the peer supports it, the handshake can use the combination of X25519 and ML-KEM-768. Additional hybrid groups can be enabled via configuration.

Applications using `javax.net.ssl` should let JSSE handle handshake and negotiation. Never manually stitch X25519 + ML-KEM into a custom transport protocol. JDK 27 allows customizing named groups via `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups`; change only for verified interoperability/policy reasons and test both sides.

## 13. TLS and Security Properties

For network communication, use JSSE with `SSLContext`, `SSLSocket`, or `SSLEngine` and current TLS. Never pick primitives individually and assemble a custom protocol to replace TLS.

### 13.1. Key Security Properties

| Property | Scope | Meaning |
| --- | --- | --- |
| `jdk.crypto.disabledAlgorithms` | JCA/JCE services | Can block specific services/algorithms |
| `jdk.certpath.disabledAlgorithms` | Certificate paths | Restricts algorithms/keys when validating certificate chains |
| `jdk.tls.disabledAlgorithms` | TLS/DTLS | Blocks protocol versions, cipher suites, key exchanges, or weak key conditions |
| `jdk.tls.legacyAlgorithms` | TLS/DTLS negotiation | Legacy algorithms normally chosen only when no other candidate remains |
| `jdk.tls.keyLimits` | TLS record protection | Limits data volume encrypted under one key/cipher in TLS |

**Disabled differs from legacy.** An algorithm in `jdk.tls.disabledAlgorithms` is prohibited within its policy scope. An algorithm in `jdk.tls.legacyAlgorithms` is marked as a last resort when no other choice exists. Never interpret the legacy list as a recommendation for new systems.

Oracle JDK 27 lists default TLS restrictions including `SSLv3`, `TLSv1`, `TLSv1.1`, `DTLSv1.0`, `RC4`, `DES`, `MD5withRSA`, `3DES`, anonymous/NULL cipher suites, and several key-exchange/signature/key-size conditions. CertPath policy also places conditions on `MD2`/`MD5`/`SHA-1` in certain contexts and small key sizes.

Those values represent Oracle JDK 27 policy, not immutable rules across all JDK vendors. Inspect `<java-home>/conf/security/java.security` for actual runtime values. JDK updates can revise the lists.

### 13.2. Reading Runtime Policies

`Security.getProperty` reads security properties; they differ from ordinary system properties.

```java
String tlsDisabled =
        Security.getProperty("jdk.tls.disabledAlgorithms");
String certDisabled =
        Security.getProperty("jdk.certpath.disabledAlgorithms");
```

*Illustrative snippet.*

Never copy property values from old blog posts into production. Inspect the exact JDK vendor/build, security configuration, and command line. Some properties apply only to specific Oracle JSSE/providers; uniform enforcement across all JDK implementations is not guaranteed.

Save as `CryptoPolicyInspectionDemo.java`:

```java
import java.security.Security;

public class CryptoPolicyInspectionDemo {
    public static void main(String[] args) {
        String[] names = {
            "jdk.crypto.disabledAlgorithms",
            "jdk.certpath.disabledAlgorithms",
            "jdk.tls.disabledAlgorithms",
            "jdk.tls.legacyAlgorithms",
            "securerandom.strongAlgorithms"
        };

        System.out.println("propertiesChecked = " + names.length);
        System.out.println("certPathPolicyPresent = " +
                (Security.getProperty(
                        "jdk.certpath.disabledAlgorithms") != null));
        System.out.println("tlsPolicyPresent = " +
                (Security.getProperty(
                        "jdk.tls.disabledAlgorithms") != null));
        System.out.println("tlsLegacyPolicyPresent = " +
                (Security.getProperty(
                        "jdk.tls.legacyAlgorithms") != null));
        System.out.println("strongRandomPolicyPresent = " +
                (Security.getProperty(
                        "securerandom.strongAlgorithms") != null));
    }
}
```

```bash
javac CryptoPolicyInspectionDemo.java
java CryptoPolicyInspectionDemo
```

The example checks whether properties exist, not whether a specific algorithm is allowed. `jdk.crypto.disabledAlgorithms` may be unset in some default configurations; inspect actual runtime values.

### 13.3. Inspecting TLS Defaults

Oracle JDK provides:

```bash
java -XshowSettings:security:tls -version
keytool -showinfo -tls
```

Output reflects the running runtime. Cross-check against disabled-algorithm policies because a cipher suite may be implemented by a provider yet disallowed by negotiation policy.

If an application needs additional restrictions, `SSLParameters.setAlgorithmConstraints` sets application-level `AlgorithmConstraints`. This is an extra layer, not a replacement for keeping the JDK updated or understanding security properties.

## 14. Keystores and Key Management

`KeyStore` is a container storing keys/certificates, not a payload encryption algorithm.

Since JDK 9, `PKCS12` is the default/recommended keystore type. Oracle JDK 27 warns that `JKS` and `JCEKS` will be removed in the future because they rely on older algorithms; documentation recommends migrating to `PKCS12`.

Save as `Pkcs12RoundTripDemo.java`:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.security.KeyStore;
import java.util.Arrays;

public class Pkcs12RoundTripDemo {
    public static void main(String[] args) throws Exception {
        char[] password = "demo-only-password".toCharArray();

        KeyStore original = KeyStore.getInstance("PKCS12");
        original.load(null, password);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        original.store(bytes, password);

        KeyStore restored = KeyStore.getInstance("PKCS12");
        restored.load(new ByteArrayInputStream(bytes.toByteArray()),
                password);

        System.out.println("type = " + restored.getType());
        System.out.println("roundTrip = " +
                (restored.size() == original.size()));
        System.out.println("aliases = " + restored.size());

        Arrays.fill(password, (char) 0);
    }
}
```

```bash
javac Pkcs12RoundTripDemo.java
java Pkcs12RoundTripDemo
```

```text
type = PKCS12
roundTrip = true
aliases = 0
```

The demo uses an empty keystore to test the format. Production must manage passwords/secrets, file permissions, backups, rotation, and certificate chains. Never put passwords in source code or command-line logs.

### 14.1. Do Not Confuse Keystore Format with Provider

`KeyStore.getInstance("PKCS12")` requests the `PKCS12` format; JCA still picks a provider supporting that format. `KeyStore.getInstance("PKCS11")` has a different meaning: accessing tokens/hardware through a PKCS#11 provider. Distinguish file-based keystores from hardware keystores.

## 15. Availability Does Not Equal Policy Permission

A successful `getInstance` call proves only that JCA found a service. It does not prove:

- Key size/type/curve is appropriate;
- Parameters are valid;
- Security constraints permit it;
- The provider is operating in a required compliance mode;
- The peer/protocol supports the same algorithm;
- The certificate path is valid;
- The cipher suite will be negotiated.

| Error | What to Check |
| --- | --- |
| `NoSuchAlgorithmException` | Standard name, provider services, JDK version |
| `NoSuchProviderException` | Whether provider is installed/registered and spelled accurately |
| `InvalidKeyException` | Whether key type/size/format is compatible |
| `InvalidAlgorithmParameterException` | IV, nonce, tag size, curve, or parameter spec |
| `AEADBadTagException` | Do key/nonce/AAD/ciphertext match? Tampering? |
| TLS handshake failure | Protocol/cipher/key exchange/certificate/peer policy |
| CertPath validation failure | Chain, validity, trust anchor, revocation, disabled constraints |

Never catch all exceptions and fall back to a weaker algorithm. If AES-GCM fails due to bad nonce parameters, downgrading to ECB does not fix the root cause and weakens security.

## 16. Choices to Avoid for New Designs

| Avoid | Issue | Replacement Direction |
| --- | --- | --- |
| DES, RC4, 3DES | Legacy, security no longer adequate | AES-GCM or ChaCha20-Poly1305 |
| AES/ECB | Leaks plaintext patterns | AEAD |
| Unauthenticated CBC | Does not protect integrity automatically | AEAD; if legacy, requires reviewed Encrypt-then-MAC design |
| MD5/SHA-1 for new signatures | Inadequate collision resistance | SHA-256/SHA-384/SHA-3 and appropriate signatures |
| Single-pass `SHA-256(password)` | Fast offline password guessing | Password KDF with work factor |
| `new Random()` for tokens/keys | Not a CSPRNG | `SecureRandom` |
| GCM nonce reuse | Breaks AEAD security | Unique nonces per key, usage limits, rotation |
| Using shared secrets directly for all keys | Lacks key separation/context | KDF and per-purpose subkeys |
| Rolling primitives into custom protocols | Easy to miss authentication/replay defenses | TLS or reviewed protocols |

Some legacy algorithms remain in the JDK to read legacy data. Presence in a provider **does not** mean they are recommended or permitted by policy in all contexts.

Never edit `java.security` to re-enable old MD5/SHA-1/DES/TLS just to keep an un-updated peer working. Upgrade the peer, certificates, or protocol, or establish a time-bounded migration approved by the security team.

## 17. Performance, Compatibility, and Operations

When selecting providers/algorithms, consider:

- JDK vendor/build and OS.
- Provider/service availability and preference order.
- Hardware acceleration, HSM, PKCS#11, and native providers.
- Compliance, FIPS validation, and approved mode.
- Key types/sizes, storage, rotation, and revocation.
- Peer interoperability and protocol versions.
- Disabled algorithm properties and key-size constraints.
- Throughput, latency, allocations, and HSM round trips.
- Migration of legacy encrypted data/certificates.

Never benchmark an algorithm via a single run in `main`. Use JMH or integrated workloads with warmup and multiple iterations; measure throughput, p95/p99 latency, and allocations as needed.

### 17.1. When Upgrading the JDK

A new JDK release can add algorithms/services, alter provider preference, tighten security properties, disable old protocols, or introduce post-quantum key exchange. After upgrading the JDK, run regression tests for decrypting legacy data, signature verification, CertPath, TLS handshakes, keystore loading, HSM connectivity, and interoperability.

### 17.2. Minimal Compatibility Matrix

| Item | Record |
| --- | --- |
| JDK | Vendor, major version, update/build |
| Provider | Name, version, preference order, native module |
| Algorithm | Standard name, transformation, parameters |
| Key | Type, size, curve, origin, lifecycle |
| Policy | Security properties, FIPS mode, constraints |
| Peer | Protocol, signature schemes, named groups |
| Tests | Positive, negative, tampering, rotation, migration |

## 18. Common Availability Check Program

Save as `CurrentCryptoAvailabilityDemo.java`:

```java
import java.security.MessageDigest;
import java.security.Signature;
import javax.crypto.Cipher;

public class CurrentCryptoAvailabilityDemo {
    public static void main(String[] args) throws Exception {
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        Cipher aesGcm = Cipher.getInstance("AES/GCM/NoPadding");
        Cipher chacha = Cipher.getInstance("ChaCha20-Poly1305");
        Signature ed = Signature.getInstance("Ed25519");

        System.out.println("sha256 = " + sha.getAlgorithm());
        System.out.println("aesGcm = " + aesGcm.getAlgorithm());
        System.out.println("chacha = " + chacha.getAlgorithm());
        System.out.println("ed25519 = " + ed.getAlgorithm());
        System.out.println("allResolved = true");
    }
}
```

```bash
javac CurrentCryptoAvailabilityDemo.java
java CurrentCryptoAvailabilityDemo
```

```text
sha256 = SHA-256
aesGcm = AES/GCM/NoPadding
chacha = ChaCha20-Poly1305
ed25519 = Ed25519
allResolved = true
```

This is an availability smoke test. On another runtime, a service may be unavailable; handle `NoSuchAlgorithmException` and follow a designed policy solution rather than automatically downgrading.

## 19. Practice Exercises

**Exercise 1 — Providers:** Run `ProviderInventoryDemo` on two JDK vendors. Compare the provider list and active providers for SHA-256/AES-GCM. Why should `SunJCE` not be hard-coded without a policy?

**Exercise 2 — Availability vs Policy:** `Cipher.getInstance("AES/GCM/NoPadding")` succeeds. State three checks needed before concluding a production operation is valid.

**Exercise 3 — AEAD:** Change AAD during decryption in `AesGcmRoundTripDemo`. Why does tag verification fail even though the ciphertext is unchanged?

**Exercise 4 — Nonces:** Two processes encrypt with the same key. Why must nonce collisions/coordination, key usage limits, and rotation be considered?

**Exercise 5 — HMAC:** Why is `MessageDigest.isEqual` better suited for comparing tags than a loop stopping at the first differing byte?

**Exercise 6 — Signatures:** Ed25519 verification succeeds, yet the public key came from an unauthenticated source. What remains unproven?

**Exercise 7 — Key Agreement:** X25519 produces the same shared secret on both sides. What mechanism is required to prevent MITM and bind protocol context?

**Exercise 8 — Policy:** Distinguish `jdk.crypto.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`, and `jdk.tls.legacyAlgorithms`.

**Exercise 9 — Post-Quantum:** Why must ML-KEM output pass through a KDF before serving as an AES-GCM key? Is ML-KEM a cipher for encrypting files?

**Exercise 10 — TLS 1.3:** On Oracle JDK 27, when is `X25519MLKEM768` preferred? Why should you not implement handshakes yourself?

**Exercise 11 — FIPS:** List what must be verified before claiming an application runs in FIPS approved mode.

**Exercise 12 — Migration:** A service still holds legacy AES-CBC ciphertexts. Describe a plan to decrypt/migrate to AEAD without using CBC for new data.

## 20. Pre-Release Checklist

- Is the purpose encryption, digest, MAC, signature, key agreement, KDF, or password storage?
- Are standard algorithm names and full transformations specified?
- Does the algorithm match the threat model and current policy?
- Is the active provider recorded; are there compliance/HSM/FIPS requirements?
- If pinning a provider, are exact version, registration, and approved mode verified?
- Are key type/size/curve, generation, storage, rotation, and revocation clear?
- Do random values use `SecureRandom` without predictable seeds?
- Are AEAD nonces unique per key; are tags and AAD verified?
- Are digests never misused in place of HMAC/signatures/password KDFs?
- Do shared secrets pass through a KDF with context and purpose-specific subkeys?
- Does password hashing have unique salts, work factors, and a migration policy?
- Does TLS use JSSE and proper policy without enabling legacy protocols/ciphers to dodge errors?
- Are security properties read from the deployed JDK vendor/build?
- Are there integration tests with real providers/HSM/PKCS#11?
- Are tampering, invalid parameters, wrong keys, certificate expiry, and policy rejections tested?
- Are production peer/protocol/client versions tested?
- When upgrading the JDK, were algorithms, providers, disabled properties, and TLS negotiation tested?
- Is there a migration plan for legacy ciphertexts, certificates, key stores, and signatures?
- Are there zero real keys/passwords/tokens in source code, logs, or test fixtures?

## 21. Current Official Documentation

- Oracle Java SE 27 — JCA Reference Guide: https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html
- Oracle Java SE 27 — JDK Providers Documentation: https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html
- Oracle Java SE 27 — Java Security Standard Algorithm Names: https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html
- Oracle Java SE 27 — JSSE Reference Guide, disabled algorithms, TLS and hybrid key exchange: https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html
- Oracle Java SE 27 — Security Developer's Guide: https://docs.oracle.com/en/java/javase/27/security/index.html
- Oracle JDK 27 Release Notes, published 15 September 2026: https://www.oracle.com/java/technologies/javase/27-relnote-issues.html
- Oracle JDK 27 Significant Changes: https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html
- NIST FIPS 203 — ML-KEM: https://csrc.nist.gov/pubs/fips/203/final
- NIST FIPS 204 — ML-DSA: https://csrc.nist.gov/pubs/fips/204/final

**Takeaway:** A provider is the implementation; an algorithm is the primitive; security properties are the policy; protocols and key lifecycles dictate how they combine. For general applications, use standard algorithm names and let JCA select the provider. Pin providers only for verified requirements. For new designs, prefer AEAD, SHA-2/SHA-3, HMAC, Ed25519/RSASSA-PSS, or policy-compliant choices; use `SecureRandom`; protect nonces and keys. Read runtime security properties instead of copying old lists. On Oracle JDK 27, ML-KEM/ML-DSA and hybrid TLS key exchange are current capabilities to factor into interoperability and migration plans.
