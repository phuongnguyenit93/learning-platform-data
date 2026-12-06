# Cross-Component Interaction Flow

## Lesson Objectives

After this lesson, you can:

- Diagram and explain the exchange flow between **Resource Owner**, **Client**, **Authorization Server (AS)**, and **Resource Server (RS)** in OAuth 2.0.
- Distinguish the **authorization/token issuance flow**, **API invocation flow**, **introspection flow**, and **token revocation flow**; identify which component initiates each operation.
- Describe how the Client uses an **opaque access token** without decoding it, while the RS queries the AS about token status per RFC 7662.
- Identify the checks for **active**, **scope**, **audience**, **expiration**, and **business authorization**, as well as each component's responsibilities.
- Determine trust boundaries, where credentials are placed, data that must not be disclosed, and the effects of **caching**, **revocation**, and **connection failures**.
- Apply the complete flow to a real API, including permitted, rejected, and temporarily unavailable AS scenarios.

## 1. Architectural Overview

In OAuth 2.0, the **Client** is the application needing permission to use resources. The **Authorization Server** authenticates and grants permissions per the appropriate flow, issuing access tokens. The **Resource Server** is the API owning the protected resources, receiving access tokens from the Client and deciding whether to serve the request.

The **Resource Owner** is typically the user with authority over the resource; this role appears clearly in flows involving user authorization. With certain grants such as **client credentials**, there may be no interactive user at token issuance time.

| Component | Example | Primary Responsibility | What Should Not Be Done |
|---|---|---|---|
| **Resource Owner** | Shopping user | Grants the Client access to resources when required by the flow and policy. | Sending passwords directly to third-party apps as a substitute for OAuth flows. |
| **Client** | Web or mobile app | Requests tokens, holds tokens, sends tokens to the right target API, handles expiration and errors. | Guessing permissions, subject, or expiration from the opaque token string on its own. |
| **Authorization Server (AS)** | auth.example.test | Issues tokens, manages state and policies, provides introspection when implemented. | Exposing the introspection endpoint publicly to everyone without access control. |
| **Resource Server (RS)** | orders-api | Verifies tokens via a trusted source, enforces scope, audience, and resource authorization. | Trusting the Client's self-claim that a token is valid; only checking the token and skipping business permissions. |

An **opaque access token** is a token whose recipient must treat it as an uninterpretable value directly. An AS may issue a random string and keep metadata on the server side; the RS looks it up via **token introspection**. This is a common model, though the opaque definition does not require a token to have a specific string format.

~~~mermaid
flowchart LR
    U["Resource Owner<br/>Người dùng"] -->|"Tương tác cấp quyền khi cần"| C["Client<br/>shopping-web"]
    C -->|"Authorization / token request"| AS["Authorization Server<br/>auth.example.test"]
    AS -->|"Access token"| C
    C -->|"API request + Bearer token"| RS["Resource Server<br/>orders-api"]
    RS -->|"Token introspection"| AS
    AS -->|"Trạng thái và metadata"| RS
    RS -->|"API response hoặc từ chối"| C
~~~

There are **two boundaries** to view separately:

1. **Client ↔ AS and Client ↔ RS:** The Client requests permissions and uses the token; this is not a channel for the Client to decide on its own whether the token is permitted.
2. **RS ↔ AS:** Trusted backend components verifying the token. The RS authenticates to the introspection endpoint and validates the response before using it to grant access.

One system can play **multiple roles** across different interactions: an application's backend acts as a Client when calling orders-api, and as an RS when serving another API. Roles are determined **per request**, not fixed by server name.

## 2. Four Flows to Distinguish

| Flow | Initiator | Recipient | Result |
|---|---|---|---|
| **Authorization and token issuance** | Client and user when applicable | AS | Client receives an access token along with metadata such as lifetime and granted scopes. |
| **Token usage** | Client | RS | An API request carrying a Bearer token is sent to the protected resource. |
| **Introspection** | RS | AS | RS receives **active** status and permitted metadata. |
| **Token revocation** | Client/authorized component | AS | AS processes the request to terminate token validity per policy. |

**Introspection is not token issuance, and revocation is not introspection.** The AS may return **active: true** while the token remains active; the request is still rejected by the RS if the token lacks scope, has the wrong audience, or the subject lacks permission on the requested data.

## 3. Complete Flow: User Accessing an Order

Suppose the system has:

- **shopping-web:** Client wanting to read the user's orders;
- **auth.example.test:** Authorization Server;
- **orders-api:** Resource Server at api.example.test;
- **orders:read:** Scope required for read operations;
- **orders-api:** Expected audience of the token;
- **user-42:** Subject granted permissions;
- **Order 123:** Resource requiring ownership verification.

In this example, the Client uses the **Authorization Code Flow combined with PKCE**. The flow is suitable for applications with interactive users. For Clients running on a server, the AS may also require Client authentication at the token endpoint. The diagram does not show all login session or consent steps because they depend on AS policy.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server

    U->>C: Yêu cầu xem đơn hàng 123
    C->>C: Sinh state, code_verifier và code_challenge
    C->>B: Chuyển đến authorization endpoint
    B->>AS: client_id, redirect_uri, scope, PKCE challenge, state
    AS->>U: Xác thực và yêu cầu chấp thuận nếu cần
    AS-->>B: Redirect với authorization code + state
    B-->>C: Chuyển code về redirect_uri
    C->>C: Kiểm tra state và ngữ cảnh giao dịch
    C->>AS: Đổi code + code_verifier lấy token
    AS-->>C: Opaque access token + token_type + expires_in
    C->>RS: GET /orders/123 + Authorization: Bearer token
    RS->>AS: POST /introspect (token, RS authentication)
    AS-->>RS: active: true, scope, aud, sub, exp...
    RS->>RS: Kiểm tra token, scope, audience và quyền trên đơn 123
    RS-->>C: 200 OK với dữ liệu nếu được phép
    C-->>U: Hiển thị đơn hàng
~~~

### Step 1 — Client Initiates the Authorization Request

The Client directs the browser to the AS's **authorization endpoint**, including **client_id**, **redirect_uri**, **response_type=code**, **scope**, **state**, and **PKCE code_challenge**.

~~~http
GET /authorize?response_type=code&client_id=shopping-web&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&scope=orders%3Aread&state=STATE_RANDOM&code_challenge=CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

The values STATE_RANDOM and CHALLENGE here are placeholders only; a real Client must generate them securely at random and use **S256** to compute the challenge from code_verifier.

The AS identifies the Client, authenticates the user, and applies authorization policy. The AS may prompt the user for consent depending on the situation. **The Resource Server does not participate in this step yet.**

If the AS supports **Resource Indicators (RFC 8707)**, the Client can request a token for a specific resource using the **resource** parameter. Some ASes have a custom audience parameter; do not assume that parameter is standard across all ASes.

### Step 2 — AS Returns Authorization Code and Client Exchanges Code for Token

The AS redirects the browser to the **registered redirect_uri**, accompanied by code and state. The Client verifies **state** against the initiated request, then exchanges the code at the **token endpoint** along with **code_verifier**.

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&client_id=shopping-web&code_verifier=ORIGINAL_VERIFIER
~~~

The example only illustrates the body of a **public client**. For a **confidential client**, the token endpoint may require Client authentication via a registered mechanism such as client_secret_basic or private_key_jwt, in addition to PKCE. Values sent over HTTP in practice must be properly form-encoded and transmitted over **TLS**.

The AS verifies the authorization code, PKCE binding, redirect URI, and authorization conditions, and then may return:

~~~json
{
  "access_token": "opq_k7V2mN9xQ4rP1sT8",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The response above **is not introspection**. The AS is **issuing an access token** to the Client. The **expires_in** field is the lifetime in seconds as of the token issuance response; the Client must not decode the opaque token itself to look for an **exp** claim. The response may include a refresh token depending on grant and policy, though **not always**.

### Step 3 — Client Presents the Access Token to the Resource Server

The Client calls the target API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_k7V2mN9xQ4rP1sT8
Accept: application/json
~~~

Bearer tokens must be protected because anyone possessing a valid copy can attempt to use it. In this example, **the Client only sends the token to orders-api**; do not send the same token to billing-api or an arbitrary server.

The Client **does not send an active=true result itself**; nor does the Client decide on behalf of the Resource Server that it has permission to view order 123.

### Step 4 — Resource Server Calls Introspection at the Authorization Server

The RS receives the Bearer token and checks it per configured design. With opaque tokens, a commonly used mechanism is **RFC 7662 OAuth 2.0 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_k7V2mN9xQ4rP1sT8&token_type_hint=access_token
~~~

- **token** is a mandatory parameter, containing the value to be checked;
- **token_type_hint** is an optional hint, not proof that the token is valid;
- the RS authentication method with the introspection endpoint must follow AS configuration, not necessarily Basic;
- the connection must use **HTTPS/TLS** and the RS must verify the AS server;
- the RS does not take the introspection URL from data supplied by the Client.

The AS checks the token, session state, and relevant policies. If the token is active, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

This is **illustrative** JSON. Per RFC 7662, **active** is a mandatory field; other metadata fields may be absent depending on the AS, token type, and permissions of the introspecting party. Time **exp**, when returned, is a NumericDate in Unix timestamp seconds.

If the token is inactive—for example, expired, revoked, or nonexistent—the AS usually returns only:

~~~json
{"active": false}
~~~

The AS may return **active: false** when the caller is not permitted to learn about the token, to avoid disclosing details. **HTTP 200 from introspection only means the endpoint processed the request**; the RS needs to inspect the Boolean value of the **active** field to decide whether the token is active.

### Step 5 — RS Evaluates Access Conditions Itself

An **active: true** introspection response only indicates the AS considers the token active in the lookup context. The RS must still verify:

1. **Token still valid:** active must be Boolean **true**, and relevant expiration constraints must be satisfied.
2. **Right audience:** the token is genuinely intended for **orders-api**, not another API.
3. **Sufficient scope:** the token has **orders:read** to access the read endpoint.
4. **Identity/subject:** determine the trusted subject from the AS, when required by policy.
5. **Data authorization:** is user-42 actually allowed to view **order 123**?

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspect hoặc dùng cache hợp lệ"]
    B --> C{"Có kết quả tin cậy?"}
    C -->|"Không"| D["Không cấp quyền<br/>Xử lý lỗi phụ thuộc"]
    C -->|"Có"| E{"active là true?"}
    E -->|"Không"| F["401 invalid_token"]
    E -->|"Có"| G{"audience, thời hạn hợp lệ?"}
    G -->|"Không"| F
    G -->|"Có"| H{"Có scope cần thiết?"}
    H -->|"Không"| I["403 insufficient_scope"]
    H -->|"Có"| J{"Được phép xem tài nguyên?"}
    J -->|"Không"| K["403/404 theo chính sách"]
    J -->|"Có"| L["Cho phép xử lý API"]
~~~

The AS may omit certain fields the RS needs. In that case, the RS **must not allow access on its own** due to missing information; use only a pre-designed and pre-configured trusted binding, or reject the request.

Specifically, the **orders:read** scope is not synonymous with permission to read **every** order. Ownership and object-level policies must be enforced by **orders-api** itself.

### Step 6 — RS Returns Result, Client Displays

When all conditions pass, the RS returns data; the Client displays it to the user.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 123,
  "ownerId": "user-42",
  "status": "delivered"
}
~~~

Data is illustrative only. If any required condition fails, the RS returns an appropriate error without disclosing tokens or sensitive internal information in the body/logs.

## 4. Another Flow: Client Credentials Between Two Services

Not every OAuth flow has an interactive Resource Owner. For example, the scheduled **inventory-sync** service wants to fetch data from **catalog-api** and can authenticate securely at the token endpoint.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client backend (inventory-sync)
    participant AS as Authorization Server
    participant RS as Resource Server (catalog-api)
    C->>AS: POST /token grant_type=client_credentials<br/>+ xác thực Client
    AS-->>C: Opaque access token
    C->>RS: GET /products + Bearer token
    RS->>AS: Introspection + xác thực RS
    AS-->>RS: active, scope, aud, client_id...
    RS->>RS: Kiểm tra quyền của dịch vụ
    RS-->>C: Trả dữ liệu hoặc từ chối
~~~

There is no browser redirect step, no authorization code/PKCE, and **a Client Credentials token should not be interpreted as a token representing a logged-in user**. The token can still be opaque; the RS still needs to check status, scope, audience, and policy for the calling application.

All examples of Client Credentials here assume the backend is a **confidential client** capable of protecting authentication credentials. **SPAs and public mobile apps must not be treated as confidential merely because a client_secret is embedded in the code.**

## 5. Flow When a Token Expires or Is Revoked

**Expiration** means the token is no longer valid after the time defined by the AS. **Revocation** means the AS invalidates the token earlier than its expiration per policy. **Logging out of the Client** may only delete the local session if the system does not combine it with revocation at the AS.

For example, a user reports a lost phone. The AS needs to invalidate the token or session; if the RS continues using stale introspection results for too long, the access token may remain temporarily accepted.

~~~mermaid
sequenceDiagram
    autonumber
    participant RO as Người dùng / hệ thống quản trị
    participant AS as Authorization Server
    participant C as Client giữ token
    participant RS as Resource Server
    RO->>AS: Yêu cầu thu hồi quyền/phiên
    AS->>AS: Ghi nhận trạng thái thu hồi
    C->>RS: Gọi API bằng token cũ
    RS->>AS: Introspection sau khi cache hết hạn
    AS-->>RS: active: false
    RS-->>C: 401 Unauthorized / invalid_token
    C->>C: Ngừng dùng token cũ
    opt Có luồng cấp lại hợp lệ
        C->>AS: Thử làm mới token / ủy quyền lại
        AS-->>C: Token mới hoặc từ chối
    end
~~~

If the Client is permitted to call the **Token Revocation Endpoint per RFC 7009**, the Client can send a revocation request to the AS using an appropriate authentication/authorization mechanism. **RFC 7009 is a state-changing operation; RFC 7662 is a state-querying operation**. An HTTP 200 response from the revocation endpoint does not by itself prove that all RSes have updated and immediately reject the token.

### Distinguishing Token/Session Invalidation Across Components

| Where the Action Occurs | Immediate Impact There | What Else Is Needed for All RSes to Know |
|---|---|---|
| **Client deletes access token** | Client no longer actively uses the token. | If stolen copies must be invalidated, the AS must manage state or another revocation mechanism. |
| **AS revokes access token** | Token status at the AS becomes inactive per policy. | RSes must re-introspect or receive revocation status over a trusted channel. |
| **AS revokes refresh token** | Cannot continue using that refresh token to request new access tokens. | Already issued access tokens lose validity immediately only if the AS/RS have a linked enforcement mechanism. |
| **RS receives active: false** | RS rejects the token in the current request. | Other RSes need their own state update mechanism if using distributed caches. |
| **RS caches active: true** | RS may continue trusting the stale result until the allowed TTL expires. | Finite TTL, not extending past token expiry; invalidation/revocation events may be needed. |

**Actual revocation time cannot be assessed solely by how fast the AS updates one record.** AS replicas, gateway/RS caches, deployment regions, and in-flight requests must be considered.

## 6. Where Does Caching Sit in the Flow?

A system may have **two caches with different goals**:

- **Client caches the access token** to reuse an unexpired token, reducing the number of new token requests.
- **RS caches introspection results** to avoid calling the AS on every request, reducing latency and AS load.

Do not confuse the two caches: the Client **has no authority to turn an invalid token into a valid one**; the RS **must not reuse introspection responses indefinitely**.

### Revocation Timeline Example

Suppose the token is valid until 10:10:00. The RS stores an **active: true** result at **10:02:00** with a **30-second** cache TTL:

| Time | Event | Possible RS Behavior |
|---|---|---|
| 10:02:00 | RS introspects; AS returns active: true. | Caches result until 10:02:30. |
| 10:02:03 | AS revokes token. | AS knows the token is no longer active. |
| 10:02:05 | A new request arrives at RS. | RS may accept based on unexpired cache if policy allows. |
| 10:02:30 | Cache expires; RS must query again. | Receives active: false if AS has updated/synchronized. |
| 10:02:31 | Next request arrives at RS. | RS rejects token. |

The revocation delay in the example can be nearly **27 seconds** from when the AS revokes until the cache expires, plus synchronization lag if any. Therefore, TTL must be chosen according to the **revoked-token blocking time target**, not performance alone.

When the AS returns a trusted **exp**, the cache TTL must be capped not to exceed the token's remaining valid lifetime:

~~~text
remaining = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remaining)
~~~

If **exp** is not returned, apply a finite TTL per the AS/RS contract; do not assume the token remains valid indefinitely. Cached results should be isolated by AS, RS, tenant, and query context when metadata differs across callers.

### Flow When the AS Fails and the RS Has or Lacks Cache

~~~mermaid
flowchart TD
    A["Request đến RS"] --> B{"Cache introspection<br/>còn hạn, phù hợp ngữ cảnh?"}
    B -->|"Có"| C["Dùng metadata đã được xác minh<br/>trong thời hạn chính sách"]
    B -->|"Không"| D["Gọi AS qua TLS với timeout"]
    D --> E{"AS trả kết quả hợp lệ?"}
    E -->|"Có"| F["Cập nhật cache hữu hạn"]
    E -->|"Không"| G["Không cấp quyền<br/>Trả lỗi phụ thuộc, ví dụ 503"]
    C --> H["Kiểm tra active, aud, scope,<br/>thời hạn và phân quyền"]
    F --> H
    H --> I["Cho phép hoặc từ chối"]
~~~

If the AS loses connectivity, the RS must not treat the token as valid on its own. The common safe handling is **fail closed** when no unexpired, trusted result exists. The RS can return **503 Service Unavailable** for dependency failures, allowing the Client to distinguish them from revoked-token errors. If a system uses **expired** cache data during an outage, that is an exception that must be approved and bounded because it can let revoked tokens keep working.

## 7. Error Flow: Who Returns Errors, Who Handles Them?

A secure system distinguishes **invalid/expired tokens**, **missing permissions**, **insufficient permissions on a resource**, and **inability to verify due to an outage**.

| Situation | AS/RS Observation | Typically Appropriate RS Response | How Client Should Handle |
|---|---|---|---|
| Missing Bearer token | RS sees missing token | **401** with appropriate Bearer challenge | Start or resume a flow to obtain a valid token. |
| AS returns **active: false** | RS receives valid introspection | **401 invalid_token** | Stop using the old token; request another token if allowed. |
| Token **active: true** but missing scope | RS checks scope | **403 insufficient_scope** | Request additional permissions via workflow; do not refresh infinitely. |
| Active token but wrong audience | RS checks target resource binding | Typically **401 invalid_token** | Request a token intended for the right API; do not send tokens to other APIs. |
| Subject lacks permission on the object | RS checks business authorization | **403** or **404** per policy | Report insufficient permissions; do not try to alter scope on the Client. |
| Introspection timeout, 5xx, or invalid body | RS has no reliable verification result | May be **503** or appropriate dependency error | Bounded retry/backoff when safe; do not assume revoked. |
| RS fails to authenticate with AS | AS denies introspection permission | RS cannot verify; report appropriate system error | Should not loop requesting tokens infinitely; operations must fix config/credentials. |

According to **RFC 6750**, Bearer errors such as **invalid_token** and **insufficient_scope** have clear definitions in the WWW-Authenticate mechanism; actual response codes must match middleware and API policy.

Example, RS rejecting a token marked inactive by the AS:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example, RS unable to verify because the AS is disrupted:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

The 503 JSON content here is an **example API convention**, not a mandatory introspection error response of RFC 7662.

### Coordination Recommendations Between Client and RS

- The Client refreshes tokens only when it has a refresh token/valid grant flow and per AS policy.
- Bound retries to avoid a 401 → refresh → 401 loop; coordinate concurrent requests to prevent multiple duplicate refreshes.
- On 503, use timeouts, backoff, and do not automatically replay write requests with side effects unless idempotency is guaranteed.
- The RS needs finite timeouts, bounded retries, connection pooling, circuit breakers, and monitoring of introspection error rates.
- Neither party puts access tokens, refresh tokens, client secrets, or introspection credentials into logs, traces, query strings, or error messages.

## 8. Trust Boundaries Between Components

Interaction diagrams can easily mislead learners into thinking “anyone can exchange information with anyone else.” In reality, **not every connection carries the same level of trust**.

| Connection | Sensitive Data | Protection Requirements |
|---|---|---|
| **Client → AS** | Authorization code, code_verifier, Client credentials (if any), access/refresh tokens. | TLS, right endpoint, PKCE, state, exact redirect URI, Client authentication when needed. |
| **Client → RS** | Bearer access token and business data. | TLS, token with right audience, do not log tokens in URLs/logs, restrict scope. |
| **RS → AS** | Access token sent for introspection, RS credentials, and returned metadata. | TLS, RS authentication/authorization, limit disclosed information, fixed AS endpoint. |
| **AS ↔ token state store** | Tokens/sessions, revocation status, granted permissions. | Access control, consistent data, secret protection, and auditability. |
| **RS ↔ state cache** | Metadata/token identifiers, active result, scope, audience. | Finite TTL, context isolation, restricted read permissions, avoid exposing raw tokens. |

**Mandatory rules:**

1. **Do not let the Client specify the introspection URL** via requests; this can lead to SSRF and querying untrusted systems.
2. **Do not use introspection results self-declared by the Client** in place of a trusted AS response.
3. **Do not expose RS introspection credentials** in browser JavaScript, mobile apps, or public documentation.
4. **Do not treat client_id as a secret**; it is an identifier, not authentication proof.
5. **Do not allow missing scope/audience by default** when RS policy requires those constraints.
6. **Do not confuse access tokens, refresh tokens, and ID tokens**; each token type serves a different purpose.
7. **Do not assume internal calls are inherently safe**; protect tokens with TLS, authentication, permission limits, and controlled observability.

### Access Control After Introspection

A sound design splits the decision into **three layers**:

~~~text
Lớp 1 — Token validity:
    AS xác nhận token đang hoạt động trong ngữ cảnh kiểm tra?

Lớp 2 — API authorization:
    Token có đúng audience và scope yêu cầu?

Lớp 3 — Business authorization:
    Chủ thể được phép thực hiện hành động với tài nguyên cụ thể?
~~~

A typical mistake is the RS checking only **active: true** and allowing every operation. This is unsafe because a token active for **payments-api** or holding only **orders:read** must never become **orders:write** permission on **orders-api**.

## 9. Comparing the Opaque Token Flow with JWT

A signed JWT access token can be **verified locally** by the RS by checking signature, trusted algorithm, issuer, audience, exp, and claims. With opaque tokens, the RS typically retrieves status from the AS via introspection.

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer access token"| RS["Resource Server"]
    RS -->|"Opaque: introspection"| AS["Authorization Server"]
    AS -->|"active + metadata"| RS
    RS -->|"JWT ký số: kiểm tra chữ ký/claim tại chỗ"| LOCAL["Trusted keys và chính sách"]
~~~

| Flow Property | Opaque + introspection | Signed JWT + local verification |
|---|---|---|
| Per-request verification | RS may have to call AS or use unexpired cache. | RS can verify signatures and claims itself using trusted keys. |
| Early revocation | AS changes state; RS sees it when re-introspecting. | RS does not automatically learn of revocation when verifying JWT locally; additional mechanism needed. |
| Latency/dependency | Can increase network latency and AS load. | Reduces AS connectivity requirements during API processing. |
| Metadata | AS returns metadata per introspection contract and RS permissions. | JWT contains signed claims; ordinary payload is readable, not cryptographically secret. |
| Scope/audience/business permissions | RS must still verify. | RS must still verify. |

**JWTs can also be introspected** if the AS implements it and early revocation status is required. **Opaque tokens can also be verified using another trusted store** rather than making an HTTP introspection call on every request. Token format alone does not dictate network architecture or revocation guarantees.

## 10. Practical Deployment Scenario and Verification

Consider the system **shopping-web → orders-api → auth.example.test** with requirements:

- The Client only requests **orders:read** for **orders-api**;
- access tokens issued by the AS have short lifetimes;
- when a user revokes a session, all RSes must stop accepting the old token within **at most 15 seconds** per product commitment;
- if the AS temporarily fails, the RS must not grant access without an unexpired verification result.

**A reference implementation** might let the RS cache **active: true** for at most 5 seconds and never past exp, have the AS synchronize revocation state within defined bounds, have the RS authenticate over TLS and introspection, and have every API check scope/audience/data permissions. **A 5-second TTL alone does not prove the 15-second requirement**: total AS sync lag, RS dispersion, gateway caches, and in-flight request durations must still be measured.

### Test Scenario Table

| Scenario | Outcome to Confirm |
|---|---|
| Active token, right audience/scope, right order owner | RS serves the request. |
| Active token but audience is billing-api | RS rejects the request. |
| Active token but missing orders:read | RS rejects due to missing scope. |
| Active token, right scope, but order belongs to someone else | RS rejects per business authorization. |
| Introspection returns HTTP 200 with active: false | RS rejects the token; does not treat HTTP 200 as authentication success. |
| Token expires while cache entry still has TTL | RS disallows use past exp. |
| Token revoked while an RS has an active: true cache | Rejection latency stays within published limits. |
| Multiple RSes across regions have different cache timings | All meet revocation time according to the slowest node. |
| Introspection endpoint times out and cache has expired | RS denies access; clear dependency error is reported. |
| RS sends wrong introspection credentials | AS rejects; RS does not skip checks and raises a config alert. |
| Client receives 401 and refresh token was revoked | Client stops token request loop, requests re-authorization when appropriate. |
| Client receives 403 insufficient_scope | Client does not assume refreshing the same permissions will fix it. |

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “The Client sends the token directly to the AS so the AS permits the API request.” | In the standard flow, the Client sends the access token to the **RS**; the RS decides and may query the AS via introspection. |
| “Introspection is a step the Client is required to perform.” | This is usually an **RS ↔ AS** exchange; the endpoint is protected and authorized. |
| “The RS can trust an opaque string because it looks random.” | String appearance does not prove a token is valid; a trusted verification source is required. |
| “HTTP 200 from introspection means permitted.” | The RS must check **active**, scope, audience, and data permissions. |
| “Revoking a token at the AS immediately blocks every request.” | Still depends on caching, state synchronization, and checks at the RS. |
| “AS timeout means the token was revoked.” | This is an **unable to verify** error, requiring dependency error handling and fail closed. |
| “Client Credentials is user login.” | This is a grant for an eligible Client using the application's own permissions. |
| “JWTs never need the AS after token issuance.” | JWTs may still need key updates, session/revocation checks, or introspection depending on design. |

## 12. Self-Check Questions

1. In the shopping-web, orders-api, and auth.example.test system, which component **issues tokens**, which **receives Bearer tokens**, and which **calls introspection**?
2. Why is an **active: true** result insufficient for the RS to return data for order 123?
3. Sketch the Authorization Code + PKCE flow from when the user clicks “View order” until the RS returns data, clearly marking where **state**, **code_verifier**, and the **opaque access token** are used.
4. When the AS returns HTTP 200 with **active: false**, what must the RS return and how should the Client handle it?
5. If the RS has a 30-second unexpired introspection cache and the token is revoked right after a successful cache fill, what can happen when the Client calls the API again?
6. Why does the Client adding scope itself to an API request not create new permissions?
7. How does the Client Credentials flow differ from Authorization Code + PKCE in components and steps?
8. The introspection endpoint times out, yet the client still holds a token within expires_in: may the RS let it pass? Why?
9. What types of information must be kept confidential on the **Client ↔ AS**, **Client ↔ RS**, and **RS ↔ AS** connections?
10. If replacing opaque tokens with self-verifying JWTs, which part of the RS ↔ AS flow can change and how does that affect token revocation?

**Key takeaway:** The OAuth 2.0 flow with opaque access tokens connects the **Client requesting and using tokens**, the **AS issuing and managing tokens**, and the **RS protecting APIs and deciding access permissions**. Introspection is the trusted channel for the RS to learn token status, yet actual access permissions still depend on **scope, audience, and business authorization**. Flow security is further determined by connection protection, cache bounds, revocation handling, and response when the AS fails.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
