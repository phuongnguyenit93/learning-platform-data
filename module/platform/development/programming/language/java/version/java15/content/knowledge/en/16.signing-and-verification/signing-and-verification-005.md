# Ensuring the Same Byte Sequence When Signing and Verifying (Java 15+)

## Objectives

Understand and practice the core principle when using digital signatures in Java: **the signer and the verifier must feed the exact same byte sequence of the message into the signature algorithm**. Two strings that look identical on screen **do not necessarily encode to the same bytes**; JSON, Unicode, line endings, whitespace, charsets, or a transport step can silently alter the data and cause verification to fail.

This lesson uses **Ed25519** through the standard **java.security.Signature**, **KeyPairGenerator**, **StandardCharsets.UTF_8**, and **Normalizer** APIs. EdDSA support and the EdEC interfaces are official features since **Java 15** and remain usable in **Java 17 and later**; examples compile with **--release 17** and use no deprecated APIs.

You will learn how to:

1. Convert messages into **`byte[]`** using a deterministic rule and avoid altering the byte sequence between signing and verification.
2. Execute the proper three-step flows **initSign → update → sign** and **initVerify → update → verify**.
3. Distinguish the transmitted signature from the signed content, and distinguish **Base64 of the signature** from the message data.
4. Handle real-world causes of byte mismatches: **UTF-8, NFC/NFD, LF/CRLF, BOM, JSON serialization, whitespace, and data field changes**.
5. Perform byte-for-byte verification and design a consistent message representation contract across services.

## 1. Digital Signatures Bind to Bytes, Not Visual Display

In the digital signature model:

- **The signer** holds the private key, feeds the bytes of message **M** sequentially to Signature, and produces signature **S**.
- **The verifier** uses the corresponding public key, feeding the bytes of message **M'** and signature **S** to Signature.
- Given a valid signature and the right key, verification succeeds when the signed data and verified data **match identically per the agreed algorithm**.
- If **M' differs from M**, M's signature does not validate M', even when a user interface renders both messages almost identically.

The **same bytes** condition is necessary but not sufficient: you also need **the right public key, algorithm, parameters, and signature**, as well as authentication that the public key truly belongs to the trusted entity. A `verify = true` result only proves the signature–data–public-key relationship; it does not by itself prove identity if the public key has not been authenticated.

Ed25519 belongs to the **EdDSA** family for digital signatures, not data encryption and not X25519 key agreement. Data and signature are **two different artifacts**; do not mistakenly sign the Base64 of the signature instead of the message, or pass the signature bytes into **Signature.update** expecting verification to succeed.

## 2. Proper Java Signature Flow

### Signer Side

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signatureBytes = signer.sign();
~~~

This is an **illustrative snippet inside a Java method** that already has `privateKey` of type `PrivateKey`, `messageBytes` of type `byte[]`, and security exception handling. The actual message signed is the **entire `byte[]`** passed through `update`.

### Verifier Side

~~~java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
~~~

This is also an **illustrative snippet**, with `publicKey` of type `PublicKey` and matching `messageBytes`, `signatureBytes`.

**Explanation of the three phases:**

| Phase | Signer | Verifier |
| --- | --- | --- |
| Initialization | **initSign(privateKey)** | **initVerify(publicKey)** |
| Supplying message | One or more **update(byte[])** calls | Same byte sequence, same order via **update(...)** |
| Completion | **sign()** returns signature `byte[]` | **verify(signatureBytes)** returns `boolean` or throws exception on error |

**Do not share a single Signature object concurrently across multiple threads.** Each request or processing thread can create its own Signature, or explicitly manage lifecycle and state. Under the Java contract, **sign()** and **verify()** reset the message-processing state back to the corresponding initialized state upon completion; however, when handling independent transactions, creating/initializing explicitly helps prevent stale data mix-ups and wrong-key usage.

**Only call verify() after calling update with the exact message**; `verify()` does not extract `messageBytes` from the signature.

## 3. Identical Visible Text Does Not Guarantee Identical UTF-8 Bytes

Java **String** holds text as Unicode characters, whereas **Signature.update** accepts bytes. If signer and verifier convert a String to bytes in different ways, they may sign two different messages.

### 3.1. The Charset Must Be Explicitly Specified

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
~~~

This illustrative snippet sits inside a method with `String text`. **StandardCharsets.UTF_8** is the interoperable and explicit choice for modern text data. Although newer Java versions default to UTF-8 in many contexts, **do not rely on the default charset as part of a cross-system signature contract**; specify the charset on both the signing and verifying sides.

Do not equate **signing a String** with **signing the UTF-8 `byte[]`**. The signed format must be defined upfront: UTF-8 of which text, after which normalization steps, and which leading/trailing bytes count toward the message.

### 3.2. Unicode NFC/NFD and Canonical Equivalence

The character **é** can be represented as:

- One precomposed code point **U+00E9**.
- Two code points **U+0065** (e) and **U+0301** (combining acute accent).

Both can render almost identically while having **different UTF-8 bytes**. For example:

~~~java
String composed = "Caf\u00E9";
String decomposed = "Cafe\u0301";
boolean equal = java.util.Arrays.equals(
        composed.getBytes(StandardCharsets.UTF_8),
        decomposed.getBytes(StandardCharsets.UTF_8)); // false
~~~

This is an illustrative snippet; `\u00E9` and `\u0301` are Unicode escapes in Java source code. For both signing and verification sides to share a representation, **if the protocol specifies NFC**, normalize **before encoding**:

~~~java
String nfc = Normalizer.normalize(text, Normalizer.Form.NFC);
byte[] canonicalBytes = nfc.getBytes(StandardCharsets.UTF_8);
~~~

This requires importing **java.text.Normalizer** and having `String text` in the method. **Do not automatically normalize after signing** and expect the old signature to remain valid. If the signer did not normalize, the verifier must also use the **exact original bytes**; only apply NFC when **the entire protocol has agreed upon it**.

**NFC is not the same as case-folding, accent stripping, trimming, or whitespace replacement.** Stronger transformations alter data semantics; do not add them unless defined by the protocol.

## 4. Line Endings and Whitespace Are Data

The following strings have different bytes:

~~~text
A\nB    (LF: 0A)
A\r\nB  (CRLF: 0D 0A)
~~~

The above shows **byte-representation notation**, not two arbitrary lines of text. If you sign the bytes of **"A\nB"** and send them through a tool that converts them to CRLF, the verifier sees an **extra 0D byte**, so the signature no longer validates that message.

Very common cases:

- **LF vs CRLF vs CR** in text files across different operating systems.
- **Trailing newline at end of file** present vs. absent.
- **Space/U+0020**, **tab/U+0009**, trailing spaces, or trailing blank lines at EOF.
- **UTF-8 BOM (EF BB BF)** present vs. absent at the start of a file.
- **Unicode whitespace characters**: non-breaking space (U+00A0) differs from a regular space.
- **Adding prefixes, suffixes, headers, or delimiters** before/after the payload; even one extra byte creates a different message.

For **signed `byte[]`**, never call **trim()**, **strip()**, **stripIndent()**, convert newlines, replace tabs with spaces, or reformat before passing to verify. Only alter data **before signing** if it is a normalization rule agreed upon by both sides.

**The most reliable path** for files or binary data is to sign the **bytes of the exact data to be transmitted/stored**, without reading into a String and re-encoding:

~~~java
byte[] payload = Files.readAllBytes(path);
signer.update(payload);
~~~

This is an illustrative snippet with `signer` already initialized via `initSign`, `path` of type `Path`, and importing **java.nio.file.Files**; suitable for small or size-bounded files. For large files, see Section 8 on reading in chunks.

## 5. Structured Messages: JSON, CSV, XML, and HTTP

For JSON, two strings may represent the same object logically but **not the same bytes**:

~~~json
{"id":7,"status":"ok"}
~~~

and:

~~~json
{ "status": "ok", "id": 7 }
~~~

JSON allows insignificant whitespace between tokens and does not mandate preserving object member order. If a service **re-serializes** JSON with a different key order, changes spaces, alters number formatting, or escapes Unicode differently, the `byte[]` changes.

There are two valid strategies, and you must **choose one decisively**:

1. **Sign the raw payload bytes.** The recipient **verifies the exact raw bytes before parsing or re-serializing**. Do not let proxies, middleware, or libraries modify the payload between these steps.
2. **Sign a protocol-specified canonical representation.** Both sides use the **exact same canonicalization algorithm** (for example, **JSON Canonicalization Scheme – RFC 8785** if appropriate for the data and interoperability requirements), the same version, and the same Unicode/number/field rules; the recipient canonicalizes **according to that exact rule** before verifying.

**Do not hand-roll a JSON canonicalizer by sorting a few keys and stripping whitespace** and assume it handles all JSON. JSON has subtleties regarding floating-point numbers, escape characters, duplicate keys, negative zero, and Unicode parsing; a protocol must fully define and test this, including cross-implementation test vectors.

**CSV/XML** also require care with encoding, field order, quoting/escaping, namespaces, whitespace, and serializer formatting. When signing an HTTP-level artifact, know the exact **byte scope**: body, a subset of headers, URL, method, content-encoding, content-type, or a canonical request. Never assume a body signature authenticates headers/URLs if those parts were omitted from the signed data.

**Security note:** Verification must operate on the **exact representation that the system acts upon**. Checking a signature on a canonicalized copy while processing a copy interpreted differently by a parser can introduce severe discrepancies. Strictly bind the signed scope and reject ambiguous input.

## 6. Defining a Clear Signing Contract

A reliable data contract must answer:

| Question | Details to Agree Upon |
| --- | --- |
| Which algorithm? | E.g., **Ed25519**, never silently switching to Ed448 or X25519 |
| Which public key? | Key ID, trusted key store, rotation schedule, and how public keys are authenticated |
| What is the signed data? | Raw body bytes, content snapshot, or specified canonical representation |
| Charset? | E.g., **UTF-8** for text fields |
| Unicode normalization? | Raw text, NFC, or another rule; **never implicit** |
| Line endings / BOM? | LF/CRLF, BOM policy, trailing newline character in payload |
| Structure / serialization? | Field order, numbers, whitespace, escaping, canonicalization spec |
| Which metadata fields are authenticated? | Version, message type, ID, timestamp, nonce, audience… if required by business logic |
| How is the signature transmitted? | Binary `byte[]` or Base64/base64url per protocol, never an arbitrary String |
| Replay protection? | Timestamp, nonce, TTL/expiry, audience, and server-side state tracking if needed |

**Matching bytes alone are not enough to prevent replay.** A validly signed message can be replayed unless the system checks nonces, expiration, request IDs, usage context, and processing state. Those protective fields must **be included inside the signed data**, not placed only outside in a modifiable header.

Messages can be separated using a **length-prefix format** or an unambiguous delimited schema. For example, if signing two fields A and B by naive string concatenation, `("ab","c")` and `("a","bc")` both yield `"abc"`; hence an unambiguous representation structure is required before signing.

## 7. Complete Java 17+ Program

The program uses **KeyPairGenerator Ed25519** to create a random key pair; signs the UTF-8 bytes of text containing **é** and LF; and tests multiple verification paths:

- **Original** bytes.
- Same bytes split into **3-byte** chunks to call `Signature.update` multiple times.
- A visually similar string with a different Unicode representation (**NFD vs. NFC**).
- Normalized to **NFC** before encoding, reproducing the exact original bytes.
- Replacing **LF** with **CRLF**.
- Changing content from **status=ok** to **status=no**.
- Base64 encoding/decoding the **signature** without modifying signature bytes.

Save to **`SameBytesSignatureDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.Base64;

public class SameBytesSignatureDemo {
    private static byte[] sign(byte[] data, PrivateKey key) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(key);
        signer.update(data);
        return signer.sign();
    }

    private static boolean verify(byte[] data, byte[] signature, PublicKey key)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    private static boolean verifyInChunks(byte[] data, byte[] signature, PublicKey key)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        for (int offset = 0; offset < data.length; offset += 3) {
            int length = Math.min(3, data.length - offset);
            verifier.update(data, offset, length);
        }
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keys = generator.generateKeyPair();

        String source = "Caf\u00E9\nstatus=ok";
        String decomposed = "Cafe\u0301\nstatus=ok";
        byte[] original = source.getBytes(StandardCharsets.UTF_8);
        byte[] visuallySame = decomposed.getBytes(StandardCharsets.UTF_8);
        byte[] normalized = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC).getBytes(StandardCharsets.UTF_8);
        byte[] crlf = source.replace("\n", "\r\n")
                .getBytes(StandardCharsets.UTF_8);
        byte[] changed = "Caf\u00E9\nstatus=no".getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(original, keys.getPrivate());
        String transported = Base64.getEncoder().encodeToString(signature);
        byte[] decodedSignature = Base64.getDecoder().decode(transported);

        System.out.println("UTF-8 source bytes: " + original.length);
        System.out.println("Ed25519 signature bytes: " + signature.length);
        System.out.println("Base64 round-trip: "
                + Arrays.equals(signature, decodedSignature));
        System.out.println("Original verify: "
                + verify(original, decodedSignature, keys.getPublic()));
        System.out.println("Verify chunked (3 bytes): "
                + verifyInChunks(original, decodedSignature, keys.getPublic()));
        System.out.println("Unicode unnormalized equal bytes: "
                + Arrays.equals(original, visuallySame));
        System.out.println("Unicode unnormalized verify: "
                + verify(visuallySame, signature, keys.getPublic()));
        System.out.println("NFC equal bytes: "
                + Arrays.equals(original, normalized));
        System.out.println("NFC verify: "
                + verify(normalized, signature, keys.getPublic()));
        System.out.println("CRLF verify: "
                + verify(crlf, signature, keys.getPublic()));
        System.out.println("Changed text verify: "
                + verify(changed, signature, keys.getPublic()));
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 SameBytesSignatureDemo.java
java SameBytesSignatureDemo
~~~

**Exact stdout**, verified after compiling with **--release 17** and running on JDK 24:

~~~text
UTF-8 source bytes: 15
Ed25519 signature bytes: 64
Base64 round-trip: true
Original verify: true
Verify chunked (3 bytes): true
Unicode unnormalized equal bytes: false
Unicode unnormalized verify: false
NFC equal bytes: true
NFC verify: true
CRLF verify: false
Changed text verify: false
~~~

**Explanation of results:**

1. **15 bytes** is the length of `"Café\nstatus=ok"` when UTF-8 encoded (`é` encodes to multiple bytes). Do not count Java `char` length and guess the byte count.
2. **64 bytes** is the standard signature length of **Ed25519**. The exact signature bytes depend on the randomly generated key, but the length remains 64 bytes.
3. **Base64 round-trip: true:** signature bytes are unchanged through Base64 encoding/decoding. Encoding the signature for transport does not replace or normalize the signed message data.
4. **Original verify: true:** matching public key, signature, and original raw message bytes.
5. **Verify chunked: true:** successive `update` calls concatenate the **exact byte sequence**; chunk boundaries do not alter the message. Splitting chunks even in the middle of a multi-byte UTF-8 character remains valid because `Signature` processes **bytes**, not decoded characters.
6. **Unicode unnormalized: false:** the two Unicode forms look nearly identical but have different bytes. A signature over the composed form does not verify against the decomposed bytes.
7. **NFC verify: true:** after normalizing the decomposed string to NFC and encoding as UTF-8, the bytes match the signed data again. This is the **example's normalization policy**, not behavior performed automatically by `Signature`.
8. **CRLF verify: false:** merely replacing **\n** with **\r\n** alters the signed data.
9. **Changed text verify: false:** modifying a business value invalidates the signature.

**Safety note:** The example does not print the private key or actual Base64 signature. In real deployments, you must **authenticate the public key** before using it for verification, and manage private keys in an appropriate keystore/provider.

## 8. Signing Files and Large Data in Chunks

If the data is a binary file or you want to preserve exact raw bytes, there is no need to convert to a `String`. You can call **Signature.update(byte[], offset, length)** multiple times in exact order:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = input.read(buffer)) != -1) {
        if (n > 0) {
            signature.update(buffer, 0, n);
        }
    }
}
~~~

This is an **illustrative snippet** inside a method that has `signature` of type `Signature` (already initialized with `initSign` or `initVerify`) and `path` of type `Path`; it requires importing **java.io.InputStream** and **java.nio.file.Files**, as well as handling `IOException`/`SignatureException`.

Both sides must update with the **exact same content in the exact same byte order**. The 8192 chunk size is only how reads are buffered; chunks **have no cryptographic significance**. If the signer reads 8192 bytes at a time and the verifier reads 4096 bytes at a time, verification still succeeds as long as the concatenated byte sequence is identical.

**Memory warning:** Chunked reading avoids allocating one giant `byte[]` on the application side, but **does not guarantee the EdDSA provider avoids buffering the entire message internally** while computing the signature. Do not infer an 8192-byte memory footprint solely from calling `Signature.update` in chunks.

**File modification warning:** If the file is edited during signing, or transmitted and edited before verification, the two sides may read two different snapshots. For critical data, sign **an immutable snapshot** or enforce appropriate versioning/file locking.

### Do Not Arbitrarily Pre-Hash Messages Before Using Ed25519

~~~java
// Do not replace messageBytes with SHA-256(messageBytes)
// if the protocol specifies an Ed25519 signature over messageBytes itself.
signer.update(messageBytes);
~~~

This is illustrative. Ed25519 performs hashing according to the **specified EdDSA algorithm**; having the application replace the input with a SHA-256 hash before calling `update` **changes the signed message** and is incompatible with an Ed25519 signature over the raw bytes. Prehash variants (if used by a protocol) are **distinctly defined algorithms/parameters**, not arbitrary manual hashing labeled `"Ed25519"`.

## 9. Diagnosing Why Verification Failed

When **Signature.verify(signatureBytes)** returns `false`, do not immediately guess that the private key or algorithm is broken. Check systematically:

1. **Right public key?** The public key must belong to the signer's key pair and be trusted; check key ID, curve/algorithm, certificate, or distribution source.
2. **Right signature bytes?** If transported via Base64, decode once cleanly, rather than converting Base64 text to bytes by merely calling `String.getBytes()`.
3. **Right message bytes?** Check byte lengths on both sides and the first differing byte. Only do this with test data or permitted logs.
4. **Was the data parsed and re-serialized?** Compare the raw payload before and after middleware, HTTP frameworks, or JSON serializers.
5. **Do encoding and normalization match?** UTF-8, NFC/NFD, escaping, BOM, LF/CRLF, trailing newline at EOF.
6. **Were any update chunks missing or duplicated?** Check offsets, lengths, order, handling when `read(...)` returns 0, and whether `Signature` state was improperly shared.
7. **Do algorithm/parameters match?** Ed25519 differs from Ed448 or Ed25519 with prehashed data; verify configured modes if specified by the protocol.
8. **Does the signature cover the exact scope needing authentication?** A body-only signature does not protect headers/URLs omitted from the signed bytes.
9. **Is the signature input properly formatted?** `Signature.verify` can **throw `SignatureException`** for wrong signature types or invalid encodings; do not assume every failure returns `false`.

### Safe Byte Debugging

In a test environment, you can use:

~~~java
System.out.println(Arrays.equals(sentBytes, receivedBytes));
System.out.println(sentBytes.length + " / " + receivedBytes.length);
~~~

This is an illustrative snippet with two `byte[]` values permitted for testing. To compare payload fingerprints/digests across two systems, agree on a hash algorithm such as SHA-256 **strictly for diagnostics**, without confusing that digest with **the data Ed25519 signs**. Never log verbatim sensitive data, private keys, tokens, confidential documents, or digests that could be abused to guess low-entropy inputs.

Best practice is maintaining **fixed test vectors**: a concrete `byte[]` in hex/Base64, expected signature for a test key, and negative cases such as flipping one byte, altering line endings, or changing Unicode representation. Test vectors catch cross-language interoperability bugs between Java and other languages before production.

## 10. Common Mistakes to Avoid

1. **Calling `getBytes()` without specifying a charset.** Always standardize on **UTF-8** or the protocol-specified encoding.
2. **Signing a String and verifying a normalized/trimmed String.** Normalization changes bytes; the rule must apply identically **before signing and before verifying**.
3. **Comparing displayed text instead of bytes.** Strings with combining vs. precomposed Unicode characters can look identical yet have different signed bytes.
4. **Reading and rewriting text files turning LF into CRLF.** For raw signed payloads, never alter line endings outside the contract.
5. **Confusing Base64 signature with Base64 payload.** `Signature.verify` needs the decoded signature bytes and the exact `messageBytes` used by the signer.
6. **Letting a JSON serializer change key order, whitespace, escaping, or numbers.** Use intact raw bytes or a standardized canonicalization.
7. **Signing individual fields by concatenating strings without safe delimiters.** Different field pairs can collide into the same concatenated bytes; use unambiguous framing/schemas.
8. **Calling `update` too many/too few times or out of order.** `Signature` signs/verifies the **concatenation of all updated bytes**.
9. **Signing the hash of data while the recipient verifies raw data.** Those are two different messages, even under the same `Signature` algorithm name.
10. **Thinking `verify=true` authenticates the sender without verifying the public key.** Trust binding between key and subject is required.
11. **Omitting timestamp, nonce, or scope from the signed data.** Enables replay or cross-context signature reuse.
12. **Using one `Signature` object concurrently from multiple threads.** Mixes update state or changes keys; scope state per task.
13. **Reading files through a `Reader` and re-encoding when raw bytes must be signed.** Decoding and re-encoding can alter BOMs, malformed bytes, or newlines.
14. **Assuming `false` always signals signature mismatch and ignoring `SignatureException`.** Malformed signatures or invalid API state can throw exceptions.
15. **Believing chunked `update` guarantees constant memory for EdDSA.** Cryptographic implementations may buffer data internally; measure and test for very large files.

## 11. Self-Check

**Question 1:** Two strings both render as `"Café"`, but one uses `U+00E9` and the other uses `U+0065 U+0301`. Can an Ed25519 signature over the UTF-8 bytes of the first string verify directly against the bytes of the second string?  
**Answer:** No. Their UTF-8 bytes differ; both must share the same original representation or an agreed normalization rule such as NFC **before** signing/verifying.

**Question 2:** Is it valid to sign with a single `update(byte[])` call and verify with multiple `update(byte[], off, len)` calls?  
**Answer:** Yes, provided the concatenated byte sequence has the **exact same content and exact same order**.

**Question 3:** If a message is converted from LF to CRLF without re-signing, will verification succeed?  
**Answer:** No, because an extra CR byte was added, changing the signed message.

**Question 4:** Passing `SHA-256(message)` into `Signature.update("Ed25519")` instead of `message`—does that produce the same Ed25519 signature over `message`?  
**Answer:** No; that signs a different message. Do not alter the protocol by ad-hoc pre-hashing.

**Question 5:** Does `Base64.encode(signatureBytes)` followed by `Base64.decode` invalidate the signature?  
**Answer:** No, provided decoding restores the exact `signatureBytes` and the message data, key, and algorithm remain correct.

**Question 6:** Same data, yet `verify=false`; what should be checked first?  
**Answer:** Confirm the right public key/signature/algorithm, compare the **actual bytes** on both sides (e.g., against a test fixture), and then inspect charset, Unicode, line endings, and serializer behavior.

**Question 7:** Does signing the raw JSON body automatically protect the HTTP method and URL?  
**Answer:** No. Only fields/bytes actually included in the signed message are protected by the signature.

## 12. Key Takeaways

**Digital signatures validate a byte sequence, not visually similar text.** With Java Ed25519, feed the **exact same `byte[]`** in the exact same order into **Signature.update(...)**, use the exact public key and algorithm, and call `verify(signatureBytes)`. Define explicit rules for UTF-8, Unicode normalization, line endings, and canonicalization **before** signing. When transmitting data, keep raw bytes immutable or canonicalize using a standard implemented and tested on both sides.

**If the data differs by even one byte, treat it as a different message.**

## Official References

- Oracle, **Signature API – initSign, initVerify, update, sign, and verify**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html
- Oracle, **Java Cryptography Architecture (JCA) Reference Guide**, Java SE 17: https://docs.oracle.com/en/java/javase/17/security/java-cryptography-architecture-jca-reference-guide.html
- Oracle, **Normalizer**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html
- Oracle, **StandardCharsets.UTF_8**, Java SE 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html
- IETF, **RFC 8032 – Edwards-Curve Digital Signature Algorithm (EdDSA)**: https://www.rfc-editor.org/rfc/rfc8032
- IETF, **RFC 8785 – JSON Canonicalization Scheme (JCS)**: https://www.rfc-editor.org/rfc/rfc8785
