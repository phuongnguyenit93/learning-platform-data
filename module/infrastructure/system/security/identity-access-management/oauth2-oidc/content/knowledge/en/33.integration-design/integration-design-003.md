# Choosing Protocol Libraries and Validation Configuration

OAuth 2.0 and OpenID Connect contain many details that are easy to implement incorrectly: authorization code exchange, PKCE, redirect URIs, discovery metadata, JSON Web Signature (JWS), JSON Web Encryption (JWE), JWKS, issuer/audience validation, token introspection, and key rotation. Applications should use maintained protocol libraries configured according to the profile agreed upon with the Authorization Server/OpenID Provider (OP). Never hand-roll cryptographic algorithms, JWT parsers, or token verification workflows from ad-hoc code snippets.

Library selection should start from the component's role: an OAuth/OIDC client initiates login and handles callbacks; a backend/BFF holds client credentials and tokens; a Resource Server verifies access tokens to protect APIs. Each role has distinct requirements. An OIDC client must verify ID tokens per OpenID Connect Core; a Resource Server must verify access tokens according to the profile issued by the Authorization Server, or call the introspection endpoint if tokens are opaque. Decoding a JWT only reads the payload—it does not prove a valid signature, issuer, audience, or expiration.

This lesson belongs to module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. The module distinguishes OAuth 2.0 for authorization from OpenID Connect for authentication, covers authorization codes, PKCE, scopes, access tokens, and ID tokens, token verification, session management, consent, refresh and revocation, attack defenses, and applies them to web, mobile, and service applications. The content applies at a general protocol and security architecture level; Java-, Spring-, or Spring Security-specific details are omitted.

## 1. Start from roles and token profiles

Before choosing a package or SDK, map out component responsibilities:

| Component | Role | Library support needed | Required security outputs |
|---|---|---|---|
| Web/mobile/desktop OAuth client | Initiate authorization request, callback, code exchange | OAuth 2.0 client; OIDC client if login is needed | Transaction binding, `state`, PKCE, OIDC `nonce`, redirect validation. |
| Backend-for-Frontend (BFF) | Confidential client, server-side session and token management | Server-side OAuth/OIDC client, HTTP/TLS client, secure session store | Client authentication, token storage, refresh/revocation, and session lifecycle. |
| Resource Server/API | Protect resources | Access-token validator for the right token profile or introspection client | Issuer, audience, signature/active status, lifetime, token type, scope, and authorization. |
| Authorization Server/OP integration | Trust issuer, endpoints, keys, and metadata | Discovery/JWKS/JOSE support or provider SDK | Metadata trust, key rotation, client registration, and endpoint policy. |
| Service-to-service workload | Obtain tokens and call APIs | OAuth client credentials/workload identity; DPoP/mTLS if used | Client identity, audience, least privilege, and sender constraint if deployed. |

Do not pick a library simply because its name includes "JWT" or "OAuth". Determine whether the token is a JWT access token per RFC 9068, a provider-specific JWT profile, an opaque access token requiring introspection, or an OIDC ID token. A generic validator does not inherently understand every profile accurately.

## 2. Criteria for selecting a protocol library

A suitable library should meet the following criteria:

1. **Role separation:** distinguishes OAuth client, OIDC relying party, and Resource Server; does not substitute an ID-token validator for an access-token validator.
2. **Standards compliance:** supports Authorization Code, PKCE `S256`, OIDC Discovery, ID Token Validation, and actually required extensions.
3. **Secure defaults:** does not accept weak algorithms automatically, never skips `iss`/`aud`/`exp`, and never falls back on validation failure.
4. **Key management:** supports JWKS, `kid`, bounded caching, key rotation, and refreshing when encountering a new key.
5. **TLS and HTTP:** verifies TLS certificates, enforces timeouts, redirect policies, proxy behavior, and response size limits.
6. **Testability:** provides test vectors, negative tests, integration tests, and the ability to test with mocked issuers/keys.
7. **Maintenance:** has regular releases, CVE handling processes, security advisories, active maintainers, and a clear support schedule.
8. **Compatibility:** supports the actual protocol/provider version, runtime, and deployment environment.
9. **Observability:** emits metrics and safe errors without logging tokens, secrets, authorization codes, or private keys.
10. **Explicit configuration:** issuer, audience, algorithm allowlist, clock skew, JWKS/introspection timeouts, and policies are declared explicitly.

### Red flags that disqualify a library

- Only decodes JWTs without verifying signatures.
- Blindly trusts the `alg` from the token header without an allowlist.
- Allows `alg=none` or provides a fallback path when signature verification fails.
- Does not check issuer or audience.
- Only supports Implicit Flow for new browser apps.
- Lacks PKCE `S256` support in Authorization Code Flow.
- Uses HTTP without TLS verification for discovery/JWKS/token endpoints.
- Lacks a mechanism to refresh JWKS or handle key rotation.
- Receives no security patches or relies on end-of-life dependencies.
- Encourages writing custom parsers/crypto for "quick compatibility" with a provider.

## 3. Prefer standardized libraries over custom cryptography

Do not hand-write the following components in business application code:

- JWT compact serialization parsers and JWS/JWE verification.
- RSA, ECDSA, EdDSA, HMAC, or key derivation algorithms.
- Certificate chain handling, TLS trust, or mTLS.
- PKCE challenge/verifier generators.
- OIDC ID Token Validation.
- JWKS parsing, `kid` selection, and key rotation logic.
- Token introspection clients and cache semantics.

JOSE or OAuth/OIDC libraries can serve as a foundation, but they must be configured for the right profile. Do not simply call a `verify(token)` function with a static public key if the issuer rotates keys, there are multiple issuers, or tokens carry diverse claim types.

A sensible layering approach:

- Use an OAuth/OIDC client library for authorization flow, callbacks, `state`, `nonce`, and PKCE.
- Use a maintained JOSE/JWT library for low-level signature verification and claim processing when needed.
- Use Resource Server middleware/libraries for access-token profiles and authorization policies.
- Use an HTTP client with TLS verification, timeouts, redirect policies, and response size limits for discovery, JWKS, token, and introspection endpoints.

If a provider supplies an SDK, verify whether the SDK uses standard underlying libraries, receives timely updates, and allows independent validation configuration. Convenience SDKs do not absolve the team of specifying issuer, audience, token type, and policy.

## 4. Discovery: trust only pre-configured issuers

OpenID Connect Discovery enables clients to fetch metadata from a known issuer. For issuer `https://id.example.test`, a client can access the metadata endpoint defined by OIDC Discovery, typically:

```text
https://id.example.test/.well-known/openid-configuration
```

Metadata may publish:

- `issuer` — exact identifier of the OP.
- `authorization_endpoint` — endpoint to initiate authorization.
- `token_endpoint` — endpoint to exchange codes/refresh tokens.
- `jwks_uri` — location to fetch public signing keys.
- `userinfo_endpoint` — UserInfo endpoint if supported.
- `revocation_endpoint` — token revocation endpoint if supported.
- `introspection_endpoint` — token status inspection endpoint if supported.
- Supported signing algorithms, response modes, grant types, and other capabilities.

The client must match the `issuer` inside the metadata against the configured issuer. Never accept an arbitrary issuer from a query parameter, email domain, or request header and automatically fetch its discovery URL. If an attacker controls the issuer URL, the application can be directed to malicious endpoints, enabling SSRF or sending authorization codes, tokens, or credentials to an untrusted server.

### Metadata trust rules

1. Obtain the issuer from administered configuration or an approved issuer allowlist.
2. Use HTTPS and verify TLS certificates/hostnames.
3. Fetch metadata from the well-known location per the applicable discovery specification.
4. Match the returned `issuer` strictly against the configured issuer; do not arbitrarily normalize trailing slashes, schemes, or paths.
5. Validate endpoint URLs against policy; prevent arbitrary metadata from directing requests to loopback, private networks, or non-allowlisted hosts unless architected to do so.
6. Cache metadata scoped to its issuer with a TTL; never share metadata across issuers.
7. When metadata changes, audit endpoint/key changes and apply controlled update procedures.

Never use `Host` or `X-Forwarded-Host` headers supplied by external requests as the root issuer. Issuer is a security identifier and must come from trust configuration.

## 5. JWKS and access token signature verification

If the Authorization Server issues JWT access tokens, the Resource Server needs to fetch public keys from the trusted `jwks_uri`. The JWT header typically includes `kid` to select the matching key in the JWKS.

General workflow:

1. Select the issuer from endpoint/API configuration; never take an arbitrary issuer from a token to open a URL.
2. Retrieve verified metadata and the `jwks_uri` belonging to that issuer.
3. Fetch JWKS over HTTPS, verifying TLS and enforcing timeouts/response-size limits.
4. Select a key matching `kid`, `kty`, `use`, `key_ops`, and an allowlisted algorithm.
5. Verify the token signature using the JOSE library.
6. Validate claims according to the access-token profile.
7. Enforce scopes/permissions and resource-level authorization.

```mermaid
flowchart TD
    A[API request with access token] --> B[Select issuer from trust configuration]
    B --> C[Verified discovery metadata]
    C --> D[Issuer-scoped JWKS cache]
    D --> E{Matching key for kid/alg?}
    E -- No --> F[Bounded single JWKS refresh]
    F --> G{Trusted key found?}
    G -- No --> X[Reject token]
    E -- Yes --> H[Verify JWS signature]
    G -- Yes --> H
    H --> I[Validate iss, aud, exp, nbf, typ, and profile]
    I --> J{Token valid?}
    J -- No --> X
    J -- Yes --> K[Check scope and object authorization]
    K --> L[Allow or deny API action]
```

### Do not blindly trust `kid` or `jku`

- `kid` is merely a hint for selecting a key from an already-trusted JWKS; it is not proof of a valid token.
- Never fetch `jku` or `x5u` arbitrarily from a JWT header to obtain keys. Doing so opens the door to SSRF or key substitution.
- Never accept a key merely because it shares a `kid`; it must come from the JWKS bound to the configured issuer.
- If multiple keys share a `kid` or no matching key can be determined, reject the token and emit a safe metric.
- Choose algorithms from a configured allowlist; verify key type compatibility with the algorithm.

## 6. Algorithm configuration and claim validation

Signature verification alone is not enough. The Resource Server must check claims according to the agreed profile.

| Claim/attribute | Purpose | Validation check |
|---|---|---|
| `iss` | Issuing authority | Exact match to the configured issuer for the API. |
| `aud` | Intended resource recipient | Includes the current API's audience; reject tokens meant for other clients/APIs. |
| `exp` | Expiration timestamp | Token has not expired, allowing controlled small clock skew. |
| `nbf` | Not-before timestamp | Reject token prior to this timestamp, subject to clock skew policy. |
| `iat` | Issued-at timestamp | Sanity-check per profile; optionally reject overly old tokens if policy requires. |
| `jti` | Token identifier | Usable for audit/denylist/replay controls per architecture; does not prevent replay on its own. |
| `typ` | JWT/token profile type | When mandated by profile, require exact value, e.g., `at+jwt` per RFC 9068. |
| `scope` or permission claims | Functional permissions | Parse per exact format; check each scope/permission strictly. |
| `cnf` | Confirmation/key binding | Enforce proof/certificate checks if the token is sender-constrained. |

Do not apply a mechanical claim checklist across every provider. For example, `typ=at+jwt` applies when tokens follow the RFC 9068 JWT Access Token Profile; tokens following other profiles may use different rules. Configuration must state the accepted profile explicitly.

### Algorithms

- Accept only algorithms configured and supported per the provider contract.
- Reject `alg=none`.
- Prevent algorithm confusion between HMAC and asymmetric keys; never use a public key as a shared HMAC secret.
- Never infer trusted algorithms from the JWT header; the header only declares a value while server-side policy decides.
- Use key strengths and algorithms aligned with the organization's current cryptographic baseline.
- When the provider changes algorithms, execute controlled changes and test before production.

## 7. Separating ID token and access token validators

OIDC ID tokens and OAuth access tokens have different purposes, audiences, and verification rules.

| Criterion | ID token | Access token |
|---|---|---|
| Consumer | OIDC client/Relying Party | Resource Server/API |
| Purpose | Proves End-User authentication result to the client | Grants access to resources/APIs per grant and policy |
| Audience | Typically `client_id` of the OIDC client | Resource/API or audience designated by the AS |
| Specific claims | `nonce`, `auth_time`, `acr`, `amr` depending on flow/claim requests | `scope`, permissions, `client_id`/`azp`, or claims per access-token profile |
| Key checks | `iss`, `aud`, `exp`, signature, `nonce` when sent, `azp` when applicable | `iss`, `aud`, `exp`, signature/introspection, token type/profile, scope/permission |
| Used to call APIs? | No | Yes, if audience/resource and token profile match |

Never share a validator just because both tokens are JWTs. An ID token with a valid signature whose audience is the SPA client must still be rejected by an API as an access token. Likewise, an access token does not independently prove a user authenticated via OIDC.

### Validating ID tokens in an OIDC client

An OIDC client must verify signature, `iss`, `aud`, `exp`, and required claims per OIDC Core. If multiple audiences are present, check `azp` per specification conditions. If the authorization request sent a `nonce`, match the `nonce` in the ID token. Depending on the flow and requirements, verify `auth_time`, `at_hash`/`c_hash`, or other claims per the relevant specification.

Never accept an ID token merely because it decodes or its `email` claim looks valid. Complete full token verification before creating a session or linking an account.

## 8. Opaque access tokens and introspection

Not every access token is a JWT. An opaque token is typically an unstructured string carrying no claims that a Resource Server can verify locally. The Resource Server needs to call the Authorization Server's introspection endpoint (RFC 7662) or use another provider-specified verification mechanism.

An introspection response may contain `active`, `iss`, `aud`, `exp`, `scope`, `client_id`, `sub`, and other metadata per profile/provider.

The Resource Server needs to:

- Call the right introspection endpoint from verified metadata/configuration.
- Authenticate the Resource Server to the endpoint using its registered method.
- Send the token over HTTPS, never placing the token in the URL.
- Verify `active=true` and required claims such as issuer, audience, expiry, scope, and subject/client.
- Cache results only for a short duration compatible with revocation and risk requirements.
- Fail closed for sensitive endpoints when token validity cannot be determined.
- Never log tokens or responses containing sensitive data.

Introspection relieves the Resource Server of needing to understand token structure, but introduces a runtime dependency on the Authorization Server. Longer cache TTLs slow down how quickly revocations take effect. Balance availability, latency, and revocation SLA.

## 9. JWKS caching and key rotation

An Authorization Server may rotate signing keys. The JWKS typically contains multiple public keys during a transition period so both old and new tokens can be verified.

Cache design should:

- Cache by issuer and `jwks_uri`; never share caches across different issuers.
- Respect HTTP cache headers within policy bounds.
- Enforce sensible min/max TTLs; avoid fetching JWKS on every request.
- When encountering an unknown `kid`, perform a bounded JWKS refresh with request-storm protection.
- If a key is still not found after one refresh, reject the token; never bypass signature checks.
- Support overlap between old and new keys aligned with token lifetimes and rotation schedules.
- Provide a mechanism to evict revoked keys per metadata/provider policy.
- Limit JWKS size and key count to prevent resource exhaustion.

Do not refresh JWKS infinitely whenever an attacker sends JWTs with random `kid` values. Use single-flight deduplication, short negative caching for unknown `kid`s, rate limiting, and circuit breakers. However, negative caching must not delay recognizing legitimate new keys for too long; TTLs must balance rotation agility and DoS resistance.

### Handling an unknown `kid`

1. Check the current cache for the configured issuer.
2. If the key is missing, trigger a single bounded JWKS refresh.
3. Have concurrent requests share the same refresh operation.
4. Re-lookup the matching key and verify algorithm/key type.
5. If still absent, reject the token and emit an `unknown_kid` metric without the token.

Never fetch keys from a URL supplied by a JWT header and never fall back to a similar key from another issuer.

## 10. Multi-issuer and multi-tenant configuration

Applications may support multiple issuers or tenants. This is an error-prone area if issuers are read from tokens to dynamically construct validators or discovery URLs.

Safe design:

- Maintain an administered, approved issuer registry.
- Give each issuer its own metadata, JWKS cache, algorithm allowlist, audience, and client registration.
- Select the issuer from a verified route/tenant context or stored login transaction, not from unverified claims.
- After decoding a header/payload to inspect `iss`, use that value strictly to look up an entry in the allowlisted registry; never use it to perform arbitrary discovery fetches.
- Verify `iss` matches the selected validator exactly.
- Never allow tokens from tenant A to use tenant B's audiences or keys.
- When onboarding a new issuer, require review of domain, metadata, endpoints, TLS, keys, redirect URIs, and owner.

If an application supports "sign in by domain/email", the domain may only locate an administered issuer configuration; it does not prove the issuer is trustworthy and must not cause the server to fetch arbitrary user-entered URLs. Protect against SSRF, DNS rebinding, redirects to private IPs, and malicious metadata endpoints.

## 11. Authorization Code Flow and OIDC client configuration

A web/BFF client should explicitly configure:

- Fixed, approved issuer.
- Client ID and client authentication method matching registration.
- Exact redirect URIs, no wildcards.
- Authorization Code Flow with PKCE `S256`.
- Random, short-lived `state` bound to the browser session/transaction.
- Random OIDC `nonce` when requesting OIDC authentication.
- Minimal scopes (`openid` and necessary scopes).
- Token endpoint, JWKS, and other endpoints sourced from verified metadata.
- TLS verification and timeouts for all endpoints.
- Post-login session rotation and secure cookie policies.
- Zero logging of codes, tokens, verifiers, client secrets, or cookies.

Public clients such as SPAs/mobile apps have no client secret. Confidential clients such as BFFs/backends must store client credentials in a server-side secret manager or HSM/KMS per the registered authentication method.

## 12. Resource Server configuration

A Resource Server should declare configuration per issuer/resource rather than merely flipping a "JWT enabled" flag.

A logical configuration might look like:

```yaml
security:
  oauth:
    issuers:
      - issuer: https://id.example.test
        discovery: https://id.example.test/.well-known/openid-configuration
        accepted_access_token_profile: rfc9068
        audiences:
          - https://api.example.test
        signing_algorithms:
          - RS256
          - ES256
        jwks_cache_ttl_seconds: 300
        clock_skew_seconds: 30
        required_claims:
          - iss
          - aud
          - exp
```

This is an illustrative structure, not a standard configuration schema. Field names, algorithms, and TTLs must be chosen according to provider contracts, cryptographic baselines, and risk levels. Do not copy this configuration verbatim without checking the actual issuer, token profile, audience, and supported algorithms.

### Items that must be configured explicitly

- Issuer allowlist.
- Audience/resource allowlist.
- Accepted token profile and token type.
- Algorithm allowlist and key types.
- JWKS URI sourced from verified metadata.
- Small, justified clock skew.
- Required claims and validation rules.
- Scope/permission mapping.
- DPoP/mTLS requirements if tokens are sender-constrained.
- Cache TTLs, introspection timeouts, and fail behavior.

## 13. Error handling and fail-closed behavior

| Scenario | Expected behavior |
|---|---|
| Invalid signature or no trusted key | Reject token; never fall back to decode-only. |
| Issuer not in allowlist | Reject; never auto-discover new issuers. |
| Audience not meant for current API | Reject token. |
| Token expired or before `nbf` | Reject per clock policy. |
| `kid` not found after JWKS refresh | Reject and emit metric; never use another issuer's key. |
| JWKS endpoint temporarily unavailable | May use still-valid cached keys per policy; reject if no trusted key is available. |
| Introspection endpoint unavailable | Fail closed for sensitive APIs; return appropriate infrastructure error, never default to `active=true`. |
| ID token sent to Resource Server | Reject for wrong token type/audience. |
| Access token lacks scope | Deny permission; do not refresh to silently expand scopes. |
| Token uses `alg` outside allowlist | Reject; never switch algorithms automatically. |
| Discovery metadata changes `issuer` | Reject mismatched metadata; require governed change process. |

Fail-closed does not mean every failure returns the same HTTP code. Invalid tokens typically produce `401`; valid tokens lacking permissions typically produce `403`; dependency outages may produce `503`. Never expose internal details such as sensitive key IDs, endpoint secrets, or token parsing stack traces to clients.

## 14. HTTP client for discovery, JWKS, and introspection

Metadata/key endpoints are part of the trust chain. The HTTP client used to call them needs:

- TLS certificate and hostname verification always enabled.
- Connection, read, and overall request timeouts.
- Redirect limits; never automatically follow redirects to unapproved hosts.
- Response body size and key count limits.
- Controlled DNS resolution and blocking of loopback/private/link-local destinations where SSRF risk exists.
- Explicit proxy configuration; prevent untrusted environment proxies from altering the trust path.
- Bounded retries with backoff; never retry infinitely when issuer/key endpoints fail.
- Circuit breakers/metrics for critical dependencies.
- Never log queries/bodies containing tokens, client assertions, or secrets.

Never use `verify=false`, `insecureSkipVerify`, or TLS-bypass modes to "fix" certificate errors in production. Fix the trust store, hostname, or chain using the proper certificate authority.

## 15. Observability and secure operations

Useful metrics/logs include:

- Rejected token counts by reason category: signature, issuer, audience, expiry, unknown key, token type.
- JWKS refresh successes/failures, cache hits/misses, unknown `kid`s, and fetch latency.
- Introspection latency, timeouts, inactive responses, and cache age.
- Discovery metadata refreshes and endpoint/key changes.
- Client callback errors, state mismatches, PKCE failures, and nonce mismatches.
- Certificate/TLS validation failures if using mTLS/DPoP sender constraints.
- Actual revocation propagation time based on cache TTLs.

Never log raw access tokens, refresh tokens, ID tokens, authorization codes, PKCE verifiers, client secrets, private keys, or full introspection responses. If correlation is needed, use request IDs and fingerprints designed not to enable replay or leak credentials.

## 16. Token verification test matrix

| Test case | Expected result |
|---|---|
| JWT access token with valid signature, issuer/audience/profile | Accept if scope and authorization also pass. |
| JWT with one byte altered in payload/signature | Reject signature. |
| `alg=none` or algorithm outside allowlist | Reject. |
| Token from another issuer sharing the same `kid` | Reject; never use cross-issuer keys. |
| Similar-looking but non-exact `iss` | Reject. |
| Audience is client ID instead of API audience | Resource Server rejects. |
| Expired token or future `nbf` | Reject per configured clock skew. |
| New `kid` after key rotation | Bounded JWKS refresh, verify with new key if trusted. |
| Continuous random fake `kid`s | Do not trigger request storm; reject and rate-limit refreshes. |
| JWKS endpoint returns redirect to another host | Do not follow redirect if host is not trusted/allowlisted. |
| Discovery returns a different issuer than configured | Reject metadata. |
| ID token used as access token | Reject for wrong audience/profile. |
| Opaque token active via introspection | Accept if issuer, audience, expiry, scope, and policy are valid. |
| Opaque token inactive | Reject. |
| Introspection unavailable | Fail closed per policy; do not silently accept tokens. |
| Token missing required scope | `403` or appropriate permission denial; execute no side effects. |
| DPoP/mTLS-bound token missing proof/certificate binding | Reject. |
| Malformed/oversized JWT/JWKS | Reject safely without causing resource exhaustion. |

## 17. Pre-production checklist

- [ ] Roles defined for OAuth client, OIDC client, BFF, and Resource Server.
- [ ] Token profiles documented: ID token, JWT access token, or opaque token.
- [ ] Libraries have active maintainers, release/security policies, and required standards support.
- [ ] No custom parsers, crypto, PKCE, or ID-token validation implemented.
- [ ] Issuer sourced from trust configuration; discovery metadata matched strictly.
- [ ] Discovery/JWKS/token/introspection endpoints use HTTPS and TLS verification.
- [ ] Redirects, DNS, response sizes, timeouts, and SSRF controls enforced.
- [ ] Algorithm allowlist, key types, and token profiles explicitly configured.
- [ ] Resource Server validates `iss`, `aud`, `exp`, `nbf`, and profile-specific claims.
- [ ] ID token validator kept separate from access token validator.
- [ ] JWKS caching, unknown `kid`, key rotation, and refresh storms handled.
- [ ] Opaque tokens use introspection with explicit authentication, TTL, and fail behavior.
- [ ] Scopes/permissions checked strictly; object-level authorization still enforced.
- [ ] DPoP/mTLS bindings verified if tokens require sender constraints.
- [ ] Zero logging of tokens, codes, verifiers, secrets, or private keys.
- [ ] Negative tests, key rotation tests, outage tests, and dependency/CVE monitoring in place.

## 18. Key takeaways

Choose libraries by role and token profile, not solely by product name. OAuth/OIDC clients handle authorization flows, state, PKCE, nonce, and callbacks; OIDC clients verify ID tokens; Resource Servers verify access tokens per JWT profile or introspection. Issuers must come from trusted configuration, discovery metadata must match strictly, and JWKS must be bound to the right issuer and cached/refreshed within bounds. Signature verification must be paired with an algorithm allowlist, issuer, audience, expiration, token type, and profile-specific claims. Never share an ID-token validator for access tokens, never merely decode JWTs, never fetch arbitrary `jku`s, and never fall back when validation fails. Libraries must be maintained with tests and CVE processes; HTTP clients must verify TLS, bound redirects/timeouts/responses, and prevent SSRF. Resource Servers still enforce scopes, sender constraints, and per-resource permissions once a token is valid.

## Standard references

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7515 — *JSON Web Signature (JWS)*.
- RFC 7517 — *JSON Web Key (JWK)*.
- RFC 7519 — *JSON Web Token (JWT)*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Discovery, ID Token Validation, and UserInfo.
- OpenID Connect Discovery 1.0 — Provider metadata and issuer validation.
- OWASP Cheat Sheet Series — OAuth 2.0 Cheat Sheet and TLS Cheat Sheet.
