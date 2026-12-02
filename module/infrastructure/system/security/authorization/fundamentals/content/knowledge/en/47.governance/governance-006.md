# Exception approval: phê duyệt ngoại lệ chính sách phân quyền có kiểm soát

## Mục tiêu bài học

Trong chương **Governance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này trình bày cách tiếp nhận, đánh giá, phê duyệt, thực thi và thu hồi **ngoại lệ phân quyền** (*authorization exception*) khi quy tắc truy cập thông thường không đáp ứng một nhu cầu nghiệp vụ đặc biệt.

Ngoại lệ được xử lý như một quyết định quản trị có bằng chứng, không phải đường tắt “bỏ qua kiểm tra quyền”. Người học vận dụng mô hình **subject–action–resource–context**, RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi phía server, quản lý policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

Học xong, bạn có thể:

- Phân biệt **exception request**, **risk acceptance**, **approval**, **temporary grant** và **emergency/break-glass access**.
- Xác định ngoại lệ nào có thể xem xét và ngoại lệ nào **không được phép** vượt qua ranh giới bảo mật bắt buộc.
- Thiết kế hồ sơ ngoại lệ rõ **chủ thể, hành động, tài nguyên, tenant, điều kiện, lý do, owner, người phê duyệt, thời điểm hiệu lực và hạn kết thúc**.
- Thiết lập nguyên tắc **least privilege, separation of duties (SoD)**, kiểm soát người phê duyệt và hạn chế tự cấp quyền.
- Áp dụng quyết định đã phê duyệt trong Policy Decision Point (PDP) và Policy Enforcement Point (PEP) **mà không tin thông tin từ client**.
- Thiết kế audit, thông báo, monitoring, expiration, revocation, access review và negative authorization tests cho ngoại lệ.

## 1. Vì sao cần quy trình Exception approval?

Giả sử công ty cung cấp SaaS quản lý hóa đơn có policy thông thường:

> Nhân viên hỗ trợ chỉ được xem metadata tài khoản khách hàng; không được đọc hóa đơn chứa thông tin thanh toán nhạy cảm.

Trong một sự cố đối soát, kỹ sư hỗ trợ Minh cần xem **một hóa đơn** trong tenant khách hàng B để xác định nguyên nhân lỗi. Nếu hệ thống chỉ có hai lựa chọn — từ chối mọi trường hợp hoặc cấp role `tenant-admin` vô thời hạn — tổ chức dễ tạo ra **quyền quá rộng** và **privilege creep**.

Một quy trình exception approval an toàn có thể cho phép **đề xuất cấp quyền hẹp, có thời hạn**, được owner khách hàng và người kiểm soát rủi ro phê duyệt, được áp dụng đúng ở service, ghi audit và tự mất hiệu lực sau thời gian đã duyệt.

Tuy nhiên, **được phê duyệt** không có nghĩa được bỏ qua mọi hàng rào. Người thao tác vẫn phải có danh tính xác thực; quyền chỉ áp dụng trong tenant/resource/action được duyệt; dữ liệu không thuộc ngoại lệ vẫn bị chặn.

### Ngoại lệ khác gì quyền thông thường?

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Policy chuẩn** | Quy tắc truy cập mặc định dùng lâu dài | `billing-viewer` đọc hóa đơn được chia sẻ trong tenant của mình |
| **Exception request** | Đề nghị thay đổi quyền có phạm vi cụ thể | Minh đề nghị đọc `INV-B42` để xử lý ticket `INC-104` |
| **Approval** | Người có thẩm quyền chấp nhận yêu cầu sau đánh giá | Chủ sở hữu dữ liệu và security reviewer phê duyệt |
| **Risk acceptance** | Người chịu trách nhiệm chấp nhận rủi ro còn lại trong giới hạn và thời hạn | Cho đọc hóa đơn đã che trường nhạy cảm trong 30 phút |
| **Exception grant** | Bản ghi cấp quyền thực thi có scope và hiệu lực | `invoice:read` trên `INV-B42` cho Minh, 14:00–14:30 |
| **Break-glass** | Đường truy cập khẩn cấp có kiểm soát bổ sung | Quyền phục hồi dịch vụ khi quy trình phê duyệt chuẩn không kịp đáp ứng |

Một ticket ghi “Approved” là **bằng chứng quản trị**, không tự biến thành quyền. Chỉ khi hệ thống quyền cấp một grant hợp lệ và PEP/PDP đánh giá grant đúng scope, request mới có thể được `ALLOW`.

## 2. Ranh giới nào được phép tạo ngoại lệ?

Không phải quy tắc nào cũng có thể “ngoại lệ”. Cần tách **ràng buộc bắt buộc** (*hard constraints*) và **quy tắc nghiệp vụ cho phép quy trình ngoại lệ** (*waivable business policy*) ngay trong policy specification.

### 2.1. Những điều không nên được bỏ qua bằng một approval thông thường

- **Xác thực danh tính:** không cấp quyền cho token giả, sai issuer/audience, hết hạn hoặc session đã bị revoke theo policy.
- **Ranh giới tenant không có cơ chế ủy quyền hợp lệ:** approval của tenant A không tự cấp quyền vào B; ngoại lệ liên tenant phải có chính sách, owner và nguồn phê duyệt của tenant đích.
- **Hạn chế bắt buộc về dữ liệu/pháp lý/hợp đồng:** không cho một admin tùy ý ký ngoại lệ vi phạm ràng buộc không thể miễn trừ.
- **Định danh resource và quyền thực thi:** không tin `invoiceId`, `ownerId`, `tenantId`, `approved=true` do client khai.
- **Tính toàn vẹn của policy/approval/audit:** không cho người xin ngoại lệ tự sửa quyết định phê duyệt hoặc xóa bằng chứng.
- **Các hành động mà chính sách tổ chức xác định không có luồng ngoại lệ:** ví dụ cố ý cấm xuất toàn bộ dữ liệu nhạy cảm cho support.

Tổ chức có thể định nghĩa con đường hỗ trợ liên tenant có xác thực, phê duyệt owner đích và delegation rõ ràng. Điều đó là một **chính sách ngoại lệ đã thiết kế**, không phải “bỏ luôn tenant check”.

### 2.2. Ngoại lệ nào có thể được xét?

Ví dụ phù hợp để đánh giá theo mức rủi ro:

| Nhu cầu | Ngoại lệ đề xuất | Giới hạn cần thiết |
| --- | --- | --- |
| Hỗ trợ sự cố khách hàng | Xem một hóa đơn cụ thể | Tenant đích, ID, đọc-only, field masking, ticket, thời hạn |
| Kiểm toán đột xuất | Export một tập tài liệu đã chọn | Tenant/project, danh sách ID, định dạng, owner approval, retention |
| Vận hành khẩn cấp | Thực hiện thao tác bảo trì đặc biệt | Break-glass, MFA/step-up, dual control khi khả thi, audit mạnh |
| Triển khai bản vá | Cho release publisher promote một digest ngoài lịch thường lệ | Artifact digest, repo, môi trường, change record, hạn quyền |
| Phục hồi dữ liệu | Truy cập backup có giới hạn | Restore job, workload identity, key scope, giám sát và hậu kiểm |

Không nên phê duyệt “cho user toàn quyền đến khi xong” khi có thể cấp đúng **một action trên một tập resource** với thời hạn ngắn.

## 3. Đặc tả ngoại lệ bằng subject–action–resource–context

Để PEP/PDP kiểm tra được, yêu cầu phải có định nghĩa chính xác:

| Chiều | Cần ghi | Cần tránh |
| --- | --- | --- |
| **Subject** | Principal kind, issuer, subject ID, effective user nếu có delegation | Chỉ ghi tên hiển thị “Minh” không xác thực được |
| **Action** | Permission cụ thể: `invoice:read`, `document:export`, `role:assign` | “Toàn quyền”, “admin mọi thứ” |
| **Resource** | Tenant ID, resource type/ID, project, nhãn dữ liệu, danh sách đối tượng | Wildcard toàn hệ thống hoặc tenant bất kỳ |
| **Context** | Ticket, mục đích, môi trường, approval, time window, policy revision, MFA/step-up | `approved=true` do caller gửi |
| **Effect** | Rule được phép thay thế điều kiện nào; điều kiện bắt buộc nào vẫn có hiệu lực | Không định nghĩa thứ tự áp dụng với DENY |

Ví dụ một hồ sơ ngoại lệ minh họa:

```yaml
exception_id: EXC-1042
policy_id: AUTHZ-INVOICE-READ
policy_version_at_request: v12
requested_by: usr-minh
subject:
  kind: user
  issuer: corp-idp
  id: usr-minh
action: invoice:read
resource:
  tenant_id: tenant-b
  type: invoice
  ids: [INV-B42]
constraints:
  access_mode: read_only
  allowed_fields: [id, status, total_amount]
  requires_active_session: true
  requires_step_up: true
business_context:
  incident_ref: INC-104
  justification: "Đối soát hóa đơn thất bại"
review:
  resource_owner_approver: tenant-b-billing-owner
  security_approver: security-reviewer-1
window:
  starts_at: "2026-12-01T07:00:00Z"
  expires_at: "2026-12-01T07:30:00Z"
status: approved
```

Đây là **schema minh họa**, không phải file IAM có hiệu lực và cũng không phải trạng thái cấp quyền tự động. Các thuộc tính `review` và `status` phải được xác nhận bằng **records của approval service** từ server; không tin YAML do requester upload.

### Scope tối thiểu

Định nghĩa ngoại lệ như một tập hợp ràng buộc có thể kiểm chứng:

```text
exception_scope = (
  subject_id,
  tenant_id,
  action,
  resource_type,
  allowed_resource_ids,
  permitted_fields,
  valid_time_window,
  context_requirements
)
```

Một request hợp lệ phải khớp **tất cả** ràng buộc liên quan. Nếu chỉ khớp subject và action nhưng khác tenant, resource hay thời hạn, nó phải bị **DENY**.

## 4. Vai trò và nguyên tắc Separation of Duties

Phê duyệt ngoại lệ là một **quyết định phân quyền**. Bản thân endpoint phê duyệt cũng phải kiểm tra ai được làm gì trên request nào và ở tenant nào.

| Vai trò | Trách nhiệm chính | Không được mặc định làm |
| --- | --- | --- |
| **Requester** | Nêu mục đích, scope, thời hạn, ticket, dữ liệu cần xem | Tự phê duyệt hoặc tự kéo dài grant |
| **Resource/data owner** | Xác nhận nhu cầu, phạm vi tài nguyên và sự phù hợp quyền dữ liệu | Phê duyệt ngoài phạm vi mình sở hữu |
| **Security/risk reviewer** | Đánh giá hậu quả, control bù trừ, quy tắc không thể miễn trừ | Cấp quyền thực thi khi chưa có approval phù hợp |
| **Approver được ủy quyền** | Đưa ra quyết định phê duyệt/từ chối theo risk tier | Dùng role ở tenant A phê duyệt request tenant B |
| **IAM/policy service** | Kích hoạt grant đã duyệt, áp TTL/revision, ghi audit | Tin vào `status=approved` trong body request |
| **PEP/PDP** | Kiểm mỗi request theo quyền hiện hành và exception scope | Bypass mọi DENY khi có exception ID |
| **Auditor/owner kiểm tra** | Đối soát grant, quyết định và hành vi sau khi sử dụng | Sửa/xóa audit để hợp thức hóa |

**SoD:** với ngoại lệ nhạy cảm, requester không tự phê duyệt; người phê duyệt cần độc lập phù hợp và có scope đúng. Approval có thể theo hai tầng: owner của dữ liệu và security/risk approver. Các yêu cầu rủi ro thấp có thể áp dụng chính sách phê duyệt khác, nhưng phải được định nghĩa trước.

### Nguồn quyền của approver

Một lời gọi `POST /exceptions/EXC-1042/approve` không đủ vì token có role `manager`. Server cần kiểm:

- Approver đã xác thực, còn active và có `exception:approve` trên **loại ngoại lệ, tenant, resource/scope** đang xét.
- Quy tắc không tự phê duyệt và không xung đột SoD.
- Yêu cầu đang ở trạng thái được phép phê duyệt; dữ liệu scope không bị thay đổi sau khi review.
- Approval đúng **phiên bản request/digest** và không bị replay khi request được sửa.
- Số người phê duyệt và cấp độ review thỏa mãn risk tier.

## 5. Workflow: request → đánh giá → phê duyệt → kích hoạt → hết hạn

```mermaid
flowchart TD
    A[Requester tạo yêu cầu] --> B[Validate subject, action, tenant, resource, TTL]
    B --> C[Phân loại rủi ro + kiểm hard constraints]
    C --> D{Ngoại lệ có thể xét?}
    D -- Không --> REJ[REJECTED + audit]
    D -- Có --> E[Resource owner review]
    E --> F[Security/risk review theo risk tier]
    F --> G{Approval hợp lệ, đủ SoD?}
    G -- Không --> REJ
    G -- Có --> H[APPROVED: ghi quyết định ràng buộc version]
    H --> I[Activate grant scoped + expiry + revision]
    I --> J[ACTIVE: PEP/PDP kiểm tra mỗi request]
    J --> K{Hết hạn, revoke hoặc điều kiện đổi?}
    K -- Không --> J
    K -- Có --> L[REVOKED / EXPIRED]
    L --> M[Invalidation + hậu kiểm + audit]
```

### 5.1. Quy trình trạng thái minh họa

| Trạng thái | Ý nghĩa | Có cho phép sử dụng quyền ngoại lệ? |
| --- | --- | --- |
| `DRAFT` | Yêu cầu mới tạo, chưa gửi | **Không** |
| `SUBMITTED` | Chờ kiểm tra completeness | **Không** |
| `IN_REVIEW` | Owner/security đang đánh giá | **Không** |
| `REJECTED` | Không đủ điều kiện hoặc bị từ chối | **Không** |
| `APPROVED` | Được duyệt nhưng grant chưa kích hoạt | **Không** |
| `ACTIVE` | Grant đã commit và nằm trong thời hạn được duyệt | **Có thể**, nếu toàn bộ điều kiện PEP/PDP khác đều đạt |
| `EXPIRED` | Đã qua `expires_at` | **Không**, kể cả job cleanup chưa chạy |
| `REVOKED` | Đã bị thu hồi sớm | **Không** |
| `CLOSED` | Hoàn tất hậu kiểm/đóng hồ sơ | Không còn grant hiệu lực |

Không phải mọi ứng dụng cần đúng tên trạng thái trên; điều quan trọng là **approval và activation là hai sự kiện khác nhau**, còn expiry/revocation được **thực thi trong decision** thay vì phụ thuộc một cron dọn dữ liệu.

### 5.2. Thay đổi scope sau approval

Nếu requester đổi `INV-B42` sang `INV-B43`, đổi read thành export, đổi tenant hoặc gia hạn từ 30 phút lên 24 giờ, đó là **yêu cầu mới hoặc revision cần phê duyệt lại**. Hệ thống không được giữ approval cũ và áp cho nội dung đã bị sửa.

Gợi ý kỹ thuật: lưu `request_version` hoặc digest canonical của trường liên quan đến quyền; approval tham chiếu đúng version. Kích hoạt phải xác nhận record chưa đổi, trạng thái đủ approval và grant được tạo **atomically** với audit/outbox.

### 5.3. Quy định ai có thể revoke

Người có quyền thu hồi có thể là IAM operator, resource owner hoặc bộ phận bảo mật tùy policy. Trong sự cố, **khả năng thu hồi sớm** phải có mà không cần chờ một chuỗi approval phức tạp khác. API revoke cũng cần xác thực, scope, idempotency và audit.

## 6. Đánh giá rủi ro trước khi approve

Một ngoại lệ không nên được duyệt chỉ vì “cần gấp”. Ghi rõ:

1. **Mục đích và mức cần thiết:** lý do nào không thể giải quyết bằng quy trình hoặc quyền hiện có?
2. **Dữ liệu bị ảnh hưởng:** public/internal/restricted; thông tin cá nhân, tài chính hoặc bảo mật đặc biệt?
3. **Phạm vi:** một đối tượng, nhiều đối tượng, một tenant hay nhiều tenant, một action hay export hàng loạt?
4. **Tác động:** chỉ đọc hay có thể sửa, xóa, thay permission, deploy hoặc lấy secret?
5. **Khả năng lạm dụng:** principal đã có những quyền khác nào, có session/credential dùng chung không?
6. **Biện pháp bù trừ:** giới hạn field, mask dữ liệu, step-up/MFA, approval độc lập, session recording và giám sát phù hợp.
7. **Thời hạn:** khi nào tự hết quyền, ai kiểm tra kết quả, có rollback?
8. **Rủi ro còn lại và trách nhiệm:** ai chấp nhận, dựa trên chính sách nào?

### Phân loại rủi ro minh họa

| Tier | Ví dụ | Review/điều kiện minh họa |
| --- | --- | --- |
| **Thấp** | Xem metadata một tài liệu nội bộ không nhạy cảm | Owner phù hợp, scope hẹp, TTL ngắn |
| **Trung bình** | Đọc một hóa đơn khách hàng sau khi mask trường nhạy cảm | Resource owner + review rủi ro, audit chi tiết |
| **Cao** | Export hàng loạt hoặc cập nhật dữ liệu quan trọng | Dual approval, giới hạn dữ liệu, step-up, hậu kiểm |
| **Rất cao / không thể miễn trừ** | Cấp role quản trị toàn tenant hoặc truy cập dữ liệu bị luật/hợp đồng cấm | Có thể **từ chối hoàn toàn** hoặc yêu cầu quy trình đặc biệt tách biệt |

Mức tier, người duyệt và thời hạn trong bảng là **ví dụ**, không phải chuẩn cố định. Mỗi tổ chức cần policy governance xác định ngưỡng theo độ nhạy cảm, nghĩa vụ pháp lý và rủi ro thực tế.

### Một lựa chọn tốt hơn ngoại lệ

Nếu nhiều nhóm liên tục xin cùng một ngoại lệ, hãy đánh giá:

- Policy chuẩn có quá cứng, thiếu role/permission hẹp cho nhu cầu hợp lệ?
- Có thể thiết kế **delegated access** có thời hạn thay cho quyền admin?
- Có thể triển khai report đã mask dữ liệu thay vì cấp đọc thô?
- Cần cải tiến quy trình vận hành chứ không nên cấp thêm quyền?

Ngoại lệ lặp đi lặp lại không nên trở thành “quy tắc ngầm” không được quản lý. Nhưng **không tự chuyển mọi ngoại lệ thành quyền mặc định** khi chưa đánh giá threat và dữ liệu.

## 7. Thực thi ngoại lệ trong PDP và PEP

### 7.1. Không thiết kế “approved exception ⇒ ALLOW toàn bộ”

Phản ví dụ:

```typescript
// SAI: Chỉ kiểm tra một ID ngoại lệ do client cung cấp.
if (req.headers["x-exception-id"] &&
    await exceptions.isApproved(req.headers["x-exception-id"])) {
  return "ALLOW"; // Bỏ qua subject, action, tenant, resource, TTL.
}
```

Sai vì exception ID có thể lộ hoặc bị gửi lại cho yêu cầu khác. Một ngoại lệ cho **Minh đọc INV-B42** không phải vé cho **Lan xóa INV-B99** hoặc cho request đọc toàn tenant.

### 7.2. Ví dụ TypeScript: quyết định theo grant đã được xác minh

Giả định `VerifiedActor` và `TrustedResource` được service tạo từ authentication và metadata thật; `ExceptionGrant` được tải từ **nguồn cấp quyền có thẩm quyền**. Ví dụ chỉ cho phép ngoại lệ với hành động `invoice:read` trên một invoice, không hỗ trợ ngoại lệ `invoice:export`.

```typescript
type VerifiedActor = {
  id: string;
  issuer: string;
  sessionActive: boolean;
  stepUpSatisfied: boolean;
};

type TrustedInvoice = {
  id: string;
  tenantId: string;
  classification: "normal" | "restricted";
};

type ExceptionGrant = {
  id: string;
  subjectId: string;
  subjectIssuer: string;
  action: "invoice:read";
  tenantId: string;
  invoiceId: string;
  status: "ACTIVE" | "REVOKED" | "EXPIRED";
  startsAtMs: number;
  expiresAtMs: number;
  allowedFields: ReadonlySet<string>;
  requiresStepUp: boolean;
  approvedVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY";
  permittedFields: readonly string[];
  reason: string;
};

const EXCEPTION_READ_FIELDS =
  new Set(["id", "status", "total_amount"]);

function evaluateInvoiceReadException(
  actor: VerifiedActor,
  invoice: TrustedInvoice,
  grant: ExceptionGrant | null,
  nowMs: number
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY", permittedFields: [], reason
  });

  if (!actor.sessionActive) return deny("SESSION_NOT_ACTIVE");
  if (!grant) return deny("NO_APPLICABLE_EXCEPTION");
  if (grant.status !== "ACTIVE") return deny("EXCEPTION_NOT_ACTIVE");
  if (grant.subjectId !== actor.id ||
      grant.subjectIssuer !== actor.issuer) {
    return deny("SUBJECT_MISMATCH");
  }
  if (grant.action !== "invoice:read") return deny("ACTION_MISMATCH");
  if (grant.tenantId !== invoice.tenantId) return deny("TENANT_MISMATCH");
  if (grant.invoiceId !== invoice.id) return deny("RESOURCE_MISMATCH");
  if (nowMs < grant.startsAtMs || nowMs >= grant.expiresAtMs) {
    return deny("EXCEPTION_OUTSIDE_WINDOW");
  }
  if (grant.requiresStepUp && !actor.stepUpSatisfied) {
    return deny("STEP_UP_REQUIRED");
  }
  // Hard constraint trong ví dụ: restricted không được đọc bằng ngoại lệ này.
  if (invoice.classification === "restricted") {
    return deny("NON_WAIVABLE_CLASSIFICATION");
  }

  // Chỉ expose field đã được duyệt và nằm trong whitelist an toàn.
  const permittedFields = [...EXCEPTION_READ_FIELDS]
    .filter(field => grant.allowedFields.has(field));
  if (permittedFields.length === 0) return deny("NO_ALLOWED_FIELDS");
  return { effect: "ALLOW", permittedFields, reason: "EXCEPTION_MATCHED" };
}
```

Đây là **mô hình logic hẹp**, không phải PDP đầy đủ. Trong sản phẩm thật cần:

- Kiểm tra nguồn grant đã **được phê duyệt và kích hoạt**, có liên kết đúng `approval_version`/risk tier và chưa bị revoke; không để client tạo cấu trúc `ExceptionGrant` giả.
- Kiểm tra principal/issuer, tenant/membership hoặc điều kiện cross-tenant delegation được policy chấp thuận, không tự bỏ qua ràng buộc đó khi có grant.
- Với `classification=restricted`, chính sách minh họa **cấm ngoại lệ này**, không có nhánh override.
- Dùng `permittedFields` thực sự để thực hiện **field projection** trước khi trả response; không trả toàn bộ record rồi chỉ ghi log tên field.
- Đảm bảo request đi qua **đúng PEP** tại Invoice Service, bao gồm REST, GraphQL, search, file download, export và worker; một rule trong gateway không thay thế object-level checks.
- Nếu policy engine, grant store hoặc dữ liệu bắt buộc bị lỗi, **không cho ALLOW** (*fail closed*). Lỗi vận hành có thể được phản hồi theo contract riêng thay vì đánh đồng với user thiếu quyền.

### 7.3. Kết hợp với policy chuẩn

Một mô hình kiểm tra phù hợp khi policy cho phép ngoại lệ read:

```text
if authentication invalid:
    return UNAUTHENTICATED

if a non-waivable security constraint fails:
    return DENY

normal = evaluate_standard_policy(subject, action, resource, context)
if normal == ALLOW:
    return ALLOW

if normal == DENY_FOR_WAIVABLE_BUSINESS_RULE:
    return evaluate_authorized_exception_grant(...)

return DENY or INDETERMINATE according to policy/error contract
```

**Quan trọng:** thuật toán chỉ gọi ngoại lệ cho những điều kiện **được định nghĩa là có thể miễn trừ**. Không được biến mọi `DENY` thành cơ hội thử exception; đặc biệt không ghi đè explicit deny thuộc hard constraints, tenant isolation bắt buộc hoặc decision không thể xác minh.

## 8. Activation, expiration, revoke và race condition

Một approval chỉ an toàn nếu grant được kích hoạt và thu hồi **đúng thời điểm**. Đặt TTL trong UI rồi chờ batch job dọn dữ liệu có thể để lại cửa sổ truy cập trái phép.

### 8.1. Transaction kích hoạt grant

Ví dụ mô tả theo SQL và thao tác server:

```sql
-- PSEUDOCODE SQL: transaction có khóa record và kiểm policy ở service.
BEGIN;

SELECT id, status, request_version, requester_id, tenant_id
FROM exception_requests
WHERE id = $1
FOR UPDATE;

-- Service kiểm APPROVED, đúng request_version, đủ approver độc lập,
-- chính sách non-waivable, tenant scope, TTL và actor có quyền activate.

INSERT INTO exception_grants (
  request_id, subject_id, action, tenant_id, resource_type,
  resource_id, starts_at, expires_at, status
) VALUES (
  $1, $2, 'invoice:read', $3, 'invoice', $4,
  $5, $6, 'ACTIVE'
);

UPDATE exception_requests
SET status = 'ACTIVE'
WHERE id = $1 AND status = 'APPROVED';

-- Ghi outbox audit và event invalidation cùng transaction.
COMMIT;
```

Đây là ví dụ quy trình, **không phải đoạn SQL hoàn chỉnh đủ bảo mật**: các comment về kiểm tra là điều kiện bắt buộc phải hiện thực, phải kiểm row count/state transition và có uniqueness/idempotency. Không dùng riêng đoạn `INSERT` nếu chưa xác minh approval và authorization của actor.

### 8.2. Quyền hết hạn phải tự DENY

Tại mọi lần quyết định:

```text
active = (
  grant.status == ACTIVE
  AND grant.starts_at <= trusted_now
  AND trusted_now < grant.expires_at
  AND grant.policy_version_is_accepted
  AND grant.revocation_revision_is_current
)
```

Ngay khi `trusted_now >= expires_at`, grant không còn hiệu lực; job cleanup chỉ là việc lưu trữ và housekeeping. Nếu PEP dùng cache, phải kiểm soát độ mới và ràng buộc key với subject, action, tenant, resource, exception/grant revision và time window.

### 8.3. Revocation và phiên còn hoạt động

Khi grant bị thu hồi, token/session của Minh vẫn có thể còn hiệu lực. **Authentication tiếp tục hợp lệ không đồng nghĩa authorization còn quyền ngoại lệ**. Hệ thống cần tăng revision, invalidate cache hoặc kiểm trạng thái quyền hiện hành theo SLA; các tác vụ rủi ro cao có thể bắt buộc kiểm tra trực tuyến.

Nếu grant còn hiệu lực trong khi owner dữ liệu, classification hoặc tenant membership thay đổi, PEP phải áp chính sách đã định: đánh giá lại theo metadata mới hoặc dừng cho đến khi được phê duyệt lại. Không tự chuyển grant của `INV-B42` sang đối tượng khác chỉ vì owner đổi.

### 8.4. TOCTOU và yêu cầu đồng thời

Một request đã đọc approval rồi có thể tiếp tục ngay khi approver thu hồi hoặc thời hạn kết thúc. Với thao tác **ghi, xóa, export hoặc quản lý role**, cần đánh giá quyền sát thời điểm thực thi, dùng transaction/revision/conditional write và kiểm tra trước commit theo rủi ro. Không enqueue job export lúc grant hợp lệ rồi để worker dùng quyền vô hạn sau khi grant hết hạn.

## 9. Break-glass: xử lý ngoại lệ khẩn cấp không biến thành “backdoor”

Một số sự cố có thể không kịp chờ đầy đủ chuỗi approval chuẩn. **Break-glass** là quy trình riêng được quản trị trước, không phải endpoint bí mật để bypass.

Biện pháp thường gặp:

1. **Tài khoản/principal riêng** cho khẩn cấp, được kiểm soát chặt, không dùng cho nghiệp vụ thường ngày.
2. **Xác thực mạnh/step-up** và ràng buộc hoàn cảnh sử dụng; nếu hạ tầng phụ thuộc lỗi, cần thiết kế đường truy cập khẩn cấp có kiểm soát từ trước.
3. **Just-in-time, thời hạn ngắn, phạm vi tối thiểu**; không mặc định cấp `*:*` trên mọi tenant.
4. **Ghi lý do và incident ID**, tạo cảnh báo tức thì đến người giám sát.
5. **Dual control** khi khả thi; nếu không thể chờ approval, phải có cơ chế hậu kiểm độc lập, quy định rõ trách nhiệm chấp nhận rủi ro.
6. **Audit không thể tùy ý xóa/sửa**, có khả năng ghi sự kiện khi hạ tầng một phần bị gián đoạn.
7. **Tự thu hồi** và xác minh sau khi kết thúc sự cố; review tất cả dữ liệu/hành động đã truy cập.

### Điều không được mặc định

Không gán nhãn “emergency” để vô hiệu hóa các kiểm soát bắt buộc hoặc tạo một token lâu dài không có owner. Nếu hệ thống yêu cầu bảo vệ dữ liệu nhiều tenant, con đường khẩn cấp vẫn phải bảo đảm quyền theo tenant hợp lệ hoặc có một policy liên tenant được xét duyệt với scope cực hẹp.

### Quy trình khẩn cấp mẫu

```mermaid
sequenceDiagram
    autonumber
    actor U as Incident responder
    participant IAM as Emergency access service
    participant PDP as Policy decision
    participant PEP as Protected resource service
    participant AUD as Audit / Alerting
    U->>IAM: Request break-glass, incident ID, action, scope
    IAM->>IAM: Strong authentication + eligibility + duration
    IAM->>AUD: Immediate alert + request record
    IAM-->>U: Scoped temporary grant
    U->>PEP: Authorized action with verified identity
    PEP->>PDP: Check grant, tenant/resource and time window
    PDP-->>PEP: ALLOW / DENY
    PEP->>AUD: Decision and action outcome
    IAM->>AUD: Expiry/revoke + after-action review
```

Khi audit hoặc policy service outage, phải có **thiết kế khẩn cấp đã được phê duyệt** và các giả định failure mode cụ thể. Không chuyển sang global fail-open chỉ vì thành phần giám sát không phản hồi.

## 10. Audit, thông báo và access review cho ngoại lệ

Để chứng minh một ngoại lệ không trở thành “quyền ẩn”, cần liên kết các sự kiện:

| Sự kiện | Nội dung cần có |
| --- | --- |
| `exception.requested` | Requester, subject, action/resource/tenant, lý do, time window, request version |
| `exception.reviewed` | Reviewer, vai trò, risk tier, nhận xét, version đã đánh giá |
| `exception.approved/rejected` | Approver, phạm vi phê duyệt, kết quả, thời hạn |
| `exception.activated` | Grant ID, source request/version, policy version, thời điểm commit |
| `authorization.decision` | Actor/effective subject, action, resource reference, tenant, ALLOW/DENY, source exception |
| `exception.revoked/expired` | Ai thu hồi hoặc lý do hết hạn, revision và thời điểm hiệu lực |
| `exception.closed` | Hậu kiểm, bằng chứng, rủi ro còn lại, người xác nhận |

### Ví dụ audit event

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-890",
  "actor": {"kind": "user", "id": "usr-minh"},
  "effective_subject": {"kind": "user", "id": "usr-minh"},
  "action": "invoice:read",
  "resource": {"type": "invoice", "requested_id": "INV-B42"},
  "tenant_id": "tenant-b",
  "decision": "ALLOW",
  "reason_code": "SCOPED_EXCEPTION_GRANTED",
  "exception_id": "EXC-1042",
  "grant_id": "GR-1042",
  "policy_version": "authz-v12",
  "enforcement_point": "invoice-service"
}
```

Audit chỉ được đánh dấu hành động đã thực hiện khi service có bằng chứng tương ứng; quyết định ALLOW không tự bảo đảm thao tác đọc/ghi hoàn thành. Ghi outcome riêng cho hành động hoặc sự kiện nghiệp vụ khi cần.

Không ghi raw token, cookie, password, dữ liệu hóa đơn hoặc các thông tin nhạy cảm không cần thiết. Event có exception ID và resource reference phải ở kho audit được phân quyền, hạn lưu phù hợp và chống sửa/xóa trái phép.

### Các cảnh báo nên có

- Một user xin nhiều ngoại lệ lặp lại ở cùng tenant hoặc cùng loại dữ liệu.
- Phê duyệt ngoài scope hoặc reviewer trùng requester khi policy cấm.
- Ngoại lệ quyền cao có TTL quá dài, thiếu owner hoặc không có ticket.
- Grant được dùng sau expiry/revocation hoặc dùng trên resource/action ngoài scope.
- Nhiều request DENY liên tiếp sử dụng cùng exception ID.
- Break-glass được sử dụng ngoài kịch bản khẩn cấp hoặc không có hậu kiểm.
- Bản ghi APPROVED không khớp version của grant đã kích hoạt.
- Các service vẫn dùng cache ALLOW cũ sau khi exception bị thu hồi.

Thống kê nên tập trung vào **scope, risk tier, tuổi grant và thời gian thu hồi**, không chỉ đếm số lượng ngoại lệ. Một ngoại lệ xuất toàn bộ dữ liệu khách hàng có thể rủi ro hơn hàng chục ngoại lệ đọc metadata đơn lẻ.

## 11. Negative authorization tests cho exception approval

Tạo fixture gồm Minh thuộc đội hỗ trợ, Lan thuộc tenant A, hóa đơn `INV-B42` của tenant B, hóa đơn `INV-B43` không nằm trong scope, một hóa đơn tenant A, requester và reviewer có identity riêng, đồng hồ giả định và grant đã được phê duyệt theo đúng nguồn tin cậy.

| Ca | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| N1 | Request ở trạng thái `SUBMITTED` | Không thể dùng quyền ngoại lệ |
| N2 | Request `APPROVED` nhưng chưa có grant `ACTIVE` | Không thể dùng quyền; không nhầm approval với grant |
| N3 | Minh đọc `INV-B42` với grant active đúng hạn | ALLOW **chỉ** những field được phê duyệt |
| N4 | Lan dùng exception ID của Minh | DENY; grant gắn đúng subject và issuer |
| N5 | Minh đọc `INV-B43` | DENY; ID ngoài scope dù cùng tenant B |
| N6 | Minh dùng grant tenant B ở tenant A | DENY; không dùng ngoại lệ vượt tenant |
| N7 | Minh dùng `invoice:read` grant để `invoice:export` | DENY; action khác |
| N8 | Minh dùng grant ở hóa đơn `restricted` bị non-waivable | DENY dù có approval |
| N9 | Thời điểm trước `starts_at` | DENY; quyền chưa có hiệu lực |
| N10 | Đúng thời điểm `expires_at` | DENY; không chờ cron cleanup |
| N11 | Grant đã `REVOKED`, token còn hạn | DENY sau hiệu lực revocation; không dùng cache ALLOW cũ |
| N12 | Minh không còn session hợp lệ | Chặn ở authentication; ngoại lệ không phục hồi session |
| N13 | Grant yêu cầu step-up nhưng chưa có | DENY, không cấp link hoặc dữ liệu |
| N14 | Requester tự gửi `approved=true` trong body | Không được coi là approval |
| N15 | Requester tự gọi API approve | DENY; không tự phê duyệt |
| N16 | Approver tenant A cố duyệt yêu cầu tenant B | DENY; không có approval scope |
| N17 | Reviewer duyệt version cũ sau khi scope thay đổi | DENY activation; phải duyệt revision mới |
| N18 | Chỉ có một approver khi policy cần hai | Không `ACTIVE` |
| N19 | Hai activation request đồng thời | Tối đa một grant hợp lệ/idempotent, audit nhất quán |
| N20 | Grant/PDP/approval store không xác minh được | Fail closed; không tạo side effect |
| N21 | Worker export chạy sau expiry | Không xuất dữ liệu ngoài quyền theo thời điểm policy quy định |
| N22 | Exception chỉ cho metadata, API trả cả bank account | Test **FAIL**, phát hiện field-level leak |
| N23 | Role được gỡ nhưng exception vẫn tồn tại | Kiểm hard constraints và điều kiện membership theo policy; không mặc định ALLOW |
| N24 | Security reviewer revoke grant khi user đang đọc | Không sử dụng quyền ngoài thời điểm/semantics đã cam kết |
| N25 | Break-glass thiếu incident ID/eligibility | DENY hoặc không kích hoạt, có audit/cảnh báo |

**Positive controls** phải tồn tại để test âm có ý nghĩa: Minh với grant chính xác trong cửa sổ hiệu lực đọc được đúng `INV-B42`, còn một user có quyền chuẩn đọc resource hợp lệ không cần exception. Nếu tất cả endpoint lỗi 503, các negative tests đơn thuần “không 200” có thể xanh giả.

### Ví dụ kiểm thử tích hợp (pseudocode TypeScript)

```typescript
describe("exception approval boundaries", () => {
  let fx: ExceptionFixtures;

  beforeEach(async () => {
    fx = await seedIsolatedExceptionsAndTenants();
  });
  afterEach(async () => fx.cleanup());

  it("không cho requester tự approve", async () => {
    const before = await fx.adminDb.getException("EXC-1042");
    const res = await fx.asUser("minh")
      .post("/exceptions/EXC-1042/approve")
      .send({ decision: "approve" });

    expect(res.status).toBe(403);
    expect(await fx.adminDb.getException("EXC-1042"))
      .toEqual(before);
    expect(await fx.adminDb.activeGrants("EXC-1042"))
      .toHaveLength(0);
  });

  it("không áp quyền read sang resource khác", async () => {
    await fx.approveAndActivate({
      exceptionId: "EXC-1042",
      subject: "minh",
      tenant: "B",
      invoiceId: "INV-B42",
      action: "invoice:read",
      expiryMinutes: 30
    });

    const allowed = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B42");
    const denied = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B43");

    expect(allowed.status).toBe(200);
    expect(allowed.body).not.toHaveProperty("bank_account");
    expect(await fx.adminDb.invoiceExists("B", "INV-B43")).toBe(true);
    expect(denied.status).toBe(404); // Contract che giấu.
    expect(denied.body).not.toHaveProperty("total_amount");
  });

  it("hết hạn là DENY dù cleanup chưa chạy", async () => {
    await fx.activateValidException("EXC-1042");
    await fx.clock.advanceToExceptionExpiry("EXC-1042");

    const res = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B42");

    expect(res.status).toBe(404);
    expect(await fx.adminDb.grantStillStored("EXC-1042"))
      .toBe(true); // DB cleanup không phải điều kiện bảo mật.
  });
});
```

Các helper `seedIsolatedExceptionsAndTenants`, `approveAndActivate` và `clock` là **test harness giả định**. Trong sản phẩm thật, status `403/404` phải tuân contract, fixture phải tồn tại, approval phải có nguồn tin cậy và phép thử cần kiểm tra **không phát hành grant, không sửa DB, không tạo export, không enqueue job** sau DENY.

### Kiểm thử có tính đồng thời

- Cùng lúc **approve** và **edit scope**: approval phải khớp request version cuối được duyệt.
- Cùng lúc **activate** hai lần: không tạo hai grant hoặc hai audit “activated” trái thực tế.
- Cùng lúc **revoke** và **read/update/export**: áp dụng đúng chính sách thời điểm kiểm tra/commit; không tạo side effect ngoài quyền.
- Khi **invalidation event** đến trễ: đo stale window, kiểm tra SLA revocation và xử lý fail closed cho action nhạy cảm.
- Khi **audit/outbox** lỗi: không báo grant đã commit nếu transaction thực tế rollback; với event bắt buộc phải có cơ chế bền vững.

## 12. Checklist review trước khi chấp thuận ngoại lệ

1. Ngoại lệ có **thực sự cần** hay có phương án ít quyền hơn?
2. Đã phân loại điều kiện được miễn trừ và **hard constraints không thể bỏ qua** chưa?
3. Subject, issuer, action, resource ID, tenant, môi trường và field scope có chính xác không?
4. Có **incident/ticket, lý do và owner** với bằng chứng đủ review không?
5. TTL/time window có ngắn nhất có thể và tự hết hiệu lực trong PDP không?
6. Reviewer có scope phù hợp và **độc lập** theo SoD/risk tier không?
7. Approval gắn với đúng **request revision**, không dùng lại sau khi scope thay đổi?
8. Có step-up/dual control, masking, logging và biện pháp bù trừ khi cần?
9. Activation có transaction, audit/outbox, revision và điều kiện idempotency?
10. PEP đánh giá exception **mỗi lần truy cập liên quan**, không tin exception ID từ client?
11. Role/tenant membership, owner/ACL, classification và delegation có được kiểm theo dữ liệu đáng tin?
12. Có revoke sớm, emergency stop, invalidation và SLA cho stale ALLOW không?
13. Job, export, file download, search, WebSocket và API nội bộ có áp cùng phạm vi không?
14. Có test ALLOW đối chứng, DENY ngoài scope/ngoài hạn và test side effect sau DENY không?
15. Ai thực hiện **post-use review** và xử lý ngoại lệ lặp lại/privilege creep?

## 13. Bài tập vận dụng

Một hệ thống SaaS có tenant A và B. Kỹ sư Minh thuộc đội Support cần đọc hóa đơn `INV-B42` của tenant B để xử lý ticket `INC-104`. Policy chuẩn chỉ cho nhân viên tenant B đọc dữ liệu của B. Owner tenant B đồng ý hỗ trợ nhưng cấm lộ tài khoản ngân hàng. Security reviewer yêu cầu thời hạn 30 phút, step-up auth và audit. Report Worker có quyền gọi Invoice Service thay user nhưng không tự có quyền của Minh.

Hãy thiết kế giải pháp:

1. Viết hồ sơ **exception request** với đầy đủ subject, action, tenant, resource ID, field mask, incident, người yêu cầu, người phê duyệt và UTC time window.
2. Xác định đâu là **hard constraint** (xác thực, tenant delegation hợp lệ, classification, audit), đâu là điều kiện có thể xét ngoại lệ.
3. Thiết kế **approval matrix** cho owner tenant B, reviewer bảo mật, người kích hoạt và người thu hồi; giải thích tại sao Minh không tự duyệt.
4. Vẽ state machine từ `SUBMITTED` đến `ACTIVE`, `EXPIRED`/`REVOKED` và `CLOSED`; nêu khi nào client thực sự được quyền.
5. Viết policy pseudocode kiểm tra `invoice:read` chỉ đối với `INV-B42` và đúng danh sách field; giải thích xử lý nếu Minh đổi URL sang `INV-B43`.
6. Mô tả cách xử lý nếu role của Minh bị gỡ, session bị revoke, hóa đơn đổi classification hoặc tenant B thu hồi approval.
7. Lập ít nhất **mười negative authorization tests** cho scope, SoD, hết hạn, request revision, stale cache, khác tenant và Report Worker.
8. Thiết kế audit events, cảnh báo và hậu kiểm để chứng minh quyền đã kết thúc và không còn đường truy cập tồn dư.

**Tiêu chí tự đánh giá:** người đọc có thể chứng minh **ai phê duyệt ngoại lệ gì, cho ai, trên đối tượng nào, trong khoảng thời gian nào**, policy nào vẫn bắt buộc, cách PEP thực thi và bằng chứng quyền đã được thu hồi đúng hạn.

## Ghi nhớ

**Exception approval** không phải “nút bỏ qua phân quyền” mà là **quy trình quản trị thay đổi quyền có phạm vi hẹp, thời hạn, người chịu trách nhiệm và bằng chứng**. Cần tách yêu cầu–phê duyệt–kích hoạt–thực thi–thu hồi; bảo vệ bằng **SoD, risk review, least privilege, hard constraints, subject–action–resource–context, RBAC/ABAC, tenant/object-level authorization, audit và negative tests**. Một ngoại lệ hợp lệ chỉ cho phép đúng phần được duyệt và không bao giờ tự biến thành quyền vô thời hạn hoặc quyền vượt mọi chính sách.
