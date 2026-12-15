# Opaque tokens

When an API receives the string `Authorization: Bearer 7Z_tP0...`, how does it know whether the string is valid, who it belongs to, and what it is allowed to do? If this value does not contain claims that can be read and verified directly, the API needs an **external source of truth** to interpret the token. That is the common situation when a system uses **opaque tokens**.

An **opaque token** is a token whose internal structure and meaning the recipient cannot or should not interpret directly from the token string itself. In common OAuth 2.0 deployments, an opaque access token is an **unpredictable reference string**: the Authorization Server (AS) manages the token's state, while the Resource Server (RS, API server) verifies it via **token introspection** or lookup in a trusted store.

This lesson belongs to the **Token types** chapter of the SECURITY_TOKEN_SECURITY_FUNDAMENTALS module. Its goal is to explain how tokens are issued, used, validated, revoked, and protected against theft or replay; while clearly distinguishing opaque tokens from JWTs, access tokens, and refresh tokens in OAuth 2.0/OpenID Connect (OIDC).

After this lesson, you will be able to explain how opaque tokens work, read introspection results, understand audience/scope validation requirements, choose sensible caching/revocation strategies, and avoid treating opaque tokens as inherently theft-proof.

## 1. What does "opaque" mean and what does it not mean?

The word **opaque** means "non-transparent" to the consumer: the token string has no format contract for the client or API to extract claims on its own. Illustrative example:

~~~text
9r8gkV4mEJYhf4m2T5hyQOxpUV7YFQ6G3v0nTrqWc2M
~~~

This is merely a dummy value for illustration, not a real credential. A common implementation generates a high-entropy random string using a **cryptographically secure pseudorandom number generator (CSPRNG)** and stores a corresponding state record on the Authorization Server side. Fields such as subject, client, scope, audience, and expiration are stored or computed at the issuer, not necessarily embedded inside the string held by the client.

Distinctions to keep clear:

- **Opaque is a property of how the recipient views the token**, not an assertion of a specific binary format. A self-contained yet encrypted token can also be opaque to a party lacking decryption rights; opaque tokens are **not required** to be implemented via database lookups.
- **JWT is a format** consisting of parts encoded in a defined structure; standard signed JWTs allow verifiers to check claims locally. Signed JWTs are **not encrypted by default**, so payloads are typically readable even though they cannot be modified while keeping a valid signature.
- **Access token is a usage purpose** for calling a Resource Server. It can be a JWT or an opaque token.
- **Refresh token is a usage purpose** for requesting new access tokens at the Authorization Server. Refresh tokens are typically handled by clients as opaque strings and **are not sent to business APIs**.
- **Bearer token is a credential usage mechanism**: whoever holds a valid token can use it within its granted scope. An opaque access token can very well be a bearer token; being opaque **does not inherently prevent replay**.

Thus, you cannot conclude "opaque = safer than JWT in all cases" or "opaque = must always hit the database on every request." Verification mechanics and protection levels depend on the deployment architecture.

## 2. Issuance and verification model for opaque access tokens

Suppose an ordering application has an Authorization Server, a client, and an Orders API. Following an appropriate OAuth 2.0 flow, the Authorization Server issues an opaque access token to the client. It stores or manages the data required to verify the token later.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API (Resource Server)
    C->>AS: OAuth 2.0 flow, receive authorization
    AS->>AS: Generate random token and state
    AS-->>C: access_token = opaque string
    C->>RS: GET /orders + Bearer access_token
    RS->>AS: Introspect token (RS authenticated)
    AS-->>RS: active, scope, sub, aud, exp...
    RS->>RS: Enforce access policy
    RS-->>C: API response or rejection
~~~

Points to remember in the diagram:

1. **The Authorization Server** knows the mapping between the opaque token value and its metadata/state. It may store references, manage tokens centrally, or use an equivalent implementation.
2. **The Client** only holds and sends the string per protocol; it must not interpret, alter the token, or treat all tokens as interchangeable.
3. **The Resource Server** cannot verify validity simply by parsing characters of the opaque token. It uses introspection or a trusted data store designed for verification.
4. **The Resource Server still makes authorization decisions** based on token verification results and resource data, such as which orders belong to the caller.

Opaque tokens often help centralize state control at the Authorization Server, at the cost of lookup overhead and dependence on the availability of the verification system.

## 3. Token introspection in OAuth 2.0

**OAuth 2.0 Token Introspection (RFC 7662)** defines how an authorized party, typically a Resource Server, queries the Authorization Server for a token's state and metadata. This endpoint must be protected; normally the Resource Server **authenticates with the Authorization Server** using a mutually agreed mechanism.

Example request to the issuer's introspection endpoint (address and credentials are illustrative only):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-resource-server-credentials>

token=<opaque-access-token>&token_type_hint=access_token
~~~

Where:

- `token` is the credential to inspect. Actual values must be sent over **HTTPS**, avoiding URL query strings, logs, and unprotected monitoring systems.
- `token_type_hint` is a **hint** helping the Authorization Server locate the right token type; it is **not** proof that the token belongs to that type and does not replace context verification.
- `Authorization: Basic ...` illustrates just one way an introspection client can authenticate. Production configs may use other methods per issuer requirements; never embed secrets in source code or public config docs.
- **The introspection endpoint is for authorized components**; never expose token metadata publicly to unauthenticated clients.

A successful response for an active token might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "web-orders",
  "token_type": "Bearer",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.org",
  "iat": 1899999000,
  "exp": 1900000800
}
~~~

This is an example of **metadata**, not a mandatory contract requiring every Authorization Server to return all fields. `active` is the core field; the remaining values depend on the issuer's capabilities and policies. `exp` and `iat` are Unix timestamps (seconds). `scope` is typically a space-delimited string of scopes. `aud` is the token's intended recipient; the API should have an explicit contract on whether the issuer returns this claim or binds audience via another trusted mechanism.

If the token is expired, revoked, unrecognized, or the caller is not permitted to inspect that token's info, the Authorization Server may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
~~~

**HTTP `200 OK` from introspection does not mean the token is valid.** It only indicates the introspection request was processed successfully; the Resource Server must read `active`. For inactive tokens, do not rely on unguaranteed metadata to authorize or leak sensitive info.

Conversely, if the introspection endpoint suffers a network error, returns 5xx, or the Resource Server fails to authenticate, that is a **verification process failure**, not a Permit signal. For data-protecting endpoints, the policy should generally **fail closed**: reject the request or return a temporary error, never treating a token as valid simply because lookup failed.

### What must the Resource Server check after introspection?

An `active=true` response is **not enough** to permit all operations:

1. **Trust the right introspection source:** endpoint preconfigured per trusted issuer, secure connection, service authentication, and appropriate access controls.
2. **Token is active:** `active` is boolean `true`; verify timestamps, token type, and additional state per issuer contract.
3. **Token is intended for this API:** matching `aud` or equivalent Resource Server binding enforced by the Authorization Server. Avoid treating "active" as reason to accept tokens issued for another API.
4. **Sufficient scope for the operation:** e.g., `GET /orders` requires `orders:read`. Scope does not automatically allow reading other users' orders.
5. **Subject and business conditions:** user or client still holds rights on the object, tenant, state, and current relationships.

If the introspection response lacks info needed to establish audience or principal per policy, the Resource Server must apply the **designed verification contract** or reject; never guess or synthesize permissions.

## 4. Introspection is not the same as JWT signature validation

Both models can fulfill token authentication requirements, yet their trust boundaries and data sources differ:

| Aspect | Reference opaque access token | Self-contained, signed JWT access token |
|---|---|---|
| Token string | Does not expose claims structure to recipients | Has JWT structure; payload is usually readable |
| Typical verification | Introspection/trusted state store | Verify signature and claims at Resource Server |
| Source of token permissions/state | Authorization Server or state store | Claims at issuance; requires extra lookup for updated state |
| Revocation before expiration | Can be reflected immediately via `active=false` at source | Typically needs denylist, additional state, or waiting for expiry |
| Availability if issuer briefly unresponsive | May depend on introspection/cache | Can continue verifying with cached keys if config/policy allows |
| Per-request cost | May require network request, cache, or lookup | Typically local signature verification cost |
| Risk if token is stolen | Bearer token still replayable while active | Bearer token also replayable while valid |
| Freshness of current permissions | Introspection source can return updated data | Claims can be stale; may need separate current-permission lookup |

Key point: **JWT and opaque tokens are not two absolute security levels.** If JWTs are additionally introspected or opaque tokens are cached for a long time, the difference in rapid revocation changes. If introspection is compromised, `active=true` is no longer trustworthy evidence either. Both the **issuance source and the verification source** must be controlled.

## 5. Access tokens, refresh tokens, and OIDC in opaque-token systems

These names describe different dimensions of tokens:

| Concept | Nature | Who uses it? | Notes |
|---|---|---|---|
| **Opaque access token** | Access token whose claims are not read directly by recipients | Client sends to Resource Server; RS verifies via trusted mechanism | Can use Bearer; must check `aud`, `scope`, status, and resource permissions |
| **JWT access token** | Access token in JWT format | Client sends to Resource Server; RS verifies signature/claims | Signature does not automatically revoke a token before `exp` |
| **Refresh token** | Credential to request a new access token | Client sends to Authorization Server's token endpoint | Not for calling business APIs; needs special protection, rotation/revocation per client type |
| **OIDC ID token** | Proof of identity authentication result for client/Relying Party | Client validates per OIDC | Never use ID tokens in place of access tokens for Resource Servers |

For instance, a client signs in via **Authorization Code Flow with PKCE** and receives:

~~~json
{
  "access_token": "gQ89fV1nXxw7b8...opaque-value...",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "pT2cR3...another-opaque-value...",
  "scope": "orders:read"
}
~~~

This is a simplified example; receiving a refresh token depends on **client type, flow, and token issuance policy**. With OIDC, the response may also include an ID token per flow requirements. `expires_in` is the number of seconds the access token is valid at issuance. **A refresh token is not a long-lived access token** and is not sent in `Authorization` when calling Orders API.

An application using opaque access tokens can still use JWTs for **ID tokens** and another mechanism for **refresh tokens**. Never infer format and usage rights solely from field names or seeing a random string.

## 6. Token revocation, logout, and delay when caching

One reason many systems choose opaque access tokens is **centralized state control**. When the Authorization Server invalidates a token record, subsequent introspection calls can return `active=false`, even if the token has not reached its original expiration.

**OAuth 2.0 Token Revocation (RFC 7009)** describes an endpoint for clients to request token revocation per Authorization Server authentication/policy. Example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-client-credentials>

token=<token-to-revoke>&token_type_hint=refresh_token
~~~

`token_type_hint` is a hint of token type, not proof the token is that type. The Authorization Server may support revoking refresh tokens and access tokens by design; cascading effects to related tokens depend on policy and token type. A successful revocation request does not mean **every Resource Server cache has been cleared**.

Suppose:

1. 10:10:00 — Resource Server introspects a token and caches `active=true` for 60 seconds.
2. 10:10:15 — Administrator revokes the token at the Authorization Server.
3. 10:10:30 — Resource Server may still accept the cached response before TTL expires, **if the architecture lacks push invalidation**.
4. After cache expiration or invalidation, Resource Server re-introspects and receives `active=false`.

These timestamps are illustrative only, not standard latencies. How long a revoked token remains accepted depends on **when the cache was populated, TTL, invalidation strategy, and system state**.

### What must a caching policy answer?

- **What is the maximum TTL?** Bound by sensitivity, tolerance for stale permissions, and remaining time until `exp` if provided by the issuer. Cache TTL should never exceed token validity.
- **What happens when immediate revocation is required?** Skip caching Permit responses, use push revocation/cache invalidation, check status every time, or use additional security boundaries.
- **What makes up the cache key?** At minimum distinguish the exact token and **verification context** such as Resource Server/audience if responses depend on caller. Use a secure hashed identifier to avoid storing raw tokens in caches/logs.
- **How are inactive results cached?** If negative caching is used, account for newly issued tokens or state changes and bound TTL; avoid leaking token data.
- **What if introspection errors?** Do not turn a connection error into `active=true`. Only use still-valid cache per defined security policy; after emergency revocation, do not use stale caches to bypass a block.

**Client logout** typically clears client session state and revokes refresh tokens/sessions per policy. With opaque access tokens, if revocation is supported and the RS checks sufficiently fresh state, the token can be blocked early. Still, **logout does not automatically take effect instantaneously across all APIs** when caches or multiple issuers exist.

## 7. Do opaque tokens prevent guessing, theft, or replay?

Opaque only describes how a token is represented and checked. Security depends on **unpredictability, confidentiality during transport/storage, and lifecycle controls**.

### 7.1. Tokens cannot be guessed randomly

For reference-style opaque tokens, the Authorization Server should use a **CSPRNG** with enough entropy that attackers cannot practically predict or brute-force them. For instance, 256 bits of entropy from a secure generator is a common strong choice, though length/format must fit design requirements. **A long string does not guarantee high entropy** if generated from timestamps, counters, user info, or insecure randomness.

Tokens must be handled as secrets; in storage, a **one-way derived hash/identifier** can be stored for lookup instead of plaintext if architecture allows. This reduces the impact of database exposure, though it does not replace access controls, backup protection, and anomaly monitoring. Avoid logging full tokens; if correlation is needed, use a safe ID or digest designed not to expose credentials.

### 7.2. Stolen bearer tokens can still be replayed

Anyone who obtains an active opaque bearer access token can send it to the matching API and be accepted within its granted scope until expiration/revocation. Introspection **does not prevent** two concurrent requests from using the same token.

Key mitigations include:

- Mandate **TLS/HTTPS** when issuing, sending, introspecting, and revoking tokens; never put bearer tokens in URL query strings.
- Use **minimal scope and audience**, sufficiently short access token lifetimes for the risk level, and resource-level authorization at the Resource Server.
- Protect token storage. For web apps, consider **Backend for Frontend (BFF)** or appropriate `HttpOnly; Secure; SameSite` cookies with CSRF defenses; do not default to long-lived tokens in `localStorage` when XSS risk is high.
- Protect refresh tokens more strictly since they can mint additional access tokens. Apply rotation, reuse detection, and/or sender-constraining per client type and applicable security policies.
- When reducing usability of leaked tokens on other devices is needed, consider **sender-constrained tokens** such as DPoP or mTLS when supported by both Authorization Server and Resource Server; the RS must verify proof of possession per protocol.

**Do not assume opaque tokens are inherently single-use**, carry anti-replay nonces, or bind to devices. Those properties must be designed explicitly.

### 7.3. Protecting the introspection endpoint itself

Introspection is a service capable of revealing identities, scopes, and token statuses. Therefore:

- Permit only authorized Resource Servers/clients to call it; authenticate and authorize callers on the endpoint.
- Use TLS, protect Resource Server credentials, and restrict introspection rights to the tokens/audiences the caller is responsible for verifying.
- Apply rate limiting, monitor query volume, reject anomalous access, and avoid returning sensitive metadata to unauthorized callers.
- Avoid logging raw `token` parameters, request bodies containing tokens, responses containing personal data, or secrets.
- Have an incident response plan if the Authorization Server, introspection endpoint, or Resource Server credentials are compromised.

Because every decision depends on introspection results, **a compromised introspection source** can falsely report `active=true`. This is a root of trust requiring protection on par with signing keys in JWT systems.

## 8. Designing opaque token verification at the Resource Server

Suppose Orders API has endpoint `GET /orders/{orderId}`. Policy:

1. Token must be active and intended for **`orders-api`**.
2. Token must carry scope **`orders:read`**.
3. Subject must be a valid member of the tenant owning the order, or hold explicit delegated permission.
4. If token is invalid, reject before accessing data; if permissions are insufficient, reject the resource operation.

Pseudocode:

~~~text
getOrder(request):
    token = requireBearerAccessToken(request)
    if token missing:
        return 401 Unauthorized

    metadata = introspectWithTrustedAuthorizationServer(token)
    if introspection unavailable / unauthenticated / malformed:
        return temporary_error_or_deny  # Do not fail-open

    if metadata.active != true:
        return 401 Unauthorized

    if not audienceAllowed(metadata, "orders-api"):
        return 401 Unauthorized

    if not isAccessTokenOfExpectedType(metadata):
        return 401 Unauthorized

    if metadata.exp exists and metadata.exp <= now:
        return 401 Unauthorized

    if not hasScope(metadata.scope, "orders:read"):
        return 403 Forbidden

    order = loadOrderUnderTenantBoundary(request.orderId)
    if order absent:
        return 404 Not Found

    if not canReadOrder(metadata.sub, metadata.client_id, order):
        return 403 Forbidden

    return 200 OK + allowedOrderFields(order)
~~~

This code **illustrates the decision sequence**, not a security library or HTTP rule for all APIs. `audienceAllowed` must be built from the trust contract with the Authorization Server; if the issuer does not return `aud`, an equivalent verified binding is required instead of allowing by default. With client credentials, `sub` may represent a client/service; policies must distinguish human subjects from machine workloads.

**HTTP note:** missing or invalid access tokens usually result in **401 Unauthorized**, with `WWW-Authenticate: Bearer` per RFC 6750 when appropriate; valid tokens lacking scope or business permissions usually result in **403 Forbidden**. APIs may use **404 Not Found** to conceal resource existence under a consistent policy. When introspection fails, return 5xx/503 or deny per policy; never grant access merely because token verification failed.

### Separating identity and authorization in introspection results

Suppose a response has `active=true`, `sub=user-123`, `scope=orders:read`. That confirms an access token is active per the issuer, yet **does not establish that `user-123` may read `user-456`'s order**. The Resource Server must still check owner, tenant, role, relationship, and current business status from trusted sources. In particular, if membership was revoked while the token remains active, `active` alone does not override current permission policy.

## 9. When should you consider opaque tokens?

Reference-style opaque access tokens are typically suitable when:

- **Early-effective revocation** is needed and fresh status can be checked at the resource protection point; immediacy still depends on caching/invalidation.
- **Centralized control** over token grants is desired or you want to minimize data placed into the token string handed to clients.
- A highly available, protected, scalable introspection infrastructure exists that can handle API traffic.
- You want to avoid coupling Resource Servers to internal token formats; the issuer can change how tokens are stored/interpreted while preserving the introspection contract.

Self-contained JWT access tokens may fit better when Resource Servers must verify independently across regions, introspection overhead is high, and immediate revocation is not a priority. This is not a permanent either-or choice: a system can use opaque tokens for sensitive flows and JWTs for others, provided APIs validate the proper audience, token type, and policies.

### Trade-offs to measure

| Factor | Questions to answer before deployment |
|---|---|
| **Latency** | How long does one introspection take? How do network calls, timeouts, and retries behave? |
| **Load** | If 10,000 requests/second all introspect, can the Authorization Server handle it? Can it be safely cached? |
| **Availability** | If introspection goes down, will the API reject, degrade functionality, or use valid cached entries per policy? |
| **Revocation** | From revocation until all APIs reject the token, what is the maximum lag? Who can trigger invalidation? |
| **Privacy** | What personal data is in introspection metadata? Is it scoped per Resource Server and kept out of logs? |
| **Authorization** | Can resource permission policies change faster than token status? Who is the source of truth? |
| **Trust boundary** | Which issuer's introspection is the API allowed to call, and how are audience/token types checked? |

**The "centralized revocation" benefit only materializes if APIs actually consume sufficiently fresh state.** An opaque token cached as `active=true` for too long can still be accepted after server revocation; conversely, a JWT with a fast-updating denylist can still be blocked before expiration.

## 10. Common mistakes and how to test them

### Common design mistakes

1. **Decoding or inferring metadata from an opaque token directly.** Opaque strings advertise no structure; the Resource Server must use the verification mechanism contracted with the issuer.
2. **Trusting HTTP 200 from introspection while ignoring `active`.** `{"active":false}` routinely comes with HTTP 200.
3. **Treating `active=true` as permission for every API.** Must bind audience, access token type, scope, and resource permissions.
4. **Using a refresh token to call APIs.** Refresh tokens belong to token exchange flows at the Authorization Server, not as Resource Server credentials.
5. **Putting tokens in query strings or logs.** Tokens leaked via history, proxies, tracing, or logging systems can be replayed.
6. **Caching Permit results without accounting for audience/tenant.** Decisions can be misapplied across two APIs or resources.
7. **Failing open when introspection errors.** Inability to verify a token gives no proof to permit access.
8. **Assuming revocation is instant everywhere.** Caches, replication, and distributed systems introduce lag.
9. **Using predictable strings.** Sequential IDs, timestamps, or weak randomness increase brute-force risk.
10. **Leaving the introspection endpoint unprotected.** Unauthorized callers can abuse it to probe or harvest token info.

### Behavioral test matrix

| Scenario | Expected outcome |
|---|---|
| Valid token, right audience, sufficient scope, subject authorized on order | Return permitted resource |
| Missing token or nonexistent token | Reject with appropriate authentication response |
| Introspection returns HTTP 200 with `active=false` | Deny access |
| Introspection returns `active=true` but audience is another API | Reject prior to business policy |
| Valid token missing `orders:read` | Reject for insufficient permissions |
| Token has scope but user is not owner and lacks membership | Deny resource access |
| Revoked token while cache still holds `active=true` | Measure actual delay against revocation SLA |
| Introspection endpoint times out or returns malformed response | Do not fail open; monitor error |
| Unauthenticated caller attempts to call introspection | Do not leak token metadata |
| A refresh token sent to an Orders API endpoint | Rejected for wrong token type/context |

In Java or any framework, use a **maintained** OAuth 2.0 Resource Server library with supported introspection capabilities. Tests should verify **actual API outcomes and absence of side effects** on denial, rather than merely checking a token string comparison helper.

## 11. Self-assessment questions

**1. Are opaque tokens the only access token type in OAuth 2.0?** No. OAuth 2.0 does not mandate that all access tokens use JWT or reference opaque format. Format and verification depend on the contract between Authorization Server and Resource Server.

**2. Why can't you inspect an opaque token string to learn the user and scope?** Because there is no contract guaranteeing the string holds claims interpretable by the Resource Server. A trusted verification source is required.

**3. Why isn't HTTP 200 from introspection enough to accept a token?** Because HTTP 200 can return `active=false`. Even when `active=true`, the API must still verify audience, scope, and resource policies.

**4. Do opaque tokens automatically prevent replay when stolen?** No. If it is a bearer token, anyone holding a valid token can use it within its granted scope. Preventing replay requires additional controls like sender-constraining and appropriate detection/revocation.

**5. Does revoking an opaque token immediately block every API?** Only if APIs actually check updated status or receive invalidation fast enough; caches and networks can introduce delay.

**6. Why must order-level permissions still be checked after introspection?** Token status and scope do not prove permissions on specific objects, tenants, or current API data.

**Key takeaway:** **Opaque tokens decouple the credential from the metadata a Resource Server needs to decide trust and allow access.** The Authorization Server typically manages state and provides introspection; the Resource Server must verify `active`, right issuer/audience/token type, scope, and business permissions. Centralized revocation is a major benefit, yet it is only reliable when the introspection path is protected, state is sufficiently fresh, and every API rejects tokens that cannot be verified.
