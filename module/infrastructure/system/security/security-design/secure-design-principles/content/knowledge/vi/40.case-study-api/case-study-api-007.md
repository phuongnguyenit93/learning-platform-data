# Audit hành động nhạy cảm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **hành động nhạy cảm** của API và xác định yêu cầu kiểm toán theo ngữ cảnh, thay vì ghi log mọi request với cùng mức ưu tiên.
2. Thiết kế **audit event** trả lời được ai thực hiện, hành động gì, trên tài nguyên nào, thuộc tenant nào, vì sao được cho phép hoặc từ chối, kết quả nào đã được xác nhận và bằng chứng nào đi kèm.
3. Xác định ranh giới tin cậy từ client, gateway, API, policy engine, database, queue, worker tới kho audit; tránh tin header hoặc claim do nguồn không xác thực tự khai.
4. Kết hợp authorization, **transactional outbox**, idempotency, kiểm soát thứ tự và đối soát để audit **không bỏ sót tác động nghiệp vụ** khi mạng hoặc tiến trình lỗi.
5. Bảo vệ confidentiality, integrity, availability của dấu vết bằng phân quyền tối thiểu, append-only/retention, kiểm tra tính toàn vẹn, giám sát pipeline và ngăn lộ dữ liệu nhạy cảm.
6. Thiết kế **fail-safe** khi không ghi bền được sự kiện audit bắt buộc; phân biệt audit đã commit, chưa chuyển tới kho trung tâm và kết quả hành động chưa rõ.
7. Thực hành mô hình đe dọa, negative tests, fault injection, ứng phó sự cố và tiêu chí nghiệm thu trong một tình huống API nhiều tenant.

## 1. Case study: thay quyền quản trị và xuất dữ liệu người học

Một nền tảng học trực tuyến phục vụ nhiều tổ chức (**tenant**) có API để quản lý tài khoản và xuất dữ liệu. Mỗi tenant có người quản trị được cấp quyền hợp lệ. Hai thao tác nhạy cảm là:

- `POST /v1/tenants/{tenantId}/users/{userId}/roles`: cấp hoặc thu hồi vai trò, có thể làm tăng quyền truy cập dữ liệu và thay đổi cấu hình.
- `POST /v1/tenants/{tenantId}/exports`: tạo job xuất dữ liệu người học; worker kết xuất tệp và cấp một URL tải có thời hạn.

Một buổi sáng, đội hỗ trợ nhận phản ánh rằng người dùng không có vai trò quản trị đã được cấp quyền `tenant-admin`, rồi một bản xuất dữ liệu lớn được tải xuống. Hệ thống có access log nhưng chỉ ghi:

```text
2026-12-03T02:12:24Z POST /v1/tenants/t-17/users/u-88/roles 200
2026-12-03T02:13:08Z POST /v1/tenants/t-17/exports 202
```

Các dòng này không cho biết **ai** được xác thực, ai là **chủ thể cuối cùng** của thao tác, role trước/sau là gì, quyết định authorization, phiên bản policy, resource nào được tác động, API đã commit chưa và tệp có thực sự được tạo/tải không. Chúng cũng không chứng minh log chưa bị sửa.

Bài học xây dựng thiết kế an toàn cho tình huống này, trong phạm vi **Case study API** thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu không chỉ là “có log”, mà là có **bằng chứng đáng tin và sử dụng được** để bảo vệ hệ thống, điều tra sự cố và chứng minh các quyết định kiến trúc.

### 1.1. Yêu cầu nghiệp vụ và đối tượng cần bảo vệ

| Tài sản/hành động | Giá trị hoặc hậu quả | Yêu cầu bảo vệ |
| --- | --- | --- |
| Quyền `tenant-admin` | Cho phép quản lý tài khoản và cấu hình tenant | Chỉ người có quyền cấp role đó được thay đổi |
| Quan hệ user–tenant | Xác định phạm vi tài khoản | Không cấp quyền giữa các tenant |
| Dữ liệu người học | Có thể gồm thông tin cá nhân và kết quả học tập | Xuất đúng tập dữ liệu được phép, có dấu vết |
| Token/session của quản trị viên | Thể hiện danh tính và ngữ cảnh phiên | Không lộ token; có bước xác thực bổ sung khi yêu cầu |
| Job xuất dữ liệu và object key | Có thể dẫn tới bản sao dữ liệu nhạy cảm | Đúng owner/tenant, thời hạn và quyền tải |
| Audit evidence | Dùng để xác minh hành động và điều tra | Không được sửa/xóa trái phép, có retention và tìm kiếm có kiểm soát |
| Chính sách IAM/authorization | Quyết định được phép hay không | Áp dụng nhất quán trên mọi route và worker |

Một kết quả `200` không đủ chứng minh thay quyền thành công, cũng như `202 Accepted` không chứng minh tệp đã được xuất hoặc người dùng đã tải. Audit phải phản ánh **trạng thái thật** của từng bước.

### 1.2. Các security invariants

Trước khi chọn công cụ, đội thống nhất những thuộc tính phải giữ:

1. **Mọi thay đổi quyền nhạy cảm đã commit** đều có bằng chứng audit gắn bền với cùng operation, có thể truy vết actor, target, phạm vi tenant và kết quả.
2. Request trái quyền bị từ chối **không tạo side effect**; quyết định từ chối quan trọng được ghi nhận theo chính sách mà không làm lộ dữ liệu.
3. Actor và quyền được suy ra từ danh tính/nguồn có thẩm quyền, **không tin** `actor_id`, `role` hoặc `tenant_id` do client tự khai.
4. Bản ghi audit không chứa mật khẩu, access token, private key, mã xác thực, dữ liệu học viên thô hay toàn bộ nội dung tệp xuất.
5. Hệ thống ghi audit, relay và kho tra cứu có quyền tối thiểu; không một thành phần ứng dụng bình thường nào được phép sửa lịch sử audit đã lưu.
6. Khi không thể bảo đảm **bằng chứng bắt buộc đã được ghi bền**, thao tác nhạy cảm không được coi là thành công và tiếp tục như bình thường.
7. Event lặp, đến trễ, xử lý lại hoặc mất response **không được tạo những kết luận giả** như hai lần cấp quyền hoặc hai lần xuất dữ liệu.
8. Khi xảy ra sự cố, người điều tra có thể nối request, policy decision, thay đổi dữ liệu, job, tệp xuất và các lần tải bằng định danh ổn định.

**Audit không thay thế authorization.** Một hệ thống ghi mọi lần đọc chéo tenant rất đầy đủ vẫn không an toàn nếu nó cho phép truy cập sai ngay từ đầu.

## 2. Threat model và trust boundaries của luồng API

### 2.1. Sơ đồ kiến trúc giả định

```mermaid
flowchart LR
    U["Client / user"] --> G["API gateway"]
    G --> A["Admin + Export API"]
    ID["Identity provider"] --> A
    A --> PE["Authorization / policy"]
    A --> DB[("Business DB")]
    A --> O[("Transactional outbox")]
    O --> R["Audit / event relay"]
    R --> Q[("Message broker")]
    Q --> W["Export worker"]
    W --> S[("Private object storage")]
    W --> DB
    R --> AU[("Central audit store")]
    W --> AU
    AU --> SOC["Security / investigation"]
```

Sơ đồ là **mô hình logic**, không áp đặt một sản phẩm cụ thể. Đường từ worker đến kho audit có thể đi qua collector hoặc outbox khác; không được giả định rằng gửi trực tiếp qua HTTP là đủ tin cậy chỉ vì có TLS.

Các ranh giới cần review:

- **Client → gateway/API:** danh tính, request, idempotency key và IP là thông tin có mức tin cậy khác nhau.
- **Gateway → API:** header định danh phải do gateway đã xác thực gắn vào trên kênh được bảo vệ; backend phải chặn direct-origin trái phép.
- **API → policy/database:** authorization phải dựa trên resource/tenant từ kho có thẩm quyền, không chỉ role chung.
- **API → outbox/broker:** cần phân biệt ý định phát sự kiện, sự kiện đã được lưu bền và sự kiện đã thực sự đến consumer.
- **Broker → worker:** message có thể lặp/đến muộn; worker cần xác minh nguồn và scope operation.
- **Worker → object storage:** quyền đọc dữ liệu và ghi artifact phải giới hạn đúng job.
- **Services → audit store:** cần bảo vệ nguồn, tính toàn vẹn, quyền ghi nối tiếp, quyền đọc và retention.
- **Audit store → người điều tra:** truy cập log cũng là hành động nhạy cảm, cần phân quyền và audit.

### 2.2. Tác nhân và mục tiêu tấn công

| Tác nhân/kịch bản | Mục tiêu | Điểm yếu thường bị lợi dụng |
| --- | --- | --- |
| Người dùng tenant A | Đọc dữ liệu hoặc thay quyền của tenant B | Thiếu resource authorization, tin ID trong URL |
| Tài khoản quản trị bị chiếm | Cấp quyền, xuất dữ liệu và xóa dấu vết | Không có step-up, quyền rộng, log có thể sửa |
| Service account bị xâm phạm | Tạo job trái phép hoặc giả audit event | Shared credential, thiếu service identity và event validation |
| Insider có quyền đọc audit | Khai thác thông tin nhạy cảm trong log | Ghi raw payload, thiếu quyền theo vai trò |
| Insider có quyền quản trị log | Xóa/sửa lịch sử để che dấu vi phạm | Audit store không có lớp bảo vệ độc lập |
| Worker hoặc broker lỗi | Bỏ sót/nhân đôi event khi retry | Không có idempotency/outbox, ack sai thời điểm |
| Kẻ tấn công lạm dụng log | Chèn nội dung giả, làm đầy kho hoặc làm mù cảnh báo | Không chuẩn hóa dữ liệu, rate limit và giám sát freshness |

Không nên giả định mọi log đều do attacker tạo. Threat model cần nhận diện đường có khả năng tác động lên **quyết định, tính toàn vẹn, nguồn, thời gian và khả năng quan sát** của chứng cứ.

### 2.3. Mục tiêu thiết kế theo từng lớp

| Lớp | Mục tiêu chính | Ví dụ |
| --- | --- | --- |
| **Prevent** | Ngăn hành động trái quyền trước khi side effect xảy ra | AuthN/AuthZ trên role grant và export |
| **Record** | Ghi bền bằng chứng đủ giải trình | Audit intent + result gắn operation |
| **Protect** | Ngăn sửa/xóa/đọc trái phép chứng cứ | Append-only, IAM, retention và integrity checks |
| **Detect** | Phát hiện hành vi hoặc mất khả năng audit | Alert cấp quyền bất thường, collector lag |
| **Respond** | Điều tra và giảm hậu quả kịp thời | Thu hồi token/role, khóa URL, đối soát |
| **Recover** | Giữ bằng chứng và khôi phục hoạt động | Replay outbox, backup/restore có kiểm tra |

Một hệ thống chỉ có `Record` mà thiếu `Prevent` vẫn có thể để lộ dữ liệu; chỉ có `Prevent` mà thiếu `Record` sẽ rất khó điều tra hành động được phép nhưng bị lạm dụng.

## 3. Xác định hành động nào cần audit mức cao

### 3.1. Danh mục theo mục đích và tác động

| Nhóm hành động | Ví dụ | Lý do audit |
| --- | --- | --- |
| **Identity/authorization** | Cấp, thu hồi role; đổi owner; thêm API client; cấp service account | Có thể mở rộng quyền |
| **Credentials/secrets** | Reset MFA, đổi phương thức khôi phục, rotate key, tạo access token | Có thể tạo đường chiếm tài khoản |
| **Dữ liệu nhạy cảm** | Xuất danh sách người học, tải báo cáo, xóa dữ liệu hàng loạt | Có nguy cơ rò rỉ hoặc mất dữ liệu |
| **Giao dịch quan trọng** | Hoàn tiền, thay tài khoản nhận thanh toán, sửa hạn mức | Thay đổi giá trị hoặc nghĩa vụ |
| **Security configuration** | Tắt kiểm tra, thay allowlist, thay retention, tắt audit | Thay đổi tư thế bảo mật |
| **Quản trị hệ thống** | Deploy production, thay IAM policy, dùng break-glass, truy cập backup | Có thể tác động diện rộng |
| **Truy cập/bảo trì audit** | Truy vấn hoặc export audit, sửa policy retention | Có thể ảnh hưởng bằng chứng điều tra |

Không nhất thiết audit toàn bộ nội dung mỗi lần xem trang thông thường. Audit theo rủi ro giúp giữ tín hiệu chất lượng cao và tránh thu thập quá mức dữ liệu nhạy cảm.

### 3.2. Ghi cả quyết định từ chối phù hợp

Một request `403` để cấp quyền `tenant-admin` là tín hiệu quan trọng, nhất là khi lặp từ nhiều tài khoản hoặc nhắm nhiều tenant. Nhưng phải tránh ghi toàn bộ payload chứa bí mật. Đối với những request bị chặn **trước khi xác thực**, audit actor có thể là `unknown/unauthenticated` cùng metadata có kiểm soát, không bịa một danh tính chắc chắn.

Cần tách:

- **Attempt:** có ai đã thử gọi API.
- **Authorization decision:** vì sao policy cho phép hoặc từ chối tại thời điểm cụ thể.
- **Execution result:** thay đổi nghiệp vụ đã commit, bị rollback hoặc trạng thái chưa rõ.
- **Downstream effect:** job đã tạo artifact, URL đã cấp, có lượt tải thành công hay không.

Không được gộp bốn ý nghĩa trên thành một event `success=true` khi hành động chạy qua nhiều dịch vụ.

## 4. Audit event schema: đủ chứng minh, không thừa dữ liệu

### 4.1. Mẫu sự kiện cho thay quyền

```json
{
  "schema_version": "1.0",
  "event_id": "evt_demo_9f31",
  "event_type": "iam.role_grant.committed",
  "occurred_at": "2026-12-03T02:12:24.315Z",
  "recorded_at": "2026-12-03T02:12:24.328Z",
  "operation_id": "op_demo_471",
  "trace_id": "trace_demo_02",
  "tenant_id": "tenant_demo_17",
  "actor": {
    "type": "human",
    "subject_ref": "usr_demo_42",
    "authenticated_by": "trusted_identity_provider",
    "authentication_context": "step_up_verified"
  },
  "executor": {
    "service": "admin-api",
    "workload_identity": "admin-api-prod"
  },
  "action": "iam.role.grant",
  "target": {
    "type": "tenant_user_role",
    "user_ref": "usr_demo_88",
    "role": "tenant-admin"
  },
  "authorization": {
    "decision": "allow",
    "policy_revision": "policy_demo_12",
    "reason_code": "delegated_role_grant_permitted"
  },
  "result": {
    "state": "committed",
    "revision_before": 16,
    "revision_after": 17
  },
  "source": {
    "channel": "api",
    "request_class": "interactive"
  }
}
```

Đây là **schema minh họa**, không phải một tiêu chuẩn bắt buộc. Các ID, tenant và thời gian là dữ liệu giả. Không dùng ví dụ này làm record production có thật.

### 4.2. Ý nghĩa của những trường dễ nhầm

| Trường | Ý nghĩa | Yêu cầu kiểm chứng |
| --- | --- | --- |
| `event_id` | Định danh riêng của event, dùng dedup | Do hệ thống đáng tin cấp; unique trong scope |
| `operation_id` | Liên kết các bước của một hành động logic | Ổn định qua retry và xử lý async |
| `trace_id` | Nối thông tin vận hành giữa service | Không dùng trace ID như bằng chứng authorization |
| `actor.subject_ref` | Principal khởi tạo hành động, khi xác thực được | Không lấy trực tiếp từ body/header chưa xác minh |
| `executor` | Service thực thi thao tác, có thể khác actor | Xác minh workload identity riêng |
| `tenant_id` | Tenant chịu tác động | Khớp resource từ nguồn có thẩm quyền |
| `action` / `target` | Việc gì tác động lên tài nguyên nào | Dùng định danh chuẩn và action taxonomy ổn định |
| `authorization.decision` | Quyết định policy tại một thời điểm | Lưu policy revision và reason code có kiểm soát |
| `result.state` | Trạng thái nghiệp vụ đã được xác nhận | Phân biệt `accepted`, `committed`, `failed`, `unknown` |
| `occurred_at` / `recorded_at` | Thời điểm xảy ra và nhận bản ghi | Không giả định đồng hồ các host luôn đồng bộ |
| `schema_version` | Giúp reader hiểu sự kiện cũ khi schema tiến hóa | Kiểm thử backward compatibility |

**Actor không luôn là executor.** Một job có thể chạy bởi `export-worker` thay người dùng. Audit cần biết **ai yêu cầu**, **ai thực thi**, **thẩm quyền nào cho phép** và **tác động nào được xác nhận**.

### 4.3. Dữ liệu trước và sau khi thay quyền

Đối với role grant/revoke, có thể lưu **thay đổi quyền đã chuẩn hóa**:

```json
{
  "change": {
    "field": "assigned_roles",
    "added": ["tenant-admin"],
    "removed": [],
    "target_user_ref": "usr_demo_88",
    "tenant_ref": "tenant_demo_17"
  }
}
```

Đừng lưu toàn bộ hồ sơ user để mô tả một thay đổi role. Nếu thay đổi liên quan tới secret, chỉ ghi **secret reference, loại hành động và kết quả**; tuyệt đối không ghi secret trước/sau.

Với dữ liệu phức tạp, có thể lưu **revision hoặc hash của tài liệu/cấu hình** kèm đường tra cứu có quyền, thay vì copy nguyên dữ liệu nhạy cảm vào audit.

### 4.4. Reason code và chuẩn hóa thông tin do client gửi

Một log chứa chuỗi do client kiểm soát như `reason`, `user_agent`, `filename` hoặc HTTP path có thể bị lợi dụng để chèn ký tự điều khiển, giả dòng log hoặc tăng kích thước lưu trữ.

Biện pháp:

1. Dùng **structured logging** với schema và kiểu dữ liệu xác định.
2. Validate/giới hạn độ dài các trường do client cung cấp; encode đúng khi hiển thị hoặc export.
3. Dùng `reason_code` nội bộ dạng enum khi cần, không nhận lời giải thích từ client làm sự thật.
4. Tách metadata người gọi **không xác thực** khỏi danh tính đã xác thực.
5. Không để sự kiện audit thiếu schema hoặc quá kích thước làm sập toàn bộ pipeline mà không có cảnh báo.

## 5. Authorization và audit là hai quyết định riêng

### 5.1. Kiểm tra quyền tại đúng enforcement point

Đối với `POST /roles`, backend cần xác nhận:

- Token được xác minh về chữ ký/nguồn phát hành, audience và thời hạn.
- Chủ thể còn hiệu lực, có quyền **cấp đúng role** cho user trong đúng tenant.
- Người gọi không tự nâng quyền hoặc cấp role cao hơn thẩm quyền; trường hợp break-glass có quy trình riêng.
- `tenantId` và `userId` từ URL được đối chiếu với quan hệ tenant thực tế.
- Yêu cầu nhạy cảm có **step-up authentication** hoặc phê duyệt bổ sung nếu chính sách quy định.
- Thay đổi quyền có kiểm tra trạng thái và concurrency, tránh ghi đè policy mới bằng request cũ.

Ghi một event “authorization allowed” không được coi là bằng chứng đủ nếu chính quyết định policy là sai. Reviewer phải kiểm thử đường **không được phép**.

### 5.2. Ví dụ pseudocode kiểm tra và ghi sự kiện

```text
function grant_role(authenticated_request, tenant_id, target_user, new_role):
    actor = verify_identity_and_authentication_context(authenticated_request)
    target = load_user_from_authoritative_store(target_user)
    require(target.tenant_id == tenant_id)

    decision = authorize(
        actor=actor,
        action="iam.role.grant",
        resource=target,
        role=new_role,
        context=current_policy_context()
    )
    if decision != ALLOW:
        record_denied_attempt_with_bounded_metadata(actor, target, decision)
        return FORBIDDEN

    if requires_step_up(new_role):
        require_valid_step_up_for_this_operation(actor)

    begin_transaction()

    result = update_role_with_revision_check(target, new_role)
    if result.is_noop:
        operation_status = "no_change"
    else:
        operation_status = "committed"

    append_audit_event_to_transactional_outbox(
        actor=actor,
        executor="admin-api",
        operation_id=stable_operation_id(),
        action="iam.role.grant",
        tenant=tenant_id,
        target=target.safe_reference,
        authorization=decision,
        result=operation_status,
        policy_revision=decision.policy_revision
    )

    commit_transaction()
    return response_according_to_result(result)
```

Đây là pseudocode mô tả quan hệ giữa quyết định và transaction. Trong thực tế, cần xử lý cạnh tranh, unique constraints, idempotency và security review của việc ghi nhận các lần **bị từ chối**; không được nhầm những event này với thay đổi role đã commit.

### 5.3. Đối với quyết định từ chối

Không thể đặt mọi attempt chưa xác thực vào cùng transaction với thay đổi role vì **không có thay đổi nghiệp vụ**. Có thể gửi audit/security event qua đường tiếp nhận chuyên biệt với rate limit, buffer và cảnh báo mất dữ liệu. Tùy mức rủi ro, chính sách có thể yêu cầu một số quyết định từ chối nhạy cảm được ghi bền trước khi trả response.

Tuy vậy, attacker có thể tạo hàng triệu request trái phép để làm đầy audit store. Cần có **quota, sampling có giải thích cho sự kiện ít rủi ro, tổng hợp counter** hoặc cơ chế giới hạn riêng. **Không sampling tùy tiện sự kiện bắt buộc** mà không có đánh giá về tính đầy đủ và yêu cầu tuân thủ áp dụng.

## 6. Transactional outbox: liên kết side effect với bằng chứng

### 6.1. Vì sao “ghi database rồi gửi log” không đủ?

Giả sử API đổi role trong database rồi gọi HTTP đến audit collector. Nếu database commit thành công nhưng API crash trước khi gửi log, role thay đổi **không có event audit**. Nếu gửi log trước commit nhưng transaction rollback, audit có thể nói role đã được cấp dù thực tế chưa có.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Admin API
    participant D as Business DB
    participant R as Outbox relay
    participant S as Audit store
    C->>A: Grant role (operation ID)
    A->>A: Authenticate + authorize
    A->>D: BEGIN; update role + insert audit outbox
    D-->>A: COMMIT
    A-->>C: Response: committed
    R->>D: Fetch durable audit outbox
    R->>S: Append event (event ID)
    S-->>R: Durable ack
    R->>D: Mark delivered
    Note over R,S: Relay có thể gửi lại event sau crash
```

**Transactional outbox** cho phép thay đổi role và **bằng chứng ý định audit đã được ghi bền** cùng một transaction trong database có thẩm quyền. Relay chuyển event đến kho audit sau commit. Điều này giải quyết cửa sổ crash giữa “đổi role” và “lưu audit intent”.

Cần phân biệt:

- **Audit event bền tại nguồn**: outbox đã commit cùng thay đổi nghiệp vụ.
- **Audit event đã được kho trung tâm nhận**: có acknowledgment bền và truy vấn được theo hợp đồng.
- **Event đã được đánh dấu delivered**: trạng thái relay đã ghi sau acknowledgment; có thể bị trễ hoặc gửi lại.

Tùy chính sách, một hành động có thể được phép hoàn tất khi có bằng chứng bền ở outbox, dù kho trung tâm đang lag; nếu chính sách đòi **kho audit trung tâm xác nhận trước side effect**, cần một thiết kế/transaction boundary khác và đánh giá kỹ tính khả thi, nhất quán.

### 6.2. Dedupe để relay không tạo lịch sử giả

Giả sử relay gửi event rồi crash trước khi đánh dấu delivered. Lần chạy sau gửi lại event. Kho audit cần dedup theo **định danh event đáng tin** trong scope producer hoặc nguồn dữ liệu, hoặc chấp nhận append lặp nhưng trình phân tích phải nhận biết đó là **cùng event**, không phải hai lần cấp quyền.

```text
Audit sink receives event:
    verify_producer_identity_and_schema(event)
    verify_scope_and_provenance(event)

    if event_id_already_seen_for_producer(event.producer, event.event_id):
        return ACK_EXISTING

    append_event_durably(event)
    return ACK_COMMITTED
```

Cơ chế dedup phải bền và có scope rõ. Nếu một producer gửi hai event ID khác nhau cho một operation, cần thêm **business operation ID và event type** để phân biệt các transition hợp lệ với việc ghi trùng.

### 6.3. Điều kiện không thể được bảo đảm chỉ bởi outbox

Outbox **không tự** chứng minh:

- Identity actor đã được xác thực đúng.
- Policy authorization là chính xác.
- Đã có quyền sửa/xóa audit ở sink hay không.
- Đồng hồ các hệ thống được đồng bộ tuyệt đối.
- Mọi sự kiện nằm ngoài database transaction (gọi provider, ghi object storage, đọc dữ liệu) đã được bao phủ.
- Record audit sẽ tồn tại đủ thời gian hoặc chống sửa đổi bởi insider.

Do đó, outbox là một thành phần quan trọng nhưng **không phải toàn bộ giải pháp audit**.

## 7. Luồng xuất dữ liệu bất đồng bộ phải audit nhiều bước

### 7.1. Timeline một lần xuất

Trong case study, API trả `202 Accepted` khi job mới được tạo. Worker có thể bắt đầu muộn, retry hoặc thất bại. Cần audit các **chuyển trạng thái quan trọng** thay vì coi `202` là kết quả xuất dữ liệu.

```mermaid
sequenceDiagram
    participant U as Authorized user
    participant A as Export API
    participant D as Jobs + audit outbox
    participant W as Export worker
    participant O as Object storage
    participant S as Audit sink
    U->>A: Create export with idempotency key
    A->>A: AuthN/AuthZ + validate scope
    A->>D: Create job + "export.requested" event atomically
    D-->>U: 202 + job ID
    W->>D: Claim job + verify tenant/permissions
    W->>D: Record "export.started"
    W->>O: Write scoped artifact
    O-->>W: Object ref + digest
    W->>D: Commit job completed + "export.completed"
    D-->>S: Relay audit events
    U->>A: Request download URL
    A->>A: Re-authorize user and object
    A-->>U: Short-lived URL / controlled download
    Note over A,S: Audit URL issued and successful download separately
```

Mọi thành phần phải thống nhất rằng **job accepted**, **artifact created**, **URL issued** và **download completed** là những trạng thái khác nhau.

### 7.2. Bộ event tối thiểu cho export

| Event type | Khi phát | Trường cần thiết, tối thiểu |
| --- | --- | --- |
| `data_export.requested` | API đã chấp nhận ý định và lưu job | Actor, tenant, scope dữ liệu, job/operation ID, authorization |
| `data_export.rejected` | API từ chối do quyền/validation quan trọng | Actor nếu xác thực được, reason code, target class, request context an toàn |
| `data_export.started` | Worker nhận job có thẩm quyền | Executor identity, job, run/attempt, policy/assignment revision |
| `data_export.completed` | Artifact được tạo và ghi nhận bền | Job ID, object reference, digest, kết quả và lượng dữ liệu ở mức phù hợp |
| `data_export.failed` | Job kết thúc lỗi hoặc cần điều tra | Job, error class, trạng thái cuối/unknown, không ghi payload |
| `data_export.link_issued` | User được cấp quyền tải | Actor, job/resource, thời hạn/link policy, không lưu URL bearer |
| `data_export.downloaded` | Một lượt tải được xác nhận ở tầng phục vụ phù hợp | Actor hoặc identity được xác minh, object, thời gian, kết quả |
| `data_export.revoked` | Tệp/link/operation bị thu hồi | Ai thu hồi, phạm vi, reason code |

Nếu việc tải diễn ra trực tiếp từ object storage qua signed URL, API **không tự biết chắc** lượt tải hoàn tất. Cần cơ chế audit phía storage hoặc endpoint tải có kiểm soát; nếu nguồn chỉ ghi request và chưa chắc client nhận đủ dữ liệu, nêu đúng **mức độ chắc chắn** của bằng chứng.

### 7.3. Worker không được “tin vì message có tenant_id”

Event broker có thể chứa `tenant_id`, `user_id` và `job_id`. Những trường này là **đầu vào cần xác minh**, không tự cấp quyền.

Worker cần:

1. Xác minh producer/workload identity, channel và schema event.
2. Tra cứu job có thẩm quyền và tenant/actor gốc theo `job_id`; đối chiếu scope.
3. Xác định chính sách với job còn hợp lệ, quyền hiện thời hoặc quyền tại lúc được chấp nhận theo contract đã review.
4. Giới hạn quyền đọc dữ liệu và ghi object storage cho job; không dùng service account có quyền mọi tenant nếu không cần.
5. Dùng job ID, revision và idempotency để tránh xử lý lặp tạo nhiều artifact hoặc link.
6. Ghi event của worker với **executor thực tế** và liên kết actor gốc, không mạo danh worker thành người dùng.

### 7.4. Timeouts và “unknown outcome”

Một worker có thể ghi tệp lên object storage thành công rồi timeout trước khi cập nhật database. Khi đó không thể ghi event `export.completed` dựa vào phỏng đoán. Cần đối soát object reference/digest và operation state; khi chưa biết kết quả, ghi trạng thái `unknown/pending_reconciliation` theo schema.

Audit cần phản ánh **sự thật đã được xác minh** và mức độ bất định; không tự sửa lịch sử đã append, mà thêm **event hiệu chỉnh hoặc xác nhận sau đối soát** có liên kết với event trước.

## 8. Bảo vệ tính toàn vẹn và quyền truy cập kho audit

### 8.1. Tách quyền ghi, đọc và quản trị

Một thiết kế tối thiểu:

| Principal | Quyền cần thiết | Không nên có |
| --- | --- | --- |
| `admin-api` | Ghi sự kiện audit vào outbox cùng transaction nghiệp vụ | Xóa lịch sử audit ở sink |
| `audit-relay` | Đọc outbox và append event đến sink | Đọc dữ liệu người học ngoài metadata cần thiết; xóa bản ghi cũ |
| `export-worker` | Ghi event job trong scope và truy cập object đúng quyền | Đổi policy retention, sửa event từ API |
| `security-analyst` | Truy vấn sự kiện trong phạm vi công việc | Sửa/xóa event hoặc tải dữ liệu nhạy cảm vượt quyền |
| `audit-admin` | Quản lý cấu hình và retention theo quy trình có kiểm soát | Tự sửa lịch sử mà không có phát hiện/approval |
| `audit-integrity-monitor` | Xác minh checksum/checkpoint, phát hiện gap và drift | Quyền chỉnh sửa sự kiện đang kiểm chứng |

**Least privilege** phải áp dụng cả cho người điều tra, không chỉ ứng dụng. Một API audit search không lọc tenant hoặc vai trò có thể trở thành kênh lộ dữ liệu.

### 8.2. Append-only, retention và giới hạn bảo đảm

“Append-only” có thể được hiện thực bằng IAM, kho có chính sách bất biến (*immutability/retention lock*), WORM hoặc cơ chế lưu trữ tương đương. Tuy nhiên:

- Tính bất biến phụ thuộc **cấu hình và quyền quản trị** thực tế; chỉ bật một flag không đủ.
- Cần xem ai được xóa bucket, chỉnh lifecycle, tắt retention hoặc thay policy.
- Backup/replication và thay vùng lưu phải giữ các đặc tính bảo vệ cần thiết.
- Chính sách retention phải cân bằng nhu cầu điều tra, bảo mật dữ liệu và nghĩa vụ áp dụng; không thu thập/lưu dữ liệu cá nhân vô thời hạn “để an toàn”.
- Khi cần loại bỏ dữ liệu theo chính sách, phải có quy trình có thẩm quyền và dấu vết về thao tác retention/erasure, không xóa lén để che lịch sử.

Một account quản trị độc lập, tách quyền và audit **control-plane changes** giúp giảm rủi ro người dùng quyền cao chỉnh chứng cứ rồi che dấu.

### 8.3. Chữ ký, hash chain và checkpoint

Một hệ thống có thể tăng khả năng phát hiện sửa đổi bằng cách nối các event có thứ tự trong một stream:

```text
H_0 = trusted_initial_checkpoint

H_i = SHA256(
    canonical_encode(
        stream_id,
        sequence_i,
        event_id_i,
        event_digest_i,
        H_(i-1)
    )
)

periodically:
    sign_or_anchor(H_i, sequence_i, time_window, stream_id)
    store_checkpoint_outside_mutable_event_store
```

Đây là mô hình khái niệm, không phải giải pháp mật mã hoàn chỉnh. **Thứ tự event** phải được định nghĩa theo stream và nguồn sự thật; sequence number từ nhiều producer độc lập không tự tạo thứ tự toàn cục.

Hash chain giúp phát hiện một số thao tác sửa/xóa trong chuỗi **khi checkpoint đáng tin vẫn còn**. Nếu attacker có thể sửa cả event, hash chain, checkpoint và khóa ký, cơ chế có thể bị vô hiệu. Vì vậy cần:

- Tách khóa/chủ thể ký và nơi lưu checkpoint khỏi quyền ghi event.
- Xác minh định kỳ sequence gap, hash continuity và chữ ký/checkpoint.
- Bảo vệ pipeline và version của canonical encoding.
- Theo dõi log bị thiếu, đảo thứ tự, delay và sự kiện không có nguồn xác thực.
- Không tuyên bố chỉ vì có hash chain thì bằng chứng đã “bất biến về mặt pháp lý”.

### 8.4. Đồng hồ và thứ tự thời gian

Timestamp do producer ghi có thể lệch do đồng hồ sai, retry hoặc message đến trễ. Để điều tra:

- Ghi `occurred_at` từ nơi phát sinh và `recorded_at` từ nơi tiếp nhận.
- Gắn `operation_id`, `event_id`, `transaction revision` và nguồn event.
- Có đồng bộ thời gian và alert clock drift theo khả năng hạ tầng.
- Khi cần phân biệt thứ tự hành động trong cùng resource, dùng **version/sequence từ kho có thẩm quyền**, không chỉ so thời gian.
- Không ghi khẳng định quá mức: “event A có timestamp nhỏ hơn” chưa chắc A được commit trước B ở mọi hệ phân tán.

## 9. Fail-safe khi pipeline audit không khả dụng

### 9.1. Lựa chọn chính sách theo độ nhạy cảm

Nếu audit collector chậm hoặc tạm mất kết nối, hệ thống cần phân biệt **không chuyển được event** với **không ghi bền được event**.

| Tình huống | Hành vi tham khảo | Rủi ro cần tránh |
| --- | --- | --- |
| DB transaction không ghi được outbox bắt buộc | Rollback thay đổi quyền nhạy cảm; trả lỗi kiểm soát | Role thay đổi nhưng không có bằng chứng bền |
| Outbox đã commit, relay bị gián đoạn | Giữ event bền, retry và báo độ trễ; có thể tiếp tục theo chính sách | Xóa event để giảm queue hoặc báo rằng kho trung tâm đã nhận |
| Kho audit trung tâm không trả acknowledgment | Retry cùng `event_id`; không tự nhân đôi hiệu lực | Ghi trùng và bỏ sót không được phân biệt |
| Queue đầy/hết disk quota | Ngăn thêm các thao tác bắt buộc audit nếu không đảm bảo durability; kích hoạt runbook | Bỏ event âm thầm |
| Event không hợp schema | Cô lập/quarantine, cảnh báo và xử lý lại có kiểm soát | Drop event nhạy cảm vì parser lỗi |
| Mất telemetry giám sát audit | Báo trạng thái giám sát suy giảm, kiểm tra bằng tín hiệu độc lập | Vắng cảnh báo bị hiểu là không có vấn đề |
| Người dùng gửi hàng loạt request trái quyền | Rate limit và cơ chế bảo vệ ingest, vẫn giữ chứng cứ theo chính sách | DDoS bằng log amplification |
| Khóa ký/checkpoint không khả dụng | Dừng/giới hạn bước phụ thuộc bằng chứng bắt buộc, xử lý theo policy | Ghi sự kiện rồi tự báo integrity PASS |

**Fail closed** cần áp dụng phù hợp phạm vi. Khi không thể audit một thao tác cấp quyền đặc biệt, có thể từ chối thao tác đó nhưng vẫn cho phép chức năng đọc dữ liệu không nhạy cảm có kiểm soát; không mặc định tắt toàn bộ hệ thống.

### 9.2. Một ma trận trạng thái thay vì boolean

```text
audit_record_state:
    NOT_ATTEMPTED
    DURABLE_AT_SOURCE
    DELIVERING
    ACKNOWLEDGED_BY_SINK
    VERIFIED_IN_SINK
    QUARANTINED
    UNKNOWN

business_operation_state:
    REJECTED
    ACCEPTED
    COMMITTED
    FAILED
    UNKNOWN
```

Hai state machine này khác nhau. `business_operation_state=COMMITTED` với `audit_record_state=DURABLE_AT_SOURCE` có thể hợp lệ theo contract outbox; nó **không đồng nghĩa** event đã đến kho trung tâm.

Nếu hệ thống thực hiện side effect tại provider bên ngoài database transaction, cần idempotency/reference và đối soát riêng. Không thể gắn outbox vào database rồi tuyên bố atomically ghi được mọi hệ thống ngoài.

### 9.3. Cảnh báo về backlog và mất tính đầy đủ

Đo và cảnh báo:

- Tuổi bản ghi outbox chưa được chuyển, số lượng chờ và tốc độ backlog tăng.
- Khoảng trống sequence/event ID ở từng stream.
- Event bị từ chối vì schema, identity, signature hoặc policy.
- Độ lệch timestamp, độ trễ ingest và sự cố đồng bộ thời gian.
- Thay đổi quyền IAM/retention của kho audit.
- Số operation nhạy cảm được commit so với số audit intent tương ứng.
- Tỷ lệ event duplicate và kết quả dedup.
- Số job export đã hoàn tất nhưng chưa có event xác nhận hoặc không truy xuất được artifact reference.

Một dashboard “collector healthy” không đủ nếu luồng role grant có thể bypass collector hoàn toàn.

## 10. Giảm dữ liệu nhạy cảm trong audit

### 10.1. Không sao chép payload chỉ để phục vụ điều tra

Một lỗi triển khai phổ biến là log toàn bộ `Authorization` header, JSON body hoặc response của thao tác export. Điều này tạo bản sao dữ liệu có thể được đọc bởi hệ thống log hoặc nhiều nhân sự hơn ứng dụng chính.

| Dữ liệu | Nên ghi | Không nên ghi |
| --- | --- | --- |
| Actor | Internal subject reference, loại danh tính, auth context đã xác minh | Access token, cookie/session secret |
| Target | Resource ID an toàn, class và tenant | Toàn bộ hồ sơ người học |
| Đổi role | Role trước/sau và policy revision có giới hạn | Mật khẩu, seed MFA, khóa xác thực |
| Xuất dữ liệu | Job ID, loại export, phạm vi và lượng dữ liệu được chuẩn hóa | Nội dung file, raw CSV, URL bearer |
| Lỗi | Error class/reason code, operation ID | Stack trace chứa secret hoặc body nhạy cảm |
| Request | Route template, method, trace ID phù hợp | Full URL với query có token, user-supplied header nguyên văn |
| Nguồn mạng | Metadata tối thiểu phục vụ bảo mật theo policy | IP/định danh cá nhân thu vô thời hạn không cần thiết |

Khi cần tra cứu thông tin chi tiết, nên dùng **tham chiếu tới hệ thống có phân quyền**, nơi quy tắc lưu/xóa dữ liệu nghiệp vụ được quản lý rõ. Không biến kho audit thành database thứ hai chứa mọi dữ liệu.

### 10.2. Redaction không được dựa vào một regex duy nhất

Có thể kết hợp:

1. **Allowlist fields**: chỉ serialize các trường nằm trong schema audit được duyệt.
2. **Typed wrappers**: biến secret được gắn nhãn để không thể đưa thẳng vào logger.
3. **Structured sanitization**: chuẩn hóa chuỗi và giới hạn kích thước.
4. **Security tests**: gửi token/payload giả vào request và khẳng định không xuất hiện trong log.
5. **Access governance**: RBAC, phân tách vai trò và ghi lại audit search/export.
6. **Retention**: thời hạn theo loại event/dữ liệu; quản lý sao lưu và replication.
7. **Monitoring**: tìm dấu hiệu log có cấu trúc lạ hoặc đột biến kích thước.

Hash email hoặc user ID **không mặc nhiên làm dữ liệu thành vô danh**, nhất là khi có thể dò bằng tập giá trị nhỏ hoặc nối với nguồn khác. Cần chính sách bảo vệ dữ liệu phù hợp đối tượng.

## 11. Quy trình kiểm chứng audit trong thiết kế và CI/CD

### 11.1. Traceability từ threat scenario đến test

| Yêu cầu/bất biến | Control | Bằng chứng cần có |
| --- | --- | --- |
| Role grant commit luôn có audit intent | DB transaction + outbox | Crash trước/sau commit, đối chiếu role state và outbox |
| Không lộ dữ liệu audit qua tenant | Audit query authorization | Negative tests cross-tenant, role checks |
| Sự kiện không giả mạo nguồn | Producer workload identity, schema và policy | Test forged event/header, sai signer/identity |
| Event không bị sửa không phát hiện | Append-only, checkpoints, kiểm tra integrity | Tamper test trên bản giả lập và cảnh báo verify fail |
| Không tạo hai thay đổi vì retry | Operation ID, business state và dedup | Retry/duplicate event tests |
| Tệp export được audit đúng trạng thái | Job state machine, storage evidence | Test timeout, webhook/worker retry và đối soát |
| Audit không chứa secret | Schema allowlist + sanitization | Secret canary test trong CI và review log |
| Audit pipeline không bị “mù” | Freshness/lag metrics + runbook | Mất collector, full queue, schema reject |
| Quyền đọc audit hạn chế | RBAC và audit của việc tra cứu | Test analyst không đúng role, audit query event |

### 11.2. Những thời điểm cần chạy kiểm tra

- Khi bổ sung hoặc đổi API nhạy cảm: cập nhật event taxonomy và threat model.
- Khi thay authorization: so policy decision/reason, kiểm tra tenant và step-up.
- Khi đổi database/outbox: kiểm tra atomicity và crash windows.
- Khi đổi broker/consumer: kiểm tra delivery trùng, ordering, ack và idempotency.
- Khi đổi schema audit: kiểm tra backward compatibility, quarantine và migration event cũ.
- Khi đổi storage/IAM: kiểm tra retention, append-only, audit search và khả năng phát hiện tamper.
- Trước release: kiểm tra điều kiện bắt buộc và bằng chứng gắn artifact/config revision.
- Sau deploy: xác nhận event thực sự đi từ operation tới sink, cảnh báo hoạt động, không chỉ unit tests PASS.

### 11.3. Ví dụ policy kiểm tra ở mức logic

```yaml
# Minh họa một hợp đồng kiểm chứng, không phải cấu hình CI chạy được ngay.
audit_verification:
  sensitive_actions:
    - iam.role.grant
    - iam.role.revoke
    - data_export.request
    - data_export.download
  requirements:
    authorized_actor: required
    resource_and_tenant_scope: required
    policy_revision: required
    durable_business_and_audit_link: required_for_committed_mutations
    no_secrets_or_raw_export_payload: required
    audit_sink_access_control: required
    integrity_and_retention_controls: required
  failure_policy:
    mandatory_durable_audit_unavailable: block_sensitive_mutation
    downstream_delivery_delayed: alert_and_retry_from_outbox
    unverifiable_audit_evidence: unknown_not_pass
  verification:
    - unauthorized_role_grant_denied
    - crash_after_commit_audit_recovered
    - duplicate_event_single_logical_operation
    - cross_tenant_audit_query_denied
    - forged_audit_event_rejected
    - redaction_canary_absent_in_logs
```

Cổng phải có đường **FAIL/UNKNOWN** rõ. Một test không chạy, outbox không truy cập được hoặc audit schema không hợp lệ không được chuyển thành PASS vì pipeline muốn tiếp tục.

## 12. Fault injection: thử những cửa sổ dễ mất bằng chứng

### 12.1. Ma trận kiểm thử lỗi

| Kịch bản | Trạng thái mong đợi |
| --- | --- |
| API crash trước DB commit | Role không đổi; không có event khẳng định đã commit |
| API crash sau commit trước HTTP response | Role và outbox đã bền; retry cùng operation không tạo thay đổi trùng |
| API ghi role nhưng không ghi được outbox | Toàn transaction rollback; không trả thành công |
| Relay publish xong, crash trước mark delivered | Event có thể gửi lại; sink dedup hoặc nhận diện đúng cùng event |
| Audit sink timeout sau khi đã ghi bền | Retry có cùng event ID; không tạo kết luận nhiều lần thay quyền |
| Broker giao lại export job | Worker idempotent theo job/operation, các event thể hiện đúng attempt/result |
| Worker ghi object xong nhưng crash trước cập nhật job | Trạng thái unknown/reconciliation, không báo bừa completed |
| Gateway truyền header identity giả từ client | Backend không tin header, từ chối request thiếu xác thực |
| User tenant A gửi ID user tenant B | Không thay quyền; có audit attempt phù hợp |
| Access token hợp lệ nhưng hết quyền cấp role | Từ chối theo policy hiện thời; không phát event committed |
| Admin thay role chính mình vượt thẩm quyền | Bị policy chặn; có reason code phù hợp |
| Audit collector đầy/đứt mạng | Outbox bền, alert backlog; không âm thầm drop |
| Outbox/table chứa event sai schema | Quarantine và alert; có xử lý lại an toàn |
| Service account cố xóa audit event | Bị IAM/retention ngăn hoặc phát hiện; hành động quản trị được audit |
| Analyst không có quyền truy vấn tenant khác | Audit search từ chối, có ghi dấu vết truy cập |
| Event bị thay một byte sau ingest | Kiểm tra digest/checkpoint phù hợp phát hiện sai lệch |
| Đồng hồ worker bị lệch | Correlation bằng operation/revision và hai mốc thời gian, không kết luận sai |
| URL tải đã hết hạn hoặc quyền bị thu hồi | Không tải được; audit phản ánh request, deny hoặc kết quả thực |

**Lưu ý:** các thử nghiệm về tamper, token và lỗi phải dùng dữ liệu, tài khoản, khóa và môi trường giả lập được phép. Không cần làm lộ dữ liệu thật hay phá hỏng kho audit production.

### 12.2. Pseudocode kiểm chứng atomicity

```text
test_role_grant_crash_windows():
    for crash_point in ["before_commit", "after_commit_before_response"]:
        reset_isolated_test_database()
        operation = create_stable_operation_id()

        run_role_grant_with_injected_crash(operation, crash_point)
        retry_role_grant_with_same_operation_id(operation)

        committed = count_role_changes_for(operation)
        audit_intents = count_outbox_events_for(operation, "role_grant")

        assert committed <= 1
        if committed == 1:
            assert audit_intents == 1
        else:
            assert audit_intents == 0

        deliver_outbox_with_duplicates()
        assert exactly_one_logical_committed_event_visible(operation)
```

Đây là pseudocode cho môi trường test. Điều kiện `exactly_one_logical_committed_event_visible` có thể được triển khai bằng unique event ID và quy tắc hiển thị dedup; không ngụ ý mọi broker bảo đảm “exactly-once delivery”.

### 12.3. Kiểm chứng tính đầy đủ ở mức nghiệp vụ

Đối soát định kỳ:

```text
CommittedSensitiveOperations
    LEFT JOIN DurableAuditIntents BY operation_id

Report:
    - operations_without_audit_intent
    - audit_intents_without_expected_operation
    - intents_not_delivered_within_threshold
    - duplicate_event_ids
    - events_with_invalid_source_or_schema
    - policy_revision_or_tenant_scope_missing
```

Nếu có kết quả bất thường, không tự động sửa audit bằng cách tạo event “committed” mà chưa xác minh nguồn. Cần điều tra **trạng thái có thẩm quyền**, sau đó thêm event đối soát có loại và nguồn rõ; giữ lịch sử để người điều tra biết từng bước.

## 13. Observability và ứng phó sự cố

### 13.1. Metrics cần phân biệt số thao tác và số lần thử

| Metric / alert | Mục đích | Giới hạn cần hiểu |
| --- | --- | --- |
| `sensitive_api_attempts_total{action,decision}` | Phát hiện thử trái quyền và thay đổi xu hướng | Không dùng user ID/token làm nhãn |
| `sensitive_operations_committed_total{action}` | Theo dõi side effect được xác nhận | Phân biệt retry và operation duy nhất |
| `audit_outbox_pending_age_seconds` | Tìm luồng chưa chuyển sự kiện | Outbox có event không đồng nghĩa sink đã nhận |
| `audit_sink_ingestion_lag_seconds` | Tìm sự cố tiếp nhận | Cần phát hiện cả telemetry thiếu |
| `audit_event_schema_rejects_total` | Phát hiện event sai schema và mất độ phủ | Không được drop âm thầm |
| `audit_integrity_verification_failures` | Cảnh báo tamper hoặc checkpoint lệch | Không tự khẳng định có attacker, cần điều tra |
| `privileged_role_grants_total` | Nhận diện tăng đột biến cấp quyền | Phải xét admin hợp lệ và workflow |
| `data_export_volume_by_risk_band` | Phát hiện xuất dữ liệu bất thường | Không đưa PII vào metric labels |
| `audit_query_or_export_total` | Theo dõi ai truy vấn kho chứng cứ | Chỉ ra nguy cơ lạm dụng chức năng điều tra |

Không có log mới có thể do **không có hoạt động**, nhưng cũng có thể do collector lỗi. Nên có heartbeat/freshness hoặc kiểm tra tổng số operation được ghi tại nguồn so với audit đã đến sink.

### 13.2. Runbook: phát hiện cấp quyền trái phép và xuất dữ liệu

Một quy trình minh họa:

1. **Bảo toàn bằng chứng:** lưu event IDs, operation IDs, policy revision, nguồn xác minh, digest/checkpoint và mốc thời gian; giới hạn quyền xem.
2. **Xác nhận hành động:** tra business DB để biết role có thực sự được cấp, ai sở hữu tài khoản và thời điểm hiệu lực.
3. **Đối chiếu actor và executor:** kiểm tra phiên đăng nhập, step-up, workload identity, delegated service và khả năng token bị chiếm.
4. **Truy vết chuỗi export:** job được chấp nhận, worker hoàn tất, object tạo, URL cấp, lượt tải theo bằng chứng từng tầng.
5. **Giảm hậu quả:** thu hồi role trái phép, session/token, link tải, credential liên quan; cách ly đường ảnh hưởng theo runbook.
6. **Mở rộng phạm vi điều tra:** tìm event cùng actor, IP/source context được phép xử lý, policy revision, tenant, target và thời điểm.
7. **Kiểm tra tính toàn vẹn:** xác minh checkpoint, độ đầy đủ audit và những cửa sổ chưa nhận dữ liệu.
8. **Khắc phục nguyên nhân:** sửa authorization, gateway bypass, IAM, audit pipeline hoặc schema theo finding.
9. **Kiểm chứng:** negative tests và đối soát sau deploy, theo dõi tái phát.
10. **Rút kinh nghiệm:** cập nhật threat model, runbook, retention và phân quyền audit.

Đừng dựa riêng vào IP hoặc `User-Agent` để khẳng định actor. Chúng là metadata có thể bị chia sẻ, giả mạo hoặc thay đổi; định danh cần được đánh giá cùng bằng chứng authentication.

### 13.3. Minh họa dòng thời gian điều tra

| Thời điểm giả định | Bằng chứng | Kết luận có thể rút ra |
| --- | --- | --- |
| 02:12:23 | `iam.role_grant.requested` của actor đã xác thực | Có thao tác được yêu cầu |
| 02:12:24 | `authorization.allow` với policy revision | Policy cho phép tại thời điểm đánh giá; chưa chứng minh policy đúng |
| 02:12:24 | `iam.role_grant.committed`, resource revision tăng | Thay quyền đã có hiệu lực trong DB |
| 02:13:08 | `data_export.requested`, job ID | Job đã được chấp nhận |
| 02:13:12 | `data_export.completed`, object digest | Artifact đã được tạo theo kết quả được xác minh |
| 02:14:01 | `data_export.link_issued` | Đã cấp quyền tải trong thời hạn |
| 02:14:09 | Storage access event | Có yêu cầu tải tại storage; cần hiểu ý nghĩa “completed” của nguồn |
| 02:15:10 | `iam.role_revoke.committed` | Role bị thu hồi, chưa chắc URL tải đã mất hiệu lực |

Dòng thời gian minh họa không có nghĩa tất cả nguồn đồng bộ tuyệt đối; cần ghi nhận độ trễ, thứ tự theo revision và những phần chưa chắc chắn.

## 14. Kết quả review thiết kế: khi nào có thể chấp thuận?

### 14.1. Bảng quyết định cho case study

| Tiêu chí đóng | PASS khi | BLOCKED/UNKNOWN khi |
| --- | --- | --- |
| AuthN/AuthZ | Role grant và export chỉ hoạt động với principal/quyền phù hợp | Có đường cross-tenant hoặc gateway bypass |
| Audit coverage | Đã liệt kê request, deny, commit, job, link và download theo nguồn | Chỉ có access log 200/202 |
| Business–audit atomicity | Thay đổi role và outbox intent commit cùng transaction | Có crash window tạo role mà không có event bền |
| Event identity | Actor/executor, tenant, target, operation và policy version tin cậy | Tin client header hoặc message chưa xác minh |
| Event semantics | `accepted`, `committed`, `unknown`, `failed` được phân biệt | Log “success” khi outcome chưa xác nhận |
| Integrity/retention | Quyền IAM, append-only/checkpoint, kiểm tra và retention phù hợp | Ứng dụng có thể tự xóa/sửa toàn bộ audit |
| Privacy | Không ghi secret, raw payload, URL bearer | Log lộ token hoặc dữ liệu người học |
| Reliability | Test retry/crash/outage đạt; backlog/unknown có runbook | Scanner/audit lỗi nhưng hệ thống báo “clean” |
| Operational readiness | Có owner, alert, incident path và lịch kiểm tra | Không ai xử lý missing audit events |
| Release scope | Bằng chứng gắn artifact/config/environment sẽ deploy | Chỉ test trên sơ đồ hoặc môi trường khác |

**Chấp thuận thiết kế có điều kiện** có thể phù hợp khi kiến trúc được đánh giá đầy đủ nhưng còn test chỉ thực hiện được sau khi code hoàn thiện; tuy nhiên cổng production phải chặn cho đến khi test và bằng chứng thực thi đạt. Không đánh dấu “đã an toàn trong production” chỉ vì đội đã nhất trí với sơ đồ.

### 14.2. ADR mẫu

```text
Title: Auditable sensitive actions for Tenant Administration API
Scope: Role grant/revoke and student-data export across API/worker/storage
Security invariants:
  - Unauthorized actions never commit side effects.
  - Every committed role change has durable audit intent atomically.
  - Export lifecycle events distinguish accepted/created/link-issued/download.
  - Actor/executor/tenant/policy are verified, not client-asserted.
  - Audit is protected against unauthorized read/modify/delete.
Controls:
  - Resource-level authorization and step-up for privileged grants
  - Transactional outbox + stable operation IDs + dedup
  - Workload identity, least-privilege audit writer and storage access
  - Structured schema allowlist; secret redaction and retention
  - Append-only storage, separated integrity checkpoints and monitoring
  - Fault injection, negative tests, backlog alerts and reconciliation
Residual risks:
  - Central sink may receive events later than business commit.
  - External download evidence depends on storage logging semantics.
  - Admin/control-plane compromise remains a risk needing independent controls.
Release conditions:
  - Authorization/bypass tests PASS
  - Crash/duplicate/outage tests PASS
  - Audit source vs sink reconciliation PASS
  - Integrity, privacy and access controls verified in target environment
Owner/approver/review_date: Fill per organization governance
Reopen triggers:
  - New sensitive action, new trust boundary, audit schema change,
    storage/identity change, policy bypass or detected tampering
```

Mẫu này là tài liệu tham khảo, không phải một ngoại lệ hoặc chấp thuận thật; cần điền owner, phạm vi, phiên bản và bằng chứng hiện hành trước khi phê duyệt.

## 15. Bài tập thực hành: sự kiện audit “đã thành công” nhưng dữ liệu không khớp

### 15.1. Đề bài

Ứng dụng có ba service:

- `admin-api` quản lý role người dùng.
- `export-api` nhận yêu cầu xuất dữ liệu và gửi `export.requested`.
- `export-worker` tạo tệp trong object storage và cập nhật trạng thái.

Đội đang dùng logger chung: mỗi service gửi JSON qua HTTP đến audit collector. Không có outbox. Worker trả `export.completed` trước khi object storage xác nhận ghi xong. User ID lấy từ header `X-User` do gateway truyền, nhưng backend còn một cổng nội bộ truy cập được trực tiếp. Audit collector lưu toàn bộ request body “để phục vụ forensics”.

Một sự cố xảy ra: role trong database đã tăng, nhưng không thấy event cấp quyền; một bản xuất dữ liệu có `completed` trong log nhưng object không tồn tại; một log khác chứa token truy cập bị lộ.

**Yêu cầu người học:**

1. Chỉ ra ít nhất **sáu thiếu hụt thiết kế** và ranh giới tin cậy liên quan.
2. Viết security invariants cho role grant, export lifecycle và audit integrity/privacy.
3. Đề xuất schema event tối thiểu cho `iam.role_grant.committed` và `data_export.completed`.
4. Thiết kế đường ghi bền và xử lý lặp an toàn khi API/relay/worker crash.
5. Xác định hành vi khi kho audit trung tâm mất kết nối nhưng outbox còn hoạt động.
6. Lập ít nhất tám test (bao gồm negative test và fault injection).
7. Nêu điều kiện để đóng finding và mở production gate.

### 15.2. Hướng giải tham khảo

**Các thiếu hụt:**

- Role commit và audit gửi HTTP không cùng transaction → có thể thiếu event.
- Worker log `completed` trước khi storage xác nhận → tuyên bố outcome sai.
- Header `X-User` có thể bị giả qua direct-origin → actor attribution không đáng tin.
- Collector lưu raw request body → rò rỉ token/PII.
- Không nói rõ quyền xóa/sửa log, retention và integrity → audit có thể bị thao túng.
- Không có event ID/operation ID ổn định → duplicate/retry khó phân biệt.
- Chưa xác định authorization theo tenant và target → audit không ngăn role grant sai.
- Không có đối soát source–sink hoặc kiểm tra freshness → không biết khi nào mất log.

**Thiết kế khắc phục:** role grant kiểm tra quyền theo resource và step-up phù hợp, update role + append outbox trong cùng DB transaction. Relay có identity riêng và retry cùng event ID; sink dedup/append có kiểm soát. Export job lưu bền trạng thái, worker chỉ emit `completed` sau khi xác minh object reference; khi unknown thì đối soát. Backend chặn direct-origin không xác thực, không tin client-supplied identity; audit schema chỉ lưu trường cần thiết.

**Khi sink mất kết nối:** giữ audit intent bền tại outbox, alert lag/retry, có giới hạn backlog. Nếu không thể ghi outbox thì không commit role grant nhạy cảm. Không tự bảo rằng sink đã có event chỉ vì API trả `200`.

**Kiểm thử:** role grant cross-tenant bị từ chối; header giả bị từ chối; crash sau role DB commit trước response; relay gửi lặp; storage timeout; worker retry; queue đầy; token canary không xuất hiện trong log; analyst không đúng quyền không đọc được; tamper event giả lập bị phát hiện; failover không làm mất enforcement.

**Đóng finding:** có bằng chứng trong artifact/config sẽ deploy về authz, outbox atomicity, schema/privacy, sink IAM/integrity và fault injection. Những rủi ro còn lại có owner, giới hạn, thời hạn và quyết định đúng thẩm quyền.

### 15.3. Câu hỏi tự đánh giá

- **Có thể dùng một dòng access log HTTP `200` để kết luận role grant đã được thực thi một lần không?** Không. Nó không chứng minh state cuối, identity thực, tính toàn vẹn hay việc retry không làm phát sinh thay đổi khác.
- **Audit event có chữ ký hợp lệ có nghĩa event chắc chắn đúng sự thật không?** Không. Chữ ký chỉ có ý nghĩa khi identity/khóa được tin và subject đúng; một producer bị xâm phạm vẫn có thể ký nội dung sai.
- **Có nên ghi toàn bộ file export vào audit để đủ chứng cứ?** Không. Nên ghi reference, digest, loại dữ liệu và metadata tối thiểu; file cần nằm ở kho nghiệp vụ có phân quyền và retention phù hợp.
- **Khi audit sink lỗi, API nên luôn trả thành công để tránh ảnh hưởng availability?** Không. Cần biết bằng chứng bắt buộc có được ghi bền ở nguồn hay không, cùng chính sách fail-safe cho thao tác cụ thể.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Audit bằng access log HTTP duy nhất | Không rõ authorization, resource hay side effect | Thiết kế domain audit events theo operation |
| Ghi `success` ngay lúc nhận request | Nói sai về transaction/job chưa hoàn tất | Phân biệt requested, accepted, committed, unknown |
| Tin `user_id` từ client/header không bảo vệ | Gán sai actor và tạo đường impersonation | Verify identity và workload trust boundary |
| Ghi log sau DB commit bằng HTTP không bền | Crash có thể làm mất event | Transactional outbox hoặc cơ chế atomic phù hợp |
| Broker “exactly once” nên bỏ dedup | Relay/consumer vẫn có thể gửi lặp | Stable event/operation IDs và dedup |
| Tưởng URL đã cấp tức người dùng đã tải | Thiếu bằng chứng downstream | Audit tầng tải phù hợp và ghi mức độ chắc chắn |
| Lưu raw payload/token trong audit | Tạo kho dữ liệu nhạy cảm thứ hai | Schema allowlist, redaction và access governance |
| Để ứng dụng xóa audit của chính nó | Attacker/insider có thể che dấu | Append-only/retention và tách quyền |
| Có hash chain nên không thể bị sửa | Chưa bảo vệ checkpoint/khóa và điểm tin cậy | Checkpoint độc lập, verify định kỳ |
| Không ghi khi collector lỗi rồi tiếp tục | Mất chứng cứ của side effect nhạy cảm | Durable-at-source, fail-safe và alert |
| Log mọi request trái quyền không giới hạn | Dễ bị log amplification/DoS | Rate limit, quota và chính sách đầy đủ theo rủi ro |
| Coi timestamp là thứ tự toàn cục | Truy vết sai trong hệ phân tán | Operation ID, revision, occurred/recorded timestamps |
| Analyst có quyền xem audit mọi tenant | Rò rỉ dữ liệu qua hệ thống điều tra | RBAC, audit search và phân quyền theo mục đích |
| Đánh dấu finding fixed khi PR merge | Production có thể chưa deploy hay kiểm tra | Verify artifact/config và release gate |
| Mất audit nhưng dashboard vẫn xanh | Không phát hiện lỗ hổng quan sát | Freshness, source-to-sink reconciliation, heartbeat |

## 17. Checklist trước khi phát hành API có hành động nhạy cảm

- [ ] Danh mục các hành động nhạy cảm và rủi ro tương ứng đã được review.
- [ ] Mọi API/worker có authentication và authorization theo principal, action, resource, tenant và context.
- [ ] Các đường direct-origin, batch, webhook, queue, admin và failover không bypass enforcement.
- [ ] Có event schema ghi actor, executor, target, operation ID, quyết định policy, trạng thái, nguồn và version.
- [ ] Có phân biệt attempt, denied decision, business commit, async completion, link issue và download.
- [ ] Không tin danh tính/tenant/role do client hoặc message chưa xác minh cung cấp.
- [ ] Thay đổi nghiệp vụ nhạy cảm và audit intent bắt buộc được ghi bền atomically tại nguồn.
- [ ] Có strategy retry/dedup ổn định cho audit relay, broker và sink.
- [ ] Khi outcome không rõ, có trạng thái unknown và đối soát, không tự khẳng định thành công.
- [ ] Event không chứa token, secret, toàn bộ request body, file export hoặc URL tải bearer.
- [ ] Audit sink có IAM/retention/append-only phù hợp, tách quyền xem/ghi/quản trị và bảo vệ checkpoint.
- [ ] Có cơ chế phát hiện sửa/xóa/gap/duplicate và lệch cấu hình hoặc thời gian.
- [ ] Lỗi outbox, audit relay, sink, schema và đầy quota có hành vi fail-safe phù hợp.
- [ ] Có đối soát giữa operation nhạy cảm đã commit và audit intent/sink events.
- [ ] Có quyền truy vấn audit tối thiểu và audit cả hành động xem/export chứng cứ.
- [ ] Các test unauthorized, cross-tenant, crash windows, retry, timeout, tamper và privacy đều PASS.
- [ ] Alert/runbook có owner rõ cho role grant bất thường, export lượng lớn, backlog và integrity failure.
- [ ] Hồ sơ quyết định gắn artifact/config, môi trường, giới hạn, rủi ro còn lại và điều kiện mở lại review.

## Kết luận

**Audit hành động nhạy cảm** không chỉ là thu thập log mà là thiết kế **bằng chứng đáng tin cho những quyết định và side effect có thể ảnh hưởng đến quyền, dữ liệu và an toàn hệ thống**. Trong case study API nhiều tenant, một luồng audit tốt phải xác minh actor và executor, phân biệt yêu cầu với kết quả đã commit, liên kết thay đổi nghiệp vụ với audit intent bền vững, bảo vệ event trước sửa/xóa và không làm lộ dữ liệu nhạy cảm. Khi kết hợp **authorization đúng ranh giới, đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi fail-safe, kiểm thử crash/retry và đối soát**, đội kỹ thuật vừa giảm nguy cơ lạm dụng API vừa có bằng chứng đủ chất lượng để điều tra và đánh giá kiến trúc sau triển khai.
