# Active vs. Inactive Tokens

## Learning objectives

After this lesson, you can:

- Explain the meaning of **`active: true`** and **`active: false`** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), without mistaking **HTTP 200** for a valid token.
- Identify cases where **expired**, **revoked**, **non-existent**, **not yet allowed for use**, or **caller not permitted to know about the token** can lead to an inactive result.
- Distinguish **token validity status** from whether the token has **scope**, **audience**, or **permission on a specific resource**.
- Properly handle introspection responses that are **invalid**, **unreachable**, or **rejected due to the Resource Server's credentials**, instead of wrongly assigning `active: false`.
- Analyze the impact of **caching**, **lifetime**, **revocation**, and **sync lag** on when a Resource Server stops accepting an opaque access token.
- Design authorization flows, HTTP errors, and tests for APIs with clear security and resilience requirements.

## 1. What question does active/inactive status answer?

In OAuth 2.0, a **Client** receives an **access token** issued by an **Authorization Server (AS)** and uses the token to call a **Resource Server (RS)**. For an **opaque access token**, the RS cannot rely on the token string structure to know whether it exists, is unexpired, or has been revoked. The RS commonly uses **OAuth 2.0 Token Introspection**, standardized by **RFC 7662**, to ask the AS.

A central question of introspection is:

> **"Is the presented token currently active at the time of AS evaluation and within this caller's context?"**

The AS replies with the **`active`** field, which is a **required Boolean value** in a successful introspection response:

~~~json
{"active": true}
~~~

or:

~~~json
{"active": false}
~~~

**`active: true` is not synonymous with "the request is permitted to access the API".** It is only the first condition. The RS still must cross-check audience, scope, lifetime, other constraints, and permissions on the business object.

**`active: false` does not necessarily mean "the token was just revoked".** It can reflect many situations and usually does not reveal the exact cause.

### Roles in the flow

| Component | Function | Allowed to decide token active on its own? |
|---|---|---|
| **Client** | Requests and uses access tokens via APIs. | No. Client only knows token response, local state, and RS/AS errors. |
| **Authorization Server** | Issues, manages state, and enforces token policies. | Authoritative to evaluate and answer via introspection. |
| **Resource Server** | Receives tokens, verifies validity, enforces API permissions. | Relies on AS results or designed trusted verification mechanism; decides **whether to allow or reject the request**. |
| **Resource Owner** | Subject with authority over data when the flow involves a user. | Can request revocation/logout; does not directly send introspection results. |

## 2. Reading introspection requests and responses

Suppose **shopping-web** calls **orders-api** with an opaque token. The Resource Server is trustedly configured to call **auth.example.test**.

### Step 1 — Client sends Bearer token to Resource Server

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_7Xr9vQ2mL5pB8nT4
Accept: application/json
~~~

The string `opq_7Xr9vQ2mL5pB8nT4` is an **illustrative value**, not a real valid token. The prefix `opq_` is not an OAuth requirement and holds no proof of validity.

### Step 2 — RS queries the Authorization Server

Per RFC 7662, the introspection endpoint supports **HTTP POST** with an **application/x-www-form-urlencoded** body.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_7Xr9vQ2mL5pB8nT4&token_type_hint=access_token
~~~

- **`token`** is a required parameter; in real implementations the token value must be **form URL-encoded**.
- **`token_type_hint`** is an optional hint to assist AS lookup, **not proof** that the token belongs to the specified type.
- **RS's credential** is used by the AS to authenticate/authorize the querying party; the example uses Basic, though the actual method depends on the system.
- The **RS → AS** connection must be protected by **TLS** with AS server verification.
- The introspection endpoint address must come from **trusted configuration**, not from URLs/tokens specified by the Client.

### Step 3 — AS returns status

A response when the token is active may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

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

The example only shows **fields an AS may provide**, not a mandatory schema for every token. RFC 7662 requires only **`active`**; fields such as **scope, aud, sub, client_id, iss, exp, nbf** are optional and may be restricted by the querying RS's permissions.

A response when the token is inactive is typically:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP status 200 can accompany both outcomes.** It notifies that the endpoint processed the query successfully, **not that the Client's resource access permission was approved**.

## 3. When is a token considered active?

Under RFC 7662, `active: true` means the token is **currently in effect** as evaluated by the AS at introspection time, including conditions that the AS issued/recognizes the token, the token is unexpired and unrevoked, along with any additional checks enforced by the AS.

Example token record at the AS:

~~~text
token_handle:   opq_7Xr9vQ2mL5pB8nT4
client_id:      shopping-web
subject:        user-42
scope:          orders:read
audience:       orders-api
issued_at:      10:00:00
expires_at:     10:10:00
revoked:        false
~~~

If the RS introspects at **10:03:00** and all AS-enforced conditions pass, the AS can return **`active: true`**. However, this is **not the final verdict** for the API request because:

1. The token may be active yet issued for a **different API**.
2. The token may lack the endpoint's **required scope**.
3. The subject may lack permission on **order 123**.
4. If the token is sender-constrained, the RS must still verify **binding proof** per configured protocol.
5. The AS response may have been cached: active information from an earlier check might no longer hold at the current request time.

### From `active: true` to a permitted request

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspection hoặc cache còn hạn"]
    B --> C{"Có phản hồi tin cậy?"}
    C -->|"Không"| X["Không cấp quyền<br/>Xử lý lỗi phụ thuộc"]
    C -->|"Có"| D{"active === true?"}
    D -->|"Không"| I["401 invalid_token"]
    D -->|"Có"| E{"Audience và thời hạn hợp lệ?"}
    E -->|"Không"| I
    E -->|"Có"| F{"Đủ scope cần thiết?"}
    F -->|"Không"| S["403 insufficient_scope"]
    F -->|"Có"| G{"Đủ quyền dữ liệu và ràng buộc khác?"}
    G -->|"Không"| R["403/404 theo chính sách"]
    G -->|"Có"| H["Xử lý API"]
~~~

For example, a token has `active: true`, `aud: ["orders-api"]`, `scope: "orders:read"`, `sub: "user-42"`. The request **GET /orders/123** is only permitted if **user-42** owns that order or is granted read permission under business rules.

If the AS omits a field that the RS **mandatorily** needs for evaluation, the RS must have a **pre-designed trusted binding** or **reject**. Never interpret the absence of **scope** or **audience** as unlimited permissions.

## 4. When is a token considered inactive?

Upon receiving `active: false` from a valid and trusted introspection endpoint, the RS must treat the token as **inactive** and reject its use in the request under consideration.

Common causes include:

| Situation | Example | How RS should understand |
|---|---|---|
| **Token expired** | Token lives 10 minutes; RS asks after expiration. | No longer valid; do not accept. |
| **Token revoked early** | User reports lost device; AS revokes session/token. | No longer valid even though expected lifetime has not ended. |
| **Token does not exist** | Client sends self-made string, one-char typo, or unrecognized token. | AS does not recognize token in lookup context. |
| **Token not yet permitted for use** | Token has an effective-start constraint or has not met activation policy. | AS may consider token inactive at query time. |
| **Querying party not allowed to know token** | RS is not permitted to query tokens of another protection domain. | AS may return inactive to avoid information disclosure. |
| **AS policy terminates validity** | Session, account, or token grant was invalidated per AS policy. | Result depends on AS logic; when inactive, RS rejects token. |

**RFC 7662 does not require the AS to reveal the reason for `active: false`**. For inactive tokens, the AS typically returns only `{"active":false}`, avoiding leaking token existence, owner, or metadata.

Therefore, **do not build Clients or RSs relying on a field like `revoked_reason` always being present**. If the business wants cause analysis, rely on internal AS audit systems with proper access controls rather than exposing sensitive details via introspection.

### An inactive token is not synonymous with "definitely revoked"

Suppose two requests both receive HTTP 401 from orders-api:

- Request A carries a **naturally expired** token.
- Request B carries a **token revoked due to lost device**.

In both cases, introspection can return **`active: false`**. The RS can return **`invalid_token`** in the Bearer challenge, yet has no basis from this response alone to tell the Client "token was revoked due to a security incident".

### Active token yet rejected request remains a separate branch

Conversely, the three cases below **do not necessarily make a token inactive**:

| Scenario | Can token be active? | Why is the request rejected? |
|---|---|---|
| Token for `payments-api` sent to `orders-api` | Yes, in the token management system. | **Wrong audience** for the current RS. |
| Token only has `orders:read`; Client calls `POST /orders` | Yes. | **Missing scope** `orders:write`. |
| Token has right audience and scope, yet Client views someone else's order | Yes. | **Insufficient business permission** for the resource object. |

The AS **may** return inactive when checking by caller context or audience binding, yet the RS **must not assume** this replaces enforcing the API's own policies. Separating **token validity** from **authorization** helps handle errors and auditing accurately.

## 5. Difference between inactive and unable to verify

One dangerous design flaw is lumping **all unsuccessful responses** into `active: false`, or conversely, allowing requests automatically when the AS is unavailable.

| Introspection call result | Meaning | Safe behavior at RS |
|---|---|---|
| HTTP 200 + JSON `{"active":true}` | AS confirms token is active. | Continue checking scope, audience, lifetime, and business permissions. |
| HTTP 200 + JSON `{"active":false}` | AS confirms token is inactive. | Reject token, usually HTTP 401. |
| HTTP 200 but missing `active` | Response violates required schema. | **Do not grant access**; handle as verification/protocol error. |
| HTTP 200 + `{"active":"true"}` | Type mismatch: string instead of Boolean. | **Do not coerce to true**; handle schema error. |
| HTTP 401 from introspection endpoint | RS may have failed to authenticate properly to AS. | Do not conclude token was revoked; fix RS credential/config. |
| HTTP 403 from introspection endpoint | RS may lack query permission. | Do not treat as a valid inactive result. |
| HTTP 429 or 5xx | Service overloaded or failing. | Do not grant access without an unexpired/trusted result; bounded retry. |
| Timeout, TLS error, dropped connection | No status evidence. | **Fail closed**; report dependency error if appropriate. |

**Four operational states to distinguish in code:**

~~~text
INTROSPECTION_ACTIVE    -> Có kết quả tin cậy, active === true
INTROSPECTION_INACTIVE  -> Có kết quả tin cậy, active === false
INTROSPECTION_ERROR     -> Không có kết quả tin cậy do timeout/5xx/auth/schema
NO_TOKEN               -> Request chưa trình credential Bearer
~~~

Distinguishing them helps the RS return meaningful errors and monitor incident root causes.

### Why type checking matters

Example flawed implementation:

~~~text
if response.active:
    allow()
~~~

In some languages, the string `"false"` or `"true"` is considered "truthy", leading to **erroneously granting access**. Check for the **exact Boolean `true` value**:

~~~text
if response.active === true:
    continueAuthorization()
else if response.active === false:
    rejectInvalidToken()
else:
    rejectMalformedIntrospectionResponse()
~~~

If the response is empty, malformed JSON, or missing active, **do not default the token to active**. To ensure reliability, also check content type per contract, bound response size, and handle only trusted AS sources.

## 6. HTTP codes returned to the Client from the Resource Server

Per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), Resource Servers use the Bearer challenge when handling missing or invalid access tokens.

| Condition at RS | Usually appropriate HTTP | Message |
|---|---|---|
| No access token on resource requiring authentication | **401 Unauthorized** | Bearer challenge; typically omit error details for unauthenticated requests. |
| Trusted introspection returns `active: false` | **401 Unauthorized** | Can use `error="invalid_token"`. |
| Token active yet **scope** does not satisfy endpoint requirement | **403 Forbidden** | Can use `error="insufficient_scope"`. |
| Token active yet lacks permission on a specific object | **403** or **404** per policy | Reject due to business permissions, not necessarily inactive token. |
| AS/introspection unavailable or broken response | Often **503 Service Unavailable** | Unable to verify error; avoid concluding token is wrong. |

Example inactive token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example active token lacking scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

Example RS unable to verify due to introspection timeout:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

The 503 JSON body above is an **API illustrative convention**, not a mandatory response of RFC 7662. Never include raw access tokens, refresh tokens, client secrets, RS credentials, or sensitive details from the AS in error messages.

## 7. When a token transitions from active to inactive

In a normal lifecycle, a token can transition to inactive when it expires or is revoked early.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Cho phép sử dụng khi đạt chính sách
    Issued --> Inactive: Không được kích hoạt / bị thu hồi
    Active --> Expired: Tới thời hạn
    Active --> Revoked: Thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]
~~~

The diagram is an **illustrative model**, not a mandatory state machine of the OAuth standard. A token may be issued active immediately; some real states are derived from session/authorization policies rather than a dedicated status column.

### 7.1. Expiration

An access token has a lifetime defined by the AS. For example, a token issued at **10:00** with `expires_in = 600` seconds can no longer be used by **10:10** without special time policies.

The Client can track expiration from the token response, while the RS still must check validity against a trusted source. If introspection returns `exp`, the RS can use that timestamp to bound caching; `exp` is in **Unix timestamp seconds**, not milliseconds.

### 7.2. Revocation

A user reports a lost device at **10:03**; the AS revokes the token or session. In an ideal introspection system without caching, the RS queries again after the AS state updates and receives **`active: false`**.

**RFC 7009** defines the Token Revocation Endpoint for authorized Clients to request token revocation from the AS. That is a **state-changing** action; introspection per RFC 7662 is a **state-querying** action. The two endpoints serve different roles.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: API request với token
    RS->>AS: Introspection
    AS-->>RS: active: true
    RS-->>C: Dữ liệu nếu đủ quyền
    Note over AS: Token hoặc phiên bị thu hồi
    C->>RS: API request với token cũ
    RS->>AS: Introspection mới (sau khi cache hết hạn)
    AS-->>RS: active: false
    RS-->>C: 401 invalid_token
~~~

**Revoking a refresh token** usually stops obtaining new access tokens with that refresh token, yet **does not automatically invalidate all already-issued access tokens**. This depends on how the AS manages tokens, session state, and how the RS verifies.

### 7.3. An invalidated session vs. tokens across multiple systems

If a session is locked, AS policy may render all related tokens inactive upon introspection. However, different RSs may hold caches with different TTLs; the AS may also have lagging replicas and data zones.

Therefore, distinguish **when the AS makes the revocation decision** from **when every RS stops accepting**. When a system commits to "revoke within at most N seconds", both must be measured.

## 8. Caching: when the AS is already inactive yet the RS still sees active

To reduce introspection load, an RS can cache **`active: true`** responses briefly. The trade-off is: a revoked token **may still be accepted by the RS** while the cache remains valid.

### Timeline example

Suppose a token expires at **10:10:00** and introspection cache has a **30-second** TTL:

| Time | AS | RS |
|---|---|---|
| **10:02:00** | Token active. | Queries introspection, receives `active: true`, caches until 10:02:30. |
| **10:02:05** | AS revokes token, transitions to inactive. | Has not received revocation event yet. |
| **10:02:06** | Token already inactive at AS. | May still accept using unexpired active:true cache. |
| **10:02:30** | AS returns inactive. | Cache expires; re-introspects and rejects. |

If other conditions pass, the RS may accept the old token for **nearly 25 more seconds** after the AS revoked it, even though the AS worked properly. With multiple RSs or gateway caches, the worst-case boundary may differ.

### Bounding TTL by lifetime

If introspection returns `exp`:

~~~text
remainingTokenLifetime = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remainingTokenLifetime)
~~~

Requirements:

- Never cache `active: true` **past token expiration time**.
- Use proper time units and account for clock skew per policy.
- Cache by matching **issuer/AS, RS, tenant, and introspection context** when they can alter metadata.
- Never let network failures automatically extend the TTL of an expired result.
- If the AS **does not provide `exp`**, enforce a finite TTL per AS/RS contract; never assume indefinitely active.
- Choose TTL based on revocation requirements, not just requests/second.

**Caching `active: false` results** can reduce useless repeated queries, yet also requires a short TTL, appropriate context, and clear policy. Never cache HTTP 5xx, endpoint 401, or broken JSON under the `inactive` label; those are **verification errors**, not inactive-token responses.

### Multi-region scenario

~~~mermaid
flowchart LR
    AS["AS: token đã bị thu hồi"] --> A["RS-A<br/>cache hết hạn"]
    AS --> B["RS-B<br/>cache còn hạn"]
    A --> X["Từ chối token"]
    B --> Y["Có thể tạm chấp nhận token"]
~~~

When designing multi-region systems, **the slowest node** determines the revocation-awareness commitment. Account for caches at API gateways, RSs, AS data partitions, event synchronization, and requests already authorized prior to revocation.

## 9. Handling AS/introspection failures: do not default to active or inactive

Token introspection introduces an online dependency between RS and AS. When the AS temporarily fails, the RS must ensure **no access is granted to unverified requests**.

A safe decision model:

~~~text
request -> lấy Bearer token
  |
  +-- Không có token ----------> 401
  |
  +-- Có token
        |
        +-- Cache còn hạn và tin cậy ----> tiếp tục kiểm tra quyền
        |
        +-- Cần introspection
              |
              +-- HTTP 200, active:true ---> kiểm tra quyền
              +-- HTTP 200, active:false --> 401 invalid_token
              +-- Timeout/401-AS/5xx/schema hỏng
                    |
                    +--> không có kết quả tin cậy
                    +--> không cấp quyền, lỗi phụ thuộc phù hợp (ví dụ 503)
~~~

**Fail closed** here means not granting access when valid authentication evidence is absent. This does not necessarily mean the final Client response is always HTTP 401: a dependency error like 503 usually expresses more accurately when **verification cannot be performed**.

Operational measures:

1. Set **finite timeouts** for connecting and waiting for AS responses.
2. Use **bounded retries and backoff**; avoid retry storms overloading the AS further.
3. Use connection pooling, concurrency limits, and circuit breakers per operational goals.
4. Track **active:true/false** ratios, **cache hit/miss**, timeouts, TLS errors, RS credential errors, schema errors, and revocation lag.
5. Never write raw tokens or RS authentication details into logs/tracing.
6. Test one-way network partitions, lagging AS replicas, and mid-request cache expiration.

Some systems, due to service-continuity requirements, may choose to **use caches past TTL when the AS fails**. This is a **security exception** requiring approval, specific time/scope bounds, and risk evaluation for accepting revoked tokens; **it must not be treated as a safe default** for sensitive transactions.

## 10. Comparing active/inactive for opaque tokens and JWTs

An opaque access token is typically a **handle** to state managed by the AS. A signed JWT access token can carry claims such as `iss`, `aud`, `exp`, `scope` and be verified locally by the RS.

| Criterion | Opaque token + introspection | JWT + local verification |
|---|---|---|
| Common validity signal | **`active`** result returned by AS. | Verified signature and claims, especially lifetime and issuer/audience bindings. |
| Detecting early revocation | Sees `active: false` when RS queries fresh state. | Not automatically detected from signature/`exp` alone; needs denylist, session state, events, or introspection. |
| Runtime AS dependency | Possible; caching reduces call frequency. | May not need to call AS on every request if trusted keys/config are available. |
| What risk does caching create? | Caching `active: true` delays revocation detection. | Caching denylist/session state or token lifetime delays revocation. |
| Scope, audience, and data permissions | RS still must verify independently. | RS still must verify independently. |

**JWTs are not "unrevocable"**: an RS can look up state or introspect a JWT if the AS supports it. **Opaque tokens are also not automatically revoked instantaneously**: if the RS holds stale active caches, the RS decision may not yet reflect the AS.

Thus, effective validity observed at the RS is the product of **verification mechanism + lifetime + caching + state lag + failure policy**, not just the token string format.

## 11. Illustrative API design: orders-api

Sample system:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Required permission for GET /orders/{id}:** `orders:read`.
- **Expected audience:** `orders-api`.
- **Data permission:** user only reads their own orders or validly shared orders.

### Pseudocode distinguishing four branches

~~~text
authorizeReadOrder(request):
    token = extractExactlyOneBearerToken(request)
    if token is missing:
        return 401 with Bearer challenge
    if token syntax invalid:
        return 400 invalid_request

    try:
        result = getValidIntrospectionCache(token, trustedRSContext)
        if result is absent:
            result = introspectTrustedAS(token)
            validateSchema(result)
            storeApprovedTTL(result)
    catch timeout, AS_auth_error, invalid_JSON, dependency_error:
        recordOperationalFailureWithoutToken()
        return 503 Service Unavailable

    if result.active === false:
        return 401 invalid_token

    if result.active !== true:
        return 503 Service Unavailable  // sai schema, không có xác minh tin cậy

    if result.exp exists and now >= result.exp:
        return 401 invalid_token

    if not validAudience(result, "orders-api"):
        return 401 invalid_token

    if not hasScope(result.scope, "orders:read"):
        return 403 insufficient_scope

    if not userCanReadOrder(result.sub, request.orderId):
        return 403 Forbidden

    return processOrderRequest()
~~~

The code above is **policy-descriptive pseudocode**, not production middleware. When applying it, handle nbf if present, sender constraints if required by the token, cookies/CSRF depending on architecture, Bearer challenge mechanics, and multi-AS contexts. Most importantly: **introspection errors must never turn into "active"**, and **active must never turn into "full permission for every resource"**.

### Behavior test matrix

| Input and AS response | Logic state | Expectation |
|---|---|---|
| No Bearer token | NO_TOKEN | RS requests authentication, usually 401. |
| Non-existent random token, AS returns `active: false` | INACTIVE | 401 invalid_token. |
| Expired token, AS returns `active: false` | INACTIVE | 401 invalid_token. |
| Revoked token, AS returns `active: false` | INACTIVE | 401 invalid_token. |
| AS returns HTTP 200 with `active: true`, right audience/scope, right data permission | ACTIVE + AUTHORIZED | Allow request. |
| AS returns `active: true`, wrong audience | ACTIVE yet wrong RS | Reject. |
| AS returns `active: true`, missing scope | ACTIVE yet insufficient endpoint permission | 403 insufficient_scope. |
| AS returns `active: true`, right scope yet no permission on order | ACTIVE yet insufficient data permission | 403/404 per policy. |
| AS returns `active: "false"` (string) | ERROR: wrong schema | Do not grant access, report dependency/protocol error. |
| AS returns HTTP 200 yet missing `active` | ERROR: wrong schema | Do not grant access. |
| AS returns HTTP 401 due to wrong RS credentials | ERROR: RS-AS authentication | Do not treat token as inactive; report operational error. |
| AS timeout, cache expired | ERROR: dependency unavailable | Fail closed; possibly 503. |
| Newly revoked token while active cache still has TTL | State visible at RS may be stale | Verify acceptance window fits commitment. |
| Token not yet expired yet AS returns inactive due to session policy | INACTIVE | Do not accept merely because `expires_in` hasn't elapsed. |

### Practice evaluating revocation targets

Suppose the product requires: **"Every RS must reject a revoked token within at most 10 seconds after the AS records the revocation."**

Simply setting introspection cache to **5 seconds** does not guarantee the requirement if the AS has cross-region sync lag or gateways also cache. The engineering team must clarify:

- When the **10-second** timer starts and how requests authorized prior to revocation are handled.
- AS latency to update the state store and replicas.
- Cache TTL at each gateway/RS; how long active metadata is allowed to be kept.
- Cache update/invalidation mechanism and how lost revocation events are handled.
- Fail-closed policy on AS errors and how lag is measured at the slowest instance.

A requirement testable with concrete numbers is far more valuable than saying "opaque tokens support immediate revocation".

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "HTTP 200 from introspection means the token is active." | **`active`** is the validity signal; HTTP 200 also accompanies `active: false`. |
| "`active: false` is definitely due to revocation." | Could be expired, non-existent, or AS disallowing the caller from knowing the token. |
| "AS returning HTTP 401 means the token is invalid." | Could be **RS authenticating wrongly when calling introspection**; no trusted token result exists. |
| "`active: "true"` is the same as `active: true`." | No: the field must be **Boolean**, never coerced to allow. |
| "An active token can be used at every API." | Still must check **audience**, scope, and data policies. |
| "Missing scope automatically makes the token inactive." | Token can be active while the request lacks permission; usually handled as 403. |
| "Client still holds the token so it is still active." | AS can revoke tokens even if the Client hasn't deleted its local token. |
| "Revocation at the AS is recognized immediately by every RS." | Still depends on caching, state propagation, and multi-node architecture. |
| "On AS timeout, use stale cache results indefinitely." | Expired cache carries risk; by default do not grant access without trusted verification. |
| "JWTs cannot be considered inactive." | JWTs can also be introspected or checked against additional state if AS/RS implements it. |

## 13. Self-check questions

1. According to RFC 7662, what is the **required field** in a successful introspection response and what data type does it have?
2. The AS returns **HTTP 200** with `{"active":false}`. May the RS allow reading the API? Why?
3. Why is `active: false` insufficient to conclude the token was just revoked?
4. An `active: true` token with audience **payments-api** is sent to **orders-api**. How should the RS handle it?
5. A token is active with the right audience, yet only has `orders:read`. The Client calls an endpoint requiring `orders:write`. Is this a validity error or an authorization error?
6. The Resource Server calls introspection and gets HTTP 401 due to wrong RS credentials. Should it return `invalid_token` to the Client citing a revoked token?
7. Why can checking `if (response.active)` be dangerous if the JSON contains `"active":"false"`?
8. The RS caches `active:true` for 60 seconds; the AS revokes the token right after a successful cache entry. How large can the window be during which the token is still accepted?
9. A token has `expires_in=600` yet the AS revoked it after 1 minute. Why might the Client still hold the token string while the RS must reject it?
10. Which scenarios should lead to HTTP 401, 403, and 503 on the RS side?
11. If the AS omits `aud` while orders-api needs to restrict audience, may the RS accept it by default?
12. To commit to revocation within 5 seconds across all RSs, besides cache TTL, which components need bounds and testing?

**Takeaway:** **`active: true`** tells that the AS considers the token active in the inspection context, **`active: false`** tells that it is inactive. **Cause cannot be inferred from inactive** and **access rights cannot be inferred from active**. The Resource Server must rely on introspection responses that are **trusted and schema-compliant**, check **audience, scope, lifetime, and business permissions**, and handle **caching, revocation, and AS connection errors** consistently.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
