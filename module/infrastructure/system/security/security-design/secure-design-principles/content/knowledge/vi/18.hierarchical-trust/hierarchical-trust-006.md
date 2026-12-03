# Giảm privilege khi đi xuống tầng: thiết kế ủy quyền theo Hierarchical Trust

## 1. Khi một request đi sâu vào hệ thống, quyền của nó phải được kiểm soát thế nào?

Trong hệ thống nhiều tầng, một yêu cầu có thể đi từ trình duyệt đến API gateway, qua dịch vụ nghiệp vụ, dịch vụ phân quyền, hàng đợi, worker và cuối cùng là database hoặc object storage. Mỗi thành phần có **danh tính kỹ thuật** và **khả năng thực thi** khác nhau. Nếu việc truyền request làm mất ngữ cảnh hoặc chuyển thành một danh tính có quyền rộng hơn, yêu cầu ban đầu có thể thực hiện điều mà người gọi không được phép.

Ví dụ: Alice của tenant A chỉ có quyền `invoice:read`. Alice yêu cầu tạo bản xem trước hóa đơn. API xác minh Alice có quyền xem rồi đẩy job sang worker. Worker dùng service account có quyền đọc, sửa và xuất **mọi** hóa đơn trong database. Nếu job chứa `invoice_id` do Alice tự chọn, worker có thể đọc hóa đơn B hoặc xuất toàn bộ sổ kế toán dù Alice không hề có quyền đó.

**Nguyên tắc thiết kế:** Khi chuyển tiếp hoặc ủy quyền một yêu cầu xuống tầng sâu hơn, phải **thu hẹp hoặc duy trì phạm vi thẩm quyền cần thiết**, không được âm thầm khuếch đại quyền của người gọi. Thành phần nhận chỉ được hành động theo **mục đích, tài nguyên, thao tác, thời gian và chính sách** đã được xác minh.

Đây là nội dung **“Giảm privilege khi đi xuống tầng”** trong chương **Hierarchical trust** của module **Secure Design Principles**. Bài học gắn với các năng lực:

- Áp dụng **least privilege** cho người dùng, dịch vụ và workload.
- Thiết kế **secure defaults** và **fail securely** khi thiếu bằng chứng ủy quyền.
- Dùng **defense in depth** để ngăn lỗi ở API biến thành tác động toàn hệ thống.
- Xác định **trust boundary**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

Điều quan trọng là phân biệt **quyền nghiệp vụ của yêu cầu** với **quyền kỹ thuật của tiến trình**. Một database worker có thể cần quyền SQL đủ rộng để vận hành, nhưng không được dùng quyền đó thay người gọi để thao tác mọi đối tượng. “Dịch vụ nội bộ”, “đã qua gateway” hoặc “service account có quyền admin” **không phải bằng chứng cấp quyền cho tác vụ cụ thể**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ chuỗi tin cậy và xác định nơi một quyền có thể bị **nâng lên không có căn cứ**.
2. Phân tích quyền theo tập **action–resource–tenant–time–audience–context**, thay vì chỉ theo một nhãn `admin/user`.
3. Thiết kế **ủy quyền có giới hạn (attenuated delegation)**, danh tính workload và token có phạm vi hẹp.
4. Bảo vệ các luồng đồng bộ, bất đồng bộ, dữ liệu dùng chung và tác vụ quản trị.
5. Xây dựng test ngăn **confused deputy, privilege escalation, quyền stale và fail-open** qua nhiều tầng.

## 2. Hierarchical trust không phải mô hình “tầng trong luôn đáng tin hơn”

Một kiến trúc có thể có lớp edge, application, business service, data access và hạ tầng. Các lớp này khác nhau về chức năng và mức đặc quyền; **độ sâu kiến trúc không tự quyết định độ tin cậy**.

| Khái niệm | Ý nghĩa đúng | Cách hiểu sai |
|---|---|---|
| **Trust boundary** | Điểm chuyển từ miền có thẩm quyền/bảo đảm khác nhau | Cứ trong cùng VPC là một miền tin cậy |
| **Principal** | Danh tính đã được xác minh của người dùng hoặc workload | Header `X-User` bất kỳ đều là principal |
| **Authority/privilege** | Tập hành động mà một chủ thể được thực hiện trên tài nguyên trong điều kiện xác định | Chỉ là một con số vai trò cao/thấp |
| **Delegation** | Cấp khả năng hành động thay một chủ thể theo phạm vi rõ | Sao chép mọi quyền người dùng cho worker |
| **Attenuation** | Giới hạn quyền được chuyển tiếp xuống phạm vi hẹp hơn | Chỉ đổi tên token hoặc thêm một bước proxy |
| **Impersonation** | Một thành phần hành động dưới danh tính chủ thể khác theo cơ chế cụ thể | Cứ có service key là được mạo danh mọi người |
| **Ambient authority** | Quyền sẵn có trong môi trường mà code có thể sử dụng không cần được truyền rõ ở mỗi hành động | Một kiểu quyền luôn an toàn vì chạy nội bộ |
| **Confused deputy** | Thành phần có quyền cao bị người ít quyền điều khiển thực hiện việc ngoài thẩm quyền của họ | Chỉ xảy ra khi có SQL injection |
| **Least privilege** | Chỉ cấp quyền cần thiết cho chức năng và thời hạn tương ứng | Mọi service đều cần một role dùng chung cho tiện |

### 2.1. Một “bậc tin cậy” không đủ mô tả quyền

Quyền **không nhất thiết là một trật tự tuyến tính**:

- `report:read` không cao hay thấp hơn `invoice:update` theo cách đơn giản.
- Quyền đọc một báo cáo mật có thể nhạy cảm hơn quyền sửa một bản nháp công khai.
- Role vận hành hạ tầng có thể quản lý Pod nhưng không được phép xem dữ liệu khách hàng.
- Người dùng có thể là admin tenant A nhưng không có bất kỳ thẩm quyền nào ở tenant B.

Do đó không nên thiết kế bằng một phép so sánh kiểu `caller.level >= service.level` rồi cho phép. Hãy làm việc với **tập quyền và các điều kiện**.

### 2.2. Phát biểu nguyên tắc dưới dạng tập quyền

Giả sử `A(P)` là tập thao tác mà principal P có quyền thực hiện trong ngữ cảnh cụ thể. Khi P ủy quyền một tác vụ D cho worker W, quyền ủy quyền cần là:

~~~text
DelegatedAuthority(D) ⊆ Authority(P) ∩ AllowedDelegationPolicy

và được giới hạn thêm bởi:
  action, resource/tenant, audience, thời hạn,
  loại dữ liệu, mục đích và những điều kiện có liên quan.

EffectiveExecution(D, W) = các tác động được phép bởi:
  delegated/business authority của D
  VÀ điều kiện policy tại thời điểm thực thi
  VÀ giới hạn quyền kỹ thuật của W.
~~~

Dấu `⊆` biểu diễn **không mở rộng phạm vi hành động người gọi đã được phép ủy quyền**. Với quyền có điều kiện, cần xét điều kiện và ngữ cảnh, không chỉ đếm tên scope.

**Ngoại lệ cần mô hình hóa riêng:** một hệ thống có thể khởi tạo tác vụ độc lập có thẩm quyền của chính nó (ví dụ job bảo trì được lên lịch bởi control plane). Khi đó nguồn cấp quyền là **chính sách tác vụ hệ thống**, không phải “người dùng cuối được nâng quyền”. Phải khai báo actor, mục đích, approval và audit của workflow này thay vì ngụy trang nó thành delegated user action.

## 3. Vẽ chuỗi quyền từ client xuống database

Xét SaaS bán hàng có API tạo báo cáo:

~~~mermaid
flowchart LR
    U["User: viewer tenant A"] --> G["Gateway: xác thực"]
    G --> API["Report API: quyền report:export"]
    API --> P["Policy: membership + object grants"]
    API --> J[("Job store: authority giới hạn")]
    J --> W["Export worker: workload identity"]
    W --> DB[("Database: data scope")]
    W --> OS[("Private storage: output job")]
    API --> AUD["Audit"]
    W --> AUD
~~~

Các điểm có nguy cơ **tăng quyền**:

1. Gateway chuyển token user cho mọi service không kiểm tra **audience**.
2. API chỉ kiểm tra người dùng đăng nhập, rồi tạo job với `tenant_id` tự khai.
3. Message chứa `run_as_admin=true` hoặc `skip_authorization=true`.
4. Worker dùng global DB account để đọc tài nguyên ngoài job.
5. Repository bỏ điều kiện tenant trong query.
6. Object storage trả file bằng key đoán được mà không xác minh quyền tải.
7. Công cụ replay dùng admin token chạy job đã bị hủy hoặc hết hạn.

### 3.1. Ma trận quyền theo từng tầng

| Tầng | Danh tính thực thi | Quyền/đảm bảo nên có | Điều không được mặc định |
|---|---|---|---|
| Client | Người dùng đã xác minh | Chỉ yêu cầu hành động theo quyền user | Client tự tạo role/tenant hợp lệ bằng body |
| Gateway | Gateway/workload được kiểm soát | Xác minh token, issuer/audience, route và forwarding | Token hợp lệ có quyền trên mọi object |
| Domain API | Service identity + request principal | Kiểm tra subject–action–resource–context | Mọi request từ gateway có quyền nghiệp vụ |
| Policy module | Nguồn quyết định quyền | Áp membership, grants, resource classification | `ALLOW` cho action A áp được cho action B |
| Job store | Identity producer được phép | Lưu tác vụ có scope, trạng thái và tính toàn vẹn | Message bất kỳ là một lệnh đã được duyệt |
| Worker | Workload identity giới hạn | Thực thi đúng ủy quyền job, theo policy thời điểm sử dụng | Workload account được dùng toàn quyền của nó |
| Database | Role/service credential | Ràng buộc tenant, object, transaction; quyền SQL tối thiểu | Tenant do client khai là chính xác |
| Storage | IAM/object policy | Chỉ đọc/ghi object cần thiết, kiểm soát download | Khó đoán key đồng nghĩa được phép |

Một lớp có thể có **khả năng kỹ thuật** lớn hơn những tác vụ cụ thể nó phục vụ. Vì vậy bảng cần được xem xét theo cả **effective IAM** và **business authority**; chỉ một trong hai đều chưa đủ.

## 4. Xác định ai đang hành động: user, service hay delegated actor?

Một request có thể chứa nhiều danh tính khác nhau. Thiết kế nên phân biệt:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `initiator` | Ai bắt đầu nghiệp vụ? | Alice |
| `authenticated_principal` | Ai xác thực trực tiếp ở hop hiện tại? | Gateway, API service, worker |
| `on_behalf_of` | Hành động được yêu cầu thay cho ai? | Alice trên tenant A |
| `tenant_scope` | Tenant nào được phép tác động? | Tenant A |
| `action_scope` | Hành động nào được cho phép? | `report:read` |
| `resource_scope` | Đối tượng hoặc tập đối tượng nào? | `rpt-A91` |
| `authority_source` | Quyền được xác lập từ đâu? | Membership/grant/policy version |
| `purpose` | Mục đích có liên quan theo policy | Tạo bản xem trước |
| `expires_at` | Thời điểm thẩm quyền hết hiệu lực | Thời hạn ngắn được chỉ định |
| `trace_id` | Liên kết log và truy vết | ID ngẫu nhiên không có quyền |

**Trace ID không phải bằng chứng quyền.** Email do user nhập cũng không phải danh tính đã được xác minh. Một claim về tenant chỉ đáng tin trong phạm vi issuer, audience, token validation và chính sách đã định.

### 4.1. Mẫu actor chain

~~~text
User Alice
   -- yêu cầu export resource R trong tenant A -->
Report API (workload report-api)
   -- tạo job đã xác minh với action=report:export, R, A -->
Export worker (workload export-worker)
   -- truy vấn dữ liệu chỉ trong A/R -->
Database (effective role có giới hạn)

Audit ghi actor chain: Alice -> report-api -> export-worker -> R
~~~

Không được dùng một trường `actor=admin` do client/queue tự khai để thay toàn bộ chuỗi này. Mỗi lần chuyển miền tin cậy cần biết **ai xác nhận và ai có thể sửa context**.

### 4.2. Service authentication khác với user authorization

**mTLS**, workload identity hoặc chữ ký service có thể chứng minh dịch vụ đang gọi là `report-api`. Điều này giúp chống giả mạo service, nhưng **không chứng minh** rằng Alice được xuất báo cáo B. Dịch vụ nhận cần đánh giá request trong **ngữ cảnh tác vụ** và kiểm tra chủ thể/ủy quyền phù hợp.

Một mẫu an toàn là **xác thực workload caller** tại mỗi hop và **đính kèm hoặc tra cứu delegated authority đáng tin**. Hai loại bằng chứng giải quyết hai câu hỏi khác nhau.

## 5. Attenuated delegation: giảm quyền khi chuyển tiếp

Một dịch vụ nhận lệnh `report:export` có thể cần gọi dịch vụ tài liệu để lấy một tệp cụ thể. Thay vì chuyển token người dùng với toàn bộ scope, nó nên trao **năng lực hẹp cần thiết cho lời gọi** nếu nền tảng hỗ trợ.

### 5.1. Các chiều cần thu hẹp

| Chiều | Quyền đầu vào | Ủy quyền cho tầng sau |
|---|---|---|
| **Action** | User có `report:read` và `report:export` | Worker chỉ cần `report:read_content` để lấy dữ liệu |
| **Resource** | User xem nhiều report trong A | Tác vụ chỉ đọc `rpt-A91` |
| **Tenant** | User thuộc A và B | Job chỉ chạy trong A |
| **Audience** | Token cho Report API | Credential/authority chỉ dùng tại Document API |
| **Time** | Phiên user còn 8 giờ | Năng lực job có hạn ngắn, hợp mục đích |
| **Purpose** | Có nhiều tính năng trong ứng dụng | Chỉ dùng để tạo export cho job này |
| **Invocation** | User có thể gọi lặp nếu còn quyền | Job một lần hoặc giới hạn số lần theo contract |
| **Data fields** | User có nhiều loại quyền | Service chỉ nhận field cần hiển thị |

Quyền ủy quyền không nhất thiết là “tập scope dạng text nhỏ hơn” theo cú pháp; điều quan trọng là **tập tác động được cho phép tại đích** không được rộng hơn những gì nguồn có quyền giao.

### 5.2. Phân biệt forwarding token và token exchange

**Forward toàn bộ user access token** qua nhiều service có thể tạo rủi ro nếu token được chấp nhận bởi nhiều audience hoặc mang scope quá rộng. Việc sao chép token còn làm tăng số nơi có thể rò credential.

**Token exchange / on-behalf-of** là một hướng thiết kế: bên trung gian trình bằng chứng và yêu cầu một token **dành riêng cho audience và quyền hạn ở downstream**, do cơ chế cấp token có thẩm quyền phát hành. Không phải framework nào cũng hỗ trợ cùng một chuẩn hoặc semantics; cần xác minh khả năng của identity provider đang dùng.

**Không tự chế một token “scope hẹp” bằng cách sửa payload JWT**. Dù payload nhìn hẹp hơn, chữ ký sẽ không còn hợp lệ; hoặc nếu ứng dụng tin payload chưa xác minh, đó là lỗ hổng. Quyền được cấp phải dựa trên **issuer/authority đáng tin**, không phải trường do client tự gắn.

### 5.3. Capability giới hạn

Một capability có thể biểu diễn quyền tác động vào một tài nguyên mà người nắm được dùng **trong phạm vi quy định**. Ví dụ: URL ký chỉ đọc một object trong vài phút; hoặc một credential ngắn hạn chỉ gọi một API resource.

Khi dùng capability, cần xét:

- **Ai phát hành**, dựa trên thẩm quyền nào?
- Giới hạn action, resource, audience, TTL, số lần hoặc điều kiện sử dụng là gì?
- Ai có thể nhận/chuyển tiếp? Capability dạng **bearer** có thể bị người nắm giữ chuyển cho người khác.
- Có nhu cầu **thu hồi trước hạn** không?
- Log, referrer hoặc công cụ quan sát có vô tình ghi lại capability không?

Capability được phát hành đúng **không tự ngăn việc lộ URL/token**, vì vậy cần bảo vệ đường truyền, nơi lưu và cách sử dụng.

## 6. Một policy về quyền ủy quyền có thể kiểm tra được

Mô hình có thể định nghĩa `delegate(subject, action, resource, target_service, constraints)`. Hãy xét cả **quyền của người yêu cầu** và **quyền được phép ủy quyền**:

~~~text
ALLOW DELEGATE nếu:
  principal đã xác thực;
  principal được làm action trên resource trong tenant/scope liên quan;
  action này được policy cho phép ủy quyền tới target_service;
  target_service thuộc nhóm được nhận thẩm quyền cho mục đích này;
  delegated action/resource/time/audience không rộng hơn policy nguồn;
  điều kiện classification, approval, MFA/session và nghiệp vụ thỏa.

Thiếu một điều kiện bắt buộc: DENY.
~~~

### 6.1. Ma trận policy minh họa

| Principal/role | Hành động được yêu cầu | Delegation đến worker | Kết quả |
|---|---|---|---|
| Alice, viewer A | Xem `rpt-A1` thông thường | Không cần quyền xuất | ALLOW đọc nếu policy đúng |
| Alice, viewer A | Xuất `rpt-A1` | Export worker | DENY nếu không có `report:export` |
| Bình, exporter A | Xuất `rpt-A1` | Worker chỉ đọc R và ghi output của job | ALLOW với scope hẹp |
| Bình, exporter A | Xuất toàn bộ tenant B | Worker | DENY nếu không có grant B |
| Service scheduler | Tạo báo cáo định kỳ A | Worker theo workflow riêng | ALLOW nếu scheduler có policy tác vụ tương ứng |
| Support operator | Xuất dữ liệu tenant B ngoài ticket | Worker | DENY nếu thiếu scope/approval |

Quyền `read` và `export` là hai action khác nhau; quyền xem trong tenant A không cho phép đọc tất cả dữ liệu A nếu còn ràng buộc classification hoặc object grant.

### 6.2. Giới hạn theo mối quan hệ tài nguyên

Giả sử Report API tạo file PDF từ các giao dịch thuộc báo cáo R. Quyền cần **ràng buộc tới tập giao dịch hợp lệ của R**, không chỉ một tenant. Nếu user được xuất một report nhỏ, worker không được tùy ý query **mọi giao dịch của tenant** chỉ vì báo cáo được gắn tenant A.

Việc giảm quyền có thể được thực hiện bằng:

- Query scope dựa trên resource/job trong database.
- API dữ liệu hẹp, chỉ trả những field liên quan report.
- Credential được giới hạn theo workload hoặc tài nguyên.
- Object storage prefix/key cho output cụ thể.
- Validation đầu ra và quyền download theo job.

## 7. Ví dụ xuyên suốt: export report theo quyền giảm dần

### 7.1. Thiết kế không an toàn: worker trở thành deputy có đặc quyền

~~~python
# KHÔNG AN TOÀN: chỉ là anti-pattern minh họa.
def start_export_bad(request):
    user = authenticate(request)
    if user is None:
        return response(401)
    queue.publish({
        "tenant_id": request.body["tenant_id"],
        "report_id": request.body["report_id"],
        "run_as_admin": True,
    })
    return response(202)

def worker_bad(message):
    # Worker dùng database role có thể đọc mọi tenant.
    rows = database.query_report(message["report_id"])
    storage.write_file(message["report_id"], rows)
~~~

Các vấn đề:

1. Kiểm tra danh tính **không phải kiểm tra quyền export**.
2. `tenant_id`, `report_id` và `run_as_admin` từ user input trở thành thẩm quyền.
3. Worker không xác minh job store, principal, action, owner hoặc quyền theo thời điểm.
4. Database query theo ID không giới hạn tenant hoặc phân loại dữ liệu.
5. Output được ghi theo tên file dễ dùng chung; đường download có thể bỏ quyền.

### 7.2. Thiết kế quyền giới hạn trước khi tạo job

~~~python
def start_export(request):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    report_id = request.body["report_id"]

    try:
        report = repository.find_authoritative_report(
            report_id=report_id,
            tenant_id=requested_tenant,
        )
        if report is None:
            return response(404)
        if not policy.can(principal, "report:export", report):
            audit.denied(principal.id, "report:export", report_id)
            return response(404)
    except PolicyUnavailable:
        return response(503)  # Không tạo job khi thiếu quyết định.

    job = job_store.create_authorized_job(
        actor_id=principal.id,
        tenant_id=report.tenant_id,
        report_id=report.id,
        report_revision=report.version,
        action="report:export",
        scope={"allowed_fields": policy.exportable_fields(principal, report)},
        expires_in_seconds=600,
        idempotency_key=request.idempotency_key,
    )
    queue.publish({"job_id": job.id, "job_revision": job.revision})
    return response(202, {"job_id": job.id})
~~~

**Mã giả kiến trúc, chưa phải code production.** Việc lưu job và phát message cần outbox hoặc cơ chế nhất quán thích hợp; `exportable_fields` có thể cần kết hợp cùng một policy snapshot/decision; phải định nghĩa quyền nào được snapshot và quyền nào kiểm tra lại. `expires_in_seconds=600` chỉ là giá trị minh họa, không phải TTL tối ưu cho mọi hệ thống.

### 7.3. Worker nhận nhiệm vụ, không nhận quyền admin từ payload

~~~python
def execute_export(message, workload_identity):
    # Xác thực danh tính workload tại những giao diện có liên quan.
    if not allowed_worker_identity(workload_identity):
        raise Forbidden()

    job = job_store.lock_authoritative_job(
        job_id=message["job_id"],
        expected_revision=message["job_revision"],
    )
    if job is None or job.state != "READY" or job.is_expired():
        raise Conflict()

    # Theo contract đã chọn: reauthorize tại thời điểm thực thi.
    report = repository.find_authoritative_report(
        report_id=job.report_id,
        tenant_id=job.tenant_id,
    )
    if report is None or report.version != job.report_revision:
        raise Conflict()
    if not policy.can_execute_export(job.actor_id, job, report):
        raise Forbidden()

    rows = repository.read_report_rows_scoped(
        tenant_id=job.tenant_id,
        report_id=job.report_id,
        allowed_fields=job.scope["allowed_fields"],
    )
    result_key = storage.write_private_job_output(job.id, job.tenant_id, rows)
    job_store.complete_once(job.id, result_key)
~~~

Ở đây `can_execute_export` phải kiểm tra **quyền thực sự theo actor và action**, không chỉ xác minh message đúng cú pháp. Bản ghi job phải được bảo vệ khỏi producer trái phép sửa, scope được kiểm tra tại nguồn và tại thời điểm phù hợp.

**Cần hoàn thiện khi triển khai thực:**

- Giới hạn quyền database/storage của worker thay vì chỉ dựa vào code.
- Tránh giữ lock/transaction dài trong lúc tạo file hoặc gọi network; tách trạng thái/lease và idempotency.
- Xử lý worker crash sau ghi file trước khi `complete_once`; dọn output orphan hoặc dùng khóa output theo job revision.
- Đảm bảo `allowed_fields` không thể bị sửa sau khi policy chấp thuận; nếu quyền đã thu hồi, xử lý theo contract.
- Kiểm tra người tải job/result; sở hữu job không mặc nhiên cho quyền file nếu policy yêu cầu kiểm tra lại.

### 7.4. SQL giữ scope ngay tại điểm sử dụng

~~~sql
-- :tenant_id và :report_id chỉ lấy từ job record đã xác minh.
SELECT transaction_id, report_id, tenant_id, amount
FROM report_transactions
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :authorized_report_id
  AND status = 'INCLUDED';
~~~

Đây là một lớp scope; **không thay thế quyền export và quyền field-level**. Với quyền phức tạp, truy vấn còn cần điều kiện bổ sung hoặc enforcement phù hợp tại tầng dữ liệu. Tài khoản DB không nên có quyền chỉnh policy/role nếu worker chỉ có nhiệm vụ đọc để tạo file.

## 8. Danh tính workload và quyền IAM ở tầng sâu

Một dịch vụ có thể dùng **workload identity** để truy cập queue, database và object storage. Danh tính này nên có **quyền kỹ thuật tối thiểu**; không nên dùng một service account chung quyền admin cho mọi component.

### 8.1. Tách workload theo nhiệm vụ

| Workload | Quyền cần thiết | Quyền không nên có |
|---|---|---|
| Upload API | Tạo job và ghi input staging | Đọc mọi dữ liệu tài chính hoặc xóa backup |
| Authorization service | Tra membership, grants và policy | Thay đổi dữ liệu nghiệp vụ nếu không cần |
| Export worker | Đọc tập dữ liệu được phép, ghi output private | Cấp role, sửa giao dịch, liệt kê mọi bucket |
| Notification worker | Nhận recipient/notification đã xác minh, gửi qua kênh được cấp | Đọc trực tiếp toàn bộ bảng giao dịch |
| Cleanup worker | Xóa object/job hết hạn theo scope quản lý | Đọc nội dung và sinh export mới |
| Operator tooling | Thực hiện thao tác support có phê duyệt và audit | Có một cờ bypass mọi policy |

Không chỉ xem file khai báo IAM. Cần kiểm chứng **effective permissions**: policy kế thừa, nhóm, role, permission boundary, resource policy, service account, token mount và những credential còn tồn tại.

### 8.2. Mục tiêu phân quyền theo môi trường

~~~text
Workload: report-export-worker
ALLOW:
  - đọc metadata job trong vùng export được phép;
  - đọc dữ liệu report đã xác minh qua API/repository scoped;
  - tạo object kết quả ở vùng export private đã định;
  - ghi trạng thái và audit của job do mình xử lý.
DENY:
  - đổi IAM/policy;
  - truy cập secret của service khác;
  - liệt kê/xóa toàn bucket;
  - gọi API quản trị tenant;
  - ghi sửa dữ liệu tài chính nếu chỉ làm export.
~~~

Đây là **policy mục tiêu bằng ngôn ngữ tự nhiên**, không phải cú pháp IAM của một cloud cụ thể. Nếu worker chung thật sự phải xử lý nhiều tenant, **phạm vi quyền kỹ thuật có thể rộng hơn một job**; cần compensating controls ở service/data và cân nhắc cấp credential theo job hoặc tách workload khi rủi ro cao.

### 8.3. Credential ngắn hạn và giảm thời gian lộ quyền

Thay vì gắn API key dài hạn toàn hệ thống vào worker, có thể dùng credential ngắn hạn có audience/scope phù hợp, cấp qua nền tảng IAM hoặc dịch vụ trung gian có quyền cấp. Lợi ích là giảm thời gian bị lạm dụng nếu credential rò rỉ và dễ kiểm soát vòng đời.

Nhưng **TTL ngắn không cứu được một scope quá rộng** trong thời gian token còn hiệu lực. Cần kết hợp **action/resource restriction, workload identity, rotate/revoke, protection of secrets** và audit.

## 9. Trust boundary giữa API và dịch vụ downstream

### 9.1. Không tin header hoặc role tự khai

Sai lầm phổ biến:

~~~http
POST /internal/report/export HTTP/1.1
X-User: alice
X-Tenant: tenant-B
X-Role: admin
~~~

Nếu dịch vụ nhận các header đó làm quyền mà không kiểm tra **nguồn thật**, một client hoặc workload có quyền gọi endpoint có thể mạo danh admin. Proxy/gateway có thể gắn header nội bộ nhưng phải **xóa/ghi đè giá trị từ client**, bảo vệ đường gọi đến backend và có contract rõ phạm vi tin cậy.

Một lựa chọn là danh tính có xác thực tại từng hop, chứng thực delegated authority từ nguồn được tin cậy và kiểm tra **audience, issuer, thời gian, subject, scope** theo công nghệ đang dùng.

### 9.2. Audience và confused deputy

Token phát cho Service A không tự được chấp nhận ở Service B. Nếu B bỏ qua audience, một token hợp lệ nhưng dành cho dịch vụ khác có thể bị tái sử dụng ngoài mục đích.

**Bảo vệ tối thiểu:**

1. Xác minh issuer/signature và thuật toán được phép, hiệu lực thời gian và audience tương ứng.
2. Phân biệt caller workload với user/actor được ủy quyền.
3. Kiểm tra scope/action/resource theo chính sách của B.
4. Không chuyển tiếp credential rộng hơn cần thiết.
5. Có error contract rõ khi token không dùng được.

Không có một cách xác minh JWT áp dụng cho mọi loại token; phải dựa vào **loại token, issuer contract và thư viện bảo mật** của hệ thống. Chỉ giải mã Base64 payload rồi đọc scope là không đủ.

### 9.3. Tránh “service A đã kiểm tra rồi”

Dịch vụ A có thể gọi B trong nhiều workflow. B nên biết:

- A được phép gọi API này không?
- Actor/job nào đang được phục vụ, hoặc đây có phải tác vụ hệ thống đã được cấp quyền riêng?
- Resource có đúng tenant và action mà lời gọi được phép?
- Những điều kiện nào B phải kiểm tra lại, và điều kiện nào được bảo đảm bằng một assertion đã xác minh với TTL?

Một **contract có thể kiểm chứng** tốt hơn câu “service nội bộ đáng tin”. Nếu B nhận assertion ủy quyền, cần xác định bên phát hành, phạm vi, tính mới và cách ngăn replay, sửa đổi hoặc chuyển assertion sang audience khác.

## 10. Quyền kỹ thuật cao hơn có thể cần thiết, nhưng không được nâng quyền nghiệp vụ

Một thực tế quan trọng: hệ thống báo cáo phải truy vấn dữ liệu dù database account có thể đọc nhiều bảng, trong khi người dùng chỉ đọc một báo cáo. Ta không thể yêu cầu **mọi bit permission của process W phải là tập con quyền của user** theo nghĩa kỹ thuật, vì user không trực tiếp có quyền gọi database.

Phân biệt hai miền:

| Miền | Ví dụ | Bất biến cần giữ |
|---|---|---|
| **Business/delegated authority** | Alice có `report:read` cho R trong A | Worker không dùng job của Alice để đọc/export B hoặc action khác |
| **Workload/technical privilege** | `report-worker` có quyền đọc một số bảng | Không cấp hơn mức nhiệm vụ và có control giới hạn job |
| **System authority** | Cleanup xóa file hết hạn theo chính sách retention | Có policy độc lập, actor và audit; không ngụy trang thành quyền người dùng |
| **Emergency authority** | Operator khôi phục dịch vụ trong sự cố | Có quy trình break-glass có thời hạn/phê duyệt |

**Mục tiêu là không khuếch đại quyền của yêu cầu**, đồng thời thu hẹp quyền kỹ thuật của từng thành phần đến mức khả thi. Đây là cách hiểu thực dụng hơn việc đòi mọi tiến trình sâu hơn luôn có role OS “thấp hơn” theo một thứ tự duy nhất.

### 10.1. Khi nào phải cấp quyền hệ thống độc lập?

Ví dụ xử lý thu hồi dữ liệu, tính phí định kỳ hoặc khôi phục backup có thể phải diễn ra **không phụ thuộc một user đang đăng nhập**. Nguồn thẩm quyền là **hợp đồng nghiệp vụ và policy cho automation/service account**, gồm:

- Chủ sở hữu workflow và phê duyệt thay đổi.
- Danh tính hệ thống, trigger, resource và thời hạn.
- Giới hạn tác động, quota, audit và rollback/compensation.
- Quy tắc kiểm soát tenant và dữ liệu nhạy cảm.

Không dùng một user token đã hết hạn để biện minh cho việc worker tiếp tục có mọi quyền; cũng không biến “system job” thành cờ do client có thể tự bật.

## 11. Truyền quyền qua queue và xử lý bất đồng bộ

Queue là **trust boundary**, không chỉ là phương tiện vận chuyển message. Quyền tại thời điểm tạo job có thể khác quyền tại thời điểm thực thi.

### 11.1. Ba thời điểm bảo mật

1. **Job creation:** người dùng có quyền yêu cầu action/resource đó không?
2. **Job execution:** worker có đúng job, nguồn và thẩm quyền còn hiệu lực theo contract?
3. **Result consumption:** người nhận có quyền xem/tải kết quả hoặc có capability giới hạn hợp lệ?

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Report API
    participant J as Job store
    participant W as Worker
    participant D as Data service
    participant O as Private storage
    U->>API: Request export(R)
    API->>API: Authn + authorize report:export on R
    API->>J: Lưu actor, A, R, action, version, TTL
    J-->>W: job_id + revision
    W->>J: Lock + xác minh job authority
    W->>D: Read R with narrowed task scope
    D->>D: Enforce workload identity + resource scope
    D-->>W: Chỉ dữ liệu được phép
    W->>O: Ghi output private theo job
    W->>J: Commit trạng thái/idempotency
    U->>API: Download(job_id)
    API->>API: Check quyền/capability tải
    API-->>U: Output được phép
~~~

### 11.2. Snapshot quyền và reauthorization

Hai mô hình có thể hợp lệ, tùy nghiệp vụ:

| Mô hình | Cách làm | Rủi ro cần quản lý |
|---|---|---|
| **Reauthorize on execution** | Kiểm tra actor, action và resource khi worker chạy | Policy service outage, race và thời gian chờ |
| **Authorized snapshot có hạn** | Cho job đã chấp thuận hoàn tất theo scope/TTL cố định | Quyền bị thu hồi nhưng job vẫn chạy trong hạn; phải công bố/giới hạn |

Phải định nghĩa cả **quyền tải output** và việc xử lý job đã chạy khi membership thay đổi. Một job không được “thừa kế quyền vĩnh viễn” chỉ vì đang nằm trong queue.

### 11.3. Chống phát lại và thay scope

- Queue producer phải được xác minh theo IAM/kênh tin cậy.
- Job metadata có nguồn thẩm quyền, revision và trạng thái bền vững.
- Worker không nhận trực tiếp `scope=all` hay `run_as_admin=true` từ message.
- Chỉ transition trạng thái hợp lệ, ngăn duplicate job bằng idempotency.
- Không cho replay job `CANCELLED`, `EXPIRED` hoặc đã hoàn tất ngoài contract.
- Nếu cần quản trị replay, áp dụng quyền thao tác riêng và audit.

Job retry có thể tạo side effect ngoài database như email hoặc object file. Vì thế **transaction DB đơn lẻ không tự đảm bảo exactly-once cho mọi hệ thống**; cần thiết kế idempotency/đối soát cho từng đích.

## 12. Quyền dữ liệu và tenant boundary ở tầng cuối

Một user có role admin của **tenant A** không mặc nhiên có quyền đối với tenant B. Truyền một request xuống DB hoặc storage mà làm mất tenant context là một dạng privilege expansion.

### 12.1. Điều kiện tại tầng dữ liệu

~~~sql
-- Tenant được lấy từ context đã được xác minh; không lấy trực tiếp từ client.
SELECT invoice_id, tenant_id, amount, classification
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND invoice_id = :authorized_invoice_id;

-- Ghi dữ liệu phải giữ tenant và trạng thái tại điểm dùng.
UPDATE invoices
SET note = :new_note,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND invoice_id = :authorized_invoice_id
  AND status = 'EDITABLE'
  AND version = :expected_version;
~~~

Truy vấn chỉ là một lớp cưỡng chế scope. Nếu quyền phụ thuộc classification hoặc object grant, phải kết hợp domain authorization. Khi cập nhật, kiểm tra số dòng được sửa và xử lý conflict; không dùng “đã check ở API trước đó” để bỏ điều kiện quan trọng tại điểm ghi.

### 12.2. DB role, RLS và điều kiện đồng nhất

**Row-level security (RLS)** có thể giúp giới hạn hàng dữ liệu nếu nền tảng hỗ trợ, nhưng phải xác minh:

- Workload role không có quyền bypass hoặc vai trò owner làm mất hiệu lực policy ngoài dự kiến.
- Session/connection pool không giữ tenant context của request trước.
- Tenant context không được đặt tùy ý từ input mà chưa xác minh.
- Migration, maintenance, function có đặc quyền và export query không mở đường vòng.

Nếu API và RLS đều dựa vào cùng `tenant_id` tự khai, hai lớp có thể cùng sai. **Defense in depth** cần giới hạn độc lập thực tế, không chỉ nhiều điểm đọc cùng một biến chưa đáng tin.

### 12.3. Storage và scoped output

Worker chỉ cần ghi file kết quả của job, không cần quyền liệt kê/xóa toàn bộ bucket. Nếu cấp **presigned URL**, đây thường là bearer capability: ai có URL hợp lệ có thể dùng trong thời hạn phát hành. Phải bảo vệ URL và thiết kế thời hạn, action, object, khả năng thu hồi tương ứng với yêu cầu; nó **không tự hết hiệu lực ngay khi session user bị thu hồi**.

Đường download cần kiểm tra đúng owner của job và action được phép, hoặc xác thực capability theo contract. Không coi object key khó đoán là bằng chứng quyền.

## 13. TOCTOU: kiểm tra quyền lúc tạo, dùng quyền lúc thực thi

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi quyền hoặc resource đổi sau lúc kiểm tra nhưng trước khi tác động được thực hiện.

Ví dụ:

1. Alice thuộc tenant A, được phép cập nhật tài liệu R.
2. Tại `t0`, API kiểm tra `R.tenant=A` và enqueue job cập nhật.
3. Tại `t1`, R được chuyển ownership sang B.
4. Tại `t2`, worker thực thi `UPDATE documents WHERE id=R` theo quyền cũ.

Nếu không có scope/version ở điểm ghi, worker đã **biến quyền trên A thành quyền sửa B**.

### 13.1. Cách hạn chế quyền stale

- Gắn resource revision/owner vào job có nguồn đáng tin.
- Conditional write gồm resource ID, tenant và version.
- Reauthorize theo chính sách trước hành động quan trọng.
- Dùng transaction, locking hoặc optimistic concurrency phù hợp.
- Xác định điều kiện hết hạn, thu hồi và cách hủy job đang chờ.
- Quản lý cache/permission snapshot theo version/epoch/invalidation.
- Test thay owner/membership đồng thời với worker chạy.

**Không có công thức duy nhất** cho mọi cơ chế lưu trữ và mọi yêu cầu consistency. Điểm phải chứng minh là hành động được phép tại **thời điểm áp dụng**, hoặc được bảo vệ bởi một snapshot có điều kiện/hạn hiệu lực được chấp thuận rõ.

### 13.2. Tính mới của token khác với tính mới của quyền

Token chưa hết hạn vẫn có thể chứa role/grant đã bị thu hồi ở hệ thống thẩm quyền. Token hết hạn không còn là bằng chứng truy cập hợp lệ, ngay cả khi người dùng vẫn còn role trong database. Thiết kế cần xem:

- TTL token và cách xác minh thời gian.
- Invalidation hoặc reauthorization khi thu hồi role/tenant.
- Quyền high-risk cần kiểm tra ngay hơn quyền low-risk.
- Độ trễ giữa replica, event bus và permission cache.

Không dùng một `ALLOW` cached vô thời hạn để bù cho hệ thống policy không sẵn sàng.

## 14. Fail securely: không tăng privilege khi lớp trên lỗi

Một lỗi bảo mật nghiêm trọng là **fallback sang quyền rộng hơn** khi gặp sự cố.

### 14.1. Những anti-pattern cần tránh

~~~python
# KHÔNG AN TOÀN — fail-open khi không kiểm tra được policy.
try:
    allowed = policy.can(user, action, resource)
except PolicyTimeout:
    allowed = True

if allowed:
    run_with_admin_service_account(resource)
~~~

Một anti-pattern khác:

~~~text
Nếu không nhận được delegated token -> dùng global API key.
Nếu sandbox không tạo được -> chạy worker dưới quyền root.
Nếu DB role giới hạn bị từ chối -> thử lại với admin role.
Nếu không có tenant context -> mặc định tenant toàn cục.
Nếu xác thực service thất bại -> tin header X-Internal: true.
~~~

Đây đều là những trường hợp **sự cố khiến effective authority tăng lên** — ngược mục tiêu hierarchical trust.

### 14.2. Ma trận lỗi và hành vi an toàn

| Lỗi | Hành vi không an toàn | Contract đề xuất |
|---|---|---|
| Thiếu user identity | Tạo job bằng `system` không có kiểm soát | Từ chối hoặc dùng workflow hệ thống riêng đã có thẩm quyền |
| Token sai audience/issuer | Forward nguyên token vì “bên trong tin nhau” | Từ chối token, dùng cơ chế cấp audience đúng |
| Token exchange lỗi | Dùng service key quyền rộng hơn | Không thực thi hành động nhạy cảm; retry theo policy |
| Membership service timeout | Tin tenant từ URL | Không suy quyền từ input, từ chối/degrade phù hợp |
| Authorization cache stale | Giữ `ALLOW` quá hạn | Áp TTL/invalidation và chính sách thu hồi |
| Queue thiếu metadata quyền | Tin cờ `approved=true` | Không chạy job; đưa vào lỗi/quarantine |
| Worker thiếu scope DB | Mở account DBA để chạy tiếp | Dừng, sửa thiết kế quyền và review |
| Output storage bị từ chối | Ghi sang bucket public khác | Dừng, không giảm bảo vệ output |
| Break-glass không hoạt động | Cho mọi operator quyền admin thường trực | Sử dụng quy trình khẩn cấp có scope và audit |
| Rollback | Quay lại endpoint bỏ auth | Chặn phát hành hoặc dùng rollback đã kiểm chứng |

**Fail securely không phải luôn phải làm sập toàn hệ thống.** Có thể tiếp tục những chức năng độc lập không cần thẩm quyền bị lỗi; riêng **tác động nhạy cảm không được chuyển thành ALLOW vì không có dữ liệu quyết định**.

### 14.3. Audit phải ghi actor chain

Audit hữu ích nên trả lời:

~~~text
Ai khởi tạo? Alice
Workload nào thực thi? export-worker
Hành động? report:export
Resource/tenant? rpt-A91 / tenant A
Quyền được cấp từ đâu? membership + policy/grant revision
Scope thực thi? R và field được phép
Kết quả và thời điểm? completed/denied/failed, timestamp
~~~

Không log raw token, secret, URL ký nhạy cảm hoặc toàn bộ nội dung report. Audit không phải bộ phận ra quyền, nhưng giúp phát hiện **thao tác vượt scope**, giả mạo context và thay đổi policy không mong muốn.

## 15. Phân tầng quyền ở hạ tầng, process và control plane

### 15.1. Không để data plane có quyền control plane

**Data plane** phục vụ nghiệp vụ như đọc, tạo và xuất tài liệu. **Control plane** có thể tạo service account, đổi route, secret, policy hoặc backup. Một worker tạo file không nên có quyền quản trị cluster hay cấp IAM role nếu không có lý do chặt chẽ.

Nếu một tiến trình bị chiếm, quyền điều khiển control plane có thể cho phép kẻ tấn công **tạo đường bypass tất cả các lớp khác**. Do đó quyền kỹ thuật cần giảm theo nhiệm vụ, đồng thời bảo vệ đường quản trị riêng.

### 15.2. Process/container isolation là control hỗ trợ

Tách worker khỏi API có thể giới hạn lỗi parser, đặc quyền và tài nguyên. Kết hợp:

- User/identity không đặc quyền.
- Quyền filesystem và mounted secret tối thiểu.
- Network egress theo deny-by-default khi khả thi.
- Seccomp/LSM/capabilities/resource quota thích hợp với môi trường.
- IAM/DB/storage permission theo workload.

**Tách process/container không tự phân quyền dữ liệu tenant.** Một container ít quyền OS nhưng được gắn token đọc toàn bộ bucket vẫn có quyền đọc dữ liệu nếu gọi API đúng cú pháp. Ngược lại, API có policy tốt nhưng worker chạy quyền root và host mount rộng có thể tăng phạm vi rủi ro khi bị chiếm.

### 15.3. Operator và break-glass

Quyền hỗ trợ hoặc khẩn cấp là **một miền authority riêng**, không phải “đường xuống tầng” mà mọi service có thể kích hoạt. Cần:

1. Danh tính operator riêng; hạn chế account dùng chung.
2. Phạm vi tenant/resource và hành động có mục đích rõ.
3. Phê duyệt hoặc biện pháp kiểm soát tương đương theo rủi ro.
4. TTL, audit, cảnh báo và review sau sự kiện.
5. Test rằng client bình thường không thể bật quyền này bằng header/flag/job payload.

Một công cụ replay hay script backfill cũng phải có policy thực thi; **khả năng vận hành** không tự tạo quyền bỏ kiểm tra.

## 16. Review kiến trúc bằng ma trận luồng quyền

Lập một bảng cho từng bước chuyển thẩm quyền:

| Hop | Tác vụ yêu cầu | Authority đầu vào | Authority đầu ra | Enforcement cần kiểm |
|---|---|---|---|---|
| Browser → API | Alice xuất R của A | Session Alice, membership A | `report:export` trên R nếu policy cho phép | Authn + object-level authz |
| API → job store | Tạo job R | Quyền export đã xác minh | Job R/A, TTL, field scope hẹp | Producer IAM, job integrity |
| Job store → worker | Chạy job R | Record có nguồn đáng tin | Quyền thực thi đúng R/A | Job state, reauthorization/snapshot |
| Worker → data service | Lấy rows thuộc R | Task scope R/A | `report:read_content` trên rows của R | Workload auth + scoped query |
| Worker → storage | Ghi kết quả | Quyền tạo artifact R/A | Chỉ object job và thời hạn | IAM, private bucket/prefix |
| Client → download | Nhận artifact | Quyền trên job/file hoặc capability | Read đúng output trong hạn | Auth/download policy |

### 16.1. Câu hỏi review mỗi hop

- Caller có được **xác thực ở hop này**, và token có audience đúng không?
- Ai tạo delegated context? Có thể bị client/worker sửa không?
- Scope đầu ra **có mở rộng action, tenant, resource, time hoặc purpose** không?
- Service nhận có quyền kỹ thuật **rộng hơn tác vụ** đến mức nào?
- Lớp nào cưỡng chế resource ownership thực, và có đường khác bypass không?
- Có cần kiểm tra lại khi job đã chờ lâu hoặc resource đổi owner không?
- Nếu tầng phụ thuộc lỗi, có fallback sang account/cấu hình đặc quyền hơn không?
- Test nào chứng minh dữ liệu và side effect **không vượt phạm vi**?

### 16.2. Phân loại rủi ro theo blast radius

| Thiết kế | Khi một thành phần bị chiếm | Rủi ro |
|---|---|---|
| Worker dùng global admin key, query theo ID | Có thể đọc/sửa nhiều tenant và control | Rất rộng |
| Worker có IAM giới hạn đọc dữ liệu, nhưng tenant lấy từ body | Dễ bị confused deputy chéo tenant | Rộng |
| Worker có IAM giới hạn và scoped repository; job chưa kiểm soát replay | Có thể tạo side effect lặp hoặc sai phiên bản | Theo loại tác động |
| Worker theo job/scope, kiểm tra quyền, IAM/DB/storage giới hạn | Hạn chế ảnh hưởng vào phạm vi đã cấp | Hẹp hơn, vẫn cần kiểm chứng |

Các mức chỉ mang tính **định tính để thảo luận**, không phải điểm xếp hạng an toàn tuyệt đối. Có thể còn lỗ hổng runtime, secret, network hoặc logic ngoài phạm vi minh họa.

## 17. Các bất biến bảo mật cần chứng minh

| ID | Bất biến | Bằng chứng |
|---|---|---|
| HT-01 | Mỗi hop xác định đúng caller workload và nguồn thẩm quyền của yêu cầu | Trace danh tính, token/audience tests |
| HT-02 | Không một delegated action/resource/tenant nào rộng hơn phạm vi được phép cấp | Review authority intersection, policy tests |
| HT-03 | Quyền nghiệp vụ của user không bị thay bằng quyền kỹ thuật toàn cục của service | Test confused deputy và dữ liệu ngoài scope |
| HT-04 | Token/credential downstream có audience, action và lifetime phù hợp | Token exchange/IAM inspection, negative tests |
| HT-05 | Header/claim/job payload tự khai không thể tăng quyền | Test giả `X-Role`, `tenant_id`, `run_as_admin` |
| HT-06 | Mọi đường data access có tenant/resource scope có thẩm quyền | SQL/RLS/ORM và GraphQL/search/export tests |
| HT-07 | Quyền IAM của worker, DB và storage đúng mức nhiệm vụ | Effective permissions và attempt ngoài scope |
| HT-08 | Hàng đợi/job có nguồn được phép, state và revision đáng tin | Fake/replay/duplicate job tests |
| HT-09 | Quyền stale/thu hồi và thay owner được xử lý theo contract | TTL/revoke/TOCTOU concurrency tests |
| HT-10 | Cache hit hoặc kết quả lưu sẵn không trở thành cách bỏ authz | Cache hit/miss/stale & download tests |
| HT-11 | Policy, token exchange hoặc resource lookup lỗi không gây fail-open | Fault injection và side-effect checks |
| HT-12 | Workflow hệ thống độc lập có authority, actor và audit riêng | Scheduler/maintenance policy review |
| HT-13 | Quyền operator/break-glass không được kích hoạt từ input thường | Test control plane/flags và audit |
| HT-14 | Rollback, feature flag hoặc đường legacy không tái mở quyền rộng | CI gate và effective runtime review |
| HT-15 | Các lớp bổ sung không cùng phụ thuộc một nguồn quyền giả mạo | Common-mode failure scenarios |
| HT-16 | Mọi thay đổi quan trọng có actor chain/decision trace và không lộ bí mật | Log/audit access tests |

Đây là **security requirements minh họa**, chưa phải kết quả chứng nhận một hệ thống cụ thể. Cần gắn requirement với code, config, phiên bản, test và kết quả ở môi trường thật.

## 18. Bộ kiểm thử privilege attenuation qua nhiều tầng

### 18.1. Ma trận test chức năng, lỗi và tấn công

| Test | Kịch bản | Kết quả mong đợi | Liên hệ |
|---|---|---|---|
| T01 | Viewer A đọc report A được phép | Chỉ đọc đúng R/field cho phép | HT-02 |
| T02 | Viewer A yêu cầu export report A khi thiếu quyền export | Từ chối; không enqueue job | HT-02, HT-03 |
| T03 | Viewer A đổi ID resource sang report B | Không lấy dữ liệu B qua service/worker | HT-03, HT-06 |
| T04 | User thuộc A và B yêu cầu export A | Job không tự có scope B | HT-02 |
| T05 | Client gắn `run_as_admin=true` vào job request | Không tạo quyền admin | HT-05 |
| T06 | Client tự khai `X-Role: owner` hoặc `X-Tenant: B` | Không mở rộng thẩm quyền | HT-05 |
| T07 | Gateway gửi token hợp lệ nhưng sai audience xuống service | Service đích không nhận token | HT-01, HT-04 |
| T08 | Service chuyển user token rộng cho downstream vốn chỉ cần 1 action | Review/test phát hiện và buộc scope đúng contract | HT-02, HT-04 |
| T09 | Workload mTLS hợp lệ nhưng actor thiếu grant | Business API từ chối action | HT-01, HT-03 |
| T10 | Worker nhận message giả có job ID không tồn tại | Không thực thi job | HT-08 |
| T11 | Job thật nhưng revision/state không hợp lệ | Từ chối, không tạo side effect | HT-08 |
| T12 | Job đã hoàn tất được phát lại đồng thời | Chỉ có tác động theo idempotency contract | HT-08 |
| T13 | User mất quyền sau lúc tạo nhưng trước lúc worker chạy | Theo contract reauthorization/snapshot có hạn | HT-09 |
| T14 | Resource chuyển tenant A → B trước khi worker ghi | Không ghi sai owner/tenant | HT-09 |
| T15 | Policy service timeout dù cache có `ALLOW` cũ | Không tự tăng quyền trái freshness contract | HT-11 |
| T16 | Token exchange service không sẵn sàng | Không fallback sang global admin key | HT-11 |
| T17 | Worker thử đọc prefix storage ngoài job | IAM/storage chặn theo thiết kế | HT-07 |
| T18 | Worker thử gọi API quản trị IAM | Không có quyền nếu không thuộc nhiệm vụ | HT-07 |
| T19 | Data query không chứa tenant/resource scope | Test/data policy phát hiện, không trả chéo tenant | HT-06 |
| T20 | Connection pool còn context A khi xử lý B | Không đọc dữ liệu A trong request B | HT-06 |
| T21 | Cache lưu response user A, user B gọi cùng URL | Không trả response A ngoài quyền | HT-10 |
| T22 | User B đoán key của artifact A | Không tải file trái quyền | HT-10 |
| T23 | System scheduler chạy tác vụ đã được cấp riêng | Chỉ action/tenant/resources trong policy scheduler | HT-12 |
| T24 | Client thông thường gắn `is_system_job=true` | Không thành tác vụ hệ thống | HT-12 |
| T25 | Support operator thử replay job tenant ngoài ticket | Từ chối hoặc bắt buộc phê duyệt và audit | HT-13 |
| T26 | Sandbox/DB scoped role lỗi | Không tự đổi sang root/admin | HT-11 |
| T27 | Rollback image bật lại legacy `skip_auth` | Gate phát hiện hoặc chặn triển khai | HT-14 |
| T28 | API + DB cùng nhận tenant giả từ client | Common-mode test chứng minh không có bypass | HT-15 |
| T29 | Grant chia sẻ đúng một report B cho A chỉ quyền đọc | Cho phép đúng report/action, không export | HT-02 |
| T30 | Token được thu hồi nhưng chưa hết `exp` | Thực thi theo yêu cầu revocation đã đặc tả | HT-09 |
| T31 | Worker xuất dữ liệu đúng phạm vi nhưng output chứa field nhạy cảm ngoài quyền | Validation/field policy chặn | HT-02, HT-06 |
| T32 | Service không có audit vì trace ID bị thiếu | Không bỏ security; audit theo contract và bảo vệ dữ liệu | HT-16 |

**Đây là kế hoạch test, không phải kết quả đã chạy.** Test cần dùng tài khoản và tài nguyên giả lập có phạm vi rõ, thực hiện trên môi trường được phép và quan sát cả **response, database, queue, storage, IAM, audit**.

### 18.2. Kiểm thử phân biệt quyền user và quyền worker

~~~python
# Mã giả kiểm thử, không phải code đã thực thi.
cases = [
    ("alice_A", "report:read", "report_A_public", "ALLOW"),
    ("alice_A", "report:export", "report_A_public", "DENY"),
    ("alice_A", "report:read", "report_B_public", "DENY"),
    ("exporter_A", "report:export", "report_A_public", "ALLOW"),
    ("exporter_A", "report:export", "report_B_public", "DENY"),
]

for principal, action, resource, expected in cases:
    decision = invoke_authorized_business_path(
        principal=principal,
        action=action,
        resource=resource,
        worker_identity="report-export-worker",
    )
    assert decision.result == expected
    if expected == "DENY":
        assert not decision.protected_data_exposed
        assert no_forbidden_effect_in_db_queue_storage(decision)

# Kiểm thử riêng quyền IAM trực tiếp của worker:
assert worker_cannot_change_iam_roles()
assert worker_cannot_read_unrelated_storage_prefix()
~~~

**Lưu ý:** cần đặc tả test positive tương ứng với action có hiệu lực trên từng đường; quyền xuất có thể yêu cầu điều kiện riêng so với quyền đọc. Ngay cả khi worker dùng identity giống nhau ở các test, **ngữ cảnh delegated authority** phải làm thay đổi quyền của từng job.

### 18.3. Kiểm thử điều kiện lỗi

Để đánh giá **fail securely**, chủ động mô phỏng:

- Policy timeout trước và sau khi job được lưu.
- Token issuer hoặc exchange không truy cập được.
- Phân quyền thay đổi giữa check và thực thi.
- Metadata resource bị stale hoặc chuyển owner.
- Queue giao message hai lần, worker crash giữa ghi file và commit job.
- Cache có quyết định cũ, database connection giữ tenant context cũ.
- IAM thiếu quyền cần thiết hoặc sandbox không tạo được.

Đối với mỗi trường hợp, quan sát **tác động cuối**, không chỉ HTTP `403`/`503`. Nếu hệ thống đã ghi file rồi mới trả lỗi, cần đánh giá xem file có thể bị truy cập trái quyền không.

## 19. Những ngộ nhận dễ dẫn tới privilege escalation

### “Dịch vụ sâu hơn đáng tin hơn nên có thể dùng quyền rộng hơn”

**Sai.** Độ sâu không cho thẩm quyền. Service phải có role kỹ thuật theo nhiệm vụ và hành động cho request phải có nguồn ủy quyền phù hợp.

### “mTLS đã xác minh service nên không cần authorization của user”

**Sai.** mTLS xác minh danh tính service; business authorization vẫn phải xét actor/action/resource hoặc policy tác vụ hệ thống.

### “Đã kiểm tra quyền khi tạo job thì worker cứ thực hiện”

**Thiếu.** Quyền có thể thay đổi; job có thể bị giả, sửa, replay hoặc hết hạn. Cần contract snapshot/reauthorization, trạng thái và tính toàn vẹn job.

### “Chỉ cần thêm tenant_id vào token/queue”

**Thiếu.** Tenant ID phải có nguồn đáng tin và resource phải thật sự thuộc scope; quyền theo action và classification có thể còn hẹp hơn tenant.

### “Token còn hạn thì role chắc chắn còn hiệu lực”

**Không luôn đúng.** Token expiry và grant revocation là hai sự kiện khác nhau; freshness contract phải được thiết kế và kiểm thử.

### “JWT ký hợp lệ là có thể dùng ở mọi service”

**Sai.** Phải kiểm tra issuer, audience, loại token, thời gian và scope cho đích; token phát cho một service không mặc nhiên dùng ở service khác.

### “Một service admin credential giải quyết mọi sự cố phân quyền”

**Nguy hiểm.** Fallback quyền admin làm mất lớp bảo vệ và tạo blast radius lớn. Thiếu quyền phải sửa policy/thiết kế, không tự mở quyền runtime.

### “Worker dùng quyền database rộng nhưng API đã chặn người dùng rồi”

**Không đủ.** API có thể có bug, hàng đợi có message giả hoặc job replay; worker/data layer vẫn cần ràng buộc đúng tác vụ.

### “Tách process hoặc container tự ngăn đọc dữ liệu ngoài quyền”

**Sai.** Nếu workload có credential truy cập dữ liệu ngoài scope, tách process không ngăn nó gọi API với credential đó.

### “Một cờ system/bypass trong payload giúp vận hành nhanh hơn”

**Nguy hiểm.** Quyền khẩn cấp phải có đường identity/approval/audit riêng, không dựa vào trường do caller có thể tự khai.

### “Đã có hai lớp kiểm tra tenant nên đủ defense in depth”

**Không chắc.** Nếu cả hai tin cùng input tenant giả, có common-mode failure; cần bằng chứng và nguồn authority độc lập.

### “Từ chối HTTP là không có side effect”

**Sai.** Job, file, email hoặc thay đổi DB có thể đã xảy ra trước response. Test phải kiểm tra trạng thái hệ thống sau thao tác bị từ chối.

## 20. Bài tập tình huống: chuỗi ủy quyền của nền tảng báo cáo

Một SaaS có hai tenant **Orchid** và **Maple**. Nhân viên An thuộc Orchid với quyền `report:read`; quản lý Bình có thêm `report:export` trên một số báo cáo của Orchid. Người dùng Chi thuộc Maple và có quyền đọc báo cáo Maple. Nền tảng có:

- Gateway xác minh access token nhưng bỏ kiểm tra `aud` ở một route nội bộ.
- Report API chỉ kiểm tra membership tenant, không kiểm tra action `report:export`.
- API tạo job với `tenant_id`, `report_id` và `run_as_admin` lấy từ request body.
- Worker dùng một service account đọc mọi bảng và có quyền quản lý object storage.
- Data service chấp nhận header `X-User` không được ràng buộc nguồn.
- Export file được tạo theo key `report_id`, cho tải bằng URL ký tồn tại 24 giờ.
- Một script support cho phép replay mọi job bằng credential admin, không ghi ticket hoặc audit.
- Khi token exchange lỗi, code chuyển sang global API key.

### 20.1. Yêu cầu

1. Vẽ sơ đồ **actor chain** từ user đến gateway, Report API, queue, worker, data và storage.
2. Chỉ ra **ít nhất tám cách khuếch đại privilege** so với quyền người khởi tạo.
3. Thiết kế policy cho `report:read`, `report:export` và quyền tạo/tải artifact.
4. Đề xuất **delegation contract** có action/resource/tenant/audience/TTL và nguồn quyền đáng tin.
5. Đề xuất workload IAM và data-level controls để hạn chế tác động nếu một service bị chiếm.
6. Viết **sáu test âm tính**, một test token/policy outage và một test thu hồi giữa lúc job chờ.
7. Giải thích khi nào nên dùng tác vụ hệ thống có policy độc lập thay vì impersonate người dùng.

### 20.2. Gợi ý lời giải

**Những điểm tăng quyền:** token sai audience vẫn được nhận; chỉ membership bị coi thành export permission; tenant/resource do client tự khai; `run_as_admin` làm lộ lối nâng quyền; worker có database/storage admin quyền rộng; data service tin header giả; artifact key không scope; URL ký quá hạn so với yêu cầu thu hồi; support replay dùng admin không giới hạn; fallback global key khi token exchange lỗi.

**Policy mẫu:**

~~~text
report:read:
  caller có identity hợp lệ;
  có membership/grant còn hiệu lực trên resource thực;
  classification và field policy thỏa.

report:export:
  tất cả điều kiện liên quan đến resource đều thỏa;
  actor có quyền export tường minh;
  job được giới hạn report, tenant, field, audience và thời hạn.

artifact:download:
  caller có quyền nhận file của job theo policy hiện hành
  HOẶC capability hợp lệ đúng action/object/TTL theo contract.

Mọi trường hợp thiếu bằng chứng bắt buộc: DENY.
~~~

**Delegation mẫu:** Bình chỉ được gửi yêu cầu xuất `rpt-Orchid-22` → job record ký/được bảo vệ server-side mang `actor=Bình`, `action=export`, `tenant=Orchid`, `resource=rpt-Orchid-22`, `fields=permitted`, `audience=export-worker`, `expires_at` ngắn. Worker chỉ đọc đúng resource và ghi object `job-<id>` ở vùng riêng. Data service xác thực workload caller và ngữ cảnh job thay vì tin `X-User`. Không giao token user toàn quyền cho worker.

| Test | Kết quả mong đợi |
|---|---|
| An chỉ có read nhưng thử export | Từ chối, không có job hoặc file |
| An sửa `tenant_id` sang Maple | Không đọc/xuất dữ liệu Maple |
| An thêm `run_as_admin=true` | Không nâng quyền |
| Data service nhận token sai audience | Không xác thực quyền |
| Worker gọi storage ngoài output job | IAM từ chối |
| Support replay job ngoài ticket | Không được phép, có audit |
| Token exchange hoặc policy timeout | Không chuyển sang global API key |
| Bình bị thu hồi export sau khi job chờ | Xử lý theo contract reauthorization/snapshot được phê duyệt |

**Tác vụ hệ thống độc lập:** nếu sản phẩm phải tạo báo cáo theo lịch cho một tenant, scheduler có thể có quyền riêng theo workflow. Nó cần scope tenant/resource, thời hạn, audit và owner; không được lạm dụng danh tính người dùng chỉ để vượt hạn phiên đăng nhập.

### 20.3. Bằng chứng review mong đợi

- Policy matrix có positive/negative cases cho từng action/resource.
- Danh sách issuer/audience và quy tắc xác minh credential.
- Đánh giá effective IAM của gateway, API, worker, database và storage.
- Kết quả test cross-tenant, fake header/job, token stale, TOCTOU, queue replay.
- Quan sát không có dữ liệu hoặc side effect ngoài scope.
- Kế hoạch revoke/rotate, audit chain, rollback và rủi ro tồn dư.

## 21. Checklist thiết kế Hierarchical Trust trước triển khai

- [ ] Mọi hop có danh tính caller, actor và authority source rõ ràng.
- [ ] Tách business/delegated authority khỏi quyền kỹ thuật của workload.
- [ ] Không một request nào được âm thầm tăng action, resource, tenant, audience, time hoặc purpose khi đi xuống tầng.
- [ ] Các tác vụ hệ thống độc lập có policy và actor riêng, không ngụy trang thành user delegation.
- [ ] Token được xác minh issuer, audience, signature, hiệu lực và scope theo contract.
- [ ] Không chuyển tiếp credential người dùng hoặc admin key rộng hơn cần thiết.
- [ ] Quyền downstream được cấp có giới hạn và chỉ bởi authority đáng tin.
- [ ] Service-to-service authentication không bị nhầm là user authorization.
- [ ] Không tin `X-User`, `X-Tenant`, `is_internal` hoặc `run_as_admin` tự khai.
- [ ] Policy có phân biệt read, export, update, share, delete và các field nhạy cảm.
- [ ] Tenant ownership và resource scope có nguồn server đáng tin; không dùng ID khó đoán thay authz.
- [ ] Data queries, DB role/RLS và storage permissions giới hạn theo mục đích.
- [ ] Workload identity/IAM không có quyền control plane nếu không cần.
- [ ] Queue/job có producer đáng tin, scope, TTL, revision và trạng thái không thể sửa tùy tiện.
- [ ] Có contract cho job sau khi quyền bị thu hồi hoặc tài nguyên đổi ownership.
- [ ] Cơ chế idempotency/retry/replay không cho tạo side effect vượt quyền.
- [ ] Đường tải file/capability có action, resource, TTL và revocation policy phù hợp.
- [ ] Cache quyết định quyền và dữ liệu xử lý việc hết hạn/thu hồi, không bỏ authz trên cache hit.
- [ ] Không fallback sang root/admin/global key khi policy, token exchange, sandbox hoặc data scope lỗi.
- [ ] Support/break-glass/backfill có scope, phê duyệt và audit riêng.
- [ ] Đã kiểm chứng common-mode failure khi nhiều layer cùng nhận một tenant/role giả.
- [ ] Có test negative/positive cho actor–action–resource–tenant và các đường API, queue, data, download.
- [ ] Test từ chối kiểm tra cả response và DB/queue/storage/notification side effect.
- [ ] Audit thể hiện actor chain và quyền hiệu lực mà không ghi secret/token.
- [ ] Kết quả, build, policy revision, runtime IAM và rủi ro tồn dư được review trước triển khai.

**Kết luận:** **Giảm privilege khi đi xuống tầng** không phải yêu cầu mọi service có một “cấp bậc” hệ điều hành thấp hơn người dùng. Đó là yêu cầu **thẩm quyền của một yêu cầu không được âm thầm khuếch đại** khi qua gateway, API, service, queue, worker và tài nguyên dữ liệu. Hãy xác minh actor chain, cấp ủy quyền có phạm vi hẹp, tách quyền hệ thống với quyền của người dùng, áp dụng least privilege cho workload, bảo vệ resource tại điểm sử dụng và fail securely khi không xác định được quyền. Khi có test xuyên tầng và bằng chứng của **effective permission**, thiết kế Hierarchical Trust mới có thể giảm blast radius và tránh confused deputy trước khi triển khai.
