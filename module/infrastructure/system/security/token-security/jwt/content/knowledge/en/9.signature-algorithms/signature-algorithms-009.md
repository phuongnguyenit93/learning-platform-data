# ECDSA Signature Format in JOSE and Cross-System Conversion Bugs

## 1. Why Does ECDSA Signature Formatting Easily Cause Interoperability Bugs?

ECDSA generates a signature from two integers `r` and `s`. However, cryptographic libraries do not always return these two integers in the same format:

- Many general-purpose cryptographic APIs return signatures in **ASN.1 DER**, a variable-length structure.
- Some APIs return **IEEE P1363** format, concatenating the two integers as fixed-width fields.
- **JOSE/JWS requires fixed-width concatenation `R || S`**, not ASN.1 DER.

If an issuer takes DER and Base64URL-encodes it directly into a JWT, a JWS-compliant verifier may reject the signature. Conversely, if a verifier passes raw `R || S` into an API accepting only DER, verification also fails. This is a format integration bug, not necessarily a key or ECDSA algorithm bug.

This lesson belongs to the **Signature Algorithms** chapter of the **Security - JSON Web Token (JWT)** module. Scope covers ECDSA signature formatting in JOSE, DER-to-raw and raw-to-DER conversions, leading-byte handling, lengths, range validation, and interoperability testing. Content applies generally, independent of programming language or framework.

## 2. ECDSA Produces Two Integers R and S

### 2.1. The Mathematical Signature

ECDSA signs a message using a private key and yields a pair of integers:

~~~text
signature = (r, s)
~~~

Both values belong to the integer domain modulo the order `n` of the curve's generator point:

~~~text
1 <= r < n
1 <= s < n
~~~

The corresponding public key and curve are used to verify the `(r,s)` pair. These numbers are not the X/Y coordinates of the public key, nor are they two independent digests.

### 2.2. Each Curve Has a Different Width

In JWS, each integer is encoded as a fixed byte length matching the curve's coordinate width:

| JWS `alg` | Curve | Width of Each R/S Integer | Signature Length |
| --- | --- | ---: | ---: |
| `ES256` | P-256 | 32 bytes | 64 bytes |
| `ES384` | P-384 | 48 bytes | 96 bytes |
| `ES512` | P-521 | 66 bytes | 132 bytes |

For P-521, 66 bytes are required to hold a 521-bit integer. The two fields R and S therefore occupy 132 bytes in total.

### 2.3. JWS Does Not Store the Pair as JSON

JWS neither stores `r` and `s` as two JSON fields nor uses delimiter-separated hex strings. The two integers are encoded into bytes according to standard rules and concatenated directly:

~~~text
signatureBytes = I2OSP(r, width) || I2OSP(s, width)
~~~

Where:

- `I2OSP` converts an unsigned integer into a fixed-width byte string.
- Bytes are ordered in **big-endian** order.
- If an integer needs fewer bytes than the required width, `0x00` bytes are prepended on the left.
- `||` denotes byte concatenation.

## 3. ECDSA Format in JOSE/JWS

### 3.1. Raw Fixed-Width R || S

According to RFC 7518, Section 3.4, a JWS ECDSA signature consists of two equal-length octet sequences concatenated into a single sequence:

~~~text
R = I2OSP(r, width)
S = I2OSP(s, width)
JWS_signature = R || S
~~~

Required lengths:

| Algorithm | Raw Signature After Base64URL Decoding |
| --- | ---: |
| ES256 | Exactly 64 bytes |
| ES384 | Exactly 96 bytes |
| ES512 | Exactly 132 bytes |

This format is often called **raw ECDSA**, **P1363**, or **IEEE P1363 fixed-width** in library documentation. When seeing those names, still inspect the API docs to ensure output bytes are ordered R first, S second, at the exact JWS width.

### 3.2. What Is ASN.1 DER?

DER is an ASN.1 data encoding following Distinguished Encoding Rules. A DER ECDSA signature typically has the structure:

~~~text
SEQUENCE {
    INTEGER r
    INTEGER s
}
~~~

Each INTEGER is a signed integer in two's complement representation. Because ECDSA's R and S must be positive, DER may require a leading `0x00` byte on an INTEGER to keep it positive if the first data byte has its most significant bit set to 1.

Illustrative structure example:

~~~text
30 <sequence-length>
   02 <r-length> <r-integer-bytes>
   02 <s-length> <s-integer-bytes>
~~~

The bytes `30` and `02` are common ASN.1 tags for SEQUENCE and INTEGER. Lengths are encoded per DER rules. If the content length exceeds 127 bytes, DER uses long-form length encoding; P-521 signatures can fall into this case.

**DER length varies** depending on how R and S are represented. One INTEGER may need a `0x00` sign byte while another does not. Thus DER does not have the fixed 64/96/132-byte length of a JWS signature.

### 3.3. DER and Raw P1363 Are Not Directly Interchangeable

| Characteristic | ASN.1 DER | JOSE raw R \|\| S |
| --- | --- | --- |
| Structure | SEQUENCE containing two INTEGERs | Two directly concatenated byte fields |
| Length | Variable | Fixed per curve |
| INTEGER | Signed with DER length rules | Unsigned, big-endian, fixed width |
| Leading `0x00` byte | Can be a mandatory sign byte | Can be padding to reach fixed width |
| Usable directly in JWS | No | Yes |
| Usable directly with DER-only APIs | Yes | No, unless API supports P1363 |

Never Base64URL-encode the full DER structure and treat it as a JWS signature segment. Nor should you strip two leading tag bytes or split DER in half by fixed length. Parse ASN.1 properly and convert R/S.

## 4. Rules for Converting DER to JOSE Raw R || S

### 4.1. Determine Width from Algorithm

Before converting, determine the JWS algorithm from trusted config and the key's curve:

| `alg` | Curve | Width |
| --- | --- | ---: |
| ES256 | P-256 | 32 bytes |
| ES384 | P-384 | 48 bytes |
| ES512 | P-521 | 66 bytes |

Do not pick width by guessing from DER length. DER has variable length and multiple valid encodings depending on R/S lengths.

### 4.2. Strict DER Parsing

DER-to-raw workflow:

1. Parse a complete DER SEQUENCE.
2. Confirm the SEQUENCE contains strictly two INTEGERs: R and S.
3. Confirm length encodings are valid DER, definite-length, and minimal per DER.
4. Confirm no trailing bytes remain after the SEQUENCE.
5. Confirm R and S are positive, non-empty, non-negative, and free of redundant leading zeros.
6. If an INTEGER starts with `0x00`, strip that byte only when it is necessary sign-padding because the next byte has its high bit set to 1.
7. After removing valid sign-padding, confirm neither integer exceeds the required width.
8. Prepend `0x00` bytes on the left so each integer reaches exact width.
9. Assemble `R || S` and check `1 <= r,s < n` per the curve order.

The parser must reject malformed DER, negative INTEGERs, zero INTEGERs, oversized INTEGERs, non-minimal lengths, missing INTEGERs, or trailing bytes. Never attempt to "fix" invalid data to construct a seemingly valid signature.

### 4.3. Why Handle Leading 0x00 Bytes Carefully?

A DER INTEGER is a signed integer. If the first byte of a positive value has its high bit equal to 1, DER prepends a `0x00` byte to indicate a positive number:

~~~text
DER INTEGER:
00 A7 31 ...
   ^
   sign byte, can be stripped when converting to unsigned integer
~~~

In raw JWS, R and S fields are **unsigned** integers. A leading `0x00` byte in raw format may be required padding to achieve fixed width; never strip it blindly.

There are two distinct operations:

- **DER -> raw:** strip the exact DER sign-padding byte if present, then left-pad to fixed width.
- **Raw -> DER:** strip leading zero bytes from the unsigned representation to obtain the minimal integer, then prepend one `0x00` byte if needed to avoid negative interpretation.

Confusing these two operations is a common cause of dropped bytes or corrupted integers.

### 4.4. DER-to-Raw Pseudocode

~~~text
function derToJose(derSignature, width, curveOrder):
    sequence = parseStrictDerSequence(derSignature)
    require sequence.consumesAllInput
    require sequence.containsExactlyTwoIntegers

    rBytes = parsePositiveMinimalDerInteger(sequence.integer1)
    sBytes = parsePositiveMinimalDerInteger(sequence.integer2)

    require rBytes is not empty
    require sBytes is not empty

    r = OS2IP(rBytes)
    s = OS2IP(sBytes)
    require 1 <= r < curveOrder
    require 1 <= s < curveOrder

    require length(rBytes) <= width
    require length(sBytes) <= width

    R = leftPadWithZeroBytes(rBytes, width)
    S = leftPadWithZeroBytes(sBytes, width)

    return R || S
~~~

`parsePositiveMinimalDerInteger` must perform true DER validation: reject negative INTEGERs and redundant leading zeros; strip a leading `0x00` byte only if it is valid sign-padding. Never write an ad-hoc DER parser by scanning for `02` tag bytes in a buffer.

## 5. Rules for Converting JOSE Raw R || S to DER

### 5.1. Splitting the Two Fixed-Width Fields

When a verifier uses an API that accepts only DER, convert the raw JWS signature to DER:

1. Base64URL-decode the signature segment.
2. Determine width from the policy-permitted `alg` and curve.
3. Verify total length equals `2 * width`.
4. Take the first `width` bytes as R and the next `width` bytes as S.
5. Convert each field from unsigned big-endian to an integer.
6. Verify `1 <= r,s < n`.
7. Encode each integer as a minimal positive DER INTEGER.
8. Wrap both INTEGERs in a DER SEQUENCE with valid lengths.
9. Pass the DER to the ECDSA verification API.

### 5.2. Raw-to-DER Pseudocode

~~~text
function joseToDer(rawSignature, width, curveOrder):
    require length(rawSignature) == 2 * width

    R = rawSignature[0 : width]
    S = rawSignature[width : 2 * width]

    r = OS2IP(R)
    s = OS2IP(S)
    require 1 <= r < curveOrder
    require 1 <= s < curveOrder

    derR = encodeMinimalPositiveDerInteger(r)
    derS = encodeMinimalPositiveDerInteger(s)

    return encodeDerSequence(derR || derS)
~~~

`encodeMinimalPositiveDerInteger` must:

- Strip leading zero bytes of the unsigned representation to form a minimal INTEGER.
- Retain at least one byte if needed to represent the value.
- Prepend one `0x00` byte if the first remaining byte has its high bit equal to 1.
- Write exact DER lengths.

If a library natively supports P1363/fixed-width signatures, you can pass raw R||S directly and skip the conversion step. Confirm the API mode via official docs and tests rather than relying on generic function names.

## 6. Illustrating Lengths and Leading-Byte Bugs

### 6.1. ES256

ES256 uses P-256, so each field is 32 bytes:

~~~text
raw signature:
+-------------------------------+-------------------------------+
| R: 32 bytes                   | S: 32 bytes                   |
+-------------------------------+-------------------------------+
|<---------------- 64 bytes total ------------------------------>|
~~~

After unpadded Base64URL encoding, the signature segment is 86 characters. DER is typically ~70–72 bytes, though actual length varies depending on whether R/S need sign-padding.

### 6.2. ES384 and ES512

| Algorithm | R | S | Total Raw | Unpadded Base64URL |
| --- | ---: | ---: | ---: | ---: |
| ES256 | 32 bytes | 32 bytes | 64 bytes | 86 characters |
| ES384 | 48 bytes | 48 bytes | 96 bytes | 128 characters |
| ES512 | 66 bytes | 66 bytes | 132 bytes | 176 characters |

With ES512, DER content length can exceed 127 bytes and require long-form length encoding. A parser supporting only short-form lengths may pass ES256 yet fail on ES512.

### 6.3. A Leading Zero Byte in Raw Fields Is Not Redundant

Suppose R has a value needing 31 bytes while ES256's width is 32 bytes. Raw R must carry a leading `0x00` byte to reach 32 bytes. Stripping that byte shrinks the total signature to 63 bytes and shifts S's offset.

Conversely, a DER INTEGER can start with `0x00` due to sign rules. That byte is not necessarily part of the unsigned value's significant bytes. Conversion must respect each format's semantics rather than calling a generic zero-trimming helper.

## 7. Placing Conversion at the Right Point in the JWS Flow

### 7.1. When Signing a JWT

Correct signing flow:

~~~text
header64 = BASE64URL(UTF8(protectedHeaderJSON))
payload64 = BASE64URL(UTF8(payloadJSON))
signingInput = ASCII(header64 + "." + payload64)

derSignature = ECDSA_SIGN(privateKey, signingInput, hash)
rawSignature = DER_TO_JOSE(derSignature, curveWidth)

jwt = header64 + "." + payload64 + "." + BASE64URL(rawSignature)
~~~

If the signing API already returns fixed-width raw P1363, omit `DER_TO_JOSE`. Never convert the signing input or payload; convert only **the signature bytes**.

### 7.2. When Verifying a JWT

Verification flow:

~~~text
(header64, payload64, signature64) = parseJws(token)
header = parseProtectedHeader(BASE64URL_DECODE(header64))

require header.alg in configuredAllowlist
key = resolveTrustedKey(issuerPolicy, header.kid, header.alg)
rawSignature = BASE64URL_DECODE(signature64)

signingInput = ASCII(header64 + "." + payload64)
derSignature = JOSE_TO_DER(rawSignature, curveWidth, curveOrder)

require ECDSA_VERIFY(key, signingInput, derSignature, hash)
validateClaimsAndAuthorizationPolicy()
~~~

If the verification API accepts raw P1363, you may omit `JOSE_TO_DER`. Do not parse and re-serialize JSON to build the signing input; use the verbatim first two Base64URL segments.

### 7.3. Conversion Diagram Between Issuer and Verifier

~~~mermaid
flowchart TD
    A[Issuer builds header64.payload64] --> B[Signing input]
    B --> C[ECDSA library]
    C --> D{Signing API format}
    D -->|DER| E[DER to raw R||S]
    D -->|P1363 raw| F[Validate fixed width]
    E --> G[Base64URL signature]
    F --> G
    G --> H[JWS Compact]
    H --> I[Verifier Base64URL-decodes]
    I --> J{Verify API format}
    J -->|Accepts DER| K[Raw R||S to DER]
    J -->|Accepts raw| L[Validate fixed width]
    K --> M[ECDSA verify]
    L --> M
~~~

## 8. Common Conversion Mistakes

| Mistake | Cause | Consequence | Fix |
| --- | --- | --- | --- |
| Putting DER directly into JWS | Confusing DER with raw R\|\|S | Verifier rejects due to wrong format/length | Convert DER to fixed-width raw |
| Passing raw to a DER-only API | Missing reverse conversion | API ASN.1 parsing fails | Convert raw to standard DER |
| Splitting DER in half | DER has tag/length headers and variable length | R/S completely corrupted | Parse ASN.1 instead of slicing buffer |
| Stripping all leading zeros | Confusing DER sign-padding with raw padding | Lost width, shifted S, or altered value | Strip only valid DER sign-padding; raw must preserve width |
| Failing to zero-pad raw to full width | Encoding integers without fixed width | Signature shorter than specified | Left-pad R/S to exact width |
| Not handling DER long-form lengths | Parser assumes 1-byte length | ES512 can fail | Use a compliant DER parser |
| Accepting negative or zero INTEGERs | Lenient parser | Invalid R/S values | Validate positive INTEGERs and value range |
| Not checking trailing bytes | Only parsing prefix | Accepts ambiguous inputs | Require parser to consume full input |
| Using wrong width | Confusing ES512 with P-512 or wrong curve | Wrong signature length | Derive width from JWA algorithm/curve |
| Swapping R and S order | Different library or adapter convention | Signature fails verification | Standardize on R first, S second |
| Comparing signatures byte-for-byte across signings | ECDSA can use different nonces | Tests fail even though both signatures are valid | Verify signatures instead of assuming identical bytes |

### 8.1. Never Guess Format by Length Alone

An adapter must never try DER, and if that fails treat the bytes as raw, or vice versa. Auto-guessing masks misconfigurations and causes inconsistent behavior across versions.

An API's output format must be explicitly defined in config/integration:

- ASN.1 DER.
- Fixed-width raw/P1363.
- A documented custom wrapper format.

Once defined, validate the corresponding length and structure. If data fails to match the configured format, reject with a clear error.

### 8.2. Never Confuse Signature Errors with Claims Errors

A verifier can reject a token for multiple reasons:

- Wrong DER/raw conversion: format or cryptographic verification error.
- Wrong public key: key selection error.
- Curve/alg mismatch: algorithm configuration error.
- Valid signature yet wrong `iss`, `aud`, `exp`, or permissions: token policy error.

Operational logs should classify errors without logging private keys, secrets, full tokens, or sensitive data. For debugging, you may log `kid`, `alg`, configured issuer, signature byte length, and safe error codes.

## 9. Cross-Library Interoperability Testing

### 9.1. Sign and Verify API Matrix

Build a matrix covering every critical signer/verifier pair:

| Signer Returns | Verifier Accepts | Required Handling | Outcome |
| --- | --- | --- | --- |
| DER | DER | No format conversion in adapter | PASS |
| DER | Raw/P1363 | DER to raw | PASS |
| Raw/P1363 | DER | Raw to DER | PASS |
| Raw/P1363 | Raw/P1363 | No format conversion | PASS |
| DER | Raw, yet sent raw DER | Format mismatch | FAIL |
| Raw | DER, yet sent raw R\|\|S | Format mismatch | FAIL |

PASS cases should be tested with real tokens and the exact curve, not just isolated conversion unit tests.

### 9.2. Test Vectors and Edge Cases

For each curve, test:

1. R/S with a high-bit-1 leading byte causing DER to require sign-padding.
2. R or S with multiple leading zero bytes in fixed-width raw format.
3. R/S with shorter-than-width length after stripping DER sign-padding.
4. Valid DER with short-form and long-form lengths.
5. DER with redundant leading zeros, negative INTEGERs, or empty INTEGERs.
6. DER missing R/S, having an extra third INTEGER, or trailing bytes.
7. Raw signature shorter or longer than exact width.
8. R/S equal to 0 or greater than/equal to curve order.
9. Signatures created by one library and verified by another.
10. Tokens altered by a single byte after signing.

Use standard algorithm test vectors supplemented by conversion edge cases. Do not rely on one random signature that happened to have no special leading bytes.

### 9.3. ECDSA Does Not Necessarily Produce Identical Signature Bytes

ECDSA can use random nonces, so the same signing input and private key can produce different `(R, S)` pairs. Both remain valid. Some implementations use deterministic nonces per RFC 6979, yet you should not assume every library does so.

Accordingly, interoperability tests should:

- Sign in System A, verify in System B.
- Sign in System B, verify in System A.
- Compare verification outcomes and claims, rather than assuming two signings yield byte-for-byte identical signatures.
- Use fixed test vectors when asserting exact encoded byte outputs.

### 9.4. Test in the Exact Target Deployment Environment

Test with the exact library versions, crypto providers, runtimes, container images, and KMS/HSM used in production. A library can change its default signature format across versions or expose distinct DER/P1363 modes.

Record:

- Name and version of the JOSE/JWT library.
- Name and version of the cryptographic API.
- Signature format returned/accepted by the API.
- Curve and JWS algorithm.
- Signature sizes before/after Base64URL.
- Cross-test and negative test outcomes.

## 10. Implementation Checklist

### 10.1. Issuer Side

- [ ] Identified exact JWS `alg` and curve.
- [ ] Confirmed whether the signing API returns DER or raw/P1363.
- [ ] If API returns DER, converted to fixed-width raw R||S.
- [ ] R and S encoded as unsigned big-endian integers.
- [ ] Each field has exact width 32/48/66 bytes.
- [ ] Validated R/S value ranges.
- [ ] Applied Base64URL only after producing a standard-compliant raw signature.
- [ ] Signing input is the verbatim `header64.payload64`.

### 10.2. Verifier Side

- [ ] Allowlisted `ES256`, `ES384`, or `ES512`.
- [ ] Public key belongs to the right issuer and curve.
- [ ] Signature segment strictly Base64URL-decoded.
- [ ] Raw signature is strictly 64/96/132 bytes.
- [ ] If API only accepts DER, converted raw to standard DER.
- [ ] DER parser rejects negative INTEGERs, wrong lengths, and trailing bytes.
- [ ] Signature verified before trusting claims.
- [ ] Validated `iss`, `aud`, `exp`, `nbf`, token type, and permissions.

### 10.3. System-Wide

- [ ] Executed test vectors and edge-case tests for every curve.
- [ ] Executed cross signer-verifier tests.
- [ ] Confirmed gateway and services share understanding of the format.
- [ ] Tested against actual production provider/KMS/HSM.
- [ ] Separated format errors, signature errors, and claims errors.
- [ ] No private keys, secrets, or sensitive tokens logged.

## 11. Self-Check Questions

1. Why does JWS not use raw ASN.1 DER for ECDSA signatures?
2. How does raw R||S format differ from DER in structure, length, and INTEGER representation?
3. How many raw signature bytes do ES256, ES384, and ES512 require?
4. Why does a positive DER INTEGER sometimes have a leading `0x00` byte?
5. When converting DER to raw, why must each integer be left-padded to fixed width?
6. When converting raw to DER, why must the sign byte be handled again?
7. Why must a DER parser reject trailing bytes and invalid length encodings?
8. Why should you not auto-detect whether an API returns DER or P1363 from a single signature sample?
9. Why can two ECDSA signings of the same message yield different signature bytes while both verify?
10. If signature verification succeeds yet `aud` is wrong, should the verifier accept the JWT?

## 12. Standards and References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS Compact structure, signing input, and signature segment.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), especially **Section 3.4** specifying ES256/ES384/ES512 and R||S representation.
- [RFC 3279 — Algorithms and Identifiers for the Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc3279), ASN.1 ECDSA signature format in the X.509 ecosystem.
- [ITU-T X.690 — ASN.1 encoding rules: BER, CER and DER](https://www.itu.int/rec/T-REC-X.690), ASN.1 DER encoding rules.
- [RFC 6979 — Deterministic Usage of DSA and ECDSA](https://www.rfc-editor.org/rfc/rfc6979), deterministic nonces and ECDSA tests.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), verifying algorithms, keys, and JWT context.
