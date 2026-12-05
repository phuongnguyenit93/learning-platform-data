# Audience-Scoped Introspection

## 1. Why must audience be checked when introspecting opaque tokens?

In OAuth 2.0, an **opaque access token** is a credential whose internal structure the Resource Server (RS) does not need to understand. Upon receiving a token, the RS typically asks the **Authorization Server (AS)** via **token introspection** per RFC 7662 to learn whether the token is active and which permissions were granted.

However, an **active** token is not necessarily **permitted for use at the current API**. Consider three components:

- **Orders API:** `https://api.example.com/orders`, requiring scope `orders.read` to read orders.
- **Payments API:** `https://api.example.com/payments`, with its own payment permissions and data.
- **Authorization Server:** `https://auth.example.com`, issuing opaque tokens for both APIs.

A client receives token `A` issued for **Orders API**. The client or an attacker who obtained the token sends `A` to **Payments API**. If Payments API only sees `active: true` and accepts it, a token meant for one service has been **misused at the wrong recipient** (*token substitution*). **Audience** is the constraint that helps prevent this.

**Audience** answers the question: **"Which Resource Servers was this access token issued for?"** It differs from:

- **Scope:** which group of operations the token was granted, e.g., `orders.read`.
- **Issuer:** which Authorization Server issued / is trusted to verify the token.
- **Client:** which application was issued the token, e.g., `shop-web`.
- **Subject:** the user or entity to whom the access is tied, if any.

**Audience-scoped introspection** is how the AS and RS coordinate to accept an opaque token **only when the token is valid and matches the target Resource Server**. It can be implemented by having the AS restrict introspection answers based on the calling RS, by having the RS cross-check trusted `aud` metadata itself, or by combining both.

This lesson belongs to the **Token introspection** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The goal is to understand how to safely verify opaque tokens with scope, audience, lifetime, revocation, caching, and resilience; and to distinguish this online verification path from offline-verified JWT access tokens.

## 2. Five identities and attributes that must not be conflated

| Attribute | Meaning | Example | Who must verify? |
| --- | --- | --- | --- |
| **`iss` / trusted AS** | Trusted issuing or verification source | `https://auth.example.com` | RS must trust the right AS/tenant |
| **`client_id`** | Client that received the token | `shop-web` | Recorded by AS; used by RS if policy requires |
| **`sub`** | Subject associated with the token, when present | `user-42` | Interpreted by RS per grant/contract |
| **`scope`** | Granted group of operation permissions | `orders.read` | RS compares against endpoint-required scopes |
| **`aud`** | Target resource/API of the token | `https://api.example.com/orders` | RS compares against configured audience |

Introspection example:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

In this case, `client_id=shop-web` **does not mean** `shop-web` is the audience, and `scope=orders.read` **does not replace** the token being issued for Orders API. The same scope name can exist across different APIs.

With the `client_credentials` grant, the token can represent a **service** rather than an end user. Do not force `sub` to be a user ID if the issuance contract does not state so; `aud` still must match the target API.

**Important note from RFC 7662:** in the introspection response, the required field is **`active`** (Boolean); `aud`, `iss`, `scope`, `sub`, and other metadata are **optional**. Therefore, if the RS needs `aud`, returning and interpreting `aud` must be an **explicit integration contract with the AS**, never assuming every AS returns this field.

## 3. Audience appears from token issuance time

Audience should not be guessed while the RS is handling a request. Ideally, the AS decides the target API **right at issuance** and attaches that binding to the token record.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Token Store
    participant O as Orders API
    C->>AS: Xin token + scope=orders.read + resource=Orders API
    AS->>AS: Kiểm tra grant/client/consent, resource, scope
    AS->>ST: Lưu opaque token -> aud=Orders, scope, exp, status
    AS-->>C: access_token + token_type + expires_in
    C->>O: Authorization: Bearer opaque-token
    O->>AS: Introspection bằng danh tính Orders API
    AS->>ST: Kiểm tra trạng thái và metadata token
    AS-->>O: active, aud, scope, exp ...
    O->>O: Kiểm tra đúng aud + scope + quyền đơn hàng
    O-->>C: Trả kết quả khi đủ điều kiện
~~~

### 3.1. Resource indicator per RFC 8707

RFC 8707 defines the **`resource`** parameter for the client to **indicate the intended resource to access**, if supported by the AS. Example for a confidential client calling the token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

The AS must check:

1. Is the client authenticated and permitted to use `client_credentials`?
2. Is the resource indicator valid and within the Resource Servers the client is allowed to access?
3. Is scope `orders.read` granted for **that resource**?
4. Are lifetime, sender constraints, and additional policies met?

With Authorization Code + PKCE, `resource` can appear in the authorization request if supported by the AS; handling resource indicators at each step must obey the grant rules and RFC 8707. The AS may also have a registered **default resource** or its own policy if the client omits `resource`. **There is no universal rule that omitting `resource` makes a token usable at every API.**

**Warning:** `resource` is a **client request**, not confirmation that the audience was granted. The AS must validate and decide the actual resource/audience. The RS must not accept a token merely because the client once sent `resource=Orders API`.

### 3.2. Audience binding in the Token Store

Example opaque reference token model:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[key] = {
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-88",
    scope: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

This is an **illustrative design**, not a standard-mandated Token Store structure. The AS can store reference tokens, use HMAC/digests as indexes, or use another internal token mechanism. Whichever way is used, the token must be unpredictable and audience binding cannot be altered by the client simply by changing headers or parameters.

If a grant creates tokens for multiple distinct resources, the AS can issue **separate tokens per audience** instead of one token usable everywhere. This reduces blast radius when a token is exposed and clarifies permission limits.

## 4. What does an introspection request actually send?

Per RFC 7662, the Resource Server typically uses **POST** to the AS's trusted configured introspection endpoint:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

- **`token`** is the value the RS wants to inspect; it is a sensitive credential.
- **`token_type_hint`** is an optional hint; it does not prove the token is valid.
- **The identity of the querying RS** comes from the introspection authentication/authorization mechanism (e.g., dedicated client credential, mTLS, or JWT assertion per AS contract), **not** from the `client_id` of the token being inspected.
- The RS uses **HTTPS/TLS**, never forwarding tokens to endpoints taken from an unverified token or client-controlled header.

**RFC 7662 does not define a mandatory request parameter named `audience` for the RS to declare audience when introspecting.** In an audience-aware setup, the AS can infer the calling RS from the caller's credential/mTLS/registration. Some products offer extension parameters like `resource` or `audience` at introspection, yet those are **product-specific private contracts** and **must not be assumed as standard capabilities** of RFC 7662.

Do not take an `audience` sent by the client in an HTTP request to Orders API and pass it verbatim as the verification condition. The RS's expected audience must come from **trusted configuration**, such as the registered API identifier.

### Example response when the token is active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "sub": "user-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Timestamps are illustrative only; `iat`/`exp` are Unix timestamps in seconds if returned. `aud` can be a **string** or **array of strings**; `scope` is a string containing space-separated scopes. Aside from `active`, which fields appear in the response depends on the AS and metadata disclosure policy for the RS.

### Inactive token or status must not be disclosed

~~~json
{"active": false}
~~~

Per RFC 7662, when a token does not exist, has expired, was revoked, or the AS cannot/must not disclose status to the caller, it can return `active:false` in an HTTP 200 response. Negative responses should minimize metadata to avoid aiding token scanning.

**Do not treat HTTP 200 as a valid token.** Only when `active` is Boolean `true` **and** appropriate issuer/audience/scope/lifetime/caller checks pass can the token be accepted.

## 5. Two models for enforcing audience-scoped introspection

There are two common approaches, which can be **combined** for defense in depth.

### Model A — Authorization Server filters by querying RS identity

The AS authenticates and authorizes Orders API when the API calls introspection. After looking up the token, the AS determines whether the token was issued for Orders API.

~~~mermaid
flowchart TD
    R[RS đã xác thực gọi introspection] --> C{RS được phép introspect?}
    C -->|Không| ERR[Từ chối caller / Không tiết lộ metadata]
    C -->|Có| T[AS tra token và kiểm tra hiệu lực]
    T --> A{Token có đúng audience của RS?}
    A -->|Không| N[Theo chính sách: active false / Không tiết lộ trạng thái]
    A -->|Có| Y[active true + metadata được phép]
~~~

**Pros:** The AS does not disclose status and permissions of tokens meant for another API; multiple RSs can share one endpoint while maintaining query permission partitioning.

**Limits:** **RFC 7662 does not require the AS to return `active:false` solely because audience does not match.** That is an audience-aware AS policy, requiring explicit design and testing. Another AS might return `active:true` for an active token along with the audience list, leaving the RS to check it.

Even when the AS already filters by caller, the RS should keep a clear **expected audience policy**. If the AS changes configuration or sends unexpected metadata, the RS should not accidentally widen permissions.

### Model B — Resource Server checks `aud` in the trusted response

The AS confirms the token is active and provides `aud`; the RS matches audience against the API's configured identifier.

~~~text
expected_audience = "https://api.example.com/orders"
response = trusted_introspection(token)

require response.active is Boolean true
require response.iss == configured_issuer         # nếu hợp đồng trả iss
require expected_audience in normalize_aud(response.aud)
require token_not_expired_or_not_before_policy(response)

# Sau khi token được chấp nhận:
require "orders.read" in parse_scopes(response.scope)
require caller_may_read_this_order(response, order_id)
~~~

**Pros:** Token acceptance rules live directly at the RS; the RS does not rely on the AS automatically hiding other audiences.

**Limits:** The RS needs trustworthy audience metadata. If the AS omits `aud` while the RS needs to verify audience, **do not substitute client-self-declared data**. Both teams must amend the introspection contract, use another clearly designed RS-caller binding mechanism, or reject the token.

### Which model should be used?

**Combining both** usually builds strong boundaries: the AS only lets authorized RSs query matching tokens and returns minimal metadata; the RS checks `aud` alongside issuer, scope, and business permissions before granting access.

If using **only one** of the two, the contract must specify the exact meaning of `active:true`. For instance, if the AS commits to returning `active:true` **only when** the token was issued for the authenticated RS, the RS can rely on that constraint when `aud` is absent; however, this is an **implementation guarantee that must be tested and configuration-managed**, not an RFC 7662 default.

## 6. Why is `active: true` not a pass for every API?

Suppose token `A` has:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

Payments API also trusts `https://auth.example.com` and has an endpoint allowing read operations. If Payments API only checks `active:true` or searches for string `read` in scope, it may accidentally accept a token meant for Orders API.

**Correct flow at Payments API**:

1. Verify the token through the right AS and Payments API's policy.
2. Check audience from trusted metadata or equivalent audience-aware guarantee: `https://api.example.com/payments` is **not present** in token `A`.
3. Reject the token at Payments API, regardless of `active:true` or matching scope names.

**Scope and audience are two independent conditions.** A token with the right scope yet wrong audience is still invalid for the current API; a token with the right audience yet missing scope still lacks operation permission.

In the Resource Server model, distinguish:

| Condition | Classification | Usually appropriate outcome |
| --- | --- | --- |
| Token inactive, expired, or wrong audience | Token is **not accepted** at this API | HTTP 401, Bearer `invalid_token` when appropriate |
| Token accepted, right audience, yet lacking scope | Token authenticated but **lacks endpoint permission** | HTTP 403, `insufficient_scope` when appropriate |
| Token has right audience/scope yet user does not own record | Insufficient business permission | HTTP 403 or 404 per policy |
| Unable to verify token due to AS timeout/5xx | **Verification/infrastructure error** | Fail closed; may return 503 |

Do not disclose internal audience details or unnecessary token metadata in public error responses.

## 7. Normalizing and matching audience properly

In RFC 7662, `aud`, if present, can be **a string** or an **array of strings**. The RS must normalize allowed data types without **arbitrarily broadening audience semantics**.

~~~text
function normalize_aud(value):
    if value is a nonempty string:
        return {value}
    if value is a nonempty array of strings:
        return set(value)
    return INVALID

audiences = normalize_aud(introspection.aud)
if audiences == INVALID:
    reject("audience_missing_or_malformed")

if configured_exact_audience not in audiences:
    reject("wrong_audience")
~~~

Matching styles to avoid:

- **Substring:** `"/orders" in aud` can accept strings that are not the registered audience.
- **Hostname prefix:** `https://api.example.com` is a prefix of many resources; does not automatically permit all sub-APIs.
- **Uncontrolled wildcard:** `https://*.example.com` or `aud=*` is not a safe audience just because it looks convenient.
- **Arbitrary URI normalization:** stripping paths, changing schemes, adding/removing slashes, or ignoring case without explicit identifier rules.
- **Trusting resource from request:** client sending `X-Audience: Orders API` does not turn a Payments API token into an Orders API token.

The AS and RS should publish **canonical audience identifiers** (URIs or other agreed identifiers), exact matching rules, and how multiple audiences are handled. For example, if the configured audience is `https://api.example.com/orders`, then `https://api.example.com/orders-admin` is **not automatically equivalent**.

### Multi-audience tokens

A token may carry:

~~~json
{
  "active": true,
  "scope": "orders.read reports.read",
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
~~~

Orders API can see the Orders audience, and Reports API can see the Reports audience. However, **both must still verify scopes relevant to their API and business permissions**. Multi-audience tokens widen blast radius upon compromise and can create unpredictable permission interactions.

When there is no compelling requirement, **issuing separate tokens per audience** reduces cross-token abuse. If multiple audiences must be used, the AS needs to evaluate grant scope, consent models, metadata distribution, and revocation policies for each API.

## 8. Authenticating and authorizing the Resource Server at introspection

Audience-aware introspection works better when the AS **knows exactly which RS is asking**. Yet the RS's identity at introspection differs from the token's `client_id`.

Example:

~~~text
token.client_id = "shop-web"                    # OAuth client được cấp token
introspection_caller = "orders-rs"              # RS đang kiểm tra token
token.audience = "https://api.example.com/orders"

allow_introspection only if:
    caller is authenticated
    caller is authorized to introspect relevant token/audience
    response metadata is allowed for caller
~~~

The AS may require the RS to use:

- Dedicated client credentials for introspection; credentials for different RSs should be separated.
- mTLS, private-key JWT, or suitable client authentication if supported by the product.
- Internal network/TLS, rate limits, and caller authorization policies.

**TLS does not replace authorization:** an encrypted connection can still originate from an RS or client not permitted to query tokens. The AS must prevent attackers from using introspection as an **oracle to check which tokens exist, whom they belong to, or what scopes they carry**.

When an RS lacks permission to query a token belonging to another audience, the AS can reject the request per endpoint protection mechanisms or return `active:false` without disclosing metadata per RFC 7662 policy. Distinguish **unauthenticated/unauthorized callers** from **inactive tokens or undisclosed status** so operations remain both safe and easy to troubleshoot.

### Multi-tenant or multi-issuer cases

If the system trusts multiple ASs/tenants, RS configuration must differentiate:

~~~text
Orders API tenant-A:
  trusted_issuer = https://auth-a.example.com
  audience = https://api.example.com/tenant-a/orders

Orders API tenant-B:
  trusted_issuer = https://auth-b.example.com
  audience = https://api.example.com/tenant-b/orders
~~~

Do not accept a token from another AS merely because it has a similar audience. The RS needs to identify the **trusted AS for the request/tenant** via authenticated configuration and routing, rather than relying on an `iss` carried as unverified text by an opaque token.

## 9. Audience, scope, and lifetime must all pass together

Audience determines **where the token is used**, scope determines **what can be done**, and status/expiry determines **whether it is still allowed right now**.

~~~mermaid
flowchart TD
    T[Bearer opaque token] --> I{Introspection đáng tin cậy?}
    I -->|Timeout / lỗi| H[Lỗi hạ tầng, fail closed]
    I -->|Có| A{active true?}
    A -->|Không| R401[401 Token không hợp lệ]
    A -->|Có| U{Issuer + audience đúng?}
    U -->|Không| R401
    U -->|Có| E{Chưa hết hạn và ràng buộc token đạt?}
    E -->|Không| R401
    E -->|Có| S{Scope endpoint đủ?}
    S -->|Không| R403[403 Thiếu scope]
    S -->|Có| B{Quyền trên dữ liệu?}
    B -->|Không| R403
    B -->|Có| OK[Cho xử lý request]
~~~

Example check for request `GET /orders/123`:

~~~text
expected_issuer = "https://auth.example.com"
expected_audience = "https://api.example.com/orders"
required_scope = "orders.read"

result = introspect_or_get_fresh_cached_result(token, trusted_as)

if verification_unavailable(result):
    return 503   # không tạo authentication thành công
if result.active is not true:
    return 401
if not matches_issuer_contract(result, expected_issuer):
    return 401
if not exact_audience_match(result.aud, expected_audience):
    return 401
if not valid_time_and_sender_constraints(result, request):
    return 401

principal = trusted_subject_or_client(result)
if required_scope not in exact_scopes(result.scope):
    return 403
if not owns_order(principal, order_id):
    return 403

return 200
~~~

This is **illustrative pseudocode**. If the AS omits `iss` or `aud` yet the verification mechanism already binds a specific RS/issuer, the verification function must enforce **that exact contract**, rather than skipping the condition without an evaluated alternative.

### Do not turn scope into audience

Some systems use namespaced scopes like `orders.read`. This naming helps identify operation types, yet **is insufficient to prove audience**: permission codes can be mis-issued or reused in another API. Resource/audience should be checked separately per agreed policy.

## 10. What if introspection does not return `aud`?

Because `aud` is optional metadata in RFC 7662, an RS might see a response:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

The RS **should not infer** "the token has `orders.read` so it must be meant for Orders API". Choose a verified design option:

1. **Preferred:** the AS includes `aud` in introspection and the RS matches expected audience against registered identifiers.
2. **Audience-aware introspection contract:** the AS authenticates the RS caller and **commits to returning `active:true` only for tokens directed at that specific RS**. This commitment must have cross-audience tests, authorization configuration, and clear documentation.
3. **Reject tokens when missing required data:** if `aud` is absent and no equivalent trusted mechanism exists, the RS **fails closed** instead of inventing permissions.

Do not patch a missing audience by letting the RS parse the opaque string itself. With opaque tokens, the string has no claim contract to decode. Meanwhile, the AS returning `active:true` does not guarantee right audience unless corresponding policies have been configured and tested.

**Agree on the contract before implementation**:

| Field/mechanism | AS must commit | RS must commit |
| --- | --- | --- |
| `active` | Return Boolean per RFC 7662 | Accept only `true` |
| Audience | Return `aud` **or** enforce caller-based audience-aware policy | Match audience or verify equivalent caller-bound guarantee |
| Scope | Return granted scope per contract for the token | Compare exact scope against required scope |
| Issuer | Right AS, tenant, and configuration source | Trust only authorized endpoints/issuers |
| Lifetime | Provide `exp` if contract requires; reflect expiration in `active` | Do not cache past expiration and verify present time data |
| Revocation | Update state per commitment | Do not accept caches beyond limits |
| Infrastructure errors | Distinguish introspection errors from invalid tokens | Never fail open when verification is missing |

## 11. Introspection caching must separate audience and RS caller

An RS often caches introspection to cut load and latency. However, **results can depend on which RS is asking**. If the AS uses audience-aware filtering, the result of token `A` for Orders API cannot be reused verbatim at Payments API.

### Cross-cache bug example

~~~text
# Sai: dùng chung cache global chỉ theo token
global_cache[token] = {"active": true, "scope": "orders.read"}

# Payments API đọc được result của Orders API
payments_check = global_cache[token]
# Nếu Payments không kiểm tra audience, token Orders có thể bị chấp nhận nhầm.
~~~

Safe design:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
cache_value = validated_introspection_metadata
~~~

If an API serves multiple tenants or multiple audiences, the cache must distinguish the relevant contexts. HMAC for the token in the cache key is a **design choice**, not an OAuth requirement; the aim is to avoid putting raw tokens into logs/metrics and reduce credential leakage risk via cache systems.

### Bounding TTL

Suppose the RS sets a max positive result TTL of **30 seconds**, a clock safety margin of **2 seconds**, and the token has `exp`:

~~~text
ttl = max(0, min(
    30 seconds,
    token_expiry_unix_seconds - current_unix_seconds - 2 seconds
))
~~~

If the token has 12 seconds left before expiration, the TTL in the example is at most **10 seconds**. The numbers above are **illustrative**, not mandatory RFC deadlines.

Principles:

- Cache `active:true` only within bounded TTL and **matching RS/audience/issuer context**.
- When the AS revokes a token, an RS with a positive cache still within TTL may temporarily keep accepting it; **maximum revocation lag** must be agreed upon.
- If the AS omits `exp`, only cache when a clear AS–RS policy exists on TTL and lifetime; choosing not to cache is valid.
- `active:false` responses can be cached very briefly per policy, avoiding false denials from sync lag; **do not cache timeouts, 5xx, or RS auth errors as `active:false`**.
- Never revive expired caches when the AS fails. Never reuse another RS's cache merely because the token text is identical.
- Protect the cache because `sub`, `scope`, and `aud` metadata can be sensitive.

A cache serving **introspection metadata** does not replace order-ownership checks. If ACLs change, the RS must still enforce current data-access policies.

## 12. Token revocation and audience changes

Audience is typically determined **at token issuance**. Do not silently mutate the audience of an already-issued token just to use it at a new API, because:

- The client received the token under a different authorization/consent context.
- RSs may have cached older introspection responses.
- Scopes can have different meanings between two APIs.
- Expanding audience widens blast radius if the token is stolen.

If the system needs to switch target APIs, the safe solution is usually **issuing a new token with the right audience** under new grants and policies; if needed, intentionally revoke the old token.

### Lifetime, revocation, and state at the AS

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp token cho audience đã phê duyệt
    Active --> Expired: Token hết hạn
    Active --> Revoked: Thu hồi token / grant
    Active --> Disabled: Client hoặc grant bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

With opaque reference tokens, the AS can update state in the Token Store. Fresh introspection returns `active:false` when the token is no longer active; however, `active:true` caches at the RS can still create a **revocation-lag window** until TTL expires.

RFC 7009 describes the token revocation endpoint if supported by the AS; details of revoking access tokens, refresh tokens, or entire grants belong to system policy. **Audience does not replace checking lifetime or revocation.**

### Refresh tokens and new resources

A client holding a refresh token is not automatically allowed to request access tokens for a new audience. The AS must verify grant constraints, allowed resources, and approved scopes; never use refresh to escalate privileges or widen audience outside the contract. If access to a new API is needed, a new authorization flow may be required per policy.

## 13. AS or introspection network failure: how to handle?

Audience-aware introspection can become a central dependency: the RS needs an answer from the AS or a valid cache to verify tokens. **Never infer token validity from string format** when the AS fails.

| Situation | Meaning | RS behavior |
| --- | --- | --- |
| AS returns 200, `active:true`, valid aud/issuer/scope | Token accepted per policy | Continue business permission checks |
| AS returns 200, `active:true`, wrong aud | Token is active yet not for this RS | Reject, usually 401 |
| AS returns 200, `active:false` | Token not accepted by AS / status not disclosed | Reject, usually 401 |
| AS returns 401 error due to wrong introspection credential | RS caller is unauthenticated | Do not conclude token invalid; report config/infrastructure error |
| AS timeout/5xx, RS has valid unexpired cache | Prior result exists per policy | May use cache matching issuer/audience and unexpired |
| AS timeout/5xx, no valid cache | Insufficient basis for verification | **Fail closed**; may return 503 |
| AS returns response missing/malformed `aud` when policy requires it | Verification contract unmet | Do not accept; log redacted integration error |
| Token just issued in region A but region B replica has not seen it | Sync error / state lag | Monitor replication lag; do not guess access approval |

An operational strategy should have:

- HTTPS connections, clear timeouts, **bounded** retries, connection pooling, and circuit breakers.
- HA for AS, introspection endpoint, and Token Store, paired with data consistency/replication strategy.
- Rate limiting and protection of introspection against token probing or denial of service.
- Monitoring p95/p99 latency, 200/401/5xx rates, `active:false`, `wrong_audience` errors at RS, cache hits, and revocation lag.
- Never log raw Bearer tokens, RS credentials, refresh tokens, or full responses containing personal data.

**Fail closed** protects data: when unable to verify and lacking a valid cache, the RS does not grant access. However, **distinguish infrastructure errors** from tokens known to be invalid so operations, alerting, and retries work properly.

## 14. Practical example with Spring Security Resource Server

Spring Security supports opaque tokens via an introspection mechanism. Preliminary configuration example in `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

This is an illustrative Spring Boot/Spring Security example; exact API names may vary across versions. Introspection credentials belong to the **Resource Server**, and must come from a secret manager or secure runtime config; never hardcode into repositories or embed in browsers.

In common setups, the framework may map `scope="orders.read"` to authority `SCOPE_orders.read`. Endpoint example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

**Configuring only scope as above does not prove `aud` was checked.** Audience and issuer must be enforced at the authentication boundary or a mandatory validation component. An `OpaqueTokenIntrospector` with additional checks can be equipped:

~~~text
function introspect_and_validate(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    aud = normalize_aud(principal.attributes["aud"])

    if aud invalid or EXPECTED_ORDERS_AUDIENCE not in aud:
        throw InvalidBearerTokenException("invalid_token")

    if principal attributes do not meet issuer/time/sender contract:
        throw InvalidBearerTokenException("invalid_token")

    return principal  # authorities chỉ ánh xạ từ granted scope tin cậy
~~~

The snippet above is **pseudocode**, not directly compilable Java. When implementing a wrapper:

- The AS contract must define whether `aud` is a string or array and how it maps to attributes.
- Validation must run **before authentication is recognized**, not solely inside a controller that could be bypassed.
- Do not use an `aud` value added by the client in the request in place of `aud` from the AS.
- Different endpoints or different tenants must have matching expected audiences; never use one wrong constant for all APIs.
- The business layer continues checking permissions for specific orders, not just scopes.

### What NOT to do?

~~~text
# KHÔNG an toàn:
if introspection.active:
    authentication = authenticated(
        principal=introspection.sub,
        authorities=all_introspection_scopes
    )
    allow_any_api()
~~~

`active:true` does not automatically mean the token was issued for every RS or every operation. With JWT access tokens, the RS can verify signature and `aud` offline; with opaque tokens, the RS must rely on introspection or a trusted state mechanism, yet **audience binding remains a necessary condition** in both designs.

## 15. Case study: Orders API, Payments API, and shared introspection

Suppose the same AS serves:

- `orders-rs` — audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- `payments-rs` — audience `https://api.example.com/payments`, scopes `payments.read`/`payments.charge`.
- `shop-web` — user-interactive client, using Authorization Code + PKCE.
- `settlement-worker` — confidential client using Client Credentials for Payments API.

### Scenario A — Client uses the right token

The AS issues token `T1` for Orders API, scope `orders.read`, audience Orders, expiring in 15 minutes. `shop-web` uses `T1` to call `GET /orders/123`; Orders API introspects using identity `orders-rs` and gets `active:true`, `aud=Orders`. The RS additionally checks the subject's permission on order 123 and returns the result.

### Scenario B — Orders token sent to Payments

The Client sends `T1` to Payments API. The AS may:

- With **audience-aware filtering**, return `active:false` or a non-disclosing status response to `payments-rs` per policy.
- With **metadata-providing introspection**, return `active:true` with `aud=Orders`; Payments API **rejects it itself** because expected audience is Payments.

Both models can be safe **if the contract is properly enforced**. Never require every AS to mandatorily use the first approach.

### Scenario C — Payments token exposed

Token `T2` received by `settlement-worker` for Payments API may still be `active:true`. If exposed, an attacker cannot extend it to Orders API when both RSs verify audience properly. Yet if `T2` is a Bearer token, the attacker **can still attempt to use it at Payments API** while valid. Protecting tokens, short lifetimes, least-privilege scopes, and sender-constraining where appropriate remain necessary.

### Scenario D — AS loses connectivity

Orders API gets no introspection response. If the `T1` cache for Orders API **has not exceeded TTL**, the RS can use it per policy, still checking `exp`/scope and business permissions. If cache is expired or missing, **do not allow the request merely because `T1` has a familiar prefix**.

## 16. Mandatory integration test matrix

| Scenario | Response/condition | Expected behavior |
| --- | --- | --- |
| Valid Orders token, right audience and scope | `active:true`, `aud=Orders`, `orders.read` | Orders API passes token/scope layer, continues business permissions |
| Orders token sent to Payments, AS returns `active:false` by caller | `active:false` | Payments API rejects |
| Orders token sent to Payments, AS returns `active:true` and `aud=Orders` | Wrong audience | Payments API rejects |
| Token has matching scope yet wrong audience | `active:true`, wrong `aud` | RS rejects, does not use scope to bypass audience |
| Token has right audience yet missing required scope | `active:true`, missing scope | RS rejects operation, usually HTTP 403 |
| Token has right audience/scope yet does not own resource | Valid token, wrong ACL | RS rejects per business permissions |
| Expired or revoked token | `active:false` | RS rejects |
| AS omits `aud`, RS contract requires `aud` | Missing metadata | RS does not accept; reports integration error |
| AS omits `aud`, explicit caller-bound active contract exists | `active:true` exclusively for right RS | RS uses only under tested guarantee |
| String `aud` | `aud="https://api.example.com/orders"` | RS handles supported type properly |
| Multi-element array `aud` | Array contains expected audience | RS checks exact membership, still checks scope |
| `aud` is object/null/unexpected type | Malformed metadata | RS rejects, does not guess |
| Audience only matches prefix or substring | `.../orders-admin` instead of `.../orders` | RS rejects |
| Tenant A issuer token sent to tenant B | Wrong issuer/context | RS does not accept |
| Unauthorized introspection caller | 401/403 or hidden result per policy | AS discloses no metadata; RS creates no successful authentication |
| Cached Orders result read by Payments | Wrong RS context cache | Test proves no cross-use |
| AS timeout and right-audience cache still within TTL | No new response | RS may use cache per policy, still checking expiry |
| AS timeout and expired-TTL cache | Unable to verify | Fail closed, possibly HTTP 503 |
| AS returns HTTP 200 with `active:false` | Negative result | No successful authentication created |
| Token revoked while RS holds positive cache | Cache window | Remaining acceptance time does not exceed committed limit |
| Changing resource/audience on refresh | Client requests out-of-grant API | AS checks and rejects/upgrades grant per policy, never silently expands |

The most important tests are **cross-audience**, **AS returning `active:true` yet wrong `aud`**, **missing `aud`**, **another RS's cache**, and **AS disconnect**. These are the cases that most easily cause systems to mis-accept tokens even when introspection technically "works".

## 17. Production design checklist

1. **Audience identifiers:** Does each Resource Server have a clear canonical identifier, without relying on unsafe prefix/substring matching?
2. **Token issuance:** Does the AS bind scopes to resource/audience at issuance, validating `resource` requests per RFC 8707 if supported?
3. **Introspection caller:** Does the AS authenticate and authorize the querying RS, without confusing token `client_id` with RS identity?
4. **RFC 7662 contract:** Are required `active` and standard-optional `aud`/`scope`/`iss` clearly distinguished from internal contract requirements?
5. **Audience policy:** Is it documented whether the AS filters by caller, the RS checks `aud`, or both combine?
6. **Missing audience:** When metadata is absent and no equivalent caller-bound guarantee exists, does the RS reject instead of guessing?
7. **Data types:** Are string/array `aud`, exact match, multiple audiences, and malformed types tested?
8. **Issuer/tenant:** Does the RS constrain introspection sources and tenants to trusted configurations?
9. **Scope and business logic:** Does the RS check required scope and resource permissions **after token acceptance**?
10. **Caching:** Does the cache key distinguish RS/issuer/audience, does TTL not exceed token expiration, and are results never shared cross-API?
11. **Revocation:** Do AS/RS bound and measure revocation lag for `active:true` caches?
12. **Resilience:** On AS timeout/5xx, does the RS never fail open and distinguish infrastructure errors from invalid tokens?
13. **Security:** Are Bearer tokens, introspection credentials, or sensitive metadata kept out of logs, with rate limits and query access restrictions?
14. **Testing:** Are wrong audience despite `active:true`, multiple audiences, missing `aud`, unauthorized callers, cross-RS caches, revocation, and AS outages tested?

**Core principle:** *Introspection tells whether a token is active and provides metadata per AS policy; audience tells where the token was issued to be used; scope and business permissions tell whether the specific request is allowed.* With opaque access tokens, only when **trusted verification source, validity status, audience, scope, lifetime, and business permissions** are all satisfied should the Resource Server permit access.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, token endpoint, scopes, and issuing access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting Bearer tokens and `invalid_token`/`insufficient_scope` responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud` metadata, and protecting the introspection endpoint.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and binding access tokens to target APIs.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and token lifecycle impact.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security practices preventing cross-context token misuse.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): how JWT access tokens express and check audience when using JWT instead of opaque tokens.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): example of integrating introspection at a Resource Server.
