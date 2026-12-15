# X.509 SubjectPublicKeyInfo and PKCS#8 for EdEC Keys (Java 15+)

## 1. Why Do EdEC Keys Need Encoding Formats?

Java 15 officially introduced **EdDSA** support into JCA with two digital signature variants: **Ed25519** and **Ed448**. After calling `KeyPairGenerator.generateKeyPair()`, a program holds two objects:

- **Public key:** used to verify signatures; can be distributed when the recipient knows how to authenticate the key's origin.
- **Private key:** used to sign; this data must be protected and never written to logs.

Java `PublicKey` or `PrivateKey` objects live in memory, yet many applications need to **exchange or restore keys** across files, protocols, libraries, or other systems. Two standard structures solve this need:

- **X.509 SubjectPublicKeyInfo (SPKI):** an ASN.1 structure used to represent a **public key**, containing algorithm information and public key data.
- **PKCS#8:** an ASN.1 structure used to represent a **private key**, containing algorithm information and private key data.

With JCA and exportable EdEC keys, `getFormat()` on the public key is typically `"X.509"`, and on the private key is typically `"PKCS#8"`. Both are usually exported by `getEncoded()` as **DER bytes**.

**Core focus:** SPKI/PKCS#8 are key representation formats; **Ed25519/Ed448 are digital signature algorithms**. An encoding format does not replace the algorithm and does not by itself provide security protection for a private key.

## 2. Distinguishing Easily Confused Names

| Concept | What does it contain or do? | Is it an EdEC key in a form importable by KeyFactory? |
| --- | --- | --- |
| Raw Ed25519 public-key bytes | Public point data per RFC 8032 | **Not yet** SPKI DER; lacks ASN.1 structure and OID |
| X.509 **SubjectPublicKeyInfo** | AlgorithmIdentifier + public-key BIT STRING | **Yes**; use `X509EncodedKeySpec` |
| X.509 **certificate** | Subject, issuer, validity, SPKI, extensions, certificate signature... | **Not just SPKI**; needs `CertificateFactory` if input is a certificate |
| Raw private seed/bytes | Algorithm-specific secret material | **Not yet** PKCS#8 DER |
| **PKCS#8** private key | PrivateKeyInfo/OneAsymmetricKey with algorithm and private-key data | **Yes**; use `PKCS8EncodedKeySpec` when unencrypted |
| **Encrypted** PKCS#8 | Private-key bytes structure protected by an encryption mechanism | **Cannot be imported directly** via `PKCS8EncodedKeySpec` before decryption |
| `KeyPair` | Two `PublicKey` and `PrivateKey` objects of the same pair | Java object; not a single byte format |
| PEM | Base64-encoded DER wrapped with BEGIN/END markers | Must strip markers and Base64-decode to obtain DER bytes |

**SPKI is not an X.509 certificate**: it does not contain enough identity attestation information. Even when a signature verifies against an SPKI public key, the recipient still needs to know which trusted entity that key belongs to.

**PKCS#8 does not mean the private key is encrypted:** a PKCS#8 `PrivateKey.getEncoded()` can allow anyone possessing those bytes to recover the private key. Base64 or PEM does not replace encryption or an HSM/KMS.

## 3. X.509 SubjectPublicKeyInfo Structure

Per RFC 8410 and X.509 ASN.1:

```text
SubjectPublicKeyInfo ::= SEQUENCE {
    algorithm         AlgorithmIdentifier,
    subjectPublicKey  BIT STRING
}
```

- `algorithm` identifies the key type via an OID such as Ed25519 or Ed448.
- `subjectPublicKey` holds the RFC 8032 byte-form public-key data inside a `BIT STRING`.

DER data exported from a public key contains both **the ASN.1 wrapper and the algorithm identifier**, not just coordinates or point bytes. Therefore, a raw key array cannot be passed directly into `new X509EncodedKeySpec(rawKeyBytes)` without proper SPKI encoding.

### 3.1. OIDs per RFC 8410

| Algorithm | OID | Purpose |
| --- | --- | --- |
| **Ed25519** | `1.3.101.112` | EdDSA signature |
| **Ed448** | `1.3.101.113` | EdDSA signature |
| X25519 | `1.3.101.110` | XDH key agreement |
| X448 | `1.3.101.111` | XDH key agreement |

**Important rule:** the `parameters` field in `AlgorithmIdentifier` for the four OIDs above **must be absent**. Do not insert ASN.1 `NULL` for Ed25519/Ed448. This rule is explicitly stated by RFC 8410 and remains in effect today.

In particular, **Ed25519 is not X25519**: one is for digital signatures, the other for key agreement. Changing the OID or algorithm name in code does not transform the nature of the key.

## 4. PKCS#8 Structure for EdEC Private Keys

PKCS#8 stores the private key **together with algorithm information**. The `PrivateKeyInfo` / `OneAsymmetricKey` structures have the conceptual form:

```text
PrivateKeyInfo / OneAsymmetricKey ::= SEQUENCE {
    version,
    privateKeyAlgorithm,
    privateKey OCTET STRING,
    ... optional fields
}
```

For Ed25519/Ed448 per RFC 8410, `privateKey` contains a `CurvePrivateKey ::= OCTET STRING` value; that is, the private-key material is **wrapped inside an ASN.1 OCTET STRING** of the PKCS#8 structure. A raw seed is not automatically a PKCS#8 file.

For example, if an application receives a 32-byte raw Ed25519 seed, it must **not** assume:

```java
// Wrong when rawSeed is not PKCS#8 DER:
new PKCS8EncodedKeySpec(rawSeed);
```

If genuinely using a seed/raw material, you need a `KeySpec` compatible with the algorithm and provider or conversion via a library that properly implements RFC 8410. For keys already generated by JCA and exportable, the simplest approach is retrieving PKCS#8 DER directly from `privateKey.getEncoded()`.

## 5. JCA APIs to Use

| API | Role |
| --- | --- |
| `KeyPairGenerator.getInstance("Ed25519")` | Generates Ed25519 public/private keys |
| `KeyPairGenerator.getInstance("Ed448")` | Generates Ed448 public/private keys |
| `KeyPair.getPublic()` | Returns `PublicKey` |
| `KeyPair.getPrivate()` | Returns `PrivateKey` |
| `Key.getFormat()` | Name of the key's encoding format, may be `null` |
| `Key.getEncoded()` | Encoded bytes of the key; may be `null` if the provider disallows export |
| `X509EncodedKeySpec` | Holds DER bytes of **public-key SPKI** |
| `PKCS8EncodedKeySpec` | Holds DER bytes of **unencrypted private-key PKCS#8** |
| `KeyFactory.getInstance("Ed25519")` | Selects factory for the Ed25519 key algorithm |
| `KeyFactory.generatePublic(...)` | Creates `PublicKey` from a public KeySpec |
| `KeyFactory.generatePrivate(...)` | Creates `PrivateKey` from a private KeySpec |
| `Signature` | Verifies key re-import by signing/verifying |

A snippet used inside a **method or test** with appropriate imports and exception handling:

```java
KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();

byte[] spkiDer = pair.getPublic().getEncoded();   // X.509 SPKI
byte[] pkcs8Der = pair.getPrivate().getEncoded(); // PKCS#8

KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(spkiDer));
PrivateKey privateKey = factory.generatePrivate(
        new PKCS8EncodedKeySpec(pkcs8Der));
```

**Point to remember:** The name passed to `KeyFactory.getInstance(...)` is the **algorithm name**, such as `"Ed25519"`, not `"X.509"` or `"PKCS#8"`. The two formats are selected via the **KeySpec class**.

If you choose the wrong `KeySpec` type, supply corrupted bytes, or mismatch the algorithm, `generatePublic` / `generatePrivate` may throw `InvalidKeySpecException`.

## 6. Complete Java 17+ Program: Exporting/Importing Ed25519 and Ed448

The standalone example below:

1. Generates Ed25519 and Ed448 key pairs using `KeyPairGenerator`.
2. Exports the public key as **SPKI DER** and private key as **PKCS#8 DER**.
3. Imports both via `KeyFactory`.
4. Signs with the imported private key and verifies with the imported public key.
5. Attempts to verify the signature against an altered message.

Create the file **`EdECEncodingRoundTripDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public class EdECEncodingRoundTripDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        roundTrip("Ed25519");
        roundTrip("Ed448");
    }

    static void roundTrip(String algorithm) throws GeneralSecurityException {
        KeyPair pair = KeyPairGenerator.getInstance(algorithm).generateKeyPair();

        byte[] spkiDer = pair.getPublic().getEncoded();
        byte[] pkcs8Der = pair.getPrivate().getEncoded();
        if (spkiDer == null || pkcs8Der == null) {
            throw new IllegalStateException("Key material is not exportable");
        }

        KeyFactory factory = KeyFactory.getInstance(algorithm);
        PublicKey importedPublic = factory.generatePublic(
                new X509EncodedKeySpec(spkiDer));
        PrivateKey importedPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(pkcs8Der));

        byte[] message = "verify round trip".getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(importedPrivate);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(importedPublic);
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        verifier.initVerify(importedPublic);
        verifier.update("modified message".getBytes(StandardCharsets.UTF_8));
        boolean tamperedValid = verifier.verify(signature);

        System.out.println(algorithm
                + " publicFormat=" + pair.getPublic().getFormat()
                + " privateFormat=" + pair.getPrivate().getFormat()
                + " restoredAndValid=" + valid
                + " changedMessageValid=" + tamperedValid);
    }
}
```

Run with JDK 17 or newer:

```bash
javac --release 17 EdECEncodingRoundTripDemo.java
java EdECEncodingRoundTripDemo
```

**Exact stdout** verified with JDK 24's SunEC provider when compiled with `--release 17`:

```text
Ed25519 publicFormat=X.509 privateFormat=PKCS#8 restoredAndValid=true changedMessageValid=false
Ed448 publicFormat=X.509 privateFormat=PKCS#8 restoredAndValid=true changedMessageValid=false
```

### 6.1. Explaining the Output

- `publicFormat=X.509`: the public key is encoded as **SubjectPublicKeyInfo DER**.
- `privateFormat=PKCS#8`: the private key is encoded as **PKCS#8 DER**.
- `restoredAndValid=true`: the re-imported keys remain a valid pair compatible with the signature algorithm.
- `changedMessageValid=false`: altered data cannot be verified with the old signature.
- The code **does not print private key bytes** or signatures; each key-pair generation creates new data, so stdout cannot be expected to contain a fixed private key.

`getFormat()` names and key exportability depend on the provider. The program was verified with the standard built-in provider; an HSM/KMS may disallow exporting the private key, in which case the `pkcs8Der == null` check intentionally blocks the round-trip.

## 7. DER and PEM: Do Not Pass PEM Text Directly into KeySpec

**DER** is the binary encoding of ASN.1. **PEM** is a Base64 text form with opening/closing lines. Common markers:

| PEM Marker | Object |
| --- | --- |
| `BEGIN PUBLIC KEY` | SPKI public key, typically usable with `X509EncodedKeySpec` after decoding |
| `BEGIN PRIVATE KEY` | **Unencrypted** PKCS#8 private key |
| `BEGIN ENCRYPTED PRIVATE KEY` | Encrypted private key; must be decrypted with an appropriate mechanism first |
| `BEGIN CERTIFICATE` | Full X.509 certificate, not a standalone SPKI |
| `BEGIN OPENSSH PRIVATE KEY` | OpenSSH key format, not automatically PKCS#8 |

PEM is **text**, not DER bytes. If a program reads a PEM file with `Files.readString(...)`, it must verify the right marker, extract the Base64 body, decode to DER, and only then pass it to `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` or an appropriate parser API.

Illustrative snippet creating PEM for a **public key**, placed inside a method once `spkiDer` is available:

```java
import java.util.Base64;

// Example used inside a method, not a standalone Java file.
String body = Base64.getMimeEncoder(64, new byte[] {'\n'})
        .encodeToString(spkiDer);

String pem = "-----BEGIN PUBLIC KEY-----\n"
        + body + "\n-----END PUBLIC KEY-----\n";
```

When importing, do **not** pass the UTF-8 bytes of the entire `pem` into `new X509EncodedKeySpec(...)`; you must Base64-decode back to **SPKI DER**. For systems handling multiple PEM/encrypted key variants, use a maintained parser rather than writing an ad-hoc manual parser.

### 7.1. Unencrypted PKCS#8 Does Not Protect Secrets

A `BEGIN PRIVATE KEY` PEM file containing Base64 of PKCS#8 DER **does not mean the private data is encrypted**. Anyone who can read the file can recover the key if the format and algorithm are supported.

Do not store private keys in source code, logs, screenshots, telemetry, or real test documents. Use a keystore/vault/KMS/HSM per policy; if the private key cannot be exported from an HSM, use it directly via the provider to sign rather than trying to export PKCS#8.

## 8. Raw Keys Are Not SPKI/PKCS#8

Two common confusions:

**Confusion 1 — 32-byte Ed25519 public key:**

Per RFC 8032, an Ed25519 public key has a 32-byte raw representation, and Ed448 is 57 bytes. However, **SPKI DER is longer** due to the AlgorithmIdentifier, ASN.1 SEQUENCE, and BIT STRING. If an API states it returns a "32-byte public key," do not conclude those bytes are already X.509 SPKI.

**Confusion 2 — private seed as PKCS#8:**

Raw seed/private-key bytes are **algorithm secret material**; PKCS#8 is a structure carrying that data along with AlgorithmIdentifier and standard fields. Passing a raw seed into `PKCS8EncodedKeySpec` does not automatically wrap it in valid ASN.1.

Do not guess key types from `encoded.length`, and do not prepend/strip a few prefix bytes to bypass `InvalidKeySpecException`. If you must interface with raw-key APIs, use a `KeySpec`/library that explicitly supports raw formats while validating the curve and security policy.

## 9. Keys Can Be Non-Exportable: `getEncoded() == null`

In Java, `Key.getEncoded()` is allowed to return `null` if the key does not support an encoding format. Common cases are keys managed by hardware security devices or providers with a **non-extractable** policy.

For such a private key:

- Do not treat `null` as a "corrupted curve" or "empty private key."
- Do not print or serialize the key object via `toString()` looking for raw bytes.
- Use `Signature.initSign(privateKey)` through a supporting provider rather than attempting to export PKCS#8.
- The public key may be exported separately if permitted by the provider so the counterparty can verify signatures.

Every example calling `getEncoded()` must **check for null** when operating across multiple providers. The demo explicitly stops before constructing `EncodedKeySpec` if export is unavailable.

## 10. Importing Keys via KeyFactory: Errors to Classify

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` with `KeyFactory.getInstance("Ed448")` | Provider does not support the algorithm | Check JDK and provider list; use a valid provider |
| `InvalidKeySpecException` in `generatePublic` | Bytes are not SPKI DER, wrong OID, or corrupted structure | Confirm input is SPKI, not PEM text/certificate/raw point |
| `InvalidKeySpecException` in `generatePrivate` | Bytes are not unencrypted PKCS#8 DER, wrong curve, or malformed | Check PKCS#8/EncryptedPrivateKeyInfo/OpenSSH/raw key |
| `getEncoded() == null` | Key is non-exportable or has no encoding | Respect provider policy; use key directly |
| `Signature.initSign` / `initVerify` key error | Wrong algorithm/curve or provider rejects the key | Confirm Ed25519/Ed448 and key type |
| `Signature.verify(signature) == false` | Message, signature, or public key mismatch | Compare exact message bytes and ensure public key is trusted |
| SPKI import succeeds but mistaken for certificate identity | SPKI has no subject/issuer/chain | Requires separately verified certificate/registry/pinning |

**Wrong example** (illustrative of API misuse only):

```java
KeyFactory.getInstance("X.509"); // "X.509" is a format, not an algorithm
```

**Right example** (placed inside a method with `spkiDer` and exception handling):

```java
KeyFactory factory = KeyFactory.getInstance("Ed25519");
PublicKey publicKey = factory.generatePublic(new X509EncodedKeySpec(spkiDer));
```

`KeyFactory` may support the generic name `"EdDSA"` depending on the provider, though `"Ed25519"` or `"Ed448"` is more appropriate when the curve is explicitly determined.

## 11. Security and Interoperability When Exchanging Keys

When bringing SPKI/PKCS#8 into real applications:

1. **Know the data type before parsing.** An X.509 certificate and a standalone SPKI both use ASN.1, yet their parsers and purposes differ.
2. **Respect OIDs.** Ed25519 `1.3.101.112`, Ed448 `1.3.101.113`; per RFC 8410, `AlgorithmIdentifier` must have absent parameters.
3. **Do not mix EdDSA with XDH.** Ed25519/Ed448 are for signatures; X25519/X448 are for key agreement.
4. **Protect private material.** Exportable PKCS#8 is sensitive data. Base64 does not encrypt; keystores, HSMs, or vaults need appropriate protection policies.
5. **Trust public keys only from authenticated sources.** A valid signature against a public key does not by itself prove the signer's identity.
6. **Validate bytes before building a KeySpec.** DER, PEM, raw point/seed, and encrypted PKCS#8 must not be treated as the same format.
7. **Verify providers in the runtime environment.** Some JDKs have Ed25519 while Ed448 or export policies may differ. Avoid relying on internal implementation details.
8. **Use standard APIs.** `getEncoded()`, `KeyFactory`, `X509EncodedKeySpec`, and `PKCS8EncodedKeySpec` help avoid manipulating ASN.1/OIDs by hand.

A key pair can sign/verify properly after a round-trip yet remain **insecure** if the private key was exposed, private bytes were stored unprotected, or the public key's origin was never authenticated.

## 12. Summary and Quick Checklist

| What do you want to do? | What to use? |
| --- | --- |
| Generate Ed25519/Ed448 key pair | `KeyPairGenerator.getInstance("Ed25519")` / `"Ed448"` |
| Export public key (when provider permits) | `pair.getPublic().getEncoded()` → **X.509 SPKI DER** |
| Export private key (when provider permits) | `pair.getPrivate().getEncoded()` → **PKCS#8 DER** |
| Import public key | `KeyFactory.generatePublic(new X509EncodedKeySpec(der))` |
| Import unencrypted private key | `KeyFactory.generatePrivate(new PKCS8EncodedKeySpec(der))` |
| Convert DER to PEM | Base64 + properly formatted markers; does not make secrets safer |
| Have a certificate instead of SPKI | Use `CertificateFactory`, then retrieve public key from the validated certificate |
| Have an encrypted private key | Use supported decryption/key protection; do not feed directly into `PKCS8EncodedKeySpec` |
| Non-exportable key | Use provider/keystore/HSM to operate directly; do not demand private key DER |

**Key takeaway:** X.509 SPKI represents a **public key**; PKCS#8 represents a **private key**. Both are typically **ASN.1 DER with an AlgorithmIdentifier**, not raw key bytes. The EdEC key encoding and import APIs in Java 15+ remain valid in modern Java.

## 13. Valid References

- [RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, X448](https://www.rfc-editor.org/rfc/rfc8410.html): OIDs, AlgorithmIdentifier, SPKI/private key formats, *parameters absent* requirement.
- [RFC 8032 — Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): Ed25519/Ed448 key and signature representations.
- [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (Java 15)](https://openjdk.org/jeps/339): milestone of official EdDSA support.
- [Oracle Java SE 27 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): `KeyFactory`, KeySpecs, `X.509` and `PKCS#8` formats.
- [Oracle Java SE 27 — KeyFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html): `generatePublic`/`generatePrivate`.
- [Oracle Java SE 27 — X509EncodedKeySpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): how to use SPKI public keys.
- [Oracle Java SE 27 — PKCS8EncodedKeySpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): how to use private-key DER.
- [Oracle Java SE 27 — Security Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): Ed25519/Ed448 and built-in JCA implementations.

This lesson uses only official Java APIs still supported today; it does not rely on legacy mechanisms, expired preview features, or unsafe hand-rolled DER construction.