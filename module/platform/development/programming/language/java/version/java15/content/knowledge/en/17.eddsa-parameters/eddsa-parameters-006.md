# Context Length Limit in EdDSA (Java 15+)

> **Parent topic: EdDSA Parameters.** In Java 15 and later, `java.security.spec.EdDSAParameterSpec` configures Ed25519/Ed448 modes, including an optional **context**. Per RFC 8032 and the current Javadoc, context has a **maximum length of 255 octets (255 bytes)**. This limit applies to the **context byte array**, **not** the number of characters in a `String`, Unicode code points, UTF-16 code units, or the length of the data being signed. Data to be signed can be longer than 255 bytes.

This lesson uses APIs still supported in modern Java; complete examples were compiled with `javac --release 17` and run on JDK 24.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. State the exact limit accurately: **`0 ≤ context.length ≤ 255`**, where `context` is a `byte[]`.
2. Understand **context**, **message**, and **key** are three distinct pieces of data; the 255 limit does not apply to the message or keys.
3. Use both constructors `EdDSAParameterSpec(boolean prehash)` and `EdDSAParameterSpec(boolean prehash, byte[] context)`, and understand the difference between **not supplying a context** and **supplying an empty array**.
4. Catch `InvalidParameterException` accurately for a 256-byte context, and `NullPointerException` for `null` in the two-parameter constructor.
5. Check the limit safely using `context.getBytes(StandardCharsets.UTF_8).length` after establishing encoding rules; never use `String.length()` to decide.
6. Configure `Signature` with the same context on both the signing and verifying sides; distinguish pure Ed25519, Ed25519ctx, Ed25519ph, Ed448, and Ed448ph.
7. Handle Unicode/malformed UTF-16, normalization, domain separation, interoperability, and security policies when multiple services exist.
8. Write negative tests for lengths 255/256, missing context, differing contexts, differing prehash modes, and messages longer than 255 bytes.

## 2. What Is Context and Why Can It Only Be 255 Bytes Long?

### 2.1. Context Is a Byte Sequence Separate from the Message

In context-capable EdDSA variants, signer and verifier agree on a short byte sequence to **bind the signature to its usage context**, such as a protocol identifier:

~~~text
context = UTF8("com.example.billing:receipt-v1")
message = bytes of the actual invoice
private key = signing key
public key  = verification key

Sign(privateKey, context, message)
Verify(publicKey, same context, same message, signature)
~~~

Context must not be treated as arbitrary text you can change after signing: if the context used during verification differs from the bytes the signer used, the signature will normally be rejected.

It is useful for reducing the risk that a signature created for application/protocol A is accepted by application/protocol B using the same key pair. However, context **does not authenticate identity**, grant authorization, or keep the message confidential. The recipient must still trust the public key, understand the protocol properly, and perform authorization checks.

### 2.2. Why 255?

RFC 8032 uses a single **octet** to represent context length when constructing the *domain separation* value:

~~~text
dom2(phflag, C) for Ed25519ctx/Ed25519ph:
    prefix || byte(phflag) || byte(length(C)) || C

dom4(phflag, C) for Ed448/Ed448ph:
    prefix || byte(phflag) || byte(length(C)) || C

Limit: 0 ≤ length(C) ≤ 255 octets.
~~~

`prefix` is a fixed string specified by RFC 8032; it is not an arbitrary string chosen by the application. A single length octet can only represent numbers `0..255`, so a **256-byte context has no valid representation** in these modes.

This is a **limit on the context parameter**, not a limit on signature, key, or message length. For large messages, `Signature.update(...)` APIs can accept multiple chunks of data; naturally, memory, speed, and application limits must still be controlled.

### 2.3. Length Comparison Table

| Data | Unit / length | Does the 255-byte context limit apply? |
| --- | --- | --- |
| `byte[] context` | **0 to 255 bytes** | **Yes** |
| `String contextText` | UTF-16 code units when calling `length()` | Not the way to measure the limit |
| `String` after UTF-8 encoding | `getBytes(UTF_8).length` | **Yes**, if these bytes are used as context |
| `byte[] message` | Message bytes to sign | **No** |
| Ed25519 signature | 64 bytes | No; signature format size |
| Ed448 signature | 114 bytes | No; signature format size |
| Ed25519 raw public key | 32 bytes | No; public key size |
| Ed448 raw public key | 57 bytes | No; public key size |

Therefore, do not write "EdDSA signatures only support messages up to 255 characters." That confuses **context** with **message**.

## 3. `EdDSAParameterSpec` API Still Used in Modern Java

The `java.security.spec.EdDSAParameterSpec` class was introduced in Java 15 (JEP 339) and continues to be documented in Java SE 25. It implements `AlgorithmParameterSpec` and has two constructors:

~~~java
// Illustrative snippet inside a method, not a standalone program.
import java.security.spec.EdDSAParameterSpec;

// Context not supplied:
EdDSAParameterSpec noContext =
    new EdDSAParameterSpec(false);

// Context present, 0 bytes long:
EdDSAParameterSpec emptyContext =
    new EdDSAParameterSpec(false, new byte[0]);

// Context 255 bytes long:
EdDSAParameterSpec maxContext =
    new EdDSAParameterSpec(false, new byte[255]);
~~~

**`prehash`** is a flag selecting RFC 8032's *prehash* mode, not a way to "compress context to make it shorter." Both `prehash=false` and `prehash=true` are subject to the **255-byte** limit when context is present.

### 3.1. Both Constructors and Exceptions

| Statement | Result |
| --- | --- |
| `new EdDSAParameterSpec(false)` | Context **not present**; `getContext().isEmpty() == true` |
| `new EdDSAParameterSpec(false, new byte[0])` | Context **present but empty**; `getContext().isPresent() == true` |
| `new EdDSAParameterSpec(false, new byte[255])` | Accepted; 255-byte context |
| `new EdDSAParameterSpec(false, new byte[256])` | Throws `InvalidParameterException` |
| `new EdDSAParameterSpec(false, (byte[]) null)` | Throws `NullPointerException` |
| `new EdDSAParameterSpec(true, new byte[255])` | Accepted; prehash does not raise the limit |

`InvalidParameterException` is a subclass of `IllegalArgumentException`, though the exact exception name should be stated when explaining constructor behavior. This error occurs **when constructing `EdDSAParameterSpec`**, before reaching `Signature.sign()` or `Signature.verify()`.

### 3.2. `getContext()` Returns `Optional<byte[]>`

~~~java
// Illustration. values is a valid EdDSAParameterSpec.
boolean hasContext = values.getContext().isPresent();
byte[] bytes = values.getContext().orElseThrow();
int length = bytes.length;
~~~

- With the one-parameter constructor, `getContext()` returns `Optional.empty()`.
- With the two-parameter constructor and an empty array, it returns a **present** `Optional`, with length `0`.
- The Javadoc states the constructor **copies** the context array, and `getContext()` returns a **copy**. Mutating the source array or the array retrieved from the getter does not alter the stored parameter.
- `getContext().orElseThrow()` is only suitable when you know context is present; otherwise, handle `Optional` properly.
- Context data is stored as raw bytes; it does not automatically encode/decode `String` or normalize Unicode.

## 4. Choosing EdDSA Modes: "Absent" and "Empty" Are Not Always Equivalent

A common interoperability bug is assuming an **empty array** always means the same as **no context supplied**.

| `Signature` algorithm | `prehash` | Context in `EdDSAParameterSpec` | Meaning per RFC/JCA |
| --- | --- | --- | --- |
| `Ed25519` | `false` | **Not present** | Pure Ed25519 (*pure Ed25519*) |
| `Ed25519` | `false` | **Present**, including empty array | Ed25519ctx (RFC recommends non-empty context) |
| `Ed25519` | `true` | With or without context | Ed25519ph, with corresponding context mode |
| `Ed448` | `false` | Present or absent, may be empty | Ed448 with context (empty is the default) |
| `Ed448` | `true` | Present or absent, may be empty | Ed448ph |

**Key point for Ed25519:**

~~~text
no context:
    new EdDSAParameterSpec(false)
    -> Pure Ed25519, dom2 adds no prefix

present but empty context:
    new EdDSAParameterSpec(false, new byte[0])
    -> Ed25519ctx with 0-byte context, has dom2 prefix
    -> not the same signing mode as pure Ed25519
~~~

RFC 8032 recommends `Ed25519ctx` **should not use an empty context**. If using pure Ed25519 because a protocol requires it, leave context **absent** instead of accidentally passing `new byte[0]`. For Ed448, RFC 8032 always applies the `dom4` mechanism and the default context value is empty; in the tested JDK provider, "absent" and "present but empty" yield equivalent verification results when `prehash=false`.

**Do not treat "Optional empty context" and "empty `byte[]` context" as a universal convention across all variants**. Protocols must explicitly specify whether they use pure Ed25519, Ed25519ctx, Ed25519ph, Ed448, or Ed448ph.

## 5. Example 1 — Demonstrating the 255-Byte Limit and Characters vs. Bytes

**File `EdDSAContextLimitDemo.java` — standalone, Java 17+:**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.InvalidParameterException;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class EdDSAContextLimitDemo {
    public static void main(String[] args) {
        EdDSAParameterSpec absent = new EdDSAParameterSpec(false);
        EdDSAParameterSpec empty = new EdDSAParameterSpec(
                false, new byte[0]);
        System.out.println("absentPresent=" +
                absent.getContext().isPresent());
        System.out.println("emptyPresent=" +
                empty.getContext().isPresent());
        System.out.println("emptyLength=" +
                empty.getContext().orElseThrow().length);

        EdDSAParameterSpec max = new EdDSAParameterSpec(
                false, new byte[255]);
        System.out.println("maxLengthAccepted=" +
                max.getContext().orElseThrow().length);

        try {
            new EdDSAParameterSpec(false, new byte[256]);
            System.out.println("overLimitRejected=false");
        } catch (InvalidParameterException expected) {
            System.out.println("overLimitRejected=true");
        }

        try {
            new EdDSAParameterSpec(false, null);
            System.out.println("nullRejected=false");
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        String accented = "\u00E9".repeat(128);
        byte[] utf8 = accented.getBytes(StandardCharsets.UTF_8);
        System.out.println("accentedUtf16Units=" +
                accented.length());
        System.out.println("accentedUtf8Bytes=" + utf8.length);

        try {
            new EdDSAParameterSpec(false, utf8);
            System.out.println("utf8OverLimitRejected=false");
        } catch (InvalidParameterException expected) {
            System.out.println("utf8OverLimitRejected=true");
        }

        String smile = new String(Character.toChars(0x1F642))
                .repeat(64);
        System.out.println("emojiCodePoints=" +
                smile.codePointCount(0, smile.length()));
        System.out.println("emojiUtf16Units=" + smile.length());
        System.out.println("emojiUtf8Bytes=" +
                smile.getBytes(StandardCharsets.UTF_8).length);

        byte[] source = "context-v1"
                .getBytes(StandardCharsets.UTF_8);
        EdDSAParameterSpec copied = new EdDSAParameterSpec(
                false, source);
        byte first = source[0];
        source[0] = 'X';
        System.out.println("constructorCopies=" +
                (copied.getContext().orElseThrow()[0] == first));

        byte[] exposed = copied.getContext().orElseThrow();
        exposed[0] = 'Y';
        System.out.println("getterCopies=" +
                (copied.getContext().orElseThrow()[0] == first));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 EdDSAContextLimitDemo.java
java EdDSAContextLimitDemo
~~~

**Deterministic stdout** (verified on JDK 24):

~~~text
absentPresent=false
emptyPresent=true
emptyLength=0
maxLengthAccepted=255
overLimitRejected=true
nullRejected=true
accentedUtf16Units=128
accentedUtf8Bytes=256
utf8OverLimitRejected=true
emojiCodePoints=64
emojiUtf16Units=128
emojiUtf8Bytes=256
constructorCopies=true
getterCopies=true
~~~

### 5.1. Breakdown of Each Part

**255 accepted, 256 rejected:** The two-parameter constructor allows contexts up to **255 bytes** inclusive; 256 exceeds the limit and throws `InvalidParameterException` immediately.

**Not supplying differs from an empty array:** The `getContext().isPresent()` flag reflects two distinct states; this directly affects how pure Ed25519 and Ed25519ctx compute domain separation.

**"128 characters" can be 256 bytes:**
- `"\u00E9"` (precomposed é) is 1 UTF-16 code unit but encodes in UTF-8 to **2 bytes**. Repeating 128 times yields 128 code units and **256 bytes**.
- The emoji `🙂` is 1 Unicode code point, usually takes **2 UTF-16 code units** and **4 UTF-8 bytes**; repeating 64 times yields 64 code points, 128 code units, and **256 bytes**.
- Both examples exceed the `255` limit even though familiar "character" counts are smaller than 255.

**Array copies:** `EdDSAParameterSpec` does not retain a direct reference to the source array. Modifying `source` or the array retrieved from `getContext()` does not alter the configured context; this reduces the risk of bugs from accidental array mutation during signing/verification.

## 6. Example 2 — Context Limit Is Not Message Limit; Both Sides Must Use the Same Context

In this example, a `Signature` engine is configured as follows:

~~~java
// Illustrative code snippet inside a method:
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.setParameter(new EdDSAParameterSpec(
        false, contextBytes));
signer.update(messageBytes);
byte[] signature = signer.sign();
~~~

The verifying side must select the **same algorithm, same prehash mode, same context bytes, and same message bytes**.

**File `EdDSAContextSignatureDemo.java` — standalone Java 17+ program:**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdDSAParameterSpec;
import java.util.Arrays;

public class EdDSAContextSignatureDemo {
    static byte[] sign(String algorithm, PrivateKey privateKey,
                       byte[] message, EdDSAParameterSpec parameters)
            throws Exception {
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(privateKey);
        if (parameters != null) {
            signer.setParameter(parameters);
        }
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(String algorithm, PublicKey publicKey,
                          byte[] message, byte[] signature,
                          EdDSAParameterSpec parameters) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(publicKey);
        if (parameters != null) {
            verifier.setParameter(parameters);
        }
        verifier.update(message);
        return verifier.verify(signature);
    }

    static void run(String algorithm) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance(algorithm)
                .generateKeyPair();
        byte[] message = "approve build #42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] contextA = "release-v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] contextB = "billing-v1"
                .getBytes(StandardCharsets.UTF_8);

        EdDSAParameterSpec a =
                new EdDSAParameterSpec(false, contextA);
        EdDSAParameterSpec b =
                new EdDSAParameterSpec(false, contextB);
        EdDSAParameterSpec empty =
                new EdDSAParameterSpec(false, new byte[0]);
        EdDSAParameterSpec absent =
                new EdDSAParameterSpec(false);

        byte[] signature = sign(
                algorithm, pair.getPrivate(), message, a);

        System.out.println(algorithm + ".sameContext=" +
                verify(algorithm, pair.getPublic(),
                        message, signature, a));
        System.out.println(algorithm + ".differentContextRejected=" +
                !verify(algorithm, pair.getPublic(),
                        message, signature, b));
        System.out.println(algorithm + ".absentContextRejected=" +
                !verify(algorithm, pair.getPublic(),
                        message, signature, absent));

        byte[] defaultSignature = sign(
                algorithm, pair.getPrivate(), message, null);
        byte[] emptySignature = sign(
                algorithm, pair.getPrivate(), message, empty);

        System.out.println(algorithm + ".defaultVsEmptySameBytes=" +
                Arrays.equals(defaultSignature, emptySignature));
        System.out.println(algorithm + ".defaultVerifyWithEmpty=" +
                verify(algorithm, pair.getPublic(),
                        message, defaultSignature, empty));

        EdDSAParameterSpec prehashA =
                new EdDSAParameterSpec(true, contextA);
        byte[] prehashSignature = sign(
                algorithm, pair.getPrivate(), message, prehashA);

        System.out.println(algorithm + ".prehashVerifies=" +
                verify(algorithm, pair.getPublic(),
                        message, prehashSignature, prehashA));
        System.out.println(algorithm + ".prehashMismatchRejected=" +
                !verify(algorithm, pair.getPublic(),
                        message, prehashSignature, a));

        byte[] largeMessage = new byte[1024];
        Arrays.fill(largeMessage, (byte) 42);
        EdDSAParameterSpec maxContext =
                new EdDSAParameterSpec(false, new byte[255]);
        byte[] largeSignature = sign(
                algorithm, pair.getPrivate(),
                largeMessage, maxContext);

        System.out.println(algorithm + ".bigMessageWithMaxContext=" +
                verify(algorithm, pair.getPublic(),
                        largeMessage, largeSignature, maxContext));
    }

    public static void main(String[] args) throws Exception {
        run("Ed25519");
        run("Ed448");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 EdDSAContextSignatureDemo.java
java EdDSAContextSignatureDemo
~~~

**Stdout from JDK 24 / default provider:**

~~~text
Ed25519.sameContext=true
Ed25519.differentContextRejected=true
Ed25519.absentContextRejected=true
Ed25519.defaultVsEmptySameBytes=false
Ed25519.defaultVerifyWithEmpty=false
Ed25519.prehashVerifies=true
Ed25519.prehashMismatchRejected=true
Ed25519.bigMessageWithMaxContext=true
Ed448.sameContext=true
Ed448.differentContextRejected=true
Ed448.absentContextRejected=true
Ed448.defaultVsEmptySameBytes=true
Ed448.defaultVerifyWithEmpty=true
Ed448.prehashVerifies=true
Ed448.prehashMismatchRejected=true
Ed448.bigMessageWithMaxContext=true
~~~

### 6.1. Reading the Results Accurately

**`sameContext=true`:** Both signer and verifier use the same context `release-v1`, same message, and same key; the signature matches.

**`differentContextRejected=true`:** Changing context from `release-v1` to `billing-v1` while keeping the original message and signature causes verification to fail. That is the purpose of context-based domain separation.

**`absentContextRejected=true`:** A signature created with context `release-v1` no longer matches if the verifier runs without context.

**Ed25519: `defaultVsEmptySameBytes=false` and `defaultVerifyWithEmpty=false`:** Pure Ed25519 (`context` absent) differs from Ed25519ctx passed an empty array (context present). This easily causes bugs when a wrapper API converts `null` into `new byte[0]` without documenting the protocol mode.

**Ed448: `defaultVsEmptySameBytes=true` and `defaultVerifyWithEmpty=true`:** In RFC 8032, Ed448 includes a domain separator even when context is empty. For the tested JDK/provider, omitting context and passing an empty array lead to the same mode when `prehash=false`. **Do not infer from this that Ed25519 behaves the same way.**

**`prehashVerifies=true` and `prehashMismatchRejected=true`:** Enabling `prehash=true` changes the signature mode; the verifier must use the matching mode. `Ed25519ph`/`Ed448ph` is not the application manually calling `MessageDigest` before using pure `Ed25519`/`Ed448`.

**`bigMessageWithMaxContext=true`:** A **1024-byte** message still signs and verifies with a **255-byte context**. Therefore, the statement "EdDSA cannot sign messages longer than 255 bytes" is **false**.

### 6.2. How Different Lengths Can Be Valid

- `context = new byte[255]`: valid.
- `message = new byte[1024]`: valid with the API in the example, as it is not subject to the context limit.
- `context = new byte[256]`: rejected by `EdDSAParameterSpec`.
- `context = new byte[0]`: accepted by the constructor, but carries distinct semantics.
- `Signature.setParameter(...)` may be rejected by a provider that does not support a mode, even if `EdDSAParameterSpec` itself is valid. When integrating with a provider/HSM, check capabilities and include interoperability negative tests.

Never try to "fix" an over-length context error by reordering `initSign`, `setParameter`, and `update`; you must **redefine the context bytes per protocol** within the limit.

## 7. Unicode: The Limit Is Measured in Encoded Bytes, Not `String.length()`

In Java, `String.length()` counts **UTF-16 code units**, not user-perceived characters and not UTF-8 bytes. For a context that must be passed as `byte[]`, you need to choose a standard encoding and **count bytes after encoding**.

### 7.1. Quantity Examples

| Unicode string context | UTF-16 code units | Code points | UTF-8 bytes | Fits in 255 bytes? |
| --- | ---: | ---: | ---: | --- |
| `"A".repeat(255)` | 255 | 255 | **255** | Yes |
| `"A".repeat(256)` | 256 | 256 | **256** | No |
| `"\u00E9".repeat(127) + "A"` | 128 | 128 | **255** | Yes |
| `"\u00E9".repeat(128)` | 128 | 128 | **256** | No |
| `"🙂".repeat(63)` | 126 | 63 | **252** | Yes |
| `"🙂".repeat(64)` | 128 | 64 | **256** | No |
| `"e\u0301"` (e + combining acute) | 2 | 2 | **3** | Yes |
| `"\u00E9"` (precomposed é) | 1 | 1 | **2** | Yes |

Do not use `s.codePointCount(0,s.length())` to decide whether it exceeds 255. Code points do not accurately measure bytes either. For example, emoji `🙂` takes 4 UTF-8 bytes, yet is one code point.

### 7.2. Unicode Normalization: Same Visual Text, Potentially Different Bytes

`"e\u0301"` (letter e + combining acute) and `"\u00E9"` (precomposed é) may render identically, yet:
- Before normalization, the context can be **3 UTF-8 bytes**.
- After NFC normalization, it can be **2 UTF-8 bytes**.
- Two contexts with **different bytes** will yield different signatures or verification mismatches if the two sides encode differently.

If a protocol allows user-facing Unicode contexts, both sides must agree on normalization (if any), encoder, malformed Unicode handling, protocol version, and byte length. **Never normalize arbitrarily on only one side**. For domain identifiers, a **fixed ASCII string from trusted configuration** generally carries less risk than arbitrary client-supplied context.

### 7.3. Do Not Silently Replace Invalid Unicode

`String.getBytes(StandardCharsets.UTF_8)` is convenient, yet may emit replacement bytes when the `String` contains malformed UTF-16 (such as an unpaired surrogate). For security-relevant context values, if the protocol requires strict encoding, use `CharsetEncoder` with `CodingErrorAction.REPORT` to reject invalid input rather than silently replacing it.

## 8. Example 3 — Strict UTF-8 Encoding Before Enforcing the 255-Byte Limit

The following `strictUtf8Context` function:
1. Encodes `String` to UTF-8 and rejects malformed UTF-16.
2. Copies the bytes into a standalone `byte[]`.
3. Checks **`bytes.length <= 255`**.
4. Can pass the bytes directly into `EdDSAParameterSpec`.

**File `EdDSAContextUtf8Demo.java` — standalone Java 17+:**

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.security.spec.EdDSAParameterSpec;

public class EdDSAContextUtf8Demo {
    static byte[] strictUtf8Context(String value)
            throws CharacterCodingException {
        ByteBuffer result = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));

        byte[] bytes = new byte[result.remaining()];
        result.get(bytes);
        if (bytes.length > 255) {
            throw new IllegalArgumentException(
                    "EdDSA context exceeds 255 bytes");
        }
        return bytes;
    }

    public static void main(String[] args) throws Exception {
        String exactly255 = "\u00E9".repeat(127) + "A";
        byte[] accepted = strictUtf8Context(exactly255);
        EdDSAParameterSpec spec =
                new EdDSAParameterSpec(false, accepted);
        System.out.println("exact255Bytes=" +
                spec.getContext().orElseThrow().length);

        try {
            strictUtf8Context("\u00E9".repeat(128));
            System.out.println("over255Rejected=false");
        } catch (IllegalArgumentException expected) {
            System.out.println("over255Rejected=true");
        }

        try {
            strictUtf8Context(new String(new char[] {'\uD800'}));
            System.out.println("malformedUtf16Rejected=false");
        } catch (CharacterCodingException expected) {
            System.out.println("malformedUtf16Rejected=true");
        }

        String decomposed = "e\u0301";
        String nfc = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);
        System.out.println("decomposedUtf8Bytes=" +
                strictUtf8Context(decomposed).length);
        System.out.println("nfcUtf8Bytes=" +
                strictUtf8Context(nfc).length);
        System.out.println("sameRawBytes=" +
                java.util.Arrays.equals(
                        strictUtf8Context(decomposed),
                        strictUtf8Context(nfc)));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 EdDSAContextUtf8Demo.java
java EdDSAContextUtf8Demo
~~~

**Stdout verified on JDK 24:**

~~~text
exact255Bytes=255
over255Rejected=true
malformedUtf16Rejected=true
decomposedUtf8Bytes=3
nfcUtf8Bytes=2
sameRawBytes=false
~~~

**Explanation:** `exactly255` has 128 UTF-16 code units yet exactly 255 UTF-8 bytes; the constructor accepts it. The 128 `é` characters case has 256 bytes and is rejected. Unpaired surrogates are not silently replaced. Two nearly identical strings (`e\u0301` and `é`) have different byte representations, so context must be specified at the **protocol layer**.

**Helper limitations:** This function does not normalize Unicode automatically; normalization in `main` is solely to **observe the difference**. If a protocol mandates NFC, apply NFC before encoding on **both signer and verifier**, validate after normalization, and document the rule in the protocol version. In real service APIs, also check `value == null` and limit input text length early to avoid excessive memory allocation while encoding.

## 9. Why Should Context Not Be Truncated to 255 Bytes?

A seemingly convenient workaround that is **unsafe for interoperability**:

~~~java
// Anti-pattern to AVOID, not a standalone program.
byte[] original = input.getBytes(StandardCharsets.UTF_8);
byte[] context = Arrays.copyOf(original, Math.min(255, original.length));
~~~

Truncating the byte array:
- Causes **two different long contexts** sharing the first 255 bytes to collapse into the same context.
- Can slice in the middle of a multi-byte UTF-8 sequence, producing a context that is no longer valid encoding of the original text.
- Breaks interoperability whenever signer and verifier apply different truncation logic.
- Blurs domain namespaces when an attacker controls context text and truncation occurs silently.

**Recommended:** Define a context of valid length right in the **protocol specification**, such as a stable ASCII domain identifier; if input exceeds 255 bytes, **reject** it with a clear error. If an organization needs extensive metadata (tenant, audience, resource, expiry, nonce), consider placing it inside the **signed message** using a canonical schema/serialization rather than stuffing everything into context.

Do not automatically take `SHA-256(context)` to "work around" the limit unless both sides of the protocol have designed and standardized that mapping. The context would no longer be the original raw context, impacting namespaces, interop, and threat models.

## 10. Context, Prehash, and Interoperability Traps

### 10.1. `prehash=true` Does Not Raise the 255 Limit

~~~java
// Illustrative snippet.
EdDSAParameterSpec prehash =
    new EdDSAParameterSpec(true, contextBytes);
~~~

A 256-byte context is still rejected because it uses the same constructor. `prehash` selects Ed25519ph or Ed448ph depending on the algorithm, not "prehash the context" to shrink 256 bytes down to 255.

**Important:** Do not run `SHA-512(message)` manually, feed the digest into `Signature("Ed25519")`, and call it Ed25519ph. RFC 8032 defines Ed25519ph with its own domain separation and hashing mode; use `EdDSAParameterSpec(true, ...)` with a supporting provider when the protocol requires it.

### 10.2. Message Length Is Not Restricted by Context

In Example 2, `largeMessage` is `1024 bytes` and `context` is `255 bytes`. They still sign and verify successfully. RFC 8032 specifies messages of arbitrary length at the algorithm level; however, real applications should enforce size limits dictated by resources and protocol design.

For large data, calling `Signature.update(byte[], offset, len)` in chunks can avoid allocating one huge message copy, provided the byte sequence stays identical. Chunk order must not change and chunks must not be omitted on the verifying side.

### 10.3. Different Context Means Different Mode/Protocol

Parties must agree on the **exact bytes** of context and prehash mode. If one side uses `"release-v1"` and the other uses `"Release-V1"`, extra spaces, different newlines, or a different UTF-8 encoding, the signature will no longer match.

Do not wait until `verify=false` and then try a list of arbitrary contexts to "find the right context." Context rules must be determined from **trusted protocol configuration** and message version.

### 10.4. Do Not Confuse Domain Separation with Authentication

Two systems sharing the same public key with different contexts will not accidentally verify each other's signatures. However, if an attacker can generate a key pair and supply their own public key, their signature still verifies against their own key. Context **does not prove a key belongs to a trusted signer**.

The verifier must:
- Obtain a public key that is trusted/pinned/validated per policy.
- Ensure the Ed25519/Ed448 algorithm and prehash mode match the trusted protocol.
- Use a fixed context or one chosen from a configured allowlist.
- Check message semantics, audience, issuer, authorization, and nonce/freshness where applicable.
- Reject malformed input, oversized context, or unsupported provider parameters.

## 11. Common Mistakes and Fixes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| "Context max 255 characters" | Unicode uses 1–4 UTF-8 bytes per code point | Check `byte[].length` after encoding |
| Using `String.length() <= 255` to validate | `length()` counts UTF-16 code units | Use `getBytes(UTF_8).length` or a strict encoder |
| Passing `new byte[256]` to `EdDSAParameterSpec` | RFC limit is 255 bytes | Shorten context per protocol or reject |
| Catching `InvalidAlgorithmParameterException` for constructor | Overlong context in constructor throws `InvalidParameterException` | Catch the exact exception or policy-layer `IllegalArgumentException` |
| Passing `null` to two-parameter constructor | Javadoc forbids null | Use one-parameter constructor for absent context |
| Treating `new byte[0]` same as absent context | Empty Ed25519ctx differs from pure Ed25519 | Explicitly specify mode and spec construction |
| Using empty context for Ed25519ctx without understanding variant | RFC 8032 recommends Ed25519ctx context not be empty | Use a meaningful context or pure Ed25519 if protocol needs it |
| Changing context on verifier side | Domain separation is folded into the signature | Sign and verify with the exact same context bytes |
| Letting clients supply arbitrary unbounded context | Causes context confusion / namespace ambiguity | Context comes from trusted protocol/allowlist |
| Truncating `byte[]` to 255 bytes | Causes prefix collisions and mid-UTF-8 cuts | Reject invalid input; never silently truncate |
| Normalizing Unicode on only one side | Identical-looking text yields different byte representations | Specify encoding + normalization for both sides |
| Using `getBytes()` with default charset | Depends on platform default charset/encoding policy | Use `StandardCharsets.UTF_8`, strict if needed |
| Splitting context across multiple `update(...)` calls | `update(...)` is for the **message**, not context | Pass the full context via `EdDSAParameterSpec` |
| Thinking `prehash=true` allows longer context | Prehash only selects the EdDSA variant | Still limited to 255 bytes |
| Falling back to pure Ed25519 on verification failure | Opens downgrade/protocol confusion risks | Fail closed and check configured mode |
| Treating context as secret | Context is domain-separation data, not a secret key | Do not rely on context to conceal data |
| Treating successful `verify` as granted authorization | Crypto does not automatically verify identity/authorization | Verify trust and policy independently |
| Reusing one `Signature` instance concurrently across threads | Stateful API, not thread-safe | Create/confine instances per operation or synchronize safely |

## 12. Checklist for Production Implementation

- [ ] Context is defined as a **byte sequence**, measured in **octets**.
- [ ] Context length is from `0` to `255`; `256`-byte inputs are rejected before signing.
- [ ] If context derives from text, codec and normalization policy are agreed upon; check **UTF-8 bytes**, not character count.
- [ ] **Absent** and **present-but-empty** are distinguished in API/protocol.
- [ ] Pure Ed25519 does not accidentally turn into Ed25519ctx via a wrapper passing an empty array.
- [ ] Signer and verifier use identical `EdDSAParameterSpec` semantics: algorithm, prehash, context.
- [ ] Target provider/HSM supports the chosen mode; verified with concrete integration tests.
- [ ] Context is a namespace/identifier accepted by the verifier, not an arbitrary value from an untrusted party.
- [ ] Other security-relevant data is placed in the signed message as needed; do not abuse context for long payloads.
- [ ] Do not truncate context or hash context without an explicit protocol specification.
- [ ] Public key is verified against a trusted root; valid signature alone does not grant authorization.
- [ ] Tests cover lengths 0, 1, 254, **255**, **256**, Unicode, malformed UTF-16, wrong-context, and wrong-mode cases.
- [ ] Do not respond to verify failures by randomly testing alternative contexts until one succeeds.

## 13. Self-Check Exercises (with Answers)

**Question 1.** Is the context limit in EdDSA `255` Java characters or 255 bytes?

**Answer:** **255 bytes**, specifically 255 octets of the `byte[]` context array. `String.length()` must not be used directly to evaluate that limit.

**Question 2.** How do `new EdDSAParameterSpec(false, new byte[255])` and `new EdDSAParameterSpec(false, new byte[256])` differ?

**Answer:** 255 is allowed; 256 throws `InvalidParameterException` right in the constructor.

**Question 3.** Why can 128 repetitions of `"é"` be rejected despite having only 128 UTF-16 code units?

**Answer:** Precomposed `é` encodes to 2 UTF-8 bytes; 128 repetitions yield **256 bytes**, exceeding 255.

**Question 4.** A context with 64 `🙂` emojis measures as how many code points, UTF-16 units, and UTF-8 bytes in Java?

**Answer:** **64 code points**, **128 UTF-16 code units**, and **256 UTF-8 bytes**. It exceeds the context limit.

**Question 5.** For Ed25519, is context `new byte[0]` always identical to absent context?

**Answer:** **No.** `new EdDSAParameterSpec(false)` is pure Ed25519, whereas `new EdDSAParameterSpec(false, new byte[0])` selects Ed25519ctx with a present context, albeit 0 bytes long. They are two modes with different domain separation.

**Question 6.** Why is `defaultVsEmptySameBytes=true` for Ed448 in the example?

**Answer:** Ed448 per RFC 8032 applies domain separation even when context is empty; the tested JDK provider uses an empty context as its default, making absent and empty equivalent in that case. This must not be generalized to pure Ed25519.

**Question 7.** Does a 255-byte context limit the message to at most 255 bytes?

**Answer:** **No.** The example successfully signs and verifies a **1024-byte** message together with a **255-byte** context.

**Question 8.** What happens if context is changed during verification while keeping the same signature, key, and message?

**Answer:** The signature will not match when context differs; the verifier must use the exact context and mode used by the signer.

**Question 9.** Does `prehash=true` bypass the 256-byte context error?

**Answer:** **No.** Prehash selects Ed25519ph/Ed448ph, while context remains limited to 255 octets.

**Question 10.** Can text contexts `"e\u0301"` and `"\u00E9"` be used interchangeably?

**Answer:** Not by default. They encode to 3 and 2 UTF-8 bytes respectively before normalization. Only when a protocol publishes a shared normalization/encoding rule and both sides follow it will they yield the same context bytes.

**Question 11.** If a context string is 300 bytes long and you truncate it to 255, why is that not a good solution?

**Answer:** Different inputs can collapse onto the same 255-byte prefix, making the context namespace ambiguous; it can also cut mid-multi-byte UTF-8 sequence. Reject it or redesign the context per protocol.

**Question 12.** Is a valid Ed25519ctx signature sufficient to prove the signer is `"billing-service"` and is authorized to access invoices?

**Answer:** **No.** Context is a domain separator; you still need to authenticate the public key's origin, map identity, and enforce appropriate authorization/freshness checks.

## 14. Brief Summary

- **Key limit to remember:** context is at most **255 bytes**, not 255 Java chars.
- **API:** `new EdDSAParameterSpec(prehash, contextBytes)` accepts 0–255 bytes, rejects 256 with `InvalidParameterException`; `null` is disallowed in the two-parameter constructor.
- **Absent differs from empty:** Especially on `Ed25519`, pure Ed25519 differs from Ed25519ctx with an empty context array.
- **Matching context required to verify:** Both sides must use the same algorithm, prehash mode, context **byte-for-byte**, and message.
- **Messages are not limited to 255:** That length applies strictly to the domain-separation context.
- **Unicode:** Count after UTF-8 encoding; when required by protocol, use a strict encoder and agreed normalization rules.
- **Application security:** Domain separation does not replace trust/public-key binding, authorization, replay protection, or protecting private keys.

## Official Documentation and Applicable Standards

- [Oracle Java SE 25 — `EdDSAParameterSpec` Javadoc (two constructors, 255 limit, null/empty)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html)
- [Oracle Java SE 25 — `Signature` Javadoc (`setParameter`, `update`, `sign`, `verify`)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html)
- [Oracle Java SE 25 — `InvalidParameterException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/InvalidParameterException.html)
- [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339)
- [RFC 8032 §5.1 — Ed25519/Ed25519ctx/Ed25519ph](https://www.rfc-editor.org/rfc/rfc8032#section-5.1)
- [RFC 8032 §5.2 — Ed448/Ed448ph](https://www.rfc-editor.org/rfc/rfc8032#section-5.2)
- [RFC 8032 §8 — Security considerations on context and variants](https://www.rfc-editor.org/rfc/rfc8032#section-8)