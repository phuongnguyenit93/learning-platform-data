# Protected and Unprotected Headers in JOSE

## 1. Why Does JOSE Split Headers?

In JOSE (*JSON Object Signing and Encryption*), the **JOSE Header** contains parameters describing how a message is signed, verified, encrypted, decrypted, or interpreted. For example, **alg** indicates the signature/MAC algorithm or key management algorithm; **enc** indicates the content encryption algorithm; **kid** assists in key selection; **typ** and **cty** describe the object or content type.

In module **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)**, this knowledge applies to JOSE/JWT standards in general: how headers are protected in JWS and JWE, how serializations represent headers, and how recipients verify them. This is protocol-level security knowledge, independent of any specific programming language or framework.

Not every header parameter carries the same security requirement. Some parameters directly govern how verification or decryption operates and therefore must be bound to integrity-protected data. Other parameters carry only auxiliary metadata and can be placed in an unprotected area.

JOSE therefore distinguishes:

- **Protected Header:** parameters included in the JWS signing/MAC input or the JWE authenticated data.
- **Unprotected Header:** parameters transmitted alongside the message that are not included in the signature/MAC input or content-protecting AAD.

This split appears explicitly in the JSON Serialization forms of JWS/JWE. In Compact Serialization, the entire JOSE Header is protected; there is no separate unprotected region.

Key point to remember: **protected means cryptographically bound for integrity, not kept confidential**. A protected header can still be read by base64url decoding. Conversely, unprotected provides no guarantee that the transmitted value remains unmodified.

## 2. Where Are Headers Represented?

JOSE supports multiple serializations. Header placement depends on the serialization and the signature/recipient structure.

| Serialization | Protected Header | Unprotected Header |
| --- | --- | --- |
| **JWS Compact** | Single protected header, encoded in the first segment | None |
| **JWS JSON General** | Per-entry **protected** field inside each **signatures** element | **header** field inside each signature element |
| **JWS JSON Flattened** | Top-level **protected** field | Top-level **header** field |
| **JWE Compact** | Single protected header, encoded in the first segment | None |
| **JWE JSON General** | Shared top-level **protected** field | Shared **unprotected** and per-recipient **header** |
| **JWE JSON Flattened** | Top-level **protected** field | Shared **unprotected** and single-recipient **header** |

### 2.1. JWS JSON: Each Signature Has Two Header Regions

In JWS JSON Serialization, a signature can be represented as follows:

§§§json
{
  "payload": "<payload-base64url>",
  "signatures": [
    {
      "protected": "<protected-header-base64url>",
      "header": {
        "kid": "key-signing-A"
      },
      "signature": "<signature-base64url>"
    }
  ]
}
§§§

- **protected** is the UTF-8 then base64url-encoded JSON Header.
- **header** is the unprotected header represented directly as JSON.
- **signature** is the signature/MAC corresponding to the protected header and payload.

In General Serialization, each **signatures** element can have its own protected header and unprotected header. The payload is shared, but the signing input is constructed individually for each signature.

### 2.2. JWE JSON: Shared Headers and Per-Recipient Headers

JWE JSON Serialization adds a shared unprotected region:

§§§json
{
  "protected": "<protected-header-base64url>",
  "unprotected": {
    "typ": "application/example"
  },
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "recipient-A"
      },
      "encrypted_key": "<encrypted-cek>"
    }
  ],
  "iv": "<iv>",
  "ciphertext": "<ciphertext>",
  "tag": "<authentication-tag>"
}
§§§

- **protected** contains shared integrity-protected parameters for the JWE.
- **unprotected** contains unprotected parameters shared across the entire JWE.
- **header** inside each recipient contains unprotected parameters specific to that recipient.

In Flattened JWE JSON Serialization, recipient fields such as **header** and **encrypted_key** sit at the top level instead of inside a **recipients** array.

## 3. How Is the Protected Header Protected?

The Protected Header is not protected by secret encryption. It is **included in the input to the signature/MAC or authenticated encryption operation**, so any modification to the header causes cryptographic verification to fail.

### 3.1. For JWS

In standard JWS, the signing input is constructed from the protected header and payload:

§§§text
protectedSegment = BASE64URL(UTF8(JWS Protected Header))
payloadSegment   = BASE64URL(JWS Payload)

signingInput = ASCII(protectedSegment + "." + payloadSegment)

signatureOrMAC = SIGN_OR_MAC(alg, key, signingInput)
§§§

Because the protected header is part of the signing input, modifying **alg**, **typ**, **cty**, **crit**, or another protected parameter invalidates the signature/MAC, unless the modifier can produce a valid signature/MAC with an appropriate key.

In JWS JSON, **header** (the unprotected header) is not included in the signing input. Modifying that region does not cause signature verification to fail. Consequently, authorization-critical or trust-policy data must never be placed in the unprotected header and treated as protected by the JWS signature.

### 3.2. For JWE

In JWE, the protected header is part of the default Additional Authenticated Data (AAD):

§§§text
protectedSegment = BASE64URL(UTF8(JWE Protected Header))

JWE Compact:
  AAD = ASCII(protectedSegment)

JWE JSON, when the aad field is present:
  AAD = ASCII(protectedSegment + "." + BASE64URL(JWE AAD))
§§§

The authenticated encryption algorithm uses AAD when generating the Authentication Tag. Upon decryption, the recipient recomputes AAD and checks the tag. If the protected header was modified, the tag will no longer match.

In JWE JSON, **unprotected** and per-recipient **header** are not included in the default AAD. Thus, they receive no integrity guarantee from the ciphertext's Authentication Tag. Special care is needed for parameters controlling key management and recipient selection residing in these regions.

### 3.3. Comparison of Protection Mechanisms

| Property | JWS Protected Header | JWE Protected Header | Unprotected Header |
| --- | --- | --- | --- |
| Included in cryptographic input | Signing input | AAD | No |
| Tampering detected? | Yes, on signature/MAC verification | Yes, on Authentication Tag verification | Not guaranteed by this JWS/JWE mechanism |
| Kept confidential? | No | No | No |
| Can contain parameters affecting verification? | Yes, this is the proper location | Yes, this is the proper location | Must not be relied upon for security decisions |

## 4. Merged JOSE Header and Parameter Name Rules

In JSON Serialization, processors typically merge header regions to obtain the complete JOSE Header.

- **JWS JSON:** merge the protected header with the unprotected header of the signature under consideration.
- **JWE JSON:** merge the protected header, shared unprotected header, and per-recipient unprotected header of the recipient under consideration.

Merging combines parameters with distinct names. **There is no precedence rule such as "protected wins over unprotected" or "later region overrides earlier region".** If the same parameter name appears in multiple regions of the same JOSE Header, the object must be rejected.

Invalid example:

§§§json
{
  "protected": "<base64url-of-{alg:PS256}>",
  "header": {
    "alg": "HS256",
    "kid": "key-A"
  },
  "signature": "<signature>"
}
§§§

The name **alg** appears in both the protected and unprotected headers. The recipient must not pick one of the two values, because different processing components could interpret the message differently.

For JWE JSON, the same rule applies across:

1. Protected Header.
2. Shared Unprotected Header.
3. Per-Recipient Unprotected Header of the recipient being processed.

If a parameter name is duplicated across any of these three regions, the JWE must be rejected. This rule prevents algorithms, key identifiers, or other parameters from being interpreted inconsistently across parsers, cryptographic libraries, and business logic layers.

A secure parser should:

- Reject duplicate JSON member names within any single JSON object.
- Reject duplicate JOSE parameter names across header regions.
- Validate parameter types and values per the respective specification.
- Never silently overwrite or pick a value when conflicts occur.

## 5. Which Parameters Should Be Placed in the Protected Header?

Exact placement must follow the RFC for the parameter and protocol in use. Practical rule: **any parameter affecting verification, decryption, content interpretation, or trust decisions should be integrity-protected or bound by independent trust policy.**

| Parameter | Meaning | Placement / Handling Recommendation |
| --- | --- | --- |
| **alg** in JWS | Signature/MAC algorithm | Place in Protected Header; recipient must still enforce allowlist and key compatibility |
| **alg** in JWE | CEK management/establishment algorithm | In JWE JSON, may be per-recipient; if in unprotected region, must be tightly bound to recipient config and trusted keys |
| **enc** in JWE | Content encryption algorithm | Place in Protected Header; a multi-recipient JWE shares one **enc** |
| **crit** | Extension parameters that must be understood | Must reside in Protected Header |
| **b64** in JWS (RFC 7797) | Indicates whether payload is base64url-encoded | Must be protected and listed in **crit** when using the extension |
| **zip** in JWE | Plaintext compression algorithm before encryption | Must be protected in Protected Header |
| **typ**, **cty** | Object/content type | Should be protected when they influence routing, classification, or processing policy |
| **kid** | Key identifier hint | May appear in structurally appropriate regions; always treat as lookup hint, never a trust source |
| **jku**, **x5u** | References to key/certificate sources | Do not blindly trust URLs; bind fetch sources to trusted config and protect against SSRF |
| **x5c**, **jwk** | Embedded certificates or keys | Embedded material is not self-trustworthy; must verify certificate chain / key source policy |

Note: JWE JSON allows certain per-recipient key-management parameters to be placed in the per-recipient header. This is a format feature and does not mean those parameters are protected by the content's Authentication Tag. The system must bind recipients, algorithms, keys, and key sources through explicit trust policy.

## 6. The crit Parameter: Extensions That Must Be Understood

**crit** (*Critical*) is an array of extension header parameter names that the recipient is required to understand and process correctly. It prevents a recipient from silently ignoring a parameter that could alter the security semantics of the message.

Illustrative example:

§§§json
{
  "alg": "PS256",
  "crit": ["example-mode"],
  "example-mode": "strict"
}
§§§

If **example-mode** is declared critical:

1. The **crit** parameter must be in the Protected Header.
2. The listed parameter must actually be present in the same JOSE Header.
3. The recipient must know and properly execute the parameter's semantics.
4. If the critical parameter is not understood or supported, the recipient must reject the message.

**crit** must not be ignored merely because the signature/MAC or Authentication Tag is valid. Cryptographic integrity does not equate to understanding the semantics of every extension.

For JWS using the unencoded payload option per RFC 7797, **b64** must be treated as a critical parameter and integrity-protected. JWT must not use this **b64: false** option.

## 7. kid and Key Sources: Headers Do Not Replace the Trust Store

**kid** (*Key ID*) is an identifier value that helps the recipient select the appropriate key from a known key set. Example:

§§§json
{
  "alg": "ES256",
  "kid": "issuer-signing-2026-01"
}
§§§

Even when **kid** is in the Protected Header and covered by the signature, it only proves that the signer put that string into the header. It **does not prove that the key with that identifier belongs to the issuer trusted by the application**.

Secure key selection process:

1. Identify the allowed issuer/partner or context from the application's trusted configuration.
2. Retrieve the key set from the source configured as trusted for that issuer/partner.
3. Use **kid** as a lookup hint strictly within that key set, not globally.
4. Verify key type, intended use, allowed algorithm, and key lifetime/status if applicable.
5. Verify the signature or perform decryption with the matching key.
6. Only after verification succeeds should claims/content be accepted per policy.

Do not fetch keys from arbitrary URLs in **jku**/**x5u**, do not accept embedded keys in **jwk** or **x5c** without independent verification, and do not use an unvalidated **kid** as a file path, unbounded query, or URL.

## 8. Example: Same Message, Two Header Protection Levels

### 8.1. JWS JSON with Protected and Unprotected Headers

§§§json
{
  "payload": "<payload-base64url>",
  "protected": "<base64url-of-{alg:ES256,typ:JWT}>",
  "header": {
    "kid": "issuer-key-01",
    "comment": "key rotation batch 3"
  },
  "signature": "<signature-base64url>"
}
§§§

In the example:

- **alg** and **typ** are in the protected header, so they are bound to the signature.
- **kid** is in the unprotected header, so it is not covered by the signature; if used for lookup, it is only a hint and the resolved key must come from a trusted source.
- **comment** is auxiliary metadata; never use it to make authorization or policy decisions.

If **comment** or **kid** in the unprotected header is modified, the signature can still verify successfully because the signing input excludes that region. If the protected header or payload is changed, verification must fail.

### 8.2. JWE JSON with Three Header Regions

§§§json
{
  "protected": "<base64url-of-{enc:A256GCM,cty:JWT}>",
  "unprotected": {
    "typ": "application/example"
  },
  "recipients": [
    {
      "header": {
        "alg": "RSA-OAEP-256",
        "kid": "recipient-key-01"
      },
      "encrypted_key": "<encrypted-cek>"
    }
  ],
  "iv": "<iv>",
  "ciphertext": "<ciphertext>",
  "tag": "<tag>"
}
§§§

In the example:

- **enc** and **cty** are in the protected header and bound to the tag.
- **typ** in the shared unprotected header is not protected.
- **alg** and **kid** in the recipient's header are not protected by the ciphertext's tag; the application must check them against trusted recipient/key configuration.
- **encrypted_key** corresponds to the respective recipient; it must not be swapped with a value meant for another recipient.

If an intermediary alters **typ** in the shared unprotected header, the tag can still be valid. Thus, do not rely on this field as the sole basis for classifying sensitive messages.

## 9. Common Security Mistakes

### 9.1. Confusing protected with encrypted

Protected Headers are typically only base64url-encoded for representation. Anyone with the token can read the header contents. Integrity protection is not content confidentiality.

**Remediation:** do not put passwords, secret keys, or sensitive data into headers. If secrecy is needed, use appropriate encryption for the data.

### 9.2. Placing policy-deciding parameters in the unprotected header

If an application relies on **alg**, token type, issuer, or roles taken from an unprotected region, an attacker can alter those values without failing signature/tag checks.

**Remediation:** place security-affecting parameters in the protected header when appropriate; also enforce algorithm allowlists, issuer/recipient configuration, and independent context checks.

### 9.3. Overwriting during header merging

A parser might inadvertently allow the same parameter name in both protected and unprotected headers and silently pick one value. Different components could then make conflicting decisions.

**Remediation:** reject duplicate parameter names; do not apply region override or precedence rules.

### 9.4. Ignoring crit

An application might verify the signature/tag while ignoring an extension parameter that alters message semantics. As a result, the message is accepted while the recipient misinterprets how to handle it.

**Remediation:** accept only known, fully supported critical parameters; if any is not understood, reject.

### 9.5. Trusting kid, jku, x5u, or embedded keys

Headers are sender-supplied input. Fetching keys from arbitrary URLs can cause SSRF or introduce adversary-controlled keys into verification.

**Remediation:** restrict key sources via trusted configuration, verify certificates/keys, and bind keys to issuers or recipients.

### 9.6. Assuming the JWE tag protects all JSON headers

The Authentication Tag protects the protected header and ciphertext along with AAD per JWE rules. Shared unprotected headers and per-recipient unprotected headers are not automatically protected by the tag.

**Remediation:** do not use unprotected regions as a security basis without an independent binding mechanism.

### 9.7. Parser discrepancies

Duplicate JSON member names, wrong data types, duplicate header parameter names, or malformed fields can cause different libraries to interpret the same message differently.

**Remediation:** parse strictly, reject ambiguous structures, enforce size limits, and validate every field per the RFCs.

## 10. Design and Verification Checklist

- [ ] Identify which serialization is being processed: JWS/JWE Compact or JSON General/Flattened.
- [ ] Treat only the Protected Header as bound by the JWS signature/MAC or JWE AAD.
- [ ] Do not confuse base64url with secret encryption.
- [ ] Reject duplicate JSON member names and duplicate JOSE Header names across regions.
- [ ] Handle **crit** per standard; reject unsupported critical parameters.
- [ ] Validate **alg** and **enc** against an allowlist; bind algorithms to keys and purposes.
- [ ] Do not rely on unprotected headers to determine permissions, issuer, or trust policy.
- [ ] Treat **kid** strictly as a lookup hint within trusted key sources.
- [ ] Do not fetch keys from arbitrary **jku**/**x5u** URLs or trust unverified embedded keys.
- [ ] For JWE, reconstruct AAD accurately and use plaintext only after the Authentication Tag validates.
- [ ] For JWS, verify over the signing input constructed from the original protected header and payload.
- [ ] Validate issuer, audience, timestamps, token type, and application rules after cryptographic verification.

## 11. Self-Check Questions

**Question 1.** Is the Protected Header kept confidential?

**Answer:** No. It is integrity-protected by a signature/MAC or AAD, but is usually readable after base64url decoding.

**Question 2.** Does altering the unprotected header cause the JWS signature or JWE authentication tag to fail?

**Answer:** Not necessarily. The unprotected header is not included in the signing input or default AAD.

**Question 3.** When the same parameter name appears in both protected and unprotected headers, which value should the recipient prefer?

**Answer:** Neither; objects with duplicate parameter names across header regions must be rejected.

**Question 4.** What is **crit** used for and where must it be placed?

**Answer:** **crit** lists extension parameters the recipient must understand; it must be placed in the Protected Header. If a critical parameter is not understood, reject.

**Question 5.** Does a **kid** protected inside the Protected Header prove the key belongs to the issuer?

**Answer:** No. It only proves the signer placed that **kid** value into the message; the key source must still come from trusted configuration.

**Question 6.** Why can JWE JSON have **alg** inside each recipient's header?

**Answer:** Because each recipient can use its own CEK management method. However, the per-recipient unprotected header is not protected by the ciphertext's Authentication Tag, so the application must bind algorithms and keys to trusted recipient configuration.

## 12. Normative References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected/unprotected headers, JWS JSON Serialization, signing input, and **crit**.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): protected/shared/per-recipient headers, AAD, JWE JSON Serialization, and header merging rules.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation, **kid**, and JWK Set.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature/MAC, key management, and content encryption algorithms.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): **b64** parameter, unencoded payload, and critical requirements.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): controls on algorithms, keys, JWT types, and trust contexts.

**Takeaway:** Protected Headers are bound to the JWS signature/MAC or JWE AAD; unprotected headers receive no integrity guarantee from that mechanism. JSON Serialization can split headers per signature or per recipient, but regions must not overlap in parameter names. Protect parameters that govern verification/decryption, enforce **crit** strictly, and always select keys from trusted sources.
