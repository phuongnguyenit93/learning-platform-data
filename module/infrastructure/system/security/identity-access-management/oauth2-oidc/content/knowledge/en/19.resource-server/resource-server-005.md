# JWT Validation at the API When Using Self-Contained Tokens

In OAuth 2.0, a resource server is an API or service that protects resources. A client sends an access token to the resource server to prove that the request is authorized. An access token can be a self-contained token, commonly represented as a signed JWT. The resource server can verify the JWT using the authorization server's public key without calling the authorization server on every request.

Self-verification reduces latency and network dependencies when handling requests. In exchange, the resource server must fully validate the signature, issuer, audience, lifetime, token type, and permissions. Simply Base64URL-decoding and reading claims is not verification. A JWT with a valid signature is also not guaranteed to be permitted to call the API: the token must still be intended for the current API and carry permissions appropriate for the specific action and resource.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson focuses on the JWT access token validation process at the API when the authorization server issues self-contained tokens. These principles apply to web APIs, mobile backends, microservices, and API gateways, independent of Java, Spring, or a specific framework.

## What Is a Self-Contained JWT?

JWT (JSON Web Token) is a format for representing a set of claims. A compact JWS token typically has three Base64URL-encoded parts separated by dots:

~~~text
header.payload.signature
~~~

- **Header** describes the algorithm and key information, such as alg and kid.
- **Payload** contains claims such as iss, sub, aud, exp, and scope.
- **Signature** protects the integrity of the header and payload under the chosen signing algorithm.

Illustrative payload example:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-4821",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-web",
  "scope": "orders.read orders.update",
  "iat": 1796400000,
  "exp": 1796400600,
  "jti": "token-id-7f3a"
}
~~~

This payload only illustrates structure and is not a usable real token. Claim values must be verified against the issuer's profile and contract.

Base64URL is merely an encoding for transport, not confidential encryption. Anyone holding a JWT can read a standard header and payload. Therefore, never put passwords, secret keys, or unnecessary personal data in the payload. The signature protects integrity and origin; it does not conceal contents.

A self-contained access token usually allows the resource server to verify locally using a public key. However, OAuth 2.0 does not require every access token to be a JWT. If the authorization server issues opaque tokens, the resource server must use the agreed mechanism, typically token introspection, instead of trying to decode the token as a JWT.

## Access Tokens Differ from ID Tokens

A critical mistake is accepting an ID token as an access token. The two token types have different purposes and audiences:

| Characteristic | Access Token | ID Token |
|---|---|---|
| Purpose | Allows the client to call the resource server | Provides authentication results to the OIDC client |
| Audience | API/resource server permitted to receive the token | OIDC client that can verify the login result |
| Where Used | Authorization header when calling an API | Client side to establish login context |
| API Permission Decisions | Uses scopes/claims defined for the API alongside resource policies | Never used to grant API call permissions |

The resource server must require an access token issued specifically for its API. Never accept an ID token merely because it has a valid signature or contains sub. In implementations following the JWT access token profile, checking the token type such as typ: at+jwt helps distinguish access tokens from JWTs with other purposes. Apply the exact profile agreed upon by the issuer and resource server.

Never infer token type merely from claim names or from the token having three parts. Both an ID token and an access token can be JWTs. The resource server must validate audience, issuer, token type, and access-token profile rules.

## Ordered Verification Flow

A resource server should use a proven JOSE/OAuth library and configure issuer/key/algorithm settings from a trusted source. Never write custom signature-checking algorithms. General procedure:

1. Extract the access token from the prescribed transport mechanism, typically Authorization: Bearer.
2. Check token syntax, size, and format; reject empty or oversized tokens.
3. Read the header in untrusted mode to obtain kid as a key-selection hint. Never use unverified claims/headers to decide permissions.
4. Select the key from the JWKS of the configured trusted issuer; accept only algorithms in the system allowlist.
5. Verify the cryptographic signature over the entire header and payload.
6. Verify that iss exactly matches the trusted issuer.
7. Verify that aud contains the current resource server/API identifier.
8. Verify time bounds: exp, nbf if present, and validity constraints on iat; apply small clock skew.
9. Verify token type/profile, client, and mandatory claims per policy.
10. Verify scope/permissions for the requested endpoint and action.
11. Verify permissions on the specific object, tenant, and business state.
12. Execute the operation only when all required checks succeed.

~~~mermaid
flowchart TD
    A[Request with access token] --> B[Check syntax and size]
    B --> C[Select trusted key from JWKS]
    C --> D{Signature valid?}
    D -- No --> X[Reject 401]
    D -- Yes --> E[Check iss and aud]
    E --> F[Check exp, nbf, and iat]
    F --> G[Check token type/profile]
    G --> H[Check scope and permissions]
    H --> I[Check tenant and object]
    I --> J{Permitted?}
    J -- Yes --> K[Execute API]
    J -- No --> Y[Reject 403]
~~~

Never skip a step merely because an upstream gateway already verified the token. If the resource server is directly reachable, it must enforce the verification policy itself or accept requests only over a protected internal channel with an explicit trust contract.

## Signature and Algorithm Verification

The signature confirms that the payload has not been altered since signing and indicates that the token was created by the holder of the corresponding signing key. The resource server must:

- Configure an allowlist of permitted algorithms based on the profile and issuer configuration.
- Reject the none algorithm.
- Never trust the alg value declared by the token to pick an arbitrary algorithm dynamically.
- Disallow confusion between symmetric and asymmetric algorithms or using incompatible key types.
- Check key type, use, key_ops, and alg in the JWK if published.
- Use a maintained JOSE library that supports signature checks and required JOSE rules.

A JWT header is untrusted data until the signature is valid. kid is only a hint to look up a key within the already-trusted key set; never use jku, x5u, or a token-supplied URL to fetch arbitrary keys. Doing so can cause SSRF or trick the API into trusting attacker-controlled keys.

If the header contains a crit field, the library must understand and process every extension marked critical; if unsupported, the token must be rejected. Never silently ignore unknown critical header fields.

## Fetching Public Keys from JWKS

Authorization servers commonly publish public key sets in a JWKS (JSON Web Key Set). OIDC Discovery or trusted OAuth metadata configuration can provide jwks_uri. The resource server obtains keys from the configured or out-of-band registered issuer; never obtain an issuer or JWKS URI from an unverified token.

Abbreviated JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-02",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

kid in the JWT header helps locate the corresponding JWK. After selecting the key, the resource server must verify that the key matches the expected algorithm and signing usage. Never select a key solely on a matching kid if the key type or attributes are incompatible.

JWKS caching strategy:

1. Fetch the JWKS from the trusted jwks_uri over TLS.
2. Cache per issuer and apply appropriate HTTP cache headers/TTLs.
3. When a kid is missing from cache, allow a rate-limited single JWKS refresh.
4. If no matching key is found after refreshing, reject the token.
5. Rate-limit refreshes so attackers cannot flood tokens with random kids and force continuous JWKS fetches.
6. Handle temporary JWKS endpoint unavailability safely; never fall back to accepting unverified signatures.

### Key Rotation

An authorization server may rotate signing keys periodically or during an incident. A safe rotation publishes the new key in the JWKS before signing tokens with it, keeps the old key long enough to verify previously issued tokens, and removes the old key after corresponding tokens expire plus a buffer window.

The resource server needs to refresh JWKS when encountering a new kid and retain multiple valid keys during the transition window. If an old key is compromised, the issuer may need to revoke or remove the key urgently; the resource server must refresh JWKS rapidly per policy. Never hard-pin a single kid if the issuer rotates keys.

## Checking Issuer and Audience

iss identifies the authorization server that issued the token. The resource server must compare it exactly against the configured issuer, including scheme, host, path, and trailing-slash conventions. Never accept an arbitrary issuer simply because the token was signed by a seemingly valid key.

aud identifies the resource or recipients for which the token was issued. The API accepts the token only if the audience contains the exact configured API identifier. Never accept a token merely because its audience has a similar name or belongs to a different API in the same system.

Example:

~~~json
{
  "iss": "https://identity.example.test/",
  "aud": ["https://api.example.test/orders"]
}
~~~

This token is only valid for a resource server configured with audience https://api.example.test/orders. A token issued for the inventory API must not be accepted by the orders API, even if both share the same issuer and have valid signatures.

In multi-tenant systems, explicitly define allowed issuers and tenants. Never trust a tenant ID taken from a query parameter or caller-set header unless it is bound to the token and policy. If a tenant claim is part of the token profile, verify the signature first and then check that the tenant is on the API's permitted list.

## Checking Expiration and Time Claims

Common time claims:

| Claim | Meaning | Handling at the Resource Server |
|---|---|---|
| exp | Expiration timestamp | Reject when current time reaches/exceeds expiration, optionally applying a small policy leeway |
| nbf | Not-before timestamp | If present, do not accept the token before this time beyond tolerance |
| iat | Issued-at timestamp | Verify value is valid and not too far in the future; bound token age if profile/policy requires |
| jti | Token identifier | Can be used for audit, denylist, or replay detection per design |

NumericDate in JWTs is measured in seconds since the UTC Unix epoch. Do not confuse seconds with milliseconds. The resource server should synchronize clocks and use a small clock skew leeway. Excessive leeway allows expired tokens to remain accepted for long windows.

iat does not automatically enforce a maximum age for every access token. If the system requires tokens to be fresh within a specific window, define an explicit policy. exp remains the mandatory expiration boundary per the token profile.

## Checking Token Type and Access Token Profile

JWTs can serve many purposes. The resource server must know the exact access token profile issued by the authorization server. For JWT access tokens per RFC 9068, the header typically uses typ: at+jwt and the payload carries profile claims including issuer, subject, audience, lifetime, and client ID.

Principles:

- Accept only the token types and profiles the API is configured to support.
- If the profile requires typ: at+jwt, verify the exact value per profile rules.
- Never accept an ID token as an access token.
- Never accept an arbitrary JWT signed by another service if issuer/audience/profile do not match.
- If the token is encrypted with JWE, process it only under agreed decryption settings and profiles; never treat encryption as a substitute for checking issuer, audience, lifetime, and permissions.

An access token might not contain every claim the application expects. The resource server must rely on the token issuance contract and handle missing optional claims safely. Never infer permissions from sub, email, or display name.

## Checking Scopes and Permissions at the API

Only after the token is cryptographically and contextually valid does the resource server evaluate permissions. Scopes typically express permissions granted to the client at the API level. Example:

| Endpoint/Action | Illustrative Minimum Scope |
|---|---|
| GET /orders | orders.read |
| GET /orders/{id} | orders.read |
| POST /orders | orders.create |
| PATCH /orders/{id} | orders.update |
| DELETE /orders/{id} | orders.delete |

If an access token carries scope: orders.read orders.update, it can satisfy the scope requirement of certain endpoints. However, scope does not automatically grant permission to read all orders. The API must still verify object-level permissions: whether the user owns the order, belongs to the authorized tenant, or holds an administrative role per policy.

Do not confuse scope with consent or role. Scope represents permissions granted to the client/resource in a grant; role may be internal authorization data; consent is the decision/policy permitting data or permission sharing. Each layer must be checked according to the application model.

If a token lacks a required scope, return a 403 error per the API convention and do not perform the operation. If a token has an invalid signature, is expired, has the wrong issuer/audience, or is not a valid access token, return a 401 authentication error. Never disclose internal details such as which key failed or which user claim was invalid.

## JWT Access Token Verification Pseudocode

The pseudocode below illustrates the validation sequence, not a DIY cryptography library:

~~~text
function authorize_api_request(request):
    token = extract_bearer_token(request)
    if token is missing or exceeds configured size:
        return 401

    header = parse_untrusted_jwt_header(token)
    key = trusted_jwks_cache.find(header.kid)
    if key is missing:
        refresh_trusted_jwks_with_rate_limit()
        key = trusted_jwks_cache.find(header.kid)
    if key is missing:
        return 401

    claims = JOSE_LIBRARY.verify_signature(
        token,
        key,
        allowed_algorithms_for_issuer
    )
    if verification_failed:
        return 401

    require_exact_issuer(claims.iss)
    require_expected_audience(claims.aud, this_api)
    require_access_token_profile(header, claims)
    require_not_expired(claims.exp, small_clock_leeway)
    require_not_before_if_present(claims.nbf, small_clock_leeway)
    validate_iat_and_required_claims(claims)

    if not has_required_scope(claims.scope, endpoint_policy):
        return 403
    if not allowed_for_tenant_and_resource(claims, request.resource):
        return 403

    return execute_request()
~~~

In real implementations, the verification library must safely handle JOSE/JWT details including algorithms, encodings, key types, claim types, and parsing errors. Pseudocode does not replace configuring the library properly.

## Self-Contained JWTs and the Revocation Problem

The benefit of self-contained JWTs is that the resource server can verify them locally while valid. However, because it does not query the authorization server on each request, immediate revocation is harder than with introspected opaque tokens.

Risk-mitigation options:

- Keep access token lifetimes short relative to the sensitivity of the API.
- Have the resource server use introspection when near-real-time token status checks are required.
- Use a denylist keyed by jti or time-bounded revocation mechanisms when specific tokens must be blocked.
- Use revocation events or reliable status update mechanisms between the authorization server and resource server.
- In signing-key compromise incidents, update JWKS and trust policies urgently and evaluate tokens signed by the affected key.

Revoking a refresh token only prevents the client from requesting new access tokens with that refresh token; it does not necessarily invalidate already-issued JWT access tokens immediately. If the API only checks signature and exp, the token can still be accepted until expiration. The design must choose the trade-off among local verification, latency, and rapid revocation needs.

## Common Mistakes and Mitigations

| Mistake | Consequence | Prevention |
|---|---|---|
| Base64URL-decoding payload and trusting claims directly | Attackers can alter claims and forge payloads | Always verify signatures using a JOSE library |
| Accepting alg: none or unexpected algorithms | Bypassed or weakened signature verification | Configure algorithm allowlists per issuer |
| Fetching keys from URLs inside the token header | SSRF or trusting attacker-controlled keys | Use only JWKS URIs from trusted metadata/registration |
| Not checking iss | Accepting tokens from unauthorized issuers | Perform exact issuer matching |
| Not checking aud | Tokens meant for another API are misused | Require the current resource server's audience |
| Accepting ID tokens at the API | Confusing login proof with API access permission | Check access-token profile and audience |
| Not checking exp/nbf | Expired or not-yet-valid tokens are accepted | Check time claims with small clock skew |
| Not updating JWKS on key rotation | Valid new tokens are rejected or old keys misused | Cache with TTL, rate-limited refresh, and overlap support |
| Checking only scope and skipping tenant/object | Callers access another tenant's or user's data | Enforce per-resource permissions |
| Treating a valid token as sufficient for all operations | Tokens may lack business permissions | Separate authentication, token validation, and authorization |
| Logging full JWTs | Exposes data and bearer credentials | Mask tokens, limit logged claims, and control access |

## End-to-End Example: Orders API

An orders-api receives a request from orders-web:

1. The API receives Authorization: Bearer <access-token> over TLS.
2. The API identifies the trusted issuer from configuration and obtains JWKS from registered metadata.
3. The API uses kid to select the matching key, checks the algorithm against the allowlist, and verifies the signature.
4. The API verifies iss matches the authorization server, aud contains the orders-api identifier, and token type is an access token per the supported profile.
5. The API validates exp, nbf if present, iat, and mandatory claims.
6. The API checks the orders.read scope for the read-order endpoint.
7. The API checks that the order belongs to a tenant the subject is permitted to access.
8. If all conditions pass, the API returns permission-filtered data; if the token is valid but lacks scope or object permissions, the API denies with 403.

If the token was issued for inventory-api, the audience check fails and orders-api returns 401. If the token has the right audience but lacks orders.read, the API returns 403. If the signature is invalid or the token is expired, the API must not continue processing merely because the request came through an internal gateway.

## Implementation Checklist

- [ ] Accept access tokens only through prescribed channels and headers; require TLS.
- [ ] Enforce token size limits and reject invalid formats.
- [ ] Verify signatures with a maintained JOSE library.
- [ ] Use an algorithm allowlist and reject none or unconfigured algorithms.
- [ ] Obtain the JWKS URI from trusted issuer metadata/registration, never from token headers.
- [ ] Support kid, JWKS caching, key rotation, and rate-limited refreshes.
- [ ] Perform exact checks for iss and the API's aud.
- [ ] Verify access-token type/profile; reject ID tokens.
- [ ] Check exp, nbf if present, iat, and clock skew.
- [ ] Check scopes/permissions, tenant, and per-object authorization.
- [ ] Distinguish 401 invalid token from 403 insufficient permission.
- [ ] Have an appropriate revocation strategy: short token lifetimes, introspection, denylists, or revocation events.
- [ ] Never log tokens or sensitive claim data.
- [ ] Verify independently at every resource server that can be reached directly.

## Self-Check

1. Why does Base64URL-decoding a JWT not equate to verifying the token?
2. What do iss, aud, exp, nbf, and iat allow a resource server to verify?
3. Why must an API not accept an ID token in place of an access token?
4. How do kid and JWKS work together when an authorization server rotates keys?
5. Why must jku or x5u not be fetched arbitrarily from an unverified JWT header?
6. Does a token with scope orders.read automatically allow reading all orders? Why or why not?
7. Does revoking a refresh token immediately invalidate already-issued JWT access tokens?
8. When should a resource server use introspection instead of local-only JWT validation?

A learner masters this lesson when they can describe the JWT access token verification flow from signature down to resource permissions, handle JWKS and key rotation, distinguish access tokens from ID tokens, and explain the revocation limitations of self-contained tokens.
