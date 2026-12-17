# Never Treat Payload Decoding as Valid Verification

An OpenID Connect (OIDC) ID token typically uses the JWT format. A client can split a JWT into its header and payload and Base64URL-decode them to read claims such as `sub`, `email`, `iss`, or `exp`. That operation only **reads the contents**. It does not prove the token was issued by a trusted OpenID Provider, does not prove the signature is valid, does not prove the token was issued for the current client, and does not prove the token is still active.

An attacker can craft a JWT with the payload `{"sub":"admin","role":"administrator"}` and Base64URL-encode it into a string shaped like a JWT. If an application merely decodes the payload and trusts the claims, the attacker can spoof identities or privileges. Even a signed JWT is trustworthy only after the client verifies the signature using a key belonging to a trusted issuer and validates all claims per OIDC.

In the OIDC Authorization Code Flow, the ID token is returned at the token endpoint after the client exchanges the authorization code. The client must validate the ID token before using it to establish identity or create a login session. This workflow applies broadly across web, SPA, mobile, and services, independent of programming language or framework.

## Reading a JWT Differs from Validating a JWT

A compact JWS-formatted JWT typically has three dot-separated segments:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

- **Header** describes the token type and protection algorithm, usually containing `alg` and optionally `kid`.
- **Payload** contains claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`.
- **Signature** is computed over the encoded header and payload according to the selected algorithm. The client verifies the signature with the matching key.

Base64URL is a reversible encoding format, not encryption. Anyone holding a JWS can read its header and payload without a signing key. A digital signature detects tampering and confirms the token was created by the party holding the corresponding signing key; signing does not hide the contents.

| Action | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Splitting a JWT into three parts | The string has compact JWS structure. | That the token has a valid signature or was issued by a trusted issuer. |
| Decoding header/payload | Base64URL-encoded fields can be read. | That claims are truthful, untampered, or intended for the current application. |
| Validating JSON and data types | The payload parses into the expected schema. | That the token is unexpired or authorizes API access. |
| Verifying signature with a trusted key | Header/payload match the signature under the verified algorithm and key. | That the token is automatically valid for every app, every API, or every purpose. |
| Verifying signature and all OIDC claims | The token satisfies the configured authentication conditions for the client. | That the user is authorized on all business resources. |

Consequently, never use `decode`, `parse`, or `base64url_decode` as a validation step. Use a JWT/OIDC library capable of verifying signatures and enforcing OIDC rules, or a vetted equivalent implementation. Avoid writing a minimal custom JWT parser just to extract a few claims.

## In What Context Is an ID Token Validated?

An ID token is an authentication message intended for an OIDC client. It tells the client which subject the issuer authenticated and which client the result was issued for. Therefore, validity is always bound to a specific context:

- **Issuer:** the client must know upfront which OpenID Provider is trusted. Never select an issuer solely from an unverified `iss` claim.
- **Client:** the ID token's audience must contain the `client_id` of the validating client.
- **Transaction:** if the authorization request sent `nonce`, the ID token must contain a `nonce` matching that transaction.
- **Time:** the token must not be expired, and authentication recency requirements must be satisfied.
- **Algorithm and key:** the signature must be valid under a permitted algorithm and a key belonging to the trusted issuer.

An ID token valid for application A is not automatically valid for application B. A token with a valid signature whose `aud` does not include the current client must be rejected. Likewise, a token from another issuer, an expired token, or a token with a mismatched nonce must never be used to sign in.

## ID Token Validation Workflow

In the Authorization Code Flow, the client receives the ID token from the token endpoint. The validation workflow should follow a controlled order combining issuer metadata, public keys, and stored transaction values.

```mermaid
flowchart TD
    A[Receive ID token from token endpoint] --> B{Is token encrypted?}
    B -- Yes --> C[Decrypt with configured private key]
    B -- No --> D[Safely parse JWT structure]
    C --> D
    D --> E[Check algorithm and select key from trusted JWKS]
    E --> F{Signature valid?}
    F -- No --> X[Reject token]
    F -- Yes --> G[Verify iss and aud]
    G --> H[Verify exp, iat, and time conditions]
    H --> I[Verify nonce and required auth conditions]
    I --> J{All conditions pass?}
    J -- No --> X
    J -- Yes --> K[Accept identity and create app session]
```

Key steps:

1. **Obtain the issuer from trusted configuration.** The issuer should be declared via onboarding or administrative configuration. If using OIDC Discovery, the client fetches metadata over HTTPS from the verified issuer and verifies that the `issuer` field in the document matches configuration exactly.
2. **Handle encryption if present.** An ID token may be encrypted per registered algorithms. When receiving a JWE, the client decrypts using its configured private key; for a nested JWS inside a JWE, proceed to verify the inner JWS signature. JWE decryption does not replace signature and claim validation.
3. **Parse the token strictly.** Validate structure, segment count, data types, and headers against supported formats. Reject malformed structure, missing mandatory fields, or wrong value types.
4. **Select a permitted algorithm.** Enforce the algorithm allowlist configured for the client/provider and profile. Never let the token select an algorithm outside the allowlist; reject `alg=none` and unapproved algorithms.
5. **Retrieve keys from the trusted issuer's JWKS.** Use `jwks_uri` from verified metadata. Select a compatible key by `kid`, key type, intended use, and algorithm. Then verify the signature over the exact JWS header/payload bytes.
6. **Verify issuer and audience.** The `iss` claim must match the configured issuer exactly. The `aud` claim must contain the current application's `client_id`. When multiple audiences exist, handle `azp` per OIDC rules; if `azp` appears, verify it matches the current client.
7. **Verify time claims.** `exp` must be in the future. `iat` must be reasonable under recency and clock-skew policies. If `nbf` is present, accept only after the effective start time. Clock skew should be small and explicitly configured.
8. **Verify nonce and authentication conditions.** If the authorization request sent a nonce, the `nonce` claim must match the value saved for the transaction. If `max_age` was sent, verify `auth_time`; if an authentication level was requested, evaluate `acr` against the agreed profile.
9. **Verify subject and dependent claims.** `sub` must be a valid subject identifier. If calling UserInfo, the returned `sub` must match `sub` in the ID token. Use optional claims such as email or roles only according to the contract and corresponding verification status.
10. **Create a session only after all mandatory checks succeed.** If any mandatory step fails, reject the ID token and do not establish a session based on it.

## Verifying Signatures Properly with JWKS

OpenID Providers typically publish public keys via a JSON Web Key Set (JWKS). Discovery metadata provides `jwks_uri`; the client downloads the JWKS over HTTPS and uses the matching key to verify the ID token signature.

Abbreviated metadata example:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json"
}
```

Example of a public JWK inside a JWKS:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-2026-01",
      "alg": "RS256",
      "n": "PUBLIC_MODULUS_VALUE",
      "e": "AQAB"
    }
  ]
}
```

The values above illustrate structure only. A JWKS is trustworthy only when fetched from the `jwks_uri` associated with a verified issuer. The `kid` field in the JWT header only helps select a key within the trusted key set; it does not by itself prove token origin.

Key selection and usage principles:

- Fetch JWKS only from the URI in verified issuer metadata or administratively managed trusted configuration.
- Do not fetch keys from `jku`, `x5u`, or arbitrary URLs inside a JWT header unless an explicit trust mechanism is defined. Allowing a client to fetch token-supplied URLs can introduce SSRF or verify with attacker keys.
- Select a key matching `kid`, `kty`, `use`, `key_ops`, and `alg` when those fields are present; never misuse an encryption key as a signature verification key.
- Permit only configured algorithms compatible with the key. Never read the algorithm from the header and accept it unconditionally.
- Cache JWKS with a bounded lifetime. On an unknown `kid`, refresh the JWKS once per cache/rotation policy and re-verify; if still no matching key exists, reject the token.
- Never accept an invalid signature simply because the JWKS endpoint is temporarily unreachable. Valid cached keys may be used per policy; if verification cannot be completed, fail closed.
- Support key rotation: an issuer may publish both old and new keys during a transition window. Clients should not hardcode a single `kid` if the provider rotates keys.

In multi-issuer or multi-tenant deployments, metadata/JWKS caches must be partitioned by issuer. Never use keys fetched from issuer A to verify a token from issuer B simply because both use the same algorithm or `kid` value.

## Algorithm Allowlists and Preventing JWT Confusion

The JWT header is data supplied by the token sender. A client may read `alg`, `kid`, `typ`, or other fields prior to verification, but must never treat them as trusted directives. Client configuration is the sole authority deciding which algorithms are accepted.

Common algorithm pitfalls:

- Accepting `alg=none`, allowing unsigned tokens to be trusted by the application.
- Letting the token pick an algorithm the client did not configure.
- Mixing up symmetric and asymmetric keys, leading to algorithm confusion.
- Using the same validator for ID tokens and access tokens despite differing audiences, claims, and purposes.
- Accepting tokens with valid signatures without verifying issuer or audience.

Clients should explicitly configure ID token signing algorithms agreed upon during client registration or per deployment profile. Common algorithms include RS256, PS256, or ES256 depending on provider capabilities and policy. Never select an algorithm merely because it appears in the header. If the provider changes algorithms, that change must be governed via metadata/configuration and the allowlist.

`typ` can help distinguish JWT types when specified by a profile, though you should not assume every ID token shares the exact same header value if the spec does not mandate it. More importantly, use a validator tailored to the OIDC context: issuer, audience, mandatory claims, expiration, nonce, and issuer keys. Never reuse an access token validator for ID tokens or vice versa.

## Validating OIDC Claims

A valid signature confirms only that token contents were not altered since being signed by the key holder. The client must still inspect claims to determine whether the token belongs to the current transaction.

| Claim | Check |
| --- | --- |
| `iss` | Must match the configured issuer and trusted metadata exactly. Never strip paths, swap host aliases, or arbitrarily normalize strings. |
| `sub` | Subject identifier scoped to the issuer. Must be a valid value; use the `(iss, sub)` pair for account linking. |
| `aud` | Must contain the current client's `client_id`. May be a single string or a list of audiences. |
| `exp` | Expiration time. Token is invalid past this time, optionally accounting for small clock skew per policy. |
| `iat` | Issuance time. Check data type and plausibility against current time, token age policy, and clock drift. |
| `nonce` | If the request sent a nonce, the token must contain a `nonce` matching the stored transaction exactly. |
| `azp` | If present, must match `client_id`. When multiple audiences exist, the client should check `azp` per OIDC rules. |
| `auth_time` | Check when the client requested `max_age` or needs assurance that authentication is fresh enough. |
| `acr` | Accept only authentication levels/contexts satisfying the profile or policy agreed with the provider. |
| `amr` | May indicate authentication methods, though semantics and assurance levels must be determined per provider/profile. |
| `at_hash`, `c_hash` | Validate when required by the flow/profile and emitted; never apply mechanically as mandatory for every Code Flow. |

Not every claim appears in every ID token. `iss`, `sub`, `aud`, `exp`, and `iat` are core ID token claims. `nonce`, `auth_time`, `acr`, `amr`, `azp`, and profile claims are conditional or depend on request/profile settings. Clients must distinguish mandatory OIDC requirements from optional claims and organizational policies.

### Issuer and Subject

`sub` is meaningful only within the scope of `iss`. Two providers may issue `sub` `12345` to two completely different individuals. A provider may also use pairwise subjects, giving the same person different subjects across different clients or sectors. Therefore, the account-linking key should be the `(iss, sub)` pair—never `sub`, email, or display name alone.

Do not automatically merge accounts simply because the email in an ID token matches an internal email. An email may be unverified, changed, or recycled under provider policy. When using email, check `email_verified` and enforce a verified account-linking workflow.

### Audience and Authorized Party

`aud` identifies the intended recipient of the ID token. The client must verify that `aud` contains its exact `client_id`. If the token contains multiple audiences, the client should check `azp`; if `azp` is present, its value must match the current client. Never accept a token merely because `aud` contains an API or another client.

Audience validation defends against token substitution and cross-client confusion. A token issued for application A must not be used to sign into application B simply because both applications trust the same issuer.

### Time and Authentication Recency

The client must reject tokens expired per `exp`. `iat` helps assess when the token was issued and whether it is too old under policy. If `nbf` is present under the active JWT profile, do not accept the token before its effective time.

Small clock skew may be configured to tolerate clock drift across systems, but never use a large skew to extend token lifetimes. Server clocks should be synchronized using a reliable time source.

If the client sent `max_age`, the provider must supply `auth_time` so the client can verify authentication recency. If the application requested an authentication level via `acr_values`, verify the `acr` claim against the profile and provider contract; never treat sending the request parameter as proof that the level was achieved.

### Nonce and Transaction Binding

The client generates a random nonce for each OIDC authorization request, stores it bound to the transaction, and compares it against the `nonce` claim in the ID token. If the request sent a nonce and the token omits it or holds a different value, reject the token.

Nonce detects replayed ID tokens or tokens bound to the wrong transaction. It does not replace `state`, PKCE, or signature verification. The client must still validate `state` on callback, `code_verifier` during token exchange, and the ID token's signature/claims after receiving it.

## Signed vs. Encrypted ID Tokens

OIDC ID tokens are usually JWTs signed with JWS. Providers and clients can also configure JWE encryption per registered capabilities. JWS protects integrity and origin under the signing key; JWE protects confidentiality against parties lacking the decryption key.

| Token Form | Characteristics | Handling |
| --- | --- | --- |
| Compact JWS | Typically three parts; payload is readable. | Verify signature with trusted public key, then check claims. |
| Compact JWE | Five parts; contents are encrypted. | Decrypt with configured private key; continue processing inner contents per profile. |
| Nested JWT (JWS inside JWE) | Token is signed and then encrypted. | Decrypt the outer layer, then verify the inner JWS signature and check claims. |

Never confuse decryption with verification. JWE decryption lets the client read the contents; if the nested token is signed, the client must still verify the signature. For ID tokens signed and encrypted per OIDC, both steps must be performed under the registered algorithms.

## Distinguishing ID Token Validation from Access Token Checking

ID tokens and access tokens serve different purposes, so their validation rules differ as well.

| Criterion | ID Token | Access Token |
| --- | --- | --- |
| Consumer | OIDC client | Resource server/API |
| Audience | OIDC client's `client_id` | Target resource/API |
| Purpose | Confirms authentication result and subject | Grants access to resources per grant |
| Key claims | `iss`, `sub`, `aud`, `exp`, `iat`, nonce if applicable | Per access token/API profile; may include scope, client, subject, audience |
| Format | JWT per OIDC, optionally encrypted | May be opaque or JWT; OAuth does not require JWT |
| Validation method | Per OIDC Core and registered profile | Per API token contract, using JWT validation or introspection |

Never send an ID token to an API instead of an access token. An API must not accept an ID token simply because its signature is valid, because the token's audience and purpose belong to the client. Likewise, an OIDC client must never treat an arbitrary access token as proof that a user logged in. Access tokens may be opaque, intended for another API, or represent a workload in the Client Credentials Flow.

Even when an access token is a JWT carrying a `sub` claim, the resource server must still validate it against the API profile: issuer, audience, signature, expiration, scopes/entitlements, and resource permissions. ID token validation rules cannot be copied verbatim onto access tokens.

## Handling JWKS Caching and Key Rotation

An OpenID Provider may rotate signing keys periodically or when an old key is suspected of compromise. The JWKS may contain multiple keys during transition periods. Clients must cache sensibly to reduce load while still recognizing new keys.

Recommended flow upon seeing a `kid` absent from cache:

1. Verify the token header has valid structure and the algorithm is in the allowlist.
2. Refetch the JWKS from the verified URI if the cache is stale or `kid` is not yet found.
3. Select a key matching `kid`, `kty`, `use`, `key_ops`, and algorithm.
4. Attempt signature verification using the matching key.
5. If no matching key exists or the signature fails, reject the token and log a non-sensitive error.

Never refetch the JWKS continuously for every invalid token, as this enables DoS. Rate-limit refreshes, respect cache headers/TTLs, and avoid unbounded retries. If the issuer changes `jwks_uri`, that update must originate from verified issuer metadata and follow safe cache/rotation procedures.

## When Validation Fails: Fail Closed

Failures that must cause the client to reject an ID token include:

- Malformed JWT structure, wrong data types, or missing mandatory claims.
- Algorithm not in the allowlist or equal to `none`.
- No matching trusted key found, invalid signature, or key not intended for signing.
- `iss` does not match the configured issuer.
- `aud` does not contain the current client or `azp` is invalid.
- `exp` has passed, `iat` is unreasonable, or the token has not reached `nbf` if applicable.
- Nonce missing or mismatched when the request sent a nonce.
- `auth_time` is too old when the client requested recent authentication.
- `acr` does not satisfy the level required by agreed policy.
- UserInfo returns a `sub` differing from the validated ID token.

Fail closed means never creating a session and never using claims from a failed token. Never fall back to decoding the payload, never skip issuer/audience checks, never accept invalid signatures, and never trust arbitrary keys just to keep login working.

If an error occurs because JWKS is temporarily unreachable, the client may rely on valid cached keys per policy or return a temporary error. If no trusted key is available to verify, the token must still be rejected. If the token has expired, require re-login or start a fresh authentication flow per policy; never extend validity by altering claims.

## Logging and Protecting Token Data

ID tokens contain authentication data and may contain PII. Never log full tokens or payloads merely for debugging convenience.

- Never log ID tokens, access tokens, refresh tokens, authorization codes, code verifiers, nonces, or cookie/session credentials.
- Never place tokens in URLs, query strings, analytics, crash reports, or user-facing error messages.
- Use a dedicated correlation ID to trace login steps; logging check outcomes such as `signature_valid=false` and `issuer_match=true` without token values is acceptable.
- Restrict access permissions on logs and transaction stores; set appropriate retention periods.
- For troubleshooting, log issuer alias, client ID, timestamp, non-sensitive `kid`, error category, and correlation ID.
- Protect stored tokens per architecture. For backend web apps, keep tokens server-side and use secure session cookies; for public clients, minimize token storage duration and mitigate XSS.

## Example: Why Decoding the Payload Alone Is Dangerous

Suppose an application receives a JWT-shaped string and decodes its payload to:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-123",
  "aud": "order-portal",
  "exp": 1999999999,
  "role": "administrator"
}
```

If the application simply reads `sub` and `role`, it could create an administrative session from a forged token. Plausible-looking claims do not prove the token was signed by the issuer. An attacker can craft a payload like the one above, alter the role, and Base64URL-encode it into a JWT-formatted string.

A proper client must fetch public keys from the trusted issuer's JWKS, verify the signature, check `iss` exactly, confirm `aud` contains `client_id`, validate `exp` and `iat`, and verify `nonce` if present. If the token was signed by a key outside the trusted JWKS or the signature fails, the client rejects it regardless of how valid the payload looks.

The `role` claim is also not a default OIDC standard claim. If an application relies on custom claims for role decisions, it must maintain a clear provider contract, verify origin and update rules, and enforce authorization policies in the application/API. Never treat a `role=administrator` string in a decoded payload as actual privileges.

## Applying to Web, SPA, and Mobile

| Application Type | Where Verified and Stored | Key Considerations |
| --- | --- | --- |
| **Backend web app** | Backend exchanges the code, validates the ID token, and creates a server-side session. | Keep tokens server-side where possible; use `Secure`, `HttpOnly`, appropriate `SameSite` session cookies; protect against CSRF and never log tokens. |
| **SPA** | Browser client uses a vetted OIDC library; may use a BFF so the backend handles tokens. | Public client without a secret; use PKCE; reduce XSS risk; never treat decoding JWTs in UI as API authorization. |
| **Native mobile** | App uses system browser and Authorization Code + PKCE; validates ID token using an appropriate library. | Do not embed client secrets; store credentials in OS secure storage; bind keys/metadata to configured issuers. |
| **Service/backend** | Component acting as an OIDC client validates ID tokens only if performing login or receiving OIDC results. | Do not confuse ID tokens with workload access tokens; verify issuer, audience, and transaction before trusting subject. |

An API receiving an access token must independently validate the access token against the API's audience and profile. Having the frontend validate an ID token does not allow the API to skip access token validation. Every trust boundary must verify the credential it is designed to accept.

## ID Token Validation Test Checklist

Before deploying OIDC to production, test both valid cases and forged/out-of-context tokens:

| Case | Expected Outcome |
| --- | --- |
| Valid ID token with valid signature and claims | Accept after completing all OIDC checks. |
| Payload modified while keeping old signature | Signature fails; reject token. |
| Self-crafted JWT with `alg=none` | Reject via algorithm allowlist. |
| Token signed with a key not belonging to the issuer | Trusted key not found or invalid signature; reject. |
| `kid` absent from cache yet present in updated JWKS | Perform bounded JWKS refresh and re-verify. |
| `kid` absent from JWKS after refresh | Reject token. |
| Wrong `iss` or look-alike issuer | Reject because issuer does not match exactly. |
| `aud` does not contain `client_id` | Reject token. |
| Multiple audiences and mismatched `azp` | Reject per applicable OIDC rules. |
| `exp` in the past | Reject token. |
| `iat` outside policy bounds | Reject or handle per defined profile; do not ignore anomalies. |
| Nonce differs from transaction | Reject token and do not create a session. |
| `max_age` sent but `auth_time` is too old | Reject or require re-authentication. |
| UserInfo `sub` differs from ID token `sub` | Do not merge profile info; report safe error. |
| ID token sent to API instead of access token | API rejects due to mismatched token type/audience/profile. |
| JWKS endpoint temporarily unreachable without valid cached key | Do not accept unverified token; return temporary error. |

Testing should confirm that the client never creates a session before verification completes, has no decode-only fallback, and does not log tokens when checks fail.

## Common Design Mistakes

- **Merely Base64URL-decoding and trusting claims.** Decoding does not verify signature or origin. Must validate with trusted issuer keys.
- **Accepting any algorithm in the header.** Configure an allowlist; reject `none` and unapproved algorithms.
- **Trusting `kid` or `jku` supplied by the token.** `kid` only selects a key inside trusted JWKS; never fetch keys from unverified URLs.
- **Skipping `iss` or `aud`.** A token with a valid signature can still come from another issuer or be meant for another client.
- **Failing to check nonce.** If the authorization request sent a nonce, the ID token must carry a nonce matching the transaction.
- **Using an access token validator for ID tokens.** Both tokens have distinct audiences, purposes, and claims; separate validation rules are required.
- **Using unverified email or role as identity/permissions.** Use `(iss, sub)` for identity linking; custom claims require a contract and policy.
- **Accepting tokens when JWKS fails.** If no trusted key is available to verify, reject instead of skipping signature verification.
- **Creating a session before validation finishes.** Establish sessions only after signature and all mandatory claims pass.
- **Logging tokens/payloads.** Use correlation IDs and non-sensitive check outcomes.

Decoding a payload merely reads claims; validating an ID token requires verifying the signature using a trusted issuer's key, enforcing permitted algorithms, checking issuer, audience, expiration, nonce, and relevant OIDC conditions. Only after every mandatory check succeeds may the client use the subject to establish a session. This approach prevents forged tokens, tokens issued for other clients, and replayed tokens, while keeping a clear boundary between OIDC authentication and OAuth 2.0 API authorization.
