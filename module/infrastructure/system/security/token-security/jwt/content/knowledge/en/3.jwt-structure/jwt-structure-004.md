# Base64url, Separator Characters, and Differences from Standard Base64

## 1. Where Does Base64url Appear in JWT?

JWTs are typically transmitted as **Compact Serialization** strings. Binary data or JSON text parts are converted into character strings so they can be transmitted over text-based protocols. This conversion mechanism is **Base64url**.

The name can be misleading: Base64url is a variant of **Base64**, defined in RFC 4648, designed to use a character set suitable for URLs and filenames. Base64url **is not secret encryption**, does not sign tokens, does not verify tokens, and does not compress data. It simply converts bytes into characters that can be represented more safely across many transport contexts.

For JWTs in JOSE Compact form:

- **JWS Compact** has three parts: protected header, payload, and signature.
- **JWE Compact** has five parts: protected header, encrypted key, initialization vector, ciphertext, and authentication tag.
- Parts are separated by the ASCII dot character **`.`**.
- Data parts are represented using Base64url per Compact Serialization rules; **`=`** padding characters are omitted.

General model:

~~~text
JWS Compact:
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)

JWE Compact:
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(iv).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
~~~

The dot is not in the Base64url alphabet, so it can serve as a separator without colliding with the contents of any part.

## 2. How Does Standard Base64 Work?

Base64 converts a byte sequence into readable characters transmissible in text environments. The algorithm takes groups of **3 bytes (24 bits)**, splits them into **4 groups of 6 bits**, and maps each 6-bit group to a character in the Base64 alphabet.

The standard Base64 table has 64 characters:

- `A` through `Z`: 26 characters.
- `a` through `z`: 26 characters.
- `0` through `9`: 10 characters.
- `+` and `/`: the last 2 characters.

Each character represents a value from 0 to 63. Because 3 input bytes produce 4 output characters, Base64 expands data by roughly **one-third** (excluding padding).

For example, the three ASCII bytes of the word `JWT` are:

~~~text
J  = 0x4A
W  = 0x57
T  = 0x54

Bytes: 4A 57 54
Base64: SldU
~~~

In this example, the output contains no `+` or `/` characters, so standard Base64 and Base64url are identical.

## 3. How Does Base64url Differ from Base64?

Base64url keeps most of the Base64 algorithm intact but replaces two characters to reduce issues when placing data in URLs and filenames:

| 6-bit value | Standard Base64 | Base64url |
| --- | --- | --- |
| 62 | `+` | `-` |
| 63 | `/` | `_` |

The remaining characters (`A-Z`, `a-z`, `0-9`) are unchanged.

Another difference lies in padding:

- Standard Base64 typically appends `=` characters so the output length is a multiple of 4.
- Base64url in general may be used with or without padding depending on protocol rules.
- **JWS Compact and JWE Compact require unpadded Base64url**, so all trailing `=` characters are omitted from each part.

Example with two bytes `FB FF`:

~~~text
Input bytes:    FB FF

Base64:         +/8=
Base64url:      -_8
~~~

This example illustrates both changes: `+` becomes `-`, `/` becomes `_`, and the `=` padding is omitted in the unpadded Base64url representation of JOSE Compact.

### Why Replace `+` and `/`?

In some URL transmission or form-handling methods, `+` can be interpreted as a space; `/` can carry path-hierarchy meaning. When binary data is converted to Base64url:

- `-` and `_` have no special interpretation like `+` and `/` in those contexts.
- Data requires less percent-encoding when placed in an appropriate URL component.
- Compact tokens can be transmitted as a contiguous text string alongside the dot separators.

This does not mean every position in a URL is an appropriate place for a token. Tokens remain sensitive authentication credentials; avoid placing bearer tokens in query strings because URLs can appear in browser history, logs, analytics, or `Referer` headers.

## 4. `=` Padding and How to Restore It When Decoding

Base64 requires padding to represent a complete final 24-bit group. Depending on the remaining input bytes, Base64 output may have:

| Remaining bytes in final group | Padded Base64 | Compact Base64url |
| --- | --- | --- |
| 0 | No padding needed | No `=` |
| 1 | Append `==` | Omit both `=` |
| 2 | Append `=` | Omit `=` |
| 3 | No padding needed | No `=` |

Therefore, an unpadded Base64url string length can have a remainder of 0, 2, or 3 modulo 4. If the length has a remainder of **1**, the string cannot be a valid Base64 representation under these rules and must be rejected.

When decoding, a library may internally restore padding before performing the Base64 operation. That is an implementation detail of the decoder; a JOSE Compact token transmitted on the wire must still have no padding.

Example restoration rule:

~~~text
remainder = encodedLength mod 4

remainder = 0  -> no padding needed
remainder = 2  -> append "=="
remainder = 3  -> append "="
remainder = 1  -> reject
~~~

**Do not automatically accept arbitrary Base64 forms resembling Base64url.** For Compact JWTs, reject `+`, `/`, `=` padding appearing in a segment, whitespace, characters outside the allowed alphabet, and malformed strings. Just because a library can decode a looser input does not mean that input is valid under the JOSE Compact format.

## 5. The `.` Separator Character in Compact Serialization

The ASCII dot **`.`** separates the parts of a JWS or JWE Compact. Because the dot is not part of the Base64url alphabet, each segment can be clearly identified.

~~~text
JWS: headerPart.payloadPart.signaturePart
       ^           ^
       |           |
     separator   separator

JWE: headerPart.encryptedKey.iv.ciphertext.tag
       ^             ^       ^         ^
       |             |       |         |
     separator     separator ...     separator
~~~

| Token format | Segment count | Dot count | Order |
| --- | ---: | ---: | --- |
| JWS Compact | 3 | 2 | Protected Header, Payload, Signature |
| JWE Compact | 5 | 4 | Protected Header, Encrypted Key, IV, Ciphertext, Authentication Tag |

The dot is a structural character, not a dot belonging to JSON and not a character added inside each segment after Base64url encoding.

### Empty Segments Must Be Preserved

A segment may be empty according to the rules of the token type and algorithm. For example:

- For a JWS without signature protection (`alg` is `none`), the trailing signature segment may be empty. Many bearer token authentication flows must reject this form unless a specific protocol explicitly permits it.
- For a JWE using direct key management (`alg = dir`) or direct ECDH-ES, the Encrypted Key segment may be empty.

Example of a JWE structure with an empty Encrypted Key:

~~~text
protectedHeader..iv.ciphertext.tag
                ^^
          empty second segment
~~~

Two consecutive dots still indicate an empty segment between them. The token still has **five segment slots** and four dots.

Therefore, when splitting the string on dots, the parser must **preserve empty elements**, including the trailing element if the string ends with a dot. A default split operation in some languages/libraries may drop trailing empty elements; use a split method that preserves empty parts or inspect delimiter positions directly.

## 6. How to Read the JWS Compact Structure

An example JWS Compact looks like:

~~~text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
.
eyJzdWIiOiJjdXN0b21lci00MiIsInNjb3BlIjoib3JkZXJzOnJlYWQifQ
.
<base64url-signature>
~~~

When written on one line, the token consists of three segments:

1. **Segment 1:** Base64url of UTF-8 JSON protected header.
2. **Segment 2:** Base64url of payload bytes. For a typical JWT, the payload is a UTF-8 JSON Claims Set.
3. **Segment 3:** Base64url of signature or MAC bytes.

Decoding the first two segments in the example gives:

~~~json
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

~~~json
{
  "sub": "customer-42",
  "scope": "orders:read"
}
~~~

The signature in the example is a placeholder, so this is **not a verifiable token**. Decoding the header and payload only reveals the represented content; it does not verify the signature.

### The Dot Is Also Part of the Signed Data

For JWS Compact, the signing input is constructed from the two original segments and the dot between them:

~~~text
signingInput = ASCII(
    receivedHeaderPart + "." + receivedPayloadPart
)
~~~

The dot between the header and payload is part of the signing input. Do not sign parsed JSON strings, do not omit the dot, and do not modify segments before verifying. If any byte of the two segments changes, the signing input changes and the original signature no longer matches.

## 7. How to Read the JWE Compact Structure

JWE Compact has five segments:

~~~text
protectedHeader.encryptedKey.iv.ciphertext.authenticationTag
~~~

| Segment | Content after Base64url decoding | Can it be empty? |
| --- | --- | --- |
| 1. Protected Header | UTF-8 JSON describing `alg`, `enc`, and metadata | No in a valid JWE |
| 2. Encrypted Key | Wrapped/encrypted content encryption key bytes | Yes, depending on `alg` |
| 3. IV | Initialization vector/nonce bytes | No; length depends on the content encryption algorithm |
| 4. Ciphertext | Encrypted plaintext bytes | No for a JSON JWT Claims Set; length depends on content and algorithm |
| 5. Authentication Tag | Authentication tag bytes | No; length depends on the content encryption algorithm |

Structural illustration example:

~~~text
eyJhbGciOiJSU0EtT0FFUC0yNTYiLCJlbmMiOiJBMjU2R0NNIn0
.
<base64url-encrypted-key>
.
<base64url-iv>
.
<base64url-ciphertext>
.
<base64url-authentication-tag>
~~~

The values in the example are placeholders indicating segment positions, not actual Base64url data, and do not form a decryptable JWE.

In JWE Compact, **AAD (Additional Authenticated Data)** is the ASCII bytes of the Base64url-encoded protected header segment:

~~~text
AAD = ASCII(protectedHeaderSegment)
~~~

The recipient must use the exact original header segment to verify the tag. Do not parse the header JSON and re-serialize it or regenerate Base64url prior to authenticated decryption.

The remaining segments are Base64url-decoded to obtain bytes per the algorithm's requirements; specifically, ciphertext remains encrypted bytes, not directly readable JSON. The CEK must be recovered and the tag successfully verified before using the plaintext.

## 8. Base64url Is Neither Encryption Nor a Signature

The following three operations serve distinct purposes:

| Mechanism | Purpose | Keeps data confidential? | Verifies integrity? |
| --- | --- | --- | --- |
| **Base64url** | Represents bytes as characters | No | No |
| **JWS Signature/MAC** | Detects tampering and authenticates per key | Does not encrypt payload | Yes |
| **JWE Authenticated Encryption** | Encrypts content and authenticates encrypted data | Yes | Yes, per encryption key |

For example, anyone holding a JWS can Base64url-decode the header and payload without the signing key. With JWE, Base64url-decoding the ciphertext segment only yields encrypted bytes; the CEK and authenticated decryption step are needed to retrieve the plaintext.

**Do not use Base64url to hide passwords, secret keys, or personal information.** If claims must remain confidential, use JWE or an appropriate data protection mechanism. If issuer authentication is required, a digital signature/MAC and a trusted key policy are needed; a JWE encrypted with the recipient's public key does not inherently prove who created the token.

## 9. Safe Segment Parsing and Validation Flow

~~~mermaid
flowchart TD
    A["Receive Compact string"] --> B{"Input length within limits?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Split on dot, preserving empty segments"]
    C --> D{"Exactly 3 parts for JWS or 5 parts for JWE?"}
    D -- "No" --> X
    D -- "Yes" --> E["Validate each segment per Compact Base64url"]
    E --> F{"Valid alphabet, padding, length, and encoding?"}
    F -- "No" --> X
    F -- "Yes" --> G["Decode segments according to their roles"]
    G --> H["Verify JWS or decrypt/authenticate JWE"]
    H --> I{"Cryptographic check succeeded?"}
    I -- "No" --> X
    I -- "Yes" --> J["Parse JSON and validate claims per policy"]
~~~

A processor should perform the following steps:

1. **Bound input:** enforce token size limits before splitting or decoding to prevent excessive memory and CPU consumption.
2. **Determine expected structure type:** the protocol or endpoint must know whether it expects JWS or JWE; do not simply guess token type based on untrusted content.
3. **Split segments accurately:** JWS Compact requires three segments, JWE Compact requires five segments; preserve empty segments.
4. **Validate Base64url:** accept only the `A-Z`, `a-z`, `0-9`, `-`, `_` alphabet; Compact Serialization has no `=` padding; check valid length and representation.
5. **Decode by role:** JSON header/payload segments, signature, encrypted key, IV, ciphertext, and tag have different meanings; do not treat all of them as JSON text.
6. **Verify or decrypt:** JWS must verify over the original signing input; JWE must perform authenticated decryption with the exact AAD and reject when the tag is invalid.
7. **Validate content:** only after the cryptographic step succeeds should claims be parsed and policies for `iss`, `aud`, expiration, permissions, and other conditions applied.

Do not auto-repair malformed tokens by replacing `+` with `-`, `/` with `_`, stripping unexpected characters, or removing padding and treating the token as valid. If a token is malformed, reject it. Auto-repair can produce multiple representations for the same data and cause system components to interpret tokens inconsistently.

## 10. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using standard Base64 instead of Base64url | Segments may contain `+` or `/`, violating JOSE Compact format | Use a Base64url encoder |
| Keeping `=` padding in Compact segments | String violates unpadded Base64url of JOSE Compact | Omit padding when encoding; decoder restores internally if needed |
| Thinking Base64url is encryption | Exposes JWS payload because anyone can decode it | Use JWE if content confidentiality is needed |
| Splitting on dots and dropping empty parts | Alters segment count, especially with empty Encrypted Key or empty signature | Preserve empty segments when splitting |
| Miscounting parts | Mistakenly treats JWS as JWE or vice versa | Enforce exact 3 segments/2 dots or 5 segments/4 dots |
| Accepting whitespace or non-alphabet characters | Parsers may interpret tokens differently | Enforce strict format validation |
| Decoding then re-serializing before verification | Alters signing input or AAD | Use original segments verbatim |
| Manually replacing `+`, `/`, or padding to "salvage" a token | Hides token generation bugs and creates inconsistent interpretations | Reject malformed tokens |
| Only checking segment count without cryptographic verification | Forged tokens can still enter application logic | Verify JWS or JWE before trusting content |

## 11. Practical Example: A Token Traversing Multiple System Components

An identity service sends a JWT to an API via an HTTP header:

~~~http
Authorization: Bearer <jwt-compact-token>
~~~

The API receives the Compact string and performs:

- Checks token size and segment count per the token type accepted by the endpoint.
- Verifies each segment matches the unpadded Base64url alphabet.
- Preserves original segments to verify JWS or use as AAD when decrypting JWE.
- Verifies the signature or authentication tag using the configured algorithm and key.
- After verification, parses claims and checks issuer, audience, expiration, and permissions.

A logging system or gateway must not automatically decode and reconstruct the token using its own serialization. Doing so can alter the signing input or AAD. If diagnostic logging is needed, log processing status, correlation IDs, and safe metadata; do not log the raw bearer token.

Base64url gives segments a character set convenient for transmission, but **does not protect the token from theft**. Transport, storage, logs, and token lifecycle must be protected under appropriate policies.

## 12. Knowledge Self-Check

1. Which characters does Base64url replace compared to standard Base64?
2. Why does JOSE Compact omit `=` padding characters?
3. Why can the dot serve as a separator between Base64url segments?
4. How many segments does JWS Compact have, and how many segments does JWE Compact have?
5. Why must the split operation preserve empty segments?
6. Which segment in JWE can be empty when using `alg = dir`?
7. Why does Base64url-decoding a JWS payload require no key yet fail to prove the token is valid?
8. How does the dot between the header and payload participate in the JWS signing input?
9. Why must you not parse and re-serialize the header before using it as JWE AAD?
10. If a segment contains `+`, `/`, or `=` in a Compact JWT, what should the processor do?

**Key takeaway:** Base64url is a byte representation using `-` and `_` in place of `+` and `/`; in JOSE Compact, `=` padding is omitted. The ASCII dot separates the three segments of JWS or the five segments of JWE. When parsing, check the exact part count, preserve empty parts, and perform cryptographic verification on the original data. Base64url only facilitates data transport; integrity, authenticity, and confidentiality come from appropriate cryptographic protection mechanisms.

### Standard References for Further Reading

- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64url alphabet, padding, and encoding rules.
- **RFC 7515 — JSON Web Signature (JWS):** JWS Compact Serialization, Base64url, and signing input.
- **RFC 7516 — JSON Web Encryption (JWE):** JWE Compact Serialization, five segments, and Additional Authenticated Data.
- **RFC 7519 — JSON Web Token (JWT):** JWTs represented via JWS/JWE and related requirements.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure JWT handling, verifying exact token types, and algorithm policy.
