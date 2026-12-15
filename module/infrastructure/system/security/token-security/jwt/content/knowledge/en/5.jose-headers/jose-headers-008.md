# x5c, x5u, and the Relationship Between Certificates and Trust Decisions

## 1. Role of x5c and x5u in JOSE

JSON Web Signature (JWS) and JSON Web Encryption (JWE) can carry X.509 certificate information in the JOSE Header to help the recipient identify the public key associated with a cryptographic operation.

Two common parameters are:

- **x5c**: embeds an X.509 certificate chain directly in the JOSE Header. Each certificate is represented as Base64-encoded DER data.
- **x5u**: provides a URI pointing to a resource containing an X.509 certificate or certificate chain. The referenced resource uses PEM representation.

These parameters can help the recipient obtain or identify a key, but **the presence of a certificate does not automatically make the certificate or its holder trusted**. The recipient must verify the certificate chain, identity, key usage, and relationship between the certificate and the expected issuer/recipient.

This lesson is within general JOSE/JWT security scope, independent of Java, Spring Security, or deployment platforms.

## 2. x5c: Embedding an X.509 Certificate Chain

Per RFC 7515, the x5c parameter in JWS takes an array of Base64 strings, each representing a DER-encoded X.509 certificate. RFC 7516 defines the same usage in JWE.

Example of a JWS protected header:

~~~json
{
  "alg": "PS256",
  "x5c": [
    "<base64-DER-leaf-certificate>",
    "<base64-DER-intermediate-certificate>"
  ]
}
~~~

Ordering rules:

1. The first element must be the certificate containing the public key corresponding to the key used to sign the JWS.
2. Subsequent elements may be certificates used to certify the immediately preceding certificate.
3. The Root CA does not need to be sent in the array; recipients typically hold their own trust anchors in a trust store.

For JWE, the first certificate corresponds to the public key used in key management to protect the CEK, such as the recipient's public key used for RSA-OAEP. The recipient can use this information to locate the matching private key, but must verify it against the recipient keys it actually manages.

### DER and Base64, Not PEM

In x5c, each element is Base64 of a DER certificate. It is not a PEM string with lines like:

~~~text
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
~~~

When processing x5c, the recipient must Base64-decode each element and parse the DER bytes as X.509. Never treat a raw PEM string as a valid x5c value without converting to the proper format.

## 3. x5u: Referencing a Remote Certificate Resource

The x5u parameter is a URI referencing a resource containing the X.509 certificate or certificate chain corresponding to the key used in JWS/JWE.

Example:

~~~json
{
  "alg": "PS256",
  "x5u": "https://identity.example/certificates/signing-chain.pem"
}
~~~

Per the JOSE specifications, the referenced resource provides a PEM representation of the certificate or certificate chain. When retrieving the resource, the transport protocol must protect integrity; TLS is recommended, and server identity must be verified according to TLS server-identity validation rules.

With x5u, two distinct certificate objects must be kept separate:

| Certificate | Role | How to Verify |
| --- | --- | --- |
| TLS certificate of the x5u server | Authenticates the server serving the PEM resource and protects the connection | Verify TLS chain, hostname/service identity, validity window, and TLS policy |
| X.509 certificate fetched from x5u | Carries the public key tied to the JWS signature or JWE key operation | Verify PKIX chain, trust anchor, identity, and key usage |

Valid TLS only proves a connection to the server of the URI being accessed. It **does not prove that URI belongs to an issuer trusted by the application**. An attacker-owned domain can still hold a valid TLS certificate for that domain.

### When x5c and x5u Appear Together

A JOSE Header may carry multiple certificate-identification parameters. If a profile allows both x5c and x5u simultaneously, the recipient must clearly define how to handle them. Safe practice is to verify that the certificate chains from both sources represent the same leaf certificate/public key; if they mismatch, reject. Never silently pick whichever source is more convenient or let one override the other. Simpler profiles may permit only one of the two parameters.

## 4. Presence of a Certificate Does Not Mean Trust

An X.509 certificate contains a public key and attributes attested by a CA or self-signed by the subject. Yet a certificate could be:

- Created by anyone, including an attacker.
- Signed by a CA not present in the application's trust store.
- Expired or not yet valid.
- Revoked.
- Bearing a subject name unrelated to the expected issuer.
- Having Key Usage or Extended Key Usage incompatible with the JOSE operation.
- Containing a weak key or a certificate signature algorithm disallowed by policy.

Therefore, never accept a JWS solely because x5c contains a parseable certificate or because x5u returns a valid PEM file.

A trust decision typically needs to answer all of the following questions:

1. Can a certificate chain be built and validated to a configured trust anchor?
2. Is the leaf (end-entity) certificate still valid and unrevoked per policy?
3. Does the identity confirmed by the certificate match the expected issuer, tenant, or entity authorized to issue tokens?
4. Is the public key in the certificate of the right type and compatible with the JOSE algorithm?
5. Do Key Usage, Extended Key Usage, and profile constraints permit the operation being performed?
6. After selecting the key, is the JWS signature or JWE operation valid?
7. Do the JWT claims match the expected issuer, audience, lifetime, and intended use?

## 5. PKIX Certificate Chain Validation

A certificate chain typically has the structure:

~~~text
End-entity certificate (leaf)
    signed by Intermediate CA
        signed by Root CA / trust anchor
~~~

Chain validation is not just checking the leaf certificate's signature. The recipient must execute path validation per RFC 5280 using trust anchors from trusted configuration.

Important checks include:

- **Signatures and path:** verify the signature of each certificate along the path to an appropriate trust anchor.
- **Basic Constraints:** confirm CA certificates are authorized to issue child certificates; a leaf must not act as a CA unless permitted.
- **Path Length Constraint:** restrict intermediate CA depth per certificate constraints.
- **Validity:** check Not Before and Not After against current time, handling clock skew per policy.
- **Name Constraints:** enforce namespace/domain/IP restrictions if specified in the chain.
- **Certificate Policies:** verify policy OIDs if required by the application/profile.
- **Key Usage:** verify key operations permitted by the certificate.
- **Extended Key Usage:** verify specialized purposes if required by the profile or deployment policy.
- **Revocation:** check revocation status via CRL, OCSP, or an organization-defined mechanism; explicitly define behavior when revocation services are unreachable.
- **Algorithms and key sizes:** reject certificate signatures, key types, or key sizes no longer accepted by policy.

Trust anchors must come from configuration or trusted administrative channels. Never extract a root certificate from x5c and automatically add it to the trust store. Otherwise, a token sender could create their own CA, sign their leaf certificate, and turn that CA into a trusted root.

### Intermediate and Root Certificates

Intermediate certificates are often included so the recipient can build the path. Root certificates may be omitted from x5c because the recipient already holds its own trust anchors. If a root appears in the array, it still never becomes a trust anchor merely because it was sent with the token.

A structurally complete chain can still be invalid if:

- An intermediate lacks CA Basic Constraints to sign child certificates.
- Any certificate's signature is invalid.
- The path does not terminate at an allowed trust anchor.
- Name constraints, path length, or policies are violated.
- The leaf is expired or revoked.

## 6. Binding Certificate Identity to the JWT Issuer

Path validation answers whether the certificate was issued under a trusted CA chain. It does not necessarily answer whether the subject in the certificate is authorized to issue JWTs for a specific issuer.

For instance, an organization's trust store may trust multiple CAs serving websites, email, devices, and users. A valid certificate from a CA in the trust store does not automatically confer authority to sign access tokens for an identity issuer.

The application needs an identity-binding rule, such as:

- A certificate or public key pinned to the issuer.
- A Subject Alternative Name (SAN) containing a profile-specified URI/DNS name matching the configured issuer.
- A dedicated certificate policy or Extended Key Usage accepted by the profile.
- Verified issuer metadata linking the issuer to a specific certificate/key.
- An out-of-band key registration workflow verifying subject identity before granting signing privileges.

Avoid comparing only Common Name (CN) or a generic Subject DN string when the profile requires a specific identity. Prefer SAN identifiers and explicitly specified mapping rules. Never infer that a TLS serverAuth certificate may sign JWTs just because it holds the issuer's domain name.

Conceptual configuration example:

~~~yaml
trustedTokenIssuers:
  - issuer: "https://identity.example"
    allowedCertificateIdentities:
      - "URI:spiffe://example.org/identity/issuer"
    trustAnchors:
      - "managed-identity-ca"
    allowedAlgorithms:
      - "PS256"
    requiredKeyUsage:
      - "digitalSignature"
~~~

This is an illustrative configuration, not a standard JOSE or X.509 schema. Identity representations and policy OIDs must be defined by the system's profile/protocol.

## 7. Key Usage and Extended Key Usage

A certificate may pass PKIX validation yet remain inappropriate for the current cryptographic operation. Key Usage and Extended Key Usage restrict a public key's intended purpose.

| Operation | Typical Key Usage to Check | Notes |
| --- | --- | --- |
| JWS signature verification | digitalSignature | Leaf certificate must permit signing purpose per profile |
| Encrypting CEK for recipient via RSA key transport | keyEncipherment | Verify JWE key management algorithm and certificate policy |
| Recipient key agreement via ECDH-ES | keyAgreement | Verify key/curve type and corresponding algorithm |

Extended Key Usage can restrict a certificate to specific roles. However, there is no universal EKU automatically applying to all JWTs. For example, EKU serverAuth for TLS server authentication does not imply permission to sign tokens. If a system uses a custom EKU for token signing, its OID and checking rules must be consistently specified, distributed, and governed.

If Key Usage is present and does not allow the required operation, reject the certificate. If the field is absent, handling depends on the profile and PKIX/application rules; never infer permissions not specified by the profile.

### Protecting Key-Identification Information in the JOSE Header

JWS/JWE JSON Serialization can contain protected and unprotected headers. If x5c, x5u, or certificate metadata is used to select a key or make a trust decision, that information must be integrity-protected per JOSE rules. For JWS JSON Serialization, RFC 7515 Section 6 states the requirement to protect key-identification information when that information participates in a trust decision.

Never rely on an x5u/x5c value in an unprotected header to change the issuer, certificate identity, or granted permissions. When a profile requires this information, place it in the protected header; afterward, still validate the PKIX path and identity binding independently. A signature or authentication tag protects the header from tampering, but does not automatically turn a sender-supplied certificate into a trusted certificate.

## 8. Differences Between Using x5c/x5u in JWS vs. JWE

| Aspect | JWS | JWE |
| --- | --- | --- |
| Key described by certificate | Public key corresponding to the private key used to sign the JWS | Public key used in key management to protect the CEK, typically the recipient's public key |
| Goal | Verify the signature and potentially establish signer identity | Assist identifying the recipient/key used for decryption |
| Checks required | PKIX path, issuer identity, signing usage, algorithm, and signature | Recipient/key mapping, PKIX/identity policy if applicable, key management algorithm, and decryption outcome |
| What it does not prove alone | Embedded certificate does not prove issuer without trust validation | Successful decryption does not prove sender identity |

In JWS, a valid signature under the corresponding private key proves the signer controls that key. To tie the signature to an issuer, you must verify the certificate/key was issued to that issuer.

In JWE, the sender typically encrypts for the recipient's public key. Anyone holding that public key can create ciphertext for the recipient. Thus, the recipient certificate is not proof of the plaintext issuer's identity. If content requires issuer authentication, use a JWS nested inside the JWE or another profile-defined origin authentication mechanism.

## 9. Risks of Fetching x5u from Token-Supplied URLs

x5u is a URI in the header. If a verifier automatically fetches any URI sent by a token, it creates SSRF exposure just like jku.

Unintended targets can include:

- Loopback or administrative services on the verifying host.
- Private addresses inside internal networks.
- Cloud metadata endpoints.
- Debug, metrics, or internal API services.
- External hosts used for port scanning, traffic amplification, or request observation.

HTTPS does not eliminate this risk. An attacker can own a domain with a valid TLS certificate for their domain. TLS authenticates the URI's server, not that the URI belongs to a trusted issuer.

### Controls When Fetching x5u

Prefer embedded x5c certificates or preconfigured certificate sources. If a profile allows fetching x5u:

1. Use only URIs configured for the issuer/profile or match strictly against an allowlist.
2. Allow HTTPS only and perform full TLS certificate and hostname/service-identity verification.
3. Disable automatic redirects; if redirects are required, re-validate scheme, host, port, DNS, and IP at every hop.
4. Reject loopback, private, link-local, multicast, unspecified, and special-use IP ranges; check both IPv4 and IPv6.
5. Prevent DNS rebinding by pinning the validated IP to the actual connection; apply egress firewall/network policies.
6. Reject URIs with userinfo, unusual schemes, disallowed ports, or invalid syntax.
7. Set timeouts and limits on response size, certificate count, redirect count, and concurrent requests.
8. Never send cookies, bearer tokens, or internal credentials to x5u servers.
9. Parse PEM strictly; reject HTML responses or non-certificate content.
10. After fetching, still verify PKIX path and certificate identity; never trust merely because the TLS fetch succeeded.

### Two Distinct TLS Verification Steps

When fetching x5u over HTTPS, you must verify the x5u server's TLS certificate to protect the transport connection. After downloading, you must verify the X.509 certificate chain served by the resource to establish the JWS/JWE public key. These two certificate chains may be completely different and serve two separate purposes.

## 10. JWS Verification Flow with x5c/x5u

Suppose an API accepts only access tokens issued by a configured issuer:

1. Select issuer and profile from the endpoint's trust configuration.
2. Parse the JOSE Header under size limits and strict JSON rules.
3. Check that the signature algorithm is in the allowlist.
4. If x5c is present, Base64-decode DER certificates in order; if x5u is present, fetch only profile-allowed URIs over secure HTTPS.
5. Build and validate the certificate path to a configured trust anchor; never add roots from the token as trust anchors.
6. Check validity, revocation per policy, name constraints, Key Usage, EKU, and key algorithm/quality.
7. Bind the certificate identity to the expected issuer via configured mapping.
8. Extract the public key from the leaf certificate and verify compatibility with the JOSE algorithm.
9. Verify the JWS signature.
10. Once the signature is valid, validate iss, aud, exp, nbf, typ, and profile claims/permissions.
11. Accept the token only when all conditions pass.

~~~mermaid
flowchart TD
    A["Receive untrusted JWS"] --> B["Select issuer/profile from configuration"]
    B --> C["Parse header and check alg"]
    C --> D{"x5c or x5u present?"}
    D -- x5c --> E["Decode DER certificate chain"]
    D -- x5u --> F["Fetch PEM from allowed URI over HTTPS"]
    F --> G["Verify TLS host and SSRF controls"]
    G --> H["Parse certificate chain"]
    E --> H
    H --> I["PKIX path validation to configured trust anchor"]
    I --> J{"Chain and identity valid?"}
    J -- No --> X["Reject"]
    J -- Yes --> K["Check Key Usage, EKU, and key algorithm"]
    K --> L["Verify signature with leaf public key"]
    L --> M{"Signature valid?"}
    M -- No --> X
    M -- Yes --> N["Validate iss, aud, lifetime, and profile"]
    N --> O{"Claims valid?"}
    O -- No --> X
    O -- Yes --> P["Accept token"]
~~~

Pseudocode:

~~~text
function verifySignedToken(token, endpoint):
    policy = trustedPolicyFor(endpoint)
    jws = parseJwsStrictlyWithLimits(token)
    header = jws.protectedHeader

    require header.alg in policy.allowedAlgorithms

    if header.x5c exists:
        certificates = decodeBase64DerCertificateArray(header.x5c)
    else if header.x5u exists:
        require policy.allowsConfiguredX5u(header.x5u)
        pem = fetchCertificateResourceSafely(header.x5u, policy.networkRules)
        certificates = parsePemCertificateChain(pem)
    else:
        reject("No certificate reference permitted by this profile")

    leaf = certificates[0]
    path = buildAndValidatePkixPath(
        leaf,
        certificates[1..],
        trustAnchors = policy.trustAnchors,
        revocationPolicy = policy.revocationPolicy
    )
    require path.validationSucceeded
    require certificateIdentityMatchesIssuer(leaf, policy.expectedIssuer)
    require keyUsageAllows(leaf, "digitalSignature")
    require publicKeyMatchesAlgorithm(leaf.publicKey, header.alg)

    claims = verifyJwsSignature(jws, leaf.publicKey, [policy.allowedAlgorithm])
    require signatureVerificationSucceeded
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require timeClaimsAreValid(claims)
    return claims
~~~

This pseudocode illustrates a JWS profile using signing certificates. A JWE profile requires its own recipient/key management workflow; never reuse this exact flow to conclude sender identity for a JWE.

## 11. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Trusting x5c because certificates parse successfully | Attacker creates their own certificates and tokens | Verify PKIX chain to a configured trust anchor |
| Using a root CA inside x5c as a trust anchor | Sender adds their own CA into the trust domain | Trust anchors must come only from trusted configuration/administration |
| Checking only TLS for x5u | Attacker-owned domains still have valid TLS | Bind URI to issuer and verify the downloaded certificate |
| Fetching arbitrary x5u URLs from tokens | SSRF, internal network or metadata endpoint access | URI allowlist, HTTPS, DNS/IP controls, and egress filtering |
| Allowing automatic redirects | Valid URI redirects to a disallowed host | Disable redirects or re-validate every hop |
| Confusing TLS server certificate with token signing certificate | Accepting wrong identity or key purpose | Verify the two certificate roles independently |
| Failing to check leaf certificate identity | Valid CA, yet certificate does not belong to expected issuer | Map SAN/identity to issuer per profile |
| Ignoring Key Usage/EKU | Using keys for purposes forbidden by the certificate | Validate usage per JOSE operation and profile |
| Using expired or revoked certificates | Accepting keys that are no longer valid | Enforce validity and revocation checks per policy |
| Assuming decrypted JWE authenticates the sender | Confusing confidentiality with origin authentication | Use JWS or a dedicated origin authentication mechanism |
| Failing to limit chain or response size | Parser DoS, memory/CPU exhaustion | Limit sizes, cert counts, timeouts, and depth |

## 12. Test Suite

Suppose an API accepts only JWS signed with a certificate from a configured issuer, the trust anchor is a governed internal CA, and the allowed algorithm is PS256.

| Case | Expected Result |
| --- | --- |
| x5c with valid leaf and intermediate, chains to trust anchor, valid issuer identity, valid signature | **Accept** |
| x5c contains a self-signed certificate not in the trust store | **Reject** |
| x5c chains to a trusted CA, but SAN/identity mismatches issuer | **Reject** |
| Leaf certificate expired or not yet valid | **Reject** |
| Leaf certificate revoked per policy | **Reject** |
| Intermediate lacks CA Basic Constraints or violates path length | **Reject** |
| Key Usage disallows digitalSignature | **Reject** |
| Certificate has an EKU incompatible with profile requirements | **Reject** |
| Leaf public key incompatible with PS256 | **Reject** |
| Invalid signature despite valid chain | **Reject** |
| x5c uses raw PEM instead of Base64 DER | **Reject** (format violation) |
| x5u matches configured URI, valid HTTPS/TLS, valid PEM, valid chain and issuer | **Accept** if signature/claims are valid |
| x5u points to a domain outside allowlist even with valid TLS | **Reject**, do not fetch |
| x5u points to loopback/private IP or metadata service | **Reject**, issue no request |
| x5u redirects to another host or internal address | **Reject** or do not follow redirect |
| TLS hostname mismatch or invalid TLS certificate | **Reject** |
| PEM response too large or contains too many certificates | **Reject** |
| JWE has valid recipient x5c, yet app requires sender authentication | Do not treat x5c as sender proof; require signature/origin verification |

Tests for x5u must confirm no requests are sent to prohibited addresses, not just check the returned result. Tests for x5c must confirm trust anchors come from configuration and that root certificates inside tokens are never added to the trust store.

## 13. Key Takeaways

- x5c embeds an X.509 certificate chain as Base64 DER; x5u references a PEM certificate/chain resource.
- In x5c, the leaf certificate comes first; subsequent certificates may certify preceding ones.
- Successful certificate parsing or successful TLS fetching does not mean a key is trusted.
- Validate the PKIX chain to a configured trust anchor; never trust a root certificate just because it arrived in x5c.
- Bind leaf certificate identity to the issuer/recipient and check Key Usage, EKU, validity, revocation, and algorithm.
- For x5u, control URI, HTTPS/TLS, hostname, DNS/IP, redirects, timeouts, response size, and egress to prevent SSRF.
- The x5u server's TLS certificate and the certificate fetched from x5u are two separate objects with distinct purposes.
- In JWS, certificates help identify the signing public key; in JWE, they typically relate to the recipient public key. JWE decryption does not automatically authenticate the sender.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS), Sections 4.1.5, 4.1.6, and 6](https://www.rfc-editor.org/rfc/rfc7515): x5u, x5c, and protecting key-identification information.
- [RFC 7516 — JSON Web Encryption (JWE), Sections 4.1.7 and 4.1.8](https://www.rfc-editor.org/rfc/rfc7516): x5u and x5c in JWE.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate format, path validation, Key Usage, and CRL.
- [RFC 6125 — Representation and Verification of Domain-Based Application Service Identity within Internet Public Key Infrastructure Using X.509](https://www.rfc-editor.org/rfc/rfc6125): verifying TLS server identity by domain name; for new implementations, consult updated guidance on service identity.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): current guidance on TLS service identity verification, updating RFC 6125.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): binding issuer, key, and JWT verification context.
