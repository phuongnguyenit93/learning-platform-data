# Cache token store trong hệ thống opaque access token

## 1. Cache token store giải quyết bài toán nào?

Một hệ thống OAuth 2.0 có thể phát hành **opaque access token** dưới dạng chuỗi bí mật ngẫu nhiên. Không giống một JWT access token mà Resource Server (RS) có thể kiểm tra chữ ký và claims cục bộ, chuỗi opaque không chứa cấu trúc mà RS được phép tự giải mã để biết token có hợp lệ, còn hạn hoặc đủ scope hay không. RS thường gọi **introspection endpoint** của **Authorization Server (AS)** theo RFC 7662.

Tại AS, một lần introspection thường cần tra cứu trạng thái và metadata của token: `client_id`, `sub`, `scope`, `aud`, `expires_at`, `revoked_at`, trạng thái grant, các giới hạn tenant và chính sách liên quan. Nếu mọi lần RS gọi introspection đều đọc database, hệ thống có thể phát sinh **lượng truy vấn rất lớn** và tăng độ trễ.

**Cache token store** là lớp lưu tạm những dữ liệu hoặc kết quả tra cứu của kho token để giảm số lần truy cập nguồn dữ liệu có thẩm quyền. Cache có thể ở bộ nhớ AS, Redis hoặc một hệ thống key-value phân tán. Nó giúp tăng thông lượng nhưng đồng thời tạo ra câu hỏi bảo mật:

- Token đã **hết hạn** có bị cache cho dùng thêm không?
- Token vừa **bị thu hồi** có còn được AS báo `active=true` từ cache cũ không?
- Một lệnh đổi refresh token có bị xử lý **hai lần** khi các node cùng thao tác không?
- Khi database, Redis hoặc mạng bị lỗi, hệ thống có **fail closed** không?
- Dữ liệu metadata trong cache có bị lộ hoặc bị dùng sai **issuer/tenant** không?

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần xem cache token store là một phần của **mô hình hiệu lực và thu hồi access token**, không chỉ là công cụ tăng hiệu năng.

> **Nguyên tắc:** Cache token store có thể **tăng tốc truy vấn** trạng thái token, nhưng không được **tự quyết định mở rộng quyền, kéo dài expiration hoặc đảo ngược revocation**. Nguồn sự thật, quy tắc vô hiệu hóa và giới hạn độ cũ phải được định nghĩa trước khi bật cache.

## 2. Trước hết phải phân biệt ba loại cache

Thuật ngữ “cache token” có thể đang chỉ những hệ thống rất khác nhau:

| Lớp | Được đặt ở đâu? | Dữ liệu lưu | Mục tiêu |
|---|---|---|---|
| **Cache token store tại AS** | AS hoặc service token storage | Metadata và trạng thái token đã tra cứu từ token database/authoritative store | Giảm số lần truy vấn kho token khi cấp, introspect, revoke hoặc quản lý grant. |
| **Cache introspection tại RS** | API Gateway, RS hoặc thư viện xác minh | Kết quả `active`, `scope`, `aud`, `exp`... nhận từ AS | Giảm số lần gọi introspection endpoint qua mạng. |
| **Cache token ở Client** | BFF, backend Client hoặc ứng dụng | Access token còn hạn và thông tin cần cho việc làm mới | Tránh xin access token mới cho từng request. |

**Bài này tập trung vào cache token store tại AS.** Tuy nhiên, phải tính cả cache RS vì độ trễ thu hồi **cộng hưởng qua nhiều lớp**.

Không dùng một giá trị TTL để điều khiển cả ba lớp. Ví dụ access token được cấp 10 phút, cache token store ở AS giữ một entry trong 15 giây và RS cache introspection trong 10 giây. **10 phút, 15 giây và 10 giây là ba giới hạn khác nhau**, có lý do và hậu quả riêng.

### 2.1. Hai tầng trong luồng xác minh

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer opaque token| RS[Resource Server]
    RS -->|Introspection khi cache miss| AS[Authorization Server]
    RS <--> RC[(RS introspection cache)]
    AS <--> AC[(AS token-store cache)]
    AS <--> DB[(Authoritative token store)]
    AS -->|active + metadata| RS
```

Trong sơ đồ, **RS cache** không đồng nhất với **AS cache**:

- Nếu RS có cache `active=true` hợp lệ, request có thể không tới AS.
- Nếu RS gọi AS, AS có thể tra metadata qua cache AS hoặc authoritative store.
- Nếu một trong hai cache chứa trạng thái cũ mà không có giới hạn/invalidation đúng, revocation sẽ bị phát hiện chậm.
- Nếu cache AS chứa bản ghi đã hết hạn, AS vẫn phải đánh giá **`expires_at` tại thời điểm introspection**; sự tồn tại của bản ghi không đủ để trả `active=true`.

### 2.2. Redis có thể là cache hoặc nguồn sự thật

Một Redis instance chỉ là **cache** nếu có một nguồn dữ liệu khác có thẩm quyền và có quy trình tái tạo/đồng bộ rõ ràng. Nếu hệ thống ghi token **chỉ vào Redis** và mất Redis đồng nghĩa mất toàn bộ trạng thái token, Redis đang đóng vai trò **token store có thẩm quyền**, không chỉ là cache.

Sự phân biệt này ảnh hưởng trực tiếp đến yêu cầu persistence, replication, backup, recovery và chính sách outage. **Không thể áp dụng chiến lược “cache miss thì đọc DB” nếu thực tế không có DB làm nguồn sự thật.**

## 3. Token store thường chứa những metadata nào?

Ví dụ mô hình **reference opaque token**: AS tạo giá trị bearer ngẫu nhiên và liên kết với trạng thái server-side. Một bản ghi logic có thể chứa:

| Field minh họa | Chức năng | Lưu ý |
|---|---|---|
| `token_digest` | Khóa tra cứu token mà không cần dùng raw token làm key dễ lộ. | Digest/HMAC phải được thiết kế chống lộ token và chống nhầm miền tin cậy. |
| `token_kind` | Phân biệt access token, refresh token hoặc loại khác. | Không được cho refresh token dùng gọi RS. |
| `issuer_id` | Xác định AS/realm cấp token. | Cần phân vùng với nhiều issuer. |
| `tenant_id` | Ràng buộc tenant khi có. | Không để cache token của tenant A được dùng ở B. |
| `client_id` | OAuth Client được cấp token. | Không đồng nhất với `sub`. |
| `subject_id` | Chủ thể/grant theo ngữ cảnh. | Client Credentials có thể không có user subject. |
| `audiences` | Các resource server được phép nhận token. | AS/RS kiểm chính xác audience. |
| `granted_scopes` | Phạm vi được AS cấp thực tế. | Không suy từ requested scopes của Client. |
| `issued_at` | Thời điểm phát hành. | Không đủ để tự quyết định token còn hiệu lực. |
| `not_before` | Thời điểm bắt đầu nếu dùng. | Kiểm cả thời gian trước hiệu lực. |
| `expires_at` | Thời điểm token hết hạn. | Không được kéo dài bởi cache TTL. |
| `revoked_at` / `status` | Đánh dấu token bị thu hồi. | Invalidation phải được xử lý nhất quán giữa các node. |
| `grant_id` / `token_family_id` | Liên hệ các token với grant/refresh family. | Quan trọng cho logout, rotation, replay detection. |
| `state_version` | Phiên bản trạng thái tăng đơn điệu nếu thiết kế dùng. | Hỗ trợ chống ghi cache từ response cũ. |

Đây là **schema nội bộ minh họa**, không phải một định dạng bắt buộc của RFC 6749 hoặc RFC 7662. AS có thể dùng DB quan hệ, key-value store hoặc kiến trúc khác. Tuy vậy, mọi thiết kế đều phải trả lời được **token còn hoạt động không** theo trạng thái có thẩm quyền.

### 3.1. Ví dụ bản ghi dạng JSON

```json
{
  "token_digest": "hmac-sha256-demo-identifier",
  "token_kind": "access_token",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-17",
  "client_id": "tasks-web",
  "subject_id": "user-42",
  "audiences": ["https://tasks-api.example.com"],
  "granted_scopes": ["tasks:read"],
  "issued_at": 1893455700,
  "not_before": 1893455700,
  "expires_at": 1893456000,
  "revoked_at": null,
  "grant_id": "grant-17",
  "state_version": 6
}
```

Các timestamp trong ví dụ là **Unix epoch giây** để thống nhất cách diễn giải; định dạng lưu thật có thể là timestamp UTC với kiểu database phù hợp. Không trộn đơn vị giây/mili-giây khi tính TTL.

### 3.2. Nguồn dữ liệu cần được bảo vệ

Token store chứa thông tin bảo mật và có thể chứa dữ liệu cá nhân. Không hiển thị raw token, refresh token, secret, private key hoặc toàn bộ metadata trong log, dashboard và lỗi trả cho Client.

Nếu dùng HMAC/digest để lập cache key, cần quản lý khóa HMAC như bí mật server-side; không đặt khóa trong frontend. Chuỗi raw token của Client **không nên** xuất hiện dưới dạng tên Redis key hoặc metric label có thể được quan sát rộng rãi.

## 4. Chọn source of truth trước khi chọn chiến lược cache

Một kiến trúc phổ biến:

```text
Authoritative store:
    database hoặc key-value store có durability/consistency được thiết kế

Cache token store:
    L1 in-process memory (tùy chọn)
    L2 Redis/memory store (tùy chọn)

Service API:
    issueToken(...)
    inspectToken(...)
    revokeToken(...)
    rotateRefreshToken(...)
```

### 4.1. Với database là nguồn sự thật

- **Issuance:** commit bản ghi token ở DB trước khi trả token cho Client. Có thể populate cache sau commit.
- **Read/introspection:** cache hit có thể trả metadata nếu còn đúng TTL và policy; cache miss đọc DB.
- **Revocation:** commit trạng thái revoke vào DB, sau đó vô hiệu hóa cache hoặc dùng cơ chế version/check có bảo đảm tương ứng.
- **Refresh rotation:** thay đổi trạng thái refresh token và tạo token mới phải tuân thủ **atomicity**; không thể chỉ dựa vào một cache dễ mất để xử lý cạnh tranh.

### 4.2. Với Redis là nguồn sự thật

Nếu Redis giữ **bản ghi duy nhất**, hệ thống phải thiết kế:

- Persistence theo yêu cầu (AOF/RDB hoặc lựa chọn phù hợp); hiểu rõ khả năng mất các bản ghi mới khi failover.
- Khả năng replication và consistency của các thao tác revoke/rotation.
- Chính sách eviction và memory pressure: mất bản ghi có làm token đang hợp lệ bị từ chối? **Không được phục hồi quyền bằng cách mặc định active khi miss.**
- Recovery, backup/restore, audit, dữ liệu revocation và khả năng ngăn token đã thu hồi “sống lại” sau restore.
- Điều kiện an toàn khi failover hoặc split-brain, nhất là với refresh token rotation.

**Không có quy tắc rằng Redis luôn không an toàn**; nó có thể làm store chính nếu được thiết kế như một hệ lưu trạng thái có thẩm quyền. Nhưng khi đó các bài toán durability và consistency **không thể đẩy sang một database tưởng tượng**.

## 5. Các chiến lược cache thông dụng

| Chiến lược | Cách hoạt động | Điểm cần quản lý |
|---|---|---|
| **Cache-aside / lazy loading** | AS tra cache, miss thì đọc authoritative store và ghi cache. | Race khi revoke xen giữa đọc DB và ghi cache; cache key và TTL phải chính xác. |
| **Read-through** | Lớp storage tự đọc từ nguồn khi cache miss. | Lớp trừu tượng vẫn phải giữ đúng kiểm expiration/revocation và quyền truy cập. |
| **Write-through** | Ghi vào authoritative store và cache trong một luồng có kiểm soát. | Hai nguồn không có transaction chung mặc định; cần xác định thứ tự và cách phục hồi. |
| **Invalidate-on-write** | Sau khi thay đổi trạng thái, làm entry cache cũ không còn được sử dụng. | Cần cơ chế chống mất event, race response cũ và trễ replication. |
| **Short bounded TTL** | Entry cache tự hết hiệu lực sau một khoảng giới hạn. | TTL giới hạn độ cũ khi invalidation hỏng, nhưng không tạo “thu hồi ngay”. |
| **Negative caching** | Lưu tạm kết quả token không được chấp nhận. | Không biến outage thành `inactive`; phòng cache flooding và false negatives. |

Với metadata token có thể bị thu hồi, **cache-aside kết hợp invalidation và TTL tối đa** là một lựa chọn dễ hiểu, nhưng phải giải quyết race. Không có chiến lược cache nào được coi là an toàn chỉ vì “chạy trên Redis”.

### 5.1. L1 và L2

**L1 cache** ở bộ nhớ từng AS instance có latency rất thấp, nhưng mỗi node có bản sao riêng. **L2 cache** dùng chung như Redis giúp phối hợp tốt hơn nhưng thêm round-trip mạng. Có thể triển khai hai tầng, song mỗi tầng đều cần TTL, version/invalidation và quy tắc fail closed.

Nếu AS chạy 20 pod và mỗi pod có L1 TTL 60 giây, revoke token ở pod A nhưng không invalidated L1 của 19 pod còn lại có thể làm introspection ở các pod đó trả trạng thái cũ trong 60 giây.

Vì vậy, **nhiều tầng cache không tự tạo consistency tốt hơn**. Độ cũ hiệu dụng phụ thuộc từng tầng và đường truyền sự kiện.

## 6. Đặt cache key an toàn

Một access token thuộc loại Bearer là một **bí mật**. Đặt raw token làm Redis key có thể khiến nó xuất hiện trong truy vấn vận hành, slow log, snapshot hoặc hệ thống giám sát.

### 6.1. Key từ digest có khóa

Một cấu trúc khái niệm:

```text
keyMaterial =
    token_kind + "|" +
    trusted_issuer_partition + "|" +
    tenant_partition + "|" +
    raw_token

tokenDigest = HMAC_SHA256(server_key, keyMaterial)

cacheKey = "token-state:v3:" + tokenDigest
```

Giá trị `server_key` chỉ tồn tại ở hệ thống đáng tin, không phải token Client gửi. Với token có entropy mạnh, hash mật mã của token có thể được cân nhắc, nhưng **HMAC với khóa riêng** thường giúp hạn chế khả năng người quan sát cache kiểm tra token đoán được hoặc liên kết dữ liệu ngoài ý muốn.

**Lưu ý:** HMAC không mã hóa metadata trong cache. Value vẫn cần giới hạn quyền truy cập, TLS, encryption-at-rest nếu phù hợp, chính sách log và retention.

### 6.2. Key namespace phải ràng buộc miền tin cậy

Nếu cùng một cache phục vụ nhiều issuer/tenant, key phải gắn với nguồn đã chọn **bằng cấu hình tin cậy**, không chỉ với một `tenant_id` do Client tự khai trong header.

Ví dụ:

```text
token-state:v3:issuer-main:<digest>
token-state:v3:issuer-partner:<digest>
```

Một token của issuer A không được biến thành token của issuer B chỉ vì digest hoặc scope có dạng giống nhau. Cần đồng thời kiểm metadata issuer/audience/tenant **sau khi đọc cache**.

### 6.3. Key rotation

Khi xoay khóa HMAC tạo key, digest token thay đổi. Phải có chiến lược version namespace hoặc chuyển tiếp được kiểm soát: cache miss rồi đọc authoritative store thường an toàn hơn cố đoán mapping. Không được lưu raw token lâu dài để “đổi key cho tiện”.

## 7. Token issuance và việc populate cache

Một quy trình phát opaque reference token an toàn:

1. AS xác minh Client, grant, subject/consent nếu có, scope và audience được phê duyệt.
2. AS tạo token có entropy mật mã đủ mạnh, không dễ đoán.
3. Tính `issued_at`, `expires_at`, `not_before` khi áp dụng và metadata cần thiết.
4. Ghi bản ghi vào **authoritative store** bằng cơ chế bảo đảm consistency/durability theo thiết kế.
5. Sau khi commit thành công, có thể **populate cache** với metadata đã được xác nhận.
6. Trả `access_token`, `token_type`, `expires_in` và những trường cần thiết cho Client qua token endpoint bảo vệ TLS.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Store
    participant K as Token Store Cache
    C->>AS: OAuth grant hợp lệ
    AS->>AS: Kiểm Client, scope, audience, lifetime
    AS->>DB: Commit token metadata và trạng thái
    DB-->>AS: Commit thành công
    AS->>K: Populate entry với TTL giới hạn nếu được phép
    AS-->>C: Opaque token + expires_in
```

**Vì sao commit trước?** Nếu AS trả access token rồi ghi DB bất đồng bộ và RS introspect ngay, có thể xảy ra `active=false` do bản ghi chưa tồn tại. Tệ hơn, cache có thể chứa một token **chưa thực sự được commit**. Phải xác định thứ tự ghi và read-after-write consistency.

### 7.1. Nếu ghi cache thất bại sau khi commit DB

Một cache thật sự là lớp tăng tốc. Thất bại ghi cache **không nhất thiết** buộc phát hành token thất bại, miễn AS có khả năng đọc lại bản ghi authoritative ngay khi introspect theo policy.

Ngược lại, nếu hệ thống chỉ có Redis làm source of truth, ghi Redis thất bại là **ghi token thất bại**, không thể an toàn trả token như đã lưu thành công.

## 8. Đọc metadata từ cache khi introspection

RS gọi AS để kiểm opaque access token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_9v8_example&token_type_hint=access_token
```

AS kiểm tra **bên gọi introspection đã được xác thực và được phép** trước khi cung cấp metadata. Sau đó AS có thể lấy bản ghi từ cache token store.

### 8.1. Cache hit

- Xác minh entry đến từ namespace/token kind/issuer đúng.
- Kiểm entry còn trong **cache TTL** và có schema/version hợp lệ.
- Kiểm token **chưa hết hạn**, chưa trước `not_before` và không bị đánh dấu revoked.
- Kiểm trạng thái grant/client/tenant theo chính sách; nếu dữ liệu đó được cập nhật động ngoài record cache, cần cách đọc/invalidation tương ứng.
- Chỉ trả metadata **được phép tiết lộ** cho RS gọi introspection.

### 8.2. Cache miss

- Tra authoritative token store; không coi cache miss đồng nghĩa token hợp lệ.
- Không có record hoặc record inactive → AS trả `active=false` theo contract.
- Có record hợp lệ → có thể cache metadata trong TTL được giới hạn.
- Nếu authoritative store lỗi và không có entry tin cậy, AS **không được mặc định `active=true`**.

### 8.3. Response cho Resource Server

Khi hợp lệ, AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Khi không còn được chấp nhận:

```json
{
  "active": false
}
```

Theo **RFC 7662**, `active` là trường bắt buộc; `scope`, `aud`, `iss`, `exp` và những metadata khác là tùy chọn. AS có thể lọc metadata theo quyền introspection client.

**Quan trọng:** AS không nên cache một JSON introspection response `active=true` rồi gửi **nguyên xi cho mọi RS** nếu metadata/khả năng biết trạng thái phụ thuộc **RS nào gọi**. Hãy cache **bản ghi token nội bộ**; sau đó áp dụng kiểm tra quyền truy vấn và lọc response cho từng introspection caller.

## 9. Tính `active` từ trạng thái thực, không từ cache hit

Một lỗi triển khai nguy hiểm:

```text
if cache.contains(token):
    return {"active": true}
```

Sai vì cache có thể còn chứa bản ghi hết hạn, revoked hoặc đã bị vô hiệu theo grant. **Có entry** không đồng nghĩa **token active**.

### 9.1. Pseudocode đánh giá trạng thái

```text
function evaluateActive(record, now, policy):
    if record is null:
        return false
    if record.tokenKind != "access_token":
        return false
    if record.revokedAt is not null:
        return false
    if record.notBefore is not null and now < record.notBefore:
        return false
    if now >= record.expiresAt:
        return false
    if not grantClientTenantStateIsAcceptable(record, policy):
        return false
    return true
```

Đây là pseudocode. Các điều kiện như trạng thái Client/grant có thể được giữ trong cache với version/invalidation phù hợp hoặc cần đọc nguồn khác. Không gán `active=true` chỉ vì `status="ISSUED"` nếu `exp` đã quá hạn.

### 9.2. TTL của entry cache không phải TTL của token

Giả sử token phát lúc 10:00, `expires_at=10:05`, AS cache metadata từ 10:01 với TTL 30 giây. Cache hết hạn lúc 10:01:30, **không** phải token hết hạn lúc đó.

Nếu một cache entry được tạo lúc 10:04:58, token chỉ còn 2 giây, không được giữ kết luận `active=true` thêm 30 giây rồi sử dụng nó tới 10:05:28.

Nguyên tắc:

```text
remaining = token_expires_at - now

positive_cache_ttl = max(
  0,
  min(policy_cache_max_ttl, remaining - safety_margin)
)
```

Dù cache engine cho phép giữ record lâu hơn để dọn dẹp/audit, **logic authorization vẫn phải kiểm `expires_at` tại mỗi lần dùng**. TTL trong Redis là cơ chế quản lý bộ nhớ; expiration của token là quy tắc bảo mật.

### 9.3. `EXPIRE` và độ chính xác thời gian

Redis có cơ chế TTL/expiration nhưng việc xóa vật lý có thể xảy ra theo cách lazy/active expiration. Không nên dùng “record còn xuất hiện trong snapshot/DB” để suy token còn hoạt động.

Khi timestamp có đơn vị epoch **giây**, chuyển thành đơn vị mà Redis/API lưu TTL yêu cầu một cách tường minh; tránh bug đặt `PX 300` (300 **mili-giây**) trong khi policy muốn 300 **giây**.

## 10. Cache-aside và race condition khi revoke

Cache-aside trông đơn giản:

```text
record = cache.get(key)
if record == MISS:
    record = database.get(key)
    cache.set(key, record, ttl)
return record
```

Nhưng nếu có concurrent revocation, cache có thể **ghi lại trạng thái cũ** sau khi event invalidation đã đến.

### 10.1. Một race điển hình

```text
T0  AS Node A cache miss; bắt đầu đọc DB, thấy token active v=4.
T1  AS Node B revoke token; DB commit revoked v=5.
T2  Node B xóa cache entry / phát invalidation.
T3  Node A hoàn tất đọc v=4 và ghi lại active vào cache.
T4  Introspection mới lấy v=4 từ cache, trả active=true.
```

**Chỉ xóa cache khi revoke không xử lý được race trên.** Nếu positive cache TTL là 60 giây, token vừa bị thu hồi có thể bị AS báo active thêm một khoảng đáng kể.

### 10.2. Cơ chế hạn chế

Tùy mức SLO, có thể kết hợp:

- **Monotonic version:** mỗi thay đổi trạng thái tăng `state_version`; cache từ chối overwrite bằng phiên bản thấp hơn.
- **Tombstone/revocation marker:** giữ dấu hiệu revoked đủ lâu để chặn entry active cũ; marker phải có thứ tự đáng tin.
- **Atomic compare-and-set (CAS):** ghi cache có kiểm version/epoch thay vì blind `SET`.
- **Durable invalidation event:** gửi qua outbox/stream có thể replay, có consumer idempotent; không chỉ dựa vào một pub/sub best effort khi yêu cầu chặn nhanh.
- **Short bounded TTL:** giảm cửa sổ sai khi sự kiện bị trễ/mất.
- **Authoritative check cho hành động nhạy cảm:** nếu yêu cầu thu hồi gần tức thì, đường read bắt buộc kiểm nguồn trạng thái mạnh hơn hoặc cơ chế online đủ tin cậy.

**Lưu ý:** Chỉ thêm trường `state_version` vào value không tự bảo đảm an toàn. Phải có một **nguồn version/epoch không thể bị entry cũ làm lùi**, và các thao tác compare/update phải bảo toàn thứ tự trong mô hình multi-node/multi-region.

## 11. Thu hồi token cần thay đổi thứ tự ghi nào?

Thu hồi token theo RFC 7009 làm token không còn được AS chấp nhận trước thời điểm hết hạn tự nhiên (khi AS hỗ trợ và token thuộc phạm vi thu hồi phù hợp).

Một luồng khái niệm:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Security Service
    participant AS as Authorization Server
    participant DB as Authoritative Store
    participant K as Token Store Cache
    participant RS as Resource Server
    C->>AS: Revoke access token/grant
    AS->>DB: Ghi trạng thái revoked và version mới
    DB-->>AS: Commit thành công
    AS->>K: Invalidate / ghi tombstone với version mới
    AS-->>C: Phản hồi revocation theo giao thức
    RS->>AS: Introspection sau revocation
    AS->>K: Đọc entry (có kiểm version/marker)
    AS-->>RS: active=false
```

Trong hệ thống phân tán, **đừng tự tuyên bố** response revoke đã bảo đảm mọi RS ngừng chấp nhận token tức thì. Cần tính:

1. Trạng thái authoritative đã commit chưa?
2. Cache tại AS có bị stale không?
3. Cache introspection tại RS còn giữ `active=true` không?
4. Có nhiều region/replica chưa thấy revoke không?
5. Request đã được cho phép trước revocation có đang chạy không?

### 11.1. Xóa entry hay ghi tombstone?

| Cách làm | Lợi ích | Hạn chế |
|---|---|---|
| **Delete cache entry** | Đơn giản, đọc lại authoritative DB ở lần tiếp theo. | Race có thể tái ghi entry active cũ; outage DB khi cache miss. |
| **Tombstone `revoked=true`** | Dấu hiệu âm giúp chặn nhiều stale write; có thể gắn version. | Phải quản lý thời gian giữ, thứ tự ghi và độ tin cậy của marker. |
| **Version/epoch validation** | Ngăn bản ghi cũ ghi đè bản mới nếu CAS đúng. | Đòi hỏi nguồn version có thẩm quyền và cơ chế cập nhật atomic. |
| **Online authoritative revocation check** | Giảm phụ thuộc dữ liệu cache cũ. | Tăng latency, tải và phụ thuộc backend; yêu cầu HA phù hợp. |

### 11.2. Revocation tombstone sống bao lâu?

Nếu token có `expires_at` rõ, tombstone thường cần sống **ít nhất đủ lâu để ngăn bản ghi active cũ được chấp nhận trong toàn bộ cửa sổ token có thể còn hợp lệ**, cộng khoảng thích hợp cho replication/recovery theo policy. Đồng thời không giữ thông tin nhạy cảm vô hạn: thiết kế retention theo rủi ro, audit và yêu cầu pháp lý.

Không nhất thiết mọi hệ thống giữ tombstone riêng cho từng access token: có thể revoke **grant/client epoch**, token family hoặc áp dụng version trên aggregate. Cần chứng minh mọi đường xác minh đều đọc và tôn trọng tín hiệu đó.

## 12. TTL cache, expiration token và thời hạn làm mới

Ba trục thời gian quan trọng:

| Trục | Ý nghĩa | Ví dụ |
|---|---|---|
| **Access token lifetime** | Token được AS cấp còn hiệu lực tối đa bao lâu. | 300 giây. |
| **AS cache TTL** | Bản sao metadata trong token-store cache còn được dùng bao lâu trước khi phải xác minh lại nguồn. | 10 giây. |
| **RS introspection cache TTL** | RS giữ kết quả `active`/metadata từ AS trong bao lâu. | 5 giây. |

Hai TTL cache có thể độc lập. **Không cộng chúng một cách máy móc thành một bảo đảm chính xác** cho độ trễ revoke; phụ thuộc thời điểm entry được tạo, race, replication và chiến lược invalidation. Tuy vậy, khi hai lớp cache không có invalidation, chúng có thể tạo ra **cửa sổ thu hồi chậm dài hơn từng TTL đơn lẻ**.

### 12.1. Minh họa độ trễ qua hai lớp cache

Giả sử:

```text
10:00:00 AS cache đọc trạng thái active=true, TTL 20 giây.
10:00:01 RS introspect AS, cache active=true, TTL 10 giây.
10:00:05 AS authoritative DB ghi revoked.
10:00:11 RS cache hết hạn, gọi AS.
10:00:11 AS cache vẫn active=true (nếu không invalidated).
10:00:11 RS lại cache active=true, TTL 10 giây.
10:00:20 AS cache hết hạn và lần đọc kế tiếp thấy revoked.
10:00:21 RS cache mới hết hạn, gọi AS và thấy active=false.
```

Số mốc chỉ minh họa một **trường hợp stale qua hai tầng**, không phải công thức tính SLA cho mọi hệ thống. Trong kiến trúc có invalidation đúng, RS có thể chặn nhanh hơn. Trong kiến trúc có race hoặc event bị mất, thời gian có thể dài hơn dự tính.

### 12.2. SLO thu hồi là điều kiện kiến trúc

Nếu sản phẩm yêu cầu **RS ngừng chấp nhận access token trong tối đa 5 giây** sau sự kiện revoke được xác nhận, cần kiểm tra **end-to-end**. Một AS cache 20 giây cộng RS cache 10 giây không có cơ chế invalidation đủ mạnh thường không đáp ứng mục tiêu.

Cần đo từ sự kiện commit ở authoritative store đến kết quả request thực tế tại RS, qua mọi node/region. Không chỉ đo cache eviction ở Redis rồi tuyên bố “revoke tức thì”.

### 12.3. Không kéo dài token khi lỗi backend

Khi AS/DB/Redis gặp lỗi, không tăng `expires_at` hoặc phục hồi entry `active=true` đã cũ để cứu availability. **Expiration, revocation và policy bảo mật là giới hạn**, không phải tham số cache có thể sửa tùy tiện.

## 13. Negative caching: khi token không được tìm thấy hoặc inactive

**Negative cache** lưu tạm quyết định không chấp nhận token, ví dụ DB không có record hoặc record đã hết hạn.

### 13.1. Vì sao có thể cần?

Kẻ tấn công có thể gửi rất nhiều chuỗi Bearer ngẫu nhiên để khiến RS gọi introspection và AS liên tục tra database. Negative cache ngắn có thể giảm tải tra cứu lặp lại cùng token không hợp lệ.

Nhưng có các nguy cơ:

- **Cache flooding:** mỗi token ngẫu nhiên tạo một key mới, chiếm bộ nhớ.
- **Information leak:** log hoặc key chứa raw token.
- **False negative:** race khi token vừa phát nhưng chưa hiện ở replica/cache, hoặc một record mới xuất hiện sau negative cache.
- **Nhầm lỗi hệ thống:** database timeout không phải bằng chứng token không tồn tại.

### 13.2. Negative cache hợp lệ và không hợp lệ

| Tình huống | Có được ghi negative cache? | Ghi chú |
|---|---|---|
| Authoritative store xác nhận không có token | Có thể, TTL rất ngắn và giới hạn key count. | Không nên tiết lộ token tồn tại hay không cho bên không được phép. |
| Token đã hết hạn | Có thể, với retention phù hợp. | Không biến lỗi clock thành kết luận vô hạn. |
| Token đã revoked | Có thể lưu tombstone/version âm bền hơn tùy policy. | Cần chống stale positive write. |
| Authoritative DB timeout | **Không coi là token inactive theo mặc định.** | Đây là lỗi không xác minh được. |
| Redis cache miss | **Không.** | Cache miss cần đọc nguồn có thẩm quyền. |
| Introspection client chưa xác thực với AS | **Không.** | Không được đánh giá token trước khi xác thực caller. |

### 13.3. Bảo vệ memory budget

Đặt giới hạn số entry âm, kích thước value, TTL ngắn, admission policy và rate limiting. Trong nhiều trường hợp **lọc request malformed, rate limit và circuit breaker** hiệu quả hơn tạo key cache cho mọi chuỗi token ngẫu nhiên.

## 14. Refresh token storage và rotation đòi hỏi nhất quán mạnh hơn

**Refresh token** không được dùng để gọi RS. Nó được Client dùng tại token endpoint để xin access token mới. Bởi vậy, cache dữ liệu refresh token có yêu cầu khác cache lookup access token.

### 14.1. Đừng xử lý rotation dựa vào cache stale

Với **refresh token rotation**, AS có thể làm refresh token cũ không còn sử dụng được ngay khi một refresh token mới được cấp. Nếu hai request đồng thời đều thấy `refresh_token_A` còn active từ cache, cả hai có thể được chấp nhận và phát hai nhánh token mới trái chính sách.

Một quy trình cần atomicity:

```text
Input:
  refresh_token_A, client_id, current_grant_state

Within authoritative transaction or atomic state transition:
  lock/compare token A status and version
  verify A is current and not used/revoked
  mark A as consumed
  generate successor token B and link to family
  commit new state atomically

After commit:
  publish state/invalidation changes
  respond with newly issued token(s)
```

Tùy AS, Client có thể retry vì mất response, dẫn tới reuse warning; vì thế cần thiết kế **concurrency, idempotency và replay detection** theo đúng security profile. Không tắt rotation hoặc chấp nhận lại token đã dùng chỉ vì thao tác cache bị lỗi.

### 14.2. Khi cache hỏng trong lúc refresh

Nếu không thể xác minh/commit trạng thái refresh token từ nguồn đáng tin, AS không được phát token mới bằng cách dựa vào cache `active=true` đã quá hạn. Lỗi nên được xử lý theo hợp đồng token endpoint, và Client cần retry có giới hạn; không suy rằng mọi lỗi `invalid_grant` là lỗi credential Client.

### 14.3. Access token và refresh token không dùng chung cache policy

| Tiêu chí | Access token lookup | Refresh token rotation |
|---|---|---|
| Loại truy vấn | Thường đọc để introspect/xác minh. | Đọc **và thay đổi trạng thái** có yêu cầu không dùng lại. |
| TTL có thể giới hạn ngắn? | Có, theo policy revocation. | Có thể cache metadata phụ trợ nhưng không thay phép kiểm atomic authoritative. |
| Mức consistency | Cần đáp ứng giới hạn stale và SLO revoke. | Cần chống double-use/replay, thường có state transition atomic. |
| Cache miss | Đọc authoritative store. | Đọc/khóa/commit trạng thái authoritative. |
| Cache stale | Có thể báo active nhầm sau revoke. | Có thể tạo **hai successor token** hoặc bỏ sót reuse detection. |

## 15. Thực thi với Redis: nguyên tắc và ví dụ

Redis là lựa chọn phổ biến cho token-store cache vì truy cập nhanh và hỗ trợ TTL. Tuy nhiên Redis **không tự mang lại consistency của cơ sở dữ liệu nguồn**, kể cả khi cung cấp lệnh atomic cho một key.

### 15.1. Ví dụ cache entry metadata

```text
Key:
  token-state:v3:issuer-main:<hmac-digest>

Value:
  {
    "kind": "access_token",
    "expires_at": 1893456000,
    "revoked_at": null,
    "state_version": 6,
    "scope": ["tasks:read"],
    "aud": ["https://tasks-api.example.com"]
  }

Cache TTL:
  min(configured_max_ttl, token_remaining_lifetime)
```

**Không đưa raw bearer token vào key hoặc value** trừ khi một mô hình bảo mật đặc biệt đòi hỏi và được review. Những metadata nhạy cảm còn lưu trong value phải được hạn chế truy cập và có retention phù hợp.

### 15.2. Lệnh TTL minh họa

```text
# Pseudocode Redis CLI, không chạy trực tiếp với token thật.
SET token-state:v3:issuer-main:<digest> <serialized-metadata> EX 10
TTL token-state:v3:issuer-main:<digest>
DEL token-state:v3:issuer-main:<digest>
```

- `EX 10` là TTL **10 giây**.
- `PX 10` là TTL **10 mili-giây**, không phải 10 giây.
- `DEL` xóa entry nhưng **không tự chặn** một cache miss đang đọc bản ghi active cũ rồi ghi lại entry.
- `TTL`/`PTTL` giúp kiểm tra deadline của entry; **không** thay `expires_at`/`revoked_at` của token.

Lệnh Redis là **minh họa cú pháp và tư duy TTL**, không phải giải pháp end-to-end cho revocation. Production cần TTL computation, validation, versioning và error handling.

### 15.3. Redis eviction policy

Khi Redis thiếu bộ nhớ, eviction policy có thể xóa entry cache **trước TTL**. Nếu authoritative DB còn sẵn, đây thường là cache miss và AS đọc DB rồi có thể nạp lại entry.

Nếu Redis là **token store duy nhất**, eviction có thể làm mất trạng thái token và không thể tự phục hồi. Hệ thống phải quyết định chính sách memory/durability như một **authoritative security store**, không coi eviction là vô hại.

### 15.4. Redis replication không đồng nghĩa strong consistency

Một write thành công trên primary không bảo đảm mọi replica ngay lập tức đã có trạng thái revoked; đọc từ replica trễ có thể thấy entry active cũ. Khi cần revocation SLO chặt, phải phân tích replication/failover và read-routing. Không coi `WAIT` hoặc một acknowledger replication là bảo đảm consensus/durability tuyệt đối ngoài đặc tả vận hành.

## 16. Phân tán, multi-region và chống dữ liệu cũ sống lại

Với AS triển khai nhiều zone/region, token store có thể có bản sao và cache ở từng vùng. Độ trễ mạng, failover và conflict resolution ảnh hưởng trực tiếp tới đánh giá token.

### 16.1. Ba nguồn stale thường gặp

1. **Stale cache:** entry cũ còn TTL và chưa nhận invalidation.
2. **Stale replica:** cache miss nhưng DB read replica chưa thấy write revoke.
3. **Stale response:** read trước revoke hoàn tất sau event và overwrite cache mới.

Khi đo “AS introspection sau revoke”, phải test **tất cả đường đọc** có thể được load balancer chọn, không chỉ endpoint nối vào node vừa ghi revoke.

### 16.2. Chiến lược đồng bộ

- Phân vùng token theo issuer/tenant/region có chủ đích; các token nhạy cảm có thể cần routing tới nguồn có thẩm quyền.
- Dùng **monotonic version hoặc revocation epoch** trong authority; các consumer không được áp phiên bản cũ hơn.
- Sự kiện invalidation nên có **durable delivery, retry và idempotency** khi cần SLO chặt.
- Có thể dùng outbox pattern để giữ sự kiện trong cùng transaction với thay đổi state, rồi phát/replay tới cache consumers.
- TTL ngắn giúp giới hạn dữ liệu cũ khi event bị mất, nhưng **không bù được** một source of truth không nhất quán.
- Khi không đạt được mức nhất quán bắt buộc, **fail closed** thay vì chấp nhận trạng thái active cũ không còn đáng tin.

### 16.3. Recovery và rollback

Backup restore có thể đưa token record từng bị revoke về trạng thái active nếu chỉ khôi phục snapshot cũ. Cần quy trình giữ/áp lại revocation log, token family state, epoch hoặc từ chối những token có trạng thái không thể chứng minh.

**Không tự coi “restore thành công” nghĩa token cũ được chấp nhận an toàn.** Recovery phải test các trường hợp expired/revoked để tránh resurrect token.

## 17. Khi token store cache hoặc database gặp sự cố

Điều quan trọng là phân biệt **cache không khả dụng** và **nguồn trạng thái có thẩm quyền không khả dụng**.

| Sự cố | Cache/store topology | Hành vi phù hợp |
|---|---|---|
| Redis cache timeout, DB khỏe | DB là nguồn sự thật. | Bỏ qua cache, đọc DB theo timeout/circuit breaker; ghi cache sau nếu an toàn. |
| Cache miss, DB khỏe | DB authoritative. | Đọc DB, xác minh state, có thể nạp cache với TTL giới hạn. |
| Cache miss, DB lỗi | Không có bằng chứng authoritative. | Không trả `active=true`; fail closed theo policy. |
| Cache hit dương, DB lỗi | Cache đang lưu metadata. | Chỉ sử dụng nếu **chính sách cho phép** và entry còn tin cậy/TTL/SLO; không kéo dài stale-on-error. Với hard-revocation SLA có thể phải từ chối. |
| Redis chính là authoritative store và không khả dụng | Không có kho nguồn thay thế. | Không đánh giá token bằng phỏng đoán; fail closed, kích hoạt DR/HA. |
| L2 cache có `active=true` cũ sau revoke | Invalidation/consistency lỗi. | Không cho dữ liệu cũ ghi đè version mới; áp TTL, marker, authoritative checks. |
| RS introspection cache miss và AS lỗi | RS không có bằng chứng còn hiệu lực. | RS fail closed; lỗi API `5xx` thích hợp, không tự cho token hợp lệ. |

**Fail closed** nghĩa không cho phép request được bảo vệ khi thiếu bằng chứng hiệu lực. Không nhất thiết **mọi lỗi đều trả `401 invalid_token`**: timeout/5xx của AS có nghĩa “không xác minh được”, khác với token `active=false`.

### 17.1. Lỗi AS introspection: đừng trả `active=false` nếu chưa tra được token

RFC 7662 mô tả `active=false` như kết luận token không hoạt động theo đánh giá của AS. Nếu authoritative store hoàn toàn không đáp ứng, AS chưa có đủ bằng chứng để đánh giá. Thiết kế nên phản hồi **lỗi dịch vụ thích hợp** và telemetry rõ, không ghi âm cache `active=false` như thể đã xác minh token không tồn tại.

### 17.2. RS nên phản ứng thế nào?

Khi RS gọi introspection:

- HTTP thành công với `{"active":false}` → token không được chấp nhận, thường `401 invalid_token` ở API.
- HTTP thành công với `{"active":true}` và metadata đủ tin cậy → tiếp tục kiểm audience, scope, thời hạn và quyền trên dữ liệu.
- HTTP timeout/401 do credential RS sai/5xx/JSON lỗi → **chưa có kết quả xác minh**; nếu không có cache RS hợp lệ thì fail closed và trả lỗi dịch vụ như `503` khi phù hợp.

Không truyền lỗi nội bộ/credential của AS, thông tin token store hay stack trace cho Client gọi API.

## 18. Bảo vệ dữ liệu token store cache

Cache metadata bảo mật không nên được xem như một kho “tạm nên ít quan trọng”. Các yêu cầu chính:

### 18.1. Quyền và kênh truy cập

- Redis/DB chỉ được truy cập từ mạng tin cậy; ACL và danh tính service được giới hạn theo chức năng.
- Dùng TLS khi truyền dữ liệu qua mạng, kể cả giữa cache nodes nếu hạ tầng hỗ trợ và yêu cầu.
- Bảo vệ credential Redis/DB trong secret manager; có rotation và kiểm toán.
- Mã hóa at rest hoặc các cơ chế bảo vệ storage theo phân loại dữ liệu/kiến trúc.
- Nếu nhiều tenant dùng chung Redis, thiết kế phân vùng logical/physical phù hợp với rủi ro.

### 18.2. Giảm thiểu dữ liệu

- Cache **chỉ metadata cần thiết** cho đường đọc; không cache refresh token thô hoặc bí mật Client trong cấu trúc dễ đọc.
- Tránh đưa `sub`, `username`, nguyên request/response introspection và raw token vào log.
- Nếu cần correlate request, dùng ID hoặc digest có khóa được kiểm soát, không dùng token thô làm label.
- Xem xét thời gian retention và quyền xóa dữ liệu cá nhân; TTL không thay toàn bộ yêu cầu quản trị dữ liệu.

### 18.3. Bảo vệ cache khỏi đầu vào không tin cậy

- Giới hạn độ dài Bearer token, kích thước request, body introspection và thời gian xử lý.
- Tính cache key một cách deterministic nhưng không cho người gọi điều khiển namespace/issuer không được phê duyệt.
- Áp dụng rate limit và admission policy để tránh attacker bắn vô số token rác vào negative cache.
- Không deserialize object không tin cậy theo cách có thể thực thi code hoặc gây tiêu tốn tài nguyên.
- Kiểm schema/version của entry trước khi dùng; không tin cache value malformed là token active.

## 19. Cache stampede, hot keys và tối ưu hiệu năng

Trong hệ thống lớn, nhiều request có thể cùng introspect một token hoặc hàng nghìn token hết hạn cache cùng thời điểm.

### 19.1. Cache stampede

Giả sử một token được dùng bởi 100 request đồng thời; cache entry hết hạn cùng lúc khiến cả 100 request đọc DB. Các biện pháp có thể gồm:

- **Single-flight/request coalescing:** một read authoritative cho cùng key; các request khác chờ kết quả trong deadline cho phép.
- **Jitter TTL có kiểm soát:** tránh hàng loạt entry hết hạn đồng thời, nhưng không được vượt token expiration hoặc revocation SLO.
- **Bounded concurrency:** giới hạn số read DB đồng thời và queue length.
- **Backpressure:** giảm tải đầu vào, timeout và circuit breaker.
- **Batch read** khi phù hợp, nhưng không trộn các token khác issuer/tenant hoặc bỏ permission checks.

Nếu dùng **lock** để chống stampede, lock chỉ hỗ trợ hiệu năng; nó không được trở thành cơ chế sole correctness cho refresh token rotation. Timeout của lock không có nghĩa token đã hợp lệ.

### 19.2. Hot key

Một service-to-service token có thể được dùng rất nhiều lần. L1 cache giảm lượt Redis và introspection cache RS giảm lượt AS. Tuy nhiên nếu mọi nơi giữ `active=true` quá lâu, SLO thu hồi có thể bị phá vỡ. Phải tối ưu theo **latency + consistency + security**, không chỉ theo hit rate.

### 19.3. Chọn metadata value nhỏ

Giảm kích thước cache entry bằng cách giữ dữ liệu cần cho đánh giá token. Không cache toàn bộ user profile, permission matrix hoặc audit history trong mỗi token entry nếu không cần; các dữ liệu động này có vòng đời/invalidation riêng.

## 20. Capacity planning: đo tải và ước lượng bộ nhớ

Các phép tính sau là **ước lượng vận hành**, không phải thông số chuẩn OAuth.

Giả sử:

```text
Introspection traffic tới AS:      10 000 req/s
Token-store cache hit rate:        90%
DB lookup rate ước tính:           ~1 000 req/s
Cache metadata payload trung bình: 500 bytes
Số entry đang giữ:                 1 000 000
Chỉ riêng serialized payload:      ~500 MB
```

**500 MB chỉ là dung lượng payload lý thuyết**, không bao gồm key, metadata allocator, Redis object overhead, replication, index, persistence, fragmentation, hoặc yêu cầu headroom. Hãy đo trên dữ liệu/phiên bản Redis thật.

Khi cache hit rate cao nhưng revocation latency vượt mục tiêu, **đừng tăng TTL để đạt KPI hit rate**. Cần tối ưu kiến trúc invalidation/consistency hoặc chi phí truy vấn authoritative.

### 20.1. Công thức gần đúng

```text
miss_rate = 1 - hit_rate
authoritative_read_rps ~= cacheable_read_rps * miss_rate

approx_payload_bytes = avg_entry_payload_bytes * entry_count
actual_memory = approx_payload_bytes + cache_implementation_overhead
```

Công thức giả sử request tương đối độc lập; stampede và key distribution có thể làm DB read thực tế vượt xa tính toán. Load test phải dùng **phân bố token hot/cold, refresh/revoke và cache flush** phù hợp.

## 21. Quan sát và cảnh báo cache token store

Các chỉ số nên tách theo **AS token-store cache** và **RS introspection cache**:

| Nhóm | Metric gợi ý | Vì sao quan trọng |
|---|---|---|
| Cache AS | `token_store_cache_hit_rate` / miss rate | Đánh giá giảm tải database. |
| Cache AS | Lookup p50/p95/p99 | Phát hiện latency, contention, network overhead. |
| Authoritative store | Read/write latency và error rate | Xác định điểm nghẽn nguồn sự thật. |
| Invalidation | Số event thành công, thất bại, retry, lag | Đánh giá độ tươi sau revoke. |
| Version | Số lần phát hiện stale write/old version | Kiểm chứng biện pháp chống race. |
| Revocation | Thời gian AS commit revoke → AS trả inactive | Đo độ trễ trong tầng AS. |
| End-to-end | AS commit revoke → các RS ngừng chấp nhận | Đo đúng SLO bảo mật. |
| Token time | Số trường hợp cache entry vượt expiration | Phát hiện bug TTL/clock. |
| Negative caching | Key count, hit rate, eviction và saturation | Phát hiện cache flooding. |
| RS introspection | Hit/miss, timeout, tỷ lệ `active=false` | Phân biệt AS load và lỗi token. |
| Infrastructure | Memory, eviction, replication lag, failover | Phát hiện nguy cơ mất dữ liệu/cũ dữ liệu. |
| Security | Số lỗi cross-tenant/issuer partition | Phòng token substitution và lộ metadata. |

Log sự kiện có thể chứa **request ID, operation, outcome, issuer partition, cache layer, state version, latency và reason code**. Không log raw access/refresh token, HMAC key hoặc credential DB/Redis. Với `sub`, `jti` và tenant ID, chỉ ghi khi policy cho phép và không tạo metric label có cardinality vô hạn.

### 21.1. Alert theo mục tiêu bảo mật, không chỉ uptime

Một AS trả `active=true` nhanh nhưng nhầm token đã revoke có thể nguy hiểm hơn AS tạm trả lỗi vì không xác minh được. Cần alert cho:

- Revocation SLO bị vượt.
- Version stale overwrites hoặc out-of-order invalidation tăng.
- Cache dữ liệu expired vẫn được dùng.
- Failover/restore làm xuất hiện token/grant đã revoked.
- RS hoặc issuer/tenant có response metadata không phù hợp hợp đồng.
- Authenticated introspection call thất bại bất thường.

## 22. Case study: hệ thống Tasks API với cache token store

### 22.1. Bối cảnh

Hệ thống minh họa:

- AS: `https://auth.example.com`.
- Tasks API: `https://tasks-api.example.com`.
- Billing API: `https://billing-api.example.com`.
- Token store authoritative: database có trạng thái access token, grant và refresh token.
- AS dùng Redis cache token metadata **tối đa 15 giây**.
- Tasks RS cache introspection **tối đa 5 giây**.
- Access token có lifetime minh họa **300 giây**.
- AS phát opaque token, mỗi RS introspect bằng credential riêng.

### 22.2. Luồng bình thường

1. `tasks-web` được AS cấp access token với `aud=tasks-api`, `scope=tasks:read`, `exp` sau 300 giây.
2. AS commit record và có thể populate Redis entry theo TTL 15 giây.
3. Client gọi `GET /tasks`.
4. RS introspect qua HTTPS; AS đọc cache nếu entry hợp lệ và kiểm token state.
5. AS trả `active=true` cùng metadata đủ tin cậy.
6. RS kiểm issuer/audience/scope/quyền project; kết quả introspection có thể được cache 5 giây.
7. Client nhận dữ liệu **chỉ của task được phép**.

### 22.3. Token bị thu hồi

Giả sử AS revoke token lúc 10:00:07. Nếu AS chỉ xóa Redis entry mà một read stale ghi lại active ở 10:00:08, introspection tiếp theo có thể báo token active sai. Nếu RS còn cache `active=true`, request có thể không chạm AS.

**Khắc phục:** commit revoked state, cơ chế version/tombstone hoặc recheck có bảo đảm, invalidation đáng tin, giới hạn TTL hai lớp và test end-to-end. Chỉ nhìn Redis entry bị xóa là chưa đủ chứng minh token không còn được chấp nhận ở mọi API.

### 22.4. Cache AS không khả dụng

Nếu Redis hỏng nhưng authoritative DB hoạt động, AS có thể bypass cache và đọc DB. Điều này giữ correctness nhưng làm DB load tăng; hệ thống cần timeout, connection pool và rate limit. Nếu DB cũng hỏng, AS không có nguồn xác minh mới thì **không trả `active=true` bằng phỏng đoán**.

### 22.5. Cùng token gọi Billing API

Dù AS cache metadata chính xác và token `active=true`, Billing API phải từ chối vì `aud` chỉ Tasks API. **Cache token store không thay audience validation.** Tương tự, token `tasks:read` không thể xóa task thiếu `tasks:delete`.

### 22.6. Refresh rotation cạnh tranh

Hai pod Client cùng dùng một refresh token để xin access token mới. Dù cả hai đọc metadata từ Redis cache đều thấy còn hoạt động, AS phải dùng **atomic authoritative state transition** để chỉ một thao tác hợp lệ theo policy; request còn lại phải được xử lý phù hợp, không thể cùng tiêu thụ token cũ theo hai nhánh độc lập.

## 23. Ma trận kiểm thử cache token store

| Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Issuance | AS commit token rồi populate cache. | RS introspect ngay sau issuance có kết quả nhất quán theo policy. |
| Issuance failure | DB commit thất bại, cache ghi thành công hoặc chưa ghi. | Không trả token như đã phát hành; không để entry chưa commit được xem active. |
| Cache hit | Token active, entry hợp lệ. | Metadata đúng; AS vẫn kiểm expiry và trạng thái bắt buộc. |
| Cache miss | DB record active. | Đọc DB và trả metadata chính xác, có thể nạp cache. |
| Unknown token | Authoritative DB không có record. | `active=false`, không trả trạng thái dương. |
| Token expired | Cache entry còn nhưng `expires_at` đã qua. | `active=false`, không kéo dài lifetime. |
| Token revoked | DB revoked, cache đã invalidated. | Introspection trả `active=false`. |
| Race stale write | Read active bắt đầu trước revoke và ghi sau invalidation. | Version/tombstone ngăn tái tạo active cũ theo policy. |
| Mất invalidation | Event không đến một node. | TTL/recheck dự phòng giới hạn stale theo SLO đã cam kết. |
| AS L1 stale | Pod A revoked, pod B còn L1 active. | Không chấp nhận ngoài SLO. |
| Multi-region lag | Replica chưa nhận revoked version. | Không báo active trái policy; routing/recheck đáp ứng consistency yêu cầu. |
| Cache TTL > token remaining | Token còn 3 giây, config cache 30 giây. | Không dùng trạng thái dương quá 3 giây. |
| Sai đơn vị Redis | `PX` bị dùng thay `EX`. | Test phát hiện TTL bất thường. |
| Negative cache on unknown | Token ngẫu nhiên lặp lại. | Giảm DB read với memory bound; không lộ raw token. |
| Negative cache on outage | DB timeout. | **Không** tạo `active=false` như một quyết định đã xác minh. |
| Key collision/partition | Token từ tenant/issuer khác. | Không tái sử dụng metadata sai miền tin cậy. |
| HMAC key rotation | Cache key version thay đổi. | Cache miss/reload đúng; không cần lộ raw token. |
| Redis eviction | Entry mất trước TTL. | DB authoritative đọc lại; không cấp quyền từ cache miss. |
| Redis unavailable | DB còn hoạt động. | AS bypass cache an toàn, có cảnh báo và hạn chế tải. |
| Database unavailable | Cache miss. | Không xác minh được; fail closed. |
| DB unavailable/cache hit | Cache dương còn hạn. | Chỉ dùng theo policy nhất quán/revocation SLO; không stale-on-error ngoài policy. |
| Restore backup | Snapshot trước lúc revoke. | Token từng revoke không sống lại nhờ revocation log/epoch/recovery policy. |
| Refresh rotation | Hai request đồng thời tiêu thụ token cũ. | Không phát hai successor không hợp lệ; có kiểm replay. |
| Revocation grant | Thu hồi grant ảnh hưởng nhiều access token. | Introspection từng token phản ánh trạng thái grant đúng policy/cache. |
| RS cache | RS vẫn giữ active khi AS đã revoked. | Độ trễ chặn token end-to-end nằm trong SLO. |
| Audience mismatch | Token Tasks được gửi tới Billing. | Billing từ chối, dù AS cache hit và active=true. |
| Scope insufficient | Token read dùng API delete. | RS `403 insufficient_scope` khi token hợp lệ nhưng thiếu scope. |
| Introspection auth failure | RS credential sai. | AS từ chối caller; RS fail closed, không suy token revoked. |
| Cache flooding | Rất nhiều opaque token ngẫu nhiên. | Rate limit/admission/memory budget ngăn DoS. |
| Observability | Có lỗi revoke/cache lag. | Có metrics/correlation ID nhưng không log secrets. |

### 23.1. Test concurrency thay vì chỉ test happy path

Các race đáng mô phỏng có kiểm soát:

```text
Test A:
  pause DB read sau khi lấy active v=4
  revoke token và commit v=5
  invalidate cache
  resume DB read v=4 -> thử cache write
  assert cache không hồi sinh v=4

Test B:
  2 refresh requests cùng version token
  assert một atomic transition đúng policy
  assert reuse/replay được xử lý và audit

Test C:
  AS cache TTL 15 giây, RS cache TTL 5 giây
  revoke token ở các offset khác nhau
  đo thời điểm mỗi RS từ chối thực tế
```

Nếu test chỉ xác minh “`GET` sau cache hit nhanh hơn DB” mà không kiểm revoke/expiry/concurrency, chưa đủ để khẳng định cache token store an toàn.

## 24. Checklist review thiết kế

Khi review kiến trúc token storage, có thể đặt các câu hỏi:

1. **Đâu là nguồn sự thật?** Database, Redis authoritative hay token state service? Cache miss sẽ đọc gì?
2. **Token được lưu/tra thế nào?** Opaque entropy mạnh, digest/HMAC, key namespace issuer/tenant, không lộ raw token?
3. **Khi phát token:** trạng thái đã commit trước response chưa? Các replica/AS nodes introspect ngay được không?
4. **Khi cache hit:** AS có kiểm `expires_at`, `revoked_at`, grant và policy hay chỉ tin entry tồn tại?
5. **Khi revoke:** có commit, version/tombstone/invalidation và biện pháp chống stale write?
6. **TTL cache:** có bị chặn bởi expiration và SLO thu hồi không? Có dùng đúng giây/mili-giây?
7. **L1/L2 cache:** invalidation có tới tất cả pod/region không? Nếu mất event, fallback thế nào?
8. **Refresh token:** rotation và replay detection có atomic không? Có dùng cache stale để quyết định?
9. **Negative cache:** có nhầm outage thành inactive và bị cache flooding không?
10. **Cache outage:** có thể bypass sang nguồn sự thật? Khi nguồn sự thật lỗi thì fail closed ra sao?
11. **Backup/restore:** trạng thái revoked có được bảo toàn, ngăn token sống lại không?
12. **RS introspection cache:** TTL và audience/scope checks có làm chậm revocation vượt cam kết không?
13. **Quan sát:** có đo AS revoke → RS reject, cache lag, stale version và sai schema không?
14. **Bảo mật cache:** ACL, TLS, secrets, retention, log redaction và tenant partition đã được kiểm chưa?

Checklist là công cụ review, không phải một mô hình storage bắt buộc. Kiến trúc có thể khác nhau nhưng **các tính chất bảo mật phải được chứng minh qua hành vi và kiểm thử**.

## 25. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có Redis là có cache token store.” | Redis có thể là cache hoặc authoritative store; phải xác định vai trò rõ. |
| “Cache hit nghĩa token active.” | Token còn phải đúng expiry, revocation, grant và policy. |
| “TTL Redis bằng token lifetime.” | TTL cache là độ tươi bản sao; token expiration là giới hạn hiệu lực. |
| “Chỉ cần `DEL` khi revoke là xong.” | Stale in-flight read có thể ghi active trở lại; cần chống race. |
| “Cache AS và cache RS là cùng một cache.” | Chúng nằm ở các tầng khác nhau, có TTL và quyền khác nhau. |
| “Không có cache entry nghĩa token không tồn tại.” | Với cache-aside, phải đọc authoritative store. |
| “DB timeout nghĩa token inactive.” | Đó là lỗi xác minh, không phải bằng chứng token sai. |
| “Giữ cache active cũ khi backend chết sẽ tăng availability vô hại.” | Có thể vượt TTL/revocation SLO; không stale-on-error ngoài policy. |
| “Có `exp` tương lai nghĩa chắc chắn token hợp lệ.” | Token có thể bị revoked, sai audience hoặc thiếu scope. |
| “Negative caching càng dài càng tốt.” | Có thể tạo false negatives, cache flooding và lỗi consistency. |
| “Refresh rotation chỉ cần set cache `used=true`.” | Cần atomic authoritative state transition và chống replay. |
| “Redis replica luôn nhìn thấy revoke ngay.” | Replication/failover có thể trễ; phải thiết kế consistency. |
| “Backup restore không ảnh hưởng token.” | Có thể làm revoked state bị mất nếu thiếu cơ chế phục hồi. |
| “Cứ tăng cache TTL là hệ thống tối ưu.” | Hit rate tăng nhưng độ trễ revoke và rủi ro bảo mật cũng tăng. |
| “Cache metadata thì khỏi kiểm audience/scope tại RS.” | RS vẫn phải kiểm audience, scope và quyền nghiệp vụ cho từng request. |

## 26. Câu hỏi tự kiểm tra

**1.** AS có một database token là nguồn sự thật, Redis chỉ lưu metadata để tăng tốc. Redis cache miss thì AS nên làm gì?  
**Trả lời:** Đọc bản ghi từ database có thẩm quyền, kiểm trạng thái và có thể nạp cache; không suy token active/inactive chỉ từ miss.

**2.** Redis còn entry token nhưng `expires_at` đã qua. Introspection có thể trả `active=true` vì cache còn TTL không?  
**Trả lời:** Không. Token expiration là giới hạn bảo mật; cache không được kéo dài hiệu lực.

**3.** AS đã commit revoked ở DB, xóa Redis key, nhưng một read bắt đầu trước đó ghi active vào Redis sau khi xóa. Đây là lỗi gì?  
**Trả lời:** Race stale write sau invalidation. Cần version/tombstone/CAS hoặc kiểm lại nguồn có thẩm quyền theo SLO, không chỉ `DEL`.

**4.** RS cache introspection 10 giây, AS cache token metadata 20 giây. Có được tuyên bố mọi revoke có hiệu lực toàn hệ thống trong tối đa 10 giây không?  
**Trả lời:** Không. Các lớp cache và timing có thể gây stale qua nhiều bước; phải test đo AS commit revoke → các RS từ chối theo mọi đường đọc.

**5.** AS trả `active=false` khi không có token trong authoritative store. Trường hợp AS DB timeout có nên trả `active=false` tương tự không?  
**Trả lời:** Không nên coi outage là bằng chứng token inactive. Trả lỗi dịch vụ thích hợp, fail closed ở RS khi thiếu cache hợp lệ.

**6.** Hai request refresh cùng dùng token A và cùng đọc `active=true` từ cache. Có thể cả hai phát refresh token kế tiếp không?  
**Trả lời:** Không theo rotation an toàn. Cần atomic state transition/compare-and-swap từ nguồn có thẩm quyền để tránh double use và có chính sách replay detection.

**7.** Redis là nơi duy nhất lưu token. Khi Redis mất dữ liệu do eviction, có thể gọi Redis là cache và bỏ qua không?  
**Trả lời:** Không. Redis đang là authoritative token store; cần tính durability, recovery và hành vi fail closed.

**8.** Một token đúng audience và còn active, nhưng scope chỉ `tasks:read`; Client gửi `DELETE /tasks/42`. Cache có thể cho phép không?  
**Trả lời:** Không. Cache chỉ tăng tốc metadata/state. RS vẫn phải kiểm scope thao tác và quyền object/tenant.

**9.** Redis key dùng raw Bearer token. Điều gì nguy hiểm?  
**Trả lời:** Token có thể lọt vào logs, snapshots, metrics hoặc công cụ quản trị. Nên dùng key digest/HMAC an toàn và bảo vệ cache value/credentials.

**10.** Sau khi restore snapshot DB trước lúc revoke, token cũ bị đánh dấu active. Hệ thống cần gì?  
**Trả lời:** Cơ chế phục hồi revocation log/tombstone/version/epoch hoặc fail closed với trạng thái không thể chứng minh, tránh token revoked sống lại.

## 27. Tài liệu tiêu chuẩn và liên hệ

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): cấp access/refresh token, scope, Client authentication và token lifetime.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): dùng Bearer token ở RS, bảo vệ token và lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint introspection, `active` và metadata. Chuẩn này không bắt buộc AS phải dùng Redis hay database cụ thể.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn và yêu cầu thiết kế nhất quán các tầng trạng thái.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): so sánh metadata/verification của JWT access token với opaque token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource đích mà AS cần ràng buộc khi phát token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): quản lý token, refresh rotation và các thực hành giảm rủi ro OAuth.
- [Redis documentation — Key expiration](https://redis.io/docs/latest/develop/use/keyspace/): cách quản lý key expiration, TTL và ảnh hưởng vận hành. Đặc tả Redis chỉ giải quyết storage behavior, **không tự thay thế** OAuth token validation.

**Kết luận:** Cache token store ở Authorization Server giúp giảm độ trễ tra cứu opaque token, nhưng phải được thiết kế như **bản sao có giới hạn của trạng thái có thẩm quyền** — hoặc được vận hành như một authoritative store thực sự nếu đó là vai trò của Redis. Mỗi lần introspection, AS phải đánh giá **expiration, revocation, grant và metadata**, không dựa vào cache hit để cho token active. Invalidation cần chống race và trễ replication; refresh rotation cần state transition atomic; cache outage không được làm mất nguyên tắc **fail closed**. Cuối cùng, Resource Server vẫn phải kiểm **audience, scope và quyền dữ liệu**, kể cả khi AS token-store cache và RS introspection cache đều hoạt động tốt.
