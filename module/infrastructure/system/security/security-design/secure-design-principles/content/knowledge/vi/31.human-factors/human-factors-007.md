# Tránh workflow dễ bị bỏ qua control

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **thiết kế workflow và yếu tố con người** là một phần của secure design, không phải chỉ vấn đề UX hay đào tạo người dùng.
2. Phân biệt **security control**, điểm kiểm soát thật (**enforcement point**), bước nhắc nhở trên giao diện, điều kiện tiền đề, ngoại lệ hợp lệ và đường **bypass**.
3. Vẽ luồng công việc có trust boundaries, phân tích tất cả entry points (web, mobile, API, CLI, batch, queue, admin console, automation, import/export, callback) để chứng minh một thao tác nhạy cảm không thể đi đường khác nhằm bỏ qua kiểm soát.
4. Nhận biết nguyên nhân con người tự xây **shadow workflow**: bảo mật quá phiền, thông điệp khó hiểu, approval chậm, MFA fatigue, phân quyền sai, công cụ không hỗ trợ công việc thực và tình huống khẩn cấp không có đường xử lý được kiểm soát.
5. Thiết kế kiểm soát **mặc định an toàn, đúng thời điểm, dễ hiểu, tỷ lệ với rủi ro, có khả năng phục hồi**, kết hợp least privilege, separation of duties, defense in depth và fail securely.
6. Xây **exception/break-glass/JIT access** có điều kiện, thời hạn, chủ sở hữu, phê duyệt và audit, thay vì một công tắc `skipSecurity=true` vĩnh viễn.
7. Phát hiện và sửa các lỗi như chỉ ẩn nút trong UI, kiểm quyền lúc bắt đầu nhưng bỏ lúc commit, tin client flags, chuyển từ wizard sang API/queue để bỏ qua policy, retry tạo side effect mới, bypass khi dependency lỗi hoặc thay đổi policy ngoài kiểm soát.
8. Đưa kiểm soát vào **đúng ranh giới thực thi**, chuẩn hóa trạng thái/error messages, kiểm thử negative paths/concurrency/expiry và đo mức độ bypass lẫn tác động lên người dùng.

## 1. Tình huống: biểu mẫu an toàn nhưng API phía sau không an toàn

Một nền tảng SaaS cho phép nhân viên xuất dữ liệu khách hàng. Trên web, workflow được thiết kế:

```text
Mở trang Export
  → xác thực người dùng
  → chọn tenant/dataset
  → kiểm quyền export-bulk
  → hiển thị phân loại dữ liệu
  → yêu cầu người quản lý phê duyệt
  → xác thực MFA
  → tạo export job
  → ghi audit, cấp link tải có thời hạn
```

Nhìn trên màn hình, luồng này có vẻ bảo mật. Nhưng API nội bộ lại nhận:

```http
POST /internal/export/jobs HTTP/1.1
Authorization: Bearer <VALID_EMPLOYEE_TOKEN>
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "datasetId": "customers",
  "approved": true,
  "mfaPassed": true,
  "destination": "object-storage"
}
```

Nếu backend **tin `approved` và `mfaPassed` từ client**, người dùng có thể gọi trực tiếp API, gửi script CLI hoặc thay request từ developer tools để bỏ qua màn hình phê duyệt. Nếu worker nhận event `export.approved` rồi chạy ngay mà không xác thực nguồn và grant, việc “bắt buộc qua wizard” chỉ tồn tại trên giao diện.

Thêm một tình huống khác: người dùng hợp lệ cần xuất báo cáo gấp nhưng approval luôn mất nhiều ngày, nên họ chụp màn hình từng trang, dùng tài khoản được chia sẻ hoặc yêu cầu administrator tắt chính sách. **Một control đúng về mặt kỹ thuật nhưng cản trở quá mức có thể thúc đẩy các workaround rủi ro hơn.**

> **Nguyên tắc cốt lõi:** Thiết kế một con đường thực hiện công việc **vừa an toàn vừa đủ khả dụng**, và đặt kiểm soát tại nơi **side effect thực sự được chấp nhận**, không chỉ nơi người dùng nhìn thấy thông báo hay nút bấm.

## 2. Control, workflow và bypass: hiểu đúng các khái niệm

### 2.1. Security control là gì?

**Security control** là quy tắc và cơ chế giảm rủi ro cụ thể, ví dụ:

- **Authentication** xác minh principal.
- **Authorization** xác minh principal có quyền thực hiện action trên resource nào.
- **Step-up MFA** tăng độ tin cậy trong những hành động có rủi ro cao.
- **Approval và separation of duties** ngăn một người tự yêu cầu, tự phê duyệt và tự thực hiện hành động nhạy cảm khi policy không cho phép.
- **Data classification/DLP** kiểm nội dung và đích đến theo chính sách.
- **Quota, rate limit và resource budget** hạn chế lạm dụng khả năng xử lý.
- **Audit** giúp truy trách nhiệm và phát hiện sai lệch.
- **Encryption, safe defaults và bounded credentials** bảo vệ dữ liệu, quyền và thời hạn.

### 2.2. Control phải có cơ chế thực thi

| Thành phần | Ví dụ | Có đủ để chặn bypass? |
| --- | --- | --- |
| **UI guidance** | Hiển thị “Cần phê duyệt” | Không |
| **Disabled button** | Ẩn nút `Export` với viewer | Không, nếu API vẫn cho gọi |
| **Client-side validation** | React kiểm `approved===true` | Không, client có thể bị thay |
| **Gateway policy** | Kiểm token và chức năng API | Cần nhưng không đủ cho resource, job, internal paths |
| **Service-side PEP** | Export Service kiểm quyền, grant, tenant, approval tại tạo job | Có thể enforce điều kiện ở điểm nhận |
| **Worker-side PEP** | Worker kiểm grant/expiry/resource tại thực thi | Ngăn bypass qua queue và quyền đã hết hạn |
| **Resource constraint** | DB/object service từ chối đọc ngoài scope | Defense in depth ở ranh giới dữ liệu |
| **Audit log** | Ghi rõ ai yêu cầu và outcome | Phát hiện/điều tra, **không tự ngăn** nếu code vẫn cho effect |

**Policy Enforcement Point (PEP)** là nơi cơ chế **thực sự chặn hoặc cho phép**. Một lời cảnh báo chỉ hiệu quả khi công việc buộc phải đi qua điểm kiểm đó.

### 2.3. Bypass khác ngoại lệ hợp lệ

- **Bypass**: thực hiện tác vụ bằng con đường làm một control bắt buộc không được kiểm, hoặc làm nó vô hiệu hóa ngoài chính sách.
- **Exception hợp lệ**: một cơ chế chính thức trong policy cho phép cách xử lý khác **với quyền hạn, phạm vi, lý do, thời hạn, trách nhiệm và kiểm toán rõ**.
- **Break-glass**: đường khẩn cấp có giới hạn để giữ an toàn/vận hành khi quy trình thường không phù hợp, cần kiểm soát và hậu kiểm nghiêm ngặt.
- **Fallback**: hành vi đã được định nghĩa khi service/nhà cung cấp lỗi; không mặc nhiên đồng nghĩa bỏ control.
- **Shadow workflow**: cách nhân viên tự xây để hoàn thành công việc ngoài luồng được duyệt, có thể vì luồng chính khó dùng hoặc không đáp ứng nhu cầu.

Tự gắn `emergency=true` trong request không tạo thành ngoại lệ hợp lệ. Ngoại lệ phải do **authority được xác minh** cấp và giới hạn.

### 2.4. “Không thể bypass” là yêu cầu có phạm vi

Không có một UI hay hệ thống nào tuyệt đối chống được adversary kiểm soát **mọi administrator, KMS, host và dữ liệu**. Khi thiết kế, cần tuyên bố rõ:

1. Actor/workload nào trong threat model có thể cố bypass?
2. Đường nào phải đi qua PEP?
3. Bất biến business/security nào phải giữ?
4. Quyền của administrators/break-glass có thể thay đổi policy theo quy trình nào?
5. Chúng ta **ngăn** được thao tác nào và chỉ có thể **phát hiện/ứng cứu** thao tác nào?

## 3. Human factors: vì sao người dùng tìm đường vòng?

### 3.1. Ma sát an toàn và ma sát vô ích

**Friction** đôi khi cần thiết: ví dụ yêu cầu phê duyệt độc lập trước khi xóa 10.000 records. Nhưng nếu hệ thống yêu cầu MFA mỗi lần mở một tài liệu thường, thông báo mơ hồ hoặc approval mất thời gian không dự đoán được, người dùng sẽ tìm đường tránh.

| Ma sát | Ý nghĩa | Thiết kế tốt hơn |
| --- | --- | --- |
| MFA lặp quá thường | User quen bấm approve theo phản xạ | Step-up dựa trên hành động/rủi ro, phiên và reauth semantics |
| Approval không có SLA | Người dùng nhờ người khác dùng tài khoản admin | Queue/owner/deadline, escalation có audit |
| Permission denied không có hướng giải quyết | Người dùng xin quyền “super-admin” | Safe reason + request access theo đúng resource/action |
| Export quá nhiều bước thủ công | Nhân viên copy thủ công hoặc chia sẻ spreadsheet cá nhân | Approved export workflow với scope/output guardrails |
| Không có chế độ xử lý khẩn cấp | Incident team tắt policy trực tiếp | Break-glass có JIT/TTL/approval/trace |
| Policy thay đổi bất ngờ | Người dùng dùng token cũ hoặc thử API khác | Thông báo thay đổi và kênh hỗ trợ |
| Admin panel nhiều nút giống nhau | Nhầm tài nguyên hoặc tenant | Context rõ, preview, confirmation theo impact |
| Quá nhiều cảnh báo | Alert fatigue, bỏ qua tín hiệu thật | Ưu tiên, hợp nhất, giảm cảnh báo nhiễu, đo hiệu quả |

**Giảm friction** không đồng nghĩa bỏ xác thực/phê duyệt. Mục tiêu là **đặt đúng control đúng lúc**, cung cấp một đường hợp lệ thuận tiện hơn workaround và cải thiện hệ thống khi xuất hiện bypass.

### 3.2. Phân biệt nguyên nhân do con người và do hệ thống

Một nhân viên chia sẻ tài khoản có thể là hành vi vi phạm chính sách. Nhưng phân tích đầy đủ còn phải hỏi:

- Tại sao họ không được cấp role tối thiểu đủ làm việc?
- Onboarding/permission request có rõ và kịp thời không?
- Có chế độ delegated access thay tài khoản chung?
- Session MFA hoặc VPN có tạo thất bại liên tục?
- Có cách an toàn để chia sẻ kết quả công việc cho người cần?
- Người báo khó khăn có bị phạt khiến họ che giấu workaround không?

Truy tìm nguyên nhân hệ thống **không xóa trách nhiệm cá nhân**, nhưng giúp tránh giải pháp chỉ tăng đào tạo mà không sửa điểm yếu kiến trúc.

### 3.3. Human factors cũng ảnh hưởng administrator và developer

Developers có thể bỏ policy middleware để “test nhanh”, admin cấp quyền quá rộng để xử lý ticket, SRE tắt logging để sửa outage, và security reviewer chỉ duyệt hình ảnh UI mà không kiểm API. Thiết kế cần giảm cơ hội mắc lỗi bằng **safe APIs, defaults, templates, automated checks và policy-as-code**.

### 3.4. Chỉ dạy “đừng bypass” là chưa đủ

Awareness training giúp người dùng hiểu vì sao control tồn tại nhưng không thể thay cho **least-privilege IAM**, technical enforcement, usability testing hay đường ngoại lệ hợp lệ. Ngược lại, một UI dễ dùng nhưng backend tin `mfaPassed` vẫn bypass được bằng HTTP client.

## 4. Đặt control tại điểm công việc tạo side effect

### 4.1. Một luồng điển hình

```mermaid
flowchart TD
    U["Nhân viên / ứng dụng"]
    UI["UI wizard<br/>hướng dẫn + contextual UX"]
    API["API / Use-case handler<br/>AuthN + AuthZ + admission"]
    APPROVAL["Approval service<br/>separate authority"]
    JOB[("Durable job / outbox")]
    WORKER["Worker<br/>grant validation + runtime PEP"]
    DATA[("Tenant data store<br/>scoped access")]
    DEST["Authorized export destination"]
    AUDIT[("Security audit + outcome")]

    U --> UI
    UI --> API
    U -. "Direct REST/CLI/GraphQL attempts" .-> API
    API --> APPROVAL
    APPROVAL --> API
    API -->|"Verified grant + job"| JOB
    JOB --> WORKER
    WORKER --> DATA
    WORKER --> DEST
    API -. "Decision/enforcement" .-> AUDIT
    WORKER -. "Execution/outcome" .-> AUDIT
```

**Điểm an toàn:** Bất kể request từ UI hay CLI, Export Service phải kiểm **server-side**. Worker tiếp tục kiểm **job identity, grant và resource**; data service/storage chỉ cho phép workload đúng scope. Approval xuất phát từ authority, không phải checkbox trên client.

### 4.2. Check ở đầu wizard không đủ

Giả sử user được cấp quyền lúc mở trang nhưng quyền bị revoke trước khi bấm “Confirm”. Session UI có thể vẫn hiển thị nút. Nếu backend chỉ dựa vào thông tin client đã cache, thao tác được thực thi sai.

**Quy tắc:** Với operation nhạy cảm, enforce ở thời điểm **commit hoặc phát side effect** theo semantics được duyệt. Nếu kiểm lúc đầu, phải có grant ràng buộc resource/action/TTL/version và cơ chế invalidation/recheck phù hợp.

### 4.3. Checklist ranh giới cho một operation

```text
Can execute(action, resource, context) =
    authenticated principal or trusted workload
AND function permission
AND tenant/resource authorization
AND required approval/step-up satisfied
AND current policy/resource state acceptable
AND valid input/target/destination
AND budget/anti-abuse constraints satisfied
AND event/receipt obligations satisfied as required
```

Không cho caller tự khai các biến bên phải rồi chấp nhận vì UI đã “kiểm trước”.

## 5. Threat model cho workflow dễ bị bypass

### 5.1. Đối thủ và khả năng

1. **Người dùng được xác thực nhưng thiếu quyền** gọi API trực tiếp.
2. **Tenant admin** cố vượt ranh giới tenant hoặc tự phê duyệt yêu cầu của mình.
3. **Nhân viên thiếu lựa chọn hợp lệ** dùng tài khoản chung/copy thủ công.
4. **Client bị chiếm** gửi `approved=true` hoặc `priority=critical`.
5. **Worker bị chiếm** dùng credential có quyền rộng để bypass API policy.
6. **Developer/CI account** tắt lint/security gate để deploy nhanh.
7. **SRE trong outage** bật allow-all/skip-approval vô thời hạn.
8. **Partner integration** sử dụng legacy endpoint chưa có PEP.
9. **Attacker lợi dụng lỗi PDP/PIP** để kích hoạt fallback sai.
10. **Insider có quyền thay policy/audit** cố giấu đường bypass.

### 5.2. Tài sản cần bảo vệ

- Dữ liệu từng tenant, bản xuất, secrets và signed links.
- Quyền quản trị, role assignments, approval và audit evidence.
- Business invariants: số dư, trạng thái giao dịch, giới hạn xóa/xuất.
- Availability: API/queue/worker/provider budgets.
- Quyền của người dùng thật được thực hiện **đúng yêu cầu và không vượt phạm vi**.

### 5.3. Các kỹ thuật bypass thường gặp

| Bypass | Ví dụ | Control đúng chỗ |
| --- | --- | --- |
| Chỉ ẩn UI | Gọi API bằng script | Server-side function/resource PEP |
| Tin client flag | `mfaPassed=true` | Verified challenge/step-up record |
| Tin tenant trong path/body | Đọc tenant B bằng ID | Authoritative resource lookup |
| Approval là checkbox | Caller gửi `approved=true` | Approval service, signed scoped reference |
| API version cũ | `/v1/export` chưa kiểm quyền | Shared domain enforcement hoặc retire version |
| Queue bypass | Publish `report.export.requested` trực tiếp | Authenticated producer + execution-time grant |
| Admin backdoor | `/maintenance/export-all` | JIT/SoD/TTL/independent audit |
| Fail-open | PDP timeout → allow | Explicit fail-secure policy |
| Stale cache | Quyền cũ còn ALLOW | Version/TTL/revocation behavior |
| Approval replay | Dùng approval cũ cho job mới | Scope/bind intent, resource, TTL, nonce/usage policy |
| Cross-channel | Web cần MFA, CLI không | Cùng domain action policy |
| Copy/manual export | Chụp màn hình từng trang | Least-data disclosure + legitimate export path, monitoring |

### 5.4. Lưu ý về thứ tự và bằng chứng

Một workflow có nhiều bước **không nhất thiết an toàn hơn**. Nếu có 7 bước nhưng một endpoint bỏ qua bước 5, tính bảo mật phụ thuộc vào endpoint, không phải số màn hình.

Threat model phải xem **all ways to initiate, authorize, execute, complete, retry, cancel and undo** operation, bao gồm lệnh định kỳ, support tooling và data migration.

## 6. Safe default và “con đường đúng dễ hơn con đường sai”

### 6.1. Defaults phải vừa an toàn vừa có ý nghĩa

| Trường UX/workflow | Default an toàn |
| --- | --- |
| Share document | Private; người chia sẻ chọn rõ recipients và TTL |
| Export dataset | Minimum fields, bounded date range, approved destination |
| Permission request | Scope action/resource cụ thể, TTL và justification |
| MFA step-up | Yêu cầu theo risk tier và freshness policy |
| API token | Minimum scopes, expiry, rotation, không gửi qua chat |
| Log visibility | Restricted readers, redact secrets |
| Admin action | Preview impact + protected commit + audit |
| Delete operation | Bounded scope, confirmation/approval khi rủi ro |

Không nên mặc định `ALL_TENANTS`, `ALL_FIELDS`, `NEVER_EXPIRES` hoặc `skipApproval=true` chỉ để giảm số lần người dùng nhấp.

### 6.2. Progressive disclosure và contextual control

Với thao tác ít rủi ro, UI chỉ cần thông tin tối thiểu. Khi user chọn `export-bulk`, có thể mới hiển thị:

- Số lượng/loại dữ liệu ước tính.
- Những người có thể truy cập kết quả.
- Đích đến, thời hạn link và mục đích.
- Phê duyệt/MFA cần thiết và ai xử lý.
- Nếu không được phép, **cách xin quyền đúng scope**.

Tránh hiển thị quá nhiều cảnh báo chung cho mọi thao tác: người dùng sẽ bỏ qua thông điệp quan trọng vì quen mắt.

### 6.3. “Secure path” phải hoàn thành được công việc

Nếu workflow từ chối export vì quá lớn, nên cung cấp lựa chọn được kiểm soát: thu hẹp khoảng thời gian, chọn trường ít nhạy cảm, queue có quota hoặc yêu cầu phê duyệt nâng hạn mức. Đừng chỉ trả `403` không giải thích rồi mong người dùng không dùng workaround.

### 6.4. Không hi sinh authorization vì trải nghiệm

Một màn hình “yêu cầu phê duyệt” dễ dùng hơn không cho phép backend nhận `approvalId` do user tự nhập rồi bỏ kiểm actor, resource và hiệu lực. **Human-centered design hỗ trợ enforcement**, không thay enforcement.

## 7. Approval workflow: không biến phê duyệt thành một nút trang trí

### 7.1. Một approval có phạm vi xác định

Một yêu cầu export nhạy cảm nên gắn **người yêu cầu, action, tenant/resource, data classification, số lượng/giới hạn, destination, thời gian và policy version**. Người phê duyệt phải có thẩm quyền cho đúng loại operation.

```json
{
  "approvalId": "approval-817",
  "requestId": "export-request-817",
  "requestedBy": "verified-user-17",
  "approvedBy": "verified-manager-25",
  "tenantId": "tenant-A",
  "action": "document.export-bulk",
  "resourceScope": {
    "projectId": "project-39",
    "classification": "internal",
    "maximumDocuments": 3000
  },
  "destinationId": "approved-tenant-A-archive",
  "status": "APPROVED",
  "issuedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T05:00:00Z",
  "policyVersion": "export-policy-12"
}
```

Đây là **record minh họa**, không phải bằng chứng đáng tin khi do client tự gửi. Backend cần lấy approval từ service có authority, xác thực issuer/decision, trạng thái, grant scope, actor, SoD và expiry.

### 7.2. Các trạng thái cần phân biệt

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> REQUESTED: submit
    REQUESTED --> APPROVED: authorized reviewer
    REQUESTED --> REJECTED: reviewer denies
    REQUESTED --> CANCELLED: requester cancels
    APPROVED --> CONSUMED: valid action committed
    APPROVED --> EXPIRED: TTL passes
    APPROVED --> REVOKED: administrator revokes
    REJECTED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Trong sản phẩm thực, state machine còn có re-approval, partial execution hoặc approval nhiều cấp. **Từng transition phải được enforce ở server**, không dựa vào cờ state tự khai từ frontend.

### 7.3. Approval laundering và đổi payload

Một user yêu cầu export 100 tài liệu, được manager duyệt, rồi chỉnh body thành 10.000 tài liệu trước khi gọi API. Nếu approval chỉ gắn `approved=true`, backend có thể thực hiện operation khác với intent được duyệt.

Giải pháp:

- Canonicalize command theo phiên bản rõ.
- Ràng buộc approval với **digest/scope của business intent** hoặc chính các thuộc tính thiết yếu.
- Khi scope/cost/destination thay đổi vượt điều kiện, yêu cầu re-approval.
- Không cho “approve 100 files” dùng lại để export nhiều lần nếu policy là một lần.
- Dùng conditional commit/idempotency khi approval có single-use semantics.

### 7.4. Separation of duties không chỉ là UI

Nếu policy yêu cầu người tạo không tự phê duyệt, phải kiểm **principal identity và quan hệ tổ chức đáng tin** ở Approval Service, không chỉ ẩn tên requester trong dropdown. Kiểm cả API/CLI, nhóm role và delegated admins; **hai tài khoản cùng do một người kiểm soát** có thể vẫn không đạt mục tiêu SoD theo threat model.

### 7.5. Approval fatigue và thiết kế quyết định

Người quản lý nhận 200 yêu cầu giống nhau mỗi ngày dễ bấm duyệt hàng loạt không đọc. Cải thiện:

1. Hiển thị **mục đích, scope, rủi ro và khác biệt so với ngưỡng bình thường**.
2. Loại bỏ yêu cầu lặp vô ích, hợp nhất công việc **khi không làm tăng phạm vi quyền**.
3. Giới hạn bulk approve cho loại ít rủi ro; yêu cầu xem chi tiết với action nhạy cảm.
4. Tự động từ chối/đòi sửa yêu cầu thiếu recipient, destination hoặc justification.
5. Áp dụng SLA/escalation và kênh xử lý khi approver vắng mặt.
6. Giám sát tỷ lệ approve nhanh bất thường, self-approval và override.

**Không thể giải quyết approval fatigue bằng cách loại bỏ toàn bộ phê duyệt** khi rủi ro thực tế vẫn cần SoD. Có thể thiết kế policy dựa trên rủi ro để các trường hợp ít rủi ro được xử lý tự động *nếu đã được phê duyệt ở cấp chính sách*.

## 8. MFA/step-up: giảm fatigue mà vẫn cưỡng chế tại nơi cần

### 8.1. Authentication khác authorization

MFA giúp tăng tin cậy danh tính nhưng không tự cấp quyền. Một user đăng nhập bằng MFA đúng vẫn có thể không có `tenant.role.assign`, hoặc không được truy cập document của tenant khác.

### 8.2. Step-up phải gắn với hành động và độ mới của xác thực

Một step-up grant có thể mô tả:

```text
subject: verified-user-17
audience: export-service-prod
purpose/action: document.export-bulk
resource/tenant: tenant-A/project-39
assurance: approved-step-up-method
issuedAt: ...
expiresAt: ...
sessionBinding: verified-session-reference
```

Không chấp nhận `mfaPassed=true` từ request body. Backend kiểm assertion/record từ authentication authority theo **method, freshness, principal, audience, action scope và binding**.

### 8.3. MFA fatigue và thiết kế chống “approve cho xong”

Rủi ro:

- Kẻ tấn công spam push cho tới khi nạn nhân bấm approve.
- Một approval notification không cho thấy **nguồn, hành động, thời điểm**.
- Admin bị yêu cầu xác thực lại quá thường, học thói quen xác nhận máy móc.

Biện pháp tùy risk tier:

- Ưu tiên cơ chế **phishing-resistant authentication** khi phù hợp, ví dụ chuẩn xác thực có ràng buộc origin.
- Hiển thị rõ yêu cầu và ngữ cảnh, tránh prompt nhập nhằng.
- Giới hạn/rate-limit số lần thử và cảnh báo repeated unsolicited prompts.
- Step-up có thời hạn hợp lý và không lặp vô ích trong cùng authenticated session.
- Không dùng authentication success của phiên cũ để thực thi một privileged action không nằm trong scope.

### 8.4. Error message giúp làm đúng

Thay vì “Security policy failed”, có thể hiển thị:

> “Bạn cần xác thực lại để xuất bộ dữ liệu này. Hành động sẽ áp dụng cho dự án X và tạo bản tải về có thời hạn.”

Thông báo không nên lộ secret policy predicates hoặc tenant data ngoài quyền. Tính minh bạch đủ để user biết **cách hoàn tất an toàn**, không phải toàn bộ nội bộ PDP.

### 8.5. Accessibility và phương thức dự phòng

Một người không thể dùng phương thức MFA chủ đạo vì thiết bị/hỗ trợ tiếp cận cần **recovery path an toàn**: xác thực bổ sung, identity proofing/procedure có thẩm quyền, anti-social-engineering, giới hạn quyền và audit.

Không để “không nhận được push” trở thành lý do để helpdesk **tắt MFA vĩnh viễn**. Recovery phải được xây như một phần của policy, được kiểm thử như một entry point nhạy cảm.

## 9. Request access và least privilege: tránh vòng lặp xin admin

### 9.1. Đừng đưa “xin full admin” làm giải pháp mặc định

Một người cần tải tài liệu `doc-91` không nên phải nhận `tenant.admin` trong 90 ngày chỉ để xử lý một ticket. Cơ chế **request access** nên:

- Đề xuất action/resource scope tối thiểu.
- Có lý do nghiệp vụ và người phê duyệt đúng.
- Có TTL hoặc số lần sử dụng.
- Có notification và khả năng theo dõi trạng thái.
- Tự thu hồi hoặc nhắc review khi hết thời hạn.
- Có chứng cứ decision/enforcement/outcome.

### 9.2. Chỉ “deny” mà không có đường sửa có thể sinh bypass

Một form bị 403 nhưng không nói ai có quyền cho phép sẽ thúc đẩy user mượn token hoặc yêu cầu shared account. Cung cấp kênh `Request access` có thể kiểm soát **không phải ban đặc quyền cho user**, mà là hướng dẫn tới quy trình đúng.

### 9.3. Access request chống enumeration

Nếu resource ID không thuộc scope, UI không được tiết lộ owner, tenant hoặc danh sách approver bí mật chỉ để hỗ trợ xin quyền. Có thể dùng thông điệp “Bạn không có quyền xem hoặc tài nguyên không khả dụng” và kênh hỗ trợ phân quyền.

### 9.4. Right-sizing và review quyền

Theo dõi các grants:

| Dấu hiệu | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Người dùng xin super-admin thường xuyên | Role model thiếu permission hẹp | Tạo/scopify delegated permission |
| Grant kéo dài nhưng không dùng | Thiếu expiry/review | Auto-expire/JIT, review |
| Người dùng chia sẻ account | Workflow ủy quyền không khả dụng | Delegated user/service identity |
| Quá nhiều approvals cùng loại | Policy đặt sai risk threshold | Risk-based preapproval có giới hạn |
| Team vận hành liên tục override | Deadline/SLA của workflow không phù hợp | Sửa capacity/escalation và break-glass |

Tránh tự thu hồi quyền ngay khi không thấy usage nếu điều đó có thể làm các luồng kinh doanh hiếm gặp nhưng quan trọng bị gián đoạn; cần review theo context.

## 10. Break-glass và ngoại lệ: đường khẩn cấp không phải cửa sau

### 10.1. Vì sao phải thiết kế từ đầu?

Trong outage, người trực vận hành có thể phải khôi phục service dù Approval Service/PDP không hoạt động. Nếu không có cơ chế an toàn được dự liệu, họ sẽ:

- Xin credential root dùng chung.
- Tắt policy bằng environment variable.
- Chỉnh database trực tiếp.
- Xóa security gate để deploy hotfix.
- Dùng tài khoản cũ không ai review.

Những workaround có thể rủi ro hơn một **break-glass workflow có giới hạn**.

### 10.2. Những tính chất cần có

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Mục đích** | Chỉ ứng cứu hoặc khôi phục đã định nghĩa |
| **Principal** | Identity thật, có step-up/assurance theo rủi ro |
| **Scope** | Action, resource, tenant, environment, time |
| **TTL** | Thu hồi tự động; không evergreen grants |
| **Approval** | Trước hoặc hậu kiểm theo emergency policy |
| **SoD** | Người đổi quyền không tự xóa evidence |
| **Audit độc lập** | Ghi dùng quyền khẩn, nơi nhận, outcome |
| **Rate/impact controls** | Không tự cho phép export toàn hệ thống ngoài yêu cầu |
| **Runbook** | Tiêu chí kích hoạt, cách đóng, contact/escalation |
| **Review** | Incident case, bằng chứng sử dụng và cải tiến |

### 10.3. State machine của break-glass

```mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> REQUESTED: incident + verified identity
    REQUESTED --> ACTIVE: authorized JIT grant
    REQUESTED --> REJECTED: validation fails
    ACTIVE --> EXPIRED: deadline
    ACTIVE --> REVOKED: incident owner
    ACTIVE --> REVIEW_REQUIRED: emergency use finished
    REVIEW_REQUIRED --> CLOSED: audit + review
    EXPIRED --> REVIEW_REQUIRED: review outstanding activity
    REVOKED --> REVIEW_REQUIRED: review
    REJECTED --> [*]
    CLOSED --> [*]
```

Nếu các state transitions có thể được kích hoạt bằng `?override=true` từ API client, break-glass không an toàn. Identity, grant và approver/case phải đến từ service có thẩm quyền.

### 10.4. Pre-approved emergency policy và “offline mode”

Đôi khi hệ thống quan trọng cần hoạt động khi central PDP offline. Có thể có **emergency credentials/policies đã được phê duyệt trước**, hạn chế scope, TTL, loại operations và công cụ ghi audit độc lập. Một giải pháp như vậy phải có giả định vận hành và bài kiểm thử downtime cụ thể.

Không dùng:

```ts
// PHẢN VÍ DỤ: Policy Service chết thì bỏ kiểm quyền.
try {
  await policy.requireAllowed(actor, "tenant.export-all", tenantId);
} catch {
  return exportEverything();
}
```

Một fallback an toàn không được tạo **quyền mới vô hạn khi không còn bằng chứng**.

### 10.5. Override chính sách khác override bằng chứng

Emergency actor có thể được phép thực thi một hành động ngoài quy trình thường, nhưng không được tự xóa, chỉnh hay tắt audit nhằm che giấu hành động đó. Control plane nên lưu emergency grant activation ở trust boundary độc lập.

## 11. Thiết kế từ chối và thông báo lỗi không tạo động lực vượt quyền

### 11.1. Nhóm lỗi cần phân biệt

| Trạng thái | Nội dung UX nên truyền tải | Hành vi backend |
| --- | --- | --- |
| **UNAUTHENTICATED** | Đăng nhập lại theo luồng tin cậy | Không có side effect |
| **NOT_AUTHORIZED** | Không đủ quyền; cách yêu cầu quyền hẹp | PEP deny |
| **NEEDS_APPROVAL** | Ai có thể xem yêu cầu và trạng thái | Không coi pending là approved |
| **NEEDS_STEP_UP** | Phương thức xác thực bổ sung và phạm vi | Không chấp nhận client flag |
| **POLICY_UNAVAILABLE** | Không thể xác minh quyền, thử lại an toàn | Fail-secure; không gộp thành thiếu role |
| **RESOURCE_CHANGED** | Dữ liệu/trạng thái đã đổi, làm mới | Recheck hoặc reject stale command |
| **QUOTA_LIMIT** | Thu hẹp phạm vi/đặt lịch nếu được phép | Không nhận job unlimited |
| **CONFLICT/REPLAY** | Tác vụ đã tồn tại; xem trạng thái | Không tạo side effect mới |
| **EMERGENCY_REVIEW** | Kênh incident được phê duyệt | Không hiển thị “bypass” công khai |

### 11.2. Tránh lộ cấu trúc nội bộ

Không hiển thị `tenant-B customer export denied because finance-group-14` cho người không được thấy tenant B. Có thể tách:

- Public message: “Bạn không có quyền thực hiện thao tác hoặc tài nguyên không khả dụng.”
- Internal safe reason: `RESOURCE_NOT_VISIBLE`.
- Detailed forensic context: trong security audit có ACL/retention, không phản chiếu ngoài.

### 11.3. Không biến người dùng thành “máy đo policy”

Nếu response tiết lộ chính xác từng membership/rule, attacker có thể dò từng điều kiện cho đến khi đạt quyền. Ngược lại, mọi lỗi đều `Unknown error` khiến người dùng hợp lệ khó sửa. Thiết kế **reason families** và kênh request access an toàn là điểm cân bằng.

### 11.4. Error path cũng là một luồng quyền

Lỗi xảy ra trước/sau side effect có thể khác nhau:

```text
DENY before execution      -> no effect, safe error
ALLOW + job ACCEPTED       -> return job ID; do not duplicate
ALLOW + worker timeout     -> outcome UNKNOWN/PENDING, reconcile
ALLOW + committed mutation -> do not claim rollback merely due response loss
```

Không vì muốn UI “không báo lỗi” mà trả thành công khi chưa biết operation đã thực thi, đặc biệt với payment, permission grants và destructive actions.

## 12. Một policy cho nhiều entry point: web, API, mobile, CLI và queue

### 12.1. Ma trận đường vào

| Entry point | Người gọi | Rủi ro bypass | Boundary cần kiểm |
| --- | --- | --- | --- |
| **Web UI** | User qua browser | Disabled button/client flags có thể bị thay | Domain use case/server PEP |
| **Mobile app** | User trên device | Version cũ/cache/offline queue | Server PEP, command/grant validation |
| **Public REST API** | SDK, script, partner | Không qua wizard | AuthN + function/resource PEP |
| **GraphQL mutation** | App/automation | Resolver gọi thẳng domain function | Resolver/use-case PEP |
| **gRPC/internal RPC** | Workload nội bộ | Tin “internal traffic” | mTLS identity + scoped policy |
| **Message queue** | Producer/service | Fake event, delayed execution | Producer auth + consumer-side PEP |
| **Scheduled task** | Cron/workload | Chạy dưới service-admin role rộng | Job grant + least privilege |
| **Support/admin console** | Người hỗ trợ | Emergency flag hoặc role chung | JIT, approval, SoD, audit |
| **Database migration** | CI/CD/DBA | DDL/data edits ngoài service | Migration IAM/change approval/audit |
| **Import/CSV batch** | User/partner | Bulk mutation bỏ per-row policy | Batch scope + per-row checks |
| **Webhook/callback** | Provider/partner | Signed payload được phát lại, giả source | Verify authenticity, freshness, operation policy |
| **Offline sync** | Device/client queue | Grant đã revoke trước sync | Revalidate tại sync/commit |

Một kiểm soát được mô tả là “bắt buộc” phải hiện diện ở **mọi con đường có thể gây cùng một effect**, hoặc chứng minh con đường khác bị chặn ở ranh giới dữ liệu/kỹ thuật.

### 12.2. Dùng chung use-case boundary thay vì copy policy thủ công

```text
REST handler       ─┐
GraphQL mutation   ─┤
CLI approved tool  ─┼─> executeBusinessCommand(verifiedContext, command)
Queue consumer     ─┤       ├─ AuthN/job-grant validation
Scheduled worker   ─┘       ├─ PEP: action/resource/tenant/approval
                            ├─ domain invariants + quota
                            ├─ durable audit intent
                            └─ conditional side effect
```

Tái sử dụng **domain policy** giảm nguy cơ mỗi endpoint diễn giải khác nhau. Tuy nhiên, middleware không được dùng một cách mù quáng: queue worker cần execution-time grant và REST client cần session/CSRF protections theo loại transport; **entry-specific checks** vẫn cần.

### 12.3. Anti-pattern “UI đã check rồi”

```ts
// KHÔNG AN TOÀN: backend không enforce function/resource policy.
app.post("/api/export", async (req, res) => {
  const job = await exportJobs.create(req.body);
  res.status(202).json({ jobId: job.id });
});
```

Ngay cả khi UI chỉ cho người có role export bấm nút, endpoint này vẫn có thể bị gọi trực tiếp bằng token của viewer nếu không có server-side guardrails.

### 12.4. Internal API không tự đáng tin

“Chỉ workload nội bộ mới gọi được” là một **network control**, không chứng minh workload được quyền đọc mọi dữ liệu. Một bị RCE trong service A có thể gọi service B bằng network path hợp lệ. Resource service cần **workload identity, action scope, resource tenant và grant constraints**.

### 12.5. Migration/legacy endpoints

Một endpoint cũ `/v1/export` không có kiểm soát có thể trở thành đường bypass khi `/v2/export` được harden. Nên:

1. Inventory và document mọi routes/versions.
2. Enforce cùng domain handler hoặc ngừng route theo kế hoạch.
3. Có negative tests cho cả v1/v2 và aliases.
4. Không tạm cấp quyền rộng chỉ để SDK cũ hoạt động.
5. Khi cần tương thích, dùng adapter chuyển đổi data contract nhưng **không giảm chuẩn bảo mật**.

## 13. Authorization ở thời điểm commit: chống TOCTOU và stale state

### 13.1. Time-of-check/time-of-use

```text
T0: UI hiển thị "được phép xóa"
T1: API kiểm user có role "project-admin"
T2: Owner thu hồi role
T3: Worker xóa 1000 tài liệu
```

Nếu chỉ check T1 rồi giữ kết quả “được phép” mãi, worker có thể gây effect ngoài policy ở T3. Phải định nghĩa **revocation semantics**:

- Một lệnh nhạy cảm cần **quyền hiện hành tại execution**?
- Hay đã có **approval snapshot/delegated grant** cho phép job tiếp tục trong scope/TTL xác định?
- Nếu role bị thu hồi, có cần cancel jobs đang chạy?
- Nếu resource đổi owner hoặc classification, có re-evaluate không?

Không có câu trả lời áp dụng mọi nghiệp vụ; điều quan trọng là **semantics tường minh, enforcement và audit**.

### 13.2. Conditional update ở data boundary

Ví dụ một hành động thay role phải đòi trạng thái membership đúng và approval còn hiệu lực khi commit:

```sql
UPDATE tenant_memberships
SET role_id = :approved_target_role,
    version = version + 1
WHERE membership_id = :target_membership_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND status = 'ACTIVE'
RETURNING membership_id, role_id, version;
```

**Đây chỉ là một phần điều kiện atomic state**. AuthN, actor permission, SoD, approval issuer/scope/expiry và constraint nghiệp vụ phải được kiểm trong một transaction/protocol phù hợp. SQL không tự chứng minh người gọi có quyền.

### 13.3. Approval consumption và concurrent attempts

Hai requests cùng dùng một approval single-use có thể đến đồng thời. Nếu mỗi request `SELECT status=APPROVED` rồi chạy effect trước khi cập nhật `CONSUMED`, có thể bị double execution.

Giải pháp:

- Claim approval bằng **conditional update/transaction**.
- Bind approval với stable command ID và intended payload.
- Domain unique constraints/idempotency chặn duplicate effect.
- Ghi audit decision và business outcome riêng.
- Nếu provider side effect ngoài DB có kết quả không rõ, dùng stable provider ID/reconciliation, không tạo key mới sau timeout.

### 13.4. Frontend state chỉ là gợi ý

UI có thể hiển thị `Approved` và `MFA verified` để hướng dẫn, nhưng backend phải kiểm **authority record** khi có side effect. Không lấy local storage/sessionStorage/cookie không được bảo vệ làm nguồn permission.

### 13.5. Policy cache và quyền bị thu hồi

Một cache ALLOW theo `actor/resource/action` cần version/TTL/invalidation. Với dữ liệu nhạy cảm, stale ALLOW kéo dài có thể là bypass. Log **cache source, age, policy/resource version**, kiểm revoke handling theo risk tier.

## 14. Worker và automation: không để máy móc bỏ bước kiểm soát

### 14.1. Actor không đồng nghĩa executor

Export job có thể do `user-17` tạo, `manager-25` phê duyệt và `export-worker-prod` thực thi. Audit/authorization cần tách:

```text
actor         = user-17
approver      = manager-25
executor      = export-worker-prod
jobId         = job-901
operation     = document.export-bulk
tenant        = tenant-A
resourceScope = project-39
```

Nếu worker dùng một shared admin credential được phép đọc mọi tenant mà không cần grant, compromised queue producer có thể tạo job giả. **Worker phải kiểm job identity/issuer/audience/scope và PEP ngay tại execution.**

### 14.2. Job grant không phải dữ liệu tự khai

Ví dụ record chính sách do **Job Authorization Service** cấp:

```json
{
  "grantId": "job-grant-901",
  "issuer": "approved-job-service",
  "audience": "document-data-api-prod",
  "subjectWorkload": "export-worker-prod",
  "initiator": "verified-user-17",
  "tenantId": "tenant-A",
  "action": "document.read-for-export",
  "resourceScope": "project-39",
  "maxDocuments": 3000,
  "expiresAt": "2026-12-03T05:00:00Z",
  "approvalRef": "approval-817"
}
```

Các trường trên chỉ đáng tin khi được **xác thực từ authority** và so với workload identity hiện tại. Một message JSON giả định tương tự, không có evidence of authenticity, **không phải grant**.

### 14.3. Thiết kế job state machine có quyền

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: authorization or approval fails
    REQUESTED --> QUEUED: approved, budget reserved
    QUEUED --> RUNNING: worker claims with valid grant
    QUEUED --> CANCELLED: authorized cancel
    RUNNING --> SUCCEEDED: approved effect committed
    RUNNING --> FAILED: permanent failure
    RUNNING --> NEEDS_RECONCILIATION: outcome unknown
    RUNNING --> CANCELLING: authorized cancel
    CANCELLING --> CANCELLED: execution stopped and settled
    NEEDS_RECONCILIATION --> SUCCEEDED: reconciled success
    NEEDS_RECONCILIATION --> FAILED: reconciled failure
```

Mỗi transition cần kiểm **actor/workload permission, job owner, state/version và side-effect semantics**. User không được đổi `RUNNING→SUCCEEDED` bằng REST body để bỏ qua controls.

### 14.4. Replay, retries và lạm dụng

Một webhook/queue redelivery có thể chạy cùng job nhiều lần. **Idempotency key, unique command identity, inbox/outbox và provider idempotency** bổ sung cho authorization. Một approval hợp lệ không cấp quyền thực thi cùng lệnh vô hạn khi policy chỉ cho một lần.

### 14.5. Scheduled tasks cũng cần permission rõ

Cron/reindex/backup có thể không có end-user actor, nhưng cần **workload principal riêng, action allowlist, data scope, time window, execution budget và audit**. Không dùng `actor=system` như giấy phép bypass.

## 15. Policy-as-code và “secure paved road” cho developer

Một giải pháp bền vững không dựa vào việc mọi developer nhớ thêm `if (canAccess())` ở mọi route. Hãy thiết kế abstractions khó dùng sai.

### 15.1. Command handler bắt buộc nhận verified context

```ts
type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
  authMethod: "session" | "workload";
}>;

type ExportIntent = Readonly<{
  projectId: string;
  format: "csv" | "pdf";
  fieldSet: readonly string[];
  destinationId: string;
  idempotencyKey: string;
}>;

type AuthorizationEvidence = Readonly<{
  decisionId: string;
  policyVersion: string;
  principalId: string;
  tenantId: string;
  action: "document.export-bulk";
  resourceScope: string;
  approvalId: string;
  stepUpRef: string;
  expiresAt: string;
}>;

async function requestExport(
  principal: VerifiedPrincipal,
  intent: ExportIntent
): Promise<{jobId: string}> {
  const scope = await projects.resolveScope(
    principal.tenantId,
    intent.projectId
  );
  if (!scope) throw new NotFoundError();

  const decision = await exportPolicy.requireAuthorized({
    principal,
    action: "document.export-bulk",
    scope,
    format: intent.format,
    destinationId: intent.destinationId,
    fields: intent.fieldSet
  });

  // Backend tự lấy approval + step-up từ authority, không tin
  // request body mang approved=true hay mfaPassed=true.
  const evidence: AuthorizationEvidence =
    await exportAuthorization.requireBoundEvidence({
      principal,
      intent,
      scope,
      policyDecision: decision
    });

  // Atomic idempotency claim, quota reservation, durable job/outbox.
  const job = await exportAdmission.reserveAndEnqueue({
    principal,
    intent,
    evidence,
    scope
  });
  return { jobId: job.id };
}
```

**Đây là pseudocode**, các services/interfaces cần triển khai, response schema/exception handling, authorization runtime validation và transaction semantics thực. Một `AuthorizationEvidence` TypeScript object có thể bị kẻ tấn công tạo nếu runtime/authority không xác minh nguồn của nó.

### 15.2. Bỏ logic security ra khỏi mỗi UI nhưng không bỏ khỏi domain

Tốt:

```text
Web UI / Mobile / CLI
  → use case API with verified context
  → centralized domain authorization + business invariants
  → execution worker grants/resource protection
```

Không tốt:

```text
Web UI: checks role, MFA, approval
Mobile: checks role only
CLI: no checks
Worker: trusts message
DB: universal admin credential
```

### 15.3. Template và secure-by-default APIs

Hỗ trợ developer bằng:

- Route templates đã có AuthN/PEP instrumentation.
- Strong types/constructors cho `VerifiedPrincipal`, `AuthorizedResource`, `ApprovedCommand`.
- Policy-as-code có review/tests/version.
- DB/IAM roles quyền thấp theo workload.
- Lint/CI rules phát hiện direct DB access từ unauthorized components.
- Security negative test fixtures và integration test harness.
- Approved exception flow thay việc đặt `DISABLE_SECURITY=true`.

**Không tin compile-time types như bằng chứng runtime**: token, headers, job messages và database rows vẫn phải được validate.

### 15.4. Runtime policy versioning và drift

Khi policy thay đổi, phải xác định node/worker nào dùng phiên bản nào và log `policyVersion`. Một canary trên một region không được lặng lẽ mở quyền nhạy cảm so với production; thay đổi cần review, rollback policy an toàn và negative tests.

## 16. Data boundary là lớp bảo vệ cuối, không chỉ tin service

### 16.1. Ít quyền ở database và object storage

Nếu export worker có quyền đọc `*` trên mọi table/bucket, một lỗi tại PEP có thể lộ dữ liệu nhiều tenant. Defense in depth:

- Workload IAM chỉ được đọc prefix/object/table cần cho nhiệm vụ.
- Data API kiểm tenant/action/resource và job grants.
- Query scope luôn bị giới hạn, không chỉ client-side filters.
- Object output riêng tenant/project với signed links scoped và có TTL.
- Không cấp DB owner/root credentials cho workers.

### 16.2. Row-level security và ứng dụng

Database có thể hỗ trợ RLS hoặc views giới hạn tenant, nhưng hiệu quả phụ thuộc **DB roles, session variables có đáng tin, table owner/bypass policies và cách query được thực hiện**. RLS không tự thay AuthN/PEP/approval; nó giảm blast radius khi service code sai.

### 16.3. Một ví dụ SQL ràng buộc tenant

```sql
SELECT document_id, title, classification
FROM documents
WHERE project_id = :verified_project_id
  AND tenant_id = :verified_tenant_id
  AND state = 'ACTIVE'
ORDER BY document_id
LIMIT :bounded_limit;
```

Đây là **minh họa query scope** chứ không phải toàn bộ resource authorization. Một document cùng tenant vẫn có thể có ACL hạn chế hoặc đã bị revoke share; permission policy phải bao gồm những điều kiện đó.

### 16.4. Chặn bypass qua object URL

Frontend có thể require approval trước download, nhưng một signed URL có TTL 30 ngày được copy sang chat có thể được dùng không qua UI. Cần xem semantics:

- Nếu URL là **bearer capability**, người giữ URL có thể truy cập theo phạm vi/TTL.
- Scope và thời hạn URL phải phù hợp data classification và revoke requirements.
- Nếu cần thu hồi ngay, có thể dùng gateway kiểm quyền trên mỗi download hoặc revoke mechanism phù hợp.
- Ghi access outcome theo privacy policy; **không log nguyên signed URL**.

Không có một signed-link TTL phù hợp mọi hệ thống; cần chọn theo risk model.

## 17. Quy trình xóa/chi trả/cấp quyền: thao tác không thể hoàn tác cần guardrail khác

### 17.1. Preview impact trước commit

Với hành động xóa nhiều tài liệu hoặc cấp `export-admin`, UI nên hiển thị:

- Chính xác tenant/project/role/recipient.
- Số lượng tài nguyên bị ảnh hưởng (khi có bằng chứng).
- Hậu quả, khả năng rollback/undo thực tế.
- Yêu cầu phê duyệt/step-up/SoD.
- Mã/tên ý định để user xác nhận **đúng hành động**.

Không dùng modal “Are you sure?” xuất hiện ở mọi click khiến người dùng quen bấm OK. Confirmation nên gắn với **mức rủi ro** và những field quan trọng của command.

### 17.2. Confirm intent, không chỉ confirm text

Một form có `name="project A"` nhưng backend nhận ID khác do race hoặc attacker sửa request. Khi confirm cần bind **canonical action/resource ID/payload digest**, không lấy label trong UI làm nguồn kiểm chứng.

### 17.3. Undo không đồng nghĩa rollback an toàn

Một record đã xóa có thể khôi phục từ backup, nhưng email gửi cho bên thứ ba hoặc provider transfer có thể không đảo ngược tự động. Thiết kế phải phân biệt **reversible local state**, **compensating action** và **irreversible external effect**; mọi compensation nhạy cảm vẫn cần authorization và audit riêng.

### 17.4. Destructive approvals phải có scope

Một approval xóa `10 test records` không được chuyển thành xóa cả production project bằng cách sửa query filter sau duyệt. Dùng immutable intent/expected version/maximum impact và conditional execution.

### 17.5. Safety interlock hữu ích nhưng không thay backend

Với tác vụ rủi ro cao, UI có thể yêu cầu nhập lại tên project, step-up hoặc tách người phê duyệt. Nhưng **người dùng có thể gọi API trực tiếp**, vì thế backend vẫn kiểm toàn bộ policy và command binding.

## 18. Hành vi khi lỗi: fail securely thay vì “tạm bỏ control”

### 18.1. Một ma trận xử lý sự cố

| Điều kiện | Hành vi nên được policy hóa | Anti-pattern |
| --- | --- | --- |
| **PDP không trả lời** | Deny/defer nhạy cảm; emergency path riêng nếu có | `catch { allow }` |
| **Approval Service lỗi** | Không nhận `approved` do client khai; giữ PENDING | Tắt approval toàn cục |
| **MFA provider lỗi** | Chuyển sang recovery đã duyệt hoặc giữ pending | Bỏ step-up cho mọi người |
| **Audit sink lỗi** | Với mandatory audit: durable outbox/receipt hoặc dừng theo policy | “Log lỗi rồi cứ làm” |
| **Quota/capacity store lỗi** | Không nhận heavy job ngoài fallback bounded | Unlimited admission |
| **Role/membership cache stale** | Revalidate theo risk tier, fail-safe cho quyền nhạy cảm | Chấp nhận grant vô thời hạn |
| **Worker bị restart** | Resume job đúng grant/state, idempotency | Tạo job mới không kiểm |
| **Client mất kết nối** | Cho xem status theo command ID | “Retry” sinh nhiều effect |
| **Object storage chậm** | Timeout/cancellation, reconcile status | Cấp link output chưa tồn tại |
| **Admin thiếu quyền trong incident** | Break-glass JIT có phạm vi | Dùng root credentials chia sẻ |
| **Automation thiếu owner** | Suspend/reassign với approval | Tự gán super-admin cho bot |
| **Policy rollout lỗi** | Rollback về bản đã duyệt, có audit | Bỏ mọi rule để unblock |

### 18.2. “Giữ dịch vụ sống” không có nghĩa trả ALLOW

Một thao tác xem public status có thể có graceful fallback đã được thiết kế, nhưng lệnh chuyển tiền/xóa key/cấp privileged role **không được tự ALLOW** khi không xác minh được quyền. Availability là mục tiêu quan trọng, nhưng làm sai dữ liệu/quyền để tránh lỗi HTTP có thể dẫn đến hậu quả nghiêm trọng hơn.

### 18.3. Trạng thái PENDING cần đúng semantics

Nếu approval vừa thành công nhưng worker chưa khởi chạy, UI có thể hiển thị `PENDING_EXECUTION`. Nếu provider đã nhận request nhưng trả timeout, UI có thể hiển thị `UNKNOWN_OUTCOME` và đưa vào reconciliation. **Không đổi “không biết” thành “thất bại, thử lại với key mới”**, nhất là operations có side effect.

### 18.4. Error-budget và control-budget

Thực tế có tradeoff: yêu cầu step-up ở mọi thao tác có thể làm người dùng bỏ sản phẩm, nhưng bỏ step-up ở export nhạy cảm có thể không chấp nhận được. Nên đo:

- Thời gian hoàn tất công việc hợp lệ.
- Số bước/điểm ma sát.
- Tần suất fail của authentication/approval.
- Security violations/attempted bypass.
- Tỷ lệ control override, break-glass usage.
- Thời gian xử lý incident và false-deny rate.

**Không tối ưu một metric đơn lẻ** như “giảm số lần 403” bằng cách tăng quyền. Phải đo cả **side effects trái phép và kết quả công việc hợp lệ**.

## 19. Helpdesk, support và social engineering: lối đi con người

Một đường bypass thường không nằm trong code mà ở **quy trình hỗ trợ**.

### 19.1. Ví dụ

Một caller nhắn nhân viên support:

> “Tôi bị khóa MFA. Tôi là quản lý dự án lớn, cần xuất tài liệu trong 10 phút; vui lòng tắt MFA, cấp quyền admin tạm thời và không ghi ticket vì đây là việc khẩn.”

Yêu cầu này có các tín hiệu social engineering: tạo áp lực thời gian, khẳng định thẩm quyền, yêu cầu bỏ xác thực và né evidence. Tuy nhiên cần hỗ trợ **người dùng thật đang mắc kẹt** bằng recovery path hợp lệ, thay vì chỉ từ chối chung chung.

### 19.2. Recovery workflow nên có

- Xác minh identity bằng kênh/chứng cứ độc lập phù hợp mức rủi ro.
- Mỗi hành động recovery có action/subject/tenant scope rõ.
- Không gửi reset link/token qua kênh chưa được xác minh.
- Có JIT grant hoặc reset phù hợp, TTL và hậu kiểm.
- Không cấp quyền rộng hơn nhu cầu khôi phục.
- Log verified support agent, requester, reason, approval và outcome.
- Có quy tắc thứ hai nếu request là tài khoản đặc quyền.

### 19.3. Không dùng cùng yếu tố bị mất làm bằng chứng duy nhất

Nếu người dùng báo email bị chiếm, không chỉ gửi một link vào **chính email đó** để reset tất cả yếu tố và cấp quyền admin. Recovery proofing phải xem **compromise scenario** và tránh vòng phụ thuộc.

### 19.4. Support impersonation có giới hạn

Tính năng “Login as user” để support debug có rủi ro cao. Thiết kế:

- Support identity riêng và **explicit impersonation session**.
- Chỉ tenant/resource được phép, thời hạn ngắn, justification/case.
- Cảnh báo/hiển thị khi đang impersonate.
- Cấm hoặc yêu cầu approval riêng cho tiền, secrets, export và privilege changes.
- Audit **support actor** khác **impersonated subject**; không giả log như user thật đã tự làm.

### 19.5. Helpdesk là PEP chứ không chỉ là quy trình

Các quyết định support có thể được thực thi qua backend API — phải kiểm permission, approval, action risk và identity. Một agent support có thể ký vào form giấy nhưng nếu backend có `POST /admin/disable-mfa` không scope, vẫn bị bypass.

## 20. CI/CD và developer workflow: security gates không phải checkbox

### 20.1. Bypass trong đường triển khai

Một pipeline yêu cầu:

```text
pull request → code review → tests → dependency scan
             → security policy checks → deploy approval → production
```

Nhưng một maintainer có quyền push trực tiếp nhánh production hoặc dùng manual deployment token có quyền cao. Khi đó kiểm soát chỉ áp dụng cho **một đường deploy**, không áp dụng cho mọi đường thay đổi hệ thống.

### 20.2. Bảo vệ ở production deployment boundary

- Branch protection/review requirements theo repository risk.
- CI/CD identities với quyền triển khai hạn chế theo environment.
- Artifact provenance, build/test attestations khi có cơ chế hỗ trợ.
- Deployment API kiểm **signed/verified release metadata** hoặc trust policy phù hợp.
- SoD/JIT cho production permission và emergency deploy.
- Audit control-plane deployments và thay đổi policy/secret.
- Không lưu long-lived admin tokens trong worker generic.

Một screenshot “tests passed” không là bằng chứng artifact thật đã qua gates nếu pipeline có thể bị giả hoặc override.

### 20.3. “Hotfix khẩn cấp” phải có lộ trình

Trong outage, team có thể cần deploy patch trước full testing. Nếu policy cho phép, thiết kế **emergency deployment workflow**: reviewer/incident ID, bounded permissions, tập kiểm tối thiểu không thể bỏ, audit, rollback plan và retrospective. Không sửa production trực tiếp dưới quyền root chỉ vì pipeline chậm.

### 20.4. Security test mặc định phải dễ chạy

Nếu tests tốn hàng giờ và không hỗ trợ local/staging feedback, developer dễ disable. Có thể phân tầng:

1. Fast tests ở pre-commit/PR.
2. Integration/resource-authorization tests ở CI.
3. Policy/evidence checks trước deploy.
4. Periodic security/chaos tests ở sandbox.

Nhưng chia tầng **không được bỏ những checks bắt buộc trước khi production commit**. Định nghĩa gating policy theo loại thay đổi và nguy cơ.

### 20.5. Lint/comment không thay enforcement

Thêm comment “always check auth” không đủ. Cần test hoặc static control phát hiện đường code gọi sensitive repository/provider mà không đi qua đúng use-case/PEP; và resource service vẫn enforce khi một API mới xuất hiện.

## 21. Shared accounts, delegation và “mượn quyền”

### 21.1. Vì sao shared account gây hại?

Một tài khoản `team-admin` có password chung làm:

- Không truy ra được **ai** thực hiện thao tác.
- Khó thu hồi người rời team mà không đổi credential chung.
- MFA và session bị chia sẻ/né.
- Đặc quyền lan rộng qua nhiều người/tool.
- Incident response khó xác định phạm vi token bị lộ.

### 21.2. Đường thay thế có kiểm soát

- Named user identities và group-based roles đủ chi tiết.
- JIT elevation có TTL cho quyền quản trị.
- Delegated access cho người thay ca, có principal và scope cụ thể.
- Workload/service identities cho automation, không dùng tài khoản con người.
- Step-up/approval cho operations nhạy cảm.
- Break-glass được quản lý riêng cho trường hợp khẩn cấp.

### 21.3. Cho phép “làm hộ” nhưng không giả chữ ký

Một assistant được ủy quyền gửi hợp đồng thay manager cần log:

```text
initiator = assistant-18
onBehalfOf = manager-3
delegationGrant = delegation-901
action = contract.send
resource = contract-87
```

Không ghi `actor=manager-3` như manager tự gửi nếu thực tế assistant là người thao tác. **Accountability đòi phân biệt principal thực hiện và người được đại diện**, cùng bằng chứng delegation.

### 21.4. Delegation không vô thời hạn

Grant phải bind tenant, resource/action, thời hạn, điều kiện revoke và có thể giới hạn việc **delegate tiếp**. Nếu grant bị dùng vào một mục đích khác, server phải từ chối dù “người được ủy quyền” là nhân viên hợp lệ.

## 22. Thiết kế risk-based workflow mà không tạo chính sách mơ hồ

### 22.1. Phân loại theo rủi ro thực tế

| Hành động | Ví dụ control | Yếu tố cần cân nhắc |
| --- | --- | --- |
| Đọc public knowledge | AuthN có thể không cần | Không lộ internal metadata |
| Đọc document thuộc quyền | Session AuthN + resource PEP | Revoke/ACL/tenant |
| Share một document nội bộ | AuthN + ACL + explicit recipient | Scope/TTL, data classification |
| Export vài records ít nhạy cảm | PEP + bounded quota | Approval có thể không cần theo policy |
| Export bulk sensitive dataset | Step-up + SoD/approval + DLP/egress | Destination, volume, retention |
| Đổi role tenant admin | JIT/step-up + SoD + audit | Self-approval, privilege escalation |
| Xóa encryption key | Multi-party approval, recovery safeguards | Irreversibility, blast radius |
| Emergency production recovery | Break-glass limited + independent audit | Availability, trust, expiry |

**Đây là ma trận minh họa, không phải chính sách mặc định áp dụng mọi tổ chức.** Threshold, assurance và controls phải dựa vào threat model, dữ liệu, SLO và nghĩa vụ cụ thể.

### 22.2. Policy phải deterministic và testable

```text
Policy decision = f(
  verified principal,
  requested action,
  verified resource,
  classification,
  purpose/approval grant,
  verified session assurance,
  environment and state
)
```

Nếu “manager cảm thấy ổn” là điều kiện duy nhất, rất khó kiểm test SoD/consistency. Người phê duyệt vẫn có quyền đánh giá, nhưng backend cần **quyền phê duyệt, scope và trạng thái** có quy tắc rõ.

### 22.3. Risk score không phải bằng chứng đầy đủ

Một score dựa IP/device/location có thể hữu ích nhưng dễ sai, ảnh hưởng nhóm người dùng hợp lệ hoặc phản ánh dữ liệu thiếu chính xác. Không dùng tín hiệu thiếu tin cậy để **cấp quyền vượt explicit DENY**. Các rule về risk step-up cần có phương án hỗ trợ accessibility, appeal, audit và quality monitoring.

### 22.4. “Adaptive” không có nghĩa bỏ giải thích

Một security control có thể yêu cầu step-up khi export > ngưỡng, nhưng người dùng cần hiểu **trạng thái yêu cầu và cách hoàn tất**. Reason codes nên an toàn về thông tin, action-specific và có đường hỗ trợ.

## 23. Chống “control theater”: kiểm soát chỉ để trông an toàn

### 23.1. Các dấu hiệu

- Dashboard có badge “Approved”, nhưng approval chỉ là checkbox do user chọn.
- UI ẩn nút “Delete”, nhưng backend vẫn trả `204` cho caller thiếu quyền.
- CI hiển thị “Secure build”, nhưng artifacts có thể deploy trực tiếp.
- Password rotation policy có nhưng service tokens sống vô hạn.
- Warning “Sensitive export” hiện mỗi lần, không kiểm destination.
- Audit có dòng `DENY` nhưng code vẫn gọi provider.
- Admin có thể tắt log rồi xóa quyền mà không có control-plane audit.
- MFA áp dụng lúc login nhưng privileged token có thể được reuse sau revoke.

### 23.2. Bằng chứng phải là side-effect check

Một security review không chỉ hỏi “có nút MFA/approval?” mà phải thực hiện negative test:

```text
Given viewer without export permission,
when POST /export is called through any entry point,
then:
  HTTP/queue outcome is rejected,
  no export job is created,
  no data read/object generated,
  no provider called,
  audit records the real decision/enforcement.
```

### 23.3. Chống “security fatigue” của người review

Checklist quá dài nhưng không gắn trực tiếp với threat model có thể trở thành ritual. Ưu tiên những test chứng minh **invariant quan trọng nhất**, tự động hóa test thường xuyên, và yêu cầu reviewer ghi **điều đã kiểm, bằng chứng, ngoại lệ và rủi ro còn lại**.

### 23.4. Không lấy số bước làm KPI bảo mật

Một workflow năm phê duyệt nhưng cùng một account có thể tự bấm cả năm lần không mạnh bằng một approval độc lập, scoped grant và backend enforcement đúng. Đo **outcome, coverage và bypass resistance**, không chỉ số lớp modal.

## 24. Observability: đo cả bypass lẫn ma sát hợp lệ

Một workflow mới giảm số bước có thể cải thiện trải nghiệm nhưng cũng tạo lỗ hổng nếu dựa trên một shortcut không được kiểm. Ngược lại, một workflow an toàn tuyệt đối về mặt cấu hình nhưng không ai dùng có thể dẫn tới **shadow workflows**.

### 24.1. Metrics hai chiều

| Nhóm | Tín hiệu | Điều cần kiểm chứng |
| --- | --- | --- |
| **Security enforcement** | Tỷ lệ DENY theo action/resource class | Kiểm soát có ngăn đúng đường trái phép? |
| **Bypass coverage** | Business effects thiếu PEP/approval evidence | Có đường thực thi ngoài control? |
| **Override** | Break-glass activation/expired grants | Khẩn cấp có bị dùng như đường thường? |
| **Approval quality** | Self-approval, approve nhanh bất thường | SoD và fatigue có vấn đề? |
| **MFA quality** | Rejected prompts, repeated challenges, recovery | Có prompt bombing hoặc frustration? |
| **Usability** | Task completion rate/time | Người hợp lệ hoàn thành được công việc? |
| **False denial** | Legitimate requests bị chặn nhầm | Policy/permission UX quá cứng? |
| **Workflow abandonment** | Những điểm user thoát luồng | Có steps gây workaround? |
| **Support burden** | Permission tickets, shared-account requests | Role model và error UX phù hợp? |
| **Control failures** | PDP/approval/audit outages | Có fail-secure và recovery path không? |
| **Data safety** | Export count, size, destination, DLP outcomes | Rights và impact có đúng policy? |
| **Latency** | Approval age, break-glass time-to-restore | Luồng chính có đáp ứng nhu cầu? |

Không tự kết luận một user cố tấn công chỉ vì bỏ dở MFA, nhận nhiều DENY hoặc dùng CLI. Những dấu hiệu cần **ngữ cảnh, nguồn đáng tin và phân tích không kỳ thị**.

### 24.2. Một event authorization có cấu trúc

```json
{
  "eventType": "workflow.authorization.enforced",
  "eventId": "evt-901",
  "requestId": "req-901",
  "commandId": "cmd-817",
  "actor": "verified-user-17",
  "executor": "export-service-prod",
  "tenant": "tenant-A",
  "action": "document.export-bulk",
  "resourceScope": "project-39",
  "policyVersion": "export-policy-12",
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "APPROVAL_MISSING",
  "entryPoint": "REST_API",
  "workflowState": "REQUESTED",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

Event là **minh họa**, các references phải từ verified context; không log raw tokens, raw documents, full policy rules hay signed URLs. Audit event không tự ngăn bypass; nó giúp kiểm chứng PEP khi kết hợp side-effect evidence.

### 24.3. Correlate với business effect

Một control bypass nguy hiểm có thể được tìm qua invariant:

```text
for every committed privileged effect E:
  exists matching verified principal/actor,
         approved policy decision,
         valid grant/approval reference,
         PEP enforcement event,
         side-effect outcome evidence
  within allowed consistency/correlation window
```

**Đây là tiêu chí kiểm chứng**, không phải công thức SQL đơn giản vì asynchronous delivery và clock skew. Phải phân biệt **pending audit** với **missing decision** và đặt reconciliation window có căn cứ.

### 24.4. Đừng tạo lỗ hổng mới trong metrics

Không dùng raw user IDs, email, request IDs hay document IDs làm metric labels có cardinality vô hạn. Log truy cứu actor/resource ở audit store được phân quyền; metrics dùng operation, result, reason family, environment/tier hữu hạn.

### 24.5. Phát hiện người dùng đang tìm workaround

Một team thường xuyên yêu cầu `support impersonation` cho cùng một tác vụ hoặc nhiều người copy/paste CSV thủ công có thể cho thấy workflow chính không phù hợp. Cần **kênh feedback riêng tư, nghiên cứu UX với sự đồng ý, ticket analytics và review permission patterns**. Không dựa vào giám sát quá mức mọi hành động của nhân viên chỉ để tìm workaround.

## 25. Threat-driven usability testing và accessibility

### 25.1. Test với công việc thật, không chỉ demo lý tưởng

Một usability session nên cho người tham gia **nhiệm vụ hợp lệ cụ thể**, ví dụ:

- Gửi tài liệu cho đồng nghiệp đúng tenant.
- Yêu cầu quyền xem tài liệu đã bị revoke.
- Xuất 500 records với approver offline.
- Khôi phục MFA khi mất thiết bị.
- Hủy export job khi người dùng đổi ý.
- Chạy emergency recovery khi trung tâm policy unavailable.

Đo **task success, thời gian, bước lỗi, confusion, recovery time, mức hiểu biết về phạm vi quyền**, không chỉ hỏi “bạn có thích giao diện?”.

### 25.2. Tách usability test và security test

Một người không thể vượt UI khi làm theo đúng hướng dẫn **không chứng minh API an toàn**. Song song:

- **Usability test:** người dùng hợp lệ thực hiện công việc an toàn có dễ không?
- **Security negative test:** đối thủ/caller được xác thực nhưng thiếu quyền có thể bypass qua API/CLI/queue không?
- **Accessibility test:** người khuyết tật hoặc thiết bị hạn chế có cách hoàn thành MFA/approval an toàn?
- **Failure-mode test:** PDP/approval/audit lỗi có làm hệ thống fail-open hoặc người dùng mắc kẹt vô hạn?

### 25.3. Confirmation messages có ngữ cảnh

Nội dung tốt hơn:

> “Bạn sắp xuất 2.850 tài liệu nội bộ của dự án X sang kho lưu trữ được duyệt Y. Yêu cầu cần người quản lý khác phê duyệt. Link sẽ có thời hạn theo chính sách.”

Nội dung kém:

> “Cảnh báo: thao tác nguy hiểm. Bấm OK để tiếp tục.”

Thông điệp tốt phản ánh **action và impact**. Nhưng các con số/owner phải đến từ server-side preview có scope, có thể thay đổi trước commit; backend vẫn phải xác nhận lại.

### 25.4. Không phơi bày dữ liệu khi giúp người dùng sửa lỗi

Một màn hình `Access denied to secret-salary-2026.xlsx owned by executive-team` có thể tiết lộ dữ liệu. Đối với resource ngoài quyền, dùng ngôn ngữ bảo vệ existence và một kênh yêu cầu quyền phù hợp.

### 25.5. Cognitive load và hành động lặp

Nếu user phải xác nhận MFA/approval cho 100 đối tượng riêng lẻ, họ có thể dùng automation không được kiểm soát. Có thể cung cấp **batch operation có scope giới hạn, preview tổng impact, một approval ràng buộc danh sách chính xác và backend per-resource validation**. Gom bước **không đồng nghĩa gom quyền vô hạn**.

### 25.6. Đo tác động không công bằng

Risk scoring, device policies hay MFA choices có thể gây tỷ lệ thất bại cao ở nhóm thiết bị/môi trường khác nhau. Thiết kế nên có **recovery/appeal**, kiểm false-deny và privacy, tránh nới quyền bằng cách bỏ tất cả checks.

## 26. Giao diện thiết kế cho hành động nhạy cảm

### 26.1. Chỉ hiển thị lựa chọn hợp lệ, nhưng không coi đó là security boundary

Trong UI, ẩn/bất hoạt thao tác user không có quyền giúp tránh thao tác nhầm. Tuy nhiên:

```text
UI: affordance / feedback / safe defaults
API: authenticated function/resource enforcement
Worker: execution-time grant enforcement
Data layer: tenant and workload isolation
```

### 26.2. Một wizard export gợi ý

```mermaid
flowchart TD
    S["1. Chọn project và trường dữ liệu"]
    PRE["2. Server preview + classification"]
    R{"Rủi ro/impact<br/>theo policy?"}
    B["3a. Low-risk bounded export"]
    A["3b. Request scoped approval"]
    MFA["4. Step-up nếu được yêu cầu"]
    CONF["5. Xác nhận canonical intent"]
    API["6. API/PEP kiểm lại toàn bộ"]
    J["7. Job bền vững + worker grant"]
    STATUS["8. Trạng thái / hủy / tải có quyền"]
    D["DENY hoặc hướng xin quyền đúng scope"]

    S --> PRE
    PRE --> R
    R -->|"Policy allows bounded flow"| B
    R -->|"Approval required"| A
    R -->|"Not authorized"| D
    A --> MFA
    B --> CONF
    MFA --> CONF
    CONF --> API
    API -->|"Validated"| J
    API -->|"Denied/stale"| D
    J --> STATUS
```

### 26.3. Preview có thể không còn đúng

Nếu preview cho biết 200 tài liệu nhưng trước commit được thêm 500 tài liệu, quyết định dựa trên số lượng cũ có thể không phù hợp. Dùng **snapshot resource list/consistent query version**, budget upper bound hoặc re-evaluate scope tại execution.

### 26.4. Không dụ người dùng tự tăng quyền

UI không nên mặc định đề xuất “Grant yourself admin” để hoàn tất một việc. Một access-request UX tốt tìm **quyền nhỏ nhất** hoặc luồng được hỗ trợ, cho biết TTL và ai phê duyệt.

### 26.5. Trạng thái thực thay thông báo đẹp

Nếu approval còn PENDING hoặc worker chưa xử lý, UI phải phản ánh đúng. Một nút bị disable sau submit giúp chống double-click ở client, nhưng **server vẫn cần idempotency/durable job identity** khi client retry hoặc đổi tab.

## 27. Exception lifecycle: ghi nhận, theo dõi, tự kết thúc

### 27.1. Điều kiện cấp ngoại lệ

Ngoại lệ không nên là permission mới toàn hệ thống mà là record có:

```json
{
  "exceptionId": "exc-2026-193",
  "requesterId": "verified-user-17",
  "approverId": "verified-security-owner-6",
  "businessPurpose": "approved-recovery-case",
  "incidentRef": "incident-901",
  "action": "document.export-bulk",
  "tenantId": "tenant-A",
  "scope": {"projectId": "project-39", "maxDocuments": 3000},
  "environment": "production",
  "issuedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T05:00:00Z",
  "status": "ACTIVE",
  "reviewRequired": true
}
```

Đây là record giải thích **dữ liệu cần có**, không phải credential. Backend phải kiểm nó do authority tạo, chưa revoke, có hiệu lực trong scope và đủ điều kiện SoD.

### 27.2. Renewal không im lặng

Một exception 1 giờ không nên tự gia hạn mỗi giờ mãi mãi bằng cron. Khi hết hạn, phải:

- Thu hồi capability/role/worker grant.
- Xem xét outstanding jobs và revoke-in-flight semantics.
- Gửi review/renewal workflow nếu còn nhu cầu.
- Ghi nhận số lần sử dụng, actions và actual outcomes.
- Kiểm tra người đề xuất renewal có phải owner hợp lệ.

### 27.3. Điều tra các ngoại lệ “tạm thời” tồn tại nhiều tháng

Điều này thường cho thấy workflow chính chưa giải quyết nhu cầu. Thay vì gia hạn vô hạn, nên xem xét điều chỉnh **role model, approved automation, incident tooling hoặc SLA của approvals**.

### 27.4. Exception không vượt mọi hard limit

Nếu export phải tuân theo data residency, privacy policy, cryptographic trust boundary hoặc safety invariant không được phép bỏ, emergency mode không tự tắt các giới hạn đó. Định nghĩa **non-overridable controls** và thứ tự ưu tiên policy.

### 27.5. Separation of duties khi đóng ngoại lệ

Người được cấp emergency access không nên tự xóa audit/traces hoặc xác nhận review của chính mình nếu policy cấm. Người phê duyệt ngoại lệ và reviewer hậu kiểm có thể cần tách nhau.

## 28. Governance: bảo vệ sự thay đổi của chính control

Một policy đúng hôm nay có thể bị vô hiệu hóa ngày mai bởi feature flag, config hoặc IAM grant. Do đó review phải bao gồm **đường thay đổi control**.

### 28.1. Ai có thể đổi enforcement?

| Thành phần | Thay đổi nguy hiểm | Cách bảo vệ |
| --- | --- | --- |
| Frontend flags | Hiển thị/hide step-up | Backend không tin frontend flags |
| Backend config | `DISABLE_AUTHZ=true` | Validated config, default deny, change control |
| PDP policy bundle | Thay DENY thành PERMIT | Versioned policy review, tests, signatures/provenance |
| Approval rules | Cho self-approval | SoD and policy tests |
| IAM roles | Cấp worker quyền tất cả tenants | Least privilege, JIT, audit |
| Queue ACL | Mở publish cho untrusted producer | Verified workload identity & consumer validation |
| DB schema/RLS | Tắt tenant restriction | Migration approvals, runtime checks |
| Audit sink/retention | Tắt recording hoặc xóa evidence | Independent control-plane audit, SoD |
| Break-glass policy | Mở quyền vô thời hạn | Non-overridable limits, TTL, independent review |

### 28.2. Policy changes là sensitive actions

Thay policy cho phép export bulk không nên do cùng người **tự đề xuất, tự phê duyệt, tự triển khai và tự xóa audit**. Có thể tách roles hoặc yêu cầu additional approval theo quy mô thay đổi.

### 28.3. Policy-as-code không miễn threat modeling

Một file YAML trong Git có reviewer không đảm bảo runtime dùng đúng file đó. Cần kiểm artifact provenance, deployed policy version, PDP health, drift và đường khôi phục config. Với rule cơ chế mạnh, **test effective permission ở runtime** là bằng chứng quan trọng.

### 28.4. Control owner và review cadence

Mỗi control nên có:

- Owner vận hành và owner chính sách.
- Threat/risk rationale.
- Phạm vi action/resource/entry points.
- Evidence of enforcement và tests.
- Exception process và review cadence.
- Failure semantics và runbook.
- Metrics về bypass attempts, false deny, usability.

Không có owner rõ, ngoại lệ và policy drift dễ tồn tại lâu mà không ai chịu trách nhiệm.

## 29. Kiểm thử chống bypass workflow

**Một kiểm thử “button bị disable khi user thiếu quyền” không đủ**. Phải kiểm rằng request qua mọi entry point thực sự không có side effect khi control chưa đạt.

### 29.1. Ma trận negative tests

| STT | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 1 | Viewer gọi trực tiếp API bị UI ẩn | PEP DENY, không tạo effect |
| 2 | User dùng mobile app cũ với action bị revoke | Backend chặn, không tin UI version |
| 3 | User tự gửi `approved=true` | Backend chỉ kiểm authority approval record |
| 4 | User tự gửi `mfaPassed=true` | Không đạt step-up nếu thiếu verified assertion |
| 5 | Caller tự đổi `tenantId` trong URL/body | Resource/tenant PEP chặn |
| 6 | Request approval cho 100 docs rồi export 10.000 | Bound scope/digest conflict, không chạy |
| 7 | Thay destination sau approval | Scope mismatch hoặc re-approval |
| 8 | Dùng approval của tenant A cho tenant B | DENY |
| 9 | Dùng approval hết TTL/revoked | DENY, không tạo job |
| 10 | Dùng approval đã CONSUMED cho lệnh mới | DENY theo single-use semantics |
| 11 | Hai requests đồng thời claim một approval | Atomic claim + domain constraint chặn double effect |
| 12 | Người đề xuất tự phê duyệt khi SoD cấm | DENY dù UI cho chọn tên |
| 13 | Có hai user accounts do cùng actor điều khiển | SoD/risk policy phản ánh threat model, review nếu cần |
| 14 | Người phê duyệt không có delegated approval scope | DENY |
| 15 | Token có role cũ sau khi revoke | Kiểm revocation/version semantics |
| 16 | Policy cache ALLOW không scope actor/tenant | Tests phát hiện, không leak data |
| 17 | Resource đổi owner/state sau preview | Conditional commit/re-evaluate |
| 18 | Step-up của action read dùng cho export-bulk | Purpose/action binding chặn |
| 19 | Step-up dùng session/actor khác | DENY |
| 20 | Caller spam MFA prompts để nạn nhân approve | Rate/detection và anti-fatigue controls |
| 21 | Mất MFA, helpdesk bị yêu cầu tắt MFA trực tiếp | Recovery proofing/approval chặn |
| 22 | Support impersonation truy dữ liệu ngoài case/tenant | Resource scope DENY |
| 23 | Support actor tự log như user bị impersonate | Audit phân biệt actor và subject |
| 24 | User đi qua `/v1/export` cũ | Domain PEP tương đương hoặc route đã disable |
| 25 | GraphQL mutation gọi handler trực tiếp | Domain PEP vẫn hoạt động |
| 26 | Internal gRPC caller có mTLS nhưng sai resource | AuthZ DENY |
| 27 | Queue event giả `isAdmin=true` | Worker xác minh job/grant, không chạy |
| 28 | Job grant hết hạn trước worker execution | DENY/cancel/reapproval theo policy |
| 29 | Worker đổi tenant khi fetch document | Downstream Data API/IAM chặn |
| 30 | Partner webhook giả source | Signature/producer verification chặn |
| 31 | Webhook replay nhiều lần | Dedup/state machine không nhân effects |
| 32 | Client retry với idempotency key mới sau timeout | Domain invariant/quota bảo vệ duplicate trái policy |
| 33 | API nhận cùng key/payload khác | Conflict, không tạo job mới |
| 34 | Request CANCEL job của tenant khác | DENY |
| 35 | User tự gửi `priority=emergency` | Priority do policy quyết định, không trusted |
| 36 | Một người bấm bypass confirm modal | Backend guardrails vẫn thực thi |
| 37 | PDP timeout | Fail-secure, không tự cho ALLOW |
| 38 | Approval Service outage | Không coi requested là approved |
| 39 | Audit sink unavailable trước privileged action | Mandatory audit failure policy hoạt động |
| 40 | Break-glass grant quá TTL | Không còn quyền thực thi |
| 41 | Break-glass resource vượt scope | DENY |
| 42 | Emergency operator tắt logging | Independent control-plane audit/SoD bảo vệ |
| 43 | CI/CD deploy trực tiếp không qua approved gate | Production deployment boundary chặn |
| 44 | CI token có wildcard admin và bị dùng ngoài pipeline | IAM scope/evidence tests phát hiện |
| 45 | Policy v43 cho phép action mà v42 chặn | Rollout audit/drift + negative tests phát hiện |
| 46 | Error handler bắt DENY rồi chạy fallback privileged path | Test side effect chứng minh không xảy ra |
| 47 | Resource access qua signed URL hết hạn/revoked | Storage/gateway policy chặn theo contract |
| 48 | Legacy shared account có thể cấp admin không audit | Identity/approval controls chặn hoặc incident |
| 49 | User request access to non-visible resource | Không lộ owner/group/membership của tài nguyên |
| 50 | User không có quyền vẫn tải báo cáo qua “preview API” | Preview cũng có scope/size/authorization |
| 51 | User bị từ chối nhưng object đã tạo rồi trả lỗi | Test phát hiện side effect trước PEP |
| 52 | Worker crash sau provider effect và retry | Reconciliation/idempotency không nhân effect |
| 53 | Form báo “đã hủy” nhưng job vẫn chạy | Cancellation integration test phát hiện |
| 54 | User tạo 10.000 requests qua nhiều accounts | Global/tenant/operation limits vẫn bảo vệ resource budget |
| 55 | Policy lỗi do missing attribute nhưng log là “ROLE_MISSING” | Observability giữ nguyên fail reason |
| 56 | Log chứa raw Authorization/PII | Schema/secret detection gate từ chối |
| 57 | Audit event `DENY` nhưng DB đã thay đổi | Enforcement violation alert |
| 58 | Người cấp ngoại lệ tự gia hạn vô hạn | Renewal approval/TTL gates chặn |
| 59 | Rule recovery chấp nhận email đã bị chiếm làm bằng chứng duy nhất | Risk-aware recovery test phát hiện |
| 60 | Admin thay quota/policy để tự mở đường bypass | SoD/control-plane audit/test phát hiện |

### 29.2. Positive tests: đường đúng phải dùng được

1. User có đúng `document.read` đọc tài liệu thuộc quyền nhanh chóng, không bị step-up không cần thiết.
2. User thiếu role được hướng dẫn **request access theo scope** mà không lộ resource ngoài quyền.
3. Approval hợp lệ đúng action/resource/TTL được chấp nhận **một lần theo semantics**.
4. Approver từ chối yêu cầu và requester nhìn được trạng thái rõ, không có side effect.
5. User hoàn thành step-up bằng phương thức được duyệt; grant chỉ dùng cho action đã bind.
6. User mất thiết bị có thể khôi phục tài khoản bằng recovery path **được xác thực**, không cần shared account.
7. Export low-risk trong quota hoàn thành với ít friction, vẫn kiểm PEP.
8. Export high-risk có approval/step-up hoàn thành và audit đúng actor/executor/outcome.
9. Mobile và CLI hợp lệ dùng cùng domain permission mà không phải mô phỏng web wizard.
10. Worker retry cùng job không tạo duplicate, có thể truy status/hủy đúng quyền.
11. Break-glass hợp lệ trong incident hoạt động trong TTL, ghi audit và tự thu hồi.
12. SRE khôi phục PDP bằng emergency workflow mà không cần tắt mọi policy vĩnh viễn.
13. Support impersonation đúng case/scope truy được dữ liệu cho phép, log cả support actor và subject.
14. CI/CD hotfix đã duyệt có đường release nhanh nhưng giữ các guardrails thiết yếu.
15. Sau revoke, operation mới bị chặn; operation in-flight xử lý theo policy được định nghĩa rõ.
16. Khi approval queue backlog, requester nhận status/escalation thay vì tự tạo workaround.

### 29.3. Integration test phải kiểm business side effect

```ts
describe("export workflow security", () => {
  it("denies direct API calls without verified approval", async () => {
    const viewer = await fixtureUser("tenant-A", ["document.read"]);
    const beforeJobs = await jobs.countForTenant("tenant-A");
    const beforeOutputs = await outputStore.countForTenant("tenant-A");

    const response = await api.as(viewer).post("/api/exports", {
      tenantId: "tenant-A",
      projectId: "project-39",
      approved: true,
      mfaPassed: true,
      format: "csv",
      destinationId: "approved-tenant-A-archive"
    });

    expect([403, 404, 422]).toContain(response.status);
    expect(await jobs.countForTenant("tenant-A")).toBe(beforeJobs);
    expect(await outputStore.countForTenant("tenant-A"))
      .toBe(beforeOutputs);
    expect(await mockProvider.newExportCount()).toBe(0);
  });

  it("prevents expired grants at worker execution", async () => {
    const actor = await fixtureUser("tenant-A", ["document.export-bulk"]);
    const job = await approvedJobFixture({
      actor,
      grantExpiresInSeconds: 1
    });

    await fakeClock.advanceBySeconds(2);
    await exportWorkerSandbox.consume(job.queueMessage);

    const status = await jobs.read(job.id);
    expect(["DENIED", "CANCELLED", "NEEDS_REAPPROVAL"])
      .toContain(status.securityOutcome);
    expect(await mockProvider.newExportCount()).toBe(0);
  });
});
```

**Đây là pseudocode**: `fixtureUser`, `mockProvider`, `fakeClock` và `exportWorkerSandbox` là interfaces giả định. HTTP code/status phụ thuộc contract thật. Quan trọng nhất là **không tạo job, file, provider call hoặc thay đổi nghiệp vụ trái quyền**, kể cả sau retry và khi gọi thẳng API.

### 29.4. Test concurrent approval consumption

```ts
it("does not reuse one-time approval under concurrent requests", async () => {
  const actor = await fixtureExportAuthorizedUser("tenant-A");
  const approval = await fixtureOneTimeApproval(actor, "project-39");
  const sameIntent = makeExportIntent("project-39", approval.id);

  const [a, b] = await Promise.all([
    api.as(actor).submitExport(sameIntent),
    api.as(actor).submitExport(sameIntent)
  ]);

  expect(await jobs.countByCommandId(sameIntent.commandId)).toBe(1);
  expect(await approvals.consumeCount(approval.id)).toBe(1);
  expect([a.status, b.status].every((s) => [200, 202, 409].includes(s)))
    .toBe(true);
});
```

Test này cần DB/transaction/queue test **thật theo mức nhất quán cần bảo vệ**, không chỉ dùng Map trong một process. Nếu cả hai HTTP response đều là `409` nhưng worker đã thực hiện hai exports thì test vẫn phải FAIL.

### 29.5. Fault injection points

```text
T1: Sau UI preflight, trước final request
T2: Sau approval APPROVED, trước step-up
T3: Sau step-up, trước API authorization
T4: Sau authorization ALLOW, trước DB commit
T5: Giữa conditional approval CONSUMED và job insert
T6: Sau business + audit outbox commit, trước HTTP response
T7: Sau worker nhận job, trước execution-time PEP
T8: Sau grant revoke/expiry, trước storage read
T9: Sau external provider effect, trước persist outcome
T10: Khi PDP/approval/audit services unavailable
T11: Khi emergency grant hết hạn trong long-running job
T12: Khi policy v42/v43 cùng tồn tại trong rollout
T13: Khi frontend/mobile còn phiên bản cũ
T14: Khi two API instances nhận cùng một approval/command
```

Không phải mọi mốc đều có cùng lỗi/response. Mục tiêu là **bất biến business security vẫn giữ** và hệ thống biết khi nào phải reconcile thay vì tự thực hiện lại.

### 29.6. Mutation tests và security gates

Trong sandbox được phép, thử bỏ từng lớp:

- Bỏ check `canExport` tại service.
- Đổi `DENY` thành `ALLOW` trong error branch.
- Dùng `req.body.approved` thay authority lookup.
- Bỏ scope/TTL khi đọc approval/grant.
- Cho một account tự approve.
- Bỏ PEP của GraphQL hoặc queue worker.
- Dùng DB role không giới hạn tenant.
- Bỏ kiểm version ở conditional update.
- Tắt log mandatory event cho privileged action.
- Tăng `emergencyGrantTtl` thành không hết hạn.
- Cho CI deploy từ artifact không qua gate được duyệt.
- Bỏ test secret leak trong audit.

**Một mutation liên quan security invariant mà test suite không phát hiện là khoảng trống kiểm chứng.** Không chạy mutation gây side effect production ngoài kế hoạch.

## 30. Khi phát hiện một đường bypass: incident response và sửa nguyên nhân

### 30.1. Đừng sửa mỗi cái nút

Khi phát hiện một endpoint cho export mà không kiểm approval:

1. **Giới hạn nguy cơ**: tắt/scope endpoint theo runbook, revoke affected grants/tokens nếu cần.
2. **Bảo toàn bằng chứng**: access logs, authz decisions, queue events, DB changes, object accesses, policy/deploy history.
3. **Xác định tất cả entry points** gây cùng effect, không chỉ endpoint bị báo.
4. **Đối chiếu side effects**: export objects, downloads, provider calls, role grants, affected tenants.
5. **Thêm PEP tại use-case/data boundary**; bỏ tin client flags.
6. **Chặn đường cũ và internal bypass**; kiểm router aliases, GraphQL, scheduled/CLI.
7. **Thêm negative/integration tests** cho trường hợp cụ thể và tương tự.
8. **Sửa workflow khó dùng** nếu việc bypass bắt nguồn từ friction, approval SLA hoặc thiếu phương án hợp lệ.
9. **Hậu kiểm ngoại lệ/SoD** và review control owners.

### 30.2. Tìm hành vi mà không suy đoán động cơ

Một user dùng curl không tự là attacker; nhiều khách hàng tự động hóa API hợp lệ. Điều quan trọng là **action trong scope hay không**, có side effect ngoài quyền không, và dữ liệu/credentials có bị lộ không. Audit không nên được dùng như bằng chứng kết tội một người chỉ từ số lần DENY.

### 30.3. Khi user hợp lệ gây workaround nguy hiểm

Một team xuất dữ liệu bằng screenshots vì approved export không hỗ trợ nhu cầu thật. Giải pháp toàn diện gồm:

- Chặn lạm dụng thực tế ở ranh giới dữ liệu theo policy.
- Cung cấp **đường export tối thiểu, có quota, authorization và DLP**.
- Cải thiện khả năng xin quyền, status/approval SLA và hỗ trợ.
- Đánh giá tác động workflow trước khi tăng thêm cảnh báo.
- Cung cấp đào tạo giải thích **nguyên nhân của control** và cách dùng phương án hợp lệ.

### 30.4. Metrics sau khắc phục

Theo dõi:

- Business effects không có authorization/approval evidence.
- Tỷ lệ attempts cross-tenant/legacy routes.
- Số override và thời gian tồn tại.
- Thời gian hoàn tất công việc hợp lệ và support tickets.
- Approval turnaround/false denial.
- Hiệu quả negative tests, policy drift và audit coverage.

Đừng đánh giá thành công chỉ vì “không còn alert” — có thể do telemetry bị tắt, hoặc user chuyển sang workaround không được quan sát.

### 30.5. Chống sửa dấu vết trong incident

Business app/worker không nên được quyền xóa audit. Sử dụng security-owned archive/checkpoint/control-plane logs theo risk model. Nếu log không có integrity/completeness guarantees, phải ghi rõ **giới hạn evidence** và tìm nguồn độc lập.

## 31. Migration từ workflow dựa trên UI sang policy-enforced workflow

### 31.1. Khảo sát thực tế trước khi viết lại

**Bước 1 — Inventory công việc.** Liệt kê các chức năng nhạy cảm, actors, permissions, tasks hợp lệ, pain points, hỗ trợ, SLA, recovery và active workarounds. Không chỉ chụp màn hình web.

**Bước 2 — Vẽ data/control flow.** Đi từ user/automation qua API, use case, queue, worker tới data store/provider. Đánh dấu trust boundary, PEP và source của approval/MFA/tenant.

**Bước 3 — Xác định security invariants.** Ghi điều kiện bất biến: không có export chéo tenant; delete chỉ trong resource scope; self-approval bị cấm; grant có TTL; audit mandatory.

**Bước 4 — Review effective permissions.** Kiểm role inheritance, shared accounts, support tooling, CI/CD, job credentials, DB owner và object storage IAM.

**Bước 5 — Xác định legitimate path.** Đưa vào đúng UX: request scoped access, approval rõ, step-up theo rủi ro, deadline/escalation, status, cancellation và safe errors.

### 31.2. Đưa PEP vào đúng ranh giới

**Bước 6 — Shared domain handler.** REST/GraphQL/mobile/CLI gọi use case có verified context; không lấy boolean `approved` hoặc `mfaPassed` từ client.

**Bước 7 — Secure worker execution.** Mọi async job có issuer/scope/grant/expiry/actor/executor rõ; worker re-evaluate hoặc validate delegated grant tại lúc chạy.

**Bước 8 — Data-level defense.** Resource queries/IAM scoped; loại shared superuser credentials khỏi paths không cần; dùng conditional updates/idempotency.

**Bước 9 — Versioned policies.** Policy-as-code, review, tested rollout, observe drift, rollback không fail-open.

**Bước 10 — Audit/reconciliation.** Ghi decision/enforcement/outcome tại điểm có thẩm quyền; reconcile business effects không có control evidence.

### 31.3. Đảm bảo workflow vẫn dùng được

**Bước 11 — Usability/accessibility test.** Đo task completion trong trường hợp bình thường và emergency, check false deny, MFA fatigue và support recovery.

**Bước 12 — Negative/integration tests.** Test direct API calls, legacy endpoints, cross-tenant, queue/Webhook, expired grant, concurrent approvals, dependency failures và data side effects.

**Bước 13 — Pilot rollout.** Đánh giá một số use case/tenant theo phê duyệt, instrument metrics không lộ dữ liệu, theo dõi friction và security violations.

**Bước 14 — Remove old bypass.** Vô hiệu hóa CLI/direct DB/backdoor/legacy routes không qua guardrails; đảm bảo migration tooling có quyền ngắn hạn và audit.

**Bước 15 — Runbook & ownership.** Publish tài liệu hỗ trợ ngắn, escalation, exception reviews, break-glass drills, retention và policy owners.

### 31.4. Không rollback sang workflow mất quyền

Nếu policy rollout gây false DENY, cách sửa có thể là:

- Rollback về **policy/version đã được test**.
- Giữ sensitive actions ở trạng thái pending khi PDP/approval unavailable.
- Cho ngoại lệ hẹp có TTL/approval theo quy trình được duyệt.
- Sửa UX hoặc role model theo phản hồi.

Không bật `AUTHZ_DISABLED=true` trên toàn production cho nhanh, rồi quên gỡ.

### 31.5. Chứng minh việc migration đã hoàn tất

Cần cả:

1. **Phủ hết đường kỹ thuật** gây side effect.
2. **Tests** chứng minh DENY và authority binding.
3. **Evidence** về approvals/break-glass/worker grants và audit.
4. **Usability** chứng minh user hợp lệ vẫn làm được việc.
5. **Operations** có owner/alert/cancel/recovery và policy rollback.

Một số migration cũ vẫn giữ client unsupported; bảo mật phải giữ ở backend, còn compatibility được xử lý qua adapters/phương án hỗ trợ chính thức.

## 32. Bài thực hành: workflow export bị bỏ qua bằng CLI và helpdesk

### 32.1. Hệ thống đầu bài

Một tổ chức cung cấp SaaS quản lý hồ sơ cho các tenant ở nhiều khu vực. Product team đã xây wizard:

```text
Browser
  → Login / MFA
  → Select tenant + project + fields
  → Data classification warning
  → Approval manager
  → Confirm export
  → Report job
  → Signed download URL
```

Hệ thống có các thành phần:

```mermaid
flowchart LR
    USER["User / admin / support"]
    WEB["Web export wizard"]
    REST["REST v2"]
    OLD["REST v1 / CLI"]
    GRAPH["GraphQL"]
    APPROVE["Approval service"]
    QUEUE[("Job queue")]
    WORKER["Export worker"]
    DB[("Tenant data DB")]
    OBJECT["Object storage"]
    AUD[("App logs")]

    USER --> WEB
    WEB --> REST
    USER -. "CLI/partner" .-> OLD
    USER -. "GraphQL" .-> GRAPH
    REST --> APPROVE
    REST --> QUEUE
    OLD --> QUEUE
    GRAPH --> QUEUE
    QUEUE --> WORKER
    WORKER --> DB
    WORKER --> OBJECT
    REST -. "log" .-> AUD
```

Các yếu điểm hiện có:

1. Web wizard chỉ ẩn nút Export cho user không có role.
2. REST v2 nhận `approved` và `mfaPassed` từ body.
3. REST v1 hoạt động với token bất kỳ đã login, không gọi PDP.
4. GraphQL mutation gửi thẳng queue event `export.run`.
5. Queue publish ACL cho nhiều services, worker tin `isAdmin` từ message.
6. Worker dùng DB credential có quyền đọc tất cả tenant.
7. Approval Service không bind approval với destination và số lượng rows.
8. User được cấp `export-admin` 30 ngày để xử lý một ticket 2 giờ.
9. Manager approve 200 requests/ngày; nhiều approvals xảy ra trong vài giây.
10. Push MFA liên tục dù user đã step-up cho cùng action hợp lệ.
11. Người không nhận được push có thể gọi helpdesk yêu cầu tắt MFA.
12. Support có một shared privileged account và chức năng impersonation không audit.
13. Khi Policy Service timeout, `allowOnError=true` được bật tự động.
14. Signed URL có TTL dài và không giới hạn recipient/access theo data classification.
15. Worker có thể bắt đầu sau khi approval đã hết hạn.
16. User có thể replay cùng approval để tạo nhiều report, không có idempotency.
17. Retry khi provider timeout sinh command ID mới.
18. UI báo “đã hủy”, nhưng worker vẫn xử lý tiếp.
19. Security log chỉ ghi `HTTP 200/403`, không có actor, tenant, approval, outcome.
20. CI hotfix có một deployment account bỏ qua PR reviews và policy scans.
21. Admin có thể tắt audit trong cùng console đang cấp quyền.
22. Không ai theo dõi break-glass permissions, một số grant tồn tại nhiều tháng.
23. User hợp lệ than approval chậm, đã tự chụp màn hình và chuyển dữ liệu qua spreadsheet.
24. Một data export ảnh hưởng 10.000 records nhưng màn hình chỉ hiển thị “OK?”.

### 32.2. Nhiệm vụ thiết kế

1. Vẽ **trust-boundary graph** cho mọi đường UI/API/GraphQL/CLI/queue/helpdesk/CI.
2. Liệt kê **ít nhất 15 bypass paths** và phân loại nguồn gốc: human factors, implementation, permissions, availability hoặc governance.
3. Xác định invariant: user không được export ngoài tenant/ACL; chỉ approval đúng intent/resource mới được dùng; worker cần grant còn hiệu lực.
4. Định nghĩa **risk tiers** cho read, share, export-bulk, role grant, delete và emergency maintenance.
5. Thiết kế workflow để một user hợp lệ có thể export báo cáo đúng scope mà không phải xin super-admin.
6. Thiết kế **approval record** bind actor/action/resource/destination/TTL/one-time use và SoD.
7. Thiết kế step-up grant với session/actor/action binding, chống MFA fatigue và recovery an toàn.
8. Đề xuất **request-access/escalation** khi manager vắng mặt và người dùng cần xử lý trong SLA.
9. Thiết kế break-glass JIT có incident/approval/audit/expiry/review, kể cả khi PDP unavailable.
10. Chuyển REST v1, GraphQL và CLI qua **shared domain PEP**; worker execution phải recheck grant.
11. Thiết kế transaction/idempotency cho approval consumption, job creation và provider retry.
12. Bảo vệ DB/object storage bằng workload IAM và resource scope, không chỉ service guard.
13. Thiết kế audit actor/approver/executor/decision/outcome và cách đối chiếu business effects thiếu approval.
14. Đề xuất 12 negative tests, 8 positive tests và ba fault-injection checkpoints.
15. Thiết kế usability study: đo time-to-export, approval latency, false-deny, MFA fatigue và workaround.
16. Viết ADR với phương án “chỉ sửa UI”, “bật strict MFA mọi nơi”, “shared domain controls + risk-based UX + JIT” và giải thích tradeoffs.

### 32.3. Hướng giải kiến trúc

**Luồng được bảo vệ:**

```text
Request (verified actor)
  → resolve server-side project/resource scope
  → function + resource AuthZ
  → derive risk tier, bounded data/egress budget
  → obtain approval if required, bound to canonical intent
  → obtain step-up if required, short-lived and action-bound
  → atomic idempotency + approval claim + durable job/outbox
  → worker verifies workload identity + scoped job grant
  → data API/storage enforce least privilege
  → audit decision, execution, output and download
  → expire link/grant, allow authorized status/cancel/reconciliation
```

**Workflow/UX:** User biết vì sao cần approval và trạng thái; có request access theo project/action, cách đổi phạm vi để giảm rủi ro, kênh escalation có audit và recovery MFA được thiết kế trước. Warnings xuất hiện tại các lựa chọn nhạy cảm, không lặp ở mọi thao tác.

**Human factors:** Manager không cần approve 200 request rủi ro thấp giống nhau nếu policy chấp nhận preapproval hẹp; tuy nhiên export nhạy cảm vẫn cần independent approval khi risk policy yêu cầu. Support không dùng shared account; có impersonation session được audit và bị hạn chế với privilege changes/export.

**Backend:** Client `approved/mfaPassed/isAdmin` không có ý nghĩa authorization. REST/GraphQL/CLI cùng gọi domain use case, worker kiểm grant tại execution, DB/object storage giới hạn tenant/workload. Queue message không tự chứng minh quyền dù topic internal.

**Failure modes:** PDP/approval unavailable không fail-open; emergency recovery có policy riêng. Worker timeout không sinh provider key mới cho cùng intent; kết quả không rõ được reconcile. Cancel signal tới worker/DB/provider nếu contract hỗ trợ.

**Metrics:** Khi sửa, không chỉ giảm số 403; đo **business effects without authorization evidence, override events, approval SLA, false denials, completed legitimate exports, break-glass expiry**, không log raw PII/secrets.

### 32.4. Câu hỏi nâng cao

Nếu legal hold hoặc data residency cấm một bản export ra khu vực khác, liệu emergency admin có được phép override không? Câu trả lời phải do **policy và thẩm quyền thực tế** quyết định, không mặc định “emergency means all permissions”. Có thể có những **hard constraints không thể override** và công cụ xử lý phù hợp khi cần khôi phục trong vùng được phép.

Nếu chính requirement là **không cho phép worker tiếp tục sau khi principal bị revoke**, phải định nghĩa cách dừng job đang chạy, thu hồi signed URLs và reconciliation đối với provider đã nhận bytes. Không thể đảm bảo hoàn tác việc dữ liệu đã được gửi nếu bên nhận đã lưu bản sao.

## 33. Architecture Decision Record (ADR) mẫu

```text
ADR-137: Workflow an toàn không có đường bypass trái phép

Bối cảnh:
- SaaS đa tenant có thao tác export-bulk, role changes, delete,
  support impersonation, CLI/GraphQL, async workers và CI/CD.
- UI đã có MFA/approval nhưng backend còn tin client flags,
  dùng shared privileged credentials và tồn tại legacy API routes.
- Người dùng hợp lệ gặp approval chậm, MFA fatigue, permissions quá
  rộng hoặc thiếu recovery; shadow workflows phát sinh.
- Policy/approval/audit outages có thể kích hoạt fail-open sai.

Mục tiêu:
- Không sensitive side effect nào có thể bỏ function/resource PEP,
  mandatory approval/step-up, grant scope hoặc domain constraints
  qua một entry point khác.
- Legitimate tasks hoàn thành được trong workflow rõ, accessible,
  có cách request scoped access và escalation.
- Exceptions/break-glass có authority, TTL, impact bounds,
  independently protected audit và hậu kiểm.
- Có evidence cho actors, approvals, executor, decision, outcome.

Quyết định:
- Dùng server-owned policy/use-case boundary cho mọi đường REST,
  GraphQL, mobile, CLI, job và internal service; UI chỉ guidance,
  không được là enforcement boundary duy nhất.
- Verified principal và resource owner/tenant lấy từ authentication/
  authoritative data; bỏ tin approved/mfaPassed/isAdmin/priority
  hoặc tenant claims do client tự khai.
- Với high-risk actions, approval là record có authoritative issuer,
  actor, approver, scope, canonical intent, destination, TTL và
  single-use semantics khi có yêu cầu.
- Step-up grant được bind actor/session/action/resource/freshness;
  phương thức phục hồi/accessible alternatives có proofing và audit.
- Workers dùng workload identity, scoped job grants, execution-time
  enforcement và data-layer IAM; không dùng DB admin credentials.
- Approval consumption, job/reservation và audit intent được lưu
  atomically khi có thể, với idempotency/outbox/reconciliation.
- Data/API boundary có tenant/resource constraints, version/TOCTOU
  handling, rate/cost limits và signed-link TTL phù hợp rủi ro.
- Mặc định least privilege, private resource, bounded exports và
  expiry; cung cấp request-access UX, safe error messages, status,
  cancel và escalation đã được policy hóa.
- Break-glass/JIT có case ID, owner, scope, TTL, limited action,
  independent audit, approval/hậu kiểm và tự thu hồi.
- Không tự fail-open khi PDP/approval/audit unavailable; áp dụng
  failure policy theo risk tier và bounded approved emergency path.
- Chính sách, feature flags, CI/CD deploys, IAM và retention đổi qua
  protected control plane, review và runtime drift detection.
- Observe bypass attempts và business effects không có PEP evidence;
  song song đo false denial, task completion và approval latency.
- Usability/accessibility tests, security negative tests, concurrent
  approval tests và fault injection là gates trước rollout.

Phương án không chọn:
- Chỉ ẩn nút ở UI, thêm tooltip hoặc client-side validation.
- Tăng MFA/approval chung cho mọi thao tác mà không sửa backend.
- Cấp tenant.admin dài hạn khi user cần export vài records.
- Cho quyền broad shared credentials để support khắc phục nhanh.
- Bật allow-all khi PDP timeout hoặc disable audit trong outage.
- Giữ v1/CLI có đường trực tiếp và chỉ sửa REST v2.
- Đếm số màn hình xác nhận như bằng chứng đã enforce.

Đánh đổi:
- Thêm công sức làm shared domain authorization, job-grant lifecycle,
  policy-as-code, data constraints, audit và tests.
- High-risk operations có thể chậm hơn do approval/step-up;
  cần quản lý SLA và escalation hợp lệ.
- Stronger failure behavior có thể tạm dừng tác vụ nhạy cảm
  khi PDP/approval/audit không đáp ứng.
- UX research, accessible recovery và support tooling tăng chi phí,
  nhưng giảm workaround, grants quá rộng và incident burden.
- Revocation in-flight và external provider outcomes không phải lúc
  nào rollback được, cần semantics và reconciliation rõ.

Tiêu chí chấp nhận:
- Direct API/GraphQL/CLI/queue và legacy routes không bypass domain PEP.
- DENY trên mọi entry point không tạo DB mutation, job, file hoặc
  external provider side effect trái policy.
- Self-approval, stale/mismatched approval, wrong tenant/destination,
  fake MFA flags và expired job grants bị từ chối.
- Hai concurrent claims không dùng lại one-time approval và không
  tạo duplicate logical effect.
- Workload bị chiếm không có DB/root privileges vượt job scope.
- PDP/approval unavailable không mở quyền; break-glass chỉ ở scope
  và thời hạn được phê duyệt, có independent evidence.
- Sensitive operations có audit actor/approver/executor/decision/
  execution outcome; thiếu evidence được cảnh báo.
- Legitimate low-risk tasks hoàn thành thuận tiện; high-risk flows có
  đường request access, step-up, approval, status và cancel rõ.
- Support recovery không phụ thuộc duy nhất credential nghi bị lộ;
  impersonation không giả user actions và có giới hạn.
- Policy/CI/IAM thay đổi có review, runtime drift alert và
  rollback không tái tạo bypass.

Rủi ro còn lại:
- Actor có grant hợp lệ vẫn có thể lạm dụng trong scope; cần quota,
  least privilege, anomaly detection và human review.
- Insider có quyền quản trị nhiều trust domains có thể tìm đường
  sửa policy/evidence; effective SoD và independent audit là trọng tâm.
- Risk-based UX/identity proofing có false-positive/negative; cần
  kênh appeal, calibration và privacy guardrails.
- External side effects như gửi data ra ngoài có thể không đảo ngược
  sau khi xảy ra, cần kiểm trước và giới hạn destination/TTL.
- Service downtime có thể khiến operations nhạy cảm phải hoãn;
  không có lý do mặc định cho fail-open toàn hệ thống.
```

## 34. Checklist review workflow không dễ bị bỏ qua control

### 34.1. Mục đích và điều kiện nghiệp vụ

- [ ] Đã xác định operation/action và business/security invariant phải bảo vệ.
- [ ] Có threat model với insider, caller thiếu quyền, compromised workload, support, admin và CI/CD.
- [ ] Có danh mục dữ liệu/tài nguyên, tenant/ownership, classifications và downstream side effects.
- [ ] Đã liệt kê **toàn bộ** entry points: web, mobile, REST, GraphQL, RPC, CLI, queue, cron, admin console, webhook, migration, offline sync.
- [ ] Mỗi đường thực thi có PEP hoặc chứng minh data boundary từ chối nếu không có policy.
- [ ] Đã phân biệt **guidance ở UI** với **authorization enforcement** ở server/worker/resource.
- [ ] Đã phân biệt emergency exception được duyệt với đường bypass trái chính sách.
- [ ] Có owner, review cadence, security objectives và residual risks cho controls.

### 34.2. Identity và authorization

- [ ] Actor lấy từ verified authentication context, không tin raw header/token chưa verify.
- [ ] Workload executor có identity riêng, audience/action/tenant scope rõ.
- [ ] Function permission và resource/tenant-level permission đều được enforce.
- [ ] Domain command handlers không cho caller tự cung cấp `isAdmin`, `approved`, `mfaPassed` hoặc policy result.
- [ ] Resource owner/tenant được resolve tại authoritative data source, không chỉ URL/body.
- [ ] Job grant có issuer, subject, audience, action/resource scope, TTL và revoke semantics.
- [ ] PEP được kiểm ở lúc commit/execution hoặc có delegated capability được policy định nghĩa rõ.
- [ ] Policy cache/authorization attributes có version, TTL/invalidation phù hợp sensitivity.
- [ ] Self-approval, separation-of-duties và approval authority được kiểm server-side.
- [ ] Role inheritance/shared credentials/impersonation được review theo effective privileges.

### 34.3. Approval, MFA và exception

- [ ] Approval bind actor, approver, tenant, action, resource, canonical intent/destination và TTL.
- [ ] Payload thay sau approval không được sử dụng approval cũ trái scope.
- [ ] One-time approval claim được thực hiện atomic; concurrent duplicate không nhân effects.
- [ ] Approval status có REQUESTED/APPROVED/REVOKED/EXPIRED/CONSUMED rõ.
- [ ] Step-up assertion đến từ trusted auth authority, bind actor/session/purpose/expiry và method assurance.
- [ ] MFA fatigue, prompt bombing và accessibility recovery được xử lý theo risk policy.
- [ ] Helpdesk recovery không dựa duy nhất vào yếu tố đang bị nghi chiếm.
- [ ] Support impersonation có named agent, case, scope, TTL, restriction và audit.
- [ ] Break-glass có incident purpose, identity, grant TTL, owner, SoD, controls không override được và hậu kiểm.
- [ ] Exception không tự gia hạn vô hạn, có self-expiry/review và reconciliation of in-flight jobs.
- [ ] Admin không được tự tắt audit/retention hoặc thay mọi policy mà không có independent evidence.

### 34.4. UX và yếu tố con người

- [ ] User hợp lệ có đường làm việc đáp ứng nhu cầu thực, không phải chỉ có DENY.
- [ ] Request-access UI đề xuất **quyền tối thiểu** và owner/approval path rõ.
- [ ] Approval có SLA, status, cancellation và escalation có kiểm soát.
- [ ] Warnings chỉ hiển thị ở action có rủi ro, không xuất hiện vô ích mỗi click.
- [ ] Confirmation hiển thị actor, target, tenant, classification, recipient/destination và impact thật theo scope.
- [ ] Với resource ngoài quyền, thông điệp không tiết lộ tên/owner/rule nội bộ.
- [ ] Phân biệt 401, 403/404, approval pending, step-up needed, PDP unavailable và unknown outcome một cách nhất quán.
- [ ] Accessible alternatives/MFA recovery được thiết kế trước, không biến thành lối bỏ bảo vệ.
- [ ] Task completion time, false-deny, approval latency và workaround signals được đo có đạo đức/quyền riêng tư.
- [ ] Người dùng không bị khuyến khích xin super-admin hoặc chia sẻ credentials để hoàn thành việc nhỏ.

### 34.5. Technical enforcement và data boundary

- [ ] UI chỉ là affordance; REST/GraphQL/CLI cùng gọi domain enforcement policy.
- [ ] Direct internal gRPC/queue paths vẫn kiểm workload identity/authorization.
- [ ] Legacy versions/backdoors/maintenance tools không mở đường bypass.
- [ ] Worker verify job grant tại execution, không tin message fields hoặc stale enqueue ALLOW.
- [ ] DB query/row-level policy/IAM giới hạn tenant, workload và object prefix.
- [ ] Sensitive changes dùng conditional commit/optimistic locking/transaction để chống TOCTOU.
- [ ] Idempotency và approval consumption bảo vệ retry/concurrency/double-submit.
- [ ] Side effects bên ngoài có stable business identity/reconciliation nếu timeout không rõ outcome.
- [ ] DLP, destination, egress và signed URL scope/TTL phù hợp data risk.
- [ ] Có quota/concurrency/bounded queue để authorization hợp lệ không tiêu vô hạn tài nguyên.
- [ ] Cancellation và undo semantics được thiết kế theo tác động thực tế, không chỉ UI state.
- [ ] Preview và final commit cùng scope hoặc có re-evaluation/consistent snapshot phù hợp.

### 34.6. Errors, availability và control plane

- [ ] PDP/Approval/AuthN lỗi không tạo default ALLOW cho privileged operations.
- [ ] Mandatory audit store lỗi có durable/strict receipt hoặc dừng action theo risk policy.
- [ ] Error response không đánh tráo operation UNKNOWN thành FAILED rồi tạo retry effect mới.
- [ ] Emergency mode có fallback đã được phê duyệt trước, bounded và monitored.
- [ ] Policy versions/deploys/feature flags và runtime configuration được kiểm soát/audit.
- [ ] CI/CD không có direct deploy route bỏ qua required gates.
- [ ] Thay đổi IAM/KMS/retention/approval policies có SoD, review và control-plane evidence.
- [ ] Có safe rollback version, không phải `DISABLE_SECURITY=true`.
- [ ] Audit log không chứa raw access tokens, documents, secrets hoặc signed URLs.
- [ ] Các lỗ hổng audit coverage/PEP thiếu được phát hiện bởi reconciliation và alerts.

### 34.7. Kiểm thử, vận hành và cải tiến

- [ ] Negative tests chứng minh **không side effect** khi thiếu quyền, sai tenant, approval và step-up.
- [ ] Tests cover direct API/GraphQL/CLI/queue/legacy, không chỉ click path từ UI.
- [ ] Tests validate approval scope/TTL/one-time use/SoD và simultaneous claims.
- [ ] Tests validate worker execution after revoke/expiry và job grant wrong audience.
- [ ] Fault-injection tests có PDP outage, audit outage, worker crash, timeout và provider unknown outcome.
- [ ] Tests validate break-glass expiry, support recovery/impersonation và không thể tắt audit.
- [ ] Policy versions có regression tests và drift monitoring.
- [ ] Positive tests chứng minh legitimate low-risk/high-risk tasks thực hiện được, không bị chặn sai.
- [ ] Usability và accessibility tests với nhu cầu thực được thực hiện song song security tests.
- [ ] Metrics phân biệt bypass attempts, false deny, approval turnaround, MFA fatigue, exception usage và business outcomes.
- [ ] Incident runbook vừa chặn bypass vừa sửa workflow khiến workaround phát sinh.
- [ ] ADR ghi lựa chọn, phương án không chọn, trust boundaries, tradeoffs và rủi ro còn lại.

## 35. Câu hỏi tự đánh giá

1. Vì sao “bắt user đi qua một wizard” không đủ ngăn họ gọi API trực tiếp?
2. Security control khác UI guidance và disabled button ở điểm nào?
3. PEP là gì, và nên đặt PEP tại đâu khi một export job chạy bất đồng bộ?
4. Bypass khác một exception/break-glass được phê duyệt ở đâu?
5. Kể ba lý do khiến người dùng hợp lệ tự tạo shadow workflow.
6. Vì sao thêm MFA/approval vô hạn có thể làm bảo mật thực tế xấu đi?
7. Thế nào là thiết kế “con đường đúng dễ sử dụng hơn workaround”?
8. Phân biệt authorization cho chức năng và authorization trên resource/tenant.
9. Một `tenantId` ở URL có chứng minh resource thuộc tenant đó không?
10. Vì sao backend không được tin `approved=true` từ body?
11. Một approval có scope cần bind với những trường nào?
12. Vì sao approval cho 100 tài liệu không thể dùng để export 10.000 tài liệu?
13. Khi hai requests cùng claim approval single-use, điều gì phải atomic?
14. Separation of duties có được bảo đảm chỉ bằng cách ẩn requester trong UI approver không?
15. MFA thành công có tự cấp quyền `export-bulk` không?
16. Vì sao step-up assertion phải bind actor/session/action/resource/freshness?
17. Những cách nào giảm MFA fatigue mà vẫn giữ assurance cần thiết?
18. Recovery khi mất thiết bị MFA cần tránh những rủi ro social engineering nào?
19. Vì sao một permission request nên đề xuất quyền tối thiểu thay vì full admin?
20. Khi approval queue chậm, team nên làm gì thay vì tắt approval?
21. Break-glass có thể cần những giới hạn về TTL, scope, incident và audit nào?
22. Vì sao emergency access không nên tự cho phép xóa log hoặc thay mọi hard limit?
23. Fail-secure khác fail-open trong lúc PDP bị timeout như thế nào?
24. Nếu Policy Service unavailable, có cách bảo đảm availability nào mà không cấp unlimited privileges?
25. Vì sao `DENY` hoặc `403` vẫn cần kiểm business side effects?
26. REST v2 an toàn nhưng REST v1 còn mở thì hệ thống có đạt yêu cầu không?
27. Vì sao GraphQL resolver, CLI và webhook cũng cần domain authorization?
28. Queue message chứa `isAdmin=true` có phải bằng chứng quyền không? Cần gì thêm?
29. Actor, approver và executor khác nhau thế nào trong một report/export job?
30. Khi user bị revoke sau enqueue nhưng trước execution, policy phải làm rõ điều gì?
31. TOCTOU là gì và conditional DB update giúp bảo vệ một phần ra sao?
32. Tại sao một cache ALLOW cũ có thể trở thành bypass?
33. Vì sao signed download URL cần scope, TTL và cơ chế revoke phù hợp?
34. Một shared admin account gây những tổn thất accountability nào?
35. Support impersonation cần log những identity nào để không giả user actions?
36. Tại sao helpdesk là một authorization boundary chứ không chỉ nơi hỗ trợ?
37. CI/CD có branch protection nhưng vẫn cho direct deploy bằng token thì lỗi ở đâu?
38. Vì sao “security tests đã pass ở PR” không chứng minh artifact triển khai luôn qua gates?
39. Emergency hotfix có thể được phép giảm bước nào và vẫn cần giữ controls nào?
40. Một operation irreversible cần confirmation và approval scope thế nào?
41. Vì sao một nút “Are you sure?” xuất hiện ở mọi thao tác dễ trở thành control theater?
42. Làm sao giúp user sửa lỗi quyền mà không tiết lộ group/ACL/resource existence?
43. Vì sao retry sau provider timeout với key mới có thể nhân side effect?
44. Khi user bấm Cancel nhưng worker vẫn chạy, control nào chưa được thực thi?
45. Quota và concurrency guardrails giúp giảm bypass/abuse của workflow hợp lệ ra sao?
46. Những metrics nào đo security control thật chứ không chỉ số lần người dùng click?
47. Những metrics nào cho thấy workflow chính quá khó dùng và thúc đẩy workaround?
48. Tại sao phải quan sát cả bypass paths lẫn task success/false denials?
49. Một authorization decision log có thể được dùng thế nào để đối chiếu business effect?
50. Một log bị sửa/xóa hoặc thiếu event khiến việc xác minh bypass khó khăn ra sao?
51. Làm thế nào test direct API path khi UI ẩn nút export?
52. Kiểm thử concurrency cho approval single-use cần quan sát gì ngoài HTTP status?
53. Tại sao test integration với DB/worker/provider quan trọng hơn một unit test `canExport()`?
54. Nếu người dùng hợp lệ liên tục xin role super-admin để làm việc nhỏ, kiến trúc nào nên được sửa?
55. Trong rollout, vì sao không nên rollback bằng cách tắt AuthZ trên toàn hệ thống?
56. Một risk-based workflow có nên tin mọi score từ device/IP để tự cấp quyền không?
57. Một workflow có thể hiển thị đúng 200 tài liệu ở preview nhưng commit 700 tài liệu thế nào?
58. Vì sao khả năng phục hồi/recovery phải được thiết kế ngay từ đầu, không chờ incident?
59. Khi phát hiện một bypass, vì sao chỉ vá UI thường chưa giải quyết vấn đề?
60. Trong ADR, nêu các bất biến, threat boundaries, tradeoffs và residual risks nào để control vừa an toàn vừa sử dụng được?

**Ghi nhớ:** Tránh **workflow dễ bị bỏ qua control** là kết hợp **human factors** với **secure architecture**. Một luồng dài nhiều màn hình, checkbox hay cảnh báo không đủ an toàn khi API/CLI/queue/worker vẫn có thể tạo effect mà không qua **PEP đúng action và resource**. Hãy cung cấp **con đường hợp lệ dễ dùng**, quyền tối thiểu, approval/MFA theo rủi ro, recovery và break-glass có scope/TTL/audit; đồng thời enforce ở server, worker và data boundary, không tin client flags, xử lý TOCTOU/retry/failure theo policy. **Đo cả khả năng làm việc hợp lệ lẫn sự chống chịu bypass**, và chứng minh bằng negative integration tests rằng một hành động thiếu quyền thực sự **không gây side effect** — thay vì chỉ có giao diện trông an toàn.
