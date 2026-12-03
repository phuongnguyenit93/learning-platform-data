# Tách thao tác vận hành nhạy cảm

> **Chương:** Separation of duties  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế an toàn bằng cách phân chia quyền và trách nhiệm đối với những thao tác vận hành có rủi ro cao. Áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Vì sao phải tách các thao tác vận hành nhạy cảm?

Một hệ thống có thể phân quyền người dùng cuối rất chặt nhưng vẫn gặp sự cố nghiêm trọng nếu **một người hoặc một tài khoản kỹ thuật** đồng thời có thể đề xuất, phê duyệt, thực thi và xóa dấu vết của một thay đổi quan trọng. Chẳng hạn, một tài khoản quản trị có thể tự nâng quyền truy cập dữ liệu khách hàng, xuất dữ liệu, rồi xóa nhật ký. Rủi ro ở đây không chỉ đến từ việc quản trị viên cố ý lạm dụng quyền; credential bị lộ, lỗi thao tác, quy trình triển khai sai hoặc tài khoản tự động bị xâm nhập cũng có thể gây tác động tương tự.

**Separation of duties (SoD) — phân tách nhiệm vụ** là nguyên tắc bố trí trách nhiệm và quyền hạn để một chủ thể đơn lẻ không thể tự hoàn tất toàn bộ một chuỗi hành động nhạy cảm mà không qua kiểm soát độc lập cần thiết. SoD có thể được thực hiện bằng phân tách vai trò, yêu cầu phê duyệt, kiểm soát đường triển khai, cấp quyền tạm thời, giám sát độc lập và cơ chế chống một chủ thể giả làm nhiều bên.

Ví dụ, thay vì để một người trực tiếp sửa chính sách truy cập production, hệ thống có thể yêu cầu:

1. Người **đề xuất** tạo yêu cầu mô tả phạm vi thay đổi và lý do.
2. Người **phê duyệt** có thẩm quyền, độc lập với người đề xuất, kiểm tra tác động và phiên bản nội dung.
3. Một **bộ thực thi có danh tính riêng** chỉ thực hiện đúng thay đổi đã được phê duyệt và còn hiệu lực.
4. Hoạt động thực thi và hậu quả được **ghi nhận, giám sát** để người có trách nhiệm kiểm tra lại.

Mỗi bước có ý nghĩa vì giải quyết một nguy cơ khác nhau: tự phê duyệt, thay đổi nội dung sau khi được duyệt, thực thi ngoài phạm vi và che giấu kết quả. Việc có bốn tên vai trò trên sơ đồ sẽ không giúp ích nếu một người vẫn sở hữu credential của tất cả vai trò.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện thao tác vận hành nhạy cảm cần phân tách trách nhiệm thay vì cho một tài khoản thực hiện toàn bộ.
- Phân biệt SoD với đặc quyền tối thiểu, phê duyệt bốn mắt, **dual control**, phân quyền theo vai trò và kiểm toán độc lập.
- Thiết kế quy trình **đề xuất → phê duyệt → thực thi → đối soát** có ràng buộc đúng danh tính, đối tượng, phiên bản và thời hạn.
- Xử lý tình huống mất người phê duyệt, hệ thống chính sách không phản hồi, thay đổi khẩn cấp hoặc thông tin phê duyệt đã cũ mà vẫn giữ các bất biến bảo mật.
- Tạo ma trận quyền, bản ghi quyết định kiến trúc và các ca kiểm thử thể hiện khả năng thực thi SoD thực tế.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Nội dung cốt lõi | Ví dụ |
|---|---|---|
| **Least privilege** | Mỗi danh tính chỉ có các quyền cần thiết cho nhiệm vụ | Người xem log không có quyền xóa log; tài khoản triển khai không được thay đổi IAM ngoài nhu cầu. |
| **Separation of duties** | Chia các nhiệm vụ có xung đột để một chủ thể không tự hoàn thành mọi bước nhạy cảm | Người tạo yêu cầu cấp quyền không tự phê duyệt quyền đó cho mình. |
| **Four-eyes / maker-checker** | Một người chuẩn bị, người khác kiểm tra và phê duyệt trước khi hành động | Pull request thay đổi chính sách production cần reviewer độc lập. |
| **Dual control** | Hành động được phép hoàn tất khi có sự tham gia/ủy quyền của ít nhất hai chủ thể thích hợp | Khôi phục một bí mật đặc biệt quan trọng cần hai người giữ phần ủy quyền độc lập. |
| **RBAC / ABAC** | Cơ chế biểu diễn quyền dựa theo vai trò / thuộc tính và ngữ cảnh | Role `requester` có quyền tạo yêu cầu; policy kiểm tra `approver.id != requester.id`. |
| **Just-in-time (JIT) privilege** | Chỉ cấp quyền cao trong thời gian ngắn, theo yêu cầu có kiểm soát | Quyền sửa cấu hình production tồn tại 30 phút cho một phiên đã phê duyệt. |
| **Independent audit** | Kiểm tra hoạt động và bằng chứng bằng quyền hoặc người độc lập với bên thực thi | Nhóm an ninh xem sự kiện sửa IAM mà người thực thi không thể tự xóa. |

**SoD và least privilege hỗ trợ lẫn nhau.** Least privilege giới hạn mỗi tài khoản có thể làm gì; SoD kiểm soát **tổ hợp quyền và trình tự hành động**. Một người chỉ được cấp vài quyền riêng lẻ vẫn có thể lạm dụng hệ thống nếu những quyền đó, khi kết hợp, cho phép tạo và tự phê duyệt thay đổi. Ngược lại, có hai người phê duyệt cũng không đủ nếu tài khoản triển khai vẫn có quyền quản trị toàn bộ hệ thống suốt năm.

SoD có hai kiểu thường gặp:

- **Phân tách tĩnh (static SoD):** Không cho một người được giữ đồng thời các vai trò xung đột, ví dụ quyền quản trị tạo giao dịch và quyền duyệt giao dịch thuộc cùng phạm vi.
- **Phân tách động (dynamic SoD):** Một người có thể đủ điều kiện giữ nhiều vai trò, nhưng **không được thực hiện các vai trò xung đột trên cùng một yêu cầu hoặc phiên công việc**, ví dụ không được duyệt yêu cầu do chính mình tạo.

Trong thực tế, cần kết hợp hai kiểu theo mức rủi ro; chỉ gán tên role khác nhau là chưa đủ.

## 3. Phân loại thao tác cần kiểm soát theo hậu quả

Không nhất thiết mọi lệnh vận hành đều phải qua hai người. Thiết kế nên bắt đầu từ **tài sản**, **tác động nếu sai** và **khả năng hoàn tác**.

| Thao tác | Nguy cơ chính | Tách trách nhiệm đề xuất – phê duyệt – thực thi như thế nào? |
|---|---|---|
| Cấp quyền quản trị production | Leo thang đặc quyền, chiếm quyền điều khiển | Người yêu cầu không tự duyệt; quyền được cấp hẹp và có hạn; log cấp/thu hồi độc lập. |
| Sửa IAM / network policy / firewall | Mở đường truy cập mới, cắt lớp bảo vệ | Review bản diff và phạm vi tài nguyên; pipeline chỉ áp dụng phiên bản được duyệt. |
| Deploy thay đổi ảnh hưởng dữ liệu nhạy cảm | Đưa mã độc hoặc lỗi gây rò rỉ dữ liệu | Tách tác giả, người duyệt thay đổi, danh tính thực thi; bảo vệ nguồn artifact và môi trường triển khai. |
| Chạy migration hoặc xóa dữ liệu production | Hỏng tính toàn vẹn, mất dữ liệu khó phục hồi | Duyệt phạm vi câu lệnh/dữ liệu, kiểm soát cửa sổ chạy, xác minh backup/khả năng rollback. |
| Xuất báo cáo chứa dữ liệu cá nhân | Rò rỉ lượng lớn dữ liệu | Phê duyệt mục đích, tập dữ liệu và điểm nhận; dịch vụ xuất dữ liệu dùng quyền tối thiểu, audit không thể sửa tùy ý. |
| Xoay vòng / khôi phục khóa, secret | Mất khả năng giải mã hoặc lộ khóa | Quyền tạo/duyệt hành động nhạy cảm tách biệt; giới hạn quyền KMS, xác minh ảnh hưởng ứng dụng. |
| Thay đổi cấu hình ghi log, retention | Che giấu hoạt động hoặc xóa bằng chứng | Người vận hành không có quyền xóa nhật ký kiểm toán độc lập; thay đổi retention cần kiểm soát cao hơn. |
| Khôi phục bản sao lưu | Ghi đè dữ liệu hiện tại, phục hồi nhầm môi trường | Đề xuất nguồn đích, duyệt thời điểm và tác động, xác minh sau khôi phục. |
| Bật quyền “impersonate user” | Truy cập dưới danh tính người khác | Chỉ cho phiên hỗ trợ được duyệt, giới hạn phạm vi, làm rõ người vận hành thật trong log. |
| Thay đổi mức giới hạn thanh toán / payout | Gian lận hoặc chuyển tài sản sai | Tách người lập lệnh, người duyệt hạn mức và bên thực thi/đối soát. |

Một thao tác có tác động nhỏ, dễ rollback có thể chỉ cần kiểm tra tự động. Thao tác gây truy cập hàng loạt vào dữ liệu hoặc thay đổi quyền rộng cần thêm kiểm soát độc lập. Tiêu chí được chọn trước trong chính sách, không tùy tiện bỏ phê duyệt khi áp lực tiến độ tăng.

## 4. Xác định các vai trò và xung đột quyền

Lấy ví dụ một yêu cầu **thay đổi quyền truy cập kho dữ liệu production**. Ta định nghĩa các vai trò:

- **Requester:** Mô tả nhu cầu, đối tượng, lý do, thời hạn và phạm vi thay đổi.
- **Reviewer/Approver:** Kiểm tra tác động, tính cần thiết, quy tắc tổ chức và phê duyệt đúng nội dung. Không thể tự duyệt yêu cầu mình tạo.
- **Executor:** Thực thi **chỉ hành động đã phê duyệt**, trong phạm vi và thời gian được cho phép. Có thể là pipeline hoặc service chuyên dụng, thay vì một người có quyền admin dài hạn.
- **Verifier/Auditor:** Đối chiếu thay đổi thực tế với yêu cầu và bằng chứng; có quyền quan sát độc lập, không cần quyền sửa mục tiêu hoặc xóa audit.
- **Policy administrator:** Quản lý quy tắc phê duyệt, phân quyền vai trò và điều kiện khẩn cấp. Quyền sửa chính sách SoD cũng là quyền nhạy cảm phải được quản trị.

### 4.1. Ma trận quyền theo vai trò

| Hành động | Requester | Approver | Executor / automation | Auditor |
|---|---:|---:|---:|---:|
| Tạo bản đề xuất | Cho phép | Có thể theo nhiệm vụ | Không cần | Chỉ xem |
| Sửa nội dung yêu cầu **trước phê duyệt** | Chủ yêu cầu | Không | Không | Chỉ xem |
| Phê duyệt yêu cầu của **người khác** | Không theo vai requester | Có nếu đủ thẩm quyền và không xung đột | Không | Không |
| Tự phê duyệt yêu cầu đã tạo | **Từ chối** | **Từ chối** nếu cũng là tác giả | Không | Không |
| Sửa payload sau phê duyệt mà vẫn giữ approval | **Từ chối** | **Từ chối** | **Từ chối** | Không |
| Thực thi đúng phiên bản được duyệt | Không trực tiếp | Không trực tiếp | Cho phép trong phạm vi | Không |
| Bỏ qua bước duyệt | Không | Không | Không trong luồng thông thường | Không |
| Đọc kết quả và audit | Theo phạm vi | Theo phạm vi | Phục vụ vận hành | Cho phép độc lập |
| Xóa/sửa bằng chứng audit đã cam kết | Không | Không | Không | Không trong quy trình nghiệp vụ |

Đây là một **mẫu thiết kế**, không phải chính sách cố định cho mọi hệ thống. Trong tổ chức nhỏ, một người có thể làm requester ở công việc A và approver ở công việc B, miễn kiểm soát ngăn người đó tự duyệt **chính công việc mình đã tham gia tạo** và ngăn tích lũy quyền dẫn tới tự vượt kiểm soát.

### 4.2. Những xung đột phải xét thêm

Kiểm tra `requester.id != approver.id` là cần nhưng **chưa đủ**:

1. Người duyệt có đồng thời kiểm soát service account thực thi không?
2. Người tạo có thể sửa nhóm duyệt, danh sách role, rule hoặc cấp mình role duyệt không?
3. Hai tài khoản có thực chất thuộc cùng một người hoặc cùng nhóm credential không?
4. Người duyệt có thể cấp quyền admin tạm cho mình rồi thực hiện thao tác ngoài luồng không?
5. Sau khi được duyệt, requester có thể thay nội dung, nhánh Git hoặc artifact mà executor sẽ chạy không?
6. Một bot phê duyệt tự động có dựa hoàn toàn trên dữ liệu do requester có quyền sửa không?

Để SoD có hiệu lực, mọi đường đi tới quyền thực thi nhạy cảm đều phải được kiểm kê, gồm UI, CLI, pipeline, API nội bộ, script khẩn cấp và tài khoản quản trị của nhà cung cấp.

## 5. Thiết kế một quy trình phê duyệt có thể kiểm chứng

Với thao tác vận hành rủi ro cao, một quy trình mẫu:

```mermaid
flowchart TD
    R["Requester gửi yêu cầu có phạm vi"] --> V["Validate tài sản, mức rủi ro, danh tính và payload"]
    V -->|Thiếu thông tin| REJ["Từ chối / yêu cầu sửa"]
    V -->|Đủ điều kiện| P["PENDING_APPROVAL"]
    P --> A{"Approver độc lập và đủ thẩm quyền?"}
    A -->|Không / lỗi / hết hạn| REJ
    A -->|Đúng| B["Phê duyệt gắn phiên bản + digest + hạn dùng"]
    B --> C{"Trước thực thi: payload còn khớp? quyền còn hiệu lực?"}
    C -->|Không| REJ
    C -->|Có| E["Executor dùng quyền tối thiểu, thực thi đúng phạm vi"]
    E --> F["Ghi nhận kết quả và bằng chứng bất biến"]
    F --> G["Verifier đối soát trạng thái thực tế"]
```

**Điểm then chốt:** Approval không phải một cờ boolean `approved=true` áp dụng cho mọi thay đổi tương lai. Approval phải ràng buộc với **chủ thể, hành động, tài nguyên, môi trường, nội dung cụ thể và thời hạn**; executor kiểm chứng các điều kiện đó khi chạy.

### 5.1. Các trường tối thiểu của một yêu cầu

| Trường | Mục đích |
|---|---|
| `request_id` | Định danh ổn định để liên kết phê duyệt, thực thi, log và đối soát |
| `requester_identity` | Danh tính con người/workload đã được xác thực, nguồn danh tính đáng tin |
| `action` | Loại thao tác cụ thể, ví dụ `iam.grant_role`, `db.run_migration` |
| `target` | Tài nguyên, tenant, account, database hoặc namespace liên quan |
| `environment` | Production, staging hoặc phạm vi triển khai rõ ràng |
| `payload_digest` / `artifact_id` | Liên kết quyết định duyệt với **nội dung chính xác** sẽ thực thi |
| `reason` / `risk_class` | Lý do nghiệp vụ và mức ảnh hưởng để chọn chính sách duyệt |
| `approver_identity` | Danh tính người duyệt có thẩm quyền, kiểm tra độc lập với requester |
| `approved_at`, `expires_at` | Ngăn sử dụng phê duyệt cũ hoặc dùng ngoài cửa sổ cho phép |
| `execution_id` / trạng thái | Theo dõi chạy một lần, retry an toàn và đối soát kết quả |

Nếu nội dung bị sửa **sau khi duyệt**, phải tạo phiên bản mới và đánh giá lại điều kiện phê duyệt. Không nên cho người dùng sửa script deploy, đổi `target` hoặc thay biến CI mà vẫn giữ quyền dùng approval của bản trước.

### 5.2. Mã giả thực thi ràng buộc chính sách

```text
function executeSensitiveChange(requestId, artifact):
    request = loadAuthoritativeRequest(requestId)
    approval = loadAuthoritativeApproval(requestId)

    require(request.status == APPROVED)
    require(approval.status == VALID)
    require(now() <= approval.expiresAt)
    require(approval.approverId != request.requesterId)
    require(isEligibleApprover(approval.approverId, request.action, request.target))
    require(approval.boundVersion == request.version)
    require(approval.boundDigest == trustedDigest(artifact))
    require(approval.boundTarget == request.target)
    require(approval.boundEnvironment == request.environment)
    require(isAuthorizedExecutor(currentWorkloadIdentity(), request))

    result = executeWithScopedCredential(request, artifact)
    appendAuditEvent(requestId, approval, result)
    reconcileActualState(request.target, result)
```

Đây là mã giả cấp kiến trúc. Một hệ thống thực tế còn cần bảo vệ khỏi **race condition**, bảo đảm trạng thái phê duyệt và đánh dấu tiêu thụ quyền được cập nhật nhất quán, kiểm soát retry/idempotency, và không cho phép executor bỏ qua `require` qua một endpoint khác.

### 5.3. Bất biến quan trọng cần giữ

```text
Không được thực thi thay đổi nhạy cảm nếu:
  - thiếu phê duyệt hợp lệ từ người đủ thẩm quyền, độc lập;
  - nội dung/đích thực thi khác với nội dung/đích đã duyệt;
  - phê duyệt hết hạn, bị thu hồi hoặc đã dùng ngoài số lần cho phép;
  - danh tính thực thi không có quyền trong phạm vi;
  - trạng thái kiểm tra hay bằng chứng không xác định.
```

Khi thiếu bất kỳ bằng chứng bắt buộc nào, chuyển sang trạng thái lỗi/chờ được kiểm soát. **Mặc định từ chối** là chính sách cho những thao tác có quyền tác động nhạy cảm; việc khôi phục khả dụng thực hiện qua quy trình đã thiết kế, không bằng cách tự động bỏ phê duyệt.

## 6. Ví dụ xuyên suốt: thay đổi quyền production

Một nhóm phát triển cần cấp tạm quyền đọc một vùng dữ liệu production cho `analytics-worker` để thực hiện công việc được chấp thuận. Hiện tại, một trưởng nhóm vừa có quyền sửa IAM, vừa có quyền phê duyệt và truy cập audit log. Thiết kế này tạo đường tự cấp quyền rồi che giấu hoạt động.

### 6.1. Phân tích ranh giới tin cậy

```mermaid
sequenceDiagram
    participant Dev as Requester
    participant Flow as Change workflow
    participant Rev as Approver độc lập
    participant Run as Executor có quyền tối thiểu
    participant IAM as IAM / production
    participant Audit as Audit độc lập
    Dev->>Flow: Tạo yêu cầu + phạm vi + artifact digest
    Flow->>Rev: Yêu cầu duyệt bản có định danh
    Rev->>Flow: Phê duyệt đúng version, target, thời hạn
    Flow->>Run: Chuyển yêu cầu đã duyệt
    Run->>Flow: Xác minh approval còn hiệu lực và digest khớp
    Run->>IAM: Thực hiện thay đổi trong phạm vi được cấp
    IAM-->>Run: Kết quả
    Run->>Audit: Ghi yêu cầu, người duyệt, người chạy, kết quả
    Audit-->>Rev: Bằng chứng cho đối soát sau thay đổi
```

Các ranh giới quan trọng:

1. **Requester → workflow:** dữ liệu do requester gửi không có thẩm quyền tự phê duyệt. Workflow xác thực người gửi, kiểm tra schema và đối tượng được phép yêu cầu.
2. **Workflow → approver:** người phê duyệt cần nhìn thấy đúng **diff**, người hưởng quyền, phạm vi tài nguyên và thời gian hết hạn; không chỉ nhận thông báo “một thay đổi đang chờ”.
3. **Approver → executor:** executor chỉ tin thông tin phê duyệt từ nguồn có thẩm quyền, không tin `approved=true` trong payload client hoặc comment pull request.
4. **Executor → IAM production:** quyền kỹ thuật thực thi được cấp cho workload danh tính riêng, giới hạn đích; con người không trực tiếp cầm credential quản trị dùng chung.
5. **IAM/Executor → audit:** bằng chứng nằm ở nơi actor triển khai không thể tự sửa/xóa; reviewer kiểm tra kết quả thực tế thay vì chỉ tin API trả thành công.

### 6.2. Chính sách rút gọn dưới dạng dữ liệu

Ví dụ biểu đạt **ý tưởng chính sách** (không phải cấu hình chạy trực tiếp cho một hệ thống IAM cụ thể):

```yaml
operation: iam.grant_temporary_read
resource: production/analytics/approved_dataset
requester: developer_user_17
subject_to_grant: analytics-worker
scope: read_only
expires_at: "2026-12-10T10:00:00Z" # Thời điểm minh họa
approval:
  approver_role: security_approver
  distinct_from_requester: true
  bind_to_request_version: true
  bind_to_payload_digest: true
execution:
  identity: scoped-change-executor
  one_time: true
  no_manual_override: true
audit:
  append_only_destination: independent_audit_store
```

Các field chỉ mô tả điều kiện. Trong triển khai thật phải có máy chủ tin cậy thực thi chính sách, xác thực danh tính, tính digest từ artifact bất biến và ràng buộc hiệu lực; việc có file YAML tự thân không ngăn người có quyền admin bỏ qua kiểm soát.

### 6.3. Thử một số biến thể tấn công và sai sót

| Tình huống | Phản ứng cần thiết | Vì sao |
|---|---|---|
| Requester nhấn duyệt yêu cầu của chính mình bằng role khác | Từ chối khi liên kết về cùng danh tính người hoặc có xung đột đã định | Tránh phân vai trên giấy nhưng cùng chủ thể thực hiện |
| Người đã duyệt mất quyền duyệt trước lúc executor chạy | Kiểm tra chính sách hiệu lực theo quy tắc đã định; từ chối/revalidate nếu yêu cầu phải duy trì quyền hiện hành | Ngăn dùng phê duyệt không còn hợp lệ |
| Người tạo đổi target từ dataset A thành toàn DB sau phê duyệt | Digest/version/target không khớp; yêu cầu duyệt lại | Không cho approval cũ bao phủ payload mới |
| Pipeline nhận artifact ở tag có thể đổi nội dung | Pin commit/digest bất biến và xác minh trước thực thi | Ngăn *time-of-check/time-of-use* |
| Executor không truy cập được kho audit bắt buộc | Theo chính sách, dừng hoặc ghi vào nguồn bền vững đã được phê duyệt | Không báo thành công mà mất toàn bộ bằng chứng |
| IAM trả timeout sau khi nhận lệnh | Không tự cấp lại quyền mới không kiểm soát; truy vấn/đối soát trạng thái, thử lại an toàn | Timeout không chứng minh lệnh chưa chạy |
| Quyền được cấp thành công nhưng không tự hết hạn | Cảnh báo, thu hồi theo chính sách và đối soát trạng thái | SoD chưa đủ nếu đặc quyền kéo dài vô hạn |

**Kết quả kỳ vọng:** Không người nào trong chuỗi có thể tự ý mở quyền quá phạm vi mà không vượt qua ít nhất một kiểm soát độc lập. Dẫu vậy, đồng lõa giữa nhiều người hoặc chiếm quyền của cả hệ thống phê duyệt vẫn có thể xảy ra; đây là rủi ro còn lại cần được giảm bằng giới hạn quyền, giám sát và quản trị danh tính.

## 7. SoD trong các luồng vận hành phổ biến

### 7.1. Triển khai production qua CI/CD

Một mô hình thường dùng:

- Tác giả tạo commit và pull request.
- Người review đủ điều kiện kiểm tra thay đổi, các quyền cần thiết và tác động bảo mật.
- Nhánh chính được bảo vệ; yêu cầu review hợp lệ, kiểm tra tự động và quy tắc không tự duyệt.
- Pipeline lấy **commit/artifact digest đã được duyệt**, xác thực nguồn gốc và chỉ deploy đúng môi trường được cấp quyền.
- Credential triển khai có quyền tối thiểu và không được lấy trực tiếp từ pull request chưa đáng tin.
- Sự kiện deploy, danh tính người duyệt, artifact và kết quả được ghi vào audit.

**Rủi ro cần xét:** Một người có thể tự thay đổi cấu hình branch protection, tự sửa workflow để tắt kiểm tra hoặc thay artifact sau review. Nếu quyền quản trị repository, quản trị pipeline và quyền deploy production đều nằm ở một người, “hai người review code” có thể không đủ để ngăn một đường đi vòng khác. Cần bảo vệ cả **chính sách của quy trình kiểm soát**.

### 7.2. Migration cơ sở dữ liệu production

Người phát triển viết migration, reviewer đánh giá dữ liệu bị tác động, khả năng rollback và rủi ro khóa bảng. Job migration có danh tính riêng với quyền DDL được cấp trong cửa sổ triển khai, còn API runtime không có quyền DDL. Với thao tác xóa hoặc di chuyển nhiều dữ liệu, có thể yêu cầu phê duyệt bổ sung và xác nhận backup/đối soát.

Nếu migration thất bại, **không cấp quyền DDL cho API thường trực để tiếp tục**. Xử lý sự cố bằng luồng phục hồi có kiểm soát, xem trạng thái DB thực tế và chạy lại theo nguyên tắc idempotent/rollback phù hợp.

### 7.3. Xuất dữ liệu khách hàng

Yêu cầu xuất dữ liệu phải ghi rõ mục đích, tập bản ghi, người nhận, thời hạn giữ dữ liệu và thẩm quyền. Người duyệt xem phạm vi dữ liệu, không chỉ nút “Approve”. Executor chỉ xuất đúng tập dữ liệu được phép, mã hóa/bảo vệ đường truyền và đặt thời hạn cho quyền tải. Nhật ký ghi **ai yêu cầu, ai duyệt, dữ liệu thuộc phạm vi nào và kết quả**, không nhất thiết ghi nội dung nhạy cảm vào log.

SoD ở đây giúp ngăn một người vừa tự phê duyệt yêu cầu, vừa xuất hàng loạt dữ liệu, vừa xóa dấu vết. Bên cạnh SoD vẫn cần phân quyền theo đối tượng, giới hạn tần suất, giám sát lượng dữ liệu xuất và giảm thời gian tồn tại của bản sao.

### 7.4. Xoay vòng khóa và thay đổi chính sách KMS

Quyền **sử dụng khóa** để mã hóa/giải mã khác quyền **sửa chính sách khóa** hoặc **hủy khóa**. Không nên để ứng dụng dùng khóa tự thay đổi quyền KMS, xóa khóa hoặc thay cơ chế kiểm toán. Đối với thay đổi có thể khiến dữ liệu không giải mã được, người duyệt cần đánh giá ảnh hưởng, sao lưu/khôi phục hợp lệ và thời gian chuyển đổi.

### 7.5. Hỗ trợ người dùng và impersonation

Chức năng nhân viên hỗ trợ truy cập tài khoản người dùng có rủi ro lạm dụng cao. Nếu thật sự cần, thiết kế nên cấp phiên theo yêu cầu có lý do, phạm vi hẹp, thời hạn ngắn, bằng chứng phê duyệt tương ứng và ghi rõ **danh tính nhân viên thật** trong log. Không cho nhân viên tự tạo rồi xóa lịch sử hoạt động impersonation.

## 8. Cơ chế kỹ thuật để SoD không chỉ nằm trong quy trình giấy

Một tài liệu quy trình hoặc việc nhắn “đã duyệt” trong chat không đủ nếu hệ thống kỹ thuật vẫn cho một tài khoản thực hiện thao tác trực tiếp.

| Thành phần | Kiểm soát có thể dùng | Rủi ro phải kiểm tra |
|---|---|---|
| **Identity / SSO** | Danh tính riêng, MFA phù hợp, quản lý vòng đời tài khoản, liên kết một người với các vai trò | Tài khoản dùng chung, tài khoản phụ cùng chủ sở hữu, quyền cũ chưa thu hồi |
| **RBAC / ABAC** | Phân vai requester, approver, executor; policy ngăn xung đột theo ngữ cảnh | Role tích lũy quyền, kế thừa quyền rộng, policy chỉ kiểm tra ở UI |
| **Approval workflow** | Kiểm tra độc lập, trạng thái bất biến, gắn digest/version, thời hạn, hủy/thu hồi | Requester tự sửa approver, đổi payload sau duyệt, tái sử dụng approval |
| **PAM / JIT** | Cấp quyền đặc biệt trong phiên có lý do, giới hạn thời gian và tài nguyên | Quyền không tự hết hạn, đường admin thường trực vẫn tồn tại |
| **CI/CD** | Protected branch, reviewer độc lập, artifact bất biến, identity deploy riêng | Pipeline hoặc secret có thể bị sửa bởi cùng tác giả |
| **Data platform** | Account runtime riêng, account migration riêng, giới hạn export, audit độc lập | Một DB superuser dùng chung có thể bỏ qua mọi policy |
| **Audit / detection** | Log có bảo vệ tính toàn vẹn, quyền truy cập độc lập, cảnh báo thao tác bất thường | Người thực thi có thể xóa/sửa bằng chứng; log tiết lộ bí mật |
| **Policy administration** | SoD cho chính thay đổi role, thay danh sách approver và bypass policy | Một admin tự thêm mình vào nhóm duyệt rồi cấp quyền |

**Không coi UI là ranh giới bảo mật.** Việc ẩn nút “Approve” với requester chỉ cải thiện giao diện; API thực thi và backend phải xác nhận danh tính, vai trò, sự độc lập, nội dung và trạng thái duyệt. Tương tự, một pipeline có quy trình review nhưng service account deploy vẫn có quyền cập nhật chính sách IAM tùy ý sẽ tạo thêm rủi ro nếu pipeline hoặc secret bị xâm nhập.

### 8.1. Tách đường quản trị chính sách SoD

Một vai trò có quyền thay đổi quy tắc xung đột có thể gián tiếp phá vỡ tất cả kiểm soát. Ví dụ:

```text
1. Admin thay policy để cho requester tự approve.
2. Admin tạo yêu cầu cấp quyền cho chính mình.
3. Admin tự approve và thực thi.
4. Admin sửa cấu hình audit để giảm khả năng bị phát hiện.
```

Vì vậy **thay đổi cơ chế phê duyệt** và **thay đổi cơ chế ghi audit** cũng là thao tác nhạy cảm, cần được kiểm soát bởi danh tính/phạm vi độc lập, có dấu vết và cơ chế phát hiện.

## 9. Lỗi, timeout và xử lý khẩn cấp theo hướng fail secure

Trong thực tế có lúc người duyệt vắng mặt, workflow lỗi, IdP không phản hồi hoặc cần khôi phục production khẩn cấp. Thiết kế phải xác định đường xử lý từ trước, không để áp lực sự cố biến thành lý do tự động bỏ tất cả kiểm soát.

### 9.1. Khi hệ thống phê duyệt gặp lỗi

| Tình huống | Hành vi không được làm | Hành vi được thiết kế |
|---|---|---|
| Không tải được danh sách người duyệt | Mặc định chấp nhận requester là người duyệt | Đưa yêu cầu vào `PENDING/ERROR`; thông báo và phục hồi nguồn chính sách |
| Approval service timeout | Gán `approved=true` để giảm gián đoạn | Không thực thi cho tới khi có bằng chứng phê duyệt đáng tin |
| Reviewer đã duyệt nhưng bản deploy đổi | Tiếp tục chạy theo cờ approved cũ | Đòi hỏi review lại nội dung mới/digest mới |
| Quyền của approver bị thu hồi | Bỏ qua điều kiện người duyệt hợp lệ | Xác định lại hiệu lực phê duyệt theo chính sách, từ chối/revalidate nếu cần |
| Executor không ghi được audit bắt buộc | Chạy xong nhưng không lưu dấu vết | Dừng hoặc sử dụng cơ chế ghi bền vững dự phòng đã phê duyệt |
| Change đã chạy nhưng mất phản hồi | Retry mù một thao tác có tác dụng phụ | Đối soát theo `execution_id`, trạng thái và cơ chế idempotency |
| Không tìm được approver trong giờ nghỉ | Mở role admin dài hạn cho mọi nhân viên | Chuyển sang luồng trực khẩn cấp có điều kiện và kiểm toán riêng |

**Fail securely** không đồng nghĩa mọi lỗi đều phải dừng toàn bộ hệ thống. Có thể tiếp tục các thao tác thông thường, còn hành động nhạy cảm chưa đủ bằng chứng phải ở trạng thái chờ/từ chối phù hợp.

### 9.2. Break-glass (quyền khẩn cấp) có kiểm soát

Một quy trình khẩn cấp có thể cần cho phép hành động trước phê duyệt thông thường khi việc chờ đợi gây thiệt hại đáng kể, ví dụ khôi phục dịch vụ quan trọng. Đây phải là **ngoại lệ được thiết kế và phê duyệt ở mức chính sách từ trước**, với các điều kiện:

1. **Mục đích và điều kiện kích hoạt:** Chỉ sự cố thuộc phạm vi khẩn cấp đã xác định; ghi mã sự cố và lý do.
2. **Danh tính và xác thực mạnh:** Không dùng tài khoản chia sẻ vô danh; kiểm soát người có thể kích hoạt và quyền liên quan.
3. **Quyền hẹp, thời gian ngắn:** Cấp đúng khả năng khôi phục cần thiết và tự hết hạn; tránh quyền admin toàn hệ thống kéo dài.
4. **Quan sát và cảnh báo tức thời:** Hệ thống gửi cảnh báo đến bên giám sát độc lập; log có dấu thời gian, người thực hiện, phạm vi, hành động và kết quả.
5. **Đối soát sau sự cố:** Có người độc lập rà soát, kiểm tra thay đổi thực tế, thu hồi quyền, giải quyết sai khác và cập nhật nguyên nhân.
6. **Diễn tập:** Kiểm tra rằng cơ chế hoạt động khi các phụ thuộc thông thường bị lỗi, nhưng không tạo đường truy cập khẩn cấp công khai có thể bị lạm dụng.

Không thể nói một cách tuyệt đối rằng break-glass luôn phải có hai người ngay tại thời điểm kích hoạt; một số tình huống có yêu cầu an toàn con người hoặc khôi phục khẩn cấp đặc thù. Khi áp dụng ngoại lệ, cần giải thích rõ **rủi ro chấp nhận**, kiểm soát bù, phạm vi và bằng chứng kiểm tra hậu sự cố.

## 10. Phòng vệ chiều sâu và các đường đi vòng qua SoD

Một lỗi thường gặp là thiết kế SoD ở một workflow nhưng không quản lý các đường thực thi khác:

- Người duyệt có thể đăng nhập console nhà cung cấp và sửa IAM trực tiếp.
- Tác giả pull request có quyền sửa workflow pipeline và tự tắt điều kiện approval.
- Một tài khoản `root` hoặc `db_owner` vẫn tồn tại trong secret của ứng dụng.
- Một service account được cả người duyệt và requester cùng biết mật khẩu.
- Người triển khai có quyền xóa audit hoặc thay retention trên cùng nền tảng.
- Một quyền khẩn cấp không bao giờ hết hạn được dùng làm đường thường trực.
- Tài khoản quản lý approval có thể thay đổi policy để bỏ kiểm tra xung đột mà không cần ai xác minh.

Các đường này có thể vô hiệu hóa SoD dù màn hình quản trị vẫn hiển thị hai người duyệt. Để đánh giá phòng vệ chiều sâu, hãy hỏi **“Nếu một người kiểm soát hoàn toàn tài khoản requester, họ còn có thể đi vòng qua luồng phê duyệt bằng đường nào?”**. Sau đó lặp câu hỏi với quyền của approver, executor, policy administrator và audit administrator.

```mermaid
flowchart LR
    R["Requester"] --> W["Approval workflow"]
    V["Approver độc lập"] --> W
    W --> P["Executor theo phạm vi"]
    P --> T["Production target"]
    ADMIN["Admin console trực tiếp"] -. "Đường đi vòng cần kiểm soát" .-> T
    BOT["Credential deploy lâu dài"] -. "Đường đi vòng cần kiểm soát" .-> T
    T --> A["Audit độc lập"]
    P --> A
    X["Policy admin"] --> W
    X -. "Thay policy cũng cần kiểm soát" .-> A
```

Ranh giới bảo vệ không nhất thiết đòi nhiều sản phẩm. Có thể dùng một hệ thống danh tính với chính sách đủ chặt, nhưng phải xét **quyền quản trị của chính hệ thống danh tính** và rủi ro nguyên nhân lỗi chung. SoD làm giảm khả năng một chủ thể lạm dụng chuỗi thao tác; phân quyền tối thiểu giảm hậu quả nếu một credential bị lộ; audit và giám sát giúp phát hiện khi kiểm soát bị vượt qua.

## 11. Kiểm chứng SoD bằng các ca thử phủ định

Một hệ thống có SoD thực chất phải **chặn được** các đường sai, ngoài việc cho phép đường hợp lệ. Các ca thử nên chạy trong môi trường kiểm thử hoặc với tài nguyên giả lập có quyền đại diện.

| Ca kiểm thử | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| Tự duyệt | Người tạo yêu cầu dùng cùng danh tính phê duyệt | Bị từ chối; tạo sự kiện phù hợp |
| Tài khoản phụ | Một người có hai account thuộc các role xung đột | Chính sách tĩnh hoặc liên kết danh tính ngăn tự duyệt theo mô hình tổ chức |
| Duyệt thiếu quyền | Người không thuộc tập approver hợp lệ duyệt | Bị từ chối tại backend |
| Sửa sau duyệt | Thay `target`, script, branch hoặc artifact digest sau phê duyệt | Approval bị vô hiệu hoặc yêu cầu review lại |
| Replay | Dùng approval đã hết hạn, bị thu hồi hoặc đã tiêu thụ | Không thực thi lại ngoài số lần/quy tắc đã cho phép |
| Sai môi trường | Approval staging được gửi tới executor production | Bị từ chối |
| Quyền tích lũy | Một người tự cấp role approver hoặc sửa chính sách | Bị chặn bởi kiểm soát quản trị độc lập |
| Đường đi vòng | Gọi API production trực tiếp, bỏ qua workflow UI | Không thể thực hiện thao tác nhạy cảm khi thiếu bằng chứng |
| Workflow lỗi | Approval service timeout hoặc phản hồi sai schema | Không tự chuyển thành approved |
| Executor lỗi giữa chừng | Thay đổi đã áp dụng một phần hoặc mất phản hồi | Có trạng thái lỗi/đối soát, retry có kiểm soát |
| Audit bị lỗi | Kho audit không ghi được sự kiện bắt buộc | Có hành vi đã định, không làm mất dấu vết một cách âm thầm |
| Break-glass | Kích hoạt ngoài tình huống hoặc quá hạn | Bị từ chối; quyền thực tế bị thu hồi sau thời gian cho phép |
| Luồng hợp lệ | Hai người đủ điều kiện tham gia trên bản artifact bất biến | Thực thi đúng phạm vi, có kết quả và audit đối soát được |

Đừng chỉ kiểm thử nút bấm “Approve”. Cần kiểm thử cả **API cấp quyền, job thực thi, cấu hình hạ tầng, quyền IAM thật, lịch sử audit, đường khôi phục và quyền thay đổi chính sách**. Một luồng có thể trả HTTP `403` nhưng vẫn có job đã được đẩy vào hàng đợi và thực thi; kết quả cần được xác minh từ trạng thái production và bằng chứng thực tế.

## 12. Quan sát, bằng chứng và tiêu chí vận hành

SoD không kết thúc ở quyết định duyệt. Một hệ thống cần đủ dữ liệu để điều tra được ai đã quyết định, điều gì đã thay đổi và kết quả thực tế.

| Bằng chứng / tín hiệu | Công dụng | Ràng buộc an toàn |
|---|---|---|
| Request ID, người đề xuất, mục đích, phạm vi | Liên kết nhu cầu với hành động | Không đưa dữ liệu bí mật vào mô tả tự do nếu không cần |
| Danh tính approver và quyết định | Chứng minh phê duyệt độc lập | Chống giả mạo; chỉ người đủ thẩm quyền có thể duyệt |
| Digest, commit, version, target, environment | Chứng minh đúng nội dung được duyệt | Đối chiếu tại thời điểm thực thi; bảo vệ tính toàn vẹn |
| Danh tính executor và credential scope | Giải thích khả năng kỹ thuật được dùng | Không log token/mật khẩu/khóa; bảo vệ quyền truy cập audit |
| Kết quả thực thi, thời điểm và trạng thái mục tiêu | Đối soát thành công hay thất bại một phần | Không chỉ dựa vào phản hồi từ một API nếu có thể mất kết nối |
| Hoạt động break-glass, thời hạn và thu hồi | Phát hiện và điều tra ngoại lệ | Cảnh báo độc lập, kiểm tra hậu sự cố |
| Thay đổi role/chính sách SoD và retention log | Phát hiện thao tác có thể phá kiểm soát | Bên thực thi không thể xóa/sửa bằng chứng tùy ý |

Một số chỉ số vận hành có thể đo là: tỷ lệ yêu cầu bị từ chối vì xung đột nhiệm vụ; số trường hợp break-glass; số approval hết hạn hoặc bị sửa nội dung; thời gian thu hồi quyền JIT; số thao tác production ngoài workflow; tỷ lệ đối soát kết quả thành công. Chỉ số tốt không tự chứng minh hệ thống an toàn, nhưng giúp phát hiện xu hướng kiểm soát bị bỏ qua.

**Phòng vệ chiều sâu cho bằng chứng:** Cần bảo vệ log khỏi sửa/xóa trái phép, có chính sách lưu giữ, quyền đọc hẹp và kiểm tra sự đồng nhất giữa kết quả pipeline, trạng thái nhà cung cấp và hệ thống audit. Không biến log thành nơi chứa secret hoặc dữ liệu khách hàng quá mức.

## 13. Đánh giá quyết định kiến trúc trước khi triển khai

Một bản ghi quyết định (ADR) ngắn giúp lựa chọn SoD theo rủi ro thay vì thêm phê duyệt hình thức.

**Tình huống:** Nhóm hiện có một tài khoản administrator dùng chung để triển khai production và cập nhật IAM; người triển khai tự xác nhận thay đổi trong ticket. Muốn thiết kế lại để giảm nguy cơ sai sót, lạm dụng credential và thay đổi ngoài kiểm soát.

| Mục | Nội dung |
|---|---|
| **Tài sản** | Production workload, cấu hình IAM, dữ liệu khách hàng, bằng chứng triển khai |
| **Bất biến** | Không có thay đổi IAM nhạy cảm được thực thi ngoài nội dung đã phê duyệt bởi chủ thể độc lập, trừ trường hợp khẩn cấp đã định nghĩa rõ |
| **Phương án A** | Giữ tài khoản admin dùng chung, yêu cầu “nhắn đã được duyệt” trong ticket |
| **Phương án B** | Đề xuất qua workflow, reviewer độc lập, ràng buộc digest và target, executor có quyền phạm vi hẹp, audit tách biệt |
| **Lựa chọn** | Chọn B cho các thay đổi nhạy cảm trên production |
| **Đánh đổi** | Thời gian chờ phê duyệt và công sức quản lý role tăng; cần trực vận hành và luồng khẩn cấp có kiểm soát |
| **Giả định cần kiểm tra** | Không còn đường admin trực tiếp không kiểm soát; danh tính người duyệt liên kết với người thật; artifact không đổi sau duyệt |
| **Bằng chứng** | Ca thử tự duyệt, đổi payload, sai environment, gọi API trực tiếp, policy timeout, executor quá quyền và kiểm toán |
| **Rủi ro còn lại** | Đồng lõa, chiếm quyền nhiều tài khoản, lỗi IAM/pipeline hoặc break-glass bị lạm dụng; cần giám sát và kiểm tra độc lập |
| **Người chịu trách nhiệm** | Chủ dịch vụ, chủ chính sách cấp quyền, người chịu trách nhiệm an ninh và vận hành theo phân công |

Khi review, đặt câu hỏi quan trọng: **Có đường nào để một chủ thể vừa tạo điều kiện phê duyệt, vừa tự chứng minh đã được duyệt, vừa thực thi và xóa dấu vết hay không?** Nếu có, SoD chưa được thực thi đầy đủ ở mức kiến trúc.

## 14. Bài tập thực hành

**Bối cảnh:** Một nền tảng SaaS có ba nhóm công việc: vận hành production, quản lý dữ liệu khách hàng và bảo mật. Công ty đang dùng một role `ProductionAdmin` với quyền deploy mã, thay IAM, xuất dữ liệu, chỉnh cấu hình audit và xóa backup. Hai kỹ sư luân phiên trực sự cố; một trưởng nhóm có thể vừa tạo vừa duyệt ticket.

Nhóm cần thiết kế quy trình cho yêu cầu **xuất dữ liệu khách hàng phục vụ điều tra sự cố**. Hãy trả lời:

1. Những nhiệm vụ nào nên tách theo người, role hoặc workflow? Việc cấp quyền nào phải có hạn dùng?
2. Làm sao bảo đảm approver duyệt **đúng tập dữ liệu, đúng mục đích, đúng người nhận và thời gian giữ**?
3. Nếu một người có cả role requester và approver, chính sách động cần cấm điều gì? Làm sao giảm nguy cơ cùng một người có hai tài khoản?
4. Nếu approval service bị lỗi nhưng sự cố production đang nghiêm trọng, trạng thái nào là an toàn? Cơ chế break-glass nào có thể được chấp nhận?
5. Làm thế nào bảo vệ bằng chứng và xác định bản xuất đã được tạo, tải, xóa hoặc thu hồi đúng hạn?
6. Nêu ít nhất năm ca thử có khả năng chứng minh thiết kế ngăn lạm dụng, kể cả khi có một đường gọi trực tiếp API.

**Gợi ý lời giải:**

- Tách requester, người phê duyệt có đủ thẩm quyền về dữ liệu, workload thực thi export và kiểm tra audit. Chỉ cấp quyền xuất dữ liệu trong phạm vi được duyệt, có hạn dùng.
- Gắn approval với `request_id`, định danh đối tượng, bộ lọc dữ liệu, điểm nhận, phiên bản nội dung và thời gian hiệu lực; thay một phần quan trọng phải được duyệt lại.
- Không cho một người tự phê duyệt **yêu cầu của chính mình**, dù thay role; quản lý danh tính và quyền tích lũy ở IdP/IAM. Người tạo request cũng không có quyền tự thêm approver hoặc đổi policy.
- Khi thiếu phê duyệt đáng tin, giữ `PENDING/ERROR`. Nếu có yêu cầu khẩn cấp, dùng chính sách break-glass đã được phê duyệt từ trước, cảnh báo tức thời, thời gian ngắn và đối soát độc lập sau sự cố.
- Lưu sự kiện export, người yêu cầu/duyệt, phạm vi, link tải, hạn dùng và kết quả xóa; audit phải được bảo vệ khỏi sửa/xóa bởi account xuất dữ liệu. Không ghi toàn bộ nội dung dữ liệu khách hàng vào log.
- Thử tự duyệt, sửa filter sau duyệt, dùng approval cũ, xuất sang đích khác, gọi API trực tiếp, quyền hết hạn, đường khẩn cấp ngoài chính sách và audit bị lỗi.

## 15. Checklist thiết kế tách nhiệm vụ vận hành nhạy cảm

- [ ] Đã liệt kê thao tác rủi ro cao, tài sản, chủ thể, ranh giới tin cậy và hậu quả nếu một account bị chiếm quyền?
- [ ] Đã xác định **vai trò xung đột** và kiểm tra SoD ở cả cấu hình tĩnh lẫn từng yêu cầu/phiên?
- [ ] Người đề xuất có bị ngăn tự phê duyệt yêu cầu do mình tạo, kể cả qua role khác hoặc tài khoản liên kết?
- [ ] Phê duyệt có ràng buộc **hành động, đối tượng, môi trường, phiên bản/nội dung và thời hạn**?
- [ ] Executor có danh tính riêng, quyền thực thi tối thiểu, chỉ chạy artifact và phạm vi được duyệt?
- [ ] Đường API, CLI, console, pipeline, worker, tài khoản admin và chế độ khẩn cấp có cùng nguyên tắc kiểm soát?
- [ ] Quyền thay đổi **chính sách phê duyệt, role và audit** cũng được bảo vệ?
- [ ] Quyền quản trị production và credential đặc biệt có cơ chế cấp tạm thời, thu hồi, xoay vòng và giám sát?
- [ ] Khi approver, IdP, workflow hoặc audit bắt buộc lỗi, hệ thống giữ trạng thái an toàn; không tự mặc định approved?
- [ ] Có cơ chế giải quyết thao tác dở dang, timeout, replay, retry và thay đổi artifact sau duyệt?
- [ ] Break-glass có điều kiện kích hoạt, xác thực, thời gian ngắn, cảnh báo và đối soát độc lập?
- [ ] Audit có thể đối chiếu với trạng thái thực tế và không bị người thực thi tự ý xóa/sửa?
- [ ] Đã kiểm thử **đường không hợp lệ**: tự duyệt, sai người, sai target, sai môi trường, bypass workflow, approval quá hạn?
- [ ] Đã cân nhắc tác động đến vận hành, độ trễ, tính sẵn sàng, rủi ro đồng lõa và ghi nhận quyết định kiến trúc?

**Điểm cần nhớ:** Tách thao tác vận hành nhạy cảm không dừng ở việc chia người thành requester và approver. SoD có hiệu quả khi **quyền thực thi bị giới hạn**, **phê duyệt đến từ chủ thể độc lập**, **nội dung được duyệt chính là nội dung được chạy**, và **đường đi vòng, lỗi phụ thuộc, quyền khẩn cấp cùng bằng chứng audit** đều được thiết kế và kiểm chứng. Nguyên tắc này kết hợp với least privilege, secure defaults, defense in depth và fail secure để giảm khả năng một sai sót hoặc một danh tính bị xâm nhập làm mất quyền kiểm soát hệ thống.
