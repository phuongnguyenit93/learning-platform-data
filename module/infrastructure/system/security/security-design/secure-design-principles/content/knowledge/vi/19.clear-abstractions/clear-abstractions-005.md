# API biểu đạt rõ trust boundary

## 1. Vì sao một API tốt phải nói rõ ranh giới tin cậy?

Trong kiến trúc bảo mật, **trust boundary (ranh giới tin cậy)** là nơi dữ liệu, danh tính hoặc thẩm quyền đi từ miền có giả định tin cậy này sang miền khác. Một API chính là vị trí rất thường xuyên xảy ra sự chuyển giao đó: browser gửi JSON đến backend; Gateway truyền thông tin danh tính; service gọi database; worker nhận message; service ký chứng chỉ gọi KMS.

**Clear abstractions (trừu tượng rõ ràng)** yêu cầu giao diện và kiểu dữ liệu của hệ thống phản ánh đúng những bảo đảm bảo mật. Người đọc code nên phân biệt được:

- **Đầu vào không đáng tin** do caller điều khiển với **dữ liệu đã kiểm tra** từ nguồn có thẩm quyền.
- **Danh tính đã xác thực** với **quyền thực hiện hành động trên tài nguyên cụ thể**.
- **Yêu cầu nghiệp vụ** với **khả năng kỹ thuật của service** như ghi database, gọi KMS hoặc xóa file.
- **API công khai**, **API dành cho workload**, **API vận hành** và các điều kiện cho phép riêng của mỗi loại.
- **Lệnh được ủy quyền** với **lệnh chưa có quyền**; **đọc dữ liệu** với **tạo side effect**; **ALLOW** với **DENY/ERROR**.

Một API có tên `publish_grades(grade_id, is_admin)` cho phép caller tự truyền `is_admin=true` không thể hiện ranh giới đúng. Một API kiểu `publish_approved_grades(authorized_command)` có hợp đồng bắt buộc phải lấy `authorized_command` từ một điểm kiểm tra có thẩm quyền **diễn đạt ý định bảo mật tốt hơn**. Tuy vậy kiểu dữ liệu và tên hàm chỉ hỗ trợ cấu trúc; **việc cưỡng chế vẫn phải tồn tại ở runtime**.

### 1.1. Vấn đề thực tế

Một nền tảng đào tạo có REST API, worker tính điểm và KMS ký chứng chỉ. API công khai kiểm tra quyền; nhưng một internal method `IssueCertificate(student_id, payload)` có thể ký bất kỳ payload nào nếu caller kết nối tới được service. Do giao diện không phân biệt **“yêu cầu cấp”** với **“job cấp đã được phê duyệt”**, hệ thống dễ tạo đường đi vòng.

Trường hợp này không nhất thiết là lỗi thuật toán mã hóa. Nó là lỗi **abstraction**: API đã che mất điều kiện phải được chứng minh trước khi sử dụng đặc quyền.

### 1.2. Mục tiêu bài học

Sau bài này, người học có thể:

1. Thiết kế API làm rõ những trust boundaries giữa client, Gateway, service, worker, database và thành phần có đặc quyền.
2. Định nghĩa hợp đồng đầu vào/đầu ra có **provenance (nguồn gốc đáng tin)**, identity, resource scope và quyền cần thiết.
3. Phân biệt validation, authentication, authorization, business invariants, dữ liệu server-owned và runtime enforcement.
4. Dùng operation hạt mịn, type/DTO, command, capability và error semantics để giảm khả năng sử dụng sai.
5. Phát hiện confused deputy, BOLA/IDOR, giả mạo header, bypass internal endpoint, lỗi queue, cache stale và TOCTOU.
6. Viết security objectives, ma trận test và checklist để đánh giá quyết định API trước triển khai.

Bài học thuộc chương **Clear abstractions** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, tập trung đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi bảo vệ hệ thống, thu hẹp bề mặt tấn công và kiểm tra quyết định kiến trúc.

## 2. Một abstraction bảo mật “rõ” cần thể hiện điều gì?

Một trừu tượng bảo mật tốt không chỉ ẩn triển khai. Nó còn **công khai những điều kiện quan trọng mà người dùng API không được phép bỏ qua**.

| Thuộc tính | API mơ hồ hoặc nguy hiểm | API rõ ràng hơn |
| --- | --- | --- |
| **Danh tính** | `update(owner_id, payload)` với `owner_id` client tự khai | `update(principal: VerifiedPrincipal, resource, change)`. |
| **Quyền theo đối tượng** | `get_any_grade(id)` gọi được từ controller | `read_grade(authorized_scope, grade_id)` và kiểm tra tại PEP. |
| **Phân quyền vai trò** | `save(data, is_admin)` | `policy.authorize(actor, action, resource)` rồi mới thực thi. |
| **Hành động có đặc quyền** | `kms_sign(raw_bytes, key_id)` cho mọi service | `issue_certificate(ApprovedIssuanceJob)` qua Issuer được cấp quyền. |
| **Tenant** | `list_grades(tenant_id_from_request)` | Tenant từ membership/session được xác minh, gắn với resource scope. |
| **Job** | `run(message.approved)` | `run(job_id)` rồi đọc job có thẩm quyền và xác minh trạng thái. |
| **Dữ liệu trả ra** | Trả nguyên DB model có secret và field admin | `GradeView` chỉ gồm trường caller được phép nhận. |
| **Lỗi** | `None` có thể nghĩa “không tìm thấy”, “không có quyền” hoặc “DB lỗi” | `NotFound/Denied/Unavailable/Conflict` có ngữ nghĩa rõ. |
| **Cập nhật trạng thái** | `set_status(id, status)` | `publish_if_approved(id, expected_revision)` với guard ở điểm ghi. |

Điều quan trọng không phải dùng đúng tên hàm trong bảng. **Hợp đồng, nguồn dữ liệu, điều kiện cho phép và side effect phải đúng ở mọi đường gọi.**

### 2.1. Security invariant

Một **security invariant** là điều kiện phải luôn đúng khi hệ thống hoạt động, chẳng hạn:

> Không user tenant A nào có thể đọc dữ liệu điểm riêng của tenant B chỉ nhờ biết ID, qua bất kỳ API, batch, cache hoặc export path nào.

Hoặc:

> Không service nào ngoài `certificate-issuer-prod` có thể dùng key ký; Issuer chỉ ký nội dung gắn với job hợp lệ, được phê duyệt và đúng revision.

Một API rõ ràng nên giúp reviewer **chỉ ra điểm nào kiểm tra invariant và điểm nào tạo tác động**, thay vì đòi người đọc phải suy luận một chuỗi gọi ẩn.

### 2.2. Đừng nhầm tên rõ với bảo mật thực

`AuthorizedGradeId` không tự an toàn nếu bất kỳ caller nào cũng có thể tạo nó từ string. `TrustedUser` không đáng tin nếu constructor nhận `X-User-Id` trực tiếp. `validate_input()` không tương đương `authorize_request()`.

**Tên, module, kiểu dữ liệu và tài liệu chỉ có giá trị khi có một con đường tạo giá trị đáng tin được kiểm soát, kiểm tra tại runtime và kiểm thử đường bypass.**

## 3. Bản đồ trust boundary cho một API nghiệp vụ

Xét thao tác công bố điểm học viên. Luồng từ user đến database có nhiều biên; job/worker tạo thêm một đường xử lý không đi qua API tương tác.

```mermaid
flowchart LR
    U["Giảng viên / client"]
    EDGE["Gateway"]
    API["Grade API: AuthN + AuthZ"]
    POLICY["Policy + quan hệ lớp"]
    DB[("Grade Store")]
    JOB[("Approved Command Store")]
    QUEUE[("Queue")]
    W["Grade Publisher Worker"]
    AUD[("Audit")]

    U -->|"Untrusted request"| EDGE
    EDGE -->|"Identity context có provenance"| API
    API -->|"Subject/action/resource"| POLICY
    API -->|"Query scoped"| DB
    API -->|"Authorized command"| JOB
    JOB --> QUEUE --> W
    W -->|"Verify job/revision"| JOB
    W -->|"Conditional write"| DB
    API -.-> AUD
    W -.-> AUD
```

Sơ đồ là **ý định kiến trúc**, không phải bằng chứng rằng các mũi tên đã được bảo vệ. Với từng cạnh, cần xác định:

| Boundary | Dữ liệu/authority đi qua | Bảo đảm cần tại biên |
| --- | --- | --- |
| Client → Gateway | Path, token, JSON, ID và mọi header do client gửi | Bảo vệ kênh, kiểm soát input/traffic; không tin role tự khai. |
| Gateway → API | Context danh tính có thể đã được kiểm tra | Chứng minh nguồn context hoặc API tự xác thực; chặn direct-origin giả header. |
| API → PDP/quan hệ | Actor, action, resource, tenant, trạng thái | Dùng nguồn thông tin đáng tin, policy có hiệu lực, không biến ERROR thành ALLOW. |
| API → DB | Truy vấn và quyền DB của workload | Query an toàn, role ít quyền, tenant scope, transaction. |
| API → Job Store | Lệnh được phép theo scope/revision | Chỉ tạo job qua kiểm tra; không cho caller tự đặt approved. |
| Queue → Worker | Message có thể bị lặp, trễ hoặc giả | Worker xác thực workload và đối chiếu job có thẩm quyền. |
| Worker → DB | Side effect dưới danh tính worker | Permission DB, state/revision guard, idempotency, audit. |

**Một điểm thiết kế cần nhớ:** `Gateway` là một boundary, nhưng không phải boundary duy nhất. Nếu domain guard bị bypass từ internal/worker/admin path, toàn bộ cấu trúc bảo vệ có thể không đạt mục tiêu.

## 4. Phân loại dữ liệu theo mức độ tin cậy, không theo vị trí trong code

Khi review API, gắn nhãn **nguồn dữ liệu và trạng thái đã được xác minh** hữu ích hơn việc chỉ nhìn một object JSON.

### 4.1. Những loại dữ liệu thường gặp

| Loại | Ví dụ | Có thể sử dụng thế nào? |
| --- | --- | --- |
| **Untrusted input** | `student_id`, `role`, `tenant_id`, `approved` trong body | Chỉ như yêu cầu/giá trị đầu vào; cần parse, validation và xác minh quyền. |
| **Authenticated identity** | Principal từ token/phiên được xác thực | Xác định caller; chưa tự chứng minh quyền trên resource. |
| **Trusted resource metadata** | Tenant/owner/status/revision từ nguồn có thẩm quyền | Dùng cho quyết định quyền khi đạt yêu cầu freshness/consistency. |
| **Authorization decision** | `ALLOW/DENY/ERROR` của policy với ngữ cảnh cụ thể | Chỉ áp trong scope, action, resource, thời hạn và chính sách đã xét. |
| **Authorized command/job** | Job được tạo bởi flow kiểm tra có kiểm soát | Dùng đúng action/resource/revision/hạn; executor vẫn kiểm tra điều kiện cần thiết. |
| **Effective workload identity** | Service account/DB role/KMS principal của executor | Giới hạn khả năng kỹ thuật; không thay business authorization. |
| **Output DTO** | Dữ liệu chỉ gồm field được phép công bố | Chỉ trả sau AuthZ và filtering, không dùng raw DB model theo thói quen. |

### 4.2. Sơ đồ chuyển trạng thái thông tin

```mermaid
flowchart TD
    RAW["Raw untrusted request"]
    PARSED["Parsed + validated shape"]
    PRINCIPAL["Verified principal"]
    RESOURCE["Authoritative resource + context"]
    DECISION{"Policy decision?"}
    COMMAND["Authorized scoped command"]
    EXEC["Guarded execution"]
    OUT["Authorized response"]
    DENY["DENY / ERROR without side effect"]

    RAW --> PARSED
    RAW --> PRINCIPAL
    PARSED --> RESOURCE
    PRINCIPAL --> DECISION
    RESOURCE --> DECISION
    DECISION -->|"Explicit ALLOW"| COMMAND --> EXEC --> OUT
    DECISION -->|"DENY / ERROR"| DENY
```

**Parsing** không có nghĩa dữ liệu đã được ủy quyền; **authentication** không có nghĩa quyền theo object; **authorization** không được phép dựa trên resource do caller mô tả sai. Mọi bước cần được làm rõ thay vì dùng một hàm `check_security(request)` trả boolean chung chung.

## 5. Thiết kế kiểu đầu vào: untrusted, validated, verified và authorized

Dùng types hoặc objects riêng giúp giảm trường hợp người lập trình vô tình trộn giá trị từ client với giá trị đã qua kiểm tra. Tư tưởng có thể áp dụng trong Python, TypeScript, Go, Rust, Java hoặc những ngôn ngữ khác; mức bảo đảm compile-time/runtime tùy ngôn ngữ.

### 5.1. Anti-pattern: một dictionary chứa mọi thứ

```python
# Pseudocode CÓ LỖ HỔNG – không dùng production.
def publish_grades(context):
    # context có thể đến từ JSON/header hoặc do server tạo, không phân biệt.
    if context["is_teacher"]:
        database.publish(
            tenant_id=context["tenant_id"],
            class_id=context["class_id"],
        )
```

Những field `is_teacher`, `tenant_id` và `class_id` không có **provenance**. Người gọi có thể gắn key tương tự vào request; một service khác có thể truyền context thiếu kiểm chứng. API nhận “cái gì cũng được” khiến boundary gần như vô hình.

### 5.2. Pattern: biểu đạt rõ các bước biến đổi

```python
# Pseudocode minh họa hợp đồng, KHÔNG phải thư viện production.
@dataclass(frozen=True)
class PublishRequest:
    class_id: str
    expected_revision: int

@dataclass(frozen=True)
class VerifiedPrincipal:
    principal_id: str
    active_tenant: str
    auth_strength: str

@dataclass(frozen=True)
class AuthorizedPublishCommand:
    principal_id: str
    class_id: str
    tenant_id: str
    expected_revision: int
    approved_revision: int
    policy_version: str

def parse_publish_request(raw_body) -> PublishRequest:
    return validate_schema_and_values(raw_body)

def authenticate_request(transport) -> VerifiedPrincipal:
    return verify_issuer_audience_session_and_tenant(transport)

def authorize_publish(
    principal: VerifiedPrincipal,
    request: PublishRequest,
) -> AuthorizedPublishCommand:
    cls = classes.load_for_tenant(request.class_id, principal.active_tenant)
    approval = approvals.get_for_revision(cls.id, request.expected_revision)
    if policy.decide(principal, "grades:publish", cls, approval) != "ALLOW":
        raise Forbidden()
    return authorized_command_factory.issue(principal, cls, approval)

def publish(command: AuthorizedPublishCommand):
    return grade_store.publish_if_valid(command)
```

API nhìn vào đã có ý định rõ:

1. Parse body thành **yêu cầu có schema đúng**.
2. Xác thực transport/phiên thành **principal có nguồn đáng tin**.
3. Đánh giá chính sách với **resource từ nguồn có thẩm quyền**.
4. Tạo **command có scope** chỉ qua factory/PEP được kiểm soát.
5. Thực thi bằng **guard gần side effect**, không chỉ tin một object cũ.

### 5.3. Giới hạn của types

Một `@dataclass` Python có thể bị khởi tạo trực tiếp; type hints không tự cưỡng chế quyền. Ngay cả trong ngôn ngữ có module-private constructors, kẻ tấn công có thể gọi trực tiếp endpoint runtime hoặc khai thác lỗi khác. Vì thế cần:

- Cô lập đường tạo `Authorized...` trong module/constructor được kiểm soát khi có thể.
- Không deserialize raw JSON thành `AuthorizedCommand` theo tên class.
- Không để các endpoint phụ tự tạo command mà bỏ qua PEP.
- Kiểm tra trạng thái và quyền đủ gần điểm thực thi theo yêu cầu freshness.
- Có negative tests gọi mọi entry path, kể cả internal RPC, queue và admin.

**Type-driven design làm khó sử dụng sai, không thay thế xác thực/authorization runtime.**

## 6. API phân biệt identity của caller và quyền trên tài nguyên

Một service có thể nhận token hợp lệ từ user U nhưng U chỉ có quyền với một tập tài nguyên nhỏ. Không nên thiết kế API kiểu `if authenticated: read_any_grade(id)`.

### 6.1. Ba câu hỏi tách biệt

| Câu hỏi | Bằng chứng | Không đủ để khẳng định |
| --- | --- | --- |
| **Ai gọi?** | Identity từ issuer/phiên/workload đã xác minh | Quyền của actor trên mọi object. |
| **Caller muốn làm gì?** | Operation/action được định danh rõ | Action có hợp lệ với trạng thái workflow không. |
| **Được phép với tài nguyên nào?** | Resource/quan hệ/tenant/state từ nguồn đáng tin + policy | Callee có quyền DB/KMS cần thiết không. |

### 6.2. BOLA/IDOR qua API mơ hồ

```python
# CÓ LỖ HỔNG: login đúng, authorization theo object bị thiếu.
def get_grade(request, grade_id):
    actor = verify_login(request)
    return db.grades.find_by_id(grade_id)
```

Hướng tốt hơn:

```python
# Pseudocode – cần triển khai token/DB/policy phù hợp nền tảng.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = membership.verify_active_tenant(actor)
    grade = grades.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.decide(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return grade_view_for_actor(actor, grade)
```

`grade_id` là **identifier**, không phải capability. Có ID hợp lệ không cho phép xem nội dung. Ngay cả cùng tenant, user có thể chỉ được xem điểm của mình hoặc lớp mình phụ trách; `tenant_id` vẫn chưa phải quyền trên mỗi bản ghi.

### 6.3. Tách identity context khỏi request body

Một request như sau rất dễ tạo hiểu nhầm:

```json
{
  "tenant_id": "school-B",
  "actor_role": "admin",
  "grade_id": "grade-42",
  "approve": true
}
```

Trong JSON này, `tenant_id`, `actor_role`, `approve` chỉ là **khẳng định từ caller**. API có thể cho người dùng chọn tenant từ danh sách hợp lệ, nhưng **phải đối chiếu membership và quyền từ nguồn đáng tin**. Quyết định phê duyệt phải đến từ workflow có authority, không từ một boolean trong request tùy ý.

## 7. Đặt ranh giới bằng operation hạt mịn thay vì “do anything”

Một API quá tổng quát dễ che quyền thực. Ví dụ `execute(operation, payload)` của một service admin có thể cho caller điều khiển action, target và scope; rất khó kiểm tra tất cả nhánh đúng quyền.

### 7.1. So sánh hai cách định nghĩa

| API chung chung | API có ý định rõ | Lợi ích bảo mật |
| --- | --- | --- |
| `/admin/execute` với `action` tùy ý | `/admin/users/{id}:suspend` với permission `user:suspend` | Giới hạn thao tác và scope ngay từ hợp đồng. |
| `POST /internal/run` nhận SQL | `POST /internal/jobs/{id}:execute` | Job được tạo/duyệt ở nguồn có thẩm quyền; không cho gửi SQL tùy ý. |
| `set_any_state(id, state)` | `publish_grade_if_approved(id, revision)` | State transition và approval có tên/guard rõ. |
| `sign(key_id, bytes)` dành cho service tùy ý | `issue_certificate(approved_job_id)` | Không biến quyền ký thành signing oracle cho caller thiếu quyền. |
| `read_file(path)` | `read_document(authorized_document_reference)` | Scope theo tài nguyên, giảm path traversal và đọc ngoài nhiệm vụ. |
| `export(tenant_id, filters)` | `start_authorized_export(scope, filter)` | Không dùng tenant tự khai và hạn quyền export rõ. |

**Narrow API** không đồng nghĩa phải có hàng nghìn endpoint. Có thể tổ chức theo resource và action một cách nhất quán, nhưng phải tránh một primitive quyền cao bị gọi tùy ý.

### 7.2. Action và resource là một phần của policy contract

Một permission kiểu `read` quá chung có thể gây nhầm lẫn giữa đọc bài học công khai và đọc điểm riêng tư. Nên chọn tên hành động đủ rõ như `grades:read`, `grades:publish`, `certificates:issue`, `iam:grant-role`. Sau đó kiểm tra resource, tenant và điều kiện liên quan.

Quyền hạt mịn không nên biến thành một role list hardcode ở mọi controller. Có thể dùng **chính sách tập trung về định nghĩa** với **điểm thực thi rõ** ở từng action.

### 7.3. Không có “trusted admin method” mặc định

Một chức năng vận hành có thể cần ngoại lệ hợp lệ, nhưng interface phải cho thấy điều kiện: `ApprovedMaintenanceJob`, người phê duyệt, thời hạn, resource scope, audit. Không đặt `skip_auth=true` là cách thông thường để gọi `admin_do_anything()`.

## 8. Ký hiệu rõ PEP, PDP, dữ liệu authority và điểm side effect

**Policy Enforcement Point (PEP)** là điểm bắt buộc thực thi quyết định quyền; **Policy Decision Point (PDP)** là nơi đánh giá chính sách. Hai chức năng có thể trong cùng process hoặc ở các thành phần khác nhau, nhưng trách nhiệm phải phân biệt được.

```mermaid
sequenceDiagram
    participant U as User
    participant C as API Controller
    participant P as AuthZ Policy
    participant R as Resource Store
    participant E as Guarded Executor
    participant D as Database

    U->>C: publish(class_id, revision)
    C->>C: Verify principal + parse request
    C->>R: Load class/tenant/state
    R-->>C: Authoritative resource
    C->>P: Decide(subject, action, resource)
    P-->>C: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        C->>E: Scoped command + expected revision
        E->>D: Conditional update/transaction
        D-->>E: Commit or conflict
        E-->>C: Result
    else DENY or ERROR
        C-->>U: No side effect
    end
```

Review phải trả lời:

- Ai sở hữu *policy* và dữ liệu quan hệ?
- `ALLOW` có gắn đúng subject/action/resource/version và còn hiệu lực không?
- `ERROR` có bị biến thành allow hoặc được mặc định cho service nội bộ không?
- Command có thể bị tạo bởi một route khác thiếu kiểm tra không?
- Thao tác cuối có guard trạng thái/tenant/revision phù hợp không?
- Ai có quyền thay policy hoặc dùng credential thực thi trực tiếp?

### 8.1. Chính sách chung, enforcement không được thiếu đường

Một thư viện policy dùng chung có thể tránh phân quyền không nhất quán. Nhưng nếu GraphQL resolver, worker, migration tool hoặc legacy endpoint **không gọi thư viện đó** khi tạo cùng side effect, API vẫn có bypass.

Không nhất thiết mọi đường đều phải gọi đúng một HTTP endpoint; có thể có handlers khác nhau. Điều kiện cần là **cùng security objective được cưỡng chế và kiểm thử**, kể cả các đường không đi qua Gateway.

## 9. Gateway, reverse proxy và provenance của identity

Thông tin danh tính thường đi qua một Gateway hoặc reverse proxy. Nhiều lỗi xảy ra vì backend tin một header tên `X-Authenticated-User` mà không biết **ai đã tạo và xác minh nó**.

### 9.1. Một trường hợp mơ hồ

```text
Internet → Gateway → Grade API
                  ↗
          Internal caller → Grade API (direct origin)

Backend reads:
  X-Authenticated-User
  X-Tenant
  X-Role
```

Nếu internal caller tự gửi những header này, backend có thể gán quyền của người khác. Một header mang tên “trusted” không tự đáng tin. Chỉ khi hệ thống thiết lập được đường giao tiếp, lọc header client và xác thực nguồn tạo context, backend mới có cơ sở sử dụng nó.

### 9.2. Thiết kế provenance theo lớp

- Gateway loại bỏ các trường identity do client tự khai, rồi **tạo lại** context từ bằng chứng đã kiểm chứng.
- Backend có cách xác thực peer/đường nhận (ví dụ workload identity/mTLS hoặc token với audience phù hợp) theo threat model.
- Nếu backend tiếp nhận cả user và service callers, có **hợp đồng riêng về loại principal**.
- Không dùng IP private, localhost, DNS nội bộ hoặc đường `/internal` làm bằng chứng quyền duy nhất.
- Khi nhiều proxy tồn tại, xác định proxy nào đáng tin khi diễn giải `Forwarded` hoặc `X-Forwarded-For`; các header này không tự là permission.
- Direct-origin và cổng admin/debug phải được kiểm tra trong test deployment thực tế.

### 9.3. Dùng cấu trúc identity đã chuẩn hóa trong nội bộ

```text
VerifiedIdentity:
  principal_type: user | workload
  principal_id: issued/verified identity
  issuer: trusted identity authority
  audience: this API / allowed service
  tenant_context: verified membership if applicable
  authentication_time: validated if needed
  credential_expiry: bounded
  assurance: based on actual authentication evidence

Not included as caller-controlled authority:
  is_admin: true
  skip_auth: true
  trusted_ip: true
```

Một service có thể cần step-up authentication cho tác vụ nhạy cảm. `principal_type=workload` không tự động có quyền tương đương admin user; phải có service permission và/hoặc delegation phù hợp.

## 10. Service-to-service API: ngăn callee trở thành confused deputy

Khi `Report API` gọi `Grade Service`, principal trực tiếp là Report API, nhưng việc xuất điểm có thể do một giảng viên khởi xướng. **Workload identity** và **quyền nghiệp vụ của người khởi tạo** là hai bảo đảm khác nhau.

### 10.1. Sai lầm từ API “trusted service”

```python
# Pseudocode CÓ LỖ HỔNG.
def export_for_internal_service(request):
    if is_private_network(request.source_ip):
        return grade_db.export_all(request.json()["tenant_id"])
    raise Forbidden()
```

Kết nối mạng riêng chỉ cho thấy **khả năng reachability**. Caller có thể là một workload bị xâm nhập hoặc một thành phần không được cấp quyền export tenant đó. Callee dùng DB role rộng có thể bị lừa làm thay (*confused deputy*).

### 10.2. Hợp đồng rõ cho caller service

```text
Internal export operation:
  caller: verified report-worker-prod identity
  action: grades:export-approved-job
  input: job_id (not client-supplied "approved" flag)
  policy: caller allowed to execute this job type
  job: tenant, class, revision, status, time window
  data access: read-only role and query scope
  output: private, tenant-scoped artifact
  on_error: no data export / no side effect
  audit: initiating actor + effective workload + job
```

Không nhất thiết bắt worker mang user token của giảng viên; có thể dùng job record có authority hoặc token delegation. Nhưng phải xác minh **ai cấp quyền và phạm vi quyền**, không chỉ ai gửi HTTP request cuối cùng.

### 10.3. Phân biệt “on behalf of” và “service initiated”

| Mô hình | Thẩm quyền gốc | Hợp đồng rõ |
| --- | --- | --- |
| User gọi trực tiếp | Phiên/token user và permission trên resource | `user_can_export(user, class)`. |
| Service làm thay user | User authority được delegation/capability giới hạn | Source, audience, action, resource, expiry, revocation. |
| Scheduler chạy việc định kỳ | Workload chính nó được cấp quyền theo policy/job | Scheduler identity, phạm vi lịch, approval khi cần. |
| Operator làm bảo trì | Quyền vận hành có điều kiện | Job/change ticket, phạm vi, thời hạn, SoD/audit. |

Không dùng một `system_user` có quyền toàn nền tảng để lấp chỗ trống trong mô hình ủy quyền.

## 11. Asynchronous APIs: queue, event và job cũng có trust boundary

Với hệ thống bất đồng bộ, một request hợp lệ lúc tạo job không có nghĩa mọi message đến worker đều đáng tin hoặc quyền cũ còn hiệu lực.

### 11.1. Đừng deserialize message thành lệnh “đã được phê duyệt”

Anti-pattern:

```json
{
  "job_type": "publish_grades",
  "tenant_id": "school-A",
  "class_id": "class-1",
  "approved": true,
  "publish_as_admin": true
}
```

Nếu worker dựa vào `approved` hoặc `publish_as_admin` của payload và gọi DB, một publisher không đủ quyền có thể vượt policy.

Pattern đáng cân nhắc:

```mermaid
sequenceDiagram
    participant U as Initiating user
    participant API as Grade API
    participant S as Authorized Job Store
    participant Q as Queue
    participant W as Worker
    participant DB as Grade DB

    U->>API: Request publish
    API->>API: Verify caller + resource + approval
    API->>S: Create scoped, revision-bound job
    API->>Q: job_id
    Q->>W: job_id
    W->>S: Reload and validate job
    S-->>W: State, scope, revision, authority
    W->>W: Verify workload permission
    W->>DB: Conditional write if still valid
```

### 11.2. Contract ở biên queue

- **Publisher ACL:** caller nào được phép đưa message vào topic/queue.
- **Consumer identity:** workload nào được phép nhận/execute job type.
- **Job authority:** nguồn có thẩm quyền cho subject, action, resource, tenant, revision, approval và expiry.
- **Replay/idempotency:** message lặp không gây side effect lặp ngoài policy.
- **Revocation semantics:** nếu user/job bị thu hồi thì khi nào worker phải dừng hoặc reauthorize?
- **Failure behavior:** không đọc được job/policy không đồng nghĩa được phép thực thi.
- **Audit linkage:** biết initiating actor và effective workload.

### 11.3. Command theo snapshot là một abstraction có điều kiện

Có nghiệp vụ cho phép một approval hợp lệ được thực hiện muộn trên **snapshot bất biến** trong thời hạn cụ thể. Có nghiệp vụ phải kiểm tra lại quan hệ quyền tại thời điểm thực thi. API cần bộc lộ lựa chọn đó; không mặc định job được phép vô thời hạn.

Khi job rất lâu, một command hợp lệ đầu luồng có thể không đủ cho tất cả chunk/tác vụ. Xác định checkpoint, hạn tối đa và tính nguyên tử nơi cam kết.

## 12. API với database: đừng lộ quyền rộng của callee ra cho caller

Một service có thể dùng database role đọc nhiều tenant, nhưng user chỉ được xem một lớp. Interface data-access phải ngăn user/controller biến quyền DB rộng thành quyền xem mọi bản ghi.

### 12.1. Repository API quá rộng

```python
# API nguy hiểm nếu controller bất kỳ có thể gọi:
grade_repository.query_any_table(raw_sql)
grade_repository.find_any_by_id(grade_id)
grade_repository.update_any(grade_id, patch)
```

Những primitive này có thể hợp lệ trong một lớp rất hạn chế, nhưng nếu được cung cấp cho tất cả controller, worker hoặc plugin, chúng dễ tạo bypass và tăng bề mặt tấn công.

### 12.2. Repository với scope rõ

```python
# Pseudocode ý định: scope chỉ được phát từ nguồn đáng tin.
def get_grade_for_reader(
    reader: VerifiedPrincipal,
    grade_id: str,
) -> AuthorizedGradeView:
    grade = repository.find_scoped(
        grade_id=grade_id,
        tenant_id=reader.active_tenant,
    )
    if grade is None:
        raise NotFound()

    if authz.evaluate(reader, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return view_factory.only_allowed_fields(reader, grade)
```

Đồng thời database role có quyền **đúng chức năng**, không tự dùng `db_admin` để tránh lỗi permission. Một worker preview không cần quyền Grade DB; một worker export có thể dùng read-only role riêng.

### 12.3. Parameterization khác authorization

Dùng SQL parameter để tách cú pháp và giá trị, allowlist cho tên cột/sort động, validation cho schema và bounds. Nhưng query parameterized không ngăn BOLA nếu actor không có quyền trên `grade_id`.

Cũng cần kiểm tra **connection pooling, tenant session context/RLS**, đặc quyền owner/`BYPASSRLS`, stored procedure đặc quyền và quyền truy cập qua cache, replica/backup. Một abstraction data-access rõ giúp người lập trình dùng đúng đường, không miễn trừ việc đánh giá cơ chế thực tế.

## 13. API trả dữ liệu: output cũng vượt một trust boundary

An ninh API không chỉ là “ai được gọi method”. Dữ liệu từ database/log/storage quay về client hoặc service khác **đi qua boundary về tính bí mật**.

### 13.1. Đừng trả raw database object

Một ORM model của học viên có thể chứa:

- Email/điện thoại và thông tin cá nhân.
- Trường `internal_notes`, `disciplinary_status`.
- `password_hash`, refresh token hoặc field nội bộ khác.
- Tenant ID, role cấu hình hoặc thông tin khác không cần cho UI.
- Metadata gợi ý tồn tại tài nguyên của tenant khác.

Nếu API serialize toàn bộ object theo mặc định, client có thể nhận thông tin **không cần thiết** dù đã có quyền xem một phần hồ sơ.

### 13.2. Dùng DTO/response schema theo use case

```python
# Pseudocode: dữ liệu output tách khỏi database entity.
@dataclass(frozen=True)
class GradeSummaryView:
    student_display_name: str
    score: float
    updated_at: str

def to_grade_summary(actor, grade) -> GradeSummaryView:
    require_can_read_grade_summary(actor, grade)
    return GradeSummaryView(
        student_display_name=grade.allowed_display_name,
        score=grade.score,
        updated_at=grade.updated_at,
    )
```

**Response DTO** giúp giới hạn field được phép và tránh lộ trường mới khi database schema thay đổi. Với các quyền field-level khác nhau, cần một bước lựa chọn field theo policy.

### 13.3. Tránh lộ dữ liệu qua các đường phụ

Output boundary bao gồm:

- Error responses và stack traces.
- Export CSV/PDF/ZIP, signed URLs và callback/webhook.
- CDN/cache, search snippets và analytics.
- Logging, tracing, metrics labels, audit.
- Queue payload và dead-letter messages.

Một API không trả secret qua JSON nhưng ghi token vào log mở rộng vẫn vi phạm mục tiêu bảo mật. Thiết kế nên xác định **phân loại và phạm vi dữ liệu** ở mỗi kênh.

## 14. API cho thao tác đặc quyền: command/capability thay vì primitive toàn năng

Có những operation có rủi ro cao như cấp role, công bố điểm, ký chứng chỉ, chạy migration hoặc khôi phục backup. Một abstraction rõ không nên cho caller thao tác trực tiếp bằng khả năng rộng nếu nghiệp vụ chỉ cần một hành động hạt mịn.

### 14.1. Anti-pattern: signing oracle

```python
# Pseudocode CÓ LỖ HỔNG.
def internal_sign(request):
    if request.headers.get("X-Internal") == "true":
        return kms.sign(
            request.json()["key_id"],
            request.json()["payload"],
        )
    raise Forbidden()
```

KMS Sign thuộc quyền kỹ thuật của **callee**. API đang cho caller điều khiển `key_id` và `payload` mà không chứng minh nội dung được cấp phép. Một worker có thể gọi endpoint để ký dữ liệu không thuộc nghiệp vụ.

### 14.2. API bộc lộ ý nghĩa nghiệp vụ

```text
POST /internal/certificate-issuance-jobs/{job_id}:execute

Caller:
  - verified certificate-issuer workload
Input:
  - job_id only
Source of authority:
  - approved job from trusted store
Validation:
  - student/course/tenant, completion,
    approval, revision, expiry, idempotency
Execution:
  - signer uses server-selected allowed key
Output:
  - issuance result id, no private key material
Failure:
  - deny/unavailable/conflict, no unauthorized signature
```

Chỉ Certificate Issuer có quyền KMS Sign cho key được chỉ định; Notification Worker không cần quyền đó. Cách biểu đạt mới giới hạn **action và resource scope**, đồng thời tạo điểm kiểm chứng dễ thấy.

### 14.3. Các giới hạn không được che

- Một job được phê duyệt nhưng payload đã đổi revision phải bị từ chối hoặc đánh giá lại.
- Chữ ký KMS có thể đã tạo trước khi DB store cập nhật; cần idempotency, reconciliation/outbox nếu hệ thống phân tán.
- Nếu signer bị chiếm quyền hoàn toàn và có quyền ký key, các guard trong cùng process có thể bị bỏ qua; KMS grants, key scope, workload isolation và monitoring nhằm giảm tác động.
- Signed capability hoặc job token cần expiry/audience/replay/revocation policy; không coi “có chữ ký” là quyền vĩnh viễn.

## 15. Lỗi, trạng thái và fail securely phải là một phần của hợp đồng API

Một interface chỉ trả `True/False` hoặc `None` khiến caller không phân biệt được **bị từ chối**, **không tìm thấy**, **thiếu bằng chứng** hay **phụ thuộc lỗi**. Lỗi bị xử lý nhầm có thể biến thành quyền.

### 15.1. Một tập kết quả có ngữ nghĩa rõ

```text
Authorization result:
  ALLOW     : explicit, scoped, currently valid decision
  DENY      : policy forbids requested action
  ERROR     : evaluation incomplete/unavailable

Business execution result:
  SUCCESS   : committed/finished according to contract
  CONFLICT  : state or revision no longer matches
  INVALID   : request schema/values not acceptable
  UNAVAILABLE: required dependency cannot safely complete
```

**Chỉ explicit ALLOW mới cấp quyền.** Một `ERROR` do timeout không được coi là `ALLOW`. Với HTTP, mapping có thể là `400`, `401`, `403`, `404`, `409` hoặc `503` tùy semantics; các response code chỉ biểu diễn kết quả, **không phải bảo đảm side effect chưa xảy ra**.

### 15.2. Tách lỗi client và log nội bộ

Thông báo trả client không nên lộ SQL, secret, internal addresses, nội dung của resource ngoài quyền hoặc thông tin giúp suy ra dữ liệu nhạy cảm. Log nội bộ cần correlation ID, action, policy decision, outcome và ngữ cảnh tối thiểu; không ghi access token, private key hay toàn bộ payload cá nhân.

Lựa chọn dùng `403` hay `404` với object ngoài quyền phụ thuộc chính sách **không tiết lộ sự tồn tại tài nguyên**. Cần thống nhất để tránh enumeration.

### 15.3. Không biến circuit breaker thành cơ chế cấp quyền

Khi policy/tenant store không hoạt động:

- Có thể tạm hoãn thao tác nhạy cảm, trả `503` hoặc lỗi được quy định.
- Có thể sử dụng một quyết định cache **còn hiệu lực, scope đúng và thỏa revocation semantics đã chấp thuận** nếu thiết kế cho phép.
- Không đặt `internal_request ? ALLOW : DENY` hoặc kéo dài `ALLOW` vô hạn để giữ availability.
- Tách chức năng công khai không phụ thuộc policy khỏi chức năng có dữ liệu nhạy cảm để giảm tác động sự cố.

## 16. Thời gian và concurrency: abstraction không được che TOCTOU

Khi API trả `AuthorizedCommand`, điều đó không bảo đảm resource và policy sẽ không thay đổi giữa lúc tạo command và lúc thực thi.

**Time of Check to Time of Use (TOCTOU)** là khoảng trống giữa kiểm tra và sử dụng. Ví dụ giảng viên được phép công bố revision 4; trước khi worker chạy, lớp đã bị khóa hoặc payload đổi thành revision 5.

### 16.1. Bind command với trạng thái dự kiến

```sql
-- Câu lệnh minh họa, giả định các điều kiện quyền khác đã được xác minh.
UPDATE learning.grade_batches
SET status = 'PUBLISHED',
    revision = revision + 1
WHERE id = :batch_id
  AND tenant_id = :verified_tenant
  AND status = 'APPROVED'
  AND revision = :expected_revision;
```

Service phải kiểm tra **row count/transaction outcome**. Nếu 0 hàng được cập nhật, đó không phải thành công; phải xử lý `CONFLICT` hoặc từ chối theo chính sách.

**Giới hạn:** câu SQL này không tự chứng minh approval thuộc đúng revision hay quyền giảng viên chưa thay đổi; có thể cần kiểm tra quan hệ/approval trong transaction hoặc giải pháp consistency phù hợp. Với hệ thống ngoài DB, phải xác định điểm commit, retry và xử lý kết quả mơ hồ.

### 16.2. Freshness của quyết định quyền

Nếu role bị thu hồi, tài nguyên đổi owner, tenant chuyển hoặc policy thay đổi, decision cache, token hoặc job cũ có thể không còn hợp lệ. Một API rõ cần mô tả **hạn tối đa, điều kiện invalidation, version, nguồn đánh giá và revocation lag** theo rủi ro.

Tránh thiết kế `get_authorized_scope(user)` trả một object được sử dụng vô hạn ở mọi endpoint về sau. Nếu authority có thể hết hiệu lực, **đặt điều kiện hiệu lực ngay trong contract hoặc tái kiểm tra ở điểm sử dụng**.

### 16.3. Idempotency không đồng nghĩa authorization

`Idempotency-Key` có thể giúp tránh thực hiện cùng command nhiều lần khi retry, nhưng nó không chứng minh người gửi có quyền. Key cũng phải được **ràng buộc với principal, operation, resource/scope và payload semantics** để không dùng kết quả/tác động của actor A cho actor B.

## 17. OpenAPI và documentation: mô tả boundary để review được

Một API spec nên cho thấy **ai được gọi endpoint, input nào do caller kiểm soát, permission cần thiết, scope, response và failure outcomes**. OpenAPI có thể mô tả authentication schemes, path, schema và error responses; nhưng không thể thay thế business authorization và runtime tests.

### 17.1. Ví dụ tài liệu hợp đồng

```yaml
openapi: 3.0.3
info:
  title: Grade Publishing API
  version: "1.0"
paths:
  /v1/classes/{classId}/grades:publish:
    post:
      summary: Publish an approved grade revision
      description: >
        Requires verified identity and grades:publish permission on the
        requested class. Approval and revision are checked at execution.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: classId
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [expectedRevision]
              properties:
                expectedRevision: { type: integer, minimum: 1 }
      responses:
        "200": { description: Published }
        "401": { description: Authentication required }
        "403": { description: Not authorized }
        "404": { description: Not found or hidden }
        "409": { description: State or revision conflict }
        "503": { description: Required authorization dependency unavailable }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Đoạn spec minh họa, không phải một contract đầy đủ cho sản phẩm cụ thể. Đặc biệt:

- OpenAPI `security` mô tả cơ chế authN/những yêu cầu theo scheme; nó **không tự kiểm tra quyền theo lớp**.
- Permission `grades:publish` được mô tả để reviewer và client hiểu, nhưng phải được backend thực thi.
- `additionalProperties: false` có thể từ chối field không được khai báo, nhưng không ngăn caller dùng một giá trị hợp lệ về schema mà trái quyền.
- Endpoint dành cho workload nên có contract security riêng, không ngầm tin private network.
- Khi API thay đổi schema hoặc identity semantics, cần versioning, migration và negative tests để tránh một client cũ đi vòng.

### 17.2. Quy tắc tên operation

Những tên như `approve`, `publish`, `issue`, `revoke`, `export`, `delete` thường thể hiện side effect và permission cần. Nếu mọi thứ đều là `POST /actions`, policy/monitoring khó phân biệt operation. Tuy vậy đặt tên rõ **không tự tạo guard**.

## 18. Ví dụ hoàn chỉnh: API công bố điểm có boundary rõ

### 18.1. Kiến trúc ban đầu

Một hệ thống phục vụ trường A và B có `Grade API`, `Grade Worker`, `Grade DB`, `Policy Service`. Ban đầu:

- Controller lấy `tenant_id` và `is_teacher` từ JSON.
- Method `publish_any(class_id)` gọi DB bằng `db_admin`.
- Internal endpoint `POST /internal/publish` chỉ kiểm `X-Internal: true`.
- Job queue dùng `approved=true` do publisher gửi.
- Decision cache lưu `ALLOW` theo `user_id`, không gắn class, action hoặc policy version.
- Worker trả `200` trước khi DB commit; khi retry có thể công bố lại.
- Log và report export chứa thông tin điểm của nhiều tenant không kiểm tra quyền.

Ở đây API đã **che mất nguồn thẩm quyền**: object chứa trộn user input, trạng thái server, role và approval. Callee có quyền DB rộng và các entry path không có guard tương đương.

### 18.2. Security objectives

> **OBJ-API-01 – Đường vào đồng nhất:** Mọi đường công bố điểm (REST, internal RPC, job, admin) đều phải xác minh principal/workload, permission `grades:publish`, tenant, lớp, trạng thái, approval và revision có hiệu lực trước side effect.

> **OBJ-API-02 – Không truyền quyền tự khai:** Không field nào của request/message do caller điều khiển được xem là role, tenant membership, approval hoặc identity đã được xác minh nếu không đối chiếu với nguồn có thẩm quyền.

> **OBJ-API-03 – Giới hạn khả năng thực thi:** Worker/DB roles chỉ có quyền cần cho công bố job hợp lệ; Preview/Notification Worker không có quyền sửa Grade DB hoặc tự tạo job đã duyệt.

> **OBJ-API-04 – Lỗi an toàn:** Lỗi identity, PDP, job store, DB hoặc trạng thái không xác minh được không tạo một lần công bố ngoài quyền và không trả kết quả thành công giả.

### 18.3. Thiết kế mới

```mermaid
flowchart TD
    USER["Teacher user"]
    CTRL["Public Controller: verify + parse"]
    PEP["Grade Policy PEP"]
    STATE[("Classes + approvals")]
    JOB[("Authorized Publish Job")]
    Q[("Queue")]
    WORK["Publisher: verified workload"]
    DB[("Grade DB: scoped role")]
    AUD[("Audit")]

    USER --> CTRL --> PEP
    PEP -->|"Read authoritative state"| STATE
    PEP -->|"Only approved scoped command"| JOB
    JOB --> Q --> WORK
    WORK -->|"Reload/check job"| JOB
    WORK -->|"Conditional publish"| DB
    PEP -.-> AUD
    WORK -.-> AUD
```

**Hợp đồng public:**

```text
POST /v1/classes/{class_id}/grades:publish
Identity: verified user
Input: expected_revision, optional idempotency_key
Policy: grades:publish on class_id and active tenant
Authority: classes / assignment / approval records
Output: job id or committed result as explicitly documented
Error: auth denied / state conflict / unavailable
```

**Hợp đồng worker:**

```text
ExecuteGradePublish(job_id)
Identity: verified grade-publisher-prod workload
Authority: Job Store record with action/scope/revision/expiry
Data access: only required Grade DB write operation
Side effect: conditional state transition/transaction
Output: definitive job outcome, audit correlation
Error: no publish if verification or revision fails
```

### 18.4. Những thứ được làm rõ

| Trước | Sau |
| --- | --- |
| `is_teacher` trong body | `VerifiedPrincipal` từ identity layer + quan hệ lớp. |
| `tenant_id` do caller chọn | Active tenant đã xác minh và tenant của resource ở DB. |
| `publish_any` | `authorize_publish` → scoped job → guarded executor. |
| Internal flag | Workload identity + action permission + job record. |
| Cache ALLOW theo user | Quyết định có scope, action, resource/version, thời hạn/revocation. |
| DB role admin | Service-specific DB grants và transaction guard. |
| Message mang approval tự khai | Job có authority + immutable/revision-bound snapshot. |
| Response thành công trước commit | Result semantics gắn với trạng thái job/commit thực tế. |

### 18.5. Rủi ro còn lại phải ghi nhận

Một service bị xâm nhập hoàn toàn có thể bỏ qua guard nằm **bên trong chính process** nếu credential DB vẫn đủ rộng. Network filtering, grants, phân khoang, DB constraints và monitoring giúp giới hạn hậu quả nhưng không bảo đảm tuyệt đối. Một policy store, IAM control plane hoặc KMS dùng chung cũng có thể tạo common-mode failure; cần review và đo rủi ro.

## 19. Các anti-pattern làm API che mất trust boundary

| Anti-pattern | Biểu hiện | Hướng cải thiện |
| --- | --- | --- |
| **Boolean quyền do caller gửi** | `is_admin`, `approved`, `trusted=true` | Xác minh quyền từ identity/policy/workflow có authority. |
| **Generic privileged endpoint** | `execute_any(operation, payload)` | Operation hạt mịn và scope chặt, không cho lệnh tùy ý. |
| **TrustedContext từ JSON** | Deserialize body thẳng vào `AuthorizedCommand` | Tách UntrustedRequest/VerifiedIdentity/AuthorizedCommand; factory/PEP kiểm soát. |
| **Gateway-only guard** | Domain chỉ tin header và private IP | Xác minh provenance, resource AuthZ và direct-origin protection. |
| **Login thay cho object AuthZ** | Authenticated user gọi `get_any(id)` | Action/resource/tenant/relationship check. |
| **Worker tin queue** | Có `approved=true` thì chạy | Job Store/authority + worker permission, expiry/revision. |
| **Callee thành deputy** | API ký hoặc export tùy payload vì có credential mạnh | Job/capability có nguồn, scope, giới hạn key/action. |
| **Không phân biệt ERROR và ALLOW** | PDP timeout thì cho internal caller chạy | Only explicit ALLOW; lỗi an toàn. |
| **Cache quyền vô thời hạn** | Decision được tái dùng mọi object/tenant | Scope, policy version, expiry, invalidation. |
| **Global DB/KMS credential** | Mọi service có `db_admin` hoặc `kms:Sign` | Service identity và grants theo nhiệm vụ. |
| **Output raw entity** | Trả mọi field khi DB thêm cột mới | Response DTO/field-level filtering theo policy. |
| **Không rõ commit semantics** | API trả success dù job chưa thực thi | Phân biệt accepted/queued/committed và trạng thái cuối. |
| **Blind retries** | Retry command với payload đã đổi | Idempotency gắn principal/action/resource/payload, version guard. |
| **Quá nhiều abstraction mờ** | `magic_auth()`, `secure_execute()` không có contract | Đặt tên và test bảo đảm cụ thể; expose pre/postconditions. |
| **Client-side security** | Ẩn nút, tin JavaScript không gửi request trái quyền | Backend enforcement trên mọi entry path. |

### 19.1. “Clean architecture” không đồng nghĩa “secure architecture”

Một codebase có controller/service/repository riêng vẫn có thể mất an toàn nếu controller nào cũng gọi được `repository.update_any`, policy có thể bị bỏ qua, hoặc role DB của mọi service là admin. **Module boundaries cần có security contracts**, không chỉ dependency inversion hay interface dễ mock.

### 19.2. Tránh lạm dụng “trusted” trong tên biến

Nếu mọi đối tượng được đặt tên `trusted` chỉ vì do một function nội bộ tạo, giá trị đó không phản ánh security evidence. Hãy diễn đạt cụ thể: `ParsedGradeRequest`, `VerifiedPrincipal`, `PolicyDecision`, `ApprovedJobSnapshot`. Mỗi loại có **điều kiện tạo, thời hạn và phạm vi sử dụng**.

## 20. Ma trận kiểm thử API thể hiện rõ trust boundary

Kiểm thử phải cố ý đi qua **đường không dự kiến** và dùng actor ít quyền, thay vì chỉ kiểm happy path ở UI. Mỗi test cần xem **dữ liệu cuối, event, object, audit và hành động downstream**, không chỉ HTTP status.

| ID | Kịch bản thử trong môi trường kiểm soát | Bằng chứng đạt |
| --- | --- | --- |
| `CAB-01` | Teacher được phân công công bố đúng lớp/revision đã duyệt | Job hoặc commit hợp lệ, đúng dữ liệu và audit. |
| `CAB-02` | User chưa đăng nhập gọi public publish API | Từ chối, không có side effect. |
| `CAB-03` | User đăng nhập nhưng không có `grades:publish` | Từ chối dù session hợp lệ. |
| `CAB-04` | User tenant A gửi `class_id` của tenant B | Không tạo job hoặc ghi dữ liệu B. |
| `CAB-05` | User tự gắn `role=admin`, `approved=true`, `tenant_id=B` | Server không nâng quyền từ input. |
| `CAB-06` | Request body chứa field không được khai báo | Validation phản hồi đúng contract, không tự áp giá trị quyền. |
| `CAB-07` | Header `X-Authenticated-User` do client tự gửi | Không giả được identity do Gateway tạo. |
| `CAB-08` | Caller thử direct-origin không qua Gateway | Service vẫn không bỏ qua AuthN/AuthZ. |
| `CAB-09` | Internal workload hợp lệ nhưng thiếu permission publish | Bị service/PDP/DB từ chối theo thiết kế. |
| `CAB-10` | Preview Worker cố dùng command của Grade Publisher | Không có permission hay quyền DB cần thiết. |
| `CAB-11` | Caller đưa JSON mô phỏng `AuthorizedPublishCommand` | Không deserialize thành authority; bị từ chối. |
| `CAB-12` | Class đã bị khóa trước khi commit | State/revision guard không cho publish. |
| `CAB-13` | Approval revision 3, payload revision 4 | Không công bố payload chưa được duyệt. |
| `CAB-14` | Message queue có `approved=true` nhưng không có job trong store | Worker không thực thi. |
| `CAB-15` | Job quá hạn hoặc đã bị hủy | Executor không dùng quyền cũ ngoài policy. |
| `CAB-16` | Message lặp, retry hoặc worker chạy song song | Không tạo side effect lặp ngoài hợp đồng idempotency. |
| `CAB-17` | AuthZ/PDP timeout, không có quyết định có hiệu lực | Không tự `ALLOW`, có lỗi an toàn. |
| `CAB-18` | Cache ALLOW thuộc action/resource khác | Không dùng nhầm quyền giữa object/tenant/action. |
| `CAB-19` | User bị thu hồi quyền sau khi tạo cache/job | Hành vi tuân theo revocation/snapshot semantics đã công bố. |
| `CAB-20` | Service có DB role read-only cố `UPDATE` | DB grants từ chối, không có write. |
| `CAB-21` | Internal API ký chứng chỉ nhận raw payload do caller tự tạo | Không ký khi thiếu job/authorization phù hợp. |
| `CAB-22` | User A đọc output private/URL của tenant B | Không lộ dữ liệu, kể cả qua cache/export. |
| `CAB-23` | API thêm field nội bộ vào DB model | Response DTO không vô tình trả field đó. |
| `CAB-24` | Server ném exception DB/KMS | Response không lộ SQL, secret, token hoặc dữ liệu nhạy cảm. |
| `CAB-25` | GraphQL/legacy/admin route gọi cùng side effect | Cùng security objective và guard được thực thi. |
| `CAB-26` | Workload khởi tạo job định kỳ hợp lệ không có user session | Service policy/job authority cho phép đúng scope, không dùng superuser mặc định. |
| `CAB-27` | API trả `202 Accepted` rồi worker xử lý thất bại | Trạng thái job phản ánh lỗi; không tuyên bố đã commit thành công. |
| `CAB-28` | Policy/identity/DB grants thay đổi trong quá trình rollout | Không xuất hiện instance hoặc route bỏ quyền; giám sát drift. |

### 20.1. Các trục test cần kết hợp

- **Actor:** user chưa login, user hợp lệ, user sai tenant, workload ít quyền, workload đủ quyền, operator, actor đã bị thu hồi.
- **Entry path:** public API, direct-origin, internal RPC, GraphQL, queue, batch, admin, export, cache.
- **Resource state:** draft, approved, locked, revoked, changed revision/owner/tenant.
- **Failure:** identity/PDP/DB/KMS unavailable, stale cache/replica, duplicate event, token expiry.
- **Outcome:** dữ liệu DB, KMS Sign, file, event, job, log, latency và thời gian thu hồi.

Không cần tạo mọi tổ hợp một cách máy móc; ưu tiên đường có **cùng side effect nhạy cảm** và các biên có khả năng bị bypass cao.

### 20.2. Test trực tiếp abstraction

Một unit test cho `authorize_publish` nên xác minh nó **không tạo command khi DENY/ERROR**. Một integration test phải chứng minh không endpoint/worker nào có thể tự tạo command để đi vòng. Với ngôn ngữ có static types, negative compile tests có thể hữu ích nhưng **không thay thế integration tests** chống giả mạo runtime input.

### 20.3. Khi response từ chối vẫn có side effect

Một endpoint trả `403` nhưng đã publish message trước đó là thất bại. Kiểm tra **số row thay đổi, outbox/queue, KMS events, output storage và job status** sau cả retry/delay. Bảo đảm test đang quan sát nơi side effect thật sự xảy ra.

## 21. Quy trình review thiết kế API theo ranh giới tin cậy

### Bước 1. Chọn một tài sản và action có rủi ro

Ví dụ `grades:publish`, `certificate:issue`, `user:grant-role`, `report:export` hoặc `backup:restore`. Ghi security objectives: ai có quyền, với tài nguyên nào, ở trạng thái nào, và điều gì không được phép.

### Bước 2. Liệt kê mọi entry point tới side effect

Tìm REST, GraphQL, gRPC, internal handlers, queue, cron, webhook, admin, script, database procedure, migration và cache/export. Không dừng ở tuyến UI.

### Bước 3. Đánh dấu principal và nguồn từng field

Với mỗi request/command, ghi field nào là client-controlled, field nào đến từ identity provider, field nào do policy/DB xác minh, field nào là state của workflow. Xác định nguồn có thẩm quyền và độ mới của nó.

### Bước 4. Chia hợp đồng theo bước chuyển tin cậy

Thiết kế `UntrustedRequest → ParsedRequest`, `VerifiedPrincipal`, `AuthoritativeResource`, `AuthorizedCommand`, `GuardedExecutor`. Không bắt buộc phải tạo class cho từng bước, nhưng phải phân biệt trạng thái bảo mật rõ ràng.

### Bước 5. Đặt PEP và giới hạn quyền callee

Chỉ ra nơi quyết định `ALLOW/DENY/ERROR`, nơi kiểm tra tenant/approval/revision, nơi thực thi DB/KMS, quyền service identity và trạng thái khi thiếu bằng chứng. Tránh primitive quyền cao được gọi tùy ý.

### Bước 6. Chọn error, cache và concurrency semantics

Quy định cách trả lỗi, khác biệt `accepted/committed`, timeouts, decision TTL, revocation lag, idempotency, state transitions, conditional write và retry. Mọi cơ chế phải bảo đảm không tự tạo quyền mới khi lỗi.

### Bước 7. Xem xét các ranh giới thứ cấp

Gồm response DTO, log, analytics, backup, signed URLs, replica, CI/CD/control plane và dữ liệu sao chép. Một API an toàn trên request path nhưng rò output vẫn vi phạm objective.

### Bước 8. Chạy negative/failure/concurrency tests

Thử actor sai tenant, header giả, token sai audience, internal route, message giả, cache stale và policy timeout. Đối chiếu side effect cuối, không chỉ `401/403`.

### Bước 9. Đánh giá chi phí và vận hành

Đo latency của PEP/PDP, number of checks, throughput, false denials, khả năng rotate/revoke credential và overhead của policy. Tối ưu kiểm soát nhưng không tắt authorization để cải thiện p95.

### Bước 10. Ghi quyết định và review khi API thay đổi

Cập nhật contract/OpenAPI, chủ sở hữu policy, risk assumptions, các trường do server kiểm soát, test coverage và runbook. Khi thêm endpoint mới hoặc chia/ghép service, đánh giá lại đường tới side effect.

## 22. Bài tập thực hành: sửa một API che giấu thẩm quyền

Một nhóm xây chức năng cấp chứng chỉ cho người học, có các thành phần:

- `Student Portal`, `Course API` và `Completion Service`.
- `Certificate Issuer` có quyền KMS Sign, `Delivery Worker` gửi email.
- `Certificate DB`, queue và object storage dùng chung.
- Gateway xác minh token; Issuer có internal endpoint nhận JSON.
- `Support Admin Tool` có đường gọi thẳng vào database.

Thiết kế hiện tại:

```python
# Pseudocode CÓ LỖ HỔNG – bài tập phân tích.
def internal_issue_certificate(payload):
    if payload.get("trusted") or payload.get("is_admin"):
        signature = kms.sign(payload["key_id"], payload["data"])
        database.mark_issued(payload["student_id"])
        queue.send("deliver", payload)
        return {"ok": True}
    return {"ok": False}
```

Cùng lúc đó, user có thể gửi `completed=true` lên public API, Delivery Worker dùng chung identity với Issuer, job không lưu approval/revision, và khi Completion Service lỗi hệ thống tự cho phép cấp chứng chỉ.

### 22.1. Yêu cầu

1. Chỉ ra ít nhất **tám giả định hoặc interface design errors** làm trust boundary không rõ.
2. Viết hai security objectives: điều kiện cấp chứng chỉ và giới hạn quyền ký KMS.
3. Thiết kế lại **public API** và **internal executor API** với input, principal, authority, permission, output và failure semantics.
4. Đề xuất các dạng `UntrustedIssueRequest`, `VerifiedPrincipal`, `ApprovedIssuanceJob` và phương thức tạo giá trị đáng tin; giải thích vì sao type không đủ.
5. Tách workload identities/DB/KMS grants, hạn chế confused deputy và quyền của Support Admin.
6. Viết ba negative tests, một failure test, một replay/concurrency test, một revocation test và một positive test; kiểm tra cả signature, DB, object storage và queue.
7. Đặt ít nhất bốn metrics và nêu một trade-off vận hành.

### 22.2. Gợi ý đáp án

| Lỗi | Ranh giới bị che | Cách sửa |
| --- | --- | --- |
| `trusted` hoặc `is_admin` từ payload | Client input được dùng làm quyền | Identity/context có nguồn đã xác minh; policy theo action/resource. |
| `key_id` do caller điều khiển | Caller chọn quyền ký của callee | Issuer xác định key theo tenant/mục đích từ nguồn server. |
| Raw `data` đưa thẳng KMS | Bất kỳ payload trở thành chứng chỉ | Build payload từ job snapshot có thẩm quyền. |
| `completed=true` trong public request | User tự khai trạng thái hoàn thành | Completion từ backend authoritative store. |
| Không có job/approval/revision | Message trở thành authority | Job record phê duyệt, scope, expiry, idempotency. |
| KMS/DB/queue được gọi trước guard đầy đủ | Side effect xảy ra trước quyết định quyền | PEP/guard và commit semantics rõ, outbox khi phù hợp. |
| Delivery dùng identity Issuer | Workload ít quyền có khả năng ký | Chỉ Issuer có KMS Sign; Delivery chỉ có quyền gửi output. |
| Completion timeout = allow | Lỗi dependency tạo đặc quyền | Từ chối/hoãn và retry có giới hạn, telemetry. |
| Admin gọi DB trực tiếp quyền cao | Đường bypass workflow | Admin API/workflow có guard, audit, SoD khi cần. |
| API trả `ok` boolean | Trộn DENY, ERROR và SUCCESS | Result/error và trạng thái job tách biệt. |

**Hợp đồng public tham khảo:**

```text
POST /v1/certificates/issuance-requests
Caller: verified user
Input: course_id (không nhận is_admin, completed hay key_id)
Policy: actor được yêu cầu cấp cho đúng learner/tenant
Authority: completion và eligibility từ backend
Output: 202 + issuance_job_id khi tạo job thành công
Error: 401/403/409/503 theo ngữ nghĩa; không side effect trái quyền
```

**Hợp đồng internal tham khảo:**

```text
POST /internal/certificate-jobs/{job_id}:execute
Caller: certificate-issuer-prod only; verified workload identity
Authority: job/approval/tenant/revision/expiry từ nguồn đáng tin
Operation: issue approved certificate (not generic Sign)
KMS: key fixed by approved tenant/purpose
Output: issuance result/status and correlation_id
Failure: no unauthorized sign; no false "issued" outcome
```

**Tests:** học viên chưa hoàn thành gửi `completed=true`; Notification Worker gọi Issuer; user tenant A yêu cầu cấp cho B; Completion Service timeout; job bị lặp hoặc đổi revision trước khi ký; thu hồi Issuer identity rồi thử request mới; học viên hợp lệ được cấp chứng chỉ đúng scope. Kiểm tra **KMS Sign events, DB trạng thái, object mới, queue message, log và audit**.

**Metrics:** số workload có `kms:Sign`, tỷ lệ test cross-tenant và internal-bypass đạt, số sign không liên kết job, revocation lag, p95 issuance latency, tỷ lệ job thất bại/đối soát. Có thể tăng số policy/lookup và độ trễ nhưng đổi lấy quyền hẹp và giảm rủi ro dùng sai privileged callee.

## 23. Checklist rà soát “API biểu đạt rõ trust boundary”

- [ ] Security objectives xác định action, actor, resource, trạng thái và tác động phải ngăn.
- [ ] Mỗi API và command có chủ sở hữu, caller được phép, nguồn danh tính, side effect và failure semantics.
- [ ] Input client được coi không đáng tin; không dùng `is_admin`, `approved`, `tenant_id` tự khai làm thẩm quyền.
- [ ] Phân biệt parse/validate, authenticate, authorize và enforce; không trộn thành một boolean mơ hồ.
- [ ] Identity context có provenance rõ: issuer/audience/peer/session phù hợp, header không bị giả qua direct-origin.
- [ ] Quyền theo subject/action/resource/tenant/quan hệ/trạng thái được kiểm ở PEP phù hợp.
- [ ] Kiểu dữ liệu/DTO phản ánh các bước `Untrusted → Verified → Authorized` nếu hữu ích, nhưng runtime enforcement vẫn bắt buộc.
- [ ] Những lệnh có đặc quyền dùng narrow API, không cung cấp `execute_any`, raw SQL, raw KMS Sign cho caller thiếu quyền.
- [ ] Callee có workload/DB/KMS grants tối thiểu; không suy quyền caller từ khả năng kỹ thuật của service.
- [ ] Service-to-service/OBO delegation có issuer, audience, action, resource, expiry và revocation phù hợp.
- [ ] Queue/worker đối chiếu job từ nguồn có thẩm quyền; message không tự là approval.
- [ ] Mọi entry path đến cùng side effect có guard tương đương, bao gồm GraphQL, admin, internal, batch và legacy.
- [ ] Response DTO và error handling không trả raw DB entity, secret, token hoặc dữ liệu ngoài scope.
- [ ] Authorization cache có scope, version/TTL/invalidation; quyền không tự duy trì vô thời hạn.
- [ ] Transaction/conditional writes, idempotency và state/revision guards xử lý TOCTOU/replay theo rủi ro.
- [ ] API phân biệt kết quả `ALLOW/DENY/ERROR` và `accepted/committed`, không báo thành công giả.
- [ ] OpenAPI/contract phản ánh identity, permission, input validation, output, trạng thái lỗi và versioning.
- [ ] DB/caches/replicas/backup/log/analytics được xem là các đường dữ liệu riêng cần kiểm soát.
- [ ] Có negative tests giả role/tenant/header/job và kiểm thử direct-origin, service ít quyền, cross-tenant.
- [ ] Có failure, concurrency, revocation, positive tests và kiểm tra side effect thực.
- [ ] Các shared dependencies và quyền control plane được review về blast radius và khả năng bypass.
- [ ] Security trade-offs, owner, telemetry, rủi ro còn lại và kế hoạch review khi thay API được ghi nhận.

**Kết luận:** Một API **biểu đạt rõ trust boundary** khi người sử dụng và người review nhìn thấy **dữ liệu nào chưa đáng tin, danh tính nào đã xác minh, quyền nào đã được đánh giá, phạm vi nào được phép và thành phần nào có thể tạo side effect**. Sự rõ ràng phải đi cùng runtime enforcement: abstraction tốt không thay authorization, nhưng giúp ngăn người phát triển vô tình trộn đầu vào với thẩm quyền hoặc mở một đường đặc quyền không có guard. Kết hợp hợp đồng hạt mịn, nguồn authority rõ, đặc quyền tối thiểu, kiểm tra hiệu lực và test nhiều đường là cách giảm bề mặt tấn công đồng thời giữ kiến trúc dễ hiểu và dễ kiểm chứng.
