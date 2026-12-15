# Validating algorithm parameters in digital signatures

> **Chapter:** Digital signatures  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — managing the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, KMS/HSM, envelope encryption, authorization, and auditing to protect keys securely.

## 1. Learning objectives

After this lesson, you can:

1. Explain what **algorithm parameters** are in digital signatures and why `Signature.verify(...)` returning `true` **is insufficient** to conclude a transaction or document is trustworthy.
2. Verify consistency across **signature scheme, hash, padding, MGF, salt length, curve, key type, signature encoding**, and security policy.
3. Distinguish parameters of **RSA-PSS**, **RSA PKCS#1 v1.5**, **ECDSA**, and **Ed25519/EdDSA**.
4. Identify bugs from **algorithm confusion**, **downgrade**, ignoring metadata parameters, mishandling ASN.1, and trusting unauthenticated public keys.
5. Apply explicit **RSA-PSS configuration in Java JCA/JCE**; understand requirements to validate metadata and keys before verifying.
6. Design signature verification flows in **JWS/JWT, X.509 certificates, and signed files**, avoiding reliance on attacker-declared data.
7. Connect parameter validation to the **signing key lifecycle**, KMS/HSM key management, auditing, and incident response.

## 2. What are algorithm parameters?

Digital signatures generally involve a **private key to sign** and a **public key to verify**. Yet the instruction "verify the signature with the public key" omits crucial details: the program must know the **exact signature mechanism, message processing rules, and signature format**.

For example, a data package may supply:

```text
message
signature bytes
key reference / certificate
signature algorithm identifier
algorithm parameters / profile
version and message-format metadata
```

**Algorithm parameters** are the values or settings that specify precisely how an algorithm executes, such as:

- RSA-PSS: message hash function, **mask generation function (MGF)** and MGF hash, salt length, trailer field.
- ECDSA: elliptic curve/group of the key, hash used for the message, encoding of the `(r, s)` pair.
- EdDSA: **Ed25519, Ed448** variants and message-handling rules per specific mode; do not add arbitrary hash parameters yourself.
- Signature-carrying protocols: mapping identifiers such as `PS256`, `ES256`, or `EdDSA` to an exact configuration; version, protected fields, and data serialization rules.

**Not every parameter travels as an independent field inside the signature.** Some are fixed by standards/profiles or bound to the key type. The verifier's job is to **verify the actual combination used** complies with policy and protocol format.

### 2.1. A signature has multiple layers to inspect

```mermaid
flowchart TD
    A["Message + signature + metadata"] --> B["Parse format strictly"]
    B --> C["Identify permitted algorithm/profile per policy"]
    C --> D["Pick trusted public key, check key type and purpose"]
    D --> E["Validate hash, MGF, salt, curve, encoding, and other parameters"]
    E --> F["Determine exact signed message bytes"]
    F --> G["Execute signature verification operation"]
    G --> H{"Verification succeeded?"}
    H -->|"No"| I["Reject and log security error"]
    H -->|"Yes"| J["Check identity, permissions, expiration, status, and business logic"]
    J --> K["Accept only when all checks pass"]
```

A `true` return from cryptographic verification confirms only that **the signature matches a key and algorithm over a given byte sequence**. It **does not automatically** prove the key belongs to the right person, the certificate is unrevoked, the signer has authority to act, or the message was not replayed.

### 2.2. Example bug when "letting the library guess"

Suppose policy requires a partner to sign using **RSA-PSS with SHA-256, MGF1-SHA-256, and a 32-byte salt**. If the app simply reads `"RSA"` and initializes a default verifier, it might:

- Use the wrong scheme (RSA PKCS#1 v1.5 instead of RSA-PSS).
- Fail to check the required hash or MGF.
- Use a default salt length mismatched with policy.
- Accept an out-of-policy key type or key length.
- Log `"RSA signature valid"` without knowing which scheme the verifier actually ran.

**Specifying and validating parameters explicitly** is a security step, not just programming boilerplate.

## 3. Distinguishing algorithm, scheme, parameters, key, and encoding

| Concept | Example | Question to answer |
| --- | --- | --- |
| **Underlying algorithm** | RSA, elliptic curve | Which mathematical operation/key family is used? |
| **Signature scheme** | RSASSA-PSS, RSASSA-PKCS1-v1_5, ECDSA, Ed25519 | What is the exact signing and verification mechanism? |
| **Hash/message processing** | SHA-256, SHA-384, Ed25519 internal rules | How are message bytes processed? |
| **Scheme parameters** | RSA-PSS MGF1/hash/saltLen; ECDSA curve from key | Which values govern signing and verification? |
| **Public key** | RSA 3072-bit, EC P-256, Ed25519 | Does the key have the right type, strength, and identity binding? |
| **Signature encoding** | ASN.1 DER `SEQUENCE(r,s)`; raw `r \|\| s` | Which format must signature bytes be parsed as? |
| **Protocol identifier** | JWS `PS256`/`ES256`, X.509 AlgorithmIdentifier | Which standard maps metadata to a valid parameter set? |
| **Trust policy** | Allow only `PS256` with approved issuer's key | Which combination is **permitted** in this context? |

A frequent mistake is seeing **RSA-2048** or **P-256** and assuming you know the full signature configuration. In reality, the same RSA key can pair with different signature schemes; the same EC key can be used with different hashes across standards, yet the app must still constrain policy and format.

### 3.1. Signature hashes are not password hashes

**SHA-256** is an appropriate building block in many digital signature schemes. The rule "do not use single-pass SHA-256 to store passwords" does not forbid SHA-256 in signatures.

- Storing passwords requires **expensive password hashing/KDFs** like Argon2id due to low password entropy.
- In signatures, hashes are used per **signature scheme specification**, typically needing fast computation and appropriate cryptographic collision resistance.
- Never replace SHA-256 with Argon2id inside RSA-PSS, ECDSA, or EdDSA.

## 4. RSA-PSS: parameter group that must match exactly

**RSA-PSS (RSASSA-PSS)** is an RSA signature scheme with probabilistic encoding using a hash function and mask generation function (MGF) under explicit parameters. Parameters **must be interpreted and applied identically across signer, metadata, and verifier**.

| Parameter | Example in a `PS256` profile | Purpose |
| --- | --- | --- |
| Signature scheme | RSASSA-PSS | Selects signing/verification mechanism |
| Message hash | SHA-256 | Hashes message per scheme |
| MGF | MGF1 | Generates mask for PSS encoding |
| MGF1 digest | SHA-256 | Internal hash of MGF1 |
| Salt length | 32 bytes | PSS salt length in this profile |
| Trailer field | `0xBC`, commonly represented as `1` in APIs | PSS encoding termination rule |
| RSA key | Sufficiently strong public/private key | Key must match scheme and policy |

**`PS256` in JWS** specifies RSASSA-PSS with SHA-256, MGF1 using SHA-256, and a salt length equal to the SHA-256 digest length, i.e., **32 bytes**. These numbers belong to the `PS256` profile; not every standalone RSA-PSS case is forced to use the same salt length.

### 4.1. Message hash and MGF1 hash can be mismatched

A common misconfiguration is:

```text
message digest = SHA-256
MGF = MGF1
MGF1 digest = SHA-1       <-- violates PS256 policy
salt length = 32
```

If code checks only `message digest`, it can **miss MGF1 digest**. The two parameters are distinct values and must both be verified per profile. The safe practice is selecting the **complete combination** per approved standard rather than letting a library pick a default MGF1.

### 4.2. RSA-PSS salt differs from password-hashing salt

These are two separate concepts:

- **RSA-PSS salt:** part of **signature encoding**; its length is fixed by scheme/profile. The verifier may need to know the salt length when checking the signature.
- **Password hashing salt:** per-password value defending against precomputed hash tables and identical hashes; associated with Argon2id/PBKDF2.

Do not apply a "16-byte password salt" policy to `PSSParameterSpec`. For JWS `PS256`, the 32-byte salt length is mandated by the profile, not chosen randomly by the application.

### 4.3. ASN.1 defaults do not mean modern policy compliance

In PKCS #1 / RFC 8017's `RSASSA-PSS-params` structure, the ASN.1 specification defaults correspond to **SHA-1, MGF1 with SHA-1, saltLength 20, and trailerField 1**. If a parser applies defaults for omitted fields, those values **do not automatically satisfy** policies requiring SHA-256/MGF1-SHA-256/salt 32.

With X.509 certificates and `AlgorithmIdentifier`, follow **RFC 4055 and the corresponding profile** regarding parameter presence/encoding in `id-RSASSA-PSS`. Never assume omitted fields can automatically be replaced by whatever configuration the system prefers.

**Practical rule:** parsers must extract exact parameters, verifiers must check against allowlists/profiles, and signers must emit matching metadata. **Successful parsing** does not prove the parameters are permitted.

### 4.4. PSS signatures cannot be verified arbitrarily with `"SHA256withRSA"`

In many JCA providers, `SHA256withRSA` denotes **RSASSA-PKCS1-v1_5** with SHA-256, not PSS. For RSA-PSS, use `RSASSA-PSS` with an explicit `PSSParameterSpec` or an equivalent provider API configuration after confirming support.

Never try multiple schemes sequentially until one returns `verify = true`. Fallback behavior like "try PKCS#1 v1.5 first, otherwise try PSS" defeats algorithm policy and creates confusion/downgrade risks.

## 5. RSA PKCS#1 v1.5: do not confuse padding and hash

**RSASSA-PKCS1-v1_5** is a different signature scheme from RSA-PSS. It specifies how a message hash encodes into a `DigestInfo` structure prior to the RSA operation.

For example, **`SHA256withRSA`** in Java usually points to PKCS#1 v1.5 signing/verifying using SHA-256.

Verify:

1. **Scheme** is PKCS#1 v1.5 if that is an allowed profile; never confuse with RSA-PSS or RSA encryption `RSA/ECB/OAEP...`.
2. **Digest** matches policy; disallow SHA-1/MD5 if prohibited in that context.
3. **Key type and modulus length** satisfy requirements.
4. **Format and parser** follow the RFC; reject truncated `DigestInfo` structures, trailing bytes, or loose padding checks.
5. Verified message byte sequence **matches** the signed message.

**Never write "RSA-decrypt the signature and compare the hash"** in place of `Signature.verify`. Padding structure and signature encoding must be checked by a vetted cryptographic library.

### 5.1. Can RSA PKCS#1 v1.5 be used?

Some existing systems/certificates still use it. Whether to accept it depends on **protocol, applicable standards, risk policy, and compatibility requirements**. For new systems, standardized and supported RSA-PSS profiles may be preferred; however, never "rename" legacy signatures to PSS or silently fall back just to preserve compatibility.

## 6. ECDSA: validating curve, digest, and signature encoding

**ECDSA** uses an elliptic-curve key pair and produces a signature consisting of two integers `r` and `s`. The verifier must know the key's curve/group, message processing rules, and signature format.

### 6.1. Common profiles

| Profile | Expected key/curve | Digest | JWS encoding |
| --- | --- | --- | --- |
| `ES256` | EC P-256 / `secp256r1` | SHA-256 | Raw `r \|\| s`, 64 bytes |
| `ES384` | EC P-384 / `secp384r1` | SHA-384 | Raw `r \|\| s`, 96 bytes |
| `ES512` | EC P-521 / `secp521r1` | SHA-512 | Raw `r \|\| s`, 132 bytes |

JWS `ES512` signature length is **132 bytes**, because each `r` and `s` component is **66 bytes** on the P-521 curve. Do not assume `"512"` in `ES512` means a 512-bit key or 512-bit signature.

In X.509, CMS, and other cryptographic APIs, mappings/encodings may differ. Verifiers must **follow the protocol's format** rather than forcing JWS encoding onto every ECDSA signature.

### 6.2. ASN.1 DER vs. raw `r || s`

Many ECDSA APIs in Java JCA, such as `Signature.getInstance("SHA256withECDSA")`, work with ASN.1 DER encoding:

```text
ECDSA-Sig-Value ::= SEQUENCE {
    r INTEGER,
    s INTEGER
}
```

In JWS `ES256`, signature bytes are **32 bytes `r` + 32 bytes `s`**, not DER. Passing raw `r||s` directly to a Java API expecting DER will fail verification, even when the signature is valid under JWS.

Convert **accurately, strictly, and unambiguously** between the two formats. When parsing DER:

- Reject negative `INTEGER`s, invalid `r`/`s`, or non-canonical encodings when required by standard.
- Validate exact structure and **reject trailing bytes**.
- Validate `1 <= r < n` and `1 <= s < n` per scheme rules; let a vetted library perform that math.
- Convert from JWS raw only when matching the **exact length** of each profile.

Never write an ASN.1 parser by slicing fixed byte offsets from a DER buffer without understanding length encoding and leading `0x00` padding bytes required for non-negative `INTEGER`s.

### 6.3. Validating curve goes beyond bit length

Checking `"256-bit EC key"` is **insufficient** to prove it is **P-256** under the `ES256` profile. The curve must be identified via **trusted parameters/identifiers**, not merely coordinate field length.

For externally imported EC keys, use a library/device that validates **format, public-key point, and curve membership** per supported rules. Never accept an arbitrary public key simply because its coordinates have enough bytes.

Key stores, certificates, and verification policies must agree on an allowlist of curves. Never fall back from `P-256` to another curve of similar bit size.

### 6.4. ECDSA nonces are a critical signer responsibility

ECDSA uses an ephemeral secret **`k` (per-signature nonce)**. If the signer reuses `k` or generates predictable `k` under dangerous conditions, the **ECDSA private key can be derived** from signatures.

This is neither the public `nonce` of AES-GCM nor the `salt` of RSA-PSS.

- Prefer signing libraries with proper CSPRNGs or standardized deterministic ECDSA, such as RFC 6979 per appropriate profile.
- Never generate `k` from timestamps, predictable counters, `Math.random()`, or weak entropy.
- Test and monitor implementations/HSMs; never assume safety merely because signatures verify.

Verifiers usually **cannot prove** from a valid signature that the nonce was generated properly. Validating algorithm parameters must therefore pair with implementation controls **on the signing side**.

### 6.5. "Low-S" and canonical signatures

In ECDSA, some systems admit multiple mathematically valid signature representations involving `s` and `n - s`. Certain protocols mandate a **low-S** rule for canonical representation; this rule **does not automatically apply to all** ECDSA usage.

If the protocol requires low-S, the verifier must enforce it per profile. If not required, do not arbitrarily reject valid protocol signatures merely because a library produced the other representation.

## 7. Ed25519 and EdDSA: do not attach SHA-256 or wrong parameters yourself

**EdDSA** is a family of signature mechanisms over Edwards curves; **Ed25519** and **Ed448** are specific algorithms. They have distinct message/key processing rules and encodings.

### 7.1. Ed25519 differs from RSA-PSS and ECDSA

Ed25519 does not require the application to supply a `hash + MGF1 + saltLen` tuple like RSA-PSS. A call such as:

```java
Signature verifier = Signature.getInstance("Ed25519");
```

selects the **Ed25519 algorithm** per provider capability, not `"ECDSA + SHA-512"`. Do not assume an API named `SHA256withEd25519` is valid, and never pre-hash content before calling Ed25519 when the protocol uses standard (*pure*) Ed25519.

### 7.2. Ed25519, Ed25519ph, and context are not interchangeable

RFC 8032 distinguishes variants such as:

- Standard **Ed25519**.
- **Ed25519ph**: variant with specified prehash processing, **not equivalent** to an application computing `SHA512(message)` and signing with standard Ed25519.
- **Ed25519ctx**: context mechanism per spec.

If the protocol requires standard Ed25519, accept only that exact variant. Software arbitrarily adding prehash or context causes **broken signatures, protocol confusion, or incompatibility**.

### 7.3. `AlgorithmIdentifier` in X.509/PKIX

Under RFC 8410, when using **Ed25519 or Ed448** algorithm identifiers in `AlgorithmIdentifier` within the corresponding profile, **parameters must be absent**; encoding `NULL` is not an equivalent substitute.

This is a key example: `"no parameters"` is itself a **mandatory rule**, completely unlike RSA-PSS where scheme-defining parameters must be understood.

### 7.4. Validating public key and encoding

Ed25519 has distinct public key and signature encodings. Libraries/providers must check validity conditions, canonical encoding, and verification rules per standard/profile. Never blindly accept keys merely matching byte length yet malformed, or mix data from other curves/algorithms.

In JWS, the historical algorithm name `EdDSA` can pair with an `OKP` key having `crv` such as `Ed25519` per profile. Validate **`alg` and `crv` together**, rather than seeing `"EdDSA"` and accepting any public key.

## 8. Comparing parameters to check per scheme

| Scheme | Critical parameters/attributes | Common pitfalls |
| --- | --- | --- |
| **RSA-PSS** | Digest, MGF, MGF digest, salt length, trailer, RSA key | MGF1 using SHA-1 when message hash is SHA-256; wrong salt length |
| **RSA PKCS#1 v1.5** | Digest, `DigestInfo`/padding standard, RSA key | Loose padding parsers; mixing up with PSS |
| **ECDSA** | Named curve, digest/profile, `r,s` encoding, key validation | Confusing DER with `r\|\|s`; checking curve by bit count |
| **Ed25519** | Right Ed25519 mode, key/signature format, X.509 absent params | Adding `NULL`, manual prehash, using wrong variant |
| **Ed448** | Right Ed448 mode and encoding per profile | Confusing sizes with Ed25519 |
| **JWS/JWT layer** | `alg`, `kid`, key type, `crv`, protected header, profile | Trusting attacker-claimed `alg`; accepting `none` or HS/RS confusion |
| **X.509 layer** | `AlgorithmIdentifier`, public key info, CA chain, KU/EKU, trust | Parsing signature without checking chain/usage |

**There is no single universal "hash parameter" across all schemes.** The verifier must map a **concrete combination** against an approved policy.

## 9. Algorithm confusion and downgrade

**Algorithm confusion** occurs when a system misuses or misinterprets an algorithm, key type, or encoding due to uncontrolled metadata or APIs. **Downgrade** occurs when a party is steered into using a weaker configuration or one outside intended policy.

### 9.1. `alg: none` or HS256/RS256 bugs in JWT

A classic example of a JWT verifier lacking policy checks:

1. Application expects tokens signed with RSA using a trusted public key.
2. Attacker alters header `alg` to `none` or `HS256`.
3. A misconfigured library/setup skips signature checks or uses the **RSA public key as an HMAC secret**.
4. The token is accepted despite lacking a valid RSA signature from the issuer.

This is a class of **implementation and algorithm-selection bugs**, not a mathematical weakness in RSA or HMAC.

Mitigations:

- Pin an **algorithm allowlist** per issuer, tenant, key, and token type.
- Never take `alg` from a token and treat it as the sole trust decision.
- Never reuse the same key material for incompatible operations (an RSA public key is **not an HMAC secret**).
- Reject `none` for business tokens requiring signatures.
- Enforce consistency across `alg`, `kty`, `crv`/key size, and key usage; never brute-force keys/schemes.

### 9.2. `kid` is not proof of trust

`kid` (*key ID*) helps locate a public key in an issuer's key directory, yet it is **only a reference**, not a signature or access right.

If an application trusts an attacker-supplied `kid` to read arbitrary URLs/files or load a token-embedded public key without policy, the attacker controls key selection.

**Proper approach:** use `kid` to **look up within a key set already bound to the issuer/trust domain**, then validate key usage, key type, algorithm, and `Verify`. Never treat `kid` as an arbitrary file path/URL or let a token dictate its own root of trust.

### 9.3. `PS256` and `RS256` are not interchangeable

| JWS `alg` | Scheme | Hash | Notes |
| --- | --- | --- | --- |
| `RS256` | RSASSA-PKCS1-v1_5 | SHA-256 | Not RSA-PSS |
| `PS256` | RSASSA-PSS | SHA-256 | MGF1-SHA-256; salt length 32 |
| `ES256` | ECDSA P-256 | SHA-256 | JWS raw 64-byte `r\|\|s` |
| `EdDSA` | EdDSA per key/profile | Separate rules | Must check key `crv` and profile |

A token claiming `PS256` while the verifier initializes `SHA256withRSA` is a **scheme configuration bug**. The verifier must reject or properly configure `RSASSA-PSS` with approved parameters—never swap algorithms just to "make the token work."

## 10. `AlgorithmIdentifier` in X.509 certificates

An X.509 certificate contains algorithm-relevant fields, such as:

- `subjectPublicKeyInfo.algorithm`: identifies **public key type and key parameters**.
- `tbsCertificate.signature`: identifies the signature algorithm over `tbsCertificate`.
- `certificate.signatureAlgorithm`: identifies the outer signature algorithm of the certificate.
- `signatureValue`: actual signature bytes.

Distinguish the **public key's algorithm** from the certificate signature's **`signatureAlgorithm`**. An RSA public key does not dictate that the certificate signature itself uses RSASSA-PSS; it could be another profile-permitted scheme.

### 10.1. Consistency checks and strict parsing

X.509 verifiers/parsers must:

1. Parse **ASN.1 DER** strictly, rejecting ambiguous encodings, trailing bytes, or bad lengths.
2. Check that `tbsCertificate.signature` and `certificate.signatureAlgorithm` **match per RFC 5280 and profile rules**.
3. Map algorithms/parameters per relevant standard, e.g., RSA-PSS per RFC 4055 or Ed25519 per RFC 8410.
4. Check key type, key size, curve, usage rights, and certificate-expressed constraints.
5. Verify signatures at each step of the **certificate path** against configured trust anchors.
6. Check validity periods, subject names, policies, **`KeyUsage`/`ExtendedKeyUsage`** for the purpose, and revocation status when required.
7. Accept a certificate only after both cryptographic **and** trust policy checks pass.

**A valid certificate signature** does not authorize a user to sign arbitrary business documents. Check what purpose the certificate was issued for, the subject, and whether the app trusts that issuer.

### 10.2. RSA-PSS `AlgorithmIdentifier` requires standard interpretation

When X.509 uses `id-RSASSA-PSS`, parameters must be interpreted per the standardized structure. Fields may be explicitly encoded or subject to profile default/presence rules.

Do not:

- Assume absent values mean `"default SHA-256"`.
- Read only the RSA-PSS OID while ignoring hash/MGF/salt.
- Accept invalid parameters merely because the provider's `Signature.verify` returns a result.
- Permit an outer `signatureAlgorithm` differing from `tbsCertificate`'s algorithm without profile validation.

### 10.3. Mismatch between algorithm indicators and trust policy

Suppose an issuing policy requires all intermediate certificates to be signed with SHA-256 or stronger, yet a parser still decodes a chain containing a SHA-1 signature. **A mathematically valid signature does not grant a policy exception.** The validation path must reject per applicable policy, while handling history, trust anchors, and approved exceptions explicitly.

## 11. JWS/JWT: binding `alg` to keys and signed bytes

In JWS Compact Serialization, a signature normally protects data of the form:

```text
BASE64URL(protectedHeader) + "." + BASE64URL(payload)
```

Verify the signature over the **exact byte string defined by the standard**, not over parsed JSON re-serialized in a different field order. Extensions like unencoded payloads have their own rules; never guess.

Illustrative header:

```json
{
  "alg": "PS256",
  "kid": "issuer-a-2026-05",
  "typ": "JWT"
}
```

**The header is untrusted input until verified**, even though it lies inside the signed portion. `alg` and `kid` are signals to **pick a candidate within an already-trusted policy**, not authority to choose arbitrary algorithms/keys.

### 11.1. Properly ordered JWT verification workflow

1. Determine **issuer/trust domain** from controlled config and business context; do not trust `iss` before verifying.
2. Parse token with size/format limits; reject invalid headers, disallowed algorithms, or unpermitted extensions.
3. Look up `kid` in the **issuer's trusted key set**; never fetch arbitrary URLs from headers.
4. Check `alg` is approved by the issuer, and key `kty`/`crv`/size/usage are compatible and enabled.
5. Verify signature with the **exact profile** over JWS signing input bytes.
6. After signature validation, check `iss`, `aud`, `exp`, `nbf`, `iat`, `typ`, and application claims/authorization.
7. Create sessions or grant access only when both cryptographic verification **and** business checks succeed.

**Note:** JWT/JWS does not encrypt payloads automatically. Anyone viewing the token can read claims unless the token is protected further. Signatures verify origin/integrity per key and policy, not content confidentiality.

### 11.2. Protected header vs. unprotected header

In formats having `protected header` and `unprotected header`, follow exact standard rules. Attributes governing signature algorithm verification **must never be interpreted ambiguously** or overridden by unsigned metadata.

Also handle `crit`/critical extensions per spec: if a token requires an extension the verifier does not understand or permit, never ignore it and treat the signature as sufficient.

## 12. Java JCA: explicit RSA-PSS configuration and policy checks

The example below illustrates **verifying an RSA-PSS signature with SHA-256, MGF1-SHA-256, 32-byte salt, and trailer field 1**. These parameters are an **example profile matching `PS256`**, not proof that every sender must use PS256.

The code **does not parse JWS/X.509** and assumes upper layers already selected a public key **for the right issuer/identity**, validated certificates if needed, determined exact message bytes, and checked metadata against an allowlist. Never take an arbitrary `algorithm` string from a request and pass it straight into `Signature.getInstance(...)`.

```java
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.PublicKey;
import java.security.Signature;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import java.util.Objects;

public final class RsaPssVerifier {
    private static final int POLICY_MIN_RSA_BITS = 2048; // Illustrative threshold;
                                                           // must follow real policy.
    private static final PSSParameterSpec PS256_SPEC = new PSSParameterSpec(
        "SHA-256",
        "MGF1",
        MGF1ParameterSpec.SHA256,
        32,
        PSSParameterSpec.TRAILER_FIELD_BC
    );

    private RsaPssVerifier() {}

    public static boolean verifyPs256(
            byte[] exactSignedBytes,
            byte[] signatureBytes,
            PublicKey trustedPublicKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(exactSignedBytes);
        Objects.requireNonNull(signatureBytes);
        Objects.requireNonNull(trustedPublicKey);

        if (!(trustedPublicKey instanceof RSAPublicKey rsaKey)) {
            throw new InvalidKeyException("PS256 requires an RSA public key");
        }
        if (rsaKey.getModulus().bitLength() < POLICY_MIN_RSA_BITS) {
            throw new InvalidKeyException("RSA key below configured policy");
        }

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.initVerify(rsaKey);
        verifier.setParameter(PS256_SPEC); // Digest, MGF, saltLen, trailer.
        verifier.update(exactSignedBytes);

        // false = invalid signature; format/config errors may throw.
        return verifier.verify(signatureBytes);
    }
}
```

### 12.1. Proper usage outside the function

```text
metadata = parseStrictly(receivedEnvelope)
policy = trustedPolicyFor(issuer, documentType)

if metadata.algorithm != "PS256":
    reject("Disallowed signature algorithm")

trustedKey = trustedKeyDirectory.find(issuer, metadata.keyId)
validateKeyIdentityUsageLifetimeAndStrength(trustedKey, policy)

signedBytes = reconstructExactSignedBytes(metadata, receivedEnvelope)

ok = RsaPssVerifier.verifyPs256(
    signedBytes,
    metadata.signature,
    trustedKey.publicKey
)

if not ok:
    reject("Invalid signature")

checkBusinessAuthorizationAndReplayProtection(...)
accept(...)
```

This pseudocode emphasizes that **`verifyPs256(...)` does not complete all checks on its own**. Specifically:

- `metadata.algorithm` and `keyId` are sender-declared inputs; cross-check against policy/trust directory.
- `signedBytes` are the **original protocol-mandated bytes**; never parse JSON arbitrarily and reorder fields upon reconstruction.
- `trustedKey` has passed identity, purpose, validity, and revocation checks where applicable.
- `POLICY_MIN_RSA_BITS` is **illustrative**, not a universal sole recommendation; real policy may mandate different strengths or retire RSA for certain use cases.
- Any provider exception, unsupported key, parameter mismatch, or malformed signature must result in **fail-closed rejection**, with no fallback to weaker schemes.

### 12.2. Validating externally parsed parameters properly

If input is an ASN.1 signature with **`AlgorithmIdentifier`** and `RSASSA-PSS-params`, the parser layer must read **every parameter** and compare against the `PS256` profile. Configuring a local verifier with PSS does not mean the package's metadata was validated.

Example policy-layer checks:

```text
require scheme         == RSASSA-PSS
require messageHash    == SHA-256
require mgf            == MGF1
require mgfHash        == SHA-256
require saltLength     == 32
require trailerField   == 1
require keyType        == RSA
require rsaModulusBits >= policyMinimum
require keyId          belongsTo trustedIssuerAndPurpose
```

When ASN.1-encoded fields have defaults or are optional, the parser must **resolve them per standard/profile**, then compare **normalized values**, rather than comparing unparsed text strings or silently filling in desired defaults.

### 12.3. Brief Ed25519 example in Java

Once the application holds an **authenticated Ed25519 public key** and exact message bytes:

```java
import java.security.GeneralSecurityException;
import java.security.PublicKey;
import java.security.Signature;

public final class Ed25519Verifier {
    public static boolean verify(
            PublicKey trustedEd25519Key,
            byte[] signedBytes,
            byte[] signatureBytes)
            throws GeneralSecurityException {
        // Outer layer MUST verify this key is a trusted Ed25519 key
        // and the profile allows only standard Ed25519 (not ph/ctx).
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedEd25519Key);
        verifier.update(signedBytes);
        return verifier.verify(signatureBytes);
    }
}
```

**Do not compute `SHA256(signedBytes)` yourself and pass the result to that function**, unless that is literally the content specified by the protocol to be signed. For standard Ed25519, the library processes the message per the Ed25519 spec.

This snippet does not replace `AlgorithmIdentifier`, certificate path, identity, curve/profile, and authorization checks at the application layer.

### 12.4. Do not use raw signing APIs to "recover hashes"

Some HSMs/KMSs distinguish APIs signing the **full message** from APIs signing a **precomputed digest (prehashed)**. If a library hashes once and the application hashes once beforehand, the result can be incompatible **double-hashing** or a profile violation.

Before integrating, answer:

- Does the API take a **message** or a **digest**?
- Which digest algorithm is used and who performs the hashing step?
- Where are RSA-PSS salt/MGF configured?
- Is ECDSA output **DER** or raw `r||s`?
- Is the private key exported to the app or does signing occur inside the HSM?
- What are the API's key usage, IAM, and audit policies?

## 13. Algorithm parameter validation during signing

The **signer** must also enforce parameter controls, not just the verifier.

```mermaid
flowchart TD
    A["Request to sign data"] --> B["Authenticate caller and signing rights"]
    B --> C["Select fixed profile from policy, never blindly from client"]
    C --> D["Select key handle matching purpose and state"]
    D --> E["Determine message bytes to sign"]
    E --> F["Sign in JCA/KMS/HSM with exact profile parameters"]
    F --> G["Emit signature + valid metadata"]
    G --> H["Audit key ID, scheme, profile, caller, and result"]
```

Never allow callers to request using an important production key with whatever hash, MGF, curve, or scheme the caller picks. Key policies must restrict **allowed algorithms** and key purposes.

### 13.1. ECDSA and randomness on the signing side

ECDSA nonce quality lies inside the signer/HSM trust boundary. Even if verifiers see mathematically valid signatures, the signing system remains endangered if nonces repeat.

Controls include vetted libraries/providers, proper randomness sources, HSM configuration, firmware reviews, and implementation standards. When an ECDSA key compromise via nonce is suspected, treat it as **private key compromise**, not merely a hash config swap.

### 13.2. EdDSA and signing the exact message

Never add prehash steps or alter context to "boost security." Pick Ed25519, Ed25519ph/ctx, or Ed448 only if the **protocol and API** mandate that exact variant. Signatures are generated over a concrete byte sequence; if the receiver normalizes Unicode/JSON differently, the signature may fail to match.

## 14. Algorithm checks do not replace identity and key management

A system can validate `PS256` flawlessly and still be fooled if **an attacker supplied the public key** or **the key was used outside its purpose**.

### 14.1. Controlling key usage rights

| Object | Controls needed | If omitted |
| --- | --- | --- |
| **Public key** | Trusted source, identity/issuer, key type, strength, status | `Verify` succeeds with attacker's key |
| **Private signing key** | KMS/HSM when fitting, non-exportable, workload identity, separation of duties | Key copied or signing API abused |
| **Signature policy** | Allowlist of algorithms, profiles, key usage, versions, exceptions | Downgrade/confusion |
| **KMS/HSM API** | Allowed signature algorithms, input types, audits, limits | Signing with wrong scheme or out-of-purpose |
| **Certificate** | Chain, validity, KU/EKU, revocation, name/policy | Trusts wrong-subject or expired certificates |
| **Signed content** | Canonical/profile bytes, anti-replay, semantic validation | Right bytes verified yet wrong business action |
| **Audit trail** | Who signed, when, key ID, algorithm, outcome, correlation ID | Hard to investigate key or policy abuse |

### 14.2. Non-exportable does not mean unabusable

A signing key inside an HSM may be non-exportable, yet if a compromised workload can call `Sign` freely, attackers still produce valid signatures without knowing the private key bytes.

Therefore restrict:

- Which workloads can call `Sign`, for which message/document types.
- Allowed algorithms/profiles and key handles.
- Rate, signing volume, and business approval mechanisms.
- Separation between **signing** permissions and **policy-editing/key-destruction** permissions.
- API logging and alerts on anomalous activity.

## 15. Signing key lifecycle and algorithm transitions

Algorithm parameters directly intersect the key lifecycle in the key management module.

### 15.1. Key generation and provisioning

When generating a signing key pair, explicitly record:

1. **Key type and strength**: RSA modulus size, EC named curve, or Ed25519/Ed448.
2. **Allowed signature schemes/profiles**: e.g., strictly RSA-PSS/SHA-256/MGF1-SHA-256/salt32 for a specific application.
3. **Owner, issuer, tenant, environment, and purpose**.
4. **Key usage and policy**: document signing, software signing, token signing, certificate signing, or transactions; never cross-use without design.
5. **KMS/HSM or key-holding software**, export/import rules, and DR.
6. **Public key distribution**: certificates, pinned keys, authenticated directory/JWKS, and versioning.
7. **Audits and rotation/revocation plans**.

### 15.2. Rotation and compatibility with old signatures

When transitioning from `RSA-PKCS1-v1_5` to `RSA-PSS` or from RSA to Ed25519, you cannot simply edit the algorithm name on existing signatures. Each historical signature was produced with a **specific key/scheme/parameters**.

A sensible plan:

- For **new signatures**, permit only the new profile as of cutover date.
- For **historical signatures**, retain full metadata to verify with the exact scheme if historical policy still permits it.
- Retain public keys, certificate chains, and related trust evidence.
- Distinguish **verifying historical signatures** from **accepting new signatures** under old algorithms.
- If a private key leaks, evaluate timing and the value of trusted time evidence; never blindly conclude all prior signatures are valid or all are invalid.
- Revoke/disable new-signing keys under proper authorization; govern evidence retention per business and regulations.

**Digital signatures are not like envelope encryption.** Rotating a KEK/rewrapping DEKs in encryption systems **does not** mean "rewrapping a signature" to switch from RSA-PSS to Ed25519. With signatures, changing schemes typically requires **re-signing content** under an approved workflow and potentially preserving old signatures/evidence.

### 15.3. Signing keys and encryption keys have different lifecycles

- **DEK**: encrypts/decrypts data; can be wrapped under a KEK via envelope encryption.
- **KEK/master key**: protects DEKs and has its own lifecycle governance permissions.
- **Private signing key**: creates signatures; retiring from new signing or key compromise impacts **signature trust**.
- **Public verification key**: used for verification; may require longer retention than private keys to inspect historical documents.

Never use the same key for both signing and decrypting data merely because both fall under "asymmetric." Follow **key usage**, cryptographic purpose, and dedicated policies.

## 16. Auditing and responding when an algorithm mismatch is detected

### 16.1. What to log?

Logs should focus on **non-secret metadata**:

- Managed key reference/fingerprint, issuer, workload identity, action, and timestamp.
- Expected scheme/profile and received scheme (if any) in a safe manner.
- Error codes: `DISALLOWED_ALG`, `PSS_PARAMS_MISMATCH`, `UNTRUSTED_KEY`, `INVALID_SIGNATURE`, `ENCODING_ERROR`, `CERT_PATH_INVALID`.
- Versions of policy, provider, and configuration used.
- Correlation ID, request origin, error counts, or anomalous spikes.
- Signing permission edits, enable/disable ops, rotation, and key status changes.

**Never log private keys, seeds, secret plaintexts, HSM credentials, DEKs, or sensitive document data.** Signatures and digests must also follow data policies rather than assuming any signed message can be made public.

### 16.2. Distinguish errors for investigation while keeping responses safe

Operations must tell `"unsupported algorithm"`, `"wrong PSS salt length"`, `"another issuer's key"`, and `"invalid signature"` apart to spot misconfigurations or anomalies. Yet public APIs need not leak fine-grained details to attackers; a generic rejection response can suit callers while internal logs record controlled error codes.

### 16.3. When downgrade/algorithm confusion is detected

```mermaid
flowchart TD
    A["Detect signature/metadata policy mismatch"] --> B["Reject verification per fail-closed principle"]
    B --> C["Preserve metadata, logs, and config versions"]
    C --> D{"Integration bug or signs of attack?"}
    D -->|"Integration bug"| E["Fix signer/verifier configs, regression tests"]
    D -->|"Suspected abuse"| F["Lock access paths / review IAM and accepted tokens"]
    E --> G["Test interoperability and policy"]
    F --> H["Investigate scope, inspect keys/certs, revoke if needed"]
    G --> I["Update allowlists, runbooks, audits"]
    H --> I
```

Never "hotfix" by enabling every algorithm to silence errors. If a compatibility exception is unavoidable, require **approval, issuer/key/time limits**, monitoring, and a deprecation plan.

## 17. Design example: signing a software release

Suppose **ReleaseService** creates a manifest holding release checksums and metadata. **DeploymentService** must verify the signature before deploying.

### 17.1. Requirements

- Only signatures from an authorized ReleaseService may release.
- Reject hash/signature schemes outside the active profile.
- Allow rotating signing keys while DeploymentService still verifies old releases per retention policy.
- Prevent manifest file substitution and metadata algorithm tampering.
- Maintain audits to investigate invalid signatures or compromised keys.

### 17.2. Illustrative policy

```yaml
name: release-manifest-signature-policy
policyVersion: 2
purpose: production-release
trustedIssuer: ReleaseService
acceptedProfilesForNewReleases:
  - profile: PS256
    keyType: RSA
    messageHash: SHA-256
    mgf: MGF1
    mgfHash: SHA-256
    saltLengthBytes: 32
    trailerField: 1
    minimumRsaBits: 3072
keySource: approved-release-key-directory
allowedKeyUsage: digitalSignature
signatureEncoding: protocol-defined
legacyVerification:
  enabled: true
  scope: archived-releases-only
  requiresHistoricalPolicyAndKeyEvidence: true
audit:
  verifyFailures: true
  keyPolicyChanges: true
  privateKeyExport: forbidden
```

This is an **educational policy sample**, not YAML applied directly to KMS or Java. `minimumRsaBits: 3072` illustrates a governance decision; select according to applicable standards and protection lifetimes.

### 17.3. Signing and verification flow

**Signing the manifest:**

1. ReleaseService is authenticated and authorized to create releases.
2. System serializes the manifest in a canonical, **tamper-resistant** byte format.
3. KMS/HSM signs with the permitted private key using full `PS256` profile parameters.
4. System publishes manifest alongside signature, key reference, and protected metadata per format.
5. Audits identity, key ID, profile, version, timestamp, and outcome.

**Verifying:**

1. DeploymentService parses the envelope strictly and picks the configured policy.
2. Accepts only `PS256` for new releases.
3. Fetches ReleaseService's public key from the trust directory; validates status/key usage.
4. Checks scheme/hash/MGF/salt/encoding/key type and modulus.
5. Reconstructs the **exact signed bytes** and invokes the profile-configured verifier.
6. Confirms the manifest truly specifies the deployed artifacts and checksums match those artifacts.
7. Blocks replaying **old release versions** or unapproved rollbacks via business policy.
8. Deploys only after all checks pass.

### 17.4. Two distinct incidents

**Incident A — Sender uses salt length 20 when policy requires 32.** This is an **RSA-PSS profile mismatch**. Even though the provider may support another RSA-PSS setting, DeploymentService must reject the release per policy; integration teams fix the signer rather than weakening verifier conditions.

**Incident B — Attacker gains permission to call KMS `Sign` API with ReleaseService's key.** Parameters can be **completely valid** and the signature verifies successfully, yet the attacker can still publish an unauthorized manifest. Investigate IAM, business permissions, signing logs, rotate/revoke keys, and audit created releases. **Algorithm parameter validation is a necessary condition, not the entire trust system.**

## 18. Algorithm parameter verification checklist

| Check item | Mandatory question | Suitable evidence |
| --- | --- | --- |
| **Profile** | Which signature schemes does the app allow? | Allowlist by issuer/purpose/version |
| **Metadata** | Are parsed algorithms valid and protected? | Parser tests, signing exact protected fields |
| **RSA-PSS** | Do digest, MGF, MGF digest, saltLen, and trailer match profile? | Parsed parameters + test vectors |
| **RSA v1.5** | Are scheme and digest right, and does provider fully check `DigestInfo`/padding? | Library/provider validation |
| **ECDSA** | Are named curve, hash, key validation, and `r,s` encoding right? | Key/cert metadata + DER/JWS tests |
| **EdDSA** | Are Ed25519/Ed448 variant and `AlgorithmIdentifier` rules right? | RFC/profile compliance tests |
| **Public key** | Does it have trusted source, strength, key usage, owner, and status? | Trust directory, certificate path |
| **Signed bytes** | Do verified bytes match format precisely? | Canonicalization/framing tests |
| **Protocol** | Can clients steer `alg`/`kid` outside allowlist? | JWT/JWS threat tests |
| **Business auth** | Does a valid signature belong to the right actor and allowed action? | Authorization tests |
| **Lifetime** | Are key/cert versions, revocation, and historical policy checked? | Key inventory, policy archive |
| **Operations** | Does KMS/HSM constrain modes, parameters, signing rights, and audit? | IAM/policy review, audit evidence |
| **Errors** | Do mismatches fail closed with no fallback? | Negative tests, log reviews |

## 19. Self-check exercises

**Q1.** A JWT header states `alg: PS256` yet the application calls `Signature.getInstance("SHA256withRSA")`. What is wrong?

**Hint:** They are two different schemes: `PS256` is RSASSA-PSS with specified MGF1 and salt length; `SHA256withRSA` is typically PKCS#1 v1.5. The verifier must run the exact profile rather than trying another scheme to make the signature "pass."

**Q2.** An RSA-PSS signature has message hash SHA-256 and salt length 32, yet MGF1 uses SHA-1. Does it satisfy `PS256`?

**Hint:** No. `PS256` requires MGF1 using SHA-256. Validate all parameters, not just the message hash.

**Q3.** Why should you not take ASN.1 default parameters and assume they form a modern secure RSA-PSS config?

**Hint:** Historical defaults in RSA-PSS structures can correspond to SHA-1/salt length 20. Interpret properly per profile and compare against policy rather than treating defaults as automatically secure.

**Q4.** A library receives `ES256`, yet the key object is a different EC curve of the same bit size as P-256. Should it be accepted?

**Hint:** No. `ES256` requires P-256. Validate curve/group via trusted metadata and key validation, not merely field size.

**Q5.** Why can passing a raw 64-byte `ES256` signature directly into Java JCA `SHA256withECDSA` fail?

**Hint:** JWS `ES256` uses raw `r||s`; JCA providers typically expect ASN.1 DER encoding. Convert properly and strictly, checking lengths and canonical form.

**Q6.** An Ed25519 certificate has `AlgorithmIdentifier` with `parameters = NULL`. What must be checked?

**Hint:** In the RFC 8410 profile, parameters for Ed25519 must be **absent**, not `NULL`. Parsers/validators must enforce exact standard rules rather than accepting any parseable ASN.1 representation.

**Q7.** A service uses `Ed25519` yet always computes SHA-512 of the message before calling `Signature.update`. Is that automatically equivalent to `Ed25519ph`?

**Hint:** No. Ed25519ph is a specifically defined variant, not equivalent to "arbitrary prehash then standard Ed25519."

**Q8.** A JWT token has a valid signature under an attacker-sent public key inside a header `jwk` field. Should login be allowed?

**Hint:** No. Verifying with an attacker-chosen key does not prove the token came from a trusted issuer. Fetch keys from the configured issuer/trust domain, and verify identity and claims.

**Q9.** A signed record has exact algorithm parameters, yet the certificate was revoked per policy or the signer lacks payment-approval rights. Accept the transaction?

**Hint:** No. Signature verification is only one step; validate chain, key/certificate status, and business authorization.

**Q10.** A system replaces an old RSA key with a new Ed25519 key and deletes the old public key while still needing to check document signatures from last year. What is the risk?

**Hint:** Insufficient trusted material and metadata remain to verify historical signatures. Retain public keys/certificates, profiles, and related evidence per retention before destroying.

**Q11.** KMS protects the private signing key in an HSM, yet every workload can call `Sign` on any digest. Algorithm parameters were checked properly. Is the system secure?

**Hint:** Not yet. An attacker compromising a workload can abuse the signing API. Restrict signing purpose, permissions, workload identity, rate limits, auditing, and business approvals.

**Q12.** Why can `verify = true` still be insufficient to trust a software update file?

**Hint:** You need the right publisher's key, permitted scheme, exact manifest/artifact bytes, version/rollback checks, certificate origin, and release policies. A valid signature with the wrong key or out-of-purpose content is insufficient.

## 20. Key takeaways

1. **Algorithm parameters precisely govern signature verification.** Check more than algorithm names; enforce exact scheme, digest, padding, MGF/salt, curve, encoding, and key type per profile.
2. **RSA-PSS has multiple easily overlooked parameters.** For `PS256`: SHA-256, MGF1-SHA-256, 32-byte salt length, and matching trailer field. Avoid relying on unclear defaults or falling back to PKCS#1 v1.5.
3. **ECDSA needs exact curve, digest, and `r,s` format.** JWS raw `r||s` differs from ASN.1 DER; signers must protect nonce `k` to avoid private key leakage.
4. **Ed25519/Ed448 have their own rules.** Never add arbitrary hashes; Ed25519ph does not mean pre-hashing and calling standard Ed25519. Under RFC 8410, Ed25519 `AlgorithmIdentifier` parameters must be absent.
5. **Input metadata and public keys both require control.** `alg`/`kid` do not confer trust authority; verifiers use allowlists and authenticated key directories to defeat confusion/downgrade.
6. **`verify = true` proves neither sufficient identity nor authorization.** Check certificate chains, KeyUsage/EKU, key status, data scope, anti-replay, and business logic before accepting.
7. **KMS/HSM protect keys yet cannot fix policy flaws or `Sign` API abuse.** Least privilege, separation of duties, auditing, rotation, and incident drills are essential.
8. **Signature lifecycles differ from data encryption lifecycles.** Rotating signing keys does not convert old signatures into new-algorithm signatures; retain public keys, parameters, and suitable evidence for historical verification.

### References

- **RFC 8017 — PKCS #1: RSA Cryptography Specifications:** RSASSA-PSS, RSASSA-PKCS1-v1_5, and parameter structures.
- **RFC 4055 — Additional Algorithms and Identifiers for RSA Cryptography for use in PKIX:** `AlgorithmIdentifier` rules for RSA-PSS in certificates/PKIX.
- **FIPS 186-5 — Digital Signature Standard:** implementation requirements/notes for standardized digital signature schemes.
- **RFC 6979 — Deterministic Usage of DSA and ECDSA:** deterministic ECDSA nonce mechanism.
- **RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA):** Ed25519, Ed448, and related variants.
- **RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, and X448 for use in PKIX:** PKIX parameter/key representations.
- **RFC 5280 — Internet X.509 PKI Certificate and CRL Profile:** certificate chains, algorithms, and certificate validation.
- **RFC 7515 — JSON Web Signature (JWS)** and **RFC 7518 — JSON Web Algorithms (JWA):** signature formats, `RS256`, `PS256`, `ES256` identifiers, and profiles.
- **RFC 8725 — JSON Web Token Best Current Practices:** risks and practices to prevent algorithm confusion and token validation bugs.
- **NIST SP 800-57 Part 1:** key usage, cryptoperiod, key lifecycle, and key management controls.

This document is a conceptual and illustrative implementation guide. When building real products, apply exact protocol profiles, active policies, library/provider capabilities, and organizational compliance standards; specialized QA can further review edge cases for the target system.
