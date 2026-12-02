# Tenant identifier

## Mục tiêu bài học

Sau bài này, bạn có thể xác định tenant identifier trong kiến trúc SaaS và hệ thống đa tổ chức; phân biệt định danh tenant với bằng chứng xác thực hoặc quyền truy cập; xác định nguồn sự thật để ánh xạ principal sang tenant; thiết kế cách nhận, chuẩn hóa, xác minh và truyền tenant context; đồng thời bảo vệ ranh giới tenant xuyên suốt API, database, cache, queue, object storage, search, log và service-to-service. Bạn cũng sẽ biết cách xử lý tenant switching, provisioning, offboarding, migration, kiểm thử cross-tenant access và giám sát việc sử dụng tenant identifier.

## 1. Tenant identifier là gì?

**Tenant identifier** là giá trị định danh một tenant trong hệ thống đa tenant. Tenant thường đại diện cho một khách hàng, tổ chức, workspace, business unit hoặc miền dữ liệu có ranh giới quản trị riêng.

Ví dụ về tenant identifier:

- `tenant_id` dạng UUID trong database.
- Organization ID do identity provider hoặc SaaS provider cấp.
- Workspace slug trong URL như `/workspaces/acme`.
- Customer/account ID do hệ thống billing quản lý.
- Tenant key được gắn với hostname như `acme.example.com`.
- Internal tenant reference được tạo khi onboard khách hàng.

Tenant identifier giúp hệ thống chọn đúng dữ liệu, policy, cấu hình, quota và billing context. Tuy nhiên, bản thân identifier không chứng minh caller là thành viên của tenant và không tự cấp quyền truy cập. Người dùng có thể biết hoặc đoán một tenant ID; họ chỉ được truy cập tenant đó nếu identity đã xác thực có membership và permission phù hợp.

Tenant identifier là một phần của access-control surface vì nó được dùng ở nhiều lớp. Nếu client có thể tự chọn tenant tùy ý, nếu một service bỏ quên tenant filter, hoặc nếu cache/queue/storage key thiếu tenant scope, dữ liệu có thể bị đọc hoặc ghi chéo tenant.

## 2. Tenant, user, organization và resource

Các hệ thống có thể dùng từ “tenant”, “organization”, “account”, “workspace” hoặc “customer” theo nghĩa khác nhau. Cần định nghĩa mô hình trong domain thay vì coi các tên này luôn tương đương.

- **Tenant:** miền cô lập dữ liệu, policy, cấu hình hoặc quản trị.
- **Organization:** nhóm người dùng hoặc đơn vị nghiệp vụ; một organization có thể là tenant hoặc chứa nhiều workspace.
- **User/subject:** danh tính con người hoặc workload đang gọi hệ thống.
- **Membership:** quan hệ cho biết subject thuộc tenant nào và có role/permission gì.
- **Resource:** object như project, invoice, document hoặc job; resource thường thuộc một tenant.
- **Platform operator:** identity vận hành nền tảng, có thể có quyền hỗ trợ cross-tenant được kiểm soát riêng.

Một user có thể thuộc nhiều tenant với role khác nhau. Một tenant có thể có nhiều domain, subscription hoặc environment. Một organization có thể chứa nhiều workspace với quyền riêng. Nếu mô hình không rõ, API dễ dùng nhầm organization ID thay tenant ID hoặc áp dụng role của tenant này sang tenant khác.

Hãy ghi rõ quan hệ cardinality, ownership và lifecycle. Ví dụ: user thuộc nhiều tenant; project thuộc đúng một tenant; support agent không mặc định là member của mọi tenant; platform operator cần cơ chế delegated access có audit.

## 3. Tenant identifier không phải credential

Tenant ID thường xuất hiện trong URL, log, database row hoặc request metadata. Nó có thể không phải bí mật và không nên được dùng như bearer token.

Các hiểu biết cần phân biệt:

- Biết tenant ID không có nghĩa là được truy cập tenant.
- UUID khó đoán không thay thế authorization.
- Subdomain hoặc workspace slug không chứng minh user là member.
- `X-Tenant-ID` do client gửi chỉ là input chưa tin cậy.
- Tenant ID trong JWT claim chỉ có giá trị khi token đã được xác minh và claim semantics được IdP/API contract xác định.
- Tenant ID trong event hoặc queue message phải được ràng buộc với producer identity và resource ownership.

Không thiết kế tenant ID thành một secret khó đoán để làm lớp bảo vệ duy nhất. Dùng authentication, membership lookup và authorization policy để quyết định quyền. Identifier có thể được công khai mà dữ liệu vẫn an toàn nếu mọi access path enforce đúng tenant boundary.

## 4. Tenant boundary và attack surface

Tenant boundary là ranh giới xác định dữ liệu, thao tác và cấu hình nào được phép truy cập từ một tenant context. Nó có thể đi qua nhiều thành phần:

- DNS, hostname, subdomain và custom domain.
- Web frontend, API gateway, route và request header.
- Authentication, identity provider và membership store.
- Authorization policy và tenant resolver.
- Database schema, row, table, view và stored procedure.
- Cache, search index, object storage và CDN.
- Message queue, event bus, background worker và scheduler.
- Service-to-service API, integration, webhook và export.
- Audit log, tracing, analytics, backup và support tooling.

Một hệ thống có thể enforce tenant isolation ở API nhưng thất bại ở export worker; hoặc database có row-level security nhưng cache key dùng chung giữa tenant. Cần kiểm tra toàn bộ data flow, không chỉ route HTTP đầu tiên.

## 5. Inventory tenant identifier

Lập inventory giúp xác định tenant ID nào là canonical, nơi nào nhận nó và cách nó được truyền.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Tenant ID | Canonical identifier và format |
| Tenant type | Customer, organization, workspace, environment hoặc domain khác |
| Source of truth | Tenant registry, identity provider hoặc master data service |
| External identifiers | Provider account ID, slug, domain hoặc billing reference |
| Mapping | Quy tắc ánh xạ external ID sang canonical tenant ID |
| Lifecycle | Pending, active, suspended, deleting hoặc retired |
| Membership source | User/service membership và role/permission |
| Resource ownership | Cách resource gắn với tenant |
| Request sources | Host, path, header, token claim hoặc server-side context |
| Propagation | Gateway, service call, queue, cache và storage |
| Isolation controls | DB policy, cache namespace, bucket prefix, index/filter |
| Privileged access | Support/admin delegation và approval |
| Owner | Team chịu trách nhiệm tenant registry và isolation |
| Audit/last review | Bằng chứng kiểm tra và thời điểm gần nhất |

Nguồn khám phá gồm schema database, API route, gateway config, IdP claims, membership service, event schema, cache key builder, object storage policy, search mapping, background worker và audit log. So sánh canonical tenant ID trong registry với mọi external ID để phát hiện mapping trùng hoặc không còn hợp lệ.

## 6. Nguồn sự thật và canonical tenant ID

Một hệ thống có thể nhận nhiều identifier từ các nguồn khác nhau. Ví dụ, billing provider gửi customer ID; identity provider gửi organization ID; hostname chứa workspace slug; database dùng UUID nội bộ. Cần một nguồn sự thật để ánh xạ các giá trị đó về canonical tenant ID.

Nguyên tắc:

- Chọn một canonical tenant ID ổn định trong miền dữ liệu nội bộ.
- Gán ID bằng quy trình provisioning có kiểm soát.
- Lưu external ID mapping với provider, namespace và trạng thái.
- Không giả định hai provider dùng cùng chuỗi ID thì đó là cùng tenant.
- Không tái sử dụng tenant ID đã retired cho tenant mới.
- Kiểm tra uniqueness theo đúng namespace/provider.
- Ghi audit khi mapping được tạo, đổi hoặc thu hồi.
- Khi external identifier đổi, cập nhật mapping có transaction/version và kế hoạch migration.

### 6.1. Mapping không mơ hồ

Nếu một customer ID có thể tồn tại ở nhiều provider, mapping cần bao gồm provider namespace. Ví dụ `billingA:cus_123` khác `billingB:cus_123`. Không lookup chỉ bằng chuỗi `cus_123`.

### 6.2. Slug và display name

Slug như `acme` phù hợp cho URL hoặc hiển thị nhưng có thể đổi, trùng theo scope hoặc có quy tắc normalization. Không dùng display name làm primary key. Map slug về canonical ID sau khi kiểm tra domain/tenant state.

### 6.3. Tenant ID stability

Tenant ID nên ổn định trong suốt lifecycle. Đổi ID có thể ảnh hưởng foreign key, object storage path, queue, audit, cache và external integration. Nếu phải đổi, cần migration toàn diện, dual-read/dual-write có giới hạn, reconciliation và rollback plan.

## 7. Nhận tenant context từ request

Tenant context có thể đến từ nhiều vị trí:

- Hostname/subdomain như `tenant.example.com`.
- Path như `/tenants/{tenantId}/projects`.
- Header như `X-Tenant-ID`.
- Query/body parameter.
- Claim trong access token đã xác minh.
- Server-side session hoặc membership selection.
- API key/service identity gắn với một tenant.

Không phải nguồn nào cũng đáng tin như nhau. Request input chỉ cho biết caller muốn chọn tenant nào; server phải xác minh caller có quyền trong tenant đó.

Một luồng an toàn thường gồm:

1. Xác thực credential để tạo principal.
2. Xác định tenant selector từ host/path/header theo API contract.
3. Ánh xạ selector sang canonical tenant ID bằng registry tin cậy.
4. Kiểm tra tenant đang active và được phép dùng service/environment này.
5. Xác minh principal có membership hoặc delegated permission trong tenant.
6. Tạo immutable tenant context cho request.
7. Truyền context qua data access, cache, queue và downstream call.
8. Ghi audit reference và enforce policy ở mọi lớp liên quan.

Không lấy tenant ID từ body rồi gán thẳng vào ORM context. Không dùng hostname làm bằng chứng membership. Không cho request chuyển tenant chỉ bằng cách sửa một header.

## 8. Tenant switching và active tenant

Một user có thể thuộc nhiều tenant và cần chọn tenant hiện tại. Tenant switching là thao tác bảo mật vì nó thay đổi miền dữ liệu mà request có thể truy cập.

Quy trình:

- User đã xác thực yêu cầu chuyển sang tenant đích.
- Server tra membership hiện tại và trạng thái tenant.
- Server xác minh quyền switch hoặc delegated access.
- Server tạo tenant context mới gắn với principal/session.
- Session hoặc token context được cập nhật theo thiết kế.
- Cache và client state cũ được partition hoặc invalidated.
- Audit ghi subject, tenant nguồn, tenant đích, thời điểm và kết quả.

Không tin một `tenant_id` được client lưu trong local storage như nguồn sự thật. UI có thể hiển thị tenant đã chọn, nhưng API phải xác minh membership ở server. Với browser session, cân nhắc rotate session ID hoặc cập nhật session version sau khi thay đổi privilege/context quan trọng.

### 8.1. Tenant switching trong token

Nếu token chứa tenant claim, xác định claim đại diện tenant mặc định, tenant được chọn hay danh sách membership. Resource server phải kiểm tra claim theo issuer/audience và policy; không dùng claim từ ID token hoặc token không đúng mục đích. Khi user switch tenant, có thể cần token mới hoặc server-side context riêng.

### 8.2. Không cho phép confused deputy

Service có quyền rộng có thể nhận yêu cầu switch tenant từ user nhưng dùng credential service để truy cập tenant đích. Service phải kiểm tra delegated authority của user và không tự suy ra rằng quyền service đồng nghĩa quyền user. Ghi rõ on-behalf-of context và audience.

## 9. Validation, parsing và normalization

Tenant identifier có thể là UUID, integer, slug, domain hoặc provider-specific ID. Validation cần theo format chính thức, không chỉ kiểm tra chuỗi không rỗng.

Kiểm tra:

- Độ dài tối đa và encoding.
- Character set được phép.
- UUID/version format nếu dùng UUID.
- Case sensitivity và Unicode normalization.
- Leading/trailing whitespace.
- URL decoding và path separator.
- Null byte/control character.
- Reserved word hoặc namespace collision.
- Provider namespace khi mapping external ID.
- Trạng thái tenant và canonical mapping.

Không tự ý lowercase identifier nếu hệ thống nguồn phân biệt hoa thường. Với domain name, chuẩn hóa theo quy tắc DNS/IDNA phù hợp và so sánh canonical hostname. Với path parameter, decode đúng một lần theo contract; tránh double-decoding khác nhau giữa gateway và application.

### 9.1. Canonicalization mismatch

Nếu gateway kiểm tra slug `acme%2Fadmin` như một chuỗi nhưng backend decode thành path segment khác, tenant resolver có thể chọn nhầm context. Đồng bộ parsing/normalization giữa proxy, framework và resolver; từ chối dạng mơ hồ.

### 9.2. Không dùng string interpolation trong query

Tenant ID phải được bind như parameter khi truy vấn database. Không nối chuỗi tenant selector vào SQL, search DSL hoặc shell command. Với identifier cần dùng trong tên schema/table, dùng allowlist và API quote identifier phù hợp.

## 10. Membership và tenant authorization

Tenant context chỉ xác định miền đang thao tác; membership và policy xác định principal được làm gì trong miền đó.

Một membership record có thể gồm:

- Subject/user/service ID.
- Canonical tenant ID.
- Role hoặc permission set.
- Membership state: invited, active, suspended, removed.
- Effective/expiry time.
- Source of grant và approver.
- Delegation/relationship nếu có.
- Version hoặc revocation epoch.

Authorization cần kiểm tra:

- Principal có membership active không?
- Role/permission có cho phép action không?
- Resource có thuộc tenant context hiện tại không?
- Resource có thêm owner/team/field-level restriction không?
- Membership hoặc tenant có bị suspend/revoke không?
- Có yêu cầu MFA, approval hoặc support case không?

Không coi việc tenant tồn tại là bằng chứng user có quyền. Không coi role `admin` trong tenant A là quyền admin của tenant B hoặc platform.

## 11. Database isolation

Database là nơi tenant boundary cần được enforce nhất quán. Một số mô hình phổ biến:

- **Shared tables:** nhiều tenant dùng chung bảng, mỗi row có `tenant_id`.
- **Schema per tenant:** mỗi tenant có schema riêng trong cùng database.
- **Database per tenant:** mỗi tenant có database riêng.
- **Hybrid:** tenant lớn hoặc yêu cầu đặc biệt có database riêng, tenant còn lại dùng shared tables.

Mỗi mô hình có trade-off về isolation, vận hành, migration, backup, cost và query complexity. Dù dùng database riêng, connection routing và credential mapping vẫn phải được bảo vệ.

### 11.1. Shared-table model

Với shared table, query cần scope tenant trong server-side data access layer. Ví dụ:

```sql
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND id = :order_id;
```

`:tenant_id` phải đến từ tenant context đã xác minh, không trực tiếp lấy từ body/header chưa tin cậy. Kết hợp composite key/unique constraint như `(tenant_id, external_id)` khi domain yêu cầu uniqueness theo tenant.

### 11.2. Row-level security

Database RLS có thể cung cấp lớp bảo vệ bổ sung bằng cách giới hạn row theo session context hoặc database principal. Cần kiểm tra role nào có thể bypass RLS, owner/superuser behavior, connection pool session reset và cách tenant context được set. RLS không thay thế authorization nghiệp vụ ở application.

### 11.3. Schema/database per tenant

Nếu schema/database được chọn từ tenant identifier, không ghép identifier tùy ý thành SQL identifier. Map canonical tenant ID sang schema/database name đã đăng ký và allowlist; dùng connection pool tách phù hợp; không để caller tự chọn database host hoặc schema.

### 11.4. Background query và migration

Batch job, migration và admin script có thể bỏ qua HTTP middleware. Cần truyền tenant context rõ ràng, giới hạn scope và audit. Migration cross-tenant cần được review và chạy theo quy trình có thể đối soát.

## 12. Cache và tenant identifier

Tenant phải nằm trong cache key khi dữ liệu hoặc quyết định phụ thuộc tenant. Key chỉ có resource ID hoặc user ID có thể va chạm giữa tenant.

Ví dụ key:

```text
tenant:{tenant-id}:project:{project-id}:summary:v2
```

Các kiểm soát:

- Dùng canonical tenant ID đã xác minh.
- Tách cache namespace theo environment và tenant khi phù hợp.
- Đưa tenant vào authorization decision key, data cache key và DataLoader key.
- Invalidate theo tenant khi membership, resource hoặc policy thay đổi.
- Không cho client ghi cache entry hoặc chọn namespace tùy ý.
- Kiểm tra CDN/reverse proxy có cache response chứa dữ liệu tenant không.
- Không cache response nhạy cảm vào shared public cache.
- Khi tenant bị suspend, đảm bảo cache entry không tiếp tục cho phép truy cập.

Cache key đúng không đủ nếu handler không kiểm tra resource ownership. Cần enforce tenant boundary ở cả cache lookup và data access.

## 13. Queue, event và background worker

Tenant context thường được truyền qua message queue hoặc event bus để worker xử lý sau. Message có thể được retry, replay hoặc tạo bởi producer khác nhau.

Kiểm soát:

- Event schema có canonical tenant ID và version.
- Producer identity được xác thực; tenant ID được ràng buộc với resource/producer permission.
- Worker kiểm tra tenant state và resource ownership trước side effect.
- Không tin tenant ID trong message nếu producer không được phép chọn tenant.
- Queue partition, routing key hoặc topic có thể dùng tenant nhưng không thay authorization.
- Dedupe/idempotency key có tenant scope khi cần.
- Retry và DLQ giữ tenant context, không làm mất hoặc ghi đè context.
- Redrive cần xác minh tenant và policy hiện tại, không dùng quyền cũ vô thời hạn.
- Audit event được gắn tenant reference và correlation ID.

Nếu một worker dùng service credential có quyền toàn hệ thống, tenant ID trong message là input cần kiểm tra. Worker không được thực hiện thao tác chỉ vì message có `tenant_id` hợp lệ về format.

## 14. Object storage, file và CDN

File upload/download có thể làm lộ dữ liệu chéo tenant nếu object key, bucket policy hoặc signed URL không gắn với tenant.

Nguyên tắc:

- Map resource ID sang object key phía server.
- Dùng tenant prefix hoặc bucket riêng theo mô hình isolation.
- Không để client tự chọn arbitrary bucket/key.
- Kiểm tra ownership trước khi tạo signed URL.
- Signed URL cần expiry, method và object scope tối thiểu.
- Không dùng object path bí mật như cơ chế authorization duy nhất.
- Bucket policy/IAM phải giới hạn service identity theo prefix/resource.
- Kiểm tra CDN cache key và authorization trước khi serve private object.
- Khi tenant offboard, xác định retention, backup và deletion cho object.

Một URL ký hợp lệ có thể được dùng bởi bất kỳ ai nắm URL trong thời hạn hiệu lực. Vì vậy, URL cần scope hẹp, thời hạn ngắn và chỉ được cấp sau khi xác minh quyền trên object thuộc tenant.

## 15. Search, analytics và data warehouse

Search index hoặc analytics pipeline có thể tổng hợp dữ liệu từ nhiều tenant. Filter ở UI không đủ nếu backend query không enforce tenant scope.

Kiểm soát:

- Tenant field được ghi vào document từ server-side source.
- Search query luôn áp dụng tenant filter bắt buộc.
- Aggregation, facet, count và suggestion không tiết lộ dữ liệu tenant khác.
- Export/report job giữ tenant context từ lúc tạo đến lúc tải file.
- Index alias hoặc collection per tenant được quản lý bằng mapping tin cậy.
- Analytics warehouse dùng row/column policy và access role phù hợp.
- Debug query và admin console không được bỏ qua filter trong đường truy cập thông thường.
- Data pipeline kiểm tra tenant field không bị null, đổi hoặc mất qua transform.

Số lượng record hoặc aggregate count cũng có thể là dữ liệu nhạy cảm. Không chỉ kiểm tra kết quả row; kiểm tra cả metadata và thống kê.

## 16. Tenant context trong service-to-service

Một request có thể đi qua API gateway, order service, billing service và notification worker. Tenant context cần được truyền mà không biến thành một header có thể giả mạo.

Nguyên tắc:

- Xác thực workload identity ở mỗi service boundary.
- Caller truyền tenant context đã xác minh hoặc context reference được ký/bảo vệ theo giao thức.
- Receiver kiểm tra tenant nằm trong scope mà caller được phép xử lý.
- Không tin `X-Tenant-ID` chỉ vì request đến từ mạng nội bộ.
- Không forward end-user token đến mọi downstream service nếu không cần.
- Dùng audience và scope riêng cho service-to-service token.
- Khi dùng delegated user context, ràng buộc user, tenant, action và resource.
- Audit cả service identity và end-user/delegated identity khi có.

### 16.1. Confused deputy

Một service có quyền truy cập nhiều tenant có thể bị lợi dụng để thực hiện hành động thay caller không có quyền. Đây là rủi ro confused deputy. Service phải xác minh caller có quyền yêu cầu thao tác trên tenant/resource, không chỉ kiểm tra rằng service identity của chính nó có quyền kỹ thuật.

### 16.2. mTLS không thay tenant authorization

mTLS chứng minh workload peer theo certificate/identity; nó không tự chứng minh workload đó được phép truy cập mọi tenant. Kết hợp workload identity với policy tenant/action/resource.

## 17. Privileged support và cross-tenant access

Support agent hoặc platform operator đôi khi cần hỗ trợ nhiều tenant. Đây là quyền đặc biệt, cần quy trình riêng.

Kiểm soát:

- Tách platform role khỏi tenant admin role.
- Chỉ cho phép delegated access khi có ticket/case hoặc lý do được ghi nhận.
- Yêu cầu approval hoặc step-up cho dữ liệu nhạy cảm.
- Giới hạn thời gian và tenant scope.
- Hiển thị rõ tenant đang được hỗ trợ để tránh thao tác nhầm.
- Ghi audit actor, target tenant, action, reason, approver và thời hạn.
- Hết hạn phải tự thu hồi quyền; không giữ membership tạm thời vô thời hạn.
- Hạn chế export và bulk access.
- Review định kỳ quyền support và break-glass.

Không tạo một role `super_admin` dùng chung cho mọi support workflow mà không có audit và scope. Emergency access cần có người chịu trách nhiệm và hậu kiểm.

## 18. Provisioning, suspension và offboarding

Tenant lifecycle ảnh hưởng mọi thành phần có tenant reference.

### 18.1. Provisioning

Khi tạo tenant:

1. Xác minh yêu cầu và customer/account identity.
2. Sinh canonical tenant ID duy nhất.
3. Tạo mapping external ID và domain/slug đã được xác minh.
4. Tạo tenant record ở trạng thái pending/provisioning.
5. Khởi tạo database/schema, bucket, namespace, quota và policy.
6. Gán owner/admin đầu tiên theo quy trình được xác minh.
7. Kiểm tra isolation và resource mapping.
8. Chuyển tenant sang active sau khi các bước bắt buộc thành công.
9. Ghi audit và cập nhật inventory.

Không cho request truy cập tenant đang provisioning trước khi mọi control bắt buộc sẵn sàng.

### 18.2. Suspension

Khi tenant bị suspend, xác định route nào bị chặn, token/session nào cần revoke, queue nào dừng, cache nào invalidate và integration nào bị disable. Không chỉ đổi cờ trên UI.

### 18.3. Offboarding và deletion

Offboarding cần xử lý membership, token, service identity, domain, webhook, API key, object storage, database row, cache, queue, search index, backup và retention. Phân biệt suspend, soft delete và hard delete. Tenant ID đã retired không được tái sử dụng nếu có thể gây nhầm dữ liệu hoặc audit history.

## 19. Migration và thay đổi tenant identifier

Đổi tenant ID hoặc mapping có thể ảnh hưởng foreign key, cache, object key, event, audit và external integration. Quy trình migration cần:

- Xác định canonical ID cũ/mới và mapping một-một.
- Lập danh sách consumer và storage location có tenant reference.
- Chọn migration window và compatibility strategy.
- Dùng versioned schema/event để phân biệt ID cũ/mới.
- Chặn client tự gửi ID cũ để vượt qua mapping.
- Chuyển dữ liệu bằng transaction/batch có checkpoint và reconciliation.
- Cập nhật cache, search index, object storage và queue/DLQ.
- Kiểm tra tenant ownership trước/sau migration.
- Có rollback hoặc forward-fix plan.
- Thu hồi mapping cũ khi không còn consumer hợp lệ.

Không dùng một tenant alias vĩnh viễn nếu alias có thể bị gán nhầm cho tenant mới. Slug/domain có thể đổi nhưng canonical ID nên ổn định.

## 20. Logging, audit và privacy

Tenant ID hữu ích cho correlation và audit nhưng log cũng cần kiểm soát truy cập. Tenant reference có thể tiết lộ quan hệ khách hàng hoặc cấu trúc tổ chức.

Nên ghi:

- Canonical tenant reference.
- Subject/service identity đã xác minh.
- Route/action/resource type và kết quả authorization.
- Source selector và mapping version nếu cần điều tra.
- Tenant switching event và delegated access reference.
- Provision/suspend/offboard/migration event.
- Correlation/request ID và timestamp.
- Policy/membership version khi có quyết định nhạy cảm.

Không ghi access token, session cookie, secret hoặc toàn bộ payload chứa dữ liệu cá nhân. Dùng tenant ID nội bộ hoặc pseudonymous reference trong hệ thống log chia sẻ rộng nếu phù hợp; giới hạn ai có thể truy vấn cross-tenant audit.

## 21. Theo dõi tenant identifier và phát hiện bất thường

Tín hiệu cần theo dõi:

- Một principal liên tục thử nhiều tenant ID không thuộc membership.
- Tenant selector trong header/path khác với tenant context đã xác minh.
- Request dùng external ID chưa có mapping hoặc mapping bị retired.
- Tenant ID bị thiếu/null trong database write hoặc queue message.
- Cache hit cho tenant khác với request context.
- Search/export query thiếu tenant filter.
- Worker dùng tenant từ payload nhưng producer không được phép chọn tenant.
- Support access ngoài case hoặc sau thời hạn.
- Tenant bị suspend nhưng vẫn phát sinh request thành công.
- Mapping external ID bị thay đổi ngoài provisioning workflow.
- Tenant context mất hoặc đổi giữa service boundary.

Kết hợp API gateway, membership service, database audit, queue telemetry, storage access log và identity provider event để điều tra. Không kết luận compromise chỉ từ một tenant ID sai; có thể do client cũ hoặc mapping migration. Nhưng cần ghi nhận và kiểm tra nguồn.

## 22. Kiểm thử tenant isolation có kiểm soát

Kiểm thử cần có hai tenant thử nghiệm, user/service identity riêng, resource giả và scope rõ ràng. Không dùng dữ liệu khách hàng thật hoặc thay đổi tenant mapping production ngoài phê duyệt.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê API, service, database, cache, queue, storage, search và environment.
2. **Inventory identifier:** xác định canonical ID, external ID, slug/domain và source of truth.
3. **Kiểm tra request selector:** gửi tenant ID hợp lệ/không hợp lệ bằng test identity và xác minh membership server-side.
4. **Kiểm tra tenant switching:** xác minh user chỉ switch sang tenant mà họ là member hoặc được delegate.
5. **Kiểm tra object ownership:** dùng resource ID tương tự ở hai tenant và xác minh không đọc/ghi chéo.
6. **Kiểm tra database:** xác minh query scope, composite constraint và RLS/session context.
7. **Kiểm tra cache:** warm cache ở tenant A rồi request tenant B; xác minh key/namespace không chia sẻ decision hoặc data.
8. **Kiểm tra queue:** gửi event test và xác minh worker kiểm tra producer, tenant và resource ownership.
9. **Kiểm tra file/CDN:** xác minh signed URL và object key chỉ truy cập đúng tenant.
10. **Kiểm tra search/export:** xác minh filter tenant cho row, aggregation, report và download.
11. **Kiểm tra service-to-service:** xác minh workload identity và tenant scope ở downstream service.
12. **Kiểm tra privileged support:** xác minh approval, expiry và audit của delegated access.
13. **Kiểm tra lifecycle:** suspend tenant test và xác minh token, cache, queue, integration và route được xử lý theo policy.
14. **Kiểm tra log:** xác minh tenant reference đủ truy vết nhưng không lộ secret/PII.
15. **Retest:** xác minh remediation ở mọi data path liên quan.

Ưu tiên synthetic data, test tenant, test identity và staging. Không thử đoán tenant ID khách hàng khác, truy cập bucket production hoặc replay message thật. Nếu cần kiểm tra migration, dùng bản sao dữ liệu đã được xử lý theo policy và có rollback plan.

## 23. Ghi nhận phát hiện và ưu tiên xử lý

Một finding tenant identifier cần ghi nguồn identifier, canonical mapping, request path, service/data store, principal, tenant context mong đợi/thực tế, bằng chứng và owner. Không đưa dữ liệu cá nhân hoặc secret vào báo cáo.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Tin `X-Tenant-ID` do client gửi | Chọn tenant tùy ý | Resolve từ principal/membership và xác minh selector |
| Tenant ID được xem như secret | Bảo vệ giả tạo, dễ bypass | Authorization độc lập với identifier |
| External ID mapping không namespace | Nhầm tenant giữa provider | Mapping theo provider/namespace |
| Tenant thiếu trong cache key | Rò rỉ chéo tenant | Canonical tenant-scoped key |
| Query thiếu tenant predicate | Đọc/ghi dữ liệu tenant khác | Data access layer, RLS và regression test |
| Worker tin tenant trong message | Side effect chéo tenant | Producer auth và ownership validation |
| Signed URL cấp trước khi kiểm tra owner | Tải file tenant khác | Authorize object trước khi ký URL |
| Search aggregation không lọc tenant | Lộ metadata/count | Mandatory server-side tenant filter |
| Support role cross-tenant không audit | Truy cập đặc quyền không truy vết | JIT delegation, approval, expiry và audit |
| Tenant suspend nhưng cache còn active | Quyền tiếp tục tồn tại | Revoke/invalidate xuyên hệ thống |
| Slug được dùng làm primary key | Mapping drift khi đổi tên | Canonical immutable tenant ID |

Ưu tiên theo dữ liệu bị ảnh hưởng, khả năng cross-tenant, quyền của service, số tenant, mức exposure và khả năng side effect. Một lỗi query dùng chung có thể ảnh hưởng mọi tenant nên cần đánh giá blast radius rộng.

## 24. Ví dụ: tenant context trong nền tảng SaaS

Một nền tảng SaaS nhận request tại `acme.example.com`. User đăng nhập qua OIDC và có membership ở hai tenant. Database dùng shared tables với `tenant_id`; cache và queue dùng chung hạ tầng; file lưu trong object storage theo prefix.

Thiết kế:

- Hostname `acme` được resolve qua registry sang canonical tenant UUID.
- API xác minh access token, subject và membership active trong tenant đó.
- Tenant context được tạo server-side và gắn vào request context bất biến.
- Repository query luôn bind tenant ID từ context; database RLS là lớp bổ sung.
- Authorization decision và data cache key đều chứa canonical tenant ID.
- Queue producer gắn tenant ID từ context đã xác minh; worker xác minh producer/resource ownership trước side effect.
- Object key được tạo server-side theo tenant prefix; signed URL chỉ phát sau object-level authorization.
- Search và export bắt buộc tenant filter ở backend.
- Tenant switch yêu cầu membership check, cập nhật session context và ghi audit.
- Support agent dùng delegated access có case, approval, expiry và audit.

Trong review, nhóm phát hiện endpoint export dùng tenant ID từ query parameter nhưng không kiểm tra membership. Họ sửa resolver để đối chiếu tenant với principal và đưa canonical ID vào export job. Nhóm cũng phát hiện cache key chỉ chứa report ID; sau khi thêm tenant ID, test hai tenant có cùng report ID xác minh không còn dùng chung cache entry. Worker kiểm tra tenant và resource ownership trước khi tạo file.

## 25. Những hiểu lầm thường gặp

- **“Tenant ID khó đoán nên đủ an toàn.”** Identifier không phải credential; cần membership và authorization.
- **“Host/subdomain xác định user thuộc tenant.”** Host chỉ chọn tenant context; server vẫn phải kiểm tra membership.
- **“Một user chỉ có một tenant.”** User có thể thuộc nhiều tenant với quyền khác nhau.
- **“Tenant ID trong JWT luôn đáng tin.”** Chỉ dùng claim sau khi xác minh token, issuer, audience và semantics.
- **“API đã lọc tenant nên worker không cần.”** Background worker có data path và trust boundary riêng.
- **“Database riêng loại bỏ mọi cross-tenant risk.”** Connection routing, credential và admin tooling vẫn có thể nhầm tenant.
- **“RLS thay thế authorization nghiệp vụ.”** RLS bảo vệ row scope nhưng không quyết định mọi action/field policy.
- **“Cache key có resource ID là đủ.”** Resource ID có thể trùng giữa tenant hoặc có quyền khác nhau.
- **“Private bucket và object path bí mật là authorization.”** Cần object-level check và signed URL có scope/expiry.
- **“Support admin cần quyền toàn tenant mọi lúc.”** Dùng JIT/delegated access có scope và audit.
- **“Đổi slug nghĩa là đổi tenant ID.”** Slug là alias; canonical ID nên ổn định.
- **“Tenant suspend chỉ cần chặn login.”** Cần xử lý token, cache, queue, storage và integration.

## 26. Checklist tenant identifier review

- [ ] Tenant, organization, workspace và account được định nghĩa rõ trong domain chưa?
- [ ] Có canonical tenant ID ổn định và nguồn sự thật duy nhất không?
- [ ] External ID mapping có namespace/provider và uniqueness constraint không?
- [ ] Slug/domain/display name có được tách khỏi primary tenant ID không?
- [ ] Tenant selector từ host/path/header/body có được xem là input chưa tin cậy không?
- [ ] Principal đã xác thực có membership/delegated permission trong tenant chưa?
- [ ] Tenant switching có kiểm tra, session/token update và audit không?
- [ ] Parsing/canonicalization nhất quán giữa gateway và application chưa?
- [ ] Mọi database query/write có tenant scope; RLS/composite constraints có phù hợp không?
- [ ] Schema/database routing dùng mapping allowlist thay vì string interpolation không?
- [ ] Cache key, namespace và invalidation có tenant scope không?
- [ ] Queue/event producer và worker xác minh tenant/resource ownership không?
- [ ] Object storage, signed URL và CDN có object/tenant authorization không?
- [ ] Search, aggregation, report và export có tenant filter server-side không?
- [ ] Service-to-service context được bảo vệ bằng workload identity và scope không?
- [ ] Support/cross-tenant access có JIT, approval, expiry và audit không?
- [ ] Provision/suspend/offboard xử lý mọi token, cache, queue, storage và integration chưa?
- [ ] Tenant ID migration có mapping, reconciliation và rollback plan không?
- [ ] Audit/telemetry ghi tenant reference mà không lộ credential/PII không cần thiết không?
- [ ] Test bao phủ cross-tenant read/write, cache, queue, file, search và support access chưa?

## Kết luận

Tenant identifier giúp hệ thống chọn đúng miền dữ liệu và policy, nhưng không tự chứng minh caller có quyền trong miền đó. Bảo vệ tenant boundary cần canonical ID ổn định, mapping đáng tin, membership/authorization server-side và tenant context được truyền an toàn qua mọi data path. Khi database, cache, queue, storage, search, service identity, support workflow và lifecycle đều enforce cùng một tenant scope, tổ chức giảm được nguy cơ IDOR/BOLA, confused deputy và rò rỉ dữ liệu chéo tenant.
