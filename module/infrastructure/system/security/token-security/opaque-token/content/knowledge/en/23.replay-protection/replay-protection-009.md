# Rate-Limiting Validation

In the **Replay protection** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **Rate-Limiting Validation** lesson focuses on **limiting the rate of access token validation and usage requests** in OAuth 2.0 systems. This is a protective measure for the **Resource Server (RS)**, **Authorization Server (AS)**, and **introspection endpoint** against token scanning, excessive repeated requests, resource exhaustion, or cascading failures across services.

The context is **opaque access tokens**: the client receives a credential string from the AS and presents the token at the RS; the RS typically calls **RFC 7662 Token Introspection** to learn whether the token is `active`, then checks **issuer, audience, scope, expiration, revocation, and resource permissions**. Rate limiting must protect this verification path **without distorting security conclusions**.

**Most important point:** Rate limiting **is not equivalent** to an absolute anti-replay mechanism. With **Bearer access tokens**, using the same token for many valid API requests is normal. Rate limiting only bounds **usage volume and velocity**; it does not itself prove the sender holds a private key or stop an attacker holding a stolen token from using it at low rates. Mechanisms such as **mTLS certificate-bound tokens** or **DPoP** are what provide certain *sender-constraining/proof-of-possession* guarantees under their respective profiles.

**After this lesson, you can:**

1. Identify where rate limits are needed: gateway, RS, AS introspection, and related authentication APIs.
2. Distinguish **request rate limits**, **token validation rate limits**, **concurrency limits**, **replay detection**, and **object-level authorization**.
3. Choose quota keys based on verified identity without using raw bearer tokens or trusting client-asserted data.
4. Design token buckets, burst budgets, multi-tier quotas, and introspection cost limits.
5. Handle `429 Too Many Requests`, `Retry-After`, `401 invalid_token`, `403 insufficient_scope`, and `503` in the right context.
6. Use introspection caching/single-flight to reduce load while still respecting `exp` and revocation.
7. Understand why DPoP `jti` replay caches, mTLS sender binding, and idempotency serve different goals than rate limiting.
8. Define tests, monitoring, runbooks, and rollout conditions so legitimate OAuth flows are not broken.

## 1. The problem: validating tokens also consumes resources

Suppose the **Orders API** uses opaque access tokens. Every uncached request can force the RS to call the AS:

```text
Client -- Bearer token --> Orders API
Orders API -- POST /introspect --> Authorization Server
Authorization Server -- lookup --> Token/Grant Store
Authorization Server -- active, aud, scope, exp --> Orders API
Orders API -- authorization --> Business handler
```

An attacker can send thousands of random tokens every second:

```http
GET /v1/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <TOKEN_KHONG_HOP_LE_1>
```

Each distinct token value can cause a cache miss. If the RS does not rate-limit and AS introspection has to execute costly storage lookups, a flood of bogus traffic can degrade even **legitimate clients** needing token validation.

Additionally, a client with a valid token suffering from a retry bug can send tens of thousands of requests to the same route, exhausting connection pools or driving up latency.

**Rate-limiting validation** in this lesson covers two vital layers:

- **Limiting the volume of requests needing token validation:** protects RS capacity and introspection call budgets.
- **Limiting the introspection volume each caller is allowed to request:** protects AS and the token store, even when an RS/client malfunctions or is abused.

### Overload scenario

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker / Client lỗi
    participant G as API Gateway
    participant RS as Orders API
    participant AS as Authorization Server
    participant DB as Token Store

    loop Nhiều request với token khác nhau
        A->>G: Bearer token ngẫu nhiên
        G->>G: Coarse pre-auth rate limit
        alt Vượt ngân sách edge
            G-->>A: 429 hoặc drop theo policy
        else Được qua gateway
            G->>RS: Chuyển request
            RS->>RS: Quota chi phí xác minh
            alt Vượt validation budget
                RS-->>A: 429 / từ chối theo policy
            else Còn ngân sách
                RS->>AS: POST /introspect
                AS->>AS: Xác thực RS và kiểm tra quota caller
                AS->>DB: Tra token state khi được phép
                DB-->>AS: Token không hoạt động
                AS-->>RS: active=false
                RS-->>A: 401 invalid_token
            end
        end
    end
```

The diagram only illustrates logic; production requires *caller identity*, multi-tier budgets, timeouts, concurrency limits, and preventing information leaks through errors.

## 2. Understanding "replay" properly before rate-limiting

The word **replay** is easily misused in Bearer systems.

A **replay attack** is when an attacker reuses an observed credential or proof to perform unauthorized actions. Yet with a **bearer access token**, presenting **the same token** multiple times is how OAuth clients normally work; not every repetition can be treated as an attack.

Valid example:

```text
10:00  Inventory Worker dùng token T gọi GET /reports/1
10:01  Worker vẫn dùng T gọi GET /reports/2
10:02  Worker vẫn dùng T gọi GET /reports/3
```

Token `T` may live for 15 minutes. The AS and RS cannot simply count appearances of `T` and treat the second one as malicious replay.

### 2.1. Five distinct concepts

| Concept | Goal | Typical implementation | Limitation |
| --- | --- | --- | --- |
| **Rate limiting** | Restrict requests per unit time | Token bucket, per-client/route quota | Does not prove who possesses the token |
| **Concurrency limiting** | Restrict simultaneously executing requests | Semaphores, bounded queues | Does not directly bound long-term total requests |
| **Replay detection** | Detect reuse of *proofs* not meant for reuse | DPoP `jti` cache and timestamp checks per RFC 9449 | Needs proper replay cache key and scope |
| **Sender constraint** | Force token user to prove key/certificate possession | DPoP or mTLS-bound token | Does not replace scope/audience |
| **Idempotency** | Prevent executing the same business operation twice | Idempotency key + business state | Does not replace OAuth token validation |

**A limit of 100 requests/minute does not guarantee anti-replay:** an attacker holding an exposed token can still send 1 request/minute and cause harm within the token's permissions.

### 2.2. Which attacks is rate limiting especially helpful against?

- **Token spraying/guessing:** trying many invalid access token strings; even though high-entropy opaque tokens resist brute-forcing, validation load remains a DoS risk.
- **Validation amplification:** each Internet HTTP request triggers an introspection request and multiple internal storage queries.
- **Retry storms:** many clients/instances retrying concurrently when AS slows down.
- **Hot token abuse:** a valid token used by a script at abnormal velocity.
- **Quota exhaustion:** one client monopolizing AS capacity, starving other RSs of token verification.
- **Scraping/resource exhaustion:** a token with read scope calling APIs too frequently.

### 2.3. What does rate limiting NOT solve?

- An exposed Bearer token used **below quota thresholds**.
- Wrong audience or missing object/tenant policy checks.
- Revoked tokens while the RS still uses stale active caches.
- Reused DPoP proofs if the system fails to store/check `jti`.
- Duplicate payment processing if the API lacks an idempotency contract.
- Attackers distributed across many IPs/identities if policies only limit per IP.

Rate limiting is **layered defense**, not a substitute for verification and authorization.

## 3. Identifying rate-limiting enforcement points clearly

In an opaque-token OAuth system, no single quota counter protects all paths.

```mermaid
flowchart TD
    C["OAuth Client"] --> E["Edge / CDN / WAF"]
    E --> GW["API Gateway"]
    GW --> RS["Resource Server"]
    RS --> AC[("RS introspection cache")]
    RS -->|"Introspection cache miss"| AS["AS introspection endpoint"]
    AS --> Q["Quota theo caller RS đã xác thực"]
    Q --> ST[("Token / Grant State")]
    AS --> TOK["AS token endpoint"]
    AS --> REV["AS revocation endpoint"]
    E -.-> PRE["Pre-auth network budget"]
    RS -.-> POST["Post-auth client/route budget"]
    AS -.-> AUTH["AS caller authentication + fair share"]
```

**Note:** the diagram shows control zones; the token endpoint and revocation endpoint are separate AS entry points, not default call targets of every introspection request.

### Policy matrix

| Layer | What does it protect? | Quota keys to consider | What to avoid |
| --- | --- | --- | --- |
| **Pre-auth edge** | Blocks coarse bursts, bots, high-load IPs | Network/source verified by trusted proxy, route, zone | Treating IP as user identity or trusting public `X-Forwarded-For` |
| **RS pre-introspection** | Protects pools/AS calls from arbitrary tokens | Service/route, verified upstream identity, network reputation | Using attacker-asserted `client_id` |
| **RS post-introspection** | Bounds valid clients' requests | Verified issuer + `client_id`/subject/tenant, endpoint, cost | Logging raw tokens or skipping scope/audience |
| **AS introspection** | Protects lookup store and ensures fair share | Authenticated RS caller's `client_id`, instance tier, global quota | Trusting `token_type_hint` as caller identity |
| **AS token endpoint** | Protects token issuance | Authenticated client, grant, pre-auth network | Confusing token issuance quota with API validation quota |
| **AS revocation endpoint** | Protects revocation writes | Authenticated caller, source, request cost | Blocking incident response due to quotas lacking an emergency path |
| **RS business handler** | Protects DB/downstream APIs | Verified client/tenant, route, business cost | Entering transactions before checking quota |

A simpler architecture can merge some points. The issue is **never limiting only at the RS and assuming the AS is safe**, because the AS may serve multiple RSs and endpoints.

## 4. Ordering rate limits and token verification

Two kinds of limits sit on **either side of the authentication boundary**.

### 4.1. Pre-auth limit: client is not yet known

Before introspection, the token is unverified. An attacker can craft:

```http
X-Client-ID: premium-tenant
X-Forwarded-For: 203.0.113.8
Authorization: Bearer <RANDOM_TOKEN>
```

You cannot use `X-Client-ID` or unverified claims to decide the attacker belongs to a premium tier. Similarly, trust `X-Forwarded-For` only when set by a **trusted proxy** per policy.

Pre-auth limiters can rely on:

- Network origin determined by the gateway or authenticated connection context.
- Tenant/route of the **configured listener**, not user-asserted values.
- Global budget for unverified requests.
- Count of in-flight introspection requests to curb overload.
- Verified WAF threat signals.

**Do not use raw bearer tokens as pre-auth quota keys.** Attackers only need to swap tokens per request to create infinite buckets and trigger memory exhaustion.

### 4.2. Post-auth limit: AS-confirmed identity available

Once introspection returns `active:true` and metadata passes appropriate issuer, audience, and scope checks, the RS can use:

- `issuer_id + client_id`.
- `issuer_id + subject_id` for user flows with a subject contract.
- Application-verified `tenant_id`.
- `route policy group` and **cost class**.
- A shared quota across multiple tokens for one client, preventing quota evasion by minting new tokens repeatedly.

**Do not rate-limit solely by access token ID when intending to limit a client.** A client could obtain multiple valid tokens and receive multiple buckets, exceeding the intended aggregate traffic quota.

### 4.3. Authorization still runs after rate limiting

A request staying within quota **does not mean it is authorized**. The RS must still check:

1. `active=true` from a trusted AS.
2. Issuer and audience match the API.
3. Scope suffices for the route.
4. Expiration and revocation status per valid evidence.
5. mTLS/DPoP sender binding if required by token profile.
6. Principal permissions for the **specific object/tenant**.

If traffic limits are checked early to save load, early rejection is **access throttling**; it creates no path to bypass authentication.

## 5. Two budgets not to merge: API quota and validation budget

**API quota** counts business requests against the Orders API. **Validation budget** counts verification-costing operations, especially cache misses triggering introspection.

Example where the same token `T` calls the Orders API 100 times:

```text
100 HTTP request tới Orders API
   1 introspection miss cho T (cache còn hạn)
  99 introspection cache hits

API quota cost:                100 request (hoặc tính theo business cost)
AS introspection quota cost:    1 request
```

If the RS allows 100 RPS while introspection cache hit rate drops due to random tokens, nearly every request hits the AS. Conversely, a legitimate client with a high cache hit rate does not overload the AS even as API traffic rises.

### 5.1. Why are two quotas needed?

- Limiting **API traffic** protects business databases, CPU, and downstreams.
- Limiting **introspection traffic** protects the AS, token lookup DB, and other clients.
- Limiting **concurrency** protects connection pools and memory when AS responses slow down.
- Limiting by **client/tenant** provides fairness when multiple workloads share an RS.

A design using only generic requests/second can be too coarse: a heavy 10-second report API differs completely from `GET /health` or a simple cache hit.

### 5.2. Weighted cost

Operations can carry assigned costs:

| Operation | Illustrative cost | Reason |
| --- | ---: | --- |
| Check introspection cache hit | 0–1 | Low cost |
| AS introspection cache miss | 1 | Calls AS and state lookup |
| Token lookup needing complex grant/policy checks | 2–3 | High DB/remote policy cost |
| Lightweight post-auth API GET | 1 | Protects throughput |
| Large data export report | 5–10 | Protects CPU/DB/downstream |

**The numbers above are only design examples**; measure real CPU, latency, memory, queues, and SLOs. Weighted quotas do not replace concurrency limits; a high-cost request can still hold resources for a long time.

## 6. Common rate-limiting algorithms

### 6.1. Fixed window

Counts requests inside fixed time windows:

```text
Cho phép tối đa 100 request / 60 giây.
Cửa sổ 12:00:00–12:00:59: đếm tối đa 100.
Sang 12:01:00: reset hoặc dùng key cửa sổ mới.
```

Pros: easy to understand, implement, and observe. Cons: **boundary bursts**; a client can send nearly 200 requests across a few seconds straddling two windows without exceeding 100 in either window.

### 6.2. Sliding window

Counts requests over a **rolling** interval or uses a two-window approximation. Fairness improves over fixed windows for many workloads, at the cost of higher state/time overhead or approximation error.

### 6.3. Token bucket

Has capacity `B` (burst capacity) and refill rate `r` tokens/second. Each request consumes credits matching its cost.

```text
available = min(B, previous_available + elapsed_seconds * r)

if available >= request_cost:
    available = available - request_cost
    allow
else:
    reject_or_queue
```

Pros: permits brief bursts while controlling average velocity. Fits introspection and uneven API traffic well.

### 6.4. Leaky bucket / bounded queue

Smooths outgoing requests to a relatively steady pace, helpful when downstream is sensitive to bursts. However, **overly long queues** increase latency, hold requests with bearer tokens too long, and cause client timeouts. Bound queue length and max wait.

### 6.5. Concurrency limit

Caps the number of **in-flight** introspection requests:

```text
max_inflight_introspection = 80   # ví dụ minh họa

Khi số request đang chạy đạt 80:
    không tạo thêm 1.000 lời gọi AS mới.
    phản hồi/queue có giới hạn theo policy.
```

Concurrency limits address simultaneous load, not total requests per minute. A well-protected service typically needs **both rate budgets and concurrency budgets**.

## 7. Choosing quota keys: trusted identity and cardinality

A counter is meaningful only if the quota key truly represents the entity being bounded.

### 7.1. Never use unverified tokens as principals

Dangerous example:

```typescript
// SAI: attacker tự thay đổi token => vô hạn bucket.
const quotaKey = request.headers.authorization;
```

This causes:

- Unbounded bucket/state cardinality.
- Token leaks if keys appear in Redis monitoring and logs.
- Quota bypass by changing the credential string on every request.
- Inability to aggregate traffic for one client holding multiple tokens.

### 7.2. After verification, use stable principals

Example:

```text
api_quota_key =
    trusted_issuer_id + ":" +
    validated_client_id + ":" +
    resource_server_id + ":" +
    route_policy_group
```

`validated_client_id` must come from a **trusted AS introspection response** validated by the RS against schema/contract. Never pull `client_id` from queries, token prefixes, user-agents, or unverified JWTs.

Depending on business needs, quotas can also be split by **authorized tenant** or authenticated user. Those fields may be personal data, requiring proper access controls and retention.

### 7.3. When per-token correlation is needed

Some cache/single-flight cases require keys distinguishing **individual tokens**. You can use:

```text
token_fingerprint =
    HMAC_SHA256(secret_for_cache_keys, raw_access_token)

introspection_cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    hex(token_fingerprint)
```

Conditions:

- HMAC secret is protected and separated by purpose.
- Raw bearer tokens **never** appear in logs/keys/metrics.
- Cache keys do not leak sensitive issuers or user identities unnecessarily.
- Bounds exist on entry counts, key sizes, TTL, and eviction.
- Never use **individual fingerprints** as metric labels; cardinality is huge.
- Never rely solely on fingerprints to rate-limit random tokens, since every token yields a new key.

**A fingerprint used for caching/dedup does not itself become a trusted identity for granting user quotas.**

### 7.4. IP address is only a coarse signal

Many users can share a NAT IP, while attackers can wield botnets or proxies. IP-based throttling helps **pre-auth**, yet relying solely on IPs skews fairness and is easily evaded by distribution.

If traffic traverses multiple reverse proxies, trust only source-IP metadata confirmed by a **trusted ingress**. Never read arbitrary `X-Forwarded-For` headers set by public clients.

## 8. Protecting the introspection endpoint at the Authorization Server

Per **RFC 7662**, an RS or authorized caller sends tokens to the AS's introspection endpoint to learn status.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

**There are two kinds of sensitive data** in the request: the token being verified and the credentials authenticating the RS to the AS. Log neither.

### 8.1. Authenticate and authorize callers before expensive queries

The AS should:

1. Check TLS, request method/content type, and request size per policy.
2. Authenticate the introspection caller using registered methods: client secret, private key assertion, or mTLS.
3. Verify the caller is allowed to introspect tokens for that resource/issuer/tenant.
4. Evaluate **quota per authenticated caller** alongside global budgets.
5. Only then perform token lookup, grant/policy checks, and build the response.
6. Return the minimal metadata the caller is allowed to know.

Caller authentication also costs CPU; hence a **coarse pre-auth rate limit** remains necessary to block floods of unauthenticated requests before the AS performs costly mTLS/JWT assertion verification.

### 8.2. Do not use `token_type_hint` as a quota key

`token_type_hint=access_token` is a **credential type hint**, not a caller identity. It is supplied by the caller and proves nothing about token validity.

Similarly, a token appearing 43 characters long or carrying an internal prefix cannot be treated as valid before authoritative AS lookup.

### 8.3. Fair-share across multiple RSs

Suppose the AS serves:

- Orders API: normally ~400 introspections/s.
- Billing API: normally ~120 introspections/s.
- Reports API: normally ~80 introspections/s.

If Orders API hits a retry bug, it might send 10,000 introspections/s and saturate the AS pool. A lone global limit of 2,000/s could starve Billing/Reports of token verification.

**A fair design** can reserve **minimum quotas/capacity** for each trusted RS alongside a shared global budget. Values must be tuned to real workloads and capacity rather than treating example numbers as RFC standards.

### 8.4. Do not turn rate limits into a token oracle

The AS must curb situations where responses/timing let unauthorized parties infer whether a token exists. Rate-limit responses should rely primarily on **trusted caller/source/budget**, without producing distinct detailed messages for real tokens vs junk tokens prior to authentication.

**Rate limiting does not replace RFC 7662 security requirements** on caller authentication, metadata restriction, and `active`.

## 9. Resource Server: filtering requests without overloading the AS

At the RS there are three distinct decisions:

1. Should the request **pass the pre-auth layer** or has it exceeded traffic/burst budgets?
2. Is there sufficient **valid token evidence** to build a principal?
3. Is this principal within its **API/business quota** and authorized for the data?

### A recommended flow

```mermaid
flowchart TD
    A["API request + opaque bearer token"] --> B{"Coarse edge / pre-auth budget?"}
    B -->|Vượt| Z["429 / hạn chế theo policy"]
    B -->|Còn| C{"Header hợp lệ, token có kích thước hợp lý?"}
    C -->|Không| U["401 invalid_token hoặc invalid_request"]
    C -->|Có| D{"Introspection cache còn hạn?"}
    D -->|Có| F["Metadata đã xác minh"]
    D -->|Không| E{"Validation cost và inflight budget?"}
    E -->|Vượt| Z
    E -->|Còn| G["Gọi AS introspection đã cấu hình"]
    G --> H{"Kết quả protocol đáng tin?"}
    H -->|Không| X["503 / không cấp quyền"]
    H -->|Có| F
    F --> I{"active=true, issuer/aud/scope đúng?"}
    I -->|Không| U
    I -->|Có| J{"Sender proof phù hợp nếu cần?"}
    J -->|Không| U
    J -->|Có| K{"Post-auth API quota?"}
    K -->|Vượt| Z
    K -->|Còn| L{"Object/tenant authorization?"}
    L -->|Không| V["403 hoặc 404 theo policy"]
    L -->|Có| M["Business handler"]
```

**Pre-auth limits can block valid tokens** because identity has not been verified yet. Configure based on capacity, capacity partitioning, and false-positive testing; never set overly tight quotas thinking it increases security.

### Especially: cache is not eternal access permission

An introspection cache stores a **status snapshot**. A valid cache hit must:

- Match the right issuer/RS/policy context.
- Be within TTL and not exceed `exp` if AS returns `exp`.
- Retain enough metadata to evaluate audience, scope, token type, and sender binding.
- Never skip verifying DPoP/mTLS proof for the **current request** when required by profile.
- Never treat a cache hit as reason to skip **API rate limits** or object authorization.

## 10. When the RS lacks sufficient introspection budget

A common design flaw is **failing open**:

```text
Introspection budget exhausted
    => Bỏ qua token validation
    => Cho request vào business handler
```

This is a **severe error**. Lacking verification capacity does not mean the token is active.

Reasonable options:

- If an **unexpired** introspection cache exists, use that evidence per policy.
- If the request can wait, queue very briefly with strict bounds, ensuring fitting timeouts/TTLs.
- If budget is exceeded, reject new requests with `429` or contract-approved load-shedding errors.
- If AS/storage is genuinely unavailable, return a temporary error like `503` without granting access.
- Prioritize preserving capacity for critical RSs and routes per a defined fairness model.
- Scale the AS and state store / tune caching based on measurements rather than weakening authentication.

### How does 429 differ from 401?

`401 invalid_token` is normally used when evidence shows the bearer credential is invalid/expired/revoked.

`429 Too Many Requests` is used when rate limiting blocks a request **before or after authentication**. It does not itself state whether the token is valid.

If a request is rejected by quota **before verifying the token**, the RS must not record it as `inactive_token` in audits. It only knows the request was **throttled**.

## 11. HTTP 429, `Retry-After`, and related errors

**RFC 6585** defines the `429 Too Many Requests` status code. Servers can return `Retry-After` to guide clients on when to retry; header syntax is described in **RFC 9110**.

Example API rate limit:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 5
Cache-Control: no-store

{
  "error": "rate_limited",
  "message": "Request rate exceeded"
}
```

`Retry-After: 5` advises the client to wait at least 5 seconds before retrying per policy; the header can use seconds or an HTTP-date, depending on implementation.

**Never return raw access tokens, client secrets, user identities, or token lookup IDs** to explain rate limits.

### Distinction table

| Scenario | Illustrative HTTP code | Meaning |
| --- | --- | --- |
| Bearer token missing/invalid/expired per verification | **401** + `invalid_token` when appropriate | No valid credential for the API |
| Token active yet missing scope | **403** + `insufficient_scope` | Valid credential lacking operation permission |
| Exceeded request/validation quota | **429** | Being rate-limited; token may not even be checked yet |
| AS introspection returns 429 to RS | **429** at AS–RS interface | AS throttling caller; RS has no token conclusion yet |
| AS introspection timeout/5xx, no valid cache | **503** at RS per contract | Unable to verify; access not granted |
| RS business handler fails | **5xx** depending on situation | Not automatically a token error |

**Never mechanically translate an AS HTTP 429 into an OAuth `active:false` response.** A valid RFC 7662 introspection response has the `active` field; rate-limit/outage errors belong to the transport/endpoint layer, not a token status verdict.

### How clients should handle 429

- Respect `Retry-After` if present, with reasonable backoff/jitter.
- Cap retry attempts; never create infinite retry loops.
- Distinguish `429` from `401`: rate limits do not necessarily mean requesting a new token.
- Do not mint multiple new tokens to evade per-client/tenant quotas.
- Do not blindly retry non-idempotent operations; check state and idempotency contracts.

## 12. Calculating introspection capacity before setting quotas

Suppose Reports API receives **4,000 requests/second**, introspection cache hit rate is **98%**, and there is no extra dedup/retry.

Average cache misses:

\[
Q_{\text{introspect}} \approx Q_{\text{api}} \times (1-h)
\]

With `Q_api = 4.000 req/s` and `h = 0,98`:

\[
Q_{\text{introspect}} \approx 4000\times(1-0.98)=80\ \text{req/s}
\]

If an attacker sends random tokens lacking cache entries, a large share of attacker requests become cache misses; `h` plunges and **AS load rises nearly 1:1 with requests**, unless pre-auth limits stop them.

### 12.1. What about retries and single-flight?

Actual introspection traffic also depends on:

```text
actual_introspection_requests =
  unique_cache_misses
  - in_flight_requests_deduplicated
  + retries
  + additional_verification_requests
```

That is a conceptual model; the cache miss ratio observed at an RS does not automatically reflect all retries or AS caches.

### 12.2. Capacity must leave room for bursts and failures

An AS with ~1,000 introspections/s max capacity must not allocate the entire 1,000/s as quota for one RS. Reserve headroom for:

- Other RSs and normal production traffic.
- Spikes on cold caches or app deployments/failovers.
- Revocation, token endpoints, and other security tasks.
- Network variance, retries, and grant/policy lookup costs.
- Operational tasks and emergency responses.

Values must be validated with **load testing and real data**, never defaulted from one example.

## 13. Introspection caching: valid optimization with revocation lag

**RFC 7662** allows RSs to cache introspection responses within policy-appropriate bounds. Yet caching introduces a **stale state window**, especially right after a token is revoked.

### 13.1. Bounding TTL with `exp`

Suppose AS returns:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

If the token has 7 seconds remaining and configured cache TTL is 30 seconds:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_ttl, remaining))
```

Never use an active cache past expiration. If `exp` is absent, the RS needs an explicit **TTL contract** with the AS. `exp` is optional in RFC 7662, yet that does not make tokens infinite.

### 13.2. Revocation and stale cache

```text
10:00:00  RS introspect T: active=true
10:00:05  AS revoke T
10:00:07  RS có cache T còn hạn
10:00:20  RS cache hết hạn, introspect lại: active=false
```

Rate limiting does not make revocation take effect faster. On the contrary, **an overly low quota** can delay re-verification after a cache miss. Coordinate TTL, capacity, and invalidation events if available.

### 13.3. Negative caching

When AS returns `active:false` for an invalid token, the RS can cache very briefly to reduce repeated queries. However:

- Do not keep negative caches too long if newly issued tokens might return false inactive from a lagging replica.
- Never cache network timeouts/`429`/`503` as `active:false`.
- Never cache random tokens unboundedly; attackers can send millions of values to cause memory DoS.
- Never use a downstream API's 401 response as AS token status data.

**Positive cache, negative cache, and "unknown due to outage" are three distinct states.**

## 14. Single-flight: avoiding many requests introspecting the same token

When a valid token receives 500 simultaneous requests right after cache expiry, all 500 can trigger introspection calls without **in-flight deduplication**.

A *single-flight* mechanism allows:

```text
500 request cùng token T trong một process
    -> 1 introspection in-flight cho T
    -> 499 request chờ cùng kết quả
    -> kết quả được cache ngắn nếu phù hợp
```

### 14.1. Single-flight key

The key should include trust context:

```text
single_flight_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    token_validation_profile_version + ":" +
    hex(HMAC_SHA256(local_secret, raw_access_token))
```

Do not use raw tokens as keys easily exposed in debug/metrics. Do not share an `aud=orders-api` result with Billing API solely because the token string matches if the introspection contract limits metadata by caller/resource.

### 14.2. When single-flight does not help

- An attacker generates **a different random token** on every request.
- Hundreds of RS instances exist yet only in-process single-flight is used.
- The AS returns `429` and waiting requests all retry in unison.
- A bad cache key causes issuer A's result to be served for issuer B.

Thus single-flight must combine with **rate limits and global concurrency budgets**, not replace them.

### 14.3. Never cache errors as success

If an in-flight introspection times out, all waiting requests receive an **unverifiable** result. Never substitute `active:true` or treat it as authoritative `active:false`. Errors can be handled with backoff/circuit breakers while preserving authentication semantics.

## 15. TypeScript example: in-process token bucket counter

The example below illustrates **rate limiting at the RS layer prior to introspection**, using a bucket keyed by **trusted service context** rather than raw tokens. It **does not** perform token validation and is **not** suitable as a production distributed quota without adding shared state and concurrency handling.

```typescript
type RateDecision =
  | { allowed: true; remaining: number }
  | { allowed: false; retryAfterSeconds: number };

type Bucket = {
  credits: number;
  updatedAtMs: number;
};

class LocalTokenBucket {
  private buckets = new Map<string, Bucket>();

  constructor(
    private readonly capacity: number,
    private readonly refillPerSecond: number,
    private readonly nowMs: () => number
  ) {
    if (
      !Number.isFinite(capacity) || capacity <= 0 ||
      !Number.isFinite(refillPerSecond) || refillPerSecond <= 0
    ) {
      throw new Error("Invalid rate limit configuration");
    }
  }

  consume(key: string, cost = 1): RateDecision {
    if (!Number.isFinite(cost) || cost <= 0) {
      throw new Error("Invalid request cost");
    }

    const now = this.nowMs();
    if (!Number.isFinite(now) || key.length === 0) {
      throw new Error("Invalid limiter clock or key");
    }

    const previous = this.buckets.get(key) ?? {
      credits: this.capacity,
      updatedAtMs: now
    };

    // Giả định nowMs là monotonic clock của process.
    const elapsedSeconds = Math.max(0, now - previous.updatedAtMs) / 1000;
    const available = Math.min(
      this.capacity,
      previous.credits + elapsedSeconds * this.refillPerSecond
    );

    if (available < cost) {
      this.buckets.set(key, {
        credits: available,
        updatedAtMs: now
      });

      return {
        allowed: false,
        retryAfterSeconds:
          Math.ceil((cost - available) / this.refillPerSecond)
      };
    }

    const remaining = available - cost;
    this.buckets.set(key, {
      credits: remaining,
      updatedAtMs: now
    });

    return {
      allowed: true,
      remaining
    };
  }
}
```

### Illustrative usage

```typescript
import { performance } from "node:perf_hooks";

const validationLimiter = new LocalTokenBucket(
  30,                // burst capacity
  10,                // refill / second
  () => performance.now()
);

function preIntrospectionBudget(routeGroup: string): RateDecision {
  // Chỉ minh họa một budget thuộc service, không tính theo token.
  const trustedServiceKey = "orders-rs:validate:" + routeGroup;
  return validationLimiter.consume(trustedServiceKey, 1);
}
```

**Important code limitations:**

1. `Map` grows indefinitely if keys come from arbitrary data; production must bound keyspace, TTL/eviction, and cardinality.
2. One process does not share state with other pods, so aggregate quota can multiply.
3. This is a traffic *token bucket*, not **OAuth token storage** or a proof replay cache.
4. Validate `cost <= capacity` per policy; if cost exceeds capacity, requests will never be allowed by this counter.
5. Handle clock/backward jumps and run quantitative tests; use monotonic time when measuring elapsed duration.
6. Combine global limits, identity-based post-auth quotas, and concurrency limits.
7. **Never** treat `allowed:true` as confirmation of a valid bearer token.

### Example placing the limiter in the pipeline

```text
if not preIntrospectionBudget(routeGroup).allowed:
    return 429

introspection_evidence = introspectOrFreshCache(token)

if introspection_evidence unavailable:
    return 503

if introspection_evidence.active != true:
    return 401

verifyIssuerAudienceScopeExpiryAndSenderBinding()
if invalid:
    return 401_or_403

principal = trustedPrincipal(introspection_evidence)

if not postAuthQuotaAllows(principal, businessRoute):
    return 429

verifyObjectTenantAuthorizationOrDeny()
return businessHandler()
```

This is **pipeline pseudocode**, not handling every HTTP edge case. Specifically, the pre-auth budget should be scoped by trusted source/caller/route and have **capacity protection for legitimate clients**, rather than relying on a single service bucket as in the example.

## 16. Distributed rate limiting: why are atomic operations required?

Suppose 10 RS instances simultaneously receive requests sharing one Orders tenant quota. If each instance maintains its own counter:

```text
Quota mong muốn: 1.000 request/phút cho tenant A

10 instances, mỗi instance tự cho 1.000:
  lưu lượng thực tế có thể tới 10.000/phút
```

To enforce a shared quota, a **shared/central rate-limiting** mechanism or controlled per-instance budget allocation is needed.

### 16.1. Read–modify–write race condition

Dangerous pattern:

```text
Worker 1 đọc count=99 (limit=100)
Worker 2 đọc count=99
Worker 1 ghi count=100, allow
Worker 2 ghi count=100, allow

Kết quả: 2 request được cho qua nhưng count chỉ tăng 1
```

Use atomic Redis scripts, transactions/compare-and-set, or a quota service with equivalent guarantees to update counts/tokens.

### 16.2. Redis Lua example: simple fixed-window limiter

The snippet below describes **a fixed-window counter** (not a token bucket) running atomically in an appropriate Redis instance/cluster slot:

```lua
-- KEYS[1] = quota key được tạo từ identity tin cậy + window
-- ARGV[1] = window length in milliseconds (ví dụ 1000)
-- ARGV[2] = max number of requests trong window (ví dụ 50)
-- Caller validate cả hai tham số > 0 trước khi gọi.

local current = redis.call("INCR", KEYS[1])

if current == 1 then
  redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[1]))
end

local ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0

if current <= tonumber(ARGV[2]) then
  allowed = 1
end

return { allowed, current, ttl_ms }
```

**Warning:** fixed windows allow boundary bursts; construct `KEYS[1]` from consistent time windows and bound key counts; a missing TTL or misused script can leave state lingering. Never use raw bearer tokens as keys. The example excludes Redis cluster/replica failover policies, Lua time, timeouts, circuit breakers, and capacity.

### 16.3. What if the Redis quota store fails?

This is a **separate decision from token validation**:

- **Token validation/introspection unavailable:** without unexpired evidence, the RS must **never grant access**.
- **Rate limiter unavailable:** policy can **safely deny, use a fallback local budget, or shed load** depending on sensitivity and SLO. There is no single "always allow" config suitable for every system.
- Never use limiter errors to **skip OAuth token verification**.
- If choosing a local emergency budget, keep it conservative enough to prevent global overload and emit clear alerts.

For financial/admin routes or where abuse prevention is critical, **failing closed** for the limiter may be preferable. For less sensitive routes, a *bounded degraded mode* can be considered provided full authentication/authorization continues.

## 17. DPoP replay detection differs from rate-limiting validation

**DPoP (RFC 9449)** enables binding access tokens to a client's key. When calling an API, the client presents the token with a signed **DPoP proof JWT**.

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

The RS must verify applicable proof/profile conditions, including:

- Proof signature and public key.
- `htm`: bound method.
- `htu`: bound target URI.
- `iat`: proof timestamp, within acceptance window.
- `jti`: proof identifier, used to detect reuse.
- `ath`: access token hash, when proof is used in a resource request.
- Nonce if required by endpoint/AS.
- Key in proof matches the access token's **confirmation/binding metadata**.

### 17.1. Replay cache is for proofs, not Bearer access tokens

A DPoP architecture may use a key:

```text
proof_replay_key =
    validated_dpop_key_thumbprint + ":" +
    HMAC(replay_cache_secret, proof_jti)

atomic_set_if_absent(proof_replay_key, ttl=replay_acceptance_window)
    success -> proof chưa thấy trong cửa sổ
    failure -> proof bị dùng lại
```

This is an **illustrative model**, not a substitute for RFC 9449's detailed requirements. Time windows, nonces, uniqueness scopes, key-rotation resets, and multi-region handling must be defined.

**A rate limiter might permit 100 proofs/s while still letting the same proof be reused multiple times if there is no separate `jti` check.** Conversely, a proper replay cache rejects a repeated proof on the second try even when quota remains.

### 17.2. Atomicity matters for the DPoP replay cache

If two RS instances concurrently receive **one proof** before replication finishes:

```text
RS A: kiểm tra proof chưa thấy -> allow
RS B: kiểm tra proof chưa thấy -> allow
```

A race error lets replay succeed. **Atomic deduplication** across the proof acceptance scope is needed, or consistency limits must be explicitly addressed under the security contract. A per-instance cache does not guarantee cluster-wide replay prevention.

### 17.3. How does rate limiting help DPoP?

Rate limiting can reduce:

- Invalid proof JWTs requiring signature verification.
- Load on the replay-cache backend.
- Brute-force/abuse velocity at DPoP endpoints.
- Retry volume when the server requests fresh nonces.

Yet **proof validation and replay detection** must still run even when requests remain inside quota.

## 18. mTLS-bound access tokens and rate limiting

**RFC 8705** describes access tokens bound to TLS client certificates. The RS matches the presented certificate and private-key possession proof against the AS-confirmed token binding, such as `cnf.x5t#S256` metadata when applicable.

Even an mTLS-bound token:

- Can still be validly used multiple times over the corresponding mTLS connection.
- Still needs **rate limiting** to prevent buggy/compromised clients from flooding requests.
- Still needs `active`, audience, scope, and object policies.
- Can still be revoked early; introspection caches still carry lag.
- May need quotas keyed by **authenticated client identity** or tenant, not just certificate fingerprint because certificate rotation would spawn new buckets.

**mTLS client authentication at the AS does not automatically turn every access token into a certificate-bound token.** Binding/profile must be checked separately. And rate limiting is not proof of a valid TLS certificate.

## 19. Idempotency: rate limits do not prevent duplicate operations

Consider the API:

```http
POST /v1/payments HTTP/1.1
Host: billing.example.test
Authorization: Bearer <ACCESS_TOKEN>
Idempotency-Key: <UNIQUE_PAYMENT_OPERATION_ID>
Content-Type: application/json

{"invoice_id":"inv-456","amount":10000}
```

If the client times out, it may retry. A rate limit of 10 requests/second still allows **two POSTs** while the counter has headroom.

A payment API needs an **idempotency contract**: storing results by key/operation identity tied to principal and payload, handling concurrency, and returning consistent results for valid retries.

Distinguish:

- **Bearer validation:** does the request have a valid credential?
- **Rate limit:** did the request exceed quota?
- **Idempotency:** has the exact operation already executed?
- **Authorization:** is the principal permitted to pay this invoice?

Four independent questions. Do not use "single-use tokens" as a default fix for every Bearer API, because ordinary OAuth access tokens are **not** defined as single-use credentials.

## 20. Attack scenarios: when rate limits help and when they don't

### 20.1. Random token flood

Attacker sends 2,000 requests/s with 2,000 random tokens.

**If rate-limited by token value:** each token sees only one request → no bucket exceeds quota. The AS gets hit with 2,000 introspections/s.

**Better design:** pre-auth network/global budgets + validation concurrency + quotas per authenticated introspection caller + cache/AS capacity controls.

### 20.2. A legitimate RS has a retry bug

Reports API's introspection client is mTLS-authenticated by the AS, yet a bug makes it retry 50 times immediately on every timeout.

**Problem:** every retry consumes shared capacity and can affect Orders/Billing.

**Defense:** per-RS-client quotas, bounded retries/backoff, global concurrency, and circuit breakers. Dashboards distinguish `429` due to quota from `503` due to unavailable stores.

### 20.3. Attacker holds a valid bearer token

Attacker steals a token from logs and sends 1 request every 30 seconds to read data.

**Standard rate limits cannot stop this.** The RS must verify audience/scope/tenant, detect anomalies via risk signals, shorten lifetimes or revoke the token, and consider sender-constrained tokens. Logs must be protected in the first place.

### 20.4. Obtaining many access tokens to bypass quotas

A legitimate client requests 50 tokens under the same `client_id` and spreads requests across them.

If post-auth quotas are keyed **per token**, the client gets 50× the quota. If keyed by **validated client/tenant**, all 50 tokens share the budget per policy.

### 20.5. Many IPs attacking concurrently

Attacker uses a botnet sending 1 req/s across thousands of IPs. Per-IP quotas may fail to trigger.

Layered solution: network reputation, global validation budgets, WAF signals, per-AS-caller fairness, anomaly detection. No single quota algorithm eliminates all distributed attacks.

### 20.6. Negative-cache memory exhaustion

Attacker sends 1 million junk tokens. The RS stores every `active:false` in a large entry, filling Redis/memory.

Solution: cap entry count, memory/cost, very short TTL, and eviction; rate-limit **before new cache lookups** for untrusted traffic. Never use unbounded negative caching as a DoS defense.

### 20.7. Rate limits blocking legitimate clients

Many users sit behind one NAT IP, or a gateway deployment with cold caches spikes introspection misses.

Designs relying only on IPs and global quotas can trigger **false positives**. Use fair-share by verified identity, burst allowances, and canary/metrics; avoid loosening quotas by disabling authentication.

## 21. Avoiding credential leaks through limiters, logging, and telemetry

A rate-limiting system can become a token leak source if it logs raw keys/requests.

**Never log:**

- `Authorization: Bearer <TOKEN>`.
- Raw `DPoP` proofs.
- `token=...` form bodies of introspection/revocation calls.
- `access_token`, `refresh_token`, client secrets, or client assertions.
- Raw bearer tokens inside Redis keys or metric labels.
- Full request URLs/queries containing credentials.

### Safe structured logging

```json
{
  "event": "oauth.validation_throttled",
  "service": "orders-api",
  "route_group": "orders-read",
  "limiter_tier": "preauth-validation-budget",
  "decision": "deny",
  "reason": "budget_exhausted",
  "http_status": 429,
  "retry_after_seconds": 3
}
```

This is an illustrative event containing no tokens/personal identities. If `client_id`, `tenant`, or IP must be added, ensure defined purpose, RBAC, and retention.

### Recommended metrics

- `oauth_introspection_requests_total` by controlled **RS caller** and outcome enum.
- `oauth_validation_throttled_total` by limiter tier/route group.
- `introspection_cache_hit_ratio` and positive/negative cache counts.
- `as_introspection_latency_seconds` p50/p95/p99, timeouts, 429s, 5xxs.
- `api_auth_decision_total` by `allowed/invalid_token/insufficient_scope/unavailable`.
- `rate_limit_store_error_total` and fallback-mode transitions.
- `introspection_inflight`, queue wait, rejections due to concurrency limits.
- `revoke_enforcement_lag_seconds` by workload, **never by raw token label**.
- DPoP invalid proof/replay-rejected counts when the profile is used.

**Never put token fingerprints into Prometheus labels**, even if HMACed. It creates high cardinality and can correlate requests by credential beyond intended scope.

## 22. Rollout process for rate limits without breaking valid OAuth clients

Setting a quota too low and turning it on everywhere at once can spike `429`s and trigger **retry storms**, making things worse.

### Phase A — Observe and measure baseline

- Measure RPS by route and traffic source.
- Measure introspection cache hit/miss, latency, concurrency, and token issuance rates.
- Identify which RSs share an AS and which caller identities are authenticated.
- Identify peaks, bursts, cold caches, maintenance, and single-region AS outage scenarios.
- Measure current revocation TTL policies.

### Phase B — Shadow mode

Evaluate whether requests **would** exceed quota without blocking yet:

```text
would_limit = limiter.evaluate(request)

if would_limit:
    metrics.increment("would_throttle", safe_dimensions)

continue_normal_validation_and_authorization()
```

Do not log tokens; shadow mode still incurs quota evaluation cost and must protect state. This is a tool for measuring false positives, not a mitigation during a live DDoS.

### Phase C — Canary and tiering

- Enable light pre-auth limits on a subset of instances/traffic.
- Add validation-concurrency caps protecting the AS.
- Enable per-RS quotas at the introspection endpoint.
- Post-verification, enable per-client/tenant quotas with fairness.
- Configure `Retry-After` and retry budgets.
- Monitor rejection rate of **legitimate clients**, AS p99, and business throughput.

### Phase D — Chaos/failure tests

Test:

- AS introspection timeout or HTTP 429.
- Quota Redis unavailable.
- Cold cache after deployment.
- RS instance restarts/failovers or pod scaling up.
- DPoP replay cache replication lag.
- Newly revoked tokens and newly issued tokens.
- Multiple clients sharing NAT/proxies.
- Protecting critical routes while another RS is overloaded.

### Phase E — Runbooks and policy exceptions

If an **emergency revocation/incident response** path is needed, design dedicated authorization, quotas, and fallbacks; never create an "admin bypass all auth." Exceptions must have an owner, TTL, audit trail, and review.

## 23. End-to-end scenario: three Resource Servers sharing one AS

**Context:**

- **Authorization Server:** `https://auth.example.test`, providing RFC 7662 introspection.
- **Orders API:** `orders-api`, normally 1,200 API req/s, 95% cache hit.
- **Billing API:** `billing-api`, normally 300 API req/s, 90% cache hit.
- **Reports API:** `reports-api`, normally 500 API req/s, 98% cache hit.
- All three use **opaque access tokens**; RSs must verify audience and scope independently.

### 23.1. Calculating baseline introspection load

| RS | API req/s | Cache hit | Estimated introspection req/s |
| --- | ---: | ---: | ---: |
| Orders | 1,200 | 95% | 60 |
| Billing | 300 | 90% | 30 |
| Reports | 500 | 98% | 10 |
| **Total** | **2,000** | Not applicable | **100** |

Figures only illustrate average load, **excluding retries, bursts, or single-flight**.

### 23.2. Incident: Orders API hit by token spraying

An attacker fires junk tokens at Orders API, plunging cache hits and generating 2,500 additional cache misses/s. If the AS does not partition quotas, Billing and Reports can suffer despite normal traffic.

### 23.3. Protection design

**At Orders gateway:**

- Pre-auth limits/source reputation and global validation budget.
- Limit Authorization header size and concurrent requests.
- Never use unverified tokens as quota principals.

**At Orders RS:**

- Positive introspection cache bounded by valid TTL and `exp`.
- Single-flight for the same token without treating it as defense against random-token floods.
- Bounded number of in-flight introspections.
- API quota after verifying client/tenant identity.
- When budget exceeded: return `429` or contract-defined load-shedding errors; never bypass auth.

**At AS:**

- Authenticate Orders/Billing/Reports introspection callers.
- Fair quotas keyed by each RS's authenticated client ID.
- Global capacity guard and bounded DB connection pool.
- Prevent Orders from exhausting capacity needed by Billing/Reports.
- Monitor 429s, p99 latency, and lookup errors; never treat 429 as `active:false`.

### 23.4. Scenario: token revoked just as rate limit spikes

Orders token `T` is revoked by AS, while Orders RS still has 10s of `active:true` cache left. A traffic spike hits; when cache expires, introspection quota is exhausted.

**Safe behavior:** do not use cached entries past TTL just because quota ran out; do not guess token active from prefixes. Return `429`/`503` per error source and contract; once a fresh introspection result arrives, the token must be rejected. End-to-end revocation still requires monitoring.

### 23.5. Desired outcomes

- Orders flood does not starve Billing/Reports of introspection capacity.
- No over-quota request is processed by **skipping authentication**.
- Legitimate clients receive appropriate overload/retry guidance.
- `active:false`, wrong audience/scope, and missing sender proofs are still rejected even with spare quota.
- No raw bearer tokens or AS–RS credentials appear in logs or limiter state.

## 24. Test matrix for Rate-Limiting Validation

| Scenario | Expectation |
| --- | --- |
| One valid bearer token used multiple times | Second use not assumed to be replay by default |
| Many random tokens from one source | Pre-auth/global budgets curb load |
| Attacker swaps token on every request | Cannot evade limits via per-token quota keys |
| Legitimate client holds 20 access tokens | Post-auth client quota aggregates same identity |
| Two clients share a NAT IP | Avoid mass mistaken blocking when quotas separate by verified client |
| Client asserts `X-Client-ID=premium` | Does not raise quota prior to verification |
| Client asserts `X-Forwarded-For` | Untrusted unless arriving via trusted ingress |
| Wrong RS introspection caller credentials | AS rejects before costly lookup when appropriate |
| Authenticated RS exceeds introspection quota | AS returns throttle/error; never fakes `active:true` |
| AS returns HTTP 429 | RS never parses it as `active:false` response |
| AS HTTP 5xx/timeout, RS cache expired | RS grants no access |
| Introspection cache unexpired, right issuer/aud/scope | Usable per TTL and policy |
| Introspection cache past `exp` | Must not be used |
| Newly revoked token while RS caches active | Behaves within TTL/revocation policy, never extended due to quota |
| Newly issued token from lagging AS replica | Avoid overly long mistaken negative caching |
| Attacker generates 1 million negative cache keys | Bounded memory/cardinality |
| 500 requests same token, cache miss | Single-flight deduplicates introspection |
| 500 requests distinct tokens | Rate limit/concurrency protects AS; do not rely on single-flight |
| Redis rate limiter count update race | Test atomicity; no material quota overshoot |
| Redis limiter storage outage | Policy fallback mode without dropping token verification |
| 10 RS pods with local 100/s quota | Do not allow 10× traffic when policy requires shared quota |
| Fixed-window boundary | Test exposes boundary bursts; apply buffer/better algorithm |
| Token bucket credits exhausted | Returns 429/`Retry-After` per policy |
| Client retries 429 immediately in a loop | Client backs off with bounds |
| Client receives 401 expired token | Requests new token per valid grant, not treated as quota |
| Client receives 403 missing scope | Does not spam new token requests with same grant thinking permissions changed |
| DPoP proof `jti` reused | Replay cache rejects even with spare quota |
| DPoP proof hits two RS instances concurrently | Atomic replay cache enforces uniqueness per profile |
| DPoP token/proof missing `ath` when required | RS rejects even with spare quota |
| mTLS-bound token wrong certificate | RS rejects even with spare quota |
| Stolen Bearer token called slowly by attacker | Rate limits may not catch it; revocation/PoP/authorization needed |
| Payment POST retry within quota | Idempotency protects business logic |
| Metrics contain raw token as label | Configuration test must fail |
| Access log writes Authorization header | Secret redaction test must fail |
| Shadow mode miscalculates baseline | Enforcement not yet active; tune policy |
| AS single region unavailable | Prevents retry storms, never fails open |
| One RS's quota starves another RS | Fair-share/priority tests catch it |
| AS emergency revocation request | Has secure handling path without disabling client auth |

### Given–When–Then

```gherkin
Feature: Rate limit validation cho opaque access token

  Scenario: Token spraying không làm AS bị introspection flood
    Given Orders API nhận nhiều Bearer token ngẫu nhiên
    And hệ thống có validation budget và concurrency limit
    When tốc độ vượt budget theo nguồn và service
    Then RS giới hạn request mới trước khi tạo thêm introspection
    And RS không tự coi token chưa xác minh là active
    And Billing API còn công suất introspection theo fair-share

  Scenario: Introspection bị rate limit
    Given Resource Server gọi AS qua credential hợp lệ
    And AS introspection trả HTTP 429
    When Resource Server không có cache còn hiệu lực
    Then Resource Server không coi HTTP 429 là active=false có thẩm quyền
    And Resource Server không cho phép protected request
    And client nhận lỗi phù hợp với API contract

  Scenario: Bearer token hợp lệ được sử dụng nhiều lần
    Given access token T active với aud=orders-api
    And client đã được cấp scope orders:read
    When client dùng T cho nhiều GET khác nhau trong quota
    Then RS không coi việc lặp token là bằng chứng replay tấn công
    And mỗi request vẫn được kiểm tra authorization phù hợp

  Scenario: DPoP proof bị dùng lại trong khi chưa hết quota
    Given RS xác nhận DPoP token và proof phù hợp lần đầu
    And replay cache đã ghi jti của proof
    When cùng DPoP proof được trình bày lại
    Then RS từ chối proof bị replay theo RFC 9449
    And rate-limit quota chưa cạn không thay đổi kết luận đó

  Scenario: Token vừa bị revoke và cache đã hết hạn
    Given AS đã ghi revoke token T
    And RS introspection cache đã hết hạn
    And AS đang quá tải hoặc rate limiting
    When client gửi T tới protected API
    Then RS không dùng lại stale active cache
    And RS không bỏ qua token validation
```

The Gherkin scenarios are **illustrative scenarios**, not a directly runnable test suite.

## 25. Runbook when rate limits cause incidents

### A. AS reports sudden 429 spike

**Check:** which introspection caller is consuming traffic, cache miss ratio, retry/backoff, concurrency, post-deploy bursts, and backend token store health.

**Action:** curb retry storms, scale capacity safely, adjust quotas/fair-share or restore appropriate caches; never disable client authentication on introspection.

### B. RS returns many 401s right after enabling rate limits

**Check:** whether middleware mistakes AS `429`/`503` for `active:false`, whether parsers treat any non-200 HTTP as invalid token, whether operational errors get written into negative caches.

**Action:** fix response classification into **verified active / verified inactive / unavailable / throttled**; never assume clients should refresh tokens for quota errors.

### C. Legitimate clients get 429 due to shared NAT

**Check:** whether quota keys rely solely on IP; whether the gateway provides trusted identity; whether post-auth has per-client/tenant quotas.

**Action:** tune multi-tier quotas and ensure client-supplied identities are never accepted to bypass pre-auth limits.

### D. Redis limiter outage

**Check:** which endpoints are affected, whether backends are under flood, whether policy-approved local emergency budgets/circuit breakers were tested.

**Action:** enter bounded degraded mode or deny by risk level, **never** disable token validation. Alert on potential loss of cross-cluster fairness.

### E. Revoked token still works

**Check:** RS active cache TTL, AS replica lag, invalidation events, clock skew, and error policies; rate limits must never extend caches.

**Action:** prioritize security incident handling and revocation propagation; bound impact by audience/scope/route. Never claim "quota stopped replay" if an attacker can still use the token under quota.

## 26. Implementation checklist

### At the Authorization Server

- [ ] Introspection endpoint uses TLS and caller authentication/authorization.
- [ ] Pre-auth protection exists for unauthenticated requests.
- [ ] Quotas exist per **authenticated RS caller**, alongside a global budget.
- [ ] Never trust `token_type_hint` or raw tokens as caller identity.
- [ ] Bounded DB concurrency, timeouts, lookup cost, and rate-limit key cardinality.
- [ ] Token lookup returns `active` per RFC 7662 under normal operation.
- [ ] HTTP 429/503 are distinguished from JSON introspection `active:false`.
- [ ] Quota fairness across multiple Resource Servers is tested.
- [ ] Revocation/token issuance remain within defined SLOs.
- [ ] Metadata/audits contain no raw tokens or RS credentials.

### At the Resource Server

- [ ] Pre-auth/global validation budget exists before introspection.
- [ ] Post-auth quotas exist per **verified** issuer/client/tenant.
- [ ] Concurrency cap and bounded retry/backoff exist when AS is slow.
- [ ] Introspection cache has TTL capped by `exp` (if present) and revocation policy.
- [ ] Single-flight for the same token where useful, never substituting for random-token flood limits.
- [ ] Never allow negative caches to consume unbounded memory.
- [ ] Never cache 429/503/timeouts as authoritative active/inactive verdicts.
- [ ] Still verify audience, scope, expiry, sender binding, and object-level policies.
- [ ] Never bypass auth when quota is exceeded or the limiter is unavailable.
- [ ] HTTP 401/403/429/503 are distinguished with appropriate retry guidance.

### At the gateway, telemetry, and operations

- [ ] `X-Forwarded-For` is trusted only from configured ingresses.
- [ ] Tokens/raw Authorization never become quota keys, logs, or metric labels.
- [ ] Distributed rate limiter updates atomically or uses an appropriate budget partitioning mechanism.
- [ ] Monitor 429s, false positives, limiter errors, and AS p99.
- [ ] Run shadow/canary rollouts, cold-cache tests, and traffic spike tests.
- [ ] Have playbooks for AS outages, token revocation, and key/replica propagation.
- [ ] If using DPoP, the `jti` replay cache is a **separate** check from rate limiting.
- [ ] If using mTLS-bound tokens, proof/certificate binding is checked separately.
- [ ] If APIs have non-idempotent side effects, enforce an idempotency contract.
- [ ] Have runbooks to adjust limits without expanding OAuth privileges.

## 27. Self-check questions

1. Why isn't using the same bearer access token multiple times automatically a replay attack?
2. Does a 100 requests/minute rate limit stop an attacker from using a stolen token once a minute?
3. What is the difference between **API quota** and **validation/introspection budget**?
4. Why does the AS need quotas keyed by authenticated RS caller instead of `token_type_hint`?
5. Why shouldn't raw tokens be used as pre-auth quota keys?
6. When is using IP helpful, and when can IP-based limits block legitimate users?
7. What weakness does a fixed window have at the boundary between two windows?
8. Which different resources do token buckets and concurrency limits protect?
9. If the AS returns HTTP 429, can the RS treat the token as `active:false`?
10. Why must the introspection cache TTL be capped by `exp`?
11. Why can an overly low rate limit delay re-verifying a revoked token?
12. How does single-flight handle 500 requests with the same token, and why doesn't it solve token spraying?
13. Why don't per-process limiters enforce a shared quota across 10 RS pods?
14. During a Redis limiter outage while the AS remains healthy, may token verification be skipped?
15. How does a DPoP `jti` replay cache differ from normal rate limiting?
16. Why doesn't mTLS certificate binding eliminate the need for request rate limiting?
17. Why are idempotency keys still required for payment APIs despite rate limiting?
18. Which signals show one RS is starving another RS's introspection quota?
19. What test would you build to prove `429` is never written into a negative cache?
20. How can new quotas be rolled out without causing retry storms for legitimate clients?

## 28. Takeaways

**Rate-limiting validation protects token verification capacity, rather than replacing authentication decisions.** In **opaque access token** systems, limit requests pre-auth to stop floods, limit introspection by **authenticated RS caller**, and limit post-auth business usage by **authoritative client/tenant**.

**When quotas are exceeded, never skip token validation.** `429` signals throttling, **not** a conclusion that the token is `active:false`; `503` indicates inability to verify or temporary service unavailability, and also grants no access. The RS must still verify issuer, audience, scope, expiry, revocation, and object-level authorization from valid introspection/caches.

**Rate limiting is not a cryptographic anti-replay solution for Bearer tokens.** Mitigating abuse of stolen tokens additionally requires credential protection, lifetimes, revocation, monitoring, and where appropriate **mTLS/DPoP sender constraints**. With DPoP, verifying `jti` replay cache/`ath`/proofs is mandatory per profile and independent of quotas. For APIs with side effects, idempotency is another layer.

A sound design combines **rate budgets, concurrency budgets, tight cache TTLs, cross-RS fairness, atomic distributed state, backoff/jitter, non-leaking observability, and distributed failure testing**.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, client authentication, and OAuth grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential usage and handling `invalid_token` / `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection callers, and caching metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens when needed.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof, `jti`, `iat`, `ath`, and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token and client security recommendations.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): defines `429 Too Many Requests`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Retry-After` and HTTP semantics.

*Token buckets, fixed/sliding windows, Redis Lua, tiered quotas, and SLOs in this lesson are implementation techniques; the OAuth RFCs do not mandate a single specific rate-limiting algorithm for all products.*
