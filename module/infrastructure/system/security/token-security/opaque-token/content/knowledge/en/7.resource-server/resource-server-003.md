# Calling Introspection

## 1. Why Must a Resource Server Call Introspection?

In OAuth 2.0, the **Client** receives an access token from the **Authorization Server (AS)** and then sends the token to a **Resource Server (RS)** to request a resource. The RS must determine whether the token is valid, was issued for the right API, carries the required scope, and whether the caller is allowed to operate on the specific resource.

With an **opaque access token**, the token is typically just a secret reference string. The RS cannot read that string to conclude on its own who the subject is, how long the token remains valid, or what scopes it has. A common way for the RS to verify it is **OAuth 2.0 Token Introspection (RFC 7662)**: the RS sends the token to an endpoint published/configured by the AS, the AS performs an authoritative status check, and returns the metadata permitted for the requesting party.

Example: Client sends `Authorization: Bearer otk_example_A` to `orders-api`. The API needs to know:

- Is this token still **active**, or has it expired, been revoked, or not been accepted by the AS?
- Does the token belong to a trusted **issuer** and is it intended for **orders-api** per the audience constraint?
- Does the token have scope `orders.read` for the requested operation?
- Is the associated subject/Client permitted to read **order number 42**?

Introspection helps answer questions about the **status and attributes of the token**. The **authorization decision on order 42** remains the RS's responsibility. **`active: true` is a necessary condition, not unconditional permission.**

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, the introspection call is the intersection where the AS manages tokens and the RS enforces security. The design must simultaneously consider **scope, audience, lifetime, revocation, caching, and fault tolerance**; fast verification that accepts wrong-API or revoked tokens beyond allowed limits is still an insecure design.

## 2. Who Calls Whom? Distinguishing Three Communication Paths

| Communication path | Purpose | Typical data |
| --- | --- | --- |
| **Client → AS** | Request/renew an access token under an appropriate OAuth grant | Authorization code, client credentials, or refresh token |
| **Client → RS** | Call a protected API | `Authorization: Bearer <access-token>` |
| **RS → AS** | Check an access token via introspection | Token to inspect, RS credentials, and RS authorization |

The RS **does not renew the access token** when calling introspection. The token endpoint and refresh token grant are used for Client ↔ AS; introspection only provides information for the RS to decide whether to accept the token in the current request.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect + xác thực RS
    A->>A: Xác minh token, grant, expiry, revocation
    A-->>R: active và metadata được phép
    R->>R: Kiểm tra issuer, audience, scope, quyền bản ghi
    alt Đủ điều kiện
        R-->>C: 200 OK + dữ liệu đơn hàng
    else Token hoặc quyền không hợp lệ
        R-->>C: 401/403 theo nguyên nhân
    end
```

The roles are **logical**: the AS and RS may live in separate services or on the same platform. The introspection path may be replaced or supplemented by another trustworthy status-lookup mechanism depending on the architecture. **Not every OAuth 2.0 access token has to be introspected**: signed JWT access tokens can usually be verified locally by the RS with trusted keys, though if rapid revocation is required, JWTs may still need supplementary status checks.

## 3. Preparation Before Making the Call

Before writing code to call introspection, the development team needs to agree on the **trust contract between AS and RS**:

| Configuration | Illustrative example | Why does it matter? |
| --- | --- | --- |
| **Trusted issuer** | `https://auth.example.test` | Do not accept tokens from an arbitrary AS |
| **Introspection endpoint** | `https://auth.example.test/introspect` | Fixed URL from trusted configuration, never taken from the token or user input |
| **RS authentication at AS** | Client authentication via Basic, mTLS, or another AS-supported method | Only authorized parties may query token metadata |
| **RS audience** | `https://orders-api.example.test` | Blocks tokens intended for other APIs |
| **Per-route scope** | `GET /orders/**` requires `orders.read` | Protects operations |
| **Required claims/metadata** | `active`; optionally `exp`, `aud`, `iss` per contract | Avoids implicitly allowing when data is missing |
| **Timeout and retry limits** | e.g., 500 ms timeout, at most one controlled retry | Keeps the API stable when the AS is slow |
| **Cache TTL and allowed revocation lag** | e.g., maximum positive TTL of 10 seconds | Balances performance and revocation awareness |
| **Log/metric format** | Correlation IDs and outcome categories | Observes failures without exposing bearer tokens |

**The timing values and URLs above are examples only, not standard OAuth 2.0 configurations.** Production environments must be based on AS p95/p99 latency, load levels, data risk, and revocation limits.

### Authenticating the Resource Server Itself

The introspection endpoint can disclose sensitive information about tokens, Clients, users, and permissions. The AS must protect the endpoint and **authenticate and authorize introspection callers** per policy. For example, an RS may have its own credential; mTLS or another supported Client authentication method may also be used. Avoid using one shared credential with permission to read all tokens if the architecture allows scoping permissions down.

Do not confuse the **Client's access token** being inspected with the **credential the RS uses to authenticate to the AS**: they serve two different purposes. The RS only sends the introspection credential to the trusted AS, never returning that credential to the Client or in `WWW-Authenticate` sent to users.

## 4. Building a Standards-Compliant Introspection HTTP Request

Under RFC 7662, the RS sends an HTTP **POST** to the introspection endpoint over **TLS**, with an `application/x-www-form-urlencoded` body containing the `token` parameter. The `token_type_hint` parameter is **optional**, helping the AS optimize token-type lookup if supported.

Illustrative request:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A&token_type_hint=access_token
```

In this case:

1. `POST /introspect` is the path the RS takes from trusted AS configuration.
2. `Authorization: Basic ...` illustrates **how the RS authenticates to the AS**; do not use the literal example value. The actual method depends on AS configuration.
3. `token=...` is the access token sent by the Client to the RS; when containing special characters, it must be properly **form-encoded**.
4. `token_type_hint=access_token` is only a hint. The AS may ignore the hint; **the hint does not prove the token is valid and does not replace token-type checks**.
5. `Accept: application/json` requests a JSON response and does not replace checking `Content-Type`, HTTP status, and returned data.

Example body for a token containing characters needing encoding:

```text
token=abc%2Bdef%2Fghi%3D&token_type_hint=access_token
```

Use a standard HTTP/form encoder library rather than manually concatenating raw tokens into URL strings. **Do not put tokens into the introspection URL query string, logs, metrics, traces, or error messages**: bearer tokens are credentials that can be abused if leaked.

### What Not to Do When Calling the Endpoint

- Do not take `introspection_url` from a Client request. A malicious token must not direct the RS to send credentials to an arbitrary host; this is also an SSRF and credential-leakage risk.
- Do not let the HTTP library automatically follow untrusted redirects along with authentication headers or the token being inspected. Endpoint configuration must explicitly specify the destination.
- Do not disable TLS certificate verification to "make it work" in a test environment and leave that configuration in production.
- Do not pass refresh tokens to the RS or treat introspection as a tool to renew access tokens.
- Do not assume that seeing a string prefixed with `otk_` is enough to confirm the token's type, issuer, or security.

## 5. Reading the Response: `active` and Metadata

When introspection succeeds, the AS returns a **JSON object containing a boolean `active` field**. Illustrative response for an active access token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read orders.list",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "token_type": "Bearer",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "iat": 1893455400,
  "exp": 1893456000
}
```

The timestamps here are **illustrative Unix times**; they do not necessarily relate to times in other examples. Fields other than `active` are **not required to appear in every RFC 7662 response**. A token using `client_credentials` might not have a `sub` representing a user; an AS may also provide only certain fields to a specific RS.

| Field | How to interpret | What the RS must note |
| --- | --- | --- |
| `active` | AS considers the token active in the introspection context | **Must be boolean and `true`** before evaluating other conditions |
| `scope` | List of scopes, usually a space-separated string | Match scopes **per element**, not substring search |
| `client_id` | Client issued the token | Do not use as proof that the Client has permission for all data |
| `sub` | Associated subject if present | Not every grant represents a user |
| `aud` | Target resource/API the token is intended for | Match against RS identifier per contract; may be string or list |
| `iss` | Issuer that issued the token | When issuer is required, verify exact trusted value |
| `exp` | Token expiration time (Unix timestamp) | Do not let token/cache live past expiration |
| `iat` | Issuance time (Unix timestamp) | Do not confuse with expiration time |
| `nbf` (if present) | Earliest time the token becomes valid | Must apply time rules per contract |
| `token_type` (if present) | Token type, e.g., `Bearer` | Do not infer from token type that every audience/scope is valid |

Response for an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 does not equate to a valid token**. It only shows that the endpoint processed the introspection request per protocol; the RS must read `active`. `active: false` can occur because the token expired, was revoked, does not exist, or the AS does not allow disclosing the token as active in the caller's context. Do not guess the exact cause from an inactive response.

Conversely, if the introspection endpoint returns `401` because the **RS's credential** is wrong, that is an error between RS and AS; it does not mean the Client's access token is invalid. The RS must log the system incident safely and not return raw errors containing credentials to the Client.

## 6. From Introspection Result to Access Decision

An RS can apply a denial policy in the following order:

```mermaid
flowchart TD
    A[Nhận request API] --> B{Có Bearer token hợp lệ về cú pháp?}
    B -- Không --> X[401 - yêu cầu token]
    B -- Có --> C[Tra cache hợp lệ hoặc introspect]
    C --> D{Xác minh được metadata tin cậy?}
    D -- Không --> Y[Không cấp quyền, báo lỗi phù hợp]
    D -- Có --> E{active là boolean true?}
    E -- Không --> Z[401 - invalid token]
    E -- Có --> F{Còn hạn và đúng issuer/audience?}
    F -- Không --> Z
    F -- Có --> G{Có scope cần thiết?}
    G -- Không --> W[403 - insufficient scope]
    G -- Có --> H{Được quyền trên đối tượng cụ thể?}
    H -- Không --> V[403 hoặc 404 theo chính sách API]
    H -- Có --> I[Thực hiện nghiệp vụ]
```

Process illustrated with pseudocode:

```text
function authorize_api_request(request, required_scope, resource_id):
    token = parse_bearer_token_from_authorization_header(request)
    if token thiếu hoặc sai cú pháp:
        reject_401_with_bearer_challenge()

    result = get_valid_cache_entry(token)
    if result không có:
        result = call_trusted_introspection_endpoint(token)

    if introspection bị timeout/lỗi mạng/không được xác thực:
        fail_closed_with_operational_error()   # ví dụ HTTP 503

    if result.active is not exactly boolean true:
        reject_401_invalid_token()

    if token quá hạn hoặc metadata bắt buộc bị thiếu:
        reject_401_invalid_token()
    if result.iss không đúng issuer tin cậy theo hợp đồng:
        reject_401_invalid_token()
    if result.aud không chứa định danh API hiện tại:
        reject_401_invalid_token()

    scopes = split_scope_string_into_exact_tokens(result.scope)
    if required_scope not in scopes:
        reject_403_insufficient_scope()

    if not allowed_to_access_record(result, resource_id):
        reject_403_or_404_by_api_policy()

    process_request()
```

This is **pseudocode**, not a complete implementation of a framework. Mandatory constraints (such as `iss`, `aud`, `exp`) must be explicitly defined in the RS–AS contract. If the introspection response lacks a field required by RS policy, **deny**—do not infer "allowed". The RS must also consider Client context, tenant, token type, and sender binding if used by the system.

### Scope Does Not Replace Business Authorization

For `GET /orders/42`, scope `orders.read` indicates the token has permission for the read operation type, yet the RS must still ensure order 42 belongs to the right user, organization, or permission group. A common mistake is checking only `active: true` and scope and returning data for whatever `orderId` the Client requests, causing an object-level access vulnerability.

If `scope` is the string `orders.readonly`, it **does not contain** scope `orders.read`. Use `scope.split(" ")` and match elements exactly after proper whitespace normalization; do not use `scope.includes("orders.read")`.

## 7. Properly Distinguishing HTTP 401, 403, and 503

The response status code to the Client must reflect the **error at the RS**, rather than copying the AS's HTTP status verbatim:

| Scenario | Typically appropriate code returned to Client | Reason |
| --- | --- | --- |
| Client sends no bearer token to RS | **401** with `WWW-Authenticate: Bearer` | Missing credential for the API |
| Introspection succeeds, `active: false` | **401**, possibly `error="invalid_token"` | Invalid token |
| Token expired, wrong issuer/audience, or fails mandatory constraints | **401**, when aligned with API contract | Token not accepted |
| Valid token but missing scope | **403**, possibly `error="insufficient_scope"` | Token lacks permission for the operation |
| Token has sufficient scope but not permitted on the record | **403** or **404** per resource-existence concealment policy | Business permission denied |
| AS timeout/`5xx`, no valid cache | **503** or infrastructure error code per API contract | RS cannot verify the token |
| RS credential rejected by AS at introspection | Infrastructure error at RS; usually **503** to Client | RS misconfiguration or permission issue; not a Client login error |

RFC 6750 describes bearer token usage and the `WWW-Authenticate` header. Example RS token error response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For an active token missing a scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Do not include access token values, RS credentials, full introspection payloads, or sensitive internal reasons in error responses. Separating token errors from outages helps the Client avoid automatically "logging out" batches of users during temporary AS disruptions.

## 8. Caching Introspection: Faster, Yet Slower to Notice Revocation

If every API request triggered a remote introspection call, latency and AS load could spike. An RS typically caches **verified introspection results** for the same token for a bounded duration.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache của RS
    participant A as Authorization Server
    C->>R: Request với opaque token
    R->>K: Tìm metadata theo khóa cache an toàn
    alt Cache hit và còn trong TTL
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc hết hạn
        R->>A: Introspect token
        A-->>R: active và metadata
        R->>K: Cache khi chính sách cho phép
    end
    R->>R: Kiểm tra lại chính sách và quyền trên bản ghi
    R-->>C: Phản hồi theo quyết định
```

### 8.1. Bounding Cache Duration

A simple policy for **positive caching** (`active: true`):

```text
remaining_lifetime = exp - now               # khi AS cung cấp exp
ttl = min(
    maximum_introspection_cache_ttl,
    remaining_lifetime,
    other_security_policy_limits
)

if ttl <= 0:
    reject_or_skip_cache()
else:
    cache_verified_metadata_for(ttl)
```

If `exp` is missing, the RS needs a contract with the AS on session duration and cache conditions: either do not cache or use a very conservative TTL if policy allows. **Do not treat missing `exp` as an infinitely lived token**. For RSs that require `exp`, missing that field is grounds for immediate rejection.

For example, introspection at **10:00:00** returns `active: true`; the RS caches for 30 seconds. The AS revokes the token at **10:00:05**, yet a request at **10:00:12** may still be processed based on the stale cache. When the cache expires at 10:00:30, the RS must look up status again. If revocation is required to take effect at every RS within **at most 10 seconds**, a 30-second cache fails to meet that without invalidation or supplementary mechanisms.

Actual detection time also depends on synchronization across AS/RS instances, distributed lag, and time sources. A 30-second TTL in the example is not a mandatory RFC 7662 configuration.

### 8.2. Cache Keys and Data Safety

The RS must ensure the cache does not mix metadata between:

- Two different token values, even strings sharing a common prefix.
- Two different issuers/Authorization Servers.
- Different tenants, audiences, or RS policies when the same token may be evaluated differently by context.
- Different policy versions or introspection authentications when changes affect metadata query permissions.

If the cache uses the token as a key, protect against the token appearing in logs, debuggers, metrics, or admin UIs. One approach is using an internal fingerprint/HMAC with an appropriate secret key as the cache key; do not use a token hash as **proof of access** or expose fingerprints externally.

### 8.3. Negative Caching and Revocation Synchronization

`active: false` can be cached briefly if policy permits, though it must be distinguished from **network errors or an unavailable AS**. **Do not cache timeouts, HTTP 5xx, or malformed JSON responses as inactive or active** and infer token status.

The AS may emit revocation events for the RS to proactively purge positive cache entries, but this is an **architectural supplement**, requiring authenticity protection, retry delivery, and protection against missed events. An RS that misses an event must still have a ceiling TTL limiting stale state. Do not extend TTLs during an AS outage unless policy explicitly permits it.

## 9. Latency, Throughput, and Load Limits of Introspection

On a cache miss, request processing time typically consists of:

```text
T_request ≈ T_read_bearer
          + T_cache_lookup
          + T_introspection_if_miss
          + T_validate_metadata
          + T_business_authorization
          + T_business_handler
```

Here, `T_introspection_if_miss` includes the network round trip, queuing at the AS, and status check. If RS and AS sit in different regions, network latency can dominate **p95/p99** even when most requests are cached.

To estimate load on the AS:

```text
introspection_requests_per_second
    ≈ api_requests_per_second × (1 − cache_hit_ratio)
```

For example, if the RS handles **10,000 API requests/second** and the cache hit ratio is 95%, the AS receives roughly **500 introspection requests/second**, before counting retries, duplicate concurrent misses, or requests from other RSs. This is an illustrative calculation; cache hits must be measured on real traffic, as many single-use tokens produce very different cache misses than repeated calls with the same token.

Increasing TTL can reduce introspection volume but **widens the stale-state acceptance window after revocation**. Optimization should balance **p99 latency, AS RPS, cache hits, revocation bounds, and availability**, not just average latency.

### Avoiding Cache Stampede

If 100 requests with the same token arrive at the RS right as the cache expires, avoid firing 100 concurrent introspection calls by default. **Single-flight per cache key** can be used so requests matching the same key wait on one in-flight introspection call. With multiple RS instances, consider a shared cache or mechanisms to avoid synchronized misses causing overload. Even when coalescing requests, each API request must still evaluate scope and per-resource authorization individually.

## 10. Error Handling and Resilience: Do Not Allow Through When Unverified

Calling introspection puts the AS and the RS–AS network path on the critical path of cache misses. Consider these cases:

| Case | What should the RS do? | What to observe |
| --- | --- | --- |
| AS returns `200` and `active: true` with complete metadata | Proceed to permission checks | Latency, cache, acceptance rate |
| AS returns `200` and `active: false` | Reject the token | Inactive count, do not expose AS reason |
| AS returns `401` when RS introspects | Do not treat Client token as wrong; handle RS configuration/auth error | Alert on RS credential or permission |
| AS returns `5xx` or times out | Do not grant access without valid cache | Error rate, timeout, retry, availability |
| AS returns schema-invalid JSON or missing `active` | Do not trust response; verification error | Schema/error metrics, integration alert |
| Positive cache unexpired and policy permits | May use cached metadata, verify request permissions | State lag relative to AS |
| Positive cache past TTL and AS still failing | **Do not extend TTL automatically** | 503 and outage alert |

**Fail closed** means the RS grants no access when valid evidence is missing. This **does not mean returning `401 invalid_token` on every timeout**: losing connectivity to the AS is a verification outage and should usually be surfaced as a service error so Clients and operations do not mistake it for "bad login".

Recommended operational measures:

1. **Short, clearly budgeted timeouts** for introspection, suited to API SLA/SLO and actual network conditions.
2. **Reuse TLS connections** via connection pooling; cap connections and concurrent requests.
3. **Limited retries with backoff/jitter** for appropriate transient errors; avoid doubling load while the AS is overloaded.
4. **Circuit breakers/rate limiting** when AS error counts rise; respond deterministically rather than hanging threads indefinitely.
5. **Single-flight and safely TTL-bounded caches** to eliminate redundant calls; define behavior when cache is evicted or a new instance boots.
6. **Redundant and monitored AS**, synchronizing revocation state per security requirements without failing over to an arbitrary issuer/endpoint on error.

Never allow bypassing introspection via an arbitrary "development flag" toggleable in production. If the system must keep serving while the AS is down, the solution must be designed upfront with an approved verification model and security bounds, rather than defaulting to `active=true` on network loss.

## 11. Implementation Pattern: RS Introspection Verification Function

The example below is **JavaScript-style pseudocode**, focusing on secure ordering. The HTTP, cache, and permission-check functions are hypothetical interfaces, not a complete library:

```javascript
async function authorizeOrderRequest(request, orderId) {
  const accessToken = parseBearerToken(request.headers.authorization);
  if (!accessToken) {
    return unauthorized('Bearer');
  }

  // Khóa cache phải tách issuer/RS/tenant khi chính sách yêu cầu.
  const cacheKey = keyedFingerprintForCache({
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_API_AUDIENCE,
    token: accessToken,
  });

  let metadata = introspectionCache.getValid(cacheKey);
  if (!metadata) {
    try {
      // POST form-urlencoded qua TLS đến URL AS cố định.
      // Xác thực RS với AS bằng credential/phương thức đã đăng ký.
      metadata = await introspectWithTimeout(accessToken);
      if (!metadata || typeof metadata.active !== 'boolean') {
        throw new IntrospectionProtocolError();
      }
    } catch (error) {
      // Không biến timeout hoặc lỗi xác thực RS thành token hợp lệ.
      reportIntrospectionFailureWithoutToken(error);
      return serviceUnavailable();
    }

    if (metadata.active === true) {
      // TTL giới hạn theo chính sách và exp khi hiện diện.
      introspectionCache.putIfSafe(cacheKey, metadata);
    }
  }

  if (metadata.active !== true) return invalidToken();
  if (!hasRequiredIssuerAudienceAndLifetime(metadata, {
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_API_AUDIENCE,
  })) return invalidToken();

  const scopes = new Set((metadata.scope ?? '').trim().split(/\s+/));
  if (!scopes.has('orders.read')) {
    return forbiddenInsufficientScope('orders.read');
  }

  // Chính sách dữ liệu phải đánh giá cho từng đơn hàng.
  if (!(await canReadOrder(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }
  return loadOrder(orderId);
}
```

The example intentionally separates `introspectWithTimeout`, `hasRequiredIssuerAudienceAndLifetime`, and caching into distinct functions. In a real implementation, add header and response size limits, redirect prevention, handling of unexpected claim types, RS credential management, sender-constrained tokens if used, telemetry, and cache concurrency testing.

**Do not use `metadata.active || true`, do not assign `active=true` to handle errors**, and do not grant access merely because the cache holds an older record of the token. The cache is valid only when the result is verified and within policy-approved lifetime.

## 12. Common Integration Pitfalls

### Pitfall 1: Calling Introspection with the Token in the URL

```text
SAI: GET /introspect?token=otk_secret...
ĐÚNG: POST /introspect
      Content-Type: application/x-www-form-urlencoded
      token=otk_secret...  # body đã được encode
```

Putting a bearer token in the URL increases the chance of the token appearing in access logs, browser history, proxies, and monitoring systems. RFC 7662 requires POST to the introspection endpoint.

### Pitfall 2: Ignoring the Difference Between `active: false` and AS Outage

```text
SAI:
try introspection()
catch timeout:
    return active_true

ĐÚNG:
try introspection()
catch timeout:
    if cache vẫn còn hạn và chính sách cho phép:
        dùng cache
    else:
        không cấp quyền và trả lỗi phù hợp
```

### Pitfall 3: Trusting Scope via Substring Matching

```text
SAI:  "orders.read" in "orders.readonly"
ĐÚNG: "orders.read" là một phần tử scope riêng biệt
```

### Pitfall 4: Trusting `active: true` Without Checking Audience

A token valid at the AS yet issued for `billing-api` must not be automatically usable at `orders-api`. If metadata per contract requires `aud` and the AS omits it, the RS must deny and report an appropriate configuration/integration error.

### Pitfall 5: Caching Too Long Without Testing Revocation

Raising TTL from 10 seconds to 10 minutes may cut introspection load, yet it also extends how long the RS may fail to notice revoked tokens. Choose TTL according to the revocation budget and measure **end-to-end** after the AS processes revocation.

### Pitfall 6: Taking the Introspection URL from Untrusted Data

A malicious Client can trick the RS into sending tokens and credentials to an attacker's system if the RS follows a URL from headers/bodies. The endpoint must come from **trusted issuer configuration** with TLS verification.

## 13. Monitoring Introspection Without Leaking Secrets

Because introspection sits on the API access path, operations teams need visibility into both correctness and performance:

| Metric/audit | Purpose | What to avoid |
| --- | --- | --- |
| `introspection_requests_total` | Counts total RS queries to AS | Never attach raw tokens to metric labels |
| `introspection_latency_ms` p50/p95/p99 | Finds network/AS bottlenecks slowing APIs | Never log request bodies containing tokens |
| `introspection_cache_hit_ratio` | Evaluates cache effectiveness | Do not optimize security solely for cache hits |
| `introspection_errors_total` by timeout/HTTP/protocol | Separates infrastructure errors from inactive tokens | Do not turn `active:false` into connection errors |
| `token_denials_total` by invalid_token/insufficient_scope/audience/policy | Investigates permission changes or misintegrations | Do not expose personal metadata to Clients |
| `revocation_propagation_delay` | Measures time from AS revoke until RS stops accepting | Do not measure only when AS updates its database |
| `introspection_concurrent_requests` | Detects cache stampedes and retry storms | Do not let AS overload unboundedly on cache misses |

An internal event log can include **request ID**, **issuer ID**, **RS ID**, outcome category, and latency. If correlating multiple sightings of the same token is needed, use a policy-protected fingerprint/HMAC; do not log raw access tokens, refresh tokens, or RS credentials. Limit retention, restrict audit access, and avoid using user values as high-cardinality metric labels.

## 14. Test Scenarios for Introspection Calls

| Scenario | How AS/RS are set up | Expected result |
| --- | --- | --- |
| Valid token, sufficient scope/audience | AS returns `active: true`, valid metadata, subject has data permission | RS allows request for the proper resource |
| Expired or revoked token | AS returns `active: false` | RS returns `401` and serves no data |
| Non-existent token | AS does not recognize token | RS denies without disclosing whether token ever existed |
| Valid token but missing scope | AS returns `active: true` but insufficient scope | RS returns `403` when appropriate |
| Right scope but wrong audience | `aud` contains only another API | RS rejects the token |
| Right scope/audience but no permission on record | RS checks order belongs to another org | RS denies per business policy |
| Introspection returns `200` but missing `active` | JSON breaks contract | Do not grant access; report integration error |
| AS rejects RS credential | Introspection returns `401` or `403` per config | RS does not conflate with bad Client token; raises alert |
| Timeout or `5xx` with no valid cache | Cut AS connectivity | RS fails closed, may return `503` |
| Timeout when cache is unexpired | Simulate AS error, positive cache still within TTL | Use cache only if policy allows |
| Cache expired while AS still failing | TTL exceeded | Do not silently use stale cache |
| Revoked while cache unexpired | AS revokes before `exp` | Measure when each RS blocks token, staying within committed budget |
| Many concurrent requests for same token on cache miss | Generate high concurrency | Single-flight/cache avoids unnecessary fan-out |
| Malicious introspection URL/redirect | Client tries to pass another host | RS still calls only trusted AS, no credential leak |
| Wrong-type metadata or oversized response | AS/mock returns abnormal values | RS denies safely without crashing or allowing through |

Use a **mock AS with controllable states and errors** for contract testing, alongside integration tests against a real AS to verify authentication method, fields, scope/audience, TTL, and revocation. Avoid writing tests that only check "the endpoint was called" without proving the final access decision at the RS.

## 15. Practical Scenario: Order-Reading API During an AS Disruption

Suppose `orders-api` processes 8,000 requests/second; 97% of requests reuse tokens already present in the introspection cache. The RS configures a maximum positive TTL of 15 seconds, while requiring revocations to be detected within an agreed security budget.

- **Normal state:** 97% of requests hit cache; roughly `8.000 × 3% = 240` introspection calls/second reach the AS, before counting retries or duplicate misses.
- **AS latency spikes:** some cache misses wait longer and API p99 climbs. The RS applies timeouts, concurrency caps, latency alerts, and retry-storm suppression.
- **Temporary AS outage:** requests with unexpired positive caches can continue to be evaluated per policy; requests lacking trusted results or with expired caches **must not be allowed through automatically**.
- **Administrator revokes a token:** if the RS still holds an old positive cache, blocking may lag up to TTL or finish sooner if invalidation works. This must be measured and compared against security commitments.
- **AS recovers:** the RS resumes introspection as needed; every instance must avoid using expired cache entries or mixing tenants/issuers.

This example shows **cache optimization cannot be separated from revocation bounds**. Higher cache hit ratios alone do not mean a better system if revoked tokens remain accepted longer than permitted.

## 16. Self-Check Questions

1. Why must an RS using opaque access tokens typically query the AS via introspection, whereas signed JWTs can be verified locally?
2. In `POST /introspect`, what is the difference between the `token` being checked and the credential used to authenticate the RS itself?
3. Is `token_type_hint=access_token` mandatory, and does it guarantee the token is definitely an access token?
4. Why is `HTTP 200` from the introspection endpoint insufficient to allow an API call?
5. When introspection returns `active: true` and `scope=orders.read`, what must the RS check before returning order number 42?
6. If the RS requires `aud` but the AS omits that attribute, how should it be handled?
7. If the AS times out, may the RS treat a token as `active: true` merely because it saw the token valid earlier but the cache TTL has expired?
8. How does a 30-second introspection cache TTL affect token revocation detection time?
9. At 10,000 API requests/second and a 95% cache hit rate, roughly how many introspection requests/second does the AS receive (ignoring retries)?
10. Why is it necessary to distinguish a `401` error from the introspection endpoint from a `401` error returned by the RS to the Client?
11. How can you avoid leaking tokens when logging or tracking introspection error statistics?
12. Which scenarios must be tested to confirm that the RS fails closed when the AS loses connectivity?

**Key Takeaways:** Calling introspection is the operation where **the Resource Server sends an opaque access token to the Authorization Server via a trusted, protected endpoint** to receive the `active` status and verification metadata. The RS must verify the **correct issuer, audience, scope, lifetime, and specific-resource permissions**, while distinguishing an **inactive token** from an **unreachable AS**. Caching lowers latency and load but must be bounded by token lifetime and revocation budgets; when valid evidence is lacking, the RS must **fail closed safely**.
