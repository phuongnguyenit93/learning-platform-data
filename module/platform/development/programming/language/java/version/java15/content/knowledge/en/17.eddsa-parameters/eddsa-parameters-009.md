# Testing Different Modes, Contexts, and Modified Messages with EdDSA (Java 15+)

## Objectives

An EdDSA signature does not depend solely on the **public key**, **private key**, and **message**. With the **Ed25519**, **Ed25519ctx**, **Ed25519ph**, **Ed448**, and **Ed448ph** variants, programs also need consistent **prehash mode** and **context**. This lesson guides you in building a Java test suite with both valid controls and cases intentionally designed to fail verification.

After this lesson, you will be able to:

- Use **EdDSAParameterSpec** to configure **prehash=true/false** and context.
- Write signing/verification programs using **Signature** on **Ed25519** and **Ed448**.
- Test changing **context**, changing **prehash**, changing **message bytes**, and altering **signature bytes**, proving those cases cannot reuse the original signature.
- Distinguish **no context supplied** from **context as byte[0]**, especially on Ed25519.
- Distinguish **verify(false)** from **InvalidKeyException**, **InvalidAlgorithmParameterException**, **SignatureException**, or parameter construction errors.
- Design a test matrix sufficient to catch configuration errors between services and uphold the digital signature contract.

**EdDSAParameterSpec** has been a standard API since **Java 15** and remains supported in Java 17 and later. Examples use official APIs, compile at **Java 17**, and do not rely on deprecated mechanisms.

## 1. EdDSA Has Multiple Modes — Not Just Two Algorithm Names

EdDSA (Edwards-curve Digital Signature Algorithm) is defined in **RFC 8032**. In Java, the two common curve choices are **Ed25519** and **Ed448**. Each curve has variants depending on message prehashing and context:

| Curve | Mode | Meaning |
| --- | --- | --- |
| Ed25519 | **Ed25519** | No prehash, no context (pure Ed25519) |
| Ed25519 | **Ed25519ctx** | No prehash, **with context** |
| Ed25519 | **Ed25519ph** | **Prehash** per RFC 8032; may have context |
| Ed448 | **Ed448** | No prehash; supports context, defaults to empty context |
| Ed448 | **Ed448ph** | **Prehash** per RFC 8032; may have context |

One side signing with Ed25519ctx and the other verifying with pure Ed25519 **is not the same mode**, even when using the matching key pair, same message bytes, and same algorithm name in `Signature.getInstance`.

**Distinguish two levels of selection:**

1. **Signature.getInstance("Ed25519")** or **Signature.getInstance("Ed448")** selects the algorithm tied to the curve.
2. **Signature.setParameter(EdDSAParameterSpec)** determines **prehash** and **context** among the variants supported by the provider.

Do not infer that writing Ed25519 as the `Signature` name forces it to be the pure variant. Java 15+ APIs support describing other RFC 8032 variants through `EdDSAParameterSpec`.

## 2. How EdDSAParameterSpec Defines the Mode

Two current constructors:

~~~java
EdDSAParameterSpec(boolean prehash);
EdDSAParameterSpec(boolean prehash, byte[] context);
~~~

These are **constructor signatures to explain the API**, not a standalone program. `EdDSAParameterSpec` belongs to package **java.security.spec**.

Mapping table:

| Signature algorithm | Parameter | Mode used |
| --- | --- | --- |
| Ed25519 | new EdDSAParameterSpec(false) | Pure Ed25519 |
| Ed25519 | new EdDSAParameterSpec(false, ctx) | Ed25519ctx |
| Ed25519 | new EdDSAParameterSpec(true) | Ed25519ph, no context supplied |
| Ed25519 | new EdDSAParameterSpec(true, ctx) | Ed25519ph, with context |
| Ed448 | new EdDSAParameterSpec(false) | Ed448, default empty context |
| Ed448 | new EdDSAParameterSpec(false, ctx) | Ed448, with context |
| Ed448 | new EdDSAParameterSpec(true) or (true, ctx) | Ed448ph, corresponding context |

Example inside a Java method:

~~~java
EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
EdDSAParameterSpec orders = new EdDSAParameterSpec(
        false, "orders-v1".getBytes(StandardCharsets.UTF_8));
EdDSAParameterSpec ordersPrehash = new EdDSAParameterSpec(
        true, "orders-v1".getBytes(StandardCharsets.UTF_8));
~~~

Requires importing **java.security.spec.EdDSAParameterSpec** and **java.nio.charset.StandardCharsets**. The three objects above represent three distinct configurations.

### Prehash Is Implemented by the Algorithm, Not Manual External Hashing

**prehash=true** selects the Ed25519ph or Ed448ph variant. It must not be read as an instruction to "manually call SHA-256 and pass the digest into `Signature.update()`."

- Ed25519ph uses the **SHA-512** prehash step defined by RFC 8032.
- Ed448ph uses the **SHAKE256** prehash step with the output rule in the RFC.
- The provider handles prehash logic when using `EdDSAParameterSpec`.
- The application still passes the **original message bytes** via **Signature.update(...)**, not replacing them with an application-computed digest unless the entire protocol is specifically designed that way.

**What to test:** A signature created with **prehash=false** cannot be verified with **prehash=true** merely because the private/public keys and context match. The test suite needs both the `false` outcome of mismatched configuration and the `true` outcome when **prehash=true matches on both sides**.

## 3. Context Is Part of the Cryptographic Contract

Context in EdDSA is a **`byte[]`** used for signature *domain separation*. For instance, a single application uses an EdDSA key to sign two message types:

- **"orders-v1"**: order business messages.
- **"invoices-v1"**: invoice business messages.

When the signer uses context `orders-v1` while the verifier uses `invoices-v1`, the original signature **fails verification** even when message, key, and prehash mode all remain identical.

Example:

~~~java
byte[] orderContext = "orders-v1".getBytes(StandardCharsets.UTF_8);
byte[] invoiceContext = "invoices-v1".getBytes(StandardCharsets.UTF_8);

EdDSAParameterSpec orders = new EdDSAParameterSpec(false, orderContext);
EdDSAParameterSpec invoices = new EdDSAParameterSpec(false, invoiceContext);
~~~

The snippet above is **illustrative code inside a method** with appropriate imports. When signing with `orders`, verifying with `invoices` must be tested as a negative case.

### Context Rules in the Java API

- **Context is at most 255 bytes long**. This is **bytes**, not Unicode character count.
- The two-parameter constructor **copies** the `byte[]` context. Passing **null** throws **NullPointerException**; a context longer than **255 bytes** throws **InvalidParameterException**.
- The one-parameter constructor creates a spec **without supplying a context**.
- **getContext()** returns **Optional<byte[]>**, which is `Optional.empty()` when absent, or an `Optional` holding a **copy** of the context when present.
- Context **need not be secret** yet must be agreed upon identically by both sides, e.g., as a stable protocol label.
- If context is represented as a `String`, both sides must agree on **UTF-8, normalization, letter case, and whitespace** before converting into `byte[]`.
- Context is not transmitted automatically inside the signature array; the verification service must know the right context from the protocol or trusted configuration.

**Common pitfall:** calling **getContext().orElse(new byte[0])** and constructing a new `EdDSAParameterSpec`. That loses the distinction between **no context** and **present empty context**, directly impacting non-prehash Ed25519 mode.

## 4. When Does Empty Context Differ from Absent Context?

Compare:

~~~java
EdDSAParameterSpec absent = new EdDSAParameterSpec(false);
EdDSAParameterSpec empty = new EdDSAParameterSpec(false, new byte[0]);
~~~

The snippet is illustrative. Both have zero useful context bytes in terms of length, yet **context presence** is data the API must preserve properly.

**For non-prehash Ed25519:**

- **absent** produces **pure Ed25519** mode.
- **empty** produces **Ed25519ctx with a 0-length context**.
- The two modes use different domain separation. A pure Ed25519 signature **fails verification** under an empty Ed25519ctx configuration.

**For non-prehash Ed448:**

- When context is not supplied, the effective context is empty per Ed448 mode.
- When `byte[0]` is supplied, the effective context remains empty.
- Therefore, in **non-prehash Ed448**, a signature created with the absent configuration can verify with an explicit empty context, provided other factors match.

The test suite in section 7 prints the exact two outcomes **false** (Ed25519) and **true** (Ed448) to demonstrate this difference.

Do not assume every EdDSA variant treats absent and empty identically. Always adhere to the **RFC 8032** and **EdDSAParameterSpec** contracts.

## 5. Using Signature Properly to Isolate Test Cases

Each test should change only **one condition** relative to the control case. Because **Signature** is stateful, each test should ideally create a new `Signature` object:

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(new EdDSAParameterSpec(
        false, "orders-v1".getBytes(StandardCharsets.UTF_8)));
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signatureBytes = signer.sign();
~~~

This is illustrative code inside a method with `privateKey`, `messageBytes`, and matching imports. When verifying, set matching parameters:

~~~java
Signature verifier = Signature.getInstance("Ed25519");
verifier.setParameter(new EdDSAParameterSpec(
        false, "orders-v1".getBytes(StandardCharsets.UTF_8)));
verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
~~~

**Order in the example:** choose algorithm → set `EdDSAParameterSpec` → `initSign`/`initVerify` → `update` → `sign`/`verify`. Creating a fresh `Signature` keeps tests independent of state, data, or parameters from previous tests.

Do not use the deprecated **Signature.setParameter(String,Object)** overload; use **setParameter(AlgorithmParameterSpec)** as shown above. A provider that does not support the required mode or parameters may throw **InvalidAlgorithmParameterException**; that is a configuration error, **not** proof that the message was tampered with.

## 6. Positive and Negative Test Matrix

Suppose the signer signs **"order=42;amount=100"** with **Ed25519ctx**, **context=orders-v1**, and **prehash=false**. Using the same key pair and signature, each of the following tests changes only the single factor under examination:

| Case | Verifying side | Verifying message | Expectation |
| --- | --- | --- | --- |
| Valid control | Ed25519ctx, orders-v1 | order=42;amount=100 | **true** |
| Different context | Ed25519ctx, invoices-v1 | Original message | **false** |
| Different mode | Ed25519ph, orders-v1 | Original message | **false** |
| Different message | Ed25519ctx, orders-v1 | order=42;amount=101 | **false** |
| Context omitted | Pure Ed25519, no context specified | Original message | **false** |
| Flip one bit in signature | Ed25519ctx, orders-v1 | Original message | **false** in example |
| Sign Ed25519ph and verify Ed25519ph | Prehash=true, orders-v1 on both sides | Original message | **true** |
| Sign Ed25519ph and verify pure Ed25519 | Prehash=false, no context | Original message | **false** |

**Why is a `true` control test mandatory?** A test suite where every case returns `false` might have a wrong **public key** or **Signature algorithm** from the start; it fails to prove basic signing and verification actually work.

Run the same control matrix for Ed448 if the application uses both curves. When switching from **Ed25519 to Ed448**, generate a **matching new key pair** to avoid turning a context test into an incompatible-key error.

Alongside invalid-data cases, add tests for **context over 255 bytes**, **null context**, **wrong-curve key**, **invalid signature format**, and **unsupported provider parameters**. Several cases must assert an **exception**, not just `verify(false)`.

## 7. Complete Java 17+ Program: Testing Both Curves

The program generates a key pair for each curve, intentionally verifies with a wrong context, wrong message, wrong prehash, omitted context, and mutated signature. It then tests signing and verifying with matching prehash and matching context to provide a **positive control** for the prehash variant.

Save the entire code as **`EdDSAModeContextDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class EdDSAModeContextDemo {
    private static byte[] context(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(String algorithm, PrivateKey key,
                               EdDSAParameterSpec parameters, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance(algorithm);
        signer.setParameter(parameters);
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(String algorithm, PublicKey key,
                                  EdDSAParameterSpec parameters,
                                  byte[] message, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.setParameter(parameters);
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    private static void exercise(String algorithm) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance(algorithm).generateKeyPair();

        byte[] message = context("order=42;amount=100");
        byte[] changed = context("order=42;amount=101");

        EdDSAParameterSpec pure = new EdDSAParameterSpec(false);
        EdDSAParameterSpec orders =
                new EdDSAParameterSpec(false, context("orders-v1"));
        EdDSAParameterSpec otherContext =
                new EdDSAParameterSpec(false, context("invoices-v1"));
        EdDSAParameterSpec prehash =
                new EdDSAParameterSpec(true, context("orders-v1"));

        byte[] signed = sign(algorithm, pair.getPrivate(), orders, message);
        System.out.println("[" + algorithm + "]");
        System.out.println("Same context/message: "
                + verify(algorithm, pair.getPublic(), orders, message, signed));
        System.out.println("Other context: "
                + verify(algorithm, pair.getPublic(), otherContext, message, signed));
        System.out.println("Other message: "
                + verify(algorithm, pair.getPublic(), orders, changed, signed));
        System.out.println("Other prehash mode: "
                + verify(algorithm, pair.getPublic(), prehash, message, signed));
        System.out.println("Context vs absent: "
                + verify(algorithm, pair.getPublic(), pure, message, signed));

        byte[] prehashedSignature = sign(algorithm, pair.getPrivate(), prehash, message);
        System.out.println("Prehash matches: "
                + verify(algorithm, pair.getPublic(), prehash, message, prehashedSignature));
        System.out.println("Prehash vs pure: "
                + verify(algorithm, pair.getPublic(), pure, message, prehashedSignature));

        EdDSAParameterSpec emptyContext =
                new EdDSAParameterSpec(false, new byte[0]);
        byte[] pureSignature = sign(algorithm, pair.getPrivate(), pure, message);
        System.out.println("Absent vs explicit empty context: "
                + verify(algorithm, pair.getPublic(), emptyContext, message, pureSignature));

        byte[] modified = signed.clone();
        modified[0] ^= 1;
        System.out.println("Modified signature: "
                + verify(algorithm, pair.getPublic(), orders, message, modified));
    }

    public static void main(String[] args) throws Exception {
        exercise("Ed25519");
        exercise("Ed448");
        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("256 byte context: accepted");
        } catch (InvalidParameterException e) {
            System.out.println("256 byte context: InvalidParameterException");
        }
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac --release 17 -encoding UTF-8 EdDSAModeContextDemo.java
java EdDSAModeContextDemo
~~~

**Exact stdout** after compiling with `--release 17` and running successfully on **JDK 24**:

~~~text
[Ed25519]
Same context/message: true
Other context: false
Other message: false
Other prehash mode: false
Context vs absent: false
Prehash matches: true
Prehash vs pure: false
Absent vs explicit empty context: false
Modified signature: false
[Ed448]
Same context/message: true
Other context: false
Other message: false
Other prehash mode: false
Context vs absent: false
Prehash matches: true
Prehash vs pure: false
Absent vs explicit empty context: true
Modified signature: false
256 byte context: InvalidParameterException
~~~

### Explaining the Results

1. **Same context/message: true:** signed and verified with the same key, algorithm, mode, context, and message bytes.
2. **Other context: false:** kept all else equal, changed only context from `orders-v1` to `invoices-v1`; the signature no longer verifies.
3. **Other message: false:** changed amount from 100 to 101 while keeping context and mode.
4. **Other prehash mode: false:** verification variant `prehash=true` differs from signing variant `prehash=false`.
5. **Context vs absent: false:** signature signed with context `orders-v1` is not verified when omitting context.
6. **Prehash matches: true:** proves `prehash=true` is not an always-failing configuration; when both sides match, it works.
7. **Prehash vs pure: false:** a prehash signature is not automatically compatible with non-prehash mode.
8. **Absent vs explicit empty context:** **false for Ed25519**, **true for Ed448** when `prehash=false`; this is the context-presence trap.
9. **Modified signature: false:** the program flips one bit in a copy of the signature. For a signature malformed in another way, a provider may throw `SignatureException`.
10. **256 byte context: InvalidParameterException:** checks the context length boundary.

The program uses randomly generated key pairs on each run, yet prints neither private keys nor signatures. The true/false outcomes here are constructed and verified cases, independent of specific key values.

The line **`import java.util.Arrays`** is unused in the example and can be removed in real projects; it does not affect compilation or execution.

## 8. Reading Test Results: `false` Does Not Cover Every Error Type

**Signature.verify(...) == false** means the signature is **invalid for the specific data, key, algorithm, and parameters used in that verification call**. It does not tell you whether the mismatch was in context, message, prehash, or key.

| Situation | What should be observed |
| --- | --- |
| Different context, mode, or message with well-formed signature | **`false`** in the test suite |
| Signature with one bit flipped | **`false`** in the example; may throw an exception for malformed signature bytes |
| Wrong key type or incompatible curve | **`InvalidKeyException`** may occur at `initSign`/`initVerify` |
| Provider does not support EdDSA parameters | **`InvalidAlgorithmParameterException`** may occur at `setParameter` |
| Signature structural error or engine state error | **`SignatureException`** may occur |
| Context longer than 255 bytes | **`InvalidParameterException`** when creating `EdDSAParameterSpec` |
| `context=null` in two-parameter constructor | **`NullPointerException`** |
| Provider lacks Ed25519 or Ed448 | **`NoSuchAlgorithmException`** at `getInstance` |

Never catch every exception and return `false` without logging the cause to observability systems. **Configuration errors, provider support errors, and invalid signatures are three distinct issues**.

## 9. Controlling Message Bytes and Domain Separation

For tests to be meaningful, ensure messages on both sides have the **exact same byte sequence**. If one side uses UTF-8 while the other uses another charset, or one changes LF to CRLF, `verify=false` can occur even with identical context and mode.

A good workflow:

1. Choose an immutable message representation, e.g., raw UTF-8 of a snapshot with a stable schema.
2. If Unicode normalization or JSON canonicalization is needed, specify the **canonicalization algorithm version** and execute it identically before signing and before verifying.
3. Choose context as a **contractual `byte[]`**; never take it from an unvalidated unbounded string.
4. Explicitly specify prehash mode; avoid relying on defaults not stated in the protocol document.
5. Call `Signature.update` with the exact selected message bytes; do not add or drop fields automatically.
6. After `verify`, check business context: what permissions the sender holds, whether the message is still valid, and whether it is a replay.

### Context Differs from Prepending a Prefix to the Message

Suppose pure Ed25519 signs a concatenated string:

~~~java
byte[] payload = ("orders-v1:" + message)
        .getBytes(StandardCharsets.UTF_8);
~~~

This is **application-layer message concatenation**, not equivalent to Ed25519ctx with context `"orders-v1"`. Ed25519ctx's context enters the cryptographic formula according to **RFC 8032** rules, rather than being replaceable by arbitrary string concatenation. Both sides must agree on the exact same method.

**Context does not prevent replay on its own.** If endpoint/audience/timestamp/nonce protection is needed, embed those fields in the signed message with an unambiguous schema and validate them at the application layer.

## 10. Prehash Is Not Splitting `Signature.update` Calls

Tests should dispel a common misconception: calling `update` in multiple chunks **does not automatically switch to Ed25519ph**.

- **prehash=true** is a **standardized EdDSA mode**.
- Calling `update(byte[])` once or `update(byte[], offset, len)` multiple times still processes the total updated byte sequence without **changing prehash mode**.
- If you manually call `MessageDigest` on the message and pass the digest bytes to `Signature.update`, you have changed the message being signed, unless the protocol explicitly specifies that step.
- Do not enable `prehash=true` just because data is large or assuming it is "always faster"; protocol compatibility comes first.

In systems interoperating between Java and other libraries, check both variant names **Ed25519ph**, **Ed25519ctx**, **Ed448ph** and context rules. Do not assume all libraries use only a boolean `prehash` parameter like Java.

## 11. Extending the Test Suite for Real Applications

Beyond the standalone example, an integration test suite should include:

- **Known-answer tests from RFC 8032:** use published public/private key and signature test vectors for the variants actually used by the system.
- **Positive control**: successful sign/verify with matching message, key, mode, and context.
- **Wrong context**: 1-byte difference; length difference; Unicode encoding difference; present vs. absent context.
- **Wrong mode**: Ed25519ctx vs. Ed25519ph; Ed448 vs. Ed448ph; absent/empty variants.
- **Wrong message**: 1-byte flip, newline change, or serialization change if text input is defined by the protocol.
- **Wrong signature**: 1-bit flip, wrong length, bad Base64 decode; handle both `false` and exceptions.
- **Wrong key**: matching algorithm with a different public key; wrong algorithm/curve asserting `InvalidKeyException`.
- **Parameter boundaries**: 0, 1, 255, and 256 context bytes; null.
- **Interoperability**: same message, key, mode, and context across supported providers/libraries; compare against RFC test vectors.
- **Operational safeguards**: do not log secrets, keys must be authenticated, enforce anti-replay protection and key lifecycle management.

When distinguishing results, record **case name, curve, prehash, context ID, message length, and error type**; never print private keys, seeds, or sensitive payloads. Do not jump to a single conclusion for a rejected signature without inspecting input parameters first.

## 12. Common Mistakes

1. **Testing only message changes, not context/mode.** Easily misses incompatible EdDSA configurations.
2. **Assuming EdDSA only has pure Ed25519 and pure Ed448.** RFC 8032 defines context and prehash variants.
3. **Enabling prehash on one side while keeping the old mode on the other.** Signatures cannot verify across different variants.
4. **Assuming empty context equals no context for Ed25519.** Pure Ed25519 differs from empty-context Ed25519ctx.
5. **Measuring context length in characters instead of bytes.** The limit is 255 bytes.
6. **Passing null to the two-parameter constructor to mean absent.** The API throws `NullPointerException`; use the one-parameter constructor.
7. **Manually hashing the message and calling `EdDSAParameterSpec(true)`.** That signs a different message and does not replace RFC prehashing.
8. **Manually concatenating context onto the message expecting Ed25519ctx compatibility.** Those two domain separation mechanisms are not identical.
9. **Equating `verify(false)` with `InvalidKeyException`.** Key incompatibility is a separate configuration error.
10. **Omitting a `true` control test.** If all verifications return `false`, you never know whether the system ever worked.
11. **Using the default charset to build context.** Signing and verifying sides can get different bytes.
12. **Reusing stateful `Signature` across requests/threads.** Easily mixes data and configuration.
13. **Thinking having a context removes the need to authenticate the public key.** A signature with an untrusted public key proves no identity.
14. **Verifying successfully and skipping replay/audience checks.** Signatures do not prevent replay on their own.
15. **Failing to isolate provider errors in cross-platform integration.** Some providers do not support all modes; never silently switch to another mode.

## 13. Self-Check

**Question 1.** Signing with Ed25519ctx, context `orders-v1`, and message M, then verifying with the same key and M but context `invoices-v1`—what happens?  
**Answer:** Verification fails because the context bytes differ.

**Question 2.** Can an Ed25519ph signature verify under Ed25519ctx with the same context and message?  
**Answer:** No, the prehash mode differs.

**Question 3.** Does Ed25519 `prehash=false` with absent context differ from explicit `byte[0]`?  
**Answer:** Yes. Absent is pure Ed25519; explicit `byte[0]` is empty-context Ed25519ctx.

**Question 4.** Do Ed448 `prehash=false` with absent context and explicit `byte[0]` differ?  
**Answer:** No; both configurations use an effective empty context.

**Question 5.** When creating `EdDSAParameterSpec` with a 256-byte context, what error occurs?  
**Answer:** `InvalidParameterException`.

**Question 6.** With the same mode/context, if one byte of the message is modified, can the original signature verify?  
**Answer:** No, because the signature authenticates the original byte sequence.

**Question 7.** If `verify=false`, is the message definitely wrong?  
**Answer:** No. Context, mode, key, or signature might be wrong; each factor must be checked.

**Question 8.** Does `prehash=true` require the application to compute SHA-512 before `Signature.update`?  
**Answer:** No. The provider executes prehash per the EdDSA variant and RFC 8032.

## 14. Key Takeaways

**An EdDSA signature only verifies when cryptographic parameters and message bytes match.** In Java, **EdDSAParameterSpec** controls **prehash** and **context**; use the exact matching constructor and never equate absent context with empty context on Ed25519. A good test suite includes a **true control**, **mode mismatch**, **context mismatch**, **modified message**, **modified signature** cases, and asserts **distinct API errors separately**.

## Official References

- Oracle, **EdDSAParameterSpec**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- Oracle, **Signature**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html
- Oracle, **KeyPairGenerator**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyPairGenerator.html
- IETF, **RFC 8032 – Edwards-Curve Digital Signature Algorithm (EdDSA)**: https://www.rfc-editor.org/rfc/rfc8032