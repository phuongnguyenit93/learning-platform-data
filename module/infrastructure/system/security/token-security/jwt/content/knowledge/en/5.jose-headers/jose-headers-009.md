# x5t and Certificate Thumbprints When Used by Application Profiles

## 1. What Is x5t?

The JOSE Header Parameter **x5t** is the thumbprint (fingerprint) of an X.509 certificate. This value is produced by computing SHA-1 over the certificate's DER data and Base64URL-encoding the digest. It allows a recipient to match the certificate used in a JWS or JWE object against a compact identifier in the header.

JOSE also defines **x5t#S256**, which uses SHA-256 instead of SHA-1. Both parameters identify a certificate by fingerprint, using different hash functions.

Example protected header:

~~~json
{
  "alg": "PS256",
  "x5t#S256": "<base64url-sha256-certificate-thumbprint>"
}
~~~

Illustrative values are not actual thumbprints.

Crucial point: x5t and x5t#S256 are **certificate identifiers**, not signatures, not public keys, and not standalone proof that a certificate is trusted. The recipient must still validate the certificate under its trust policy.

This lesson applies to JOSE/JWT security in general, independent of Java, Spring Security, or deployment platforms.

## 2. How Certificate Thumbprints Are Computed

The input for computing x5t/x5t#S256 is **the entire DER-encoded X.509 certificate**:

1. Obtain the X.509 certificate corresponding to the referenced key.
2. Encode the certificate into canonical DER bytes.
3. Compute SHA-1 for x5t or SHA-256 for x5t#S256.
4. Base64URL-encode the digest bytes per JOSE rules without '=' padding.

Conceptual expressions:

~~~text
x5t       = BASE64URL(SHA-1(DER(certificate)))
x5t#S256  = BASE64URL(SHA-256(DER(certificate)))
~~~

This is not a hash over:

- Raw PEM text, including BEGIN/END CERTIFICATE lines and newline characters.
- Only the public key or SubjectPublicKeyInfo (SPKI).
- JWK or JWKS JSON.
- An entire concatenated certificate chain file, unless a separate profile defines otherwise.

If the certificate source is PEM, parse the PEM and extract the corresponding DER certificate before hashing. Hashing PEM text directly produces a different thumbprint from what JOSE specifies.

### Pseudocode Example

~~~text
function certificateThumbprint(certificate, hashAlgorithm):
    derBytes = encodeCertificateAsDer(certificate)
    digest = hash(hashAlgorithm, derBytes)
    return base64urlEncodeWithoutPadding(digest)

sha1Thumbprint = certificateThumbprint(cert, "SHA-1")
sha256Thumbprint = certificateThumbprint(cert, "SHA-256")
~~~

This is an algorithmic description, not a specific library API. The Base64URL encoder must follow JOSE rules; never substitute standard Base64 with '+'/'/' characters and padding.

## 3. Distinguishing x5t and x5t#S256

| Parameter | Hash Function | Input | Output |
| --- | --- | --- | --- |
| x5t | SHA-1 | DER of one X.509 certificate | Base64URL of SHA-1 digest |
| x5t#S256 | SHA-256 | DER of one X.509 certificate | Base64URL of SHA-256 digest |

### Why Do Both Exist?

x5t was defined in the original JOSE RFCs to aid certificate identification. SHA-1 is no longer suitable where strong collision resistance is needed. For new designs, prefer x5t#S256 whenever supported by participating parties.

x5t may still appear for compatibility with legacy systems or older profiles. If supporting it is necessary, restrict its scope and never treat it as strong cryptographic proof to establish trust or grant authorization.

Do not confuse using SHA-1 for certificate thumbprints with using SHA-1 as a digital signature algorithm. The two operations serve different purposes, yet SHA-1 collision risks still make x5t unsuitable as a sole security basis in new systems.

## 4. x5t Identifies a Certificate, Not a Public Key Alone

This is a critical distinction between a certificate thumbprint and a JWK thumbprint:

| Value | Object Identified | How It Is Computed |
| --- | --- | --- |
| x5t | A specific X.509 certificate | SHA-1 over DER certificate |
| x5t#S256 | A specific X.509 certificate | SHA-256 over DER certificate |
| JWK Thumbprint | Required JWK key members | Canonicalize JWK member set per RFC 7638 and hash |
| SPKI fingerprint | SubjectPublicKeyInfo representation of public key | Hash SPKI DER bytes per system convention |

A single public key can be issued across multiple certificates. For example, an issuer reissues a certificate with a different serial number, validity period, issuing CA, or extensions while keeping the same public key. Because x5t hashes the entire DER certificate, the thumbprint changes even when the public key stays the same.

Conversely, the exact same DER certificate always yields the exact same thumbprint under the same hash function. Therefore:

- Use x5t/x5t#S256 to identify **the exact certificate**.
- Use a JWK thumbprint or SPKI fingerprint when the goal is identifying public key material in its respective format.
- Never substitute one fingerprint type for another unless explicitly defined by the profile.

## 5. Role of x5t in JWS

In JWS, x5t or x5t#S256 can help the recipient identify the certificate containing the public key corresponding to the private key that signed the JWS.

Example:

~~~json
{
  "alg": "PS256",
  "kid": "issuer-signing-2026-02",
  "x5t#S256": "<certificate-thumbprint>",
  "typ": "JWT"
}
~~~

The verifier can use the thumbprint to look up a certificate in a configured certificate store, or match against a certificate supplied via x5c/x5u. After locating it, the verifier must continue checking:

1. The thumbprint exactly matches the parsed DER certificate.
2. The certificate chains via PKIX to a configured trust anchor.
3. The certificate identity is authorized to sign tokens for the issuer being processed.
4. Key Usage, Extended Key Usage, validity window, revocation status, and algorithm are appropriate.
5. The JWS signature is actually valid under the public key in the certificate.
6. JWT claims such as iss, aud, exp, nbf, and typ satisfy the profile.

A matching thumbprint only confirms that the recipient found the certificate matching that fingerprint. It does not prove the certificate was issued by a trusted CA or that its subject is authorized to sign tokens for the issuer.

## 6. Role of x5t in JWE

In JWE, x5t/x5t#S256 relates to the certificate holding the public key used in the key management operation, typically the recipient's certificate. It helps the recipient identify the certificate or key associated with the JWE object.

Example:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "x5t#S256": "<recipient-certificate-thumbprint>"
}
~~~

The recipient can use the thumbprint to locate the certificate and identify the matching private key in its governed keystore. However:

- Never select a private key merely because a token supplies an arbitrary thumbprint.
- Match against the list of permitted recipient keys and the right context/tenant.
- Validate key type, key management algorithm, intended use, and key status.
- Successful JWE tag authentication and decryption still do not prove sender identity.

If plaintext requires proof of issuer, the protocol must use a JWS signature nested inside the JWE or another origin authentication mechanism.

## 7. Combining x5t with x5c, x5u, and kid

JOSE parameters can complement one another:

| Parameter | Role |
| --- | --- |
| x5c | Directly carries an X.509 certificate chain in Base64 DER |
| x5u | URI reference to a PEM certificate chain resource |
| x5t | SHA-1 fingerprint of a DER certificate |
| x5t#S256 | SHA-256 fingerprint of a DER certificate |
| kid | Key identifier per key set convention |

Example header containing both x5c and x5t#S256:

~~~json
{
  "alg": "PS256",
  "x5c": [
    "<base64-DER-leaf-certificate>",
    "<base64-DER-intermediate-certificate>"
  ],
  "x5t#S256": "<sha256-thumbprint-of-leaf-certificate>"
}
~~~

In this example, the thumbprint must be computed over the DER of the leaf certificate at the head of the x5c array, which contains the public key matching the JWS signing key.

If a profile permits multiple certificate sources to appear together, it must specify how to reconcile them. A safe approach is to compute the thumbprint over the certificate obtained from x5c/x5u and compare it against x5t/x5t#S256; if they disagree, reject. Never silently prefer one source and ignore a conflict in the other.

### x5t Does Not Replace kid

x5t is a certificate fingerprint, whereas kid is an identifier defined by issuer convention. An issuer may use kid to manage keys across rotations and use x5t#S256 to confirm the exact corresponding certificate. Do not assume kid always contains a thumbprint or is derived from a certificate.

## 8. x5t Is Not a Trust Anchor

A thumbprint value can be computed from a self-signed or attacker-generated certificate. If an application checks only that the thumbprint matches a certificate inside the token and then accepts the token, an attacker can still craft their own certificate and signature.

For x5t to participate in a trust decision, the expected value must come from an independent trusted source, such as:

- Administratively governed certificate thumbprint pinning configuration.
- Verified issuer metadata linked to a specific certificate.
- A certificate store/JWKS bound to the issuer and distributed over a trusted channel.
- An out-of-band certificate registration workflow that verified subject identity.

Even when a thumbprint is pinned, profile conditions such as certificate validity window, intended usage, revocation, and algorithm must still be checked. Pinning does not replace the full certificate validation process.

## 9. SHA-1 and x5t Collision Risks

SHA-1 has known collision attacks. Given two intentionally crafted distinct inputs, an attacker can work toward producing the same digest. Because x5t applies SHA-1 to DER certificates, x5t should not be used as the sole basis to decide whether a new certificate is equivalent to a trusted certificate.

Principles:

1. Prefer x5t#S256 for new profiles.
2. If x5t must be supported for compatibility, combine it with PKIX validation and identity mapping; never use a SHA-1 thumbprint as the sole trust anchor.
3. Never let a token declare x5t and simultaneously supply the corresponding certificate to establish trust.
4. When a profile supports both x5t and x5t#S256, specify which parameter takes precedence and how to handle mismatches when both appear.
5. Never downgrade from x5t#S256 to x5t simply because the SHA-256 value is missing or mismatched.

SHA-256 is widely used today for certificate fingerprints. Still, even x5t#S256 is just a fingerprint; a sender-supplied value proves neither ownership nor identity.

## 10. Protecting Thumbprints in the JOSE Header

x5t and x5t#S256 are key/certificate-identification information. If an application uses them to choose a certificate, key, or trust decision, ensure the header parameter is integrity-protected per JOSE rules.

- In JWS Compact, the protected header is part of the signing input.
- In JWE Compact, the protected header is authenticated as part of AAD.
- In JSON Serialization, examine protected and unprotected headers explicitly. Do not use a thumbprint in an unprotected header to alter trust decisions if that value is unprotected per profile.

Integrity protection only prevents modification after token creation. It does not prove the token creator holds a trusted identity. An attacker can still craft a header, thumbprint, and signature using their own key.

## 11. Certificate Rotation and Thumbprints

When an issuer reissues a certificate, x5t and x5t#S256 change if the DER certificate changes, even if the public key stays identical. Therefore, rollover procedures must distinguish key replacement from certificate reissuance.

Example:

~~~mermaid
flowchart TD
    A["Issuer using certificate-old / thumbprint-old"] --> B["Issue certificate-new"]
    B --> C["Compute new thumbprint over DER certificate"]
    C --> D["Register/publish certificate-new and thumbprint-new via trusted channel"]
    D --> E["Verifiers update trust mapping/cache"]
    E --> F["Issuer begins using certificate-new"]
    F --> G["Retain certificate-old while old tokens remain valid"]
    G --> H["Old token lifetime and buffer expire"]
    H --> I["Remove certificate-old per policy"]
~~~

The procedure should include:

1. Generate or issue the new certificate and verify chain/identity before use.
2. Compute x5t#S256 from the new DER certificate.
3. Update metadata, pinset, or trust mapping via a trusted administrative channel.
4. Give verifiers time to refresh caches before the issuer issues new tokens with that certificate.
5. Retain the old certificate while still-valid tokens need verification, unless an emergency revocation occurs.
6. Remove the old pin/certificate once old tokens expire and operational buffers finish.

If a new certificate retains the same public key, JWK thumbprints or SPKI fingerprints may remain unchanged while certificate thumbprints change. If both key and certificate change, update both key and thumbprint mappings.

## 12. Verification Flow for x5t/x5t#S256

Suppose an API receives a JWS and the profile requires x5t#S256 to match a leaf certificate pinned for the issuer:

1. Select issuer/profile from trusted configuration, not from a token-declared thumbprint.
2. Parse the JOSE Header strictly and check that the algorithm is in the allowlist.
3. Obtain the certificate from a configured store or profile-allowed x5c/x5u.
4. Parse the certificate and extract the leaf certificate's DER bytes.
5. Compute SHA-256 over DER bytes and Base64URL-encode without padding.
6. Compare against x5t#S256 in the protected header and the configured pinned/trust-mapped value.
7. Verify PKIX chain, issuer identity, validity, revocation, Key Usage/EKU, and key algorithm.
8. Verify the JWS signature using the leaf certificate's public key.
9. Validate iss, aud, exp, nbf, typ, and profile claims.
10. Accept the token only when all conditions pass.

~~~mermaid
flowchart TD
    A["Receive JWS"] --> B["Select trusted issuer/profile"]
    B --> C["Parse protected header"]
    C --> D["Obtain certificate from allowed source"]
    D --> E["Parse certificate and extract DER"]
    E --> F["Compute SHA-256 and Base64URL"]
    F --> G{"Matches x5t#S256 and configured pin?"}
    G -- No --> X["Reject"]
    G -- Yes --> H["Verify PKIX, identity, and key usage"]
    H --> I{"Certificate valid?"}
    I -- No --> X
    I -- Yes --> J["Verify JWS signature"]
    J --> K{"Signature valid?"}
    K -- No --> X
    K -- Yes --> L["Validate claims and token profile"]
    L --> M{"Claims valid?"}
    M -- No --> X
    M -- Yes --> N["Accept"]
~~~

Pseudocode:

~~~text
function verifyCertificateBoundJws(token, policy):
    jws = parseJwsStrictlyWithLimits(token)
    header = jws.protectedHeader

    require header.alg in policy.allowedAlgorithms
    require header.x5tS256 exists

    certificate = selectCertificateFromTrustedSource(header, policy)
    der = encodeCertificateAsDer(certificate)
    calculated = base64urlEncodeWithoutPadding(SHA256(der))

    require safeEquality(calculated, header.x5tS256)
    require safeEquality(calculated, policy.pinnedThumbprint)
    require validatePkixAndCertificateIdentity(certificate, policy)
    require keyUsageAllows(certificate, "digitalSignature")

    claims = verifyJwsSignature(jws, certificate.publicKey, [policy.allowedAlgorithm])
    require signatureVerificationSucceeded
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require timeClaimsAreValid(claims)
    return claims
~~~

This is pseudocode for a profile requiring x5t#S256. Another profile may not require thumbprints or may use x5t for compatibility; policy must explicitly specify the fingerprint algorithm and trusted certificate source.

## 13. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Computing thumbprint over PEM text | Value differs from JOSE thumbprint | Parse PEM and hash the DER certificate |
| Computing over public key/JWK instead of certificate | Confusing certificate thumbprint with key thumbprint | Use the exact DER input of the certificate |
| Comparing only x5t and trusting the certificate | Self-signed or non-issuer certificates may be accepted | Verify trust anchor, identity, and purpose |
| Using SHA-1 x5t as sole trust anchor | SHA-1 collision risks affect trust decisions | Prefer x5t#S256 and validate certificates independently |
| Treating x5t#S256 as proof of issuer | A fingerprint does not authenticate subject or signing authority | Bind certificate to issuer via trust configuration |
| Failing to distinguish x5t from JWK thumbprint | Comparing wrong data or using wrong algorithm | Clearly define the object being identified |
| Failing to update pins on certificate reissuance | Valid tokens using the new certificate get rejected | Maintain a certificate rollover procedure |
| Reusing old pins after certificate revocation | Disallowed certificates may remain trusted | Update revocations/pinsets and caches urgently |
| Using unprotected thumbprint for key selection | Value can be altered outside cryptographic protection | Require integrity protection per profile |
| Accepting when x5c and x5t conflict | Header points to a different certificate than the one supplied | Match fingerprint against actual certificate; reject on mismatch |

## 14. Test Suite

Suppose an API accepts only PS256 JWS from a configured issuer and the profile requires x5t#S256 matching a pinned leaf certificate.

| Case | Expected Result |
| --- | --- |
| x5t#S256 computed properly over leaf DER, trusted certificate, valid signature and claims | **Accept** |
| x5t#S256 computed over PEM text instead of DER | **Reject** |
| x5t#S256 computed over JWK/SPKI instead of certificate | **Reject** |
| Thumbprint mismatches certificate in x5c | **Reject** |
| Thumbprint matches certificate, but certificate chain fails to reach trust anchor | **Reject** |
| Thumbprint matches, yet SAN/identity does not belong to expected issuer | **Reject** |
| Certificate expired or revoked per policy | **Reject** |
| Certificate disallows digitalSignature per profile | **Reject** |
| Valid x5t#S256 but invalid JWS signature | **Reject** |
| Valid SHA-1 x5t, yet profile permits only x5t#S256 | **Reject** |
| Wrong x5t#S256 even though SHA-1 x5t matches | **Reject**, no downgrade |
| x5c and x5t#S256 refer to two different certificates | **Reject** |
| New certificate with same public key but changed DER and unupdated pin | **Reject** until rollover is governed |
| New certificate pinned via trusted channel, valid chain/claims/signature | **Accept** |
| JWE thumbprint matches recipient certificate, yet app needs sender authentication | Do not treat as sender proof; require origin authentication |

## 15. Key Takeaways

- x5t is Base64URL(SHA-1(DER certificate)); x5t#S256 is Base64URL(SHA-256(DER certificate)).
- The input is the full DER certificate, not PEM text, JWK JSON, SPKI, or an entire chain.
- x5t/x5t#S256 identifies one specific certificate; certificate reissuance can change thumbprints even when the public key stays the same.
- x5t#S256 should be preferred for new profiles; x5t should be kept only when needed for compatibility and never as a sole basis of trust.
- A matching thumbprint does not replace PKIX path validation, issuer identity binding, Key Usage/EKU, revocation, or signature verification.
- In JWS, thumbprints relate to the certificate holding the signing public key; in JWE, they typically relate to the recipient public key certificate.
- If a profile uses thumbprints for key selection or trust decisions, integrity-protect the header parameter per JOSE rules.
- Rollover management must update pins/trust mappings before issuing tokens with the new certificate and retain the old certificate across the token lifetime.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS), Sections 4.1.7 and 4.1.8](https://www.rfc-editor.org/rfc/rfc7515): x5t and x5t#S256 in JWS.
- [RFC 7516 — JSON Web Encryption (JWE), Sections 4.1.9 and 4.1.10](https://www.rfc-editor.org/rfc/rfc7516): x5t and x5t#S256 in JWE.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key metadata.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): distinguishing JWK fingerprints from certificate thumbprints.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 certificates and PKIX chain validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification by issuer, algorithm, key, and context.
