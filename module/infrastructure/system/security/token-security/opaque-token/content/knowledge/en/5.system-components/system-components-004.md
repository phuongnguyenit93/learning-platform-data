# Introspection Endpoint

In an OAuth 2.0 system using **opaque access tokens**, the **introspection endpoint** is an interface provided by the **Authorization Server (AS)** so an authorized party, typically a **Resource Server (RS)**, can check whether a token is currently active and read appropriate metadata to make an authorization decision. This mechanism is described in **RFC 7662 — OAuth 2.0 Token Introspection**.

This is a critical component of token authentication architecture: the endpoint's availability directly affects APIs, the freshness of token state determines how quickly revocations are detected, and how metadata is disclosed affects the security of subjects, scopes, and audiences. This lesson belongs to the **System Components** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, helping you understand how RSes verify opaque access tokens, compare them with JWTs, and design lifetime, revocation, caching, and safe error handling.

> **Key point:** Introspection is **querying token state and attributes from a trusted source**, not “decoding an opaque token.” An `active: true` result is a condition to continue evaluating permissions, not a permit to access every resource.

## 1. Where Does the Endpoint Sit in the OAuth 2.0 Model?

Suppose a client wants to access order data at the Orders API:

- The **Client** holds an access token obtained through an appropriate OAuth 2.0 flow and sends it in `Authorization: Bearer ...`.
- The **Resource Server** receives the request, determines what permissions the operation needs, and checks the token.
- The **Authorization Server** manages token state, metadata, and the introspection endpoint.
- The **Introspection endpoint** receives the token from an authenticated RS, looks up and evaluates its state, and returns information the RS is permitted to know.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server (Orders API)
    participant I as AS - Introspection endpoint
    participant S as Kho trạng thái token
    C->>R: GET /orders/42 + Bearer token
    R->>R: Tra cache token hợp lệ
    opt Không có cache còn hạn
        R->>I: POST /introspect + token + xác thực RS
        I->>I: Xác thực và cấp quyền bên hỏi
        I->>S: Tra cứu trạng thái và metadata
        S-->>I: Dữ liệu token
        I-->>R: active + metadata được phép công bố
    end
    R->>R: Kiểm tra active, issuer, audience, scope
    R->>R: Kiểm tra quyền trên đơn hàng 42
    R-->>C: Dữ liệu hoặc lỗi truy cập
```

**The Client does not need to query introspection directly to access the API.** The important flow is backend-to-backend communication between the RS and AS. Even if the endpoint is exposed on the network, it must still be protected by authentication and authorization of the caller; arbitrary token-checking capability must not be opened to every application.

### How Does the Introspection Endpoint Differ from Other OAuth Endpoints?

| Endpoint | Primary Function | Result |
|---|---|---|
| Authorization endpoint | Coordinates the interactive authorization step when required by the flow | Authorization code or flow outcome |
| Token endpoint | Issues access tokens and related tokens according to the grant | Token response |
| **Introspection endpoint** | Queries whether a token is still active and what metadata may be read | `active` and disclosed fields |
| Revocation endpoint (RFC 7009) | Accepts requests to invalidate tokens according to policy | Revocation request processing status |

Introspection **does not revoke tokens itself**; revocation commands and state-checking commands serve different purposes. The AS can implement these endpoints within the same service or separate the infrastructure.

## 2. Introspection Request Contract per RFC 7662

An illustrative request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_k8M4rW2jP7x...&token_type_hint=access_token
```

Where:

| Component | Role |
|---|---|
| `POST` | Method for querying token state |
| `/oauth2/introspect` | Example path; the actual URL is published or configured by the AS, and the RFC does not require a fixed path name |
| `Content-Type: application/x-www-form-urlencoded` | Encoding format of the request body |
| `token` | **Required**: the token the caller asks the AS to inspect |
| `token_type_hint` | **Optional**: hint about the token type, such as `access_token`; does not prove validity |
| `Authorization: Basic ...` | One option for authenticating the RS to the AS; can be replaced with mTLS, private-key JWT, or another supported method |

**Always use TLS** for introspection. Tokens and RS credentials must not be logged in URLs, access logs, or error reports. If a client uses a wrong `token_type_hint`, the AS may use the hint to optimize lookup but must not treat the hint as proof of a valid token.

Do not configure the introspection URL from user-supplied API data, such as reading from unverified claims or request headers. The RS must choose the **trusted AS endpoint** based on securely determined configuration/tenant, preventing SSRF and sending tokens to unintended servers.

### Authenticating and Authorizing the Caller

The AS needs to know **which RS is introspecting**. Options depend on design:

- **HTTP Basic with client ID and secret:** simple if the secret is protected, with a clear lifecycle and rotation.
- **Mutual TLS:** the RS uses a client certificate trusted by the AS; requires managing private keys, certificates, and replacement timing.
- **Private-key JWT client authentication:** the RS sends a client assertion signed with a private key; must verify audience, expiration, and replay protection.
- **Equivalent internal mechanism:** appropriate only if authentication, authorization, and transport protection are complete.

**Successful authentication does not guarantee permission to look up every token.** The AS can restrict introspection permissions by RS, audience, token type, issuer, or tenant. An RS serving the Orders API should not be allowed to arbitrarily read information about tokens intended only for the Billing API.

## 3. Response: What Does `active` Mean?

RFC 7662 defines a JSON response object containing a **boolean** **`active`** field. Example of an active token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "storefront-web",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000,
  "iat": 1924988400
}
```

This is an **illustrative example**, not a mandatory set of fields for every AS. In RFC 7662, `active` is the core field; other fields are disclosed based on token type, the AS–RS contract, and metadata visibility policies.

| Field | Meaning | Notes for RS |
|---|---|---|
| `active` | Whether the token is active in the context evaluated by the AS | Accept only **boolean true**, do not loosely coerce types |
| `scope` | Granted scopes, typically a space-separated string | Split into individual scopes, match exact |
| `client_id` | OAuth client issued the token | Useful for client credentials and application policies |
| `sub` | Subject associated with the token, if any | Do not assume it is always an end user |
| `aud` | One audience or a list of audiences the token is intended for | Compare against the target API the RS is protecting |
| `iss` | Issuer identifier | Cross-check if required by the contract, separate trust domains |
| `exp` | Expiration time | Unix timestamp in **seconds** |
| `iat` | Issuance time | Does not replace `exp` |
| `nbf` | Time before which it must not be used | If present, apply time check |
| `token_type` | Token type, e.g., `Bearer` | Check according to usage context |
| `jti` | Token identifier if provided by the AS | Can support safe monitoring/tracing |
| `username` | Username if disclosed | Sensitive information, do not grant permissions by name alone |

If the AS returns:

```json
{
  "active": false
}
```

then the RS **must reject the token**. The AS may return this because the token does not exist, has expired, was revoked, or cannot be confirmed active in the inspection context. A minimal response helps avoid disclosing token status or details to callers without permission to know.

### Values That Must Not Be Treated as `active: true`

```json
{"active": "true"}
```

```json
{"active": 1}
```

```json
{"status": "valid"}
```

They do not satisfy the required `active` data type. The RS should use a JSON parser and **strict schema validation**; do not allow it because of the string “true” or a custom field with a similar meaning.

If the AS does not provide fields the RS **needs** to decide permissions (e.g., audience, scope), the RS must rely on an equivalent mechanism verified per contract or **deny access**. Do not infer permissions from the presence of `active: true`.

## 4. Processing Flow Inside the Authorization Server

The introspection endpoint typically has two separate security decisions: **is the caller authorized to view the information?** and **is the token still active?**

```mermaid
flowchart TD
    A["POST /introspect qua TLS"] --> B{"Bên hỏi đã xác thực?"}
    B -- Không --> X["Từ chối request: 401"]
    B -- Có --> C{"Được quyền introspect?"}
    C -- Không --> Y["Từ chối/ẩn thông tin theo chính sách"]
    C -- Có --> D["Tra cứu token an toàn"]
    D --> E{"Token hoạt động và được phép công bố?"}
    E -- Không --> F["200 và active: false"]
    E -- Có --> G["Chọn metadata caller được phép biết"]
    G --> H["200 và active: true cùng metadata"]
```

Responsibilities of the AS include:

1. **Authenticate the caller**, checking credentials, certificates, or assertions.
2. **Authorize introspection** by RS, tenant, token type, and relevant policies.
3. **Look up the token** in the state store or internal verification mechanism.
4. **Evaluate status:** validly issued, unexpired, unrevoked, meeting time conditions and AS policies.
5. **Minimize response information:** return only metadata the caller is permitted to know and the RS actually needs.
6. **Operational logging:** response time, outcome, error class, correlation ID; do not log raw bearer tokens.

### AS-Side Pseudocode

```text
introspect(request):
    verify_tls_and_method(request)

    caller = authenticate_caller(request)
    if caller == INVALID:
        return HTTP_401

    if not caller.can_introspect:
        return HTTP_403_OR_CONFIGURED_DENIAL

    token = required_form_parameter(request, "token")
    hint = optional_form_parameter(request, "token_type_hint")

    record = secure_lookup(token, hint)

    if record == NOT_FOUND:
        return HTTP_200_JSON({"active": false})

    if not caller_may_learn_status(caller, record):
        return HTTP_200_JSON({"active": false})

    if record.is_revoked or record.is_expired or not record.usable_now:
        return HTTP_200_JSON({"active": false})

    metadata = allowed_metadata_for_caller(caller, record)
    return HTTP_200_JSON({"active": true, ...metadata})
```

This template only describes the **design flow**. How errors are returned when a caller lacks permission to view a token must follow AS policy and avoid turning the endpoint into a token enumeration tool. Depending on architecture, status may also depend on audience or resource rules.

### Secure Token Storage

An opaque token can be an **unpredictable handle**, generated by a secure random number generator with sufficiently high entropy. The AS can store a **one-way fingerprint** such as an HMAC of the token as the lookup key, along with a record containing `client_id`, `sub`, `scope`, `aud`, `exp`, and a revocation flag. This reduces impact if lookup data is read without authorization, but does not replace protecting tokens in requests, application memory, and logs.

Do not use sequential IDs, emails, or public values as bearer tokens; also do not put raw tokens into metrics or traces.

## 5. What Must the Resource Server Do with the Response?

With opaque tokens, the RS cannot infer claims from the string itself. Introspection brings information from the AS, but **the AS and RS have different responsibilities**:

- The **AS** returns token status and permitted metadata.
- The **RS** verifies the token matches the **current API and action**, then enforces resource authorization.

A pipeline at the Orders API:

```text
handle_get_order(request, order_id):
    token = extract_bearer_token(request)

    if token missing or malformed:
        return HTTP_401

    result = read_introspection_cache(token, trusted_as, rs_context)

    if result missing:
        result = introspect_with_authenticated_as(token)

    if result.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(result)
    require_expected_audience(result.aud, "https://api.example.com/orders")
    require_time_constraints(result.exp, result.nbf)

    scopes = parse_space_delimited_scope(result.scope)
    if "orders:read" not in scopes:
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_principal(result.sub, result.client_id)
    order = load_order(order_id)

    if not may_read(principal, order):
        return HTTP_403_OR_404_BY_POLICY

    return HTTP_200_WITH_ORDER
```

Checks to understand clearly:

**Issuer and tenant:** a token coming from another AS or another tenant must not be accepted merely because it looks like a valid token. If there are multiple ASes, the AS selection configuration must be trusted and not arbitrarily controlled by the client.

**Audience:** a token for the Billing API must not be used at the Orders API. `aud` may be a string or an array depending on what the AS publishes. The RS checks the target audience per contract.

**Scope:** `scope = "orders:read orders:write"` denotes two scopes. Do not check using substring matching; `orders:read` is not equivalent to `orders:read-all`. Modification or deletion endpoints require their own appropriate scopes.

**Business permissions:** having `orders:read` does not mean permission to read someone else's order. The RS must check ACLs, ownership, organizational relationships, object state, and relevant access policies.

**Client credentials:** a token issued to an application does not necessarily have an end user's `sub`. The RS needs the right principal model according to the grant and metadata provided by the AS.

## 6. Distinguishing Token Status from Verification Errors

A common mistake is treating every “unsuccessful” introspection outcome as an invalid token, or conversely letting requests pass when the AS fails to preserve uptime. They must be classified:

| Situation | Interpretation | RS Action |
|---|---|---|
| HTTP `200` + `active: true` | Token is active per the AS | Continue checking issuer/tenant, audience, scope, time, business permissions |
| HTTP `200` + `active: false` | Token is inactive in the inspection context | Reject token, typically HTTP 401 to the client |
| HTTP `401` from AS | RS authentication to the AS is invalid | Do not grant access; fix credentials/configuration |
| HTTP `403` from AS | RS lacks introspection permission | Do not grant access; fix permissions/configuration |
| HTTP `429` if endpoint applies it | Query rate limit exceeded | Controlled retry/load shedding; do not allow automatically |
| HTTP `5xx`, timeout, TLS error | No fresh trusted verification result | Fail closed if no unexpired cache exists |
| HTTP `200` but malformed JSON/schema | Response violates contract | Do not grant access; report verification error |

**HTTP 200 from introspection does not mean the token is valid.** The `active` field decides the status. Meanwhile, an HTTP 401 due to **the RS authenticating improperly to the AS** does not prove the user's bearer token has expired; that is a dependency or configuration error.

At the API, an invalid token typically results in **401 Unauthorized** with `WWW-Authenticate: Bearer` per RFC 6750; a valid token lacking scope typically results in **403 Forbidden** with `insufficient_scope`. When introspection is unavailable and the RS has no unexpired verification evidence, the API can return **503 Service Unavailable**; do not return data on its own.

Example insufficient-scope response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Do not disclose tokens, RS credentials, or subject data in public errors.

## 7. Caching Introspection Results

If an RS calls introspection on every API request, the AS sits directly on the processing path of each request. **Caching introspection results** can reduce latency and load, but creates a window during which the RS uses **stale state**.

Suppose:

```text
10:00:00  RS introspect -> active: true
10:00:00  RS cache kết quả trong 60 giây
10:00:10  AS thu hồi token
10:00:25  RS nhận request: cache còn hạn, có thể vẫn chấp nhận token
10:01:00  Cache hết TTL
10:01:01  RS introspect lại: active: false, từ chối
```

Even though the AS revoked at 10:00:10, the RS could continue accepting the token for nearly **50 seconds** if there is no invalidation event and no other limiting factor. Thus an “instant revocation system” cannot rely merely on using opaque tokens.

### Important Caching Rules

- **Bounded positive TTL:** if `exp` is known, do not cache `active: true` state past the token's lifetime. For example `TTL = max(0, min(TTL_policy, exp - now))`, adjusted for clock skew and business requirements.
- **Missing expiration:** a short contract-defined TTL or no caching is needed, avoiding indefinite active state persistence.
- **Context-aware keys:** isolate AS/issuer, tenant, RS, and conditions that can affect introspection. Do not share token metadata across wrong audiences or tenants.
- **Sensitive data:** protect the cache, use an appropriate HMAC/fingerprint as the key when needed, and do not write raw tokens to logs.
- **Cautious negative caching:** `active: false` can be cached very briefly per policy; **do not cache timeouts/5xx/auth failures as negative tokens**.
- **Do not silently extend cache on AS failure:** using metadata past TTL is a separate risk-acceptance decision and should not be enabled by default for sensitive operations.
- **Separate token cache and ACL:** permissions on an order can change independently of `active` and `scope`; the RS still checks business permissions for the current request.
- **HTTP cache policy:** when the AS sends a `Cache-Control: no-store` directive, do not ignore it just to increase cache hits; application caching must adhere to contracts and security policy.

If revocation needs to be detected within seconds, consider more frequent introspection, low cache TTLs, reliable invalidation events, or re-checking at sensitive actions. **Actual revocation latency must be measured**, including state synchronization time at the AS and remaining RS cache time.

## 8. Fault Tolerance When the Endpoint Is Unavailable

DNS errors, TLS errors, timeouts, AS overload, or expired credentials can prevent introspection from returning metadata. With opaque tokens, **cache miss + AS failure** typically means the RS cannot verify the request yet.

```mermaid
flowchart TD
    A["RS nhận opaque token"] --> B{"Có cache hợp lệ?"}
    B -- Có --> C["Sử dụng metadata còn hạn"]
    B -- Không --> D["POST introspection qua TLS"]
    D --> E{"Phản hồi?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "Timeout/5xx/schema lỗi" --> G["Không cấp quyền; trả lỗi dịch vụ"]
    C --> H["Kiểm tra audience, scope, thời hạn, ACL"]
    H --> I["Cho phép hoặc từ chối theo quyền"]
```

Operational design measures:

1. **Timeouts aligned with the API's latency budget**; do not wait indefinitely on the AS.
2. **Bounded retries and backoff**, avoiding a query storm when the AS is degraded.
3. **Connection pooling, keep-alive**, multiple AS instances, and redundant connection routes.
4. **Circuit breaker / bulkhead** to keep one failing dependency from consuming all RS resources.
5. **Rate limit** requests containing random tokens to avoid flooding the AS with queries.
6. **Monitor by RS, tenant, and error class** to distinguish system errors from genuinely invalid tokens.
7. **Fail closed when valid evidence is missing**; if choosing stale cache, there must be a concrete policy, clear limits, and no arbitrary use.

If the RS must verify tokens **offline** for extended periods, a **locally verified JWT access token** architecture may be more suitable. JWTs still require verifying signature, issuer, audience, expiration, scope, and resource permissions; local signature verification does not automatically detect revocation before `exp`.

## 9. Specific Security Threats

The introspection endpoint handles **bearer tokens and authorization information**, so it must be treated as a high-criticality security API.

| Threat | Manifestation | Mitigation |
|---|---|---|
| Token probing | Sending many random strings to discover live tokens | High-entropy tokens, caller authentication, rate limits, monitoring |
| Metadata leakage | Caller reads `sub`, `scope`, `client_id` of tokens outside its authority | Introspection authorization, response filtering, minimal data return |
| RS credential leakage | Attacker can impersonate the RS to query the endpoint | Secret manager, secure private keys, rotation, revocation |
| Raw token leakage | Token headers/bodies enter access logs, tracing, APM | Redact, do not store raw tokens, limit retention |
| Issuer/tenant confusion | Token from one trust domain used in another | Trusted AS and audience config, cache isolation |
| SSRF | Caller controls the URL the RS uses for introspection | Disallow URLs from untrusted input, pin endpoints |
| Revoked token still accepted | RS trusts stale active cache | TTL, invalidation, bounded stale state |
| AS overload attack | Sending junk tokens to trigger mass introspection | Rate limits, breakers, concurrency limits, sizing |
| Bearer token replay | Stolen token is tried before expiration | TLS, token protection, reasonable lifetimes, consider sender constraints |

**Opaque does not inherently prevent replay.** If an attacker has an active bearer token, they can attempt to use it. For stronger prevention needs, **sender-constrained access tokens** (such as mTLS-bound or DPoP-bound tokens when supported by the system) can be applied. This measure is independent of whether the token is opaque or JWT.

### Minimizing Metadata

Even when an RS is authorized to introspect, the AS should return only the **minimum necessary metadata**. For example, the Orders API might need `active`, `aud`, `scope`, `client_id`, and `sub`, without needing email or internal groups that do not serve authorization. Minimizing metadata reduces impact if an RS or introspection credential is compromised.

### Synchronized State in a Distributed AS

If the AS spans multiple regions, a token revoked in region A may not yet be updated immediately in region B. Actual revocation detection time depends on **write and sync latency at the AS, how introspection reads state, RS cache TTL, and invalidation mechanisms**. Do not claim “revocation within at most 5 seconds” solely based on a 5-second TTL if AS synchronization is slower.

## 10. Sample Architecture with Two Resource Servers

Suppose an organization uses an Identity Service issuing opaque access tokens for two APIs:

| Resource Server | Accepted Audience | Read Scope |
|---|---|---|
| Orders API | `https://api.example.com/orders` | `orders:read` |
| Billing API | `https://api.example.com/billing` | `invoices:read` |

The AS provides the endpoint `https://auth.example.com/oauth2/introspect`. The two APIs have **separate introspection credentials** so the AS can authenticate them and restrict queried metadata.

A token issued for Orders API:

```text
token: opq_k8M4rW2jP7x...
audience: https://api.example.com/orders
scope: orders:read
subject: user-123
active: true
```

Orders API calls introspection and receives:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Orders API can allow `GET /orders/42` **if** user-123 has permission to view order 42. However, Billing API **must reject** this token because the audience does not permit Billing API and it lacks `invoices:read`, even if the AS returns `active: true`. Per policy, the AS can also return `active: false` or restrict metadata for Billing API if the token lies outside that API's introspection authority.

### Illustrative Resource Server Configuration

```yaml
resource_server:
  trusted_issuer: "https://auth.example.com"
  introspection_endpoint: "https://auth.example.com/oauth2/introspect"
  expected_audience: "https://api.example.com/orders"
  introspection_auth_method: client_secret_basic
  introspection_client_id: "<from-secret-manager>"
  introspection_client_secret: "<from-secret-manager>"
  request_timeout_ms: 400
  positive_cache_max_ttl_seconds: 15
  fail_closed_when_unverified: true
  endpoint_scopes:
    read_order: "orders:read"
    update_order: "orders:write"
```

This is **pseudoconfig**, not the standard syntax of a framework. The values 400 ms and 15 seconds are **hypothetical** to illustrate how configuration works, not mandatory thresholds of OAuth 2.0. Real measurements must be taken before applying, and secrets must not be stored directly in source code or shared configuration.

## 11. Operating and Monitoring the Introspection Endpoint

Minimum metric set to detect incidents and evaluate design:

| Metric | Question Answered |
|---|---|
| `introspection_requests_per_second` | How many queries from RSes is the AS processing? |
| `introspection_latency_p50/p95/p99` | How much does token checking affect API latency? |
| `introspection_http_401_403` | Does an RS have wrong credentials or query permissions? |
| `introspection_http_429_5xx_timeout` | Is the AS overloaded, failing, or experiencing unstable connectivity? |
| `active_false_ratio` | Is there an unusual spike in inactive tokens or junk tokens? |
| `rs_introspection_cache_hit_ratio` | How much load is caching offloading from the AS? |
| `revocation_detection_delay` | After a revocation command, how long until the RS actually rejects the token? |
| Traffic broken down by RS/tenant | Is a particular caller misbehaving or generating abnormal load? |

Do not put **raw tokens** in metric labels, trace baggage, or logs. Use correlation IDs and safely generated fingerprints when correlating events, while restricting viewing permissions and retention periods. When changing endpoints, rotating secrets/certificates, or changing response schemas, have a rollout plan to avoid causing multiple RSes to lose verification capability simultaneously.

### Capacity Planning

A rough estimate is:

```text
introspection_RPS ≈ protected_API_RPS × cache_miss_ratio
                    + các yêu cầu kiểm tra lại đặc biệt
```

Estimates must be measured in practice because each RS, token, and TTL expiration time affects cache hits. It is also advisable to test **cache stampede** scenarios (multiple requests missing simultaneously for the same token), retries when the AS is slow, and peak traffic. Request coalescing solutions must respect the issuer/tenant/audience context and not reuse information outside its scope.

## 12. Introspection Contract Test Matrix

| Case | Expected Result |
|---|---|
| Valid token, RS authorized to query | JSON `active: true` with metadata matching contract; RS continues permission checks |
| Nonexistent token | `active: false`, no internal info disclosed |
| Expired token | `active: false` once AS records expiration |
| Revoked token | `active: false` on new introspection after state is updated |
| Wrong introspection credentials | AS rejects caller; RS does not grant access |
| Caller unauthorized to read token | No unauthorized status/metadata leaked |
| HTTP 200 but `active` is a string | RS treats as invalid schema, does not grant access |
| Response missing required `aud` | RS does not automatically allow; handle per trust contract |
| Token has right scope but wrong audience | RS rejects |
| Token has right audience but lacks scope | RS rejects |
| Valid token but user is not allowed to view resource | RS rejects per business permissions |
| AS timeout, cache miss | Fail closed, report appropriate service error |
| AS timeout, unexpired cache | Handle per cache policy and continue permission checks |
| Revoked mid-TTL | Measure lag until RS stops accepting the token |
| Two tenants/issuers | No cross-acceptance of tokens or cross-caching |
| Flood of fake token requests | Rate limits, breakers, and monitoring operate |

Tests must measure the **end-to-end system**, not just endpoint unit tests. For example, revocation testing must check both AS state write time, AS region sync time, and the TTL of each RS.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “Introspection is used to decode opaque tokens.” | Introspection **looks up and evaluates state** from a trusted source; tokens do not have to contain decodable metadata |
| “HTTP 200 means the token is valid.” | HTTP 200 can contain `active: false`; the body must be checked |
| “`active: true` is enough for access.” | Audience, scope, and permissions on the specific resource must be checked |
| “Anyone with a token may call the introspection endpoint.” | Callers need authentication and authorization; metadata must be restricted |
| “AS timeout means the token is invalid.” | Timeout is a verification error; not proof the token was revoked |
| “Opaque revokes instantaneously.” | RS cache and AS synchronization can introduce latency |
| “Introspection cache is a business-permission cache.” | Record-level permissions are an independent policy that can change while a token is still valid |
| “JWTs cannot use introspection.” | JWT access tokens can still be introspected depending on design; JWT does not mean offline checking is mandatory |
| “Since opaque cannot be read, token leakage is not a concern.” | An exposed bearer token can still be used for access while valid |

## 14. Self-Check Questions

**1. The RS calls introspection and receives HTTP 200, body `{"active": false}`. May the client be allowed to retrieve data?**

No. HTTP 200 only shows the introspection request was processed; `active: false` means the token is not active in the evaluated context.

**2. The endpoint returns `{"active": true, "scope": "orders:read"}` without `aud`, while the Orders API requires an audience. Can it be allowed?**

Do not allow by default. The RS needs evidence of the audience per the trust contract; if absent, it must reject or handle the verification error per policy.

**3. A token is revoked by the AS at 14:00:10; the RS cached `active: true` from 14:00:00 for 90 seconds. Is immediate rejection guaranteed?**

No. The RS can use the cached status until around 14:01:30 unless there is invalidation or another time constraint. TTL must fit the revocation detection target.

**4. The AS returns HTTP 401 to the RS because the RS entered a wrong introspection secret. Does that prove the user's access token expired?**

No. That is an authentication error between the RS and AS. The RS must not grant access, needs monitoring and configuration repair; this is not an `active: false` result.

**5. The same AS issues a token for Orders API; Billing API introspects and receives `active: true`. Can Billing API accept it immediately?**

No. Billing API must still verify the token is intended for the right audience, has the required scope, and is permitted for the specific resource.

## Key Takeaways

**The introspection endpoint is the authoritative token status verification component** in an OAuth 2.0 architecture with opaque access tokens. The endpoint must authenticate and authorize callers, protect tokens and metadata, and return `active` clearly; the Resource Server must fully check issuer/tenant, audience, scope, time, and business permissions. **Cache TTL, revocation, timeouts, and fail-closed behavior** determine the practical limits between performance, availability, and security of the system.

**References:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
