# Signature byte[] and Base64 Encoding for Transport in Java 15+

## 1. The Problem to Solve

When signing a message with the `java.security.Signature` API, the result of `sign()` is a **byte array `byte[]`**, not a text string. Digital signatures are binary data and may contain `0x00` bytes or bytes that do not form a valid UTF-8 string. To send a signature over JSON, an HTTP header, a URL, a message queue, or a text database column, we typically **Base64-encode** it to convert bytes into ASCII characters safe for transport.

The full workflow has two sides:

~~~text
Signer:
  original data --(fixed byte convention, e.g., UTF-8)--> message byte[]
  private key + message byte[] --(Signature.sign)--> signature byte[]
  message byte[] / signature byte[] --(Base64)--> string for transport

Verifier:
  received string --(Base64 decoder)--> message byte[], signature byte[]
  trusted public key + exact message byte[] + signature byte[]
      --(Signature.verify)--> valid / invalid
~~~

**Three critical boundaries:**

1. **Base64 only encodes; it neither signs nor encrypts for confidentiality.** Anyone can Base64-decode; changing representation creates no security.
2. **A signature authenticates the signed bytes**; it does not automatically understand JSON content, Vietnamese diacritics, or Java object structures. A single byte difference can cause verification to fail.
3. **`Signature.verify` is trustworthy only when the public key comes from an authenticated source.** If an attacker can replace the message, signature, and public key and the recipient accepts all of them, verification can still return `true` for a forged message.

In Java 15, **EdDSA/Ed25519** became officially supported (JEP 339). This hands-on lesson uses `Ed25519` with `KeyPairGenerator` and `Signature` APIs still supported on modern JDKs. Sample code is Java 17+ compatible.

## 2. Distinguishing Data to Sign from Strings to Transmit

### 2.1. Always Specify Message `byte[]` Explicitly

If business data is a `String`, pick an explicit encoding—typically UTF-8:

~~~java
String message = "Chào Việt Nam, đơn 42";
byte[] data = message.getBytes(StandardCharsets.UTF_8);
~~~

The verification side must receive or reconstruct the **exact `data` byte array** used by the signer. Calling `getBytes()` without a charset can depend on environment configuration in some contexts and makes the data contract ambiguous; write `StandardCharsets.UTF_8` to state intent explicitly.

For example, two strings that look identical—one using precomposed Vietnamese characters (NFC) and the other using combining diacritics (NFD)—can yield **different UTF-8 bytes**. Likewise, `"\n"` differs from `"\r\n"`, JSON with whitespace differs from JSON without whitespace, and different JSON property ordering can produce different bytes. Digital signatures **do not normalize** these differences automatically.

When receiving signed messages over a network, the safest approach is to **decode the exact payload bytes and verify before re-parsing/reformatting**. If the protocol requires *canonicalization*, both sides must use the **same well-defined rule**, rather than parsing and re-serializing differently per library.

### 2.2. A Signature Is `byte[]`, Not `String`

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(data);
byte[] signatureBytes = signer.sign();
~~~

This is an **illustrative snippet** assuming `privateKey` and `data` exist. The result `signatureBytes` is binary per the `Ed25519` algorithm, with a standard signature length of **64 bytes**. Do not write:

~~~java
// WRONG: a signature byte array is not guaranteed to be valid UTF-8 text.
String broken = new String(signatureBytes, StandardCharsets.UTF_8);
byte[] restored = broken.getBytes(StandardCharsets.UTF_8);
~~~

Converting arbitrary binary data to a `String` via UTF-8 can produce replacement characters for invalid byte sequences; converting back does not guarantee `Arrays.equals(signatureBytes, restored)`. Use a **Base64 encoder** to convert bytes into text in an exact reversible manner.

### 2.3. Encoding a Signature with Base64

~~~java
String encodedSignature = Base64.getEncoder().encodeToString(signatureBytes);
byte[] decodedSignature = Base64.getDecoder().decode(encodedSignature);
~~~

Here `decodedSignature` matches `signatureBytes` byte-for-byte. Encoding and decoding must **match the same Base64 variant**. Do not trim, replace, or alter characters in a Base64 string without a protocol specification.

## 3. How Standard Base64, Base64URL, and MIME Differ

`java.util.Base64` provides three official encoder/decoder pairs:

| Variant | Encoder / Decoder | Characteristics | When to Use |
| --- | --- | --- | --- |
| **Basic** per RFC 4648 | `Base64.getEncoder()` / `Base64.getDecoder()` | Alphabet includes letters, digits, `+`, and `/`; usually has trailing `=` padding; no automatic line breaks. | JSON, text files, or protocols accepting these characters. |
| **URL-safe (Base64URL)** | `Base64.getUrlEncoder()` / `Base64.getUrlDecoder()` | Replaces `+` with `-`, `/` with `_`; padding can be omitted via `withoutPadding()`. | URL paths, query tokens, or protocols specifying Base64URL. |
| **MIME** | `Base64.getMimeEncoder()` / `Base64.getMimeDecoder()` | Has line-wrapping rules and decoder ignores some non-alphabet characters. | MIME/email content when required by protocol. |

Unpadded Base64URL example:

~~~java
Base64.Encoder encoder = Base64.getUrlEncoder().withoutPadding();
Base64.Decoder decoder = Base64.getUrlDecoder();

String wireSignature = encoder.encodeToString(signatureBytes);
byte[] receivedSignature = decoder.decode(wireSignature);
~~~

`withoutPadding()` only changes **how the Base64 text is written**; it does not modify source bytes or increase security. `getUrlDecoder()` can decode Base64URL input without trailing `=` per Javadoc rules; if a protocol requires a consistent text representation, both sides should explicitly agree on **with/without padding**.

**Do not use the wrong decoder:** Basic and URL-safe have different alphabets. A string containing no `+`, `/`, `-`, or `_` might happen to decode under both, but that **does not mean the two formats are equivalent**. For network input, use the exact decoder permitted by the protocol; do not automatically try every variant to "guess."

`Base64.Decoder.decode(...)` throws `IllegalArgumentException` on data violating the valid alphabet/syntax. The MIME decoder ignores non-alphabet characters, so **do not choose the MIME decoder as a strict validator** for a field where the protocol requires Base64URL.

## 4. Signing and Verifying `byte[]` with `java.security.Signature`

The `Signature` API has clear steps across both roles:

| Signer | Verifier |
| --- | --- |
| `Signature.getInstance("Ed25519")` | `Signature.getInstance("Ed25519")` |
| `initSign(privateKey)` | `initVerify(trustedPublicKey)` |
| `update(originalBytes)` | `update(receivedOriginalBytes)` |
| `byte[] sig = sign()` | `boolean valid = verify(receivedSigBytes)` |

`sign()` returns **signature bytes**; `verify(byte[])` accepts Base64-decoded **signature bytes**. It does not accept a Base64 string directly and **does not automatically perform Base64 decoding**. On the receiver, text must be converted back to `byte[]` first.

### Failed Verification Does Not Necessarily Only Return `false`

The `Signature.verify(byte[])` Javadoc specifies:

- Returns **`true`** if the signature matches the **exact message, algorithm, and public key**.
- Returns **`false`** if the signature was processed validly in terms of format but did not verify.
- May throw **`SignatureException`** if the signature has an invalid encoding, wrong type, or the provider cannot process the input.

With `Ed25519`, flipping random bytes in the elliptic-curve point representation of a signature can trigger `SignatureException` (for example, an undecodable point) **rather than only returning `false`**. Therefore, systems must treat **both outcomes as rejection**, while still recording the error type for diagnostics.

In the standalone example below, the `verify` helper catches `SignatureException` only during signature verification and returns `false` for malformed signatures. It does **not** catch general `Exception` and treat the cryptographic subsystem as healthy: algorithm initialization errors, invalid keys, or provider failures must be reported per system policy.

## 5. Complete Example: Sign, Base64URL, Transmit, Decode, and Verify

Save the file **`SignatureBase64Demo.java`** in UTF-8. This is a standalone Java SE program requiring no third-party libraries. The program generates a key pair **for demonstration only** and does not print the private key or random signature to stdout, since they vary across runs.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.util.Arrays;
import java.util.Base64;

public class SignatureBase64Demo {
    private static boolean verify(byte[] message, byte[] signature, PublicKey key)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(message);
        try {
            return verifier.verify(signature);
        } catch (SignatureException malformedSignature) {
            return false;
        }
    }

    private static void check(String label, boolean condition) {
        if (!condition) {
            throw new AssertionError(label);
        }
        System.out.println(label + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        String message = "Chao Viet Nam: đơn 42, Nguyễn";
        byte[] data = message.getBytes(StandardCharsets.UTF_8);

        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(data);
        byte[] signature = signer.sign();

        Base64.Encoder wireEncoder = Base64.getUrlEncoder().withoutPadding();
        Base64.Decoder wireDecoder = Base64.getUrlDecoder();

        String dataOnWire = wireEncoder.encodeToString(data);
        String signatureOnWire = wireEncoder.encodeToString(signature);
        byte[] receivedData = wireDecoder.decode(dataOnWire);
        byte[] receivedSignature = wireDecoder.decode(signatureOnWire);

        check("utf8RoundTrip",
                message.equals(new String(receivedData, StandardCharsets.UTF_8)));
        check("bytesRoundTrip", Arrays.equals(data, receivedData));
        check("signatureRoundTrip", Arrays.equals(signature, receivedSignature));
        check("signatureLength64", signature.length == 64);
        check("verifyOriginal", verify(receivedData, receivedSignature, pair.getPublic()));

        byte[] changedData = "Chao Viet Nam: đơn 43, Nguyễn".getBytes(StandardCharsets.UTF_8);
        check("rejectChangedMessage",
                !verify(changedData, receivedSignature, pair.getPublic()));

        byte[] changedSignature = receivedSignature.clone();
        changedSignature[0] ^= 1;
        check("rejectChangedSignature",
                !verify(receivedData, changedSignature, pair.getPublic()));

        PublicKey unrelatedKey = generator.generateKeyPair().getPublic();
        check("rejectWrongKey", !verify(receivedData, receivedSignature, unrelatedKey));

        String basicText = Base64.getEncoder().encodeToString(signature);
        byte[] basicDecoded = Base64.getDecoder().decode(basicText);
        check("basicBase64", Arrays.equals(signature, basicDecoded));

        try {
            wireDecoder.decode("bad*base64");
            throw new AssertionError("invalidBase64 accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidBase64=REJECTED");
        }

        System.out.println("ALL_CHECKS_PASS");
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 -encoding UTF-8 SignatureBase64Demo.java
java SignatureBase64Demo
~~~

**Exact stdout** (compiled with `--release 17` and verified on JDK 24):

~~~text
utf8RoundTrip=PASS
bytesRoundTrip=PASS
signatureRoundTrip=PASS
signatureLength64=PASS
verifyOriginal=PASS
rejectChangedMessage=PASS
rejectChangedSignature=PASS
rejectWrongKey=PASS
basicBase64=PASS
invalidBase64=REJECTED
ALL_CHECKS_PASS
~~~

What the checks verify:

1. `utf8RoundTrip` verifies Vietnamese diacritics are properly recovered when encoding/decoding the payload with UTF-8.
2. `bytesRoundTrip` verifies all **message `byte[]`** bytes survived Base64URL without losing a byte.
3. `signatureRoundTrip` verifies the decoded **signature `byte[]`** matches the original signature byte-for-byte.
4. `signatureLength64` confirms the Ed25519 signature size in the example is **64 bytes**.
5. `verifyOriginal` passes only when signing the exact message and using the matching public key from the same key pair.
6. `rejectChangedMessage` changes `42` to `43` while keeping the signature; verification must reject it.
7. `rejectChangedSignature` flips one bit of the signature; the verification helper rejects whether `verify` returns `false` **or** throws `SignatureException` for invalid signature structure.
8. `rejectWrongKey` proves a public key not belonging to the signer cannot verify the signature.
9. `basicBase64` verifies the standard Base64 variant also restores exact bytes when using the matching encoder/decoder pair.
10. `invalidBase64` proves the decoder rejects a string containing `*`, which is invalid in the Base64URL alphabet.

The `check` helper throws `AssertionError` if a condition fails, so the program does not merely print a series of booleans and ignore failures. It also does not depend on the `-ea` flag like the `assert` keyword.

**Never send private keys over the network.** In real applications, the signer keeps its private key inside key management infrastructure (such as `KeyStore` or a suitable key management service), and the verifier obtains authenticated public keys via a trusted key distribution mechanism.

## 6. Designing Payloads Sent Over JSON/HTTP

A transport protocol may use an illustrative JSON structure like:

~~~json
{
  "algorithm": "Ed25519",
  "keyId": "signing-key-2026",
  "payloadBase64Url": "<Base64URL string of message byte[]>",
  "signatureBase64Url": "<Base64URL string of signature byte[]>"
}
~~~

This is an **envelope model**, not ready-to-verify valid JSON values. Placeholders in `<...>` mark positions filled with real data per the protocol. On the receiver:

1. Bound request/payload sizes before decoding; never allocate unbounded memory for untrusted Base64 strings.
2. Read the exact `payloadBase64Url` and `signatureBase64Url` fields per the agreed format.
3. Validate the algorithm against a **verifier-side configured allowlist**; never pick a weak or unwanted algorithm just because the input suggests it.
4. Use `Base64.getUrlDecoder()` on each field to recover **`byte[]`**.
5. Map `keyId` to a **pre-trusted public key**. `keyId` is only a hint identifier for selecting a key; it does not by itself prove that key is trustworthy.
6. Use `Signature.getInstance("Ed25519")`, `initVerify(trustedPublicKey)`, `update(payloadBytes)`, and `verify(signatureBytes)`.
7. **Only after verification succeeds** process the payload per application trust policy. If the message requires replay protection, also validate nonce, timestamp, expiry, or message ID per the protocol.

**Clearly define what is signed.** In `SignatureBase64Demo`, the signature covers only `data` (the message `byte[]`), not automatically the `keyId` field or external metadata. If the protocol must authenticate `timestamp`, `keyId`, target recipient, protocol version, or other fields, include them in the **signed data** using an explicit framing/canonicalization scheme, rather than assuming placing them next to the signature in JSON protects them.

In structured protocols, use a deterministic byte format for signing (for example, a **canonical byte representation** specified by protocol documentation). Do not sign one representation and try to verify JSON re-serialized with different field order, whitespace, or Unicode rules.

## 7. Common Errors and Diagnostics

| Symptom | Typical Cause | How to Handle |
| --- | --- | --- |
| `Signature.verify` returns `false` even though "content looks identical" | Payload bytes differ due to UTF-8/encoding, NFC/NFD, newlines, whitespace, JSON ordering, or bytes altered after re-processing | Check hex/byte length or hash of actual `byte[]` on both sides; define canonical representation. |
| Transmitted signature no longer matches original `byte[]` | Used `new String(signatureBytes, UTF_8)` then `getBytes(UTF_8)` | Encode with Base64 and decode with the matching variant. |
| Base64 decoder throws `IllegalArgumentException` | String violates valid alphabet, padding, or structure | Use `getDecoder` or `getUrlDecoder` per protocol, validate input, and do not strip characters manually. |
| Signature verification throws `SignatureException` | Signature has wrong encoding/type or provider cannot process it; Ed25519 may hit invalid point encoding | Reject signature; distinguish from `false` (validly formatted signature that failed to match). |
| Verification fails with a different public key | Mismatched signing/verification key pair, or rotated key / wrong `keyId` | Distribute authenticated public keys and manage versions/rotation. |
| Signer uses Ed25519, receiver picks another algorithm | Algorithm/key type mismatch | Agree on algorithm and matching keys; enforce allowlist rather than guessing from untrusted input. |
| Base64 works but Vietnamese diacritics are lost | Payload bytes were transcoded incorrectly before/after Base64 | Specify `StandardCharsets.UTF_8`, test round-trip, and preserve raw `byte[]` during verification. |
| Valid signed data is replayed | Signature authenticates bytes, not request freshness | Include nonce, timestamp, expiry, ID and enforce replay checks per business logic. |
| Assuming Base64 makes data unreadable | Base64 is just a text representation | Use HTTPS/TLS or appropriate encryption when content confidentiality is needed. |

### Distinguishing Encoding, Hashing, MAC, and Digital Signatures

- **Base64:** represents `byte[]` as characters; has no key and proves no integrity.
- **Hash:** produces a data fingerprint; a public hash by itself **does not authenticate who sent it**.
- **HMAC/MAC:** authenticates using a shared secret key; suitable when two parties share a key and use `javax.crypto.Mac` per protocol.
- **Digital signature:** signer uses a **private key**, verifier uses a trusted **public key**. In Java, use `java.security.Signature`.

Never use `Base64` in place of a digital signature; nor compare two Base64 strings of different variants directly to decide whether signatures match when what must be compared are the binary bytes.

## 8. Regression Testing Checklist Before Integration

1. **Round-trip:** Base64 encode/decode for payload and signature must reconstruct the exact source `byte[]`; check with `Arrays.equals`.
2. **UTF-8:** content with Vietnamese diacritics/emoji must return to the same text when the intent is `String` ⇄ UTF-8 conversion.
3. **Right key:** valid signature verified with the paired public key must succeed.
4. **Wrong message:** changing a single payload byte while keeping the signature must be rejected.
5. **Wrong signature:** modifying signature bytes must be rejected; tests should accept either `false` or `SignatureException` for invalid signatures.
6. **Wrong public key:** signature must not verify with an unrelated key.
7. **Invalid Base64:** strings with illegal characters must be rejected before reaching verification.
8. **Different encoders:** verify Basic vs. URL-safe per protocol; do not rely on both variants accidentally decoding a specific sample string.
9. **Never log secret material:** never print private keys; limit logging of sensitive data/signatures per security policy.
10. **Protocol bounds:** validate algorithm, key, payload size, version, expiration, and replay protection as needed.

## 9. Official, Currently Applicable References

- [Java SE 26 — java.security.Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): `initSign`, `update`, `sign` returning `byte[]`, `initVerify`, `verify`, and `SignatureException`.
- [Java SE 26 — java.util.Base64](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html): Basic, URL-safe, and MIME encoders/decoders.
- [Java SE 26 — Base64.Encoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Encoder.html): `encodeToString` and `withoutPadding`.
- [Java SE 26 — Base64.Decoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.Decoder.html): `decode`, padding, and `IllegalArgumentException`.
- [Java SE 26 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): `Ed25519` algorithm name for `KeyPairGenerator` and `Signature`.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): official EdDSA/Ed25519 support since Java 15.
- [RFC 4648 — Base64 and Base64URL](https://www.rfc-editor.org/rfc/rfc4648): Base64 alphabets and encoding rules.

**Conclusion:** sign the **exact byte array** with the private key, convert the **signature `byte[]`** to text using the **right Base64 variant**, and decode it back to the **intact `byte[]`** before calling `Signature.verify` with a **trusted public key**. Base64 is the representation layer for transport, whereas the digital signature is the mechanism authenticating the content.
