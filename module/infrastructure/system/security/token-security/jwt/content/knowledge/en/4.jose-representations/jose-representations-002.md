# JWS Compact Serialization and Scope of Use with JWT

## 1. What Problem Does JWS Compact Serialization Solve?

Within the scope of **Security - JSON Web Token (JWT)** (service code `SECURITY_TOKEN_SECURITY_JWT`), **JWS Compact Serialization** is a way of representing a message protected by a digital signature or Message Authentication Code (MAC) as **a single compact text string**. This structure is standardized in [RFC 7515](https://www.rfc-editor.org/rfc/rfc7515), part of the JOSE (*JSON Object Signing and Encryption*) family of standards.

For JWTs per [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), JWS Compact is a very common way to package a **JWT Claims Set** into a verifiable token. It is the appropriate choice when the recipient needs to verify that the claims content has not been tampered with and that the signature/MAC operation was performed with a valid key.

Three concepts should be distinguished right from the start:

- **JWS** is a format that protects a payload using a digital signature or MAC. The payload of a JWS **does not have to be** JSON.
- **JWS Compact Serialization** is **one serialization form** of JWS, represented as three segments joined by dots.
- **JWT using JWS** is a specific case: the payload must be an appropriate JWT Claims Set, protected and represented using JWS Compact.

Therefore, **a JWS Compact string is not necessarily a JWT**, and **a JWT does not always have three segments**: a JWT encrypted with JWE Compact has five segments.

## 2. Exact Structure of the Three Segments

Basic shape:

```text
BASE64URL(UTF8(JWS Protected Header))
    .
BASE64URL(Payload)
    .
BASE64URL(Signature-or-MAC)
```

During actual transmission, the three segments appear on **a single line**:

```text
<protected-header>.<payload>.<signature>
```

| Segment | Content | Who Can Read It? | Is It Integrity-Protected? |
| --- | --- | --- | --- |
| **1. Protected Header** | JSON describing the algorithm and processing metadata, UTF-8 encoded then base64url encoded | Anyone holding the string can base64url-decode and read it | **Yes**, because it is included in the signing input |
| **2. Payload** | Content bytes; for JWT, a JSON Claims Set UTF-8 encoded then base64url encoded | Anyone holding the string can base64url-decode and read it | **Yes**, because it is included in the signing input |
| **3. Signature / MAC** | Output of the digital signature or MAC over the signing input, base64url encoded | The encoded string can be read; contains no plaintext secret key | Used to **verify** the preceding two segments |

**The dot (`.`) is the delimiter character**. A standard JWS Compact string consists of exactly **three segments**, with two dots. Standard base64url uses letters, digits, `-`, and `_`, does not use `+` and `/` as in standard base64, and **omits `=` padding**.

**Shape** example (placeholders, not a valid token):

```text
HEADER_BASE64URL.PAYLOAD_BASE64URL.SIGNATURE_BASE64URL
```

Counting three segments only performs a **preliminary structural check**. Proper decoding, cryptographic verification, and claims validation are required before accepting a token.

### Why is it called a "protected header"?

JWS supports protected header parameters and, in JSON Serialization, can also support **unprotected** header parameters. However, **JWS Compact only has a protected header**: the entire JOSE Header object in this form is placed in the first segment and included in the data covered by the signature/MAC. There is no place for an unprotected header in Compact serialization.

Do not confuse a header being **signed** with the header being **trusted immediately upon reading**. Before verification, the recipient may read `alg` and `kid` to route the verification process, but it must enforce configured algorithm and key policies rather than trusting arbitrary claims declared by the token itself.

## 3. Header of a JWS Compact Used as a JWT

An illustrative protected header:

```json
{
  "alg": "PS256",
  "typ": "JWT",
  "kid": "signing-key-2026-01"
}
```

| Field | Role | Key Considerations |
| --- | --- | --- |
| `alg` | Signing/MAC algorithm, e.g., `PS256`, `ES256`, `HS256` | Required in JWS; recipient must restrict to an allowlist |
| `typ` | Object-type hint for the application, commonly `JWT` | Not proof of token validity; may be omitted depending on configuration/protocol |
| `kid` | Hint for selecting a key from a trusted key set | Does not itself establish issuer identity or key trustworthiness |
| `cty` | Inner content type, commonly useful for nested JWTs | Not a default required field for ordinary JWTs |
| `crit` | Lists extension header parameters that must be understood and processed | If a critical parameter is unsupported, the JWS must be rejected |

Algorithm names are standardized by [JWA – RFC 7518](https://www.rfc-editor.org/rfc/rfc7518) and related standards/registries. The chosen algorithm must be compatible with the key type; for example, `PS256` uses an RSA key pair, whereas `HS256` uses a symmetric secret key for HMAC.

**JWK** ([RFC 7517](https://www.rfc-editor.org/rfc/rfc7517)) is a JSON representation for keys. In practice, an issuer may publish **public** keys for asymmetric signature verification as a **JWKS** set. The recipient uses `kid` to locate the appropriate key **within a trusted JWKS source**, rather than fetching or trusting arbitrary keys merely because the header hints at them.

Do not place confidential information in the protected header: it is only base64url-encoded, **not encrypted**.

## 4. A JWT's Payload Is a Claims Set

In general JWS, the payload can be any byte sequence. However, when JWS Compact is used to represent a **JWT**, the payload is JSON containing assertions (*claims*), for example:

```json
{
  "iss": "https://issuer.example",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1794800000,
  "nbf": 1794800000,
  "exp": 1794803600,
  "scope": "orders:read"
}
```

Meaning of the illustrative fields:

- `iss`: issuing party (*issuer*).
- `sub`: subject (*subject*).
- `aud`: intended recipient (*audience*).
- `iat`: issuance timestamp (*issued at*).
- `nbf`: token must not be accepted before this time (*not before*).
- `exp`: expiration timestamp (*expiration time*).
- `scope`: a protocol/application-dependent claim, not part of JWT's mandatory registered claims.

NumericDate values such as `iat`, `nbf`, and `exp` typically express seconds since the Unix epoch (fractional seconds are permitted by the specification). A Claims Set can contain additional public or private application claims. Not every claim in the example is mandatory for every JWT: exact requirements depend on token type and protocol.

Important: **a base64url-encoded payload remains readable**. JWS does not provide confidentiality. If claims contain information that must not be exposed to whoever holds the token string, adjust the data or use an appropriate encryption mechanism, such as JWT in JWE form.

## 5. What Data Is Actually Signed/MACed?

Assume:

- `H` is the **UTF-8 byte sequence** of the protected header object after JSON serialization.
- `P` is the **payload byte sequence**; for JWT, the UTF-8 bytes of the JSON Claims Set.
- `BASE64URL(X)` is base64url encoding without padding.

For a standard JWS Compact token, the first two segments are computed as:

```text
encodedHeader  = BASE64URL(H)
encodedPayload = BASE64URL(P)

signingInput = ASCII(encodedHeader + "." + encodedPayload)

signatureBytes = SIGN_OR_MAC(alg, signingKey, signingInput)
encodedSignature = BASE64URL(signatureBytes)

jwsCompact = encodedHeader + "." + encodedPayload + "." + encodedSignature
```

Diagram:

```mermaid
flowchart TD
    H["JOSE Protected Header (JSON)"] --> EH["UTF-8 → base64url"]
    P["Payload (JWT Claims Set JSON)"] --> EP["UTF-8 → base64url"]
    EH --> INPUT["ASCII(headerB64 + '.' + payloadB64)"]
    EP --> INPUT
    INPUT --> SIGN["Sign or MAC<br/>with selected algorithm and key"]
    SIGN --> ES["base64url(signature/MAC)"]
    EH --> OUT["JWS Compact:<br/>headerB64.payloadB64.signatureB64"]
    EP --> OUT
    ES --> OUT
```

**The dot between the first two segments is part of the signing input**. The signature/MAC is computed over **the exact bytes of the two encoded segments**, not over a parsed and re-serialized JSON representation.

For example, two JSON objects with identical properties but different field ordering or whitespace can yield different bytes. When creating a signature, the issuer signs the exact bytes chosen for serialization; the verifier must use the **original two segments** verbatim from the string to construct the signing input.

### How Do HMAC and Digital Signatures Differ?

| Mechanism | Example `alg` | Creation Key | Verification Key | Implication |
| --- | --- | --- | --- | --- |
| Symmetric MAC | `HS256` | Shared secret key | Same shared secret key | Detects tampering and authenticates a key holder, but any party sharing the key can generate a MAC |
| Asymmetric digital signature | `PS256`, `ES256` | Private key | Corresponding public key | Verifier does not need to hold the private signing key |

Algorithm selection is not merely a matter of length or performance. It determines the **key distribution and trust model** across systems.

## 6. Step-by-Step Example: Creating and Reading a JWS Compact Token

Suppose an issuer prepares the header:

```json
{"alg":"HS256","typ":"JWT"}
```

After converting the JSON string to UTF-8 bytes and base64url-encoding it, the header segment is:

```text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
```

Illustrative JSON payload:

```json
{"sub":"account-42","aud":"orders-api","exp":1893456000}
```

Token creation steps:

1. Encode the **exact bytes** of the payload into `payloadB64`.
2. Concatenate `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payloadB64` as the signing input.
3. Compute HMAC-SHA-256 using the secret key provisioned for the issuer/verifier.
4. Encode the HMAC output into `signatureB64`.
5. Join the three segments into one Compact string.

```text
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.<payloadB64>.<signatureB64>
```

The final string **is only a symbolic template**, not a usable signed token: `<payloadB64>` and `<signatureB64>` must be replaced with the actual computed outputs. A valid signature cannot be computed merely by knowing the header and payload; the creator must possess the appropriate signing/MAC key.

An observer can decode the first two segments to read the JSON. If someone modifies `"sub":"account-42"` to `"sub":"admin"` and re-encodes the payload, signature/MAC verification must **fail**, unless the modifier can produce a valid signature/MAC with a trusted key.

## 7. JWS Compact Verification Flow from the JWT Recipient's Perspective

To use JWTs safely, the recipient must distinguish **JWS structural processing**, **cryptographic verification**, and **claims validation**. An overview flow:

```mermaid
flowchart TD
    A["Receive token string"] --> B{"Valid JWS Compact<br/>structure?"}
    B -->|No| R["Reject"]
    B -->|Yes| C["Decode and inspect<br/>protected header"]
    C --> D{"alg allowed?<br/>crit understood?"}
    D -->|No| R
    D -->|Yes| E["Select suitable key from<br/>configured trusted source"]
    E --> F{"Verify signature/MAC<br/>over original 2 segments?"}
    F -->|Invalid| R
    F -->|Valid| G["Parse Claims Set<br/>per expected JWT type"]
    G --> I{"iss, aud, exp, nbf,<br/>application rules valid?"}
    I -->|No| R
    I -->|Yes| OK["Accept claims<br/>per configured permissions"]
```

Illustrative pseudocode (independent of any specific library or language):

```text
function validateSignedJWT(token, expectedIssuer, expectedAudience, policy):
    segments = split(token, ".")
    require count(segments) == 3

    header = parseStrictJSON(base64urlDecode(segments[0]))
    require header.alg in policy.allowedAlgorithms
    require allCriticalHeadersAreUnderstood(header)
    require headerCompatibleWithExpectedJWTType(header, policy)

    key = findTrustedVerificationKey(
        expectedIssuer,
        header.kid,
        header.alg,
        policy.trustedKeySources
    )
    require key exists and isCompatibleWith(header.alg)

    signingInput = ASCII(segments[0] + "." + segments[1])
    signature = base64urlDecode(segments[2])
    require verifyOrCheckMAC(header.alg, key, signingInput, signature)

    claims = parseStrictJSON(base64urlDecode(segments[1]))
    require claims.iss == expectedIssuer
    require expectedAudience matches claims.aud
    require now < claims.exp                      // when exp is required
    require now >= claims.nbf                     // if nbf is present
    require otherTypeAndBusinessRulesHold(claims, policy)

    return acceptedClaims(claims)
```

The algorithm intentionally takes `expectedIssuer`, `expectedAudience`, algorithm policy, and key sources **from trusted context**. It does not allow an unverified header or payload to dictate accepted keys and policies. In systems supporting multiple issuers, unverified data may be used as a *candidate lookup hint*, but the **key used and verification result must be bound to an authorized issuer** before acceptance.

The time comparisons in the pseudocode illustrate the principle: current time must be **before `exp`** and **not before `nbf`**. A system may configure a small, bounded clock skew allowance. `iat`, `jti`, token type, permissions, and maximum lifetime must be checked according to the relevant policy; they are not automatically guaranteed by the signature.

**Do not conclude "token is valid" after merely reading the claims.** Reading or decoding does not verify the MAC/signature, issuer, audience, expiration, or token purpose.

## 8. Scope of Support: JWS Compact vs. Other JOSE Representations

| Format | Structure | Usable for JWT per RFC 7519? | Characteristics |
| --- | --- | --- | --- |
| **JWS Compact** | `header.payload.signature` (3 segments) | **Yes**, when payload is a JWT Claims Set or appropriate nested JWT structure | Single signature/MAC; entire JOSE Header is protected header |
| **JWE Compact** | `header.encryptedKey.iv.ciphertext.tag` (5 segments) | **Yes**, when plaintext is a JWT Claims Set or appropriate nested JWT structure | Authenticated encrypted content |
| **JWS JSON Serialization** | JSON object with payload and signature(s) | **Not a JWT Compact representation per RFC 7519** | Can represent multiple signatures and unprotected header parameters |
| **JWE JSON Serialization** | JSON object with recipient info and ciphertext | **Not a JWT Compact representation per RFC 7519** | Can serve multiple recipients |

**Two general JWS cases that must be carefully distinguished from JWT:**

1. **Detached payload:** an application may transmit the payload separately from the JWS string, letting the verifier supply the payload at check time. This structure is useful in protocols signing external content, but it is not the standard self-contained Compact JWT Claims Set representation; seeing a string missing its payload is not sufficient to handle it as a complete JWT.
2. **Unencoded payload (RFC 7797):** the `"b64": false` extension allows JWS to sign a payload without base64url encoding under specific conditions, while requiring critical header parameter handling per standard. **JWT per RFC 7797 must not use the unencoded payload option**. For JWS Compact JWTs, the payload must undergo standard base64url encoding.

For non-JWT JWS Compact tokens using `b64: false`, the payload data must not contain dots in a way that causes Compact delimiter ambiguity. This is yet another reason not to infer a JWT solely from the segment count.

### What About Nested JWTs?

A JWT can be **signed first with JWS Compact**, then **encrypted (the entire JWS) with JWE Compact**:

```text
Claims Set (JSON)
    -> JWS Compact (3 segments, signed/MACed)
    -> as plaintext of JWE Compact
    -> outer JWT (5 segments, encrypted)
```

In this case, the recipient decrypts the JWE, obtains the inner JWS Compact token, verifies the signature/MAC, and then checks the claims. Successful JWE decryption **does not replace** verifying the inner JWS. The `cty: JWT` parameter on the outer layer indicates nested JWT content per the specification.

## 9. Commonly Misunderstood Security Boundaries

### 9.1. "Three segments means a digitally signed token" — not necessarily

A JWS signature is not necessarily an **asymmetric digital signature**: `HS256` creates a symmetric MAC with a shared key. Moreover, the standard also defines `alg: none` for cryptographically unprotected JWS (*unsecured JWS*), with an empty third segment. An unprotected JWT can take the shape `header.payload.`.

The existence of `none` in the specification **does not mean it is safe for authentication or authorization**. If an application requires signed/MACed tokens, verification policy must reject `none` and any configuration failing protection requirements.

### 9.2. "Signed means the payload is hidden" — false

JWS protects integrity and authenticity according to the cryptographic mechanism used; standard header/payload segments **do not encrypt content for secrecy**. Avoid placing passwords, keys, sensitive identifiers, or recipient-only data in a plain JWS. If confidentiality is required, evaluate JWE and design appropriate data-minimization limits.

### 9.3. "Valid signature means usable anywhere" — false

A valid signature/MAC only speaks to the JWS content and key. A JWT must also satisfy **issuer, audience, time constraints, token type, and application rules**. A token issued for application A is not automatically accepted by application B; an expired token must not continue to be used merely because its signature still verifies.

### 9.4. "Having `kid` or `jku` means the referenced key is trusted" — false

`kid` is a key selection hint; `jku` (if present) is a reference to a key set. These values come from headers **supplied by the sender**. Recipients must restrict trusted key sources and bind keys to configured issuers. Do not fetch keys from arbitrary URLs, do not treat keys embedded inside the token as proof of trust, and do not allow key/algorithm confusion between `HS256` and asymmetric algorithms.

### 9.5. "Decode and re-serialize JSON to verify" — false

The signature/MAC applies to the **signing input consisting of the exact original two base64url segments**. Do not alter whitespace, field ordering, Unicode escaping, or JSON encoding before checking the signature. Software must operate on the exact byte representation of the received token.

### 9.6. "A valid signature guarantees protection against theft and replay" — false

A valid JWS can be copied and replayed if someone intercepts the token. Transport channels, token storage, permission scopes, lifetimes, and replay defenses must be enforced where required by the application. The `jti` claim can assist token identification, but **its mere presence in the payload does not prevent replay** if the system lacks corresponding tracking/enforcement mechanisms.

## 10. Implementation and Review Checklist

When designing a system that accepts **JWS Compact JWTs**, check:

1. **Token format:** is the input actually expected to be a three-segment JWS Compact JWT? Are JWEs or other formats rejected at the appropriate boundary?
2. **Header:** are JSON and base64url valid; is `alg` on the allowlist; are `crit` parameters fully understood; does the token type match?
3. **Keys:** does the verification key come from configuration or a trusted source for the right issuer; are key type and algorithm compatible; is `kid` used strictly as a lookup hint within trusted scope?
4. **Cryptographic verification:** are the original two segments used as the signing input; is the signature/MAC verified with the right algorithm and key?
5. **Claims:** is the content a valid JSON Claims Set; are `iss`, `aud`, `exp`, `nbf`, and token-type requirements checked?
6. **Usage context:** do permissions, resource types, tenant/subject if applicable, and usage time match application policy?
7. **Error responses:** are malformed, expired, or invalid-signature tokens rejected consistently without leaking key secrets or internal system details?
8. **Operational protection:** are token exposure, replay risks, and insecure storage of private/symmetric keys mitigated?

**Red flags in a design:** calling only "decode JWT", checking `exp`, and granting access; accepting any `alg` the token supplies; trusting a public key extracted directly from the token; or allowing an access token to be used in a context expecting a different token type.

## 11. Self-Check Questions

**Question 1.** A three-segment string has plain text as its payload and a valid signature. Is it a JWT?

**Answer:** It may be a valid JWS Compact token, but **it is not a JWT** if the payload is not a valid JWT Claims Set or nested JWT structure.

**Question 2.** Can a recipient verify the signature by base64url-decoding both segments, parsing JSON, re-serializing JSON, and comparing signatures?

**Answer:** No. Verification must run over the **two original encoded segments** joined by a dot, exact byte for byte.

**Question 3.** If the signature segment is empty, is the string definitely invalid JWS Compact syntax?

**Answer:** Not strictly; JWS with `alg: none` has an empty signature per the standard. However, JWTs used for authentication/authorization requiring cryptographic protection must **reject** this form.

**Question 4.** Why must `aud` still be checked after verifying the signature?

**Answer:** The signature authenticates content under a key; `aud` ensures the token **was issued for the intended recipient/context**, preventing valid tokens from being misused across targets.

**Question 5.** Why is JWS Compact unsuitable for keeping claims confidential?

**Answer:** Because standard headers and payloads only use **base64url** to represent bytes, not confidential encryption. A different content-protection mechanism is needed if the data requires secrecy.

## 12. Normative References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): defines JWS Compact, signing input, headers, signing/verification workflows, and JSON Serialization.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): specifies JWT Claims Set, JOSE Header, and JWS/JWE Compact-based JWTs.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): algorithm names and rules used in JOSE.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key and JWK Set representation.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): extension for non-base64url-encoded payloads in JWS and its prohibition for JWT.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): guidance on controlling algorithms, keys, issuers, audiences, and distinguishing JWT types.

**Conclusion:** JWS Compact Serialization produces a **`header.payload.signature`** string to protect integrity and authenticity with a signature or MAC. For JWTs, the payload must be a **Claims Set**, and the recipient must **verify the exact signing input** and **validate claims in context**. Three base64url segments only describe the format; token trustworthiness depends on algorithms, keys, and the complete verification process.
