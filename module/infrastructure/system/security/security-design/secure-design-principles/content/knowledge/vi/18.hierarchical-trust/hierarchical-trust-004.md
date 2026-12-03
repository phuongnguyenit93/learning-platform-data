# Caller privilege và callee privilege

## 1. Vì sao phải phân biệt quyền của bên gọi và bên được gọi?

Trong một kiến trúc phân tầng, một thao tác nhạy cảm hiếm khi do đúng một tiến trình hoặc một người thực hiện từ đầu đến cuối. Người dùng gửi request tới API; API gọi một service khác; service đó đọc database, ký bằng KMS hoặc đẩy job vào queue để worker chạy về sau. **Mỗi bước có một chủ thể (principal), mức đặc quyền và ranh giới tin cậy riêng.**

Hai khái niệm quan trọng:

- **Caller privilege** – tập quyền và điều kiện ủy quyền của **bên khởi tạo một lời gọi** đối với thao tác và tài nguyên được yêu cầu. Caller có thể là người dùng, service, worker, CLI, job hoặc automation. Không phải caller nào cũng có cùng loại danh tính.
- **Callee privilege** – quyền mà **bên nhận và thực hiện lời gọi** có thể sử dụng trong môi trường chạy của mình, chẳng hạn database role, workload identity, quyền KMS, quyền truy cập storage, quyền quản trị hệ thống hoặc quyền do một service khác ủy thác.

Ví dụ trong nền tảng học tập:

1. Giảng viên A chỉ được xem điểm của lớp L.
2. `Grade API` được DB cấp quyền đọc bảng `grades` của nhiều lớp để phục vụ mọi request.
3. A yêu cầu `GET /grades/record-B`, trong đó bản ghi thuộc lớp của giảng viên B.
4. Nếu API chỉ xét quyền **của chính service** đối với DB mà không xét quyền **của A** với bản ghi, API có thể trả dữ liệu trái quyền.

Đây là lỗi **confused deputy** (thành phần có quyền bị lừa dùng quyền thay cho caller không đủ quyền) trong một dạng phổ biến. Callee có đủ quyền kỹ thuật để thực hiện thao tác, nhưng caller **không có thẩm quyền yêu cầu callee làm việc đó**.

**Thông điệp cốt lõi:** *callee có thể làm được* không đồng nghĩa *caller được phép yêu cầu làm*. Ngược lại, *caller có quyền trong nghiệp vụ* cũng không làm một callee ít đặc quyền tự có thêm quyền DB/KMS. Thiết kế phải kiểm soát cả **thẩm quyền yêu cầu** và **thẩm quyền thực thi** tại những điểm tương ứng.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích caller, callee, principal trực tiếp, principal khởi tạo, quyền hiệu lực và delegation qua nhiều service.
2. Phân biệt **xác thực danh tính service** với **phân quyền hành động theo người dùng, tenant và tài nguyên**.
3. Phân tích trường hợp caller ít quyền gọi callee có quyền cao và tình huống caller có quyền cao nhưng callee không có khả năng tương ứng.
4. Phát hiện confused deputy, privilege escalation, scope expansion, mất identity context, role spoofing và các đường bypass qua internal API, queue, database hoặc KMS.
5. Thiết kế hợp đồng ủy quyền an toàn, giới hạn quyền theo action/resource, chứng minh nguồn context và kiểm tra trước side effect.
6. Lập security objective, ma trận kiểm thử và dấu vết audit để đánh giá quyết định kiến trúc trước triển khai.

Bài học thuộc chương **Hierarchical trust** của module nguyên tắc thiết kế an toàn: vận dụng **least privilege, secure defaults, defense in depth, complete mediation, non-bypassability** và **fail securely** để bảo vệ ranh giới giữa các tầng tin cậy.

## 2. Những thuật ngữ cần dùng chính xác

| Thuật ngữ | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Caller** | Chủ thể trực tiếp gửi một request hoặc command tới một giao diện | “Ai thực sự tạo lời gọi này?” |
| **Initiating actor** | Người dùng, hệ thống hoặc quy trình khởi tạo công việc từ đầu | “Ai khởi xướng mục đích này?” |
| **Callee** | Thành phần nhận request, có thể quyết định hoặc thực thi một thao tác | “Thành phần nào có thể gây side effect?” |
| **Effective principal** | Danh tính có quyền thực tế tại nơi thực hiện hành động, ví dụ DB role hoặc workload identity | “Credential nào đang được DB/KMS nhìn thấy?” |
| **Authorization** | Quyết định cho phép chủ thể thực hiện action trên resource theo ngữ cảnh | “Bằng chứng quyền nào tương ứng hành động này?” |
| **Delegation** | Cấp một thẩm quyền có giới hạn cho bên khác thực hiện thay hoặc trong một phạm vi | “Ai cấp, cấp gì, trong bao lâu, có thể thu hồi không?” |
| **Impersonation** | Bên thực hiện dùng một danh tính đại diện cho chủ thể khác theo cơ chế đã định | “Có được ủy quyền hợp lệ để hành động dưới danh tính đó?” |
| **Privilege escalation** | Chủ thể đạt khả năng vượt phạm vi quyền được cấp | “Tác động vượt scope ban đầu xảy ra ở đâu?” |
| **Confused deputy** | Thành phần có quyền hợp lệ bị lừa thực hiện hành động cho bên không có quyền | “Callee có phân biệt quyền của mình và quyền của caller không?” |
| **Trust boundary** | Nơi thông tin/danh tính/quyền đi giữa những miền có giả định tin cậy khác nhau | “Thông tin nào phải xác minh lại khi qua biên?” |

**Caller trực tiếp có thể khác initiating actor.** Ví dụ worker gọi `Certificate Signer`: caller trực tiếp là `certificate-worker-prod`, còn initiating actor có thể là học viên từng yêu cầu cấp chứng chỉ hoặc một scheduler được phép tự chạy. Không nên gán tất cả lời gọi thành “người dùng X đang gọi trực tiếp” khi thực tế nhiều thành phần đang ủy thác cho nhau.

### 2.1. Xác thực và phân quyền là hai bước riêng

Một API chứng minh service A gọi mình bằng mTLS hoặc service token mới chỉ biết **A là ai**. Nó chưa chứng minh A được phép gọi `admin:grant-role` hoặc export dữ liệu của tenant B. Tương tự, biết user U đã đăng nhập không chứng minh U được sửa điểm lớp L.

Phải tách:

- **Authentication:** principal có đúng danh tính đã được xác minh?
- **Service authorization:** principal này được phép gọi operation nào của callee?
- **Business authorization:** initiating actor/job được phép làm action nào với resource, tenant và workflow state nào?
- **Execution authority:** callee có quyền DB/KMS/storage cần thiết và **không rộng hơn nhu cầu** không?

Một request hợp lệ cần đáp ứng **mọi điều kiện áp dụng**, không chỉ một bước.

## 3. Mô hình quyền hai chiều ở điểm thực thi

Xét một lời gọi `Caller → Callee → Protected resource`.

Để gây side effect, hệ thống thường phải trả lời hai câu hỏi:

1. **Caller được phép yêu cầu gì?** Quyết định dựa trên principal, action, resource, tenant, quan hệ, trạng thái và ngữ cảnh có hiệu lực.
2. **Callee được phép thực thi gì?** Quyết định dựa trên workload/DB/KMS role, capability được cấp, scope tài nguyên và chính sách hạ tầng.

Có thể biểu diễn ý định:

```text
Request may execute only if:

  authenticate(caller) == VALID
  AND caller_authorization(caller, action, resource, context) == ALLOW
  AND callee_operation_allowed(callee_identity, operation, resource) == ALLOW
  AND workflow_state_is_valid(resource, context) == TRUE
  AND required_evidence_is_fresh_and_bound_to_request == TRUE

Else:
  DENY or fail securely without side effect.
```

Đây là **mô hình logic**, không phải công thức toán học cho mọi hệ thống. Ở một job do scheduler khởi tạo, có thể không có người dùng cuối để kiểm tra; thay vào đó phải có **thẩm quyền của scheduler, job policy và trạng thái phê duyệt**. Ở một hành động được ủy quyền, permission của caller có thể được chuyển thành một capability cụ thể cho callee. Các quyền không nhất thiết tạo thành một tập vai trò xếp hạng tuyến tính để chỉ lấy giao đơn giản.

### 3.1. Tại sao không thể chỉ nhìn “mức độ cao/thấp”?

| Trường hợp | Quyền caller | Quyền callee | Quyết định đúng |
| --- | --- | --- | --- |
| Học viên yêu cầu xem điểm người khác | Chỉ xem điểm của mình | Grade API có thể đọc nhiều bản ghi | **Từ chối** vì caller thiếu quyền tài nguyên. |
| Giảng viên hợp lệ yêu cầu xem điểm lớp mình | Có `grade:read` với lớp L | API có DB read role phù hợp | **Cho phép** nếu trạng thái và điều kiện còn đúng. |
| Admin yêu cầu service đọc một DB mà service không có quyền | Admin có thẩm quyền nghiệp vụ cho thao tác | Callee thiếu quyền DB | **Không tự nâng quyền callee**; cần workflow/service được cấp quyền riêng nếu chức năng thực sự cần. |
| Preview Worker yêu cầu Certificate Signer ký tùy ý | Không có quyền phát hành chứng chỉ | Signer có quyền KMS Sign | **Từ chối** dù Signer có thể ký bằng khóa. |
| Scheduler tạo job bảo trì đã được duyệt | Có quyền chạy job trong scope cụ thể | Migration Runner có quyền schema giới hạn | **Chỉ thực thi job hợp lệ**, trong cửa sổ và phạm vi được cấp. |
| Service A dùng client token cho service B | A được phép gọi một vài operation | B có dữ liệu nhạy cảm | **Không tự coi token là ủy quyền cho B**; phải kiểm issuer, audience, scope/delegation và resource. |

Đặc quyền cao **không tự truyền xuống hoặc đi ngược chuỗi lời gọi**. Một admin của ứng dụng chưa chắc có quyền KMS `DeleteKey`; một database owner chưa chắc có quyền thay IAM cloud. Hai chiều quyền có thể **khác loại**, nên thứ bậc tin cậy phải được mô tả theo **khả năng thực tế**, không chỉ theo nhãn `admin > user`.

### 3.2. Quyền kỹ thuật và quyền nghiệp vụ không luôn trùng khít

Một service cần DB role đủ đọc bảng cho nhiều tenant để trả các request hợp lệ. **Quyền kỹ thuật rộng hơn quyền từng request** không nhất thiết là lỗi triển khai, nhưng là rủi ro cần kiểm soát. Service phải áp **authorization theo request** và nếu có thể giới hạn thêm quyền ở DB (scoped roles, RLS, views, tenant-specific credentials) để giảm hậu quả khi logic API có sai sót.

Ngược lại, không nên giải quyết thiếu quyền của service bằng việc cấp `db_admin` chỉ để “cho luồng chạy được”. Đặc quyền callee có thể cần **phân tách theo loại operation** hoặc qua một executor chuyên dụng có kiểm soát.

## 4. Hierarchical trust không đồng nghĩa tin theo thứ bậc mù quáng

**Hierarchical trust** mô tả việc các thành phần ở mức thẩm quyền khác nhau phụ thuộc và ủy thác cho nhau. Một service quản lý policy, một API nghiệp vụ và một worker có thể nằm ở các tầng mà **khả năng gây tác động khác nhau**. Nhưng “tầng trên” và “tầng dưới” chỉ có ý nghĩa khi ta định nghĩa rõ:

- Ai cấp quyền cho ai?
- Quyền có thể truyền xuống nguyên vẹn, chỉ một phần hay không truyền?
- Tầng nào được phép sửa chính sách hoặc danh tính của tầng khác?
- Khi một tầng bị chiếm quyền, thẩm quyền có thể lan tới những tầng nào?
- Có đường nào sử dụng một `superuser` hoặc service account chung phá bỏ phân tầng không?

### 4.1. Ví dụ chuỗi ba tầng

```mermaid
flowchart LR
    USER["Giảng viên U: quyền theo lớp"]
    API["Grade API: quyền đọc/ghi dữ liệu"]
    JOB[("Approved Export Job")]
    WORK["Export Worker: DB read-only"]
    DB[("Grade DB")]
    FILE[("Private Export")]
    AUTH["Authorization Policy"]

    USER -->|"Yêu cầu export"| API
    API -->|"Kiểm tra U + lớp/tenant"| AUTH
    API -->|"Chỉ tạo job có scope"| JOB
    JOB --> WORK
    WORK -->|"Đọc job và xác minh quyền"| AUTH
    WORK -->|"DB role có scope"| DB
    WORK --> FILE
```

**Quyền của U** không tự trở thành quyền toàn năng của API; **quyền của API** không tự chuyển thành quyền admin cho worker; **quyền của worker** trên DB không làm mọi message trong queue hợp lệ. Ranh giới ở từng mũi tên cần có điều kiện cưỡng chế.

### 4.2. Kẻ tấn công không cần “đứng ở tầng cao nhất”

Nếu một service ít quyền có thể yêu cầu service nhiều quyền thực hiện lệnh nhạy cảm chỉ bằng `/internal/do-anything`, tầng thấp có thể gián tiếp sử dụng đặc quyền tầng cao. Đây là đường **privilege escalation thông qua callee**, dù bản thân service ít quyền không giữ key/credential nhạy cảm.

Vì thế review hierarchical trust phải phân tích **call graph và quyền gây tác động**, không chỉ danh sách IAM roles đứng riêng lẻ.

## 5. Confused deputy: lỗi kinh điển khi callee có quyền hơn caller

**Confused deputy** xảy ra khi callee sử dụng quyền mà nó nắm giữ cho một yêu cầu **không được ủy quyền đầy đủ**, thường vì nhầm lẫn danh tính, mục đích hoặc phạm vi của caller.

### 5.1. Ví dụ một endpoint xuất điểm

```python
# Pseudocode CÓ LỖ HỔNG: không dùng cho ứng dụng thật.
def internal_export(request):
    # Chỉ biết request đến được mạng nội bộ.
    target_tenant = request.body["tenant_id"]
    return db_admin.read_all_grades(tenant_id=target_tenant)
```

API có DB role quyền cao, nhưng **không kiểm tra ai là caller, caller được xuất tenant nào, yêu cầu có được phê duyệt không**. Một workload khác có đường mạng tới API có thể lợi dụng quyền DB của callee.

### 5.2. Hướng thiết kế có kiểm tra thẩm quyền

```python
# Pseudocode minh họa bảo vệ caller và phạm vi operation.
def export_grades(request):
    actor = identity.verify_user_or_workload(request)
    if actor is None:
        raise Unauthorized()

    export_scope = resolve_scope_from_authoritative_records(request)
    decision = policy.evaluate(
        subject=actor,
        action="grade:export",
        resource=export_scope,
        context=current_workflow_context(export_scope),
    )
    if decision != "ALLOW":
        raise Forbidden()

    job = jobs.create_authorized(
        initiating_actor=actor.id,
        action="grade:export",
        scope=export_scope,
        revision=export_scope.revision,
        expires_at=bounded_expiry(),
    )
    return {"job_id": job.id}
```

Tại nơi thực thi, worker phải đọc lại job đáng tin, xác minh workload identity, trạng thái, hạn, phiên bản và phạm vi; sử dụng **DB role giới hạn** thay vì `db_admin`. Một quyết định `ALLOW` khi tạo job **không đồng nghĩa vô thời hạn** nếu quyền hoặc tài nguyên có thể bị thu hồi, trừ khi có quy tắc snapshot/approval được thiết kế rõ ràng.

### 5.3. Ba dấu hiệu nhận diện confused deputy

1. **Callee có credential mạnh:** DB admin, key ký, token gọi đối tác, quyền xóa backup hay khả năng đổi IAM.
2. **Caller điều khiển mục tiêu:** resource ID, tenant, URL đích, người nhận, action hoặc nội dung payload.
3. **Callee không ràng buộc mục tiêu với quyền caller:** kiểm tra header/mạng một cách hình thức, tin `approved=true` tự khai hoặc bỏ kiểm tra vì đây là endpoint “internal”.

Một request trông hợp lệ theo schema chưa chứng minh thẩm quyền. Ngược lại, “không thấy lỗ hổng trong parser” cũng không chứng minh không có confused deputy, vì lỗi chủ yếu thuộc **hợp đồng ủy quyền và scope**.

## 6. Caller trực tiếp, initiating actor và chuỗi ủy quyền

Một hệ thống hiện đại có thể có luồng:

```text
Học viên U → Course API A → Completion Service B
           → Job Queue → Certificate Issuer C → KMS Sign

Principal trực tiếp ở mỗi hop thay đổi:
  U gọi A
  A gọi B
  Worker gọi C
  C gọi KMS

Nhưng yêu cầu nghiệp vụ vẫn phải có bằng chứng:
  học viên/khóa học/điều kiện hoàn thành/chứng chỉ được phép cấp.
```

Khi B nhận request từ A, câu hỏi “A có phải service tin cậy?” **không đủ**. B còn cần biết A **được phép yêu cầu operation nào**, và nếu operation phụ thuộc quyền người dùng thì **thẩm quyền đại diện cho U đến từ đâu**.

### 6.1. Ba mô hình hay gặp

| Mô hình | Ai là chủ thể được ủy quyền? | Bằng chứng cần |
| --- | --- | --- |
| **User request trực tiếp** | Người dùng đã xác thực | Token/phiên và quyền theo resource/action, không chỉ login. |
| **On behalf of (OBO)** | Service gọi thay mặt người dùng cụ thể | Danh tính service + bằng chứng delegation hợp lệ cho user, audience, scope, expiry và resource. |
| **Service/scheduler initiated** | Workload được phép tự khởi tạo theo policy | Workload identity, job/policy/approval, giới hạn action và resource; không cần bịa một user giả. |

**Không nên biến mọi job thành “chạy dưới quyền admin”** chỉ vì thiếu phiên người dùng. Một tác vụ định kỳ có thể có một *service principal* riêng với các quyền và ràng buộc được phê duyệt từ trước.

### 6.2. Chuyển tiếp token không phải lúc nào cũng đúng

Một service nhận access token có audience dành cho A **không nên tự động chuyển token đó cho B** rồi kỳ vọng B xem nó là chứng cứ quyền hợp lệ. Trong mô hình token phù hợp, B phải xác minh issuer, signature, audience, lifetime, scope và ngữ cảnh. Nếu cần delegation, sử dụng cơ chế **token exchange/on-behalf-of** được nền tảng hỗ trợ, với token dành đúng callee và phạm vi tối thiểu.

Dùng một token có audience quá rộng cho mọi service làm tăng nguy cơ **token replay hoặc scope expansion** khi một service bị chiếm quyền. Việc cấp quyền phải dựa vào yêu cầu nghiệp vụ, không phải “token này từng hợp lệ ở Gateway”.

### 6.3. Header danh tính và mạng nội bộ

Các header như `X-User-Id`, `X-Role`, `X-Caller-Service` có thể hữu ích để truyền context **chỉ khi nguồn tạo và đường truyền được bảo vệ có thể chứng minh**. Nếu client có thể tự gửi header và backend không phân biệt nguồn, caller có thể giả danh actor khác.

Tương tự, private IP, VPC, Kubernetes namespace, service DNS hoặc mTLS peer identity chỉ giải quyết **một phần** của bài toán: mTLS xác thực peer, không tự chứng minh quyền của một user trên tài nguyên.

## 7. Authorization theo request: quyền không tự “chảy” qua nhiều tầng

Quyền có thể bị **thu hẹp, chuyển thành capability có scope hoặc được kiểm tra lại** khi đi từ caller sang callee. Điều không an toàn là tự động **mở rộng** quyền theo vị trí trong call chain.

### 7.1. Principle of attenuation

Khi delegation là cần thiết, quyền được cấp cho thành phần thay mặt nên **không vượt quá mục đích của yêu cầu đã được ủy quyền**, ví dụ:

- Action `certificate:issue`, không phải `kms:admin`.
- Tài nguyên `course_id=C` và `student_id=U`, không phải mọi học viên.
- Phạm vi `tenant_id=A`, không phải tất cả tenant.
- Một job/revision nhất định, không phải bất kỳ payload về sau.
- Thời hạn phù hợp, không phải credential tồn tại mãi.
- Audience là đúng callee/worker, không dùng mọi service.
- Giới hạn lần sử dụng hoặc replay protection nếu nghiệp vụ cần.

**Privilege attenuation** không phải chỉ lấy giao của hai danh sách role. Quyền cấp cho worker có thể là một hành động **khác** quyền của user (user được yêu cầu xuất điểm, worker được đọc dữ liệu và tạo file). Hệ thống phải chứng minh **quan hệ được ủy quyền giữa request và những thao tác kỹ thuật**.

### 7.2. Capability theo job

```text
Authorized job:
  id: job-742
  initiating_actor: teacher-17
  tenant: school-A
  action: grade:export
  resource: class-L
  content_revision: 12
  state: APPROVED
  expires_at: bounded expiry

Worker execution:
  verify workload identity
  resolve job by id from trusted store
  check job state / expiry / revision / revocation policy
  check workload is allowed to execute grade:export
  restrict DB read and output to authorized scope
  record final outcome and audit
```

Một message queue có thể chỉ cần `job_id`; quyền không nên được tạo bằng việc caller tự thêm `approved=true` vào payload. Nếu dùng signed capability thay vì tra cứu record, cần xác định **issuer, audience, scope, thời hạn, chống replay và khả năng thu hồi** của capability. Không giả định chữ ký hợp lệ đồng nghĩa quyền còn hiện hành vô thời hạn.

### 7.3. Các điều kiện phải gắn với tài nguyên thực

Một actor thuộc tenant A vẫn có thể không được xem mọi dữ liệu tenant A. Quyền thường dựa trên **quan hệ sở hữu, phân công lớp, trạng thái workflow, field-level permissions, hạn dùng, mục đích và ngữ cảnh**. Callee nhận `tenant_id=A` từ caller chưa đủ; nên đối chiếu tài nguyên tại nguồn đáng tin và áp policy có hiệu lực.

## 8. Thứ bậc đặc quyền ở database và hệ điều hành

Chủ đề caller/callee privilege không chỉ xuất hiện giữa HTTP services. Nó tồn tại ngay trong **database function, stored procedure, tiến trình hệ điều hành và công cụ quản trị**.

### 8.1. Invoker rights và definer rights

Trong database, một hàm/procedure có thể chạy theo quyền của caller (invoker) hoặc theo quyền của người định nghĩa (definer), tùy engine và cấu hình. Đây là một ranh giới điển hình:

- **Invoker rights:** thao tác chủ yếu chịu quyền DB của người gọi, giúp hạn chế khả năng tự vượt grants.
- **Definer rights:** callee có thể thực thi với quyền của principal sở hữu hàm, cao hơn quyền caller; hữu ích để cung cấp một operation được kiểm soát nhưng cũng có thể tạo đường leo thang.

Ví dụ một procedure có quyền `UPDATE` bảng điểm mà user DB role thường không có. Nếu procedure nhận `grade_id` và `new_score` rồi cập nhật tùy ý, caller ít quyền có thể lạm dụng **quyền definer**.

### 8.2. Pseudocode minh họa lỗi

```sql
-- Mô hình ý niệm, KHÔNG phải ví dụ DDL an toàn đầy đủ.
-- Một function chạy với quyền owner nhưng thiếu guard nghiệp vụ.
CREATE FUNCTION publish_any_grade(input_grade_id bigint)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    UPDATE grades
    SET status = 'PUBLISHED'
    WHERE id = input_grade_id;
END;
$$;
```

Nếu quyền `EXECUTE` được cấp rộng và không có bước xác minh tenant/approval/state, caller dùng quyền của function owner để công bố điểm trái quyền.

### 8.3. Những kiểm soát đối với definer rights

- Giới hạn `EXECUTE` cho đúng DB roles/callers.
- Phạm vi tác động của function nhỏ, không cung cấp một “update_anything” tổng quát.
- Kiểm tra chính sách và điều kiện dữ liệu phù hợp; không tin tham số caller tự khai.
- Tránh dynamic SQL từ input không được kiểm soát; dùng parameterization và allowlist khi cần.
- Với PostgreSQL, chú ý `search_path` của `SECURITY DEFINER` và resolution của object/function; bảo vệ khỏi object shadowing.
- Dùng owner có grants tối thiểu đủ cho function; không chọn superuser theo thói quen.
- Audit các thao tác nhạy cảm, kiểm tra transaction/row version và quyền tạo/thay function.
- Rà soát tương tác với RLS, quyền owner và `BYPASSRLS`; không coi RLS là bất khả vượt trong mọi cấu hình.

**Giới hạn:** database không tự biết đầy đủ danh tính người dùng web khi mọi request dùng chung một DB role. Nếu service truyền user context vào DB, nguồn và khả năng giả mạo của context phải được xem xét.

### 8.4. Tiến trình đặc quyền ở hệ điều hành

Các cơ chế như `setuid`, chạy chương trình với quyền quản trị hoặc daemon phục vụ người dùng thường cũng tạo mô hình **caller ít quyền → callee có quyền cao**. Callee phải hạn chế API và dữ liệu đầu vào, không thực thi lệnh tùy ý thay caller. Dùng quyền cao chỉ cho thao tác cần thiết và thu hẹp giao diện được gọi.

Một tiến trình chạy root không nên biến input tùy ý thành khả năng đọc/xóa mọi file chỉ vì request đến qua Unix socket nội bộ. **Local connection không tự chứng minh caller có quyền nghiệp vụ**; quyền socket và peer identity chỉ là các yếu tố của việc kiểm soát.

## 9. Caller nhiều quyền hơn callee: đừng tự leo thang để “giúp” caller

Một sai lầm ngược chiều cũng phổ biến: user/admin có quyền trong hệ thống nghiệp vụ yêu cầu callee làm điều callee **không có quyền thực thi**, nên nhóm phát triển cấp thêm quyền toàn hệ thống cho callee.

Ví dụ chủ nhiệm đào tạo có quyền phê duyệt cấp chứng chỉ, nhưng `Notification Worker` chỉ có quyền gửi email. Khi thêm chức năng “phê duyệt và ký”, không nên cấp signing key cho Notification Worker. Hãy tạo hoặc sử dụng **Certificate Issuer** có quyền ký được kiểm soát và buộc luồng phê duyệt đi qua policy.

### 9.1. Một mô hình tách chức năng

| Vai trò | Có thể | Không nên có |
| --- | --- | --- |
| **Training Administrator** | Phê duyệt yêu cầu cấp chứng chỉ đúng phạm vi | Trực tiếp gọi `kms:Sign` bằng credential cá nhân ngoài quy trình. |
| **Completion Service** | Xác minh điều kiện hoàn thành học phần | Ký chứng chỉ hoặc cấp role IAM. |
| **Certificate Issuer** | Ký payload chứng chỉ đã xác minh và được duyệt | Thay policy IAM, tự sửa kết quả học tập. |
| **Delivery Worker** | Gửi file/đường tải đúng người nhận | Sử dụng key ký hoặc đọc hồ sơ ngoài scope. |
| **KMS** | Thực hiện operation được cấp quyền theo key/principal | Quyết định người học đã hoàn thành khóa từ logic nghiệp vụ. |

**Quyền của initiating actor không tự làm callee được phép gọi operation cấp dưới.** Nếu callee thiếu quyền cần thiết, giải pháp là **thay đổi thiết kế delegation/role theo quy trình đánh giá**, không phải làm rộng service account cũ.

### 9.2. Sự khác nhau giữa “cho phép thực hiện” và “có khả năng thực hiện”

- Policy có thể trả `ALLOW` cho yêu cầu cấp chứng chỉ của một admin.
- KMS có thể từ chối `Sign` cho Notification Worker.
- Đây là hành vi đúng nếu Notification Worker **không được thiết kế để ký**.
- Phần mềm không nên coi lỗi KMS là lý do dùng một private key hardcode dự phòng hoặc chuyển sang một service tài khoản toàn quyền.

Một hệ thống fail securely có thể báo chức năng tạm không khả dụng nếu thiếu executor phù hợp, thay vì **cố vượt ranh giới thực thi**.

## 10. Case study chính: Certificate Signer là một privileged callee

Nền tảng học tập có các thành phần `Student Portal`, `Completion Service`, `Issuance API`, `Certificate Issuer`, `KMS` và `Delivery Worker`. KMS cho phép Certificate Issuer ký chứng chỉ của tổ chức.

### 10.1. Threat model

Kẻ tấn công có thể:

- Gửi yêu cầu `issue` cho học viên chưa hoàn thành.
- Tự đổi `student_id` hoặc `course_id` sang dữ liệu khác.
- Chiếm một worker chỉ có quyền xử lý preview/PDF và gọi internal issuance endpoint.
- Đưa message giả với `completed=true` vào queue hoặc replay job cũ.
- Thay payload sau khi reviewer đã duyệt.
- Dùng identity context tự khai như `X-Caller-Role: admin`.
- Khai thác một lỗi trong Issuance API để chọn key ký khác.
- Lợi dụng outage của Completion Service để yêu cầu fallback `ALLOW`.

**Mục tiêu:** người có thể gọi service hoặc gửi message **không tự nhiên có quyền yêu cầu ký bất kỳ nội dung nào** chỉ vì Certificate Issuer nắm quyền KMS Sign.

### 10.2. Kiến trúc có phân biệt quyền

```mermaid
flowchart TD
    U["Học viên / Quản trị viên"]
    API["Issuance API: caller AuthN/AuthZ"]
    COMP["Completion Service: nguồn điều kiện"]
    JOB[("Authorized issuance job / revision")]
    Q[("Queue: producer ACL")]
    ISS["Certificate Issuer: privileged callee"]
    KMS["KMS: key-level Sign permission"]
    OBJ[("Certificate Storage")]
    DEL["Delivery Worker: không có quyền ký"]
    AUD[("Audit")]

    U --> API
    API --> COMP
    API -->|"Chỉ khi đủ điều kiện"| JOB
    JOB --> Q --> ISS
    ISS -->|"Kiểm tra job + workload identity"| JOB
    ISS -->|"Ký payload đã được duyệt"| KMS
    ISS --> OBJ
    OBJ --> DEL
    ISS -.-> AUD
    API -.-> AUD
```

Các bảo đảm cần có:

1. **Caller policy:** một học viên hoặc admin chỉ có thể khởi tạo loại yêu cầu đúng quyền.
2. **Business state:** điều kiện hoàn thành được lấy từ nguồn backend, không từ `completed=true` trong request.
3. **Job authority:** nội dung chứng chỉ, người nhận, tenant, course và revision gắn với bằng chứng phê duyệt.
4. **Workload policy:** chỉ Issuer có quyền xử lý issuance job và gọi key ký.
5. **KMS grants:** chỉ đúng key/operation cần; Issuer không có quyền xóa key hoặc sửa IAM.
6. **No replay:** claim job/transaction và idempotency; tránh ký thêm khi message lặp.
7. **No privilege leak:** Delivery Worker không có signing key; output/private data có quyền tải phù hợp.
8. **Fail securely:** nếu không kiểm chứng được completion/job/policy, không ký.

### 10.3. Anti-pattern: signer dùng quyền của mình cho mọi caller

```python
# Pseudocode CÓ LỖ HỔNG, không dùng trong production.
def internal_sign_certificate(request):
    payload = request.json()["certificate_payload"]
    # request đến được internal endpoint nên bị coi là đủ quyền
    signature = kms.sign(KEY_ID, encode(payload))
    return {"signature": signature}
```

**Lỗi trọng yếu:** Callee có quyền `kms:Sign`, nhưng không chứng minh caller được phép cấp chứng chỉ, payload có nguồn đáng tin, key/purpose đúng hoặc đã có approval. Một lỗ hổng mạng hoặc worker bị chiếm có thể biến endpoint thành **signing oracle** theo phạm vi capability của key.

### 10.4. Hướng thực thi có ràng buộc quyền

```python
# Pseudocode ý định, cần triển khai transaction/identity thực tế.
def execute_certificate_issue(request):
    callee = workload_identity.verify(request)
    if callee is None:
        raise Unauthorized()

    input_data = schema.validate(request.json())
    job = authorized_job_store.get(input_data["job_id"])
    if job is None:
        raise NotFound()

    if not service_policy.allows(
        subject=callee,
        action="certificate:execute-issuance",
        resource=job,
    ):
        raise Forbidden()

    if job.state != "APPROVED" or job.is_expired():
        raise Conflict("job not executable")
    if not business_policy.valid_approval(job):
        raise Forbidden()

    # Claim phải ràng buộc job/revision một cách nguyên tử.
    snapshot = authorized_job_store.claim_once(
        job_id=job.id,
        expected_revision=job.revision,
        worker_identity=callee.id,
    )
    if snapshot is None:
        raise Conflict("stale or duplicate issuance job")

    payload = build_certificate_from_authoritative_snapshot(snapshot)
    signature = kms.sign(
        key_id=key_for_issuer_and_tenant(snapshot),
        message=canonical_bytes(payload),
    )
    result = certificates.store_once(snapshot.id, payload, signature)
    audit.record_issuance(snapshot.id, callee.id, result.status)
    return result
```

Đoạn minh họa **không tự giải quyết hoàn toàn việc ký lại sau crash**: `kms.sign` và lưu object có thể nằm ngoài cùng transaction. Hệ thống thật cần idempotency, state machine, outbox/đối soát và thiết kế retry để không cấp trùng chứng chỉ ngoài yêu cầu.

Ngoài ra, quyền ký KMS thường chỉ kiểm soát principal/key/operation, **không tự hiểu course completion**. Issuer có trách nhiệm kiểm tra job/payload; khóa được bảo vệ theo IAM/KMS grants để hạn chế quyền của service khác.

## 11. Chỉ cấp quyền cần thiết ở mỗi hop

Một call chain có thể được thiết kế với các **hợp đồng permission khác nhau nhưng có liên hệ rõ**.

| Hop | Caller trực tiếp | Callee | Quyền cần tại hop | Quyền không được tự phát sinh |
| --- | --- | --- | --- | --- |
| Portal → Issuance API | User U | API | `certificate:request` trên course/student tương ứng | `certificate:sign-any`. |
| API → Completion Service | API workload | Completion Service | `completion:verify` đúng course/student | Sửa kết quả hoàn thành. |
| API → Job Store | Issuance API | Job Store | `issue-job:create` sau authorization | Tạo job approved tùy ý từ input client. |
| Queue → Issuer | Issuer consumer | Job/Policy | `issue-job:execute` đúng job, revision, trạng thái | Chạy mọi message chỉ vì ở queue. |
| Issuer → KMS | Issuer workload | KMS | `Sign` với key đúng mục đích | `DeleteKey`, `PutKeyPolicy` hoặc quyền key khác. |
| Issuer → Storage | Issuer workload | Object Storage | Ghi chứng chỉ theo job/tenant | Đọc/xóa toàn bộ backup. |
| Storage → Delivery | Delivery Worker | Storage | Đọc output cần gửi trong scope được phép | Dùng khóa ký hoặc export dữ liệu không liên quan. |

Nguyên tắc quan trọng là **service account tách theo chức năng**. Nếu Certificate Issuer và Preview Worker cùng dùng identity `platform-worker` có quyền KMS Sign, mọi lỗi ở Preview Worker mở đường ký chứng chỉ.

### 11.1. Shared credential tạo ra quyền callee trên nhiều dịch vụ

Nếu nhiều process cùng dùng một token hoặc role quyền cao, sự khác biệt giữa các callee trên sơ đồ có thể bị xóa bỏ. Hãy kiểm kê credential và đánh giá **những gì một thành phần bị chiếm có thể thực thi nhờ credential đó**, không chỉ những API mà nó dự kiến gọi.

### 11.2. Độ tin cậy của gateway, proxy và mTLS

Một gateway có thể xác thực user; một service mesh có thể xác thực workload. Đây là hai **bằng chứng khác nhau**. Service sở hữu side effect phải biết mình có đủ bằng chứng cho **caller/action/resource** hay không. Không nên đặt việc quyết định quyền của giảng viên với một điểm số vào riêng layer proxy nếu proxy không thể đọc quan hệ lớp hiện hành.

## 12. Lỗi truyền danh tính: header, JWT và token exchange

### 12.1. Phải biết ai phát claim và ai có quyền sử dụng

Một claim `role=admin` trong JWT chỉ có nghĩa khi token được xác minh đúng issuer, signature/algorithm, audience, lifetime và policy của hệ thống nhận. Nó cũng có thể **không còn phản ánh quyền mới** nếu role đã bị thu hồi hoặc tài nguyên đổi trạng thái.

Không được:

- Tin `X-User-Id` hoặc `X-Service-Role` khi client có thể tự gắn.
- Chuyển tiếp user access token tới service có audience khác mà không có ủy quyền phù hợp.
- Dùng một service token với scope toàn hệ thống cho mọi RPC.
- Coi `exp` chưa hết là bằng chứng role/permission chưa bị thu hồi khi sản phẩm yêu cầu thu hồi sớm hơn.
- Suy ra tenant từ string client tự gửi khi chưa đối chiếu với identity và resource.

### 12.2. Delegation cần một chuỗi bằng chứng

Một hợp đồng delegation có thể nêu:

```text
issuer: trusted authority
subject: initiating actor (or service principal)
delegated_to: service B
audience: service B only
action: grade:export
tenant: school-A
resource: class-L
approved_revision: 12
issued_at / expires_at: bounded
authorization_version: optional, if policy requires
nonce / idempotency reference: when relevant
```

**Không nhất thiết phải mã hóa hợp đồng này thành JWT**. Có thể dùng opaque capability hoặc tham chiếu job lưu phía server. Điều cốt yếu là callee **xác minh nguồn phát, nội dung, hạn và phạm vi**, không để caller tùy ý tự tạo bằng chứng.

### 12.3. Tối thiểu hóa khả năng truyền quyền (*attenuation*)

Một service trung gian được phép **giảm** scope khi chuyển yêu cầu, ví dụ từ `document:read` trên folder thành `document:read` trên đúng file. Nó không được tự nâng thành `document:delete`, `user:grant-admin` hay quyền trên tenant khác. Nếu có nghiệp vụ cần quyền mới, phải có **quyết định ủy quyền mới** từ nguồn có thẩm quyền.

## 13. Hàng đợi và long-running jobs: quyền của caller có thể hết hiệu lực

Lúc 09:00, giảng viên U được quyền tạo job export lớp L. Lúc 10:00, quyền U bị thu hồi; 10:15 worker mới nhận message. **Callee ở thời điểm 10:15** không thể tự suy luận “job nằm trong queue từ trước nên vẫn được phép mãi mãi”.

### 13.1. Xác định semantics ủy quyền theo vòng đời

Có một số mô hình có thể chấp nhận tùy rủi ro:

- **Reauthorize on execution:** quyền initiating actor/job được kiểm lại khi worker thực thi.
- **Bounded approved snapshot:** một approval hợp lệ gắn với payload/revision cụ thể có thể cho phép job hoàn tất trong một thời hạn dù role khởi tạo sau đó đổi, nếu chính sách đã quy định rõ.
- **Checkpoint revalidation:** với job lâu, kiểm tra lại ở mỗi giai đoạn hoặc chunk khi quyền/đối tượng có thể thay đổi.
- **Cancel/revoke:** khi có tín hiệu thu hồi/hủy, worker không bắt đầu side effect mới ngoài giới hạn đã định.

Không có một quy tắc “mọi job luôn phải hủy ngay” hợp tất cả giao dịch; nhưng mọi hệ thống phải ghi rõ **tính hiệu lực và giới hạn của authority**. Không nên để quyền tồn tại mãi chỉ vì đã nằm trong một queue.

### 13.2. Cách worker nhận diện caller và callee

- **Caller của worker** có thể là queue delivery hoặc một scheduler; xác thực nguồn event/ACL phù hợp.
- **Initiating actor** là user hoặc service có thẩm quyền được ghi trong job record.
- **Effective principal tại DB** là workload DB role của worker, không nhất thiết là role user.
- **Callee side effect** là database, object storage, KMS hoặc dịch vụ đối tác.

Audit nên ghi đủ các danh tính này ở phạm vi hợp lý. Một log chỉ ghi `worker-3 executed` không đủ để biết **ai yêu cầu** và **quyền nào cho phép**.

### 13.3. Race condition giữa check và use

Nếu approval bị thu hồi ngay sau lúc worker đọc `state=APPROVED`, một transaction/conditional claim hoặc fencing/versioning có thể cần để bảo đảm việc **đổi trạng thái tại nơi cam kết** không vượt quy tắc. Khi side effect nằm ở KMS hoặc hệ thống ngoài transaction, cần xác định điểm cam kết và cơ chế idempotency/đối soát, không hứa “DB transaction sẽ rollback chữ ký đã tạo” nếu điều đó không đúng.

## 14. Cross-tenant và quyền theo đối tượng: caller cùng tenant chưa đủ

Trong nền tảng nhiều tenant, một `Grade API` thường có DB role đủ truy vấn dữ liệu của nhiều trường, nhưng mỗi user chỉ có quyền hẹp. Câu hỏi “cả user và service có role hợp lệ không?” vẫn chưa đủ nếu thiếu **resource authorization**.

### 14.1. BOLA/IDOR qua callee có quyền rộng

```python
# Pseudocode CÓ LỖ HỔNG.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    if actor is None:
        raise Unauthorized()

    # Database role của API có thể đọc nhiều tenant.
    return grade_repository.find_by_id(grade_id)
```

User đăng nhập là caller hợp lệ, nhưng không được tự cấp quyền xem mọi `grade_id`. DB role rộng không nên được dùng như giấy phép thay cho user.

### 14.2. Gắn quyết định với tài nguyên có thẩm quyền

```python
# Pseudocode minh họa trách nhiệm ở API/domain.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    if actor is None:
        raise Unauthorized()

    active_tenant = membership.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, active_tenant.id)
    if grade is None:
        raise NotFound()

    if policy.evaluate(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant": active_tenant.id},
    ) != "ALLOW":
        raise Forbidden()

    return serialize_only_authorized_fields(actor, grade)
```

Vẫn cần xét kiểm soát tại DB: scoped query, DB role phù hợp, RLS nếu phù hợp và kiểm tra bản sao trong cache/export/analytics. **Tenant membership** chưa chắc cho phép đọc mọi bản ghi trong tenant; quyền có thể phụ thuộc lớp, người học, trạng thái và trường dữ liệu.

### 14.3. RLS và quyền callee có giới hạn

RLS ở database có thể hỗ trợ thu hẹp các hàng theo tenant. Nhưng nếu app tự đặt `tenant_id` vào session và cùng một DB role có quyền tự thay session context, RLS có thể giúp chống **lỗi query bỏ filter** khi app hoạt động đúng, nhưng không luôn chống được một service đã bị chiếm hoàn toàn.

Cần đánh giá DB role ownership/`BYPASSRLS`, connection pool reset, quyền của stored procedures, tenant context được xác minh và các đường truy cập trực tiếp. Không tuyên bố “RLS giải quyết mọi tình huống confused deputy” khi nguồn principal/ngữ cảnh vẫn có thể bị giả.

## 15. Kiểm soát privilege escalation qua admin và control plane

Một lớp đặc quyền cao thường nằm ngoài data path: IAM, KMS administration, deployment, schema migration, backup restore và policy management. Một caller ít quyền có thể gián tiếp leo thang nếu được gọi các endpoint **“hỗ trợ nội bộ”** có thể sửa những kiểm soát này.

### 15.1. Các trường hợp cần review

| Caller | Callee có quyền cao | Rủi ro nếu thiếu guard | Kiểm soát cần |
| --- | --- | --- | --- |
| Developer CI job | Deployment Runner có quyền sửa IAM production | Tự cấp admin hoặc gắn role rộng | Identity theo pipeline, approval, scope môi trường và audit. |
| Support operator | User-management service có quyền khóa/cấp role | Đổi role ngoài tenant hoặc tự nâng quyền | Permission theo action/tenant, SoD/JIT, workflow. |
| Report Worker | Backup service có quyền xóa snapshot | Xóa backup dù job chỉ cần report | Không cấp đường/quyền, API hạt mịn và role tách biệt. |
| Preview Worker | Secret Manager/KMS có nhiều key | Đọc secret hoặc ký chứng chỉ | Key grants theo workload, egress và service AuthZ. |
| Migration helper | DB procedure `SECURITY DEFINER` | Sửa/xóa dữ liệu ngoài scope | EXECUTE grants, fixed scope, version/approval. |
| User web | Generic admin automation endpoint | Tạo command tùy ý dưới admin role | Không chấp nhận lệnh tùy ý; workflow có policy và output kiểm soát. |

**Mỗi đường “elevated execution” cần một security objective riêng.** Không đủ viết “chỉ admin mới được gọi”, vì admin có thể có nhiều loại và scope theo tenant/chức năng. Truy cập khẩn cấp (*break-glass*) phải có điều kiện, thời hạn, lý do, audit và hậu kiểm; không tạo cờ `skip_auth` hoạt động thường trực.

### 15.2. Không tin vị trí nội bộ

`/internal/*`, private IP, localhost, mTLS hoặc một namespace Kubernetes không tự cấp quyền. Callee cần xác minh caller bằng cơ chế đáng tin và áp phép kiểm tra nghiệp vụ/authorization thích hợp. **Chỉ cho phép kết nối** khác với **cho phép gọi một privileged action**.

## 16. Quyết định quyền khi lỗi: fail securely ở cả caller và callee

Khi thiếu bằng chứng quyền, **không được lấy quyền kỹ thuật của callee làm lý do “tiếp tục cho xong việc”**.

| Trường hợp lỗi | Quyết định bảo vệ | Anti-pattern |
| --- | --- | --- |
| Không xác thực được user hoặc workload | Từ chối thao tác cần xác thực | Cho phép vì request đến từ subnet nội bộ. |
| Policy service timeout | Không thực hiện action nhạy cảm khi thiếu `ALLOW` còn hiệu lực | `allow_on_error=true` hoặc dùng cache `ALLOW` vô hạn. |
| Không đọc được tenant/owner của resource | Không đoán từ ID/body của client | Tin `tenant_id` tự khai. |
| KMS từ chối Sign | Không ký bằng service/key dự phòng không được ủy quyền | Dùng private key hardcode hoặc mở grants. |
| Job record bị xóa/đổi revision | Không dùng message cũ làm quyền | Tin `approved=true` hoặc job state stale. |
| Token hết hạn/thu hồi | Áp cơ chế revocation theo thiết kế | Coi signature hợp lệ là quyền vĩnh viễn. |
| DB function không có quyền | Từ chối hoặc yêu cầu luồng chuyên dụng được cấp quyền | Đổi function sang superuser để “khỏi lỗi”. |
| Audit/queue gặp sự cố | Áp chính sách ghi nhận/đảm bảo side effect đã thiết kế | Báo thành công khi ghi audit/outbox chưa bền vững hoặc đã mất dấu. |

### 16.1. Sử dụng cache quyết định có hiệu lực, không phải cache vô tận

Một quyết định `ALLOW` cũ có thể chỉ hợp lệ cho **subject, action, resource, context, policy version và khoảng thời gian cụ thể**. Khi quyền đổi, resource chuyển tenant, session bị khóa hoặc policy mới có hiệu lực, phải có TTL/version/invalidation hoặc revalidation thích hợp với mức bảo đảm thu hồi.

Một lỗi đặc biệt: gia hạn TTL mỗi lần cache được đọc, khiến quyền cũ tồn tại mãi nếu caller liên tục gọi. Với quyết định quyền, hạn tối đa nên gắn với **lần đánh giá có thẩm quyền**, không tự gia hạn chỉ vì cache hit.

### 16.2. Lỗi của callee không nên làm caller được nâng quyền

Nếu một DB role không có `UPDATE`, kết quả phù hợp là từ chối update. Nếu một worker không có quyền KMS Sign, không nên dùng identity toàn hệ thống để retry. **Quyền hạ tầng bị từ chối** có thể là dấu hiệu kiểm soát đang hoạt động đúng; cần đánh giá chức năng và cấp quyền thông qua review, không “sửa nhanh” bằng wildcard grants.

## 17. Thiết kế audit cho caller, callee và initiating actor

Một sự kiện như “certificate issued” cần đủ thông tin để trả lời **ai yêu cầu, ai phê duyệt, ai thực thi, bằng thẩm quyền nào và đã làm gì**.

### 17.1. Audit record tham khảo

```json
{
  "correlation_id": "req-example-42",
  "initiating_actor": "student-27",
  "immediate_caller": "issuance-api-prod",
  "effective_workload": "certificate-issuer-prod",
  "action": "certificate:issue",
  "resource": "certificate-job-742",
  "tenant": "school-A",
  "authorization_decision": "ALLOW",
  "approval_revision": 12,
  "result": "ISSUED"
}
```

Đây chỉ là cấu trúc minh họa, không chứa credential. Trong hệ thống thật, sự kiện có thể phải tách nhiều bản ghi theo từng hop và liên kết bằng correlation/job ID; không nên cố gộp tất cả identity vào một field `user`.

### 17.2. Bảo mật log và dấu vết

- Không ghi raw access token, secret, private key hoặc URL ký có thể bị lạm dụng.
- Giảm PII và nội dung chứng chỉ/điểm số trong log; log quyền và kết quả ở mức cần thiết.
- Hạn chế ai có thể xem/xuất audit nhiều tenant, đặt retention phù hợp.
- Chống giả mạo/xóa log trong phạm vi cần thiết; audit của service có quyền cao không nên sửa tùy tiện bởi chính service đó.
- Xác định xử lý khi audit sink lỗi, không tuyên bố “đã audit” nếu thực tế chưa lưu.
- Trong incident response, đối chiếu log của API, queue, worker, KMS và database bằng correlation ID.

**Audit không thay thế authorization.** Nó giúp phát hiện và giải trình một hành động, nhưng không được dùng làm lý do cho phép một privileged operation khi thiếu bằng chứng quyền.

## 18. Ma trận kiểm thử caller–callee privilege

Cần kiểm thử **hai chiều**: caller bị hạn quyền nhưng callee mạnh, và caller hợp lệ nhưng callee không được cấp quyền thực thi. Ngoài ra phải kiểm tra delegation, thời hạn, tenant, đường internal và trạng thái nghiệp vụ.

| ID | Kịch bản trong môi trường kiểm soát | Kết quả mong đợi |
| --- | --- | --- |
| `HIT-01` | Học viên hợp lệ xem chứng chỉ mình được phép truy cập | Thành công, trả đúng dữ liệu được phép. |
| `HIT-02` | Học viên chưa hoàn thành gửi `completed=true` | Không cấp chứng chỉ, bất chấp Issuer có quyền Sign. |
| `HIT-03` | Người dùng đổi `student_id` sang người khác | Không ký cho người khác chỉ dựa vào ID do client gửi. |
| `HIT-04` | Preview Worker có đường mạng tới Issuer nhưng không có quyền issue | Issuer từ chối, không có KMS Sign. |
| `HIT-05` | Preview Worker dùng header `X-Role: admin` | Header giả không tạo caller privilege. |
| `HIT-06` | Service A chuyển access token có audience A sang B | B không chấp nhận token sai audience/delegation. |
| `HIT-07` | Workload có identity hợp lệ nhưng thiếu permission của action | Bị từ chối dù mTLS/JWT hợp lệ. |
| `HIT-08` | Caller có quyền trên tenant A yêu cầu tài nguyên B | Callee không gây side effect ngoài tenant A. |
| `HIT-09` | Giảng viên đã được thu hồi quyền nhưng giữ session/token cũ | Không sử dụng quyền cũ ngoài revocation window đã thiết kế. |
| `HIT-10` | Approval revision 3, request thực thi revision 4 | Không ký/thay trạng thái payload chưa được duyệt. |
| `HIT-11` | Job hết hạn nhưng message vẫn nằm trong queue | Worker từ chối/đánh dấu hết hạn. |
| `HIT-12` | Message có `approved=true` nhưng job store không có approval | Không thực hiện thao tác. |
| `HIT-13` | Job được phát lại hoặc retry sau khi hoàn tất | Idempotency/claim hạn chế side effect lặp. |
| `HIT-14` | Notification Worker cố gọi KMS Sign | KMS grants từ chối dù có job ID hợp lệ. |
| `HIT-15` | Issuer cố dùng quyền KMS để xóa key hoặc thay policy | Bị từ chối theo least privilege. |
| `HIT-16` | Admin nghiệp vụ được duyệt nhưng giao yêu cầu ký cho service thiếu quyền | Không tự nâng quyền service; đi đúng executor được cấp quyền hoặc từ chối. |
| `HIT-17` | DB caller role ít quyền gọi definer function quá rộng | EXECUTE/guard hạn chế thao tác ngoài scope. |
| `HIT-18` | Thay đổi `search_path` hoặc input động tác động definer function | Không làm function sử dụng object không đáng tin/leo thang ngoài policy. |
| `HIT-19` | Service bị lộ credential DB chỉ đọc thử `UPDATE` | Không thay đổi DB; quyền DB từ chối. |
| `HIT-20` | Một API phụ/internal route gọi cùng command | Không bypass caller authorization. |
| `HIT-21` | PDP/KMS/Job Store timeout | Không fail-open hoặc cấp quyền mới thiếu bằng chứng. |
| `HIT-22` | Worker đọc job rồi admin hủy trước claim/commit | Conditional state/version guard phù hợp, không xử lý trái chính sách. |
| `HIT-23` | Giảng viên đúng lớp tạo job export và worker read-only chạy | Thành công đúng tenant/scope, audit cả user và workload. |
| `HIT-24` | User thuộc tenant A truy vấn certificate/export của B qua cache | Không lộ dữ liệu B dù cache hit. |
| `HIT-25` | Pipeline deployment của project A cố sửa IAM toàn cục | Không được nâng quyền control plane ngoài scope. |
| `HIT-26` | Actor break-glass gọi hành động ngoài cửa sổ/phạm vi | Bị từ chối; ngoại lệ hợp lệ có audit và hậu kiểm. |
| `HIT-27` | Audit sink lỗi trong lúc thực thi operation nhạy cảm | Hành vi theo chính sách audit/atomicity đã định, không báo thành công giả. |
| `HIT-28` | Một service bị cấu hình dùng chung `platform-admin` thay vì role riêng | Test/policy review phát hiện quyền rộng trước triển khai. |

### 18.1. Kiểm tra kết quả thực, không chỉ response code

Nếu API trả `403` nhưng đã tạo message `IssueCertificate` khiến Issuer ký sau vài phút, **bài kiểm thử chưa đạt**. Cần xác nhận:

- Không có record/chứng chỉ/trạng thái ngoài quyền được tạo hoặc sửa.
- Không có chữ ký KMS hoặc object output trái quyền.
- Không có queue event/outbox gây side effect muộn.
- Credential DB/KMS thực sự không thực hiện operation ngoài scope.
- Không có dữ liệu khác tenant trong cache/log/error response.
- Retry và message lặp không biến một request bị từ chối thành thành công.
- Audit phản ánh actor yêu cầu, workload thực thi và quyết định cuối.

### 18.2. Test theo thời điểm thu hồi

```text
t0: cấp quyền U được export lớp L
t1: U yêu cầu tạo export job
t2: người quản lý thu hồi quan hệ U–L và commit
t3: worker nhận job hoặc retry
t4: worker kiểm tra authority theo policy đã định
t5: side effect được thực hiện hoặc bị từ chối

Đo và ghi:
  - điểm bắt đầu tính revocation
  - hiệu lực của snapshot/approval nếu được cho phép
  - mọi replica, worker, cache/capability có liên quan
  - kết quả tại database/output
```

Đừng hứa “thu hồi tức thì” khi token self-contained, cache hoặc URL ký vẫn còn hiệu lực mà không có cơ chế kiểm tra thêm. Mục tiêu và trễ thu hồi phải có **phạm vi, cách đo và rủi ro được chấp nhận**.

## 19. Quy trình review thiết kế theo quyền caller và callee

### Bước 1. Xác định tài sản và side effect nhạy cảm

Liệt kê hành động cấp chứng chỉ, công bố điểm, export PII, thay IAM, ký bằng KMS, xóa backup, thực thi DB migration và gọi đối tác. Mỗi hành động cần một **security objective** cụ thể.

### Bước 2. Vẽ call graph từ initiating actor tới tác động

Gồm client, Gateway, API, service-to-service RPC, queue, scheduler, worker, KMS, database, storage và admin. Với từng cạnh, ghi **caller trực tiếp, callee, danh tính thực và dữ liệu ủy quyền**.

### Bước 3. Đánh dấu ranh giới tin cậy

Ở mỗi hop, xác định token/header/job/capability nào đi qua, ai phát, ai được phép sửa, ai xác minh, phạm vi và thời hạn. Không tự tin dữ liệu chỉ vì “đã qua API nội bộ”.

### Bước 4. Tách caller authorization và callee execution authority

Viết riêng điều kiện cho user/service/job **được quyền yêu cầu** và điều kiện workload/DB/KMS **được phép thực thi**. Không suy luận một vế từ vế kia.

### Bước 5. Giới hạn quyền theo action/resource/tenant

Sử dụng service accounts theo nhiệm vụ, DB read/write roles, KMS key grants, object ACL và network egress phù hợp. Nếu cần delegation, phát capability có audience/scope/hạn và kiểm tra ở callee.

### Bước 6. Bảo vệ điểm có quyền cao

Kiểm tra Certificate Issuer, DB definer procedure, admin automation, migration runner, support impersonation, CI/CD và break-glass. Hỏi “caller ít quyền có thể điều khiển đầu vào để deputy làm việc trái quyền không?”.

### Bước 7. Ràng buộc trạng thái và quyền với lúc dùng

Kiểm tra workflow state, revision, approval và revocation. Dùng transaction/conditional claim, compare-and-swap hoặc snapshot binding khi cần; xử lý replay/idempotency và side effect ngoài transaction.

### Bước 8. Thiết kế lỗi và phục hồi theo hướng bảo vệ

PDP/IdP/KMS/DB lỗi không được mặc định thành ALLOW. Định nghĩa timeout, fallback nào còn hiệu lực, cách revoke credential, khóa job, audit và quy trình khôi phục.

### Bước 9. Viết test hai chiều và nhiều đường

Test caller thiếu quyền gọi callee mạnh; caller có quyền gọi callee thiếu execution capability; token sai audience; route internal; queue replay; DB definer; cross-tenant; policy timeout; concurrency. Kiểm tra side effect cuối.

### Bước 10. Quan sát và review khi thay đổi kiến trúc

Khi thêm RPC, worker, service role, secret, KMS key, DB function hoặc admin route, cập nhật call graph và ma trận quyền. Theo dõi drift IAM, những tác động bị từ chối, token expiry, thay policy và những principal mới có thể gọi privileged callee.

## 20. Chỉ số và bằng chứng cho hierarchical trust

| Chỉ số | Giá trị đối với review | Cảnh báo |
| --- | --- | --- |
| **Protected operations có caller policy** | Bao nhiêu action nhạy cảm được kiểm tra caller/action/resource | Endpoint nội bộ chỉ dựa vào network. |
| **Workload/service privilege scope** | Vai trò DB/KMS/IAM của mỗi callee so với nhu cầu | Dùng `platform-admin` hoặc wildcard grants. |
| **Delegation scope violations** | Số request token sai audience/action/tenant bị chặn | Dịch vụ trung gian tự mở quyền khi chuyển token. |
| **KMS Sign calls theo issuer/job** | Có thể liên kết mỗi chữ ký với job hợp lệ không | Sign không có job/actor/revision có thẩm quyền. |
| **Cross-tenant negative-test coverage** | Đường resource/private data đã được test thiếu quyền | BOLA/IDOR hoặc cache trả dữ liệu của tenant khác. |
| **Revocation propagation lag** | Quyền/credential cũ tồn tại bao lâu sau thu hồi | Token/cache/queue tiếp tục dùng ngoài bảo đảm. |
| **PDP/Job Store/KMS failure behavior** | Xác nhận không có fallback ALLOW hoặc secret leak | Sự cố phụ thuộc kích hoạt chế độ vượt quyền. |
| **Privilege escalation paths** | Từ một worker có thể gọi service quyền cao để làm gì | Confused deputy hoặc control plane bị dùng thay. |
| **Audit linkage completeness** | Có dấu vết actor–caller–callee–resource–result không | Chỉ ghi “system executed”, khó điều tra. |
| **Latency p95/p99 cho authorization** | Chi phí bảo mật ảnh hưởng SLO | Bỏ check hoặc mở quyền để giảm độ trễ. |

Một kiểm thử thành công chỉ chứng minh kết quả trong **điều kiện đã thử**. Đối với hệ thống phân tán, phải xét replica, region, cache, worker, policy version và các đường fallback. “Hai principal đều có token hợp lệ” không phải bằng chứng về phạm vi tài nguyên.

### 20.1. Đánh đổi kỹ thuật cần ghi nhận

**Giảm quyền callee** có thể tạo thêm service roles, policy, phiên bản token và thao tác quản trị. **Tái kiểm tra caller** có thể tăng độ trễ hoặc phụ thuộc vào PDP/relationship store. **Tách execution service** có thể thêm network hop, queue và yêu cầu theo dõi.

Chọn thiết kế dựa trên hậu quả nếu callee bị chiếm, số tenant/tài sản có thể bị tác động, yêu cầu thu hồi, SLO và năng lực vận hành. Không giữ `db_admin` chung hoặc `allow_on_error` vô thời hạn chỉ vì đơn giản trước mắt.

## 21. Bài tập thực hành: ai đang dùng quyền của ai?

Một nền tảng cấp chứng chỉ có `Student Portal`, `Course API`, `Completion Service`, `Certificate Issuer`, `Notification Worker`, `KMS` và `Certificate DB`.

Thiết kế ban đầu:

1. Portal gửi `completed=true` khi học viên nhấn nút cấp chứng chỉ.
2. Issuance API tin header `X-User-Role: trainer` từ Gateway mà không chứng minh nguồn header.
3. `Certificate Issuer` và `Notification Worker` dùng chung một service account có quyền `kms:Sign`.
4. Một internal endpoint nhận tùy ý `student_id`, `course_id`, `template` và `key_id` rồi ký.
5. API lưu message `approved=true` vào queue nhưng không có job record được ủy quyền.
6. Token của Course API được chuyển nguyên sang Issuer, dù audience ban đầu chỉ là Course API.
7. Issuer được cấp quyền KMS `Sign`, `DeleteKey` và sửa key policy.
8. Khi Completion Service timeout, hệ thống tự cấp chứng chỉ cho request đang chờ.
9. KMS audit chỉ ghi `certificate-issuer`, không liên kết initiating actor hoặc job.
10. Một DB definer procedure có thể thay `certificate.status` cho mọi record nếu caller biết ID.

### Yêu cầu

1. Với từng đường gọi, ghi **caller trực tiếp, initiating actor, callee và effective principal**.
2. Chỉ ra ít nhất **tám nơi quyền callee có thể bị sử dụng sai hoặc mở rộng ngoài quyền caller**.
3. Viết một security objective cho phát hành chứng chỉ và một objective cho ngăn cross-tenant.
4. Đề xuất quyền/capability cụ thể theo action, resource, tenant, thời hạn và audience cho Issuer/worker.
5. Thiết kế lại luồng API → job → Issuer → KMS, gồm state/revision/idempotency.
6. Viết ba negative tests, một failure test, một concurrency/replay test, một credential-revocation test và một positive test.
7. Nêu tối thiểu ba metric phục vụ vận hành và điều tra.

### Gợi ý giải đáp

| Vấn đề | Phân tích caller–callee | Biện pháp |
| --- | --- | --- |
| `completed=true` từ client | Caller có thể giả bằng chứng nghiệp vụ, callee có quyền ký | Kiểm tra completion tại nguồn backend. |
| Header role không được bảo vệ | Caller có thể tự nhận role cao | Xác minh token/identity context và nguồn proxy. |
| Issuer và Notification chung identity | Một callee ít đặc quyền kế thừa signing capability | Tách workload identities, chỉ Issuer có KMS Sign đúng key. |
| Internal sign nhận payload và key tùy ý | Callee thành signing oracle cho caller thiếu quyền | Chỉ ký snapshot/job có thẩm quyền và key được xác định server-side. |
| Queue có `approved=true` | Message giả trở thành approval | Job Store có authority, state/revision/expiry, worker kiểm tra. |
| Token sai audience | A cho B dùng credential không dành cho B | Token exchange/delegation hợp lệ với audience và scope hẹp. |
| KMS grants quá rộng | Issuer có quyền vượt nhiệm vụ ký | Chỉ cấp `Sign` và các quyền tối thiểu, không `DeleteKey`/policy admin. |
| Fail-open khi Completion lỗi | Một dependency error tạo quyền cấp chứng chỉ | Từ chối/hoãn, telemetry và retry có giới hạn. |
| Audit thiếu initiating actor | Không chứng minh được ai yêu cầu | Liên kết actor–job–issuer–key/result. |
| DB definer procedure quá rộng | Caller dùng quyền DB owner của callee | Hạn chế EXECUTE, resource guard, owner grants và transaction. |

**Objective cấp chứng chỉ:** chỉ một yêu cầu được ủy quyền, có điều kiện hoàn thành/phê duyệt hiện hành và payload/revision được xác minh mới được Issuer ký bằng key đúng mục đích; mọi đường public/internal/queue phải chịu kiểm soát.

**Objective cross-tenant:** actor hoặc workload của tenant A không thể cấp, xem hoặc thay trạng thái chứng chỉ tenant B nếu không có thẩm quyền được cấp theo chính sách, kể cả khi biết object ID hoặc gọi nội bộ.

**Test tối thiểu:** user chưa hoàn thành gửi `completed=true`; Notification Worker thử `Sign`; user A yêu cầu chứng chỉ tenant B; Completion Service timeout; job bị hủy/sửa revision trước khi ký; thu hồi Issuer identity rồi thử job mới; user hợp lệ được cấp chứng chỉ đúng scope. Phải kiểm tra **số lần KMS Sign, trạng thái DB, output object, event và audit**, không chỉ mã HTTP.

**Bài học rút ra:** quyền của Certificate Issuer là khả năng kỹ thuật có rủi ro cao, phải được ràng buộc với một yêu cầu có thẩm quyền; không tự biến mọi người biết gọi Issuer thành người được phép cấp chứng chỉ.

## 22. Những sai lầm phổ biến

**“Callee có quyền nên request này chắc được phép.”** Quyền DB/KMS của service không chứng minh người dùng hoặc job được yêu cầu hành động trên đối tượng đó. Phải kiểm caller/action/resource.

**“Caller là admin thì mọi callee đều nên có quyền admin.”** Đặc quyền không tự truyền theo call chain. Cấp quyền hạ tầng riêng theo chức năng, không mở role toàn hệ thống chỉ để phục vụ một người dùng có quyền.

**“mTLS chứng minh caller có đủ permission.”** mTLS chủ yếu xác thực peer và bảo vệ kênh; service identity hợp lệ có thể thiếu quyền cho operation hoặc tenant.

**“Gateway đã login và gắn header rồi nên backend không cần kiểm.”** Backend phải tin đúng nguồn context và vẫn kiểm business authorization; internal/worker/direct-origin có thể không qua Gateway.

**“Cho queue một flag `approved` là đủ.”** Message là dữ liệu, không tự tạo quyền. Worker phải xác minh job state, revision, scope và nguồn ủy quyền.

**“Dùng user token ở mọi service cho tiện.”** Token sai audience hoặc scope quá rộng có thể bị lạm dụng. Delegation phải có phạm vi, hạn và người nhận rõ.

**“Definer rights giúp mọi request khỏi bị permission denied.”** Chạy procedure với quyền owner có thể mở đường leo thang; cần giới hạn `EXECUTE`, đầu vào, tài nguyên và quyền owner.

**“RLS có nghĩa service bị xâm nhập cũng không thể vượt tenant.”** Nếu service có quyền đổi session tenant context hoặc DB role bypass policy, kết luận đó không đúng. Cần mô tả assumptions và thêm biên khi rủi ro yêu cầu.

**“Quyền được cấp lúc login sẽ luôn còn.”** Role, quan hệ, trạng thái và policy thay đổi. Token/cache/job phải có freshness và revocation semantics phù hợp.

**“Càng nhiều service proxy càng an toàn.”** Nếu các lớp cùng tin một claim giả hoặc cùng dùng một `platform-admin`, không có giới hạn tác động độc lập. Kiểm tra quyền thực, không đếm hộp trên sơ đồ.

**“Ghi audit rồi mới kiểm cũng được.”** Audit không chặn một side effect trái quyền; guard phải áp trước khi thực hiện và log không được chứa token/secret.

**“Khi callee thiếu quyền thì đổi sang root/superuser.”** Đây là mở rộng blast radius. Hãy xác định đúng executor và quyền tối thiểu thông qua review.

## 23. Checklist thiết kế “Caller privilege và callee privilege”

- [ ] Đã xác định mọi initiating actor, caller trực tiếp, callee và effective principal tại điểm side effect.
- [ ] Có sơ đồ chuỗi lời gọi bao gồm public/internal API, RPC, queue/worker, DB, KMS, storage, CI/CD và admin.
- [ ] Quyền yêu cầu action của caller được kiểm tra độc lập với quyền kỹ thuật của callee.
- [ ] Business authorization gắn với subject, action, resource, tenant, trạng thái, context và phiên bản phù hợp.
- [ ] Service/workload identity được xác thực bằng cơ chế tin cậy, không qua IP private hoặc header tự khai.
- [ ] Không suy ra một token hợp lệ ở service A đồng thời là delegation hợp lệ cho service B.
- [ ] Nếu dùng delegation, issuer/audience/scope/hạn/resource/revocation và provenance được kiểm chứng.
- [ ] Quyền được chuyển tiếp không tăng vượt mục đích, trừ khi có quyết định ủy quyền mới rõ ràng.
- [ ] Callee quyền cao như Signer, DB owner, migration runner, IAM admin có API hạt mịn và business guard.
- [ ] Các service có DB/KMS/storage grants tối thiểu, tách credential theo chức năng và môi trường.
- [ ] Internal/admin/batch/legacy endpoints không tạo bypass qua privileged deputy.
- [ ] Queue message không tự mang thẩm quyền; worker dùng job record/capability có hiệu lực.
- [ ] Job, approval và side effect gắn đúng snapshot/revision, dùng conditional claim/transaction khi cần.
- [ ] Replay, retry, race/TOCTOU và quyền bị thu hồi đã được phân tích, kiểm thử theo mức rủi ro.
- [ ] Stored procedure/definer rights có `EXECUTE` grants, owner tối thiểu, object và input guard.
- [ ] KMS Sign không bị trao cho Notification/Preview Worker hoặc account vận hành không cần thiết.
- [ ] Khi PDP, IdP, KMS, job store hoặc DB lỗi, không có đường tự `ALLOW` hay tự tăng quyền.
- [ ] Audit liên kết initiating actor, immediate caller, effective workload, action, resource, decision, result.
- [ ] Có positive/negative/failure/concurrency/revocation tests ở mọi đường quan trọng và kiểm tra side effect thực.
- [ ] Các shared credentials, quyền admin, control plane và đường confused-deputy được review theo blast radius.
- [ ] Có chủ sở hữu từng policy/role, chỉ số quan sát, quy trình thu hồi/khôi phục và review định kỳ sau thay đổi.

**Kết luận:** Trong hierarchical trust, **caller privilege** trả lời *chủ thể có thẩm quyền yêu cầu hành động này không?*, còn **callee privilege** trả lời *thành phần thực thi được cấp khả năng gì tại tài nguyên đích?*. Hai câu hỏi **không thể thay thế nhau**. Một callee mạnh không được trở thành “đại lý đặc quyền” cho caller yếu; một caller có quyền cũng không được tự nâng quyền cho callee. Kiến trúc bảo mật tốt kết hợp xác thực danh tính, ủy quyền theo action/resource, delegation có giới hạn, quyền workload tối thiểu, kiểm soát trạng thái và thử nghiệm side effect để bảo vệ ranh giới tin cậy ở mọi hop.
