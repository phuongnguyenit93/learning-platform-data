# JWS JSON Serialization: General and Flattened Forms

## 1. What Is JWS JSON Serialization?

Within the **JOSE** (*JSON Object Signing and Encryption*) family of standards, **JWS JSON Serialization** is a way of representing content protected by a digital signature or MAC (*Message Authentication Code*) as a JSON object. The standard is defined in [RFC 7515 – JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515).

Unlike **JWS Compact Serialization**, which represents only a single signature/MAC as a three-segment string, JWS JSON Serialization supports two forms:

- **General JWS JSON Serialization:** contains a `signatures` array, allowing multiple independent signatures/MACs to be attached to the same payload.
- **Flattened JWS JSON Serialization:** represents a single signature/MAC using top-level fields, without requiring an array.

Both forms protect a payload under the JWS mechanism. They differ in JSON structure and the number of signatures represented, not in being two different cryptographic algorithms.

In the context of **Security - JSON Web Token (JWT)**, it is important to distinguish: RFC 7519 defines JWTs serialized via **JWS Compact Serialization** or **JWE Compact Serialization**. A JWS JSON Serialization object whose payload is JSON claims remains a JWS JSON Serialization; it **does not become a standard RFC 7519 JWT representation** simply because its payload looks like a Claims Set.

## 2. Two Serialization Forms

### 2.1. General JWS JSON Serialization

General Serialization uses a JSON object with a shared `payload` and a `signatures` array. Each element of the array describes an individual signature/MAC:

```json
{
  "payload": "<payload-base64url>",
  "signatures": [
    {
      "protected": "<protected-header-base64url-A>",
      "header": {
        "kid": "signing-key-A"
      },
      "signature": "<signature-base64url-A>"
    },
    {
      "protected": "<protected-header-base64url-B>",
      "header": {
        "kid": "signing-key-B"
      },
      "signature": "<signature-base64url-B>"
    }
  ]
}
```

Strings in angle brackets in the example are placeholders to illustrate structure, not verifiable base64url values or signatures.

Characteristics:

- `payload` is represented once and shared across all signatures.
- `signatures` is an array of signature objects.
- Each signature object has a `signature` value and may include `protected` and `header`.
- Each signature can use its own protected header, key, and algorithm, depending on system policy.
- Signatures are verified independently over their respective signing inputs, referencing the common payload.

A General Serialization object can contain multiple signatures from different parties or multiple signatures from the same system using different keys/algorithms. The structure itself does not define who is authorized, how many signatures are required, or which signatures must be valid. Those conditions belong to the receiving application's policy.

### 2.2. Flattened JWS JSON Serialization

Flattened Serialization is used when only one signature/MAC is needed. Instead of a `signatures` array, the fields of a single signature object are placed directly at the top level:

```json
{
  "payload": "<payload-base64url>",
  "protected": "<protected-header-base64url>",
  "header": {
    "kid": "signing-key-A"
  },
  "signature": "<signature-base64url>"
}
```

The fields correspond to a single element in the `signatures` array of General Serialization:

- `payload`: the payload base64url-encoded per standard JWS rules.
- `protected`: the base64url-encoded protected header.
- `header`: the unprotected header in JSON form, if present.
- `signature`: the base64url-encoded signature/MAC.

Flattened Serialization provides a more compact JSON structure when there is only one signature. It remains a JWS JSON Serialization, neither JWS Compact nor JWT Compact.

### 2.3. Direct Comparison

| Criterion | General Serialization | Flattened Serialization |
| --- | --- | --- |
| Signature structure | `signatures` array | Signature fields at top level |
| Number of signatures represented | One or more signatures | One signature |
| Payload | One shared payload | One payload |
| Protected/unprotected header | Separate per signature | Single header pair |
| Suitable use cases | Multiple signatures, multi-party attestation, algorithm migration | Single signature in a JSON structure |
| Is it JWT Compact? | No | No |

```mermaid
flowchart TB
    P["Shared Payload"] --> G["General JWS JSON"]
    P --> F["Flattened JWS JSON"]
    G --> GA["signatures[]"]
    GA --> S1["Signature A"]
    GA --> S2["Signature B"]
    GA --> SN["... Signature N"]
    F --> FS["Single top-level signature"]
```

## 3. Protected Header and Unprotected Header

JWS JSON Serialization supports two header areas:

| Area | JSON Field | Representation | Included in Signing Input? |
| --- | --- | --- | --- |
| **Protected Header** | `protected` | JSON Header UTF-8 encoded then base64url encoded | Yes |
| **Unprotected Header** | `header` | Direct JSON object | No |

Example of one signature:

```json
{
  "payload": "<payload-base64url>",
  "protected": "<base64url-of-protected-header>",
  "header": {
    "kid": "key-2026-01"
  },
  "signature": "<signature-base64url>"
}
```

The protected header can contain parameters such as `alg`, `typ`, `cty`, `crit`, and `kid`. These parameters are included in the signed/MACed data via the encoded protected header segment.

The unprotected header can carry auxiliary information that does not require signature/MAC protection. For example, `kid` is sometimes placed here to assist key lookup. Because this area **is not signed**, the recipient must not treat values placed there as authentication evidence or allow them to override trust policy.

Important rules:

1. The same parameter name must not appear in both the protected header and unprotected header of the same signature. If a name is duplicated, the JWS must be rejected because interpretation becomes ambiguous.
2. Algorithm-determining parameters such as `alg` must be handled under trust policy; in secure designs, place them in the protected header to protect integrity.
3. The `crit` parameter and extensions affecting JWS interpretation must be integrity-protected and understood by the recipient. If an unsupported critical parameter is present, reject the JWS.
4. `kid` is only a key-selection hint. Even when inside the protected header, it does not independently establish key origin or trustworthiness.

**Do not confuse base64url with encryption:** the protected header is encoded for representation, and anyone with the JWS can base64url-decode and read it. The unprotected header is already directly visible JSON.

## 4. Shared Payload and Signed Data

In standard JWS JSON Serialization, the `payload` field contains the base64url-encoded payload. If the payload is JSON, the workflow is typically:

1. Serialize the JSON object to a JSON string according to application rules.
2. Convert the JSON string to UTF-8 bytes.
3. Encode the bytes using unpadded base64url to produce the `payload` value.
4. Use that exact payload value to compute the signing input for each signature.

For the *i*-th signature, let:

- `protected_i`: the base64url string value in the `protected` field of signature *i*.
- `payload`: the shared base64url string value in the JWS object.

Signing input per JWS rules:

```text
signingInput_i =
    ASCII(protected_i + "." + payload)
```

If the protected header is not separately represented in a valid JWS case, the corresponding part in the signing input is an empty string. However, for standard cryptographically protected JWSs, the `alg` parameter must be properly handled and enforced by the verifier.

The crucial point is that **each signature has its own signing input**, because each signature's protected header can differ. The payload is shared, but signature A does not verify against signature B's protected header.

```mermaid
flowchart TD
    P["Payload bytes"] --> PB["Base64url encoded once"]
    PB --> SH["Shared payload segment"]
    H1["Protected Header A"] --> H1B["Base64url A"]
    H2["Protected Header B"] --> H2B["Base64url B"]
    H1B --> I1["ASCII(headerA + '.' + payload)"]
    SH --> I1
    H2B --> I2["ASCII(headerB + '.' + payload)"]
    SH --> I2
    I1 --> S1["Sign/MAC with Key A"]
    I2 --> S2["Sign/MAC with Key B"]
    S1 --> OUT["One JWS JSON with two signatures"]
    S2 --> OUT
```

The unprotected header **is not included in the signing input**. Modifying it does not cause signature/MAC verification to fail, so data in this area must never be used as the sole basis for security decisions.

## 5. General Serialization Example with Two Signatures

Suppose an organization wants the same message signed by two independent keys:

- Key A uses RSA-PSS with SHA-256 (`PS256`).
- Key B uses ECDSA P-256 with SHA-256 (`ES256`).
- The payload is the same JSON content.

Illustrative object:

```json
{
  "payload": "<same-payload-base64url-for-both-signatures>",
  "signatures": [
    {
      "protected": "<base64url-of-{alg:PS256,kid:key-A}>",
      "signature": "<signature-created-by-private-key-A>"
    },
    {
      "protected": "<base64url-of-{alg:ES256,kid:key-B}>",
      "signature": "<signature-created-by-private-key-B>"
    }
  ]
}
```

This is a structural example, not a verifiable token. Placeholders must be replaced with real bytes and signatures matching the respective algorithms.

During verification:

1. Read `payload` once and validate its base64url representation.
2. For signature A, decode protected header A, validate `alg`, select verification key A from a trusted source, construct signing input A, and verify signature A.
3. For signature B, repeat similarly using protected header B, key B, and signing input B.
4. Feed each signature's result into the configured acceptance policy.

If signature A is valid while signature B is invalid, the JWS object does not by itself state whether the application should accept or reject. Policy might require **both signatures**, or only **one signature from a trusted key set**. The application must explicitly specify that condition.

### Multiple Signatures Do Not Equal Threshold Signatures

General Serialization is merely a way to carry multiple signatures/MACs over the same payload. It does not implement:

- *Threshold signature* schemes or key sharing.
- Voting or consensus rules.
- Mandatory signer lists.
- Priority order or authority hierarchy among signers.
- "At least N of M signatures" policies.

If business logic requires these conditions, the application must define and enforce them separately. Policy semantics must not be inferred merely from the `signatures` array having multiple entries.

## 6. When to Use General vs. Flattened?

### Use General When Multiple Signatures Are Needed

Suitable scenarios include:

- **Multiple organizations attesting to one message:** each party signs the same payload with its own private key.
- **Algorithm transition:** during a migration period, a system may issue multiple signatures so recipient groups supporting different algorithm/key suites can verify under explicit policy.
- **Multiple independent approval layers:** a document may require signatures from both creator and approver units.
- **Verification across multiple keys:** a message is signed with multiple keys serving different purposes.

General Serialization only provides the container for carrying signatures. Which organization a signature represents, what role it plays, and which signatures must be valid must be determined via external trust configuration and business policy.

### Use Flattened When Only One Signature Is Needed

Flattened is suitable when:

- The payload needs only a single signature/MAC.
- The system prefers a JSON representation over a Compact string.
- Separate `header` and `protected` structures are needed.
- The exchange protocol explicitly mandates a JWS JSON Serialization object.

If an application requires the JWT format per RFC 7519, use JWS Compact or JWE Compact as specified. Do not substitute Flattened for JWT Compact merely because the payload contains JWT-like claims.

## 7. JWS JSON Serialization Verification Flow

The verification workflow must handle JSON structure, each protected header, the shared payload, and signature policy. A general flow:

```mermaid
flowchart TD
    A["Receive JWS JSON"] --> B["Parse JSON strictly"]
    B --> C{"General or Flattened?"}
    C -->|General| D["Read payload and signatures array"]
    C -->|Flattened| E["Read payload and single signature"]
    D --> F["Iterate over each signature"]
    E --> G["Process single signature"]
    F --> H["Decode protected header"]
    G --> H
    H --> I["Combine protected header<br/>with shared payload"]
    I --> J["Select trusted key,<br/>check algorithm"]
    J --> K{"Signature/MAC valid?"}
    K -->|No| L["Record failure"]
    K -->|Yes| M["Record valid signature"]
    L --> N["Apply mandatory<br/>signature policy"]
    M --> N
    N --> O{"Policy satisfied?"}
    O -->|No| R["Reject"]
    O -->|Yes| S["Accept payload<br/>in context"]
```

Recommended steps:

1. **Parse JSON strictly:** enforce object type, mandatory fields, and General or Flattened structure; reject duplicate JSON member names to avoid parser interpretation discrepancies.
2. **Identify serialization form:** if `signatures` is present, handle General; if top-level `signature` is present, handle Flattened. Reject hybrid structures or conflicting fields.
3. **Validate payload:** validate base64url encoding and extract exact payload bytes. If the protocol uses a detached payload, obtain the exact external bytes per agreed rules.
4. **Process each signature:** decode protected header, semantically merge with unprotected header, reject duplicate parameter names, and validate critical parameters.
5. **Check algorithm:** accept only algorithms on the context's allowlist; verify compatibility with key type and intended usage.
6. **Select key from trusted source:** use issuer/partner configuration and `kid` as a lookup hint. Do not use a key from an untrusted header as the root of trust.
7. **Construct per-signature signing input:** use the exact encoded protected header value and payload segment per JWS rules.
8. **Verify each signature:** validate the digital signature/MAC with the corresponding key and algorithm.
9. **Apply acceptance policy:** determine whether all, a specific signature, or a qualifying subset of signatures is required. Do not assume one valid signature suffices.
10. **Consume payload:** only after required checks pass should the content be parsed and used in the application context.

### General Verification Pseudocode

```text
function verifyJwsJson(jwsObject, trustPolicy):
    require isStrictJsonObject(jwsObject)
    rejectDuplicateJsonMemberNames(jwsObject)

    if hasMember(jwsObject, "signatures"):
        require hasMember(jwsObject, "payload")
        require isNonEmptyArray(jwsObject.signatures)
        signatureEntries = jwsObject.signatures
    else:
        require hasMember(jwsObject, "payload")
        require hasMember(jwsObject, "signature")
        signatureEntries = [flattenedSignatureFields(jwsObject)]

    payloadSegment = jwsObject.payload
    payloadBytes = base64urlDecodeStrict(payloadSegment)
    results = []

    for entry in signatureEntries:
        protectedSegment = entry.protected or ""
        protectedHeader = parseProtectedHeader(protectedSegment)
        unprotectedHeader = entry.header or {}

        require noDuplicateNames(protectedHeader, unprotectedHeader)
        require criticalParametersAreSupported(protectedHeader)
        require protectedHeader.alg in trustPolicy.allowedAlgorithms

        key = selectTrustedKey(
            trustPolicy,
            protectedHeader.alg,
            protectedHeader.kid or unprotectedHeader.kid
        )
        require key exists and isCompatible(key, protectedHeader.alg)

        signingInput = ASCII(protectedSegment + "." + payloadSegment)
        signatureBytes = base64urlDecodeStrict(entry.signature)

        valid = verifySignatureOrMac(
            protectedHeader.alg,
            key,
            signingInput,
            signatureBytes
        )
        results.append(valid)

    require trustPolicy.signatureAcceptanceRule(results, signatureEntries)
    return payloadBytes
```

This pseudocode illustrates security responsibilities, not a complete implementation. The example assumes an embedded payload with default base64url encoding, and enforces a strict profile requiring the algorithm to come from the protected header. If `kid` in an unprotected header is used as a lookup hint, the resolved key must still be bound to the configured key source and trust policy. An actual implementation must validate data types, size limits, parser errors, required parameters, and algorithm-specific rules. Signature acceptance policy must be determined by the application, never dictated by the payload or unprotected header.

## 8. Relationship with JWT

JWS JSON Serialization and JWT share concepts like payload, protected header, algorithms, and keys, but they differ in scope:

| Characteristic | JWS JSON Serialization | JWT Using JWS Compact |
| --- | --- | --- |
| Outer format | JSON object | Three-segment Compact string |
| Payload | Arbitrary byte data | JWT Claims Set |
| Number of signatures | General: multiple; Flattened: one | One signature/MAC in JWS Compact |
| Header | Has protected and unprotected headers | Protected JOSE Header |
| Is it a JWT per RFC 7519? | No | Yes, if payload and JWT conditions fit |
| Encrypts payload for secrecy? | No; JWS only signs/MACs | No; JWS only signs/MACs |

A system can place a JSON Claims Set as the payload of a JWS JSON Serialization to protect data. However, if a protocol requires an RFC 7519 JWT, that JWS JSON object cannot replace JWT Compact. If a JWT requires multiple protection layers, consider a **Nested JWT** structured as JWS Compact inside JWE Compact, rather than extending the JWT format with General Serialization.

JWS JSON Serialization also does not encrypt the payload. Base64url merely converts bytes into text embeddable in JSON. If data must remain confidential from observers, an appropriate encryption mechanism such as JWE must be designed.

## 9. Common Design and Processing Mistakes

### 9.1. Trusting the unprotected header

The unprotected header is not part of the signing input, so intermediaries can modify it without breaking signature verification. If an application uses a value from here to pick an algorithm, identify an issuer, or grant permissions, an attacker can influence that decision.

**Remediation:** parameters affecting verification must reside in the protected area or come from trusted configuration; use the unprotected header only for non-sensitive auxiliary metadata.

### 9.2. Accepting any single valid signature without policy

A General Serialization object can contain multiple signatures. If an application only checks "at least one valid signature" when business logic requires both issuer and approver, messages may be accepted without required authorization.

**Remediation:** explicitly define required identities/key groups, count of valid signatures, role of each signature, and behavior when invalid or unrecognized signatures are present.

### 9.3. Sharing the payload but verifying with the wrong signing input

Each signature has its own protected header. Using header A to verify signature B produces the wrong signing input. Similarly, parsing and re-serializing the payload can alter bytes and cause verification to fail.

**Remediation:** for each signature, take its exact protected segment and the original payload segment in the object; join the two strings with a dot to form the signing input.

### 9.4. Treating multiple signatures as multiple encryption layers

Multiple signatures do not conceal the payload and do not make content more confidential. Anyone holding the JWS object can read the standard base64url payload.

**Remediation:** if confidentiality is required, use JWE or an appropriate encryption mechanism. JWS and JWE address different security properties.

### 9.5. Treating JSON Serialization as a JWT

A payload containing `iss`, `sub`, `aud`, and `exp` still does not make a JWS JSON object an RFC 7519 JWT. JWT serialization forms are specified separately.

**Remediation:** explicitly define whether the protocol expects JWS JSON or JWT; validate the exact input format and do not use them interchangeably.

### 9.6. Lacking parser and size controls

JSON objects can be crafted to be abnormally large, contain many signatures, have duplicate fields, or hold wrong types. Different parsers may interpret them inconsistently.

**Remediation:** cap payload size and signature count, reject duplicate member names, validate field types/values, and fail closed on errors.

## 10. Selection Decision Table

| Need | Format to Consider | Reason |
| --- | --- | --- |
| Single signature, protocol requires short token string | JWS Compact | Simple three-segment representation |
| Single signature, protocol exchanges JSON objects | Flattened JWS JSON | No need for a signatures array |
| Multiple parties signing the same payload | General JWS JSON | Each signature has its own header and verification value |
| Algorithm transition across recipient groups | General JWS JSON, if policy allows | Can carry multiple signatures over the same payload |
| Needs RFC 7519 JWT | JWS Compact or JWE Compact | These are the specified JWT serialization forms |
| Needs payload confidentiality | JWE | JWS JSON only signs/MACs, does not encrypt payload |
| Needs both signed and encrypted JWT | Standard Nested JWT | Combines JWS and JWE in defined layers |

## 11. Self-Check Questions

**Question 1.** What is the core difference between General JWS JSON Serialization and Flattened?

**Answer:** General uses a `signatures` array to represent multiple signatures; Flattened places a single signature's fields at the top level.

**Question 2.** Do two signatures in General Serialization share the same signing input?

**Answer:** Not necessarily. The payload segment is shared, but each signature's protected header can differ, so the signing input is constructed individually per signature.

**Question 3.** Does modifying the unprotected header cause the signature to fail?

**Answer:** Not necessarily, because the unprotected header is not part of the signing input. That is why it must not be used as a security basis.

**Question 4.** Does a General JWS with two valid signatures automatically prove two-party business approval?

**Answer:** No. The application must determine which key belongs to which party and define an explicit required-signature policy.

**Question 5.** If a JWS JSON payload contains `iss`, `sub`, and `exp`, is that object an RFC 7519 JWT?

**Answer:** Not based on the claims alone. RFC 7519 JWTs use JWS Compact or JWE Compact Serialization; JWS JSON remains a JWS JSON representation.

**Question 6.** Does General Serialization encrypt the payload because it is JSON?

**Answer:** No. The payload is typically base64url-encoded for representation, not confidentially encrypted. Content secrecy requires JWE or an appropriate encryption mechanism.

## 12. Normative References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): defines General and Flattened JWS JSON Serialization, protected/unprotected headers, signing input, and signature verification.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): specifies JWT Claims Set and JWT serialization forms.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWK Set.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature, MAC, and encryption algorithms used in JOSE.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): non-base64url payload extension in JWS and applicability conditions.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security guidance for handling JWTs, algorithms, keys, and usage contexts.

**Takeaway:** General Serialization carries multiple signatures over a shared payload; Flattened Serialization carries a single signature using top-level fields. Both are JWS JSON Serializations. They protect integrity/authenticity via signature or MAC, do not confidentially encrypt the payload, and do not replace the JWT Compact format specified by RFC 7519.
