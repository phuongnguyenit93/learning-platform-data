# Token validation

**Token validation** is the process by which an API or resource server verifies an access token before trusting it as evidence for a request. Validation must determine which issuer minted the token, which resource it is intended for, whether it is still valid, whether it is the right token type, and which security conditions it satisfies. Only afterward may the API use verified scopes, claims, and context as inputs to authorization decisions for specific actions and resources.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity verification from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, federation, and account recovery. In APIs, tokens typically represent access granted to a client or workload. APIs must validate tokens against the profile agreed upon with the authorization server; they cannot simply decode a payload or trust any string that looks like a JWT.

Core principle: **a cryptographically valid token can still be invalid for the API receiving the request**. A valid signature does not replace issuer, audience, expiry, token type, scope, sender constraints, and authorization. An ID Token intended for a client is not an access token for an API; an access token issued for API A must not be accepted by default at API B.

## 1. What does token validation solve?

An access token is a credential issued by an authorization server allowing a client to access resources under a grant, scope, audience, and policy. When an API receives a request carrying a token, the resource server must validate the token before executing business logic.

Token validation typically answers:
- Was the token issued by an issuer trusted by this API?
- Is the token intact and signed with an appropriate key, if signed?
- Is the token intended for the current API/resource server?
- Has the token become active (`nbf`) and is it still within its lifetime (`exp`)?
- Does the token match the expected type/profile and intended purpose?
- Are client, subject, scope, tenant, and required claims valid?
- Has the token been revoked or marked untrusted?
- If the token is bound to a key/certificate, does the request prove possession of that key?

### 1.1. Authentication, token validation, and authorization

| Step | Question | Example |
| --- | --- | --- |
| **Authentication** | How did the principal prove their identity? | User signs in with a passkey at the IdP. |
| **Token issuance** | Which credential did the authorization server grant the client? | Access token with audience `orders-api` and scope `orders.read`. |
| **Token validation** | Can the API trust the token for this request? | Verify signature, issuer, audience, expiry, and token type. |
| **Authorization** | Which actions may the principal perform on which resources? | User may read orders belonging to their own account. |

Token validation does not automatically entitle a user to read all data. After a token passes validation, the API must still verify object ownership, tenant, roles, business rules, and other authorization constraints.

### 1.2. A token is not self-verifying evidence

A token is data issued under a protocol. An API may trust a token only after verifying the trust anchor, issuer, profile, and usage conditions. Fields such as `sub`, `role`, `tenant`, or `scope` can be forged if the token has not been verified.

Do not use client-supplied values outside verified tokens—such as `X-User`, `X-Role`, `X-Tenant`, or `X-Authenticated`—as substitutes for authentication results. If a gateway injects identity headers, it must strip identically named client-sent headers, generate values only after verification, and protect the channel to the backend.

## 2. Distinguishing token types

Tokens may share string or JWT representations while serving different purposes. The API must know which token type it expects.

| Token type | Primary consumer | Purpose |
| --- | --- | --- |
| **Access token** | Resource server/API. | Grants resource access by audience, scope, and policy. |
| **ID Token** | OIDC client/Relying Party. | Conveys authentication and subject assertions to the client. |
| **Refresh token** | OAuth client with authorization server. | Obtains new access tokens per grant; never sent to resource APIs. |
| **Client assertion** | Authorization server/token endpoint. | Authenticates a client in assertion-supported flows. |
| **Logout Token** | RP logout endpoint under OIDC Back-Channel Logout. | Notifies logout events; not an API access token. |
| **Internal token** | Services configured to trust it. | Exchanges identity or delegation under an internal profile. |

### 2.1. Never use an ID Token as an access token

An ID Token is issued for an OIDC client, and its audience is typically the client ID. It attests to the authentication event in an OIDC flow. An access token is issued for a resource server to access an API.

If an API accepts an ID Token as a bearer access token, an attacker can exploit tokens issued for another client or purpose. The ID Token's signature may be valid, yet its audience and semantics are wrong.

### 2.2. JWT and opaque tokens

An access token may be:

- **JWT/self-contained token:** carries claims, is typically signed, and can be verified offline by the API using public keys.
- **Opaque/reference token:** a non-self-describing string; the API or gateway requires introspection or a trusted state lookup.

Not all access tokens are JWTs. Clients should not rely on decoding access tokens unless the provider publishes a profile permitting it. APIs accept tokens only through configured mechanisms.

## 3. Establish trust configuration before accepting tokens

An API needs to know trusted issuers and verification rules from trusted configuration. Never extract an arbitrary issuer or JWKS URL from an unverified token and fetch it automatically.

Trust configuration typically includes:
- Exact issuer identifier.
- Managed authorization server or metadata endpoint.
- Verified JWKS URI or trust anchor.
- Allowlist of permitted signing algorithms.
- Audience/resource identifier of the API.
- Accepted token type/profile.
- Claim, scope, tenant, and client rules.
- Clock tolerance and cache policy.
- Introspection, revocation, and key rotation mechanisms.
- Incident procedures for issuer/key compromise.

### 3.1. Issuer must match exactly

The `iss` claim identifies the issuer. The API must match it against the configured issuer per profile, including scheme, host, path, and defined components. Do not ignore paths, apply non-spec normalization, or accept lookalike issuers.

For example, the following two issuers are distinct identifiers:
- `https://identity.example/tenant-a`
- `https://identity.example/tenant-b`

Do not select an issuer based on email, request domain, or an unprotected query parameter. With multiple issuers, determine the expected issuer from client/tenant/transaction settings in trusted configuration.

### 3.2. Audience must match the resource server

The `aud` claim indicates who the token is intended for. The API must verify that `aud` contains the identifier of the resource server itself per the profile in use.

Examples:
- A token for `inventory-api` must not be accepted by `orders-api`.
- An ID Token for `web-client` must not be used to call `payments-api`.
- A staging token should not be accepted in production when trust policy separates environments.

If a token lists multiple audiences, the API must apply exact profile rules and validate authorized party/client where required. Never treat a trusted issuer alone as sufficient.

### 3.3. Tenant is a distinct boundary

A token containing a tenant claim does not automatically grant access to every resource in that tenant. The API must bind the tenant to the issuer, client, subject, membership, and resource. Never trust tenant IDs self-asserted in bodies, queries, or headers.

In multi-tenant APIs, verify:
- The token audience is the current API.
- The subject/client is bound to the tenant via an approved mapping.
- The membership or service registration is active.
- The resource belongs to the corresponding tenant.
- The scope/action is permitted within that tenant.
- No cross-tenant references or IDOR exist.

## 4. Verifying JWT signatures

If the access token is a signed JWT (JWS), the API must verify its signature using the matching key from a trusted issuer before trusting the payload. Decoding the header/payload merely reads data; it does not prove the token was not modified.

### 4.1. JWS verification procedure

A validator typically performs:
1. Parse the JWT using a vetted library.
2. Determine the expected issuer from trusted configuration.
3. Obtain the public key from the JWKS bound to that issuer.
4. Select the key matching `kid` and key type.
5. Verify the algorithm is in the server's fixed allowlist.
6. Verify the signature over the exact signing input.
7. Only then read and validate claims.
8. Verify token type, issuer, audience, and timestamps.
9. Verify required claims and additional policy rules.
10. Pass only the verified principal to the authorization layer.

Never fetch keys from `jku`/`x5u` URLs supplied by the token unless the profile explicitly defines it with strict trust controls. Never let `kid` become an arbitrary file path, URL, or query injection.

### 4.2. Safe algorithm selection

The server must configure an explicit list of allowed algorithms appropriate to the issuer and profile. Never trust the `alg` value chosen by the token itself. Reject unsupported or non-allowlisted algorithms; never accept `alg=none` for access tokens requiring signatures.

Avoid these vulnerabilities:
- Algorithm confusion between RSA and HMAC.
- Using a public key as an HMAC secret.
- Accepting weak or policy-disallowed algorithms.
- Skipping signature verification on errors.
- Selecting keys of the wrong type or from the wrong issuer.
- Verifying a token using keys fetched from an attacker-controlled source.

JWT libraries must be explicitly configured with issuer, audience, algorithms, and required claims. Never call a decode/parse function alone and treat the output as authenticated.

### 4.3. JWKS and kid

JWKS hosts the issuer's public keys. The `kid` header helps locate the right key but does not itself authenticate the key. The API must:
- Fetch JWKS only from the endpoint configured for the issuer.
- Cache keys with a bounded TTL.
- Handle unknown `kid` values via rate-limited refresh.
- Never fetch JWKS from token-supplied URLs.
- Validate key type, `use`, `alg`, and key material.
- Support old/new key overlap during rotation.
- Maintain emergency procedures when a signing key is compromised.
- Monitor metadata/JWKS changes and key fetch errors.

When an issuer rotates keys, new tokens may carry a new `kid`. The API should perform a controlled JWKS refresh and retry verification once; never perform unbounded network fetches for every invalid-signature token, as that creates a DoS vector.

### 4.4. A valid signature does not prove claims are right

A signature proves only that the token was signed by the private key matching a trusted public key and that the payload was not altered afterward. An issuer can still emit incorrect, stale, or overly broad claims. The API must still verify semantics, freshness, and authorization.

## 5. Checking token timestamps and lifecycle

Tokens commonly carry time claims:
- `exp`: time when the token expires.
- `nbf`: time before which the token is not valid.
- `iat`: time when the token was issued.

The API must evaluate these against a trusted server clock and a small policy-defined clock tolerance.

### 5.1. exp, nbf, and iat

- If current time is at or past `exp`, the token is expired and must be rejected.
- If current time is before `nbf`, the token is not yet valid.
- An `iat` in the future beyond tolerance or excessively old relative to the profile may indicate an anomalous token.
- Token lifetime must have a policy maximum; do not accept excessively long-lived tokens simply because `exp` has not passed if the profile requires tighter bounds.

Never use client-supplied timestamps to determine token validity. Record audit times in UTC; synchronize clocks across APIs, issuers, and gateways.

### 5.2. Clock skew

A small tolerance accommodates clock drift between issuer and resource server. Tolerance must not be overly generous because it extends the acceptance window for expired or not-yet-valid tokens.

Monitor clock drift, use managed time sources, and test boundary timestamps. Never skip `exp`/`nbf` checks when NTP or time services fail.

### 5.3. jti and replay

`jti` is a token identifier if issued by the issuer. By itself, `jti` does not prevent replay. To detect replay, the system must maintain used state or a denylist matching the token's semantics.

For typical bearer access tokens, reusing a token within its lifetime may be expected behavior. Enforce one-time semantics only when required by the profile/protocol; if replay risk must be reduced, consider sender-constrained tokens, short lifetimes, and stateful checks.

## 6. Checking token type and profile

The API must determine what kind of JWT or access token it is receiving. A JWT with a valid signature could be an ID Token, client assertion, logout token, or another internal token.

### 6.1. typ and access token profiles

The `typ` header or profile-specific claims help identify the token type. For instance, the JWT Access Token profile can use media type `application/at+jwt`. Validation rules must follow the profile agreed between the authorization server and API.

Do not rely merely on a token having three dot-separated segments. Use dedicated validators/profiles for:
- Access tokens.
- ID Tokens.
- Client assertions.
- Logout Tokens.
- Internal or delegation tokens.

### 6.2. Preventing cross-JWT confusion

Cross-JWT confusion occurs when a token minted for one protocol/context is accepted in another. Mitigations:
- Separate audiences for each consumer.
- Separate token types and required claims.
- Bind issuer/key trust to specific purposes.
- Avoid overly generic shared validators.
- Verify profile, `typ`, and claim semantics.
- Never allow an ID Token to act as an access token or a logout token to call APIs.

## 7. Validating scope, client, and claims

After cryptographic validation and standard claim checks, the API checks whether the token grants the permissions required by the endpoint. Scope typically represents permissions granted to the client/resource, not necessarily the user's full roles.

### 7.1. Scope validation

Examples:
- `GET /orders/{id}` requires scope `orders.read`.
- `POST /orders` requires scope `orders.write`.
- `GET /admin/audit` requires scope `audit.read` plus additional admin policy.

The API must validate scopes per contract. Never use substring matching such as `scope.contains("read")`, which can match unintended values. Parse according to the defined scope format, perform exact token matching, and verify all required scopes.

Valid scope is still insufficient to authorize every object. The API must verify the subject's permissions on the specific order, tenant, and business state.

### 7.2. Client identity and subject

With client credentials, the token typically represents a client/workload rather than an end user. Claims may include `client_id` or `sub` depending on the profile. The API must distinguish:
- A machine principal calling on its own behalf.
- An authenticated user subject.
- A service acting on behalf of a user.
- Actor and delegated subject in token exchange/on-behalf-of flows.

Never infer a user from headers or service names. If delegation is used, verify the claim/token profile, audience, and scope for the right service.

### 7.3. Roles, groups, and claim mapping

Roles/groups may be custom claims. Trust them only when both issuer and mapping are approved. Bind mappings to issuer, tenant, client, and version; never automatically treat a group named `admin` from an arbitrary issuer as internal admin privilege.

When roles/memberships change rapidly, tokens may contain stale claims. For sensitive actions, APIs may need introspection, account/session versions, cache invalidation, or lookups against an authoritative source.

## 8. Opaque tokens and introspection

Opaque tokens do not contain claims that the API can verify locally. Resource servers typically call the OAuth Token Introspection endpoint (RFC 7662) or an equivalent internal mechanism.

### 8.1. What to verify from introspection

Responses typically provide:
- `active`: whether the token is currently considered active.
- `scope`: granted permissions.
- `client_id`: client bound to the token.
- `sub`: subject if the token represents a user.
- `aud`: resource/audience.
- `iss`: issuer if provided by the profile.
- `exp`, `iat`, `nbf`: timestamps.
- `token_type` and other server metadata.

The API must verify the response comes from a trusted introspection endpoint over an authenticated channel, never letting a client supply a forged `active=true` JSON response.

### 8.2. Protecting the introspection endpoint

Resource servers must authenticate to the authorization server using supported mechanisms, restrict network access, and protect resource server credentials. Never expose introspection publicly so anyone can query whether a token is active.

Never send tokens to unverified endpoints. Avoid logging tokens in request bodies or query strings.

### 8.3. Caching introspection responses

Caching active responses reduces latency and load, but delays visibility of revocations. TTLs must align with risk and token lifetime. For urgently revoked tokens, stale caches can continue granting access until TTL expiration.

Recommended practices:
- Shorter TTLs for sensitive actions.
- Invalidation events when tokens/sessions are revoked.
- Never cache error or malformed responses as active.
- Key caches using a keyed token fingerprint/reference rather than storing raw tokens.
- Cap cache size and entry count.

On introspection timeout, the API must never assume the token is active. Fallbacks must be defined based on resource sensitivity; hard checks like issuer/audience/token validity must always remain enforced.

## 9. Revocation and token state

Tokens may be revoked before expiration due to logout, account disablement, grant revocation, credential compromise, or policy changes.

### 9.1. Revocation limits of offline JWT validation

JWTs verified offline do not require calling the issuer on every request. This improves availability and lowers latency, yet resource servers may not immediately learn that a token was revoked.

Ways to narrow the window:
- Short access token lifetimes.
- Introspection or state lookups.
- Denylist by `jti`/token reference until expiry.
- Account/session version or authorization epoch.
- Event-driven invalidation.
- Sender-constrained tokens to reduce the usability of stolen tokens elsewhere.

Never build denylists storing raw bearer tokens. Use issuer-issued `jti` values or keyed fingerprints with managed keys as references.

### 9.2. Logout and token revocation

An OAuth token revocation endpoint revokes tokens per authorization server semantics. However, JWT access tokens verified offline by resource servers may still be accepted until `exp` without state checks or another revocation mechanism.

APIs and issuers must agree on:
- Which tokens are revoked.
- Which token families/grants are affected.
- When resource servers receive updated state.
- Cache TTLs and propagation delays.
- Behavior when the revocation service is unavailable.

### 9.3. Account or role changes

If an account is disabled or a user loses a role, existing tokens may still carry prior claims. For sensitive data or privileged actions, check account/session versions or current entitlements near execution time.

Not every API needs a database lookup on every request. Choose a consistency model based on the impact of stale privileges persisting.

## 10. Sender-constrained tokens: mTLS and DPoP

A bearer token can be used by anyone holding it. If copied, an attacker can replay it during its lifetime. Sender-constrained tokens bind the token to a key/certificate that the client must prove it controls.

### 10.1. Mutual TLS-bound access tokens

With OAuth mTLS, access tokens can be bound to a client certificate. Resource servers must:
- Verify the TLS client certificate per trust policy.
- Verify the token and audience as usual.
- Check the confirmation claim or binding per profile, such as certificate thumbprint.
- Ensure the certificate on the TLS connection matches the certificate bound to the token.
- Handle proxy termination and certificate forwarding over trusted channels.
- Revoke or rotate certificates/tokens upon key compromise.

If TLS terminates at the gateway, the backend trusts only certificate metadata verified and injected by the gateway over a protected channel; never trust external client headers.

### 10.2. DPoP

Demonstrating Proof of Possession (DPoP) binds an access token to a client's public key using a per-request proof JWT. APIs must check the proof per profile:
- Proof signature verified with the public key indicated by the DPoP mechanism.
- HTTP method and target URI match the request.
- `iat` falls within the allowed window.
- `jti` has not been used within the replay window.
- `ath` binds the proof to the access token when required.
- Server nonce if required by policy/profile.
- Access token confirmation claim matches the key thumbprint.

A DPoP proof does not replace access token validation. The API must still verify issuer, audience, expiry, scope, and authorization. Maintain `jti`/replay state long enough to block proof reuse.

### 10.3. Sender constraints do not solve every risk

If an attacker compromises the endpoint or the client's private key, they can still generate valid proofs. Sender constraints reduce the value of an isolated stolen token, but do not replace key protection, endpoint security, short lifetimes, revocation, and monitoring.

## 11. Token validation middleware architecture

Token validation should run in a shared middleware or security component explicitly configured per API. Sharing code, however, does not mean sharing a single audience or policy across every service.

Conceptual flow:

    HTTP request
        |
        v
    Extract Authorization: Bearer token
        |
        v
    Parse safely and enforce size/format limits
        |
        v
    Select preconfigured issuer/profile
        |
        v
    Verify signature or introspect opaque token
        |
        v
    Validate issuer, audience, type and time
        |
        v
    Validate sender constraint if required
        |
        v
    Build verified principal/context
        |
        v
    Endpoint scope and authorization checks
        |
        v
    Object/tenant/business policy
        |
        v
    Execute request

### 11.1. Validation pseudocode

    validateAccessToken(request, apiPolicy):
        token = extractBearerToken(request)
        require token exists
        require token.size <= apiPolicy.maxTokenSize

        profile = apiPolicy.expectedTokenProfile
        issuerConfig = apiPolicy.trustedIssuer
        require issuerConfig is configured

        if profile.usesJwt:
            parsed = jwtLibrary.parse(token)
            require parsed.header.alg in issuerConfig.allowedAlgorithms
            require parsed.header.kid is validKeyIdentifier
            key = jwksCache.getKey(issuerConfig.jwksUri, parsed.header.kid)
            require key is trustedFor(issuerConfig.issuer)
            claims = jwtLibrary.verifyAndDecode(token, key, allowedAlgorithms)
        else:
            claims = introspectionClient.introspect(token)
            require claims.active == true

        require claims.iss == issuerConfig.issuer
        require apiPolicy.audience in claims.aud
        require claims.exp is validAndNotExpired
        require claims.nbf is absentOrAlreadyEffective
        require tokenTypeMatches(profile, parsed, claims)
        require requiredClaimsPresent(profile, claims)

        if apiPolicy.senderConstraintRequired:
            verifyBoundKeyOrCertificate(request, token, claims)

        principal = mapVerifiedPrincipal(claims, issuerConfig.mapping)
        return principal

    authorizeRequest(principal, request, endpointPolicy):
        require principal has requiredScope(endpointPolicy)
        require principal tenant matches resource tenant
        require policyAllows(principal, request.action, request.resource)
        return allow

Illustrative pseudocode, not a copy-paste production implementation. Your chosen library must enforce profile-compliant parsing, signature verification, key selection, and claim validation. For JWTs, never act on claims before signature verification completes. For opaque tokens, never accept unauthenticated introspection responses.

### 11.2. Per-API configuration constraints

Each API should explicitly declare:
- Trusted issuer(s).
- Audience/resource identifier.
- Token profile/type.
- Allowed signing algorithms or introspection endpoint.
- Minimum scopes per endpoint.
- Whether sender constraints are mandatory.
- Clock tolerance and token size limits.
- Revocation/cache policy.
- Claim mappings and tenant rules.

Never deploy a system-wide middleware that accepts every issuer, every audience, and every token type simply to reduce configuration effort.

## 12. Safely extracting tokens from HTTP requests

OAuth Bearer Token Usage transmits access tokens in the `Authorization` header:

    Authorization: Bearer ACCESS_TOKEN_VALUE

The API must:
- Accept only transport methods permitted by the profile.
- Reject tokens in query strings unless there is a highly specific protocol justification.
- Reject multiple `Authorization` headers or ambiguous syntax.
- Enforce header/token size limits.
- Never write the header into access logs.
- Ensure reverse proxies do not drop or mis-merge headers.
- Use TLS to protect tokens in transit.
- Never forward tokens to services outside the intended audience/trust path.

Query strings appear in browser histories, proxy logs, analytics, and `Referer` headers. Therefore, never place bearer tokens in URLs.

### 12.1. WWW-Authenticate and API errors

When a token is missing or invalid, APIs typically return `401` with an appropriate challenge, such as `Bearer` with `error="invalid_token"`. When a token is valid but lacks sufficient scope, APIs typically return `403` and may report `insufficient_scope` per profile.

Never disclose internal key IDs, issuer secrets, stack traces, or risk engine rules to untrusted clients. Internal audit logs can retain detailed reason codes.

Distinguish:
- **401 Unauthorized:** the request lacks valid credentials for the API.
- **403 Forbidden:** the principal is identified but not permitted to perform the action.
- **400 Bad Request:** request syntax/headers violate the contract.
- **503 Service Unavailable:** a required dependency such as introspection is unavailable and policy selects safe denial.

Do not swap `401` and `403` arbitrarily; consistent semantics help clients handle token refreshes and operators investigate incidents.

## 13. Caching, performance, and availability

Token validation affects every protected request. Caching reduces latency but must preserve trust boundaries.

### 13.1. Caching JWKS

JWKS caches store issuer public keys, not token validation outcomes. You need TTLs, refreshes, and a key rotation strategy. On an unknown `kid`, refresh in a controlled manner; do not allow attackers to send millions of fake `kid` values forcing continuous JWKS calls.

### 13.2. Caching validation results

Validation results can be cached briefly keyed by token fingerprint, issuer, audience, profile, and policy version. The cache must:
- Avoid using raw bearer tokens as cache keys when unnecessary.
- Never exceed `exp` or policy revocation windows.
- Invalidate when keys, issuers, accounts, or policies are revoked.
- Partition caches by audience and tenant.
- Never cache dependency failures as active results.
- Bound memory usage and withstand cache stampedes.

Validation caches cannot detect immediate role/membership changes without invalidation or state checks.

### 13.3. When dependencies fail

If the JWKS or introspection endpoint fails:
- Never accept unverified tokens automatically.
- Cached keys within TTL may be used if policy permits and the key has not been revoked.
- For opaque tokens, if active state cannot be confirmed, typically deny or use an approved fallback.
- Never skip expiry, audience, or signature checks.
- Emit metrics/alerts and reason codes for dependency outages.
- Implement circuit breakers, timeouts, and bounded retries.

Fail-open behavior turns an outage into an authentication bypass. Any fallback must restrict resources/actions and be approved by the threat model.

## 14. Threat model for token validation

| Threat | How it happens | Impact | Controls |
| --- | --- | --- | --- |
| **Signature bypass** | Decode token without verifying signature. | Attacker modifies `sub`, scope, or role. | Use standard libraries and enforce verification before reading claims. |
| **Algorithm confusion** | Trust token-selected `alg` or mix RSA/HMAC. | Forged signatures accepted. | Fixed algorithm allowlist, key type validation. |
| **Issuer confusion** | Accept arbitrary or lookalike issuers. | Untrusted source trusted. | Exact issuer matching from trusted configuration. |
| **Audience confusion** | Token issued for another API/client accepted. | Cross-service token misuse. | Audience/resource validation and dedicated token profiles. |
| **ID Token substitution** | Using ID Token as bearer access token. | Semantics and audience bypassed. | Separate token types, audiences, and validators. |
| **Expired/not-yet-valid token** | Skipping `exp`/`nbf` or bad clock. | Credentials accepted outside validity window. | Trusted clock, boundary checks, and small tolerance. |
| **JWKS injection/DoS** | Trusting `jku`/`x5u`/`kid` or unbounded fetches. | Attacker-controlled keys or resource exhaustion. | Preconfigured JWKS URI, `kid` validation, rate limits. |
| **Stale authorization claims** | Role/membership revoked while old token remains valid. | Revoked permissions persist. | Short lifetimes, introspection, versions, or invalidation. |
| **Bearer token replay** | Token copied and used from another client. | Unauthorized access during lifetime. | Sender constraints, token protection, revocation, monitoring. |
| **DPoP proof replay** | Proof JWT reused within replay window. | Forged request accepted. | `jti` store, `iat` window, `ath`, nonce, and key binding. |
| **Opaque token cache staleness** | Active cache persists after revocation. | Revoked token still accepted. | Short TTL, event invalidation, and action-based policy. |
| **Cross-tenant access** | Trusting client-supplied tenant claims or resource IDs. | Access to another tenant's data. | Tenant mapping and object-level authorization. |
| **Token leakage** | Token appears in URLs, logs, or telemetry. | Bearer credential exposed. | `Authorization` header, TLS, redaction, and secret-safe logging. |

## 15. Testing token validation

Testing must cover valid tokens, malformed tokens, time boundaries, key rotation, issuer outages, and authorization scenarios. Do not test only a single validly signed JWT.

| Test case | Expected result |
| --- | --- |
| Valid signature JWT, matching issuer/audience, not expired | Token passes validation; authorization evaluated next. |
| Modified payload with original signature | Rejected due to invalid signature. |
| `alg` outside allowlist or `alg=none` | Rejected. |
| Nonexistent `kid` | Rate-limited JWKS refresh; rejected if key still missing. |
| Lookalike issuer not matching exactly | Rejected. |
| Audience for a different API | Rejected. |
| ID Token sent to resource API | Rejected for wrong token profile/audience. |
| Past `exp` or future `nbf` | Rejected accounting for clock tolerance. |
| Token with insufficient scope | Validation may succeed; endpoint authorization returns `insufficient_scope`/403. |
| Opaque token introspection `active=false` | Rejected. |
| Introspection timeout | Apply defined fallback; never assume active. |
| Stale JWT role after user loses permission | State check/invalidation blocks sensitive action per policy. |
| mTLS-bound token used with another certificate | Proof/binding rejected. |
| Reused `jti` in DPoP proof | Replay rejected. |
| Staging token sent to production API | Rejected per issuer/audience/environment policy. |
| Missing or oversized token in Authorization header | Safely rejected without logging token. |

### 15.1. Testing libraries and configuration

- Run test suites tailored to your JWT/OAuth/OIDC profiles.
- Test parsers with malformed tokens, duplicate headers, and wrong claim types.
- Test Unicode/URL handling and issuer string matching per profile.
- Test overlapping key rotation and compromised-key handling.
- Test cache invalidation and dependency outages.
- Verify logs contain no tokens or `Authorization` headers.
- Verify endpoints reject tokens passed in query strings.
- Verify gateways/backends ignore spoofed identity headers.

## 16. Practical scenario: valid access token with wrong audience

**Context:** A backend client obtains an access token from the authorization server to call `inventory-api`. Due to a misconfiguration, the client sends the same token to `payments-api`. The JWT has a valid signature, correct issuer, and 10 minutes left until `exp`. The token carries scope `inventory.read`.

**Analysis:**

1. The valid signature proves the token was signed by the trusted issuer.
2. The correct issuer confirms the source of issuance.
3. However, the audience is `inventory-api`, not `payments-api`.
4. Scope `inventory.read` does not grant permission to call the payments API.
5. If `payments-api` checks only signature and `exp`, it could accept a token outside its intended purpose.

**Correct response:**

- `payments-api` checks its own audience/resource identifier and rejects the token.
- The client requests a new access token with the appropriate resource/audience and scopes.
- The API logs audit reason code `AUDIENCE_MISMATCH` without logging the raw token.
- Review gateway and shared middleware configurations to ensure each API enforces its own audience.
- Add negative tests preventing `inventory-api` tokens from being accepted at `payments-api`.

**Question:** If the token carried scope `payments.write` while its audience remained `inventory-api`, should `payments-api` accept it? No. Scope does not replace audience; the token must be issued for the resource server receiving the request.

## 17. Token validation implementation checklist

- [ ] Define the API as a resource server accepting only the agreed access token type.
- [ ] Distinguish access tokens, ID Tokens, refresh tokens, client assertions, and logout tokens.
- [ ] Configure issuers and JWKS/introspection endpoints from trusted sources.
- [ ] Verify signatures before trusting JWT claims; never merely decode tokens.
- [ ] Enforce a fixed algorithm allowlist and validate key type/use.
- [ ] Reject `alg=none` and algorithm confusion.
- [ ] Never fetch JWKS from arbitrary token URLs; rate-limit refreshes for unknown `kid`.
- [ ] Match issuer exactly and verify the API's audience/resource.
- [ ] Verify `exp`, `nbf`, `iat`, clock skew, and maximum lifetime.
- [ ] Verify token type/profile and required claims.
- [ ] Parse scopes properly; never use substring matching.
- [ ] Distinguish client principals, user subjects, and delegated identities.
- [ ] Enforce tenant binding, membership, and resource ownership.
- [ ] Check revocation/stale claims based on sensitivity.
- [ ] For opaque tokens, authenticate introspection responses and cache with appropriate TTLs.
- [ ] For mTLS/DPoP, verify proofs and key/certificate bindings.
- [ ] Accept bearer tokens only via `Authorization` header per profile; avoid query strings.
- [ ] Never log raw tokens, `Authorization` headers, or secrets.
- [ ] Return consistent 401/403 and `WWW-Authenticate` responses without disclosing internal config.
- [ ] Implement timeouts, rate limits, caches, circuit breakers, and approved fallbacks.
- [ ] Test issuer/audience/type confusion, signature bypass, expiry, replay, revocation, and cross-tenant cases.

## 18. Self-check questions

**1. What is token validation?**  
Verifying issuer provenance, integrity, audience, lifetime, token type, and related conditions before an API treats a token as evidence for a request.

**2. Is decoding a JWT the same as verifying a JWT?**  
No. Decoding only reads header/payload; you must verify the signature using keys from a trusted issuer and validate claims per profile.

**3. Why must an API check audience?**  
To ensure the token was issued for the intended resource server. A token valid at API A is not automatically valid at API B.

**4. Can an ID Token be used as an access token?**  
No. ID Tokens are for OIDC clients; access tokens are for resource servers/APIs. Separate validators and audiences are required.

**5. Is a valid signature enough to allow a request?**  
No. You must also verify issuer, audience, expiry, token type, scope, sender constraints, and authorization on the resource/action.

**6. How are opaque tokens validated?**  
Typically through a trusted introspection endpoint or an agreed state-lookup mechanism; their claims cannot be verified by decoding.

**7. Why is immediate revocation difficult with offline JWT validation?**  
Resource servers verify tokens without querying the issuer, so they do not see recent revocations without a denylist, introspection, versioning, or event invalidation.

**8. Does scope replace object-level authorization?**  
No. Scope grants API/resource-level permissions; the API must still verify the subject is authorized on the specific object and tenant.

**9. What do DPoP or mTLS-bound tokens help achieve?**  
They bind tokens to keys/certificates that the client must prove control over, reducing the risk of standalone stolen token reuse. APIs must still validate tokens and authorization.

**10. What should happen if the introspection or JWKS endpoint fails?**  
Apply the defined fallback; never automatically accept unverified tokens, never skip issuer/audience/expiry checks, and log/alert the dependency failure.

**Key takeaways:** Token validation is the API's trust boundary. Verify tokens against the proper issuer, key, audience, lifetime, and profile; distinguish access tokens from other tokens; verify scopes and sender constraints; handle revocation and caching deliberately; and enforce authorization separately on tenant, action, and resource. A valid signature is only one part of accepting a request.
