# EdECPoint: Parity of x and the y-Coordinate in Java 15+

> **Parent topic: EdEC Keys.** Since Java 15 (JEP 339), the `java.security.spec.EdECPoint` API represents a public point used in EdDSA (such as Ed25519 and Ed448) with **two components**: a `BigInteger y` coordinate and a `boolean xOdd` flag indicating whether the `x` coordinate is **odd or even** in the finite field. This representation ties into RFC 8032's **point compression** technique, allowing public keys to be stored without storing both `x` and `y`.

This article focuses on APIs **still supported in modern Java**, uses Java 17+ programs, and highlights where encoding, point validity checking, and signature authentication are **three distinct tasks**.

## 1. What Do You Need to Understand and Be Able to Do?

After studying this lesson, you will be able to:

1. Explain why `EdECPoint` holds only `y` and **the parity of `x`**, rather than both full coordinates.
2. Properly use `new EdECPoint(boolean xOdd, BigInteger y)`, `isXOdd()`, and `getY()`.
3. Extract a point from `EdECPublicKey.getPoint()` and reconstruct a public key using `EdECPublicKeySpec`, `NamedParameterSpec`, and `KeyFactory`.
4. Understand little-endian byte ordering, the most significant bit of the final byte, and the difference between an Ed25519/Ed448 **raw compressed point** and **SubjectPublicKeyInfo (SPKI/X.509)**.
5. Convert back and forth between raw public-key bytes and `EdECPoint` while checking length, `y` range, and reserved bits.
6. Distinguish **a successfully constructed `EdECPoint` object**, **mathematically valid point data**, and **a public key trusted by the application**.
7. Avoid parity-bit mix-ups, confusing Ed25519 with X25519, signed `BigInteger` pitfalls, encoding mix-ups, or assuming `KeyFactory` always checks every invalid key case.

## 2. Points on an Edwards Curve Have Two Coordinates, Yet Public Encoding Needs Only One Plus One Bit

A point on an Edwards curve is mathematically represented as `(x, y)` over a finite field `F_p`, where `x` and `y` are elements from `0` to `p−1`. For Ed25519:

~~~text
p = 2^255 - 19

Twisted Edwards equation (illustrative):
    -x² + y² ≡ 1 + d·x²·y²  (mod p)

For a valid value of y:
    x² ≡ (y² - 1) / (d·y² + 1)  (mod p)
~~~

Division here means **multiplication by the modular inverse modulo `p`**, not ordinary integer division. Not every `y` yields a valid `x` solution. For a `y` with solutions, there are normally two roots `x` and `−x (mod p)`; choosing the parity identifies which root to use. The exception `x=0` has only one root; the parity bit of `x` must be `0`.

**Important:** `xOdd` is the **least significant bit of the canonical `x` value in the range `0 ≤ x < p`**:

- `false`: `x` is even, least significant bit equals `0`.
- `true`: `x` is odd, least significant bit equals `1`.
- This is **not the negative/positive sign** of a `BigInteger`.
- It is not the parity of `y`, nor does it mean `x > 0`.
- There is no `getX()` method on `EdECPoint`; full decompression requires curve arithmetic and an appropriate validator.

### 2.1. Why Is One Bit Enough When the Point Is Valid?

For a given `y`, the two roots `x` and `p−x` have opposite parity because `p` is an odd prime. Choosing the `xOdd` bit selects the root per RFC 8032 rules. If no root exists modulo `p`, it is **not a valid point**; if `x=0` while `xOdd=true`, there is also **no valid canonical decoding**.

`EdECPoint` stores the **API-level compressed representation** (parity + y); it **does not perform** decompression to give you `x`.

### 2.2. Comparison with `java.security.spec.ECPoint`

| Concept | `EdECPoint` | `ECPoint` |
| --- | --- | --- |
| Primary use | Edwards curves per RFC 8032/EdDSA | Weierstrass curves in traditional EC APIs |
| Data components | `boolean xOdd` + `BigInteger y` | `BigInteger x` + `BigInteger y` (and point at infinity representation) |
| Coordinate getters | `isXOdd()`, `getY()` | `getAffineX()`, `getAffineY()` |
| Accompanying params when making a key | `NamedParameterSpec.ED25519` / `ED448` | Appropriate `ECParameterSpec` |
| Directly interchangeable | **No** | **No** |

Do not cast `EdECPoint` to `ECPoint`, do not use `ECPublicKeySpec` for Ed25519/Ed448, and do not assume `EC`/`ECDSA` algorithms share the same types or encoding as `EdDSA`.

## 3. Current Java APIs Related to `EdECPoint`

### 3.1. The `EdECPoint` Class

Core declarations:

~~~java
// Java 15+; illustrative snippet, not a standalone program.
EdECPoint point = new EdECPoint(xOdd, y);

boolean odd = point.isXOdd();
BigInteger yValue = point.getY();
~~~

- The `EdECPoint(boolean xOdd, BigInteger y)` constructor stores the supplied values.
- `getY()` returns a `BigInteger`, which can be larger than `long`.
- `isXOdd()` returns the parity of `x`, not the entire `x` coordinate.
- If `y == null`, the constructor throws `NullPointerException`.
- **The constructor has no `curve` or `p` parameter.** Therefore, **simply constructing the object does not prove `y` lies in the Ed25519/Ed448 field or that the point can be decompressed**. JDK documentation notes that implementations **using** `EdECPoint` may reject `y` outside `[0,p)`.

### 3.2. Public Keys Carry `EdECPoint`

Using these APIs:

~~~java
// Illustrative snippet inside a method.
EdECPublicKey publicKey = (EdECPublicKey) pair.getPublic();
EdECPoint point = publicKey.getPoint();

// Curve/algorithm must come from trusted configuration:
NamedParameterSpec params = NamedParameterSpec.ED25519;
EdECPublicKeySpec spec = new EdECPublicKeySpec(params, point);

PublicKey reconstructed = KeyFactory.getInstance("Ed25519")
    .generatePublic(spec);
~~~

Class names:
- `java.security.interfaces.EdECPublicKey`: Edwards public key interface; `getPoint()` returns `EdECPoint`.
- `java.security.spec.EdECPublicKeySpec`: key specification consisting of `NamedParameterSpec` and `EdECPoint`.
- `java.security.spec.NamedParameterSpec.ED25519`, `NamedParameterSpec.ED448`: specify the curve/parameter set.
- `java.security.KeyFactory`: generates a `PublicKey` from a key spec via the provider.
- `java.security.Signature`: verifies signatures using an existing public key and an appropriate algorithm.

Some implementations might not supply an explicit `getParams()` on the public key (the API permits `null`). When the curve is a protocol requirement, select `NamedParameterSpec` **from controlled configuration** rather than inferring it from untrusted input.

### 3.3. Placing `EdECPoint` Alongside Other KeySpecs

| Component | What is it used for? | What it is NOT |
| --- | --- | --- |
| `EdECPoint` | Represents parity of `x` + coordinate `y` | A complete public key with algorithm/provenance |
| `EdECPublicKeySpec` | Combines curve and point to build a public key via `KeyFactory` | A trusted identity certificate |
| `EdECPublicKey` | Public key supplied by a provider | A private key |
| `X509EncodedKeySpec` | Byte container of **SubjectPublicKeyInfo DER**, to build a public key | A raw compressed 32/57-byte point |
| `EdECPrivateKeySpec` | Describes private key seed/params per EdEC API | A public point; should not be logged or exposed |
| `NamedParameterSpec` | Parameter name such as Ed25519/Ed448 | `y` data or a generic "key length" |

**Rule:** If code receives a **raw public key** of 32/57 bytes, do not pass it directly into `X509EncodedKeySpec`; that format requires a complete SPKI DER structure. Conversely, `PublicKey.getEncoded()` typically returns SPKI DER rather than a raw compressed point.

## 4. Example 1 — Extract `EdECPoint` from a Newly Generated Key, Rebuild Key, and Verify

The program generates a key pair for both Ed25519 and Ed448, extracts `EdECPoint` from the public key, constructs `EdECPublicKeySpec`, reconstructs the public key, and verifies a signature on the same data.

**File `EdECPointRoundTripDemo.java` — standalone Java 17+ program:**

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.interfaces.EdECPublicKey;
import java.security.spec.EdECPoint;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class EdECPointRoundTripDemo {
    static void run(String algorithm, NamedParameterSpec params)
            throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance(algorithm)
                .generateKeyPair();
        EdECPublicKey original = (EdECPublicKey) pair.getPublic();
        EdECPoint point = original.getPoint();
        EdECPoint rebuiltPoint =
                new EdECPoint(point.isXOdd(), point.getY());
        PublicKey rebuilt = KeyFactory.getInstance(algorithm)
                .generatePublic(new EdECPublicKeySpec(params, rebuiltPoint));

        byte[] message = "EdEC point round trip"
                .getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(rebuilt);
        verifier.update(message);

        System.out.println(algorithm + ".pointParityPreserved=" +
                (point.isXOdd() == rebuiltPoint.isXOdd()));
        System.out.println(algorithm + ".pointYPreserved=" +
                point.getY().equals(rebuiltPoint.getY()));
        System.out.println(algorithm + ".yNonnegative=" +
                (point.getY().compareTo(BigInteger.ZERO) >= 0));
        System.out.println(algorithm + ".spkiEqual=" +
                Arrays.equals(original.getEncoded(), rebuilt.getEncoded()));
        System.out.println(algorithm + ".signatureVerified=" +
                verifier.verify(signature));
    }

    public static void main(String[] args) throws Exception {
        run("Ed25519", NamedParameterSpec.ED25519);
        run("Ed448", NamedParameterSpec.ED448);
    }
}
~~~

**Compile and run:**

~~~bash
javac --release 17 -encoding UTF-8 EdECPointRoundTripDemo.java
java EdECPointRoundTripDemo
~~~

**Verified stdout on OpenJDK/JDK 24:**

~~~text
Ed25519.pointParityPreserved=true
Ed25519.pointYPreserved=true
Ed25519.yNonnegative=true
Ed25519.spkiEqual=true
Ed25519.signatureVerified=true
Ed448.pointParityPreserved=true
Ed448.pointYPreserved=true
Ed448.yNonnegative=true
Ed448.spkiEqual=true
Ed448.signatureVerified=true
~~~

Results:
- `pointParityPreserved=true` and `pointYPreserved=true` show that extracting `(xOdd, y)` and creating a new `EdECPoint` preserves point data.
- `spkiEqual=true` in the tested provider shows that both public keys serialize to identical SPKI DER. This is a consequence of **two public keys sharing the same curve and point**; with other providers, encoding exposure may depend on `getEncoded()` support, so do not treat `SPKI byte equality` as the definition of all key identities.
- `signatureVerified=true` proves the provider properly reconstructs the public key and uses it to verify a signature from the matching private key.

**Do not print `point.isXOdd()` of a random key as a fixed stdout expectation**: it can be `true` or `false` on each key generation run. The test compares parity before and after, keeping output deterministic.

**Do not leak the private key:** `pair.getPrivate()` stays within the demo's internal signing step. In real systems, protect private keys; never put private key `getEncoded()` into logs, worksheets, source code, or messages sent to recipients.

## 5. Raw Compressed Encoding per RFC 8032: Where Does Parity Live?

RFC 8032 defines how to encode a public point `(x,y)` using the **`y` coordinate in little-endian**, then placing the least significant bit of `x` into the **most significant bit of the last octet**. That final bit is precisely the `xOdd` boolean data.

### 5.1. Ed25519 and Ed448 Table

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| Field prime `p` | `2^255 − 19` | `2^448 − 2^224 − 1` |
| Raw compressed point length | **32 bytes** | **57 bytes** |
| `y` value portion | Up to 255 bits (`0 ≤ y < p`) | Up to 448 bits (`0 ≤ y < p`) |
| Byte order of `y` | Little-endian | Little-endian |
| Parity bit of `x` | Bit 7 of byte **32** (index `31`) | Bit 7 of byte **57** (index `56`) |
| Reserved bits in final octet | Remaining 7 low bits belong to `y` | **7 low bits of byte index 56 must equal 0** |
| Typical `PublicKey.getEncoded()` format | DER SPKI, **different from** 32 raw bytes | DER SPKI, **different from** 57 raw bytes |
| EdDSA signature (not public key) | 64 bytes | 114 bytes |

**Easy pitfall:** Ed448 uses **57 bytes** because the format reserves **one parity bit** after the `y` portion; however, `y` itself is still a number below `2^448`, fitting in 56 bytes. Byte index `56` must be `0x00` or `0x80` for a canonical public key.

### 5.2. Visualizing the Parity Bit

~~~text
Ed25519: raw[0] ... raw[30] raw[31]
                                 |
                             bit 7 = xOdd
                         bit 0..6 = upper part of y

Ed448:   raw[0] ... raw[55] raw[56]
                                 |
                             bit 7 = xOdd
                         bit 0..6 = 0 (reserved)

Both:    y is read from the bytes in little-endian order.
~~~

In Java:
- `(raw[raw.length - 1] & 0x80) != 0` reads the parity.
- `raw[last] &= 0x7F` clears the parity bit before decoding `y`.
- For Ed448, data with any bit in `raw[56] & 0x7F` set to `1` must be rejected.
- `new BigInteger(1, bigEndianYBytes)` reads non-negative `y` after reversing byte order from little-endian to big-endian.

Do not construct a `BigInteger` directly with `new BigInteger(raw)`: that constructor uses **signed, big-endian two's complement**, not RFC 8032's unsigned little-endian. A raw point with parity bit `1` can easily be misinterpreted as a negative number if handled incorrectly.

### 5.3. Why Is `isXOdd()` Not the Negative Sign of `y`?

The parity of `x` is placed in **one bit of the final octet of `y`'s encoding**, yet once extracted it must be stored in a **separate boolean variable**. It says nothing about whether `y` is odd or even. Two `EdECPoint` instances can have the same `y` and different `xOdd`, corresponding to two opposite `x` roots when the point is valid.

Therefore, the following operations **make no sense**:

~~~java
// Illustrating WRONG logic, not a complete program.
boolean xOdd = y.testBit(0);    // Reading bit 0 of y, not x!
boolean xOdd2 = y.signum() < 0;  // Reading BigInteger sign, not x!
~~~

The right approach is to extract parity from the last byte of the **raw compressed encoding**, or from the `EdECPoint.isXOdd()` API if you already have the object.

## 6. Example 2 — Encoding/Decoding Compressed Points, Checking with an RFC Vector

This example demonstrates:
1. `decode(curve, raw)`: checks length, extracts parity, checks Ed448 reserved bits, reverses endianness, reads `y` and checks `0 ≤ y < p`; creates `EdECPoint`.
2. `encode(curve, point)`: checks `y` is in the field, writes little-endian bytes, and sets parity in the most significant bit of the final byte.
3. Uses an **RFC 8032 Ed25519 public key and signature** to verify a standard test vector with an **empty message** (no private key needed).
4. Generates an Ed448 key pair, encodes/decodes the raw public key, builds a `PublicKey` from the point, and verifies a signature.
5. Demonstrates that the decoder rejects `y = p` (non-canonical) and Ed448 final octets with reserved bits set.

**Important limitation:** The code checks *encoding structure* and *`y` range*; it **does not solve the curve equation itself, check subgroup membership, or replace a signature verifier**. For untrusted input, use crypto APIs/providers and protocols with proper validation, rather than treating `new EdECPoint(...)` as an "authenticated public key."

### 6.1. Standalone Java 17+ Code — `EdECCompressedPointDemo.java`

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.EdECPoint;
import java.security.spec.EdECPublicKeySpec;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;

public class EdECCompressedPointDemo {
    static BigInteger prime(String curve) {
        return switch (curve) {
            case "Ed25519" -> BigInteger.ONE.shiftLeft(255)
                    .subtract(BigInteger.valueOf(19));
            case "Ed448" -> BigInteger.ONE.shiftLeft(448)
                    .subtract(BigInteger.ONE.shiftLeft(224))
                    .subtract(BigInteger.ONE);
            default -> throw new IllegalArgumentException("Unsupported curve");
        };
    }

    static int size(String curve) {
        return switch (curve) {
            case "Ed25519" -> 32;
            case "Ed448" -> 57;
            default -> throw new IllegalArgumentException("Unsupported curve");
        };
    }

    static EdECPoint decode(String curve, byte[] raw) {
        int n = size(curve);
        if (raw.length != n) {
            throw new IllegalArgumentException("Wrong raw point length");
        }
        byte[] work = raw.clone();
        boolean xOdd = (work[n - 1] & 0x80) != 0;
        work[n - 1] &= 0x7f;

        if (curve.equals("Ed448") && work[n - 1] != 0) {
            throw new IllegalArgumentException("Ed448 unused bits set");
        }

        byte[] bigEndian = new byte[n];
        for (int i = 0; i < n; i++) {
            bigEndian[n - 1 - i] = work[i];
        }

        BigInteger y = new BigInteger(1, bigEndian);
        if (y.compareTo(prime(curve)) >= 0) {
            throw new IllegalArgumentException("Non-canonical y");
        }
        return new EdECPoint(xOdd, y);
    }

    static byte[] encode(String curve, EdECPoint point) {
        int n = size(curve);
        BigInteger y = point.getY();
        if (y.signum() < 0 || y.compareTo(prime(curve)) >= 0) {
            throw new IllegalArgumentException("y out of field");
        }

        byte[] bigEndian = y.toByteArray();
        byte[] raw = new byte[n];
        for (int i = 0; i < n && i < bigEndian.length; i++) {
            raw[i] = bigEndian[bigEndian.length - 1 - i];
        }

        if (point.isXOdd()) {
            raw[n - 1] |= (byte) 0x80;
        }
        return raw;
    }

    static void testEd25519Vector() throws Exception {
        byte[] raw = HexFormat.of().parseHex(
            "d75a980182b10ab7d54bfed3c964073" +
            "a0ee172f3daa62325af021a68f707511a");
        byte[] signature = HexFormat.of().parseHex(
            "e5564300c360ac729086e2cc806e828a" +
            "84877f1eb8e5d974d873e06522490155" +
            "5fb8821590a33bacc61e39701cf9b46b" +
            "d25bf5f0595bbe24655141438e7a100b");

        EdECPoint point = decode("Ed25519", raw);
        PublicKey key = KeyFactory.getInstance("Ed25519").generatePublic(
            new EdECPublicKeySpec(NamedParameterSpec.ED25519, point));

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(new byte[0]);

        System.out.println("ed25519.rawBytes=" + raw.length);
        System.out.println("ed25519.xOdd=" + point.isXOdd());
        System.out.println("ed25519.yInField=" +
                (point.getY().signum() >= 0 &&
                 point.getY().compareTo(prime("Ed25519")) < 0));
        System.out.println("ed25519.rawReencodedEqual=" +
                Arrays.equals(raw, encode("Ed25519", point)));
        System.out.println("ed25519.rfc8032SignatureValid=" +
                verifier.verify(signature));
        System.out.println("ed25519.spkiBytes=" + key.getEncoded().length);

        byte[] noncanonical = encode("Ed25519",
                new EdECPoint(false,
                    prime("Ed25519").subtract(BigInteger.ONE)));
        noncanonical[0]++;
        try {
            decode("Ed25519", noncanonical);
            System.out.println("ed25519.noncanonicalRejected=false");
        } catch (IllegalArgumentException expected) {
            System.out.println("ed25519.noncanonicalRejected=true");
        }
    }

    static void testEd448RoundTrip() throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed448").generateKeyPair();
        java.security.interfaces.EdECPublicKey key =
                (java.security.interfaces.EdECPublicKey) pair.getPublic();

        byte[] raw = encode("Ed448", key.getPoint());
        EdECPoint decoded = decode("Ed448", raw);
        PublicKey rebuilt = KeyFactory.getInstance("Ed448").generatePublic(
                new EdECPublicKeySpec(NamedParameterSpec.ED448, decoded));

        byte[] message = "Ed448 raw point encoding"
                .getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("Ed448");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] sig = signer.sign();

        Signature verifier = Signature.getInstance("Ed448");
        verifier.initVerify(rebuilt);
        verifier.update(message);

        System.out.println("ed448.rawBytes=" + raw.length);
        System.out.println("ed448.lastByteOnlySignBit=" +
                ((raw[56] & 0x7f) == 0));
        System.out.println("ed448.sameY=" +
                key.getPoint().getY().equals(decoded.getY()));
        System.out.println("ed448.sameParity=" +
                (key.getPoint().isXOdd() == decoded.isXOdd()));
        System.out.println("ed448.signatureValid=" +
                verifier.verify(sig));
        System.out.println("ed448.spkiBytes=" +
                rebuilt.getEncoded().length);

        byte[] bad = raw.clone();
        bad[56] |= 0x01;
        try {
            decode("Ed448", bad);
            System.out.println("ed448.unusedBitsRejected=false");
        } catch (IllegalArgumentException expected) {
            System.out.println("ed448.unusedBitsRejected=true");
        }
    }

    public static void main(String[] args) throws Exception {
        testEd25519Vector();
        testEd448RoundTrip();
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 EdECCompressedPointDemo.java
java EdECCompressedPointDemo
~~~

**Exact stdout verified with JDK 24 and default provider:**

~~~text
ed25519.rawBytes=32
ed25519.xOdd=false
ed25519.yInField=true
ed25519.rawReencodedEqual=true
ed25519.rfc8032SignatureValid=true
ed25519.spkiBytes=44
ed25519.noncanonicalRejected=true
ed448.rawBytes=57
ed448.lastByteOnlySignBit=true
ed448.sameY=true
ed448.sameParity=true
ed448.signatureValid=true
ed448.spkiBytes=69
ed448.unusedBitsRejected=true
~~~

### 6.2. Why Do These Results Matter?

**Ed25519 test vector:** The RFC 8032 raw public key in the example is `32 bytes` long. The final byte is `0x1a`, whose most significant bit is `0`, so `xOdd=false`. The 64-byte RFC signature over the **empty message** is successfully verified by `Signature("Ed25519")` using the public key reconstructed from `EdECPoint`. This checks against an independent standard source, not just a key pair generated by the demo itself.

**Canonical `y` check:** `p255 = 2^255−19`. The decoder rejects `y ≥ p255`. Starting from `y=p255−1`, incrementing the lowest byte produces `y=p255` (`noncanonical` in the example), and the decoder intentionally throws an error. Never silently reduce non-canonical data `mod p` and treat it as a valid standard public key.

**Ed448:** A raw point must be `57 bytes`, where `raw[56] & 0x7f == 0`. The decoder rejects a final byte whose lower bits are nonzero. A key reconstructed from `EdECPoint` still verifies signatures from the matching private key.

**SPKI differs from raw:** `key.getEncoded().length` is `44` bytes for Ed25519 and `69` bytes for Ed448 on the tested provider. This is **DER SPKI** containing the algorithm descriptor and a BIT STRING holding the raw point. Do not assume `getEncoded()` is always non-`null` across all providers; verify the format returned by the provider and the protocol contract. In standard Java/JDK, RFC 8410 defines SPKI for EdDSA.

### 6.3. Three Things the Codec Does Not Do

The `decode()` function in the example checks only:
1. Length and unused bits.
2. `0 ≤ y < p`, i.e., canonical encoding for `y`.
3. Extracting the `xOdd` parity bit into `EdECPoint`.

It does **not** prove:
- That `(xOdd,y)` actually has a valid `x` solution on the curve equation.
- That the point has an order/subgroup satisfying the security rules of the signature protocol.
- That the public key belongs to a signer with a trusted identity or authorization.

Those responsibilities must be handled by the crypto engine/provider and application trust policy. **Do not replace `Signature.verify()` with `decode()`.**

### 6.4. Do Not Confuse Endianness and Signed Numbers

Raw bytes are defined in **little-endian**. In Java, `BigInteger.toByteArray()` instead produces **two's-complement big-endian**, potentially with a leading `0x00` byte to ensure a positive number. Therefore:
- **Decode:** Clone raw, strip parity, reverse endianness, use `new BigInteger(1, bigEndian)`.
- **Encode:** Check range, call `BigInteger.toByteArray()`, copy in reverse from the last byte into raw little-endian, zero-pad to 32/57 bytes, set parity bit.
- Do not use `toByteArray()` directly as a raw EdDSA public key.
- Do not arbitrarily truncate or pad bytes if the protocol mandates exact `32` or `57` bytes.

## 7. Validation Boundaries: `EdECPoint` Is a Data Holder, Not a Validity Certificate

### 7.1. Constructor Does Not Know `p` of Ed25519/Ed448

`new EdECPoint(xOdd, y)` accepts `BigInteger y` yet **does not accept `NamedParameterSpec`**. The same integer `y` can be valid for one curve and invalid for another. According to the Javadoc, implementations consuming the object may reject numbers outside `[0,p)`; when validation occurs is not necessarily at object construction time.

For Ed25519 points:
- `p = 2^255−19`; `y=p` is outside the field.
- The identity point has `(x,y)=(0,1)`. When `y=1`, `x=0` and **parity must be even**; `EdECPoint(true, 1)` is merely a holder carrying data inconsistent with RFC rules.
- Some `y` values lie within range yet have no `x` root on the curve; range checking alone is insufficient.
- Some points lie on the curve yet protocol verification requires additional subgroup/order checks.

### 7.2. Example 3 — Object Still Constructs with Invalid Data

**File `EdECPointValidationBoundaryDemo.java` — runs on Java 17+:**

~~~java
import java.math.BigInteger;
import java.security.spec.EdECPoint;

public class EdECPointValidationBoundaryDemo {
    public static void main(String[] args) {
        BigInteger p255 = BigInteger.ONE.shiftLeft(255)
                .subtract(BigInteger.valueOf(19));

        EdECPoint notCanonical =
                new EdECPoint(false, p255);
        EdECPoint inconsistentParity =
                new EdECPoint(true, BigInteger.ONE);

        System.out.println("holderAcceptsYEqualsP=" +
                notCanonical.getY().equals(p255));
        System.out.println("holderAcceptsOddAtYOne=" +
                inconsistentParity.isXOdd());

        try {
            new EdECPoint(false, null);
            System.out.println("nullYRejected=false");
        } catch (NullPointerException expected) {
            System.out.println("nullYRejected=true");
        }

        EdECPoint otherParity = new EdECPoint(
                !inconsistentParity.isXOdd(),
                inconsistentParity.getY());
        System.out.println("sameYDifferentParity=" +
                (otherParity.getY().equals(inconsistentParity.getY())
                && otherParity.isXOdd() != inconsistentParity.isXOdd()));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 EdECPointValidationBoundaryDemo.java
java EdECPointValidationBoundaryDemo
~~~

**Stdout:**

~~~text
holderAcceptsYEqualsP=true
holderAcceptsOddAtYOne=true
nullYRejected=true
sameYDifferentParity=true
~~~

Analysis:
- `holderAcceptsYEqualsP=true` does **not** mean `y=p` is valid on Ed25519; it only means the `EdECPoint` constructor stored that number.
- `holderAcceptsOddAtYOne=true` does **not** prove `(xOdd=true,y=1)` has a valid Ed25519 point (for the identity point, `x=0`, so parity must be `false`).
- `nullYRejected=true` is the argument check documented by the Javadoc.
- `sameYDifferentParity=true` reminds you that `getY()` can be identical across two objects while their `isXOdd()` flags differ. Never compare keys using only `y`.

**Provider note:** In JDK/crypto providers, `KeyFactory.generatePublic()` may accept a structural key spec and only catch issues during init/verify, or throw an exception early. **Do not rely on a specific provider exception ordering or class to assume an invalid public point was accepted.** Software processing untrusted input must enforce the protocol's validation contract and use vetted crypto implementations.

## 8. Is the Parity of `x` Equivalent to the Sign of the `x` Root?

In the finite field `F_p`, "positive/negative" does not behave like real numbers. The two roots of `x²` are `x` and `−x mod p`; RFC 8032 uses the **least significant bit of the canonical representation of `x`** to choose. Because `p` is odd, opposite roots have opposite parity (except `x=0`).

Therefore:
- `xOdd=true` means the canonical integer `x` is **odd**, not a negative `x` coordinate in ordinary integers.
- Do not derive `x` as `BigInteger x = point.isXOdd() ? BigInteger.ONE : BigInteger.ZERO`; that is not decompression.
- Do not take `point.getY().testBit(0)` and treat it as `xOdd`. `y` has its own parity and does not encode `x`'s parity in its low bit.
- Even after choosing a root by parity, the crypto algorithm's checks that "the point exists, lies on the curve, and satisfies subgroup rules" must still apply.
- You do not need to and **should not** write decompression on the production path just to verify signatures: use `Signature`/an appropriate provider.

A signature-verifying key cannot be validated by inspecting `xOdd` or `y` in isolation. It is simply public data forming a point.

## 9. Selecting the Right Curve: Ed25519 Differs from Ed448 and Also Differs from X25519

### 9.1. Ed25519 and Ed448

`EdECPoint` does not know the curve because its constructor has no `NamedParameterSpec` parameter. When constructing a public key, you must pair it with:
- Ed25519: `new EdECPublicKeySpec(NamedParameterSpec.ED25519, point)`.
- Ed448: `new EdECPublicKeySpec(NamedParameterSpec.ED448, point)`.

You cannot take raw 32-byte Ed25519 data and interpret it as Ed448: lengths, fields, and curves differ. There is no rule that "same `xOdd` and `y` means the same key."

### 9.2. Ed25519 Is Not X25519

Ed25519/Ed448 are **EdDSA signature algorithms**. X25519/X448 are typically used for **key agreement** (XDH); they do not use `EdECPoint`/`EdECPublicKeySpec` and do not share the same public key/protocol format.

| Topic | Ed25519/Ed448 | X25519/X448 |
| --- | --- | --- |
| Common task | Digital signatures | Key agreement |
| Public point in API | `EdECPoint` (y + x parity) | `XECPublicKey`, `XECPublicKeySpec` (u coordinate) |
| KeyFactory | `"Ed25519"` / `"Ed448"` | `"X25519"` / `"X448"` |
| Signature | `Signature.getInstance("Ed25519"/"Ed448")` | Not an EdDSA Signature |

Mathematically related curve names do not make keys/bytes safely interchangeable. Convert keys across algorithms only when a separately evaluated protocol and method exist, **never by changing the algorithm name**.

## 10. Raw Public Keys and SPKI/X.509 Are Not the Same Data Layer

A call:

~~~java
// Illustrative snippet inside a method.
byte[] encoded = publicKey.getEncoded();
~~~

typically returns **DER SubjectPublicKeyInfo** (`X.509`) on common providers. RFC 8410 specifies Ed25519/Ed448 SPKI consists of:
- Algorithm and OID: Ed25519 `1.3.101.112`; Ed448 `1.3.101.113`.
- A BIT STRING containing the raw compressed public point.
- AlgorithmIdentifier parameters **absent** per RFC 8410.

Therefore:
- **Raw Ed25519 point:** 32 bytes, high bit of last byte is parity of `x`.
- **Raw Ed448 point:** 57 bytes, last byte holds only the high parity bit with 7 low bits zero.
- **SPKI Ed25519:** DER structure wrapping the raw point, 44 bytes in the demo.
- **SPKI Ed448:** DER structure wrapping the raw point, 69 bytes in the demo.

**Do not blindly slice the "last 32 bytes" or "last 57 bytes" of an unverified DER SPKI** to use as a key. If the input data is SPKI, use `KeyFactory.getInstance(curve).generatePublic(new X509EncodedKeySpec(spkiBytes))` to parse the standard structure properly; if it is raw bytes, decode per an explicit protocol and construct `EdECPublicKeySpec` or use a dedicated library API.

Confusing the two formats can trigger `InvalidKeySpecException`, wrong-algorithm errors, silently misinterpreted input in custom parsers, or interoperability failures. **Never** accept input merely because its length or bit pattern resembles a valid key.

## 11. Validating Untrusted Data: Layers of Protection Needed

When receiving a raw public key from the network/file, there are at least four validation layers:

### 11.1. Layer 1 — Wire Format

- Is the curve known from **permitted** protocol/metadata, preventing attacker downgrade?
- Is the raw length exactly `32` (Ed25519) or `57` (Ed448)?
- For Ed448, are the reserved bits in the final byte equal to 0?
- Is little-endian `y` read unsigned and canonical `0 ≤ y < p`?
- Are payload/size limits enforced? Do not parse arbitrarily oversized objects.

### 11.2. Layer 2 — Mathematical and Crypto Protocol Validity

- Does the point actually lie on the curve?
- Does the parity match the `x` root?
- Are subgroup/small-order/canonical point encoding rules checked?
- Does the provider support and enforce key/signature checks matching the application's standard?

The **`EdECPoint` constructor** provides none of these guarantees. `EdECPublicKeySpec` itself is also just a data holder. On the signature verification path, rely on a trusted crypto implementation with proper protocol validation.

### 11.3. Layer 3 — Binding the Public Key to an Identity

Even a valid Ed25519 point and valid signature **do not prove** that the public key belongs to the signer claimed by the request. The public key must come from a trusted registry/pin/valid PKIX certificate chain per the application. Never construct a trust anchor from the raw key supplied by the request itself.

### 11.4. Layer 4 — Context, Authorization, and Replay

The application still needs to check:
- That the signature covers the **exact bytes** and expected algorithm.
- That audience/protocol version/action/resource/expiry/nonce satisfy accepted policy.
- That the trusted signer is authorized for this action/resource.
- Replay protection, rotation, and key revocation per system requirements.

`EdECPoint` only helps **represent a public key point**. It does not by itself become a complete security system.

## 12. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `xOdd` is whether `y` is odd/even | Reconstructs wrong point, verification fails | Read from high bit of last raw byte or `isXOdd()` |
| Thinking `xOdd` means "negative `x`" as a signed integer | Misunderstands finite-field encoding | It is the least significant bit of canonical `x` in `F_p` |
| Passing `BigInteger.valueOf(-1)` as `y` | Value is outside `[0,p)` | Check `signum() >= 0` and `compareTo(p) < 0` |
| Using `new BigInteger(raw)` directly | Wrong endianness and can become negative | Strip parity, reverse little-endian, `new BigInteger(1, bigEndian)` |
| Using `toByteArray()` directly as raw key | Big-endian, signed, and variable length | Convert to little-endian exact `32`/`57` bytes, zero-pad |
| Thinking an Ed25519 point is 31 bytes because "only y" | Forgets parity and field width | Raw public key is fixed at **32 bytes** |
| Thinking an Ed448 point is 56 bytes | Missing final byte carrying parity | Raw public key is fixed at **57 bytes** |
| Failing to check Ed448's 7 reserved bits | Accepts non-canonical encoding | Require `(raw[56] & 0x7f) == 0` |
| Allowing `y=p` through decoder | Breaks canonicality | Reject `y ≥ p`; do not silently reduce `mod p` |
| Setting `xOdd` and assuming validity | `x=0` cannot have odd parity; `y` might have no root | Validate per RFC/crypto provider |
| Using `ECPoint`/`ECPublicKeySpec` | Confuses Weierstrass and Edwards APIs | Use `EdECPoint`/`EdECPublicKeySpec` |
| Using `X25519` instead of `Ed25519` | Confuses key agreement and signatures | Choose exact algorithm from trusted config |
| Passing raw bytes into `X509EncodedKeySpec` | Not SPKI DER | Use `EdECPublicKeySpec` for point or supply valid SPKI |
| Thinking `PublicKey.getEncoded()` is raw point | Confuses 44/69 bytes with 32/57 bytes | Check `X.509`/SPKI format, parse DER properly |
| Thinking `new EdECPoint(...)` checks the curve | Having an object doesn't prove valid key | Verify separately per crypto protocol/provider |
| Trusting a key because it signed a message | Attackers can sign with keys they generated | Key must be identity-bound via trusted source |
| Printing private key seed to debug point | Exposes signing key | Log only public data per policy |

## 13. Exercises with Answers

**Exercise 1 — Parity or sign?**  
An `EdECPoint` has `getY() = BigInteger.valueOf(42)` and `isXOdd() = true`. Can we conclude `x = -42` or that `y` is odd?

**Answer:** No. `xOdd=true` is only the parity of the `x` root, not the value/negativity of `x` or parity of `y`. `y=42` is even. From this data pair alone, it is also not proven to be a valid point on the curve.

**Exercise 2 — Splitting the final byte of Ed25519.**  
A raw public point is 32 bytes long, and its final byte is `0x9A`. What is the parity of `x`, and what is the upper `y` portion in the final byte?

**Answer:** `0x9A & 0x80 != 0`, so `xOdd=true`. The remaining `0x9A & 0x7F = 0x1A` belongs to `y`. All 32 bytes must be decoded in little-endian to obtain `y`.

**Exercise 3 — Splitting the final byte of Ed448.**  
Byte index `56` of a raw Ed448 public key is `0x81`. Is it valid for canonical format?

**Answer:** No. The parity bit is `1`, yet the low bit `0x01` in the reserved region must be `0`. A value like `0x80` has the right final-byte shape; the entire point still requires further validation.

**Exercise 4 — Reading `y` with `BigInteger`.**  
Why is `new BigInteger(raw)` not the right way to read `y` from raw Ed25519?

**Answer:** `BigInteger(byte[])` reads signed big-endian; raw uses little-endian and contains a parity bit not belonging to `y`. You must strip the parity bit, reverse byte order, and use `new BigInteger(1, bigEndian)`.

**Exercise 5 — Holder vs validation.**  
`new EdECPoint(false, p255)` succeeds in creating an object. Can it be used as a valid Ed25519 public key?

**Answer:** No. `y=p255` exceeds the `[0,p255)` domain; the constructor does not prove validity. A compliant decoder must reject non-canonical values.

**Exercise 6 — Getting a key from a point.**  
Which three components/APIs are needed to turn an `EdECPoint` into an Ed25519 public key for JCA?

**Answer:** Combine `NamedParameterSpec.ED25519` with `EdECPublicKeySpec`, then `KeyFactory.getInstance("Ed25519").generatePublic(spec)`. Handle key spec/provider errors and authenticate the data source.

**Exercise 7 — Raw vs SPKI.**  
Why can an Ed25519 DER SPKI be 44 bytes long while a raw Ed25519 point is only 32 bytes?

**Answer:** SPKI additionally contains ASN.1 structure, algorithm identifier/OID, and BIT STRING. The raw compressed point inside is 32 bytes; the two formats are not interchangeable.

**Exercise 8 — Flipped parity.**  
Two points have the same `y` yet different `xOdd`. Can they be treated as the same public key because "y is the same"?

**Answer:** No. Parity selects the `x` root; for valid points (aside from special cases), flipping parity selects a different point. Equality/identity checks must consider the curve and parity as well, not just `y`.

**Exercise 9 — Does a valid signature make a key trustworthy?**  
An attacker sends a self-generated Ed25519 raw public key along with a valid signature over a message they chose. Should the server trust them as an internal service?

**Answer:** No. You must bind the public key to an identity from a trust registry/PKIX and check separate policies. `EdECPoint` only helps read the representation of a public key.

**Exercise 10 — JDK compatibility.**  
Why does the example use `HexFormat.of()` and compile with `--release 17` even though `EdECPoint` appeared in Java 15?

**Answer:** `HexFormat` is an API from Java 17. This article intentionally uses Java 17+ for modern standalone code; `EdECPoint`, `EdECPublicKeySpec`, and the Ed25519/Ed448 constants have existed since Java 15 and remain supported.

## 14. Core Summary

- **`EdECPoint = (xOdd, y)`**: `y` is a `BigInteger` in the finite field; `xOdd` is the parity (least significant bit) of `x`, **not** the negative/positive sign or parity of `y`.
- **No `getX()`:** The `x` coordinate is derived when decompressing the point using the curve and parity bit; `EdECPoint` does not decompress itself or guarantee a valid point.
- **Ed25519 raw point = 32 bytes; Ed448 = 57 bytes**, little-endian `y` with parity in the highest bit of the final byte. Ed448 requires the 7 low bits of the final byte to be 0.
- **Use the right Java APIs:** `EdECPublicKey.getPoint()`, `EdECPublicKeySpec(NamedParameterSpec, EdECPoint)`, `KeyFactory`. Do not misuse EC/XEC APIs.
- **Distinguish formats:** A raw compressed point is not SPKI/X.509 DER from `PublicKey.getEncoded()`.
- **Do not treat the holder as validation:** The constructor accepts non-canonical `y` data; validate format/range/curve/protocol, then verify signatures with a trusted provider.
- **Do not confuse a valid key with a trusted key:** Identity and authorization must come from a separate trust policy.

## Current References

- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA), Java 15](https://openjdk.org/jeps/339)
- [Java SE 25 — `EdECPoint` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPoint.html)
- [Java SE 25 — `EdECPublicKeySpec` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html)
- [Java SE 25 — `EdECPublicKey` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/interfaces/EdECPublicKey.html)
- [Java SE 25 — `NamedParameterSpec`: ED25519, ED448](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html)
- [Java SE 25 — `KeyFactory` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyFactory.html)
- [RFC 8032 — EdDSA, Ed25519/Ed448 point encoding/decoding](https://www.rfc-editor.org/rfc/rfc8032)
- [RFC 8410 — Algorithm identifiers and SubjectPublicKeyInfo for Ed25519/Ed448](https://www.rfc-editor.org/rfc/rfc8410)