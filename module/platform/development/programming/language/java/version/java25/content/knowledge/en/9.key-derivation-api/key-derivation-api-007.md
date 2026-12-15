# Separating Keys for Multiple Purposes Using Appropriate Context Info

> **Chapter:** Key Derivation API  
> **Version:** Java 25 — Key Derivation Function API (JEP 510) is now an official API; preview does not need to be enabled.  
> **Focus:** Using HKDF in `javax.crypto.KDF` to derive independent keys from the same keying material source, distinguishing purposes via `salt` and `info` per RFC 5869.

## 1. The Problem: One Root Secret, Multiple Specialized Keys

A payment service may need multiple keys for different purposes:

- An AES key for encrypting data.
- An HMAC key for authenticating webhooks.
- A key for a specific protocol version or communication direction.
- A dedicated key per tenant or per session, depending on security design.

A risky practice is using the exact same root key directly across every algorithm. When one protocol or component is compromised, key reuse can widen the blast radius. Another unsuitable approach is manually concatenating the secret string with a purpose name and hashing it with an arbitrary hash function:

~~~java
byte[] key = MessageDigest.getInstance("SHA-256")
        .digest((masterSecret + "encryption").getBytes(UTF_8));
~~~

The snippet above is not a specified KDF design; it invents ad-hoc concatenation rules and fails to define entropy source, salt, output bounds, or domain separation.

**HKDF (HMAC-based Extract-and-Expand Key Derivation Function)** solves this exact problem. From input keying material (IKM), HKDF produces a pseudorandom key (PRK), then expands it into outputs of defined length and context. The `info` field binds the output to a specific purpose, producing distinct keys for different protocols/algorithms even when sharing the same IKM.

In Java 25, the standard API for KDF is `javax.crypto.KDF` and HKDF parameters are `javax.crypto.spec.HKDFParameterSpec`. The API is finalized in JDK 25 per JEP 510; examples in this lesson do not use preview APIs.

### Learning Objectives

After this lesson, the learner can:

1. Distinguish `KeyGenerator`, `KeyAgreement`, `KDF`, and `SecretKeyFactory`.
2. Explain the two stages of HKDF: Extract and Expand.
3. Use `KDF.getInstance("HKDF-SHA256")` with `HKDFParameterSpec`.
4. Separate AES and HMAC keys using different `info` values.
5. Select appropriate salt, info, output length, and algorithm.
6. Recognize that HKDF is not a password hashing KDF and does not generate entropy itself.
7. Handle non-exportable keying material from an HSM/crypto provider using the `SecretKey` overloads.
8. Verify providers, algorithm errors, and key lifecycles in applications.

## 2. Where Does KDF Sit in the Java Cryptography Architecture Ecosystem?

The Java Cryptography Architecture (JCA/JCE) has multiple engine classes with distinct responsibilities. Choosing the right engine prevents misusing an API for the wrong problem.

| API | Purpose | Example |
|---|---|---|
| `KeyGenerator` | Generates a new key per algorithm and provider random source | Generating an independent AES key |
| `KeyAgreement` | Establishes a shared secret from key exchange | ECDH/X25519 |
| `KDF` | Derives one or more keys from IKM and context parameters | HKDF-SHA256 |
| `SecretKeyFactory` | Converts/generates keys from key specifications | PBKDF2, converting `PBEKeySpec` |
| `Cipher` | Encrypts/decrypts data | AES/GCM/NoPadding |
| `Mac` | Generates/verifies message authentication codes | HmacSHA256 |

A typical flow:

~~~mermaid
flowchart LR
    A["Secret source\nSecureRandom / ECDH / KMS"] --> B["IKM"]
    B --> C["HKDF Extract\nIKM + salt"]
    C --> D["PRK"]
    D --> E["HKDF Expand\ninfo = encryption"]
    D --> F["HKDF Expand\ninfo = webhook"]
    E --> G["AES SecretKey"]
    F --> H["HMAC SecretKey"]
    G --> I["Cipher"]
    H --> J["Mac"]
~~~

For example: two parties perform ECDH to arrive at the same shared secret; afterward they use HKDF to split out encryption and authentication keys according to protocol labels. `KeyAgreement` creates the shared secret; `KDF` turns that shared secret into specialized keys. HKDF does not replace ECDH and does not perform key exchange.

### KDF Is Not an Encryption Algorithm

A KDF does not encrypt plaintext, generate nonces, authenticate data, or store keys. It produces structured keying material from a secret source. After derivation, use the key with the proper API such as `Cipher`, `Mac`, or a designed cryptographic protocol.

## 3. API Status in Java 25 and Available Algorithms

The Key Derivation Function API was previewed in Java 24 under JEP 478 and finalized in Java 25 under **JEP 510**. Main public types:

- `javax.crypto.KDF`
- `javax.crypto.KDFParameters`
- `javax.crypto.spec.HKDFParameterSpec`
- `javax.crypto.KDFSpi` for providers implementing KDF services.

Java SE 25 classes/types carry `Since: 25`; `--enable-preview` is not needed when compiling or running with JDK 25. This distinguishes them from older JDK 24 code samples, which required preview flags.

This API continues to be maintained in newer JDKs: Java SE 27 documentation continues to list `javax.crypto.KDF` with `Since: 25` and the corresponding HKDF names. Therefore, the Java 25 examples in this lesson remain standard API on newer JDKs with supporting providers, not a dropped preview branch.

JDK 25 Java Security Standard Algorithm Names defines these KDF names:

| Algorithm Name | Mechanism | Hash Output |
|---|---|---|
| `HKDF-SHA256` | HKDF per RFC 5869, HMAC-SHA-256 | 32 bytes |
| `HKDF-SHA384` | HKDF per RFC 5869, HMAC-SHA-384 | 48 bytes |
| `HKDF-SHA512` | HKDF per RFC 5869, HMAC-SHA-512 | 64 bytes |

These are the standard names when calling `KDF.getInstance(...)`. Specific providers may have their own limits or policies; if no supporting provider exists, the call throws `NoSuchAlgorithmException`.

**Do not take the algorithm list from a JDK 24 preview to infer the Java 25 API.** Read the Java SE 25 API and provider documentation of the actual deployment JDK.

### Module System

`javax.crypto.KDF` resides in the foundational `java.base` module. A typical Java application does not need to add `requires` for `java.base`; named modules also read this module implicitly. `Cipher`, `Mac`, `SecretKey`, and `HKDFParameterSpec` likewise belong to packages in `java.base`.

## 4. How Does HKDF Extract-and-Expand Work?

HKDF per RFC 5869 has two logical stages:

~~~mermaid
flowchart TD
    A["IKM\nInput Keying Material"] --> C["Extract"]
    B["salt\nneed not be secret"] --> C
    C --> D["PRK\nPseudorandom Key"]
    D --> E["Expand"]
    F["info\ncontext / purpose"] --> E
    G["L\noutput length"] --> E
    E --> H["OKM\nOutput Keying Material"]
~~~

### 4.1. Extract

`HKDF-Extract(salt, IKM) → PRK`

Extract uses HMAC to condense IKM into a pseudorandom key whose length matches the hash output. It is useful when IKM has entropy that may not be uniformly distributed or comes from a source such as a key agreement protocol's shared secret.

- **IKM:** input keying material, typically a high-entropy secret.
- **salt:** a value that need not be secret, typically a random string. RFC 5869 allows omitting salt; when absent, HKDF uses a zero-byte string of length HashLen.
- **PRK:** pseudorandom key serving as input to the Expand step.

Salt is not a password and does not need to be hidden like IKM. When two parties need to reproduce the same key, both must use the same IKM, salt, algorithm, and info. Salt can be stored or transmitted alongside ciphertext/protocol metadata.

### 4.2. Expand

`HKDF-Expand(PRK, info, L) → OKM`

Expand generates output keying material of length `L` from PRK and `info`.

- **info:** context and application-purpose data; may contain protocol name, version, algorithm, direction, or key type.
- **L:** desired number of output bytes.
- **OKM:** output keying material; can be turned into a `SecretKey` for the target algorithm.

Limit per RFC 5869:

\[
L \leq 255 \times \text{HashLen}
\]

For example, with HKDF-SHA256, the theoretical limit is \(255 \times 32 = 8160\) bytes. This is a protocol bound, not a suggestion to create kilobyte-long keys. Choose the exact length required by the target algorithm: AES-128 needs 16 bytes, AES-256 needs 32 bytes; HMAC-SHA256 commonly uses a sufficiently strong random key, e.g., 32 bytes.

### 4.3. Combined Extract-and-Expand

In typical applications, you can build one spec that runs both steps:

~~~java
AlgorithmParameterSpec spec =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
~~~

`thenExpand(info, 32)` builds parameters for the Extract-then-Expand sequence. Then pass the spec to `deriveKey` or `deriveData`.

## 5. Why Does Info Achieve Key Separation?

Suppose the same IKM and salt are used for two purposes. If both Expand calls use the same info and the same length, HKDF produces identical outputs. To separate keys, each purpose must have a distinct context label:

~~~text
IKM + salt
   ├─ info = "payments/v1/encryption/aes-256-gcm"
   │     └─ K_enc
   └─ info = "payments/v1/webhook/hmac-sha256"
         └─ K_webhook
~~~

`info` need not be secret. It binds the output to a protocol/purpose, not to add entropy. A good label can contain:

| Component | Example | Why Needed |
|---|---|---|
| Application namespace | `com.example.payments` | Avoid collision with other systems |
| Protocol version | `v1` | Separate keys across versions |
| Purpose | `encryption`, `webhook-auth` | Prevent reusing one key for two tasks |
| Algorithm | `aes-256-gcm`, `hmac-sha256` | Bind key to the intended algorithm |
| Communication direction | `client-to-server` | Separate bidirectional keys if protocol requires |

When info contains multiple fields, encode them in a clear format with field boundaries (such as length-prefixing, CBOR, or a standard protocol encoding). Avoid unseparated string concatenation like `"ab" + "c"` and `"a" + "bc"`, as two distinct field tuples could yield the same byte sequence.

**Never use arbitrary user data as info without canonicalization rules.** Identical meaning encoded differently can cause two parties to derive two different keys.

## 6. Example 1 — Deriving Two Keys from the Same IKM

The following example uses a sufficiently long random IKM and a random salt. The same HKDF-SHA256 separates two keys with two dedicated purpose labels:

- `AES`, 32 bytes for AES-256.
- `HmacSHA256`, 32 bytes for HMAC-SHA256.

Create file `SeparateKeysDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class SeparateKeysDemo {

    private static final SecureRandom RANDOM = new SecureRandom();

    private static SecretKey derive(
            KDF kdf,
            byte[] ikm,
            byte[] salt,
            String purpose,
            String targetAlgorithm,
            int length) throws GeneralSecurityException {

        byte[] info = purpose.getBytes(StandardCharsets.UTF_8);

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, length);

        return kdf.deriveKey(targetAlgorithm, spec);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        // IKM must come from a high-entropy secret source.
        byte[] ikm = new byte[32];
        RANDOM.nextBytes(ikm);

        // Salt need not be secret; save it if the same key must be re-derived.
        byte[] salt = new byte[32];
        RANDOM.nextBytes(salt);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        SecretKey encryptionKey = derive(
                hkdf,
                ikm,
                salt,
                "com.example.payments/v1/encryption/aes-256-gcm",
                "AES",
                32);

        SecretKey webhookKey = derive(
                hkdf,
                ikm,
                salt,
                "com.example.payments/v1/webhook-auth/hmac-sha256",
                "HmacSHA256",
                32);

        // Print metadata only; never print key bytes.
        System.out.println("Encryption key algorithm: "
                + encryptionKey.getAlgorithm());
        System.out.println("Webhook key algorithm: "
                + webhookKey.getAlgorithm());

        // In real applications, manage and clear IKM copies per policy.
        java.util.Arrays.fill(ikm, (byte) 0);
    }
}
~~~

Compile and run with JDK 25:

~~~bash
javac SeparateKeysDemo.java
java SeparateKeysDemo
~~~

Output:

~~~text
Encryption key algorithm: AES
Webhook key algorithm: HmacSHA256
~~~

Each run creates a new IKM and salt so the keys change as well. In distributed applications, both parties must receive the same keying material and the same salt/info per an agreed protocol; never generate independent salts on both ends if the goal is reproducing the exact same key.

**Note:** `KDF` is not guaranteed thread-safe. The example calls it sequentially on a single instance. If deriving concurrently across multiple threads, create a separate instance per task or synchronize per API/provider documentation; never share one `KDF` instance across threads without control.

## 7. Example 2 — Using Derived Keys for AES-GCM and HMAC

A KDF only creates keys. Once you have a `SecretKey`, use the target API to perform cryptographic operations.

### 7.1. AES-GCM

~~~java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        encryptionKey,
        new GCMParameterSpec(128, nonce));

byte[] plaintext = "invoice-2026-001"
        .getBytes(StandardCharsets.UTF_8);

byte[] ciphertext = cipher.doFinal(plaintext);
~~~

When decrypting, store/transmit the nonce alongside ciphertext and initialize the cipher in `DECRYPT_MODE` with the exact same key and nonce. AES-GCM provides both encryption and authentication; there is no need to add a separate HMAC over the same data just for "extra security."

**A GCM nonce must be unique for every encryption under the same key.** The example's random 96-bit nonce suits demonstrating a single operation; high-volume applications need a strategy guaranteeing nonces are never reused (e.g., a properly managed per-key counter/sequence).

### 7.2. HMAC for a Dedicated Purpose

The `webhookKey` can be used to generate a MAC for a webhook payload:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(webhookKey);

byte[] canonicalPayload =
        "{\"event\":\"invoice.paid\",\"id\":\"evt-001\"}"
                .getBytes(StandardCharsets.UTF_8);

byte[] tag = mac.doFinal(canonicalPayload);
~~~

The recipient uses the same key and the exact same payload canonicalization to recompute the MAC, then compares tags using a suitable constant-time comparison function such as `MessageDigest.isEqual(...)`. Never compare MACs with `String.equals` or an early-exit byte-array loop.

Both keys are separated by distinct `info`. Never use `encryptionKey` as an HMAC key or `webhookKey` as an AES key simply because both are `SecretKey`.

## 8. Choosing Salt and Managing Metadata

Salt is not a secret, yet it remains part of the derivation's inputs. If salt is lost, the recipient cannot recreate the same key from IKM and info.

An encrypted record can store metadata such as:

~~~json
{
  "kdf": "HKDF-SHA256",
  "keyVersion": "master-2026-03",
  "salt": "<base64-salt>",
  "purpose": "com.example.payments/v1/encryption/aes-256-gcm",
  "cipher": "AES/GCM/NoPadding",
  "nonce": "<base64-nonce>",
  "ciphertext": "<base64-ciphertext>"
}
~~~

This is an illustrative structure. Never store IKM, PRK, or derived keys in public metadata.

### Principles for Choosing Salt

- Prefer a random salt matching the hash output length (e.g., 32 bytes for HKDF-SHA256).
- Salt does not need secrecy; it can be stored with ciphertext or metadata.
- When parties must reproduce the same key, salt must be shared and authenticated per protocol.
- Salt does not replace IKM; a random salt cannot turn a weak secret source into a high-entropy source.
- Never use different salt values on the two sides if identical outputs are required.
- Do not use salt to encode usernames or embed sensitive data in metadata.

### Key Version and Rotation

Include key/protocol version in `info` or authenticated metadata to specify the exact derivation. When rotating a master key, store key version information so older data can be decrypted with the corresponding older keying material and parameters; new data uses the new version per rotation policy.

HKDF does not manage key rotation, root key storage, or access permissions itself. Store IKM/master keys in an appropriate KMS/HSM/secret manager and grant usage permissions under least privilege.

## 9. Separate Extract and Separate Expand

In most cases, use `thenExpand(...)` to run Extract-and-Expand in one spec. However, the API also supports each phase individually.

### 9.1. Extract Only

~~~java
var extractSpec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly();

SecretKey prk = kdf.deriveKey("HmacSHA256", extractSpec);
~~~

`extractOnly()` builds parameters to perform Extract only. PRK is an intermediate key; do not use PRK directly for multiple different purposes if the protocol requires Expand with separate `info`.

### 9.2. Expand Only from an Existing PRK

~~~java
byte[] info = "com.example.service/v1/aes-256-gcm"
        .getBytes(StandardCharsets.UTF_8);

var expandSpec = HKDFParameterSpec.expandOnly(prk, info, 32);
SecretKey encryptionKey = kdf.deriveKey("AES", expandSpec);
~~~

Only use Expand-only when you already have a valid PRK per protocol. Never use an arbitrary value, password, or text string as a PRK just because it has enough bytes.

### 9.3. Why Maintain the Boundary Between PRK and Output Keys?

PRK is the input to the Expand step; an output key is bound to a specific `info` and length. An application should generally store/keep IKM inside a secret management system and derive outputs as needed rather than exporting PRK across many locations.

If the API/provider returns a non-exportable `SecretKey`, continue passing that object through the corresponding cryptographic APIs. Never assume `getEncoded()` always returns a byte array.

## 10. HKDF Is Not a Password Hashing KDF

This is the most important security distinction in the lesson.

HKDF is designed to process high-entropy IKM or keying material sources from cryptographic protocols. Extract can concentrate existing entropy; **it does not create additional entropy** and does not slow down password guessing.

| Input | Use HKDF Directly? | Appropriate Direction |
|---|---|---|
| Shared secret from ECDH/X25519 | Appropriate after required protocol authentication/checks | HKDF-Extract-Expand |
| Random master key generated by KMS | Appropriate | HKDF with salt/info per purpose |
| Random key generated with SecureRandom | Can be appropriate | HKDF when multiple keys must be split |
| User-chosen password | **Do not use HKDF as a password KDF** | Password KDF with salt and suitable compute/memory cost |
| Low-entropy API key string or guessable token | Should not treat HKDF as increasing entropy | Redesign the secret source or use appropriate credential storage/verification |

HKDF does not defend against password brute-force by increasing computational cost. For passwords, use a password-based KDF such as Argon2id (via an appropriate library) or PBKDF2 with parameters chosen per current standards/deployment policies. In Java, PBKDF2 is accessed via `SecretKeyFactory` with the appropriate algorithm, not by calling `KDF.getInstance("PBKDF2")`.

Example of distinct engine API names:

~~~java
import javax.crypto.SecretKeyFactory;

// HKDF: for high-entropy keying material.
KDF hkdf = KDF.getInstance("HKDF-SHA256");

// PBKDF2: password-based API in JCA.
SecretKeyFactory pbkdf2 =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
~~~

Do not substitute HKDF's `salt` for password KDF parameters; follow dedicated guidance for password storage/key derivation.

## 11. Using Non-Exportable Key Material from an HSM/Provider

A benefit of the Java 25 API is that `HKDFParameterSpec.Builder` supports `addIKM(SecretKey)` and `addSalt(SecretKey)`, in addition to byte array overloads. Multiple IKM parts can be combined, including a component residing in a cryptographic device that cannot be exported to the application.

~~~java
var spec = HKDFParameterSpec.ofExtract()
        .addIKM(labelBytes)
        .addIKM(nonExtractableSecretKey)
        .addSalt(saltKey)
        .thenExpand(info, 32);

SecretKey derived = kdf.deriveKey("AES", spec);
~~~

This snippet works only if the KDF provider supports that type of keying material and those parameters. Not every provider or HSM supports the same combinations. Verify:

1. Which provider supplies KDF?
2. Can the provider directly use a key handle/non-extractable secret?
3. Are HKDF-SHA256/384/512 and the key type supported?
4. Does HSM policy permit deriving keys for the intended purpose?
5. Does the derived key remain non-extractable and within the desired protection boundary?

API documentation describes **delayed provider selection**: if no provider is specified, the provider is chosen when `deriveKey` or `deriveData` executes, considering the actual key material. If `getProviderName()` or `getParameters()` is called too early, the provider may be chosen before the system knows which key material you will pass; with HSMs, understand this behavior before locking in a provider.

## 12. Safety When Using KDF Objects in Multithreaded Applications

Java SE 25 documentation explicitly notes that `KDF` methods are not guaranteed thread-safe. Therefore:

- Do not hold a `KDF` instance in a singleton and call it concurrently from multiple requests without synchronization.
- You can create a separate instance per task/operation or protect access with synchronization if appropriate.
- `HKDFParameterSpec.Builder` is also not thread-safe; create a separate builder for each derivation.
- Built specs are immutable; however, you still need to manage the lifecycle of IKM, salt, and application byte arrays.
- Never log IKM, PRK, derived keys, secret bytes, or sensitive data in `info`.

The helper example in Section 6 uses a new builder for each derivation and invokes them sequentially on one KDF instance. If changing the helper to concurrent processing, change how the `KDF` instance is managed.

### Do Not Export Keys Unnecessarily

Prefer:

~~~java
SecretKey key = kdf.deriveKey("AES", spec);
cipher.init(Cipher.ENCRYPT_MODE, key, gcmSpec);
~~~

Avoid:

~~~java
byte[] rawKey = key.getEncoded();
~~~

`getEncoded()` may return `null` if the key is non-extractable. Even when a byte array is returned, copying secrets into multiple objects makes memory lifecycle hard to control. Use `deriveKey` to retain the result as a `SecretKey` when the target API accepts it.

## 13. Testing Key Separation and Reproducibility

Identical IKM, salt, algorithm, info, and length must produce identical results per the HKDF specification. Changing info to another purpose label must produce a different output with negligible collision probability.

In tests using a software provider, raw outputs can be verified with `deriveData`. Do not make raw key export a requirement for production/HSMs.

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfSeparationTest {

    private byte[] derive(
            byte[] ikm,
            byte[] salt,
            String info) throws GeneralSecurityException {

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info.getBytes(StandardCharsets.UTF_8), 32);

        return KDF.getInstance("HKDF-SHA256").deriveData(spec);
    }

    @Test
    void sameInputsReproduceSameOutputAndPurposeSeparatesKeys()
            throws GeneralSecurityException {

        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];

        // Fixed data solely for testing; production requires strong IKM.
        java.util.Arrays.fill(ikm, (byte) 0x41);
        java.util.Arrays.fill(salt, (byte) 0x25);

        byte[] encryption1 = derive(
                ikm, salt, "demo/v1/encryption/aes-256-gcm");
        byte[] encryption2 = derive(
                ikm, salt, "demo/v1/encryption/aes-256-gcm");
        byte[] webhook = derive(
                ikm, salt, "demo/v1/webhook/hmac-sha256");

        assertTrue(MessageDigest.isEqual(encryption1, encryption2));
        assertFalse(MessageDigest.isEqual(encryption1, webhook));

        java.util.Arrays.fill(encryption1, (byte) 0);
        java.util.Arrays.fill(encryption2, (byte) 0);
        java.util.Arrays.fill(webhook, (byte) 0);
        java.util.Arrays.fill(ikm, (byte) 0);
        java.util.Arrays.fill(salt, (byte) 0);
    }
}
~~~

The test demonstrates determinism and purpose separation. It **does not prove** the protocol design is secure, does not check IKM entropy quality, and does not replace a cryptographic review. Clearing byte arrays with `Arrays.fill` is best-effort; the JVM/provider may retain internal copies.

## 14. Common Errors and How to Handle Them

| Symptom | Cause | Check / Resolution |
|---|---|---|
| `NoSuchAlgorithmException: HKDF-SHA256` | Provider lacks the algorithm or JDK does not support the API | Verify JDK 25+, provider, and standard name |
| `NoSuchAlgorithmException` for `KDF` | Running an older JDK or wrong classpath/runtime | Check `java --version`, `javac --version`, and actual runtime |
| `InvalidAlgorithmParameterException` | Spec/length/parameters incompatible with provider | Check HKDF parameter spec, IKM, salt, length, and provider |
| Two services derive different keys | IKM, salt, info, algorithm, or length mismatch | Compare all protocol parameters and info encoding |
| Two purposes accidentally share the same key | Same IKM/salt/info/length used for both | Use separate info labels with namespace and version |
| Keys change on every run | IKM or salt newly generated without storing/sharing per protocol | Persist/share key material/salt metadata so both sides reproduce |
| Keys lost after restart | Root IKM or key version not managed persistently | Store master key in KMS/HSM and store non-secret version/salt |
| `getEncoded()` returns `null` | Key cannot be exported from provider/HSM | Pass `SecretKey` directly to Cipher/Mac or compatible API |
| KDF misbehaves under concurrent requests | Sharing a non-thread-safe KDF instance | Create separate instances or synchronize |
| HKDF used directly with passwords | Confusing HKDF with password hashing KDF | Use PBKDF2/Argon2id properly; do not expect HKDF to add entropy |
| HSM provider rejects IKM | Key type or KDF service does not support non-extractable keys | Check provider and `addIKM(SecretKey)` overload |
| Output too long | Exceeds HKDF limit of 255 × HashLen or wrong length selected | Choose length per target algorithm; verify RFC 5869 |
| Both sides use same info string but write it differently | Different charset, delimiter, or canonical encoding | Define exact byte encoding in the protocol |

### Checking Version and Provider

~~~bash
java --version
javac --version
~~~

A quick check program for KDF names can call:

~~~java
for (String algorithm : new String[] {
        "HKDF-SHA256", "HKDF-SHA384", "HKDF-SHA512"
}) {
    try {
        KDF kdf = KDF.getInstance(algorithm);
        System.out.println(algorithm + " -> available");
    } catch (java.security.NoSuchAlgorithmException ex) {
        System.out.println(algorithm + " -> unavailable");
    }
}
~~~

Results depend on providers in the runtime. If the production environment uses a FIPS provider or dedicated HSM, inspect the policies and algorithm list of that provider rather than assuming from a dev machine.

## 15. Practice Exercises and Checklist

### Exercise A — Separating Keys for Two Purposes

Use a 32-byte IKM and a 32-byte salt. Derive:

1. An AES-256 key with info `inventory/v1/encryption/aes-256-gcm`.
2. An HMAC-SHA256 key with info `inventory/v1/event-auth/hmac-sha256`.

Verify `getAlgorithm()` and use each key with `Cipher`/`Mac` for its intended purpose. Never print key bytes to the console.

### Exercise B — Changing Info and Observing Results

Keep IKM, salt, KDF algorithm, and output length constant. Run three times with info:

- `service/v1/client-to-server`
- `service/v1/server-to-client`
- `service/v2/client-to-server`

Explain why each purpose/version yields a distinct key and why both parties must agree on the exact byte encoding.

### Exercise C — Reproducing Keys After Restart

Store salt and key version alongside ciphertext metadata. Restart the program, load the same master key from the secret store, re-derive with the same info, and decrypt the test data. Demonstrate that only non-secret metadata needs to be stored alongside data while IKM must never be lost.

### Exercise D — Distinguishing HKDF from Password KDFs

A team wants to take a user password, call `HKDF-SHA256`, and create an AES key. Explain why this design is inappropriate, choose a password-based KDF, and identify the parameters that must be managed.

### Acceptance Checklist

- [ ] Running JDK 25 or newer; KDF API is official, no preview flags needed.
- [ ] IKM comes from a high-entropy secret source; never use passwords directly as IKM.
- [ ] Choose HKDF-SHA256/384/512 per compatibility requirements and cryptographic policy.
- [ ] Use salt per protocol; understand salt need not be secret and must be available to reproduce keys.
- [ ] Set distinct `info` per application, version, algorithm, and purpose.
- [ ] Choose length matching the target algorithm; stay within 255 × HashLen.
- [ ] Use `deriveKey` when a SecretKey is needed; do not export key bytes unnecessarily.
- [ ] Never share a KDF instance concurrently without synchronization.
- [ ] Never log IKM, PRK, derived keys, or sensitive information.
- [ ] Manage master keys, versions, salts, rotation, and access permissions through dedicated processes.
- [ ] Verify the actual provider supports the algorithm and keying material type in use.
- [ ] Have tests for reproducibility with identical parameters and separation when changing info.

## 16. Official References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): finalization of the KDF API in JDK 25.
- [Java SE 25 — KDF API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, provider selection, and thread safety.
- [Java SE 27 — KDF API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): confirms the API introduced in Java 25 is retained on newer JDKs.
- [Java SE 25 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, Extract-and-Expand, and HKDF parameters.
- [Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly`, `thenExpand`.
- [Java SE 25 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): HKDF-SHA256, HKDF-SHA384, and HKDF-SHA512 names.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): definition of Extract, Expand, salt, info, and length limits.
- [Oracle — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): overview of the KDF API and rationale for introducing it into JDK 25.

> **Remember:** Use HKDF to split multiple keys from high-entropy IKM. **Salt** assists Extract; **info** binds keys to application, version, and purpose. Same IKM/salt/info yields the same output; change info to separate purposes. HKDF is not a password hashing KDF and does not replace key management.
