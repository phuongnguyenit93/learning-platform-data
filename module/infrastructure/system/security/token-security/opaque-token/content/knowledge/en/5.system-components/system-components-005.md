# Resource Server Role in Architecture

In the **System Components** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explores the **Resource Server (RS)** — the server protecting APIs and data — when the system uses **opaque access tokens** in OAuth 2.0. The focus is on how the RS receives bearer tokens, verifies validity via **token introspection** with the Authorization Server (AS), checks **scope, audience, lifetime, revocation status**, enforces permissions on individual resources, and designs **caching, monitoring, and fault tolerance** safely.

Objectives after this lesson:

- Understand the boundary of responsibilities of the Resource Server compared to the Client and Authorization Server.
- Build a request-processing flow for an API request carrying an opaque access token, from reading the header to returning the result.
- Distinguish **token authentication** from **authorization for operations and data objects**.
- Design an RS that accepts the right tokens, handles introspection errors, caches within bounds, and avoids granting access when verification is not possible.

## 1. What Is a Resource Server and What Does It Protect?

According to the OAuth 2.0 model, the **Resource Server** is the server hosting/providing **protected resources** and capable of receiving and processing requests to access resources protected by an access token. In modern architectures, an RS is typically a REST API, GraphQL API, microservice, API-protecting gateway, or data service.

For example, an e-commerce system has:

| Component | Example | Role |
| --- | --- | --- |
| Client | Web Frontend or Inventory Worker | Requests tokens per OAuth grant and sends the access token when calling APIs |
| Authorization Server (AS) | `https://auth.example.test` | Issues tokens, manages token state, and provides the introspection endpoint |
| Resource Server (RS) | `https://orders.example.test` | Protects order endpoints and data |
| Protected resource | `GET /v1/orders/123` | Returns the order if the token and access permissions are appropriate |

**Core point:** The RS is where the decision to grant access to a specific resource is executed. The AS issues tokens and provides verification grounds; a valid token **does not implicitly** allow every operation on the RS.

### 1.1. What Does an RS Usually Do?

1. Receive API requests over HTTPS and determine which endpoint requires which permissions.
2. Extract the access token from a supported transport method, commonly the `Authorization: Bearer ...` header.
3. Verify the token via **introspection** (for opaque tokens in this lesson's architecture).
4. Check whether the token is still active, which API it is intended for, which scopes it has, and other verification conditions.
5. Apply **business permissions**: is this client/user allowed to read this record/tenant?
6. Only return data or perform modifications when all policies allow it.
7. Write audit logs, enforce rate limits, and handle errors without leaking tokens or sensitive data.

### 1.2. What Must an RS Not Do by Default?

The RS is **not** where access tokens are arbitrarily issued. Nor should the RS:

- Trust that a token is valid simply because the header contains the string `Bearer`.
- Attempt to decode an opaque token like a JWT and use metadata as the basis for allowing access.
- Trust scopes, user IDs, tenant IDs, or client IDs self-submitted by the client in JSON/request headers without cross-checking trusted data.
- Allow every request just because `active: true`, ignoring audience and object-level permissions.
- Turn a connection error to the AS into a decision that the token is valid.

With a JWT access token, the RS can verify signatures and claims locally; with an **opaque access token**, the RS uses a trusted lookup/verification mechanism agreed upon with the AS. Those are two different verification models, not two different OAuth grants.

## 2. RS Flow for Handling Requests with Opaque Access Tokens

Suppose an application is issued an opaque token with scope `orders:read` intended for `orders-api`. The client calls:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-random-value
Accept: application/json
```

Typical flow:

```mermaid
sequenceDiagram
    autonumber
    participant Client as OAuth Client
    participant RS as Orders API (Resource Server)
    participant AS as Authorization Server
    participant Store as Token Store
    participant Policy as Policy / Order DB

    Client->>RS: GET /orders/123 + Bearer opaque token
    RS->>RS: Đọc header, kiểm tra request và cache
    alt Có introspection cache còn hiệu lực
        RS->>RS: Dùng metadata đã xác minh trong giới hạn TTL
    else Cache miss hoặc hết TTL
        RS->>AS: POST /introspect (token + RS authentication)
        AS->>Store: Kiểm tra token và trạng thái
        Store-->>AS: Trạng thái/metadata
        AS-->>RS: active, aud, scope, client_id, sub, exp ...
    end
    alt Token không hợp lệ hoặc sai audience
        RS-->>Client: Từ chối (401 hoặc lỗi phù hợp)
    else Token hợp lệ cho API
        RS->>Policy: Có quyền orders:read với order 123 không?
        alt Đủ quyền
            Policy-->>RS: Có
            RS-->>Client: 200 OK + dữ liệu được phép
        else Không đủ quyền
            Policy-->>RS: Không
            RS-->>Client: 403 Forbidden hoặc phản hồi che giấu tài nguyên
        end
    end
```

**Two independent verification layers:**

- **Token validation:** The AS confirms the token is active and provides trusted metadata; the RS verifies the audience and corresponding token conditions.
- **Authorization at the RS:** Based on scope, client/subject, tenant, and actual permissions on the resource to decide whether to return order `123`.

A system may combine token verification and authorization in middleware, but must not eliminate the business permission check layer merely because middleware already verified the token.

## 3. How Does the RS Receive Access Tokens?

For bearer access tokens, **RFC 6750** standardizes how clients transmit tokens, among which the Authorization header is commonly used:

```http
Authorization: Bearer <access-token>
```

The RS needs to:

- Process sensitive requests only over **HTTPS**; avoid transmitting bearer tokens over unencrypted channels.
- Accept only the token transmission method published by the API. If the same request contains multiple token transmission methods or conflicting tokens, reject instead of arbitrarily picking a convenient value.
- Parse headers carefully: check presence, syntax, size, characters, and processing resource limits; protect against parser bugs or HTTP header injection.
- Do not write raw tokens into access logs, distributed traces, crash reports, metrics, URLs, or error messages.
- Distinguish missing tokens, invalid tokens, and valid tokens lacking permissions to produce appropriate responses.

According to RFC 6750, bearer tokens may be transmitted in a few other ways under restricted conditions, but **transmitting via query parameters is not recommended** because URLs are easily stored in logs, history, and monitoring systems. For new APIs, sending bearer tokens via the Authorization header should be mandated.

### Where Does the Token Come From?

The client requests a token from the AS using an appropriate OAuth grant, such as Authorization Code with PKCE or Client Credentials. **The Resource Server must not trust a self-declared `client_id` in the API request in place of an access token**. Proof of access rights is the credential issued by the AS and subsequent checks.

For requests without valid credentials, the RS rejects before making data modifications. Do not invoke business logic with side effects and only run token-verification middleware afterward.

## 4. RS Verifying Opaque Tokens via Introspection

Because an opaque token has no content that the RS can verify on its own, the RS typically uses **OAuth 2.0 Token Introspection** per **RFC 7662**.

### 4.1. Calling the Introspection Endpoint

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-value&token_type_hint=access_token
```

Where:

- `token` is the opaque access token the RS just received from the client.
- `token_type_hint=access_token` is an **optional** hint; the AS must not trust the token by default solely based on the hint.
- The `Authorization: Basic ...` header in the request above is the **RS's credential used to authenticate to the AS**, distinct from the bearer token the client brought to the Orders API.
- The RS must call the **configured trusted endpoint**, using TLS and the authentication/authorization mechanism required by the AS.

The AS may support RS authentication via mTLS, Basic authentication, or an agreed custom mechanism. Do not embed real secrets in code or logs; credentials used for introspection must be managed as service secrets.

### 4.2. Valid Token Response

If the token is still active, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
```

`iat` and `exp` here are Unix timestamps (seconds), solely to illustrate the structure. **RFC 7662 specifies `active` as a required field; other fields depend on AS policy and the RS's metadata access permissions.**

When the RS receives `active: true`, it means **the AS considers the token active in the introspection context**. The RS must still verify that the token matches the API and has sufficient permissions to perform the requested action.

### 4.3. Inactive Token Response

If the token does not exist, has expired, was revoked, is not intended for the caller, or does not meet AS policy, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Here `200 OK` means **the introspection request succeeded**, while the token is **inactive**. The RS must not use the token to access resources.

The following cases are completely different:

- **`401 Unauthorized` at the introspection endpoint:** The RS may have failed to authenticate to the AS; this must be treated as a configuration/authentication error of the RS with the AS.
- **HTTP `5xx` or timeout:** Unable to verify the token at that moment.
- **Malformed response, missing `active`, wrong data type, or untrusted source:** Verification failed.

**Do not infer `active: true` from the AS failing.** The RS must distinguish a valid negative introspection result from an operational error with no verification result.

## 5. Who to Trust and How Much to Trust?

When deploying multiple APIs and multiple ASes, knowing **who confirms the token** is just as important as the `active` value.

### 5.1. Query Only Trusted Configured ASes

The RS must identify the trusted AS/issuer via configuration or a controlled mapping method. Do not take an arbitrary URL from an opaque token or client request and send the token for introspection; doing so can leak the bearer token to an attacker's server.

If the RS accepts tokens from multiple ASes, it must clearly define how each token set maps to an issuer/AS, how to prevent token confusion, and that results from one AS cannot be used to trust tokens issued by another AS. Because opaque tokens **do not carry a trustworthy issuer themselves**, do not infer the issuer by decoding the string.

### 5.2. Authorizing Introspection Callers

The AS should authenticate the RS and restrict the types of tokens/metadata the RS is permitted to view. An RS serving only the Orders API should not necessarily have permission to introspect metadata of tokens intended for the Payments API.

An RS cannot use credentials of an arbitrary workload to access the introspection endpoint if the AS grants permissions only to specific RS identities. Returned information must be treated as sensitive data, because it can contain user IDs, client IDs, scopes, and grant details.

### 5.3. Do Not Use Request Data as Verification Metadata

If an API request carries:

```http
X-User-Id: admin
X-Tenant-Id: tenant-B
Authorization: Bearer opaque-random-value
```

then `X-User-Id` and `X-Tenant-Id` are data **the client can fill in itself**, not proof of identity. The RS can use the tenant in the URL/header as the **requested target**, but must verify the client/subject has permissions on that tenant according to trusted policy.

## 6. Scope, Audience, and Object Permissions Are Three Protection Layers

Suppose the AS issued an access token with:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

The token may be valid, yet the RS still needs to check each condition.

| Check | Question | Rejection Scenario |
| --- | --- | --- |
| **Active** | Is the token still active? | `active: false` |
| **Audience** | Is the token intended for this API? | `aud=["billing-api"]` when calling Orders API |
| **Scope** | Was the token granted permission for this operation? | `orders:read` when calling `DELETE /orders/123` |
| **Subject/client** | Which principal is requesting? | Token issued for another workload |
| **Object-level authorization** | Does the principal have permission for this record? | `user-123` reading an order of `user-456` |
| **Tenant boundary** | Is the token/principal allowed to operate in this tenant? | Client of tenant A accessing tenant B |
| **Business policy** | Are there additional constraints? | Order is locked and cannot be updated |

### 6.1. Audience Prevents Tokens from Being Used on the Wrong API

A token with `aud=["orders-api"]` is designed for the Orders API. The Billing API must reject that token even if introspection returns `active: true`.

The AS can use **Resource Indicators** per RFC 8707 so the client requests a token for a specific resource at issuance time. The contract between the AS and RS must define which audiences are accepted, how API identifiers are normalized, and how to handle missing metadata.

If the system requires checking `aud` but introspection does not return this field, the RS **must not assume the audience is valid on its own**. Either the AS/RS contract must be changed or another verification method with sufficient trusted grounds must be chosen.

### 6.2. Scope Does Not Replace Permissions on Specific Data

The `orders:read` scope only indicates the type of action granted. It does not automatically permit reading every order in the system.

Example:

```text
token: active=true, scope=orders:read, aud=orders-api, sub=user-123
request: GET /v1/orders/456
order#456.owner_id = user-456
result: DENY
```

Even when the token is active, audience matches, and scope is sufficient, the RS must deny because `user-123` does not have permission to read `user-456`'s order under the example policy.

This is especially important for multi-tenant APIs. `tenant_id` must be checked at the query layer or policy close to the resource, not only filtered on the frontend.

### 6.3. Client Credentials Tokens Do Not Automatically Represent a User

With the OAuth 2.0 Client Credentials Grant, the token represents the permissions of the **client/workload** per the AS contract. The `sub` field may be absent or represent a service principal. The RS should not assume every token represents an end user.

For example, Inventory Worker has the `orders:read` scope to aggregate reports for a granted tenant. The RS must check the permissions of the corresponding client, rather than fabricating a hypothetical user from `client_id` and granting full user permissions.

## 7. Verification Algorithm at the Resource Server

A practical processing pipeline:

```mermaid
flowchart TD
    A["API request vào RS"] --> B{"Bearer token hợp lệ về cú pháp?"}
    B -->|Không| U["401 Unauthorized"]
    B -->|Có| C{"Có metadata đã xác minh còn hạn?"}
    C -->|Có| D["Đọc cache an toàn"]
    C -->|Không| E["Introspect với AS tin cậy"]
    E --> F{"Introspection hoàn tất và hợp lệ?"}
    F -->|Không, lỗi mạng/protocol| S["503 hoặc lỗi tạm thời; không cấp quyền"]
    F -->|Có| D
    D --> G{"active=true, audience đúng?"}
    G -->|Không| U
    G -->|Có| H{"Scope đủ?"}
    H -->|Không| V["403 Forbidden"]
    H -->|Có| I{"Policy tài nguyên/tenant cho phép?"}
    I -->|Không| V
    I -->|Có| J["Chạy business handler và trả dữ liệu"]
```

Pseudocode example:

```text
function handleGetOrder(request):
    bearerToken = parseSingleBearerToken(request.Authorization)
    if bearerToken is missing_or_malformed:
        return unauthorized()

    evidence = introspectOrReadValidCache(bearerToken)
    if evidence is unavailable_or_untrusted:
        return temporarilyUnavailable()   # không suy ra token hợp lệ

    if evidence.active is not true:
        return unauthorized()

    if not audienceContains(evidence.aud, "orders-api"):
        return unauthorized()

    if not splitScopes(evidence.scope).contains("orders:read"):
        return forbidden()

    order = orders.findById(request.path.orderId)
    if order does not exist:
        return notFound()

    if not policy.canReadOrder(
        principal = trustedIdentity(evidence.sub, evidence.client_id),
        order = order,
        tenant = order.tenantId
    ):
        return forbiddenOrConcealedNotFound()

    return ok(order)
```

This is **conceptual pseudocode**, not standard functions of a specific library. `audienceContains` must handle the exact return format per the AS contract; `splitScopes` splits scopes **by spaces** when `scope` is an RFC 7662 string, without using substring matching. `trustedIdentity` must not automatically turn a `client_id` into a high-privilege user account.

In production, the order of record lookup and authorization may be optimized to avoid leaking resource existence; it must be ensured that data queries only have side effects after passing necessary checks. Do not allow access logic to be scattered such that new endpoints are missed.

## 8. How Should the RS Return HTTP Errors?

For bearer tokens, **RFC 6750** describes response mechanisms via `WWW-Authenticate: Bearer`. Common cases:

| Situation | Common API Response | Notes |
| --- | --- | --- |
| Missing bearer token on an endpoint requiring authentication | `401 Unauthorized` | Includes `WWW-Authenticate: Bearer` challenge |
| Wrong, expired, revoked, or unacceptable token | `401 Unauthorized` | May use `error="invalid_token"` |
| Valid token but missing scope | `403 Forbidden` | May use `error="insufficient_scope"` and required scope |
| Active token but wrong audience | Reject, typically `401` with `invalid_token` per API policy | Do not convert into permission for the current API |
| Valid token but not permitted to access the record | `403 Forbidden` or `404 Not Found` if existence must be hidden | Decide per contract and information-disclosure policy |
| RS cannot verify due to AS timeout, no valid cache | Typically `503 Service Unavailable` | **Not** evidence that the token is invalid or valid |
| RS authentication to introspection endpoint fails | Operational/configuration error; return temporary error | Do not turn this error into access permission |

Invalid token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Error responses should provide enough information for the client to recover without disclosing details of someone else's token, secret grant status, or data store structure. For requests missing credentials, challenges should avoid unnecessary `error` codes per RFC 6750 guidance. Status `400 Bad Request` may also fit `invalid_request` when a bearer token is sent malformedly.

**Clearly separate responsibilities:** the HTTP status of the **introspection endpoint** and the HTTP status that the **Resource Server returns to the Client** belong to two different communications. For example, the AS can return HTTP 200 with `active: false`; the RS translates that into HTTP 401 when processing the API request.

## 9. Caching Introspection Without Losing Control

If the RS calls the AS for every request, introspection latency and load increase with API traffic volume. RSes typically cache **verification results** for a short period. Caching is a security decision, not merely a performance optimization.

### 9.1. What to Cache and Which Key to Use?

The cache can store verified metadata: `active`, `aud`, `scope`, `client_id`, `sub`, `exp`, and certain fields required by policy. Store only minimal fields, protect cache data, and set a TTL.

Do not use raw bearer tokens as keys visible in Redis monitoring or logs. Keys can be derived via `HMAC(secret_cache, raw_token)`, combined with AS/RS identifiers and policy version:

```text
cache_key =
  "introspect:" +
  authorization_server_id + ":" +
  resource_server_id + ":" +
  policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

This is an implementation model; the HMAC secret must be kept confidential and rotated. If the same token is accepted by multiple RSes, do not share cache entries without context binding, especially when the AS restricts metadata by introspection caller.

### 9.2. Bounding TTL by Token Expiration

With an `active: true` result and a valid `exp`, the effective TTL can be calculated as:

```text
remaining = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_positive_ttl, remaining))
```

Example: configured TTL is 20 seconds, but the token only has 7 seconds left, so the cache must not continue to be used for 20 seconds. If `exp` is absent in the response, the RS must follow a TTL policy based on the AS contract and risk limits; do not treat metadata missing an expiration as a token that never expires.

**Caching `active: false`** can be useful when under attack with invalid tokens, but should be very short and account for newly issued tokens not yet synchronized to introspection nodes.

**Do not cache timeouts/5xx/protocol errors as `active: true` results.** A network error is not equivalent to confirming the token is still valid.

### 9.3. Revocation Delay Window

Suppose the AS issues a token with a 15-minute lifetime. The RS introspects at `10:00:00`, receives `active: true`, and caches for 15 seconds. The AS revokes the token at `10:00:01`.

Without a cache deletion mechanism, a request hitting the RS at `10:00:02` **may still be accepted** using the stale cached result. Once the cache expires, the RS needs to introspect again and receives `active: false` if the state has synchronized.

Actual delay also depends on replicas, invalidation events, and request timing. Therefore, one should not claim “once an opaque token is revoked, the RS blocks it immediately” when the architecture uses caching.

Solutions based on risk level:

- Shorter TTL for high-impact operations.
- Emitting revoke events to proactively invalidate caches across RSes.
- Reading more consistent state for sensitive endpoints.
- Re-introspecting at sensitive decision points per designed policy.

A **revocation delay bound** must be defined in system requirements, tested by measurement, and paired with a plan when invalidation events arrive late or are lost.

## 10. How Does the Resource Server Behave When the AS Fails?

Opaque tokens create a dependency: if there is no valid cache entry, the RS usually has to contact the AS to verify the token. This is part of the API's **critical path**.

### Failure Classification

| Failure | Does the RS know if the token is valid? | Safe Handling |
| --- | --- | --- |
| AS returns valid `active: false` | Knows token is inactive | Reject |
| AS returns `active: true` with qualifying metadata | Has verification grounds | Continue checking audience/scope/policy |
| AS timeout/connection refused | No fresh verification | Use unexpired cache per policy; otherwise temporarily deny |
| AS returns invalid JSON or lacks `active` | No valid result | Do not allow through |
| RS introspection credentials expired/invalid | RS cannot authenticate to the AS | Raise incident, fix configuration/rotation, do not allow through |
| AS token store does not yet see new token due to slow replica | May return `active: false` per state seen by RS | Reject; solve consistency in the AS architecture |
| Cached active result has passed TTL | Old evidence is insufficient per policy | Re-introspect or return temporary error |

**Fail closed** is the default: when verification is impossible and no valid evidence exists, the RS does not grant access. If a system deliberately uses cache past TTL during an outage, that is a **specifically designed risk-acceptance exception** requiring resource, duration, monitoring, and approval limits; it is not default behavior of OAuth or introspection.

### Engineering-Level Fault Tolerance

1. Set bounded **timeouts** for introspection connections and responses, aligned with the API's SLA.
2. Use **connection pools**, concurrency limits, **circuit breakers**, and rate limits to prevent the RS from overloading the AS.
3. Retry only when appropriate for the error type, with **backoff and jitter** and bounded attempts; avoid continuous retries causing timeouts to cascade across all API requests.
4. Use still-valid cache, and apply **single-flight/request coalescing** for multiple concurrent requests with the same token to avoid repeatedly introspecting one token.
5. Deploy multiple AS instances, HA endpoints, and a shared state store; define consistency requirements for newly issued and recently revoked tokens.
6. Monitor end-to-end latency from API request to authorization decision, not just AS response time.

Do not configure unbounded simultaneous retries across all RS instances. The system can induce a self-inflicted “retry storm” and slow AS recovery.

## 11. Implementing Token Verification at the API Gateway or Individual Services?

A system may have a Gateway, Orders API, Billing API, and microservices. Which one is the Resource Server?

**Resource Server is the role of protecting resources**, not necessarily one physical machine. An API gateway can take on initial verification; however, the data-processing service still needs to ensure permissions appropriate to the resources it provides.

```mermaid
flowchart LR
    C["Client + opaque access token"] --> G["API Gateway: kiểm tra token sơ bộ"]
    G --> O["Orders API: quyền orders + từng đơn hàng"]
    G --> B["Billing API: quyền billing + từng hóa đơn"]
    G --> R["Reports API: quyền reports + tenant"]
    G --> AS["Authorization Server: introspection"]
```

### Architecture A — RS Introspects Itself

Each API calls the AS or caches introspection results independently. Pros: audience and scope policies stay close to the API; services protect themselves against Gateway bypass. Cons: multiple services manage introspection credentials, caches, and client libraries; can increase AS load.

### Architecture B — Gateway Introspects, Passes Trusted Context

The Gateway verifies the token, then passes authenticated attributes to the service over an **authenticated internal channel** and tamper-resistant packaging (e.g., service mesh/mTLS, headers overwritten by the gateway after stripping client-sent headers, or signed assertions). Pros: centralizes part of the verification logic. Risks: services trusting headers clients can set themselves, paths bypassing the gateway, or metadata being used for the wrong audience.

If choosing this model, each service still needs to:

- Accept context only from a trusted component; authenticate connections and bind the source.
- Check scope/audience or equivalent attributes per the service's own contract.
- Enforce record/tenant authorization, rather than delegating all business permissions to the Gateway.
- Clearly define when a service must self-introspect or verify internal assertions.

Some systems use a hybrid approach: the gateway performs preliminary checks and services verify themselves for sensitive operations. The decision depends on trust boundaries, load, and operability.

## 12. Multiple Resource Servers Sharing One Authorization Server

Suppose one AS issues tokens for Orders API and Billing API:

| RS | Accepted Audience | Illustrative Scopes |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Billing API | `billing-api` | `invoices:read`, `invoices:pay` |

A token with `active: true` and `aud=["orders-api"]` must not be used at Billing API. Even a token with `scope="invoices:read"` but the wrong audience is ineligible.

If accepting multiple audiences, the AS and RSes must carefully design token scope because **a token usable across multiple APIs increases impact if leaked**. With OAuth 2.0 Resource Indicators, clients can request separate access tokens for each permitted resource instead of issuing a broad token for every API.

**Do not arbitrarily forward bearer tokens between services.** When Orders API calls Billing API, the right mechanism must be determined: Orders API has its own credentials to request a token with the Billing audience, or a token exchange/delegation mechanism if user context needs to be preserved and all parties support it. Forwarding the raw Orders token to Billing can cause audience errors or confused-deputy risks.

### Multi-Tenant and Object-Level Authorization

A token intended for Reports API with `scope="reports:read"` is not enough to prove the client can read every tenant. The RS must map the verified identity to the tenant/business unit per policy and perform data filtering on the server.

For example, when a client calls `GET /reports?tenant=B`, the `tenant=B` parameter is an **access request**, not proof of authorization. The RS needs to verify that the client/subject is genuinely allowed to read tenant B.

## 13. How Does an RS with Opaque Tokens Differ from an RS with JWTs?

| Aspect | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| Does RS understand token content? | No; metadata comes from AS via introspection/trusted lookup | Can read claims after verifying signature and policy |
| How validity is checked | Call introspection or use validly cached metadata | Verify signature, issuer, audience, `exp`, `nbf`, algorithm, and claims |
| Network dependency per request | Potentially yes, on cache miss | Typically no call to AS needed if keys/config are sufficient |
| Early revocation | AS changes state, though RS cache may delay effect | Typically requires short TTL, denylist, or an additional lookup step |
| Misconfiguration risks | RS trusts `active: true` while skipping scope/aud; overly long cache; AS error fails open | RS accepts wrong algorithm/issuer/audience; stale keys; invalid claims |
| Operational cost | HA, latency, token store, introspection credentials, and cache | Signing key distribution/rotation, claim policies, and revocation handling |
| Fault tolerance | RS may need AS on cache miss | RS can still verify during temporary AS outage if keys/config remain trusted |

Remember: **JWT does not mean “stateless across the whole system.”** A system using JWTs may maintain revocation lists or session state; conversely, opaque tokens are not automatically secure if the RS trusts the wrong audience/scope or caches indefinitely.

For JWTs, the appropriate standard for JWT access tokens is **RFC 9068**. For opaque tokens and introspection, the focus is **RFC 7662**. The RS needs to know the supported token type and apply the exact verification mechanism per contract, rather than blindly trying different decoders on every received string.

## 14. Securing the Resource Server

### 14.1. Preventing Theft and Reuse of Bearer Tokens

A bearer token is a credential that can be abused if copied. The RS should:

- Use end-to-end TLS at appropriate trust points and restrict unprotected internal traffic.
- Strip tokens from access logs, analytics, APM, and error reports.
- Restrict access permissions to the introspection metadata cache and RS credential configs.
- Control CORS, CSRF, and client-side token storage per application type; **CORS does not replace token verification**.
- Rate-limit APIs, especially resource-intensive or sensitive endpoints.
- Minimize error response size so as not to disclose the existence or metadata of others' tokens.

### 14.2. Sender-Constrained Tokens

If the AS issues tokens bound to the sender, the RS must also verify the corresponding proof:

- **mTLS-bound access token:** The RS matches the client certificate binding in the token info against the certificate from the authenticated TLS connection per contract. RFC 8705 defines this mechanism.
- **DPoP-bound access token:** The RS verifies the DPoP proof (signature, binding to the access token, method, URI, timestamp, replay protection, and profile conditions) per RFC 9449.

Verifying only `active: true` while ignoring the sender constraint can downgrade a constrained token into a weaker bearer token than intended. Selecting a sender-constrained mechanism must be implemented consistently across the AS, client, gateway, and RS.

### 14.3. Avoiding Common Authorization Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only checking for presence of `Authorization` header | Fake tokens are accepted | Mandate token verification |
| Trusting a decodable opaque string | Accepting untrusted claims | Trust only introspection from AS |
| Ignoring audience | Token from API A works at API B | Bind and check audience |
| Matching scopes via substring | May misinterpret permissions | Split scopes into distinct tokens |
| Checking only scope, skipping object/tenant | IDOR/BOLA, unauthorized data reads | Policy per resource |
| Unbounded introspection cache | Revoked tokens stay usable for long periods | TTL capped by `exp`, invalidation |
| Allowing through on AS timeout | Unverified requests still succeed | Fail closed when no valid cache exists |
| Service trusts principal headers sent by client | Internal identity spoofing | Trust boundaries, source auth, strip/overwrite headers |
| Logging bearer tokens or introspection secrets | Credential leakage | Mask/redact, restrict log access |
| Treating workload token as user token | Confusing service and user permissions | Design principal per grant and AS contract |

## 15. Testing and Observing the RS in Practice

### 15.1. Minimum Test Cases

Suppose `GET /v1/orders/123` requires `aud=orders-api`, `scope=orders:read`, and the subject has permission to read order 123:

| Test Case | Expected Result |
| --- | --- |
| Missing bearer token | `401` |
| Random nonexistent token | AS returns `active:false`; RS returns `401` |
| Expired or revoked token | RS rejects |
| Active token, scope `orders:write` but missing `orders:read` | `403` |
| Active token, audience `billing-api` | RS rejects |
| Active token, valid scope/audience, but does not own order 123 | `403` or `404` per policy |
| Active token, caller permitted to read order 123 | `200` and scoped data |
| AS returns HTTP `200` without `active` field | RS treats introspection as invalid, does not allow through |
| AS returns HTTP `503` or times out, no valid cache | RS denies access; typically returns `503` |
| Token recently revoked while RS caches `active:true` | Behavior conforms to documented and measured TTL/invalidation |
| Header contains two conflicting bearer tokens | RS rejects request |
| Gateway sends `X-User-Id` but request bypasses gateway | Service does not trust unprotected headers |

These test cases help detect flaws at **trust boundaries**, where many real-world authorization bugs occur.

### 15.2. Operational Metrics to Monitor

- Count of API requests by status `401`, `403`, `503`, and endpoint.
- Introspection success rate, `active:false`, timeouts, `5xx`, RS client authentication failures.
- p50/p95/p99 latency of introspection and total API processing time.
- Cache hit/miss, effective TTL, number of cache entries invalidated due to revocation.
- Rejection rate due to audience, scope, and object-level policy (without containing private data).
- Latency from when the AS revokes a token to when the RS blocks it, across multiple instances and caches.
- Concurrent requests to the AS, queue depth, circuit breaker state, and retry rate.

Metrics and traces need **controlled cardinality**. Do not put raw tokens, client secrets, or sensitive IDs into metric labels. Request IDs or one-way derived fingerprints may be used to correlate incidents per security policy.

## 16. Composite Scenario: Orders API and Billing API

**Context:** A web app has permission to read orders of `user-123` and is issued an opaque access token by the AS:

```text
active    = true
client_id = orders-web
sub       = user-123
scope     = orders:read
aud       = [orders-api]
expires   = 15 phút kể từ khi phát hành
```

**Sequence of events:**

1. The Client calls `GET https://orders.example.test/v1/orders/123` with the bearer token.
2. Orders API introspects over HTTPS using the RS's own credentials and receives `active: true` plus metadata.
3. Orders API verifies `aud=orders-api`, scope `orders:read`, and that order 123 belongs to `user-123`. The API returns the data.
4. The Client tries using the **same token** at `https://billing.example.test/v1/invoices`. Billing API rejects it because the token lacks the `billing-api` audience.
5. The Client tries to read `/v1/orders/456` belonging to `user-456`. Orders API rejects due to **insufficient record-level permissions**, even though `active`, `aud`, and `scope` remain valid.
6. The AS revokes the token after a lost-device incident. If Orders API just cached the active result for 10 seconds, subsequent requests **may** still be accepted within the unexpired cache window, unless invalidated.
7. When the cache TTL expires, Orders API introspects again and receives `active: false`. The API returns `401`; if the AS times out at that moment and no unexpired cache exists, Orders API does not let it pass and returns a temporary error.

This scenario illustrates three distinct responsibilities: **the AS decides token validity**, **the RS verifies the token and audience/scope**, and **the RS or business policy system decides permissions for each record**. Caching and data consistency determine the freshness of the evidence the RS is using.

## 17. Key Takeaways

**The Resource Server protects resources, not just checks tokens.** With opaque access tokens, the RS needs verification results from a trusted Authorization Server (typically via RFC 7662 introspection), distinguishes `active: false` from network errors, and proceeds to verify **audience, scope, subject/client, and resource permissions**.

A secure RS needs **HTTPS, introspection credential management, bounded cache TTLs, revocation capability, fail-closed behavior, protection against internal context spoofing, monitoring, and incident handling**. These elements must work together; skipping one layer can allow a token valid for one purpose to be used elsewhere or with broader permissions than intended.

### Standards for Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Resource Server role and OAuth authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and error responses at the RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking access token status and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens from the AS side.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting token audience by resource.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): how RSes handle JWT-formatted access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and DPoP proof verification.
