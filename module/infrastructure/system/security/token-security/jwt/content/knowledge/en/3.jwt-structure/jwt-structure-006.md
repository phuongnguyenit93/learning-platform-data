# Signed Data and the Significance of the Original Byte Sequence

## 1. Which Data Does a JWS Signature Protect?

In a **JWS Compact** JWT, the signature is computed over a byte sequence called the **JWS Signing Input**. This is crucial for understanding why two JSONs with the same meaning can still produce different signatures.

A JWS Compact has three parts:

In the diagrams below, line breaks are only for readability; an actual Compact token is transmitted as a single contiguous string.

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The Signing Input is defined as:

~~~text
signingInput = ASCII(
    BASE64URL(UTF8(protectedHeaderJSON))
    + "."
    + BASE64URL(payloadBytes)
)
~~~

For a typical JWT, the payload is a JWT Claims Set represented as UTF-8 JSON. The formula above shows that JWS signs **the Base64url string of the protected header, the separating dot, and the Base64url string of the payload**.

JWS does not sign an abstract JSON object after a parser has read it. JWS also does not take the entire Compact string including the signature segment as the signature input. The signature segment is generated from the Signing Input and appended to the end of the token after signing completes.

**Practical significance:** changing even a single byte that alters the header segment or payload segment changes the Signing Input. The old signature will no longer verify against the new Signing Input, unless the underlying cryptographic algorithm is successfully forged.

## 2. From JSON to Signing Input: Data Layers

The JWT/JWS issuance process can be visualized across the following layers:

~~~mermaid
flowchart TD
    A["Header JSON and Claims JSON"] --> B["Serialize to JSON text"]
    B --> C["Encode to UTF-8 bytes"]
    C --> D["Unpadded Base64url"]
    D --> E["headerSegment . payloadSegment"]
    E --> F["ASCII bytes = JWS Signing Input"]
    F --> G["Sign/MAC with algorithm and key"]
    G --> H["Signature bytes"]
    H --> I["Base64url(signature)"]
    I --> J["Assemble 3-part JWS Compact"]
~~~

Each layer has a distinct role:

| Layer | Data | Role |
| --- | --- | --- |
| JSON text | Text representing header or claims | Describes structure and values |
| UTF-8 bytes | Bytes of JSON text | Represents text as binary data |
| Base64url segment | Characters representing bytes | Places data into the Compact string |
| Signing Input | ASCII of the two segments and the dot between them | Exact input to the signing/MAC algorithm |
| Signature | Output bytes of the algorithm | Cryptographic proof placed into the third segment |

Do not confuse **the initial JSON bytes** with **the Signing Input bytes**. UTF-8 JSON is Base64url-encoded first; the JWS algorithm receives the ASCII bytes of the encoded segment strings and the separating dot.

## 3. Example: Semantically Identical JSON with Different Byte Sequences

Consider two ways of serializing the same object:

~~~json
{"sub":"customer-42","role":"reader"}
~~~

~~~json
{ "sub": "customer-42", "role": "reader" }
~~~

After parsing, both can yield the same object with two properties, `sub` and `role`. However, the second JSON text has extra spaces, so its UTF-8 byte sequence differs from the first.

Similarly, changing property order:

~~~json
{"sub":"customer-42","role":"reader"}
~~~

~~~json
{"role":"reader","sub":"customer-42"}
~~~

The data meaning may be identical, but the byte sequences differ. Consequently:

1. The JSON texts differ.
2. The UTF-8 bytes differ.
3. The Base64url payload segments differ.
4. The JWS Signing Inputs differ.
5. A signature generated for the old input cannot verify on the new input.

### Small Changes That Still Alter Bytes

| Change | Example | Why does the signature change? |
| --- | --- | --- |
| Whitespace | `{"sub":"u1"}` and `{ "sub":"u1" }` | Different JSON bytes |
| Property order | `{"a":1,"b":2}` and `{"b":2,"a":1}` | Different byte ordering |
| Unicode escape | `{"name":"ế"}` and `{"name":"\u1ebf"}` | Direct character and escape sequence have different bytes |
| Unicode normalization | Precomposed character and base character + combining mark | Code point sequence may differ |
| Number formatting | `1`, `1.0`, `1e0` | Different numeric text |
| Character escape | `\n` and `\u000a` | Different JSON representation |
| Changing value | `reader` to `admin` | Different payload content |

JWS does not automatically strip whitespace, sort keys, normalize Unicode, or normalize number formatting before verification. If an application wants to generate JSON under a consistent rule, that rule must be applied **prior to signing** and agreed upon by the data-producing parties. Upon receiving a token, the verifier still uses the original segments verbatim.

## 4. What Is the Original Byte Sequence and Why Must It Be Preserved?

In the context of JWS Compact, the **original byte sequence** is the byte sequence formed by the first two Compact segments and the separating dot in exact order:

~~~text
receivedHeaderSegment
+
ASCII(".")
+
receivedPayloadSegment
~~~

Specifically, the Signing Input is:

~~~text
ASCII(receivedHeaderSegment + "." + receivedPayloadSegment)
~~~

Example received token:

~~~text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
.
eyJzdWIiOiJjdXN0b21lci00MiJ9
.
<signature-segment>
~~~

Although the recipient can decode the first two segments to read the JSON, when verifying it must use the exact two segments **as received**, without regenerating segments from a parsed JSON object.

### Incorrect Processing

~~~text
received token
    |
    v
Base64url decode
    |
    v
Parse JSON objects
    |
    v
Re-serialize JSON (may alter whitespace/order/escape)
    |
    v
New Base64url encode
    |
    v
Verify old signature on new Signing Input  <-- incorrect
~~~

### Correct Processing

~~~text
received token
    |
    v
Split into exact three segments, preserving original strings
    |
    v
Build Signing Input from headerSegment + "." + payloadSegment
    |
    v
Verify signature with allowed key and algorithm
    |
    v
If valid, parse payload to validate claims
~~~

Reading JSON before verification can be useful to obtain metadata for key selection or structural checks, but any values read must still be considered **untrusted** until verification completes. Parsing beforehand must never modify the original strings used for verification.

## 5. The Separating Dot Is Also a Signed Byte

A common mistake is thinking the algorithm only signs the two segments concatenated directly. In reality, the ASCII dot **.** in the middle is part of the Signing Input.

~~~text
Signing Input = headerSegment + "." + payloadSegment
                                      ^
                                      |
                             byte 0x2E (ASCII ".")
~~~

If the dot is omitted, replaced with another character, or an extra delimiter is added, the byte sequence changes and the signature is no longer valid.

It is also important to distinguish:

- The dot between header and payload **is included in the Signing Input**.
- The dot between payload and signature **is not included in the Signing Input**.
- The signature segment is not fed back into the Signing Input to verify itself.

## 6. Signature Is Output Bytes, Not JSON Data

After constructing the Signing Input, the declared and permitted algorithm generates signature or MAC bytes. These bytes are then Base64url-encoded into the third segment.

~~~text
signingInput = ASCII(headerSegment + "." + payloadSegment)

signatureBytes = SIGN_OR_MAC(
    algorithm,
    signingKey,
    signingInput
)

signatureSegment = BASE64URL(signatureBytes)

jwsCompact =
    headerSegment + "." +
    payloadSegment + "." +
    signatureSegment
~~~

Some examples of signing mechanisms:

| Algorithm | Mechanism | Signing/MAC creation key | Verification key |
| --- | --- | --- | --- |
| **HS256** | HMAC with SHA-256 | Shared secret key | Same secret key |
| **RS256** | RSA PKCS#1 v1.5 with SHA-256 | Private key | Corresponding public key |
| **PS256** | RSA-PSS with SHA-256 | Private key | Corresponding public key |
| **ES256** | ECDSA P-256 with SHA-256 | Private key | Corresponding public key |
| **EdDSA** | Edwards-curve signature | Private key | Corresponding public key |

Do not confuse HMAC with asymmetric digital signatures. With HS256, the verifier must hold the same secret key, so any party able to verify can also generate a new MAC. With RS256, ES256, or EdDSA, the verifier may hold only the public key, while signing capability belongs to the party holding the private key.

Successful verification indicates that the signature/MAC matches the key used. Binding that key to a trusted issuer is a separate configuration and validation step; a signature does not automatically prove every assertion in the claims is true.

## 7. Why Should a Received Token Not Be Canonicalized Before Verification?

**Canonicalization** is the process of transforming multiple potentially equivalent representations into a single canonical form. Some protocols or data formats may require canonicalization, but standard JWS Compact does not require the recipient to canonicalize JSON before verifying.

For example, a token recipient might:

- Sort properties alphabetically.
- Strip whitespace.
- Convert Unicode characters to escapes.
- Apply Unicode NFC normalization.
- Convert number formatting `1.0` to `1`.

Doing these before verification produces new segments that differ from the signed segments. A valid signature on the original token will not match the new Signing Input.

**JSON Canonicalization Scheme (JCS, RFC 8785)** can be used by an application protocol when parties mutually agree to sign canonical data per JCS. That does not make JCS a default step for JWT/JWS. For a received JWS Compact, verify over the original string per the JWS specification.

If an application needs identifier normalization, such as Unicode usernames, define the normalization policy at input time or data creation before issuing the token. Once a token is generated, do not modify the signed bytes.

## 8. JSON Is Byte-Verified, Yet Still Needs Semantic Validation

A valid signature proves that the Signing Input bytes match the signature generated by the corresponding key. It does not guarantee the parsed data is semantically valid for every application.

After verification succeeds, the application still needs to:

- Parse JSON using a specification-compliant parser.
- Validate the data type of each claim.
- Reject or consistently handle duplicate property names.
- Check required claims, value ranges, and data lengths.
- Validate `iss`, `aud`, `exp`, `nbf`, and protocol conditions.
- Apply permission policies for the specific action.

For example, a token with a valid signature can still contain an `aud` not intended for the receiving API or an expired `exp`. A valid signature does not turn those claims into acceptable conditions.

### Duplicate Property Names

The following JSON has two properties with the same name:

~~~json
{
  "sub": "customer-42",
  "sub": "administrator"
}
~~~

Different parsers may handle duplicate names differently if the application lacks a clear policy. Some parsers keep the first value, some keep the last value, or they may raise an error. This introduces risk when the verifier component, logging component, and authorization component interpret the same payload differently.

Use a parser with deterministic behavior and reject duplicate claim names according to application policy. A valid signature does not eliminate inconsistent JSON interpretation risks.

## 9. JWE Also Relies on Original Bytes, But Its Role Differs from JWS

This lesson focuses on signed data in JWS. For JWE Compact, the protected header is also Base64url-encoded and used as **Additional Authenticated Data (AAD)**:

~~~text
AAD = ASCII(protectedHeaderSegment)
~~~

The recipient must use the exact original header segment when verifying the authentication tag. Do not parse the header JSON and re-serialize it to generate a new AAD.

However, JWE does not use a three-part Signing Input like JWS. JWE uses CEK, IV, ciphertext, tag, and AAD under an authenticated encryption algorithm. When receiving a JWE, verify the tag and decrypt successfully before using the plaintext.

| Characteristic | JWS Compact | JWE Compact |
| --- | --- | --- |
| Cryptographic data bound to header | Header segment is in Signing Input | Header segment is used as AAD |
| Content data | Payload segment is Base64url-encoded | Plaintext is encrypted into ciphertext |
| Proof | Signature or MAC | Authentication Tag |
| Parts to keep verbatim | Header segment, dot, payload segment | Protected Header segment for AAD and algorithm-related bytes/segments |
| Primary goal | Integrity and key-based authenticity | Confidentiality and integrity of encrypted data |

## 10. Example: Changing Whitespace Breaks Signature Verification

Suppose a service issues a token from the following JSON payload:

~~~json
{"sub":"customer-42","scope":"orders:read"}
~~~

The issuer serializes the JSON to UTF-8, Base64url-encodes it into a payload segment, and signs the Signing Input. The token is sent to the API.

A middleware receives the token, decodes the payload, parses JSON, and re-serializes it as:

~~~json
{
  "sub": "customer-42",
  "scope": "orders:read"
}
~~~

The parsed data has the same meaning, but the new JSON text and payload segment differ from the original data. If the middleware uses the new segment to verify the old signature, verification fails. If the middleware generates a new token, it must have signing authorization and a valid key; merely re-encoding the payload cannot preserve the old signature.

The correct design is to keep the original token verbatim throughout the verification step. After the signature is valid, the system can parse the payload into an object to validate claims and handle business logic. If issuing a new token with a different serialization is required, the issuer must generate a new signature using an authorized key.

## 11. Practical Flow for Creating and Verifying JWS

### When Issuing a Token

1. Determine required claims, data types, issuer, audience, and lifetime.
2. Construct header and claims JSON using a deterministic serialization by the issuer.
3. Encode JSON text into UTF-8 bytes.
4. Base64url-encode header and payload, without padding per JOSE Compact.
5. Join exact `headerSegment.payloadSegment`.
6. Convert that string into ASCII bytes as the Signing Input.
7. Sign/MAC using an allowed algorithm and appropriate key.
8. Base64url-encode signature bytes and assemble the three-part token.

### When Receiving a Token

1. Bound size and validate the three-segment structure.
2. Keep `headerSegment` and `payloadSegment` verbatim.
3. Read the header in untrusted mode to check the algorithm and select a key from a trusted source.
4. Build the Signing Input from the two original segments and the ASCII dot.
5. Verify the signature with the configured algorithm and key.
6. If verification fails, reject the token and do not use claims.
7. If verification succeeds, parse payload JSON and validate claims, expiration, issuer, and audience.
8. Finally, apply authorization for the specific action and resource.

~~~mermaid
sequenceDiagram
    participant Issuer as Issuer
    participant API as Recipient
    Issuer->>Issuer: Serialize JSON to UTF-8 bytes
    Issuer->>Issuer: Base64url(header) and Base64url(payload)
    Issuer->>Issuer: Join Signing Input with dot
    Issuer->>Issuer: Sign/MAC Signing Input
    Issuer-->>API: Send JWS Compact
    API->>API: Preserve original 2 segments
    API->>API: Reconstruct Signing Input from original segments
    API->>API: Verify signature with trusted key
    API->>API: Parse JSON and validate claims
    API->>API: Apply authorization policy
~~~

## 12. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Thinking JWS signs the parsed JSON object | Different serialization produces data not matching signing input | Sign and verify on Signing Input per JWS |
| Omitting the dot between header and payload | Signing Input is no longer accurate | Preserve the exact ASCII dot |
| Including the signature segment in Signing Input | Verifying over wrong data | Use only header segment, dot, and payload segment |
| Parsing then re-serializing before verify | Alters bytes and causes signature mismatch | Preserve original segments verbatim |
| Canonicalizing JSON on the recipient's own terms | Changes serialization not agreed upon by both parties | Only canonicalize if explicitly required by protocol; still follow JWS |
| Checking only signature while ignoring claims | Token may have wrong issuer, audience, or be expired | Validate claims after verifying |
| Using the same parser without handling duplicate names | Components may interpret payload differently | Reject duplicate names or define clear parser behavior |
| Confusing JSON bytes with Signing Input | Computes signature over wrong bytes | Distinguish UTF-8 JSON bytes, Base64url segments, and ASCII Signing Input |

## 13. Knowledge Self-Check

1. Which components make up the JWS Signing Input and in what exact order?
2. Why does JWS not sign a parsed JSON object directly?
3. What role does the dot between the protected header and payload play in the Signing Input?
4. Is the signature segment included in the Signing Input? Why or why not?
5. Can two JSONs with the same data but different whitespace produce different JWS signatures?
6. Why must you not re-serialize the payload before verifying?
7. Is JCS a default step when verifying JWT/JWS?
8. Does a valid signature prove `aud` targets the right API?
9. Why can duplicate claim names pose a risk even when the signature is valid?
10. How does JWE use the protected header segment in AAD?

**Key takeaway:** JWS verifies over the **Signing Input byte sequence** formed from the original header segment, ASCII dot, and payload segment. Semantically equivalent JSONs can have different bytes due to whitespace, property order, escaping, Unicode, or number formatting; thus, signatures can differ. The recipient must preserve original segments verbatim during verification, and only then parse JSON and validate claims, issuer, audience, time, and access permissions.

### Standard References for Further Reading

- **RFC 7515 — JSON Web Signature (JWS):** definition of Signing Input, Compact Serialization, and verification procedures.
- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set, registered claims, and how JWT uses JWS/JWE.
- **RFC 8259 — JSON Data Interchange Format:** JSON syntax, Unicode, UTF-8, and text representation.
- **RFC 8785 — JSON Canonicalization Scheme (JCS):** JSON canonicalization rules when specifically required by a protocol.
- **RFC 8725 — JSON Web Token Best Current Practices:** recommendations for JWT verification and avoiding inconsistent interpretations.
