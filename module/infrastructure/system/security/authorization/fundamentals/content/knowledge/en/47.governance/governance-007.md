# Separation of duties (bổ sung 2) — Phân tách nhiệm vụ trong quy trình phân quyền và phê duyệt

> **Chương:** Governance  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — phân quyền theo **subject, action, resource, context**, phân biệt authentication và authorization; thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi ở server, quản trị chính sách, kiểm toán và kiểm thử truy cập.

Một ứng dụng có thể áp dụng RBAC đúng cho từng endpoint nhưng vẫn thiếu kiểm soát quan trọng: người tạo giao dịch lại có thể tự phê duyệt chính giao dịch đó. Chẳng hạn An được phép tạo yêu cầu hoàn tiền và cũng có quyền phê duyệt. Nếu An được tự tạo yêu cầu 30 triệu đồng, tự duyệt và tự kích hoạt thanh toán, rủi ro gian lận hoặc sai sót không được kiểm soát bởi bất kỳ người độc lập nào.

**Separation of duties (SoD)** — phân tách nhiệm vụ — ngăn một chủ thể nắm toàn bộ những bước có thể xung đột lợi ích. Bài **bổ sung 2** đi sâu vào cách thực thi SoD trong hệ thống đa tenant: phân tách quyền được gán và quyền đang sử dụng, maker–checker, quorum, phê duyệt theo phiên bản tài nguyên, ủy nhiệm, quyền khẩn cấp, tính nhất quán giao dịch và kiểm thử.

SoD bổ sung cho least privilege, RBAC, ABAC và quyền cấp đối tượng. Không thể thay bằng việc ẩn nút trong giao diện, thêm MFA cho một người hoặc kiểm tra role đơn thuần.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **Static Separation of Duties (SSD)**, **Dynamic Separation of Duties (DSD)** và SoD dựa trên lịch sử thao tác/giao dịch.
2. Thiết kế maker–checker, quy tắc bốn mắt và quorum phê duyệt theo mức độ rủi ro.
3. Mô hình hóa xung đột qua **subject–action–resource–context**, role hierarchy, role theo tenant, ACL và ủy quyền tạm thời.
4. Ngăn self-approval, tự nâng vai trò, đếm trùng phê duyệt và sửa nội dung sau khi phê duyệt.
5. Thực thi SoD tại API/service, trong database transaction và ở worker nền mà không tạo race condition.
6. Thiết kế ngoại lệ break-glass, audit và quy trình quản trị thay đổi SoD.
7. Xây dựng test âm tính, test đồng thời, test thu hồi quyền và test side effect.

## 2. SoD giải quyết vấn đề gì?

**Authorization** kiểm tra một subject có thể thực hiện action trên resource trong context hiện tại không. **SoD** còn kiểm tra sự kết hợp giữa các hành động và actor trong một quy trình có vi phạm ranh giới trách nhiệm không.

Ví dụ, Bình có quyền `refunds:approve`. Bình cũng là người tạo refund R27. Nếu chỉ xét permission, Bình có thể qua kiểm tra; nếu xét SoD, Bình **không được duyệt R27 do mình tạo**.

| Quy trình | Chức năng cần tách | Điều cần tránh |
|---|---|---|
| Hoàn tiền | Tạo yêu cầu, duyệt, thực thi | Một người tự hoàn tất khoản hoàn tiền |
| Mua sắm | Đề nghị, duyệt nhà cung cấp, chi trả | Tự giao dịch với bên có liên quan |
| Quản lý tài khoản | Yêu cầu role, phê duyệt, cấp role | Người đề xuất tự cấp đặc quyền |
| Thay đổi policy | Soạn, review, triển khai | Tự đưa rule cấp quyền quá rộng lên production |
| Triển khai phần mềm | Viết mã, review, phát hành | Bỏ kiểm soát độc lập cho thay đổi nhạy cảm |
| Xuất dữ liệu | Yêu cầu export, duyệt, tải | Tự lấy dữ liệu vượt mục đích được phê duyệt |
| Kiểm toán | Thực hiện giao dịch, đối soát, xóa log | Che giấu thay đổi của chính mình |

**Authentication khác SoD.** Đăng nhập hợp lệ và xác thực MFA chứng minh người đang hành động (trong phạm vi bảo đảm của phương pháp xác thực); hai lần MFA của một người không tạo thành hai người phê duyệt độc lập.

**Least privilege cũng khác SoD.** Least privilege giảm tập quyền mỗi người được giữ; SoD kiểm soát các tổ hợp quyền và chuỗi hành động nguy hiểm ngay cả khi từng quyền riêng lẻ đều có lý do nghiệp vụ.

## 3. Ba mô hình SoD cần phân biệt

### 3.1. Static Separation of Duties (SSD)

SSD cấm một subject được **gán đồng thời** những role hoặc quyền có xung đột trong cùng phạm vi.

```text
Quy tắc SSD:
Trong cùng tenant, một người không đồng thời giữ
  payment_creator
và
  payment_reconciler
nếu hai vai trò có thể tự tạo và tự che giấu giao dịch.
```

Quy tắc này được đánh giá khi tạo role assignment, khi thêm group, khi role hierarchy thay đổi và trong đợt access review. Không chỉ kiểm tra hai role được gán trực tiếp: một role cao hơn có thể **kế thừa** cả hai permission bị xung đột.

SSD phù hợp với những trách nhiệm mang tính cấu trúc, nhưng đôi khi gây cản trở nếu một chuyên viên hợp pháp cần tạo giao dịch A và phê duyệt giao dịch B.

### 3.2. Dynamic Separation of Duties (DSD)

DSD cho phép một người có nhiều vai trò nhưng **không được kích hoạt đồng thời** những role xung đột trong một phiên hoặc bối cảnh làm việc.

```text
User được gán: requester, approver
Session 1: chỉ kích hoạt requester
Session 2: chỉ kích hoạt approver
```

DSD cần được thực thi ở server. Client gửi danh sách `activeRoles` không thể là chứng cứ đủ để cấp quyền. Phải làm rõ việc kích hoạt vai trò trong nhiều session đồng thời; nếu user tạo giao dịch ở session 1 rồi duyệt ở session 2, **DSD theo phiên đơn thuần chưa ngăn được self-approval**.

### 3.3. History-based hoặc workflow-based SoD

Hình thức này xem **lịch sử trên một đối tượng cụ thể**. Một người có thể được tạo và duyệt những giao dịch khác nhau, nhưng không được làm cả hai trên **cùng giao dịch**.

```text
canApprove(refund, actor) =
  hasPermission(actor, "refunds:approve")
  AND actor.id != refund.createdBy
  AND actor.id chưa nằm trong các approver của refund này
  AND refund.status == "submitted"
  AND các điều kiện tenant, object, context đều hợp lệ
```

Một số tổ chức còn áp dụng **temporal SoD**: chẳng hạn người vừa thay đổi thông tin người thụ hưởng không được duyệt khoản chi dùng thông tin đó trong khoảng thời gian nhất định. Quy tắc này dựa trên dấu vết thao tác và mốc thời gian đã xác minh.

| Hình thức | Đánh giá lúc nào? | Điểm mạnh | Giới hạn |
|---|---|---|---|
| SSD | Gán role/grant | Ngăn xung đột từ đầu | Có thể quá cứng với nhiệm vụ linh hoạt |
| DSD | Kích hoạt role/phiên | Linh hoạt, giảm đồng thời quyền | Có thể bị lách qua nhiều phiên nếu không gắn giao dịch |
| Workflow SoD | Mỗi bước của một resource | Ngăn self-approval cụ thể | Cần lịch sử bất biến và transaction |
| Temporal SoD | Dựa vào thời gian/hành động trước | Giảm xung đột sau sửa dữ liệu | Cần nguồn thời gian và audit đáng tin |

Một hệ thống rủi ro cao có thể dùng đồng thời nhiều hình thức.

## 4. Maker–checker và nguyên tắc bốn mắt

**Maker** tạo hoặc đề xuất giao dịch. **Checker** kiểm tra và phê duyệt độc lập. Worker hoặc executor có thể là bên thứ ba thực thi sau phê duyệt.

- **Four-eyes principle** thường yêu cầu ít nhất một checker độc lập khác maker.
- **Dual control** có thể yêu cầu hai principal cùng tham gia một thao tác nhạy cảm theo giao thức xác định.
- **Quorum approval** yêu cầu một số phê duyệt hợp lệ, ví dụ hai checker khác nhau trong ba người được ủy quyền.
- **Approval chain** có thể yêu cầu các cấp vai trò khác nhau; không chỉ số lượng người.

Ví dụ minh họa trong tenant A:

| Số tiền hoàn | Điều kiện phê duyệt được đề xuất |
|---|---|
| Dưới 5 triệu VND | Một checker khác maker |
| Từ 5 triệu đến dưới 50 triệu VND | Hai checker độc lập, khác maker |
| Từ 50 triệu VND trở lên | Hai checker và bước quản trị rủi ro bổ sung |

Các ngưỡng chỉ để học thiết kế policy; không phải tiêu chuẩn pháp lý hay quy định chung.

### 4.1. Đếm người độc lập, không đếm lần nhấn nút

| Maker | Approval 1 | Approval 2 | Có đủ hai checker độc lập? |
|---|---|---|---|
| An | Bình | Chi | Có thể, nếu cả hai đủ quyền |
| An | Bình | Bình | Không |
| An | An | Chi | Không; approval của maker không hợp lệ |
| An | Bình | Tài khoản thứ hai cũng thuộc Bình | Không nếu yêu cầu hai người thật |
| An | Bình | Worker ký thay Bình | Không tự tạo ra checker độc lập |
| An | Bình | Người được Bình ủy nhiệm | Phụ thuộc quy tắc independence/delegation đã phê duyệt |

**ID tài khoản khác nhau chưa chắc là hai người độc lập.** Hệ thống có thể cần identity linking và dữ liệu tổ chức đáng tin cậy nếu chính sách yêu cầu tách theo người thật, bộ phận hoặc quan hệ lợi ích. Chỉ thu thập thuộc tính thật sự cần cho kiểm soát.

### 4.2. Quorum không thay cho phân quyền

Hai người tự nhận mình là checker không đủ. Mỗi approval còn phải kiểm tra permission, tenant, phạm vi resource, trạng thái actor, MFA/approval context nếu có, và phiên bản nội dung được duyệt. Nếu một checker thiếu `refunds:approve`, approval của họ không hợp lệ.

## 5. Mô hình SoD theo subject–action–resource–context

Một yêu cầu phê duyệt minh họa:

```json
{
  "subject": {
    "id": "user_binh",
    "tenantId": "tenant_A",
    "permissions": ["refunds:approve"]
  },
  "action": "refunds:approve",
  "resource": {
    "id": "refund_27",
    "tenantId": "tenant_A",
    "createdBy": "user_an",
    "amountVnd": 20000000,
    "version": 3,
    "status": "submitted"
  },
  "context": {
    "mfaFresh": true,
    "policyVersion": "refund-sod-v4"
  }
}
```

| Thành phần | Điều phải kiểm tra | Nguồn đáng tin |
|---|---|---|
| **Subject** | ID ổn định, active membership, quyền hiệu lực | Identity và entitlement store |
| **Action** | Create/approve/execute/role grant | Mapping endpoint phía server |
| **Resource** | Tenant, maker, amount, version, trạng thái | Database workflow |
| **History** | Các approver, người sửa nội dung, người thực thi | Event/audit/workflow store |
| **Context** | MFA, thời gian, purpose, incident, delegation | Session/approval provider đáng tin |
| **Obligation** | Audit, quorum, expiration, thông báo | Chính sách và service thực thi |

Không dùng `subjectId` từ body để xác định checker. Server phải lấy actor từ danh tính đã xác thực. Tương tự, không tin `approved: true`, `tenantId` hoặc `role` do client tự khai như bằng chứng quyền.

### 5.1. Chính sách quyền và chính sách SoD phải kết hợp

```text
ALLOW approve nếu:
    identity và token hợp lệ
AND actor còn hoạt động
AND actor có refunds:approve trong đúng tenant
AND actor có quyền trên refund cụ thể
AND refund đang chờ phê duyệt
AND actor khác maker
AND actor chưa tạo approval hợp lệ trên phiên bản này
AND context/điều kiện bổ sung được thỏa
AND không có deny rule bắt buộc
```

SoD không phải một nhánh `OR` tách rời có thể cho qua toàn bộ kiểm tra tenant/ACL. Trong các policy engine có nhiều rule, thuật toán tổng hợp allow/deny phải được xác nhận và kiểm thử đúng ngữ nghĩa engine đang dùng.

## 6. Role hierarchy, group và phạm vi tenant

### 6.1. Xung đột quyền gián tiếp

Giả sử SSD cấm role `maker` và `checker`. Một role `finance_manager` kế thừa cả hai permission có thể vi phạm SSD dù user chỉ được gán một tên role. Kiểm soát phải tính **effective permissions**, bao gồm role hierarchy, group membership, grant trực tiếp và grant tạm thời.

| Nguồn quyền | Đường tạo xung đột | Kiểm soát |
|---|---|---|
| Gán hai role trực tiếp | Maker + checker | Kiểm tra SSD khi gán |
| Role kế thừa | Manager có cả create/approve | Kiểm tra effective permissions |
| Group membership | Group A và B cấp quyền xung đột | Kiểm tra khi đồng bộ group |
| Direct permission | Grant riêng bỏ qua kiểm tra role | Dùng chung conflict policy |
| Delegation | Maker được ủy quyền của checker | Kiểm tra actor và principal được đại diện |
| Temporary elevation | Quyền 30 phút tạo xung đột SSD | Kiểm tra khi cấp, kích hoạt và gia hạn |
| Service account | Job dùng quyền rộng để tự phê duyệt | Giới hạn nhiệm vụ và authorization nghiệp vụ |

### 6.2. Multi-tenant SoD

User có thể giữ role maker trong tenant A và checker trong tenant B. Không tự động coi hai role thuộc hai tenant là xung đột; phải xem **phạm vi chính sách**. Nhưng user không được dùng quyền checker của tenant B để duyệt refund tenant A.

Mỗi request cần xác minh active tenant, membership/permission ở tenant đó và tenant thực của resource. Với giao dịch liên tenant có chia sẻ/ủy quyền hợp lệ, policy phải định nghĩa rõ bên nào được phê duyệt; không dựa vào một header tùy ý do client gửi.

### 6.3. Platform admin không mặc nhiên được miễn SoD

Role vận hành toàn nền tảng có thể có quyền kỹ thuật nhưng vẫn cần phê duyệt độc lập khi sửa policy, cấp đặc quyền hoặc xuất dữ liệu khách hàng. Nếu có ngoại lệ, ngoại lệ phải được thiết kế, ghi thời hạn, phạm vi, lý do và audit; tránh điều kiện chung `if isAdmin then allow`.

## 7. Workflow state machine và nội dung đã được duyệt

```mermaid
flowchart TD
    A[Draft] --> B[Submitted - khóa phiên bản nội dung]
    B --> C{Checker độc lập và đủ quyền?}
    C -->|Không| X[Deny và audit]
    C -->|Có| D[Approval gắn request/version]
    D --> E{Đủ quorum độc lập?}
    E -->|Chưa| B
    E -->|Đủ| F[Approved]
    F --> G{Worker còn quyền/grant và đúng version?}
    G -->|Không| Y[Block, yêu cầu review lại]
    G -->|Có| H[Executing]
    H --> I[Executed và audit]
    B --> J[Cancelled]
```

Ví dụ các transition:

| Từ trạng thái | Action | Điều kiện | Sang trạng thái |
|---|---|---|---|
| Draft | Submit | Maker có quyền, dữ liệu hợp lệ | Submitted |
| Submitted | Approve | Checker khác maker, đúng tenant/ACL, version | Submitted hoặc Approved |
| Submitted | Edit | Actor được phép sửa | Draft phiên bản mới, hủy approval trước |
| Approved | Execute | Quorum còn hiệu lực, nội dung/version không đổi | Executing |
| Executing | Complete | Giao dịch ngoài thành công và idempotent | Executed |
| Approved | Change beneficiary | Không được đổi âm thầm | Quay lại kiểm tra và phê duyệt |
| Executed | Approve/Edit | Không hợp lệ | Deny |

### 7.1. Ngăn sửa dữ liệu sau phê duyệt

Nếu checker duyệt 2 triệu cho beneficiary X, maker không được thay thành 200 triệu cho beneficiary Y rồi giữ trạng thái approved.

Cách bảo vệ:

1. Mọi trường có ý nghĩa nghiệp vụ được lưu cùng request version.
2. Khi submit, server tạo snapshot hoặc digest từ payload đã chuẩn hóa.
3. Approval tham chiếu đúng request ID, version và digest/snapshot.
4. Thay amount, beneficiary hoặc điều kiện quan trọng làm tăng version và vô hiệu hóa approval cũ.
5. Worker so khớp version/digest trước khi thực thi; mismatched thì từ chối.
6. Ghi audit lịch sử sửa đổi và version được duyệt.

Digest do server tính từ một biểu diễn chuẩn xác; không chấp nhận digest do client cung cấp làm bằng chứng độc lập. Số tiền cần kiểu chính xác, tránh lỗi floating-point trong phép tính tài chính.

### 7.2. Thời hạn và thu hồi approval

Approval có thể hết hạn hoặc bị thu hồi. Chính sách cần nêu liệu approval đã hợp lệ tại thời điểm duyệt có còn hiệu lực khi quyền checker bị thu hồi trước lúc execute hay không. Không có quy tắc duy nhất cho mọi doanh nghiệp; quan trọng là xác định mô hình nhất quán và test đúng quy định. Boolean `approved=true` không chứa actor, timestamp hay version thường không đủ chứng minh SoD.

## 8. TypeScript: policy SoD có kiểu và fail-closed

Đây là ví dụ logic policy độc lập, không phải một framework hoàn chỉnh. Input về actor, resource và approval phải được server tải từ nguồn tin cậy.

```ts
type Permission =
  | "refunds:create"
  | "refunds:approve"
  | "refunds:execute";

type Principal = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<Permission>;
};

type Approval = {
  actorId: string;
  tenantId: string;
  requestVersion: number;
  approvedAtMs: number;
  expiresAtMs: number;
  revoked: boolean;
};

type Refund = {
  id: string;
  tenantId: string;
  createdBy: string;
  amountVnd: number;
  beneficiaryId: string;
  version: number;
  status: "draft" | "submitted" | "approved" | "executed";
  approvals: readonly Approval[];
};

type TrustedContext = {
  nowMs: number;
  mfaFresh: boolean;
};

type Decision =
  | { allow: false; reason: string }
  | { allow: true; checkerCountRequired: number };

function requiredApprovals(amountVnd: number): number {
  return amountVnd >= 5_000_000 ? 2 : 1;
}

function validApproval(
  approval: Approval,
  refund: Refund,
  nowMs: number
): boolean {
  return approval.tenantId === refund.tenantId &&
    approval.requestVersion === refund.version &&
    approval.actorId !== refund.createdBy &&
    !approval.revoked &&
    Number.isFinite(approval.expiresAtMs) &&
    nowMs < approval.expiresAtMs;
}

function authorizeApproval(
  actor: Principal,
  refund: Refund,
  context: TrustedContext
): Decision {
  if (!actor.active) {
    return { allow: false, reason: "inactive_principal" };
  }
  if (actor.tenantId !== refund.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!actor.permissions.has("refunds:approve")) {
    return { allow: false, reason: "missing_approve_permission" };
  }
  if (refund.status !== "submitted") {
    return { allow: false, reason: "invalid_state" };
  }
  if (actor.id === refund.createdBy) {
    return { allow: false, reason: "self_approval" };
  }
  if (refund.approvals.some(a => a.actorId === actor.id)) {
    return { allow: false, reason: "duplicate_checker" };
  }
  if (!context.mfaFresh || !Number.isFinite(context.nowMs)) {
    return { allow: false, reason: "context_not_verified" };
  }
  if (!Number.isSafeInteger(refund.amountVnd) ||
      refund.amountVnd <= 0) {
    return { allow: false, reason: "invalid_amount" };
  }
  return {
    allow: true,
    checkerCountRequired: requiredApprovals(refund.amountVnd)
  };
}

function independentApprovalCount(
  refund: Refund,
  nowMs: number
): number {
  return new Set(
    refund.approvals
      .filter(a => validApproval(a, refund, nowMs))
      .map(a => a.actorId)
  ).size;
}
```

**Giới hạn mô hình:** hàm trên mới kiểm tra độc lập theo actor ID. Nếu cần phân biệt con người thật hoặc bộ phận, phải thêm relationship/conflict checks. Quyền trên object/ACL phải được xác minh trước khi áp dụng hàm; việc chỉ có đúng tenant không đủ. Ngưỡng 5 triệu là giả định minh họa, cần lấy từ policy version thực tế. `mfaFresh` phải do server xác minh, không phải boolean từ request body.

### 8.1. Quy tắc hành động được xác định trên server

API không được tin payload như:

```json
{
  "approverId": "user_binh",
  "role": "finance_approver",
  "approved": true
}
```

Một client có thể tự ghi dữ liệu đó. Server xác định actor từ session/token đã xác minh, truy vấn permission, tenant, lịch sử approval và trạng thái refund, rồi mới ghi approval nếu mọi điều kiện đúng.

## 9. Transaction, unique constraints và chống race condition

Hai request cùng actor gửi đồng thời có thể cùng đọc “chưa được phê duyệt” rồi cả hai ghi approval. Nếu hệ thống đếm row, một người có thể được tính thành hai checker.

### 9.1. Schema ví dụ PostgreSQL

```sql
CREATE TABLE refund_requests (
  id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  created_by TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL CHECK (amount_vnd > 0),
  beneficiary_id TEXT NOT NULL,
  status TEXT NOT NULL,
  version BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE refund_approvals (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  request_id TEXT NOT NULL,
  request_version BIGINT NOT NULL,
  actor_id TEXT NOT NULL,
  approved_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,
  FOREIGN KEY (tenant_id, request_id)
    REFERENCES refund_requests(tenant_id, id),
  UNIQUE (tenant_id, request_id, request_version, actor_id)
);
```

Unique constraint chống **hai approval của cùng actor trên cùng request-version** ở database; nó không tự biết actor là maker hay đủ role. Những ràng buộc nghiệp vụ đó phải có trong policy/service. Nếu workflow cho phép thu hồi và duyệt lại, cần mô hình lịch sử/revision phù hợp thay vì xóa dấu vết audit.

### 9.2. Pseudocode cho transaction

```ts
async function approveRefund(
  verifiedActorId: string,
  requestedTenantId: string,
  refundId: string,
  expectedVersion: number
) {
  return database.transaction(async tx => {
    const actor = await loadCurrentPrincipal(
      tx, verifiedActorId, requestedTenantId
    );
    if (!actor) throw new HttpError(403, "Forbidden");

    // SELECT ... FOR UPDATE; tenant bắt buộc ở predicate.
    const refund = await loadRefundForUpdate(
      tx, requestedTenantId, refundId
    );
    if (!refund) throw new HttpError(404, "Not found");
    if (refund.version !== expectedVersion) {
      throw new HttpError(409, "Refund changed");
    }

    const context = await buildTrustedContext(actor, refund);
    const decision = authorizeApproval(actor, refund, context);
    if (!decision.allow) throw new HttpError(403, "Forbidden");

    await insertApproval(tx, {
      tenantId: refund.tenantId,
      refundId: refund.id,
      requestVersion: refund.version,
      actorId: actor.id,
      approvedAtMs: context.nowMs,
      expiresAtMs: context.nowMs + 900000
    });

    const updated = await loadRefundWithApprovals(tx, refund);
    const count = independentApprovalCount(
      updated, context.nowMs
    );
    if (count >= decision.checkerCountRequired) {
      await transitionToApproved(tx, {
        tenantId: refund.tenantId,
        refundId: refund.id,
        expectedVersion: refund.version
      });
    }
    await appendAudit(tx, {
      actorId: actor.id,
      action: "refunds:approve",
      refundId: refund.id,
      version: refund.version
    });
  });
}
```

Trong hệ thống thật cần khóa/transaction isolation, xử lý conflict unique và version rõ ràng. Nếu entitlement hoặc approval provider nằm ngoài database, transaction không tự bảo đảm dữ liệu nguồn còn hiệu lực; cần thiết kế consistency và revalidation phù hợp. Audit quyết định bị từ chối cần ghi ngoài transaction bị rollback nếu tổ chức yêu cầu lưu deny events. Worker thực thi tiền có thể cần transactional outbox và idempotency để không gửi lệnh lặp.

### 9.3. Quorum dựa trên actor độc lập

Không dùng số lần gọi API làm số phiếu. Cần đếm distinct eligible principals trên **cùng version**, không bị revoke, chưa hết hạn, không phải maker và đủ các điều kiện conflict-of-interest. Với trường hợp yêu cầu 2/3 hoặc một checker thuộc bộ phận kiểm toán, đếm distinct actor chỉ là bước đầu.

## 10. TOCTOU: quyền và dữ liệu thay đổi trước khi thực thi

**Time-of-check/time-of-use** xảy ra khi điều kiện quyền thay đổi giữa thời điểm phê duyệt và thời điểm hành động thực tế.

```text
10:00 An tạo refund R27, 2 triệu VND, beneficiary X
10:03 Bình duyệt R27, version 2
10:04 An thay beneficiary thành Y mà không tăng version
10:05 Worker thực thi theo dữ liệu mới
```

Để ngăn:

- Sau submit, không cho sửa trường nhạy cảm; hoặc sửa thì tạo version mới và hủy approval cũ.
- Approval phải tham chiếu version/digest đã được server xác nhận.
- Worker kiểm tra lại state, tenant, phạm vi, version, quorum và hiệu lực approval.
- Transition sang executing phải atomic; không cho hai worker thực thi một refund hai lần.
- Sử dụng idempotency key có phạm vi tenant/request/version cho lệnh bên ngoài.
- Liên kết actor nghiệp vụ, checker và executor trong audit.

ServiceAccount của worker có thể có quyền kỹ thuật truy cập database, nhưng **không là một checker độc lập** và không được bỏ qua ủy quyền nghiệp vụ của job. Job cần mang reference tới grant có scope/thời hạn hoặc phải được re-authorize khi thực thi.

## 11. Delegation và conflict of interest

**Delegation** cho phép một principal thực hiện một số nhiệm vụ thay mặt principal khác, trong giới hạn đã phê duyệt. Điều này tạo nguy cơ SoD: người tạo có thể nhận ủy nhiệm từ checker, hoặc hai approver thực chất là cùng một principal.

Một bản ghi delegation nên có:

| Thuộc tính | Ý nghĩa |
|---|---|
| Delegator | Principal cấp ủy nhiệm |
| Delegatee | Principal nhận ủy nhiệm |
| Tenant | Phạm vi tenant |
| Actions/resources | Những quyền cụ thể được ủy nhiệm |
| Start/expiry | Thời gian hiệu lực |
| ApprovedBy | Người duyệt độc lập khi cần |
| RevokedAt | Trạng thái thu hồi |
| Reason/policyVersion | Lý do và policy áp dụng |

Các quy tắc nên đánh giá:

- Không ủy nhiệm vượt quyền hiện có của delegator hoặc sang tenant khác.
- Không cho maker tự trở thành checker qua delegation.
- Khi delegatee phê duyệt, audit cả **actor thật** và **người được đại diện**.
- Nếu checker khác nhưng cùng principal được đại diện, không tự đếm thành hai checker độc lập.
- Kiểm tra conflict-of-interest theo những thuộc tính tổ chức đã được quy định; không suy đoán quan hệ cá nhân.
- Thu hồi quyền gốc có thể làm delegation mất hiệu lực theo mô hình quyền đã chọn.

### 11.1. Độc lập theo cá nhân hoặc tổ chức

Hai tài khoản thuộc cùng một người có thể cùng thỏa phép so `actorId !== makerId` nhưng không bảo đảm tính độc lập. Với giao dịch nhạy cảm, cần quản trị vòng đời identity và liên kết tài khoản nếu có hai tài khoản làm việc. Một số tổ chức còn yêu cầu approver thuộc bộ phận khác, nhưng phải quy định rõ và dùng dữ liệu đủ tin cậy.

## 12. Break-glass và quyền tạm thời

Trong sự cố, có thể không đủ người phê duyệt. **Break-glass** là ngoại lệ có kiểm soát và được định nghĩa trước, không phải nhánh `if emergency then allow all`.

Một đường khẩn cấp hợp lệ nên quy định:

1. Ai có thể yêu cầu và kích hoạt quyền khẩn cấp.
2. Lý do/incident ID và phạm vi action, tenant, resource.
3. MFA hoặc xác minh bổ sung khi khả thi.
4. Thời hạn ngắn, giới hạn số lần thực thi và điều kiện thu hồi.
5. Audit bền vững, cảnh báo tức thì cho người giám sát độc lập.
6. Review sau sự kiện và xác nhận đã thu hồi grant, token/cache liên quan.
7. Không được tắt audit hoặc mở quyền toàn nền tảng ngoài phạm vi incident.

Grant tạm thời cũng có thể vi phạm SSD: một người đang giữ role maker có thể nhận checker trong 15 phút. Phải kiểm tra xung đột **ngay khi cấp**, không đợi đến lúc role hết hạn. Cached allow không được tồn tại quá hạn grant hoặc quá điều kiện phê duyệt.

## 13. Governance cho chính chính sách SoD

Nếu cùng một kỹ sư có thể viết, tự duyệt và triển khai policy xóa ràng buộc SoD, quy trình quản trị policy cũng mất kiểm soát.

| Giai đoạn | Người chịu trách nhiệm | Bằng chứng |
|---|---|---|
| Đề xuất | Owner nghiệp vụ mô tả rủi ro | Ticket, risk analysis |
| Thiết kế | Security/architect định nghĩa conflict matrix | Policy specification |
| Hiện thực | Engineer viết rule/test | Diff, test matrix |
| Review | Reviewer độc lập | Approval record |
| Triển khai | Release owner áp artifact đã duyệt | Version, digest, rollout log |
| Theo dõi | Ops/security xem quyết định và lỗi | Metrics, audit |
| Rà soát | Owner kiểm tra role/grant và exception | Access recertification |

Một thay đổi policy có thể mở rộng tập request `allow` mà không cấp role mới. Review cần so sánh các trường hợp allow/deny trước–sau, đặc biệt maker tự duyệt, cross-tenant và cách xử lý approval cũ.

### 13.1. Metrics vận hành

Theo dõi xung đột SSD khi cấp role, số self-approval bị deny, quorum chưa đủ, approval hết hạn, break-glass đang hiệu lực/quá hạn, p95 thời gian phê duyệt và các workflow thiếu audit. Nếu phê duyệt quá chậm, điều chỉnh năng lực checker hoặc delegation an toàn; không tự tắt SoD để cải thiện throughput.

## 14. Audit chứng minh người tạo, duyệt và thực thi

Một audit event cần cho phép truy vết identity thật, tenant, action, resource, version, quyết định và kết quả. Ví dụ:

```json
{
  "event": "refund.approval",
  "requestId": "refund_27",
  "tenantId": "tenant_A",
  "requestVersion": 3,
  "makerId": "user_an",
  "checkerId": "user_binh",
  "decision": "allow",
  "policyVersion": "refund-sod-v4",
  "payloadDigestRef": "digest_ref_3",
  "correlationId": "req_8a42",
  "approvedAt": "2026-11-28T09:00:00Z"
}
```

Tách **authorization decision** khỏi **workflow transition** và **side effect**:

- Decision có thể deny mà DB vẫn bị sửa do lỗi thứ tự kiểm tra — đây vẫn là vi phạm.
- Approval có thể được ghi thành công nhưng lệnh thực thi bên ngoài thất bại — cần biết trạng thái thực tế.
- Worker có thể retry; audit phải cho thấy liệu tiền đã được chuyển một lần hay nhiều lần.
- Không ghi raw access token, bí mật, dữ liệu thanh toán đầy đủ hoặc thông tin cá nhân không cần thiết.
- Audit log phải được bảo vệ chống sửa/xóa trái phép và có retention phù hợp.

Người checker cần thấy đúng version nội dung đang duyệt, bao gồm số tiền, người hưởng, lý do và thay đổi gần nhất; UI hỗ trợ nhận biết, còn server bảo đảm tính đúng đắn.

## 15. Ma trận kiểm thử SoD nâng cao

Fixture gồm tenant A/B; An là maker; Bình và Chi là checker; user có role đa tenant; một worker có service identity; refund R27 thuộc tenant A.

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Positive control | Bình đủ quyền duyệt R27 do An tạo | Allow |
| Self-approval | An có permission approve và là maker | Deny |
| Thiếu permission | Bình khác An nhưng thiếu approve permission | Deny |
| Sai tenant | Checker tenant B duyệt refund tenant A | Deny |
| Sai object grant | Role đủ nhưng ACL không cho refund này | Deny |
| Duplicate | Bình approve cùng version hai lần | Một phiếu hợp lệ |
| Quorum | Bình approve hai lần, chưa có Chi | Chưa đủ hai checker |
| Quorum hợp lệ | Bình và Chi đủ quyền, cùng version | Đủ số checker |
| Hai tài khoản cùng người | Checker IDs khác nhưng linked identity trùng | Deny nếu policy yêu cầu hai người thật |
| Role hierarchy | Manager gián tiếp giữ hai quyền SSD xung đột | Chặn grant/activation phù hợp |
| DSD nhiều phiên | Maker tạo ở session A, duyệt ở B | Không bypass SoD giao dịch |
| Role theo tenant | Approver ở B cố áp role sang A | Deny |
| Amount sửa sau duyệt | Version tăng | Approval cũ không được tính |
| Beneficiary sửa sau duyệt | Digest khác | Không execute |
| Approval hết hạn | now lớn hơn hoặc bằng expiresAt | Không tính |
| Revoke approval | Approval đã bị thu hồi | Không tính |
| Revoke role | Checker mất quyền trước request mới | Deny |
| Delegation | Maker được ủy nhiệm checker | Không bypass self-approval |
| Provider lỗi | Không tải được ACL hoặc approval history | Fail-closed |
| Race | Hai request Bình approve đồng thời | Unique/transaction bảo vệ |
| Worker retry | Execute message gửi hai lần | Không chuyển tiền hai lần |
| Break-glass hết hạn | Cached allow vẫn tồn tại | Không thực thi |
| Side effect khi deny | API trả 403 cho An tự approve | Không đổi DB/job/event |

### 15.1. Positive control rất quan trọng

Nếu dùng token hết hạn của maker, request có thể nhận 401 nhưng **không chứng minh** hệ thống kiểm tra self-approval. Test tốt cần:

1. Token maker hợp lệ, có quyền approve trên refund **do người khác tạo**.
2. Maker gọi approve một refund do chính mình tạo.
3. Kết quả bị deny do SoD, không phải do authentication hay schema lỗi.
4. Không có approval, state transition, event hoặc job trái quyền.

## 16. Unit test và integration test minh họa

Mã dưới sử dụng kiểu Jest; fixture và HTTP client là giả định, cần nối vào ứng dụng thực.

```ts
const NOW = Date.parse("2026-11-28T09:00:00Z");

const maker: Principal = {
  id: "user_an",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["refunds:create", "refunds:approve"])
};
const checker: Principal = {
  id: "user_binh",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["refunds:approve"])
};
const refund: Refund = {
  id: "refund_27",
  tenantId: "tenant_A",
  createdBy: maker.id,
  amountVnd: 20_000_000,
  beneficiaryId: "beneficiary_X",
  version: 3,
  status: "submitted",
  approvals: []
};
const context: TrustedContext = { nowMs: NOW, mfaFresh: true };

describe("refund separation of duties", () => {
  it("từ chối maker tự duyệt", () => {
    expect(authorizeApproval(maker, refund, context).allow)
      .toBe(false);
  });

  it("cho checker độc lập duyệt", () => {
    expect(authorizeApproval(checker, refund, context).allow)
      .toBe(true);
  });

  it("từ chối checker khác tenant", () => {
    const other = { ...checker, tenantId: "tenant_B" };
    expect(authorizeApproval(other, refund, context).allow)
      .toBe(false);
  });

  it("không đếm hai approval của cùng người", () => {
    const approval: Approval = {
      actorId: checker.id,
      tenantId: refund.tenantId,
      requestVersion: refund.version,
      approvedAtMs: NOW,
      expiresAtMs: NOW + 600000,
      revoked: false
    };
    expect(independentApprovalCount(
      { ...refund, approvals: [approval, approval] }, NOW
    )).toBe(1);
  });

  it("không đếm approval cho version cũ", () => {
    const oldApproval: Approval = {
      actorId: checker.id,
      tenantId: refund.tenantId,
      requestVersion: 2,
      approvedAtMs: NOW,
      expiresAtMs: NOW + 600000,
      revoked: false
    };
    expect(independentApprovalCount(
      { ...refund, approvals: [oldApproval] }, NOW
    )).toBe(0);
  });
});
```

Với integration test, hãy gọi API bằng token thật của fixture, kiểm tra positive/negative controls và đọc lại DB sau request. Thêm test đồng thời khi hai checker approve, khi maker sửa amount giữa check/commit, khi quyền bị thu hồi và khi worker retry. Unit test pure policy không chứng minh endpoint luôn gọi PEP.

## 17. Bài thực hành: SoD trong SaaS tài chính nhiều tenant

**Bối cảnh:** nền tảng có `viewer`, `finance_operator`, `finance_approver`, `tenant_admin`, `platform_admin`. Các API:

```text
POST /tenants/{tenantId}/refunds
POST /tenants/{tenantId}/refunds/{id}/submit
POST /tenants/{tenantId}/refunds/{id}/approvals
POST /tenants/{tenantId}/refunds/{id}/execute
POST /tenants/{tenantId}/role-requests
POST /tenants/{tenantId}/role-requests/{id}/approve
```

Quy tắc giả định: maker không tự duyệt; hoàn tiền từ 5 triệu cần hai checker độc lập; sửa amount/beneficiary làm mất hiệu lực approval; cấp quyền admin cần quy trình riêng; ngoại lệ khẩn cấp phải được ghi nhận và hậu kiểm.

**Yêu cầu thực hiện:**

1. Viết ma trận SSD, DSD và workflow SoD cho các quyền quan trọng.
2. Mô hình hóa subject–action–resource–context của từng endpoint; xác định nguồn dữ liệu tin cậy.
3. Vẽ state machine và điều kiện chuyển trạng thái với version/approval.
4. Thiết kế approval table, unique constraint, kiểm tra quorum và cách thu hồi.
5. Viết policy ngăn self-approval, cross-tenant approval, role hierarchy xung đột và ủy nhiệm sai.
6. Thiết kế transaction để hai request approve đồng thời không tạo hai phiếu.
7. Gắn approval với nội dung/version để worker không thể thực thi payload đã bị sửa.
8. Thiết kế idempotency khi worker nhận lệnh thực thi hai lần.
9. Mô tả break-glass có TTL, cảnh báo và kiểm toán độc lập.
10. Viết test dương/âm, concurrency test và kiểm tra DB, queue, event, audit sau mỗi request.

**Tiêu chí hoàn thành:** người tạo không thể tự hoàn tất giao dịch rủi ro; mọi approval phải đến từ checker hợp lệ, độc lập theo policy, đúng tenant/resource/version; worker chỉ thực thi khi đủ bằng chứng còn hiệu lực; ngoại lệ có scope, thời hạn và audit.

## 18. Những nguyên tắc cần nhớ

1. **SoD kiểm soát tổ hợp quyền và trình tự hành động**, bổ sung cho RBAC, ABAC, ACL, tenant isolation và least privilege.
2. **SSD kiểm soát quyền được gán, DSD kiểm soát quyền kích hoạt, workflow SoD kiểm soát ai đã làm gì trên từng đối tượng.**
3. **MFA hoặc hai tài khoản không tự tạo hai người duyệt độc lập**; quorum phải đếm checker hợp lệ theo tiêu chí nghiệp vụ.
4. **Một quyền approve hợp lệ chưa đủ:** vẫn phải kiểm tra maker, object, tenant, version, trạng thái và context.
5. **Approval phải gắn với nội dung đã duyệt**, và thay đổi nội dung nhạy cảm phải làm mất hiệu lực approval cũ.
6. **Transaction, unique constraint, version và idempotency** ngăn duplicate approvals, TOCTOU và thực thi lặp.
7. **Delegation, role hierarchy, service account, break-glass và cache** có thể tạo đường lách SoD nếu không được đưa vào threat model.
8. **Governance phải có review độc lập, audit và kiểm thử hồi quy**; một hàm so ID ở UI không thể thay thế ràng buộc server.

