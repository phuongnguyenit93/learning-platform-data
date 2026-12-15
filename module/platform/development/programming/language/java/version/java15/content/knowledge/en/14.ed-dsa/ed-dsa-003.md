# Ed25519, Ed448, and EdDSA Algorithm Selection in Java 15+

## 1. What Problem Does EdDSA Solve?

**EdDSA (Edwards-curve Digital Signature Algorithm)** is a **public-key digital signature** algorithm family specified in RFC 8032. Java 15 brought EdDSA into the standard JCA/JCE APIs (JEP 339); **Ed25519** and **Ed448** remain supported choices in current Java releases.

Digital signatures verify two properties: (1) the data was signed using the **private key** corresponding to a known public key; (2) the content **has not been altered** since signing. They **do not encrypt or hide content** and do not inherently prove who owns the key. Applications must have a reliable mechanism to distribute and bind **public keys to identities**.

Example workflow:

```text
Signer:
  PrivateKey (Ed25519 or Ed448)
  + properly formatted message bytes
  └── Signature.initSign → update → sign
                             |
                             v
                       signature bytes

Verifier:
  Trusted PublicKey of the same algorithm
  + exact message bytes
  + signature bytes
  └── Signature.initVerify → update → verify
                             |
                             v
                       true / false
```

**Distinction:** Ed25519/Ed448 are **signing/verification** algorithms. X25519/X448 have similar names but are **key agreement** algorithms (XDH) used for a different purpose. Do not swap EdDSA keys with XDH keys merely because they belong to related curve families.

## 2. How Do Ed25519 and Ed448 Differ?

Both variants share the EdDSA signature construction but use different parameters and internal hash functions. RFC 8032 estimates security levels **against non-large-scale quantum adversaries (pre-quantum)** at approximately **128 bits for Ed25519** and **224 bits for Ed448**.

| Criterion | Ed25519 | Ed448 |
|---|---|---|
| Nominal classical security level | About **128 bits** | About **224 bits** |
| **Raw** public key size per RFC 8032 | **32 bytes** | **57 bytes** |
| Raw private seed size per RFC 8032 | **32 bytes** | **57 bytes** |
| Pure signature (*pure variant*) | **64 bytes** | **114 bytes** |
| Internal hash function per RFC 8032 | SHA-512 | SHAKE256 |
| Size and speed | Typically smaller and faster | Larger signatures and typically higher computational cost |
| Common preference | Services with modern standard requirements prioritizing performance/compatibility | Services requiring a **higher classical security level** where all parties support it |
| Post-quantum | **No** | **No** |

Read the table carefully: the numbers **25519** or **448** in the curve names do **not** mean 255-bit or 448-bit security; "128/224 bits" is the RFC's classical cryptographic security estimate. Both Ed25519 and Ed448 can be broken by a sufficiently large quantum computer; if your threat model requires post-quantum signatures, you must evaluate a **standardized post-quantum signature family** and real-world system support rather than simply picking Ed448.

**Raw size differs from encoded key size.** `PublicKey.getEncoded()` in Java typically produces **SubjectPublicKeyInfo (X.509)** with algorithm metadata, so the byte array is **longer than 32/57 bytes**. `PrivateKey.getEncoded()` is typically a **PKCS#8** structure, not simply a 32/57-byte seed. Do not inspect the X.509/PKCS#8 lengths and mistake them for an RFC 8032 spec mismatch.

## 3. Choosing an Algorithm by Practical Criteria

### 3.1. When to Prefer Ed25519

**Ed25519 is a sensible first choice** in many new systems when:

- Protocol contracts, partners, HSMs, certificates, and libraries all support Ed25519.
- Approximately 128-bit classical security meets the protection lifetime and security policy.
- Compact signatures and signing/verification cost matter for throughput, latency, or small payloads.
- You need to exchange signatures with an ecosystem standardized around Ed25519, such as a specific format/protocol with explicit algorithm identifiers.

These advantages **do not mean** every protocol automatically supports Ed25519. You must verify the **exact standard version and profile** of TLS, SSH, certificates, JWT/JOSE, COSE, or partner APIs. Just because Java `Signature` supports Ed25519 does not mean a partner's token or certificate system can consume it.

### 3.2. When to Choose Ed448

Consider **Ed448** when:

- Business policy or technical standards mandate a higher classical security level than Ed25519.
- Signing systems, verifiers, key stores, HSMs, and protocol/certificate profiles all support Ed448.
- Bandwidth and CPU budgets can accommodate 114-byte signatures and higher processing costs.

**Do not** choose Ed448 simply because "448 > 25519" — that is not a meaningful comparison. Do not select Ed448 without verifying interoperability; theoretical strength is useless if the system ends up needing ad-hoc key conversions or libraries lack standard support.

### 3.3. Decision Matrix

| Question | Action |
|---|---|
| Is there a minimum requirement in the protocol or standard? | Choose an **allowed** algorithm matching the profile and approval policy |
| Do the recipient and key management infrastructure support Ed448? | If not, prefer Ed25519 or another protocol-permitted solution |
| Is roughly 128-bit classical security sufficient? | If so, Ed25519 usually balances size and performance well |
| Is the goal digital signatures or key exchange? | **Signing**: Ed25519/Ed448; **key agreement**: X25519/X448 per protocol |
| Is protection against quantum adversaries required? | Neither addresses this; evaluate post-quantum/hybrid signatures per ecosystem |
| Are there FIPS/compliance constraints? | Verify the algorithm, **validated provider/module**, configuration, and applicable regulations; an algorithm name alone does not ensure compliance |

No single algorithm is "best everywhere." The right decision combines **adequate security level + interoperable standard + providers that can be deployed and operated correctly**.

## 4. Java JCA: Algorithm Names and Curve Selection Parameters

In Java, three important standard names are:

- `"EdDSA"`: general algorithm name for the EdDSA family.
- `"Ed25519"`: specifically selects the Ed25519 curve variant.
- `"Ed448"`: specifically selects the Ed448 curve variant.

Example requesting a key pair generator for a specific curve:

```java
// Illustrative snippet inside a method with appropriate imports.
KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED25519);
KeyPair pair = generator.generateKeyPair();
```

Changing to `NamedParameterSpec.ED448` requests the Ed448 curve. You can also call `KeyPairGenerator.getInstance("Ed25519")` or `"Ed448"` directly if supported by the provider. For code requiring predictable behavior, **specify parameters explicitly** rather than relying on the default of a generic `KeyPairGenerator`.

For signing, an explicit choice example:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(pair.getPrivate());
signer.update(messageBytes);
byte[] signature = signer.sign();
```

`messageBytes` is a previously prepared `byte[]` variable; a complete example is in Section 6. If `pair` was generated with `ED448`, use `Signature.getInstance("Ed448")` and the partner must verify with the same algorithm. Do not misname it `"SHA256withEd25519"` assuming Java will use Ed25519; standard EdDSA algorithm names already define internal hashing.

### Providers Are Not Guaranteed Across All Java Runtimes

Oracle/OpenJDK provides **SunEC**, which supports `KeyPairGenerator`, `KeyFactory`, and `Signature` for Ed25519/Ed448/EdDSA. However, JCA uses **security providers** that may differ across distributions, minimal jlink images, FIPS/HSM environments, or third-party providers. Therefore, always handle `NoSuchAlgorithmException`, `InvalidKeyException`, `InvalidAlgorithmParameterException`, and actual provider errors.

`"EdDSA"`, `"Ed25519"`, and `"Ed448"` appear in **Java Security Standard Algorithm Names**, but having a standard name does not mean every Java deployment includes a provider implementing that algorithm. Test in the actual target deployment environment rather than assuming it works just because it runs on a development machine.

## 5. Signing/Verification Flow with `Signature`

JCA `Signature` follows three fundamental steps:

1. **Obtain instance and initialize**: `Signature.getInstance(algorithm)`, then `initSign(privateKey)` or `initVerify(publicKey)`.
2. **Feed the exact bytes to sign/verify**: `update(byte[])`, potentially multiple times; the signature binds to a **byte sequence**, not a Java object or abstract text.
3. **Finalize**: `sign()` returns the signature bytes; `verify(signatureBytes)` checks validity and returns a boolean under normal operation.

Example signing and verifying a `UTF-8` message:

```java
// Illustrative snippet inside a method with an existing KeyPair pair; may need throws GeneralSecurityException.
byte[] data = "Xin chào".getBytes(StandardCharsets.UTF_8);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(pair.getPrivate());
signer.update(data);
byte[] signature = signer.sign();

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(pair.getPublic());
verifier.update(data);
boolean valid = verifier.verify(signature);
```

**Condition:** `pair` must be an Ed25519 key pair. A valid signature only indicates that the **corresponding private key** signed the **exact message bytes**; it does not automatically validate key ownership, key expiration, signing permissions, nonces, timestamps, or business data validity.

### Signed Content Must Be Stable at the Byte Level

Two visually identical strings can produce different bytes due to:

- UTF-8 versus another charset.
- LF versus CRLF line endings.
- Different Unicode composed/decomposed forms.
- JSON with different field ordering or whitespace.
- Inconsistent normalization of numbers or timestamps.
- The sender signing the **original payload**, while the recipient parses and re-serializes the payload before verifying.

**Rule:** both sides must agree on an **exact byte representation**. For JSON, use protocol-specified canonicalization/serialization, or sign the transmitted bytes directly if the protocol allows. Never call `trim()`, `normalize()`, or `replace()` arbitrarily before verification when the contract does not require it.

## 6. Runnable Program: Ed25519 and Ed448

The example below runs on **JDK 17+**, and all EdDSA APIs used are official APIs from Java 15 onward. Output is designed to be deterministic even though generated key pairs are **random**: we only print sizes, verification booleans, determinism of pure signatures, and key encoding formats, without printing raw signature/key bytes.

Save in file **`EdDsaChoiceDemo.java`** (UTF-8):

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class EdDsaChoiceDemo {
    private static byte[] sign(String algorithm, PrivateKey key, byte[] data)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(key);
        signer.update(data);
        return signer.sign();
    }

    private static boolean verify(String algorithm, PublicKey key,
            byte[] data, byte[] signature) throws GeneralSecurityException {
        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    private static void run(String algorithm, NamedParameterSpec curve)
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
        generator.initialize(curve);
        KeyPair pair = generator.generateKeyPair();

        byte[] original = "order=42;status=paid".getBytes(StandardCharsets.UTF_8);
        byte[] changed = "order=42;status=void".getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(algorithm, pair.getPrivate(), original);
        byte[] signedAgain = sign(algorithm, pair.getPrivate(), original);

        KeyFactory factory = KeyFactory.getInstance("EdDSA");
        PublicKey restoredPublic = factory.generatePublic(
                new X509EncodedKeySpec(pair.getPublic().getEncoded()));
        PrivateKey restoredPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(pair.getPrivate().getEncoded()));

        System.out.println(algorithm + ": signatureBytes=" + signature.length);
        System.out.println(algorithm + ": valid="
                + verify(algorithm, pair.getPublic(), original, signature));
        System.out.println(algorithm + ": changedMessage="
                + verify(algorithm, pair.getPublic(), changed, signature));
        System.out.println(algorithm + ": deterministic="
                + Arrays.equals(signature, signedAgain));
        System.out.println(algorithm + ": decodedKeys="
                + verify(algorithm, restoredPublic, original,
                        sign(algorithm, restoredPrivate, original)));
        System.out.println(algorithm + ": keyFormats="
                + pair.getPublic().getFormat() + "/" + pair.getPrivate().getFormat());
    }

    public static void main(String[] args) throws GeneralSecurityException {
        run("Ed25519", NamedParameterSpec.ED25519);
        run("Ed448", NamedParameterSpec.ED448);
    }
}
```

Run from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 EdDsaChoiceDemo.java
java -cp . EdDsaChoiceDemo
```

**Verified stdout:**

```text
Ed25519: signatureBytes=64
Ed25519: valid=true
Ed25519: changedMessage=false
Ed25519: deterministic=true
Ed25519: decodedKeys=true
Ed25519: keyFormats=X.509/PKCS#8
Ed448: signatureBytes=114
Ed448: valid=true
Ed448: changedMessage=false
Ed448: deterministic=true
Ed448: decodedKeys=true
Ed448: keyFormats=X.509/PKCS#8
```

### Explaining the Results

- `signatureBytes=64` or `114` is the pure signature size for the corresponding EdDSA variant.
- `valid=true`: original message, signature, and public key match.
- `changedMessage=false`: merely changing `status=paid` to `status=void` invalidated the signature for the modified content.
- `deterministic=true`: **signing the same bytes twice with the same key and pure EdDSA variant** yields the same signature. A new key pair is randomly generated on each run, so **actual signature bytes differ across runs**.
- `decodedKeys=true`: `KeyFactory("EdDSA")` reconstructs keys from `X509EncodedKeySpec` and `PKCS8EncodedKeySpec` in the demo environment; the new signature still verifies.
- `keyFormats=X.509/PKCS#8`: illustrates the **provider's key container/format**, not raw key sizes. Do not print private keys or seed values to logs.

**Important demo limitation:** the program explicitly selects `Ed25519` or `Ed448` and relies on SunEC in the running JDK. In key store/HSM environments, `PrivateKey.getEncoded()` may **return `null` because keys are non-exportable**, or the provider may not support the same import/export flow. Do not copy the demo's private key export code into production without proper key protection requirements and mechanisms.

## 7. Generic `EdDSA` vs. Specific Algorithm Names

There are two API usage styles:

**Explicit curve style:**

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
Signature signer = Signature.getInstance("Ed25519");
```

**Generic family style with explicit parameters:**

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("EdDSA");
generator.initialize(NamedParameterSpec.ED448);
Signature signer = Signature.getInstance("Ed448");
```

Both snippets above **are initialization examples only**, assuming the APIs are imported, not standalone programs. The generic style is useful when writing a function that selects a curve at runtime. However, **never assume** `"EdDSA"` always means Ed25519: if not initialized with explicit parameters, the default depends on the provider contract. In a protocol requiring a fixed algorithm, **specify the curve in both key generation and signing** for clarity and auditability.

`NamedParameterSpec.ED25519` and `NamedParameterSpec.ED448` are standard constants available since Java 15. Do not substitute `X25519` or `X448`, as those are parameter sets for key agreement, not EdDSA signing key pairs.

You may choose `Signature.getInstance("EdDSA")` with a provider that infers the variant from the key, but when a protocol specification mandates `Ed25519` or `Ed448`, writing the specific algorithm name is less error-prone. If a provider supports only a subset, handle the error rather than silently switching algorithms.

## 8. Pure EdDSA, Context, and Prehash Are Not Interchangeable

RFC 8032 defines the following modes:

| Curve | Common mode | Meaning |
|---|---|---|
| Ed25519 | **Ed25519** | Pure EdDSA, no context |
| Ed25519 | **Ed25519ctx** | Pure EdDSA with a context for *domain separation* |
| Ed25519 | **Ed25519ph** | Prehash mode defined by RFC 8032; not equivalent to "SHA-256 manually then Ed25519" |
| Ed448 | **Ed448** | Pure EdDSA; may use a context per specification |
| Ed448 | **Ed448ph** | Prehash variant |

Java provides `java.security.spec.EdDSAParameterSpec` (since Java 15) to represent the **prehash flag** and **context `byte[]`**. Per the Javadoc, `new EdDSAParameterSpec(true)` requests prehash mode; `new EdDSAParameterSpec(false, contextBytes)` requests contextualized mode. **Use the same choice on both the signing and verifying sides**, and ensure the protocol and provider support that exact variant.

**Compatibility trap:** **no context** and **an empty context** are not always equivalent modes. The Javadoc warns that omitting a context may differ from passing `new byte[0]`. For Ed25519, this distinction separates pure Ed25519 from Ed25519ctx. When specifying a protocol, explicitly state **mode, context, and encoding**, not just "Ed25519".

### Do Not Prehash Manually and Call It Ed25519ph

Code like:

```java
// THIS DEMONSTRATES THE WRONG WAY IF YOU WANT Ed25519ph:
byte[] digest = java.security.MessageDigest
        .getInstance("SHA-256").digest(messageBytes);
signer.update(digest);
```

This is **not** the **Ed25519ph** algorithm specified in RFC 8032: a plain Ed25519 signer is signing **32 digest bytes constructed by the application**, which differs from the prehashing rules and domain separation of standard `ph` mode. Use `EdDSAParameterSpec` with a well-specified protocol, or use pure mode when appropriate. The snippet above assumes `messageBytes` and `signer` exist and serves solely as a warning, not complete code.

With standard Ed25519, you normally do not need to call `SHA-512` outside JCA; similarly with Ed448, you do not need to run `SHAKE256` yourself. The EdDSA provider performs internal hashing **according to the mode**.

## 9. Key Import/Export and Format Compatibility

Java represents keys with the `PrivateKey` and `PublicKey` interfaces, while serialized bytes follow standard container formats:

- **Public key:** `pair.getPublic().getEncoded()` is typically DER **SubjectPublicKeyInfo/X.509**. Use `new X509EncodedKeySpec(bytes)` when importing.
- **Private key:** `pair.getPrivate().getEncoded()` is typically DER **PKCS#8**. Use `new PKCS8EncodedKeySpec(bytes)` when importing.
- **`KeyFactory`** can be instantiated with `KeyFactory.getInstance("EdDSA")`, or the specific algorithm when supported by the provider.
- **PEM** is a Base64 text presentation with headers/footers wrapping a DER object; Java's `getEncoded()` does not produce PEM text. `X509EncodedKeySpec` is not used to parse a full X.509 certificate.
- **RFC 8410** defines algorithm identifiers for Ed25519/Ed448 in certain X.509 structures and encodings; algorithm metadata must be preserved rather than guessing the curve from byte length alone.

**Private key protection:** PKCS#8 **is not encrypted by default when stored**. In production, prefer KeyStore, HSM/KMS, or suitable secret management; restrict access, logging, backups, and exports. Never hardcode private keys in source code; never reuse the same key pair for **signing** and **key agreement** via ad-hoc conversions.

Public keys must be distributed via an **authenticated** source (certificate chain, signed key registry, pinned config, trusted store API, etc.). If an attacker can substitute the public key during verification, a valid signature under an attacker-created key **does not prove the content came from a trusted party**.

## 10. Digital Signatures Do Not Solve All Application Security

### 10.1. Signature Verification Differs from Authorization

The recipient must not stop at `verify(...) == true`. It must also check:

- Is the public key bound to the right **signer/service**?
- Is that key authorized to sign this **message type**?
- Is the received algorithm in the protocol's **allowlist**?
- Does the message match the expected **context, version, and purpose** of the transaction?
- Is the data still valid (not expired) and not a **replay**?
- If certificates are received, are the trust chain, validity period, policies, and related checks verified?

Do not let the caller freely pick an algorithm name from the payload and use it for verification without enforcing policy. That leads to protocol-level **algorithm confusion / downgrade** vulnerabilities, not flaws in EdDSA math.

### 10.2. Ensuring Domain Separation and Replay Protection

A signature over `"42"` does not clarify what 42 means. A multi-purpose system should sign data bound to **message type, protocol version, environment, intended recipient, and business fields**. You can use RFC contexts if all parties support that mode, or use versioned/canonicalized payload structures per the protocol. **Domain separation does not automatically replace replay protection**: timestamps, nonces, request IDs, or appropriate business state checks are still needed.

### 10.3. Deterministic Signing Does Not Eliminate All Randomness Needs

Pure Ed25519/Ed448 generate deterministic signatures per key and message, avoiding the need to generate a **fresh random nonce per signing operation** as some other signature schemes require. However:

- Initial key generation must still use a cryptographically strong random source.
- Private key quality and protection remain decisive.
- Implementations, providers, and hardware must be evaluated for side-channel resistance, implementation bugs, and key protection.
- Do not log signatures or private keys merely to demonstrate determinism.

### 10.4. Do Not Assume Universal Protocol Support

Just because Ed25519/Ed448 exist in JCA **does not mean** every TLS server, JSON Web Signature library, SSH key parser, X.509 certificate profile, or document-signing service accepts raw JCA signatures. External systems may require specific **OIDs, canonicalized bytes, algorithm identifiers, encodings, key usage extensions, or container structures**.

## 11. Common Errors in Java

| Symptom | Possible cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` | Runtime/provider does not support `Ed25519`, `Ed448`, or `EdDSA` | Check JDK/provider at deploy time, use standard names, configure or report unsupported |
| `InvalidAlgorithmParameterException` on `initialize` | Parameter set incompatible with generator/provider | Use `NamedParameterSpec.ED25519` or `ED448` properly |
| `InvalidKeyException` on `initSign`/`initVerify` | Key belongs to wrong algorithm/curve or rejected by provider | Check key algorithm, format, origin, and provider |
| `verify(...)` returns `false` | Mismatched data, signature, key, or variant | Compare message bytes, key ID, mode, context, and version |
| `SignatureException` on verify | Malformed signature or provider unable to process it | Distinguish format errors from valid/invalid signatures; handle with context |
| Message looks identical but verify fails | Different UTF-8, LF/CRLF, JSON serialization, or Unicode normalization | Define canonicalization clearly and inspect **actual `byte[]`** |
| Ed25519ph incompatible with peer | One side uses plain Ed25519 on manual hash; peer expects standard `ph` mode | Use RFC 8032 mode/prehash/context and test with vectors |
| Public key is 44 bytes instead of 32 | Looking at X.509/SPKI DER rather than a raw public key | Distinguish container encoding from raw keys; use `KeyFactory` |
| Private key `getEncoded()` returns `null` | HSM/keystore provider marks key non-exportable | Sign via key handle/provider; do not force key extraction from HSM |
| Ed448 signature is not 64 bytes | Ed448 produces **114-byte** pure signatures | Do not hardcode 64 for all EdDSA |
| Algorithm accepted locally but rejected by peer | Peer's protocol/profile lacks curve/mode/encoding support | Verify standards and negotiate/allowlist before deployment |
| Confusing `X25519` with `Ed25519` | Mixing key agreement and signing | Use separate key types and algorithms per role |

**Error handling guidance:** exceptions from `Signature` and `KeyFactory` should be categorized into configuration errors, wrong keys, bad encodings, or bad data; never catch `GeneralSecurityException` and return `true`, and never silently fall back to another algorithm.

## 12. Tests Needed Before Release

The test suite for each algorithm/curve should cover:

1. **Positive:** matching key, exact message bytes, matching mode → `verify == true`.
2. **Tampered message:** modify one byte of the message → `verify == false` when the signature remains structurally valid.
3. **Wrong key:** generate another key pair on the same curve and use its public key → fails to verify the old signature.
4. **Wrong curve/mode:** test mismatched algorithm, prehash, or context → must not be treated as valid; failures may surface as `InvalidKeyException`, `SignatureException`, `InvalidAlgorithmParameterException`, or `false` depending on scenario/provider.
5. **Encoding:** roundtrip X.509 public keys and PKCS#8 private keys through `KeyFactory` when export is permitted; resulting keys remain usable.
6. **Size:** verify pure Ed25519 signatures are **64 bytes** and Ed448 signatures are **114 bytes**, without confusing signature sizes with **key container** sizes.
7. **Cross-provider/interoperability:** test between Java and external libraries/protocols, especially when signing/verifying on HSMs, KMS, or different JDKs.
8. **Version/metadata:** test algorithm/curve and key ID policy; reject disallowed algorithms, unrecognized modes, or out-of-policy payloads.
9. **Operational:** verify private keys are never logged and exports/backups are protected per procedure.

The example in Section 6 verifies deterministic invariants (lengths, verification, and key import) without hardcoding a fixed hex signature because a fresh key pair is generated on each run. When testing **fixed test vectors**, use RFC 8032 vectors with standard keys and messages, or trusted vectors matching the exact mode.

## 13. Conclusion: Choose the Right Variant, Not Just an Algorithm Name

- **Ed25519**: well-balanced choice when **~128-bit classical security**, 64-byte signatures, performance, and broad practical compatibility are desired.
- **Ed448**: suitable when **~224-bit classical security** is required, 114-byte signatures are acceptable, and all endpoints confirm support.
- **Both**: EdDSA digital signatures—not encryption, key agreement, or post-quantum protection.
- **In Java**: explicitly specify `NamedParameterSpec.ED25519`/`ED448`, generate keys on the proper curve, sign and verify with the matching `Signature`, and manage encodings and secrets per contract.
- **In protocols**: math alone is not enough; **trusted public keys**, exact **message bytes**, matching **mode/context**, algorithm allowlists, and verified interoperability determine whether a deployment is secure and operable.

### Applicable Official Documentation

- [RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://www.rfc-editor.org/rfc/rfc8032.html): Ed25519, Ed448, modes, and test vectors.
- [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, X448](https://www.rfc-editor.org/rfc/rfc8410.html): key/certificate formats and OIDs.
- [Oracle Java SE 26 — `Signature`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html), [`KeyPairGenerator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyPairGenerator.html), [`KeyFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyFactory.html).
- [Oracle Java SE 26 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/NamedParameterSpec.html), [`EdDSAParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/spec/EdDSAParameterSpec.html).
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): JCA algorithm names.
- [JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): feature introduced in Java 15, still supported today.
