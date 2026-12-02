# Conflicting role: Phát hiện và kiểm soát vai trò xung đột trong Separation of Duties

## 1. Conflicting role là gì và vì sao nguy hiểm?

**Conflicting role** là tình huống một chủ thể được gán hoặc sử dụng những vai trò có **quyền hạn không nên cùng tồn tại hoặc không nên được thực hiện cùng nhau** theo chính sách **Separation of Duties (SoD, phân tách nhiệm vụ)**. Mục tiêu là tránh để một người tự hoàn thành toàn bộ chuỗi thao tác nhạy cảm mà lẽ ra cần người hoặc chức năng độc lập kiểm tra.

Ví dụ hệ thống thanh toán đa tenant có hai vai trò:

```text
payment_initiator@T1:
  - payment:create
  - payment:submit

payment_releaser@T1:
  - payment:release
```

Nếu cùng một người vừa tạo lệnh thanh toán, vừa tự giải ngân mà không qua kiểm soát độc lập, rủi ro gian lận và thao tác nhầm tăng lên. Tùy chính sách tổ chức, hệ thống có thể:

- **Cấm sở hữu đồng thời** `payment_initiator` và `payment_releaser` trong cùng tenant.
- Hoặc **cho phép sở hữu cả hai** vì nhân sự cần làm nhiều nhiệm vụ, nhưng **cấm release chính khoản thanh toán người đó đã tạo**.

Hai cách giải quyết này khác nhau: cách đầu là **Static Separation of Duties (SSoD)**, cách sau là **Dynamic Separation of Duties (DSoD)**. Không có câu trả lời duy nhất cho mọi tổ chức; phải xác định rủi ro, phạm vi và quy trình nghiệp vụ trước khi chọn.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chủ đề này kết nối RBAC/ABAC, quyền ở tenant và object, mô hình **subject – action – resource – context**, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. **Có role hợp lệ không đồng nghĩa được phép thực hiện action trong mọi giao dịch.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **xung đột role**, **xung đột permission** và **xung đột thao tác trong workflow**.
2. Phân biệt SSoD, DSoD và kiểm tra lịch sử hành động (*history-based SoD*).
3. Thiết kế ma trận vai trò xung đột có scope tenant/project, ràng buộc thời gian và ngoại lệ được kiểm soát.
4. Tính xung đột trên **effective roles/permissions**, kể cả quyền được kế thừa từ nhóm, role hierarchy hoặc permission bundle.
5. Kiểm soát lúc gán role và lúc thực hiện giao dịch, kể cả thay đổi đồng thời và quyền đã thu hồi.
6. Tạo audit evidence và kiểm thử các đường bypass như API phụ, role gián tiếp, alternate account, cache và job nền.

## 2. Vai trò, permission, entitlement và quyết định truy cập

Để phát hiện xung đột, trước hết phải phân biệt những lớp sau:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Role definition** | Vai trò bao gồm các quyền nào? | `payment_releaser → payment:release` |
| **Role binding** | Ai được gán vai trò ở scope nào? | `u17 → payment_releaser@T1` |
| **Group/inheritance** | Role nào đến từ nhóm/role cha? | `payment_supervisor → payment_releaser` |
| **Effective permission** | Sau khi giải mọi đường cấp, subject có thể được xét action nào? | `payment:create`, `payment:release` |
| **SoD policy** | Tổ hợp vai trò/hành động nào bị cấm? | `initiator` và `releaser` không được đồng sở hữu |
| **ABAC/object rule** | Giao dịch cụ thể có hợp lệ không? | Không được release khoản thanh toán do mình tạo |
| **PDP decision** | Yêu cầu hiện tại được cho phép hay từ chối? | `DENY` dù có `payment:release` |
| **PEP** | Ai bắt buộc quyết định ở server? | API/worker/service chặn thao tác |

Không được dùng một biến `isAdmin` hoặc tên role làm bằng chứng duy nhất. Một `tenant_admin@T1` không tự được bỏ SoD, xử lý dữ liệu T2 hoặc duyệt giao dịch do mình tạo, trừ khi chính sách có ngoại lệ được định nghĩa và phê duyệt.

### Xung đột không chỉ ở tên role

Hai role có tên khác nhau vẫn có thể xung đột nếu chúng chứa permission tương đương hoặc quyền có tác dụng kết hợp nguy hiểm. Chẳng hạn `role_grant_admin` có thể cấp đặc quyền cho người khác; `policy_publisher` có thể phát hành policy nới quyền. Khi cùng một actor có cả hai quyền, họ có thể tự tạo và triển khai thay đổi quyền mà không có bước review độc lập.

Ngược lại, hai role cùng chứa `document:read` thường **không tạo xung đột chỉ vì trùng permission**. Cần chỉ ra đường dẫn rủi ro thực sự, không cấm tùy tiện theo tên.

## 3. SSoD, DSoD và History-based SoD

| Dạng kiểm soát | Thời điểm kiểm tra | Quy tắc minh họa | Trường hợp phù hợp |
| --- | --- | --- | --- |
| **Static SoD** | Khi tạo/sửa entitlement, role hoặc group | Không gán đồng thời `payment_initiator` và `payment_releaser` tại T1 | Tách nhiệm vụ cố định, rủi ro cao |
| **Dynamic SoD** | Khi kích hoạt role hoặc thực hiện action | Không release `payment` do chính actor tạo | Nhân sự có nhiều nhiệm vụ nhưng một giao dịch phải độc lập |
| **History-based SoD** | Xét các hành động đã xảy ra trong cùng quy trình | Người từng sửa người thụ hưởng không được duyệt thanh toán đó | Tránh đổi role hoặc đổi thời điểm để tự phê duyệt |
| **Cardinality / n-of-m** | Khi gán role hoặc phê duyệt | Cần hai approver độc lập trước khi release | Bốn mắt, quorum, thanh toán lớn |

**SSoD không tự thay DSoD.** Hai người có role khác nhau vẫn có thể cố ý phối hợp, và một tài khoản có role được cấp tạm thời có thể lách giới hạn nếu workflow chỉ xét vai trò hiện tại. **DSoD cũng không tự thay SSoD** khi doanh nghiệp muốn không một actor nào sở hữu đồng thời hai khả năng rủi ro.

### Ví dụ bốn mắt (four-eyes)

Một lệnh thanh toán có:

```text
payment.createdBy = u17
payment.amountMinorUnits = 90_000_000
payment.status = pending

Yêu cầu:
  payment:release
  AND actor != createdBy
  AND actor có quyền releaser@đúng tenant
  AND MFA còn hiệu lực
```

Ở đây, `actor != createdBy` là **quy tắc giao dịch**, không thể bảo đảm chỉ bằng ma trận tên role. Nếu cùng một người sử dụng hai tài khoản, so sánh hai `userId` chưa chắc đủ: hệ thống có thể cần **person identity** đã xác minh, cơ chế chống tự duyệt bằng tài khoản thay thế, cùng giám sát gian lận và quy trình nhân sự.

## 4. Ma trận conflicting role theo rủi ro

Một ma trận là điểm khởi đầu, không phải mô hình đủ cho mọi tổ hợp phức tạp:

| Role A | Role B | Rủi ro khi cùng giữ | Kiểm soát gợi ý |
| --- | --- | --- | --- |
| `payment_initiator` | `payment_releaser` | Tạo và tự giải ngân | SSoD cùng tenant hoặc DSoD nghiêm ngặt theo giao dịch |
| `role_grant_admin` | `policy_publisher` | Tự tạo và xuất bản đường nâng quyền | SSoD, dual approval cho thay đổi |
| `vendor_editor` | `vendor_payment_approver` | Đổi tài khoản thụ hưởng rồi duyệt chi | History-based SoD và review thay đổi vendor |
| `invoice_creator` | `invoice_approver` | Tạo rồi tự duyệt hóa đơn | DSoD `createdBy != approver` hoặc SSoD theo rủi ro |
| `audit_log_admin` | `security_auditor` | Vừa điều chỉnh hệ thống log vừa tự xác nhận kiểm toán | Phân quyền vận hành/kiểm toán độc lập |
| `backup_operator` | `backup_reviewer` | Vừa phục hồi/thay dữ liệu vừa tự xác nhận | Phê duyệt riêng, audit bất biến |

**Tất cả là ví dụ chính sách**, không phải các cặp luôn bắt buộc bị cấm theo mọi chuẩn pháp lý. Một tổ chức có thể áp SSoD cho thanh toán lớn nhưng DSoD theo object cho chứng từ nội bộ. Phải ghi lại lựa chọn và lý do.

### Một số điều kiện để rule có nghĩa

```text
ConflictRule {
  id,
  leftRole,
  rightRole,
  scope,            // tenant | project | global
  enforcement,      // assignment | activation | transaction
  risk,
  owner,
  version
}
```

Scope của xung đột phải được đặc tả rõ. Một actor có thể là `payment_initiator@T1` và `payment_releaser@T2` mà không vi phạm **SSoD theo tenant** nếu hệ thống bảo đảm tuyệt đối không dùng quyền T1 trên T2. Nhưng một rule **global** chống tự quản trị nhiều môi trường hoặc một quy trình liên tenant có thể đòi giới hạn rộng hơn.

## 5. Tenant, project và object: phạm vi xung đột

Trong SaaS đa tenant, role binding và conflict đều có phạm vi:

| Trường hợp | Phân tích |
| --- | --- |
| `u17: initiator@T1 + releaser@T1` | Xung đột nếu rule SSoD theo tenant cấm cặp này |
| `u17: initiator@T1 + releaser@T2` | Không nhất thiết xung đột với rule tenant-scoped; vẫn phải cô lập hai tenant |
| `u17: creator@project-P1 + approver@project-P2` | Phụ thuộc rule theo project và object thuộc project nào |
| `u17: admin@T1` và `platform_policy_publisher` | Phải xét policy global/control plane, không áp cứng quy tắc tenant thường |
| `u17` dùng quyền T1 để duyệt object T2 | Bị chặn bởi tenant isolation dù không có rule conflicting role |
| Cùng người, hai user account khác nhau | DSoD có thể cần nhận diện cùng con người nếu nghiệp vụ đòi độc lập |

**SoD không thay tenant isolation**, và tenant isolation không thay SoD. Rào chắn tenant, permission và trạng thái object phải được áp đồng thời với conflict policy.

### Viết bất biến rõ

```text
S1: Không tạo role binding mới nếu effective roles sau thay đổi
    chứa cặp xung đột SSoD trong cùng scope bị cấm.

S2: Một transaction không được thực hiện nếu actor vi phạm
    DSoD/history rule của chính object/workflow đó.

S3: Role binding ở tenant khác không được trở thành role tại
    verifiedActiveTenant do dùng sai ID hoặc cache.

S4: Không có PERMIT cuối hợp lệ => không ghi, không phê duyệt,
    không phát hành file, không tạo grant.

S5: Không thể xác minh một nguồn role/relationship bắt buộc
    => không tự giả định không có xung đột.
```

## 6. Direct role khác effective role: nguồn cấp gián tiếp

Nếu chỉ kiểm tra các role được gán trực tiếp, hệ thống có thể bỏ sót:

1. **Role hierarchy:** `payment_supervisor` bao hàm quyền `payment_releaser`.
2. **Group membership:** user thuộc nhóm IdP nhận role `role_grant_admin` theo group binding.
3. **Permission bundle:** bundle được role hoặc grant tham chiếu có thể chứa quyền thuộc vùng SoD nhạy cảm.
4. **Delegated/JIT role:** vai trò tạm thời đang có hiệu lực.
5. **Direct entitlement:** một action nguy hiểm được cấp trực tiếp không đi qua role định danh.
6. **Cross-service grant:** một service khác có thể cho subject quyền tương đương.

Ví dụ:

```mermaid
flowchart LR
    U["u17"] -->|direct role| A["payment_initiator@T1"]
    U -->|group binding| G["group:finance-leads@T1"]
    G --> R["payment_supervisor@T1"]
    R -->|role hierarchy| B["payment_releaser@T1"]
    A --> C{"SSoD conflict"}
    B --> C
    C --> D["DENY role assignment/activation"]
```

Một ma trận chỉ nhìn thấy `payment_initiator` và `payment_supervisor` sẽ bỏ qua conflict nếu không **mở rộng role hierarchy** hoặc xem xét permission thực tế.

**Điểm quan trọng:** “effective roles” phải được tính từ nguồn có thẩm quyền và theo scope/expiry được phê duyệt. Client không thể tự gửi `myRoles=["viewer"]` để che role thứ hai, và PIP timeout không có nghĩa role đó không tồn tại.

## 7. Vai trò xung đột không chỉ là một cặp đơn giản

Ma trận cặp role hữu ích cho ví dụ cơ bản, nhưng một số kiểm soát có dạng:

- **Mutual exclusion set:** tối đa một role trong `{payment_initiator, payment_releaser, reconciliation_admin}`.
- **Cardinality constraint:** không được có hơn một số vai trò nhạy cảm trong một scope.
- **Permission-set conflict:** nguy cơ tồn tại nếu tập effective permissions chứa cả `user:grant-role` và `policy:publish`, dù tên role không xuất hiện trong danh mục cặp.
- **Workflow conflict:** `payment:release` bị cấm nếu actor từng sửa `beneficiaryAccount` của chính payment đó.
- **Order/history constraint:** người duyệt lần hai phải khác người duyệt lần một, và người tạo.
- **Conditional conflict:** chỉ kích hoạt khi `amountMinorUnits` vượt ngưỡng, dữ liệu restricted hoặc chức năng quản trị production.

### Ví dụ constraint nhiều vai trò

```text
maxAssignedRoles(
  subject=u17,
  tenant=T1,
  roleSet={payment_initiator, payment_releaser, reconciliation_admin}
) <= 1
```

Hoặc ở runtime:

```text
canRelease(payment) khi:
  actor có permission payment:release@tenant
  AND payment.status == pending
  AND actor không phải creator
  AND actor không từng thay tài khoản thụ hưởng payment đó
  AND người phê duyệt thứ nhất khác actor (nếu cần 2 người)
```

Với tổ hợp phức tạp, một danh sách deny đơn giản theo role có thể **quá hẹp** hoặc **chặn quá rộng**. Hãy biểu diễn chính sách thành điều kiện cụ thể và test biến thể giới hạn.

## 8. Quy trình quản trị khi gán role nhạy cảm

Trong quy trình chuẩn, việc gán role cũng là một **function cần authorization**, không chỉ thao tác cập nhật bảng:

```mermaid
flowchart TD
    A["Admin đề nghị gán role cho subject"] --> B["Xác minh actor và tenant mục tiêu"]
    B --> C["Xác minh actor có quyền quản lý đúng role/scope"]
    C --> D["Tải toàn bộ effective roles/grants từ PIP"]
    D --> E["Giả lập tập quyền sau khi gán"]
    E --> F{"Vi phạm SSoD/SoD constraint?"}
    F -->|Có| G["Không ghi; finding và phản hồi hợp lý"]
    F -->|Không| H["Kiểm tra workflow approval và expiry"]
    H --> I["Ghi binding có kiểm tra concurrency"]
    I --> J["Invalidation cache + audit"]
    J --> K["Xác minh quyền hiệu lực sau ghi"]
```

Trước khi gán `role_grant_admin` cho u17, phải kiểm tra u17 đang có `policy_publisher` qua **mọi nguồn grant**. Ngoài ra phải kiểm tra người **thực hiện grant** có quyền cấp role đó; nếu không, endpoint cấp role có thể tự trở thành đường nâng quyền.

### Các thao tác cùng cần kiểm soát

| Thao tác | Có thể gây conflict thế nào? |
| --- | --- |
| Gán một role trực tiếp | Tạo cặp SSoD mới |
| Thêm user vào group | Gán gián tiếp role bị cấm |
| Thêm role vào group | Mở quyền cho mọi member đang tồn tại |
| Thay role hierarchy | Khiến role khác thừa hưởng quyền mới |
| Thay permission bundle | Tạo tổ hợp permission nguy hiểm mà không đổi tên role |
| Gia hạn JIT/temporary grant | Tạo overlap thời gian hai quyền xung đột |
| Thay scope tenant/project | Làm hai grant vốn tách biệt nay cùng hiệu lực |
| Tạo user service account | Tạo actor không bị kiểm tra theo cơ chế thường |

**Không đủ nếu chỉ kiểm tra SSoD lúc người dùng nhấn “Add role”.** Mọi nguồn có thể làm thay đổi effective roles phải đi qua cơ chế kiểm soát tương đương hoặc cơ chế reconciliation định kỳ có quy trình ứng phó.

## 9. Mô hình dữ liệu cho conflicting role

Một danh mục role và policy tối thiểu có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `roleId`, `roleVersion` | Vai trò cụ thể, có lịch sử thay đổi |
| `permissionSet` | Action thực sự được cấp, phân biệt chức năng nhạy cảm |
| `conflictRuleId`, `policyVersion` | Bất biến SoD và phiên bản đã duyệt |
| `scopeType`, `scopeId` | Tenant/project/global |
| `leftRole`, `rightRole` | Cặp không được cùng có hiệu lực nếu dùng SSoD |
| `enforcementPoint` | Assignment/activation/transaction |
| `effectiveFrom`, `expiresAt` | Thời hạn, phục vụ xử lý overlap |
| `source`, `grantedBy`, `approvedBy` | Truy nguyên nguồn cấp và phê duyệt |
| `exceptionReference` | Ngoại lệ có expiry, nếu policy cho phép |
| `revision` | Kiểm soát concurrency, cache invalidation và audit |

Ví dụ YAML **pseudocode**, không phải schema của một policy engine cụ thể:

```yaml
policyId: payment-sod
version: 4
defaultEffect: DENY

roleConflicts:
  - id: same-tenant-payment-static
    enforcement: assignment
    scope: tenant
    roles: [payment_initiator, payment_releaser]
    allowCoexistence: false

  - id: role-grant-policy-publish-conflict
    enforcement: assignment
    scope: tenant
    roles: [role_grant_admin, policy_publisher]
    allowCoexistence: false

transactionRules:
  - id: no-self-release
    action: payment:release
    when:
      - resource.status == pending
      - subject.id != resource.createdBy
      - subject.id not_in resource.beneficiaryChangers
      - context.mfaVerified == true

roleSources:
  - direct
  - verified-idp-group
  - role-hierarchy
  - approved-temporary-grant

onMissingRequiredAttribute: DO_NOT_PERMIT
onPolicyOrPipFailure: DO_NOT_PERMIT
```

Chuỗi `subject.id not_in resource.beneficiaryChangers` mô tả quy tắc cần triển khai bằng dữ liệu lịch sử có thẩm quyền; **không phải cú pháp phổ quát**. Nếu tổ chức cho phép role creator và approver cùng tồn tại nhưng cấm tự duyệt, hãy **không** đồng thời đặt cặp đó vào `roleConflicts` dạng SSoD, trừ khi cố ý áp thêm hạn chế chặt hơn.

## 10. SSoD theo role và SoD theo effective permissions

Xét các tình huống:

| Direct role của user | Quyền thực tế được suy ra | Đánh giá |
| --- | --- | --- |
| `payment_initiator` | `payment:create`, `payment:submit` | Chưa có cặp xung đột |
| `payment_initiator` + `payment_releaser` | Cả `create` và `release` | Vi phạm cặp SSoD mẫu |
| `payment_initiator` + `payment_supervisor` | `supervisor` kế thừa `releaser` | Vẫn vi phạm nếu policy xét effective role |
| `role_grant_admin` + `policy_publisher` | Cấp role và phát hành policy | Vi phạm cặp control-plane SoD |
| `invoice_creator` + `invoice_approver` | Cả hai function | Có thể **không vi phạm SSoD** nếu tổ chức dùng DSoD theo hóa đơn |
| `payment_initiator@T1` + `payment_releaser@T2` | Quyền nằm ở hai tenant | Không vi phạm cặp tenant-scoped nếu không có rule global |

Việc *thừa hưởng* một role từ hierarchy khác với việc *có permission tương đương* từ một bundle độc lập. Để tránh bỏ sót, thiết kế nên kiểm tra **cả cặp role theo policy** và **tổ hợp effective permissions nhạy cảm** khi policy đòi. Không được coi một trong hai là thay thế hoàn toàn cho nhau.

## 11. TypeScript: role catalog và policy conflicts

Ví dụ dưới là mã **minh họa** cho chính sách SSoD theo tenant. Danh mục role được cố định để đầu vào runtime lạ không trở thành quyền hợp lệ.

```ts
const ROLE_IDS = [
  "payment_initiator",
  "payment_releaser",
  "payment_supervisor",
  "role_grant_admin",
  "policy_publisher",
  "invoice_creator",
  "invoice_approver",
  "document_reader",
] as const;

type RoleId = (typeof ROLE_IDS)[number];
type RoleBinding = {
  subjectId: string;
  tenantId: string;
  role: RoleId;
  active: boolean;
  validFromUtc: string;
  expiresAtUtc: string | null;
  source: "direct" | "verified-group" | "approved-temporary";
};
type ConflictPair = {
  id: string;
  left: RoleId;
  right: RoleId;
  scope: "tenant";
};

const CONFLICT_PAIRS: readonly ConflictPair[] = [
  {
    id: "payment-maker-checker",
    left: "payment_initiator",
    right: "payment_releaser",
    scope: "tenant",
  },
  {
    id: "access-admin-policy-publisher",
    left: "role_grant_admin",
    right: "policy_publisher",
    scope: "tenant",
  },
];

// Chỉ mô hình role hierarchy đã qua review.
const IMPLIED_ROLES: Partial<Record<RoleId, readonly RoleId[]>> = {
  payment_supervisor: ["payment_releaser"],
};

type ConflictFinding = {
  ruleId: string;
  left: RoleId;
  right: RoleId;
  tenantId: string;
};
```

`RoleBinding.source="verified-group"` chỉ có ý nghĩa nếu PIP/IAM **đã kiểm chứng** group membership và tính hiệu lực. Client không thể gửi một mảng role rồi tự tuyên bố đó là snapshot đáng tin. Với global/project rules, dữ liệu cần thêm scope riêng, không âm thầm dùng cùng hàm tenant-scoped dưới đây.

## 12. TypeScript: mở rộng effective roles và phát hiện conflict

Một phép kiểm tra SSoD phải hoạt động trên **tập role có hiệu lực tại cùng tenant và thời điểm**, không chỉ role mới được đề nghị.

```ts
function parseCanonicalUtc(value: string): number {
  // Các timestamp minh họa ở chuẩn millisecond UTC.
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-role-grant-time");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-role-grant-time");
  }
  return ms;
}

function isBindingActiveAt(binding: RoleBinding, trustedNowMs: number) {
  if (typeof binding.active !== "boolean" ||
      !ROLE_IDS.includes(binding.role) ||
      (binding.source !== "direct" &&
       binding.source !== "verified-group" &&
       binding.source !== "approved-temporary") ||
      !Number.isFinite(trustedNowMs)) {
    throw new Error("invalid-binding-attributes");
  }
  const from = parseCanonicalUtc(binding.validFromUtc);
  const end = binding.expiresAtUtc === null
    ? Number.POSITIVE_INFINITY
    : parseCanonicalUtc(binding.expiresAtUtc);
  if (end <= from) throw new Error("invalid-binding-interval");
  return binding.active && from <= trustedNowMs && trustedNowMs < end;
}

function effectiveRolesAt(
  subjectId: string,
  verifiedTenantId: string,
  bindings: readonly RoleBinding[],
  trustedNowMs: number,
): ReadonlySet<RoleId> {
  const result = new Set<RoleId>();
  const visiting = new Set<RoleId>();

  function includeRole(role: RoleId) {
    if (visiting.has(role)) throw new Error("role-inheritance-cycle");
    if (result.has(role)) return;
    if (!ROLE_IDS.includes(role)) throw new Error("unknown-role");
    visiting.add(role);
    try {
      for (const implied of IMPLIED_ROLES[role] ?? []) {
        includeRole(implied);
      }
      result.add(role);
    } finally {
      visiting.delete(role);
    }
  }

  for (const binding of bindings) {
    if (binding.subjectId !== subjectId ||
        binding.tenantId !== verifiedTenantId) {
      throw new Error("mixed-subject-or-tenant-role-snapshot");
    }
    if (isBindingActiveAt(binding, trustedNowMs)) {
      includeRole(binding.role);
    }
  }
  return result;
}

function findTenantRoleConflicts(
  tenantId: string,
  effectiveRoles: ReadonlySet<RoleId>,
): readonly ConflictFinding[] {
  const conflicts: ConflictFinding[] = [];
  for (const rule of CONFLICT_PAIRS) {
    if (rule.scope === "tenant" &&
        effectiveRoles.has(rule.left) &&
        effectiveRoles.has(rule.right)) {
      conflicts.push({
        ruleId: rule.id,
        left: rule.left,
        right: rule.right,
        tenantId,
      });
    }
  }
  return conflicts;
}
```

Khi PIP trả một **role snapshot đầy đủ**, ví dụ này có thể phát hiện conflict gián tiếp `payment_initiator` + `payment_supervisor`, vì `payment_supervisor` bao hàm `payment_releaser`.

### Đầu vào và giới hạn quan trọng

- Hàm trên **không tự xác thực subject**, xác minh tenant membership hay tải group từ IAM. Những bước đó là trách nhiệm của PEP/PIP đáng tin cậy.
- `validFromUtc` và `expiresAtUtc` là khoảng nửa mở `[start,end)`; một grant hết hiệu lực **đúng tại** `expiresAtUtc`.
- Role hierarchy được **giả định đã được quản trị**. Runtime validator vẫn phải chặn cycle, role/permission không tồn tại, nguồn group bị timeout, scope bị trộn và snapshot không đầy đủ.
- `effectiveRolesAt` kiểm tra role dựa vào **thời điểm hiện tại**. Để phòng conflict khi hai grant có hiệu lực trong tương lai, cần kiểm tra **các khoảng thời gian chồng lấp**, không chỉ snapshot hôm nay.
- Role-pair checks chưa bao phủ **permission bundle conflict**, cardinality hoặc history-based SoD; chúng cần rule bổ sung.

### Tính chồng lấp khoảng grant khi SSoD xét cả tương lai

Một role tạm thời `initiator` có hiệu lực `[09:00,12:00)` và role `releaser` bắt đầu `[12:00,18:00)` **không chồng lấp** theo quy ước khoảng nửa mở. Nhưng nếu `releaser` bắt đầu lúc `11:59`, sẽ có khoảng hai role cùng hiệu lực. Có thể xác định bằng công thức:

```text
overlaps(a, b) = max(a.start, b.start) < min(a.end, b.end)

Với end không giới hạn, dùng +infinity trong phép tính,
nhưng chỉ sau khi đã validate timestamp và policy cho phép không expiry.
```

Nếu kế thừa role qua group hoặc hierarchy, phải xét các khoảng **thực sự có hiệu lực của toàn bộ đường cấp**, không chỉ `expiresAtUtc` của một binding trực tiếp. Kiểm tra interval này cần được chạy cả khi gán role tương lai hoặc gia hạn JIT grant.

## 13. Xét proposed role trước khi gán: không chỉ nhìn trạng thái hiện tại

Một thao tác cấp quyền cần tính **trạng thái giả định sau thay đổi**:

```ts
type GrantRoleInput = {
  adminActorId: string;
  targetSubjectId: string;
  verifiedTenantId: string;
  proposedRole: RoleId;
  proposedBinding: RoleBinding;
  existingBindings: readonly RoleBinding[];
  trustedNowMs: number;
};

function checkProposedRoleAssignment(input: GrantRoleInput) {
  if (input.proposedBinding.subjectId !== input.targetSubjectId ||
      input.proposedBinding.tenantId !== input.verifiedTenantId ||
      input.proposedBinding.role !== input.proposedRole) {
    throw new Error("proposed-binding-scope-mismatch");
  }
  // Caller đã kiểm tra quyền của adminActorId với action tenant:grant-role.
  // PIP phải tải đầy đủ existingBindings, kể cả group/JIT được xét.
  const future = [
    ...input.existingBindings,
    input.proposedBinding,
  ];
  const roles = effectiveRolesAt(
    input.targetSubjectId,
    input.verifiedTenantId,
    future,
    input.trustedNowMs,
  );
  return findTenantRoleConflicts(input.verifiedTenantId, roles);
}
```

**Không được gọi hàm trên rồi lập tức ghi DB như một thao tác tách biệt không bảo vệ.** Hai request gán hai role xung đột cho cùng user có thể đồng thời đều nhìn thấy trạng thái cũ, cùng trả “không conflict”, rồi cùng commit. Cần khóa/serializable transaction hoặc cơ chế ghi nguyên tử thống nhất cho tất cả nguồn thay role.

### Vai trò được cấp nhưng chưa kích hoạt

Nếu policy SSoD quy định **không đồng sở hữu**, kiểm tra không chỉ các role **đang active hôm nay** mà phải tính cả **overlap của khoảng grant trong tương lai** và role chưa kích hoạt có thể được bật tự động. Nếu policy chỉ cấm **activation đồng thời**, một bộ quy tắc khác cần bảo đảm không kích hoạt cùng lúc và không dùng role trong phiên khác để lách kiểm soát.

Không dùng `status=draft` của role grant làm lý do bỏ qua review nếu một job sau đó sẽ tự kích hoạt grant.

## 14. SQL và transaction: chống hai lần gán role đồng thời

Ví dụ thiết kế cho hệ thống lưu role binding trong **một PostgreSQL database**. Dữ liệu ban đầu:

```text
tenant_subjects(tenant_id, subject_id, ...)
tenant_role_bindings(tenant_id, subject_id, role_id, active, ...)
```

Pseudocode cho nghiệp vụ gán role:

```sql
BEGIN;

-- Lock bản ghi ổn định chung cho mọi thay đổi role của subject@tenant.
SELECT tenant_id, subject_id
FROM tenant_subjects
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_subject_id
FOR UPDATE;

-- Sau khi giữ lock, tải lại role bindings hiện hành;
-- không dùng snapshot từ request trước.
SELECT role_id, active, valid_from_utc, expires_at_utc
FROM tenant_role_bindings
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_subject_id
FOR UPDATE;

-- Service kiểm tra đầy đủ policy SSoD và các nguồn quyền liên quan.
-- Nếu có conflict hoặc không thể xác minh => ROLLBACK.

INSERT INTO tenant_role_bindings (
  tenant_id, subject_id, role_id, active, valid_from_utc
)
VALUES (
  :verified_tenant_id, :target_subject_id, :approved_role,
  TRUE, CURRENT_TIMESTAMP
);

COMMIT;
```

Đây là **mẫu giải thích cơ chế**, không phải một script SQL có thể tự bảo đảm SoD nếu chạy nguyên xi. Các giả định cần ghi rõ:

1. Row `tenant_subjects` **đã tồn tại** và được `FOR UPDATE`; nếu không có row, không được tiếp tục INSERT.
2. **Mọi writer** có khả năng cấp/sửa role cùng subject@tenant đều phải dùng **chung cơ chế serialization**. Nếu group sync hoặc service khác ghi bypass lock, SoD có thể bị phá.
3. Kiểm tra conflict phải xảy ra **sau khi lấy lock và tải dữ kiện mới**, trước INSERT; một application layer bắt exception/timeout không được bỏ qua kiểm tra.
4. App còn phải kiểm tra **actor có quyền `tenant:grant-role`**, role có thể được cấp không, approval, SoD ngoại lệ, tenant membership và thời hạn.
5. Các nguồn role ngoài DB (IdP, nhóm, hierarchy, temporary grant) cần cơ chế nhất quán riêng. Lock DB local **không khóa được IAM bên ngoài**.
6. Cần unique constraint/idempotency cho binding trùng, version/event audit phù hợp và kiểm thử tranh chấp dưới isolation level thực tế.

Nếu không thể bảo đảm mọi writer cùng lock, cân nhắc một **entitlement service** có nguồn ghi duy nhất, queue/transaction được serialize, hoặc enforcement DSoD ở thời điểm sử dụng như **lớp bổ sung**, không xem SSoD đã được đảm bảo tuyệt đối.

## 15. Dynamic SoD: role hợp lệ nhưng giao dịch vẫn bị DENY

Ở DSoD, actor có thể giữ role `invoice_creator` **và** `invoice_approver`, nhưng không được phê duyệt hóa đơn do chính mình tạo. Policy còn có thể cấm người từng sửa account người nhận, người được ủy quyền của creator, hoặc actor đã tham gia phê duyệt trước đó.

```mermaid
sequenceDiagram
    actor User as Người duyệt
    participant PEP as API / PEP
    participant PIP as Membership + Invoice + History PIP
    participant PDP as PDP
    participant DB as Database
    User->>PEP: POST /invoices/INV-42/approve
    PEP->>PIP: Tải role, tenant, owner, state, history, MFA
    PIP-->>PEP: Context có nguồn và version
    PEP->>PDP: invoice:approve trên INV-42
    PDP-->>PEP: PERMIT / DENY / lỗi đánh giá
    alt PERMIT hợp lệ
        PEP->>DB: UPDATE có kiểm tra state/owner/version
        DB-->>PEP: Commit hoặc conflict
    else Không phải PERMIT
        PEP-->>User: Không thực hiện approve
    end
```

### Quy tắc approve một invoice

```text
canApproveInvoice(subject, invoice, context) =
  authenticated(subject)
  AND membershipActive(subject, verifiedTenant)
  AND hasPermission(subject, "invoice:approve", verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND invoice.status == submitted
  AND subject.id != invoice.createdBy
  AND subject.id not_in invoice.sensitiveEditors
  AND invoice.amountMinorUnits <= approvedLimit(subject)
  AND MFA hiện hành đủ mức theo policy
  AND không vi phạm lịch sử phê duyệt/quorum
```

Một điều kiện `subject.id != invoice.createdBy` là ví dụ tối thiểu, **không thay** việc xem cùng con người dùng nhiều tài khoản hay quá trình ủy quyền. Hạn mức, owner và history phải do PIP đáng tin cậy cấp, không từ body request.

## 16. TypeScript: evaluator cho DSoD trên object

Đoạn TypeScript sau tập trung vào quyết định của **một action**. Giả sử adapter đã xác thực session, xác minh active tenant, tải role và invoice, kiểm tra schema và đánh giá MFA bằng nguồn đáng tin.

```ts
type InvoiceStatus = "draft" | "submitted" | "approved" | "paid";
type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: InvoiceStatus;
  sensitiveEditorIds: readonly string[];
  amountMinorUnits: number;
  version: number;
};
type ApproveInput = {
  subjectId: string;
  verifiedTenantId: string;
  action: string;
  membershipActive: boolean;
  roles: ReadonlySet<RoleId>;
  invoice: Invoice | null;
  mfaVerified: boolean;
  amountLimitMinorUnits: number;
};
type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function evaluateInvoiceApproval(input: ApproveInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (input.action !== "invoice:approve") return deny("wrong-action");
  if (input.membershipActive !== true) return deny("inactive-membership");
  const invoice = input.invoice;
  if (!invoice) return deny("invoice-not-found");
  if (invoice.tenantId !== input.verifiedTenantId) {
    return deny("tenant-mismatch");
  }
  if ((invoice.status !== "draft" &&
       invoice.status !== "submitted" &&
       invoice.status !== "approved" &&
       invoice.status !== "paid") ||
      !Number.isSafeInteger(invoice.version) ||
      !Number.isSafeInteger(invoice.amountMinorUnits) ||
      !Number.isSafeInteger(input.amountLimitMinorUnits) ||
      input.amountLimitMinorUnits < 0 ||
      !Array.isArray(invoice.sensitiveEditorIds) ||
      typeof input.mfaVerified !== "boolean") {
    throw new Error("invalid-approval-attributes");
  }
  // invoice_approver được dùng ở đây; nguồn roles phải đầy đủ,
  // đúng tenant và chưa bị invalidated.
  if (!input.roles.has("invoice_approver")) {
    return deny("missing-approver-role");
  }
  if (invoice.status !== "submitted") return deny("invalid-invoice-state");
  if (invoice.createdBy === input.subjectId ||
      invoice.sensitiveEditorIds.includes(input.subjectId)) {
    return deny("maker-checker-or-history-conflict");
  }
  if (invoice.amountMinorUnits < 0 ||
      invoice.amountMinorUnits > input.amountLimitMinorUnits) {
    return deny("approval-limit-exceeded");
  }
  if (input.mfaVerified !== true) return deny("mfa-required");
  return { effect: "PERMIT", reasonCode: "independent-approval-allowed" };
}
```

**Đây là hàm policy minh họa**, không phải logic hoàn chỉnh của ngân hàng. `sensitiveEditorIds` chỉ có ý nghĩa nếu lịch sử chỉnh sửa **đầy đủ, chống sửa trái phép và gắn đúng invoice**. Với kiểm soát cần tách **con người thực**, dùng principal/person identity và quy trình liên kết tài khoản được phê duyệt, không chỉ so sánh `userId`.

Nếu không thể tải lịch sử, role, invoice state hoặc MFA do lỗi, **không chuyển lỗi thành `PERMIT`**. Một engine có thể trả `INDETERMINATE`; PEP vẫn phải chặn thao tác.

## 17. Ghi có điều kiện: chống thay trạng thái giữa kiểm tra và commit

Xét trường hợp PDP đã trả `PERMIT` cho `invoice:approve`, nhưng một luồng khác đã thay hóa đơn thành `paid`, hoặc actor vừa mất quyền `invoice_approver`. Đây là **TOCTOU (time-of-check to time-of-use)**: quyết định trên snapshot cũ có thể không còn phù hợp khi thực thi.

Ví dụ SQL theo PostgreSQL:

```sql
-- :actor_id, :verified_tenant_id lấy từ session/tenant đã xác minh.
-- MFA, hạn mức và history đầy đủ phải được kiểm soát theo policy.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'submitted'
  AND i.created_by <> :actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_role_bindings AS b
    WHERE b.tenant_id = :verified_tenant_id
      AND b.subject_id = :actor_id
      AND b.role_id = 'invoice_approver'
      AND b.active = TRUE
      AND b.valid_from_utc <= CURRENT_TIMESTAMP
      AND (
        b.expires_at_utc IS NULL
        OR CURRENT_TIMESTAMP < b.expires_at_utc
      )
  )
RETURNING i.id, i.status, i.version;
```

Điều kiện trên **không tự kiểm tra** lịch sử ai đổi beneficiary, toàn bộ effective roles từ IdP/group, MFA hay hạn mức. Các điều kiện ấy phải được áp và bảo đảm nhất quán với điểm commit theo mô hình hệ thống đã chọn. Nếu DB/IAM nằm khác nguồn, một transaction đơn không tự bao phủ mọi sự thay đổi entitlement bên ngoài.

`UPDATE` trả **0 hàng** nghĩa không có update nào được commit bởi câu lệnh này; có thể do state/version sai, role không còn hiệu lực hoặc object không thuộc scope. Phản hồi nên chọn `403`, `404` hay `409` theo hợp đồng, đồng thời tránh xác nhận object của tenant khác có tồn tại.

### DSoD với hai approver

Nếu giao dịch cần hai người duyệt, hệ thống có thể dùng bảng `approvals(payment_id, actor_person_id, step, status, revision)`, unique constraint cho mỗi người/giao dịch, và transaction kiểm tra bước/phân quyền. Việc có hai `role` hoặc hai `session` **không có nghĩa có hai người độc lập**. Đối với số tiền lớn, phải kiểm tra distinct person, trạng thái step và phê duyệt trước tại commit.

## 18. Static SoD, role activation và quyền tại thời điểm dùng

Một số hệ thống RBAC cho user có nhiều assigned roles nhưng chỉ **activate một tập role** trong phiên hoặc tác vụ. Điều này có thể hỗ trợ DSoD:

```text
Assigned roles: [payment_initiator, payment_releaser]
Activated roles at operation A: [payment_initiator]
Activated roles at operation B: [payment_releaser]
```

Nhưng **chỉ chuyển activated role không đủ** để ngăn tự duyệt nếu actor dùng role initiator tạo payment rồi chuyển sang releaser. Cần rule gắn lịch sử với **object cụ thể**.

| Cơ chế | Có giải quyết self-approval không? | Vì sao? |
| --- | --- | --- |
| Chặn hai role cùng được assigned | Có thể, theo SSoD nghiêm ngặt | Không một actor sở hữu đồng thời hai role |
| Chỉ cho activate một role tại một thời điểm | **Chưa đủ** | Có thể chuyển role giữa hai bước |
| So sánh `createdBy != actorId` tại approve | Có tác dụng với một actor ID | Cần bảo vệ alternate account/delegation nếu có |
| Kiểm tra lịch sử `beneficiaryChangedBy` | Bổ sung rào chắn | Chặn actor từng sửa dữ liệu nhạy cảm |
| Hai approver distinct person | Hỗ trợ quorum | Cần liên kết identity và kiểm tra atomic |

**SSoD và DSoD phải được trình bày rõ với người dùng/quản trị viên**: “không được đồng sở hữu” khác “được sở hữu nhưng không được thực hiện cả hai bước trên cùng giao dịch”.

## 19. Exception và quyền khẩn cấp không được thành đường bypass

Thực tế đôi khi cần nhân sự thay ca, xử lý sự cố hoặc khẩn cấp. Có thể có workflow **Just-in-Time (JIT)** hoặc **break-glass** để tạm nâng quyền, nhưng ngoại lệ phải có chính sách riêng.

Một exception hợp lệ nên nêu:

1. **Lý do/ticket:** yêu cầu cụ thể, có người chịu trách nhiệm.
2. **Actor:** danh tính thực, không dùng tài khoản chia sẻ không truy nguyên.
3. **Scope:** tenant, action, resource hoặc tập resource nhỏ nhất.
4. **Thời hạn:** `validFromUtc`/`expiresAtUtc`, không vô thời hạn.
5. **Approval:** phê duyệt độc lập theo rủi ro; không tự duyệt exception.
6. **Rào chắn không bỏ qua:** tenant isolation, dữ liệu restricted, token/MFA và policy global bắt buộc.
7. **Audit và review:** log hoạt động, thông báo phù hợp, xem xét sau khi dùng.
8. **Revoke/rollback:** cơ chế kết thúc tự động và kiểm chứng quyền hiệu lực.

Không đặt `if (isEmergency) return true` ở đầu evaluator. Nếu policy có ngoại lệ SSoD, phải **giới hạn chính xác rule được miễn**, không bỏ qua toàn bộ authorization.

### Nếu không có người thứ hai lúc khẩn cấp?

Nghiệp vụ có thể định nghĩa cơ chế kiểm soát bù: quyền cực hẹp trong thời hạn ngắn, ghi audit bất biến, giám sát real-time, review độc lập sau đó và giới hạn giao dịch. Đó là quyết định rủi ro được phê duyệt, **không mặc định tương đương việc bảo đảm two-person control**.

## 20. PEP, PDP, PIP và PAP trong quản trị conflicting role

| Thành phần | Trách nhiệm khi **gán role** | Trách nhiệm khi **thực thi action** |
| --- | --- | --- |
| **PEP** | Chặn yêu cầu cấp role trái quyền/conflict tại IAM API | Chặn action nếu SoD/object/tenant decision không phải PERMIT |
| **PDP** | Xét actor có được cấp role, SoD pair/constraint, scope | Xét role, object, workflow history, MFA, limits, explicit deny |
| **PIP** | Cung cấp effective roles, group, hierarchy, grants, expiry | Cung cấp object creator, trạng thái, lịch sử chỉnh sửa, ACL |
| **PAP** | Quản lý SoD policy/matrix, version, approval, ngoại lệ | Phát hành policy/combining rules và quy trình rollback |

```mermaid
flowchart TD
    A["SoD rule/policy version do PAP phát hành"] --> B["PDP"]
    C["Role grants, group, hierarchy từ PIP"] --> B
    D["Object/transaction history từ PIP"] --> B
    E["PEP gán role hoặc thực hiện action"] --> B
    B --> F{"PERMIT cuối hợp lệ?"}
    F -->|Không / lỗi| G["PEP không ghi hoặc thực thi"]
    F -->|Có| H["PEP áp precondition tại lúc commit"]
    H --> I["Audit decision và execution outcome"]
```

Một policy engine có thể trả `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`. Với mọi combining semantics, **không được coi một rule cho phép như quyền ghi đè rào chắn deny bắt buộc hoặc tenant boundary**. Một rule không áp dụng không tự tạo `PERMIT`.

## 21. Thu hồi role, cache và thay đổi đồng thời

Role có thể bị thu hồi nhưng token, cache hoặc worker vẫn mang thông tin cũ:

| Loại dữ liệu cache | Rủi ro | Điều kiện nên có |
| --- | --- | --- |
| Effective role set | Không phát hiện conflict mới từ group/hierarchy | Revision/source, invalidation khi group/role đổi |
| SoD decision | `PERMIT` cũ dùng sau role grant mới | Key theo subject, tenant, action, policy/role revision |
| Role binding | Revoke chưa có hiệu lực trong PIP | TTL và mức nhất quán theo rủi ro |
| Transaction history | Không biết actor đã sửa beneficiary | Event/version hoặc dữ liệu history cập nhật đúng |
| Object state | Approve lại giao dịch đã duyệt | Version và precondition tại commit |
| JIT exception | Exception hết hạn còn được dùng | TTL không vượt `expiresAtUtc`; revoke |
| Session role activation | Role khác được activate nhưng decision cache không đổi | Key theo activation và context hợp lệ |

**Một lỗi tinh vi:** SSoD rule được kiểm tra trước khi thêm user vào nhóm, nhưng việc đổi group-to-role mapping sau đó làm tập role hiệu lực trở thành xung đột. Audit cần quan sát *effective access* sau các thay đổi gián tiếp, không chỉ màn hình gán role trực tiếp.

### Yêu cầu tính nhất quán

Tổ chức cần xác định:

- Khi thu hồi role nhạy cảm, bao lâu sau PEP phải ngừng cho phép?
- Khi gán role, PDP phải xem bản role/policy version nào?
- Có một nguồn ghi authority hay nhiều nguồn (IAM, IdP, app DB)?
- Nếu PIP trả snapshot không đầy đủ do timeout, đánh giá có fail closed không?
- Khi hai admin gán hai role xung đột đồng thời, locking/serialization có ngăn được cả hai commit không?

Với action nhạy cảm, đừng thiết kế `PERMIT` cache vô hạn hoặc bỏ qua giới hạn thời hạn grant.

## 22. SoD ở API phụ, job nền, workflow và thay đổi danh tính

Một rule đúng ở endpoint `/invoices/:id/approve` chưa đủ nếu cùng hành động có thể đi qua:

- GraphQL mutation hoặc JSON-RPC operation khác.
- Admin console, CLI hoặc API version cũ.
- Bulk approval/import.
- Message consumer, scheduled job, batch processor.
- Workflow engine tự động chuyển trạng thái.
- Service account có đặc quyền thay user.
- Export/reconciliation hoặc API quản trị policy/grants.

Với job nền, payload `{ authorized: true }` không chứng minh quyền còn hợp lệ khi chạy. Cần quyết định rõ **authorize-at-request** hay **authorize-at-use** theo nghiệp vụ; với thao tác phê duyệt/thanh toán có tác động khó thu hồi, thường cần kiểm tra vai trò, người thực hiện và workflow ở thời điểm commit.

### Service account và delegated actor

Nếu worker dùng service account chung có quyền `payment:release`, vẫn phải biết **ai là người đề nghị**, role/tenant nào được dùng và liệu người đó có quan hệ maker/checker trái phép hay không. Đừng so sánh `payment.createdBy` với `serviceAccountId` rồi kết luận hai người khác nhau. Đây là một dạng **confused deputy**, nơi service đặc quyền thực hiện thay một actor không đủ quyền.

Với hành động hệ thống tự động có chủ đích (scheduled release), hãy định nghĩa **automation principal** và policy riêng, có scope và approval; không giả mạo một người duyệt độc lập.

## 23. Audit: giải thích được conflict và kết quả thực thi

Log phải phân biệt **đề nghị gán role**, **kết quả xét conflict**, **thay đổi entitlement đã commit** và **quyết định sử dụng quyền trên giao dịch**.

Ví dụ audit nội bộ cho gán role bị chặn:

```json
{
  "event": "authorization.sod_role_assignment",
  "requestId": "req-531",
  "actorId": "admin-7",
  "targetSubjectId": "u17",
  "tenantId": "T1",
  "requestedRole": "payment_releaser",
  "decision": "DENY",
  "reasonCode": "static-sod-conflict",
  "conflictRuleId": "payment-maker-checker",
  "conflictingEffectiveRole": "payment_initiator",
  "policyVersion": 4,
  "enforcement": "NOT_COMMITTED"
}
```

Ví dụ audit cho một hành động DSoD bị từ chối:

```json
{
  "event": "authorization.sod_transaction_decision",
  "requestId": "req-532",
  "actorId": "u17",
  "tenantId": "T1",
  "action": "invoice:approve",
  "resourceId": "INV-42",
  "decision": "DENY",
  "reasonCode": "maker-checker-or-history-conflict",
  "policyVersion": 4,
  "executionResult": "NOT_EXECUTED"
}
```

**Không ghi thông tin ngân hàng, số tiền nhạy cảm không cần thiết, token, mật khẩu hoặc lịch sử giao dịch đầy đủ** vào log. Các sự kiện SoD có thể nhạy cảm vì lộ cấu trúc tổ chức và role, nên quyền xem audit cũng phải được phân quyền đúng tenant và chức năng.

### Chỉ số hữu ích

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số đề nghị grant bị SSoD chặn | Theo dõi việc kiểm soát role assignments |
| Số giao dịch DSoD `DENY` | Phát hiện cố tự duyệt hoặc workflow chưa rõ |
| Số conflict trong effective role reconciliation | Tìm cấp quyền gián tiếp bị bỏ sót |
| Số exception JIT còn hiệu lực/quá hạn | Kiểm soát đặc quyền tạm thời |
| Thời gian revoke-to-enforcement | Đo độ trễ thu hồi quyền |
| Số PIP/PDP error/fail-closed | Phát hiện lỗi vận hành hoặc policy |
| Số finding mở và retest PASS | Quản lý khắc phục và kiểm toán |

Số lần `DENY` không tự chứng minh người dùng có ý đồ xấu; cũng có thể là UI sai, thay đổi role chậm hoặc quy trình chưa rõ. Cần xem tương quan theo hoạt động và rủi ro, không suy diễn từ một event đơn lẻ.

## 24. Những anti-pattern và cách khắc phục

| Anti-pattern | Hậu quả | Giải pháp |
| --- | --- | --- |
| Chỉ so sánh role được gán trực tiếp | Bỏ sót group/hierarchy/JIT | Tính effective role từ nguồn đầy đủ |
| Coi `tenant_admin` bỏ mọi SoD | Tự cấp quyền và tự duyệt | Chính sách ngoại lệ riêng, review độc lập |
| SoD chỉ ở giao diện cấp role | API/IdP sync vẫn tạo xung đột | Enforcement tại nguồn ghi và reconciliation |
| Kiểm tra role pair nhưng không xét permission bundle | Tổ hợp quyền nhạy cảm bị ẩn | Permission-level conflict rules |
| Cấm creator/approver cùng role nhưng không kiểm transaction history | Role switch hoặc alternate path lách rule | DSoD/history-based controls |
| So sánh `createdBy` với service account của worker | Worker trở thành checker giả | Giữ delegated actor/principal đúng |
| Gán role sau khi check, không transaction | Race: hai role conflict được gán song song | Serialized write/lock và recheck |
| Không xét hiệu lực tương lai của grant | Hai role tự overlap khi job kích hoạt | Interval overlap validation |
| Bỏ tenant khi kiểm conflict | Chặn sai hoặc cho phép chéo tenant | Scope chính xác, global policy riêng |
| `catch(PipError) { return allow; }` | Lỗi đánh giá thành cấp quyền | Không có PERMIT thì không thực thi |
| Duyệt theo role nhưng không kiểm object state/owner | Duyệt lại hoặc tự duyệt | PEP/PDP + DB preconditions |
| Chỉ kiểm ở REST, quên bulk/GraphQL/job | Bypass qua API phụ | Domain/service boundary enforcement |
| Cache SoD `PERMIT` không gắn role/policy version | Dùng quyền cũ sau revoke/grant mới | Revision, TTL và invalidation |
| Exception không hết hạn, tự phê duyệt | Phân tách nhiệm vụ bị vô hiệu | JIT scope/expiry/approval/audit |
| Audit `PERMIT` coi như transaction đã commit | Sai bằng chứng | Ghi riêng decision và commit outcome |

## 25. Ma trận kiểm thử Conflicting role

Kiểm thử phải có cả **cấp role, kích hoạt role, transaction cụ thể và đường thực thi phụ**. Kết quả `DENY` chỉ đạt nếu **không có grant/side effect trái quyền**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| CR01 | u17 chỉ có `payment_initiator@T1` | Không có conflict pair hiện tại |
| CR02 | Gán `payment_releaser@T1` cho u17 đang có initiator@T1 | Chặn theo SSoD |
| CR03 | u17 là releaser@T2, initiator@T1 | Theo tenant-scoped policy không tự coi conflict; vẫn cô lập tenant |
| CR04 | u17 có `payment_supervisor@T1` hàm ý releaser, được gán initiator | Phát hiện conflict gián tiếp |
| CR05 | u17 có releaser qua group IdP | Phát hiện conflict khi thêm initiator |
| CR06 | Membership group đã hết hạn | Không coi grant còn hiệu lực ngoài chính sách |
| CR07 | Hai role conflict có khoảng thời gian chồng lấp trong tương lai | Chặn nếu SSoD cấm đồng sở hữu theo interval |
| CR08 | Hai role có khoảng không giao nhau | Xét theo policy thời hạn, không kết luận chồng lấp sai |
| CR09 | Group-to-role mapping thay khiến u17 có cặp conflict | Reconciliation phát hiện và xử lý |
| CR10 | Bundle thêm permission `policy:publish` cho role cấp quyền | Permission-level SoD diff phát hiện |
| CR11 | Role hierarchy có cycle | Không đánh giá giả cho phép; báo lỗi |
| CR12 | Role lạ hoặc source grant chưa xác minh | Không cấp role/action từ dữ liệu lỗi |
| CR13 | PIP timeout khi tải nhóm/role | Không tạo `PERMIT` |
| CR14 | Hai admin đồng thời gán hai role xung đột | Không cùng commit theo cơ chế serialization |
| CR15 | Admin thiếu `tenant:grant-role` thử gán role | Chặn, kể cả không có conflict |
| CR16 | Admin@T1 gán role cho user T2 ngoài thẩm quyền | Không tạo role binding T2 |
| CR17 | User có `invoice_creator` và `invoice_approver` theo chính sách DSoD | Có thể đồng sở hữu nếu policy cho phép |
| CR18 | Actor duyệt invoice do chính mình tạo | `DENY`, DB không thay đổi |
| CR19 | Actor duyệt invoice do người khác tạo đúng role/state/MFA | `PERMIT` nếu đủ điều kiện khác |
| CR20 | Actor từng sửa thông tin thụ hưởng rồi duyệt | `DENY` theo history-based rule |
| CR21 | Actor là reviewer nhưng invoice đã `paid` | `DENY`, không update |
| CR22 | Actor duyệt invoice T2 với approver@T1 | `DENY`, không chéo tenant |
| CR23 | MFA quá cũ hoặc thiếu | Không duyệt dù role/context khác đúng |
| CR24 | Số tiền vượt hạn mức | `DENY` theo ABAC |
| CR25 | User activate initiator rồi chuyển releaser để tự duyệt | Rule theo object/history vẫn chặn |
| CR26 | Một người dùng hai account khác nhau làm hai approver | Test kiểm soát person identity nếu policy yêu cầu |
| CR27 | Giao dịch yêu cầu hai approver nhưng hai lần duyệt từ cùng actor | Không đạt quorum |
| CR28 | Role bị thu hồi trước commit | Không vượt chính sách consistency/revoke |
| CR29 | Object state/version thay sau PDP `PERMIT` | Conditional update không ghi sai |
| CR30 | Hệ thống dùng cache `PERMIT` sau khi role/SoD policy đổi | Decision phải được tính lại theo version mới |
| CR31 | `break-glass` không có approval/expiry | Không tạo ngoại lệ vô điều kiện |
| CR32 | Ngoại lệ hợp lệ nhưng actor thử dùng ngoài scope/TTL | Chặn đúng ranh giới |
| CR33 | Bulk approve chứa invoice do actor tạo | Item đó không được duyệt |
| CR34 | GraphQL/RPC dùng operation approve khác route REST | Cùng SoD policy |
| CR35 | Worker release dùng service account chung | Vẫn xác minh delegated actor/history |
| CR36 | SoD decision `DENY` nhưng API vẫn phát event/ghi DB | Test phát hiện và đánh dấu FAIL |
| CR37 | Policy engine `INDETERMINATE` | PEP không thực thi |
| CR38 | Audit cho phép gán role nhưng transaction rollback | Log kết quả không nói đã cấp quyền |
| CR39 | Team/tenant name trùng nhau | Không gộp entitlement khác scope |
| CR40 | User có quyền từ hai nguồn, thu hồi một nguồn | Tính lại effective permission/conflict từ nguồn còn lại |

### Bất biến dùng cho test

```text
Future effective roles có cặp SSoD bị cấm trong scope
  => Không commit việc cấp role tạo conflict.

Actor có role approver nhưng đã tạo/chỉnh sửa dữ liệu nhạy cảm
  => Không tự approve đối tượng bị rule DSoD/history chặn.

Role/tenant/grant/policy/context không đầy đủ hoặc không đáng tin
  => Không tạo PERMIT bằng fallback.

Hai request grant cạnh tranh trên cùng subject@tenant
  => Không commit đồng thời cấu hình vi phạm SoD.

Không có PERMIT cuối hợp lệ tại PEP
  => Không ghi DB, cấp quyền, phát event hoặc công bố file.
```

Nên có **integration test với transaction và DB thật**, test race bằng hai request song song có barrier, test response và bản ghi role sau commit. Với action approval, kiểm tra invoice, approval table, outbox và audit để xác minh không có side effect trái quyền. Với tính nhất quán đa service, kiểm thử việc quyền được thu hồi nhưng PIP/cache còn dữ liệu cũ.

## 26. Bài tập thực hành: Conflicting role trong SaaS tài chính

Một hệ thống đa tenant có các role:

```text
expense_creator, expense_approver,
payment_initiator, payment_releaser,
role_grant_admin, policy_publisher,
audit_reviewer
```

Hóa đơn và thanh toán đều có `tenantId`, `createdBy`, `status`, `version`, `amountMinorUnits`; thanh toán còn có lịch sử ai sửa tài khoản thụ hưởng. Nguồn quyền gồm role trực tiếp, group IAM, nested role và grant JIT.

**Yêu cầu:**

1. Lập ma trận **cặp role xung đột** và giải thích cặp nào áp SSoD hay DSoD; nêu ít nhất một trường hợp **không nên** cấm đồng sở hữu.
2. Xác định scope tenant/project/global cho từng rule và lý do.
3. Vẽ đường role gián tiếp từ group/hierarchy dẫn tới xung đột giữa initiator và releaser.
4. Viết role/permission catalog và cách tính tập effective permissions có độ tươi đáng tin.
5. Thiết kế API `POST /tenants/{tenantId}/role-grants` có xác minh quyền **của người cấp** và chống self-escalation.
6. Giải thích vì sao hai yêu cầu gán role đồng thời có thể vượt SSoD nếu chỉ `SELECT` rồi `INSERT` mà không lock.
7. Đề xuất transaction/serialized entitlement writer phù hợp; ghi rõ giả định khi IAM nằm ngoài DB.
8. Viết DSoD rule `invoice:approve` có tenant, state, creator, history, MFA, hạn mức và đúng action.
9. Thiết kế logic hai approver distinct person cho khoản thanh toán vượt ngưỡng và cách chặn cùng người dùng nhiều account.
10. Định nghĩa quy trình exception JIT/break-glass với approval, scope, expiry và audit.
11. Đề xuất cache invalidation khi thay group membership, role hierarchy hoặc policy version.
12. Viết ít nhất 15 test, có indirect role, tenant khác, interval overlap, race, self-approval, account thay thế, job, policy lỗi và DB side effect.

**Gợi ý đối chiếu:** SoD không đơn giản là `roleA !== roleB`. Người giữ `payment_supervisor` có thể **thừa hưởng** releaser; vai trò tại T1 không tạo quyền T2; một người được giữ cả creator và approver nếu doanh nghiệp chọn DSoD nhưng **không được duyệt giao dịch của chính mình**. Kiểm tra role trước khi commit chưa đủ nếu role/object thay đổi đồng thời hoặc worker dùng service account thay cho actor thật.

## 27. Checklist triển khai Conflicting role

- [ ] Mục tiêu kiểm soát SoD và rủi ro nghiệp vụ được mô tả rõ.
- [ ] Phân biệt rule SSoD, DSoD, history-based, n-of-m; không trộn ngữ nghĩa.
- [ ] Có conflict matrix/constraint với owner, version, scope và thời hạn.
- [ ] Role, permission, group, hierarchy, bundle, JIT và delegated grant được tính trên effective access.
- [ ] Không coi tên role hoặc quyền admin là bypass SoD ngầm.
- [ ] Role ở tenant/project khác không tự có hiệu lực trong scope hiện hành.
- [ ] Mọi đường tạo/sửa role binding và group mapping áp SoD hoặc reconciliation.
- [ ] Người yêu cầu cấp role được xác minh quyền quản trị **đúng role và tenant**.
- [ ] Kiểm tra trạng thái giả định sau role grant, kể cả khoảng thời gian overlap.
- [ ] Assignment được serialized/transaction và recheck sau lock để tránh race.
- [ ] PIP trả snapshot nguồn quyền đầy đủ, có provenance/revision và báo lỗi rõ.
- [ ] Runtime SoD kiểm tra action, object thật, state, creator, history, MFA và hạn mức.
- [ ] Điều kiện ghi/approve được bảo vệ tại commit hoặc bằng mô hình consistency đã duyệt.
- [ ] Hai người duyệt được xác minh độc lập nếu workflow yêu cầu; không chỉ hai role/session.
- [ ] Exception JIT/break-glass có scope nhỏ, expiry, approval độc lập và audit.
- [ ] Cache/decision TTL và invalidation xét role/group/policy/transaction version.
- [ ] API REST, RPC, GraphQL, bulk, worker và service nội bộ dùng rule tương đương.
- [ ] `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` hoặc lỗi PIP/PDP không thực thi action.
- [ ] Audit phân biệt conflict finding, decision và commit result, không ghi secrets.
- [ ] Test có happy path, conflict trực tiếp/gián tiếp, cross-tenant, race, history, lỗi và side effects.

## 28. Ghi nhớ

**Conflicting role là việc nhiều vai trò hoặc quyền hạn kết hợp có thể phá mục tiêu phân tách nhiệm vụ.** Với **Static SoD**, hệ thống ngăn một subject sở hữu/được kích hoạt tổ hợp role bị cấm trong đúng scope; với **Dynamic và history-based SoD**, hệ thống kiểm tra **giao dịch cụ thể, actor và lịch sử** ngay khi thực hiện, nên một approver không thể tự duyệt giao dịch của mình chỉ nhờ đổi role hoặc đường API. Thiết kế an toàn phải xét **effective roles/permissions từ mọi nguồn**, phạm vi tenant, thời hạn, đồng thời hóa thao tác gán role, ngăn TOCTOU, quản lý ngoại lệ và giữ audit rõ ràng. **Chỉ khi toàn bộ điều kiện subject–action–resource–context và SoD đều thỏa, PEP mới được thực thi trên `PERMIT` cuối hợp lệ.**
