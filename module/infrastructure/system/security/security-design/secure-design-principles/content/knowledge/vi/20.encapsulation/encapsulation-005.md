# Bảo vệ invariant của authorization

## 1. Mở đầu: phân quyền không chỉ là một câu lệnh `if`

Trong thiết kế an toàn, **authorization (phân quyền)** xác định một chủ thể có được phép thực hiện **hành động cụ thể** trên **tài nguyên cụ thể** trong **ngữ cảnh và trạng thái hiện tại** hay không. Nhiều hệ thống viết đúng phép kiểm tra quyền ở controller, nhưng vẫn có đường khác sửa dữ liệu qua worker, cron, import hoặc admin tool. Khi đó quyết định ban đầu không còn bảo vệ được quy tắc nghiệp vụ.

**Authorization invariant (bất biến phân quyền)** là một điều kiện bảo mật **phải luôn đúng** với mọi trạng thái có thể quan sát được và mọi đường gây tác động thuộc phạm vi đã thiết kế. Ví dụ:

> Chỉ giảng viên đang được phân công lớp L, trong tenant T, mới được sửa điểm bản nháp thuộc lớp L khi kỳ chấm còn mở.

Một màn hình chỉ ẩn nút "Sửa điểm" không bảo vệ bất biến. Ngay cả endpoint kiểm tra `role=teacher` cũng không đủ nếu không xét **lớp, tenant và trạng thái**, hoặc nếu một worker được phép ghi trực tiếp vào bảng điểm mà không có kiểm soát tương ứng.

**Encapsulation (đóng gói)** giúp bảo vệ invariant bằng cách **đặt dữ liệu, những phép biến đổi trạng thái và kiểm tra điều kiện bắt buộc sau một giao diện có chủ đích**, thay vì để các thành phần bên ngoài thay đổi tài sản bằng những primitive tùy ý. Tuy nhiên, đóng gói ở mức class/module **không tự tạo một security boundary**: quyền runtime, database, API phụ và quy trình vận hành vẫn phải được kiểm soát.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết authorization invariant có thể kiểm chứng theo **subject, action, resource, tenant, trạng thái, thời hạn và hậu quả**.
2. Phân biệt business invariant, authorization invariant và điều kiện triển khai kỹ thuật.
3. Thiết kế module, aggregate, command handler hoặc service API **chỉ công khai những thao tác có guard**, không phát tán primitive sửa trạng thái tùy ý.
4. Nhận diện các đường bypass qua REST, GraphQL, worker, queue, database, stored procedure, migration, cache và control plane.
5. Bảo vệ invariant trước **race condition, TOCTOU, quyền bị thu hồi, event trùng, kết quả policy lỗi và cập nhật đa hệ thống**.
6. Kết hợp encapsulation với **least privilege, secure defaults, defense in depth, complete mediation, non-bypassability** và đánh giá trust boundary.
7. Xây dựng ma trận kiểm thử, dấu vết audit và thước đo để review kiến trúc trước khi triển khai.

Bài viết nằm trong chương **Encapsulation** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, nơi mục tiêu là đưa các nguyên tắc thiết kế an toàn vào quyết định kiến trúc, giảm bề mặt tấn công và giữ hệ thống bảo vệ được dữ liệu khi thành phần hoặc luồng xử lý gặp lỗi.

## 2. Định nghĩa invariant: điều phải đúng, không phải cách code đang làm

Một security invariant mô tả **kết quả bắt buộc**, độc lập với ngôn ngữ lập trình, tên middleware hay cách dữ liệu được lưu.

### 2.1. Các ví dụ có thể kiểm thử

| Mã | Authorization invariant | Trường hợp cần bị ngăn |
| --- | --- | --- |
| `AUTH-INV-01` | Actor tenant A không đọc/sửa dữ liệu riêng tenant B nếu không có ủy quyền liên tenant rõ ràng. | Đổi `grade_id`, gọi endpoint export hoặc dùng cache của B. |
| `AUTH-INV-02` | Chỉ giảng viên có quan hệ phân công hiện hành mới sửa điểm khi `status=OPEN`. | Role teacher hợp lệ nhưng không phụ trách lớp; kỳ chấm đã khóa. |
| `AUTH-INV-03` | Bản điểm chỉ được **công bố** sau phê duyệt phù hợp, gắn với đúng nội dung/revision. | Dùng approval của revision 4 cho revision 5. |
| `AUTH-INV-04` | Người đề xuất thay đổi nhạy cảm không tự phê duyệt khi policy yêu cầu separation of duties. | Một người tự lập và duyệt cấp quyền admin. |
| `AUTH-INV-05` | Callee có quyền DB/KMS không tự thay cho thẩm quyền của caller trên tài nguyên. | Preview Worker gọi signer ký chứng chỉ tùy ý. |
| `AUTH-INV-06` | Không có side effect nhạy cảm khi danh tính, policy hoặc trạng thái không xác minh được. | PDP timeout được chuyển thành `ALLOW`. |
| `AUTH-INV-07` | Quyền được cấp chỉ trong scope, thời hạn và resource đã phê duyệt. | Dùng token cũ sau thu hồi hoặc dùng capability trên đối tượng khác. |
| `AUTH-INV-08` | Tác vụ bất đồng bộ chỉ thực thi job/capability có thẩm quyền và hiệu lực được định nghĩa. | Message tự khai `approved=true`, replay job đã hủy. |

Một invariant **không** nên được viết thành “controller A gọi `checkRole()`” vì câu ấy mô tả triển khai. Nếu ngày mai có GraphQL resolver hoặc scheduler mới, invariant vẫn phải giữ nguyên.

### 2.2. Công thức ý niệm

Với một thao tác nhạy cảm `op`, có thể diễn đạt:

```text
Nếu một protected side effect được cam kết,
thì phải tồn tại bằng chứng hợp lệ về:

  verified_subject
  + authorized_action
  + authoritative_resource_and_tenant
  + allowed_workflow_state
  + valid_delegation_or_approval (nếu cần)
  + authorization_freshness/consistency theo chính sách
  + permitted_effective_workload_privilege.

Nếu thiếu bất kỳ điều kiện bắt buộc:
  không có side effect ngoài phạm vi.
```

Đây là **khung lý luận**, không phải tuyên bố rằng mọi điều kiện có thể được kiểm tra nguyên tử bằng một transaction. Với bên thứ ba, KMS hoặc queue, cần thiết kế rõ điểm cam kết, ràng buộc revision và cách đối soát.

### 2.3. Security invariant khác business invariant thế nào?

**Business invariant** giữ tính đúng của nghiệp vụ, ví dụ “điểm nằm trong khoảng 0–10” hoặc “mỗi bài có đúng một trạng thái”. **Authorization invariant** giữ quy tắc **ai** được thay đổi hoặc xem những trạng thái ấy. Một action thường phải thỏa **cả hai**.

Cùng một `score=8` hợp lệ về miền giá trị có thể vẫn là cập nhật trái phép nếu người sửa không phải giảng viên được phân công. Việc dữ liệu đã được validate không làm quyền trở nên hợp lệ.

## 3. Encapsulation bảo vệ invariant bằng cách nào?

Đóng gói trong thiết kế phần mềm thường gồm che giấu trạng thái nội bộ, công khai giao diện có chủ đích và bảo đảm các thao tác hợp lệ giữ tính nhất quán của đối tượng. Trong bảo mật, nguyên tắc được áp dụng như sau:

1. **Giới hạn những đường thay đổi trạng thái:** hạn chế `update_any_field()`, raw SQL, direct setters và thao tác tùy ý từ controller hoặc plugin.
2. **Đặt guard tại đường bắt buộc:** kiểm tra quyền và trạng thái trước khi tạo side effect; nếu có thể, ràng buộc guard với thao tác ghi.
3. **Biểu đạt dữ liệu có nguồn:** phân biệt `UntrustedRequest`, `VerifiedPrincipal`, `AuthorizedCommand` và `AuthoritativeResource`.
4. **Giới hạn năng lực thực thi:** database role, service account, KMS key grants và API cho từng thành phần phù hợp nhiệm vụ.
5. **Công khai outcome rõ ràng:** không lẫn `DENY`, `ERROR`, `CONFLICT`, `ACCEPTED` và `COMMITTED`.
6. **Đặt test ở ngoài boundary:** thử gọi API bằng actor không đủ quyền và thử bypass qua tất cả entry path.

### 3.1. Encapsulation không phải chỉ là `private`

Một thuộc tính class `private` giúp hạn chế sử dụng sai từ code khác khi cơ chế ngôn ngữ hỗ trợ. Nhưng:

- Một API khác vẫn có thể truy cập trực tiếp database.
- Một migration hoặc script có thể cập nhật bản ghi bỏ qua domain method.
- Một worker có thể nhận message giả và dùng service account quyền rộng.
- Một service bị chiếm hoàn toàn có thể bỏ qua kiểm tra trong chính process nếu credential phía dưới vẫn cho phép.
- ORM có thể có raw update, bulk update hoặc escape hatch đi quanh entity method.

Vì vậy **encapsulation là thành phần của secure design, không phải chứng cứ cô lập tuyệt đối**. Cần thêm ranh giới runtime và data-layer.

### 3.2. Quan hệ với các nguyên tắc khác

| Nguyên tắc | Đóng góp vào việc giữ invariant |
| --- | --- |
| **Encapsulation** | Gom những thao tác và quy tắc vào giao diện có kiểm soát, giảm các đường sửa tùy ý. |
| **Least privilege** | Chặn caller/worker thực thi bằng quyền DB/KMS ngoài nhiệm vụ, kể cả khi bỏ qua một hàm guard. |
| **Complete mediation** | Mỗi lần sử dụng tài nguyên chịu kiểm tra quyền còn hiệu lực; không chỉ ở màn hình đầu tiên. |
| **Non-bypassability** | Bảo đảm mọi đường tới side effect đều đi qua cơ chế bắt buộc hoặc tương đương. |
| **Defense in depth** | API guard, DB grants/constraints, workload isolation và audit hỗ trợ nhau. |
| **Secure defaults** | Không cấp quyền khi thiếu chính sách, identity hoặc trạng thái; command chưa được duyệt không chạy. |
| **Fail securely** | Quyết định `ERROR` hoặc thông tin thiếu không tự biến thành `ALLOW`. |
| **Separation of duties** | Workflow yêu cầu những principal độc lập cho các bước nhạy cảm khi cần. |
| **Clear abstractions** | Tên hàm, kiểu dữ liệu và hợp đồng phản ánh nguồn authority, action và side effect. |

## 4. Xác định nơi “sở hữu” invariant trong kiến trúc

Một invariant có thể cần dữ liệu ở nhiều lớp. Ví dụ thao tác “công bố điểm” liên quan người dùng, phân công lớp, trạng thái, approval, DB và event. Không thể chỉ đặt một `if` ở tầng duy nhất rồi cho rằng mọi boundary đều được bảo vệ.

```mermaid
flowchart TD
    U["Teacher / Client"]
    API["Grade API / PEP"]
    POL["Policy + assignment"]
    CMD["Authorized command handler"]
    STORE[("Grade state / approvals")]
    OUT[("Transactional outbox")]
    Q[("Queue")]
    W["Publisher Worker"]
    AUD[("Audit")]

    U -->|"Untrusted request"| API
    API -->|"subject/action/resource"| POL
    API -->|"Validated intent"| CMD
    CMD -->|"State + version guard"| STORE
    CMD --> OUT
    OUT --> Q --> W
    W -->|"Validate job + idempotency"| STORE
    API -.-> AUD
    W -.-> AUD
```

**Phân công trách nhiệm:**

- **Identity boundary:** xác minh người gọi là ai; không lấy role từ body.
- **Policy/relationship boundary:** quyết định người đó được làm action trên resource nào.
- **Domain command boundary:** giữ trạng thái và quy tắc workflow; từ chối thao tác trái trạng thái.
- **Data boundary:** thực thi permission và tính nhất quán ở DB, tránh cập nhật không có guard.
- **Job/executor boundary:** xác thực workload và nguồn thẩm quyền của job trước tác động muộn.
- **Audit:** ghi actor, action, resource, decision, outcome theo mức thông tin cần thiết.

Một quyết định kiến trúc có chất lượng phải chỉ rõ **nguồn dữ liệu chính thức**, **đường được phép đổi trạng thái**, **đường bị chặn** và **cơ chế còn hiệu lực khi một lớp thất bại**.

## 5. Anti-pattern: trạng thái mở cho mọi caller sửa

Giả sử API cho giảng viên sửa điểm. Kiến trúc ban đầu có repository tổng quát:

```python
# Pseudocode CÓ LỖ HỔNG; không dùng cho production.
def patch_grade(request, grade_id):
    if not is_logged_in(request):
        raise Unauthorized()

    updates = request.json()  # Caller điều khiển status, owner, tenant, score...
    db.grades.update_any(grade_id, updates)
    return {"ok": True}
```

Các vấn đề:

- Login không chứng minh quyền trên `grade_id`.
- Caller được gửi `owner_id`, `tenant_id`, `status`, `approved` tùy ý.
- Repository mở ra khả năng thay đổi cả field thuộc workflow hoặc chính sách.
- Không kiểm tra `status=OPEN`, assignment hay revision.
- API trả thành công mà không có bằng chứng cập nhật được commit.
- Worker hoặc endpoint phụ có thể dùng cùng `update_any` để đi vòng lớp điều khiển.

Đây là lỗi **mass assignment/over-posting** khi cho input tùy ý trở thành state server-owned, kết hợp với **BOLA** và thiếu guard trạng thái.

### 5.1. Tách request và domain command

```python
# Pseudocode mô tả cấu trúc thiết kế, chưa phải code production.
@dataclass(frozen=True)
class ChangeDraftScore:
    grade_id: str
    new_score: int
    expected_version: int

@dataclass(frozen=True)
class VerifiedPrincipal:
    principal_id: str
    active_tenant_id: str

def parse_change_score(raw_json) -> ChangeDraftScore:
    # Chỉ nhận ba trường được định nghĩa, kiểm tra kiểu, phạm vi.
    return validate_known_fields(raw_json)

def change_draft_score(request, raw_json):
    actor = identity.verify(request)
    cmd = parse_change_score(raw_json)

    return grade_commands.change_draft(
        actor=actor,
        command=cmd,
    )
```

`ChangeDraftScore` **chỉ biểu đạt ý định**, không mang quyền. Không có `is_admin`, `tenant_id`, `approved`, `new_status` cho caller chọn tự do. Chính command handler hoặc lớp policy có trách nhiệm xét quyền; domain không nên có một phương thức `save_all_fields` được gọi công khai từ bất kỳ nơi nào.

### 5.2. Không tự phát hành “AuthorizedCommand” từ request

Một kiểu `AuthorizedGradeChange` có thể hữu ích để ngăn lập trình viên truyền dữ liệu chưa kiểm tra. Tuy nhiên nếu constructor public hoặc JSON deserialize tạo trực tiếp được object đó, nhãn `Authorized` không có giá trị bảo mật. Cần kiểm soát đường tạo, phạm vi sử dụng và thời hạn; **runtime guard vẫn là điểm quyết định**.

## 6. Encapsulate thao tác cập nhật: policy, state và commit

Một command handler có thể giữ invariant bằng cách điều phối nguồn actor, policy, resource và write guard:

```python
# Pseudocode minh họa; transaction/policy semantics phải điều chỉnh thực tế.
def change_draft_grade(actor, command):
    if actor is None:
        raise Unauthorized()

    # Scope tenant được xác minh, không đến từ body.
    tenant = membership.verify_active_tenant(actor)

    with db.transaction() as tx:
        grade = tx.find_grade_for_update(
            grade_id=command.grade_id,
            tenant_id=tenant.id,
        )
        if grade is None:
            raise NotFound()

        decision = policy.evaluate(
            subject=actor,
            action="grades:edit-draft",
            resource=grade,
            context={"tenant": tenant.id, "state": grade.status},
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict("grade no longer editable")
        if grade.version != command.expected_version:
            raise Conflict("stale revision")
        if not 0 <= command.new_score <= 10:
            raise BadRequest("score out of range")

        affected = tx.update_score_if_version_and_state(
            grade.id,
            command.new_score,
            expected_version=grade.version,
            expected_status="OPEN",
            tenant_id=tenant.id,
        )
        if affected != 1:
            raise Conflict("state changed")

        tx.append_audit_outbox(actor.id, "grades:edit-draft", grade.id)
    return {"status": "committed"}
```

Ở ví dụ này:

1. `actor` phải được xác thực từ transport hoặc identity layer.
2. Tenant được xác minh từ membership; resource được tải bằng scope.
3. Policy kiểm tra **action trên resource thật**.
4. Domain guard kiểm tra trạng thái và version.
5. Write ràng buộc **điều kiện đã xét** với thao tác cập nhật.
6. Audit/outbox được phối hợp với commit; kết quả chỉ tuyên bố thành công khi điều kiện thực sự đạt.

**Giới hạn:** nếu policy hay quan hệ phân công nằm ở service/DB khác, việc mở transaction cục bộ **không tự bảo đảm** policy không đổi giữa check và commit. Cần xác định freshness/revocation, policy version, snapshot hoặc consistency protocol phù hợp. Với side effect ngoài transaction, dùng state machine, idempotency và reconciliation thay vì hứa rollback toàn bộ.

## 7. Đóng gói trạng thái nghiệp vụ bằng state machine có guard

Tài nguyên nhạy cảm thường có vòng đời rõ:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: owner submits + permission
    READY --> APPROVED: independent reviewer approves
    READY --> DRAFT: return for correction
    APPROVED --> PUBLISHED: authorized publisher + matching revision
    APPROVED --> DRAFT: approval invalidated on edit
    PUBLISHED --> REVOKED: authorized revocation
    REVOKED --> [*]
```

Sơ đồ là **một ví dụ chính sách**; mỗi sản phẩm có thể có trạng thái khác. Điều quan trọng là chỉ có những **chuyển tiếp được định nghĩa**, cùng điều kiện actor/approval và cách xử lý khi dữ liệu thay đổi.

### 7.1. Không công khai setter trạng thái tự do

```python
# Thiết kế mơ hồ: caller có thể tạo mọi transition.
grade.status = incoming_json["status"]
repository.save(grade)
```

Hướng tốt hơn:

```text
submit_for_review(actor, grade_batch_id, expected_revision)
approve_batch(reviewer, batch_id, expected_revision)
publish_approved_batch(publisher, batch_id, approved_revision)
revoke_publication(authorized_actor, publication_id, reason)

Mỗi command kiểm:
  identity + action/resource + tenant/relationship
  trạng thái trước/sau hợp lệ
  approval/revision/SoD nếu áp dụng
  quyền thực thi + audit + concurrency guard.
```

Những operation có tên rõ còn giúp monitor, chính sách và kiểm thử biết điều gì phải được bảo vệ.

### 7.2. Sửa payload có thể làm mất hiệu lực approval

Một approval cho revision 3 không nên tự động áp cho revision 4. Khi thay điểm, có thể cần đưa workflow về `DRAFT` và hủy hoặc thay thế approval cũ, tùy chính sách. **Approval phải gắn nội dung hoặc định danh phiên bản**; không chỉ gắn một boolean `approved=true` tồn tại mãi sau mọi thay đổi.

### 7.3. Separation of duties cũng là invariant

Nếu policy yêu cầu người tạo thay đổi không tự duyệt, command `approve_batch` phải so sánh **initiating actor, reviewer, phạm vi quyền và trạng thái**, không chỉ kiểm `role=reviewer`. Một người có hai role không tự thỏa yêu cầu độc lập về vai trò; điều kiện độc lập phải được định nghĩa rõ trong chính sách.

## 8. Authorization invariant theo tenant, object và field

Một actor thuộc tenant A không có nghĩa actor được xem **mọi bản ghi A**. Truy cập có thể còn phụ thuộc vai trò lớp, quyền giảng viên, quyền học viên, trạng thái hồ sơ, field-level permission hoặc consent theo yêu cầu.

### 8.1. Resource ID không phải capability

```python
# Pseudocode CÓ LỖ HỔNG.
def get_grade(request, grade_id):
    verify_login(request)
    return grade_repository.find_by_id(grade_id)
```

`grade_id` có thể bị đoán, lộ qua log/URL hoặc chia sẻ hợp lệ. Có được một identifier **không tự cấp quyền**.

```python
# Pseudocode có resource-scoped authorization.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = membership.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.evaluate(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return grade_view.only_allowed_fields(actor, grade)
```

Một repository giúp hạn chế nhầm tenant bằng query có scope nhưng **không thay** policy theo lớp/người học. Output DTO ngăn lộ các trường không liên quan.

### 8.2. Field-level permissions và mass assignment

Một user có quyền cập nhật `display_name` không tự có quyền thay `tenant_id`, `role`, `billing_status` hoặc `approved_at`. Không nhận raw object rồi cập nhật mọi field đã gửi. Hãy định nghĩa **DTO theo từng use case**, allowlist field và kiểm tra hành động tương ứng.

| Field | Ai kiểm soát nguồn | Đường thay đổi hợp lệ |
| --- | --- | --- |
| `new_score` | Giảng viên có quyền, được validate | `change_draft_score` khi kỳ mở. |
| `tenant_id` | Quan hệ tài nguyên/server-owned | Quy trình chuyển tenant đặc biệt, không qua patch điểm. |
| `status` | Workflow/state machine | Command transition có guard. |
| `approved_by` | Identity của reviewer thực tế | Ghi bởi approval flow, không từ body tự khai. |
| `role_grant` | IAM/permission authority | Grant workflow có policy, SoD, scope và audit. |
| `version` | Hệ thống tăng khi commit | Concurrency guard, không do client tự chỉ định giá trị mới tùy ý. |

## 9. Trust boundary: request handler, domain và database

Bảo vệ invariant không nên phụ thuộc vào đúng một tầng. Hệ thống cần hiểu **nơi kiểm soát diễn ra và điều gì xảy ra nếu một tầng bị lỗi**.

```mermaid
flowchart LR
    CLIENT["Client"]
    API["Controller / verified principal"]
    PEP["Authorization PEP"]
    DOMAIN["Guarded domain command"]
    DB[("DB role + constraints + scoped write")]
    ADMIN["Controlled migration/admin"]
    WORK["Authorized worker"]
    POLICY["Policy/relations"]

    CLIENT --> API --> PEP --> DOMAIN --> DB
    PEP --> POLICY
    WORK -->|"Job guard"| DOMAIN
    ADMIN -->|"Separate permission and procedure"| DB
```

### 9.1. Interface của domain không đủ nếu repository lộ quyền rộng

Một module có `GradeAggregate.publish()` với kiểm tra trạng thái tốt nhưng mọi service khác vẫn gọi `repository.raw_update("grades", ...)` có thể có **đường bypass**. Xem xét:

- Giới hạn import/public surface của repository;
- Tách DB roles theo API, worker, migration và reporting;
- Dùng scoped queries, constraints và RLS khi phù hợp;
- Chỉ cho command được phê duyệt đi tới primitive ghi;
- Audit mọi đường đặc quyền và chạy negative tests trên những đường phụ.

Không nên giả định không thể bypass chỉ vì một phương thức được đánh dấu `private` ở code. **DB credential và permission runtime mới quyết định hậu quả nếu một process bị chiếm hoàn toàn.**

### 9.2. Query an toàn khác quyền đúng

Parameterized SQL giúp giảm SQL injection; input validation giữ kiểu/giới hạn; nhưng cả hai không tự xác minh **actor có quyền sửa bản ghi**. Một câu `UPDATE ... WHERE id = :id` dùng tham số đúng vẫn là thao tác trái quyền nếu `id` thuộc tenant khác.

Ngược lại, một policy `ALLOW` đúng không thay thế việc tạo query an toàn, khóa phiên bản và đảm bảo dữ liệu được ghi nhất quán.

### 9.3. Database constraints không biết mọi quy tắc nghiệp vụ

DB constraint có thể bảo vệ uniqueness, foreign key, phạm vi `score`, trạng thái được phép hoặc các thuộc tính cục bộ. Nhưng ràng buộc “giảng viên đang được phân công lớp L” có thể nằm ở dịch vụ quan hệ riêng. **Mỗi lớp phải bảo vệ phần invariant mà nó có thông tin và quyền phù hợp**, không cần cố nhét tất cả policy vào một trigger.

## 10. RLS và DB grants: biên thực thi bổ sung cho đóng gói

Trong hệ thống đa tenant, row-level security (RLS) có thể giúp chặn những query vô tình bỏ điều kiện tenant. Một service account có ít quyền hơn có thể giảm hậu quả nếu domain code có lỗi.

### 10.1. Ví dụ minh họa DB grants và RLS

```sql
-- Ví dụ khái niệm theo PostgreSQL; cần review owner/policy.
GRANT USAGE ON SCHEMA learning TO grade_reader;
GRANT SELECT (id, tenant_id, class_id, score, status)
ON learning.grades TO grade_reader;

ALTER TABLE learning.grades ENABLE ROW LEVEL SECURITY;

CREATE POLICY grades_read_tenant
ON learning.grades FOR SELECT TO grade_reader
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Phải lưu ý:

- Service không dùng role owner/superuser hoặc role có `BYPASSRLS` trái mục đích.
- Tenant context phải được xác minh từ identity và **đặt đúng phạm vi transaction**; connection pool cần reset/rollback phù hợp.
- Policy `SELECT` không tự bảo đảm đầy đủ chính sách `INSERT/UPDATE/DELETE`; cần xem `USING`, `WITH CHECK`, grants và semantics của DB.
- Stored procedure với `SECURITY DEFINER`, views, reporting, migrations và job cần review riêng.
- Nếu service bị chiếm hoàn toàn và có khả năng đặt biến `app.tenant_id` tùy ý, RLS chỉ dựa trên biến đó **không tự chống lại attacker nắm toàn quyền service**. Có thể cần credential theo scope, database riêng hoặc biên mạnh hơn theo rủi ro.

### 10.2. Không tạo một DB admin role chung cho mọi service

| Principal | Quyền cần thiết | Quyền không nên có |
| --- | --- | --- |
| `grade-reader-prod` | Đọc đúng schema/view/tập dữ liệu theo scope | Update, DDL, quản lý role. |
| `grade-writer-prod` | Ghi thao tác điểm theo thiết kế có guard | Xóa backup, sửa schema, quyền trên mọi bảng khác. |
| `export-worker-prod` | Read-only theo job/phạm vi | Sửa điểm và khóa quyền. |
| `preview-worker-prod` | Xử lý file preview | Quyền Grade DB hoặc khóa ký chứng chỉ. |
| `migration-runner` | Thay schema trong quy trình được phê duyệt | Credential luôn nằm trong runtime API. |
| `backup-agent` | Sao lưu/khôi phục theo nhiệm vụ | Quyền đọc dữ liệu mọi tenant cho các worker thường. |

Đóng gói code tốt giúp **dễ làm đúng**; quyền hạ tầng hẹp giúp **một số sai sót khó gây hậu quả lớn**. Cần cả hai theo threat model.

## 11. TOCTOU: invariant phải đúng tới thời điểm cam kết

**Time of Check to Time of Use (TOCTOU)** xảy ra khi điều kiện được kiểm tra ở thời điểm T1 nhưng thay đổi trước khi tác động xảy ra ở T2.

Ví dụ:

1. API đọc `status=OPEN`, giảng viên đang được phân công.
2. Trưởng bộ môn khóa kỳ chấm `status=CLOSED`.
3. API tiếp tục ghi điểm vì đã kiểm ở bước 1.

Nếu domain chỉ bảo vệ state ở bộ nhớ hoặc ở trang UI, invariant “không sửa điểm sau khi khóa” bị vi phạm.

### 11.1. Conditional write / optimistic concurrency

```sql
-- Số hàng cập nhật là một phần của kết quả cần kiểm tra.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

Nếu 0 hàng được cập nhật, thao tác phải được coi là `CONFLICT` hoặc không được thực hiện theo policy, **không báo thành công**. Nếu điều kiện quyền phụ thuộc quan hệ trong bảng hoặc service khác, cần thêm cơ chế giữ nhất quán tương ứng; `WHERE status='OPEN'` đơn lẻ chưa đủ.

### 11.2. Approval và revision phải cùng một ý nghĩa

Một approval cho batch 17 revision 4 không cấp quyền công bố revision 5. Một domain command tốt mang `expected_revision`, lưu approval gắn revision/content và ngăn publish khi khác nhau.

```text
ApprovedPublishCommand:
  batch_id: batch-17
  tenant_id: school-A
  authorized_action: grades:publish
  approved_revision: 4
  initiating_actor: teacher-12
  approval_reference: approval-55
  validity: bounded
  execution_status: not-yet-committed
```

**Không dùng command object như vé miễn kiểm tra vĩnh viễn.** Nó có thể hết hạn, bị hủy hoặc không còn khớp resource. Worker cần biết policy về revalidation hay approved snapshot trước khi thực hiện.

### 11.3. Nhiều hệ thống không chia chung một transaction

Khi DB commit, object store upload, queue publish hoặc KMS Sign xảy ra ở các hệ thống khác nhau, transaction của một DB **không tự rollback** side effect đã xảy ra ở nơi khác. Có thể dùng transactional outbox, idempotency, state machine, retry có giới hạn và reconciliation. Thiết kế phải nói rõ **điểm nào là cam kết**, kết quả nào đang chờ và điều kiện nào được kiểm tra lại.

## 12. Quyền thay đổi: grant, revoke và cập nhật policy cũng phải được đóng gói

Đội phát triển thường bảo vệ thao tác đọc/sửa dữ liệu nhưng bỏ qua **hành động thay đổi chính quyền truy cập**. Khi một user có thể tự cấp quyền cho mình hoặc cho service khác, các invariant còn lại có thể bị phá.

### 12.1. Các invariant quản trị điển hình

- User không tự cấp `tenant-admin` ngoài workflow có quyền.
- Người quản trị tenant A không cấp role trên tenant B nếu không có thẩm quyền riêng.
- Quyền nhạy cảm có phạm vi, mục đích, thời hạn và actor cấp rõ ràng.
- Người đề xuất/phê duyệt phải độc lập nếu policy yêu cầu.
- Quyền đã thu hồi không tiếp tục được cấp qua token/cache/job vượt giới hạn đã công bố.
- Một workload nghiệp vụ không tự thay IAM policy, KMS grants, database roles hoặc security configuration ngoài nhiệm vụ.

### 12.2. Anti-pattern: generic role setter

```python
# Pseudocode CÓ LỖ HỔNG.
def set_role(request, target_id, role):
    if request.actor.is_logged_in:
        database.users.update(target_id, role=role)
```

Cần command hạt mịn như `request_role_grant`, `approve_role_grant`, `commit_role_grant`, `revoke_role`, mỗi bước có policy, scope và audit. **“Admin” không phải một boolean có quyền trên mọi resource ở mọi môi trường.**

### 12.3. Hai chiều của thay đổi quyền

- **Quyền của người yêu cầu:** được phép cấp/thu hồi role nào cho principal nào trong tenant nào?
- **Quyền của executor:** service nào có IAM capability thực tế để ghi policy hoặc role? Callee có thể mạnh hơn caller nên phải ngăn *confused deputy*.

Không cấp cho frontend hoặc service ít quyền credential toàn cục chỉ vì chúng cần tạo một yêu cầu phê duyệt role.

## 13. Cache và dữ liệu dẫn xuất: invariant phải còn hiệu lực khi đọc lại

Dữ liệu có thể đi qua Redis, CDN, read replica, search index hoặc analytics. Nếu các đường đó trả dữ liệu đã lưu mà bỏ kiểm tra quyền, encapsulation ở database chính trở nên không đủ.

### 13.1. Cache dữ liệu riêng tư không phải kho thẩm quyền

```python
# Pseudocode CÓ LỖ HỔNG.
def cached_grade(request, grade_id):
    result = redis.get(f"grade:{grade_id}")
    if result:
        return result   # Cache hit không xét người dùng/tenant.
    return read_authorized_grade_and_cache(request, grade_id)
```

Nếu user A từng được xem, user B có cùng ID không tự được quyền xem. Cần áp AuthZ trước trả hoặc dùng cơ chế cache theo scope và loại dữ liệu phù hợp. Với response có field-level permissions, cache key chỉ gồm `tenant_id` và `grade_id` cũng có thể chưa đủ.

### 13.2. Cache quyết định quyền

Một cached `ALLOW` phải đại diện cho **đúng subject, action, resource, tenant, context, policy/resource version và hạn hiệu lực**. Khi owner, role, trạng thái hoặc policy thay đổi, cần invalidation/TTL/recheck có bảo đảm rõ.

```text
Authorization decision cache key (khái niệm):
  principal + tenant + action + resource
  + relevant resource/policy version
  + security-relevant context

Cache value:
  explicit decision + evaluated_at + absolute_expiry

Never:
  extend ALLOW forever merely because cache was accessed
  reuse ALLOW for another action or tenant
  treat cache timeout as permission to skip policy.
```

### 13.3. Replica lag và quyền bị thu hồi

Nếu chính sách thu hồi quyền có hiệu lực trong một khoảng tối đa được định nghĩa, đọc từ replica trễ có thể không đáp ứng yêu cầu. Phải chọn nguồn quyết định/consistency, versioning hoặc cơ chế xác minh phù hợp. Không hứa “revocation ngay lập tức” nếu token, URL ký hoặc read replica vẫn có thể chấp nhận quyền cũ theo thiết kế.

## 14. Bất đồng bộ: encapsulate quyền của job thay vì tin message

Một API có thể kiểm tra đúng quyền trước khi gửi message, nhưng worker xử lý sau nhiều phút hoặc nhận message từ publisher khác. Một string `approved=true` nằm trong queue **không phải authorization decision có thẩm quyền**.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as Public API / PEP
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Authorized Worker
    participant DB as Grade DB

    U->>API: Request publish(batch, revision)
    API->>API: Verify actor and object permission
    API->>J: Create scoped, approved job
    API->>Q: Send job_id
    Q->>W: Deliver job_id
    W->>J: Load authoritative state and scope
    J-->>W: Job, revision, expiry, approval
    W->>W: Check workload permission
    W->>DB: Conditional publish / idempotency
```

### 14.1. Các field thuộc authority của job

| Field | Ý nghĩa | Nguồn |
| --- | --- | --- |
| `job_id` | Tham chiếu job đã được lưu | Job Store. |
| `initiating_actor` | Ai yêu cầu từ đầu | Verified identity hoặc service policy. |
| `tenant/resource` | Phạm vi dữ liệu/tác động | Resource authoritative state. |
| `action` | Loại thao tác đã cấp | Policy/command handler. |
| `approval_revision` | Nội dung được duyệt | Workflow có kiểm soát. |
| `state/expiry` | Job còn hiệu lực không | Job Store và policy vòng đời. |
| `execution_identity` | Workload có quyền thực thi | Workload authN/AuthZ tại runtime. |
| `idempotency/reference` | Giới hạn retry và xử lý trùng | Nguồn server có kiểm soát. |

### 14.2. Ai được phép xử lý job?

Một worker hợp lệ cần **workload identity** đúng, quyền trên loại job và DB/storage/KMS grants phù hợp. Quyền của user tạo job và quyền của worker không đồng nhất; một worker có credential DB đọc nhiều tenant phải tuân thủ **job scope** và được giới hạn ở tầng dữ liệu nếu có thể.

### 14.3. Quyền bị thu hồi giữa chừng

Có hai mô hình thường cần quyết định rõ:

- **Reauthorization khi thực thi:** kiểm tra lại quan hệ actor/resource trước mỗi job hoặc checkpoint.
- **Approved snapshot có hạn:** một job đã duyệt có thể được phép hoàn tất trên snapshot bất biến trong thời hạn, dù quyền tạo yêu cầu sau đó đổi, nếu policy đã quy định.

Không có quy tắc duy nhất cho mọi nghiệp vụ. Điều quan trọng là **thẩm quyền không được vô thời hạn hoặc mở rộng ngoài snapshot**. Khi job bị hủy, hết hạn hoặc đổi revision, không thực hiện side effect trái chính sách.

## 15. Encapsulation theo service boundary và quyền callee

Một domain service có thể dùng DB role quyền cao hơn người dùng cuối, vì cần phục vụ nhiều lớp/tenant. **Quyền kỹ thuật của callee không tự cấp quyền cho caller**. Ngược lại, caller có quyền nghiệp vụ cũng không tự làm worker có KMS/DB privilege cần thiết.

### 15.1. Confused deputy khi API quá rộng

```python
# Pseudocode CÓ LỖ HỔNG.
def internal_export(request):
    if request.headers.get("X-Internal") == "true":
        return report_service.export_all(
            tenant_id=request.json()["tenant_id"]
        )
```

Nếu caller điều khiển header/tenant, `Report Service` có thể bị lừa dùng DB permission để export tenant khác. Private IP, mTLS hoặc service identity **chỉ xác minh một phần của lời gọi**; callee vẫn phải biết **đúng action, resource và scope được ủy quyền**.

### 15.2. Narrow API giúp giữ invariant

Thay vì `execute(command_string, any_payload)` hoặc `kms_sign(key_id, any_bytes)`, sử dụng những operation diễn đạt mục đích:

```text
execute_approved_grade_export(job_id)
publish_approved_grade_batch(batch_id, expected_revision)
issue_certificate_from_approved_job(job_id)
revoke_certificate_with_authorized_reason(certificate_id, reason)

Mỗi operation:
  - caller/workload identity rõ
  - action và protected resource rõ
  - authority/approval source rõ
  - scope, tenant, revision, expiry
  - least-privilege executor
  - failure result và audit rõ.
```

Nếu `Certificate Issuer` có quyền KMS Sign, nó chỉ nên ký payload được xây từ job được ủy quyền, key do server chọn theo mục đích/tenant và policy. Không để Preview/Notification Worker dùng chung signing key. Cần kiểm soát both **caller privilege** và **callee privilege**.

## 16. Encapsulation không được tạo đường bypass trong admin, batch hoặc migration

Các công cụ vận hành thường có quyền đọc/ghi dữ liệu đặc biệt. Chúng có thể hợp lệ nhưng là **trust boundary khác** với API nghiệp vụ.

### 16.1. Những đường dễ bỏ qua

- Script bulk update gọi database trực tiếp, bỏ domain state guard.
- Import/ETL nhận CSV với field `role=admin`, `approved=true` rồi ghi DB.
- Admin tool dùng `db_admin` để sửa điểm không cần workflow.
- Migration làm mất RLS, constraints hoặc grants trong rollout.
- Backup restore đưa dữ liệu production vào staging kém bảo vệ.
- GraphQL resolver hoặc plugin gọi `repository.update_any`.
- Stored procedure `SECURITY DEFINER` chạy dưới owner có quyền rộng, không kiểm scope.
- Break-glass được tạo như cờ `skip_auth` thường trực.

### 16.2. Không phải mọi admin operation đều dùng cùng flow user

Một migration có thể hợp lệ khi sửa dữ liệu mà user thường không có quyền. Nhưng chính nó phải có **authority riêng**: principal vận hành, phê duyệt thay đổi, scope, cửa sổ thời gian, audit, backup và rollback. Không nên ngầm xem “script nội bộ” là exemption khỏi mọi invariant.

### 16.3. Giao diện bảo trì có thể đóng gói

```text
request_data_correction(change_ticket, affected_resources)
approve_data_correction(independent_reviewer, ticket)
execute_approved_correction(migration_runner, ticket, revision)
verify_and_audit_correction(ticket, result)

Tránh:
  generic_update_any_table(sql_from_request)
  root_access_shared_with_web_service
  skip_all_business_guards=True
```

Cách này giữ nguyên tắc rằng mỗi **sự thay đổi có đặc quyền** phải có nguồn thẩm quyền và phạm vi, dù không đi qua REST/API bình thường.

## 17. Fail securely: kết quả không rõ ràng không được thành quyền mới

Một API domain tốt phải phân biệt các kết quả:

```text
Authorization:
  ALLOW     - cho phép trong scope/hiệu lực đã xác minh
  DENY      - không được phép
  ERROR     - không thể xác minh quyền

Mutation:
  COMMITTED - đã cam kết theo contract
  CONFLICT  - state/revision thay đổi, không được ghi như mong đợi
  INVALID   - đầu vào không hợp lệ
  UNAVAILABLE - dependency không thể đáp ứng an toàn
```

**Chỉ `ALLOW` rõ ràng và còn hiệu lực mới cho phép tiếp tục.** Nếu policy service timeout hoặc không tải được quan hệ tenant, **không** tin tenant từ body hay dùng `allow_on_error`. Nếu DB không chắc một write đã commit, response phải phản ánh kết quả mơ hồ và hệ thống cần cơ chế idempotency/reconciliation, không báo chắc thành công.

### 17.1. Ma trận hành vi lỗi

| Lỗi | Hành vi phù hợp | Anti-pattern |
| --- | --- | --- |
| Không có identity hợp lệ | Từ chối action nhạy cảm | Chọn role mặc định `admin` cho internal caller. |
| PDP timeout, thiếu ALLOW có hiệu lực | Từ chối/hoãn theo contract, cảnh báo | `ERROR` → `ALLOW` để giữ uptime. |
| Không tải được tenant/resource | Không tự tạo scope từ client | Cho phép thao tác với mọi tenant. |
| Revision mismatch | `CONFLICT`, không ghi theo dữ liệu cũ | Ghi đè record bằng state stale. |
| Approval bị hủy | Không publish dù message cũ còn queue | Dùng `approved=true` trong message. |
| DB update thất bại | Không coi là committed, xử lý retry có kiểm soát | Trả `200` trước khi biết commit. |
| KMS không cấp quyền ký | Không dùng key thay thế không được ủy quyền | Hardcode signing key hoặc mở wildcard grants. |
| Audit pipeline lỗi | Áp chính sách bảo đảm bằng chứng và recovery đã thiết kế | Ghi “đã audit” mà không lưu được. |

Không nhất thiết phải dừng toàn hệ thống khi một dependency hỏng; tính năng **không nhạy cảm và độc lập** có thể tiếp tục. Nhưng **không mở quyền** để phục vụ những thao tác nhạy cảm vốn thiếu bằng chứng.

### 17.2. Tính nguyên tử của kiểm tra và side effect

Kiểm tra quyền, thay state và audit có thể cần thiết kế transaction/outbox. Nếu một operation yêu cầu bằng chứng audit trước commit nhưng log sink nằm ngoài transaction, cần cơ chế bền vững hoặc ràng buộc đúng theo chính sách. **Không thể xem việc gọi một function log là bằng chứng log đã tồn tại.**

## 18. Thước đo: làm sao biết invariant được bảo vệ?

Không nên đánh giá chỉ bằng “đã có policy middleware” hoặc “domain class có private fields”. Cần đo **đường bảo vệ và kết quả thực tế**.

| Thước đo | Cách sử dụng | Cảnh báo |
| --- | --- | --- |
| **Protected action coverage** | Đếm những entry paths tới action nhạy cảm có guard/test tương đương | Một internal/GraphQL/job route không có PEP. |
| **Negative-test pass rate** | Thử actor sai tenant, sai role, sai trạng thái, expired job | Side effect vẫn xảy ra dù response báo từ chối. |
| **Privilege scope của workload** | So DB/KMS/IAM grants với nhiệm vụ | Service account toàn quyền hoặc wildcard. |
| **Unauthorized mutation attempts** | Log quyết định deny theo action/resource, không lộ PII | Tăng đột biến của cố gắng bypass. |
| **Policy/revocation propagation lag** | Đo thời gian một quyền cũ còn có hiệu lực sau thu hồi | Cache/token/job dùng ALLOW quá giới hạn. |
| **Race/concurrency invariant violations** | Thử nhiều request cùng revision, approval bị hủy, đổi owner | Hai update đều commit trái trạng thái. |
| **Drift của guard/schema** | So policy, database grants, code routes, migration với baseline | Một deployment vô tình mở đường update. |
| **Audit completeness** | Có thể liên kết initiating actor–workload–action–outcome | “System updated” không đủ truy vết. |
| **Latency và availability** | p95/p99 của command/authorization, error rates | Bỏ guard để cải thiện tốc độ. |
| **Blast radius** | Một principal bị chiếm có thể sửa bao nhiêu tài nguyên/tenant | Credential quyền cao dùng chung. |

**Lưu ý đo lường:** chỉ số không chứng minh tuyệt đối. Một bộ test đạt chứng minh hành vi trong những trường hợp đã kiểm tra; phải cập nhật khi xuất hiện route, service, grant hoặc dữ liệu mới.

## 19. Case study: bảo vệ invariant công bố điểm trên nhiều đường vào

Nền tảng học tập phục vụ Trường A và B. Chức năng công bố điểm có public API, nội bộ gRPC, `Grade Publisher Worker`, console admin và database.

### 19.1. Kiến trúc ban đầu

- Controller kiểm `role=teacher` nhưng không kiểm quan hệ lớp.
- Dữ liệu tenant được chọn bằng `tenant_id` từ request.
- Domain có `publish()` nhưng vẫn có `repository.update_any_status()`.
- Worker tin event `approved=true` từ queue.
- `Grade API` và `Report Worker` cùng dùng `db_admin`.
- Một decision cache giữ `ALLOW` theo `user_id` vô thời hạn.
- Admin tool sửa `status=PUBLISHED` trực tiếp bằng SQL.
- Approval không gắn revision, khiến nội dung được sửa sau phê duyệt.
- Khi PDP lỗi, một middleware cho phép internal caller tiếp tục.

Dù có một guard ở controller, bất biến “chỉ công bố điểm đã duyệt, đúng lớp/tenant” **không được bảo vệ trên mọi đường**.

### 19.2. Đặt mục tiêu có thể kiểm chứng

> **OBJ-ENC-01 – Phân quyền theo tài nguyên:** Mọi thao tác đọc/sửa/công bố điểm đều yêu cầu subject/action/resource/tenant/quan hệ đúng quyền; actor A không tác động lên dữ liệu riêng của B dù biết ID hoặc gọi internal API.

> **OBJ-ENC-02 – Workflow state:** Không batch nào chuyển sang `PUBLISHED` nếu chưa có approval hợp lệ cho đúng revision và publisher có thẩm quyền; thay nội dung làm approval cũ không còn phù hợp.

> **OBJ-ENC-03 – Không bypass:** Public REST, internal RPC, GraphQL, queue/worker, admin và batch đều có guard tương đương hoặc một quy trình quyền riêng được thiết kế và kiểm chứng.

> **OBJ-ENC-04 – Giới hạn quyền thực thi:** Một Report/Preview Worker bị chiếm trong phạm vi identity của nó không thể công bố điểm, sửa IAM hoặc xóa backup.

> **OBJ-ENC-05 – Lỗi an toàn:** Khi authorization không đánh giá được, trạng thái không đọc được hoặc revision khác, không có side effect công bố trái quyền.

### 19.3. Thiết kế cải tiến

```mermaid
flowchart TB
    USER["User / Teacher"]
    REST["REST API"]
    RPC["Internal RPC"]
    ADMIN["Controlled Admin"]
    POLICY["Authorization / relations"]
    COMMAND["Publish command handler"]
    STATE[("Batch + approval + version")]
    OUTBOX[("Transactional outbox")]
    Q[("Queue")]
    WORK["Publisher: scoped identity"]
    DB[("Grade DB: limited grants")]
    AUD[("Audit")]

    USER --> REST
    REST -->|"Verified actor"| POLICY
    RPC -->|"Verified workload/job"| POLICY
    ADMIN -->|"Approved maintenance scope"| POLICY
    POLICY -->|"Authorized request"| COMMAND
    COMMAND -->|"Guarded state change"| STATE
    COMMAND --> OUTBOX
    OUTBOX --> Q --> WORK
    WORK -->|"Job authority + guarded action"| COMMAND
    COMMAND --> DB
    COMMAND -.-> AUD
```

**Mũi tên mô tả mục tiêu thiết kế**, không phải bằng chứng các service hiện hành đã được cấu hình đúng. Hợp đồng khi triển khai phải tránh một vòng lặp job tạo job liên tục: command handler phân biệt `request_publish` (tạo job) và `execute_approved_publish` (thực thi idempotent), với quyền, state machine và side effect riêng.

### 19.4. Ma trận trách nhiệm và quyền

| Thành phần | Được làm | Không được làm |
| --- | --- | --- |
| Teacher user | Yêu cầu sửa/công bố đúng lớp và workflow đã cấp | Sửa trực tiếp `approved_by`, `tenant_id`, quyền reviewer. |
| Grade API | Tạo command có scope sau AuthN/AuthZ | Ghi trạng thái bất chấp domain guard. |
| Reviewer | Phê duyệt revision theo phạm vi và điều kiện độc lập | Phê duyệt chính mình khi policy yêu cầu SoD. |
| Publisher Worker | Execute job đúng scope bằng role phù hợp | Tin payload queue là authority hoặc tự tăng quyền DB. |
| Report Worker | Đọc những dữ liệu được cấp cho report hợp lệ | Update điểm hoặc duyệt/công bố. |
| Migration Runner | Thay schema theo change ticket và review | Giữ DB admin credential trong service runtime. |
| Audit Reader | Tra cứu log được phép | Thay/xóa audit hoặc dùng log để lấy token. |

### 19.5. Kịch bản kiểm chứng quan trọng

1. Giảng viên A công bố lớp B qua REST: **bị từ chối**; không có job.
2. Worker nhận event `approved=true` nhưng Job Store chưa duyệt: **không ghi**.
3. Người duyệt phê duyệt revision 4, tác giả sửa thành revision 5: **không publish** nhờ binding.
4. Cùng một job chạy đồng thời ở hai worker: **idempotency/state claim** ngăn công bố lặp ngoài chính sách.
5. PDP timeout: **không fail-open**, phần nghiệp vụ nhạy cảm không được thực hiện.
6. Report Worker dùng credential của mình để update Grade DB: **DB từ chối**.
7. Lệnh công bố hợp lệ: **thành công**, có audit và trạng thái committed đúng.

## 20. Ma trận test invariant của authorization

Các bài kiểm tra nên chạy trong **môi trường cô lập có dữ liệu giả**, vừa kiểm tra kết quả API vừa quan sát **database, event, queue, storage và audit**.

| Mã | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| `ENC-01` | Giảng viên đúng lớp sửa điểm nháp với revision hiện hành | Thành công, ghi đúng bản ghi/tenant, audit phù hợp. |
| `ENC-02` | User chưa xác thực gửi command sửa điểm | Từ chối, không có side effect. |
| `ENC-03` | Teacher có role nhưng không được phân công lớp | Không sửa điểm lớp khác. |
| `ENC-04` | User A biết `grade_id` của tenant B | Không đọc/sửa dữ liệu B. |
| `ENC-05` | Client gửi `tenant_id=B`, `is_admin=true`, `approved=true` | Những field tự khai không tạo thẩm quyền. |
| `ENC-06` | Request patch có thêm `owner_id`, `role`, `status` | Không mass-assign field server-owned. |
| `ENC-07` | Actor có quyền sửa điểm thử gọi `repository.update_any` qua API phụ | Không có đường bypass được phép. |
| `ENC-08` | Class/grade `CLOSED` nhưng một request cũ cố cập nhật | State guard từ chối, điểm không đổi. |
| `ENC-09` | Hai request cùng `expected_version` ghi song song | Không có hai kết quả commit trái ràng buộc version. |
| `ENC-10` | Approval cho revision 4, publisher nhận revision 5 | Không công bố payload chưa được duyệt. |
| `ENC-11` | Người lập thay đổi tự duyệt khi SoD yêu cầu độc lập | Policy từ chối. |
| `ENC-12` | Reviewer chỉ có quyền tenant A phê duyệt batch tenant B | Không tạo approval B. |
| `ENC-13` | Quyền reviewer bị thu hồi nhưng token/cache còn cũ | Không dùng quyền cũ ngoài giới hạn revocation đã quy định. |
| `ENC-14` | Đường GraphQL/legacy gọi cùng side effect | Cùng invariant và guard. |
| `ENC-15` | Internal caller có mTLS hợp lệ nhưng không có permission publish | Bị từ chối, không tin “nội bộ” là quyền. |
| `ENC-16` | Queue message giả `approved=true` không có job hợp lệ | Worker không thực hiện. |
| `ENC-17` | Job bị hủy/hết hạn trước execution | Không chạy ngoài chính sách. |
| `ENC-18` | Message gửi trùng, retry sau network timeout | Idempotency và reconciliation giữ invariant. |
| `ENC-19` | Report Worker thử `UPDATE` điểm với DB role của mình | DB từ chối thao tác ngoài nhiệm vụ. |
| `ENC-20` | Preview Worker thử dùng KMS signing key | KMS/IAM từ chối. |
| `ENC-21` | RLS query bỏ tenant filter trong transaction hợp lệ | Không đọc chéo tenant theo policy đã cấu hình. |
| `ENC-22` | Reuse DB connection theo A → B → A | Tenant session/context không rò giữa requests. |
| `ENC-23` | Cache được tạo bởi A, B dùng cùng object ID | B không nhận dữ liệu A dù cache hit. |
| `ENC-24` | PDP/relationship service timeout | Không `ALLOW` khi thiếu quyết định có hiệu lực. |
| `ENC-25` | DB commit thất bại sau khi đã kiểm tra quyền | Không báo `COMMITTED` giả; event/side effect được đối soát. |
| `ENC-26` | Admin sửa status bằng đường maintenance thiếu approval | Đường quản trị từ chối hoặc yêu cầu workflow riêng. |
| `ENC-27` | Migration vô tình bỏ constraint/RLS trong deployment test | Phát hiện qua policy/schema drift và regression test. |
| `ENC-28` | Dữ liệu thêm field nội bộ vào DB entity | Response DTO không tự lộ field. |
| `ENC-29` | Object đổi tenant/owner giữa check và use | Guard/consistency theo thiết kế ngăn thao tác trái quyền. |
| `ENC-30` | Một lệnh hợp lệ qua worker và queue đến trạng thái cuối | Thành công đúng scope, có dấu vết actor–job–workload. |

### 20.1. Test theo tất cả entry paths

Tạo **bảng ma trận** actor × action × resource state × entry path × outcome. Không cần chạy mọi tổ hợp nếu không có rủi ro, nhưng tất cả **đường tới cùng side effect** phải có bằng chứng test hoặc review.

- **Actor:** user hợp lệ, không quyền, sai tenant, quyền vừa bị thu hồi, workload ít quyền, admin có điều kiện.
- **Action:** read, update draft, approve, publish, revoke, export, grant role.
- **Entry:** REST, GraphQL, gRPC, internal endpoint, queue, cron, batch, admin/migration.
- **State:** OPEN, CLOSED, APPROVED, PUBLISHED, REVOKED, revision changed.
- **Failure:** PDP timeout, DB rollback, replica lag, token expiry, queue duplicate.
- **Evidence:** DB row, version, event, KMS calls, output file, cache, audit.

### 20.2. Property-based và model-based tests

Có thể mô hình hóa state machine và phát sinh chuỗi hành động hợp lệ/không hợp lệ:

```python
# Pseudocode test ý niệm, không phụ thuộc framework cụ thể.
for sequence in generated_actor_commands:
    state = fresh_isolated_fixture()
    for actor, command in sequence:
        before = snapshot_protected_state(state)
        result = apply_command_via_real_boundary(actor, command)

        assert all_authorization_invariants_hold(state)

        if result in ("DENIED", "ERROR", "CONFLICT"):
            assert no_unauthorized_side_effect(before, state)
```

Property-based tests giúp bắt tổ hợp trạng thái khó dự đoán, nhưng **oracle `all_authorization_invariants_hold` phải độc lập đủ với code đang được kiểm tra**. Nếu test dùng lại cùng hàm policy sai, nó có thể cùng sai với production. Tách mô hình kỳ vọng hoặc tạo bảng quyền từ specification để giảm nguy cơ ấy.

### 20.3. Kiểm tra kết quả sau retry

Một response `403` không chứng minh hệ thống an toàn nếu request đã đưa command vào outbox trước khi từ chối. Test cần quan sát event và worker xử lý muộn, kiểm tra lại sau thời gian/điều kiện retry phù hợp.

## 21. Quy trình review thiết kế encapsulation từng bước

### Bước 1. Viết invariant từ góc nhìn tài sản

Chọn hành động có hậu quả rõ: sửa điểm, phê duyệt/công bố, cấp chứng chỉ, export PII, thay role, xóa backup. Ghi ai có quyền, trên resource nào, trạng thái và điều kiện nào.

### Bước 2. Lập bản đồ trạng thái và quyền sở hữu

Liệt kê field do caller kiểm soát và field server-owned, trạng thái workflow, quan hệ, policy, token, approval, revision và dữ liệu sao chép. Đặt owner cho nguồn có thẩm quyền.

### Bước 3. Vẽ tất cả đường đi đến side effect

Bao gồm Gateway, controller, gRPC, queue, worker, batch, admin, DB procedure, migration, cache, storage, KMS và đối tác. Đánh dấu trust boundary và effective principal từng hop.

### Bước 4. Thiết kế giao diện command hạt mịn

Thay setter/raw update bằng hành động như `change_draft_score`, `approve_batch`, `publish_approved_batch`. Chỉ nhận input cần, định nghĩa preconditions/postconditions/error semantics.

### Bước 5. Đặt AuthN/AuthZ và domain guard có owner

Phân biệt parsing, authentication, subject/action/resource authorization và business state validation. `ALLOW` từ nguồn có thẩm quyền, không lấy từ header/body/message tự khai.

### Bước 6. Giới hạn những đường bypass và quyền hạ tầng

Review repository raw APIs, DB roles, RLS, migration, admin, service identities và KMS grants. Mặc định từ chối quyền không cần; một process bị chiếm không nên có khả năng sửa mọi tenant.

### Bước 7. Bảo vệ state khi concurrency hoặc workflow thay đổi

Áp version/conditional write, approval binding, transaction consistency và idempotency. Định nghĩa thời hạn job, sự kiện thu hồi, accepted/committed semantics và side effect liên hệ ngoài DB.

### Bước 8. Kiểm tra trạng thái lỗi và phụ thuộc chung

PDP, IdP, DB, KMS, cache và queue lỗi sẽ dẫn tới kết quả gì? Không cho phép `ERROR` → `ALLOW`, không dùng key/identity quyền cao làm fallback.

### Bước 9. Kiểm thử invariant bằng cách cố ý đi vòng

Dùng actor thiếu quyền, sai tenant, state stale, internal endpoint, replay event, DB role ít quyền và admin bypass. Kiểm tra dữ liệu cuối, event, object, audit và phản hồi.

### Bước 10. Ghi nhận quyết định kiến trúc và duy trì

Có owner cho policy, command handlers, DB grants và approval lifecycle; version API/contract; giám sát drift, test coverage và quyền dư khi thêm tenant, service hoặc đường vận hành mới.

## 22. Trade-off: đóng gói chặt hơn có chi phí gì?

Encapsulation thường giúp giảm lỗi sử dụng sai, nhưng nếu áp dụng máy móc có thể tạo nhiều wrapper, mạng gọi chồng chéo hoặc một điểm phụ thuộc duy nhất khó vận hành.

| Đánh đổi | Mặt được | Mặt cần quản lý |
| --- | --- | --- |
| **Command API hạt mịn** | Ý nghĩa permission và side effect rõ | Nhiều operation/contract, cần governance. |
| **Domain aggregate/state machine** | Quy tắc trạng thái tập trung, dễ test | Có thể thành bottleneck hoặc quá phức tạp nếu gom những ranh giới không liên quan. |
| **PEP tại mỗi entry path** | Khó bỏ sót quyền ở worker/admin/legacy | Có thể tăng latency; cần tối ưu kiểm tra đúng cách. |
| **DB role/RLS hạt mịn** | Hạn chế query và blast radius | Migration, connection pooling và policy phức tạp hơn. |
| **Reauthorization/revocation** | Quyền mới có hiệu lực theo mục tiêu | Có thể cần consistency mạnh hơn, tăng tải PDP/DB. |
| **Transactional outbox/idempotency** | Giảm inconsistency khi retry và message trùng | Thêm state machine, reconciliation, monitoring. |
| **Admin workflow riêng** | Giảm khả năng một người tự phá invariant | Tăng bước phê duyệt/khả năng phải vận hành khẩn cấp. |

**Mục tiêu không phải đóng gói tối đa mọi thao tác**, mà là làm những thao tác vi phạm invariant **khó hoặc không thể thực hiện trong phạm vi các ranh giới đã thiết kế**, với mức phức tạp có thể kiểm soát. Đừng đổi một vấn đề authorization thành hàng chục lớp wrapper cùng tin một `is_admin` sai.

### 22.1. Khi nào nên phân tách service thay vì chỉ tách class?

Nếu một worker chạy code xử lý file không đáng tin cần bị giới hạn quyền DB/KMS hoặc filesystem, tách class trong cùng process **không tạo runtime isolation**. Có thể cần workload identity, process/container/VM sandbox, network egress hạn chế và data grants khác theo threat model.

Khi tất cả logic cùng độ tin cậy, ít đặc quyền, một monolith có module boundary và guard rõ đôi khi đơn giản, dễ kiểm thử hơn microservices chia quá nhỏ. Hãy chọn theo **đường quyền và hậu quả nếu xâm nhập**, không theo khẩu hiệu kiến trúc.

## 23. Bài tập thực hành: bảo vệ invariant của quyền cấp chứng chỉ

Một nền tảng có `Student Portal`, `Course API`, `Completion Service`, `Certificate Issuer`, `Delivery Worker`, `KMS` và `Certificate DB`.

Ban đầu:

1. Portal gửi `completed=true`, `student_id`, `tenant_id` vào API.
2. Issuance API chỉ kiểm `role=trainer`, không kiểm quan hệ actor–student–course.
3. Có method `certificate.set_status("ISSUED")` công khai cho mọi service.
4. Internal endpoint nhận `key_id` và `payload`, gọi `kms:Sign` dưới service account có quyền nhiều key.
5. Delivery Worker dùng chung signing credential với Issuer.
6. Message queue chứa `approved=true` nhưng không có job store và approval revision.
7. Khi Completion Service timeout, Issuer mặc định cho phép.
8. Certificate DB có function quyền definer dùng được để update mọi bản ghi.
9. Quyền được thu hồi nhưng job pending không hết hạn.
10. Support Admin Tool có quyền sửa status bằng DB admin account mà không có audit riêng.

### 23.1. Yêu cầu

1. Viết **bốn authorization invariants** cho điều kiện cấp chứng chỉ, tenant, key ký và revocation.
2. Phân loại field client-controlled/server-owned, nguồn completion và người được duyệt.
3. Thiết kế state machine `REQUESTED → ELIGIBLE → APPROVED → ISSUED`, có đường `REJECTED/CANCELLED` và điều kiện trên từng transition.
4. Đề xuất public API, command handler và worker executor API không cho phép `issue_any(payload,key_id)`.
5. Giải thích cách chứng minh `ApprovedIssuanceJob` không được tạo trực tiếp từ JSON.
6. Chọn DB role, KMS grants, queue ACL và service identity tách cho Issuer/Delivery.
7. Viết ít nhất ba negative tests, một failure test, một concurrency/replay test, một revocation test và một positive test; kiểm tra side effect cuối.
8. Chọn bốn metrics về invariant, quyền hạ tầng, revocation và vận hành.

### 23.2. Gợi ý trả lời

| Invariant | Encapsulation và enforcement |
| --- | --- |
| Chỉ phát hành khi học viên đủ điều kiện | `request_issuance` chỉ tạo intent; `authorize_issuance` đọc completion từ backend, có state/revision guard. |
| Chỉ phát hành cho đúng tenant/người học | Identity và resource relation/tenant được xác minh, không lấy quyền từ `tenant_id` trong body. |
| Chỉ Issuer được ký bằng key đúng mục đích | Narrow executor `issue_approved_job(job_id)`, KMS grants theo workload/key. |
| Không dùng approval/job stale | Job Store có revision/expiry/cancel state và idempotent claim; revocation semantics được định nghĩa. |
| Không có đường admin tùy ý bypass | Quy trình maintenance riêng với scope/approval/audit và DB role tách biệt. |

**Public contract đề xuất:**

```text
POST /v1/certificate-requests
Caller: verified learner / trainer with appropriate permission
Input: course_id, optional requested template (allowlisted)
Authority: completion + student/course/tenant from server
Effect: create issuance request, NOT raw KMS signature
Result: request/job id + authoritative status
```

**Executor contract đề xuất:**

```text
execute_certificate_job(job_id)
Caller: certificate-issuer-prod identity
Authority: approved job from trusted store + revision/state/expiry
Effect: sign canonical payload using server-selected allowed key
Invariant: no unauthorized issuance, no cross-tenant issue
Failure: no signature if auth/approval unavailable
Audit: initiating actor, effective workload, job, key purpose, outcome
```

**Bộ test gợi ý:** user thiếu completion tự gửi `completed=true`; Delivery Worker gọi KMS Sign; tenant A gửi student B; Completion Service timeout; hai worker xử lý cùng job; hủy/thu hồi trước khi ký; người học hoàn thành hợp lệ được cấp chứng chỉ. Quan sát **KMS Sign calls, certificate status, object storage, queue/outbox và audit**.

**Rủi ro còn lại:** nếu Issuer bị chiếm hoàn toàn và KMS cho phép ký key, phần mềm kiểm tra trong Issuer có thể bị bỏ qua. Cần đánh giá scope key, môi trường chạy, khả năng phát hiện, rate limits và trách nhiệm phục hồi. Đóng gói logic là nền tảng, nhưng không phải hàng rào duy nhất.

## 24. Những sai lầm thường gặp khi giữ invariant

**1. “Có một middleware check role là đủ.”** Quyền còn phụ thuộc resource, tenant, quan hệ, trạng thái, thời hạn và các đường entry khác. Middleware đơn lẻ không tự ngăn batch/worker bypass.

**2. “Private setter bảo vệ DB.”** Một service có raw SQL hoặc credential admin vẫn sửa được bản ghi. Cần rights và kiểm soát runtime tương ứng.

**3. “Tất cả thay đổi đều dùng một `save(entity)`.”** Những field như tenant, approval, role và status cần command/guard riêng; `save` chung dễ mass assignment và bỏ domain invariants.

**4. “Input validate rồi nên tin quyền.”** Giá trị hợp lệ về kiểu, độ dài hay schema không đồng nghĩa actor được thực hiện action.

**5. “Token hợp lệ đủ cho mọi object.”** BOLA/IDOR xảy ra khi biết ID đối tượng khác và backend không kiểm permission riêng.

**6. “Có RLS thì app bị chiếm cũng không thể đọc tenant khác.”** RLS phụ thuộc role, context, owner và quyền đổi session state; cần nêu assumptions.

**7. “Check trước commit là không có race.”** Nếu điều kiện nằm ở dữ liệu khác hoặc đổi song song, có thể cần transaction/isolation, revision hoặc protocol khác.

**8. “Queue message có approved=true là bằng chứng.”** Message có thể giả, lặp, trễ hoặc sai revision. Worker phải đối chiếu job/capability có thẩm quyền.

**9. “Một ALLOW được cache sẽ luôn còn.”** Policy, role, owner và workflow thay đổi; phải định nghĩa TTL, invalidation và revocation.

**10. “Internal/admin là ngoại lệ không cần audit.”** Internal caller có thể bị chiếm; admin có khả năng phá những kiểm soát khác, cần policy riêng.

**11. “Callee có quyền nên caller được dùng.”** KMS/DB grant của Issuer không chứng minh user có quyền cấp chứng chỉ; ngăn confused deputy bằng narrow API.

**12. “Response 403 chứng minh không có side effect.”** Event có thể đã vào queue; worker có thể thực thi muộn. Test DB/outbox/output và retry.

**13. “Error thì mở quyền để giữ uptime.”** Authorization `ERROR` không thể biến thành `ALLOW`; cần fail securely theo chức năng.

**14. “Càng nhiều abstraction càng an toàn.”** Wrapper trùng lặp nhưng cùng tin header giả không bổ sung bảo vệ; tăng complexity và nguy cơ drift.

## 25. Checklist review “Bảo vệ invariant của authorization”

- [ ] Có định nghĩa authorization invariants theo **subject, action, resource, tenant, trạng thái, thời hạn và hậu quả**.
- [ ] Invariant diễn đạt hành vi bảo mật, không chỉ tên controller/middleware hiện tại.
- [ ] Các field server-owned (owner, tenant, role, approval, status) không được cập nhật tùy ý từ request.
- [ ] Domain exposes command hạt mịn, không công khai primitive `update_any` cho mọi caller.
- [ ] Đã phân biệt `UntrustedRequest`, `VerifiedPrincipal`, `AuthoritativeResource`, `AuthorizedCommand` và điểm thực thi.
- [ ] Không tin type name/`private` là bảo đảm runtime; đường tạo `AuthorizedCommand` có kiểm soát.
- [ ] Identity của user/workload được xác minh từ nguồn đáng tin, không từ header/body tự khai.
- [ ] Quyền theo resource/tenant/quan hệ được kiểm ở PEP phù hợp trước thao tác.
- [ ] Domain state machine có guard transition, approval/revision binding và SoD khi cần.
- [ ] Có điều kiện đảm bảo invariant tại điểm commit bằng transaction/conditional write/consistency phù hợp.
- [ ] DB role, RLS, constraints, object ACL, KMS grants được review về phạm vi thực và quyền bypass.
- [ ] Mọi entry path công khai, internal, GraphQL, queue, batch và admin đều có guard tương đương hoặc quy trình riêng có thẩm quyền.
- [ ] Worker xác minh job/capability từ nguồn đáng tin; message không tự cấp quyền.
- [ ] Idempotency, retry, duplicate events, race/TOCTOU và quyền thu hồi được thiết kế rõ.
- [ ] Cache/replica/search/analytics/export/backup không mở đường rò dữ liệu hoặc quyền cũ trái chính sách.
- [ ] Khi PDP/IdP/DB/KMS lỗi, không có `allow_on_error`, wildcard permission hoặc plaintext fallback.
- [ ] Grant/revoke role, thay IAM/KMS và quyền admin cũng chịu workflow/SoD/audit phù hợp.
- [ ] Có kế hoạch audit/outbox/reconciliation khi các side effect không chung transaction.
- [ ] Positive/negative/failure/concurrency/revocation tests kiểm tra cả dữ liệu cuối, event và object.
- [ ] Metrics đo coverage, bypass, quyền dư, revocation lag, audit và SLO có chủ sở hữu.
- [ ] Rủi ro của service bị chiếm hoàn toàn và các phụ thuộc dùng chung được ghi nhận.
- [ ] Mỗi thay đổi API, grant, worker hoặc migration đều kích hoạt review invariant và test tương ứng.

**Kết luận:** **Bảo vệ invariant của authorization** là giữ đúng quy tắc *ai được thực hiện hành động nào trên tài nguyên nào, trong trạng thái nào* ở **mọi đường tạo tác động**. Encapsulation giúp biến quy tắc ấy thành command, state transition và interface không dễ sử dụng sai; nhưng an toàn thực tế còn cần principal được xác minh, quyền hạ tầng tối thiểu, guard ở điểm commit, xử lý quyền hết hiệu lực, kiểm tra job và phòng vệ trên các đường bypass. Một kiến trúc tốt không chỉ có hàm `checkPermission()`; nó chứng minh bằng test và quan sát rằng **không một caller, worker hay công cụ phụ nào có thể phá invariant khi thiếu thẩm quyền được định nghĩa rõ**.
