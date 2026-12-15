# Signature Verification or Opaque Token Status Checking

Suppose the Orders API receives the header `Authorization: Bearer eyJ...`. Should it split the token string into three parts and read the payload? Should it call the authorization server to ask whether the token is still valid? These two approaches serve different token models, and **choosing the wrong verification mechanism can cause the API to trust a forged credential, a revoked token, or a token meant for another service**.

With a **signed JWT access token (JWS)**, the resource server can typically **verify the signature and mandatory claims locally** using a key authorized by the issuer. With an **opaque access token**, the resource server cannot determine the token's permissions by decoding the string itself; it must **look up status and metadata from an authoritative component**, usually via OAuth 2.0 Token Introspection (RFC 7662). These are two ways to determine whether a credential is accepted, but **both must proceed to checking audience, scope, time validity, and permissions on the actual resource**.

This lesson belongs to the **Token validation** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The goal is to grasp trust boundaries and token lifecycles, distinguish JWT/opaque and access/refresh/ID tokens in OAuth 2.0/OIDC authentication and authorization, and detect misused, stolen, revoked, or replayed tokens.

After studying, you will be able to:

- Distinguish **JWT signature verification**, **claims validation**, **opaque token status checking**, and **authorization decisions**.
- Build a secure JWT access token verification flow with issuer/JWKS, allowed algorithms, `aud`, `exp`, `nbf`, `scope`, and token type.
- Use the introspection `active` response to verify opaque tokens without assuming `aud` or `scope` is always present.
- Explain the impact of **caching, expiration, signing key rotation, revocation, and introspection connection failures**.
- Recognize flaws: accepting `alg=none`, confusing HS256/RS256, trusting key URLs from the token, using ID tokens as access tokens, skipping audience checks, or treating `active=true` as sufficient.
- Design negative tests and incident handling for web, mobile, and service-to-service APIs.

## 1. What must be verified when receiving a token?

A token is a **credential** presented by the caller. An API needs to answer several independent questions:

| Question | Signed JWT | Opaque token |
| --- | --- | --- |
| **Who issued it?** | Verify issuer and signature with a trusted key | Trust the configured AS/lookup source; verify metadata if provided |
| **Was the token tampered with?** | JWS signature protects integrity under an accepted algorithm | The opaque string itself carries no meaning for the API to decode; the AS determines whether the token exists/is valid |
| **Is it still valid?** | Check `exp`, `nbf`, and other conditions | Check `active` from introspection, `exp`, and corresponding policy |
| **Which API is it for?** | Check AS-signed `aud` and token profile | Determine audience/resource from introspection or a trusted resource-binding contract |
| **What is it allowed to do?** | Check verified scope/permissions | Check scope/permissions from trusted response |
| **Has it been revoked?** | Self-contained JWTs do not self-report revocation; needs extra mechanism if mandatory | Introspection can usually return `active=false`, subject to cache freshness and policy |
| **Does it have permission on this data?** | API checks owner/tenant/role and business rules | API still checks owner/tenant/role and business rules |

**A valid signature** does not mean **the token can be used at this API**. **`active=true`** also does not mean **every operation is permitted**. Both are merely steps in verifying the credential.

A general policy:

```text
allow(request, token) =
    trustedTokenType(token)
    AND trustedIssuer(token)
    AND validIntegrityOrTrustedStatus(token)
    AND validTimeAndCurrentState(token)
    AND intendedAudienceIncludesThisApi(token)
    AND grantedScopeAllowsAction(token, request.action)
    AND subjectHasPermissionOnObject(token, request.object)
    AND additionalPolicyPasses(token, request)
```

Every condition must be verified using data from a **trusted source**, not self-asserted by the client via headers or body.

## 2. Trust model: issuer and consumer of the token

In OAuth 2.0, three roles are directly involved:

1. **Authorization server (AS):** authenticates the client or user under the appropriate grant, enforces policy, and issues access tokens. The AS or a delegated service manages signing keys/token status.
2. **Client:** web app, mobile app, or service that receives, holds, and presents the token when calling the API. **Possessing** a token does not make client-supplied claims trustworthy.
3. **Resource server (RS):** the API owning the resource, responsible for verifying credentials and deciding whether the request proceeds.

```mermaid
flowchart TD
    C[Client with access token] -->|HTTPS + Bearer token| API[Resource server]
    API --> FORMAT{Token profile/type accepted by API}
    FORMAT -->|Signed JWT access token| JWT[Verify JWS + iss + aud + exp + scope]
    FORMAT -->|Opaque access token| INT[Query AS via trusted introspection]
    FORMAT -->|Wrong type/unsupported| DENY[Deny]
    INT --> STATUS{active and resource binding valid?}
    STATUS -->|No| DENY
    STATUS -->|Yes| POLICY[Check business permissions]
    JWT -->|Invalid| DENY
    JWT -->|Valid| POLICY
    POLICY -->|Authorized| OK[Execute operation]
    POLICY -->|Insufficient permission| DENY
```

**Do not choose a verifier just by seeing whether "the attacker-sent token has two dots."** A system may support both JWT and opaque tokens, but must define clear **trusted issuers, token profiles, acceptance paths, and acceptance policies**. Falling back from a failed JWT check to an opaque lookup, or vice versa, may only be done when **designed and constrained safely**, never as a way to bypass signature verification errors.

### 2.1. An access token is not an ID token or refresh token

| Credential | Where is it used? | Why are they not interchangeable? |
| --- | --- | --- |
| **Access token** | Sent to API/resource server with matching audience | Carries access rights according to scope and policy |
| **ID token (OIDC)** | OIDC client verifies login outcome | `aud` is usually the client ID, not the API; does not replace an access token |
| **Refresh token** | AS token endpoint | Obtains a new access token under the grant; not sent to APIs |
| **Session cookie** | Web backend/IdP managing session | Application session credential, not implicitly an OAuth access token |

An API must not accept just any "properly signed" JWT as an access token. In systems using the **RFC 9068 JWT Access Token Profile**, the `typ` header may be `at+jwt`; the profile/token type must be verified alongside issuer, audience, and mandatory claims. `typ` helps separate types, but **does not create trust by itself**.

## 3. Signed JWT: what does a signature actually prove?

A common JWS Compact Serialization has the structure:

```text
BASE64URL(protected_header) . BASE64URL(payload) . BASE64URL(signature)
```

**Header** describes the algorithm `alg` and may contain `kid` to select a key. **Payload** can be a JSON JWT Claims Set containing `iss`, `sub`, `aud`, `exp`, `scope`. **Signature** proves the message has not been altered and was created with the signing key corresponding to the verification key.

**Illustrative header** example:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-2026-01"
}
```

**Illustrative payload** example:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "token-identifier-001"
}
```

The JSON snippets above **are not a valid JWT** and cannot be trusted without a verifiable signature. Anyone can Base64URL-encode a forged payload with `scope=orders.admin`. Decoding the payload **is not** verifying the token.

### 3.1. Signing is not encryption

A JWT using **JWS signing** generally has a readable payload. A signature ensures integrity and key-source authenticity; it does not hide `sub`, email, role, or scope. If confidentiality of the contents is required, **JWE** or opaque tokens may be used by design, but encryption **does not replace** issuer, audience, expiry, and policy checks.

JWE Compact Serialization typically has **five parts**. A system accepting JWE or nested JWTs needs dedicated configuration to decrypt, verify origin, and check the post-decryption token structure per the profile; never allow API access solely because "decryption succeeded." This lesson focuses on **JWS** and opaque access tokens.

### 3.2. Secret keys and public keys

- **Asymmetric signatures** such as RS256 or ES256: the AS holds the **private signing key**; the RS only needs the **public verification key**. The RS can verify without having the ability to sign new tokens.
- **HMAC** such as HS256: the AS and RS share a **shared secret**. Any party holding the verification secret can also forge a valid MAC; the trust model is therefore significantly different and secret distribution must be tightly controlled.
- **`alg=none`** indicates an unsigned JWT under JWS Unsecured JWT, **unsuitable** as an access token requiring cryptographic verification in typical APIs; verifiers must reject it unless explicitly allowed by a specialized profile.

There is no single "safest algorithm for all systems"; choose and restrict algorithms based on your threat model, recommendations/profile, and maintained libraries. **A verifier must never blindly trust whatever `alg` an attacker puts in the header.**

## 4. JWT access token verification pipeline

A resource server using JWT access tokens should execute the following steps in **a well-defined policy pipeline**:

1. **Receive credential over the proper channel:** use HTTPS and a standard mechanism such as `Authorization: Bearer <access-token>` or DPoP tokens when DPoP is deployed. Do not accept tokens arbitrarily from query strings, logs, or custom headers.
2. **Identify the accepted token profile:** only accept access tokens from configured ASs. Check `typ` or token-type indicators per profile; do not allow ID tokens, refresh tokens, or other business JWTs through.
3. **Validate JOSE header safely:** algorithm is in the allowlist; key type, `use`/`key_ops`, and `kid` align with the trusted key set. Reject dangerous configurations like `alg=none` or HS/RS confusion.
4. **Verify signature:** use a reputable cryptographic library and a verification key belonging to a **preconfigured trusted issuer**, never trusting an arbitrary key attached by the token.
5. **Verify issuer:** `iss` matches the configured issuer under exact/profile semantics, without confusing two providers sharing the same `sub`.
6. **Verify audience:** `aud` contains the identifier of **this specific API**. A token for the Billing API cannot be used at the Orders API, even with the same signing key.
7. **Verify timestamps:** check `exp`, `nbf`, and other time claims per profile. Allow only small bounded clock skew; reject expired or not-yet-valid tokens.
8. **Verify schema:** JSON types/mandatory claims, token type, string/array audience values, scope string/provider format, size limits, and profile conditions.
9. **Verify additional status if needed:** `jti`/denylist, `session_version`, membership, or account status if timely revocation is required.
10. **Authorization:** verify scope, user/service permissions, tenant, owner, object, and all business conditions. If the token is sender-constrained, verify DPoP/mTLS.

```mermaid
flowchart TD
    IN[Bearer JWT] --> TYPE[Profile, JOSE header, and allowed algorithm]
    TYPE -->|Invalid| REJ[Deny]
    TYPE --> KEY[Verification key of configured issuer]
    KEY --> SIG{Signature valid?}
    SIG -->|No| REJ
    SIG -->|Yes| CLAIMS{iss, aud, exp, nbf, token type valid?}
    CLAIMS -->|No| REJ
    CLAIMS -->|Yes| SCOPE{Scope and context match?}
    SCOPE -->|No| REJ
    SCOPE -->|Yes| OBJECT[Owner, tenant, business state]
    OBJECT -->|Insufficient permission| REJ
    OBJECT -->|Authorized| OK[Allow]
```

### 4.1. `iss` and `aud` cannot be skipped

Examples:

| `iss` | `aud` | Current resource server | Conclusion |
| --- | --- | --- | --- |
| `https://login.example.com` | `https://api.example.com/orders` | Orders API trusts that issuer | May proceed if signature/expiry/permissions are valid |
| `https://other-idp.example` | `https://api.example.com/orders` | Orders API does not trust this issuer | Reject |
| `https://login.example.com` | `https://api.example.com/payroll` | Orders API | Reject: wrong audience |
| `https://login.example.com` | `orders-web-client` | Orders API | Likely ID token/client audience; reject under access-token profile |

`iss` answers **who issued it**, `aud` answers **who may receive it**. Having `sub=user-42` and a valid signature is never enough to grant read access to all data. The API must restrict scope per least privilege.

### 4.2. `exp`, `nbf`, `iat`: unit is seconds

JWT `NumericDate` represents **seconds** since the Unix epoch, not JavaScript milliseconds. `exp` is the instant from which the token must no longer be accepted; `nbf` is the instant when acceptance begins. `iat` tells when it was issued, **not that the user just re-authenticated**.

Conceptual rule example:

```text
if now >= exp + allowedClockSkew: reject
if now + allowedClockSkew < nbf: reject
if tokenLifetime > maxAllowedLifetime: reject    # if policy sets a max TTL
if iat is impossibly far in future: reject       # if policy requires
```

Clock skew should only be a **small configured tolerance**, never an excuse to accept access tokens expired long ago. Synchronize infrastructure clocks and reject mistyped claims safely.

## 5. JWKS and signing key rotation: where does the API get public keys?

For asymmetric signatures, the AS typically publishes a **JSON Web Key Set (JWKS)** containing public keys. The resource server configures the trusted issuer and JWKS endpoint from securely managed metadata. `kid` in the header only selects a key **within the trusted issuer's key set**.

```mermaid
sequenceDiagram
    participant API as Resource server
    participant CONFIG as Trusted issuer configuration
    participant JWKS as AS JWKS endpoint
    participant CLIENT as Client
    API->>CONFIG: Retrieve configured issuer and JWKS URL
    API->>JWKS: Fetch JWKS over trusted channel
    JWKS-->>API: Current public key set
    CLIENT->>API: JWT with kid and signature
    API->>API: Select key by kid from trusted JWKS cache
    API->>API: Verify alg, signature, claims, and permissions
    API-->>CLIENT: Allow or deny
```

Important implementation points:

- **Never fetch `jku`, `x5u`, or key URLs provided by an unverified JWT header**, unless a specific profile defines explicit pinning/allowlisting/secure verification. Otherwise, you risk SSRF and accepting attacker keys.
- **Never treat `kid` as a file path, SQL/LDAP expression, or URL** outside looking up an approved key list. `kid` is untrusted input used to look up a key identifier.
- **Scope JWKS caches to the issuer**: key IDs can collide between two issuers; never share keys merely because `kid` matches.
- **Check key type and intended use** against the signing algorithm; do not misuse encryption keys or symmetric keys for asymmetric algorithms.
- **When the AS rotates keys**, it may be necessary to accept both old and new public keys for an overlap window to verify unexpired tokens. JWKS distribution intervals and access token TTLs must be designed together.
- **Do not refetch JWKS without limits on every unknown `kid`**: an attacker can cause DoS using floods of tokens with random `kid` values. Use caching, bounded refresh, rate limiting, and fail-closed when no valid key is found.

### 5.1. Compromised or revoked signing key

If a **private signing key is compromised**, an attacker can mint JWTs with valid signatures. Checking signatures against the affected public key is **no longer sufficient for trust**. AS/RS must execute incident response: retire the key, update JWKS/trust configuration, invalidate affected tokens, rotate keys, and analyze impact. This is different from **revoking an individual access token**.

Normal JWKS rotation should not disrupt valid tokens; **key compromise** may require immediately invalidating even unexpired tokens. Exact decisions depend on policy and infrastructure capabilities.

## 6. Pseudocode for JWT verification in Java/backend

Do not hand-roll RSA/ECDSA algorithms or JWT parsers using string splitting. Use a maintained security library and configure issuer, audience, algorithms, and token profile. Java-style pseudocode:

```java
// PSEUDOCODE: use a trusted JWT verifier framework, not an actual library API.
VerifiedAccessToken verifyJwtAccessToken(String compactJwt) {
    JwtVerificationPolicy policy = JwtVerificationPolicy.builder()
        .trustedIssuer("https://login.example.com")
        .trustedJwksUri("https://login.example.com/.well-known/jwks.json")
        .expectedAudience("https://api.example.com/orders")
        .allowedSigningAlgorithms(Set.of("RS256"))
        .requiredTokenType("at+jwt")
        .maxClockSkewSeconds(60)
        .build();

    // verify(...) must check signature, header, issuer, audience,
    // expiration, not-before, token profile, and claims schema.
    return trustedJwtVerifier.verify(compactJwt, policy);
}

HttpResponse getOrder(HttpRequest request, String orderId) {
    VerifiedAccessToken token = verifyJwtAccessToken(
        readBearerCredential(request)
    );
    if (!token.scopes().contains("orders.read")) {
        return forbidden();
    }
    Order order = ordersRepository.load(orderId);
    if (order == null) {
        return notFound();
    }
    if (!authorizationPolicy.canReadOrder(
            token.subject(), token.issuer(), order)) {
        return forbidden();
    }
    return ok(onlyAllowedFields(order, token.subject()));
}
```

In real code, a library might not enforce all constraints in a single call: you must **configure dedicated validators** for issuer/audience/type/clock/claims if the framework requires them. `trustedJwksUri` is an example of an application-**preconfigured** URL; never take arbitrary URIs from the token. Identify subjects by the **(issuer, subject)** pair when supporting multiple issuers.

### 6.1. Do not "decode and check `exp`"

Wrong:

```java
// WRONG: anti-pattern example, never use for authorization.
String payload = base64UrlDecode(jwt.split("\\.")[1]);
if (json(payload).getLong("exp") > now()) {
    return allow();
}
```

This snippet **verifies no signature, issuer, audience, token type, scope, or object permission**. An attacker can forge a payload with a future `exp`. `Base64URL` is a representation encoding, **not data protection**.

## 7. Opaque token: verifying status via the authorization server

An **opaque access token** is typically an unpredictable string carrying no structure the resource server can decode itself to infer permissions. Example:

```text
Authorization: Bearer riZ8Mf9QnB...opaque-random-value
```

The resource server must not assume this string is valid just because it looks "random" or appeared in a request. It must query an **authoritative AS/token service** or look up status in trusted infrastructure.

OAuth 2.0 Token Introspection (RFC 7662) defines an endpoint for a resource server to submit a token and receive **validity metadata**. The core field is the boolean `active`; additional info such as scope, client ID, subject, audience, issuer, and expiry may be returned according to AS permissions and configuration.

### 7.1. Introspection flow

```mermaid
sequenceDiagram
    participant CLIENT as OAuth client
    participant API as Orders API
    participant AS as Authorization server
    participant DB as Token status / grant store
    CLIENT->>API: Authorization: Bearer opaque-token
    API->>AS: POST /introspect + token (API authenticates to AS)
    AS->>AS: Verify resource server identity and permission
    AS->>DB: Look up token, status, audience, scope, expiry
    DB-->>AS: Result
    AS-->>API: active=true + permitted metadata, or active=false
    API->>API: Check resource binding, scope, policy
    API-->>CLIENT: 200/401/403 per result
```

Illustrative HTTP example per RFC 7662 (the resource server authentication mechanism here **is assumed preconfigured**, with no real secret placed in the example):

```http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

The AS must protect the introspection endpoint, use HTTPS, and **authenticate callers per policy** such as mTLS, client authentication, or an equivalent mechanism; never expose a public introspection endpoint allowing anyone to probe tokens and harvest private metadata.

`token_type_hint` is a **hint** to help the AS optimize lookup, **not proof** that the token was verified as an access token. The AS may ignore the hint and verify the true format/type per contract. A resource server must not accept a refresh token via introspection merely because the client sent `token_type_hint=access_token`.

### 7.2. Response when token is active

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-web",
  "sub": "user-42",
  "iss": "https://login.example.com",
  "aud": "https://api.example.com/orders",
  "exp": 1795000900,
  "iat": 1795000000
}
```

This is an **illustrative response per an AS contract**; not all fields are mandatory in RFC 7662. `active=true` signals that the AS considers the token active **in the context of the reply**; the resource server must still verify **the token is meant for the current API**, has the right scope, and satisfies data-level policy.

### 7.3. Response when token is inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
```

Under RFC 7662, a token that is invalid/inactive or that the resource server is not permitted to introspect may receive an `active=false` response. The AS does not need to disclose why the token failed; this reduces the risk of leaking account/token status. **HTTP 200 here indicates the introspection call succeeded, not that the token is valid.** The resource server must inspect the boolean `active`, not just the HTTP status code.

If a 401/403 error response comes from the **introspection endpoint** because the API failed to authenticate to the AS, that is an **inter-service connection/authentication failure**, not a signal to allow the end client access.

## 8. `active=true` is not enough: binding audience and permissions

A common omission when using opaque tokens is:

```text
if introspection.active == true:
    allowAll()
```

**Wrong.** The token might have been issued for the Billing API or carry `scope=orders.read` while the client requests order deletion. You must verify **resource binding, scope, and business policies**.

| Metadata from introspection | RS must verify | Notes |
| --- | --- | --- |
| `active` | Must be boolean `true` | Do not loosely coerce string `"true"` to boolean |
| `aud` | Contains the current API's resource identifier, **if AS returns this claim** | RFC 7662 does not require every AS to return `aud` |
| `scope` | Contains required permission for the endpoint per contract | Do not infer full permissions if response omits scope |
| `iss` | Configured and trusted issuer when metadata is present | Protect endpoints and routes per the right AS |
| `client_id` | Client issued the token, checked against policy when needed | Does not replace audience |
| `sub` | Token subject for owner/tenant authorization | For S2S, may represent the client/workload |
| `exp` | Expiration and cache/policy bounds if returned | `active` may also reflect expiry at the AS |
| `token_type`/`cnf` | Token type and sender constraint when used by contract | Do not accept wrong type or skip proof checks |

### 8.1. What if introspection does not return `aud`?

**Do not infer the token is meant for you just because `active=true`.** A **trusted resource-binding mechanism agreed upon with the AS** is required, such as:

- Introspection **authorized by resource server identity**, returning active only for tokens intended for that specific RS; or
- Dedicated metadata/resource identifier per contract, confirmed by the AS and compared by the RS; or
- Centralized AS/gateway audience management proving tokens cannot be accepted at out-of-scope APIs.

Without reliable evidence identifying which API the token was issued for, the resource server should **reject and fix the configuration/contract**, rather than broadening access. Explicitly document **which introspection endpoint, which RS identity, which audience, and which metadata fields** are checked.

### 8.2. Successful introspection does not guarantee object permissions

A token with `active=true` and `scope=orders.read` still must not allow reading `GET /orders/9001` if order 9001 belongs to another tenant. The final decision must check **owner, tenant, role, state, and field-level policy** against current data.

## 9. Pseudocode for handling opaque access tokens

```text
function authorizeOpaqueToken(request, orderId):
    rawToken = readBearerCredential(request)
    if rawToken missing or violatesInputPolicy:
        return 401 Unauthorized

    result = trustedIntrospectionClient.introspect(
        token = rawToken,
        asEndpoint = CONFIGURED_INTROSPECTION_URL,
        resourceServerIdentity = CONFIGURED_RS_CREDENTIAL
    )

    if result unavailable or response invalid:
        # Never treat an AS network error as a valid token.
        return rejectOrServiceUnavailableAccordingToPolicy()
    if result.active != true:
        return 401 Unauthorized

    if !isForThisResource(result, CONFIGURED_AUDIENCE_POLICY):
        return 401 Unauthorized
    if !hasScope(result.scope, "orders.read"):
        return 403 Forbidden

    order = orderRepository.load(orderId)
    if order not found:
        return 404 Not Found
    if !currentAuthorizationPolicy.canRead(result.sub, order):
        return 403 Forbidden

    return 200 OK with allowedFields(order)
```

This is **pseudocode**: not actual Java library method names. `isForThisResource` must rely on **trusted metadata or a resource-bound introspection contract**, not on the client's request.

**Fail closed** means that when the credential cannot be verified, the API **does not allow access**. Depending on design, an AS-unavailable error may return `503 Service Unavailable` instead of `401` to indicate an infrastructure problem, but protected data must never be returned simply because introspection is temporarily down.

## 10. Local JWT vs. introspection: latency, caching, revocation

| Criterion | Locally verified JWT/JWS | Opaque token via introspection |
| --- | --- | --- |
| Where token state lives | JWT holds signed claims; verifiable offline | AS/token store is the authoritative source of current status |
| Basic verification | Signature + issuer, audience, time, token type, claims | Trusted HTTP call returning `active` + metadata, followed by policy checks |
| Network per request | Not required once public keys/JWKS are cached | Typically required unless introspection is cached |
| Latency | Usually low; scales horizontally independently | Depends on AS/network/cache |
| Individual token revocation | Needs denylist, short TTL, session/policy lookup, or other design | AS can reflect via `active=false`, though caching delays it |
| Key rotation | Requires distributing/updating JWKS | AS backend handles token issuance/status; RS still secures connection |
| Claim exposure risk | Signed JWTs typically have readable payloads | Opaque strings do not expose contents directly to token holders |
| Concentration risk | Library/JWKS/claims correctness at each RS | Availability/security of introspection endpoint and token store |
| Actual data permissions | Still checks owner, tenant, and current policy | Still checks owner, tenant, and current policy |

**Opaque is not inherently safer than JWT**, nor is JWT inherently better in every architecture. Opaque fits when centralized state management is needed and claims must not be exposed in the token; JWT is convenient when distributed verification, low latency, and balanced lifetime/revocation trade-offs are desired.

### 10.1. How to cache introspection without defeating revocation?

Calling introspection over the network on every request can increase latency and AS load. The RS often wants to **cache verified metadata**, which creates a **window where a revoked token continues to be accepted from cache**.

A cache policy should:

1. Cache only results from an authenticated AS; never cache network-error responses as `active=true`.
2. Bound cache lifetime by **risk level, `exp` if present, and revocation-latency targets**.
3. Partition cache entries by **token and resource server/issuer context**, avoiding using API A's introspection result as proof of access for API B.
4. Consider short, controlled caching of `active=false` to curb load/abuse; avoid breaking newly minted tokens if flows have special mechanisms.
5. Limit cache memory/size, avoiding raw tokens in logs or easily exposed keys; consider token digests/HMACs as cache keys by design.
6. Provide invalidation/push events or very short lifetimes for sensitive operations when near-instant revocation is required.

**Example:** the AS revokes a token at 12:00, but the RS caches `active=true` until 12:02. During those two minutes, the RS may still allow requests absent other checks. This is a **deliberate trade-off** that must be documented in the threat model, not an "instant revocation" property of opaque tokens.

### 10.2. JWT and permission changes

A signed JWT has 10 minutes left before `exp`, yet the user just lost `orders.write`. If the API only reads `scope/roles` claims from the JWT without checking current policy, the stale permission remains usable until expiry. Consider:

- **Short-lived**, tightly scoped/audience-restricted access tokens.
- Checking **owner/tenant/permission** data at the API at request time.
- **`jti`/denylist** or backend session/credential version checks when rapid revocation is needed.
- Introspection/token status checking for JWTs if the architecture supports a hybrid approach.
- Handling key compromise differently from normal logout.

Revoking a **refresh token** normally prevents obtaining new access tokens, but **does not immediately invalidate all previously issued JWT access tokens** if verifiers accept them offline until `exp`.

## 11. Access token verification does not replace authorization

An API may receive a validly signed JWT or an opaque token with `active=true` and `scope=orders.read`. That only tells the API it **may consider the read request further**. It does not prove the user can view every order.

```mermaid
flowchart TD
    TOKEN[Valid token] --> AUD{Matches API audience?}
    AUD -->|No| DENY[Deny]
    AUD -->|Yes| SC{Has scope orders.read?}
    SC -->|No| DENY
    SC -->|Yes| DATA{User authorized for order and tenant?}
    DATA -->|No| DENY
    DATA -->|Yes| FIELD{Data fields permitted to display?}
    FIELD -->|No| DENY
    FIELD -->|Yes| OK[Return data]
```

Common authorization attributes:

| Attribute | Role |
| --- | --- |
| `scope` | Operational permissions granted **to the token** |
| `sub` or actor | Subject identifier for applying policy |
| `roles` / `permissions` | Custom or profile claims, requiring trusted issuer and contract |
| `tenant_id` | Tenant context; does not replace real tenant checks |
| `aud` | Resource server permitted to accept the token |
| `auth_time`, `acr` | Authentication context from a trusted IdP/OP when business requires step-up |

Do not trust `X-Role: admin` headers, JSON `{"isAdmin":true}`, or self-asserted `tenant_id` from the client. If permissions change rapidly, balance token TTL with live policy lookups.

## 12. Sender-constrained tokens: when signature or `active` is still not enough

Most bearer access tokens allow whoever holds the token string to use it. If a token is stolen, **the signature remains valid** and **`active` may still be true**, so basic validation alone cannot prevent replay.

OAuth provides **sender-constrained access token** mechanisms:

- **DPoP (RFC 9449):** the client signs a per-request proof with a private key; the access token is bound to the public-key thumbprint, typically via `cnf.jkt`. The API must verify the proof, `htm`, `htu`, `iat`, `jti`, `nonce` if used, and `ath` binding to the access token per profile.
- **mTLS-bound access token (RFC 8705):** the token is bound to a client certificate; the resource server verifies that the mTLS connection's certificate matches the binding metadata in the token/AS status.

```text
JWT signature valid OR opaque active=true
    + valid audience/scope/time
    + token.sender_constrained?
         YES -> verify DPoP proof or mTLS certificate binding
         NO  -> apply bearer-token safeguards
    + object-level authorization
```

If a token requires DPoP or mTLS and lacks a valid proof/certificate, it must be rejected. **Merely inspecting `cnf` while skipping proof-of-possession verification is wrong.** Sender constraints make using a **copied token** harder, but do not replace scope, audience, data permissions, or user authentication checks.

## 13. Applying JWT and opaque tokens in web, mobile, and S2S apps

### 13.1. Web with Backend-for-Frontend (BFF)

The browser may hold only a **session cookie** while the BFF stores OAuth access/refresh tokens on the server. The BFF sends the access token to the target API, which verifies it via a JWT verifier or introspection per contract. Cookies use `HttpOnly`, `Secure`, and appropriate `SameSite`, alongside CSRF/XSS defenses. An API **should not** trust another application's cookie as an OAuth access token without an explicit session/credential trust contract.

### 13.2. SPA

An SPA can receive an access token and send it directly to APIs. Authorization Code + PKCE protects the code exchange, **but does not protect an issued token from XSS**. If the access token leaks, the JWT signature or opaque active status remains valid until expiry/revocation; hence reasonable token TTLs, XSS prevention, narrow scope/audience, and considering a BFF where suitable are necessary.

### 13.3. Mobile

Native apps are public clients, usually using Authorization Code + PKCE via the system browser. Refresh tokens, if issued, must be protected in Keychain/Keystore; the API must still independently verify the access token **for the right issuer and resource**, never trusting an app simply because it passed a login screen. Local fingerprint/PIN unlock does not turn a token's `iat` into proof of recent OP authentication.

### 13.4. Service-to-service

With OAuth `client_credentials`, the AS authenticates the workload/client using private-key JWT, mTLS, workload identity, or securely managed secrets. Access tokens issued for APIs may carry a `sub` representing the service per profile; the API checks scopes and service permissions. Do not assume every token has a user `sub` or carries MFA claims.

When service A calls B, **do not forward an `aud=A` token verbatim to B**. Use token exchange/delegation (if supported) or obtain a dedicated token for B per policy to avoid confused deputy issues. Internal tokens also require audience and permission checks rather than relying solely on network isolation.

## 14. Error handling and fail-closed behavior

| Situation | Cause category | Expected API behavior |
| --- | --- | --- |
| Missing access token | Missing credential | 401; include appropriate challenge if needed |
| JWT invalid signature/algorithm/issuer/audience | Untrusted credential or wrong target | 401; do not parse payload for permissions |
| JWT expired/not yet valid | Time condition failed | 401; client may obtain a new token via valid flow |
| Opaque introspection `active=false` | Token invalid/revoked/not allowed | 401; do not infer cause from HTTP 200 |
| Introspection timeout/503 or malformed JSON | AS/trust-lookup infrastructure failure | **Deny request**; return 503/5xx or policy-appropriate code, alert |
| Valid token but missing scope | Missing authorization | 403, optionally `insufficient_scope` |
| Sufficient scope but wrong owner/tenant | Missing object-level authorization | 403 or 404 to hide object existence |
| DPoP/mTLS-bound token with invalid proof | Credential failed key-possession proof | Reject per profile |
| JWKS contains uncached new key | Controlled key refresh needed | Bounded JWKS refresh; if still unverifiable, reject |

OAuth Bearer error example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Or a valid token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
```

Never write raw access tokens or refresh tokens into error responses, logs, traces, URLs, or crash reports. External messages should avoid revealing signing/cryptographic details; internal audit details must be appropriately protected.

### 14.1. Avoiding turning an AS outage into "temporary allow"

Anti-pattern:

```text
try:
    tokenInfo = introspect(token)
except NetworkTimeout:
    return allow()  # WRONG: fail open
```

Correct approach: **never permit access to protected data without proof of a valid credential**. Systems may use an **unexpired verified cache** per policy to reduce network dependency, but must never treat a request as valid when the cache is expired and the AS does not respond.

## 15. Practical scenarios

### Scenario A: Forged JWT payload with `scope=orders.admin`

An attacker crafts three Base64URL segments with `sub=user-42`, `scope=orders.admin`, and a future `exp`, but the signature is not created with the AS's private key. If the API only decodes the payload, the attacker gains admin privileges. **Correct outcome:** the verifier rejects immediately at signature verification.

### Scenario B: Properly signed ID token, wrong API audience

A client receives an ID token with `aud=orders-web-client` and sends it to the Orders API. Both tokens may share the same issuer and `sub`, but the Orders API only accepts access tokens with `aud=orders-api`. **Correct outcome:** reject on token type/audience; never accept an ID token as a bearer access token.

### Scenario C: Opaque token `active=true` from another API

Billing API and Orders API share an AS; the AS returns `active=true` for a Billing token. If the Orders API checks only `active`, it mistakenly accepts it. **Correct outcome:** the Orders API only accepts tokens with **resource binding for Orders**, via `aud` or a secure introspection contract.

### Scenario D: Revoked token still cached by RS

The AS returns `active=true` at 10:00. The token is revoked at 10:01, but the Orders API caches it until 10:05. **Conclusion:** the API may keep accepting the token during the cache TTL. **Solution:** tune TTL/invalidation to match revocation goals and API sensitivity; do not claim instant revocation unless the architecture supports it.

### Scenario E: Refresh token revoked, JWT access token unexpired

After logout, the AS revokes the refresh token. An old access JWT with `exp` three minutes later is still verified offline by the Orders API. **Conclusion:** without an additional state mechanism, the old token can remain valid. **Solution:** session versioning/denylist or appropriate TTL and rapid-revocation policy if needed.

### Scenario F: Arbitrary `kid` causing SSRF/DoS

An attacker crafts a JWT with a random `kid` or a `jku` pointing to a server they control. The API fetches that URL or refreshes JWKS without limits, causing SSRF/DoS or even trusting a wrong key. **Solution:** preconfigured issuer/JWKS, algorithm/key-type allowlist, key lookup within the trusted set, bounded refresh, and fail closed.

### Scenario G: Valid scope but wrong tenant

A properly signed JWT or active opaque token has `orders.read`. The client calls `GET /orders/9001` belonging to another tenant. **Correct outcome:** reject despite the valid token. Validation establishes the **credential**, while authorization checks the **specific resource**.

## 16. Negative test matrix

When implementing an API, at minimum run these scenarios:

| # | Test input | Expected |
| --- | --- | --- |
| 1 | JWT with readable payload but invalid signature | Reject |
| 2 | JWT with `alg=none` or algorithm outside allowlist | Reject |
| 3 | JWT using key from wrong issuer or `kid` not found after valid refresh | Reject |
| 4 | JWT with unknown `iss` even if `sub` looks familiar | Reject |
| 5 | JWT with `aud` of API B sent to API A | Reject |
| 6 | ID token `aud=client_id` sent as Bearer to API | Reject |
| 7 | Expired access JWT or before `nbf` | Reject per clock policy |
| 8 | JWT with mistyped `exp`, wrong scope schema, or duplicate claims | Reject per safe parser/profile |
| 9 | Opaque introspection returns HTTP 200 with `active=false` | Reject |
| 10 | Opaque introspection returns `active=true` without trusted resource binding | Do not auto-permit |
| 11 | Introspection timeout/AS HTTP 5xx error | Fail closed, return no data |
| 12 | Valid token lacking `orders.read` | Deny: insufficient scope |
| 13 | Valid token with sufficient scope but wrong tenant/owner | Deny |
| 14 | Revoked token with active cache entry | Verify delay does not exceed designed target |
| 15 | AS rotates keys while unexpired tokens signed with old key exist | Handled per key rotation plan |
| 16 | Spoofed JWKS endpoint or `jku` from untrusted token | Do not accept arbitrary keys |
| 17 | DPoP/mTLS-bound token sent without proof/certificate | Reject |
| 18 | Refresh token or session cookie sent as access token | Reject |
| 19 | Client sends `role=admin`/`tenant_id` outside verified token | Do not use for authorization |
| 20 | Valid JWT but membership removed and API requires real-time policy | Deny per current status |

Separate **unit tests** (parser/claims/authorization), **integration tests** with AS/JWKS/introspection, **failure injection** (timeout, stale cache, key rotation), and **security tests** for token theft/replay. A single "valid JWT returns 200" test does not prove the verifier is secure.

## 17. Token validation implementation checklist

Before production, the API designer must answer:

1. **Which token types does the API accept?** Which profile of JWT access tokens, which AS's opaque tokens? Are ID/refresh tokens blocked?
2. **Trust source?** Are trusted issuer/JWKS/introspection endpoints clearly configured and protected against key substitution?
3. **Signatures?** Are algorithm allowlists, key types, signatures, profile `typ`, and safe `kid`/JWKS rotation enforced?
4. **Claims?** Are `iss`, `aud`, `exp`, `nbf`, data types, mandatory profile claims, and max TTL checked when needed?
5. **Opaque?** Does the resource server authenticate to the introspection endpoint, verify `active`, scope, and **trusted resource binding**?
6. **Cache?** Do JWKS and introspection caches have bounds, refresh policies, revocation targets, and AS-unavailable handling?
7. **Permissions?** Are scope and permissions checked by user/service, owner, tenant, field, and business state?
8. **Replay?** Are suitable measures in place for token theft/replay; are DPoP/mTLS proofs verified if tokens are sender-constrained?
9. **Lifecycle?** Are JWT expiration, refresh token revocation, logout, account lock, permission changes, and key compromise verifiably handled?
10. **Observability?** Is sufficient audit metadata logged (issuer, client, audience, endpoint, check outcome, policy reason) without logging tokens/unneeded PII?
11. **Testing?** Have invalid signatures/algorithms/issuers/audiences/types, inactive opaque tokens, introspection timeouts, missing scopes, cross-tenant access, and stale caches been tested?

**Key takeaway:** verifying JWT signatures and checking opaque token status are two ways of solving **conditional credential trust**. A JWT signature is only meaningful when verified with a trusted key and algorithm, followed by issuer/audience/expiration/token-type checks. An opaque `active=true` is only meaningful when returned by a trusted AS and bound to the right resource server. **Neither replaces checking scope and permissions on real data**, and neither inherently prevents replay of a stolen bearer token without additional safeguards.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, `iss`, `aud`, `exp`, `nbf`, `jti`, and NumericDate.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures, protected headers, Compact Serialization.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JSON Web Keys and JWKS.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): distinguishing encryption from signing.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing algorithm/key confusion, token type, and issuer/audience validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access-token JWT profile and verification at the resource server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection request/response, and access control.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token revocation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, error handling, and bearer token protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding privileges to target resources.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof of key possession and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth tokens, refresh tokens, and real-world risks.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, client audience, and authentication context.
