# Policy conflict detection — Phát hiện xung đột chính sách trong phân tách nhiệm vụ

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định quyền phải xét **principal, action, resource và context**, bao gồm RBAC, ABAC, quyền theo đối tượng và tenant, cùng thực thi tại server. Chương **Separation of duties** đặt thêm câu hỏi: **những nhiệm vụ nào không được phép tập trung vào cùng một người, vai trò, hoặc chuỗi hành động?**

Bài **Policy conflict detection** giúp người học:

1. Phân biệt **xung đột các rule PERMIT/DENY** với **vi phạm Separation of Duties (SoD)**; hiểu vì sao thuật toán kết hợp policy chưa đủ ngăn tự duyệt.
2. Trình bày **Static SoD (SSoD)**, **Dynamic SoD (DSoD)**, SoD theo lịch sử giao dịch và các tổ hợp quyền nguy hiểm (toxic combinations).
3. Phát hiện xung đột từ **effective permissions** thông qua role, group, ACL, ReBAC, ownership, delegation và service principal; không chỉ so tên role.
4. Kiểm tra xung đột ở các thời điểm **thiết kế/publish policy, cấp quyền, thay đổi nhóm, kích hoạt session và commit workflow**.
5. Thiết kế quy tắc SoD có tenant/object scope, ngữ nghĩa DENY, dữ liệu tin cậy, consistency, audit và fail closed.
6. Áp dụng sơ đồ, TypeScript, PostgreSQL, ma trận kiểm thử và tình huống tạo–duyệt–phát hành thanh toán.

## 1. Policy conflict là gì?

**Policy conflict** là tình huống các chính sách hoặc ràng buộc quyền đưa ra kết quả không nhất quán, tạo khả năng cấp quyền ngoài dự kiến hoặc cho phép một trạng thái vi phạm bất biến bảo mật.

Không phải mọi conflict đều cùng loại:

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Decision conflict** | Một rule PERMIT invoice.export, rule khác DENY cùng yêu cầu | Phải biết cách kết hợp rule |
| **SoD assignment conflict** | User có thể vừa tạo vendor vừa xác minh tài khoản ngân hàng của vendor trong cùng scope | Tập quyền hiệu lực vi phạm phân tách nhiệm vụ |
| **SoD transaction conflict** | User tạo payment rồi tự duyệt chính payment đó | Conflict theo lịch sử object/giao dịch |
| **Policy inconsistency** | Điều kiện vừa đòi MFA vừa đòi NOT MFA cho cùng nhánh | Có rule không thể áp dụng như tác giả mong muốn |
| **Shadowing/gap** | PERMIT rộng che DENY, hoặc không bảo vệ batch.export | Tạo lỗ hổng do cấu hình/chính sách thiếu |

**Phát hiện xung đột không đồng nghĩa cấp quyền.** Nó tìm ra trạng thái hoặc yêu cầu trái một quy tắc đã định; việc cho phép hay chặn tại runtime vẫn do **PEP** thực thi sau khi **PDP** ra quyết định hợp lệ.

### 1.1. Các hành động đơn lẻ hợp lệ nhưng tổ hợp thì nguy hiểm

Một hệ thống thanh toán có ba action:

~~~text
vendor.create
vendor.bankAccount.verify
payment.release
~~~

Nếu một principal có cả ba quyền trên cùng phạm vi và có thể tự hoàn thành từ khởi tạo nhà cung cấp đến chuyển tiền, các lớp kiểm soát độc lập có thể bị phá vỡ.

Mỗi permission có thể đúng với một vai trò cụ thể; nhưng **cùng một principal có cả ba** lại có thể là tổ hợp bị policy SoD cấm.

**Xung đột SoD có thể tồn tại ngay cả khi mọi lần gọi authorize đơn lẻ đều trả PERMIT.**

## 2. Vì sao phải phân tách nhiệm vụ?

**Separation of Duties** tách những khả năng có thể dẫn đến gian lận, tự phê duyệt, sai sót hoặc lạm quyền khi tập trung vào cùng một chủ thể.

Các ví dụ thực tế:

- Người tạo nhà cung cấp khác người xác minh tài khoản ngân hàng.
- Người đề nghị thanh toán khác người phê duyệt hoặc phát hành thanh toán.
- Người xin quyền quản trị khác người phê duyệt yêu cầu của chính mình.
- Người viết thay đổi bảo mật khác người phê duyệt và phát hành policy đó.
- Người lập hóa đơn khác người phê duyệt hoặc xóa/điều chỉnh hóa đơn.
- Người đề nghị xuất dữ liệu nhạy cảm khác người phê duyệt yêu cầu xuất.

**SoD không có nghĩa mọi người phải có role khác nhau ở mọi trường hợp.** Tổ chức phải nêu rõ tập action xung đột, tenant, đối tượng, phạm vi thời gian, ngưỡng rủi ro và các ngoại lệ được phê duyệt.

### 2.1. Khác biệt với least privilege

- **Least privilege:** principal có đúng những quyền cần cho nhiệm vụ của mình hay không?
- **SoD:** tập quyền hoặc các bước mà principal thực hiện có phá sự độc lập cần thiết giữa các nhiệm vụ không?

Một người kiêm nhiệm hai vai trò có thể cần từng quyền theo nghiệp vụ, nhưng việc gộp lại có thể **vẫn vi phạm SoD**.

### 2.2. Không chỉ so username

Nếu một người có hai tài khoản hoặc một service hoạt động thay người đó, chỉ so sánh username có thể cho phép họ tự tạo và tự duyệt.

Khi có yêu cầu bảo đảm hai người độc lập, workflow cần một **accountableHumanId** hoặc danh tính chịu trách nhiệm đã được xác minh, cùng **actor/effective principal/delegation scope**. Không suy danh tính con người bằng IP, tên hiển thị hoặc header client tự khai.

## 3. Static, dynamic và history-based SoD

### 3.1. Static SoD (SSoD)

**SSoD** ngăn việc **gán đồng thời** một tập role/permission xung đột cho cùng một principal theo phạm vi policy.

~~~text
Conflict:
  payment_requester
  payment_approver

Rule:
  một user không được có đồng thời
  payment.request AND payment.approve
  trên cùng scope được chính sách đánh dấu loại trừ.
~~~

Kiểm tra cần xảy ra khi admin **gán role, thêm vào group, tạo ACL, cấp delegation hoặc sửa role hierarchy**. Khi hợp lệ mới commit grant.

SSoD giảm nguy cơ từ trước nhưng có thể quá cứng với một người cần hai loại công việc trên hai dự án độc lập; vì vậy phải nêu rõ scope.

### 3.2. Dynamic SoD (DSoD)

**DSoD** hạn chế việc **kích hoạt hoặc sử dụng đồng thời** các quyền xung đột trong một session, job hoặc giao dịch, dù user có thể sở hữu cả hai role.

Ví dụ An có thể được phép tạo hóa đơn này và duyệt hóa đơn khác. Nhưng:

~~~text
invoice-81.createdBy = human:An
invoice-81.approvedBy = human:An
  -> DENY theo rule maker-checker

invoice-82.createdBy = human:Bình
invoice-82.approvedBy = human:An
  -> có thể PERMIT nếu các điều kiện khác thỏa
~~~

**Chặn hai role đồng thời trong session chưa đủ** khi user đăng xuất rồi đăng nhập lại bằng role kia. Cần kiểm tra lịch sử cùng object ở lúc approve.

### 3.3. History-based hoặc transaction-scoped SoD

Một số yêu cầu phụ thuộc các bước đã diễn ra:

~~~text
payment-81:
  requestedBy = human-17
  checkedBy   = human-23
  releasedBy  = human-42

Constraint:
  requestedBy != checkedBy
  AND releasedBy != requestedBy
  AND releasedBy != checkedBy
~~~

Đây chỉ là **một chính sách minh họa**. Trong một ứng dụng khác, có thể chỉ yêu cầu người duyệt khác người tạo, hoặc yêu cầu hai cấp duyệt khi giá trị vượt ngưỡng.

### 3.4. Bảng so sánh

| Kiểu | Thời điểm | Dữ liệu cần | Giới hạn |
| --- | --- | --- | --- |
| **SSoD** | Cấp/thu hồi quyền; thay group/role hierarchy | Effective permission, scope | Không thay ràng buộc lịch sử từng giao dịch |
| **Session DSoD** | Kích hoạt quyền/role trong session | User/session/activated roles | Session mới có thể reset trạng thái |
| **Transaction DSoD** | Submit/approve/release/commit | Actor đã làm các bước trước, object, workflow | Cần transaction và identity đáng tin |
| **History-based** | Quy trình nhiều bước hoặc sau commit | Lịch sử bất biến đủ bảo đảm | Dữ liệu lịch sử sai/cũ sẽ dẫn tới quyết định sai |
| **Continuous review** | Theo lịch và khi role/policy/graph đổi | Snapshots, entitlement provenance | Phát hiện hậu kỳ không thay chặn runtime |

**Kiến trúc vững thường kết hợp SSoD và kiểm tra giao dịch**, cộng audit/monitoring.

## 4. Phải phân tích effective permissions và scope

Giả sử policy cấm một user vừa **vendor.create** vừa **vendor.bankAccount.verify** trong cùng tenant.

~~~text
An có role vendor_creator trực tiếp.
An không có role vendor_verifier trực tiếp.

Nhưng:
  An thuộc group finance.
  Group finance có permission vendor.bankAccount.verify.
  An nhận thêm ACL verifier trên vendor-81.
  Manager có thể ủy quyền verifier cho An.
~~~

Nếu chỉ so **tên role trực tiếp** thì bỏ sót đường gián tiếp.

| Nguồn quyền | Ví dụ | Rủi ro nếu bỏ |
| --- | --- | --- |
| Direct role | requester @ tenant north | Không thấy role khác từ group |
| Group/nested group | group finance chứa user An | Quyền gián tiếp vẫn tạo conflict |
| Role hierarchy | finance_admin bao gồm requester và reviewer | Role tổng hợp mang cả hai quyền |
| Object ACL | vendor-81 được cấp verify trực tiếp | Conflict ở mức object |
| ReBAC/owner | owner relation cấp approve | Relation cấp permission không mang tên role |
| ABAC | approve khi amount dưới ngưỡng | Conflict có thể phụ thuộc context |
| Delegation | manager ủy quyền tạm quyền duyệt | Actor có quyền hiệu lực dù không có binding trực tiếp |
| Service principal | worker duyệt thay user | Cần phân biệt actor kỹ thuật và người chịu trách nhiệm |
| Break glass | elevated privilege có hạn | Phải xử lý ngoại lệ và monitor |

**Tên role giống nhau không chứng minh permission giống nhau.** Role có scope, ID, version và mapping action cụ thể.

### 4.1. Quyền xung đột chỉ khi scope giao nhau theo policy

~~~text
Grant A: payment.request @ project:alpha
Grant B: payment.approve @ project:beta
~~~

Nếu các project độc lập theo policy scoped, hai grants có thể không xung đột.

~~~text
Grant A: payment.request @ tenant:north
Grant B: payment.approve @ project:alpha thuộc tenant:north
~~~

Hai phạm vi giao nhau, nên có thể hình thành conflict trong project alpha.

Mô hình tư duy:

~~~text
toxic(A, B) =
  incompatibleActions(A.action, B.action)
  AND sameAccountablePrincipal(A, B)
  AND authorizedScopesOverlap(A.scope, B.scope)
  AND conditionsCouldCoexist(A, B)
~~~

Trong chính sách global, hai grant ở tenant khác nhau **vẫn có thể bị coi xung đột**; không mặc định mọi SoD được cô lập theo tenant.

**Khả năng cùng tồn tại của điều kiện ABAC** có thể phụ thuộc thời gian, thiết bị, trạng thái đối tượng, approval và dữ liệu động. Nếu không thể xác minh, không được tự coi là an toàn khi cấp quyền nhạy cảm: chuyển review hoặc fail closed theo hợp đồng.

## 5. Conflict giữa PERMIT và DENY

Một PDP có hai rule:

~~~text
R1:
  effect = PERMIT
  target = document.export
  condition = principal.role == finance_exporter

R2:
  effect = DENY
  target = document.export
  condition = resource.legalHold == true
~~~

Nếu user là finance_exporter và tài liệu có legalHold, hai rule cùng áp dụng với **hiệu lực khác nhau**. Hệ thống phải định nghĩa **policy combining algorithm**:

- **Deny-overrides:** DENY có thể thắng PERMIT.
- **Permit-overrides:** PERMIT có thể thắng DENY theo semantics cấu hình; nguy hiểm nếu DENY là rào chắn bắt buộc.
- **First-applicable:** thứ tự rule quyết định kết quả.
- **Only-one-applicable hoặc custom:** cần xử lý nhiều rule cùng áp dụng.

Không có thuật toán kết hợp mặc định cho mọi PDP. Phải kiểm thử **target mismatch, condition false, NOT_APPLICABLE và INDETERMINATE**, không chỉ PERMIT/DENY.

### 5.1. Deny-overrides không thay thế SoD

~~~text
P1: PERMIT invoice.create cho role invoice_creator.
P2: PERMIT invoice.approve cho role invoice_approver.
~~~

Mọi quyết định đơn lẻ đều có thể PERMIT. **Không có DENY trong cùng request để combining xử lý**, nhưng user có thể tự tạo và tự duyệt hóa đơn.

Cần quy tắc SoD riêng ở assignment hoặc workflow.

### 5.2. Overlap, shadowing, gap và policy contradiction

| Hiện tượng | Ví dụ | Nguy cơ |
| --- | --- | --- |
| Overlap | Hai rule tác động cùng principal/action/resource/context | Không rõ precedence |
| Contradiction | Policy vừa yêu cầu MFA, rule khác cho phép bypass | Đường cấp quyền không dự kiến |
| Shadowing | PERMIT rộng đứng trước DENY trong first-applicable | DENY khó hoặc không bao giờ được xét |
| Unreachable | Điều kiện A AND NOT A | Rule không bao giờ thỏa |
| Gap | Không bảo vệ bulk.export | Đường action phụ có thể mở quyền |
| Overbroad target | Rule PERMIT invoice.* | Vô tình mở approve/release |
| Missing actor identity | SoD chỉ so username đăng nhập | Không phát hiện cùng người dùng hai account |
| Scope mismatch | Rule chỉ kiểm project, grant cấp tenant | Không nhận diện giao nhau |

## 6. Phát hiện ở những thời điểm nào?

~~~mermaid
flowchart TD
    A["PAP: Thiết kế rule và role mapping"] --> B["Static analysis + policy tests"]
    B --> C{"Conflict nguy hiểm?"}
    C -->|"Có"| D["Chặn publish, review và sửa"]
    C -->|"Không"| E["Publish version đã phê duyệt"]
    E --> F["IAM: cấp role/group/ACL/delegation"]
    F --> G["Tính effective grants + SoD scope overlap"]
    G --> H{"Assignment hợp lệ?"}
    H -->|"Không"| I["DENY grant + audit"]
    H -->|"Có"| J["Commit + invalidate cache"]
    J --> K["PEP: request nghiệp vụ"]
    K --> L["PDP: quyền hành động và SoD workflow"]
    L --> M{"PERMIT hợp lệ?"}
    M -->|"Không"| N["Không thực thi"]
    M -->|"Có"| O["Commit state với consistency phù hợp"]
    O --> P["Audit và continuous detection"]
~~~

Tối thiểu cần các điểm kiểm tra:

1. **Design time:** khi tạo role/policy, kiểm tra toxic pairs, rule target và bao phủ action.
2. **Publish time:** trước khi phát hành policy mới, chạy test, so sánh tác động, approval và rollback plan.
3. **Assignment time:** khi cấp role, thêm group, tạo ACL hoặc delegation, xét **effective entitlements sau thay đổi**.
4. **Activation time:** nếu DSoD giới hạn role được kích hoạt trong session.
5. **Transaction time:** khi submit/approve/release, dùng actor history và object status hiện hành.
6. **Continuous monitoring:** quét lại vì thay policy/role hierarchy/group khiến quyền đã cấp trước đây nay mới trở thành toxic.

**Continuous detection không thay thế chặn tại runtime**: phát hiện sau khi thanh toán được phát hành có thể quá muộn.

## 7. Mô hình hóa conflict policy thành quy tắc có thể kiểm thử

Trước khi xây detector, cần chuyển yêu cầu nghiệp vụ thành **ràng buộc cụ thể**. Ví dụ:

~~~yaml
# Cú pháp minh họa, không phải DSL chính thức của một engine.
policyId: finance-sod-v4
scope:
  boundary: tenant
  resourceTypes: [vendor, payment]

staticConstraints:
  - id: no-create-and-bank-verify
    leftAction: vendor.create
    rightAction: vendor.bankAccount.verify
    overlap: intersecting-authorized-scope
    appliesTo: accountable-human

transactionConstraints:
  - id: maker-not-checker
    action: payment.approve
    actorMustDifferFrom: payment.preparedByHumanId
  - id: checker-not-releaser
    action: payment.release
    actorMustDifferFrom: payment.approvedByHumanId

onConflict: DENY
onUnknown: INDETERMINATE
audit: required
~~~

Cần định nghĩa rõ **policy ID/version, resource type, action chuẩn hóa, scope, principal equivalence, điều kiện ABAC, ngưỡng, rule combining, xử lý dữ liệu thiếu, ngoại lệ và quy trình phê duyệt**.

### 7.1. Toxic pair, toxic set và cardinality

~~~text
Toxic pair:
  vendor.create + vendor.bankAccount.verify

Toxic set:
  payment.prepare + payment.approve + payment.release
  không được cùng tập trung ở một người trong cùng scope.

Cardinality:
  yêu cầu tối thiểu hai accountable humans độc lập
  hoặc hai cấp phê duyệt khi giá trị vượt ngưỡng.
~~~

Một rule chỉ cấm **đủ ba quyền cùng lúc** khác rule cấm **mọi cặp quyền**. Chính sách phải nói rõ tập con nào bị cấm; không để detector tự suy.

### 7.2. ABAC condition có thể hoặc không thể cùng tồn tại

~~~text
Rule A: PERMIT payment.approve IF amount <= 10000
Rule B: PERMIT payment.release IF amount > 10000
~~~

Nếu cả hai dùng **cùng số tiền, cùng đơn vị, cùng trạng thái** của một request, hai condition này không cùng đúng. Nhưng **không tự chứng minh history-based SoD an toàn** nếu amount có thể đổi sau phê duyệt hoặc user áp dụng hai quyền cho những giao dịch khác nhau.

Khi độ giao nhau chưa chứng minh được vì thuộc tính động, PIP không sẵn sàng hoặc policy quá phức tạp, detector cần **INDETERMINATE/review**, không mặc định “không xung đột”.

## 8. Phát hiện SoD lúc cấp role hoặc grant

Trước khi cấp quyền, hệ thống cần đánh giá **effective entitlements sau thay đổi**:

~~~text
candidate entitlements =
  quyền hiệu lực hiện hành
  + quyền từ role/group/ACL/delegation đang được đề nghị
  - các quyền đã hết hiệu lực theo semantics được xác minh

evaluate:
  action pairs/sets bị cấm
  AND scope overlap
  AND cùng accountable principal
  AND các điều kiện có thể cùng áp dụng
~~~

Nếu dữ liệu cần để kết luận không đầy đủ, **không coi là CLEAR**.

### 8.1. Ví dụ TypeScript: static SoD detector

Ví dụ giả định IAM/PIP đã tính các **effective entitlements của cùng một người chịu trách nhiệm**, tổng hợp role, group, ACL, ReBAC và delegation. Scope đã được server xác minh, không có input do client tùy ý định nghĩa.

~~~typescript
type Action =
  | "vendor.create"
  | "vendor.bankAccount.verify"
  | "payment.prepare"
  | "payment.approve"
  | "payment.release";

type Scope =
  | { kind: "tenant"; tenantId: string }
  | { kind: "project"; tenantId: string; projectId: string };

type Entitlement = {
  action: Action;
  scope: Scope;
  source: "direct" | "group" | "acl" | "rebac" | "delegation";
  active: boolean;
  // Giá trị do policy analysis/PIP đưa ra, không do client tự khai.
  applicability: "possible" | "proven_disjoint" | "unknown";
};

type Conflict = {
  first: Action;
  second: Action;
  reason: "toxic_actions_with_overlapping_scope";
};

type Result =
  | { state: "CLEAR"; conflicts: [] }
  | { state: "CONFLICT"; conflicts: Conflict[] }
  | { state: "INDETERMINATE"; conflicts: [] };

const TOXIC_PAIRS: readonly (readonly [Action, Action])[] = [
  ["vendor.create", "vendor.bankAccount.verify"],
  ["payment.prepare", "payment.release"]
];

function isToxicPair(a: Action, b: Action): boolean {
  return TOXIC_PAIRS.some(([left, right]) =>
    (left === a && right === b) ||
    (left === b && right === a)
  );
}

function scopesOverlap(a: Scope, b: Scope): boolean {
  if (a.tenantId !== b.tenantId) return false;
  if (a.kind === "tenant" || b.kind === "tenant") return true;
  return a.projectId === b.projectId;
}

function detectStaticSoD(
  effective: readonly Entitlement[],
  snapshotComplete: boolean
): Result {
  if (!snapshotComplete) {
    return { state: "INDETERMINATE", conflicts: [] };
  }

  if (effective.some(e =>
    e.active && e.applicability === "unknown"
  )) {
    return { state: "INDETERMINATE", conflicts: [] };
  }

  const usable = effective.filter(e =>
    e.active && e.applicability === "possible"
  );

  const conflicts: Conflict[] = [];
  for (let i = 0; i < usable.length; i++) {
    for (let j = i + 1; j < usable.length; j++) {
      const a = usable[i], b = usable[j];
      if (isToxicPair(a.action, b.action)
          && scopesOverlap(a.scope, b.scope)) {
        conflicts.push({
          first: a.action,
          second: b.action,
          reason: "toxic_actions_with_overlapping_scope"
        });
      }
    }
  }

  return conflicts.length > 0
    ? { state: "CONFLICT", conflicts }
    : { state: "CLEAR", conflicts: [] };
}
~~~

Ví dụ dữ liệu đã được PIP xác minh:

~~~typescript
const finding = detectStaticSoD([
  {
    action: "vendor.create",
    scope: { kind: "tenant", tenantId: "north" },
    source: "direct", active: true, applicability: "possible"
  },
  {
    action: "vendor.bankAccount.verify",
    scope: { kind: "project", tenantId: "north", projectId: "alpha" },
    source: "group", active: true, applicability: "possible"
  }
], true);

// finding.state === "CONFLICT"
~~~

### 8.2. Giới hạn quan trọng của ví dụ

1. **Không lấy effective entitlement từ request.** Nguồn phải là IAM/PIP có thẩm quyền, bao gồm group lồng, role hierarchy, ACL, delegation và account status.
2. **Scope chỉ có tenant/project**, chưa có object, folder, resource inheritance, scope toàn tổ chức hoặc chia sẻ xuyên tenant.
3. Hàm **scopesOverlap** chỉ đúng khi project thuộc tenant đã xác minh; nhiều hệ thống cần truy vấn resource hierarchy thật.
4. **proven_disjoint** phải được chứng minh bằng semantics của condition; không suy từ việc điều kiện false trong một snapshot.
5. Khi applicability unknown, kết luận INDETERMINATE. Các hệ thống muốn báo conflict đã biết kèm uncertainty có thể dùng kiểu kết quả phong phú hơn.
6. Code chưa xử lý toxic set ba quyền, principal equivalence, exception, explicit DENY hoặc **dynamic SoD** tại workflow.
7. Detector không commit grant. **Hai request grant đồng thời** có thể cùng nhìn snapshot cũ rồi vượt rule; cần version/transaction hoặc lock trên tập quyền tương ứng.
8. Nếu policy áp dụng global, không dùng kết luận hai tenant khác nhau là disjoint; phải thay mô hình scope theo rule global.
9. CLEAR không có nghĩa user có quyền thực hiện action cụ thể: **authorization action** vẫn phải được PDP đánh giá riêng.
10. Nếu policy thay đổi, một grant cũ có thể trở thành toxic mới; phải chạy reconciliation trên effective entitlements.

### 8.3. Trường hợp cấp quyền gián tiếp

Khi admin thêm An vào group **finance-team**, group có quyền reviewer. Không đủ kiểm tra xem An có direct role reviewer hay không. Phải tính tập quyền **sau thay đổi group membership**, kiểm tra role hierarchy và các grants khác trước khi commit.

Khi hai thay đổi cấp quyền xảy ra đồng thời, cần đảm bảo snapshot/authorization epoch đủ nhất quán. Một lần preflight policy rồi ghi nhiều grants không có kiểm soát concurrency vẫn có thể tạo conflict.

## 9. Runtime SoD: không tự duyệt giao dịch của chính mình

Một workflow thanh toán có trạng thái:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> RELEASED
                      |
                      +-> REJECTED
~~~

Chính sách **maker–checker** minh họa yêu cầu người approve khác người prepare của cùng payment.

Để phê duyệt, server phải xác minh:

- Principal đang active và có **permission payment.approve** đúng tenant, project, amount và object.
- Payment thật có trạng thái **SUBMITTED**, chưa bị cancel hoặc chịu rào chắn khác.
- **Accountable human** của actor khác **preparedByHumanId** do server ghi ở bước chuẩn bị.
- Nếu một service xử lý thay user, actor service và effective principal/delegation đều được xác minh.
- Dữ liệu maker, trạng thái payment, policy và grant có độ mới đủ cho cam kết tại thời điểm commit.
- PEP **DENY** ngay cả khi user là admin nhưng chính sách SoD bắt buộc không có ngoại lệ được duyệt.

### 9.1. TypeScript: thực thi maker–checker ở server

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedActor = {
  principalId: string;
  accountableHumanId: string | null;
  activeTenantId: string;
  active: boolean;
  actorServiceId?: string;
  delegatedForPrincipalId?: string;
};

type Payment = {
  id: string;
  tenantId: string;
  projectId: string;
  preparedByHumanId: string;
  status: "DRAFT" | "SUBMITTED" | "APPROVED" | "RELEASED";
  amountMinorUnits: number;
  version: number;
};

interface PaymentTx {
  loadForUpdate(paymentId: string): Promise<Payment | null>;
  updateIfVersion(
    payment: Payment,
    nextStatus: "APPROVED",
    approvedByHumanId: string
  ): Promise<boolean>;
  appendOutbox(event: {
    paymentId: string;
    tenantId: string;
    actorPrincipalId: string;
    accountableHumanId: string;
    action: "payment.approve";
    outcome: "committed";
  }): Promise<void>;
}

interface PaymentServices {
  transaction<T>(operation: (tx: PaymentTx) => Promise<T>): Promise<T>;
  authorize(
    actor: VerifiedActor,
    action: "payment.approve",
    payment: Payment
  ): Promise<Decision>;
}

async function approvePayment(
  actor: VerifiedActor,
  paymentId: string,
  services: PaymentServices
): Promise<"committed" | "denied" | "conflict"> {
  if (!actor.active || actor.accountableHumanId === null) {
    return "denied";
  }

  return services.transaction(async tx => {
    const payment = await tx.loadForUpdate(paymentId);
    if (payment === null) return "denied";
    if (payment.status !== "SUBMITTED") return "conflict";
    if (payment.tenantId !== actor.activeTenantId) return "denied";

    if (payment.preparedByHumanId === actor.accountableHumanId) {
      return "denied"; // Cùng người chịu trách nhiệm, dù đổi account.
    }

    const decision = await services.authorize(
      actor, "payment.approve", payment
    );
    if (decision !== "PERMIT") return "denied";

    const updated = await tx.updateIfVersion(
      payment, "APPROVED", actor.accountableHumanId
    );
    if (!updated) return "conflict";

    await tx.appendOutbox({
      paymentId: payment.id,
      tenantId: payment.tenantId,
      actorPrincipalId: actor.principalId,
      accountableHumanId: actor.accountableHumanId,
      action: "payment.approve",
      outcome: "committed"
    });

    return "committed";
  });
}
~~~

**Đoạn code chỉ minh họa hợp đồng, không phải transaction adapter sản xuất.** Những điều kiện bắt buộc:

1. **VerifiedActor** phải do identity/session layer tạo từ dữ liệu tin cậy, không từ body/header. Không cho user tự khai accountableHumanId.
2. **preparedByHumanId** phải được ghi bởi server khi prepare, không cho caller sửa bằng JSON Patch hoặc update raw row.
3. **services.authorize** phải kiểm tra permission thật, group/ACL/ABAC, tenant, object, policy DENY và delegated scope; **SoD không thay thế role/grant**.
4. **PaymentTx** phải triển khai transaction/locking hoặc consistency bảo đảm kiểm tra trạng thái và cập nhật cùng scope; callback không có transaction thật sẽ có race.
5. **Transaction khóa payment không tự khóa grant ở hệ thống khác.** Nếu revoke permission phải có hiệu lực ngay tại commit, cần authorization epoch hoặc cơ chế phối hợp nhất quán tương ứng.
6. **Accountable human** có thể không phù hợp cho bot tự động; khi cho phép automation cần policy, approval và trách nhiệm riêng. Không tạo human giả để né SoD.
7. Audit commit nên nằm trong cùng transaction/outbox khi có thể; khi rollback, không được báo đã approved. DENY cũng cần event ở đường audit khác.
8. Amount, currency, risk, legal hold, approved limit và các nghĩa vụ nghiệp vụ cần được kiểm tra riêng ở đường commit.
9. **updateIfVersion** phải ràng buộc ID, tenant, expected status/version và trạng thái mới; không được chỉ sửa row theo ID client gửi.
10. Nếu có release phase, phải lưu người approve bền vững và so accountableHumanId khi release.
11. PERMIT phải ràng buộc đúng actor/action/resource/context; không tái dùng một quyết định cho payment khác.
12. Việc transaction gọi một PDP ngoài database có rủi ro timeout/khóa kéo dài; cần kiến trúc đảm bảo consistency thay vì đơn thuần đặt network call trong transaction.

### 9.2. Sai lầm: kiểm tra dữ liệu client tự khai

~~~typescript
// SAI: cả creatorUserId và approverUserId đều do client gửi.
if (body.creatorUserId !== body.approverUserId) {
  await database.approve(body.paymentId);
}
~~~

Client có thể thay hai ID hoặc trạng thái workflow đã khác ở database. Quy trình đúng:

~~~text
Authenticate actor
  -> Resolve payment ID và tenant thật
  -> Load trạng thái & creator history đáng tin
  -> Check accountable identity khác maker
  -> Evaluate permission payment.approve + ABAC/SoD
  -> Commit conditional transition + audit/outbox
  -> Return committed / denied / conflict
~~~

**UI ẩn nút Approve không có hiệu lực bảo vệ** nếu API vẫn chấp nhận request tự duyệt.

## 10. PostgreSQL: truy vấn ứng viên xung đột quyền tĩnh

Giả sử hệ thống có một bảng **effective_entitlements** được IAM/PIP tổng hợp từ direct role, group, ACL, ReBAC, ownership và delegation phù hợp:

~~~text
effective_entitlements(
  accountable_human_id,
  tenant_id,
  action,
  scope_kind,         -- tenant | project
  scope_id,
  source_kind,
  active,
  expires_at,
  snapshot_revision
)
~~~

Bảng này phải là kết quả **đã tính đủ các đường quyền liên quan**; query trả 0 row không chứng minh an toàn nếu snapshot chưa đầy đủ hoặc đã cũ.

Ví dụ tìm toxic pair **vendor.create** và **vendor.bankAccount.verify** trong cùng tenant và phạm vi giao nhau:

~~~sql
SELECT
    a.accountable_human_id,
    a.tenant_id,
    a.action AS first_action,
    b.action AS second_action,
    a.scope_kind AS first_scope_kind,
    a.scope_id AS first_scope_id,
    b.scope_kind AS second_scope_kind,
    b.scope_id AS second_scope_id,
    a.source_kind AS first_source,
    b.source_kind AS second_source,
    a.snapshot_revision
FROM effective_entitlements AS a
JOIN effective_entitlements AS b
  ON b.accountable_human_id = a.accountable_human_id
 AND b.tenant_id = a.tenant_id
 AND b.snapshot_revision = a.snapshot_revision
WHERE a.action = 'vendor.create'
  AND b.action = 'vendor.bankAccount.verify'
  AND a.active = TRUE
  AND b.active = TRUE
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND (b.expires_at IS NULL OR b.expires_at > CURRENT_TIMESTAMP)
  AND (
    a.scope_kind = 'tenant'
    OR b.scope_kind = 'tenant'
    OR (
      a.scope_kind = 'project'
      AND b.scope_kind = 'project'
      AND a.scope_id = b.scope_id
    )
  )
ORDER BY a.tenant_id, a.accountable_human_id;
~~~

**Kết quả là các ứng viên conflict**, chưa đủ kết luận vi phạm tuyệt đối.

- Accountable human ID phải được xác minh; người có hai account không được xem là hai người độc lập chỉ vì login khác.
- Scope kind chỉ có tenant/project; permission kế thừa qua workspace/folder/object cần thuật toán khác.
- Không xét explicit DENY, ABAC, role activation, exception hay global SoD.
- Một grant active vẫn có thể không áp dụng do condition động; detector phải xét khả năng điều kiện cùng tồn tại.
- Một snapshot thiếu role hierarchy hoặc grant qua group không được kết luận CLEAR.
- Clock/expiry phải nhất quán với dữ liệu nguồn.
- Không ghép dữ liệu từ hai snapshot revision không tương thích rồi suy quyền hiện tại.
- Việc chạy query ở runtime không thay thế policy evaluator/PEP.

### 10.1. Race lúc cấp hai quyền

~~~text
Tập quyền lúc đầu của An = {}.

Request A: gán requester, kiểm tra không thấy approver -> PASS.
Request B: gán approver, kiểm tra không thấy requester -> PASS.

Hai request cùng commit -> toxic pair xuất hiện.
~~~

Hai lần check trước transaction chưa bảo vệ được bất biến. Cần một điểm đồng bộ trên **principal và phạm vi quyền**, ví dụ lock/transaction, authz epoch hoặc service quản lý grant có serialization phù hợp. Khi group hierarchy hoặc grants nằm ở dịch vụ khác, chỉ khóa một row trong database IAM có thể chưa đủ.

**Cập nhật policy định nghĩa role cũng có thể tạo toxic pair** mà không có request cấp role mới; phải chạy lại detector khi role permissions/ABAC/graph thay đổi.

## 11. SQL: ràng buộc maker–checker sát lúc ghi

Giả sử bảng thanh toán có:

~~~text
payments(
  id, tenant_id, status,
  prepared_by_human_id, approved_by_human_id, version
)
~~~

Một câu update có điều kiện có thể tạo lớp bảo vệ bổ sung:

~~~sql
-- $1: payment_id
-- $2: tenant_id thật đã xác minh
-- $3: accountable_human_id từ identity/session server
-- $4: expected payment.version
-- PEP/PDP còn phải kiểm tra permission payment.approve
-- cùng các điều kiện nghiệp vụ/ABAC/SoD bổ sung.

UPDATE payments AS p
SET status = 'APPROVED',
    approved_by_human_id = $3,
    version = p.version + 1
WHERE p.id = $1
  AND p.tenant_id = $2
  AND p.status = 'SUBMITTED'
  AND p.version = $4
  AND p.prepared_by_human_id <> $3
RETURNING p.id, p.tenant_id, p.version;
~~~

Câu SQL giúp ngăn **cùng accountableHumanId** duyệt payment do chính mình chuẩn bị, với điều kiện $3 là định danh đáng tin và prepared_by đã được server ghi đúng. Nó **không tự xác nhận người duyệt có permission** hoặc MFA, scope, limit, legal hold và rule chống delegation abuse.

Kiểm tra số row RETURNING đúng một, commit/outbox/audit trong transaction thích hợp, và không báo succeeded nếu update không diễn ra.

### 11.1. Nhiều người phê duyệt

Nếu yêu cầu tối thiểu hai approvers độc lập:

~~~text
approval_records(
  payment_id,
  approver_accountable_human_id,
  approved_at,
  approval_level,
  policy_version
)
~~~

Kiểm tra **COUNT(DISTINCT approver_accountable_human_id)** trên các approval đủ điều kiện và đúng cấp, không COUNT(*) thuần túy. Cũng phải ngăn người vừa approve cấp một tự approve cấp hai khi policy cấm, và xử lý concurrency khi release xảy ra cùng lúc.

### 11.2. Lịch sử actor không được tự ghi bởi client

Một request:

~~~json
{
  "preparedByHumanId": "someone-else",
  "approvedByHumanId": "current-human",
  "status": "APPROVED"
}
~~~

không thể được áp dụng qua PATCH có mass assignment. Các thuộc tính lịch sử maker/checker/releaser phải do **server ghi theo transition có phân quyền**. Nếu sửa dữ liệu lịch sử do lỗi, cần workflow correction có approval và audit riêng.

## 12. Kiểm tra xung đột trước khi publish policy

Một policy update có thể làm grants cũ trở thành tổ hợp toxic mà **không cần request cấp role mới**:

~~~text
Role finance_viewer trước thay đổi:
  invoice.read

Role finance_viewer sau thay đổi:
  invoice.read
  payment.release

User An vốn có finance_viewer và payment.prepare.
=> Toxic pair có thể phát sinh sau khi đổi role definition.
~~~

Vì vậy, phát hiện conflict chỉ ở API **grant role** là chưa đủ. PAP phải kiểm tra tác động của **policy definition, role hierarchy, group grants và inheritance** trước khi phát hành.

### 12.1. Pipeline phân tích

~~~mermaid
flowchart TD
    A["Đề xuất policy / role update"] --> B["Schema, type và permission validation"]
    B --> C["Normalize target, action, scope, effect"]
    C --> D["Kiểm tra overlap, contradiction, shadowing"]
    D --> E["Tính effective grants sau thay đổi"]
    E --> F["Toxic sets + transaction SoD + ABAC tests"]
    F --> G{"Có finding nghiêm trọng?"}
    G -->|"Có"| H["Block publish / review và sửa"]
    G -->|"Không"| I["Approval, version, staged rollout"]
    I --> J["Audit, decision diff, giám sát regressions"]
~~~

| Nhóm kiểm tra | Ví dụ |
| --- | --- |
| **Schema** | Action chưa khai báo, scope kind sai |
| **Rule overlap** | Hai rule áp dụng cùng principal/action/resource/context |
| **Contradictory effects** | Một rule PERMIT, rule khác DENY cùng request |
| **Shadowing** | First-applicable PERMIT rộng che DENY nhạy cảm |
| **Unreachable rule** | Condition A AND NOT A |
| **SSoD** | Role update thêm release cho user đã có prepare |
| **DSoD regression** | Creator có thể tự approve qua worker |
| **Policy gap** | Endpoint batch hoặc GraphQL bypass approval |
| **ABAC satisfiability** | Hai condition có thể cùng đúng không |
| **Tenant/scope** | Role cấp tenant bị coi nhầm chỉ cấp project |
| **Obligation** | Một nhánh PERMIT không còn MFA/audit bắt buộc |
| **Privilege creep** | Số principals được PERMIT tăng bất ngờ |

### 12.2. Các kỹ thuật phân tích

- **Linting và schema/type checks:** phát hiện enum, wildcard, target và cấu trúc không hợp lệ.
- **Test matrix:** chạy các principal, object, action, tenant, thời điểm và trạng thái workflow tiêu biểu.
- **Policy diff testing:** so decisions và effective entitlements trước/sau thay đổi.
- **Symbolic/SAT/SMT analysis:** kiểm tra khả năng cùng thỏa những condition đã mô hình hóa; không tuyên bố chứng minh vượt ngoài semantics/nguồn dữ liệu đưa vào.
- **Graph/entitlement analysis:** role hierarchy, group lồng, ACL, ownership, relation, delegation.
- **Shadow evaluation:** policy mới được mô phỏng nhưng chưa dùng để cấp quyền, giúp quan sát khác biệt.
- **Staged rollout:** triển khai theo phạm vi với phê duyệt và rollback.

**Test PASS không chứng minh mọi trạng thái an toàn.** Kết quả UNSAT từ solver chỉ đáng tin trong phạm vi mô hình, kiểu dữ liệu và giả định đã nhập. Quy tắc động không mô hình hóa có thể vẫn tạo conflict trong thực tế.

### 12.3. Mức rủi ro finding

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| **Critical** | Maker tự approve/release payment, global admin bị mở vô ý | Block rollout, điều tra |
| **High** | Toxic pair rõ scope giao nhau và điều kiện khả thi | Block/exception approval nghiêm ngặt |
| **Medium** | PERMIT/DENY overlap có combining rõ nhưng ý định mơ hồ | Review và negative tests |
| **Low** | Rule unreachable chưa tạo bypass | Dọn dẹp sau review |
| **Unknown** | Snapshot incomplete, PIP lỗi, solver inconclusive | Không đánh dấu safe; review/fail closed |

Đây là cách phân loại **minh họa theo rủi ro**, không phải phân cấp chung cho mọi ngành.

## 13. Policy exception và break-glass không phải cửa hậu

Khi tổ chức thiếu nhân sự, đôi lúc cần ngoại lệ được kiểm soát. **Không nên tắt SoD cho toàn tenant** chỉ vì một trường hợp khẩn cấp.

~~~yaml
# Cấu hình minh họa, không phải DSL tiêu chuẩn.
exceptionId: sod-exception-17
constraint: maker-not-checker
tenantId: north
resourceId: payment-81
reason: emergency-settlement
requestedBy: human-17
approvedBy: human-42
validUntil: "2026-11-28T16:00:00Z"
maxUses: 1
requiresMfa: true
audit: mandatory
postReview: mandatory
~~~

Một exception phải có nguồn phát hành và toàn vẹn đáng tin, approval bởi người đủ quyền, đúng actor/action/resource/tenant, chưa hết hạn/revoke và hạn mức sử dụng. Nếu maxUses=1, **consume exception phải nguyên tử** để hai request đồng thời không cùng dùng.

**Người hưởng lợi không được tự approve ngoại lệ của chính mình nếu policy cấm.** Break-glass là đường quyền đặc biệt được định nghĩa riêng, có giới hạn và kiểm toán, không phải vai trò admin mặc định thắng SoD.

### 13.1. Các trạng thái ngoại lệ

- **Requested:** mới đề nghị, chưa có hiệu lực.
- **Approved:** đã duyệt, vẫn cần kiểm tra scope/time.
- **Valid for request:** đối chiếu action/resource/actor và context hiện tại.
- **Expired/revoked:** không được dùng.
- **Unknown:** PIP không thể xác minh, không được tự coi approved.
- **Consumed:** quota đã hết; không tái sử dụng.
- **Post-review pending:** cần đánh giá sau sự kiện khẩn.

## 14. PEP, PDP, PIP và PAP trong SoD

~~~mermaid
sequenceDiagram
    participant U as User / Service Actor
    participant E as Business API / PEP
    participant D as PDP
    participant P as PIP: IAM + Workflow
    participant B as Transaction DB
    participant A as Audit

    U->>E: POST /payments/pay-81/approve
    E->>E: Verify actor/session/identity
    E->>P: Resolve payment, tenant, creator, version
    P-->>E: Trusted object metadata
    E->>D: principal/action/resource/context
    D->>P: Effective grants, SoD rule, exceptions
    P-->>D: Grant history + workflow actors
    D-->>E: PERMIT / DENY / INDETERMINATE
    alt PERMIT hợp lệ
        E->>B: Conditional transition trong transaction
        B-->>E: committed / conflict
    else không có PERMIT
        E->>E: Không thực thi mutation
    end
    E->>A: decision + enforcement + execution outcome
    E-->>U: Kết quả HTTP theo hợp đồng
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| **PEP** | Thực thi quyết định ở server và nghĩa vụ kiểm toán/approval |
| **PDP** | Kết hợp grants, SoD, ABAC, DENY và policy combining |
| **PIP** | Effective grants, object tenant, creator/checker/releaser, accountable actors, exception |
| **PAP** | Quản lý toxic sets, role mappings, exception approval, publish/version |
| **Transaction store** | Giữ lịch sử giao dịch và state transition có bảo đảm nhất quán |
| **Audit/outbox** | Phân biệt authorization, commit và propagation |

Không tin các field như **approvedByUserId**, **samePerson=false**, **role=admin**, **tenantId**, **policyConflict=false** do client gửi.

### 14.1. False, missing và INDETERMINATE

- **Confirmed conflict:** maker và checker là cùng accountableHumanId.
- **No grant:** không có permission approve dù người duyệt khác maker.
- **Unknown identity:** không xác minh được hai account có cùng người không.
- **Unknown history:** không tải được creator/approver record.
- **Incomplete entitlement snapshot:** không thể xác định SoD assignment.
- **PIP/PDP timeout:** không thể kết luận an toàn.
- **Exception unavailable:** không chứng minh được ngoại lệ đã được phê duyệt.

Với thao tác được bảo vệ, **không có PERMIT đáng tin thì fail closed**; chọn 403/404/503 theo API contract và audit reason code. Không được catch lỗi rồi mặc định cho phép.

**MFA không tạo người duyệt độc lập**: cùng một người dùng hai account đều có MFA vẫn có thể vi phạm SoD.

## 15. SoD theo tenant, project, object và delegation

SoD có thể ràng buộc:

- **Tenant:** cấm toxic pair trong cùng tenant.
- **Organization/global:** cấm trên nhiều tenant khi chính sách toàn tập đoàn yêu cầu.
- **Project/workspace:** cấm chỉ khi resource scopes giao nhau.
- **Object:** một user không được duyệt chính hóa đơn đã tạo.
- **Workflow instance:** reviewer và releaser cần khác nhau trong cùng giao dịch.
- **Batch:** mỗi item phải có actor history và permission riêng.
- **Delegated operation:** service thay user phải có effective principal và scope đáng tin.

Ví dụ:

~~~text
An requester @ north/project-A.
An approver @ north/project-B.
  -> Có thể không conflict nếu SoD chỉ áp dụng cùng project.

An requester @ north toàn tenant.
An approver @ north/project-B.
  -> Scope giao nhau và phải kiểm tra conflict.
~~~

Nếu có **global SoD**, hai role ở hai tenant khác nhau vẫn có thể xung đột. Không gán nghĩa “hai tenant luôn độc lập” khi policy nói khác.

### 15.1. SoD là điều kiện bổ sung, không thay object permission

Một user không có grant **payment.approve** trên payment ở tenant south vẫn phải bị chặn **dù không trùng maker**.

~~~text
principal active
AND đúng permission payment.approve của resource thật
AND đúng tenant/project/ACL scope
AND trạng thái payment cho phép approve
AND actor khác maker theo SoD
AND ABAC + DENY + approval obligations thỏa
~~~

Không được dùng **SoD check = pass** làm bằng chứng duy nhất để PERMIT.

## 16. Thay đổi quyền sau quyết định: cache, thu hồi và TOCTOU

Quyết định SoD có thể đúng tại **t0** nhưng không còn phù hợp tại **t1**. User có hai grants ở hai project tách biệt; sau khi một payment chuyển project, hai scope có thể giao nhau. Hoặc một role hierarchy mới bổ sung permission reviewer cho nhóm mà user đã là thành viên.

### 16.1. Những thay đổi cần tái đánh giá conflict

| Thay đổi | Nguy cơ |
| --- | --- |
| Role/grant mới | Tạo toxic pair |
| Role definition mới | Biến grants cũ thành tổ hợp bị cấm |
| Group membership thay đổi | Quyền gián tiếp mở rộng |
| Nested group/role hierarchy đổi | Conflict qua nhiều cấp |
| Resource chuyển project/tenant | Hai scope trước đó độc lập nay giao nhau |
| Owner/ReBAC relation thay đổi | Thêm đường cấp approve/release |
| Delegation được tạo | Maker nhận quyền checker thay người khác |
| Xóa explicit DENY | Đường PERMIT cũ được kích hoạt |
| Exception hết hạn/revoked | Lối khẩn cấp không còn hợp lệ |
| Payment amount/classification đổi | Điều kiện ABAC/approval threshold thay đổi |
| Policy SoD được cập nhật | Một tổ hợp vốn hợp lệ có thể bị cấm |
| Actor history được sửa | Kết luận maker–checker có thể thay đổi |

### 16.2. Cache không được chỉ theo action hay resource

Sai:

~~~text
cache["payment.approve"] = PERMIT
cache["pay-81"] = "not_conflicted"
~~~

Một kết quả cache cần gắn đúng principal/effective actor, tenant, action, resource, workflow history, policy version và những thuộc tính context ảnh hưởng tới quyết định.

~~~text
principalId, accountableHumanId, effectivePrincipalId,
actorServiceId, delegationScope, action,
resourceId, resourceTenantId, workflowVersion,
historyRevision, authzEpoch, policyVersion,
groupMembershipRevision, relevantABACContext
~~~

Đây là các nhóm dữ liệu cần suy xét, không phải key duy nhất cho mọi hệ thống. **Key đúng vẫn cần invalidation/TTL/revalidation**. Đặc biệt với approve, release, policy.publish hoặc privilege.grant, một PERMIT cũ sau revoke là rủi ro cao.

### 16.3. TOCTOU khi cấp hai quyền

~~~text
t0  An chưa có requester lẫn approver.
t1  Grant requester check thấy CLEAR.
t2  Grant approver check thấy CLEAR.
t3  Hai transaction đều commit.
t4  An có toxic combination.
~~~

Cần đồng bộ **check + commit** trên tập quyền có cùng ràng buộc, bằng transaction/lock/authorization epoch hoặc grant service có cơ chế serialization phù hợp. Khóa một row IAM **không đủ** nếu group/delegation/role hierarchy đổi ở hệ thống khác mà không phối hợp.

### 16.4. TOCTOU khi duyệt

~~~text
t0 payment.status = SUBMITTED.
t1 An và Bình cùng đọc bản ghi SUBMITTED.
t2 Cả hai khác maker và đều có permission.
t3 Nếu UPDATE không conditional/version, cả hai có thể ghi approval.
~~~

Đường ghi cần version/lock, bảo vệ cardinality approval và lịch sử actor ở điểm commit. Gọi PDP lần thứ hai **không tự loại bỏ race** nếu trạng thái vẫn đổi giữa kiểm tra cuối và commit.

Một access token đã ký hợp lệ có thể mang role cũ. Token validity **không chứng minh permission hiện hành** khi role bị thu hồi; với action nhạy cảm phải có chiến lược authz epoch, PDP online hoặc token invalidation.

## 17. Đường thực thi ngoài UI cũng phải có SoD

### 17.1. Batch và background jobs

~~~http
POST /api/payments/approve-batch HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{"paymentIds":["pay-81","pay-82","pay-83"]}
~~~

Cần kiểm tra permission **payment.approve**, tenant, maker history, status và SoD **trên từng payment**. API phải định nghĩa batch atomic hay partial và không silently approve item bị DENY.

Một worker chạy bằng service principal quyền rộng không được tự thay thế quyền của user đã yêu cầu job. Với delegated workflow, cần biết actor, effective principal, action/resource scope, thời hạn và khả năng revoke. Khi job chạy sau nhiều giờ, policy phải nói rõ kiểm tra quyền tại thời điểm thực thi hay dùng delegation đã chốt.

### 17.2. Policy administration cũng cần SoD

Một chu trình PAP có thể gồm:

~~~text
policy.author
policy.review
policy.publish
policy.exception.grant
~~~

Người soạn rule nhạy cảm không tự duyệt/publish rule do mình viết nếu policy yêu cầu four-eyes. Người có quyền exception.grant không mặc nhiên được tự cấp ngoại lệ nhằm tránh kiểm tra SoD của chính mình.

**SoD bảo vệ PAP phải được cưỡng chế trên API phát hành policy**, không chỉ được kiểm tra sau khi policy đã triển khai.

### 17.3. Các đường bypass thường gặp

- REST approve, GraphQL mutation, bulk approve hoặc API phiên bản cũ.
- CLI nội bộ, backoffice, webhook và maintenance script.
- Worker, scheduler, retry queue, import từ hệ thống khác.
- Truy cập database với tài khoản đặc quyền vượt service layer.
- API PATCH cho phép sửa approvedBy, preparedBy, status hoặc approvalHistory.
- Feature flag cho phép bỏ SoD để “khắc phục lỗi tạm thời”.
- Session thay đổi account hoặc delegated principal để tự duyệt.

Nếu **payment.update** cho phép client set status=APPROVED, thì một guard riêng ở endpoint **payment.approve** chưa đủ. Phải có property-level authorization và workflow transition được bảo vệ, kể cả JSON Patch, nested update và import.

### 17.4. Multi-tenant và object-level vẫn bắt buộc

Một user không có permission **payment.approve** ở tenant south vẫn phải DENY ngay cả khi họ khác maker.

~~~text
PERMIT payment.approve ONLY WHEN
  principal active
  AND action grant đúng tenant/object
  AND payment trạng thái hợp lệ
  AND accountable actor khác maker
  AND ABAC và mandatory DENY không chặn
  AND obligations được thực thi
~~~

**SoD là điều kiện bổ sung**, không phải chứng cứ thay cho RBAC/ACL/ReBAC và tenant isolation.

## 18. Audit, giải thích conflict và giám sát

Một detector tốt không chỉ trả **conflicted=true**. Khi phát hiện, cần giải thích **rule nào bị vi phạm, những quyền nào tạo conflict, scope nào giao nhau và dữ liệu nào đã được dùng**.

### 18.1. Audit cho hành động bị chặn

~~~json
{
  "eventId": "sod-audit-937",
  "requestId": "req-752",
  "actorPrincipalId": "usr-an-secondary",
  "accountableHumanReference": "human-17",
  "action": "payment.approve",
  "resourceId": "pay-81",
  "resourceTenantId": "north",
  "policyId": "finance-sod-v4",
  "policyVersion": "v4",
  "constraintId": "maker-not-checker",
  "authorizationDecision": "DENY",
  "reason": "same_accountable_human_as_maker",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Đối với **SSoD assignment conflict**, audit còn nên ghi permission sources (direct/group/ACL/delegation), scope ID, grant/proposed change reference và entitlement snapshot revision. Không ghi dữ liệu nhạy cảm không cần thiết như nội dung invoice, số tài khoản ngân hàng, access token hoặc hồ sơ nhân sự.

**Accountable human reference** cũng là dữ liệu cần bảo vệ theo quyền riêng tư. Dùng ID hoặc dạng pseudonymous phù hợp, phân vùng tenant và kiểm soát người đọc audit.

### 18.2. Quyết định quyền không giống kết quả thực thi

~~~text
Authorization: DENY
PEP enforcement: blocked
Business execution: not_started
~~~

khác với:

~~~text
Authorization: PERMIT
PEP enforcement: allowed
Business execution: transaction_conflict / rolled_back / committed
~~~

Một kết quả PERMIT từ PDP **không có nghĩa** payment đã approved. Ngược lại, sự kiện **DENY nhưng execution committed** là dấu hiệu nghiêm trọng cần điều tra PEP bypass, transaction không kiểm tra đúng hoặc audit không chính xác.

### 18.3. Metrics và cảnh báo

| Metric | Ý nghĩa |
| --- | --- |
| **sod_static_conflicts_total** | Số toxic assignments tìm thấy |
| **sod_runtime_denials_total** | Action bị chặn tại workflow |
| **sod_indeterminate_total** | Thiếu dữ liệu hoặc PDP/PIP lỗi |
| **sod_policy_publish_block_total** | Policy change bị chặn do conflict |
| **sod_exception_approvals_total** | Ngoại lệ được phê duyệt |
| **sod_exception_uses_total** | Các lần dùng ngoại lệ, cần đối chiếu quota |
| **sod_stale_entitlement_total** | Snapshot quyền đã cũ/không nhất quán |
| **sod_identity_mapping_errors_total** | Không xác minh được accountable actor |
| **sod_enforcement_mismatch_total** | DENY nhưng side effect vẫn xảy ra |
| **sod_grant_conflicts_total** | Race/conflict khi cấp quyền |
| **sod_policy_diff_unexpected_total** | PERMIT mới không dự kiến sau cập nhật policy |
| **sod_workflow_reopened_total** | Reset/reopen có thể tạo đường duyệt lại |

Không đưa resourceId/userId/raw tài chính thành nhãn metric có cardinality lớn; lưu chi tiết trong hệ thống audit có bảo vệ.

Cảnh báo không tự chứng minh gian lận: toxic assignment có thể do migration, role mới hoặc ngoại lệ hợp lệ. Cần đối chiếu policy version, actor identity, effective grant, tenant, resource và kết quả thực thi.

### 18.4. Ứng phó khi đã tồn tại conflict

1. Xác minh thực sự có scope overlap và effective permission đủ điều kiện, không chỉ hai tên role.
2. Phân loại rủi ro, action nhạy cảm và giao dịch có thể bị ảnh hưởng.
3. Chặn sử dụng conflict tại PEP khi policy yêu cầu; không chỉ đưa finding lên dashboard.
4. Điều chỉnh/thu hồi grant ở đúng nguồn, xét đường grant khác còn hiệu lực.
5. Kiểm tra workflow history và các transaction đã commit trước khi phát hiện.
6. Invalidate/revalidate cache, session, delegation và entitlement snapshot.
7. Ghi approval, thay đổi, kết quả khắc phục và hậu kiểm.

Không xóa lịch sử approve hoặc tự xóa mọi role nếu điều đó làm mất bằng chứng hoặc phá quy trình đang diễn ra.

## 19. Ma trận kiểm thử policy conflict detection

Thiết lập:

- Tenant **north** và **south**; project **alpha** và **beta** thuộc north.
- User An có requester ở north/alpha, user Bình có approver ở north/alpha.
- Một group **finance** có quyền approver tại north và có nhóm con.
- User Chi có vai trò creator nhà cung cấp.
- Payment **pay-81** do An chuẩn bị, payment **pay-82** do Bình chuẩn bị.
- Có client REST, GraphQL mutation, batch API, background worker, policy management API và audit.
- Chính sách SSoD cấm một người cùng **vendor.create + vendor.bankAccount.verify** trên scope giao nhau; DSoD cấm tự approve payment đã chuẩn bị.

| Test | Kết quả mong đợi |
| --- | --- |
| An có requester ở alpha, không có approver | Không có toxic pair static từ hai action này |
| An xin thêm approver trên cùng scope bị cấm bởi SSoD riêng | DENY grant nếu policy cấm cặp đó |
| An có requester alpha, approver beta với scope độc lập | Có thể CLEAR nếu policy chỉ cấm overlap |
| An requester ở toàn tenant north, approver alpha | Scope giao nhau, detector phát hiện |
| An requester ở north, approver south | Theo scope của policy; không tự coi global conflict là CLEAR |
| Group finance cấp approver cho An gián tiếp | Detector tính effective entitlement |
| Nested group cấp thêm quyền release | Detector duyệt đủ cấp đã định |
| Role hierarchy bổ sung permission approver | Chạy lại detector dù không gán role mới |
| ACL object cho phép An approve pay-81 | Phải xét cùng object và các quyền khác |
| Owner relation gián tiếp tạo action approve | Không bỏ qua ReBAC |
| Delegation từ manager cho An quyền approve | Xét effective principal và scope delegation |
| Client tự gửi role=approver nhưng không có grant | Không tạo PERMIT |
| Hai tài khoản của An cùng approve/prepare | So stable accountableHumanId, không so username |
| User An có MFA trên hai account | MFA không làm hai người độc lập |
| An tạo pay-81 rồi tự approve | DENY tại server |
| Bình approve pay-81, đủ role và trạng thái | Có thể PERMIT nếu còn các điều kiện khác |
| An approve pay-82 do Bình tạo nhưng thiếu grant | DENY dù maker khác |
| User có approver north cố approve payment south | DENY theo tenant thật |
| Client giả payment.tenantId trong body | Không làm đổi tenant từ DB |
| Client sửa preparedByHumanId qua PATCH | Không được phép sửa audit/workflow history |
| API GraphQL alias/mutation cập nhật APPROVED trực tiếp | Server vẫn chặn nếu trái SoD |
| PUT/JSON Patch ghi approvalStatus/approvedBy | Field whitelist/workflow policy ngăn bypass |
| Batch gồm pay-81, pay-82 | Kiểm quyền/SoD từng item |
| Worker có service role rộng nhưng user mất quyền | Không tự vượt delegated scope |
| Scheduled job chạy sau revoke role | Kiểm tra theo policy execution-time/fixed delegation |
| Grant requester và approver đồng thời | Transaction/version ngăn toxic pair cuối cùng |
| Hai người cùng approve một payment đồng thời | Bảo vệ state/version/cardinality ở commit |
| Payment status bị đổi sau đọc nhưng trước commit | Không commit theo state cũ |
| User đang có toxic roles khi policy mới được publish | Pre-publish analysis phát hiện |
| Rule PERMIT rộng che DENY với first-applicable | Finding về shadowing/precedence |
| PERMIT và DENY cùng match với deny-overrides | Decision DENY theo semantics |
| Chỉ có PERMIT create và PERMIT approve, không có DENY | SoD constraint vẫn chặn tự duyệt |
| ABAC condition đã biết không thể cùng đúng | Phân tích kết luận chỉ trong phạm vi mô hình |
| ABAC condition thiếu/không rõ | Không coi là CLEAR nếu cần bằng chứng |
| PIP group membership timeout | INDETERMINATE/fail closed |
| Graph entitlement snapshot không đầy đủ | Không báo no-conflicts sai |
| PDP timeout tại approval endpoint | Không commit payment |
| Exception mới Requested chưa Approved | Không được PERMIT |
| Exception Approved nhưng sai tenant/payment | Không có hiệu lực |
| Exception hết hạn hoặc revoked | Không PERMIT |
| Exception maxUses=1 bị gọi đồng thời hai lần | Chỉ một consumption thành công nếu policy áp dụng |
| Người bị SoD chặn tự duyệt exception | DENY |
| Break-glass thiếu reason/audit bắt buộc | DENY theo policy |
| Service principal giả delegatedForPrincipalId | Không được tin input client |
| Approval history user A được dùng cho payment B | Không dùng sai resource binding |
| Grant/role của user vừa bị revoke nhưng token còn hạn | Không dùng quyền cũ ngoài SLA |
| Cache PERMIT cho An được dùng bởi Bình | Không tái sử dụng cross-principal |
| Cache decision ở tenant north dùng tại south | Không tái sử dụng cross-tenant |
| Cache SoD của pay-81 dùng tại pay-82 | Không tái sử dụng cross-resource |
| Audit DENY nhưng DB vẫn APPROVED | Test phát hiện PEP/enforcement mismatch |
| Audit báo committed khi transaction rollback | Test phát hiện outcome sai |
| User không được xem payment nhưng error tiết lộ maker | Tránh lộ metadata ngoài quyền |
| Policy role mapping đổi gây privilege creep | Diff test + phê duyệt bắt buộc |

**Thực hiện negative tests trên API/PEP và database thật**, không chỉ trên detector đơn lẻ hoặc giao diện. Kiểm tra cả response, trạng thái giao dịch, audit/outbox, token/cache và quyền qua đường phụ.

### 19.1. Bất biến maker–checker

~~~text
For each payment P in APPROVED or RELEASED:
  P.preparedByHumanId is verified;
  P.approvedByHumanId is verified;
  P.preparedByHumanId != P.approvedByHumanId;

If RELEASED requires independent releaser:
  P.releasedByHumanId is verified;
  P.releasedByHumanId != P.preparedByHumanId;
  P.releasedByHumanId != P.approvedByHumanId;
~~~

Nếu có chính sách exception, bất biến cần diễn đạt kèm **exception evidence** đã được phê duyệt và tiêu thụ đúng, không chỉ bỏ điều kiện so sánh.

### 19.2. Test property-based và policy evolution

Có thể sinh test với tổ hợp grants, group lồng, scope tenant/project, từ hai đến ba principal, trạng thái payment và các điểm chuyển workflow. Thêm role/permission mới phải mặc định **không bỏ SoD** nếu chưa có rule/approval rõ.

Một kiểm thử đặc biệt hữu ích là **đảo actor**: nếu cùng một người xuất hiện dưới hai principalId khác nhau nhưng accountable identity trùng, yêu cầu maker–checker vẫn bị chặn.

## 20. Bài tập tình huống: phát hành thanh toán khi quyền được cấp gián tiếp

**Bối cảnh:** SaaS quản trị tài chính có hai tenant **atlas** và **nova**.

- An là **payment_requester** ở atlas/project-A và tạo payment **PAY-A**.
- Bình là **payment_approver** ở atlas/project-A.
- Chi là **vendor_creator** ở atlas, đồng thời thuộc group finance; group finance mới được gán quyền **vendor.bankAccount.verify** ở toàn tenant atlas.
- Dũng là admin ở atlas/project-B, không có permission approve ở project-A.
- An sở hữu thêm tài khoản thứ hai An-admin, được gán quyền approver qua role hierarchy.
- PAY-A là payment lớn, cần maker khác checker và release bởi người thứ ba.
- Role finance_viewer sắp được sửa để thêm payment.release.
- Một người quản trị cố publish policy mà chỉ chạy test trên direct role bindings.
- API REST approve có guard, nhưng batch endpoint và workflow worker dùng service principal có quyền rộng.
- Một exception khẩn cấp do An tự yêu cầu, chưa được phê duyệt.
- PIP đôi lúc timeout; cached PERMIT của token cũ còn tồn tại.
- PAY-B thuộc tenant nova nhưng client gửi tenantId=atlas trong request.

**Câu hỏi:**

1. Group finance tạo conflict nào cho Chi? Vì sao detector chỉ xét direct roles sẽ bỏ sót?
2. An có thể dùng An-admin để tự approve PAY-A không? Cần so định danh nào?
3. Bình có thể approve PAY-A nếu mọi grant và điều kiện khác thỏa không?
4. Dũng là admin project-B có mặc nhiên được approve PAY-A không?
5. Vì sao quyền approver ở project-A không áp dụng sang PAY-B thuộc nova?
6. Nếu An sửa trường preparedBy trong JSON trước khi approve, server phải xử lý ra sao?
7. Thay role finance_viewer bằng payment.release có thể gây conflict gì với người đã có requester/approver?
8. Vì sao policy combining deny-overrides không tự chặn người có hai PERMIT create/approve?
9. Exception của An ở trạng thái Requested có mở quyền không? Ai nên phê duyệt?
10. Nếu PIP timeout khi xác minh membership, PEP phải làm gì?
11. Nếu hai grant xung đột được cấp đồng thời, tại sao pre-check ở application chưa đủ?
12. Worker service principal có thể approve thay An sau khi quyền An bị revoke không?
13. PAY-A cần người thứ ba release: cần lưu những identity nào trong lịch sử?
14. Cache PERMIT của PAY-A có thể dùng cho PAY-B hoặc user khác không?
15. Audit nào chứng minh action đã bị SoD chặn hay thật sự commit?
16. Những test integration quan trọng nhất đối với batch, worker và policy publish là gì?

**Gợi ý lời giải:**

1. Chi có **vendor.create** trực tiếp và **vendor.bankAccount.verify** gián tiếp từ group finance, với scope có thể giao nhau ở atlas. Detector phải tính effective grants.
2. **Không** nếu An-admin và An cùng một accountable human; login khác không tạo người phê duyệt độc lập.
3. **Có thể PERMIT** nếu Bình có permission approve trên PAY-A, thuộc đúng tenant/scope, payment đúng trạng thái và đáp ứng điều kiện khác.
4. **Không.** Admin scope project-B không tự bao phủ project-A.
5. Tenant và object thật lấy từ server/PIP, không từ header/body. Không có grant ở nova thì DENY.
6. Không cho client tự sửa maker history. Chỉ workflow server đã được phân quyền mới ghi trường đó.
7. Những user đã có payment.prepare hoặc permission liên quan có thể có toxic pairs mới; pre-publish analysis phải xét grants hiện hành và role hierarchy.
8. Hai rule PERMIT riêng không xung đột hiệu lực trong cùng request; cần constraint SoD riêng tại assignment/workflow.
9. **Không**. Exception phải được người có thẩm quyền độc lập duyệt theo policy, đúng scope/time và có audit.
10. **INDETERMINATE/fail closed**, không fallback sang cached allow thiếu độ mới hoặc role từ client.
11. Hai check có thể cùng đọc snapshot cũ; commit cần synchronization/version trên tập quyền có ràng buộc.
12. Không mặc định. Cần reauthorize effective user lúc thực thi hoặc delegated authorization hợp lệ có scope/expiry/revocation.
13. Maker, checker, releaser **accountable human IDs** và actor service/delegation riêng khi cần.
14. Không. Decision phải ràng buộc principal/action/resource/tenant/context và các revision liên quan.
15. Audit cần policy/constraint, principal, tenant/resource thật, decision, enforcement và execution outcome; committed phải tương ứng transaction thật.
16. Thử batch từng item, service identity, revoke, concurrency, false/unknown, policy diff, client field spoof và đường GraphQL/worker khác.

## 21. Checklist triển khai Policy conflict detection

- [ ] Định nghĩa tường minh decision conflict, SSoD, DSoD và history-based SoD.
- [ ] Có toxic pairs/sets, cardinality, tenant/project/object scope và điều kiện áp dụng.
- [ ] Phân biệt least privilege với phân tách trách nhiệm của cùng một người.
- [ ] Tính **effective grants** từ role trực tiếp, group, ACL, ReBAC, owner và delegation.
- [ ] Nhận dạng accountable principal đáng tin, không so username đơn thuần.
- [ ] Xác minh resource/tenant thật, không tin client-supplied role, maker, approver hoặc scope.
- [ ] Phân tích overlap, shadowing, unreachable rule, PERMIT/DENY precedence và policy gap.
- [ ] Deny-overrides/combining được xác định, nhưng không dùng thay SoD constraint riêng.
- [ ] Kiểm tra conflict trước publish policy và trước mọi thay đổi grant/group/role.
- [ ] Kiểm tra maker–checker và approver–releaser tại server ở thời điểm transaction.
- [ ] Có transaction/locking/version/authorization epoch để chống race.
- [ ] Một PERMIT không dùng lại sai principal, action, resource hoặc context.
- [ ] Snapshot/PIP thiếu, lỗi hoặc stale không được kết luận CLEAR/PERMIT sai.
- [ ] Break-glass/exception được duyệt độc lập, có scope, hạn, quota, audit và review.
- [ ] Batch, GraphQL, worker, CLI, webhook và direct update không bypass SoD.
- [ ] Lịch sử actor và trường workflow không được client sửa bằng mass assignment.
- [ ] Cache, token, delegated scope và grants bị revoke được quản lý độ mới.
- [ ] Audit ghi rule, reason, principal/scope, decision, enforcement và commit outcome.
- [ ] Negative tests bao phủ role gián tiếp, hai tài khoản cùng người, cross-tenant, concurrent grants, TOCTOU và outage.
- [ ] Reconcile existing toxic entitlements sau policy/grant change, đo propagation lag và xử lý finding.

## Ghi nhớ

**Policy conflict detection trong Separation of Duties không chỉ tìm một rule PERMIT đối đầu một rule DENY.** Nó còn phát hiện **các quyền không được kết hợp trong cùng principal/scope** và **các bước không được thực hiện bởi cùng người trong một workflow**. Việc đánh giá phải dựa trên **effective permissions, principal/action/resource/context, tenant/object scope, lịch sử hành động và nguồn dữ liệu có thẩm quyền**. Static SoD cần phát hiện ngay khi cấp quyền hoặc sửa policy; dynamic/history-based SoD cần được thực thi tại server khi giao dịch chuyển trạng thái. **Không có bằng chứng PERMIT đáng tin hoặc không xác minh được xung đột thì deny by default/fail closed**, đồng thời bảo vệ concurrency, cache, delegation, ngoại lệ, audit và mọi đường API để ngăn tự duyệt hoặc leo thang đặc quyền.







