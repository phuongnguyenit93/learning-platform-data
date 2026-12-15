# JOSE Options That Cannot Be Blindly Applied to JWT

## 1. JOSE Is Broader Than JWT

**JOSE** (*JSON Object Signing and Encryption*) is a family of standards describing how to sign, authenticate, encrypt, and represent keys for data. Its primary components include JWS, JWE, JWK, and JWA. **JWT** (*JSON Web Token*) is a claims format built upon these JOSE mechanisms.

A common source of confusion is that a feature may be valid in general JWS or JWE yet **not part of the JWT representation specified by RFC 7519**, or only usable when permitted by a specific profile/protocol. One cannot assume that every JOSE serialization, header parameter, algorithm, or extension automatically applies to JWT.

In module **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)**, this lesson focuses on the boundary between general JOSE and JWT: Compact format, payloads, headers, recipients, AAD, extensions, and algorithm selection policies. This is security-protocol knowledge, independent of programming language and framework.

Per RFC 7519, a JWT is represented using:

- **JWS Compact Serialization** if the JWT is protected by a signature/MAC or is an Unsecured JWT.
- **JWE Compact Serialization** if the JWT is encrypted.

Therefore, a Compact JWT has a three-part or five-part string structure depending on its type. JWS/JWE JSON Serializations are general JOSE formats; they do not automatically become JWTs simply because the payload inside is JSON with familiar claims.

## 2. Map: Which JOSE Features Apply to JWT?

| JOSE Feature | Present in General JOSE? | Usable Directly as RFC 7519 JWT? | Key Point to Remember |
| --- | --- | --- | --- |
| JWS Compact | Yes | **Yes** | Signed/MACed JWT uses three-part Compact |
| JWE Compact | Yes | **Yes** | Encrypted JWT uses five-part Compact |
| JWS JSON General/Flattened | Yes | **No** | RFC 7519 JWT uses JWS Compact |
| JWE JSON General/Flattened | Yes | **No** | RFC 7519 JWT uses JWE Compact |
| Multiple signatures (signatures array) | Present in JWS General | **Not a JWT Compact structure** | Multi-signature policy belongs to specific apps/protocols |
| Multiple recipients (recipients array) | Present in JWE General | **Not a JWT Compact structure** | One ciphertext can be opened by multiple recipients |
| Unprotected Header | Present in JSON Serialization | **Absent in Compact JWT** | Compact JWT header is protected |
| Detached JWS payload | Present in general JWS | **Not a standard self-contained Claims Set JWT** | Payload is sent out-of-band; requires a separate profile |
| JWS b64: false | Present per RFC 7797 | **Prohibited for JWT** | JWT payload must use standard base64url encoding |
| JWE JSON AAD | Present in JWE JSON Serialization | **No separate AAD field in JWE Compact JWT** | Protected Header remains the default AAD |
| crit and header extensions | Yes | Usable when conforming to JWT and profile rules | Recipient must understand critical parameters, else reject |
| JWE zip | Present in JWE | Not enabled by default | Must evaluate support, compression risks, and profile policy |
| jku, jwk, x5u, x5c | Present in JOSE Header | May appear per specification | Do not inherently establish trust in keys or URLs |
| alg: none | Present in JWS | RFC 7519 defines Unsecured JWT | Reject in ordinary authentication/authorization flows |

The sections below explain why these distinctions matter.

## 3. JSON Serializations of JWS/JWE Are Not JWT Serializations

### 3.1. JWS JSON General and Flattened

JWS JSON Serialization has two forms:

- **General:** a JSON object with a payload and a signatures array; can contain multiple signatures.
- **Flattened:** a JSON object with a payload and a single signature at the top level.

General example:

```json
{
  "payload": "<payload-base64url>",
  "signatures": [
    {
      "protected": "<protected-header-A>",
      "signature": "<signature-A>"
    },
    {
      "protected": "<protected-header-B>",
      "signature": "<signature-B>"
    }
  ]
}
```

This is a general JWS representation. Even if the payload contains JSON with iss, sub, aud, and exp, the outer object remains a JWS JSON Serialization. RFC 7519 defines Compact JWT based on JWS Compact, not via a signatures array.

### 3.2. JWE JSON General and Flattened

JWE JSON Serialization has:

- **General:** a recipients array, allowing multiple recipients.
- **Flattened:** a single recipient at the top level.

General example:

```json
{
  "protected": "<protected-header>",
  "recipients": [
    {
      "header": {"alg": "RSA-OAEP-256", "kid": "recipient-A"},
      "encrypted_key": "<encrypted-cek-A>"
    },
    {
      "header": {"alg": "RSA-OAEP-256", "kid": "recipient-B"},
      "encrypted_key": "<encrypted-cek-B>"
    }
  ],
  "iv": "<iv>",
  "ciphertext": "<shared-ciphertext>",
  "tag": "<authentication-tag>"
}
```

This is a general JWE JSON object, not a JWE Compact JWT. In a General JWE, recipients share ciphertext, IV, and tag; CEK management information is represented per recipient. Compact JWT has no recipients array.

### 3.3. API Design Consequences

If an API states that it accepts RFC 7519 JWTs, it should explicitly specify JWS Compact or JWE Compact accordingly. Do not send JWS/JWE JSON Serialization to an endpoint that only supports JWT Compact, or automatically convert a JSON Serialization into a JWT by merely extracting the payload.

If a protocol genuinely needs multiple signatures or multiple recipients, describe it as a JOSE structure under a dedicated profile, specify how to process it, and do not call it a Compact JWT.

## 4. Unprotected Headers Do Not Exist in Compact JWT

JWS/JWE JSON Serialization allows splitting headers into protected and unprotected regions. However, in Compact Serialization there is only a single Protected Header:

- JWS Compact: the protected header sits in the first segment and participates in the signing input.
- JWE Compact: the protected header sits in the first segment and is included in the AAD.
- Compact JWT has no JSON header or unprotected field to carry additional unprotected headers.

Example of JWS JSON with an unprotected header:

```json
{
  "payload": "<payload-base64url>",
  "protected": "<base64url-of-protected-header>",
  "header": {
    "comment": "metadata"
  },
  "signature": "<signature>"
}
```

The header field in the example is not part of the signing input. One cannot port this structure to Compact JWT and expect the same semantics.

Similarly, JWE JSON can have a shared unprotected header and per-recipient headers. Those regions are not protected by the Authentication Tag. JWE Compact JWT only has a Protected Header.

**Practical rule:** when processing a Compact JWT, treat the received header as the Protected Header; validate parameters, algorithm allowlists, and key sources per profile. Do not project JSON Serialization's unprotected-header semantics onto Compact JWT.

## 5. Detached Payload: A JWS Signature Does Not Equal a Self-Contained JWT

General JWS can use a **detached payload**: the payload is transmitted separately outside the JWS object, while the signature representation omits the payload content. The verifier must obtain the exact external payload to construct the signing input.

Example shape of a detached JWS Compact string:

```text
BASE64URL(Protected Header)..BASE64URL(Signature)
```

The middle segment is empty because the payload is supplied out-of-band. This is a JWS representation for protocols signing data external to the token, such as a document or large content transmitted separately.

JWT per RFC 7519 represents a JWT Claims Set in the payload of JWS Compact or the plaintext of JWE Compact. A detached JWS whose claims payload is absent from the token **is not a self-contained Claims Set JWT in ordinary usage**. Recipients must not infer JWT content from an out-of-band payload unless a profile explicitly defines it.

If a protocol needs to reference data outside the token, it must define:

1. Where the external payload comes from and how it is bound to the token.
2. How the exact payload bytes are verified before use.
3. How to prevent payload swapping across requests or resources.
4. How to distinguish that message from ordinary Compact JWTs.

Do not use detached payloads as a shortcut for JWTs without an agreed profile.

## 6. b64: false: A JWS Option Prohibited for JWT

RFC 7797 defines the **JWS Unencoded Payload Option** extension. The b64 header parameter controls whether the payload is base64url-encoded before constructing the signing input.

In default JWS:

```text
signingInput = ASCII(
    BASE64URL(protectedHeader)
    + "."
    + BASE64URL(payload)
)
```

In JWS using b64: false, the payload is not base64url-encoded in the signing input per the extension's rules:

```text
signingInput = ASCII(BASE64URL(protectedHeader) + ".")
               || payloadBytes
```

This extension is useful in protocols signing specially formatted data or payloads needing to preserve raw representation. However, RFC 7797 **prohibits using this unencoded payload option in JWT**. The JWT Claims Set must be represented using standard JWS Compact base64url rules.

When using the extension in general JWS:

- b64 must reside in the Protected Header.
- b64 must be listed in crit.
- The recipient must understand and fully support the extension.
- If the critical parameter is not understood, the JWS must be rejected.

Do not accept b64: false simply because a general JWS library supports it. A JWT verifier must enforce JWT-specific constraints and reject this option.

## 7. JWE Additional Authenticated Data: Compact vs. JSON Differences

JWE uses AAD (*Additional Authenticated Data*) to protect the integrity of headers and supplementary data. Distinguish:

### 7.1. JWE Compact JWT

In JWE Compact, the default AAD is the ASCII bytes of the protected header segment:

```text
AAD = ASCII(BASE64URL(UTF8(Protected Header)))
```

Compact has no separate JSON aad field. Because RFC 7519 encrypted JWTs use JWE Compact, they cannot arbitrarily append an out-of-band AAD field to the JWT serialization.

### 7.2. JWE JSON Serialization

JWE JSON can have an aad field containing base64url-encoded supplementary data. The actual AAD is:

```text
AAD = ASCII(
    BASE64URL(UTF8(Protected Header))
    + "."
    + BASE64URL(JWE AAD)
)
```

AAD is authenticated but not encrypted. The recipient must have the exact AAD bytes to verify the Authentication Tag.

If an application needs to bind a message to out-of-token context, it can design a JWE JSON protocol using AAD. However, the aad field cannot be treated as a JWT claim or added directly to a JWE Compact JWT. Choose the appropriate serialization and clearly define how both sides reconstruct AAD.

## 8. crit and JOSE Extensions

JOSE allows extending headers with new parameters. The crit parameter lists extensions that the recipient **is required to understand** because they may alter message interpretation or processing.

Example:

```json
{
  "alg": "PS256",
  "crit": ["example-mode"],
  "example-mode": "strict"
}
```

When encountering critical parameters:

1. crit must reside in the Protected Header.
2. Listed names must exist in the same JOSE Header.
3. The recipient must correctly understand the semantics and execute the corresponding handling.
4. If unsupported, reject; never ignore silently.

A JWT profile may permit certain JOSE extensions, but an extension's existence in a registry does not mean every JWT processor must support it. The profile must explicitly list allowed, mandatory, and prohibited header parameters.

For JWT, specifically avoid:

- Blindly accepting unfamiliar header parameters without knowing their effects.
- Ignoring crit because the signature is already valid.
- Using one profile for multiple token types with different semantics.
- Allowing an extension to alter verification behavior without binding via the Protected Header.

## 9. JWE zip: Compression Is Not Safe by Default

JWE defines the zip header parameter to specify a plaintext compression algorithm prior to encryption. This is a valid JWE feature, but it should not be enabled by default for every encrypted JWT.

Risks to consider:

- **Length-based leakage:** compressing secret data alongside adversary-controlled data can allow ciphertext length to leak information about content.
- **Decompression resource exhaustion:** compressed data can expand substantially upon decompression, consuming CPU/memory.
- **Support differences:** not every profile or recipient supports the same compression algorithms.
- **Processing complexity:** the recipient must inspect zip, verify the tag first, and then decompress within resource limits.

If a protocol allows zip, specify the exact algorithm, pre/post-decompression size limits, and acceptance conditions. For tokens containing sensitive data or adversary-controlled data, avoid compressing before encryption unless risks have been evaluated. RFC 8725 recommends against compressing plaintext before encrypting JWTs due to information leakage risks.

## 10. Key-Hinting Headers Do Not Create Trust

JOSE parameters such as kid, jku, jwk, x5u, and x5c assist in identifying or distributing key/certificate information. However, they do not establish trust sources on their own:

| Parameter | Purpose | Why Not Trust Blindly? |
| --- | --- | --- |
| kid | Hint to select a key in a key set | Sender-supplied identifier string; must look up within a trusted key set |
| jku | URL of a JWK Set | URL may be adversary-controlled; arbitrary fetching risks SSRF or injecting forged keys |
| jwk | Key embedded in header | Sender-supplied key does not prove ownership or relationship to issuer |
| x5u | URL to an X.509 certificate | Requires source restriction and certificate chain validation |
| x5c | Embedded certificate chain | Must verify chain, subject, purpose, and trust policy |

Secure workflow:

1. Determine the permitted issuer or recipient from trusted configuration.
2. Retrieve keys from the trust store or JWKS source configured for that specific party.
3. Use kid as a lookup hint strictly within the trusted source's scope.
4. Validate key type, algorithm, purpose, and key status.
5. Verify the signature or perform decryption.
6. After cryptographic verification, continue checking issuer, audience, expiration, and token type.

Do not automatically fetch arbitrary URLs from headers, do not use kid as a file path or URL, and do not treat embedded keys as trustworthy merely because they sit inside a syntactically valid token.

## 11. alg: none: Being Defined Does Not Mean It Should Be Accepted

RFC 7519 defines **Unsecured JWT** using JWS with alg: none, having three Compact segments with an empty signature:

```text
BASE64URL(Protected Header).BASE64URL(Claims Set).
```

This is a standard-defined case, but it lacks a signature/MAC to detect JWT-level tampering. It is unsuitable for ordinary authentication or authorization.

Key principles:

- Standard JWT profiles should reject none.
- Do not allow tokens to select algorithms outside an allowlist.
- Do not share the same processing path for signed tokens and unsigned tokens.
- If a specialized protocol requires cryptographically unprotected tokens, it must explicitly define independent protection, sender source, and trust boundaries.

The fact that a JOSE library supports none per the RFC does not obligate an application to accept it. The recipient's policy determines the permitted algorithm set.

## 12. How to Build a Secure JWT Profile

A **JWT profile** is a concrete set of rules agreed upon by issuer and recipient for issuing, transmitting, and verifying a JWT type. A profile constrains which JOSE features may be used.

A profile should specify:

1. **Serialization:** accept only JWS Compact, JWE Compact, or Nested JWT; reject JSON Serialization unless explicitly defined.
2. **Algorithms:** allowlist alg and enc; exclude none in ordinary flows.
3. **Keys:** trusted key sources, kid lookup rules, key types, purposes, and rotation procedures.
4. **Headers:** mandatory, optional, and prohibited parameters; crit handling; reject duplicate or ambiguous headers.
5. **Payload:** JWT Claims Set must be carried in the payload per standard serialization; do not treat b64: false or detached payloads as self-contained JWTs.
6. **Recipients and AAD:** if multiple recipients or custom AAD are needed, define it as a separate JWE JSON protocol rather than mislabeling it Compact JWT.
7. **Compression:** specify whether zip is allowed; by default, avoid compressing plaintext before encryption.
8. **Claims:** specify issuer, audience, expiration, token type, and mandatory claims.
9. **Errors:** reject malformed tokens, unsupported algorithms, unknown critical extensions, or failed cryptographic verification.
10. **Token separation:** each token type has its own profile and verification rules to prevent cross-JWT confusion.

Example of a simple profile for a signed access token:

```text
Serialization: JWS Compact
Allowed algorithms: PS256
Unsecured JWT: reject
Detached payload: reject
JWS b64=false: reject
Unprotected header: not applicable to Compact
Trusted keys: configured issuer JWKS
Required claims: iss, sub, aud, exp
Audience: exact API identifier
Token type: application-specific access-token profile
Unknown critical headers: reject
```

The example above is only an illustrative profile; actual algorithms and claims must fit the system, interoperability needs, and applicable cryptographic policies.

## 13. Decision Matrix: When to Use Which Feature?

| Need | Suitable Approach | Boundary to Remember |
| --- | --- | --- |
| Standard signed/MACed JWT | JWS Compact | Payload is readable; verify signature/MAC and claims |
| JWT needing confidentiality | JWE Compact | Single recipient; verify tag before using plaintext |
| Both confidentiality and issuer authentication | Nested JWT | Sign JWS first, encrypt JWE second; verify both layers |
| Multiple parties signing the same document | JWS General JSON | General JWS, not JWT Compact |
| Multiple parties receiving the same encrypted content | JWE General JSON | General JWE, not JWT Compact |
| Signing an out-of-band payload | Detached JWS | Do not automatically treat as self-contained claims JWT |
| Non-base64url payload in JWS | JWS b64: false per RFC 7797 | Prohibited in JWT |
| Additional AAD beyond protected header | JWE JSON Serialization | No separate aad field in JWE Compact JWT |
| Extending the JOSE Header | crit and matching profile | Recipient not understanding critical parameter must reject |
| Compressing before encryption | JWE zip, only when profile permits | Evaluate length leakage and decompression resources |

## 14. Pre-Acceptance Checklist for JWT

- [ ] Does the input match the exact serialization specified by the profile?
- [ ] Is JWS/JWE JSON Serialization being confused with JWT Compact?
- [ ] Is there a detached payload or b64: false? When processing JWTs, reject b64: false and do not treat out-of-band payloads as self-contained Claims Sets.
- [ ] Are there unprotected header parameters? Compact JWT has no such region.
- [ ] Is there a separate AAD field? JWE Compact JWT has no separate aad field.
- [ ] Is crit processed fully? Unknown critical parameters must be rejected.
- [ ] Are alg/enc on the allowlist and compatible with the key?
- [ ] Are kid, jku, jwk, x5u, and x5c bound to trusted key sources?
- [ ] Is zip permitted by the profile and have compression risks been assessed?
- [ ] Is alg: none rejected in ordinary authentication/authorization flows?
- [ ] Have signature/MAC or Authentication Tag been verified before using claims?
- [ ] Have iss, aud, exp, nbf, token type, and application permissions been checked?
- [ ] Is the token type separated from other token types?

## 15. Self-Check Questions

**Question 1.** Does a JWS JSON General object whose payload contains iss, sub, aud, and exp automatically qualify as an RFC 7519 JWT?

**Answer:** No. RFC 7519 JWTs are represented via JWS Compact or JWE Compact; JWS JSON General is a general JWS serialization.

**Question 2.** Can b64: false be used in a JWT if the library supports it?

**Answer:** No. RFC 7797 prohibits the unencoded payload option in JWTs.

**Question 3.** Does a Detached JWS carry its Claims Set inside the token?

**Answer:** No. The payload is transmitted out-of-band; this is a general JWS model and requires a dedicated profile if combined with claims-style data.

**Question 4.** Can a JWE Compact JWT have a separate aad field like JWE JSON?

**Answer:** No. JWE Compact's default AAD is the protected header segment; a supplementary AAD field belongs to JWE JSON Serialization.

**Question 5.** Why cannot jku or jwk be trusted by default?

**Answer:** Because header-supplied URLs or keys can be sender-controlled; key sources must be verified independently and bound to trusted issuers/recipients.

**Question 6.** Can crit be ignored if the signature is already valid?

**Answer:** No. The recipient must understand all critical parameters; if unsupported, reject.

**Question 7.** Should zip be enabled for all encrypted JWTs?

**Answer:** No. Evaluate length-based information leakage, supportability, and decompression limits; RFC 8725 recommends avoiding compressing plaintext before encrypting JWTs.

**Question 8.** Must every feature defined in JOSE be supported by every JWT processor?

**Answer:** No. A JWT profile must define the permitted set of serializations, headers, algorithms, and extensions; recipients reject features outside the profile.

## 16. Normative References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines JWT Claims Set and JWT serializations.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact/JSON Serialization, detached payload, and signing input.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact/JSON Serialization, recipients, AAD, and zip.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK, JWK Set, and key representation.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and related parameters.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): b64 extension and prohibition on using unencoded payloads in JWTs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): controls on algorithms, key sources, compression, distinguishing JWT types, and validating claims.

**Takeaway:** JOSE is a broader mechanism family than JWT. RFC 7519 JWTs use Compact Serialization; multiple signatures, multiple recipients, unprotected headers, detached payloads, b64: false, and JWE JSON's dedicated AAD belong to general JOSE capabilities or extensions with explicit boundaries. Choose an explicit JWT profile, allow only specified features, and reject any extension that is not understood or not permitted.
