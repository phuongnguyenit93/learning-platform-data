# Đồng bộ revocation giữa nhiều Resource Server trong OAuth 2.0 opaque token

Một hệ thống microservices có ba **Resource Server (RS)**: **Orders API**, **Billing API**, **Inventory API**. Cả ba chấp nhận **opaque access token** do một **Authorization Server (AS)** phát hành. Client có thể gọi các dịch vụ này qua API gateway, hoặc một backend gọi những API được ủy quyền phù hợp. Mỗi RS đã được cấu hình **RFC 7662 Token Introspection** và có thể cache kết quả để giảm độ trễ.

Lúc 10:00, người dùng logout hoặc nhân viên an ninh phát hiện token bị lộ và yêu cầu AS **revoke**. Orders đã nhận được trạng thái `active:false`, nhưng Billing vẫn có cached `active:true`. Inventory đang ở region khác và chưa nhận sự kiện revoke. Gateway lại lưu authentication cache riêng. **Token đã bị thu hồi ở AS nhưng vẫn có thể đi qua một hoặc nhiều đường truy cập.**

Đó là bài toán **“Đồng bộ revocation”** thuộc chương **Nhiều resource server**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài giải thích cách tổ chức **trạng thái token có thẩm quyền, propagation, cache invalidation, deny state, phiên bản sự kiện và policy fail closed** trên nhiều RS, chứ không chỉ cách gọi endpoint `/revoke`.

> **Nguyên tắc:** Revocation là **quyết định trạng thái được AS đưa ra**, còn RS có trách nhiệm **thực thi quyết định đó** trong phạm vi bảo mật và độ trễ đã được công bố. Một RS nhận được event không chứng minh RS khác đã nhận. **Một HTTP 200 từ revoke endpoint không đồng nghĩa mọi RS đã ngừng chấp nhận token.**

**Phạm vi học:** OAuth 2.0 opaque access token, RFC 7009 (revocation), RFC 7662 (introspection), Bearer token, scope/audience, expiration, cache, AS availability và multi-RS coordination. Ví dụ Spring Boot 3.x, Spring Security 6.x, Java 17+, Kafka/Redis chỉ là **kiến trúc minh họa**; không tự giả định AS nào cũng có revocation event bus. Các URI, tokens, IDs và thời điểm đều là synthetic examples.

## 1. Kiến trúc nhiều Resource Server và vấn đề trung tâm

Giả sử:

| Thành phần | Định danh tài nguyên/audience | Scope tiêu biểu | Cache authentication |
| --- | --- | --- | --- |
| Orders RS | `https://api.orders.example` | `orders.read`, `orders.write` | L1 memory + Redis L2 |
| Billing RS | `https://api.billing.example` | `billing.read`, `billing.pay` | Redis L2 |
| Inventory RS | `https://api.inventory.example` | `inventory.read` | L1 memory |
| API Gateway | Gateway policy và route metadata | Có thể verify token | Gateway-local auth cache |
| AS | `https://auth.example` | Nơi cấp/quản lý token | Authoritative token/grant store |

Không được xem scope và audience như các tên chỉ để ghi log: **Orders phải từ chối token có `aud=Billing` dù scope string trùng**, và Billing phải có chính sách của riêng mình. Mỗi RS cần xác minh token trước khi áp **domain permission** như owner/tenant/ACL.

### 1.1. Sơ đồ luồng bình thường

```mermaid
flowchart TB
    CL["Client / BFF"] --> GW["API Gateway<br/>route + optional auth cache"]
    GW --> ORD["Orders RS<br/>L1/L2 introspection cache"]
    GW --> BIL["Billing RS<br/>L2 introspection cache"]
    GW --> INV["Inventory RS<br/>L1 introspection cache"]
    ORD --> INT["RFC 7662 introspection"]
    BIL --> INT
    INV --> INT
    INT --> AS["Authorization Server<br/>authoritative token state"]
```

### 1.2. Sơ đồ propagation revoke

```mermaid
flowchart TB
    OP["User / Incident responder"] -->|"RFC 7009 revoke"| AS["Authorization Server"]
    AS --> STATE["Commit revoked state"]
    STATE --> OUT["Durable outbox<br/>nếu AS hỗ trợ"]
    OUT --> BUS["Trusted revocation event channel"]
    BUS --> GW["Gateway invalidation consumer"]
    BUS --> ORD["Orders invalidation consumer"]
    BUS --> BIL["Billing invalidation consumer"]
    BUS --> INV["Inventory invalidation consumer"]
    STATE -. "RFC 7662 fresh state" .-> ORD
    STATE -. "RFC 7662 fresh state" .-> BIL
    STATE -. "RFC 7662 fresh state" .-> INV
```

**Đường event** giúp các RS phát hiện thay đổi nhanh hơn positive-cache TTL. **Đường introspection** cho RS nguồn xác minh chính khi cache miss, event stream không đáng tin hoặc cần revalidation. Nếu AS không phát events, cần dựa vào TTL/online introspection với security SLO tương ứng.

### 1.3. Bốn trạng thái khác nhau

```text
AS authoritative state:        T = REVOKED
Orders cached state:           T = DENIED
Billing cached state:          T = ACTIVE (stale)
Inventory cached state:        UNKNOWN
Gateway cached state:          T = ACTIVE (stale)
```

Không thể suy từ `Orders=DENIED` rằng token đã bị deny toàn cục. Tại thời điểm này, **từng đường API có thể đưa quyết định khác nhau**. Tên “đồng bộ revocation” nghĩa là phải thiết kế cách tất cả các đường đạt **kết quả không chấp nhận token bị thu hồi**, trong bound đã định nghĩa.

## 2. RFC 7009 và RFC 7662: hai thao tác khác nhau

### 2.1. RFC 7009: yêu cầu thu hồi token

Một OAuth client được phép có thể gửi:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <AUTHORIZED_REVOCATION_CLIENT>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

AS xác thực/ủy quyền caller theo contract, sau đó áp trạng thái revoke. Cách AS xử lý **access token**, **refresh token**, các tokens cùng grant, notification và transaction commit phụ thuộc profile/policy. RFC 7009 không định nghĩa một bus tự broadcast tới mọi RS.

**HTTP 200 từ revocation endpoint** không tự chứng minh rằng gateway, RS L1 caches, Redis L2 và multi-region replicas đã nhận thay đổi.

### 2.2. RFC 7662: hỏi trạng thái token

Resource Server gọi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

Một phản hồi hợp lệ có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "aud": [
    "https://api.orders.example",
    "https://api.billing.example"
  ],
  "scope": "orders.read billing.read",
  "exp": 1893456000
}
```

Sau revoke:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**`HTTP 200 + active:false` = token inactive**, không phải introspection thành công nghĩa là quyền được cấp. Spring Security phải từ chối token này, không tạo `SCOPE_*` authorities.

### 2.3. Không gửi token của client làm caller credential

Có hai credential:

- **Bearer T**: access token client trình khi gọi RS.
- **RS caller credential**: secret/private key/mTLS identity mà RS dùng để xác thực với AS `/introspect`.

Mỗi RS nên có **caller identity/permission tối thiểu**, chẳng hạn `orders-rs`, `billing-rs`, `inventory-rs`. Nếu AS chỉ cho Billing introspect token dành cho Billing, đó là một lớp resource isolation. **Không dùng RS Basic secret của Orders để gọi Billing AS tùy ý**, và không log token hay secret.

### 2.4. Có thể AS trả metadata khác nhau cho từng RS

RFC 7662 là endpoint bảo vệ, và AS có thể hạn chế thông tin tùy caller. Vì vậy **không chia sẻ một cached principal bất kỳ giữa tất cả RS** mà không xét issuer, audience và caller trust context. Một kết quả active dành cho Orders không tự trở thành authorization cho Billing.

## 3. Revocation scope: thu hồi cái gì?

Trước khi phát event, phải xác định **đơn vị trạng thái**:

| Loại sự kiện | Đối tượng thay đổi | Nguy cơ nếu hiểu nhầm |
| --- | --- | --- |
| Revoke một **access token T** | Đúng token instance T | RS khác dùng T còn cached active |
| Revoke **refresh token RT** | RT và các token liên quan theo AS policy | Tưởng tất cả AT lập tức bị revoke |
| Revoke **grant/family** | Tập tokens của một grant/refresh family | Chỉ invalidate một AT và bỏ sót token mới |
| Logout một **BFF session** | Browser session/cookie và token references theo policy | Chỉ xóa cookie, leaked AT vẫn usable |
| Logout **all devices** | Nhiều sessions/grants | False assumption token IDs có sẵn đầy đủ |
| Disable **OAuth client** | Client registration/credentials và tokens theo AS | Nhầm rotation secret với revoke AT |
| Disable **user account** | User identity/entitlement | Token có thể vẫn active nếu AS không kết nối trạng thái |
| Revoke **tenant membership** | Domain authorization | Scope vẫn active, object ACL phải deny |
| AS **rotate client credentials** | Caller auth cho /introspect | Các RS có secret cũ bị AS 401; không đồng nghĩa token inactive |

**Không tự suy “revoke RT = revoke mọi AT”**. Một số AS có grant-wide semantics, một số AS không. Contract phải ghi rõ AT nào đang active và cơ chế thông báo tới RS.

### 3.1. Token độc lập ở các resource

Client có thể có **hai access token khác nhau**:

```text
T_orders:
  aud = https://api.orders.example
  scope = orders.read

T_billing:
  aud = https://api.billing.example
  scope = billing.read
```

Revoke `T_orders` không tự vô hiệu `T_billing`. Nếu business yêu cầu “logout all” hoặc “compromised grant”, phải sử dụng AS API/policy thu hồi **toàn bộ token instances liên quan** hoặc grant/family epoch.

### 3.2. Token multi-audience

Một token có:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.billing.example"
  ],
  "scope": "orders.read billing.read"
}
```

Nếu AS revoke **đúng token instance**, mọi RS có khả năng chấp nhận T đều phải ngừng cho phép T. Các cache entries có thể có keys khác nhau theo resource nhưng phải đều được invalidated hoặc bị deny bởi một trusted shared marker.

**Không suy** `orders.read` cấp quyền Billing; mỗi RS vẫn áp scope và audience riêng. Multi-audience có thể làm tăng blast radius khi T bị lộ, nên prefer audience-scoped tokens khi cần resource isolation.

### 3.3. Token exchange thay đổi đồ thị liên quan

Trong microservices, `Orders` có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** để lấy token mới dành cho Inventory:

```text
Client presents T_orders to Orders
Orders exchanges it at AS
AS issues T_inventory with aud=Inventory
Orders uses T_inventory to call Inventory
```

**T_inventory là token instance riêng**, không phải bản sao T_orders. Nếu T_orders bị revoke, T_inventory **không nhất thiết bị revoke** trừ khi AS policy gắn chúng trong grant/family/delegation chain và kiểm soát downstream tokens. Không tự triển khai “cascade revocation” theo subject giống nhau.

### 3.4. Một token ở nhiều RS không đồng nghĩa cùng principal

Một AS có thể trả metadata thu hẹp theo caller:

```text
Orders view:
  active=true, scope=orders.read, aud=Orders

Billing view:
  active=true, scope=billing.read, aud=Billing
```

Vì vậy event fanout cần một **token reference chung đáng tin** để revoke được mọi cache liên quan, nhưng positive cache phải tiếp tục **resource/context-scoped**.

## 4. Định nghĩa tính đúng đắn và độ trễ

### 4.1. Các mốc thời gian

```text
t0  AS receives revoke request
t1  AS commits authoritative state T=REVOKED
t2  AS writes/publishes trusted event
t3  Gateway deny marker applied
t4  Orders deny marker applied
t5  Billing deny marker applied
t6  Inventory deny marker applied
t7  Old in-flight introspection response reaches a cache
```

Một đo lường có thể là:

\[
L_{\text{revoke-to-deny}} =
\max\limits_{r\in\text{affected access paths}}
\left(t_{\text{stable-deny},r}-t_{\text{AS-commit}}\right).
\]

**Stable deny** nghĩa là token đã bị từ chối và **không bị chấp nhận trở lại** bởi một cache write/response cũ, trong phạm vi test và mô hình consistency định nghĩa.

### 4.2. Security objective khác latency objective

| SLO | Câu hỏi |
| --- | --- |
| Authentication latency | Mỗi RS xác minh token mất bao lâu? |
| Introspection availability | Khi cache miss, AS có trả lời đúng budget? |
| Revocation propagation | Mỗi RS nhận state trong bao lâu sau AS commit? |
| **Revoke-to-deny** | Token bị thu hồi ngừng truy cập toàn bộ paths khi nào? |
| Deny durability | Pod restart/Redis failover có làm marker biến mất? |
| No-resurrection | Có late `active:true` làm token đã deny trở lại allow? |
| Event gap recovery | Khi consumer offline/mất offset, bao lâu cache được tin lại? |

Một team có thể đạt 99.9% API availability nhưng vẫn sai nếu Billing chấp nhận token đã revoke trong nhiều phút. **Không dùng cache hit ratio để thay chỉ số bảo mật revoke-to-deny.**

### 4.3. “Ngay lập tức” cần định nghĩa nhất quán

Nếu revocation event đi qua broker bất đồng bộ, luôn có một khoảng thời gian từ AS commit đến khi RS nhận. Không thể hứa **zero stale access trên mọi RS** chỉ bằng async events.

Nếu yêu cầu là **mọi giao dịch tiền tệ bắt đầu/commit sau AS revoke đều phải bị deny tuyệt đối**, kiến trúc có thể cần **strongly consistent authorization fence** tại điểm giao dịch/commit, không chỉ TTL và pub/sub. Điều này tăng dependency và có trade-off availability.

### 4.4. Request đang chạy khi revoke

```text
10:00:00.000 Orders authenticates T (active=true)
10:00:00.010 Orders passes route scope check
10:00:00.020 AS commits revoke T
10:00:00.050 Billing sees deny event
10:00:00.100 Orders commits business operation
```

Một Spring `Authentication` đã tạo trong request không tự bị xóa khi bus phát event. Nếu thao tác nhạy cảm cần deny trước transaction commit, phải có **commit-time recheck/fencing** theo một consistency boundary phù hợp. Gọi HTTP introspection trước commit nhưng không đồng bộ với revoke vẫn có thể có TOCTOU.

## 5. AS là nguồn authoritative, RS là nơi thực thi

Kiến trúc khuyến nghị phân biệt:

- **Control plane:** AS token state, revocation command, event/outbox, policy/epoch management.
- **Data plane:** Gateway/RS nhận bearer token, introspection cache, deny gate và route/domain authorization.
- **Trust plane:** TLS, RS caller credentials, event producer authentication, issuer/audience mapping và cache ACL.
- **Observability plane:** event IDs, lag, offsets, revoke-to-deny probes, security audit và incident response.

### 5.1. Một revoke operation phải có commit point

Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant ADMIN as Security operator
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OUT as Transactional Outbox
    participant BUS as Trusted Event Bus
    participant OR as Orders Consumer
    participant BR as Billing Consumer

    ADMIN->>AS: Revoke T / grant per policy
    AS->>DB: Mark T inactive
    AS->>OUT: Record token revoked event
    Note over DB,OUT: Durable atomic transaction if supported
    DB-->>AS: Committed
    AS-->>ADMIN: Revocation result
    OUT->>BUS: Publish with durable retry
    BUS-->>OR: Revoke token reference/version
    BUS-->>BR: Revoke token reference/version
    OR->>OR: Atomic deny+evict; ack after commit
    BR->>BR: Atomic deny+evict; ack after commit
```

Nếu AS update DB rồi crash **trước khi publish**, có thể mất event. **Transactional outbox** là một cách giải quyết dual-write gap, không tự bảo đảm exactly-once processing trên mọi RS.

### 5.2. Event phải được publish sau state commit

Nếu AS phát event trước khi transaction revoke commit rồi transaction rollback, RS có thể từ chối token vẫn active. Với terminal security events, nên có **authoritative commit + durable event record**, và event thể hiện version/scope chính xác.

### 5.3. Tại sao không cần AS broadcast raw access token?

Raw bearer access token là credential. Nếu truyền trong Kafka/Redis Streams/logs, mọi consumer, broker operator, backup và observer có thể thấy token, mở rộng bề mặt rò rỉ.

Ưu tiên:

- Opaque **token reference ID** không dùng được làm bearer token.
- Grant/family/version identifier phù hợp.
- Keyed fingerprint theo contract.
- Authenticated event envelope có issuer và version.

**Token reference ≠ access token** phải là một contract được kiểm chứng: nếu reference có thể trình làm bearer token ở đâu đó, nó vẫn là secret.

## 6. Event contract để nhiều RS hiểu giống nhau

Một schema **nội bộ minh họa**:

```json
{
  "event_id": "evt-6f9a",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "subject_kind": "token_instance",
  "token_ref": "tokref-72931",
  "grant_ref": "grant-88",
  "state_version": 1042,
  "committed_at": "2030-01-01T10:00:00Z",
  "token_not_after": "2030-01-01T10:15:00Z",
  "reason_code": "USER_LOGOUT",
  "schema_version": 1
}
```

**Đây không phải format bắt buộc theo RFC 7009 hay RFC 7662**, chỉ là hợp đồng event mà hệ thống có thể tự xây.

### 6.1. Trường nào thực sự cần?

| Field | Vai trò |
| --- | --- |
| `event_id` | Deduplicate at-least-once delivery |
| `event_type` | Phân biệt token instance/family/client/session event |
| `issuer` | Namespace/trust domain |
| `subject_kind` | Loại subject của revoke, không nhầm user với token |
| `token_ref` | Định danh token instance không phải bearer |
| `grant_ref` | Optional nếu cần cascade theo grant |
| `state_version` | Authoritative monotonic ordering trong scope định nghĩa |
| `committed_at` | Audit/SLO origin timestamp |
| `token_not_after` | Hỗ trợ marker lifetime theo verified AS contract |
| `reason_code` | Vận hành, hạn chế PII |
| `schema_version` | Tiến hóa schema, backward compatibility |

**Version phải có phạm vi rõ**: nếu `state_version=1042` là counter toàn AS nhưng một consumer coi nó chỉ per-token, không nhất thiết sai nhưng cần documented semantics; nếu version per-grant thì không áp so sánh giữa nhiều grants.

### 6.2. Phân biệt scope của revocation

Có thể dùng nhiều event types:

```text
ACCESS_TOKEN_REVOKED
REFRESH_TOKEN_REVOKED
GRANT_FAMILY_REVOKED
SESSION_REVOKED
CLIENT_SUSPENDED
SUBJECT_SECURITY_EPOCH_ADVANCED
```

Chỉ sinh event types mà AS policy **thực sự định nghĩa và bảo đảm**. Không dùng một chuỗi `LOGOUT` mơ hồ rồi xóa ngẫu nhiên cache các user cùng tên.

### 6.3. Đừng gửi event “active=true” tùy ý để xóa deny

Đối với một access token instance có unique token ID, `REVOKED` thường là **terminal state**. Một event đến muộn chứa “ACTIVE” không được override marker. Nếu AS hỗ trợ reactivation/token ID reuse, cần một protocol phát hành/version mới tường minh; không dùng arrival order.

### 6.4. Không tiết lộ PII/secret quá mức

`sub`/email, IP, security incident details và raw bearer tokens không cần có trong mọi revoke event. Broker ACL, retention, encryption và audit consumer access phải được thiết kế như với dữ liệu bảo mật.

## 7. Tên token reference phải map được ở mọi RS

Một thử thách thực tế: opaque token không tự cho RS biết `jti`. RS có thể cache theo:

```text
HMAC-SHA256(cacheSecret, rawToken)
```

nhưng AS không biết `cacheSecret` của RS, nên event `token_ref=tokref-72931` **không tự chỉ ra cache key**.

### 7.1. Các giải pháp tương quan

1. **Trusted `token_ref` trong introspection metadata**: RS lưu `issuer+token_ref -> danh sách keys`. Event trỏ cùng reference.
2. **Shared keyed digest format**: AS/RS thỏa thuận fingerprint không thể dùng làm credential, quản lý HMAC key và version.
3. **Family/subject epoch**: RS gắn metadata với generation đã xác minh, so state mới trước khi allow.
4. **Namespace-level flush**: khi không target được token, xóa cache Entries của issuer/resource liên quan; đổi hiệu năng lấy correctness.
5. **TTL-only/online introspection**: không tuyên bố có targeted push nếu contract chưa cung cấp correlation.

### 7.2. Race: event tới khi token chưa được cache

```mermaid
sequenceDiagram
    autonumber
    participant RS as Orders RS
    participant AS as AS
    participant EV as Event Consumer
    participant C as Cache

    RS->>AS: Introspect T
    AS-->>RS: Old active=true response queued
    Note over AS: T revoked, event committed
    EV->>C: Revoke token_ref=R
    Note over C: No token_ref -> tokenFingerprint mapping yet
    RS->>C: Register mapping R to fingerprint(T)
    RS->>C: Store active=true?
```

Nếu consumer bỏ qua event vì chưa có mapping, RS có thể ghi lại positive state. Cần giữ **tombstone theo trusted reference**, hoặc dùng shared fingerprint/generation fence. Khi response đến, **mapping registration và positive write phải kiểm tra tombstone**.

### 7.3. HMAC rotation và issuer namespace

Nếu RS đổi fingerprint key từ v2 sang v3, event map theo v3 có thể bỏ lỡ cache v2. Dùng key ID trong namespace, dual read trong thời gian chuyển, hoặc flush toàn bộ positive entries cũ. Không dùng cùng HMAC secret cho cache fingerprint với client secret AS hoặc token signing keys.

### 7.4. Không key chỉ theo subject hoặc client_id

```text
cache["user-42"] = active:true, SCOPE_orders.read
```

là sai nếu user có nhiều token với audiences/scopes/expiration khác nhau. Cache key nên thể hiện **token instance + trusted issuer + resource/caller context**, còn event mapping có thể cross-reference nhiều entries cùng token.

## 8. Có những mô hình đồng bộ nào?

| Mô hình | Độ mới | Lợi thế | Hạn chế |
| --- | --- | --- | --- |
| **Introspect mỗi request** | Phụ thuộc AS state đọc được tại request | Không stale positive-cache ở RS | AS latency/capacity/outage, AS replica lag |
| **TTL-only cache** | Tối đa khoảng TTL còn lại | Dễ làm, ít dependencies | Không push, khó đạt low revoke SLO |
| **Push cache eviction** | Phụ thuộc event lag | Giảm cửa sổ stale | Late write có thể phục hồi active |
| **Push deny overlay + eviction** | Phụ thuộc trusted event lag/consistency | Deny-wins, có thể chặn old response | Marker lifetime, atomicity, mapping |
| **Shared deny service** | Theo consistency of store | Một gate chung cho nhiều RS | Dependency/latency, partitions |
| **Per-grant/session security epoch** | Theo độ mới epoch | Có thể revoke nhiều tokens đồng thời | AS metadata/version contract phức tạp |
| **Gateway-only authentication** | Phụ thuộc gateway enforcement | Giảm trùng HTTP introspection | Backend bypass/forwarded identity trust |
| **Hybrid push+TTL+online fallback** | Cấu hình theo security SLO | Cân bằng load/correctness | Nhiều thứ phải kiểm thử/vận hành |

### 8.1. TTL-only: nói đúng giới hạn

Nếu Orders cache 5s, Billing 30s và Inventory 60s:

```text
T revoked just after cache population.
Potential stale window:
  Orders    -> nearly 5s
  Billing   -> nearly 30s
  Inventory -> nearly 60s
```

Con số là **xấp xỉ**, chưa tính AS replica consistency, clock drift, multi-layer TTL, long-running requests và lỗi sliding cache. Revocation SLO chung **ít nhất phải xét đường chậm nhất**.

### 8.2. Push event không thay TTL

Consumer có thể offline lúc AS publish. TTL là một safety cap cho positive result nếu không có event, nhưng không bảo đảm revocation visibility gần real-time. Khi event lag vượt ngưỡng policy, RS có thể phải **bypass cache, re-introspect hoặc fail closed**.

### 8.3. Shared deny service và CAP-style trade-off

Trong partition giữa RS ở region B và deny state:

- Nếu **ALLOW từ L1** để duy trì availability, RS có thể chấp nhận token revoked.
- Nếu **DENY/503** khi không truy vấn được state, mất availability nhưng bảo toàn safety.
- Nếu **re-introspect AS authoritative** trên đường thay thế đáng tin, có thể duy trì authorization nếu AS erreichbar, nhưng vẫn phải xét nhất quán AS.

Không thể dựa trên **eventual replication** rồi hứa global immediate deny vô điều kiện.

### 8.4. Gateway-only authorization có thể bị bypass

Gateway có thể introspect và tạo trusted identity context, nhưng backend RS không được tin `X-User-Id`/`X-Scopes` từ Internet. Phải có authenticated gateway→RS channel, header stripping/signing và route/network enforcement. Dù gateway là policy enforcement point, các backend vẫn cần defense-in-depth phù hợp, nhất là internal east-west calls.

## 9. Event fan-out tới nhiều RS: broadcast khác load balancing

Trong Kafka, một **consumer group** phân phối một record tới **một consumer member** trong nhóm đối với partition. Nếu RS-A, RS-B và RS-C đều có local L1 cache nhưng cùng join một consumer group, **không có nghĩa mỗi pod nhận mọi revoke event**.

### 9.1. Hai mô hình hợp lệ

**Mô hình A — mỗi instance/pod có state riêng cần nhận broadcast:**

```text
revocation events
    |     |      |
  RS-A  RS-B   RS-C
  L1-A  L1-B   L1-C
```

Cần một subscription/broadcast mechanism đảm bảo mỗi instance có quyền dùng L1 nhận event hoặc ít nhất luôn consult shared deny trước khi ALLOW.

**Mô hình B — shared authoritative deny lookup:**

```text
revocation events
         |
  Dedicated consumer group
         |
  Shared deny store
       / | \
      RS-A RS-B RS-C (all consult deny)
```

Chỉ một consumer áp event durable vào shared store có thể đủ **nếu mọi RS đọc deny state với consistency phù hợp** và không bypass bằng L1 stale.

### 9.2. Per-service consumer group

Có thể đặt:

```text
orders-invalidation-consumers
billing-invalidation-consumers
inventory-invalidation-consumers
gateway-invalidation-consumers
```

Mỗi group xử lý event record cần cho service, nhưng trong group **cần kiểm tra local-cache semantics**. Không cố tình chia mỗi event chỉ cho một service nếu ba service đều phải invalidate token instance T.

### 9.3. Offset và checkpoint

Consumer nên:

1. Verify event identity/schema/issuer/version.
2. Resolve all affected cache keys/token references.
3. **Durably apply deny marker + evict**.
4. Persist checkpoint/offset phù hợp.
5. Ack record.

Nếu **ack trước apply rồi crash**, event có thể mất khỏi đường xử lý; nếu **apply rồi crash trước ack**, event sẽ lặp lại — consumer phải **idempotent**.

### 9.4. Broker retention gaps

Một RS offline lâu hơn event retention có thể không replay được toàn bộ lịch sử revoke. Khi reconnect:

- Phát hiện checkpoint gap.
- Đánh dấu affected positive cache namespace **UNTRUSTED**.
- Flush/bypass và re-introspect từ AS hoặc đồng bộ trusted snapshot/epoch.
- Chỉ resume cache use khi state đã hòa giải.
- Không coi “broker connected” đồng nghĩa “revocation synchronized”.

## 10. Atomic deny-wins: tránh token hồi sinh

### 10.1. Race phổ biến

```mermaid
sequenceDiagram
    autonumber
    participant R as Billing RS
    participant A as AS
    participant C as Shared Cache
    participant E as Revocation Consumer

    R->>A: Introspect T
    A->>A: Read active=true
    Note over A: Revoke T committed
    E->>C: DEL cached active T
    A-->>R: Old active=true response arrives
    R->>C: SET active T (again)
    Note over C: Revoked T appears active in cache
```

**Evict-only không đủ** khi có in-flight introspections.

### 10.2. Deny overlay

Dùng hai namespaces:

```text
positive:{issuer+resource}:{fingerprint}
deny:{issuer}:{token_ref_or_trusted_fingerprint}
```

Read policy:

```text
if authoritative deny matches token instance:
    DENY
else if positive entry is fresh and matches context:
    use verified metadata
else:
    introspect AS
```

Write policy:

```text
if authoritative deny exists:
    REJECT positive write and authenticated return
else:
    STORE verified active metadata with bounded TTL
```

**Chú ý:** Deny keyed by token reference ở issuer scope có thể bảo vệ mọi RS; positive entries vẫn resource-scoped. Nhưng mapping `raw token -> token_ref` cần có nguồn đáng tin hoặc bên AS cung cấp digest reference.

### 10.3. Check-then-set không atomic

Sai:

```text
if redis.GET(denyKey) == null:
    redis.SET(activeKey, activeResult)
```

Revoke event có thể ghi deny giữa GET và SET. Dùng transaction/CAS/Lua script trên same Redis primary/hash slot, hoặc fencing protocol tương đương.

### 10.4. Mẫu Redis Lua: positive write

```lua
-- KEYS[1] = active key
-- KEYS[2] = deny marker key
-- ARGV[1] = verified, minimal JSON metadata
-- ARGV[2] = positive TTL seconds, validated > 0

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return 0
end

if redis.call("EXISTS", KEYS[2]) == 1 then
    return 0
end

redis.call("SET", KEYS[1], ARGV[1], "EX", ttl)
return 1
```

**Ví dụ atomic trên cùng Redis primary**, không chứng minh cross-region/global consistency. Redis Cluster cần keys của script ở cùng hash slot. Không dùng key chứa raw bearer token hay lưu JSON có PII thừa.

### 10.5. Mẫu Redis Lua: deny và evict

```lua
-- KEYS[1] = active key
-- KEYS[2] = deny key
-- ARGV[1] = trusted state version
-- ARGV[2] = safe deny marker TTL > 0

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid ttl")
end

redis.call("SET", KEYS[2], ARGV[1], "EX", ttl)
redis.call("DEL", KEYS[1])
return 1
```

**Đây là primitive dạy ý tưởng, chưa là script production**: event v41 đến sau v42 không được ghi đè marker v42 và rút TTL; cần atomic version comparison/TTL non-shortening. Một script cho hai keys không tự invalidate L1 của Orders/Inventory, Redis replicas hoặc gateways.

### 10.6. Marker TTL phải đủ dài

Một deny marker biến mất khi token còn có thể active theo AS sẽ tạo nguy cơ token bị chấp nhận trở lại. Marker lifetime cần xét:

- Token `exp` hoặc max possible token lifetime.
- AS replica propagation/consistency.
- Max in-flight introspection request duration.
- Cache TTL ở tất cả RS.
- Token reference reuse semantics.
- Grant/session epoch validity nếu revoke theo nhóm.
- Failover/persistence của deny store.

Không tự đặt deny TTL = positive cache TTL. **Deny có thể cần sống lâu hơn mọi positive entry**.

### 10.7. Event cũ không được rút ngắn marker mới

```text
v42 arrives, marker TTL = 24h
v41 arrives late, marker TTL = 5m

Wrong:
  overwrite deny with v41, EX 300

Right:
  ignore older version, keep newer marker and lifetime
```

Thực thi thứ tự bằng compare-and-set/version, không dựa vào event timestamp của máy khác khi clock lệch.

## 11. Khi shared Redis không phải single source of truth

Nếu mỗi RS có L1 memory cache:

```text
Orders L1: T=active
Billing L1: T=active
Inventory L1: T=active
Redis deny: T=revoked
```

Redis đúng nhưng RS vẫn có thể sai nếu trả cached principal trước khi consult deny. Cần:

- Mỗi request kiểm tra shared deny (nếu consistency/SLO đòi).
- Hoặc broadcast trusted local deny state và giới hạn L1 TTL chặt.
- Hoặc bỏ L1 positive cache ở high-risk routes.
- Hoặc route/gateway fence với chứng cứ backend không bypass.
- Có test multi-pod và failover.

**Không tuyên bố hệ thống linearizable chỉ vì Redis Lua atomic trên một primary.** Network partitions, replication lag, reconnect và L1 tạo những consistency boundaries khác nhau.

## 12. Expiration và TTL của từng RS

### 12.1. Cách tính TTL

Giả sử AS trả `exp`:

\[
TTL_{rs} = \max(0,\ \min(TTL_{rs,\max}, exp-now-skew)).
\]

```text
AS exp remaining:    38 s
Orders max TTL:       5 s   => positive TTL <= 5 s
Billing max TTL:     10 s   => positive TTL <= 10 s
Inventory max TTL:   20 s   => positive TTL <= 20 s
```

Sự khác biệt TTL làm **cửa sổ stale khác nhau**. Khi công bố revoke-to-deny SLO, phải xét đường chậm nhất và event lag.

### 12.2. `exp` optional theo RFC 7662

Nếu AS không trả `exp`, không coi token vô hạn. Có thể không cache positive; hoặc dùng TTL hữu hạn ngắn đã có trong AS–RS contract. Không để một RS tự cache 1 giờ và RS khác 5 giây mà không có shared security requirement.

### 12.3. Không dùng sliding TTL cho `active:true`

Sai:

```text
on every cache hit:
    extend freshness by 10 seconds
```

Token đã revoke nhưng bị sử dụng liên tục có thể không bao giờ hết cache. Freshness nên gắn với **lần introspection thành công**, không phải lần sử dụng gần nhất.

### 12.4. Deny khác cache negative

`active:false` từ introspection có thể được negative-cache theo TTL ngắn, còn **trusted revoke marker** cần lifetime đủ để đảm bảo token không hồi sinh. Không đặt hai trạng thái vào cùng một cache eviction policy thiếu phân biệt.

### 12.5. Không cache AS errors thành token inactive

Nếu AS trả HTTP 401 vì RS secret sai, hoặc HTTP 503 vì AS outage, đó **không phải token revoked**. Không negative-cache “mọi token invalid” và cũng không fail open với `active:true` mặc định. Trả dependency failure theo tested API policy, hoặc dùng fresh cache nếu channel tin cậy và contract cho phép.

## 13. Revocation events có thể mất và bị đảo thứ tự

### 13.1. At-least-once delivery

Kafka/queue có thể gửi lại event sau consumer restart. Processing nên:

- Deduplicate theo event ID/version.
- Idempotent deny transition.
- Không tái cấp quyền trên duplicate.
- Không rút marker TTL.
- Ack/checkpoint sau durable apply.

### 13.2. Ordering per token

Các events cho một token/family nên có key partitioning và version có trật tự. Tuy nhiên, even với partition ordering, AS publisher retries/multi-region replication có thể làm thứ tự quan sát khác nhau. Consumer phải kiểm tra version, không chỉ thứ tự nhận.

### 13.3. Producer spoofing

Nếu bất kỳ HTTP client nào có thể publish `ACCESS_TOKEN_REVOKED`, attacker có thể làm nhiều users bị deny (DoS). Event source phải được authenticate/authorize bằng broker ACL, mTLS/service identity hoặc signed event profile phù hợp. **Không chấp nhận event “restore active” để override deny**.

### 13.4. Gap detection

Nếu RS reconnect nhưng thiếu 500 events vì retention đã hết:

```text
local offset: 10000
earliest broker offset: 10500

=> 500 events may be missing
=> do not trust positive cache namespace
```

Cần flush/bypass hoặc apply authoritative snapshot/epoch, sau đó mới mở lại fast-path cache. Không coi healthy TCP connection là proof “đã đồng bộ”.

### 13.5. Event-based invalidation có thể là tiêu chuẩn nội bộ

**RFC 7009 không bắt buộc Kafka/Redis invalidation events**. Nếu AS không có cơ chế publish, RS phải dùng online introspection/short TTL với SLO đã nêu, hoặc AS team bổ sung extension contract có kiểm toán. Đừng viết client Kafka vào bài rồi giả định vendor AS sẽ phát event cùng schema.

## 14. Đồng bộ AS state cũng có thể trễ

Một lỗi ít thấy: AS có nhiều introspection replicas. Sau revoke commit vào primary, một replica khác vẫn trả `active:true` vì replication lag.

```mermaid
sequenceDiagram
    autonumber
    participant OP as Operator
    participant AP as AS Primary
    participant AR as AS Read Replica
    participant RS as Resource Server

    OP->>AP: Revoke token T
    AP->>AP: Commit T inactive
    AP-->>RS: Trusted revoke event (if available)
    RS->>AR: Introspect T after invalidate
    AR-->>RS: Stale active=true
    Note over RS: Deny overlay must prevent resurrection
```

### 14.1. AS đồng bộ không được chỉ là cache vấn đề RS

Yêu cầu:

- AS introspection consistency contract sau revoke.
- Authoritative marker được RS ưu tiên trước stale AS response.
- AS replication lag metrics.
- Read-your-writes hoặc strong-read option khi cần.
- Không chuyển sang AS replica “trả active” chỉ vì primary báo inactive.

**“Fresh HTTP call” không luôn là “fresh authoritative state”** nếu AS đọc từ eventually consistent replicas.

### 14.2. Multi-AS / multi-issuer

Có thể một RS tin nhiều issuers (ví dụ theo tenant). Không gộp token states từ AS-A và AS-B:

```text
AS-A: token_ref=123, issuer=A, state=REVOKED
AS-B: token_ref=123, issuer=B, state=ACTIVE
```

Khóa revocation phải có **trusted issuer namespace**. Một event từ A không tự revoke token B. Không chọn introspection URI theo `X-Issuer-Url`/token prefix do client tự khai; có thể gây SSRF/token leakage.

## 15. Đồng bộ toàn bộ đường truy cập: gateway, sidecars và east-west

Một gateway có thể xác thực Bearer token rồi forward identity. Nhưng:

- Gateway cache có thể stale.
- Một nội bộ service có thể gọi Billing trực tiếp, bypass gateway.
- Một sidecar có thể có auth cache riêng.
- Một GraphQL aggregator có thể giữ session context.
- Một BFF có access token trong server-side session.
- Một request đã có `Authentication` có thể chạy tiếp.

### 15.1. Danh sách enforcement points

```text
Public client -> API Gateway
                  -> Orders
                  -> Billing
                  -> Inventory

Internal worker -> Billing directly
Orders service -> Inventory with exchanged token
BFF -> Orders with opaque AT
```

**Revocation synchronization phải bao trùm những đường thực sự chấp nhận access token**, không chỉ public ingress.

### 15.2. Trust forwarded headers

Nếu gateway gửi `X-Authenticated-Subject`/`X-Token-Scopes`, backend chỉ tin thông tin này khi:

- Gateway có danh tính xác thực và đường truyền bảo vệ.
- Các headers từ client bị strip.
- Backend chỉ nhận từ trusted gateway/network principals.
- Header/session context có freshness/revocation contract.
- No direct bypass path hoặc backend tự verify token.
- Test spoofing và cache invalidation.

Không để một client gửi `X-User-Id: admin` rồi bỏ qua introspection tại Billing.

### 15.3. Domain authorization vẫn cần kiểm tra

`orders.read` chỉ là quyền gọi API thao tác đọc; domain cần kiểm tra order/tenant owner. Revocation synchronization không thay thế cập nhật ACL/role/tenant membership, vốn có state owner và cache invalidation riêng.

## 16. Một đề xuất trạng thái thống nhất

Đối với **một token instance T** trong **một issuer**:

```text
UNKNOWN       chưa có dữ liệu xác minh đủ mới
CACHED_ACTIVE có verified positive metadata còn TTL
DENIED        trusted revocation marker/epoch applies

UNKNOWN -> CACHED_ACTIVE  on active=true trusted introspection
UNKNOWN -> DENIED         on trusted revoke state
CACHED_ACTIVE -> UNKNOWN  on TTL expiry
CACHED_ACTIVE -> DENIED   on trusted revoke state
DENIED -> DENIED          on old active response, duplicate event
```

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> CACHED_ACTIVE: verified introspection active true
    UNKNOWN --> DENIED: authoritative revoke
    CACHED_ACTIVE --> UNKNOWN: positive TTL expired
    CACHED_ACTIVE --> DENIED: authoritative revoke
    DENIED --> DENIED: duplicate revoke or stale active response
```

### 16.1. Deny-wins invariant

\[
\text{AuthoritativeDenial}(T)
\Rightarrow
\neg \text{AllowByAnyPreviouslyCachedState}(T).
\]

Đây là **invariant mục tiêu** trong consistency boundary đã chọn, không phải thứ tự toàn cục tự động của distributed systems. Nếu region B chưa thấy denial, cần policy khi propagation lag/partition xảy ra.

### 16.2. Terminal revoke và token reuse

Không nên tái sử dụng opaque token string hoặc token reference cho một token instance mới. Nếu AS làm điều đó, deny marker cũ có thể chặn token mới hoặc token state bị nhầm; cần token generation/version trong identity. Tốt nhất **token IDs unique và không tái sử dụng**.

### 16.3. Separate clocks

Dùng `committed_at` cho audit/SLO với đồng hồ đồng bộ; dùng monotonic elapsed time để tính local TTL. Không so timestamp từ máy khác làm ordering quyết định bảo mật nếu có authoritative version.

---

## 17. Spring Security Resource Server: ai chịu trách nhiệm?

Một Spring Resource Server có thể dùng introspection tự động:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Ví dụ trên là cho **Orders RS**. Billing và Inventory nên dùng **resource identity/credential của chúng**, với AS policy và expected audience riêng. Không copy một credential admin có quyền introspect mọi token sang tất cả microservices chỉ để tiện cấu hình.

Các thành phần cần phân biệt:

- `BearerTokenResolver` đọc token từ request.
- `BearerTokenAuthenticationFilter` (Servlet) hoặc reactive Bearer authentication flow kích hoạt xác thực.
- `OpaqueTokenIntrospector` / `ReactiveOpaqueTokenIntrospector` xác minh token, trực tiếp hoặc qua delegate+cache.
- `OAuth2AuthenticatedPrincipal` và `Authentication.getAuthorities()` chứa metadata/authorities đã được ánh xạ.
- URL/method authorization kiểm tra `SCOPE_*` theo route.
- Domain service kiểm tra principal có quyền trên object/tenant.
- Revocation consumer/deny store là **control-plane dependency**, không phải thay thế introspection delegate.

### 17.1. Config cho nhiều service

Mỗi RS có một expected audience:

```yaml
# Orders service: custom properties (ứng dụng phải tự bind/validate)
app:
  security:
    expected-issuer: auth-primary
    expected-audience: https://api.orders.example
    revocation:
      positive-max-ttl: 10s
      max-event-lag: 3s
      fail-closed-on-event-gap: true
```

```yaml
# Billing service: một deployment khác
app:
  security:
    expected-issuer: auth-primary
    expected-audience: https://api.billing.example
    revocation:
      positive-max-ttl: 3s
      max-event-lag: 1s
      fail-closed-on-event-gap: true
```

Đây là **schema nội bộ minh họa**, không phải các Spring Boot properties tự có hiệu lực. Các TTL/lag chỉ giả định để thể hiện Billing có security requirement chặt hơn; không phải con số chuẩn. Production phải có `@ConfigurationProperties`, validation, metric, AS contract, rollback strategy và integration tests.

### 17.2. Spring Security filter chain

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurity {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector revocationAwareIntrospector
    ) throws Exception {

        return http
            // Minh họa API Bearer stateless.
            // Browser-cookie/session apps cần CSRF assessment riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(revocationAwareIntrospector)
                )
            )
            .build();
    }
}
```

**`SCOPE_orders.read` là authorization gate sau token validation**. Spring có thể ánh xạ OAuth scope `orders.read` thành authority này. Nhưng **hasAuthority không tự bảo đảm audience đã được check**, nhất là khi custom introspector chỉ kiểm tra `active`.

### 17.3. Vai trò của custom introspector

Một revocation-aware wrapper phải:

1. Xác định trusted issuer/resource context cho request.
2. Tạo key phân biệt đúng token instance.
3. Kiểm tra trusted deny state trước cache positive.
4. Chỉ sử dụng positive cache còn TTL, đúng context và không bị deny.
5. Khi miss, gọi AS theo RFC 7662 với caller credential hợp lệ.
6. Kiểm tra `active` boolean, expected audience, expiry và metadata contract.
7. Chỉ ghi positive nếu **không có concurrent revoke** (atomic conditional write).
8. Không trả principal từ late active response nếu authoritative deny đã tới.
9. Không tạo principal giả khi AS/cache lỗi.
10. Giữ sender proof và domain authorization ở các tầng kiểm tra thích hợp.

Nếu RS gọi AS trực tiếp trên mọi request, có thể không cần positive cache, nhưng **event deny overlay** vẫn hữu ích khi AS introspection replicas có lag hoặc để đáp ứng SLO sau revoke.

## 18. Java: mô hình revocation-aware introspection

### 18.1. Cache abstraction

```java
package example.shared.security;

import java.time.Duration;
import java.util.Optional;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public record TokenCacheKey(
    String trustedIssuer,
    String resourceId,
    String callerId,
    String hmacTokenFingerprint
) {}

public interface RevocationAwareCache {

    /**
     * Return a fresh verified positive entry only when
     * authoritative deny does not apply.
     */
    Optional<OAuth2AuthenticatedPrincipal> findAllowed(
        TokenCacheKey key
    );

    /**
     * Return true if a trusted deny marker/token-family epoch
     * applies to the token. Fail closed when read cannot be
     * trusted under the chosen security consistency model.
     */
    boolean isDenied(
        TokenCacheKey key,
        Optional<String> verifiedTokenRef
    );

    /**
     * Atomically register token reference and store positive
     * metadata only if no token-ref/fingerprint/family deny
     * applies. Return false if the write is fenced by revoke.
     */
    boolean putIfAllowed(
        TokenCacheKey key,
        String verifiedTokenRef,
        OAuth2AuthenticatedPrincipal principal,
        Duration ttl
    );
}
```

Đây là **hợp đồng được ứng dụng tự định nghĩa**. `findAllowed` không được chỉ đọc L1 memory stale khi shared deny marker mới đã tồn tại. `putIfAllowed` phải **atomic** so với trusted consumer xử lý revoke trong consistency boundary tương ứng.

### 18.2. Wrapper Spring Servlet

```java
package example.shared.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CoordinatedRevocationIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final RevocationAwareCache cache;
    private final TrustedTokenKeyFactory keyFactory;
    private final ResourceMetadataValidator metadataValidator;
    private final PositiveTtlCalculator ttlCalculator;

    public CoordinatedRevocationIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            RevocationAwareCache cache,
            TrustedTokenKeyFactory keyFactory,
            ResourceMetadataValidator metadataValidator,
            PositiveTtlCalculator ttlCalculator
    ) {
        this.trustedDelegate = trustedDelegate;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.metadataValidator = metadataValidator;
        this.ttlCalculator = ttlCalculator;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        TokenCacheKey key = keyFactory.createKey(token);

        // findAllowed must enforce fresh TTL and the deny state.
        Optional<OAuth2AuthenticatedPrincipal> hit =
                cache.findAllowed(key);
        if (hit.isPresent()) {
            return hit.get();
        }

        if (cache.isDenied(key, Optional.empty())) {
            throw invalidToken();
        }

        // Trusted delegate performs the RFC 7662 call and active check.
        OAuth2AuthenticatedPrincipal verified =
                trustedDelegate.introspect(token);

        // Require aud/exp/profile/issuer as this RS defines them.
        metadataValidator.validate(verified);

        // Token reference comes from TRUSTED metadata, not raw token.
        String tokenRef = metadataValidator.tokenReference(verified);
        Duration ttl = ttlCalculator.positiveTtl(verified);

        if (ttl.isPositive()) {
            boolean inserted = cache.putIfAllowed(
                key, tokenRef, verified, ttl
            );
            if (!inserted) {
                throw invalidToken();
            }
        }

        // Defense in depth; not a substitute for commit-time fences.
        if (cache.isDenied(key, Optional.of(tokenRef))) {
            throw invalidToken();
        }

        return verified;
    }

    private static BadOpaqueTokenException invalidToken() {
        return new BadOpaqueTokenException(
            "Access token is not valid for this resource"
        );
    }
}
```

**Chú thích bắt buộc cho ví dụ:**

- `TrustedTokenKeyFactory`, `ResourceMetadataValidator` và `PositiveTtlCalculator` là **interfaces/classes giả định của ứng dụng**, chưa được định nghĩa trong snippet; code này dạy **integration contract**, không phải source file có thể copy chạy độc lập.
- `metadataValidator.tokenReference` đòi AS **cung cấp một token reference đáng tin** trong introspection metadata theo extension contract. **RFC 7662 không bắt buộc trường token ID có tên `token_ref`**. Nếu AS không cung cấp, phải chọn thiết kế correlation khác, không tự lấy `sub`/raw token prefix thay.
- `cache.findAllowed` và `cache.putIfAllowed` phải phối hợp với **shared deny/tombstone** khi event tới trước mapping.
- `putIfAllowed` không chỉ `SET key`; cần atomic deny-wins/fencing, xử lý duplicate/reorder và TTL.
- `ttl.isPositive()` đòi runtime Java hỗ trợ (Java 17+ ở đây).
- Khi `ttl=0`, code không positive-cache; final deny check vẫn chạy nhưng **không loại bỏ race tại business commit**.
- Nếu cache store/AS không xác minh được trạng thái, không trả cached principal hết hạn hoặc fabricated `active:true`.
- Principal phải được coi là immutable/defensive-copied nếu cache chia sẻ giữa requests.
- Domain-level ACL, DPoP/mTLS proof và method security là các bước riêng.

### 18.3. Đừng xóa và ghi lại như hai thao tác độc lập

Sai:

```java
// PHẢN VÍ DỤ:
if (!redis.hasKey(denyKey)) {
    redis.opsForValue().set(positiveKey, verified);
}
```

Đây là check-then-act race. Cần Redis Lua/CAS/transaction hoặc storage có atomic state transitions, và nếu có local caches phải có invalidation/fence ở đó.

### 18.4. Không tạo bean circular

Sai:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new CoordinatedRevocationIntrospector(
        introspector, cache, keyFactory, validator, ttlCalculator
    );
}
```

Nên tạo **trusted delegate** riêng (bằng configuration/factory theo Spring Security version đang dùng) rồi tạo wrapper với qualifier rõ. Cấu hình một filter chain tương ứng; không vô ý cho một route đi qua một chain không có revocation-aware introspector.

### 18.5. Security status mapping

Các kết quả:

| Kết quả | Hành vi xác thực/authorization |
| --- | --- |
| AS `active:false` | Token invalid, thường 401 `invalid_token` |
| Token active, thiếu scope | Thường 403 `insufficient_scope` |
| Token active, sai audience | Từ chối token theo policy resource |
| Trusted deny marker | Từ chối token dù cached active |
| AS HTTP 401 vì caller credential sai | Không cấp principal; sửa AS credential |
| AS 503/timeouts, fresh cache không đủ | Fail closed; có thể trả 503 theo custom handler |
| Event channel lag vượt threshold | Bypass cache/revalidate hoặc fail closed |
| Domain owner/tenant không hợp lệ | 403/404 theo object authorization policy |

Không giả định một custom exception trong introspector **tự động** biến thành HTTP 503. Cần exception mapping/filter chain tests của Spring version đang dùng. **Không gửi raw token, Basic caller secret, full metadata PII** ra lỗi HTTP hoặc logs.

## 19. WebFlux: điều phối bất đồng bộ không có nghĩa eventual auth

Reactive WebFlux dùng:

```java
org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector
```

và `SecurityWebFilterChain`.

### 19.1. Flow reactive minh họa

```text
Mono.defer(() -> cache.findFreshAndDeniedAware(key))
    .switchIfEmpty(
        trustedReactiveDelegate.introspect(rawToken)
            .flatMap(principal -> validate(principal)
                .then(cache.atomicPutIfNoDeny(key, principal))
                .flatMap(success -> success
                    ? Mono.just(principal)
                    : Mono.error(INVALID_TOKEN)))
    )
    .flatMap(principal -> authoritativeDenyGateCheck(key)
        .thenReturn(principal))
```

Đây chỉ là **pseudocode**. Lưu ý `switchIfEmpty` có thể lazy-evaluate publisher nhưng phải cẩn thận với method side effects lúc tạo; dùng `Mono.defer` ở những chỗ cần lazy evaluation. Hơn nữa **reactive composition không tự đảm bảo atomicity** giữa Redis, AS và broker.

### 19.2. Không `block()` trên event loop

```java
// PHẢN VÍ DỤ:
OAuth2AuthenticatedPrincipal p =
    reactiveDelegate.introspect(token).block();
```

Nếu chạy trên Netty event loop, blocking sẽ làm giảm throughput và đe dọa khả năng xử lý event/timeout. Dùng reactive Redis/WebClient và bounded concurrency.

### 19.3. Không cache error `Mono` vô hạn

Một `Mono.cache()` có thể cache terminal error/success theo operator. Không lưu AS `503` như permanent invalidation hoặc `active:true` qua `exp`. Phải có policy riêng cho positive, negative, transient error và trusted deny events.

### 19.4. Cancellation của HTTP request khác consumer durable delivery

Nếu client ngắt kết nối giữa introspection, request có thể bị cancel. Nhưng một revocation consumer đang xử lý event **không được bị hủy chỉ vì HTTP client disconnect**; event bus consumer có lifecycle/checkpoint riêng.

## 20. Coordination khi revoke theo grant/family

Một AS có thể cấp các token:

```text
Grant G-7
  |-- RT-1
  |-- AT-orders-1 (aud=Orders)
  |-- AT-billing-1 (aud=Billing)
  |-- AT-inventory-1 (aud=Inventory)
  |-- AT-orders-2 (issued after refresh)
```

Nếu doanh nghiệp muốn revoke **grant G-7**, có hai cách kiến trúc:

### 20.1. Fan-out token instances

AS biết token instances và phát events:

```text
ACCESS_TOKEN_REVOKED AT-orders-1
ACCESS_TOKEN_REVOKED AT-billing-1
ACCESS_TOKEN_REVOKED AT-inventory-1
ACCESS_TOKEN_REVOKED AT-orders-2
```

Lợi thế: RS invalidate chính xác từng token. Khó khăn: AS phải có complete inventory và tránh **refresh/exchange race** sinh token mới sau snapshot nhưng trước commit.

### 20.2. Grant generation fence

Token metadata kèm trusted `grant_ref`/`grant_generation`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "grant_ref": "G-7",
  "grant_generation": 4
}
```

AS commit new authoritative generation:

```text
G-7 generation = 5
All tokens with generation <= 4 are no longer accepted.
```

RS cần biết generation 5 từ **trusted source**, không lấy từ caller header, và dùng đúng comparability scope. Đây là **extension design** chứ **không phải các claim chuẩn bắt buộc của RFC 7662**. Event/generation cache cũng phải có freshness/partition policy.

### 20.3. Không suy cascade từ token exchange

Một token exchange tạo AT mới cho Inventory có thể có linkage được AS quản lý. Nhưng không tự suy `T_orders` revoke thì `T_inventory` chắc chắn revoked. Nếu cần cascade, AS phải có policy và event/epoch contract rõ cho delegation chain. Test request đã lấy AT mới ngay trước revoke.

### 20.4. RT bị thu hồi nhưng AT vẫn active

```text
revoke(refresh_token)
   !implies every existing access_token is inactive
```

Cách AS thực thi tùy implementation. Hãy test AS introspection cho **từng AT đã phát hành** và điều kiện revoke-family theo product contract.

## 21. Multi-region, network partitions và failover

### 21.1. Hai region nhìn trạng thái khác nhau

```mermaid
flowchart TB
    AS["AS authoritative state<br/>T=REVOKED"]
    AS --> BUS["Revoke event stream"]
    BUS --> R1["Region A<br/>event received<br/>T=DENIED"]
    BUS -. "partition / lag" .-> R2["Region B<br/>event delayed<br/>T=CACHED_ACTIVE"]
    R1 --> API1["Orders A / Billing A"]
    R2 --> API2["Orders B / Billing B"]
```

Nếu Region B vẫn phục vụ cached active khi event channel đã untrusted, revoke-to-deny SLO có thể bị vi phạm.

### 21.2. Graceful degradation theo mức rủi ro

Một policy cụ thể có thể:

- **Low risk read:** TTL thật ngắn và AS revalidation khi consumer lag vượt threshold.
- **Sensitive financial write:** shared authoritative deny check/commit fence hoặc fail closed nếu không thể xác minh.
- **Public endpoint:** không cần token; không bị ảnh hưởng bởi auth cache outage.
- **Internal service-to-service:** token client credentials đúng aud/scope và revocation policy riêng.
- **Emergency incident:** coarse invalidate namespace/disable affected tokens hoặc API operations theo runbook.

Tránh hardcode một fallback “allow read on outage” không được security-reviewed: thông tin read có thể là PII/financial sensitive.

### 21.3. Redis replication không bảo đảm tức thì

Redis Lua atomic trên primary không đồng nghĩa mọi replica trong region khác đều thấy deny marker ngay. Nếu RS đọc từ stale replica hoặc L1, có thể chấp nhận revoked token. Cần chọn read consistency/replication architecture theo SLO, test failover và không dựa vào asynchronous replica để đưa quyết định cần strong consistency.

### 21.4. Failover tới region mới

Khi traffic chuyển từ Region A sang B sau outage, Region B có thể còn L1 active stale hoặc consumer offset lag. Trước khi mở auth cache fast path, kiểm tra:

1. Consumer cursor đã bắt kịp và không gap?
2. Deny state đã được replicate/replayed durable?
3. Fingerprint key version có tương thích?
4. Cache positive entries được tạo từ AS state cũ có cần flush?
5. AS introspection endpoint của region B có đang đọc stale replica?
6. Cross-region request routing có làm alternate authorization bypass?

### 21.5. Mục tiêu zero stale access có giá

Nếu yêu cầu là **không ALLOW sau AS authoritative revoke commit ở bất kỳ region nào**, mỗi authorization point cần một **synchronized/linearizable barrier** hoặc một protocol tương đương. Khi partition, có thể phải deny/503 thay vì tiếp tục offline. Async event + TTL **không thể tự tạo bảo đảm này**.

## 22. Sender-constrained tokens vẫn cần kiểm tra ở từng RS

**DPoP (RFC 9449)** và **mTLS certificate-bound token (RFC 8705)** có thể làm giảm rủi ro bearer token replay khi bị lộ, nhưng **không thay revocation**.

### 22.1. DPoP

AS có thể trả:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

Orders, Billing, Inventory (khi token phù hợp resource) phải xác minh proof của **request holder→RS**: chữ ký, JWK thumbprint, `htm`, `htu`, `ath`, `iat`/`jti` và nonce khi required. **Introspection/cache `active:true` không thay proof**.

Một token bị revoke phải bị deny dù holder có đúng private key. **Proof đúng + token revoked = DENY**.

### 22.2. mTLS

Với `cnf["x5t#S256"]`, mỗi RS xác minh certificate của client inbound đã được TLS layer chứng thực và so SHA-256 DER thumbprint. Certificate RS dùng outbound gọi AS khác certificate client inbound. Nếu TLS terminate ở gateway, verified cert context phải đi qua authenticated trust boundary; không tin header Internet tự khai.

### 22.3. Không downgrade vì consumer lỗi

Không được nói “event bus không hoạt động nên chấp nhận sender-constrained token như Bearer, miễn scope đúng”. Đây là sự giảm bảo mật. Khi thiếu proof/cert hoặc không biết trạng thái token theo required freshness, deny.

## 23. AS outage, broker outage, Redis outage: chính sách quyết định

| Trạng thái | Rủi ro | Quyết định an toàn |
| --- | --- | --- |
| AS healthy, broker healthy, cached active fresh | Bình thường | Reuse cache đúng aud/scope/deny |
| AS healthy, broker lag vượt SLO | Cached active có thể bỏ lỡ revoke | Bypass cache/re-introspect AS hoặc fail closed |
| AS outage, broker healthy, cached active fresh | Không thể revalidate online | Chỉ dùng cache nếu đã được policy phê duyệt và deny channel đáng tin |
| AS outage, broker healthy, cache expired | Không có bằng chứng active mới | Fail closed/dependency error |
| AS healthy, Redis deny store outage | Unknown revocations | Re-introspect authoritative AS/stronger gate hoặc fail closed |
| AS outage + Redis deny store outage | Không có trusted auth decision | Fail closed |
| Broker outage + AS outage | Event freshness không chắc | Không ALLOW stale cache vượt policy |
| Redis primary failover mất recent deny marker | Token có thể reappear | Namespace untrusted; replay/flush |
| AS HTTP 401 do RS caller secret sai | Caller auth error | Không gắn mọi tokens là revoked |
| AS HTTP 200 active:false | Token inactive | DENY; không retry để đổi kết luận |
| AS HTTP 200 active:true nhưng aud sai | Cross-resource token misuse | DENY |
| Event “revoke” giả mạo | False deny/DoS | Reject, monitor/security incident |

### 23.1. Fail closed không có nghĩa trả 401 trong mọi sự cố

**Token inactive** thường là `401 invalid_token`; **token active thiếu scope** có thể `403 insufficient_scope`. **AS unavailable** là dependency failure và có thể trả `503` thông qua handler thích hợp đã test, nhưng **tuyệt đối không cấp Authentication không có chứng cứ**.

### 23.2. Retry có giới hạn

Khi RS re-introspect vì cache invalidation, một đợt revoke diện rộng có thể gây cache stampede. Sử dụng:

- Connection pool và concurrency cap.
- Token-specific single-flight.
- Bounded retry chỉ cho transient 429/5xx/network errors.
- Exponential backoff và jitter.
- Global retry budget.
- Circuit breaker dựa dependency failure (không count `active:false`).
- Total request deadline.
- Không gửi raw token trong query/logs.

**Không retry `active:false` hoặc AS 401 caller auth**. Không để service mesh và WebClient retry chồng nhau.

## 24. Quan sát được mức đồng bộ thực sự

### 24.1. Metrics theo service/region

| Metric | Câu hỏi |
| --- | --- |
| `revocations_committed_total` | AS đã commit bao nhiêu revocations? |
| `revocation_events_published_total` | Outbox đã publish đủ? |
| `revocation_events_received_total` | Mỗi consumer group đã nhận? |
| `revocation_events_applied_total` | State đã **durably** applied? |
| `revocation_consumer_lag_seconds` | Độ trễ consumer theo partition? |
| `revocation_consumer_offset_gap` | Có mất sự kiện sau retention/restart? |
| `introspection_cache_positive_ttl_seconds` | TTL đúng hạn/token exp? |
| `introspection_stale_write_blocked_total` | Late active writes bị chặn? |
| `introspection_deny_marker_count` | Deny state đang giữ? |
| `revocation_reconciliation_total` | Bao nhiêu lần flush/bypass vì gap? |
| `revoke_to_deny_latency_seconds` | Thời gian stable deny trên từng RS? |
| `revoke_to_deny_violations_total` | Có token revoke rồi bị allow? |
| `introspection_dependency_failures_total` | AS 401/403/5xx/timeout, tách categories? |
| `auth_fail_closed_total` | Availability trade-off khi thiếu trusted state? |

**Cache hit ratio** không đủ để đo correctness. “Orders đã apply event” không chứng minh Billing cũng apply.

### 24.2. Cross-service correlation

Một synthetic audit record:

```json
{
  "revokeEventId": "evt-6f9a",
  "issuerAlias": "auth-primary",
  "tokenReferenceAlias": "tokref-72931",
  "asCommittedAt": "2030-01-01T10:00:00Z",
  "service": "billing",
  "region": "region-b",
  "consumerPartition": 8,
  "consumerOffset": 10240,
  "appliedAt": "2030-01-01T10:00:01Z",
  "result": "DENIED",
  "rawAccessToken": "REDACTED"
}
```

`tokenReferenceAlias` chỉ nên được lưu nếu không phải bearer secret và theo retention/access policy. Không dùng raw token hoặc email/`sub` làm Prometheus label; key fingerprint cũng có thể gây high cardinality và cần bảo vệ.

### 24.3. Đo “stable deny” chứ không chỉ “first deny”

Test orchestrator:

```text
1. AS issues synthetic access token(s) under test grant.
2. Verify token works in all intended RS routes/regions.
3. AS commits revoke, record commit point.
4. Probe each authorized access path repeatedly.
5. Record first deny, and detect any later ALLOW.
6. Compute max/p95/p99 commit-to-stable-deny latency.
7. Compare against documented security SLO.
```

Một region có first deny sớm nhưng sau đó re-ALLOW do late active cache write là **thất bại**, không phải thành công.

### 24.4. AS và RS clocks

Nếu AS và RS đồng hồ lệch, tính thời gian từ raw timestamps có thể sai hoặc âm. Dùng synchronized clocks/centralized capture và monotonic local durations khi thích hợp. **Authoritative state version** đáng tin hơn so wall-clock arrival order cho deny-wins.

## 25. Runbook: một RS vẫn chấp nhận token bị revoke

Khi phát hiện Orders đã deny nhưng Billing vẫn ALLOW:

1. **Xác nhận token instance** và revoke scope thực tế: AT, RT, grant, family hay BFF session.
2. **Xác nhận AS authoritative state** đã commit token inactive.
3. **Xác nhận Billing introspection caller** dùng đúng AS/tenant/issuer và không đọc stale AS replica.
4. **Xác nhận token's audience** có thật sự dành cho Billing không; nếu không, đây còn là audience validation bug.
5. **Xác nhận cache positive TTL/exp** của Billing, kể cả L1/L2/gateway.
6. **Xác nhận event producer/outbox** đã publish theo AS commit.
7. **Xác nhận Billing consumer group/partition offset** có sự kiện đó.
8. **Kiểm tra event schema/version và mapping tokenRef → cache keys**.
9. **Kiểm tra deny marker** của Billing: có tồn tại, TTL đủ dài, có bị old event overwrite không?
10. **Kiểm tra race**: một `active:true` response đến sau revoke có ghi lại cache không?
11. **Kiểm tra Billing direct internal path** có bypass gateway/chain không.
12. **Kiểm tra multi-region**: region B có bị partition hoặc đọc stale Redis replica không?
13. **Kiểm tra app-local L1** có bỏ qua shared deny store không.
14. **Khoanh vùng ngay** nếu rủi ro cao: disable affected route, coarse flush namespace, online AS revalidation hoặc fail closed theo playbook.
15. **Xác minh deny ổn định** bằng synthetic probes trên từng replica/route/region.
16. **Ghi root cause/evidence** bằng safe IDs, không lưu token/Basic secrets.

### 25.1. Khi AS revoke nhưng không phát event

Có thể outbox publish lỗi hoặc AS không có event capability. Nếu không khôi phục được logs, mark affected cache namespace untrusted; flush/bypass, re-introspect hoặc fail closed. Không giả định network retries tự bù được một event đã mất.

### 25.2. Khi events tới Orders nhưng Billing không tới

Kiểm tra consumer group subscription/topic ACL, partition assignment, schema rejection, dead-letter queue, offset lag và consumer liveness. **Đừng copy raw bearer token vào broker để “dễ debug”**.

### 25.3. Khi Redis deny marker có nhưng Billing vẫn 200

Nguyên nhân có thể L1 bypass, wrong cache key, stale replica, incorrect filter chain, caller đã qua auth trước revoke, hoặc alternate cookie/session authentication. Cần xác định request path và state ở thời điểm authorization.

### 25.4. Khi revoke hàng loạt làm AS overload

Đợt cache flush có thể tạo nhiều cache misses. Kết hợp single-flight, concurrency cap, rate limit, bounded retry, circuit breaker và priority processing. Không phục hồi availability bằng `ALLOW expired positive cache` trái security SLO.

### 25.5. Khi revoke grant nhưng Inventory token vẫn hoạt động

Xác minh token exchange/AT family linkage và AS grant revoke contract. Nếu AS không có cascade, cần revoke từng token hoặc epoch fencing. Không chỉ thêm event `GRANT_REVOKED` nếu Inventory không có metadata đáng tin để liên hệ token với grant.

## 26. Bài thực hành end-to-end: Orders, Billing và Inventory

Môi trường giả định:

```text
AS:        https://auth.example
Orders:    https://api.orders.example
Billing:   https://api.billing.example
Inventory: https://api.inventory.example

Introspection:
  RFC 7662, caller identity riêng theo RS

Revocation:
  RFC 7009, AS commits inactive state
  Optional trusted event bus + token_ref

Caches:
  Gateway optional auth cache
  Orders L1/L2
  Billing L2
  Inventory L1
```

### Bài 1 — Nhận đúng token đa audience

AS tạo synthetic T có `aud=[Orders,Billing]` và scopes `orders.read billing.read`. Orders chấp nhận GET Orders và Billing chấp nhận GET Billing theo đúng domain ACL; Inventory phải từ chối vì audience không chứa Inventory.

### Bài 2 — Introspection metadata không được chia sẻ bừa

Orders và Billing có RS caller credentials khác. Mock AS cho thấy metadata/entitlements khác nhau theo caller. Verify positive cache key tách caller/resource, không dùng principal Orders ở Billing.

### Bài 3 — TTL-only baseline

Orders TTL 5s, Billing TTL 20s. Revoke T tại AS ngay sau cache warm. Kiểm tra stale window thực, document limits và xác định vì sao chưa thể bảo đảm near-real-time.

### Bài 4 — Trusted fan-out

AS phát event `ACCESS_TOKEN_REVOKED` chứa trusted token_ref và version. Orders/Billing consumers đều apply deny/evict. Test không chỉ một Kafka consumer nhận event trong khi service kia bỏ qua.

### Bài 5 — Race late active response

AS mock giữ `active:true` response của Billing. Sau revoke event và marker, release old response. Verify atomic conditional cache write từ chối và request mới vẫn DENY.

### Bài 6 — Event tới trước mapping

Revoke token_ref khi Orders chưa từng cache token T nhưng có introspection request đang chờ. Sau response, mapping được tạo. Kiểm tra tombstone/epoch ngăn active state hồi sinh.

### Bài 7 — Consumer restart

Dừng Billing consumer, publish nhiều events, restart và replay từ durable offset. Check ack after apply, duplicate idempotency, event version và no missing events.

### Bài 8 — Broker retention gap

Cho Billing offline quá retention để tạo gap trong test fixture. Cache namespace phải untrusted, RS bypass/re-introspect hoặc fail closed, không giữ active cache cũ.

### Bài 9 — Region B mất event channel

Mock network partition giữa Region B và bus. Sau max lag, Region B không được tiếp tục dùng stale L1 theo policy. Đo availability trade-off.

### Bài 10 — AS stale read replica

AS primary commit revoke nhưng read replica tạm trả active. Event deny marker phải thắng old response; nếu không có marker, mô tả risk và chọn AS stronger read contract.

### Bài 11 — Logout/refresh race

Tạo AT1, RT, AT2 được mint gần lúc logout. Test AS revoke-family semantics; nếu AT2 vẫn active, chứng minh “logout all” chưa đạt và cần family epoch/token inventory.

### Bài 12 — Token exchange

Orders đổi token để gọi Inventory. Revoke token gốc; kiểm tra exchanged token còn active hay không theo AS policy, không giả định cascade.

### Bài 13 — Sender proof

DPoP-bound token vẫn có active cache entry nhưng thiếu DPoP proof; mọi RS liên quan phải từ chối. Token revoke + DPoP proof đúng vẫn phải bị deny.

### Bài 14 — High-risk commit boundary

Cho Billing pass Authentication rồi AS revoke trước lúc ghi giao dịch. Nếu requirement yêu cầu không commit sau revoke, tích hợp commit-time fence vào transaction theo thiết kế domain; ghi rõ consistency limits.

### Bài 15 — SLO report

Orchestrator đo stable deny trên Gateway, Orders, Billing, Inventory ở từng region, bao gồm không re-ALLOW sau deny, event lag, cursor state, L1/L2 và AS errors.

## 27. Ma trận kiểm thử đồng bộ revocation

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Revoke một AT T đúng instance | AS commit state inactive |
| 02 | RFC 7009 HTTP 200 | Không suy mọi RS đã purge |
| 03 | RFC 7662 200 + `active:false` | Không tạo authenticated principal |
| 04 | RFC 7662 200 + `active:true` nhưng wrong audience | RS deny |
| 05 | RFC 7662 `active:"true"` | Schema reject |
| 06 | Orders token có `orders.read` | Orders gate pass nếu đúng aud/domain |
| 07 | Billing token chỉ có `orders.read` | Billing deny |
| 08 | Token multi-audience Orders/Billing | Cả hai scope policy riêng |
| 09 | Token audience Inventory bị trình ở Billing | Exact audience deny |
| 10 | Revoke multi-audience token | Mọi RS có cache T đều invalidate |
| 11 | Hai tokens cùng `sub` khác audiences | Cache entries không trộn |
| 12 | Revoke AT Orders không thuộc AT Billing | Không suy token Billing revoked |
| 13 | Grant-wide revoke theo AS contract | Đúng các token members bị deny |
| 14 | Revoke RT nhưng AT còn active theo AS | Không ngầm coi AT revoked |
| 15 | Refresh tạo AT2 đồng thời logout | Family fence/AS policy xử lý |
| 16 | Token exchange tạo T_inventory | Cascade chỉ khi AS contract có |
| 17 | API gateway cache active cũ | Gateway cũng invalidate |
| 18 | Orders L1 active cũ | L1 không bypass deny |
| 19 | Billing Redis L2 active cũ | Deny thắng positive |
| 20 | Inventory L1 không có event | Detect lag/TTL/fail closed |
| 21 | Kafka same consumer group chỉ nhận event ở một pod | Broadcast/shared deny architecture |
| 22 | Mỗi service consumer group nhận event | Fan-out đúng |
| 23 | Per-service consumer group nhưng per-pod L1 | Per-pod notification/deny read |
| 24 | Consumer ack trước apply rồi crash | Replay/commit test phát hiện |
| 25 | Consumer crash sau apply trước ack | Duplicate idempotent |
| 26 | Event v42 tới trước v41 | v42 deny thắng |
| 27 | Event v41 làm marker TTL ngắn hơn | Không được |
| 28 | Duplicate event v42 | Không thay đổi terminal deny |
| 29 | Event “ACTIVE” cũ đến sau revoke | Không xóa deny |
| 30 | Fake event publisher | Producer auth/ACL reject |
| 31 | Event issuer A áp vào issuer B | Namespace isolation |
| 32 | Token ref trùng ở hai AS | Không cross-issuer revoke |
| 33 | AS không cung cấp token_ref | Không giả định targeted invalidation |
| 34 | Event đến trước mapping | Tombstone/generation bảo vệ |
| 35 | HMAC cache key rotate | Dual-read/flush strategy |
| 36 | HMAC key leak | Rotate và flush, không log token |
| 37 | Cache key chỉ dựa subject | Regression test phát hiện |
| 38 | Cache key thiếu caller context | Không reuse metadata sai |
| 39 | Token ref reuse cho token mới | Unique instance/version guard |
| 40 | `DEL positive` trước old active response | Late active không revive |
| 41 | Redis `EXISTS deny` rồi `SET active` tách biệt | Atomicity test phát hiện |
| 42 | Redis Lua active write khi deny đã tồn tại | Return false |
| 43 | Redis Lua deny/evict atomic trên same primary | Correct local transition |
| 44 | Redis Cluster keys khác hash slot | Script fails/test phát hiện |
| 45 | Redis replica lag, đọc stale active | Consistency policy deny |
| 46 | Redis primary failover mất marker | Reconciliation/bypass |
| 47 | Deny marker TTL ngắn hơn token validity | Security test phát hiện |
| 48 | Deny marker expired nhưng AS replica stale | Không re-ALLOW |
| 49 | Positive cache TTL vượt `exp` | Cap/deny |
| 50 | Sliding TTL trên cache hits | Không indefinite allow |
| 51 | AS không trả `exp` | Bounded TTL contract hoặc no cache |
| 52 | AS HTTP 401 caller secret sai | Không negative-cache token revoked |
| 53 | AS HTTP 403 caller authz sai | Fail closed |
| 54 | AS HTTP 503 + expired cache | Fail closed/dependency error |
| 55 | AS HTTP 503 + fresh verified cache | Chỉ theo documented policy/trusted deny |
| 56 | Broker outage + AS online | Bypass cache/re-introspect hoặc fail closed |
| 57 | Broker outage + AS offline | Không ALLOW stale untrusted cache |
| 58 | Event consumer offset gap | Flush/replay before trust |
| 59 | Consumer heartbeat còn nhưng partition kẹt | Per-partition lag alert |
| 60 | Outbox commit DB nhưng publish lỗi | Durable retry |
| 61 | Publish event trước DB commit rồi rollback | Ordering/transaction test phát hiện |
| 62 | Region A deny, Region B partitioned | Region B degraded fail-closed policy |
| 63 | Region failover đến pod stale | No stale allow |
| 64 | AS read replica sau revoke vẫn active | Deny marker wins |
| 65 | Wrong AS endpoint do client header | SSRF guard |
| 66 | RS caller Basic secret forward tới redirect | HTTP client chặn |
| 67 | Gateway `X-Scopes` spoofing | Header trust boundary chặn |
| 68 | Direct east-west call bypass gateway | RS verifies/fences |
| 69 | Alternate security filter chain bypass revocation | Integration test chặn |
| 70 | User còn `orders.read` nhưng mất tenant membership | Domain ACL deny |
| 71 | DPoP proof thiếu nhưng token cached active | Deny |
| 72 | DPoP proof `jti` replay | Deny |
| 73 | mTLS cert holder thumbprint mismatch | Deny |
| 74 | Token revoked nhưng holder có valid DPoP proof | Deny |
| 75 | Cached principal mutable bị request thay authorities | Immutability test |
| 76 | Request pass auth trước revoke, commit sau revoke | Documented transaction fence |
| 77 | Billing high-risk write thiếu commit-time check | Security requirement test |
| 78 | AS outage xảy ra trong bulk logout | Capacity/fail-closed test |
| 79 | Coarse flush gây AS request storm | Single-flight/bulkhead |
| 80 | Retry `active:false` | Không retry |
| 81 | Retry AS 401 caller secret | Không retry cùng credential |
| 82 | JWT offline validation được dùng thay opaque introspection | Không suy JWT revoke tự có |
| 83 | Duplicated same grant events | Idempotent per-instance/family policy |
| 84 | Event schema version không hỗ trợ | Reject/quarantine + reconciliation |
| 85 | Event thiếu token ref và không có epoch | Không target bừa; coarse policy |
| 86 | L1 cache không biết consumer unhealthy | Bypass/fail closed |
| 87 | Event lag metric tính từ clock lệch | Correct measurement strategy |
| 88 | First deny sau đó lại ALLOW | Fail no-resurrection SLO |
| 89 | One RS deny nhưng một RS vẫn ALLOW | Fail system-wide SLO |
| 90 | Test chỉ đánh Kafka consumer nhận event | Chưa đủ chứng minh RS deny |
| 91 | Token ở AS-A và AS-B có cùng string | Isolated cache/deny namespace |
| 92 | Client credentials token không có user session | Revocation scoped to client/token |
| 93 | Logout BFF chỉ xóa cookie | Access token còn usable nếu chưa revoke |
| 94 | RT compromised, multi-resource ATs still active | AS grant/family policy |
| 95 | Revoke cùng token ở nhiều regions | Idempotent deny |
| 96 | Deny marker bị xóa bởi LRU cache | Policy bảo toàn terminal deny |
| 97 | Synthetic replay trong test sau revoke | Stable deny trên mọi route |
| 98 | Raw access token được đưa vào broker logs | Redaction/security test |
| 99 | AS introspection secret lộ trong error trace | Secrets incident rotation |
| 100 | Global system report chỉ kiểm tra Orders | Không đủ; phải kiểm tra Billing/Inventory/Gateway |

Các trường hợp trên là **test scenarios**, không phải assertions của một ứng dụng đã chạy. Dùng synthetic credentials/tokens, mock AS, Redis/broker clusters thuộc phạm vi được phép. Test race bằng barriers/latches/controlled virtual clocks; không phụ thuộc random sleep có thể flaky.

## 28. Checklist production cho Đồng bộ revocation

1. Định nghĩa **AS authoritative revocation commit point**.
2. Phân biệt **revoke AT**, **revoke RT**, **grant/family** và **logout session**.
3. Ghi AS policy xử lý AT phát sinh từ refresh/token exchange.
4. Lập danh sách **mọi RS và gateway/sidecar/BFF** có thể nhận token.
5. Định nghĩa đúng **audience và scope vocabulary** cho từng RS.
6. Không tự chấp nhận token của resource khác chỉ vì `active:true`.
7. RS introspection caller credentials **tách theo service/trust** khi phù hợp.
8. Không dùng raw token/client secret trong logs/traces/events.
9. Định nghĩa **revoke-to-deny SLO toàn hệ thống**, không chỉ một RS.
10. Đo **stable deny**, không chỉ first deny/event received.
11. Có positive-cache TTL bounded bởi `exp` khi có.
12. Không dùng sliding positive TTL.
13. Nếu `exp` thiếu, AS–RS contract phải quy định TTL hữu hạn.
14. Không chấp nhận stale-if-error vượt policy.
15. Cache key gắn token instance, issuer và resource/caller context.
16. Có **token_ref/fingerprint mapping** được tin cậy.
17. Xử lý event tới trước khi mapping tồn tại.
18. Dùng **durable outbox** hoặc mechanism có reliability tương đương nếu yêu cầu.
19. Event producer được xác thực/ủy quyền.
20. Consumer có schema validation và version comparison.
21. Processing idempotent với duplicate events.
22. Ack/commit checkpoint chỉ sau durable deny apply.
23. Không dựa vào event arrival order không có version.
24. Event cũ không được xóa hoặc rút ngắn deny marker mới.
25. Positive cache write phải **atomic với deny check**.
26. Không chỉ `DEL cache` khi in-flight response có thể ghi lại.
27. Có **deny overlay hoặc generation fence** ngăn token hồi sinh.
28. Deny marker sống đủ đến khi token không thể được chấp nhận.
29. Không tái sử dụng token IDs thiếu generation.
30. Bao phủ **L1/L2/gateway auth caches** trong invalidation topology.
31. Không nhầm Kafka consumer group với broadcast tới mọi pod.
32. Theo dõi cursor/offset lag **per partition**.
33. Khi event gap không replay được, **flush/bypass cache**.
34. Có policy khi AS replica đọc stale state.
35. Multi-region partition có degraded-mode policy rõ.
36. Redis failover/replica consistency được test.
37. Không để broker/Redis outage trở thành ALLOW mặc định.
38. AS caller 401 không negative-cache mọi token.
39. Bounded retries/circuit breaker khi coarse flush tạo load.
40. Test DPoP/mTLS proof mỗi request nếu token profile yêu cầu.
41. Object/tenant ACL kiểm tra độc lập với token scope.
42. High-risk business commit có authorization fence nếu security requirement cần.
43. Chặn spoofed forwarded identity headers từ client.
44. Test alternate direct service-to-service paths.
45. Mock AS contract tests gồm `active:false`, malformed JSON, wrong aud/exp.
46. Test grant/refresh/token-exchange race ở nhiều RS.
47. Test event-before-mapping và late-active-write race.
48. Test duplicate/out-of-order/retention-gap events.
49. Test đa replica, đa region, AS outage và Redis failover.
50. Có dashboards/alerts cho revoke-to-deny violations.
51. Có runbook incident để chặn token ở mọi resource.
52. Đánh giá cache security correctness trước khi tối ưu hit ratio.
53. Kiểm tra Spring Security/Redis/Kafka/client libraries theo phiên bản thực tế.
54. Không tuyên bố “revoke tức thì” nếu chỉ TTL hoặc async events.
55. Không thực hiện load/stress tests trên AS không được phép.

**Kết luận:** Với **nhiều Resource Server**, thu hồi opaque access token là một **vấn đề đồng bộ trạng thái bảo mật xuyên dịch vụ**, không chỉ một lệnh `POST /revoke`. **RFC 7009** mô tả yêu cầu AS thu hồi token; **RFC 7662** cho mỗi RS truy vấn hiệu lực và metadata, nhưng **không tự broadcast state tới mọi cache**. Muốn Orders, Billing, Inventory và gateway từ chối token đã revoke trong một SLO thực tế, cần **định nghĩa phạm vi revoke đúng token/grant, audience/resource isolation, event trusted+durable, fan-out theo topology, TTL hữu hạn, deny-wins atomic fencing, replay/reconciliation và fail closed khi state không còn đáng tin**. Nếu security requirement còn bao gồm giao dịch đang chạy, bổ sung **commit-time authorization boundary**. Đo bằng **thời gian mọi đường truy cập stable deny, không tái ALLOW**, thay vì chỉ nhìn số events đã xuất bản.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, scopes, tokens, grants và client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** credential transport, token replay và `invalid_token`/`insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** request revoke và giới hạn propagation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `aud`, `scope`, `exp`, introspection caller.
- **RFC 8693 — OAuth 2.0 Token Exchange:** trao đổi token và downstream audiences.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** per-resource audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, `cnf` và replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token/authorization security recommendations.
- **RFC 8417 — Security Event Token (SET):** general-purpose security events; **không tự định nghĩa revocation event bus cho mọi AS**.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector` và introspection-based authentication.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Reference — Servlet/Reactive Authorization:** `SecurityFilterChain`, `SecurityWebFilterChain`, authorities và method security.
- **Spring Framework Reference — Cache Abstraction:** cache contracts và limitations của annotations.
- **Redis documentation — Scripting, expiration, replication and clustering:** atomic local operations và distributed consistency.
- **Apache Kafka documentation — Consumer groups, offsets, delivery semantics:** event fanout/ack/replay.
- **OWASP API Security Top 10:** broken object-level authorization và resource consumption.
- **OWASP Logging Cheat Sheet:** không đưa raw tokens/secrets/PII vào logs/metrics.
- **OWASP Secrets Management Cheat Sheet:** caller credentials, HMAC key và secret rotation.
