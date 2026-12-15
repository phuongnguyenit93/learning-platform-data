# JSON and UTF-8 Encoding of the Header and Claims Set

## 1. Why Does JWT Use JSON and UTF-8?

**JWT (JSON Web Token)** is a format representing a set of information (*claims*) about a subject and token usage context. JSON provides an easy-to-exchange data structure: each claim has a name and value, while UTF-8 turns JSON text into a uniform byte sequence so systems can sign, encrypt, and transmit it.

In JWT, three layers must be distinguished:

1. **JSON** describes the structure and values of the header or claims set.
2. **UTF-8** converts JSON text into bytes.
3. **Base64url** represents bytes as a character string safe for transmission in a Compact token.

Base64url **does not replace JSON or UTF-8**, nor is it secret encryption. With JWS, the signature is computed over the Base64url-encoded parts according to JWS rules. With JWE, the JSON content is converted to UTF-8 bytes and then encrypted using a content encryption algorithm.

A general workflow:

~~~text
JSON object
    |
    v
Serialize to JSON text
    |
    v
Encode JSON text to UTF-8 bytes
    |
    +---- JWS: Base64url(header bytes and payload bytes)
    |          then sign signing input
    |
    +---- JWE: Base64url(protected header bytes)
               encrypt plaintext bytes and create authentication tag
~~~

This is the foundation for understanding why two JSONs with the same meaning but different representations can still produce JWTs with different signatures.

## 2. Header and JWT Claims Set Are Two Different JSON Objects

A JWS or JWE JWT typically has two important JSON objects, serving different responsibilities.

### Header

The header contains metadata describing how to process the token, for example:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-2026"
}
~~~

- **alg** indicates the JWS protection algorithm or JWE key management algorithm, depending on the token type.
- **typ** hints at the content type, typically `JWT`.
- **kid** helps select a candidate key from a key set already trusted by the recipient.

For JWE, the header usually also includes **enc** to specify the content encryption algorithm, such as `A256GCM`. The JWS/JWE Compact header is represented in the first part of the token string via Base64url.

The header is data placed in the token by the issuer. Before verifying the signature or authentication tag, header values must not be treated as trustworthy or allowed to dictate algorithm policy and key sources.

### JWT Claims Set

The payload of a typical JWT is a **JWT Claims Set**: a JSON object consisting of claims. Example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "aud": ["orders-api", "profile-api"],
  "name": "Trần Thị Ánh",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

Some claims have names registered in the JWT standard:

| Claim | Common data type per specification | Meaning |
| --- | --- | --- |
| **iss** | String | Token issuer |
| **sub** | String | Subject being described |
| **aud** | String or array of Strings | Target audience receiving the token |
| **exp** | Number (NumericDate) | Expiration time |
| **nbf** | Number (NumericDate) | Time when token becomes valid |
| **iat** | Number (NumericDate) | Issuance time |
| **jti** | String | Token identifier |

Claims such as `name`, `scope`, `tenant_id`, or `permissions` can be application-defined claims. The issuer and recipient must agree on their meaning, data type, and validation conditions.

`exp`, `nbf`, and `iat` use **NumericDate**, meaning seconds since the Unix epoch; do not assume milliseconds. `aud` can be a single string or an array of strings, so the processor must support the exact types allowed by the standard. Do not automatically convert a numeric string into a Number or vice versa when validating claims.

**The header is not the place for business claims**, and the payload is not the place to declare cryptographic policy. Separating the two parts helps systems read data accurately and apply the proper protection flow.

## 3. How Is JSON Represented?

JSON is a text format with well-defined syntax. A JSON object consists of **property name – value** pairs; property names are always strings enclosed in double quotes.

Valid JSON value types:

- **String:** `"customer-42"`
- **Number:** `1893456300`
- **Boolean:** `true` or `false`
- **Null:** `null`
- **Object:** `{ "region": "apac" }`
- **Array:** `["orders-api", "profile-api"]`

Example of a valid JWT Claims Set:

~~~json
{
  "sub": "customer-42",
  "active": true,
  "roles": ["reader", "auditor"],
  "profile": {
    "region": "apac"
  },
  "middle_name": null
}
~~~

JSON does not allow comments, trailing commas at the end of lists, unquoted property names, or values like `NaN` and `Infinity`. The following example is **not valid JSON**:

~~~text
{
  sub: 'customer-42', // missing double quotes and has a comment
  "active": true,
}
~~~

Important points when JSON data is used as a JWT:

- Claim names are strings and must be processed consistently; `sub`, `Sub`, and `SUB` are three distinct names.
- Claim values have data types. `exp: 1893456300` is a Number, whereas `exp: "1893456300"` is a String and is not equivalent.
- JSON permits whitespace and newlines at syntactically allowed positions. They do not change JSON meaning, but they can change the signed bytes.
- Avoid using Number for identifiers requiring exact precision if values may exceed the safe integer limit of the processing environment. Using String for large IDs is generally clearer and more compatible.

The JWT specification requires the JWT Claims Set to be a JSON object. A top-level JSON array cannot substitute for a Claims Set object under this rule.

## 4. UTF-8 Converts JSON Text to Bytes

Computers transmit and process data as bytes. Because JSON is text, both parties must agree on how to convert characters into bytes. JWT uses **UTF-8** for JSON headers and JWT Claims Sets.

UTF-8 encodes a Unicode code point into one to four bytes. Standard ASCII characters use one byte; many accented Vietnamese characters require multiple bytes.

For example, the character `ế` has Unicode code point **U+1EBF** and UTF-8 representation:

~~~text
Character:   ế
Code point:  U+1EBF
UTF-8 bytes: E1 BA BF
~~~

A JSON text can contain the character `ế` directly:

~~~json
{
  "name": "Tuấn ế"
}
~~~

When UTF-8 encoded, this character is converted to the corresponding bytes. A JSON processor may also represent the same character using a Unicode escape:

~~~json
{
  "name": "Tuấn \u1ebf"
}
~~~

Both representations can produce the same string value after JSON parsing, but **the original JSON bytes differ**: the first contains the UTF-8 bytes of the character `ế`, while the second contains the ASCII characters of the escape sequence `\u1ebf`.

This is a critical distinction in JWT: the signature protects the bytes exactly as they are fed into the signing input. Two semantically equivalent JSONs do not automatically share the same signature.

### Rules Regarding UTF-8 and Unicode

- Use UTF-8 to convert JSON text to bytes prior to Base64url encoding or encryption.
- Do not arbitrarily convert JSON data to UTF-16/UTF-32 before generating a token.
- Do not add a BOM byte to JSON generated for exchange; BOM is not a required component of JWT JSON.
- Reject invalid UTF-8 byte sequences rather than replacing malformed bytes with a replacement character and continuing verification.
- Characters outside the BMP, such as many emojis, can appear directly as four-byte UTF-8 or be represented by a surrogate escape pair in JSON. Both writings can yield the same Unicode value but different JSON bytes.
- Unicode can have multiple code point sequences that look nearly identical, such as precomposed characters versus base characters with combining marks. JWT does not automatically perform NFC/NFD normalization. If an application needs identifier normalization, it must define it clearly at the application data boundary and not transform token bytes prior to verification.

**Character length does not equal byte length.** A 10-character string can take more than 10 UTF-8 bytes. When checking token or payload size limits, calculate using actual bytes and set appropriate bounds.

## 5. JSON Escaping and Its Impact on Bytes

JSON uses double quotes to enclose strings. Characters with syntactic significance or control characters must be escaped.

| Character / group | Representation in JSON |
| --- | --- |
| Double quote `"` | `\"` |
| Backslash `\` | `\\` |
| Newline | `\n` |
| Tab | `\t` |
| Control characters | Can use `\u00XX` form |
| Unicode characters | Can be written directly in UTF-8 or using appropriate `\uXXXX` |

For example, the following two JSON strings can be parsed into the same value:

~~~json
{"message":"Dòng một\nDòng hai"}
~~~

~~~json
{"message":"Dòng một\u000aDòng hai"}
~~~

In the first JSON, the newline is represented by two escape characters `\` and `n`; in the second JSON, it is represented by a Unicode escape sequence. After parsing, the string value may be identical, but the input JSON bytes differ.

Other differences can also change bytes:

- Whitespace after `:` or `,`.
- Property order within the object.
- Direct Unicode characters versus Unicode escapes.
- Uppercase/lowercase hex digits in escapes.
- Representation of a numeric value, such as `1`, `1.0`, or `1e0`.

A JSON object in terms of data does not depend on property order. However, the JWS signing process does not sign an abstract object; it signs **the encoded byte sequence** per the JWS format. Therefore, changing how serialization is done can change the signature even if the parsed data has the same meaning.

## 6. From JSON/UTF-8 to Base64url in JWS

For a JWT protected with **JWS Compact**, the protected header and JWT Claims Set are converted into UTF-8 bytes and then Base64url-encoded individually.

~~~text
headerBytes  = UTF8(JSON(header))
payloadBytes = UTF8(JSON(claims))

headerPart  = BASE64URL(headerBytes)
payloadPart = BASE64URL(payloadBytes)

signingInput = ASCII(headerPart + "." + payloadPart)
signature    = SIGN(signingInput, signingKey, algorithm)

token = headerPart + "." + payloadPart + "." + BASE64URL(signature)
~~~

Example content before encoding:

~~~json
Header:
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

~~~json
Payload:
{
  "sub": "customer-42",
  "name": "Trần Thị Ánh",
  "exp": 1893456300
}
~~~

Token creation flow:

1. Construct valid header and claims JSON.
2. Serialize each object to JSON text.
3. Encode each JSON text into UTF-8 bytes.
4. Base64url-encode header and payload bytes, omitting `=` padding per Compact Serialization rules.
5. Join `headerPart.payloadPart` to form the **signing input**.
6. Generate the signature over the exact signing input using an allowed algorithm and key.
7. Base64url-encode the signature bytes and assemble the three-part string.

### Why Must the First Two Parts Be Preserved Verbatim?

When verifying a JWS, the recipient must use the exact received `headerPart` and `payloadPart` to reconstruct the signing input:

~~~text
signingInput = ASCII(receivedHeaderPart + "." + receivedPayloadPart)
~~~

Do not follow this flow before verifying:

1. Decode Base64url.
2. Parse JSON.
3. Reorder properties or change whitespace.
4. Re-serialize JSON into a new string.
5. Re-encode Base64url and then verify the signature.

That approach alters the input bytes. Although the new JSON may carry the same values, the original signature was generated over the old bytes and verification may fail. A proper verifier must check the signature over **the original Compact string**.

**Base64url differs from standard Base64:** `+` is replaced with `-`, `/` is replaced with `_`, and `=` padding is omitted in Compact Serialization. Base64url is a byte representation, not a confidentiality protection layer.

## 7. JSON/UTF-8 in a JWE JWT

With **JWE Compact**, the protected header is still JSON UTF-8 encoded and then Base64url-encoded to form the first part. The JWT Claims Set content is serialized to JSON text and converted into UTF-8 bytes before being passed into the content encryption algorithm.

~~~text
headerBytes = UTF8(JSON(protectedHeader))
headerPart  = BASE64URL(headerBytes)

plaintextBytes = UTF8(JSON(jwtClaimsSet))

(ciphertext, tag) = AUTHENTICATED_ENCRYPT(
    CEK,
    IV,
    plaintextBytes,
    AAD = ASCII(headerPart)
)

token = headerPart
      + "." + BASE64URL(encryptedKey)
      + "." + BASE64URL(IV)
      + "." + BASE64URL(ciphertext)
      + "." + BASE64URL(tag)
~~~

In JWE, the ciphertext part is the encrypted result of `plaintextBytes`. **You cannot take the ciphertext, Base64url-decode it, and read JSON directly**; you must recover the CEK and complete the cryptographic authentication check first. Only after decryption succeeds should you UTF-8 decode the plaintext bytes and parse the JSON claims.

Flow for reading a JWE payload:

1. Check the token's structure and algorithm policy.
2. Recover the CEK using the configured key management mechanism.
3. Authenticate and decrypt the JWE using the exact IV, ciphertext, tag, and AAD.
4. If authentication fails, reject and do not use the plaintext.
5. If successful, verify the plaintext bytes are valid UTF-8.
6. Parse the JSON into a JWT Claims Set and then check claims and permissions per policy.

The JWE Protected Header remains readable after Base64url decoding. Therefore, do not put secrets into the header. Claim data needing confidentiality belongs in the encrypted plaintext.

## 8. JSON Differences That Can Alter the Signature

The table below shows JSONs that can represent the same data but do not necessarily share the same bytes:

| Case | JSON A | JSON B | Can bytes differ? |
| --- | --- | --- | --- |
| Whitespace | `{"sub":"u1"}` | `{ "sub" : "u1" }` | Yes |
| Property order | `{"sub":"u1","role":"reader"}` | `{"role":"reader","sub":"u1"}` | Yes |
| Unicode escape | `{"name":"ế"}` | `{"name":"\u1ebf"}` | Yes |
| Number formatting | `{"score":1}` | `{"score":1.0}` | Yes |
| Control character escape | `{"v":"\n"}` | `{"v":"\u000a"}` | Yes |

Therefore, two systems must not assume that serializing a JSON object will always produce the exact same byte sequence across all libraries or platforms.

Standard JWT/JWS does not require **JSON Canonicalization Scheme (JCS)** prior to signing. If a specific protocol requires canonicalization, both the issuer and the verifier must follow the exact same agreed-upon rule. Do not arbitrarily canonicalize a received token before verifying JWS.

### Duplicate Property Names

JSON can be handled differently by various parsers when an object contains two properties with the same name. Example:

~~~json
{
  "sub": "customer-42",
  "sub": "administrator"
}
~~~

This easily causes inconsistent interpretations across systems. JWT specifies how to handle duplicate claim names, but a secure application should **reject JSON with duplicate claim names** to prevent discrepancies among parsers, logs, verifiers, and authorization logic. Parameter names in the JOSE header must also follow the uniqueness rules of the corresponding specification.

## 9. Common Mistakes When Handling JSON and UTF-8

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Encoding as UTF-16 instead of UTF-8 | Bytes do not match the format required by JWT, causing incompatible tokens | Encode JSON using UTF-8 |
| Parsing then re-serializing before JWS verification | Alters signing input bytes, causing signature mismatch | Verify against the original two Compact parts |
| Treating Base64url as secret encryption | Exposes claims in JWS payloads | Do not put secrets in JWS payloads; use JWE when confidentiality is required |
| Replacing invalid UTF-8 bytes with a replacement character | Parsed content differs from original data | Reject invalid UTF-8 data |
| Using wrong claim data types | Checks on `exp`, `aud`, or permissions become inaccurate | Validate types and values per the specification |
| Trusting claims prior to verification | Attackers can alter the payload to influence logic | Only use claims after completing verification and policy checks |
| Not bounding JSON size or depth | Can exhaust CPU/memory during parsing | Enforce size, depth, and element-count limits |
| Normalizing Unicode or modifying token content before verification | Alters signed bytes or introduces identifier discrepancies | Keep token intact during verification; define normalization at the application layer |
| Inconsistently allowing duplicate claim names | Components may interpret the same token differently | Reject duplicate names or enforce a uniform parser policy |

## 10. End-to-End Processing Flow Example

A service issues a token for a customer named **Trần Thị Ánh**. The service constructs the claims:

~~~json
{
  "iss": "https://identity.example",
  "sub": "customer-42",
  "name": "Trần Thị Ánh",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

Issuance and receipt flow:

~~~mermaid
flowchart TD
    A["Construct Claims Set JSON"] --> B["Serialize to JSON text"]
    B --> C["Encode UTF-8 bytes"]
    C --> D["Base64url payload (JWS) or encrypt plaintext (JWE)"]
    H["Construct Header JSON"] --> I["Serialize JSON"]
    I --> J["Encode UTF-8 bytes"]
    J --> K["Base64url protected header"]
    K --> L["Build signing input / AAD"]
    D --> M["Create JWS signature or JWE authentication tag"]
    L --> M
    M --> N["Assemble Compact JWT"]
    N --> O["Recipient checks structure and performs cryptographic verification"]
    O --> P["Parse JSON/UTF-8 and validate claims"]
    P --> Q["Apply access policy"]
~~~

The recipient must follow the processing order appropriate for the token type:

- For **JWS**, verify the signature over the original header and payload strings before trusting claims. Then parse the payload JSON and check `iss`, `aud`, `exp`, `nbf`, and permissions.
- For **JWE**, authenticate and decrypt successfully first; then confirm the plaintext is valid UTF-8, parse claims, and check policy. If the payload is a nested JWT, continue verifying the inner JWT layer according to protocol rules.

In both cases, the parsed JSON data remains input that must be validated: claim presence, data types, string lengths, value ranges, and permissions must conform to application policy.

## 11. Checklist for Building and Processing JWTs

- Header and JWT Claims Set are represented as valid JSON objects.
- JSON text is properly encoded into UTF-8 bytes.
- No BOM is added and no bytes are altered prior to verification.
- Base64url follows Compact Serialization rules; do not confuse with standard Base64.
- Preserve original token parts for JWS verification.
- For JWE, only parse plaintext after successful authentication and decryption.
- Validate claim data types, especially NumericDate, `aud`, and application claims.
- Reject malformed JSON, invalid UTF-8, out-of-bounds data, and unacceptable duplicate property names.
- Do not trust claims, headers, or metadata merely because Base64url decoding succeeded.
- Do not place secrets in JWS payloads or JOSE headers; choose JWE when content encryption is required.
- Define Unicode handling/identifier normalization at the application layer; do not transform the token prior to verification.

**Key takeaway:** JSON defines the structure of headers and claims; UTF-8 converts JSON text into bytes; Base64url creates Compact segments easy to transmit. JWS verifies over the bytes represented in the signing input, while JWE encrypts plaintext bytes and authenticates associated data. Therefore, the token must remain unaltered during verification, and claims should only be used after completing cryptographic, data-type, and policy checks.

### Standard References for Further Reading

- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set structure, registered claims, and UTF-8 requirements.
- **RFC 7515 — JSON Web Signature (JWS):** representation of protected header, payload, and signing input.
- **RFC 7516 — JSON Web Encryption (JWE):** protected header, AAD, and encryption/decryption procedures.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** JSON syntax, Unicode, and UTF-8.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure JWT handling, context-aware verification, and avoiding inconsistent interpretations.
