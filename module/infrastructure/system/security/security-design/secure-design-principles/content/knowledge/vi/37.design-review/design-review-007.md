# Review privilege và data sharing

> **Chương:** Design review  
> **Bài học:** Review privilege và data sharing (rà soát đặc quyền và chia sẻ dữ liệu)  
> **Bối cảnh:** Security Design — Secure Design Principles. Áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt việc **review thiết kế quyền và chia sẻ dữ liệu** với kiểm thử đơn lẻ một endpoint hoặc rà quét cấu hình IAM.
2. Dựng sơ đồ **actor — action — resource — data — trust boundary** cho các luồng đọc, sửa, xuất và chia sẻ dữ liệu.
3. Phát hiện quyền quá rộng, quyền mặc định không an toàn, quyền ngầm qua service account và cơ chế ủy quyền gây confused deputy.
4. Đánh giá tính đúng đắn của authentication, authorization, tenant isolation, data minimization, purpose limitation và vòng đời quyền chia sẻ.
5. Thiết kế các mức kiểm soát đối với internal sharing, cross-team sharing, public link, bên thứ ba, export, batch job và quyền hỗ trợ khẩn cấp.
6. Kiểm tra khả năng thu hồi quyền, thay đổi vai trò, xử lý link đã cấp, cache, queue và các bản sao dữ liệu.
7. Xác định rủi ro còn lại, bằng chứng kiểm thử, owner, tiêu chí phê duyệt và blocker của một design review.
8. Thực hành ghi biên bản review, đánh giá trade-off và chuyển yêu cầu bảo mật thành các acceptance criteria có thể xác minh.

## 1. Review privilege và data sharing là gì?

**Review privilege** là việc xem xét **quyền nào được cấp cho chủ thể nào**, bởi nguồn nào, trong điều kiện nào và với phạm vi tác động bao nhiêu. Chủ thể có thể là người dùng, nhân viên hỗ trợ, ứng dụng, service account, worker nền, plugin, đối tác hoặc một hệ thống tự động.

**Review data sharing** là việc đánh giá **dữ liệu được truyền, sao chép, xuất hoặc cấp quyền truy cập** giữa các miền tin cậy: ai nhận dữ liệu, nhằm mục đích gì, dưới kiểm soát nào, giữ bao lâu và có khả năng thu hồi hoặc xóa đến đâu.

Hai hoạt động liên quan chặt chẽ: một quyền đọc rộng có thể làm lộ toàn bộ dữ liệu khi tài khoản bị xâm nhập; một luồng chia sẻ dữ liệu có thể vô tình cấp cho bên nhận **quyền sử dụng vượt mục đích ban đầu**, ngay cả khi API xác thực đúng.

Ví dụ, một nền tảng học tập có chức năng chia sẻ báo cáo tiến độ cho quản trị viên tenant. Một thiết kế có thể kiểm tra được login nhưng vẫn mắc lỗi:

- Người dùng tenant T9 có thể thay report_id thành báo cáo của T12.
- Một service account tạo báo cáo được cấp quyền đọc cơ sở dữ liệu của mọi tenant.
- File xuất ra được lưu tại object storage với URL có thể đoán hoặc link quá hạn.
- Người nhận có thể tải bản sao không bị kiểm soát sau khi quyền xem bị thu hồi.
- Notification service giữ đường dẫn chứa bearer token và ghi vào log.
- Một tài khoản hỗ trợ có quyền xem mọi dữ liệu khách hàng mà không có phê duyệt hoặc giám sát.

**Kết luận mở đầu:** review tốt không hỏi duy nhất “có login hay không?” mà hỏi **“ai có thể đọc, thay đổi, chia sẻ hoặc suy luận dữ liệu nào qua mọi con đường của hệ thống, kể cả đường lỗi và đường vận hành?”**

### 1.1. Review trước khi triển khai, không chỉ sau sự cố

Kiến trúc thuận tiện nhưng khó thu hồi quyền sẽ gây chi phí sửa đổi lớn nếu chỉ được phát hiện sau khi sản phẩm vận hành. Design review nên diễn ra từ lúc:

- Chọn mô hình tài khoản, tenant, role và ownership.
- Thiết kế API truy cập dữ liệu.
- Chọn object storage, message broker, analytics, logging, vendor.
- Thiết kế export, share link, invitation và quyền hỗ trợ.
- Định nghĩa cache, TTL, backup và dữ liệu sao chép.
- Thêm tính năng cross-tenant hoặc thay đổi loại dữ liệu nhạy cảm.

Review lặp lại khi phạm vi quyền, mục đích chia sẻ hoặc trust boundary thay đổi.

## 2. Các thuật ngữ trọng yếu

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Principal** | Chủ thể được xác minh và được xét quyền: user, service hoặc workload. |
| **Privilege** | Khả năng được phép thực hiện hành động trên tài nguyên trong một phạm vi. |
| **Authorization** | Quyết định cho phép/từ chối dựa trên principal, action, resource và ngữ cảnh. |
| **Least privilege** | Chỉ cấp quyền đủ để hoàn thành nhiệm vụ, không mở rộng hơn cần thiết. |
| **Default deny** | Khi chưa có grant hoặc không xác minh được điều kiện, không cấp quyền. |
| **Data owner** | Vai trò có thẩm quyền quyết định mục đích và chính sách sử dụng dữ liệu. |
| **Data recipient** | Người, tổ chức hoặc service nhận quyền hoặc nhận bản sao dữ liệu. |
| **Trust boundary** | Ranh giới giữa các miền có nguồn tin, quyền và kiểm soát khác nhau. |
| **Delegation** | Một chủ thể cho phép bên khác hành động thay mình trong scope xác định. |
| **Capability** | Bằng chứng/handle để thực hiện hành động cụ thể trên tài nguyên đã định. |
| **Ambient authority** | Quyền có sẵn trong môi trường, không ràng buộc rõ với ý định cụ thể. |
| **Confused deputy** | Service đặc quyền bị bên quyền thấp dẫn dắt làm hành động ngoài phạm vi. |
| **Data minimization** | Chỉ dùng lượng dữ liệu và độ chi tiết cần thiết cho mục đích. |
| **Purpose limitation** | Giới hạn xử lý/chia sẻ theo các mục đích cụ thể và được phép. |
| **Retention** | Thời hạn và chính sách lưu trữ, xóa hoặc biến đổi dữ liệu. |

### 2.1. Phân biệt identity, role, permission và policy

**Identity** trả lời “ai đang gọi?”. **Role** là cách nhóm các quyền theo nhiệm vụ; không phải bằng chứng rằng người có role đó có quyền trên mọi tài nguyên. **Permission** mô tả hành động được phép, ví dụ report.read hay report.export. **Policy** là tập quy tắc kết hợp quyền, đối tượng, trạng thái tài nguyên, tenant, mục đích và bối cảnh.

Một token có claims role=teacher không chứng minh giáo viên đó được quyền xem **mọi học viên của mọi tổ chức**. Domain service vẫn phải kiểm tra quan hệ giữa teacher, class, learner và tenant.

## 3. Mục tiêu review: các bất biến bảo mật

Một buổi review hiệu quả nên bắt đầu bằng **bất biến**: điều bắt buộc vẫn đúng trong mọi đường thực thi hợp lệ và tình huống lỗi có thể dự kiến.

Ví dụ với nền tảng học tập đa tenant:

1. Người dùng T9 không đọc được dữ liệu riêng T12 nếu không có quyền cross-tenant được cấp rõ.
2. Chỉ người có report.export trên báo cáo R7 mới khởi tạo xuất R7.
3. Export worker chỉ đọc tài nguyên thuộc phạm vi job đã được phê duyệt.
4. Không service ít tin cậy nào được dùng khóa quản trị storage để đọc tùy ý.
5. Khi quyền xem bị thu hồi, **truy cập mới** được chặn theo chính sách thời hạn hiệu lực.
6. Share link không tự cấp quyền chỉnh sửa/xóa khi ý định chỉ là xem.
7. Người nhận dữ liệu không có đường chuyển tiếp hoặc export ngoài mục đích được cho phép **nếu hệ thống thực sự có khả năng thực thi hạn chế đó**.
8. Mọi thao tác cấp quyền đặc biệt có thể truy cứu bằng audit.
9. Khi hệ thống không xác minh được quyền, không tự mở quyền để giữ availability.
10. Những bản sao dữ liệu downstream chịu chính sách retention và xử lý yêu cầu xóa phù hợp.

### 3.1. Chuyển bất biến thành câu hỏi kiểm chứng

| Bất biến | Câu hỏi review | Bằng chứng cần có |
|---|---|---|
| Tenant isolation | Request/resource ID bị sửa có làm đọc T12 không? | Negative API test, DB query policy, storage IAM. |
| Least privilege | Worker có thể đọc report không thuộc job không? | IAM test, scoped resource lookup, threat model. |
| Secure sharing | Link có đúng action, audience và TTL không? | API contract, validation, expiry test. |
| Revocation | Khi role đổi, cache/worker/link xử lý thế nào? | State-machine test, TTL, policy decision. |
| Auditability | Có ghi ai cấp quyền và kết quả thực hay chỉ click UI? | Audit event schema, durable outbox/records. |
| Data minimization | Recipient thực sự cần những cột nào? | Data flow inventory và field allowlist. |
| Fail secure | Policy/KMS không hoạt động thì có ai được đọc không? | Chaos/negative test và failure policy. |

Một invariant “không bao giờ lộ bất kỳ dữ liệu nào” vừa không đo được vừa có thể trái chức năng chia sẻ. Hãy xác định **dữ liệu cụ thể, người nhận, điều kiện và ngoại lệ có kiểm soát**.

## 4. Vẽ sơ đồ actor, resource và luồng chia sẻ

~~~mermaid
flowchart LR
    U["Người học / Quản trị tenant"] --> A["Web / API"]
    A --> I["Identity verifier"]
    A --> P["Policy engine"]
    A --> D[("Business DB")]
    A --> O["Outbox / Queue"]
    O --> W["Export Worker"]
    W --> S[("Object Storage")]
    A --> B["Share-link broker"]
    B --> S
    S --> R["Người nhận link"]
    A --> L[("Audit Store")]
    W --> L
    A --> V["Analytics / Vendor"]
    H["Support Operator"] --> A
~~~

Mỗi mũi tên cần gắn thông tin:

- Bên gửi và bên nhận: chủ thể nào kiểm soát hai đầu?
- Dữ liệu: field nào được truyền, độ nhạy, có chứa secret/token không?
- Mục đích: tác vụ nào cần dữ liệu này?
- Quyền: authn/authz được thực thi ở đâu và bởi ai?
- Thời hạn: dữ liệu/link/log nằm lại bao lâu?
- Đường phụ: cache, backup, DLQ, export, debug, support tool, vendor?
- Khi lỗi: dữ liệu bị bỏ, queue lại, trả sai hay lộ qua log?

### 4.1. Không giới hạn review ở API công khai

Những đường thường bị bỏ sót:

1. Admin console và support tools.
2. Job chạy nền, batch import/export, cron, migration.
3. Internal API, service mesh, direct database và object storage.
4. Search index, cache, CDN và bản sao báo cáo.
5. Event bus, dead-letter queue và telemetry.
6. Analytics/BI/warehouse và công cụ SaaS bên thứ ba.
7. Backup, snapshot, sandbox/test dataset.
8. Share link, email attachment và webhook.
9. Hệ thống xử lý yêu cầu chủ thể dữ liệu.
10. Pipeline CI/CD, secrets, artifact và tài khoản vận hành.

Không một sơ đồ nào đảm bảo an toàn nếu chỉ thể hiện đường người dùng thao tác trong UI mà bỏ qua các đường này.

## 5. Kiểm kê privilege: ai có quyền gì?

Lập **privilege inventory** trước khi đánh giá least privilege. Không thể chứng minh quyền tối thiểu nếu không biết các quyền thực tế tồn tại ở application, database, cloud và runtime.

### 5.1. Ma trận actor — action — resource

| Principal | Resource | Read | Update | Export | Grant access | Delete |
|---|---|---|---|---|---|---|
| Learner cùng tài khoản | Tiến độ của chính mình | Có | Theo nghiệp vụ | Có thể giới hạn | Không mặc định | Theo policy |
| Teacher thuộc khóa học | Tiến độ lớp được phân công | Có điều kiện | Có điều kiện | Cần policy | Không mặc định | Không mặc định |
| Tenant admin T9 | Báo cáo của T9 | Có điều kiện | Có điều kiện | Theo role + classification | Theo policy | Theo policy |
| Tenant admin T9 | Báo cáo của T12 | Không | Không | Không | Không | Không |
| Export worker | Report được gắn vào job hợp lệ | Có điều kiện | Không | Thực thi job | Không | Không |
| Notification service | Metadata thông báo | Chỉ cần thiết | Không | Không | Không | Không |
| Support operator | Dữ liệu khách hàng | Mặc định không; truy cập có kiểm soát | Giới hạn | Đặc biệt nhạy cảm | Không mặc định | Không |
| External recipient | Bản chia sẻ riêng đã cho phép | Theo grant | Không mặc định | Theo chính sách | Không mặc định | Không |

Bảng này là **đầu vào để review**, không phải quyết định quyền đầy đủ. Mỗi ô “Có điều kiện” cần chính sách cụ thể: điều kiện nào, nguồn dữ liệu nào, trạng thái tài nguyên nào và bằng chứng nào.

### 5.2. Tách scope của quyền

Một quyền đọc nên được mô tả đủ chi tiết:

~~~text
principal       = teacher:U42
action          = learner.progress.read
resource        = learner:U99 / course:C17
tenant          = T9
relationship    = teacher assigned to C17
data_fields     = completion, score_summary
constraints     = current assignment, course active
purpose         = teaching-support
effect          = allow only if all checks pass
~~~

Không thay toàn bộ mô hình trên bằng teacher.read_all vì sự tiện lợi của backend.

### 5.3. Quyền được cấp trực tiếp và quyền phát sinh

Phải kiểm kê cả:

- Role assignment và group membership.
- Access control lists trên tài liệu.
- Quyền qua ownership, quan hệ lớp/đội/khóa học.
- Cloud IAM trên bucket, queue, KMS và database.
- Scope của OAuth token hoặc workload identity.
- API key, personal access token và service credential.
- Quyền qua delegated job/capability hoặc signed URL.
- Quyền của các tài khoản break-glass, root, support.
- Quyền tự cấp quyền khác, ví dụ role.grant hoặc iam:PassRole.

Một principal không có quyền report.read trực tiếp nhưng có quyền **tự gán role quản trị** có thể tương đương quyền đọc qua đường gián tiếp. Review phải tính đến **khả năng leo thang và ủy quyền**.

## 6. Kiểm tra nguyên tắc đặc quyền tối thiểu

Least privilege cần được áp dụng theo nhiều chiều, không chỉ giảm số role.

| Chiều giới hạn | Câu hỏi | Ví dụ tốt hơn |
|---|---|---|
| **Action** | Service có cần cả read/write/delete? | Chỉ object.read khi tải báo cáo. |
| **Resource** | Có thể chỉ một report hoặc prefix? | report R7 thay vì all_reports. |
| **Tenant** | Có cần truy cập mọi tenant? | Storage/query theo T9. |
| **Data field** | Có cần email, điểm chi tiết, số điện thoại? | Chỉ completion_summary. |
| **Time** | Quyền cần kéo dài bao lâu? | Credential ngắn hạn, JIT khi phù hợp. |
| **Purpose** | Mục đích nào cho phép xử lý? | analytics-learning thay vì general-use. |
| **Environment** | Test có cần production data/secret? | Tách dev/test/prod. |
| **Network** | Process có cần gọi mọi endpoint? | Egress allowlist khi thích hợp. |
| **Delegation** | Có được cấp lại quyền cho bên khác? | Cấm hoặc chỉ cấp tập quyền con. |
| **Volume** | Một lần export cần bao nhiêu bản ghi? | Giới hạn hàng/cột, quota, review. |

### 6.1. Review quyền “*” và quyền cấp quyền khác

Một service account có các quyền:

~~~text
database: read_all
storage: object_*
kms: decrypt_*
identity: impersonate_any_user
~~~

rất khó gọi là least privilege. Chỉ một credential bị lộ có thể khiến đối thủ lấy toàn bộ dữ liệu, giải mã và giả danh người dùng. Cần chia theo workload, hành động, tenant, tài nguyên và trường hợp sử dụng, thay bằng các scoped capabilities khi phù hợp.

### 6.2. JIT access và quyền tạm

Một nhân viên hỗ trợ có thể cần truy cập dữ liệu nhạy cảm để điều tra sự cố. Mẫu **Just-in-Time (JIT)** có thể giảm quyền thường trực:

1. Mặc định không có quyền xem dữ liệu khách hàng.
2. Gửi yêu cầu gồm ticket, tenant, loại dữ liệu và mục đích.
3. Xác minh lý do, phê duyệt độc lập khi cần.
4. Cấp quyền hạn chế theo tác vụ, hết hạn tự động.
5. Ghi audit từng lần dùng; theo dõi hành vi bất thường.
6. Thu hồi và rà soát sau thao tác.

JIT không thay thế giám sát và phê duyệt. Nếu nhân viên có thể tự phê duyệt mọi request hoặc tự kéo dài quyền, lợi ích bị giảm mạnh.

## 7. Authentication không đồng nghĩa authorization

Một token hợp lệ có thể chứng minh user đã xác thực, nhưng không chứng minh user được quyền trên **tài nguyên cụ thể**.

### 7.1. Bẫy tin dữ liệu từ client

~~~python
# Ví dụ KHÔNG an toàn.
def read_report(request):
    user_id = request.json["user_id"]
    tenant_id = request.headers["X-Tenant"]
    report_id = request.json["report_id"]
    return database.read(report_id=report_id, tenant_id=tenant_id)
~~~

Đoạn code không xác minh user, tenant, owner hoặc quyền. Kẻ tấn công có thể đổi id để lấy dữ liệu khác.

### 7.2. Tư duy thực thi đúng

~~~python
# Pseudocode minh họa; phụ thuộc các hàm auth/policy/data đã triển khai.
def read_report(request):
    principal = verify_request_authentication(request)

    report = find_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.read",
        resource=report,
        context={"purpose": "authorized-view"},
    )
    if not decision.allowed:
        audit_authz_decision(principal, report, decision)
        raise Forbidden()

    return project_allowed_report_fields(report, principal)
~~~

Điểm cần review:

- principal đến từ chứng thực đã được xác minh, không tự khai.
- Resource được tải trong tenant đáng tin.
- Quyền được kiểm tra **trên resource thật** trước khi trả dữ liệu.
- Response chỉ gồm các field mà bên nhận được phép thấy.
- Có kiểm tra cả object ID, relation và trạng thái.
- Kết quả lỗi không làm lộ metadata tenant khác trái chính sách.
- Không có endpoint admin, export hoặc batch nào bỏ qua kiểm tra.

### 7.3. BOLA/IDOR và quyền theo đối tượng

**Broken Object Level Authorization (BOLA)** hay lỗi truy cập đối tượng trực tiếp không được kiểm soát (thường gọi IDOR trong nhiều ngữ cảnh) xảy ra khi đổi mã tài nguyên có thể truy cập dữ liệu không thuộc quyền.

Phòng vệ không phải chỉ làm ID khó đoán. Cần thực thi **authorization trên từng đối tượng được truy cập** và kiểm thử bằng nhiều actor/resource/tenant, kể cả API không xuất hiện trên giao diện.

## 8. Trust boundary giữa các service

Trong một hệ phân tán, service A có thể thay người dùng gọi B. Review phải phân biệt:

- **Caller workload:** service nào tạo request.
- **End-user principal:** user nào khởi tạo ý định.
- **Executor:** service nào thực hiện hành động.
- **Delegated authority:** quyền nào đã được ủy quyền, trong bao lâu.
- **Resource ownership:** ai sở hữu resource và policy nguồn ở đâu.

~~~mermaid
flowchart LR
    U["User U42 / T9"] --> A["Report API"]
    A --> P["Policy service"]
    A --> Q["Queue: export job"]
    Q --> W["Export Worker"]
    W --> D[("Report DB")]
    W --> S[("Object Storage")]
    A --> B["Download broker"]
    B --> R["Người nhận"]
    D --> L[("Audit store")]
    W --> L
~~~

### 8.1. Review quyền người dùng truyền qua worker

Một lỗi phổ biến là:

1. API đã xác thực user U42.
2. API gửi message gồm tenant_id, report_id, authorized=true.
3. Worker dùng quyền admin để đọc database mà không đối chiếu job/policy.
4. Bên có thể publish message tự tạo report_id của tenant khác.

Đây là **confused deputy**: worker có quyền mạnh bị điều khiển bằng dữ liệu ít tin cậy. Hướng khắc phục:

- Producer được phép publish topic phải có workload identity và quyền đúng.
- Worker tra job đã commit tại nguồn tin cậy, xác minh tenant/resource/action.
- Hành vi khi quyền user thay đổi trước lúc chạy job phải được quy định.
- Dùng scoped capability hoặc authorization lại theo chính sách.
- Storage IAM giới hạn đường truy cập của worker.
- Không coi boolean authorized trong message là bằng chứng đủ.

### 8.2. Service account không phải quyền người dùng

Một backend xác thực bằng service credential có thể được quyền kết nối tới database, nhưng điều đó không cho phép tự thay mặt mọi user. Cần binding giữa **initiator, action, resource, tenant và operation**. Nếu có token exchange hoặc capability thì phải xác minh audience, scope, expiry và nguồn phát.

## 9. Review data classification và nhu cầu chia sẻ

Chia sẻ an toàn bắt đầu từ việc phân loại dữ liệu và xác định bên nhận **có cần trường dữ liệu đó không**.

Ví dụ:

| Loại dữ liệu | Ví dụ | Câu hỏi review |
|---|---|---|
| Public | Nội dung khóa học công khai. | Có được phép phát hành rộng thật không? |
| Internal | Kế hoạch vận hành nội bộ. | Nhóm nào cần truy cập; có thể chuyển ra ngoài không? |
| Confidential | Email người học, báo cáo nội bộ. | Cần chia sẻ cho ai, trong thời hạn nào? |
| Sensitive | Dữ liệu tài chính, nhận dạng hoặc thông tin nhạy cảm theo bối cảnh. | Có cần phân quyền đặc biệt, giảm chi tiết, mã hóa và audit? |
| Secret/Credential | API keys, private keys, bearer tokens. | Vì sao xuất hiện trong luồng dữ liệu này; có thể loại bỏ hoàn toàn không? |

Tên phân loại thực tế có thể khác theo tổ chức. Mục tiêu là **gắn mỗi loại dữ liệu với kiểm soát và quyền của người nhận**.

### 9.1. Field-level review

Một endpoint export có thể trả:

~~~json
{
  "learner_id": "U42",
  "learner_name": "Ví dụ A",
  "email": "learner@example.test",
  "course_id": "C17",
  "completion_percent": 85,
  "score_detail": [7, 8, 9],
  "support_notes": "..."
}
~~~

Nếu bên nhận chỉ cần số lượng hoàn thành khóa học, việc gửi email, điểm chi tiết và ghi chú hỗ trợ là không cần thiết. Có thể thay bằng:

~~~json
{
  "course_id": "C17",
  "period": "2026-W45",
  "enrolled_count": 320,
  "completed_count": 274
}
~~~

Dữ liệu tổng hợp cũng có thể gây suy luận nếu nhóm nhỏ hoặc có nhiều phép lọc. Phải đánh giá độ chi tiết và bối cảnh.

### 9.2. Không dùng pseudonym để hợp thức hóa xuất quá nhiều

Thay user_id bằng mã giả danh giảm một số rủi ro nhưng không biến toàn bộ lịch sử hành vi thành ẩn danh. Các tổ hợp thời gian, vị trí, khóa học hiếm có thể giúp liên kết/tái nhận dạng. Review data sharing cần xem **cả quasi-identifiers và nguồn dữ liệu phụ trợ**.

## 10. Mục đích xử lý và quyền của bên nhận

Một người được phép xem dữ liệu để hỗ trợ học tập không tự động được phép sử dụng cùng dữ liệu cho tiếp thị hoặc phân tích ngoài mục đích.

Contract chia sẻ nên ghi:

~~~text
Data owner: tenant T9 / learning platform theo phân công trách nhiệm
Recipient: teaching-analytics-service
Purpose: thống kê tiến độ khóa học
Data fields: course_id, period, completion metrics
Exclusions: email, phone, access token, private support notes
Access mode: read-only API hoặc báo cáo tổng hợp
Tenant scope: T9
Retention: theo chính sách được phê duyệt
Onward sharing: chỉ khi có phê duyệt riêng
Audit: recipient, query/export, outcome
Revocation/Deletion: quy trình và giới hạn đã xác định
~~~

Review phải kiểm tra **quyền thực tế của bên nhận** có phù hợp cam kết không. Một điều khoản ghi “không được xuất lại” không tự ngăn người nhận sao chép dữ liệu nếu hệ thống cho tải file.

### 10.1. Share access và transfer copy là hai cơ chế khác nhau

**Cấp quyền xem**: người nhận truy cập nguồn dữ liệu qua API/ứng dụng; hệ thống có thể kiểm tra lại quyền và thu hồi truy cập mới.

**Chuyển bản sao**: người nhận tải xuống/nhận email attachment; bản sao có thể tồn tại ngoài hệ thống. Thu hồi link hoặc tài khoản **không tự xóa được bản sao đã giao**.

Phải mô tả rõ loại chia sẻ nào đang được thiết kế. Nếu hệ thống không thể kiểm soát onward sharing hoặc sử dụng bản sao, cần nêu rủi ro còn lại và các biện pháp tổ chức/hợp đồng phù hợp.

## 11. Các chế độ chia sẻ phổ biến và rủi ro

| Kiểu chia sẻ | Quyền thường cần | Nguy cơ chính | Kiểm soát gợi ý |
|---|---|---|---|
| Người dùng tự xem | read self resource. | IDOR hoặc field bị lộ. | Resource authorization, response projection. |
| Chia sẻ trong team | read trên project/course được cho phép. | Vai trò nhóm quá rộng, membership cũ. | Quan hệ team/resource, revoke và audit. |
| Chia sẻ cross-team | quyền cụ thể theo tài nguyên. | Mở rộng mục đích và người nhận. | Approval, scope, TTL, review. |
| Chia sẻ cross-tenant | exceptional/specific grant. | Rò dữ liệu khách hàng. | Explicit consent/authorization, tenant-bound grant, kiểm thử. |
| Share link | đọc một tài nguyên trong hạn. | Bearer link chuyển tiếp, lộ URL. | Resource/action/TTL, optional identity binding. |
| Public link | truy cập không đăng nhập theo mục đích. | Phát tán công khai ngoài dự kiến. | Opt-in, cảnh báo, giới hạn tài nguyên, expiration. |
| Export | tải tập dữ liệu. | Khối lượng lớn, khó thu hồi bản sao. | Least data, quota, step-up, audit, watermark khi thích hợp. |
| Vendor/API integration | fields và mục đích được thỏa thuận. | Onward sharing, retention, credential leak. | Data contract, token scope, vendor review. |
| Support access | quyền tạm theo ticket. | Nhân viên lạm dụng, thiếu accountability. | JIT, approval, audit, session review. |

Một thiết kế có thể hỗ trợ nhiều kiểu chia sẻ, nhưng cần **điểm ranh giới và hành vi mặc định rõ**. Đừng sử dụng quyền public link mặc định chỉ vì triển khai dễ.

## 12. Đánh giá public link và signed URL

Link chia sẻ thường là một dạng **bearer capability**: ai có link và đáp ứng điều kiện của resource server có thể sử dụng quyền trong hạn.

### 12.1. Câu hỏi cần review

1. Link được phát sau khi xác minh quyền chia sẻ của owner?
2. Quyền là view hay có thể export, edit, delete?
3. Có ràng buộc một resource/object cụ thể?
4. Có TTL và chính sách hạn sử dụng phù hợp?
5. Link có thể được chuyển cho người khác không? Điều đó có đúng mục đích?
6. Có xác thực người nhận hoặc ràng buộc session nếu dữ liệu nhạy cảm?
7. Có cơ chế revoke từng link không, hay chỉ đợi expiry?
8. Link có thể lộ qua access log, referrer, telemetry, email, clipboard?
9. Nếu file bị thay đổi sau lúc link phát, link trỏ version nào?
10. Có chính sách khi owner mất quyền hoặc tài nguyên bị xóa?

### 12.2. Mẫu dữ liệu grant

~~~text
grant_id             G17 (không phải bearer secret)
resource_id          report R7
tenant_id            T9
action               report.read
issuer               share-link-broker
created_by           U42 (đã xác thực)
audience             download-endpoint
recipient_binding    optional; policy-dependent
issued_at            2026-11-07T10:00Z
expires_at           2026-11-07T10:15Z
status               active
max_uses             according to policy
~~~

Nếu dùng signed URL trực tiếp của object storage, khả năng thu hồi trước expiry phụ thuộc cơ chế của provider và cách ký. Không hứa thu hồi từng URL ngay lập tức nếu hệ thống không có đường thực thi tương ứng. **Việc thu hồi link không thu hồi file đã được tải.**

### 12.3. Không đưa token vào log

Share link, pre-signed URL và bearer token có thể chính là quyền truy cập. Chúng không nên xuất hiện nguyên vẹn trong log, trace, crash dump, analytics, ticket hoặc kênh hỗ trợ rộng. Dùng grant_id không mang quyền và sự kiện issuance/redemption để audit.

## 13. Quyền cấp phát và thu hồi chia sẻ

Không chỉ review **ai có quyền đọc** mà còn phải review **ai được phép cấp, mở rộng hoặc thu hồi quyền của người khác**.

### 13.1. Ma trận quản lý chia sẻ

| Action | Điều kiện đề xuất | Rủi ro nếu quá rộng |
|---|---|---|
| share.create | Owner hoặc role được phép trên resource; mục đích hợp lệ. | Bất kỳ user nào tạo public link cho tài liệu riêng. |
| share.extend | Không vượt chính sách và quyền gốc. | Kéo TTL vô hạn hoặc mở thêm recipient. |
| share.transfer_owner | Phê duyệt/điều kiện rõ, audit. | Chiếm quyền tài liệu hoặc vượt tenant. |
| share.revoke | Owner/admin phù hợp hoặc security operations có quyền. | Thu hồi tùy tiện gây gián đoạn hoặc che giấu lạm dụng. |
| share.list | Chỉ các principals được phép xem danh sách grant. | Lộ danh sách người nhận và dữ liệu nhạy cảm. |
| share.export_all | Quyền rất hạn chế, có lý do. | Xuất hàng loạt link/token hoặc dữ liệu. |
| share.change_public | Explicit authorization và cảnh báo. | Đổi private thành public qua default sai. |

### 13.2. Review cả quyền gián tiếp

Một service không có share.create nhưng có quyền sửa ACL database có thể tự cấp quyền đọc. Một nhân viên có quyền đổi owner có thể tự cấp export. Review phải xem **đường dẫn đặc quyền** chứ không dừng ở danh sách endpoints công khai.

### 13.3. Thời điểm thu hồi hiệu lực

Contract cần nói khi revoke:

- Từ chối request mới ngay từ nguồn authoritative?
- Các cache mất bao lâu để cập nhật?
- Grant cũ còn hiệu lực đến TTL không?
- Worker đang chạy có reauthorize không?
- Phiên download đang mở bị ngắt không?
- Bản sao đã giao cho recipient xử lý ra sao?

Không có một lời hứa “thu hồi ngay” áp dụng cho mọi loại tài nguyên và cache. Review phải ghi **ngưỡng độ trễ chấp nhận được** theo mức nhạy cảm.

## 14. Tenant isolation và cross-tenant data sharing

Trong SaaS nhiều tenant, tenant boundary là một trong những điểm quan trọng nhất của review. Một người có thể có tài khoản trong nhiều tenant, nhưng không vì thế mọi dữ liệu của họ được liên kết hoặc xuất chéo mà không có quyền.

### 14.1. Mẫu truy vấn không an toàn

~~~sql
-- Không đủ: lấy report chỉ bằng ID mà không ràng buộc tenant.
SELECT * FROM reports WHERE id = :report_id;
~~~

Một phương án truy vấn có ràng buộc:

~~~sql
-- Minh họa: tenant_id lấy từ ngữ cảnh đã xác minh và authorization
-- theo resource vẫn phải được áp dụng ở tầng phù hợp.
SELECT id, tenant_id, title, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Ràng buộc tenant ở SQL có giá trị nhưng không thay thế kiểm tra role, owner hoặc membership. Có thể dùng row-level security hoặc phân vùng dữ liệu riêng để tăng phòng vệ, nhưng quyền database và mọi đường admin/batch vẫn cần review.

### 14.2. Kiểm thử cross-tenant đầy đủ

- Sửa report_id trong request HTTP.
- Sửa tenant_id ở body/header/query.
- Dùng token hợp lệ T9 với resource T12.
- Gọi trực tiếp internal API bỏ qua gateway.
- Đẩy job tenant T12 vào queue bằng producer không đủ quyền.
- Thử object path của tenant T12 trên storage/CDN.
- Sử dụng share link T9 với resource T12.
- Xuất dữ liệu tổng hợp có lẫn các tenant.
- Khôi phục cache/search index theo tenant sai.
- Chuyển user khỏi T9 rồi dùng capability hoặc cached permission cũ.

### 14.3. Chia sẻ cross-tenant có chủ đích

Một số nghiệp vụ cần liên kết tổ chức, chẳng hạn đối tác đào tạo chia sẻ kết quả với doanh nghiệp trả phí. Đó là ngoại lệ **có chính sách cụ thể**:

- Data owner của nguồn được xác định.
- Scope dữ liệu và đối tượng nhận rõ.
- Người có quyền phê duyệt được định danh.
- Mục đích, thời hạn, onward sharing được đánh giá.
- Token/grant không vượt phạm vi giao.
- Mọi truy cập được audit và có quy trình xử lý khi kết thúc hợp đồng.

Không triển khai bằng cách tắt tenant filter cho toàn bộ endpoint.

## 15. Export và bulk data access

Quyền đọc một bản ghi không nhất thiết bao hàm quyền xuất **hàng triệu bản ghi**. Bulk export có phạm vi tác động lớn, khó thu hồi và thường tạo bản sao ở hệ thống khác.

### 15.1. Review checklist riêng cho export

1. Người dùng có quyền export hay chỉ view?
2. Dữ liệu xuất có cần tất cả field hoặc toàn bộ thời gian?
3. Có giới hạn tenant, report, class, date range, row count không?
4. Có step-up authentication hoặc approval với dữ liệu nhạy cảm?
5. Export được ghi vào object storage với quyền và TTL thế nào?
6. Có chia link tải cho đúng recipient hay trả secret storage rộng?
7. Có rate limit và chống mass enumeration?
8. Có audit ai tạo, ai tải, outcome, số dòng và mục đích?
9. Retention file tạm ra sao?
10. Có cơ chế xử lý xóa/thu hồi file và bản sao theo khả năng hệ thống?
11. Khi policy engine hoặc KMS lỗi có fail closed không?
12. Worker và support account có quyền đọc chéo tenant không?

### 15.2. Trạng thái export là một contract

~~~text
REQUESTED -> AUTHORIZED -> QUEUED -> RUNNING -> COMPLETED
                      \                    -> FAILED
                       -> CANCELLED
~~~

Hợp đồng cần phân biệt:

- **Accepted/Queued**: yêu cầu đã được ghi theo bảo đảm nhất định.
- **Completed**: output đã tạo và được kiểm chứng theo tiêu chí đã định.
- **Downloaded**: có ghi nhận một lần tải, không chắc người nhận đã sử dụng hay xóa.
- **Revoked**: quyền truy cập mới bị chặn theo cơ chế thực tế.

Không báo Completed ngay khi enqueue và không coi việc xóa link là xóa mọi bản sao.

## 16. Queues, workers và quyền sống lâu hơn request

Một tác vụ bất đồng bộ có thể chạy nhiều phút sau yêu cầu. Quyền của user, trạng thái tài nguyên và chính sách có thể thay đổi.

### 16.1. Hai mô hình review

| Mô hình | Cách kiểm soát | Đánh đổi |
|---|---|---|
| **Reauthorize khi thực thi** | Worker đọc job đã commit và kiểm tra lại policy/resource ở thời điểm chạy. | Phụ thuộc policy service và khả năng truy cập trạng thái mới. |
| **Scoped capability đã phê duyệt** | Job gắn capability giới hạn resource/action/tenant/expiry/operation. | Cần bảo vệ signer, chống replay và định nghĩa revoke. |

Cả hai đều tốt hơn việc worker giữ nguyên user bearer token lâu dài hoặc tin message có trường authorized=true.

### 16.2. Review nguồn message

Queue không tự chứng minh producer có quyền nghiệp vụ. Consumer cần:

- Giới hạn principal được publish từng topic.
- Xác minh schema, source context và job record.
- Kiểm tra tenant/resource/action trước tác động.
- Idempotency cho duplicate delivery.
- Phòng chống replay hoặc stale event khi cần.
- Không đưa secret hoặc toàn bộ dữ liệu nhạy cảm vào message không cần thiết.
- Bảo vệ dead-letter queue và các bản sao retry.

### 16.3. Failure behavior

Nếu worker không truy vấn được policy service, không tự mở quyền. Có thể hoãn job, chuyển trạng thái chờ, retry với backoff và báo lỗi rõ. Một thao tác audit bắt buộc có thể cần lưu bền trước khi commit; cần phân biệt với notification có thể retry sau khi nghiệp vụ đã thành công.

## 17. Rủi ro confused deputy trong chia sẻ dữ liệu

**Confused deputy** là tình huống component có quyền mạnh bị một caller quyền thấp khiến nó sử dụng quyền trái phạm vi. Đây là anti-pattern điển hình khi tích hợp nhiều service.

### 17.1. Ví dụ

Một preview-service có storage credential đọc mọi tenant. Người dùng T9 gửi:

~~~json
{
  "object_key": "tenant/T12/reports/private.pdf",
  "format": "preview"
}
~~~

Nếu service tin object_key do client tự chọn, nó có thể vô tình trả dữ liệu T12 dù client không có storage credential.

### 17.2. Cách review và thiết kế lại

- Client chỉ chọn resource ID, không tùy ý chỉ định internal storage path.
- Domain API tải resource được scope tenant và kiểm tra quyền.
- Preview-service nhận scoped capability/read-only reference gắn resource đã xác minh.
- Storage IAM giảm quyền; có thể ràng buộc prefix/object khi phù hợp.
- Không để đường bypass qua CDN, URL trực tiếp hoặc API nội bộ.
- Test với ID resource sai tenant, path traversal, redirect và object substitution.

Điểm mấu chốt là **dịch vụ có quyền mạnh không được lấy ý định của caller làm quyền đã được cấp**.

## 18. Chia sẻ dữ liệu với vendor và đối tác

Dữ liệu có thể được truyền qua API, webhook, file export, email hoặc các công cụ analytics. Tất cả đều là data sharing, kể cả khi tổ chức không gọi đó là “tính năng chia sẻ”.

### 18.1. Bộ câu hỏi bắt buộc

- Vendor có thực sự cần những field này không?
- Có dữ liệu cá nhân, dữ liệu khách hàng hoặc secret trong payload?
- Mục đích sử dụng và các bên xử lý tiếp theo là gì?
- Vendor lưu dữ liệu ở đâu, trong bao lâu, có quyền onward sharing không?
- Credential và webhook signing secret được lưu, xoay, thu hồi thế nào?
- Bên nhận có thể trả callback tạo side effect nhạy cảm không?
- Có cơ chế xác minh chữ ký, chống replay và đối chiếu trạng thái?
- Có cách ngừng chia sẻ và xử lý dữ liệu đã chuyển không?
- Có backup/export/log của vendor cần đưa vào rủi ro còn lại không?
- Ai chịu trách nhiệm sự cố dữ liệu và truyền thông theo quy trình?

### 18.2. Webhook không phải nguồn quyền mặc định

Một callback payment.completed hoặc report.shared có thể được ký hợp lệ bởi vendor, nhưng ký hợp lệ chỉ xác nhận **nguồn đã phát thông điệp** theo mô hình khóa. Domain service vẫn phải xác minh:

- Event có thuộc giao dịch/tài nguyên của tenant này không?
- Trạng thái nghiệp vụ đã commit được lưu ở đâu?
- Event có trễ, trùng hoặc replay không?
- Action phía sau có cần permission riêng không?
- Vendor có thể ra lệnh cấp role hoặc public access không? Nếu không thì reject.

## 19. Privacy by design trong data sharing review

Quyền xem hợp lệ không có nghĩa phải xuất mọi dữ liệu. Review kết hợp cả **security** (ai truy cập được) và **privacy** (dữ liệu được xử lý đúng mục đích và tối thiểu hay chưa).

### 19.1. Các quyết định cần làm rõ

- Dữ liệu thô có cần thiết không hay chỉ cần tổng hợp?
- Có thể dùng pseudonym theo purpose thay raw user ID?
- Có thể giảm độ chính xác thời gian, vị trí, hoặc nhóm đối tượng?
- Các trường tự do có thể chứa PII ngoài dự kiến không?
- Bên nhận có thể ghép với nguồn dữ liệu khác để tái nhận dạng không?
- Khi kết thúc mục đích, dữ liệu được xóa, tổng hợp, giữ lại theo nghĩa vụ nào?
- Có quy trình xử lý yêu cầu truy cập/xóa/sửa dữ liệu theo phạm vi pháp luật áp dụng không?

### 19.2. Không đánh đồng mã hóa với giới hạn quyền

Mã hóa dữ liệu khi lưu và khi truyền là lớp bảo vệ quan trọng nhưng không tự đảm bảo người có quyền giải mã hoặc API quyền rộng không đọc quá mức.

Tương tự, masking trên UI không bảo vệ dữ liệu nếu export API hoặc browser network response vẫn chứa field gốc. Cần thực thi chính sách ở **nguồn cung dữ liệu và mọi điểm xuất**.

## 20. Data lifecycle và quyền sau khi chia sẻ

Bất kỳ luồng chia sẻ nào cũng tạo yêu cầu vận hành sau thời điểm “send”.

~~~mermaid
flowchart LR
    C["Xác định mục đích và data scope"] --> G["Phê duyệt và cấp grant"]
    G --> T["Truyền/chia sẻ"]
    T --> U["Bên nhận sử dụng"]
    U --> R{"Hết hạn / revoke / xóa?"}
    R -->|Revoke| V["Chặn quyền truy cập mới"]
    R -->|Delete| D["Xóa hoặc xử lý bản sao theo phạm vi kiểm soát"]
    R -->|Keep| K["Kiểm tra retention và quyền"]
    V --> A["Audit + reconciliation"]
    D --> A
    K --> A
~~~

### 20.1. Các vị trí chứa bản sao cần kiểm kê

| Nơi dữ liệu có thể tồn tại | Nguy cơ | Biện pháp |
|---|---|---|
| Business DB | Dữ liệu gốc/phiên bản cũ. | Authorization, retention, audit. |
| Search index | Index chứa field không còn được phép. | Scope filter, cập nhật xóa, rebuild theo policy. |
| Cache/CDN | Nội dung còn sau revoke. | TTL, invalidation, cache keys phân tenant. |
| Object storage | File export lâu dài. | Lifecycle, private ACL, signed URL giới hạn. |
| Queue/DLQ | Payload chứa PII/token. | Minimize, access control, encryption, retention. |
| Analytics/BI | Tập dữ liệu thứ cấp dễ ghép. | Purpose scope, field allowlist, access review. |
| Logs/traces | Raw request, link, secret. | Redaction/allowlist, bảo vệ và thời hạn giữ. |
| Backup | Dữ liệu đã xóa ở bản hoạt động vẫn tồn tại. | Backup retention và restore procedure. |
| Vendor | Khó trực tiếp thu hồi. | Data agreement, deletion workflow và kiểm toán khả thi. |
| Thiết bị recipient | Bản sao đã tải. | Cảnh báo giới hạn kỹ thuật, quy trình sử dụng có trách nhiệm. |

### 20.2. Review yêu cầu xóa

Khi người dùng yêu cầu xóa hoặc một hợp đồng chia sẻ kết thúc:

1. Xác minh requester và căn cứ xử lý.
2. Xác định datasets, grants, exports và recipients liên quan.
3. Phân biệt tài nguyên nguồn với các bản sao downstream.
4. Áp dụng yêu cầu xóa/giữ theo nghĩa vụ pháp lý và chính sách thực tế.
5. Xử lý cache, index, queue, object, vendor và backup theo khả năng đã định.
6. Theo dõi kết quả, phần chưa hoàn thành và đối soát.
7. Ghi audit thực thi, tránh tuyên bố “đã xóa hết” khi không có bằng chứng.

## 21. Quyền đặc biệt, hỗ trợ khẩn cấp và break-glass

Một sản phẩm cần hỗ trợ khách hàng nhưng cũng phải tránh việc support có quyền đọc mọi thứ thường trực.

### 21.1. Mô hình review

~~~text
Normal support:
  Không mặc định đọc được nội dung nhạy cảm của tenant.

JIT access:
  Request -> verify ticket -> approval -> scoped temporary access
  -> privileged action -> audit -> expiry/revoke.

Break-glass:
  Dành cho tình huống thực sự khẩn cấp, đã quy định trước.
  Có xác thực mạnh, giới hạn thời gian, thông báo/giám sát,
  phê duyệt hoặc review độc lập theo mức rủi ro và khả năng vận hành.
~~~

### 21.2. Câu hỏi khi review

- Ai có thể kích hoạt break-glass?
- Có thể tự phê duyệt và tự che giấu audit không?
- Quyền khẩn cấp có hạn trong tenant hoặc resource không?
- Có giới hạn khi policy service unavailable không?
- Những hành động nào được phép (read, export, role change, delete)?
- Có cảnh báo tới người giám sát và truy vết sau sự cố?
- Có quy trình kết thúc và vô hiệu hóa credential không?

Một “nút hỗ trợ” giấu trong UI nhưng backend cho support impersonate mọi user mà không kiểm tra là một rủi ro kiến trúc lớn.

## 22. Review thay đổi quyền qua thời gian

Các hệ phân tán không luôn nhìn thấy cùng một chính sách tại cùng một thời điểm. Cached roles, signed capabilities và job chờ có thể tiếp tục tồn tại sau khi quyền đã thay đổi.

### 22.1. Những điểm cần thống nhất

| Thay đổi | Câu hỏi |
|---|---|
| User rời tenant | Session, token và cache quyền bị vô hiệu trong bao lâu? |
| Teacher không còn dạy khóa học | Các báo cáo/capability đã cấp còn dùng được không? |
| Owner thu hồi share link | Redemption endpoint biết revoke khi nào? |
| File đổi classification | Các link cũ có cần chặn ngay và kiểm tra lại? |
| Job đã enqueue | Reauthorize tại thời điểm thực thi hay giữ scoped grant có hạn? |
| Role bị hạ | Quyền ủy quyền tiếp đã cấp có còn hợp lệ? |
| Signing key bị lộ | Có kế hoạch rotate/deny token cũ và đánh giá phạm vi? |
| Tenant bị khóa | Search index, CDN, storage và worker có chặn tương ứng không? |

### 22.2. Khả năng xử lý stale authorization

- TTL cache đủ ngắn và có invalidation khi cần.
- Security-sensitive operations kiểm tra lại nguồn authoritative theo risk tier.
- Scoped capability có expiry, audience, resource, nonce hoặc trạng thái revoke theo thiết kế.
- Phân biệt quyền khởi tạo job với quyền chạy job.
- Không dùng quyết định allow cũ làm chứng cứ vô thời hạn.
- Kiểm thử các trạng thái race khi quyền thay đổi cùng lúc với request.

## 23. Anti-patterns khi review privilege và sharing

**“Đã đăng nhập là có quyền.”** Authentication không thay authorization.

**“Role admin có quyền mọi tenant.”** Admin có thể là admin của một tenant, không phải toàn platform.

**“ID tài nguyên không đoán được nên an toàn.”** ID khó đoán không thay resource authorization.

**“Gateway đã check rồi.”** Domain service vẫn cần kiểm tra quyền tài nguyên và các đường bypass.

**“Service nội bộ đáng tin.”** Workload có thể bị chiếm quyền và có quyền quá rộng.

**“Message authorized=true nghĩa là có quyền.”** Consumer phải biết nguồn đáng tin, resource và policy còn hiệu lực.

**“Share link chỉ là URL.”** Bearer URL có thể là chứng từ quyền; log hoặc chuyển tiếp có thể gây lộ.

**“Thu hồi link tức là thu hồi dữ liệu.”** Bản sao đã tải không thể tự động xóa.

**“Chúng tôi mã hóa nên không lo chia sẻ.”** Bên được phép giải mã vẫn có thể truy cập quá mức.

**“Pseudonym là anonymous.”** Thuộc tính hiếm và dữ liệu phụ trợ vẫn cho phép suy luận.

**“Ẩn nút trên UI là đủ.”** API, batch và worker vẫn có thể gọi hành động.

**“Cho phép export để tiện hỗ trợ.”** Quyền bulk export cần đánh giá riêng với view.

**“Mọi việc sẽ được audit.”** Audit không chặn cấp quyền sai; và phải lưu outcome thực, không chỉ click.

**“Policy engine lỗi thì tạm allow.”** Fail open trái chính sách có thể tạo lỗ hổng nghiêm trọng.

**“Unknown role/action sẽ dùng default.”** Giá trị không biết về quyền phải được xử lý an toàn, không mặc định cấp rộng.

## 24. Quy trình design review từng bước

Một review có cấu trúc giúp tránh tranh luận cảm tính.

~~~mermaid
flowchart TD
    S["Xác định thay đổi và tài sản"] --> F["Data-flow + privilege inventory"]
    F --> T["Threat model + trust boundaries"]
    T --> P["Review policy, tenant, sharing"]
    P --> V["Negative tests + evidence"]
    V --> R{"Rủi ro còn lại chấp nhận được?"}
    R -->|Không| C["Block / redesign / mitigate"]
    C --> P
    R -->|Có| A["ADR + owner + sign-off"]
    A --> M["Monitor và review khi thay đổi"]
~~~

### 24.1. Bước 1 — Xác định scope

- Tính năng nào thay đổi?
- Tài sản nào được đọc/sửa/xuất/chia sẻ?
- Thành phần nào nhận quyền mới?
- Có thay tenant boundary, recipient, vendor, retention hoặc security classification?
- Những đường nào không thuộc phạm vi review này và vì sao?

### 24.2. Bước 2 — Kiểm kê actors, privileges và data

Tạo privilege matrix và data flow. Ghi các quyền hiệu lực thực tế từ IAM, group, ACL, policy, DB và service accounts.

Đối với từng đường chia sẻ, ghi: **nguồn → đích → fields → purpose → authn/authz → TTL/retention → owner → audit → failure behavior**.

### 24.3. Bước 3 — Đặt giả định bị tấn công

Ít nhất cân nhắc:

- Client sửa ID, role, tenant hoặc request body.
- Token hợp lệ nhưng không đúng audience/resource.
- Service nội bộ bị chiếm quyền.
- Bên nhận chuyển tiếp share link.
- Export worker bị gửi job giả hoặc lặp.
- Policy/KMS/identity provider bị timeout.
- Quyền bị thu hồi giữa hai bước.
- Dữ liệu được sao chép sang analytics/vendor.
- Người hỗ trợ dùng quyền sai mục đích.

### 24.4. Bước 4 — Đưa kiểm soát vào kiến trúc

Áp dụng defense in depth ở nhiều lớp:

- Resource authorization tại domain API.
- Tenant filter và controls ở data layer.
- IAM hẹp ở storage/KMS/queue.
- Scoped credential/capability cho công việc tạm.
- Data minimization ở producer và export.
- Audit và detection riêng cho thao tác nhạy cảm.
- Fail secure cho lỗi xác minh quyền.
- Lifecycle cho grants, caches và bản sao.

### 24.5. Bước 5 — Thu thập bằng chứng

Một kết quả “team nói đã làm” không phải bằng chứng đủ. Cần:

- API contract và state diagram.
- Test matrix có kết quả pass/fail.
- Trích chính sách/permission scope đã được kiểm chứng.
- Mẫu audit schema và cách lưu bền.
- Evidence về IAM deny khi truy cập ngoài tenant.
- Kiểm thử timeout, revoke, duplicate, cross-tenant.
- Kế hoạch vận hành, rollback và xử lý sự cố.

### 24.6. Bước 6 — Ra quyết định và theo dõi

Quyết định có thể là:

- **Approved:** đủ bằng chứng, rủi ro còn lại được ghi nhận.
- **Approved with conditions:** có hạng mục bắt buộc hoàn thành trước mốc xác định.
- **Blocked:** còn lỗi nghiêm trọng hoặc thiếu kiểm soát thiết yếu.
- **Needs clarification/review:** dữ kiện hoặc bằng chứng chưa đủ, chưa thể kết luận.

Không coi approval là bảo đảm hệ thống không còn lỗ hổng. Review cần trigger kiểm tra lại khi phạm vi quyền, recipient, vendor hoặc cơ chế lưu trữ thay đổi.

## 25. Risk register và tiêu chí blocker

### 25.1. Mẫu ghi nhận phát hiện

~~~text
Finding ID: PRIV-07
Title: Export worker can read all tenants
Asset: Confidential tenant reports
Threat: Compromised or confused worker reads another tenant
Affected flow: Queue -> Export Worker -> Database/Object Storage

Evidence:
  - IAM role has storage read across all tenant prefixes
  - Job payload tenant_id is not verified against committed job
  - Cross-tenant negative test fails

Impact: Potential disclosure across tenants
Likelihood factors: untrusted job parameters; privileged worker account
Risk rating: High (example; subject to organizational methodology)

Required fixes:
  - Validate job/source/tenant/resource binding
  - Restrict worker IAM or use scoped capability
  - Add cross-tenant/forged-job tests
  - Add alerting for denied/mismatched accesses

Owner: Reporting Platform
Due: Before enabling export feature
Gate: BLOCK until tests and controls pass
Residual risk: If worker identity is compromised, limited in-tenant impact
~~~

### 25.2. Khi nào nên chặn triển khai?

Các ví dụ blocker thường gặp:

- Người dùng đọc/ghi dữ liệu tenant khác.
- Public sharing mặc định bật cho dữ liệu nhạy cảm mà không có chính sách.
- Khóa quản trị bị gửi cho browser hoặc plugin không tin cậy.
- Export worker có quyền không giới hạn và tin trực tiếp user-controlled path.
- Không có authorization theo resource cho thao tác nhạy cảm.
- Một đường lỗi chuyển policy decision unknown thành allow.
- API để nhân viên tùy ý impersonate khách hàng không kiểm soát.
- Chia sẻ dữ liệu nhạy cảm với vendor khi mục đích, quyền và phạm vi không xác định.
- Không có cơ chế thu hồi hoặc giới hạn grant dù nghiệp vụ yêu cầu rất nghiêm.
- Không thể cung cấp bằng chứng kiểm thử cho bất biến thiết yếu.

Mức độ blocker phụ thuộc tài sản, môi trường và risk appetite được ủy quyền. Một ngoại lệ phải được phê duyệt có căn cứ; không chỉ ghi “chấp nhận rủi ro” mà thiếu owner và thời hạn.

## 26. Case study: báo cáo tiến độ cho quản trị tenant

**Bối cảnh:** Nền tảng học tập phục vụ tenant T9 và T12. Mỗi tenant có learners, teachers, tenant admins. Tenant admin được xuất tiến độ học viên trong tổ chức. Nhóm sản phẩm muốn hỗ trợ share link cho một đối tác đào tạo.

### 26.1. Thiết kế ban đầu

~~~text
API POST /reports/export
Request body: { tenant_id, report_id, include_all_fields }

Backend:
  - Chỉ kiểm tra user đã đăng nhập
  - Truyền tenant_id và report_id vào queue
Worker:
  - Dùng DB account có quyền đọc tất cả reports
  - Tin tenant_id từ message
  - Ghi file vào bucket chung
Notification:
  - Gửi signed URL không có hạn ngắn
  - Log toàn bộ URL
~~~

### 26.2. Phát hiện từ review

| ID | Phát hiện | Hậu quả |
|---|---|---|
| F1 | Tenant ID do client tự khai. | Nguy cơ cross-tenant access. |
| F2 | Không có report.export authorization trên resource. | Mọi user đã login có thể export. |
| F3 | Worker dùng quyền đọc mọi tenant và tin queue payload. | Confused deputy, blast radius lớn. |
| F4 | include_all_fields không có policy dữ liệu. | Rò PII không cần thiết. |
| F5 | URL tải file quá rộng/dài và bị ghi log. | Lộ bearer link và dữ liệu. |
| F6 | Chưa có quy trình revoke/expiry và retention export. | Bản sao tồn tại lâu, quyền cũ còn dùng được. |
| F7 | Chưa có audit who/what/why và outcome. | Khó điều tra và truy cứu. |

### 26.3. Thiết kế cải thiện

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant A as Report API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant B as Download Broker
    participant S as Storage
    U->>A: Export report R7
    A->>A: Verify U, tenant, request
    A->>D: Load R7 within verified tenant
    D-->>A: Report metadata and classification
    A->>P: Authorize report.export on R7
    P-->>A: Allow or deny
    alt Allow
        A->>D: Commit scoped job + outbox + audit
        A-->>U: 202 accepted + operation_id
        D->>Q: Relay committed job event
        Q->>W: Deliver (may repeat)
        W->>W: Verify job, tenant, authz and idempotency
        W->>S: Store minimized export with scoped IAM
        W->>D: Commit completed outcome
        U->>A: Request download
        A->>P: Recheck download permission
        P-->>A: Allow or deny
        A->>B: Mint scoped, short-lived read grant
        B-->>U: Limited download capability
    else Deny
        A-->>U: No export job
    end
~~~

Các điểm kiểm soát:

1. **Report API** lấy principal và tenant từ nguồn xác minh, không tin request body.
2. **Policy** phân biệt report.view, report.export và share.create.
3. **Data layer** luôn ràng buộc report vào tenant và classification.
4. **Queue/worker** xác minh job đã commit; idempotent và không tin boolean authorized.
5. **Storage** có IAM hẹp; file export được lưu giữ theo lifecycle.
6. **Download broker** cấp grant riêng sau quyền download, giới hạn action/resource/TTL.
7. **Audit** ghi issuance, export, redemption, deny và thay đổi grant theo quyền.
8. **Bên ngoài** chỉ nhận dữ liệu tối thiểu với chính sách purpose, retention và onward sharing.

### 26.4. Thử nghiệm bắt buộc

- User T9 sửa tenant_id sang T12.
- User role learner thử gọi report.export.
- Worker nhận event với report_id không trùng committed job.
- Producer không được phép gửi job vào queue.
- Role bị thu hồi trước khi worker chạy.
- Share link hết hạn hoặc bị revoke.
- Sử dụng grant tải R7 cho R8.
- Export file chứa field support_notes không được phép.
- Tạm ngắt policy engine/KMS rồi thử export.
- Notification log có/không chứa signed URL.
- Cross-tenant object path bị storage IAM từ chối.
- Retry API sau timeout không tạo hai lần export.
- Dữ liệu trong cache/search index sau khi nguồn revoke/xóa.

Đánh giá cả response API, side effect DB/storage và audit. Một test chỉ kiểm tra status code không chứng minh dữ liệu không bị xuất sai.

## 27. Kiểm thử, metrics và evidence review

### 27.1. Ma trận kiểm thử tối thiểu

| Nhóm | Test | Kết quả kỳ vọng |
|---|---|---|
| Authentication | Gọi API không có/sai token. | Không cấp quyền cần xác thực. |
| Authorization | User có role nhưng không có quyền trên R7. | Deny đúng resource. |
| BOLA/IDOR | Đổi ID sang resource người khác. | Không lộ dữ liệu. |
| Tenant isolation | T9 cố truy cập T12 qua API/worker/storage. | Deny ở các ranh giới liên quan. |
| Privilege escalation | Actor tự sửa is_admin/owner. | Dữ kiện tự khai bị bỏ qua. |
| Delegation | Service B sử dụng token/capability sai audience. | Deny. |
| Share link | Sai resource, action, TTL, status. | Không truy cập trái quyền. |
| Revocation | Thu hồi role/grant rồi gọi lại. | Hành vi theo SLA thu hồi đã cam kết. |
| Export | Bỏ trường PII không cần thiết. | Output chỉ chứa fields cho phép. |
| Async worker | Job duplicate, delayed, forged. | Không side effect trái scope/lặp. |
| Fail secure | Policy/KMS unavailable. | Không fail open. |
| Vendor | Webhook giả, sai chữ ký, replay. | Reject hoặc xử lý idempotent. |
| Logs | Payload chứa bearer link/token. | Secrets bị loại, không lộ qua log. |
| Lifecycle | Xóa export/cache/index. | Hoàn tất theo policy và ghi trạng thái. |
| Support | JIT hết hạn, thiếu ticket/approval. | Deny, audit. |

### 27.2. Metrics và tín hiệu cần quan sát

- authz_denied_total theo action và service.
- cross_tenant_mismatch_total và object_access_denied_total.
- privileged_access_granted_total theo reason/role.
- share_links_created, revoked, expired và redeemed.
- public_link_exposure_warnings hoặc detection theo policy.
- exports_created_total theo classification, scope.
- export_download_lag, old_export_objects_total.
- policy_decision_errors_total và fallback_attempts_total.
- revoked_credentials_still_used_total khi phát hiện.
- unauthorized_data_fields_rejected_total.
- audit_source_missing, audit_ingestion_lag.
- vendor_data_transfer_failures và deletion_requests_pending.

Tránh metric label là email, raw user ID, bearer token hoặc tên resource có cardinality quá cao. Dữ liệu chi tiết để điều tra nên ở audit có phân quyền; metrics để quan sát xu hướng.

### 27.3. Negative tests là bằng chứng mạnh

Một hệ thống chứng minh “admin tải đúng báo cáo” mới chỉ cho thấy chức năng hoạt động. Bằng chứng bảo mật đến từ việc xác nhận:

- Non-admin không thể tải.
- Admin T9 không thể tải T12.
- Worker không thể đọc resource ngoài job.
- Link đã revoke hoặc sai audience không thể dùng.
- Policy timeout không được biến thành allow.
- Export không chứa field ngoài allowlist.

Đó là cách biến đặc quyền tối thiểu thành thuộc tính đo được.

## 28. Biên bản review mẫu

~~~text
Review ID: DR-PRIV-007
Feature: Cross-team report sharing and export
Date: [ngày review]
Architecture owner: Reporting Team
Reviewers: Security, Privacy, Data owner, Platform

Scope:
  Browser, Report API, Policy, DB, Queue/Worker,
  Object Storage, Share Broker, Notification, Vendor.

Assets:
  Tenant reports, learner progress, personal data,
  signed download grants and operation audit.

Security invariants:
  I1. No cross-tenant read/export.
  I2. Export only with report.export on exact resource.
  I3. Worker cannot use arbitrary resource path.
  I4. Public link is opt-in with bounded scope/expiry.
  I5. Secret tokens are not in logs.
  I6. Revoke behavior and data copies are documented.

Reviewed privileges:
  - User RBAC + resource/tenant relationships
  - Service/workload IAM, storage and KMS
  - Delegated job rights, signed link rights
  - Admin/support/JIT operations

Reviewed sharing flows:
  - Internal report view
  - Export via worker
  - Link issuance/redemption
  - External vendor transfer
  - Cache, logs, backup, data deletion

Evidence:
  - Updated data flow diagram
  - Access matrix and policy snippets
  - Cross-tenant negative tests
  - Storage IAM scope test
  - Share link expiry/revocation test
  - Data minimization and audit schema review

Findings:
  F1: Worker storage IAM too broad       -> BLOCKER
  F2: Signed URL appears in error logs   -> BLOCKER
  F3: Export file retention not defined  -> ACTION

Decision: BLOCKED until F1/F2 remediated
Conditions:
  - Tests and configuration evidence attached
  - F3 owner, due date and release gate defined

Residual risks:
  - Recipients can retain data already downloaded
  - Temporary grants may remain valid until expiry
  - Vendor data deletion requires external workflow

Owners / Due:
  Reporting Platform / Security / Data owner
Review trigger:
  New tenant-sharing mode, new fields/vendor, altered IAM,
  change to link lifetime or privileged roles.
~~~

Biên bản là công cụ trao đổi và truy cứu, không thay thế việc thực thi quyền ở code/config và kiểm thử thực tế.

## 29. Checklist cuối trước khi chấp thuận

- [ ] Mục tiêu tính năng, dữ liệu và người nhận đã xác định rõ.
- [ ] Có bản đồ actor, action, resource, tenant, data fields và trust boundaries.
- [ ] Có privilege inventory cho người dùng, service account, vendor và support.
- [ ] Mỗi grant được giới hạn theo action/resource/tenant/time/purpose cần thiết.
- [ ] Không có credential quản trị rộng được đưa vào browser/plugin không tin cậy.
- [ ] Không có đường tự gán role, impersonation hoặc delegation ngoài phạm vi.
- [ ] Backend xác minh principal; không tin user_id, role, tenant từ client.
- [ ] Domain API có authorization theo resource thực, không chỉ role chung.
- [ ] Data layer, cache/search/storage duy trì tenant isolation khi phù hợp.
- [ ] Worker/batch/queue có scope và kiểm tra nguồn, idempotency và quyền tại thời điểm phù hợp.
- [ ] Chia sẻ nội bộ, public, cross-tenant và vendor có chính sách riêng.
- [ ] Share link có scope/action/TTL và khả năng revoke đúng như cam kết.
- [ ] Không có public sharing mặc định trái phân loại dữ liệu.
- [ ] Quyền export tách biệt quyền view khi tác động khác nhau.
- [ ] Bản xuất chỉ có fields/rows cần cho mục đích, có quota và retention.
- [ ] Dữ liệu nhạy cảm không bị ghi trong log, trace, DLQ, analytics ngoài mục đích.
- [ ] Các bản sao cache, CDN, search index, object, backup và vendor đã được kiểm kê.
- [ ] Có quy trình xử lý thu hồi, xóa, thay đổi role và dữ liệu đã chia sẻ.
- [ ] Support/break-glass dùng quyền tối thiểu, JIT, audit và phê duyệt khi cần.
- [ ] Khi policy/identity/KMS lỗi, thao tác nhạy cảm không fail open.
- [ ] Có negative tests cho BOLA/IDOR, cross-tenant, token, link, worker và export.
- [ ] IAM/cloud storage được kiểm tra bằng hành động thực, không chỉ file cấu hình.
- [ ] Có audit về quyết định, grant, export, download và outcome thực.
- [ ] Có cảnh báo cho quyền đặc biệt, export bất thường, cross-tenant deny và mất nguồn audit.
- [ ] Chủ sở hữu, rủi ro còn lại, release gate và trigger review lại đã được ghi.
- [ ] Quyết định triển khai có bằng chứng và sign-off phù hợp.

## 30. Bài tập thực hành

**Bối cảnh:** Một SaaS đào tạo chuẩn bị phát hành tính năng “chia sẻ báo cáo đánh giá học viên”. Quản trị viên tenant có thể gửi link cho giảng viên bên ngoài; nhóm sản phẩm muốn lưu dữ liệu vào warehouse để tính tỷ lệ hoàn thành. Một công cụ hỗ trợ khách hàng cũng muốn có nút “xem thay user”.

Dữ kiện:

- Người dùng U42 thuộc T9; báo cáo R7 có email, tiến độ, điểm và ghi chú hỗ trợ.
- API hiện chỉ kiểm tra role=tenant_admin, không xác minh resource.tenant_id.
- Export worker dùng chung account đọc mọi object trong bucket.
- Share link có TTL 30 ngày và không ràng buộc người nhận.
- Warehouse nhận toàn bộ JSON để nhóm phân tích chọn field sau.
- Support impersonation không có ticket hoặc audit riêng.
- Policy service có thể timeout; API đang fallback allow để bảo đảm availability.

### 30.1. Yêu cầu phân tích

1. Xác định ít nhất sáu phát hiện phải review và phân loại mức độ rủi ro.
2. Vẽ privilege matrix cho tenant admin, teacher, support, worker, warehouse và external recipient.
3. Chỉ ra trust boundary nào đang thiếu kiểm tra.
4. Viết ba bất biến bảo mật có thể kiểm thử.
5. Sửa API để không tin tenant_id hoặc report_id như bằng chứng đủ.
6. Quy định khi nào cần report.view, report.export và share.create.
7. Thiết kế một share grant có action, resource, tenant, audience, expiry phù hợp.
8. Quyết định có cần ràng buộc recipient identity hay bearer link là đủ, kèm trade-off.
9. Đề xuất data minimization cho warehouse; có cần raw email/ghi chú hỗ trợ không?
10. Đề xuất kiểm soát storage IAM và job source validation cho export worker.
11. Thiết kế JIT support access với ticket, approval, expiry và audit.
12. Xác định hành vi khi policy service unavailable và khi quyền user bị thu hồi.
13. Nêu ít nhất tám negative tests cần PASS trước release.
14. Nêu dữ liệu đã tải rồi có thể thu hồi được đến mức nào.
15. Viết kết luận review: approved, approved with conditions hay blocked, và vì sao.

### 30.2. Gợi ý định hướng lời giải

- API thiếu resource/tenant authorization là rủi ro BOLA/cross-tenant cần chặn.
- Worker IAM đọc mọi tenant và tin job không kiểm chứng là nguy cơ confused deputy.
- Share link bearer 30 ngày có blast radius lớn; đánh giá TTL ngắn, recipient-bound hoặc broker-mediated redemption theo độ nhạy.
- Warehouse nên nhận schema tối thiểu hoặc dữ liệu tổng hợp, không phải toàn bộ payload rồi lọc sau.
- Impersonation cần JIT, audit độc lập, quyền hạn chế và giám sát.
- Policy timeout không được biến quyền chưa xác minh thành allow.
- Quyền view, export và share khác nhau; phải có policy riêng.
- Test cả API, worker, storage, link và dữ liệu trong logs/warehouse.
- Bản sao đã tải không thể tự động thu hồi chỉ bằng cách revoke link.

## 31. Ghi nhớ và kết luận

**Review privilege và data sharing** là một hoạt động thiết kế hệ thống, không chỉ là soát danh sách role hoặc hỏi “dữ liệu có được mã hóa không?”. Phải xem **toàn bộ đường đi của quyền và dữ liệu**: người yêu cầu, service trung gian, ranh giới tin cậy, tài nguyên thực, các bản sao, bên nhận và những điều xảy ra khi quyền thay đổi.

Kết quả review chất lượng có ba đặc điểm:

1. **Rõ bất biến:** chỉ định ai được quyền gì trên tài nguyên nào, trong tenant và mục đích nào.
2. **Có cơ chế:** kiểm soát bằng authentication, resource authorization, least privilege, scoped delegation, data minimization, fail secure và audit.
3. **Có bằng chứng:** negative tests, ma trận quyền, data-flow, cấu hình IAM, kết quả kiểm tra storage, kế hoạch revoke/retention và owner rõ.

Khi chuẩn bị phê duyệt một kiến trúc, hãy hỏi: **“Nếu một user đổi resource ID, một worker bị chiếm quyền, một link bị chuyển tiếp, policy service không khả dụng hoặc dữ liệu đã đi ra ngoài, hệ thống còn bảo vệ được thuộc tính nào và chúng ta có bằng chứng thực nghiệm nào?”** Một design review tốt biến câu hỏi này thành kiểm soát được triển khai và kiểm thử trước khi đưa tính năng vào sử dụng.
