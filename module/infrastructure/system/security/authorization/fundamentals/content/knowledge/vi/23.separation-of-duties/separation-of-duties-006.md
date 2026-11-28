# Approval và execution tách nhau: phân tách phê duyệt với thực thi trong authorization

## Mục tiêu học tập

Trong một hệ thống có thao tác nhạy cảm, người có thể **đề nghị** thay đổi không nên mặc nhiên được **phê duyệt** đề nghị đó. Ngay cả khi đã được phê duyệt, thao tác **thực thi** cũng không phải quyền chung cho mọi người hoặc mọi dữ liệu. Phải xác minh người thực thi, đúng nội dung đã phê duyệt, đúng tài nguyên, đúng tenant, đúng thời điểm và trạng thái hiện hành.

**Separation of Duties (SoD)** là nguyên tắc **phân tách nhiệm vụ** để một chủ thể không thể đơn phương hoàn thành toàn bộ chuỗi hành động nhạy cảm khi chính sách đòi hỏi kiểm soát độc lập. Chủ đề **“Approval và execution tách nhau”** đi sâu vào ranh giới giữa **quyết định phê duyệt** và **quyền thực hiện thay đổi**: chúng là hai hành động riêng, có principal, permission, thời điểm và bằng chứng riêng.

Bài thuộc chương **Separation of duties** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết hợp mô hình **subject–action–resource–context**, RBAC, ABAC, quyền theo đối tượng/tenant, kiểm tra server-side, quản lý policy, kiểm toán và kiểm thử lỗi truy cập.

Học xong, bạn có thể:

1. Giải thích khác nhau giữa **requester/maker**, **approver/checker** và **executor/doer**.
2. Phân biệt **static SoD** (chặn tổ hợp role) với **dynamic/transaction SoD** (chặn cùng chủ thể ở các bước trên một giao dịch).
3. Viết policy tách `propose`, `approve` và `execute` bằng canonical action cụ thể.
4. Gắn approval với **tenant, resource, action, người tham gia, nội dung đề xuất, phiên bản và thời hạn**.
5. Thực thi qua PEP/PDP/PIP và transaction guard, kiểm tra lại điều kiện trước khi commit.
6. Chống self-approval, self-execution khi policy cấm, approval replay, TOCTOU, stale cache và confused deputy qua worker.
7. Thiết kế ma trận kiểm thử không chỉ dựa trên HTTP status mà còn xác minh **không có side effect trái quyền**.

## 1. Tách approval và execution nghĩa là gì?

Giả sử nền tảng học tập có một **điều chỉnh điểm đã chốt**. Điểm đã công bố cần thủ tục thay đổi minh bạch:

```text
Bước 1 — PROPOSE:
  Giảng viên An đề nghị sửa điểm học viên từ 7.5 lên 8.5.

Bước 2 — APPROVE:
  Quản lý học vụ Bình kiểm tra và duyệt đúng đề nghị đó.

Bước 3 — EXECUTE:
  Nhân viên vận hành Chi áp dụng thay đổi đã duyệt,
  sau khi xác minh quyền và trạng thái hiện hành.
```

Đây là ví dụ **ba vai trò tách biệt** (*maker–checker–executor*). Nhưng không phải tổ chức nào cũng cần ba người cho mọi thao tác.

| Mô hình | Người đề xuất | Người phê duyệt | Người thực thi | Mức tách biệt |
| --- | --- | --- | --- | --- |
| **Hai người (maker–checker)** | An | Bình | An, sau khi Bình duyệt | An không tự duyệt; An có thể thực thi nếu policy cho phép |
| **Ba người** | An | Bình | Chi | Cấm cùng một người làm hai/ba nhiệm vụ trong giao dịch |
| **Quorum** | An | Bình và Chi | Người thực thi được cấp quyền riêng | Cần nhiều approver độc lập theo số phiếu/điều kiện |
| **Phê duyệt có điều kiện** | An | Bình | Một service được ủy nhiệm trong phạm vi đề nghị | Service không được vượt scope hoặc chạy vô hạn |

**Điểm quan trọng:** “approval và execution tách nhau” không nhất thiết đồng nghĩa luôn phải có ba tài khoản. Nó có nghĩa **hai hành động và hai kiểm soát quyền phải độc lập về semantics**; khi policy yêu cầu người phê duyệt **khác** người thực thi, phải kiểm tra ràng buộc danh tính đó. Khi policy cho phép maker tự execute sau checker độc lập, phải ghi rõ điều kiện.

### Authentication không thay authorization

Một session hợp lệ chỉ chứng minh người đang đăng nhập là ai. Nó không tự chứng minh người đó được `grade:approve_correction` hoặc `grade:apply_correction`, càng không chứng minh approval gắn đúng giao dịch.

## 2. Vì sao không nên gộp “approve và execute” thành một quyền?

Cách sai thường gặp:

```ts
// SAI: đã có role admin thì vừa duyệt vừa ghi kết quả.
if (user.isAdmin) {
  await approveProposal(proposalId);
  await applyGradeChange(proposalId);
}
```

Rủi ro:

- **Tự phê duyệt:** người tạo đề nghị tự tạo chứng cứ được duyệt.
- **Thiếu kiểm soát độc lập:** một người có cả hai role thực hiện toàn bộ giao dịch.
- **Gán sai nội dung:** approval chỉ nói “đã duyệt” nhưng thay giá trị khác.
- **Dùng sai tenant/tài nguyên:** approval của khóa học A áp lên khóa học B.
- **Thực thi với quyền đã hết hạn:** role hoặc approval bị thu hồi trước commit.
- **Lạm dụng service account:** executor service có quyền DB rộng hơn người được ủy nhiệm.
- **Audit không phân biệt:** log “approved=true” không biết ai duyệt, ai thực thi, thay đổi nào được áp dụng.

Nên tách rõ canonical action:

```text
grade:propose_correction
grade:approve_correction
grade:reject_correction
grade:revoke_approval
grade:apply_correction
grade:read_correction_history
```

**Được quyền approve không tự đồng nghĩa có quyền execute**, và ngược lại. Một người có role thực thi vẫn phải có **approval hợp lệ cho giao dịch cụ thể**.

## 3. Subject–action–resource–context ở từng bước

Một permission phải được xét trong ngữ cảnh của **lần thực hiện action**.

| Bước | Subject | Action | Resource | Context cần xem |
| --- | --- | --- | --- | --- |
| Tạo đề nghị | Giảng viên An | `grade:propose_correction` | Enrollment/grade thuộc course 42 | An được phân công, trạng thái đã chốt, lý do hợp lệ |
| Duyệt | Quản lý Bình | `grade:approve_correction` | Proposal P-77 và enrollment đích | Bình có quyền ở course/tenant, khác maker, proposal còn submitted |
| Thực thi | Người vận hành Chi | `grade:apply_correction` | Proposal P-77, enrollment đích | Chi có quyền execute, khác checker theo policy, approval đúng nội dung/phiên bản/chưa hết hạn |
| Thu hồi | Người đủ thẩm quyền | `grade:revoke_approval` | Approval A-77 | Trạng thái chưa applied, scope và lý do thu hồi |
| Xem lịch sử | Auditor | `grade:read_correction_history` | Audit records | Phạm vi tenant, dữ liệu nhạy cảm và field permission |

Trong mỗi bước, **resource không chỉ là ID**: phải kiểm tra tenant, quan hệ đối tượng, trạng thái, owner/assignment và các điều kiện ABAC.

### Quyết định approval không phải quyết định authorization vĩnh viễn

Approval là **bằng chứng workflow** cho một thay đổi được chấp thuận. Authorization là **quyết định hiện tại** xem một actor có thể thực hiện một action trên resource/context. Một approval hợp lệ chưa đủ nếu:

- Executor không có permission `grade:apply_correction`.
- Executor chính là approver trong policy cấm tự duyệt–tự thực thi.
- Proposal/grade đã thay đổi so với nội dung được duyệt.
- Giao dịch chuyển tenant hoặc resource không còn thuộc scope.
- Approval bị revoke/expire/consume.
- Việc ghi vi phạm invariants mới tại thời điểm commit.

## 4. Static SoD và Dynamic SoD

**Static Separation of Duties (SSD)** hạn chế **tổ hợp vai trò** được gán cho một principal. Ví dụ policy có thể cấm một user đồng thời giữ role `payment_approver` và `payment_executor`.

**Dynamic Separation of Duties (DSD)** hạn chế **vai trò/action được kích hoạt hoặc thực hiện trong cùng phiên/giao dịch**. Một user có thể giữ hai permission vì nhu cầu vận hành, nhưng không được duyệt rồi thực thi **cùng yêu cầu** nếu policy cấm.

| Hình thức | Kiểm tra ở đâu? | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- | --- |
| SSD — role assignment | IAM/PAP khi gán role | Không cấp cả approver và executor cho một tài khoản | Giảm rủi ro từ gốc nhưng có thể khó vận hành |
| DSD — role activation | Khi kích hoạt role/session | Không cho kích hoạt hai vai trò xung đột cùng phiên | Cần biết role thực sự được dùng |
| Transaction-level SoD | PDP/PEP theo proposal/approval | `approverId != executorId` cho P-77 | Cần binding và identity đã xác minh |
| Multi-party approval | Workflow/quorum | Hai approver khác nhau phải chấp thuận | Không đếm hai session của cùng người |
| Policy-independent reviewer | Governance review | Reviewer không phải proposer, không phải beneficiary | Có thể cần xét xung đột lợi ích |

**Không chỉ xem role:** một người có hai tài khoản, shared account hoặc identity mapping không đầy đủ có thể phá giả định độc lập. Nếu hệ thống yêu cầu độc lập theo **con người thực**, cần quy tắc quản lý định danh và chống tài khoản dùng chung; so sánh hai chuỗi user ID chỉ là điều kiện kỹ thuật tối thiểu.

### Không phải mọi action đều cần SSD

Tổ chức nhỏ có thể cho phép một người giữ cả role maker và executor để bảo đảm vận hành, nhưng yêu cầu **checker độc lập cho từng transaction**. Chính sách phải thể hiện sự lựa chọn; không tự thiết lập ngưỡng khắt khe hay lỏng hơn mà không có căn cứ nghiệp vụ.

## 5. State machine của quy trình đề nghị–duyệt–thực thi

Luồng có trạng thái rõ giúp tránh endpoint “update status” bỏ qua action và approval.

```mermaid
flowchart TD
    D[Draft] -->|submit| S[Submitted]
    S -->|reject| R[Rejected]
    S -->|approve đúng scope| A[Approved]
    S -->|withdraw| W[Withdrawn]
    A -->|revoke| V[Revoked]
    A -->|expiry| E[Expired]
    A -->|execute với guard| C[Applied]
    A -->|resource/policy conflict| K[Conflict / Needs re-review]
    K -->|new proposal| D
    C --> X[Audit + outbox, không replay]
```

Một state machine không đủ nếu user được tùy ý gửi:

```http
PATCH /grade-corrections/P-77
{"status":"applied"}
```

và repository lưu nguyên dữ liệu. Các chuyển trạng thái nhạy cảm cần **canonical action riêng** cùng PEP; state transition chỉ xảy ra trong domain service được bảo vệ.

### Chuyển trạng thái theo quyền

| From | To | Action | Chủ thể hợp lệ theo ví dụ |
| --- | --- | --- | --- |
| Draft | Submitted | `grade:propose_correction` | Maker được phân công |
| Submitted | Approved | `grade:approve_correction` | Checker độc lập, đủ quyền |
| Submitted | Rejected | `grade:reject_correction` | Checker đủ quyền |
| Approved | Revoked | `grade:revoke_approval` | Người có quyền thu hồi, trước khi applied |
| Approved | Applied | `grade:apply_correction` | Executor có quyền, approval và resource vẫn hợp lệ |
| Applied | Applied lần hai | Không phải chuyển trạng thái mới | Bị chặn bởi idempotency/consumed state |

## 6. Hai quy tắc “khác người” phải được viết rõ

Có nhiều cặp danh tính:

```text
requesterId = ai tạo đề nghị
approverId  = ai phê duyệt
executorId  = ai áp thay đổi
beneficiaryId = ai hưởng lợi hoặc bị tác động
```

Các điều kiện thường được dùng:

```text
approverId != requesterId
executorId != approverId
executorId != requesterId  // CHỈ nếu policy đòi ba người độc lập
approverId != beneficiaryId // khi policy coi đây là xung đột lợi ích
```

**Không biến quy tắc phụ thuộc nghiệp vụ thành mặc định của mọi tổ chức.** Ví dụ:

- Maker–checker hai người: `approverId != requesterId`, maker có thể execute.
- Ba vai trò độc lập: mọi cặp `requester/approver/executor` đều khác.
- Thao tác hoàn tiền: người duyệt còn có thể phải khác **người nhận tiền**, kể cả không phải maker.
- Hành động quản trị policy: người viết rule không nên tự approve/publish rule đó khi policy yêu cầu independent review.

Ở ví dụ chính của bài, ta chọn **ba người độc lập** để minh họa quy trình rủi ro cao. Những bài toán khác cần policy cụ thể.

### “Khác role” không chứng minh “khác người”

Hai role khác nhau có thể cùng gán vào một user. Không thể viết:

```ts
// Sai: có hai role không chứng minh hai người độc lập.
if (roles.has("approver") && roles.has("executor")) {
  return "safe_two_person_control";
}
```

Cần ID người thực sự tham gia, nguồn xác thực, quan hệ với proposal và permission của mỗi bước.

## 7. Approval phải được bind vào giao dịch cụ thể

Approval không phải cờ `approved=true` dùng chung. Mỗi approval cần đủ thông tin chứng minh **điều gì được duyệt**.

```text
Approval A-77:
  proposalId: P-77
  action: grade:apply_correction
  tenantId: tenant-A
  courseId: course-42
  enrollmentId: enrollment-19
  requesterId: teacher-An
  approverId: manager-Binh
  proposedGrade: 8.5
  baseEnrollmentVersion: 14
  proposalRevision: 3
  status: approved
  expiresAt: 2026-12-02T00:00:00Z
  policyVersion: grade-correction-v4
```

Những yêu cầu phải bị chặn:

| Yêu cầu áp approval A-77 | Vì sao sai? |
| --- | --- |
| Áp lên `enrollment-20` | Sai resource |
| Áp điểm mới `10` | Sai nội dung phê duyệt |
| Áp trên tenant B | Sai tenant |
| Đổi action thành `grade:delete` | Sai action |
| Dùng sau khi version enrollment là 15 | Bản dữ liệu đã đổi |
| Dùng proposal khác nhưng cùng điểm 8.5 | Sai proposal |
| Approval đã bị revoked hoặc consumed | Không còn hiệu lực |
| Checker chính là executor khi policy cấm | Vi phạm SoD ở execution |
| Executor không có role `grade_operator` | Không có permission execute |

Đối với thay đổi nhiều trường, nên bind **tập trường được thay, giá trị trước/sau, đơn vị, phiên bản, người thụ hưởng** hoặc hash canonical của payload bất biến được review. Hash chỉ bảo vệ binding khi source proposal không thể bị sửa trái quyền; **hash không tự chứng minh thẩm quyền**.

### “Lý do có mặt” không chứng minh lý do đúng

Client có thể nhập `reason="Sửa nhập sai điểm"`. Chuỗi lý do có thể là dữ liệu audit, nhưng không tự trở thành bằng chứng pháp lý/nghiệp vụ. Nếu approval cần xác thực lý do, phải có reviewer/ticket/workflow có thẩm quyền.

## 8. Policy theo tenant và đối tượng

Một approval thuộc tenant A không được sử dụng cho tài nguyên tenant B, ngay cả khi cùng user có role cao ở A.

```text
actor có role grade_operator tại tenant-A
proposal thuộc tenant-A
approval thuộc tenant-A
enrollment thực tế thuộc tenant-B
=> DENY
```

**Tenant authoritative của enrollment** phải lấy từ backend. `tenantId` trong header/path/body là mục tiêu request, không tự tạo quyền.

Kiểm tra cần nối:

```text
proposal.tenantId == enrollment.tenantId
approval.tenantId == enrollment.tenantId
actor.membershipTenantId == enrollment.tenantId
proposal.enrollmentId == enrollment.id
approval.enrollmentId == enrollment.id
approval.proposalId == proposal.id
```

Nếu có sharing xuyên tenant thật sự, phải có **policy ngoại lệ tường minh** về principal, scope, action, thời hạn và quyền của bên nguồn/đích, chứ không bỏ qua các so sánh tenant.

### Resource ownership khác quyền duyệt

Giảng viên là owner course không có nghĩa họ được phê duyệt yêu cầu điểm của chính mình. Role tenant admin cũng không mặc nhiên được xem mọi điểm hoặc override SoD. Chính sách có thể yêu cầu **quản lý học vụ được phân công với course**, không chỉ có tên role giống nhau.

## 9. Multi-approver, quorum và thứ tự phê duyệt

Đối với thao tác rủi ro cao, một checker có thể chưa đủ. Ví dụ xóa dữ liệu lớn cần **hai approver độc lập**, hoặc phê duyệt theo thứ tự quản lý học vụ rồi bảo mật.

| Mô hình approval | Điều kiện | Rủi ro cần chặn |
| --- | --- | --- |
| Single independent checker | Một người duyệt khác maker | Self-approval |
| 2-of-3 quorum | Hai ID người duyệt khác nhau trong nhóm đủ quyền | Đếm hai phiếu của một người |
| Ordered approvals | Bộ phận A duyệt trước bộ phận B | Bỏ qua bước bắt buộc |
| Role-specific quorum | Cần ít nhất một academic manager và một data steward | Hai người cùng role không đáp ứng yêu cầu |
| Transaction-specific exception | Người được ủy quyền theo case/ticket | Token/ủy nhiệm dùng ngoài scope |

Ví dụ quorum:

```text
countDistinct(
  approvedReviewerIds có quyền hợp lệ,
  không phải maker hoặc executor theo policy,
  approval có binding đúng proposal
) >= 2
```

Đếm theo **distinct verified identity**, không theo số lần gửi request, số dòng approval hay số role. Các phiếu phải có **đúng nội dung proposal và phiên bản**; sau khi proposal đổi thì cần tái duyệt theo policy.

Quorum có thể thay đổi theo mức tác động, giá trị tiền, loại dữ liệu; các ngưỡng do tổ chức phê duyệt chứ không lấy từ client tự khai.

## 10. Nguồn tin cậy: ai phát hành bằng chứng approval?

Cần tách **dữ liệu client đề nghị** và **bằng chứng server chứng nhận**.

| Thuộc tính | Client có thể gửi? | Nguồn để quyết định |
| --- | --- | --- |
| `proposalId` | Có, ID tham chiếu | Proposal store |
| `newGrade` | Có, dữ liệu đề xuất | Đối chiếu proposal bất biến và approval |
| `approved` | Có thể bị client tự thêm | **Không tin**; approval workflow |
| `approverId` | Có thể bị client giả mạo | Session đã xác thực lúc approve, audit store |
| `executorId` | Client có thể tự khai | Session/workload delegation đáng tin |
| `tenantId` | Chỉ là selector | Resource store + membership |
| `courseId/enrollmentId` | ID mục tiêu | DB và quan hệ course–enrollment |
| `role/permission` | Không được tự chứng nhận | IAM/PIP membership theo tenant |
| `approval.status/expiresAt` | Không | Workflow store + server time |
| `approval.policyVersion` | Không | PAP/approval record đáng tin |
| `mfaRecent` | Không | Authentication/session provider |
| `resource.version` | Có thể làm precondition | DB authoritative |
| `transactionId/idempotencyKey` | Có thể là tham chiếu | Server validate binding và state |

Ví dụ request nguy hiểm:

```http
POST /api/grade-corrections/P-77/apply
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "approved": true,
  "approverId": "manager-Binh",
  "mfaVerified": true,
  "newGrade": 10
}
```

**Không được** lấy các field này để công nhận giao dịch. Server nên chỉ nhận những input đã định nghĩa (ví dụ proposal ID và idempotency key), sau đó tải đề nghị, phê duyệt và tài nguyên từ nguồn có thẩm quyền.

## 11. PIP, PDP, PEP và PAP trong chuỗi SoD

| Thành phần | Vai trò |
| --- | --- |
| **PIP — Policy Information Point** | Cung cấp subject membership, role, course/enrollment, proposal, approval, trạng thái/time/version |
| **PDP — Policy Decision Point** | Ra quyết định cho **mỗi** action propose/approve/execute theo policy |
| **PEP — Policy Enforcement Point** | Ngăn action không có Permit tại handler/service/worker/DB, áp transaction guards |
| **PAP — Policy Administration Point** | Quản lý action catalog, xung đột role, SoD rules, quorum, policy version và review |

Quy trình:

```mermaid
sequenceDiagram
    participant M as Maker An
    participant API as API / PEP
    participant PIP as PIP / Stores
    participant PDP as PDP
    participant C as Checker Bình
    participant E as Executor Chi
    participant DB as Transactional DB
    M->>API: Submit proposal P-77
    API->>PIP: Load course + maker permission
    PIP-->>API: Trusted data
    API->>PDP: authorize propose
    PDP-->>API: Permit/Deny
    API->>DB: Create Submitted if Permit
    C->>API: Approve P-77
    API->>PIP: Load current proposal + checker permissions
    API->>PDP: authorize approve + SoD
    PDP-->>API: Permit
    API->>DB: Approved evidence bound to payload/version
    E->>API: Execute P-77
    API->>PIP: Load actor, proposal, approval, enrollment
    API->>PDP: authorize execute + SoD
    PDP-->>API: Permit
    API->>DB: Transaction guard + atomic apply/consume/outbox
    DB-->>API: Applied or Conflict/Denied
```

PDP có thể ở cùng process hoặc dịch vụ riêng. Không được xem một lệnh từ worker là đáng tin chỉ vì nó bắt nguồn từ nội bộ; vẫn cần **workload authentication, actor delegation và scope**.

## 12. Phân biệt phê duyệt nghiệp vụ và quyền thực thi kỹ thuật

Một người duyệt proposal trong workflow tạo **business approval evidence**. Nhưng người chạy code/DB phải có **authorization để thực thi**.

Ví dụ:

```text
Checker có:
  grade:approve_correction
  không có grade:apply_correction

Executor có:
  grade:apply_correction
  không có grade:approve_correction

Worker service account có:
  quyền hạ tầng chạy job/ghi DB,
  nhưng phải kiểm tra ủy nhiệm người thực thi, tenant,
  đúng proposal và policy.
```

Nếu service account có thể thực hiện mọi thay đổi mà không cần evidence, service trở thành **confused deputy**: principal quyền thấp điều khiển một dịch vụ quyền cao để làm điều mình không được phép.

Một cách thiết kế là domain service chỉ cung cấp `applyApprovedCorrection(...)` và **tự guard các điều kiện bảo mật**, thay vì cho mọi caller gọi repository `updateGrade(...)` trực tiếp.

## 13. Data model: proposal, approval và execution

Một mô hình khái niệm:

```text
CorrectionProposal:
  id, tenantId, courseId, enrollmentId
  requesterId, proposedGrade, baseEnrollmentVersion
  status, revision, createdAt, immutablePayloadDigest

ApprovalEvidence:
  id, proposalId, tenantId, enrollmentId
  approverId, approvedGrade, approvedBaseVersion
  status, policyVersion, approvedAt, expiresAt, revision

Execution:
  id, proposalId, executorId, tenantId
  idempotencyKey, startedAt, completedAt, outcome
  appliedEnrollmentVersion, approvalRevision
```

Tách bảng/đối tượng giúp tránh nhầm:

- Proposal **đề nghị thay đổi**.
- Approval **chấp thuận đúng proposal theo policy**.
- Execution **thực sự áp thay đổi** và lưu kết quả.

**Không dùng một cờ `approved: boolean` trong enrollment để đại diện tất cả bằng chứng.** Cần truy xuất được ai duyệt gì, lúc nào, và có quyền gì.

### Schema SQL minh họa

```sql
-- PostgreSQL-style pseudocode; chưa phải migration đầy đủ.
CREATE TABLE grade_correction_proposals (
  tenant_id           TEXT NOT NULL,
  proposal_id         TEXT NOT NULL,
  course_id           TEXT NOT NULL,
  enrollment_id       TEXT NOT NULL,
  requester_id        TEXT NOT NULL,
  proposed_grade      NUMERIC(5,2) NOT NULL,
  base_grade_version  BIGINT NOT NULL,
  status              TEXT NOT NULL,
  revision            BIGINT NOT NULL,
  created_at          TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, proposal_id)
);

CREATE TABLE grade_correction_approvals (
  tenant_id           TEXT NOT NULL,
  approval_id         TEXT NOT NULL,
  proposal_id         TEXT NOT NULL,
  enrollment_id       TEXT NOT NULL,
  approver_id         TEXT NOT NULL,
  proposed_grade      NUMERIC(5,2) NOT NULL,
  base_grade_version  BIGINT NOT NULL,
  status              TEXT NOT NULL,
  approved_at         TIMESTAMPTZ NOT NULL,
  expires_at          TIMESTAMPTZ NOT NULL,
  revision            BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, approval_id),
  FOREIGN KEY (tenant_id, proposal_id)
    REFERENCES grade_correction_proposals(tenant_id, proposal_id)
);
```

Cần bổ sung constraints/status enums, FK theo tenant từ course/enrollment, immutable proposal semantics, role grants, index, idempotency key, approval quorum và audit/outbox theo thiết kế thực tế. Không nên để foreign key chỉ kiểm tra `proposal_id` nhưng bỏ tenant, vì có thể nối nhầm dữ liệu xuyên tenant.

## 14. TypeScript: mô hình principal và transaction

Ví dụ tiếp theo dùng policy **ba người độc lập** cho thay đổi điểm đã chốt. Không áp dụng nguyên xi cho các workflow chỉ yêu cầu hai người.

### 14.1. Kiểu dữ liệu

```ts
type Role =
  | "teacher"
  | "academic_manager"
  | "grade_operator";

type Actor = {
  userId: string;
  tenantId: string;                  // Active tenant membership đã xác minh.
  roles: ReadonlySet<Role>;
  assignedCourseIds: ReadonlySet<string>;
  membershipRevision: number;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  grade: number;
  gradeState: "draft" | "finalized";
  version: number;
};

type Proposal = {
  id: string;
  tenantId: string;
  courseId: string;
  enrollmentId: string;
  requesterId: string;
  proposedGrade: number;
  baseEnrollmentVersion: number;
  status: "submitted" | "approved" | "rejected" | "revoked" | "applied";
  revision: number;
};

type Approval = {
  id: string;
  proposalId: string;
  tenantId: string;
  enrollmentId: string;
  approverId: string;
  requesterId: string;
  approvedGrade: number;
  baseEnrollmentVersion: number;
  proposalRevision: number;
  status: "approved" | "revoked" | "consumed";
  expiresAtMs: number;
  revision: number;
  policyVersion: string;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };

const POLICY_VERSION = "grade-correction-v4";
```

**Contract trust:** kiểu `Actor`, `Enrollment`, `Proposal` và `Approval` trong PDP phải được tạo từ session và PIP/repository tin cậy. Chỉ đổi tên một object `req.body` thành `Approval` không làm nó đáng tin.

### 14.2. Điểm kiểm tra chung

```ts
function sameTransaction(
  proposal: Proposal,
  enrollment: Enrollment,
): boolean {
  return (
    proposal.tenantId === enrollment.tenantId &&
    proposal.courseId === enrollment.courseId &&
    proposal.enrollmentId === enrollment.id &&
    proposal.baseEnrollmentVersion === enrollment.version
  );
}

function validGrade(value: number): boolean {
  // Thang 0-10 chỉ là quy tắc minh họa của bài học.
  return Number.isFinite(value) && value >= 0 && value <= 10;
}
```

Hai hàm này chỉ xử lý các điều kiện cơ bản. Nếu hệ thống có **đơn vị tiền tệ, nhiều trường dữ liệu hoặc danh sách đối tượng**, cần canonical payload/binding và validation tương ứng.

## 15. PDP cho action approval

Một checker có quyền duyệt khi:

- Có role `academic_manager` **trong tenant của enrollment**.
- Được phân công phạm vi khóa học theo policy ví dụ.
- **Không phải requester**.
- Proposal ở trạng thái `submitted` và khớp enrollment/version.
- Giá trị sửa hợp lệ và quy trình chưa bị thu hồi.
- Các điều kiện khác như thời hạn/MFA được áp theo policy thực.

```ts
function decideApprove(
  checker: Actor,
  proposal: Proposal,
  enrollment: Enrollment,
): Decision {
  if (
    checker.tenantId !== enrollment.tenantId ||
    !sameTransaction(proposal, enrollment)
  ) {
    return { effect: "Deny", reason: "WRONG_SCOPE" };
  }

  if (
    !checker.roles.has("academic_manager") ||
    !checker.assignedCourseIds.has(enrollment.courseId)
  ) {
    return { effect: "Deny", reason: "NOT_AUTHORIZED_CHECKER" };
  }

  if (proposal.status !== "submitted") {
    return { effect: "Deny", reason: "NOT_SUBMITTED" };
  }

  if (
    checker.userId === proposal.requesterId ||
    !validGrade(proposal.proposedGrade)
  ) {
    return { effect: "Deny", reason: "SOD_OR_INVALID_CHANGE" };
  }

  if (enrollment.gradeState !== "finalized") {
    return { effect: "Deny", reason: "NOT_FINALIZED" };
  }

  return { effect: "Permit" };
}
```

**Không tin `approverId` do maker gửi.** Checker ID phải đến từ principal đã xác thực khi gọi endpoint approve. Việc approval được lưu thành công phải gắn với **đúng payload, revision và policy version** đã duyệt, không chỉ cập nhật `proposal.status="approved"`.

## 16. PDP cho action execution

Một executor có quyền thực thi khi:

1. Có role `grade_operator` và course assignment hợp lệ **tại tenant resource**.
2. Theo policy ba người, executor khác maker **và** checker.
3. Proposal và approval đều đang hiệu lực.
4. Approval gắn đúng proposal/action/resource/tenant/grade/phiên bản.
5. Enrollment hiện ở trạng thái finalized, chưa bị thay bởi transaction khác.
6. Approval chưa hết hạn/thu hồi/consume.
7. Phiên bản policy áp dụng được xác định và mọi nghĩa vụ bắt buộc đã đáp ứng.

```ts
function decideExecute(
  executor: Actor,
  proposal: Proposal,
  enrollment: Enrollment,
  approval: Approval,
  nowMs: number,
): Decision {
  if (
    executor.tenantId !== enrollment.tenantId ||
    !sameTransaction(proposal, enrollment)
  ) {
    return { effect: "Deny", reason: "WRONG_TENANT_OR_RESOURCE" };
  }

  if (
    !executor.roles.has("grade_operator") ||
    !executor.assignedCourseIds.has(enrollment.courseId)
  ) {
    return { effect: "Deny", reason: "NOT_AUTHORIZED_EXECUTOR" };
  }

  if (
    executor.userId === proposal.requesterId ||
    executor.userId === approval.approverId ||
    proposal.requesterId === approval.approverId
  ) {
    return { effect: "Deny", reason: "SOD_VIOLATION" };
  }

  if (
    proposal.status !== "approved" ||
    approval.status !== "approved" ||
    enrollment.gradeState !== "finalized" ||
    !validGrade(proposal.proposedGrade)
  ) {
    return { effect: "Deny", reason: "INVALID_WORKFLOW_STATE" };
  }

  if (
    approval.proposalId !== proposal.id ||
    approval.tenantId !== proposal.tenantId ||
    approval.enrollmentId !== proposal.enrollmentId ||
    approval.requesterId !== proposal.requesterId ||
    approval.approvedGrade !== proposal.proposedGrade ||
    approval.baseEnrollmentVersion !== proposal.baseEnrollmentVersion ||
    approval.proposalRevision !== proposal.revision ||
    approval.policyVersion !== POLICY_VERSION ||
    nowMs >= approval.expiresAtMs
  ) {
    return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
  }

  return { effect: "Permit" };
}
```

Đây là **PDP minh họa**, giả định phiên bản policy phải trùng `POLICY_VERSION`; một sản phẩm thực tế có thể chọn cơ chế đánh giá lại policy hiện hành hoặc cho phép approval cũ theo rule migration được phê duyệt. Không tự đóng băng toàn bộ quyền bằng việc dùng vô hạn một approval đã được phát hành.

**Lưu ý:** `proposal.revision` và `approval.proposalRevision` phải phản ánh phiên bản payload đang được duyệt. Nếu việc đổi status `submitted → approved` cũng tăng revision, thiết kế phải định nghĩa rõ **content revision khác state revision** để không làm approval vừa phát hành lập tức không hợp lệ. Trong ví dụ, `proposal.revision` được hiểu là **phiên bản nội dung bất biến**, không tăng khi chỉ đổi workflow status.

### Nếu cho maker execute sau approval?

Ở mô hình hai người, bỏ điều kiện `executor.userId !== proposal.requesterId` nhưng **giữ** điều kiện checker khác requester và checker khác executor nếu policy yêu cầu. Không bỏ các kiểm tra binding, tenant và permission execution.

## 17. PEP tại API: không tin cờ “đã duyệt” từ request

Ví dụ endpoint execution:

```ts
async function applyApprovedGradeCorrection(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  // Client chỉ nêu proposal ID; backend quyết định action.
  const proposalId = parseIdentifier(req.params.proposalId);
  if (!proposalId) return res.sendStatus(400);

  let ctx: {
    executor: Actor;
    proposal: Proposal;
    enrollment: Enrollment;
    approval: Approval;
  } | null;

  try {
    // Resolver phải tải source-of-truth, ràng buộc tenant,
    // enrollment/course, active membership, proposal và approval.
    ctx = await correctionContextResolver.loadForExecution(
      session,
      proposalId,
    );
  } catch {
    await auditAuthzUnavailable(req, "AUTHZ_SOURCE_UNAVAILABLE");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideExecute(
    ctx.executor,
    ctx.proposal,
    ctx.enrollment,
    ctx.approval,
    Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "grade:apply_correction", decision.reason);
    return res.sendStatus(403);
  }

  const result = await correctionDomainService.applyWithGuards({
    executorId: ctx.executor.userId,
    tenantId: ctx.enrollment.tenantId,
    proposalId: ctx.proposal.id,
    approvalId: ctx.approval.id,
    expectedApprovalRevision: ctx.approval.revision,
    expectedProposalRevision: ctx.proposal.revision,
    expectedEnrollmentVersion: ctx.enrollment.version,
    expectedMembershipRevision: ctx.executor.membershipRevision,
    requiredAction: "grade:apply_correction",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "applied") return res.sendStatus(503);

  await auditApplied(req, "grade:apply_correction", proposalId);
  return res.sendStatus(204);
}
```

Các hàm repository, parser, authn, audit và kiểu HTTP là **interface minh họa**. Tên `applyWithGuards` cùng các tham số version **không tự thực thi chính sách**. Implementation phải kiểm tra lại các điều kiện trong cơ chế transaction/consistency phù hợp.

### Endpoint approve cũng phải có PEP riêng

Endpoint `POST /proposals/P-77/approve` phải xác thực checker, gọi `decideApprove` rồi ghi approval có khóa/guard. Một executor không được gọi approve chỉ vì họ có permission execute. Tương tự, một checker không được tự gửi request `apply` nếu thiếu quyền và vi phạm SoD.

## 18. Database transaction: đảm bảo Permit vẫn đúng lúc commit

Một authorization check có thể đúng lúc `t1` nhưng sai ở `t3`:

```text
t0: Proposal P-77 approved, checker Bình hợp lệ.
t1: PDP trả Permit cho executor Chi.
t2: Approval bị revoke hoặc role executor bị thu hồi.
t3: Chi cố UPDATE enrollment và đánh dấu proposal applied.
```

Nếu ghi thành công ở `t3` mà không tái xác minh những điều kiện bắt buộc, đây là **TOCTOU — time-of-check/time-of-use**.

### SQL guard một phần

```sql
UPDATE enrollments
SET grade = :approved_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND grade_state = 'finalized'
  AND version = :approved_base_version;
```

Query này chỉ bảo vệ tenant, resource status và version. Nó **chưa kiểm tra** approval, actor role, SoD, proposal status hoặc việc approval đã bị consume.

### Luồng transaction nguyên tử — pseudo-code

```text
BEGIN TRANSACTION
  LOCK proposal P-77 and approval A-77
  LOCK enrollment E-19

  Re-read current:
    - enrollment tenant/course/version/state
    - proposal content, status, revision
    - approval status/expiry/revision, binding
    - executor active membership + role/assignment (theo consistency rule)
    - approver eligibility/revocation nếu policy yêu cầu

  Evaluate same action and SoD on trusted state.
  If not Permit: ROLLBACK (or fail safely).

  UPDATE enrollment.grade, enrollment.version
  UPDATE proposal.status = applied
  UPDATE approval.status = consumed
  INSERT immutable execution record
  INSERT audit/outbox event for successful commit
COMMIT
```

**Không đủ chỉ khóa bảng enrollment** khi approval hoặc role nằm ở hệ thống khác. Nếu nhiều service, cần chiến lược revision/lease, trạng thái *reserved/consuming*, transaction/outbox hoặc saga có giới hạn để kiểm soát hiệu lực. Không được giả định một lần đọc từ remote service luôn phản ánh thu hồi ở thời điểm commit.

### Khi quyền bị thu hồi đồng thời

Chính sách phải xác định **cam kết hiệu lực thu hồi** (ví dụ action nhạy cảm yêu cầu kiểm tra hiện hành tại commit). Các công cụ cache/JWT cần phù hợp với cam kết đó; nếu không, việc gọi PIP trước transaction có thể chưa đủ.

## 19. Approval replay, double execution và idempotency

Khi client timeout, request execute có thể được gửi lại. Queue cũng có thể redeliver message. Nếu không kiểm soát, một approval cho một giao dịch có thể bị dùng **nhiều lần**.

### Nguyên tắc

- Proposal/approval chỉ chuyển `approved → applied/consumed` **một lần**, theo hợp đồng.
- Idempotency key phải gắn **tenant, action, proposal, executor/ủy nhiệm, payload/version**.
- Retry cùng key và cùng payload không tạo thêm execution/event.
- Retry cùng key nhưng payload khác phải bị từ chối/xung đột.
- User không được lấy idempotency key của người khác để vượt quyền xem kết quả.
- Nếu approval đã revoked/expired, không tự coi retry là Permit cho một lần thực thi mới.

```text
idempotency binding:
  tenantId = tenant-A
  action = grade:apply_correction
  proposalId = P-77
  executorId = Chi
  contentRevision = 3
  approvedGrade = 8.5
```

**Idempotency không thay thế authorization.** Nó chặn thực thi lặp, nhưng vẫn cần kiểm tra đúng người/action/resource và status của giao dịch.

### Transactional outbox

Chỉ phát `GradeCorrected` sau khi giao dịch đã commit hợp lệ. Không phát event hoặc email thành công ngay khi PDP trả Permit nếu update DB có thể thất bại hoặc bị rollback.

## 20. Workflow approval không được sửa trực tiếp qua field

Các đường bypass thường xảy ra qua một endpoint chung:

```http
PATCH /api/grade-corrections/P-77
Content-Type: application/json

{
  "status": "approved",
  "approverId": "manager-Binh",
  "applied": true
}
```

Nếu backend lưu nguyên body, một editor/maker có thể tự phê duyệt hoặc áp dụng giao dịch mà không đi qua các action.

**Khắc phục:**

1. Định nghĩa command riêng cho `submit`, `approve`, `reject`, `revoke`, `execute`.
2. Mỗi command chọn canonical action từ server.
3. Input validation dùng allowlist, không cho client định nghĩa approver/role/status.
4. Đặt PEP tại handler và domain service nhạy cảm.
5. Ghi state transition trong transaction có authorization guard.
6. Đảm bảo GraphQL/RPC/worker không có đường gọi trực tiếp bỏ qua guard.

### BFLA, BOLA và field-level có thể kết hợp

- **BFLA:** Maker gọi endpoint approve mà thiếu permission.
- **BOLA/IDOR:** Checker được duyệt course 42 nhưng dùng quyền đó cho proposal thuộc course 99.
- **Field-level:** Client sửa `approval.status` hoặc `approverId` qua PATCH nội dung.
- **Cross-tenant:** Actor có role manager tenant A duyệt proposal tenant B.
- **SoD:** Checker tự execute cùng proposal dù có role operator.
- **TOCTOU:** Approval bị revoke sau PDP nhưng trước commit.

## 21. Worker/queue: tách executor service với người được ủy nhiệm

Trong kiến trúc bất đồng bộ:

```text
Checker Bình approve P-77.
API enqueue ApplyCorrection(P-77, approved=true).
Worker chạy với service account có quyền DB cao.
```

Một queue message tự khai `approved=true` **không phải bằng chứng**. Worker phải kiểm tra nguồn message, ủy nhiệm, approval và policy trước khi ghi.

| Thành phần | Identity | Điều được phép |
| --- | --- | --- |
| Maker | Giảng viên | Đề nghị, không tự approve |
| Checker | Quản lý học vụ | Phê duyệt theo scope, không tự execute trong policy ba người |
| Executor | Nhân viên được cấp `grade_operator` | Execute đúng proposal đã duyệt |
| Worker | Workload identity | Thực hiện tác vụ hạ tầng trong scope ủy nhiệm, không tự có nghiệp vụ vô hạn |

### Ba cách quản lý worker

1. **Đánh giá lại lúc worker chạy:** actor/tenant/action/approval hiện hành được xác minh.
2. **Delegation/capability giới hạn:** phát hành bằng hệ thống tin cậy, bind actor/action/resource/tenant/payload/TTL và quy tắc thu hồi.
3. **Hủy job khi quyền/approval thay đổi:** nếu job chưa chạy và điều kiện không còn đáp ứng.

Một worker có thể là executor về mặt **kỹ thuật**, trong khi người ủy nhiệm là executor về mặt **nghiệp vụ**. Chính sách phải ghi rõ danh tính nào tham gia SoD và audit cả hai, để không dùng service account chung che khuất người chịu trách nhiệm.

### Nếu checker trigger job trực tiếp?

Nếu chính sách yêu cầu checker không được execute, không thể cho checker gọi một endpoint “enqueue apply” dùng service account để chạy ngay và coi đó là chuyện khác. Hành động enqueue tạo việc áp dụng điểm cũng phải xét **quyền execution hoặc ủy nhiệm hợp lệ**.

## 22. Quản lý policy, role và separation constraints

Những role thường gặp:

| Role | Permission ứng viên | Giới hạn |
| --- | --- | --- |
| `teacher` | `grade:propose_correction` | Enrollment/course được phân công |
| `academic_manager` | `grade:approve_correction` | Đúng tenant/course, khác maker |
| `grade_operator` | `grade:apply_correction` | Khác checker/maker theo policy ví dụ |
| `auditor` | `grade:read_correction_history` | Đọc log theo scope, không tự approve/execute |
| `tenant_admin` | `membership:manage_limited` | Không mặc định có approve/execute |
| `policy_admin` | `policy:propose_change` | Publish/review policy tách riêng theo quy định |

Cần phân biệt role **được gán** và role **được dùng trong giao dịch**. Một user có role senior kế thừa permission approver và executor vẫn có thể bị DSD ngăn tham gia cả hai bước cùng một proposal.

### Policy change cũng cần SoD

Người viết rule SoD có thể tìm cách **nới rule trước khi duyệt**. Vì vậy thay role mapping, role hierarchy, action catalog, quorum hoặc policy combining cần quyền quản trị riêng, review tác động và có thể áp SoD cho cả việc **phát hành policy**.

Ví dụ:

```text
policy:propose_change     -> security engineer
policy:approve_change     -> reviewer độc lập
policy:publish            -> operator được ủy quyền
```

Không cho một người tự tạo rule “self-approval allowed”, tự approve rồi tự publish nếu governance policy cấm.

## 23. Fail closed và xử lý lỗi nguồn dữ liệu

Workflow dùng nhiều PIP: membership, approval, resource, policy bundle. Một hệ thống dễ bị mở quyền khi phụ thuộc timeout.

| Tình huống | Kết quả có thể xác định | Hành vi an toàn |
| --- | --- | --- |
| Checker chính là maker | Deny rõ | Không tạo approval |
| Executor chính là checker khi policy cấm | Deny rõ | Không apply |
| Approval khác proposal/tenant/resource | Deny rõ | Không apply |
| Approval expired/revoked | Deny rõ | Không apply |
| Approval store timeout | Không đủ dữ liệu | Không apply, lỗi dịch vụ phù hợp |
| Membership/role PIP không khả dụng | Không chứng minh đủ quyền | Không tự coi actor là admin |
| Resource version thay đổi | Conflict/không còn áp đúng đề nghị | Không ghi đè |
| PDP trả NotApplicable/Indeterminate | Không có Permit hợp lệ | Không thực thi |
| Audit obligation bắt buộc không ghi được | Không đáp ứng nghĩa vụ | Dừng hoặc dùng cơ chế ghi bền vững theo policy |
| Cache approval/role stale | Không chắc current permission | Không dùng cache hết hiệu lực làm Allow |

Ví dụ sai:

```ts
// SAI: PIP lỗi -> mặc định coi approval đã tồn tại.
const approval = await loadApproval(id).catch(() => ({
  status: "approved",
}));

// SAI: chỉ chặn đúng Deny, undefined bị xem là Allow.
if (decision?.effect !== "Deny") {
  await applyCorrection();
}

// SAI: role của tenant A được dùng cho proposal tenant B.
if (actor.rolesAcrossAllTenants.has("academic_manager")) {
  await approveProposal(proposalId);
}
```

**Fail closed** có nghĩa không có side effect trái quyền khi thiếu Permit đáng tin; không bắt buộc mọi lỗi đều trả HTTP `403`. Credential sai có thể là 401, thiếu quyền 403, che giấu object 404, nguồn authorization lỗi 503, xung đột version 409 theo contract.

## 24. Audit từng bước và bằng chứng kiểm toán

Phải phân biệt **decision** và **execution outcome**. Một `Permit` được cấp tại `t1` có thể dẫn đến `Conflict` vì approval bị revoke tại `t2`.

```json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "tenantId": "tenant-A",
  "actorId": "operator-Chi",
  "workloadId": "grade-worker-1",
  "action": "grade:apply_correction",
  "proposalId": "P-77",
  "approvalId": "A-77",
  "enrollmentId": "enrollment-19",
  "requesterId": "teacher-An",
  "approverId": "manager-Binh",
  "executorId": "operator-Chi",
  "approvalRevision": 6,
  "resourceVersion": 14,
  "policyVersion": "grade-correction-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED_BEFORE_COMMIT",
  "traceId": "req-c7f9"
}
```

Đây là schema minh họa, không phải chuẩn chung. Audit có thể ghi:

- Actor thực hiện mỗi action và principal người được ủy nhiệm.
- Tenant, action, resource, proposal/approval/transaction IDs.
- Role/membership scope và **policy version** được dùng.
- Nội dung đã được phê duyệt dưới dạng digest/revision hoặc record có truy cập hạn chế.
- Checker IDs/quorum khi cần, trạng thái approval và expiry.
- PDP decision, reason code và kết quả commit.
- Dấu vết revoke, retry, concurrency và event/outbox.
- Không ghi token/secret, thông tin cá nhân/điểm số quá mức vào log thông thường.

### Không dùng log “approved=true” thay bằng chứng

Một dòng “approved=true” không trả lời **ai duyệt**, **được quyền duyệt không**, **giao dịch nào**, **giá trị nào**, **bao giờ hết hạn** hoặc **đã apply chưa**. Approval evidence phải có nguồn đáng tin và tính toàn vẹn.

## 25. Ma trận kiểm thử tách approval và execution

Giả sử:

```text
tenant A / course-42 / enrollment-19 (grade finalized, version 14)
Proposal P-77:
  requester = An
  proposedGrade = 8.5
  status = approved
Approval A-77:
  approver = Bình
  target = P-77 / enrollment-19
  approvedGrade = 8.5
  baseEnrollmentVersion = 14
  status = approved, chưa hết hạn

Role:
  An   = teacher, assigned course-42
  Bình = academic_manager, assigned course-42
  Chi  = grade_operator, assigned course-42
  Dũng = viewer
```

### 25.1. Policy matrix

| Chủ thể | Hành động | Context | Kỳ vọng |
| --- | --- | --- | --- |
| An | `grade:propose_correction` | Course 42 assigned, finalized | Có thể Permit |
| An | `grade:approve_correction` | Proposal do An tạo | Deny |
| Bình | `grade:approve_correction` | P-77 submitted, khác requester | Có thể Permit |
| Chi | `grade:approve_correction` | Không có role manager | Deny |
| Chi | `grade:apply_correction` | P-77 approved và valid | Có thể Permit |
| Bình | `grade:apply_correction` | Bình là checker | Deny theo chính sách ba người |
| An | `grade:apply_correction` | An là maker | Deny theo chính sách ba người |
| Dũng | `grade:apply_correction` | Approval hợp lệ nhưng thiếu role | Deny |
| Chi | `grade:apply_correction` | Approval cho điểm 8.5, request điểm 10 | Deny |
| Chi | `grade:apply_correction` | Approval của enrollment khác | Deny |
| Chi | `grade:apply_correction` | Resource tenant B | Deny |
| Chi | `grade:apply_correction` | Enrollment version 15 | Deny/Conflict |
| Chi | `grade:apply_correction` | Approval revoked/expired/consumed | Deny |
| Chi | `grade:apply_correction` | PIP approval timeout | Không thực thi |
| Worker | `grade:apply_correction` | Chỉ có message approved=true | Không thực thi |
| Chi | Retry đã applied | Cùng idempotency binding | Không ghi lần hai |
| Chi | Permit trước khi reviewer revoke | Revoke trước commit | Guard từ chối/conflict |

### 25.2. Unit tests cho checker và executor

```ts
import { expect, it } from "vitest";

// Fixture đã được PIP/authentication mô phỏng một cách nhất quán.
const maker: Actor = {
  userId: "An",
  tenantId: "tenant-A",
  roles: new Set(["teacher"]),
  assignedCourseIds: new Set(["course-42"]),
  membershipRevision: 2,
};

const checker: Actor = {
  ...maker,
  userId: "Binh",
  roles: new Set(["academic_manager"]),
};

const executor: Actor = {
  ...maker,
  userId: "Chi",
  roles: new Set(["grade_operator"]),
};

const enrollment: Enrollment = {
  id: "enrollment-19",
  tenantId: "tenant-A",
  courseId: "course-42",
  grade: 7.5,
  gradeState: "finalized",
  version: 14,
};

const proposal: Proposal = {
  id: "P-77",
  tenantId: "tenant-A",
  courseId: "course-42",
  enrollmentId: "enrollment-19",
  requesterId: "An",
  proposedGrade: 8.5,
  baseEnrollmentVersion: 14,
  status: "approved",
  revision: 3, // content revision, không phải state revision
};

const approval: Approval = {
  id: "A-77",
  proposalId: "P-77",
  tenantId: "tenant-A",
  enrollmentId: "enrollment-19",
  approverId: "Binh",
  requesterId: "An",
  approvedGrade: 8.5,
  baseEnrollmentVersion: 14,
  proposalRevision: 3,
  status: "approved",
  expiresAtMs: Date.now() + 60_000,
  revision: 6,
  policyVersion: POLICY_VERSION,
};

it("checker is not allowed to execute own approval", () => {
  const checkerWithOperatorRole: Actor = {
    ...checker,
    roles: new Set(["academic_manager", "grade_operator"]),
  };

  expect(decideExecute(
    checkerWithOperatorRole, proposal,
    enrollment, approval, Date.now(),
  ).effect).toBe("Deny");
});

it("independent authorized executor may apply", () => {
  expect(decideExecute(
    executor, proposal, enrollment, approval, Date.now(),
  ).effect).toBe("Permit");
});

it("wrong approved grade must be denied", () => {
  const changedProposal: Proposal = {
    ...proposal, proposedGrade: 10,
  };
  expect(decideExecute(
    executor, changedProposal,
    enrollment, approval, Date.now(),
  ).effect).toBe("Deny");
});

it("stale resource version must be denied", () => {
  const newerRecord: Enrollment = {
    ...enrollment, version: 15,
  };
  expect(decideExecute(
    executor, proposal, newerRecord,
    approval, Date.now(),
  ).effect).toBe("Deny");
});

it("maker cannot approve own proposal", () => {
  const submitted: Proposal = {
    ...proposal, status: "submitted",
  };
  const makerWithManagerRole: Actor = {
    ...maker,
    roles: new Set(["teacher", "academic_manager"]),
  };

  expect(decideApprove(
    makerWithManagerRole, submitted, enrollment,
  ).effect).toBe("Deny");
});
```

**Giới hạn:** test PDP trên object fixture không chứng minh resolver lấy approval từ nguồn đáng tin hoặc transaction guard đã được triển khai; cần integration tests và fault injection.

### 25.3. Integration test qua API và database

```text
Given: An là maker P-77, có cả role academic_manager
When:  An gọi POST /proposals/P-77/approve
Then:  PEP từ chối self-approval
And:   proposal không trở thành approved, không có ApprovalCreated

Given: Bình duyệt P-77 theo policy
When:  Bình gọi POST /proposals/P-77/approve
Then:  approval chứa đúng subject/action/resource/value/version
And:   audit ghi checker identity được xác minh

Given: Bình vừa là checker vừa có role grade_operator
When:  Bình gọi POST /proposals/P-77/apply
Then:  DSD/transaction SoD từ chối
And:   grade/version không đổi, không event GradeCorrected

Given: Chi là operator độc lập, P-77 approved
When:  Chi thực thi đúng content
Then:  grade được cập nhật một lần, approval consumed
And:   audit/outbox ghi Applied sau commit

Given: Chi có Permit nhưng approval bị revoke trước DB write
When:  transaction guard kiểm tra lại approval
Then:  không cập nhật grade, không phát GradeCorrected

Given: worker nhận job approved=true nhưng thiếu ủy nhiệm
When:  worker xử lý
Then:  không sử dụng service quyền rộng để bỏ qua PDP/SoD
```

## 26. Kiểm thử concurrency, API phụ và policy rollout

### 26.1. Concurrency/TOCTOU

Dùng test barrier để tái hiện thứ tự:

```text
Request A: PDP Permit -> [barrier] -> transaction apply
Request B:                  revoke approval
Expected:                             A không commit trái policy
```

Không dựa vào `sleep(100)` để “hy vọng” race. Test nên kiểm tra version của enrollment, trạng thái approval/proposal, outbox và audit. Với approval/role ở service khác, mô phỏng mất kết nối ngay trước commit.

### 26.2. Bypass qua nhiều entry point

| Entry point | Điều phải bảo vệ |
| --- | --- |
| REST approve/apply | Action riêng, PEP riêng |
| GraphQL `approveCorrection`/`applyCorrection` | Resolver không gọi thẳng repository |
| WebSocket command | Role và SoD được xét tại từng message |
| RPC nội bộ | Ủy nhiệm actor và quyền service, đúng action |
| Worker delayed | Approval, policy, membership còn hiệu lực |
| Batch execution | Mỗi proposal/resource có approval và scope tương ứng |
| Admin CLI | Không bỏ qua SoD chỉ vì operator là staff |
| Legacy update endpoint | Không thể đổi `status=applied` qua PATCH chung |

### 26.3. Policy changes và cache

Khi SoD rule thay đổi, approval từ policy version cũ có được dùng tiếp không? Cần định nghĩa **migration/re-review policy**. Không để một instance dùng rule cũ cho self-approval trong khi instance khác đã chặn. Cache decision phải có binding subject, action, tenant, resource, proposal/version, approval/status và policy version; không tái sử dụng Permit của proposal P-77 cho P-88.

### 26.4. Kiểm thử no-side-effect

Một negative test nên so sánh:

- Enrollment grade/version trước và sau.
- Proposal/approval status/revision và consumption.
- Outbox `GradeCorrected`.
- Queue job/file/email phát sinh.
- Role/membership nếu có thao tác cấp quyền.
- Response không lộ dữ liệu khác tenant.
- Audit ghi Deny/Conflict đúng ngữ nghĩa, không ghi Applied giả.

## 27. Các lỗi triển khai thường gặp

### 27.1. Approver đồng thời là executor do có hai role

Role hierarchy hoặc hai role độc lập cùng gán một user, backend chỉ xét permission từng action mà bỏ DSD. **Khắc phục:** kiểm tra ID người tham gia **theo proposal** và action cụ thể.

### 27.2. Maker tự duyệt bằng một endpoint cũ

API `PATCH /proposals/:id` cho user sửa `status=approved`. **Khắc phục:** state transition riêng, PEP ở domain service, input allowlist.

### 27.3. Dùng approval cho giao dịch khác

Approval chỉ chứa `approved=true` hoặc amount mà không có tenant/resource/version. **Khắc phục:** binding hoàn chỉnh proposal/action/payload/target và kiểm tra ở execution.

### 27.4. Tin người duyệt do client khai

Request body chứa `approverId=manager`. **Khắc phục:** ID từ verified session lúc approve và approval store có kiểm soát.

### 27.5. Đếm hai session là hai approver

Quorum chấp nhận hai approvals của một user. **Khắc phục:** distinct verified identities và SoD.

### 27.6. Thực thi sau khi approval bị revoke

PDP dùng cache cũ, DB không có guard. **Khắc phục:** phiên bản/revocation và kiểm tra tại commit.

### 27.7. Worker xem service account là executor hợp lệ cho mọi giao dịch

Checker có thể enqueue job chạy ngay dù policy cấm checker execute. **Khắc phục:** bảo vệ enqueue và apply; worker xác minh delegation/business executor.

### 27.8. Role tenant A dùng để duyệt resource tenant B

Backend kiểm tra `isAcademicManager` toàn account. **Khắc phục:** membership/assignment đúng tenant của resource.

### 27.9. Approval đã được consume nhưng retry chạy lại

Không có idempotency và atomic state transition. **Khắc phục:** consumed flag/version, unique execution và outbox nhất quán.

### 27.10. Audit ghi thành công khi PDP Permit nhưng DB rollback

Dữ liệu không đổi nhưng log Applied. **Khắc phục:** phân biệt decision/outcome, audit transaction/outbox đáng tin.

### 27.11. Phê duyệt xong được thay nội dung đề xuất

Maker sửa grade mới sau approval và executor không kiểm tra. **Khắc phục:** immutable payload/revision, re-review khi thay nội dung.

### 27.12. Policy change khôi phục quyền tự duyệt

PAP cho người đang là maker tự sửa quy tắc SoD và publish. **Khắc phục:** policy governance độc lập, review diff, rollback/revocation an toàn.

## 28. Bài tập thực hành

Một nền tảng giáo dục đa tenant có ba loại actor: `teacher`, `academic_manager`, `grade_operator`. Các chức năng là:

```text
grade:propose_correction
grade:approve_correction
grade:apply_correction
grade:revoke_approval
grade:read_correction_history
```

Dữ liệu thử:

```text
Tenant A:
  course-42, enrollment-19, finalized grade 7.5, version 14
  An: teacher phụ trách course 42
  Bình: academic_manager phụ trách course 42
  Chi: grade_operator phụ trách course 42

Proposal P-77:
  An đề nghị sửa 7.5 -> 8.5, version 14

Tenant B:
  course-99, enrollment-90, finalized grade 9.0
```

Hãy thực hiện:

1. **Vẽ state machine** cho proposal và approval, ghi rõ canonical action ở mỗi cạnh.
2. **Thiết kế SSD/DSD:** so sánh mô hình hai người với mô hình ba người, nêu những ID nào phải khác nhau và tại bước nào.
3. **Viết policy** cho approve và execute gồm role/assignment, tenant, trạng thái, expiry, approval binding, version và SoD.
4. **Thiết kế schema** cho proposal, approval, execution; bảo vệ immutable payload và quan hệ xuyên tenant.
5. **Viết PEP/PDP** tách quyền approve khỏi execute, không nhận `approverId` hoặc `approved` như bằng chứng client.
6. **Thiết kế transaction guard** chống approval bị revoke và enrollment đổi version sau Permit.
7. **Thiết kế worker** khi execute bất đồng bộ; giải thích identity nghiệp vụ của executor và service identity khác nhau.
8. **Tính quorum** nếu cần hai checker: chống đếm cùng user nhiều lần, policy khác role và điều kiện approver còn hợp lệ.
9. **Viết ma trận ít nhất 12 test**: self-approval, checker execute, maker execute theo mô hình ba người, approval sai target/tenant/value/version, expiry, replay, PDP timeout, batch và TOCTOU.
10. **Thiết kế audit** ghi maker/checker/executor, nguồn quyền, approval revision, policy version, authorization decision và execution outcome.

### Câu hỏi tự đánh giá

**Tình huống:** An tạo đề nghị sửa điểm lên 8.5, Bình duyệt đúng đề nghị, sau đó Bình gọi endpoint `apply` bằng tài khoản có cả role `academic_manager` và `grade_operator`. Backend chỉ kiểm tra “có role operator” và `approval.status="approved"`, nên áp được.

**Đáp án:** Theo **mô hình ba người độc lập** đã chọn, hệ thống vi phạm **dynamic SoD giữa approval và execution**. Một người có hai role không có nghĩa được dùng cả hai quyền trong cùng giao dịch. PEP/PDP phải so `executorId != approverId` bằng identity đã xác minh, kiểm tra approval binding và giữ điều kiện đến commit. Nếu sản phẩm chủ đích dùng mô hình hai người khác, quy tắc đó phải được định nghĩa công khai thay vì suy từ role.

## Ghi nhớ

**Approval và execution là hai hành động phân quyền độc lập.** Approval cho biết **một thay đổi cụ thể đã được người có thẩm quyền chấp thuận**; execution quyết định **ai được áp thay đổi đó trong trạng thái hiện tại**. SoD có thể cấm người đề xuất tự duyệt, cấm người duyệt tự thực thi hoặc yêu cầu nhiều approver tùy policy. Không nên mặc định ba người luôn bắt buộc; quan trọng là **quy tắc nhân sự và hành động được định nghĩa, kiểm chứng**.

Một thiết kế an toàn phải có **canonical action riêng, identity đã xác minh, quyền theo tenant và object, approval binding với payload/version/expiry, PEP–PDP–PIP–PAP, transaction guard chống TOCTOU, idempotency, fail closed và audit decision/outcome**. Bộ kiểm thử phải chứng minh **không có cập nhật, event hoặc job trái quyền** kể cả qua REST, GraphQL, worker và các đường nội bộ khi thiếu một `Permit` hợp lệ.
