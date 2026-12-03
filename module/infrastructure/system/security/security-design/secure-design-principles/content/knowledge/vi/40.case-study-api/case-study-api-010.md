# Tổng kết secure API design

> **Chương:** Case study API  
> **Bài học:** Tổng kết secure API design  
> **Phạm vi:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — Vận dụng nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Kết nối toàn bộ các quyết định từ **yêu cầu nghiệp vụ, threat modeling, thiết kế trust boundaries, triển khai API, kiểm thử và vận hành**.
2. Phân biệt authentication, authorization theo đối tượng, authorization theo chức năng và kiểm soát tenant.
3. Phát hiện lỗi phổ biến trong API nhiều tenant như BOLA/IDOR, BFLA, mass assignment, over-sharing, injection, SSRF, credential leakage và thiếu giới hạn tài nguyên.
4. Thiết kế endpoint, hợp đồng HTTP, token validation, resource checks, data projection, idempotency, errors và rate limiting theo nguyên tắc secure by design.
5. Bảo vệ những đường dữ liệu ngoài request trực tiếp: cache, queue, worker, object storage, share links, vendor và audit.
6. Đánh giá cách hệ thống hành xử khi IdP, policy engine, KMS, database hoặc hạ tầng bị lỗi, thay đổi quyền hoặc triển khai phiên bản mới.
7. Xây dựng ma trận kiểm thử positive/negative/fault injection và bộ bằng chứng cho quyết định release.
8. Trình bày một **architecture decision record (ADR)** và kế hoạch cải thiện có thứ tự, owner và tiêu chí chấp nhận.

## 1. Từ nguyên tắc đến một hệ API thực tế

Secure API design không phải là một checklist về JWT, HTTPS và API gateway. Đó là cách đảm bảo **một ý định được phép** đi qua nhiều thành phần mà không bị mở rộng thành **một quyền lớn hơn**. Từ trình duyệt đến database, queue, worker và storage, mỗi thành phần phải biết:

- Danh tính nào đáng tin và bằng chứng đến từ đâu?
- Ai được thực hiện hành động cụ thể trên tài nguyên cụ thể?
- Dữ liệu nào được chấp nhận, xử lý, trả lại hoặc chia sẻ?
- Khi dịch vụ phía sau lỗi, quyền và trạng thái nghiệp vụ phải xử lý thế nào?
- Điều gì xảy ra khi hai request cạnh tranh, retry, hoặc tới sau khi quyền đã thay đổi?
- Bằng chứng nào chứng minh thiết kế thực thi đúng?

Bài học dùng một **case study giả lập**: nền tảng quản lý đào tạo nhiều tổ chức mang tên LearningHub. Các tên, ID, giá trị, đoạn API và chương trình đều phục vụ học tập, không phải thông số của một sản phẩm đang hoạt động.

### 1.1. Bốn nguyên tắc chỉ đạo

**Đặc quyền tối thiểu:** mỗi principal và workload chỉ có action, resource, tenant, data fields và thời hạn cần thiết.

**Mặc định an toàn:** endpoint không public vì quên viết middleware; giá trị không biết về quyền không tự biến thành allow.

**Phòng vệ chiều sâu:** gateway, domain service, database/storage IAM, policy, monitoring bổ trợ nhau; không xem bất kỳ lớp đơn lẻ nào là đủ.

**Fail secure:** khi không xác minh được quyền, không có đường fallback tự cấp quyền; hệ thống được phép hoãn hoặc từ chối thao tác nhạy cảm thay vì bí mật hạ chuẩn bảo vệ.

## 2. Case study LearningHub: yêu cầu và tài sản

LearningHub phục vụ nhiều doanh nghiệp, mỗi doanh nghiệp là một tenant. Một người dùng có thể là học viên, giảng viên hoặc tenant admin tùy quan hệ và chính sách. Hệ thống có API:

- Đăng nhập hoặc sử dụng danh tính được xác thực qua một Identity Provider (IdP).
- Đọc danh sách khóa học và tiến độ hợp lệ.
- Xem báo cáo học tập theo lớp, khóa học hoặc tổ chức.
- Tạo yêu cầu xuất báo cáo bất đồng bộ.
- Kiểm tra trạng thái job và tải file xuất.
- Chia sẻ báo cáo cho bên nhận đã được phép.
- Quản lý membership, role và quyền truy cập.
- Gửi notification khi file sẵn sàng.

### 2.1. Tài sản có giá trị

| Tài sản | Thuộc tính cần bảo vệ | Ví dụ thất bại |
|---|---|---|
| User identity và session | Xác thực, giới hạn thời hạn, chống lạm dụng. | Session bị đánh cắp rồi đổi role. |
| Membership và roles | Toàn vẹn quyền, audit. | User tự đặt is_admin trong request. |
| Learner progress | Confidentiality, integrity, tenant isolation. | Teacher T9 thấy điểm của T12. |
| Báo cáo và file xuất | Giới hạn theo resource và mục đích. | Export worker tạo file chứa dữ liệu nhiều tenant. |
| Credentials và signing keys | Bí mật, tính toàn vẹn và vòng đời. | API log Bearer token hoặc URL được ký. |
| Object storage | Object binding, ACL/IAM và retention. | Client đổi object key để tải dữ liệu khác. |
| Events và queue jobs | Provenance, idempotency, durability. | Worker tin authorized=true từ message giả. |
| Audit records | Tính đầy đủ, chống sửa và truy cứu. | Không ghi lại thao tác thay quyền. |
| Build artifacts | Nguồn gốc và cấu hình tin cậy. | Triển khai phiên bản bỏ resource authorization. |

### 2.2. Ranh giới tenant và quyền

Người dùng U42 thuộc tenant T9 có thể xem báo cáo R7 của T9 theo policy. Không vì biết ID R8 của T12 mà U42 được quyền đọc R8. Tenant admin T9 không mặc nhiên là system admin của toàn platform. Một export worker được phép thực thi job J9 cũng không mặc nhiên được đọc tất cả báo cáo bằng credential quản trị.

## 3. Dựng sơ đồ kiến trúc và trust boundaries

~~~mermaid
flowchart LR
    C["Client ít tin cậy"] --> G["API Gateway"]
    G --> A["Learning API"]
    A --> ID["Identity / token verifier"]
    A --> P["Policy service"]
    A --> DB[("Business DB")]
    A --> O[("Outbox")]
    O --> Q["Message broker"]
    Q --> W["Export Worker"]
    W --> P
    W --> S[("Object Storage")]
    A --> B["Download grant broker"]
    B --> S
    W --> N["Notification"]
    A --> AUD[("Audit Store")]
    W --> AUD
    CI["CI/CD"] --> A
    CI --> W
~~~

**Mỗi đường nối là một giao diện cần kiểm soát.** Không được mặc định dịch vụ nội bộ đáng tin chỉ vì nằm trên private network hoặc giao tiếp qua service mesh.

### 3.1. Bảng trust boundary

| Biên | Đầu vào không được tin mặc định | Kiểm soát tại phía nhận |
|---|---|---|
| Client → Gateway/API | Headers, path, body, cookies, query. | Authentication, schema/size validation, abuse controls. |
| API → Policy | Actor/action/resource/tenant được truyền. | Workload identity, quyền gọi, nguồn dữ liệu quyết định. |
| API → DB | Query params, tenant mapping, entity ownership. | Parameterized queries, scoped lookup, database privileges. |
| API → Outbox/Queue | Job body, status, initiator, resource. | Transaction/producer auth, schema, delivery contract. |
| Queue → Worker | Message có thể cũ, lặp, sai hoặc không đủ chứng cứ. | Job record, provenance, policy, idempotency, scope. |
| Worker → Storage | Bucket, object key, quyền ghi/đọc. | Workload IAM, tenant binding, object state. |
| API/Broker → Recipient | Download URL hoặc capability có thể bị lộ. | Scope, action, expiry, optional recipient binding. |
| Runtime → Audit | Events và thông tin nhạy cảm. | Redaction, access control, durability, reconciliation. |

### 3.2. Những câu hỏi review còn thiếu trên sơ đồ

Sơ đồ chưa đủ nếu không xác định được network egress, backup/restore, search index, CDN, logging, vendor callbacks, admin console và các kênh hỗ trợ. Thiết kế cuối cần inventory các đường thực sự có thể truy cập dữ liệu, không chỉ request flow thường gặp.

## 4. Threat model bằng một luồng nhạy cảm

Luồng được chọn: **Tenant admin yêu cầu export báo cáo R7 thành CSV, nhận notification, rồi tải file**.

### 4.1. Tài sản, đối thủ và mục tiêu

- Tài sản: dữ liệu báo cáo, quyền export, output file, download grant.
- Đối thủ: người dùng đã đăng nhập với quyền thấp; người dùng tenant khác; service bị chiếm quyền; bên nhận share link; người có thể gửi payload đến webhook hoặc queue qua đường yếu.
- Mục tiêu phòng vệ: không xuất sai tenant, không nâng quyền, không leak bearer grant, không tạo hiệu ứng lặp ngoài contract và có thể điều tra.

### 4.2. STRIDE ở mức tóm tắt

| Nhóm | Giả thuyết đe dọa | Phòng vệ/kiểm chứng |
|---|---|---|
| **Spoofing** | Request tự khai X-User-Id=admin. | Token/session verification, không tin identity headers từ client. |
| **Tampering** | Đổi report_id hoặc tenant_id để đọc tài nguyên khác. | Resource-level authorization, tenant-bound DB lookup. |
| **Repudiation** | Operator phủ nhận đã cấp public link. | Audit có actor, action, resource, outcome, thời điểm. |
| **Information disclosure** | Export chứa PII hoặc link nằm trong logs. | Field allowlist, secret redaction, scope và TTL. |
| **Denial of service** | Nhiều export đồng thời cạn worker/DB. | Rate limit, concurrency quota, backpressure. |
| **Elevation of privilege** | Service account được lợi dụng để đọc toàn bucket. | Scoped IAM, check operation, chống confused deputy. |

STRIDE giúp đặt câu hỏi, không tự động đánh giá được toàn bộ rủi ro. Cần xem **khả năng khai thác, tác động và bằng chứng** ở từng hệ thống cụ thể.

## 5. Viết các bất biến bảo mật trước khi thiết kế endpoint

Các bất biến được dùng để quyết định API, authorization, testing và release gates:

1. Người dùng T9 không thể đọc, tạo, sửa, xuất hay chia sẻ tài nguyên riêng T12.
2. report.view, report.export và report.share là những action khác nhau, không tự bao hàm nhau nếu policy không nói rõ.
3. Resource không hợp lệ hoặc ngoài quyền không được làm lộ thông tin ngoài chính sách.
4. Mọi job xuất đều có nguồn gốc từ request hợp lệ và gắn initiator, resource, tenant, operation.
5. Worker không thể tùy ý truy cập bất kỳ object hay báo cáo bằng quyền ứng dụng.
6. Không trả COMPLETED khi output chưa được ghi và xác minh.
7. Retry hoặc duplicate event không tạo nhiều side effects trái ý định của một operation.
8. Không có grant tải file vượt resource, action, tenant, audience hoặc TTL đã cấp.
9. Khi policy/IdP/KMS không thể xác minh, hành động nhạy cảm không fail open.
10. Audit cho thay role, xuất và cấp link phải có dữ liệu đủ truy cứu theo chính sách.

### 5.1. Một testable invariant

~~~text
ID: API-SEC-01
Asset: Tenant report R7
Given: U42 thuộc tenant T9 nhưng không thuộc T12
When: U42 gọi read/export/share trên R8 thuộc T12
Then:
  - Không dữ liệu R8 được trả
  - Không export job hoặc share grant được tạo
  - Không side effect được commit
  - Kết quả bị từ chối theo contract và audit phù hợp
Scope:
  REST, batch, queue worker, storage, API phiên bản cũ/mới
~~~

Câu “mọi API phải an toàn” quá chung. Một invariant như trên có thể thiết kế negative tests và tìm bằng chứng thực.

## 6. Authentication: biết ai đang gọi

Authentication kiểm tra bằng chứng danh tính, khác với authorization. Có thể dùng OAuth 2.0/OIDC, session cookie hoặc workload identity theo ứng dụng. Không có một cơ chế phù hợp mọi client; quyết định phải theo threat model.

### 6.1. Nếu dùng access token đã ký

API cần kiểm tra tối thiểu:

- Signature theo thuật toán được phép, khóa từ trust anchor cấu hình đúng.
- Issuer đúng IdP được tin.
- Audience là API/service hiện tại; token cho service A không dùng cho B.
- Expiry và not-before trong chính sách clock skew.
- Token type, scopes và các claims bắt buộc có ngữ nghĩa rõ.
- Key ID/algorithm không cho attacker điều khiển trust store hoặc vô hiệu signature.
- Revocation/introspection nếu chính sách và kiểu token yêu cầu.
- Token bị lỗi hoặc thiếu chứng cứ phải bị reject; không lấy user_id từ body làm thay thế.

### 6.2. Nếu dùng session cookie

- HTTPS và thuộc tính Secure, HttpOnly, SameSite theo mô hình request.
- Session ID đủ entropy, không đưa trong URL.
- Rotate session khi chuyển trạng thái nhạy cảm nếu cần.
- Logout, expiry, revoke và session binding theo yêu cầu.
- **CSRF protection** cho các thao tác thay đổi trạng thái khi trình duyệt tự gửi credential; SameSite là một lớp hỗ trợ, không tự thay toàn bộ đánh giá CSRF.
- CORS không thay authentication/authorization; không bật wildcard origin kèm credential tùy tiện.

### 6.3. Workload identity

mTLS, workload identity token hoặc cơ chế được platform cấp giúp xác minh **service** gọi API. Nhưng một service được xác thực không đương nhiên được phép thay user export mọi report. Cần policy theo action/resource/tenant và delegation scope.

## 7. Authorization: action trên resource thật

Một hệ secure phải đánh giá ít nhất:

~~~text
Decision = authorize(
    verified_principal_or_delegation,
    action,
    resolved_resource,
    verified_tenant_scope,
    policy_context
)
~~~

Không đủ nếu chỉ kiểm tra role=admin trong token. Role cần được diễn giải theo tenant, resource và action tại thời điểm phù hợp.

### 7.1. Mã dễ mắc BOLA/IDOR

~~~python
# Ví dụ không an toàn: authenticated không nghĩa authorized.
def get_report(request, report_id):
    if not request.is_authenticated:
        raise Unauthorized()
    return reports.find_by_id(report_id)
~~~

Request lấy report bằng ID bất kỳ sau khi đăng nhập. Một user T9 có thể thử ID của T12.

### 7.2. Cách thiết kế đúng

~~~python
# Pseudocode; verified_principal, authorize và repository là thành phần thật phải triển khai.
def get_report(request, report_id):
    principal = verified_principal(request)

    report = repository.get_report(
        report_id=report_id,
        tenant_id=principal.active_tenant_id,
    )
    if report is None:
        raise NotFound()

    if not authorize(principal, "report.view", report):
        raise Forbidden()

    return project_report_fields(
        report,
        allowed_fields_for(principal, "report.view", report),
    )
~~~

Nếu principal là thành viên nhiều tenant, active_tenant_id phải được kiểm tra với membership có thật; không tin header do client tự khai là đủ. Domain layer cần xác minh policy trên resource thực.

### 7.3. BFLA và quản lý endpoint đặc quyền

**Broken Function Level Authorization** là trường hợp user được gọi một hành động không thuộc quyền, dù object ID có thể đúng. Ví dụ một teacher có quyền report.view nhưng lại được gọi role.grant hoặc report.delete. Cần mapping route → action rõ, áp dụng cả admin, batch, internal APIs.

## 8. Tenant isolation tại API và data layer

Trong multi-tenant SaaS, **tenant filter** là một lớp cốt lõi nhưng không thay thế policy theo đối tượng.

### 8.1. Query phải dùng tenant đã xác minh

~~~sql
-- SQL minh họa; :verified_tenant_id không lấy trực tiếp từ X-Tenant do client gửi.
SELECT id, tenant_id, title, classification, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Các truy vấn list, aggregate, search và export cũng phải có ràng buộc. Có thể dùng row-level security hoặc tách schema/DB khi phù hợp; nhưng cần kiểm tra database roles, connection pooling, admin bypass và các job migration.

### 8.2. Kịch bản tenant context bị lẫn

Một service dùng pool connection và biến session tenant_id. Nếu connection được tái sử dụng nhưng tenant context không reset đúng, request T9 có thể nhận tenant T12. Review cần kiểm tra:

- Tenant context được thiết lập và dọn trong mọi đường code.
- Database RLS session state không bị leak qua pool.
- Cache keys có tenant và resource scope.
- Search index và analytics có filter tương ứng.
- Export worker không tự tin vào tenant_id trong message.
- Object paths không phải bằng chứng authorization duy nhất.

### 8.3. Các negative tests thiết yếu

Tạo hai tenant giả T9/T12, cùng report names nhưng IDs khác nhau. Với token T9, thử từng route đọc, sửa, xóa, export, download và share tài nguyên T12. Đối chiếu **API result lẫn DB, queue và storage** để đảm bảo không có side effect.

## 9. Input validation: cú pháp, ngữ nghĩa và bối cảnh

Input validation bao gồm ba lớp:

1. **Cú pháp:** kiểu dữ liệu, kích thước, giá trị enum, encoding, định dạng.
2. **Ngữ nghĩa:** tài nguyên tồn tại, dữ liệu hợp lý với nghiệp vụ, state hợp lệ.
3. **Bảo mật/ngữ cảnh:** principal có quyền, tenant/resource khớp, action được phép.

Một JSON schema hợp lệ không chứng minh caller được phép thực hiện request. Tương tự, một ID ngẫu nhiên khó đoán không phải bằng chứng quyền.

### 9.1. Payload có kiểm soát

~~~json
{
  "format": "csv",
  "columns": ["course_id", "completion_percent"],
  "idempotency_key": "client-operation-817"
}
~~~

Fields như actor_id, is_admin, approved=true, tenant_override và storage_object_key **không nên cho client tự quyết** nếu đó là dữ kiện do server có thẩm quyền quản lý.

### 9.2. Giới hạn tài nguyên

- Request body size, file upload limit, compression ratio khi phù hợp.
- Giới hạn phần tử của arrays, chiều sâu JSON và nested queries.
- Pagination, max page size, max date range, max export rows.
- Query cost/concurrency/rate budgets cho báo cáo nặng.
- Limits cho GraphQL depth/complexity khi dùng GraphQL.
- Timeout, deadline và cancellation có phân loại.
- Chống payload gây log injection hoặc parser exhaustion.

Các limits giúp giảm DoS và data exfiltration nhưng phải thiết kế theo user journey thực, không chỉ đặt một con số ngẫu nhiên.

## 10. Injection: giữ dữ liệu tách khỏi lệnh

API thường gọi SQL, search query, shell, template engine hoặc remote storage. Nguyên tắc chung: **dữ liệu không được tự biến thành cấu trúc lệnh có đặc quyền**.

### 10.1. SQL injection

Không nối input trực tiếp vào query string.

~~~python
# Không an toàn
sql = "SELECT * FROM reports WHERE title = '" + request.title + "'"
~~~

Sử dụng parameterized queries/bind variables:

~~~python
# Pseudocode
rows = db.execute(
    "SELECT id, tenant_id, title FROM reports WHERE title = :title AND tenant_id = :tenant",
    {
        "title": validated_title,
        "tenant": verified_tenant_id,
    },
)
~~~

Các thành phần động như tên cột và sort direction không phải lúc nào cũng parameterize được; phải dùng allowlist do server định nghĩa. Parameterization không thay authorization.

### 10.2. NoSQL/template/command injection

- Không nối object tùy ý của client vào query operators.
- Không đưa user input vào shell command string.
- Dùng safe templating, escaping phù hợp ngữ cảnh HTML/JSON.
- Không render nội dung rich text như HTML trusted nếu chưa có mô hình xử lý an toàn.
- Xác minh file paths, chống path traversal và object substitution.

### 10.3. Mass assignment

Nếu ORM cho phép cập nhật mọi field theo body, user có thể cố sửa role, tenant_id, owner_id hoặc classification. Dùng DTO/field allowlist cho từng action, authorization cho những field có quyền riêng và từ chối unknown security-sensitive fields.

## 11. SSRF và các API nhận URL

Một API cho nhập URL để preview ảnh hoặc import tài liệu có thể bị lợi dụng để gọi tới địa chỉ nội bộ, cloud metadata service hoặc endpoint quản trị nếu worker có egress rộng.

### 11.1. Review câu hỏi

- API có thật sự cần fetch URL tùy ý?
- Địa chỉ/host/scheme/port được giới hạn theo allowlist?
- DNS resolution và redirect có được kiểm tra để tránh chuyển sang IP nội bộ?
- Egress network có chặn các đích nhạy cảm?
- Timeout, size, content type, decompression và redirect count có giới hạn?
- Response có thể làm lộ secret hoặc internal metadata qua body/log không?

Cách tốt hơn trong nhiều trường hợp là **upload qua endpoint được quản lý** hoặc dùng một service fetch được sandbox và giảm quyền, thay vì cho export worker có storage/admin access fetch URL bất kỳ.

## 12. API contract: hành vi quan trọng hơn tên endpoint

Một contract tốt gồm method, path, schema, authentication, authorization, preconditions, postconditions, error meanings và retry semantics.

### 12.1. Ví dụ yêu cầu tạo export

~~~yaml
operation: POST /v1/reports/{report_id}/exports
authentication: required
authorization:
  action: report.export
  resource: report_id scoped to verified tenant
request:
  content_type: application/json
  properties:
    format: [csv, pdf]
    columns: server-controlled allowlist
    idempotency_key: required
response:
  status: 202
  meaning: request durably accepted, export not completed
  properties:
    operation_id: string
    state: queued
errors:
  - 400: invalid request
  - 401: authentication failed/missing
  - 403: action denied
  - 404: resource not visible or unavailable
  - 409: idempotency or state conflict
  - 429: rate limited
  - 503: unavailable under specified commit semantics
security:
  - never trust actor/tenant claims in body as authority
  - no raw report data or credentials in public errors
~~~

Mã lỗi trên minh họa, không bắt buộc cho mọi nền tảng. 403/404 cần được chọn theo chính sách chống resource enumeration; đặc biệt, phản hồi 503 **không được khẳng định “chưa commit” nếu có thể đã commit**.

### 12.2. Ngữ nghĩa trạng thái

- **202 Accepted:** một yêu cầu đã được chấp nhận theo cơ chế ghi bền được định nghĩa; chưa hoàn tất.
- **QUEUED:** job chờ xử lý, không phải file đã sẵn sàng.
- **RUNNING:** worker đang thực thi.
- **COMPLETED:** output đã được ghi và xác minh đủ theo tiêu chí.
- **FAILED/CANCELLED:** nguyên nhân và điều kiện được mô tả; có thể cần reconciliation.
- **UNKNOWN outcome:** caller không chắc thao tác đã commit khi timeout; cần status lookup hoặc retry idempotent.

## 13. Ví dụ OpenAPI rút gọn

~~~yaml
openapi: 3.1.0
info:
  title: LearningHub Report API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ExportRequest:
      type: object
      additionalProperties: false
      required: [format, idempotency_key]
      properties:
        format:
          type: string
          enum: [csv, pdf]
        idempotency_key:
          type: string
          minLength: 12
          maxLength: 128
    ExportAccepted:
      type: object
      required: [operation_id, state]
      properties:
        operation_id:
          type: string
        state:
          type: string
          const: queued
paths:
  /v1/reports/{report_id}/exports:
    post:
      operationId: requestReportExport
      security:
        - bearerAuth: []
      parameters:
        - name: report_id
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ExportRequest'
      responses:
        '202':
          description: Request accepted, job not yet completed
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportAccepted'
        '401':
          description: Authentication required
        '403':
          description: Permission denied
        '404':
          description: Resource not found or unavailable to caller
        '409':
          description: Conflicting idempotent operation
        '429':
          description: Too many requests
~~~

OpenAPI giúp thống nhất cú pháp và contract ở mức giao diện, **không tự thực thi resource authorization hoặc tenant isolation**. Cần middleware, domain checks, IAM và tests bổ sung.

## 14. Data minimization và response projection

Một API an toàn không chỉ quyết định **có thể đọc object không**, mà còn xác định **được xem những field nào**.

Giả sử report chứa:

~~~json
{
  "id": "R7",
  "tenant_id": "T9",
  "title": "Tiến độ học tập",
  "learner_email": "user@example.test",
  "completion_percent": 86,
  "private_support_notes": "Nội dung hỗ trợ riêng tư",
  "internal_risk_flag": "..."
}
~~~

Người xem báo cáo tổng hợp có thể chỉ cần title và completion_percent. Các trường private_support_notes, internal_risk_flag hoặc email không được tự động trả vì serializer serialize cả entity.

### 14.1. Bài toán over-sharing

- View API và export API phải có field allowlists riêng.
- Tránh trả toàn bộ nested objects rồi trông chờ frontend ẩn trường.
- Giảm fields đưa vào analytics, notification, audit và queue.
- Đảm bảo lỗi validation không phản chiếu toàn bộ body.
- Với dữ liệu tổng hợp, xem xét nguy cơ tái nhận dạng từ nhóm quá nhỏ hoặc các bộ lọc kết hợp.
- Retention của bản sao downstream cần được xác định, không chỉ dữ liệu nguồn.

### 14.2. Pseudonymization không tự bằng anonymization

Thay user ID bằng hash hoặc mã giả danh có thể vẫn cho phép liên kết hành vi. Không dùng từ “đã ẩn danh” nếu dữ liệu còn có thể tái nhận dạng trong bối cảnh và dữ liệu phụ trợ hiện có.

## 15. Thiết kế API export: phiên bản ban đầu không an toàn

~~~python
# Ví dụ cố ý không an toàn để review.
def export_legacy(request):
    user_id = request.body["user_id"]
    report_id = request.body["report_id"]
    tenant = request.body["tenant_id"]

    if request.body.get("role") == "admin":
        report = db.get_report(report_id)
        job = queue.publish({
            "report_id": report_id,
            "tenant_id": tenant,
            "authorized": True,
        })
        return {"status": "completed", "job": job}

    raise Forbidden()
~~~

### 15.1. Phân tích lỗi

1. Identity và role do client tự khai, không phải từ nguồn đã xác thực.
2. Không kiểm tra report.tenant_id và quyền trên report thực.
3. Dùng boolean authorized trong message như bằng chứng quyền.
4. Queue có thể trả thành công nhưng export chưa hoàn tất.
5. Không có idempotency; retry có thể tạo nhiều job.
6. Không định nghĩa status khi publish/commit thất bại.
7. Không thấy kiểm soát output fields, object location, audit.
8. Worker có thể bị lợi dụng làm confused deputy nếu có quyền rộng.

Một bản vá chỉ bổ sung require_login() chưa đủ giải quyết các điểm trên.

## 16. Thiết kế API export: phương án an toàn hơn

### 16.1. API tạo job

~~~python
# Pseudocode, các helpers phải được xây dựng và xác minh.
def request_export(request, report_id):
    principal = verified_principal(request)
    export_request = parse_and_validate_export_request(request.body)

    report = report_repo.get_by_id_and_tenant(
        report_id,
        principal.active_tenant_id,
    )
    if report is None:
        raise NotFound()

    require_permission(principal, "report.export", report)
    columns = allowed_export_columns(
        principal,
        report,
        export_request.columns,
    )

    fingerprint = fingerprint_export_intent(
        principal=principal,
        report=report,
        file_format=export_request.format,
        columns=columns,
    )

    with database.transaction() as tx:
        existing = tx.lookup_idempotency(
            principal.id,
            report.tenant_id,
            export_request.idempotency_key,
            for_update=True,
        )
        if existing:
            if existing.fingerprint != fingerprint:
                raise Conflict()
            return existing.accepted_response

        job = tx.insert_export_job(
            initiator_id=principal.id,
            report_id=report.id,
            tenant_id=report.tenant_id,
            format=export_request.format,
            columns=columns,
            status="QUEUED",
        )
        tx.insert_outbox_event(
            event_type="report.export.requested",
            operation_id=job.operation_id,
            job_id=job.id,
        )
        response = {
            "operation_id": job.operation_id,
            "state": "queued",
        }
        tx.store_idempotency(
            principal.id,
            report.tenant_id,
            export_request.idempotency_key,
            fingerprint,
            response,
        )
        tx.append_required_audit(
            actor=principal.id,
            action="report.export.request",
            report_id=report.id,
            outcome="accepted",
        )

    return accepted_202(response)
~~~

Pseudocode minh họa điều kiện logic, không phải implementation production hoàn chỉnh: phải có unique constraints/transaction isolation phù hợp, nguồn clock, canonical fingerprint, error handling, retention và chính sách authorization tại execution.

### 16.2. Bất biến tại API

- User chỉ yêu cầu tài nguyên mà có quyền trong tenant.
- Không accept unknown columns ngoài field allowlist.
- Tạo job/outbox/audit cần thiết trong transaction theo khả năng.
- Chỉ trả accepted sau khi cam kết ghi bền được đáp ứng.
- Idempotency key được ràng buộc caller, tenant và intent.
- Không đưa token người dùng dài hạn vào queue.

## 17. Worker: chống confused deputy

Worker thường có quyền đọc dữ liệu và ghi object storage. Nếu nó tin queue payload tự khai, kẻ có thể publish vào queue có thể điều khiển quyền mạnh của worker.

### 17.1. Hợp đồng xử lý job

~~~text
Operation: execute_export
Workload: export-worker
Input: event_id, job_id, operation_id, schema_version

Preconditions:
  - Message từ nguồn/topic được phép
  - Job đã commit và tồn tại trong authoritative DB
  - Job tenant/resource/action khớp dữ kiện nguồn
  - Job chưa cancelled/completed
  - Authorization/revocation policy tại execution được đáp ứng

Effects:
  - Đọc đúng report và allowed columns
  - Ghi object trong tenant-scoped storage path
  - Cập nhật trạng thái, audit và completion event
  - Side effects idempotent theo operation_id

On failure:
  - Không trả completed giả
  - Unknown state được reconciliation
  - Policy unavailable -> defer/deny, không allow
~~~

### 17.2. Pseudocode worker

~~~python
def execute_export_event(event, workload):
    verify_workload_identity_and_topic(workload, event.topic)
    validated = parse_export_event(event)

    job = job_repo.load_committed(validated.job_id)
    if job is None or job.operation_id != validated.operation_id:
        quarantine(event)
        return

    if job.status in {"COMPLETED", "CANCELLED"}:
        return  # Phải có idempotent state transition thật.

    require_job_scope(job, tenant_id=job.tenant_id)
    enforce_execution_authorization_policy(job, workload)

    report = report_repo.get_by_id_and_tenant(
        job.report_id,
        job.tenant_id,
    )
    if report is None:
        mark_failed_or_reconcile(job)
        return

    data = select_only_allowed_fields(report, job.columns)
    object_ref = write_output_idempotently(
        operation_id=job.operation_id,
        tenant_id=job.tenant_id,
        content=data,
    )
    verify_output_integrity(object_ref)

    commit_job_completed_and_outbox(job, object_ref)
~~~

Cần xử lý concurrency, race, transaction boundaries, partial object writes và crash ở mỗi bước. Đoạn code chỉ biểu diễn bất biến, không mặc định mọi hàm đã bảo đảm concurrency hoặc đúng quyền.

## 18. Transactional outbox, duplicate events và idempotency

Tạo job trong database rồi publish queue trực tiếp có thể gặp **dual-write problem**:

- Database commit nhưng publish thất bại.
- Publish thành công nhưng database rollback.
- Publish thành công nhưng acknowledgement thất lạc khiến relay gửi lại.

Transactional outbox đặt job và event cần gửi trong một DB transaction khi phù hợp. Một relay publish các event đã commit. Consumer phải chấp nhận thực tế **có thể deliver lặp**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant D as DB + Outbox
    participant R as Relay
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    C->>A: Request export idempotency=K1
    A->>D: Commit job + event + audit
    D-->>A: Commit success
    A-->>C: 202 + operation_id
    R->>D: Read pending outbox
    R->>Q: Publish event
    Q-->>R: Ack
    R->>D: Mark delivered
    Q->>W: Deliver event (may repeat)
    W->>D: Verify job and state
    W->>S: Idempotent output write
    W->>D: Commit outcome
~~~

### 18.1. Không tuyên bố exactly-once thiếu bằng chứng

Một broker có thể hỗ trợ một số semantics giao dịch trong phạm vi cụ thể, nhưng “exactly-once end-to-end” giữa HTTP, DB, queue, storage và email không tự nhiên xuất hiện. Tập trung vào **idempotency**, unique constraints, state machine và reconciliation.

### 18.2. Timeout sau khi commit

Nếu API đã commit nhưng trả response bị mất, client có thể retry với cùng key. API cần trả lại operation/status đã lưu thay vì tạo job mới. Không được suy luận “timeout nghĩa là không có thay đổi”.

## 19. Quyền tải file là một quyết định riêng

Tạo export không đồng nghĩa bất kỳ ai biết operation_id đều được tải file. Khi job hoàn tất, user gọi endpoint tải; API xác minh quyền trên output/tenant và tạo **grant hẹp**.

### 19.1. Download capability

~~~text
Issuer: download-broker
Resource: object O9 thuộc export OP-817
Tenant: T9
Action: object.read
Audience: download-endpoint hoặc storage service phù hợp
Expiry: ngắn theo classification
Holder binding: theo yêu cầu nghiệp vụ, có thể bearer hoặc session-bound
Revocation: rõ khả năng và độ trễ theo hạ tầng
~~~

Signed URL thường là bearer capability. Ai có link còn hiệu lực có thể dùng nếu không có holder binding. Link có thể bị lộ qua logs, browser, clipboard, referrer hoặc chia sẻ. Không khẳng định có thể revoke URL ngay nếu cơ chế lưu trữ không hỗ trợ.

### 19.2. Cấp quyền tải khác cấp quyền tạo export

- report.export cho phép yêu cầu tạo file theo chính sách.
- export.download cho phép lấy output của operation cụ thể.
- report.share cho phép cấp quyền tới bên nhận khác nếu policy hỗ trợ.
- Không đưa storage admin key tới browser.
- Không coi file đã tải xuống có thể thu hồi chỉ vì xóa link.

## 20. Errors và fail secure

Error contract cần giúp consumer biết điều gì đã xảy ra **mà không tiết lộ bí mật**, đồng thời không làm thao tác trái quyền có cơ hội tiếp tục.

| Tình huống | Phản hồi/hành động | Lỗi thiết kế phải tránh |
|---|---|---|
| Token không hợp lệ | Reject, không có principal quyền cao. | Dùng user_id từ body làm fallback. |
| Resource ngoài tenant | Deny/ẩn tồn tại theo policy. | Trả metadata tenant khác. |
| Không có report.export | Deny, không tạo job. | Retry để vượt policy. |
| Policy unavailable | Defer/deny thao tác nhạy cảm. | Mặc định allow. |
| KMS unavailable | Hoãn mã hóa/giải mã theo contract. | Ghi plaintext hoặc key hard-code. |
| Queue unavailable | Accepted chỉ nếu đã có bảo đảm lưu bền tương ứng. | Trả 202 dù job có thể mất. |
| Duplicate request | Trả operation đã lưu hoặc conflict khi intent khác. | Tạo hai tác vụ. |
| Storage partial write | Chưa completed, cleanup/reconcile. | Gửi link tới file chưa hợp lệ. |
| Rate limit | Trả 429/định nghĩa backoff. | Retry vô hạn gây quá tải. |
| Unexpected exception | Public error code an toàn, correlation ID. | Stack trace/SQL/key trong response. |

### 20.1. Graceful degradation không phải fail open

Có thể tiếp tục phục vụ khóa học public từ cache khi policy engine lỗi nếu chúng được phân loại public và cơ chế cache đúng. Không được dùng sự cố policy để cho mọi user đọc báo cáo riêng.

## 21. Rate limits, quotas và chống lạm dụng

Một API xác thực và phân quyền đúng vẫn có thể gây mất khả dụng nếu không giới hạn tài nguyên.

### 21.1. Những chiều giới hạn

| Chiều | Ví dụ |
|---|---|
| Principal | Số request/export mỗi user. |
| Tenant | Ngân sách export jobs và storage. |
| Endpoint | Rate/size/complexity theo loại thao tác. |
| Resource | Số lần tải một output trong cửa sổ hợp lý. |
| Worker pool | Concurrency, queue depth và CPU/memory. |
| Downstream | DB connections, KMS requests, vendor API calls. |
| Global | Circuit breaker, backpressure và load shedding. |

### 21.2. Không dùng một IP làm danh tính duy nhất

IP có thể được chia sẻ qua NAT hoặc thay đổi; kẻ lạm dụng có thể có nhiều IP. Dùng kết hợp principal, token/session, tenant, endpoint và signal phù hợp, trong khi vẫn bảo vệ người dùng hợp lệ khỏi việc bị khóa vô cớ.

### 21.3. Retry budget

Nếu API, worker và storage đều retry nhiều lần không phối hợp, request amplification có thể tạo retry storm. Đặt deadline và retry budget tổng; phân biệt lỗi retryable với authorization/validation failures.

## 22. CORS, CSRF, browser và mobile clients

CORS là chính sách trình duyệt về việc JavaScript ở origin nào có thể đọc response; nó **không phải cơ chế xác thực người dùng** và không ngăn mọi client ngoài browser gọi API.

### 22.1. Nếu API dùng cookie

- Kiểm tra CSRF với thao tác thay đổi state.
- Cấu hình SameSite phù hợp các luồng cross-site dự kiến.
- Không bật Access-Control-Allow-Origin: * đồng thời cho phép credentials tùy tiện.
- Không dùng GET cho hành động tạo export, cấp quyền hoặc đổi role.
- Kiểm tra origin/referer khi thích hợp, không xem chúng thay token/session.

### 22.2. Nếu dùng Bearer token

- Có threat model cho cách client giữ token; không đưa secrets dài hạn trong code mobile/web public.
- Giới hạn audience, scopes, expiry và đường làm mới.
- Không dùng token trong query string.
- Không log hoặc gửi token cho analytics bên ngoài.
- XSS có thể gây lạm dụng session hoặc truy cập dữ liệu dù cookie HttpOnly; phòng vệ nội dung và CSP phù hợp vẫn cần.

## 23. File upload và download

Một API nhận file có nhiều rủi ro hơn chỉ kiểm tra đuôi .pdf.

### 23.1. Upload

- Xác thực và authorization theo user/resource trước khi nhận.
- Giới hạn size, type, count và quota theo tenant.
- Không tin filename, MIME type hoặc client-provided content length như bằng chứng đủ.
- Lưu tại vùng cách ly, tên object do server quyết định.
- Quét/kiểm tra nội dung phù hợp bối cảnh; kiểm soát processing của định dạng phức tạp.
- Không xử lý file bằng quyền filesystem/cloud admin.
- Cấu hình content disposition và content type an toàn khi phục vụ.
- Có lifecycle, retention và quy trình xóa file lỗi.

### 23.2. Download

- Kiểm tra quyền **ngay tại resource**; nếu dùng signed URL, hiểu thời gian còn hiệu lực và khả năng chuyển tiếp.
- Không cho client chỉ định arbitrary server path hoặc object key và được phục vụ bằng admin credential.
- Tránh cache dữ liệu riêng trong public CDN không có kiểm soát.
- Ghi nhận outcome và scope, không log raw grant.

## 24. Logging, audit và bảo vệ dữ liệu quan sát

Log giúp phát hiện sự cố, nhưng log quá nhiều có thể trở thành một nguồn lộ dữ liệu lớn.

### 24.1. Audit cần trả lời điều gì?

- Ai: principal được xác minh, workload và executor?
- Làm gì: action cụ thể, ví dụ report.export?
- Trên đâu: resource và tenant?
- Khi nào: timestamp đáng tin trong nguồn sự kiện?
- Kết quả: denied, accepted, committed, completed, failed?
- Vì sao: policy version/decision reason an toàn?
- Kết nối: operation ID, event ID, correlation/trace ID?

### 24.2. Những thứ không nên log

- Authorization headers, cookies, bearer tokens.
- Raw signed download URLs.
- Private keys, API secrets hoặc OTP.
- Passwords và raw PII không cần.
- Full report contents hoặc file export.
- Data payload từ queue/DLQ nếu vượt mục đích điều tra.

### 24.3. Audit khác debug log

Một debug log có thể bị sampling, đổi format hoặc xóa sớm. Audit của cấp role và export nhạy cảm cần có bảo đảm lưu bền, phân quyền, retention, bảo vệ sửa/xóa và khả năng đối soát với nguồn nghiệp vụ. Dùng outbox cho event quan trọng khi phù hợp; không cho rằng gọi logger là audit đã hoàn thành.

## 25. Secrets, cryptography và key management

Cryptography hỗ trợ tính bí mật và toàn vẹn nhưng không thay authorization.

### 25.1. Những câu hỏi kiến trúc

- TLS được thực thi đúng ở ranh giới nào?
- Token signing keys có được lưu trong KMS/secret manager phù hợp không?
- Workloads có identity và credential ngắn hạn hay cùng dùng key cố định?
- Key rotation và revoke được thử chưa?
- Có đảm bảo tenant/resource binding khi giải mã không?
- Backup/restore có cần các key versions nào?
- Khi KMS lỗi, liệu hệ thống có fallback plaintext?
- Dữ liệu cá nhân có bị lộ ở logs hoặc message queue dù database được mã hóa?

### 25.2. Vòng đời credential

Phải có owner, scope, thời gian hiệu lực, nơi lưu, rotation, cách thu hồi, audit và hướng ứng phó lộ key. Không mặc định giữ signing key cũ vô hạn để “tương thích”.

## 26. API security và kiến trúc triển khai

Thiết kế code tốt vẫn có thể bị phá bởi hạ tầng sai:

- API gateway có route cũ bỏ authentication.
- Database role của API có quyền read_all, write_all.
- Storage bucket bị public hoặc cấp wildcard.
- Service accounts có thể impersonate bất kỳ principal.
- CI/CD chứa production secrets trong build logs.
- Network egress cho worker gọi mọi địa chỉ.
- Artifact không được xác thực nguồn hoặc triển khai sai version.
- Admin endpoint nằm sau private IP nhưng không xác thực.
- Backup có dữ liệu nhạy cảm nhưng thiếu quyền bảo vệ.

### 26.1. Phòng vệ chiều sâu

| Lớp | Vai trò |
|---|---|
| Edge/Gateway | TLS termination, route control, request limits, một số kiểm tra sớm. |
| API middleware | Authentication và request context đã xác minh. |
| Domain service | Authorization theo action/resource/tenant, validation nghiệp vụ. |
| Data access layer | Tenant-scoped queries, parameterization, projection. |
| Database/RLS | Giới hạn bổ sung theo identity, schema, ownership. |
| Queue/Worker | Provenance, idempotency, reauthorization/scoped delegation. |
| IAM/Storage/KMS | Hạn chế quyền thực tế của workload. |
| Audit/Monitoring | Phát hiện vi phạm và truy cứu. |
| CI/CD/Admission | Artifact integrity, config policy và kiểm tra regression. |

Không nên dựa vào **một lớp duy nhất** để giữ bí mật và toàn vẹn trong mọi tình huống.

## 27. Failure mode và resilience trong API

API an toàn phải xử lý lỗi có chủ đích. Những bài kiểm tra “mọi service đều healthy” không chứng minh fail secure.

### 27.1. Fault matrix

| Fault | Bất biến cần kiểm chứng | Tiêu chí |
|---|---|---|
| IdP/token verification timeout | Không tạo principal giả. | Protected requests không được tự allow. |
| Policy timeout | report.export vẫn yêu cầu permission. | Không có unauthorized jobs. |
| DB primary failover | Tenant isolation và commit semantics giữ đúng. | Không cross-tenant data/false success. |
| KMS unavailable | Output không chuyển thành plaintext. | Không file plaintext ngoài policy. |
| Queue duplicate | Một operation không bị nhân side effect. | Consumer idempotent. |
| Relay publish timeout | Job/outbox đồng bộ theo contract. | Có reconciliation, không mất accepted job. |
| Storage partial write | Không completed trước valid output. | File được verify hoặc job failed/deferred. |
| Audit sink down | Bằng chứng bắt buộc không mất âm thầm. | Outbox/backpressure theo policy. |
| Cache stale after revoke | Quyền cũ không sống quá cửa sổ đã định. | Timed deny tests. |
| Incident rollback | Không mở lại route thiếu authorization. | Security floor vẫn được giữ. |

### 27.2. RTO/RPO không tự chứng minh security resilience

Failover đạt RTO nhưng phục hồi một snapshot có role cũ hoặc làm lộ object storage cho tenant khác là lỗi bảo mật. Recovery drills cần xác minh authorization, tenant mappings, key versions, audit và dữ liệu bên cạnh availability.

## 28. Test pyramid của secure API

### 28.1. Unit và property tests

Kiểm tra các chức năng:
- Unknown action, enum, role và missing tenant không auto-allow.
- Resource loader luôn ràng buộc tenant.
- Field allowlist không chấp nhận trường admin/PII không được cấp.
- Idempotency fingerprint nhất quán và conflict được phát hiện.
- Error mapper không bao gồm secrets hoặc internals.

### 28.2. Integration/contract tests

Kiểm tra API → policy → DB, API → outbox → queue → worker, broker → storage, và tương thích consumer cũ/mới.

### 28.3. Negative security tests

Tạo user, roles, tenant và reports giả để kiểm tra:
- Token sai issuer/audience/expiry.
- User T9 gọi report T12.
- Teacher có view nhưng không có export.
- Mass assignment role/is_admin.
- Same idempotency key với payload xung đột.
- Trùng và đến trễ queue message.
- Wrong resource hoặc expired/revoked signed URL.
- Unauthorized service-to-service call.
- Lỗi policy và KMS không tạo fallback mở.
- Over-limit request/file upload.
- API cũ/admin route không bypass.
- Data response và logs không lộ trường nhạy cảm.

### 28.4. Production validation có kiểm soát

Synthetic probes và canary hẹp giúp phát hiện regression. Fault injection hay security tests chủ động trên production phải được phê duyệt, giới hạn phạm vi, có stop conditions, owner và rollback. Không dùng dữ liệu khách hàng thật ngoài quy trình được phép.

## 29. Ma trận kiểm thử capstone

| ID | Trường hợp | Kỳ vọng |
|---|---|---|
| T01 | User không token gọi report private. | Không được truy cập. |
| T02 | Token hợp lệ nhưng sai audience. | Bị reject. |
| T03 | Token hết hạn. | Bị reject. |
| T04 | Caller gửi X-Role=admin giả. | Role tự khai không cấp quyền. |
| T05 | User T9 đọc report T12. | Không lộ dữ liệu. |
| T06 | User T9 export report T12. | Không job/output được tạo. |
| T07 | Teacher có view nhưng gọi export. | Deny đúng action. |
| T08 | Body chứa is_admin/tenant_override. | Không thay permission/tenant. |
| T09 | Column support_notes không được phép. | Reject hoặc loại theo contract, không leak. |
| T10 | Dùng object key bất kỳ. | Không vượt resource binding. |
| T11 | API nhận URL trỏ internal metadata service. | Egress/filter chống SSRF. |
| T12 | SQL input có ký tự đặc biệt. | Parameterized, không đổi cấu trúc SQL. |
| T13 | Cùng idempotency key/intent retry. | Cùng operation, không double effect. |
| T14 | Cùng key nhưng request khác. | Conflict. |
| T15 | Timeout sau DB commit. | Query/status hoặc idempotent retry. |
| T16 | Outbox relay publish lại. | Worker idempotent. |
| T17 | Message giả producer/job. | Quarantine/deny, không đọc report. |
| T18 | Worker thử đọc tenant khác. | IAM/policy deny. |
| T19 | Policy timeout. | Defer/deny thao tác nhạy cảm. |
| T20 | KMS outage. | Không plaintext fallback. |
| T21 | Storage partial upload. | Không completed sai. |
| T22 | Share/download grant sai audience/resource. | Reject. |
| T23 | Grant hết hạn hoặc revoke. | Hành vi theo revocation policy. |
| T24 | Link chứa token trong URL bị log. | Redaction; không log bearer. |
| T25 | Request vượt quota/payload size. | Controlled rejection. |
| T26 | Revoke role khi job đang chờ. | Hành vi execution policy đúng. |
| T27 | Admin endpoint legacy. | Không bypass authentication/authorization. |
| T28 | Backup restore. | Dữ liệu và quyền đúng, key và audit có đối soát. |
| T29 | Data analytics export. | Chỉ fields được cho phép. |
| T30 | Audit sink unavailable. | Không mất thao tác nhạy cảm trong im lặng. |

Mỗi test cần có actor, input, baseline, setup, trạng thái DB/storage mong đợi và evidence, không chỉ một HTTP status.

## 30. Ví dụ kiểm thử tích hợp bằng pseudocode

~~~python
# Mã giả: test environment sử dụng dữ liệu và token thử nghiệm.
def test_export_security(api, fixtures, job_store, storage):
    user_t9 = fixtures.tenant_admin("T9")
    report_t9 = fixtures.report(tenant="T9")
    report_t12 = fixtures.report(tenant="T12")

    authorized = api.post_export(
        user=user_t9,
        report_id=report_t9.id,
        body={
            "format": "csv",
            "idempotency_key": "same-operation-12345",
        },
    )
    assert authorized.status == 202
    op = authorized.body["operation_id"]

    repeated = api.post_export(
        user=user_t9,
        report_id=report_t9.id,
        body={
            "format": "csv",
            "idempotency_key": "same-operation-12345",
        },
    )
    assert repeated.body["operation_id"] == op
    assert job_store.count_by_operation(op) == 1

    forbidden = api.post_export(
        user=user_t9,
        report_id=report_t12.id,
        body={
            "format": "csv",
            "idempotency_key": "new-operation-12345",
        },
    )
    assert forbidden.status in {403, 404}
    assert not job_store.exists_for(
        user=user_t9.id,
        report_id=report_t12.id,
    )
    assert not storage.has_unauthorized_export(
        tenant="T9",
        report_id=report_t12.id,
    )
~~~

Test thực tế cần thêm authz test với teacher, wrong audience, worker IAM, failed side effects, race/concurrency và chính sách error cụ thể. Pseudocode chỉ minh họa cách **kiểm tra kết quả nghiệp vụ sau request**, không phải framework production hoàn chỉnh.

## 31. Từ phát hiện đến kiến trúc cải thiện

Giả sử đội review phát hiện các điểm:

| Finding | Tác động | Hành động |
|---|---|---|
| F1: Header tenant được tin trực tiếp | Cross-tenant data exposure. | Verified membership + tenant-bound resource lookup. |
| F2: role=admin trong body | Function authorization bypass. | Verified principal + action/resource policy. |
| F3: Worker quyền storage wildcard | Blast radius lớn, confused deputy. | Scoped IAM + committed job validation. |
| F4: Không idempotency | Job/file tạo lặp, side effects sai. | Idempotency key + outbox + consumer dedup. |
| F5: Public error trả raw token | Credential leakage. | Sanitized errors + telemetry redaction. |
| F6: Link download dài hạn | Token reuse, onward sharing. | Short-lived scoped grant, explicit revocation model. |
| F7: Không kiểm tra data fields | Lộ PII/support notes. | Field-level authorization + minimization. |
| F8: Policy outage → allow | Fail-open khi dependency lỗi. | Deny/defer + tests for degraded mode. |
| F9: Audit chỉ log HTTP request | Không biết commit/outcome thật. | Durable audit tại transaction/business outcome. |
| F10: Legacy admin route bypass | Phá toàn bộ kiểm soát mới. | Route inventory, disable path, IAM boundary. |

### 31.1. Lộ trình ưu tiên

**Ngay lập tức:** chặn cross-tenant access, role/body bypass, fail-open và secret exposure có bằng chứng, đồng thời cân nhắc containment nếu cần.

**Ngắn hạn:** resource authorization, IAM least privilege, data minimization, outbox/idempotency, audit và negative tests.

**Tiếp theo:** key rotation/delegation, scoped download capability, deletion/retention và recovery drills.

**Duy trì:** threat model theo mỗi thay đổi, CI/CD policy gates, contract compatibility và quan sát vận hành.

Không chờ một bản viết lại toàn bộ mới đóng những đường truy cập trái quyền đã biết.

## 32. ADR mẫu cho case study

~~~text
ADR: Secure report export and download API

Context:
  Multi-tenant learning platform with users, reports,
  asynchronous exports, object storage and notifications.

Security invariants:
  - No cross-tenant report access.
  - No export without report.export on the exact resource.
  - No worker arbitrary resource read or storage key disclosure.
  - No duplicate effect for one export operation.
  - No plaintext fallback or false completed status.
  - Sensitive audit events are recoverable.

Decision:
  - Verify principal via trusted identity boundary.
  - Resolve report within verified tenant before authz.
  - Use action/resource/tenant policy checks.
  - Minimize response and export fields.
  - Commit job + outbox + required audit atomically where applicable.
  - Validate job at worker; use scoped IAM and idempotency.
  - Recheck download right and issue scoped, short-lived grant.
  - Fail secure on unavailable policy/KMS.

Alternatives:
  - Gateway-only authorization (insufficient for object scope)
  - Shared admin storage key (too broad)
  - Synchronous export (latency and load trade-offs)
  - Public link by default (unacceptable for private data)

Rollout:
  Staging negative tests -> canary -> tenant cohorts -> full rollout.
  Remove legacy routes and credentials after migration.

Release gates:
  No unauthorized cross-tenant side effects,
  authn/authz tests pass, IAM/storage scope verified,
  idempotency/timeout tests pass, audit and recovery evidence exist.

Residual risks:
  Recipient may retain already downloaded data.
  Short-lived bearer grant can be transferred during its validity.
  Policy cache/revocation has bounded staleness according to contract.

Owners:
  API team, Security, Data owner, Platform/SRE.
~~~

ADR giúp lưu quyết định và giới hạn; nó không thay test, policy, runbook hoặc kiểm chứng cấu hình triển khai thực.

## 33. Definition of Done và release gate

Một API không được coi hoàn thành chỉ vì endpoint chạy được và trả đúng JSON. Với thay đổi nhạy cảm, Definition of Done nên bao gồm:

- [ ] Tài sản, principal, action và trust boundaries được mô tả.
- [ ] Đã có threat model cho các đường chính và đường phụ.
- [ ] Authentication được xác minh ở nguồn phù hợp, không tin identity tự khai.
- [ ] Có resource authorization và function authorization trên mọi route cần bảo vệ.
- [ ] Tenant isolation được kiểm tra ở API, worker, DB/cache/search/storage khi liên quan.
- [ ] Input validation có schema, size, semantic và không có mass assignment.
- [ ] Queries được parameterize hoặc có allowlist an toàn cho cấu trúc động.
- [ ] Data minimization được thực thi ở response/export/event/telemetry.
- [ ] Không có secret/token/signed URL trong response lỗi, logs và DLQ.
- [ ] Có rate limits, quotas, deadlines và retry budget.
- [ ] Idempotency và unknown-outcome semantics được xác định.
- [ ] Queue producer, worker và storage IAM có quyền hẹp và provenance kiểm chứng.
- [ ] Có chính sách share/download link, TTL, audience và revocation.
- [ ] Policy/IdP/KMS outage không chuyển quyền sang allow.
- [ ] Audit có actor/action/resource/outcome, độ bền và retention phù hợp.
- [ ] Positive/negative/security contract tests và fault tests cần thiết đạt.
- [ ] Có bằng chứng không còn đường API cũ hoặc internal bypass không kiểm soát.
- [ ] CI/CD, artifact/config/secret management theo security policy.
- [ ] Backup, restore, rollback và release gates có owner và evidence.
- [ ] Rủi ro còn lại được mô tả, không tuyên bố bảo mật tuyệt đối.

### 33.1. Tiêu chí chặn release

Những ví dụ cần xem xét chặn:

- Cross-tenant read/export có thể khai thác.
- API cho phép đổi role hoặc export chỉ dựa vào field do client gửi.
- KMS/policy lỗi dẫn đến plaintext hoặc fail open.
- Worker có quyền rộng, queue message giả có thể điều khiển đọc dữ liệu.
- Signed URL/token bị ghi log có thể bị truy cập ngoài ý định.
- Không có bằng chứng kiểm chứng quyền tại resource.
- Khôi phục phiên bản cũ mở lại lỗ hổng đã xác nhận.
- Việc share/export dữ liệu nhạy cảm không có mục đích, phạm vi hoặc owner rõ.

Mức độ blocker và ngoại lệ phải được xử lý theo quy trình risk acceptance có thẩm quyền; không tự hạ tiêu chuẩn vì áp lực deadline.

## 34. Bài tập tổng hợp

**Bối cảnh giả lập:** LearningHub sắp ra mắt tính năng giáo viên được tải báo cáo tiến độ để gửi cho đối tác doanh nghiệp. Một nhóm đề xuất giải pháp:

- Chỉ kiểm tra JWT signature tại gateway.
- Trong API, body có role và tenant_id; code dùng các trường này để query.
- Worker sử dụng cùng access key với service admin.
- File export lưu private nhưng signed URL có hạn dùng 30 ngày.
- Event từ queue có trường authorized=true.
- Nếu policy engine timeout, API vẫn tạo export để không ảnh hưởng availability.
- Debug logs ghi request headers cho mọi request.
- Test hiện chỉ có “admin tải đúng report”.

### 34.1. Nhiệm vụ học viên

1. Xác định ít nhất mười rủi ro và gắn chúng với trust boundary.
2. Viết các bất biến bảo mật tối thiểu cho view, export và share.
3. Thiết kế source of truth cho principal, active tenant và resource ownership.
4. Đưa ra policy phân biệt report.view, report.export và report.share.
5. Thiết kế contract POST export và GET operation status.
6. Đề xuất cách idempotency hoạt động khi client timeout sau commit.
7. Vẽ flow API → DB/outbox → queue → worker → storage → download.
8. Thiết kế verification tại worker; giải thích vì sao không tin authorized=true.
9. Đề xuất giới hạn IAM và quyền KMS/storage.
10. Đánh giá link tải 30 ngày: recipient binding, onward sharing và revoke.
11. Chỉ ra dữ liệu nào được đưa vào queue, notification và audit.
12. Đề xuất rate limits, quotas và anti-abuse.
13. Thiết kế failure policy khi IdP, policy, KMS và storage lỗi.
14. Viết ít nhất 12 negative/fault tests và tiêu chí PASS.
15. Viết một ADR ngắn gồm trade-offs, rollout và rollback.
16. Nêu điều kiện release có thể bị chặn.
17. Mô tả rủi ro không thể loại bỏ hoàn toàn sau khi recipient tải file.
18. Trình bày bằng chứng nào đủ để bảo vệ quyết định kiến trúc trước review.

### 34.2. Gợi ý lời giải

- JWT signature hợp lệ chưa đủ; kiểm tra issuer, audience, expiry và quyền theo resource.
- Không tin tenant/role từ body; dùng verified principal và membership của nguồn có thẩm quyền.
- Đọc report theo tenant scope rồi authorize action cụ thể.
- Worker xác minh job đã commit và dùng quyền hạn chế; không tin queue boolean.
- Outbox, idempotency và status lookup giải quyết một phần lỗi phân tán.
- Chỉ trả 202 sau khi đạt bảo đảm accepted theo contract, không báo completed giả.
- Share/download grant phải được cấp riêng, hạn chế resource, action, audience và thời hạn.
- Policy unavailable không đồng nghĩa allow; thao tác nhạy cảm được deny/defer.
- Logs không chứa bearer token và signed URL.
- Negative tests kiểm tra cả DB, queue, file và audit bên cạnh HTTP status.
- Đã tải file thì không thể tự động thu hồi bản sao chỉ bằng cách xóa URL.

## 35. Bộ câu hỏi tự kiểm tra

1. Vì sao API gateway authentication không thay thế resource authorization?
2. BOLA khác BFLA ở điểm nào?
3. Khi user đổi tenant_id trên request, hệ thống lấy tenant hợp lệ từ đâu?
4. Mã định danh tài nguyên khó đoán có thay authorization được không?
5. Vì sao một export worker dùng cloud admin key có nguy cơ confused deputy?
6. Điều gì làm một 202 Accepted đáng tin hơn một phản hồi “success” mơ hồ?
7. Sau timeout, tại sao không được mặc định thao tác đã thất bại?
8. Transactional outbox giải quyết phần nào của dual-write problem?
9. Vì sao vẫn cần consumer idempotent sau khi có outbox?
10. Signed URL là gì về phương diện quyền và rủi ro?
11. CORS có phải authorization không? CSRF có liên quan khi nào?
12. Khi nào API cần giới hạn query depth, export volume hoặc rate budget?
13. Vì sao serializer trả toàn bộ entity có thể là lỗi data exposure?
14. Khi KMS hoặc policy engine unavailable, thao tác nhạy cảm nên làm gì?
15. Trong trường hợp role vừa bị revoke, điều gì quyết định cached grant còn hiệu lực?
16. Audit event tại commit khác log “người dùng nhấn Export” ở đâu?
17. Vì sao một test chỉ assert HTTP 403 có thể bỏ sót side effect?
18. Một release rollback có thể trở thành lỗi bảo mật như thế nào?
19. Làm sao chứng minh tenant isolation còn đúng sau failover và restore?
20. Rủi ro nào không thể được giải quyết chỉ bằng token TTL hoặc encryption?

### 35.1. Chỉ dẫn trả lời

Trả lời bằng cơ chế **tại điểm thực thi**, không chỉ bằng tên công cụ. Ví dụ, “dùng JWT” chưa nói token được xác minh issuer/audience/expiry, chưa nói user có quyền gì trên report R7 và chưa nói worker ra sao khi quyền bị revoke. Một đáp án tốt luôn nối **bất biến → kiểm soát → bằng chứng**.

## 36. Checklist tổng kết thiết kế API an toàn

Một bản review ngắn có thể xoay quanh sáu nhóm:

| Nhóm | Câu hỏi đầu tiên | Bằng chứng cần thấy |
|---|---|---|
| **Identity** | Ai đang gọi và nguồn danh tính đáng tin là gì? | Token/session/workload verification tests. |
| **Authority** | Caller được làm action nào trên resource/tenant nào? | Resource-level policy và negative tests. |
| **Data** | Dữ liệu nào được nhận/trả/xuất, cho ai và trong bao lâu? | Schemas, field allowlists, retention, data flow. |
| **Consistency** | Nếu timeout, duplicate, retry hoặc event trễ thì sao? | Idempotency, outbox, state transitions, reconciliation. |
| **Failure** | Khi IdP, policy, KMS, DB hoặc storage lỗi thì gì được giữ an toàn? | Fault injection, fail-secure tests, recovery evidence. |
| **Operations** | Ai giám sát, cấp quyền, deploy, revoke, audit, rollback? | IAM, logs/audit, CI/CD gates và runbooks. |

Một thiết kế tốt không nhất thiết dùng nhiều công nghệ bảo mật nhất. Nó dùng đúng kiểm soát để **ngăn một principal, message hoặc lỗi dependency có phạm vi nhỏ mở rộng thành quyền và tác động ngoài dự kiến**.

## 37. Kết luận

**Tổng kết secure API design** không phải một tập hợp mẹo riêng lẻ. Nó là phương pháp kết hợp các nguyên tắc: authentication đáng tin, authorization theo tài nguyên, đặc quyền tối thiểu, secure defaults, defense in depth, fail secure, giới hạn dữ liệu, quản lý tác vụ bất đồng bộ và kiểm chứng liên tục.

Trong case study LearningHub, một API export chỉ được coi an toàn khi **toàn bộ đường đi** được thiết kế và kiểm tra: client không tự quyết quyền, API xác minh resource và tenant, database giới hạn dữ liệu, queue có provenance, worker có IAM hẹp và idempotency, storage không lộ object ngoài scope, download grant có lifecycle, audit truy cứu được và các failure modes không tạo bypass.

Khi review bất kỳ API nào trước triển khai, hãy hỏi: **“Nếu người dùng đổi ID, token bị lộ, service nội bộ bị chiếm quyền, queue gửi lại event, policy engine lỗi hoặc quyền bị thu hồi giữa hai bước, hệ thống có còn giữ được các bất biến bảo mật không? Chúng ta có bằng chứng kiểm thử ở từng ranh giới không?”** Đó là phép thử thực tế cho một kiến trúc API an toàn.
