# Preventing algorithm confusion and token type confusion

JWTs are commonly used to carry identity, permissions, and context among clients, identity providers, and APIs. Digital signatures detect token tampering, but only when the resource server verifies the token using the right algorithm, the right key type, and the intended purpose. If an API lets a token dictate the algorithm or accepts one type of JWT in a context not meant for it, an attacker can make a token valid in one system be interpreted as a privileged credential in another.

Two defect classes to control are **algorithm confusion** and **token type confusion**. Algorithm confusion happens when a verifier accepts a verification method different from the algorithm and key type the system expects. Token type confusion happens when a JWT issued for one purpose—such as UI login or password reset—is accepted as an access token to call APIs. Both stem from the verifier failing to bind tokens to an explicit verification contract.

## 1. JWT headers are untrusted input

A compact JWS-formatted JWT typically has three Base64URL parts separated by dots:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

For example, a header may contain:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "orders-signing-2026-02"
}
```

- `alg` declares the algorithm used to create the signature.
- `typ` describes the content/token type per system or profile conventions.
- `kid` hints which key from the configured key set should be used for verification.

These fields reside in the protected header and are integrity-protected by the signature once the token is verified. However, prior to successful verification, they remain sender-controlled input. An attacker can craft tokens with arbitrary `alg`, `kid`, `typ`, `jku`, or `x5u` values. Never trust those values solely because they appear inside a structurally valid JWT.

The payload is likewise untrusted before signature verification. Never use `sub`, `role`, `scope`, `tenant_id`, `iss`, or `aud` from the payload to grant permissions prior to signature verification and mandatory claim checks.

## 2. What is algorithm confusion?

Algorithm confusion happens when a verifier accepts an algorithm based on untrusted token fields or uses the wrong key type for the requested algorithm. The classic bug occurs when a system issues JWTs signed with RSA, such as `RS256`, yet the verifier allows a token to switch to an HMAC algorithm like `HS256`.

With RSA signatures, the server uses a private key to sign and a public key to verify. With HMAC, the same secret both creates and verifies the MAC. If a library or verification code takes the RSA public key and interprets its raw bytes as an HMAC secret when a token declares `HS256`, an attacker can use the publicly known RSA public key to forge an HMAC signature. If the verifier accepts that signature, the attacker can freely alter the payload—such as changing `sub` or `role`—and mint fake tokens.

This does not mean every JWT library is vulnerable. The risk arises when applications configure verifiers too broadly, invoke APIs that do not distinguish key types, or let `alg` inside the token dictate how keys are processed. Proper library configuration is a critical part of the security boundary.

### 2.1. Example of dangerous configuration

An unsafe logic pattern is:

```java
// Dangerous pseudocode: do not use token headers to decide
// allowed algorithms or how verification keys are interpreted.
String algorithm = unverifiedJwt.header("alg");
verify(unverifiedJwt, configuredKeyBytes, algorithm);
```

Problems:

- Callers can choose `alg` by modifying the protected header and re-signing the token.
- The verifier accepts multiple algorithms even though the issuer issues only one.
- The same `key` variable can be interpreted as either an RSA public key or an HMAC secret.
- A token can enter a weaker verification branch unintended by the designer.

Another dangerous variant is allowing the `none` algorithm or accepting empty signatures when the application requires signed tokens. For API access tokens, never enable unsigned modes unless a specialized profile is explicitly designed, bounded, and reviewed; most systems should reject them.

## 3. Pin algorithms and enforce the right key type

Resource servers must configure accepted algorithms from the application's trust policy, never deriving allowed algorithms from the token. If the issuer signs access tokens with `RS256`, the verifier should accept only `RS256` for that profile. Never automatically accept `HS256`, `none`, `ES256`, or other algorithms simply because the library supports them.

| Algorithm | Verification key type | Rule to enforce |
|---|---|---|
| `RS256` | RSA public key | Verify RSA signatures only with a matching public key; private key stays only on the signer |
| `PS256` | RSA public key | Configure exact RSA-PSS parameters and accept only when permitted by profile |
| `ES256` | EC public key on the appropriate curve | Use only EC keys compatible with the algorithm and library |
| `HS256` | Shared secret | Use only a sufficiently strong, separately managed HMAC secret; never use a public key as a secret |
| `none` | No key/signature | Reject for access tokens requiring signatures |

Never reuse the same key material across different algorithm families. Never convert an RSA public key into an HMAC secret, and never share one shared secret across multiple issuers or token purposes if separation is possible. Keys should carry metadata for algorithm, key type, issuer, purpose, and usage lifetime.

### 3.1. Expected algorithms must come from trusted configuration

A verifier must know in advance:

- Which issuer is permitted to issue tokens for this API.
- Which token profile the endpoint accepts.
- Which algorithm or set of algorithms is permitted for that profile.
- The trusted source of public keys or verification secrets.
- The exact audience of the resource server.

Never configure a verifier to "accept any algorithm supported by the library." If multiple issuers or algorithms must be supported during a transition, create explicit per-issuer/key-set configurations and restrict algorithms per key. Never let a token expand the accepted algorithm set.

### 3.2. Do not trust `kid` to select arbitrary paths or key sources

`kid` is only a hint to look up a key within a trusted key set. Use it to find an entry in a JWKS fetched from the configured issuer—never concatenate `kid` into file paths, table names, SQL queries, or arbitrary URLs.

Do not load keys from token-supplied `jku` or `x5u` headers without strict allowlisting and independent source verification. If a verifier fetches URLs from tokens directly, attackers can redirect it to attacker-controlled servers or internal addresses, creating SSRF risk and replacing trust anchors. JWKS URLs should come from trusted issuer metadata, be accessed over TLS, and have explicit caching/rotation policies.

If `kid` is missing, duplicated, or maps to a key with an incompatible type/algorithm, reject the token. Never fall back to "trying every key and algorithm" unboundedly.

## 4. What is token type confusion?

A system may issue multiple valid JWTs serving different purposes:

- Access tokens for clients calling resource servers.
- ID tokens for clients confirming user login under OIDC.
- Refresh tokens for obtaining new access tokens.
- Password reset tokens for resetting passwords.
- Email verification tokens for verifying email addresses.
- Service tokens or internal tokens between workloads.
- Short-lived tokens for workflows such as approvals or account linking.

Token type confusion happens when an endpoint checks only "valid JWT signature" and accepts a token meant for another purpose. For example, an API accepts an ID token instead of an access token; a password reset endpoint accepts an access token; or an internal service accepts a token issued for the frontend.

A JWT with a valid signature does not automatically mean it may be used everywhere. A signature only proves the token was created by the key holder using that algorithm and has not been altered. The verifier must also check whether the token has the right type, issuer, audience, and purpose for the endpoint.

### 4.1. Access tokens and ID tokens are not interchangeable

In OpenID Connect:

- ID tokens are issued to OIDC clients so the client learns the user authentication outcome; `aud` typically contains the client ID.
- Access tokens are issued so clients can access a resource server; `aud` must match the receiving API per the profile/issuer in use.

If `orders-api` accepts an ID token with `aud=web-client`, the API may mistakenly authenticate a token intended for the frontend app. Even if `sub` matches, the token was not issued for that API.

Resource servers must check their own audience and the access token profile committed by the issuer. Never use an ID token as a bearer credential to call APIs merely because it is a valid JWT.

### 4.2. Internal tokens also need distinct boundaries

A password reset token may contain a valid subject and expiration, yet its authority should be restricted strictly to the password reset endpoint. If a business API accepts that token as an access token, anyone holding a reset link could gain permissions beyond the original intent.

Similarly, email verification tokens, invitation tokens, magic link tokens, or service-to-service tokens must not be substituted for general access tokens. Each type needs its own profile, audience, lifetime, and validation rules.

## 5. Using explicit typing and mutually exclusive validation rules

One way to prevent token type confusion is clearly declaring token types and ensuring each verifier enforces distinct rules. JWT Best Current Practice recommends using explicit typing when appropriate and mutually exclusive validation rules among JWT types that could be confused.

### 5.1. Checking `typ` after signature verification

Protected headers can use `typ` to declare the token type. For instance, the OAuth 2.0 JWT access token profile can use `at+jwt`. Other systems may define custom types for internal tokens.

Verifiers should validate `typ` against the profile accepted by the endpoint. However:

- `typ` does not replace signature verification.
- Never trust `typ` before the token is verified.
- Do not rely solely on `typ` if token types still share issuers, audiences, keys, and claim rules.
- Define clear compatibility rules when an issuer emits tokens under an older profile.

### 5.2. Using dedicated purpose claims when needed

An issuer can add claims such as `token_use`, `purpose`, or `credential_type` to distinguish access tokens, reset tokens, and service tokens. Example:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "token_use": "access",
  "scope": "orders:read",
  "exp": 1795003600
}
```

This claim is meaningful only after the signature is verified and the issuer is trusted. Do not add a claim and assume all older tokens already carry it; specify issuer behavior, transition periods, and handling when the claim is missing.

### 5.3. Validation rules must be mutually exclusive

For example, an access token verifier may require simultaneously:

- Exact issuer matching the identity provider.
- Audience containing the resource server itself.
- Algorithm and key type matching the profile.
- `typ` matching the access token profile if required.
- `token_use=access` if the issuer emits this claim.
- Valid `exp`, `nbf`, and time claims.
- Scopes/permissions matching the endpoint after token verification.

A reset token verifier needs a distinct audience such as `password-reset`, a distinct purpose such as `password_reset`, a short lifetime, and very narrow permissions. Never build a single "generic JWT" verifier that accepts both types and relies on controllers remembering to tell them apart.

## 6. Enforcing issuer, audience, and time claims

Checking a valid signature alone is insufficient. After verifying the signature, validate mandatory claims per profile:

| Claim | Meaning | Validation needed |
|---|---|---|
| `iss` | Issuer that minted the token | Exact match against configured issuer; never accept arbitrary issuers |
| `aud` | Intended recipient of the token | Must contain the current API's audience per profile |
| `exp` | Expiration timestamp | Reject expired tokens; allow only small clock skew per policy |
| `nbf` | Not-before timestamp | Reject tokens before this time beyond defined clock skew |
| `iat` | Issued-at timestamp | Sanity check if required by profile; avoid tokens issued in the future |
| `jti` | Token identifier | Can be used for revocation/replay control where implemented |
| `sub` | Subject | Interpret per issuer and token type; do not assume a human user in all tokens |
| `scope` / `roles` | Granted permissions | Use only after token verification; continue endpoint/resource authorization |

Never skip `aud` solely because the issuer matches. One issuer may issue tokens for many clients and APIs; each API must verify the token was meant for itself. Never use `sub` or roles as a substitute for audience.

In multi-issuer systems, issuer lists and JWKS endpoints must come from trusted configuration or a controlled tenant registration workflow. If an unverified `iss` claim selects configuration, use it only as a lookup key in a fixed allowlist, then still verify the signature and exact issuer match. Never fetch arbitrary issuer or JWKS URLs from tokens.

## 7. Separating key sets and verifiers by token purpose

The strongest boundary is often avoiding shared keys and verifiers across token types. Separation can look like:

| Token | Signing key/profile | Audience | Verifier |
|---|---|---|---|
| Access token for Orders API | Access-token issuer key set, pinned algorithm | `orders-api` | Orders resource server |
| ID token for web client | Identity provider OIDC key set/profile | `web-client` | OIDC client |
| Password reset token | Separate key or profile | `password-reset` | Password reset endpoint |
| Service token | Separate key set or workload identity | `inventory-service` | Inventory service |

If one issuer shares a key set for operational reasons, still separate algorithms, audiences, types, and validation rules. Nevertheless, separate keys per purpose reduce the risk of one token type being mistakenly accepted by another verifier.

Do not issue broad multi-API tokens solely for integration convenience. Narrow audiences and least-privilege scopes limit blast radius if a token leaks or reaches the wrong service.

## 8. Secure JWT verification workflow

A verifier should execute steps according to a preconfigured profile:

1. Bound token size and parse the compact structure; reject malformed inputs.
2. Read the unverified header only to obtain bounded lookup hints such as `kid`; never grant permissions from header or payload.
3. Select issuer/key set from trusted configuration, never from arbitrary URLs inside the token.
4. Verify the header algorithm matches the verifier's configured allowlist.
5. Select the key by `kid` in the trusted key set and verify key type compatibility with the algorithm.
6. Verify the signature; reject missing signatures, invalid signatures, or unsupported algorithms.
7. Validate `iss`, `aud`, `exp`, `nbf`, and mandatory claims.
8. Validate token type/purpose for the endpoint or resource server.
9. Construct the principal from verified claims.
10. Enforce functional, object-level, attribute-level, and business-state authorization.

Some libraries need to read `kid` or `iss` before verification to select a key. That is safe only when unverified values act as selectors within a bounded configuration set, never to trust an issuer or access arbitrary resources. Perform no side effects before all mandatory verification checks complete.

```mermaid
flowchart TD
    A[Receive bearer token] --> B[Bound size and parse]
    B --> C[Read untrusted header]
    C --> D[Select issuer and JWKS from trusted config]
    D --> E{alg in allowlist?}
    E -->|No| X[Reject]
    E -->|Yes| F[Look up kid in key set]
    F --> G{Key type compatible?}
    G -->|No| X
    G -->|Yes| H[Verify signature]
    H --> I{Signature valid?}
    I -->|No| X
    I -->|Yes| J[Validate iss, aud, and timestamps]
    J --> K[Validate typ and purpose]
    K --> L[Build principal]
    L --> M[Authorize by endpoint and resource]
```

## 9. Example profile-based verifier configuration

The pseudocode below shows conditions that must be pinned in configuration. Builder names are illustrative only, not tied to a specific library API:

```java
JwtVerifier ordersAccessTokenVerifier = JwtVerifier.builder()
    .trustedIssuer("https://identity.example.test")
    .trustedJwksUri("https://identity.example.test/.well-known/jwks.json")
    .allowedAlgorithms(Set.of("RS256"))
    .requiredAudience("orders-api")
    .requiredType("at+jwt")
    .requiredClaim("token_use", "access")
    .requireExpiration()
    .validateNotBeforeWhenPresent()
    .build();
```

The key takeaway is that `allowedAlgorithms`, issuer, JWKS URI, and audience come from trusted deployment configuration. Header `alg` is only checked against the allowlist; `kid` is only looked up in the configured JWKS; `typ` and `token_use` are trusted only after signature and issuer verification pass.

When using Spring Security Resource Server or another JWT library, configure decoders with explicit signature algorithms, issuers, and audience validators. Avoid sharing a single generic decoder with a broad algorithm list across endpoints that serve different token purposes.

## 10. JWKS management and key rotation

JWKS is the public key set published by an issuer for resource servers to verify signatures. Using JWKS does not guarantee safety if the JWKS URL or contents are untrusted.

Principles to follow:

- Configure issuer and JWKS URI from trusted sources; never treat `jku`/`x5u` inside tokens as free-form URLs.
- Fetch JWKS over TLS and verify hostnames/certificates like any standard HTTPS client.
- Cache key sets with reasonable TTLs, size limits, and clear refresh error handling.
- `kid` must map uniquely to a key in the set; reject incompatible keys.
- Never automatically trust a new key just because it appears in a response from a token-specified URL.
- Plan rotation overlap: generate new key, publish JWKS, switch issuer signing to new key, retain old public key long enough for valid tokens, then remove it.
- On key compromise, maintain emergency revocation and cache invalidation/denylist procedures per risk.

Never log private keys, shared secrets, or full tokens while debugging JWKS. Log `kid`, configured issuer, and verification outcomes at an appropriate level for investigation.

## 11. Token type validation in real-world flows

### 11.1. Resource servers accept only access tokens

`orders-api` should accept only access tokens issued for `orders-api`. It must not accept web-client ID tokens, refresh tokens, password reset tokens, or tokens for other services. Having the same issuer and a valid signature is insufficient.

### 11.2. Password reset tokens are single-purpose for resets

Password reset tokens should have a dedicated audience/purpose, short lifetime, and binding to the user and reset request state. The reset endpoint must not accept access tokens as reset proof unless the flow design explicitly specifies so. After successful use, invalidate the token or prevent reuse per chosen mechanism.

### 11.3. Service-to-service tokens

A token meant for `inventory-service` must not be accepted by `orders-api` merely because the same issuer signed it. Audience, client identity, scopes, and profile must match the receiving service. Where workloads can use mTLS or workload identity, combine them to bind credentials to specific workloads.

### 11.4. Multi-purpose tokens within one application

If a system has invitation tokens, email verification tokens, and access tokens, do not expose a single generic "verify JWT" endpoint returning an authorized principal based on payload fields. Each flow requires its own verifier and command; an invitation token must never turn into a long-lived login session.

## 12. Testing algorithm confusion and token type confusion

Tests must intentionally craft invalid tokens in a test environment and verify every verifier rejects them properly. Do not test only happy-path valid tokens from the issuer.

| Test case | Outcome to verify |
|---|---|
| Token using correct algorithm and key | Verifies successfully if all claims are valid |
| Switch `alg` from `RS256` to `HS256` | Rejected; verifier does not interpret RSA public key as HMAC secret |
| Token with `alg=none` or empty signature | Rejected |
| Algorithm outside allowlist | Rejected before creating principal |
| Missing or duplicate `kid` | Rejected; no arbitrary fallback |
| Key with `kty`/curve incompatible with `alg` | Rejected |
| Header containing `jku` or `x5u` pointing to unfamiliar URL | Does not fetch arbitrary URL; uses only trusted JWKS |
| ID token sent to resource server | Rejected due to invalid audience/type/profile |
| Access token sent to password reset endpoint | Rejected due to invalid purpose/audience |
| Reset token sent to business API | Rejected |
| Service token for another API | Rejected due to audience or client profile |
| Wrong `iss` | Rejected |
| `aud` missing current API | Rejected |
| Expired `exp` or future `nbf` | Rejected per defined clock skew |
| Missing required `typ` or `token_use` | Rejected per profile |
| Valid token missing required scope | Authentication succeeds, authorization is denied |
| Key rotation during overlap | New key and still-valid old tokens both behave as planned |
| JWKS endpoint error or key fetch failure | Never falls back to weaker algorithms or keys |

Include regression tests per resource server, not only in shared libraries. One API's configuration may differ from another's; a new route or service could accidentally use a default decoder. Verify response status, that no principal is created on invalid tokens, and that no side effects occur.

## 13. Logging and error handling

Token verification errors should be logged with enough detail to spot misconfiguration or attacks without exposing credentials.

Safe to log:

- API/resource server and verifier profile.
- Sanitized `kid` or issuer selector.
- Error category such as unsupported algorithm, unknown key, invalid signature, wrong audience, or wrong token type.
- Correlation ID, timestamp, and rejection outcome.

Never log full JWTs, access tokens, refresh tokens, HMAC secrets, private keys, or sensitive claim contents. Caller responses should use generic authentication error messages without disclosing key details or internal verification configuration.

Monitor spikes in rejections for unfamiliar `alg`, nonexistent `kid`, wrong issuer/audience, or wrong token type. These can indicate client misconfiguration, tokens replayed against the wrong system, or probing.

## 14. Implementation checklist

Before promoting a JWT verifier to production, confirm:

- [ ] Algorithms are pinned from trusted configuration; tokens never decide accepted algorithms.
- [ ] `none` and empty signatures are rejected for standard access tokens.
- [ ] Each algorithm accepts only compatible key types and key parameters.
- [ ] RSA public keys are never treated as HMAC secrets; keys are never reused across algorithm families.
- [ ] `kid` looks up keys only in a trusted key set; never concatenated into file paths, SQL, or arbitrary URLs.
- [ ] `jku`/`x5u` from tokens are never used to fetch arbitrary keys.
- [ ] Issuer and audience are validated exactly.
- [ ] Token type/purpose is explicitly enforced via profile, `typ`, and/or required claims.
- [ ] Access tokens, ID tokens, refresh tokens, reset tokens, and service tokens have mutually exclusive validation rules.
- [ ] `exp`, `nbf`, `iat`, and clock skew are handled per policy.
- [ ] Principals are constructed only after signature and claim validation succeed.
- [ ] Functional, object-level, attribute-level, and state authorization still run after authentication.
- [ ] JWKS caching, rotation, key compromise, and key-fetch failures have explicit behaviors.
- [ ] Negative tests cover algorithm confusion, type confusion, wrong audience, wrong issuer, and key mismatches.
- [ ] Logs record error categories without logging tokens or key material.

## 15. Design principles

Treat every JWT received from a client as untrusted input until a preconfigured profile verifies it. Pin algorithms, enforce key types, look up `kid` only in trusted key sets, and never fetch arbitrary key URLs supplied by tokens. Once the signature is valid, validate issuer, audience, timestamps, and token type before creating a principal.

Separate verifiers by intended use. API access tokens, client ID tokens, reset tokens, and service tokens need appropriate, mutually exclusive audiences, types/purposes, key profiles, and validation rules. Finally, a valid token only proves a credential is accepted in a context; the API must still enforce specific permissions on endpoints and business data.

**A secure JWT is not merely a JWT with a valid signature. It must be verified with the right algorithm, the right key, the right issuer, the right audience, and the right token type for the exact resource server receiving it.**
