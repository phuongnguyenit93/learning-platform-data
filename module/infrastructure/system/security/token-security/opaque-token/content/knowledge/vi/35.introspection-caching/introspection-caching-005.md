# Invalidation khi revoke: làm mất hiệu lực introspection cache an toàn

Giả sử **Authorization Server (AS)** đã thu hồi một **opaque access token** lúc 10:00:00. Ngay trước đó, **Resource Server (RS)** đã gọi introspection theo **RFC 7662** và cache kết quả:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Đến 10:00:02, cùng token đó lại được gửi tới Orders API. Nếu RS chỉ đọc bản ghi `active:true` trong cache mà không biết AS đã revoke, request **vẫn có thể vượt qua bước token authentication**. Đây là bài toán **invalidation khi revoke**: làm thế nào để mọi đường sử dụng token ngừng tin một **kết quả introspection đã lỗi thời**, mà không biến mạng sự kiện, cache hay AS thành điểm nghẽn mới?

Bài **“Invalidation khi revoke”** thuộc chương **Introspection caching** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi là hệ thống **OAuth 2.0 opaque access token**, nơi RS xác minh token qua **Token Introspection (RFC 7662)**, kiểm tra scope/audience/expiration, và cần phản ứng khi token bị thu hồi theo **RFC 7009**. Bài tập trung vào **tính đúng đắn của cache**: TTL, push invalidation, deny overlay, thứ tự sự kiện, race condition, đa replica/region, lỗi hệ thống, quan sát được thời gian revoke-to-deny, và kiểm thử thực tế. Ví dụ Spring Boot/Spring Security nhắm tới **Boot 3.x / Security 6.x**; cần kiểm tra API theo version cụ thể trước khi áp dụng.

> **Nguyên tắc an toàn:** **Một kết quả introspection `active:true` chỉ có giá trị tại thời điểm và trong giới hạn độ tươi (freshness) của nó.** Một tín hiệu revoke đã được xác thực và mới hơn phải **thắng** mọi kết quả allow cũ. Không dùng “AS đang lỗi” làm lý do chấp nhận bản ghi hết TTL hoặc bỏ qua một deny marker.

## 1. Ba điều thường bị đánh đồng

Có ba sự kiện khác nhau:

1. **AS nhận yêu cầu revoke** access token.
2. **AS đã ghi nhận trạng thái token không còn active** trong nguồn dữ liệu có thẩm quyền.
3. **Mọi Resource Server và cache liên quan đã ngừng chấp nhận token**.

Chúng không xảy ra đồng thời chỉ vì một HTTP request trả `200`.

### 1.1. RFC 7009 và RFC 7662 đóng vai trò nào?

| Chuẩn/cơ chế | Điều nó cung cấp | Điều nó **không tự bảo đảm** |
| --- | --- | --- |
| **RFC 7009 — Token Revocation** | Endpoint để client yêu cầu AS thu hồi token | Không tự xóa cache ở mọi RS; không định nghĩa event bus invalidation |
| **RFC 7662 — Token Introspection** | RS hỏi AS về trạng thái và metadata token | Không định nghĩa cơ chế push trạng thái mới tới RS cache |
| **`exp` / token lifetime** | Thời điểm token hết hạn nếu profile cung cấp | Không phát hiện revoke trước hạn nếu chỉ dựa `exp` |
| **TTL cache** | Giới hạn tuổi bản ghi cached | Không bảo đảm biết revoke tức thời |
| **Push invalidation** | Truyền một thay đổi trạng thái tới caches | Không tự bảo đảm delivery, authentication, ordering hoặc atomic update |
| **Deny overlay** | Chặn token đã được đánh dấu revoke tại RS/cache | Không thay thế kiểm tra danh tính nguồn sự kiện hoặc duy trì marker đủ lâu |
| **Domain authorization** | Quyết định user/client có quyền với object/tenant | Không tự biết access token nào AS đã revoke |

**Lưu ý RFC 7009:** Phản hồi revocation thành công, kể cả trường hợp token không tồn tại theo cơ chế tránh tiết lộ thông tin, **không phải một xác nhận “mọi cache đã purge”**. Thời gian và phạm vi thu hồi các token liên quan còn phụ thuộc AS implementation và policy.

### 1.2. “Xóa cache” chưa chắc là invalidation đầy đủ

Giả sử hệ thống chỉ thực hiện:

```text
cache.evict(token)
```

Điều này làm bản ghi hiện tại biến mất. Nhưng nếu một response introspection `active:true` được gửi **trước khi revoke** và tới muộn **sau khi evict**, handler có thể ghi lại `active:true`. Token bị “hồi sinh” trong cache.

Vì vậy chiến lược an toàn thường cần **deny marker hoặc fencing state**, không chỉ xóa key.

## 2. Timeline: token đã revoke nhưng vẫn dùng được

Tưởng tượng RS cache `active:true` trong 30 giây:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser / Attacker
    participant R as Orders Resource Server
    participant C as Introspection Cache
    participant A as Authorization Server

    B->>R: GET /orders, Bearer T
    R->>A: POST /introspect token=T
    A-->>R: active=true, aud=Orders, scope=orders.read
    R->>C: Cache positive T for 30s
    Note over A: Revoke T committed at AS
    B->>R: Replay Bearer T
    R->>C: Lookup T
    C-->>R: Cached active=true
    R-->>B: Request may pass token gate
    Note over R,C: TTL chưa hết / chưa nhận invalidation
```

**Không có push invalidation**, thời gian chấp nhận stale token sau revoke có thể tới gần TTL còn lại, chưa tính clock skew, các lớp cache độc lập, thời gian xử lý in-flight và các nguồn trạng thái không nhất quán. Nếu TTL được làm mới liên tục sai cách, cửa sổ stale có thể **lớn hơn TTL dự tính**.

### 2.1. Xác định “revoke-to-deny”

Một số mốc thời gian:

```text
t_request        AS nhận lệnh revoke
t_commit         AS authoritative state ghi token inactive
t_event          Sự kiện revoke được publish
t_delivered_r1   Replica RS-1 áp invalidation
t_delivered_r2   Replica RS-2 áp invalidation
t_next_attempt   Token T được trình lại tại RS-2
t_deny           RS-2 bắt đầu từ chối T theo state mới
```

Một chỉ số hữu ích là:

\[
L_{\text{revoke-to-deny}} =
t_{\text{deny (mọi đường liên quan)}} - t_{\text{commit}}.
\]

Trong hệ phân tán, `t_deny` không phải một timestamp dễ nhìn từ một máy: cần test mọi replica/region/gateway, xác định mốc deny sau khi event lan truyền, và tránh kết luận chỉ dựa trên một sample request.

**Định nghĩa SLO phải nói rõ**: bắt đầu tính từ lúc client gửi revoke, lúc AS commit, hay lúc AS trả response; đo theo route/region nào; đánh giá mức độ nhất quán ở p99 hay upper bound kỹ thuật.

### 2.2. Revocation là thay đổi bảo mật, không chỉ cache miss

Mục tiêu không phải “cache hit ratio cao” mà là:

- Không cho token đã bị revoke đi qua auth gate ngoài khoảng trễ đã chấp nhận.
- Không phá vỡ chính sách audience/scope và object authorization.
- Không để lỗi AS/event bus dẫn tới `ALLOW` mặc định.
- Không để stale response hoặc delayed event đảo lại trạng thái.
- Không làm token unrelated bị từ chối hàng loạt khi có thể tránh.
- Có cách kiểm chứng độc lập sự thay đổi trạng thái ở từng region.

## 3. Phạm vi revoke: cái gì thực sự mất hiệu lực?

Không phải mọi lệnh logout hay revoke đều có cùng blast radius.

| Hành động | Mục tiêu trực tiếp | Hệ quả cần kiểm tra |
| --- | --- | --- |
| Revoke **một access token T** | Token T | Cache entries của T phải deny/evict |
| Revoke **refresh token RT** | Khả năng mint AT mới của grant/family theo AS policy | Các AT đang tồn tại có thể vẫn active nếu AS không revoke chúng |
| Revoke **grant/family** | Nhiều tokens liên quan nếu AS hỗ trợ | Cần danh sách token IDs/family version hoặc policy revalidation |
| Logout **BFF session** | Cookie/session tại BFF | Không mặc nhiên vô hiệu mọi opaque AT ở AS |
| Logout **mọi thiết bị** | Nhiều sessions/tokens | Cần capability AS để thu hồi theo user/client/session |
| Admin vô hiệu hóa **client** | Client credentials/registration | Có thể ảnh hưởng tokens của client tùy AS |
| User bị gỡ khỏi **tenant** | Domain entitlements | Scope token có thể còn active; domain authorization vẫn phải từ chối |
| Token hết hạn `exp` | Tính hợp lệ theo thời gian | Cache positive không được sử dụng vượt exp |

### 3.1. Revoke refresh token ≠ revoke access token

Đừng ngầm suy:

```text
revoke(refresh_token)
    -> every current access_token immediately inactive  // KHÔNG BẢO ĐẢM
```

AS có thể thu hồi RT nhưng vẫn để các AT đã cấp sống đến `exp`. Muốn logout cưỡng bức, cần **AS policy** rõ: revoke AT, token family/session invalidation hoặc deny theo subject/client epoch.

### 3.2. Client credentials tokens không có user session

Với machine-to-machine, token có thể được cấp cho `client_id=invoice-worker` mà không có `sub` user. Không áp rule “xóa user sessions” rồi tưởng đã revoke mọi service access token. Cần token/credential/grant scope chính xác.

### 3.3. Quyền domain thay đổi ngoài token lifecycle

User có `orders.read` nhưng bị gỡ khỏi tenant A. Token có thể vẫn `active:true` đến hết hạn, dù access tới tenant A phải bị deny ngay theo domain policy. **Introspection invalidation không thay thế policy/object cache invalidation**. Hai loại cache có chủ sở hữu state khác nhau.

## 4. Những chiến lược invalidation phổ biến

| Chiến lược | Điểm mạnh | Rủi ro/hạn chế | Phù hợp |
| --- | --- | --- | --- |
| **Không cache; introspect mỗi request** | Lấy trạng thái AS gần nhất ở mỗi lần xác minh | Latency, availability và AS load; AS replication vẫn có thể trễ | API nhạy cảm, QPS thấp hoặc yêu cầu freshness cao |
| **TTL-only positive cache** | Đơn giản, ít dependency | Stale allow tối đa gần TTL; không push | Rủi ro thấp hơn, revoke-to-deny mục tiêu cho phép |
| **Targeted eviction event** | Cache miss sau khi nhận revoke | In-flight active response có thể ghi lại | Cần kết hợp fencing/deny marker |
| **Deny overlay + eviction** | Chặn token bị revoke, kể cả stale response | Cần trusted event, marker TTL và mọi replicas đều thấy | Token-specific revoke với yêu cầu nghiêm |
| **Generation/epoch invalidation** | Có thể chặn nhóm token/session/client | Epoch scope/versioning phức tạp; dễ false deny | Logout all, grant/client level invalidation |
| **L1 TTL + shared L2 + event bus** | Tối ưu QPS và multi-instance | L1 stale, event lag, split-brain, multi-region | Distributed RS |
| **Online authoritative deny lookup mỗi request** | Có thể giảm cửa sổ stale theo consistency của store | New dependency và latency; store outage | Đường rủi ro rất cao |

Không có một phương án phù hợp mọi hệ thống. Cần chọn theo **rủi ro token replay, revoke-to-deny SLO, AS latency, tải, topology và khả năng phát sự kiện của AS**.

### 4.1. TTL-only không phải push invalidation

Nếu AS không hỗ trợ event, TTL hữu hạn là ranh giới trạng thái đơn giản nhất. Nhưng không được quảng bá “revoke tức thời” nếu chỉ có TTL=30s. Ghi rõ **revoke visibility window** có thể gần 30 giây, chưa kể clock drift/replication.

### 4.2. Event-only cũng không đủ

Nếu consumer bị disconnect lúc AS publish revoke, một cache entry có thể sống cho đến TTL hoặc lâu hơn nếu TTL sai. Push invalidation phải có:

- Durable delivery hoặc replay/reconciliation.
- TTL cap như fallback.
- Event source authentication.
- Idempotency/deduplication.
- Deny-wins state transition.
- Metrics cho lag và lost-consumer detection.

### 4.3. Khi cần “deny ngay lập tức”

Không thể bảo đảm **zero-latency trên mọi replica** chỉ bằng async event bus. Nếu requirement là **không cho transaction rủi ro cao hoàn tất sau revoke commit**, phải thiết kế **strongly consistent authorization fence/online check tại điểm commit** hoặc cơ chế đồng bộ tương đương. Điều này đổi latency và availability lấy consistency; cân nhắc cả requests đã được authorize trước revoke.

## 5. Kiến trúc cache: lớp nào đang giữ quyền cũ?

Một request có thể đi qua nhiều nơi giữ authentication state:

```text
OAuth client / BFF
  -> API Gateway (possibly token cache)
     -> Resource Server pod L1 memory
        -> Redis L2 token metadata cache
           -> Authorization Server introspection
```

Một invalidation thực sự phải bao trùm **mọi lớp có khả năng cho phép request mà không hỏi AS**. Chỉ xóa Redis L2 không đủ nếu pod L1 vẫn có principal `SCOPE_orders.read` trong 20 giây nữa.

### 5.1. Bảng chủ sở hữu

| Nơi giữ state | Dữ liệu được giữ | Chủ sở hữu invalidation |
| --- | --- | --- |
| AS token store | Token/grant active status | AS |
| AS introspection response cache | Metadata token do AS có thể cache | AS |
| API Gateway authentication cache | Principal/`active`/scope | Gateway platform |
| RS L1 memory cache | Verified introspection result | RS pod |
| Redis L2 shared cache | Verified metadata/deny marker | Shared security cache |
| BFF session cache | Browser session và OAuth token references | BFF/session service |
| Domain ACL cache | Membership/roles/object permissions | Domain authorization service |
| Logs/traces | Có thể vô tình chứa token | Security/observability owner |

**Không có quyền truy cập Redis L2** không có nghĩa mọi cache là an toàn: cũng phải rà soát gateway, service mesh/auth proxy, BFF và app-local caches.

### 5.2. Cache token identity khác cache principal

Một principal có thể được ánh xạ từ:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Nếu cache principal theo `sub=user-42`, hai access tokens của cùng user nhưng scope/expiration khác nhau có thể bị trộn quyền. Key phải phân biệt **token cụ thể, issuer và resource/trust context**.

### 5.3. SecurityContext theo request cũng là state

Spring Security lưu `Authentication` trong context của một request. Cache invalidation xảy ra giữa request không tự “xóa” quyền đã được tải vào SecurityContext đang xử lý. Cần hiểu giới hạn này khi đặt SLO và áp bước kiểm tra lại cho transaction nhạy cảm.

## 6. TTL: lớp giới hạn tối thiểu

Một positive cache entry nên chứa **thời điểm được xác minh**, **deadline sử dụng** và **token metadata được AS xác minh**. Tối thiểu:

```text
cacheEntry:
  principal or verified metadata (minimal)
  issuer/resource/caller context
  introspectedAt
  freshUntil
  tokenExp (when available)
  local/invalidation generation if used
```

### 6.1. TTL khi AS có `exp`

Giả sử:

- `nowUnixSeconds` là thời gian đáng tin cậy khi nhận response.
- `exp` là NumericDate/Unix seconds theo AS contract.
- `configuredPositiveMaxTtlSeconds` là TTL tối đa do RS đặt.
- `skewMarginSeconds` là safety margin phù hợp với môi trường.

Công thức minh họa:

\[
TTL_{\text{positive}}
=
\max(0,\ \min(TTL_{\text{configured}},\ exp-now-skew)).
\]

```text
now             = 1_800_000_000
exp             = 1_800_000_025
configured TTL  = 30s
skew margin     = 2s

positive TTL    = min(30s, 25s - 2s) = 23s
```

Con số chỉ minh họa. **Nếu đã hết `exp` thì không cache allow**, dù configured TTL còn lớn.

### 6.2. `exp` là optional trong RFC 7662

AS có thể chỉ trả:

```json
{"active": true, "scope": "orders.read"}
```

Không được hiểu đây là token vô hạn. Chọn:

- **Không positive-cache** khi thiếu expiration, nếu yêu cầu bảo mật cao.
- Hoặc cache một **TTL hữu hạn ngắn theo AS–RS contract**, nếu AS chấp nhận profile này.

Đừng tự suy `exp=now+1 year` chỉ để đạt cache hit ratio.

### 6.3. TTL phải dùng monotonic deadline nội bộ

Wall clock có thể nhảy do clock sync. Cache nên dùng **monotonic elapsed time** hoặc expiration semantics của cache store để đo age; đồng thời dùng wall clock đáng tin khi so `exp` Unix timestamp. Phải test clock skew giữa RS replicas và AS.

### 6.4. Không refresh TTL khi cache hit

Sai:

```text
on every cache hit:
    extend TTL by 30 seconds
```

Cách này khiến một token bị revoke nhưng bị attacker dùng liên tục **không bao giờ hết cache**. Positive TTL nên là **absolute freshness window** theo lần introspection thành công, không phải sliding TTL tự kéo dài khi đọc.

### 6.5. `stale-while-revalidate` và `stale-if-error`

Các pattern cache HTTP hiệu năng cao thường cho phép trả dữ liệu cũ trong khi làm mới. Với **authentication state**, chúng **có thể làm token đã revoke được chấp nhận**:

```text
AS timeout -> serve stale active:true anyway  // NGUY HIỂM
```

Mặc định an toàn: **không dùng stale positive state vượt TTL vì AS lỗi**. Nếu có security exception được tổ chức phê duyệt, cần threat model, upper bound, deny overlay và audit; không đặt tên “resilience” rồi bỏ qua revocation correctness.

## 7. Key của cache và cách nhận diện token bị revoke

Opaque token thường không có claims có thể đọc offline. RS cần một key phân biệt **đúng token**, nhưng không muốn raw token xuất hiện trong logs/cache diagnostics.

### 7.1. Key theo token fingerprint

Pseudocode:

```text
fingerprint = HMAC-SHA256(fingerprintKey, rawAccessToken)
cacheKey = (
    configuredIssuerId,
    targetResourceId,
    introspectionCallerOrTrustProfile,
    fingerprint
)
```

**Tại sao cần thêm context?**

- Hai issuers có thể phát token string giống nhau.
- Một RS caller được AS cho xem metadata khác caller khác.
- Audience/resource policy khác nhau theo API.
- Token scope và principal có thể phụ thuộc trust profile/version.

Không dùng `sub`, token prefix, một đoạn token hay client ID làm key thay thế token.

### 7.2. Không dùng hash công khai thay HMAC một cách vô thức

Raw SHA-256(token) có thể là một token correlation identifier bị lộ lâu dài trong logs/analytics; với token entropy thấp hoặc token formats có cấu trúc, rủi ro đoán/đối chiếu tăng. HMAC với secret nội bộ hạn quyền giúp giảm nguy cơ các bên không có key tính fingerprint từ token đoán được.

**HMAC fingerprint vẫn là thông tin nhạy cảm**: ai có nó có thể theo dõi cùng token qua systems, và nếu có quyền thao tác cache có thể gây deny/allow logic sai. Bảo vệ access, retention và rotation.

### 7.3. AS phát invalidation event thì biết key bằng cách nào?

Đây là bài toán thường bị bỏ qua:

- RS tính `HMAC(RS-secret, rawToken)`.
- AS không biết `RS-secret`.
- AS phát “token revoked” nhưng chỉ kèm một token ID khác.

Vậy RS **không thể tự tìm đúng cache key** nếu không có mapping đáng tin.

Các phương án hợp lệ:

1. **Shared event identifier**: AS cung cấp `token_id`/`jti` ổn định, không phải bearer credential, trong trusted introspection metadata; RS lưu mapping `issuer+token_id -> cache keys`. Event chứa cùng token ID và được xác thực. Cần chống reuse/collision và bảo vệ mapping.
2. **Keyed digest chung đã thỏa thuận**: AS event producer và RS dùng một HMAC key chuyên dụng để tính event token fingerprint. Quản lý secret key ID, scope, rotation và hạn quyền rất cẩn thận.
3. **Token family/session epoch**: AS phát event theo family/grant/subject epoch; RS có mapping đã verify để invalidate group liên quan.
4. **Coarse flush**: Nếu không thể xác định token, xóa cache namespace/resource/issuer liên quan, rồi re-introspect. Đổi availability lấy correctness.
5. **TTL-only**: Nếu AS không phát/replay event và không thể map token IDs, công bố stale window hữu hạn thay vì giả vờ targeted invalidation đã có.

**Không gửi raw access token dưới dạng event payload/log để giải quyết mapping** trừ khi protocol được thiết kế và security-reviewed rất chặt; ưu tiên token identifier không thể dùng để gọi API.

### 7.4. Khi rotate fingerprint key

Nếu thay HMAC key:

```text
oldKeyVersion = v3
newKeyVersion = v4
```

Một event tính bằng key v4 có thể không tìm thấy entry được tạo bằng v3. Cần:

- Key version trong cache key/event.
- Hỗ trợ song song hai phiên bản trong thời gian chuyển đổi **hoặc** flush entries key cũ.
- TTL hết hạn cho key version cũ.
- Không cho token bị revoke “sống lại” do key mismatch.
- Test tương tác cache L1/L2 và nhiều regions.

Đừng nhầm rotation HMAC **cache fingerprint key** với rotation **AS signing key** hoặc **RS introspection client secret**: ba nhiệm vụ độc lập.

## 8. Push invalidation: sự kiện revoke phải đáng tin

RFC 7009 **không chuẩn hóa một push event bus** cho mọi RS. Một tổ chức có thể dùng Kafka, Redis Streams, cloud pub/sub, gRPC stream hoặc event security mechanism khác.

Ví dụ **event contract nội bộ**:

```json
{
  "event_id": "evt-4107",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "token_ref": "tokref-72931",
  "revoked_at": "2030-01-01T10:00:00Z",
  "state_version": 42,
  "reason_code": "USER_LOGOUT"
}
```

**Đây là schema do ứng dụng tự định nghĩa**, không phải RFC 7009 JSON response và không phải standard security-event payload đã được bảo đảm.

### 8.1. Event source authentication

RS/consumer chỉ được nhận sự kiện từ producer được xác thực/ủy quyền:

- Broker ACL và producer identity.
- mTLS/service identity trên đường truyền.
- Signed events nếu trust boundary và retention yêu cầu.
- Strict schema validation cho issuer/event type/token reference.
- Replay/duplicate safeguards.
- Reject spoofed `ACCESS_TOKEN_REVOKED` từ một HTTP client tùy ý.

Nếu một attacker có thể publish “revoke tất cả tokens”, họ có thể gây **denial of service**. Nếu attacker có thể publish “token active again”, có thể gây **privilege escalation**. **Consumer không bao giờ coi sự kiện “ACTIVE” tùy ý là bằng chứng token hợp lệ**.

### 8.2. Chỉ publish sau authoritative commit

Một luồng an toàn:

```mermaid
sequenceDiagram
    autonumber
    participant CLI as Client / Incident Manager
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OUT as Transactional Outbox
    participant BUS as Event Bus
    participant RS as Resource Servers

    CLI->>AS: POST /revoke token=T
    AS->>DB: Mark T revoked
    AS->>OUT: Insert durable revoke event
    Note over DB,OUT: One durable transaction if possible
    DB-->>AS: Commit authoritative state
    AS-->>CLI: Revocation response
    OUT->>BUS: Publish event (may retry)
    BUS-->>RS: ACCESS_TOKEN_REVOKED
    RS->>RS: Verify event and deny/evict
    RS-->>BUS: Ack after durable processing
```

**Transactional outbox** giúp tránh dual-write gap: DB ghi revoke thành công nhưng publish broker thất bại. Nó không tự làm event delivery exactly-once; consumer vẫn cần **idempotency**, cursor/replay và xử lý trùng lặp.

### 8.3. At-least-once delivery và idempotency

Một event có thể đến nhiều lần:

```text
evt-4107 arrives at RS-1
evt-4107 arrives again after broker retry
```

Xử lý lại không được tạo trạng thái sai. “Mark denied + evict positive” nên **idempotent** với cùng token/version. Đừng thiết kế mỗi sự kiện increment một bộ đếm không kiểm soát nếu duplicate sẽ tăng generation quá mức rồi chặn token unrelated.

### 8.4. Event ordering

Event phiên bản 42 có thể đến trước 41. Consumer phải biết:

- `state_version` do **nguồn authoritative** cấp, có phạm vi so sánh rõ.
- Version 42 mới hơn 41 trong đúng token/family/issuer.
- Không dựa duy nhất vào wall-clock event timestamp giữa các nodes không đồng bộ.
- Đừng áp state ACTIVE từ event cũ lên token đã DENIED.
- Nếu không có version, **terminal revoke** có thể được thiết kế là monotonic DENY cho token ID không thể tái sử dụng.

### 8.5. Bảo vệ event body

Ngay cả token reference không phải Bearer, event vẫn có thể phản ánh user activity (logout, incident, revocation reason). Hạn chế nội dung, audit quyền đọc topic, thời gian lưu và PII. Không broadcast raw `Authorization` headers.

## 9. Vì sao `DEL activeKey` không đủ: race khó nhất

Kịch bản cơ bản:

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant C as Cache
    participant AS as Authorization Server
    participant E as Revocation Event Consumer

    R->>AS: Introspect T (attempt started)
    AS->>AS: Read active=true
    Note over AS: Token T revoked and committed
    E->>C: DEL activeKey(T)
    AS-->>R: Old active=true response arrives late
    R->>C: SET activeKey(T)=active:true
    Note over C: Token has been re-cached as ALLOW
```

**Nguyên nhân:** Invalidation chỉ làm `DEL`, không để lại bằng chứng revoke thắng các writers đang in-flight.

### 9.1. Deny overlay

Thay `DEL` đơn thuần bằng:

```text
on trusted revoke(T):
    deny[T] = authoritative REVOKED marker
    delete positiveCache[T]
```

Khi đọc:

```text
if deny[T] exists:
    DENY
else if fresh positiveCache[T] exists:
    use verified metadata
else:
    introspect via AS
```

Khi ghi positive:

```text
if deny[T] exists:
    reject positive write
else:
    write positive with bounded TTL
```

**Vấn đề:** `if deny exists` rồi `SET positive` ở hai thao tác tách biệt vẫn có race. Cần atomic operation, transaction/CAS hoặc một cơ chế fencing tương đương.

### 9.2. Fencing và generation

Một phương án khác dùng generation/version:

```text
read startingGeneration(T)
start introspection request

receive response active=true

before storing/returning:
    atomically ensure currentGeneration(T) == startingGeneration(T)
    AND no authoritative deny
    AND response is still within freshness/exp policy
```

Nếu generation đã tăng vì revoke giữa lúc call, response active cũ **không được ghi cache**. Cần phạm vi consistency của generation rõ (per token/family/issuer) và mọi writer liên quan dùng cùng rule.

### 9.3. Deny marker phải sống đủ lâu

Nếu deny marker tự hết TTL **trước khi token chắc chắn không thể được chấp nhận nữa**, một cache miss mới có thể vô tình chấp nhận state stale từ AS replica chưa đồng bộ.

Chính sách marker lifetime nên dựa vào:

- Token `exp` đáng tin hoặc maximum possible token lifetime.
- Thời gian in-flight introspection tối đa.
- Max cache TTL.
- AS replication/event propagation SLO.
- Khả năng token string/token ID bị tái sử dụng.
- Incident retention và memory budget.

**Không mặc định “deny marker 30 giây đủ”** chỉ vì positive cache TTL=30 giây. Với token không có `exp` đáng tin, có thể cần giữ marker theo AS max token lifetime, quản lý token family epoch, hoặc luôn revalidate với nguồn authoritative sau khi marker đã hết thời gian an toàn.

## 10. Atomic update: ví dụ Redis Lua

Giả sử dùng Redis L2. Key:

```text
active:{contextFingerprint}:<tokenFingerprint>
deny:{contextFingerprint}:<tokenFingerprint>
```

Trong Redis Cluster, các keys dùng trong **một Lua script** cần ở cùng hash slot, ví dụ nhóm hash-tag được thiết kế đúng. Không để key khác shard rồi nghĩ hai thao tác atomic.

### 10.1. Script ghi positive nếu chưa bị deny

```lua
-- KEYS[1] = positive key
-- KEYS[2] = deny key
-- ARGV[1] = minimal verified metadata JSON (no raw token)
-- ARGV[2] = TTL in seconds, strictly positive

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

Script này chạy atomic trên Redis primary: **một deny marker đã tồn tại không thể bị một positive write ghi đè** tại cùng primary.

### 10.2. Script xử lý revoke

```lua
-- KEYS[1] = positive key
-- KEYS[2] = deny key
-- ARGV[1] = trusted state version/reference
-- ARGV[2] = deny marker TTL (seconds)

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid deny ttl")
end

redis.call("SET", KEYS[2], ARGV[1], "EX", ttl)
redis.call("DEL", KEYS[1])
return 1
```

**Giới hạn của ví dụ:**

- Đây là **hai primitive đơn giản**, không phải một nền tảng revocation hoàn chỉnh.
- Consumer phải **xác thực event và kiểm tra version** trước khi chạy script. Nếu event cũ có TTL ngắn ghi đè marker mới, marker có thể hết hạn quá sớm. Production nên dùng atomic version comparison và **không rút ngắn marker lifetime** khi nhận duplicate/out-of-order event.
- Lua atomic trên một Redis primary không bảo đảm **đồng bộ tức thì với Redis replicas**, local L1 cache hoặc regions độc lập.
- Một failover, replication lag hoặc dữ liệu chưa được durable có thể ảnh hưởng consistency; cần cấu hình/reconciliation phù hợp security SLO.
- `SET active` không tự xác minh `active`: metadata phải được **trusted introspector** kiểm tra trước khi gọi script.
- Không dùng `EX` khi TTL tính toán bị âm/zero để lưu allow.
- Event-only token ref phải map ra đúng fingerprint/key trước.
- Không lưu token thô hay toàn bộ PII không cần vào Redis value.

### 10.3. Atomic deny-and-evict với L1 cache

Nếu mỗi pod có cache memory L1 riêng, script Redis không tự xóa L1. Một RS đọc L1 phải kiểm tra:

- Deny overlay trên một nguồn có tính nhất quán phù hợp.
- Hoặc local deny state đã được đồng bộ và L1 TTL đủ ngắn theo SLO.
- Hoặc bỏ L1 positive cache ở route rủi ro cao.

**Không tuyên bố Redis atomic = toàn bộ hệ thống linearizable** khi có L1 hoặc multi-region eventual consistency.

## 11. Đoạn request đã vượt auth gate trước revoke

Một giới hạn quan trọng:

```text
10:00:00.000  RS introspects T -> active=true
10:00:00.010  RS passes authentication
10:00:00.020  AS commits revoke T
10:00:00.100  Domain service commits a money transfer
```

Ngay cả invalidation event đến RS lúc 10:00:00.030, request đang chạy **không tự bị hủy**. `Authentication` trong request đã được tạo.

### 11.1. Rủi ro cho hành động nhạy cảm

Với thao tác chuyển tiền/thu hồi dữ liệu/đổi credential, có thể cần:

1. Recheck authoritative deny/grant epoch **ngay trước commit**.
2. Dùng transactional authorization fence hoặc policy version.
3. Khóa/serialize với luồng revoke cho đối tượng rủi ro cao khi kiến trúc cho phép.
4. Chấp nhận và ghi rõ giới hạn consistency nếu không thể đồng bộ toàn bộ.
5. Không thay thế domain-level permission/approval controls bằng một cache token.

Không có bảo đảm “mọi request bị hủy tức thì” chỉ nhờ xóa cache. **Phân biệt requests bắt đầu sau revoke với requests đã authorize trước revoke** khi đặt security SLO.

### 11.2. Kiểm tra trước commit cũng cần chính sách

Một lần lookup deny state trước transaction commit có thể lại có TOCTOU nếu commit và revoke race. Yêu cầu strict ordering cần một protocol **gắn authorization fence và commit trong cùng consistency boundary**, không chỉ gọi một HTTP endpoint trước giao dịch.

## 12. Đa replica và đa region

Thực tế có thể là:

```text
Authorization Server
       |
    Event Bus
   /     |     \
RS-A   RS-B   RS-C
 L1      L1     L1
   \     |     /
       Redis L2
```

Trong một region, việc event đến từng pod có thể lệch vài ms đến nhiều giây. Trong multi-region, replication/network partitions có thể dài hơn.

### 12.1. Event fan-out và consumer groups

Nếu Kafka consumer group phân phối mỗi event **chỉ cho một consumer instance**, nhưng **mỗi RS pod đều có L1 cache riêng**, một event nhận ở RS-A **không tự xóa L1 của RS-B**.

Thiết kế cần:

- Mỗi pod được notify (broadcast), **hoặc**
- Tất cả pods phải consult một shared deny source khi dùng L1, **hoặc**
- L1 TTL đủ nhỏ theo SLO + queue invalidation architecture phù hợp.

Không nhầm **load-balancing subscription** với **broadcast invalidation**.

### 12.2. Redis shared cache chưa giải quyết regional L1

Xóa Redis giúp **lần đọc L2 tiếp theo** không dùng active cũ, nhưng RS-B có thể tiếp tục dùng L1. Nếu dùng local L1, phải chứng minh cơ chế invalidation/bypass đủ mạnh.

### 12.3. Multi-region eventual consistency

Nếu region A ghi deny nhưng region B không nhận vì partition, không thể bảo đảm đồng thời:

- **Availability** cho mọi requests ở B.
- **Immediate globally consistent revocation**.
- **Chỉ dựa vào dữ liệu replicated eventual**.

Phải chọn policy khi event lag vượt threshold: **fail closed, bypass local cache và hỏi authoritative AS**, hoặc dùng một strongly consistent deny service. Với high-risk operations, ưu tiên correctness và ghi nhận trade-off.

### 12.4. Cursor/watermark để biết event đã áp tới đâu

Consumer có thể lưu:

```text
issuer = auth-primary
partition = 8
lastAppliedEventOffset = 104200
lastAppliedAt = 2030-01-01T10:00:02Z
```

**Offset/watermark phải được thiết kế phù hợp partitioning**; một global timestamp không chứng minh mọi token partitions đều được xử lý. Nếu consumer reconnect, replay từ cursor đã commit **sau khi durable invalidate**. Monitoring cần cảnh báo stuck partition và retention gap.

## 13. Reconciliation khi event bus gián đoạn

Push event có thể bị mất do:

- Consumer offline lâu hơn broker retention.
- Outbox publisher bị lỗi.
- Chạy migration, đổi topic/schema.
- Region mất kết nối.
- Consumer ack trước khi áp state.
- Lỗi mapping token ID → cache key.
- Key rotation làm event fingerprint không khớp.
- Cache L1 không được flush khi pod đổi phiên bản.

### 13.1. Phục hồi an toàn

Một quy trình:

```text
on consumer reconnect:
    compare local cursor to durable event log
    if gap is replayable:
        replay signed/authenticated events in order
        apply deny+evict idempotently
        advance durable cursor after successful apply
    else:
        mark cache namespace untrusted
        flush/bypass affected positive entries
        revalidate from authoritative AS
        re-establish trusted cursor
```

Không coi “consumer socket connected” đồng nghĩa “đã bắt kịp AS revocations”.

### 13.2. Nếu không biết chắc đã bỏ lỡ sự kiện nào

Có thể **invalidate tất cả positive entries** của affected issuer/resource namespace, hoặc chặn sử dụng cache cũ cho đến khi revalidation. Đó là một biện pháp giảm availability nhằm bảo vệ correctness. Không tự mở rộng `freshUntil` vì không có events.

### 13.3. Heartbeat không thay event completeness

Heartbeat cho biết broker/AS có thể đang hoạt động, nhưng không chứng minh consumer đã xử lý toàn bộ partition events. Kết hợp **offset lag**, event freshness, application metrics và reconciliation state.

## 14. Bảo mật và tính toàn vẹn của deny marker

Một deny marker là **quyết định bảo mật**. Nó phải được bảo vệ cả chống xóa và chống ghi giả.

### 14.1. Attack: xóa deny marker

Nếu một service không có quyền có thể `DEL deny:T`, token revoked có thể được introspect lại hoặc cache trở lại. Áp least-privilege:

- Only trusted revocation consumer/control-plane được phép tạo/duy trì deny.
- RS auth path chỉ đọc và ghi positive theo atomic rule phù hợp.
- Không cho client thao tác Redis trực tiếp.
- Audit privileged cache administrative actions.
- ACL, TLS/mTLS và network segmentation cho cache.

### 14.2. Attack: publish forged revoke event

Một event giả có thể vô hiệu hóa rất nhiều tokens, gây availability incident. Xác thực nguồn, kiểm tra issuer, scope và token ID; áp rate limit/detection cho revoke spikes.

### 14.3. Attack: replay old grant-active signal

Không bao giờ dùng một event `TOKEN_ACTIVE` không được xác minh để xóa deny marker. Terminal revoke thường nên **monotonic theo token ID**; nếu AS hỗ trợ reactivation, cần protocol/version chính thức và threat model riêng.

### 14.4. Không tái sử dụng token identifiers một cách tùy ý

Nếu AS tái sử dụng cùng token ID cho token mới, một deny marker còn sống có thể chặn nhầm token mới; hoặc state cũ bị hiểu thành state token mới. Hệ thống nên cấp **token identifier unique theo token instance** và dùng phiên bản/issuer context. Nếu AS không bảo đảm uniqueness, không giả định target invalidation bằng ID là an toàn.

## 15. Invalidation cần thắng request/cache dưới mọi thứ tự

Một cách mô tả trạng thái đơn giản:

```text
UNKNOWN       = chưa có metadata tin cậy
CACHED_ACTIVE = có metadata active còn TTL
DENIED        = có authoritative revoke marker

UNKNOWN --trusted introspection active:true--> CACHED_ACTIVE
UNKNOWN --trusted revoke event-----------> DENIED
CACHED_ACTIVE --trusted revoke event-----> DENIED
CACHED_ACTIVE --TTL expires-------------> UNKNOWN
DENIED --old active response-----------> DENIED
DENIED --duplicate revoke event--------> DENIED
```

**Không có transition `DENIED -> CACHED_ACTIVE`** cho cùng token instance trừ khi có một explicit trusted state protocol chứng minh token được tái phát hành như instance mới.

### 15.1. State machine

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> CACHED_ACTIVE: valid introspection and fresh TTL
    UNKNOWN --> DENIED: authenticated revoke event
    CACHED_ACTIVE --> UNKNOWN: TTL expires
    CACHED_ACTIVE --> DENIED: authenticated revoke event
    DENIED --> DENIED: delayed active response / duplicate event
```

### 15.2. Lưu ý race tại thời điểm đọc cache

Ngay cả nếu cache writer dùng atomic conditional set, một request có thể đọc `CACHED_ACTIVE` trước event rồi tiếp tục thực thi. Muốn biết request đã vượt auth gate **sau commit revoke hay trước**, phải định nghĩa linearization point và consistency boundary. Đây là lý do không thể quảng bá “zero stale use” nếu chỉ có async invalidate.

### 15.3. Không rút ngắn deny marker TTL do duplicate event

Ví dụ:

```text
New event v42: deny TTL remaining 24h
Delayed event v41: computed deny TTL 5m
```

Nếu xử lý v41 bằng `SET deny EX 300`, marker còn 24h bị thay thành 5m. Đúng là **bỏ qua version cũ** hoặc dùng atomic max-expiry policy. Không dùng Redis SET mặc định cho mọi duplicate nếu TTL có thể thay đổi.

### 15.4. Marker expiration phải đi kèm AS finality

Sau khi marker hết hạn, hệ thống chỉ được quay về authoritative online introspection khi chắc rằng token ID không thể tái sử dụng và AS token state đã nhất quán; nếu không, cần tiếp tục deny hoặc policy bảo thủ hơn. Không để cache tự “re-enable” token chỉ vì hết TTL.

---

## 16. Spring Security: đặt cache sau bước xác minh token

Với Spring MVC/Servlet, điểm mở rộng là `OpaqueTokenIntrospector`; với WebFlux là `ReactiveOpaqueTokenIntrospector`. Lớp cache phải bao quanh **trusted introspection delegate**, không nằm trong `BearerTokenResolver` và không tự tạo `Authentication` từ chuỗi token chưa kiểm chứng.

```text
Client -> BearerTokenAuthenticationFilter
  -> Revocation-aware OpaqueTokenIntrospector
     -> authoritative deny check
     -> fresh positive cache lookup (issuer/resource scoped)
     -> RFC 7662 delegate on cache miss
     -> validate audience, expiration, token profile
     -> atomic conditional cache write (deny wins)
  -> Spring Authentication / SCOPE_* authorities
  -> URL/method policy
  -> object/tenant authorization
```

### 16.1. Interface cache có deny-wins semantics

Hợp đồng Java minh họa; **không phải API có sẵn của Spring Security**:

```java
package example.orders.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface RevocationAwareTokenCache {

    /**
     * Return metadata ONLY when positive entry is fresh,
     * matches trusted token context, and no authoritative
     * deny marker applies.
     */
    Optional<OAuth2AuthenticatedPrincipal> findFreshAllowed(
        TokenCacheKey key
    );

    /**
     * Atomic conditional store: a deny marker that has won
     * must prevent writing active metadata.
     */
    boolean storePositiveIfNotDenied(
        TokenCacheKey key,
        OAuth2AuthenticatedPrincipal verified,
        Duration ttl
    );

    /**
     * Consult deny state under the consistency policy
     * required by this resource.
     */
    boolean isDenied(TokenCacheKey key);

    /**
     * Apply terminal deny + evict positive atomically.
     * Never overwrite a newer marker with an older version.
     */
    void denyAndEvict(
        TokenCacheKey key,
        long authoritativeVersion,
        Duration markerTtl
    );
}
```

Khóa cache không dựa chỉ vào `sub`:

```java
package example.orders.security;

public record TokenCacheKey(
    String configuredIssuer,
    String resourceId,
    String introspectionCallerId,
    String hmacTokenFingerprint
) {}
```

**Implementation của `RevocationAwareTokenCache` phải kiểm thử tính nguyên tử**. Hai lời gọi Redis riêng biệt `EXISTS deny` rồi `SET active` vẫn có race; không được coi interface như bằng chứng hệ thống đã an toàn.

### 16.2. Decorator quanh trusted `OpaqueTokenIntrospector`

```java
package example.orders.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RevocationAwareIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final RevocationAwareTokenCache cache;
    private final TokenCacheKeyFactory keyFactory;
    private final VerifiedMetadataPolicy metadataPolicy;
    private final PositiveTtlPolicy ttlPolicy;

    public RevocationAwareIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            RevocationAwareTokenCache cache,
            TokenCacheKeyFactory keyFactory,
            VerifiedMetadataPolicy metadataPolicy,
            PositiveTtlPolicy ttlPolicy
    ) {
        this.trustedDelegate = trustedDelegate;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.metadataPolicy = metadataPolicy;
        this.ttlPolicy = ttlPolicy;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        TokenCacheKey key = keyFactory.fromTrustedContext(token);

        Optional<OAuth2AuthenticatedPrincipal> cached =
                cache.findFreshAllowed(key);
        if (cached.isPresent()) {
            return cached.get();
        }

        if (cache.isDenied(key)) {
            throw invalidToken();
        }

        // Real RFC 7662 call; validates active status.
        OAuth2AuthenticatedPrincipal verified =
                trustedDelegate.introspect(token);

        // Apply resource-specific checks before caching.
        metadataPolicy.validate(verified);
        Duration ttl = ttlPolicy.positiveTtlFor(verified);

        if (ttl.isPositive()) {
            if (!cache.storePositiveIfNotDenied(
                    key, verified, ttl)) {
                throw invalidToken();
            }
        }

        // Additional protection against revoke while AS replied.
        if (cache.isDenied(key)) {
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

Các thành phần `TokenCacheKeyFactory`, `VerifiedMetadataPolicy`, `PositiveTtlPolicy` là **abstractions của ứng dụng cần tự triển khai**, không phải Spring classes. Đây là **ví dụ kiến trúc** và chưa là implementation hoàn chỉnh. Cụ thể:

- `keyFactory` phải lấy issuer/resource/caller từ **trusted configuration**, không từ HTTP header của client.
- `trustedDelegate` phải xác minh AS response và `active`; không được là mock always-active trong production.
- `metadataPolicy` phải check `aud` exact, token profile/issuer, `exp` theo contract và các trường bắt buộc.
- `ttlPolicy` không trả TTL dương vượt `exp`; thiếu `exp` phải có chính sách hữu hạn.
- `findFreshAllowed` phải kiểm tra deny tại một consistency boundary phù hợp, không chỉ tin L1 cache stale.
- `storePositiveIfNotDenied` phải có **atomic deny check**.
- `isDenied` cuối cùng giảm race, **không loại TOCTOU** giữa xác minh và business commit.
- Khi `ttl=0`, không cache nhưng vẫn phải kiểm tra deny.
- Không log raw `token` hoặc lưu mutable principal chia sẻ giữa requests.
- Cache/AS failure không được chuyển thành principal có quyền.
- DPoP/mTLS sender proof và tenant/object authorization vẫn phải kiểm tra ở layer tương ứng.

### 16.3. Tránh circular bean dependency

Sai:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new RevocationAwareIntrospector(
        introspector, cache, keys, metadataPolicy, ttlPolicy
    );
}
```

Tạo **trusted delegate bean/factory** với qualifier riêng, rồi tạo wrapper khác và cấu hình `HttpSecurity` dùng wrapper. Đối chiếu constructors/builders của Spring Security version thực tế. Không tự thêm cache annotation vào auto-config rồi giả định event invalidate cũng được wiring.

## 17. Spring Boot configuration và URL scope gates

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    introspection-cache:
      positive-max-ttl: 10s
      missing-exp-max-ttl: 2s
      require-revocation-events: true
      max-consumer-lag: 3s
      deny-marker-policy: until-token-cannot-be-valid
```

**`app.security.introspection-cache.*` là thuộc tính minh họa do ứng dụng tự định nghĩa**; Spring Boot không tự biến chúng thành một cache an toàn. Phải có validated `@ConfigurationProperties`, cache store, event consumer, metrics và tests. Các số 10s/2s/3s không phải khuyến nghị chung.

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector revocationAwareIntrospector
    ) throws Exception {
        return http
            // Chỉ minh họa API Bearer stateless.
            // Nếu dùng browser cookies, phải xét CSRF riêng.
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

**Không coi `SCOPE_orders.read` là quyền đọc mọi đơn hàng**. Orders service vẫn phải check principal thuộc owner/tenant/ACL, và `metadataPolicy` vẫn phải reject token có `aud=Billing` dù scope trùng.

### 17.1. Anti-pattern: `@Cacheable` trên introspect

```java
// PHẢN VÍ DỤ: chưa có deny marker, TTL/exp và race policy.
@Cacheable("introspection")
public OAuth2AuthenticatedPrincipal introspect(String token) {
    return delegate.introspect(token);
}
```

Thiếu invalidate đáng tin, TTL có thể bị cấu hình sai, key có raw bearer token, không tách issuer, và late active response có thể ghi sau `@CacheEvict`. Muốn dùng Spring Cache phải bọc vào **revocation-aware policy/atomic store**, không dùng annotation đơn lẻ.

## 18. Consumer nhận revoke event: xử lý đúng thứ tự

Event contract nội bộ đã được AS và RS thống nhất. Pseudocode:

```text
function onRevocationEvent(envelope):
    verifyTrustedProducerAndBrokerIdentity(envelope)
    validateSchemaIssuerTypeAndTokenReference(envelope)

    if durableAlreadyApplied(envelope.eventId):
        safelyAck()
        return

    keys = tokenReferenceRegistry.resolveAllCacheKeys(
        envelope.issuer, envelope.tokenRef
    )

    for key in keys:
        atomicDenyAndEvict(
            key,
            envelope.authoritativeVersion,
            safeMarkerExpiry(envelope)
        )

    updateDurablePartitionCursorAfterApply()
    acknowledgeEvent()
```

**Không ack trước khi durable update**, vì consumer crash sau ack có thể làm mất invalidation.

### 18.1. Event đến trước token-reference mapping

Một token chưa từng được cache ở RS có thể không có `tokenRef -> cacheKey` mapping. Nhưng một introspection request **đang in-flight** sẽ tạo mapping sau khi event áp. Nếu consumer bỏ event vì không có key, response cũ có thể tái cache `active:true`.

Giải pháp:

1. Tombstone/deny theo trusted `tokenRef`, kể cả khi chưa có positive cache.
2. Khi introspection response tới và đăng ký mapping, kiểm tra tombstone atomically.
3. Hoặc shared AS–RS fingerprint event key.
4. Hoặc family/grant epoch có fencing.
5. Nếu không correlation được, dùng coarse flush/bypass cache phù hợp SLO.

**Chỉ xóa cache key đã tồn tại là chưa đủ** trong trường hợp này.

### 18.2. Event payload và broad revocation

Một event có thể nói revoke **một token**, **một family** hoặc **một client**. Consumer phải có rule riêng để xác định các cache entries liên quan; không áp event `RT_REVOKED` vào mọi AT nếu AS policy không nói các AT đó inactive.

### 18.3. Immutable deny trong cùng token instance

Đối với opaque token ID unique, trạng thái **REVOKED** thường nên terminal. Không dùng một event “ACTIVE” không được xác minh để xóa deny. Nếu AS có reactivation concept, cần protocol/version được thiết kế riêng; không dùng event arrival order làm security rule.

## 19. WebFlux: reactive cache invalidation

Trong Spring WebFlux, extension point là `ReactiveOpaqueTokenIntrospector` và cache I/O nên dùng non-blocking client.

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import reactor.core.publisher.Mono;

public interface ReactiveRevocationCache {

    Mono<OAuth2AuthenticatedPrincipal> freshAllowedOrEmpty(
        TokenCacheKey key
    );

    Mono<Boolean> isDenied(TokenCacheKey key);

    Mono<Boolean> storePositiveIfNotDenied(
        TokenCacheKey key,
        OAuth2AuthenticatedPrincipal principal
    );

    // Event consumer lives on a separate trusted control-plane path.
}
```

Pseudocode:

```text
return cache.freshAllowedOrEmpty(key)
  .switchIfEmpty(
      cache.isDenied(key)
        .flatMap(denied -> denied
            ? Mono.error(INVALID_TOKEN)
            : trustedReactiveIntrospector.introspect(token)
                 .flatMap(verified -> verifyClaims(verified)
                     .then(cache.atomicStoreIfNotDenied(key, verified))
                     .flatMap(stored -> stored
                         ? Mono.just(verified)
                         : Mono.error(INVALID_TOKEN))))
  )
  .flatMap(principal -> denyGateCheck(key).thenReturn(principal))
```

Đây chỉ là **pseudocode**: cần TTL, consistency, cancellation và error handling theo implementation thực. Reactive API **không tự làm các thao tác đọc/ghi cache trở thành atomic**.

### 19.1. Không block event loop

```java
// PHẢN VÍ DỤ trên WebFlux event loop:
boolean denied = reactiveRedis.isDenied(key).block();
```

Dùng reactive Redis/caching API, hoặc chuyển blocking work sang bounded scheduler theo đúng kiến trúc. Blocking làm tăng latency và nguy cơ mất khả năng xử lý invalidation.

### 19.2. Không cache `Mono` lỗi vô hạn

Một publisher cached có thể lưu terminal success/error/empty tùy operator. Không biến AS HTTP 503 thành “token invalid vĩnh viễn”, hoặc giữ `active:true` lâu hơn `exp` bằng `Mono.cache()` thiếu TTL.

### 19.3. Cancellation và event consumer

Việc client HTTP disconnect không được làm mất một revoke event đã vào broker. Consumer có lifecycle riêng, cursor/durable retry riêng. Không `subscribe()` fire-and-forget cho phần xác thực Bearer rồi cho request qua khi chưa có kết quả tin cậy.

## 20. Positive cache, negative cache và lỗi AS

| Loại kết quả | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `active:true`, đúng aud/profile/exp | Verified positive | TTL hữu hạn + deny checks |
| `active:false` do AS xác nhận | Token không còn active | Có thể negative-cache ngắn theo contract |
| AS HTTP 401 caller credentials | RS không xác thực được với AS | Không đánh dấu mọi token revoked |
| AS HTTP 403 caller policy | RS thiếu quyền introspect | Không cho phép token |
| AS HTTP 503/timeout | Không có kết luận token | Không cache như `active:false` hoặc ALLOW |
| AS JSON `active:"true"` | Sai schema | Reject |
| Token wrong audience | Token không dành cho RS này | Deny tại RS |
| Token expired | Không được dùng | No positive-cache |
| Trusted revoke marker | Terminal deny | Deny dù positive entry còn hạn |

### 20.1. AS outage và positive cache còn fresh

Nếu cache được AS xác minh trước đó, vẫn trong TTL, đúng issuer/resource, deny state đáng tin và security policy chấp thuận dùng dữ liệu cached khi AS outage, RS có thể dùng bản ghi **chưa hết hạn** trong giới hạn đó. Nhưng nếu event channel đã mất đồng bộ quá SLO, freshness có thể không còn đáng tin. Quyết định cần được ghi trong degraded-mode policy.

Nếu cache hết TTL hoặc có authoritative deny, **fail closed**; không kéo dài TTL bằng stale-if-error.

### 20.2. Không negative-cache lỗi credentials

Secret RS→AS rotate sai khiến AS 401 trên nhiều tokens. Đây là **integration failure**, không phải revoke của tất cả tokens. Báo metric riêng, sửa config/secret rollout; không biến lỗi này thành token revoked trong cache.

### 20.3. Negative cache cũng cần resource limit

Attacker gửi hàng loạt random tokens có thể lấp đầy negative cache. Dùng bounded size, TTL ngắn, HMAC fingerprint, rate limit và phân biệt AS issuer. Không log raw tokens.

## 21. BFF logout và token family

Mô hình BFF:

```text
Browser --HttpOnly session cookie--> BFF
BFF --Authorization: Bearer opaque AT--> Resource Server
BFF --revoke RT/AT according to policy--> Authorization Server
```

Xóa cookie/session BFF **không đồng nghĩa** access token đã bị AS thu hồi. Nếu attacker có bản sao AT, họ vẫn có thể trình trực tiếp tại RS khi AT còn active hoặc cached allow vẫn fresh.

### 21.1. Refresh race

```text
T0: BFF đang dùng RT để xin AT2
T1: User logout và revoke RT/AT1
T2: AT2 response đã được phát hành đến BFF
```

Nếu chỉ invalidate AT1, AT2 có thể vẫn active theo AS. Cần thiết kế **grant/family revocation, session generation hoặc token inventory** theo AS capability; không giả định revoke RT làm mọi AT liên quan inactive.

### 21.2. Logout một thiết bị hay toàn bộ?

Một event `LOGOUT` không đủ chi tiết. Cần scope rõ: một session, một refresh family, tất cả sessions của user, client registration hay một token ID. Wrong scope gây false deny hoặc không revoke đủ.

### 21.3. User mất quyền tenant

Token `orders.read` có thể vẫn active dù user bị gỡ khỏi tenant. Domain policy/ACL cache phải được cập nhật độc lập; introspection invalidation không thay thế kiểm tra quyền theo object.

## 22. Sender-constrained token vẫn cần proof mới

Opaque access token có thể được gắn với DPoP key hoặc mTLS certificate.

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

Với **DPoP (RFC 9449)**, RS phải xác minh proof trong **mỗi inbound request**: chữ ký JWK, thumbprint khớp `cnf.jkt`, `htm`/`htu`, `ath`, `iat`/`jti` và nonce nếu yêu cầu. Cache `active:true` **không thay** kiểm tra proof mới.

Với **mTLS certificate-bound token (RFC 8705)**, cần so thumbprint certificate client đã được xác thực ở kết nối client→RS với `cnf.x5t#S256`. Certificate RS dùng gọi AS introspection **không phải holder certificate**.

Khi token/key bị compromise, có thể phải revoke nhiều token instances/family. Invalidation cần scope đúng, nhưng **không bao giờ fallback sender-constrained token sang bearer không proof**.

## 23. SLO, metrics và visibility

| Metric | Tác dụng |
| --- | --- |
| `introspection_cache_hit_ratio` | Đo hiệu quả cache; không đồng nghĩa security correctness |
| `introspection_positive_ttl_seconds` | Phát hiện TTL vượt contract |
| `revocation_events_received_total` | Events tới consumer |
| `revocation_events_applied_total` | Events đã áp durable state |
| `revocation_event_lag_seconds` | Lag từ producer đến applied |
| `revocation_consumer_offset_lag` | Per-partition backlog/replay gap |
| `revocation_duplicate_events_total` | Giám sát at-least-once duplicates |
| `revocation_old_version_ignored_total` | Out-of-order version |
| `stale_positive_cache_write_blocked_total` | Late active responses bị deny |
| `deny_marker_count` | Các token instances đang bị deny |
| `cache_namespace_flush_total` | Coarse flush/reconciliation incidents |
| `revoke_to_deny_latency_seconds` | SLO bảo mật chính |
| `auth_fail_closed_untrusted_cache_total` | Degraded mode làm deny |
| `introspection_dependency_failures_total` | AS 401/403/5xx/timeout, tách loại |

### 23.1. Đo đúng revoke-to-deny

Test orchestrator:

```text
1. Obtain synthetic AT from a controlled AS.
2. Verify AT works on all relevant RS routes/regions.
3. Commit revoke, record authoritative timestamp.
4. Probe AT repeatedly on every RS region.
5. Record first deny AND assert token never becomes ALLOW again.
6. Compute max/p95/p99 latency by route/region.
```

**First deny chưa đủ.** Nếu request tiếp theo lại ALLOW do late active response, hệ thống chưa đạt correctness. Chênh đồng hồ giữa AS/RS cần được xử lý trong phép đo.

### 23.2. Alert không chứa secret

Metrics labels/logs không chứa raw Bearer token, Basic introspection secret, PII subject/email. Sử dụng AS/resource alias, region, error class, partition, trace ID theo policy. HMAC fingerprint chỉ dùng trong phạm vi bảo vệ, tránh high-cardinality public labels.

## 24. Runbook: revoked token vẫn được ALLOW

1. Xác nhận **đối tượng revoke**: AT T, RT, grant/family, client, device session hay tenant permission.
2. Xác nhận AS authoritative state đã commit `active:false` cho T.
3. Xác nhận AS introspection response từ trusted caller (không dùng token thật ở public tools).
4. Kiểm tra TTL, `exp` và sliding cache behavior của L1/L2.
5. Kiểm tra event outbox đã tạo/publish revoke event.
6. Kiểm tra broker partition/offset và consumer lag ở mọi regions.
7. Kiểm tra event issuer/`token_ref` mapping có ra đúng key không.
8. Kiểm tra deny marker version và TTL có bị shortened không.
9. Kiểm tra late active response đã được atomic gate chặn chưa.
10. Kiểm tra RS có bypass L2 qua L1 stale không.
11. Kiểm tra Redis primary/replica/failover và cross-region propagation.
12. Kiểm tra token có được sử dụng trên một alternate authentication chain không.
13. Phân biệt request authorize **trước revoke** nhưng business commit sau.
14. Nếu cần containment, coarse flush/bypass affected cache namespace, online AS check hoặc disable high-risk action theo runbook.
15. Xác minh tất cả affected regions/routes từ chối ổn định, không “tái ALLOW”.

### 24.1. Broker offline

Khi consumer lag vượt max threshold, đánh dấu cache channel **UNTRUSTED**. Bypass positive cache để online revalidation nếu AS còn hoạt động; nếu AS không xác minh được, fail closed. Sau khi broker khôi phục, replay event log hoặc flush namespace trước khi tin cache lại.

### 24.2. AS revoke được nhưng không có event

Đây có thể là dual-write/outbox publisher gap. Nếu không replay được, không coi cached active là nguồn tin cậy; flush/bypass theo phạm vi bị ảnh hưởng, rồi sửa outbox/consumer contract.

### 24.3. Deny marker tồn tại nhưng RS vẫn trả 200

Có thể RS dùng L1 stale, cache key mismatch, wrong security chain, alternate cookie authentication hoặc request đã pass token gate trước khi event đến. Dùng safe request trace và token fingerprint có kiểm soát, không ghi raw token/Basic secret.

### 24.4. Coarse flush gây AS overload

Áp single-flight, rate limit, concurrency cap, bounded retries và circuit breaker. Không “chữa” bằng kéo dài stale active TTL trái revoke-to-deny SLO.

### 24.5. Deny marker mất sau Redis failover

Cần reconciliation từ durable events/AS, thiết lập cache namespace untrusted và flush/revalidate. Tăng marker TTL không giải quyết nguyên nhân dữ liệu không durable.

## 25. Kiểm thử có kiểm soát

### 25.1. Race bằng barriers thay vì sleep

```text
Thread A: start introspection T
AS mock: prepare active=true and HOLD response

Thread B: commit revoke(T)
Consumer: apply deny marker, wait for durable confirmation

Thread A: release stale active=true response
Expected: atomic conditional positive write returns false

Thread C: new HTTP request with Bearer T
Expected: DENY; repeat to prove no resurrection
```

Một unit test gọi `cache.evict()` không chứng minh late-write protection. Đồng thời kiểm tra handler **không return principal** khi conditional store thất bại.

### 25.2. Test event trước mapping

```text
Given:
  T introspection request in-flight, no token-ref mapping yet
When:
  trusted revoke event for T arrives
Then:
  tombstone/fencing survives
  old introspection result cannot create fresh ALLOW
```

### 25.3. Test version/marker TTL

```text
Given:
  v42 deny applied, remaining TTL 24h
When:
  duplicate v42 or delayed v41 with 5m TTL arrives
Then:
  DENY remains
  newer version and expiry are not shortened
```

### 25.4. Test multi-instance

Cả RS-A và RS-B có L1 active entries. Sau revoke event, cả hai phải deny trong SLO, dù Redis L2 đã bị flush trước. Test consumer group fan-out/shared deny lookup đúng.

### 25.5. Test outage kết hợp

AS chậm/HTTP 503 đồng thời broker mất kết nối. Với cache expired hoặc revoke channel untrusted, RS không được tự tạo authenticated principal. Có thể trả dependency error theo API contract, nhưng **không fail open**.

## 26. Ma trận kiểm thử Invalidation khi revoke

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Token active, cache miss | Verified entry TTL bounded |
| 02 | Cache hit còn TTL và no deny | Allowed to proceed to aud/scope/object policy |
| 03 | Cache entry hết TTL | Re-introspect, không dùng stale |
| 04 | TTL lớn hơn `exp` | Cap theo `exp` |
| 05 | AS không trả `exp` | Policy bounded TTL hoặc không cache |
| 06 | TTL refresh trên mỗi hit | Regression test chặn sliding-unbounded allow |
| 07 | AS trả `active:false` | Không cache positive |
| 08 | AS trả HTTP 200 thiếu `active` | Reject |
| 09 | AS trả `active:"true"` | Reject |
| 10 | Revoke T sau cache positive | Deny overlay + evict |
| 11 | Chỉ `DEL positive`, không marker | Race test phát hiện |
| 12 | Old active response đến sau revoke | Không revive |
| 13 | Revoke event đến trước token ref mapping | Tombstone/fencing thắng |
| 14 | Duplicate event v42 | Idempotent |
| 15 | Event v41 đến sau v42 | Marker v42 không mất |
| 16 | Duplicate v41 rút ngắn marker TTL | Không được |
| 17 | Token ID reused giữa token instances | Identity/version policy chặn |
| 18 | Token-ref không map được cache key | Coarse flush/bypass hoặc tombstone |
| 19 | HMAC fingerprint key rotated | Old/new version handled |
| 20 | Event issuer A dùng cho token B | Cross-issuer guard |
| 21 | Hai tokens cùng `sub` nhưng khác scopes | Cache tách token instance |
| 22 | Token same string ở issuer A và B | Key includes issuer |
| 23 | Caller resource khác | Key includes resource/trust context |
| 24 | Cache raw token trong metrics | Redaction test chặn |
| 25 | Event chứa raw bearer token | Security review chặn |
| 26 | Forged revoke event từ client | Source auth reject |
| 27 | Redis deny key bị service trái quyền xóa | ACL chặn |
| 28 | Producer publish trước DB commit rồi rollback | Outbox/commit ordering test |
| 29 | Producer commit DB nhưng event publish thất bại | Durable retry/replay |
| 30 | Consumer ack trước cache update rồi crash | Test phát hiện mất event |
| 31 | Consumer crash sau update trước ack | Duplicate replay idempotent |
| 32 | Consumer offline vượt retention | Reconciliation/flush |
| 33 | Heartbeat healthy nhưng partition backlog | Per-partition lag alert |
| 34 | Kafka consumer group chỉ notify RS-A | RS-B được notify hoặc shared deny check |
| 35 | RS-A L1 invalidated nhưng RS-B L1 stale | SLO test phát hiện |
| 36 | Redis primary atomic script | Positive write chặn deny |
| 37 | Redis keys khác hash slots | Atomicity test phát hiện |
| 38 | Redis replica stale read | Policy không ALLOW trái deny |
| 39 | Redis failover mất marker | Reconciliation/namespace untrusted |
| 40 | Region A revoke, region B partitioned | Region B fail closed/online check |
| 41 | Cache marker TTL ngắn hơn token validity | Security test phát hiện |
| 42 | Marker hết hạn, AS stale replica trả active | Không revive |
| 43 | Token không có known max validity | Không dùng arbitrary marker TTL |
| 44 | AS revoke RT, AT vẫn active | Đúng AS policy, không suy AT revoke |
| 45 | Refresh race tạo AT2 sau logout | Family/session policy xử lý |
| 46 | BFF chỉ xóa cookie, không revoke AT | Test phát hiện token vẫn dùng được |
| 47 | Device A logout, Device B vẫn được phép | Scope revoke đúng |
| 48 | Logout-all nhưng một family chưa invalidated | Multi-family test phát hiện |
| 49 | Service token không có end-user `sub` | Client/grant policy |
| 50 | User mất quyền tenant nhưng AT active | Domain policy deny |
| 51 | Domain ACL cache stale | Domain owner invalidation riêng |
| 52 | AS HTTP 401 caller secret sai | Không cache token revoked |
| 53 | AS HTTP 403 caller policy | Fail closed, no positive cache |
| 54 | AS HTTP 503 + expired cache | Fail closed |
| 55 | AS HTTP 503 + fresh cache theo policy | Only if deny channel trustworthy |
| 56 | Broker offline + AS online | Bypass/re-introspect hoặc fail closed |
| 57 | Broker offline + AS offline | Không ALLOW cache untrusted |
| 58 | L1 active + L2 denied | L1 không bypass deny |
| 59 | Wrong audience nhưng active cached | Reject |
| 60 | Scope `orders.readall` so với `orders.read` | Exact-match deny |
| 61 | Token đúng aud/scope nhưng wrong tenant | Domain policy deny |
| 62 | DPoP-bound token thiếu proof | Deny dù cache hit |
| 63 | DPoP proof `jti` replay | Deny |
| 64 | mTLS token wrong certificate | Deny |
| 65 | Token cached với mutable authorities shared | Defensive copy/immutability |
| 66 | SecurityContext pass trước revoke | Giải thích in-flight boundary |
| 67 | High-risk action commit sau revoke | Commit-time fence test |
| 68 | Single-flight shared request rồi revoke | Old result không revive |
| 69 | Single-flight key không tách issuer | Isolation test |
| 70 | Cache negative `active:false` bị spam | TTL/size cap |
| 71 | `Mono.cache()` lưu AS 503 vô hạn | Regression test |
| 72 | WebFlux cache call `block()` event-loop | Performance review chặn |
| 73 | Spring `@Cacheable` thiếu revoke hook | Security review chặn |
| 74 | Invalid event schema | Reject/quarantine |
| 75 | Old event xóa newer deny | Version guard |
| 76 | Client tự gửi `X-Revoke-Token` | Không tin |
| 77 | Event cursor advance trước durable update | Test phát hiện |
| 78 | Event gap sau restart | Replay/flush |
| 79 | Key HMAC compromised | Rotate/flush incident workflow |
| 80 | Different region clocks skew | SLO/TTL tests xử lý |
| 81 | Coarse cache flush làm AS QPS surge | Bulkhead/single-flight |
| 82 | User token leaked in gateway logs | Revoke + redaction incident |
| 83 | Introspection Basic secret leaked | Rotate secret riêng |
| 84 | Event channel appears healthy but lost one partition | Partition-specific alert |
| 85 | First deny rồi lần sau ALLOW | Fail correctness |
| 86 | Cache hit ratio cao nhưng revoke SLO sai | Security metric chặn |
| 87 | Token audience multi-resource | Resource-scoped auth checks |
| 88 | Admin grant revoke không tác động AT như tưởng | AS capability contract test |
| 89 | Deny marker erased on ordinary LRU eviction | Policy bảo toàn deny |
| 90 | Replay event v42 trên cold new pod | Pod deny consistent |

Dùng synthetic tokens, test AS và Redis/broker fixture được cho phép. Race tests nên sử dụng **barriers/latches và fake clocks** thay vì chờ ngẫu nhiên. Không gửi production access token tới public endpoints để kiểm chứng.

## 27. Thực hành end-to-end

Bối cảnh:

```text
Authorization Server:
  https://auth.example/oauth2/introspect

Resource Server:
  https://api.orders.example

Required scope:
  GET /api/orders/{id} -> orders.read

Caches:
  Per-pod L1
  Shared Redis L2

Event pipeline:
  AS outbox -> trusted broker -> RS invalidation consumer
```

### Bước 1 — Baseline introspection

AS mock trả `active:true`, `aud=Orders`, `scope=orders.read`, `exp` phù hợp fake clock. Verify RS check đúng scope, audience và owner/tenant.

### Bước 2 — Positive cache

Đặt bounded TTL và cache key có issuer/resource/token fingerprint. Đảm bảo request thứ hai có thể cache hit và không vượt `exp`.

### Bước 3 — Revoke T

AS commit `active:false` cho T. Publish event có trusted issuer, token ref, event ID và version.

### Bước 4 — Deny overlay

Consumer atomic viết deny marker, xóa positive, cập nhật durable cursor. T trên RS-A và RS-B phải bị deny trong SLO.

### Bước 5 — Late response

Giữ AS response `active:true` từ trước revoke. Sau khi event áp mới release; assert positive write thất bại và request mới không ALLOW.

### Bước 6 — Duplicate/out-of-order

Phát lại v42 và event v41. Marker không bị xóa/rút ngắn expiry, state vẫn DENIED.

### Bước 7 — Consumer outage

Dừng consumer một region. Khi lag vượt ngưỡng, không được tin cache stale; RS re-introspect hoặc fail closed.

### Bước 8 — Token-ref mapping race

Cho event đến khi mapping chưa tạo; sau đó late response cố đăng ký cache entry. Tombstone hoặc generation phải ngăn state hồi sinh.

### Bước 9 — AS outage

AS trả timeout/503. Không có fresh verified metadata và trusted deny state thì không ALLOW. Không negative-cache outage thành revoke.

### Bước 10 — Multi-device logout

Tạo T1/T2 của hai sessions. Revoke đúng scope; kiểm tra family-wide policy chỉ khi AS hỗ trợ.

### Bước 11 — Wrong tenant

Token có `SCOPE_orders.read` vẫn active, nhưng domain ACL không cho quyền order. Domain layer phải DENY dù cache hit.

### Bước 12 — Báo cáo SLO

Đo first deny và **không re-ALLOW về sau**, theo từng region/route; báo p95/p99/max, event lag, stale writes blocked và dependencies.

## 28. Checklist production

1. Phân biệt **RFC 7009 revoke** với **RFC 7662 introspection cache**.
2. Xác định token instance/RT/family/client/session đang bị revoke.
3. Định nghĩa revoke-to-deny SLO thực tế.
4. Không cache `active:true` vô hạn.
5. TTL không vượt `exp` khi có.
6. Không dùng sliding TTL trên cache hit.
7. Khi thiếu `exp`, TTL hữu hạn theo AS–RS contract hoặc no cache.
8. Không dùng stale-if-error như cách mặc định cho authentication.
9. Cache key phân biệt token, issuer, resource và caller.
10. Không key chỉ theo `sub`, prefix token hoặc client ID.
11. Không log raw token/Basic secret/event PII.
12. Có trusted mapping token ID/fingerprint cho targeted invalidation.
13. HMAC fingerprint rotation có dual-key/flush strategy.
14. Event producer phải xác thực và có quyền publish.
15. Event phải tương ứng authoritative AS state đã commit.
16. Outbox/durable replay cho reliable delivery nếu yêu cầu.
17. Consumer idempotent với duplicate events.
18. Versioning bảo vệ out-of-order events.
19. **Deny mới thắng late active response**.
20. Không chỉ xóa key: dùng deny marker/fencing khi cần.
21. Positive cache write atomic với deny check.
22. Deny marker TTL đủ dài và không bị old event shorten.
23. Không tái sử dụng token ID thiếu version.
24. Xử lý event đến trước token reference mapping.
25. Invalidate toàn bộ L1/L2/gateway auth caches liên quan.
26. Không nhầm consumer group load balancing với broadcast.
27. Có multi-region partition/degraded mode policy.
28. Monitor partition offsets, consumer lag và replay gaps.
29. Không ack event trước durable state application.
30. Có reconciliation hoặc coarse flush khi event mất.
31. Event channel untrusted -> bypass cache/revalidate/fail closed.
32. AS outage + expired cache -> fail closed.
33. Không coi AS 401 caller secret như token revoked.
34. Scope/audience/expiration checks vẫn bắt buộc.
35. Object/tenant authorization độc lập với token scope.
36. DPoP/mTLS proof phải verify cho request hiện tại.
37. High-risk transaction cân nhắc commit-time authorization fence.
38. WebFlux không block event loop.
39. Không dùng `@Cacheable` đơn giản mà thiếu revoke race policy.
40. Đo revoke-to-deny trên mọi region và route.
41. Test first deny rồi không re-ALLOW.
42. Test event duplicate/out-of-order/missing và marker TTL.
43. Test race qua barriers và fake clocks.
44. Test Redis failover, L1 stale và broker outage.
45. Test token family/refresh race khi logout.
46. Test AS HTTP 401/403/5xx và network failures.
47. Cảnh báo cache stampede sau coarse flush.
48. Chỉ stress test hệ thống được ủy quyền.
49. Đối chiếu Spring Security/Redis/broker API theo version.
50. Có runbook sự cố để bảo toàn denial correctness.

**Kết luận:** **Invalidation khi revoke** là vấn đề **phân tán quyết định bảo mật**, không đơn thuần là xóa một key cache. RFC 7009 cung cấp cách yêu cầu AS revoke; RFC 7662 cho RS hỏi token còn `active`, nhưng không tự đồng bộ các bản ghi `active:true` đã cache. Một thiết kế vững cần **TTL bounded bởi expiration, event đáng tin, deny overlay hoặc generation fencing, atomic deny-wins, replay/reconciliation và fail closed**. Đặc biệt phải chặn **response introspection cũ ghi lại ALLOW sau khi revoke**, đo revoke-to-deny trên toàn bộ replicas/regions, và nhớ rằng **requests đã qua auth gate trước revoke có thể cần transaction-level fence** nếu policy yêu cầu hiệu lực ngay tại business commit.

### Tài liệu tham khảo

- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint và semantics.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token/grant lifecycle.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token và replay risk.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** holder proof và replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token security.
- **RFC 8417 — Security Event Token (SET):** format security event tổng quát; không tự định nghĩa access-token revoke event cho mọi AS.
- **Spring Security Reference — Opaque Token Resource Server:** introspector và principal mapping.
- **Spring Security Reference — Reactive Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Framework Reference — Cache Abstraction:** caching semantics và extension points.
- **Redis documentation — Lua scripting, expiration and replication:** atomicity và consistency limitations.
- **Apache Kafka documentation — Consumer groups, offsets and delivery semantics:** event replay/consumer guarantees.
- **OWASP API Security Top 10:** object authorization và resource consumption.
- **OWASP Logging Cheat Sheet:** token/secret/PII redaction.
- **OWASP Secrets Management Cheat Sheet:** AS client secret và cache HMAC key lifecycle.
