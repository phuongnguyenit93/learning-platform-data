# False Results vs. SignatureException When Verifying Digital Signatures in Java

## Objectives

With the `java.security.Signature` API, calling `verify(...)` **does not have only two simple "true/false" outcomes**. When the object is initialized in the right mode and verification runs normally, it returns `true` or `false`. In other situations—such as being uninitialized, in the wrong mode, receiving a malformed signature, or the engine being unable to process the data—the call can throw **`SignatureException`**. Additionally, certain invalid argument errors are reported via **`IllegalArgumentException`**.

This lesson belongs to the **Signing and Verification** section in Java 15. You will:

1. Distinguish accurately between `verify(...) == false` and `SignatureException`.
2. Remember the `getInstance → initVerify → update → verify` lifecycle, the reset state after a completed verification, and how to recover after an exception.
3. Understand why **a wrong signature can return `false`**, whereas a **structurally malformed signature can return `false` *or* throw an exception** depending on the algorithm/provider.
4. Handle three clear business outcomes: **valid**, **invalid**, and **processing error**; never let an error turn into successful authentication.
5. Write a program runnable on **JDK 17+** with **Ed25519**, an algorithm supported by Java since Java 15, and test 11 scenarios.

**Scope of current knowledge:** The `Signature`, `KeyPairGenerator`, and Ed25519 APIs remain in use in modern Java. This lesson does not recommend MD5 or SHA-1 signatures for new designs, uses no internal/legacy APIs, and does not depend on preview flags.

## 1. Meaning of the Three Outcomes from `verify`

Suppose you have a `Signature verifier` in VERIFY state, a trusted public key, a message byte array, and a signature byte array:

```java
boolean valid = verifier.verify(signatureBytes);
```

API behavior is described as follows:

| Outcome | API Meaning | Security Handling |
| --- | --- | --- |
| Returns `true` | The signature verified successfully for the message bytes, public key, and algorithm in use | Proceed only if the **key is trusted**, the message is valid, and all business rules also pass |
| Returns `false` | The signature **failed to verify** for the data/key/algorithm under check | **Reject**; do not accept the message as validly signed |
| Throws `SignatureException` | The engine did not complete normally: possibly uninitialized, wrong state, malformed signature encoding/type, or algorithm/provider could not process the data | **Reject**, while recording/monitoring this as a processing or input error; never convert to `true` |

**Core point:** `false` is the **boolean result of a signature check**; `SignatureException` is **an exception reporting that the check did not complete normally per the API contract**. Neither grants permission to accept the data, yet **they should not be treated as having the same operational meaning**.

Common mistake:

```java
// Critical bug: turning an error into acceptance.
try {
    return verifier.verify(signatureBytes);
} catch (SignatureException error) {
    return true; // ABSOLUTELY NEVER
}
```

Conversely, always turning every `false` into a system exception also loses signal: a mismatched signature is an **ordinary** unaccepted input condition in many protocols, not necessarily a system bug.

## 2. Preconditions That Must Hold Before Calling `verify`

Standard verification path:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(trustedPublicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

This is an **excerpt inside a method**, with `trustedPublicKey`, `messageBytes`, and `signatureBytes` already supplied with proper types.

Each step has a distinct meaning:

- `Signature.getInstance("Ed25519")` creates an engine via a JCA provider. If the algorithm is absent from the chosen provider, it can throw `NoSuchAlgorithmException`.
- `initVerify(PublicKey)` sets **VERIFY mode** and the public key. If the key is unsuitable, it can throw `InvalidKeyException`.
- `update(...)` feeds message bytes into the verification state. It can be called multiple times in exact order; **it does not yet produce a true/false result**.
- `verify(signatureBytes)` evaluates the binary signature over the bytes fed to `update`; returns `boolean` or throws `SignatureException`.

**Never replace `initVerify` with `initSign` and expect `verify` to work.** The two modes use two different kinds of keys.

### Easy-to-Remember State Diagram

```text
getInstance(...)
      |
      v
UNINITIALIZED
      |
 initVerify(publicKey)
      |
      v
    VERIFY
      |
 update(messageBytes)
      |
      v
 verify(signatureBytes)
      |
      +-- true  --> valid verification, resets message data
      |
      +-- false --> invalid, resets message data
      |
      +-- SignatureException --> reject; reinitialize
                               or create a new engine before reuse
```

A `verify` call that **completes with a boolean value** returns the object to the state right after `initVerify`: you can `update` a new message and `verify` again with the same key. After an **exception**, the safe approach is to call `initVerify` again or create a new `Signature`; do not guess whether the buffer or provider state remains usable.

## 3. Which Cases Typically Return `false`?

### 3.1. Message Modified After Signing

```java
byte[] original = "payload".getBytes(StandardCharsets.UTF_8);
byte[] changed = "Payload".getBytes(StandardCharsets.UTF_8);

// Signature was created over original, but verifier.update(changed).
```

Uppercase `P` and lowercase `p` produce different bytes. A valid signature for `original` is invalid for `changed`. With a properly formatted signature created from the matching key pair, this case normally produces `verify(...) == false`.

Other modifications also affect bytes: adding spaces, changing line endings `\n` to `\r\n`, reordering JSON fields, or changing string encoding.

### 3.2. Using a Public Key Not Paired with the Signing Private Key

If a message was signed with A's private key and the recipient verifies with B's public key, the check mismatches and normally returns `false` for a validly formatted signature.

**Distinction:** B's public key is a **structurally valid key** yet **not the right key**. This differs from `InvalidKeyException` raised when `initVerify` rejects the input key. Nor is a validly formatted public key automatically trusted: the application must verify key identity/origin via PKI, a trust store, or its own policy.

### 3.3. Wrong Bytes or Wrong `update` Order

```java
// Signer:
signer.update(part1);
signer.update(part2);

// Verifier:
verifier.update(part2);
verifier.update(part1); // Wrong order.
```

Both sides must feed the **exact same sequence of bytes**. Splitting data into multiple chunks is valid if order and total byte count are unchanged; Java inserts no separators. If the signer feeds `A || B` and the verifier feeds `B || A`, the signature will not match.

### 3.4. Do Not Arbitrarily Flip Signature Bytes Alone to Prove `false`

Changing a byte of the **message** is a relatively stable negative test: the original signature keeps its valid structure, yet fails to match the new content.

If you flip bytes of the **signature itself**, it may become a signature with **invalid encoding or wrong length**. Depending on the algorithm and provider, `verify` may return `false` **or throw `SignatureException`**. Therefore, asserting "corrupting a signature must always return false" is not an assumption that holds universally across all algorithms/providers.

## 4. When Does `SignatureException` Occur?

`SignatureException` is a **checked exception** in `java.security`. The `Signature.verify` documentation permits this exception when the object is improperly initialized, the signature is malformed or the wrong type, or the algorithm cannot process the data.

### 4.1. Calling `verify` Before `initVerify`

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.verify(signatureBytes); // SignatureException
```

The object is still in **UNINITIALIZED** state. There is no public key configured for verification. This is a **lifecycle error**, not a `false` outcome for an invalid signature.

### 4.2. Calling `verify` in SIGN Mode

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(messageBytes);
signer.verify(signatureBytes); // SignatureException
```

This is also a lifecycle error: the object was initialized to **sign**, yet the code asks to **verify**. To verify, create a separate engine or call `initVerify(publicKey)`.

Do not "catch Exception and retry the opposite operation" in unclear chains; structure signing and verification paths cleanly from the start.

### 4.3. Malformed Encoding or Wrong Length in the Signature

For Ed25519, a standard signature is **64 bytes** long. An array `new byte[0]` is not a valid Ed25519 signature. A provider may throw `SignatureException` upon encountering an unacceptable signature format; some engines may reject with `false`.

```java
verifier.initVerify(publicKey);
verifier.update(messageBytes);
try {
    boolean accepted = verifier.verify(new byte[0]);
    // If false is returned: signature is rejected.
} catch (SignatureException malformed) {
    // If exception is thrown: must also reject, and handle error structurally.
}
```

**Do not design APIs assuming "every wrong-length signature always throws `SignatureException`" across all providers**, nor assume flipping an arbitrary signature byte only returns `false`. The security contract is **accept only when returning `true` with no errors**.

### 4.4. Engine/Provider Failure During Processing

A provider may be unable to process input or encounter a failure executing the algorithm. `SignatureException` is also how the API reports several of these failures. Depending on the situation, unchecked provider exceptions can also occur; production code must never mask serious failures by returning an accepted result.

Distinguishing **error types** aids diagnostics:

| Location / Operation | Typical Error | How It Differs from `false` |
| --- | --- | --- |
| `getInstance("UnknownAlg")` | `NoSuchAlgorithmException` | Could not obtain an engine |
| `initVerify(invalidKey)` | `InvalidKeyException` | Key unsuitable/unaccepted |
| `update(...)` before init | `SignatureException` | Wrong state |
| `verify(...)` before init or in SIGN mode | `SignatureException` | Wrong state |
| `verify(...)` with malformed signature | `false` **or** `SignatureException` | Unacceptable signature input |
| `verify(sig, -1, len)` | `IllegalArgumentException` | Invalid slice range arguments |
| Syntax error in Base64 decode | `IllegalArgumentException` from Base64 decoder | Failed before reaching cryptographic check |
| `verify(...)` on well-formed signature that mismatches message | `false` | Signature matching produced a negative result |

In any situation without a `true` outcome, the request **is not authenticated**. You can categorize errors for monitoring, but never "fall back to accepting."

## 5. `verify(byte[])` and `verify(byte[], offset, length)`

Both overloads return `boolean` and can throw `SignatureException`. For a packet containing a signature at a specific slice:

```java
boolean valid = verifier.verify(signatureBuffer, offset, signatureLength);
```

Notes:

- `offset` is the starting index, `length` is the **number of bytes**, not the end index.
- `signatureBuffer` must be non-null; `offset` and `length` non-negative; slice within array bounds.
- Slice range errors such as `offset = -1` or `length` exceeding array bounds cause **`IllegalArgumentException`**, not `false`.
- `verify(signatureBytes)` uses the entire signature byte array. Calling `verify(signatureBytes, offset, length)` does not mean you verified the message too: the message must have been fed into `update` **beforehand**.
- Do not confuse the signature slice of `verify` with `update(message, offset, length)`, which selects a slice of the **signed/verified message**.

When receiving network input, validate packet length and structure before slicing. For protocols with fixed signature lengths (such as 64-byte Ed25519), validate input length per the protocol contract, while still handling `verify` returning `false` or throwing an exception.

## 6. Designing Business Outcome Flows: VALID, INVALID, ERROR

A cleaner design than conflating `false` and exceptions distinguishes **three states**:

```text
                                  +-- true ------------> VALID
initVerify -> update -> verify ---|
                                  +-- false -----------> INVALID
                                  |
                                  +-- exception -------> ERROR
                                                           (do not accept)
```

Practical meaning:

- **VALID:** the algorithm verified the signature successfully with a public key bound to a trusted identity/origin, and other business checks also pass.
- **INVALID:** the algorithm ran and returned a mismatch. Possible causes include a modified message, wrong key, invalid signature, or differently canonicalized data.
- **ERROR:** no successful verification verdict was reached because environment, state, input, provider, or format prevented the check from completing as expected. This path must **fail closed** just like INVALID for authorization, while recording suitable diagnostics.

Illustrative application skeleton assuming key/byte variables exist:

```java
enum Verdict { VALID, INVALID, ERROR }

static Verdict classify(
        java.security.PublicKey trustedPublicKey,
        byte[] message,
        byte[] signature) {
    try {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublicKey);
        verifier.update(message);
        return verifier.verify(signature)
                ? Verdict.VALID
                : Verdict.INVALID;
    } catch (java.security.GeneralSecurityException ex) {
        // Do not expose sensitive data in logs.
        // Record error type for investigation and reject authentication.
        return Verdict.ERROR;
    }
}
```

This is a **method excerpt**, not a standalone Java file: it requires importing `java.security.Signature` and declaring the enum in a suitable class. In real applications, log/monitor errors per policy, return appropriate status codes at API boundaries, and decide whether `IllegalArgumentException` (malformed input) should map to a separate ERROR path. Never "swallow" operational errors merely to return `false` with no diagnostics.

**Trust note:** `verify(...) == true` does not automatically prove the public key belongs to the expected sender. Never pull a public key from the unauthenticated payload itself and treat any signature verifiable by it as trustworthy.

## 7. Complete Java Program: `true`, `false`, and Exceptions

This program compiles and runs on **JDK 17 and later**. It uses Ed25519 supported since Java 15, generates a temporary key pair for learning purposes, and tests boolean results, state exceptions, and argument exceptions.

The program **does not depend** on whether a specific provider rejects an empty signature with `false` or `SignatureException`: both are recognized as *rejected*. That is intentional so tests avoid enforcing behavior not guaranteed by the shared contract.

Save the file **`SignatureResultDemo.java`** in UTF-8:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.SignatureException;

public final class SignatureResultDemo {
    private static void check(String label, boolean ok) {
        if (!ok) {
            throw new AssertionError(label + " failed");
        }
        System.out.println(label + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keys = generator.generateKeyPair();
        byte[] message = "Du lieu can ky".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();
        check("signatureLength", signature.length == 64);

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        check("validTrue", verifier.verify(signature));

        byte[] changedMessage = message.clone();
        changedMessage[0] ^= 1;
        verifier.update(changedMessage);
        check("changedMessageFalse", !verifier.verify(signature));

        // A completed verify resets to the state after initVerify.
        verifier.update(message);
        check("validAfterFalse", verifier.verify(signature));

        KeyPair unrelated = generator.generateKeyPair();
        verifier.initVerify(unrelated.getPublic());
        verifier.update(message);
        check("wrongKeyFalse", !verifier.verify(signature));

        Signature neverInitialized = Signature.getInstance("Ed25519");
        boolean noInitRejected = false;
        try {
            neverInitialized.verify(signature);
        } catch (SignatureException expected) {
            noInitRejected = true;
        }
        check("verifyBeforeInitException", noInitRejected);

        boolean wrongModeRejected = false;
        try {
            signer.verify(signature);
        } catch (SignatureException expected) {
            wrongModeRejected = true;
        }
        check("verifyInSignModeException", wrongModeRejected);

        Signature malformed = Signature.getInstance("Ed25519");
        malformed.initVerify(keys.getPublic());
        malformed.update(message);
        boolean malformedRejected = false;
        try {
            malformedRejected = !malformed.verify(new byte[0]);
        } catch (SignatureException expected) {
            malformedRejected = true;
        }
        check("malformedRejected", malformedRejected);

        Signature invalidRange = Signature.getInstance("Ed25519");
        invalidRange.initVerify(keys.getPublic());
        invalidRange.update(message);
        boolean invalidRangeRejected = false;
        try {
            invalidRange.verify(signature, -1, signature.length);
        } catch (IllegalArgumentException expected) {
            invalidRangeRejected = true;
        }
        check("badRangeIllegalArgument", invalidRangeRejected);

        // Reinitializing is safe after any failed operation.
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        check("reinitAfterFailure", verifier.verify(signature));

        // Base64 is transport encoding, not verification.
        byte[] decoded = java.util.Base64.getDecoder().decode(
                java.util.Base64.getEncoder().encodeToString(signature));
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        check("base64RoundTrip", verifier.verify(decoded));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SignatureResultDemo.java
java SignatureResultDemo
```

**Exact stdout (verified):**

```text
signatureLength=PASS
validTrue=PASS
changedMessageFalse=PASS
validAfterFalse=PASS
wrongKeyFalse=PASS
verifyBeforeInitException=PASS
verifyInSignModeException=PASS
malformedRejected=PASS
badRangeIllegalArgument=PASS
reinitAfterFailure=PASS
base64RoundTrip=PASS
```

### Explanation of Key Checks

- `validTrue=PASS`: right message, right key pair, and validly generated signature.
- `changedMessageFalse=PASS`: modifying one byte **in the message**, without modifying signature bytes, makes verification return a mismatch.
- `validAfterFalse=PASS`: a `verify` call returning `false` has completed; the engine can `update` again with the right message and verify successfully without assuming the previous message lingers in the buffer.
- `wrongKeyFalse=PASS`: the signature still has valid Ed25519 format, yet the public key comes from another pair.
- `verifyBeforeInitException=PASS`: `initVerify` was not called; not a boolean `false` case.
- `verifyInSignModeException=PASS`: engine is in SIGN mode after `initSign/sign`, so `verify` is rejected.
- `malformedRejected=PASS`: empty signature is rejected; the code allows the engine to return `false` or throw `SignatureException`. The test avoids enforcing a single provider-specific behavior.
- `badRangeIllegalArgument=PASS`: `offset=-1` violates the slice overload contract, so **`IllegalArgumentException`** must be caught rather than conflating it with `SignatureException`.
- `reinitAfterFailure=PASS`: reinitializing with the right key and supplying the exact bytes verifies successfully.
- `base64RoundTrip=PASS`: Base64 only encodes/decodes a signature as text for transport; **the deciding step remains `verify`**.

Key pairs are created ephemerally per run so signature bytes change with the key; assert only stable invariants such as Ed25519 length and verification outcomes, without hard-coding binary signatures.

## 8. Base64 Errors, Binary Signatures, and Protocol Data

In many APIs, signatures travel over JSON or HTTP via Base64:

```java
String encoded = Base64.getEncoder().encodeToString(signatureBytes);
byte[] bytes = Base64.getDecoder().decode(encoded);
```

This snippet assumes `java.util.Base64` is imported and `signatureBytes` exists. Decoding itself **does not prove the signature is valid**. If Base64 is syntactically invalid, the decoder can throw `IllegalArgumentException` **even before reaching `verify`**.

A sensible receive flow:

1. Validate request size limits and payload structure to avoid unbounded allocations.
2. Obtain the **origin-authenticated** public key for the appropriate identity/key ID.
3. Decode the signature per protocol encoding, checking required minimum length/format.
4. Identify the **exact signed message bytes**; avoid parsing and re-serializing differently when the protocol signs raw bytes.
5. Call `initVerify → update → verify`.
6. Accept only when `verify` returns `true` and all business checks pass. On `false` or exception, reject; categorize errors for diagnostics without leaking sensitive data in logs.

For Ed25519, a standard signature is 64 bytes long. Length checking is a good input validation step, yet **never replaces cryptographic verification**. A random 64-byte array will still be invalid.

## 9. What to Test So `false` and Exceptions Are Not Confused

### 9.1. Behavior Matrix for Unit Tests

| Test Case | Input / State | Expected |
| --- | --- | --- |
| Valid signature | right message, public key, and signature | `verify` returns `true` |
| Modified message | old signature, message altered by 1 byte | `verify` returns `false` |
| Wrong key pair | right message/signature, different public key | `verify` returns `false` |
| Uninitialized | `getInstance` then `verify` | `SignatureException` |
| Wrong mode | `initSign` then `verify` | `SignatureException` |
| Wrong-length signature | e.g., `new byte[0]` for Ed25519 | Must **be rejected**; `false` or `SignatureException` per provider |
| Invalid signature slice | `offset < 0` in slice overload | `IllegalArgumentException` |
| After a `false` call | `update` original message then `verify` again | `true` if signature is valid |
| After an exception | reinitialize engine then verify properly | verifies cleanly, independent of prior error state |
| Signature passed through Base64 | encode/decode then verify | still `true` if bytes unchanged |

Tests should assert the **exact exception type** where guaranteed by the API. For malformed signatures, do not assume how every provider distinguishes `false` vs. `SignatureException` if the specification does not mandate a single behavior. Ignoring this distinction makes tests pass only on one engine.

### 9.2. JUnit Jupiter Example (Assuming JUnit Dependency Present)

```java
// Snippet inside a test class importing JUnit and Java Security.
@Test
void tamperedMessageIsNotVerified() throws Exception {
    var keys = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();

    byte[] original = "ok".getBytes(StandardCharsets.UTF_8);
    Signature signer = Signature.getInstance("Ed25519");
    signer.initSign(keys.getPrivate());
    signer.update(original);
    byte[] signature = signer.sign();

    byte[] tampered = "no".getBytes(StandardCharsets.UTF_8);
    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(keys.getPublic());
    verifier.update(tampered);

    assertFalse(verifier.verify(signature));
}
```

This is **illustrative code inside a JUnit class**, not standalone compilable with plain `javac` unless the project has JUnit and proper imports. The unit test expresses the exact `false` expectation for a modified message; add `assertThrows(SignatureException.class, ...)` tests for calling `verify` before init and in the wrong mode.

Not every "failed to verify" case should surface as the same exception at the HTTP layer. An application may return a uniform access-denied response externally to avoid leaking information, while internal monitoring still distinguishes normal verification mismatches, malformed input, and system errors.

## 10. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| `catch (SignatureException) { return true; }` | Processing failure grants authentication | **Fail closed**: always reject unless `true` is returned |
| Always treating `verify == false` as "broken provider" | A mismatched signature is normally a valid check outcome | Record INVALID, do not automatically blame system failure |
| Thinking all malformed signatures only return `false` | API permits `SignatureException` on wrong encoding/type | Handle both boolean and exception |
| Thinking all wrong-length signatures must throw an exception | Depends on algorithm/provider | Assert rejection without forcing a single outcome across all engines |
| Seeing `SignatureException` and retrying on the same engine | Post-error state may not match expectations | Call `initVerify` again or create a new engine |
| Calling `verify` before `initVerify` | No key yet, wrong state | Initialize in the right mode before `update/verify` |
| Calling `verify` on a signer in SIGN mode | Cannot verify while in signing mode | Use a verifier instance with `initVerify` |
| Confusing `verify(sig, offset, len)` with message chunking | Slices signature data by mistake | `update` feeds message; `verify` slices signature |
| Catching `SignatureException` to handle `offset < 0` | Slice overload throws `IllegalArgumentException` | Validate bounds and catch the right exception type |
| Passing Base64 string bytes straight to `verify` | Base64 bytes differ from raw signature bytes | Decode Base64 first; check size |
| Relying on `verify == true` with an attacker-supplied public key | Signature can match an untrusted key | Authenticate public key origin / trust policy |
| Signing strings using the default charset | Bytes can differ between two systems | Pick UTF-8 or contract-mandated normalization |
| Matching messages based on visual appearance | Whitespace, newlines, JSON field order may differ | Inspect exact raw/canonical bytes |
| Sharing one `Signature` instance across threads | Engine holds message/key state and mixes data | Create per request or isolate state properly |
| Hard-coding exact exception message text | Provider/JDK may change messages | Assert exception type and handling branch |

## 11. Self-Check Exercises

**Exercise 1.** A properly formatted signature was created over `"hello"`. You verify that signature against `"Hello"` using the same public key. What is the typical result?

**Answer:** `false` because the message bytes differ; do not expect `SignatureException` merely because the message was modified.

**Exercise 2.** A fresh `Signature` from `getInstance` has not called `initVerify`. If you call `verify(signatureBytes)`, what result should you check for?

**Answer:** It reports a state error via `SignatureException`, not a boolean `false` "wrong signature."

**Exercise 3.** Why shouldn't a test with `new byte[0]` always require `assertFalse(verifier.verify(...))` for every provider?

**Answer:** A structurally invalid signature may be rejected via `false` or `SignatureException` depending on the algorithm/provider. The key contract is **not accepting an empty signature**.

**Exercise 4.** After `verify(...)` returns `false` normally, can you reuse the same verifier with the existing public key to check another message?

**Answer:** Yes. A completed `verify` call resets the engine back to the state after `initVerify`; you must `update` the bytes of the **new message**. After an exception, actively reinitialize.

**Exercise 5.** What error should `verify(signatureBytes, -1, signatureBytes.length)` report?

**Answer:** `IllegalArgumentException` due to invalid slice arguments, distinct from `SignatureException` for state or signature-checking failures.

**Exercise 6.** A server returns success when `verify` throws `SignatureException`, reasoning that an error does not prove the signature is wrong. Is that right?

**Answer:** No. **Without successful verification, nothing may be accepted.** The server must fail closed; it can log ERROR distinctly from INVALID for operations, yet neither grants trust in the message.

## Key Takeaways

`Signature.verify(...)` has three practical outcomes to distinguish: **`true`** means the signature verified against the bytes and key under check; **`false`** means the check completed yet failed to match; **`SignatureException`** means an error prevented normal completion (such as wrong state or invalid signature encoding). Malformed signatures may return `false` **or** throw an exception depending on the provider; slice-bounds errors on the overload can also raise `IllegalArgumentException`. The safe path is always **`initVerify → update → verify`**, accepting only on `true` with an origin-authenticated key; after an exception, reinitialize or create a new instance.

### Official, Currently Applicable References

- [Java SE 17 — java.security.Signature: verify, SignatureException, and lifecycle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html)
- [Java SE 17 — SignatureSpi: engineVerify and error forms](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SignatureSpi.html)
- [Java Cryptography Architecture Reference Guide — Signature states and usage](https://docs.oracle.com/en/java/javase/17/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 17 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyPairGenerator.html)
- [JEP 339 — EdDSA official since Java 15](https://openjdk.org/jeps/339)
