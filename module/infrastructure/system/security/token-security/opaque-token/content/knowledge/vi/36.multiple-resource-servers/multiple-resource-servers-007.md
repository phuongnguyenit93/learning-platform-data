# Cache giữa nhiều Resource Server: chia sẻ kết quả introspection mà không vượt ranh giới tin cậy

**Chương:** Nhiều resource server  
**Bài học:** Cache giữa resource server  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Trong OAuth 2.0, **opaque access token** thường là một chuỗi khó đoán mà Resource Server (RS) không thể tự giải mã để biết chủ thể, scope, audience, expiry hay trạng thái thu hồi. RS xác minh qua **OAuth 2.0 Token Introspection (RFC 7662)** tại Authorization Server (AS). Khi một hệ thống có nhiều RS instances, nhiều dịch vụ hoặc nhiều vùng triển khai, câu hỏi nảy sinh: **có nên dùng một cache chung cho kết quả introspection không?**

Vấn đề không đơn thuần là “đặt Redis giữa các pods”. Hai loại triển khai có mức độ an toàn rất khác nhau:

- **Nhiều replicas của cùng một Resource Server**: ví dụ năm pods của Orders API cùng sử dụng issuer, introspection caller, audience, token profile và chính sách xác thực. Cache chung *có thể phù hợp* nếu key, TTL và bảo vệ dữ liệu được thiết kế đúng.
- **Nhiều Resource Server khác nhau**: ví dụ Orders, Billing, Reports cùng hỏi một AS. Dù token string giống nhau, **AS có thể cho từng introspection caller xem metadata khác nhau**; audience, scope, sender binding, quyền đối với từng tài nguyên và policy version cũng khác. Một cache global “token → active + principal” **thường không an toàn**.

Mục tiêu của bài là thiết kế cách **chia sẻ bằng chứng token active có giới hạn** giữa các RS instances khi phù hợp, đồng thời duy trì issuer, audience, caller authorization, scope, revocation, caching TTL, mTLS/DPoP proof và khả năng chịu lỗi. Đây là một phần của module học opaque token so với JWT và cơ chế RS kiểm tra token bằng introspection.

> **Nguyên tắc cốt lõi:** không có một “cache active toàn hệ thống” mặc nhiên đúng cho mọi Resource Server. Một kết quả `active:true` chỉ được tái sử dụng **trong trust context mà AS đã xác minh và cho phép**, tới đúng deadline; nó **không chuyển quyền** từ RS này sang RS khác và không thay authorization của request hiện tại.

**Phạm vi kỹ thuật:** các đoạn code minh họa sử dụng Spring Boot 3.x, Spring Security 6.x, Java 17+, Redis và RFC 7662; một số class/constructor có thể khác theo phiên bản. Phải đối chiếu dependencies/Javadoc thật, không xem ví dụ là bộ khung có thể đưa vào production mà không chạy kiểm thử.

## Mục tiêu học tập

1. Hiểu sự khác biệt giữa cache **nhiều pods cùng một RS** và cache **giữa các RS khác audience/policy**.
2. Biết **AS introspection caller** có thể là một ranh giới bảo mật, không chỉ username/password để gọi HTTP.
3. Nhận ra `active:true` không tự chứng minh đúng audience, đủ scope hay có quyền trên object cụ thể.
4. Đánh giá local L1, shared Redis L2, per-RS namespaces, gateway/broker và no-cache.
5. Thiết kế cache key bằng **HMAC token + issuer + RS caller + audience + profile + policy version**, không lộ raw token.
6. Tính và bảo toàn TTL tuyệt đối qua các cache tiers, không làm token active “sống lại” khi hop qua pod/region.
7. Xử lý revocation event, AS replica lag, stale snapshot, bất đồng bộ và race giữa invalidation với cache fill.
8. Chống cache poisoning, cross-tenant/issuer/resource confusion, leak PII và privilege escalation.
9. Thực hiện mTLS/DPoP proof validation **từng request** dù introspection status đã được cache.
10. Viết Spring Security/Redis adapter có check fail-closed, test concurrency, fault injection và vận hành có thể đo đạc.

---

## 1. Bài toán: một token, nhiều Resource Server

Một công ty giả định có ba API:

| Resource Server | Audience được AS cấp | Scope tiêu biểu | Đặc thù |
| --- | --- | --- | --- |
| **Orders API** | `orders-api` | `orders:read`, `orders:write` | User/tenant/order ownership |
| **Billing API** | `billing-api` | `payments:read`, `payments:approve` | Giao dịch nhạy cảm, có thể yêu cầu mTLS-bound token |
| **Reports API** | `reports-api` | `reports:read` | Workload Client Credentials, quota và data visibility |

Cả ba cùng gọi `https://auth.example.test/oauth2/introspect`. Nhưng **mỗi RS có một introspection caller identity riêng**, được AS phân quyền xem token metadata cho resource của nó. Việc cả ba dùng chung AS **không** làm mọi token có thể sử dụng ở cả ba API.

```mermaid
flowchart TB
    CLIENT["OAuth Clients"] --> O["Orders API"]
    CLIENT --> B["Billing API"]
    CLIENT --> R["Reports API"]

    O --> OC["Caller: orders-rs"]
    B --> BC["Caller: billing-rs"]
    R --> RC["Caller: reports-rs"]
    OC --> AS["Authorization Server Introspection"]
    BC --> AS
    RC --> AS
    AS --> DB[("Token + Grant State")]

    O -. "tenant/order policy" .-> OD["Orders Domain"]
    B -. "transaction + mTLS proof" .-> BD["Billing Domain"]
    R -. "workload quota" .-> RD["Reports Domain"]
```

Nếu tạo một Redis key đơn giản:

```text
token:<opaque-token> -> {active:true, sub:"user-42", scope:"orders:read"}
```

rồi cả ba RS đọc được, ít nhất bốn rủi ro xuất hiện:

1. **Credential leak:** raw bearer token nằm trong Redis key/dumps/logs.
2. **Audience confusion:** Billing có thể coi verdict của Orders là bằng chứng token hợp lệ cho Billing.
3. **Caller-specific privacy leak:** AS chỉ cho Orders biết `sub`/scope, nhưng Billing nhận lại từ cache mà không được AS ủy quyền.
4. **Policy confusion:** scope/authorities được map cho Orders có thể được hiểu thành quyền tại Reports/Billing.

### 1.1. Cùng token string chưa chắc cùng “bằng chứng”

Đối với một RS nhất định, “token T active” phải được đọc cùng ngữ cảnh:

```text
(token=T,
 trusted issuer=AS-A,
 introspection caller=orders-rs,
 expected audience=orders-api,
 token profile=bearer,
 validation policy=v7,
 observed at=t0,
 cache deadline=t0+5s)
```

**Bỏ bất kỳ phần nào có ảnh hưởng tới authorization** ra khỏi cache namespace có thể làm hai verdict vốn khác nhau dùng chung một entry.

## 2. Phân biệt "nhiều replicas" với "nhiều RS khác nhau"

Đây là câu hỏi quyết định kiến trúc trước cả việc chọn Redis.

### 2.1. Nhiều instances của cùng Orders API

```text
orders-pod-1 ─┐
orders-pod-2 ─┼── Shared Redis namespace orders:v7
orders-pod-3 ─┘
               └── AS introspection với caller orders-rs
```

Nếu cả ba pods có **cùng AS trust configuration, cùng audience, cùng caller authorization, cùng token profile và mapping policy**, việc chia sẻ một **verified active snapshot** trong TTL là khả thi. Vẫn phải bảo vệ Redis, TTL, revocation và chống concurrent stale writes.

### 2.2. Orders và Billing là hai Resource Servers khác nhau

```text
Orders:  AS caller orders-rs, aud=orders-api
Billing: AS caller billing-rs, aud=billing-api
```

**Không** dùng chung `principalCache[T]`, kể cả nếu AS issuer giống nhau. Hai dịch vụ có thể dùng **cùng Redis cluster hạ tầng** nhưng phải có **logical/physical isolation**: key namespaces, access controls và serialized metadata riêng. Billing phải kiểm mTLS proof; Orders không tự có quyền xem Billing token details.

### 2.3. Cùng host/process không làm hai RS thành một

Một gateway có thể host nhiều route/resource profiles trong cùng JVM. Nếu `/api/orders/**` và `/api/billing/**` có trust/policy khác nhau, chúng vẫn là **hai security contexts**. Không được dùng một cache chỉ khóa theo token string vì “cùng application”.

### 2.4. Cùng resource nhưng khác triển khai policy

Orders v7 và Orders v8 có thể map scope khác nhau, yêu cầu `exp/nbf` khác nhau hoặc đã đổi AS caller credentials. Khi rollout song song, hãy tách `policyVersion` để tránh phục vụ snapshot đã validate bằng quy tắc cũ.

## 3. OAuth/RFC 7662: introspection là quan hệ có phân quyền

RS gọi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "scoped-subject-42",
  "exp": 1893456900
}
```

Trong RFC 7662, `active` **là trường bắt buộc**, kiểu boolean; `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` và những metadata khác là **tùy chọn theo chuẩn**, dù AS–RS contract có thể yêu cầu chúng.

### 3.1. Introspection caller identity quan trọng

AS phải xác thực và phân quyền caller của introspection endpoint. AS có thể hạn chế:

- Caller nào được hỏi về token của client/issuer/tenant nào.
- Audience nào của token caller được biết.
- Metadata nào được trả: `sub`, `username`, `client_id`, `scope`, `cnf`…
- Token của audience khác sẽ nhận `active:false` hoặc một response bị giới hạn theo chính sách của AS.

Nếu cache của Orders chứa metadata mà AS **không cho Billing thấy**, việc Billing đọc lại từ Redis là **bypass authorization tại introspection endpoint**. Cache không được cấp một quyền nhìn dữ liệu mới.

### 3.2. HTTP 200 không bằng active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Đó là introspection request xử lý thành công, **token không active**. Không cache response này vào positive cache rồi tạo principal.

### 3.3. Lỗi AS không phải token verdict

```text
AS HTTP 401 do RS caller auth thất bại -> misconfiguration/trust issue
AS HTTP 429                        -> AS unavailable/throttled
AS HTTP 503/timeout                -> chưa xác minh được
AS HTTP 200 active:false          -> verified inactive
AS HTTP 200 active:true           -> candidate positive result
```

Một shared cache **không được biến 503 thành `active:true`**, cũng không nên ghi negative verdict `active:false` giả chỉ vì AS timeout.

## 4. Active, audience, scope, expiry và authorization vẫn tách biệt

Một token có `active:true` chỉ cho biết AS xem token là active theo hợp đồng tại thời điểm xác minh. Nó không tự nói request vào Orders được phép.

Ví dụ token:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:approve",
  "exp": 1893456900
}
```

Với Billing, token có thể phù hợp audience. Với Orders, dù cache chung thấy `active:true` thì **phải từ chối sai audience**, không map `payments:approve` thành `orders:write`.

### 4.1. Các lớp phải đồng thời đạt

```mermaid
flowchart TD
    REQ["Request to Orders"] --> TRUST["Trusted issuer + RS caller context"]
    TRUST --> V{"Fresh verified active evidence?"}
    V -->|Miss| AS["AS introspection"]
    V -->|Hit| META["Recheck expiresAt + context"]
    AS --> META
    META --> AUD{"Expected audience present?"}
    AUD -->|No| DENY["Reject"]
    AUD -->|Yes| SCOPE{"Required scope granted?"}
    SCOPE -->|No| DENY
    SCOPE -->|Yes| BIND{"Sender proof required & valid?"}
    BIND -->|No| DENY
    BIND -->|Yes| OBJ{"Tenant/owner/object policy?"}
    OBJ -->|No| DENY
    OBJ -->|Yes| OK["Authorized"]
```

Các điều kiện không nhất thiết thực hiện đúng thứ tự code trong sơ đồ, nhưng **không được bỏ điều kiện** do cache hit.

### 4.2. Scope thành authority chỉ trong context của RS

Spring Security thường map `scope=orders:read` sang `SCOPE_orders:read`. Nhưng token có thể chứa scopes cho nhiều resource; không copy toàn bộ authorities từ một cached principal của dịch vụ khác. Tạo resource-scoped authorities từ **verified scopes giao với allowlist** cho chính RS.

### 4.3. Business policy không được cache chung với token state

`SCOPE_orders:read` cho phép **loại hành động** đọc đơn, không tự cho phép đọc `order-123` của tenant khác. Object authorization phải kiểm subject/tenant/owner theo nguồn nghiệp vụ và thời điểm phù hợp.

## 5. Bốn topology cache phổ biến

### 5.1. Phương án A — chỉ local cache trong mỗi RS instance

```text
Orders pod-1 -> local Caffeine -> AS
Orders pod-2 -> local Caffeine -> AS
Billing pod-1 -> local Caffeine -> AS
Reports pod-1 -> local Caffeine -> AS
```

**Ưu:** hit nhanh, ít network, đơn giản phân vùng bảo mật. **Nhược:** nhiều cold misses qua pods, invalidation có thể không tới mọi pod, không chia sẻ cache khi scale horizontally.

### 5.2. Phương án B — shared Redis L2 cho các replicas của một RS

```mermaid
flowchart LR
    subgraph Orders
        P1["orders-pod-1 L1"] --> REDIS[("L2 Redis orders namespace")]
        P2["orders-pod-2 L1"] --> REDIS
        P3["orders-pod-3 L1"] --> REDIS
    end
    REDIS --> MISS["L2 miss -> authorized introspection caller"]
    MISS --> AS["Authorization Server"]
```

**Ưu:** tận dụng lặp token trên nhiều pods, một nơi invalidation cho L2. **Nhược:** Redis thành dependency, thêm consistency/security, L1 invalidation vẫn phải giải quyết. Với nhiều L1 pods, **không reset TTL từ khi đọc Redis**.

### 5.3. Phương án C — cùng Redis cluster nhưng namespace/ACL riêng cho từng RS

```text
Redis cluster:
  keyspace/orders/v7/*   -> only orders-rs (caller identity orders-rs)
  keyspace/billing/v12/* -> only billing-rs
  keyspace/reports/v3/*  -> only reports-rs

No cross-reading of cached principals/projections.
```

**Đây thường là lựa chọn thực tế hơn “global cache chung”**. Có thể tận dụng một cluster hạ tầng nhưng giữ nguyên ranh giới introspection caller/audience/policy, có Redis ACL và nếu cần tách database/cluster cho workload nhạy cảm.

### 5.4. Phương án D — centralized introspection broker

```mermaid
flowchart TD
    O["Orders RS"] --> BROKER["Trusted introspection broker"]
    B["Billing RS"] --> BROKER
    R["Reports RS"] --> BROKER
    BROKER --> AS["Authorization Server"]
    BROKER --> CACHE[("Per-caller scoped cache")]
    BROKER --> AUTHZ["Authorize RS caller + audience + metadata projection"]
```

Broker có thể giảm logic lặp ở nhiều RS, nhưng lúc này nó là **một security-sensitive service** phải:

1. Xác thực RS caller trên từng request.
2. Kiểm caller được introspect loại token/audience nào.
3. Chỉ trả metadata theo đúng quyền caller; không lấy principal của Orders trả cho Billing.
4. Giữ cache entries theo caller/policy hoặc **chứng minh rõ equivalence của projection**.
5. Hạn chế raw token exposure, TLS/mTLS, rate-limit, audit và blast radius.
6. Có HA, SLO, replay handling, stale policy và fail-closed.

Đừng xây broker chỉ để “có một cache thật to” rồi bỏ authorization; đó là chuyển rủi ro từ AS sang một trust boundary khó kiểm soát hơn.

## 6. Chọn topology bằng ma trận quyết định

| Điều kiện | Local L1 | Shared L2 per-RS | Common broker | Global token-only cache |
| --- | --- | --- | --- | --- |
| Cùng RS replicas | Phù hợp | Phù hợp nếu bảo vệ tốt | Có thể nhưng thêm hop | **Không nên** |
| Orders/Billing/Reports khác audience | Cache tách | Cache tách keyspace/ACL | Phải authorize từng caller | **Không an toàn** |
| AS response per caller | Tách tự nhiên | Tách namespaces bắt buộc | Bắt buộc kiểm projection | **Rò metadata** |
| Muốn giảm cold misses xuyên pods | Hạn chế | Có lợi | Có lợi | Không biện minh rủi ro |
| Có revoke SLA rất chặt | TTL ngắn/invalidation | Phức tạp hơn do L1+L2 | Broker phải có consistency | Khó kiểm soát |
| Cần dễ audit/độc lập dịch vụ | Tốt | Khá tốt | Tập trung nhưng rộng quyền | Kém |
| Outage Redis | Không ảnh hưởng nếu chỉ L1 | Cần fallback hợp lệ | Broker chịu ảnh hưởng | Đường lỗi khó tách |
| Privacy minimization | Dễ kiểm | Cần ACL/encryption | Cần per-caller response | **Khó kiểm soát** |

**Mặc định an toàn:** bắt đầu bằng local cache hoặc shared cache **chỉ giữa replicas có cùng security contract**; mở rộng sang broker khi có yêu cầu rõ về vận hành và security governance. Không dùng một verdict token-only làm sự thật toàn hệ thống.

## 7. Thiết kế trust context trước khi thiết kế key

Định nghĩa một `TrustContext` từ **server-side trusted configuration**, không lấy trực tiếp từ HTTP header hoặc phần chưa được xác minh của token.

```text
TrustContext:
    environment       = prod
    issuer_id         = as-primary
    as_endpoint_alias = primary-introspection
    rs_caller_id      = orders-rs
    resource          = orders-api
    token_profile     = bearer-only
    schema_version    = v3
    validation_policy = orders-v7
```

### 7.1. Có thật cần tenant trong key?

**Nếu AS introspection response phụ thuộc tenant/caller context**, tenant đã xác minh có thể là thành phần bắt buộc của cache namespace. Nhưng nếu “tenant” chỉ được client gửi qua `X-Tenant-ID`, **không** được dùng làm bằng chứng cho một scoped active verdict.

Có thể thiết kế:
- **Token-status cache** chỉ phụ thuộc AS caller/issuer/resource và không chứa domain tenant decision.
- **Membership cache** riêng theo subject + tenant có thẩm quyền, TTL/invalidation riêng.
- **Authorization** kiểm tenant của object tại request layer.

Tách ba thứ này thường ít rủi ro hơn nhét hết vào một cached `Authentication(ALLOW)`.

### 7.2. Issuer opaque token không tự chứa `iss`

Không thể giải mã một opaque token bất kỳ để lấy issuer tin cậy. Nếu hệ thống có nhiều AS, cách chọn phải đến từ server-side route/config/client registration mapping hoặc một **trusted token routing protocol** được AS/RS thiết kế. Đừng thử mọi AS rồi vô tư gửi raw token đi khắp nơi.

### 7.3. Mỗi AS/RS caller có thể thấy metadata khác

Nếu AS áp **data minimization per caller**, cache key phải phân biệt caller. Đồng thời cache value chỉ được chứa những fields mà caller đó có quyền dùng; một Redis ACL tốt **không thay** kiểm quyền trong ứng dụng.

## 8. Cache key: dùng HMAC và domain separation

**Không** đặt raw bearer token vào Redis key:

```text
WRONG:
    oauth:token:<RAW_OPAQUE_ACCESS_TOKEN>
```

Một cache key tốt gồm **trusted context namespace** và một **keyed digest** của raw token.

```text
key =
  "oauth:introspect:active:v3:" +
  environment + ":" + issuer_id + ":" +
  rs_caller_id + ":" + audience + ":" +
  token_profile + ":" + policy_version + ":" +
  BASE64URL(HMAC_SHA256(cache_key_secret, raw_token))
```

### 8.1. Vì sao HMAC thay vì raw token hoặc plain hash?

- Raw token là **bearer credential**; log Redis key listing có thể làm mất an toàn API.
- Plain SHA-256 che token trực tiếp nhưng vẫn có **cross-service linkability**, và không chống guessing đối với token entropy thấp bằng một secret nội bộ.
- HMAC-SHA256 dùng secret riêng giảm việc suy ngược/so sánh token giữa domains nếu domain/key separation được áp đúng.
- Không lấy HMAC secret từ introspection caller password để “tiện” vì rotation/trust purpose khác nhau.

### 8.2. Không đưa token digest vào metrics

Ngay cả HMAC fingerprint vẫn là một **stable correlation identifier** trong phạm vi key. Không dùng làm Prometheus label hoặc tracing baggage. Chỉ log safe outcome và route group.

### 8.3. Cache HMAC secret rotation

Khi secret đổi K1→K2, keys cũ có thể không truy cập được. Cách đơn giản nhất: **increment key namespace và flush old namespace an toàn**, chấp nhận cache cold misses. Nếu muốn dual-read keys, phải có lifecycle/TTL rất chặt và không kéo dài expiry; đừng dùng dual-key fallback vô thời hạn.

### 8.4. Redis hash-slot và key names

Trong Redis Cluster, các dạng `{...}` hash tags có thể ảnh hưởng phân bố keys. Đừng gom toàn bộ tokens vào một slot vì một prefix constant chỉ để “dễ debug”. Thiết kế key distribution phù hợp load, nhưng **không làm suy yếu token secrecy hay isolation**.

## 9. Cache value: verified evidence tối thiểu, không phải raw AS response

Một entry có thể biểu diễn:

```json
{
  "schema_version": 3,
  "issuer_id": "as-primary",
  "rs_caller_id": "orders-rs",
  "audience": "orders-api",
  "token_profile": "bearer-only",
  "policy_version": "orders-v7",
  "verified_at": "2030-01-01T00:00:00Z",
  "cache_until": "2030-01-01T00:00:05Z",
  "token_expires_at": "2030-01-01T00:10:00Z",
  "subject_ref": "scoped-subject-42",
  "scopes": ["orders:read"]
}
```

**Không lưu**:
- `raw_token` hoặc `Authorization: Bearer …`;
- AS `client_secret` hoặc private key;
- full introspection JSON có email/username/jti/PII không cần;
- `active` từ một AS response chưa xác minh schema;
- final authorization decision `ALLOW order-123` như token validity;
- unverified tenant or “ROLE_ADMIN” từ client header.

### 9.1. Positive-only cache type

Nếu hệ thống cache **chỉ verified active entries**, hãy đặt schema/type không cho phân biệt token error bằng một boolean mơ hồ. `active:false` và “AS unavailable” nên là **kết quả riêng**, không thuộc cùng một positive cache data type.

### 9.2. Minimal metadata vẫn phải đủ để xác minh

Nếu RS cần `aud`, `exp` và `cnf`, không được bỏ chúng chỉ vì muốn “tối ưu payload”. Đối với mTLS/DPoP-bound tokens, cache có thể giữ binding metadata nhưng **request proof verifier** vẫn phải hoạt động ở từng request.

### 9.3. Không tin mọi dữ liệu trong Redis vô điều kiện

Shared cache là **một trust boundary**. Nếu ai có quyền Redis write có thể tạo entry active giả, họ có thể khiến RS cấp Authentication dù AS chưa từng xác minh. Cần:
- Redis RBAC/ACL tối thiểu và network isolation;
- TLS, encryption at rest/backup controls;
- schema validation và trusted key namespaces;
- nếu threat model bao gồm Redis writer compromise: **integrity protection cho value** (MAC/signature bằng key chỉ verifier có), hoặc không dùng Redis như nguồn evidence đủ để cấp quyền;
- review access/incident response cho những người có quyền sửa cached authentication state.

## 10. Expiry/TTL: không làm cache sống lâu hơn token

**RFC 7662 cho phép caching theo policy phù hợp, nhưng một response có `exp` không được cache vượt thời hạn token đó.** Mỗi entry phải có TTL theo giới hạn **nhỏ nhất**.

Giả sử:

- `exp`: expiry token tuyệt đối, Unix seconds ở wire.
- `verified_at`: lúc RS nhận verdict từ AS.
- `ttl_as`: giới hạn AS–RS cache contract khi có.
- `ttl_rs`: giới hạn RS cache policy.
- `ttl_risk`: giới hạn revoke exposure của resource.
- `margin`: thời gian dự phòng clock skew, network latency và uncertainty.

\[
TTL_{\text{effective}}
= \max\left(0,\min\left(
TTL_{\text{as}}, TTL_{\text{rs}}, TTL_{\text{risk}},
exp-now-margin
\right)\right)
\]

Nếu không có `ttl_as` theo contract, không cần invent nó như một con số; vẫn phải có `ttl_rs/risk` và giới hạn `exp`.

### 10.1. Ví dụ TTL

```text
now               = 12:00:00 UTC
token expires     = 12:00:08 UTC
AS allowed TTL    = 10 seconds
RS max TTL        = 5 seconds
risk max TTL      = 3 seconds
clock margin      = 1 second

effective TTL = min(10,5,3,7) = 3 seconds
cache_until  = 12:00:03 UTC
```

Không reset TTL khi request thứ hai cache hit lúc 12:00:02. Nếu token bị revoke lúc 12:00:01, cache có thể stale tới 12:00:03 theo chính sách đó.

### 10.2. `exp` thiếu

`exp` là **optional theo RFC 7662**, nhưng nếu RS contract bắt buộc expiry để caching thì:
- response thiếu exp → **không tạo positive cache entry**;
- nếu chính sách RS bắt buộc exp để xác thực token → reject;
- chỉ áp một TTL rất ngắn không dựa exp **khi AS–RS contract cung cấp giới hạn bảo đảm khác và đã được review**.

Không coi exp thiếu nghĩa là “vĩnh viễn active”.

### 10.3. Không nhầm seconds và milliseconds

```java
// RFC 7662 exp: NumericDate seconds
Instant tokenExpiresAt = Instant.ofEpochSecond(1893456900L);

// SAI nếu tưởng số trên là JavaScript milliseconds:
Instant wrong = Instant.ofEpochMilli(1893456900L);
```

AS-backed Java adapter có thể normalize `exp` thành `Instant`; kiểm actual type/schema trong integration tests.

## 11. L1 local + L2 Redis: giữ thời gian tuyệt đối

Hệ thống hai tầng dễ mắc lỗi “cache đã cũ được cấp thêm TTL”.

```mermaid
sequenceDiagram
    participant P1 as Orders Pod A
    participant L2 as Shared Redis L2
    participant P2 as Orders Pod B
    participant AS as Authorization Server

    P1->>AS: Introspect T at 10:00:00
    AS-->>P1: active=true
    P1->>L2: SET positive(T), cacheUntil=10:00:05, TTL=5s
    P2->>L2: GET T at 10:00:04
    L2-->>P2: cacheUntil=10:00:05
    Note over P2: L1 TTL <= 1 second (not new 5 seconds)
    P2->>P2: Local cache hit at 10:00:06
    Note over P2: Expired evidence -> reject/re-introspect
```

### 11.1. Nguyên tắc

**`cache_until` là deadline tuyệt đối của lần xác minh gốc.** Tầng L2 không cấp thêm thời gian cho L1. Tầng L1 không gia hạn khi read hit. L1 TTL phải là:

\[
TTL_{\mathrm{L1}} \leq
\min(TTL_{\mathrm{localMax}}, cacheUntil-now, exp-now-margin)
\]

### 11.2. Dùng wall clock và monotonic clock đúng chỗ

- `Instant`/Unix time để so `exp`, `cacheUntil` xuyên hosts.
- Monotonic ticker của Caffeine cho countdown của entry trong JVM.
- Trên mỗi cache hit, vẫn kiểm **absolute expiry** và context; cache backend eviction có thể chưa xóa record.
- Đồng bộ NTP, chọn safety margin từ skew/latency thực đo.

### 11.3. Redis TTL là housekeeping, không phải bằng chứng duy nhất

Redis TTL giúp tự xóa entry nhưng RS **không** nên dựa hoàn toàn vào việc Redis đã evict đúng lúc. Deserialize và kiểm `now < cacheUntil`, `now < exp`, schema/policy version trên mỗi L2 hit.

### 11.4. Không dùng sliding `expireAfterAccess` cho active verdict

Nếu mỗi hit reset TTL 5s, token dùng liên tục có thể được coi active mãi dù AS đã revoke. Dùng fixed deadline tính từ lúc AS xác minh, không đặt lại từ lúc cache access.

## 12. Không lẫn expiry token, membership và authorization decision

Một token `scope=orders:read` có thể còn active đến 13:00, nhưng:

- User bị xóa khỏi tenant lúc 12:10.
- Order chuyển owner lúc 12:15.
- RS chính sách yêu cầu extra approval lúc 12:20.

Cache `active:true` **không giải quyết** những thay đổi này. Nếu hệ thống muốn cache membership/ownership, đó là **cache khác**, TTL/invalidation/version riêng và có thể phải kiểm tại transaction boundary.

### 12.1. Phân biệt ba loại cache

| Cache | Nguồn sự thật | Khóa phù hợp | Invalidation |
| --- | --- | --- | --- |
| Token active evidence | AS state | Issuer/RS/audience/HMAC(token)/policy | Expiry, revoke, AS consistency |
| Tenant membership | Trusted Directory | Issuer+subject+tenant+policy | Suspension, membership revision |
| Object authorization | Domain DB/policy | Actor+action+object+policy | Owner/status/policy/data changes |

**Không copy một cached `Authentication(ALLOW)` ra cho mọi order chỉ vì token key giống nhau.**

### 12.2. JWT khác ở điểm nào?

Signed JWT có thể được RS xác minh chữ ký cục bộ với public keys/JWKS, nhưng **JWKS cache không phải token revocation cache**. Một JWT có `exp` và chữ ký hợp lệ vẫn có thể cần token-status/invalidation nếu bài toán yêu cầu revoke sớm. Vì vậy lựa chọn JWT không tự xóa vấn đề thu hồi hay domain authorization, chỉ thay đổi đường xác minh thông thường.

## 13. Revocation giữa nhiều RS: không có “active mãi mãi”

Khi AS revoke token T, cache tại mỗi RS có thể vẫn giữ `active:true` từ lúc trước. Việc chia sẻ Redis giúp xóa **một nơi** dễ hơn, nhưng không tự xóa các L1 caches của mọi pod.

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant P1 as Orders Pod A
    participant L2 as Shared Redis
    participant P2 as Orders Pod B
    participant AS as Authorization Server

    CL->>P1: Bearer T
    P1->>AS: Introspect T
    AS-->>P1: active=true, exp
    P1->>L2: Cache active until 10:00:05
    P2->>L2: L2 hit T
    L2-->>P2: Active evidence until 10:00:05
    Note over P2: Optional L1 hit ≤ remaining TTL
    AS->>AS: Revoke T at 10:00:02
    CL->>P2: Bearer T at 10:00:03
    Note over P2: Stale evidence may be used within approved window
    P2-->>CL: Authorization still checks scope/object
    CL->>P2: Bearer T at 10:00:06
    P2->>AS: Fresh introspection
    AS-->>P2: active=false
    P2-->>CL: Reject
```

### 13.1. Độ trễ thu hồi thực tế

Có ít nhất ba nguồn trì hoãn:

1. **AS state/replica lag:** AS replica trả active cũ sau khi revoke commit.
2. **L2 Redis cache:** cached entry còn trong TTL cho phép.
3. **L1 local cache trên mỗi pod/region:** có thể giữ evidence tới deadline ban đầu.

Nếu người triển khai gọi một trong các thời hạn đó là “tối đa 5 giây” nhưng quên AS replica lag 60 giây, cam kết revoke sẽ không đúng.

### 13.2. Khung ước lượng

```text
AS commit revoke at t0
AS regional replicas converge at t1
Last RS cached-positive evidence expires at t2
All RS observe deny by t3

Actual measured enforcement lag = t3 - t0.
```

Không cộng ba TTL như công thức tổng quát nếu chúng có thể chồng lên nhau; đo **end-to-end** từ commit đến deny ở tất cả RS/regions. Cần biết p95/p99/max và outliers.

### 13.3. Revoke SLA cần quyết định trước TTL

Nếu yêu cầu “token mất hiệu lực trong vòng 1 giây”, L2 TTL 30 giây mâu thuẫn, trừ khi có cơ chế invalidation **đáng tin, có xác nhận** và policy chấp nhận residual window. Với payments/privileged access, nên cân nhắc TTL rất thấp hoặc introspection mỗi request, kết hợp AS state consistency cao.

## 14. Invalidation events: hữu ích nhưng không đủ một mình

AS hoặc một service có thể phát sự kiện:

```json
{
  "event_type": "oauth.token.revoked",
  "issuer": "as-primary",
  "token_reference": "non-secret-authoritative-reference",
  "state_version": 44,
  "committed_at": "2030-01-01T00:00:02Z"
}
```

Đây là **event nội bộ minh họa**, không phải format bắt buộc của RFC 7009 hay RFC 7662. Không phát raw bearer token ra message bus để dùng làm cache key.

### 14.1. Không assume token reference bằng cache key

Token store của AS có thể dùng token ID hoặc lookup digest khác HMAC mà RS dùng. Muốn invalidate phải có cơ chế tương thích:
- AS/broker cung cấp **revocation reference** mà RS map đến entries an toàn.
- RS duy trì index tham chiếu có ACL, TTL và không chứa raw token.
- Hoặc purge toàn bộ namespace/policy batch, chấp nhận cache cold misses.
- Hoặc chỉ dựa TTL giới hạn trong trường hợp không thể invalidate chính xác và SLA cho phép.

**Không dùng plain token trong event/Redis key** để “dễ tìm”.

### 14.2. Event delivery không tuyệt đối

Có thể xảy ra:
- Event tới trễ một region.
- Event bị mất, bị nhân đôi hoặc đến đảo thứ tự.
- Pod mới bootstrap sau event và đọc lại một L2 stale entry.
- Redis invalidated nhưng L1 chưa nhận.
- AS replica chưa cập nhật nên request mới ghi lại cached active.
- Tài khoản/grant bị revoke hàng loạt chứ không chỉ token T.

TTL độc lập là **giới hạn cuối cùng** khi push invalidation gặp lỗi. Mọi event handler nên idempotent, có monitoring lag và playbook khi mất event.

### 14.3. Version/fencing cho trạng thái

Nếu AS hỗ trợ một **version đơn điệu có thẩm quyền** cho token/grant, cache hoặc broker có thể dùng `state_version` để ngăn bản cũ ghi đè quyết định revoke mới. Nhưng **RFC 7662 không bắt buộc trả state_version**; không tự chế version cục bộ rồi xem là bằng chứng AS mới nhất.

Với event revocation và fill concurrent, cần thiết kế compare-version/CAS hoặc **revocation tombstone** nếu có token/grant ID đáng tin. Redis DELETE đơn thuần không đủ chống một stale AS response đến muộn.

## 15. Race điển hình: invalidate rồi stale fill “hồi sinh” token

Tình huống:

```mermaid
sequenceDiagram
    participant R as Orders Pod A
    participant AS as Authorization Server
    participant E as Revocation Event
    participant REDIS as Redis Shared Cache

    R->>AS: Start introspection T
    Note over AS: Replica reads old active=true
    AS-->>R: Delayed active=true response
    E->>REDIS: DEL cache(T) after revoke
    Note over REDIS: Entry absent
    R->>REDIS: SET active=true, TTL=5s
    Note over REDIS: Token appears active again after invalidation
```

**Tên vấn đề:** stale cache fill sau invalidation. Nó xảy ra khi response được đọc trước revoke nhưng ghi cache sau revoke event hoặc AS replica stale.

### 15.1. Hướng khắc phục theo mức đảm bảo

- **TTL ngắn:** giới hạn thời gian sai, nhưng không đảm bảo zero stale.
- **AS read consistency:** đảm bảo introspection sau revoke không trả active lại từ replica cũ.
- **Versioned state/tombstone:** ghi revoke marker với version/committed time đáng tin; CAS từ chối stale fill.
- **Cache-fill fencing:** load ghi cache chỉ khi generation/version hiện tại chưa thay đổi so với lúc bắt đầu.
- **Revocation notification + acknowledgement:** phát tới L1/L2, theo dõi convergence, có fallback revoke SLA nếu mất event.

### 15.2. Fencing không thay AS authoritative state

Một `generation++` trong Redis chỉ phát hiện concurrent writes **mà nó biết**. Nếu AS stale trả active với version không có hoặc event mất, client vẫn có thể nhận stale verdict. Cần cam kết từ AS về state ordering hoặc TTL/risk SLO đủ chặt.

### 15.3. Không khôi phục token revoked bằng L2 backup

Redis snapshot/restore có thể mang về cached `active:true` từng bị invalidated. Sau restore phải:
- loại stale entries theo `cache_until`/`exp`;
- kiểm generation/policy/schema và revocation tombstones;
- thường **flush positive token cache** thay vì phục hồi một tập cached authentication states không chắc freshness;
- không coi backup Redis là token store authoritative.

## 16. Multi-level cache: các lỗi consistency thường gặp

### 16.1. L1 có entry dù L2 đã xóa

Một L2 DEL không tự xóa L1 Caffeine. Cần pub/sub/invalidation tới mọi pods hoặc L1 TTL ngắn hơn revoke SLA; nếu không, mô tả “Redis đã invalidate” có thể khiến người vận hành tin sai.

### 16.2. L1 mới nạp từ L2 sát expiry

Pod B nhận L2 cached evidence khi còn 0,2 giây rồi set L1 TTL 5 giây. Đây là **TTL extension**. Phải giữ `cache_until` và tính `remainingTTL`, hoặc bỏ local caching khi thời gian còn quá ngắn.

### 16.3. L2 outage giữa read và write

Không được nạp entry từ một Redis error rồi giả định active. Nếu cache miss/error, **gọi AS** với deadline nếu cho phép; nếu AS cũng unavailable, fail closed.

### 16.4. AS caller credential rotate

Cache hit có thể che một pod vẫn dùng caller secret cũ. Khi rotate, test **cache miss** tới AS từ từng pod/region để xác nhận credential mới thực sự hoạt động. Không dựa vào hit ratio cao mà kết luận rollout thành công.

### 16.5. Policy thay đổi trên một nửa pods

Nếu v7 và v8 cùng chạy, namespace cache phải tách theo **policy version**; hoặc các entries được tái validation theo policy hiện hành. Không triển khai v8 rồi dùng cached `ROLE_ADMIN` được map ở v7.

### 16.6. Cache payload schema evolution

`schema_version` phải rõ ràng; khi đổi field/units (ví dụ `exp` Unix seconds vs milliseconds), một pod cũ không được diễn giải payload mới sai. Đổi namespace hoặc đảm bảo backward-compatible parser có strict validation và tests.

## 17. Cache poisoning và quyền ghi vào Redis

Một shared Redis chứa “verified active evidence” trở thành một **security-critical datastore**. Nếu một service có `SET` vào keyspace của dịch vụ khác, service đó có thể giả mạo `active:true`.

**Threat model cần hỏi:**
- Những service/pods nào có quyền Redis write? Có dùng chung account cho cả cluster không?
- Client có thể tự đưa một key prefix/tenant namespace không?
- Nội bộ bị compromise một pod Orders có thể ghi vào Billing keys không?
- Redis server/backup/operator có thể sửa cached metadata mà không được phát hiện không?
- Dữ liệu PII có được mã hóa/giới hạn retention không?
- Một cached entry có thể được replay sau invalidation hoặc rollback không?

### 17.1. Phân quyền tối thiểu

- Redis ACL với per-RS identities và restricted key patterns.
- Network/mesh policies ngăn service ngoài trust domain truy cập cache.
- TLS for Redis traffic, secrets từ secret manager, rotation/revocation.
- Không dùng một shared `default` Redis account cho Orders/Billing/Reports.
- Phân biệt read/write/admin; không cho RS tùy ý `FLUSHALL` nếu không cần.
- Bảo vệ Redis logs, snapshots, backups và APM.
- Per-resource quotas/rate limits để một RS không eviction toàn bộ cache của RS khác.

### 17.2. Value integrity protection

Nếu Redis được xem như môi trường **có thể bị một writer không đáng tin sửa**, chỉ nhìn `active:true` trong Redis là không đủ. Cần:
- mã hóa/authenticated encryption hoặc MAC/signature trên canonical cache envelope;
- key chỉ thuộc trust domain có quyền phát hành verified evidence;
- replay protection bằng deadline/generation/version nếu cần revoke SLA;
- hoặc **không dùng Redis để quyết định authentication thành công** và introspect lại AS.

**Lưu ý:** MAC không giúp khi chính RS bị compromise và sở hữu MAC key; trust vẫn phải dựa trên endpoint/host hardening, identity separation, AS authority và controls khác.

### 17.3. HMAC token key không phải integrity MAC cho value

Hai mục đích khác nhau:
- HMAC token → bảo vệ/cache key lookup.
- MAC/authenticated encryption payload → phát hiện entry bị sửa.

Dùng purpose-separated keys, không nghĩ key dạng HMAC tự làm Redis values đáng tin.

## 18. Privacy và data minimization qua nhiều dịch vụ

Một AS có thể trả metadata nhạy cảm: `sub`, `username`, `client_id`, `scope`, `jti`, organization IDs, token binding. Cache chung làm tăng số nơi dữ liệu có thể truy cập.

### 18.1. Tránh cross-RS PII leakage

Orders cần `sub` để kiểm ownership; Billing có thể chỉ cần workload/transaction identity. AS không nhất thiết cho Billing đọc `sub` hoặc scope ngoài audience. Nếu Redis value của Orders được Billing đọc, đó là **metadata disclosure**, ngay cả khi Billing không cấp quyền sai.

### 18.2. Không sử dụng toàn bộ AS JSON làm cache value

Chỉ giữ fields cần cho RS, có schema allowlist. Không lưu email, phone, username, refresh-token family, raw token, user consent record hay client secret vì “sau này có thể cần”.

### 18.3. Ngay cả HMAC token fingerprint cũng có thể liên kết được

Một digest ổn định có thể cho phép correlation giữa requests; không đưa vào Prometheus labels, logs hoặc external tracing. HMAC key nên có domain separation theo RS/issuer và key retention phù hợp.

### 18.4. Redis encryption không thay AS caller authorization

Dữ liệu được mã hóa ở Redis nhưng một caller có quyền đọc và decrypt sai metadata vẫn là rò rỉ. Phải **tách authorization per caller**, không chỉ encryption at rest.

## 19. Sender-constrained tokens: cache state, không cache chứng minh request

**mTLS-bound token (RFC 8705):**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:approve",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CERT"}
}
```

**DPoP-bound token (RFC 9449):**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

Trên **mỗi request** phải kiểm:
- mTLS: TLS client certificate thực sự đã verify ở ingress phù hợp và thumbprint khớp `cnf.x5t#S256`.
- DPoP: proof signature/JWK, `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay prevention, `ath` và nonce khi cần.

### 19.1. `introspect(String token)` không có HTTP request proof

Spring Security `OpaqueTokenIntrospector` chỉ nhận token string. Cache trong introspector **không thể tự biết** cert/DPoP proof của request hiện tại. Nếu dùng bound tokens, phải có request-level verifier và phối hợp metadata binding an toàn. Không gắn cached `proof_verified=true` rồi tái sử dụng sang request khác.

### 19.2. Redis không được cache "DPoP proof passed" qua requests

Một proof có `htm`/`htu`/`ath` và `jti` gắn request; proof dùng ở request trước không chứng minh request sau hợp lệ. Replay store/nonce policy cũng phải hoạt động khi introspection cache hit.

### 19.3. Trust qua gateway

Nếu TLS terminate tại gateway, chỉ tin certificate assertion qua **kênh gateway→RS đã xác thực, có sanitize headers**. Không đọc một `X-Client-Cert` do public client tự khai rồi gán “bound token accepted”.

## 20. Ví dụ triển khai: Spring Security + Redis cache per-RS

Phần này minh họa **cache chung giữa các pods Orders API**, không phải “Orders và Billing đọc chung một active principal”. Những giả định phải được xác nhận trước khi dùng:

- AS-backed `OpaqueTokenIntrospector` thực sự dùng RFC 7662 và **chỉ trả principal khi active=true**.
- Orders có issuer `https://auth.example.test` và audience `orders-api` cố định theo trusted config.
- Mọi Orders pods dùng introspection caller `orders-rs` với cùng AS authorization contract.
- Scope được AS cấp dưới dạng chuỗi RFC 7662 hoặc collection được adapter normalize theo hợp đồng.
- Token phải còn `exp`, issuer/audience hợp lệ, và profile **Bearer-only**; token có `cnf` bị từ chối ở ví dụ này.
- Redis được bảo vệ bằng TLS/ACL; mỗi RS có namespace/credentials riêng. Value còn được MAC để phát hiện sửa đổi trong phạm vi mô hình ví dụ.
- Positive cache TTL là minimum của giới hạn AS contract, RS policy, risk policy và expiry margin.
- **Không** dùng Redis cache để trả `Authentication(ALLOW)` cho Orders object; route/service authorization vẫn chạy.

### 20.1. Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
</dependencies>
```

Spring Boot starter Redis thường kéo theo Redis client và Spring Data Redis; Jackson được dùng để serialize typed record. Nếu ứng dụng dùng dependency management riêng, kiểm versions tương thích. Không tự thêm Redis rồi giả định Spring Security bật introspection caching.

### 20.2. Cấu hình AS và Redis

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

  data:
    redis:
      host: redis.orders.internal.example.test
      port: 6379
      ssl:
        enabled: true
      username: orders-token-cache
      password: ${ORDERS_REDIS_PASSWORD}

app:
  security:
    introspection:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      caller-id: orders-rs
      token-profile: bearer-only
      policy-version: orders-v7
      positive-cache-max-ttl: 5s
      clock-safety-margin: 1s
```

**`app.security.introspection.*` là namespace custom**, cần typed `@ConfigurationProperties` hoặc bean wiring thật. Redis property paths cụ thể và TLS trust configuration phải đối chiếu Spring Boot version. Secrets phải đến từ secret manager/secured environment; không commit literal.

### 20.3. Chính sách tin cậy

Redis key dạng:

```text
oauth2:itx:active:orders:v3:
  <HMAC(context)>
  :
  <HMAC(raw_token)>
```

Trong đó context gồm issuer, RS caller, audience, token profile, policy version. Không có raw token ở key. Value có **MAC riêng** và deadline tuyệt đối, không chỉ một timestamp TTL Redis.

## 21. Java: kiểu dữ liệu cached active evidence

Một record chỉ đại diện **verified active** được tạo sau delegate + validation, không chứa trạng thái false/unknown.

```java
import java.util.List;

// Không serialize raw bearer token vào record này.
record CachedActive(
    int schemaVersion,
    String issuer,
    String rsCaller,
    String audience,
    String tokenProfile,
    String policyVersion,
    String subject,
    String clientId,
    List<String> scopes,
    long tokenExpEpochSecond,
    long cacheUntilEpochMilli
) {}
```

### 21.1. Vì sao không lưu `active: true` dưới dạng boolean?

Một type `CachedActive` chỉ nên được tạo từ **đường đã xác minh active=true**. Lỗi HTTP, `active:false` và unknown response **không có đường tạo record**. Điều này giảm nguy cơ một boolean bị set từ default/exception. Tuy vậy type không thay **ACL/MAC/AS authorization**.

### 21.2. Fields tách theo provenance

- `issuer`, `audience`, `tokenExpEpochSecond`, `scopes`, `subject/clientId` đến từ AS metadata đã được delegate và wrapper xác minh.
- `rsCaller`, `tokenProfile`, `policyVersion` đến từ cấu hình tin cậy của RS.
- `cacheUntilEpochMilli` do RS tính trong giới hạn AS/RS/risk/expiry.
- `schemaVersion` kiểm parser/rollout compatibility, không phải token status của AS.

Không đặt email, username, `jti`, full claims JSON, grant family hoặc AS secret vào entry. Nếu cần `cnf` cho bound profile, phải thiết kế một record/pipeline riêng có proof validation đúng.

## 22. Java: Redis-backed `OpaqueTokenIntrospector` có HMAC key và signed value

Đây là ví dụ logic chuyên sâu, dùng **StringRedisTemplate**, **Jackson ObjectMapper** và Java 17. Thiết kế tập trung vào an toàn khi tái sử dụng cache giữa *các Orders replicas*. Mọi đường cache miss, payload sai hoặc Redis outage đều trở về AS-backed delegate nếu AS còn truy cập; nếu AS cũng thất bại, **không trả authenticated principal giả**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SharedRedisOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private static final int SCHEMA = 3;
    private static final Set<String> RESOURCE_SCOPES =
        Set.of("orders:read", "orders:write");
    private static final Base64.Encoder ENCODER =
        Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
        Base64.getUrlDecoder();

    private final OpaqueTokenIntrospector asDelegate;
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    private final Clock clock;

    private final String issuer;
    private final String caller;
    private final String audience;
    private final String profile = "bearer-only";
    private final String policyVersion;
    private final Duration maxTtl;
    private final Duration margin;

    private final byte[] keyHmacSecret;
    private final byte[] valueMacSecret;
    private final String namespace;

    public SharedRedisOrdersIntrospector(
            OpaqueTokenIntrospector asDelegate,
            StringRedisTemplate redis,
            ObjectMapper json,
            Clock clock,
            String issuer,
            String caller,
            String audience,
            String policyVersion,
            Duration maxTtl,
            Duration margin,
            byte[] keyHmacSecret,
            byte[] valueMacSecret) {

        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.redis = Objects.requireNonNull(redis);
        this.json = Objects.requireNonNull(json);
        this.clock = Objects.requireNonNull(clock);
        this.issuer = Objects.requireNonNull(issuer);
        this.caller = Objects.requireNonNull(caller);
        this.audience = Objects.requireNonNull(audience);
        this.policyVersion = Objects.requireNonNull(policyVersion);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.margin = Objects.requireNonNull(margin);
        this.keyHmacSecret =
            Objects.requireNonNull(keyHmacSecret).clone();
        this.valueMacSecret =
            Objects.requireNonNull(valueMacSecret).clone();

        if (issuer.isBlank() || caller.isBlank()
                || audience.isBlank() || policyVersion.isBlank()
                || maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofHours(1)) > 0
                || margin.isNegative()
                || this.keyHmacSecret.length < 32
                || this.valueMacSecret.length < 32) {
            throw new IllegalArgumentException(
                "Invalid cache context, bounds, or keys");
        }

        // Domain-separate context và raw token HMAC.
        String context = String.join("\u0000",
            issuer, caller, audience, profile, policyVersion);
        this.namespace = "oauth2:itx:active:orders:v3:"
            + hmacBase64(this.keyHmacSecret,
                ("context\u0000" + context).getBytes(
                    StandardCharsets.UTF_8));
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()
                || token.length() > 8192) {
            throw new BadOpaqueTokenException(
                "Invalid opaque access token");
        }

        String key = namespace + ":" +
            hmacBase64(keyHmacSecret,
                ("token\u0000" + token).getBytes(
                    StandardCharsets.UTF_8));

        // Cache read là optimization; lỗi Redis không tạo verdict.
        String stored = null;
        try {
            stored = redis.opsForValue().get(key);
        } catch (DataAccessException unavailable) {
            // Metric/log safe reason only, không log token/key.
            // Fallback: AS trực tiếp trong deadline của delegate.
        }

        CachedActive hit = decodeAndValidate(stored);
        if (hit != null) {
            return toPrincipal(hit);
        }

        // AS-backed delegate PHẢI xác minh active=true.
        // Throw khi active=false/AS unavailable/schema invalid.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        CachedActive fresh = validatedSnapshot(verified);

        // Chỉ lưu khi có thời hạn dương, không extend deadline.
        Instant now = clock.instant();
        Duration remaining = Duration.between(
            now, Instant.ofEpochMilli(
                fresh.cacheUntilEpochMilli()));

        if (!remaining.isNegative() && !remaining.isZero()) {
            try {
                String payload = encodeWithMac(fresh);
                redis.opsForValue().set(key, payload, remaining);
            } catch (DataAccessException cacheUnavailable) {
                // AS đã xác minh request hiện tại: vẫn có thể
                // dùng fresh principal, nhưng KHÔNG giả Redis hit.
            }
        }

        // Giữ token absolute expiry guard sau network I/O.
        if (!clock.instant().isBefore(
                Instant.ofEpochSecond(
                    fresh.tokenExpEpochSecond()))) {
            throw new BadOpaqueTokenException("Token expired");
        }

        return toPrincipal(fresh);
    }

    private CachedActive validatedSnapshot(
            OAuth2AuthenticatedPrincipal verified) {

        if (verified == null) {
            throw new BadOpaqueTokenException(
                "No verified AS principal");
        }

        String verifiedIssuer =
            stringOrNull(verified.getAttribute("iss"));

        if (!issuer.equals(verifiedIssuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }
        if (!audienceMatches(
                verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof pipeline");
        }

        Instant exp = parseExpiry(
            verified.getAttribute("exp"));

        Instant now = clock.instant();
        if (exp == null || !now.isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired token exp");
        }

        String subject =
            stringOrNull(verified.getAttribute("sub"));
        String clientId =
            stringOrNull(verified.getAttribute("client_id"));

        if (subject == null && clientId == null) {
            throw new BadOpaqueTokenException(
                "Principal identity missing");
        }

        Set<String> granted =
            parseScopes(verified.getAttribute("scope"));
        List<String> allowed = new ArrayList<>();

        for (String scope : RESOURCE_SCOPES) {
            if (granted.contains(scope)) {
                allowed.add(scope);
            }
        }

        Duration maxFromExpiry = Duration.between(
            now.plus(margin), exp);
        Duration ttl = maxFromExpiry.isNegative()
            ? Duration.ZERO : maxFromExpiry;
        if (ttl.compareTo(maxTtl) > 0) {
            ttl = maxTtl;
        }

        return new CachedActive(
            SCHEMA,
            issuer, caller, audience, profile, policyVersion,
            subject, clientId, List.copyOf(allowed),
            exp.getEpochSecond(), now.plus(ttl).toEpochMilli());
    }

    private CachedActive decodeAndValidate(String raw) {
        if (raw == null || raw.length() > 16384) {
            return null;
        }
        try {
            String[] parts = raw.split("\\.", -1);
            if (parts.length != 2) {
                return null;
            }

            byte[] bytes = DECODER.decode(parts[0]);
            byte[] actualMac = DECODER.decode(parts[1]);
            byte[] expectedMac = hmac(valueMacSecret, bytes);

            if (!MessageDigest.isEqual(
                    expectedMac, actualMac)) {
                return null;
            }

            CachedActive entry =
                json.readValue(bytes, CachedActive.class);

            return isUsable(entry) ? entry : null;
        } catch (IllegalArgumentException
                | JsonProcessingException invalid) {
            // Corrupt/foreign entry -> fresh AS lookup,
            // metric/alert cache-integrity failure.
            return null;
        }
    }

    private boolean isUsable(CachedActive entry) {
        if (entry == null || entry.schemaVersion() != SCHEMA
                || !issuer.equals(entry.issuer())
                || !caller.equals(entry.rsCaller())
                || !audience.equals(entry.audience())
                || !profile.equals(entry.tokenProfile())
                || !policyVersion.equals(entry.policyVersion())
                || entry.scopes() == null) {
            return false;
        }

        Instant now = clock.instant();
        try {
            Instant exp = Instant.ofEpochSecond(
                entry.tokenExpEpochSecond());
            Instant cacheUntil = Instant.ofEpochMilli(
                entry.cacheUntilEpochMilli());

            if (!now.isBefore(exp)
                    || !now.isBefore(cacheUntil)
                    || cacheUntil.isAfter(exp.minus(margin))) {
                return false;
            }

            String name = entry.subject() != null
                ? entry.subject() : entry.clientId();
            if (name == null || name.isBlank()) {
                return false;
            }
            for (String scope : entry.scopes()) {
                if (!RESOURCE_SCOPES.contains(scope)) {
                    return false;
                }
            }
            return true;
        } catch (DateTimeException | ArithmeticException bad) {
            return false;
        }
    }

    private OAuth2AuthenticatedPrincipal toPrincipal(
            CachedActive entry) {

        String name = entry.subject() != null
            ? entry.subject() : entry.clientId();

        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", issuer);
        attrs.put("aud", List.of(audience));
        attrs.put("exp", Instant.ofEpochSecond(
            entry.tokenExpEpochSecond()));
        attrs.put("scope", String.join(" ", entry.scopes()));

        if (entry.subject() != null) {
            attrs.put("sub", entry.subject());
        }
        if (entry.clientId() != null) {
            attrs.put("client_id", entry.clientId());
        }

        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : entry.scopes()) {
            authorities.add(
                new SimpleGrantedAuthority("SCOPE_" + scope));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attrs, authorities);
    }

    private String encodeWithMac(CachedActive entry) {
        try {
            byte[] jsonBytes = json.writeValueAsBytes(entry);
            return ENCODER.encodeToString(jsonBytes)
                + "."
                + ENCODER.encodeToString(
                    hmac(valueMacSecret, jsonBytes));
        } catch (JsonProcessingException error) {
            throw new IllegalStateException(
                "Cache serialization failed", error);
        }
    }

    private static String stringOrNull(Object raw) {
        return raw instanceof String text && !text.isBlank()
            ? text : null;
    }

    private static boolean audienceMatches(
            Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                v -> v instanceof String s && expected.equals(s));
        }
        return false;
    }

    private static Instant parseExpiry(Object raw) {
        try {
            if (raw instanceof Instant exp) {
                return exp;
            }
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException error) {
            throw new BadOpaqueTokenException(
                "Invalid token expiry");
        }
        return null;
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> result = new LinkedHashSet<>();

        if (raw instanceof String text) {
            if (text.isBlank()) {
                return Set.of();
            }
            for (String part : text.trim().split(" +")) {
                checkScope(part);
                result.add(part);
            }
            return result;
        }

        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Malformed scopes");
                }
                checkScope(scope);
                result.add(scope);
            }
            return result;
        }

        throw new BadOpaqueTokenException(
            "Unsupported scope metadata");
    }

    private static void checkScope(String scope) {
        // Orders-specific naming convention, hẹp hơn
        // syntax scope-token tổng quát của RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid scope name");
        }
    }

    private static String hmacBase64(
            byte[] secret, byte[] value) {
        return ENCODER.encodeToString(hmac(secret, value));
    }

    private static byte[] hmac(
            byte[] secret, byte[] value) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                secret, "HmacSHA256"));
            return mac.doFinal(value);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(
                "HMAC engine unavailable", error);
        }
    }
}
```

### 22.1. Luồng cache hit

1. RS xây context từ trusted config.
2. HMAC raw token thành key; không đưa token vào Redis.
3. Redis trả signed value.
4. RS kiểm MAC, schema, issuer/caller/audience/profile/policy, `exp` và `cacheUntil`.
5. RS tạo principal tối thiểu và authorities từ scopes **đã allowlist**.
6. Route/method/object authorization **vẫn chạy**.

**Không coi MAC là chứng minh AS chưa revoke token kể từ khi cache entry được tạo.** MAC chỉ giúp phát hiện sửa value trong mô hình key/trust đã chọn.

### 22.2. Luồng cache miss

1. RS gọi AS-backed delegate thật.
2. Delegate phải từ chối `active:false` và lỗi xác minh.
3. Wrapper kiểm issuer, audience, expiry, scope/profile.
4. Chỉ tạo `CachedActive` với TTL dương hợp lệ và minimal fields.
5. Redis `SET` với remaining TTL; không ghi cache nếu token gần hết hạn.
6. Nếu Redis unavailable nhưng AS vừa xác minh token hợp lệ, request **có thể tiếp tục theo policy**, nhưng cache không được “tự coi thành công” và phải giám sát.

### 22.3. Những điểm phải sửa cho production thật

Ví dụ cung cấp luồng đúng ở mức **security model**, nhưng không tự giải quyết mọi production hardening:

- **Cross-pod single-flight:** khi nhiều pods miss cùng key, vẫn có nhiều AS calls. Cần rate/limits hoặc coordination rõ.
- **Invalidation race:** response active trả trước revoke có thể được ghi sau event. Cần versioned tombstone/fencing nếu SLA yêu cầu.
- **L1 cache:** ví dụ chỉ có Redis L2, không thêm L1; nếu thêm, giữ deadline tuyệt đối.
- **Issuer/caller contract:** nhiều RS khác audience/caller phải có **bean và cache namespace riêng**, không dùng chung policy Orders.
- **HTTP timeout/TLS:** delegate cần client configuration thực tế, TLS trust, 429/503 retry budgets và credential rotation.
- **Redis size/keys:** code giới hạn input token dài và signed value size khi đọc, nhưng cần key count/quota/maxmemory/eviction config, JSON validation và monitoring.
- **Time overflow/clock health:** production nên validate `exp` trong realistic bounds trước khi `Instant.plus`/`toEpochMilli`; reject malformed epoch. Những exception chưa liệt kê hết có thể xảy ra ở cấu hình cực đoan.
- **Serialization MAC:** bảo vệ dữ liệu trước Redis modification nhưng không thay Redis ACL hoặc giải quyết replay trước deadline.
- **Cache error semantics:** if serialization/MAC fails, fail closed hoặc dùng AS result theo lỗi ứng dụng có kiểm soát; không coi lỗi đó là “token expired”.
- **Sensitive data at rest:** MAC không mã hóa subject/client ID; nếu cần bảo mật nội dung Redis/backups, dùng encryption/authenticated encryption và key management riêng.

### 22.4. Vấn đề cache fill xảy ra đồng thời với revoke

Ngay cả code trên vẫn có thể:
- AS trả active trước revoke.
- AS revoke và Redis invalidation chạy.
- Thread cũ ghi active value lại sau invalidation.

Ví dụ **không được tuyên bố đáp ứng instant revoke SLA**. Muốn chặt hơn phải thiết kế tại AS/broker về strong-consistent introspection, monotonic state version + tombstones, hoặc dùng TTL gần zero cho endpoint rủi ro.

## 23. Spring Security bean wiring và filter chain

Để custom `OpaqueTokenIntrospector` có hiệu lực, cần đăng ký đúng bean và gắn vào `SecurityFilterChain` của Orders.

### 23.1. AS-backed delegate

Các phiên bản Spring Security 6.x có thể cung cấp `NimbusOpaqueTokenIntrospector` constructor nhận URI/client-id/client-secret, nhưng một số phiên bản đổi/deprecate implementation này. Đối chiếu Javadoc của **version dự án đang dùng**.

```java
import java.time.Clock;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String callerId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String callerSecret,
            @Value("${ORDERS_CACHE_KEY_HMAC_BASE64}")
            String keyB64,
            @Value("${ORDERS_CACHE_VALUE_MAC_BASE64}")
            String valueB64) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, callerId, callerSecret);

        byte[] keySecret =
            java.util.Base64.getDecoder().decode(keyB64);
        byte[] valueSecret =
            java.util.Base64.getDecoder().decode(valueB64);

        return new SharedRedisOrdersIntrospector(
            delegate, redis, mapper, Clock.systemUTC(),
            "https://auth.example.test",
            callerId,
            "orders-api",
            "orders-v7",
            Duration.ofSeconds(5),
            Duration.ofSeconds(1),
            keySecret,
            valueSecret);
    }
}
```

**Secrets:** cấp qua secret manager, đủ entropy, phân purpose, key rotation được kiểm. `callerSecret` dành cho RS→AS authentication; không tái sử dụng làm cache HMAC/MAC key.

### 23.2. Filter chain phải dùng đúng bean

```java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector ordersIntrospector)
        throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersIntrospector)))
        .build();
}
```

Đây là method trong Spring configuration class với imports `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`. Nếu nhiều `OpaqueTokenIntrospector` beans, dùng `@Qualifier`; nếu có nhiều `SecurityFilterChain`, kiểm ordering/matchers và default-deny. Không để `permitAll` chain rộng bắt trước protected routes.

### 23.3. Auto-configuration có thể rút lui

Khi ứng dụng khai báo custom bean `OpaqueTokenIntrospector`, Spring Boot có thể không dựng default bean cùng type. Đừng inject chính `OpaqueTokenIntrospector` vào constructor bean custom mà không phân biệt delegate; dễ circular dependency. Tạo delegate rõ như ví dụ và **integration test AS HTTP call thật**.

### 23.4. Không chia một bean Orders cho Billing

Billing có caller/audience/policy/binding khác; phải có `BillingIntrospector` riêng. **Không** chỉ thay `expectedAudience` của Orders wrapper từ HTTP header trong mỗi request, vừa không thread-safe vừa tạo SSRF/token routing risk.

## 24. AS caller authorization và centralized broker

Có một lựa chọn nâng cao: **central introspection service** làm broker với quyền truy cập AS và own cache. Hãy coi nó như một **Authorization Server-adjacent trusted component**, không phải Redis proxy thuần.

### 24.1. Broker nhận caller trước khi nhận token

```text
Caller Orders (mTLS authenticated)
    -> Broker sees verified caller=orders-rs
    -> Broker checks allowed aud=orders-api, token type
    -> Broker calls AS using permitted credential
    -> Broker limits metadata projection to Orders policy
    -> Broker caches by caller+audience+policy+HMAC(T)
    -> Broker returns scoped verified evidence

Caller Billing:
    -> Different caller identity + audience + projection.
    -> Never read Orders cached principal directly.
```

### 24.2. Broker cache có thể chia sẻ raw verification không?

Chỉ khi có **chứng minh chính thức** rằng AS grant, active verdict, issuer, audience và metadata projection là **identical and authorized** cho các caller trong group đó, và broker vẫn áp caller-specific authorization trước khi trả dữ liệu. Điều này hiếm khi đáng để suy ngầm; mặc định là **cache per security context**.

### 24.3. Broker availability và blast radius

Broker trở thành điểm tập trung:
- outage có thể ảnh hưởng toàn bộ RS;
- key compromise cho phép sửa cached authentication state nhiều dịch vụ;
- caller ACL lỗi có thể rò identity metadata;
- token spraying/timeout/retry storm một dịch vụ có thể làm hỏng dịch vụ khác.

Phải có mTLS identity, AS authorization, per-caller quotas, circuit breaker, HA, audit, no-token-logs, incident rotation và fail-closed behavior.

## 25. Failure taxonomy cho shared cache và Authorization Server

Một Redis cache chung là **tối ưu**, không phải nguồn phát token. Khi nó lỗi, hệ thống vẫn phải dựa vào AS; khi AS cũng lỗi, không được tự cấp quyền.

| Trạng thái | Có token verdict mới không? | Quyết định an toàn |
| --- | --- | --- |
| Redis hit, MAC/namespace/deadline hợp lệ | Có fresh evidence trong TTL | Tiếp tục kiểm authz và proof |
| Redis miss | Chưa | Gọi AS introspection |
| Redis timeout, AS reachable | Chưa | Gọi AS trực tiếp trong deadline |
| Redis timeout, AS timeout | Không | Fail closed |
| Redis value MAC sai | Không từ cache | Reject entry, gọi AS và alert |
| Redis record policy v7 tại RS v8 | Không trong policy hiện tại | Ignore/revalidate |
| AS `active:false` | Verified inactive | Không tạo principal |
| AS `active:true` đúng issuer/audience/exp | Candidate active | Validate rồi cache nếu TTL cho phép |
| AS HTTP 401 vì caller secret sai | Không | Alert misconfiguration, không coi inactive |
| AS HTTP 429/503 | Verification unavailable | Fail closed; không tạo negative verdict giả |
| Domain tenant deny | Token có thể active | 403/404 theo object authorization |

### 25.1. 401 vs 403 vs outage

- Token missing/expired/revoked: thường HTTP **401** theo RFC 6750.
- Token active và đúng audience nhưng thiếu scope: thường HTTP **403**/`insufficient_scope`.
- Ownership/tenant không phù hợp: 403 hoặc 404 theo API data-disclosure policy.
- AS unavailable: RS **không thể xác minh** token mới; response tạm thời như 503 có thể phù hợp khi đã thiết kế exception handling.

**Không khẳng định Spring Security tự động ánh xạ mọi exception từ HTTP introspector sang 503.** Phải test exception translation thực tế; bất kể status code, business handler không chạy khi thiếu bằng chứng xác thực.

### 25.2. Lỗi cache integrity khác cache miss bình thường

MAC mismatch, malformed JSON, mixed schema và wrong context đều phải được metric/alert. Có thể bỏ entry hỏng và **introspect lại AS**; không silently trust cached payload. Đừng log raw cache payload vì có thể chứa subject/client metadata.

## 26. Single-flight và token-spraying ở nhiều pods

Khi một Redis entry hết hạn, nhiều pods có thể cùng miss rồi gọi AS:

```text
100 requests with token T
10 Orders pods
Redis L2 cold

Without coordination: up to 100 AS calls during a burst.
Local single-flight: potentially up to 10 AS calls (one per pod).
Cross-pod coordination: could reduce further, at added complexity.
```

### 26.1. Local single-flight

Có thể dùng `Caffeine Cache.get(key, loader)` hoặc in-flight future map với expiry/bounds tại mỗi pod để gộp request cùng key. Nó **không** bảo đảm chỉ một AS call trên toàn Redis cluster.

### 26.2. Distributed lock/lease không phải security verdict

Redis `SET lock NX PX` có thể dùng để gộp refresh, nhưng phải xử lý:
- owner crash, lock TTL hết, follower deadline;
- stale owner tiếp tục `SET` sau khi lease bị thay;
- token revoke/invalidation giữa lúc owner đang introspect;
- duplicate AS calls khi lock service gặp sự cố;
- fencing/generation, bounded wait và retry.

**Không có lock không có nghĩa token active.** Nếu không chờ được entry mới, mỗi RS có thể tự introspect trong budget; nếu không xác minh được, fail closed.

### 26.3. Token spraying vẫn phá hit ratio

Attacker dùng 10.000 opaque strings ngẫu nhiên khác nhau → 10.000 keys → single-flight cùng key không hiệu quả. Cần limit kích thước `Authorization`, pre-auth admission/rate limits, AS per-caller quotas, max in-flight, bounded retries, Redis size/memory limits và overload protection.

### 26.4. Fair-share

Orders traffic không được làm Billing/Reports hết AS introspection capacity. AS/broker có thể áp caller quotas/fairness; từng RS có deadline riêng. Không thử “tăng cache TTL vô hạn để chống overload”, vì nó kéo dài rủi ro revoked token.

## 27. Redis security, môi trường và vận hành

### 27.1. ACL theo Resource Server

```text
orders-rs:
  permitted key patterns: oauth2:itx:active:orders:*
  read/write only within permitted namespace

billing-rs:
  permitted key patterns: oauth2:itx:active:billing:*
  no Orders keys

reports-rs:
  permitted key patterns: oauth2:itx:active:reports:*
  no Billing/Orders keys
```

**Ví dụ policy**, không phải một Redis ACL syntax đã cấu hình. Nếu key namespace mã hóa HMAC như code phần 22, phải thiết kế actual prefix/ACL tương thích và test. Không dùng shared Redis account `default` cho mọi RS.

### 27.2. Tối thiểu các controls

- TLS cho Redis clients/replication, ACL và network policy/mesh.
- Secrets quản lý qua vault, rotation và per-environment keys.
- Cache values được kiểm MAC; nếu cần confidentiality, thêm encryption và bảo vệ backup.
- TTL/maxmemory/eviction/size quotas hợp lý theo RS.
- Restrict `FLUSHALL`/`CONFIG`/`EVAL`/admin commands theo nhu cầu thực tế.
- Không cho một RS viết vào namespace của RS khác.
- Audit các thay đổi policy/credentials và nghi vấn cross-service access.
- Data retention, Redis persistence/backup và snapshot handling phù hợp PII policy.

### 27.3. Cache evict sớm không được fail-open

Khi Redis maxmemory đẩy một entry ra sớm, request tiếp theo phải **introspect AS**, không “xem như active do cache thường có token này”.

### 27.4. MAC không mã hóa value

`sub` và `client_id` vẫn hiện rõ trong signed payload Base64URL (chỉ được encode). Nếu chúng là PII nhạy cảm, cần **authenticated encryption**/encrypted storage, access control và retention riêng. Đừng nhầm Base64 với encryption.

### 27.5. Cách ly production và staging

Không dùng chung Redis namespace hoặc HMAC/MAC keys giữa prod/staging/dev. AS test có thể phát token giả; một cache key trùng trust context sai có thể làm test verdict rò sang production.

## 28. Multi-region và cross-region failover

Giả sử Orders chạy ở Singapore và Frankfurt; mỗi region có local L1, một Redis L2 hoặc replicated cache, AS có read replicas.

### 28.1. Absolute timestamp đi theo entry

Dù entry được tạo ở Singapore lúc 10:00:00 và chuyển đến Frankfurt lúc 10:00:04, `cacheUntil=10:00:05` **không thay** thành 10:00:09. Mỗi region phải kiểm đồng hồ, exp và time margin.

### 28.2. Revoke enforcement xuyên regions

```text
t0: revoke committed at AS primary
t1: AS replica Singapore sees revoked
t2: AS replica Frankfurt sees revoked
t3: Redis/L1 Singapore no longer serves active
t4: Redis/L1 Frankfurt no longer serves active

Measured global revoke enforcement lag:
  max(t3, t4) - t0, with tests in every region.
```

**Không dùng trung bình vùng để tuyên bố mọi RS đã thu hồi**. Với tài nguyên nhạy cảm, cần theo dõi max/outliers và partial failures.

### 28.3. Redis failover/restore

Một bản Redis backup cũ có thể mang `active:true` về sau purge. Khi phục hồi cache:
- giữ absolute deadline và reject stale;
- kiểm schema/policy/MAC/issuer/caller;
- ưu tiên flush cached positive states nếu không bảo đảm freshness;
- không dùng cache backup làm source of truth thay AS.

### 28.4. Read replica stale tại AS

Redis cache hết hạn nhưng AS replica vẫn trả active cũ → RS có thể cache lại. Đây là **AS consistency issue**, không giải quyết chỉ bằng L2 invalidation. Cần authoritative revocation read, version/fencing, hoặc policy TTL/availability tradeoff được đo.

## 29. Observability: performance cùng revocation correctness

Một dashboard có cache hit ratio cao vẫn có thể che **stale active**. Phải xem đồng thời cả tốc độ lẫn độ đúng.

| Metric gợi ý | Labels an toàn | Mục đích |
| --- | --- | --- |
| `oauth_introspection_cache_access_total` | service, tier, outcome | L1/L2 hits, misses, invalids |
| `oauth_introspection_cache_duration_seconds` | service, tier | Latency Redis/L1 |
| `oauth_introspection_http_requests_total` | AS alias, caller alias, outcome | AS QPS, errors |
| `oauth_introspection_http_duration_seconds` | service, AS alias | p50/p95/p99 |
| `oauth_introspection_cache_mac_reject_total` | service, policy version | Corrupt/tampered evidence |
| `oauth_introspection_cache_context_reject_total` | service, reason enum | Wrong issuer/caller/audience |
| `oauth_introspection_stale_entry_total` | service, tier | Expired/deadline reads |
| `oauth_revocation_enforcement_lag_seconds` | service, region | Commit revoke → all RS deny |
| `oauth_invalidation_delivery_lag_seconds` | region, consumer | Event propagation |
| `oauth_introspection_inflight` | service/AS alias | Load/retry storms |
| `oauth_scope_deny_total` | route group | Authz continues on cache hit |
| `oauth_cache_schema_reject_total` | schema version, service | Version compatibility |

### 29.1. Safe event log

```json
{
  "event": "oauth.shared_introspection_cache",
  "resource_server": "orders",
  "cache_tier": "redis-l2",
  "outcome": "stale_entry_rejected",
  "reason": "cache_until_expired",
  "issuer_alias": "as-primary",
  "policy_version": "orders-v7",
  "request_id": "req-482"
}
```

Không dùng raw token, HMAC fingerprint, `sub`, `jti`, DPoP `jti`, email, tenant ID hoặc full Redis key làm metric labels; chúng gây correlation/privacy risk và tăng cardinality.

### 29.2. AS audit chỉ thấy misses

Một token được dùng 100 lần nhưng cache hit 99 lần, AS chỉ nhận một introspection. Security audit của RS cần ghi loại evidence (`fresh_as` hay `shared_cache_hit`), policy và outcome bằng safe fields.

### 29.3. Metrics nên có owner và SLO

- RS platform owner: latency/cache availability.
- AS owner: caller authentication, introspection QPS, replica consistency.
- Security owner: revocation lag, unauthorized cross-context reads, key rotation.
- Domain owner: scope/tenant/object policy.

Một số đo performance tốt không thay một điều kiện bảo mật chưa đạt.

## 30. Kiểm thử đơn vị: TTL và context isolation

### 30.1. Hàm TTL đơn giản

```java
import java.time.Duration;
import java.time.Instant;

static Duration maxPositiveTtl(
        Instant now,
        Instant exp,
        Duration rsMax,
        Duration asMax,
        Duration riskMax,
        Duration margin) {

    if (now == null || exp == null
            || rsMax == null || asMax == null
            || riskMax == null || margin == null
            || rsMax.isNegative() || asMax.isNegative()
            || riskMax.isNegative() || margin.isNegative()) {
        throw new IllegalArgumentException("Invalid TTL policy");
    }

    Duration remaining =
        Duration.between(now.plus(margin), exp);
    if (remaining.isNegative() || remaining.isZero()) {
        return Duration.ZERO;
    }

    Duration ttl = rsMax.compareTo(asMax) <= 0
        ? rsMax : asMax;
    ttl = ttl.compareTo(riskMax) <= 0 ? ttl : riskMax;
    return ttl.compareTo(remaining) <= 0
        ? ttl : remaining;
}
```

Nếu AS không công bố TTL cụ thể, **đừng invent**; trong ứng dụng thực có thể refactor thành Optional AS limit rồi tính từ các giới hạn còn lại.

### 30.2. JUnit boundary tests

```java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SharedIntrospectionTtlTest {
    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void riskTtlCapsExpiryAndRs() {
        assertEquals(Duration.ofSeconds(3),
            maxPositiveTtl(
                NOW, NOW.plusSeconds(8),
                Duration.ofSeconds(5),
                Duration.ofSeconds(10),
                Duration.ofSeconds(3),
                Duration.ofSeconds(1)));
    }

    @Test
    void nearExpiryCapsTtl() {
        assertEquals(Duration.ofSeconds(1),
            maxPositiveTtl(
                NOW, NOW.plusSeconds(2),
                Duration.ofSeconds(30),
                Duration.ofSeconds(30),
                Duration.ofSeconds(30),
                Duration.ofSeconds(1)));
    }

    @Test
    void expiryBoundaryNeverCaches() {
        assertEquals(Duration.ZERO,
            maxPositiveTtl(
                NOW, NOW,
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ofSeconds(1)));
    }

    @Test
    void zeroRiskTtlDisablesPositiveCache() {
        assertEquals(Duration.ZERO,
            maxPositiveTtl(
                NOW, NOW.plusSeconds(300),
                Duration.ofSeconds(5),
                Duration.ofSeconds(5),
                Duration.ZERO,
                Duration.ofSeconds(1)));
    }
}
```

Đây là **test code minh họa**, cần đặt utility/imports trong project và thực chạy CI; không khẳng định đã biên dịch ở STEP 4.

### 30.3. Test context-scoped HMAC key

```text
Given same opaque token T:
  Orders issuer A, caller orders-rs, audience orders-api, policy v7 -> K1
  Billing issuer A, caller billing-rs, audience billing-api, v12 -> K2
  Orders issuer B, caller orders-rs, audience orders-api, v7 -> K3
  Orders issuer A, caller orders-rs, audience orders-api, v8 -> K4

Expect:
  K1, K2, K3, K4 are distinct with overwhelming probability.
  All Orders pods with same trusted config derive K1.
  None of K1..K4 contains the raw bearer token.
```

### 30.4. Test signed value

- Đúng MAC, context, deadline và schema → hit.
- Đổi `scope` hoặc `audience` trong JSON mà không ký lại → MAC mismatch, miss rồi AS.
- Replay cached value quá `cacheUntil` → reject dù MAC đúng.
- Signed entry của Orders đặt vào Billing namespace → context mismatch.
- MAC key rotate → entries cũ không được chấp nhận vô điều kiện.
- Người dùng gửi `X-Issuer` → key namespace không đổi theo header.

## 31. Integration tests: hai Orders pods dùng một Redis

Unit tests không đủ chứng minh Redis, AS HTTP client và Spring Security filter chain hoạt động đúng. Dùng Testcontainers Redis, WireMock/MockWebServer hoặc một AS test cô lập.

### 31.1. Test setup

```text
AS test:
    token T active=true
    iss=https://auth.example.test
    aud=[orders-api], scope=orders:read
    exp=2030-01-01T00:10:00Z

Orders instance A:
    issuer AS-A, caller orders-rs, aud orders-api, policy v7

Orders instance B:
    same verified contract as A

Billing instance C:
    caller billing-rs, aud billing-api, policy v12

Redis test container:
    shared infrastructure, per-RS namespaces and access controls

Clock:
    fixed/controllable UTC with predictable deadlines
```

### 31.2. Cùng Resource Server, cache hit đúng

1. Pod A nhận token T, gọi AS; AS thấy một introspection.
2. A ghi signed `CachedActive` vào Redis với `cacheUntil` tuyệt đối.
3. Pod B nhận **cùng T** trong TTL; đọc Redis, kiểm MAC/context/deadline và tạo principal. AS không cần thêm call cho B.
4. B vẫn chạy `hasAuthority("SCOPE_orders:read")` và order/tenant ownership policy.
5. Tiến clock qua deadline; B không được serve cached active, phải introspect lại.
6. AS trả `active:false` sau revoke; B reject, không cache positive.

### 31.3. Hai Resource Servers khác nhau không share verdict

Billing nhận T vốn có `aud=orders-api`:
- Billing derive context key khác Orders, dù token string giống.
- Billing không được đọc `CachedActive` của Orders qua Redis ACL.
- Billing gọi AS bằng caller `billing-rs` nếu trust routing cho phép.
- Nếu AS trả active true nhưng `aud` không chứa billing-api, Billing reject.
- Billing không copy `SCOPE_orders:read` hay `sub` metadata bị AS hạn chế cho Orders.

### 31.4. Test AS caller authorization

AS HTTP stub phải phân biệt identities:
- `orders-rs` có quyền introspection Orders tokens.
- `billing-rs` có quyền introspection Billing tokens.
- Sai caller credential → HTTP 401, không phải verdict token inactive.
- Caller không được quyền xem token khác → HTTP 403/filtered response theo AS policy, không leak metadata.
- Raw token và caller secret không xuất hiện trong request URL/logs/proxy traces.

### 31.5. Test cache tampering và rollback

- Sửa `audience`/`scope` của cached JSON không ký lại → MAC reject.
- Replay signed value quá `cacheUntil` → expired, AS lookup.
- Đặt Orders signed value vào Billing context → context reject.
- Redis restore backup cũ → expired/schema/policy invalid entries bị loại; revoke còn trong TTL phải xử lý theo incident policy.
- Policy v7→v8 → key và validation context khác nhau.
- L1 nhận value từ L2 sát deadline → không reset TTL.
- Cache miss AS down → fail closed.
- Redis down AS reachable → AS fresh introspection theo deadline.

### 31.6. MockMvc qua Bearer filter

```java
// PSEUDOCODE: cần MockMvc bật Spring Security filters,
// AS stub, Redis test container và Orders domain fixtures.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());
```

**Không coi một HTTP 403 đơn lẻ là chứng cứ scope check.** POST có thể 403 do CSRF (nếu bật), ownership hoặc một security chain khác. Muốn test thiếu write scope phải giữ token active, audience/expiry đúng, CSRF policy phù hợp và business fixtures không cản trước. `@WithMockUser` có thể bypass bearer introspection, nên cần test thật với Authorization header.

## 32. Ma trận 80 tình huống kiểm thử cache giữa Resource Servers

Mỗi hàng là một **test requirement**, chưa phải test đã chạy. Từng ID cần được map tới unit/integration/chaos và lưu test evidence trong CI.

| # | Tình huống | Kỳ vọng |
| ---: | --- | --- |
| 1 | Orders pods A/B cùng issuer/caller/audience/policy | Có thể chia sẻ active evidence |
| 2 | Pod A cache T, pod B đọc trong TTL | B hit cache mà không cần AS |
| 3 | Pod B khác policy version | Cache key/context khác |
| 4 | Pod B khác AS caller identity | Cache key/context khác |
| 5 | Orders và Billing cùng AS, khác audience | Không chia principal |
| 6 | Orders và Reports khác scope policy | Không copy authorities |
| 7 | Cùng opaque token string ở issuer A/B | Không cross-issuer hit |
| 8 | Token active chỉ `aud=billing-api` gửi Orders | Orders reject |
| 9 | Token multi-audience chứa Orders | Chỉ accept nếu AS–RS contract cho phép |
| 10 | Token scope `orders:read` | Chỉ `SCOPE_orders:read` |
| 11 | Token scope `orders:reader` | Không match `orders:read` |
| 12 | Token scope `payroll:admin` ở Orders | Không thêm Payroll permission |
| 13 | Delegate trả `ROLE_ADMIN` ngoài allowlist | Không copy |
| 14 | Token đúng scope nhưng tenant khác | Object/tenant policy deny |
| 15 | Token đúng scope nhưng owner khác | Domain authorization deny |
| 16 | AS HTTP 200, `active:true` đúng schema | Candidate positive cache |
| 17 | AS HTTP 200, `active:false` | Không positive-cache |
| 18 | AS HTTP 200 thiếu `active` | Reject |
| 19 | AS `active:"true"` là String | Reject schema |
| 20 | AS malformed JSON | Không tạo active entry |
| 21 | AS HTTP 401 do caller secret sai | Alert, không suy token inactive |
| 22 | AS HTTP 403 do caller không được quyền | Không leak token metadata |
| 23 | AS HTTP 429 | Verification unavailable |
| 24 | AS HTTP 503/timeout | Fail closed |
| 25 | AS TLS hostname sai | Reject connection |
| 26 | AS redirect sang host lạ | Không exfiltrate token/secret |
| 27 | Token issuer khác trusted issuer | Reject |
| 28 | `iss` thiếu khi contract yêu cầu | Reject |
| 29 | `aud` thiếu khi contract yêu cầu | Reject |
| 30 | `exp` thiếu trong Orders contract | Reject/no-cache theo policy |
| 31 | `exp` Unix seconds đúng | Tính TTL đúng |
| 32 | `exp` bị hiểu thành milliseconds | Test fail để phát hiện |
| 33 | `exp` bằng now | Reject |
| 34 | `exp` trước now | Reject |
| 35 | Exp còn 8s, margin 1s, risk 3s | TTL tối đa 3s |
| 36 | Exp còn 2s, margin 1s | TTL tối đa 1s |
| 37 | Redis còn entry nhưng `cacheUntil` qua | Không dùng stale |
| 38 | Token `exp` qua nhưng Redis TTL còn | Không dùng |
| 39 | L2 entry còn 1s và L1 insert | L1 TTL không reset 5s |
| 40 | Đọc cache liên tục | Không sliding expire |
| 41 | Redis key chứa raw bearer | Privacy test fail |
| 42 | HMAC secret đúng, context cùng | Key ổn định trong RS |
| 43 | HMAC key sai độ dài | Startup/key derivation reject |
| 44 | HMAC fingerprint thành metric label | Privacy/cardinality test fail |
| 45 | Value chứa full AS PII không cần | Projection test fail |
| 46 | JSON `scope` bị sửa, không ký lại | MAC reject |
| 47 | JSON `audience` bị sửa, không ký lại | MAC reject |
| 48 | MAC hợp lệ nhưng policy version cũ | Context reject |
| 49 | Signed entry replay sau deadline | Reject/miss |
| 50 | Schema version không hỗ trợ | Reject/miss |
| 51 | Orders Redis ACL đọc Billing keyspace | Access denied |
| 52 | Billing Redis ACL ghi Orders keyspace | Access denied |
| 53 | Nhiều RS dùng chung Redis user full-access | Security review fail |
| 54 | Redis TLS không trusted | Reject |
| 55 | Redis down, AS reachable | Introspect AS |
| 56 | Redis down, AS cũng down | Fail closed |
| 57 | Redis write fail sau AS active | Current request theo AS verdict và policy |
| 58 | Redis maxmemory eviction | Miss/AS lookup, không fail-open |
| 59 | 100 requests cùng T trong một pod | Local single-flight giảm AS calls |
| 60 | 100 requests T qua nhiều pods | Đo duplicate AS calls cross-pod |
| 61 | 10.000 unique random tokens | Rate/concurrency limits |
| 62 | Retry `active:false` liên tục | Test ngăn amplification |
| 63 | Token revoked ngay sau cached active | Revoke lag trong SLA |
| 64 | AS replica stale sau revoke | Test phát hiện stale active |
| 65 | Invalidation event bị mất | TTL vẫn bound |
| 66 | Event revoke nhận hai lần | Idempotent invalidation |
| 67 | Delayed AS active response ghi sau revoke | Test phát hiện stale-fill race |
| 68 | Redis restore stale positive snapshot | Reject/purge theo runbook |
| 69 | L1 còn active sau L2 DEL | L1 deadline vẫn bound |
| 70 | Một region AS replica chậm | Global revoke lag đo mọi region |
| 71 | mTLS-bound token, certificate sai | Per-request binding reject |
| 72 | mTLS-bound token, certificate thiếu | Bound route reject |
| 73 | DPoP-bound token, proof thiếu | Reject |
| 74 | DPoP `ath` sai | Reject dù cache hit |
| 75 | DPoP `jti` replay across pods | Replay verifier reject |
| 76 | Spoofed `X-Client-Cert` | Không tin header public |
| 77 | Spoofed `X-Issuer` dùng chọn AS | Không SSRF/exfiltration |
| 78 | `@WithMockUser` test pass nhưng Bearer path hỏng | E2E bắt lỗi |
| 79 | Spring Security/Redis upgrade đổi JSON/API | Regression tests phát hiện |
| 80 | Incident purge tất cả vùng | Xác minh RS deny sau revoke |

### 32.1. Cần chứng minh đúng nguyên nhân

Unit test không chứng minh Redis/AS HTTP/filters. Integration test một HTTP 403 không chứng minh scope matcher. Chaos test một cache miss không chứng minh revoke lag. Phân loại test theo **tầng** và giữ những điều kiện khác hợp lệ khi kiểm một predicate.

### 32.2. Test race bằng barrier có kiểm soát

```text
1. AS stub chuẩn bị trả active=true, nhưng giữ response pending.
2. AS authoritative store commit revoke T.
3. Redis/L1 nhận invalidation event.
4. Release delayed active=true response từ bước 1.
5. Observe cache SET từ pod cũ.
6. Với design có version/tombstone: stale SET phải bị chặn.
7. Với design TTL-only: test phải ghi nhận residual stale risk.
```

Không tuyên bố “instant revoke” nếu chỉ có Redis DELETE và không xử lý stale fill/AS consistency.

## 33. Gherkin: cache chung có giới hạn trust context

```gherkin
Feature: Chia sẻ opaque token introspection cache có phân quyền

  Scenario: Hai Orders pods tái sử dụng cache đúng context
    Given Orders A và B cùng issuer, caller, audience và policy
    And AS xác minh token T active với exp tương lai
    When A introspect T rồi B nhận T trong TTL
    Then B có thể đọc verified active evidence
    And B vẫn kiểm scope, tenant và object authorization

  Scenario: Billing không lấy principal của Orders
    Given Orders đã cache active metadata của token T
    And Billing dùng caller và audience riêng
    When Billing nhận T
    Then Billing không được đọc Orders cached principal
    And Billing phải có token evidence cho billing-api

  Scenario: Cache không dùng lẫn issuer
    Given T nằm trong AS A cache context
    When API trong AS B context gặp cùng T
    Then HMAC context namespace khác nhau
    And API không dùng verdict của A

  Scenario: Deadline không gia hạn khi cache giữa pods
    Given Redis có T với cacheUntil bằng 10:00:05
    And Pod B đọc Redis lúc 10:00:04
    When Pod B lưu vào L1
    Then L1 deadline không muộn hơn 10:00:05
    And request lúc 10:00:06 cần AS evidence mới

  Scenario: Redis value bị giả mạo
    Given Redis có signed active evidence
    And attacker sửa scope nhưng không ký lại MAC
    When Orders đọc entry
    Then MAC validation thất bại
    And Orders không tạo elevated authorities

  Scenario: Redis down, AS vẫn hoạt động
    Given Redis unavailable
    And AS introspection endpoint reachable
    When Orders nhận T
    Then Orders có thể xác minh trực tiếp với AS
    And chỉ token active đúng context mới được cấp principal

  Scenario: AS và Redis đều không khả dụng
    Given Redis cache miss hoặc timeout
    And AS không thể xác minh token
    When client gửi T tới protected API
    Then RS không tạo authenticated principal
    And business handler không chạy

  Scenario: Revoke race phải được kiểm
    Given AS có một active response bị trì hoãn
    And T đã revoked và cache invalidation đã chạy
    When delayed response cố ghi lại cached active
    Then test phải phát hiện stale fill hoặc kiểm fencing
    And hệ thống không hứa instant revoke khi chưa có evidence

  Scenario: DPoP proof sai trên cache hit
    Given AS metadata active của DPoP-bound token đã được cache
    And request mới có DPoP ath sai
    When RS xác minh request
    Then proof verifier vẫn từ chối

  Scenario: Token đúng scope nhưng sai tenant
    Given T cached active có SCOPE_orders:read
    And order thuộc tenant khác
    When client đọc order
    Then domain authorization từ chối

  Scenario: Logs không chứa bearer token
    Given Redis cache dùng HMAC token keys
    When request có cache hit hoặc miss
    Then logs và metrics chỉ chứa safe outcome/context labels
    And không chứa raw token, full principal hay HMAC fingerprint
```

Gherkin trên là **mô tả hành vi**, không phải executable tests cho tới khi có step definitions, AS stub, Redis harness, clock control và assertions.

## 34. Case study: Orders, Billing, Reports và nhiều vùng

**Giả định minh họa:**

- AS `https://auth.example.test` hỗ trợ RFC 7662 introspection và RFC 7009 revocation.
- Orders: 10 pods, `aud=orders-api`, caller `orders-rs`, shared Redis L2 + optional L1.
- Billing: 4 pods, `aud=billing-api`, caller `billing-rs`, mTLS-bound token và TTL rất ngắn/no-cache theo risk policy.
- Reports: `aud=reports-api`, caller `reports-rs`, Client Credentials, cache namespace riêng.
- Các RS chạy tại Singapore, Frankfurt, Virginia; AS token state replicated theo một consistency contract.

### 34.1. Orders giảm AS calls có kiểm soát

Token Orders có `scope=orders:read`, exp tương lai. Pod A introspect và cache 5 giây; pod B đọc cùng entry qua L2. B vẫn kiểm `SCOPE_orders:read`, order ownership và tenant. **Lợi ích:** giảm QPS/latency; **đổi lại:** Redis availability/security, revocation window và invalidation complexity.

### 34.2. Billing không được dùng cache Orders

Token Billing có `payments:approve` và `cnf.x5t#S256`. Nếu Billing tin Orders cached active principal, có thể bỏ AS caller-specific authorization hoặc mTLS proof. Giải pháp: namespace + ACL + policy/version và request-level cert validation tách biệt. Redis cluster chung là **hạ tầng**, không phải permission federation.

### 34.3. Multi-audience token vẫn cần resource checks

Token `aud=[orders-api,reports-api]` có thể hợp lệ tại cả hai RS nếu AS contract cho phép, nhưng mỗi RS vẫn phải kiểm **audience thực, scopes, caller metadata, policy**. Không lấy `SCOPE_orders:read` của Orders làm permission đọc Reports. Token resource-specific thường giảm blast radius; RFC 8707 có cơ chế Resource Indicators.

### 34.4. Revoke và stale fill

AS revoke T, Redis invalidates nhưng một pod nhận active response cũ từ AS replica và ghi lại. Nếu revoke SLA dưới 1 giây, TTL 5 giây + chỉ Redis DEL **không đủ**. Cần AS consistency, version/tombstone/fencing hoặc TTL/no-cache phù hợp risk appetite.

### 34.5. Redis outage không đồng nghĩa AS outage

Redis AZ lỗi, Orders fallback AS. AS QPS tăng và có thể ảnh hưởng Billing; vì vậy capacity/quota/concurrency guard phải có trước rollout. Khi AS cũng hết khả dụng, RS fail closed; không cấp quyền mặc định.

### 34.6. Backup restore không hồi sinh token

Redis backup cũ có thể chứa signed positive entries. Absolute deadlines loại entries đã hết hạn, nhưng một entry còn TTL và token đã revoked vẫn có thể stale. Incident runbook nên purge cached active khi không có freshness evidence; không coi Redis backup là authoritative token store.

### 34.7. Acceptance criteria

- Không cross-issuer/RS caller/audience/policy cache hits.
- Cache payload tối thiểu, integrity protected, ACL đúng.
- Deadline tuyệt đối không reset qua pods/regions.
- Cache expired + AS outage luôn fail closed.
- Revoke lag đo được tại mọi region và đạt security SLO.
- mTLS/DPoP proof được xác minh từng request.
- AS QPS/p99 cải thiện mà không tăng unauthorized exposure vượt policy.
- Không lộ bearer token hoặc caller secret trong Redis/logs/metrics.

## 35. Anti-patterns cần tránh khi nhiều RS dùng cache

| Anti-pattern | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Một key `token → active` cho tất cả RS | Cross-resource token substitution | Cache context-scoped |
| Redis key chứa raw bearer token | Credential leakage | HMAC + trusted namespace |
| Dùng plain SHA-256 token rồi log digest | Cross-service correlation | HMAC riêng, không log digest |
| Dùng cùng AS caller credentials cho mọi RS không có lý do | Metadata overexposure | Per-RS caller/authorization |
| Billing đọc cached Orders principal | Caller-specific data leak | ACL/namespace tách |
| Cache `active:true` mà không kiểm `aud` | Wrong audience accepted | Validate audience |
| Chỉ kiểm scope, bỏ issuer | Cross-AS confusion | Trusted issuer routing |
| Copy `ROLE_ADMIN` từ principal của RS khác | Privilege escalation | New scoped authority mapping |
| Cache full `Authentication(ALLOW)` | Bypass tenant/object policy | Cache token evidence only |
| L2 hit thì bỏ route/method authorization | Scope bypass | Authorization mỗi request |
| Cache DPoP “proof passed” | Replay bypass | Proof verifier từng request |
| Có `cnf` nhưng bỏ certificate/proof check | Sender binding downgrade | mTLS/DPoP pipeline |
| Dùng header `X-Issuer` chọn AS | SSRF/token exfiltration | Trusted registry |
| Dùng `X-Tenant-ID` chưa verified làm cache trust key | Cache confusion | Domain verification riêng |
| Dùng `expireAfterAccess` để refresh positive verdict | Stale active kéo dài vô hạn | Fixed absolute deadline |
| L2→L1 lại set TTL 5s nguyên vẹn | Evidence kéo dài qua hop | Remaining TTL |
| Cache `exp` ở milliseconds thay seconds | Expiry sai | Boundary tests |
| Cache response thiếu exp vô hạn | Revocation/expiry risk | No-cache/strict contract |
| Dùng HTTP 200 như `active:true` | Inactive token accepted | Parse boolean active |
| AS HTTP 503 thành `active:true` | Fail-open | Verification unavailable |
| AS HTTP 503 thành `active:false` | False inactive/outage masked | Separate errors |
| Redis down thì bỏ authentication | Unauthorized access | AS fallback hoặc fail closed |
| Redis signed value nhưng không kiểm `cacheUntil` | Old evidence replay | Absolute timestamp validation |
| Chỉ dùng token-key HMAC, không bảo vệ payload integrity | Redis writer cache poisoning | MAC/ACL/trust design |
| Cho mọi RS dùng Redis admin account | Cross-RS write/read | Per-RS ACL/least privilege |
| Cache AS JSON có PII không cần | Metadata privacy leak | Minimal projection |
| L1 giữ entry sau L2 purge và không giới hạn TTL | Revoke lag | L1 TTL/invalidation |
| Chỉ Redis DEL khi revoke, không xử lý stale fill | Revoked token được cache lại | Fencing/AS consistency/TTL |
| AS replica stale nhưng chỉ giảm Redis TTL | Cache liên tục nạp lại active sai | Fix AS state consistency |
| Restore Redis backup và tin mọi positive entry | Stale/revoked token resurrection | Purge/revalidate |
| Token spraying và retry không giới hạn | AS overload | Admission/rate/concurrency limits |
| Coi Redis lock là proof token active | Authentication bypass | AS verdict bắt buộc |
| Dùng một `@WithMockUser` test để kết luận an toàn | Bỏ qua Bearer/Redis path | HTTP integration test |
| Test 403 do CSRF rồi khẳng định scope denied | Test sai nguyên nhân | Isolate authorization predicate |
| Chỉ đo cache hit ratio | Không thấy revoke SLA violation | End-to-end security metrics |
| Không version schema/policy | Pod cũ/ mới diễn giải sai | Schema and policy namespaces |
| Đổi MAC key rồi bỏ verify để cache khỏi miss | Cache poisoning | Safe rotation/flush |
| Copy Redis cache giữa prod/staging | Trust/environment confusion | Environment isolation |

### 35.1. Điểm chung của các anti-patterns

Tất cả đều nhầm một trong các ranh giới:
1. **Token status ≠ permission trên mọi RS.**
2. **AS introspection caller ≠ một API client bất kỳ.**
3. **Redis cached evidence ≠ authoritative AS current state.**
4. **HMAC cache key ≠ tính toàn vẹn mọi value.**
5. **Scope authorization ≠ owner/tenant authorization.**
6. **Cached binding metadata ≠ request proof.**
7. **Performance success ≠ revocation correctness.**

## 36. Runbook triển khai shared introspection cache

### 36.1. Trước khi lựa chọn cache

1. Liệt kê từng Resource Server, issuer, introspection caller, audience và scope policy.
2. Xác định những pods nào **thực sự cùng security contract**; không suy từ cùng Redis cluster.
3. Đọc AS–RS contract về caller authorization, metadata projection, token revocation và cache permission.
4. Chọn topology: local, L2 per-RS hoặc broker có caller isolation.
5. Chốt AS consistency, revoke SLA, expiry/clock margin và cache TTL.
6. Xác định token profiles: Bearer-only, mTLS-bound, DPoP-bound; proof verification nơi nào.
7. Chỉ định owner của cache infrastructure, AS, domain authorization và incident process.
8. Chốt Redis ACL, TLS, HMAC key/value MAC key, key rotation và privacy retention.

### 36.2. Khi phát triển

1. Dùng trusted server config tạo cache context (issuer/caller/audience/profile/policy).
2. HMAC raw token thành cache key, không log key/digest.
3. Dùng AS-backed `OpaqueTokenIntrospector` làm nguồn kiểm `active`.
4. Kiểm field/schema/issuer/audience/expiry và map scopes theo allowlist.
5. Tạo minimal immutable snapshot, ký value nếu threat model yêu cầu integrity.
6. Tính `cacheUntil` tuyệt đối và Redis remaining TTL, không sliding refresh.
7. Trên cache hit kiểm MAC/schema/context/`exp`/`cacheUntil`.
8. Cache miss/corruption → AS introspection; AS unavailable → fail closed.
9. Không bỏ route/method/object policy hoặc sender proof.
10. Có deadline, rate/concurrency limits và bounded retries.

### 36.3. Trước production rollout

1. Unit tests TTL, epoch units, HMAC context, value integrity và schema.
2. Redis Testcontainers tests hai pods cùng RS, Billing/Orders isolation.
3. AS HTTP contract tests active true/false, caller 401/403, 429/503, TLS.
4. Spring MockMvc/E2E tests Bearer filter và 401/403/tenant object policy.
5. Test revoke/invalidation race bằng deterministic barrier.
6. Test AS replica stale, multi-region clocks và L1/L2 deadline preservation.
7. Test Redis down + AS up, cả hai down, write failure, cache corruption.
8. Test mTLS/DPoP cert/proof mismatch trên cache hit.
9. Test token spraying, single-flight, quota, retry storm, Redis memory bounds.
10. Verify logs/traces/metrics không lộ token, PII và key material.
11. Đo revoke lag tại mọi RS/region với synthetic test tokens.
12. Có rollback sang uncached introspection và capacity plan cho AS.

### 36.4. Canary

- Bật cho một nhóm Orders pods trước.
- So `AS calls/sec`, p95/p99, Redis QPS, cache hit/miss, JVM heap.
- Kiểm failure taxonomy không làm 401/403 biến thành 200.
- Chạy synthetic revoked/expired/wrong-audience tokens.
- Đo revoke enforcement lag trước/sau rollout, không chỉ latency.
- Khi tăng traffic, theo dõi AS quotas và token spraying.
- Kiểm mọi pods cùng policy/keys, không có cross-context redis reads.

### 36.5. Incident: token/grant cần revoke khẩn

1. Revoke token/grant tại AS nguồn có thẩm quyền theo RFC 7009 hoặc admin action.
2. Xác định phạm vi issuer, RS caller, audience và affected regions.
3. Invalidate relevant Redis keys/namespaces và L1 instances khi có mapping đáng tin.
4. Nếu không chứng minh invalidation đầy đủ, cân nhắc **disable positive cache** hoặc flush namespaces có ảnh hưởng trong security runbook.
5. Xác minh AS replicas không còn trả `active:true` cho revoked token.
6. Test từ từng RS/region (synthetic/test token thích hợp) để chứng minh deny.
7. Không dùng raw victim bearer token trong logs, dashboards, chat hoặc incident tickets.
8. Ghi timeline: revoke commit, event delivery, cache purge, actual deny mỗi region.
9. Review stale-fill race, retry/caller-config và AS consistency; khắc phục lâu dài.

### 36.6. Rollback

Có thể quay về **uncached introspection** nếu AS capacity đủ, giữ nguyên validation scope/audience/issuer/expiry. Nếu HMAC/MAC key rotation/policy version đổi, flush/tách cache cũ, không bỏ MAC check để “đỡ miss”. Không rollback về code cũ fail-open khi AS timeout.

## 37. Checklist trước khi coi shared cache đủ an toàn

### AS và introspection contract

- [ ] Mỗi RS có trusted issuer/AS endpoint rõ ràng.
- [ ] Introspection caller đã xác thực và được AS ủy quyền.
- [ ] Metadata projection theo caller không bị cache chuyển sang RS khác.
- [ ] `active` phải boolean true để tạo positive evidence.
- [ ] `iss`/`aud`/`exp`/`scope` kiểm đúng hợp đồng; field thiếu không được suy full access.
- [ ] AS replica/state consistency và revocation SLA đã được định nghĩa.

### Cache topology và isolation

- [ ] Đã phân biệt **same-RS replicas** và **different RS**.
- [ ] Không có một global `token→principal` cache dùng bừa.
- [ ] Cache namespace chứa issuer/caller/audience/profile/policy.
- [ ] Redis ACL/người dùng dịch vụ tách keyspace theo RS.
- [ ] Prod/staging/dev có keys và data độc lập.
- [ ] Central broker (nếu có) authenticates/caller-authorizes và data-minimizes.

### TTL/integrity/confidentiality

- [ ] Raw token không xuất hiện trong cache key/value.
- [ ] HMAC key secret đủ entropy, khác AS caller password.
- [ ] Redis value MAC/ACL được thiết kế theo threat model.
- [ ] Cache payload tối thiểu, không có full AS PII.
- [ ] `cacheUntil` là deadline tuyệt đối, không reset qua L1/L2.
- [ ] TTL không vượt `exp`, AS/RS/risk limit hoặc clock margin.
- [ ] Redis expiration không được tin thay absolute deadline guard.
- [ ] MAC/schema/policy/context mismatch không tạo authenticated principal.
- [ ] Key rotation/policy rollout có invalidate plan.
- [ ] Backup restore không khôi phục stale authenticated state.

### Authorization và sender binding

- [ ] Cached `active:true` không thay route/method scope checks.
- [ ] Scope mapped từ AS-granted scopes, không copy roles ngoài RS.
- [ ] Tenant/owner/object authorization vẫn chạy.
- [ ] mTLS/DPoP proof được verify cho **mỗi request** theo profile.
- [ ] Multi-audience tokens có AS–RS contract, không tự share permissions.
- [ ] Unknown/inactive/unavailable được phân loại rõ, không fail-open.

### Resilience/observability

- [ ] AS HTTP 429/503/timeout không tạo verdict giả.
- [ ] Redis down + AS up có safe fallback nếu đã thiết kế.
- [ ] Redis down + AS down fail closed.
- [ ] Token spraying được rate/concurrency limited.
- [ ] Single-flight phạm vi local/distributed được mô tả đúng.
- [ ] Invalidation event mất/trễ có TTL bound.
- [ ] Revoke race/stale fill được kiểm hoặc ghi residual risk.
- [ ] Revoke lag đo end-to-end ở mọi RS/region.
- [ ] Logs/metrics/traces không chứa raw token, `sub`/`jti` hay fingerprint labels.
- [ ] Có canary, incident runbook, rollback và regression tests.

## 38. Câu hỏi tự kiểm tra

1. Opaque token khác JWT ở đâu trong việc RS xác minh status?
2. `active:true` có đủ để token được dùng ở mọi RS không?
3. Vì sao cùng AS nhưng Orders và Billing không nên share cached principal?
4. “Same RS replicas” khác “different resource servers” ở các trust boundaries nào?
5. Introspection caller có thể làm AS trả metadata khác nhau ra sao?
6. Vì sao `active:false` có thể đi cùng HTTP 200?
7. AS HTTP 429/503 có phải token inactive không?
8. Khi AS không trả `aud` mà RS yêu cầu audience, nên xử lý thế nào?
9. Scope `orders:read` có cho phép đọc mọi order không?
10. `SCOPE_orders:read` được tạo từ metadata nào?
11. Nếu cached principal của delegate có `ROLE_ADMIN` ngoài policy, có nên giữ không?
12. Nêu ba topology cache có thể dùng khi có nhiều RS.
13. Khi nào centralized introspection broker tạo thêm rủi ro?
14. Tại sao global cache keyed only by raw token không an toàn?
15. HMAC token cache key bảo vệ được những gì và không bảo vệ được những gì?
16. Value integrity MAC khác HMAC token lookup key ở đâu?
17. Vì sao Redis ACL không thể thay AS caller authorization?
18. Khi nào cần mã hóa Redis cache value ngoài việc ký MAC?
19. Tại sao không đưa token HMAC fingerprint vào metrics?
20. `cacheUntil` khác `exp` thế nào?
21. Cách tính TTL khi AS=10s, RS=5s, risk=3s, exp còn 8s, margin=1s?
22. L2 còn 1 giây mà L1 cache 5 giây thì sai ở đâu?
23. Redis TTL eviction có đủ thay checking absolute deadline không?
24. Vì sao không dùng sliding expiration cho active verdict?
25. Nếu token bị revoke ngay sau cache fill, RS có thể còn chấp nhận bao lâu?
26. Tại sao AS read replica stale làm giảm RS TTL chưa chắc hiệu quả?
27. “Stale fill after invalidate” xảy ra như thế nào?
28. Khi nào cần revocation tombstone và monotonic state version?
29. RFC 7662 có bắt buộc `state_version` cho token không?
30. Vì sao Redis DELETE không giải quyết mọi revoke race?
31. Tại sao Redis restore có thể làm sống lại cached positive state?
32. Single-flight local có đảm bảo cross-pod single-flight không?
33. Redis distributed lock có tự chứng minh token active không?
34. Làm sao giảm token spraying cache misses với unique random tokens?
35. Redis outage nhưng AS khỏe, RS có thể làm gì?
36. Redis và AS đều down, tại sao không cấp principal giả?
37. mTLS-bound token cần kiểm `cnf.x5t#S256` với gì?
38. DPoP proof trên cache hit cần kiểm những gì?
39. Tại sao `introspect(String token)` không tự chứng minh request proof?
40. Khi AS caller mTLS, access token có tự thành mTLS-bound không?
41. Vì sao không dùng header `X-Issuer` do client gửi để chọn AS?
42. Multi-audience token có nên dùng chung authorities giữa hai RS không?
43. `@WithMockUser` có chứng minh Redis introspection cache không?
44. HTTP 403 do CSRF có chứng minh wrong scope không?
45. Metrics nào thể hiện performance, metrics nào thể hiện security correctness?
46. Vì sao cache hit ratio cao không đủ coi caching thành công?
47. Khi HMAC/MAC key rotation, old entries cần xử lý thế nào?
48. Làm sao đo global revoke lag ở ba region?
49. Khi rollback cached introspection, cách nào giữ nguyên security policy?
50. Khi nào nên không cache và introspect AS cho từng request?

## 39. Ghi nhớ

**Cache giữa nhiều Resource Server là bài toán về ranh giới tin cậy trước khi là bài toán performance.** Hai replicas của Orders có thể chia sẻ verified `active:true` nếu issuer, AS caller, audience, profile và policy giống nhau. Orders và Billing **không được chia sẻ cached principal/authorities tùy tiện** chỉ vì cùng issuer hoặc cùng Redis cluster.

Những bất biến:

- Cache chỉ được lưu `active:true` sau **AS-backed introspection** và validation đúng context; HTTP 200 không tự đủ.
- Cache key HMAC token và **namespace theo trust context**; không dùng raw token hoặc client-selected issuer.
- Redis shared data phải được ACL/transport protected, payload tối thiểu và integrity validated; MAC không tự mã hóa PII.
- TTL của evidence là deadline tuyệt đối, chặn bởi `exp`/AS/RS/risk policy; L2→L1 không được cấp thêm thời gian.
- Revoke có thể khiến cached active stale. Phải đo end-to-end lag, tính AS replica consistency, L1/L2, invalidation và stale-fill race.
- Redis/AS unavailable không được biến thành authenticated principal giả. Fresh AS verdict có thể dùng khi Redis lỗi, nhưng hết evidence + AS outage phải fail closed.
- Cache hit vẫn phải kiểm scope, method, tenant/object policy và mTLS/DPoP request proof khi profile yêu cầu.
- Một broker chung phải xác thực và phân quyền từng caller, không dùng global token-only cache làm bypass AS introspection authorization.

Mô hình rút gọn:

```text
Request Bearer T
    -> trusted RS context (issuer + caller + audience + policy)
    -> HMAC-scoped Redis/L1 positive cache lookup
       -> fresh + integrity/context/exp/deadline valid? use evidence
       -> miss/invalid? AS RFC 7662 introspection
          -> active=true + verified metadata -> cache under bounded TTL
          -> active=false -> reject
          -> AS unavailable -> fail closed
    -> current request sender proof (mTLS/DPoP when required)
    -> Spring scope/route/method authorization
    -> tenant/object/domain policy
    -> protected operation
```

**Tối ưu tốt không phải là cache được nhiều token nhất, mà là cache vừa đủ lâu để giảm tải nhưng không vượt giới hạn quyền và thu hồi đã cam kết.**

### Tài liệu chuẩn và tham khảo

**OAuth/token standards:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller authorization, metadata và cache security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation lifecycle.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling, `invalid_token`, `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraint với certificate.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding/proof/`jti` replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache directives, `no-store` và freshness semantics.

**Spring Security, Redis và libraries:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principals và custom `OpaqueTokenIntrospector`.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): filters, providers và `Authentication`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): Spring scope authorities.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource server configuration/auto-configuration.
- [Spring Boot Reference — Spring Data Redis](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.redis): kết nối Redis, TLS, pool và configuration properties.
- [Spring Data Redis Reference](https://docs.spring.io/spring-data/redis/reference/): `StringRedisTemplate`, serialization và Redis integration.
- [Redis Documentation — Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): per-user permissions và key patterns.
- [Redis Documentation — EXPIRE](https://redis.io/docs/latest/commands/expire/): key expiration, TTL behavior.
- [Caffeine GitHub](https://github.com/ben-manes/caffeine): local caching, per-key loads và expiration.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object authorization rủi ro.

*Các token, issuer, URI, Redis keys, HMAC/MAC keys, TTL, policy versions, Java code, metrics và test scenarios trong bài là ví dụ kỹ thuật. Trước triển khai thực tế phải xác nhận AS–RS contract, đúng version Spring/Redis, chạy integration/chaos/security tests và thực hiện Content QA chuyên môn ở STEP 6. Bài này là nội dung soạn STEP 4, chưa thay thế kiểm thử chạy thật hoặc phát hành production.*
