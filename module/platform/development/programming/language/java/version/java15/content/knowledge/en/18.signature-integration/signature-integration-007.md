# Standard Test Vectors and Tamper Testing in Digital Signature Integration (Java 15)

> **Goal:** Design a repeatable digital signature test suite built on **known-answer tests (KAT)** and **negative tests**: modifying messages, modifying/truncating signatures, using the wrong public key, varying byte sequences via Unicode/serialization, mismatching contexts, or using the wrong algorithm. Positioned in Java 15's **Signature Integration** group, this lesson uses **Ed25519 and Ed448 officially introduced in JDK 15 (JEP 339)**, public vectors from **RFC 8032 Section 7**, stable JCA APIs, and runnable Java 17+ examples. Only knowledge still applicable in modern Java is used; obsolete algorithms and internal provider APIs are avoided.

## 1. Why Is Sign-and-Verify Round-Trip Testing Insufficient?

A common test looks like:

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(message);
byte[] signature = signer.sign();

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(message);
boolean ok = verifier.verify(signature); // true
~~~

This is an **in-method snippet**, assuming `privateKey`/`publicKey` form a valid pair and `message` is a `byte[]`. While useful, **both sides sharing the same implementation bug** can still sign and verify successfully.

For instance, if signer and verifier share an incorrect data-preprocessing step, a round-trip test passes even though it is **incompatible with RFC 8032 or external systems**. A signature integration suite should therefore include at least three independent test layers:

1. **Known-answer test (KAT):** Given a **standard-published fixed key, message, curve/mode, and expected signature**, the generated signature must **match byte-for-byte** with the expected signature.
2. **Standard vector verification:** Use the **standard's public key**, raw message bytes, and **standard's signature** to assert `Signature.verify(...) == true`; this check is independent of self-signing.
3. **Negative/tamper tests:** Keep the standard signature while altering the **message**, **signature bytes**, **public key**, **context**, or format/length; the system must **reject**.

In addition, **integration tests** must cover signed bytes, encoding, key provenance, wire protocol, replay protection, and exception handling. `verify() == true` only confirms the signature is valid for the **selected public key and inspected bytes**; it **does not automatically authenticate the key owner or authorize a transaction**.

## 2. Test Classification and Goals

| Test type | Input data | Passing criterion |
| --- | --- | --- |
| **Known-answer signing** | Standard private seed + standard message + mode | `Arrays.equals(actualSignature, expectedSignature) == true` |
| **Known-answer verification** | Standard public key + standard message + standard signature | `Signature.verify(expectedSignature) == true` |
| **Round-trip with fresh keys** | `KeyPairGenerator` generates a pair, signs, and verifies | `verify == true`, yet **does not replace KAT** |
| **Message tampering** | Keep key/signature, modify 1 message byte | `verify == false` or rejected per contract |
| **Signature tampering** | Keep key/message, modify 1 signature byte | `verify == false` or `SignatureException` from encoding |
| **Truncated signature** | Remove 1 byte from standard signature | **Rejected**; provider may return false or throw `SignatureException` |
| **Wrong public key** | Keep signature/message, verify with another public key | Rejected |
| **Wrong curve/mode** | Ed25519 ↔ Ed448; pure ↔ ctx/ph | Rejected; key/config errors may throw exceptions |
| **Context mismatch** | Keep key/message/signature, change context bytes | Rejected |
| **Serialization mismatch** | Same "meaning" but different bytes | Rejected unless canonicalized under the exact same contract |
| **Replay / wrong-purpose** | Valid signature used for wrong operation/nonce/version | Application must reject via **protocol logic**, not `Signature` alone |

**Two meanings of "rejection" to distinguish:**

- `Signature.verify(...)` returning **`false`**: verification ran, and the signature is **invalid** for the data/key.
- `SignatureException`, `InvalidKeyException`, `InvalidKeySpecException`, `NoSuchAlgorithmException`, etc.: **format, key, configuration, or provider errors**. Transactions must still **fail closed**, while telemetry records and classifies the failure appropriately rather than labeling everything "tamper".

Never write tests asserting that every modified signature **must** return `false`: some mutated bytes yield invalid encodings that legitimately trigger `SignatureException` per the Javadoc.

## 3. Standard Vector Source: RFC 8032, Not Your Own Code Under Test

**RFC 8032 Section 7** publishes test vectors for **Ed25519**, **Ed25519ctx**, **Ed25519ph**, **Ed448**, and **Ed448ph**. Each vector supplies:

- **Algorithm/mode**, such as Ed25519 or Ed448.
- **Secret key seed** in hex bytes: 32 bytes for Ed25519; 57 bytes for Ed448.
- **Public key raw bytes**: 32 bytes for Ed25519; 57 bytes for Ed448.
- **Message raw bytes**, which may be **empty** or 1 byte / longer.
- **Context bytes** when the vector includes a context.
- **Expected signature raw bytes**: 64 bytes for Ed25519; 114 bytes for Ed448.

Four vectors used in the Section 6 program:

| RFC 8032 vector ID | `algorithm` | Message hex | Seed / public / signature lengths |
| --- | --- | --- | --- |
| `7.1 TEST 1` | Ed25519 | Empty, 0 bytes | 32 / 32 / 64 bytes |
| `7.1 TEST 2` | Ed25519 | `72`, 1 byte | 32 / 32 / 64 bytes |
| `7.4 Blank` | Ed448 | Empty, 0 bytes | 57 / 57 / 114 bytes |
| `7.4 1 octet` | Ed448 | `03`, 1 byte | 57 / 57 / 114 bytes |

**Note:** "Message length 0" means **a zero-length `byte[]`**, not the text string `"0"`, a single space, or a newline. Likewise, `72` and `03` are **hex strings representing a single byte each**, not the ASCII text strings `"72"` or `"03"`.

### Why are fixed vectors superior to randomly generated key pairs?

`KeyPairGenerator.generateKeyPair()` creates fresh keys on every run; signatures created with fresh keys have no standard **expectedSignature** to compare verbatim. With KATs, inputs and expected bytes are **independently published**, so matching does not depend on an RNG or saved outputs from prior runs.

**Security warning:** private seeds in RFC 8032 are **public test fixtures**, never application secrets. Use them solely in test code; **never deploy them to production** to sign real transactions, tokens, or sensitive content.

## 4. Raw Bytes, DER, and Byte Order: The Most Common Integration Bugs

RFC 8032 expresses public keys as **raw encoded Edwards points**, whereas many Java APIs take public keys as **X.509 SubjectPublicKeyInfo** or private keys as **PKCS#8**. These formats are not identical:

| Data | What it represents | Directly usable with |
| --- | --- | --- |
| RFC 8032 raw private **seed** | Ed25519/Ed448 seed bytes | `EdECPrivateKeySpec(params, rawSeed)` |
| RFC 8032 raw public key | Edwards point encoded as little-endian y + x sign bit | After decoding to `EdECPoint`, use `EdECPublicKeySpec` |
| X.509 SubjectPublicKeyInfo DER | ASN.1 wrapper containing algorithm OID and public key | `KeyFactory.generatePublic(new X509EncodedKeySpec(der))` |
| PKCS#8 DER | ASN.1 wrapper containing algorithm OID and private key | `KeyFactory.generatePrivate(new PKCS8EncodedKeySpec(der))` |
| RFC 8032 raw signature | `R || S` bytes | `Signature.verify(signatureBytes)` |

**Never pass a raw 32-byte Ed25519 public key directly to `X509EncodedKeySpec`.** That spec requires **DER SubjectPublicKeyInfo**, not a raw point. Nor should you pass a raw seed directly to `PKCS8EncodedKeySpec` expecting the parser to guess. Java 15+ provides **`EdECPrivateKeySpec` and `EdECPublicKeySpec`** to work directly with EdEC key parameters.

### How is a raw EdEC public key decoded?

For Ed25519/Ed448 in RFC 8032:

1. The last byte of the raw public key holds the **high bit** indicating whether **x is odd or even** (`xOdd`).
2. The remaining bits encode the **y-coordinate in little-endian** order.
3. Clear the x sign bit from the last byte to isolate y, and reverse byte order to unsigned big-endian for `BigInteger`.
4. Construct `new EdECPoint(xOdd, y)`, then `new EdECPublicKeySpec(params, point)` and `KeyFactory.generatePublic(...)`.

This is easy to get wrong if calling `new BigInteger(raw)` directly: Java's `BigInteger` expects signed big-endian bytes, not unsigned little-endian y. Proper conversion is mandatory; otherwise KATs will catch the incompatible public key import.

In production applications, use trusted key encoders/decoders per the protocol and validate **curve, length, and format**; do not roll custom ASN.1 parsers or point decoders when the chosen library/provider already provides proper APIs. The program below converts raw public bytes solely **within the test fixture** using official APIs.

## 5. Stable JCA APIs to Use

| API | Responsibility |
| --- | --- |
| `HexFormat.of().parseHex(...)` | Converts RFC hex vectors into **bytes**; Java 17+ API |
| `NamedParameterSpec("Ed25519"/"Ed448")` | Specifies the EdEC key curve/parameters |
| `EdECPrivateKeySpec` | Constructs a private key spec from a **raw seed** |
| `EdECPublicKeySpec` + `EdECPoint` | Constructs a public key spec from a **decoded Edwards point** |
| `KeyFactory.getInstance("Ed25519"/"Ed448")` | Instantiates key objects from key specs |
| `Signature.getInstance("Ed25519"/"Ed448")` | Instantiates JCA sign/verify engines |
| `initSign` / `initVerify` | Selects private/public key |
| `update(byte[])` | Supplies **exact message bytes** |
| `sign()` | Produces raw signature bytes |
| `verify(byte[])` | Verifies and returns boolean |
| `Arrays.equals(actual, expected)` | Compares outputs in **KAT tests** |

`HexFormat` is a **Java 17+** utility; **EdEC/EdDSA** itself has been official since **Java 15**. Using `javac --release 17` provides a runnable example without requiring preview features.

**Never use `Arrays.equals` as a constant-time secret comparison in a security protocol.** It is appropriate here for **asserting known public test signature bytes**; for actual signature verification, always call `Signature.verify` rather than comparing bytes manually.

## 6. Complete Program: Four RFC 8032 Known-Answer Vectors

Save the following program verbatim as **Rfc8032VectorDemo.java**. All private seeds are **public RFC test keys**.

~~~java
import java.math.BigInteger;
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.EdECPoint;
import java.security.spec.EdECPrivateKeySpec;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;

public class Rfc8032VectorDemo {
    record Vector(String label, String algorithm, String seed,
                  String publicKey, String message, String expected) {}

    private static final HexFormat HEX = HexFormat.of();

    private static final Vector[] VECTORS = {
        new Vector("Ed25519-empty", "Ed25519",
            "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
            "",
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            + "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
        new Vector("Ed25519-one-byte", "Ed25519",
            "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
            "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
            "72",
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
            + "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
        new Vector("Ed448-empty", "Ed448",
            "6c82a562cb808d10d632be89c8513ebf6c929f34ddfa8c9f63c9960ef6e348a3"
            + "528c8a3fcc2f044e39a3fc5b94492f8f032e7549a20098f95b",
            "5fd7449b59b461fd2ce787ec616ad46a1da1342485a70e1f8a0ea75d80e96778"
            + "edf124769b46c7061bd6783df1e50f6cd1fa1abeafe8256180",
            "",
            "533a37f6bbe457251f023c0d88f976ae2dfb504a843e34d2074fd823d41a591f"
            + "2b233f034f628281f2fd7a22ddd47d7828c59bd0a21bfd3980ff0d2028d4b18a"
            + "9df63e006c5d1c2d345b925d8dc00b4104852db99ac5c7cdda8530a113a0f4db"
            + "b61149f05a7363268c71d95808ff2e652600"),
        new Vector("Ed448-one-byte", "Ed448",
            "c4eab05d357007c632f3dbb48489924d552b08fe0c353a0d4a1f00acda2c463a"
            + "fbea67c5e8d2877c5e3bc397a659949ef8021e954e0a12274e",
            "43ba28f430cdff456ae531545f7ecd0ac834a55d9358c0372bfa0c6c6798c086"
            + "6aea01eb00742802b8438ea4cb82169c235160627b4c3a9480",
            "03",
            "26b8f91727bd62897af15e41eb43c377efb9c610d48f2335cb0bd0087810f435"
            + "2541b143c4b981b7e18f62de8ccdf633fc1bf037ab7cd779805e0dbcc0aae1cb"
            + "cee1afb2e027df36bc04dcecbf154336c19f0af7e0a6472905e799f1953d2a0f"
            + "f3348ab21aa4adafd1d234441cf807c03a00")
    };

    static PublicKey importPublic(KeyFactory factory, String algorithm,
                                 byte[] raw) throws Exception {
        int expectedLen = algorithm.equals("Ed25519") ? 32 : 57;
        if (raw.length != expectedLen) {
            throw new IllegalArgumentException(
                    "Unexpected raw public key length");
        }

        byte[] littleEndianY = raw.clone();
        int last = littleEndianY.length - 1;
        boolean xOdd = (littleEndianY[last] & 0x80) != 0;
        littleEndianY[last] &= 0x7f;

        byte[] bigEndianY = new byte[littleEndianY.length];
        for (int i = 0; i < littleEndianY.length; i++) {
            bigEndianY[i] =
                    littleEndianY[littleEndianY.length - 1 - i];
        }
        EdECPoint point = new EdECPoint(
                xOdd, new BigInteger(1, bigEndianY));
        return factory.generatePublic(new EdECPublicKeySpec(
                new NamedParameterSpec(algorithm), point));
    }

    static boolean verifies(String algorithm, PublicKey key,
                            byte[] msg, byte[] sig) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(key);
        verifier.update(msg);
        return verifier.verify(sig);
    }

    static boolean rejected(String algorithm, PublicKey key,
                            byte[] msg, byte[] sig) throws Exception {
        try {
            return !verifies(algorithm, key, msg, sig);
        } catch (SignatureException invalidSignatureEncoding) {
            return true; // Fail closed in a test; report cause in real systems.
        }
    }

    public static void main(String[] args) throws Exception {
        for (Vector v : VECTORS) {
            KeyFactory factory = KeyFactory.getInstance(v.algorithm());
            NamedParameterSpec params = new NamedParameterSpec(v.algorithm());
            PrivateKey privateKey = factory.generatePrivate(
                    new EdECPrivateKeySpec(params, HEX.parseHex(v.seed())));
            PublicKey publicKey = importPublic(
                    factory, v.algorithm(), HEX.parseHex(v.publicKey()));
            byte[] msg = HEX.parseHex(v.message());
            byte[] expected = HEX.parseHex(v.expected());

            Signature signer = Signature.getInstance(v.algorithm());
            signer.initSign(privateKey);
            signer.update(msg);
            byte[] actual = signer.sign();

            boolean kat = Arrays.equals(actual, expected);
            boolean verify = verifies(v.algorithm(), publicKey, msg, expected);

            byte[] changedMessage = msg.length == 0
                    ? new byte[] {1} : msg.clone();
            if (msg.length != 0) changedMessage[0] ^= 1;

            byte[] modifiedSignature = expected.clone();
            modifiedSignature[0] ^= 1;

            boolean tamperMessageRejected =
                    rejected(v.algorithm(), publicKey,
                            changedMessage, expected);
            boolean tamperSignatureRejected =
                    rejected(v.algorithm(), publicKey,
                            msg, modifiedSignature);
            boolean truncatedSignatureRejected =
                    rejected(v.algorithm(), publicKey,
                            msg, Arrays.copyOf(expected, expected.length - 1));

            System.out.println(v.label() + ": seedBytes="
                    + HEX.parseHex(v.seed()).length
                    + " publicBytes=" + HEX.parseHex(v.publicKey()).length
                    + " messageBytes=" + msg.length
                    + " signatureBytes=" + expected.length);
            System.out.println("katMatches=" + kat);
            System.out.println("knownSignatureVerifies=" + verify);
            System.out.println("modifiedMessageRejected=" + tamperMessageRejected);
            System.out.println("modifiedSignatureRejected="
                    + tamperSignatureRejected);
            System.out.println("truncatedSignatureRejected="
                    + truncatedSignatureRejected);

            if (!kat || !verify || !tamperMessageRejected
                    || !tamperSignatureRejected || !truncatedSignatureRejected) {
                throw new AssertionError("Vector or negative check failed: "
                        + v.label());
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 Rfc8032VectorDemo.java
java Rfc8032VectorDemo
~~~

**Verified actual stdout (JDK with EdDSA/Ed25519/Ed448 provider):**

~~~text
Ed25519-empty: seedBytes=32 publicBytes=32 messageBytes=0 signatureBytes=64
katMatches=true
knownSignatureVerifies=true
modifiedMessageRejected=true
modifiedSignatureRejected=true
truncatedSignatureRejected=true
Ed25519-one-byte: seedBytes=32 publicBytes=32 messageBytes=1 signatureBytes=64
katMatches=true
knownSignatureVerifies=true
modifiedMessageRejected=true
modifiedSignatureRejected=true
truncatedSignatureRejected=true
Ed448-empty: seedBytes=57 publicBytes=57 messageBytes=0 signatureBytes=114
katMatches=true
knownSignatureVerifies=true
modifiedMessageRejected=true
modifiedSignatureRejected=true
truncatedSignatureRejected=true
Ed448-one-byte: seedBytes=57 publicBytes=57 messageBytes=1 signatureBytes=114
katMatches=true
knownSignatureVerifies=true
modifiedMessageRejected=true
modifiedSignatureRejected=true
truncatedSignatureRejected=true
~~~

## 7. Program Explanation: Why Is This a True KAT?

### 7.1. Importing RFC keys instead of generating random keys

~~~java
PrivateKey privateKey = factory.generatePrivate(
        new EdECPrivateKeySpec(params, HEX.parseHex(v.seed())));

PublicKey publicKey = importPublic(
        factory, v.algorithm(), HEX.parseHex(v.publicKey()));
~~~

`EdECPrivateKeySpec` accepts the RFC **raw seed**; `EdECPublicKeySpec` accepts the **public point** decoded from raw RFC bytes. Both keys come from a **standard fixture**, not a freshly generated `KeyPairGenerator` pair.

If you accidentally create a different private key while keeping the public vector, the signer's signature will **not** match expected. If the raw public point is imported incorrectly, verification against the expected signature will fail or key construction will error.

### 7.2. Two distinct assertions that do not overlap

~~~java
boolean kat = Arrays.equals(actual, expected);
boolean verify = verifies(v.algorithm(), publicKey, msg, expected);
~~~

- **`kat`:** the Java signing engine produces **the exact** signature published by the RFC for the same seed + message + algorithm/mode.
- **`verify`:** the Java verification engine accepts the **independent RFC-published signature**, without reusing the `actual` signature it just generated.

**Calling only `verifies(public, msg, actual)` is insufficient** to detect cases where both sides of the same implementation follow the same faulty rule. Both assertions raise interoperability assurance.

### 7.3. Deliberate message and signature tampering

~~~java
byte[] changedMessage = msg.length == 0
        ? new byte[] {1} : msg.clone();
if (msg.length != 0) changedMessage[0] ^= 1;

byte[] modifiedSignature = expected.clone();
modifiedSignature[0] ^= 1;
~~~

Changing an empty message to **a single byte 0x01**, or flipping one bit of the first byte for a non-empty message, guarantees the test input is **genuinely different**. Writing `changedMessage = msg` and mutating in place could **accidentally corrupt the original fixture**, invalidating the test. `clone()` preserves the original input intact.

In the negative signature test, flipping one bit of the signature may make it mathematically invalid or make the bytes no longer encode a valid point. `rejected` specifically catches `SignatureException` to treat it as **signature rejected**, while real systems should **distinguish `false` from encoding or provider exceptions** in telemetry. Catch only `SignatureException`—**never swallow every `Exception`** and report the test as passing.

### 7.4. Truncated signatures and the fail-closed requirement

~~~java
Arrays.copyOf(expected, expected.length - 1)
~~~

turns a 64-byte Ed25519 signature into 63 bytes, or a 114-byte Ed448 signature into 113 bytes. Such a signature **must never be accepted as a complete valid signature** for the tested vector. A provider may reject it by returning `false` or throwing `SignatureException` for invalid structure.

**Never assert that a negative test must `throws SignatureException`**, since many providers legitimately handle mismatched bytes by returning `false` per contract. What matters is **never accepting an invalid signature**, while preserving cause details for operations.

## 8. Messages Are Bytes: Unicode and Serialization Can Change Signatures

A very common integration bug: the signer and receiver believe they use "the same message", yet in reality they have **two different byte sequences**.

Consider two visually similar representations of **é**:

~~~java
String composed = "\u00e9";   // U+00E9
String decomposed = "e\u0301"; // U+0065 + U+0301

byte[] a = composed.getBytes(StandardCharsets.UTF_8);
byte[] b = decomposed.getBytes(StandardCharsets.UTF_8);

// a and b are two different byte arrays.
~~~

In UTF-8, `a` is `C3 A9`, while `b` is `65 CC 81`. **Signing `a` and verifying `b` must fail** under the same key and signature, even though many fonts render them identically.

If the protocol **explicitly defines** Unicode NFC normalization, both signer and verifier must apply the **exact same** operation before converting strings to UTF-8:

~~~java
String canonical = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

byte[] canonicalBytes = canonical.getBytes(StandardCharsets.UTF_8);
~~~

**Never arbitrarily normalize signed data after receipt** if the protocol specifies signing **raw payload bytes**. Canonicalize only when **that is the agreed protocol contract** across every component. Modifying bytes before verification can alter the meaning of verification: the signature would authenticate a representation different from the original transmitted data.

Other differences to include in integration tests:

- JSON objects with **different key ordering** despite identical logical data.
- Whitespace, `LF` vs. `CRLF` line endings, UTF-8 BOM.
- `UTF-8` encoding versus UTF-16 or platform defaults.
- `BigDecimal`/numbers formatted as `1.0` vs. `1`, or differing timestamps/timezones.
- Presence/absence of headers/prefixes such as `content-type`, version, or API path.
- Binary serialization changing field order, defaults, or unknown fields.
- Canonicalization differences across libraries and protocol versions.

**Rule:** Define a **message-to-bytes contract**, test the bytes or byte digests directly in tests, and only then test signatures. `Signature.update(...)` operates solely on **bytes**; it knows nothing about JSON structure, Unicode, or business semantics.

## 9. Second Integration Program: Testing Unicode, Wrong Keys, and Context

Create **SignatureIntegrationDemo.java**. This program generates fresh key pairs per run to show why **negative tests remain necessary alongside fixed KATs**. Because signatures vary with random keys, the program prints **stable booleans** rather than specific signature bytes.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;
import java.security.spec.EdDSAParameterSpec;
import java.security.spec.NamedParameterSpec;
import java.text.Normalizer;
import java.util.Arrays;

public class SignatureIntegrationDemo {
    static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] sign(KeyPair pair, byte[] data) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(data);
        return signer.sign();
    }

    static boolean verify(PublicKey key, byte[] data, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    static byte[] signInContext(KeyPair pair, byte[] data, byte[] context)
            throws Exception {
        Signature signer = Signature.getInstance("EdDSA");
        signer.setParameter(new EdDSAParameterSpec(false, context));
        signer.initSign(pair.getPrivate());
        signer.update(data);
        return signer.sign();
    }

    static boolean verifyInContext(PublicKey key, byte[] data,
                                  byte[] signature, byte[] context)
            throws Exception {
        Signature verifier = Signature.getInstance("EdDSA");
        verifier.setParameter(new EdDSAParameterSpec(false, context));
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(NamedParameterSpec.ED25519);
        KeyPair first = generator.generateKeyPair();
        KeyPair second = generator.generateKeyPair();

        String composed = "\u00e9";
        String decomposed = "e\u0301";
        byte[] signedBytes = utf8(composed);
        byte[] differentBytes = utf8(decomposed);
        byte[] signature = sign(first, signedBytes);
        byte[] mutatedSignature = signature.clone();
        mutatedSignature[0] ^= 1;

        System.out.println("utf8BytesDifferent="
                + !Arrays.equals(signedBytes, differentBytes));
        System.out.println("originalPasses="
                + verify(first.getPublic(), signedBytes, signature));
        System.out.println("decomposedFails="
                + !verify(first.getPublic(), differentBytes, signature));
        System.out.println("normalizeThenPasses="
                + verify(first.getPublic(),
                    utf8(Normalizer.normalize(decomposed, Normalizer.Form.NFC)),
                    signature));
        System.out.println("wrongKeyFails="
                + !verify(second.getPublic(), signedBytes, signature));

        try {
            boolean accepted =
                    verify(first.getPublic(), signedBytes, mutatedSignature);
            System.out.println("changedSignatureRejected=" + !accepted);
        } catch (SignatureException invalidEncoding) {
            System.out.println("changedSignatureRejected=true");
        }

        byte[] contextA = utf8("orders-v1");
        byte[] contextB = utf8("refunds-v1");
        byte[] contextSig = signInContext(first, signedBytes, contextA);
        System.out.println("contextPasses="
                + verifyInContext(first.getPublic(),
                    signedBytes, contextSig, contextA));
        System.out.println("otherContextFails="
                + !verifyInContext(first.getPublic(),
                    signedBytes, contextSig, contextB));

        byte[] domainA = utf8("orders-v1|invoice:42");
        byte[] domainB = utf8("refunds-v1|invoice:42");
        byte[] domainSignature = sign(first, domainA);
        System.out.println("domainSeparated="
                + !verify(first.getPublic(), domainB, domainSignature));
        System.out.println("signatureBytes=" + signature.length);
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 SignatureIntegrationDemo.java
java SignatureIntegrationDemo
~~~

**Verified stdout:**

~~~text
utf8BytesDifferent=true
originalPasses=true
decomposedFails=true
normalizeThenPasses=true
wrongKeyFails=true
changedSignatureRejected=true
contextPasses=true
otherContextFails=true
domainSeparated=true
signatureBytes=64
~~~

### Three key takeaways from the output

**One — different bytes invalidate the signature.** `decomposedFails=true` is not merely a test of Vietnamese/accented characters; it demonstrates **signatures protect exact byte sequences**, never treating "similar-looking strings" as equivalent.

**Two — verifying a signature does not establish key trust.** `wrongKeyFails=true` shows key A cannot be substituted for key B. In production, however, the system must bind the public key to a trusted identity and authorization (certificate, key registry, JWKS, KMS metadata, or equivalent trust model). **Using an attacker-supplied public key** to verify an attacker's signature does not prove the attacker is authorized to perform the transaction.

**Three — context is a protocol component.** `EdDSAParameterSpec(false, contextA)` configures context mode; `contextPasses=true` and `otherContextFails=true` show the receiver must supply the **exact context bytes**. `domainSeparated=true` illustrates another pattern: placing **domain/version/purpose** inside the **signed message bytes**. The two mechanisms are not identical, and the protocol must agree on which one is used.

## 10. Context and Prehash: Do Not Mix Up Test Vectors

RFC 8032 provides multiple vector sets:

| Name | Mode | Key difference |
| --- | --- | --- |
| **Ed25519** | Pure Ed25519 | No context and no prehash |
| **Ed25519ctx** | Context Ed25519 | Context is folded into domain separation |
| **Ed25519ph** | Prehash Ed25519 | Uses RFC prehash step and optional context |
| **Ed448** | Pure Ed448 | No prehash; domain separation defined by Ed448 |
| **Ed448ph** | Prehash Ed448 | Distinct prehash mode |

In Java 15+ JCA, `EdDSAParameterSpec` is available:

~~~java
byte[] context = "orders-v1".getBytes(StandardCharsets.US_ASCII);
Signature signer = Signature.getInstance("EdDSA");
signer.setParameter(new EdDSAParameterSpec(false, context));
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signature = signer.sign();
~~~

This is **in-method code** assuming valid `privateKey`/`messageBytes` and imports. `false` means **no prehash**. Context length is at most **255 bytes**, not 255 Unicode characters.

**Never use Ed25519ctx vectors to test pure Ed25519**, or Ed25519ph vectors when code uses `Signature.getInstance("Ed25519")` without configuring mode. When a vector specifies a context, the test must pass the **exact context bytes**, e.g., RFC's `666f6f` means ASCII `"foo"`. **Changing even one byte of context** must cause signature mismatch.

**Never manually run `SHA-512(message)` and call it Ed25519ph.** RFC prehash affects domain separation and signing construction, not merely "hash first and run pure Ed25519 on the digest". Use the official JCA/provider mode and test against that mode's vectors.

## 11. Wrong-Key and Wrong-Algorithm Cases

Other critical negative cases:

### Wrong public key

Keep message and signature from key A, but verify with public key B on the **same curve**. The key object is structurally valid, so `Signature.initVerify(B)` succeeds while `verify(signatureA)` returns **`false`**. This is a cryptographic mismatch, not necessarily an exception.

### Wrong curve (Ed25519 vs. Ed448)

If `Signature.getInstance("Ed25519")` receives an Ed448 public key in `initVerify`, providers typically reject with **`InvalidKeyException`** because the key algorithm does not match. Ed448 KATs must use `Signature("Ed448")` or `Signature("EdDSA")` configured/matched to the proper parameters.

### Wrong algorithm/mode

A signature created with `Ed25519ctx` must not pass as a pure Ed25519 signature merely because it shares a 64-byte length and the same public key. Verification depends not only on length, but on **curve, mode, context, message bytes, and key**.

### Corrupted DER keys

When importing keys via `KeyFactory.generatePublic(new X509EncodedKeySpec(der))` or `generatePrivate(new PKCS8EncodedKeySpec(der))`, malformed DER or an incompatible OID can throw **`InvalidKeySpecException`**. Do not reach `Signature.verify` and treat that as just a negative signature case. Test key format validation separately.

**Separate two verification layers:** A key accepted by a parser **does not** prove the key is a *trusted key*. After import, you must still verify **who owns and is authorized to use the key**.

## 12. Designing a Tamper-Test Matrix

A practical matrix for **each curve/mode**:

| Category | Mutation applied to original input | Expected outcome |
| --- | --- | --- |
| Baseline | No bytes modified | Verify true |
| Message first byte | XOR bit `0x01` on first byte | Verify false |
| Message last byte | XOR bit `0x01` on last byte | Verify false |
| Empty/nonempty | Empty → `{0x01}` or vice versa | Verify false |
| Signature first byte | XOR bit `0x01` in signature | False or SignatureException |
| Signature last byte | XOR bit in signature | False or SignatureException |
| Truncated signature | Drop 1 byte | False or SignatureException |
| Appended signature | Append 1 byte | Rejected |
| Wrong public key | Another key on same curve | Verify false |
| Wrong curve | Ed448 key with Ed25519 verifier | InvalidKeyException or rejected |
| Wrong context | Alter one context byte | Verify false |
| Wrong prehash mode | Pure vs. ph | Rejected |
| Encoding difference | NFC vs. decomposed, LF vs. CRLF | Verify false if bytes differ |
| Wrong domain | `orders` vs. `refunds` | Verify false if domain is signed |
| Replay | Reuse valid message+signature on another transaction | **Protocol layer** must reject; do not expect `Signature.verify` false |

**Never assume mathematically that flipping any bit always produces a false return without an encoding error.** That is why "rejected" is used for signature tampering, whereas message mutations with valid bytes typically expect `verify=false`.

In test code, **copy the fixture before mutating**, assert length, and confirm the mutation actually changed bytes. Otherwise aliasing or accidental in-place mutation can invalidate the test.

## 13. Do Not Test by Signature Length Alone

Ed25519 signatures are 64 bytes and Ed448 signatures are 114 bytes in standard modes. Yet **correct length does not imply validity**:

- An attacker can send 64 random bytes; length matches, yet `Signature.verify` fails.
- A signature for the right curve but wrong message still fails.
- A signature for the right key/message but wrong context/mode still fails.
- A signature with 1 corrupted byte can keep the exact same length while being invalid.
- An old signature can be completely valid for an old message — **replay defense is not inside `Signature`**.

Early length checks to save resources and return clean format errors **can be helpful**, but must never replace cryptographic verification. When supporting multiple schemes, never infer the algorithm from length alone; **algorithm ID and key ID must be bound by a trusted protocol**.

## 14. Repeatable Tests and Runtime Environment

### Java version

`EdECPrivateKeySpec`, `EdECPublicKeySpec`, `EdECPoint`, `NamedParameterSpec.ED25519/ED448`, and `EdDSAParameterSpec` are stable parts of modern Java. `HexFormat` and `record` used in the example are stable API/language features targeting **Java 17**, so run:

~~~bash
javac --release 17 -encoding UTF-8 Rfc8032VectorDemo.java
java Rfc8032VectorDemo
~~~

**No preview flags needed**. On Java versions earlier than 17, you can replace `HexFormat` with a tested hex decoder and `record` with a regular class; that is merely a **demo code adjustment**, not because EdDSA became legacy.

### Provider

JCA uses a provider-based architecture: `Signature.getInstance("Ed25519")` or `KeyFactory.getInstance("Ed448")` can throw `NoSuchAlgorithmException` if the runtime/provider lacks support. In CI, explicitly check **JDK version, provider, and policy**, and **never silently fall back to a non-equivalent algorithm**.

### Test execution order

Organize into two groups:

1. Fast, deterministic **unit/KAT tests**: fixed vectors, no network, no production keys, clear pass/fail.
2. **Integration/interoperability tests**: run against real providers, serialized key/byte formats, and partner systems (or independent implementations) with managed test fixtures.

When changing provider or JDK, re-run **both KATs and the negative matrix**. Running only `sign+verify` on a single provider is insufficient to guarantee cross-party interoperability.

### Test logging

You may log **vector ID, algorithm, JDK/provider, expected/actual equality, outcome, and exception type**, while avoiding logging private keys, seeds, or private DER. Even **widely published RFC public test seeds** belong strictly in **test fixtures**, never mixed into prod configuration or real key logs.

## 15. Fail-Closed Error Handling

A verification function at an API boundary can classify results:

~~~java
public enum VerificationStatus {
    VALID,
    INVALID_SIGNATURE,
    MALFORMED_SIGNATURE,
    INVALID_KEY,
    CRYPTO_UNAVAILABLE
}
~~~

This is **illustrative code for an enum**, not a complete program outcome model covering every exception type. Depending on design, you might map:

- `verify(...) == true` → mathematically valid signature (still requires authorization/trust checks).
- `verify(...) == false` → INVALID_SIGNATURE.
- `SignatureException` from malformed signature structure → MALFORMED_SIGNATURE.
- `InvalidKeyException` → INVALID_KEY.
- `NoSuchAlgorithmException` or provider/configuration failure → CRYPTO_UNAVAILABLE.
- `InvalidKeySpecException` during key parsing → key import/format error, not a verified-and-failed signature.

**Fail-closed means:** accept only when every mandatory step succeeds, including parsing, algorithm/key trust policy, signature verification, and context/version/replay checks. **Never catch `Exception` and return success**, and never treat an exception as verification success.

For external inputs, bound data sizes, enforce maximum signature/key format limits, handle malformed payloads, and log safely; avoid returning detailed internal errors that leak sensitive information to attackers.

## 16. Common Mistakes When Using Standard Vectors

1. **Using a newly self-generated signature as the expected signature.** That is only a round-trip test, not an independent known-answer test.
2. **Using `KeyPairGenerator` to create a private key instead of the published seed.** The signature will differ from the vector and byte comparison becomes meaningless.
3. **Passing a raw public point into `X509EncodedKeySpec`.** Wrong format; RFC public vectors are raw Edwards points, not SubjectPublicKeyInfo DER.
4. **Passing a raw seed into `PKCS8EncodedKeySpec`.** Wrong format; use `EdECPrivateKeySpec` or valid PKCS#8 DER.
5. **Decoding a raw public key with `BigInteger(raw)`.** Wrong signedness/endianness/sign bit; decode per the RFC.
6. **Confusing an empty message with `new byte[]{0}`.** A 0-length message differs from a message containing byte `0x00`.
7. **Confusing hex `"72"` with the UTF-8 bytes of characters `'7'` and `'2'`.** RFC `72` is the single byte `0x72`.
8. **Confusing Ed25519 with Ed25519ctx/Ed25519ph.** Context/prehash belong to distinct modes and are not interchangeable.
9. **Confusing Ed448 with X448.** Ed448 is an EdDSA signature scheme; X448 is XDH key agreement.
10. **Asserting only happy-path verification without negative tests.** Misses tampering, wrong key, wrong context, or fail-open parser bugs.
11. **Requiring signature tampering tests to throw an exception.** Providers may legitimately return `false`; what matters is rejection.
12. **Catching broad `Exception` and treating tests as passing.** Can hide missing algorithms/providers or broken test setup.
13. **Mutating the original fixture via aliasing (`changed = original`).** Always `clone()`/copy before mutating.
14. **Assuming `verify=true` proves the message wasn't replayed.** Old signatures over old messages still verify; enforce nonce/sequence/timestamp per protocol.
15. **Ignoring Unicode normalization and serialization.** Two "identical-looking" JSON documents or strings can encode to different bytes.
16. **Treating a syntactically valid public key as proof of identity.** Bind keys to trusted identity/authorization.
17. **Using RFC test private seeds in production.** Those seeds are public knowledge; using them as real keys compromises signing authority.
18. **Checking lengths instead of cryptographic verification.** Correct length never proves a valid signature.
19. **Running Ed25519 KATs when production uses Ed448.** Every curve/mode requires its own vectors and tests.
20. **Failing to distinguish verification `false` from exceptions.** Important for operations and verifying proper fail-closed behavior.

## 17. CI/CD Checklist for Digital Signatures

| Question | Required check |
| --- | --- |
| Does signing match the chosen RFC? | KAT signing **expected signature bytes** and verifying **RFC signature** |
| Are both Ed25519 and Ed448 covered if both are supported? | Run vectors for each supported algorithm |
| Are multiple input lengths tested? | At least empty and non-empty, plus large inputs as needed |
| Are bytes produced from the right encoding? | Correct hex decoding; UTF-8/serialization per spec |
| Are all negative cases rejected? | Tampered message/signature, truncated, wrong key/context/algorithm |
| Are provider dependencies tracked? | Document supported JDK/provider and test on target environment |
| Is public key trust enforced? | Authenticated key registry/certificate/key ID or clear trust model |
| Do signature mode and context match? | Tests for pure/ctx/ph per protocol |
| Is multilingual data handled? | Test NFC/NFD, newlines, BOM, JSON canonicalization if applicable |
| Is replay protection enforced at the protocol layer? | Nonce/timestamp/sequence/idempotency policy |
| Are test keys isolated from production keys? | Prevent test seeds from entering production config |
| Are failures reported usefully without leaking keys? | Log vector ID/outcome/exception type, never secrets |
| Does upgrading JDK/provider require re-testing? | Re-run KAT + integration/negative regression |
| Is there comparison against an independent implementation? | Cross-provider/cross-language interoperability tests |

## 18. Practice Exercises and Passing Criteria

**Exercise 1 — Understanding RFC vectors.** Explain `Ed25519 TEST 1` with an empty message and `TEST 2` with message `72`. **Pass** when distinguishing a 0-byte message from single byte `0x72`, knowing Ed25519 signatures are 64 bytes.

**Exercise 2 — KAT signing.** Use `EdECPrivateKeySpec` from the public seed and sign with `Signature("Ed25519")`. **Pass** when `Arrays.equals(actual, expected) == true` for TEST 1 and TEST 2.

**Exercise 3 — Independent KAT verification.** Import the raw public key via `EdECPublicKeySpec` and verify the **RFC signature**, not a self-generated one. **Pass** when `verify == true` for both Ed25519 vectors.

**Exercise 4 — Ed448.** Run Ed448 Blank and 1-octet vectors. **Pass** when observing 57-byte private seeds/public keys, 114-byte signatures, and both KAT signing and verification pass.

**Exercise 5 — Mutation.** Keep the vector's expected signature while changing 1 message byte, flipping 1 signature bit, and truncating 1 signature byte. **Pass** when all cases are rejected and the difference between `false` and `SignatureException` is understood.

**Exercise 6 — Key mismatch.** Using key A's signature, verify with public key B on the same curve. **Pass** when verification rejects and you explain why an attacker-supplied public key proves no identity.

**Exercise 7 — Unicode.** Sign `"\u00e9"` and verify `"e\u0301"`. **Pass** when verification fails prior to protocol-defined canonicalization, and passes after both sides normalize to NFC.

**Exercise 8 — Context.** Sign with EdDSA context `orders-v1` and verify with `refunds-v1`. **Pass** when matching context returns `true`, mismatched context returns `false`, and context is not confused with prepending a message prefix.

**Exercise 9 — Raw vs. DER.** Distinguish `EdECPrivateKeySpec`/`EdECPublicKeySpec` from `PKCS8EncodedKeySpec`/`X509EncodedKeySpec`. **Pass** when recognizing that raw 32/57 bytes are not PKCS#8/X.509 DER.

**Exercise 10 — JSON API.** Sign an object with keys `a` and `b`, then change key order, whitespace, or number formatting. **Pass** when recognizing the need for a **serialized bytes contract** or canonicalization before asserting verification.

**Exercise 11 — Fail-closed.** Describe how an API returns distinct errors for `false`, malformed signatures, and unavailable providers. **Pass** when no error condition turns into authorization success.

**Exercise 12 — Replay.** Reuse a valid signature from an old request. **Pass** when explaining why `Signature.verify` can still return `true` while the protocol must inspect nonce/sequence/timestamp to reject duplicates.

## 19. Official Documentation and Current Standards

- [RFC 8032 — Section 7 Test Vectors for Ed25519 and Ed448](https://www.rfc-editor.org/rfc/rfc8032.html#section-7): source of **public known-answer vectors**, including `7.1` and `7.4` used verbatim in this lesson.
- [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, X448](https://www.rfc-editor.org/rfc/rfc8410.html): distinguishes raw keys from X.509/PKCS#8 formats, OIDs, and encodings.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA), JDK 15](https://openjdk.org/jeps/339): Ed25519/Ed448 support in JCA.
- [Oracle Java SE 25 — Signature](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): `initSign`, `initVerify`, `update`, `sign`, `verify`, distinguishing `false` from exceptions.
- [Oracle Java SE 25 — EdECPrivateKeySpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html) and [EdECPublicKeySpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html): key spec models for raw EdEC keys.
- [Oracle Java SE 25 — EdECPoint](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPoint.html): y-coordinate and x-parity information.
- [Oracle Java SE 25 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html) and [EdDSAParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html): curve, context, and prehash mode selection.
- [Oracle Java SE 25 — KeyFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html): importing/exporting keys by spec.
- [Oracle Java SE 25 — HexFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HexFormat.html): hex decoding used in Java 17+ examples.

**Key takeaway:** A trustworthy digital signature system must prove it **(1) generates signatures matching independent standard vectors**, **(2) verifies standard signatures**, and **(3) rejects alterations to messages, signatures, keys, contexts, and protocol bytes**. KATs protect algorithm correctness; negative tests protect rejection behavior; trust/authorization/replay checks protect **business semantics**. Never use public RFC seeds as real keys, and always define **the exact bytes being signed**.