# Verifying Cross-Library and Cross-System Interoperability When Integrating Java 15+ Signatures

## 1. Goal: Same Data, Same Key, Same Algorithm Must Interoperate

A Java service may **sign data**, and then a Node.js, Python, Go, OpenSSL, or partner library **verifies the signature**. The reverse must also work when required by the protocol: signatures generated externally must be verified by Java.

Testing only `Signature.sign()` and `Signature.verify()` within the same Java program **is not enough to prove cross-platform interoperability**: both sides could share the same encoding bug and still pass self-tests. A solid interoperability test suite requires **independent test vectors**, standard key formats, and cross-checks against **at least one independent implementation**.

This lesson belongs to the **Signature Integration** group for Java 15. Starting in **Java 15**, JEP 339 brought **EdDSA/Ed25519** into Java SE as an official API; `java.security.Signature`, `KeyFactory`, `PKCS8EncodedKeySpec`, `X509EncodedKeySpec`, and `java.util.Base64` remain valid in modern Java. We use **Ed25519** as the test example; the Java code runs on **JDK 17+**, and the external system example uses current **Node.js `node:crypto`**.

**Success criteria:**

1. Java imports public/private keys cleanly in standard formats.
2. Java verifies an **RFC 8032** signature not created by Java itself.
3. Java signs the same data and produces **the exact signature `byte[]`** from the test vector (standard Ed25519 is deterministic for a given key and message).
4. Node.js independently verifies the signature and re-signs to produce those exact same bytes.
5. Any byte modification to the message or signature is **rejected**; Base64 encoding changes only the textual representation, never the underlying bytes.

Do not treat matching algorithm names or "both sides printing `true`" as sufficient proof. You must verify that **bytes, key formats, algorithm/variant, and trust model** all align.

## 2. Interoperability Contract to Agree Upon Upfront

| Component | Convention in this lesson | Common mismatch |
| --- | --- | --- |
| **Signature algorithm** | Pure `Ed25519` per RFC 8032 | One side uses Ed25519ph/Ed448 or pre-hashes data while the other uses pure Ed25519 directly. |
| **Message** | Exact **`byte[]`** sequence; test vector uses a single byte `0x72` | One side signs the two-character string `"72"` (UTF-8: `0x37 0x32`) instead of byte `0x72`. |
| **Public key** | ASN.1 DER-encoded `SubjectPublicKeyInfo` (SPKI); Java `X509EncodedKeySpec`, Node `type: 'spki'` | Confusing 32 raw public-key bytes with an SPKI DER wrapper. |
| **Private key** | Ed25519 `PKCS#8` DER; Java `PKCS8EncodedKeySpec`, Node `type: 'pkcs8'` | Confusing the 32-byte Ed25519 seed with a full PKCS#8 structure; passing raw seed directly to KeyFactory. |
| **Signature** | Ed25519 `byte[64]` per RFC 8032 | Confusing with ECDSA's ASN.1 DER signature or converting signature bytes to a UTF-8 string. |
| **Transport encoding** | Base64 Basic or Base64URL with **matched encoder/decoder pairs** | Using a Base64 Basic decoder on `-`/`_` Base64URL payloads, or altering padding inconsistently. |
| **Public key trust provenance** | Trust store/certificate/pinning or authenticated source | Accepting an arbitrary public key bundled with a signature and assuming it proves identity. |

**Never assume "Ed25519 integration" implies identical key formats.** Libraries may expect **raw seed**, **raw public key**, **PKCS#8 DER**, **SPKI DER**, **PEM**, or JWK/COSE structures. Always check library documentation and verify against **actual test vectors**.

## 3. Rules About `byte[]`: Visually Identical Text Can Have Different Bytes

Java signs and verifies over **bytes**:

~~~java
byte[] payload = "Đơn hàng 42".getBytes(StandardCharsets.UTF_8);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(payload);
byte[] signatureBytes = signer.sign();
~~~

This is an **illustrative snippet**, assuming `privateKey` is already initialized. The partner must use the **exact same `payload`** when verifying.

Common interoperability bugs include:

- **Hex vs. text:** a hex string like `"72"` has two ASCII characters; decoding it with `HexFormat.parseHex("72")` yields **one byte**. The two messages are completely different.
- **UTF-8:** Java `String` is UTF-16 indexed, whereas network payloads are commonly UTF-8. Specify `StandardCharsets.UTF_8` or pass raw `byte[]` unchanged.
- **Vietnamese diacritics:** `"ắ"` in NFC form can differ in bytes from NFD (`a` + combining breve + combining acute). Java's `String.equals` does not normalize automatically; partner libraries are under no obligation to normalize either.
- **JSON:** whitespace, property order, Unicode escapes, and number formatting can alter bytes. If two systems sign JSON structures, **define canonicalization** or pass the original payload without re-serializing.
- **Line endings:** `LF` and `CRLF` produce different bytes. Adding a trailing newline on one side only breaks verification.
- **Pre-hashing:** pure `Ed25519` signs **message bytes** directly inside the Ed25519 scheme. Never manually compute `SHA-256(message)` and call `Ed25519.sign` if the protocol expects message signing; `Ed25519ph` is a **distinct variant** with its own rules, not Ed25519 + optional hash.

The goal of interoperability testing is **byte-level comparison**, not comparing Java objects or visually rendered strings.

## 4. RFC 8032: Independent Test Vectors to Avoid "Self-Testing"

RFC 8032 publishes standard Ed25519 test vectors. Using the **second test vector**, which has a one-byte message:

| Field | Hex data |
| --- | --- |
| Ed25519 private seed (32 bytes) | `4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb` |
| Raw public key (32 bytes) | `3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c` |
| Message (1 byte) | `72` |
| Ed25519 signature (64 bytes) | `92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00` |

This is a **public test key**; **never use this seed to sign production data**, since the private seed is published in the RFC. Do not confuse the 32-byte seed with the `PrivateKey`/`PKCS8EncodedKeySpec` expected by Java.

### 4.1. SPKI DER and PKCS#8 DER

Java's `KeyFactory.getInstance("Ed25519")` accepts:

- `X509EncodedKeySpec`: public key containing **SPKI DER**. For this Ed25519 test vector, the minimal DER form has the hex prefix `302a300506032b6570032100`, followed by the **32 raw public-key bytes**.
- `PKCS8EncodedKeySpec`: private key containing **PKCS#8 DER**. For this minimal Ed25519 fixture, the hex prefix is `302e020100300506032b657004220420`, followed by the **32 seed bytes**.

These prefixes represent specific ASN.1 DER structures defined by RFC 8410; they are **not a generic formula to prepend arbitrarily to any key or parameter set**. In real applications, **import/export through KeyFactory/KeyStore/standard library tools** rather than manually slicing ASN.1 bytes unless required for specific test fixtures.

SPKI is a **public key container**, not a complete X.509 certificate. A `BEGIN PUBLIC KEY` PEM block contains this same **SPKI DER Base64-encoded between header/footer lines**; it is the exact same key material in a different wrapper.

### 4.2. Why standard fixtures beat self-generated tests

When a Java program generates a key, signs, and verifies its own output, both steps can agree within the same provider without proving it can parse standard external key encodings. RFC test vectors independently verify:

1. **Key import** from known DER bytes.
2. **Verification** of an RFC-published signature.
3. **Signing** and comparing **byte-for-byte** against the reference signature.
4. Supplying the **exact same bytes** to another library and repeating.

**Pure Ed25519 produces deterministic signatures** for a given private key and message, making byte-for-byte vector comparison valid. Do not generalize this property to all signature algorithms (such as schemes using randomness or non-deterministic encodings).

## 5. Standalone Java 17+ Program

Create **`Ed25519InteropChecks.java`** (UTF-8). The example uses `java.util.HexFormat`, available since Java 17, to avoid writing a custom hex parser. Signing and verification use standard JCA `Signature` APIs with no external dependencies.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;

public class Ed25519InteropChecks {
    private static final HexFormat HEX = HexFormat.of();
    private static final String SEED =
            "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb";
    private static final String PUBLIC =
            "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c";
    private static final String MESSAGE = "72";
    private static final String SIGNATURE =
            "92a009a9f0d4cab8720e820b5f642540"
          + "a2b27b5416503f8fb3762223ebdb69d"
          + "a085ac1e43e15996e458f3613d0f11d8"
          + "c387b2eaeb4302aeeb00d291612bb0c00";
    private static int checks;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError(label);
        checks++;
        System.out.println(label + "=PASS");
    }

    private static boolean verifies(PublicKey key, byte[] message, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(message);
        try {
            return verifier.verify(signature);
        } catch (SignatureException malformed) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] message = HEX.parseHex(MESSAGE);
        byte[] expected = HEX.parseHex(SIGNATURE);
        byte[] publicDer = HEX.parseHex("302a300506032b6570032100" + PUBLIC);
        byte[] privateDer = HEX.parseHex("302e020100300506032b657004220420" + SEED);

        KeyFactory factory = KeyFactory.getInstance("Ed25519");
        PublicKey publicKey = factory.generatePublic(new X509EncodedKeySpec(publicDer));
        PrivateKey privateKey = factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));

        check("derPublicRoundTrip", Arrays.equals(publicDer, publicKey.getEncoded()));
        check("derPrivateRoundTrip", Arrays.equals(privateDer, privateKey.getEncoded()));
        check("rfcVectorVerify", verifies(publicKey, message, expected));

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(message);
        byte[] generated = signer.sign();
        check("rfcVectorSign", Arrays.equals(expected, generated));
        check("generatedVerify", verifies(publicKey, message, generated));
        check("signature64Bytes", generated.length == 64);

        String base64 = Base64.getEncoder().encodeToString(generated);
        String base64Url = Base64.getUrlEncoder().withoutPadding().encodeToString(generated);
        check("base64Wire", Arrays.equals(generated, Base64.getDecoder().decode(base64)));
        check("base64UrlWire",
                Arrays.equals(generated, Base64.getUrlDecoder().decode(base64Url)));

        byte[] changed = message.clone();
        changed[0] ^= 1;
        check("changedMessageRejected", !verifies(publicKey, changed, generated));

        byte[] changedSig = generated.clone();
        changedSig[0] ^= 1;
        check("changedSignatureRejected", !verifies(publicKey, message, changedSig));

        String nfc = "ắ";
        String nfd = Normalizer.normalize(nfc, Normalizer.Form.NFD);
        check("textBytesCanDiffer",
                !Arrays.equals(nfc.getBytes(StandardCharsets.UTF_8),
                               nfd.getBytes(StandardCharsets.UTF_8)));
        System.out.println("TOTAL_PASS=" + checks);
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac --release 17 -encoding UTF-8 Ed25519InteropChecks.java
java Ed25519InteropChecks
~~~

**Exact stdout**, verified on JDK 24 compiled at target Java 17:

~~~text
derPublicRoundTrip=PASS
derPrivateRoundTrip=PASS
rfcVectorVerify=PASS
rfcVectorSign=PASS
generatedVerify=PASS
signature64Bytes=PASS
base64Wire=PASS
base64UrlWire=PASS
changedMessageRejected=PASS
changedSignatureRejected=PASS
textBytesCanDiffer=PASS
TOTAL_PASS=11
~~~

Test meaning:

- **`derPublicRoundTrip` / `derPrivateRoundTrip`:** `KeyFactory` reads and re-exports the exact minimal DER fixtures on the tested JDK provider. Other providers may re-normalize valid ASN.1 forms per their conventions; in such cases, what matters more is **equivalent key values and passing vector sign/verify**.
- **`rfcVectorVerify`:** Java successfully verifies a signature **not created by Java**.
- **`rfcVectorSign`:** the signature Java produces matches all **64 bytes** of RFC 8032. This is a critical cross-check for Ed25519.
- **`generatedVerify` / `signature64Bytes`:** confirms the generated signature verifies and has the expected size.
- **`base64Wire` / `base64UrlWire`:** both text encodings preserve bytes round-trip when paired with matching decoders.
- **`changedMessageRejected`:** flipping a single bit in the message causes verification to fail.
- **`changedSignatureRejected`:** modifying a signature must be rejected. The helper handles both `false` and `SignatureException` when a provider fails to decode a corrupted signature.
- **`textBytesCanDiffer`:** demonstrates that Vietnamese characters in NFC and NFD forms can differ in UTF-8 bytes despite looking alike.

In real applications, **never use a fixed, publicly known seed/private key**. This program is solely an interoperability test fixture, not for generating or managing production keys.

## 6. Cross-Checking with Another System: Node.js `node:crypto`

To avoid relying solely on the JDK, use **Node.js `node:crypto`** (standard API) to import the **exact same SPKI/PKCS#8 DER**, verify the same test vector, and sign to produce bytes identical to Java.

Create **`interop-check.cjs`**:

~~~javascript
const { createPublicKey, createPrivateKey, sign, verify } = require('node:crypto');

const seed = '4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb';
const pub = '3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c';
const sig = '92a009a9f0d4cab8720e820b5f642540'
          + 'a2b27b5416503f8fb3762223ebdb69d'
          + 'a085ac1e43e15996e458f3613d0f11d8'
          + 'c387b2eaeb4302aeeb00d291612bb0c00';

const data = Buffer.from('72', 'hex');
const expected = Buffer.from(sig, 'hex');
const publicKey = createPublicKey({
  key: Buffer.from('302a300506032b6570032100' + pub, 'hex'),
  format: 'der', type: 'spki'
});
const privateKey = createPrivateKey({
  key: Buffer.from('302e020100300506032b657004220420' + seed, 'hex'),
  format: 'der', type: 'pkcs8'
});

const results = {
  nodeVerifyVector: verify(null, data, publicKey, expected),
  nodeSignMatchesJavaVector: sign(null, data, privateKey).equals(expected),
  nodeRejectsTamper: !verify(null, Buffer.from('73', 'hex'), publicKey, expected)
};

for (const [key, value] of Object.entries(results)) {
  console.log(key + '=' + value);
  if (!value) process.exitCode = 1;
}
~~~

Run on **Node.js with Ed25519 support**:

~~~bash
node interop-check.cjs
~~~

**Verified output on Node.js 24.19.0:**

~~~text
nodeVerifyVector=true
nodeSignMatchesJavaVector=true
nodeRejectsTamper=true
~~~

Important detail: for Ed25519 in `node:crypto`, the algorithm argument to `sign(algorithm, ...)` and `verify(algorithm, ...)` must be **`null`** in this usage; Ed25519 is determined by the key type. **Do not pass `'sha256'` as when signing RSA/ECDSA with a digest**, and do not pre-hash the message yourself before calling the function. `Buffer.from(..., 'hex')` in Node corresponds to `HexFormat.parseHex(...)` in Java; both receive the single byte `0x72`, not the character string `"72"`.

Because both Java and Node.js verify the RFC signature and sign to produce the **exact same bytes**, they pass interoperability testing for **Ed25519 algorithm, key formats, and byte data** on this test vector. That result does not automatically prove every real-world protocol/encoding/deployment configuration is compatible; still test your actual integration payloads and key formats.

## 7. Comparing Java and Node.js APIs for Integration

| Task | Java SE | Node.js `node:crypto` |
| --- | --- | --- |
| Import SPKI DER public key | `KeyFactory.getInstance("Ed25519").generatePublic(new X509EncodedKeySpec(bytes))` | `createPublicKey({key: buffer, format: 'der', type: 'spki'})` |
| Import PKCS#8 DER private key | `KeyFactory.generatePrivate(new PKCS8EncodedKeySpec(bytes))` | `createPrivateKey({key: buffer, format: 'der', type: 'pkcs8'})` |
| Sign Ed25519 | `Signature.getInstance("Ed25519")` → `initSign` → `update` → `sign()` | `sign(null, buffer, privateKey)` |
| Verify Ed25519 | `initVerify` → `update` → `verify(signatureBytes)` | `verify(null, buffer, publicKey, signatureBuffer)` |
| Hex → bytes | `HexFormat.of().parseHex(hex)` (Java 17+) | `Buffer.from(hex, 'hex')` |
| Base64 Basic → bytes | `Base64.getDecoder().decode(text)` | `Buffer.from(text, 'base64')` |
| Bytes → Base64 Basic | `Base64.getEncoder().encodeToString(bytes)` | `buffer.toString('base64')` |

**Never assume two runtimes share the same error-handling behavior on malformed input.** One library may return `false` for a mismatched signature, while another throws an exception for invalid signature encoding. In production, both must result in **rejection**, while recording the technical cause for investigation.

Never do `new String(signatureBytes, UTF_8)` and convert back to `byte[]`: binary signatures are usually not valid UTF-8. Encode signatures with **Base64 or Base64URL**, decode them properly on the receiver, and then call `verify`.

## 8. Wire Contract Between Java and Partner Systems

A JSON protocol might define an envelope like this (this is a **structural schematic**, not a fixed valid signature):

~~~json
{
  "alg": "Ed25519",
  "kid": "active-key-v3",
  "payloadEncoding": "base64url",
  "payload": "cg",
  "signature": "base64url-of-real-signature"
}
~~~

In this example, `payload` is the unpadded Base64URL of a single byte `0x72`: `"cg"`. The `signature` field in this schematic merely marks where the **real signature** generated by the sender goes; **do not pass this placeholder text string into a verifier**.

A receiver workflow should proceed in this order:

1. **Enforce size limits** on the request, each field, and expected decoded byte length before allocating large buffers.
2. Read `alg` and `kid`, **checking them against a configured allowlist of algorithms and keys**. Sender-supplied fields **never grant permission** to pick arbitrary algorithms or public keys.
3. Use `Base64.getUrlDecoder()` in Java or the matching Base64URL API to decode `payload` and `signature` into **bytes**. Do not parse/re-serialize the payload before verifying if that alters bytes.
4. Retrieve the trusted public key matching `kid` (e.g., from a certificate/trust store, pinned key, or authenticated key registry).
5. Initialize `Signature("Ed25519")`, `initVerify(trustedKey)`, `update(payloadBytes)`, and `verify(sigBytes)`; if `false` or an invalid signature exception occurs, **reject**.
6. After verification, enforce business policies: timestamp, nonce, audience, expiry, replay protection, and signer identity permissions.

**Signature scope is crucial:** if you sign only `payloadBytes`, external `alg`, `kid`, and timestamp fields **are not automatically protected by the signature**. If the protocol requires authenticating that metadata, include it in a **signed byte representation** or protect it via a protocol with proper bindings (such as JWS with a standard protected header). Never design an envelope lacking security bindings and assume Base64 protects the information.

### Base64URL is not Base64 Basic

- **Base64 Basic:** uses `+`, `/`, and typically trailing `=`.
- **Base64URL:** uses `-`, `_`; `=` padding may be omitted per contract.
- The fact that a short string happens to decode under both decoders **does not mean the two variants are interchangeable**. Encoder and decoder must consistently match the protocol.
- Omitting or adding padding does not change the decoded bytes if permitted by syntax; however, a protocol requiring a **canonical text form** may need to specify padding rules explicitly.
- Base64 **is not encryption** and does not replace TLS or digital signatures.

## 9. Interoperability Test Matrix for CI

| Test group | Input conditions | Expectation |
| --- | --- | --- |
| **Independent RFC** | Message bytes, public key, and signature from RFC 8032 | Both Java and partner system verify successfully. |
| **Cross-signing** | Same test seed and message bytes | Generated Ed25519 signature matches test vector byte-for-byte. |
| **Key formats** | Import/export SPKI/PKCS#8 and PEM as applicable | Key objects are constructed cleanly; raw keys are never confused with DER wrappers. |
| **Base64** | Signature/payload via Basic and Base64URL | Decoded bytes must equal original bytes. |
| **Tampered message** | Modify a single message byte, keep signature | Both sides reject verification. |
| **Tampered signature** | Modify a single signature byte, keep message | Both sides reject; catch signature parsing exceptions if thrown by provider. |
| **Wrong public key** | Mismatched public key | `initVerify` may succeed, but `verify` must fail. |
| **Unicode payloads** | UTF-8 Vietnamese, emoji, NFC/NFD | Both sides verify the **exact same `byte[]`**, without differing implicit normalization. |
| **JSON/serialization** | Altered property order, newlines, number formatting | Verification succeeds only on exact bytes or matching standard canonicalization. |
| **Protocol constraints** | Wrong `alg`/`kid`, expiry, replay | Rejected by policy without downgrade/algorithm confusion. |
| **Providers/runtimes** | Different JDK versions, Node.js, or other libraries | Run identical vectors and negative tests; record version/provider for traceability. |

Whenever possible, store **fixed `byte[]` fixtures** in the test repository (never production private keys) so Java, Node.js, and other implementations read identical inputs and assert identical outcomes. Never write only "Java signs and Java verifies" tests: those lack cross-system wire-format evidence.

## 10. Common Diagnostic Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Same algorithm `Ed25519` means every key encoding is compatible | Must also match **SPKI/PKCS#8/raw/PEM** per contract, and keys must form a matching pair. |
| The 32-byte seed goes straight into `PKCS8EncodedKeySpec` | No. `PKCS8EncodedKeySpec` requires **PKCS#8 DER bytes**, not the raw seed. |
| SPKI DER is an X.509 certificate | SPKI holds a public key, not a full certificate with subject/CA signature. |
| The string `"72"` equals the single byte `0x72` | UTF-8 `"72"` is two bytes `0x37 0x32`; the test vector uses one byte. |
| Java verifying Java-signed output guarantees Node compatibility | Requires **independent test vectors** and cross-checks in Node/partner systems. |
| Ed25519 signatures require DER encoding like ECDSA | Per RFC 8032, an Ed25519 signature is **64 bytes** in standard format, not an ECDSA DER sequence. |
| Ed25519 takes SHA-256 across all libraries | Pure Ed25519 does not accept an arbitrary external hash; **Ed25519ph** is a separate variant. |
| Java String/JSON that looks identical to both sides has identical bytes | Unicode normalization, charset, CRLF, and JSON serialization can produce different bytes. |
| `Signature.verify` can only return `true`/`false` | Java can also throw `SignatureException` for malformed signatures. |
| Base64 makes payloads trusted or confidential | Base64 is only an encoding. Trust relies on public keys and verification logic. |
| A valid signature immediately proves who the sender is | Only when the **public key is bound to a trusted identity**. |
| You can automatically fall back to a weak algorithm if Ed25519 is unavailable | No; fix configuration/provider or perform controlled protocol upgrades. |

## 11. Current Standards and API References

- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032): Ed25519 rules and the **second test vector** used in this lesson.
- [RFC 8410 — Algorithm Identifiers for Ed25519 and Ed448](https://www.rfc-editor.org/rfc/rfc8410): SPKI/PKCS#8 structures and OIDs for Ed25519.
- [RFC 4648 — Base64 and Base64URL](https://www.rfc-editor.org/rfc/rfc4648): alphabets, padding, and canonical encoding.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): official EdDSA support in Java 15.
- [Java SE 26 — java.security.Signature](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html): `getInstance`, `initSign`, `initVerify`, `update`, `sign`, `verify`.
- [Java SE 26 — KeyFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyFactory.html): importing keys from `KeySpec`.
- [Java SE 26 — X509EncodedKeySpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): SPKI public keys.
- [Java SE 26 — PKCS8EncodedKeySpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): PKCS#8 private keys.
- [Java SE 26 — Base64](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html): Basic and URL-safe encoders/decoders.
- [Node.js — Crypto API, sign and verify](https://nodejs.org/api/crypto.html): `node:crypto`, Ed25519 signatures, and DER key import.

**Conclusion:** signature integration with external libraries or systems is trustworthy only when **message `byte[]`, algorithm/variant, key format, and authenticated public keys all match**. Using RFC 8032 test vectors and Java ↔ Node.js cross-tests provides strong interoperability evidence; then test wire contracts, Unicode, Base64, signed metadata, and tampered inputs separately.