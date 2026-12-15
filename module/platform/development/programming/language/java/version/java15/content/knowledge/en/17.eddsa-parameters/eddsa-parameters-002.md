# Pure, Prehash, and Context Modes of EdDSA in Java 15+

## 1. Objectives and Scope

EdDSA (*Edwards-Curve Digital Signature Algorithm*) is a family of **digital signature** algorithms over Edwards curves. Java 15 introduced EdDSA into the Java Cryptography Architecture (JCA) per RFC 8032; Java 17+ continues to provide official APIs such as `Signature`, `KeyPairGenerator`, and `java.security.spec.EdDSAParameterSpec`.

This lesson distinguishes three easily confused concepts:

- **Pure mode:** the signature is computed directly according to the EdDSA procedure of the selected variant, without enabling *prehash*.
- **Prehash (ph):** the message is hashed using the mechanism defined **inside the EdDSA ph algorithm**, then signed according to the prehash variant with its own domain separation mechanism.
- **Context:** an optional byte array decided by the protocol and attached to the signing/verification operation for **domain separation**.

`EdDSAParameterSpec` lets you configure two pieces of information: `prehash` (boolean) and `context` (a byte array that may be absent). Combined with the algorithm name Ed25519/Ed448, this information selects one of the RFC 8032 variants.

**Key point:** signer and verifier must agree on **the same algorithm, matching keys, message, prehash mode, and context**. Changing the context or mode can cause `Signature.verify(...)` to return `false` even when using the right public key.

These features remain supported in modern JDKs; this lesson does not use legacy APIs or preview options.

## 2. The Five Variants in RFC 8032

RFC 8032 describes the variants `Ed25519`, `Ed25519ctx`, `Ed25519ph`, `Ed448`, and `Ed448ph`. They are not five completely separate `KeyPairGenerator` types: keys are generated on the **Ed25519** or **Ed448** curve, while the signing mode is chosen via the **Signature algorithm and EdDSAParameterSpec**.

| RFC 8032 Variant | Curve | Prehash? | Context | Meaning |
| --- | --- | --- | --- | --- |
| **Ed25519** (pure) | Ed25519 | `false` | **Not provided** | Standard Ed25519 signing form |
| **Ed25519ctx** | Ed25519 | `false` | **Provided** | Ed25519 with domain separation via context |
| **Ed25519ph** | Ed25519 | `true` | Absent or present | Ed25519 using the RFC 8032 SHA-512 prehash step |
| **Ed448** (pure) | Ed448 | `false` | May be empty or non-empty | Ed448 includes a context mechanism directly in its definition |
| **Ed448ph** | Ed448 | `true` | May be empty or non-empty | Ed448 using RFC 8032 SHAKE256 prehash |

The names `"Ed25519"` and `"Ed448"` are the JCA algorithm names used in `Signature.getInstance(...)`. **Do not assume `Signature.getInstance("Ed25519ph")` is a portable name**: the standard API uses `Signature.getInstance("Ed25519")` followed by `setParameter(new EdDSAParameterSpec(true))` to request prehash.

### 2.1. Pure Ed25519 Differs from Ed25519ctx Even with a 0-Byte Context

On Ed25519, Java distinguishes:

```java
EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
EdDSAParameterSpec contextProvidedButEmpty =
        new EdDSAParameterSpec(false, new byte[0]);
```

- The one-parameter constructor **does not provide a context** (`getContext().isEmpty()`).
- The two-parameter constructor **provides a context**, even `new byte[0]` (`getContext().isPresent()` is `true`).
- With Ed25519 and the tested JDK provider, pure Ed25519 and Ed25519ctx with an empty context produce **different** signatures because their domain separation rules differ.

RFC 8032 recommends **not using an empty context for Ed25519ctx** when possible; if domain separation is needed, set a specific, meaningful, and stable context. In particular, **do not automatically convert `null`/absent into an empty array** in Ed25519 configuration code.

For Ed448, context is part of the standard signing operation even when empty; on the tested JDK, `new EdDSAParameterSpec(false)` and `new EdDSAParameterSpec(false, new byte[0])` produce identical signatures with the same key/message. Still, explicitly choose a context policy and test compatibility with partner systems.

## 3. `EdDSAParameterSpec`: Official API Since Java 15

Full name: `java.security.spec.EdDSAParameterSpec`. This class implements `AlgorithmParameterSpec` and has two primary constructors:

```java
new EdDSAParameterSpec(boolean prehash);
new EdDSAParameterSpec(boolean prehash, byte[] context);
```

Configuration accessor methods:

```java
boolean isPrehash();
Optional<byte[]> getContext();
```

| Configuration | Meaning |
| --- | --- |
| `new EdDSAParameterSpec(false)` | No prehash; context **absent** |
| `new EdDSAParameterSpec(true)` | Uses prehash; context **absent** |
| `new EdDSAParameterSpec(false, context)` | No prehash; **has context** |
| `new EdDSAParameterSpec(true, context)` | Uses prehash; **has context** |
| `spec.isPrehash()` | Checks the prehash flag |
| `spec.getContext()` | `Optional<byte[]>`, present when context was supplied |

**Maximum context length is 255 bytes**, not 255 Unicode characters. The context constructor throws `NullPointerException` if the array is `null` and `InvalidParameterException` if it exceeds 255 bytes.

```java
byte[] context = "order-v1".getBytes(java.nio.charset.StandardCharsets.UTF_8);
EdDSAParameterSpec p = new EdDSAParameterSpec(false, context);

System.out.println(p.isPrehash());            // false
System.out.println(p.getContext().isPresent()); // true
```

This is a snippet to place inside a method; the full program is in section 7. The constructor **copies the context data**, and `getContext()` returns a copy when context is present, preventing accidental configuration changes through external array references. Still, design context as a **business-immutable configuration value**.

## 4. Pure Mode: When Should It Be Used?

For the common choice of **pure Ed25519**:

```java
Signature signature = Signature.getInstance("Ed25519");
signature.initSign(privateKey);
signature.setParameter(new EdDSAParameterSpec(false));
signature.update(message);
byte[] signed = signature.sign();
```

This snippet is an illustration inside a method with variables already defined and `GeneralSecurityException` handled.

With an appropriate provider, standard Ed25519 is also the default mode when no `EdDSAParameterSpec` is passed. However, **explicitly declaring it** where protocol adherence and version testing are needed makes the code's intent clear.

Pure mode **does not mean the algorithm uses no hash function**: Ed25519 in RFC 8032 still uses SHA-512 internally when creating signatures. "No prehash" only means the message **is not transformed by the ph mode's separate PH(M) step** before entering the EdDSA procedure.

Do not change `"Ed25519"` to `"X25519"` when encountering errors: X25519 belongs to **key agreement**, not EdDSA signatures.

## 5. Prehash Mode: `Ed25519ph` and `Ed448ph`

Prehash is a **separately standardized variant**, not simply the application hashing the message itself and signing the digest with pure EdDSA.

- **Ed25519ph:** uses the **SHA-512(M)** prehash step producing a 64-byte digest and uses Ed25519ph's domain separation mechanism.
- **Ed448ph:** uses the **SHAKE256(M, 64 bytes)** prehash step and Ed448ph's domain separation mechanism.

How to instruct Java to perform standard-compliant prehash:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.setParameter(new EdDSAParameterSpec(true));
signer.update(message); // Pass the original message, DO NOT pre-hash with SHA-512 yourself.
byte[] signatureBytes = signer.sign();
```

**Do not do the following if the protocol requires Ed25519ph:**

```java
// Wrong with respect to Ed25519ph algorithmic equivalence:
byte[] digest = java.security.MessageDigest.getInstance("SHA-512")
        .digest(message);
Signature pureSigner = Signature.getInstance("Ed25519");
pureSigner.initSign(privateKey);
pureSigner.update(digest);
byte[] notEd25519ph = pureSigner.sign();
```

The second snippet uses pure Ed25519 to sign **a digest**, which **does not produce the same signature** as Ed25519ph: domain separation and the ph procedure differ. This is only a counterexample and should not be used in production.

**When should prehash be chosen?** When an interoperating protocol or system specification **explicitly requires the `ph` variant**. Do not treat prehash as a mandatory "security upgrade," and do not enable it merely because a message is long. If both sides use pure Ed25519 and there is no new interop requirement, enabling `prehash=true` will produce incompatible signatures.

## 6. Context: Domain Separation, Not a Secret

Context is a byte array fed into the signing/verification mechanism to prevent a signature intended for **one purpose or usage domain** from being mistaken for another purpose.

For example: the same key pair is used by a system across two flows `invoice-v1` and `approval-v1`. Instead of merely signing the same payload string, the protocol can require domain separation:

```java
byte[] context = "invoice-v1"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

EdDSAParameterSpec invoiceMode = new EdDSAParameterSpec(false, context);
```

Signer and verifier must use the **exact same context byte sequence**, including letter case, Unicode characters, and encoding.

**Context is not:**

- A password, secret key, or secret nonce.
- A certificate of the signer's identity.
- A replacement for public key authentication, authorization, replay protection, or protocol version management.
- A metadata field automatically embedded in the signature: an EdDSA signature **does not carry the context inside itself** for the recipient to guess.

Therefore, the application must **define the context in the protocol or transmit it via suitably protected metadata**; if the verifier selects the wrong context, the signature will be invalid. Domain separation is helpful, but it does not replace using separate keys when stronger isolation is required.

### 6.1. The 255-Byte Limit and UTF-8

Example using a Unicode string as context:

```java
byte[] context = "tài liệu-v1"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

The UTF-8 byte count can exceed the character count; check `context.length <= 255`, not just `String.length()`. Avoid having two systems convert encodings differently, apply different Unicode normalizations, or silently truncate context when it exceeds the limit.

### 6.2. Why Does `getContext().isEmpty()` Differ from Length 0?

`EdDSAParameterSpec.getContext()` is an `Optional<byte[]>`. `Optional.empty()` means **no context provided**; `Optional.of(new byte[0])` means **a 0-byte context was provided**. This distinction particularly affects pure Ed25519 versus Ed25519ctx.

Do not use `spec.getContext().orElse(new byte[0])` to decide between pure/ctx: it destroys the "absent" information that the API deliberately preserves.

## 7. Runnable Java 17+ Program: Comparing Pure, Context, and Prehash

The example uses the **same key pair** for all three variants of each curve to clearly show that changing parameters is enough to change the signature. The program does not print private keys or key-dependent random signature bytes; it prints only deterministically verifiable booleans.

Create the file **`EdDSAParametersDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.InvalidParameterException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class EdDSAParametersDemo {
    private static final byte[] MESSAGE = "signed message"
            .getBytes(StandardCharsets.UTF_8);
    private static final byte[] CONTEXT = "document-v1"
            .getBytes(StandardCharsets.UTF_8);

    static byte[] sign(String algorithm, PrivateKey privateKey,
            EdDSAParameterSpec params) throws GeneralSecurityException {
        Signature signature = Signature.getInstance(algorithm);
        signature.initSign(privateKey);
        signature.setParameter(params);
        signature.update(MESSAGE);
        return signature.sign();
    }

    static boolean verify(String algorithm, PublicKey publicKey,
            EdDSAParameterSpec params, byte[] signatureBytes)
            throws GeneralSecurityException {
        Signature signature = Signature.getInstance(algorithm);
        signature.initVerify(publicKey);
        signature.setParameter(params);
        signature.update(MESSAGE);
        return signature.verify(signatureBytes);
    }

    static void exercise(String algorithm) throws GeneralSecurityException {
        KeyPair keys = KeyPairGenerator.getInstance(algorithm).generateKeyPair();
        EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
        EdDSAParameterSpec context = new EdDSAParameterSpec(false, CONTEXT);
        EdDSAParameterSpec prehash = new EdDSAParameterSpec(true, CONTEXT);

        byte[] pureSig = sign(algorithm, keys.getPrivate(), pure);
        byte[] contextSig = sign(algorithm, keys.getPrivate(), context);
        byte[] prehashSig = sign(algorithm, keys.getPrivate(), prehash);

        System.out.println(algorithm + ": pure="
                + verify(algorithm, keys.getPublic(), pure, pureSig)
                + " ctx="
                + verify(algorithm, keys.getPublic(), context, contextSig)
                + " ph="
                + verify(algorithm, keys.getPublic(), prehash, prehashSig));

        System.out.println(algorithm + ": mismatchContext="
                + verify(algorithm, keys.getPublic(),
                    new EdDSAParameterSpec(false,
                        "other".getBytes(StandardCharsets.UTF_8)),
                    contextSig)
                + " mismatchPrehash="
                + verify(algorithm, keys.getPublic(), context, prehashSig)
                + " pureEqualsContext="
                + Arrays.equals(pureSig, contextSig));
    }

    public static void main(String[] args) throws GeneralSecurityException {
        exercise("Ed25519");
        exercise("Ed448");

        EdDSAParameterSpec absent = new EdDSAParameterSpec(false);
        EdDSAParameterSpec empty =
                new EdDSAParameterSpec(false, new byte[0]);
        System.out.println("contextAbsent=" + absent.getContext().isEmpty());
        System.out.println("contextPresentEmpty="
                + empty.getContext().isPresent());
        System.out.println("prehashFlag="
                + new EdDSAParameterSpec(true).isPrehash());

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("oversize=accepted");
        } catch (InvalidParameterException ex) {
            System.out.println("oversize=rejected");
        }
    }
}
```

Compile and run on JDK 17 or newer (using `--release 17` to verify language and API level):

```bash
javac --release 17 EdDSAParametersDemo.java
java EdDSAParametersDemo
```

**Exact stdout**, verified on JDK 24 with source compiled using `--release 17`:

```text
Ed25519: pure=true ctx=true ph=true
Ed25519: mismatchContext=false mismatchPrehash=false pureEqualsContext=false
Ed448: pure=true ctx=true ph=true
Ed448: mismatchContext=false mismatchPrehash=false pureEqualsContext=false
contextAbsent=true
contextPresentEmpty=true
prehashFlag=true
oversize=rejected
```

### 7.1. Explanation of Each Output Line

1. **`pure=true ctx=true ph=true`**: when signer and verifier use the same curve, matching public/private keys, same message, prehash flag, and context, all three modes sign and verify successfully.
2. **`mismatchContext=false`**: same signature and same key, but the context changes from `document-v1` to `other`, so the signature is invalid under the new usage domain.
3. **`mismatchPrehash=false`**: a signature created with `prehash=true` does not verify properly when the verifier is configured with `prehash=false`, even if the context is unchanged.
4. **`pureEqualsContext=false`**: due to domain separation, pure and context-bearing signatures differ for the same key/message.
5. **`contextAbsent=true`**: `EdDSAParameterSpec(false)` has no context.
6. **`contextPresentEmpty=true`**: `EdDSAParameterSpec(false, new byte[0])` still records that a context was *provided*.
7. **`prehashFlag=true`**: `EdDSAParameterSpec(true)` enables prehash.
8. **`oversize=rejected`**: the constructor rejects a 256-byte context because the limit is 255 bytes.

This example is verified with the built-in EdDSA provider in JDK 24. Some runtimes or security providers might not provide full Ed25519/Ed448 or all modes; in that case check provider capabilities rather than silently changing the protocol mode.

## 8. Proper Workflow When Using Signature.setParameter

Clear, low-error steps for the signing side:

```text
1. KeyPairGenerator.getInstance("Ed25519") -> generate KeyPair
2. Signature.getInstance("Ed25519") -> create signing engine
3. initSign(privateKey) -> select private key
4. setParameter(EdDSAParameterSpec) -> specify mode/context
5. update(messageBytes) -> feed original message into engine
6. sign() -> obtain signature
```

The verifying side uses:

```text
1. Signature.getInstance("Ed25519")
2. initVerify(publicKey)
3. setParameter(EdDSAParameterSpec matching the signing side exactly)
4. update(same messageBytes)
5. verify(signatureBytes) -> boolean
```

**Call `setParameter(...)` before `update(...)`**, while the engine has not yet processed any message bytes. In some providers, changing mode/context after updating data may be rejected or cause behavior inconsistent with the contract. The example above always creates a separate `Signature` per signing or verification operation, avoiding shared state across operations.

`Signature.setParameter(AlgorithmParameterSpec)` is the current overload; do **not** use the deprecated `Signature.setParameter(String, Object)` overload. Invalid parameters or lack of provider support can throw `InvalidAlgorithmParameterException` (a subclass of `GeneralSecurityException`).

`Signature` is a stateful engine and should not be used concurrently across multiple threads. If signing multiple messages with different modes/contexts, create separate instances or ensure state is reinitialized properly.

## 9. Decision Table: How to Choose a Mode?

| Need | Appropriate choice | Reason |
| --- | --- | --- |
| Protocol requires pure Ed25519 | `Signature("Ed25519")` + `EdDSAParameterSpec(false)` or confirmed default | Pure Ed25519 compatibility |
| Want domain separation via context on Ed25519 | `EdDSAParameterSpec(false, contextBytes)` | Selects Ed25519ctx; same context on both sides |
| Protocol requires Ed25519ph | `EdDSAParameterSpec(true)` or `(true, context)` | Standard prehash with domain separation |
| Protocol requires Ed448 | `Signature("Ed448")` + `EdDSAParameterSpec(false)` | Standard Ed448, default empty context |
| Protocol requires Ed448 with context | `EdDSAParameterSpec(false, contextBytes)` | Context included in signing/verification |
| Protocol requires Ed448ph | `EdDSAParameterSpec(true)` or `(true, context)` | SHAKE256 prehash per RFC 8032 |
| Only want to generate EdDSA keys | `KeyPairGenerator`, `NamedParameterSpec` if needed | Key generation parameters **differ** from signature mode parameters |

**Do not switch modes arbitrarily when a signature fails to verify.** First check the protocol specification and compare keys, message bytes, context bytes, and the prehash flag.

## 10. Distinguishing EdDSAParameterSpec from NamedParameterSpec

Both classes implement `AlgorithmParameterSpec` but serve **different purposes**:

| Class | Where is it used? | What does it specify? |
| --- | --- | --- |
| `NamedParameterSpec.ED25519` or `ED448` | `KeyPairGenerator.initialize(...)` | Selects the **curve of the key pair** |
| `EdDSAParameterSpec` | `Signature.setParameter(...)` | Selects **prehash and context for signing/verification** |

Illustrative example specifying the curve:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(java.security.spec.NamedParameterSpec.ED25519);
KeyPair keys = generator.generateKeyPair();
```

Then when signing, you can choose `EdDSAParameterSpec(false)`, `EdDSAParameterSpec(false, context)`, or `EdDSAParameterSpec(true, context)` depending on the protocol. **You cannot use `EdDSAParameterSpec` as a replacement for key-pair generation parameters**, nor use `NamedParameterSpec` as a way to enable prehash.

This is an illustrative code snippet and must be placed inside a method that handles `GeneralSecurityException`; section 7 provides the complete program.

## 11. Interoperability Scenarios

### 11.1. The Signer Does Not Send Mode/Context Information

A standard EdDSA signature is a byte array containing the signature value, **without the mode name, prehash flag, or context embedded for automatic decoding**. If the recipient only has the public key and signature bytes without knowing the mode, verification may fail even with the right key.

**Solution:** explicitly define the mode/context in the protocol specification, profile name, or trusted metadata; do not guess based on signature length (Ed25519 and Ed25519ph both have 64-byte signatures).

### 11.2. Using the Same Context Text with Different Encodings

The signer uses UTF-8 for `"hồ sơ-v1"`, while the recipient uses a different encoding. Even though the text looks identical, differing context bytes will produce incompatible results.

**Solution:** standardize the encoding (usually UTF-8), text normalization rules if needed, and the 255-byte limit; pass fixed context identifiers rather than arbitrary free-form strings when an application has multiple components.

### 11.3. Assuming Prehash Is SHA-512 for All Curves

This is wrong: Ed25519ph uses SHA-512(M), whereas Ed448ph uses **SHAKE256(M, 64 bytes)** per RFC 8032. Enabling `prehash=true` on `Signature.getInstance("Ed448")` instructs the provider to execute proper Ed448ph; do not manually create SHA-512 digests for both.

### 11.4. Switching from Pure Ed25519 to Ed25519ctx Without Updating the Verifier

If the signer adopts a new context while the verifier still uses pure mode, signatures will fail. This is a **protocol change** requiring clear versioning, synchronized deployment of signer/verifier, and matching test vectors.

### 11.5. Mistaking Context for Secret Security Metadata

Context **is not a secret**; it clarifies the usage domain and separates different signing operations, but does not by itself authenticate public keys, prevent time-based replay, or bind all business metadata. If those fields need verification, the signed message content must be designed accordingly.

## 12. Common Errors and Handling

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` | Provider does not support `Ed25519`/`Ed448` | Check JDK/provider and configured algorithm |
| `InvalidAlgorithmParameterException` on `setParameter` | Provider does not support mode/context or parameter is unsuitable | Use proper `EdDSAParameterSpec` and an RFC 8032-compliant provider |
| `InvalidParameterException` in constructor | Context exceeds **255 bytes** | Define a shorter context, check `context.length` |
| `NullPointerException` in two-parameter constructor | `context == null` | Use the **one**-parameter constructor when context is absent |
| `SignatureException` | Invalid engine state or technically malformed signature data | Check `initSign`/`initVerify`, `setParameter`, `update`, `sign`/`verify` |
| `verify(...) == false` | Key, message, prehash, or context mismatch | Compare all bytes and parameters exactly |
| Ed25519ctx incompatible with pure Ed25519 | Context was provided, even of length 0 | Preserve the distinction between "absent" and "empty" |
| Signature mismatch when hashing manually first | External hashing with pure signing is not equivalent to ph mode | Pass the **original message** to `update` when `prehash=true` |

When handling `verify(...) == false`, treat it as an invalid verification result under the current parameters—**not an invitation to loop through various modes to see which one "passes"** when the protocol specifies a concrete mode.

## 13. Production Security Notes for EdDSA

- **Protect private keys:** store in keystore/KMS/HSM per policy; never write private seeds or PKCS#8 keys to logs, source code, or test output.
- **Authenticate the public key source:** a valid signature only proves it matches the supplied public key, not who owns the key.
- **Do not hand-roll prehash:** the JCA provider implements the corresponding EdDSA rules; do not manually concatenate context onto the message and treat it as Ed25519ctx.
- **Match parameters on both sides:** curve, prehash flag, context bytes, and message must match per specification.
- **Context is only one part of domain separation:** versioning, replay protection, authorization, and payload canonicalization are still required by the system.
- **Avoid legacy APIs:** use `Signature.setParameter(AlgorithmParameterSpec)`; do not use the deprecated `setParameter(String, Object)` overload.
- **Interoperability testing:** when Java must interoperate with systems written in other languages, use RFC 8032 test vectors to verify the exact variant; avoid guessing from provider-specific algorithm names.

## 14. Review Checklist

- Is **Ed25519 or Ed448** correctly identified?
- Does the protocol require **pure, context, or prehash**?
- For Ed25519, is context **absent** or a **provided empty array**?
- Is prehash enabled via `EdDSAParameterSpec(true)`, or is the application manually hashing incorrectly?
- Is context measured in **bytes**, at most 255 bytes, with agreed encoding and content?
- Is `Signature.setParameter` called before `update`?
- Does the verifier have the right public key, exact message bytes, prehash flag, and context?
- Do unit tests cover wrong context, wrong mode, and modified message cases?
- Does the production runtime's provider support the required variant?
- Are private keys and sensitive metadata properly protected?

**Conclusion:** `EdDSAParameterSpec` does not choose the curve; it chooses **prehash and context for the Signature operation**. Pure Ed25519, Ed25519ctx, Ed25519ph, Ed448, and Ed448ph differ in signature definition. Compatibility requires **exact agreement on mode and context on both the signing and verifying sides**.

## Official, Currently Applicable References

- [Oracle Java SE 26 — EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): constructors, `isPrehash()`, `getContext()`, context limits, absent/empty distinction; *Since: 15*.
- [Oracle Java SE 26 — Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): `Signature.getInstance`, `initSign`, `initVerify`, `update`, `sign`, `verify`, `setParameter(AlgorithmParameterSpec)`.
- [Oracle Java SE 26 — JDK Providers / SunEC](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): current provider support status for Ed25519/Ed448/EdDSA.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): pure, context, Ed25519ph/Ed448ph variants, context limits, and test vectors.
- [OpenJDK JEP 339 — EdDSA](https://openjdk.org/jeps/339): EdDSA officially introduced in Java 15.

This lesson uses only currently supported Java APIs and does not rely on outdated or legacy cryptographic mechanisms.