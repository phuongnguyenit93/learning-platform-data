# JWS vs. JWE and the Purpose of Token Encryption

## Lesson Objectives

After this lesson, learners can distinguish JSON Web Signature (JWS) from JSON Web Encryption (JWE); read the compact structure of each type; explain how signatures protect integrity and issuer origin, and how encryption protects confidentiality; understand why token encryption does not itself prove the issuer's identity; recognize nested JWTs; and choose when JWS, JWE, or both are needed in OAuth 2.0/OpenID Connect (OIDC) architectures.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OIDC for authentication, explore authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh and revocation, and attack defense, applied to web, mobile, and service applications. The content applies at the general protocol and security architecture level, omitting Java-, Spring-, or Spring Security-specific details.

## JWT, JWS, and JWE Operate at Different Layers

JSON Web Token (JWT) is a format for representing a set of claims in JSON. JWT is not synonymous with encryption. A JWT can be represented using JWS for signing or MAC authentication, using JWE for encryption, or nested to provide both signature and encryption.

Two important JOSE standards serve different purposes:

- **JWS (JSON Web Signature):** protects content integrity and allows the recipient to verify the signature/MAC against a trusted key. A standard JWS payload is only Base64url-encoded, not encrypted, so anyone holding the token can read its contents.
- **JWE (JSON Web Encryption):** encrypts content so that only a party with the matching decryption key can read it. Compact JWE also uses cryptographic authentication mechanisms to detect tampering of the ciphertext or associated data.

| Criterion | JWS | JWE |
|---|---|---|
| Primary goal | Integrity and signature/MAC verification. | Content confidentiality, along with cryptographic integrity/authentication of ciphertext. |
| Payload content | Readable after Base64url decoding. | Encrypted; requires the matching decryption key. |
| Compact serialization | 3 parts, separated by dots. | 5 parts, separated by dots. |
| Keys typically used | Private key to sign and public key to verify; or shared secret key with MAC. | Key to establish/encrypt the content key, and content key to encrypt the payload. |
| Question answered | Was the content modified and is the signature valid against a trusted key? | Can someone without the decryption key read the content? |
| Self-proves a trusted issuer? | Only when the key and algorithm are properly bound to a trusted issuer and fully verified. | No. Decryption capability does not itself prove who created the content. |

Therefore, one cannot claim "a JWT is signed so its contents are kept secret" or "a JWT is encrypted so it was definitely issued by the issuer." Signing and encryption solve two different security needs.

## JWS: Signs Content, Does Not Hide Content

JWS Compact Serialization has three parts:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

The three parts are concatenated on a single line with two dots. Illustrative example:

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yMDI2In0.
eyJpc3MiOiJodHRwczovL2lkLmV4YW1wbGUuY29tIiwic3ViIjoidXNlci00MiIsImF1ZCI6ImFwaS5leGFtcGxlLmNvbSJ9.
SIGNATURE_BYTES_BASE64URL
```

The example has line breaks for readability; an actual compact JWS is a single string without line breaks between parts.

### Protected header

The protected header is Base64url-encoded JSON and is included in the signing input. The header typically contains:

- `alg`: signing or MAC algorithm, such as `RS256`, `ES256`, or `EdDSA`.
- `kid`: key identifier helping the recipient select the appropriate key from the trusted key set.
- `typ`: content type hint, such as `JWT` or a profile-defined token type.

Values in the header come from the token and must be treated as untrusted data until verification completes. Do not let the token dictate allowed algorithms, JWKS sources, or key download URLs. The application must configure an algorithm allowlist and bind keys to trusted issuers.

### Payload

A JWS payload typically contains a JWT Claims Set, for example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1796400000,
  "scope": "orders.read"
}
```

This is illustrative data only. Because the payload is only Base64url-encoded, anyone holding the token can decode and read the claims. Do not place passwords, client secrets, refresh tokens, or unnecessary personal data in a JWS payload assuming the signature will conceal them.

### Signature

The signature is generated over the signing input according to JWS rules, essentially consisting of the encoded protected header and the encoded payload, joined by a dot. The recipient uses the corresponding key and algorithm to verify the signature.

With asymmetric signatures, the issuer uses a private key to sign; the resource server or client uses the corresponding public key to verify. The verifier does not need to hold the private key. With a MAC like `HS256`, parties share the same secret to create and check the MAC; any party holding the secret can create a valid token, so the trust model and key distribution differ from asymmetric signatures.

A valid signature indicates that the content has not changed since being signed by the holder of the corresponding key. To conclude the token came from the expected issuer, the recipient must also obtain the key from a trusted source and check `iss`, `aud`, expiration, token type, and related constraints.

## JWE: Encrypts Token Content

JWE Compact Serialization has five parts:

```text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(initialization-vector).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
```

An actual compact JWE is also a single string with four dots separating five parts. Meaning of the parts:

| Part | Meaning |
|---|---|
| Protected header | Describes the key management algorithm and content encryption algorithm; the header is protected as additional authenticated data. |
| Encrypted key | The Content Encryption Key (CEK) protected according to the key management algorithm; may be empty in certain direct key modes. |
| Initialization vector (IV) | Input value required for the content encryption algorithm. |
| Ciphertext | Encrypted content, such as JWT claims or a nested inner JWS. |
| Authentication tag | Authentication tag of the authenticated encryption algorithm, used to detect tampered data. |

JWE typically uses hybrid encryption: generating a Content Encryption Key (CEK) to encrypt the payload, then protecting the CEK for the recipient via a key management mechanism. For example, the CEK may be encrypted with the recipient's public key, established via key agreement, or use a shared symmetric key.

The protected header may contain:

- `alg`: key management or key establishment algorithm, such as `RSA-OAEP-256`, `ECDH-ES`, or `dir`.
- `enc`: content encryption algorithm, such as `A256GCM`.
- `kid`: recipient key identifier hint to select the configured decryption key.
- `cty`: inner content type information, which may be `JWT` in the case of a nested JWT.

`alg` and `enc` are not interchangeable. `alg` determines how the CEK is created/protected; `enc` determines how the payload is encrypted with the CEK. The recipient must only allow configured secure algorithm suites and reject unsupported or disallowed algorithms.

### How Does JWE Protect Content?

Suppose an authorization server needs to send a token containing sensitive claims to a client. The server encrypts the content for the client's public key. Intermediaries can see the JWE string but cannot decrypt the payload without the corresponding private key. Upon receipt, the client uses its private key to decrypt the CEK/content and then verifies the authentication tag.

Encryption does not eliminate all metadata. Observers can still see token length, transmission timing, some protected headers, and other network-level details. JWE also does not prevent a holder of a valid token from replaying it if the system lacks replay controls.

## JWE Does Not Self-Prove Who Created the Token

This is a key point when designing trust boundaries. If an authorization server encrypts data using a client's public key, any party knowing that public key can also construct a JWE that the client can decrypt. Successful decryption only shows that the content was encrypted for the recipient's key; it does not prove the content was issued by the authorization server.

JWE can provide cryptographic integrity via an authentication tag, but that is not equivalent to an issuer's digital signature. With public-key encryption, the tag proves the ciphertext was not altered in transit by someone without the appropriate key, but it does not establish the identity of the plaintext creator.

If the client requires both properties:

- Verify that the token was issued by a trusted issuer and has not been modified.
- Keep claims confidential from anyone other than the recipient.

Then signing and encryption must be combined, typically using a **nested JWT**: creating an inner JWS first, and then encrypting the entire JWS into an outer JWE.

## Nested JWT: Sign-Then-Encrypt

In the sign-then-encrypt model:

1. The issuer creates the JWT Claims Set.
2. The issuer signs the claims into a JWS using the issuer's signing key.
3. The issuer encrypts the entire compact JWS into a JWE intended for the recipient.
4. The recipient decrypts the JWE using the appropriate key.
5. The recipient verifies the inner JWS using the issuer's trusted public key.
6. Only after both steps succeed does the recipient use the claims according to policy.

```mermaid
flowchart TD
    A[JWT Claims Set] --> B[Sign with issuer key]
    B --> C[JWS: integrity and signing origin]
    C --> D[Encrypt JWS for recipient]
    D --> E[JWE: content confidentiality]
    E --> F[Recipient decrypts JWE]
    F --> G[Recipient verifies JWS]
    G --> H[Check iss, aud, exp, and token type]
    H --> I[Use claims]
```

The order of checks is critical: first, the JWE must be decrypted; second, the inner JWS signature must be verified. Do not use claims merely because JWE decryption succeeded. If the inner signature is invalid, the token must be rejected.

Nested JWS/JWE can be represented using nested JWTs according to JOSE rules. The outer header may use `cty: JWT` to indicate the inner content is a JWT. Client and issuer must agree on algorithms, keys, and profile configuration; do not infer nested structure from unverified data.

## Example: Readable JWS vs. JWE Requiring Decryption

Suppose a token has the claims:

```json
{
  "iss": "https://id.example.com",
  "sub": "customer-91",
  "aud": "claims-api",
  "scope": "claims.read",
  "customer_tier": "premium"
}
```

If represented as a JWS, anyone with the token can decode the payload and see `customer_tier`. The signature helps the API detect token tampering and verify it against the issuer's key, but does not conceal the claim.

If the same content is encrypted into a JWE intended for `claims-api`, parties without the matching decryption key cannot read the payload. The API decrypts it and then checks attributes per the token profile. If digital signature verification of the issuer is required, the JWE can contain a signed JWS for the API to verify after decryption.

Do not add sensitive claims simply because JWE is enabled. Minimize data in tokens, avoid putting unnecessary information into access tokens/ID tokens, and only encrypt when there is a specific security requirement.

## When Should JWS Be Used?

JWS is suitable when a resource server or OIDC client needs to verify that content was issued by the issuer and has not been altered, while hiding the payload from the token bearer is not required.

Common use cases:

- Signed JWT access tokens for resource servers to verify issuer and claims.
- Signed OIDC ID tokens for clients to verify authentication results.
- Signed JWT assertions or client assertions to prove the creator possesses the private key.
- Messages requiring integrity and signing origin assurance in distributed systems.

JWS does not protect confidentiality. If the payload contains data that must not be disclosed to the token holder, omit that claim or use an appropriate encryption mechanism. TLS protects data in transit, but does not keep a JWS payload secret once the token reaches the client or is written to logs.

## When Should JWE Be Used?

JWE is suitable when token contents must be kept confidential from parties other than the designated recipient. Examples:

- A token contains sensitive claims that the recipient needs to read, but clients/intermediary proxies must not be allowed to read.
- A system requires application-layer token encryption to protect content even when tokens traverse intermediary components authorized to forward but not decrypt them.
- An OIDC client has registered support for ID token encryption and the issuer must encrypt ID tokens for the client's key.
- A protocol profile requires encrypted JWTs or encrypted responses, and the parties have agreed on algorithms and keys.

JWE should not be enabled merely because "encryption is always better." Encryption increases key management, rotation, compatibility, operational, and error-handling overhead. If all recipients need to read the claims, tokens only traverse controlled TLS connections, and there is no requirement for token-layer payload confidentiality, JWS may suffice.

## What Do TLS and JWE Protect?

TLS protects the transport channel between two connection endpoints: encrypting data in transit, authenticating the server via certificate, and protecting TLS session integrity. JWE protects token content at the message layer using the recipient's key.

| Scenario | TLS | JWE |
|---|---|---|
| Network eavesdropper reading tokens in transit | Can prevent if TLS is properly verified. | Also conceals token content, even when forwarded after TLS termination. |
| Reverse proxy terminating TLS needs to forward tokens without reading claims | TLS between client and proxy does not hide tokens from the proxy. | JWE can keep the payload confidential from the proxy if it lacks the decryption key. |
| Token written to logs after TLS termination | TLS does not protect data written to logs. | JWE can keep the payload unreadable if logs only contain compact JWE and the decryption key is not in the logging system. |
| Attacker obtains a bearer token | TLS/JWE does not prevent them from attempting to replay the valid token. | Additional token protection, sender binding, short lifetimes, and replay controls are needed. |
| API needs to verify token issued by issuer | TLS authenticates the endpoint, does not replace token verification. | JWE alone does not verify issuer identity; JWS/signature or another trust mechanism is needed. |

TLS remains mandatory for token endpoints, UserInfo, and resource APIs. JWE is an additional layer for token content confidentiality, not a replacement for TLS.

## JWS/JWE in OAuth 2.0 and OIDC

OAuth 2.0 does not mandate that every access token be a JWT or use JWS/JWE. An access token can be an opaque string, a JWT, or a format agreed upon by the authorization server and resource server. The resource server must process tokens per the issuer contract rather than guessing the format.

OIDC ID tokens are typically JWTs signed with JWS. OIDC also supports ID token encryption when clients register and negotiate suitable encryption algorithms. In the case of an encrypted ID token, the client must possess the matching decryption key and still verify the issuer signature if the token is structured as a nested JWT.

Roles:

| Token/Data | Purpose | JWS/JWE-Related Rules |
|---|---|---|
| ID token | Authentication evidence for the OIDC client. | Typically a signed JWT; may be encrypted per client/provider configuration. |
| JWT access token | Credential for the resource server. | Can be signed; can use an encryption profile if supported by issuer/resource server. |
| Opaque access token | String referencing server-side token state. | Not necessarily a JWT, so no JWS/JWE for the client to process directly. |
| Refresh token | Credential sent to the token endpoint to obtain new tokens. | Typically managed as an opaque string; do not assume it is a JWT. |

Do not send an ID token to an API instead of an access token. Do not decode a JWT and use its claims without verifying signature, issuer, audience, expiration, and token type. Do not apply ID token verification procedures to an access token or vice versa if their profiles differ.

## Security Checks When Processing JWS

Upon receiving a JWS, the verifier needs to:

1. Select the issuer from trusted configuration; do not take an arbitrary issuer from the token to fetch keys.
2. Fetch JWKS from the endpoint bound to the trusted issuer over TLS.
3. Use `kid` as a key selection hint within the trusted JWKS set; handle key rotation in a controlled manner.
4. Only accept algorithms in the application and token profile allowlist.
5. Verify the signature with the right key type; do not use a public key as an HMAC secret or vice versa.
6. Check `iss`, `aud`, `exp`, `nbf` if present, `iat` per policy, token type, and mandatory claims.
7. Apply authorization by scope/permission/policy after the token has been verified.

Do not accept `alg=none` for tokens requiring authentication. Do not trust `jku`, `x5u`, or arbitrary URLs in the header to fetch keys. If `kid` does not match a trusted key, reject or perform a rate-limited JWKS refresh; do not skip signature verification.

## Security Checks When Processing JWE

Upon receiving a JWE, the recipient needs to:

1. Only process tokens from configured issuers/flows; do not accept arbitrary JWEs and decrypt them like a generic decryption oracle.
2. Select the decryption key from the recipient's key store per registered configuration; do not fetch keys from untrusted URLs in headers.
3. Only allow `alg` and `enc` in a secure allowlist.
4. Check the authentication tag; if decryption or tag verification fails, reject the entire token.
5. If the payload is a nested JWS, verify the inner signature and check claims such as `iss`, `aud`, `exp`, and token type.
6. Do not expose decryption, key, or tag error details to the sender; avoid creating decryption oracles.
7. Protect private decryption keys/secrets, support rotation, and restrict key usage permissions.

Do not accept weak algorithms or unexpected configurations merely because the token can be decrypted. Decryption failures must not cause the application to arbitrarily try multiple keys or downgrade to unencrypted mode.

## Key Management and JWKS

JWS and JWE can use different key sets. An issuer's signing key and a recipient's decryption key serve different goals, so their roles and access permissions must be separated.

- The issuer manages the private signing key, granting access only to the token-issuing service.
- Resource servers/OIDC clients retrieve public verification keys from the JWKS bound to the trusted issuer.
- The recipient manages its corresponding private decryption key or secret to decrypt JWEs.
- `kid` assists key selection but is not proof of a trusted key.
- During rotation, publish the new key, switch the issuer to sign/encrypt with the new key, retain the old key as needed to handle in-flight tokens, and then remove it per policy.
- Do not reuse the same private key for both signing and decryption without explicit justification, design, and controls.

JWKS typically publishes public keys for signature verification and may include key metadata suitable for supported uses. Do not publish private decryption keys or symmetric secrets in a public JWKS.

## Common Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Treating JWS Base64url as encryption | Token holders can read claims. | Assume JWS payload is public; remove sensitive claims or use JWE when needed. |
| Treating JWE as proof the issuer signed the token | Token could be encrypted for the recipient without proving who created the plaintext. | Use nested JWS/JWE or an agreed origin authentication mechanism. |
| Decrypting JWE without verifying inner JWS | Claims may not originate from a trusted issuer. | Decrypt, verify signature, and only then validate claims. |
| Checking only signature while omitting `iss`/`aud`/`exp` | Tokens from other issuers or APIs may be accepted. | Perform full validation per the token profile. |
| Trusting token-declared `alg`, `jku`, `x5u` | Can lead to algorithm confusion or loading keys from untrusted sources. | Use allowlists and preconfigured key sources. |
| Arbitrarily sharing signing and encryption keys | Expands blast radius if a single key is compromised. | Separate key purposes and restrict access permissions. |
| Encrypting tokens while retaining excessive personal data | Increases key management overhead and impact if the decryption key leaks. | Data minimization; encrypt only claims that truly require confidentiality. |
| Assuming JWE prevents replay | Stolen tokens can still be replayed. | Use TLS, short lifetimes, sender-constrained tokens, or appropriate replay controls. |
| Using JWE instead of TLS | Credentials can leak at other components and the transport channel goes unauthenticated. | Mandate TLS; JWE is only a supplementary layer. |
| Lacking a key rotation plan | New/old tokens cannot be reliably verified or decrypted. | Establish controlled rollover, overlap, and key removal procedures. |

## Architectural Choice Examples

### Internal API Receiving JWT Access Tokens

An authorization server issues a JWT access token with scope `orders.read` for the Orders API. The API only needs to verify issuer, audience, signature, expiration, and scope. If the payload contains no sensitive data and only authorized components receive the token, JWS may be appropriate. Because the payload remains readable, include only necessary claims.

### ID Token Containing Claims Requiring Confidentiality

An OIDC client needs to receive sensitive claims that intermediary proxies must not read. The client registers ID token encryption capability and provides a suitable public key. The issuer signs the JWT and then encrypts the JWS for the client. The client decrypts the JWE with its private key, verifies the JWS with the issuer's public key, and then checks `iss`, `aud`, `exp`, `nonce`, and mandatory claims.

### System Requiring Only Opaque Tokens

If a resource server can introspect tokens and clients do not need to read claims themselves, opaque access tokens can reduce information exposure from the token and simplify changing claim structures. Choosing between opaque and JWT depends on architecture, performance, introspection capability, and operational requirements; JWT/JWE is not automatically superior.

## JWS/JWE Selection Checklist

- Is there a need to verify that content was issued by the issuer and has not been altered? If yes, JWS or an equivalent signature mechanism is needed.
- Is there a need to conceal claims from the token bearer or intermediaries? If yes, evaluate JWE.
- Which recipient is permitted to decrypt and who manages that private key/secret?
- If using JWE, is a nested JWS needed to verify the issuer?
- Are `alg` and `enc` in the allowlist and agreed upon by both parties?
- Does the token contain unnecessary data that could be removed instead of encrypted?
- Is TLS independently used to protect all endpoints and transport paths?
- Does the API verify `iss`, `aud`, expiration, token type, and permissions after cryptographic verification?
- Is JWKS fetched from a trusted issuer and is there a key rotation plan?
- Are decryption keys protected and is logging of tokens/claims avoided?
- Have replay, token storage, revocation, and error handling been evaluated?

## Self-Check

1. In what primary security goal do JWS and JWE differ?
2. Why is a JWS payload readable even when its signature is valid?
3. What are the five parts of JWE Compact Serialization, and how does `alg` differ from `enc`?
4. Why is successful JWE decryption insufficient to conclude a token was issued by a trusted issuer?
5. How does a sign-then-encrypt nested JWT work?
6. After decrypting a JWE containing a JWS, what must the recipient verify before using the claims?
7. What different boundaries do TLS and JWE protect?
8. When is JWS sufficient, and when is there a specific reason to use JWE?
9. Why does encrypting a token not prevent replay if a bearer token is stolen?
10. How do `kid` and JWKS help select keys, and why must the JWKS source still be trusted?

JWS and JWE are not two different names for the same operation: JWS protects integrity and enables signature/MAC verification, whereas JWE keeps content confidential for recipients holding the matching decryption key. When both issuer verification and payload confidentiality are required, consider a sign-then-encrypt nested JWT; regardless of format, always verify issuer, audience, expiration, token type, and permissions, and protect keys according to the appropriate trust boundaries.
