# The exp Field

> **Chapter:** Introspection response  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Learning Objectives:** Understand accurately the meaning, data type, and usage of the **exp** field in an OAuth 2.0 Token Introspection response; handle time limits of **opaque access tokens** at the Resource Server, distinguish **exp** from **active**, **expires_in**, **iat**, and **nbf**; design caching, revocation detection, scope/audience checking, and safe error handling.

## 1. Why Does the Resource Server Need the exp Field?

When a Client sends an **opaque access token** to a Resource Server (RS), the RS **cannot read the token string to know when it expires**. The Authorization Server (AS) manages token issuance and status. The RS typically calls the **introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) to retrieve verification information.

A successful response for an active token might look like:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Here, **exp** tells the RS **the latest timestamp at which the token is permitted to remain valid** according to metadata provided by the AS. With the values above:

- **iat = 1893455100:** 31/12/2029 at 23:45:00 UTC.
- **exp = 1893456000:** 01/01/2030 at 00:00:00 UTC.
- The span is **900 seconds = 15 minutes**.
- If the token has not been revoked or invalidated early, the RS can accept it **before**, but not **at or after**, the exp timestamp when all other conditions are valid.

**exp is a time boundary, not the entire authorization conclusion.** A token still before exp can still be revoked, have the wrong audience, lack scope, not be allowed at the current RS, or lack permission to access a specific record.

This lesson focuses on **how to understand and use the exp field**. The examples about caching and permissions aim to clarify why comparing exp must be placed within the complete opaque token verification process.

## 2. Definition of exp per RFC 7662

In [RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), **exp** is an **optional** property in the introspection response. It is described as an **integer timestamp**, measured in the **number of seconds since 00:00:00 UTC on 01/01/1970**, indicating when the token expires with semantics corresponding to the **exp** claim of JWT in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4).

Core properties:

| Property | Meaning |
|---|---|
| **JSON Name** | **exp** (lowercase, exact field name) |
| **Type per RFC 7662** | Integer timestamp, in JSON a **number**, not a string |
| **Unit** | **Seconds**, not milliseconds |
| **Epoch Origin** | 00:00:00 UTC on 01/01/1970 (Unix epoch) |
| **Meaning** | The point on or after which the token may no longer be accepted by time limit |
| **Requirement** | **Optional** in the introspection response |
| **Trust Source** | AS provides metadata after RS queries a protected introspection endpoint |
| **RS Responsibility** | Enforce expiration policy and continue checking audience, scope, and business permissions |

In OAuth introspection:

- **active** is the **required** Boolean property of the response per RFC 7662.
- **exp** is an **optional** property, which may appear when the AS has and permits publishing expiration information.
- Having **exp** does not replace checking **active**.
- Lacking **exp** also does **not** mean the token lives forever.

### 2.1. Correct and incorrect data type examples

~~~json
{
  "active": true,
  "exp": 1893456000
}
~~~

This is the JSON integer representation matching the description in RFC 7662.

~~~json
{
  "active": true,
  "exp": "1893456000"
}
~~~

This is a **character string**, not a JSON integer. The RS should not blindly accept this data type when the introspection contract specifies an integer. Schema validation per the AS contract is required, avoiding arbitrary type coercion that introduces verification bugs.

~~~json
{
  "active": true,
  "exp": 1893456000000
}
~~~

This is an example of a **millisecond** value, **1,000 times** larger than the correct value. If a system interprets it as seconds, the token may be treated as valid for a very long time. The AS and RS must use **the same unit** and validate time reasonableness.

Do not use date-time strings like **"2030-01-01T00:00:00Z"** in the exp field itself unless a separate profile/extension changes the contract; per RFC 7662, exp is an integer timestamp. It can be converted to ISO 8601 for **display, safe logging, or testing**, but do not change the standard wire format type.

### 2.2. exp is not a secret string to decode

In an opaque token, the access token value might look like:

~~~text
c5L8qN3wP9aV2mK7xH4rT1zE6uJ0sB8dY5fG2nR4pQ
~~~

The RS cannot find exp by slicing the string, Base64-decoding, or counting characters. **exp resides in trusted metadata** that the RS receives via introspection or an equivalent authorized AS state source.

This distinguishes opaque tokens from digitally signed JWT access tokens: a JWT typically contains exp in its payload, but the RS may only trust that claim **after verifying the signature, issuer, audience, and required checks**. Never read an unverified JWT and use exp as grounds to grant access.

## 3. Boundary Rule: Is the Token Expired at exp?

The time rule can be expressed as follows:

~~~text
Token chưa hết hạn theo exp: now < exp
Token đến hạn hoặc quá hạn: now >= exp
~~~

**now** here must be a reliable current time, expressed in the **same epoch seconds unit** as exp. Per [RFC 7519, section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4), the current time must be **before** exp; this phrasing serves as the basis for exp semantics in introspection.

Example:

| Verification time (UTC) | Compared to exp = 00:00:00 | Status by exp alone |
|---|---|---|
| 31/12/2029 23:59:58 | 2 seconds remaining | Not expired |
| 31/12/2029 23:59:59 | 1 second remaining | Not expired |
| **01/01/2030 00:00:00** | **Exactly equal to exp** | **Expired** |
| 01/01/2030 00:00:01 | 1 second past | Expired |
| 01/01/2030 00:05:00 | 5 minutes past | Expired |

Before expiration **does not automatically mean allowed**: the RS must still know the token is active, has the right audience, sufficient scope, and data permissions.

### 3.1. Recommended condition

An illustrative expression for the RS:

~~~text
permit_request =
    trusted_introspection_response
    AND active == true
    AND (exp is absent under explicitly approved policy OR now < exp)
    AND audience_matches_resource_server
    AND required_scopes_are_present
    AND domain_authorization_allows_resource
~~~

If RS policy **requires exp**, the "exp is absent" branch must lead to **rejection**, never inferring unlimited validity.

For high-risk services, explicitly choose **token state freshness**, cache TTL, and revocation capability; do not let each microservice silently add a grace period after exp.

### 3.2. Does clock skew tolerance change exp?

The AS and RS may differ by a few seconds in clock time. Some systems accept a small leeway to avoid falsely rejecting still-valid tokens. However, **leeway changes the token acceptance window**, especially when it allows continued acceptance past exp.

For opaque token systems:

- Synchronize time with a reliable mechanism and monitor clock drift.
- Prefer **capping cache before exp** and rejecting conservatively when the clock is uncertain.
- If policy includes leeway, define clear bounds, security rationale, and AS–RS consistency tests.
- Do not automatically add **30 seconds, 1 minute, or 5 minutes** just because "the network is slow".
- If introspection returns **active = false**, never use leeway to turn it into active true.

**Fail closed** is the foundation: never extend token validity just because the RS cannot verify the current state.

## 4. Comparing exp, expires_in, iat, nbf, and active

Time-related fields are easily confused when Client and RS both use OAuth 2.0.

| Field | Where does it usually appear? | Unit/type | What question does it answer? |
|---|---|---|---|
| **expires_in** | **Token endpoint** response | Duration in **seconds** | Approximately how long was the Client told the token will live? |
| **exp** | Introspection metadata or JWT claim | Epoch timestamp in **seconds** | At what point does the token expire? |
| **iat** | Introspection metadata or JWT claim | Epoch timestamp | When was the token issued? |
| **nbf** | Some metadata/token profiles | Epoch timestamp | Before what point may the token not be used? |
| **active** | Introspection response | **Boolean** | Does the AS confirm the token is currently active in the inspection context? |

In RFC 7662, **active** is required; **exp**, **iat**, **nbf**, and much other metadata are optional. The AS can use nbf and exp when determining active, but the RS should not assume every AS publishes them.

### 4.1. expires_in: relative lifetime for the Client

Example token endpoint response:

~~~json
{
  "access_token": "opaque-token-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** means the lifetime announced at issuance is approximately **900 seconds**, not a Unix epoch timestamp. The Client uses it to **proactively request a new token before expiration**.

The RS **must not trust an expires_in value self-sent by the Client in an API request**. The RS receives the opaque token and verifies its status via the AS or a trusted state source.

### 4.2. exp: absolute timestamp for limiting acceptance

Example introspection:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

With this metadata, the RS can compute remaining time:

~~~text
remaining_seconds = exp - now_epoch_seconds
~~~

If the result is **<= 0**, the token has expired per the exp field. If positive, the RS only knows the token is **not yet expired per exp**; that is not yet enough to conclude all access permissions are valid.

### 4.3. iat: issuance time, does not replace exp

If the response has:

~~~json
{
  "iat": 1893455100,
  "exp": 1893456000,
  "active": true
}
~~~

One can compute the expected span between the two timestamps as 900 seconds. However, **iat alone** does not say what TTL the AS issued the token with and does not prove the token has not been revoked.

Do not set **exp = iat + 15 minutes** on your own if the AS contract does not guarantee that fixed TTL.

### 4.4. nbf: not accepted before which point

If the AS provides **nbf**, the RS can enforce a policy only accepting the token from that point onward. The condition can be:

~~~text
nbf <= now < exp
~~~

The two timestamps serve different purposes: **nbf** bounds the start, while **exp** bounds the end. A token with nbf in the future must not be used yet even if exp is far away. However, **nbf is optional**; the RS must not assume it is always present.

### 4.5. active: state conclusion, not just an exp comparison

The AS may return:

~~~json
{"active": false}
~~~

Reasons may include:

- The token has expired.
- The token was revoked before expiration.
- The token does not exist or is invalid.
- The token is not considered active in the caller's context.
- Other state conditions defined by the AS.

**active=false does not require including exp or the inactive reason.** Avoid assuming active=false solely means "token expired".

Conversely, **active=true** does not mean the token can be used at every RS: audience, scope, and business permissions must still be checked.

## 5. How Does exp Appear in an Introspection Response?

### 5.1. Basic flow with an opaque token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api (Resource Server)
    participant K as Introspection cache
    participant A as Authorization Server

    C->>R: GET /orders + Bearer opaque token
    R->>K: Tìm metadata token trong ngữ cảnh RS
    alt Cache hit và metadata còn hiệu lực
        K-->>R: active, exp, aud, scope...
    else Cache miss/TTL hết hạn
        R->>A: POST /introspect, RS được xác thực
        alt AS phản hồi thành công
            A-->>R: 200 + active, exp (nếu có), metadata
            R->>K: Cache theo TTL giới hạn
        else AS timeout hoặc lỗi
            A--xR: Không xác minh được
            R-->>C: Lỗi tạm thời, không cấp quyền
        end
    end
    R->>R: Kiểm tra active, exp, aud, scope
    R->>R: Kiểm tra quyền trên đơn hàng
    R-->>C: Cho phép hoặc từ chối
~~~

In this flow, **exp is metadata inside a source-verified result**, not a property the Client has the right to set itself.

### 5.2. Introspection request

Example per RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-reference&token_type_hint=access_token
~~~

The AS must have a mechanism to **authenticate or authorize the introspection caller**, so the endpoint does not become a place to probe tokens and metadata. **Authorization: Basic** is only one example; the AS may support mTLS, JWT client assertions, or another endpoint access control mechanism.

**token** in the form body is **the token being queried**. It does not itself prove that the caller has permission to introspect. Query only a configured AS endpoint verified reliably over TLS; never take the introspection URL from Client input to prevent token/credential leakage.

### 5.3. Response when token is active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

The **active=true** conclusion from the AS and the **exp** timestamp are **two conditions** that the RS can check independently. The remaining metadata helps the RS enforce scope/audience and resource permissions.

### 5.4. Response when token is expired or inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
~~~

If the AS determines the token is expired, normally it will no longer be considered active. The AS is not required to reveal exp in an inactive response, and returning **active=false** is enough for the RS to reject the token.

**Do not** require the AS to always return the exp of an expired token so the RS can interpret the reason itself. Returning only active=false can be a deliberate choice to minimize information disclosure to the caller.

### 5.5. HTTP 200 does not mean the token is unexpired

An HTTP **200 OK** response only says the introspection request was processed successfully by the AS at the protocol layer. If the JSON contains **active=false**, the token **is not accepted**. Conversely, 401/403 from the introspection endpoint can be an authentication/authorization error of the **Resource Server** when calling the AS, not proof that the Client's access token has expired.

The RS should distinguish:

| Signal from AS | Meaning for RS |
|---|---|
| **200, active=true, future exp** | Grounds to continue verifying audience, scope, permissions |
| **200, active=true, past exp** | Contradictory time metadata; reject per policy and alert |
| **200, active=false** | Token is not confirmed active by AS; reject |
| **200, active=true, missing exp** | Apply specific policy for missing metadata; never assume forever |
| **401/403 introspection** | Cannot verify due to caller credentials/permissions; handle infra/policy error |
| **Timeout or 5xx** | Unknown whether token is valid; fail closed when lacking valid cache |

## 6. What If the Response Has No exp?

**This is a structurally valid case under RFC 7662.** exp is optional, so the RS must not be designed with a parser that always crashes when exp is absent.

Example:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

The AS may have a mechanism to determine active from its state store without publishing absolute expiration to the RS. In that case, the RS needs **an explicit verification contract**.

### 6.1. Option A: require exp as mandatory per product policy

A high-risk API may mandate: **the RS only accepts an active=true introspection result when metadata has a valid exp**.

~~~text
if exp is missing:
    reject according to the resource-server's metadata policy
~~~

This is a stricter policy than the RFC 7662 minimum requirement. It must be clarified with the AS and Client so active tokens are not unexpectedly rejected due to missing exp.

If exp is required as a security condition, never fill in a fake timestamp like **now + 24 hours** when the field is missing.

### 6.2. Option B: rely on active per AS contract, restrict caching

Some systems accept **active=true** without exp because:

- The AS guarantees **active** already reflects expiration, revocation, and related constraints.
- The RS is authenticated and receives information only for the right audience/context.
- Introspection runs frequently enough or caching has a **very short TTL within the risk budget**.
- The RS still verifies **audience, scope, and resource permissions**.

If exp is not returned, the RS **does not know the remaining lifetime**. Therefore, it cannot guarantee mathematically that an active=true cache entry will expire before the exact moment the token expires. It may be necessary to **introspect every request** for sensitive actions or ask the AS to add exp.

**Key point:** the RFC allows omitting exp, but practical security depends on the verification contract and tolerance for stale state information.

### 6.3. Do not try to decode the opaque token to look for exp

A flawed design:

~~~text
Introspection không trả exp.
RS thử Base64url-decode access token.
Nếu không thấy exp, cho phép vô thời hạn.
~~~

An opaque token has no standard claim structure that the RS is permitted to trust. Authorization decisions must rely on **trusted metadata**, not guesswork from the string.

## 7. Validating Data Type and Reasonableness of exp

A production system must treat the introspection response as **data received from an out-of-process component**, even if the AS belongs to the same organization. The RS should verify:

1. **Trusted source:** HTTPS, certificate/server identity, configured issuer and endpoint.
2. **Schema:** active is Boolean; exp if present is an integer timestamp; other metadata matches expected types.
3. **Unit:** exp is used in **Unix seconds**, not mistakenly compared with milliseconds.
4. **Bounds:** value does not overflow runtime numeric types; enforce response size and parser limits.
5. **Reasonableness:** exp in the past when active=true is a contradiction that must be rejected; abnormal time fields must be logged.
6. **Context:** metadata corresponds to the right token and RS/issuer under check, not mistakenly reusing another cache result.
7. **Policy-required fields:** audience/scope/exp may be optional per RFC but mandatory in the internal contract.

### 7.1. Common data errors

| Received data | Error/risk | Safe handling |
|---|---|---|
| **"exp": "1893456000"** | String type instead of number | Do not automatically treat as valid; check schema/contract |
| **"exp": 1893456000000** | Appears to be milliseconds | Do not auto-convert "for convenience"; alert contract mismatch |
| **"exp": null** | Missing or wrong type per policy | Handle as missing/invalid per policy |
| **"exp": -1** | Timestamp far in the past | Token expired by time |
| **"exp": 0** | Unix epoch origin | Long expired |
| **"exp": 2147483648** | Exceeds signed 32-bit limit | Use sufficiently wide type; avoid overflow flipping sign |
| **"exp": 1893456000.5** | Not an integer as described by RFC 7662 | Reject or handle per verified extension contract |
| **"exp": 999999999999999999** | Abnormal and may lose precision | Check bounds and policy, do not grant access by default |
| **active=true, exp in past** | Contradictory info | Reject, alert AS/cache/clock error |
| **active=false, exp in future** | May have been revoked early | Still reject because active=false |

The RS should not "fix" AS bugs by automatically multiplying/dividing by 1,000 or coercing every type to a number. That masks contract mismatches and can create **token lifetime extension vulnerabilities**.

### 7.2. Preventing the Year 2038 bug and numeric precision issues

Unix timestamps in seconds will exceed signed 32-bit integer range after 2038. Use **sufficiently wide** time or integer types when processing metadata. In JavaScript, modern epoch seconds are integers representable accurately within safe Number range, but bounds should still be checked for abnormal values; never convert to signed 32-bit via bitwise operators.

### 7.3. RS time source

The RS should use a synchronized system clock to compare **now** with exp. For per-process cache TTL, a **monotonic clock** can be used to measure remaining cache validity duration and avoid wall-clock jumps affecting TTL.

However, **exp is an absolute UTC timestamp**: do not compare directly against a monotonic clock with a different epoch origin. Convert properly when computing **remaining = exp - now_epoch_seconds**.

## 8. exp Is a Hard Limit of Introspection Caching

Introspection helps the RS verify opaque tokens, but calling the AS on every request adds latency and load. The RS can cache verified metadata, yet **must never use caching to extend token validity past exp**.

### 8.1. Maximum TTL when exp is present

Suppose:

~~~text
Token exp: 00:00:00 UTC
Thời điểm RS kiểm tra: 23:59:40 UTC
Còn lại: 20 giây
TTL cache theo policy: 60 giây
Biên an toàn đồng hồ: 3 giây

TTL cache thực dùng = max(0, min(60, 20 - 3))
                     = 17 giây
~~~

Conceptual formula:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(policy_max_ttl, remaining - safety_margin)
)
~~~

**TTL = 0** means **do not cache the active=true result further**; it does not automatically mean the token must be rejected if the request time is still before exp and introspection just verified active=true. The decision to accept the request still depends on policies checking active, expiration, audience, scope, and object permissions.

### 8.2. Always check exp when using cache

A classic bug:

~~~text
23:59:40  AS trả active=true, exp=00:00:00.
23:59:40  RS lưu cache active=true với TTL 60 giây.
00:00:05  RS đọc cache và cho phép vì chỉ kiểm tra active.
~~~

Even though the AS behaved properly, the RS continued accepting an expired token. Fix:

- **Cap cache TTL by remaining lifetime.**
- **Re-check exp from metadata right at decision time**, even on cache hits.
- If a token expires mid-request, have a clear policy for long requests, streaming, or actions executed after initial validation.
- Track and monitor expired cache entries, wrong TTLs, and clock drift.

### 8.3. Suitable cache-key model

The cache key should properly distinguish token and verification context:

~~~text
cache_key = HMAC(cache_secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

In real implementations, encode/concatenate components unambiguously. Do not use raw bearer tokens as easily readable or logged keys, and do not use just the first few token characters due to collision risks returning wrong metadata.

When different Resource Servers share a cache, avoid reusing an introspection result of **orders-api** for **payments-api** if the two APIs have different audiences or permissions.

### 8.4. Cache lifetime is not token lifetime

Suppose exp has 15 minutes left while cache policy only allows 20 seconds. After 20 seconds, **the cache expires**, though **the token has not necessarily expired**. The RS must introspect again or use another trusted source.

Conversely, if cache policy is 20 minutes while exp only has 3 minutes left, the token **expires first**, so the cache must not increase token lifespan.

| Concept | Purpose | Can it extend the token? |
|---|---|---|
| **Token TTL / exp** | Limits how long the credential can be accepted | No |
| **Positive cache TTL** | Reduces introspection frequency for verified tokens | No |
| **Negative cache TTL** | Reduces repeated checks for inactive/invalid tokens | No |
| **Request timeout** | Limits time waiting on AS | No |
| **Client refresh threshold** | Proactively requests a new token before expiry | No |

### 8.5. exp does not eliminate revocation detection latency

A token may have 10 minutes before exp yet the AS can **revoke it immediately** due to token leak or permission withdrawal. If the RS cached active=true, it may not learn of the revocation until the cache expires or an invalidation event arrives.

**exp tells the RS the expiration boundary**, whereas **TTL/invalidation limits the latency of detecting early state changes**. Two distinct risks require two corresponding mechanisms.

## 9. Relationship Between exp and active in the Token Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Token được phép dùng
    Active --> Expired: now >= exp
    Active --> Revoked: Thu hồi trước exp
    Active --> Invalidated: Grant hoặc policy thay đổi
    Expired --> [*]
    Revoked --> [*]
    Invalidated --> [*]
    note right of Active
      active=true chỉ khi AS xác nhận
      trong ngữ cảnh token được kiểm tra
    end note
~~~

The diagram depicts logic, without requiring the AS to use identical state names in its database.

### 9.1. active=false even when exp is still in the future

Example:

~~~json
{
  "active": false
}
~~~

A token can be revoked with many minutes remaining before exp. Therefore, **a future exp can never override active=false**.

### 9.2. active=true but exp has passed

Inconsistent example:

~~~json
{
  "active": true,
  "exp": 1893456000
}
~~~

If the RS verifies at **00:00:05 UTC on 01/01/2030**, the time condition fails. The RS should **reject the token**, and log the issue for investigation: AS/RS clock skew, stale cache, buggy AS active computation, or inconsistent metadata.

Never use active=true to ignore an expired exp if policy requires checking exp.

### 9.3. exp passed before the RS calls the AS again

If the RS holds cached metadata with exp, it does not need to wait for a new active=false response to know the token has expired by time. The comparison **now >= exp** itself provides grounds for rejection. This is an important operational benefit of the AS publishing exp to the RS.

### 9.4. Revocation policy can depend on many conditions

The AS can mark a token inactive when:

- The token reaches exp.
- The client is locked or the grant is revoked.
- The user withdraws consent or the account is disabled per policy.
- The access token is detected as leaked or revoked via the revocation endpoint.
- The token is not recognized in the querying Resource Server/tenant context.

Do not assume **logout always revokes all access tokens** in every system; that is an implementation decision. Whatever the cause, **the RS must never allow active=false merely because exp has not arrived**.

## 10. Checking exp Together with Scope, Audience, and Data Permissions

An unexpired token may still have to be rejected because it was issued for another API or lacks scope.

Suppose **orders-api** requires:

~~~text
issuer expected = https://auth.example.vn
audience needed = orders-api
scope needed = orders:read
domain policy   = user có quyền xem đơn hàng cụ thể
~~~

AS returns:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["payments-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Even though the current time is before exp, orders-api **must reject** because **the audience does not match**.

Another example:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

This token can pass token-level validation, yet if the Client calls **GET /orders/order-123** and user-42 lacks permission to view that order, the Resource API **must still reject per object-level permission**.

### 10.1. Scope/audience may be optional in RFC but mandatory in policy

RFC 7662 does not require every response to have **aud** or **scope**. If the Resource API needs them to make decisions, specify in the contract with the AS:

- The AS returns the required metadata; or
- The AS guarantees an **equivalent trust binding** based on the authenticated RS's context.

Lacking both metadata and equivalent binding, **active=true cannot be treated as sufficient**.

### 10.2. Why can't we only check exp?

A flawed filter:

~~~text
if current_time < response.exp:
    allow_everything()
~~~

This check skips **active, issuer, audience, scope, data permissions, and revocation**. A revoked token still has a future exp, or a token meant for payments-api may still be unexpired.

A safe decision must combine all conditions per the RS–AS contract, rather than using exp as a signature or standalone access right.

## 11. Resource Server Pseudocode for Handling exp Properly

The example below describes the **logic** in an RS using opaque tokens. Introspection, cache, and caller authentication functions must be implemented with trusted libraries; this is **not a complete production library**.

~~~python
def verify_orders_token(raw_token, now_epoch_seconds):
    if not raw_token or not valid_bearer_length(raw_token):
        return reject(401, "invalid_token")

    # Cấu hình tin cậy: không chọn introspection endpoint từ input Client.
    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v4",
    }
    key = safe_hmac_cache_key(raw_token, context)
    info = validated_introspection_cache.get_valid(key, now_epoch_seconds)

    if info is None:
        try:
            info = trusted_as.introspect(
                raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, UpstreamError, CallerCredentialError):
            # Không thể xác minh: không đồng nghĩa token đã hết hạn.
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(info):
            return reject(503, "invalid_introspection_response")

        # Kiểm tra kiểu trước khi tính TTL; không thực hiện phép trừ
        # trên exp là chuỗi, null hoặc Boolean.
        if "exp" in info and type(info["exp"]) is not int:
            return reject(503, "invalid_introspection_response")

        if info.get("active") is True:
            exp = info.get("exp")
            if exp is not None:
                remaining = exp - now_epoch_seconds
                cache_ttl = max(0, min(20, remaining - 2))
            else:
                # Chỉ được dùng nếu policy cho phép active=true không có exp.
                cache_ttl = 0
        else:
            # Có thể cache inactive rất ngắn, có giới hạn chống lạm dụng.
            cache_ttl = 3

        if cache_ttl > 0:
            validated_introspection_cache.put(
                key, info, ttl_seconds=cache_ttl
            )

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if exp is None:
        if require_exp_by_policy():
            return reject(401, "invalid_token")
        # Nếu policy cho phép thiếu exp, dựa vào active mới xác minh,
        # cùng ràng buộc audience/scope; không coi token sống vô thời hạn.
    else:
        if type(exp) is not int:
            return reject(503, "invalid_introspection_response")
        if now_epoch_seconds >= exp:
            return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    return continue_to_order_resource_authorization(info.get("sub"))
~~~

**Key points:**

- **type(exp) is int** only illustrates integer checking in Python, avoiding mistaking **bool** for int due to Python inheritance; real systems must have strict parsers/schemas.
- Response data and trust must be validated **before caching**; token metadata must bind to the right issuer/audience/context.
- Numbers **300 ms, 20 seconds, 2 seconds, 3 seconds** are examples, not RFC-mandated TTLs/timeouts.
- Pseudocode does not express full HTTP **WWW-Authenticate**, TLS validation, payload limits, single-flight, circuit breakers, and data object permissions.
- When exp is absent, the example chooses **not to cache active=true**; another policy might use an agreed short TTL. The decision must derive from the AS–RS contract.
- **Never** use an introspection error to invent a new exp timestamp or extend expired cache entries.

### 11.1. A dedicated function for cache TTL

Time logic can be encapsulated into an easily testable function:

~~~python
def calculate_positive_cache_ttl(
    exp_seconds: int,
    now_seconds: int,
    policy_max_seconds: int,
    safety_margin_seconds: int,
) -> int:
    if type(exp_seconds) is not int:
        raise ValueError("exp must be integer seconds")
    if policy_max_seconds < 0 or safety_margin_seconds < 0:
        raise ValueError("TTL policy values must be nonnegative")

    remaining = exp_seconds - now_seconds
    return max(
        0,
        min(policy_max_seconds, remaining - safety_margin_seconds),
    )
~~~

Example:

~~~text
exp = 1893456000
now = 1893455980
policy_max = 60
safety_margin = 3

result = 17 seconds
~~~

This is only a TTL calculation for already verified metadata cache. **It does not prove the token has access permission**.

## 12. Does the Client Need to Know Introspection's exp?

In the standard OAuth model:

- The **Client** receives the **token endpoint** response, which may contain **expires_in**.
- The **RS** receives the **introspection endpoint** response, which may contain **exp**.
- The AS manages actual expiration and can revoke tokens before expiration.

The Client usually **does not need and should not be permitted to call introspection just to get exp**, unless the AS permits it for a policy reason. Instead, the Client uses expires_in to proactively request a new token via an allowed grant or refresh token.

Example:

~~~text
14:00:00  Client nhận access token, expires_in = 900.
14:14:00  Client chủ động xin access token mới (dự phòng 60 giây).
14:15:00  Token cũ tới hạn theo AS.
14:15:10  Client không được tiếp tục dùng token cũ chỉ vì session UI còn mở.
~~~

**expires_in is relative information for the Client to schedule.** The Client cannot extend exp by altering its local clock, modifying expires_in in state, or self-sending a new exp value to the Resource API.

If the Client receives **401 invalid_token** from the RS, one handling option is to obtain a new token via a valid mechanism and perform a bounded retry. However, 401 does not always mean "expired"; it could also be wrong audience or revoked token. Do not create an infinite refresh loop.

## 13. Monitoring and Incident Handling Related to exp

### 13.1. Incident: AS returns active=true after exp

**Symptom:** RS receives active=true metadata yet the comparison now >= exp evaluates true.

**Possible causes:** AS/RS clock skew, buggy AS active calculation, out-of-sync state data, or stale cache entry.

**Action:** reject token; emit security log with request ID, issuer, and error type, **do not log raw token**; measure clock drift; compare response time from AS and cache configuration.

### 13.2. Incident: token treated as valid for thousands of years

**Symptom:** received exp is **1893456000000** instead of **1893456000**.

**Cause:** AS returns milliseconds while RS interprets as seconds, or parser auto-converts units wrongly.

**Action:** agree on epoch seconds per RFC 7662 contract, validate schema/bounds, reject abnormal data, and fix issuer/adapter; never grant access by guessing units.

### 13.3. Incident: API rejects even though token was just issued

**Symptom:** new token has active=true yet exp appears already past at the RS.

**Cause:** RS clock runs fast, AS used wrong local timezone when converting to epoch, exp mistakenly recorded in milliseconds/seconds, or inconsistent issuance data.

**Action:** check UTC time on AS and RS, synchronize time sources, compare expires_in against issued_at/expires_at records, monitor abnormal metadata rates. Do not add a large leeway to mask bugs.

### 13.4. Incident: token already expired yet API still returns 200

**Symptom:** RS caches **active=true** without checking exp on cache hits.

**Action:** always check exp on the cache path, cap TTL by remaining exp, add tests at **now = exp** and **now > exp**; audit distributed caches across all regions.

### 13.5. Incident: introspection timeout mistaken for token expired

**Symptom:** when AS is slow, RS returns 401 invalid_token and Clients refresh simultaneously, increasing load on the AS.

**Action:** clearly distinguish **token confirmed inactive by AS** from **unable to verify due to infrastructure error**. Without valid cache, RS fails closed with an appropriate temporary error, without arbitrarily allowing tokens or forcing Clients into infinite refreshes.

## 14. Test Scenario Suite for the exp Field

| Case | Metadata / condition | Expected result |
|---|---|---|
| Before expiration | active=true, now < exp | Passes expiration check; continue checking audience/scope/permissions |
| **Exactly at exp** | active=true, now = exp | **Reject due to expiration** |
| Past expiration | active=true, now > exp | Reject and alert inconsistent metadata if appropriate |
| AS returns inactive | active=false, no exp | Reject, do not infer reason |
| Revoked before expiration | active=false even though exp logically in future | Reject |
| exp missing and policy requires | active=true, no exp | Reject per policy |
| exp missing but policy permits | active=true, no exp | Accept only per AS contract; short cache/no cache |
| exp string type | "exp": "1893456000" | Do not coerce type; handle schema error |
| exp in milliseconds | exp = 1893456000000 | Detect contract mismatch, do not treat as valid expiration |
| Negative/zero exp | exp <= 0 | Expired in modern time |
| exp exceeds signed 32-bit | exp = 2147483648 | No overflow by using wide time type |
| active=true and wrong audience | aud only has payments-api | Reject at orders-api |
| active=true, missing scope | Only has orders:read but calls write | Reject operation |
| active=true, valid exp/scope/aud but wrong data permission | Another user owns the order | Reject per domain policy |
| Cache policy 60s, exp 20s left | safety_margin = 3 seconds | Cache active at most 17 seconds |
| Cache entry within TTL yet now >= exp | Cached active=true metadata | Reject |
| AS revokes while active cache still valid | exp not reached yet | Verify revocation latency per TTL/invalidation |
| AS timeout and no valid cache | Cannot obtain fresh metadata | Fail closed, appropriate infra error |
| AS timeout and valid cache exists | Cache right context, now < exp | May use cache if policy permits |
| Severe RS clock drift | AS and RS evaluate differently | Detect/monitor drift, do not fail open |
| Client tries sending exp in API request | Request has self-declared field | Do not trust; use AS metadata |
| New token after refresh | New token has its own exp | Verify independently, do not reuse old token metadata |

### 14.1. Why does boundary testing matter?

Comparison bugs between **<=** and **<** often surface only right at the exp timestamp. The test suite should cover:

~~~text
now = exp - 1 → chưa hết hạn theo exp
now = exp     → hết hạn
now = exp + 1 → hết hạn
~~~

If real time is represented at sub-second precision, clearly define how comparisons and rounding work. Do not arbitrarily floor **now** so that a token is accepted for nearly one extra second past exp. Use appropriate time APIs and test with a controlled fake clock.

### 14.2. Multi-region testing

In systems with multiple AS/RS instances and distributed caches, verify:

- AS issues consistent exp across nodes.
- RS instances in all regions have synchronized clocks.
- Cache entries do not outlive exp due to wrong TTL or clock changes.
- Early revocation is detected within the committed risk budget.
- When AS is unavailable, the system does not invent or extend exp.
- Introspection records for one tenant/issuer/audience are not reused for another tenant/issuer/audience.

## 15. Implementation Checklist for the exp Field

- [ ] Understand exp is an **absolute timestamp in Unix epoch seconds**, not expires_in.
- [ ] Parser accepts a **JSON integer** per RFC 7662; does not coerce strings/milliseconds arbitrarily.
- [ ] Know exp is **optional**; have a clear policy when it is absent.
- [ ] Always distinguish **active=false** from **introspection query errors**.
- [ ] If exp is present, RS rejects when **now >= exp** under strict policy.
- [ ] Monitor clock skew, use reliable UTC sources, and test boundary timestamps.
- [ ] Do not treat active=true as a license to skip exp, scope, or audience.
- [ ] Do not treat future exp as a license to skip active=false/revocation.
- [ ] Trust exp only from **introspection responses or trusted AS state sources**, never from the Client.
- [ ] Cache active=true results with TTL capped by **remaining lifetime** when exp is present.
- [ ] Re-check exp on every use of cached metadata.
- [ ] If exp is missing, choose **require-exp**, direct introspection, or short TTL policy per contract.
- [ ] Cache key includes issuer, audience, tenant, and policy context; never exposes raw bearer token.
- [ ] Distinguish natural expiration from early revocation and bound revocation latency.
- [ ] When AS fails and no valid cached metadata exists, RS **fails closed**.
- [ ] Evaluate numeric types for timestamps past 2038 and abnormal values.
- [ ] Check audience, scope, and per-resource permissions after verifying expiration.
- [ ] Test active=true/false, missing exp, wrong type, now=exp, stale cache, time skew, and outages.

## 16. Self-Check Questions

1. What unit does the **exp** field in an introspection response use, and is it a relative duration or absolute timestamp?
2. According to RFC 7662, is **exp** required? Which field is required?
3. When **now = exp**, is the token still allowed to be used under a strict expiration check?
4. How does **expires_in** at the token endpoint differ from **exp** in introspection?
5. Why is **iat** insufficient to infer exp without a reliable TTL contract?
6. An AS returns active=false yet the token's exp is logically in the future. What should the RS do?
7. An AS returns active=true yet exp is in the past. What should the RS do?
8. Why does a **future exp not replace** checking audience, scope, and record permissions?
9. When the AS does not return exp, what policy options can the RS apply?
10. Why must caching active=true be capped by remaining exp, even if cache policy allows longer?
11. How do cache lifetime and token lifetime differ?
12. How should an RS handle exp in milliseconds or as a character string?
13. When introspection times out, may the RS automatically treat the token as valid because an expired cache's exp was in the future?
14. Can detection latency for early-revoked tokens be solved using exp alone?
15. Why can comparing epoch milliseconds with epoch seconds create a serious security flaw?

**Key takeaway:** **exp** in an introspection response is an **absolute expiration timestamp in Unix epoch seconds**; it is **optional per RFC 7662** yet very useful for a Resource Server to bound opaque token acceptance and cache TTL. When exp is present, the RS should not accept the token at or after that point; simultaneously it must still check **active, audience, scope, revocation, and resource permissions**. When exp is missing or introspection fails, decisions must rely on **an explicit security contract**, never self-extending or guessing validity.

## Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection, section 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2): active, exp, iat, nbf properties and introspection metadata.
- [RFC 7519 — JSON Web Token (JWT), section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): meaning of the exp expiration timestamp.
- [RFC 6749 — OAuth 2.0 Authorization Framework, section 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1): expires_in in token issuance responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): access token handling and invalid_token errors at the Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): early token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping audience/resource for access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): practices for protecting tokens, permissions, and lifetimes in OAuth 2.0.
