# Layering trong security architecture

## 1. Layering là gì và vì sao quan trọng với secure design?

**Layering (thiết kế theo lớp)** trong kiến trúc bảo mật là cách tổ chức các **trách nhiệm bảo vệ** thành những tầng có phạm vi, đầu vào, đầu ra và ranh giới tin cậy rõ ràng. Một yêu cầu đi từ người dùng đến tài sản nhạy cảm phải đi qua các cơ chế phù hợp tại những vị trí mà mỗi cơ chế thực sự có thể kiểm tra hoặc cưỡng chế điều kiện an toàn.

Ví dụ, khi một giảng viên tải bảng điểm của lớp mình, kiến trúc có thể áp dụng:

1. **Lớp biên (edge):** bảo vệ kết nối, định tuyến, giới hạn lưu lượng và xác thực những thông tin mà Gateway có thể xác minh.
2. **Lớp danh tính:** xác nhận principal, token/phiên, độ tin cậy của thông tin danh tính và điều kiện xác thực.
3. **Lớp nghiệp vụ:** quyết định liệu giảng viên có quyền **xuất điểm của đúng lớp, đúng tenant, trong trạng thái hiện tại** hay không.
4. **Lớp dữ liệu:** credential và chính sách database/storage giới hạn các truy vấn, bản ghi và thao tác mà workload được phép.
5. **Lớp quan sát và phục hồi:** ghi sự kiện, phát hiện truy cập bất thường, thu hồi quyền và khôi phục khi một kiểm soát thất bại.

Mỗi lớp **không phải là một bức tường thần kỳ**. TLS không thay thế phân quyền đối tượng; firewall không xác nhận quyền sửa điểm; kiểm tra role ở giao diện không ngăn HTTP request tự tạo; audit giúp phát hiện, không tự chặn tác động đã xảy ra.

> **Ý tưởng trung tâm:** một security architecture tốt đặt **đúng kiểm soát tại đúng ranh giới**, chỉ rõ trách nhiệm của mỗi lớp, và bảo đảm không có đường truy cập nào vô tình bỏ qua lớp bắt buộc.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

- Giải thích layering trong bảo mật và phân biệt nó với **modularity** (chia thành module), **defense in depth** (phòng vệ chiều sâu) và kiến trúc ứng dụng nhiều tầng.
- Xây dựng sơ đồ luồng yêu cầu/luồng dữ liệu, đánh dấu **trust boundary**, **Policy Enforcement Point (PEP)** và nguồn thông tin đáng tin cậy.
- Giao trách nhiệm cho edge, identity, domain authorization, workload/service, data, runtime, audit và recovery; tránh chồng chéo hoặc bỏ sót kiểm soát.
- Phát hiện đường bypass qua internal API, job/queue, direct-origin, cache, admin tool và các trường hợp lỗi.
- Thiết kế các phép thử dương tính, âm tính và lỗi để xác nhận kiểm soát hoạt động trên **mọi đường tạo side effect**.
- Đánh giá chi phí độ trễ, phụ thuộc dùng chung, vận hành và giới hạn bảo vệ trước khi triển khai.

Bài này phục vụ mục tiêu thiết kế an toàn: áp dụng **least privilege**, **secure defaults**, **defense in depth**, **fail securely**, giảm bề mặt tấn công và có căn cứ đánh giá quyết định kiến trúc.

## 2. Phân biệt layering, modularity và defense in depth

Ba khái niệm thường xuất hiện cùng nhau nhưng không nên dùng thay thế.

| Khái niệm | Trọng tâm | Câu hỏi review | Ví dụ |
| --- | --- | --- | --- |
| **Modularity** | Chia hệ thống thành những module có trách nhiệm/interface rõ | “Có thể hiểu, kiểm thử, thay đổi một phần mà không vô tình thay đổi phần khác?” | Tách module đánh giá policy khỏi module lưu điểm. |
| **Layering** | Sắp xếp trách nhiệm thành lớp, xác định chiều phụ thuộc và điểm qua biên | “Mỗi lớp bảo vệ điều gì, nhận và tin thông tin nào, có đường nào bỏ qua không?” | Gateway → API/domain authorization → data-access guard. |
| **Defense in depth** | Kết hợp những kiểm soát bổ sung để một lỗi không dẫn ngay tới mất an toàn | “Nếu một lớp thất bại, lớp khác có giới hạn hậu quả được không?” | API kiểm tra quyền đối tượng, DB role chỉ đọc những dữ liệu cần thiết. |
| **Least privilege** | Giới hạn quyền mỗi principal | “Caller chỉ có quyền tối thiểu phục vụ nhiệm vụ?” | Export Worker không thể sửa IAM hoặc xóa backup. |
| **Complete mediation** | Kiểm tra quyền hiệu lực ở mọi lần sử dụng | “Quyền đã bị thu hồi có còn được dùng qua cache/job?” | Tái kiểm tra quyền hoặc validity của quyết định trước hành động nhạy cảm. |
| **Non-bypassability** | Không có đường đi vòng qua kiểm soát bắt buộc | “Internal route có thể thực hiện điều UI/API chính đã chặn không?” | Worker cũng phải xác minh job và tenant trước export. |

**Modularity** mô tả cách đóng gói phần mềm; **layering** mô tả cách các phần phụ thuộc và phối hợp qua ranh giới; **defense in depth** là tính chất của tổng thể các kiểm soát. Một ứng dụng monolith vẫn có kiến trúc phân lớp tốt. Một hệ thống microservices có thể nhiều module nhưng không có lớp bảo vệ đáng tin nếu tất cả dùng chung tài khoản quản trị và tin header do client tự khai.

### 2.1. Layer không nhất thiết bằng một service

Một lớp có thể được thực hiện trong một thư viện, middleware, sidecar, dịch vụ riêng hoặc nền tảng hạ tầng. Hai lớp khác nhau về trách nhiệm **có thể chạy trong cùng process** nhưng cần có interface và điểm kiểm tra rõ. Ngược lại, chạy một lớp trên ba service không bảo đảm phân tách rủi ro nếu cả ba dùng cùng giả định sai.

### 2.2. Tầng bảo vệ không chỉ nằm “trước” ứng dụng

Một số kiểm soát nằm theo luồng request (Gateway → API → DB); một số **cắt ngang nhiều tầng** như logging, security configuration, key management, threat detection và incident response. Các kiểm soát ở data plane, control plane và vận hành có thể đồng thời góp phần vào kiến trúc theo lớp.

Không nên biến khái niệm layering thành “mọi request phải đi qua càng nhiều proxy càng tốt”. Thêm một bước chỉ có giá trị khi nó bảo vệ một rủi ro có thật hoặc thực hiện một trách nhiệm rõ ràng.

## 3. Bắt đầu từ tài sản, security objective và trust boundary

Không nên thiết kế lớp từ tên công nghệ trước khi biết cần bảo vệ điều gì. Hãy chọn một tác vụ cụ thể: **giảng viên công bố bảng điểm cho lớp học**.

### 3.1. Tài sản và nguy cơ

Tài sản cần bảo vệ gồm điểm cá nhân, quan hệ học viên–lớp, quyền của giảng viên, bằng chứng phê duyệt, trạng thái kỳ chấm, dữ liệu export và audit. Một số tình huống đe dọa:

- User đăng nhập hợp lệ nhưng sửa `class_id` sang lớp không được phân công.
- Actor tenant A gửi request trỏ tới bảng điểm tenant B.
- Worker nội bộ hoặc công cụ admin gọi trực tiếp hành động công bố mà không có phê duyệt.
- Token cũ vẫn có claim `grader` sau khi quyền bị thu hồi.
- Event `GradeApproved` bị giả hoặc phát lại, hoặc payload thay đổi sau duyệt.
- Credential database của một service bị lộ, cho phép đọc/sửa quá rộng.
- Khi service policy lỗi, một nhánh fallback cho phép hành động nhạy cảm.
- Log hoặc bản export lưu dữ liệu vượt quyền và làm mất tính bí mật dù request chính được chặn.

### 3.2. Ví dụ security objective

> **OBJ-GRADE-01:** Mọi đường đọc, sửa hoặc công bố điểm riêng tư phải chỉ cho phép principal có quyền đối với đúng tenant, lớp và trạng thái tài nguyên. Việc công bố yêu cầu bằng chứng phê duyệt có hiệu lực gắn với nội dung/revision. Không thực hiện side effect khi không xác minh được danh tính, quyền hoặc trạng thái.

> **OBJ-GRADE-02:** Nếu một worker ít đặc quyền hoặc một lớp kiểm soát mạng bị vượt qua, quyền DB, quyền hành động và bằng chứng workflow vẫn giới hạn được phạm vi truy cập và ngăn công bố điểm ngoài quyền.

> **OBJ-GRADE-03:** Những thao tác bị từ chối hoặc lỗi phải để lại tín hiệu điều tra phù hợp mà không ghi token, dữ liệu điểm không cần thiết hoặc các secret nhạy cảm.

Những mục tiêu này dẫn tới **các lớp có trách nhiệm khác nhau**; nếu chỉ nói “dùng WAF và JWT” sẽ chưa trả lời đủ quyền đối tượng, trạng thái workflow và quyền dữ liệu.

### 3.3. Sơ đồ luồng và ranh giới

```mermaid
flowchart LR
    U["Client / giảng viên"]
    EDGE["Edge: TLS, routing, rate limit"]
    API["Grade API: PEP"]
    POL["Policy + relation checks"]
    DB[("Grade DB")]
    Q[("Approved job queue")]
    W["Grade Publisher Worker"]
    AUD[("Audit")]
    ADM["Admin control plane"]

    U --> EDGE --> API
    API -->|"Subject/action/resource"| POL
    POL -->|"ALLOW/DENY"| API
    API -->|"Đọc/ghi có scope"| DB
    API -->|"Tạo job đúng quyền"| Q
    Q --> W
    W -->|"Xác minh job trước ghi"| DB
    API -.-> AUD
    W -.-> AUD
    ADM -.->|"Thay policy được kiểm soát"| POL
```

Trên sơ đồ, không được xem lời gọi `API → DB` là tự động hợp lệ chỉ vì API có tên tin cậy. Cần xác minh ở từng điểm:

- **Client → Edge:** đầu vào mạng ngoài miền tin cậy.
- **Edge → Grade API:** identity context có được tạo/xác minh từ nguồn đáng tin hay chỉ là header có thể giả?
- **API → Policy:** chủ thể, action, resource và trạng thái có đến từ nguồn đáng tin? Policy lỗi sẽ xử lý ra sao?
- **API/Worker → DB:** workload có quyền hạ tầng gì? Query có scope tenant và trạng thái đúng không?
- **Queue → Worker:** message có mang thẩm quyền thật không, hay chỉ chứa dữ liệu có thể lỗi hoặc giả?
- **Admin → Policy:** ai được đổi luật quyết định quyền; thay đổi có review, audit và rollback không?

**Điểm nối giữa các lớp là nơi cần được kiểm tra**, bởi giả định sai thường không nằm trong một hàm riêng lẻ mà nằm ở việc lớp sau tin dữ liệu do lớp trước truyền sang.

## 4. Các lớp bảo vệ thường gặp và trách nhiệm tương ứng

Một kiến trúc không nhất thiết phải có đúng tám lớp. Bảng sau là khung tham khảo để phân công trách nhiệm, tránh chồng lặp và lỗ hổng.

| Lớp | Kiểm soát phù hợp | Điều lớp đó thường **không thể** tự bảo đảm |
| --- | --- | --- |
| **1. Edge / ingress** | TLS, giới hạn định tuyến, bảo vệ biên, rate limit, chống traffic bất thường theo threat model | Phân quyền chính xác trên bản ghi trong DB; quyết định yêu cầu phê duyệt nghiệp vụ. |
| **2. Identity / session** | Xác minh token/phiên, issuer, audience, expiry, cơ chế MFA/step-up, lifecycle session | Người dùng được quyền đọc mọi tài nguyên chỉ vì danh tính hợp lệ. |
| **3. API / domain authorization** | Kiểm tra principal, action, resource, tenant, quan hệ, trạng thái; input schema; state transition | Hạ tầng DB/IAM không có quyền quá rộng hoặc service khác không có route bypass. |
| **4. Service-to-service / job execution** | Workload identity, service permission, kiểm tra job, revision, replay/idempotency, ủy quyền theo tác vụ | Một message queue tự chứng minh người tạo có quyền, hoặc mTLS đồng nghĩa business authorization. |
| **5. Data protection** | DB role, scoped query, RLS nếu phù hợp, object ACL, bảo vệ backup/index, mã hóa và key scope | Ứng dụng không bao giờ trả plaintext cho user trái quyền nếu API sai. |
| **6. Runtime / platform** | Isolation, sandbox, patching, process/container/VM hardening, network segmentation, resource quotas | Mọi ứng dụng chạy trong container đều có business logic đúng. |
| **7. Detection / audit** | Log theo action, phát hiện lệch policy, alert, integrity, incident evidence | Chặn được một side effect nếu chỉ quan sát sau khi nó đã xảy ra. |
| **8. Recovery / governance** | Thu hồi credential, backup/restore, policy review, SoD, release guard, runbook, break-glass | Khả năng phục hồi thay thế ngăn ngừa xâm nhập trước đó. |

### 4.1. Nguyên tắc phân công trách nhiệm

Mỗi lớp nên có:

- **Mục tiêu bảo vệ:** rủi ro cụ thể mà lớp giảm thiểu.
- **Đầu vào đáng tin:** danh tính, token, chính sách, resource state hoặc nguồn cấu hình nào có thể sử dụng.
- **Điều kiện cho phép/từ chối:** một kết quả có semantics rõ, không suy đoán từ dấu hiệu ngoài ý định.
- **Hành vi khi lỗi:** nếu không xác minh được điều kiện, lớp có tạo side effect không?
- **Chủ sở hữu:** đội nào vận hành, review và ứng cứu khi lớp gặp vấn đề?
- **Bằng chứng kiểm tra:** phép thử nào chứng minh nó chặn được kịch bản đe dọa?

Nếu không thể trả lời **lớp nào là nơi chặn cuối cùng**, nguy cơ “tưởng lớp khác đã kiểm tra” rất cao.

### 4.2. Các trách nhiệm không nên bị đặt sai lớp

Đôi khi hệ thống dồn toàn bộ an ninh vào Gateway. Gateway có thể xác thực token và giới hạn các route công khai, nhưng thường không có đủ thông tin cập nhật về quyền sở hữu đối tượng hoặc trạng thái nghiệp vụ. **Resource authorization** phải được thực thi tại nơi có ngữ cảnh phù hợp.

Ngược lại, đặt toàn bộ an ninh trong business code mà bỏ qua TLS, runtime hardening, DB grants và monitoring cũng tạo điểm yếu. Một SQL injection hoặc lộ credential có thể vượt logic của endpoint nếu data layer được cấp toàn quyền không cần thiết.

## 5. Layering ở kiến trúc ứng dụng: presentation, domain và persistence

Một phần mềm phân lớp có thể được mô tả bằng `presentation → application/domain → persistence`. Đó là cấu trúc kỹ thuật hữu ích nhưng **không đồng nghĩa kiến trúc đã an toàn**.

### 5.1. Lớp presentation/client

Client hỗ trợ trải nghiệm người dùng: ẩn thao tác không phù hợp, hiển thị cảnh báo, kiểm tra dữ liệu sớm và giúp sử dụng chức năng hợp lệ. Tuy nhiên code client, HTML, JavaScript, ứng dụng mobile và request HTTP **đều có thể được quan sát/thay đổi** bởi actor kiểm soát client.

**Không** đặt quyết định cho phép cuối cùng ở đây. Việc ẩn nút `Publish grades` không ngăn một HTTP client gửi request tới backend.

### 5.2. Lớp application/domain

Domain sở hữu các bất biến nghiệp vụ, ví dụ:

- Chỉ giảng viên được phân công mới sửa bản nháp điểm trong kỳ chấm mở.
- Chỉ reviewer độc lập có quyền mới xác nhận phê duyệt.
- Chỉ payload/revision đã được duyệt mới được executor công bố.
- Không có đường export chéo tenant khi actor thiếu quyền.

Tại đây cần kết hợp **input validation** (dữ liệu có cấu trúc hợp lệ?) với **authorization** (actor có quyền làm điều này?) và **state guard** (hành động có hợp lệ ở trạng thái hiện tại?). Một request có schema đúng vẫn có thể là yêu cầu trái quyền.

### 5.3. Lớp persistence/data access

Data access nên giới hạn quyền hạ tầng theo chức năng: chỉ những bảng, view, thao tác, bucket hoặc key cần thiết. Khi công nghệ hỗ trợ, scoped query, RLS, database roles hoặc object ACL có thể tạo hàng rào bổ sung nếu domain code có lỗi.

Phải kiểm tra truy vấn chạy qua **connection pool** không rò tenant context; các tài khoản owner/superuser, stored procedure và migration quyền cao không vô tình trở thành đường bypass. Dữ liệu được sao chép sang cache, search, analytics hoặc backup cần quyền tương ứng.

### 5.4. Điều kiện để các layer có ý nghĩa

Chỉ chia code vào ba thư mục `controller/`, `service/`, `repository/` không bảo đảm an toàn nếu:

- Controller có thể gọi trực tiếp `repository.update_any` mà bỏ guard domain.
- Job/cron truy cập DB bằng tài khoản admin, không kiểm tra resource/job.
- Business logic nhận `is_admin=true` từ client.
- Repository có quyền sửa mọi tenant và không giới hạn query.
- Một helper “nội bộ” thay đổi trạng thái bất chấp workflow.

Cần **hợp đồng, kiểm thử và giới hạn quyền**, không chỉ tên lớp trong source tree.

## 6. Đặt PEP và PDP đúng chỗ, không để tầng bảo vệ bị đi vòng

**Policy Enforcement Point (PEP)** là điểm cưỡng chế quyết định, chặn hành động khi thiếu quyền. **Policy Decision Point (PDP)** là nơi đánh giá chính sách. PDP có thể nằm trong service, là thư viện hoặc một thành phần riêng; PEP phải có mặt **trên mọi đường gây truy cập/tác động nhạy cảm**.

### 6.1. Một hợp đồng phân quyền rõ ràng

```text
authorize(
    verified_subject,
    requested_action,
    authoritative_resource,
    trusted_context,
    effective_policy
) -> ALLOW | DENY | ERROR

Chỉ ALLOW rõ ràng cho phép tiếp tục.
DENY, ERROR, thông tin thiếu hoặc hết hiệu lực không cấp quyền.
Không có đường miễn kiểm tra chỉ vì caller ở mạng nội bộ.
```

Để quyết định đúng, không thể bỏ các điều kiện liên quan như tenant, owner, trạng thái, thời điểm, policy version, mức xác thực, quyền ủy quyền và tài nguyên cụ thể.

### 6.2. Nhiều điểm vào, cùng mục tiêu bảo vệ

```mermaid
flowchart TD
    UI["UI / Public REST"]
    GQL["GraphQL / Batch API"]
    ADM["Admin Tool"]
    QUEUE[("Queue")]
    WORK["Worker"]
    PEP["Business PEP / guarded command"]
    AUTH["Authorization + state policy"]
    DB[("Data store")]

    UI --> PEP
    GQL --> PEP
    ADM -->|"Ngoại lệ có điều kiện"| PEP
    QUEUE --> WORK
    WORK -->|"Đối chiếu job/revision"| PEP
    PEP --> AUTH
    PEP -->|"Chỉ khi đủ điều kiện"| DB
```

Đây là sơ đồ **ý định thiết kế**. Trong triển khai thực tế, không nhất thiết mọi đường phải gọi cùng HTTP endpoint. Một worker có thể có command handler riêng với enforcement tương đương. Điều bắt buộc là **không có side effect vượt điều kiện đã định**, bao gồm API legacy, export, direct-origin, scheduler và công cụ hỗ trợ.

### 6.3. Phân biệt xác thực tại Gateway và phân quyền tại tài nguyên

Lỗi thường gặp:

```python
# Pseudocode CÓ LỖ HỔNG: role được suy ra từ header tự khai.
def publish_grades(request, class_id):
    if request.headers.get("X-Authenticated-Role") == "teacher":
        database.publish_all(class_id)
        return {"status": "published"}
    raise Forbidden()
```

Vấn đề: header có thể giả nếu backend có đường truy cập khác Gateway; `teacher` không đồng nghĩa quyền trên `class_id`; không có tenant scope, guard trạng thái hoặc phê duyệt.

Một mẫu tốt hơn:

```python
# Pseudocode minh họa chính sách và ranh giới, không phải production code.
def publish_grades(request, class_id, expected_revision):
    actor = identity.verify_principal(request)
    if actor is None:
        raise Unauthorized()

    with database.transaction() as tx:
        cls = tx.load_class_for_update(class_id)
        if cls is None:
            raise NotFound()

        approval = tx.load_approval_for_revision(
            class_id=cls.id,
            revision=expected_revision,
        )
        decision = policy.evaluate(
            subject=actor,
            action="grades:publish",
            resource=cls,
            context={
                "tenant_id": cls.tenant_id,
                "state": cls.state,
                "revision": cls.revision,
                "approval": approval,
            },
        )
        if decision != "ALLOW":
            raise Forbidden()

        if cls.state != "READY" or cls.revision != expected_revision:
            raise Conflict("state or revision changed")

        tx.publish_if_revision(cls.id, expected_revision)
        tx.audit(actor.id, "grades:publish", cls.id)
```

Trong hệ thống thật, cần xác minh **nguồn danh tính, quyền của actor theo tenant, tính độc lập và hiệu lực của approval, phiên bản policy, tính nguyên tử của transaction và các đường gọi khác**. Nếu approval nằm ở hệ thống ngoài transaction, chỉ khóa một bản ghi lớp chưa tự giải quyết hết race condition. Ví dụ mô tả trách nhiệm từng lớp, không phải thư viện bảo mật hoàn chỉnh.

## 7. Layering trong hệ thống bất đồng bộ: queue, event, worker và batch

Một sơ đồ chỉ có client → API → DB rất dễ bỏ sót các đường **không đi qua Gateway**. Hàng đợi, cron, scheduler, webhook và admin tooling cũng là entry path tới dữ liệu và side effect.

### 7.1. Hai lần quyết định khác nhau

Giả sử một giảng viên yêu cầu xuất điểm.

1. **Lúc tạo job:** API xác minh user có quyền export lớp/tenant; tạo job với subject, action, resource scope, revision, thời hạn và trạng thái.
2. **Lúc thực thi:** Worker xác minh workload identity có quyền chạy loại job, đọc lại job có thẩm quyền, kiểm tra điều kiện hiện hành theo policy và giới hạn dữ liệu/output.

**Message trong queue không tự chứng minh quyền.** Một field `approved=true` hoặc `tenant_id=B` trong message chỉ là dữ liệu nếu không được xác minh và ràng buộc với job record.

```mermaid
sequenceDiagram
    participant U as Giảng viên
    participant API as Export API
    participant P as Policy/Job Store
    participant Q as Queue
    participant W as Export Worker
    participant D as Grade Store

    U->>API: Yêu cầu export lớp L
    API->>P: Xác minh quyền và scope
    P-->>API: Quyết định có hiệu lực
    API->>P: Ghi job bất biến theo revision
    API->>Q: Gửi job_id
    Q->>W: Nhận job_id
    W->>P: Xác minh workload, job và quyền
    P-->>W: Job còn hiệu lực / bị từ chối
    W->>D: Chỉ đọc lớp/tenant của job hợp lệ
```

### 7.2. Vấn đề race và TOCTOU

**Time of Check to Time of Use (TOCTOU)** xảy ra khi điều kiện đã được kiểm tra nhưng thay đổi trước lúc có tác động. Ví dụ một job export được duyệt cho revision 2, nhưng trước khi worker chạy, tài liệu/quan hệ tenant đã đổi. Cần kiểm tra lại, gắn approval với snapshot/revision, sử dụng conditional write/claim hoặc cơ chế consistency phù hợp.

Nếu tác động đi qua hệ thống ngoài transaction, cần định nghĩa **điểm cam kết**, idempotency, retry, đối soát và chính sách khi quyền bị thu hồi giữa chừng. Không thể hứa mọi side effect bên ngoài đều tự rollback chỉ nhờ transaction database.

### 7.3. Những lớp thường bị thiếu trên đường worker

| Lớp | Câu hỏi phải trả lời |
| --- | --- |
| **Queue publisher** | Ai có thể gửi command? Topic/queue có ACL không? |
| **Job storage** | Có nguồn dữ liệu thẩm quyền cho tenant, action, approval và revision không? |
| **Worker identity** | Worker nào được xử lý job; service account có quyền gì? |
| **Business authorization** | User/job còn được phép thao tác lúc chạy không, theo policy đã định? |
| **Data access** | Worker có bị giới hạn theo tài nguyên hay sở hữu quyền đọc mọi tenant? |
| **Retry/idempotency** | Message lặp có gây xuất dữ liệu hoặc thanh toán nhiều lần không? |
| **Audit** | Có liên kết initiating user với effective workload và job ID không? |

Đây là lý do layering phải bao phủ **mọi tuyến thực thi**, không chỉ web request tương tác.

## 8. Layering bảo vệ dữ liệu: ứng dụng, database, storage, mật mã và backup

### 8.1. Một đường đọc dữ liệu nhạy cảm có nhiều ranh giới

| Vị trí | Kiểm soát | Bảo vệ khỏi điều gì |
| --- | --- | --- |
| API/domain | Phân quyền theo tài nguyên và tenant, field-level filtering | User hợp lệ nhưng truy cập ngoài phạm vi. |
| Database | Credential tối thiểu, scoped query, RLS/role khi phù hợp | Một lỗi ở API không mặc nhiên có quyền trên mọi bảng/bản ghi. |
| Object storage | Bucket/object ACL, URL ký scope hẹp, thời hạn và quyền signer | URL hoặc object key không tự cấp quyền vô hạn. |
| Mã hóa và KMS | TLS khi truyền, mã hóa khi lưu phù hợp, quyền dùng khóa tách | Rủi ro lộ dữ liệu qua môi trường lưu/kênh truyền và key misuse. |
| Cache/search/analytics | Cấp quyền tương ứng cho các bản sao | Lộ dữ liệu từ đường phụ dù DB chính đã đúng. |
| Backup/restore | Giới hạn đọc/xóa/khôi phục, integrity, diễn tập | Xóa hàng loạt, mất dữ liệu hoặc restore nhầm tenant. |

**Mã hóa khi lưu không thay thế authorization.** Nếu API dùng khóa được cấp để giải mã rồi trả plaintext cho user sai quyền, lớp mã hóa không giải quyết lỗi phân quyền. Tương tự, RLS không thay thế việc kiểm tra **action nghiệp vụ** như “người này có được công bố điểm ở trạng thái này?”.

### 8.2. Quyền DB là phòng vệ bổ sung, không phải superuser chung

Một kiến trúc có thể dùng database riêng tenant, schema riêng hoặc bảng chung với `tenant_id`; mỗi mô hình có đặc tính và chi phí riêng. Tuy nhiên mọi mô hình đều yếu nếu các service bình thường dùng một credential `db_admin` có quyền đọc/sửa toàn bộ.

Khi dùng RLS, cần kiểm tra tenant context từ nguồn đáng tin, semantics của role owner/bypass, kết nối từ pool và quyền của stored procedure. Với DB chung, một read-only role riêng cho report worker có thể giới hạn hậu quả nếu ứng dụng bị chiếm quyền, nhưng không tự chặn mọi rò dữ liệu nếu report worker được phép đọc nhiều tenant theo một query không hợp lệ.

### 8.3. Mã hóa và quyền dùng khóa

Một lớp crypto phù hợp giữ bí mật những **khóa cần bảo vệ**, không dựa vào giấu thuật toán. Nên dùng thư viện và cơ chế được thẩm định; quản lý phân quyền sử dụng KMS theo workload/mục đích, rotation, revoke và audit.

Nếu Notification Worker cũng giữ khóa ký chứng chỉ, một sự cố gửi email có thể thành sự cố phát hành chứng chỉ. **Key separation** và least privilege tạo ranh giới khác với application authorization.

### 8.4. Dữ liệu được bảo vệ trên cả vòng đời

Đường tạo, đọc, sửa, export, cache, xóa, backup và restore cần được xét. Không nên chỉ review điểm API đọc trực tiếp mà bỏ quên log, trace, data lake, bảng tạm hoặc dead-letter queue lưu payload nhạy cảm.

Một hệ thống nhiều lớp bảo vệ database nhưng cho toàn bộ nhân viên hỗ trợ truy cập raw analytics/log vẫn có đường rò dữ liệu ngoài phạm vi.

## 9. Layering ở runtime và hạ tầng: chỉ phòng vệ cho điều công nghệ thật sự hỗ trợ

Các cơ chế nền tảng gồm network segmentation, workload identity, process/container/VM isolation, sandbox, secret manager, patching, resource quota và policy-as-code. Chúng tạo **các ranh giới có thể thực thi** bên dưới code nghiệp vụ, nhưng không nên suy luận quá mức.

### 9.1. Mỗi kiểm soát nền tảng có giới hạn

- **Firewall/NetworkPolicy:** giảm số đường kết nối, không chứng minh caller có quyền trên đối tượng.
- **mTLS:** xác thực peer và bảo vệ kết nối theo cấu hình, không tự kiểm tra quyền export của giảng viên.
- **Container:** giới hạn process/mount/network/tài nguyên theo cấu hình, không tự cô lập tuyệt đối như một VM; container có thể chia sẻ kernel, pod có thể chia sẻ network namespace.
- **VM:** cung cấp guest OS và biên ảo hóa, vẫn phụ thuộc hypervisor/host, quản trị và quyền truy cập dùng chung.
- **Kubernetes RBAC/IAM:** giới hạn thao tác hạ tầng nếu cấp đúng, không tự hiểu business state như `APPROVED`.
- **Resource quotas:** hạn chế noisy neighbor và sự cố, không thay AuthZ hoặc bảo vệ bí mật dữ liệu.

Một worker chạy trong pod riêng nhưng được mount khóa ký chứng chỉ và có network tới Grade DB **vẫn có thể gây tác động vượt chức năng** nếu bị khai thác.

### 9.2. Secure defaults xuyên các tầng

Các cấu hình mặc định cần phù hợp chính sách: không tự công khai bucket, không cấp wildcard permission, không bật debug có quyền cao, không tắt xác minh TLS, không cho phép `allow_on_error` và không cấp credential production cho môi trường thử.

Cấu hình vận hành thực tế phải được kiểm chứng; chỉ nhìn template/IaC không chứng minh runtime không drift hoặc không có đường ingress phụ.

### 9.3. Cách xác định lớp có độc lập thực sự

Một lớp độc lập tương đối khi nó có thể giới hạn một kịch bản lỗi của lớp khác **mà không hoàn toàn tin cùng điều kiện dễ bị làm giả**.

Ví dụ:

- API kiểm tra quyền đối tượng bằng dữ liệu nghiệp vụ; DB credential chỉ đủ thao tác cần thiết. Khi có lỗi API, DB có thể ngăn xóa toàn bộ database.
- Gateway kiểm tra token user; service nội bộ kiểm tra workload identity và quyền của job. Khi một header bị giả, service vẫn không thực hiện job sai.
- Ứng dụng giới hạn kích thước upload; worker cũng có giới hạn CPU/RAM/thời gian. Nếu parser chậm hoặc lỗi, resource quota vẫn hạn chế ảnh hưởng.

Ngược lại, ba middleware cùng tin `X-Admin: true` do caller tự gửi không phải ba hàng rào độc lập.

## 10. “Defense in depth” không có nghĩa lặp ba lần cùng một phép kiểm tra

Điểm yếu của thiết kế theo lớp có thể nằm ở **chồng kiểm soát hình thức**: thêm lớp nhưng không thêm thuộc tính bảo vệ, trong khi tăng độ trễ, lỗi cấu hình và khó điều tra.

### 10.1. Minh họa các lớp có giá trị

| Kịch bản | Kiểm soát lớp 1 | Kiểm soát bổ sung | Vì sao bổ sung có ích |
| --- | --- | --- | --- |
| BOLA/IDOR – đọc hồ sơ ngoài tenant | API AuthZ theo object/tenant | DB scoped grants/RLS phù hợp | Giảm rủi ro nếu API có lỗi query hoặc credential bị lạm dụng trong một số phạm vi. |
| Worker bị khai thác qua file | Input/file handling được kiểm soát | Sandbox, IAM ít quyền, egress hạn chế | Hạn chế khả năng leo thang và di chuyển ngang khi parser có lỗi. |
| Thay IAM không đúng quy trình | Phân quyền admin theo hành động | SoD, phê duyệt, policy-as-code và audit | Giảm nguy cơ một người/công cụ tự thay đổi kiểm soát nhạy cảm. |
| Mất dữ liệu do lỗi ứng dụng | Authorization và validation khi xóa | Backup có quyền tách, kiểm tra restore | Cung cấp khả năng phục hồi dù dữ liệu đã bị xóa. |
| DDoS/noisy neighbor | Rate limit ở edge | Quota/pool cho API, DB và worker | Một lớp lọc không tự ngăn cạn downstream resource. |
| Rò token | TLS và tránh log token | Token scope hẹp, hạn phù hợp, cơ chế revoke | Giới hạn ảnh hưởng khi credential vẫn bị lộ. |

### 10.2. Minh họa lớp trùng lặp yếu

Ba lớp cùng kiểm tra `request.headers["X-Trusted"] == "yes"`, nhưng header do client gửi: tất cả cùng dễ sai. Hai WAF có cùng rule, không có ownership hoặc đo false positives, có thể gây chặn nhầm mà không giảm được rủi ro nghiệp vụ. Nhiều module tự viết hàm hash mật khẩu khác nhau có thể làm **tăng độ phức tạp đáng tin cậy** thay vì gia cố phòng thủ.

Câu hỏi kiểm tra: **nếu lớp A sai thì lớp B có nhìn thấy một tín hiệu độc lập hoặc áp một giới hạn quyền khác không?**

### 10.3. Common-mode failure và shared dependencies

Những lớp độc lập trên sơ đồ vẫn có thể phụ thuộc chung vào IdP, PDP, cache role, KMS, configuration service, DNS hoặc control plane. Nếu một nguồn duy nhất phát `tenant_id` sai và tất cả lớp dùng nó không xác minh, các lớp có thể cùng thất bại.

Cần lập bảng phụ thuộc chung, kiểm thử thay đổi chính sách, timeout, cache stale, event không đến và khả năng phục hồi. **Không gọi một lớp là độc lập chỉ vì nó nằm trong một container khác.**

## 11. Thiết kế hợp đồng giữa các lớp và kiểm soát phiên bản

Độ tin cậy của layering phụ thuộc vào **giao diện giữa các lớp**. Giao diện mơ hồ tạo cơ hội cho lớp sau hiểu sai ý nghĩa kết quả của lớp trước.

### 11.1. Quy tắc với identity context

Nếu Gateway đưa `X-Authenticated-User` hoặc thông tin principal xuống API:

- Có cơ chế chứng minh dữ liệu được tạo bởi Gateway đã xác thực, không phải header tự khai của client.
- Gateway loại bỏ header cùng tên do client gửi trước khi gắn context đáng tin.
- Backend chỉ tin identity context từ đường/peer được kiểm soát; direct-origin không được giả mạo.
- Ngữ nghĩa principal, issuer, audience, tenant và scope được mô tả rõ.
- Service-to-service calls và batch jobs có danh tính/ủy quyền riêng; không tự mượn danh tính user.

### 11.2. Quy tắc với quyết định authorization

Một quyết định `ALLOW` phải gắn với subject, action, resource, tenant/context, hiệu lực policy và hạn dùng phù hợp. Đừng cache quyết định chỉ theo user ID hoặc role rồi dùng cho mọi object. Quyền có thể thay đổi khi principal bị thu hồi, resource đổi owner, state đóng hoặc policy cập nhật.

**Complete mediation** nghĩa là mọi lần sử dụng phải chịu kiểm soát hiệu lực; nó không bắt buộc mọi request phải gọi remote PDP nhưng yêu cầu cache, capability hay token không trở thành quyền **vô thời hạn**.

### 11.3. Quy tắc với dữ liệu và event

Các trường `owner_id`, `is_admin`, `approved`, `tenant_id` trong request/message chưa phải bằng chứng quyền. Một lớp cần biết **trường nào là user input, trường nào đã được kiểm chứng, trường nào là trạng thái server-owned**.

Tương tự, approval cho revision 3 không nên được dùng để thực thi revision 4. Tham số `expected_version`, immutable snapshot và conditional write giúp ràng buộc kiểm tra quyền với side effect.

### 11.4. Sơ đồ hợp đồng xuyên biên

```text
Client input
    -> [Edge: bảo vệ kênh / kiểm soát biên]
    -> [Identity: xác thực principal]
    -> [Domain: resource, action, tenant, workflow state]
    -> [Persistence: quyền DB / giới hạn dữ liệu]
    -> [Audit & response]

Không thành phần nào được suy luận:
  "đã ở tầng sau" => "đã có mọi quyền"
  "đã login" => "được xem mọi dữ liệu"
  "đã ở queue" => "job được duyệt"
  "đã qua Gateway" => "mọi header đều đáng tin"
  "đã mã hóa dữ liệu" => "không cần phân quyền"
```

## 12. Fail securely: lỗi một lớp không được biến thành quyền mới

Một kiến trúc có nhiều lớp có thể trở nên **dễ bypass hơn** nếu mỗi lớp thêm một fallback “cho hệ thống tiếp tục hoạt động”.

### 12.1. Ma trận hành vi lỗi

| Sự kiện | Hành vi phù hợp bảo mật | Hành vi nguy hiểm |
| --- | --- | --- |
| Identity provider timeout | Không xác thực được request mới nếu thiếu bằng chứng hợp lệ; phản hồi và retry hợp lý | Xem mọi người là anonymous có quyền cao hoặc tự động bỏ login. |
| Policy service `ERROR` | Không thực hiện hành động nhạy cảm thiếu quyết định ALLOW hợp lệ | Dùng `ALLOW` vô thời hạn từ cache hoặc `allow_internal=true`. |
| Database không tải được owner/tenant | Từ chối cập nhật/đọc dữ liệu không xác minh được | Tin tenant từ request để chọn bản ghi. |
| KMS lỗi | Không trả plaintext qua đường fallback và không chuyển sang khóa hardcode | Tắt mã hóa để “đảm bảo dịch vụ”. |
| Job record bị thiếu/hết hạn | Worker không thực thi message | Tin `approved=true` từ payload queue. |
| Audit pipeline không sẵn sàng | Thực hiện hành vi theo phân loại rủi ro và chính sách audit có căn cứ; giữ tín hiệu lỗi | Im lặng mất mọi bằng chứng hoặc giả định “đã ghi log” khi thực tế chưa ghi. |
| Rate limit/edge proxy lỗi | Áp chính sách availability và chống lạm dụng đã xác định, không mở quyền nghiệp vụ | Vô hiệu AuthZ của service vì Gateway không phản hồi. |
| Credential bị thu hồi | Hành động mới bị từ chối theo semantics/giới hạn thu hồi đã công bố | Chấp nhận token quyền cao mãi vì từng hợp lệ. |

Không phải lỗi nào cũng cần dừng toàn hệ thống. Nội dung công khai có thể vẫn hoạt động khi một policy engine nhạy cảm đang lỗi; một chức năng export riêng tư có thể tạm từ chối. Cần phân loại **tác vụ nào yêu cầu kiểm soát nào** và thiết kế phục hồi phù hợp.

### 12.2. Lưu ý về audit và tính nguyên tử

Một số tác vụ có yêu cầu bằng chứng audit bắt buộc trước khi hoàn tất; những tác vụ khác có thể chấp nhận hàng đợi log bền vững với retry. Nếu ghi audit và side effect ở hai nơi không chung transaction, phải thiết kế cách bảo đảm nhất quán phù hợp như transactional outbox hoặc cơ chế đối soát. Không nên tuyên bố “mọi hành động đã audit” chỉ vì đã gọi `audit.record()` trước khi một network timeout.

### 12.3. Tránh circuit breaker “fail open”

Circuit breaker/timeout giúp cô lập lỗi dependency, nhưng với **authorization, khóa hoặc phê duyệt**, việc tự đổi `ERROR` thành `ALLOW` là không an toàn. Có thể dùng decision cache còn hiệu lực theo một giới hạn đã thiết kế và được chấp nhận, không được tùy tiện kéo dài TTL hoặc bỏ qua scope khi lỗi.

## 13. Các anti-pattern khi tổ chức security architecture theo lớp

| Anti-pattern | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| **Gateway-only security** | Internal API, queue hoặc direct-origin có thể đi vòng; Gateway thiếu ngữ cảnh object. | PEP ở nơi có resource/state, workload authN/AuthZ và data grants. |
| **Client-side authorization** | UI/JavaScript dễ thay đổi; ẩn nút không chặn request. | Server-side authorization và workflow guards. |
| **Mọi service tin cùng header** | Một header giả làm nhiều lớp cùng cho phép. | Xác thực nguồn context; dùng nguồn tenant/role đáng tin và quyền tại resource. |
| **Shared admin credential** | Một service lỗi mở quyền toàn hệ thống. | Identity theo workload, DB/KMS grants tối thiểu. |
| **Dồn mọi bảo vệ vào WAF** | WAF không hiểu owner, approval, IDOR hoặc trạng thái nghiệp vụ. | Domain authorization và secure data access. |
| **Kiểm tra lúc login rồi giữ mãi** | Quyền thay đổi, resource đổi tenant/state. | Decision có hiệu lực, kiểm tra lại trước side effect theo rủi ro. |
| **Queue event là “quyền”** | Message có thể giả, replay, trễ hoặc sai revision. | Job record có thẩm quyền, scope, idempotency, reauthorization. |
| **RLS/DB là lớp duy nhất** | RLS có thể cấu hình sai, có role bypass và không biết workflow. | API authorization, role DB đúng, kiểm thử từng đường. |
| **Lặp control nhưng cùng giả định** | Nhiều layer đều phụ thuộc claim sai nên không có phòng vệ độc lập. | Xác định failure mode riêng và kiểm chứng độc lập tương đối. |
| **Không quản trị đường admin/break-glass** | Một ngoại lệ bỏ qua mọi lớp trở thành lối tắt thường trực. | Quyền có hạn, SoD, approval, audit và hậu kiểm. |
| **Tách quá nhiều service** | Chi phí network/config, policy drift, khó truy vết, thêm điểm lỗi. | Chỉ tách khi boundary và trách nhiệm rõ; đơn giản hóa contract. |
| **Không test đường lỗi** | Fallback, timeout và retry tạo hành vi khác production thường ngày. | Negative/failure/concurrency tests kèm kiểm tra side effect. |

### 13.1. Cách phát hiện sự chồng chéo có hại

Hãy hỏi từng lớp:

1. “Nếu bỏ lớp này, một yêu cầu bảo vệ cụ thể nào không còn được đáp ứng?”
2. “Nó kiểm tra dữ liệu khác hoặc hạn chế quyền khác lớp trước hay chỉ lặp cùng một boolean?”
3. “Có đường nào đi từ caller tới tài nguyên mà không qua lớp này không?”
4. “Nếu lớp lỗi, caller nhận `ALLOW`, `DENY` hay một trạng thái không xác định?”
5. “Ai chịu trách nhiệm cập nhật cả hệ thống khi semantics của permission đổi?”

Một lớp có thể **đáng giữ** dù không chạy trên tất cả request, ví dụ backup và incident response. Quan trọng là mục đích bảo vệ, không phải số lần đi qua.

## 14. Tình huống kiến trúc: công bố điểm và xuất báo cáo đa tenant

Một sản phẩm có `Web UI`, `API Gateway`, `Grade API`, `Grade Store`, `Export Worker`, `Object Storage` và `Admin Tool`. Trước khi cải thiện, nó có những đặc điểm:

- Gateway kiểm tra JWT nhưng Grade API chỉ tin header `X-Role: teacher`.
- `POST /internal/publish-grades` không có authorization vì được cho là chỉ mạng nội bộ gọi.
- Grade API dùng một credential `db_admin` có quyền đọc/sửa điểm mọi tenant.
- Export Worker chỉ kiểm tra message `approved=true`, không đối chiếu job và revision.
- URL tải kết quả được ký hạn dài nhưng sản phẩm hứa thu hồi quyền truy cập gần như tức thì.
- Khi PDP timeout, một middleware trả `ALLOW` từ cache không có hạn.
- Log ghi token và toàn bộ điểm, đội hỗ trợ có quyền xem mọi log.

### 14.1. Phân tích khoảng trống theo lớp

| Lớp | Điểm sai | Cải tiến |
| --- | --- | --- |
| **Edge** | Gateway đúng nhưng bị xem là lớp bảo vệ duy nhất | Kiểm soát ingress và context; không thay quyền ở backend. |
| **Identity** | Tin header do caller tự khai | Xác thực nguồn danh tính; loại header giả; workload identity cho caller nội bộ. |
| **Domain** | Không kiểm tra quyền trên class/tenant và approval | PEP theo subject/action/resource, state/revision guard. |
| **Worker/job** | Tin field `approved` trên message | Lưu job có scope ở nguồn tin cậy, worker đối chiếu trước side effect. |
| **Data** | DB credential quá rộng | Cấp quyền theo service, scoped query/DB policy phù hợp; kiểm tra tenant. |
| **Capability** | URL ký trái với yêu cầu thu hồi | Thiết kế TTL/phạm vi và cơ chế revoke/proxy hoặc điều chỉnh yêu cầu đúng thực tế. |
| **Failure** | PDP timeout làm fail-open | Từ chối hành động thiếu quyết định hợp lệ; hạn hiệu lực cache rõ. |
| **Audit** | Lộ secret và dữ liệu riêng tư | Log tối thiểu đủ điều tra, quyền truy vấn giới hạn, retention/audit hợp lý. |

### 14.2. Kiến trúc cải thiện

```mermaid
flowchart TD
    CLIENT["Client"]
    EDGE["Gateway: TLS, identity boundary"]
    API["Grade API: PEP + domain guards"]
    POLICY["Policy / entitlement"]
    STORE[("Tenant-aware Grade Store")]
    JOB[("Job + approval snapshot")]
    QUEUE[("Export Queue")]
    WORKER["Export Worker: scoped identity"]
    FILE[("Private Export Store")]
    AUDIT[("Audit")]
    ADMIN["Controlled Admin Plane"]

    CLIENT --> EDGE --> API
    API --> POLICY
    API --> STORE
    API -->|"Create authorized job"| JOB
    JOB --> QUEUE --> WORKER
    WORKER -->|"Verify job/revision"| JOB
    WORKER -->|"Scoped read"| STORE
    WORKER --> FILE
    API -.-> AUDIT
    WORKER -.-> AUDIT
    ADMIN -.-> POLICY
```

Sơ đồ có ít nhất bốn quyết định thiết kế đáng kiểm chứng:

1. **Dù Gateway bị vượt**, Grade API vẫn từ chối thao tác ngoài tenant hoặc thiếu approval.
2. **Dù worker nhận message giả**, job/revision và workload policy vẫn ngăn export sai.
3. **Dù service bị lộ credential**, DB/Storage grants có thể hạn chế hậu quả theo scope.
4. **Dù audit/monitoring lỗi**, hành vi của các thao tác nhạy cảm được phân loại theo quy định, không âm thầm cấp quyền.

Không thể khẳng định các lớp “độc lập hoàn toàn” nếu chúng cùng phụ thuộc PDP, DB admin role hoặc KMS. Cần ghi nhận **common-mode failures** và mức ảnh hưởng.

### 14.3. Quy tắc end-to-end

> **Một thao tác không trở thành hợp lệ chỉ vì request đã vượt qua một lớp.** Mỗi lớp chỉ cung cấp bằng chứng cho phạm vi trách nhiệm của nó; lớp sở hữu tài nguyên và side effect phải thực hiện hoặc xác minh toàn bộ điều kiện bảo mật còn liên quan.

## 15. Ma trận kiểm thử xuyên lớp

Kiểm thử layering không chỉ là unit test middleware, mà phải chứng minh **mỗi đường có thể tạo cùng tác động** vẫn bị kiểm soát và những lớp bổ sung giảm hậu quả khi một lớp gặp lỗi.

| ID | Kịch bản trong môi trường kiểm soát | Bằng chứng cần đạt |
| --- | --- | --- |
| `LAY-01` | Giảng viên được phân công xem/cập nhật đúng lớp còn mở | Thành công trong phạm vi và audit phù hợp. |
| `LAY-02` | User không đăng nhập gọi Grade API | Bị từ chối, không có side effect. |
| `LAY-03` | User đăng nhập nhưng biết `grade_id` của tenant khác | Không đọc/sửa điểm chéo tenant. |
| `LAY-04` | Client tự gắn `X-Authenticated-User`, `X-Role` | Header giả không tạo danh tính/quyền. |
| `LAY-05` | Caller mạng nội bộ gọi direct-origin/internal endpoint | Không bypass AuthZ nghiệp vụ. |
| `LAY-06` | User hợp lệ thiếu permission công bố điểm | Không publish dù có token hợp lệ. |
| `LAY-07` | Giảng viên được thu hồi quan hệ nhưng vẫn dùng session/token cũ | Quyền mới phản ánh theo giới hạn revocation đã quy định. |
| `LAY-08` | Bài đã khóa trước lúc cập nhật | State guard/conditional write từ chối, điểm không đổi. |
| `LAY-09` | Approval cho revision 2, payload sửa thành revision 3 | Không thực thi bản chưa được duyệt. |
| `LAY-10` | GraphQL/batch/legacy dùng cùng đường dữ liệu | Chính sách tương đương, không có path bypass. |
| `LAY-11` | Worker có identity hợp lệ nhưng thiếu quyền export | Service hoặc data layer từ chối. |
| `LAY-12` | Worker nhận message tự khai `approved=true` nhưng job chưa duyệt | Không xuất dữ liệu; kiểm tra nguồn job có thẩm quyền. |
| `LAY-13` | Message queue lặp và worker retry | Idempotency, không xuất hoặc công bố nhiều lần ngoài thiết kế. |
| `LAY-14` | Credential DB của Preview Worker thử truy cập Grade DB | Quyền dữ liệu ngăn truy cập trái nhiệm vụ. |
| `LAY-15` | API dùng cache response được tạo bởi tenant A để phục vụ tenant B | Không trả dữ liệu A, kể cả cache hit. |
| `LAY-16` | PDP timeout khi cần quyết định mới | Không `ALLOW` khi thiếu bằng chứng; có telemetry. |
| `LAY-17` | KMS hoặc key retrieval lỗi | Không fallback plaintext hoặc dùng khóa hardcode. |
| `LAY-18` | URL ký hết hạn hoặc bị thu hồi theo chính sách hỗ trợ | Truy cập bị xử lý đúng semantics đã công bố. |
| `LAY-19` | Cache authorization `ALLOW` hết TTL khi liên tục truy cập | Không gia hạn vô hạn nếu chưa tái kiểm tra. |
| `LAY-20` | Một tenant tạo tải export/preview rất lớn | Quota/pool bảo vệ SLO phần còn lại theo kế hoạch thử. |
| `LAY-21` | Log có token giả trong request | Token không bị lưu/trả trái phép ở log/trace. |
| `LAY-22` | Admin sửa policy ngoài quyền hoặc không có approval | Bị từ chối; thay đổi có audit/phê duyệt phù hợp. |
| `LAY-23` | Deploy thêm một API phụ gọi cùng command | Test kiểm tra cùng security objective trên đường mới. |
| `LAY-24` | Một lớp bị cấu hình sai trong sandbox có kiểm soát | Lớp bổ sung có thể giới hạn hậu quả đã định; không overclaim bảo vệ tuyệt đối. |

### 15.1. Đo test theo actor, entry path và trạng thái

Tổ chức test theo các trục:

- **Actor:** user hợp lệ, user thiếu quyền, actor tenant khác, service ít đặc quyền, admin được ủy quyền, actor bị thu hồi.
- **Entry path:** Web/API, GraphQL, direct origin, admin, queue/worker, import, export, cache, storage và batch.
- **Resource state:** mới, đã duyệt, chưa duyệt, bị hủy, đã khóa, đổi owner/tenant, revision đã thay đổi.
- **Failure:** PDP/IdP/KMS timeout, cache stale, network partition, retry/replay, credential thu hồi.
- **Impact:** dữ liệu bị đọc/sửa, job phát ra, file export được tạo, secret bị dùng, latency và audit.

Không cần tạo tất cả tích tổ hợp. Ưu tiên những đường **có thể tạo cùng side effect** và những biên rủi ro cao; nhưng test không được chỉ chạy dưới quyền `admin` vì nó không chứng minh giới hạn của principal ít quyền.

### 15.2. Không chỉ kiểm tra HTTP status

Một response `403` không chứng minh an toàn nếu trước đó hệ thống đã cập nhật DB hoặc publish event vào queue. Với negative tests, cần xác minh:

- Dữ liệu chính, resource version và trạng thái job không thay đổi trái phép.
- Không tạo export/private object hoặc token quyền mới.
- Không gửi sự kiện downstream dẫn tới side effect trễ.
- Không để lộ dữ liệu qua log/trace hoặc error detail.
- Retry và worker xử lý sau vẫn không thực hiện yêu cầu đã bị từ chối.

**Chất lượng kiến trúc theo lớp được kiểm chứng bằng tính đúng của hành vi cuối cùng**, không phải số middleware hiện diện.

## 16. Quy trình thiết kế security layering từng bước

### Bước 1. Viết security objectives có thể đo được

Xác định tài sản, actor, thao tác, điều kiện nghiệp vụ và tác động không được xảy ra. Ví dụ “user A không tải được điểm tenant B dù biết ID”, “worker bị chiếm không sửa được IAM”, “PDP lỗi không tạo `ALLOW`”.

### Bước 2. Vẽ Data Flow Diagram và trust boundaries

Liệt kê Client, Gateway, API, authN, PDP/PEP, database, queue, worker, admin, KMS, cache, logs, backup và đối tác. Đánh dấu nơi **dữ liệu hoặc quyền đi qua miền tin cậy**; không bỏ đường batch, webhook và direct DB.

### Bước 3. Phân vai kiểm soát theo lớp

Với mỗi objective, chỉ ra lớp nào là điểm kiểm tra bắt buộc; lớp nào giảm hậu quả khi điểm đó lỗi; ai sở hữu, nguồn dữ liệu, giới hạn và phép thử. Tránh “Gateway chịu toàn bộ bảo mật” khi quyền nằm ở dữ liệu nghiệp vụ.

### Bước 4. Định nghĩa hợp đồng và ranh giới rõ

Chuẩn hóa semantics của principal, tenant, action, resource, workflow state, `ALLOW/DENY/ERROR`, policy version, token audience, job snapshot, timeout và audit event. Không dùng header hoặc message tự khai làm bằng chứng thẩm quyền.

### Bước 5. Áp least privilege và secure defaults

Tài khoản service, DB role, KMS grants, bucket ACL, NetworkPolicy, secret scope và môi trường phải giới hạn đúng nhiệm vụ. Những đường không được phép mặc định bị từ chối; không tạo cờ `skip_auth` production không kiểm soát.

### Bước 6. Kiểm tra independence và bypass

Giả định một lớp bị vượt hoặc lỗi. Có đường nào khác tới cùng side effect? Kiểm soát bổ sung có tin cùng claim sai không? Credential/key nào có thể mở nhiều vùng? Shared PDP/IdP/DB/KMS lỗi thì chuyện gì xảy ra?

### Bước 7. Thiết kế failure handling và observability

Xác định hành vi fail securely, thời hạn quyết định cache, chặn/giới hạn retry, rollback/compensating action, audit và cách điều tra. Đo chi phí latency, availability và phức tạp để tránh bổ sung layer không có giá trị.

### Bước 8. Kiểm thử nhiều đường rồi review trước triển khai

Chạy positive/negative/failure/concurrency tests trong môi trường kiểm soát, kiểm tra cả side effect. Review thay đổi policy, internal API, data migrations, queue, storage và control plane; có owner cho những rủi ro còn lại.

### Bước 9. Duy trì sau triển khai

Giám sát drift cấu hình, lỗi policy, token revocation, test coverage theo entry path, shared dependencies, sự kiện bị từ chối và quyền dư. Mỗi khi thêm service hoặc đường dữ liệu, cần đánh giá xem có **một lớp mới bị bỏ qua** hay không.

## 17. Chỉ số đánh giá giá trị thực của từng lớp

| Chỉ số | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **Coverage của protected actions** | Tỷ lệ đường API/job/admin/export có PEP và tests | Có đường thực hiện side effect thiếu guard. |
| **Cross-tenant negative-test pass rate** | Kiểm chứng phạm vi dữ liệu được bảo vệ | Một cache/endpoint cho phép đọc tenant khác. |
| **Direct-origin/internal bypass attempts blocked** | Hiệu lực lớp service khi không qua Gateway | Internal API chỉ tin IP/header. |
| **Least-privilege scope** | Quyền thực tế của workload/DB/KMS đối chiếu nhiệm vụ | Shared admin credential hoặc grants quá rộng. |
| **Policy error/fail-open events** | Lỗi và hành vi khi IdP/PDP/KMS bất khả dụng | `ERROR` biến thành `ALLOW` hoặc không có telemetry. |
| **Revocation propagation lag** | Thời gian quyền cũ còn có thể được dùng | Lớp API/cache không phản ánh thu hồi đã cam kết. |
| **p95/p99 request and AuthZ latency** | Chi phí của các layer bảo vệ | Một proxy/PDP thêm bottleneck hoặc gây retry storm. |
| **Shared dependency blast radius** | Một lỗi IdP/PDP/DB ảnh hưởng bao nhiêu chức năng | Hai layer tưởng độc lập nhưng cùng phụ thuộc lỗi. |
| **Time to detect/contain/recover** | Giá trị của quan sát, giới hạn quyền và backup | Không tìm ra ai thao tác hoặc không cô lập được sự cố. |
| **Configuration/policy drift** | Runtime khác với security baseline | Một instance/region có route hoặc credential rộng. |

### 17.1. Ví dụ đánh giá trade-off (số liệu giả định)

Một nhóm thêm bước đánh giá quyền ở Grade API và giới hạn DB role thay vì chỉ kiểm JWT tại Gateway. Trong một benchmark giả định, p95 API tăng từ **110 ms** lên **126 ms** (tăng 16 ms). Đồng thời các phép thử cho thấy direct-origin không thể bỏ qua quyền đối tượng và worker ít quyền không thể update Grade DB.

Kết luận phù hợp là **cơ chế bổ sung đã giúp chặn những kịch bản cụ thể với một chi phí latency đo được**. Không thể tuyên bố “an toàn tuyệt đối”, và cũng không nên bỏ AuthZ chỉ vì latency tăng. Nhóm có thể tối ưu co-location, policy data access, connection reuse và cache có hạn đã được kiểm chứng.

### 17.2. Layering làm tăng chi phí gì?

Mỗi lớp có thể thêm policy, certificate, secret, monitoring, network hop, lịch nâng cấp và yêu cầu hỗ trợ. Nếu một lớp không có owner hoặc test, nguy cơ drift và cấu hình sai tăng. Chọn **số lớp có mục đích rõ**, chuẩn hóa hợp đồng, tránh trùng logic tùy biến và duy trì runbook cho phụ thuộc chung.

## 18. Bài tập thực hành: xây security layering cho nền tảng cấp chứng chỉ

Một hệ thống học tập có `Student Portal`, `Gateway`, `Course API`, `Completion Service`, `Certificate Issuer`, `Delivery Worker`, `Document Storage`, `KMS` và `Analytics`.

Kiến trúc ban đầu:

1. Portal ẩn nút `Issue certificate` cho người chưa hoàn thành nhưng API tin `completed=true` trong body.
2. Gateway xác minh JWT; `/internal/certificates/issue` tin mọi request từ VPC.
3. Certificate Issuer và Delivery Worker cùng có quyền ký chứng chỉ qua KMS.
4. Worker chỉ cần đọc queue rồi tin event `approved=true`.
5. Dữ liệu cá nhân trong QR chứng chỉ được mã hóa biểu diễn Base64 và ghi cả vào log.
6. Một API hỗ trợ dùng credential `db_admin` có quyền xem/sửa mọi tenant.
7. Khi Completion Service timeout, hệ thống tự phát chứng chỉ để “tránh gián đoạn”.
8. Backup của toàn bộ chứng chỉ có thể bị xóa bằng credential của Delivery Worker.

### Yêu cầu

1. Vẽ một sơ đồ lớp với ít nhất năm nhóm trách nhiệm và các trust boundary quan trọng.
2. Viết security objective cho phát hành chứng chỉ và cho quyền riêng tư của dữ liệu người học.
3. Đánh dấu **PEP, PDP, identity source và điểm side effect thực** ở từng đường public, internal và queue.
4. Xác định ít nhất sáu giả định sai, kể cả giả định về Gateway, header, KMS key và Base64.
5. Đề xuất các lớp kiểm soát **bổ sung có giá trị** nhưng không lặp vô ích cùng một logic.
6. Viết ba negative tests, một failure test, một revocation test và một positive test; kiểm tra cả tác động lên KMS/DB/storage.
7. Nêu ba chỉ số bảo mật và hai chỉ số vận hành cần đo trước khi chấp nhận kiến trúc.

### Gợi ý đáp án

| Thiết kế sai | Lớp có trách nhiệm | Cải tiến cần chứng minh |
| --- | --- | --- |
| UI ẩn nút nhưng API tin `completed=true` | Domain authorization/validation | Hoàn thành khóa học được kiểm chứng từ nguồn backend có thẩm quyền. |
| Internal route tin VPC | Workload identity + domain guard | Caller nội bộ không có quyền vẫn không phát hành. |
| Delivery Worker được quyền ký | Least privilege/KMS grants | Chỉ Issuer có quyền ký; Worker gửi email không ký được. |
| Queue tự mang `approved=true` | Job/workflow layer | Đối chiếu job/revision/approval trước side effect. |
| QR Base64 chứa dữ liệu cá nhân | Data privacy/response design | Chỉ công bố dữ liệu được phép, không coi Base64 là mã hóa bảo mật. |
| Support dùng `db_admin` | Data access/IAM | Quyền hỗ trợ giới hạn đúng mục đích/tenant; không tự sửa mọi bản ghi. |
| Completion Service timeout tự cấp | Fail securely | Không phát chứng chỉ khi chưa xác minh điều kiện; có telemetry/retry. |
| Worker xóa được backup | Recovery/data grants | Backup có quyền riêng và cơ chế phục hồi được kiểm thử. |

**Security objective phát hành:** chỉ thành phần được ủy quyền mới cấp và ký chứng chỉ dựa trên điều kiện hoàn thành có thể kiểm chứng, gắn với đúng học viên/khóa học/phiên bản; không có đường public, internal hoặc queue nào bỏ kiểm tra.

**Security objective riêng tư:** người dùng và service không được đọc dữ liệu chứng chỉ riêng của tenant khác chỉ vì biết ID, đường tải hoặc giá trị QR; bản sao trong log, analytics, backup cũng có phân quyền.

**Bộ test:** người chưa hoàn thành gửi `completed=true`; Delivery Worker cố gọi `sign`; user tenant A dùng ID chứng chỉ private của B; Completion Service timeout; thu hồi workload identity của Issuer; một người hoàn thành hợp lệ được phát và xác minh đúng chứng chỉ. Kết quả phải kiểm tra **chữ ký thực, object được tạo, trạng thái DB, event, log và quyền KMS**, không chỉ mã trả về.

**Chỉ số:** coverage các đường issue/download, cross-tenant negative tests, số workload có quyền KMS Sign, p95 issue latency và độ trễ/tỷ lệ lỗi khi Completion Service không sẵn sàng. Lựa chọn cuối cùng cần gắn với security objective và SLO đã đặt.

## 19. Checklist review “Layering trong security architecture”

- [ ] Tài sản, kịch bản đe dọa và security objectives đã được viết trước khi chọn firewall, Gateway, WAF hay service mesh.
- [ ] Đã phân biệt rõ layering với modularity và defense in depth; mỗi lớp có lý do tồn tại riêng.
- [ ] Có sơ đồ luồng dữ liệu và trust boundaries cho cả request tương tác, internal RPC, queue, batch, admin và data copies.
- [ ] Mỗi lớp có owner, hợp đồng đầu vào/đầu ra, nguồn thông tin đáng tin và hành vi khi lỗi.
- [ ] Edge thực hiện kiểm soát biên thích hợp nhưng không được xem là lớp quyết định mọi business permission.
- [ ] Identity context được xác minh, không tin header/claim do client tự gửi.
- [ ] API/domain kiểm tra subject, action, resource, tenant, workflow state và revision ở nơi có ngữ cảnh đủ.
- [ ] PEP có mặt ở mọi đường truy cập hoặc tạo side effect nhạy cảm; không có route legacy/internal/batch bỏ qua.
- [ ] Worker/service có identity và permission hạt mịn; job/queue kiểm chứng bằng record, không tin message tự khai.
- [ ] Quyền của DB/storage/KMS/secret được giới hạn theo chức năng; không dùng credential `admin` chung khi không cần.
- [ ] Những bản sao dữ liệu trong cache, search, analytics, log, backup và export chịu các quy tắc quyền phù hợp.
- [ ] Runtime isolation, network segmentation, quota và sandbox phù hợp threat model; không nhầm khả năng kết nối với quyền nghiệp vụ.
- [ ] Những kiểm soát bổ sung có failure mode khác nhau, không chỉ lặp cùng một header hoặc claim không đáng tin.
- [ ] Đã phân tích shared dependencies như IdP, PDP, DB, KMS, CI/CD và các điểm lỗi chung của nhiều lớp.
- [ ] Khi policy, identity, key hoặc DB lỗi, hệ thống không tự chuyển sang `ALLOW`, bỏ mã hóa hoặc mất kiểm soát job.
- [ ] Có positive/negative/failure/concurrency/revocation tests và kiểm tra side effect cuối cùng trên mọi đường quan trọng.
- [ ] Có metrics về quyền dư, bypass, cross-tenant access, latency, sự cố policy, audit và recovery.
- [ ] Ngoại lệ admin/break-glass được kiểm soát thời hạn, phạm vi, SoD, audit và hậu kiểm.
- [ ] Kiểm tra drift, owner và trách nhiệm cập nhật khi thêm service, endpoint, vendor hoặc dữ liệu mới.

**Kết luận:** Layering trong security architecture không phải việc xếp nhiều hộp hoặc proxy để tạo cảm giác an toàn. Nó là quá trình **gán trách nhiệm bảo vệ đúng vị trí, xác định ranh giới tin cậy, cưỡng chế quyền theo tài nguyên, giới hạn đặc quyền của từng lớp và kiểm chứng hành vi toàn luồng**. Khi kết hợp với modularity và defense in depth, các lớp rõ ràng giúp giảm điểm mù và hạn chế hậu quả của một lỗi, miễn là không có đường bypass, phụ thuộc chung bị bỏ sót hoặc fallback làm mất tính an toàn.
