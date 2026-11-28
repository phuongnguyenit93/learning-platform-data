# Sensitive operation — Bảo vệ thao tác nhạy cảm ở cấp chức năng

> **Chương:** Function-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Nhận diện các chức năng gây hậu quả lớn, cấp quyền **theo action nghiệp vụ**, kiểm tra đúng đối tượng và tenant, bổ sung điều kiện xác minh/phê duyệt, rồi thực thi tại server theo nguyên tắc mặc định từ chối.

Một nhân viên có thể đọc hóa đơn và lập yêu cầu hoàn tiền. Khi ứng dụng bổ sung nút **“Phê duyệt hoàn tiền”**, lập trình viên tái dùng middleware `isStaff` vì “đều là tính năng tài chính”. Kết quả: mọi nhân viên có role staff đều có thể gọi `POST /refunds/:id/approve`, kể cả khi họ không được giao thẩm quyền duyệt.

Đây là ví dụ **Broken Function Level Authorization (BFLA)**: hệ thống không bảo vệ đúng **chức năng nghiệp vụ**. Nếu API còn cho phép người gọi sửa ID để phê duyệt bản ghi tenant khác, hệ thống đồng thời có thể mắc **Broken Object Level Authorization (BOLA/IDOR)**.

**Sensitive operation (thao tác nhạy cảm)** là thao tác có thể gây tác động đáng kể tới tiền, quyền truy cập, dữ liệu riêng tư, trạng thái nghiệp vụ, tính toàn vẹn hoặc khả năng khôi phục của hệ thống. Điểm cốt lõi không nằm ở việc đặt nút dưới trang “Admin”, mà là **người gọi được phép thực hiện chính action đó trên đúng resource và trong đúng context hay không**.

Sau bài học, người học có thể:

- Phân biệt sensitive operation với chức năng thông thường và phân loại theo rủi ro.
- Thiết kế tên permission riêng cho approve, execute, export, changeRole, publish và delete.
- Kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant, separation of duties và MFA.
- Xây dựng policy/PDP và điểm chặn PEP phía server có hành vi **fail closed**.
- Bảo vệ state transition, chống TOCTOU, retry, replay, CSRF, tác vụ bất đồng bộ và self-grant.
- Kiểm thử luồng thực từ API đến DB/provider, kết hợp audit và phát hiện dấu hiệu lạm dụng.

## 1. Sensitive operation là gì?

Một action được xem là nhạy cảm khi **một lần thực thi sai quyền cũng có thể gây hậu quả lớn** hoặc khó khôi phục. Ví dụ:

| Nhóm chức năng | Action | Rủi ro điển hình |
|---|---|---|
| Quản trị người dùng | `tenant.membership.changeRole` | Tự nâng quyền hoặc cấp đặc quyền sai |
| Chính sách bảo mật | `policy.publish` | Mở rộng quyền toàn hệ thống |
| Thanh toán | `refund.approve`, `payment.transfer` | Duyệt hoặc chuyển tiền trái phép |
| Hóa đơn | `invoice.approve` | Tự duyệt chứng từ mình lập |
| Dữ liệu nhân sự | `payroll.exportBulk` | Lộ dữ liệu thu nhập hàng loạt |
| Dữ liệu khách hàng | `customer.exportPII` | Xuất thông tin cá nhân ngoài scope |
| Tài liệu | `document.shareExternal` | Chia sẻ tài liệu riêng tư ra ngoài |
| Tài liệu | `document.deletePermanently` | Mất dữ liệu khó khôi phục |
| Bí mật hệ thống | `apiKey.create`, `credential.rotate` | Phát hành hoặc thay bí mật nhạy cảm |
| Hạ tầng | `backup.restore`, `production.deploy` | Thay trạng thái hệ thống sản xuất |
| Kiểm toán | `audit.retention.change` | Giảm khả năng điều tra và truy vết |

Không phải mọi hệ thống đều coi những thao tác giống nhau là cùng mức rủi ro. Mức bảo vệ phụ thuộc vào **tác động, loại dữ liệu, giá trị giao dịch, phạm vi tenant và quy trình nghiệp vụ**. Ví dụ cập nhật một tiêu đề nội bộ thường ít nhạy cảm hơn xóa vĩnh viễn bản ghi hoặc xuất tất cả hợp đồng.

### Dấu hiệu nhận diện

Một chức năng nên được đưa vào danh mục cần bảo vệ đặc biệt nếu nó:

1. Thay đổi **quyền, vai trò, policy, khóa truy cập hoặc danh tính dịch vụ**.
2. Tạo **giao dịch tiền**, phê duyệt nghĩa vụ hoặc thay đổi nguồn lực không dễ hoàn tác.
3. Tiết lộ hoặc xuất dữ liệu **trên quy mô lớn** hoặc cho đối tượng bên ngoài.
4. Xóa dữ liệu vĩnh viễn, bỏ bảo vệ hoặc thay đổi tiến trình vận hành quan trọng.
5. Có hiệu ứng **liên tenant, đa đối tượng hoặc xuyên hệ thống**.
6. Có yêu cầu **hai người độc lập** hoặc bằng chứng phê duyệt theo quy trình.
7. Chỉ cần một lệnh sai có thể gây tác động lớn, ngay cả khi API không bị gọi nhiều lần.

## 2. Phân biệt function-level với object-level và authentication

Ba loại câu hỏi phải được trả lời riêng:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Authentication** | Ai đang gọi? | Token hợp lệ đại diện `u18` |
| **Function-level authorization** | Có được dùng chức năng này? | `u18` có permission `refund.approve` không? |
| **Object-level authorization** | Có được thực hiện trên bản ghi này? | `refund-r42` có thuộc tenant được phép và phân công cho `u18`? |
| **Context-aware authorization** | Có đủ điều kiện hiện hành? | Refund còn pending, có MFA mới, không tự duyệt? |
| **Enforcement** | Kết quả có được thực thi đúng không? | DB chỉ chuyển `pending -> approved` khi đủ điều kiện |

Một user đã đăng nhập không tự có quyền approve. Một user có quyền đọc refund không tự có quyền execute. Một approver có role hợp lệ ở tenant A không tự duyệt bản ghi tenant B.

**BFLA** xảy ra khi endpoint nhạy cảm không được ràng buộc với đúng chức năng/permission. **BOLA** xảy ra khi quyền trên từng object không được kiểm. Cả hai có thể tồn tại trong cùng API.

### Sai lầm cơ bản

~~~ts
// KHÔNG AN TOÀN: mọi staff có thể phê duyệt.
if (actor.role === "staff") {
  await refunds.approve(refundId);
}
~~~

Thay vì dùng một nhãn chung, API phải yêu cầu `refund.approve` và policy phải xét dữ liệu refund thật, membership, tenant, assignment và quy trình.

## 3. Thiết kế permission theo hành động nghiệp vụ

Không nên đặt tên quyền nhạy cảm bằng những từ quá rộng:

~~~text
admin
finance.manage
invoice.write
refund.*
system.all
~~~

Ưu tiên action có ý nghĩa rõ:

~~~text
refund.request
refund.approve
refund.execute
refund.cancel
invoice.submit
invoice.approve
tenant.membership.changeRole
policy.publish
report.exportBulk
document.shareExternal
document.deletePermanently
~~~

**Permission name không phải PERMIT.** `refund.approve` cho biết hành động cần kiểm tra, còn quyết định cuối phụ thuộc subject/resource/tenant/context.

### Phân tách các bước khác nhau

~~~text
Requester:
  refund.request

Approver:
  refund.approve

Executor service:
  refund.execute
~~~

Tách action giúp:

- Cấp đúng vai trò và kiểm soát quyền tối thiểu.
- Kiểm tra Separation of Duties (SoD).
- Giới hạn scope và điều kiện của từng bước.
- Kiểm toán ai tạo, ai duyệt, ai thực hiện giao dịch.
- Thu hồi từng khả năng mà không phải thu hồi cả role tài chính.

Ngay cả khi cùng một endpoint tự động nối nhiều bước, mọi **hiệu ứng nhạy cảm** vẫn cần được bao phủ bởi chính sách có chủ đích. Không dùng quyền cập nhật bản nháp để ngầm cấp quyền xuất bản hoặc chuyển tiền.

## 4. Đánh giá rủi ro và lớp bảo vệ phù hợp

Một hệ thống có thể phân hạng nội bộ:

| Mức minh họa | Chức năng | Lớp bảo vệ cân nhắc |
|---|---|---|
| Normal | `document.updateTitle` | Permission, owner, tenant, state |
| Elevated | `document.shareExternal` | Permission riêng, classification, người nhận, audit |
| Elevated | `customer.exportPII` | Export permission, field scope, MFA mới, audit |
| Critical | `refund.execute` | SoD, trạng thái đã phê duyệt, idempotency, reconciliation |
| Critical | `membership.changeRole` | Chống self-grant, hạn chế role đích, step-up |
| Critical | `policy.publish` | Review, phê duyệt, version, rollback, audit |
| Critical | `audit.retention.change` | Tách nhiệm vụ và bằng chứng quản trị |

Đây là **gợi ý thiết kế**, không phải bảng phân loại chuẩn bắt buộc. Một thay đổi chính sách ở hệ thống nhỏ và một thay đổi permission toàn tổ chức có thể cần các mức kiểm soát rất khác nhau.

**Không nên nhầm “đã MFA” với “đã được cấp quyền”**. MFA làm tăng độ tin cậy của xác thực; nó không thay role/permission.

## 5. Ví dụ xuyên suốt: yêu cầu hoàn tiền của hai tenant

Giả sử có dữ liệu:

~~~text
Tenant t1:
  u17 = refund_requester
  u18 = refund_approver
  u19 = tenant_admin

Tenant t2:
  u18 = viewer
  u20 = refund_approver

Refunds:
  r42: tenant=t1, createdBy=u17, assignedApprover=u18,
       status=pending, amountMinor=3500000, currency=VND
  r43: tenant=t1, createdBy=u18, assignedApprover=u18,
       status=pending, amountMinor=1200000, currency=VND
  r44: tenant=t1, createdBy=u17, assignedApprover=u19,
       status=pending, amountMinor=1500000, currency=VND
  r45: tenant=t2, createdBy=u20, assignedApprover=u18,
       status=pending, amountMinor=1000000, currency=VND
~~~

Chính sách minh họa:

- `refund.request` dành cho requester thuộc tenant của yêu cầu.
- `refund.approve` chỉ cho role `refund_approver`, trên yêu cầu được giao.
- Người duyệt **không được là người tạo**.
- Refund phải đang `pending` và số tiền trong giới hạn được phê duyệt.
- Thao tác nhạy cảm yêu cầu MFA gần đây và thiết bị đạt điều kiện quản trị nếu policy quy định.
- `refund.execute` chỉ thực hiện sau approval hợp lệ, qua actor/service có quyền riêng.
- `tenant_admin` không tự có quyền approve hoặc execute.

| Request | Decision | Lý do |
|---|---|---|
| `u18` approve `r42`, MFA mới | `PERMIT` | Role, tenant, assignment, SoD hợp lệ |
| `u17` approve `r42` | `DENY` | Không có role, đồng thời là creator |
| `u18` approve `r43` | `DENY` | Tự phê duyệt yêu cầu do mình tạo |
| `u18` approve `r44` | `DENY` | Không được phân công |
| `u19` approve `r42` | `DENY` | Tenant admin không tự là approver |
| `u18` approve `r45` | `DENY` | Trong t2 chỉ có role viewer |
| `u20` approve `r45` | `DENY` | Creator và approver trùng nhau |
| Approver gọi lại khi refund đã approved | Không được phê duyệt lần hai | Status không còn pending |
| Approver đúng role nhưng MFA quá hạn | Chưa `PERMIT` | Cần step-up và tái đánh giá |

Các số tiền và role là dữ liệu giả định học tập. Trong hệ thống thật, ngưỡng giao dịch và phê duyệt đa cấp phải được chủ sở hữu nghiệp vụ xác định.

## 6. RBAC, ABAC, object-level và tenant trong một quyết định

Logic:

~~~text
PERMIT refund.approve nếu:
  subject hợp lệ
  AND membership.active
  AND membership.tenantId = refund.tenantId
  AND membership.userId = subject.id
  AND membership.role = refund_approver
  AND refund.assignedApproverId = subject.id
  AND refund.createdBy != subject.id
  AND refund.status = pending
  AND amount phù hợp ngưỡng policy
  AND MFA/thiết bị/ngữ cảnh bắt buộc hợp lệ
Ngược lại: không thực hiện approve.
~~~

| Mô hình | Điều kiện | Ý nghĩa |
|---|---|---|
| **RBAC** | Role `refund_approver` | Có khả năng yêu cầu chức năng |
| **Object-level** | `assignedApproverId` | Chỉ trên bản ghi được giao |
| **Tenant isolation** | Scope membership trùng tenant của refund | Không áp quyền tenant A sang B |
| **ABAC** | Status, amount, currency, classification | Chỉ phù hợp trạng thái và ngưỡng |
| **SoD** | `createdBy != actor.id` | Ngăn tự duyệt |
| **Context** | MFA mới, posture, tín hiệu rủi ro | Giảm nguy cơ phiên bị lạm dụng |
| **Deny by default** | Không có PERMIT tường minh | Không thực thi |

Một policy chỉ kiểm `role=refund_approver` mà bỏ tenant và resource sẽ dẫn tới lỗi object-level. Một policy chỉ kiểm `assignedApproverId` mà bỏ role có thể cho người được phân công từ trước tiếp tục duyệt khi đã bị thu hồi quyền.

## 7. Separation of Duties: maker–checker và four-eyes

**Maker–checker** là nguyên tắc người tạo yêu cầu và người phê duyệt phải độc lập theo quy định. **Four-eyes principle** thường yêu cầu ít nhất hai người độc lập tham gia kiểm soát một thao tác.

Có hai dạng SoD:

- **Static SoD (SSD):** Không cho gán đồng thời tổ hợp role xung đột theo chính sách. Ví dụ không cấp `refund_requester` và `refund_approver` cho cùng một người trong một scope nếu tổ chức quy định tuyệt đối.
- **Dynamic SoD (DSD):** Có thể giữ nhiều role nhưng **không được tự phê duyệt yêu cầu cụ thể do chính mình tạo**.

~~~text
Refund r42:
  createdBy = u17
  assignedApprover = u18
  approvedBy = u18  -> hợp lệ nếu đủ điều kiện

Refund r43:
  createdBy = u18
  assignedApprover = u18
  approvedBy = u18  -> DENY vì tự duyệt
~~~

**Hai lần nhấn Approve của cùng user không phải two-person approval**. Khi yêu cầu nhiều người duyệt, hệ thống phải xác nhận **actor ID độc lập**, người duyệt có quyền ở từng cấp, trạng thái còn hợp lệ, và có cơ chế bảo vệ record approval khỏi sửa/xóa trái phép.

Một composite role chứa cả requester và approver cũng phải được đánh giá SoD trên **toàn bộ quyền suy ra**, không chỉ assignment trực tiếp.

## 8. Step-up authentication: xác minh lại trước thao tác rủi ro

Một policy có thể yêu cầu MFA gần thời điểm approve:

~~~text
T0: u18 đăng nhập và có quyền refund.approve.
T1: u18 yêu cầu approve r42.
T2: PDP thấy MFA đã quá thời hạn.
T3: PEP trả STEP_UP_REQUIRED, không cập nhật DB.
T4: u18 hoàn tất MFA được server xác minh.
T5: Tải lại membership/refund và đánh giá policy mới.
T6: Chỉ thực thi nếu final PERMIT.
~~~

**STEP_UP_REQUIRED không đồng nghĩa PERMIT.** Backend không được thay trạng thái trước khi challenge hoàn tất.

Các yêu cầu:

1. `mfaVerifiedAt` đến từ hệ thống xác thực đáng tin, không từ body.
2. Thời hạn MFA tùy loại action/giá trị rủi ro, không bắt buộc giống nhau.
3. Challenge cần gắn đúng session/actor và bảo vệ theo cơ chế xác thực.
4. Sau step-up phải **đánh giá lại đầy đủ** tenant, resource, status, role, amount.
5. MFA không cứu được một request thiếu permission.
6. Thiếu dữ liệu MFA khi policy yêu cầu thì không được tự đánh dấu thành hợp lệ.
7. Worker không có người trực tiếp đăng nhập cần một mô hình service identity và ủy quyền khác, không gán MFA giả tạo.

## 9. Các thuộc tính ngữ cảnh có thể bắt buộc

| Attribute | Ví dụ dùng cho sensitive operation | Dữ liệu đáng tin |
|---|---|---|
| Amount | Khoản hoàn tiền trên ngưỡng cần cấp duyệt cao hơn | Giá trị giao dịch từ DB |
| Currency | Giới hạn khác nhau theo đồng tiền | Currency trên bản ghi và cấu hình policy |
| MFA age | Bắt xác thực lại trước refund/role change | Authentication service |
| Device posture | Chỉ dùng thiết bị được quản lý khi xuất PII | Device management integration |
| Network zone | Kênh kết nối được quản lý khi cần | Trusted edge/gateway |
| Resource state | Chỉ duyệt refund pending | DB/workflow state |
| Assignment | Người được phân công duyệt | Server-side assignment |
| Time window | Chỉ execute trong cửa sổ vận hành | Đồng hồ server |
| Approval evidence | Đủ phê duyệt độc lập | Kho approval có kiểm soát |
| Policy version | Quyết định dùng chính sách nào | PAP/PDP |

Các tín hiệu địa điểm IP/GeoIP có thể sai lệch, do VPN hoặc proxy. Nếu dùng làm điều kiện, phải xác định nguồn và phạm vi phù hợp; **không dùng vị trí tự khai để cấp quyền nhạy cảm**.

Không nhất thiết mọi operation phải cần mọi thuộc tính. Thuộc tính nào **bắt buộc theo policy** mà thiếu hoặc lỗi thì không được cho phép thông qua giả định thuận lợi.

## 10. Luồng bảo vệ sensitive operation tại server

~~~mermaid
flowchart TD
    A[Request approve refund] --> B[Authentication xác minh actor]
    B --> C[PEP xác định refund.approve]
    C --> D[PIP tải membership refund MFA và device]
    E[PAP quản lý policy version và ngưỡng] --> F[PDP đánh giá]
    D --> F
    F --> G{Final decision?}
    G -- DENY hoặc lỗi --> H[PEP chặn]
    G -- STEP_UP_REQUIRED --> I[Yêu cầu MFA, không thực thi]
    G -- PERMIT --> J[Guarded state transition]
    J --> K[DB xác nhận kết quả]
    H --> L[Audit]
    I --> L
    K --> L
~~~

**PEP (Policy Enforcement Point)** chặn ở API, service, worker; **PDP (Policy Decision Point)** đánh giá chính sách; **PIP (Policy Information Point)** cung cấp membership/record/context; **PAP (Policy Administration Point)** quản lý chính sách và phiên bản.

Một ứng dụng nhỏ có thể gộp các vai trò trong backend, nhưng không được bỏ trách nhiệm thực thi. Sơ đồ frontend chỉ hỗ trợ hiển thị, không phải ranh giới bảo mật.

Khi engine trả `NOT_APPLICABLE` hoặc `INDETERMINATE`, PEP phải xử lý thành **không thực thi** nếu không có quyết định PERMIT cuối đáng tin. Không tự `ALLOW` khi policy service timeout.

## 11. TypeScript: mô hình hóa quyền approve

Dùng **số nguyên đơn vị tiền nhỏ nhất** để mô tả amount, tránh sai số của số thực; production cần lựa chọn kiểu tiền và cấu hình ngưỡng theo currency phù hợp.

~~~ts
type Role =
  | "refund_requester"
  | "refund_approver"
  | "tenant_admin"
  | "viewer";

type RefundAction =
  | "refund.request"
  | "refund.approve"
  | "refund.execute";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Refund = {
  id: string;
  tenantId: string;
  createdBy: string;
  assignedApproverId: string | null;
  status: "draft" | "pending" | "approved" | "executed" | "rejected";
  amountMinor: number;
  currency: "VND" | "USD";
};

type SecurityContext = {
  requestedTenantId: string;
  mfaVerifiedAtMs: number | null;
  nowMs: number;
  deviceManaged: boolean | null;
};

type PolicyConfig = {
  policyVersion: string;
  maxApprovalMinorByCurrency: Record<Refund["currency"], number>;
  mfaMaxAgeMs: number;
  requireManagedDevice: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
  policyVersion: string;
};

const config: PolicyConfig = {
  policyVersion: "refund-approval-v3",
  maxApprovalMinorByCurrency: {
    VND: 5_000_000,
    USD: 200_00
  },
  mfaMaxAgeMs: 5 * 60 * 1000,
  requireManagedDevice: true
};

function makeDecision(
  effect: Decision["effect"],
  reasonCode: string,
  policy: PolicyConfig
): Decision {
  return { effect, reasonCode, policyVersion: policy.policyVersion };
}

function freshMfa(
  verifiedAt: number | null,
  nowMs: number,
  maxAgeMs: number
): boolean {
  return verifiedAt !== null &&
    Number.isFinite(verifiedAt) &&
    Number.isFinite(nowMs) &&
    verifiedAt <= nowMs &&
    nowMs - verifiedAt <= maxAgeMs;
}
~~~

**Lưu ý:** `200_00` là 20.000 đơn vị tiền nhỏ nhất (tương ứng 200 USD nếu dùng cent) chỉ để minh họa; ngưỡng thực phải được phê duyệt, và `VND` có cách biểu diễn đơn vị nhỏ nhất theo hợp đồng tiền tệ riêng. Không lấy ngưỡng policy từ client.

## 12. TypeScript: đánh giá chính sách approve đầy đủ

~~~ts
function decideRefundApproval(
  subject: Subject,
  membership: Membership | null,
  action: RefundAction,
  refund: Refund,
  context: SecurityContext,
  policy: PolicyConfig
): Decision {
  const deny = (reason: string): Decision =>
    makeDecision("DENY", reason, policy);

  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.requestedTenantId ||
    refund.tenantId !== context.requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  // Policy này chỉ cấp action approve; action khác có policy riêng.
  if (action !== "refund.approve") return deny("ACTION_NOT_GRANTED");
  if (membership.role !== "refund_approver") {
    return deny("APPROVER_ROLE_REQUIRED");
  }
  if (refund.assignedApproverId !== subject.id) {
    return deny("NOT_ASSIGNED_APPROVER");
  }
  if (refund.createdBy === subject.id) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (refund.status !== "pending") {
    return deny("REFUND_NOT_PENDING");
  }

  const threshold = policy.maxApprovalMinorByCurrency[refund.currency];
  if (!Number.isSafeInteger(refund.amountMinor) ||
      refund.amountMinor <= 0 ||
      !Number.isSafeInteger(threshold) ||
      refund.amountMinor > threshold) {
    return deny("AMOUNT_OUT_OF_SCOPE");
  }

  if (policy.requireManagedDevice &&
      context.deviceManaged !== true) {
    return deny("MANAGED_DEVICE_REQUIRED");
  }

  if (!freshMfa(
    context.mfaVerifiedAtMs,
    context.nowMs,
    policy.mfaMaxAgeMs
  )) {
    return makeDecision(
      "STEP_UP_REQUIRED",
      "RECENT_MFA_REQUIRED",
      policy
    );
  }

  return makeDecision(
    "PERMIT",
    "ASSIGNED_APPROVER_ALLOWED",
    policy
  );
}
~~~

Đặc điểm:

- Mọi nhánh PERMIT đều qua **membership, tenant và action cụ thể**.
- Role approver chưa đủ: phải đúng refund và người được phân công.
- Không cho tự duyệt hoặc approve bản ghi đã chuyển trạng thái.
- Số tiền và currency thực phải đến từ DB, không từ body.
- Device posture/MFA do nguồn tin cậy cung cấp; challenge không có tác động approve.
- Tên action khác (bao gồm `refund.execute`) bị DENY trong policy này.
- Policy mới hoặc dữ liệu runtime không nhận diện không tự dẫn tới ALLOW.

**Đây là policy ví dụ cho một cấp duyệt**. Nhiều chữ ký hoặc ngưỡng approval theo role cần thêm quy tắc, bằng chứng và chuyển trạng thái riêng.

### Unit test cho điều kiện quan trọng

~~~ts
const now = 1_800_000_000_000;
const approver: Subject = { id: "u18", suspended: false };
const membership: Membership = {
  userId: "u18", tenantId: "t1",
  role: "refund_approver", active: true
};
const refund: Refund = {
  id: "r42", tenantId: "t1",
  createdBy: "u17", assignedApproverId: "u18",
  status: "pending", amountMinor: 3_500_000, currency: "VND"
};
const context: SecurityContext = {
  requestedTenantId: "t1",
  mfaVerifiedAtMs: now - 60_000,
  deviceManaged: true,
  nowMs: now
};

expect(decideRefundApproval(
  approver, membership, "refund.approve", refund, context, config
).effect).toBe("PERMIT");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  { ...refund, createdBy: "u18" }, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  { ...refund, tenantId: "t2" }, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.execute", refund, context, config
).effect).toBe("DENY");

expect(decideRefundApproval(
  approver, membership, "refund.approve",
  refund, { ...context, mfaVerifiedAtMs: null }, config
).effect).toBe("STEP_UP_REQUIRED");
~~~

Unit test PDP **không chứng minh API thực tế đã gọi PDP**. Cần integration test qua controller/repository và kiểm kết quả DB.

## 13. Endpoint nhạy cảm phải ánh xạ permission đúng

| API/operation | Permission cần đánh giá | Không nên tái dùng |
|---|---|---|
| `GET /refunds/:id` | `refund.read` | Không dùng cho approve |
| `POST /refunds` | `refund.request` | Không đồng nghĩa execute |
| `POST /refunds/:id/approve` | `refund.approve` | Không dùng `isStaff` |
| `POST /refunds/:id/execute` | `refund.execute` | Không suy từ approve |
| `POST /reports/export` | `report.exportBulk` | Không suy từ `report.read` |
| `PATCH /tenant/members/:id/role` | `tenant.membership.changeRole` | Không suy từ `tenant.read` |
| `POST /policies/:id/publish` | `policy.publish` | Không suy từ `policy.read` |
| `DELETE /documents/:id/permanent` | `document.deletePermanently` | Không suy từ `document.update` |

HTTP `POST`, `PATCH` hay `DELETE` không đủ mô tả quyền. Tên permission và hợp đồng bảo mật phải **đi theo hậu quả nghiệp vụ**.

### Middleware đúng action chưa đủ object-level

~~~ts
// Sai: chỉ role staff.
router.post("/refunds/:id/approve", requireStaff, approve);

// Chưa đủ: có permission approve nhưng có thể phê duyệt mọi ID.
router.post("/refunds/:id/approve",
  requirePermission("refund.approve"), approve);
~~~

Cần thêm **membership của đúng tenant**, refund thực tế, assigned approver, creator, amount, status, MFA, SoD và cơ chế thực thi.

Ẩn nút “Approve” trên UI không bảo vệ endpoint. User có thể gọi trực tiếp bằng công cụ HTTP hoặc API client cũ.

## 14. PEP phía server và hành vi khi policy không cho phép

Pseudocode:

~~~ts
async function approveRefund(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const refundId = parseRefundId(request.params.refundId);
  if (!tenantId || !refundId) return http(400);

  const [membership, refund] = await Promise.all([
    memberships.findForUserAndTenant(actor.id, tenantId),
    refunds.findByIdAndTenant(refundId, tenantId)
  ]);
  if (!membership || !refund) return http(404);

  const ctx = await trustedSecurityContext(request, tenantId);
  const result = decideRefundApproval(
    actor, membership, "refund.approve", refund, ctx, config
  );
  await auditDecision(request, actor, refund, result);

  if (result.effect === "STEP_UP_REQUIRED") {
    return beginStepUpMfa(actor, refund, request);
  }
  if (result.effect !== "PERMIT") return http(403);

  const updated = await refunds.approveIfStillAuthorized({
    actorId: actor.id, tenantId, refundId
  });
  await auditEnforcement(request, refundId, updated);
  return updated ? http(204) : http(409);
}
~~~

Các hàm `http`, `parse...`, `trustedSecurityContext` và repository là **interface minh họa**, không phải thư viện có sẵn. Production phải định nghĩa lỗi/transaction, độ bền audit và điều kiện policy trong lúc ghi.

**Điều không được vi phạm:** PEP chỉ cho phép action sau `PERMIT` cuối cùng hợp lệ. Nếu PDP lỗi, PIP thiếu dữ liệu hoặc policy không áp dụng, không có quyền thực thi; `STEP_UP_REQUIRED` chỉ là bước chờ xác minh.

## 15. State machine và TOCTOU ở database

Một chính sách có thể cho `PERMIT` khi refund còn `pending`, nhưng ở thời điểm ghi, status đã đổi hoặc membership bị thu hồi:

~~~text
T0: PDP -> PERMIT approve r42.
T1: Một worker khác reject r42.
T2: PEP vẫn UPDATE r42 theo ID.
~~~

Đây là **time-of-check to time-of-use (TOCTOU)**. Với operation nhạy cảm, phải kiểm điều kiện còn hiệu lực ở lúc ghi.

Ví dụ PostgreSQL:

~~~sql
-- $1: refund ID đã validate
-- $2: tenant ID đã validate
-- $3: actor ID từ phiên xác thực
-- $4: ngưỡng tiền theo policy đã phê duyệt
UPDATE refunds AS r
SET status = 'approved',
    approved_by = $3,
    approved_at = CURRENT_TIMESTAMP
WHERE r.id = $1
  AND r.tenant_id = $2
  AND r.status = 'pending'
  AND r.assigned_approver_id = $3
  AND r.created_by <> $3
  AND r.amount_minor > 0
  AND r.amount_minor <= $4
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = r.tenant_id
      AND m.role = 'refund_approver'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING r.id, r.status;
~~~

Nếu không có hàng trong `RETURNING`, **không báo đã phê duyệt thành công**.

**Giới hạn:** Truy vấn chưa kiểm được MFA/device posture. Chúng phải được PEP xác minh bằng dữ kiện tin cậy trước khi chạy. Khi membership và refund thay đổi đồng thời, thiết kế transaction isolation, locking/version và cơ chế đồng bộ phải đáp ứng yêu cầu thu hồi quyền. Một truy vấn `UPDATE` không tự giải quyết tất cả race liên dịch vụ.

### State transition hợp lệ

~~~text
draft -> pending -> approved -> executed
                \-> rejected
~~~

Không cho `draft -> executed` hoặc `rejected -> approved` chỉ vì actor có một role mạnh. Action và bước chuyển trạng thái đều phải được bảo vệ.

## 16. Idempotency, retry và giao dịch tài chính

Ngay cả khi permission đúng, thao tác execute có thể tạo **giao dịch kép** nếu client/worker retry:

~~~text
Lần 1: execute refund -> provider thành công, response timeout.
Lần 2: client retry -> execute thêm một lần nếu không idempotent.
~~~

Cần phối hợp:

1. **Idempotency key** đúng scope actor, tenant, action, resource/operation.
2. **Unique constraint** ở trạng thái hoặc bảng execution.
3. **State transition có điều kiện** không thể chạy nhiều lần không kiểm soát.
4. **Transactional outbox** khi cần nối DB với queue/event.
5. **Idempotent consumer**, retry và reconciliation với payment provider.
6. Audit mọi attempt và outcome, không giả định timeout nghĩa là giao dịch thất bại.

~~~sql
CREATE UNIQUE INDEX ux_refund_execution_refund
ON refund_executions(refund_id);
~~~

Constraint này chỉ giúp ngăn trùng record execution trong DB; nó **không tự bảo đảm** API provider không chạy hai lần khi service bị sập giữa lúc gửi lệnh và lưu kết quả. Cần dùng cơ chế idempotency/reconciliation của provider khi hỗ trợ.

**Idempotency là lớp bảo đảm thực thi, không phải authorization.** Một user không có quyền execute vẫn phải bị DENY dù idempotency key hợp lệ.

## 17. CSRF, replay, rate limit và UI confirmation

Các lớp bảo vệ phụ trợ có vai trò khác nhau:

| Cơ chế | Ngăn điều gì? | Không thay thế |
|---|---|---|
| **Authorization** | Actor thực hiện function vượt quyền | Vẫn cần object/context |
| **MFA/step-up** | Lạm dụng phiên mà không có xác minh bổ sung | Không cấp role |
| **CSRF defense** | Site ngoài kích hoạt hành động khi cookie tự gửi | Không chứng minh được permission |
| **Idempotency/replay protection** | Side effect trùng khi retry/phát lại | Không xác minh actor được phép |
| **Rate limit** | Thử liên tục hoặc lạm dụng tần suất | Không từ chối một request trái quyền |
| **UI confirmation** | Bấm nhầm hoặc thao tác thiếu nhận biết | Không chặn API trực tiếp |
| **Audit** | Truy vết, phát hiện và đối soát | Không tự chặn thao tác trái phép |

Nếu ứng dụng dùng **cookie authentication**, endpoint thay trạng thái thường cần biện pháp chống CSRF phù hợp, ví dụ CSRF token, Origin validation và SameSite theo kiến trúc. Với webhook, chữ ký nguồn và giới hạn thời gian giúp ngăn message giả/replay, nhưng chữ ký hợp lệ **không thay** kiểm trạng thái operation và scope.

Một màn xác nhận “Bạn chắc chắn muốn hoàn tiền?” có ích cho trải nghiệm, nhưng PEP server vẫn phải kiểm permission và amount thực. Nếu request được gửi một lần trái quyền, rate limit cao hay thấp không làm nó hợp lệ.

## 18. Chống self-grant qua thao tác thay vai trò

Một thao tác đặc biệt nhạy cảm là `tenant.membership.changeRole`.

Nếu admin tenant có thể gán **bất kỳ role nào**, họ có thể tự cấp `refund_executor` hoặc `security_policy_admin`, rồi thực hiện việc mà ban đầu bị DENY.

Policy thay role phải xét:

- Actor có quyền `changeRole` ở **tenant đích** không?
- Role đích có nằm trong **danh sách role mà actor được phép cấp** không?
- Có đang tự nâng quyền hoặc cấp global role từ tenant scope không?
- Có vi phạm SSD/DSD hoặc hạn chế người dùng cùng role không?
- Có cần MFA, phê duyệt thứ hai hoặc thời hạn cho grant không?
- Audit có ghi actor, target, role trước/sau và lý do không?
- Cache/phiên có bị làm mới phù hợp sau thay đổi không?

~~~ts
// KHÔNG AN TOÀN: role đích do client tự chọn mà không xét chính sách.
if (actor.role === "tenant_admin") {
  await membershipRepo.setRole(
    request.params.userId,
    request.body.targetRole
  );
}
~~~

Đừng dùng quyền quản lý thành viên như cách suy ra **mọi** quyền dữ liệu. Quản trị role và phê duyệt tài chính là các trách nhiệm nghiệp vụ độc lập.

## 19. Service account, ủy quyền và job bất đồng bộ

Một luồng có thể gồm:

~~~text
u18 phê duyệt refund r42.
payment-worker nhận job execute r42.
Worker có service identity riêng.
Worker thực hiện sau khi kiểm tra approval hợp lệ.
~~~

Các điểm kiểm soát:

1. Worker có quyền service `refund.execute` đúng scope.
2. Refund đã có approval hợp lệ, không bị reject/hủy hoặc sai tenant.
3. Actor gốc, người duyệt và executor có **provenance** rõ để audit.
4. Job chứa operation ID và resource scope, không mở rộng do payload client.
5. Người dùng/quyền có thể bị thu hồi giữa lúc enqueue và thực thi; policy phải định nghĩa cách tái kiểm tra.
6. Nếu kết quả là file export, **quyền download kết quả** cần được bảo vệ riêng.
7. Consumer phải kiểm chứng nguồn event và trạng thái, tránh một message giả gây chuyển tiền.
8. Không dùng tài khoản dịch vụ toàn quyền làm lối đi vòng cho user ít quyền (**confused deputy**).

**PERMIT lúc đặt job không nhất thiết là PERMIT lúc chạy job.** Với sensitive operation, xác định rõ actor, điều kiện thu hồi, thời điểm đánh giá và trạng thái đã commit. Các service không được cấp quyền chỉ vì request xuất phát từ mạng nội bộ.

## 20. Audit và theo dõi sensitive operation

Một bản ghi audit về quyết định:

~~~json
{
  "eventType": "authorization.decision",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-approve-42",
  "evaluationId": "eval-approve-17",
  "actorId": "u18",
  "tenantId": "t1",
  "action": "refund.approve",
  "resourceId": "r42",
  "effect": "PERMIT",
  "reasonCode": "ASSIGNED_APPROVER_ALLOWED",
  "policyVersion": "refund-approval-v3",
  "mfaAssurance": "RECENT"
}
~~~

Và kết quả thực thi riêng:

~~~json
{
  "eventType": "authorization.enforcement",
  "requestId": "req-approve-42",
  "evaluationId": "eval-approve-17",
  "operationId": "approve-r42",
  "decisionEffect": "PERMIT",
  "enforcementResult": "APPLIED",
  "transition": "pending_to_approved"
}
~~~

**Decision khác outcome.** PDP có thể trả PERMIT nhưng DB cập nhật 0 hàng do refund đã bị hủy. Khi đó kết quả enforcement phải là `CONFLICT` hoặc `NOT_APPLIED`, không ghi `APPLIED` giả.

Audit nên giúp trả lời:

- Ai tạo, ai duyệt và ai thực thi? Có độc lập nhau không?
- Ai đã thử thực hiện action chưa được cấp?
- Policy version/role/tenant/resource nào được dùng?
- Có approval nhiều lần, vượt ngưỡng, đổi trạng thái bất thường không?
- Có sai lệch giữa PDP decision và DB/provider outcome không?
- Có grant hoặc session đã bị thu hồi nhưng vẫn thực thi không?

Không log token, mật khẩu, dữ liệu thẻ hoặc payload tài chính không cần thiết. Kho audit cũng cần phân quyền, retention, kiểm soát toàn vẹn và khả năng đối soát phù hợp.

## 21. Ma trận kiểm thử BFLA và tác vụ nhạy cảm

| Test | Decision mong đợi | Điều phải xác minh |
|---|---|---|
| Requester t1 gọi approve r42 | DENY | DB không đổi |
| Approver t1 được giao r42, đúng context | PERMIT | Chỉ chuyển pending -> approved |
| Approver t1 tự duyệt r43 | DENY | SoD hoạt động |
| Approver t1 duyệt r44 không được giao | DENY | Đúng object |
| Approver t1 duyệt refund thuộc t2 | DENY | Tenant isolation |
| Tenant admin t1 approve r42 | DENY | Admin không tự có quyền tài chính |
| Refund đã rejected gọi approve | DENY | State machine |
| Amount vượt ngưỡng | DENY/yêu cầu cấp khác | Không bypass threshold |
| MFA quá hạn | STEP_UP_REQUIRED | Không cập nhật DB |
| MFA xong nhưng role bị thu hồi | DENY sau đánh giá lại | Không dùng PERMIT cũ |
| Device posture bắt buộc nhưng thiếu | Không PERMIT | Fail closed |
| PDP/PIP timeout | Không PERMIT | Không side effect |
| Action mới `refund.bulkApprove` | DENY mặc định | Không cấp qua wildcard |
| Body tự khai role, owner, amount | Không tăng quyền | Dùng dữ liệu DB/server |
| Client thay tenant/refund ID | DENY | BOLA/IDOR |
| User tự gán `refund_executor` | DENY theo policy role management | Chống self-grant |
| CSRF request khi cookie-based | Bị ngăn theo thiết kế CSRF | Không gọi approval trái nguồn |
| Hai approver request cùng lúc | Tối đa một transition hợp lệ | DB concurrency |
| Retry execute cùng idempotency key | Không thanh toán trùng | Unique key/provider idempotency |
| Worker chạy sau thu hồi quyền | Theo policy tái kiểm tra | Không dùng scope cũ |
| GraphQL/admin API gọi approve | Cùng policy | Không bypass PEP |
| PATCH legacy đổi status=approved | DENY | Chặn mass assignment |
| Batch approve nhiều ID | Xét quyền từng object | Không suy PERMIT tất cả từ một ID |
| PERMIT nhưng DB conflict | Outcome CONFLICT | Không audit thành công giả |

**Unit test PDP** chỉ kiểm logic quyết định. **Integration/API test** phải thực hiện request thật và xác nhận **DB không đổi, không có payment event, không có transfer provider** khi DENY hoặc STEP_UP_REQUIRED. Với retry/concurrency cần kiểm lại dữ liệu và event sau khi các giao dịch hoàn tất.

## 22. Bài tập tình huống

Một công ty có ba quyền:

~~~text
refund.request
refund.approve
refund.execute
~~~

Có role requester, approver và service executor. Mỗi refund có tenant, người tạo, người duyệt được giao, status, amount/currency.

Hãy trả lời:

1. Có thể dùng `refund.read` để bảo vệ nút Approve không?
2. Chỉ kiểm `role=refund_approver` có đủ chưa?
3. Approver ở t1 muốn duyệt refund của t2; quyết định thế nào?
4. Approver được giao refund do chính mình tạo; có nên cho duyệt?
5. MFA hợp lệ nhưng không có permission approve có được phép không?
6. MFA hết hạn thì có được approve trước rồi challenge sau không?
7. SSD và DSD khác nhau ở điểm nào?
8. Client gửi `amountMinor` nhỏ hơn giá trị DB để vượt ngưỡng; xử lý gì?
9. Admin tenant tự cấp `refund_executor` cho mình có hợp lệ không?
10. Một request execute retry do timeout, cần cơ chế gì?
11. Webhook có chữ ký đúng nhưng refund chưa approved có được execute không?
12. Role bị thu hồi sau khi worker nhận job; cần xác định gì?
13. Vì sao CSRF token đúng không đồng nghĩa có quyền approve?
14. PDP PERMIT nhưng DB cập nhật 0 hàng; audit ghi sao?
15. Action mới `refund.massApprove` xuất hiện; các role cũ có tự được quyền không?

**Đáp án gợi ý:**

1. **Không.** Read và approve là hai chức năng khác nhau.
2. **Chưa.** Cần tenant, object, assignment, SoD, status, ngưỡng và context.
3. **DENY.** Role t1 không có hiệu lực tại t2.
4. **Không.** DSD/maker–checker ngăn tự duyệt.
5. **Không.** MFA không tạo quyền.
6. **Không.** Chỉ sau step-up và đánh giá lại thành PERMIT.
7. SSD kiểm tổ hợp role lúc cấp; DSD kiểm hành vi cụ thể khi thực hiện.
8. Dùng amount/currency thật từ DB và policy đã duyệt.
9. Không mặc định; phải kiểm role grant policy, SoD và tự nâng quyền.
10. Idempotency, unique constraint, state transition, outbox và provider reconciliation.
11. **Không.** Chữ ký nguồn không thay trạng thái đã phê duyệt và quyền execute.
12. Quy định quyền lúc enqueue, lúc chạy và hiệu lực của approval đã commit.
13. CSRF bảo vệ nguồn gọi, không quyết định permission nghiệp vụ.
14. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED, không ghi APPLIED.
15. **Không.** Deny by default và review wildcard.

### Câu hỏi tự kiểm tra

**Admin có phải được làm mọi sensitive operation?** Không. Role quản trị và role nghiệp vụ nên được cấp tường minh.

**MFA thành công có tạo quyền approve?** Không.

**Request bị DENY nhưng endpoint trả 200 do ghi trước rồi check sau có an toàn?** Không; kiểm quyền phải xảy ra trước side effect.

**Rate limit có thay thế authorization?** Không.

**PERMIT lúc tạo job có thể dùng vô hạn cho worker?** Không; quyền theo actor, resource và thời điểm phải được thiết kế rõ.

## 23. Checklist bảo vệ sensitive operation

- [ ] Có inventory các action ảnh hưởng tiền, PII, role, policy, bí mật, xóa và export.
- [ ] Action nhạy cảm có **permission riêng**, không dùng `isStaff`/`manage`/wildcard rộng để mở ngầm.
- [ ] Action mới mặc định DENY cho đến khi được cấp có chủ đích.
- [ ] Actor/membership còn hiệu lực tại **tenant của resource**.
- [ ] Object ID, assignment, creator, amount, currency, status được tải từ server tin cậy.
- [ ] RBAC, ABAC, ACL/SoD và scope dữ liệu được kiểm trước PERMIT.
- [ ] MFA/step-up là điều kiện bổ sung; không thay thế role và không thực hiện khi đang challenge.
- [ ] Missing policy/attribute hoặc PDP/PIP lỗi không fail-open.
- [ ] PEP thực thi tại REST, GraphQL, gRPC, admin API, internal service, event consumer và worker.
- [ ] Những endpoint/field legacy không có đường thay status hoặc role ngoài policy.
- [ ] DB dùng state transition có điều kiện, transaction và bảo vệ TOCTOU phù hợp.
- [ ] Idempotency, unique constraint, outbox và reconciliation dùng khi có hiệu ứng không được lặp.
- [ ] Cookie-based mutation có CSRF protection; request nhạy cảm có chống replay/rate abuse phù hợp.
- [ ] Quyền cấp role/policy được bảo vệ chống self-grant và privilege escalation.
- [ ] Job/service account có identity riêng, action/scope/tenant, ủy quyền và tái kiểm tra theo hợp đồng.
- [ ] Audit tách PDP decision, enforcement outcome và business outcome, hạn chế dữ liệu nhạy cảm.
- [ ] Test cả role sai, tenant sai, tự duyệt, MFA cũ, state sai, retry, cạnh tranh, batch và endpoint phụ.
- [ ] Có cơ chế thu hồi quyền/rollback và giám sát action nguy hiểm hoặc PERMIT bất thường.

**Điểm ghi nhớ:** **Sensitive operation phải được bảo vệ bởi permission đúng chức năng, chứ không phải chỉ đăng nhập hoặc role chung.** Kết quả `PERMIT` chỉ hợp lệ khi đủ điều kiện **subject – action – resource – context**, bao gồm tenant, state, SoD và xác minh bổ sung khi cần; PEP phía server phải thực thi chặt chẽ cùng các lớp bảo vệ transaction, idempotency và audit.
