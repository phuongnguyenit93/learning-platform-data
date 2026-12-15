# initSign, update, sign Following the Proper Lifecycle in Java 15+

## Lesson Objectives

In Java, `java.security.Signature` is the standard API for **creating and verifying digital signatures**. It operates according to a **stateful lifecycle**: select an algorithm, initialize with a key, supply the exact message bytes, and then finish with `sign()` or `verify(...)`. If called in the wrong order, if you forget to convert strings to bytes using a consistent standard, or if you accidentally reuse data from a previous message, the signature may be invalid or the application may suffer security bugs.

This lesson focuses on the **`initSign → update → sign` sequence** and how to verify the entire lifecycle using modern Java APIs. You will:

- Understand the meaning of `Signature.getInstance(...)`, `initSign(PrivateKey)`, `update(...)`, and `sign()`.
- Distinguish the **signing** path from the **verification** path: `initVerify(PublicKey) → update → verify(signatureBytes)`.
- Know what state a `Signature` object retains after `sign()` or `verify()` succeeds.
- Write multiple `update` calls properly for one message, or use `update(byte[], offset, len)` to process data in chunks.
- Avoid common mistakes such as forgetting `initSign`, calling `sign` in `VERIFY` mode, signing text with a different charset from the recipient, or using the wrong key.
- Run a Java 17+ program proving the signing/verification lifecycle using **Ed25519**, introduced in Java in **Java 15 (JEP 339)**.

**Note on current knowledge:** The `Signature`, `KeyPairGenerator`, and Ed25519 APIs covered in this lesson still apply on modern JDKs. Examples do not rely on deprecated signing algorithms such as MD5/SHA-1 for new designs and require no third-party libraries.

## 1. What Are Digital Signatures Used For?

One party has a key pair consisting of:

- **Private key:** kept secret by the signer only; passed to `initSign(...)`.
- **Public key:** used by the verifier; passed to `initVerify(...)`.

The signer generates a **signature as a `byte[]`** over the **byte sequence of the message**. The recipient uses the exact message, the signature, and the appropriate public key to verify.

A `verify(...) == true` result indicates that the signature is valid **for the key and data being checked**, within the scope of the chosen algorithm and parameters. It supports integrity checking and key-based authenticity, but:

- **A signature does not encrypt the content.** Others can still read the message if it is transmitted in plaintext.
- **The public key must be trusted through an appropriate mechanism** (such as certificates/PKI or securely distributed and verified keys). If an attacker can replace the message, signature, and public key together, verification succeeding with the attacker-supplied key does not prove the intended sender's identity.
- Java `Signature` operates on **bytes**; it does not automatically decide JSON serialization, Unicode normalization, field ordering, or the application's charset.

For text, explicitly specify the charset:

```java
byte[] message = "Xin chào Java 15"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

Both the signing and verifying sides must use the **exact same bytes**. Adding a space, changing `\n` to `\r\n`, or encoding strings differently can cause verification to fail.

## 2. Four Steps on the Signing Path

### Step 1 — Obtain Signature by Algorithm

```java
Signature signer = Signature.getInstance("Ed25519");
```

`getInstance(...)` locates an algorithm implementation via a **JCA provider**. The newly created object itself **has no key yet** and is not ready to accept data for signing.

Ed25519 is a modern digital signature algorithm standardized in Java 15 via JEP 339. Ed25519 is chosen for the examples because the API is concise, the signature has a fixed **64-byte** size, and no hash selection or padding configuration is needed for an introductory lifecycle lesson. When a system must interoperate with another algorithm such as **RSASSA-PSS**, both sides must agree on both the algorithm and all relevant parameters.

### Step 2 — Initialize with the Private Key: `initSign`

```java
signer.initSign(keyPair.getPrivate());
```

At this point `Signature` transitions to **SIGN mode** and is bound to the private key. `initSign` also resets the message-processing state. If data from a previous `update` call was pending, reinitializing will not continue signing over the old data.

The key must match the algorithm. If the key type is wrong or rejected by the provider, `initSign` may throw `InvalidKeyException`. An overload `initSign(privateKey, secureRandom)` lets you supply a random source for algorithms that require one; do not assume every algorithm uses randomness in the same way.

### Step 3 — Supply Data: `update`

```java
signer.update(message);
```

`update(...)` **feeds message bytes into the signature computation state**; it does not return a signature. It can be called multiple times:

```java
signer.update(message, 0, 4);
signer.update(message, 4, message.length - 4);
```

The two `update` calls above process the exact full `message` bytes in order, provided the first part is 4 bytes long and the second part contains the remainder. Logically, this is equivalent to a single `update(message)`.

Useful overloads:

- `update(byte b)`: adds a single byte.
- `update(byte[] data)`: adds the entire array.
- `update(byte[] data, int off, int len)`: adds exact `len` bytes starting from `off`.
- `update(ByteBuffer input)`: adds the remaining bytes in the buffer; after a successful call, the buffer's `position` advances to `limit`.

**Byte order matters:** `update(A); update(B);` means signing `A || B`, which differs from `B || A` if the bytes differ. No separator is automatically inserted between parts; if the protocol needs a separator, those separator bytes must be fed into the signed data.

### Step 4 — Finish: `sign`

```java
byte[] signatureBytes = signer.sign();
```

`sign()` computes and returns the signature as a `byte[]`. For Ed25519, a valid signature is **64 bytes** long. Do not print the bytes directly as a `String` using `new String(signatureBytes)`: they are binary data, not UTF-8 text.

When representing a signature in JSON or an HTTP header, you can use Base64:

```java
String encoded = java.util.Base64.getEncoder()
        .encodeToString(signatureBytes);
byte[] decoded = java.util.Base64.getDecoder().decode(encoded);
```

Base64 is only a **byte representation encoding**; it provides neither confidentiality nor tamper protection. The recipient must decode it to obtain the signature and verify it; "Base64 decode succeeded" cannot replace the `verify` step.

## 3. Signature State and Call Order

A `Signature` object is not a stateless function. Its lifecycle can be visualized as follows:

```text
getInstance("Ed25519")
        |
        v
  UNINITIALIZED
     |        |
 initSign   initVerify
     |        |
     v        v
    SIGN    VERIFY
     |        |
 update(*)  update(*)
     |        |
     v        v
    sign()   verify(signature)
     |        |
     +--------+
   After successful completion:
   returns to the state right after initSign / initVerify
   (accumulated data buffer has been reset)
```

`(*)` means `update` can be called **0 or more times** after initialization; if no data is supplied, you are operating on the **empty message**, not the previous message.

| State | Operation | Behavior |
| --- | --- | --- |
| Fresh `getInstance`, uninitialized | `update(...)` | Invalid; may throw `SignatureException` |
| Fresh `getInstance`, uninitialized | `sign()` | Invalid; `SignatureException` |
| After `initSign(privateKey)` | `update(...)` one or more times | Continues accumulating the message to sign |
| After `initSign(privateKey)` | `sign()` | Returns signature; **upon success** resets to the state after `initSign` |
| After `initVerify(publicKey)` | `update(...)` | Feeds the message to verify |
| After `initVerify(publicKey)` | `verify(signature)` | Returns `boolean` or throws if input/engine has an issue; **upon completion** resets to the state after `initVerify` |
| Currently in VERIFY | `sign()` | Wrong mode; `SignatureException` |
| Currently in SIGN | `initSign(newKey)` | Reinitializes for a new signing pass, discarding old message state |
| Currently in VERIFY | `initSign(privateKey)` | Switches from VERIFY to SIGN and reinitializes |

**Key takeaway:** After `sign()` succeeds, the object **can still be reused with the same private key** by calling `update(newMessage)` and then `sign()`. However, it **does not retain the bytes from the previous signing pass** to concatenate onto the next one. Similarly, after a `verify(...)` call completes, you can call `update` for the next message with the same public key.

If you call `sign()` a second time **without `update`**, you are requesting a signature over the empty message, not "re-printing the signature just generated." Do not use `Signature` as storage to retrieve a previous signature later.

**Practical rule:** Although JCA allows reuse after completion, in per-request handling code it is easiest to control by **creating a new `Signature` or actively calling `initSign`/`initVerify` for each transaction**. When an exception occurs mid-lifecycle, reinitialize instead of guessing what partial state remains.

## 4. The Symmetric Verification Path: `initVerify → update → verify`

To verify a generated signature:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(keyPair.getPublic());
verifier.update(message);
boolean accepted = verifier.verify(signatureBytes);
```

Requirements that must all hold simultaneously:

1. The public key matches the private key that signed and is trusted by the recipient per application policy.
2. The algorithm (and parameters if required by the algorithm) matches.
3. The message bytes fed to `update` must be **identical** to the signed bytes, in the exact same order.
4. `signatureBytes` are the raw signature bytes, not a Base64-encoded signature still in character form.

A `false` result means the signature is **invalid for the data/key/algorithm being verified**. A structurally invalid signature, provider error, or invalid API state can throw an **exception**, so you should never write `catch (Exception) { return true; }` or treat library errors as successful verification.

### Why Must `update` Receive the Exact Same Bytes on Both Sides?

Example of strings that look alike visually but have different bytes:

```java
byte[] unix = "A\nB".getBytes(StandardCharsets.UTF_8);
byte[] windows = "A\r\nB".getBytes(StandardCharsets.UTF_8);
```

The two values above are **different**. A signature computed over `unix` cannot be verified as valid using `windows` merely because the printed content looks similar on screen.

For JSON, changing field order or whitespace also changes the **raw bytes**. If an application signs a canonical JSON representation, both sides must agree on the exact canonicalization rules before signing/verifying. `Signature` itself does not perform canonicalization.

## 5. Complete Java Program Verifying the Lifecycle

Create the file **`SignatureLifecycleDemo.java`** using UTF-8. The following program uses Ed25519 from Java 15; for easy testing and to avoid key storage outside the scope of this lesson, it generates a fresh key pair at runtime. **These are temporary sample keys**; production code must manage private keys securely and use trusted public keys.

The program demonstrates:

- `initSign` → multiple `update` calls → `sign`.
- Successful verification using the matching public key.
- Detecting a modified message.
- `verify` and `sign` resetting state after completion without retaining old messages.
- Inability to verify a signature using the public key from an unrelated key pair.
- Calling `update` before initialization and calling `sign` in verification mode are invalid.
- Calling `initSign` again discards pending message data from the prior pass.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.SignatureException;

public class SignatureLifecycleDemo {
    private static void check(String label, boolean passed) {
        if (!passed) {
            throw new AssertionError(label + " FAILED");
        }
        System.out.println(label + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] message = "Xin chào Java 15".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message, 0, 4);
        signer.update(message, 4, message.length - 4);
        byte[] signature = signer.sign();
        check("signatureLength", signature.length == 64);

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);
        check("validSignature", verifier.verify(signature));

        byte[] tampered = message.clone();
        tampered[0] ^= 1;
        verifier.update(tampered);
        check("tamperRejected", !verifier.verify(signature));

        verifier.update(message);
        check("validAfterFailedVerify", verifier.verify(signature));

        byte[] second = "Thong diep thu hai".getBytes(StandardCharsets.UTF_8);
        signer.update(second); // sign() resets to the state right after initSign
        byte[] secondSignature = signer.sign();

        verifier.update(second);
        check("signerReused", verifier.verify(secondSignature));

        verifier.update(message);
        check("noPreviousMessageLeak",
                !verifier.verify(secondSignature));

        KeyPair unrelated = generator.generateKeyPair();
        verifier.initVerify(unrelated.getPublic());
        verifier.update(message);
        check("wrongKeyRejected", !verifier.verify(signature));

        Signature uninitialized = Signature.getInstance("Ed25519");
        boolean updateBeforeInitRejected = false;
        try {
            uninitialized.update(message);
        } catch (SignatureException expected) {
            updateBeforeInitRejected = true;
        }
        check("updateBeforeInitRejected", updateBeforeInitRejected);

        boolean signInVerifyModeRejected = false;
        try {
            verifier.sign();
        } catch (SignatureException expected) {
            signInVerifyModeRejected = true;
        }
        check("signInVerifyModeRejected", signInVerifyModeRejected);

        // Reinitialization discards any buffered message.
        signer.update("discarded".getBytes(StandardCharsets.UTF_8));
        signer.initSign(keyPair.getPrivate());
        byte[] third = "Third".getBytes(StandardCharsets.UTF_8);
        signer.update(third);
        byte[] thirdSignature = signer.sign();
        verifier.initVerify(keyPair.getPublic());
        verifier.update(third);
        check("reinitDiscardsPendingData",
                verifier.verify(thirdSignature));
    }
}
```

Run with JDK 17 or newer (uses only APIs available since Java 15):

```bash
javac --release 17 -encoding UTF-8 SignatureLifecycleDemo.java
java SignatureLifecycleDemo
```

**Exact stdout:**

```text
signatureLength=PASS
validSignature=PASS
tamperRejected=PASS
validAfterFailedVerify=PASS
signerReused=PASS
noPreviousMessageLeak=PASS
wrongKeyRejected=PASS
updateBeforeInitRejected=PASS
signInVerifyModeRejected=PASS
reinitDiscardsPendingData=PASS
```

The `PASS` values do not depend on the random binary signature or public key generated at runtime. Ed25519 signatures are always 64 bytes long; the remaining checks use validity via `verify` rather than hard-coding signatures.

### Reading the Results Correctly

- `signatureLength=PASS` indicates the object signed with Ed25519 and the signature bytes have the expected size.
- `validSignature=PASS` confirms the `initVerify → update → verify` sequence succeeded.
- `tamperRejected=PASS` shows that modifying a single message byte causes the old signature to no longer match.
- `validAfterFailedVerify=PASS` shows the verifier is ready for the next update pass after a verification that returned `false`.
- `signerReused=PASS` proves a successful `sign()` resets state sufficiently to sign another message with the same key.
- `noPreviousMessageLeak=PASS` shows the second message's signature does not verify as valid against the first message.
- `wrongKeyRejected=PASS` verifies that a public key from another key pair cannot verify the signature in the example.
- `updateBeforeInitRejected=PASS` and `signInVerifyModeRejected=PASS` prove lifecycle errors are detected with `SignatureException`.
- `reinitDiscardsPendingData=PASS` proves reinitializing does not accumulate old pending data onto the new message.

**Do not use this pattern to store real keys:** Generating keys with `KeyPairGenerator` on every run is suitable only for examples/tests; real signing services need key management, authorization, protected storage, and a key rotation strategy. Never log private keys or put private keys in source code.

## 6. Signing Large Data with Multiple `update` Calls

When signing a file or a stream, there is no need to call `readAllBytes()` and hold the entire file in memory. You can update using a buffer:

```java
// Illustrative code inside a method that already has:
// Signature signer; java.nio.file.Path file;
// signer has already called initSign(privateKey).
try (java.io.InputStream in = java.nio.file.Files.newInputStream(file)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = in.read(buffer)) != -1) {
        if (count > 0) {
            signer.update(buffer, 0, count);
        }
    }
}
byte[] signatureBytes = signer.sign();
```

Points to get right:

- `count` is the number of bytes actually read, not the buffer size. Calling `update(buffer)` on every iteration can sign **leftover old bytes** from the previous read.
- `update(buffer, 0, count)` prevents trailing leftovers when the final read is shorter than 8192 bytes.
- Chunk order must match the byte order in the file; splitting into different chunk sizes **does not change** the message if the concatenated bytes are identical.
- If reading the file fails, do not continue with `sign()` over partially read data and treat that as a signature of the whole file.
- When verifying, you must read/normalize the **exact same data version**; if the file changed between signing and verification, verification can fail.
- For untrusted data, control size, processing time, and I/O errors per system requirements.

`Signature.update(ByteBuffer)` is also supported if data is already in a `ByteBuffer`. After a successful update, the buffer's `position` advances to `limit`; account for this position change if the code reuses the buffer.

## 7. Should You Create a New Signature or Reuse One?

Both approaches are valid when state is handled properly:

**Approach A — one object per signing call, simple to review:**

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(message);
byte[] signature = signer.sign();
```

**Approach B — reuse for multiple messages, understanding reset:**

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);

signer.update(firstMessage);
byte[] firstSignature = signer.sign(); // Resets to state after initSign

signer.update(secondMessage);
byte[] secondSignature = signer.sign();
```

These two snippets are **illustrative only** and assume `privateKey`, `message`, or `firstMessage`/`secondMessage` variables already exist. They are not two standalone runnable programs.

In a multi-request service, **do not share a single mutable `Signature` object across threads** without an appropriate lifecycle protection mechanism. `Signature` holds algorithm state, the key, and bytes fed via `update`; two concurrent threads operating on it easily mix data.

You can create a new object per request or design reuse in a way that avoids sharing across concurrent requests. If you must change keys or suspect accumulated data, call `initSign`/`initVerify` again or create a new object. Do not "clear" data by calling `sign()`, because that operation actually generates a signature.

## 8. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| `getInstance` then immediately calling `update` | Object is uninitialized; `SignatureException` | Call `initSign(privateKey)` first |
| `initVerify(publicKey)` then calling `sign()` | In VERIFY mode, not SIGN | Sign using `initSign(privateKey)` |
| Signing a string with `getBytes()` without specifying a charset | Bytes can differ across configs/environments | Use `StandardCharsets.UTF_8` and the same contract on both sides |
| Signing with multiple `update` calls with wrong offset/count | Signed bytes are missing, duplicated, or extraneous | Use `update(buffer, 0, bytesRead)`; control ordering |
| Thinking a second `sign()` returns the old signature | After `sign()` succeeds, message data is reset | Save the signature `byte[]` if needed later |
| Updating new data after `sign()` thinking old data remains | Signs the new message independently | Rely on intentional reset or create a new `Signature` |
| Reusing one `Signature` across multiple threads | Can mix message states | Use a separate instance per thread/transaction |
| Calling `verify` on data parsed and arbitrarily re-serialized | Bytes do not match the signed version | Define consistent serialization/canonicalization |
| Using a public key taken directly from an untrusted payload | An attacker can replace both key and signature | Authenticate the public key's origin per trust policy |
| Using `new String(signatureBytes)` to transmit a signature | Binary bytes are corrupted during decode/encode | Use Base64/bytes and decode before verifying |
| Seeing `verify(...) == false` yet treating the request as successful | Signature is invalid for the data/key | Reject, log appropriate reason, and do not trust content |
| Comparing two signature `byte[]` values only in tests | Some signature algorithms legitimately use randomness | Test using `verify` and tamper/wrong-key cases |
| Reading a private key from a plaintext file in the repo | Risk of key exposure; hard to revoke cleanly | Use a keystore/KMS/HSM or proper key management system |
| Using legacy signature algorithms for new designs | May not meet current security requirements | Choose a policy-approved algorithm such as Ed25519 or suitable RSA-PSS |

## 9. Algorithm Selection and Compatibility Testing

This example uses **Ed25519**. For systems requiring interoperability with PKI/RSA, another current algorithm is **RSASSA-PSS**, though hash, MGF, and salt length parameters must be explicitly agreed upon. Do not assume that writing the same algorithm string on both sides will make all parameters match automatically.

More important than the algorithm name is **consistent system-wide configuration**:

- Signer and verifier use matching algorithms/parameters.
- Public keys are appropriate and trusted; private keys are protected.
- Both sides process the exact **message bytes**; if signing JSON, know clearly whether raw JSON or a canonical representation is signed.
- Signatures are transmitted in a binary/Base64 structure carrying needed metadata and are thoroughly validated.
- APIs do not fall back to weak mechanisms or legacy algorithms when support is missing; if an algorithm/provider is unavailable, fail explicitly.

Ed25519 does not require the application to pre-hash the message with `MessageDigest` in standard signing workflows; `Signature` implements the signing algorithm over the data passed to `update`. **Do not pre-hash or double-hash** unless the protocol explicitly specifies a compatible prehash mechanism: verification over different bytes will fail.

Beyond unit tests, real systems must test with **signed data and keys supplied by the counterpart**, test on the exact JDK/provider of the deployment environment, and test modified signatures, modified data, wrong keys, and unsupported algorithms.

## 10. Practical Unit Tests and State Verification

With JUnit Jupiter configured in the project, a test can be written following this pattern:

```java
// Snippet inside a JUnit 5 test class, requiring JUnit and Java Security imports:
@Test
void signThenVerifyWithMatchingKey() throws Exception {
    KeyPair keyPair = KeyPairGenerator.getInstance("Ed25519")
            .generateKeyPair();
    byte[] message = "payload".getBytes(StandardCharsets.UTF_8);

    Signature signer = Signature.getInstance("Ed25519");
    signer.initSign(keyPair.getPrivate());
    signer.update(message);
    byte[] signature = signer.sign();

    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(keyPair.getPublic());
    verifier.update(message);

    assertTrue(verifier.verify(signature));
}
```

The snippet above is **JUnit illustrative code**, not a standalone file compiled with plain `javac`. A good suite should add tests for:

- `update` called in multiple chunks produces a signature that verifies validly against the full message.
- Changing a single message byte causes `verify` to fail.
- An unrelated public key fails to verify.
- Calls before `initSign` or in the wrong SIGN/VERIFY mode throw the proper exception type.
- After `sign()` and `verify()` succeed, the next pass does not retain old message bytes.
- For network/file data, the bytes after canonicalization or encoding are the exact bytes signed.

Do not depend on **exception message strings** or hard-code binary signatures when testing lifecycle behavior; checking error types and signature validity via `verify` is much more stable.

## 11. Self-Check Questions

**Question 1.** After `Signature.getInstance("Ed25519")`, can you call `sign()` directly without `initSign`?

**Answer:** No. The object has not initialized signing mode and the private key; `sign()` will not fulfill a valid signing contract.

**Question 2.** Are two `update` calls of 4 bytes followed by the rest different from one `update(message)` call?

**Answer:** No, if the order and total input bytes are **identical**. `update` merely supplies the next portion of the same message.

**Question 3.** After calling `sign()` successfully, does calling `sign()` again immediately without `update` return the old signature?

**Answer:** No. Message-processing state has reset to the state after `initSign`. Calling `sign` again without updating data signs the empty message, rather than retrieving the prior signature.

**Question 4.** A public key is taken from an unauthenticated request itself; is `verify(...) == true` enough to prove the sender is a trusted partner?

**Answer:** No. A signature valid for **a key provided by the request** does not prove that key belongs to a trusted partner. A public key authentication policy is required.

**Question 5.** Why is signing a file in chunks with `update(buffer, 0, count)` safer than `update(buffer)`?

**Answer:** The final read may return fewer bytes than the buffer length; `update(buffer)` would inadvertently include leftover or stale bytes in the message, whereas `count` records the exact number of bytes read.

**Question 6.** `verify` returns `false` when data is modified. Can you continue with `update(originalMessage)` and `verify(signature)` using the same verifier?

**Answer:** Yes; after a completed `verify` per the API contract, state resets to after `initVerify`. The complete program above verified this case.

## Key Takeaways

The valid signing lifecycle of `Signature` is **`getInstance → initSign(privateKey) → update(bytes)* → sign()`**. The verification side uses **`getInstance → initVerify(publicKey) → update(exactBytes)* → verify(signatureBytes)`**. `sign` returns the signature `byte[]`; upon completion, both `sign` and `verify` reset data-processing state so a new message can begin with the selected key. When changing keys or isolating transactions, reinitialize. Most importantly: **right key, right algorithm, right bytes, and right API call order**; everything else must be checked and handled as a genuine error.

### Official Documentation

- [Java SE 17 — java.security.Signature: initSign, update, sign, initVerify, and verify](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html)
- [Java SE 17 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyPairGenerator.html)
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA), standard since Java 15](https://openjdk.org/jeps/339)
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html)
- [Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-cryptography-architecture-jca-reference-guide.html)
