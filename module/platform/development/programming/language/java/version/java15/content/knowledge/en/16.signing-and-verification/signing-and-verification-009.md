# InvalidKeyException and Unsupported Algorithm Errors When Signing and Verifying in Java 15+

## 1. Overview: Non-Existent Algorithm vs. Invalid Key

In the **Signing and Verification** section, Java applications must distinguish algorithm-selection errors from key-selection errors. The standard `java.security.Signature` (JCA) API requires the program to choose a **signature algorithm** and then supply a **private key** to sign or a **public key** to verify:

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
~~~

These are two illustrative snippets assuming the key variables are already declared. On Java 15 and later JDKs, **Ed25519/EdDSA** is an officially supported algorithm (JEP 339) and remains a valid choice in modern Java.

**The most important distinction:**

- **`NoSuchAlgorithmException`**: `getInstance(...)` could not find an implementation of the algorithm among the available providers for the requested service type. The problem occurs at the **algorithm selection** step.
- **`InvalidKeyException`**: the algorithm was selected, but a key passed to `initSign(...)` or `initVerify(...)` **cannot be used** with that algorithm and provider. The problem occurs at the **key initialization** step.

You cannot fix `NoSuchAlgorithmException` simply by passing a different key. Conversely, passing an RSA key into `Signature.getInstance("Ed25519")` **does not mean Java lacks Ed25519**: that is a key from the wrong algorithm family and triggers `InvalidKeyException`.

In this lesson, all examples use current Java SE APIs and a standalone runnable program on Java 17+, without using algorithms or APIs considered deprecated.

## 2. Standard Signing and Verification Workflow

~~~text
                     KeyPairGenerator("Ed25519")
                                 |
                          Generated KeyPair
                            /           \
                     PrivateKey        PublicKey
                         |                 |
Signer: Signature("Ed25519")       Verifier: Signature("Ed25519")
         initSign(privateKey)                initVerify(publicKey)
         update(messageBytes)                update(messageBytes)
         sign() -> signature byte[]          verify(signatureBytes) -> boolean
~~~

Each method has a distinct responsibility:

| API | Function | Error to Distinguish |
| --- | --- | --- |
| `KeyPairGenerator.getInstance("Ed25519")` | Finds key-generation service by algorithm | `NoSuchAlgorithmException` if no implementation exists |
| `KeyPairGenerator.generateKeyPair()` | Generates `PrivateKey` and `PublicKey` as a pair | Specific implementation/provider error if key generation fails |
| `Signature.getInstance("Ed25519")` | Finds signature service | `NoSuchAlgorithmException` if no implementation exists |
| `Signature.initSign(privateKey)` | Selects signing mode and validates private key | `InvalidKeyException` for an unusable key |
| `Signature.initVerify(publicKey)` | Selects verification mode and validates public key | `InvalidKeyException` for an unusable key |
| `Signature.update(byte[])` | Supplies message bytes | `SignatureException` if operation state is invalid |
| `Signature.sign()` | Outputs binary signature | `SignatureException` when signing cannot complete |
| `Signature.verify(byte[])` | Checks signature over supplied data | `true`, `false`, or `SignatureException` depending on scenario |

**`Signature` is a stateful object.** Do not use an uninitialized instance to call `update`; do not treat `initSign` as equivalent to `initVerify`. Each signing/verification operation should use a properly initialized instance and never share state arbitrarily across threads.

### Signed Data Is `byte[]`, Not an Abstract String Concept

~~~java
byte[] data = "Đơn hàng 42".getBytes(StandardCharsets.UTF_8);
~~~

The verifying side must use **the exact bytes that were signed**. Changing `42` to `43` invalidates the signature even when the key is right. Likewise, CRLF differs from LF, Unicode NFC differs from NFD, and differently serialized JSON can yield different byte sequences. Do not lump data verification errors into key errors.

## 3. When Does `InvalidKeyException` Occur?

### 3.1. An RSA Key Cannot Be Used with the Ed25519 Algorithm

~~~java
KeyPairGenerator rsaGen = KeyPairGenerator.getInstance("RSA");
rsaGen.initialize(2048);
KeyPair rsa = rsaGen.generateKeyPair();

Signature edSigner = Signature.getInstance("Ed25519");
edSigner.initSign(rsa.getPrivate()); // InvalidKeyException
~~~

Or:

~~~java
Signature edVerifier = Signature.getInstance("Ed25519");
edVerifier.initVerify(rsa.getPublic()); // InvalidKeyException
~~~

In both examples, **Ed25519 is available**, yet an RSA key does not match Ed25519 signing and verification. In the complete program below, the corresponding tested scenarios are `rsaPrivateRejected` and `rsaPublicRejected`.

Other reasons a provider may reject a key include unsupported formats, key parameters, or incompatible provider policies. Different providers may produce different `getMessage()` text; do not assert that every `InvalidKeyException` shares the exact same message or underlying technical cause.

**Distinguishing compile-time errors from runtime errors:** `initSign` takes a `PrivateKey` parameter; passing a variable statically typed only as `PublicKey` to `initSign(...)` usually **fails to compile** due to parameter type mismatch. That is not a case where Java runs and throws `InvalidKeyException`. To test `InvalidKeyException`, pass **the right Java type per the method signature** that is cryptographically incompatible, such as an RSA `PrivateKey` to an Ed25519 signer.

### 3.2. A Public Key of the Same Algorithm from a Different Pair: Usually Does Not Throw `InvalidKeyException`

Suppose a message is signed with Ed25519 private key A, while the recipient uses a **valid Ed25519 public key B**. `initVerify(publicKeyB)` can succeed because the key has a valid format and algorithm. However, `verify(signatureBytes)` over the original message still returns `false` because key B does not belong to the same pair as the signing key.

| Case | Expected Result |
| --- | --- |
| RSA key in `Signature("Ed25519")` | Rejected immediately during `initSign`/`initVerify` with `InvalidKeyException` |
| Matching Ed25519 public key from the signing pair | `initVerify` succeeds, `verify` returns `true` |
| Valid Ed25519 public key from a different pair | `initVerify` usually succeeds, `verify` returns `false` |
| Valid Ed25519 private key signs a message, verified against message modified by one byte | `initVerify` succeeds with the right public key, `verify` returns `false` |

Therefore, **`false` from `verify` does not automatically prove a malformed key**. It may come from the wrong paired public key, modified message, invalid signature, or algorithm/protocol mismatch.

### 3.3. Where to Check Keys?

- `key.getAlgorithm()` gives an indication of the key's algorithm, yet **is not enough to confirm a provider will accept the key**.
- `KeyFactory` and `KeyStore` help manage or reconstruct keys in supported formats. A successfully reconstructed key does not yet guarantee the application **trusts the identity** bound to that key.
- When using an HSM/KMS or specialized provider, keys may be non-exportable and carry usage restrictions. Pay attention to provider configuration, key type, and system policy.
- Never print private keys in logs for debugging. Logging the algorithm name, a non-sensitive key identifier, the failing API step, and the exception type is a safer approach.

## 4. When Does `NoSuchAlgorithmException` Occur?

### 4.1. Signature Algorithm Not Found

~~~java
Signature.getInstance("NOT_A_REAL_SIGNATURE_2026");
// NoSuchAlgorithmException
~~~

`Signature.getInstance(...)` searches for a provider offering a **Signature service** with the requested algorithm name. The name in the example above is intentionally not a standard algorithm.

If `Signature.getInstance("Ed25519")` fails in a deployment environment, inspect the JDK, installed and enabled providers, algorithm name, and configuration policy. **Never automatically downgrade to a weak algorithm** just to stop throwing the exception; doing so creates an *algorithm downgrade* risk or breaks protocol compatibility.

### 4.2. Algorithm Names Are Also Bound to the JCA Service Type

~~~java
KeyPairGenerator.getInstance("NOT_A_REAL_KEYGEN_2026");
// NoSuchAlgorithmException
~~~

Do not infer that an algorithm name available in one service is available in every JCA service. Signatures, key generation, `KeyFactory`, `Cipher`, and other services have separate provider registrations. Likewise, `Signature.getInstance("Ed25519")` does not check the validity of **a specific key** until `initSign`/`initVerify` is called.

### 4.3. `NoSuchProviderException` vs. `NoSuchAlgorithmException`

~~~java
Signature.getInstance("Ed25519", "NOT_A_REAL_PROVIDER_2026");
// NoSuchProviderException
~~~

With the overload taking a **provider name**, if that provider does not exist, Java throws `NoSuchProviderException`. If the provider **does exist** yet does not supply the requested signature algorithm, the result is `NoSuchAlgorithmException`.

| Request | JCA State | Error |
| --- | --- | --- |
| `getInstance("Ed25519")` | No provider implements the Ed25519 Signature service | `NoSuchAlgorithmException` |
| `getInstance("Ed25519", "MissingProvider")` | No provider exists with the requested name | `NoSuchProviderException` |
| `getInstance("Ed25519", "InstalledProvider")` | Provider exists yet lacks the Ed25519 Signature service | `NoSuchAlgorithmException` |
| `getInstance("Ed25519")` | A supporting provider exists | Succeeds; **key has not been checked yet** |

Do not hard-code provider names without a concrete deployment requirement. When pinning a provider is necessary, verify that configuration is present in the real runtime environment.

## 5. Do Not Confuse Key Errors with Key Specifications, Parameters, or Signatures

### `InvalidKeySpecException` During Key Reconstruction

`KeyFactory.getInstance("Ed25519").generatePublic(...)` accepts a compatible `KeySpec`. For public keys exported via `getEncoded()`, the standard choice is usually `X509EncodedKeySpec` corresponding to **SubjectPublicKeyInfo (SPKI)**:

~~~java
String encoded = Base64.getEncoder()
        .encodeToString(publicKey.getEncoded());

byte[] transmittedBytes = Base64.getDecoder().decode(encoded);
PublicKey decoded = KeyFactory.getInstance("Ed25519")
        .generatePublic(new X509EncodedKeySpec(transmittedBytes));
~~~

This is an illustrative example; `publicKey` is assumed to be an exportable Ed25519 public key. `X509EncodedKeySpec` requires full SPKI bytes, **not just the 32 raw bytes of an Ed25519 public key**. If structurally invalid bytes are supplied, `generatePublic` throws **`InvalidKeySpecException`**. Once you have a `PublicKey`, `Signature.initVerify` can still throw **`InvalidKeyException`** if the key cannot be used for verification.

Processing chain table:

| Step | Input Data | Common Error |
| --- | --- | --- |
| `Base64.getDecoder().decode(text)` | Base64 text | `IllegalArgumentException` if Base64 syntax is invalid |
| `KeyFactory.generatePublic(X509EncodedKeySpec)` | Bytes representing SPKI | `InvalidKeySpecException` if spec/encoding is invalid |
| `Signature.initVerify(publicKey)` | Key object | `InvalidKeyException` if key is rejected by provider |
| `Signature.verify(signatureBytes)` | Signature bytes over supplied data | `false` or `SignatureException` depending on outcome/processing |

**Security:** Base64 **does not authenticate key origin**. If an attacker can send a forged message, signature, and public key and the application blindly trusts that public key, `verify` returning `true` does not establish identity. A mechanism to supply and verify trusted public keys is required (certificates, pinned keys, authenticated key stores, etc.).

### `InvalidAlgorithmParameterException` Does Not Mean a Missing Algorithm

Some APIs accept algorithm parameters such as `AlgorithmParameterSpec`. When the algorithm exists yet the **parameters are invalid**, those APIs can throw `InvalidAlgorithmParameterException`. Do not misdiagnose this as `NoSuchAlgorithmException` simply because the name contains "Algorithm."

### `SignatureException` on Wrong State or Corrupted Signature

`Signature` requires `initSign` or `initVerify` before `update` and `sign`/`verify`. Calling in the wrong order can raise `SignatureException`. Likewise, a signature with invalid length/encoding can lead to `SignatureException` instead of `false`.

In tests with the JDK 24 Ed25519 provider, a signature of **only three bytes** was rejected by `Signature.verify` with `SignatureException`. Another provider may report differently on certain malformed inputs; business logic must **reject both `false` results and unprocessable signatures**, never treating an error as success.

## 6. Java 17+ Program Checking Exact Exception Types

The following program uses one valid Ed25519 key pair and one RSA key pair (RSA is only for testing wrong-algorithm keys). The `expect` helper asserts the **exact exception type**; if no exception or the wrong type occurs, it throws `AssertionError`.

Create the file **`SigningErrorDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.NoSuchProviderException;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

public class SigningErrorDemo {
    private static int passed = 0;

    @FunctionalInterface
    interface CheckedAction { void run() throws Exception; }

    private static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError(label);
        passed++;
        System.out.println(label + "=PASS");
    }

    private static void expect(String label,
            Class<? extends Exception> expected, CheckedAction action) throws Exception {
        try {
            action.run();
        } catch (Exception ex) {
            if (!expected.isInstance(ex)) {
                throw new AssertionError(label + ": unexpected " + ex.getClass().getName(), ex);
            }
            passed++;
            System.out.println(label + "=" + expected.getSimpleName());
            return;
        }
        throw new AssertionError(label + ": expected " + expected.getSimpleName());
    }

    private static boolean verify(byte[] data, byte[] signature, PublicKey publicKey)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(data);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        byte[] data = "Đơn hàng 42".getBytes(StandardCharsets.UTF_8);
        KeyPairGenerator edGenerator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair ed = edGenerator.generateKeyPair();

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(ed.getPrivate());
        signer.update(data);
        byte[] signature = signer.sign();

        check("validSignature", verify(data, signature, ed.getPublic()));
        byte[] changed = "Đơn hàng 43".getBytes(StandardCharsets.UTF_8);
        check("changedMessageRejected", !verify(changed, signature, ed.getPublic()));
        check("otherEdKeyRejected", !verify(data, signature,
                edGenerator.generateKeyPair().getPublic()));

        String encodedPublic = Base64.getEncoder().encodeToString(ed.getPublic().getEncoded());
        PublicKey decodedPublic = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(Base64.getDecoder().decode(encodedPublic)));
        check("decodedPublicKeyWorks", verify(data, signature, decodedPublic));

        KeyPairGenerator rsaGen = KeyPairGenerator.getInstance("RSA");
        rsaGen.initialize(2048);
        KeyPair rsa = rsaGen.generateKeyPair();

        expect("rsaPrivateRejected", InvalidKeyException.class, () -> {
            Signature wrong = Signature.getInstance("Ed25519");
            wrong.initSign(rsa.getPrivate());
        });
        expect("rsaPublicRejected", InvalidKeyException.class, () -> {
            Signature wrong = Signature.getInstance("Ed25519");
            wrong.initVerify(rsa.getPublic());
        });
        expect("missingSignatureAlgorithm", NoSuchAlgorithmException.class,
                () -> Signature.getInstance("NOT_A_REAL_SIGNATURE_2026"));
        expect("missingKeyGeneratorAlgorithm", NoSuchAlgorithmException.class,
                () -> KeyPairGenerator.getInstance("NOT_A_REAL_KEYGEN_2026"));
        expect("missingProvider", NoSuchProviderException.class,
                () -> Signature.getInstance("Ed25519", "NOT_A_REAL_PROVIDER_2026"));
        expect("badPublicKeyEncoding", InvalidKeySpecException.class,
                () -> KeyFactory.getInstance("Ed25519")
                        .generatePublic(new X509EncodedKeySpec(new byte[]{1, 2, 3})));
        expect("updateBeforeInit", SignatureException.class, () -> {
            Signature state = Signature.getInstance("Ed25519");
            state.update(data);
        });
        expect("malformedSignatureLength", SignatureException.class, () -> {
            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(ed.getPublic());
            verifier.update(data);
            verifier.verify(new byte[]{1, 2, 3});
        });

        System.out.println("TOTAL_PASS=" + passed);
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 SigningErrorDemo.java
java SigningErrorDemo
~~~

**Exact stdout** (tested on JDK 24 after compiling with `--release 17`):

~~~text
validSignature=PASS
changedMessageRejected=PASS
otherEdKeyRejected=PASS
decodedPublicKeyWorks=PASS
rsaPrivateRejected=InvalidKeyException
rsaPublicRejected=InvalidKeyException
missingSignatureAlgorithm=NoSuchAlgorithmException
missingKeyGeneratorAlgorithm=NoSuchAlgorithmException
missingProvider=NoSuchProviderException
badPublicKeyEncoding=InvalidKeySpecException
updateBeforeInit=SignatureException
malformedSignatureLength=SignatureException
TOTAL_PASS=12
~~~

### Meaning of Each Test Case

1. **`validSignature`:** matching private and public keys; Ed25519 signs and verifies successfully.
2. **`changedMessageRejected`:** changing only the data from `42` to `43` while keeping the signature causes verification to be rejected.
3. **`otherEdKeyRejected`:** a valid Ed25519 public key from another key pair cannot verify the signature.
4. **`decodedPublicKeyWorks`:** the public key's SPKI byte array, after Base64 transport and reconstruction via `KeyFactory`, still verifies properly.
5. **`rsaPrivateRejected`:** Ed25519 `initSign` rejects an RSA private key with `InvalidKeyException`.
6. **`rsaPublicRejected`:** Ed25519 `initVerify` rejects an RSA public key with `InvalidKeyException`.
7. **`missingSignatureAlgorithm`:** `Signature.getInstance` with a fake algorithm throws `NoSuchAlgorithmException`.
8. **`missingKeyGeneratorAlgorithm`:** `KeyPairGenerator.getInstance` with a fake algorithm also throws `NoSuchAlgorithmException`.
9. **`missingProvider`:** specifying a non-existent provider throws `NoSuchProviderException`.
10. **`badPublicKeyEncoding`:** bytes that are not valid Ed25519 SPKI throw `InvalidKeySpecException` during key reconstruction.
11. **`updateBeforeInit`:** calling `Signature.update` before `initSign`/`initVerify` throws `SignatureException`.
12. **`malformedSignatureLength`:** an Ed25519 signature of invalid length is rejected by the provider with `SignatureException`.

The program intentionally **does not print private keys or random signatures**, and does not depend on `-ea`, so expected results can be inspected visually. With a different provider, some error messages/details on invalid binary inputs may vary; run the exercise on **the project's target JDK/provider**.

## 7. Diagnose by API Step, Not by Guessing

When a cryptographic error occurs, trace in order:

| Step | Question | Action |
| --- | --- | --- |
| **1. Algorithm selection** | Did `Signature.getInstance(algorithm)` throw `NoSuchAlgorithmException`? | Check service type, standard algorithm name, registered providers, JDK, and security policy. |
| **2. Provider selection** | Did the provider overload throw `NoSuchProviderException`? | Check provider name and installation/registration; never assume a provider always exists. |
| **3. Key decoding** | Did `KeyFactory.generatePublic` throw `InvalidKeySpecException`? | Check Base64, SPKI, and byte formatting before constructing the key. |
| **4. Key initialization** | Did `initSign`/`initVerify` throw `InvalidKeyException`? | Check key type, algorithm, provider, and key usage conditions. |
| **5. Data processing** | Did `update`/`verify` throw `SignatureException`? | Check initialized mode, signature structure, update sequence, and provider. |
| **6. Signature mismatch** | Did `verify` return `false`? | Compare signed/verified `byte[]`, trusted public key, key version, and protocol; **reject** the message. |

An error-handling branch (illustrative snippet only, not a standalone file):

~~~java
try {
    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(trustedPublicKey);
    verifier.update(payloadBytes);
    boolean accepted = verifier.verify(signatureBytes);
    // accepted=false: reject the message.
} catch (NoSuchAlgorithmException ex) {
    // Runtime does not provide the requested signature algorithm.
} catch (InvalidKeyException ex) {
    // Public key cannot be used for the algorithm and provider.
} catch (SignatureException ex) {
    // Invalid state/signature format or signature processing error.
}
~~~

This snippet assumes `trustedPublicKey`, `payloadBytes`, and `signatureBytes` already exist. In real applications, handle errors explicitly per error policy (reject, log safely, raise operational alerts); **never default to accepting the request in any catch branch**.

## 8. Security Rules and Common Mistakes

- **Never fall back to a weaker algorithm because of `NoSuchAlgorithmException`.** Algorithms must be negotiated in the protocol and permitted by policy; "trying alternatives until something runs" causes downgrade vulnerabilities.
- **Do not treat `InvalidKeyException` as a sign of signature forgery.** That error belongs to the key-initialization phase. Forged signatures are normally rejected by `verify` against properly configured payload/public keys.
- **Never trust a sender-declared public key without authenticating its origin.** Successfully verifying a signature with an attacker-supplied public key does not bind the signature to a trusted identity.
- **Do not confuse SPKI with raw key bytes.** `X509EncodedKeySpec` requires the format specified by the API documentation; Base64 only converts bytes to text.
- **Do not use ambiguous `String.getBytes()` when signing text.** Specify UTF-8 or the protocol's byte standard. Unicode normalization, JSON serialization, and line endings can all alter the signed bytes.
- **Never share a single `Signature` instance arbitrarily across threads.** Instances are stateful; each signing/verification task needs its own lifecycle management.
- **Never log secret keys for investigation.** Algorithm, provider, a non-sensitive key identifier, operation name, and exception type are usually sufficient; avoid exposing private keys or sensitive data.
- **Do not treat `SignatureException` as identical to `false` across every system.** Both lead to rejecting verification, yet their operational root causes differ; classify them to investigate accurately.
- **Never automatically switch algorithms based on `key.getAlgorithm()` sent by a client.** The protocol must define allowed algorithms and manage matching public keys/algorithms from trusted sources.

### Common Misconceptions and Short Fixes

| Misconception | Correct Understanding |
| --- | --- |
| `NoSuchAlgorithmException` occurs because Ed25519 rejects an RSA key | A wrong-family key causes `InvalidKeyException` in `initSign`/`initVerify`, **not a missing algorithm**. |
| An Ed25519 public key from another pair must throw `InvalidKeyException` | It can still be a valid key; `verify` will simply fail to match the signature. |
| Missing provider and missing algorithm are the same error | `NoSuchProviderException` and `NoSuchAlgorithmException` are distinct. |
| Bad `X509EncodedKeySpec` bytes must immediately throw `InvalidKeyException` | `KeyFactory.generatePublic` normally throws `InvalidKeySpecException` at the key-building step. |
| `Signature.getInstance` succeeding means the entire signing operation is valid | Keys are only checked during `initSign`/`initVerify`, and data/signatures are processed afterward. |
| Calling `verify` when uninitialized causes no issue | May throw `SignatureException` due to invalid state. |
| When a modern algorithm is missing, arbitrarily pick MD5/SHA-1 instead | No; fix the provider or update the protocol in a controlled way. |
| Base64 is enough security for transmitting signatures and public keys | Base64 only encodes representation; you still need public-key authentication and channel/payload protection as required. |

## 9. Practical Checklist and Official Documentation

Before finalizing a signing/verification flow:

1. Specify the exact **algorithm/service** that must be supported.
2. Check the runtime/provider; never silently downgrade algorithms.
3. Load keys in the **right format and kind** (public/private).
4. Use `initSign` or `initVerify` for its intended purpose; handle `InvalidKeyException` separately from algorithm-lookup errors.
5. Canonicalize/format **signed bytes** per protocol without modifying payload bytes during verification.
6. Verify with a **trusted** public key, not merely one sharing the algorithm name.
7. Reject wrong and malformed signatures; log the appropriate error type for investigation.
8. Test cases for **RSA key in Ed25519, wrong-pair Ed25519 key, fake algorithm, fake provider, bad SPKI, invalid state calls**, in addition to the happy path.

**Currently applicable documentation:**

- [Java SE 26 — `Signature` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html) — `getInstance`, `initSign`, `initVerify`, `update`, `sign`, and `verify`.
- [Java SE 26 — `InvalidKeyException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/InvalidKeyException.html) — key unsuitable for the cryptographic operation.
- [Java SE 26 — `NoSuchAlgorithmException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/NoSuchAlgorithmException.html) — algorithm/service unavailable.
- [Java SE 26 — `NoSuchProviderException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/NoSuchProviderException.html) — requested provider missing.
- [Java SE 26 — `KeyFactory` and `X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyFactory.html) — reconstructing key objects and distinguishing `InvalidKeySpecException`.
- [Java SE 26 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html) — standard `Ed25519` name for the corresponding services.
- [JEP 339 — EdDSA](https://openjdk.org/jeps/339) — official Ed25519 support since Java 15.

**Conclusion:** `NoSuchAlgorithmException` identifies a **missing algorithm implementation**, while `InvalidKeyException` indicates the **key cannot be used for the chosen operation**. `NoSuchProviderException`, `InvalidKeySpecException`, `SignatureException`, and `verify(false)` reflect other failure layers that must be handled separately to keep the system accurate and secure.
