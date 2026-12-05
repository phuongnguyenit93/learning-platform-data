# Ngăn đọc chéo người dùng và chéo đơn vị thuê

Một hệ thống SaaS có thể phục vụ hàng nghìn công ty (đơn vị thuê, *tenant*) và hàng triệu người dùng qua cùng một cụm Spring Boot, Redis và PostgreSQL. Nếu ứng dụng cache kết quả `GET /orders/42` dưới key `order:42` mà không phân biệt tenant, **người dùng của tenant B có thể nhận bản order 42 của tenant A**. Nếu cache dữ liệu hồ sơ theo `userId` nhưng bỏ qua trạng thái ủy quyền, một người đã bị thu hồi quyền vẫn có thể đọc thông tin chỉ vì object còn trong Caffeine hoặc Redis.

Đây là **lỗi bảo mật do thiết kế phạm vi dữ liệu**, không phải chỉ là “cache chưa được làm mới”. TTL ngắn không bảo đảm chống rò rỉ: trong vài giây tồn tại, response vẫn có thể chứa thông tin người dùng hoặc giao dịch của người khác. Các tầng cache càng nhiều — browser/CDN, Spring Cache, Caffeine, Redis, Hibernate hay query cache — càng phải giữ một **ranh giới quyền nhất quán**.

Bài **“Ngăn đọc chéo người dùng và chéo đơn vị thuê”** thuộc chương **Bảo mật**, module **DATA_CACHING**. Mục tiêu là thiết kế cache giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; hiểu cách dùng **cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis và Spring Cache** mà không làm yếu kiểm soát truy cập. Nội dung triển khai từ mô hình đe dọa, tenant/user scopes, key construction, authorization trên cache hit, quyền thay đổi, HTTP/CDN, các khung Spring, kiểm thử và vận hành.

## 1. Một cache hit có thể trở thành sự cố an toàn thông tin

Giả sử hai tenant có cùng mã nghiệp vụ nội bộ:

```text
Tenant A:
    orderId=42
    customer="An"
    totalMinor=2500000

Tenant B:
    orderId=42
    customer="Bình"
    totalMinor=710000
```

Một cache-aside nguy hiểm:

```text
GET tenant=A, orderId=42
    -> Redis MISS
    -> SELECT ... WHERE tenant_id=A AND order_id=42
    -> Redis SET order:42 = A's order

GET tenant=B, orderId=42
    -> Redis HIT order:42
    -> API trả A's order cho người của B
```

Dù mỗi truy vấn PostgreSQL đều có `WHERE tenant_id = ...`, nhánh **cache hit không truy vấn PostgreSQL**, nên bảo vệ ở tầng SQL không được áp dụng cho lần đọc thứ hai.

### Mấu chốt

**Mọi giá trị cache được tái sử dụng phải hợp lệ với principal, tenant, permission scope và representation hiện hành của request.** Cần cả *partitioning* (không trộn key/value) lẫn *authorization* (quyền truy cập luôn được thực thi). Thiếu một trong hai vẫn có thể rò rỉ dữ liệu.

## 2. Phân biệt tenant, principal, resource owner và audience

Các khái niệm thường bị gộp nhầm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tenant** | Đơn vị tổ chức có không gian dữ liệu và chính sách riêng | Công ty A, công ty B |
| **Principal** | Chủ thể đã được xác thực và đang gửi request | User U-15, service account S-8 |
| **Resource owner** | Chủ sở hữu nghiệp vụ của đối tượng | Merchant M-21 thuộc tenant A |
| **Authorized scope** | Tập object/field/operation mà principal được quyền sử dụng | Xem đơn của shop M-21, không xem shop khác |
| **Role** | Một phần thông tin góp vào quyết định quyền | Viewer, finance-admin |
| **Policy version** | Thế hệ quy tắc/permission được dùng để ra quyết định | acl-v7 |
| **Representation** | Nội dung cụ thể server trả cho audience | Admin view gồm PII, public view đã ẩn PII |

Một người dùng **có thể là thành viên của nhiều tenant**, và trong cùng tenant chỉ được xem một số merchant hoặc project. Vì vậy key `tenantId:resourceId` có thể đủ để phân chia **data tenant-wide đã được phép dùng chung**, nhưng **chưa đủ** cho dữ liệu theo merchant/actor/field visibility.

### Ví dụ scope thay đổi

```text
User U là thành viên tenant A:
    finance role: xem giá mua, doanh thu, số tài khoản nhận tiền

User V cũng là thành viên tenant A:
    support role: xem mã đơn, trạng thái, không xem giá mua
```

Nếu hai người cùng nhận `orderDetails:t:A:id:42` nhưng payload cache chứa PII và giá mua, chỉ một key tenant-level là **không đủ**. Hoặc phải **cache bản projection được phép chia sẻ** và lọc field sau khi xác minh quyền, hoặc partition representations theo **effective visibility policy**.

## 3. Ba loại rò rỉ cần chống cùng lúc

1. **Cross-tenant read:** tài nguyên tenant A bị trả cho tenant B.
2. **Cross-user read:** dữ liệu chỉ thuộc U1 bị trả cho U2 trong cùng tenant.
3. **Cross-privilege read:** người có quyền ít hơn nhận projection do người quyền cao hơn tạo/cached.

```mermaid
flowchart TD
    R[Request: principal, tenant, resource, view] --> A[Authentication]
    A --> B[Kiểm membership và authorization]
    B -->|DENIED| X[403/404 theo chính sách, không đọc protected cache]
    B -->|ALLOWED| C[Chọn representation theo effective scope]
    C --> K[Build canonical scoped cache key]
    K --> H{Cache lookup}
    H -->|HIT đủ mới/đúng scope| OUT[Trả representation]
    H -->|MISS/INVALID| L[Scoped source load]
    L --> DB[(PostgreSQL tenant predicates/RLS)]
    DB --> P[Projection + policy-safe cache put]
    P --> OUT
```

Không có bước nào trong sơ đồ được bỏ qua chỉ vì Redis hoặc Caffeine trả HIT. **HIT là một kết quả kỹ thuật**, không phải giấy phép bảo mật.

## 4. Threat model: kẻ tấn công có thể làm gì?

Một người dùng độc hại không cần quyền quản trị Redis để khai thác cache:

- Tạo object có cùng ID nghiệp vụ với object ở tenant khác.
- Đổi tenant ID qua query parameter, HTTP header hoặc GraphQL variable.
- Gửi nhiều request có filter khác nhau để gây va chạm key.
- Gửi hai request song song lúc cache cold để khai thác race context.
- Sau khi mất quyền, tiếp tục yêu cầu một object đã được cache.
- Thay đổi locale/media type để nhận nhầm representation.
- Thử đo sự khác nhau giữa cache hit/miss qua latency.
- Dùng danh sách/search count để suy luận sự tồn tại của record không được phép xem.
- Khai thác một CDN đang cache response private dưới public URL.
- Tận dụng worker/background job còn giữ tenant context của tác vụ trước.

Với đối tượng có quyền nội bộ, các lỗi khác cũng có thể xảy ra: custom serializer vô tình lưu PII, snapshot từ tenant A bị dùng lại cho tenant B, hoặc một cache admin script xóa/publish sai namespace.

**Mục tiêu bảo vệ:** dù key trùng, cache ấm/lạnh, quyền đổi hoặc backend lỗi, ứng dụng không được trả data ngoài scope hiện tại.

## 5. Xác định tenant từ nguồn đã xác thực

Một request:

```http
GET /api/tenants/tenant-B/orders/42 HTTP/1.1
Authorization: Bearer <redacted>
X-Tenant-ID: tenant-A
```

Không được mù quáng lấy `X-Tenant-ID` làm tenant đang được phép truy cập. Tenant ID xuất hiện trong URL/header/body thường chỉ là **thông tin do caller yêu cầu**, chưa được ủy quyền.

Đường xử lý đúng:

1. Xác thực token/session/service identity bằng cơ chế phù hợp.
2. Kiểm principal được quyền **chọn tenant B** ở thời điểm request.
3. Kiểm principal được phép đọc order 42 và view yêu cầu.
4. Tạo `AuthorizedScope`/`AuthorizedQuery` từ thông tin đã xác minh.
5. Dùng **scope được cấp quyền** để tạo cache key và truy vấn nguồn.

### Quyền đa tenant không có nghĩa quyền tất cả tenant

Một admin có thể có quyền ở tenant A và C nhưng không ở B. Chỉ thấy claim `roles:["ADMIN"]` không đủ kết luận admin mọi tenant. Role và membership thường gắn với tenant/resource scope.

**Bảo vệ nguồn tenant ID phải diễn ra trước cả cache key generation nếu key có thể khiến ứng dụng vô tình đọc nhầm namespace**.

## 6. Quy tắc thiết kế: authorization trước cache lookup

Sai:

```java
@Cacheable(cacheNames = "order", key = "#orderId")
public OrderDetails read(UserPrincipal principal, UUID orderId) {
    authorization.assertCanRead(principal, orderId);
    return repository.load(orderId);
}
```

Với Spring `@Cacheable`, khi cache hit, **thân method có thể không chạy**, nên `authorization.assertCanRead(...)` bị bỏ qua.

Đúng hơn về kiến trúc:

```text
REST/GraphQL handler
    -> AuthenticatedPrincipal
    -> OrderAuthorizationFacade.view(...)
        -> verify tenant membership and resource permission
        -> choose appropriate representation
        -> ScopedOrderCacheReader.read(authorizedQuery)
            -> cache hit/miss
            -> source fallback
```

Đặt authorization tại một entry point **luôn thực thi trên mỗi request**, không phụ thuộc cache provider. Và bảo đảm các code path khác không gọi thẳng cached reader với một query giả.

### Defense in depth

- Reader kiểm `tenant_id`/scope khi truy vấn nguồn.
- Database row-level security (nếu dùng) hoặc tenant predicate có test.
- Cached value có tenant/scope metadata để kiểm khi trả.
- Key partition theo scope.
- Schema/code review không cho bypass façade.
- Test cả cache hit và miss.

**Tách façade không tự bảo đảm an toàn** nếu bean cached reader được gọi trực tiếp ở nơi khác. Có thể dùng package/module boundaries, interface không export, policy checks ở reader hoặc backend tenant isolation để giảm nguy cơ.

## 7. Dữ liệu tenant-wide và dữ liệu user-specific

Không phải tất cả cache phải chứa user ID.

| Dữ liệu | Scope lưu hợp lý | Điều kiện |
| --- | --- | --- |
| Cấu hình public của một tenant | Tenant ID + config version | Mọi người đọc đều được phép xem bản ấy |
| Product catalog chung trong tenant | Tenant + catalog/view version | Quyền đọc tenant đã được kiểm mỗi request |
| Giá theo merchant contract | Tenant + merchant + contract/visibility | Không chia cho merchant khác |
| Giỏ hàng cá nhân | Tenant + user/cart ID + quyền | Không reuse cho user khác |
| Notification unread count | Tenant + user + filter/window | Không dùng count của user khác |
| Dashboard admin có PII | Tenant + audience/policy scope | Người xem phải có role/permission tương ứng |
| Báo cáo theo team | Tenant + authorized team/report scope | Membership/revocation kiểm trước lookup |
| Public article không personalized | Public shared namespace + representation | Không kèm dữ liệu riêng/ẩn |

Nếu mọi user trong một tenant đọc **chính xác cùng một payload**, việc thêm user ID vào key không tăng bảo mật bằng việc kiểm quyền; nó chỉ có thể nhân số bản sao và giảm hit rate. Ngược lại, nếu payload thay đổi theo user, **thiếu user/visibility scope là lỗi bảo mật**.

### Quy tắc ra quyết định

\[
\text{Reuse}(V, A, B) \text{ an toàn}
\iff
A \text{ và } B \text{ đều được phép thấy cùng representation } V
\]

Phải xét **cả dữ liệu và quyền tại thời điểm đọc**, không chỉ sự giống nhau của ID.

## 8. Chọn ranh giới cache theo dữ liệu được phép chia sẻ

Có hai chiến lược thực tế:

**A. Cache raw tenant-owned entity và tạo representation sau authorization**

```text
Tenant-scoped entity cache
  -> authorized façade
  -> per-request projection/filter/masking
  -> response
```

Ưu điểm: một bản dữ liệu tenant-wide có thể phục vụ nhiều view. Nguy cơ: raw cached entity chứa PII/secret, cần bảo vệ nội bộ rất chặt; không gửi raw entity qua HTTP hoặc logging.

**B. Cache representation đã được lọc cho từng audience**

```text
(tenant, merchant, view, policyVersion)
  -> already-redacted DTO
```

Ưu điểm: cache entry không chứa field mà audience đó không được phép xem. Nguy cơ: view/policy version sai hoặc quyền bị thu hồi khiến representation không còn hợp lệ; cardinality cao khi cá nhân hóa theo user.

**Cả hai đều cần authorization trên mỗi lượt đọc**. Không có chiến lược duy nhất tối ưu cho mọi hệ thống.

## 9. Cache key tối thiểu phải mang đúng identity của câu hỏi

Ví dụ **không an toàn**:

```text
order:42
userProfile:123
report:2026-12-05
dashboard:merchant-17
```

Các key được cải thiện theo business scope:

```text
order:prod:v3:t:tenant-A:order:42
profile:prod:v2:t:tenant-A:u:user-123
report:prod:dv5:t:tenant-A:merchant:17:day:2026-12-05
dashboard:prod:v4:t:tenant-A:scope:finance:merchant:17
```

Đây là **logical shapes**, không phải yêu cầu cache key phải chứa raw tenant/user ID khi có ràng buộc privacy; có thể dùng ID nội bộ không nhạy cảm hoặc opaque deterministic scope identifier.

### Những chiều thường bị quên

- Environment và cache namespace.
- Tenant ID được **authorization chấp nhận**, không phải input tự khai.
- Resource ID với uniqueness scope tương ứng.
- Chủ thể user/merchant/team nếu payload riêng.
- Policy/view/role *đúng với representation*, không chỉ nhãn role.
- Locale, currency, timezone nếu payload khác.
- Projection/schema/serialization version.
- Bộ lọc, sort, pagination, time range.
- Snapshot revision/generation khi key versioned.
- Feature flag/plan tier nếu làm đổi nội dung được phép đọc.

**Không thêm chiều theo cảm tính.** Tách `tenant+user` không thay việc chứng minh mọi field của response thuộc đúng phạm vi đó.

## 10. Collision: vì sao nối chuỗi thiếu cấu trúc có thể rò dữ liệu?

Một key builder tùy tiện:

```java
String key = tenantId + ":" + userId + ":" + resourceId;
```

Nếu các thành phần có thể chứa dấu phân tách và không được escape, hai bộ tuple khác nhau có thể cho cùng key:

```text
tenant = "a:b", user = "c",   resource = "d"
tenant = "a",   user = "b:c", resource = "d"

Cùng string: "a:b:c:d"
```

Hoặc key `t=12,u=3` đụng `t=1,u=23` nếu concat không có delimiter:

```text
"12" + "3" = "123"
"1" + "23" = "123"
```

**Key collision là lỗi tính đúng đắn và có thể là rò dữ liệu.**

Cách tốt:

1. Dùng object `CacheKey` có fields typed.
2. Encode từng thành phần theo dạng không nhập nhằng (length-prefix, escaping ổn định).
3. Chuẩn hóa ID/case chỉ khi business semantics cho phép.
4. Có namespace/version.
5. Nếu hash tuple, dùng serialization canonical ổn định và hashing phù hợp.
6. Test collision bằng tuples có delimiters/Unicode/null.
7. Không dùng `Object.hashCode()` Java để tạo Redis key ổn định nhiều JVM.

**Hash không tự thay authorization**. Nếu hai tuple tạo cùng hash (dù hiếm), vẫn có khả năng sai; chọn kỹ thuật collision-resistant và kiểm scope trong value khi yêu cầu.

## 11. Typed key trong Java: khóa do backend xây, không do caller tự nhập

Một ví dụ có chủ đích:

```java
import java.util.UUID;

record TenantId(UUID value) {}
record UserId(UUID value) {}
record OrderId(UUID value) {}

record ScopedOrderKey(
    TenantId tenantId,
    OrderId orderId,
    int representationVersion
) {
    ScopedOrderKey {
        if (tenantId == null || orderId == null
                || representationVersion <= 0) {
            throw new IllegalArgumentException("Invalid scoped key");
        }
    }

    String toRedisKey() {
        // UUID không chứa ':'; namespace cố định bởi backend.
        return "orders:prod:v" + representationVersion
            + ":t:" + tenantId.value()
            + ":id:" + orderId.value();
    }
}
```

Đây là code minh họa cho **resource tenant-owned có cùng representation sau authorization**. Nếu order view thay đổi theo user hoặc permission, key phải bổ sung **audience/visibility identity**, hoặc cache raw tenant entity rồi tạo view riêng với điều kiện bảo mật chặt.

### Kiểm nguồn sau key

Ngay cả với key `orders:prod:v3:t:A:id:42`, query nguồn phải giới hạn:

```sql
SELECT id, tenant_id, status, amount_minor
FROM orders
WHERE tenant_id = :authorized_tenant
  AND id = :order_id;
```

Không dùng `WHERE id = :id` với niềm tin “cache key đã đúng tenant” làm bảo đảm nguồn. Khi Redis miss, SQL vẫn cần bảo vệ.

## 12. Cache value cũng nên mang metadata để kiểm sai scope

Một cache envelope ví dụ:

```json
{
  "schemaVersion": 3,
  "tenantId": "tenant-A",
  "resourceId": "order-42",
  "audience": "merchant-owner-view-v2",
  "sourceRevision": 91,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "orderId": "order-42",
    "status": "PAID",
    "amountMinor": 2500000
  }
}
```

Khi đọc:

- Key builder tính expected tenant/scope.
- Envelope mang tenant/resource/audience/schema metadata.
- Adapter **so** envelope scope với expected scope.
- Mismatch → **CACHE_INVALID_SECURITY_SCOPE**, không trả value.
- Có thể quarantine/invalidate đúng key, alert và fallback an toàn.
- TTL/hard deadline và revision được kiểm riêng.
- Không log toàn bộ envelope hoặc PII.

**Metadata không chứng minh authorization.** Nó giúp bắt lỗi key collision/poisoning/serializer và defense in depth; principal vẫn phải được phép đọc resource hiện tại.

## 13. Authorization phải dựa trên quyền hiện hành, không chỉ quyền lúc cache fill

Timeline:

```text
T0 User U là finance-admin trong tenant A
T1 U đọc report; Redis cached result chứa financial fields
T2 Admin thu hồi quyền finance-admin của U
T3 U lại gửi GET report, key vẫn có entry
T4 Nếu hệ thống chỉ thấy Redis HIT -> có thể trả dữ liệu cũ
```

**TTL dài làm cửa sổ rò rỉ dài hơn, nhưng TTL=5s cũng không giải quyết được vi phạm trong 5s** nếu policy yêu cầu thu hồi tức thì.

Hai việc phải làm:

1. Authorization chạy trên mỗi request tại boundary đáng tin.
2. Nếu cache đã chứa representation/permission decisions bị ảnh hưởng, phải có **revocation/invalidation/version strategy** phù hợp SLO.

### Trường hợp user bị vô hiệu hóa toàn bộ

Một token còn hạn nhưng account đã bị vô hiệu hóa có thể là một **session-revocation problem**. Nếu nghiệp vụ yêu cầu thu hồi tức thời, hệ thống cần tra revocation status đáng tin trong auth middleware hoặc token/session architecture phù hợp; **không có Redis data cache nào tự làm JWT hết hiệu lực**.

## 14. Quyền “đã có” khác quyền “còn được phép dùng”

Có hai lớp trạng thái:

- **Entity state:** order p-42 tồn tại, status PAID.
- **Authorization state:** user U còn được xem order p-42 hay không.

Cache entity 10 phút **không có nghĩa** permission cũng có thể cache 10 phút. Khi quyền thay đổi độc lập với entity, freshness riêng của entity không bảo đảm quyền hiện hành.

Ví dụ:

```text
Entity cache:
  order42 -> rev91, hard TTL 120s

Permission:
  U -> finance role revoked at T+2s

At T+3s:
  entity still fresh
  permission NOT valid
  -> deny
```

Không được lấy `hardExpiresAt` của entity làm hạn cho permission, hoặc ngược lại.

### Loại cache quyền riêng

Một `permissionDecisionCache` có thể hữu ích nếu kiểm quyền đắt, nhưng nó là **security-sensitive cache** với TTL/invalidation/revocation SLO riêng. Nếu backend permission unavailable, fallback phải theo chính sách fail-closed/trust; không tự coi “lookup lỗi” là `ALLOW`.

## 15. Cache quyết định quyền: DENY/ALLOW phải có ngữ nghĩa chặt

Nếu một policy decision point trả:

```text
canRead(principal=U, tenant=A, resource=order42) = ALLOW
```

thì key ít nhất phải phản ánh:

- Principal identity hoặc effective group/audience.
- Tenant/resource/operation.
- Permission/policy revision hoặc thời hạn đáng tin.
- Scope của dữ liệu phụ thuộc, chẳng hạn merchant membership.
- Các điều kiện động có ảnh hưởng: feature flags, account state, location/time nếu policy thật sự dùng.

Ví dụ logical key:

```text
authz:v4:t:A:p:U:action:READ_ORDER:r:42:policy:g188
```

Ngay cả khi key chuẩn, **cần kiểm tính hiệu lực** của policy generation sau revoke. Nếu current `g189` nhưng ứng dụng còn đọc `g188` do stale local cache, user vẫn có thể được allow sai.

### Khi nào không nên cache ALLOW?

- Quyền có yêu cầu thu hồi gần tức thời mà chưa có invalidation chắc chắn.
- Quyết định dựa trên context thay đổi mỗi request mà key không bao phủ hết.
- Dữ liệu đặc biệt nhạy cảm.
- Permission backend đã lỗi và không có cơ chế fail-closed đáng tin.
- Không thể chứng minh đúng scope hoặc thời hạn.

Một permission cache có thể giảm độ trễ nhưng **thường cần freshness mạnh hơn cache nội dung thông thường**.

## 16. Phân biệt 401, 403, 404 với cache miss và lỗi backend

| Kết quả | Ý nghĩa | Nguyên nhân đúng |
| --- | --- | --- |
| `401 Unauthorized` | Chưa có authentication hợp lệ | Token/session không hợp lệ hoặc chưa cung cấp |
| `403 Forbidden` | Đã xác thực nhưng không được phép | Authorization từ policy |
| `404 Not Found` | Không tìm thấy/không tiết lộ theo policy | Nguồn/authorization policy hợp lệ |
| `200 OK` + dữ liệu | Được phép đọc và có representation | Authorized source/cache hit |
| `304 Not Modified` | Biểu diễn client giữ còn hợp lệ theo HTTP | Vẫn phải authorize/revalidate đúng |
| `503` | Không thể phục vụ/không xác minh do nguồn lỗi | Hạ tầng/degraded |
| Redis `MISS` | Key không có trong cache | **Chưa biết** status HTTP |

Một API có thể **cố ý dùng 404 thay cho 403** để tránh tiết lộ tài nguyên tồn tại, tùy security policy. Nhưng không được phát 404 dựa trên **Redis timeout** hoặc không có key cache, vì kết luận chưa được xác minh.

### Cẩn thận negative caching

Nếu user U1 bị deny và API trả 404 theo policy, **không cache 404 chung theo resource ID** để user U2 có quyền cũng bị từ chối. Negative cache có thể phải scoped theo principal/permission context, và permission change phải làm entry cũ không còn hợp lệ.

## 17. Một luồng Spring an toàn hơn: façade rồi scoped cached reader

Ví dụ hai bean để caching không thay thế authorization:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.UUID;

record AuthorizedOrderQuery(
    UUID tenantId,
    UUID orderId,
    int viewVersion
) {}

record OrderView(
    UUID tenantId,
    UUID orderId,
    String status,
    long amountMinor
) {}

@Service
class OrderViewFacade {
    private final OrderAccessPolicy accessPolicy;
    private final ScopedOrderReader reader;

    OrderViewFacade(OrderAccessPolicy accessPolicy,
                    ScopedOrderReader reader) {
        this.accessPolicy = accessPolicy;
        this.reader = reader;
    }

    public OrderView read(UserPrincipal principal,
                          UUID requestedTenantId,
                          UUID orderId) {
        accessPolicy.assertCanReadOrder(
            principal, requestedTenantId, orderId);
        // Policy vừa xác thực principal/tenant/resource. Chỉ dùng
        // tenant từ một context/contract đã được policy phê duyệt.
        return reader.load(
            new AuthorizedOrderQuery(requestedTenantId, orderId, 3));
    }
}

@Service
class ScopedOrderReader {
    private final OrderViewRepository repository;

    ScopedOrderReader(OrderViewRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "tenantOrderViewV3",
        cacheManager = "redisCacheManager",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.orderId().toString() + ':'"
            + " + #p0.viewVersion()"
    )
    public OrderView load(AuthorizedOrderQuery query) {
        return repository.loadTenantScoped(
            query.tenantId(), query.orderId());
    }
}
```

Đây là khung minh họa: `OrderAccessPolicy`, `OrderViewRepository`, `UserPrincipal`, missing/error handling, bean config và imports phải được triển khai. Nó **chỉ an toàn khi OrderView có cùng nội dung cho mọi principal được phép đọc resource này**. Nếu dữ liệu được lọc theo user/role, dùng query/view scope bổ sung hoặc tạo projection sau authorization.

### Lưu ý nghiêm trọng

`AuthorizedOrderQuery` trong ví dụ là một record thường, **caller nào cũng có thể tạo**. Để biến nó thành một capability mạnh hơn trong sản phẩm thật, cần hạn chế constructor/factory, kiểm policy tại protected boundary hoặc làm reader bảo vệ scope lại. Không coi tên class “Authorized” là bằng chứng đã được cấp quyền.

## 18. `@PreAuthorize` và `@Cacheable`: không dựa vào thứ tự advice ngầm

Một ứng dụng có thể viết:

```java
@PreAuthorize("@policy.canReadOrder(authentication, #tenantId, #orderId)")
@Cacheable(cacheNames = "orderView")
public OrderView read(UUID tenantId, UUID orderId) { ... }
```

Ý định là kiểm quyền rồi mới cache. Nhưng thực tế còn có:

- Method security interceptor, caching interceptor và thứ tự advice.
- Spring proxy/JDK/CGLIB configuration.
- Self-invocation bỏ qua proxy.
- Bean method được gọi trong cùng class.
- Cache key có đủ tenant/view/visibility hay không.
- Lỗi backend authorization có bị fail-open không.
- Áp policy ở endpoint/HTTP trước hay sau cache.
- Async/reactive method có context lúc evaluation hay không.

**Không suy luận thứ tự bằng cách nhìn vị trí hai annotations trên code.** Test thực với bean/proxy và user bị thu hồi quyền; hoặc tách façade authorization khỏi cached reader để dễ lý giải, rồi áp defense in depth tại source.

## 19. Cache raw data rồi masking sau hit: ưu và nguy cơ

Ví dụ source entity:

```json
{
  "tenantId": "tenant-A",
  "customerName": "An",
  "email": "an@example.test",
  "totalMinor": 2500000,
  "internalCostMinor": 1800000
}
```

Public/support view chỉ được:

```json
{
  "customerName": "A***",
  "totalMinor": 2500000
}
```

Một lựa chọn là cache entity gốc tenant-scoped rồi **mask fields sau khi authorization** cho từng request. Rủi ro:

- Một controller vô tình serialize raw entity trực tiếp.
- Object cached là mutable; một request có thể mutate/strip field làm ảnh hưởng request khác.
- Logger/tracing ghi raw fields.
- Cache value Redis không được mã hóa/bảo vệ nội bộ đủ.
- Projection theo role không được áp dụng trên nhánh hit.

### Quy tắc vận hành

- Không truyền raw entity tới tầng response công khai.
- Tạo DTO immutable theo view.
- Có boundary cụ thể giữa cache entity và representation.
- Không mutate cached object theo người dùng.
- Snapshot chứa tenant/schema metadata và được verify.
- Có integration tests cho response với nhiều role.

**Cache càng chứa thông tin nhạy cảm, chi phí bảo vệ internal access càng cao**. Với dữ liệu đặc biệt nhạy cảm, cân nhắc không cache raw value hoặc dùng cache instance/namespace bị giới hạn quyền riêng.

## 20. Chia sẻ mutable cached object giữa người dùng là một lỗi riêng

Trong Caffeine, cùng một object instance có thể được trả cho nhiều request trong một JVM:

```java
OrderDto cached = cache.getIfPresent(key);
cached.setCustomerName(maskFor(principal)); // NGUY HIỂM
return cached;
```

Nếu U1 làm thay đổi field của object shared rồi U2 đọc, U2 có thể thấy data bị biến đổi theo U1. Lỗi này xảy ra **ngay cả khi key tenant chính xác**.

Các cách tránh:

- Cached value immutable, ví dụ Java `record` với nested components immutable.
- Không thay đổi payload cached ở request path.
- Tạo một output DTO mới cho mỗi representation.
- Tránh chia sẻ mutable collection/map.
- Defensive copy khi buộc dùng objects có thể thay đổi.
- Concurrency tests với hai principals và nhiều threads.

**Caffeine cache theo object reference**, còn Redis thường deserialize ra object mới; nhưng serializer custom hoặc adapter có thể vẫn reuse references. Không giả định mọi tầng có cùng mutation semantics.

## 21. Redis và Caffeine L1/L2 phải dùng cùng canonical scoped identity

Kiến trúc:

```mermaid
flowchart TD
    API[Authorized tenant/user request] --> KEY[Canonical authorized scope key]
    KEY --> L1[Caffeine L1 per JVM]
    L1 -->|MISS| L2[Redis L2 shared]
    L2 -->|MISS| DB[(Tenant-scoped PostgreSQL)]
    DB --> L2
    L2 --> L1
    L1 --> OUT[Authorized response projection]
```

Một lỗi tinh vi:

```text
Redis key: t:A:order:42
Caffeine key: order:42
```

Redis L2 đã partition đúng tenant, nhưng L1 lại **không**; request tenant B có thể hit L1 của A và không bao giờ tới Redis. Vì vậy, scoped key cần nhất quán **ở mọi tầng**.

### Không reset quyền khi promote L2 lên L1

Khi copy Redis value sang Caffeine, giữ:

- Tenant/visibility/representation scope.
- Data source revision.
- Validated timestamp và hard freshness deadline.
- Schema version.
- Policy/permission generation nếu value thực sự phụ thuộc nó.

Một L1 physical TTL mới không cho phép kéo dài quyền đã thu hồi hoặc nguồn stale vượt deadline.

## 22. Redis Cluster hash tag không phải tenant isolation

Một key:

```text
order:{tenant-A:order42}:v3
```

Dấu `{...}` trong Redis Cluster chủ yếu điều khiển **hash slot**, giúp multi-key operations cùng slot nếu thiết kế phù hợp. Nó **không tạo phân quyền truy cập cho tenant A**.

Hai ứng dụng có Redis credentials đọc/ghi cả namespace vẫn có thể đọc key của nhau nếu server ACL/network không giới hạn.

### Các lớp cần phân biệt

| Cơ chế | Giải quyết |
| --- | --- |
| Tenant ID trong key | Partition logic ở application cache |
| Value envelope scope validation | Phát hiện key/value nhầm scope |
| Redis Cluster hash tag | Co-location cho multi-key operation |
| Redis ACL/key patterns | Hạn chế quyền Redis credential theo key pattern/command |
| Mạng TLS/VPC/firewall | Hạn chế truy cập backend và nghe lén |
| Separate Redis instance/cluster | Ranh giới vận hành mạnh hơn nếu yêu cầu |
| Application authorization | Xác định người dùng được đọc dữ liệu nào |
| DB tenant predicate/RLS | Bảo vệ source read/write |

**Không dùng hash slot như một security boundary.** Redis Cluster phân chia tải, không tự gắn IAM cho từng tenant của ứng dụng SaaS.

## 23. Rủi ro cross-tenant khi cache dữ liệu tổng hợp

Một query:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

Nếu key chỉ là `paidOrderCount`, người của tenant B có thể nhận số đơn đã thanh toán của tenant A. Một con số không có tên/PII vẫn có thể tiết lộ bí mật kinh doanh hoặc sự tồn tại của giao dịch.

Key hợp lý hơn:

```text
summary:prod:v4:t:tenant-A:status:PAID:
    scope:merchant-17:window:2026-12-05
```

Với dashboard theo role/team, thêm visibility scope hoặc cache một aggregate **đã được bảo vệ ở mức tenant/merchant** rồi áp policy khi trả.

### Truy vấn nhạy cảm theo filter

Nếu user được xem merchant M1 nhưng request đưa `merchant=M2`, phải từ chối trước khi đọc cache. Không dựa vào việc Redis chưa có key `M2` để ngăn tấn công; một khi người có quyền đã warm key đó, người không có quyền sẽ nhận cached data nếu authorization bị bỏ qua.

## 24. Negative cache cũng phải theo tenant và principal scope

Nếu nguồn trả `NOT_FOUND` cho tenant A:

```text
product:{tenant-A}:p-42 -> NOT_FOUND
```

đó **không có nghĩa** tenant B cũng không có p-42. Nếu một service che `FORBIDDEN` bằng 404, cache 404 chung có thể làm người **được** phép đọc tài nguyên cũng nhận 404 giả.

Những trường hợp cần tách:

| Cache result | Domain semantics | Cần lưu ý |
| --- | --- | --- |
| Không có key | CACHE_MISS | Chưa biết domain result |
| `FOUND(value)` tenant A | Nguồn có object | Không trả cho B |
| `NOT_FOUND` tenant A | Không có/không tiết lộ ở A theo policy | Negative TTL và scope |
| `FORBIDDEN` user U | U không có quyền | Không chuyển thành global NOT_FOUND |
| Redis timeout | CACHE_UNAVAILABLE | Không ghi negative entry |
| DB timeout | SOURCE_UNAVAILABLE | Không giả 404 |
| `COUNT=0` tenant A | Aggregate hợp lệ bằng 0 | Không dùng count của B |

Có thể **không cache authorization-derived 404** khi khó tạo một scoped key và invalidation đáng tin. Một số dữ liệu vừa tạo cần negative TTL rất ngắn hoặc read-your-writes bypass.

## 25. Tenant-scoped pagination, search và filters

Một danh sách:

```text
GET /orders?status=PAID&page=0&size=20&sort=createdAt,desc
```

có thể thay đổi theo:

- Tenant.
- Merchant/team mà user được quyền xem.
- Status/filter/search text.
- Page/size/sort.
- Locale/timezone và soft-deleted policy.
- View/schema version.
- ACL/policy version nếu selection thay đổi theo quyền.

Key `orderSearch:PAID:0` không đủ. Dùng canonical query identity:

```text
q = {
  tenant: authorizedTenantId,
  visibleMerchantIds: sortedEffectiveScope,
  filters: normalizedFilters,
  page: 0,
  size: 20,
  sort: ["createdAt:desc", "id:desc"],
  viewVersion: 4
}
key = "order-list:v4:" + stableHash(canonicalEncode(q))
```

Dùng stable hash/canonical encoding thay vì string concat không escape. **Cẩn thận hash các danh sách quyền quá lớn**; một policy scope ID/version có thể tốt hơn nếu đại diện đúng tập dữ liệu được phép.

### Danh sách thay đổi theo quyền

Nếu user bị rút khỏi merchant M2, list cached trước đó có thể vẫn chứa order của M2. Authorization chỉ kiểm “user còn trong tenant A” là không đủ; phải kiểm **effective resource scope** của list tại thời điểm đọc hoặc dùng representation cache theo quyền phù hợp.

## 26. Phân biệt view authorization và data freshness version

Một snapshot:

```json
{
  "tenantId": "tenant-A",
  "resourceRevision": 91,
  "policyRevision": 7,
  "viewVersion": 3,
  "asOf": "2026-12-05T03:00:00Z"
}
```

Ba versions khác nghĩa:

1. `resourceRevision`: nội dung nguồn thay đổi.
2. `policyRevision`: quyền/view policy thay đổi.
3. `viewVersion`: schema/projection thay đổi.

Không được giả rằng `resourceRevision=91` tăng mỗi khi user bị thu hồi quyền. Nếu permission change độc lập, resource cached rev91 có thể vẫn fresh về dữ liệu nhưng **không phù hợp với audience hiện tại**.

### Cache hit validity

Một hit hợp lệ cần tối thiểu:

\[
ValidHit = ScopeMatches \land Authorized
\land SchemaCompatible \land FreshEnough
\land RevisionSatisfiesRequest
\]

Trong trường hợp representation phụ thuộc permission generation, thêm `PolicyGenerationCompatible` vào điều kiện. Không dựa chỉ vào `TTL > 0`.

## 27. Invalidation sau thay đổi membership và quyền

Ví dụ U bị xóa khỏi tenant A:

```mermaid
sequenceDiagram
    participant ADM as Admin
    participant AUTH as Authorization DB
    participant EVT as Outbox/Events
    participant C as Redis/Caffeine
    participant U as Former member U
    ADM->>AUTH: Revoke membership U in tenant A; COMMIT
    AUTH->>EVT: Publish revocation event
    EVT-->>C: Invalidate policy cache / bump generation
    U->>C: Attempt GET cached order A
    Note over C: Data cache may still contain value
    C-->>U: No data returned without renewed authorization
```

Mục tiêu:

- Deny đúng theo contract revocation, **không chờ entity cache TTL**.
- Dữ liệu cached có thể còn tồn tại nhưng phải không thể được trả cho người đã mất quyền.
- Permission cache có invalidation/version/short deadline riêng.
- Không nhầm “user bị revoke” với “toàn bộ tenant data phải xóa ngay” trong mọi kiến trúc.
- Nếu privacy/deletion policy yêu cầu loại bỏ dữ liệu đã lưu, có thêm **cache purge/data lifecycle** chứ không chỉ access denial.

**Không hứa thu hồi tức thời nếu policy cache/event propagation có cửa sổ trễ chưa được kiểm soát.** Phải xác định SLO và nguồn kiểm quyền đủ tin cậy.

## 28. Khác biệt giữa invalidation dữ liệu và invalidation quyền

Một sự kiện `OrderUpdated(rev92)` làm thay đổi nội dung đơn hàng; một sự kiện `UserRemovedFromMerchant(U,M)` thay đổi **ai được xem** đơn hàng. Hai sự kiện có impact khác nhau:

| Sự kiện | Tầng cần xét | Không nên giả định |
| --- | --- | --- |
| Order status đổi | Data cache, aggregate/list cache | Permission cache tự invalidated |
| User bị revoke khỏi merchant | Permission/scope cache, personalized views | Mọi tenant entity nhất thiết đổi revision |
| Role support bị hạ xuống viewer | Effective view cache, field visibility | Tenant-only cache value đã an toàn cho viewer |
| Tenant bị disable | Auth/session/account gate; optional purge | Caffeine/Redis auto chặn request |
| Product public đổi giá | Public/read model cache + CDN | Security scope đổi nếu không có policy change |
| GDPR/data deletion | Mọi bản lưu cần xóa theo policy | Chỉ deny authorization đã đủ retention requirement |

Cần lập **dependency graph** giữa subject, tenant, merchant, resource và các cache regions. Nếu chỉ evict `userPermissions:U` mà còn một `dashboard:scope:finance` đã render chứa dữ liệu U không còn được phép xem, phải có một bảo vệ ở request boundary trước khi reuse.

### Không biến mọi revoke thành FLUSHALL

Xóa toàn Redis Cluster để thu hồi một người gây cache cold storm, có thể ảnh hưởng mọi tenant và giảm availability. Ưu tiên targeted permission cache invalidation, generation-based identity hoặc kiểm quyền bằng nguồn đáng tin; chỉ purge rộng nếu có yêu cầu sự cố/retention và kế hoạch bảo vệ tải nguồn.

## 29. Quyền truy cập biến đổi nhanh: generation và version floor

Một phương án cho permissions:

```text
authzGeneration(tenant=A, user=U) = 188

permission cache key:
    authz:tenant-A:user-U:gen188:read:merchant-17
```

Khi U mất quyền:

```text
DB: revoke membership, revision 189
Auth service: current generation becomes 189
Next request: uses key gen189; never reuses gen188 as current policy
```

Điều kiện nghiêm ngặt:

- Generation update phải được quan sát **đủ sớm** theo revocation SLO.
- Không lùi từ 189 về 188 sau Redis failover/restart.
- Nếu generation lookup unavailable và quyền nhạy cảm, **không tự dùng gen188 như vẫn còn quyền**.
- Event đổi quyền cần idempotency/order; old event không reset generation.
- Caffeine local generation cache có TTL phù hợp, không làm rỗng lời hứa revoke.
- Cache value phải gắn đúng audience/scope.

Một phép cập nhật `max(current, eventRevision)` với revision monotonic đúng scope có thể giúp chống event trùng; nhưng **Redis không tự durable** qua mọi failover. Với strong revocation, authorization source cần giữ version có thẩm quyền.

## 30. Java ThreadLocal và tenant context rò sang request khác

Một số ứng dụng dùng:

```java
TenantContextHolder.setTenant(authorizedTenant);
try {
    return service.read(...);
} finally {
    TenantContextHolder.clear();
}
```

Nếu quên `clear()` trong thread pool, thread được reuse có thể giữ tenant cũ:

```text
Thread T:
  Request A -> tenant A set
  exception -> forget cleanup

  Request B -> tenant B but context not correctly reset
  cachedReader uses stale tenant A context
```

Thực tế lỗi có thể không lộ ở HTTP controller nhưng xuất hiện khi custom cache key generator hoặc DB tenant resolver đọc một `ThreadLocal` cũ.

### Nguyên tắc an toàn

- Truyền `AuthorizedScope` như **tham số immutable** tới cache key và repository.
- Nếu buộc có ThreadLocal, dùng `try/finally` và test exception paths.
- Không dùng `InheritableThreadLocal` như bảo đảm tenant context qua thread pool.
- Với asynchronous executor, không giả định security context tự truyền đúng.
- Có cleanup đúng trong filter/interceptor.
- Test request A/B xen kẽ trên cùng worker thread.

**Một tenant context là dữ liệu quyền, không phải biến toàn cục tiện lợi.**

## 31. Spring Security context và `@Async`

Khi một service gọi `@Async` hoặc `CompletableFuture.supplyAsync`, công việc có thể chạy trên thread khác. `SecurityContextHolder` ở thread HTTP có thể **không có mặt** hoặc không được truyền theo cách bạn dự định ở executor.

Sai về ý tưởng:

```java
@Async
public CompletableFuture<OrderView> readAsync(UUID orderId) {
    UUID tenant = TenantThreadLocal.get(); // Có thể null hoặc sai.
    return CompletableFuture.completedFuture(
        cachedOrderReader.load(tenant, orderId));
}
```

Tốt hơn về ranh giới:

```text
HTTP request
    -> authenticate/authorize tenant, operation, resource
    -> create immutable authorized query
    -> submit async work carrying explicit scoped query
    -> async cache adapter reads with scoped key
    -> source enforces tenant predicate/RLS
```

Nếu async công việc cần **ủy quyền lại tại thời điểm thực thi** (vì có thể bị queue lâu), chỉ mang một kết quả authorization cũ là chưa đủ. Có thể mang actor ID + requested scope và truy vấn policy nguồn ngay trước khi thực hiện sensitive work.

### Không tin “principal ID có trong task” như một capability vĩnh viễn

Một request được authorize lúc T0 nhưng task đến T+10 phút mới chạy; user có thể đã bị revoke. Domain phải định nghĩa liệu task được phép hoàn thành theo quyền tại lúc submit hay phải kiểm lại tại lúc execute. Đối với export dữ liệu nhạy cảm, thường cần kiểm lại quyền khi thực thi và khi tải file.

## 32. Reactor Context trong WebFlux: tenant phải đi cùng subscription

Trong reactive stack, quyền/scope có thể nằm trong Reactor Context, không phải ThreadLocal ổn định. Một ví dụ định hướng:

```java
Mono<OrderView> readReactive(UUID orderId) {
    return Mono.deferContextual(ctx -> {
        AuthorizedScope scope = ctx.get("authorizedScope");

        // Scope phải được policy tạo ra, không chỉ copy request header.
        ScopedOrderKey key = new ScopedOrderKey(
            new TenantId(scope.tenantId()),
            new OrderId(orderId),
            3
        );

        return reactiveCache.getOrLoad(
            key.toRedisKey(),
            () -> repository.readTenantScoped(
                scope.tenantId(), orderId)
        );
    });
}
```

Đây là **pseudocode**: `AuthorizedScope`, reactive cache adapter, repository và lifecycle context cần được triển khai. Không coi `ctx.get("authorizedScope")` là một nguồn quyền chỉ vì có key; middleware phải bảo đảm nó chứa scope đã được xác minh.

### Các lỗi thường gặp

- Lấy tenant trong phương thức **trước subscribe** rồi cache một publisher dùng chung.
- Đưa một `Mono` tạo từ context của U1 vào cache dùng chung cho U2.
- Dùng `ThreadLocal` để truy xuất principal sau `publishOn` hoặc scheduler change.
- Key chỉ có `orderId` nhưng query phụ thuộc tenant context tại runtime.
- Dùng `onErrorResume` để bỏ qua lỗi permission backend.
- `@Cacheable` trên phương thức reactive lưu/reuse kết quả nhưng policy check nằm trong publisher body bị bỏ qua ở cache hit.
- Dữ liệu thuộc scope riêng được đưa vào một hot shared `Flux` mà người mới subscribe có thể thấy.

**Phân biệt lifecycle tạo publisher, subscription, cache lookup và authorization**; test với hai Reactor contexts chạy đồng thời.

## 33. Reactive `Mono.cache()` có thể chia sẻ dữ liệu sai audience

Một ví dụ:

```java
Mono<UserProfile> shared = loadProfileFromRequestContext().cache();
```

Nếu `shared` là một field singleton hoặc được dùng xuyên requests mà `loadProfileFromRequestContext` chọn user dựa trên context của subscription đầu tiên, các subscribers sau có thể nhận cached profile của người đầu.

Một publisher cached chỉ an toàn để chia sẻ nếu:

- Tất cả subscribers được phép xem cùng result.
- Source selection không phụ thuộc subscriber-specific security context.
- Authorization vẫn diễn ra cho mỗi request.
- Cache key/publisher lifecycle được partition đúng theo scope.
- Cancellation/error caching và TTL phù hợp.

**Không dùng một `Mono.cache()` global cho dữ liệu personalized**. Tách publisher theo request hoặc dùng một cache adapter có key đầy đủ và kiểm quyền.

## 34. GraphQL DataLoader thường cần request-scoped cache

GraphQL có DataLoader để batch và memoize các lookup trong một request. Nếu một DataLoader chứa:

```text
load(orderId = 42)
```

nhưng loader thực tế phụ thuộc tenant của request, việc đặt một **DataLoader singleton xuyên HTTP requests** có thể làm result tenant A được reuse cho tenant B.

Hướng an toàn:

- Tạo DataLoader registry theo **request hoặc authorized execution scope**.
- Khi dùng cross-request cache, key phải mang tenant/principal/visibility như cache bình thường.
- Batch query vẫn có `WHERE tenant_id = :authorizedTenant`.
- Resolver kiểm resource-level permissions; không chỉ tenant membership.
- Fields nhạy cảm có authorization ở field/resolver boundary khi cần.
- Test nhiều GraphQL aliases với cùng ID nhưng hai auth contexts.
- Không cache GraphQL errors/permission failures thành một global negative result.

**Batching để giảm N+1 query không cho phép giảm các bước kiểm quyền**.

## 35. Hibernate/JPA second-level cache và query cache

Một đội có thể bảo vệ Redis key rất kỹ nhưng quên các cache khác:

- Hibernate second-level entity cache.
- Natural ID cache.
- Query result cache.
- Application memoization/static map.
- Repository abstraction có cache riêng.
- ORM/session-level identity map.

Một ORM L2 cache có thể lưu theo entity ID và implementation conventions. Trong một ứng dụng multi-tenant, phải **xác minh cache region/key factory và tenant identifier resolver tích hợp đúng**. Không mặc định mọi custom tenant filter/`@Filter` đã được phản ánh trong L2/query cache key.

### Nguy cơ điển hình

```text
Query tenant=A -> SELECT orders WHERE tenant_id=A
Hibernate query cache stores result based on query/params.

Query tenant=B:
    tenant selection is implemented by an implicit filter
    but cache key/custom integration accidentally omits tenant
    -> reuse A result IDs/values
```

Đây là tình huống minh họa để kiểm thử, không khẳng định mọi Hibernate version đều có lỗi như vậy. Nhà phát triển phải xem provider/version/config thực tế, và **test end-to-end tenant A/B trên hit/miss**.

Với dữ liệu yêu cầu isolation mạnh, có thể không cache ORM query results cho các query có security filters khó chứng minh; thay bằng read model cache tường minh có canonical scope key.

## 36. PostgreSQL Row-Level Security là lớp bảo vệ bổ sung

Nếu dùng PostgreSQL RLS, một chính sách có thể yêu cầu tenant ID ở phiên giao dịch:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_select
ON orders
FOR SELECT
USING (
    tenant_id =
    current_setting('app.tenant_id', true)::uuid
);
```

Đây là **phác thảo** cần DBA review về table ownership, role, default deny, null/invalid setting, write policy, role bypass (`BYPASSRLS`), connection pooling và transaction lifecycle.

Một request có thể đặt scope trong transaction:

```sql
BEGIN;
SET LOCAL app.tenant_id = '00000000-0000-0000-0000-00000000000a';
SELECT * FROM orders WHERE id = :order_id;
COMMIT;
```

**Tuyệt đối không lấy UUID từ header chưa authorize rồi `SET LOCAL`.** `SET LOCAL` cần được thực hiện trong transaction/connection đúng; nếu dùng session-level `SET` với connection pool mà không reset, connection reuse có thể rò tenant.

### RLS không bảo vệ cache hit trực tiếp

Nếu Redis đã chứa sai dữ liệu tenant A dưới key của B, một cache hit không chạy SQL, nên RLS **không được gọi**. RLS chỉ là **defense in depth ở source**, không thay scoped cache key và auth trên hit.

## 37. Cách triển khai tenant datasource/schema riêng không tự giải quyết mọi cache

Một kiến trúc SaaS có thể dùng:

- Shared database, shared schema + `tenant_id`.
- Shared database, per-tenant schema.
- Per-tenant database.
- Hybrid theo loại khách hàng.

Nếu nguồn đã tách database hoàn toàn, việc dùng **một Redis shared cluster với key `order:42`** vẫn có thể gây rò dữ liệu. Source isolation và cache isolation là các **ranh giới riêng**.

Ngược lại, ngay cả khi dùng per-tenant Redis instance, ứng dụng chọn nhầm connection/namespace theo input giả cũng có thể đọc sai tenant.

**Độ mạnh của phân vùng phải nhất quán qua data source, cache, search index, object store, CDN và asynchronous jobs.**

## 38. Bảo vệ Redis ở tầng hạ tầng

Cache key đúng scope không thay thế security của backend Redis.

Các kiểm soát cần cân nhắc theo môi trường:

1. Redis không lộ trực tiếp ra Internet.
2. Network segmentation/firewall/VPC và private endpoint.
3. TLS cho traffic Redis khi yêu cầu.
4. Authentication/ACL theo ứng dụng/service và key pattern/commands phù hợp.
5. Không dùng một credential rộng quyền cho mọi nhóm ứng dụng khi có thể chia quyền.
6. Giới hạn commands nguy hiểm và quyền admin.
7. Secret rotation, không ghi credentials vào logs.
8. Backup/replication/encryption-at-rest theo phân loại dữ liệu và hạ tầng.
9. Quản lý quyền đọc dump/snapshot/replica, không chỉ Redis commands.
10. Theo dõi anomalous access/ACL failures.
11. Xác định retention và phân loại PII trong cached payload.
12. Review blast radius của Redis Cluster failover, migration và shared namespaces.

### Mức isolation nào phù hợp?

Một shared Redis Cluster cùng namespace logical có chi phí thấp và hit rate tốt, nhưng **không phải hard isolation cho tenant**. Khách hàng có yêu cầu pháp lý/contract chặt có thể cần instance, account, network hoặc encryption boundary riêng.

**Tách cluster không thay authorization ứng dụng**. Nếu app credential của tenant A bị dùng để gọi nguồn B do bug, rò dữ liệu vẫn có thể xảy ra.

## 39. Mã hóa cache value: bảo vệ lớp nào?

Mã hóa có thể giảm rủi ro khi:

- Redis snapshots/backups bị truy cập trái phép.
- Quyền Redis operator rộng hơn quyền đọc plaintext dữ liệu.
- Dữ liệu nhạy cảm cần một lớp bảo vệ ngoài TLS.
- Dữ liệu lưu ở môi trường dùng chung có yêu cầu encryption boundary.

Nhưng cần phân biệt:

- **TLS:** bảo vệ data in transit.
- **Encryption at rest:** bảo vệ một số dạng lưu trên disk/backup.
- **Application-level encryption:** ciphertext trong cache, key management tại app/KMS.

Mã hóa không giúp nếu ứng dụng **giải mã value tenant A rồi trả cho tenant B** do logic key/authorization sai. Cũng không giúp khi credential decrypt của app bị lộ.

### Nếu dùng per-tenant encryption keys

Cần quản lý:

- Tenant/key ID và key version.
- Key rotation và access policy.
- Audit decrypt operations.
- Cache invalidation khi key bị thu hồi.
- Failure behavior khi KMS unavailable.
- Memory/CPU overhead, latency và source fallback.
- Cross-tenant key selection không nhận từ input giả.
- Không lưu plaintext secret trong key/logs.

**Mã hóa là defense in depth**, không phải chứng minh cached response đúng audience.

## 40. Không đưa PII và secret vào cache key

Key Redis thường xuất hiện trong:

- Monitoring/tracing và logs.
- Key discovery/debugging tools.
- Redis snapshot/backups.
- Alerting và administration interfaces.
- Internal CLI transcripts.

Sai:

```text
profile:tenant-A:an@example.test
session:Bearer-eyJhbGciOi...
report:salary:0123456789
```

Ưu tiên surrogate/opaque ID không nhạy cảm hoặc một canonical keyed digest khi phù hợp, và namespace version:

```text
profile:v3:t:<opaqueTenantId>:u:<opaqueUserId>
```

Nếu dùng HMAC để tránh key tiết lộ raw identity, phải giữ secret an toàn và plan rotation; **HMAC không thay encryption của cache value** và không thay authorization.

### Vấn đề high-cardinality logs/metrics

Không dùng raw userId/tenantId/authorization token làm metric label cho mọi request. Metric cardinality có thể bùng nổ, lại tạo bản sao dữ liệu định danh trong hệ thống quan sát. Dùng `cacheRegion`, `outcome`, `permissionDecisionType` và các nhóm cardinality giới hạn; trace IDs có retention/PII policy riêng.

## 41. HTTP cache và CDN: shared response nguy hiểm khi personalized

Một API trả:

```http
GET /api/me/profile HTTP/1.1
Authorization: Bearer <redacted>
```

nếu response có dữ liệu riêng nhưng proxy/CDN lưu theo **URL duy nhất**, một request khác có thể nhận body của người trước.

Cần kiểm tra:

- Response `Cache-Control`.
- CDN cache key và có forwarding auth/cookies/tenant context hay không.
- Cache behavior với authenticated requests.
- `Vary` theo các headers làm representation khác.
- Authorization trước khi trả 200 hoặc 304.
- Logout/revocation với browser private caches.
- Không dùng shared cache cho sensitive data nếu không có partition chắc chắn.

### Chính sách thường cân nhắc

```http
Cache-Control: private, no-cache
Vary: Accept-Language
```

`private` hướng response đến private cache; `no-cache` cho phép lưu nhưng yêu cầu revalidation trước khi reuse. Với dữ liệu rất nhạy cảm hoặc không được giữ sau session:

```http
Cache-Control: no-store
```

Các header ví dụ **không thay kiểm tra security thực tế**. `private` không khiến browser xóa ngay body từng lưu khi user bị thu hồi quyền; `no-store` có mục tiêu hạn chế lưu nhưng browser/client implementation và dữ liệu đã lưu trước đó còn cần được phân tích.

### Cẩn thận `Vary: Authorization`

Đặt `Vary: Authorization` đơn độc không phải một chiến lược an toàn để bật `public` cho toàn bộ response personalized. Shared-cache semantics và CDN configuration có thể phức tạp; nếu không chứng minh partition và policy, **mặc định không chia sẻ private response**.

## 42. `ETag` và `304` không cho phép bỏ qua quyền

Timeline:

```text
T0 U được phép đọc account statement -> ETag "view-r42"
T1 U mất quyền
T2 U gửi GET If-None-Match: "view-r42"
T3 Server chỉ so ETag và trả 304
T4 Browser tiếp tục dùng bản body đã lưu từ T0
```

Một `304 Not Modified` không mang message body, nhưng cho phép client tái sử dụng **stored representation**. Nếu server trả 304 **trước khi kiểm tra quyền**, hành vi đó có thể duy trì truy cập dữ liệu nhạy cảm cho người bị revoke.

**Phải authorize trước khi quyết định 304**, giống như trước khi trả 200.

### ETag theo representation

Nếu user admin có full profile và viewer có redacted profile, strong ETag cần phản ánh **representation thực tế**; không tái sử dụng tùy tiện cùng strong tag cho bytes khác. Nhưng ngay cả validator đã scope đúng cũng **không thay authorization**.

Nếu CDN tự revalidate với origin rồi trả body cache, bảo đảm edge cache key/policy không trộn audience. Một 304 ở origin không tự nói client nào được nhận stored body.

## 43. Cache data của một tenant trong object store hoặc export report

Một báo cáo 500 MB thường không phù hợp Redis; có thể được tạo trong object storage rồi cache metadata:

```text
reportJob:t:A:reportId:567
    -> objectStorageKey, edition, asOf, owner/scope
```

Nếu user B đoán được `reportId=567`, không được trả URL download từ cached metadata mà không kiểm quyền. Signed URL có thời hạn ngắn cũng có thể bị chia sẻ và là một **capability** phải được phát hành cẩn thận.

Các điểm bảo vệ:

- Authorization khi **bắt đầu** report job.
- Scope binding khi **worker tạo** report.
- Authorization khi **xem trạng thái** job.
- Authorization khi **lấy URL/download**, tùy chính sách.
- Report object lưu dưới tenant-specific namespace/ACL.
- Artifact version, retention và deletion workflows.
- Token/URL trong logs có thể lộ quyền download; tránh ghi chi tiết.

**Cache metadata không được biến một report ID thành giấy phép truy cập report body**.

## 44. Background worker và message consumer phải mang đúng tenant scope

Một consumer nhận event:

```json
{
  "eventId": "evt-123",
  "tenantId": "tenant-A",
  "orderId": "order-42",
  "revision": 91
}
```

Với event từ nguồn đáng tin sau commit, tenant ID vẫn cần kiểm theo **schema, event publisher identity và business data** khi cập nhật projection/cache. Nếu consumer chấp nhận một message từ nguồn không đáng tin để xây Redis key tenant khác, có thể xảy ra **cache poisoning**.

### Các lỗi thường gặp

- Một job dùng ThreadLocal tenant còn sót từ job trước.
- Một event invalidates `order:42` chung thay vì `tenant-A:order:42`.
- Consumer dùng tenant từ payload không xác minh thay vì source record.
- DLQ replay của tenant B ghi nhầm namespace A.
- Batch xử lý nhiều tenant nhưng source loader bỏ `tenant_id`.
- Event đổi quyền không được phát tới permission cache hoặc chỉ một JVM nhận.
- Multi-key Lua script dùng keys khác tenant trong một operation.
- Retries sau timeout tạo lại snapshot theo tenant context đã đổi.

**Event-driven pipeline cũng là một đường ghi cache cần authorization/trust boundary**, không chỉ HTTP controller mới cần kiểm scope.

## 45. Invalidation fan-out và kênh sự kiện không đảm bảo mọi JVM đã cập nhật

Với 20 Spring Boot instances, một thay đổi permission có thể cần tác động tới:

```text
Redis permission cache
Caffeine permission cache trên 20 JVM
Redis personalized projections
Caffeine L1 views tại một số JVM
HTTP/CDN cached variants
Active sessions/tokens
```

Nếu dùng Redis Pub/Sub để thông báo, subscriber mất kết nối có thể bỏ lỡ event (tùy thiết kế); nếu dùng Kafka cùng consumer group để phân chia message, **không mặc định mỗi JVM đều nhận mọi event**. Muốn broadcast local invalidation đến mọi instance cần cơ chế fan-out phù hợp hoặc key generation/freshness revalidation.

### Một hướng phối hợp

- Permission source giữ **authoritative generation**.
- Writer commit + phát durable change event.
- Redis cache region update/invalidate theo version.
- L1 Caffeine chỉ dùng permission value khi generation còn hợp lệ.
- Nếu không xác minh được quyền và policy yêu cầu strict revocation, **fail-closed**.
- Có bounded TTL và reconciliation/monitoring khi event bỏ lỡ.
- Có audit cho revoke effect latency.

Không thiết kế chỉ dựa vào thông điệp “DEL thành công tại Redis” rồi tuyên bố mọi browser/JVM không còn giữ bản private.

## 46. Side channel qua sự khác nhau của HIT/MISS

Ngay cả khi response body không chứa PII, một người có thể quan sát:

- HTTP status 403 vs 404.
- Response time giữa cache hit và miss.
- Kích thước response/headings.
- ETag existence hoặc biến thể.
- Cache-Control/Age/Via headers.
- Tỷ lệ lỗi khi resource có/không tồn tại.

Nếu attacker có thể gửi request với ID của người khác, các khác biệt đó có thể tiết lộ **tài nguyên có tồn tại hay không**.

### Biện pháp phù hợp

- Kiểm authorization trước khi thực hiện resource-specific cache lookup trong các use case cần che existence.
- Trả lỗi theo API existence-hiding policy nhất quán.
- Không phơi cache key, tenant name hay metadata nội bộ ra response.
- Rate limit enumeration và giám sát thất bại bất thường.
- Không suy ra “mọi response phải có latency cố định”; padding đồng nhất rất khó và có thể tốn tài nguyên, cần đánh giá theo threat model.
- Review cache negative entries: thời gian HIT NOT_FOUND khác MISS source lookup có thể lộ tín hiệu.
- Với tài nguyên có mức nhạy cảm cao, cân nhắc giảm cache hoặc dùng truy xuất bảo mật tường minh.

**Chống rò body là cần thiết nhưng chưa đủ**: existence và timing cũng có thể là thông tin cần bảo vệ.

## 47. Cache poisoning bằng tham số chưa chuẩn hóa

Nếu ứng dụng tạo key chỉ theo một phần input:

```text
Key = tenantId + ":" + productId

Request A:
  ?fields=id,name,status (low visibility)
  -> cache low-view

Request B:
  ?fields=id,name,internalCost (high visibility)
  -> cache high-view dưới cùng key
```

Nếu request B warm cache trước, request A có thể nhận field `internalCost` mà không được phép. Nếu request A warm trước, request B có thể bị trả thiếu dữ liệu. Cả hai chứng minh **representation identity không đủ**.

Chú ý các trường hợp:

- `fields`/`include` expansions.
- Locale, country, currency.
- Account plan/feature flags.
- Sort/pagination/filter.
- HTTP media type và compression.
- Masking/redaction policy.
- Query param casing/Unicode canonicalization.
- Tenant ID hoặc role giả trong header.

**Tạo key từ canonical representation của phép truy vấn đã được authorize**, không từ request URL string chưa validate.

## 48. Bảo mật không được đánh đổi bằng TTL thấp thay authorization

Một phản biện thường gặp:

> “Cache chỉ sống 5 giây, không cần tenant trong key.”

Đây là sai ở cấp độ tính đúng đắn. Giả sử hai request sát nhau 5ms:

```text
T=0ms Tenant A đọc order 42 -> cache put
T=5ms Tenant B đọc order 42 -> cache hit A
T=5000ms Key mới expire
```

Rò dữ liệu đã xảy ra, bất kể key hết hạn sau đó. TTL hữu ích để **giới hạn thời gian stale hoặc retention**, không thay scope isolation/authorization.

Tương tự, thêm `eviction`/`maximumSize` không chặn việc trả nhầm một hit. Cache càng nhanh, lỗi có thể càng khó phát hiện vì không có query tới nguồn nơi tenant predicate được áp.

## 49. Dung lượng và hiệu năng của key theo user

Một đội vì sợ rò dữ liệu quyết định luôn dùng `tenantId:userId:resourceId` cho mọi value. Cách này có thể làm số bản sao tăng mạnh.

Giả sử:

```text
10.000 users
1.000 products shared trong cùng tenant
Mỗi ProductCard cache footprint ~2 KiB
```

Nếu mỗi user có bản riêng cho mọi product:

\[
10.000\times1.000=10.000.000\text{ entries}
\]

\[
10.000.000\times2\text{ KiB}
=19.531{,}25\text{ MiB}
\approx19{,}07\text{ GiB}
\]

Chưa tính key/metadata/allocator/replicas, và cũng không giả tất cả user đọc đủ product. Ngược lại, nếu product view **thực sự giống nhau** cho mọi user đã được authorize, tenant-scoped entity có thể giảm cardinality đáng kể.

**Chọn cache scope hẹp vừa đủ theo representation**, không quá rộng đến mức lộ dữ liệu, cũng không quá hẹp gây bùng nổ memory vô ích. Bảo vệ bằng **authorization mỗi request**, không phải nhân vô hạn bản cache.

### Tầng nào đáng giữ personalized data?

- Caffeine L1 có thể có bản riêng trên mỗi JVM, tăng RAM theo replicas.
- Redis L2 chia sẻ phiên bản theo scope.
- Browser private cache có thể giữ data sau logout cho tới chính sách/clear tương ứng.
- CDN shared cache thường không phù hợp cho personalized view nếu chưa chứng minh partition an toàn.

Đo hit ratio, unique scoped keys, memory weight, eviction và source QPS theo **cache region**; tránh metrics raw principal IDs.

## 50. Fail-open/Fail-closed khi authorization backend hoặc cache lỗi

Một cache permission có thể gặp:

```text
GET authz:tenant-A:user-U:... -> Redis TIMEOUT
```

Đây là **không thể kiểm tra quyết định đã cache**, không phải mặc định `ALLOW` hoặc `DENY`. Hành vi tùy khả năng xác minh:

1. Thử nguồn authorization có thẩm quyền trong timeout/budget nếu có.
2. Nếu không xác minh được và thao tác nhạy cảm, **fail-closed** hoặc degraded theo policy.
3. Không reuse ALLOW stale vượt revocation SLO.
4. Không biến cache timeout thành HTTP 404 giả nếu API không dùng policy đó.
5. Không cache lỗi nguồn thành decision ALLOW.
6. Đo `authz_source_unavailable` và `denied_due_to_unverifiable_policy` riêng.
7. Không kéo mọi request xuống permission DB không giới hạn khi Redis outage; có circuit breaker/bulkhead, nhưng **load shedding vẫn phải bảo toàn bảo mật**.

### Cache data khác cache authorization

Một Redis product cache lỗi có thể được bypass để đọc DB nếu còn budget. Một Redis permission cache lỗi có thể khiến hành động **không được phép tiếp tục** nếu không có nguồn quyền thay thế. Cùng là Redis exception nhưng **ngữ nghĩa bảo mật khác nhau**.

**Không áp một global `ignoreCacheErrors=true` cho cả data cache lẫn authorization cache.**

## 51. Ma trận kiểm thử chống đọc chéo tenant và user

| Case | Setup | Kỳ vọng |
| --- | --- | --- |
| 1 | Tenant A và B cùng orderId 42 | Hai scoped keys và payload khác; không leak |
| 2 | User U1/U2 cùng tenant, chỉ U1 được xem order | U2 bị deny kể cả cache warm bởi U1 |
| 3 | Role admin thấy internalCost, viewer không | Viewer không nhận cached admin view |
| 4 | User bị revoke membership sau khi warm cache | Next request bị deny theo revocation SLO |
| 5 | User đổi merchant được phép xem | List cache không giữ merchant đã bị revoke |
| 6 | Request giả `X-Tenant-ID` | Tenant chưa được authorize bị từ chối |
| 7 | Source SQL query thiếu tenant predicate | Test fail/DB RLS chặn |
| 8 | Caffeine L1 key thiếu tenant, Redis key có tenant | Test phát hiện leak từ L1 |
| 9 | Caffeine scoped key, Redis L2 key thiếu tenant | Test phát hiện leak từ L2 |
| 10 | Cached value có tenant metadata mismatch | Không trả value, alert/invalidate |
| 11 | Key concat tuples với dấu `:` | Không collision |
| 12 | Query filters đổi thứ tự tương đương | Canonicalization đúng mà không trộn scope |
| 13 | Role/view khác nhau cùng resource | Key/representation boundary đúng |
| 14 | Cache COUNT=0 tenant A | Không dùng count của tenant B |
| 15 | Negative `NOT_FOUND` tenant A | Không áp cho B |
| 16 | U1 nhận 404 do deny, U2 được phép | U2 không bị global negative cache block |
| 17 | Redis timeout | Không biến thành permission ALLOW |
| 18 | Permission source timeout | Fail-closed/degraded đúng policy |
| 19 | Cache hit từ role đã bị revoke | Bị deny trước khi trả |
| 20 | TTL của data còn, permission expired | Authorization được xác minh riêng |
| 21 | PUT cache từ loader rev cũ sau revoke/commit | Version/policy guard phù hợp |
| 22 | Spring `@Cacheable` hit | Authorization facade vẫn chạy |
| 23 | Spring self-invocation | Test phát hiện bypass proxy |
| 24 | WebFlux hai Reactor Context tenants cùng lúc | Không reuse publisher/value sai tenant |
| 25 | `@Async` task chạy sau tenant switch | Scope được truyền rõ/kiểm lại |
| 26 | ThreadLocal không clear khi exception | Test phát hiện context leak |
| 27 | GraphQL DataLoader reused nhiều requests | Test ngăn cross-request memoization |
| 28 | ORM L2/query cache theo tenant | Không trộn khi entity IDs trùng |
| 29 | HTTP CDN public cache personalized response | Test ngăn public storage/leak |
| 30 | ETag match nhưng quyền revoked | Không trả `304` trước auth |
| 31 | Browser giữ private response sau logout | Privacy/retention policy được xử lý |
| 32 | Report job status theo tenant | Không trả metadata/link của tenant khác |
| 33 | Signed download URL từ cached report | Authorization/scope được kiểm |
| 34 | Background event giả tenant | Validation/permission/trust boundary đúng |
| 35 | Redis PubSub invalidation subscriber mất event | Permission freshness/fail-closed vẫn đáp ứng SLO |
| 36 | Redis Cluster reshard/failover | Không chuyển cache unavailable thành ALLOW |
| 37 | Cache backend ACL bị deny | Không mở quyền rộng để che lỗi |
| 38 | Mixed user roles concurrent requests | Không mutate shared Caffeine cached objects |
| 39 | Security-sensitive data bị key logging | Không log raw PII/token |
| 40 | Attacker enumerate record IDs | Status/timing leak được đánh giá theo threat model |
| 41 | Schema/policy upgrade | Versioned keys không đọc old high-privilege projection |
| 42 | Same resource ID ở two environments | Namespace prod/staging không collision |
| 43 | Tenant deletion | Data/keys/artifacts được xóa theo retention policy |
| 44 | High-cardinality personalized keys | Capacity/admission đáp ứng ngân sách |
| 45 | Permission generation reset sau failover | Không revive ALLOW cũ |

Các test này nên chạy **trên cả cache hit lẫn miss** và với Redis/Caffeine/Spring Cache thật ở mức integration. Một unit test cho `cacheKeyFor(tenant)` không chứng minh rằng controller security và cache interceptor đã đi đúng đường.

## 52. Integration test: warm cache bằng user có quyền rồi thử user khác

Khung kiểm thử quan trọng nhất là **positive warm-up + unauthorized read**:

```java
@Test
void cacheHitMustNotBypassAuthorization() throws Exception {
    UUID tenantA = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    UserPrincipal allowed = userAllowedFor(tenantA, orderId);
    UserPrincipal denied = anotherUserDeniedFor(tenantA, orderId);

    // User được phép warm entry.
    OrderView first =
        facade.read(allowed, tenantA, orderId);

    assertEquals(tenantA, first.tenantId());

    // Sau khi entry tồn tại, user không có quyền phải bị chặn.
    assertThrows(
        AccessDeniedException.class,
        () -> facade.read(denied, tenantA, orderId)
    );
}
```

Đây là test skeleton: `facade`, `userAllowedFor`, `anotherUserDeniedFor`, imports và fixture phải có trong dự án. Điều quan trọng là **không clear cache trước lượt user thứ hai**, vì test cần chứng minh nhánh cache hit không làm mất authorization.

### Thêm hai bước bắt buộc

- Warm bằng tenant A với `orderId=42`, đọc cùng ID bằng tenant B và assert không nhận data A.
- Warm bằng admin view, đọc bằng viewer, assert field bị cấm **không xuất hiện** trong response hoặc serialized payload.

Một test chỉ kiểm status code cũng có thể bỏ sót field leak; so **full JSON response theo policy**, bao gồm nested fields/list items.

## 53. Concurrency test hai principals và key collision

Một test race:

```text
N threads đồng thời:
    50% request actor U1 (tenant A)
    50% request actor U2 (tenant B)

Business order ID giống nhau: "42"
Cold Caffeine L1, Redis L2
Loader hoàn tất theo thứ tự ngẫu nhiên

Invariant:
    Mọi response U1 chứa tenant A
    Mọi response U2 chứa tenant B
    Không có field của A trong response B hoặc ngược lại
    Cache keys/value envelopes không collision
```

Bổ sung test:

- Handler exception giữa lúc set/clear TenantThreadLocal.
- JVM reuse threads nhiều lần.
- Async executor/scheduler đổi context.
- Caffeine loader single-flight không gộp hai tenant vào một key.
- Redis GET từ tenant A có thể hoàn tất sau request B.
- Event invalidation/permission update xen giữa cache put.
- Multiple versions rolling deployment, một JVM còn projection cũ.

**Không dùng sleep ngẫu nhiên làm toàn bộ chiến lược test.** Dùng latch/barrier để ép interleaving đúng với lỗi muốn chứng minh.

## 54. Kiểm thử bảo mật HTTP/CDN và revalidation

Một luồng end-to-end:

```text
1. User A login, GET /api/me/orders -> 200, body A.
2. Kiểm Cache-Control/Vary/ETag theo policy.
3. User A logout hoặc bị revoke.
4. User B login trên cùng browser/proxy test.
5. GET cùng URL, có thể gửi If-None-Match của A.
6. Không được trả A's body hoặc 304 dùng validator của A.
7. Cache edge/shared không lưu private response trái policy.
8. Nếu browser có body A trong local cache, kiểm logout/privacy requirement.
```

Đặc biệt:

- Một `304` không có body vẫn là quyết định cho phép dùng lại body cũ.
- `private` không đồng nghĩa browser không thể giữ sensitive body.
- `no-store` là directive mạnh hơn cho response không được lưu theo HTTP caching.
- Không phát ETag chứa secret/raw user ID.
- CDN rules/edge scripts phải được kiểm như code bảo mật.
- Compression/locale variants cần cache key/Vary hợp lệ, nhưng không thay auth.

### Vì sao chỉ kiểm Spring MockMvc chưa đủ?

MockMvc thường không chạy CDN/edge rules, browser cache hoặc reverse proxy cấu hình production. Cần integration/e2e test qua **đúng kiến trúc HTTP** khi xác minh cross-user data isolation.

## 55. Quy trình xử lý khi phát hiện cross-tenant cache leak

Đây là **security incident**, không chỉ incident hiệu năng.

1. **Khoanh vùng:** xác định cache region, key pattern, tenant/users, thời gian, versions và endpoints bị ảnh hưởng.
2. **Ngăn trả dữ liệu sai ngay:** disable unsafe cache path hoặc buộc kiểm quyền/bypass, theo kế hoạch bảo vệ nguồn.
3. **Bảo toàn chứng cứ cần thiết:** logs/traces/audit theo quy định, không công bố PII thêm.
4. **Xác minh source không bị trộn:** DB tenant predicates/RLS, read models, report artifacts.
5. **Xác minh tất cả cache tiers:** Caffeine từng JVM, Redis, ORM, CDN/browser, GraphQL DataLoader.
6. **Chặn stale rediscovery:** sửa scoped key, payload validation, authorization ordering, policy generations.
7. **Purge chính xác cache entries đã nhiễm:** kèm TTL/generation và traffic-aware warmup; không FLUSHALL mù khi có thể target.
8. **Xác định scope disclosure:** ai truy cập được dữ liệu nào và trong khoảng thời gian nào, theo audit evidence.
9. **Đánh giá notification/legal obligations** theo chính sách tổ chức và luật áp dụng.
10. **Khôi phục có kiểm thử:** cross-tenant warm-hit tests, role revoked, concurrency, HTTP/CDN.
11. **Theo dõi sau remediation:** denied cache hits, tenant mismatch, payload scope errors và source QPS.
12. **Review nguyên nhân gốc:** không dừng ở “quên tenant trong key”; có thể còn quyền bị bypass hoặc cache variant không đủ.
13. **Bổ sung CI tests và threat-model checklist** cho các endpoints cùng pattern.
14. **Rà soát retention** để các bản dữ liệu sai scope không còn trong backup/object store nếu policy yêu cầu.

**Không âm thầm sửa một cache key rồi coi sự cố đã kết thúc.** Cần kiểm xem dữ liệu có thực sự bị trả sai cho người không được phép hay không và xử lý trách nhiệm bảo mật tương ứng.

## 56. Phân tích định lượng: một lỗi nhỏ có thể nhân rất nhanh

Giả sử một SaaS có:

```text
40 Spring API JVM
Caffeine L1 hit = 90%
Redis L2 hit = 95% trong nhóm L1 misses
API read traffic = 20.000 req/s
Một endpoint bị thiếu tenant trong cache key
Endpoint này chiếm 5% traffic
```

Số request endpoint bị ảnh hưởng:

\[
Q_{\text{endpoint}}=20.000\times0{,}05=1.000/s
\]

Nếu một phần nhỏ 0,1% của các request endpoint thực sự có key collision giữa hai tenant và nhận sai value (giả định kiểm toán, **không phải tỷ lệ thực tế**):

\[
N_{\text{wrong}}=1.000\times0{,}001=1\text{ response/s}
\]

Trong 10 phút:

\[
1\times600=600\text{ responses}
\]

Con số minh họa cho thấy **lỗi xác suất thấp ở cache hit path vẫn tạo nhiều lần lộ dữ liệu trên traffic lớn**. Điều đó không có nghĩa mọi collision đều tạo rò body; cần logs/evidence thực để xác định scope incident.

### Hit rate không đo được bảo mật

Tỷ lệ hit:

\[
H_{\text{combined}}
=0{,}90+(1-0{,}90)\times0{,}95
=99{,}5\%
\]

Có thể là kết quả vận hành tốt nhưng **không chứng minh isolation**. Một entry cross-tenant sai được hit liên tục sẽ **làm hit rate tăng**, trong khi bảo mật tệ hơn.

Bởi vậy cần đo correctness/isolation bằng test và signal riêng, không lấy cache performance làm bằng chứng quyền đúng.

## 57. Observability và cảnh báo riêng cho security scope

Những tín hiệu nên có:

| Signal | Mục tiêu |
| --- | --- |
| `cache_scope_mismatch_total` | Key/value envelope không khớp tenant/audience |
| `cache_lookup_total{outcome}` | HIT/MISS/ERROR/INVALID rõ |
| `authz_decision_total{decision,operation}` | Tỷ lệ allow/deny, không log raw identity |
| `authz_source_error_total` | Authorization không xác minh được |
| `authz_generation_lag_seconds` | Chậm quan sát permission changes |
| `revocation_to_enforced_lag_seconds` | Thu hồi quyền đến khi deny trên mọi đường |
| `cache_stale_scope_rejected_total` | Cached result bị bác do policy revision |
| `http_private_response_shared_cache_violation_total` | Phát hiện CDN/public policy sai qua test/monitor |
| `cache_key_cardinality_by_region` | Personalized cache có bùng nổ không? |
| `cache_eviction_total` / used memory | Budget thay đổi ảnh hưởng access/fallback? |
| `source_tenant_guard_fail_total` | Query nguồn thiếu/sai tenant predicate bị phát hiện |
| `security_incident_indicator_total` | Anomaly về ID enumeration, cross-scope attempts |
| `data_deletion_purge_backlog` | Retention/deletion propagation còn pending |
| `http_304_total` và authorization checks | Revalidation không bỏ qua quyền |

Không nên tạo một metric label theo user ID hoặc tenant ID cho hàng triệu identities. Với điều tra cụ thể, dùng **audit/tracing có access control, retention và redaction**.

### Cảnh báo mâu thuẫn lớn

Nếu `cache_scope_mismatch_total > 0` ở endpoint chứa private data, đó có thể là chỉ dấu quan trọng cần điều tra tức thời, không nên chỉ tăng TTL hoặc restart Redis. Nhưng cũng cần kiểm false positive do schema migration, không tự khẳng định đã bị khai thác trước khi có chứng cứ.

## 58. Runbook triển khai cache cho endpoint multi-tenant mới

**Trước khi thêm cache:**

1. Phân loại resource và dữ liệu nhạy cảm.
2. Xác định chủ sở hữu tenant/resource/field.
3. Liệt kê người dùng được xem **cùng một representation**.
4. Xác định tenant membership và quyền từ nguồn đáng tin.
5. Định nghĩa key identity: tenant, principal/visibility, filters, schema.
6. Chọn nơi kiểm authorization luôn chạy trên cache hit.
7. Định nghĩa policy update/revocation SLO.
8. Xác định cache layers hiện có: ORM, Caffeine, Redis, HTTP/CDN, DataLoader.
9. Xác định TTL/hard deadline và xóa dữ liệu theo privacy requirement.
10. Lập các test warm-hit cross-user/cross-tenant.

**Khi viết và tích hợp:**

- Typed authorized query + canonical key.
- Tenant predicate/RLS ở source.
- Immutable cached values.
- Payload scope metadata.
- Authorization façade hoặc method boundary đã test.
- Source fallback vẫn giữ tenant scope.
- Negative cache theo scope, không cache error thành 404.
- Event invalidation/generation cho data và permission riêng.
- Redis ACL/network/secrets và logging hygiene.

**Khi rollout:**

- Canary và kiểm responses với nhiều principals.
- Test HTTP/CDN cache headers.
- Monitor mismatch/revocation lag.
- Kiểm key cardinality/memory/cold misses.
- Không đặt public cache cho personalized data.
- Có kill switch/bypass cho unsafe cache path khi cần.
- Chuẩn bị incident response/retention workflow.

## 59. Bài tập tình huống: SaaS quản lý đơn hàng đa tenant

Một nền tảng có:

```text
20 Spring Boot JVM
Caffeine L1 (TTL 20s)
Redis Cluster L2 (TTL 60s)
PostgreSQL shared schema + tenant_id

Tenants:
    A và B đều có orderId=42.
    A có user U1 (finance admin), U2 (support), U3 (former member).
    B có user V1 (merchant manager).

Views:
    Finance view: internalCostMinor, customerPII, revenue.
    Support view: orderId, maskedCustomerName, status.
    Merchant view: chỉ orders trong merchant được phân quyền.

Current implementation:
    Spring @Cacheable(key="#orderId") trên service.
    Authorization nằm trong thân method.
    Redis L2 key cố gắng thêm tenant, nhưng Caffeine L1 key vẫn là orderId.
    GET /api/me/dashboard có Cache-Control: public, max-age=30.
    App sử dụng ThreadLocal để chọn tenant trong @Async report generator.

Events:
    T0 U1 warm order 42.
    T1 U2 đọc order 42.
    T2 U3 bị revoke khỏi tenant A.
    T3 U3 gửi If-None-Match của report đã xem trước đó.
    T4 V1 tenant B gọi orderId=42.
    T5 Redis Cluster failover làm permission cache timeout.
```

### Câu hỏi

1. Những điểm nào có thể gây rò dữ liệu chéo tenant và chéo user?
2. Vì sao thêm tenant vào Redis key nhưng để Caffeine key chỉ `orderId` vẫn không đủ?
3. Vì sao authorization trong thân `@Cacheable` không đảm bảo chạy khi hit?
4. Finance view và support view có thể dùng chung cached DTO nào?
5. Có nên luôn thêm user ID vào key của tenant-wide product catalog?
6. U3 bị revoke nhưng TTL Redis chưa hết; hệ thống phải làm gì?
7. `If-None-Match` của U3 có thể được trả `304` mà không kiểm quyền không?
8. Vì sao `Cache-Control: public` nguy hiểm với `/api/me/dashboard`?
9. Chỉ dùng `Vary: Authorization` có tự bảo vệ shared CDN trong mọi trường hợp không?
10. Một async report job lấy tenant từ ThreadLocal có thể sai thế nào?
11. Nếu Redis permission cache timeout, có thể mặc định ALLOW cho U3 không?
12. Khi tenant A/B có cùng order ID, source SQL cần ràng buộc gì?
13. Có thể dùng PostgreSQL RLS để không cần scoped Redis cache key không?
14. Một key `tenantId + userId` không delimiter có thể collision thế nào?
15. `COUNT=0` tenant A và `NOT_FOUND` tenant B khác nhau ra sao?
16. Tại sao user U1 admin sửa cached object ở Caffeine để masking cho U2 là không an toàn?
17. Redis Cluster hash tag `{tenant-A}` có cung cấp ACL tenant không?
18. Redis PubSub event revoke bị mất có thể tạo rủi ro gì? Cần phương án nào?
19. GraphQL DataLoader global cache theo `orderId` có vấn đề nào?
20. Báo cáo xuất object storage cần kiểm quyền ở mấy thời điểm?
21. Những metric nào giúp phát hiện cache scope mismatch mà không log PII?
22. Các integration test nào phải warm cache bằng U1 trước khi gọi U2/U3/V1?
23. Nếu cần xóa dữ liệu cá nhân, chỉ deny API có đáp ứng data retention policy không?
24. Cache hit rate 99,5% có chứng minh không có rò dữ liệu không?
25. Hãy thiết kế runbook khi phát hiện tenant B đã nhận order của tenant A.

### Lời giải định hướng

- **Identity:** cache key bao phủ tenant + đúng audience/visibility + resource + representation version; không tin tenant input chưa authorize.
- **Authorization:** luôn chạy trước cache lookup và trước `304`; quyền phải còn hiệu lực sau revoke.
- **Payload:** immutable DTO, không mutate Caffeine cached object theo principal; cache value có scope metadata để phát hiện mismatch.
- **Source:** tenant predicates hoặc RLS có kiểm thử, không nhầm RLS với bảo vệ cache hit.
- **Multi-tier:** cùng canonical key logic tại Caffeine L1 và Redis L2.
- **HTTP:** private/no-store phù hợp với personal data; shared CDN không được reuse response personalized một cách thiếu phân vùng.
- **Async/reactive:** context phải được truyền/đọc đúng lifecycle; background job cần kiểm scope theo policy.
- **Revocation:** authorization source/generation/invalidation có SLO, không chỉ TTL của entity.
- **Failure:** permission cache timeout không được tự ALLOW; fallback hoặc fail-closed.
- **Operations:** tests warm-hit U1→U2/U3/V1, concurrency, proxy, DataLoader, 304, Redis failover và data deletion.

### Checklist nghiệm thu

- [ ] Tenant ID được xác minh từ authenticated principal/membership.
- [ ] User/resource/field permission được kiểm trên mọi request.
- [ ] Cache key có đủ tenant, visibility, resource và representation dimensions.
- [ ] Key canonicalization không collision và không lộ PII.
- [ ] Caffeine L1, Redis L2, ORM/query caches dùng scope đúng.
- [ ] Cached value có schema/tenant/audience metadata và immutable.
- [ ] Không mutate cached object để tạo per-user response.
- [ ] Có phân biệt dữ liệu tenant-wide với dữ liệu personalized.
- [ ] Spring `@Cacheable` hit không bypass authorization.
- [ ] Method security/proxy order hoặc façade được test thực tế.
- [ ] GraphQL DataLoader/request memoization không vượt scope.
- [ ] WebFlux Reactor Context và async executor không rò tenant.
- [ ] Permission revocation không bị trì hoãn ngoài SLO vì cache.
- [ ] Permission cache failure không mặc định ALLOW.
- [ ] HTTP/CDN không shared-cache response private trái policy.
- [ ] ETag/304 không được bỏ qua authorization.
- [ ] Negative 404 cache không trộn các principals.
- [ ] Source DB query có tenant predicate/RLS đúng.
- [ ] Redis ACL/network/TLS/secret handling có kiểm soát.
- [ ] Cache values/keys/logs/metrics không chứa bí mật không cần thiết.
- [ ] Report export/object storage kiểm quyền và retention.
- [ ] Dữ liệu bị xóa/revoke có data lifecycle purge đúng policy.
- [ ] Có test warm cache by allowed actor → denied actor.
- [ ] Có test concurrency cùng order ID trên nhiều tenant.
- [ ] Có incident runbook, metrics scope mismatch và revocation lag.

## Kết luận

**Ngăn đọc chéo người dùng và chéo đơn vị thuê là một yêu cầu bảo mật end-to-end, không phải chỉ việc thêm `tenantId` vào Redis key.** Một cache hit hợp lệ phải đúng **tenant, resource, effective visibility/role, representation, schema, phiên bản và freshness**, đồng thời người đọc **còn được phép truy cập tại thời điểm request**. Key thiếu scope có thể làm lộ dữ liệu giữa tenants; cache quá rộng theo role có thể làm lộ field nhạy cảm; cache riêng theo user nhưng không kiểm revoke vẫn có thể phục vụ người đã mất quyền.

Trong module **DATA_CACHING**, Caffeine, Redis, Spring Cache, ORM, GraphQL DataLoader và HTTP/CDN đều phải tôn trọng cùng **authorization boundary**. Dùng scope từ nguồn xác thực, cache key chuẩn hóa, DTO immutable, source tenant predicates/RLS, permission freshness riêng, invalidation/generation sau revoke và fail-closed cho quyết định quyền không thể xác minh. Kiểm chứng bằng **warm-hit cross-tenant/cross-user tests, concurrency, reactive/async context tests, 304/CDN tests** và giám sát mismatch/revocation lag. **Cache chỉ được làm nhanh đường đọc đã được cấp quyền; nó không được tạo thêm quyền đọc mới chỉ vì một entry đang tồn tại.**
