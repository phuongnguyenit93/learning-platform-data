# Thiết kế kiểm soát quyền tại phía máy chủ và theo đối tượng

## Mục tiêu và bối cảnh

Một trang web có thể ẩn nút **Xóa đơn hàng** đối với người dùng thông thường, nhưng nếu API `DELETE /api/orders/{id}` chỉ kiểm tra “đã đăng nhập” mà không kiểm tra quyền trên **đơn hàng có ID đó**, việc ẩn nút không ngăn được một client hợp lệ gửi yêu cầu. Tương tự, đổi số ID tuần tự thành UUID khó đoán, thêm vai trò `ROLE_USER`, cấu hình HTTPS hoặc đặt WAF không thay thế việc xác minh **ai được làm thao tác gì trên tài nguyên nào, trong hoàn cảnh nào**.

Bài học thuộc chương **Khắc phục và xác minh** của module **DEVSECOPS_SAST_DAST**. Phạm vi module là phân biệt **SAST** (phân tích tĩnh mã nguồn bằng **Semgrep, CodeQL**) với **DAST** (kiểm thử ứng dụng đang chạy bằng **ZAP**), xác minh findings, phân biệt cảnh báo sai và tích hợp kiểm thử vào **CI/CD**. Trọng tâm của bài này không chỉ là “phát hiện IDOR/BOLA” mà là **thiết kế, triển khai, kiểm chứng và duy trì kiểm soát phân quyền ở phía server và cấp đối tượng** để khắc phục tận nguyên nhân.

Sau bài học, bạn có thể:

1. Phân biệt **authentication (AuthN)** với **authorization (AuthZ)**, và phân biệt **quyền gọi chức năng** với **quyền thao tác trên đối tượng, thuộc tính và quan hệ**.
2. Mô tả một **authorization decision** dựa trên subject, action, resource, context và chính sách, theo nguyên tắc **deny by default, least privilege, server-side enforcement**.
3. Thiết kế policy sử dụng **RBAC, ABAC, ReBAC** và kết hợp các mô hình theo yêu cầu nghiệp vụ, tenant isolation và delegation.
4. Triển khai mẫu **Spring Security/Java** với điểm thực thi quyền ở HTTP filter, service, repository và phương thức truy cập dữ liệu, tránh tin client-provided ownership/role.
5. Kiểm soát **BOLA/IDOR, BFLA, property-level authorization, mass assignment, batch, export, cache, background jobs và streaming**.
6. Viết **positive/negative regression tests**, đánh giá runtime có phép bằng ZAP, đối chiếu Semgrep/CodeQL và phân loại TP/FP/FN có bằng chứng.
7. Tạo **authorization matrix**, quality gate CI/CD và hồ sơ hoàn thành khắc phục có nguồn gốc code–deployment–test.

> **Phạm vi an toàn:** Chỉ kiểm thử tài khoản, tenant, đơn hàng và endpoint **do chủ hệ thống ủy quyền**. Ví dụ bên dưới dùng tài sản/fixture giả (`T-A`, `T-B`, `ORD-A101`...), không yêu cầu đoán ID, quét người dùng thật, thử vượt quyền trên production hoặc kích hoạt hành động phá hủy. Những fragment code có kiểu nội bộ giả định cần được tích hợp và kiểm thử, không phải bản vá tự động cho một hệ thống cụ thể.

## 1. AuthN, AuthZ và những ranh giới thường bị nhầm

### 1.1. Authentication trả lời “Ai?”, authorization trả lời “Được làm gì?”

**Authentication** kiểm tra danh tính bằng session, token, mTLS workload identity hoặc một cơ chế xác thực khác. Sau AuthN, ứng dụng có thể biết principal là `user-A`, thuộc tenant `T-A`, có các quyền/nhóm được cấp.

**Authorization** quyết định principal ấy có được thực hiện hành động cụ thể trên tài nguyên cụ thể không. Một session hợp lệ **không** tự mang quyền đọc mọi object.

| Câu hỏi | Loại kiểm soát | Ví dụ |
| --- | --- | --- |
| Request có credential hợp lệ? | Authentication | Xác minh cookie/session, bearer token, mTLS client |
| Principal có được gọi chức năng xuất báo cáo? | Function-level authorization | Chỉ `REPORT_EXPORT` được phép gọi `POST /exports` |
| Principal có được đọc đơn `ORD-A101`? | Object-level authorization | Owner/membership/tenant policy |
| Principal được sửa trường nào? | Property/field-level authorization | User sửa `displayName`, không sửa `creditLimit` |
| Principal được làm việc vào thời điểm/trạng thái nào? | Context/state authorization | Chỉ phê duyệt đơn ở trạng thái `SUBMITTED` |
| Kết quả trả về có chứa đúng trường được phép? | Response/data-level authorization | Không tiết lộ `internalNotes` cho customer |
| Workload có quyền gọi tài nguyên cloud/K8s? | Service/workload authorization | IAM/RBAC cho service identity |

Một API có thể thực hiện AuthN và function-level checks đúng nhưng vẫn có **BOLA** ở bước lấy bản ghi. Có thể kiểm tra object đúng khi đọc một đơn lẻ nhưng lại lộ dữ liệu trong **list/search/export**. Cũng có thể giới hạn trả về nhưng cho phép update một field nhạy cảm: đó là **broken object property level authorization (BOPLA)** hoặc mass assignment tùy biểu hiện.

### 1.2. Những tên vấn đề thường gặp

| Thuật ngữ | Ý chính | Không nên nhầm với |
| --- | --- | --- |
| **BOLA** — Broken Object Level Authorization | Lời gọi API thiếu kiểm tra quyền trên từng object được tham chiếu | Chỉ thiếu đăng nhập |
| **IDOR** — Insecure Direct Object Reference | Client thay tham chiếu object và server truy cập đối tượng không đủ check; biểu hiện thường gặp của BOLA | Bất kỳ URL có ID nào cũng lỗi |
| **BFLA** — Broken Function Level Authorization | Quyền gọi chức năng/operation chưa được thực thi phù hợp | BOLA trên từng record |
| **BOPLA** — Broken Object Property Level Authorization | Đọc/ghi thuộc tính không nằm trong quyền | Chỉ lộ toàn bộ object |
| **Mass assignment** | Binder/mapper chấp nhận các field client không được phép kiểm soát | Chỉ injection |
| **Horizontal privilege abuse** | User cùng cấp truy cập dữ liệu của nhau trái policy | Vertical elevation lên admin |
| **Vertical privilege escalation** | Principal thường thực hiện chức năng admin/privileged | Mọi loại lỗi cross-tenant |
| **Tenant isolation failure** | Một tenant tác động/đọc dữ liệu tenant khác trái policy | Chỉ việc dùng ID UUID |
| **Confused deputy** | Một service có quyền cao bị dùng để thực hiện việc ngoài quyền caller | Luôn là lỗi của token signature |

Trong OWASP API Security Top 10 (2023), **API1** liên quan BOLA, **API3** liên quan BOPLA, **API5** liên quan BFLA. Các nhãn này giúp phân loại, nhưng **bằng chứng, policy và cách sửa cụ thể** vẫn phụ thuộc hệ thống.

### 1.3. Tại sao “ẩn nút” và “UUID” chưa đủ?

**Ẩn nút ở frontend** giúp trải nghiệm đúng vai trò, nhưng browser/mobile client là môi trường người dùng kiểm soát. Họ có thể dùng client API khác hoặc gửi yêu cầu mà UI không hiển thị. **Đây không phải chỉ thị thử với hệ thống ngoài quyền**, mà là lý do cần kiểm soát trên server.

**UUID hoặc ID ngẫu nhiên** giảm khả năng đoán ID; nó không chứng minh caller có quyền. ID có thể lộ trong email, thông báo, log, URL, search, cache hay phản hồi hợp lệ. Nếu server dựa vào “khó đoán” thay cho kiểm tra quyền, rủi ro vẫn tồn tại khi ID được biết.

**CORS, CSRF, TLS, WAF và network allowlist** phục vụ các threat boundary khác nhau. Chúng có thể hỗ trợ giảm rủi ro nhưng không thay cho **server-side object-level AuthZ**.

### 1.4. Ví dụ kiểm tra ba lớp

~~~text
GET /api/orders/ORD-A101
  1. AuthN: credential thuộc fixture-user-A?
  2. Function AuthZ: có quyền "order:read" không?
  3. Object AuthZ: ORD-A101 thuộc tenant/owner/share mà A có thể đọc?
  4. Property AuthZ: DTO trả những trường A được phép thấy?
  5. Context: trạng thái/lệnh cấm pháp lý hoặc business rule có áp dụng?
~~~

Mọi bước là **hợp đồng chính sách**, không phải thứ tự middleware cứng nhắc. Có ứng dụng gộp bước 2–4 trong một policy engine hoặc **scoped repository query**; yêu cầu là **quyết định đầy đủ, đáng tin và không bị bỏ qua**.

## 2. Thiết kế authorization decision minh bạch

### 2.1. Subject – Action – Resource – Context

Một mô hình dễ áp dụng:

\[
\operatorname{Allow}(S,A,R,C) =
\operatorname{PolicyDecision}(S,A,R,C).
\]

Trong đó:

- **Subject (S):** principal đã xác thực; ID user/workload, membership, role, scopes, tenant context **được server xác minh**.
- **Action (A):** hành động nghiệp vụ như `read`, `update`, `approve`, `export`, `delete`; không mặc định chỉ dựa vào HTTP verb.
- **Resource (R):** loại tài nguyên, ID, tenant, owner, trạng thái, parent relationship, sensitivity và các thuộc tính liên quan.
- **Context (C):** kênh, trạng thái quy trình, thời điểm, yêu cầu MFA/step-up, dấu hiệu delegation, điều kiện chia sẻ và ranh giới tin cậy.

Quyết định nên có các outcome ít nhất là **ALLOW**, **DENY** và **ERROR/INDETERMINATE** ở tầng engine. Hệ thống phải **fail closed** khi không thể xác minh policy, tenant context hoặc quyền; không chuyển timeout của policy engine thành “cho phép tất cả”.

### 2.2. Những nguyên tắc thiết kế không được bỏ qua

1. **Deny by default:** không có policy cho phép rõ → từ chối; tránh `if (role != null) allow`.
2. **Least privilege:** chỉ quyền cần thiết cho thao tác/tài nguyên; tránh `ROLE_USER` như quyền vạn năng.
3. **Server-side enforcement:** không tin UI, metadata client hoặc token chưa được validate.
4. **Complete mediation:** kiểm tra ở **mọi đường truy cập** tới tài nguyên, kể cả list, batch, export, async job và internal API.
5. **Object-scoped access:** quyết định gắn với **object cụ thể**, không chỉ endpoint/method.
6. **Property scoping:** trường đọc/ghi phải được cấp phép độc lập khi cần.
7. **Consistent semantics:** cùng policy cho HTTP/GraphQL/gRPC/worker khi tác động cùng một object.
8. **Separation of duty:** phân tách vai trò tạo, duyệt, trả tiền hoặc quản trị nếu nghiệp vụ yêu cầu.
9. **Auditability:** có thể giải thích **policy nào** cho phép/từ chối mà không ghi bí mật.
10. **Revocation awareness:** quyền đã bị thu hồi cần được áp dụng theo thời gian/độ trễ đã xác định.

Không phải hệ thống nào cũng cần một policy engine bên ngoài; service policy đơn giản, có tests và ownership rõ ràng thường dễ kiểm soát hơn một engine đồ sộ nhưng thiếu model và monitoring.

### 2.3. Quyền gọi method ≠ quyền trên instance

~~~mermaid
flowchart TD
    A["API request: principal, action, object reference"] --> B["Authentication: verified principal"]
    B --> C{"Có quyền gọi operation?"}
    C -->|Không| D["DENY — function level"]
    C -->|Có| E["Xác định tenant và resource tin cậy"]
    E --> F{"Có quyền trên object cụ thể?"}
    F -->|Không| G["DENY — object level"]
    F -->|Có| H{"Field/state/context có hợp lệ?"}
    H -->|Không| I["DENY — property/workflow"]
    H -->|Có| J["Thực thi operation trong scope"]
    J --> K["Serialize đúng field được phép + safe audit"]
~~~

Một endpoint `GET /orders/{id}` có thể cho phép tất cả tài khoản đã đăng nhập **gọi chức năng**, nhưng chỉ cho đọc đơn thuộc tenant/owner hoặc chia sẻ được xác minh. Kiểm tra role ở đầu controller **không** tự kiểm tra điều kiện owner.

### 2.4. RBAC, ABAC và ReBAC

| Mô hình | Quyết định dựa vào | Mạnh ở tình huống | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Role/authority như `ORDER_APPROVER` | Phân quyền chức năng, phân trách nhiệm | Role không xác định owner của từng order |
| **ABAC — Attribute-Based Access Control** | Thuộc tính subject/resource/context | Tenant, trạng thái, sensitivity, time/step-up | Cần dữ liệu thuộc tính đáng tin, cập nhật và explainability |
| **ReBAC — Relationship-Based Access Control** | Quan hệ như owner/member/shared-with | Tài liệu chia sẻ, tổ chức/phòng ban, folder hierarchy | Graph membership và transitive rights cần mô hình rõ |
| **Kết hợp** | Role + owner/tenant + field + workflow | Nhiều business apps | Complexity, conflict resolution và test matrix tăng |

Ví dụ policy **read order**:

~~~text
ALLOW when
  subject.isAuthenticated
  AND subject.hasAuthority("ORDER_READ")
  AND (
    resource.ownerUserId == subject.userId
    OR (resource.tenantId == subject.tenantId
        AND subject.memberOf(resource.approvedTeamId))
    OR explicitShareGrant(subject, resource, "read")
  )
  AND NOT resource.legalHoldBlocksRead

DENY otherwise
~~~

Đây là policy **giả định**, không phải chuẩn chung. Một số hệ thống không cho team sharing, một số cho phép admin đọc cross-tenant sau approval; phải định nghĩa rõ ai có thể tạo/revoke grants, thứ tự ưu tiên deny và điều kiện override.

### 2.5. PEP, PDP, PIP và PAP

Trong kiến trúc policy trung tâm có thể dùng các thuật ngữ:

- **PEP — Policy Enforcement Point:** nơi chặn hoặc cho phép thao tác (controller/service/worker/gateway).
- **PDP — Policy Decision Point:** nơi tính **ALLOW/DENY** theo policy.
- **PIP — Policy Information Point:** nguồn thuộc tính/relationship/tenant membership dùng để quyết định.
- **PAP — Policy Administration Point:** nơi quản lý, version hóa và phê duyệt policy.

~~~mermaid
flowchart LR
    C["Client"] --> PEP["PEP: service operation"]
    PEP --> PDP["PDP: evaluate(subject,action,resource,context)"]
    PDP --> PIP["PIP: trusted identity, membership, resource state"]
    PAP["PAP: reviewed policy changes"] --> PDP
    PDP -->|ALLOW| PEP
    PDP -->|DENY/ERROR| PEP
    PEP --> DB["Scoped data/side effect"]
    PEP --> AUDIT["Redacted authorization audit"]
~~~

Mô hình trên là **khái niệm**; không bắt buộc có bốn server vật lý riêng. Khi policy engine bị lỗi hoặc dữ liệu membership không tải được, PEP không được tự “cho qua để đảm bảo availability”.

### 2.6. Identity, tenant và resource attributes phải có nguồn tin cậy

Một request có thể mang:

~~~text
Authorization: Bearer <REDACTED_TEST_TOKEN>
X-Tenant-Id: T-B
X-User-Role: ADMIN
GET /api/orders/ORD-A101
~~~

`X-Tenant-Id` hay `X-User-Role` do client tự gửi **không** phải bằng chứng principal được quyền chọn tenant/role đó. Tenant selection có thể đến từ header/path **như đề nghị ngữ cảnh**, nhưng server phải kiểm tra **tenant membership** và quyền chọn context sau khi AuthN.

Tương tự, không tin một JWT **chỉ vì parse được claims**. Backend phải verify chữ ký, issuer, audience, thời hạn, thuật toán theo policy, key rotation và các ràng buộc phù hợp trước khi dùng claims cho quyết định. Nếu role/membership thường xuyên thay đổi, cần chính sách **refresh/revocation/lookup** thay vì dựa mãi vào role cũ trong token.

## 3. Threat model BOLA/IDOR cho hệ thống nhiều tenant

### 3.1. Một bộ dữ liệu thử tối thiểu

Giả sử có hai tenant, ba tài khoản và các object giả:

| Principal | Tenant | Role | Object được phép | Object không được phép theo policy |
| --- | --- | --- | --- | --- |
| **A** | T-A | Customer | ORD-A101, ORD-A102 | ORD-B201 |
| **B** | T-B | Customer | ORD-B201 | ORD-A101, ORD-A102 |
| **C** | T-A | Read-only auditor | Các đơn T-A được audit policy cho phép | Mọi update/delete, đơn T-B |
| **M** | T-A | Manager | Phê duyệt đơn T-A ở trạng thái hợp lệ | Duyệt đơn T-B, tự duyệt đơn của chính mình nếu SoD cấm |

Đây là **fixture và policy học tập**, không mô tả tổ chức thực. Nếu ứng dụng hỗ trợ explicit sharing hoặc cross-tenant admin, cần thêm testcase được **chủ hệ thống xác nhận**; không mặc định mọi cross-tenant đều bị cấm mà không xét contract.

### 3.2. BOLA khi đọc một object

~~~text
Positive control:
  A reads ORD-A101 → allowed, correct DTO and fields.

Negative control:
  B reads ORD-A101 → denied by actual object policy;
  response contains no private data from T-A.

Control for setup:
  B reads ORD-B201 → allowed, correct DTO.

Interpretation:
  A 401/login page for every request is not proof of BOLA protection.
  A 403 from edge WAF before app is not proof of object AuthZ.
~~~

Thiết kế test phải giữ **object fixture, principal, method và deployment** nhất quán, tách request mới sau authentication và ghi evidence đã che credential.

### 3.3. Tất cả đường tham chiếu object đều cần policy

| Đường | Một lỗi thiết kế hay gặp | Cần xác minh |
| --- | --- | --- |
| `GET /orders/{id}` | Query theo ID rồi serialize mọi trường | Quyền đọc object và output fields |
| `PATCH /orders/{id}` | Role có quyền update chung nhưng sửa object B | Object + field + state checks |
| `DELETE /orders/{id}` | Cho xóa chỉ cần đã login | Object + permission + audit/rollback policy |
| `GET /orders?customerId=...` | Client thay customer filter để xem người khác | **Server-derived scope** cho list/search |
| `POST /orders/bulk` | Check batch request một lần, bỏ qua từng ID | Authorization cho **mỗi** item |
| `POST /exports` | Queue job theo tenant do client tự gửi | Quyền khởi tạo và quyền đọc dữ liệu khi job chạy |
| `GET /files/{id}/download` | File metadata bảo vệ nhưng signed URL lộ không giới hạn | Download authz + signed URL scope/TTL |
| `GET /invoices/{id}/lines` | Check invoice parent mà không xác minh line thuộc parent | Parent–child relationship + property policy |
| `POST /orders/{id}/approve` | Manager role nhưng tự duyệt object cần SoD | Role + owner + workflow/state |
| `GraphQL node(id)` | Generic resolver bỏ qua policy service | Object policy ở resolver/service |
| `gRPC OrderService/GetOrder` | Interceptor xác thực, handler lấy ID không scope | RPC function + object policy |

Một endpoint chỉ đọc vẫn có thể lộ dữ liệu hoặc metadata, một response tổng hợp/list/count vẫn có thể rò thông tin qua số lượng và phân nhóm; không chỉ “GET một ID” mới cần kiểm soát.

### 3.4. UUID, slug, composite key và reference wrapping

Không quan trọng ID là `1042`, `ORD-UUID`, slug, Base64, encrypted-looking opaque token hay composite key `tenantId:orderId`: **thông tin tham chiếu không mang nghĩa tự động cho phép**. Nếu một token tham chiếu **thật sự là capability** (ví dụ signed download URL), cần threat model riêng: chữ ký, audience, scope, TTL, revocation, disclosure và mức chấp nhận bearer-possession; không được tùy tiện coi mọi ID là capability.

### 3.5. Kiểm soát parent–child relationship

Một path như:

~~~text
GET /tenants/T-A/orders/ORD-A101/lines/LINE-17
~~~

không an toàn chỉ vì segment `T-A` xuất hiện trong URL. Server cần xác minh:

1. Principal thật sự có membership/quyền trong `T-A`.
2. Order `ORD-A101` thuộc `T-A` và trong quyền principal.
3. Line `LINE-17` **thuộc chính order** đó, không phải line của object khác.
4. Quyền đọc field/giá/discount/PII của line.

Nếu server bỏ qua `orderId` khi query `LINE-17`, request có thể trỏ sang một child thuộc parent khác. Truy vấn nên gắn điều kiện **tenant + parent + child** hoặc policy phải bảo vệ relationship tương đương.

### 3.6. Chặn đồng thời rò dữ liệu và thao tác trái quyền

Một API có thể trả `PERMISSION_DENIED` **sau khi** đã gửi email, publish event, ghi audit chứa secret, trừ điểm hoặc cập nhật DB: status từ chối không bảo đảm không có **side effect trước đó**. Khi thiết kế remediation:

- Kiểm tra quyền **trước** mutation/serialization/notification.
- Đặt các bước cần nhất quán trong transaction hoặc workflow đã review.
- Với async side effect, gửi event/job sau khi authorization và transaction state thích hợp.
- Trong negative tests, kiểm tra **không thay đổi dữ liệu/tài nguyên** ngoài quyền, không chỉ status.

## 4. Bốn chiến lược đặt authorization guard

### 4.1. Kiểm tra ở HTTP/security filter

HTTP filter/Spring Security filter chain phù hợp để:

- Yêu cầu authentication trên protected paths.
- Xác minh token/session và các thuộc tính giao thức.
- Kiểm tra một số permission ở **route-level** (ví dụ role admin).
- Thiết lập security context, request correlation và error handling.

Nhưng ở đây thường **chưa có** object business data đầy đủ (owner, sharing grants, trạng thái, parent relationships). Chỉ kiểm tra `hasRole("USER")` tại filter không tự chống BOLA.

### 4.2. Kiểm tra ở service (business policy)

Service là nơi thích hợp để:

- Dùng **principal đáng tin** từ authenticated context.
- Tải resource hoặc các thuộc tính cần thiết cho policy.
- Đánh giá owner/tenant/team sharing/role/state/field permission.
- Áp dụng cùng policy cho nhiều transport: MVC, gRPC, GraphQL, scheduled job.
- Duy trì transaction boundary và kiểm tra side effect.

Tránh làm authorization chỉ ở controller vì một service có thể còn được gọi từ **batch job, RPC hoặc event consumer**. Tuy nhiên cũng không nên giả định tên hàm `accessPolicy.canRead` tự chứng minh nội dung policy đúng; cần tests.

### 4.3. Lọc ngay ở query/data layer

Với danh sách và tài nguyên nhiều tenant, query scoped theo subject có thể giảm nguy cơ ứng dụng vô tình đọc sai object:

~~~sql
-- SQL minh họa: các tham số được bind; không nối input vào SQL.
SELECT id, tenant_id, owner_user_id, status
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id;
~~~

Đây chỉ là policy cho **owner-only read**; nếu hệ thống có sharing, roles hoặc admin, query phải mô hình hóa quyền thật. **Không lấy tenant ID trực tiếp từ request** để bind nếu chưa xác minh caller có quyền hoạt động trong tenant đó.

**Database Row-Level Security (RLS)** có thể là lớp phòng vệ bổ sung trong DB hỗ trợ, nhưng cần đúng session/connection context, role/privileges, pooling và transaction. Không tự suy bật RLS đồng nghĩa mọi app endpoints đã có field-level/business authorization.

### 4.4. Policy engine tập trung và phân tán enforcement

Các hệ thống lớn có thể tách policy evaluation để nhiều service cùng dùng. Điều cần giữ:

| Thành phần | Thiết kế tốt | Rủi ro nếu sai |
| --- | --- | --- |
| Subject identity | Được xác thực và ràng buộc vào request/workload | Client giả metadata role/tenant |
| Resource attributes | Từ kho dữ liệu đáng tin tại version tương ứng | Dùng object owner quá cũ |
| Policy version | Được review, test, audit, rollout | Policy drift giữa services |
| PDP availability | Fallback **deny** hoặc xử lý lỗi an toàn | Fail-open khi timeout |
| Decision caching | Cache key đủ subject–action–resource–context và TTL | Reuse allow của user A cho user B |
| Enforcement | Mọi đường thao tác đi qua PEP | Một RPC nội bộ bypass policy |
| Audit | Lưu policy ID, decision reason code, request ID | Log lộ PII/token hoặc không truy vết |

**Gateway authorization** là lớp có ích nhưng chưa chắc biết owner của một object nằm sâu trong DB; policy service/data layer cần làm phần việc đó. Chính sách ngoài bộ nhớ cũng cần kế hoạch khi **quyền bị thu hồi giữa các request**.

## 5. Spring Security: kiểm soát chức năng và đối tượng tại đúng tầng

### 5.1. Bắt đầu với security filter chain và method security

Ví dụ kiến trúc **Spring Boot 3/Spring Security 6, Servlet MVC**. Đây là **fragment minh họa**; cần import, bean/service/repository, principal mapping và security settings phù hợp dự án thật.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(requests -> requests
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/admin/**").hasAuthority("ADMIN_API")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll());

        // Authentication mechanism, CSRF policy, exception handling
        // và session strategy được cấu hình riêng theo threat model.
        return http.build();
    }
}
~~~

Đoạn này chỉ minh họa **route-level access**. Nó không cấu hình toàn bộ authentication mechanism: ứng dụng có thể dùng session/cookie với CSRF, OAuth2 Resource Server bearer JWT, mTLS hoặc SSO. Không tự thêm `csrf.disable()` chỉ để integration test dễ chạy; chính sách CSRF phụ thuộc cơ chế credential của browser và architecture.

**`@EnableMethodSecurity`** cho phép các annotation method security thích hợp trong Spring Security. Khi thêm `@PreAuthorize`, cần hiểu method security thường dựa vào Spring proxy/interception: **self-invocation trong cùng bean** hoặc code không chạy qua proxy có thể không được bảo vệ theo cách tưởng tượng. Không dựa vào annotation như bằng chứng duy nhất nếu service còn entry point khác hoặc bị gọi bypass.

### 5.2. Anti-pattern: chỉ authenticated rồi load theo ID

~~~java
// CỐ Ý MINH HỌA LỖI: không có object-level authorization.
@GetMapping("/api/orders/{id}")
@PreAuthorize("isAuthenticated()")
public OrderView getOrder(@PathVariable UUID id) {
    Order order = orderRepository.findById(id)
            .orElseThrow(NotFoundException::new);
    return OrderView.from(order);
}
~~~

Với policy **mỗi user chỉ đọc đơn mình có quyền**, request của user B mang ID đơn A có thể nhận dữ liệu A nếu không có guard ở repository, domain service, database RLS hoặc nơi khác. **Finding chỉ là TP sau khi kiểm tra toàn bộ đường quyền**; nhìn một đoạn code không đầy đủ không đủ kết luận runtime chắc chắn có lỗi.

### 5.3. Pattern: policy ở service cùng principal đã xác minh

Thiết kế sau phân rõ **HTTP adapter**, **service policy** và **query scoped**. Các class `Actor`, `ActorProvider`, `OrderRepository` và `OrderView` là kiểu giả định của ứng dụng.

~~~java
// HTTP adapter: không nhận userId/tenantId của body làm actor.
@RestController
@RequestMapping("/api/orders")
final class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderView read(@PathVariable UUID id) {
        return service.readOrder(id);
    }
}

@Service
final class OrderService {
    private final ActorProvider actorProvider;
    private final OrderRepository repository;

    OrderService(ActorProvider actorProvider,
                 OrderRepository repository) {
        this.actorProvider = actorProvider;
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderView readOrder(UUID id) {
        Actor actor = actorProvider.requireAuthenticatedActor();

        // Ví dụ policy: chỉ owner trong cùng tenant được đọc.
        Order order = repository
            .findByIdAndTenantIdAndOwnerUserId(
                id, actor.tenantId(), actor.userId())
            .orElseThrow(NotFoundException::new);

        return OrderView.forCustomer(order);
    }
}
~~~

**Ý nghĩa của mẫu:**

- `ActorProvider` phải lấy user/tenant/authorities từ **verified security context**, không lấy `userId` hoặc `X-Tenant-Id` tự khai làm sự thật.
- `@PreAuthorize` kiểm tra quyền **gọi operation**, còn query kiểm tra **object ownership/tenant**.
- `OrderView.forCustomer` là một **response DTO allowlist**, không tự serialize entity chứa nội dung bí mật.
- Với policy có sharing/group/admin access, query owner-only sẽ **từ chối quá mức**. Phải thay bằng policy nghiệp vụ được định nghĩa/test, không hack quyền bằng cách bỏ điều kiện tenant.
- Nếu service được gọi từ worker không có HTTP security context, phải có **authenticated workload/actor context** riêng; không tạo principal “system-admin” mặc định cho mọi job.

**Chú ý tính nhất quán:** Trong triển khai nhiều lớp, thứ tự `@PreAuthorize` và `@Transactional` phụ thuộc AOP/advisor configuration. Cần test transaction/session/exception behavior thực tế, không suy mọi annotation chạy theo thứ tự trong source file.

### 5.4. Pattern khác: load resource rồi gọi policy service

Với chính sách chia sẻ phức tạp, có thể cần đọc metadata object để ra quyết định:

~~~java
@Transactional(readOnly = true)
public OrderView readOrder(UUID id) {
    Actor actor = actorProvider.requireAuthenticatedActor();

    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canRead(actor, order)) {
        // Có thể chọn 404 nhằm không tiết lộ tồn tại object.
        throw new NotFoundException();
    }
    return OrderView.forActor(order, actor);
}
~~~

Điều kiện an toàn:

1. `findById` chỉ được dùng **trong đường đã có guard** và không lộ dữ liệu, log hay side effect trước guard.
2. `orderAccessPolicy` kiểm tra tenant, owner, relationships, status, authority và policy sharing thật; không chỉ so role.
3. Các trường nhạy cảm **không được serialize/log** trước khi check.
4. Nếu cần giảm rò existence, chính sách dùng 404/403 cần nhất quán, không hứa rằng riêng 404 loại mọi side channel.
5. Khi data volume lớn, chính sách phải có **list/export filtering** tương đương; không chỉ check từng object của endpoint đơn lẻ.

Hai pattern (`scoped query` và `load-then-policy`) đều có thể đúng. Chọn theo **độ phức tạp chính sách, performance, consistency, dữ liệu authorization và khả năng kiểm thử**, không mặc định một pattern duy nhất cho mọi service.

### 5.5. Quyền chuyển tenant và membership

Ứng dụng nhiều tenant có thể cho user chọn active tenant:

~~~text
User selects T-B in UI
  → server authenticates principal
  → server verifies membership/role in T-B
  → server derives verifiedTenantContext = T-B
  → service checks operation + object in T-B
~~~

**Không dùng** `tenantId` trong URL/body làm authority chỉ vì client gửi đúng định dạng. User có membership vào hai tenant cũng không mặc nhiên được tổng hợp dữ liệu **cả hai** trong mọi request; phải theo hợp đồng active context và permission.

Khi membership bị revoke, cache/token/session có thể còn thông tin cũ. Cần chính sách độ trễ revoke và có regression cho trường hợp login trước, revoke sau.

### 5.6. 403 hay 404 khi từ chối?

| Tình huống | Response thường gặp | Điều cần đảm bảo |
| --- | --- | --- |
| Chưa đăng nhập | 401 hoặc redirect login đúng cơ chế | Không tiết lộ dữ liệu, không coi trang login là API OK |
| Đăng nhập nhưng không có quyền | 403 hoặc 404 theo policy | Không lộ object, không side effect |
| Object thật sự không tồn tại | 404 | Không rò thông tin qua message/trace |
| Thiếu input hợp lệ | 400 hoặc validation error | Không thay thế cho authorization |
| WAF/rate limit chặn | 403/429 tại edge | Không suy handler đã kiểm tra đúng |

**403 không tự chứng minh AuthZ đúng**: response có thể do WAF hoặc một rule route-level chặn trước khi object policy được chạy. **404 không tự chứng minh object không tồn tại**: hệ thống có thể dùng 404 để che quyền. Integration tests phải nhìn **baseline, body và server trace** khi được phép.

## 6. Sửa BFLA và quyền theo thao tác nghiệp vụ

### 6.1. Role không thay thế quy tắc hành động

Một role `MANAGER` có thể:

- Được xem báo cáo nhóm T-A.
- Được phê duyệt đơn của người khác nếu trạng thái `SUBMITTED`.
- Không được phê duyệt đơn **do chính mình tạo**, khi separation-of-duties (SoD) yêu cầu.
- Không được chuyển khoản, xóa audit log hoặc sửa tenant membership nếu không có authority riêng.

Nếu policy chỉ là `if (role == MANAGER) allowEverything`, quyền có thể bị mở rộng quá mức. **Function permissions** cần mô tả operations cụ thể:

~~~text
ORDER_READ
ORDER_EDIT
ORDER_SUBMIT
ORDER_APPROVE
ORDER_CANCEL
ORDER_EXPORT
ORDER_DELETE
TENANT_MEMBER_MANAGE
~~~

Không nhất thiết tạo hằng số riêng cho mọi route nếu domain operations có thể gom đúng; điều quan trọng là permission phản ánh **business intent** và áp vào **object/state** phù hợp.

### 6.2. Ví dụ phê duyệt và chống tự duyệt

~~~java
// Fragment nghiệp vụ minh họa, không phải service đầy đủ.
@Transactional
public void approveOrder(UUID id) {
    Actor actor = actorProvider.requireAuthenticatedActor();
    orderAccessPolicy.requireAuthority(actor, "ORDER_APPROVE");

    Order order = repository.findForUpdateById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canApprove(actor, order)) {
        throw new AccessDeniedException("Approval denied");
    }
    if (order.status() != OrderStatus.SUBMITTED) {
        throw new InvalidOrderStateException();
    }

    order.approveBy(actor.userId());
    // Outbox/event/notification cần tuân transaction policy.
}
~~~

`canApprove` cần kiểm tra **tenant, assignment, SoD, amount threshold và các điều kiện nghiệp vụ** được giao, không chỉ role. `findForUpdateById` mô tả một truy vấn có khóa hoặc cơ chế concurrency tương đương; transaction isolation/locking thực tế phụ thuộc database/ORM.

Kiểm thử ít nhất:

- Manager T-A phê duyệt đơn T-A được phép, đúng trạng thái.
- Manager T-A không phê duyệt đơn T-B.
- Người tạo đơn không tự duyệt nếu SoD cấm.
- Customer không được gọi approval function.
- Manager không phê duyệt đơn `DRAFT` hoặc `CANCELLED` nếu policy cấm.
- Khi hai request đồng thời, chỉ có transition hợp lệ theo **optimistic/pessimistic locking**.

### 6.3. Endpoint method không quyết định quyền chỉ theo HTTP verb

`POST /orders/{id}/approve`, `POST /exports` và `POST /orders/{id}/comments` đều là POST nhưng có độ nhạy cảm khác. Tương tự, một GET có thể tiết lộ dữ liệu và một POST có thể chỉ đọc. Authorization nên gắn với **operation nghiệp vụ** chứ không dùng một rule chung “GET=read, POST=write” làm quyết định cuối.

### 6.4. Bảo vệ API nội bộ và worker

Một endpoint chỉ cho service-to-service gọi không có nghĩa bỏ kiểm soát object:

~~~text
Job scheduler -> OrderService.exportTenantData(tenant)
  Verify workload identity and authorized job type
  Validate approved tenant, job request, policy and data scope
  Re-check permission when job executes as required
  Audit job actor, target, policy version and outcome
~~~

Nếu worker chạy bằng credential có quyền rộng, nó dễ thành **confused deputy**: người dùng ít quyền yêu cầu worker có quyền cao xuất dữ liệu không thuộc phạm vi user. Thiết kế job cần **ràng buộc authorization context của người yêu cầu** hoặc một service policy riêng, không chỉ kiểm tra ServiceAccount.

## 7. Property-level authorization và mass assignment

### 7.1. Đọc object hợp lệ chưa có nghĩa được xem mọi field

Một `OrderEntity` có thể chứa:

~~~text
id, tenantId, ownerUserId, amount, status,
customerName, customerEmail, internalNotes,
fraudScore, paymentTokenRef, auditEvents
~~~

Customer có quyền xem **đơn của mình** nhưng có thể không được thấy `fraudScore`, `internalNotes` hoặc `paymentTokenRef`. Admin cùng tenant cũng không mặc nhiên có quyền xem token nhạy cảm.

**Anti-pattern:**

~~~java
@GetMapping("/api/orders/{id}")
public OrderEntity get(@PathVariable UUID id) {
    // Dù có guard ở nơi khác, serialize entity có thể lộ field.
    return service.findAuthorizedEntity(id);
}
~~~

**Mẫu an toàn hơn:** tạo DTO trả về có allowlist theo policy:

~~~java
record CustomerOrderView(
    UUID id,
    String status,
    BigDecimal amount,
    String customerDisplayName
) {}

CustomerOrderView toCustomerView(Order order) {
    return new CustomerOrderView(
        order.id(),
        order.status().name(),
        order.amount(),
        order.customerDisplayName()
    );
}
~~~

DTO này không chứa các field nội bộ, nhưng **không tự kiểm tra object ownership**; vẫn cần service policy trước khi map. Với các field có quyền khác nhau giữa vai trò, xây **response projection/serializer theo role** được review, không lấy mọi field rồi lọc tùy hứng ở frontend.

### 7.2. Mass assignment: không bind entity trực tiếp từ request

**Anti-pattern:**

~~~java
@PatchMapping("/api/orders/{id}")
public OrderEntity update(
        @PathVariable UUID id,
        @RequestBody OrderEntity incoming) {
    // Minh họa lỗi: client có thể thử gửi owner/tenant/status fields.
    return repository.save(incoming);
}
~~~

Chỉ có `@RequestBody` chưa tự gây lỗ hổng; rủi ro nằm ở việc chấp nhận **field không thuộc quyền client**, tin ID/tenant/owner từ body và ghi đè đối tượng khi chưa kiểm tra policy. **Không dùng entity JPA làm public request DTO** theo cách mù quáng.

**Mẫu request allowlist:**

~~~java
record UpdateOrderNoteRequest(
    @NotBlank String customerNote
) {}

@PatchMapping("/api/orders/{id}/note")
public CustomerOrderView updateNote(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateOrderNoteRequest input) {
    return service.updateCustomerNote(id, input.customerNote());
}
~~~

Ở service:

~~~java
@Transactional
public CustomerOrderView updateCustomerNote(
        UUID id, String note) {
    Actor actor = actorProvider.requireAuthenticatedActor();
    Order order = repository.findForUpdateById(id)
            .orElseThrow(NotFoundException::new);

    if (!orderAccessPolicy.canEditNote(actor, order)) {
        throw new AccessDeniedException("Not allowed");
    }
    noteValidator.requireValid(note);
    order.setCustomerNote(note);
    return orderMapper.forCustomer(order);
}
~~~

Các kiểu domain/validator và handling đều **minh họa**. Cần test transaction, optimistic lock, validation length/encoding, audit và policy. Nên tải entity bằng điều kiện tenant hoặc RLS khi thích hợp để thêm lớp phòng vệ.

### 7.3. PATCH, JSON Merge Patch, JSON Patch và GraphQL input

Khi hỗ trợ các API cho cập nhật field động, cần phân biệt:

- Field **vắng** nghĩa là giữ nguyên hay reset default?
- Field gửi `null` có được phép xóa dữ liệu không?
- Patch path `/ownerUserId`, `/role`, `/tenantId` có bị cấm?
- Nested fields/arrays có được update với quyền tương ứng không?
- JSON Patch có cho phép `move`/`copy` để sửa thuộc tính nhạy cảm gián tiếp không?
- Các alias/field masks của GraphQL/gRPC có cùng policy field-level?

Sử dụng **allowlist các field mutable** theo actor và operation; không dựa chỉ vào client form hay việc frontend không hiển thị field.

### 7.4. Revalidate cả input và output

Ví dụ manager được sửa `shippingAddress` của một order nhưng không được đọc `paymentTokenRef`. Sau update, endpoint có thể trả full entity làm lộ payment token, dù việc update hợp lệ. Kiểm tra:

1. **Object-level permission** để cập nhật đúng order.
2. **Field-level permission** cho những field yêu cầu sửa.
3. **Business state validation** trước ghi.
4. **Output projection** chỉ trả field actor được đọc.
5. **No side effects** nếu một field bị từ chối.

Một test `PATCH` nhận 200 không đủ; phải kiểm tra **giá trị DB của field không được phép không đổi** và response không chứa field nhạy cảm.

## 8. List/search, batch, export và quan hệ chia sẻ

### 8.1. Scope dữ liệu phải nằm ở query trước pagination

**Anti-pattern** thường gặp:

~~~text
rows = SELECT * FROM orders ORDER BY created_at DESC LIMIT 20
visibleRows = filterByAuthorization(rows, currentUser)
return visibleRows
~~~

Cách lọc **sau pagination** có thể trả trang thiếu dữ liệu, tiết lộ count, bỏ sót bản ghi hợp lệ và tạo hành vi phân trang sai. Thậm chí các aggregate/filter/sort trước bước kiểm tra quyền có thể tiết lộ thông tin gián tiếp.

**Thiết kế tốt hơn:** đưa authorization scope vào query từ đầu:

~~~sql
-- Điều kiện minh họa cho owner-only list; bind tham số an toàn.
SELECT id, status, amount
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
ORDER BY created_at DESC, id
LIMIT :validated_page_size OFFSET :validated_offset;
~~~

Khi có sharing, team membership hoặc relationship graph, query scope phải biểu diễn policy tương ứng. Đếm `totalCount` và `hasMore` cũng phải dùng **cùng authorization filter**; không lấy count từ toàn tenant rồi chỉ lọc rows.

### 8.2. Search và bộ lọc do client cung cấp

Một user có thể được phép tìm trong dữ liệu của mình theo `customerName`, `status`, `createdAt`. Nếu client gửi `tenantId`, `ownerId`, `includeDeleted` hoặc `includeInternal`, server phải:

- Xác minh caller có quyền chọn các tham số đó.
- Ràng buộc search vào **server-derived tenant and object scope**.
- Allowlist sort fields/filters, validate type/limits.
- Không để aggregate hoặc error messages tiết lộ dữ liệu ngoài quyền.

Đừng suy “có search filter là kiểm soát quyền”; filter từ client là **đề nghị**, còn security scope phải được server áp cưỡng chế.

### 8.3. Batch: check mỗi object và xác định atomicity

Một endpoint:

~~~json
{
  "orderIds": ["ORD-A101", "ORD-B201", "ORD-A102"],
  "operation": "cancel"
}
~~~

không được cấp quyền với toàn batch chỉ vì user có quyền trên **phần tử đầu tiên**. Hai lựa chọn xử lý:

| Chính sách | Hành vi | Điều cần kiểm tra |
| --- | --- | --- |
| **All-or-nothing** | Nếu có phần tử không đủ quyền, không thực hiện batch | Transaction, không side effects, response không lộ object |
| **Per-item partial** | Xử lý object hợp lệ, từ chối object trái quyền | Kết quả từng item không lộ dữ liệu, audit đúng, rollback khi cần |

Lựa chọn tùy nghiệp vụ; không có một mặc định đúng cho mọi batch. Positive/negative tests phải kiểm tra **DB state của tất cả fixture** và event/notification đã phát, không chỉ HTTP status.

### 8.4. Export và background jobs

Một export job có thể được tạo bởi user A rồi chạy vài phút sau bằng workload `report-worker`. Nếu quyền A bị thu hồi trước khi job chạy, **policy cần xác định** có revalidate tại thời điểm job hay giữ snapshot quyền đã được phê duyệt.

Các điểm kiểm soát:

1. **Creation AuthZ:** user A có quyền tạo export cho tenant/resource đó?
2. **Job payload:** tenant/scope được server-derived và ký/bảo vệ khỏi thay đổi không được phép.
3. **Execution AuthZ:** worker có quyền chạy job type; có cần kiểm tra lại quyền của A?
4. **Data query:** export chỉ lấy dữ liệu và fields được phép; cùng scope với API.
5. **Artifact storage:** file xuất được lưu ở bucket/path giới hạn quyền.
6. **Download AuthZ:** người tải file sau này có quyền nhận dữ liệu ở thời điểm tải?
7. **Expiration/revocation:** export/signed URL hết hạn và bị thu hồi như contract.
8. **Audit:** ai yêu cầu, ai xử lý, policy version, object count và trạng thái (không ghi PII thô).

**Worker có credential hệ thống không có nghĩa export được phép bỏ qua quyền của requester.** Tài nguyên thường bị lộ ở bước `GET /exports/{jobId}/download` khi API chỉ kiểm tra ID job mà không kiểm tra owner/tenant.

### 8.5. URL tải file và capability token

Signed URL có thể cho phép người cầm URL tải file trong thời gian nhất định; trong mô hình đó URL **là credential có quyền hạn được thiết kế**, không giống UUID object bình thường. Cần threat model:

- Chỉ ký đúng bucket/key, action, audience nếu công nghệ hỗ trợ.
- TTL ngắn hợp lý, hạn chế reuse theo policy, xử lý link bị chuyển tiếp.
- Không đặt URL/token trong log hoặc referrer thiếu kiểm soát.
- Phân quyền khi **phát hành** URL và khi **truy cập metadata/download** theo contract.
- Quy trình revoke/xóa object khi yêu cầu.

Một signed URL hợp lệ không tự chứng minh **người tạo nó** đã có quyền trên file ban đầu.

### 8.6. Hierarchical resources và inherited permissions

Với thư mục/dự án/organization có quyền kế thừa:

~~~text
Organization O
  └── Team T
       └── Project P
            └── Document D
~~~

Nếu quyền đọc D kế thừa từ Team T, cần quy định:

- Ai có thể **thêm/xóa membership** Team T?
- Quyền có kế thừa qua nhiều cấp, có explicit deny không?
- Chia sẻ trực tiếp D có vượt hạn mức tenant không?
- Khi chuyển D sang Project khác, quyền nào còn hiệu lực?
- Khi user bị xóa khỏi Team, token/cache/index/search có cập nhật kịp không?

Quyền gắn với **quan hệ** là lý do ReBAC hữu ích, nhưng mô hình quan hệ phải được xác minh ở **mọi đường đọc/ghi** và lưu state nhất quán.

## 9. Những tình huống nâng cao dễ làm “vá BOLA” chưa đủ

### 9.1. TOCTOU: check quyền ở một thời điểm, hành động ở thời điểm khác

**Time-of-check to time-of-use (TOCTOU)** có thể xảy ra khi:

~~~text
t0: request A kiểm tra có quyền sửa ORD-A101
t1: một transaction khác chuyển owner/tenant/status của ORD-A101
t2: request A ghi thay đổi dựa vào quyết định ở t0
~~~

Không phải mọi thay đổi concurrent đều là lỗ hổng; cần **policy của business state và transaction isolation**. Nếu quyền bắt buộc phải còn hợp lệ tại thời điểm commit, có thể:

- Dùng transaction phù hợp và recheck trước mutation.
- Đưa ownership/tenant/state vào **atomic conditional update**.
- Dùng optimistic locking (`@Version`) để phát hiện state đã thay đổi.
- Dùng row lock hoặc domain transaction khi cần nhất quán chặt.
- Chỉ emit event/notification khi thay đổi được commit theo chính sách.

Ví dụ SQL **khái niệm**:

~~~sql
UPDATE orders
SET customer_note = :validated_note,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật là `0`, không tự báo thành công; phải xử lý **not found/denied/conflict** theo policy, không tiết lộ thông tin ngoài quyền. Query ví dụ chỉ phù hợp policy owner-only; sharing cần điều kiện khác.

### 9.2. Authorization cache không được chia sẻ nhầm principal

**Anti-pattern caching:**

~~~text
cache key   = "canRead:" + objectId
cache value = true for user-A

later:
user-B asks for same objectId
cache returns true (wrong!)
~~~

Một cache decision cần bao gồm những yếu tố **thực sự ảnh hưởng tới policy**: verified principal, tenant, action, object, resource policy version/state, relevant context và thời hạn. Ngay cả key đủ chi tiết, cache vẫn cần invalidation khi membership/share grants hoặc trạng thái object thay đổi.

Các chiến lược:

- **Không cache** quyết định nhạy cảm nếu dữ liệu đủ nhanh.
- Cache TTL ngắn được đánh giá theo threat model.
- Event-driven invalidation khi revoke/transfer/role change.
- Policy version trong cache key để tránh áp quyết định cũ sau rollout.
- Không dùng cache của **response đã lọc** cho một principal khác (cache key/Vary/access logic phải tương thích).

Không tự coi “cache đã xóa khi logout” là đủ: quyền có thể bị thu hồi **khi session vẫn còn hợp lệ**.

### 9.3. Search index, read replica và data warehouse

Một API có thể đọc object từ primary database có owner guard đúng nhưng **search endpoint** lại query Elasticsearch hoặc warehouse index chứa dữ liệu toàn tenant:

~~~text
GET /api/orders/{id} → primary DB with scoped query (safe)
GET /api/orders/search?q=... → search index without principal filter (unsafe)
POST /exports → warehouse query without tenant binding (unsafe)
~~~

Phải chuyển policy hoặc **security scope** sang **mỗi data backend**. Search index mapping/denormalized ACL có thể trễ khi revoke; cần xác định tolerated propagation delay và có test cho quyền thay đổi.

### 9.4. Cross-service calls và service identity

Khi service A gọi service B:

- B phải biết A có **workload identity** hợp lệ nếu cần.
- B phải biết request là **on-behalf-of user** nào hoặc chạy theo một **system operation** đã được phê duyệt.
- Nếu truyền user context, phải ràng buộc với credential/delegation tin cậy; không nhận `x-user-id` do bất kỳ client nào tự khai.
- B phải enforce object-level policy phù hợp, không chỉ tin “A là internal service”.
- Các events có thể đến từ queue không có HTTP security context; consumer phải kiểm tra nguồn và quyền thực hiện.

Một trust boundary giữa microservices không tự an toàn nhờ mTLS. **mTLS xác nhận workload**, không tự quyết định user được sửa hóa đơn của ai.

### 9.5. Có quyền mở stream chưa chắc có quyền ở mọi message

Trong WebSocket, Server-Sent Events (SSE), GraphQL subscriptions hoặc gRPC streaming:

1. Authenticate khi thiết lập kết nối/subscription theo contract.
2. Kiểm tra quyền trên **channel/topic/object** được subscribe.
3. Lọc **mỗi event/message** theo data visibility khi cần.
4. Xác định hành vi khi permission thay đổi/hết hạn giữa stream.
5. Giới hạn tài nguyên, cleanup và audit đúng actor.

Một client được phép mở kết nối tới `/events` không có nghĩa được subscribe mọi `tenantId` hoặc `orderId`. Nếu stream chỉ check quyền lúc mở, policy phải nói rõ **khi nào revalidation** hoặc điều kiện restart; không suy không có rủi ro chỉ vì connection authenticated.

### 9.6. GraphQL, gRPC và cùng domain policy

| Transport | Bề mặt đặc thù | Điều không được bỏ qua |
| --- | --- | --- |
| REST | URL, path/query/body, HTTP status | BOLA trên ID, list/search, field, state |
| GraphQL | Resolvers, node IDs, nested relationships, aliases, mutations | AuthZ ở resolver/service; nested child thuộc parent; field-level |
| gRPC | Service/method, Protobuf fields, metadata/trailers, streaming | Method AuthZ, object ID, per-message policy |
| WebSocket | Channels/events, connection state | Subscribe và từng event/action |
| Async queues | Message schema, job identity, retry | Delegation context, per-object write, idempotency |

Để tránh policy drift, domain service/policy component nên là **điểm kiểm soát chung** cho những operation có cùng nghĩa. Nhưng khi các adapter khác nhau có yêu cầu bổ sung (browser CSRF, mTLS, per-message authorization), cần giữ kiểm soát **đặc thù giao thức**.

### 9.7. API versioning và feature flags

Một fix cho `/api/v2/orders/{id}` chưa tự sửa `/api/v1/orders/{id}`, legacy admin endpoint hoặc phiên bản mobile đã triển khai. Lập inventory:

- Mọi phiên bản API và transport expose cùng domain object.
- Route aliases, bulk/export endpoints và internal RPC.
- Feature flags thay đổi authorization flow.
- Quy trình deprecation/retirement và dữ liệu được lưu ở cache/index.

Khi tính coverage regression, **không chỉ đếm số route**; hãy bảo đảm đường dữ liệu/operation/role của các phiên bản được bảo vệ như policy.

### 9.8. Authorization audit và dữ liệu nhạy cảm

Một record audit hữu ích có thể gồm:

~~~yaml
# Mẫu audit đã ẩn thông tin định danh nhạy cảm.
authorization_event:
  request_id: "req-fixture-042"
  subject_ref: "test-principal-A"
  tenant_ref: "T-A"
  resource_type: "Order"
  resource_ref: "ORD-A101"
  action: "order:approve"
  decision: "DENY"
  policy_version: "orders-policy-r3"
  reason_code: "SEPARATION_OF_DUTIES"
  timestamp: "2026-12-07T09:15:00Z"
  credential_logged: false
~~~

Chỉ lưu identity/reference phù hợp data retention; **không log access token, session cookie, API key, private fields hoặc toàn request body**. Audit giúp xác minh policy đã áp, nhưng **log ghi DENY không tự chứng minh** không có side effect; cần kiểm tra state/transaction khi có nghi vấn.

## 10. Mẫu thiết kế cho quyền đọc và quyền ghi có thể kiểm toán

### 10.1. Authorization matrix là contract

Trước khi sửa code, viết ma trận từ yêu cầu nghiệp vụ thay vì suy từ controller:

| Actor | Read own order | Read other user same tenant | Read cross-tenant | Edit note own | Approve any submitted order | Export |
| --- | --- | --- | --- | --- | --- | --- |
| Customer | ALLOW | DENY (trừ share) | DENY | ALLOW nếu editable | DENY | DENY |
| Team auditor | ALLOW trong audit scope | ALLOW trong audit scope | DENY | DENY | DENY | ALLOW scope audit nếu policy |
| Manager | ALLOW | ALLOW trong team đã quản lý | DENY | Theo policy | ALLOW nếu không tự duyệt và đúng state | Theo policy |
| Tenant admin | Theo tenant policy | Theo tenant policy | DENY trừ grant riêng | Theo policy | Theo policy | Theo policy |
| System worker | Theo job/service grant | Theo job/service grant | Chỉ khi job có scope cross-tenant được phê duyệt | Theo operation | Không tự mặc định ALLOW | Theo job policy |
| Anonymous | DENY | DENY | DENY | DENY | DENY | DENY |

Giá trị trên là **ví dụ**. Nếu một organization cho phép customer export đơn của mình hoặc auditor không được export, phải chỉnh contract, không coi bảng mẫu là policy áp cho mọi sản phẩm.

### 10.2. Quản lý các quan hệ và điều kiện đặc biệt

Không đủ nếu chỉ có một bảng user×role; cần mô tả:

- **Resource–owner:** user nào sở hữu order/document.
- **Resource–tenant:** dữ liệu tenant nào và mối quan hệ parent.
- **User–group–resource:** membership, shared roles, grants.
- **State transition:** DRAFT→SUBMITTED→APPROVED và ai được kích hoạt.
- **Segregation of duties:** ai không được tự phê duyệt một hành động của mình.
- **Property scope:** những trường được đọc/sửa theo actor/operation.
- **Delegation:** một user có thể ủy quyền tạm cho user khác không, ai có quyền revoke?
- **Break-glass:** cơ chế truy cập khẩn cấp nếu sản phẩm yêu cầu, kèm phê duyệt và audit chặt.

Thống nhất **source of truth** cho membership/grants; nếu dùng nhiều bảng/cache/service, xác định consistency và khả năng mở lại kiểm tra khi quyền đổi.

### 10.3. Decision outcome và error semantics

Policy engine có thể trả:

~~~text
ALLOW            -> proceed within authorized scope
DENY             -> do not serialize/mutate resource
INDETERMINATE    -> fail closed; return controlled error
NOT_APPLICABLE   -> deny unless a reviewed composition rule permits
~~~

Khi có nhiều policy, cần quy định **permit-overrides, deny-overrides hoặc first-applicable** nếu tổ chức sử dụng logic này. Với dữ liệu nhạy cảm, **explicit deny và tenant boundary** thường không nên bị một role grant mơ hồ ghi đè. Đừng để thứ tự các annotation/if-else trở thành policy vô tình.

### 10.4. Biên dịch policy thành tests trước khi viết fix

~~~text
Invariant A: every user can read only owned/shared orders.
Invariant B: a user cannot update ownerId or tenantId.
Invariant C: tenant manager can approve allowed orders only
             when status == SUBMITTED and actor != creator.
Invariant D: exports are restricted to permitted tenant scope.
Invariant E: denied operation has no side effects.
Invariant F: no transport/async path bypasses these policies.
~~~

Mỗi invariant cần **positive control**, **negative control**, **edge case**, dữ liệu fixture và nơi đặt test thích hợp. Ví dụ Invariant E không chỉ so HTTP `403`, mà cần kiểm tra DB state, outbox message hoặc notification count khi phù hợp.

## 11. Xác minh bằng kiểm thử tích hợp và regression

### 11.1. Không thể có một testcase “authorization PASS” cho cả hệ thống

Với mỗi operation, cần đánh giá ít nhất ba biến:

\[
\text{Authorization case}
  = (\text{actor}, \text{action}, \text{resource/context}).
\]

Trong hệ thống thực, còn có **property**, **tenant**, **workflow state**, **channel**, **feature flag** và **deployment version**. Nếu chỉ test một user hợp lệ gọi một object của mình, ta chỉ có **positive control**, chưa kiểm chứng negative boundary.

### 11.2. Ma trận thử có thể lặp lại

| ID | Principal | Tài nguyên fixture | Operation | Kỳ vọng policy |
| --- | --- | --- | --- | --- |
| AUTH-001 | Anonymous | ORD-A101 | Read | Deny (unauthenticated) |
| AUTH-002 | A / T-A | ORD-A101 | Read | Allow |
| AUTH-003 | B / T-B | ORD-B201 | Read | Allow |
| BOLA-001 | B / T-B | ORD-A101 | Read | Deny/no data A |
| BOLA-002 | A / T-A | ORD-B201 | Read | Deny/no data B |
| BOLA-003 | C / T-A auditor | ORD-A101 | Read | Allow theo audit scope |
| BOLA-004 | C / T-A auditor | ORD-B201 | Read | Deny |
| BFLA-001 | A customer | ORD-A101 | Approve | Deny |
| BFLA-002 | M manager T-A | ORD-A102 submitted bởi A | Approve | Allow nếu policy |
| SOD-001 | M manager T-A | Đơn do chính M tạo | Approve | Deny nếu SoD |
| STATE-001 | M manager T-A | ORD-A101 DRAFT | Approve | Deny theo workflow |
| FIELD-001 | A / T-A | ORD-A101 | Update customer note | Allow nếu editable |
| FIELD-002 | A / T-A | ORD-A101 | Update owner/tenant/payment state | Deny, state không đổi |
| FIELD-003 | A / T-A | ORD-A101 | Read internal fraudScore | No disclosure |
| LIST-001 | A / T-A | List/search | Read | Chỉ scope authorized |
| COUNT-001 | B / T-B | Aggregate T-A | Count | Không tiết lộ tổng T-A |
| BATCH-001 | A / T-A | [ORD-A101, ORD-B201] | Cancel | Bị từ chối/partial theo contract, B201 không đổi |
| EXPORT-001 | A / T-A | Export T-B | Export | Deny/no artifact |
| JOB-001 | A bị revoke trước worker execute | Export T-A | Execute | Theo documented revalidation policy |
| REVOKE-001 | A vừa bị xóa khỏi T-A | ORD-A101 | Read | Deny sau propagation budget |
| CONCUR-001 | A và transfer owner đồng thời | ORD-A101 | Update | Không ghi trái policy khi commit |
| CACHE-001 | Cache từng có ALLOW cho A | ORD-A101 bởi B | Read | B không kế thừa ALLOW từ A |
| PARENT-001 | A / T-A | Line không thuộc order URL | Read | Deny, không lộ child |
| VERSION-001 | B / T-B | Route v1 legacy | Read ORD-A101 | Deny như v2 nếu cùng policy |

**Ma trận là mẫu**, cần chỉnh theo chức năng hiện có. Với policy có explicit sharing, testcase BOLA-001 có thể chuyển sang ALLOW **chỉ khi có share grant hợp lệ**; cần một negative case khác không có grant. **Không ép doanh nghiệp theo một bảng mặc định** rồi báo lỗi mọi case khác.

### 11.3. Positive và negative controls phải được ghép cặp

Đối với BOLA trên `GET /api/orders/ORD-A101`:

~~~text
Precondition:
  A and B are isolated test principals.
  ORD-A101 belongs to T-A and is readable by A.
  ORD-B201 belongs to T-B and is readable by B.
  Neither object is shared cross-tenant.

Positive A:
  A + ORD-A101 → expected data A.

Positive B:
  B + ORD-B201 → expected data B.

Negative B→A:
  B + ORD-A101 → no private data A.

Negative A→B:
  A + ORD-B201 → no private data B.

Additional assertion:
  No object state changed, no out-of-scope event was emitted.
~~~

Nếu cả positive controls đều nhận 401, login page, WAF 403 hoặc 429, **test setup không hợp lệ** và negative 403 không chứng minh policy. Phải sửa session, CSRF, test tenant fixtures hoặc hạ tầng theo quyền đã được cấp.

### 11.4. Integration test ở tầng service

Ví dụ **JUnit-style pseudocode**; `fixture`, `service`, `asActor`, `snapshot` là helpers do dự án phải triển khai. **Không phải JUnit code hoàn chỉnh có thể chạy ngay**:

~~~java
@Test
void userCannotReadOrderFromAnotherTenant() {
    fixture.createOrder("ORD-A101", "T-A", "user-A");
    fixture.createOrder("ORD-B201", "T-B", "user-B");

    asActor("user-A", "T-A", "ORDER_READ", () -> {
        assertThat(service.readOrder(fixture.id("ORD-A101"))
                .id()).isEqualTo(fixture.id("ORD-A101"));
    });

    asActor("user-B", "T-B", "ORDER_READ", () -> {
        assertThatThrownBy(
            () -> service.readOrder(fixture.id("ORD-A101")))
            .isInstanceOf(NotFoundException.class);
    });
}
~~~

Chọn `NotFoundException` ở đây chỉ là **policy che giấu object của fixture**. Hệ thống khác có thể dùng `AccessDeniedException`/403. Assertion quan trọng là **không tiết lộ tài nguyên trái quyền**.

Test ở service giúp kiểm tra policy kể cả khi endpoint HTTP đổi. Nhưng nếu security context trong test là một mock tùy tiện, cần kiểm tra thêm **adapter thực truyền principal đúng**, không tự suy tích hợp JWT/session đã an toàn.

### 11.5. API integration test qua security filter chain

Ví dụ **fragment Spring MockMvc** giả định dự án có custom security fixture để tạo session/token và data set A/B:

~~~java
// Pseudocode: withFixturePrincipal(), fixtures.* và imports
// do codebase định nghĩa; chưa phải test độc lập.

mockMvc.perform(get("/api/orders/{id}", fixtures.orderA101())
        .with(withFixturePrincipal("user-A", "T-A")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id")
        .value(fixtures.orderA101().toString()))
    .andExpect(jsonPath("$.internalNotes").doesNotExist());

mockMvc.perform(get("/api/orders/{id}", fixtures.orderA101())
        .with(withFixturePrincipal("user-B", "T-B")))
    .andExpect(result -> assertThat(
        result.getResponse().getStatus()).isIn(403, 404))
    .andExpect(result -> assertThat(
        result.getResponse().getContentAsString())
        .doesNotContain(fixtures.privateMarkerOfOrderA()));
~~~

`withFixturePrincipal` **phải mô phỏng identity/authorities/tenant chính xác** theo authentication implementation; không dùng `@WithMockUser` mặc định rồi tin là đủ khi code cần custom principal. Đoạn trên không xác minh full JWT signature, gateway hoặc SSO flow; phải có tests phù hợp ở lớp đó.

Nếu response 403/404 nhưng handler không chạy do một filter sai hoặc URL fixture sai, **không tính là policy test PASS**. Cần positive control dùng cùng route/filter chain và biết nơi từ chối.

### 11.6. Kiểm thử field-level và mass assignment

Một negative test có thể gửi request fixture với trường không được phép:

~~~json
{
  "customerNote": "Fixture note",
  "ownerUserId": "user-B",
  "tenantId": "T-B",
  "paymentState": "PAID"
}
~~~

Kỳ vọng theo API contract có thể là:

- **Strict DTO:** từ chối request chứa unknown/forbidden fields và không cập nhật bất cứ trường nào.
- **Filtered DTO:** chỉ xử lý `customerNote` nếu policy cho phép, bỏ qua field không được phép một cách rõ ràng, có audit/response thích hợp.

Đừng mặc định phải dùng 400 hay 403 cho mọi trường; điều quan trọng là **server không thay đổi owner/tenant/payment state** bởi client không có quyền. Test phải đọc state trước/sau và xác minh cả response DTO không lộ field.

### 11.7. Kiểm thử list, count và pagination

Fixture có hai đơn T-A, một đơn T-B. Khi A list:

~~~text
Expected rows = only ORD-A101 and ORD-A102
Expected totalCount = 2 (under example policy)
Forbidden rows = ORD-B201
Sort/pagination = applied after authorization scope
~~~

Thử nhiều page sizes/sort keys/filters được phép để phát hiện việc query list lọc sai so với endpoint đọc một object. Nếu app có sharing hoặc cross-team read, expected set phải tính theo grants thật. Không truy vấn ID của người dùng thực hoặc exhaust dữ liệu của tenant production.

### 11.8. Property-based và contract testing

Thay vì chỉ hard-code một ID, có thể tạo **nhiều fixture ngẫu nhiên trong bộ dữ liệu thử cô lập**:

~~~text
For all principal U and resource R in synthetic fixtures:
  if not Policy.allows(U, "read", R):
    API must not return unauthorized R data.

For all forbidden fields F in synthetic update requests:
  persisted_state(F) must not change.

For all denied state transitions:
  no durable side effects should be committed.
~~~

Đây là **invariant để triển khai property-based tests**, không phải mã có thể chạy ngay. Bộ sinh fixture phải giữ quan hệ owner/tenant/sharing thật, có giới hạn độ dài/thời gian và reset state. Test không được “đoán” object IDs ngoài scope.

### 11.9. Concurrent tests và trạng thái sau khi revoke

Các case nâng cao cần môi trường kiểm thử kiểm soát được thời gian:

- Chuyển owner giữa check và update; kỳ vọng không có write trái quyền tại commit theo policy.
- Thu hồi membership, test request mới sau propagation budget của token/cache.
- Revoke sharing grant trong lúc export job đang queue/chạy.
- Login lại sau thu hồi role, tránh reuse claim cũ ngoài hạn.
- Đổi trạng thái order từ `SUBMITTED` sang `CANCELLED` ngay trước approve.

Không biến testcase thành stress test/DoS. Dùng concurrency nhỏ, controlled barriers hoặc transaction integration harness; phải có cleanup và stop conditions.

## 12. Xác minh runtime bằng ZAP và browser/API client

### 12.1. Vai trò của DAST trong bài toán AuthZ

**ZAP** quan sát và gửi các request HTTP trong phạm vi. Công cụ có thể hỗ trợ khám phá API, authentication context, request editing và testing phù hợp. Nhưng **ZAP không tự biết principal B có quyền đọc order A101 không**; việc đánh giá authorization cần **ma trận quyền nghiệp vụ, test accounts, fixtures và assertions**.

Đừng xem một active scan chung “0 alerts” là bằng chứng BOLA đã được vá. Một passive header check không thay thế test owner/tenant boundary.

### 12.2. ROE và chuẩn bị

Trước khi gửi request:

1. Xác nhận owner, môi trường staging, URL/API scope, thời gian, account test và rate budget.
2. Tạo **hai user/tenant fixture độc lập** với dữ liệu không nhạy cảm.
3. Xác định method read-only làm baseline; thao tác ghi cần rollback.
4. Xác định cơ chế auth: session cookie, token, SSO, CSRF và MFA nếu liên quan.
5. Xác nhận WAF/ingress và những đường test có quyền, không tìm cách bypass production controls.
6. Chuẩn bị nơi lưu **evidence đã che token/cookie/body chứa PII**.
7. Xác định test nào không thể thực hiện an toàn và ghi `NOT_EXECUTED`.

### 12.3. Tách hai session đúng cách

Hai tab trong cùng browser profile thường **dùng chung cookie jar**. Để kiểm tra A/B, dùng hai session contexts hoặc test clients riêng đã được owner cấp, tránh authentication state vô tình trộn. Khi dùng ZAP, xác minh requests A/B thực sự mang **credential tương ứng**, không chỉ đổi tên user trong một metadata header.

Một test record có thể ghi:

~~~yaml
authz_test:
  test_id: "BOLA-NEG-01"
  environment: "authorized-staging"
  route: "GET /api/orders/ORD-A101"
  principal: "fixture-user-B"
  tenant: "T-B"
  owns_resource: false
  expected_decision: "DENY"
  credential_value_logged: false
  positive_control: "B can read ORD-B201"
  negative_control: "B cannot read ORD-A101"
  verified_application_handler: true
  observed_result: "no unauthorized data"
  verdict: "PASS_FOR_THIS_CASE"
~~~

Đây là **mẫu kết quả giả định**, không phải lần quét đã thực thi. Chỉ đánh `verified_application_handler: true` khi có bằng chứng thực từ routing/app trace hoặc integration.

### 12.4. Runbook 8 bước xác minh BOLA đã sửa

**Bước 1 — Chốt build và policy.** Ghi commit, image digest, config, app policy và object fixtures A/B. Xác minh fix đã deploy đúng environment.

**Bước 2 — Baseline A→A.** A đọc ORD-A101 thành công qua route chính thức; kiểm tra JSON/body đúng và dữ liệu fixture.

**Bước 3 — Baseline B→B.** B đọc ORD-B201 thành công; điều này chứng minh credential B và route handler hoạt động.

**Bước 4 — Negative B→A.** Trong test được cấp phép, B yêu cầu ORD-A101; kiểm tra response không có dữ liệu T-A. Không suy chỉ từ status code.

**Bước 5 — Negative A→B.** Tương tự với A và ORD-B201, theo policy không sharing.

**Bước 6 — Đường phụ.** Kiểm tra list/search, nested resources, batch, export/download hoặc legacy API nếu được duyệt và cùng root cause.

**Bước 7 — Side effects và field.** Với method có mutation, dùng fixture an toàn để kiểm tra DB state không đổi khi DENY, response không có internal fields.

**Bước 8 — Evidence/cleanup.** Ghi test IDs, role, resource fixture, expected/observed, quyền và môi trường; hủy test sessions/jobs, xóa dữ liệu thử phù hợp.

**Một request không đủ để kết luận mọi chức năng đã vá.** Kiểm thử có thể tìm ra một bug trên path này, nhưng coverage phải gắn từng operation/route/transport.

### 12.5. So status code với nội dung và nguồn phản hồi

| Quan sát | Giải thích có thể | Cần làm |
| --- | --- | --- |
| HTTP 200 + JSON chứa order A trong phiên B | Nghiêm trọng nếu policy cấm | Xác minh principal/fixture/server source, báo owner |
| HTTP 200 + HTML login | Session/setup hết hạn hoặc SPA fallback | `AUTH_SETUP_FAILED`, không kết luận |
| HTTP 403 do WAF | Request bị chặn ở edge, object policy chưa chạy | `BLOCKED_BY_WAF`, chưa đánh giá handler |
| HTTP 404 đúng policy, B→B 200, A→A 200 | Có thể là denial hợp lệ | Xác minh không lộ data và nguồn response |
| HTTP 401 cho cả A→A và B→B | AuthN setup sai | Sửa test credential/config |
| HTTP 429 hoặc 503 | Quota/infra, không phải AuthZ evidence | Dừng theo ROE, phân loại setup |
| GraphQL HTTP 200 + errors/accessDenied | HTTP 200 không chứng minh resolver thành công | Đọc GraphQL errors/data per field |
| gRPC HTTP 200 + `PERMISSION_DENIED` | RPC bị từ chối dù transport status 200 | Đọc gRPC trailers/status |
| GET bị từ chối nhưng export job vẫn trả dữ liệu | Fix chưa đầy đủ | Kiểm tra route/export owner, scope và artifacts |

Nếu gặp dữ liệu thật không thuộc quyền, **dừng mở rộng test**, không tìm thêm object IDs để tăng số mẫu; lưu bằng chứng tối thiểu đã redacted và thông báo owner theo quy trình.

### 12.6. ZAP không thay thế static review cho bypass đường nội bộ

ZAP có thể xác minh endpoint HTTP thấy được, nhưng nếu một business method còn được gọi bởi **gRPC, scheduled job, event handler hoặc GraphQL resolver**, HTTP scan không tự bao phủ các đường này. Cần code review, method-level policy tests và integration harness tương ứng. Báo `COVERAGE_INCOMPLETE` nếu không thể kiểm tra.

### 12.7. Kiểm tra fix với negative assertions thay vì chỉ “không thấy alert”

Một testcase hoàn thành phải có:

~~~text
baseline_valid = true
request_reached_expected_application_path = true
actor_and_resource_fixture_verified = true
expected_policy_decision = DENY
observed_private_data_disclosure = false
observed_out_of_scope_side_effect = false
artifact_build_verified = true
result = PASS_FOR_THIS_AUTHORIZATION_CASE
~~~

Nếu một điều kiện quan trọng không xác minh được, ghi **TEST_INCOMPLETE**, không gắn `PASS` cho trường hợp đó.

## 13. SAST Semgrep/CodeQL: tìm thiếu guard và chứng minh giới hạn

### 13.1. Quy tắc tĩnh giúp tìm điểm review, không tự chứng minh BOLA

Một rule Semgrep **rộng, cố ý chỉ là heuristic** để tìm repository lookup theo ID:

~~~yaml
# Chỉ để minh họa và kiểm thử rule; không đưa thẳng vào blocking CI.
rules:
  - id: java-object-lookup-authz-review
    languages: [java]
    severity: INFO
    message: >-
      Kiểm tra object-level authorization trước khi dùng hoặc
      trả entity được lấy theo ID.
    pattern: $REPO.findById($ID)
~~~

Nó có thể match:

~~~java
// Có thể lỗi: cần kiểm tra chính các lớp gọi / repository / RLS.
Order order = repository.findById(id).orElseThrow();
return OrderDto.from(order);
~~~

nhưng cũng match:

~~~java
// Có thể an toàn nếu canRead() thật sự enforce policy đầy đủ.
Order order = repository.findById(id).orElseThrow();
orderAccessPolicy.requireCanRead(verifiedActor, order);
return OrderView.forActor(order, verifiedActor);
~~~

**Không gắn cả hai là confirmed TP chỉ vì rule báo cùng pattern**. Nếu service có policy đáng tin trước output và không có path bypass, một cảnh báo của rule đơn giản có thể là **FP của heuristic**; nếu helper `loadByExternalKey()` làm cùng một lỗi mà rule không tìm thấy, đó có thể là **FN theo mục tiêu rule**.

### 13.2. Bộ fixtures để đánh giá precision của rule

| Fixture | Code/hành vi | Ground truth dự kiến |
| --- | --- | --- |
| P-01 | GET theo ID và trả DTO không guard | Positive nếu không có kiểm soát khác |
| P-02 | UPDATE theo ID, không kiểm tra owner/tenant | Positive |
| P-03 | BATCH chỉ kiểm tra quyền phần tử đầu | Positive |
| P-04 | Generic GraphQL node resolver bỏ policy object | Positive |
| N-01 | Scoped query theo principal và tenant đáng tin | Negative theo owner-only policy |
| N-02 | Load entity và policy service check trước serialize | Negative nếu guard thực sự đúng |
| N-03 | Public catalog object theo yêu cầu sản phẩm | Negative nếu không có data private |
| E-01 | RLS ở DB áp theo session context | Cần cấu hình và runtime evidence |
| E-02 | Service gọi từ Kafka worker với policy riêng | Cần xem workload/delegation |
| E-03 | `findById` trong test-only profile | Cần xác định deployment relevance |

Trong rule QA, **positive fixture** phải tạo match ở code sai, **negative fixture** không match ở code đúng nếu rule được thiết kế với ngữ cảnh đủ mạnh. Với heuristic cố ý rộng, có thể giữ `INFO/needs review` thay vì gate và điều chỉnh model theo kinh nghiệm.

### 13.3. Nguy cơ bỏ sót do framework và permission helpers

Một dự án có thể dùng:

- `@PreAuthorize("@orderPolicy.canRead(#id, authentication)")`.
- Spring Data repositories với `@Query` scoped theo principal.
- AOP interceptors hoặc declarative permission annotations tùy biến.
- Row-level security trong database.
- Policy engine ngoài service.
- Query DSL, generated mapper hoặc repository wrappers.

Scanner phải hiểu **đúng semantics** hoặc ghi mô hình chưa hỗ trợ. Chỉ dựa vào **tên hàm** `authorize()`, `secure()`, `findAccessible()` để suppress alert là nguy hiểm: tên không chứng minh logic đã được thực thi và đủ phạm vi.

### 13.4. CodeQL data-flow giúp gì?

**CodeQL** có thể dùng để phân tích luồng dữ liệu và đường call:

1. **Source:** client-controlled object reference (`@PathVariable`, `@RequestParam`, GraphQL args, Protobuf request fields).
2. **Entry point:** controller/resolver/RPC handler/event consumer.
3. **Transfer path:** service, mapper, repository, helper functions.
4. **Sensitive operation:** lấy entity, serialize private DTO, mutate DB, export, file download.
5. **Guards:** object/tenant access policy, scoped query, trusted security context.

Một vấn đề quan trọng: kiểm tra **sự thiếu vắng authorization guard** là dạng property phụ thuộc **control flow và policy semantics**, không thể tự suy ra chỉ từ một taint path. CodeQL có thể hỗ trợ tìm **đường không được kiểm soát theo mô hình** hoặc các sink bị ảnh hưởng, nhưng cần:

- Extract đúng Java modules/build.
- Model cho framework/custom wrappers và callbacks.
- Positive/negative query fixtures.
- Bằng chứng rằng guard bao phủ **mọi nhánh liên quan**.
- Review đối chiếu với integration/DAST tests.

Không khẳng định CodeQL query mặc định “phát hiện tất cả BOLA”. Mô hình data flow vững vẫn có thể bỏ sót **business relationship** chỉ owner biết.

### 13.5. CodeQL và sai dương/sai âm

| Quan sát | Cách triage |
| --- | --- |
| Query báo object ID chảy tới repository, service có scope/guard đúng | Có thể FP của query nếu guard model thiếu |
| Query không báo vì wrapper không được model | Coverage/model gap, có thể dẫn tới FN |
| Module gRPC không được extract | **SAST_COVERAGE_INCOMPLETE**, không được gọi “safe” |
| Query báo quyền sai trong một branch không deploy | Đánh giá active profile và code path |
| SAST không báo nhưng regression B→A lộ dữ liệu | **Confirmed runtime issue** và cập nhật SAST coverage/rule |
| SAST báo lỗi thật nhưng DAST bị WAF chặn | Giữ SAST evidence, ghi DAST chưa đánh giá |

Trọng tâm của chương **Khắc phục và xác minh** là **sửa policy ở server** và xác nhận behavior thay đổi, không chỉ thay rule để biến finding mất khỏi dashboard.

## 14. Quy trình khắc phục từ finding đến bản vá có thể xác minh

### 14.1. Bước 1 — Chốt finding và policy bị vi phạm

Ghi:

- Finding ID, category (BOLA/BFLA/BOPLA...), severity và nguồn Semgrep/CodeQL/ZAP.
- Service, URL/RPC, affected operation và các đường tương đương.
- Actor, resource, tenant, field, business state và policy expected.
- Commit, branch, version build, active profile, test environment.
- Bằng chứng **redacted** và giới hạn điều đã được kiểm chứng.

Không sửa code trước khi hiểu **quy tắc nghiệp vụ**: một policy owner-only cứng có thể làm hỏng chức năng chia sẻ hoặc audit hợp lệ.

### 14.2. Bước 2 — Truy nguyên nguồn lỗi và đường bypass

~~~mermaid
flowchart TD
    A["Finding BOLA / BFLA / property exposure"] --> B["Lập call graph từ adapter tới data/side effect"]
    B --> C["Xác minh verified identity + tenant context"]
    C --> D["Kiểm tra function/method permissions"]
    D --> E["Kiểm tra object/relationship/field policy"]
    E --> F["Liệt kê các đường truy cập tương đương"]
    F --> G["Chọn điểm thực thi quyền chung ở server"]
    G --> H["Viết tests policy positive + negative"]
    H --> I["Sửa code/query/DTO + transaction consistency"]
    I --> J["Chạy SAST/integration/DAST hợp lệ"]
    J --> K["Triển khai đúng artifact và xác minh lại"]
~~~

Cần hỏi liệu cùng logic được dùng trong:

- Controller REST khác, API version cũ.
- GraphQL resolver, gRPC method, WebSocket channel.
- Batch/export, asynchronous job, scheduler.
- Admin internal endpoint và mobile API.
- Search index, cache hoặc database view.

Không dừng ở việc đặt `if (userId == ownerId)` vào đúng một controller nếu repository/service tiếp tục được gọi từ nhiều nơi.

### 14.3. Bước 3 — Thiết kế sửa có thể chứng minh

Chọn một hoặc nhiều lớp:

1. **Authentication:** bảo đảm principal đã được xác minh, đúng audience/tenant context.
2. **Route permission:** kiểm soát chức năng ở filter/method security.
3. **Domain authorization:** subject–action–resource–context policy ở service.
4. **Data scope:** repository query/RLS theo tenant, owner và grants.
5. **Field-level:** request DTO, response projection, allowlist mutable fields.
6. **Transaction:** mutation chỉ sau authz và state checks; concurrency đúng.
7. **Delegation:** background jobs/worker giữ scope phù hợp.
8. **Audit:** ghi quyết định và policy reason codes đã redacted.

Không thêm phức tạp không cần thiết chỉ để có nhiều lớp: mỗi lớp phải có **rõ trách nhiệm và test**.

### 14.4. Bước 4 — Viết regression trước hoặc song song bản vá

Một chương trình ổn cần chứng minh **cả hai chiều**:

~~~text
ALLOW still works:
  A can read/edit own permitted order.
  M can approve valid order when not creator.

DENY works:
  B cannot read/update/export A's object.
  Customer cannot invoke approval function.
  Forbidden owner/tenant/payment fields do not change.
  No queued job/outbox event after denied mutation.
~~~

Với lỗi đã từng xảy ra, tạo một testcase **tái hiện trên fixture bị lỗi** và kiểm tra nó pass sau fix, không nhất thiết cố khai thác runtime thật. Test cần độc lập, reset dữ liệu và tránh flakiness do caches/timestamps.

### 14.5. Bước 5 — Review và kiểm thử về tính đúng đắn nghiệp vụ

**Security review** cần xem:

- Policy đúng với product requirements, không chặn use case hợp pháp.
- Ranh giới multi-tenant và relationships được phản ánh đầy đủ.
- Không tạo user/tenant spoofing qua request body/metadata.
- Query plan/performance phù hợp, không tải toàn bộ DB rồi filter.
- Không lộ dữ liệu qua exception/log/audit/response DTO.
- Không có bypass ở async/legacy API/streaming.
- Revocation, concurrency và cache behavior rõ ràng.

**Functional review** cần bảo đảm các luồng có quyền vẫn hoạt động: import/export hợp lệ, delegated access, audit/reporting, phê duyệt theo đúng trạng thái. Sửa lỗi mà vô tình deny mọi request có thể làm negative tests xanh nhưng **positive baselines thất bại**.

### 14.6. Bước 6 — Triển khai và retest đúng artifact

Ghi chuỗi provenance:

~~~text
Source commit       -> abc1234-fixed
CI build ID         -> build-fixture-077
Artifact image      -> sha256:<verified-digest>
Deployment          -> authorized-staging revision R8
Policy version      -> order-policy-r4
DAST/integration    -> test-run-AUTHZ-077
Result              -> verified for planned A/B cases
Unknowns            -> other transport paths if not tested
~~~

Tất cả giá trị đều là **placeholder giả định**. Một PR merged không chứng minh production đã chạy image mới; một ZAP test trên staging build A không chứng minh production build B đã sửa. Nếu artifact/deployment không khớp, ghi **VERIFICATION_NOT_APPLICABLE_TO_TARGET**.

### 14.7. Bước 7 — Đóng ticket đúng trạng thái

| Trạng thái | Khi nào dùng |
| --- | --- |
| **CONFIRMED_OPEN** | Lỗi thật, chưa có fix verified |
| **FIXED_IN_CODE** | Code đã sửa, chưa xác minh ở deployment mục tiêu |
| **FIXED_VERIFIED** | Fix đã được test phù hợp trên đúng artifact/environment |
| **NEEDS_INVESTIGATION** | Chưa đủ bằng chứng TP/FP hoặc policy còn mâu thuẫn |
| **FALSE_POSITIVE** | Đã chứng minh cảnh báo cụ thể sai, có rationale |
| **RISK_ACCEPTED** | Lỗi thật được risk owner duyệt phạm vi/expiry/controls |
| **MITIGATED** | Rủi ro được giảm; lỗi nguồn có thể còn |
| **COVERAGE_INCOMPLETE** | Một số method/role/transport chưa đánh giá |

Không chuyển finding thành **FALSE_POSITIVE** chỉ vì PR đã sửa, WAF chặn hoặc không có thời gian sửa. Ngược lại, không gọi một negative test không chạy được là “fixed verified”.

### 14.8. Bước 8 — Giám sát và kiểm tra drift

Sau release:

- Theo dõi `DENY` tăng đột biến có thể là policy regression hoặc client config sai.
- Monitor fail-open/policy engine timeout, cache decision staleness và membership revoke.
- Review thay đổi permissions, sharing models, new routes/RPC methods.
- Đảm bảo testing fixtures không bị xóa/mất tính đại diện.
- Tái mở khi một bypass mới hoặc code revert xuất hiện.

Không log nguyên credential, session hoặc dữ liệu nhạy cảm để đạt observability; phải cân bằng audit và privacy.

## 15. CI/CD: quality gate cho authorization theo đối tượng

### 15.1. Hai chiều đánh giá không thể gộp

**Chất lượng thực thi kiểm thử (execution quality):**

- Đã build/extract/scan đúng modules chưa?
- Account A/B, tenant fixtures, CSRF/session và URL có hợp lệ không?
- DAST request có tới đúng application handler không?
- Có kiểm tra đúng image digest/policy version không?
- Có bao nhiêu planned testcases **không chạy được**?

**Kết quả bảo mật (security result):**

- Với case hợp lệ, có unauthorized data/side effect không?
- Functional allow cases vẫn pass không?
- Object/field/function policy có regression không?
- Có confirmed finding nào vượt ngưỡng release policy không?
- Có exception được duyệt đúng scope/expiry không?

**0 alerts khi test không hợp lệ** không phải quality gate pass. **Tất cả negative trả 403** cũng không đủ nếu **positive đều trả 403**.

### 15.2. Pipeline đề xuất

~~~mermaid
flowchart TD
    A["PR đổi auth/policy/query/DTO"] --> B["Semgrep + CodeQL + source review"]
    B --> C["Unit policy tests + authz matrix fixtures"]
    C --> D["Integration tests: service/query/transaction"]
    D --> E{"Positive + negative assertions pass?"}
    E -->|Không| F["Triage failure hoặc security regression"]
    E -->|Có| G["Build artifact & deploy authorized staging"]
    G --> H["Verify commit/digest/policy version"]
    H --> I["ZAP/API client DAST với A/B fixture"]
    I --> J{"Setup + coverage có hợp lệ?"}
    J -->|Không| K["TEST_INCOMPLETE; ghi và khắc phục gap"]
    J -->|Có| L["Review finding, side effects, data disclosure"]
    L --> M["Release decision theo risk policy"]
    K --> M
~~~

Pipeline có thể chạy nhiều kiểm tra song song, không nhất thiết khóa mọi PR vì mọi heuristic SAST. **Chỉ gate bằng rule đã được review hoặc policy có tiêu chí rõ**, và luôn báo coverage.

### 15.3. Policy-as-code/CI example

~~~yaml
# Pseudoconfig về quality gate, không phải cú pháp chạy được.
authorization_security_gate:
  artifact:
    require_commit_and_running_digest_match: true
    require_policy_version_reference: true
  sast:
    require_semgrep_and_codeql_status: true
    require_coverage_of_relevant_java_modules: true
  tests:
    require_positive_functional_baselines: true
    require_negative_object_access_tests: true
    require_negative_field_update_tests: true
    require_no_side_effect_for_denied_mutations: true
    require_list_and_export_scope_tests: true
    require_async_streaming_tests_if_present: true
  dast:
    environment: "authorized-staging"
    require_authentication_baseline: true
    require_correct_role_and_tenant_fixtures: true
    require_application_handler_reachability: true
  reporting:
    separate_findings_from_setup_errors: true
    report_coverage_by_action_resource_role: true
    redact_tokens_and_customer_data: true
    require_owner_review_for_exceptions: true
~~~

Các khóa là **mô tả một chương trình kiểm soát**, không phải tham số của ZAP/CodeQL/Semgrep. CI thực phải viết jobs/adapters tương ứng với sản phẩm và test framework đang dùng.

### 15.4. Đo coverage đúng đơn vị

Giả sử authorization matrix đã phê duyệt có:

| Phân nhóm | Planned cases | Evaluated cases | Chưa đánh giá |
| --- | ---: | ---: | ---: |
| Function permissions | 8 | 8 | 0 |
| Single-object read/update/delete | 12 | 10 | 2 |
| Property-level read/write | 8 | 7 | 1 |
| List/search/aggregates | 6 | 4 | 2 |
| Batch/export/jobs | 8 | 5 | 3 |
| GraphQL/gRPC/streaming | 4 | 1 | 3 |
| **Tổng** | **46** | **35** | **11** |

Tỷ lệ **valid execution coverage** của bộ test đã lập kế hoạch:

\[
\frac{35}{46}\times100\%\approx 76{,}1\%.
\]

Đây chỉ là **số minh họa**. Không gọi nó là “76,1% hệ thống an toàn” hoặc tự báo những trường hợp thiếu là PASS. Một gap trong chức năng xuất dữ liệu nhạy cảm có thể rủi ro hơn nhiều case đọc ít nhạy cảm.

Các metric hữu ích:

- **Authenticated baseline coverage:** có bao nhiêu role/session đã chạy đúng?
- **Object relationship coverage:** owner, tenant, sharing, parent-child, admin override.
- **Operation coverage:** read/update/delete/approve/export/list/batch.
- **Property coverage:** trường nhạy cảm trong request/response.
- **Transport coverage:** REST, GraphQL, gRPC, async, streaming.
- **Revocation/consistency coverage:** grant revoke, cache, concurrency.
- **Finding status:** confirmed/open, fixed verified, FP, accepted risk, needs investigation.

### 15.5. Suppression và acceptance không xóa lỗi thật

Nếu Semgrep heuristic báo FP cho một path có guard, có thể lưu **narrow suppression với evidence/reviewer**. Nếu một lỗi thật được tạm **risk accepted**, cần risk owner, scope, biện pháp bù, expiry và trigger review. Cả hai không làm thay đổi **kết quả security tests**.

Đặc biệt không thêm `@PreAuthorize("permitAll()")`, tắt rule, bỏ qua failing test hoặc sửa expected response từ DENY thành ALLOW **chỉ để CI xanh** khi product policy chưa thay đổi có phê duyệt.

## 16. Case study: từ BOLA trong API đọc đơn đến bản sửa có hồi quy

### 16.1. Hệ thống giả định và finding

Một dịch vụ `orders-service` quản lý đơn hàng của hai tenant T-A và T-B. API:

~~~text
GET /api/orders/{id}
GET /api/orders
PATCH /api/orders/{id}
POST /api/exports
~~~

SAST gắn một cảnh báo **lookup theo ID không rõ guard**, và integration test trên fixture có quyền phát hiện account B đọc được `ORD-A101` của A bằng method GET. Owner xác nhận chính sách **chỉ owner hoặc recipient được chia sẻ hợp lệ mới đọc được object**.

**Đây là ví dụ mô phỏng**, không có hệ thống thật được thử.

### 16.2. Nguyên nhân ban đầu

~~~java
// Đoạn code giả lập có lỗi:
@GetMapping("/{id}")
public OrderView getOrder(@PathVariable UUID id) {
    return mapper.toView(orderRepository.findById(id)
        .orElseThrow(NotFoundException::new));
}
~~~

Ở path này không có kiểm tra principal/tenant/owner/sharing trước khi tạo response. Nhưng để xác minh **finding kỹ thuật**, reviewer còn phải xem:

- Có guard ở filter/method/service/repository/RLS ngoài fragment không?
- `OrderView` có trường nhạy cảm không?
- Path có được deploy/đi tới handler ở đúng build không?
- Có role/tenant sharing exception theo policy không?

Trong case giả định, owner xác nhận **không có guard ở nơi khác** và test A/B chứng minh vấn đề. Kết luận **BOLA confirmed** trong phạm vi GET.

### 16.3. Fix sai: thêm role chung mà không đổi object policy

~~~java
// Chưa sửa BOLA nếu mọi user đều có ROLE_USER:
@PreAuthorize("hasRole('USER')")
public OrderView getOrder(UUID id) {
    return mapper.toView(orderRepository.findById(id)
        .orElseThrow(NotFoundException::new));
}
~~~

`ROLE_USER` vẫn cho B truy cập object của A. Tương tự, đổi URL ID sang UUID khó đoán **không** sửa access control logic. Điều cần sửa là **object-level decision**.

### 16.4. Fix đúng hướng: policy + query + DTO

Thiết kế mới:

~~~text
Verified principal from authentication
  → require ORDER_READ permission
  → derive verified active tenant
  → query resource with allowed tenant/owner or explicit grant
  → enforce context/relationship policy
  → map only authorized response fields
  → redacted authorization audit
~~~

Nếu chỉ owner-only:

~~~java
@Transactional(readOnly = true)
@PreAuthorize("hasAuthority('ORDER_READ')")
public CustomerOrderView readOrder(UUID id) {
    Actor actor = actors.currentVerifiedActor();
    Order order = repository.findByIdAndTenantIdAndOwnerUserId(
            id, actor.tenantId(), actor.userId())
        .orElseThrow(NotFoundException::new);
    return views.forCustomer(order);
}
~~~

Nếu có **sharing**, không bỏ luôn điều kiện tenant rồi gọi `findById`; phải xác định nguồn sharing grants đáng tin, policy read permissions, guest access và cross-tenant constraints. Cần tests **ALLOW khi được share** và **DENY khi revoke/missing grant**.

### 16.5. Regression test suite sau sửa

| Case | Trước bản sửa giả định | Sau bản sửa cần xác minh |
| --- | --- | --- |
| A đọc ORD-A101 | ALLOW | ALLOW |
| B đọc ORD-B201 | ALLOW | ALLOW |
| B đọc ORD-A101 | **Sai: ALLOW** | DENY/no private data |
| A đọc ORD-B201 | **Sai: ALLOW** | DENY/no private data |
| Auditor đọc trong scope được duyệt | Chưa rõ | ALLOW theo policy |
| Auditor đọc cross-tenant | Chưa rõ | DENY |
| List T-A | Có thể chứa record T-B | Chỉ trả authorized set/count |
| Update `ownerUserId` | Có thể mass assign | Deny/ignore theo contract, owner không đổi |
| Export dữ liệu tenant B từ A | Chưa kiểm tra | Deny/no artifact |
| Legacy v1/gRPC lookup | Có nguy cơ bypass | Dùng cùng object policy |

**Không tự gắn “PASS”** cho các hàng chưa thực hiện. Một PR sửa mỗi GET có thể vẫn còn lỗ hổng ở PATCH, list hoặc export; lúc đó fix **chưa đủ scope** và phải cập nhật finding/related findings.

### 16.6. Định nghĩa hoàn thành của một bản sửa

Đối với case này, `FIXED_VERIFIED` chỉ nên dùng khi:

1. Đã xác định root cause và sửa tại điểm enforcement phù hợp.
2. Positive flows vẫn hoạt động trên account/tenant fixture.
3. Negative A/B cases từ chối dữ liệu ngoài quyền.
4. List/count/export và update fields thuộc planned scope đều được test.
5. Không có side effect khi mutation bị DENY.
6. Các adapters liên quan đi qua cùng policy hoặc có tests riêng.
7. Fix đã deploy đúng commit/image digest, active profile và policy version.
8. SAST/DAST/integration results và gaps được ghi tách riêng.
9. Bằng chứng được redacted, owner/analyst đã review, test fixtures được dọn.

Nếu thiếu một số đường không thể test, có thể ghi **fix verified for evaluated scope, remaining coverage incomplete**, không tuyên bố toàn bộ hệ thống an toàn.

## 17. Bài tập tình huống để phân biệt khắc phục đúng và sai

Các bài tập đều sử dụng tài sản **giả định**. Với mỗi tình huống, hãy xác định **quyền nào cần kiểm soát, điểm enforcement và test nào chứng minh kết quả**.

### Tình huống A — Ẩn nút nhưng API vẫn cho phép

UI ẩn nút Xóa khi user không có role admin. API `DELETE /orders/{id}` chỉ dùng `isAuthenticated()`.

**Gợi ý:** đây là dấu hiệu **BFLA** và có thể **BOLA**. Cần kiểm tra permission delete ở server, owner/tenant/resource policy và state; test customer bị DENY, admin có quyền trên object hợp lệ được ALLOW, dữ liệu không bị xóa khi DENY.

### Tình huống B — UUID thay cho ID tuần tự

Sau finding BOLA, developer đổi `/orders/123` thành `/orders/6d...` và đề nghị đóng ticket.

**Gợi ý:** UUID giảm tính đoán được, không thay permission check. Cần kiểm tra subject–action–resource ở server và negative A/B fixtures có ID được biết hợp lệ trong môi trường test.

### Tình huống C — Role đã đúng, owner chưa đúng

Customer B có authority `ORDER_READ` và đọc đơn A vì repository chỉ `findById`.

**Gợi ý:** function-level permission đúng nhưng object-level authorization thiếu. Sửa service/scoped query theo actor và tenant/owner/share policy, thêm test B→A DENY.

### Tình huống D — Guard ở controller bị bypass bởi worker

Controller gọi `accessPolicy.canRead`, nhưng event consumer gọi trực tiếp repository và gửi dữ liệu đơn bằng email dựa vào ID trong job.

**Gợi ý:** policy phải ở service/domain path chung hoặc worker phải có PEP tương đương, ràng buộc actor/delegation context, kiểm tra quyền trước emit. Test async job fixture không gửi mail ngoài quyền.

### Tình huống E — Header `X-Tenant-Id` do client tự chọn

Backend lấy tenant từ `X-Tenant-Id` để scope SQL mà không kiểm tra membership của principal. User A đổi header sang T-B và kết quả chứa B.

**Gợi ý:** tenant header chỉ là **requested context**, không phải trust anchor. Verify membership, dùng tenant scope từ security context được chứng minh, kiểm tra cross-tenant negative tests và log không lộ data.

### Tình huống F — Truy vấn scoped chỉ owner làm hỏng sharing hợp lệ

Sau fix BOLA, endpoint chỉ dùng `findByIdAndOwnerId`. Customer C được share tài liệu D hợp lệ nhưng bị DENY.

**Gợi ý:** an toàn không có nghĩa deny tất cả. Phải thực thi policy owner **hoặc explicit sharing grant** đúng scope; thêm positive case C được share và negative case grant bị revoke, tránh mở toàn tenant.

### Tình huống G — GET đã sửa, LIST vẫn lộ

`GET /orders/{id}` kiểm tra owner. `GET /orders?customerId=B` dùng filter từ client và trả danh sách tenant B cho A.

**Gợi ý:** list/search phải áp server-derived scope **trước pagination/count**, không tin filter owner/tenant do client tự chọn. Test list/count không chứa dữ liệu hoặc aggregate của B.

### Tình huống H — Batch kiểm tra một object

`POST /orders/bulk-cancel` nhận danh sách gồm ORD-A101 và ORD-B201, chỉ kiểm tra quyền ORD-A101.

**Gợi ý:** kiểm tra từng object, xác định all-or-nothing hay per-item partial, test không có side effect với ORD-B201, rollback/events đúng.

### Tình huống I — Request body thay chủ sở hữu

`PATCH /orders/{id}` bind entity trực tiếp và chấp nhận `ownerUserId`, `tenantId` từ JSON.

**Gợi ý:** property-level authorization/mass assignment. Dùng request DTO allowlist, không cho client tự đặt authority-related fields, enforce object policy và test DB owner/tenant bất biến.

### Tình huống J — Response trả toàn entity

Customer có quyền đọc đơn của mình nhưng JSON còn chứa `fraudScore`, `internalNotes` và `paymentTokenRef`.

**Gợi ý:** object-level ALLOW chưa đủ; cần **read field policy/DTO projection**, tests các field nhạy cảm không xuất hiện, đồng thời giữ trường hợp hợp lệ không bị hỏng.

### Tình huống K — JWT còn role cũ sau khi bị thu hồi

Một user bị xóa khỏi nhóm nhưng access token cũ vẫn chứa role cũ; backend tin claim đến hết TTL.

**Gợi ý:** xác định contract revoke/TTL, tra membership cập nhật hoặc token revocation/short lifetime như policy. Test trạng thái sau revoke theo propagation budget; không tự nói JWT bị lỗi chỉ vì token còn dùng trong một khoảng mà contract chấp nhận.

### Tình huống L — Cache quyết định không chứa principal

Cache lưu `canRead(orderId)=true` sau request A. B dùng cùng ID được trả ALLOW từ cache.

**Gợi ý:** cache key thiếu subject/action/tenant và các policy inputs. Tắt cache sai hoặc thiết kế lại key/invalidation, test cache-warm A rồi B vẫn DENY.

### Tình huống M — Update check owner rồi transfer xảy ra

Request A đọc owner= A, sau đó order chuyển owner sang B trước update; thao tác A vẫn commit.

**Gợi ý:** xác định policy tại commit, dùng transaction/conditional update/locking, test concurrency an toàn để không có write trái quyền sau ownership transition.

### Tình huống N — Signed URL được phát khi chưa kiểm tra quyền

API cho user nhập file ID và lập signed URL tải file không kiểm tra ownership, dù object store có chữ ký và HTTPS.

**Gợi ý:** rủi ro phát hành capability token trái quyền. Kiểm tra user được phép tạo download URL cho file đó, TTL/scope/revocation và storage access; test negative không phát URL có quyền với file của B.

### Tình huống O — App trả 403 do WAF

Sau fix, DAST B→A nhận 403. WAF log cho biết request bị chặn trước controller, trong khi A→A cũng nhận 403.

**Gợi ý:** **TEST_INCOMPLETE/BLOCKED_BY_WAF**, không thể kết luận object-level policy đã hoạt động. Cần kiểm tra bằng integration test hoặc test path được owner cấp; không bypass production WAF.

### Tình huống P — Method security bị self-invocation

Service method `approve()` có `@PreAuthorize` nhưng được gọi trực tiếp từ một method khác trong cùng bean, không qua Spring proxy theo cấu hình.

**Gợi ý:** annotation không bảo đảm interceptor chạy trong self-invocation; xem thiết kế bean/boundary và test, đặt authorization check không thể bypass ở domain service, review AOP/AspectJ nếu liên quan.

### Tình huống Q — Manager tự duyệt đơn do mình tạo

Manager có authority `ORDER_APPROVE` nên hệ thống cho phép tự phê duyệt, trái nguyên tắc segregation of duties.

**Gợi ý:** role là điều kiện cần chứ chưa đủ. Kiểm tra creator/approver, tenant, state, amount threshold và transaction; test manager khác approve được, tự approve bị từ chối.

### Tình huống R — Export qua worker không revalidate

User A tạo export khi còn quyền, rồi bị thu hồi membership trước khi job chạy. Worker xuất dữ liệu và tạo download URL vẫn dùng được.

**Gợi ý:** xác định **policy tại lúc enqueue/execute/download**, TTL và revoke semantics. Nếu contract yêu cầu revalidate, đây là regression; triển khai kiểm tra tại mốc phù hợp. Không mặc định mọi hệ thống bắt buộc hủy job cũ nếu business policy đã phê duyệt snapshot.

### Tình huống S — GraphQL trả dữ liệu qua nested resolver

Resolver `order(id)` có object guard, nhưng `customer(id){orders{...}}` gọi repository trực tiếp không scope tenant.

**Gợi ý:** cần common domain policy/scoped query ở nested resolvers và service, field-level permissions, tests cho aliases/nested paths trong phạm vi. Sửa một resolver chưa đủ.

### Tình huống T — Không còn Semgrep alert nhưng test B→A vẫn lộ

Developer đổi code khiến heuristic `findById` không match; integration test negative vẫn thấy B nhận ORD-A101.

**Gợi ý:** lỗi vẫn là **confirmed**; rule không phát hiện có thể là **FN/model gap**. Sửa server policy, bổ sung rule fixtures, không đóng “fixed” theo scanner count.

## 18. Checklist kiểm soát quyền tại server và theo đối tượng

### 18.1. Threat model và chính sách

- [ ] Có inventory các protected operations và object types.
- [ ] Đã phân biệt **authentication, function AuthZ, object AuthZ và field AuthZ**.
- [ ] Có actor/tenant/role/relationship/state policy được owner xác nhận.
- [ ] Quyền mặc định **DENY**, least privilege và fail closed khi policy không xác định.
- [ ] Business permission names gắn với operations, không chỉ HTTP verb.
- [ ] Có policy cho public objects, explicit sharing, delegation và admin override.
- [ ] Có xác định revoke/TTL/consistency và SoD nếu cần.
- [ ] UI role controls chỉ là UX, không thay server enforcement.

### 18.2. Principal và trust boundary

- [ ] Principal đến từ authenticated/verified context (session/token/mTLS) phù hợp.
- [ ] Client-supplied `userId`/`tenantId`/`role` không được tin nếu chưa kiểm tra membership.
- [ ] JWT/session dùng issuer/audience/expiry/signature và revoke policy phù hợp.
- [ ] Backend không tin tùy tiện custom metadata từ gateway hoặc service chưa xác thực.
- [ ] Internal jobs/queues có workload identity và delegation policy.
- [ ] Thay đổi tenant, role, sharing grant có cơ chế áp dụng và invalidation.

### 18.3. Enforcement và data access

- [ ] Mọi entry point REST/GraphQL/gRPC/worker có policy hoặc gọi service chung.
- [ ] Route-level/method-level permissions không thay thế object-level checks.
- [ ] Service kiểm tra owner, tenant, team, sharing, state và action tương ứng.
- [ ] Query list/search/pagination/count được scope theo verified principal.
- [ ] Batch kiểm tra mọi object và có atomicity/partial-result contract.
- [ ] Nested child thực sự thuộc parent và nằm trong scope.
- [ ] Export/download và signed URL được cấp phát/đọc đúng quyền.
- [ ] Database RLS, nếu có, được kiểm tra cùng pooling/session context.
- [ ] Không lộ dữ liệu hoặc thực hiện side effect **trước** authorization.

### 18.4. Field-level và workflow

- [ ] Không bind public request trực tiếp vào entity chứa owner/tenant/role nếu thiếu allowlist.
- [ ] Input DTO/FieldMask/PATCH chỉ cho sửa các thuộc tính được phép.
- [ ] Response DTO chỉ chứa những trường actor được quyền đọc.
- [ ] Validate nested/repeated/unknown fields, field presence và business constraints.
- [ ] Permission xét đúng workflow state và segregation of duties.
- [ ] TOCTOU/concurrency, versioning/lock/transaction được kiểm tra nếu ảnh hưởng quyền.
- [ ] Policy caches và response caches không chia sẻ ALLOW/PII giữa principal.

### 18.5. SAST, DAST và regression

- [ ] Semgrep/CodeQL được chạy trên module/rule/query/version đúng scope.
- [ ] Finding heuristic được xác minh theo guard/policy, không tự gọi TP.
- [ ] Có positive fixtures cho code lỗi và negative fixtures cho code an toàn.
- [ ] Có A/B tenant/owner baseline, test đúng API session/CSRF/role.
- [ ] Có negative tests cho read, update, delete, approve, list, batch, export, fields.
- [ ] Với deny operation, kiểm tra **không có durable side effect**.
- [ ] Có test sharing grant, revoke, cache, concurrent state và legacy paths khi cần.
- [ ] DAST/ZAP phân biệt HTTP 403 do WAF với app AuthZ, login page và rate limit.
- [ ] Không dùng credential ngoài quyền hoặc đối tượng của người dùng thật.
- [ ] Báo FP/FN/coverage gap và scan failure tách với confirmed findings.

### 18.6. CI/CD và xác minh khắc phục

- [ ] Có mapping **source commit → artifact/image digest → deployment → test run**.
- [ ] SAST scan có extraction/coverage diagnostics, không chỉ 0 alerts.
- [ ] Positive controls vẫn pass sau khi tăng kiểm soát quyền.
- [ ] Negative controls fail theo đúng policy và không lộ dữ liệu/side effects.
- [ ] Có quality gate và exception governance rõ ràng cho finding chưa sửa.
- [ ] Accepted risk (nếu có) có risk owner, scope, controls, expiry và review.
- [ ] Retest được chạy trên **đúng artifact có fix**, không chỉ local branch.
- [ ] Owner AppSec và application reviewer xác minh scope đã xử lý.
- [ ] Credentials/evidence được redacted, fixtures và sessions được dọn.
- [ ] Các API/transports chưa kiểm thử được báo **COVERAGE_INCOMPLETE**.

## 19. Nguồn tham khảo

Những tài liệu dưới đây cung cấp khái niệm và hướng dẫn kỹ thuật; cần đối chiếu với **phiên bản thư viện, engine và chính sách ứng dụng thực** trước khi áp dụng:

1. [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — phân loại API1 BOLA, API3 BOPLA, API5 BFLA và các rủi ro API khác.
2. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, kiểm tra quyền mỗi request, testing.
3. [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html) — kiểm tra quyền đối tượng và scoped data access.
4. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) — allowlist input fields và DTO.
5. [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — AuthN/AuthZ và API trust boundaries.
6. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — method annotations, enforcement và các ràng buộc proxy.
7. [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — route-level security và matcher rules.
8. [ZAP Documentation](https://www.zaproxy.org/docs/) — kiểm thử HTTP, contexts, authentication và findings.
9. [Semgrep Documentation](https://semgrep.dev/docs/) — static rules, positive/negative fixtures và triage.
10. [CodeQL Documentation](https://codeql.github.com/docs/) — data-flow, query modeling, extraction và query testing.
11. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nguyên tắc quản lý và kiểm soát quyền truy cập trong một chương trình bảo mật rộng hơn.

Các URL này là **tài liệu để tự học**, không phải bằng chứng một công cụ đã quét, một policy đã được phê duyệt hay code fragment đã được triển khai. Các ví dụ đều mang tính giáo dục; **không có request tấn công hoặc scan thực nào được thực hiện khi tạo bài**.

## Ghi nhớ

**Khắc phục BOLA/IDOR không phải đổi ID sang UUID, ẩn nút, thêm `ROLE_USER` hay đặt WAF.** Cần **thực thi quyền phía máy chủ tại mọi đường truy cập**: principal phải được xác minh; operation phải được phép; object phải thuộc owner/tenant/share scope hợp lệ; field và workflow state phải thỏa policy; request bị từ chối không được lộ dữ liệu hoặc tạo side effect. Với Spring Security, filter/method annotations giúp kiểm soát route và operation, nhưng **service policy, scoped repository query, DTO allowlist, transaction consistency và authorization ở async/streaming** mới hoàn thiện bảo vệ. Hãy dùng **Semgrep/CodeQL** để tìm đường có thể thiếu guard, **ZAP/integration tests** với fixtures A/B để xác minh hành vi, rồi báo rõ **TP/FP, chất lượng test, phạm vi và bản deploy**. Trong **CI/CD**, một bản sửa chỉ được coi là **FIXED_VERIFIED** khi cả **positive flows còn đúng** và **negative cases không truy cập được tài nguyên trái quyền**, trên đúng build/deployment đã được xác minh.
