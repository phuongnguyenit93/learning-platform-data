# Signature State After Signing and Verification Operations in Java 15

> **Objective:** Understand the lifecycle and state machine of `java.security.Signature`: creating the object, `initSign`/`initVerify`, multiple `update` calls, `sign`/`verify`, **automatically resetting to the initialized state after completing an operation**, reusing with the same key, and reinitializing when changing keys/roles. Examples use **Ed25519 and Ed448 official since Java 15** to demonstrate on **Java 17+**. Only APIs and knowledge **still applicable in modern Java** are covered, without deprecated algorithms or syntax.

## 1. Most Important Takeaway

Under the `java.security.Signature` contract in modern Java:

- After calling **`sign()` successfully**, the `Signature` object is **reset to the state right after `initSign(privateKey)`**. It remains in **SIGN** mode, with the signing key already initialized, and can perform subsequent `update(...)`/`sign()` calls.
- After calling **`verify(signature)` with normal execution completion** (returning `true` **or** `false`), the object is **reset to the state right after `initVerify(publicKey)`**. It remains in **VERIFY** mode, with the public key already initialized, ready for the next data/signature.
- **Bytes fed into `update` during the previous pass are not carried over into the next pass.** A new pass must call `update` with the **entire new message**; if `update` is skipped, some algorithms/providers may still process the **empty message**.
- `sign()` **does not switch** the object into VERIFY state; `verify()` **does not switch** the object into SIGN state. To switch roles, you must call `initVerify(...)` or `initSign(...)`.
- Automatic reset upon completion **does not mean sharing one `Signature` across multiple threads or requests is safe**. `Signature` is a mutable stateful object whose lifecycle and synchronization must be managed by design.

This is the **general `Signature` contract**, not a feature introduced for the first time in Java 15. The tie-in to the **Java 15 module** is that **EdDSA/Ed25519/Ed448 were standardized in JDK 15 (JEP 339)** and are the algorithms used here to verify that exact contract.

## 2. Three Primary States and Their Meanings

The `Signature` API models three conceptual internal states:

| State | When Reached? | What Can Be Done? | What Should Not Be Done? |
| --- | --- | --- | --- |
| **UNINITIALIZED** | After `Signature.getInstance(...)`, before proper initialization | `initSign` or `initVerify` | Calling `update`/`sign`/`verify` while uninitialized |
| **SIGN** | After `initSign(PrivateKey)` | `update` with bytes to sign, `sign` to generate signature; can continue signing after completion | `verify` on an object not yet switched to VERIFY |
| **VERIFY** | After `initVerify(PublicKey)` | `update` with bytes to check, `verify` signature; can continue verifying after completion | `sign` on an object not yet switched to SIGN |

Diagram:

~~~text
Signature.getInstance("Ed25519")
           |
           v
      UNINITIALIZED
        /       \
 initSign(key)  initVerify(key)
      |               |
      v               v
     SIGN           VERIFY
      |               |
 update(bytes)    update(bytes)
      |               |
   sign()         verify(sig)
      |               |
      +-- reset --> SIGN
                      ^
                      |
                      +-- reset to VERIFY after verify
~~~

The label on the right should be read as two **independent** loops: `sign()` returns to **SIGN**; `verify()` returns to **VERIFY**. There is no automatic transition edge from SIGN to VERIFY or vice versa. To avoid misreading the diagram, the state transitions can be stated more cleanly as a table:

| Before Operation | Call | Upon Normal Completion |
| --- | --- | --- |
| UNINITIALIZED | `initSign(privateKey)` | SIGN, pending data to sign is empty |
| UNINITIALIZED or SIGN or VERIFY | `initVerify(publicKey)` | VERIFY, pending data to verify is empty |
| UNINITIALIZED or VERIFY or SIGN | `initSign(privateKey)` | SIGN, pending data to sign is empty |
| SIGN | `update(bytes)` | Remains SIGN, appends bytes to the **current pass** |
| SIGN | `sign()` | Returns signature, resets to SIGN after initialization |
| VERIFY | `update(bytes)` | Remains VERIFY, appends bytes to the **current pass** |
| VERIFY | `verify(signature)` returning true or false | Returns result, resets to VERIFY after initialization |
| UNINITIALIZED or VERIFY | `sign()` | Invalid; throws `SignatureException` |
| UNINITIALIZED or SIGN | `verify(signature)` | Invalid; throws `SignatureException` |

**Important:** `UNINITIALIZED`, `SIGN`, and `VERIFY` are API/Javadoc descriptive state names; callers should not access the `protected state` field, downcast to implementation classes, or parse `toString()` to drive logic. The right way is managing state via `initSign`/`initVerify` call flow in code.

## 3. First Signing Flow: `initSign → update → sign`

Example using a generated Ed25519 key:

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(keyPair.getPrivate());
signer.update(messageBytes);
byte[] signature = signer.sign();
~~~

This is a **code snippet inside a method** that already has `keyPair` and `messageBytes`, with exceptions declared or handled. A complete runnable program is in Section 7.

Mechanism:

1. `getInstance("Ed25519")` creates an **uninitialized `Signature` engine**; it does not yet hold a private key or know which bytes to sign.
2. `initSign(privateKey)` selects the key and puts the engine into **SIGN** mode.
3. One or more `update` calls feed the bytes of the **current message** into the engine; byte order and content matter greatly.
4. `sign()` finishes signing, returns the signature bytes, and **resets the engine to the state right after `initSign`**.
5. You can immediately call `update(secondMessage)` and `sign()` on the **same engine** to sign a second message with the same private key.

This **does not require** reinitializing the key before every signing pass **if** reusing the same key and parameters is intentional, every call completes normally, and there is no concurrent access. Still, a signing function serving requests from multiple callers should usually create a fresh engine per operation to simplify state management.

### Multiple `update` Calls Concatenate Bytes in the **Same Pass**

~~~java
signer.initSign(privateKey);
signer.update(headerBytes);
signer.update(payloadBytes);
byte[] combined = signer.sign();
~~~

The snippet above signs the **concatenation** `headerBytes || payloadBytes` in the order supplied; it does not produce two signatures. To sign two independent messages, there must be a `sign()` call in between:

~~~java
signer.update(firstMessage);
byte[] sigFirst = signer.sign(); // finishes pass 1 and resets

signer.update(secondMessage);
byte[] sigSecond = signer.sign(); // finishes pass 2 and resets
~~~

**Do not assume `update` resets anything.** `update` only adds data. **`sign` and `verify`** are the operations that complete a pass and return the engine to its initialized state per contract.

## 4. Verification Flow: `initVerify → update → verify`

~~~java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(keyPair.getPublic());
verifier.update(messageBytes);
boolean valid = verifier.verify(signature);
~~~

`verify(signature)` checks the signature over **all bytes updated in this pass**, using the selected public key.

When `verify` returns:

- **`true`:** the signature is valid for the bytes, algorithm/mode, parameters, and public key in use.
- **`false`:** the signature **does not match** (e.g., modified message, wrong public key, mismatched context); this is a negative verification result, **not automatically an exception**.
- **`SignatureException`:** an operational error occurred, signature format/type is unsupported, engine is in an invalid state, provider cannot process input, etc. Do not equate technical errors with a `false` outcome.

**After a `verify` call returns `true` or `false`**, the engine resets to **VERIFY with the previous public key**; thus you can continue:

~~~java
verifier.update(secondMessage);
boolean secondValid = verifier.verify(secondSignature);
~~~

You do not need to call `initVerify` again if **that exact public key** is still the right key, mode/params are unchanged, and no error left provider state unclear. However, you **must call `update` again with the second message's bytes**.

### Does One Failed Verification "Break" the Verifier?

**No**, if `verify` completes and returns `false` per contract. A verifier can verify invalid data on pass N and valid data on pass N+1:

~~~java
verifier.update(tamperedMessage);
boolean invalid = verifier.verify(expectedSignature); // false

verifier.update(originalMessage);
boolean valid = verifier.verify(expectedSignature);    // true
~~~

This snippet assumes `expectedSignature` was actually signed for `originalMessage` using the matching private key. Outcome correctness relies on concrete test data; Section 7's program verifies both Ed25519 and Ed448.

**Important exception:** The "reset" statement above applies to `sign`/`verify` calls that **complete per contract**. When a call **throws an exception**, do not assume every provider has restored the exact clean state. The safe approach after a provider/crypto error is to **discard that engine and create/initialize a fresh one** before processing another message.

## 5. Dangerous Mistake: A New Pass Without `update`

After `sign()`, data state is reset. If you then call:

~~~java
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] forMessage = signer.sign();

byte[] withoutUpdate = signer.sign();
~~~

the second pass **does not re-sign `messageBytes`**. With Ed25519/Ed448 in the tested environment, the second `sign()` call signs the **empty message** because no new bytes were updated.

Section 7's program verifies:

~~~text
emptyMessageAfterSign=true
~~~

by comparing the signature bytes from the second `sign()` (without `update`) against the result from **a fresh engine signing `new byte[0]`** with the same key and algorithm.

**Business impact:** If code executes `update`/`sign` across multiple conditional branches and one branch forgets `update`, the system can produce a **mathematically valid signature for the wrong message** instead of raising an error. Never use the ability to "sign empty" as a status indicator or check that data was sent.

A well-designed signing helper should always take `byte[]` or an explicit message format, validate preconditions, and run the complete `initSign → update → sign` sequence in one easy-to-audit scope.

## 6. Distinguishing Automatic Reset, Reinitialization, and Key Changes

| Situation | Need to Call `initSign`/`initVerify` Again? | Reason |
| --- | --- | --- |
| Second sign with the same private key, same mode/params, prior pass completed | **Not required** | `sign` already reset to SIGN |
| Second verify with the same public key, prior pass returned `true` | **Not required** | `verify` already reset to VERIFY |
| Second verify after `verify` returned `false` | **Not required** if no exception occurred and same key applies | `verify` returning `false` also completes a pass |
| Signing with a **different private key** | **Yes: `initSign(newKey)`** | Must select the new signer identity |
| Verifying with a **different public key** | **Yes: `initVerify(newKey)`** | Must switch the counterpart key |
| Switching from SIGN to VERIFY | **Yes: `initVerify(publicKey)`** | `sign` does not switch roles |
| Switching from VERIFY to SIGN | **Yes: `initSign(privateKey)`** | `verify` does not switch roles |
| Changing algorithm | **Create engine via `getInstance(newAlgorithm)`** | `getAlgorithm()` belongs to the engine; `initSign` cannot turn Ed25519 into Ed448 |
| Changing EdDSA mode/context | Set appropriate `EdDSAParameterSpec` and reinitialize per provider | Mode/context must match at both ends |
| Previous call threw an unexpected exception | **Should create new engine / reinitialize** | Do not assume provider state after an error |

**Reinitializing does not "pick up pending bytes."** When calling `initSign` with a different key mid-pass, bytes previously fed via `update` for the old pass are not signed as part of the new pass. The tested example in Section 11 confirms `initSign(secondKey)` places the engine into a fresh state with only the second key, without carrying over the old pending message.

**Do not call `Signature.sign()` to "flush data and switch modes."** It **creates a signature**, not a manual reset API. When discarding an incomplete pass or changing key/mode, design code to create a new engine or reinitialize explicitly.

## 7. Complete Java 17+ Program: Verifying All States with Ed25519 and Ed448

Create the file **SignatureLifecycleDemo.java**; no libraries outside the JDK are required. The program:

1. Checks that `update` before `initSign` causes `SignatureException`.
2. Signs two messages using the **same `Signature` without calling `initSign` again**.
3. Compares signatures against a fresh engine; verifies no prior-pass data accumulated.
4. Calls `sign()` with no `update`, confirming the empty-message signature.
5. Verifies success, tampering failure, and continued verification success.
6. Exercises the `sign(outbuf, offset, len)` / `verify(sig, offset, len)` overloads.
7. Uses `update(ByteBuffer)` and checks buffer position.
8. Switches an object from SIGN to VERIFY, tests calling the wrong direction, then switches back.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class SignatureLifecycleDemo {
    static byte[] message(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] freshSignature(PrivateKey key, String algorithm,
            byte[] data) throws Exception {
        Signature fresh = Signature.getInstance(algorithm);
        fresh.initSign(key);
        fresh.update(data);
        return fresh.sign();
    }

    static void run(NamedParameterSpec parameters) throws Exception {
        String algorithm = parameters.getName();
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(parameters);
        KeyPair pair = generator.generateKeyPair();
        byte[] first = message("invoice:001");
        byte[] second = message("invoice:002");
        byte[] tampered = message("invoice:999");

        Signature uninitialized = Signature.getInstance(algorithm);
        String uninitUpdate;
        try {
            uninitialized.update(first);
            uninitUpdate = "UNEXPECTED";
        } catch (SignatureException expected) {
            uninitUpdate = "SignatureException";
        }

        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(pair.getPrivate());
        signer.update(first);
        byte[] sigFirst = signer.sign();

        signer.update(second);
        byte[] sigSecond = signer.sign();

        boolean firstMatchesFresh = Arrays.equals(sigFirst,
                freshSignature(pair.getPrivate(), algorithm, first));
        boolean secondMatchesFresh = Arrays.equals(sigSecond,
                freshSignature(pair.getPrivate(), algorithm, second));
        byte[] sigEmpty = signer.sign();
        boolean emptyMatchesFresh = Arrays.equals(sigEmpty,
                freshSignature(pair.getPrivate(), algorithm, new byte[0]));

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(pair.getPublic());
        verifier.update(first);
        boolean verifiedFirst = verifier.verify(sigFirst);
        verifier.update(second);
        boolean verifiedSecond = verifier.verify(sigSecond);
        verifier.update(tampered);
        boolean tamperedRejected = !verifier.verify(sigSecond);
        verifier.update(second);
        boolean recoveredAfterFalse = verifier.verify(sigSecond);
        boolean emptyMessageRejected = !verifier.verify(sigFirst);

        byte[] out = new byte[algorithm.equals("Ed25519") ? 80 : 130];
        signer.update(first);
        int written = signer.sign(out, 7, out.length - 7);
        verifier.update(first);
        boolean sliceVerified = verifier.verify(out, 7, written);
        signer.update(second);
        boolean afterBufferedSign = Arrays.equals(signer.sign(), sigSecond);

        ByteBuffer slice = ByteBuffer.wrap(new byte[] {12, 13, 14, 15});
        slice.position(1);
        slice.limit(3);
        signer.update(slice);
        byte[] sliceSignature = signer.sign();
        verifier.update(new byte[] {13, 14});
        boolean byteBufferVerified = verifier.verify(sliceSignature);

        signer.initVerify(pair.getPublic());
        signer.update(first);
        boolean switchedToVerify = signer.verify(sigFirst);
        String signInVerifyMode;
        try {
            signer.sign();
            signInVerifyMode = "UNEXPECTED";
        } catch (SignatureException expected) {
            signInVerifyMode = "SignatureException";
        }
        signer.initSign(pair.getPrivate());
        signer.update(first);
        boolean switchedBackToSign = Arrays.equals(signer.sign(), sigFirst);

        System.out.println("algorithm=" + algorithm);
        System.out.println("uninitializedUpdate=" + uninitUpdate);
        System.out.println("firstMatchesFresh=" + firstMatchesFresh);
        System.out.println("secondMatchesFresh=" + secondMatchesFresh);
        System.out.println("oldMessageWasNotAppended="
                + !Arrays.equals(sigFirst, sigSecond));
        System.out.println("emptyMessageAfterSign=" + emptyMatchesFresh);
        System.out.println("verifyFirst=" + verifiedFirst);
        System.out.println("verifySecond=" + verifiedSecond);
        System.out.println("tamperedRejected=" + tamperedRejected);
        System.out.println("recoveredAfterFalse=" + recoveredAfterFalse);
        System.out.println("emptyMessageRejected=" + emptyMessageRejected);
        System.out.println("bufferedSignBytes=" + written);
        System.out.println("bufferedSignVerified=" + sliceVerified);
        System.out.println("afterBufferedSign=" + afterBufferedSign);
        System.out.println("byteBufferPositionAtLimit="
                + (slice.position() == slice.limit()));
        System.out.println("byteBufferVerified=" + byteBufferVerified);
        System.out.println("switchedToVerify=" + switchedToVerify);
        System.out.println("signInVerifyMode=" + signInVerifyMode);
        System.out.println("switchedBackToSign=" + switchedBackToSign);
    }

    public static void main(String[] args) throws Exception {
        run(NamedParameterSpec.ED25519);
        run(NamedParameterSpec.ED448);
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 SignatureLifecycleDemo.java
java SignatureLifecycleDemo
~~~

**Stdout verified in practice on a JDK supporting Ed25519/Ed448:**

~~~text
algorithm=Ed25519
uninitializedUpdate=SignatureException
firstMatchesFresh=true
secondMatchesFresh=true
oldMessageWasNotAppended=true
emptyMessageAfterSign=true
verifyFirst=true
verifySecond=true
tamperedRejected=true
recoveredAfterFalse=true
emptyMessageRejected=true
bufferedSignBytes=64
bufferedSignVerified=true
afterBufferedSign=true
byteBufferPositionAtLimit=true
byteBufferVerified=true
switchedToVerify=true
signInVerifyMode=SignatureException
switchedBackToSign=true
algorithm=Ed448
uninitializedUpdate=SignatureException
firstMatchesFresh=true
secondMatchesFresh=true
oldMessageWasNotAppended=true
emptyMessageAfterSign=true
verifyFirst=true
verifySecond=true
tamperedRejected=true
recoveredAfterFalse=true
emptyMessageRejected=true
bufferedSignBytes=114
bufferedSignVerified=true
afterBufferedSign=true
byteBufferPositionAtLimit=true
byteBufferVerified=true
switchedToVerify=true
signInVerifyMode=SignatureException
switchedBackToSign=true
~~~

### Detailed Analysis of Stdout

- **`uninitializedUpdate=SignatureException`:** `getInstance` has not selected a private/public key; cannot `update`.
- **`firstMatchesFresh=true` and `secondMatchesFresh=true`:** each signature from the **reused engine** equals the signature from a **fresh engine** using the same key+message. This is strong proof that prior-pass bytes were reset.
- **`oldMessageWasNotAppended=true`:** two distinct messages yield distinct signatures. To prove **no accumulation**, check `secondMatchesFresh=true` as well, not merely signature inequality.
- **`emptyMessageAfterSign=true`:** calling `sign()` immediately after a `sign()` without `update` signed the **empty message** in both tested algorithms.
- **`verifyFirst` and `verifySecond` both `true`:** a verifier using the same public key can continue verifying multiple signatures.
- **`tamperedRejected=true` then `recoveredAfterFalse=true`:** a `verify=false` result does not "lock" the engine or exit VERIFY mode.
- **`emptyMessageRejected=true`:** after a verify pass, omitting `update` and verifying another message's signature fails to match; proves no old data lingered.
- **`bufferedSignBytes=64/114`:** Ed25519 and Ed448 have signature sizes of 64 and 114 bytes respectively per RFC 8032.
- **`bufferedSignVerified` and `afterBufferedSign` both `true`:** `sign(outbuf,off,len)` also resets to SIGN, not just `sign()` returning `byte[]`.
- **`byteBufferPositionAtLimit=true`:** `update(ByteBuffer)` reads from current position to limit and **advances position to limit**. `byteBufferVerified=true` proves exactly those two bytes were signed.
- **`switchedToVerify=true`:** `initVerify` switched the in-use signer to VERIFY and verified cleanly.
- **`signInVerifyMode=SignatureException`:** after switching to VERIFY, you cannot call `sign` without `initSign`.
- **`switchedBackToSign=true`:** `initSign` re-selected SIGN mode and signed with the previous key.

**Testing lesson:** The program uses **deterministic EdDSA**, so comparing two signatures for the same key/message with `Arrays.equals` is appropriate for the selected mode. For signature schemes that use randomness, do not use "two signings must produce identical bytes" as a universal test; **verify against the right message/key** to confirm state.

## 8. Buffer Overloads: `sign(outbuf, offset, len)` and `verify(sig, offset, len)`

Besides `byte[] sign()` and `boolean verify(byte[])`, Java supports overloads operating on **a slice inside an array**:

~~~java
byte[] output = new byte[80]; // Ed25519 signature is 64 bytes
signer.update(messageBytes);
int bytesWritten = signer.sign(output, 8, output.length - 8);

verifier.update(messageBytes);
boolean ok = verifier.verify(output, 8, bytesWritten);
~~~

This is a snippet **inside a method** where `signer` has called `initSign` and `verifier` has called `initVerify` with the matching keys.

- With `sign(outbuf, offset, len)`, `len` is **the number of bytes reserved for the signature at `offset`**, not necessarily `outbuf.length`.
- The return value `bytesWritten` reports **how many bytes were actually written**, important when the same buffer holds multiple fields.
- With `verify(sig, offset, length)`, `length` is **the byte length of the signature to read** from `offset`.
- `sign(outbuf, offset, len)` completes the signing pass and **resets to SIGN** just like `sign()`.
- `verify(sig, offset, length)` completes the verification pass and **resets to VERIFY** just like `verify(sig)`.

**Errors and bounds:** Invalid offset/len or out-of-bounds ranges are rejected with `IllegalArgumentException`. If the slice in `outbuf` is too small for the actual signature, `sign(outbuf, offset, len)` may throw `SignatureException`. Never assume state after **an exception** resets cleanly as on success; initialize a new engine if an error occurs.

For other algorithms/protocols, signature lengths are not always 64/114; applications should obtain size per scheme or use `sign()` returning an array when filling a pre-allocated buffer is unnecessary.

## 9. `update(ByteBuffer)` and Consequences for Buffer Position

The `Signature.update(ByteBuffer)` Javadoc states explicitly that it processes **`data.remaining()` bytes from `position()` to `limit()`**, and upon completion **`position` equals `limit`**, with `limit` unchanged.

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {12, 13, 14, 15});
buffer.position(1);
buffer.limit(3);

signer.update(buffer);
// Two bytes updated: {13, 14}.
System.out.println(buffer.position() == buffer.limit()); // true
~~~

**Do not confuse:**

- `update(ByteBuffer)` does not sign/verify by itself; you still must call `sign`/`verify`.
- The buffer's `remaining` bytes have been consumed. If you intend to feed those same bytes into a new pass, **reposition the buffer properly** or use `duplicate()/slice()` to manage positions independently.
- After `sign`, the engine's internal data resets; **the `ByteBuffer` position does not rewind automatically**. Those are two states on **two separate objects**.
- If the buffer is mutable and modified by another thread during signing, signed data becomes inconsistent; manage ownership or copy a snapshot when needed.

In Section 7's program, `byteBufferPositionAtLimit=true` and `byteBufferVerified=true` confirm the provider signed exact bytes `{13,14}` when the buffer had `position=1`, `limit=3`.

## 10. State Does Not Mean Keys, Modes, and Contexts Change Automatically

With EdDSA, there are at least three distinct configuration dimensions:

1. **Algorithm/curve:** `Ed25519` or `Ed448`; chosen via `Signature.getInstance(...)` and compatible keys.
2. **Key:** private key for SIGN, public key for VERIFY; chosen via `initSign`/`initVerify`.
3. **Signature parameters:** may include **context and prehash** via `EdDSAParameterSpec`, depending on mode/protocol.

Calling `sign`/`verify` **does not automatically change** these dimensions simply because a message finished. It resets to the initialized state for the **same role and key**, keeping the parameters configured on the provider.

When changing **only the message** while keeping the same key/mode, contract-compliant reuse is possible. When changing **key, algorithm, context/prehash, or role**, **reconfigure/reinitialize explicitly**; many applications rightly choose a fresh engine per operation.

### What Is an EdDSA Context?

Java 15 introduced `java.security.spec.EdDSAParameterSpec`. Example:

~~~java
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;

Signature signer = Signature.getInstance("EdDSA");
byte[] context = "orders-v1".getBytes(StandardCharsets.US_ASCII);

signer.setParameter(new EdDSAParameterSpec(false, context));
signer.initSign(privateKey);
signer.update(message);
byte[] signed = signer.sign();
~~~

This is code **inside a method**; requires importing `StandardCharsets` and having `privateKey`/`message`. `false` means **do not use prehash mode**, and `context` binds the signature to a defined usage domain. EdDSA defines the **Ed25519ctx/Ed25519ph, Ed448/Ed448ph** variants per RFC 8032. The verifier must use the **exact same curve, key, message, context, and mode**.

**Note:** `context` is a **byte array** of at most 255 bytes, not 255 Unicode characters. Do not hash the message externally and then invoke pure EdDSA calling it "ph"; for prehash mode, use the RFC-compliant parameter supported by the provider.

## 11. Second Program: Reusing with Context and Switching Private Keys

Create the file **SignatureContextStateDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class SignatureContextStateDemo {
    static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] singleSign(KeyPair kp, byte[] message, byte[] context)
            throws Exception {
        Signature signer = Signature.getInstance("EdDSA");
        signer.setParameter(new EdDSAParameterSpec(false, context));
        signer.initSign(kp.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(KeyPair kp, byte[] message,
            byte[] signature, byte[] context) throws Exception {
        Signature v = Signature.getInstance("EdDSA");
        v.setParameter(new EdDSAParameterSpec(false, context));
        v.initVerify(kp.getPublic());
        v.update(message);
        return v.verify(signature);
    }

    static void run(NamedParameterSpec curve) throws Exception {
        KeyPairGenerator g = KeyPairGenerator.getInstance("EdDSA");
        g.initialize(curve);
        KeyPair firstKey = g.generateKeyPair();
        KeyPair secondKey = g.generateKeyPair();
        byte[] one = bytes("order:1");
        byte[] two = bytes("order:2");
        byte[] context = bytes("orders-v1");
        byte[] otherContext = bytes("payments-v1");

        Signature sign = Signature.getInstance("EdDSA");
        sign.setParameter(new EdDSAParameterSpec(false, context));
        sign.initSign(firstKey.getPrivate());
        sign.update(one);
        byte[] sigOne = sign.sign();
        sign.update(two);
        byte[] sigTwo = sign.sign();

        Signature v = Signature.getInstance("EdDSA");
        v.setParameter(new EdDSAParameterSpec(false, context));
        v.initVerify(firstKey.getPublic());
        v.update(one);
        boolean firstValid = v.verify(sigOne);
        v.update(two);
        boolean secondValid = v.verify(sigTwo);

        sign.update(one);
        sign.initSign(secondKey.getPrivate()); // Discards pending data from old key
        sign.update(two);
        byte[] secondKeySig = sign.sign();

        System.out.println("curve=" + curve.getName());
        System.out.println("sameContextFirst=" + firstValid);
        System.out.println("sameContextSecond=" + secondValid);
        System.out.println("wrongContextRejected="
                + !verify(firstKey, one, sigOne, otherContext));
        System.out.println("sameAsIndependentWithContext="
                + Arrays.equals(sigTwo,
                    singleSign(firstKey, two, context)));
        System.out.println("secondKeyValidWithSecond="
                + verify(secondKey, two, secondKeySig, context));
        System.out.println("secondKeyInvalidWithFirst="
                + !verify(firstKey, two, secondKeySig, context));
        System.out.println("reinitDroppedPendingMessage="
                + Arrays.equals(secondKeySig,
                    singleSign(secondKey, two, context)));
    }

    public static void main(String[] args) throws Exception {
        run(NamedParameterSpec.ED25519);
        run(NamedParameterSpec.ED448);
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 -encoding UTF-8 SignatureContextStateDemo.java
java SignatureContextStateDemo
~~~

**Verified stdout:**

~~~text
curve=Ed25519
sameContextFirst=true
sameContextSecond=true
wrongContextRejected=true
sameAsIndependentWithContext=true
secondKeyValidWithSecond=true
secondKeyInvalidWithFirst=true
reinitDroppedPendingMessage=true
curve=Ed448
sameContextFirst=true
sameContextSecond=true
wrongContextRejected=true
sameAsIndependentWithContext=true
secondKeyValidWithSecond=true
secondKeyInvalidWithFirst=true
reinitDroppedPendingMessage=true
~~~

### Exact Meaning of the Results

- `sameContextFirst=true` and `sameContextSecond=true`: the same `Signature` with context `orders-v1` can sign two messages; the same verifier with matching context can check both.
- `wrongContextRejected=true`: the signature is invalid when the verifier attempts to use context `payments-v1` with the same data/key.
- `sameAsIndependentWithContext=true`: the second-pass signature from the reused engine matches the signature from a fresh engine with the **same private key, message, and context** (due to EdDSA determinism in this mode).
- After `sign.update(one)`, calling `sign.initSign(secondKey.getPrivate())` **reinitializes**; the pending `one` data is not merged into the `two` signing pass with the second key.
- `secondKeyValidWithSecond=true` and `secondKeyInvalidWithFirst=true`: changing the private key changes signer identity, requiring the matching public key when verifying.
- `reinitDroppedPendingMessage=true`: the signature after switching keys matches a signature generated independently over **only message `two`**, confirming `initSign` discarded the old pending message in the test environment.

**Scope of conclusion:** The experiment on a concrete provider proves that setting `EdDSAParameterSpec` before `initSign`, preserving context across normal `sign` passes, and reinitializing a new key works. Do not extrapolate that every provider/algorithm stores parameters identically or yields identical signature bytes; test the real provider and follow the algorithm's Javadoc.

## 12. Error Cases: Is Reset After an Exception Guaranteed?

Distinguish the two paths:

| Operation Outcome | What You Can Rely On | What You Should Not Assume |
| --- | --- | --- |
| `sign()` returns `byte[]` | Engine resets to the state after `initSign` | Engine switched to VERIFY |
| `sign(outbuf,off,len)` returns byte count | Engine resets to the state after `initSign` | Bytes can still append to the previous pass |
| `verify(signature)` returns `true` | Engine resets to the state after `initVerify` | Public key can swap automatically on the next pass |
| `verify(signature)` returns `false` | Engine resets to the state after `initVerify` | One `false` broke the engine's ability to verify |
| `sign/verify/update` throws `SignatureException` | Operation failed; handle the specific error | All internal bytes/params were safely reset |

For **configuration errors** such as missing provider, wrong key, or wrong algorithm, handle the matching exception type: `NoSuchAlgorithmException`, `InvalidKeyException`, `InvalidAlgorithmParameterException`, or `SignatureException`.

**Recommendation for production code:** After an exception leaves operation state uncertain, **discard the engine and create a new one**, checking the error before running the next pass. Never retry `verify` or `sign` with the same mutable object just to see if the second attempt happens to work. Especially in multi-tenant systems, an engine holding pending data from request A must never be used for request B.

## 13. Valid Reuse Does Not Mean Thread-Safe

`Signature` stores mutable state across `initSign`, `initVerify`, `update`, and `sign/verify`. If two threads share an object:

~~~text
Thread A: initSign(keyA)
Thread A: update(messageA)
Thread B: initSign(keyB)
Thread B: update(messageB)
Thread A: sign()
~~~

the operations interleave key/message state; **there is no basis to conclude a signature of `messageA` under `keyA` was produced**. Neither the JVM nor providers guarantee `Signature` is safe for such sharing.

**Two main approaches:**

- **One `Signature` object per operation**: clearest, minimizes leftover state, and is easy to audit. Use a separate signing engine and a separate verifying engine when logic needs both.
- **Sequential reuse within a scope with clear ownership**: after each successful `sign/verify`, you may `update` a new message with the same key; if changing key/mode or encountering an exception, reinitialize or swap engines.

**Never share an engine across threads without synchronization design.** Even with a lock, you must protect the **entire `init → update → sign/verify` sequence** belonging to the same transaction, not just lock an individual `update` call. Creating a fresh object per operation is usually far less error-prone.

### Template for an Auditable Signing API

~~~java
static byte[] signEd25519(
        PrivateKey key, byte[] message) throws GeneralSecurityException {
    Signature s = Signature.getInstance("Ed25519");
    s.initSign(key);
    s.update(message);
    return s.sign();
}
~~~

This is an **illustrative method inside a class**, requiring imports for `java.security.PrivateKey`, `java.security.Signature`, and `java.security.GeneralSecurityException`. Every call creates a new engine, retaining no pending state across requests.

Similarly:

~~~java
static boolean verifyEd25519(PublicKey key,
        byte[] message, byte[] signature) throws GeneralSecurityException {
    Signature v = Signature.getInstance("Ed25519");
    v.initVerify(key);
    v.update(message);
    return v.verify(signature);
}
~~~

In both, you must **protect key material**, bound input sizes per policy, establish the source of the public key, and distinguish `false` outcomes from technical errors. Creating a fresh engine does not solve public-key trust policy, message canonicalization, or replay protection.

## 14. Do Not Confuse `Signature` State with Other Data States

A signing application typically involves several mutable objects:

| Object | Mutable State | Does `sign/verify` Reset It? |
| --- | --- | --- |
| `Signature` | Key/role/mode and bytes being updated | **Resets the signing/verifying pass's bytes upon completion**; keeps chosen role/key |
| `ByteBuffer` passed to `update` | `position`, `limit`, content | **Does not reset `ByteBuffer`**; `update` may have advanced `position` to `limit` |
| Application's `byte[] messageBytes` | Byte contents inside the array | `Signature` does not erase or modify caller's data array |
| Returned `byte[] signatureBytes` | Generated signature | Output for storage/transport; does not disappear when engine resets |
| `PrivateKey` / `PublicKey` | Key objects managed by provider | `sign/verify` does not alter or destroy keys |
| `EdDSAParameterSpec` parameters | Mode/context configured on engine | Normal `sign/verify` does not pick a new context automatically |
| Application request/transaction object | Metadata, idempotency, replay controls | `Signature` does not manage these business concerns |

**Real-world example:** An API client signs a payload and accidentally calls `signer.sign()` a second time without `update`, while the payload array is still intact. The engine signs the empty message because **it no longer remembers the updated bytes**, not because the payload array was wiped.

Similarly, with `ByteBuffer`, even though the engine resets, the buffer position may still be at the end. Accidentally calling `update(buffer)` again with `remaining()==0` feeds zero new bytes into the engine.

## 15. Common Mistakes and Consequences

1. **"`sign()` puts `Signature` back into UNINITIALIZED."** Wrong: it returns to the state right after `initSign`; you can sign again with the same key.
2. **"After `verify()`, you must call `initVerify` every single time."** Not required after a normal completed call with the same public key; the verifier already reset.
3. **"`verify=false` breaks the verifier."** Wrong: a call returning `false` also resets to VERIFY.
4. **"After `sign()`, bytes updated in the prior pass remain."** Wrong: prior-pass data is never appended to the next pass.
5. **"Without `update`, `sign()` automatically re-signs the previous message."** Wrong: in the Ed25519/Ed448 example, it signs the empty message.
6. **"`sign()` automatically switches the object to VERIFY."** Wrong: `initVerify(publicKey)` is required.
7. **"`verify()` automatically switches the object to SIGN."** Wrong: `initSign(privateKey)` is required.
8. **"One `Signature` can be used across multiple threads because it resets itself."** Wrong: post-operation reset is not thread safety for stateful call sequences.
9. **"Just put a lock around `sign()`."** Wrong: key, params, and all `update` calls must belong to one atomic operation by design.
10. **"`sign(outbuf,off,len)` does not reset because it does not return `byte[]`."** Wrong: this overload also resets upon completion.
11. **"`verify(sig,offset,length)` does not reset."** Wrong: this overload also resets.
12. **"`update(ByteBuffer)` does not advance the buffer's position."** Wrong: upon completion, `position` advances to `limit`.
13. **"Ed25519 signatures are deterministic, so the engine remembers the message."** Wrong: determinism comes from the algorithm/key/message, not retaining prior messages.
14. **"Invalid signatures always cause `verify` to throw an exception."** Wrong: normally `false` if format-valid yet mismatched; format/engine errors can throw `SignatureException`.
15. **"After an exception, just call `sign()` again because the API guarantees reset."** There is no general guarantee as with normal completion; reinitialize or, safer yet, create a new engine.
16. **"Switching keys only needs reassigning `PrivateKey key` in code."** Wrong: the engine must receive the new key via `initSign(key)`.
17. **"Ed25519 and Ed448 are the same algorithm object since both are EdDSA."** Wrong: key/params/algorithm must stay compatible.
18. **"A signature verifying as true proves the sender is trusted."** Wrong: you must authenticate provenance and authorization of the public key in the protocol.
19. **"Passing text input without specifying a charset verifies everywhere."** Wrong: `update` processes bytes; serialization/UTF-8 must be agreed upon.
20. **"`Signature` prevents replay across passes automatically."** Wrong: it tracks neither request IDs nor timestamps; replay defense is protocol logic.

## 16. Practical Production Signing/Verification System Checklist

| Check Question | Answer / Action Needed |
| --- | --- |
| Are algorithm and curve chosen? | `Ed25519` or `Ed448` per protocol; verify provider support |
| Are the matching private/public keys used? | Specify `initSign`/`initVerify` with the right key |
| Are input bytes strictly defined? | Use UTF-8/canonical serialization per contract |
| Does each request own a dedicated engine? | Prefer creating a new `Signature` per operation |
| Are there multiple `update` calls? | They concatenate bytes within the **same** operation; verify order |
| After sign/verify completes, was a new message updated? | Engine reset, while key/role stayed active |
| Are you changing key or role? | Call `initSign`/`initVerify` or create a new engine |
| Using EdDSA context/prehash? | Synchronize mode/context between signer and verifier |
| How to handle `verify=false`? | Reject invalid signature; verifier can be reused for next pass if no exception occurred |
| How to handle an exception? | Do not rely on leftover state; create/reinitialize engine properly |
| Using `ByteBuffer`? | Track `position/limit`; snapshot/duplicate if needed |
| Is the public key verified as trusted? | A valid signature binds only to the chosen key; identity policy is needed |
| Is replay protection present? | Include version, nonce/sequence, timestamp in signed payload and validate in business logic |
| Were interoperability and providers tested? | Test on real JDK/provider/formats and chosen algorithm |

## 17. Practice Exercises and Passing Criteria

**Exercise 1 — Predict the state machine.** Identify state after `getInstance`, `initSign`, `update`, `sign`, `initVerify`, `verify`. **Pass** when recognizing `sign` returns to SIGN and `verify` returns to VERIFY, not UNINITIALIZED.

**Exercise 2 — Sign two messages with one engine.** Using Ed25519 and Ed448, sign `invoice:001` then `invoice:002` without reinitializing. **Pass** when both signatures verify and the second matches an independent engine signing `invoice:002`.

**Exercise 3 — Omit `update`.** Call `sign()` immediately after a completed `sign()`. **Pass** when explaining why the new pass signs the empty message in the EdDSA demo rather than re-signing the old message.

**Exercise 4 — Verify invalid then valid.** With the same public key, verify a wrong message to get `false`, then `update` the right message and verify again. **Pass** when result goes `false → true` without calling `initVerify` again between passes.

**Exercise 5 — Wrong operation direction.** After `initVerify`, call `sign()`; then call `initSign` and retry. **Pass** when identifying `SignatureException` on the wrong-direction call and valid behavior after switching modes.

**Exercise 6 — Buffered overloads.** Use `sign(outbuf,off,len)`, verify just the signature slice, and sign again. **Pass** when recognizing it also resets upon completion and handles offset/length properly.

**Exercise 7 — `ByteBuffer`.** Sign a slice of a buffer, check `position()==limit()`, and verify with the exact bytes. **Pass** when distinguishing buffer state from `Signature` state.

**Exercise 8 — Switch private keys.** Feed one message into `update`, then `initSign` with a different key and sign another message. **Pass** when the resulting signature is valid only for the new key/message and old pending bytes were not signed.

**Exercise 9 — Context.** Configure EdDSA context `orders-v1`, sign two passes; verify with the matching context and a different context. **Pass** when all four parameters (curve/key/message/context) are kept consistent.

**Exercise 10 — Concurrent API design.** Build a signing API receiving concurrent requests. **Pass** when each operation manages its own engine or locks the entire init/update/sign sequence as a transaction, handles exceptions intentionally, and avoids a shared static mutable signer.

**Exercise 11 — Difference between `false` and exceptions.** Describe three scenarios: `verify=false`, `SignatureException`, and `InvalidKeyException`. **Pass** when distinguishing signature mismatch, operation/format/provider failure, and invalid key.

**Exercise 12 — Sign exact bytes.** Construct a payload containing signed algorithm, version, request ID, and nonce/timestamp; verify with identical serialization. **Pass** when explaining that `Signature` only validates bytes + key, without automatically preventing replay or authenticating the public key's origin.

## 18. Official Standards and Currently Applicable Documentation

- [Oracle Java SE 25 — Signature](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): three-phase model, `initSign`/`initVerify`, `update`, and **post-`sign`/`verify` reset contract**, including buffer overloads.
- [Oracle Java SE 25 — SignatureSpi](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SignatureSpi.html): provider role, backend `engineSign`, `engineVerify`, and `engineUpdate` operations.
- [Oracle Java SE 25 — EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): prehash and context, EdDSA modes, context limits.
- [Oracle Java SE 25 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ED25519` and `ED448`.
- [Oracle Java SE 25 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyPairGenerator.html): generating key pairs with explicit parameter sets.
- [JEP 339 — EdDSA (JDK 15)](https://openjdk.org/jeps/339): Ed25519/Ed448 integrated into JCA, the Java 15 context for this lesson.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): algorithm parameters, Ed25519/Ed448 signatures, context, and prehash.

**Takeaway:** `Signature` **is not destroyed** and **does not revert to UNINITIALIZED** after a `sign`/`verify` call completes normally. It returns to **SIGN/VERIFY with the initialized key**, and the data from the completed pass is reset. Proper sequential reuse is valid, yet **always `update` the new message**, actively call `initSign`/`initVerify` when switching keys/roles, keep mode/context consistent, and **never share a mutable engine across threads or requests without clear ownership**.
