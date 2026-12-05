# Opaque Access Tokens

## 1. What Is an Opaque Access Token?

In OAuth 2.0, an **access token** is the credential that a client uses to request access to protected resources at a **Resource Server** (for example: an orders API). An **opaque access token** is an access token whose identity, permissions, and expiration cannot be **self-decoded or reliably inferred** by the recipient simply by reading the token string.

Illustrative example (abbreviated, not a valid token):

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer T9x7n_3KdR...mQ
~~~

The character string in the `Authorization` header only acts as **proof of access**. The Resource Server must not infer that a token is valid because it has the right length, a familiar prefix, or was used successfully before.

Core points:

- **Opaque refers to how the token can be interpreted by the recipient**, without mandating a single byte format. A common implementation is a random string acting as a **reference/handle** pointing to a record managed by the Authorization Server.
- An opaque token is not necessarily **encrypted**. A hard-to-guess random string has no payload for the recipient to decrypt; data about the token resides at the issuer or within a verification mechanism controlled by the issuer.
- Opaque is also not synonymous with bearer. In this example, the token is used under the **Bearer scheme**: whoever possesses the token can present it, unless the system also binds the token to the sender (such as mTLS/DPoP).
- An access token serves **API access**; it does not replace an ID token used for sign-in, nor is it a refresh token used to request a new access token.

The goal of this lesson is to understand how opaque access tokens are created, used, verified, revoked, and operated securely. This provides the foundation for distinguishing opaque tokens from JWTs in an OAuth 2.0 architecture.

## 2. Components and Access Flow

| Component | Role |
| --- | --- |
| **Client** | A web, mobile application, or service calling the API; obtains an access token via an appropriate OAuth 2.0 grant. |
| **Authorization Server (AS)** | Authenticates/authorizes, issues tokens, manages state, provides an introspection endpoint, and may provide a revocation endpoint. |
| **Resource Server (RS)** | The API receiving the access token, verifying validity, checking scope/audience, and deciding whether to allow the operation. |
| **Introspection endpoint** | A protected endpoint at the AS for the RS to query the status and metadata of a token, per RFC 7662. |

Example: a user consents for an order management app to view their orders. The client obtains a token with scope `orders.read` and an audience targeting the Orders API. When the client calls `GET /api/orders/123`, the Orders API needs to verify the token and permission to access order 123.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API / Resource Server
    C->>AS: Xin access token theo OAuth 2.0 grant
    AS->>AS: Ghi trạng thái, scope, audience, hạn dùng
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Bearer token
    RS->>AS: POST /introspect (token + xác thực RS)
    AS-->>RS: active, scope, aud, exp, sub, ...
    RS->>RS: Kiểm tra token, quyền API, quyền trên đơn hàng
    RS-->>C: 200 / 401 / 403
~~~

**It is not always necessary to call introspection on every request.** The Resource Server can use short-term caching after receiving a trusted result. When caching is used, decisions about token validity may lag behind a newly revoked state at the Authorization Server.

## 3. How Are Tokens Issued and Stored?

A common implementation performs the following steps:

1. The Authorization Server receives a valid authorization request, determines the client, subject (if any), approved scopes, audience, issuance time, and expiration.
2. The AS generates the token using a **cryptographically secure random number generator (CSPRNG)**. For example, 32 random bytes correspond to roughly 256 bits of entropy before Base64url encoding.
3. The AS stores metadata along with an index to look up the token. A good design is to store a **digest/HMAC of the token**, avoiding storing the raw token in the database.
4. The AS returns the token string to the client over HTTPS. The client sends that string to the RS in `Authorization: Bearer ...`.

Illustrative internal data model:

~~~text
token_handle  = BASE64URL(CSPRNG(32 bytes))
token_index   = HMAC-SHA256(server_lookup_key, token_handle)

token_store[token_index] = {
    client_id: "shop-web",
    subject: "user-42",
    scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: ...,
    expires_at: ...,
    revoked: false
}
~~~

This is **pseudocode**, not an OAuth format contract. A real system needs to manage HMAC keys, synchronize data across nodes, and clearly define scope/audience rules per the contract with the Resource Server. Do not use predictable values like incrementing user IDs or timestamps as tokens; do not embed personal information into the token itself just for query convenience.

With the **authorization code + PKCE** grant, the client receives an access token after completing the authorization flow. With **client credentials**, `sub` may represent a service/client rather than a user. Therefore, **do not assume every access token is tied to a user**.

## 4. Resource Server Verification via Introspection

According to **RFC 7662**, the Resource Server calls a configured and trusted endpoint on the Authorization Server. This is **server-to-server communication over HTTPS**; typically the endpoint requires the RS to authenticate itself using client credentials or a mechanism accepted by the AS.

Illustrative request (credential and token values are placeholders):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The `token_type_hint` field is an **optional hint**, not proof that the token is valid. The RS should not take tokens from API URL parameters or let a browser call the introspection endpoint using the Resource Server's secret.

Example positive response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

The `iat` and `exp` values in the example are **Unix timestamps in seconds**. In RFC 7662, `active` is the core Boolean field; many remaining fields are optional and only appear when the AS can provide them, per its disclosure policy. `scope` is a string of scopes **separated by spaces** when there are multiple scopes, e.g., `"orders.read orders.write"`. `aud` may be a string or an array of strings.

An inactive token or one not permitted to be disclosed usually receives the response:

~~~json
{
  "active": false
}
~~~

`active: false` can have multiple causes: the token does not exist, is expired, was revoked, or is invalid for the query context. Internal diagnostic information about the token should not be exposed to the client.

**HTTP 200 from the introspection endpoint does not mean the token is valid.** HTTP 200 only indicates that the introspection request was processed; the RS must still check the `active` field. If calling the endpoint hits a network error, timeout, 5xx, or an untrusted response, that is a **verification error**, not an `active: false` answer.

### Conditions the Resource Server Must Decide On

The Resource Server should only allow a request when all applicable conditions are simultaneously met:

1. **Trusted source:** the response comes from the configured AS/introspection endpoint, over a protected connection, and the RS is authorized to query; do not take the introspection URL from the token or client-supplied parameters.
2. **Validity:** `active === true`; if `exp`, `nbf`, or equivalent timing data exist, apply time rules and reasonable clock skew. Do not ignore a provided expiration boundary.
3. **Issuer and audience:** the token must belong to the trusted AS and **be issued for the API being called**. If the API policy requires an audience and the response does not provide one or it does not match, it must reject or use an explicitly configured binding mechanism with the AS.
4. **API permissions:** the required scope must be in the granted scope set. For example, `orders.read` does not grant `orders.write`.
5. **Business permissions:** check whether the subject is allowed to access the exact resource. Scope `orders.read` does not automatically allow viewing **every** order.

Pseudocode example for checking at the RS:

~~~text
result = introspect_or_get_fresh_cache(token)

if result is unavailable_or_untrusted:
    return 503  # tạm thời không xác minh được
if result.active != true or token_has_expired(result):
    return 401  # token thiếu, không hợp lệ hoặc hết hạn
if not issuer_and_audience_match_policy(result):
    return 401  # token không được chấp nhận tại API này
if "orders.read" not in parse_scopes(result.scope):
    return 403  # token hợp lệ nhưng thiếu scope
if not may_view_order(result.sub, order_id):
    return 403  # thiếu quyền trên tài nguyên cụ thể

return 200
~~~

HTTP `401 Unauthorized` is typically for missing/invalid credentials and may include `WWW-Authenticate: Bearer`; `403 Forbidden` is for an accepted token lacking sufficient permissions. For temporary AS errors, `503 Service Unavailable` or an appropriate infrastructure error code avoids conflating verification outages with invalid tokens.

## 5. Distinguishing Opaque Access Tokens and JWT Access Tokens

| Aspect | Opaque access token (common reference implementation) | JWT access token (signed, self-contained claims) |
| --- | --- | --- |
| Representation | Unpredictable string, no claims for the RS to read itself | Has header, payload, and signature; payload is usually readable after Base64url-decoding |
| Verification at the RS | Usually calls AS/introspection or caches results | Usually verifies signature with trusted keys, then checks `exp`, `iss`, `aud`, scope, and relevant claims |
| Network dependency on each check | Yes if not cached | Not necessarily, when verification keys are already available |
| Revocation before expiration | AS changes state; RS sees it when introspection/cache updates | Hard to see immediately if RS only verifies JWT offline; can add blocklist, introspection, or short-lived tokens |
| Metadata exposed to client/intermediaries | Little information directly readable from the token string | Payload is readable, even though signature prevents unauthorized tampering |
| Operational cost | Depends on endpoint/DB, latency, HA, and caching | Requires distributing/rotating signing keys, accurate claim checking, and revocation handling |

**JWT is not inherently safer or worse than opaque.** JWTs can still be introspected; opaque tokens can use proprietary checks outside RFC 7662. The important difference is **whether the Resource Server can self-verify from the token content or needs an external state source**.

Choose opaque when the organization wants centralized state control, wants to avoid putting claims in access tokens, and accepts operating a high-availability verification service. For systems with high API traffic or multiple network regions, quantify introspection cost and latency before choosing.

## 6. Scope, Audience, and Data-Level Permissions

Three easily confused concepts:

| Factor | Question addressed | Example |
| --- | --- | --- |
| **Scope** | Which group of operations is the token allowed to perform? | `orders.read`, `orders.write` |
| **Audience (aud)** | **Which Resource Server** was the token issued for? | `https://api.example.com/orders` |
| **Business permissions** | Which specific records can the subject operate on? | User 42 only views their own orders |

Suppose token A has `scope="orders.read"` and `aud=["https://api.example.com/orders"]`. Orders API may accept token A to **view** orders when the subject has permission. Payments API must not accept token A just because it was issued by the same AS; the token's audience is not intended for Payments API.

Do not infer permissions from the client name or from `sub` alone; do not treat the presence of `scope` as sufficient without checking audience. If APIs share an introspection endpoint, each RS must still enforce **its own token acceptance policy**.

## 7. Expiration, Revocation, and Effective Validity

An opaque access token typically transitions through business states:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Phát hành hợp lệ
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: Thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
~~~

- **Expiration:** the AS stores `expires_at` or an equivalent rule; expired tokens return `active: false`.
- **Revocation:** the AS invalidates the token (e.g., user logs out of all devices, admin blocks session, client secret exposed). RFC 7009 defines the token revocation endpoint, though access token revocation capability depends on AS support and policy.
- **Re-issuance:** the client can use a refresh token if issued and still valid to obtain a **new access token**. Revoking an access token does not mean revoking all refresh tokens or all related sessions; policies must specify this clearly.
- **Exposed token:** with a Bearer token, anyone obtaining the token string can use it while it remains accepted. Shortening lifetimes, protecting transit/storage, and considering sender-constrained tokens help reduce risk.

**Revocation at the AS does not mean all RSs stop accepting it immediately.** A cached `active: true` introspection result can still be used until the cache expires or is actively cleared. This is a design trade-off that needs to be stated with a measurable revocation latency bound.

## 8. Introspection Caching and Fault Tolerance

If every API request calls the AS, latency and traffic on the introspection endpoint scale with request count. Caching at the RS reduces load but reduces the freshness of token state.

**Illustrative** cache policy example:

~~~text
max_positive_cache_ttl = 30 giây
clock_safety_margin    = 3 giây

Nếu có exp:
    ttl = max(0, min(30 giây, exp - now - 3 giây))
Nếu không có exp:
    ttl = TTL ngắn theo chính sách AS/RS, hoặc không cache

cache_key = HMAC-SHA256(local_cache_key, token)
cache_value = kết quả introspection + issuer/RS context
~~~

If a token only has 12 seconds left until expiration, the formula above allows caching for at most **9 seconds**; never cache past the token's expiration time. The numbers 30/3 seconds are operational assumptions, to be chosen based on security requirements, clock skew, traffic, and acceptable revocation latency.

Important principles:

- **Freshness:** set a finite, short TTL for `active: true` results. Authorization policy or resource-level permission caches may have **different** lifetimes from token state caches.
- **Cache scope:** cache keys should be a secure digest of the token, accompanied by context info if the AS returns different results per RS identity/audience. Do not share Orders API verification results to grant access for Payments API.
- **Negative results:** `active: false` can be cached very briefly if appropriate for the AS, avoiding mistakenly blocking newly issued tokens due to synchronization lag. Do not cache timeout/5xx errors as `active: false` results.
- **Security:** restrict cache access; do not write raw tokens, client secrets, or full introspection responses containing sensitive info to logs.
- **Traffic spikes:** use connection pooling, bounded timeouts, concurrent request limits, caching, and coalescing for duplicate-token introspections to avoid overloading the AS.
- **Emergency revocation:** if very fast invalidation is required, consider cache deletion mechanisms, revocation events, or lower TTLs. Propagation time across nodes and network regions must be accounted for.

### When Introspection Fails

| Situation | Safe behavior |
| --- | --- |
| AS returns `active: false` | Reject token, usually returning 401. |
| AS returns `active: true`, valid audience/scope/permissions | Continue processing request; may cache within bounded TTL. |
| AS unresponsive, timeout, TLS error, or abnormal response; **no valid cache** | **Fail closed:** do not grant access based on guesswork; return an appropriate infrastructure error, e.g., 503. |
| AS fails but **valid cache remains, TTL not expired** | May use cache according to approved policy, still checking token expiration and business permissions. |
| Cache TTL has expired while AS continues failing | Deny access; do not silently extend TTL if policy requires fresh revocation state. |

To operate reliably, the AS/introspection endpoint needs redundancy, latency and error-rate monitoring, bounded timeouts/retries, and circuit breakers. Infinite retries can amplify incidents. The `active` indicator and remaining time to `exp` do not replace scope/audience checks.

## 9. Integration Example: Spring Security Resource Server

With Spring Boot/Spring Security supporting opaque tokens, an RS can configure the introspection endpoint and the RS's own credentials. Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${INTROSPECTION_CLIENT_ID}
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

Environment variables are supplied by a secrets manager; do not commit real client secrets to source code. The application needs the Resource Server dependency corresponding to the Spring Boot version in use.

Example specifying scopes for endpoints:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

In common configurations, Spring converts valid scopes into authorities prefixed with `SCOPE_`. **This code snippet only illustrates scope checking.** A real implementation must also bind `iss`/`aud` per the token contract, check order ownership at the business layer, and verify the application's security configuration. Do not assume the framework automatically enforces all audience or data permission policies solely from introspection configuration.

Illustrative example outcomes:

| Request | Expected outcome |
| --- | --- |
| GET order with `active: false` token | 401 |
| GET order with valid token missing `orders.read` | 403 |
| GET order with `orders.read` but audience is Payments API | 401 per Orders API token policy |
| GET order with valid audience/scope token but order belongs to another user | 403 or resource-hiding response per application policy |
| GET order with valid token, correct audience/scope, and permission on the order | 200 |

## 10. Common Design Mistakes

1. **Treating an opaque token like a JWT:** trying to split the string by dots and read claims. An opaque string has no structural contract for the RS to interpret.
2. **Checking only `active`:** skipping audience, scope, and data-level authorization allows tokens from other APIs or other users to be wrongly accepted.
3. **Putting introspection secrets in the frontend:** RS client secrets belong only to trusted services; browser/mobile apps cannot keep secrets long-term.
4. **Trusting HTTP 200 from introspection:** `{"active": false}` can still be returned with HTTP 200; the verification content must be read.
5. **Caching forever:** turns a revoked token into persistent valid access; TTL must be bounded and account for `exp`.
6. **Failing open when the AS fails:** skipping verification to keep the API running defeats the protection mechanism.
7. **Logging full bearer tokens:** tokens are credentials that can be used to access resources; log only trace IDs and properly masked/encoded info.
8. **Using the token to infer login identity:** access tokens are for APIs; when identity proof for the client is needed, use mechanisms aligned with OpenID Connect.

## 11. Connecting the Design Decisions

In a system with Orders API, Payments API, and an Authorization Server, a consistent policy might be: issue random opaque access tokens with separate audiences for each API; set short lifetimes; have the RS authenticate to the introspection endpoint over HTTPS; check `active`, audience, scope, and business permissions; cache results for at most a short interval not exceeding `exp`; when no trusted verification method remains, temporarily reject requests; monitor introspection errors/latency and revocation delay.

That policy creates a clear trust boundary: **The Authorization Server decides whether a token is still valid and what permissions were granted; the Resource Server decides whether those permissions are sufficient to perform a specific operation on its resources.**

### Standard Reference Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles and access token issuance flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to pass bearer tokens and related 401/403 errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): requests, `active` responses, endpoint protection, and caching considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation protocol.
