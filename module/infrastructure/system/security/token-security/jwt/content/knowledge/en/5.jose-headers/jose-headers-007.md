# JWK in the JOSE Header and the Risk of Trusting Sender-Supplied Embedded Keys

## 1. What Is a JWK in the JOSE Header?

A JSON Web Key (JWK) is a JSON structure representing a cryptographic key along with related metadata such as key type, intended use, and algorithm. The JOSE Header Parameter **jwk** allows embedding a JWK directly into the header of a JWS or JWE.

Per RFC 7515, **jwk in a JWS represents the public key corresponding to the key used to sign the JWS**. Per RFC 7516, **jwk in a JWE represents the recipient's public key to which the JWE was encrypted**, helping the recipient identify the private key needed for decryption.

JWS example:

~~~json
{
  "alg": "ES256",
  "typ": "JWT",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x-coordinate>",
    "y": "<public-y-coordinate>"
  }
}
~~~

JWE example:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "jwk": {
    "kty": "RSA",
    "n": "<recipient-public-modulus>",
    "e": "AQAB"
  }
}
~~~

The values in these examples are placeholders, not usable keys.

An embedded JWK in the header is an optional parameter. It helps carry key information alongside the JOSE object, but **does not by itself prove that the key belongs to a specific issuer, user, organization, or recipient**. This is the most critical point when handling keys embedded by the sender inside the token itself.

## 2. Distinguishing a Valid JWK from a Trusted Key

A JWK may contain complete mathematical parameters enabling a library to import the key and perform cryptographic operations. That only answers the question:

> Is this key well-formed and usable with the specified algorithm?

It does not answer:

> Who owns this key, who registered it, and why should the application trust data protected by this key?

For example, a valid RSA public JWK may contain kty, n, and e. A library can import that key and successfully verify an RSA signature. However, anyone can generate an RSA key pair, publish the public part in a JWK, and sign data with their private part.

Therefore, distinguish carefully:

| Concept | What It Proves |
| --- | --- |
| Syntactically valid JWK | Key data conforms to the JWK format |
| Algorithm-compatible key | Key type and parameters can be used with the expected algorithm |
| Signature verifies using embedded JWK | The signer had access to the private key matching the embedded public key |
| Key belongs to a trusted issuer | Requires an origin and issuer-binding mechanism independent of token claims |

A valid signature under a key carried by the token itself confirms only **cryptographic consistency between the signature and that key**. It does not verify the issuer's identity. RFC 7515 Section 10.3 requires that the key management technique used to obtain the public key validate the origin of the key; otherwise, the recipient has no way to know which entity signed the message.

## 3. The Risk of Self-Supplied Keys in JWS

This is the most dangerous scenario when an application uses a JWK in the header as its sole verification key source.

Suppose an API should accept only access tokens issued by https://identity.example. An attacker can:

1. Generate their own private/public key pair.
2. Put the public key into the JOSE Header under the jwk parameter.
3. Craft a payload with desired claims such as iss, sub, aud, and exp.
4. Sign the JWS with their private key.
5. Send the token to the API.

Illustrative header and payload:

~~~json
{
  "alg": "ES256",
  "typ": "JWT",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<attacker-public-x>",
    "y": "<attacker-public-y>"
  }
}
~~~

~~~json
{
  "iss": "https://identity.example",
  "sub": "administrator",
  "aud": "orders-api",
  "exp": 1893456000
}
~~~

If the API extracts the public key directly from jwk, verifies the signature with that key, and trusts the claims without verifying the relationship between the key and the issuer, the signature will check out. Because the attacker generated both the key and the signature, verification fails to detect that the key does not belong to the issuer.

**Core mistake:** using a key self-declared by the token to prove that the very same token came from a trusted issuer.

### Does Signature Protection over jwk Suffice?

In JWS Compact Serialization, the entire protected header is included in the signing input. Hence, jwk in the protected header is covered by the signature, preventing an intermediary from altering the key without invalidating the signature.

However, an attacker creating a token from scratch can put **their own public key** into the protected header and sign both header and payload with the corresponding private key. The signature protects the binding between the token and the declared key; it creates no trusted binding between that key and the issuer.

In other words, header integrity and trusted key provenance are two separate problems.

## 4. Risks and Interpretation of jwk in JWE

In JWE, jwk serves a different role from JWS. Per RFC 7516, it represents the public key to which the JWE was encrypted and may help the recipient identify the corresponding private key for decryption.

For example, the sender encrypts the CEK or content using the recipient's public key. The header may carry the JWK of that public key:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "jwk": {
    "kty": "RSA",
    "n": "<recipient-public-modulus>",
    "e": "AQAB"
  }
}
~~~

The recipient can use this information to locate the matching private key in its keystore. Crucial constraints:

- The embedded JWK must be matched against an administratively governed or trusted configured recipient key.
- Never import an arbitrary private key from a token to replace or augment the recipient keystore.
- Never let jwk arbitrarily choose tenant, account, keystore, or decryption scope.
- If the public key does not match an allowed recipient key, reject the JWE.

**Successful JWE decryption does not automatically prove the sender's identity.** With encryption using the recipient's public key, anyone possessing that public key can craft ciphertext for the recipient. The JWE authentication tag protects ciphertext/plaintext integrity via authenticated encryption; it does not produce a signature identifying the issuer. If issuer verification is needed, a JWS signature or another profile-defined origin authentication mechanism must be used.

Do not confuse jwk with epk in ECDH-ES algorithms. epk represents an ephemeral public key used in key agreement; it has its own role and rules.

## 5. A JWK Requires an Independent Trust Anchor

To trust a public JWK, an application needs an independent mechanism binding the key to an authorized identity or role. Common models include:

| Mechanism | How Trust Is Established |
| --- | --- |
| Preconfigured / pinned key | Compare the JWK or thumbprint against a key governed and bound to the issuer |
| Configured issuer JWKS | Locate the key in a JWKS fetched from a trusted source bound to the issuer; never take the source from the token |
| PKIX/X.509 | Validate the certificate chain to a trust anchor, check identity, and confirm the public key in the JWK matches the certificate's public key |
| Out-of-band key registration | Key is registered via an identity-verified and authorized workflow independent of the token being verified |
| Key binding in a specialized protocol | Verify thumbprint/confirmation claims or proof of possession per the exact profile |

RFC 7517 Section 9.1 emphasizes that the trust placed in data protected by a key can be no greater than the trust placed in how the key was obtained and the entity vouching for the binding between the identity and the key.

### Using Thumbprints to Match Keys

RFC 7638 defines the JWK Thumbprint: a fingerprint computed from a canonicalized set of required JWK members for the corresponding key type. Thumbprints can be used to pin or match public keys.

Conceptual example:

~~~text
expected = configuredThumbprintForIssuer
received = jwkThumbprint(publicJwkFromHeader)

require safeEquality(expected, received)
~~~

Do not compute a fingerprint by hashing arbitrary raw JWK JSON text, because property order, whitespace, and extra metadata can vary. Use the exact canonicalization algorithm and member set specified in RFC 7638. Thumbprints help uniquely identify key material; the expected thumbprint itself must also come from trusted configuration or a trusted channel.

## 6. Validating an Embedded JWK Before Use

Even when a public JWK originates from a trusted source, the application must still validate its structure and policy compliance.

### Checking Key Type and Parameters

- kty must be a key type permitted by the profile, such as RSA, EC, or OKP.
- For EC, validate crv and valid public key coordinates on an allowed curve.
- For RSA, validate modulus, public exponent, and key size per current security requirements.
- For OKP, validate the exact curve/variant and public key length.
- Reject missing required parameters, wrong types, out-of-range values, or invalid encodings.
- Validate alg, use, and key_ops when present; these values must align with the intended operation.
- The algorithm allowlist must be configured by the application; never let the JWK or JOSE Header expand the allowlist.

### Accept Only Public Keys in the JOSE Header

The jwk parameter of JWS/JWE describes a public key per the corresponding specification. Never place private keys or symmetric secrets in a header that may be transmitted, logged, stored, or observed by unauthorized parties.

Sensitive JWK members can include:

| Key Type | Private/Secret Members to Protect |
| --- | --- |
| RSA | d, p, q, dp, dq, qi, oth |
| EC | d |
| OKP | d |
| Octet sequence (symmetric key) | k |

If private or symmetric key material is detected in a public jwk, do not use that key; treat it as a secret exposure incident, assess where tokens were sent or stored, and rotate or revoke the affected key.

### Validating Metadata and Certificates

If a JWK contains x5c, the first certificate must hold the public key corresponding to the key members in the JWK. If the application uses certificates to establish identity, it must validate the certificate chain to a trust anchor, validity window, key usage, and identity per policy. Merely seeing x5c in a JWK does not mean the certificate is trusted.

Metadata such as kid, use, key_ops, and alg assist in key selection and operation scoping; they do not replace a trust anchor.

## 7. Protecting and Processing Headers Across Serializations

### JWS Compact

JWS Compact has no separate unprotected header. The JOSE Header sits in the protected header and is part of the signing input. However, as explained, a signature can be created by anyone holding the private key matching a self-embedded JWK.

### JWS JSON Serialization

JWS JSON Serialization may have both protected and unprotected headers. RFC 7515 Section 6 requires parameters used to identify a key to be integrity-protected if the information they convey is used in a trust decision. The RFC also notes an exception: if the sole information used in the decision is the key itself, changing the parameter so a different key is chosen will cause verification to fail.

In issuer-authentication designs, place jwk and all identity/key-source identification metadata in the protected header, and still verify the binding to an independent trust anchor. Never rely on unprotected values to decide issuer, role, or permissions.

### JWE

In JWE Compact, the protected header is authenticated during authenticated encryption. In JWE JSON Serialization, there are shared protected, shared unprotected, and per-recipient headers. Applications must respect each parameter's protection scope; metadata used in trust decisions must be protected and bound to recipient/key policy.

## 8. Safe JWS Verification Flow with jwk

Suppose an API only accepts access tokens issued by a configured issuer. The API can process them as follows:

1. Select issuer and profile from the endpoint or trust configuration.
2. Parse the JWS and protected header under strict rules; reject malformed JSON or duplicate parameters.
3. Verify alg is in the profile's allowlist.
4. If the header contains jwk, parse it as a public JWK; reject private/secret material and validate key type/parameters.
5. Match the JWK against a pinned key, trusted JWKS, or verified registration mechanism. If no trusted binding exists, do not accept the JWK as proof of issuer.
6. Select a single matching verification key; never fall back to another algorithm when checks fail.
7. Verify the JWS signature.
8. Once the signature is valid, validate iss, aud, exp, nbf, typ, scopes/permissions, and profile claims.
9. Establish an authenticated context and grant permissions only when all conditions pass.

~~~mermaid
flowchart TD
    A["Receive untrusted JWS"] --> B["Select issuer/profile from endpoint config"]
    B --> C["Parse protected header and check alg"]
    C --> D{"Embedded jwk present?"}
    D -- No --> E["Select key from preconfigured trusted source"]
    D -- Yes --> F["Parse public JWK and validate parameters"]
    F --> G{"Private/secret material present?"}
    G -- Yes --> X["Reject and handle key exposure incident"]
    G -- No --> H["Match thumbprint/key against trust anchor"]
    H --> I{"Key trusted for issuer?"}
    I -- No --> X
    I -- Yes --> E
    E --> J["Verify signature with allowed algorithm"]
    J --> K{"Signature valid?"}
    K -- No --> X
    K -- Yes --> L["Validate iss, aud, lifetime, and profile"]
    L --> M{"Claims valid?"}
    M -- No --> X
    M -- Yes --> N["Accept token"]
~~~

Pseudocode:

~~~text
function verifyAccessToken(token, endpoint):
    policy = trustedPolicyFor(endpoint)
    jws = parseJwsStrictlyWithLimits(token)
    header = jws.protectedHeader

    require header.alg in policy.allowedAlgorithms

    if header.jwk exists:
        candidate = parsePublicJwk(header.jwk)
        require candidate contains no private or symmetric secret members
        require keyParametersAreValid(candidate)
        require keyMatchesAlgorithmAndPurpose(candidate, header.alg, "verify")
        require thumbprint(candidate) in policy.trustedKeyThumbprints
        key = candidate
    else:
        key = selectTrustedIssuerKey(policy, header.kid, header.alg)

    require key is uniquely bound to policy.expectedIssuer
    claims = verifyJwsSignature(jws, key, [policy.allowedAlgorithm])
    require signatureVerificationSucceeded
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require timeClaimsAreValid(claims)
    require tokenProfileAndAuthorizationRulesAreSatisfied(claims, header)
    return claims
~~~

This is illustrative pseudocode. A profile may forbid jwk in headers altogether and rely solely on configured JWKS. If a profile allows embedded JWKs, it must explicitly define how keys are bound to an issuer or registered identity.

## 9. When Protocols Intentionally Use Embedded JWKs

Not every embedded JWK is a vulnerability. Some protocols require a public key inside the object to prove key possession or facilitate key exchange. The condition is that the protocol must have **rules binding the key to a trusted context**.

For instance, DPoP (Demonstrating Proof of Possession) uses a public JWK in the protected header of a proof JWT. A resource server must not treat that JWK as an issuer key to verify access tokens. It must verify the proof under RFC 9449, including required claims such as htm, htu, iat, jti, nonce when required, and binding the public key thumbprint to the access token via cnf.jkt when applicable.

This illustrates how a protocol can accept a requester-supplied key while still binding it to an authenticated token or privilege. Never extrapolate from DPoP alone to assume that every JWS with a jwk is trustworthy.

## 10. Comparing jwk, jku, kid, and x5c

| Parameter | Data Carried | Role | Trust Requirement |
| --- | --- | --- | --- |
| jwk | A JWK directly in the header | Provides public key matching JWS signature or recipient public key of JWE | Match against trust anchor/registered key; never trust merely because embedded |
| jku | URI to a JWKS | Indicates where a key set may be retrieved | URI source must be configured/allowed and fetched securely |
| kid | Key identifier string | Hint for selecting a key within a key set | Look up only in the key set bound to the trusted issuer/context |
| x5c | X.509 certificate chain | Carries a certificate chain holding the public key | Validate chain, trust anchor, identity, and key usage |

These parameters can assist key discovery, but none establishes trusted identity by itself. Switching to a different parameter never removes the requirement to validate key origin.

## 11. Common Security Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Verifying signatures with any JWK in the header and trusting claims | Attacker creates their own key, signature, and forged token | Accept only keys bound to an issuer/identity via a trust anchor |
| Thinking the protected header makes the JWK trusted | Protects only the token creator's self-asserted claim | Distinguish integrity from key provenance |
| Trusting iss because the JWK in the same token verifies the signature | Issuer claim and key are both controlled by the attacker | Match issuer against independent trust configuration |
| Using a JWS JWK to verify all token types | Confusion of keys/algorithms or purpose across profiles | Bind keys to issuer, token type, audience, and algorithm |
| Treating a JWE jwk as proof of sender | Confusing recipient/encryption verification with origin authentication | Use a signature or separate origin authentication mechanism |
| Allowing JWK to contain private/symmetric key material | Key exposure and potential forgery/decryption | Reject, handle as secret exposure incident, and rotate keys |
| Ignoring kty, crv, size, or key parameters | Weak or incompatible keys may be used | Validate structure and cryptographic policy |
| Trusting kid, use, or alg inside JWK as verified metadata | Sender-supplied metadata can trigger wrong key selection | Validate against independent policy |
| Using x5c without validating the certificate chain | Accepting attacker-created certificates | Validate to trust anchor and check identity |
| Falling back to other keys/algorithms when JWK fails to match | Expands algorithm confusion surface | Reject unless a single matching key is found |

## 12. Test Suite for jwk

Suppose an API accepts only JWS access tokens from issuer https://identity.example using ES256 and has a registered/pinned public key.

| Case | Expected Result |
| --- | --- |
| No jwk, key fetched from trusted JWKS, valid signature and claims | **Accept** |
| Embedded jwk whose thumbprint matches pinned key, valid public key, valid signature and claims | **Accept** if profile allows jwk |
| Embedded jwk is attacker-created key, valid signature with that key, iss claims valid issuer | **Reject** (key not bound to trusted issuer) |
| Syntactically valid JWK absent from trust store/configured JWKS | **Reject** |
| JWK thumbprint differs from registered key | **Reject** |
| JWK uses kty RSA while profile only allows ES256 | **Reject** |
| EC JWK uses a curve other than P-256 | **Reject** |
| JWK missing public coordinates or has out-of-range parameters | **Reject** |
| JWK contains d or RSA private members | **Reject** and handle key exposure incident |
| JWK contains symmetric key k | **Reject** and handle secret exposure incident |
| JWK declares use enc but is used for signature verification | **Reject** |
| JWK has key_ops disallowing verify | **Reject** |
| JWS JSON puts issuer-identifying metadata in unprotected header | **Reject** per profile requiring protected metadata |
| JWE carries recipient JWK matching no allowed recipient private key | **Reject** |
| JWE decrypts successfully, yet app requires issuer authentication with no signature/origin proof | **Reject** |
| JWS has valid jwk but wrong iss, aud, or expired | **Reject** |

Tests must confirm that a signature succeeding with a self-supplied key never establishes an authenticated identity or grants access. Never construct an authenticated context before completing key provenance and claim validation.

## 13. Key Takeaways

- jwk embeds a JWK in the JOSE Header; in JWS, it is the public key matching the signing key; in JWE, it is the recipient public key to which the JWE was encrypted.
- A public JWK can help verify a signature or select a decryption key, but **does not by itself confirm issuer/sender identity**.
- Attackers can generate key pairs, embed the public key, and sign tokens; a valid signature only proves access to the corresponding private key.
- Trust a JWK only when the key is bound to an issuer/identity via configuration, trusted JWKS, certificate chain, or an appropriate registration/key-binding mechanism.
- Never put private keys or symmetric secrets in the JOSE Header; detecting them indicates a key exposure incident requiring response.
- Validate kty, key parameters, alg, use, key_ops, thumbprint, and profile before use.
- For JWE, successful decryption does not replace issuer authentication.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS), Sections 4.1.3, 6, and 10.3](https://www.rfc-editor.org/rfc/rfc7515): jwk in JWS, key identification, and key origin verification.
- [RFC 7516 — JSON Web Encryption (JWE), Sections 4.1.5 and 6](https://www.rfc-editor.org/rfc/rfc7516): jwk in JWE and recipient public key identification.
- [RFC 7517 — JSON Web Key (JWK), Sections 4 and 9.1–9.2](https://www.rfc-editor.org/rfc/rfc7517): JWK structure, key provenance/trust, and protecting private key material.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing standardized thumbprints for JWKs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification by issuer, token type, and trust context.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): public JWK in DPoP proofs and binding proof keys to access tokens.
