# Signed or Encrypted UserInfo Responses When Supported

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **UserInfo and Consent** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, explore authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across many platforms. The content does not depend on Java, Spring, or Spring Security.

In OpenID Connect (OIDC), the UserInfo Endpoint is a protected resource that provides claims about the End-User. The Relying Party (RP) calls the endpoint using an access token issued for this purpose. The response is normally JSON over HTTPS. When supported by the OpenID Provider (OP) and the client, the response can be issued as a signed JWT, an encrypted JWT, or a JWT that is both signed and encrypted.

Signing and encryption solve two different goals. Signatures allow the RP to verify the issuer and the integrity of the content. Encryption ensures only a party holding the appropriate decryption key can read the content. If both issuer authenticity and data confidentiality are needed, the OP can sign the JWT first and then encrypt the signed JWT into a nested JWE. The RP must negotiate the format/algorithms in advance, process the response structure properly, and verify that the `sub` claim matches the subject in the verified ID Token.

After this lesson, learners can:

- Distinguish a UserInfo JSON response, a signed JWT response, and an encrypted JWT response.
- Read OP metadata and client registration to determine supported signing/encryption capabilities.
- Explain the difference between JWS signing, JWE encryption, and a nested signed-then-encrypted JWT.
- Verify the signature, issuer, audience, and subject of a UserInfo JWT response.
- Decrypt a JWE using the RP's private key and verify the inner JWS when the response is both signed and encrypted.
- Design safe error handling, key management, and downgrade prevention when the OP does not meet the negotiated configuration.

## UserInfo Endpoint and Response Formats

The RP sends the access token to the OP's UserInfo Endpoint over HTTPS, typically in the HTTP Authorization header per Bearer Token Usage:

```http
GET /userinfo HTTP/1.1
Host: identity.example
Authorization: Bearer eyJhbGciOi...
Accept: application/json, application/jwt
```

The access token must be issued for the corresponding API/UserInfo Endpoint and possess the required scopes. Do not send an ID Token instead of an access token. Do not put the access token in the query string because URLs can be stored in browser history, proxy logs, analytics, or Referer headers.

Common response formats:

| Response format | Structure | Security properties |
|---|---|---|
| Plain JSON | JSON object containing claims, at minimum `sub` | HTTPS protects data in transit; the JSON itself has no message-level signature. |
| Signed JWT | JWS-formatted JWT, usually with content type `application/jwt` | Signature enables checking the issuer and detecting content tampering; the payload remains readable. |
| Encrypted JWT | JWE-formatted JWT | Protects content confidentiality against parties without the decryption key; encryption alone does not prove who the issuer is. |
| Signed then encrypted | Outer JWE containing an inner JWS | Encryption protects confidentiality; the inner signature verifies the issuer and integrity. |

JSON is the common format when no JWT response requirement has been negotiated. One must not assume every OP supports signed/encrypted UserInfo responses. The RP must rely on the OP's own discovery metadata and client registration configuration.

## Negotiating Capabilities with the OP

OIDC Discovery metadata can advertise the UserInfo algorithms supported by the OP. Fields commonly inspected include:

| OP Metadata | Meaning |
|---|---|
| `userinfo_signing_alg_values_supported` | JWS algorithms the OP supports for signing UserInfo responses. |
| `userinfo_encryption_alg_values_supported` | JWE `alg` algorithms the OP supports for encrypting/wrapping the content encryption key. |
| `userinfo_encryption_enc_values_supported` | JWE `enc` algorithms the OP supports for content encryption. |

Client registration can declare the choices the RP wants the OP to use:

| Client Metadata | Meaning |
|---|---|
| `userinfo_signed_response_alg` | JWS algorithm the RP requests for signed UserInfo responses. |
| `userinfo_encrypted_response_alg` | JWE `alg` algorithm the RP requests for encrypted UserInfo responses. |
| `userinfo_encrypted_response_enc` | JWE `enc` algorithm the RP requests for encrypted UserInfo responses. |

These values must lie within the set of algorithms advertised by the OP and accepted by the RP. For encryption, the RP needs to register or supply an appropriate public key so the OP encrypts for the right client; the corresponding private key must be kept secure at the RP. The exact key exchange mechanism depends on client registration and deployment profile.

Negotiation workflow:

1. The RP retrieves Discovery metadata from a trusted issuer over HTTPS and verifies the issuer/endpoints per configuration.
2. The RP reads the list of signing and encryption algorithms supported by the OP.
3. The RP chooses algorithms from its own allowlist, preferring modern algorithms compliant with cryptographic policy.
4. The RP registers its signed/encrypted response selections and encryption public key if needed.
5. The OP confirms the client configuration. The RP stores the response format contract for that exact issuer/client.
6. When calling UserInfo, the RP checks that the actual response matches the negotiated contract.

Discovery metadata only indicates the OP's capabilities; it does not mean the RP is automatically enabled to use every listed algorithm. Client registration and mutual policies determine the specific configuration.

## JWS Signing: Signatures Protect Integrity and Issuer Authenticity

A signed UserInfo response is a JWT signed using JSON Web Signature (JWS). The RP uses the OP's trusted public key, typically obtained from the JWKS URI published in the issuer's metadata, to verify the signature.

When a UserInfo response is signed, the JWT must contain the `iss` and `aud` claims per OIDC Core:

- `iss` must be the issuer of the OP trusted by the RP.
- `aud` must contain the `client_id` of the receiving RP.
- `sub` must be present and must match `sub` in the verified ID Token of the same transaction exactly.

Illustrative payload example:

```json
{
  "iss": "https://identity.example",
  "aud": "project-web-client",
  "sub": "user-1842",
  "name": "Mai Nguyen",
  "email": "mai@example.net",
  "email_verified": true
}
```

The RP must verify the signature before trusting the payload, then check `iss`, `aud`, `sub`, and any additional requirements of the active profile. Do not accept algorithms outside the allowlist, the `none` algorithm, keys not belonging to the issuer, or a `kid` that cannot be mapped to a valid key. When the OP rotates keys, the RP must refresh JWKS safely and not pin an old key indefinitely.

**Signing does not encrypt the payload.** Compact JWS typically only Base64url-encodes the header and payload; anyone possessing the response can still read the claims. If UserInfo data is sensitive and requires message-level confidentiality beyond TLS, encryption must be used according to negotiated configuration.

## JWE Encryption: Protecting Response Confidentiality

An encrypted UserInfo response is a JSON Web Encryption (JWE) JWT. The OP encrypts the content for the RP using the RP's encryption public key or a configured key mechanism. The RP uses the corresponding private key to decrypt it.

JWE has two groups of algorithms:

- **`alg`**: key management or content-encryption key wrapping algorithm, defining how the content encryption key is generated/wrapped for the recipient.
- **`enc`**: content encryption algorithm, protecting the JWT payload.

Illustrative JWE header example:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "rp-encryption-key-2026"
}
```

The values above are examples only, not mandatory choices for all systems. The RP only accepts configured and supported `alg`/`enc` pairs. Do not automatically accept weaker algorithms if the OP cannot use the negotiated configuration.

Encryption protects payload confidentiality from parties without the private key. However, encrypting with the RP's public key does not by itself prove the ciphertext creator is the OP: anyone holding that public key could create a cryptographically valid JWE. If the RP needs message-level issuer authentication, require a response that is both signed and encrypted or rely on an origin authentication mechanism defined by the profile.

The decryption private key must be protected from unauthorized access, never logged, never shipped to browser/mobile public clients, and rotated on a defined schedule. If the private key is compromised, data collected while the key was valid could be decrypted depending on the storage model and algorithm type.

## Nested JWT: Sign First, Encrypt Second

When an RP requests both signing and encryption, the standard structure is for the OP to create a JWS first, then encrypt the entire JWS into a JWE. This is a nested JWT:

```mermaid
flowchart TD
    A[UserInfo claims] --> B[Create JWS and sign with OP key]
    B --> C[Signed JWT: integrity and issuer authentication]
    C --> D[Encrypt JWS into JWE for RP]
    D --> E[Return encrypted response]
    E --> F[RP decrypts JWE with private key]
    F --> G[Obtain inner JWS]
    G --> H[RP verifies JWS signature with OP key]
    H --> I[Check iss, aud, and sub]
    I --> J[Use verified claims]
```

The order at the RP must follow the reverse direction:

1. Check the JWE header and verify algorithms are in the allowlist.
2. Decrypt the JWE using the private key corresponding to `kid`/key configuration.
3. Verify the plaintext is a JWS in the negotiated format.
4. Verify the JWS signature using a trusted OP key.
5. Check `iss`, `aud`, `sub`, and OIDC/profile conditions.
6. Only after all steps succeed should the claims be used.

Do not stop after decryption and treat the inner payload as trusted data. JWE protects confidentiality but does not replace the OP's authenticating signature. Likewise, do not only verify a JWS if the response was configured to require encryption and the OP returned plaintext.

## Binding UserInfo to the ID Token

The most critical condition when combining UserInfo with an authenticated identity is that `sub` must match:

- The RP verifies the ID Token first, including signature, issuer, audience, expiration, nonce, and required claims.
- The RP calls UserInfo with an access token appropriate for the same session/authorization grant.
- The UserInfo response must contain `sub`.
- The RP compares `sub` in UserInfo with `sub` in the ID Token using an exact comparison.
- If the two values differ, the RP rejects the response and does not attach UserInfo claims to the logged-in account.

This rule applies to both JSON responses and JWT responses, regardless of whether the response is signed or encrypted. A valid signature from the OP does not make a response belonging to a different subject valid for the current transaction.

For example: the verified ID Token has `sub=user-1842`, while the signed UserInfo JWT returns `sub=user-9910`. Even though the signature, issuer, and audience are valid, the RP must still reject combining the two claim sets because they describe two different subjects.

## Workflow for Processing Responses per Negotiated Format

The RP should determine the expected response type in advance according to client registration. Do not choose how to process solely based on untrusted data inside the response.

```mermaid
flowchart TD
    A[Call UserInfo over HTTPS with Bearer access token] --> B[Check HTTP status and Content-Type]
    B --> C{Format matches contract?}
    C -->|No| X[Reject response]
    C -->|JSON| D[Parse JSON safely]
    C -->|JWE| E[Check header and decrypt JWE]
    C -->|JWS/JWT| F[Verify JWS signature]
    E --> G{Inner JWS per config?}
    G -->|Yes| F
    G -->|No| H[Check claims per encryption-only profile]
    D --> I[Check sub]
    F --> J[Check iss and aud]
    J --> I
    H --> I
    I --> K{sub matches ID Token?}
    K -->|No| X
    K -->|Yes| L[Apply claim and consent policies]
```

Detailed sequence:

1. Send the request to the OP-published UserInfo Endpoint over HTTPS with the access token in `Authorization: Bearer`.
2. Check HTTP status, Content-Type, and response size. Do not parse error bodies as UserInfo claims.
3. Compare the received format against the negotiated format. If the RP requires a JWT and receives plain JSON, or requires encryption and receives plaintext, reject according to policy.
4. If JWE, inspect header, algorithms, and `kid`, and decrypt with the appropriate private key.
5. If JWS, verify the signature using the issuer's key and algorithm allowlist.
6. For signed responses, verify `iss` is the trusted issuer and `aud` contains the exact client ID.
7. Check that `sub` exists and matches the verified ID Token exactly.
8. Apply policies for requested claims, scope/consent, sensitive data, and update timestamps.
9. Store or use only necessary claims; do not log the full response.

## Error Handling and Downgrade Prevention

If the RP requires signing or encryption, yet the OP fails to return the negotiated configuration, the RP must not automatically downgrade to JSON or an unsigned JWT. Falling back can silently turn a data-protection requirement into a less assured response without the application realizing it.

| Situation | Safe handling |
|---|---|
| OP does not support the algorithm requested by RP at registration | Do not finalize configuration in that security mode; negotiate another mutually accepted algorithm or halt. |
| RP requires signed JWT but receives plain JSON | Reject if signing is required by policy/registration; log protocol error. |
| RP requires encrypted response but receives plaintext or unencrypted JWS | Reject if encryption is mandatory; do not downgrade. |
| JWE fails to decrypt or `kid` does not map to a valid key | Reject; check configuration/rotation without trying arbitrary keys. |
| JWS has an invalid signature or disallowed algorithm | Reject; do not use payload. |
| Wrong `iss` or `aud` | Reject because the response is not intended for the current issuer/client. |
| `sub` missing or differs from ID Token | Reject combining UserInfo with the current identity. |
| OP returns HTTP error or expired/insufficient-scope token | Handle per OAuth/HTTP error codes; do not treat error body as claims. |

Do not allow a response to self-declare an algorithm and force the RP to accept it. Algorithm configuration must be decided from trusted metadata/registration and the RP's allowlist. Operational alerts should trigger when a provider unexpectedly changes capabilities or response formats.

## Key and Personal Data Management

### OP signing keys

The RP retrieves verification public keys from the JWKS URI associated with the trusted issuer. It must handle `kid`, cache JWKS reasonably, refresh keys when encountering a new key ID, and support rotation. Do not fetch keys from arbitrary URLs in JWT headers; `jku` or `x5u` must not be automatically trusted unless part of an explicitly configured mechanism.

### RP encryption keys

The RP registers the public key used by the OP to encrypt responses. The corresponding private key must be stored in a secret vault or hardware protection appropriate for the risk level. It requires a key ID, expiration, rotation process, and decryption support during transition periods if stored responses need processing.

### Data minimization

Signing or encryption does not replace the principle of minimal collection. The RP only requests scopes/claims needed for features; do not store the entire UserInfo payload if only a few attributes are needed. Restrict access to profile records, encrypt data at rest per policy, set retention limits, and audit at an appropriate level.

Do not log access tokens, full JWTs, private keys, or sensitive personal data. Logs should contain a correlation ID, issuer/client reference, and sanitized error type to assist investigation.

## End-to-End Example

An HR application needs to read verified names and emails from the organization's OP. Policy requires the UserInfo response to be signed and encrypted because it contains personal data.

1. The RP retrieves the issuer's metadata and confirms the OP supports signing, JWE `alg`, and `enc` algorithms matching its allowlist.
2. The RP registers `userinfo_signed_response_alg`, `userinfo_encrypted_response_alg`, and `userinfo_encrypted_response_enc`, and supplies its encryption public key. The corresponding private key is held on the backend.
3. The user completes the OIDC Authorization Code Flow. The RP verifies the ID Token and creates an application session.
4. The RP sends the access token in the Authorization header to the UserInfo Endpoint over HTTPS.
5. The OP creates UserInfo claims, signs them into a JWS using the OP's key, and then encrypts the JWS into a JWE for the RP.
6. The RP receives the JWE, inspects the header, and decrypts it using its private key. The RP extracts the inner JWS and verifies the signature using the issuer's JWKS.
7. The RP checks `iss`, `aud` containing the client ID, and `sub` matching the verified ID Token. If `sub` does not match, the response is rejected despite the valid signature.
8. The RP extracts only the needed name and email, applies retention policy, and does not log tokens or the full response.

If the OP cannot return the configured signed-and-encrypted response, the RP reports an integration error or switches to a configuration previously approved by both parties. The RP does not silently accept plaintext JSON.

## Key Principles to Remember

- UserInfo is a protected resource; the RP calls it with a suitable access token over HTTPS and never substitutes an ID Token for an access token.
- JSON is the standard format; signed/encrypted JWTs are only used when supported by the OP and negotiated via metadata/registration.
- JWS provides integrity and issuer authentication; JWE protects confidentiality. JWS does not hide the payload and JWE encryption alone does not prove the issuer.
- When both are required, the OP signs the JWS first and encrypts it into a JWE; the RP decrypts the JWE and then verifies the inner JWS.
- Signed UserInfo JWTs require checking the signature, `iss`, `aud` containing the client ID, and `sub`; `sub` must always match the verified ID Token.
- Never accept algorithms outside the allowlist, untrusted keys, malformed response formats, or plaintext fallbacks violating policy.
- Manage JWKS/encryption keys with rotation, protect private keys, store only necessary claims, and never log tokens or full personal data.
