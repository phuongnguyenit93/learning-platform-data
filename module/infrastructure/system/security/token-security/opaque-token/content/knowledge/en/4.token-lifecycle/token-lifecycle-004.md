# Token Introspection

## Lesson Objectives

After this lesson, you will be able to:

- Explain what **token introspection** is, its purpose, and its place in the **opaque access token** lifecycle in OAuth 2.0.
- Describe the flow between **Client**, **Resource Server (RS)**, and **Authorization Server (AS)**; distinguish the party *presenting the token* from the party *querying token state*.
- Construct and read introspection requests/responses per **RFC 7662**, including **active**, **scope**, **aud**, **exp**, **sub**, **client_id**, and other optional fields.
- Decide API access permissions based on **token state**, **scope**, **audience**, and business authorization, even when some metadata is not returned by the AS.
- Design bounded introspection caching, handle revocation/expiration, protect the endpoint, and respond when the AS fails.
- Distinguish **introspection** from **token issuance**, **token refresh**, **token revocation**, and how JWTs are verified locally.

## 1. What is token introspection?

**Token introspection** is a mechanism that allows an authorized party, typically a **Resource Server**, to ask the **Authorization Server** about the state and attributes of a token. The protocol standard is described in **[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)**.

In this lesson, "introspect token" refers to the action of **checking token state** via the **introspection endpoint**; it is **not** a command to decode a token or revoke a token.

Placed in a system using opaque access tokens:

- **Client** receives an opaque access token from the AS after a valid OAuth flow, then sends it to the API over a protected channel.
- **Resource Server (RS)** needs to know whether the token is currently accepted, which API it was issued for, and what permissions it has.
- **Authorization Server (AS)** is the authoritative source managing token information and provides introspection if this feature is implemented.
- **Resource Owner** (if the flow involves a user) can grant access to the Client; authenticating/authorizing the user is not the responsibility of the introspection request.

Example of a hypothetical opaque token:

~~~text
opq_L8xN4sW3qR7yT5aK2dP9
~~~

One cannot look at this string and conclude the user's identity, expiration date, or granted permissions. The RS needs a result from a trusted source. In another architecture, the RS might also use a controlled internal state store, but **RFC 7662** is the common protocol for querying the AS over HTTP.

**Key takeaway:** The AS can answer **whether the token is currently active in the lookup context**; the **RS itself decides whether the request may access the specific resource**.

## 2. Where does introspection sit in the token lifecycle?

A typical lifecycle includes: issuance → usage → verification → expiration or revocation → rejection of further usage.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Hoàn tất luồng xin token phù hợp
    AS-->>C: Opaque access token + expires_in
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (token; RS được xác thực)
    AS-->>RS: active: true + metadata được phép
    RS->>RS: Kiểm tra audience, scope và quyền đơn hàng
    RS-->>C: 200 OK nếu được phép
    Note over AS: Token hết hạn hoặc bị thu hồi
    C->>RS: Gọi lại API với cùng token
    RS->>AS: POST /introspect (hoặc hết hạn cache rồi hỏi lại)
    AS-->>RS: active: false
    RS-->>C: 401 Unauthorized
~~~

Introspection can occur **before every request**, after cache expiration, or at an explicitly designed checkpoint. The frequency of querying the AS directly impacts **latency**, **system load**, and **how quickly the RS learns that a token has been revoked**.

### Distinguishing lifecycle operations

| Operation | Common location | Purpose |
|---|---|---|
| **Token issuance** | Client ↔ AS | Issues an access token through an allowed grant. |
| **Token usage** | Client → RS | Sends the access token when calling an API. |
| **Token introspection** | RS → AS | Queries token state and attributes so the RS can evaluate the request. |
| **Token refresh** | Client ↔ AS | Requests a new access token using a refresh token if available and permitted. |
| **Token revocation** | Client/authorized party → AS | Requests invalidating a token early per policy; see RFC 7009. |
| **Token expiration** | AS, RS | Token becomes invalid after its lifetime; RS no longer accepts it. |

**Introspection is purely a query**; it does not create a new access token, does not extend token lifetime, and does not revoke tokens.

## 3. Prerequisites for secure introspection

Before the RS can use introspection results to protect an API, the system must clearly define:

1. **Trusted AS:** The RS is configured with a **fixed introspection endpoint** belonging to a trusted AS. Never obtain the introspection URL directly from the token, headers, or parameters supplied by the Client.
2. **Protected connection:** Send requests to the AS over **HTTPS/TLS**, authenticating the server and protecting credentials in transit.
3. **RS authentication:** The introspection endpoint per RFC 7662 needs access protection, typically authenticating the RS with configured client authentication or an equivalent authentication/authorization mechanism.
4. **Information authorization:** The AS only discloses token information appropriate for the querying party. Not every RS should receive every claim.
5. **Metadata contract:** The RS knows which fields are needed for security policy (e.g., scope, audience), what the AS will return, and how to handle missing fields.
6. **Failure handling mechanism:** When the token cannot be verified due to an AS/network error, the RS **must not default to allowing access**.

A **public client** in a browser/user device generally has no right to introspect anyone's tokens and cannot keep a client secret secure like an RS/backend. Never put RS introspection credentials in frontend code.

## 4. Sending introspection requests per RFC 7662

RFC 7662 specifies that the introspection endpoint **must support HTTP POST** with `application/x-www-form-urlencoded` encoded data. An illustrative request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_L8xN4sW3qR7yT5aK2dP9&token_type_hint=access_token
~~~

Here, the important parts are:

| Component | Meaning |
|---|---|
| **token** | **Required** parameter; the token value the RS wants to check. |
| **token_type_hint** | **Optional** parameter; a hint such as `access_token` or `refresh_token` to help the AS look it up more efficiently. |
| **Authorization** | Example authentication method for the introspection caller; the actual method is agreed between the AS and RS. |
| **Content-Type** | Body data is sent as form URL encoded. |
| **HTTPS** | Protects the token and credentials during the exchange. |

**token_type_hint is not proof that a token is valid.** The AS may ignore the hint and must still verify the token itself. If the hint does not match the token type, one must not conclude the token is valid or invalid from that hint alone.

The token value in a real request must be **properly form URL-encoded**; the illustration uses a token with simple characters for readability. Basic authentication uses Base64 encoding for credentials, **not secret encryption**: TLS and server-side secret management protect that information.

Do not pass the token in a query string such as:

~~~text
GET /oauth2/introspect?token=opq_L8xN4sW3qR7yT5aK2dP9
~~~

URLs can appear in logs, history, and monitoring infrastructure. Clients and RSs should also avoid putting API Bearer access tokens in URLs; the common approach is the **Authorization: Bearer** header.

## 5. How to read introspection responses

### 5.1. Active token

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read profile:read",
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "iat": 1893452400,
  "token_type": "Bearer"
}
~~~

This is a mock example of **the set of fields that may be returned**, not meaning every AS must return all of them. Under RFC 7662:

- **active** is a **required** field of type **Boolean** (`true` or `false`).
- Remaining fields are **optional** and may be restricted depending on the introspecting party, token type, or AS configuration.
- **exp**, **iat**, and **nbf**, if present, typically use **NumericDate** — seconds since the Unix epoch, not milliseconds.
- **scope** is typically **a space-separated string of scopes**, not necessarily a JSON array.
- **aud** may be represented per the AS contract as a single value or a list of audiences; the RS must parse the exact data type returned by the AS.
- **sub** is the subject identifier; in client credentials, one should not assume it represents a logged-in user.

### 5.2. Inactive token

For an expired, revoked, non-existent token, or a token the RS is not allowed to know about, the AS typically returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

An `active: false` response **does not indicate a specific reason**. This is intentional behavior: RFC 7662 allows the AS not to disclose further details about inactive tokens or tokens the caller is not permitted to inspect.

Distinguish between:

- **HTTP 200 + active: true:** introspection succeeded, and the token is considered active by the AS. The RS must still verify permissions.
- **HTTP 200 + active: false:** introspection succeeded, but the token **is not accepted**.
- **HTTP 401/403 from the introspection endpoint:** may mean the **RS is unauthenticated/unauthorized to call introspection**; do not interpret this as a revoked token.
- **HTTP 429, 5xx, timeout, TLS error, malformed body:** the RS does not have a trusted verification result yet; do not turn this into `active: true`.

### 5.3. Meaning of key fields

| Field | Example | Usage at RS | Mistake to avoid |
|---|---|---|---|
| **active** | `true` | First condition to continue verification. | Only checking HTTP 200 and allowing the request. |
| **scope** | `orders:read` | Verify minimum permission of the endpoint. | Treating a valid token as having all permissions. |
| **aud** | `["orders-api"]` | Ensure the token is meant for this API. | Accepting a token intended for `billing-api`. |
| **exp** | `1893456000` | Bound usage duration and cache duration if provided by AS. | Caching results past expiration time. |
| **nbf** | `1893452400` | Reject before valid-from time, if present. | Ignoring validity start time when policy requires it. |
| **iss** | `https://auth.example.test` | Match against trusted AS/issuer when provided/configured. | Trusting a self-declared issuer without configuration. |
| **sub** | `user-42` | Link subject to data policies. | Letting `sub` alone grant permission to view data. |
| **client_id** | `shopping-web` | Identify the authorized application per policy. | Treating `client_id` as resource access permission. |
| **token_type** | `Bearer` | Verify how the token is used when enforced. | Confusing access tokens with ID tokens or refresh tokens. |
| **jti** | `tok-724` | Token correlation or identification if the system contract uses it. | Assuming every opaque token has a `jti`. |

If the RS needs a field to enforce policy, but the AS **does not return that field**, the RS must rely on **pre-designed trust bindings** or **reject the request**. Do not default absent scope/audience to "unrestricted access". For example, an AS might restrict tokens to a specific authenticated RS right at introspection; in this case, a clear contract is needed so the RS knows where the audience constraint is enforced.

## 6. How does the Resource Server decide access permissions?

Introspection verifies **token validity**. The authorization decision requires multiple independent steps:

1. Extract the access token from a supported location, usually `Authorization: Bearer <token>`.
2. Verify the token with a trusted AS or read a valid cached result.
3. Accept only when **active is strictly Boolean true**.
4. Check lifetime/issuer constraints per policy and AS contract.
5. Verify the token's **audience** matches the current RS.
6. Verify the required **scope**, e.g., `orders:read`.
7. Check **business authorization**: whether the subject has permission on the specific object.
8. Only then process the API operation.

~~~mermaid
flowchart TD
    A["Nhận Bearer token"] --> B{"Có token?"}
    B -->|"Không"| C["401 Unauthorized"]
    B -->|"Có"| D["Tra cứu cache hợp lệ<br/>hoặc introspect tại AS"]
    D --> E{"Có phản hồi tin cậy?"}
    E -->|"Không / lỗi"| F["503 Service Unavailable<br/>hoặc xử lý lỗi phụ thuộc"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401: invalid_token"]
    G -->|"Có"| I{"audience và thời hạn hợp lệ?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Có scope yêu cầu?"}
    J -->|"Không"| K["403: insufficient_scope"]
    J -->|"Có"| L{"Được phép truy cập dữ liệu cụ thể?"}
    L -->|"Không"| M["403 hoặc 404 theo chính sách API"]
    L -->|"Có"| N["Tiếp tục xử lý request"]
~~~

Example: AS returns `active: true`, `scope: orders:read`, `aud: ["orders-api"]`, `sub: "user-42"`. The token passed the RS checks. Yet if the request reads an order belonging to `user-99`, **orders-api must still check ownership or data-sharing policy**, and reject if disallowed.

### How do 401, 403, and 503 differ?

When handling Bearer access tokens per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

- **401 Unauthorized** is generally appropriate when the request lacks a token or has an invalid token; `WWW-Authenticate: Bearer` with error `invalid_token` may be attached if appropriate.
- **403 Forbidden** is generally appropriate when the token is valid but lacks scope or is not allowed to perform the action; `insufficient_scope` may be used in the Bearer challenge.
- **503 Service Unavailable** may be appropriate when the RS cannot reach or get a valid response from the AS—meaning **unable to verify**, rather than concluding the token is definitely bad.

Do not expose tokens, secrets, sensitive introspection results, or internal system details in error responses.

## 7. Example of implementing introspection at the RS

The following pseudocode shows how an RS uses the introspection endpoint for `orders-api`:

~~~text
authorize(request, requiredScope="orders:read", expectedAudience="orders-api"):
    bearerToken = extractBearerHeader(request)
    if bearerToken is missing:
        return 401 Unauthorized

    try:
        result = introspectionCache.getValidEntry(bearerToken, trustedContext)
        if result is absent:
            result = callTrustedIntrospectionEndpoint(
                token=bearerToken,
                rsCredentials=serverSideCredentials,
                timeout=shortFiniteTimeout
            )
            validateResponseSchema(result)
            introspectionCache.storeWithSafeTTL(bearerToken, trustedContext, result)
    catch malformed_response or tls_failure or timeout or dependency_failure:
        return 503 Service Unavailable

    if result.active is not exactly true:
        return 401 Unauthorized

    if result.exp is present and currentTime >= result.exp:
        return 401 Unauthorized

    if result.nbf is present and currentTime < result.nbf:
        return 401 Unauthorized

    if not hasTrustedAudience(result, expectedAudience):
        return 401 Unauthorized

    if not containsScope(result.scope, requiredScope):
        return 403 Forbidden

    principal = resolvePrincipalFromTrustedMetadata(result)
    if not isAllowedOnOrder(principal, request.orderId):
        return 403 Forbidden

    return allowRequest()
~~~

This is **pseudocode**, and does not yet include full clock skew handling, retries, buffering, tracing, and error handlers of a real framework. The main takeaway: **the introspection result is input data to RS policy**, not a replacement for that policy.

If using a security framework that supports OAuth opaque tokens, integrate it at the RS authentication layer to enforce controls consistently across all endpoints. Explicitly define URL configuration, RS authentication method, timeouts, scope/audience mapping, caching, and error response policies according to actual AS behavior.

### Notes on pseudocode and trust boundary

**Do not allow the Client to pass an introspection URL**, and do not allow the Client to specify a "trusted issuer" per request. If using multiple ASs/tenants, the RS must map tokens to trusted ASs via a pre-configured design that prevents issuer mix-ups, rather than trying arbitrary uncontrolled URLs.

**Do not skip TLS** even on internal networks. Queried tokens and RS credentials are both sensitive.

## 8. Introspection when tokens expire and are revoked

Suppose the AS issues an opaque access token at **10:00** with a **10-minute** lifetime.

| Time | Event | Expected result once AS has updated state |
|---|---|---|
| 10:00 | Token issued with `orders:read` permission. | `active: true` if other conditions hold. |
| 10:03 | User is still using the application. | RS can receive `active: true`. |
| 10:05 | Administrator revokes token due to suspected leak. | AS transitions to inactive state. |
| After 10:05 | RS re-introspects the revoked token. | `active: false` once revocation state is visible at the AS. |
| 10:10 | Token also reaches natural expiration. | Not accepted, even without a revocation event. |

**Distinguish AS state from the RS decision.** If the RS still uses a previously cached `active: true` result, it may continue accepting the token for some time after the AS revokes it. Therefore, introspection **supports** centralized revocation, but **does not by itself guarantee instantaneous revocation** across the entire API.

See **[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)** for how a Client requests the AS to revoke a token; RFC 7009 is a **state-changing** mechanism, while RFC 7662 is a **state-querying** mechanism. The two functions are often used together but do not replace one another.

If the Client deletes a token on logout without revoking it on the AS, a previously leaked copy of the token can still work. If only the **refresh token** is revoked, whether already-issued access tokens become invalid immediately depends on how the AS manages the relationship between them.

## 9. Caching introspection results and security trade-offs

### 9.1. Why cache?

If there are 10,000 requests/second and every request calls introspection, the AS may have to handle that corresponding load. Every call increases API latency and makes the RS dependent on connectivity to the AS. An internal cache with a short TTL can reduce load, at the trade-off of **a window where a revoked token can still be accepted**.

Example:

- **10:02:00:** RS introspects, receives `active: true`, caches result for **30 seconds**.
- **10:02:01:** AS revokes token.
- **10:02:02–10:02:29:** RS may still use the cached `active: true` result.
- **From 10:02:30:** Cache expires; RS must introspect again. Once AS has updated, the result is `active: false`.

In this example, revocation can be noticed nearly **29 seconds** late, not counting state synchronization lag between AS nodes.

### 9.2. Basic TTL rule

When introspection metadata has **exp**, a common upper bound is:

~~~text
remainingLifetime = max(0, exp - currentTime)
cacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

This rule requires consistent seconds units, trusted clocks, and never extending the cache past token expiration. If an API requires revocation within at most 5 seconds, a **60-second TTL does not meet the goal**, even if introspection itself is accurate.

If the AS **does not return exp**, the RS must not assume the token has infinite validity. Caching must follow a finite TTL defined by policy and trust contract; consider not caching active results for sensitive resources.

### 9.3. Cache design considerations

1. **Cache key scope:** The same token can yield different metadata depending on Resource Server/introspector identity or disclosure permissions. The cache key needs to bind the proper **AS, RS, tenant, trust scope, and policy context**.
2. **Protect the token:** Do not put raw tokens into metrics, logs, traces, or public cache keys. Internal caches need restricted access and protection of data in memory/storage when necessary.
3. **Caching active results:** TTL must be finite and match revocation requirements; do not cache past `exp`.
4. **Caching inactive results:** Can be cached briefly if allowed by the AS and suitable for the state model; avoid invalidating a token for long due to a wrong-context result.
5. **Multiple instances:** Caches on RS A and RS B may expire at different times; measure revocation awareness time at the **slowest instance**.
6. **Reducing concurrent load:** Concurrent introspection queries for the same trust key can be coalesced or concurrency-limited; every request must still be protected by the same authorization policy.

Do not adopt "cache forever until notified by an event" strategies without reliable mechanisms for dropped events, resynchronization, and rejection conditions when state data is not sufficiently trustworthy.

## 10. Fault tolerance of the introspection system

Introspection adds a real-time runtime dependency between the RS and AS. When the network is slow, the AS is overloaded, or the introspection endpoint is unavailable, the protected API must handle it explicitly.

| Scenario | RS behavior to consider | Reason |
|---|---|---|
| AS returns valid `active: false` | Reject the token. | Token is inactive in the lookup context. |
| AS returns 401 due to wrong RS credentials | Reject processing the request; alert on config/infrastructure. | No token verification result available. |
| AS returns 5xx or times out | Do not grant access without verification; may return 503. | Dependency failure does not equate to confirming a valid token. |
| Body missing `active` or wrong type | Treat response as untrusted; do not grant access. | Cannot use data violating the contract. |
| Unexpired and allowed cache exists | May use per approved policy. | Finite TTL already accounts for the revocation window. |
| Cache expired, AS failing | Default **fail closed**. | Must not use stale results indefinitely. |

Useful operational mechanisms:

- **Finite timeouts** for connection and response; do not let requests hang indefinitely.
- **Bounded retries with backoff**, avoiding overloading the AS further; do not retry infinitely.
- **Connection pooling and concurrency limits** to use connections efficiently.
- **Circuit breaker** to prevent request storms to a failing introspection service, while ensuring requests remain subject to safe rejection policies.
- **Metrics and alerts:** latency, `active: false` rate, cache hit/miss rate, 401 errors from RS auth, 429/5xx, timeouts, and state synchronization timing.
- **Chaos/failure testing:** AS disconnects, DNS/TLS errors, malformed JSON responses, stale cache data, an AS instance not yet synchronized with revocation.

A system may accept using expired cache during an outage for service continuity, but that is a **specific risk-acceptance decision**. If implemented, it must specify endpoint types, maximum duration, cache data evidence, and auditing; it should not be defaulted for sensitive transactions.

## 11. Security and privacy boundaries

### 11.1. Protecting the introspection endpoint

- The AS needs to **authenticate/authorize** introspecting callers, applying the principle of least privilege.
- The AS should only return metadata appropriate for the authenticated RS. Do not let an RS use introspection as a "user lookup API" or arbitrarily query tokens of other systems.
- Configure **TLS, server authentication, and credential management** securely; do not send secrets over unprotected channels.
- Consider **rate limiting**, introspection access auditing, and abuse prevention, without writing full tokens or sensitive data into logs.
- Client authentication, mTLS, or an appropriate AS method can be used; do not assume every AS provides the exact same authentication method.

### 11.2. Protecting the Resource Server

- Do not accept an introspection response sent by the Client in place of the AS, even if the JSON has `active: true`.
- Do not let the Client arbitrarily configure the AS/introspection URL, preventing attacks that trick the RS into calling internal addresses (**SSRF**).
- Do not use an untrusted `scope` field from request input; scopes for authorization must come from a trusted AS or designed source.
- If a token has an audience intended for another API, reject it even if `active: true`.
- Business authorization remains mandatory: `orders:read` does not allow viewing everyone's orders.
- Validate response structure against schema, limit size, and handle untrusted error contents.

### 11.3. Logs, traces, and incident tracking

Tokens and RS credentials are secrets. Do not log:

~~~text
Authorization: Bearer opq_L8xN4sW3qR7yT5aK2dP9
token=opq_L8xN4sW3qR7yT5aK2dP9
Authorization: Basic <credentials-cua-resource-server>
~~~

The lines above only **illustrate data that must be excluded from logs**. For incident investigation, you can use request IDs, AS IDs, endpoints, active outcomes, error codes, latencies, and correlation traces **that do not reveal the token**. If you must correlate multiple uses of the same token, use a keyed one-way identifier with access restricted under security procedures, avoiding storing raw token values.

## 12. Comparing introspection and local JWT verification

**Opaque and JWT** describe token format/how consumers interpret a token. **Introspection** describes the mechanism for retrieving state from an authoritative source.

| Question | Opaque access token + introspection | JWT access token + local signature verification |
|---|---|---|
| How does the RS know the token is active? | Queries the AS or uses unexpired introspection results. | Checks signature, issuer, audience, lifetime, and relevant claims. |
| How does the RS know the token was revoked early? | Usually gets `active: false` upon re-querying the AS. | Does not know from signature/`exp` alone; needs denylist, sessions, events, or extra introspection. |
| Verification latency | Can incur network/IO cost; caching reduces cost. | Mainly local processing and trusted verification keys. |
| Availability when AS fails | Depends on caching/error policy if AS must be queried. | Can continue with trusted keys/config and unexpired JWTs. |
| Scope/audience permissions | RS checks against trusted metadata. | RS checks verified claims. |

**JWTs can also be introspected** if supported by the AS. Conversely, opaque tokens do not strictly have to call HTTP introspection on every request if the system has another trusted state-checking mechanism. One should not infer revocation behavior from the token's name while ignoring caching and how the RS verifies.

A system requiring **fast revocation**, centralized permission control, and flexible state changes typically benefits from introspection. A system requiring **minimal latency and low AS dependency during API calls** may favor local JWT verification with short-lived tokens or supplementary revocation mechanisms. Both must meet actual API security requirements.

## 13. Design scenario: orders-api

Suppose an enterprise has **shopping-web** as Client, **orders-api** as RS, and **auth.example.test** as AS.

**Business requirements:**

- Only active tokens may call the API.
- Endpoint `GET /orders/{id}` requires scope **orders:read**.
- Token must be intended for **orders-api**.
- Users may only view their own orders or validly shared orders.
- When a user revokes a session, RSs must recognize the state within **at most 15 seconds** provided the AS synchronizes as committed.

**Reference design:**

1. AS issues opaque access tokens with explicit lifetimes.
2. RS uses introspection over TLS with RS authentication; only trusts the configured AS endpoint.
3. RS caches `active: true` results for at most **10 seconds**, and never past token expiration if `exp` is known.
4. RS verifies active, audience, scope, and order authorization on every request (from an unexpired verification result).
5. When the AS cannot verify, the RS does not auto-allow; monitor errors and return appropriate responses.
6. The system measures AS synchronization lag and every RS instance, proving total latency stays within the 15-second limit. **A 10-second cache TTL alone is insufficient to prove the whole system meets 15 seconds.**

### Recommended test suite

| Scenario | Expected outcome |
|---|---|
| Valid token, matching aud/scope, matching order owner | API allows. |
| Revoked token, RS cache just expired | Introspection returns inactive, API rejects. |
| Token expired while cache has not reached configured TTL | RS does not continue accepting past exp. |
| Token active, but aud is `payments-api` | API rejects. |
| Token active, but missing `orders:read` | API rejects due to insufficient permissions. |
| Token active, matching scope, but another person's order | API rejects per data policy. |
| AS returns 200, but `active` missing/wrong type | RS denies access. |
| AS returns 401 due to misconfigured RS secret | RS reports dependency/config error; does not treat token as automatically bad or valid. |
| AS times out and cache has expired | RS rejects per failure policy; does not use cache indefinitely. |
| Multiple RS instances with caches at different times | Revocation lag limit is still measured and met across all instances. |

## 14. Common misconceptions

| Misconception | Correction |
|---|---|
| "Introspection is decoding an opaque token." | It is **asking the AS about state/metadata**; does not require the RS to read token structure. |
| "HTTP 200 from the AS means the token is valid." | Must check **active**; `active: false` also normally returns HTTP 200. |
| "active true means any endpoint can be accessed." | RS also checks scope, audience, time, and data authorization. |
| "Introspection revokes tokens itself." | Revocation is a different mechanism (e.g., RFC 7009); introspection reads state. |
| "Introspection always returns all claims." | Besides **active**, many metadata fields are optional or restricted. |
| "Any Client can call the introspection endpoint." | The endpoint must be protected and only authorized parties may use it. |
| "Caching still makes revocation instantaneous." | Caching extends the window during which the RS uses previously valid token data. |
| "AS timeout means the token is definitely invalid." | This is an inability to verify; must handle as a dependency error, not assign a state. |
| "JWTs can never be introspected." | JWTs can be introspected if the AS supports it and the system needs state checks. |

## 15. Knowledge self-check

1. Why can't an RS verify an opaque token simply by "decoding" the token string?
2. The AS returns **HTTP 200** and body `{"active":false}`. What must the RS decide?
3. If the AS returns `active: true` without `scope`, while the endpoint requires `orders:read`, how should the RS handle it?
4. Do the Resource Server and Client need to share the same credentials to call introspection? Why or why not?
5. An RS caches introspection for 45 seconds. The token is revoked right after a valid cache entry is stored. How does this affect effective revocation time?
6. A token is active and has the right scope, but has the audience of another API. Should the RS allow it?
7. The introspection endpoint times out; why may returning 503 be more accurate than assuming the token is invalid?
8. State the difference in purpose between **token introspection**, **token revocation**, and **token refresh**.
9. If a system wants to revoke tokens across all RS instances within at most 5 seconds, what sources of delay must be checked besides cache TTL?

**Takeaway:** Token introspection allows the Resource Server to ask the Authorization Server **whether a token is currently active** and receive **disclosable metadata**. An `active: true` result is only the starting point: the RS must also enforce scope, audience, lifetime, and data authorization. Design quality depends on **endpoint protection, caching policies, revocation lag limits, and failure handling when the AS is unavailable**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
