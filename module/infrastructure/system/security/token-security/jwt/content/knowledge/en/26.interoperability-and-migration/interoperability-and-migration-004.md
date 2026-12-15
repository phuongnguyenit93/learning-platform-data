# ECDSA Signature Compatibility Between JOSE and Cryptographic APIs

## 1. Why Do Two Systems Both Using ECDSA Still Fail Signature Verification?

ECDSA is a digital signature algorithm based on elliptic curves. Both JOSE and many cryptographic libraries support ECDSA, but that does not mean signature bytes produced by one side can be passed directly to the other.

The common difference lies in how the signature is serialized:

- JWS under JOSE represents an ECDSA signature as two fixed-length unsigned integers concatenated in the order `R` followed by `S`.
- Many general-purpose cryptographic APIs represent an ECDSA signature in ASN.1 DER format: a `SEQUENCE` containing two variable-length `INTEGER`s.

Both formats encode the exact same mathematical pair `(r, s)`, but their bytes differ. Passing a DER signature directly into the JWS signature field, or passing a raw JOSE signature into an API that accepts only DER, typically causes verification to fail.

Beyond signature format, both sides must also agree on:

- Elliptic curve and key size.
- Hash algorithm.
- Exact bytes being signed.
- Whether the API expects the message or a precomputed digest.
- Base64URL encoding in JWS.
- Public and private key representations.
- Signature validation and error-handling rules.

Therefore, checking "both sides support ECDSA" is not enough. You must verify the entire JOSE contract and cryptographic API contract.

## 2. ECDSA Algorithms in JWA

RFC 7518 defines three common ECDSA algorithms for JWS:

| JWS alg | Curve | Hash function | Width of each R/S | JOSE signature length |
| --- | --- | --- | ---: | ---: |
| ES256 | P-256 (`secp256r1`/`prime256v1`) | SHA-256 | 32 bytes | 64 bytes |
| ES384 | P-384 (`secp384r1`) | SHA-384 | 48 bytes | 96 bytes |
| ES512 | P-521 (`secp521r1`) | SHA-512 | 66 bytes | 132 bytes |

The name `ES512` specifies ECDSA over curve `P-521` combined with SHA-512. It does not mean the curve is 512 bits. `P-521` has a 521-bit field, so each coordinate/signature integer requires up to 66 bytes.

### 2.1. The Curve Must Match Exactly

`P-256`, `P-384`, and `P-521` are specific curve selections. Never substitute another curve simply because its bit size is similar or a library uses different alias names.

Common aliases:

- `P-256` may appear as `secp256r1` or `prime256v1`.
- `P-384` is commonly named `secp384r1`.
- `P-521` is commonly named `secp521r1`.

Aliases may vary between APIs, but the curve parameters must point to the exact same mathematical group. Never confuse `P-256` with `secp256k1`; they are two different curves.

### 2.2. The Hash Algorithm Is Part of `alg`

Do not arbitrarily pick SHA-256 for every ECDSA signature. JWS `ES256`, `ES384`, and `ES512` are paired with SHA-256, SHA-384, and SHA-512 respectively per JWA.

If the signing side uses `P-256`/SHA-384 while the verifying side verifies under `ES256`/`P-256`/SHA-256, the signature will not match. The curve/hash pair must be bound by the token profile and allowed JOSE algorithms.

## 3. Two Signature Formats: JOSE Raw vs. ASN.1 DER

### 3.1. JOSE Format: Fixed-Width `R` Followed by `S`

In JWS, an ECDSA signature is constructed from two integers `r` and `s`:

~~~text
JOSE_SIGNATURE = I2OSP(r, width) || I2OSP(s, width)
~~~

`I2OSP` converts an unsigned integer into a fixed-width big-endian octet string. `width` is 32 bytes for `ES256`, 48 bytes for `ES384`, and 66 bytes for `ES512`.

Because of fixed width, JOSE signatures have exact lengths:

- `ES256`: `32 + 32 = 64` bytes.
- `ES384`: `48 + 48 = 96` bytes.
- `ES512`: `66 + 66 = 132` bytes.

There are no ASN.1 tag bytes, no length fields, and no separator between `R` and `S`. The consumer knows the split point from the configured algorithm/curve.

### 3.2. ASN.1 DER Format: `SEQUENCE` of Two `INTEGER`s

Many cryptographic APIs return signatures in ASN.1 Distinguished Encoding Rules (DER) format, structured conceptually as:

~~~text
ECDSA-Signature ::= SEQUENCE {
    r INTEGER,
    s INTEGER
}
~~~

DER is a structured encoding:

- `SEQUENCE` has a tag and length.
- Each `INTEGER` has a tag, length, and content octets.
- An ASN.1 `INTEGER` is a signed two's-complement integer.
- The `INTEGER` length varies depending on the value and positive-sign encoding rules.

If the highest bit of the most significant byte of a positive `INTEGER` is 1, DER prepends a `00` byte to prevent it from being interpreted as negative. If there are redundant leading zero bytes, canonical DER strips them.

Consequently, DER signatures have variable length. They do not have the fixed 64/96/132-byte length of JOSE signatures.

### 3.3. Illustrating the Difference

Suppose `R` and `S` each have width 32 bytes:

~~~text
JOSE:
    R[32 bytes] || S[32 bytes]
    Total = 64 bytes

DER:
    SEQUENCE
      INTEGER(length varies, positive signed encoding)
      INTEGER(length varies, positive signed encoding)
    Total length varies
~~~

Both signatures can hold the exact same `r` and `s` values, but DER adds tags/lengths and `INTEGER` sign rules, whereas JOSE simply concatenates two fixed-width octet strings. You cannot convert between them by merely renaming the format or re-encoding Base64URL.

## 4. Signature Placement in JWS Compact Serialization

JWS Compact Serialization consists of three Base64URL parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

For ECDSA, the signature part is the unpadded Base64URL encoding of the JOSE `R || S` byte sequence, not ASN.1 DER.

Header example:

~~~json
{
  "alg": "ES256",
  "kid": "ec-signing-2026",
  "typ": "JWT"
}
~~~

The exact signing input is:

~~~text
ASCII(
  BASE64URL(UTF8(protected-header))
  || "."
  || BASE64URL(payload-bytes)
)
~~~

The signature is computed over this signing input using `ES256`. Then the JOSE signature bytes are Base64URL-encoded and appended to form the compact token.

### 4.1. Do Not Sign an Abstract JSON Object

The verifier must use the exact signing input bytes from the JWS. Never decode JSON and re-serialize the header or payload before verifying. Re-serialization can alter:

- Member order.
- Whitespace.
- Escape sequences.
- Number formatting.
- Unicode encoding.

Different JSON representations can carry the same application-level meaning yet yield different bytes and different signatures. JWS verifies the signed bytes, not an implicitly canonicalized JSON object.

### 4.2. Base64URL Is Not a DER Conversion Step

Base64URL only encodes bytes into characters for transport in compact serialization. It does not convert ASN.1 DER into JOSE raw.

Incorrect:

~~~text
JWS signature segment = BASE64URL(DER_signature)
~~~

Correct:

~~~text
JWS signature segment = BASE64URL(R_fixed_width || S_fixed_width)
~~~

If the signing API outputs DER, convert DER to JOSE raw before Base64URL-encoding. If the verifying API expects DER, convert JOSE raw to DER before calling that API.

## 5. Converting DER to JOSE Raw

Conversion must operate on a parsed and validated ASN.1 structure, never by slicing bytes at assumed offsets.

General procedure:

1. Parse DER as an ASN.1 `SEQUENCE`.
2. Require the sequence to contain exactly two `INTEGER`s, `R` and `S`.
3. Verify valid/canonical DER encoding per parser and policy.
4. Verify `R` and `S` are positive, non-zero integers strictly less than the curve group order.
5. Extract the unsigned big-endian representation of each value.
6. Strip the leading zero byte that serves solely as DER positive sign-padding.
7. Left-pad each value with zero bytes to the exact curve width.
8. Concatenate the two parts in `R` then `S` order.

~~~text
function derToJose(derSignature, width, curveOrder):
    sequence = strictDerParseSequence(derSignature)
    require sequence has exactly two INTEGER values

    r = parsePositiveInteger(sequence.r)
    s = parsePositiveInteger(sequence.s)

    require 1 <= r < curveOrder
    require 1 <= s < curveOrder

    rBytes = unsignedBigEndian(r)
    sBytes = unsignedBigEndian(s)

    require length(rBytes) <= width
    require length(sBytes) <= width

    rFixed = leftPadWithZero(rBytes, width)
    sFixed = leftPadWithZero(sBytes, width)

    return rFixed || sFixed
~~~

The key point is to strip a `00` byte only when it is DER `INTEGER` sign-padding. Never strip all leading zero bytes after converting to fixed width, because leading zeros are a mandatory part of the JOSE representation.

## 6. Converting JOSE Raw to DER

The reverse direction also requires parsing at the exact width:

1. Determine curve/width from the policy-allowed `alg`.
2. Require the signature to be exactly `2 * width` bytes.
3. Split cleanly into `R` and `S`.
4. Parse each half as an unsigned big-endian integer.
5. Verify `1 <= r < n` and `1 <= s < n`, where `n` is the group order.
6. Encode each value as a canonical positive ASN.1 DER `INTEGER`.
7. Wrap both `INTEGER`s in an ASN.1 DER `SEQUENCE`.
8. Pass the DER signature to the cryptographic API if that API requires DER.

~~~text
function joseToDer(joseSignature, width, curveOrder):
    require length(joseSignature) == 2 * width

    rBytes = joseSignature[0 : width]
    sBytes = joseSignature[width : 2 * width]

    r = unsignedBigEndian(rBytes)
    s = unsignedBigEndian(sBytes)

    require 1 <= r < curveOrder
    require 1 <= s < curveOrder

    rInteger = derEncodePositiveInteger(r)
    sInteger = derEncodePositiveInteger(s)

    return derEncodeSequence(rInteger, sInteger)
~~~

`derEncodePositiveInteger` must produce canonical DER encoding: strip unnecessary leading zeros and add a `00` byte when the top bit of the first byte is 1 so the `INTEGER` is not interpreted as negative. For `P-521`, the DER `SEQUENCE` may require multi-byte length encoding because the total content can exceed 127 bytes.

### 6.1. Do Not Assume a Fixed DER Length

Never assume `ES256` DER is always 70 or 71/72 bytes, `ES384` is always one fixed length, or `ES512` is always one fixed size. The values of `R`/`S` and sign-padding affect the length. Parsers must read tags and lengths according to ASN.1 DER.

Reject structures with a third `INTEGER`, trailing bytes, negative `INTEGER`s, non-canonical encoding, or out-of-range values.

## 7. Fixed Width and Leading Zeros

A common conversion bug is stripping leading zeros from `R` or `S` and concatenating directly. This makes the signature shorter than JOSE requires and shifts the `R`/`S` split boundary.

Example with `ES256`:

~~~text
R mathematical value:
    0x012345...

R JOSE:
    32-byte unsigned big-endian
    left-pad with 0x00 when needed

S JOSE:
    32-byte unsigned big-endian
    left-pad with 0x00 when needed

Signature:
    R[32] || S[32] = 64 bytes
~~~

DER `INTEGER`, by contrast, uses the minimum length needed to represent a positive integer. If the value has a leading byte from `0x80` to `0xFF`, DER prepends `0x00` to keep the sign positive. That byte is not part of the mathematical value.

For `P-521`:

- The JOSE width of `R` and `S` is 66 bytes.
- Never use 65 bytes simply because some libraries display integer sizes rounded to the nearest bit boundary.
- Values smaller than `2^520` may need leading zero padding to reach 66 bytes.
- Since `P-521` uses only 521 bits inside a 528-bit field, the top byte of valid `R`/`S` values always has zero upper bits; a valid DER `INTEGER` is at most 66 bytes. However, a `SEQUENCE` containing both `INTEGER`s can exceed 127 bytes and require multi-byte DER length encoding.

## 8. JWK Key Representation Differs from Signature Representation

An EC JWK typically represents a public key with:

- `kty`: key type, `EC`.
- `crv`: curve, e.g., `P-256`, `P-384`, `P-521`.
- `x`, `y`: public coordinates.
- `d`: private parameter if the JWK holds a private key; must never be published in a public JWKS.

`x` and `y` follow JWK rules (`Base64urlUInt`/fixed field width per spec), whereas a JOSE ECDSA signature is two fixed-width parts. Do not share a single encode/decode helper for both unless the function explicitly captures each representation's rules.

With `Base64urlUInt`, integers are represented in the minimum number of bytes needed. When building an EC public key for an API requiring curve-width coordinates, pad to the corresponding curve width. For JOSE signatures, `R` and `S` are always fixed width per algorithm.

Do not confuse:

| Data | Typical representation |
| --- | --- |
| JWK `x`, `y` | Public coordinate encoding |
| JWK `d` | Private parameter encoding; must remain secret |
| JWS ECDSA signature | Fixed-width `R \|\| S`, then Base64URL |
| API ECDSA signature | May be ASN.1 DER or raw P1363 depending on API |
| EC private key file | PEM/DER container such as PKCS#8 or another format |
| EC public key file | PEM/DER container such as SubjectPublicKeyInfo or another format |

PEM, PKCS#8, and SubjectPublicKeyInfo describe key containers/encodings. They do not by themselves indicate whether output signatures use DER or JOSE raw.

Raw ECDSA per IEEE P1363 is also normally two fixed-width unsigned integers concatenated as `R || S`. If an API truly follows the P1363 convention with the same curve, same width, and big-endian order, the signature bytes may be directly compatible with JOSE without DER conversion. Still, verify the API documentation and test vectors; the word "raw" alone is insufficient to guarantee format.

## 9. Distinguishing Message-Level APIs from Digest-Level APIs

Beyond signature format, APIs can differ in where data is hashed.

### 9.1. Message-Signing APIs

A high-level API may accept message bytes and apply the selected hash internally:

~~~text
signature = sign(messageBytes, ECDSA_P256_SHA256)
~~~

In this case, the caller passes the exact JWS Signing Input. Do not pre-hash with SHA-256 if the API hashes internally, otherwise you will sign the SHA-256 of the digest instead of the `ES256` signing input.

### 9.2. Digest-Signing APIs

A low-level API may require a precomputed digest:

~~~text
digest = SHA256(jwsSigningInput)
signature = signDigest(privateKey, digest)
~~~

Only use a digest-level API when the contract explicitly specifies which digest it expects and guarantees it will not hash again. Verify whether the API handles digest truncation per ECDSA/curve rules or expects the caller to handle it.

### 9.3. Avoiding Double Hashing and Hash Mismatches

Common mistakes:

- Hashing the signing input before passing it to a `SignData`-style API that hashes internally.
- Passing the raw JSON payload instead of the JWS Signing Input.
- Hashing the complete compact JWT string, including the signature segment.
- Using SHA-256 for `ES384`/`ES512`.
- One side signing a digest while the other verifies a message.

Tests must prove both sides use the exact same signing input and hashing rules.

## 10. ECDSA Nonce `k` and Signing Security

ECDSA uses a temporary secret nonce value `k` for each signature. This nonce is distinct from the JWT `jti` claim, OAuth `nonce`, or DPoP server nonce.

If the same private key reuses the same `k` across two different messages, or if the nonce is predictable/biased, an attacker can recover the private key from the signatures. Therefore:

- The randomness source must be cryptographically strong when using random nonces.
- Never implement `k` generation using a standard non-cryptographic PRNG.
- Never reuse nonces across signatures.
- Protect against side-channel attacks and implementation bugs in the signing device.
- Prefer maintained, audited libraries and cryptographic modules.

RFC 6979 defines deterministic ECDSA nonce generation from the private key and digest, eliminating reliance on per-signature random nonces. Deterministic signatures per RFC 6979 are valid ECDSA signatures; however, having both sides use the same deterministic implementation is not required for mutual verification.

Two ECDSA signatures with different bytes can both be valid for the same signing input and public key because the nonce `k` can differ. Interoperability tests must assert verification success, not require two signing runs to produce identical signature strings.

## 11. High-S / Low-S and Signature Canonicalization

For any valid ECDSA signature `(r, s)`, the pair `(r, n - s)` also verifies validly in the same group, where `n` is the group order. This is a form of signature malleability: one message can have multiple valid signature representations.

Some protocols or ecosystems enforce a low-S rule to select a canonical representation, typically requiring `s <= n/2`. However, do not arbitrarily enforce low-S on all ECDSA JWS tokens unless the token profile or protocol requires it.

When integrating:

- Determine whether the verifier enforces low-S.
- Do not assume all signing APIs normalize `S` identically.
- If the profile requires low-S, normalize or reject according to the exact contract and test both sides.
- Never modify `S` arbitrarily after signing without understanding its effect on signatures and semantics.
- Never use raw signature bytes as a unique message identifier if the system must tolerate malleability.

For JWT, use appropriate claims/identifiers such as `jti` and business state to identify tokens/operations, rather than relying on a hash of signature bytes as a unique logical identifier.

## 12. Binding Algorithm, Curve, and Key

When verifying a JWS, the algorithm in the JOSE header is untrusted input. The verifier must enforce an allowlist and bind keys to algorithms/curves.

Example conditions for `ES256`:

- JWS `alg` is `ES256`.
- JWK `kty` is `EC`.
- JWK `crv` is `P-256`.
- Public key coordinates are valid on the curve.
- Key is authorized for `verify`/`sign` per metadata and policy.
- Hash is SHA-256.
- Signature segment decodes to exactly 64 JOSE raw bytes.

Similarly, `ES384` must use `P-384`/SHA-384/96-byte signature; `ES512` must use `P-521`/SHA-512/132-byte signature.

Never:

- Use a `P-256` key to verify a token claiming `ES384`.
- Accept an `alg` simply because the crypto API supports trying several algorithms.
- Use a private JWK embedded in a token as a trusted key source.
- Fetch public keys from arbitrary URLs in headers.
- Share the same key ID across multiple issuers without namespacing by issuer.
- Automatically fall back from `ES256` to another algorithm when verification fails.

## 13. Integration Flow Between JOSE and Cryptographic APIs

### 13.1. Signing JWS with a Crypto API That Returns DER

~~~text
1. Build protected header and payload bytes.
2. Base64URL-encode header and payload per JWS.
3. Construct exact signing input: encodedHeader + "." + encodedPayload.
4. Sign signing input using the exact curve and hash for the ES alg.
5. Receive DER signature from the crypto API.
6. Parse DER and validate R/S.
7. Convert R/S to fixed-width JOSE raw.
8. Base64URL-encode raw signature without padding.
9. Join the three parts into JWS Compact Serialization.
~~~

### 13.2. Verifying JWS with a Crypto API That Expects DER

~~~text
1. Parse compact JWS and enforce input size limits.
2. Read unverified header; use only to select profile/key from trusted configuration.
3. Verify alg is allowlisted and matches curve/key.
4. Base64URL-decode signature segment.
5. Verify raw signature length equals 2 * curveWidth.
6. Split R and S, validate range.
7. Convert JOSE raw to canonical ASN.1 DER.
8. Construct exact signing input from the first two compact segments.
9. Call crypto API verify with exact curve/hash/key.
10. If signature is valid, continue validating iss, aud, exp, nbf, typ, and profile.
~~~

If the JOSE library already handles raw/DER conversion internally, do not convert a second time. Add an adapter only at API boundaries that actually require it.

## 14. Common Integration Mistakes

| Mistake | Cause | Symptom / Resolution |
| --- | --- | --- |
| Putting DER directly into JWS | JOSE requires fixed-width `R\|\|S` | Convert DER to raw before Base64URL |
| Feeding JOSE raw into DER-only API | API parser expects ASN.1 `SEQUENCE` | Convert raw to canonical DER |
| Wrong signature length | Wrong curve or stripped leading zero | Check 64/96/132-byte lengths |
| `R`/`S` swapped | Adapter joins in wrong order | Always place `R` before `S` |
| Lost zero padding | Stripped leading zeros in fixed-width raw | Left-pad each integer to exact width |
| Negative DER `INTEGER` | Missing sign-padding handling | Parse canonical positive `INTEGER`s |
| Using SHA-256 for all `ES` algs | Hash not bound to `alg` | `ES256`/`384`/`512` use matching hashes |
| Double hashing | Using message API after pre-hashing | Choose either message API or digest API |
| Signing payload instead of signing input | Non-compliance with JWS | Sign exact `encodedHeader + "." + encodedPayload` |
| Re-serializing JSON during verify | Signing bytes altered | Use exact compact signing input |
| Wrong curve alias | Confusing similar curves | Verify curve parameters, not just name |
| Comparing signature bytes across two runs | ECDSA uses distinct nonces | Verify signatures, do not compare bytes |
| Enforcing low-S unilaterally | Policy mismatch across sides | Align profile and test compatibility |
| Accepting malformed DER | Overly permissive parser | Strict DER parsing and `R`/`S` range validation |

## 15. Cross-Library Compatibility Testing

Interoperability tests should cover at least two directions:

- JOSE side signs, cryptographic API verifies.
- Cryptographic API signs, JOSE side verifies.

Run separately for each deployed algorithm/curve.

### 15.1. Test Matrix

| Test | ES256 | ES384 | ES512 | Expected outcome |
| --- | --- | --- | --- | --- |
| JOSE sign → JOSE verify | Yes | Yes | Yes | Success |
| JOSE sign → API verify | Yes | Yes | Yes | Success via adapter if needed |
| API sign → JOSE verify | Yes | Yes | Yes | Success via adapter if needed |
| DER signature placed directly into JWS | Yes | Yes | Yes | Detected/rejected |
| Raw signature passed to DER-only API | Yes | Yes | Yes | Adapter converts before verify |
| Signature missing leading zero byte | Yes | Yes | Yes | Rejected for invalid length |
| Signature with extra bytes | Yes | Yes | Yes | Rejected |
| `R`/`S` equal to zero or exceeding curve order | Yes | Yes | Yes | Rejected |
| Wrong hash or wrong curve | Yes | Yes | Yes | Rejected |
| Modified payload/header | Yes | Yes | Yes | Signature rejected |

### 15.2. Test Vectors and Property Tests

Use standard test vectors from RFC 7515 and RFC 7518, together with test vectors from the integrated library/crypto provider.

Useful property tests:

- DER to JOSE and back to DER preserves the mathematical `R`/`S` values.
- JOSE to DER and back to JOSE reproduces the exact original fixed-width sequence for valid inputs.
- Every generated JOSE signature has the exact length for its curve.
- Malformed DER is never accepted by the parser.
- Valid signatures verify in a second independent library.
- Modified signature bytes fail verification.

Do not require running `sign(message)` twice to produce identical bytes. With random-nonce ECDSA, signatures can differ byte-for-byte yet all verify validly. If a system requires deterministic signatures, that is a separate requirement on nonce generation, not a basic interoperability requirement.

## 16. Error Checking and Input Limits

Signatures are untrusted input. Adapters must reject malformed inputs before calling cryptographic APIs or fail closed on exceptions.

Checks:

- Malformed Base64URL or oversized inputs.
- JWS does not have exactly three compact segments.
- Decoded signature segment has wrong length.
- DER missing `SEQUENCE`/`INTEGER`, invalid length, or trailing bytes.
- Negative, zero, oversized, or out-of-order `INTEGER`s.
- Non-canonical DER encoding.
- Key curve does not match `alg`.
- Public key not on curve or invalid parameters.
- Header contains disallowed `alg`.
- `kid` not in trusted issuer's key set.

Never try DER, raw, multiple curves, or multiple hashes sequentially until one succeeds. Auto-detecting formats blurs the contract, expands the attack surface, and can cause divergent interpretations across verifiers.

## 17. Migrating Existing ECDSA APIs to JOSE

When migrating an existing ECDSA signing system to JWT/JWS, inventory:

1. Current curve and key pair.
2. Hash currently applied by the API.
3. Whether the API takes a message or a digest.
4. Whether signature output is DER or raw P1363.
5. Whether public keys are distributed as PEM, DER, or JWK.
6. Whether the corresponding JOSE `alg` is supported.
7. Whether the conversion adapter lives on the signing side, verifying side, or inside the JOSE library.
8. How rotation and `kid` are managed.
9. Which consumers must be updated and in what rollout order.

Avoid changing curve, hash, key format, signature format, and token profile simultaneously unless necessary. Step-by-step migration makes compatibility failures easier to isolate.

### 17.1. Rollout Strategy

- Generate new keys or confirm existing keys match the required curve/profile.
- Publish the matching public JWK without publishing private parameters.
- Add the adapter/JOSE library and test bidirectionally.
- Run shadow verification on test tokens or controlled traffic; never use shadow results to grant access.
- Deploy verifiers supporting the new key/`alg` before the issuer starts issuing tokens.
- Issue new tokens with explicit `alg`, `kid`, and profile.
- Monitor verification errors by issuer, `kid`, `alg`, and consumer.
- Remove the legacy verification path after the transition window ends and legacy tokens are no longer accepted.

If old and new tokens must be supported simultaneously, use an explicit profile allowlist. Never let a token pick an arbitrary format or algorithm.

## 18. Operational Observability and Troubleshooting

When signatures fail interoperability, logs and metrics should distinguish:

- Signature length mismatch.
- JOSE raw/DER format mismatch.
- ASN.1 parse failure.
- Curve/key mismatch.
- Algorithm/hash mismatch.
- Signature verification failure.
- Unknown `kid`/key lookup failure.
- Issuer/audience/profile validation failure.

Never log private keys, raw tokens, or sensitive full signatures/payloads. You may log `alg`, `kid`, normalized issuer, signature length, and technical error codes. Restrict verbose parser logs in production to avoid data leaks or log injection.

A format mismatch often shows up across a whole cohort of consumers after rolling out a library or adapter. Tracking error rates by producer/consumer version speeds up isolation.

## 19. Self-Check Scenario

An issuer issues a JWS with `alg=ES256`. A consumer's cryptographic API accepts message bytes and returns an ASN.1 DER signature. The integration team directly Base64URL-encodes the DER bytes into the signature segment. Another JOSE consumer rejects every token, even though both public key and curve are `P-256`.

**Question 1:** Why are the signatures rejected?

**Answer:** JWS ECDSA requires the signature segment to be Base64URL of `R || S` with 32 bytes each. The consumer is receiving Base64URL of an ASN.1 DER `SEQUENCE`, so both format and length violate JOSE.

**Question 2:** Must the private/public keys be replaced?

**Answer:** Not necessarily. If the key pair is valid `P-256` and the hash is SHA-256, you can keep the keys and convert the DER signature to JOSE raw with a compliant adapter. Confirm that the API actually signs the exact JWS Signing Input.

**Question 3:** Is stripping leading zeros from `R`/`S` to shorten DER valid?

**Answer:** Never manipulate signatures by arbitrary byte slicing. DER must be parsed via ASN.1; JOSE raw must left-pad each number to exactly 32 bytes. Leading zeros have different meanings in the two formats.

**Question 4:** Must two signing operations on the same payload produce identical signature bytes?

**Answer:** No. ECDSA can use different nonces `k` and produce different signature bytes that all verify validly. Test compatibility by verification, not by comparing signature bytes.

## 20. Summary

JOSE ECDSA and many cryptographic APIs use the same underlying mathematical algorithm yet differ in byte formatting. JWS requires fixed-width raw `R || S` signatures: 64 bytes for `ES256`, 96 bytes for `ES384`, and 132 bytes for `ES512`. Many APIs return variable-length ASN.1 DER.

For interoperability, convert properly between DER and raw, preserve leading zeros according to each format's rules, bind curve/hash to JOSE `alg`, and sign the exact JWS Signing Input. Also distinguish message APIs from digest APIs, manage ECDSA nonces safely, and never compare byte equality across separate ECDSA signing operations.

**ECDSA compatibility is not just having the same curve and hash; it also requires the exact same signed input, the same digest handling rules, and the right signature format at the JOSE/API boundary.**

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Signing Input, Compact Serialization, and ECDSA test vectors.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structure.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): `ES256`, `ES384`, `ES512`, and ECDSA signature format in JOSE.
- [RFC 6979 — Deterministic Usage of the Digital Signature Algorithm (DSA) and Elliptic Curve Digital Signature Algorithm (ECDSA)](https://www.rfc-editor.org/rfc/rfc6979): deterministic ECDSA nonce generation.
- [SEC 1 — Elliptic Curve Cryptography](https://www.secg.org/sec1-v2.pdf): elliptic curve signature/key representations and operations.
- [ITU-T X.690 — ASN.1 encoding rules](https://www.itu.int/rec/T-REC-X.690): BER/CER/DER and ASN.1 encoding.
