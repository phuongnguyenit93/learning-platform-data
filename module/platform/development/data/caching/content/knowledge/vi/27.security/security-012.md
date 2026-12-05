# Quản lý quyền xóa cache và nhật ký thao tác vận hành

> **Chương:** Bảo mật  
> **Module:** DATA_CACHING  
> **Đề bài:** Quản lý quyền xóa cache và nhật ký thao tác vận hành  
> **Bối cảnh:** Cache được dùng để giảm độ trễ và tải nguồn dữ liệu, nhưng thao tác xóa/invalidate sai phạm vi có thể gây quá tải DB, gián đoạn dịch vụ, trả dữ liệu cũ sau khi nạp lại, hoặc vô tình vượt ranh giới tenant. Bài học thiết kế cơ chế quyền, phê duyệt, thực thi và audit cho Spring Boot, Caffeine, Redis và HTTP/CDN cache.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền **đọc**, **ghi**, **xóa key**, **invalidate theo namespace/tag**, **xóa cả region** và **xóa toàn bộ cache**.
2. Xây dựng mô hình **least privilege** kết hợp RBAC, ABAC, scope theo tenant/environment và phê duyệt cho thao tác rủi ro.
3. Thiết kế API/worker quản trị cache không cho caller tự cung cấp Redis command, wildcard pattern, host hoặc arbitrary cache key.
4. Hiểu khác biệt giữa Redis `DEL`, `UNLINK`, `SCAN` và `FLUSHDB`/`FLUSHALL`; biết khi nào nguy cơ cache avalanche nghiêm trọng.
5. Phối hợp invalidation giữa Caffeine L1, Redis L2, Spring Cache và CDN mà không tuyên bố thao tác đã hoàn tất khi mới chỉ được nhận.
6. Thiết kế workflow **request → validate → dry-run → approve → execute → verify → audit**, có rate limit, blast-radius budget và break-glass được kiểm soát.
7. Phân biệt nhật ký hoạt động ứng dụng, nhật ký quản trị và **audit trail có thể đối soát**, bảo vệ log trước sửa/xóa trái phép.
8. Gắn actor, service identity, ticket, lý do, scope, version, timestamps, operation ID, outcomes và correlation ID vào nhật ký.
9. Ngăn logs/key patterns làm lộ PII, secrets, tenant IDs không được phép hoặc dữ liệu hồ sơ.
10. Kiểm thử thao tác bị từ chối, xóa nhầm tenant, duplicate/reordered events, partial execution, retry, stale repopulation và phục hồi sau sự cố.
11. Đánh giá tác động lên hit rate, Redis/DB QPS, TTL, source freshness và SLO trước khi phê duyệt một lần xóa lớn.
12. Viết runbook và checklist để đội vận hành có thể thực thi an toàn khi cần giải quyết stale cache hoặc sự cố bảo mật.

## 1. Xóa cache là thao tác có quyền lực cao

Một lệnh xóa cache chỉ dài vài ký tự nhưng có thể ảnh hưởng hàng triệu request. Ví dụ:

- Support cần làm mới hồ sơ của một user nhưng vô tình xóa toàn bộ namespace của tenant.
- Một service account chỉ cần invalidate `productSummary` lại được quyền chạy `FLUSHALL` trên Redis shared instance.
- Một admin ở staging gửi nhầm yêu cầu purge tới CDN production vì endpoint được cấu hình từ biến môi trường sai.
- Một nhân viên đã chuyển nhóm vẫn có token/role cũ cho phép purge cache của tenant trước đây.
- Sau khi purge Redis, hàng chục pods Caffeine còn giữ value cũ và nạp lại bản đó vào Redis.
- Không có audit record nên không biết ai đã chạy thao tác, lệnh nào thực thi hoặc bao nhiêu key bị ảnh hưởng.

**Quyền xóa cache phải được quản trị như một hành động thay đổi trạng thái hạ tầng và khả năng hiển thị dữ liệu**, không phải chỉ là một tiện ích debug.

### Mục tiêu kép

\[
\text{An toàn vận hành}
=
\text{Đúng quyền}+
\text{Đúng phạm vi}+
\text{Đúng thời điểm}+
\text{Có thể truy vết}
\]

Đồng thời:

\[
\text{Hiệu quả cache}
=
\text{Giảm tải nguồn}
-
\text{Chi phí miss/refresh/invalidation}
\]

Một thao tác xóa “thành công” về mặt lệnh nhưng gây DB outage hoặc lộ dữ liệu vì refill sai vẫn là thất bại ở cấp hệ thống.

## 2. Thuật ngữ: xóa key không phải lúc nào cũng là invalidate nghiệp vụ

| Thao tác | Nghĩa | Giới hạn |
| --- | --- | --- |
| **Evict** | Loại entry khỏi cache theo policy hoặc do yêu cầu | Không tự sửa source DB |
| **Delete key** | Xóa mapping vật lý ở cache cụ thể | Cache tier khác vẫn có thể giữ bản cũ |
| **Invalidate** | Làm cached value không còn hợp lệ để sử dụng | Có thể thực hiện bằng version/generation thay vì xóa ngay |
| **Purge CDN** | Yêu cầu CDN loại hoặc đánh dấu stale response cache | Không xóa browser cache và không đảm bảo origin đã fresh |
| **Region clear** | Loại mọi entries của một vùng cache logic | Phụ thuộc implementation và cách định danh |
| **Flush** | Redis `FLUSHDB`/`FLUSHALL` theo phạm vi lệnh | Rất rộng; đặc biệt nguy hiểm với Redis shared |
| **Expire** | Entry hết TTL và không còn fresh theo policy | Không chứng minh DB đã thay đổi |
| **Source delete** | Xóa dữ liệu có thẩm quyền trong DB | Không đồng nghĩa các cache đã được dọn |

**Không đánh đồng cache deletion với yêu cầu xóa dữ liệu cá nhân.** Việc xóa PII theo chính sách có thể còn liên quan logs, backups, snapshots và client copies; Redis DEL chỉ tác động tới một phần vòng đời dữ liệu.

### Hai dạng invalidation

1. **Physical deletion:** bỏ Redis key/Caffeine entry/CDN representation.
2. **Logical invalidation:** tăng generation hoặc revision floor để read path không dùng value cũ, sau đó garbage-collect entries cũ bằng TTL/cleanup.

Với nhiều tiers và concurrent loaders, logical invalidation có thể là lớp bảo vệ correctness quan trọng hơn một lệnh DEL đơn lẻ.

## 3. Vì sao người vận hành cần quyền xóa cache?

Những lý do hợp lệ có thể gồm:

- Một sản phẩm được cập nhật nhưng cache projection không được invalidated sau DB commit.
- Một cấu hình công khai vừa đổi; CDN vẫn giữ representation cũ.
- Một schema/serializer thay đổi làm một nhóm Redis entries không đọc được.
- Một tenant chuyển quyền/visibility; cached projection cần bỏ.
- Một sự kiện an ninh cần chặn việc tái sử dụng cache response sai.
- Một rolling deploy phát hiện namespace version cũ còn được sử dụng không mong muốn.

Tuy nhiên **mỗi lý do cần phạm vi và phương án khác nhau**. Đối với stale product p17, không có lý do mặc định để xóa toàn bộ Redis của mọi service. Đối với privacy incident, xóa cache có thể cần thiết nhưng **phải sửa ranh giới authorization/cache key** nếu không value nhạy cảm sẽ được cache lại.

Một quyền vận hành tốt trả lời được: *Ai được yêu cầu hành động nào, trên đối tượng nào, trong môi trường nào, vì lý do gì, với những rào chắn nào, và ai xác nhận kết quả?*

## 4. Threat model cho chức năng quản trị cache

| Mối đe dọa | Nguyên nhân | Tác hại |
| --- | --- | --- |
| Xóa chéo tenant | Key/namespace thiếu tenant hoặc caller tự đặt tenant | Mất hit rate, lộ hoặc sai dữ liệu |
| Purge toàn vùng trái phép | Service credential quá rộng | Redis/DB avalanche |
| Dùng nhầm production | Host hoặc environment từ request body | Gây gián đoạn production |
| Nhân viên không còn quyền | Token role cũ, không kiểm entitlement hiện hành | Thao tác trái phép |
| Purge qua URL tùy ý | Adapter nhận arbitrary hostname | SSRF, purge nhầm zone, abuse |
| Wildcard pattern injection | Dùng pattern caller cung cấp vào SCAN | Xóa nhiều keys hơn phê duyệt |
| Audit bị sửa/xóa | Admin có quyền cùng lúc ghi/xóa log | Mất bằng chứng |
| Log lộ thông tin | Ghi token, PII, raw cache values vào audit | Vi phạm quyền riêng tư |
| Duyệt một phạm vi, chạy phạm vi khác | TOCTOU giữa preview và execution | Vượt blast-radius budget |
| Retry không idempotent | Job được gửi lặp nhưng không dedupe | Purge storm |
| Old loader tái nạp | DEL xong loader phiên bản cũ PUT lại | Nội dung cũ trở lại |
| Invalidation partial | Redis xóa, L1/CDN chưa xóa | Phản hồi không nhất quán |
| Break-glass bị lạm dụng | Không giới hạn thời gian/giám sát | Thao tác diện rộng không giám sát |
| Thiếu audit event khi request bị chặn | Chỉ log success | Không thấy hành vi dò quyền |

**Chỉ ẩn nút “Flush” trên giao diện không bảo vệ backend.** API và service/Redis credentials phải enforce quyền độc lập với UI.

## 5. Nguyên tắc quyền tối thiểu (least privilege)

Người hoặc service chỉ được cấp đúng quyền cần cho nhiệm vụ cụ thể, trong phạm vi nhỏ nhất.

Ví dụ:

```text
product-service publisher:
  Can request INVALIDATE(productSummary, own namespace)
  Cannot invoke FLUSHDB or purge arbitrary CDN zone.

support agent:
  Can request dry-run for one account's non-sensitive cache region
  Cannot execute production bulk deletion directly.

on-call engineer:
  Can execute approved purge under incident/ticket scope
  Cannot query user data or delete audit logs.

security responder:
  Can initiate emergency narrowly-scoped invalidation
  Requires separate break-glass path for zone-wide operations.
```

### Phân cấp hành động gợi ý

| Quyền logic | Phạm vi | Độ rủi ro thông thường |
| --- | --- | --- |
| `cache.readMetadata` | Xem metrics/namespace statistics | Thấp hơn, vẫn có thể lộ metadata |
| `cache.invalidation.preview` | Dry-run một scope được phép | Trung bình nếu preview chứa IDs |
| `cache.invalidate.key` | Exact logical cache key | Thường thấp hơn |
| `cache.invalidate.entity` | Tất cả projections của một entity | Trung bình |
| `cache.invalidate.region` | Một cache region | Cao |
| `cache.invalidate.tenant` | Nhiều region trong tenant | Cao |
| `cache.invalidate.global` | Mọi tenant/cache của service | Rất cao |
| `cache.redis.flushDatabase` | Toàn Redis logical DB | Rất cao và dễ vượt service |
| `cache.redis.flushAll` | Mọi logical DB của Redis instance | Cực cao |
| `cache.audit.read` | Đọc audit records | Quyền riêng, cần kiểm soát |
| `cache.audit.export` | Xuất audit records | Quyền riêng, có giới hạn |
| `cache.override.breakglass` | Bỏ qua quy trình thường trong khẩn cấp | Cực cao, đặc biệt giám sát |

Độ rủi ro thực phụ thuộc topology và dữ liệu. Một exact key có thể là permission marker quan trọng, còn một region test disposable có thể ít tác động hơn; cần có policy classification.

## 6. Phân biệt RBAC, ABAC và approval workflow

**RBAC:** role như Developer, CacheOperator, OnCall, SecurityResponder. Dễ quản trị nhưng role đơn lẻ không trả lời được tenant/env/size.

**ABAC:** điều kiện bổ sung:

- Environment: dev/staging/prod.
- Cache region/service owner.
- Tenant hiện hành được người thực hiện phép thao tác.
- Loại hành động và số keys ước lượng.
- Tình trạng incident/change ticket.
- Thời gian, địa điểm truy cập quản trị, thiết bị/trust posture khi có.
- Approval status, expiry và phiên bản của kế hoạch đã duyệt.

**Workflow approval:** quyền đề xuất khác quyền duyệt/thi hành. Một người được phép tạo đề xuất xóa 20.000 keys chưa chắc được phép duyệt nó.

### Pseudocode policy

```text
allow EXECUTE if
  principal.active = true
  and principal has cache.invalidate permission
  and action.region in principal.allowedRegions
  and action.environment in principal.allowedEnvironments
  and action.tenantScope subsetOf principal.allowedTenantScopes
  and action.effectSize <= configuredBudget
  and approval matches exact normalized plan digest
  and approval not expired
  and no policy safety constraint denies execution
else DENY
```

**Deny-by-default:** khi identity, source policy, scope, approval hoặc audit sink không xác minh được, không cấp thao tác phá cache. Fallback “tạm cho chạy vì operator đang cần gấp” chỉ được phép qua một break-glass path được định nghĩa trước.

## 7. Hai danh tính: người yêu cầu và service thực thi

Trong hệ thống thực, một request đến admin API thường dẫn tới worker dùng service credential để gọi Redis/CDN. Cần ghi cả:

1. **Human actor:** người đăng nhập đã bấm yêu cầu, thuộc nhóm/quyền nào ở thời điểm đó.
2. **Authenticated workload identity:** service/job được phép kết nối cache và thi hành operation.

Không được chỉ ghi `actor=cache-worker`. Nếu như vậy, audit không thể trả lời ai đã kích hoạt. Cũng không được tin `requestedBy` trong JSON do caller tự nhập.

```mermaid
sequenceDiagram
    participant H as Human operator
    participant API as Admin API
    participant P as Policy/approval
    participant Q as Durable job queue
    participant W as Scoped worker
    participant R as Redis/CDN
    participant A as Audit store
    H->>API: Authenticated request + reason + scope
    API->>P: Check entitlements and plan
    P-->>API: Allowed / denied / approval required
    API->>A: Record attempted action
    alt Approved
        API->>Q: Enqueue signed/validated operation plan
        Q->>W: Deliver operation
        W->>P: Recheck execution-time policy and plan
        W->>R: Scoped invalidation
        W->>A: Record applied/failed outcomes
    else Denied
        API-->>H: 403 or policy-specific denial
    end
```

Người thực thi trong audit record nên được biểu diễn ở cả hai lớp: original human actor (on-behalf-of) và workload identity đang dùng quyền hạ tầng.

## 8. Không dùng quyền Redis admin thay cho quyền nghiệp vụ

Redis ACL có thể hạn chế commands/key patterns ở cấp Redis server. Đó là defense-in-depth; nó **không hiểu**:

- Ai là tenant owner trong ứng dụng.
- Một support agent có được purge profile của account này không.
- Source revision mới đã commit chưa.
- Một delete đã có approval cho số lượng keys nào.
- Purge CDN có làm phát sinh 20.000 DB queries/s không.

Vì vậy cần cả:

1. **Business policy** trong authenticated admin API/worker.
2. **Infrastructure permissions** hẹp nhất ở Redis/CDN.
3. **Runtime safety controls**: limits, preview, source budget, idempotency.
4. **Audit trail** tách khỏi hệ thống cache đang thao tác.

Không dùng Redis ACL mặc định cho một service account để cho phép mọi `@dangerous` commands rồi trông cậy vào UI.

## 9. Mẫu phân quyền dịch vụ theo ranh giới cache

Một ma trận minh họa:

| Identity | Đọc payload | Xóa exact key | Xóa region | Redis flush | Đọc audit |
| --- | --- | --- | --- | --- | --- |
| API reader service | Có trong own region | Không | Không | Không | Không |
| Cache writer/loader | Đúng own keys | Có nếu cần theo protocol | Không | Không | Không |
| Scoped invalidation worker | Không nhất thiết | Có trong allowlist | Hạn chế / qua approval | Không | Chỉ ghi outcomes |
| On-call operator | Không trực tiếp | Qua admin API | Qua approval | Không mặc định | Có metadata theo role |
| Security break-glass | Theo policy | Có | Có với guard | Chỉ exception có phê duyệt | Audit read |
| Audit reviewer | Không | Không | Không | Không | Read-only |
| Platform infrastructure admin | Quyền hạ tầng riêng có giám sát | Tùy nhu cầu | Tùy nhu cầu | Có thể có nhưng cần control | Không tự có quyền sửa audit |

**Phải tách quyền yêu cầu thao tác và quyền xem payload.** Một operator có thể xóa cached profile của account theo incident ID mà không được đọc email, token hoặc private fields của account đó.

## 10. Redis DEL/UNLINK/FLUSH: lệnh nào cần hạn chế nhất?

| Redis operation | Tác dụng khái quát | Rủi ro cần quản lý |
| --- | --- | --- |
| `DEL key` | Xóa key cụ thể, tác động giải phóng bộ nhớ theo kiểu xử lý server | Đúng key/scope hay không |
| `UNLINK key` | Tách key khỏi keyspace, phần thu hồi bộ nhớ xử lý bất đồng bộ | Không phải bảo đảm memory giảm ngay |
| `EXPIRE key seconds` | Đặt thời gian hết hạn | Có thể khiến dữ liệu stale hoặc key bị xóa sớm |
| `PERSIST key` | Bỏ TTL | Có thể giữ data nhạy cảm quá lâu |
| `SCAN` | Duyệt keyspace incremental | Kết quả không là snapshot atomic, scan rộng có tải |
| `KEYS pattern` | Quét keyspace theo pattern có thể chặn luồng phục vụ khi tập lớn | Tránh trên production |
| `FLUSHDB` | Xóa toàn bộ keys của Redis logical DB được chọn | Shared DB có thể chứa nhiều service |
| `FLUSHALL` | Xóa toàn bộ keys trên Redis instance (mọi logical DB) | Blast radius rất lớn |
| `CONFIG` / `ACL` / `EVAL` | Thay cấu hình/ACL hoặc chạy script | Không phải quyền purge thông thường |

Redis có thêm commands và semantics tùy version/topology. **Cần kiểm tra Redis ACL và provider API theo phiên bản thực** trước khi dùng mẫu lệnh; không suy mọi managed Redis cho phép giống self-hosted.

### Vì sao `UNLINK` không phải “DEL an toàn hơn”?

`UNLINK` thường giảm công việc giải phóng memory synchronous cho key lớn, nhưng vẫn **xóa mapping ngay theo semantics lệnh** khi thành công. Nó không hạ rủi ro mất hit rate hay DB avalanche. Nếu xóa hàng triệu keys đúng cú pháp, hệ thống vẫn có thể chịu hàng triệu cache misses.

## 11. Redis ACL: chặn commands và giới hạn key patterns

Một ví dụ **minh họa cho tài khoản test** với namespace rất cụ thể:

```text
ACL SETUSER scoped_reader on >example-only-secret resetkeys resetcommands ~cache:catalog:prod:* +get +mget +exists +ttl +pttl
```

Không copy ví dụ này vào production:

- Secret phải được quản lý qua secret manager, không đưa command chứa password lên lịch sử shell/logs.
- Lựa chọn ACL syntax và command subcommand/key patterns phải xác minh theo Redis version.
- Redis key patterns là một lớp hạn chế byte-key; chúng **không tự xác thực tenant/business authorization**.
- Lệnh `MGET` có thể yêu cầu mọi key truy cập đều match allowed patterns.
- Một client thực tế có thể cần thêm commands; phải test đúng tập tối thiểu, không cấp `+@all` cho tiện.
- Prefix giống nhau nhưng schema không có chuẩn có thể khiến các vùng dịch vụ trùng key.
- Managed Redis có thể có user/role controls và hạn chế đặc thù.

Với worker invalidation, cấp **chỉ các commands cần thiết** (ví dụ thao tác với exact keys nằm trong namespace của service) và không cấp `FLUSHDB`/`FLUSHALL`.

### Defense in depth

Ngay cả khi ACL ngăn xóa key ngoài prefix, operator có thể xóa **toàn bộ keys bên trong prefix** nếu nghiệp vụ không đặt thêm giới hạn. Do đó API vẫn phải kiểm region, tenant, exact targets, quotas và approval.

## 12. Redis Cluster và giới hạn quyền thao tác diện rộng

Trong Redis Cluster:

- Key được phân bố theo hash slot/primary owner.
- Một câu lệnh tác động một node có thể **không** xóa toàn bộ logical cache trên mọi primary.
- Các câu lệnh multi-key có ràng buộc slot/command semantics.
- Không có một giao dịch xoá tất cả keys xuyên các cluster nodes theo cách mặc định.
- Failover/reshard trong lúc thao tác có thể làm một số keys đổi owner.
- Một kết quả từ node không tự chứng minh tất cả shards đã được xử lý.

Nếu quản trị viên yêu cầu “clear region” và worker chỉ chạy trên một Redis node, kết quả có thể là **partial invalidation**. Nếu worker lặp chạy trên mọi node, blast radius/tải/permission phải được đo và bảo vệ.

**Không dùng `FLUSHALL` trên mỗi primary như một thủ thuật xóa region.** Đây là yêu cầu hiệu ứng rộng hơn hẳn và khó kiểm soát. Đối với namespace lớn, generation switch thường là phương án đáng cân nhắc hơn.

## 13. Tách môi trường và tenant là lớp bảo vệ bắt buộc

Key prefix là công cụ tổ chức và bổ sung scope, **không thay hạ tầng tách biệt**.

Ví dụ:

```text
cache:prod:catalog:t42:product:p17:v3
cache:staging:catalog:t42:product:p17:v3
cache:prod:catalog:t77:product:p17:v3
```

Một namespace bị lỗi hoặc một service account có quyền rộng có thể xóa nhiều môi trường/tenant nếu cùng Redis instance và không bị chặn. Khuyến nghị:

- Tách production khỏi dev/staging bằng endpoints, credentials, ACL và network controls phù hợp.
- Với multi-tenant, đưa tenant scope đúng vào key; không tin tenant trong URL/request body là quyền sở hữu.
- Cấp quyền admin API theo tenant/environment được xác thực.
- Tenant-only operator không được dùng pattern không mang tenant.
- Tenant ID trong key không phải bí mật thay access control.
- Khi copy dữ liệu từ prod sang staging để test, áp data-handling policy; không dùng real secrets.
- Dùng allowlist region names và schema versions; không cho caller tự đặt prefix tùy ý.

**Chính sách quan trọng:** request môi trường production phải không bao giờ cho phép caller gửi arbitrary Redis host/port để worker kết nối. Endpoint được chọn bởi deployment config đã kiểm soát, không phải JSON của người dùng.


## 14. Phân loại phạm vi xóa: key, entity, region, tenant, toàn hệ thống

Đầu vào API quản trị không nên là “Redis command”; nó nên là một **ý định nghiệp vụ được kiểm soát**.

```json
{
  "action": "INVALIDATE_ENTITY",
  "environment": "production",
  "service": "catalog-service",
  "region": "productSummary",
  "tenantId": "t42",
  "entityId": "p17",
  "expectedMinimumRevision": 218,
  "reasonCode": "SOURCE_UPDATED",
  "ticketId": "INC-2026-0107"
}
```

Worker xây dựng một **invalidation plan** từ registry/key codec tin cậy. Caller không được tự truyền Redis hostname, script, wildcard pattern, lệnh FLUSH hoặc danh sách raw Redis keys tùy ý.

| Loại | Input được phép | Kiểm tra quan trọng |
| --- | --- | --- |
| Exact entity | Tenant + region + opaque entity ID | Ownership, scope, key codec |
| Projection group | Entity + dependency tags | Dependency graph chính xác |
| Cache region | Region enum từ server | Approval, count/QPS budget |
| Tenant cache | Tenant được xác minh | Kích thước và nguy cơ cross-tenant |
| Generation switch | Namespace + revision floor | Source readiness, kế hoạch |
| CDN object/tag | Zone + allowlisted tag | Zone permission và impact |
| Full environment flush | Không self-service thông thường | Break-glass và phê duyệt đặc biệt |

**Mỗi quyền phải gắn với action, resource, environment và scope**, không chỉ một cờ `isCacheAdmin`.

## 15. Exact-key invalidation là mặc định dễ kiểm soát hơn

Một yêu cầu làm mới entity có thể được chuyển thành key chuẩn tại server:

```text
cache:prod:catalog:t42:product:p17:v3
```

Quy trình:

1. Xác thực caller và tenant scope.
2. Xác minh region `productSummary` thuộc service catalog.
3. Resolve key từ server-side codec; không chấp nhận arbitrary raw key.
4. So revision/generation khi use case cần.
5. Ghi intent và authorization decision vào audit.
6. Giao job có idempotency key cho worker đúng phạm vi.
7. Worker dùng credential hạn chế chỉ với namespace này.
8. Ghi Redis ack/count và trạng thái L1/CDN nếu có.
9. Xác minh rằng read path không tái nạp stale version.

**Ngay cả exact key cũng có thể nhạy cảm.** Xóa permission/rate-limit marker có thể làm suy yếu cơ chế bảo vệ; key được phép xóa phải phụ thuộc data classification, không chỉ kích thước.

## 16. Xóa theo prefix/pattern: không dùng wildcard tự do

Anti-pattern:

```text
KEYS cache:prod:*
DEL <all results>
```

Nó có thể làm Redis bị chặn trên keyspace lớn, xóa chéo regions và tạo cache avalanche. Nếu bắt buộc xóa một namespace lớn, worker có thể duyệt bằng `SCAN` incremental, gửi `DEL`/`UNLINK` theo batches đã kiểm soát.

Nhưng:

- `SCAN` không cung cấp snapshot atomic.
- Có thể thấy duplicates trong những hoàn cảnh được Redis định nghĩa; keyspace thay đổi đồng thời nên preview và execution có thể khác nhau.
- `COUNT` là hint, không phải giới hạn chính xác mỗi batch.
- `MATCH` chỉ là lọc pattern, **không phải authorization**.
- Redis Cluster cần xem đủ các primary nodes tương ứng.
- Operation có thể dừng giữa chừng sau khi đã xóa một phần.
- Key pattern sai có thể match nhiều tenants hơn định tính ban đầu.

Ưu tiên dependency index, tag hoặc **generation switch** nếu thường xuyên phải invalidation theo nhóm. Nếu dùng scan, cần max keys, time budget, source-load budget, pause/resume, approval và audit từng batch.

## 17. Invalidation bằng namespace generation

Thay vì quét/xóa hàng triệu entries:

```text
cache:catalog:prod:g41:t42:product:p17
cache:catalog:prod:g41:t42:product:p18

Sau khi chuyển generation:
cache:catalog:prod:g42:t42:product:p17
cache:catalog:prod:g42:t42:product:p18
```

Read path dùng **current generation** đã được xác nhận để chọn key. Keys generation cũ không được lookup nữa và có thể hết hạn theo TTL.

Ưu điểm:

- Không cần xóa vật lý toàn keyspace đồng thời.
- Giảm scan/command overhead.
- Có thể chống loader cũ ghi ngược vào generation hiện hành.
- Dễ log thay đổi `g41→g42`.

Nhưng:

- Nếu generation pointer tại Caffeine L1 stale, pods có thể còn đọc g41.
- Old keys vẫn chiếm memory; cần capacity headroom.
- Cold misses sau switch có thể làm DB quá tải.
- Rollback sang generation cũ có thể **không an toàn** sau privacy/permission revoke.
- Generation quá rộng làm giảm hit rate không cần thiết.

**Logical invalidation không có nghĩa đã xóa PII khỏi Redis backups hoặc storage.** Không dùng nó thay quy trình data deletion/retention.

## 18. CDN purge: cấp quyền theo zone và loại thao tác

Một API provider-specific có thể purge một URL, tag, prefix hoặc zone. Ví dụ logical request nội bộ:

```json
{
  "target": "CDN",
  "operation": "PURGE_TAG",
  "zone": "public-shop-production",
  "tag": "product:p17",
  "reasonCode": "PRODUCT_UPDATED",
  "expectedRevision": 218
}
```

Adapter chỉ được phép gọi **zone đã allowlist** bằng credentials được scope. Caller không được nhập URL/host endpoint của purge API hoặc tự chọn secret.

### Kiểm soát bắt buộc

1. Quyền purge URL/tag khác quyền purge-all zone.
2. Không đặt raw PII vào public cache tags.
3. Normalized URL và query phải tương ứng cache key provider.
4. Provider trả `accepted` không nghĩa mọi POP đã xóa.
5. Purge CDN không xóa bản browser HTTP cache.
6. Origin phải sẵn sàng phục vụ revision mới, nếu không CDN có thể cache lại bản cũ.
7. Audit phải chứa provider job ID, zone, operation ID, counts và tiến độ propagation khi kiểm chứng được.
8. Một incident có nhiều CDNs phải xác minh từng provider/zone, không chỉ đường mạng cục bộ.

**Quản lý quyền xóa CDN thuộc cùng control plane bảo mật nhưng có credentials và semantics riêng với Redis.**

## 19. Spring Cache và Caffeine: không expose CacheManager trực tiếp

Spring Boot có thể cho code truy cập:

```java
cacheManager.getCache("productSummary").evict(key);
cacheManager.getCache("productSummary").clear();
```

Điều này không đồng nghĩa application đã có authorization, audit, blast-radius limits hay multi-tier invalidation.

- `clear()` có thể xóa toàn một region của provider.
- `Caffeine.invalidateAll()` ở pod A không tự invalidate L1 của pod B.
- Redis-backed region clear có thể dùng scan/delete, phụ thuộc serializer/prefix/implementation.
- Trong Spring proxy mode, `@CacheEvict` chỉ áp khi call đi qua advice theo cấu hình.
- Cache operations khi timeout không nên được che thành success mà bỏ audit.
- Sau Redis DEL, concurrent loader có thể put lại stale version.

Ví dụ:

```java
@CacheEvict(cacheNames = "productSummary",
            key = "#tenantId + ':' + #productId")
public void invalidateProduct(String tenantId, String productId) {
    // Không phải authorization boundary.
}
```

**Dùng authorized service/worker điều phối**, thay vì expose một HTTP endpoint kiểu “region + key + call CacheManager” cho mọi authenticated user.

## 20. API quản trị dưới dạng yêu cầu thay đổi có cấu trúc

Một bộ API **minh họa do ứng dụng tự định nghĩa**:

```http
POST /internal/cache-invalidation/requests
Authorization: Bearer <operator-token>
Idempotency-Key: <opaque-request-id>
Content-Type: application/json

{
  "scope": {
    "environment": "production",
    "service": "catalog-service",
    "region": "productSummary",
    "tenant": "t42",
    "entityIds": ["p17"]
  },
  "action": "INVALIDATE_ENTITY",
  "reasonCode": "STALE_RESPONSE",
  "ticket": "INC-2026-0107",
  "expectedSourceRevision": 218,
  "dryRun": true
}
```

Possible endpoints:

```text
POST /internal/cache-invalidation/requests
GET /internal/cache-invalidation/requests/{id}
POST /internal/cache-invalidation/requests/{id}/approve
POST /internal/cache-invalidation/requests/{id}/execute
POST /internal/cache-invalidation/requests/{id}/cancel
```

**Server xác định** actor từ identity được chứng thực, roles/entitlements hiện hành, endpoints từ trusted config, key codec, risk score và approval policy. Caller không thể gửi `skipApproval=true` hoặc `actAs=superadmin`.

Preview không trả payload cached data hoặc PII: chỉ thông tin phạm vi, size estimate, warnings, source impact và trạng thái phê duyệt.


## 21. Two-person approval và chống duyệt nhầm phạm vi

Với thao tác production tác động nhiều keys, dùng nguyên tắc người đề xuất **khác** người phê duyệt nếu risk policy yêu cầu.

```text
Operator A:
  Đề xuất invalidate tenant t42, region productSummary.
  Ticket INC-2026-0107.
  Dry-run ước tính 18.000 keys, dự báo origin QPS tăng.

Approver B:
  Kiểm normalized plan, giới hạn thực thi và thời hạn.
  Duyệt đúng plan digest và operation ID.

Worker:
  Recheck plan còn hiệu lực, người duyệt hợp lệ, quota.
  Xóa theo batch, audit outcomes và verify.
```

Approval phải gắn với **plan digest, environment, scope, action mode, max affected keys, expected revision, reason/ticket, expiry** và người duyệt. Không cho thay target sau approval. Khi scope thay đổi hoặc count vượt mức cho phép, bắt buộc xin duyệt lại.

**Hai người cùng thiếu quyền không thể cộng quyền để xóa tenant khác.** Requester và approver đều cần đủ quyền đối với vai trò của họ.

## 22. Break-glass: xử lý khẩn cấp nhưng không vô danh

Có sự cố bảo mật nghiêm trọng hoặc stale cache ảnh hưởng sản phẩm cần xử lý nhanh. Break-glass có thể có bước phê duyệt rút gọn, nhưng yêu cầu:

- Identity mạnh và step-up MFA nếu phù hợp.
- Vai trò emergency responder được cấp trước, có expiry.
- Scope, reasonCode, incident ticket bắt buộc.
- Hard-deny với environment hoặc tenant ngoài quyền được cấp.
- Alert real-time tới security/on-call độc lập.
- Audit bền vững ngay cả khi cache gặp lỗi.
- TTL ngắn cho elevated privilege và revoke sau phiên.
- Review hậu kiểm bởi người độc lập.
- Hard rate/command budgets vẫn có thể được giữ.
- Không tự biến quy trình thành mở Redis console chạy `FLUSHALL`.

Một emergency override cũng phải ghi **ai kích hoạt, quyền khẩn cấp được cấp bởi ai, thời gian hiệu lực, phạm vi, commands và outcomes**.

## 23. Dry-run: xem tác động trước khi xóa thật

Preview cần trả tối thiểu:

1. Target environment/service/region/tenant canonicalized.
2. Count ước lượng và sai số khi quét keyspace.
3. Tập vùng L1/L2/CDN bị ảnh hưởng và các variants.
4. Thay đổi hit rate/source QPS dự kiến, tác động p99.
5. Chế độ hard/soft purge/generation switch.
6. Các dependency freshness/authorization cần giữ.
7. Quyền/approval còn thiếu.
8. Max keys/commands/batches và stop conditions.
9. Mốc expiry để plan không được dùng mãi.
10. Cảnh báo “preview không phải snapshot atomic”.

`SCAN` cho biết các keys đang thấy ở thời điểm quét, không khóa keyspace. Key mới có thể xuất hiện giữa dry-run và thực thi; worker phải **enforce hard cap thực tế** và dừng nếu vượt quota hoặc phát hiện target bất thường.

### Chống TOCTOU của plan

Đưa plan qua normalized serialization và digest/hash. Approval ký/gắn digest đó; worker so digest và quyền hiện hành trước execution. Nếu user đổi một field scope, plan mới cần được duyệt lại.

## 24. Hạn mức tác động: an toàn trong lúc thực thi

Ví dụ policy minh họa:

```json
{
  "operationId": "op-20261205-001",
  "maxAffectedKeys": 25000,
  "maxKeysPerBatch": 250,
  "maxBatchesPerMinute": 20,
  "allowedRegions": ["productSummary"],
  "allowedTenants": ["t42"],
  "deadlineSeconds": 900,
  "pauseIfDbQpsAbove": 1400,
  "pauseIfApiErrorRateAbove": 0.02
}
```

Đây là **các số giả định**, không phải production thresholds.

Worker phải:

- Revalidate quyền và policy lúc execute.
- Kiểm tổng keys đã xử lý, không chỉ kích thước batch.
- So scope của từng key với allowlist trước mỗi delete.
- Giữ permitted workload budget trên Redis và downstream DB.
- Pause khi p99/error/source QPS vượt ngưỡng.
- Ghi partial outcomes thay vì coi toàn operation thành công.
- Không tự mở rộng maxAffectedKeys khi cần hoàn thành nhanh.
- Không dựa vào UI để enforce quota.

Một `UNLINK` command được Redis chấp nhận vẫn tạo cache miss ngay; giới hạn Redis CPU không thay thế giới hạn DB fallback.

## 25. Vòng đời yêu cầu và trạng thái cần audit

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Permission denied
    REQUESTED --> PREVIEWED: Normalized plan
    PREVIEWED --> AWAITING_APPROVAL: High-risk
    PREVIEWED --> APPROVED: Low-risk policy
    AWAITING_APPROVAL --> APPROVED: Second approver
    AWAITING_APPROVAL --> EXPIRED: Plan expired
    APPROVED --> RUNNING: Recheck policy and reserve budget
    RUNNING --> PAUSED: Health/budget guard
    RUNNING --> VERIFYING: Batches attempted
    RUNNING --> PARTIAL: Some targets failed
    PAUSED --> RUNNING: Explicit permitted resume
    VERIFYING --> COMPLETED: Contract verified
    VERIFYING --> PARTIAL: Verification mismatch
    APPROVED --> CANCELLED: Cancel before execution
```

| State | Điều có thể tuyên bố |
| --- | --- |
| REQUESTED | Ý định được ghi, chưa xóa |
| REJECTED | Policy chặn; vẫn audit |
| APPROVED | Plan được duyệt, chưa xóa |
| RUNNING | Worker đang thực thi |
| PAUSED | Không thực thi tiếp, **không hoàn tác** các batch đã xóa |
| PARTIAL | Một phần targets đã xóa, một phần chưa/không rõ |
| VERIFYING | Hạ tầng đã ack một số thao tác, đang đối soát |
| COMPLETED | Đã đạt tiêu chí hoàn tất định nghĩa, không mặc định end-to-end fresh |
| CANCELLED | Hủy phần chưa thực thi |
| EXPIRED | Approval/plan không còn hiệu lực |

Một boolean `success=true` không đủ phân biệt accepted vs Redis acknowledged vs L1 cleared vs CDN propagated vs user-visible source revision.

## 26. Durable job và audit không được lệ thuộc cache đang xóa

Mẫu điều phối:

```mermaid
flowchart TD
    A["Authenticated request"] --> B["Authorize + normalize plan"]
    B --> C["Durably store intent, decision, operation ID"]
    C --> D["Outbox / durable job notification"]
    D --> E["Scoped worker + execution-time recheck"]
    E --> F["Redis/Caffeine/CDN batches"]
    F --> G["Record per-target outcomes"]
    G --> H["Verify, reconcile, final audit state"]
```

Điều cần phòng ngừa:

- Redis DEL thành công rồi process crash trước khi ghi audit outcome.
- Ghi audit vào **chính Redis instance** sắp bị FLUSHALL.
- Queue nhận job nhưng database lưu approval chưa commit.
- Retry gửi lại job gây purge storm.
- Worker thất bại mà API vẫn báo “đã xóa xong”.

Mẫu bền hơn:

1. Ghi operation intent + actor + decision trong transactional store trước khi chạy.
2. Dùng outbox cùng transaction với state transition để tránh mất job.
3. Worker ghi “attempt started” trước external action.
4. Sau reply, ghi applied/rejected/failed/unknown outcome.
5. Khi crash giữa command và reply, coi trạng thái là **UNKNOWN_OUTCOME**, reconcile/retry idempotent.
6. Audit store độc lập Redis cache, có retention/bảo vệ ghi riêng.
7. Không hứa exactly-once xuyên DB–Redis–CDN; dùng at-least-once delivery + idempotency khi phù hợp.

**Không xóa thành công rồi mới cố ghi log “cho có”.** Audit là một phần quy trình kiểm soát, không chỉ tiện ích debugging.

## 27. Idempotency và partial execution

Nhiều thao tác như `DEL key` hay `UNLINK key` có hiệu ứng xóa được lập lại tương đối an toàn cho cùng key: lệnh thứ hai có thể báo 0 affected khi key đã không còn. Nhưng điều đó không chứng minh một **operation nhiều bước** là idempotent hoàn toàn.

Ví dụ:

```text
Operation op-101: xóa 5.000 keys
Batch 1/20: applied
Batch 2/20: applied
Batch 3/20: client timeout (server có thể đã xóa)
Worker crash
Retry operation op-101
```

Cần:

- Operation ID ổn định, được claim với lease/fencing.
- Checkpoint per batch hoặc per scope chunk.
- Deduplication trong durable job store.
- Retry với rate budget, không nhân origin misses.
- Không tin “affected=0” nghĩa chưa từng tác động.
- Mỗi retry attempt có attempt ID, thời gian và outcome riêng trong audit.
- Nếu target set thay đổi do concurrent writes, cần versioned plan hoặc giới hạn phạm vi; không biến retry thành quét vô hạn.
- Logic rollback rõ: cache delete thường **không có transaction undo**.

### Idempotency key không phải authorization token

Một caller không được dùng operation ID của người khác để xem hoặc tái chạy job. Admin API phải kiểm requester/role/scope cho mọi request GET/approve/execute/retry.

## 28. Hủy lệnh đang chạy và hiệu ứng không thể đảo ngược

Nếu operator bấm Cancel khi job đang xóa key số 2.000:

- Các keys đã xóa trước đó **không tự quay lại**.
- Redis command in-flight có thể vẫn được server áp dụng dù client hủy/timeout.
- CDN purge job accepted có thể vẫn propagate sau khi request bị cancel.
- Caffeine invalidation event đã phát có thể tiếp tục tới các pods khác.

Vì vậy trạng thái CANCELLED nên có ngữ nghĩa **stopped scheduling new work**, không phải transactional rollback.

Khi cần phục hồi:

1. Dừng batches mới.
2. Chốt audit “các bước đã làm/không rõ”.
3. Ước lượng cold-miss/source impact.
4. Warm lại những key cần thiết theo capacity budget.
5. Kiểm tra source revision/permission trước refill.
6. Không dùng bản cũ từ backup/cache dump để “restore hit rate” nếu đã có data revoke/update.

## 29. Phân quyền worker và kết nối hạ tầng

Một worker có thể dùng service identity với khả năng xóa exact keys trong namespace đã cho. Tuy nhiên chỉ cấp quyền ở network-level còn chưa đủ.

Các tầng kiểm soát:

- mTLS/OIDC workload identity và secret rotation.
- Redis ACL theo commands/key patterns, CDN zone-scoped token.
- Kubernetes/service deployment access restrictions, nếu áp dụng.
- Admin API kiểm tenant/region authorization.
- Worker verify plan digest, approval và current policy.
- Request queue chỉ chấp nhận signed/trusted jobs; không gọi arbitrary script/Redis host.
- Separate environment accounts/credentials.
- Per-worker resource limits, API quotas và network egress allowlist.
- Audit worker identity cùng original human actor.

**Không cho operator trực tiếp lấy Redis admin credential** chỉ vì họ có quyền yêu cầu xóa một cache key. Thao tác qua scoped control plane giúp kiểm toán và giảm rủi ro lạm quyền.


## 30. Nhật ký ứng dụng, access log và audit trail không giống nhau

| Loại | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| HTTP access log | Quan sát request, mã trạng thái, latency | `POST /internal/cache-invalidation/requests → 202` |
| Application diagnostic log | Tìm lỗi kỹ thuật/stack trace | Redis timeout khi batch 3/20 |
| Metrics | Theo dõi xu hướng/tỷ lệ, alert | `cache_invalidation_failed_total` |
| **Security audit trail** | Quy trách nhiệm và tái dựng chuỗi quyết định/thực thi | Ai được phép xóa tenant t42, ai duyệt, phạm vi, kết quả |
| Change/incident ticket | Ngữ cảnh nghiệp vụ, approval | INC-2026-0107 với thay đổi được phê duyệt |
| Provider audit log | Hoạt động tại Redis/cloud/CDN | Job purge với service identity |

Một log line:

```text
INFO cache cleared successfully
```

không đủ để chứng minh ai yêu cầu, xóa gì, có được duyệt hay không và đã hoàn tất ở các tầng nào.

**Audit trail phải thể hiện chuỗi sự kiện có thứ tự, actor, đối tượng, lý do, policy decision và outcome**, được lưu độc lập với hệ thống cache sắp bị thao tác.

## 31. Schema tối thiểu của một audit event

Ví dụ logical event:

```json
{
  "eventVersion": 2,
  "eventId": "evt-7132",
  "operationId": "op-20261205-001",
  "attemptId": "attempt-03",
  "occurredAt": "2026-12-05T03:10:18.235Z",
  "recordedAt": "2026-12-05T03:10:18.260Z",
  "eventType": "CACHE_INVALIDATION_BATCH_COMPLETED",
  "actor": {
    "type": "HUMAN",
    "principalRef": "operator-pseudonym-24",
    "authMethod": "SSO_MFA"
  },
  "executor": {
    "workloadId": "cache-invalidation-worker-prod"
  },
  "decision": {
    "policyVersion": "2026-12-policy-4",
    "authorizationOutcome": "ALLOW",
    "approvalRef": "approval-108"
  },
  "scope": {
    "environment": "production",
    "service": "catalog-service",
    "region": "productSummary",
    "tenantRef": "tenant-ref-42",
    "mode": "EXACT_ENTITY",
    "planDigest": "sha256:illustrative-digest"
  },
  "reason": {
    "reasonCode": "STALE_RESPONSE",
    "ticketRef": "INC-2026-0107"
  },
  "result": {
    "status": "APPLIED",
    "attemptedKeys": 1,
    "acknowledgedDeletedKeys": 1,
    "sourceRevisionFloor": 218
  },
  "traceId": "trace-781",
  "correlationId": "request-201"
}
```

**Đây là schema gợi ý**, không phải chuẩn bắt buộc hay log thực của một môi trường. Giá trị principal/tenant trong ví dụ là pseudonymous references; hệ thống audit được quyền truy cập riêng mới có thể đối chiếu về danh tính.

### Trường nào không nên thiếu?

- `eventId` cho dedupe và immutable record identity.
- `operationId` nối tất cả events thuộc một yêu cầu.
- `attemptId` phân biệt retries.
- `occurredAt` và `recordedAt` để nhận diện delay.
- `actor` cùng `executor` để giải thích ai yêu cầu, ai thực thi.
- Authorization outcome/policy version.
- Exact normalized action/scope/plan digest.
- Reason code và ticket.
- Acknowledged result và ý nghĩa của result status.
- Tracing correlation hoặc request ID.
- Version schema để log có thể được đọc qua các deployments.

**Không tự ghi “COMPLETED” từ HTTP 202 của queue/CDN.** Kết quả phải phản ánh đúng trạng thái có thể chứng minh.

## 32. Sự kiện nào phải có trong audit trail?

Một operation có thể phát chuỗi:

```text
CACHE_INVALIDATION_REQUESTED
CACHE_INVALIDATION_AUTHORIZED | CACHE_INVALIDATION_DENIED
CACHE_INVALIDATION_PREVIEWED
CACHE_INVALIDATION_APPROVAL_REQUESTED
CACHE_INVALIDATION_APPROVED | APPROVAL_REJECTED
CACHE_INVALIDATION_EXECUTION_STARTED
CACHE_INVALIDATION_BATCH_STARTED
CACHE_INVALIDATION_BATCH_APPLIED | BATCH_FAILED | BATCH_UNKNOWN
CACHE_INVALIDATION_EXECUTION_PAUSED
CACHE_INVALIDATION_VERIFICATION_STARTED
CACHE_INVALIDATION_VERIFIED | PARTIAL | FAILED
CACHE_INVALIDATION_COMPLETED
CACHE_INVALIDATION_CANCELLED | EXPIRED
```

Không nhất thiết một operation phát tất cả events; state machine phải hợp lệ. Nhưng **denied attempts và break-glass activations cũng cần audit**, không chỉ successful purges.

### Vì sao phải ghi denial?

Một operator liên tục thử `purge-all` hoặc đổi tenant scope dù bị từ chối có thể là dấu hiệu:

- Tài khoản bị lạm dụng.
- UI gửi nhầm target.
- Role assignment stale.
- Một script thử nhiều key patterns.
- Người dùng không hiểu ranh giới quyền.

Audit những lần bị từ chối giúp phát hiện hành vi trái phép và lỗi cấu hình policy.

## 33. Event ordering và đồng hồ: không dựa chỉ vào timestamp

Trong distributed systems:

- Worker pod A và API pod B có clock skew.
- Queue làm event đến trễ.
- Một batch retry có `recordedAt` muộn hơn outcome thực.
- Cùng một event bị delivered hai lần.
- Partial failure có thể làm audit event arrive out-of-order.

Dùng:

1. Operation sequence hoặc state version monotonic trong durable job store.
2. Stable operationId/attemptId/batchId.
3. UTC timestamps với độ chính xác được công bố.
4. Source clock synchronization và cảnh báo drift.
5. Timestamp nhận vào audit sink để tính ingestion lag.
6. Trace/span IDs để liên kết các bước.
7. Deterministic state transition validation; không chấp nhận `COMPLETED → RUNNING` do event cũ.

**Timestamp không phải distributed lock** và không tự cho thứ tự chính xác của mọi event trên các nodes. Với tính đúng đắn quan trọng, cần version/sequence/fencing.

## 34. Audit chống sửa đổi: append-only, WORM và chữ ký

Audit store nên được vận hành với quyền tách biệt:

- Application worker có thể **append**, không được update/delete event cũ.
- Operator xóa cache không có quyền xóa audit records.
- Audit readers có read-only access theo role và purpose.
- Retention policy ngăn xóa trước hạn nếu quy định yêu cầu.
- Hạ tầng có hỗ trợ object lock/WORM hoặc immutable storage có thể được cân nhắc.
- Backups và replication của audit độc lập cache Redis.
- Export và sự kiện truy cập audit cũng có log.

### Hash chain: một kỹ thuật tăng khả năng phát hiện sửa log

Ví dụ:

\[
h_i = H(h_{i-1} \parallel \operatorname{canonical}(event_i))
\]

Nếu log record bị sửa/xóa giữa chuỗi, xác minh hash có thể phát hiện một số kiểu thay đổi. Tuy nhiên:

- Nếu attacker có quyền đổi cả chuỗi, họ có thể tính lại hashes.
- Cần neo/đóng dấu hash hoặc ký bằng key được giữ độc lập theo kỳ.
- Canonical serialization và key rotation phải được thiết kế.
- Chain không chống mất toàn bộ log nếu cả store/anchor đều bị xóa.
- Không hứa "tamper-proof" chỉ vì có SHA-256.

**Tamper-evident** nghĩa là có khả năng phát hiện sửa đổi trong mô hình threat cụ thể, không phải không thể bị sửa trong mọi tình huống. Access controls, immutable backups, key separation và monitoring vẫn là các lớp quan trọng hơn.

## 35. Secrets, PII và audit data minimization

Audit event có thể chính nó trở thành một kho nhạy cảm nếu ghi quá nhiều.

**Không ghi trực tiếp vào logs:**

- Redis/Cloud/CDN API credentials.
- Bearer access tokens, cookies, session IDs.
- Redis values chứa hồ sơ, đơn hàng hoặc thông tin riêng tư.
- Email, số điện thoại, raw profile data trừ khi policy/need-to-know yêu cầu rõ.
- Raw Redis key chứa user ID nhạy cảm hoặc token.
- Full request/response bodies của admin API khi có thể chứa secrets.
- Exception messages chứa connection strings có passwords.
- Arbitrary free-text reason có PII không được redact.

**Thay vào đó:**

- Pseudonymous principalRef/tenantRef với mapping riêng.
- Region identifier và normalized action, scope count.
- Hash/digest của plan đã canonicalized.
- Reason code có allowlist và ticket reference.
- Limited error code/category thay vì stack trace vào audit.
- Diagnostic logs riêng, truy cập hạn chế và redaction.
- Operation ID để tra cứu thông tin chi tiết qua authorization layer.

### Hash không luôn bảo vệ danh tính

Hash thẳng email/ID có miền giá trị nhỏ có thể dễ bị đoán qua dictionary. Nếu phải định danh để đối chiếu, cân nhắc keyed pseudonymization/HMAC với key được quản lý độc lập và policy truy cập mapping. Không nhầm pseudonymization với anonymization tuyệt đối.

## 36. Retention, quyền đọc audit và quyền xuất dữ liệu

Một audit trail tốt cần trả lời:

- Giữ records trong bao lâu theo policy tổ chức/nghĩa vụ áp dụng?
- Ai được đọc theo incident/tenant/environment?
- Ai được export và export đi đâu?
- Làm sao xử lý requests liên quan dữ liệu cá nhân trong audit theo quy trình pháp lý nội bộ?
- Khi log đạt retention limit, ai được phê duyệt cleanup?
- Khi compliance hold đang có hiệu lực, có được delete không?
- Có kiểm soát access logs cho chính audit reader không?
- Backups của audit có retention độc lập không?

**Không đưa ra một số ngày retention chung cho mọi công ty** nếu chưa có classification, quy định áp dụng và security/compliance approval. Chọn policy cụ thể theo data class và risk.

### Tách nhiệm vụ

CacheOperator có thể không có quyền đọc toàn bộ audit. AuditReviewer đọc log nhưng không được xóa cache. AuditStorageAdmin vận hành storage nhưng không được sửa events tùy ý; các quyền write/update/delete phải được giám sát tách biệt.

## 37. Đối soát ba lớp: intent, command outcome, user-visible correctness

Một lần xóa cache có thể:

1. Được user phê duyệt đúng.
2. Redis xác nhận xóa 18.000 keys.
3. Caffeine L1 trên vài pods còn bản cũ.
4. CDN vẫn trả response đã cache.
5. Origin cache miss lại đọc DB replica chậm và nạp revision cũ.

Vì vậy audit nên phân biệt:

| Lớp xác minh | Trường gợi ý | Điều chứng minh |
| --- | --- | --- |
| Intent | `authorizedPlanDigest` | Phạm vi được phép |
| Execution | `redisDeletedCount`, `l1AckCount`, `cdnJobId` | Hạ tầng đã chấp nhận/áp lệnh nào |
| Correctness | `minimumSourceRevisionObserved`, `staleRejectedCount` | Đường đọc đáp ứng freshness contract |
| Operational impact | `dbQpsDelta`, `apiP99Delta` | Tác động hệ thống |
| Security | `policyVersion`, `deniedCount`, `tenantScopeMatched` | Không vượt quyền |

**Cần xác định tiêu chí COMPLETED theo loại operation.** Với “xóa một Redis key”, Redis ack có thể đủ ở tầng lệnh; với “người dùng phải thấy profile mới”, phải kiểm nhiều tầng và source revision.

## 38. Metrics và cảnh báo quản trị cache

| Metric | Cách dùng |
| --- | --- |
| `cache_invalidation_requests_total{action,decision}` | Tần suất đề xuất và bị từ chối |
| `cache_invalidation_approval_latency_seconds` | Kiểm SLA phê duyệt |
| `cache_invalidation_jobs_inflight` | Worker capacity |
| `cache_invalidation_batch_failures_total` | Partial failures |
| `cache_invalidation_affected_keys_total` | Blast radius thực |
| `cache_invalidation_duration_seconds` | Thời gian xử lý |
| `cache_invalidation_unknown_outcomes_total` | Cần reconcile |
| `cache_invalidation_retries_total` | Tác động API/Redis |
| `cache_invalidation_audit_write_failures_total` | Kiểm soát audit |
| `cache_invalidation_breakglass_total` | Cảnh báo sử dụng quyền khẩn cấp |
| `cache_invalidation_cross_scope_denied_total` | Dò quyền/cấu hình sai |
| `cache_l1_l2_hit_ratio` | Mất hit rate sau purge |
| `source_db_qps / pool_wait / p99` | Nguồn có overload không |
| `cache_stale_revision_rejected_total` | Version guards còn hoạt động |
| `cdn_purge_propagation_lag_seconds` | Độ trễ edge |
| `audit_ingestion_lag_seconds` | Bằng chứng audit đến trễ |

Tên metrics là gợi ý; không phải tất cả được tự động cung cấp bởi Spring, Redis hay CDN.

Alert nên ưu tiên: purge-all attempted, break-glass activated, mass invalidate, cross-tenant denies, audit sink unavailable, unknown outcomes tăng, Redis/DB saturation sau purge, policy/approval mismatch.

**Không label metrics bằng raw key, email, user ID hoặc operation ID có cardinality vô hạn.** Đưa operation ID vào structured logs/tracing có access control thay vì high-cardinality metrics.

## 39. Phân biệt “không có gì để xóa” và “không được phép”

Một thao tác exact-key có thể trả:

```text
requestedKeyCount = 1
redisDeletedCount = 0
status = APPLIED_NO_MATCH
```

Điều này có thể hợp lệ nếu key đã hết TTL hoặc một worker khác đã xóa trước. **Không tự suy rằng authorization sai** từ `DEL` trả 0.

Ngược lại:

```text
decision = DENY
reason = TENANT_OUT_OF_SCOPE
redisCommandAttempted = false
```

phải được ghi rõ và worker không được gọi Redis.

Trạng thái còn có:

- KEY_NOT_FOUND (scope hợp lệ nhưng key absent).
- EXECUTION_FAILED (Redis error).
- UNKNOWN_OUTCOME (timeout sau command).
- PARTIAL_APPLIED.
- VERIFIED.
- CANCELLED_AFTER_PARTIAL.
- POLICY_REVOKED_DURING_EXECUTION.

**Không dùng cùng HTTP 200 + `success=false` cho mọi trường hợp** nếu client cần retry hoặc security control cần phân biệt. Public admin API có thể dùng HTTP 403/409/422/202/503 theo semantic phù hợp, đồng thời trả state machine riêng trong response.

## 40. Truy vết và incident correlation giữa Redis, Spring và CDN

Một thao tác có thể được nối bằng:

```text
requestId -> operationId -> approvalId
          -> planDigest -> jobId
          -> attemptId -> batchId
          -> redisCommandTrace -> cdnJobId
          -> verificationProbeId -> finalAuditEventId
```

Chỉ nên expose IDs đã được tạo an toàn, không có PII. Với distributed tracing:

- Admin API span ghi policy evaluation và normalized region scope.
- Worker span ghi batch/chunk count và Redis latency/error category.
- CDN adapter ghi provider request/job outcome.
- L1 invalidation consumer ghi ack và generation được áp dụng.
- Verification span ghi response revision/scope guard outcome.
- Audit sink ingestion span giúp phát hiện log bị trễ.

Không đưa raw Redis credentials, cached profile payload hoặc arbitrary user-defined reason trực tiếp vào span attributes. **Trace IDs giúp nối diễn biến; chúng không thay audit authorization và immutable retention.**


## 41. Spring Boot: tách controller, policy, planner và executor

Một kiến trúc dễ kiểm thử:

```mermaid
flowchart LR
    U["Admin UI / authorized client"] --> C["Spring MVC Controller"]
    C --> P["Authorization policy"]
    P --> N["Normalized plan builder"]
    N --> J["Durable job + audit intent"]
    J --> W["Scoped executor"]
    W --> R["Redis / Caffeine / CDN adapters"]
    W --> A["Immutable audit sink"]
    W --> V["Verification + reconciliation"]
```

Controller không được gọi Redis `FLUSHDB` trực tiếp. Nó nhận request, dùng identity đã được Spring Security xác thực, xây plan và ghi intent.

### Pseudocode controller có ranh giới rõ

```java
@RestController
@RequestMapping("/internal/cache-invalidations")
public class CacheInvalidationController {
    private final InvalidationRequestService requests;

    @PostMapping
    public ResponseEntity<OperationReceipt> submit(
            @AuthenticationPrincipal AuthenticatedOperator actor,
            @RequestBody InvalidationCommand input,
            @RequestHeader("Idempotency-Key") String requestId) {

        OperationReceipt receipt =
            requests.planAndSubmit(actor, input, requestId);

        return ResponseEntity.accepted().body(receipt);
    }
}
```

**Đây là khung code**, không phải lớp có thể biên dịch độc lập: `AuthenticatedOperator`, `InvalidationCommand`, `OperationReceipt` và service do ứng dụng định nghĩa; cần validation, authn config và error mapping phù hợp.

### Những kiểm tra nằm trong service, không chỉ annotation

- Current entitlements theo action/environment/tenant.
- Region registry ownership.
- Plan canonicalization/digest.
- Approval thresholds.
- Idempotency ownership.
- Audit intent durable.
- Rate limits và size cap.
- Request body không được chứa raw credentials/Redis script.

Một method-security annotation như `@PreAuthorize("hasAuthority('CACHE_INVALIDATE')")` có thể là một lớp kiểm soát, nhưng **không đủ** để xác thực mọi tenant, region, source revision và approval.

## 42. Policy-as-code: kiểm quyền theo target đã normalize

Một interface minh họa:

```java
public record NormalizedScope(
    String environment,
    String service,
    String region,
    String tenantRef,
    InvalidationMode mode,
    String planDigest
) {}

public record PolicyDecision(
    boolean allowed,
    String reasonCode,
    String policyVersion,
    boolean approvalRequired
) {}

public interface CacheOperationPolicy {
    PolicyDecision evaluate(
        AuthenticatedOperator actor,
        NormalizedScope scope,
        String ticketRef
    );
}
```

Sau khi tính policy:

1. Denied → audit `AUTHORIZATION_DENIED` và không tạo job thực thi.
2. Allowed low risk → có thể tạo job approved theo cấu hình.
3. Allowed high risk → cần người duyệt độc lập.
4. Khi execution bắt đầu, **re-evaluate** actor/plan validity theo execution-time policy.
5. Khi có revoke quyền trong lúc job đang RUNNING, chọn pause/stop semantics và audit event.
6. Nếu policy service down hoặc ticket/approval source không xác minh được, fail closed, không tự coi ALLOW.

### Vì sao phải recheck lúc execute?

Một kế hoạch được duyệt hôm qua không nhất thiết còn hợp lệ hôm nay:

- Operator đã đổi nhóm.
- Tenant bị chuyển chủ sở hữu.
- Phạm vi region đã đổi schema.
- Redis endpoint/zone mapping thay đổi.
- Approval hết hạn.
- Key count tăng từ 1.000 lên 50.000.
- Nguồn DB còn rất ít headroom.

**Approval là quyền có điều kiện trên một plan cụ thể**, không phải “vé vào Redis” vô hạn.

## 43. Worker Redis: pseudocode an toàn cho exact-key batch

Không để caller chỉ định một lệnh Redis tự do. Worker nhận targets đã được normalized và phải dùng key codec đáng tin.

```java
public final class ScopedInvalidationWorker {
    private final OperationPolicy policy;
    private final CacheKeyCodec keys;
    private final RedisInvalidationPort redis;
    private final OperationStore jobs;
    private final AuditAppender audit;
    private final SourceHealthGuard sourceGuard;

    public void execute(ApprovedOperation op) {
        policy.requireExecutableNow(op);
        jobs.markRunning(op.id());

        for (LogicalTarget target : op.targets()) {
            sourceGuard.requireWithinBudget(op);
            policy.requireTargetInScope(op, target);

            String redisKey = keys.encode(op.scope(), target);

            audit.appendAttemptStarted(
                op.id(), target.logicalReference());

            try {
                long deleted = redis.unlinkExactKey(redisKey);
                jobs.recordTargetOutcome(op.id(), target, deleted);
                audit.appendApplied(op.id(), target.logicalReference(),
                                    deleted);
            } catch (RedisTimeoutException timeout) {
                jobs.recordUnknownOutcome(op.id(), target);
                audit.appendUnknown(op.id(),
                    target.logicalReference(), "REDIS_TIMEOUT");
                // Retry/reconcile by operation ID and revision guards.
            }
        }
    }
}
```

Đây là **pseudocode ứng dụng**: interfaces và methods chưa được triển khai; production cần batching, lease, idempotency, partial failures, deadline, retries và durable logging.

### Những chỗ phải làm tốt hơn khi triển khai

- Không log raw `redisKey` nếu nó mang PII.
- `unlinkExactKey` chỉ nhận canonical exact key được tính trong worker.
- Redis ACL phải cấm `FLUSHDB`/`FLUSHALL` với worker này.
- Không assume Redis timeout đồng nghĩa command chưa xảy ra.
- Invalidation L1/CDN/permission revisions phải thuộc một plan khác hoặc một orchestration cùng operation ID.
- Audit append failure phải được xử lý theo policy fail-safe; không bỏ qua âm thầm.
- Khi key mới xuất hiện giữa plan và execution, cần revision/generation guards, không chỉ DEL key.
- Phải giới hạn concurrency và source QPS khi nhiều targets bị xóa.

## 44. Audit sink hỏng: không tự động bỏ qua rồi xóa

Giả sử Redis khỏe nhưng audit database hoặc audit event transport unavailable. Có hai chính sách có thể được tổ chức xem xét:

**Fail closed:** không thực hiện thao tác xóa mới khi không thể ghi audit intent durable. Thích hợp cho bulk/production/admin operations rủi ro cao.

**Durable local/independent spool:** khi audit service đứt kết nối, ghi intent/outcome vào một hàng đợi durable khác có authentication, integrity và retention, rồi replay sau. Chỉ hợp lý nếu spool thực sự độc lập, chống mất dữ liệu và được kiểm soát.

Không coi một log line trong stdout container là bảo đảm durable: pod restart, log agent outage hoặc retention ngắn có thể làm mất dấu vết.

### Hạn chế của chính sách fail closed

Nếu đang xử lý privacy incident khẩn cấp và audit storage bị lỗi, fail-closed có thể trì hoãn mitigation. Tổ chức cần định nghĩa **break-glass audited fallback** trước sự cố: ở đâu lưu evidence, ai phê duyệt, giới hạn phạm vi và cách phục hồi log. Không được tự suy “emergency” nghĩa bỏ hết audit.

**Audit dependency là một phần availability của control plane**, cần vận hành/multi-zone durability tương ứng với tầm quan trọng của chức năng xóa cache.

## 45. L1 Caffeine, L2 Redis và CDN: “xóa một key” cần nhiều xác nhận

Một product public có thể đang có:

```text
Pod A Caffeine L1: rev217
Pod B Caffeine L1: rev217
Redis L2: rev217
CDN: HTTP representation rev217
DB committed: rev218
```

Nếu worker xóa Redis rev217, Pod A/B vẫn có thể trả rev217 và thậm chí refill Redis khi value hết hạn/lần load tiếp theo. Nếu purge CDN trước khi origin có thể trả rev218, CDN có thể cache lại rev217.

### Một kế hoạch đúng hơn

1. DB commit rev218 và durable event.
2. Cập nhật revision floor/generation ở nguồn tin cậy cho read path.
3. Invalidate hoặc version-switch Caffeine L1 trên các pods.
4. Invalidate Redis L2 theo policy và version guard.
5. Kiểm origin read path đủ khả năng trả rev218.
6. Purge CDN affected URLs/tags nếu cần.
7. Probe response revision qua các POPs/route đại diện.
8. Ghi trạng thái từng tầng và kết luận completion theo SLO.

Đây là **trình tự logic**, không phải distributed transaction. Nếu cần strong guarantee, phải bổ sung giao thức barrier/source-authoritative reads; đồng thời có độ trễ giữa DB commit và mỗi bước.

**Một audit event “Redis DEL acknowledged” chỉ chứng minh cấp Redis**, không được gọi là toàn bộ multi-tier invalidation đã verified.

## 46. Lỗi loader hoàn tất sau DELETE: phải dùng revision fencing

Một race phổ biến:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as DB source
    participant W as Invalidation worker
    participant R as Redis L2
    A->>DB: Load product rev217
    Note over A: Loader chậm trước cache publish
    W->>R: DEL key product:p17
    R-->>W: Deleted
    A->>R: SET product:p17 rev217 (trễ)
    Note over R: Old value được nạp lại
```

Kể cả operator có quyền và Redis DEL thành công, cache vẫn có thể trả dữ liệu cũ.

### Cơ chế bảo vệ

- Source revision monotonic hoặc generation/epoch marker.
- Cache envelope có `sourceRevision`, `schemaVersion`, tenant và scope.
- Conditional publication không ghi đè bằng revision thấp hơn.
- Tombstone/revision floor độc lập nếu key đã bị xóa hoàn toàn.
- Read path reject cached value thấp hơn required revision.
- Invalidation event idempotent, xử lý out-of-order updates.
- Audit record ghi expectedRevision và observedRevision khi verification.

**Purge không tạo ra atomic fence.** Quy trình vận hành an toàn phải dựa vào correctness protocol của ứng dụng, không chỉ xóa bản cũ thật nhanh.

## 47. Một ví dụ tính blast radius và nguồn tải

Giả sử:

- Traffic đến CDN/HTTP origin tương đương 36.000 GET/s.
- Caffeine L1 + Redis L2 giúp backend có tổng hit rate hiệu dụng 96% đối với nguồn DB, ở điều kiện bình thường.
- Một lần invalidate diện rộng làm hiệu dụng hit rate giảm còn 45% trong 25 giây.
- Mỗi DB query trung bình tiêu tốn 3 ms CPU ở tầng DB theo mô hình đơn giản.
- DB chịu an toàn tối đa 2.500 reads/s cho luồng này.
- Có 12 Spring Boot pods xử lý fallback.

Tải nguồn bình thường:

\[
Q_{\mathrm{DB,normal}}=36.000(1-0{,}96)=1.440/s
\]

Sau purge:

\[
Q_{\mathrm{DB,postpurge}}=36.000(1-0{,}45)=19.800/s
\]

Hệ số tăng:

\[
\frac{19.800}{1.440}=13{,}75
\]

Nhu cầu DB tăng vượt 2.500/s gần 7,9 lần. Nếu không có source budget, cache invalidation có thể gây outage trong khi mục tiêu ban đầu chỉ sửa một stale item.

### Ngân sách an toàn

Theo giả định tổng capacity 2.500/s:

\[
Q_{\mathrm{fallback,additional}}
\le 2.500-1.440=1.060/s
\]

Đây là budget thêm trên baseline hiện tại. Nếu phân chia đều, 12 pods chỉ được khoảng 88 fallback reads/s/pod, nhưng phân bổ phải thích nghi khi số pods và workload thay đổi.

**Các con số hoàn toàn minh họa**, chưa tính read coalescing, source CPU cache, query variance, retries hay load từ các hệ thống khác. Approval cho purge-wide phải lấy số liệu thực và có overload stop conditions.

## 48. Quan sát hậu quả sau khi xóa, không chỉ command metrics

Với operation có risk cao, nên so:

- Cache hit ratio 5 phút trước/sau.
- Redis command count/latency, blocked clients, memory.
- Caffeine eviction/warmset và số pods áp invalidation.
- DB QPS, pool wait, slow query, CPU.
- HTTP p95/p99 và error rate.
- CDN HIT/MISS, Age/ETag/revalidation nếu có.
- Source revision mismatch/stale-served.
- Outbox backlog và retry count.
- Audit completeness và unknown outcomes.
- Tiến độ warm-up, keys/version generations cũ.

Một audit completion có thể lưu những aggregate measurements liên quan operation để hậu kiểm. Nhưng tránh làm audit record chứa raw user data hoặc số đo chưa được nguồn metrics xác nhận.

### Có nên đợi chỉ số ổn định mới gọi COMPLETED?

Tùy operation contract. Với exact Redis DEL, command-level completion có thể được ghi độc lập `VERIFICATION_PENDING`. Với target “freshness restored and no overload”, completion cần probe revision và capacity checks. **Không dùng một state chung để hứa nhiều tầng bảo đảm khác nhau.**

## 49. Quyền xóa và quyền thao tác sửa schema/TTL

Không phải chỉ DEL mới gây rủi ro:

- `EXPIRE key 1` biến cache long-lived thành gần như miss.
- `PERSIST key` có thể khiến PII hoặc stale data tồn tại lâu quá retention.
- `SET key value` có thể poisoning cached payload hoặc hạ source revision.
- Thay namespace/version pointer có thể làm hàng triệu keys không được lookup.
- Thay CDN TTL/edge rules có thể làm HTTP response private bị shared-cache.
- Thay Redis eviction policy/maxmemory gây nhiều misses ngoài ý muốn.
- Bật log Redis MONITOR trên production có thể gây performance/privacy concerns.

Do đó bảng entitlement cần tách **read, put, evict, namespace generation switch, TTL policy change, CDN rules change, Redis infrastructure admin**. Không gom tất cả vào quyền `CACHE_ADMIN` rồi coi log DELETE là đầy đủ.

**Audit scope phải bao phủ thao tác có tác động tương đương xóa cache**, kể cả cấu hình làm mọi cached entries bị expire hoặc không còn được sử dụng.


## 50. Ma trận kiểm thử quyền xóa cache

Một chức năng cache invalidation production cần **negative security tests** nhiều hơn chỉ test happy path.

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Operator đúng scope | Có quyền exact key t42 | Operation được phép trong cap |
| Operator tenant khác | Caller có quyền t42, request t77 | DENY; không có Redis command |
| Developer staging → prod | Token chỉ cho staging | DENY; không truy cập prod endpoint |
| Service read-only → delete | Redis credential `GET`-only | Redis ACL chặn, không fallback admin |
| Arbitrary pattern | Body chứa `*` hoặc `prod:*` | Validation DENY |
| Arbitrary Redis hostname | Request chọn host khác registry | Reject field / không kết nối |
| Unapproved region clear | Có quyền exact, không có quyền region | DENY hoặc approval required |
| Self-approval | Requester tự approve high risk | DENY |
| Expired approval | Execute sau TTL | DENY/EXPIRED |
| Plan digest mismatch | Approval target A, execute target B | DENY, cần reapproval |
| Revoked operator | Approved trước, role bị revoke | Recheck → DENY/PAUSE theo policy |
| Break-glass activation | Emergency identity + scoped reason | Alert + immutable audit |
| Break-glass expiry | Credential hết hạn | Không execute |
| Redis command timeout | Delete có thể đã chạy | UNKNOWN_OUTCOME, reconcile |
| Duplicate operation | Gửi cùng idempotency key | Không nhân jobs |
| Partial batch failure | Node 2/6 unavailable | PARTIAL với per-node detail |
| Redis Cluster reshard | Slot chuyển trong execute | Không báo verified khi thiếu shard |
| Audit sink unavailable | Trước execution | Fail-closed hoặc durable spool theo policy |
| CDN purge accepted | Provider trả 202 | Chưa tuyên bố global propagation |
| Caffeine pod offline | L1 consumer không nhận event | Catch-up/version guard |
| Loader race | DEL rồi old-loader PUT | Không serve revision cũ |
| Broad purge performance | 20k keys được invalidate | DB/source budgets hoạt động |
| Negative cache | 404 cached trước CREATE | CREATE invalidation đúng scope |
| Tenant ID spoof | Caller tự thay tenant trong header | Trusted context/policy từ chối |
| Raw sensitive key | Key chứa email/token | Log redaction/preview an toàn |

**Yêu cầu tối thiểu của mỗi test bị từ chối:** xác nhận không có side effect đến Redis/CDN và **có audit denial** phù hợp, không chỉ assert HTTP 403.

## 51. Test tính đầy đủ và không thể chối bỏ của audit

Các kịch bản test riêng cho nhật ký:

1. Request được chấp nhận và Redis xóa thành công: có đủ INTENT, AUTHORIZED, STARTED, APPLIED, VERIFIED.
2. Caller bị từ chối: có DENIED với decision reason, **không** có EXECUTION_STARTED.
3. Worker crash sau external command: record còn STARTED/UNKNOWN, không tự chuyển COMPLETED.
4. Job được deliver hai lần: giữ operationId, attempt IDs khác và state transitions hợp lệ.
5. Một Redis node trả timeout: state PARTIAL/UNKNOWN, không hứa affected count bằng 100%.
6. Actor role bị thu hồi: execution-time policy recheck được log.
7. Approval hết hạn: không execute và có EXPIRED event.
8. Audit append thất bại: worker không âm thầm xóa (trừ durable fallback đã định nghĩa).
9. Audit reader không có quyền: truy cập bị chặn và audit access attempt được ghi.
10. Operator có quyền xóa cache nhưng không có quyền sửa audit: thử edit/delete record thất bại.
11. Logs/metrics không chứa raw Redis credentials, bearer token, email/phone.
12. Timestamp lệch: state version/sequence vẫn giúp tái dựng chuỗi.
13. Retention/backup restore: xác nhận audit records không bị mất sớm và có controls.
14. Hash chain/signature nếu có: thay đổi một record bị verification phát hiện theo threat model.
15. Ticket/change record bị xóa/đổi: audit vẫn giữ reference và plan digest gốc.

### Test không chỉ đọc log console

Một test nên truy vấn **audit sink thực** hoặc test double có contract phù hợp, rồi assert chuỗi structured records. Console logs là một nguồn quan sát, không thay thế bằng chứng durable trong database/object store có bảo vệ.

## 52. Case study: support xóa nhầm phạm vi tenant

Bối cảnh giả định:

- SaaS có 300 tenants.
- Mỗi tenant có khoảng 40.000 cached product summaries.
- Support agent t42 thấy product p17 stale.
- Redis shared namespace chứa nhiều tenants.
- Support được phép “refresh product in own tenant” qua admin UI.
- Admin API ban đầu nhận `pattern="product:*"` trực tiếp.

### Thiết kế sai

```text
Agent nhập p17
UI chuyển thành pattern product:*
Worker SCAN pattern trên Redis prod
Worker UNLINK 12.000.000 keys
Cache hit rate toàn SaaS sụt
DB overload
Audit chỉ ghi "purge succeeded"
```

### Thiết kế an toàn hơn

1. Admin API nhận `tenant=t42`, `entity=p17`, `region=productSummary`.
2. Tenant t42 được xác thực từ entitlement, không chỉ user input.
3. Server build exact key(s) và dependent projections từ registry.
4. Preview cho biết sẽ ảnh hưởng detail và những category tags cụ thể.
5. Quyền exact entity cho support đủ, không cần quyền toàn region.
6. Worker dùng credential hạn chế namespace, giới hạn per-job count.
7. Audit ghi actor, ticket, plan digest, Redis affected count, CDN job ID khi có.
8. Verify source revision và current read path; không chỉ Redis ack.
9. Nếu support muốn region-wide clear, tạo **plan mới và approval**.

**Kết luận case:** sửa API shape và credentials là kiểm soát quan trọng hơn việc cảnh báo “hãy cẩn thận khi nhập dấu *”.

## 53. Case study: privacy incident cần xóa nhiều tầng

Một endpoint profile public được cấu hình sai làm CDN cache một representation chứa private fields của user.

### Các hành động cần tách

**Containment:**

- Tạm bypass shared caching của route bị ảnh hưởng.
- Chặn việc trả private fields cho viewer không có quyền.
- Sửa authorization/projection và cache key logic trước khi refill.
- Invalidate Redis/Caffeine projections có dữ liệu sai.
- Purge CDN affected URLs/tags/variants theo provider API.
- Xác định browser/client copies đã phát ra không thể tự thu hồi bằng Redis DEL.

**Audit và điều tra:**

- Ai phát hiện sự cố, lúc nào.
- Các thay đổi config/policy nào dẫn tới leak.
- Incident responder nào ra quyết định, approvals/break-glass nào được dùng.
- Các CDN zones, Redis regions, tenant scopes nào đã purge.
- Provider jobs có applied/completed hay còn partial.
- Các request probes xác nhận user B không còn nhận private data.
- Các bản audit chứa references, không sao chép private payload.
- Quy trình xử lý privacy/security incident theo chính sách của tổ chức.

### Không gọi “purge all” tự động

Nếu chỉ một route bị cache sai, xóa toàn Redis của các nghiệp vụ khác có thể gây availability incident thứ hai. Tuy nhiên trong sự cố thực sự rộng, đội xử lý có thể phê duyệt purge diện rộng sau khi định lượng blast radius và bảo vệ source.

**Purge là biện pháp containment**, không phải một chứng nhận rằng mọi bản sao private data đã biến mất khỏi thiết bị người dùng hay logs/backups.

## 54. Case study: audit ghi COMPLETED dù chỉ xóa được một shard

Bối cảnh:

- Redis Cluster có 6 primaries.
- Một yêu cầu invalidate region chạy bằng worker kết nối tới 1 node.
- Worker hoàn tất SCAN/UNLINK trên node đó.
- API trả `COMPLETED` và operator đóng incident.
- Các primaries khác vẫn giữ 5/6 keys.
- Một số requests tiếp tục hit stale entries.

### Nguyên nhân

- Plan scope là logical region toàn cluster, nhưng executor scope là một node.
- Audit model chỉ có `success=true`.
- Không ghi per-node progress/verification.
- Không có cluster-aware key iteration hoặc generation-switch.

### Khắc phục

1. Define executor theo actual Cluster topology và key distribution.
2. Cấp permissions/budgets cụ thể cho các shards cần xử lý.
3. Lưu per-node target/attempt outcomes.
4. Nếu một shard lỗi: PARTIAL + reason, retry/resume.
5. Không gọi verified cho tới khi điều kiện plan đạt.
6. Với region cực lớn, cân nhắc generation switch thay scan.
7. Test failover/reshard trong lúc execute.
8. Audit provider topology snapshot và final verification criteria.

**Đánh giá thành công theo logical scope mà operator đã được phê duyệt**, không theo số commands worker đã gửi.

## 55. Runbook: xử lý khi cache cần xóa khẩn cấp

### A. Định danh và giới hạn phạm vi

1. Xác minh source DB đã commit revision đúng.
2. Xác định sự cố là stale data, privacy/permission, serializer schema hay infrastructure issue.
3. Liệt kê tiers: Caffeine, Redis, CDN, browser.
4. Xác minh region/tenant/entity dependencies.
5. Chọn exact key/tag/generation trước khi nghĩ tới region/global flush.
6. Gắn ticket/incident và người chịu trách nhiệm.
7. Ước lượng workload/cache hit/source QPS nếu xóa.

### B. Quyền và approval

1. Authenticate operator, recheck current entitlements.
2. Chạy dry-run/impact preview.
3. Xem warnings về wildcard, tenant overlap và source overload.
4. Yêu cầu second approval nếu đúng risk class.
5. Với break-glass, ghi activation/scope/expiry và notify security.
6. Xác nhận plan digest không bị đổi sau approval.

### C. Thực thi

1. Bảo đảm audit intent durable trước khi có side effect.
2. Worker lấy job với lease/idempotency.
3. Recheck execution policy và source health.
4. Apply batches với hard count/rate/timeout limits.
5. Ghi per-batch start/outcome/unknown states.
6. Dừng khi vượt cap hoặc source overload.
7. Invalidate các tiers liên quan theo correctness protocol.
8. Không retry vô hạn, không tự nâng lên purge-all.

### D. Kiểm chứng

1. Redis/Caffeine/CDN acknowledgments theo từng scope.
2. Source revision/permission guard đảm bảo dữ liệu đúng sau refill.
3. Probes ở các routes/tenants/POPs liên quan.
4. DB QPS, latency và API error rate nằm trong ngân sách.
5. Audit records và ticket trạng thái đã được đối soát.
6. PARTIAL/UNKNOWN được giữ để follow-up, không đóng COMPLETED giả.
7. Hậu kiểm root cause và cập nhật tests/controls.

**Một runbook đáng tin giải quyết cả vì sao cache stale và ai có quyền sửa**, chứ không chỉ dạy lệnh xóa.

## 56. Bài tập thiết kế quyền và audit

Một nền tảng SaaS có:

- 20 Spring Boot pods với Caffeine L1.
- Redis Cluster shared giữa 10 tenant partitions.
- CDN phía trước catalog public.
- 40.000 GET/s.
- Effective cache hit rate 95% đối với DB khi khỏe.
- Khi purge diện rộng, effective hit rate giảm 50%.
- DB có năng lực an toàn 3.000 reads/s cho luồng này.
- Support agent chỉ phục vụ tenant t42.
- On-call engineer có thể đề xuất region-wide purge trên production.
- Security responder có quyền break-glass với audit.
- Một product p17 vừa cập nhật revision 218, nhưng một pod L1 giữ 217.
- Audit sink có một đợt outage 30 giây.
- Redis Worker đã gửi UNLINK batch và client timeout, không biết lệnh đã xóa hay chưa.

### Câu hỏi

1. Support có được dùng `FLUSHDB` để sửa p17 không?
2. Admin API nên nhận raw Redis key/pattern hay structured entity scope?
3. Vì sao quyền role CacheOperator chung không đủ?
4. Khi nào cần two-person approval?
5. Dry-run ước lượng 10.000 keys; execution thấy 50.000 keys. Phải làm gì?
6. Tính DB QPS bình thường theo mô hình.
7. Tính DB QPS mong muốn sau purge diện rộng nếu effective hit giảm còn 50%.
8. Với DB capacity 3.000/s, có đủ headroom cho thao tác không?
9. Khi Redis UNLINK client timeout, audit nên ghi trạng thái nào?
10. Vì sao Retry cùng operation ID không nhất thiết tạo “exactly-once”?
11. Purge Redis key rev217 có đủ để origin trả rev218 không?
12. CDN trả HTTP 202 Accepted cho purge job: có thể gọi operation verified toàn cầu không?
13. Audit store outage xảy ra **trước khi ghi intent**: hành vi mặc định nào an toàn?
14. Operator có thể đọc/xóa chính audit log của mình không?
15. Những trường audit nào cần có để điều tra một xóa nhầm tenant?
16. Nếu operator đổi `tenant=t42` thành `tenant=t77` sau approval, có thể reuse approval không?
17. Nếu xóa Caffeine ở một pod, 19 pods còn lại có tự invalidate không?
18. Cần những test nào trước khi bật self-service invalidate ở production?

## 57. Đáp án bài tập và luận giải

**1. Không.** Support chỉ có quyền exact entity trong tenant, không có quyền flush cả Redis database. Thao tác quá rộng so với mục tiêu.

**2. Structured scope.** Server quyết định key codec, endpoint, region, tenant và invalidation plan từ metadata tin cậy.

**3. Role chung thiếu ngữ cảnh.** Cần ABAC theo environment, action, tenant, region, data class, risk và approval.

**4. Với thao tác có risk cao**, như production region/tenant-wide purge, tùy risk matrix tổ chức. Requester khác approver; approval gắn plan digest và expiry.

**5. Dừng/re-plan/reapproval.** Không tự mở rộng cap; ghi state PAUSED/PARTIAL và số keys đã thực thi.

**6. DB QPS bình thường:**

\[
Q_{\mathrm{DB,normal}}=40.000(1-0{,}95)=2.000/s
\]

**7. DB QPS sau purge:**

\[
Q_{\mathrm{DB,purge}}=40.000(1-0{,}50)=20.000/s
\]

**8. Không.** DB safety capacity chỉ 3.000/s; nhu cầu sau purge 20.000/s, vượt gần 6,7 lần. Cần targeted purge, batching, source budget, load shedding và controlled warm-up.

**9. UNKNOWN_OUTCOME.** Redis có thể đã áp dụng UNLINK trước khi client timeout. Cần reconcile và retry idempotent theo plan/quota.

**10. Idempotency không đảm bảo exactly-once xuyên Redis–DB–CDN.** Nó giảm duplicate effects, nhưng network timeout và trạng thái trung gian vẫn có thể không xác định.

**11. Không đủ.** L1 pod khác giữ rev217, loader cũ có thể put lại; phải dùng source revision floor/version guard, multi-tier invalidation và kiểm read path.

**12. Chưa.** CDN accepted không bằng propagation completed hay user-visible source revision.

**13. Fail closed** cho thao tác mới hoặc dùng một durable audited fallback đã được phê duyệt từ trước; không âm thầm xóa.

**14. Không theo least privilege.** Operator quản trị cache không có quyền sửa/xóa audit. Quyền đọc log có scope theo role và phải được giám sát.

**15.** Human actor và worker identity, normalized target/environment/tenant, decision/policy version, approver, plan digest, reason/ticket, timestamps, operation/attempt/batch IDs, per-target outcomes, verification evidence.

**16. Không.** Plan digest thay đổi, approval cũ không còn đúng phạm vi; cần authorize và approve plan mới.

**17. Không tự động.** Caffeine là local cache trong mỗi process; cần propagation/catch-up/generation/version guard.

**18.** Cross-tenant denied, wildcard rejected, self-approval denied, expired approval, digest mismatch, audit sink down, Redis timeout unknown, partial Cluster, loader race, CDN accepted-not-complete, source QPS cap và log PII redaction.


## 58. Những anti-pattern thường gặp

| Anti-pattern | Rủi ro | Thay thế |
| --- | --- | --- |
| Cấp Redis `+@all` cho cache worker | Có thể FLUSH, CONFIG, ACL và nhiều thao tác ngoài mục đích | ACL commands/key patterns tối thiểu |
| Người vận hành nhận trực tiếp Redis admin password | Bỏ qua business permissions và audit | Scoped admin API + worker identity |
| UI ẩn nút Purge All, API vẫn nhận yêu cầu | Caller tự gọi API | Enforce policy server-side |
| CacheAdmin được xóa mọi tenant | Cross-tenant blast radius | ABAC tenant/environment/region |
| Caller nhập raw wildcard key | Xóa quá scope | Server-side key codec và exact targets |
| Dùng `KEYS *` trong production | Redis blocking/load spike | Targeted invalidation hoặc bounded SCAN |
| Coi `SCAN` là snapshot atomic | Preview không khớp execution | Hard cap, revalidation, generation |
| Suy `UNLINK` không gây cache avalanche | Miss storm vẫn xảy ra | Source budget và targeted plan |
| Flush toàn Redis để xóa một region | Xóa các service không liên quan | Region/generation-based invalidation |
| Dry-run 10k keys rồi chạy 50k keys | Vượt approval scope | Stop/reapproval |
| Requester tự approve production purge-all | Thiếu separation of duties | Two-person rule |
| Approval không gắn plan digest | Approval bị dùng cho scope khác | Immutable plan + expiry |
| Role revoke nhưng job cũ vẫn chạy | Quyền đã hết vẫn thực thi | Execution-time recheck |
| Break-glass vĩnh viễn không alert | Quyền đặc biệt bị lạm dụng | Temporary scope + audit + review |
| Audit được lưu cùng Redis cache sẽ flush | Mất bằng chứng | Audit storage độc lập |
| Chỉ log thao tác thành công | Không thấy denial/abuse | Audit attempts + decisions |
| Chỉ ghi worker service account | Không biết ai yêu cầu | Human actor + workload identity |
| Chỉ log “cache cleared” | Không truy vết scope/outcome | Structured events với operationId |
| Redis timeout được ghi APPLIED | Không biết command có thực hiện không | UNKNOWN_OUTCOME và reconcile |
| CDN trả 202 được ghi VERIFIED | Edge có thể chưa propagate | Provider job/probes |
| Log raw Redis values/keys/token | Rò PII/secrets | Data minimization/redaction |
| Operator được xóa audit của chính mình | Che giấu thao tác | Tách quyền append/read/admin |
| Hash chain là “không thể bị sửa” | Quên key separation/anchors | Tamper-evident + immutable controls |
| Cancel job nghĩa mọi keys phục hồi | Không có transaction undo | Audit partial + controlled refill |
| Chỉ invalidate Redis, bỏ Caffeine | L1 stale hoặc repopulation cũ | Multi-tier revision guard |
| Purge CDN trước khi origin fresh | CDN cache lại revision cũ | Source readiness |
| DEL xong old-loader SET lại | Dữ liệu stale hồi sinh | Fencing/generation |
| Cache outage thì restart mọi pods | L1 mất warmset, DB tăng tải | Controlled degradation |
| Không kiểm DB QPS sau purge | Cache invalidation gây outage | Source budget/alert |
| Retry bulk purge không quota | Purge storm | Idempotent job + bounded retries |
| Trộn audit với debug logs không retention | Mất khả năng điều tra | Dedicated audit pipeline |
| Mọi scope được coi như business cache optional | Có thể xóa security marker | Classification theo region và impact |

## 59. Checklist nghiệm thu quyền xóa cache và nhật ký vận hành

### Danh tính và quyền

- [ ] Human actor và workload executor đều có identities được xác thực.
- [ ] API không tin client tự khai `role`, `tenant` hoặc `actorId`.
- [ ] Quyền phân theo environment, service, region, action, tenant và risk.
- [ ] Mặc định DENY; không cho thao tác ngoài allowlist.
- [ ] Operator có quyền xóa không mặc nhiên có quyền đọc cached payload.
- [ ] Cache worker không có Redis `FLUSHALL`/`FLUSHDB` trừ ngoại lệ được quản trị.
- [ ] Redis ACL/key patterns và CDN zone token giới hạn theo service.
- [ ] Production tách credentials/endpoints khỏi staging/dev.
- [ ] Role revoke/approval expiry có tác động lên job chưa chạy.
- [ ] Người yêu cầu không tự approve các thay đổi bắt buộc two-person rule.
- [ ] Break-glass có MFA/step-up nếu cần, expiry, alert và review.

### Kế hoạch và thực thi

- [ ] Caller không nhập raw Redis commands, arbitrary host hoặc unrestricted wildcard.
- [ ] Key codec, tenant/region lookup và CDN zone mapping dùng registry tin cậy.
- [ ] Có normalized plan digest, version và expiry.
- [ ] Preview thể hiện size/regions/source impact và độ bất định.
- [ ] Preview không trả cached payload/PII.
- [ ] Có max keys/batches/rate/deadline và stop conditions.
- [ ] Thực thi kiểm lại quyền/plan/approval trước side effects.
- [ ] SCAN và Redis Cluster xử lý partial/duplicates/topology changes.
- [ ] Không dùng `KEYS *`/purge-all như thao tác thông thường.
- [ ] Job idempotent, có lease/fencing và per-batch checkpoint.
- [ ] Redis timeout không bị ghi chắc chắn failed/success khi outcome chưa rõ.
- [ ] Cancel không bị hiểu là rollback transactional.
- [ ] Source DB có budget/bulkhead khi cache bị cold.
- [ ] Redis read/write/invalidation semantics được phân biệt.

### Correctness xuyên tầng

- [ ] Update DB và invalidation/outbox ordering đã được thiết kế.
- [ ] Caffeine nhiều pods được invalidate/catch-up hoặc có revision guard.
- [ ] Redis old-loader race bị chặn bởi version floor/generation.
- [ ] CDN purge không xảy ra trước khi origin sẵn sàng trả revision mới.
- [ ] CDN provider accepted khác propagated/verified.
- [ ] Có tiêu chí rõ cho command-level và end-to-end COMPLETED.
- [ ] Sensitive/permission caches không được evict bừa làm tăng quyền.
- [ ] Negative cache 404/NOT_FOUND xử lý CREATE/RESTORE đúng.
- [ ] TTL/capacity của old generation được dọn trong budget.
- [ ] Không coi cache invalidation là xóa hoàn toàn PII khỏi logs/backups.

### Audit và dữ liệu nhạy cảm

- [ ] Audit intent được ghi durable trước execution.
- [ ] Denied, approved, started, partial, unknown, verified đều được audit.
- [ ] Có operationId, attemptId, actor, executor, policy version, scope, reason/ticket.
- [ ] Plan digest và approval relation được lưu không thể chỉnh tùy tiện.
- [ ] Có occurredAt, recordedAt, state version/sequence và correlation IDs.
- [ ] Audit sink không đặt trên Redis instance có thể bị flush.
- [ ] Audit writer không có quyền update/delete historical events.
- [ ] Audit reader/exporter có quyền và retention riêng.
- [ ] Có chiến lược khi audit sink unavailable, không silent skip.
- [ ] Logs không chứa tokens, cookies, passwords, raw cache values hoặc PII thừa.
- [ ] Có schema versioning và xác minh tính toàn vẹn/tamper-evidence nếu cần.
- [ ] Audit access/export và break-glass được giám sát.
- [ ] Retention, backups và compliance holds theo chính sách áp dụng.

### Test, metric và runbook

- [ ] Test cross-tenant deny và không gọi Redis khi DENY.
- [ ] Test wildcard/host/pattern injection.
- [ ] Test self-approval, expired approval và plan digest mismatch.
- [ ] Test Redis ACL hạn chế `FLUSHALL` và outside-prefix delete.
- [ ] Test Redis timeout/unknown outcome, duplicate operation và partial shard failure.
- [ ] Test audit sink lỗi, worker crash và out-of-order events.
- [ ] Test old-loader resurrection và multi-JVM stale.
- [ ] Test provider CDN accepted nhưng chưa propagated.
- [ ] Test source QPS spike sau invalidate diện rộng.
- [ ] Có metrics operational counts, denied, partial, affected keys, DB QPS và p99.
- [ ] Có alert production purge-all, break-glass, audit failures, unusual invalidation volume.
- [ ] Runbook ưu tiên exact keys/tags, có preview và rollback/containment plan.
- [ ] Có hậu kiểm incident và cải tiến regression tests.
- [ ] STEP 4 chỉ tạo bài Knowledge; không thực thi thao tác purge/flush thực lên hạ tầng production.

## 60. Kết luận

**Quyền xóa cache là một quyền vận hành có tác động tới tính sẵn sàng, tính đúng đắn và bảo mật dữ liệu.** Một người có khả năng chạy `DEL`, `UNLINK`, invalidate Spring Cache, chuyển generation hay purge CDN không mặc nhiên được phép xóa bất kỳ cache nào; quyền phải bị giới hạn theo **environment, service, tenant, region, action, data classification và phạm vi tác động**.

Một hệ thống DATA_CACHING an toàn kết hợp **least privilege, RBAC/ABAC, scoped service credentials, dry-run, approval hai người khi cần, blast-radius budget, break-glass có kiểm soát, durable job/outbox, idempotency và revision fencing**. Mỗi lần thao tác phải có **audit trail liên kết actor–executor–approval–plan–outcome**, lưu độc lập và giới hạn PII; từng kết quả Redis/Caffeine/CDN phải được đối soát trước khi tuyên bố hoàn tất.

Đích cuối cùng không phải “đã xóa bao nhiêu key”, mà là **khôi phục độ mới đúng phạm vi, không vượt quyền, không khiến DB quá tải và có đủ bằng chứng để giải thích toàn bộ hành động vận hành**.
