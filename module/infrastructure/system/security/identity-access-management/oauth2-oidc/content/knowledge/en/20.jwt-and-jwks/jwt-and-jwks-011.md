# Never Design Custom Token Signing Mechanisms or Parsers

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then apply authorization code, PKCE, scope, access tokens, and ID tokens across web, mobile, and service applications. This lesson focuses on one principle when working with JWTs and JWKS: use battle-tested JOSE/JWT libraries to parse, sign, verify, and decrypt tokens. Hand-rolling signing algorithms, byte manipulation, parsers, or verification rules easily introduces subtle security bugs.

The principles in this lesson apply across all languages and platforms. Examples use generic terminology and pseudocode; exact API calls depend on each ecosystem's library.

## Why Should You Not Build Custom Token Mechanisms?

JWT (JSON Web Token) is a compact format for carrying a set of claims as JSON. A common JWT is represented via JWS, comprising header, payload, and signature separated by dots. Header and payload are Base64URL-encoded for convenient transport; this encoding is **not secret encryption**. Recipients can read the payload without a key. Signatures help detect token tampering and authenticate the issuing origin when properly checked.

JWE is the JOSE format used to encrypt content to protect confidentiality. Do not assume all JWTs are encrypted or that every three-part token is safe. You must know which token type the system issues and whether the library is processing JWS or JWE.

Custom implementations of Base64URL, header/payload concatenation, HMAC computation, hash invocation, or signature comparison can lead to bugs such as mishandling bytes, non-constant-time comparisons, accepting unexpected algorithms, skipping claim checks, or misparsing formats. Custom parsers can also diverge from standard libraries on edge cases like duplicate JSON keys, invalid data types, padding, encoding, and malformed token structures.

Another severe error is treating the ability to read a payload as proof that a token is valid. A `decode` function or parse operation usually only reads data. It does not prove the signature is valid, the token came from a trusted issuer, or the token was issued for the current service. Never use claims from an unverified token to make access control decisions.

## Selecting and Using a Vetted Library

Choose a JOSE/JWT library with an established maintenance track record, support for the standards in use, security patches, documentation on verification, and testing mechanisms. Check versions, maintenance status, security advisories, and how the library handles errors. Prefer libraries widely adopted by the community or platform vendor; do not pick one solely for a short API or easy-to-copy online examples.

The library should handle these sensitive tasks:

- Parsing JWS/JWE structures and JSON per specification while rejecting malformed tokens.
- Performing cryptographic algorithms and signature verification using vetted implementations.
- Restricting accepted algorithms per application configuration.
- Supporting key selection from JWKS, expiration checks, and claim validation rules.
- Returning explicit errors when signatures, keys, algorithms, or claims are invalid.

The application must still configure the right policy. A library cannot automatically know the issuer, audience, token type, scopes, or trust level suited to your system.

## Understanding the Role of JWKS and Signing Keys

JWKS (JSON Web Key Set) is a collection of keys represented in JWK format. Under an asymmetric signing model, the authorization server holds the private key to sign tokens; resource servers fetch the matching public key to verify signatures. The JWKS endpoint is typically published via the issuer's OIDC metadata using the `jwks_uri` field.

Common fields include:

| Field | Meaning and Usage |
|---|---|
| `kid` | Key identifier. The library uses it to select the matching key in JWKS. |
| `kty` | Key type, such as RSA or EC. |
| `use` | Intended key usage, typically `sig` for signing/verification. |
| `alg` | Algorithm bound to the key if published by the issuer. The application still needs its own list of permitted algorithms. |
| `n`, `e` | Public components of an RSA key. |
| `crv`, `x`, `y` | Curve and public coordinates of an EC key. |

A public JWKS serving verification should contain only public key information. Never put private keys or HMAC secrets in a public endpoint. Private keys must be protected with proper key management mechanisms, such as KMS or HSM, with least-privilege access and explicit rotation processes.

The application must retrieve `jwks_uri` from trusted issuer configuration or OIDC metadata verified over HTTPS. Never take an arbitrary key-fetch URL from a token header, such as `jku` or `x5u`, and make outbound network calls. Doing so can turn the token verification service into an internal URL fetcher or load attacker-controlled keys. Token headers are untrusted input until verification succeeds.

`kid` is only a key selection hint within a trusted key set. Never use the `kid` value as a file path, arbitrary query, or URL. If no matching key is found, or multiple matching keys exist such that the library cannot uniquely pick one, reject the token and log an appropriate event.

## Verifying Tokens Per Application Policy

A safe workflow has two parts: verify the signature with an appropriate key, then check claims per the token's intended usage. A valid signature alone is insufficient to grant access.

1. Identify the token type and issuer accepted by the endpoint. Configure issuer, audience, and token type from trusted sources.
2. Read the header using the library to extract necessary details like `kid` and `alg`, without trusting those values yet.
3. Permit only a preconfigured set of algorithms. Reject `none`, do not let the token choose the algorithm, and do not mix symmetric and asymmetric key handling.
4. Use the library's resolver to locate the key in the JWKS belonging to the configured issuer. Verify the signature using the library.
5. Only after the signature is valid, verify claims and enforce access control policies.
6. If any mandatory step fails, reject the token. Never fall back to a bypass-verification mode to keep the system running.

Important claims to examine:

| Claim | How to Check |
|---|---|
| `iss` | Must match the exact issuer trusted by the application. Do not accept arbitrary issuers merely because the signature is valid. |
| `aud` | Must contain the identifier of the API or client intended to receive the token. Tokens meant for another service must not be accepted interchangeably. |
| `exp` | The token must be unexpired at processing time. Application policy should mandate explicit lifetimes. |
| `nbf` | If present, accept the token only from this time onward; consider small, bounded clock skew. |
| `iat` | Check reasonable issuance time; token age may be capped per policy. |
| `sub` | Identifies the subject within the issuer's scope. Do not assume `sub` has global meaning across issuers. |
| `scope` or `roles` | Cross-check permissions required for the specific operation. A valid signature does not grant all permissions. |
| `jti` | Used when the system needs a token identifier or implements anti-replay; do not assume this claim is always present. |

For OIDC ID tokens, the client must also check that audience includes its own `client_id` and verify `nonce` if a nonce was sent in the authentication request. When an ID token has multiple audiences, apply `azp` rules per the OIDC specification. These rules depend on token type and OIDC flow; do not mechanically apply one check set to every JWT.

Access tokens and ID tokens serve different purposes. Access tokens represent resource access authorization and are checked by resource servers for audience, scope, or matching permissions. ID tokens provide authentication result info to OIDC clients. Never use an ID token as an access token to call APIs. OAuth 2.0 also permits opaque access tokens; in that case, the resource server must use an authorization-server-supported verification/introspection mechanism rather than attempting to parse the token as a JWT.

The example below illustrates a conceptual library invocation flow, not the API of a specific package:

```text
issuer = trusted_issuer_config
keyResolver = library.createJWKSResolver(
    jwksUri = issuer.metadata.jwks_uri,
    cachePolicy = bounded_cache_policy
)

claims = library.verifyAndValidate(
    token,
    keyResolver,
    allowedAlgorithms = ["RS256", "ES256"],
    expectedIssuer = issuer.id,
    expectedAudience = "https://api.example.test/orders",
    requiredClaims = ["iss", "sub", "aud", "exp", "iat"]
)

authorize(claims, requiredScope = "orders:read")
```

Function names and parameter structures are illustrative only. When implementing, use the chosen library's exact verification API and read the security defaults documentation for that version. If a library separates parse and verify steps, use unverified parse output solely to route to the verification step; never use it to grant access.

## Cache Management and Key Rotation

Issuers may change signing keys during operations. A safe rotation typically publishes the new public key in JWKS before starting to sign with the new key. During the transition window, JWKS can hold both old and new keys so previously issued tokens remain verifiable. Once tokens signed with the old key expire and the transition window ends, the issuer removes the old key.

Resource servers should use a bounded JWKS caching policy, respect reasonable cache headers, and handle refreshing keys when encountering an unknown `kid`. Avoid fetching JWKS on every request or letting a flood of tokens with random `kid`s trigger a query storm. Rate-limit refreshes, coalesce concurrent refreshes, and fetch only from a trusted `jwks_uri`. Do not retain old keys indefinitely; cache lifetimes must balance availability against key revocation speed.

If the JWKS endpoint is temporarily unreachable, behavior must follow designed policy. Applications may continue verifying using valid cached keys within permitted bounds. For an unknown `kid` when the new key set cannot be fetched, that token must be rejected. Never accept unverified signatures simply because the key service is failing.

## Common Mistakes and Mitigations

| Mistake | Consequence | Mitigation |
|---|---|---|
| Only decoding payload and trusting claims | Attackers can forge payloads with fake permissions. | Always verify signature and claims with a library before using data. |
| Accepting header algorithms without restriction | Can lead to weak algorithms, `none`, or key-type confusion. | Configure algorithm allowlists matching issuer and key type. |
| Checking only signature, skipping `iss` or `aud` | Valid tokens from another system can be used in the wrong place. | Strictly check issuer and audience per service. |
| Fetching keys from token-specified URLs | Can create SSRF or trust externally controlled keys. | Fetch JWKS only from trusted issuer metadata/configuration. |
| Using ID tokens to call APIs | Confuses token purposes and bypasses access token policies. | Enforce token type, audience, and scope checks at each component. |
| Caching keys too long or unlimited refreshes | Revoked keys stay trusted, or JWKS endpoint gets overloaded. | Enforce TTLs, refresh limits, and design key rotation flows. |
| Logging full tokens | Tokens can leak and be reused. | Redact tokens; log only correlation IDs, issuer, `kid`, and necessary error codes. |

## Testing Verification Behavior

Testing must include both valid tokens and tampered tokens. Use dedicated test tokens and keys; never put real tokens or private keys into source code, logs, or shared test datasets.

- Tokens with valid signatures, correct issuer and audience, and unexpired lifetimes must be accepted if scopes satisfy requirements.
- Modifying a single byte in the payload or signature must cause verification to fail.
- Expired tokens, tokens with future `nbf`, wrong issuer, or wrong audience must be rejected.
- Disallowed algorithms, `alg: none`, incompatible key types, or invalid signatures must be rejected.
- Non-existent `kid` must trigger a bounded refresh workflow; if still missing, the token is rejected.
- During key rotation, new and old tokens are accepted only within the policy-permitted timeframe.
- For OIDC, test audience, nonce, and additional ID token conditions; for APIs, test scopes or access permissions.
- Malformed tokens, missing mandatory claims, or anomalous data types must be handled as invalid input without exposing stack traces or secrets.

## System Adoption Workflow

When onboarding a new issuer, development teams should define in advance the issuer and audience, token types accepted by each endpoint, permitted algorithms, JWKS source, cache policy, token lifetimes, and handling when keys change. Then configure the shared library at the application's authentication boundary. Business APIs receive standardized verification results and enforce authorization by scope or role.

In multi-service systems, each resource server must verify its own audience and grant only necessary permissions. Do not forward a token to another service if the token was not issued for that service; when calling downstream services, use an appropriate token-issuance mechanism such as token exchange or a designed delegation flow. Protect tokens with TLS, restrict storage locations, avoid putting tokens in URLs, and never log tokens.

The overarching principle is to let standard libraries handle formatting and cryptography, while the application remains responsible for defining who is trusted, whom tokens are intended for, and which actions tokens authorize. This separation keeps JWT/JWKS verification consistent across web apps, mobile backends, and services while reducing the risk of cryptographic bugs from custom implementations.
