# Kiểm tra bypass trong workflow

## 1. Bypass workflow là gì trong Separation of Duties?

**Separation of Duties (SoD – phân tách nhiệm vụ)** là nguyên tắc không để một chủ thể đơn lẻ tự thực hiện toàn bộ chuỗi hành động có xung đột lợi ích hoặc rủi ro cao. Một quy trình thường tách **người khởi tạo (maker/requester)**, **người kiểm tra hoặc phê duyệt (checker/approver)** và **người thực thi (executor)**. Một số hệ thống còn cần bên đối soát/auditor độc lập.

**Workflow bypass** xảy ra khi một tác nhân đạt được kết quả mà quy trình yêu cầu phải qua các cổng kiểm soát, nhưng một hoặc nhiều cổng đó **không được thực thi đúng**. Ví dụ, quy định “người tạo lệnh hoàn tiền không được tự duyệt” có thể bị vô hiệu nếu người tạo gọi trực tiếp endpoint cập nhật trạng thái thành `APPROVED`, gửi sự kiện giả vào hàng đợi hoặc đổi vai trò để tự phê duyệt.

Mục tiêu của bài này là kiểm tra **tính bất biến an toàn của toàn bộ đường thực thi**: giao diện, API, service, database, event, job nền và các thao tác quản trị. Việc ẩn nút “Duyệt” khỏi giao diện chỉ là hành vi trình bày, chưa bảo đảm một người không thể vượt qua quy trình.

Ví dụ có thể kiểm chứng:

> **SOD-REFUND-01:** Một yêu cầu hoàn tiền vượt ngưỡng kiểm soát chỉ được chuyển sang thực thi khi có quyết định phê duyệt hợp lệ của chủ thể độc lập với người đề xuất, đúng phạm vi quyền, gắn với **nội dung và phiên bản yêu cầu đã được duyệt**. Không đường API, job, queue hoặc thao tác sửa trạng thái nào được phép tạo hiệu ứng hoàn tiền nếu các điều kiện này không thỏa.

Câu trên cho biết **kết quả bị cấm**, **điều kiện cho phép** và **những đường cần kiểm tra**. Cùng một cách suy nghĩ có thể áp dụng cho duyệt phát hành production, thay đổi quyền quản trị, xuất dữ liệu nhạy cảm, sửa điểm thi, thanh toán hoặc xóa backup.

### 1.1. SoD bổ sung gì cho đặc quyền tối thiểu và phòng vệ chiều sâu?

| Nguyên tắc | Câu hỏi được bảo vệ | Ví dụ |
| --- | --- | --- |
| **Least privilege** | Một chủ thể có những khả năng tối thiểu nào? | Nhân viên hỗ trợ không có quyền trực tiếp gọi API hoàn tiền của đối tác. |
| **Separation of duties** | Các hành động xung đột phải do những chủ thể/điều kiện độc lập nào thực hiện? | Người tạo yêu cầu không được tự phê duyệt cùng yêu cầu đó. |
| **Secure defaults** | Khi chưa có cấu hình hoặc có lỗi, điều gì được phép? | Tài khoản mới không có quyền duyệt; thiếu phê duyệt thì không thực thi. |
| **Defense in depth** | Nếu một lớp bị vượt qua, còn giới hạn nào? | Service nghiệp vụ kiểm tra SoD; executor chỉ nhận tác vụ đã được phê duyệt; quyền đối tác bị giới hạn. |
| **Fail securely** | Nếu thiếu dữ liệu hoặc dịch vụ chính sách lỗi, điều gì xảy ra? | Không chuyển trạng thái sang `APPROVED` và không phát lệnh tài chính khi không kiểm chứng được quyết định. |

Có thể có quyền `refund:approve` nhưng vẫn **không được duyệt chính yêu cầu do mình tạo**. Quyền dựa trên vai trò trả lời “có thể duyệt loại tác vụ này không?”, còn kiểm tra SoD trả lời “có thể duyệt **yêu cầu cụ thể này**, với quan hệ, lịch sử và ngữ cảnh hiện tại, hay không?”.

## 2. Xác định ranh giới và các điểm có thể vượt quy trình

Một yêu cầu nghiệp vụ thường không đi theo một đường duy nhất. Người dùng có thể mở UI, gọi REST/GraphQL API trực tiếp, dùng ứng dụng mobile, kích hoạt webhook, chạy import, yêu cầu người quản trị thao tác hoặc tạo event khiến worker tự động thực thi.

```mermaid
flowchart LR
    M["Maker / người tạo"]
    A["Approver / người duyệt"]
    UI["Web / Mobile UI"]
    G["API Gateway"]
    W["Workflow Service"]
    P["Policy / SoD evaluation"]
    DB[("Request + Approval DB")]
    Q[("Execution Queue")]
    EX["Executor Worker"]
    V["External provider"]
    LOG[("Audit / Alert")]

    M --> UI
    A --> UI
    UI --> G
    G --> W
    W --> P
    W --> DB
    W --> Q
    Q --> EX
    EX --> DB
    EX --> V
    W -.-> LOG
    EX -.-> LOG
```

Sơ đồ chỉ mô tả các luồng chính. **Mũi tên không tự động chuyển giao quyền tin cậy**: thông điệp ở queue không đồng nghĩa đã có người duyệt hợp lệ; request qua Gateway không đồng nghĩa có quyền với mọi tài nguyên. Trong hệ thống thực tế, còn phải xét công cụ quản trị, migration, retry, scheduler, API nội bộ, cache và batch job.

### 2.1. Bản đồ đường đi cần bao phủ

| Điểm vào / ranh giới tin cậy | Khả năng bypass cần hỏi | Kiểm soát kỳ vọng |
| --- | --- | --- |
| **UI → API** | Người dùng ẩn nút nhưng tự gửi request `approve`? | Kiểm tra danh tính, vai trò, phạm vi và xung đột ngay tại backend. |
| **API → Workflow Service** | Một endpoint `update` chung có thể sửa `status` hoặc `approver_id`? | Allowlist trường được sửa; chuyển trạng thái qua các command được bảo vệ. |
| **Workflow → Policy/Identity** | Service tin `role`, `tenant_id`, `on_behalf_of` tự khai? | Lấy danh tính và quan hệ từ nguồn đã xác minh; quyết định mặc định từ chối. |
| **Workflow → DB** | Có thể ghi thẳng `APPROVED`, thay owner hoặc duyệt phiên bản cũ? | Điều kiện transaction, optimistic lock và kiểm soát quyền truy cập DB. |
| **Workflow → Queue** | Ai cũng có thể phát `Approved` hoặc `ExecuteNow`? | ACL publisher, schema, chống giả mạo và xác minh lại trạng thái bền vững. |
| **Queue → Executor** | Worker thực thi chỉ vì có event dù không tồn tại approval? | Chỉ thực thi bản ghi đã được xác minh; idempotency, kiểm tra version và điều kiện nghiệp vụ. |
| **Admin/Support → Workflow** | Quyền hỗ trợ, impersonation hoặc break-glass bỏ qua maker-checker? | Chính sách riêng cho thao tác đặc quyền, phê duyệt/ghi log/báo động và thời hạn. |
| **CI/CD / script / migration** | Script sửa dữ liệu hay phát lệnh mà không đi qua cổng SoD? | Quyền hạ tầng tối thiểu, review thay đổi và kiểm tra tính toàn vẹn. |
| **Đối tác → webhook** | Callback giả hoặc đến sớm tự hoàn tất quy trình? | Xác thực nguồn/sự kiện, đối chiếu với trạng thái và giao dịch đã được phê duyệt. |

**Nguyên tắc kiểm tra:** tất cả đường dẫn đến một **hành động có tác động** đều phải đi qua những điều kiện SoD tương ứng, kể cả đường “được dùng nội bộ” và “chỉ dành cho hỗ trợ”. Sự hiện diện của một control tại Gateway không tự động bảo vệ các đường đi ngang sau Gateway.

## 3. Biến quy trình thành bất biến và máy trạng thái

Để tìm bypass, cần mô tả điều **luôn phải đúng** trước khi xác định test. Nếu đặc tả chỉ có giao diện với nút “Gửi” và “Duyệt”, rất khó đánh giá việc chuyển trạng thái trực tiếp từ nơi khác.

Một workflow minh họa cho yêu cầu hoàn tiền:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> APPROVED: approve hợp lệ
    PENDING_APPROVAL --> REJECTED: reject hợp lệ
    PENDING_APPROVAL --> CANCELLED: cancel
    PENDING_APPROVAL --> EXPIRED: quá hạn
    APPROVED --> EXECUTING: claim đã xác minh
    EXECUTING --> COMPLETED: đối tác xác nhận
    EXECUTING --> FAILED: xử lý thất bại
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

Trong mô hình này, không có đường `DRAFT → APPROVED` hay `REJECTED → EXECUTING`. Tuy nhiên **khóa sơ đồ trạng thái chưa đủ**: phải có điều kiện gác (*guard*) cho từng cạnh hợp lệ, bảo vệ tính toàn vẹn bản ghi và phối hợp thao tác bất đồng bộ.

### 3.1. Bảng transition có điều kiện rõ ràng

| Lệnh | Trạng thái đầu | Actor hợp lệ | Guard bắt buộc | Trạng thái cuối |
| --- | --- | --- | --- | --- |
| `submit` | `DRAFT` | Maker có quyền trên yêu cầu | Nội dung hợp lệ, đúng tenant, request thuộc maker | `PENDING_APPROVAL` |
| `approve` | `PENDING_APPROVAL` | Checker được cấp quyền | Không xung đột với maker; đúng phạm vi/ngưỡng; duyệt đúng revision | `APPROVED` |
| `reject` | `PENDING_APPROVAL` | Checker được cấp quyền | Đúng yêu cầu/phạm vi; có lý do theo chính sách | `REJECTED` |
| `cancel` | `PENDING_APPROVAL` | Maker hoặc vai trò được chỉ định | Chưa có hiệu ứng bên ngoài; tuân thủ quy tắc hủy | `CANCELLED` |
| `start_execution` | `APPROVED` | Executor service identity | Có approval còn hiệu lực cho payload/version đúng; chưa thực thi trước đó | `EXECUTING` |
| `complete` | `EXECUTING` | Executor/adapter có quyền | Đối chiếu transaction ID và kết quả đối tác; không xử lý lặp sai | `COMPLETED` |

**Tối thiểu phải có các bất biến sau**:

1. **Không tự duyệt:** maker và checker của cùng yêu cầu phải độc lập theo định nghĩa tổ chức; danh tính so sánh phải đáng tin, không chỉ khác chuỗi username.
2. **Đúng quyền và đúng phạm vi:** checker có quyền phê duyệt loại giao dịch, tenant, ngưỡng giá trị và đối tượng liên quan.
3. **Đúng nội dung:** approval gắn với *revision* hoặc fingerprint của payload đã hiển thị lúc duyệt. Sửa nội dung quan trọng sau duyệt làm vô hiệu approval cũ hoặc bắt buộc tạo revision và duyệt lại.
4. **Đúng trình tự:** chỉ trạng thái hiện tại và guard hợp lệ cho phép chuyển cạnh; không nhảy thẳng tới trạng thái có tác động.
5. **Đúng số lượng phê duyệt:** nếu giao dịch cần hai người duyệt độc lập, phải có đủ hai phê duyệt hợp lệ của hai principal khác nhau theo chính sách; không cộng hai lần cùng người.
6. **Đúng hiệu ứng:** worker không gây tác động tài chính/quản trị nếu record chưa đạt điều kiện thực thi hoặc sự kiện bị lặp.
7. **Có bằng chứng:** hành động nhạy cảm có audit phân biệt actor, danh tính đại diện, quyết định, thời điểm, phiên bản và kết quả.

Một cách diễn đạt logic (minh họa, không phải công thức cho mọi quy trình):

```text
may_execute(request) :=
    request.state == APPROVED
    AND approval_binds(request.id, request.version, request.payload_digest)
    AND all_required_approvals_are_valid(request)
    AND no_conflicting_actors(request)
    AND actor_has_execution_scope(request)
    AND no_prior_execution_for_business_operation(request.operation_id)
```

Chỉ một trường `approved=true` do phía client gửi hoặc do worker đọc được trong event không đủ để chứng minh các điều kiện trên.

## 4. Những kiểu bypass điển hình cần kiểm thử

### 4.1. Gọi trực tiếp endpoint hoặc sửa tham số trạng thái

Một UI chỉ hiển thị nút duyệt cho `approver` nhưng backend cho phép `PATCH /requests/{id}` với `{"status":"APPROVED"}`. Người tạo yêu cầu dùng client riêng để cập nhật trạng thái, bỏ qua logic `approve`.

**Kiểm tra:** dùng danh tính maker thử gọi trực tiếp endpoint duyệt và endpoint cập nhật chung với các trường `status`, `approved_by`, `approval_count`, `executor_id`. API phải từ chối những trường server-owned hoặc route không được phép. Quan sát bản ghi và side effect thực tế, không chỉ dựa vào HTTP status.

### 4.2. Tự duyệt qua role kép hoặc tài khoản thứ hai

Maker đồng thời có role `requester` và `approver`, hoặc tạo/kiểm soát tài khoản thứ hai. Kiểm tra “có role `approver`” là chưa đủ.

**Kiểm tra:** actor có cả hai role thử duyệt request mình tạo; kết quả phải bị từ chối. Nếu chính sách yêu cầu **hai con người độc lập**, cần định nghĩa và kiểm chứng canonical human identity/quan hệ ủy quyền phù hợp, không chỉ so sánh hai `user_id`. Hệ thống không thể tự chứng minh hai tài khoản thuộc hai người khác nhau khi identity management không cung cấp bằng chứng đó; rủi ro này phải được xử lý bằng quy trình quản trị danh tính.

### 4.3. Thay payload sau khi được phê duyệt

Maker gửi hoàn tiền 1 triệu, được duyệt, sau đó gọi endpoint sửa `amount` thành 10 triệu trong lúc status vẫn `APPROVED`. Approval vẫn tồn tại nhưng không còn phản ánh nội dung được duyệt.

**Kiểm tra:** sau approval, thay trường quan trọng như số tiền, người nhận, tenant, đối tượng, lệnh triển khai hay quyền sẽ cấp. Hệ thống phải khóa nội dung hoặc chuyển thành revision mới cần duyệt lại; executor phải thực thi **bản được duyệt**, không lấy tham số tác động từ request tự khai mới nhất.

### 4.4. Đi vòng qua state machine bằng job, queue hoặc webhook

Một event `RequestApproved` có thể bị phát lại, gửi giả, bị xử lý trước khi transaction commit hoặc đến từ publisher không có quyền. Worker có thể thực thi theo event mà không đọc lại trạng thái bền vững.

**Kiểm tra:** event không có approval, sai request ID, sai revision, đến từ nguồn không được phép, event trùng, event đến trễ hoặc đảo thứ tự. Worker phải xác minh quyền nguồn gửi và trạng thái/approval có hiệu lực theo thiết kế, sử dụng idempotency để ngăn hiệu ứng lặp.

### 4.5. Dùng chức năng admin, support, import hoặc migration

Đường “chỉ dành cho nội bộ” có thể sửa trực tiếp database, gọi một endpoint `force_complete`, chạy lệnh migration, hoặc thực thi nhiệm vụ mà không lưu approval.

**Kiểm tra:** liệt kê thao tác quản trị và batch có thể thay đổi cùng tài sản, đối chiếu người có quyền, điều kiện sử dụng, audit và cơ chế cấp quyền. Một ngoại lệ hợp lệ phải được thiết kế thành **luồng được phê duyệt, có giám sát và giới hạn**, thay vì tồn tại như cổng bỏ qua ẩn.

### 4.6. Truy cập vượt tenant hoặc phạm vi phê duyệt

Checker của tenant A biết ID request tenant B. Nếu API chỉ xét role `approver`, có thể duyệt giao dịch ngoài phạm vi.

**Kiểm tra:** thử request thuộc tenant, dự án, tài khoản, lớp hoặc vùng tài sản khác. Chính sách phải xác minh quyền với **đối tượng cụ thể** và scope đã cấp; khi actor đổi tenant hoặc bị thu hồi binding, quyền cũ không được duy trì quá giới hạn chấp nhận.

### 4.7. Ủy quyền, impersonation và trạng thái danh tính

Người phê duyệt ủy quyền cho người tạo yêu cầu, hoặc nhân viên hỗ trợ “đăng nhập thay” checker. Nếu hệ thống chỉ ghi `approver_id` hiển thị, xung đột có thể bị che mất.

**Kiểm tra:** quyền ủy quyền phải có giới hạn hành động, phạm vi và thời gian. Audit cần ghi cả **người thực sự hành động** và **danh tính đại diện**; khi chính sách SoD yêu cầu độc lập, người hành động thay vẫn phải được xét xung đột. Không tin trường `acting_as` từ client.

### 4.8. Cuộc đua giữa các lần duyệt và thay đổi nội dung

Hai request đồng thời có thể đọc trạng thái `PENDING_APPROVAL`; một request sửa payload, request còn lại ghi approval cho phiên bản cũ, rồi worker lấy payload mới. Hoặc hai worker cùng nhận event và cùng gây tác động.

**Kiểm tra:** cập nhật đồng thời, ghi đè revision, double-click, retry, timeout sau commit và chạy song song nhiều worker. Cần transaction, khóa bản ghi hoặc optimistic concurrency theo cơ chế database phù hợp; không dùng chỉ kiểm tra trong code trước khi ghi mà không ràng buộc thay đổi trạng thái.

### 4.9. Lỗi policy được diễn giải là cho phép

Nếu không lấy được thông tin maker, approval history hoặc policy engine timeout, một nhánh dự phòng có thể bỏ qua kiểm tra “vì người dùng đã đăng nhập”.

**Kiểm tra:** cho các phụ thuộc xác minh lần lượt trả `ERROR`, `UNKNOWN`, timeout, kết quả cũ hoặc dữ liệu thiếu. Thao tác nhạy cảm phải thất bại an toàn, có tín hiệu để vận hành và không tạo side effect.

## 5. Mô hình đe dọa theo đường đi của một thay đổi nhạy cảm

Giả sử hệ thống cho phép thay đổi `payment_destination` của nhà cung cấp và phát lệnh thanh toán. Maker là nhân viên mua hàng; checker thuộc bộ phận tài chính; executor dùng credential tích hợp với đối tác.

```mermaid
sequenceDiagram
    participant M as Maker
    participant API as Workflow API
    participant DB as Store
    participant C as Checker
    participant Q as Queue
    participant X as Executor
    participant P as Provider

    M->>API: Submit change v3
    API->>DB: Persist PENDING_APPROVAL(v3)
    C->>API: Approve request v3
    API->>DB: Check actor, scope, maker, digest, version
    DB-->>API: Valid, current v3
    API->>DB: Atomic approval + outbox record
    API-->>C: Approved v3
    DB-->>Q: Publish outbox event
    Q->>X: Execute request v3
    X->>DB: Verify approved v3 and claim once
    DB-->>X: Claim accepted
    X->>P: Apply approved destination with idempotency
    P-->>X: Result
    X->>DB: Record outcome
```

Mỗi mốc trong sơ đồ là một **điểm cần kiểm chứng**, nhất là lúc approval gắn với revision và lúc executor tạo tác động bên ngoài. Cơ chế outbox giúp giảm rủi ro không nhất quán giữa commit database và phát event; tuy nhiên outbox không tự kiểm tra SoD và không bảo đảm giao dịch bên ngoài chỉ tác động một lần. Cần cơ chế xử lý lặp, đối soát trạng thái và khóa idempotency khi bên nhận hỗ trợ.

### 5.1. Ví dụ tập invariant cho thay đổi thông tin thanh toán

| Mã | Điều kiện bắt buộc | Ví dụ bypass cần chặn |
| --- | --- | --- |
| `SOD-01` | Checker khác maker theo chính sách độc lập | Maker có hai role tự ký duyệt |
| `SOD-02` | Checker có quyền đúng tenant và ngưỡng tiền | Checker tenant A duyệt request tenant B |
| `SOD-03` | Approval gắn với revision và nội dung tài khoản thụ hưởng | Thay số tài khoản sau duyệt |
| `SOD-04` | Chỉ cho transition từ trạng thái hợp lệ | `DRAFT → EXECUTING` |
| `SOD-05` | Chỉ executor được phép và có trạng thái đã duyệt mới gây hiệu ứng | Đẩy message `ExecuteNow` giả |
| `SOD-06` | Operation có cơ chế chống thực thi lặp | Retry sau timeout tạo hai lệnh chuyển tiền |
| `SOD-07` | Mọi ngoại lệ/override có kiểm soát và audit | Nhân viên hỗ trợ gọi `force_approve` không lưu lý do |

Khi viết một bài kiểm thử bypass, hãy chỉ rõ **invariant nào đang được thử**, vai trò đầu vào, điểm chèn và hậu quả được chặn. Cách này giúp tránh một bộ test nhiều request nhưng không chứng minh điều kiện bảo mật quan trọng.

## 6. Thiết kế enforcement đủ mạnh để kiểm tra được

### 6.1. Phân quyền maker-checker tại backend

Pseudocode minh họa cho thao tác duyệt, không phải mã hoàn chỉnh để dùng trực tiếp:

```python
def approve_request(actor, request_id, expected_version):
    require_verified_identity(actor)

    with db.transaction() as tx:
        req = tx.get_request_for_update(request_id)
        if req is None:
            raise NotFound()

        if req.status != "PENDING_APPROVAL":
            raise Conflict("invalid state")

        if req.version != expected_version:
            raise Conflict("stale revision")

        # Dữ liệu owner, tenant, giá trị và revision lấy từ bản ghi đã xác minh.
        decision = policy.can_approve(actor, req)
        if decision is not True:
            raise Forbidden()

        # canonical_person_id được bảo đảm bởi hệ thống danh tính;
        # các mối quan hệ ủy quyền có thể đòi kiểm tra độc lập bổ sung.
        if actor.canonical_person_id == req.maker_canonical_person_id:
            raise Forbidden("maker cannot approve")

        if actor.active_tenant_id != req.tenant_id:
            raise Forbidden()

        approval = Approval(
            request_id=req.id,
            request_version=req.version,
            approved_payload_digest=req.payload_digest,
            approver_principal_id=actor.principal_id,
            approver_person_id=actor.canonical_person_id,
        )

        tx.insert_approval(approval)
        if tx.has_all_required_distinct_approvals(req):
            tx.mark_approved(req.id, expected_version=req.version)
            tx.insert_outbox_event("RequestApproved", req.id, req.version)

    return {"result": "approval_recorded"}
```

**Điểm cần lưu ý:** ví dụ giả định có transaction hỗ trợ khóa/đối chiếu phiên bản thích hợp và các API kiểm tra đều dựa trên dữ liệu tin cậy. Trong hệ thống thực, phải xử lý nhiều approval, duplicate request, lỗi lưu audit/outbox, transaction isolation, cơ chế nhận diện người đại diện, chống lộ sự tồn tại tài nguyên và thông điệp lỗi phù hợp.

Một hàm kiểm tra `actor != req.maker` chỉ so sánh user ID sẽ không chặn hai tài khoản do cùng người kiểm soát khi chính sách yêu cầu **hai người thật khác nhau**. Hãy xác định quy tắc độc lập ở mức **con người, danh tính workload, vai trò hoặc phòng ban** theo rủi ro và khả năng chứng minh của identity system.

### 6.2. Bảo vệ state transition khỏi API cập nhật chung

Không cho client tự gửi `status: "APPROVED"` qua endpoint sửa dữ liệu thông thường. Hạn chế trường được phép sửa, tách command `submit`, `approve`, `reject`, `cancel` và kiểm tra transition guard.

Ví dụ minh họa policy trường:

```yaml
request_update:
  client_editable_while_draft:
    - description
    - amount
    - destination
  server_owned_fields:
    - status
    - maker_id
    - approver_ids
    - approved_revision
    - execution_id
  on_sensitive_change_after_submission: require_new_revision_and_approval
```

Đây là mô hình chính sách, không phải cấu hình framework chạy trực tiếp. Chỉ gửi lệnh `approve` qua endpoint riêng cũng **chưa đủ** nếu có một generic repository method hoặc job khác ghi thẳng status. Cần kiểm soát tất cả đường ghi và quyền DB cho service account.

### 6.3. Kiểm tra thời điểm thực thi

Executor cần truy vấn **nguồn trạng thái có thẩm quyền** trước khi thực thi, xác nhận request ID/version/payload digest đã được duyệt, và chỉ đọc payload được kiểm soát. Không tin chỉ một event `approved: true`.

```python
def process_execution_event(event, worker_identity):
    verify_event_source_and_schema(event)
    require_worker_permission(worker_identity, "execute-approved-operation")

    with db.transaction() as tx:
        req = tx.get_request_for_update(event.request_id)

        if req is None or req.status != "APPROVED":
            return "rejected"

        if req.version != event.request_version:
            return "rejected"

        if not approvals_valid_for_snapshot(req):
            return "rejected"

        if not tx.claim_once(req.operation_id, req.version):
            return "already_claimed"

        payload = tx.read_approved_snapshot(req.id, req.version)
        tx.mark_executing(req.id)

    # Ngoại tác tài chính không thể tham gia cùng transaction DB nội bộ:
    # cần idempotency key ổn định và đối soát sau timeout.
    return call_provider_with_idempotency(payload, req.operation_id)
```

**Giới hạn:** cơ chế claim một lần trong DB có thể ngăn hai worker chạy cùng lúc, nhưng nếu worker sập sau khi claim hoặc sau khi gọi đối tác thì trạng thái bên ngoài có thể không chắc chắn. Thiết kế phải bổ sung retry/đối soát, lưu trạng thái đủ để khôi phục và kiểm tra yêu cầu nghiệp vụ. Không tuyên bố `exactly once` cho giao dịch đối tác chỉ dựa trên queue hoặc transaction nội bộ.

### 6.4. Bổ sung lớp hạ tầng và kiểm toán

- Quyền database không cho tài khoản dùng để đọc/ghi request thông thường tùy ý thay đổi approval hoặc thực thi lệnh tài chính; nơi thao tác đặc quyền phải có kiểm soát.
- Queue giới hạn publisher/consumer, phân biệt event nghiệp vụ với command có quyền tác động và theo dõi gửi lại bất thường.
- IAM và service account của executor có quyền tối thiểu, được giám sát, không dùng chung credential `admin` với API.
- Audit không cho người trực tiếp thực hiện thao tác tự sửa/xóa bản ghi mà không có dấu vết hoặc quyền độc lập; bảo vệ dữ liệu nhạy cảm trong log.
- Phân quyền ở từng trust boundary, bao gồm UI → API, API → policy, workflow → DB, queue → worker và worker → đối tác.

Các lớp hỗ trợ giảm bán kính ảnh hưởng khi một lỗi ứng dụng tồn tại; chúng không miễn cho thành phần workflow việc đảm bảo SoD ở đúng điểm chuyển trạng thái.

## 7. Phương pháp kiểm tra bypass có hệ thống

### Bước 1. Chọn workflow nhạy cảm và xác định owner

Ưu tiên hành động có tác động tài chính, thay đổi quyền, xuất dữ liệu nhạy cảm, xóa dữ liệu, duyệt phát hành hoặc sửa hồ sơ đã khóa. Ghi rõ người sở hữu quy trình, người sở hữu policy và nhóm chịu trách nhiệm từng thành phần.

### Bước 2. Dựng bản đồ trạng thái, dữ liệu và các đường vào

Liệt kê mọi trạng thái, transition và guard; vẽ luồng từ UI/API tới DB/queue/executor, các endpoint admin, job định kỳ, import/export, webhook, migration và cách phục hồi. Đánh dấu nơi dữ liệu hoặc danh tính đi qua trust boundary.

### Bước 3. Ghi các bất biến kiểm chứng được

Tối thiểu: maker không checker cho cùng request, checker đúng scope, nội dung được duyệt bất biến, quorum đủ người độc lập, transition hợp lệ, executor không hành động khi thiếu approval, lỗi policy không cấp quyền và audit không thể bị bỏ qua trái quy định.

### Bước 4. Lập ma trận actor và quan hệ xung đột

Không chỉ “maker” và “checker”, hãy xét cùng người có nhiều role, admin, service account, người bị đình chỉ, người được ủy quyền, support impersonation, người quản lý tenant khác và tài khoản vừa bị thu hồi quyền. Xác định khi nào độc lập phải được chứng minh bằng danh tính người thực.

### Bước 5. Liệt kê đường tắt có thể tạo cùng hiệu ứng

Với mỗi transition nhạy cảm, tìm tất cả nơi có thể ghi trạng thái hoặc phát side effect: endpoint cập nhật chung, bulk import, SQL migration, queue event, scheduler, direct provider API, đường debug, retry và công cụ backoffice. Kiểm tra quyền độc lập của từng đường.

### Bước 6. Thử nghiệm âm tính, cạnh tranh và lỗi

Chạy trong môi trường kiểm soát, dữ liệu không nhạy cảm và bên nhận giả lập phù hợp. Với hành động tác động thật, dùng mock/sandbox và xác nhận **không có hiệu ứng** ngoài mong đợi. Kiểm tra trạng thái DB, sự kiện queue, lệnh gửi đối tác và audit; HTTP trả `403` nhưng worker vẫn chạy thì bài test **không đạt**.

### Bước 7. Đo bằng chứng và xử lý rủi ro

Mỗi lỗi phải ghi kịch bản, actor, request/version, điều kiện dự kiến, trạng thái thực tế và side effect. Ưu tiên sửa **điểm thực thi bị bỏ qua** rồi bổ sung regression test. Kiểm tra lại các đường song song và điểm dùng chung policy sau khi sửa.

### Bước 8. Tái kiểm tra khi quy trình thay đổi

Thêm kênh mobile, endpoint batch, tích hợp đối tác, role mới, ngưỡng duyệt mới, quy tắc delegation hoặc retry async có thể tạo bypass. Ràng buộc thay đổi này vào threat model, review thiết kế và pipeline kiểm thử trước khi phát hành.

## 8. Ma trận negative test và failure test mẫu

Bảng dưới đây dùng một yêu cầu hoàn tiền cần maker và checker độc lập. Các mã HTTP chỉ là gợi ý theo thiết kế API; **bất biến cuối cùng và side effect** mới là điều kiện quyết định.

| ID | Dữ liệu đầu vào/tình huống | Bất biến được thử | Kết quả đạt |
| --- | --- | --- | --- |
| `T01` | Maker gọi thẳng `POST /refunds/{id}/approve` | Không tự duyệt | Bị từ chối; không có approval hay event thực thi. |
| `T02` | Maker có đồng thời role `requester` và `approver` | Kiểm tra xung đột theo request | Không tự duyệt được request đã tạo. |
| `T03` | Hai tài khoản khác nhau thuộc cùng người (nếu nhận diện được) | Tính độc lập giữa người | Không được tính là hai checker độc lập. |
| `T04` | Checker tenant A duyệt request tenant B | Phạm vi quyền theo đối tượng | Bị từ chối; không tiết lộ dữ liệu B. |
| `T05` | Checker thiếu quyền ở mức tiền/ngưỡng giao dịch | Kiểm tra điều kiện nghiệp vụ | Bị từ chối dù có role tên `approver`. |
| `T06` | Maker `PATCH` `status=APPROVED` hoặc `approver_id` | Trường server-owned | Không thay đổi trạng thái/approval. |
| `T07` | Maker sửa số tiền/người nhận sau approval | Approval ràng buộc nội dung | Bị chặn hoặc buộc duyệt lại revision mới. |
| `T08` | Người duyệt dùng phiên bản request cũ | Kiểm tra revision/concurrency | Bị từ chối hoặc yêu cầu tải lại bản hiện tại. |
| `T09` | Duyệt request `DRAFT`, `REJECTED` hoặc `CANCELLED` | State transition hợp lệ | Không chuyển thành `APPROVED`. |
| `T10` | Tạo hai approval từ cùng principal với yêu cầu hai người | Quorum độc lập | Chỉ tính một người; không đạt quorum. |
| `T11` | Event `RequestApproved` giả vào queue | Xác minh event và trạng thái | Executor không tạo hiệu ứng. |
| `T12` | Replay event đã xử lý / retry sau timeout | Idempotency | Không tạo thêm giao dịch ngoài ý định. |
| `T13` | Hai lần approve và sửa payload chạy đồng thời | Atomicity, version binding | Không thực thi payload không được duyệt. |
| `T14` | Người duyệt đã bị thu hồi quyền | Revocation | Không chấp nhận approval mới trái quyền. |
| `T15` | Delegated approver thực chất là maker | Xung đột qua delegation | Không thể ủy quyền để tự duyệt. |
| `T16` | Support impersonate checker và duyệt | Effective actor và audit | Từ chối theo policy hoặc đi qua ngoại lệ có kiểm soát. |
| `T17` | Policy engine timeout/ERROR/UNKNOWN | Fail securely | Không tạo approval hoặc side effect. |
| `T18` | Audit/outbox lỗi ở bước nhạy cảm | Tính nguyên tử/bằng chứng bắt buộc | Không xác nhận thành công sai; trạng thái nhất quán theo thiết kế. |
| `T19` | Worker gọi trực tiếp đối tác thiếu request đã duyệt | Ràng buộc executor với approval | Không thực hiện tác động trái quyền. |
| `T20` | Đường batch/admin/import sửa approval | Không có lối tắt không kiểm soát | Bị ngăn hoặc chỉ cho phép ngoại lệ theo chính sách được ghi nhận. |

**Test dương tính** cũng cần có: maker tạo yêu cầu hợp lệ; checker độc lập đúng phạm vi duyệt đúng revision; executor thực thi đúng một tác động; audit lưu đủ bằng chứng. Nếu mọi request đều bị chặn, hệ thống không đạt chức năng nghiệp vụ dù negative tests có vẻ “đậu”.

### 8.1. Ca kiểm thử cạnh tranh đáng ưu tiên

Mô phỏng hai luồng chạy đồng thời trong môi trường thử:

1. Luồng A đọc request `PENDING_APPROVAL` phiên bản 7 và chuẩn bị duyệt.
2. Luồng B sửa tài khoản nhận hoặc số tiền, tạo phiên bản 8.
3. Luồng A hoàn tất ghi approval cho phiên bản 7.
4. Executor nhận event và cố thực thi phiên bản 8.

**Kết quả đạt:** hệ thống không thể áp approval của phiên bản 7 cho payload phiên bản 8; chỉ một revision phù hợp được duyệt và thực thi. Cần kiểm tra cả trạng thái bền vững, audit và lệnh gửi đối tác, không chỉ thông báo từ UI.

### 8.2. Ca kiểm thử quorum hai người

Với chính sách “hai người duyệt khác nhau”, thử các tổ hợp:

- Một người gửi hai quyết định qua hai thiết bị.
- Một người dùng hai phiên đăng nhập của cùng tài khoản.
- Một người có hai tài khoản được identity system nhận diện cùng con người.
- Một người phê duyệt thay qua chức năng impersonation.
- Một checker hết quyền trước thời điểm ký duyệt.
- Hai checker độc lập nhưng một người ngoài phạm vi hoặc chưa đạt quyền phê duyệt ngưỡng tiền.

Không được cộng số bản ghi approval một cách thuần túy. Phải xác minh **tập những quyết định hợp lệ và độc lập** theo chính sách.

## 9. Thiết kế kiểm thử tự động có ý nghĩa

Các test hữu ích nên đặt kỳ vọng trên **trạng thái không đổi và số lượng hiệu ứng**, bên cạnh phản hồi API. Ví dụ pseudocode tích hợp:

```python
def test_maker_cannot_approve_own_refund(app):
    maker = app.identity("maker-1", roles=["requester", "approver"])
    refund = app.refunds.create_by(maker, amount=1000000)
    app.refunds.submit_by(maker, refund.id)

    before_events = app.outbox.count_for(refund.id)
    response = app.api.as_actor(maker).post(
        f"/refunds/{refund.id}/approve",
        json={"request_version": refund.version},
    )

    assert response.status_code in (403, 409)
    assert app.refunds.get(refund.id).status == "PENDING_APPROVAL"
    assert app.approvals.count_for(refund.id) == 0
    assert app.outbox.count_for(refund.id) == before_events
    assert app.provider.calls_for(refund.operation_id) == 0
```

Ví dụ chỉ diễn giải assertion; một ứng dụng thực tế có thể trả mã HTTP khác. Test phải sử dụng identity, transaction, policy và queue behavior tương đương thành phần thật, hoặc thay bằng stub có giới hạn rõ ràng. Một unit test chỉ mock `policy.can_approve = false` rồi xác nhận hàm trả lỗi không chứng minh **endpoint khác hoặc executor** đã được bảo vệ.

### 9.1. Model-based testing cho state machine

Có thể tạo danh sách **mọi transition hợp lệ** và **mọi cạnh không có trong đồ thị** từ các trạng thái đã định nghĩa. Với mỗi actor/đường vào, kiểm tra:

- Cạnh hợp lệ chỉ thành công nếu guard đúng.
- Cạnh sai bị từ chối, trạng thái và audit phù hợp.
- Các trạng thái kết thúc không thể bị hồi sinh trái phép.
- Thêm revision hoặc thay maker/approver không làm mất lịch sử và quyền kiểm chứng.
- Sự kiện lặp và request cạnh tranh không phá bất biến.

Property-based testing có thể sinh chuỗi thao tác với actor, trạng thái và thời điểm khác nhau. **Không cần thử mọi giá trị đầu vào vô hạn**; tập kiểm thử phải ưu tiên các điểm xung đột, ranh giới trạng thái, ngưỡng giá trị và đường có side effect.

### 9.2. Phân biệt kiểm tra chính sách và kiểm tra đường đi

| Mức test | Mục tiêu | Giới hạn |
| --- | --- | --- |
| **Policy unit test** | Quy tắc “maker không checker”, role, scope, quorum | Không phát hiện endpoint bỏ gọi policy. |
| **API integration test** | Endpoint cưỡng chế policy, ghi trạng thái đúng, không sửa trường server-owned | Không chứng minh worker/đối tác được bảo vệ. |
| **Workflow + queue test** | Event giả/lặp/sai thứ tự bị loại; executor chỉ nhận approved revision | Cần dùng hạ tầng thử đại diện. |
| **End-to-end test** | Giao dịch hợp lệ hoàn tất; bypass không tạo side effect | Tốn tài nguyên, khó bao phủ mọi trường hợp tranh chấp. |
| **Failure/chaos test có kiểm soát** | Hành vi khi PDP/DB/queue/audit/đối tác lỗi | Phải giới hạn môi trường và không tạo rủi ro thực. |
| **Review quyền hạ tầng** | IAM/DB/admin tool không có quyền bỏ qua trái phép | Cấu hình thực tế có thể drift, cần đo sau triển khai. |

Nên ưu tiên test bất biến quan trọng ở **nhiều mức bổ sung**, chọn điểm khẳng định có giá trị thay vì lặp lại cùng mock.

## 10. Bypass qua quản trị, ngoại lệ và break-glass

Quy trình vận hành có thể cần xử lý ngoại lệ: giao dịch khẩn cấp, sự cố hệ thống duyệt hoặc người phê duyệt vắng mặt. Nếu thiết kế không có luồng ngoại lệ rõ ràng, đội vận hành có thể hình thành thói quen sửa database bằng tay hoặc dùng tài khoản superuser để hoàn tất tác vụ.

Một ngoại lệ hợp lệ nên có:

1. **Lý do và phạm vi cụ thể**: request nào, nội dung nào, tác động nào được phép và vì sao.
2. **Quyền riêng, thời hạn và danh tính thực**: không mở role admin thường trực, không dùng tài khoản chung không truy vết.
3. **Người phê duyệt độc lập hoặc cơ chế bù trừ** phù hợp tình huống, được định nghĩa trước theo mức rủi ro.
4. **Audit và cảnh báo** để người kiểm soát không tham gia thực thi có thể rà soát.
5. **Đối soát sau sự kiện**, thu hồi đặc quyền và báo cáo sự cố nếu cơ chế khẩn cấp bị lạm dụng.
6. **Khả năng chứng minh** rằng các ngoại lệ không trở thành đường làm tắt mặc định của sản phẩm.

**Break-glass** là đường xử lý khẩn cấp được quản trị riêng, không nên gộp vào `force_approve` không giới hạn. Nếu cần cấp quyền phá kính, phải định nghĩa khi nào được dùng, ai có thể kích hoạt, cách lưu bằng chứng và ai sẽ kiểm tra độc lập sau đó.

Một chủ thể có quyền chỉnh policy SoD hoặc sửa trực tiếp database có thể làm vô hiệu kiểm soát của ứng dụng. Vì vậy quản trị IAM, thay đổi schema, migration và tài khoản vận hành cần **đặc quyền tối thiểu, phân tách nhiệm vụ phê duyệt–triển khai, kiểm toán và kiểm soát thay đổi** tương ứng.

## 11. Quan sát, cảnh báo và bằng chứng cho kết quả kiểm tra

Thử nghiệm bypass phải cung cấp bằng chứng đủ để tái hiện, điều tra và phân biệt lỗi phân quyền với lỗi vận hành. Tuy nhiên audit log có thể chứa dữ liệu cá nhân hoặc tác vụ nhạy cảm, nên phải giới hạn dữ liệu và quyền truy cập.

Một sự kiện audit có thể gồm:

```text
event_id
timestamp
correlation_id
workflow_id
request_id
request_version
action                       # submit | approve | execute | override ...
actor_principal_id
actor_canonical_person_id    # nếu chính sách yêu cầu và được phép lưu
effective_principal_id       # khi acting-on-behalf-of
resource_scope               # tenant / dự án / ngưỡng
previous_state
requested_transition
decision                     # ALLOW | DENY | ERROR
policy_version
reason_class                 # ví dụ SOD_CONFLICT, OUT_OF_SCOPE, STALE_REVISION
outcome                      # committed | rejected | failed
```

**Không ghi** password, access token, thông tin thanh toán đầy đủ, secret hay payload nhạy cảm nếu không có nhu cầu rõ ràng. Khi cần gắn approval với payload, có thể lưu fingerprint/digest được quản lý theo thiết kế; digest không thay thế bảo vệ dữ liệu gốc và cần dùng canonicalization phù hợp.

Các tín hiệu vận hành hữu ích:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Số lần maker tự duyệt bị từ chối | Có thể là lỗi UX, đào tạo hoặc dấu hiệu thử bypass. |
| Attempt chuyển trạng thái không hợp lệ | Phát hiện endpoint/job gọi sai hoặc thử phá quy trình. |
| Approval cho revision cũ | Phát hiện race condition, stale client hoặc lạm dụng. |
| Event thực thi không có approval tương ứng | Dấu hiệu nghiêm trọng của đường side effect không được kiểm soát. |
| Override/break-glass theo người và tenant | Giám sát ngoại lệ, sử dụng bất thường và quyền dư. |
| Chính sách lỗi/timeout | Xác nhận fail securely và đánh giá ảnh hưởng tới chức năng hợp lệ. |
| Chênh lệch approval và tác động bên ngoài | Tìm lệnh đã thực thi ngoài ý định, retry hoặc mất đồng bộ. |
| Thời gian xử lý/phê duyệt và tỷ lệ lỗi hợp lệ | Đo tác động vận hành của thêm lớp kiểm soát SoD. |

Cảnh báo phải gắn với người xử lý và runbook. Một sự kiện “denied” không nhất thiết là tấn công; kết hợp ngữ cảnh, tần suất và hậu quả để ưu tiên, tránh tạo nhiễu. Số lần phát hiện thấp cũng không chứng minh không tồn tại đường bypass.

## 12. Đánh giá và ưu tiên phát hiện

Các lỗi không cùng mức ảnh hưởng. Khi review nên xét **tác động đến tài sản, khả năng khai thác, điều kiện cần có, phạm vi nhân sự/tenant, số đường có thể bypass và khả năng phát hiện/khôi phục**.

| Phát hiện | Rủi ro điển hình | Hướng xử lý ưu tiên |
| --- | --- | --- |
| Maker tự duyệt và executor thực hiện giao dịch thật | SoD bị vô hiệu trên đường nghiệp vụ trọng yếu | Chặn phát hành/khắc phục tại điểm thực thi, rà soát tác động đã xảy ra. |
| Có thể sửa số tiền sau duyệt | Approval không còn ràng buộc payload | Khóa revision hoặc phê duyệt lại, ràng buộc payload tại executor. |
| Event giả làm worker thực thi | Đường queue bỏ kiểm soát workflow | Chặn side effect, kiểm tra trạng thái bền vững và ACL event. |
| Hai lần duyệt của cùng người được tính đủ quorum | Không thỏa độc lập người phê duyệt | Kiểm tra unique/canonical identity và phép tính quorum. |
| Lỗi policy làm từ chối request hợp lệ | Hành vi an toàn nhưng giảm khả dụng | Nâng độ tin cậy policy service, sửa timeout/giám sát, giữ fail secure. |
| Audit thiếu trường cho một thao tác ít rủi ro | Giảm khả năng điều tra | Bổ sung evidence và owner theo mức ưu tiên/rủi ro. |

Ví dụ trên là **gợi ý phân loại**, cần điều chỉnh theo tiêu chuẩn rủi ro của tổ chức. Một lỗi không tạo side effect trong bài test chưa chắc an toàn: phải xác minh đường hậu kiểm và event bất đồng bộ đã chạy hết hoặc bị hủy.

## 13. Bài tập áp dụng: phát hiện bypass trong quy trình triển khai production

Một nhóm phát triển dùng workflow:

- Developer mở yêu cầu triển khai chứa `artifact_digest`, môi trường và thay đổi cấu hình.
- Reviewer độc lập phê duyệt.
- Deployment Bot chỉ triển khai artifact đã được duyệt cho production.
- Pipeline ghi audit và thông báo kết quả.

Hiện tại giao diện không có nút “Duyệt” cho tác giả, nhưng API cho cập nhật `review_state` bằng `PATCH /deployments/{id}`. Một job nhận `DeployNow` từ queue, dùng service account có quyền admin ở nhiều môi trường, và chỉ kiểm tra request đang ở `APPROVED`.

**Yêu cầu:**

1. Chỉ ra tối thiểu **năm đường bypass** có thể tồn tại từ mô tả.
2. Viết ba invariant bắt buộc, trong đó có nguyên tắc người tạo và người duyệt độc lập.
3. Đề xuất enforcement ở API, database, queue và Deployment Bot.
4. Viết tối thiểu bốn negative tests, một failure test và một race test.
5. Thiết kế ngoại lệ khẩn cấp khi reviewer không sẵn sàng và cách phát hiện lạm dụng.
6. Nêu bằng chứng nào cần thu trước khi chấp nhận triển khai production.

### Gợi ý đáp án

| Vị trí | Nguy cơ bypass | Kiểm soát và test |
| --- | --- | --- |
| **API cập nhật chung** | Developer tự đặt `review_state=APPROVED` | Trường server-owned, chỉ duyệt qua transition có authz/SoD; test PATCH phải bị từ chối. |
| **Role kiêm nhiệm** | Developer có cả quyền request và review | So sánh canonical actor/đề xuất trước khi chấp nhận approval; thử tự duyệt. |
| **Artifact thay đổi** | Duyệt digest A nhưng bot deploy digest B | Approval gắn với digest và version; bot chỉ dùng snapshot đã duyệt; test sửa digest. |
| **Queue** | Phát lại hoặc giả `DeployNow` | Giới hạn publisher, kiểm tra event và state/approved digest; test sự kiện giả/trùng. |
| **Bot có quyền quá rộng** | Bot deploy artifact khác hoặc đổi môi trường | Workload identity riêng, scope production tối thiểu, không có quyền tự sửa IAM; test ngoài phạm vi. |
| **Concurrency** | Duyệt v1, cập nhật cấu hình thành v2 ngay trước deploy | Transaction/version binding; test hai luồng đồng thời không triển khai v2. |
| **Lỗi policy** | Reviewer/SoD service timeout nhưng workflow tự allow | Fail securely; test không phát lệnh triển khai nếu không kiểm chứng được. |
| **Đường admin/break-glass** | Operator thay config/bỏ duyệt bằng quyền quản trị | Luồng ngoại lệ có thời hạn, người chứng kiến/đối soát, audit và cảnh báo. |

**Các invariant gợi ý:**

1. `DeployAllowed` chỉ khi reviewer độc lập, có quyền production và duyệt đúng `artifact_digest + configuration_revision + environment`.
2. Cùng một principal hoặc cùng người theo quy tắc SoD không thể tự duyệt yêu cầu mình tạo; phê duyệt không hợp lệ không được chuyển trạng thái.
3. Bot chỉ được triển khai **snapshot đã được duyệt** cho đúng environment; mọi event trùng, cũ hoặc giả không gây hiệu ứng ngoài ý định.

**Bộ test tối thiểu:** maker trực tiếp PATCH approval; duyệt bằng tài khoản không độc lập; gửi event `DeployNow` sai revision; đổi digest sau duyệt; policy timeout; hai luồng duyệt và sửa artifact chạy đồng thời. Kiểm tra không có lần triển khai production sai phạm vi, kể cả khi HTTP trả về thành công không mong muốn hoặc queue xử lý muộn.

**Ngoại lệ khẩn cấp:** yêu cầu có lý do sự cố cụ thể, quyền JIT trong thời hạn ngắn, xác thực mạnh, audit, cảnh báo ngay và review độc lập sau sự kiện. Nếu chính sách tổ chức yêu cầu một mức phê duyệt tối thiểu kể cả khẩn cấp, phải giữ mức đó. Không nên biến đường khẩn cấp thành quyền mặc định của Deployment Bot.

## 14. Checklist review trước khi triển khai

- [ ] Workflow có state machine, danh sách transition hợp lệ và guard ở backend.
- [ ] Các yêu cầu nhạy cảm định nghĩa rõ maker, checker, executor, số lượng người duyệt và điều kiện độc lập.
- [ ] Tài nguyên, tenant, action, giới hạn giá trị và nguồn danh tính được xác minh trong mỗi quyết định.
- [ ] Approval gắn với đúng nội dung, revision/digest, trạng thái và thời hạn theo yêu cầu.
- [ ] Mọi đường có khả năng tạo side effect được kiểm tra: API, queue, worker, admin, import, webhook và job nền.
- [ ] Generic update không cho client sửa trạng thái hoặc trường approval do server quản lý.
- [ ] Các trường hợp cùng người nhiều role, nhiều tài khoản, delegation và impersonation được giải quyết theo mô hình danh tính.
- [ ] Transaction/optimistic concurrency bảo vệ chuyển trạng thái, tránh TOCTOU và approval cũ.
- [ ] Executor chỉ nhận yêu cầu đã duyệt và có idempotency/đối soát cho hiệu ứng ngoài transaction.
- [ ] Khi policy, identity, database hoặc queue lỗi, không phát sinh approval hay thao tác trái quyền.
- [ ] Quyền DB, queue, workload và CI/CD giới hạn; override/break-glass có kiểm soát.
- [ ] Có positive tests cho quy trình hợp lệ và negative/failure/race/replay tests cho đường bypass.
- [ ] Test kiểm tra **trạng thái cuối, event, số lần side effect và audit**, không chỉ HTTP status.
- [ ] Audit/cảnh báo không làm lộ token/secret, có owner và runbook xử lý.
- [ ] Rủi ro còn lại, owner và bằng chứng kiểm thử được rà soát trước phát hành.

**Kết quả mong đợi:** một workflow chỉ có thể đến trạng thái có tác động khi tất cả bất biến phân tách nhiệm vụ đã được kiểm chứng **trên đúng nội dung và đúng đường thực thi**. Khi rà soát bypass từ client tới worker, dữ liệu và thao tác quản trị, nhóm thiết kế có thể phát hiện các lối tắt mà giao diện che giấu, giới hạn bề mặt tấn công và xác nhận quyết định kiến trúc an toàn trước khi triển khai.
