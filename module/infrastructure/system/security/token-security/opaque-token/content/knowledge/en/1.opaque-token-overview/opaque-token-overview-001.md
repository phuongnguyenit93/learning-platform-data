# What an Opaque Token Is

## Lesson Objectives

After this lesson, you will be able to:

- Explain an opaque access token in OAuth 2.0 and distinguish the data that the Client, Authorization Server, and Resource Server are allowed to understand.
- Describe how the Resource Server verifies a token using OAuth 2.0 Token Introspection.
- Distinguish token validity verification from access permission checks based on scope, audience, and business data.
- Recognize the impact of token revocation, caching, latency, and Authorization Server failures.

## 1. Core Concept

An **opaque access token** is an access token treated as a string **without a structure that can be interpreted by the recipient**. The Client and Resource Server do not need to, and should not, decode the string themselves to infer the subject, permissions, or expiration date. The token-issuing system (usually the **Authorization Server**, abbreviated as AS) holds the information about the token and provides a mechanism for the Resource Server to verify it.

Illustrative example (not a real token):

~~~text
opq_x7F2nQ9pL4zR8cT6vK1m
~~~

Looking at the string above, the Resource Server cannot conclude who owns the token, whether the token is still valid, or which API it can access. It needs a trusted source, typically the AS's **introspection endpoint**, to obtain verification information.

The word *opaque* refers to **how other parties handle the token**, without requiring the token to have a specific random format. In practice, the AS often uses a hard-to-guess random value as a lookup key for a server-side token record or authorization session; some systems also use an internally structured value while still requiring the Resource Server to treat the token as uninterpretable. Opaque is **not synonymous** with encryption and does not guarantee confidentiality if the token is exposed.

### Four Common Roles in OAuth 2.0

| Role | Responsibility in the sales application example |
|---|---|
| Resource Owner | The user who allows the application to access resources belonging to them. |
| Client | The web/mobile application calling the API using the issued access token. |
| Authorization Server (AS) | Authenticates and issues access tokens; manages validity, granted permissions, revocation, and provides introspection if implemented. |
| Resource Server (RS) | The orders API that receives the access token, checks the token, and enforces the API's own access policy. |

In this model, the **access token** is used to call protected resources. It differs from a **refresh token** (used with the AS to request a new access token) and an OpenID Connect **ID token** (which conveys authentication information to the Client). The purposes of these three token types should not be interchanged.

## 2. How Does an Opaque Token Work?

A common flow is that the Client obtains an access token via an appropriate OAuth 2.0 grant, then sends the token to the API. The Resource Server calls introspection over a protected connection so the AS confirms validity and provides the token's metadata.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (API)
    C->>AS: Yêu cầu cấp quyền / lấy access token
    AS-->>C: Opaque access token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (token, xác thực RS)
    AS-->>RS: active, scope, aud, sub, exp...
    RS->>RS: Kiểm tra hiệu lực và chính sách truy cập
    RS-->>C: Dữ liệu đơn hàng hoặc lỗi phù hợp
~~~

In the introspection step, the Resource Server usually authenticates to the AS using credentials and a method configured for it, such as client authentication or an equivalent endpoint protection mechanism. **Introspection is communication between trusted components**; it is not arbitrarily exposed to a public Client and does not disclose tokens/metadata to unauthorized parties.

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), introspection typically uses HTTP POST with form data. Illustrative example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_x7F2nQ9pL4zR8cT6vK1m&token_type_hint=access_token
~~~

The value of the token parameter in an actual request must be properly encoded according to form URL encoding. The **token_type_hint** parameter is an optional hint for the AS to look up the token; it does not replace token verification. All connections exchanging access tokens and introspection information must use TLS.

If the AS determines that the token is active in the query context, a response **may** look like:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read profile:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "iat": 1893452400,
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

This is an illustrative response, **not a mandatory field set** for every AS. According to RFC 7662, the core field is **active**; the remaining fields may be present or absent depending on the token, the AS, and the policy for disclosing information to the Resource Server. The **iat** and **exp** timestamps are Unix timestamps in seconds.

If the token is inactive, does not exist, has expired, or the AS does not allow the caller to know information about the token, the response is usually only:

~~~json
{
  "active": false
}
~~~

Do not infer the exact reason from **active: false**; hiding details helps prevent leaking information about tokens.

## 3. What Does the Resource Server Actually Need to Check?

An **active: true** response only states that the AS considers the token active in the introspection context. It **does not automatically grant permission** to perform any operation. The Resource Server must enforce the endpoint's policy and the business data policy.

| Information | Meaning | How the RS uses it |
|---|---|---|
| active | Validity status reported by the AS. | Only proceed when the value is true. |
| scope | Granted permissions, usually a space-separated string. | Check the minimum permission required by the endpoint, e.g., orders:read. |
| aud | Intended recipient(s) of the token. | Verify the token was actually issued for this API, e.g., orders-api. |
| exp / nbf | Expiration time / time before which the token must not be used, if provided by the AS. | Do not accept tokens outside the validity window; do not cache past expiration. |
| iss | Issuing system, if provided. | Only trust configured ASs; check issuer when required by policy or architecture. |
| sub / client_id | Subject and authorized application, depending on token type. | Map the appropriate identity, then apply business authorization. |

**Scope and audience answer two different questions:**

- **Scope:** What can the token do? For example, orders:read allows requesting to read orders if other conditions are also met.
- **Audience:** Where can the token be used? A token intended for payment-api should not be accepted at orders-api, even if the scope string is identical.

If the AS does not return a field required by the security policy, the Resource Server must use a pre-designed trusted binding, or reject the request. **Do not automatically treat a missing scope/audience as valid.** Issuer checks must also be based on trusted configuration, rather than arbitrarily accepting an externally supplied value.

Example: A token belonging to **user-42** with audience **orders-api** and scope **orders:read** still **is not automatically allowed** to read **user-99**'s orders. After verifying the token, the API must still check order ownership or object-level access policy.

### Pseudocode for Handling a Request

~~~text
authorizeRequest(request, requiredScope="orders:read", expectedAudience="orders-api"):
    token = extractBearerToken(request)
    if token is missing:
        return 401 Unauthorized

    try:
        metadata = introspectWithTrustedAuthorizationServer(token)
    catch timeout_or_service_failure:
        return 503 Service Unavailable   # không tự cho qua

    if metadata.active is not true:
        return 401 Unauthorized

    if metadata.exp exists and now >= metadata.exp:
        return 401 Unauthorized

    if requiredScope not in parseScopes(metadata.scope):
        return 403 Forbidden

    if expectedAudience not in trustedAudienceBinding(metadata):
        return 401 Unauthorized

    identity = resolvePrincipal(metadata)
    if not allowedToReadRequestedOrder(identity, request.orderId):
        return 403 Forbidden

    return continueRequest()
~~~

This pseudocode illustrates **three decision layers**: valid token → token has permission to access the API → subject is allowed to access the specific resource. It omits framework details such as standard Bearer error handling, security context propagation, and checking multiple scopes; those parts must be properly implemented in a real system.

When returning Bearer errors, you can refer to the rules in [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): an invalid token usually leads to **401** with appropriate **invalid_token** information, while missing scope is usually **403** with **insufficient_scope**. Avoid including sensitive token content or internal details in error responses.

## 4. Comparing Opaque Access Tokens and JWT Access Tokens

| Criterion | Opaque access token | JWT access token |
|---|---|---|
| Appearance to the RS | A string not directly interpreted. | Structure typically consists of header.payload.signature; the RS can read claims after proper verification. |
| Common verification method | Query the AS via introspection or an equivalent trusted lookup. | Verify signature, issuer, audience, expiration, and claims using trusted keys; can be combined with lookup/introspection. |
| Network dependency during check | Usually present if introspecting on every request, unless cached. | Can be verified locally without calling the AS on every request. |
| Revocation before expiration | The AS can quickly return active: false; effect on the RS depends on caching. | Locally self-verified JWTs usually remain valid until expiration, unless a lookup/revocation status mechanism is added. |
| Data exposure in the token | The token string does not itself reveal claims to the recipient. | Standard JWT payloads are Base64URL-encoded, **not encrypted for confidentiality**. |
| Trade-offs | Centralized management, in exchange for latency overhead and AS dependency. | Distributed verification, in exchange for more complex revocation and key/issuance lifecycle management. |

**JWT is a token format, whereas introspection is a verification method.** There is no rule stating that every opaque token must be introspected on every request, or that every JWT can only be verified locally. The specific architecture determines the implementation. A signed JWT can also be treated as opaque by a Client that has no responsibility to read its claims.

For instance, a payment application needing fast permission revocation may choose opaque tokens and introspection with a very short cache. A distributed API system prioritizing local verification may choose short-lived JWTs. Both choices still require checking scope, audience, identity, and data access permissions.

## 5. Expiration, Revocation, and Caching

### Expiration and Revocation

- **Expiration:** after the exp timestamp or when the lifetime managed by the AS ends, the token is no longer accepted.
- **Revocation:** the AS can invalidate a token before expiration, such as when a user logs out or token exposure is detected. OAuth 2.0 has a Token Revocation mechanism described in [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009).
- **Permission reduction:** changes to permissions, login sessions, or policies can make a token invalid or change its introspection metadata, depending on the AS design.

One advantage of the introspection approach is that the RS has the opportunity to observe the new state change on the next query. However, that **does not mean revocation takes effect instantaneously across all APIs**, especially when caching or asynchrony exists in the issuing system.

### Caching Introspection Results

If every API request calls the AS, the system incurs additional latency, network traffic, and load on the introspection endpoint. Caching can reduce this cost, but extends the window during which a revoked token is still considered valid by the RS.

A foundational rule:

~~~text
TTL_cache <= min(TTL_chinh_sach, exp - now)    # khi exp được cung cấp
~~~

For example, with a maximum 15-second cache, a token revoked right after a successful introspection may continue to be accepted by an RS for up to nearly 15 seconds, depending on the implementation and cache nodes. For sensitive APIs, a very short TTL, no caching, or a reliable revocation notification mechanism may be needed. When **exp** is not returned, only use a small TTL defined by policy and the contract with the AS; never treat validity as infinite.

Cache design should consider:

- Cache securely by token identity; if results depend on the Resource Server, introspection permissions, or context, the cache key must isolate those contexts. Do not write raw tokens to logs/metrics and do not use raw tokens as publicly visible cache keys.
- Have explicit TTL limits, capacity limits, and protect cached data because metadata can be sensitive.
- Do not cache active: true results indefinitely. Only cache active: false for a short period if the AS and failure model permit it, to avoid wrongly locking in a state when valid changes occur.
- Quantify the revocation risk window based on TTL and business needs; do not claim instantaneous revocation solely because introspection is used.

## 6. Fault Tolerance and Trust Boundaries

When the AS or network fails, introspection may time out or return 5xx. **The RS must treat an unverifiable state as an error**, not turn a failure into default access. It can return 503 to indicate a dependent service is unavailable, accompanied by a bounded retry policy and monitoring mechanisms.

For stable operation:

1. Set **short, bounded timeouts**, limit retry counts, and use appropriate backoff to avoid amplifying incidents.
2. Consider **connection pooling, concurrency limits, circuit breakers**, and approved caching for appropriate routes. Allowing stale cached data when the AS fails is a separate security risk decision, strictly time-bounded, and should not be enabled by default.
3. Monitor introspection latency, error rates, cache hits, active false results, and sudden spikes; do not record tokens or credentials in traces/logs.
4. Only trust a **fixed, configured introspection endpoint**, authenticate the server via TLS, protect RS credentials, and restrict endpoint access.
5. Protect bearer tokens at every hop: use TLS, do not put tokens in URLs or logs, store them appropriately on the Client. Any party that obtains a valid bearer token can attempt to use it until it expires or is blocked.

**Do not self-decode, guess, or allow fallback based on a token's prefix.** Every verification decision must rely on a trusted AS and the RS's policy.

## 7. Practical Scenario

Suppose the **orders-api** service receives:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_x7F2nQ9pL4zR8cT6vK1m
~~~

The AS returns active true, sub user-42, scope orders:read, and aud orders-api. The service performs sequentially:

1. Confirms the response comes from a trusted AS and the token is active.
2. Checks that the token is intended for orders-api and has scope orders:read.
3. Retrieves order 123 information and checks whether user-42 has permission to read that order.
4. Only returns data when **all three conditions** are true.

If the token is changed to audience payments-api, the service must reject it even if active remains true. If the user has the scope but the order belongs to someone else, the service must still reject it. If the token has been revoked, the next introspection (or the first one after cache expiration) will reflect the inactive status according to the AS's behavior.

## 8. Common Misconceptions

- **“An opaque token is an encrypted token.”** False: opaque only means the party using the token does not interpret its content; it does not inherently provide confidentiality if stolen.
- **“active true means it can call any API.”** False: you still must check audience, scope, API policies, and permissions on the resource.
- **“Introspection always returns all fields.”** False: RFC 7662 requires active, while other metadata fields are optional.
- **“Token revocation always takes effect instantaneously.”** False: caching and state synchronization delays can create a window of continued acceptance.
- **“JWT is safer because it encrypts the payload.”** False: standard signed JWT payloads are still readable; signatures serve integrity/issuer authentication, not content confidentiality.
- **“If the AS doesn't respond, let it through so the API isn't disrupted.”** False: if a token cannot be verified, it cannot be assumed valid.

## 9. Knowledge Self-Check

1. Why shouldn't a Resource Server infer a user ID or expiration from an opaque access token?
2. The AS returns active true and scope orders:read, but aud is payments-api. How should orders-api handle this?
3. If introspection is cached for 30 seconds, how can the timing of revocation affect the token acceptance window?
4. When the introspection endpoint times out, why is allowing the request through a security bug?
5. Is scope orders:read sufficient for user-42 to view user-99's order? What else needs to be checked?

**Key takeaway:** With opaque access tokens, the RS trusts **the AS's verification result** regarding the token's status, and then enforces **the API's access rules** itself. Security depends on trust boundaries, scope/audience checks, revocation handling, caching policies, and how the system responds when introspection fails.

### Standard Reference Documents

- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
