# Testing EdDSA with Standard Vectors, Wrong Keys, Wrong Contexts, and Corrupted Signatures

**Context:** Java 15 → Testing. This lesson uses the EdDSA APIs included in Java SE since JDK 15, with examples written for **Java 17+** to take advantage of `HexFormat` and `record`. The algorithms, APIs, RFC standards, and testing principles presented here remain applicable for modern applications.

## 1. Lesson Objectives

After completing this lesson, you will be able to:

- Use **independent test vectors from RFC 8032** to verify EdDSA signing and verification on a real JDK.
- Distinguish **Ed25519, Ed25519ctx, Ed25519ph, and Ed448**; in particular, understand that **context** and **prehash** mode are integral parts of signing/verification, not decorative labels.
- Test critical negative cases: **wrong public key, wrong message, wrong context, missing context, modified/truncated signature, and wrong prehash mode**.
- Distinguish `Signature.verify(...) == false` from `SignatureException` on malformed signature data; in both cases, the system **must reject the signature**.
- Build a test suite reproducible in CI/containers on the exact target JDK/provider.

**Scope:** Testing digital signatures via the Java Cryptography Architecture (JCA)—not implementing elliptic-curve arithmetic yourself, and never using vector private keys in production. Do not confuse EdDSA for **signing** with X25519/X448 for **key agreement**.

## 2. Understanding EdDSA Modes Before Writing Tests

EdDSA is a family of digital signature algorithms over Edwards curves. RFC 8032 defines modes using Ed25519 and Ed448. In Java, use `Signature` together with `KeyFactory`, `EdECPrivateKeySpec`, and `EdDSAParameterSpec`.

| RFC 8032 mode | Algorithm in `Signature.getInstance` | `EdDSAParameterSpec` configuration | Meaning in tests |
| --- | --- | --- | --- |
| **Ed25519** (pure) | `Ed25519` | No parameters set | Signature binds to exact message bytes and key pair. |
| **Ed25519ctx** | `Ed25519` | `new EdDSAParameterSpec(false, contextBytes)` | Context present; signer/verifier must use the **exact same context byte sequence**. |
| **Ed25519ph** | `Ed25519` | `new EdDSAParameterSpec(true)` | Provider performs prehash flow per RFC 8032. |
| **Ed448** | `Ed448` | Default or `new EdDSAParameterSpec(false, contextBytes)` | Ed448 allows optional context; signatures are longer than Ed25519. |
| **Ed448ph** | `Ed448` | `new EdDSAParameterSpec(true, contextBytes)` when context is used | Ed448 prehash mode; both prehash flag and context must match. |

**Properties to remember:**

- **Ed25519** and **Ed25519ctx** are cryptographically distinct modes. You cannot sign under Ed25519ctx and verify as pure Ed25519. The Java algorithm name `Ed25519` stays the same, while `EdDSAParameterSpec` is added when a context is needed.
- Context is a **byte array**, not a variable name or out-of-band protocol label. In RFC 8032, context length is at most **255 octets (bytes)**. For example, `"foo"` in UTF-8 has hex bytes `66 6f 6f`. In vector examples, use hex to avoid charset mismatches.
- For **Ed25519ph**, pass the **original message** to `Signature.update(...)` and set `prehash=true`. Do not `SHA-512` hash the message yourself and also enable prehash: that tests a different operation.
- **Ed25519** has a 32-byte seed/public key and a 64-byte signature. **Ed448** has a 57-byte seed/public key and a 114-byte signature. These are raw **RFC 8032** lengths; PKCS#8 private key files and X.509/SPKI public keys are longer due to metadata.
- For fixed data, key, context, and mode, RFC 8032 EdDSA produces a deterministic signature that can be compared **byte-for-byte** against the vector. Unlike some ECDSA usages, you do not supply a random nonce per signature.

**Do not conflate format validation with cryptographic validity:** a signature can fail due to key, message, context, prehash mode, or signature bytes. A good test suite changes **one condition at a time**.

## 3. Where Do Standard Vectors Come From?

Use **[RFC 8032, Section 7: Test Vectors](https://www.rfc-editor.org/rfc/rfc8032.html#section-7)**. Values in the RFC are **hex encodings of raw bytes**, not text containing hex characters.

| Positive case | RFC section | Message | Context | Expected verification |
| --- | --- | --- | --- | --- |
| Ed25519 TEST 1 | `7.1` | Empty, 0 bytes | None | 64-byte signature **exactly matches** RFC vector, verify `true`. |
| Ed25519 TEST 2 | `7.1` | 1 byte `72` | None | Signature matches second vector, verify `true`. |
| Ed25519ctx "foo" | `7.2` | 16 bytes `f726...76a8` | `666f6f`, i.e., "foo" | Signing with context "foo" matches vector, verifying with same context `true`. |
| Ed25519ph "abc" | `7.3` | 3 bytes `616263` | None | `prehash=true` signature matches vector, verify `true`. |
| Ed448 "Blank" | `7.4` | Empty | No context set | 114-byte signature matches vector, verify `true`. |

Example Ed25519 TEST 1 per the RFC:

```text
Seed (32 bytes):
9d61b19deffd5a60ba844af492ec2cc4
4449c5697b326919703bac031cae7f60

Public key raw (32 bytes):
d75a980182b10ab7d54bfed3c964073a
0ee172f3daa62325af021a68f707511a

Message: <empty, 0 bytes>

Signature (64 bytes):
e5564300c360ac729086e2cc806e828a
84877f1eb8e5d974d873e06522490155
5fb8821590a33bacc61e39701cf9b46b
d25bf5f0595bbe24655141438e7a100b
```

**Key point:** the vector supplies the expected **private key seed**, **public key**, **message**, and **signature**; this is an independent reference oracle. Merely testing `verify(sign(message))` using two calls to the same implementation is **insufficient** to prove standards conformance: both operations could share the same bug and still accept each other. Therefore, the test below combines **comparing generated signatures against the RFC** and **verifying the RFC signature directly**.

## 4. Negative Test Matrix

Every negative case starts from a valid vector and alters **only the variable under test**, never everything at once.

| Negative case | Change from valid vector | Acceptable outcome | What it proves |
| --- | --- | --- | --- |
| **Wrong public key** | Verify TEST 1 signature using TEST 2 public key | `false` | Signature cannot validate under a different key. |
| **Wrong message** | On TEST 2, change message byte `72` to `73` | `false` | Signature binds to the signed data. |
| **Wrong context** | Ed25519ctx "foo": verify with context "bar" (`626172`) | `false` | Context enforces scheme/domain separation. |
| **Missing context** | Ed25519ctx signature verified with no context set | `false` | Ed25519ctx must not be confused with pure Ed25519. |
| **Single-byte modified signature** | Flip one bit in Ed25519 TEST 1 signature | `false` or `SignatureException` on malformed encoding | Altered signatures are rejected. |
| **Truncated signature** | Keep 63/64 bytes of Ed25519 signature | `false` or `SignatureException` | Signatures with wrong length/encoding are rejected. |
| **Wrong prehash mode** | Ed25519ph "abc": verify as pure Ed25519 | `false` | Signing modes are not interchangeable. |

In the test program, **PASS** on a negative case means **the invalid signature was successfully rejected**; it does not mean the API returned `true`.

## 5. Complete Runnable Java 17+ Program

Create a file named exactly **`EdDsaVectorTest.java`**. The program uses only the `java.base` standard library; no external JARs are needed.

```java
import java.security.*;
import java.security.spec.*;
import java.util.*;

public class EdDsaVectorTest {
    static final HexFormat H = HexFormat.of();

    record V(String name, String alg, String seed, String pub,
             String msg, String sig, boolean ph, String ctx) {}

    static byte[] b(String hex) {
        return H.parseHex(hex);
    }

    static PublicKey publicKey(V v) throws GeneralSecurityException {
        String prefix = v.alg.equals("Ed25519")
                ? "302a300506032b6570032100"
                : "3043300506032b6571033a00";
        return KeyFactory.getInstance(v.alg).generatePublic(
                new X509EncodedKeySpec(b(prefix + v.pub)));
    }

    static PrivateKey privateKey(V v) throws GeneralSecurityException {
        NamedParameterSpec params = v.alg.equals("Ed25519")
                ? NamedParameterSpec.ED25519 : NamedParameterSpec.ED448;
        return KeyFactory.getInstance(v.alg).generatePrivate(
                new EdECPrivateKeySpec(params, b(v.seed)));
    }

    static Signature initEngine(String alg, boolean ph, byte[] ctx)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance(alg);
        if (ph || ctx != null) {
            s.setParameter(ctx != null
                    ? new EdDSAParameterSpec(ph, ctx)
                    : new EdDSAParameterSpec(true));
        }
        return s;
    }

    static boolean verify(V v, PublicKey pub, byte[] msg, byte[] sig,
                          boolean ph, byte[] ctx)
            throws GeneralSecurityException {
        Signature s = initEngine(v.alg, ph, ctx);
        s.initVerify(pub);
        s.update(msg);
        return s.verify(sig);
    }

    static void ok(String name, boolean pass) {
        if (!pass) throw new AssertionError(name);
        System.out.println(name + ": PASS");
    }

    static void positive(V v) throws GeneralSecurityException {
        Signature s = initEngine(v.alg, v.ph,
                v.ctx == null ? null : b(v.ctx));
        s.initSign(privateKey(v));
        s.update(b(v.msg));
        ok(v.name + " sign", Arrays.equals(s.sign(), b(v.sig)));
        ok(v.name + " verify",
                verify(v, publicKey(v), b(v.msg), b(v.sig), v.ph,
                        v.ctx == null ? null : b(v.ctx)));
    }

    static void negative(String label, V v, PublicKey pub, byte[] msg,
                         byte[] sig, boolean ph, byte[] ctx)
            throws GeneralSecurityException {
        boolean accepted = false;
        try {
            accepted = verify(v, pub, msg, sig, ph, ctx);
        } catch (SignatureException malformed) {
            // Malformed encoding may raise SignatureException instead of false.
        }
        ok(label, !accepted);
    }

    public static void main(String[] args) throws Exception {
        V empty = new V("RFC Ed25519 #1", "Ed25519",
                "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
                "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
                "",
                "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
              + "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
                false, null);

        V one = new V("RFC Ed25519 #2", "Ed25519",
                "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
                "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
                "72",
                "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
              + "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
                false, null);

        V ctx = new V("RFC Ed25519ctx foo", "Ed25519",
                "0305334e381af78f141cb666f6199f57bc3495335a256a95bd2a55bf546663f6",
                "dfc9425e4f968f7f0c29f0259cf5f9aed6851c2bb4ad8bfb860cfee0ab248292",
                "f726936d19c800494e3fdaff20b276a8",
                "55a4cc2f70a54e04288c5f4cd1e45a7bb520b36292911876cada7323198dd87a"
              + "8b36950b95130022907a7fb7c4e9b2d5f6cca685a587b4b21f4b888e4e7edb0d",
                false, "666f6f");

        V ph = new V("RFC Ed25519ph abc", "Ed25519",
                "833fe62409237b9d62ec77587520911e9a759cec1d19755b7da901b96dca3d42",
                "ec172b93ad5e563bf4932c70e1245034c35467ef2efd4d64ebf819683467e2bf",
                "616263",
                "98a70222f0b8121aa9d30f813d683f809e462b469c7ff87639499bb94e6dae41"
              + "31f85042463c2a355a2003d062adf5aaa10b8c61e636062aaad11c2a26083406",
                true, null);

        V ed448 = new V("RFC Ed448 blank", "Ed448",
                "6c82a562cb808d10d632be89c8513ebf6c929f34ddfa8c9f63c9960ef6e348a3"
              + "528c8a3fcc2f044e39a3fc5b94492f8f032e7549a20098f95b",
                "5fd7449b59b461fd2ce787ec616ad46a1da1342485a70e1f8a0ea75d80e96778"
              + "edf124769b46c7061bd6783df1e50f6cd1fa1abeafe8256180",
                "",
                "533a37f6bbe457251f023c0d88f976ae2dfb504a843e34d2074fd823d41a591f"
              + "2b233f034f628281f2fd7a22ddd47d7828c59bd0a21bfd3980ff0d2028d4b18a"
              + "9df63e006c5d1c2d345b925d8dc00b4104852db99ac5c7cdda8530a113a0f4db"
              + "b61149f05a7363268c71d95808ff2e652600",
                false, null);

        for (V v : new V[] {empty, one, ctx, ph, ed448}) {
            positive(v);
        }

        negative("Wrong public key", empty, publicKey(one),
                b(empty.msg), b(empty.sig), false, null);
        negative("Wrong message", one, publicKey(one),
                b("73"), b(one.sig), false, null);
        negative("Wrong context", ctx, publicKey(ctx),
                b(ctx.msg), b(ctx.sig), false, b("626172"));
        negative("Missing context", ctx, publicKey(ctx),
                b(ctx.msg), b(ctx.sig), false, null);

        byte[] damaged = b(empty.sig).clone();
        damaged[10] ^= 1;
        negative("Damaged signature", empty, publicKey(empty),
                b(empty.msg), damaged, false, null);
        negative("Truncated signature", empty, publicKey(empty),
                b(empty.msg), Arrays.copyOf(b(empty.sig), 63), false, null);

        negative("Wrong prehash mode", ph, publicKey(ph),
                b(ph.msg), b(ph.sig), false, null);
    }
}
```

Compile and run:

```bash
javac --release 17 EdDsaVectorTest.java
java EdDsaVectorTest
```

**Expected stdout when the runtime/provider supports all modes used:**

```text
RFC Ed25519 #1 sign: PASS
RFC Ed25519 #1 verify: PASS
RFC Ed25519 #2 sign: PASS
RFC Ed25519 #2 verify: PASS
RFC Ed25519ctx foo sign: PASS
RFC Ed25519ctx foo verify: PASS
RFC Ed25519ph abc sign: PASS
RFC Ed25519ph abc verify: PASS
RFC Ed448 blank sign: PASS
RFC Ed448 blank verify: PASS
Wrong public key: PASS
Wrong message: PASS
Wrong context: PASS
Missing context: PASS
Damaged signature: PASS
Truncated signature: PASS
Wrong prehash mode: PASS
```

If any `ok(...)` receives `false`, the program throws `AssertionError` and the Java process exits with a non-zero exit code. Therefore it can run in CI: **all 17 PASS lines** indicate the entire test suite succeeded; unhandled errors will fail the job.

### Why Does the Program Convert Keys This Way?

RFC 8032 represents private keys in test vectors as **raw seeds** of 32 or 57 bytes. `EdECPrivateKeySpec` takes the seed together with `NamedParameterSpec.ED25519` or `ED448` to generate a JCA `PrivateKey`.

RFC 8032 represents public keys as **compressed Edwards points (raw)**. JCA's `X509EncodedKeySpec` requires the public key wrapped in **SubjectPublicKeyInfo (SPKI, DER)**. The two hex prefixes:

- Ed25519: `302a300506032b6570032100`.
- Ed448: `3043300506032b6571033a00`.

are concatenated with the **raw public-key bytes** to build an SPKI structure conforming to **RFC 8410**. The program uses these two prefixes solely to wrap **test vectors whose algorithms are known**; do not treat arbitrary prefix concatenation as a way to validate untrusted input keys. In production, use X.509/SPKI, PKCS#8, `KeyStore`, or properly designed key management; never embed example seeds into an application.

### Why Call `setParameter` Before `initSign`/`initVerify`?

`initEngine` creates a new `Signature` instance and configures `EdDSAParameterSpec` per the vector **before** supplying the key. This clarifies the selected mode:

- `ph=false, ctx=null` → pure Ed25519 or Ed448 per algorithm name.
- `ph=false, ctx=666f6f` → Ed25519ctx, domain "foo".
- `ph=true, ctx=null` → Ed25519ph; the provider prehashes the message per RFC.
- When the verifier uses a different context, the internal digest/domain input differs, so a signature valid for "foo" is **invalid** for "bar".

Note: some providers have differing algorithm/mode support policies. If `getInstance`, `setParameter`, or `initSign` fails because the runtime lacks support, that is a **compatibility error to resolve**, not something to turn into `PASS` by skipping the test.

## 6. Reading Results and Handling Exceptions

In JCA, the verification path is typically:

```java
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(publicKey);
verifier.update(messageBytes);
boolean valid = verifier.verify(signatureBytes);
```

This is an **illustrative snippet** requiring appropriate `publicKey`, `messageBytes`, and `signatureBytes` variables. For Ed25519ctx/ph, `EdDSAParameterSpec` must be set before verification, just like on the signer.

**Fail-closed rules:**

- `verify(...)` returns `true` → the signature is valid **for the key, message, mode, and context supplied to the verifier**. This does not automatically prove the signer is authorized for the business action; the application must still verify permissions, identity, policy, and signed content.
- `verify(...)` returns `false` → invalid signature; **reject**.
- `SignatureException` on malformed/wrong-length signature or verification error → **reject**; in real systems, log and classify the cause.
- `InvalidKeyException`, `InvalidAlgorithmParameterException`, `NoSuchAlgorithmException`, or provider errors during setup → **configuration/capability failure**, never convert into a negative `PASS` and ignore.
- `IllegalArgumentException` when `HexFormat.parseHex` encounters invalid hex length/characters → **fixture/test data error**; fix the vector or parsing rather than interpreting it as cryptographic rejection.

In `negative(...)`, the program allows only `SignatureException` to represent rejection of a malformed signature. Exceptions from initialization, key/fixture parsing, or missing algorithms propagate to fail the **entire test**, separating valid negative cases from broken environments.

### Where Should Length and Format Be Checked?

- Raw Ed25519/Ed25519ctx/Ed25519ph signatures: **64 bytes**. Ed448/Ed448ph: **114 bytes**. Add cases for oversized signatures, truncated signatures, and mutated `R`/`S`.
- Raw Ed25519 public key: **32 bytes**; Ed448: **57 bytes**. Test invalid inputs at `PublicKey` parsing; `InvalidKeySpecException` is not a `verify` result.
- Context must be passed with the **exact bytes** and exact mode. Visually identical strings with different charsets or normalization can produce different bytes. Standardize encoding—for example, UTF-8 for text-derived contexts.
- `Signature` itself is **stateful**. Create a new instance per verification/test operation; never share one across threads without state management.

## 7. Common EdDSA Testing Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Testing only `sign` then `verify` with the same provider | Both paths may share a bug and still match | Compare signature bytes to RFC vectors **and** verify the RFC signature. |
| Reading RFC hex strings with `getBytes()` | Message/key/signature become ASCII character bytes | Use `HexFormat.parseHex(...)`. |
| Passing a raw public key directly to `X509EncodedKeySpec` | `KeyFactory` receives the wrong encoding structure | Use proper SPKI DER or `EdECPublicKeySpec`. |
| Forgetting `EdDSAParameterSpec` when verifying Ed25519ctx | Silently switches to pure Ed25519 | Configure the same context and prehash mode on signer and verifier. |
| Hashing the message manually when `prehash=true` is enabled | Fails to match standard Ed25519ph/Ed448ph | Pass the original message to `update`. |
| Changing signature, message, and key simultaneously | Ambiguous negative case; unclear which check failed | Vary one parameter per negative test. |
| Treating any exception as "rejected = PASS" | Masks configuration, key-spec, and provider failures | Handle only appropriate `SignatureException`; fail tests on other errors. |
| Using a wrong public key with **invalid encoding** | Test aborts during key parsing | Use a **valid but different** public key from an independent vector. |
| Using RFC seeds/vectors in production | Exposes keys—everyone knows the private key | Vectors are public test data only; production generates/stores private keys. |
| Thinking `verify == true` suffices for authorization | Allows valid signatures on unintended content or contexts | Enforce protocol, payload, identity, and authorization at the business layer. |

**Specifically regarding context:** Context is a domain-separation tool when designed consistently across a system. It does not replace signing complete, well-defined messages, does not replace identity/authorization checks, and does not prevent replay on its own. If a protocol requires replay protection, include a nonce, timestamp, sequence number, or appropriate protocol domain fields **inside the signed payload** and verify them on the receiving side.

## 8. Integrating Tests into CI and Checking JDK Compatibility

1. Keep **immutable RFC vectors** in test source or test resources; never update expected signatures to match the output of the implementation under test.
2. Compile with `javac --release 17` on a supporting JDK, then execute on the **JDKs, vendors, and container images** your application officially supports.
3. Require all **positive vectors** to PASS both signature comparison and verification; require all **negative cases** to reject per fail-closed rules.
4. For additional providers or HSMs, test support for `Ed25519`, `Ed448`, context, and prehash separately. Never assume "supports Ed25519" implies all RFC 8032 variants.
5. When results differ across environments, record `java -version`, provider name from `Signature.getInstance(...).getProvider().getName()` at the appropriate point, and the exact error. For delayed-selection providers, avoid forcing `getProvider` before attaching the key/mode just for logging.
6. Never log production private keys, seeds, HSM tokens, sensitive payloads, or real signatures. Public RFC test vectors may appear in fixtures, as they do not represent real keys.
7. Whenever changing JDK, crypto provider, security policy, or key distribution format, re-run this matrix. If the application has certification/compliance requirements, verify provider/algorithm configuration against environment-specific rules.

Example of presenting grouped results:

| Test group | Acceptance criteria |
| --- | --- |
| **Reference conformance** | All 5 RFC vectors: produce the exact sample signatures and verify samples successfully. |
| **Binding to key/message** | Wrong public key or message is always rejected. |
| **Domain separation** | Wrong or missing Ed25519ctx context is rejected. |
| **Signature integrity** | Single-bit corruption or truncated signature is rejected. |
| **Mode separation** | Ed25519ph signature is not verified as pure Ed25519. |
| **Runtime compatibility** | Engines, modes, and key factories actually work on declared supported environments. |

## 9. Extension Exercises

1. Add an independent **Ed25519ctx "bar"** test case from RFC 8032 `7.2`. Verify that "foo" and "bar" signatures differ even with the same seed and message, and each verifies only with its own context.
2. Add tests for **Ed448 with context** and **Ed448ph** using the corresponding RFC vectors, distinguishing empty context, no context, and non-empty context per API semantics.
3. Sign a message using multiple chunked `Signature.update(...)` calls and compare the resulting signature with a single full-message call; prove chunking does not change the signed bytes.
4. Add cases for a **one-byte-too-long** signature, an all-zero signature, and malformed public-key encoding. Identify which cases fail at parsing vs. at `verify`.
5. Run the matrix across two different JDK distributions and explain why the algorithm may be backed by different providers while the **standard vectors must remain identical**.

## Official Reference Documentation

- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032.html), especially `7.1` (Ed25519), `7.2` (Ed25519ctx), `7.3` (Ed25519ph), `7.4` (Ed448), `7.5` (Ed448ph).
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339) — EdDSA in Java SE.
- [EdDSAParameterSpec API (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html) — context and prehash parameters.
- [EdECPrivateKeySpec API (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/EdECPrivateKeySpec.html) — constructing private keys from seeds.
- [Signature API (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html) — `initSign`, `initVerify`, `update`, `sign`, `verify`.
- [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, and X448](https://www.rfc-editor.org/rfc/rfc8410.html) — X.509/PKCS#8 key encoding formats.

**Completion criteria:** the test suite proves via independent vectors that signing and verification match the RFC; confirms that any mismatch in **key, message, context, prehash, or signature bytes/length** is rejected; and runs reliably on the target Java runtime.
