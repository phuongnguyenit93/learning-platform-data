# Validating Tokens Against the Authorization Server Contract

A resource server (RS) is an API or service that protects resources using access tokens issued by an authorization server (AS). The RS must validate tokens according to the contract agreed upon between the AS and RS: token type, issuer, audience/resource, lifetime, scope, signature verification or introspection method, and additional constraints such as sender constraints. There is no universal "decoding the JWT is enough" rule for every system; an access token may be a JWT or an opaque token, and each format requires its own verification approach.

The token contract defines which resources the AS issues tokens for, which claims carry meaning, which algorithms/keys are permitted, what permissions each scope represents, and how the RS determines whether a token is still active. The RS accepts only tokens that satisfy that contract, and then proceeds to business authorization checks such as resource ownership, tenant, account status, and operation conditions. A valid token does not mean the caller is allowed to perform every action.

## 1. The Contract Between Authorization Server and Resource Server

Before implementing verification, the engineering team must explicitly define the token contract from trust configurations, metadata, API documentation, and agreements between the AS and RS. At a minimum, the contract must answer:

- **Issuer:** Which AS issues the token? What is the exact `iss` value?
- **Audience/resource:** Which API or resource was the token issued for? Which audience must the RS check?
- **Token format/profile:** Is the access token a JWT following a specific profile, or an opaque token requiring introspection?
- **Signing/verification:** If it is a JWT, which algorithms are allowed, from which JWKS are public keys fetched, and how is key rotation handled?
- **Lifetime:** Which time claims are mandatory, how much clock skew is permitted, and what is the maximum token lifetime?
- **Scope/permission:** What does each scope mean, and to which endpoints and HTTP methods does it map?
- **Principal:** Does the token represent a user, workload, or client? Which claims identify the subject/client?
- **Sender constraint:** Is the token a bearer token or bound to a DPoP key or mTLS certificate?
- **Revocation/status:** Does the RS check token status via introspection, a denylist, revocation events, or short lifetimes?
- **Failure behavior:** How does the RS respond when a token is missing claims, has the wrong audience, is expired, or cannot be verified?

Do not guess the contract from claim names or from a sample JWT. An AS may issue tokens to multiple resource servers with different audiences, scopes, and claims. A token accepted at API A is not automatically valid at API B.

## 2. Distinguishing JWT Access Tokens and Opaque Access Tokens

OAuth 2.0 does not require access tokens to be JWTs. The RS must know the format based on the AS contract.

| Characteristic | JWT Access Token | Opaque Access Token |
|---|---|---|
| Shape | Typically a string with JOSE/JWT parts, e.g., a three-part JWS. | An unstructured string without directly readable claims. |
| Verification method | Verify the signature with a trusted key, then validate claims. | Call an introspection endpoint or status mechanism provided by the AS. |
| Per-request network dependency | Can be verified locally if keys and policies are securely cached. | Usually requires querying the AS or caching introspection results. |
| Revocation | Difficult to reflect immediately with local-only verification; requires complementary strategies. | AS can reflect `active` status via introspection, subject to caching and implementation. |
| Observability | Claims are readable, but must not be trusted before verification. | Token contents cannot be inferred from the string. |

Do not use whether a token string looks like a JWT as the basis for choosing a validation method. Do not attempt to parse an opaque token as a JWT. Conversely, do not call introspection merely because a token is a JWT if the contract specifies local verification and does not require online status checks. Some systems combine both approaches for different token types or risk levels.

### An Access Token Is Not an ID Token

An OIDC ID token is authentication evidence intended for the client, typically with the client ID as its audience. An access token is intended for the resource server, and its audience must match the API/resource being called. An RS must never accept an ID token as an access token simply because the ID token is a JWT with a valid signature. Token type/profile and audience must be checked per the contract; for JWT access tokens under RFC 9068, the `typ` header used is `at+jwt`.

## 3. Verifying a JWT Access Token

If the AS issues JWT access tokens, the RS must use a reputable JOSE/JWT library to verify signatures and claims. Never write custom cryptography, and never simply Base64URL-decode the payload and trust its contents.

General procedure:

1. Receive the bearer token from the `Authorization` header or the agreed sender-constrained mechanism.
2. Determine the allowed issuer and token profile from trusted configuration—never take trust anchors from an unverified token.
3. Read the JOSE header as untrusted data to select candidate `alg`/`kid` values within the allowlist and trusted JWKS.
4. Reject disallowed algorithms, `alg: none`, incompatible key types, or headers requesting key downloads from arbitrary URLs.
5. Verify the signature over the original signing input using the appropriate public key.
6. Validate `iss`, `aud`, lifetime claims, and mandatory claims according to the token profile.
7. Validate scope/permissions, principal, and any other token constraints.
8. If required by the contract, check revocation status or sender constraints.
9. Only after the steps above, construct the request security context/principal and perform business authorization.

### Fields to Validate

| Claim/Header | Check | Reason |
|---|---|---|
| `iss` | Exactly matches the configured trusted issuer. | Prevents accepting tokens from another or forged issuer. |
| `aud` | Contains the current resource server/API identifier per the contract. | Prevents tokens issued for another API from being reused. |
| `exp` | Token is not expired; apply small, bounded clock skew. | Limits the token's usage window. |
| `nbf` | If present, current time has reached the token's not-before timestamp. | Rejects tokens that are not yet valid. |
| `iat` | Reasonable relative to clock and policy; not in the future beyond allowed clock skew. | Helps check token freshness and detect anomalies. |
| `client_id` | If required by profile, identifies the client that requested the token. | Supports client/workload-based policies. |
| `sub` | Interpret according to grant type and contract. | May identify a user or service principal; semantics vary. |
| `scope` | Parse according to specified format and check permissions required by the endpoint. | Determines authorization scope. |
| `jti` | If used, apply denylist/replay checks per policy. | Identifies tokens for monitoring or selective revocation. |
| JOSE `alg`, `kid`, `typ` | Within allowlist/profile; `kid` selects trusted key; `typ` matches token type. | Prevents algorithm confusion and ID token/access token mix-ups. |

Mandatory claims depend on the profile. If the AS implements the JWT Access Token Profile under RFC 9068, tokens carry required profile claims such as `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, and `jti`, along with header `typ=at+jwt`. Do not enforce the RFC 9068 profile on another token type if the AS does not claim conformance to that profile; verify against the actual contract.

### Key Selection and JWKS

For asymmetrically signed JWTs, the RS fetches public keys from the `jwks_uri` in the trusted issuer's metadata. The `kid` in the header is merely a hint to select a key within that JWKS, not proof of trust, and must never be used to construct URLs or file paths. The RS must:

- Fetch JWKS only from a trusted URI over HTTPS.
- Verify key type, usage (`use`), and algorithm compatibility.
- Permit only configured algorithms; never let the token dictate the algorithm.
- Cache JWKS per policy; upon encountering a new `kid`, perform at most a rate-limited refresh to handle key rotation.
- Reject the token if no matching key is found after refresh or if signature verification fails.

Never use one issuer's public key to verify a token claiming a different issuer. Never trust `jku`, `x5u`, or embedded keys supplied by an unverified header as a trust source.

## 4. Validating Opaque Tokens via Introspection

For opaque access tokens, the RS typically calls an introspection endpoint per RFC 7662. The RS authenticates to the AS using its registered method and submits the token for verification. The AS returns metadata on the token's status and details that the RS is permitted to know.

Example request:

```http
POST /introspect HTTP/1.1
Host: id.example.com
Authorization: Basic RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=OPAQUE_ACCESS_TOKEN&token_type_hint=access_token
```

Example active response:

```json
{
  "active": true,
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1796400000
}
```

These examples are illustrative; the AS decides which fields are returned and how the endpoint is protected. The RS must require `active` to be `true` and further validate audience, scope, lifetime, issuer, and required claims per the contract. `active: true` only states that the token is active according to the AS; it does not by itself prove the token is authorized for every operation.

If introspection returns `active: false`, lacks a valid response, or status cannot be verified as required by security policy, the RS must reject the request. Never treat network errors or timeouts as `active: true`. The introspection endpoint must be protected because callers could attempt to probe token states; only authorized RSs should have access.

### Caching Introspection Results

Calling introspection on every request can increase latency and load on the AS. The RS may cache results briefly, but a cache TTL creates a delay between when a token is revoked and when the RS stops accepting it. The TTL must reflect risk, token lifetime, and revocation requirements. For sensitive operations, online checks or shorter caches may be necessary.

Never cache `active: true` longer than the token's lifetime. Do not allow cache entries to survive past `exp`. When revocation events occur or grants are disabled, evict related cache entries if the architecture supports it.

## 5. Audience, Resource, and Scope Must Match the API

Audience identifies which resource the token was issued for; scope represents the permission bounds. These two checks complement one another:

- **Audience:** Was the token issued for the current API?
- **Scope:** Does the token carry the required permission for the endpoint/action?
- **Resource policy:** Is the principal permitted to perform the action on the specific resource?

For example, an access token contains:

```json
{
  "aud": ["orders-api"],
  "scope": "orders.read",
  "sub": "user-2481"
}
```

This token may be accepted at `orders-api` for reading orders if the issuer and other conditions are valid. It must not be used at `payments-api` if the audience does not include that resource. Nor does it allow creating or canceling orders if those operations require other scopes such as `orders.write` or `orders.cancel`.

Scopes are typically space-delimited strings; matching must follow the format and case sensitivity specified in the contract. Do not perform substring checks like `scope.contains("read")`, which can confuse `orders.read.all` with `orders.read` or match similarly named scopes. Parse into a set of scopes and perform exact matching.

Scopes do not replace business permission checks. For example, a user with `orders.read` may still only view orders belonging to a tenant or account they are authorized to access. The RS must verify ownership, tenant, order status, user relationships, and business rules after the token passes validation.

## 6. Principal and Authorization Context

A token may represent a user, an application, or a workload. How `sub` is interpreted depends on the grant and token profile:

- For flows acting on behalf of a user, `sub` typically identifies the user or subject represented by the token.
- For client credentials, the token represents the client/workload; do not assume an end user exists.
- `client_id` identifies the client that requested the token and can be used for application-level policies.
- `act` or other delegation/actor claims are meaningful only when explicitly defined by the profile and AS.
- `tenant`, `groups`, `roles`, or custom claims should only be trusted when included in the contract and verified.

The RS should build a structured principal: issuer, subject/client, audience, scope, and tenant or delegation context if applicable. Never rely solely on email, username, or display name to identify a principal. Never infer administrative privileges merely from group names or unagreed custom claims.

After validating the token, the RS still needs authorization policies at the endpoint and resource levels. A valid principal may be authenticated yet not permitted to access a specific record.

## 7. Sender-Constrained Tokens: DPoP and mTLS

Bearer tokens can be used by any party holding the token. If a token leaks, an attacker can replay it before it expires or is revoked. Sender-constrained tokens add proof that the sender of the request possesses the key or certificate bound to the token.

### DPoP

With Demonstrating Proof of Possession (DPoP), the client generates a proof JWT signed with its private key for the request. The access token may carry a `cnf` claim with a public key thumbprint, e.g., `jkt`. The RS must verify the proof according to the DPoP profile, including signature, method/URI, timestamp, `jti`, nonce if applicable, and the binding between the proof key and the token.

Do not merely check that the `DPoP` header is present. The proof must be fully verified and replay-protected per policy. When a token is issued as DPoP-bound, never accept it as an ordinary bearer token.

### Mutual TLS

With certificate-bound access tokens, the token may contain a `cnf` claim with the client certificate thumbprint, such as `x5t#S256`. The RS verifies that the TLS connection's client certificate matches the thumbprint in the token. If TLS terminates at a proxy, ensure the backend receives the certificate identity via a trusted channel and that external clients cannot spoof forwarded headers.

Sender constraints reduce the risk of token theft and replay, but they do not replace checking issuer, audience, expiration, scope, or business permissions. If an attacker compromises both the token and the private key/certificate, this mechanism no longer provides the intended protection.

## 8. Revocation, Expiration, and Consistency

A locally verified JWT access token can continue to pass signature checks until `exp`, even if the AS has revoked the grant, unless the RS has a mechanism to detect revocation status. Opaque tokens via introspection can reflect status sooner, though caching can delay recognition. Therefore, a revocation strategy must be part of the token contract.

Common options:

- **Short access token lifetime:** reduces the window in which a token remains usable after permissions are revoked.
- **Introspection:** the RS queries the AS on whether the token is still active; balance cache TTL and availability.
- **Denylist by `jti` or token identifier:** useful for JWTs when selective blocking is needed, though it requires cross-instance synchronization and appropriate retention windows.
- **Revocation events/back-channel:** the AS emits events to RSs or policy systems to invalidate related caches/sessions if supported by the architecture.
- **Policy version or session/grant state:** the RS checks centralized state for high-risk operations.

When the AS or introspection endpoint is unavailable, behavior must be determined by risk. For sensitive operations, fail-closed is usually appropriate: if the token cannot be verified, deny access. If the system allows falling back to recent cache to maintain availability, set short TTLs, constrain the scope, and perform a clear risk assessment; never default to allowing access on every network error.

## 9. Common Errors and HTTP Responses

The RS must distinguish token validation errors from access permission errors:

| Situation | Typical Response | Notes |
|---|---|---|
| Missing credential or token | `401 Unauthorized` | May return an appropriate `WWW-Authenticate` challenge. |
| Bad signature, wrong issuer/audience, expired, or inactive token | `401 Unauthorized` | Token is not accepted for the request. |
| Valid token but insufficient scope/permission | `403 Forbidden` | Identity/token is accepted, but privileges are insufficient. |
| Cannot verify token under a fail-closed policy | Typically `503 Service Unavailable` or an architecturally appropriate response | Avoid returning 200 or assuming the token is valid; do not leak internal details. |
| Resource does not exist or is outside the caller's scope | `404 Not Found` or `403 Forbidden` per policy | Consider not disclosing whether the resource exists. |

Do not include tokens, secrets, signatures, or full sensitive claims in error responses. Logs should record safe reason codes such as `invalid_audience`, `expired_token`, or `insufficient_scope` along with a request ID, but never log the token value.

## 10. Resource Server Implementation Checklist

Before deploying an API to production, verify:

1. A clear token contract exists with the issuer: format/profile, issuer, audience/resource, scope, principal, and revocation.
2. JWT access tokens, opaque access tokens, and OIDC ID tokens are distinguished; ID tokens are never used to call APIs.
3. JWTs are verified using a trusted JOSE library, an algorithm allowlist, and JWKS from the trusted issuer.
4. `iss`, `aud`, `exp`, `nbf`, `iat`, and required profile claims are verified strictly; clock skew is small and explicitly configured.
5. `kid`, key type, `use`, `key_ops`, `alg`, and `typ` are validated per the profile; keys are never fetched from arbitrary URLs in token headers.
6. Opaque tokens are verified via a protected introspection endpoint; `active=true` is required and remaining fields are validated.
7. JWKS/introspection caches have TTLs and refresh policies aligned with rotation, expiration, and revocation.
8. Audience matches the exact resource; scopes are parsed and matched exactly without substring matching.
9. Business authorization validates tenant, ownership, status, and permissions on the specific resource.
10. If using DPoP or mTLS, proofs/certificates and token bindings are verified; sender-constrained tokens are not downgraded to bearer.
11. A clear revocation strategy exists: short lifetimes, introspection, denylists, events, or centralized state based on risk.
12. Token errors return 401 and insufficient permissions return 403; tokens are not logged, and verification does not fail open when policy forbids it.
13. Tests cover wrong issuer/audience, invalid signatures, disallowed algorithms, time bounds, missing scopes, revoked tokens, proof replays, and tokens from other APIs.

A resource server must accept only access tokens that satisfy the contract agreed upon with the authorization server. For JWTs, that means verifying the signature with a trusted key and validating all claims; for opaque tokens, checking status via introspection. After verification, the RS must still enforce scopes and business permissions for each operation. This prevents valid tokens from being used on the wrong resource, past their validity, or beyond the permissions granted to the user or client.
