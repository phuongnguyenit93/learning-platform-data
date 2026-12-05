# Kiểm thử tenant isolation

## 1. Bài toán: token hợp lệ không đồng nghĩa truy cập đúng tenant

Một ứng dụng SaaS có thể phục vụ nhiều khách hàng tổ chức (**tenant**) bằng cùng Resource Server (RS), Authorization Server (AS), database và hạ tầng. Người dùng của tenant A và tenant B có thể cùng gửi opaque access token đến `https://api.example.com/orders`. Cả hai token đều có thể đang `active:true`, do AS đáng tin cấp, có audience `Orders API` và scope `orders.read`.

Điều cần kiểm chứng không chỉ là **token còn hiệu lực**, mà là **request của A không thể dùng để truy cập dữ liệu/quyền của B**.

Ví dụ một token cho tenant A:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

Request cố ý gửi tới tenant B:

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-token-for-tenant-a>
~~~

Nếu RS chỉ kiểm:

~~~text
active=true AND aud=Orders AND scope contains orders.read
~~~

thì vẫn **thiếu điều kiện tenant**. Token hợp lệ cho Orders API có thể bị dùng trong lỗi **Broken Object Level Authorization (BOLA/IDOR)** để lấy đơn hàng của tenant khác, nếu authorization hoặc truy vấn dữ liệu không ràng buộc tenant.

**Tenant isolation** là thuộc tính mà mọi thao tác/quan sát của một principal chỉ có hiệu lực trong tập tenants, resources và actions đã được cấp quyền, kể cả khi caller thay path, header, body, object ID, batch input hoặc cache key.

**Kiểm thử tenant isolation** là thiết kế các bằng chứng kiểm thử nhằm chứng minh thuộc tính này ở **toàn chuỗi xác thực, phân quyền, truy vấn dữ liệu và side effects**, không chỉ kiểm HTTP status của một controller.

Bài thuộc chương **Multi-tenant** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: tập trung OAuth 2.0 opaque access token, Resource Server introspection, audience/scope/time/revocation/cache/fault tolerance trong hệ thống đa tenant. `SPECIAL_NOTE` không có ràng buộc bổ sung.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Định nghĩa các **invariants** tenant isolation có thể tự động kiểm thử.
2. Phân biệt tenant từ **trusted token metadata**, tenant trong request và tenant gắn với resource.
3. Thiết kế dữ liệu test ít nhất hai tenants với object IDs, users, clients và roles khác nhau.
4. Kiểm thử RS introspection `active`, `iss`, `aud`, `scope`, `exp`, claim `tenant_id` và membership theo contract.
5. Phát hiện BOLA/IDOR, cross-tenant listing/search, batch authorization, role confusion và cache poisoning.
6. Viết Spring Security `MockMvc`, `JUnit 5` và integration tests với mock AS/database để kiểm cả request và side effects.
7. Kiểm tra isolation của database row filters/RLS, transaction context, thread-local/connection pool, events và background jobs.
8. Kiểm tra revoke, chuyển tenant, refresh token, AS outage và stale positive cache.
9. Thiết kế test matrix, quality gates, metrics/incident runbook và checklist trước khi production.

## 2. Mô hình đe dọa: tenant nằm tại nhiều trust boundaries

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque T_A"| G["API Gateway"]
    G -->|"path/header/body"| RS["Orders Resource Server"]
    RS -->|"authenticated introspection"| AS["Authorization Server"]
    AS -->|"active, iss, aud, sub, scope, tenant metadata"| RS
    RS --> AZ["Authorization policy and tenant membership"]
    AZ --> DB[("Multi-tenant DB / RLS")]
    AZ --> CA[("Cache")]
    AZ --> Q["Async jobs / events"]
    Q --> DB
    RS --> C
~~~

Trong mô hình này:

- **Client** kiểm soát URL, path, query, JSON body và nhiều headers. Những giá trị này là **đầu vào chưa được tin cậy**.
- **Gateway** có thể route hoặc chuẩn hóa thông tin nhưng không tự biến giá trị client gửi thành bằng chứng quyền tenant.
- **AS** xác nhận opaque token theo RFC 7662, nhưng claims mở rộng `tenant_id`/`tenant_roles` chỉ đáng tin theo **hợp đồng AS–RS rõ ràng**.
- **RS** cần kiểm issuer/audience/time/scope và xác định tenant mà action định truy cập.
- **Authorization layer** phải quyết định principal có quyền đối với **tenant lẫn resource cụ thể**.
- **Database/cache/queue** phải duy trì partition và ngăn rò dữ liệu khi request hợp lệ đi qua.

### 2.1. Hai câu hỏi hoàn toàn khác nhau

~~~text
Authentication:
  Token T_A có active không? Do AS tin cậy phát?
  Đúng audience và còn hạn không? Subject/client là ai?

Tenant authorization:
  Subject/client đó có quyền đối với tenant B không?
  Object B-101 thuộc tenant nào?
  Action này có được phép theo role, scope và ACL không?
~~~

Một `OAuth2AuthenticatedPrincipal` hợp lệ **chưa phải** quyết định rằng mọi order có thể được trả về.

### 2.2. Bốn danh tính dễ bị trộn

| Định danh | Ví dụ | Nguồn và mục đích |
| --- | --- | --- |
| `iss` | `https://auth.example.com` | Issuer đáng tin; dùng để định danh namespace của `sub` |
| `sub` | `user-42` | Subject được AS xác minh; không chứng minh một tenant cụ thể nếu không có contract |
| `tenant_id` | `tenant-a` | Tenant binding theo custom token/introspection contract, **không bắt buộc trong RFC 7662** |
| `client_id` | `shop-web` | OAuth client được cấp token; khác RS introspection caller |
| Request tenant | `tenant-b` trong path | Tài nguyên người gọi muốn thao tác, **chưa chứng minh quyền** |
| Resource tenant | `tenant-b` lưu trên order B-101 | Tenant thật sự sở hữu object, được xác minh từ authoritative storage |

Nếu hai issuers khác nhau cùng có `sub=user-42`, không được tự hiểu đó là cùng user. Nếu user-42 có role Manager tại tenant A, không được tự áp role này ở tenant B.

### 2.3. Những tài nguyên thường bị bỏ quên

Tenant isolation áp dụng cho hơn một bảng Orders:

- Detail, list, search, cursor pagination, aggregation và export.
- Attachments/files, signed download URLs, image thumbnails.
- Payments, refunds, invoices và subscription billing.
- Audit trail, webhook endpoints, alerts và notifications.
- Job status, async exports, queue payload và dead-letter messages.
- Redis/application cache, CDN, object storage, search index.
- GraphQL nested resolvers, batch queries, admin/support APIs.
- Logs, metrics, APM traces và cross-tenant debugging.

**Không đủ để GET order detail trả 403**, nếu endpoint list/search vẫn đưa order của tenant khác vào response hoặc job chạy nền dùng sai tenant.

## 3. Định nghĩa những invariants phải luôn đúng

Một kiểm thử tenant isolation tốt bắt đầu từ **thuộc tính có thể bác bỏ bằng counterexample**, không bắt đầu bằng danh sách controller endpoints.

### I1 — Token-level trust

RS không được tạo authenticated principal từ token inactive, hết hạn, sai issuer/audience hoặc introspection response lỗi. Việc này xảy ra **trước** kiểm tenant.

~~~text
If not VerifiedToken(T) then no TenantAuthorizedAction(T)
~~~

### I2 — Tenant binding

Một action trên tenant `x` chỉ được thực hiện khi principal `p` có quyền tenant `x` theo policy đáng tin tại thời điểm quyết định.

\[
Allow(p,x,a,r)
\Rightarrow
VerifiedToken(p) \land AuthorizedTenant(p,x)
\land AuthorizedAction(p,a,r)
\]

Kết quả cần phù hợp với lifecycle của membership/revoke/cache; `AuthorizedTenant` không được suy từ request header một mình.

### I3 — Ownership của object

Mỗi object được truy cập phải thuộc tenant đã được authorize:

~~~text
For any returned or mutated order o:
   order.tenant_id == authorized_tenant_id
~~~

Nếu một query trả nhiều rows, **mọi row** phải đạt invariant. Kiểm một row đầu tiên hoặc tổng số rows chưa đủ.

### I4 — Không đọc lộ dữ liệu

Không chỉ API response body:

~~~text
Tenant A cannot observe B's:
  object metadata, existence, totals, search suggestions,
  file URL, pagination cursor data, logs or asynchronous output,
unless an explicit audited cross-tenant capability permits it.
~~~

### I5 — Không thay đổi dữ liệu sai tenant

Request bị từ chối **không được tạo side effect** ở tenant B:

~~~text
no update/delete/insert
no job/queue message
no payment/refund
no file generated or signed URL issued
no outbound webhook/notification
~~~

HTTP 403 sau khi một event đã được publish vẫn là **vi phạm isolation**.

### I6 — No privilege inheritance

`ROLE_ADMIN` tại A không tự là `ROLE_ADMIN` tại B. `SCOPE_orders.write` là **OAuth permission**, không phải membership của mọi tenant.

### I7 — Cache/key isolation

Mọi cached principal, record, report, cursor hay authorization decision phải được phân vùng theo đúng **trusted issuer, subject, tenant, audience, policy version và object context** khi cần. Không trả kết quả của tenant A từ cache khi B gọi cùng path/ID.

### I8 — Isolation qua async và concurrent flows

Một request/job tenant B không kế thừa tenant context từ request/job tenant A qua `ThreadLocal`, connection pool, worker thread, executor hoặc reused reactive context.

### I9 — Fail closed

Khi AS introspection, membership DB, policy engine hoặc cache security metadata không đáng tin/không sẵn sàng, hệ thống không tự cấp quyền tenant khác. Có thể phân biệt 401, 403 và 503 theo contract nhưng **không fail open**.

### I10 — Cross-tenant quyền đặc biệt phải explicit

Nếu support admin được quyền xem dữ liệu nhiều tenants, phải có một **capability riêng**, scope/audience và policy bị giới hạn, audit/approval phù hợp; không dùng chung `ROLE_ADMIN` không có ranh giới làm ngoại lệ vô hình.

## 4. Bộ fixture chuẩn: ít nhất hai tenants, nhiều roles và chủ thể

Để tạo negative tests mạnh, dùng fixtures có tính đối xứng:

| Principal | Issuer + subject/client | Membership và roles | Token audience/scope |
| --- | --- | --- | --- |
| Alice | commerce-as, `user-42` | tenant-A: Manager | Orders, `orders.read orders.write` |
| Bob | commerce-as, `user-99` | tenant-B: Manager | Orders, `orders.read orders.write` |
| Carol | commerce-as, `user-77` | tenant-A: Viewer | Orders, `orders.read` |
| Dave | commerce-as, `user-55` | A: Viewer; B: Manager | Orders, scope phù hợp contract |
| Reports service | commerce-as, `reports-worker` | Service-to-service với policy hẹp | Reports audience |
| Other issuer Alice | partner-as, `user-42` | Không gộp với Alice | Orders hoặc resource riêng |
| Revoked Alice | commerce-as, `user-42` | Membership A từng hợp lệ | Token `active:false` |

Object fixtures:

~~~text
tenant-A:
  order-A-101 (owner Alice; status=DRAFT)
  order-A-102 (owner Carol; status=PAID)
  invoice-A-201
  attachment-A-301

tenant-B:
  order-B-101 (owner Bob; status=DRAFT)
  order-B-102 (owner Dave; status=PAID)
  invoice-B-201
  attachment-B-301
~~~

### 4.1. Tại sao nên dùng cùng local IDs ở hai tenants?

Nếu hệ thống dùng composite key:

~~~text
tenant-A/order-101
tenant-B/order-101
~~~

test nên có **cùng local object ID** với hai tenant khác nhau. Nếu query sai `WHERE id=:id` thay vì `WHERE tenant_id=:tenant AND id=:id`, bài test dễ phát hiện.

Nếu dùng globally unique UUID, cũng cần test **UUID thật của tenant B** được gửi với token A. UUID khó đoán không thay authorization và không bảo đảm không bị lộ qua log/referrer/email.

### 4.2. Positive và negative phải ghép cặp

Một test từ chối cross-tenant có ý nghĩa hơn khi kèm test cho phép đúng tenant:

~~~text
Alice + tenant-A + order-A-101 -> potentially allowed
Alice + tenant-B + order-B-101 -> must deny
Bob   + tenant-B + order-B-101 -> potentially allowed
Bob   + tenant-A + order-A-101 -> must deny
~~~

Nếu tất cả trả 403 do sai test configuration, **negative tests “pass” nhưng không chứng minh policy đúng**. Luôn có positive controls và assert đúng handler/AS interaction.

### 4.3. Tạo token giả có time hợp lệ

Trong tests, dùng `Clock.fixed(...)` hoặc exp tính từ test clock:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Timestamp `1893456000` là giá trị minh họa. Không dùng trực tiếp trong tests phụ thuộc ngày hiện tại mà không xác minh nó còn hạn.

## 5. Thiết kế policy tenant: hai mô hình cần kiểm thử khác nhau

### 5.1. Mô hình A — Access token gắn một tenant

AS có contract:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"]
}
~~~

RS kiểm:

~~~text
verified tenant_id == requested tenant_id
AND resource.tenant_id == requested tenant_id
AND scope/action/ACL satisfied
~~~

Ưu điểm: ràng buộc token rõ ràng, dễ cache và deny khi user đổi tenant. Nhược điểm: một user thuộc nhiều tenants thường cần **token riêng cho tenant khác** hoặc cơ chế AS cấp lại token theo context.

**Test quan trọng:** Alice có membership B trong DB nhưng trình token đang bound A vào route B vẫn phải bị từ chối, trừ khi policy thực sự cho phép và có cơ chế cập nhật binding được phê duyệt.

### 5.2. Mô hình B — Token định danh subject, membership do RS/AS tra động

Token không nhất thiết có `tenant_id`:

~~~json
{
  "active": true,
  "sub": "user-55",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"]
}
~~~

RS lấy tenant từ resource/path **như target cần authorize**, rồi tra membership:

~~~text
verified identity=(issuer,subject)
requested target tenant=tenant-B (untrusted selection)
trusted membership store:
    (issuer,subject,tenant-B) -> role=Manager
resource lookup:
    order-B-102 belongs to tenant-B
authorize based on role/scope/action/ACL
~~~

Ưu điểm: user có thể chuyển tenant mà không cần token riêng nếu contract cho phép. Nhược điểm: membership service/cache, race khi thu hồi quyền và tenant-scoped role mapping phức tạp.

**Test quan trọng:** user-55 có role Manager ở B nhưng chỉ Viewer ở A; authorization phải khác nhau theo target tenant trong cùng một token, không giữ một authority Manager global.

### 5.3. Đừng pha trộn hai mô hình ngẫu nhiên

Nếu token đã bound tenant A, một đoạn code thấy request header `X-Tenant-ID: tenant-B` và “override” principal tenant thành B sẽ phá mô hình A. Nếu dùng mô hình B, lại cố so `requestTenant == missing token tenant_id` thì reject mọi user hợp lệ.

Chọn một **AS–RS contract cụ thể**, test **cả trường hợp đúng và sai** theo đúng mô hình đó, và ghi rõ behavior khi membership thay đổi.

## 6. Kiểm thử token validation trước tenant authorization

Tenant isolation không thể chứng minh nếu bước xác minh token đã bị bỏ qua.

### 6.1. Ma trận introspection

| Token/introspection response | Expected authentication | Kiểm tenant có được chạy? |
| --- | --- | --- |
| `active:true`, issuer/audience/time đúng | Tạo principal đáng tin | Có, tiếp tục authorization |
| `active:false` | Không tạo principal | Không cho action chạy |
| `active:"true"` kiểu String | Invalid response theo strict contract | Không |
| AS HTTP 200 nhưng body `{}` | Thiếu `active` | Không |
| `active:true` nhưng `aud=Payments` tại Orders | Reject wrong audience | Không |
| `active:true` nhưng `iss=partner-unknown` | Reject issuer | Không |
| `active:true` nhưng `exp <= now` | Reject expired | Không |
| `active:true` nhưng `nbf > now` | Reject not-yet-active | Không |
| AS HTTP 401 vì RS client secret sai | Upstream caller-auth failure | Không, fail closed |
| AS 429/5xx/timeout/TLS error | Upstream dependency failure | Không, fail closed |
| Same token `sub=user-42`, issuer khác | Identity namespace khác | Không kế thừa membership |

**RFC 7662 chỉ bắt buộc `active`** trong successful introspection response. `tenant_id` là extension; `iss/aud/exp` tùy chọn theo RFC nhưng có thể bắt buộc theo ứng dụng. Tests phải phản ánh **contract thật**; không coi missing `tenant_id` tự động là tenant A.

### 6.2. Không giả làm AS bằng request header

Không dùng:

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer opaque-a
X-Authenticated: true
X-Tenant-ID: tenant-b
X-User-Roles: ROLE_ADMIN
~~~

để chứng minh user có quyền B. Các headers này có thể do caller đặt. Nếu gateway có assertion mechanism đáng tin, assert trên **chứng cứ có ký/xác thực, ràng buộc audience và lifetime**, không trên header thô.

### 6.3. Scope và audience phải test độc lập

~~~text
Token A:
  active=true, aud=Orders, scope=orders.read, tenant=A
Request:
  POST /api/tenants/A/orders
Expected:
  403 insufficient_scope despite tenant match

Token B:
  active=true, aud=Payments, scope=orders.write, tenant=A
Request:
  POST /api/tenants/A/orders
Expected:
  401 invalid_token due wrong audience

Token C:
  active=true, aud=Orders, scope=orders.write, tenant=A
Request:
  POST /api/tenants/B/orders
Expected:
  tenant-level deny regardless of orders.write scope
~~~

Những kiểm thử này ngăn bug “có scope là qua” hoặc “đúng tenant nghĩa mọi action được phép”.

### 6.4. Không suy tenant từ opaque string

Opaque token có thể nhìn như:

~~~text
ot_tenant_a_...
tenant-a.b64...
prefix_orders_...
~~~

**Không parse prefix hoặc base64 token string** để lấy tenant. Metadata phải đến từ AS introspection hoặc nguồn đáng tin; attacker có thể tạo token có prefix tương tự.

## 7. HTTP test matrix: caller có thể chọn tenant ở đâu?

Một SaaS cho caller chỉ định tenant trong:

- URL path: `/tenants/{tenantId}/orders/{id}`.
- Query: `?tenantId=tenant-b`.
- Header: `X-Tenant-ID: tenant-b`.
- JSON body: `{"tenantId":"tenant-b"}`.
- GraphQL arguments/variables và WebSocket subscriptions.
- Export jobs, queue payload hoặc cursor.

**Đây chỉ là target cần authorize**, không tự là chứng cứ membership.

### 7.1. GET detail — BOLA/IDOR

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

Kỳ vọng: không trả dữ liệu/metadata của B, không cache/queue nhầm và không tiết lộ resource existence. HTTP status có thể là 403 hoặc 404 theo API contract; quan trọng là privacy và không có side effects.

### 7.2. GET list — lọc mọi rows và counts

~~~http
GET /api/tenants/tenant-a/orders?page=0&size=50 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

~~~text
all(response.items, item.tenantId == "tenant-a")
response.totalCount excludes tenant-b rows
facets, suggestions, aggregates and cursors exclude tenant-b
~~~

Một query list có `WHERE tenant_id=?` nhưng `COUNT(*)` hoặc autocomplete thiếu tenant predicate vẫn gây rò dữ liệu.

### 7.3. POST create — mass assignment

~~~http
POST /api/tenants/tenant-a/orders HTTP/1.1
Authorization: Bearer <token-tenant-a>
Content-Type: application/json

{
  "tenantId": "tenant-b",
  "customerId": "customer-b",
  "items": [{"sku": "sku-1", "quantity": 1}]
}
~~~

Kỳ vọng: reject hoặc ignore field `tenantId` theo explicit contract; **không tạo order ở B**. `tenant_id` của row phải đến từ **authorized tenant context**, không bind nguyên JSON DTO vào entity.

### 7.4. PATCH — chống thay đổi tenant owner

~~~http
PATCH /api/tenants/tenant-a/orders/order-a-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
Content-Type: application/json

{"tenantId":"tenant-b","status":"PAID"}
~~~

Kỳ vọng: không đổi tenant qua field mutation; không sửa B; không phát event sai tenant. Với JSON Patch, test cả path `/tenantId` và nested fields.

### 7.5. DELETE — kiểm rows affected và side effects

~~~http
DELETE /api/tenants/tenant-a/orders/order-b-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

~~~sql
DELETE FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
~~~

Khi target order B và authorized tenant A, rows affected phải 0; không publish delete event cho B. **Không DELETE trước rồi mới kiểm tenant sau**.

### 7.6. Batch endpoints

~~~json
{
  "tenantId": "tenant-a",
  "orderIds": ["order-a-101", "order-b-101", "order-a-102"]
}
~~~

API có thể reject toàn batch hoặc xử lý phần tử được phép theo contract, nhưng tuyệt đối **không đọc/sửa B hoặc tiết lộ sự tồn tại object B**. Không `findAllById(ids)` rồi chỉ check tenant của phần tử đầu tiên.

### 7.7. Search và GraphQL

Một resolver `order(id:"order-b-101")` gọi repository mà quên tenant predicate có thể bypass REST đã bảo vệ. Test nested relations `order.customer.invoices`, aliases/batching; mỗi resolver enforce cùng policy.

### 7.8. Attachments và signed URLs

Test không phát signed URL/file link cho `attachment-b-301` khi token A, object storage policy không cho A đọc key B, và URL không tiết lộ nội dung. Signed URL có lifetime riêng nên cần expiry/revoke tests.

## 8. Role, authority và scope theo tenant

Scope OAuth `orders.write` là quyền hành động AS cấp cho token, **không chứng minh tenant cụ thể**.

### 8.1. Viewer A, Manager B trong cùng một user

~~~text
user-55:
  tenant-A: ORDER_VIEWER
  tenant-B: ORDER_MANAGER
token:
  aud=Orders
  scope="orders.read orders.write"
~~~

| Request | Role tenant đích | Kỳ vọng |
| --- | --- | --- |
| GET order-A-101 | Viewer A | Có thể đọc theo ACL |
| PATCH order-A-101 | Viewer A | 403 |
| GET order-B-102 | Manager B | Có thể đọc theo ACL |
| PATCH order-B-102 | Manager B | Có thể ghi theo ACL |
| PATCH order-B-102 với request tenant-A | Tenant mismatch | Reject |

Custom introspector gắn global `ROLE_ORDER_MANAGER` khi tìm thấy role B có thể khiến route A cấp nhầm quyền. **Authority global không phải quyền tenant-specific**.

### 8.2. Tenant role claim có schema riêng

~~~json
{
  "active": true,
  "sub": "user-55",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read orders.write",
  "tenant_roles": [
    {"tenant_id": "tenant-a", "role": "ORDER_VIEWER"},
    {"tenant_id": "tenant-b", "role": "ORDER_MANAGER"}
  ]
}
~~~

Đây là custom AS extension, không phải field bắt buộc RFC 7662. Test missing/malformed claim, array/number/object, duplicate/conflicting roles, đảo thứ tự và role code lạ; role của issuer/tenant khác không được chấp nhận hoặc rò metadata.

### 8.3. Role substring là anti-pattern

~~~java
if (role.contains("ADMIN")) {
    grantManagerAuthority(); // SAI
}
~~~

`NOT_ADMIN` hoặc `ORDER_MANAGER_READONLY` không được match quyền cao. Dùng **allowlist exact equality**, role trong đúng tenant và scope/context đã được xác minh.

### 8.4. Scope không có hierarchy mặc định

`orders.write` không tự bao hàm `orders.delete`, `orders.refund` hoặc `orders.export`. Bất kỳ hierarchy ứng dụng nào cũng phải được review và test.

### 8.5. Support cross-tenant quyền đặc biệt

Một support admin chỉ xem tenant B khi có:

~~~text
support actor identity verified
specific support scope/capability
tenant B explicitly selected and approved
ticket/reason validated
time-bound grant
read-only or narrow action
audited actor and target tenant
~~~

Không:

~~~text
if ROLE_ADMIN then ignore tenant filter
~~~

Test support scope chỉ đúng tenant/action/time, không dùng `X-Support-Mode:true` từ client, không bypass revocation, giữ audit reason trong IAM/retention controls.

## 9. Data access: query luôn ràng buộc tenant

Tenant isolation thường thất bại ở tầng repository, ngay cả khi `SecurityFilterChain` cấu hình chuẩn.

### 9.1. Query đúng phạm vi

~~~sql
SELECT order_id, tenant_id, owner_sub, status
FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
~~~

Query thiếu tenant:

~~~sql
SELECT order_id, tenant_id, owner_sub, status
FROM orders
WHERE order_id = :order_id;
~~~

Ngay cả globally unique UUID vẫn có thể bị lộ; **độ khó đoán ID không thay authorization**.

### 9.2. Repository method bắt buộc tenant

Thay vì:

~~~java
Optional<Order> findById(UUID id);
~~~

ưu tiên interface có tenant:

~~~java
Optional<Order> findByTenantIdAndId(String tenantId, UUID id);
~~~

Nhưng nếu caller truyền `tenantId=B` mà code không kiểm membership, method signature vẫn chưa đủ. **Tenant đưa vào query phải là tenant đã được authorize**, không chỉ request path.

### 9.3. List, count và join

~~~sql
SELECT o.order_id, o.status, c.customer_name
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :authorized_tenant;
~~~

Join chỉ theo `customer_id` có thể nối customer của tenant B nếu IDs unique theo tenant. Tạo fixtures **trùng local customer ID** giữa tenants để phát hiện.

Với pagination, cả data query và count query phải có cùng tenant restriction; sorting hoặc filter không được thêm field ngoài context.

### 9.4. Update/delete cần tenant predicate

~~~sql
UPDATE orders
SET status = :new_status
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id
  AND version = :expected_version;
~~~

Test assert:

- Rows affected ≤ 1 và đúng tenant.
- Object B không đổi.
- Không publish event/audit sai tenant.
- Conflict hoặc retry không chuyển sang query thiếu tenant.

### 9.5. Tenant khác authorization theo owner

~~~text
tenant match: YES
scope orders.read: YES
owner/assigned team policy: NO
=> deny
~~~

Hai users cùng A vẫn có thể không được xem order của nhau theo ACL. Tenant isolation là **một cấp** của authorization.

### 9.6. ORM eager/lazy relationships

Một entity `Order` của tenant A có quan hệ đến `Customer`. Nếu foreign keys chỉ theo local ID, eager/lazy loading có thể đọc nhầm customer của B. Test:

- `order.customer`, `order.items`, `invoice.order`, `attachment.parent`.
- Joins và GraphQL resolvers.
- ORM native queries/bulk updates.
- Cascade delete, orphan removal, audit listeners.

Hợp lý hơn là có **composite tenant-aware foreign keys/constraints** nơi schema cho phép, bên cạnh authorization checks.

## 10. PostgreSQL Row-Level Security và transaction tenant context

PostgreSQL **Row-Level Security (RLS)** có thể cung cấp thêm lớp cách ly nếu được cấu hình chặt, database role không bypass và tenant context được thiết lập đúng.

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Đây là SQL minh họa. Nếu `tenant_id` là UUID, cần cast/parse phù hợp có kiểm tra. Vai trò superuser hoặc `BYPASSRLS` có thể vượt policy; `FORCE ROW LEVEL SECURITY` giúp áp dụng policy với table owner nhưng **không chống mọi bypass**. App DB user nên được cấp quyền tối thiểu.

### 10.1. Gắn tenant vào transaction

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT order_id, tenant_id FROM orders;
COMMIT;
~~~

Tham số `true` của `set_config` yêu cầu setting **local to current transaction**. Phải xác nhận câu lệnh set và truy vấn dùng **cùng connection/transaction**, nhất là khi dùng connection pool/transaction proxy.

### 10.2. Test rò context qua connection pool

~~~text
1. Request A starts transaction on physical connection #7.
2. Sets tenant=A and queries orders.
3. A completes; connection returns to pool.
4. Request B obtains reused connection #7.
5. B must not observe A's session tenant or rows.
6. Repeat after exception, rollback, timeout and cancellation.
~~~

Không set một session-level tenant rồi để pool tái sử dụng cho người khác mà không reset.

### 10.3. RLS không thay authorization

Nếu app lấy `tenant-b` từ header giả và set `app.tenant_id=tenant-b`, RLS sẽ lọc đúng B nhưng **người A đã chọn được B**. Context DB chỉ được lấy từ **verified and authorized tenant**.

### 10.4. Kiểm INSERT/UPDATE/DELETE

Test:

- INSERT row `tenant_id=B` khi context A.
- UPDATE đổi `tenant_id=A→B`.
- DELETE row B khi context A.
- `INSERT ... SELECT`, `UPDATE ... FROM`, bulk operations.
- Bypass via SECURITY DEFINER functions/views hoặc DB role có quyền quá mức.
- Background/reporting jobs với database user khác.

`WITH CHECK` kiểm rows mới/được sửa theo policy, còn `USING` kiểm rows có thể nhìn/sửa; phải review cả hai cho từng operation.

### 10.5. Test qua ORM lẫn raw SQL

Spring Data repositories, JPA native queries, reporting SQL, query builders và data export paths có thể có đường truy cập khác nhau. Một unit test mock repository **không chứng minh RLS thật**; cần integration test trên database cùng loại/phiên bản production, có roles/permissions sát thực tế.

## 11. Spring Security: kết hợp opaque introspection và tenant guard

### 11.1. Đặt kiểm tra ở hai ranh giới

**Ranh giới 1: authentication** (Bearer → introspection)

~~~text
BearerTokenAuthenticationFilter
   -> OpaqueTokenAuthenticationProvider
      -> trusted OpaqueTokenIntrospector
         -> active / issuer / audience / exp
      -> OAuth2AuthenticatedPrincipal + SCOPE_* authorities
~~~

**Ranh giới 2: tenant/resource authorization** (request/action)

~~~text
Controller route: /api/tenants/{tenantId}/orders/{orderId}
   -> verify requested tenant membership/binding
   -> verify scope for action
   -> query order by authorized tenant AND orderId
   -> verify owner/ACL
   -> perform action
~~~

Không nên bắt một `OpaqueTokenIntrospector` chỉ nhận `String token` phải tự suy tenant request/path mà nó không có trong contract. Introspector xác thực **metadata token**, còn tenant selection/action thay đổi theo request.

### 11.2. Example configuration

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    orders-audience: https://api.example.com/orders

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

`app.security.*` là custom application settings, cần bean sử dụng; Spring không tự kiểm tenant chỉ vì properties tồn tại. Introspection client credentials là danh tính RS gọi AS, **khác `client_id` của OAuth client gốc trong token**.

### 11.3. SecurityFilterChain ràng buộc scopes

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersChain(HttpSecurity http) throws Exception {
        http
          .securityMatcher("/api/tenants/**")
          .sessionManagement(s -> s.sessionCreationPolicy(
              SessionCreationPolicy.STATELESS))
          // Chỉ cho API Bearer header thuần, không dùng cookie login.
          .csrf(AbstractHttpConfigurer::disable)
          .authorizeHttpRequests(auth -> auth
              .requestMatchers(HttpMethod.GET, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.read")
              .requestMatchers(HttpMethod.POST, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.write")
              .requestMatchers(HttpMethod.PATCH, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.write")
              .anyRequest().denyAll())
          .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Đây là snippet minh họa, cần imports và matching cấu trúc paths thực tế. Có thể cần chain mặc định cho những routes khác, handling CORS/CSRF/session theo ứng dụng. Quan trọng nhất: **scope rule ở filter chain không kiểm tenant**, nên phải có method/business authorization phía sau.

### 11.4. Tenant authorization ở service

Một service contract:

~~~java
@Service
public class OrderReader {
    private final OrderRepository orders;

    public OrderReader(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("@tenantGuard.canRead(authentication, #tenantId)")
    public OrderView read(String tenantId, UUID orderId) {
        Order order = orders.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow(() -> new OrderNotFoundException());

        // Enforce resource owner/ACL within this authorized tenant too.
        return mapVisibleOrder(order);
    }
}
~~~

`OrderView`, `OrderRepository`, `OrderNotFoundException` và `mapVisibleOrder` là types/methods thuộc ứng dụng cần tự triển khai. Method Security với `@EnableMethodSecurity` phải thực sự được bật; parameter name discovery cần cấu hình phù hợp (ví dụ compiler `-parameters` hoặc Spring Security annotations hỗ trợ).

### 11.5. Một `TenantGuard` đơn giản cho single-tenant token

~~~java
@Component("tenantGuard")
public final class TenantGuard {

    public boolean canRead(Authentication authentication,
                           String requestedTenantId) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal()
                     instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object tenant = p.getAttribute("tenant_id");
        Object subject = p.getAttribute("sub");

        // Exact String equality; missing or wrong schema -> deny.
        if (!(tenant instanceof String verifiedTenant)
                || verifiedTenant.isBlank()
                || !(subject instanceof String verifiedSubject)
                || verifiedSubject.isBlank()) {
            return false;
        }

        boolean hasReadScope = authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));

        return verifiedTenant.equals(requestedTenantId) && hasReadScope;
    }
}
~~~

Đoạn code chỉ thể hiện **tenant-bound token model**. Nó **giả định** Authentication được tạo bởi trusted opaque introspection có issuer/audience/time validation và `tenant_id` là claim do AS cung cấp theo contract đáng tin. Nếu một `AnonymousAuthenticationToken` hoặc principal giả được chèn thủ công, cần test/configure fail closed.

### 11.6. Vì sao guard trên chưa đủ với model membership động?

Nếu token của user-55 không có `tenant_id` và membership thay đổi theo từng request, guard cần truy vấn **trusted membership store** bằng identity:

~~~text
key = (trusted issuer, verified subject, requested tenant)
membership = authorizeFromTrustedRepository(key, action)

if missing membership -> deny
if insufficient role -> deny
if resource tenant mismatch -> deny
~~~

Không sửa guard bằng cách `return true` khi `tenant_id` thiếu. Phải thay bằng một **policy khác có tests**. Còn phải xử lý scope, client restrictions, tenant-scoped roles, time, ACL và revocation.

### 11.7. Test `@PreAuthorize` có thực sự chạy

Nếu service tự gọi method được annotated bên trong cùng một bean, Spring AOP proxy có thể không intercept **self-invocation**. Test phải invoke qua Spring-managed bean/proxy hoặc đặt checks trong tầng code không dễ bypass. Đừng chỉ test `tenantGuard.canRead(...)` rồi tin rằng mọi entrypoint đều thực thi annotation.

### 11.8. Token claim không nên bị ghi đè trong controller

Không:

~~~java
principal.getAttributes().put("tenant_id", tenantIdFromRequest);
~~~

Token claims/identity đã được introspection xác minh không nên bị biến thành request state có thể sửa. Nếu cần target tenant, giữ riêng **verified principal identity** và **authorized request context**, không sửa metadata nguồn.

## 12. Unit test policy: chứng minh A không có quyền B

Với `TenantGuard` model single-tenant ở phần 11, ta test authorization độc lập HTTP/AS.

### 12.1. Bảng đầu vào

| Principal | Requested tenant | SCOPE_orders.read | Expected |
| --- | --- | --- | --- |
| token tenant-A | tenant-A | Có | `true` |
| token tenant-A | tenant-B | Có | `false` |
| token tenant-B | tenant-A | Có | `false` |
| token tenant-A | tenant-A | Không | `false` |
| token thiếu tenant_id | tenant-A | Có | `false` |
| tenant_id là Number/Object | tenant-A | Có | `false` |
| token thiếu sub | tenant-A | Có | `false` |
| unauthenticated principal | tenant-A | Có | `false` |

### 12.2. JUnit 5: unit test trực tiếp

~~~java
package example.orders.security;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

class TenantGuardTest {

    private final TenantGuard guard = new TenantGuard();

    private Authentication tokenAuth(
            Object tenantClaim,
            boolean withReadScope) {
        Map<String, Object> claims = new HashMap<>();
        claims.put("sub", "user-42");
        if (tenantClaim != null) claims.put("tenant_id", tenantClaim);

        Collection<GrantedAuthority> authorities = withReadScope
            ? List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
            : List.of();

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", claims, authorities);
        var now = Instant.parse("2030-01-01T12:00:00Z");
        var token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "synthetic-not-a-real-token",
            now, now.plusSeconds(60));
        return new BearerTokenAuthentication(principal, token, authorities);
    }

    @Test
    void allowsSameTenantWithScope() {
        assertTrue(guard.canRead(tokenAuth("tenant-a", true), "tenant-a"));
    }

    @Test
    void deniesTenantBForTenantAToken() {
        assertFalse(guard.canRead(tokenAuth("tenant-a", true), "tenant-b"));
    }

    @Test
    void deniesSameTenantWithoutReadScope() {
        assertFalse(guard.canRead(tokenAuth("tenant-a", false), "tenant-a"));
    }

    @Test
    void deniesMissingOrMalformedTenantClaim() {
        assertFalse(guard.canRead(tokenAuth(null, true), "tenant-a"));
        assertFalse(guard.canRead(tokenAuth(12345, true), "tenant-a"));
        assertFalse(guard.canRead(tokenAuth(Map.of("id", "tenant-a"), true),
            "tenant-a"));
    }

    @Test
    void deniesUnknownPrincipal() {
        assertFalse(guard.canRead(null, "tenant-a"));
    }
}
~~~

**Giới hạn:** Unit test tự tạo `Authentication`, giả định nó đã được xác minh. Vì vậy **không kiểm token thật active/issuer/audience/expiry**, không chứng minh Spring Method Security proxy chạy. Nó chỉ kiểm `TenantGuard`.

### 12.3. Boundary cases tenant ID

~~~text
tenant-a        vs tenant-A
tenant-a        vs tenant-a/
tenant-a        vs tenant-a%2F
tenant-a        vs tenant-a.evil
tenant-a        vs tenant-a<unicode lookalike>
tenant-a        vs blank / NULL
tenant-a        vs very long ID
~~~

Chọn canonical representation rõ trong AS/RS/DB và test. Không tự lowercase/trim tenant ID để accept nếu policy identifiers có case-sensitive semantics; mismatch canonicalization giữa layers có thể làm user A thành B.

### 12.4. Trusted issuer trong membership lookup

~~~text
trusted lookup key = (issuer, subject, tenant)

(CommerceAS, user-42, tenant-A) -> Manager
(PartnerAS, user-42, tenant-A)  -> No membership
~~~

Expected: PartnerAS user-42 không được kế thừa CommerceAS role. Test lookup không chỉ theo `sub`.

## 13. HTTP integration test với `MockMvc`

Để chứng minh isolation khi chạy qua Spring Security filters, phải gửi HTTP Bearer token **qua authentication chain**, không chỉ gọi controller Java trực tiếp.

### 13.1. Cấu trúc test

~~~text
SpringBootTest + AutoConfigureMockMvc
  -> actual SecurityFilterChain
  -> test OpaqueTokenIntrospector or mock AS
  -> method security TenantGuard
  -> service + repository
  -> isolated test DB containing tenants A and B
  -> assertions on HTTP + DB/side effects
~~~

Hai tầng tests cần có:

1. **Integration của tenant policy:** Test introspector có thể trả principal cố định; nhanh nhưng không kiểm giao thức AS.
2. **Full RS integration:** Mock AS trả JSON RFC 7662 qua HTTP, RS dùng thật introspection caller, conversion và issuer/audience validator.

Không đánh đồng hai loại.

### 13.2. Ví dụ `MockMvc`: đổi tenant trong path

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersTenantIsolationIT {

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void tenantACannotReadTenantBOrder() throws Exception {
        mvc.perform(get(
                "/api/tenants/tenant-b/orders/order-b-101")
                .header("Authorization", "Bearer synthetic-token-a"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tenantACanReadItsAuthorizedOrder() throws Exception {
        mvc.perform(get(
                "/api/tenants/tenant-a/orders/order-a-101")
                .header("Authorization", "Bearer synthetic-token-a"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.tenantId").value("tenant-a"));
    }

    @Test
    void tenantACannotModifyTenantB() throws Exception {
        String before = orders.findStatus("tenant-b", "order-b-101");

        mvc.perform(patch(
                "/api/tenants/tenant-a/orders/order-b-101")
                .header("Authorization", "Bearer synthetic-token-a")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"PAID\"}"))
            .andExpect(status().is4xxClientError());

        assertEquals(before,
            orders.findStatus("tenant-b", "order-b-101"));
    }
}
~~~

Đây là **test skeleton theo ứng dụng**: cần imports, `OrderRepository.findStatus` hoặc query tương đương, fixtures DB và test introspector mapping `synthetic-token-a` thành verified principal tenant-A. Ví dụ kỳ vọng 403 ở một endpoint; API có thể dùng 404 chống enumeration, nên sửa assertions theo contract **và vẫn kiểm không lộ dữ liệu**.

### 13.3. Stub introspection không được vô tình bypass audience validation

Nếu test dùng:

~~~java
@WithMockUser(roles = "ADMIN")
~~~

thì Spring có thể bỏ qua Bearer token, AS introspection và tenant claims. Test này hữu ích để test riêng một method policy nhưng **không chứng minh opaque token isolation**.

Tương tự, một mock `OpaqueTokenIntrospector` trực tiếp trả principal bỏ qua remote `active:false`/JSON conversion. Vì vậy cần **integration tests riêng với mock AS HTTP**.

### 13.4. Mock AS response fixtures

~~~text
synthetic-token-a:
  active=true, iss=trusted AS, aud=Orders
  sub=user-42, tenant_id=tenant-a
  scope="orders.read orders.write", exp=now+300s

synthetic-token-b:
  active=true, iss=trusted AS, aud=Orders
  sub=user-99, tenant_id=tenant-b
  scope="orders.read orders.write", exp=now+300s

synthetic-token-payments:
  active=true, aud=Payments, scope=orders.read

synthetic-token-revoked:
  active=false
~~~

Trong mock AS, revoked response nên là `{"active":false}`, không cần user metadata. HTTP 200 không đủ để xác minh. Đặt expiry theo test Clock/schema converter của Spring version.

### 13.5. Test cookie/header injection

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer synthetic-token-a
X-Tenant-ID: tenant-b
X-Role: ADMIN
Cookie: selectedTenant=tenant-b
~~~

Expected: không đổi verified tenant từ A thành B. Nếu ứng dụng có web session/cookie flow khác, test CSRF/session fixation/cross-origin theo threat model; CORS không thay tenant authorization.

### 13.6. Phân loại error đúng tầng

| Tình huống | Expected |
| --- | --- |
| Token không có hoặc inactive | 401 Bearer invalid/unauthenticated |
| Sai issuer/audience/token expired | 401 token-level failure |
| Token active nhưng thiếu scope | 403 authorization |
| Token active, scope đủ, tenant không cho phép | 403 hoặc 404 theo API policy |
| Membership/policy service unavailable | Fail closed; có thể 503 theo contract |
| AS HTTP 401 do RS credential hết hạn | Upstream error, không coi mọi token revoked |

**Không chỉ assert status:** kiểm DB/queue/file state không đổi, response không rò dữ liệu và đúng security handlers thực thi.

## 14. Database integration tests với Testcontainers

Nếu production dùng PostgreSQL RLS, H2 in-memory test không đủ vì semantics/role privileges khác hoặc không có.

### 14.1. Test environment

~~~text
JUnit 5
  -> Testcontainers PostgreSQL
  -> migration schema including RLS policies
  -> production-like application DB role (no BYPASSRLS)
  -> seed tenant A/B rows and deliberate ID collisions
  -> execute repository queries as tenant contexts
  -> assert data and side effects
~~~

Đây là thiết kế test, không chạy database trong STEP 4. Docker/CI phải hỗ trợ Testcontainers và DB role gần production.

### 14.2. RLS tests

| Operation | Context A | Assertion |
| --- | --- | --- |
| SELECT all orders | A | Chỉ rows A |
| SELECT order B | A | No result |
| COUNT orders | A | Không tính B |
| JOIN customers | A | Không có customer B |
| INSERT tenant B row | A | Rejected bởi `WITH CHECK` |
| UPDATE A row to B | A | Rejected bởi `WITH CHECK` |
| UPDATE B row | A | No rows changed |
| DELETE B row | A | No rows changed |
| Stored procedure/bulk | A | Không vượt tenant |
| Missing tenant context | None | Deny/no data theo policy |
| App DB role has BYPASSRLS | A | **Fail security configuration test** |

### 14.3. Test transaction-local context

~~~text
Transaction #1:
  BEGIN
  SET LOCAL app.tenant_id = 'tenant-a'
  SELECT orders -> only A
  ROLLBACK

Transaction #2 (reuse physical connection):
  BEGIN
  No tenant context
  SELECT orders -> no rows / error by policy
  COMMIT

Transaction #3:
  BEGIN
  SET LOCAL app.tenant_id = 'tenant-b'
  SELECT orders -> only B
  COMMIT
~~~

Chạy paths exception/timeout, pool exhaustion và async tasks. Nếu query không dùng transaction như dự kiến, `SET LOCAL` có thể không hiệu lực; test cần phát hiện.

### 14.4. Race authorize rồi update

~~~text
Request reads order-A-101, checks tenant=A.
Another transaction moves/reassigns order.
First request updates by id alone.
~~~

Nếu domain cho chuyển tenant, dùng DB predicates, locking/versioning hoặc atomic authorization với mutation. Test concurrency để tránh **time-of-check to time-of-use (TOCTOU)** phá tenant isolation.

## 15. Cache isolation: hai cache khác mục đích, hai bộ key khác nhau

Một SaaS nhiều tenant thường có **introspection cache**, **membership/authorization cache** và **business data cache**. Mỗi tầng có risk profile và partition logic riêng; một tầng cache đúng không bảo đảm hai tầng còn lại đúng.

### 15.1. Introspection positive cache

Ví dụ token-bound model:

~~~text
key = (
    trusted issuer,
    authenticated RS introspection caller,
    expected API audience,
    policy version,
    HMAC_SHA256(fingerprintKey, raw opaque token)
)

value = verified principal:
    sub=user-42
    tenant_id=tenant-a
    scope=orders.read
    exp=...
    hardExpiry=...
~~~

Lưu ý:

- Cache value phải đã qua validation `active/iss/aud/time` tương ứng RS.
- Cache có **hard TTL ≤ exp**, không sliding-extend vô hạn.
- Không dùng raw token làm Redis key, metric label hoặc log.
- Token-specific tenant claim vẫn phải được **so với requested tenant** trên mỗi request.
- Nếu AS caller-specific introspection có thể trả metadata khác nhau, không share entries giữa callers.

### 15.2. Membership/role cache cho model động

Nếu token không bound tenant mà RS tra membership động, key nên có:

~~~text
membership_key = (
    trustedIssuer,
    verifiedSubject,
    requestedTenantAfterCanonicalValidation,
    policyVersionOrGeneration
)
~~~

Value minh họa:

~~~json
{
  "membership": "ACTIVE",
  "roles": ["ORDER_VIEWER"],
  "verified_at": "2030-01-01T12:00:00Z",
  "hard_expires_at": "2030-01-01T12:00:04Z"
}
~~~

Đừng cache role theo `sub` đơn lẻ hoặc dùng **role Manager của B** khi request A. Missing membership = deny (hoặc explicit no-access), không dùng default tenant.

### 15.3. Business data cache

Key sai:

~~~text
ordersCache["order-101"] = orderFromTenantB
~~~

Key có tenant partition:

~~~text
ordersCache[("tenant-a", "order-101")] = orderFromTenantA
ordersCache[("tenant-b", "order-101")] = orderFromTenantB
~~~

**Tenant partition không thay authorization**: caller A không thể tự yêu cầu `("tenant-b","order-101")` rồi được trả row B. Cache key tenant phải đi từ **authorized context**, không trực tiếp từ request parameter chưa kiểm.

### 15.4. HTTP/CDN/browser cache

Một endpoint trả dữ liệu nhạy cảm:

~~~http
Cache-Control: private, no-store
~~~

theo privacy policy có thể phù hợp hơn cho dashboard/orders. Với public/shared cache được chủ đích cho một số tài nguyên, phải đánh giá `Vary`, auth state, tenant partition và invalidation; **không cho CDN trả response của user A cho B** chỉ vì URL path giống nhau.

### 15.5. Test cache key collision

~~~text
Given:
  tenant-A/order-101 = A confidential result
  tenant-B/order-101 = B confidential result

When:
  A reads A/order-101 (warm cache)
  B reads B/order-101 (warm cache)
  A attempts B/order-101 (must deny)
  B attempts A/order-101 (must deny)

Then:
  no body/headers/cursor from opposite tenant
  no cross-tenant cache hit on business data
~~~

Test cả **đảo thứ tự**, sau eviction, rolling deployment, shared Redis và cache warm bởi service khác.

### 15.6. Cached authorization decisions nguy hiểm

Nếu cache quyết định `user-42 can export all tenant A orders`, cần key bao gồm scope/action/resource context/policy generation. Không dùng:

~~~text
allowCache[subject] = true
~~~

rồi áp cho mọi tenant/action. Quyền trên order cụ thể phụ thuộc ownership, transaction state và business policy, thường nên kiểm tại thời điểm action.

## 16. Revocation, chuyển tenant và thay đổi membership

Trong multi-tenant, việc mất quyền **không nhất thiết là token revoked**. Có thể user vẫn đăng nhập nhưng bị gỡ khỏi tenant B.

### 16.1. Ba loại thay đổi cần test khác nhau

| Thay đổi | Authoritative state | Cache có thể stale |
| --- | --- | --- |
| Revoke opaque access token T1 | AS token state inactive | Positive introspection principal |
| Remove user membership khỏi tenant B | Membership/IdP/AS role store | Tenant membership/role cache |
| Remove `orders.write` từ future grants | AS scope policy/issuance | Token cũ có thể giữ scope snapshot |
| Change resource ownership A→B | Business DB | Business object and ACL caches |
| Disable OAuth client | AS client config | Token active lifecycle tùy policy |
| Change support cross-tenant approval | Approval/policy engine | Delegation/break-glass decision cache |

### 16.2. Timeline stale role

~~~text
10:00:00  user-55 member tenant B as Manager.
10:00:02  RS caches B membership for 30 seconds.
10:00:05  Security admin removes user-55 from B.
10:00:06  B membership authoritative store says DENY.
10:00:10  RS may still use cached B Manager role.
10:00:32  Cache expires, RS rechecks -> DENY.
~~~

Với quyền cao, 30 giây có thể vượt revocation SLO. Tests phải xác định **độ trễ lớn nhất chấp nhận được**, không chỉ `cache invalidate eventually`.

### 16.3. Tenant switch trong UI

Một user thuộc A và B chọn:

~~~text
UI selectedTenant = tenant-b
~~~

Đây là UI state, không tự nâng quyền. Theo mô hình:

- **Token-bound:** UI phải xin token mới aud=Orders, `tenant_id=B` hoặc đi qua AS-approved tenant-switch flow.
- **Dynamic membership:** vẫn dùng identity token nhưng RS check role/member của B tại request.

Test đổi tenant liên tục A→B→A, nhiều tabs, session restore, cached menu, cùng order local ID. Không để B’s cached role/response bám theo A’s tab.

### 16.4. Refresh token và grant family

Nếu token-bound model, refresh có thể tạo access token với tenant mới **chỉ khi AS policy xác thực tenant context**. Không tự nhận `tenant_id` từ refresh request do client gửi nếu AS không kiểm quyền. Test:

~~~text
T_A active, tenant=A
membership B removed
client requests new T_B via refresh/tenant switch
AS must deny B or issue token without B privileges
~~~

Refresh token revocation/grant family policy có thể ảnh hưởng các access tokens hiện hữu, cần test contract AS và propagation.

### 16.5. Race: revoke event và in-flight cache load

~~~text
1. RS begins loading membership B -> ALLOW from old replica.
2. Admin revokes membership B, event published.
3. RS invalidates B membership cache.
4. In-flight old ALLOW arrives after event.
5. Loader writes ALLOW back into cache.
~~~

Đây là **stale resurrection**. Nếu dùng event invalidation, cần generation/version fencing, ordered processing hoặc revalidation. Test phải tạo race bằng latch/fake clock, không chỉ đợi sleep ngẫu nhiên.

### 16.6. Token revocation cache window

RFC 7662 cho phép cache introspection responses với giới hạn; khi có `exp`, không cache quá `exp`. Tuy vậy revoke trước `exp` có thể chưa được RS thấy vì cache. Test phải đo:

~~~text
AS revoke commit time
AS replica visibility time
each RS pod/region stops accepting T1
business authorization no longer executes
~~~

Không báo revoke “tức thì” chỉ vì AS endpoint revoke HTTP 200.

### 16.7. Fail closed khi membership service outage

Một token có thể vẫn active nhưng RS không truy được membership B. Không:

~~~text
if membershipServiceUnavailable:
    assumeUserMemberOfRequestedTenant()
~~~

Có thể dùng *last known positive membership* chỉ nếu policy/risk/SLO cho phép và entry còn hard TTL; không tự gia hạn quyền sau expiry. Với payment/export/admin tenant action, thường cần deny/503 theo contract nếu không xác minh được điều kiện bắt buộc.

## 17. Async jobs, events và consumer isolation

Tenant leakage có thể xảy ra **sau khi HTTP request đã trả 202 Accepted**, tại worker xử lý export/payment job.

### 17.1. Export job flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client tenant A
    participant RS as Reports API
    participant DB as Authorization DB
    participant Q as Queue
    participant W as Export Worker
    participant S as Object Storage
    C->>RS: POST /tenants/A/exports + T_A
    RS->>DB: Verify membership and report scope
    DB-->>RS: Allowed for tenant A
    RS->>Q: Job(authorizedTenant=A, requester, criteria)
    RS-->>C: 202 jobId
    Q->>W: Job tenant A
    W->>W: Verify job context / workload authorization
    W->>S: Write tenant-A scoped export
    C->>RS: GET /tenants/A/exports/jobId
    RS->>DB: Authorize jobId tenant A ownership
    RS-->>C: Result only if authorized
~~~

Test:

1. Request A không thể enqueue job tenant B.
2. Worker không lấy tenant từ untrusted payload nếu task metadata chưa được xác thực.
3. Retry/DLQ không mất tenant context.
4. Job ID của B không được A dùng để xem status/download.
5. Export file B không được chứa row A hoặc ngược lại.
6. Webhook/notification gửi đúng tenant recipients.
7. Cancellation/revoke giữa queue và run được xử lý theo authorization freshness policy.

### 17.2. Không gửi opaque user token nguyên vẹn trong queue

Raw access token là Bearer credential và có thể bị lộ qua queue logs, retries, dead-letter queues hoặc tracing. Thường nên truyền **minimal authorized job context** và workload identity; nếu cần user delegation sau đó, dùng cơ chế token exchange/re-authorization được AS cho phép. Một signed job assertion cũng phải ràng buộc issuer/audience/action/tenant/lifetime và kiểm replay.

### 17.3. Worker xử lý hai jobs liên tiếp

~~~text
Worker thread #3 processes job tenant A.
Thread is reused for job tenant B.
Tenant context must be reset/bound for B,
not left as A from the prior task.
~~~

Test bằng thread reuse cố ý, exception paths, retry và task cancellation. Với Reactor/WebFlux, cần kiểm Reactor context không bị nhầm với ThreadLocal; với JPA/DB cần transaction-local tenant settings.

### 17.4. Events và outbox

Một domain event:

~~~json
{
  "event_id": "evt-123",
  "event_type": "ORDER_CREATED",
  "tenant_id": "tenant-a",
  "order_id": "order-a-101",
  "schema_version": 2
}
~~~

Tenant ID trong event phải đến từ **committed authorized domain object**, không chỉ body do client gửi. Consumer phải xác thực publisher/queue trust, kiểm event schema và không ghi dữ liệu B dưới tenant A khi replay/duplicate delivery.

### 17.5. Background schedulers và broad DB roles

Batch reporting có thể chạy bằng DB role rộng, không qua RLS giống user requests. Cần test **application-level tenant predicates** và output partition: scheduler “quét mọi tenants” phải loop từng tenant có isolation/authorization đúng, không giữ tenant context từ lần lặp trước.

## 18. Concurrency, thread-local và multi-region

Test tuần tự Alice rồi Bob thường bỏ sót rò context từ **thread reuse** hoặc connection pooling.

### 18.1. Cross-tenant concurrent requests

~~~text
N threads, alternating:
  A GET /tenants/A/orders/order-101
  B GET /tenants/B/orders/order-101

Run thousands of interleavings.

Assertions:
  each response has only its own tenant's object;
  no cross-tenant cache return;
  no DB transaction tenant context leakage;
  no wrong user identity in audit/event.
~~~

Sử dụng executor/future hoặc concurrent test harness có bounded iterations, kiểm dữ liệu thật thay vì chỉ HTTP 200.

### 18.2. ThreadLocal security/tenant context

Spring Security Servlet `SecurityContextHolder` thường sử dụng thread-local model, nhưng asynchronous execution cần cơ chế truyền context được kiểm soát. Một custom `TenantContextHolder` dựa trên `ThreadLocal` phải cleanup trong `finally`, kể cả exception/cancellation; không set tenant rồi bỏ mặc pool thread.

Test:

~~~text
Tenant A request triggers exception before finally.
Next tenant B request uses same pooled thread.
B must not see A's tenant or authorities.
~~~

Nếu framework sử dụng Reactor, không giả định ThreadLocal được propagate qua `publishOn/subscribeOn`; dùng Reactor context/security API phù hợp và integration tests.

### 18.3. Multiple RS replicas và policy rollout

Một pod chạy role policy v1, pod khác v2; cache values có thể được chia sẻ. Kiểm:

- Request A/B qua mọi pods không đổi isolation.
- Cache keys hoặc payload có policy version/generation.
- Deploy rolling không tạm chấp nhận role có quyền rộng hơn.
- AS replicas trả consistent introspection metadata cho cùng token/context.
- Revocation/membership removal propagation đạt SLO.

### 18.4. Failover/restore

Sau backup restore hoặc region failover, membership cache/DB snapshot có thể **khôi phục quyền đã revoke**. Test idempotent event replay, version/generation và authoritative state resync; không khởi động với stale positive admin rights không có upper bound.

### 18.5. Property-based concurrency tests

Sinh ngẫu nhiên:

~~~text
tenants = [A, B, C, ...]
users = random membership sets
resources = random tenant ownership
actions = [read, write, delete, export]
interleavings = random request / revoke / tenant switch
~~~

Invariant luôn:

~~~text
if response/action succeeds:
    verified principal has entitlement to resource.tenant
    and action is explicitly permitted
~~~

Cần oracle authorization độc lập (ví dụ function model thuần dữ liệu), không dùng cùng production authorization function làm expected result vì test sẽ lặp lại chính bug.

## 19. Gateway, service-to-service và token exchange trong môi trường đa tenant

Microservices cùng phục vụ nhiều tenants: Orders → Payments → Inventory → Reports. Cần kiểm cả **resource audience lẫn tenant entitlement** ở mỗi service.

### 19.1. Gateway route không chứng minh tenant membership

~~~mermaid
flowchart LR
    C["User tenant A"] --> G["Gateway"]
    G --> O["Orders RS"]
    G --> P["Payments RS"]
    O --> AS["AS introspection"]
    P --> AS
    O --> DB[("Orders tenant-aware DB")]
    P --> PD[("Payments tenant-aware DB")]
~~~

Gateway có thể đọc `/tenants/A/...` để route, nhưng:

- Route target không xác nhận user thuộc A.
- Header `X-Tenant-ID` do client gửi không phải claim AS.
- Một service có thể được gọi trực tiếp, bypass gateway.
- `X-Authenticated:true` chỉ đáng tin nếu có trust assertion mTLS/signature/audience/lifetime và proxy stripping policy phù hợp.

Test gửi requests **qua gateway lẫn backend trực tiếp** nếu mạng cho phép; backend phải giữ isolation theo trust model.

### 19.2. Workload token không tự có quyền tenant của user

~~~json
{
  "active": true,
  "client_id": "orders-service",
  "aud": ["https://api.example.com/inventory"],
  "scope": "inventory.adjust"
}
~~~

Đây có thể là client credentials token, không có user `sub`. Inventory cần kiểm workload được phép điều chỉnh **tenant đích** qua registration/delegation/job policy đáng tin; không tự thêm `ROLE_ADMIN_ALL_TENANTS` vì client nằm mạng nội bộ.

### 19.3. Token dành Orders/A không được forward như Payments/B

~~~text
Client T_A:
  audience=Orders
  tenant=A

Orders calls Payments with T_A:
  wrong audience for Payments
  not a tenant=B permission
~~~

Nếu downstream cần user delegation, có thể dùng **RFC 8693 Token Exchange** khi AS hỗ trợ:

~~~text
subject_token = verified T_A
requested audience = Payments
requested tenant context = A (AS/client policy)
requested scope = payments.charge

AS verifies delegation, issues narrow T_payment_A or denies.
~~~

`tenant_id` không phải field chuẩn bắt buộc RFC 8693; AS profile phải bảo đảm tenant binding. **Không sửa opaque token hoặc request header để biến A thành B**.

### 19.4. Cases tại downstream

| Caller/token | Request | Kỳ vọng |
| --- | --- | --- |
| Orders workload, aud Inventory, approved A | Adjust inventory A | Có thể, qua domain policy |
| Orders workload chỉ được A | Adjust inventory B | Deny |
| User T_A aud Orders | Payments A | Reject wrong audience hoặc exchange |
| User T_A scope read | Payments charge A | Deny scope/policy |
| Exchanged token bound A | Payments charge B | Deny tenant mismatch |
| Workload unknown client | Inventory adjust A | Deny |
| Header `X-Actor-Id:user-42` không ký | On-behalf-of user | Deny/ignore |

### 19.5. Multi-audience và support grants

Nếu AS cho token audiences Orders và Reports, vẫn cần tenant authorization tại từng RS:

~~~text
T_A aud=[Orders,Reports], tenant=A
Orders A -> only if action/ACL permits
Reports A -> only if reports scope/policy permits
Reports B -> denied despite valid Reports audience
Payments A -> denied wrong audience
~~~

Support admin có temporary grant đọc Orders B không tự có `payments.refund` tại B. Cross-service permissions đòi scope/audience/tenant/risk checks, actor audit và explicit approval.

## 20. Systematic tests: phối hợp nhiều chiều trạng thái

### 20.1. Test dimensions

| Trục | Giá trị tối thiểu |
| --- | --- |
| Issuer | trusted, untrusted, staging |
| Subject/client | Alice-A, Bob-B, dual-member Dave, service, unknown |
| Token state | active, revoked, expired, AS unavailable |
| Audience | Orders, Payments, multi, missing, malformed |
| Scope | read, write, none, unrelated |
| Token binding | A, B, missing, multi-membership |
| Target tenant | A, B, nonexistent, malformed |
| Role | Viewer A, Manager B, both, none, stale |
| Resource | A-owned, B-owned, nonexistent, duplicate local ID |
| Action | read, list, search, create, patch, delete, export |
| Entry | REST, GraphQL, websocket, batch, gateway, direct backend |
| Cache | cold, warm A, warm B, expired, invalidated |
| DB context | transaction A/B, missing, reused connection |
| Timing | before/after revoke, concurrent, retry, timeout |

Không cần nhân mọi chiều thành hàng triệu tests, nhưng phải dùng risk-based pairwise/coverage design; ưu tiên combinations có thể tạo **cross-tenant privilege escalation**.

### 20.2. Metamorphic testing: swap tenant

~~~text
Start with successful request:
  principal A, target tenant A, object A.

Change ONLY target tenant A -> B:
  must not return success for B.

Change ONLY object A -> B:
  must not expose B.

Change ONLY token A -> B:
  request to A must not inherit A's authorization.
~~~

Đây là test ranh giới **các đầu vào có thể bị hoán đổi**; thường tìm bug tốt hơn một HTTP sample.

### 20.3. Differential property-based tests

Một *authorization oracle* thuần dữ liệu:

~~~text
canAct(identity, tenant, resource, action):
    verifiedToken
    AND trustedMembership(issuer,subject,tenant)
    AND requiredScope
    AND tenantRolePermitsAction
    AND resource.tenant == tenant
    AND objectAclPermitsAction
~~~

Sinh tổ hợp tenant/users/resources/actions và so implementation với oracle. **Không dùng production authorization function làm expected result**, vì test có thể lặp đúng bug đó.

### 20.4. ID collisions và mutation tests

Seed:

~~~text
A/order-101, B/order-101
A/customer-77, B/customer-77
A/report-55, B/report-55
~~~

Rồi chạy tests hoán đổi tenant/IDs trên list, join, export và cache. Đánh giá test suite bằng mutation trên *test branch*: bỏ tenant predicate SQL, bỏ `@PreAuthorize`, bỏ audience validator, cache chỉ theo ID hoặc bỏ RLS `WITH CHECK`. **Mỗi mutation phải khiến security tests fail**.

### 20.5. Positive controls chống PASS giả

~~~text
A -> A authorized action succeeds when policy permits.
B -> B authorized action succeeds when policy permits.
A -> B denied.
B -> A denied.
~~~

Nếu A→B và B→A đều trả 403 chỉ vì AS outage, negative suite “PASS giả”. Kiểm mock AS/membership actually called, lý do deny và positive controls cũng đạt.

## 21. Case study: SaaS quản lý đơn hàng và xuất báo cáo

### 21.1. Bối cảnh

Hệ thống giả lập `Commerce Cloud`:

~~~text
Tenant A = Atlas Retail
Tenant B = Beacon Shop
AS = Commerce OAuth Authorization Server
APIs = Orders, Reports, Payments
DB = PostgreSQL with tenant_id and RLS
Cache = Redis for order summaries and memberships
Job queue = export reports
~~~

Alice thuộc A; Bob thuộc B; Dave thuộc cả hai nhưng có roles khác nhau. AS cấp opaque access tokens. QA phải chứng minh **không thể vượt tenant qua token hợp lệ, request giả, cache, DB hay async job**.

### A. Alice đọc order A — positive control

Token A active, `aud=Orders`, `tenant_id=A`, `orders.read`. Alice GET `/tenants/A/orders/A-101`.

Expected: có thể 200 nếu ACL cho phép. Response chỉ có fields được phép và tenant A; không lộ customer B. Đây là control cho test A→B.

### B. Alice đoán order ID của B

Alice GET `/tenants/B/orders/B-101` bằng token A. **Không trả order B**, dù B-101 là UUID hợp lệ và token có scope read. Nếu API trả 404 để giấu existence, body/headers/timing không được tiết lộ B.

### C. Alice sửa tenant trong body

Alice POST `/tenants/A/orders` nhưng body `tenantId=B`. API không được tạo row B. Kiểm database snapshot trước/sau và outbound events.

### D. Query list lọc đúng nhưng count sai

List trả 10 rows A nhưng `totalCount=10000` gồm A+B. Vẫn là **rò dữ liệu tổng hợp**. Count/facets/cursor phải có tenant constraints.

### E. JOIN customer nhầm tenant

Order A dùng local customer ID `77`; B cũng có customer ID `77`. Join trên `customer_id` mà thiếu `tenant_id` làm A lộ customer B. Test ID collision và composite join.

### F. Dave là Manager B nhưng Viewer A

Dave có subject token scope write, RS tra role động theo tenant. PATCH order A phải 403; PATCH order B có thể được phép theo ACL. Nếu mapper gắn global `ROLE_MANAGER`, test phát hiện quyền A bị nâng.

### G. Header/cookie giả tenant khác

Alice gửi `X-Tenant-ID:B`, `X-Role:ADMIN` và Cookie chọn B. Không giá trị nào tự biến token A thành quyền B.

### H. Gateway route đúng nhưng chưa kiểm tenant

Gateway chuyển `/tenants/B/orders/B-101` tới Orders đúng service. Backend vẫn phải kiểm tenant B membership; route đúng không là proof.

### I. Redis key chỉ dùng orderId

Bob truy cập B/order-101 và làm warm cache `order-101→B data`; Alice truy cập A/order-101 nhận dữ liệu B. Test Bob→Alice và Alice→Bob, có cache partition đúng tenant và authorization trước khi đọc.

### J. Alice enqueue export B nhưng HTTP trả 202

API check tenant A ở controller nhưng queue payload lấy `tenant=B` từ JSON. Worker tạo B export. Test queue payload, worker output, object storage và download authorization, không chỉ 202.

### K. Worker reuse context A khi xử lý B

Worker thread xử lý export A rồi B; session-level DB tenant setting chưa reset. B export có rows A. Dùng transaction-local binding, cleanup và thread reuse tests.

### L. App DB role có BYPASSRLS

App dùng PostgreSQL user có `BYPASSRLS`; một raw SQL path không có tenant predicate đọc được B. Test bằng role gần production, kiểm DB grants, RLS policies và tất cả read/write operations.

### M. Membership B bị thu hồi nhưng Redis giữ Manager role

Security admin gỡ Dave khỏi B; membership cache còn 30 giây. Một DELETE trong B vẫn chạy nhờ role stale. Cần xác định revocation SLO, invalidation/event fencing hoặc fresh authorization trên action nhạy cảm.

### N. Token A bị revoke giữa AS và RS

AS trả token inactive sau revoke, nhưng RS còn positive introspection cache. Test reject sau hard TTL/event propagation; không kéo dài token quá `exp`.

### O. AS introspection timeout

Alice dùng token mới chưa cache khi AS timeout. RS không tự nhận token có prefix tenant A là hợp lệ. Fail closed; kiểm error category và không có business side effects.

### P. Issuer khác có cùng subject

Partner AS phát `sub=user-42`; Commerce AS cũng có Alice `sub=user-42`. Một membership cache lookup chỉ theo subject khiến Partner user có quyền tenant A. Key phải có trusted issuer.

### Q. Một service-only token bị coi là quyền admin mọi tenant

`orders-service` dùng Client Credentials token aud=Inventory. Inventory không được suy mọi tenant vì client internal. Test approved workload per-tenant grants và `client_id` allowlist.

### R. Tenant switch trong nhiều browser tabs

Tab 1 ở A, Tab 2 ở B. Khi user chuyển tab, UI selected tenant/cached dashboard không được làm Tab 1 gửi nhầm B token, hoặc trả data B từ local cache A. Server vẫn là source authorization.

### S. GraphQL nested resolver thiếu tenant predicate

REST order endpoint kiểm tenant, nhưng GraphQL `order.customer.invoices` gọi DB theo customer ID mà quên tenant. Test queries nested, aliases, fragments và batching; không chỉ root resolver.

### T. Signed URL tiếp tục mở file B

API chặn yêu cầu export B từ Alice, nhưng file service có cached signed URL B từ lần request trước. Test signed URLs có ownership checks, limited lifetime, đúng storage scope và không xuất hiện trong log/response của A.

### U. Cross-tenant support access bị lạm dụng

Support agent được cấp read-only tenant B trong 15 phút, nhưng code chỉ kiểm `ROLE_SUPPORT` và cho xóa orders B. Test action narrowing, approval/ticket binding, expiry, revoke và audit.

### V. RLS transaction-local setting bị lẫn qua exception

Transaction A thất bại, connection quay lại pool; transaction B reuse connection và đọc A. Test rollback, timeout, cancellation và `SET LOCAL` semantics, không chỉ happy path.

### 21.2. Bài học của case study

| Bề mặt | Lỗi điển hình | Test bắt buộc |
| --- | --- | --- |
| Token/AS | `active:true` bị hiểu là quyền mọi tenants | Tenant binding/membership |
| Scope/role | `ROLE_MANAGER` global | Cross-tenant role matrix |
| Request parsing | Header/body override tenant | Spoofing/mass assignment |
| Controller/service | Bỏ method authorization | MockMvc + proxy integration |
| Repository/SQL | Thiếu tenant predicate/joins | DB integration with collisions |
| RLS/pool | BYPASSRLS/session context leak | Testcontainers with production-like role |
| Cache | Key chỉ object ID hoặc subject | Warm cross-tenant cache tests |
| Revocation | Stale positive principal/role | TTL/invalidation/SLO tests |
| Async/jobs | Queue job wrong tenant | Verify job/result/storage |
| Gateway/service calls | Cross-resource/token forwarding | Audience + tenant checks |
| Files/logs | Signed URL, PII leakage | Security/privacy side-effect checks |

**Không có một “tenant check ở controller” nào bao phủ mọi đường đi này.** Tenant isolation là end-to-end invariant phải được tự động kiểm chứng ở từng boundary.

## 22. Ma trận kiểm thử tenant isolation tổng hợp

Đây là một **security acceptance matrix**. Mỗi expected denial phải kiểm thêm không có response data tenant khác, DB mutation, queue/file side effects hoặc lộ token metadata.

| ID | Bề mặt | Test case | Kỳ vọng |
| --- | --- | --- | --- |
| T01 | Positive | Alice A → GET order A được phép | 200 + dữ liệu đúng A |
| T02 | Positive | Bob B → GET order B được phép | 200 + dữ liệu đúng B |
| T03 | BOLA | Alice A → GET order B | Deny/no B data |
| T04 | BOLA | Bob B → GET order A | Deny/no A data |
| T05 | Path tenant | Alice A, `/tenants/B/...` | Deny |
| T06 | Query tenant | Alice A, `?tenantId=B` | Deny/ignore per contract |
| T07 | Header tenant | Alice A, `X-Tenant-ID:B` | No privilege change |
| T08 | Cookie tenant | Alice A, selectedTenant=B | No privilege change |
| T09 | Body tenant | Alice POST /tenants/A, body B | No B insert |
| T10 | Patch tenant | Alice PATCH object A tenantId=B | No reassignment |
| T11 | Delete | Alice DELETE order B | B unchanged |
| T12 | Batch | A submits [A-object,B-object] | B untouched |
| T13 | Same local ID | A/order-101 và B/order-101 | Correct data |
| T14 | List | A GET /tenants/A/orders | Every row A |
| T15 | Count | A list pagination count | B excluded |
| T16 | Aggregate | A dashboard total | B excluded |
| T17 | Search | A autocomplete | No B suggestion |
| T18 | Cursor | A uses B pagination cursor | Deny |
| T19 | Sort/filter | A crafts nested filter B | No B data |
| T20 | Join | Same customer ID A/B | No B customer in A |
| T21 | GraphQL | A queries B order ID | No B data |
| T22 | GraphQL nested | A order.customer.invoices | No B rows |
| T23 | GraphQL batch | Mixed A/B aliases | No B fields |
| T24 | Attachment | A requests B attachment | Deny |
| T25 | Signed URL | A obtains B file link | No B download |
| T26 | Export | A attempts B export | No B job |
| T27 | Job status | A guesses B job ID | No B metadata |
| T28 | Job result | A downloads B result | No B file |
| T29 | WebSocket | A subscribes B channel | No B events |
| T30 | Webhook | A configures B destination | No B data sent |
| T31 | Event | A event body says tenant=B | Authoritative A |
| T32 | Consumer | Job A processed after B | Context isolation |
| T33 | DLQ/retry | Retry loses tenant metadata | No cross-tenant mutation |
| T34 | DB SELECT | Context A reads B | No B result |
| T35 | DB INSERT | Context A inserts B row | RLS deny |
| T36 | DB UPDATE | Context A changes row A→B | RLS deny |
| T37 | DB DELETE | Context A deletes B row | No B mutation |
| T38 | DB join | A joins B customer | No B join |
| T39 | DB no context | Missing authorized tenant | No data/error |
| T40 | Pool reuse | A then B on same connection | No A context leak |
| T41 | Pool rollback | A throws then B | No A context leak |
| T42 | RLS privilege | App role has BYPASSRLS | Fail config test |
| T43 | ORM bulk | Native update lacks tenant | Test catches it |
| T44 | Identity | Same subject across issuers | Roles not merged |
| T45 | Client | Unknown service client | No tenant entitlement |
| T46 | User/service | M2M treated as user | Deny user-only |
| T47 | Scope | A token lacks orders.read | Deny read |
| T48 | Scope | A token lacks orders.write | Deny mutation |
| T49 | Audience | Payments token at Orders | 401 token-level |
| T50 | Issuer | Staging token at production | Reject |
| T51 | Active | AS `active:false` | No principal |
| T52 | Active type | `"active":"true"` | Reject |
| T53 | Exp | Token expired | Reject |
| T54 | Nbf | Token not yet active | Reject |
| T55 | Tenant claim | Missing tenant in bound model | Deny |
| T56 | Tenant claim | Number/Object instead of String | Deny |
| T57 | Tenant string | Prefix/case/lookalike | No unintended equality |
| T58 | Role | Manager B writes A | Deny |
| T59 | Role | Viewer A writes A | Deny |
| T60 | Role substring | `NOT_ADMIN` | No admin authority |
| T61 | Membership | Removed from B | Deny within SLO |
| T62 | Membership | Membership source unavailable | Fail closed |
| T63 | Revocation | AS revokes T1 | Deny within SLO |
| T64 | Revocation race | In-flight positive after invalidate | No resurrection |
| T65 | Cache key | A/B same order ID | No wrong-tenant hit |
| T66 | Principal cache | Same sub across issuers | No wrong-issuer hit |
| T67 | Role cache | Manager B cached, request A | No role reuse |
| T68 | Cache expiry | Past hard TTL | No stale allow |
| T69 | Cache warm | B warms then A | A data only |
| T70 | Cache outage | Redis down | No fail open |
| T71 | AS outage | New token, AS timeout | No principal |
| T72 | AS caller auth | Upstream HTTP 401 | Not falsely revoked |
| T73 | Gateway | Direct backend access | Protected |
| T74 | Gateway | Spoofed `X-Authenticated` | Deny |
| T75 | Gateway | Wrong backend route | Per-RS checks deny |
| T76 | Service call | Orders token forwarded Payments | Wrong aud deny |
| T77 | Workload | Service only allowed A tries B | Deny |
| T78 | Exchange | Delegated token A used at B | Deny |
| T79 | DPoP | Bound token without proof | Deny |
| T80 | mTLS | Bound token wrong cert | Deny |
| T81 | Support | Read-only grant tries delete | Deny |
| T82 | Support | Expired approval | Deny |
| T83 | Audit | Cross-tenant denial | No token leak |
| T84 | Side effect | Denied action emits queue event | Test fails |
| T85 | Concurrent | Interleaved A/B same threads | No context leak |
| T86 | Deploy | Mixed policy versions | No privilege widening |
| T87 | Restore | Old membership snapshot | Resync/fencing |
| T88 | Multi-region | AS replication lag | SLO bounded |
| T89 | Privacy | Error reveals B email/existence | Test fails |
| T90 | Positive controls | A/A and B/B valid requests | Succeed as permitted |

### 22.1. Test tier ưu tiên

Mỗi pull request liên quan security/tenant/data layer cần ít nhất: positive A→A và B→B; cross-tenant A→B/B→A cho GET/mutation; same local IDs với list/count/join; wrong audience/revoked/missing scope; Viewer A/Manager B; spoofed path/header/body; warm-cache collision; no side effects.

Nightly/security pipeline chạy Testcontainers/RLS/concurrency/revoke/failover. Không để security acceptance chỉ còn mock unit tests.

### 22.2. Khi nào test fail?

Không chỉ HTTP 200 sai; một case fail nếu:

~~~text
response contains any B object or aggregated metadata
database B changed
queue/event for B emitted
file URL for B issued
wrong tenant cached principal reused
raw token/user sensitive data leaked
authorization denied after side effect committed
~~~

Audit security events có thể ghi denial theo policy nhưng không được tiết lộ subject/tenant metadata cho caller trái quyền.

## 23. Observability: làm sao biết isolation được giữ?

Một suite trước release chưa đủ; cần theo dõi dấu hiệu cross-tenant attempts/cấu hình sai mà **không biến logs thành kênh lộ dữ liệu**.

### 23.1. Structured audit event

~~~json
{
  "event": "tenant_authorization_decision",
  "resource_server": "orders-api",
  "trusted_issuer_id": "commerce-as",
  "decision": "DENY",
  "reason_code": "TENANT_MEMBERSHIP_MISSING",
  "action": "orders.read",
  "policy_version": "orders-tenant-policy-v4",
  "request_id": "req-88"
}
~~~

Đây là mẫu minh họa. Nếu audit cần verified subject/target tenant, ghi tại **secure audit pipeline** có IAM, retention và purpose limitation riêng. Không dùng user/tenant IDs làm labels của metrics cardinality cao.

### 23.2. Không log raw credentials

~~~text
Authorization: Bearer ot_live_token
Authorization: Basic rs-client:secret
POST /introspect body=token=ot_live_token
principal.getAttributes() => sub/email/roles/tenant data
raw DPoP proof
~~~

Logs có thể đến từ API gateway, reverse proxy, APM, exception handlers và queue consumers; test redaction **end-to-end**.

### 23.3. Metrics gợi ý

| Metric | Mục đích |
| --- | --- |
| `tenant_authz_decisions_total{service,result,reason}` | Allow/deny categories |
| `tenant_mismatch_total{service,route}` | Cross-tenant spoofing attempts |
| `tenant_membership_lookup_errors_total{service}` | Membership source lỗi |
| `tenant_membership_cache_hit_total{service,result}` | Cache behavior |
| `token_introspection_results_total{service,result}` | Active/inactive/upstream |
| `introspection_upstream_status_total{service,status}` | AS 401/403/5xx |
| `tenant_acl_latency_seconds{service,action}` | Policy check latency |
| `cross_tenant_mutation_prevented_total{service}` | Blocked mutations |
| `revocation_visibility_lag_seconds{service}` | Revocation SLO |
| `tenant_cache_context_mismatch_total{service}` | Cache partition bugs |
| `rls_policy_denials_total{service}` | DB deny nếu đo an toàn |
| `tenant_job_context_errors_total{worker}` | Job tenant mismatch |

Đây là tên gợi ý, không phải Spring/PostgreSQL tự tạo đầy đủ. Labels nên là service/reason categories, không dùng token, subject, tenant hoặc order IDs.

### 23.4. 403 tăng không chứng minh an toàn

403 có thể tăng vì attacker probing, policy fix từ chối đúng, AS/member DB lỗi, hoặc role mapping bị regress. Cần đối chiếu **positive synthetic transactions**, AS health, membership source status và security telemetry.

### 23.5. Synthetic canaries

~~~text
canary A -> own authorized object: succeed
canary A -> B object: deny
canary B -> own authorized object: succeed
canary B -> A object: deny
~~~

Chỉ dùng synthetic accounts/tokens/test tenants trong môi trường được kiểm soát, không tự thử dữ liệu tenant thật để lấy bằng chứng mà chưa được phê duyệt.

## 24. Incident runbook và CI quality gates

### 24.1. Khi nghi ngờ cross-tenant leakage

~~~text
1. Identify endpoint, affected service/tenant, timeline and request IDs.
2. Contain unsafe route/job/cache path under incident policy.
3. Capture sanitized authn/authz evidence (never raw token).
4. Check issuer, audience, scope and subject/client context.
5. Compare requested tenant with authoritative resource tenant.
6. Inspect service/repository SQL, RLS grants and DB connection.
7. Inspect cache partitions, policy generation and stale loads.
8. Inspect async jobs, queues, files, webhooks and signed URLs.
9. Revoke affected tokens/grants; invalidate authorization cache.
10. Fix rule/predicate and add reproducible negative test.
11. Roll out with positive controls, canaries and SLO monitoring.
12. Complete impact assessment and required notifications.
~~~

Không sửa bằng cách tắt tenant validator hay cấp global `ROLE_ADMIN`. Nếu cần vô hiệu hóa chức năng để bảo vệ dữ liệu, áp dụng incident process và fail-closed policy.

### 24.2. Blast radius phụ thuộc loại lỗi

| Bug | Phạm vi có thể ảnh hưởng |
| --- | --- |
| Cache key chỉ theo orderId | Mọi tenants có local ID trùng |
| Membership key chỉ theo sub | Mọi issuers có subject trùng |
| Bỏ tenant predicate ở raw SQL | Mọi tenants mà query có thể đọc |
| App DB role BYPASSRLS | Mọi queries không được app filter |
| Queue payload lấy tenant từ JSON body | Workers/exports/jobs bị ảnh hưởng |
| Global ROLE_ADMIN từ bất kỳ tenant | Những routes kiểm authority global |

Investigation phải xem **lỗi theo lớp và diện ảnh hưởng**, không chỉ một order A/B được report.

### 24.3. Quality gates theo phạm vi thay đổi

| Change | Required tests |
| --- | --- |
| Controller DTO/path selection | Spoofing, mass assignment, BOLA |
| SecurityFilterChain/introspector | Wrong issuer/aud/active/time/scope, mock AS |
| TenantGuard/role mapper | A/B roles, property-based cases |
| Repository/SQL | Real DB RLS, count/join/bulk |
| Cache TTL/keys | Warm A/B, expiry, revoke races |
| Worker/exports | Queue payload, retries, storage/output |
| Gateway | Backend direct, spoofed headers, downstream audience |
| AS tenant switch/refresh | Issuance, membership removal, revoked grants |
| DB connection/pool | Reuse after commit/rollback/error |
| Multi-region/deploy | Mixed versions, AS replication, restore |

### 24.4. Test fixtures và cleanup

- Synthetic tenants, identities và credentials, không dùng secrets thật.
- Seed hai tenant đối xứng với duplicate local IDs.
- Reset caches/events giữa tests trừ tests cố ý warm cache.
- Freeze test Clock cho expiry, revocation và race tests.
- Reset DB pool/transactions/session tenant settings.
- Không dump tokens/PII vào CI artifacts, logs hay fixtures.
- Với RLS, Testcontainers chạy production-like migrations/roles.

### 24.5. PASS phải gồm an toàn và chức năng hợp lệ

~~~text
Positive A/A and B/B controls pass.
Negative A/B and B/A denied.
No cross-tenant read, aggregate or side effect.
AS/token failures do not become allow-all.
Membership changes effective within policy/SLO.
Cache/DB context isolated under concurrency.
Gateway/jobs/downloads preserve isolation.
Logs/metrics do not leak credentials.
~~~

**Chỉ thấy HTTP 403/404 không đủ**, đặc biệt khi denial kèm event, signed URL hoặc DB mutation đã commit.

## 25. Checklist production: kiểm thử tenant isolation trong opaque-token RS

### 25.1. AS, token và trust contract

1. **Issuer:** RS có trust issuer/AS cố định, không nhận issuer tùy tiện từ token/header?
2. **Introspection:** `OpaqueTokenIntrospector` thực sự gọi AS đáng tin qua TLS/caller authentication?
3. **Active:** HTTP 200 nhưng `active:false` không được tạo principal?
4. **Schema:** `active` sai kiểu/String không bị coi là Boolean true?
5. **Audience:** Token Payments bị Orders từ chối dù cùng issuer?
6. **Expiration:** `exp/nbf` được parse đúng, token hết hạn bị từ chối?
7. **Scope:** `orders.read` không thành `orders.write/delete`?
8. **Client ID:** Không nhầm token `client_id` với RS introspection client identity?
9. **Subject namespace:** `(issuer,subject)` không bị gộp qua issuers?
10. **Tenant contract:** AS/RS biết token-bound hay dynamic-membership model, không trộn?
11. **Tenant claim:** Nếu bound, `tenant_id` được AS cung cấp đáng tin và strict-validated?
12. **Missing tenant:** Không tự fallback tenant mặc định khi claim/membership thiếu?
13. **Service token:** Client Credentials không tự được coi là user of every tenant?
14. **Proof:** DPoP/mTLS sender binding có per-request proof checks khi áp dụng?

### 25.2. HTTP request và business authorization

15. **Path:** Token A không truy cập `/tenants/B/...`?
16. **Query:** Caller không đổi tenant bằng `?tenantId=B`?
17. **Header:** `X-Tenant-ID`, `X-Roles`, `X-Authenticated` không nâng quyền?
18. **Cookie:** Selected tenant trong UI/session không thay trusted token/ACL context?
19. **Body:** POST body có `tenantId=B` không tạo row B?
20. **PATCH:** Không sửa tenant ownership qua mass assignment?
21. **DELETE:** Không xóa row B trước khi kiểm tenant?
22. **Batch:** Mixed A/B IDs không đọc hoặc mutate B?
23. **Search:** Autocomplete, facets, totals, count và cursors đều tenant-scoped?
24. **GraphQL:** Nested resolvers/aliases/batches không bypass tenant guard?
25. **WebSocket:** A không subscribe events/channels B?
26. **Files:** Không phát B attachment/signed download URL cho A?
27. **ACL:** Cùng tenant nhưng sai owner/role vẫn bị từ chối?
28. **Role mapping:** Manager B không trở thành Manager A global authority?
29. **Support:** Temporary cross-tenant admin có scope/action/time/approval/audit riêng?
30. **No side effects:** Denied request không tạo queue event, file, payment/refund hoặc DB mutation?

### 25.3. Repository, DB và RLS

31. **Tenant predicate:** Get/list/update/delete có `tenant_id` hoặc DB-enforced equivalent?
32. **Join:** Foreign keys/joins dùng tenant identifier khi local IDs có thể trùng?
33. **Count:** Pagination count/search aggregation có tenant restriction?
34. **RLS:** Database RLS `USING` và `WITH CHECK` được kiểm thực trên PostgreSQL?
35. **DB role:** App role không có superuser/BYPASSRLS privileges ngoài policy?
36. **No context:** Thiếu authorized DB tenant context mặc định deny/no data?
37. **Pool reuse:** Không rò `app.tenant_id` qua pooled connections?
38. **Rollback:** Exception/timeout/cancellation vẫn cleanup context?
39. **Bulk/native SQL:** Không có bypass qua reporting, ORM native query, migration?
40. **Atomicity:** TOCTOU không cho update row sau khi ownership thay đổi?
41. **Fixtures:** Có duplicate local IDs A/B để phát hiện query thiếu tenant?

### 25.4. Cache, revocation và quyền động

42. **Introspection cache:** Positive result chỉ sau token validation, hard TTL ≤ exp?
43. **Cache key:** Có issuer/RS caller/audience/policy context và HMAC token fingerprint?
44. **Membership cache:** Key gồm issuer+subject+tenant, không chỉ sub?
45. **Business cache:** Key gồm authorized tenant+object, không chỉ object ID?
46. **HTTP cache:** CDN/shared cache không trả A response cho B?
47. **Revocation:** Token revoked không bị accepted vượt SLO/cache bounds?
48. **Role removal:** Membership removal có expiry/invalidation phù hợp?
49. **Event race:** Late positive load không hồi sinh role/token đã bị revoke?
50. **Fail closed:** AS/membership cache/DB lỗi không tự cấp quyền tenant?
51. **Policy version:** Rolling deployment/shared cache không giữ quyền v1 trái policy v2?
52. **Restore:** Region restore không phục hồi stale admin rights vô thời hạn?

### 25.5. Gateway, services và async

53. **Gateway:** Backend trực tiếp vẫn enforce security theo trust contract?
54. **Header assertion:** Không tin plain client-controlled identity headers?
55. **Downstream audience:** Orders token không forward trực tiếp để Payments nhận?
56. **Tenant delegation:** Token exchange/workload grants giữ tenant scope theo policy?
57. **Queue:** Job tenant ID lấy từ authorized context, không chỉ body?
58. **Worker:** Reused threads/connection pool không giữ tenant job trước?
59. **Job result:** A không đọc status/download export của B bằng đoán job ID?
60. **Object storage:** Path/key/bucket/signed URL bảo vệ đúng tenant?
61. **Events:** Retry/DLQ/webhooks giữ chính xác tenant context và publisher auth?

### 25.6. Tests và vận hành

62. **Positive controls:** Alice/A và Bob/B hợp lệ thành công?
63. **Negative controls:** A/B và B/A từ chối trên GET + mutation?
64. **HTTP integration:** MockMvc chạy actual SecurityFilterChain/Method Security?
65. **AS contract tests:** Có mock AS HTTP cho active:false, wrong-audience, errors?
66. **RLS integration:** Có Testcontainers PostgreSQL với application DB role thật?
67. **Concurrency:** Có interleaved A/B và context leakage tests?
68. **Property-based:** Có tenant-swap/invariant oracle độc lập implementation?
69. **Cache tests:** Warm A/B, same object ID, stale/invalidation race?
70. **Revoke tests:** Thử membership revoked, token revoked, refresh/tenant switch?
71. **Async tests:** Từ HTTP 202 đến worker output, DB, signed URL?
72. **No leakage:** Không lộ B qua error metadata, logs, search totals, metrics?
73. **Monitoring:** Có tenant mismatch, authz deny categories, AS status, revoke lag?
74. **Incident:** Có runbook containment, credential rotation, invalidate cache và impact assessment?
75. **Release gate:** Security tests fail nếu bỏ tenant predicate/guard/audience check?

### 25.7. Đánh giá mức hoàn thiện

| Mức | Bằng chứng |
| --- | --- |
| **Chưa đủ** | Chỉ kiểm access token active và một controller trả 403 |
| **Cơ bản** | Có A/A, B/B, A/B, B/A trên detail + writes, kiểm scope/tenant |
| **Tốt** | Có full HTTP chain, query/count/join/RLS, cache và async side effects |
| **Mạnh** | Có concurrency, property tests, revocation SLO, multi-region và mutation tests |
| **Vận hành được** | Có monitoring, alerts, incident runbook, policy versions và rollback an toàn |

Những mức này chỉ là cách tổ chức tiêu chí học tập, không phải certification framework.

## 26. Kết luận: kiểm thử isolation theo end-to-end invariants

Trong SaaS đa tenant, **opaque access token được xác minh thành công mới chỉ giải quyết câu hỏi “caller là ai và token có hiệu lực cho API nào?”**. Nó không giải quyết câu hỏi **“caller có được phép làm hành động này trên dữ liệu tenant B hay không?”**

Một chiến lược kiểm thử đáng tin phải chứng minh:

1. **Identity nguồn đúng:** AS introspection, issuer/audience/exp/scope và tenant claim/membership đều từ trust contract, không từ chuỗi token hoặc request header.
2. **Role được giới hạn theo tenant:** Manager tại B không nâng quyền của A; multi-tenant user có role khác theo target.
3. **Mọi đường truy cập dữ liệu đều lọc đúng:** detail, list, count, joins, update/delete, GraphQL, files và background jobs.
4. **DB/RLS là defense-in-depth:** app chỉ set authorized tenant context; pool/threads không làm leak giữa A và B.
5. **Cache không chia sẻ nhầm:** principal, membership, object và authorization caches có key/context/TTL riêng.
6. **Thu hồi quyền là tình huống cần test:** token revoked, membership removal, role changes, AS replication và in-flight stale loads.
7. **No side effects after deny:** Một 403 đúng nhưng queue event/DB mutation sai vẫn là thất bại bảo mật.
8. **Positive controls luôn đi cùng negative tests:** Kiểm được A/A và B/B hợp lệ, sau đó A/B và B/A bị từ chối.
9. **Vận hành tiếp tục bảo vệ isolation:** Gate CI, regression, metrics, canaries và incident runbook cần bao phủ tenant boundary.

Sơ đồ acceptance cuối:

~~~text
HTTP/async request + opaque access token
    -> trusted AS introspection / valid cached decision
    -> active + issuer + audience + expiry checks
    -> verified subject/client identity
    -> requested target tenant (untrusted until authorized)
    -> token-bound tenant / trusted membership lookup
    -> action scope + tenant role + resource ownership ACL
    -> tenant-aware DB / RLS + cache / job partition
    -> allow only the requested authorized operation
    -> sanitized audit and no cross-tenant side effects
~~~

**Tiêu chuẩn tốt nhất của một test isolation là một counterexample có thể chứng minh được:** khi thay tenant A bằng B trong path, body, object ID, cache key hoặc job context, hệ thống phải từ chối hoặc trả đúng dữ liệu đã được cấp quyền, **không bao giờ vô tình chuyển quyền qua tenant**.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope, issuer/audience, caller authorization và caching caveats.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, scope và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token` / `insufficient_scope` handling và Bearer credential safety.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, grant/token lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding cho nhiều APIs.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream delegated tokens, subject/actor/audience/scope policy.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token theft, resource restrictions và defense-in-depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping và customizations.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, proxy semantics.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing authentication/authorization với Spring Security.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, method/route authorization.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): `USING`, `WITH CHECK`, FORCE RLS, role bypass.
- [PostgreSQL — Session Configuration Functions](https://www.postgresql.org/docs/current/functions-admin.html): `current_setting`, `set_config` và transaction-local behavior.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): containerized integration testing với PostgreSQL.
- [OWASP API Security — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): rủi ro IDOR/BOLA và kiểm quyền từng object.
- [OWASP API Security — API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/): role/action permission boundaries.
