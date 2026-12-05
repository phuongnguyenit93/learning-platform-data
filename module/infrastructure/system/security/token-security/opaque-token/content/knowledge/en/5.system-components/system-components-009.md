# Resource API

> **Chapter:** System Components  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Lesson objective:** Understand the role of the **Resource API** in an OAuth 2.0 architecture using **opaque access tokens**; master the process by which a Resource Server verifies tokens via introspection, checks scope, audience, expiration, and resource access permissions; and safely implement caching, revocation handling, and infrastructure error handling.

## 1. What Is a Resource API?

A **Resource API** is a collection of endpoints that expose or modify protected resources, such as:

- **GET /orders**: read a list of orders within the scope the user is permitted to access.
- **GET /orders/{id}**: read a specific order.
- **POST /orders**: create an order.
- **POST /payments**: execute a payment operation.
- **PATCH /users/{id}/profile**: update a user profile according to policy.

In OAuth 2.0, the component operating these endpoints acts as the **Resource Server (RS)**. The RS receives an access token issued by the **Authorization Server (AS)** through the Client, verifies that the token is permitted for use at the API, and only then applies business rules.

**Resource API and Resource Server are related but not entirely synonymous:** Resource API refers to the HTTP interface and exposed resources; Resource Server is the system responsible for protecting and serving those resources. One RS may contain multiple Resource APIs. An API may run behind an API Gateway, service mesh, and multiple backends; verification duties can be distributed, yet resource protection must be maintained across all trust boundaries.

E-commerce system example:

| Component | Role |
|---|---|
| **order-web** | OAuth Client that obtains valid tokens and calls the API |
| **Authorization Server** | Issues, manages, and verifies token state |
| **orders-api** | Resource API managing orders; requires scopes **orders:read**, **orders:write** per operation |
| **payments-api** | Resource API processing payments; separate audience and scopes |
| **Introspection endpoint** | Interface provided by the AS for the RS to verify opaque tokens and receive trusted metadata |
| **Order store** | Business data protected by orders-api |

**Core principle:** A valid token does not automatically permit every operation. The Resource API must verify that the token **is intended for that exact API**, has the **appropriate scope**, and that the subject actually has **permissions on the specific resource**.

## 2. Where Does the Resource API Sit in OAuth 2.0 Architecture?

~~~mermaid
flowchart LR
    U["Người dùng / tác nhân"] --> C["OAuth Client"]
    C -->|"Yêu cầu quyền và nhận token"| A["Authorization Server"]
    C -->|"Authorization: Bearer opaque-token"| R["Resource API (Resource Server)"]
    R -->|"Introspection khi cache miss"| A
    A -->|"active + metadata"| R
    R -->|"Đọc/ghi khi đủ quyền"| D[("Dữ liệu nghiệp vụ")]
    R -->|"HTTP response"| C
~~~

The diagram shows that **token issuance** and **resource access** are two distinct flows:

1. The Client obtains an access token from the AS via an allowed grant.
2. The Client sends the access token when calling the Resource API.
3. The Resource API verifies the token before serving the request.
4. The Resource API enforces specific authorization policies for the endpoint and data object.
5. When permitted, the Resource API reads/writes data and responds to the Client.

The Resource API **is not the token endpoint**. When an access token expires, the Client typically needs to contact the AS to request a new token using an appropriate grant or refresh token; the Resource API **does not self-issue**, **does not self-renew**, and **does not accept a refresh token as an access token**.

In small systems, the AS and RS may be deployed within the same application; in large systems, they are usually separate services. The roles and trust boundaries remain the same.

## 3. Why Can the Resource API Not Understand Opaque Tokens Directly?

An **opaque access token** is a value whose internal structure the RS must not rely upon to infer identity, lifetime, or permissions. For example:

~~~text
Authorization: Bearer t8Mf9qQ2sL7dX4kP1wN5vA6z
~~~

From the string above, **orders-api does not know**:

- Which trusted AS issued the token.
- Whether the token is still valid or has expired.
- Whether the token has been revoked.
- Whether the token is usable for **orders-api** or only intended for **payments-api**.
- Whether the token has scope **orders:read** or **orders:write**.
- Which subject is bound to the token, or which Client received the token.

In the common model, the Resource API needs to contact the AS via **token introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), or use a state store equivalently authorized and protected by the AS.

This differs from digitally signed JWT access tokens (JWS): the RS can verify signatures and claims locally if it has trusted keys and configuration. With opaque tokens, direct verification from the string is unavailable under the usage contract.

**Opaque does not mean a single byte format.** It can be a random string, a reference code, or a proprietary AS representation. The Resource API must not use tricks like counting dots to guess the token type and choose a verification path outside trusted configuration.

## 4. Key Security Responsibilities of the Resource API

The Resource API needs to perform multiple independent checks:

| Verification Layer | Question the API Must Answer | Example |
|---|---|---|
| **Token authentication** | Is the token confirmed active by a trusted source? | Introspection returns **active = true** |
| **Issuing source** | Is the token processed under the AS/issuer configured for the API? | Trust only **https://auth.example.vn** |
| **Audience** | Was the token issued for use at this API? | **aud** contains **orders-api** |
| **Lifetime** | Has the token expired or not yet become valid? | **exp** is still in the future |
| **Scope** | Does the token have the OAuth permission for this operation? | **orders:read** for GET |
| **Business permissions** | May the subject access this object? | **user-42** has permission to read order 123 |
| **Tenant boundary** | Does the data belong to a tenant the subject is allowed to access? | Do not read orders of another tenant |
| **Additional conditions** | Does the operation require MFA, order status, or limits? | Payments exceeding limits are rejected |

**Authentication** and **authorization** are not the same thing. Knowing the token is bound to **user-42** does not prove user-42 is allowed to view any order. Scopes typically limit the type of action granted to the token; permissions on a data object remain decided by application policy.

An API can use multiple layers:

- **Middleware** verifies the token and builds the security context.
- **Endpoint policy** checks scope/audience matching the operation.
- **Domain service** checks ownership, tenant, object state, or roles.
- **Data-access layer** ensures queries are always constrained by tenant or principal when appropriate.

Missing checks at any essential layer can lead to vulnerabilities like **Broken Object Level Authorization (BOLA)** even when the token is completely valid.

## 5. How Does a Request Flow Through the Resource API?

For example, **order-web** calls:

~~~http
GET /orders/ord_123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer t8Mf9qQ2sL7dX4kP1wN5vA6z
Accept: application/json
~~~

A tight processing flow can be:

1. **Extract the token safely.** The RS reads the token from the **Authorization: Bearer** header; never place the token into logs, URLs, or error messages.
2. **Determine the trusted verification path.** The RS uses API configuration to select the AS and introspection endpoint; never use a URL arbitrarily supplied by the Client.
3. **Look up the metadata cache.** If a verified introspection result exists for the exact token and context, within cache TTL and not exceeding token lifetime, the RS may reuse it.
4. **Introspect when needed.** On a cache miss, the RS calls the AS over TLS using Resource Server authentication credentials.
5. **Check status.** Proceed only when **active** is strictly Boolean **true**; if **exp** is present, it must not be expired.
6. **Check audience.** The token must be issued for **orders-api** per trust policy.
7. **Check scope.** GET requires **orders:read**; reject if missing.
8. **Check object permissions.** Return order **ord_123** only when the subject is permitted to read it.
9. **Execute business logic.** The API returns data or an appropriate error, without returning sensitive token metadata to the Client.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api
    participant K as Cache introspection
    participant A as Authorization Server
    participant D as Kho đơn hàng

    C->>R: GET /orders/ord_123 + Bearer opaque token
    R->>K: Tìm metadata đúng token và ngữ cảnh
    alt Cache hit còn hiệu lực
        K-->>R: active, aud, scope, exp...
    else Cache miss hoặc entry hết hạn
        R->>A: POST /introspect, RS được xác thực
        alt AS trả kết quả đáng tin cậy
            A-->>R: active và metadata
            R->>K: Lưu có TTL giới hạn
        else AS lỗi/timeout
            A--xR: Không thể xác minh
            R-->>C: 503 hoặc lỗi hạ tầng phù hợp
        end
    end
    opt Có metadata đã xác minh
        R->>R: active, exp, aud, scope
        alt Token không hợp lệ
            R-->>C: 401
        else Thiếu scope
            R-->>C: 403
        else Token hợp lệ và đủ scope
            R->>D: Kiểm tra tenant và quyền trên ord_123
            alt Được phép
                D-->>R: Dữ liệu đơn hàng
                R-->>C: 200 + nội dung được phép
            else Không được phép
                D-->>R: Từ chối
                R-->>C: 403/404 theo chính sách
            end
        end
    end
~~~

The diagram shows the logical flow; caching and permission checks may reside in different physical components. Regardless of deployment, **no step may grant access merely because the token has a valid shape or is present in the request**.

## 6. Integrating Introspection Between the Resource API and Authorization Server

### 6.1. Introspection Request

An illustrative request per RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=t8Mf9qQ2sL7dX4kP1wN5vA6z&token_type_hint=access_token
~~~

Notes to keep in mind:

- **POST** with form encoding matching the introspection contract.
- **token** is the value the Client sent to the Resource API.
- **token_type_hint** can help the AS optimize processing but is only a hint, not a substitute for checking token type.
- **Authorization: Basic** is only an illustrative RS authentication mechanism; the AS may use other methods such as mTLS or client assertions.
- **TLS** protects the RS–AS channel; the endpoint must be configured and verified, never taken arbitrarily from request input.
- **The RS's secret or private key** is stored in a secret management mechanism, never hard-coded in source or returned to the Client.

Do not confuse RS credentials **for calling introspection** with a user's access token **for calling the Resource API**.

### 6.2. Valid Introspection Response

Example:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000,
  "iat": 1893455100,
  "token_type": "Bearer"
}
~~~

**active** is a mandatory field in an RFC 7662 response; many remaining fields, including **scope**, **aud**, **iss**, and **exp**, may be absent. The illustrative values here do not imply every AS shares the same extended schema or uses the same audience naming.

**Validate the response as security data:** trusted AS source, exact data types, within size bounds, no conflicting fields, and conforming to the contract. An HTTP 200 response does not mean the token is valid: if the body is **{"active":false}**, the RS must still reject.

When the AS does not return an audience field yet the API requires audience restriction, there must be **another trusted binding mechanism**: for instance, the AS only returns active status for tokens issued to the exact authenticated Resource Server. Lacking both aud and an equivalent binding, the RS **must not accept tokens by default** across all APIs.

### 6.3. Response When Token Is Inactive

~~~json
{
  "active": false
}
~~~

This could be an expired, revoked, unrecognized, or invalid token in the query context. The RS should not infer a specific cause on its own if the AS does not provide grounds. With Bearer authentication, the RS can return **401 invalid_token** per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) for the Client to handle.

### 6.4. Introspection Does Not Replace Authorization Policy

Suppose introspection returns:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

For the **GET /orders/ord_123** endpoint:

- If policy requires **orders:read**, the token can satisfy scope.
- If the API is **orders-api**, the token can satisfy audience.
- If current time is before exp, the token can satisfy the time condition.
- Yet if order **ord_123** belongs to **user-99** with no sharing permission, the API must **reject**. An active token cannot bypass resource permissions.

The Resource API should use the same verified security context across processing layers, rather than letting individual controllers trust **user_id**, **role**, or **tenant_id** values submitted by the Client in query/body parameters.

## 7. Scope, Audience, and Resource Permissions: Three Separate Layers

### 7.1. Scope Maps to Operations

An illustrative policy table:

| Endpoint | Minimum OAuth Scope | Additional Business Checks |
|---|---|---|
| **GET /orders** | **orders:read** | List only orders permitted to be read |
| **GET /orders/{id}** | **orders:read** | Check ownership/tenant/sharing permissions |
| **POST /orders** | **orders:write** | Permission to create orders in the corresponding tenant |
| **PATCH /orders/{id}** | **orders:write** | Subject allowed to edit and order state allows modification |
| **DELETE /orders/{id}** | **orders:delete** | Deletion permissions, state, and audit trail rules |
| **POST /payments** | **payments:execute** | Transaction permissions, limits, and idempotency checks |

Scope names are a **system convention**, not a mandatory scope list in OAuth 2.0. Scope can be a space-separated string of values in the introspection response. The RS needs to match **each scope exactly**; avoid error-prone substring checks, such as **orders:read:any** accidentally matching **orders:read**.

For example, **orders:read** does not imply **orders:write** unless the system has an explicitly defined and implemented permission rule.

### 7.2. Audience Binds Where the Token May Be Used

**Audience** restricts the target Resource Server or resource that the token was issued for. A token with:

~~~json
{
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

cannot be used at **payments-api** merely because the AS returned active true. Failing to check audience can lead to **token substitution/confused deputy** vulnerabilities, where a token issued for one service is used at another service.

In a multi-API system, how audience is represented must be aligned from when the Client requests the token, the AS issues the token, and the RS verifies the token. See [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707).

### 7.3. Data Permissions Are the Final Responsibility of the Resource API

Scope and audience do not know which orders may be read. Example policy for **GET /orders/{id}**:

~~~text
token.active = true
AND token.aud includes "orders-api"
AND token.scope contains "orders:read"
AND order.tenant_id = principal.tenant_id
AND (
      order.owner_id = principal.sub
      OR principal has explicit delegated permission
    )
~~~

This is an illustrative logical expression. In practice, the principal may be a Client when using **client_credentials**, without necessarily always having a user sub. In that case, rules apply based on **client_id**, service identity, or specific delegated permissions. Never assume every access token always represents a logged-in user.

For resources at risk of existence disclosure, the API may return **404** for objects outside the permission scope rather than confirming the object exists. The decision must align with product security policy.

## 8. Designing HTTP Handling for the Resource API

[**RFC 6750 — OAuth 2.0 Bearer Token Usage**](https://www.rfc-editor.org/rfc/rfc6750) describes how Bearer tokens are sent and related authentication error responses. The Resource API should distinguish token errors from authorization errors and infrastructure errors.

| Situation | Typically Appropriate HTTP | Interpretation |
|---|---|---|
| No token for a resource requiring authentication | **401 Unauthorized** with Bearer challenge | Client needs to supply an access token |
| Invalid, expired, revoked, or wrong-audience token | **401** with **invalid_token** when appropriate | Token is not accepted at the RS |
| Active token but missing operation scope | **403 Forbidden** with **insufficient_scope** when appropriate | Different OAuth permission needed |
| Valid token but not permitted to read the record | **403** or **404** per policy | Business permissions do not allow |
| AS timeout/5xx and no valid cache | **503 Service Unavailable** or equivalent infrastructure code | Unable to verify token; must fail closed |
| Verification and authorization both succeed | **2xx**, depending on endpoint | Return business result |

Expired token example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Insufficient scope example:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

Unverifiable due to AS outage example:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error": "token_validation_unavailable"}
~~~

Returned error fields and messages must follow standards and avoid disclosing secrets or unnecessary sensitive state. **Do not return the raw token** or entire introspection metadata in errors. Response timing and error contents should also limit creating an oracle for probing account/token status.

An AS timeout **does not mean the token is invalid**, so do not unconditionally return 401 on every timeout. If the Client interprets 401 as needing a refresh, it may generate extra load on the AS right when the service is degraded.

## 9. Introspection Caching and Revocation Authority

### 9.1. Why Does the Resource API Need Caching?

If every request must make an HTTP call to the AS, introspection can increase latency, network load, and disruption risk. When Clients reuse the same access token across multiple requests, **caching verified metadata** reduces the number of introspection round trips.

Yet caching introduces a trade-off: the AS having revoked a token while the Resource API still holds **active = true** can allow the token to remain accepted until the cache expires.

**Do not equate “opaque tokens support revocation” with “revocation takes effect instantaneously across every Resource API.”** A revocation latency target must be defined and measured in practice.

### 9.2. Bounding TTL

An important rule for caching **active = true** results:

~~~text
positive_cache_ttl <= min(
    TTL_tối_đa_theo_chính_sách,
    exp - thời_điểm_kiểm_tra - biên_an_toàn
)
~~~

The formula applies when metadata includes a trustworthy **exp**. If **exp** is missing, the Resource API needs an accepted TTL policy per the AS contract, usually shorter for high sensitivity, or needs to introspect directly. Never assume a token lives forever because exp is missing.

For example: at **10:00:00**, the RS receives an active true result, the token expires at **10:00:20**, and the policy TTL is **60 seconds**. The RS can only cache for less than **20 seconds**, accounting for clock margin, and should **check exp at decision time** even while cached data still exists.

### 9.3. Cache Keys Must Include Context

If multiple APIs or tenants share the same cache infrastructure, an introspection result must not be reused outside its scope. A securely designed cache key may consist of:

~~~text
HMAC(server_secret, raw_token)
+ trusted_AS_id
+ audience_or_RS_id
+ tenant_id_if_applicable
+ authorization_policy_version
~~~

HMAC avoids exposing the raw bearer token value directly in cache keys prone to logging; do not use unkeyed hashes or only the first few characters of a token. The system must enforce TTLs and entry count limits, while avoiding caching wrong status across different contexts.

It is best to cache **verified metadata**, and then check permissions on each object at the current request. Do not cache “user-42 can view order 123” and apply it to order 456.

### 9.4. Negative Caching and Network Errors

- **active = false:** can be cached briefly to reduce retries with the same invalid token; control capacity and abuse protection.
- **AS timeout/5xx:** do not store as **active = false**; this is a verification error, not proof the token is invalid.
- **Expired cache:** must not be reused by default to sustain access after AS failure, unless there is a very tightly defined dedicated risk exception.

If fast token invalidation is needed, the AS and RS can add proactive cache eviction. However, if invalidation events are lost, TTL must still act as a fallback bound.

## 10. Fault Tolerance When the AS or Network Fails

A Resource API using opaque tokens typically depends on the **introspection endpoint** or centralized state source. The system must distinguish:

1. **AS confirms token is invalid:** reliable introspection response **active = false**; RS returns 401.
2. **Unable to reach AS:** timeout, TLS, DNS, network error, 5xx, or broken introspection credentials; RS **does not yet know whether the token is valid**.

For case 2, the safe default is **fail closed**: when there is no policy-valid cache result, **do not grant access**. Returning 503 or an appropriate temporary service error and monitoring separately is appropriate.

### 10.1. Operational Measures

| Measure | Purpose |
|---|---|
| **Short, budgeted timeouts** | Prevent introspection from consuming the entire API processing budget |
| **Bounded retries and backoff** | Survive transient failures without piling infinite load onto the AS |
| **Circuit breaker** | Prevent many requests from continuing to pressure a degraded AS |
| **Connection pooling and keep-alive** | Reduce RS–AS connection overhead |
| **Single-flight for the same cache key** | Avoid dozens of concurrent requests re-introspecting the same token |
| **Rate limits and quotas** | Protect the Resource API and introspection against abuse |
| **AS high availability** | Reduce centralized points of failure |
| **Monitoring p95/p99 and error rate** | Understand performance and impact of the verification path on the API |

Choose timeouts based on the API's **SLO and latency budget**. If the API targets fast responses, the introspection timeout must be lower than the total time budget allocated for the request. Retries must stay within attempt and time bounds; avoid situations where one API request triggers multiple introspection requests while the AS is overloaded.

### 10.2. Do Not Fail Open

If the AS temporarily fails, handling it by “letting through because it couldn't be checked” creates an opportunity for fake, expired, or revoked tokens to be used right during an outage. For payment, administrative, or sensitive data endpoints, requiring valid verification evidence is especially critical.

If the business has an exception to use stale cache results for certain low-risk operations, it must be an **explicitly bounded risk decision** specifying operations, duration, alerts, and monitoring; it must not be deployed by default for every API.

## 11. Example of Secure Resource API Design

### 11.1. Illustrative Configuration

~~~yaml
orders_api:
  issuer: "https://auth.example.vn"
  audience: "orders-api"
  token_format: "opaque"

  introspection:
    url: "https://auth.example.vn/oauth2/introspect"
    authentication: "resource_server_client_auth"
    timeout_ms: 250
    # Secret/certificate lấy từ kho bí mật riêng, không ghi trong file.

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
    require_not_after_exp: true

  operations:
    "GET /orders": ["orders:read"]
    "GET /orders/{id}": ["orders:read"]
    "POST /orders": ["orders:write"]
~~~

This is a **conceptual configuration**, not the standard format of Spring Security, Envoy, or any specific framework. Values **250 ms**, **20 seconds**, and **3 seconds** are examples; they must be tuned based on load, latency, and risk budget.

### 11.2. Middleware Pseudocode

The pseudocode below explains the processing order and should not be copied verbatim for production. Introspection, caching, HMAC, error policy, and AS connection functions must use trusted libraries and be implemented per concrete contract.

~~~python
def authenticate_opaque_token(request, now):
    token = read_single_bearer_token(request.headers)
    if not token:
        return reject(401, "missing_token")

    # Cache key không chứa token thô và phải phân biệt ngữ cảnh.
    key = hmac_cache_key(
        token=token,
        issuer="https://auth.example.vn",
        audience="orders-api",
        policy_version="orders-v2",
    )

    info = verified_introspection_cache.get_valid(key, now)

    if info is None:
        try:
            info = trusted_authorization_server.introspect(
                token,
                authenticate_resource_server=True,
                timeout_ms=250,
            )
        except (TransportError, TimeoutError, UpstreamServerError):
            # Không xác minh được, KHÔNG được đoán token hợp lệ.
            return reject(503, "token_validation_unavailable")

        if not valid_trusted_introspection_response(info):
            return reject(503, "invalid_introspection_response")

        ttl = calculate_bounded_cache_ttl(info, now)
        if ttl > 0:
            verified_introspection_cache.put(key, info, ttl=ttl)

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    # Nếu AS cung cấp exp, không chấp nhận tại hoặc sau thời điểm đó.
    exp = info.get("exp")
    if exp is not None and now >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        # Hợp đồng mẫu yêu cầu aud hiện diện và phù hợp.
        return reject(401, "invalid_token")

    # Xác thực thành công; tạo context từ dữ liệu ĐÃ XÁC MINH.
    return Principal(
        subject=info.get("sub"),
        client_id=info.get("client_id"),
        scopes=parse_scope_set(info.get("scope", "")),
        issuer="https://auth.example.vn",
        audience="orders-api",
    )


def get_order(request, order_id, principal):
    if "orders:read" not in principal.scopes:
        return reject(403, "insufficient_scope")

    order = orders_repository.find_with_tenant_filter(
        order_id=order_id,
        principal=principal,
    )
    if order is None:
        return reject(404, "not_found")

    if not domain_policy.can_read_order(principal, order):
        return reject(403, "forbidden")

    return respond(200, serialize_allowed_order_fields(order))
~~~

**Important notes:**

- **valid_trusted_introspection_response** must verify the schema and trustworthiness of the response; **HTTP 200** is not enough.
- Apply consistent policy if **exp** is absent; e.g., an API requiring mandatory exp must reject missing exp, or rely on active/TTL guarantees clearly defined in the AS contract.
- **orders_repository.find_with_tenant_filter** must genuinely enforce tenant/principal bounds; do not fetch all data and filter insecurely.
- Do not trust **subject** or **scope** attached by the Client in JSON requests in place of verified results.
- Real responses must meet HTTP Bearer standards, including appropriate **WWW-Authenticate** headers; pseudocode omits header construction.
- Supporting sender-constrained tokens like **mTLS** or **DPoP** requires checking additional binding proof; introspection alone is insufficient.

### 11.3. Why Separate Middleware from Business Checks?

Middleware can be shared to verify tokens, audience, lifetime, context, and route-level scopes. However, only the domain service knows rules like “which order may be edited” or “whether a transaction can run in its current state.”

Separating responsibilities reduces duplicated token-parsing logic across controllers and makes it easier to test **valid token but unauthorized resource access** cases. Even when using an OAuth-integrated framework, designers must clarify where **data-object permissions** are checked.

## 12. Resource API Behind an API Gateway or Service Mesh

In microservices systems, an API Gateway can perform introspection on behalf of backends. For example:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Introspection"| A["Authorization Server"]
    G -->|"Identity context được xác thực và bảo vệ"| R["Resource API backend"]
    R --> D[("Dữ liệu")]
~~~

This approach can reduce duplicated security logic and provide centralized caching, yet requires resolving **trust boundaries**:

1. The backend accepts requests only from a transport-authenticated and properly authorized Gateway/sidecar.
2. The Gateway must strip client-supplied identity headers before adding its own identity context.
3. The identity context forwarded to the backend must be protected against forgery/tampering, e.g., via an mTLS-authenticated internal network or a signed, purpose-scoped assertion.
4. The backend needs to know that scope/audience/context were checked for the **exact API**, not merely for a generic Gateway.
5. The backend **remains** responsible for checking permissions on data objects; the Gateway lacks sufficient knowledge of ownership and business rules.
6. Internal call paths or batch jobs must not inadvertently bypass the verification layer without an equivalent alternative policy.

If the Gateway accepts a token for the **gateway** audience and routes to multiple APIs, there must be a clear authorization model for downstream APIs, such as restricting matching routes or performing token exchange when appropriate. Never assume a token for one API works for all backends.

### Calling One Resource API from Another Resource API

When **orders-api** calls **payments-api**, the identity and permissions of the new call must be defined:

- Use a **token intended for payments-api** with appropriate audience/scope when design allows.
- Or use issued and permission-restricted **service-to-service credentials**.
- Or use a supported **token exchange** mechanism if delegation on behalf of the subject is needed.

Do not pass a raw token intended for **orders-api** to **payments-api** and skip audience checking. Each Resource API must enforce its own policy.

## 13. Threats the Resource API Must Prevent

| Threat | Example | Required Control |
|---|---|---|
| **Token replay** | Someone else obtains the bearer token and sends API requests | TLS, token protection, tight scope/audience; consider sender-constrained tokens |
| **Wrong audience** | Orders-api token used at payments-api | Check audience or equivalent AS binding |
| **Missing scope** | Token with only orders:read calls POST /orders | Scope per endpoint |
| **BOLA/IDOR** | user-42 reads user-99's order | Check ownership/tenant on every object |
| **Wrong-context cache** | Using tenant A's result for tenant B | Complete cache keys, tenant/policy isolation |
| **Revoked-but-cached** | Token revoked yet active cache remains valid | Risk-based TTL, invalidation, measure revocation time |
| **Fail open** | AS loses connectivity, API allows requests | Fail closed and dedicated infrastructure error codes |
| **Token leakage** | Access token appears in URL or logs | Redaction, TLS, secret management, telemetry control |
| **Header spoofing** | Client sends fake X-User-Id | Gateway strips client headers; backend trusts only verified context |
| **Introspection abuse** | Attacker tries large volumes of invalid tokens | RS authentication, rate limits, quotas, monitoring |
| **Cross-tenant data leak** | Query omits tenant_id filter | Tenant-bound queries and policies |
| **Confused-deputy** | API uses a token/identity outside granted scope | Distinguish client, user, audience, policy, and purpose properly |

Opaque tokens **do not automatically solve these threats**. That a token lacks directly readable claims only affects how information is retrieved; the RS must still protect APIs and data under the principle of least privilege.

## 14. Monitoring and Testing the Resource API

### 14.1. Key Metrics

- **401/403 rate** by API, route, and standardized error class; avoid concluding every 401 is an expired token.
- **Introspection QPS**, p50/p95/p99 latency, timeouts, and 5xx errors.
- **Cache hit/miss**, cache size, effective TTL, concurrent cache misses for the same token/context.
- **Revocation detection time** from when the AS invalidates a token to when all RSes reject it.
- **Audience/scope errors**, wrong-tenant access attempts, and valid authz denials.
- **Resource API SLO** along with AS, network, and database dependency bounds.
- **Configuration events** such as changing introspection endpoints, rotating credentials, updating policies, or expanding audiences.

Logs may contain request ID, route, verification verdict, error type, trusted issuer, and minimal necessary low-sensitivity metadata. **Do not write raw access tokens, refresh tokens, RS credentials, or full introspection responses** into routine logs.

### 14.2. Test Scenario Matrix

| Scenario | Expected Result |
|---|---|
| Missing bearer token | 401, with appropriate Bearer challenge |
| Introspection returns **active = false** | 401 invalid_token |
| AS returns **active = true**, yet **exp** has passed | Reject |
| Token has right audience and scope, unexpired | Proceed to check business permissions |
| Token of **payments-api** calls **orders-api** | Reject due to wrong audience |
| Token missing **orders:write** calls POST /orders | 403 insufficient_scope |
| user-42 reads user-99's order | 403/404 depending on policy |
| Token belonging to tenant A accesses tenant B's data | Not permitted |
| AS timeout, no valid cache | Fail closed; appropriate temporary error |
| AS timeout, policy-valid cache exists | Use only while cache remains valid and satisfies policy |
| Token revoked while cache still active | May still be accepted up to TTL; must stay within risk bounds |
| Cached token past **exp** | Reject even if entry still exists |
| Same token checked concurrently many times | Load limiting/single-flight applied when needed |
| Client spoofs identity headers alongside token | Spoofed headers are not trusted |
| Gateway bypassed via internal endpoint | Backend maintains equivalent protection |
| New token after refresh | Verified independently, without reusing old token's metadata |

With multi-region architectures, test caches in each region, state synchronization lag, and scenarios where an AS node degrades or is isolated.

## 15. Design Decisions When Deploying Multiple Resource APIs

An application can have dozens of APIs with varying requirements. Decisions should be aligned by contract:

1. **Which issuer's tokens does each API accept?** Specify trusted ASes explicitly; do not infer from requests.
2. **What is each API's audience?** Can a token for one API be used at another? If so, conditions and risks must be transparent.
3. **Which scopes are needed per operation?** Mappings must be versioned, tested, and reviewed when adding endpoints.
4. **Where are data-layer permissions verified?** Ownership/tenant/business delegation cannot be left solely to the AS.
5. **How long to cache?** TTL should satisfy revocation and exp requirements while balancing performance.
6. **When the AS fails, how do APIs respond?** Fail-closed rules, timeouts, retries, and monitoring must be consistent.
7. **Who is responsible for introspection?** Direct Resource API, shared middleware, Gateway, or sidecar? Trust boundaries must be explicit.
8. **Which identity do internal calls use?** Do not reuse wrong-audience tokens or skip policies just because traffic comes from the internal network.
9. **Is stronger replay protection than bearer tokens needed?** Consider mTLS or DPoP when scenarios demand it, with matching RS proof verification.
10. **How are incidents and revocations evaluated?** Can the path of token issuance, introspection, policy checks, caching, and resource denial be traced without leaking credentials?

### Are Resource APIs with Opaque Tokens and JWTs Completely Different?

No. The structure of a **Resource API**, endpoints, business permissions, audience/scope requirements, and resource permission checks **remain similar**. The primary difference lies in **how the RS verifies token authenticity and status**:

- With **opaque tokens**, the RS typically needs **introspection or a trusted state store**, combined with caching and fault-tolerance policies.
- With **signed JWTs**, the RS can check signatures and claims locally using trusted keys, though early revocation may require an additional status-checking mechanism.

Both must verify the right issuer, audience, lifetime, and authorization policies. Neither format removes the Resource API's authorization responsibility.

## 16. Resource API Implementation Checklist

- [ ] API has clearly defined audience, issuer, and accepted access token type.
- [ ] RS uses a trusted introspection endpoint with TLS and proper RS authentication/authorization.
- [ ] Does not use opaque strings to self-interpret scope, subject, or expiry.
- [ ] Does not grant access from **active = true** alone; checks audience, scope, and resource permissions.
- [ ] Policies per route/HTTP method are defined and tested.
- [ ] Ownership, tenant, and business conditions are verified in the backend.
- [ ] Handles introspection responses missing mandatory metadata.
- [ ] Cache key includes exact token and context; TTL does not exceed exp when metadata is present.
- [ ] Early revocation has a latency budget and appropriate cache eviction plan.
- [ ] Timeouts, retries, circuit breakers, and fail-closed behavior are configured.
- [ ] Distinguishes 401 invalid_token, 403 insufficient_scope, and temporary infrastructure errors.
- [ ] Does not write raw tokens/secrets into URLs, logs, or error messages.
- [ ] Gateway, sidecar, and backend have trust boundaries preventing header spoofing/bypass.
- [ ] Service-to-service calls are issued tokens with the right audience/scope.
- [ ] Measures introspection latency, cache hit/miss, permission errors, and revocation lag.
- [ ] Tests inactive, expired, wrong-audience, missing-scope, BOLA, cross-tenant tokens, and AS outages.

## 17. Composite Scenario

**Context:** An enterprise has **orders-api** and **payments-api**, sharing opaque access tokens issued by one AS. A web app receives a token with **orders:read** and audience **orders-api**. A developer accidentally checks only **active = true** at the Gateway, then lets backends trust every request arriving via the Gateway.

Possible consequences:

- A token intended for **orders-api** is used at **payments-api** if the Gateway does not check audience per target API.
- Order-modification requests can be executed with a token having only **orders:read** if method-level scope mapping is missing.
- A user can read another user's orders if the backend fails to check ownership/tenant.
- When the AS revokes a token, an unexpired active true cache can retain stale status.
- If the Gateway can be bypassed via the internal network, someone calling the backend directly can spoof identity headers.

**Design improvements needed:** The Gateway verifies tokens and metadata from the AS, enforces audience/scope policies per route, and protects identity context when forwarding; the backend checks permissions on resources and tenants; the cache has TTL bounded by exp and the revocation budget; internal paths accept identity context only from an authenticated Gateway or self-verify; when introspection loses connectivity, access is never granted from unverified data.

The core lies not in whether a Resource API “received a token,” but in ensuring **every request is checked against the right trusted source, right API, right operation, and right resource**.

## 18. Self-Check Questions

1. How do a Resource API and a Resource Server differ? Can an API Gateway replace all backend checks?
2. Why can a Resource API not know scope or exp by reading an opaque token string?
3. Is an introspection response of **active = true** sufficient to allow GET /orders/123? What other conditions remain?
4. Can a token with **orders:read** whose audience is **payments-api** be used at **orders-api**?
5. Why does a valid token still not allow user-42 to read user-99's order?
6. When introspection times out and no valid cache exists, what kind of error should the RS return and why?
7. How must cache TTL depend on **exp** and revocation targets?
8. When a Resource API sits behind a Gateway, what must the backend do to prevent identity header spoofing and bypasses?
9. Why should an access token for **orders-api** not be used directly for **payments-api** when the two services call each other?
10. When noticing a simultaneous spike in 401s and introspection timeouts, which metrics should be checked first?

**Key takeaway:** The Resource API is where an OAuth access token is turned into an actual resource access decision. With **opaque access tokens**, introspecting and caching metadata only establish verification grounds; the Resource API must still fully enforce **audience, scope, lifetime, revocation, object permissions, and trust boundaries**. A secure API always separates **whether the token is valid**, **whether the token is usable for this API**, and **whether the subject is authorized to perform the request**.

## Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, Authorization Server, Resource Server, and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header and 401/403 error responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens, active, and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation and state-detection limits.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): limiting access token resources/audiences.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token mechanisms.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-key-possession mechanisms when calling APIs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations.
