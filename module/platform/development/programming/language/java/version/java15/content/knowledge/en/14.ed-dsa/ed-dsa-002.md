# EdDSA per RFC 8032 — Ed25519, Ed448, and Java 15+ APIs

## 1. What Is EdDSA and What Is It Used For?

**EdDSA (Edwards-curve Digital Signature Algorithm)** is a family of **asymmetric digital signature** algorithms specified in **RFC 8032 (2017)**. Java 15 added EdDSA support to the Java Cryptography Architecture (JCA) through **JEP 339**. These algorithms and APIs **remain actively used in modern Java**, and are neither preview nor legacy features.

An application uses EdDSA to:

1. Generate a key pair: a **private key** for signing and a **public key** for verifying signatures.
2. Sign the **exact byte sequence** of a message using the private key.
3. Let the recipient use the public key and the same message to verify the signature's validity.

~~~text
Signer                                     Verifier
PrivateKey ─┐
            ├─ EdDSA.Sign(message) ──► signature
message ────┘                              │
                                         ▼
                                   EdDSA.Verify(
                                       PublicKey,
                                       message,
                                       signature)
                                         │
                                        true / false
~~~

If the message changes, the signature no longer verifies against the new message (barring insecure scenarios outside the standard model). If the wrong public key is used, the signature is also invalid.

**Crucial limitation:** a digital signature **does not encrypt data** and **does not keep content confidential**. A verification result returning `true` proves the signature matches a public key, but **does not by itself prove that the public key belongs to the claimed party**. The public key must be authenticated via certificates, a trusted key list, a secure fingerprint, or an appropriate trust-establishment mechanism.

## 2. The Two Primary Parameter Sets of RFC 8032

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| Curve | `edwards25519` | `edwards448` |
| Estimated security level | About 128 bits | About 224 bits |
| **Raw** public key per RFC | 32 bytes | 57 bytes |
| **Raw** private seed per RFC | 32 bytes | 57 bytes |
| Raw signature per RFC | **64 bytes** | **114 bytes** |
| Core hash function | SHA-512 | SHAKE256 |
| Use case | Efficient signatures, widely supported | Higher classical security requirements; check ecosystem compatibility |

The length of `PublicKey.getEncoded()` in Java **is not necessarily equal** to 32 or 57 bytes, because `getEncoded()` typically returns **SubjectPublicKeyInfo DER/X.509**, which includes headers and algorithm identifiers. Likewise, `PrivateKey.getEncoded()` is typically in **PKCS#8 DER** format, **not** a 32-byte or 57-byte raw private seed.

RFC 8032 uses **deterministic** signature generation: for the **same key, same message bytes, and same variant/context**, the signature is identical. Therefore, you do not need to supply a fresh random number for **each signing operation** as required by some other signature schemes. However, **key generation must still use a cryptographically secure random source**.

**Do not confuse them:** `Ed25519`/`Ed448` are digital signatures. `X25519`/`X448` (RFC 7748) belong to the key agreement family and are **not** used in place of `Ed25519`/`Ed448` in `Signature`. They share related curves, but their roles, key representations, and protocols differ.

## 3. Which Variants Does RFC 8032 Define?

RFC 8032 does not define only the two names Ed25519 and Ed448; it also specifies **pure**, **context**, and **prehash** modes. These differences are part of the **signature definition**, not merely accompanying metadata.

| RFC 8032 Mode | Curve | Message / context handling |
| --- | --- | --- |
| **Ed25519 (pure)** | edwards25519 | Signs the message in standard mode without a context |
| **Ed25519ctx** | edwards25519 | Includes a context and *domain separation* |
| **Ed25519ph** | edwards25519 | **Prehash** mode with domain separation, using SHA-512 for prehashing |
| **Ed448** | edwards448 | Pure Ed448; has a context mechanism (may be empty) |
| **Ed448ph** | edwards448 | Prehash using SHAKE256 with RFC 8032 parameters and corresponding context |

### 3.1. Pure Ed25519 vs. Ed25519ctx

A context is a **byte** sequence of up to **255 bytes** used to separate different uses of a key, such as an application domain like `"app:invoice:v1"`. The context **is not** plain text simply concatenated onto the message: the RFC defines how it is incorporated into the cryptographic computation with a domain separation prefix.

For Ed25519, the **no-context** mode and the **empty-context** mode must not be equated: the Java API distinguishes *providing no context* from *providing an empty byte array*. Do not switch arbitrarily between pure Ed25519 and Ed25519ctx.

**The signer and verifier must agree on every byte of the context**. If the signer uses `"app:invoice:v1"` and the verifier uses `"app:invoice:v2"`, verification will fail.

### 3.2. Prehash Is Not Calling SHA-512 Yourself and Signing Pure

`Ed25519ph` and `Ed448ph` use the prehashing mechanism **specified in RFC 8032**, which also alters domain separation compared to pure mode. Therefore:

~~~text
Ed25519ph(message)  ≠  Ed25519(SHA-512(message))
~~~

Do not write:

~~~java
// DO NOT replace Ed25519ph by calling SHA-512 yourself and using pure Ed25519:
// byte[] digest = MessageDigest.getInstance("SHA-512").digest(message);
// signer.update(digest);
~~~

Use `EdDSAParameterSpec(true)` with a supported `Signature` instance. Then pass the **original message** to `update(...)`; the provider performs prehashing and domain separation according to the RFC variant.

If your protocol only requires **pure Ed25519**, use pure mode; do not add a context or enable prehash arbitrarily, as doing so will break compatibility with existing verifiers.

## 4. Conceptual Signing/Verification Process

RFC 8032 specifies the full curve point operations and encoding rules; the main idea is:

1. From the **private seed**, derive key material and the public point `A`.
2. Using values derived from the private seed, message, and domain separation, deterministically compute a scalar `r`, then compute the point `R = [r]B`.
3. Compute a **challenge** depending on `R`, public key `A`, and the message.
4. Compute scalar `S` from the key and challenge, forming the signature **`ENC(R) || ENC(S)`**.
5. The verifier decodes and validates the signature bytes and public key per the RFC, then verifies the curve point equation.

`B` is the base point, `ENC` is the encoding format defined in the RFC, and `||` denotes byte concatenation. Ed25519 and Ed448 variants use **different** hash functions, prehash rules, and domain separation; the outline above is a conceptual diagram, **not a complete algorithm to implement yourself**.

**Do not implement curve arithmetic or verification with ad-hoc `BigInteger` operations in business code.** Use JCA/JCE and a maintained provider, verified against standard test vectors and your runtime version. Details concerning canonical encoding, invalid points, scalar ranges, and signature checks have direct security consequences.

## 5. What APIs Does Java 15+ Provide?

In JCA, standard algorithm names and related classes include:

| API | Purpose | Example |
| --- | --- | --- |
| `KeyPairGenerator` | Generate a key pair | `getInstance("Ed25519")` or `getInstance("Ed448")` |
| `Signature` | Sign and verify | `getInstance("Ed25519")` / `getInstance("Ed448")` |
| `KeyFactory` | Reconstruct keys from a `KeySpec` | `getInstance("Ed25519")` |
| `NamedParameterSpec` | Select curve parameters | `NamedParameterSpec.ED25519`, `NamedParameterSpec.ED448` |
| `EdDSAParameterSpec` | Configure prehash/context | `new EdDSAParameterSpec(false, context)` |
| `EdECPrivateKeySpec` / `EdECPublicKeySpec` | Spec representations for EdDSA keys | Used when RFC-level key structure conversion is genuinely needed |
| `X509EncodedKeySpec` | Reconstruct X.509/SPKI-encoded public keys | `KeyFactory.generatePublic(...)` |
| `PKCS8EncodedKeySpec` | Reconstruct PKCS#8-encoded private keys | `KeyFactory.generatePrivate(...)` |

The name `"EdDSA"` also exists to select the algorithm family; for a well-defined protocol, **prefer `"Ed25519"` or `"Ed448"`** to avoid ambiguity in curve selection. Algorithm support may depend on the JDK/provider, security environment, and HSM; applications must verify the provider actually used.

Minimal example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;

KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
byte[] data = "Hóa đơn #42".getBytes(StandardCharsets.UTF_8);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(pair.getPrivate());
signer.update(data);
byte[] signatureBytes = signer.sign();

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(pair.getPublic());
verifier.update(data);
boolean valid = verifier.verify(signatureBytes);
~~~

This is an **illustrative snippet with imports but no standalone class/main**; the complete runnable program in Section 8 can be compiled and executed directly.

**Note on configuration order:** if `EdDSAParameterSpec` is needed, configure it consistently on both signing and verification sides. In the Java examples below, `Signature.setParameter(params)` is called before `initSign` or `initVerify`, followed by `update` and `sign`/`verify`.

## 6. Using `EdDSAParameterSpec` for Context and Prehash

### 6.1. Pure Ed25519: No `setParameter` Needed

~~~java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(message);
byte[] signature = signer.sign();
~~~

This snippet assumes `privateKey` and `message` already exist, and the signing operation is pure Ed25519. No context is set and prehash is not enabled.

### 6.2. Ed25519ctx: Specific Context

~~~java
byte[] context = "app:invoice:v1".getBytes(StandardCharsets.UTF_8);
EdDSAParameterSpec params = new EdDSAParameterSpec(false, context);

Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(params);
signer.initSign(privateKey);
signer.update(message);
byte[] signature = signer.sign();
~~~

The verifier must use the **exact same `EdDSAParameterSpec(false, context)`**. Using a different context, even differing by a single byte, causes verification to fail under that configuration.

The context maximum length is **255 bytes**, not 255 Java characters. For example, a single UTF-8 emoji takes four bytes. `EdDSAParameterSpec` copies the context array when constructed, yet the application still needs to retain or know the exact context on the receiving side.

### 6.3. Ed25519ph: Enabling Prehash

~~~java
EdDSAParameterSpec params = new EdDSAParameterSpec(true);

Signature signer = Signature.getInstance("Ed25519");
signer.setParameter(params);
signer.initSign(privateKey);
signer.update(message);  // pass the ORIGINAL message, do not pre-compute SHA-512
byte[] signature = signer.sign();
~~~

`new EdDSAParameterSpec(true)` selects prehash mode. The resulting signature cannot be verified by `Signature.getInstance("Ed25519")` in pure mode.

**Constructor distinctions:**

- `new EdDSAParameterSpec(false)`: pure mode, no context.
- `new EdDSAParameterSpec(false, new byte[0])`: **has an empty context**; for Ed25519, that is the contextualized variant and must not be assumed identical to pure mode.
- `new EdDSAParameterSpec(true)`: prehash without a context.
- `new EdDSAParameterSpec(true, context)`: prehash with a context.

Some protocol applications do not allow all modes. **Follow the protocol standard on both sides**, rather than enabling a mode solely because JCA supports it.

## 7. Key Bytes and Exchange Formats

`KeyPair.getPrivate()` and `getPublic()` return key objects; the bytes produced by standard JCA key encoding are typically **ASN.1/DER** structures that differ from the raw representations in RFC 8032.

~~~java
byte[] publicDer = pair.getPublic().getEncoded();   // typically X.509/SPKI
byte[] privateDer = pair.getPrivate().getEncoded(); // typically PKCS#8

KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey restoredPublic = factory.generatePublic(
        new X509EncodedKeySpec(publicDer));
PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateDer));
~~~

When interoperating with SSH, JOSE/COSE, OpenSSH, or another library, the **key container format defined by the protocol** may differ from JCA's `getEncoded()`. Do not assume a raw 32-byte Ed25519 public key is a valid `X509EncodedKeySpec`, nor treat a raw 32-byte private seed as PKCS#8.

JCA also provides `EdECPrivateKeySpec` and `EdECPublicKeySpec` for working with EdDSA key components directly. The complete program below uses both when verifying the RFC 8032 test vector:

- `EdECPrivateKeySpec(NamedParameterSpec.ED25519, seed32)` accepts a **raw private seed**.
- `EdECPublicKeySpec` requires an `EdECPoint(xOdd, y)`, where `xOdd` is the parity of `x` and `y` is the y-coordinate. The RFC compressed public key is in **little-endian** format with the sign bit of `x`. **Do not pass the raw 32 compressed bytes directly into a big-endian `BigInteger`** without converting the format properly.
- Raw key conversion is an interoperability operation that is **easy to get wrong**. In typical projects, prefer encoding and parsing with standards-compliant libraries/providers, backed by test vectors and strict input validation.

**Private key security:** `privateDer` and the raw seed are secret material. Never log them, commit them to a repository, expose them in responses, or use a test vector seed as a production key. Real-world systems require keys generated and managed in a keystore, secret manager, or HSM depending on the threat model; sometimes private keys are **non-exportable** via `getEncoded()`.

## 8. Complete Program: Sign, Verify, Context, Prehash, and RFC 8032 Test Vector

Save as **`EdDSARfc8032Demo.java`**, UTF-8 encoding. The program runs offline, uses no external libraries, and sends no network traffic. Key generation here is **for demonstration only**; production environments must have dedicated key management.

The example demonstrates:

1. Generating an Ed25519 key pair, signing a UTF-8 message, and verifying successfully.
2. Proving that modifying the message or substituting the public key causes verification to fail.
3. Proving that the same key + same message produce a **deterministic signature**.
4. Restoring keys from X.509/SPKI and PKCS#8 and signing/verifying again.
5. Signing with Ed25519ctx and testing matching vs. mismatched contexts.
6. Signing with Ed25519ph; verifying that a pure verifier cannot verify a prehash signature.
7. Signing and verifying with Ed448 and checking signature length.
8. Matching the **Ed25519 empty-message test vector** from RFC 8032 section 7.1 and verifying it using the vector's raw public key.

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.*;
import java.util.Arrays;

public class EdDSARfc8032Demo {
    public static void main(String[] args) throws Exception {
        byte[] message = "Xin chào, chữ ký số".getBytes(StandardCharsets.UTF_8);
        KeyPair ed25519 = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();

        byte[] sig = sign("Ed25519", ed25519.getPrivate(), message, null);
        byte[] sigAgain = sign("Ed25519", ed25519.getPrivate(), message, null);
        byte[] changed = "Xin chào, chữ ký so".getBytes(StandardCharsets.UTF_8);
        System.out.println("ed25519SignatureBytes=" + sig.length);
        System.out.println("ed25519Valid=" +
                verify("Ed25519", ed25519.getPublic(), message, sig, null));
        System.out.println("changedMessageValid=" +
                verify("Ed25519", ed25519.getPublic(), changed, sig, null));
        System.out.println("deterministic=" + Arrays.equals(sig, sigAgain));

        KeyPair other = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        System.out.println("wrongPublicKeyValid=" +
                verify("Ed25519", other.getPublic(), message, sig, null));

        KeyFactory keyFactory = KeyFactory.getInstance("Ed25519");
        PublicKey restoredPublic = keyFactory.generatePublic(
                new X509EncodedKeySpec(ed25519.getPublic().getEncoded()));
        PrivateKey restoredPrivate = keyFactory.generatePrivate(
                new PKCS8EncodedKeySpec(ed25519.getPrivate().getEncoded()));
        byte[] sigRestored = sign("Ed25519", restoredPrivate, message, null);
        System.out.println("encodedKeysRoundTrip=" +
                verify("Ed25519", restoredPublic, message, sigRestored, null));

        EdDSAParameterSpec context = new EdDSAParameterSpec(
                false, "app:invoice:v1".getBytes(StandardCharsets.UTF_8));
        EdDSAParameterSpec otherContext = new EdDSAParameterSpec(
                false, "app:invoice:v2".getBytes(StandardCharsets.UTF_8));
        byte[] contextualSig =
                sign("Ed25519", ed25519.getPrivate(), message, context);
        System.out.println("contextVerify=" +
                verify("Ed25519", ed25519.getPublic(), message, contextualSig, context));
        System.out.println("wrongContextVerify=" +
                verify("Ed25519", ed25519.getPublic(), message, contextualSig, otherContext));
        System.out.println("pureVsContextSame=" + Arrays.equals(sig, contextualSig));

        EdDSAParameterSpec prehash = new EdDSAParameterSpec(true);
        byte[] phSig = sign("Ed25519", ed25519.getPrivate(), message, prehash);
        System.out.println("ed25519phValid=" +
                verify("Ed25519", ed25519.getPublic(), message, phSig, prehash));
        System.out.println("ed25519phVerifiedAsPure=" +
                verify("Ed25519", ed25519.getPublic(), message, phSig, null));

        KeyPair ed448 = KeyPairGenerator.getInstance("Ed448").generateKeyPair();
        byte[] ed448Sig = sign("Ed448", ed448.getPrivate(), message, null);
        System.out.println("ed448SignatureBytes=" + ed448Sig.length);
        System.out.println("ed448Valid=" +
                verify("Ed448", ed448.getPublic(), message, ed448Sig, null));

        // RFC 8032 test vector, section 7.1: Ed25519, empty message.
        // This is a PUBLIC seed from the RFC for TESTING only; never use in production.
        byte[] rfcSeed = hex(
                "9d61b19deffd5a60ba844af492ec2cc4" +
                "4449c5697b326919703bac031cae7f60");
        byte[] rfcPublicCompressed = hex(
                "d75a980182b10ab7d54bfed3c964073a" +
                "0ee172f3daa62325af021a68f707511a");
        byte[] expectedRFCSignature = hex(
                "e5564300c360ac729086e2cc806e828a" +
                "84877f1eb8e5d974d873e06522490155" +
                "5fb8821590a33bacc61e39701cf9b46b" +
                "d25bf5f0595bbe24655141438e7a100b");

        PrivateKey testPrivate = keyFactory.generatePrivate(
                new EdECPrivateKeySpec(NamedParameterSpec.ED25519, rfcSeed));
        PublicKey testPublic = publicKeyFromRFC8032(
                keyFactory, rfcPublicCompressed);
        byte[] rfcActual = sign("Ed25519", testPrivate, new byte[0], null);

        System.out.println("rfc8032EmptyMessageVectorMatches=" +
                Arrays.equals(rfcActual, expectedRFCSignature));
        System.out.println("rfc8032Verify=" +
                verify("Ed25519", testPublic, new byte[0], expectedRFCSignature, null));

        System.out.println("checks=" + (
                sig.length == 64
                && verify("Ed25519", ed25519.getPublic(), message, sig, null)
                && !verify("Ed25519", ed25519.getPublic(), changed, sig, null)
                && Arrays.equals(sig, sigAgain)
                && !verify("Ed25519", other.getPublic(), message, sig, null)
                && verify("Ed25519", restoredPublic, message, sigRestored, null)
                && verify("Ed25519", ed25519.getPublic(), message, contextualSig, context)
                && !verify("Ed25519", ed25519.getPublic(), message, contextualSig, otherContext)
                && !Arrays.equals(sig, contextualSig)
                && verify("Ed25519", ed25519.getPublic(), message, phSig, prehash)
                && !verify("Ed25519", ed25519.getPublic(), message, phSig, null)
                && ed448Sig.length == 114
                && verify("Ed448", ed448.getPublic(), message, ed448Sig, null)
                && Arrays.equals(rfcActual, expectedRFCSignature)
                && verify("Ed25519", testPublic, new byte[0], expectedRFCSignature, null)));
    }

    static byte[] sign(String algorithm, PrivateKey key, byte[] message,
                       EdDSAParameterSpec params) throws Exception {
        Signature signer = Signature.getInstance(algorithm);
        if (params != null) signer.setParameter(params);
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(String algorithm, PublicKey key, byte[] message,
                          byte[] signature, EdDSAParameterSpec params) throws Exception {
        Signature verifier = Signature.getInstance(algorithm);
        if (params != null) verifier.setParameter(params);
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    static PublicKey publicKeyFromRFC8032(KeyFactory factory, byte[] compressed)
            throws Exception {
        byte[] yBigEndian = compressed.clone();
        boolean xOdd = (yBigEndian[yBigEndian.length - 1] & 0x80) != 0;
        yBigEndian[yBigEndian.length - 1] &= 0x7f;
        for (int left = 0, right = yBigEndian.length - 1;
             left < right; left++, right--) {
            byte temp = yBigEndian[left];
            yBigEndian[left] = yBigEndian[right];
            yBigEndian[right] = temp;
        }
        return factory.generatePublic(new EdECPublicKeySpec(
                NamedParameterSpec.ED25519,
                new EdECPoint(xOdd, new BigInteger(1, yBigEndian))));
    }

    static byte[] hex(String value) {
        if ((value.length() & 1) != 0) {
            throw new IllegalArgumentException("odd hex");
        }
        byte[] out = new byte[value.length() / 2];
        for (int i = 0; i < out.length; i++) {
            int high = Character.digit(value.charAt(i * 2), 16);
            int low = Character.digit(value.charAt(i * 2 + 1), 16);
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("bad hex");
            }
            out[i] = (byte) ((high << 4) | low);
        }
        return out;
    }
}
~~~

### Compile and Run

~~~bash
javac --release 17 -encoding UTF-8 EdDSARfc8032Demo.java
java EdDSARfc8032Demo
~~~

The program also compiles cleanly with `javac --release 15`. **Exact** output, verified on JDK 24 (without printing random key bytes, random signatures, or fingerprints that vary across runs):

~~~text
ed25519SignatureBytes=64
ed25519Valid=true
changedMessageValid=false
deterministic=true
wrongPublicKeyValid=false
encodedKeysRoundTrip=true
contextVerify=true
wrongContextVerify=false
pureVsContextSame=false
ed25519phValid=true
ed25519phVerifiedAsPure=false
ed448SignatureBytes=114
ed448Valid=true
rfc8032EmptyMessageVectorMatches=true
rfc8032Verify=true
checks=true
~~~

### Understanding the Results

- `ed25519SignatureBytes=64` and `ed448SignatureBytes=114` match the raw signature sizes in RFC 8032.
- `ed25519Valid=true`, `changedMessageValid=false`, `wrongPublicKeyValid=false`: verification succeeds only with the matching message and public key.
- `deterministic=true`: the same key, message, and mode produce the same signature.
- `encodedKeysRoundTrip=true`: X.509/SPKI and PKCS#8 can be read back by the provider's `KeyFactory` in the example.
- `contextVerify=true` whereas `wrongContextVerify=false`: the context must match byte for byte.
- `pureVsContextSame=false`: pure mode and contextualized mode do not produce the same signature.
- `ed25519phValid=true` and `ed25519phVerifiedAsPure=false`: a prehash signature cannot be verified as pure.
- `rfc8032EmptyMessageVectorMatches=true` and `rfc8032Verify=true`: the signature and public key for the **Ed25519 empty-message** test vector match RFC 8032 section 7.1. This is an important interoperability check beyond testing a signer and verifier from the same implementation.
- `checks=true`: all test assertions in the program pass.

The program contains a helper **strictly illustrative for raw Ed25519 public keys**. Do not reuse `publicKeyFromRFC8032` unmodified for Ed448; raw Ed448 public keys are **57 bytes** and have different format requirements. In production code, validate input lengths, check keys per standards, and prefer well-tested parsers/providers.

## 9. Designing Secure Protocols with EdDSA

### 9.1. Sign Exact Bytes, Not an "Abstract String"

`Signature.update(...)` operates on **bytes**. For text, specify UTF-8 (or the protocol-defined charset) before signing:

~~~java
byte[] payload = jsonCanonical.getBytes(StandardCharsets.UTF_8);
// signer.update(payload);
~~~

The statement using `jsonCanonical` is **illustrative**, not a standard API name; if a protocol signs JSON, it must specify and follow a concrete **canonicalization** rule or sign **the exact transmitted bytes**. Two visually identical strings can differ due to JSON key order, line endings, whitespace, Unicode normalization, or encoding — verification will fail if any byte differs.

### 9.2. Keys, Algorithms, Modes, and Contexts Must Share the Same Contract

The protocol should explicitly agree on and record:

- The algorithm name **Ed25519** or **Ed448** and key version/format.
- The RFC mode: **pure**, **ctx**, or **ph**.
- The exact context bytes when used, respecting the 255-byte limit.
- Message byte format, signature format, and transport encoding (raw, base64, base64url, etc.).
- How trusted public keys are identified and verified (e.g., key ID → managed certificate/key).
- Versioning and validity periods to support **key rotation** and protocol-level replay protection.

**A valid signature does not by itself prevent replay.** If a message authorizes an action, you need a transaction ID, application nonce, timestamp, or authenticated state management per the specification, and you must **sign that information as well**. "EdDSA does not need a random nonce during signing" does not mean the application never needs a replay-protection nonce.

### 9.3. Do Not Use One Private Key for All Purposes

Contexts provide RFC-level domain separation, but they do not replace authorization or key management policies. For complex systems, **separate key pairs for independent roles**, with lifecycle/rotation/revocation controls and auditing; avoid sharing signing keys with key agreement operations.

Do not attempt to **directly convert** an Ed25519 key into an X25519 key via casting or renaming the algorithm in JCA. Some frameworks may provide specialized mathematical conversions, but that is not a safe interchangeability feature between the two key formats or protocols.

### 9.4. Error Handling and Providers

Calls to `KeyPairGenerator.getInstance`, `Signature.getInstance`, and `KeyFactory` can throw exceptions when an algorithm or provider is unsupported. `initSign`/`initVerify` validate key types; `setParameter` validates parameters. `verify` returns `false` when signature verification fails for normal inputs, but with invalid signatures, keys, or formats it **can also throw exceptions** depending on the cause and provider. Therefore, production code must handle and distinguish **invalid signatures** from **operational errors or malformed inputs**.

`Signature` is a stateful object following `init → update → sign/verify`; do not share one instance concurrently across multiple threads without explicit synchronization. In this example, each `sign`/`verify` call creates a new `Signature` instance.

### 9.5. Security Level and Limitations

EdDSA is a modern choice for **classical signatures based on elliptic-curve mathematical assumptions**, not **post-quantum** signatures. If an application has post-quantum security requirements or domain-specific compliance mandates, evaluate current standardized algorithms and profiles instead of assuming Ed25519/Ed448 automatically satisfy every policy.

Do not draw security conclusions from the algorithm name alone: whether a signature should be trusted also depends on **key quality, public key provenance, correctness of message bytes, and business rules**.

## 10. Common Mistakes and Self-Check Questions

| Mistake | Correct approach |
| --- | --- |
| Using `X25519` to create an Ed25519 signature | `X25519` is for key agreement; use `Ed25519` with `Signature` |
| Treating Ed25519ph as `SHA-512(message)` followed by pure Ed25519 | Use `EdDSAParameterSpec(true)` so the provider performs proper prehashing and domain separation |
| Signing with context `v1` and verifying with `v2` | Both sides must use the **exact same context bytes** |
| Assuming an empty context is always identical to no context | Especially for Ed25519, empty-context mode and pure mode differ |
| Mistaking `PublicKey.getEncoded()` for raw 32/57 bytes | `getEncoded()` is typically X.509/SPKI DER |
| Mistaking a raw private seed for `PKCS8EncodedKeySpec` | Use the proper PKCS#8 container or EdEC spec per format |
| Printing private keys to logs for debugging | Protect and never expose key material; use public test vectors when learning |
| Using `String.getBytes()` without specifying a charset at protocol boundaries | Specify and use UTF-8 or the contract-defined charset |
| Changing the message while verification still passes because `update` wasn't called properly | Sign and verify the **exact same byte sequence**; test tampered-message cases |
| Assuming `verify == true` proves the sender's identity | Authenticate the **public key source** to prevent key substitution |
| Assuming signatures automatically prevent replay | Sign a nonce/id/timestamp or protocol replay-protection fields |
| Treating EdDSA as encryption or post-quantum | EdDSA is an ECC-based digital signature, neither encryption nor post-quantum |

**Question 1:** How long is a raw Ed25519 public key? How long is the signature?  
**Answer:** Raw public key **32 bytes**, signature **64 bytes**.

**Question 2:** Why cannot an Ed25519ph signature be verified with pure Ed25519?  
**Answer:** RFC 8032 uses **different prehashing and domain separation**; it is not merely adding an external hashing step.

**Question 3:** If an Ed25519 signature verifies with a public key downloaded from an unauthenticated URL, is the signer's identity confirmed?  
**Answer:** **No**. You must verify that the public key is trusted according to the protocol.

**Question 4:** Why does the program check the Ed25519 empty-message test vector in addition to running its own signer/verifier?  
**Answer:** A signer and verifier from the same implementation might share the same bug; RFC test vectors provide an **independent reference answer** to verify interoperability.

**Question 5:** Should the seed `9d61...` from the example be used to sign real data?  
**Answer:** **No**. That seed is published in the RFC; anyone knows the corresponding private key.

## 11. Current Official Documentation and Standards

- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)**; specifies Ed25519, Ed25519ctx, Ed25519ph, Ed448, Ed448ph, formulas, and section 7.1 test vectors: https://www.rfc-editor.org/rfc/rfc8032
- **OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)**, support introduced in Java 15: https://openjdk.org/jeps/339
- **Oracle Java SE 25 — Java Security Standard Algorithm Names**, `EdDSA`, `Ed25519`, `Ed448`: https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html
- **Oracle Java SE 25 — EdDSAParameterSpec**, mode and context selection (Since: 15): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html
- **Oracle Java SE 25 — NamedParameterSpec**, `ED25519` and `ED448`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html
- **Oracle Java SE 25 — EdECPrivateKeySpec**, raw EdEC seed: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html
- **Oracle Java SE 25 — EdECPublicKeySpec / EdECPoint**, public point representation: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPublicKeySpec.html
- **Oracle Java 15 — JDK Providers Documentation**, pure/prehash/context support in the EdDSA provider: https://docs.oracle.com/en/java/javase/15/security/oracle-providers.html
