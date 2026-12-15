# EdDSAParameterSpec and Parameters for Signature (Java 15+)

## 1. Lesson Objectives

Starting in **Java 15**, the Java Cryptography Architecture (JCA) supports the **EdDSA** digital signature algorithm per RFC 8032, commonly using the two parameter sets **Ed25519** and **Ed448**. In addition to choosing the algorithm and key pair, application developers also need to control the **message processing mode before signing** and the **context** in order to separate signature usage purposes.

The standard class to represent those choices is:

~~~java
java.security.spec.EdDSAParameterSpec
~~~

`EdDSAParameterSpec` implements `AlgorithmParameterSpec` and is passed into a `java.security.Signature` object via the **`setParameter(AlgorithmParameterSpec)`** method.

In this lesson, we will understand:

1. What `prehash` in `EdDSAParameterSpec` means, and how it differs from manually calling `MessageDigest`.
2. What `context` data is, the 255 **byte** limit, and why **absent context** differs from an **empty context** in some modes.
3. The relationship among the RFC 8032 modes: **Ed25519, Ed25519ctx, Ed25519ph, Ed448, and Ed448ph**.
4. How to attach the **same parameters** to both the signing `Signature` and the verifying `Signature`.
5. The differences between signature parameters, key curve parameters (`NamedParameterSpec`), message content, and signature format.
6. How to test, handle provider errors, and integrate safely in real-world protocols.

This knowledge is **still actively used** in modern Java, not a preview API or legacy mechanism. No external cryptographic library beyond the JDK is needed to run the examples when an EdDSA provider is present.

## 2. EdDSA, Ed25519/Ed448, and the Role of Signature

EdDSA is an algorithm for **signing/verifying messages**. The private key signs data; the public key verifies that signature. Java provides the unified `KeyPairGenerator`, `Signature`, and `KeyFactory` APIs for many algorithms, including EdDSA.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

// This snippet should be placed inside a method with throws Exception.
KeyPairGenerator keyGen = KeyPairGenerator.getInstance("Ed25519");
KeyPair keys = keyGen.generateKeyPair();

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(keys.getPrivate());
signer.update(new byte[] { 1, 2, 3 });
byte[] signed = signer.sign();
~~~

The default is typically the standard Ed25519 signature mode without prehash and without context when the provider supports it according to the standard. However, if **the protocol requires a different mode**, you must configure the appropriate parameters instead of relying on the provider's default values.

**Distinguishing three kinds of information:**

| Concept | Java API | Role |
| --- | --- | --- |
| **Signature algorithm name** | `Signature.getInstance("Ed25519")` / `"Ed448"` / generic `"EdDSA"` when supported by the provider | Selects the engine and signature algorithm. |
| **Key curve parameters** | `NamedParameterSpec.ED25519`, `NamedParameterSpec.ED448` | Used for `KeyPairGenerator.initialize` and related KeySpecs; identifies the key parameter set. |
| **EdDSA mode of the signing operation** | `EdDSAParameterSpec(prehash, context)` | Specifies prehash and context attached to `Signature`. |

**`EdDSAParameterSpec` does not generate keys, does not contain secret keys, and does not decide between Ed25519/Ed448 in place of the key.** It controls the **signing/verification mode** within the scope of a `Signature` instance.

Do not confuse Ed25519 with **X25519**: X25519/X448 are XDH key exchange mechanisms, not EdDSA signature generation algorithms. `EdDSAParameterSpec` is also not `PSSParameterSpec` for RSA-PSS or `ECGenParameterSpec` for ECDSA curves.

## 3. EdDSAParameterSpec API: Two Constructors and Two Getters

Java 15 provides two constructors:

~~~java
new EdDSAParameterSpec(boolean prehash);
new EdDSAParameterSpec(boolean prehash, byte[] context);
~~~

And two getter methods:

~~~java
boolean isPrehash();
Optional<byte[]> getContext();
~~~

Meaning:

- `prehash=false`: does not enable the **ph** variant defined by RFC 8032. Depending on context presence, this may be standard Ed25519 or Ed25519ctx; for Ed448 it is the non-prehash mode.
- `prehash=true`: uses the **prehash** variant (Ed25519ph or Ed448ph). Prehashing is **performed by the provider according to the algorithm definition**.
- `context`: an application-supplied byte sequence to separate signature usage domains (*domain separation*).
- The one-parameter constructor represents an **absent context** (internally null in the spec, `getContext().isEmpty()==true`).
- The two-parameter constructor represents a **present context** and accepts an **empty** byte array; `getContext().isPresent()==true` even when the array has length 0.

Example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.spec.EdDSAParameterSpec;

EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
EdDSAParameterSpec withContext = new EdDSAParameterSpec(
        false, "orders:v1".getBytes(StandardCharsets.US_ASCII));
EdDSAParameterSpec prehash = new EdDSAParameterSpec(
        true, "orders:v1".getBytes(StandardCharsets.US_ASCII));

System.out.println(pure.isPrehash());            // false
System.out.println(pure.getContext().isEmpty()); // true
System.out.println(withContext.getContext().isPresent()); // true
System.out.println(prehash.isPrehash());         // true
~~~

These classes are data structures describing parameters. They **do not produce a signature by themselves**: you must call `Signature.setParameter(...)` on the appropriate engine, then `initSign/initVerify`, `update`, and `sign/verify`.

### 3.1. Mode Selection Table per RFC 8032

According to the official specification of `EdDSAParameterSpec`:

| Curve / Algorithm | `prehash` | Context | Mode to understand |
| --- | --- | --- | --- |
| Ed25519 | `false` | **Not present** (`new EdDSAParameterSpec(false)`) | Standard **Ed25519** (*pure Ed25519*). |
| Ed25519 | `false` | **Present** (including `new byte[0]`) | **Ed25519ctx**. |
| Ed25519 | `true` | With or without context as configured | **Ed25519ph**. |
| Ed448 | `false` | With or without context as configured | **Ed448** (non-prehash mode). |
| Ed448 | `true` | With or without context as configured | **Ed448ph**. |

Because `EdDSAParameterSpec` is the mechanism describing **multiple RFC 8032 modes**, two signatures both using the engine name `"Ed25519"` can still be **incompatible** if one side uses standard `Ed25519` while the other enables context or prehash.

**Important note for Ed448:** the non-prehash mode is Ed448; context is a configurable component of Ed448. The Java documentation allows distinguishing an absent context from an empty context array at the spec level. Whether two configurations produce compatible signatures must be confirmed for the target algorithm and provider; do not assume all algorithms treat both cases identically.

### 3.2. **Absent** Context Differs from **Empty** Context

Compare:

~~~java
EdDSAParameterSpec absent =
        new EdDSAParameterSpec(false);

EdDSAParameterSpec explicitlyEmpty =
        new EdDSAParameterSpec(false, new byte[0]);

System.out.println(absent.getContext().isEmpty());           // true
System.out.println(explicitlyEmpty.getContext().isPresent()); // true
System.out.println(explicitlyEmpty.getContext().orElseThrow().length); // 0
~~~

The API documentation explicitly states that the two configurations **may correspond to different modes**. For **Ed25519**, making context present (even as an empty array) switches from standard Ed25519 to **Ed25519ctx**. A verifier configured with "no context" can reject a signature created in "empty context" mode.

In JDK 24/SunEC testing:

- Ed25519 signed with `new EdDSAParameterSpec(false)` and verified with `new EdDSAParameterSpec(false, new byte[0])` returns `false`.
- Ed448 in a similar configuration in the test yielded `true`, consistent with how empty context is handled in Ed448 non-prehash mode.

**Practical rule:** Pass the exact agreed mode specification on both the signing and verifying sides. Do not assume `null`/absent is equivalent to `new byte[0]` across all modes and all providers.

## 4. What Context Is and What Context Does Not Do

**Context** is a byte sequence used to distinguish signing purposes. For example, the same system has multiple message types:

- Invoices: `"invoices:v1"`.
- Payment orders: `"payments:v1"`.
- Order receipts: `"orders:v1"`.

If the protocol is designed with an appropriate context, a signature in one domain will not be accepted in another domain, even if the messages might look similar.

This is a form of **domain separation** implemented by the signature algorithm per RFC 8032. Context is **not** a password, secret salt, or key. It can usually be public; the verifier must know the **exact same context bytes** to verify.

### 4.1. The 255-Byte Limit

The two-parameter constructor allows a context length from **0 to 255 bytes**:

~~~java
byte[] maxLengthContext = new byte[255];
EdDSAParameterSpec allowed =
        new EdDSAParameterSpec(false, maxLengthContext);
~~~

If `context.length > 255`, the constructor throws **`InvalidParameterException`**. If `null` is passed to the two-parameter constructor, it throws **`NullPointerException`**. When **no context is desired**, use the **one-parameter** constructor instead of passing `null`.

~~~java
import java.security.InvalidParameterException;
import java.security.spec.EdDSAParameterSpec;

try {
    new EdDSAParameterSpec(false, new byte[256]);
    throw new AssertionError("Expected an exception");
} catch (InvalidParameterException expected) {
    System.out.println("context too long");
}
~~~

The limit is in **bytes**, not Java characters (`String.length()`). For example, a context with Vietnamese diacritics encoded in UTF-8 may use multiple bytes per character. Always compute `contextBytes.length` **after choosing the encoding**.

### 4.2. Choosing Stable Context Bytes

If the context comes from text, a standard encoding must be specified:

~~~java
import java.nio.charset.StandardCharsets;

byte[] context = "orders:v1"
        .getBytes(StandardCharsets.US_ASCII);
~~~

If UTF-8 is used, both the signing and verifying sides must use the **exact same UTF-8 byte sequence**. Changing whitespace, letter case, or Unicode normalization will produce a different context and can cause verification to fail.

A convention such as `"company-app:orders:v1"` may suit domain separation if designed consistently across the protocol. However, **changing the context after signing does not modify an already-created signature**; metadata must be retained for the verifier according to the chosen protocol specification.

### 4.3. Context Does Not Replace Protocol Security

Context helps separate signature usage domains, but **does not by itself**:

- Identify the signer.
- Guarantee the public key comes from a trusted source.
- Prevent replay if the protocol lacks timestamps/nonces/IDs and validation policies.
- Conceal or encrypt the message.
- Prove the context was approved by an authorized party.

Therefore, the application still needs a key trust model, message serialization rules, and business validation checks. **Everything signed is bytes**, not the Java object the programmer imagines after serialization.

## 5. What Is Prehash? Do Not Hash Manually and Pretend It Is ph Mode

`prehash=true` enables the EdDSA variant defined in RFC 8032:

- **Ed25519ph** uses prehash based on **SHA-512** per the algorithm specification.
- **Ed448ph** uses **SHAKE256** prehash with the required output per RFC 8032.

The prehash mechanism is not merely "hash once beforehand and then call standard Ed25519." The ph modes use their own **domain separation rules**, so:

~~~text
Ed25519ph(message, context)
    !=
Ed25519(SHA-512(message))
~~~

Here the `!=` sign describes **two different mechanisms**, not an executable Java comparison. If the protocol specifies Ed25519ph, use `new EdDSAParameterSpec(true, ...)` and feed the **original message** into `Signature.update(...)`. Do not hash the message yourself and also enable `prehash=true`, because you would prehash twice and alter what is signed.

~~~java
// Illustration in a context where signer is Signature("Ed25519").
signer.setParameter(new EdDSAParameterSpec(true));
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signature = signer.sign();
~~~

The snippet above is not a standalone program: it requires a valid Ed25519 `privateKey` and `messageBytes`. It illustrates the exact **order of configuring parameters, then initializing the engine, then feeding message bytes**.

**Do not infer that prehash always makes a signature more secure.** Choosing standard Ed25519, Ed25519ctx, or Ed25519ph must follow the protocol and profile agreed upon by both parties. In many cases standard Ed25519 is sufficient; do not arbitrarily choose another mode simply because the message is long.

## 6. Attaching EdDSAParameterSpec to Signature Properly

### 6.1. Signing Flow

~~~java
Signature signer = Signature.getInstance("Ed25519");
EdDSAParameterSpec params = new EdDSAParameterSpec(
        false, "orders:v1".getBytes(StandardCharsets.US_ASCII));

signer.setParameter(params);
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signature = signer.sign();
~~~

This is an illustrative snippet assuming an Ed25519 key and byte data already exist. For `Ed448`, use `Signature.getInstance("Ed448")` and an Ed448 key; do not mix key types.

The sequence **`setParameter → initSign → update → sign`** is used in the tested examples, clearly configuring the mode before sending data into the engine. Do not change parameters after message processing has started; the provider may reject invalid state updates.

### 6.2. Verification Flow

~~~java
Signature verifier = Signature.getInstance("Ed25519");

verifier.setParameter(params); // Same parameters as the signing side.
verifier.initVerify(publicKey);
verifier.update(messageBytes);

boolean accepted = verifier.verify(signature);
~~~

The components **must be compatible**:

1. Algorithm and key parameter set: Ed25519 with Ed25519, Ed448 with Ed448.
2. EdDSA mode: the same prehash choice and context presence/bytes as specified.
3. The public key truly corresponds to the private key that signed.
4. **The exact same message bytes** (not just the same displayed text).

If any factor changes, `verify` usually returns `false` for a well-formed but mismatched signature. For signature data with malformed encoding or rejected parameters/provider, `SignatureException` or another exception may occur: do not treat every error as a `false` result.

### 6.3. Why Does Each Side Need Its Own Signature Instance?

`Signature` is a **stateful object**. Calling `initSign` or `initVerify` puts it into signing or verification mode; `update` accumulates data; `sign/verify` completes the operation. Do not share the same `Signature` instance concurrently across multiple threads or multiple requests without an explicit synchronization strategy.

Creating a new instance for each operation avoids leftover state and makes the parameter contract easy to audit. Providers may impose their own rules on when `setParameter` can be called; configuring it consistently right before each operation is the most maintainable choice.

### 6.4. Do Not Use the Deprecated setParameter(String,Object)

`Signature` has a legacy overload:

~~~java
// Should not be used in new code:
signature.setParameter("name", value);
~~~

The `String,Object` overload is **deprecated**. This lesson uses the **recommended** API:

~~~java
signature.setParameter(
        new EdDSAParameterSpec(false, contextBytes)
);
~~~

`EdDSAParameterSpec` is a strongly typed `AlgorithmParameterSpec` implementation, avoiding arbitrary string parameter names. If a provider does not accept the supplied spec, `setParameter(AlgorithmParameterSpec)` may throw `InvalidAlgorithmParameterException`.

## 7. Complete Runnable Example: Ed25519, Ed448, Context, and Prehash

The following program tests multiple EdDSA configurations **without printing private keys or raw signatures**. It proactively generates key pairs via the provider, signs a fixed message, verifies with the same parameters, tests wrong contexts and wrong modes, and checks defensive copying and the context length limit.

**Save the file `EdDSAParamsDemo.java`:**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.InvalidParameterException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class EdDSAParamsDemo {
    static byte[] sign(String algorithm, KeyPair keys, EdDSAParameterSpec params,
                       byte[] message) throws Exception {
        Signature signer = Signature.getInstance(algorithm);
        signer.setParameter(params);
        signer.initSign(keys.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(String algorithm, KeyPair keys, EdDSAParameterSpec params,
                          byte[] message, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.setParameter(params);
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        return verifier.verify(signature);
    }

    static void demonstrate(String algorithm, NamedParameterSpec curve)
            throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        generator.initialize(curve);
        KeyPair keys = generator.generateKeyPair();

        byte[] message = "Java EdDSA modes".getBytes(StandardCharsets.UTF_8);
        byte[] context = "orders:v1".getBytes(StandardCharsets.US_ASCII);

        EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
        EdDSAParameterSpec contextual =
                new EdDSAParameterSpec(false, context);
        EdDSAParameterSpec prehashed =
                new EdDSAParameterSpec(true, context);

        byte[] copied = contextual.getContext().orElseThrow();
        context[0] = 'x';
        copied[0] = 'y';
        boolean copyProtected = Arrays.equals(
                "orders:v1".getBytes(StandardCharsets.US_ASCII),
                contextual.getContext().orElseThrow());

        byte[] plainSignature = sign(algorithm, keys, pure, message);
        byte[] ctxSignature = sign(algorithm, keys, contextual, message);
        byte[] phSignature = sign(algorithm, keys, prehashed, message);

        EdDSAParameterSpec wrongCtx = new EdDSAParameterSpec(
                false, "orders:v2".getBytes(StandardCharsets.US_ASCII));

        System.out.println(algorithm + ".pure=" +
                verify(algorithm, keys, pure, message, plainSignature));
        System.out.println(algorithm + ".context=" +
                verify(algorithm, keys, contextual, message, ctxSignature));
        System.out.println(algorithm + ".contextMismatch=" +
                verify(algorithm, keys, wrongCtx, message, ctxSignature));
        System.out.println(algorithm + ".prehash=" +
                verify(algorithm, keys, prehashed, message, phSignature));
        System.out.println(algorithm + ".modeMismatch=" +
                verify(algorithm, keys, pure, message, phSignature));
        System.out.println(algorithm + ".contextCopy=" + copyProtected);
        System.out.println(algorithm + ".prehashFlag=" +
                prehashed.isPrehash());
        System.out.println(algorithm + ".signatureBytes=" +
                phSignature.length);
    }

    public static void main(String[] args) throws Exception {
        EdDSAParameterSpec noContext = new EdDSAParameterSpec(false);
        EdDSAParameterSpec emptyContext =
                new EdDSAParameterSpec(false, new byte[0]);

        System.out.println("absentContext=" +
                noContext.getContext().isEmpty());
        System.out.println("presentEmptyContext=" +
                emptyContext.getContext().isPresent());

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("context256Rejected=false");
        } catch (InvalidParameterException expected) {
            System.out.println("context256Rejected=true");
        }

        demonstrate("Ed25519", NamedParameterSpec.ED25519);
        demonstrate("Ed448", NamedParameterSpec.ED448);
    }
}
~~~

Compile with JDK 17+ supporting EdDSA; `--release 15` ensures the program uses Java 15-compatible APIs and language features:

~~~bash
javac --release 15 -encoding UTF-8 EdDSAParamsDemo.java
java EdDSAParamsDemo
~~~

**Actual output verified on JDK 24, SunEC:**

~~~text
absentContext=true
presentEmptyContext=true
context256Rejected=true
Ed25519.pure=true
Ed25519.context=true
Ed25519.contextMismatch=false
Ed25519.prehash=true
Ed25519.modeMismatch=false
Ed25519.contextCopy=true
Ed25519.prehashFlag=true
Ed25519.signatureBytes=64
Ed448.pure=true
Ed448.context=true
Ed448.contextMismatch=false
Ed448.prehash=true
Ed448.modeMismatch=false
Ed448.contextCopy=true
Ed448.prehashFlag=true
Ed448.signatureBytes=114
~~~

Meaning of the results:

- **`absentContext=true`, `presentEmptyContext=true`:** an empty Optional means no context; a present Optional can still hold a zero-length array.
- **`context256Rejected=true`:** a 256-byte context length is rejected before calling `Signature`.
- **`pure=true`, `context=true`, `prehash=true`:** each configuration is used consistently on both the signing and verifying sides, so the signature is valid.
- **`contextMismatch=false`:** simply changing the context from `orders:v1` to `orders:v2` causes verification to fail, even though the key and message are unchanged.
- **`modeMismatch=false`:** taking a signature created with prehash and verifying it with a non-prehash configuration fails.
- **`contextCopy=true`:** mutating the original context array and the copy returned by `getContext()` does not alter the bytes bound inside the spec.
- **`signatureBytes=64` for Ed25519 and `114` for Ed448:** signature lengths according to the tested algorithms, not the length of the message or private key.

`generator.generateKeyPair()` generates a **new random key** on every run. The program only prints verification status and signature length; it does not log raw keys or signatures. This output is verified against the stated provider/JDK and is not a guarantee that every provider supports similar modes.

### 7.1. Why Does the Code Deliberately Avoid Calling MessageDigest Directly?

Because `EdDSAParameterSpec(true, ...)` instructs the provider to execute the **EdDSAph variant**. The code passes the **original message** to `Signature.update`, not a manually computed digest.

### 7.2. Why Does Modifying `context` After Building the Spec Not Change the Mode?

The constructor copies the input `context`; `getContext()` returns a copy. Therefore, modifying the source array or the returned copy only modifies bytes outside the specification. Treat `EdDSAParameterSpec` as a configuration locked upon creation, and create a **new** spec if a different context is needed.

### 7.3. A Separate Experiment on Empty Context

On JDK 24/SunEC, with the same key pair and message:

~~~text
Ed25519.pureToEmpty=false
Ed25519.emptyToPure=false
Ed448.pureToEmpty=true
Ed448.emptyToPure=true
~~~

Here `pure` uses `new EdDSAParameterSpec(false)` and `empty` uses `new EdDSAParameterSpec(false, new byte[0])`. This is the **result of an additional test**, not the output of the main program. It illustrates why the Java documentation warns against equating an absent context with an empty context across all modes.

Especially for **Ed25519**, the two options represent **two different modes**. In a real protocol, explicitly specify either "absent" or "present empty" instead of silently normalizing them into one.

## 8. Protocol Contract: What Must Be Stored Alongside the Signature?

An EdDSA signature is normally transmitted as an RFC 8032 byte sequence, **which does not self-package the algorithm, context, and key pair information**.

Therefore, if you store only:

~~~text
signature = <bytes>
~~~

the recipient may not know:

- Whether the signature was created with **Ed25519 or Ed448**.
- Whether **prehash** is enabled or not.
- Whether **context** is used; if so, what exact context bytes were used.
- Which public key verifies it.
- How the original message was serialized into bytes.

**A protocol-level contract should include** the information needed to reproduce the exact operation, for example a designed and authenticated data envelope:

~~~text
algorithm = Ed25519
prehash = false
context_present = true
context_bytes = UTF8("orders:v1")
key_id = validated-key-identifier
message_bytes = canonical-serialized-data
signature_bytes = RFC-8032-signature
~~~

This is a **conceptual diagram**, not a JSON format or built-in JDK API. Application-specific fields need to be authenticated to prevent tampering/substitution. Do not allow an attacker to freely choose the mode or public key and then treat a successful verification as a trusted sender.

### 8.1. Domain Separation and Versioning

An application can set the context `"invoice:v1"` so that it does not accept signatures intended for the `"order:v1"` domain. When upgrading a protocol version, consider **whether to change the context**, how to maintain compatibility with legacy signatures, how to store metadata, and how to prevent an attacker from forcing the system back to an older mode.

Context is not confidential; **do not put passwords, tokens, or private-key bytes** into context assuming the algorithm encrypts them automatically.

### 8.2. Signature Verifies Data Byte-for-Byte

~~~java
byte[] messageBytes = messageText.getBytes(StandardCharsets.UTF_8);
~~~

This example assumes an existing `messageText`. If the signing and verifying sides use different encodings, different Unicode normalization, or serialized JSON with different field order/whitespace, the signature may be invalid even if the readable text looks equivalent.

For structured documents, choose canonical serialization and a stable encoding before signing; context is controlled independently from message bytes.

## 9. How EdDSAParameterSpec Differs from NamedParameterSpec and KeySpecs

Both names contain "ParameterSpec," yet their purposes differ:

| API | Category | Where is it used? |
| --- | --- | --- |
| `NamedParameterSpec.ED25519` / `ED448` | Curve/key algorithm parameter | `KeyPairGenerator.initialize`, EdEC key specs, selecting the curve. |
| `EdDSAParameterSpec` | **Signature mode** parameter | `Signature.setParameter(AlgorithmParameterSpec)`. |
| `EdECPublicKeySpec` | Public key representation | `KeyFactory.generatePublic`. |
| `EdECPrivateKeySpec` | Private key representation | `KeyFactory.generatePrivate`. |
| `PSSParameterSpec` | RSA-PSS parameters | Used only with appropriate signature algorithms, **not EdDSA**. |

Choosing Ed25519 for `Signature` and passing `NamedParameterSpec.ED448` via `Signature.setParameter` is **not** how you change curves. The EdDSA engine expects an appropriate parameter type such as `EdDSAParameterSpec`; a provider has the right to reject an unsuitable spec.

KeySpecs are used to **create/recover keys**; `EdDSAParameterSpec` is used to **configure signing/verification mode**. These two layers should be configured, validated, and documented separately in a project.

## 10. Common Errors and Provider Behavior

| Issue | Cause | Resolution |
| --- | --- | --- |
| Signed with context but verified without setting context | The two `Signature` instances use different modes. | Configure the same agreed `EdDSAParameterSpec` on both sides. |
| Signed with `prehash=true`, verified with `false` | EdDSAph differs from non-prehash mode. | Pass the matching flag and context when verifying. |
| Signed with context `A`, verified with context `B` | Domain separation makes signatures incompatible. | Pass the exact context bytes, not merely the same length. |
| Manually hashed with SHA-512 and also enabled `prehash=true` | Input fed to the provider was altered; produces a signature differing from the protocol. | Pass the original message to `update`; let the provider handle ph mode. |
| Treating `new EdDSAParameterSpec(false)` the same as `(..., new byte[0])` for Ed25519 | Ed25519 and Ed25519ctx are two different modes. | Explicitly state whether context is present or absent in the contract. |
| 256-character/byte context rejected | The API limits context to **255 bytes**, not 255 Java chars. | Produce bytes using the chosen encoding and check `bytes.length`. |
| Mutating the source context expecting the spec to change | The spec keeps a defensive copy. | Create a new spec if a different context is needed. |
| Using `setParameter(String,Object)` | Deprecated overload lacking type safety. | Use `setParameter(AlgorithmParameterSpec)`. |
| Passing `EdDSAParameterSpec` to `KeyPairGenerator.initialize` | Wrong parameter type/meaning. | Use `NamedParameterSpec` for key generation. |
| Passing `NamedParameterSpec` to `Signature.setParameter` | The provider may not support that spec type for Signature. | Use `EdDSAParameterSpec` for mode. |
| `Signature.getInstance("Ed448")` fails | The provider does not support the requested algorithm. | Verify JDK and JCA provider support before deploying. |
| `Signature.setParameter(...)` throws `InvalidAlgorithmParameterException` | Mode/context/spec is not accepted by the provider. | Verify support and protocol profile; do not silently drop params. |
| `Signature.initSign/initVerify` throws `InvalidKeyException` | Wrong curve key, wrong provider, or unusable key. | Choose an EdDSA key matching the engine. |
| `Signature.verify` returns `false` | Signature, message, key, or mode/context mismatch. | Treat as verification failure; check all factors, do not accept data. |
| `Signature.verify` throws `SignatureException` | Structurally malformed signature or engine cannot process it. | Handle the error safely; never convert it into valid. |
| Believing context or signature alone proves identity | Verify only checks against the selected public key. | Must trust the public key and validate metadata/protocol. |

**Provider verification:** The names `"Ed25519"` and `"Ed448"` appear in Java Security Standard Algorithm Names, but exact support details depend on the JCA provider and runtime configuration. When an application requires Ed25519ph/Ed448ph or context, **test on the exact JDK/provider that will be deployed**. Do not silently drop context or disable prehash just to "make it run," because doing so **alters the cryptographic contract**.

**Do not rely on `Signature.getParameters()` to automatically transfer all parameters to the recipient.** The Javadoc states that some signature schemes cannot supply params via `AlgorithmParameters`, so the method may return `null`; transmit algorithm, mode, and context information through your designed protocol.

## 11. Recommended Test Suite

### 11.1. Functional Matrix

For each curve supported by the provider, test at least:

| Case | Signing configuration | Verification configuration | Expectation |
| --- | --- | --- | --- |
| Same simple mode | `prehash=false`, no context | Same as signing | `true`. |
| Same context | `false`, `orders:v1` | `false`, `orders:v1` | `true`. |
| Wrong context | `false`, `orders:v1` | `false`, `orders:v2` | `false`. |
| Same ph | `true`, `orders:v1` | Same as signing | `true`. |
| Wrong mode | `true`, `orders:v1` | `false`, no context | `false`. |
| Changed message | Any valid mode | Keep mode, change message bytes | `false`. |
| Changed public key | Signed by key A | Verified with key B | `false` for well-formed signatures. |

When encountering malformed signatures or unsupported parameters, the provider may throw an exception: negative tests should allow or assert **well-defined errors**, rather than asserting all invalid inputs return `false`.

### 11.2. Context Boundary Tests

- Context **absent** → `getContext().isEmpty() == true`.
- Context **present empty** → `getContext().isPresent() == true`, array length 0.
- Context **255 bytes** → constructor accepts it.
- Context **256 bytes** → `InvalidParameterException`.
- `null` context in two-parameter constructor → `NullPointerException`.
- Modifying input `byte[]` or array retrieved from `getContext()` does not alter data inside the spec.
- UTF-8 context with diacritics must check **byte length**, not Unicode character count.

### 11.3. Integration and Security Tests

- Use the **exact same curve** across `KeyPairGenerator`, `Signature`, and public/private keys.
- Test on a runtime/provider matching production; verify all modes the application requires.
- Do not log raw private keys and avoid logging sensitive messages whenever possible.
- Use stable serialization and verify public keys from a trusted source.
- Control replay/IDs/timestamps when required by business rules; a valid signature **does not prevent replay on its own**.
- If running multiple operations concurrently, create a separate `Signature` per operation or apply appropriate thread confinement.
- Do not assume you can directly convert Ed25519ph to standard Ed25519 or vice versa; you must re-sign using the desired mode.

## 12. Self-Check

**1. Is `EdDSAParameterSpec` used to generate Ed25519 keys or to set the mode on `Signature`?**

It sets the prehash and context mode for **Signature**. To select the curve for key generation, use `NamedParameterSpec` with `KeyPairGenerator`.

**2. How does `new EdDSAParameterSpec(false)` differ from `new EdDSAParameterSpec(false, new byte[0])`?**

The one-parameter constructor represents **no context**. The two-parameter constructor represents a **present context**, even if the byte array is empty. For Ed25519, having a context enables **Ed25519ctx**, which differs from standard Ed25519 mode.

**3. Does `prehash=true` mean manually hashing the message first and then using standard Ed25519?**

No. It selects **Ed25519ph/Ed448ph**; the provider handles prehash together with RFC 8032-compliant domain separation. The application passes the original message into `Signature.update`.

**4. Can a context be 256 bytes long?**

No. `EdDSAParameterSpec(boolean, byte[])` enforces a maximum of **255 bytes** and throws `InvalidParameterException` if longer.

**5. Does modifying the context array passed to the constructor after creating the spec change the signature?**

It does not change the configuration inside the spec because the constructor copies the context. `getContext()` also returns a copy. To change the context, create a new spec and configure a new operation.

**6. Why must the verifier know prehash and context?**

Because mode and context participate in the signature computation; both sides must process the exact same message bytes and the same mode. A raw signature does not guarantee that the recipient has that metadata.

**7. Does successful verification prove the key belongs to the claimed sender?**

No. `verify` proves the signature matches the selected public key and message bytes. The application must verify the public key's trust source and identity separately.

## Key Takeaways

- **`EdDSAParameterSpec(boolean prehash[, byte[] context])` is the EdDSA configuration for `Signature`**; Java 15+ supports RFC 8032 modes.
- **`prehash=true` selects Ed25519ph/Ed448ph**, not "hash manually then use standard Ed25519."
- **Context is at most 255 bytes**, non-secret, used for domain separation; constructor and getter copy the array.
- **Absent context differs from present-but-empty context**, especially critical for Ed25519 and Ed25519ctx.
- **Matching key/signature alone is not enough**: signing and verification must agree on algorithm, mode, context, and message bytes.
- **Use `Signature.setParameter(AlgorithmParameterSpec)`**, avoiding the deprecated `setParameter(String,Object)` overload.
- **Do not use `EdDSAParameterSpec` in place of `NamedParameterSpec` or KeySpecs**, because they serve different layers.

### Applicable Official Documentation

- [Oracle Java 15 – EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): constructors, `isPrehash`, `getContext`, absent/empty context, and the 255-byte limit.
- [Oracle Java 25 – EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): `EdDSAParameterSpec` API in modern Java.
- [Oracle Java 25 – Signature](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `setParameter`, `initSign`, `initVerify`, `update`, `sign`, `verify`, and engine lifecycle.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): EdDSA, Ed25519, and Ed448 algorithm names.
- [JEP 339 – Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): introduction of EdDSA and its APIs in Java 15.
- [RFC 8032 – Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): definitions of Ed25519, Ed25519ctx, Ed25519ph, Ed448, and Ed448ph.
