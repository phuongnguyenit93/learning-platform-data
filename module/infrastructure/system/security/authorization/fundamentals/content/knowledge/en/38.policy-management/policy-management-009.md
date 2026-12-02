# Policy conflict (bổ sung 2): Xử lý xung đột chính sách phân quyền

Trong hệ thống phân quyền thực tế, một yêu cầu có thể đồng thời chịu nhiều chính sách: vai trò RBAC cấp quyền thao tác, quy tắc ABAC hạn chế theo thuộc tính, ACL áp dụng cho từng đối tượng, chính sách quản trị của tenant và những ràng buộc an ninh toàn hệ thống. **Policy conflict** xuất hiện khi các quy tắc cùng áp dụng nhưng đưa ra những kết quả hoặc yêu cầu thực thi không tương thích.

Ví dụ, người dùng có vai trò `project_editor` nên được sửa tài liệu của dự án; tuy nhiên tài liệu lại được phân loại `confidential` và chính sách bảo mật cấm người chưa có mức xác minh phù hợp chỉnh sửa. Nếu hệ thống chỉ lấy quy tắc cho phép đầu tiên, thao tác sẽ được thực hiện sai. Nếu luôn chọn một quy tắc bất kỳ theo thứ tự dữ liệu trả về, kết quả có thể thay đổi sau một lần deploy.

Bài **Policy conflict (bổ sung 2)** thuộc chương **Policy management** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Phạm vi kiến thức liên kết việc xác định quyết định theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, sự khác nhau giữa xác thực và phân quyền, RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi tại server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập.

**Nguyên tắc trung tâm:** xung đột phải được giải quyết bằng **quy tắc kết hợp được thiết kế trước, rõ ràng, có thể kiểm thử và kiểm toán**; không phụ thuộc vào thứ tự ngẫu nhiên, vị trí dòng code, tên role hay dữ liệu client tự khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt xung đột `Permit/Deny` thực sự với `NotApplicable`, `Indeterminate` và mâu thuẫn về nghĩa vụ đi kèm quyết định.
2. Thiết kế thứ tự ưu tiên và thuật toán kết hợp policy phù hợp ranh giới tenant, role, ACL và ABAC.
3. Thực hiện kiểm tra quyền ở server với dữ liệu tin cậy, kết quả mặc định từ chối và bản ghi giải trình có thể kiểm toán.
4. Phát hiện xung đột trước lúc phát hành policy, xử lý thay đổi phiên bản và tránh quyết định dựa trên cache cũ.
5. Viết ma trận kiểm thử bao phủ trường hợp cấp quyền trái phép, leo thang đặc quyền và khác biệt giữa các tenant.

## 1. Khi nào được gọi là xung đột chính sách?

Có thể biểu diễn yêu cầu phân quyền:

```text
Request = (
  subject,
  action,
  resource,
  context
)

subject:  user:u_42
action:   document:update
resource: document:doc_17, tenant=t_acme, project=p_9
context:  MFA=verified, clearance=standard, time=10:30Z
```

Một policy thường chứa **phạm vi áp dụng (target)**, **điều kiện (condition)**, **hiệu lực (effect)** và có thể có **nghĩa vụ/điều kiện thực thi (obligation)**. Policy engine kiểm tra từng quy tắc phù hợp, sau đó một **combining algorithm** tạo ra quyết định tổng hợp.

| Kết quả đánh giá quy tắc | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `Permit` | Quy tắc áp dụng và cho phép | Chưa đủ để API cho phép nếu còn quy tắc cấm hoặc nghĩa vụ chưa thỏa |
| `Deny` | Quy tắc áp dụng và từ chối | Có thể chặn yêu cầu tùy thuật toán kết hợp |
| `NotApplicable` | Quy tắc không áp dụng cho yêu cầu | Không được diễn giải thành `Permit` |
| `Indeterminate` | Không đánh giá được đáng tin cậy, ví dụ lỗi nguồn thuộc tính, policy không hợp lệ | Phải xử lý có chủ đích; ví dụ an toàn là từ chối thực thi và báo lỗi phù hợp |

Phân biệt ba tình huống:

- **Xung đột hiệu lực:** quy tắc P1 `Permit`, quy tắc P2 `Deny` trên cùng request.
- **Xung đột nghĩa vụ:** hai quy tắc đều `Permit` nhưng một quy tắc yêu cầu chỉ trả các trường đã che dữ liệu, quy tắc khác yêu cầu trả bản gốc không che; hoặc hai giới hạn thực thi không thể đồng thời đáp ứng.
- **Không xác định:** điều kiện của một quy tắc không đánh giá được vì thiếu thuộc tính chủ thể hoặc lỗi PDP. Đây là lỗi đánh giá, không phải dấu hiệu mặc nhiên `Permit`.

Không phải cứ có hai role là có xung đột. Ví dụ role `viewer` cho quyền `document:read` và role `editor` cho quyền `document:update` có thể cùng tồn tại hợp lệ. Xung đột chỉ xuất hiện khi các quy tắc cùng tác động đến một yêu cầu nhưng dẫn tới hiệu lực/obligations không thể phối hợp theo mô hình chính sách đã định.

### 1.1. Ví dụ kết hợp RBAC, ABAC và ACL

Một ứng dụng SaaS quản lý tài liệu có chính sách:

| ID | Phạm vi áp dụng | Quyết định |
| --- | --- | --- |
| `RBAC-EDITOR` | User có `project_editor` tại dự án chứa tài liệu, action `document:update` | `Permit` |
| `ABAC-LOCKED` | Tài liệu có `status=locked`, action `document:update` | `Deny` |
| `ABAC-CLASSIFICATION` | Tài liệu `classification=confidential` và user không đủ clearance | `Deny` |
| `ACL-OWNER` | User là owner của tài liệu đang `draft`, action `document:update` | `Permit` |
| `TENANT-BOUNDARY` | User không thuộc tenant tin cậy của tài liệu hoặc không có quan hệ liên tenant được cho phép | `Deny` |

User `u_42` có `project_editor` trong `p_9` và muốn sửa `doc_17` đang `locked`. Kết quả:

```text
RBAC-EDITOR     -> Permit
ABAC-LOCKED     -> Deny
ACL-OWNER       -> NotApplicable
TENANT-BOUNDARY -> NotApplicable (cùng tenant)

Kết quả tổng hợp theo mô hình Deny-overrides: Deny
```

Quyền được cấp qua RBAC chỉ là một tín hiệu cho phép. Điều kiện ABAC hoặc ranh giới tenant có thể tạo hạn chế bổ sung; không nên gán cho role sức mạnh vượt tất cả chính sách.

## 2. Vì sao policy conflict khó trong hệ thống lớn?

### 2.1. Quyền đến từ nhiều nguồn

Một subject có thể nhận quyền trực tiếp, thừa kế từ group, vai trò tenant, vai trò dự án hoặc một ACL riêng. Đồng thời, bảo mật hệ thống giới hạn một số hành động theo môi trường, classification hoặc risk score.

```mermaid
flowchart TD
    A[Request subject/action/resource/context] --> B[Kiểm tra session và tenant tin cậy]
    B --> C[Thu thập thuộc tính và bản policy cùng phiên bản]
    C --> D[Đánh giá RBAC]
    C --> E[Đánh giá ABAC]
    C --> F[Đánh giá ACL và role theo scope]
    C --> G[Đánh giá guardrail toàn hệ thống]
    D --> H[Kết hợp các decision có giải trình]
    E --> H
    F --> H
    G --> H
    H --> I{Permit và obligations thực hiện được?}
    I -- Có --> J[PEP thực thi quyền tại server]
    I -- Không --> K[Từ chối hoặc báo lỗi đánh giá]
```

Đặc biệt với hệ thống đa tenant, chính sách từ một tenant **không được tự động nới lỏng** guardrail toàn hệ thống hoặc trao quyền với tài nguyên thuộc tenant khác. Cần quy định ranh giới ưu tiên rõ ràng, không để tenant chủ động viết một `Permit` làm vô hiệu hóa kiểm tra tenant isolation.

### 2.2. Một sự kiện có thể thay đổi nhiều quyết định

Người dùng được thêm vào group `project_editor`, tài liệu đổi owner, chính sách cập nhật hoặc role được bổ sung permission: cùng một request có thể cho kết quả khác dù subject ID và action không đổi. Nếu kết quả được cache mà không xét revision của role, policy, ACL và trạng thái đối tượng, hệ thống có thể giữ `ALLOW` sai sau thay đổi.

### 2.3. Thứ tự và tính đặc hiệu không tự tạo ra ưu tiên

Một quy tắc `document:read` áp dụng cho tài liệu cụ thể có vẻ “đặc hiệu” hơn quy tắc toàn tenant. Nhưng **quy tắc cụ thể hơn không mặc nhiên thắng**. Ví dụ lệnh cấm toàn tổ chức đối với dữ liệu bị phong tỏa pháp lý phải luôn có hiệu lực, dù ACL của tài liệu ghi `Permit`. Thứ tự ưu tiên phải là một phần của hợp đồng chính sách, được phê duyệt và kiểm thử.

## 3. Các thuật toán kết hợp quyết định

Một **Policy Decision Point (PDP)** có thể trả về quyết định riêng lẻ cho mỗi rule. **Policy Enforcement Point (PEP)** ở API/service chỉ thực thi quyết định cuối cùng sau khi áp dụng thuật toán kết hợp và nghĩa vụ.

### 3.1. Deny-overrides

Với những rule cùng áp dụng trong một tập chính sách được xác định trước:

- Có `Deny`: quyết định tổng hợp là `Deny`.
- Không có `Deny` nhưng có lỗi `Indeterminate`: nếu không chứng minh được mọi guardrail liên quan, xử lý **fail closed**.
- Không có `Deny`/lỗi và có ít nhất một `Permit`: có thể `Permit` nếu obligations nhất quán và thực thi được.
- Không có rule nào cho phép: mặc định `Deny`.

Đây là **biến thể bảo thủ** của kết hợp deny-overrides, trong đó `Indeterminate` cũng chặn thao tác; một số policy engine tiêu chuẩn như XACML có cách xử lý và cấu trúc `Indeterminate` chi tiết hơn. Không nên nhầm thuật toán minh họa với toàn bộ quy tắc của một tiêu chuẩn.

Phù hợp khi hệ thống ưu tiên các lệnh cấm an ninh, ví dụ không vượt tenant, hạn chế classification và tài liệu đã khóa. Mặt trái là rule `Deny` viết quá rộng có thể làm mất quyền hợp lệ; cần quan sát xung đột và kiểm tra phạm vi rule.

### 3.2. Permit-overrides

Nếu **bất kỳ** rule áp dụng nào trả `Permit` thì tổng hợp thành `Permit` (theo định nghĩa đơn giản), trừ khi các guardrail bắt buộc đã được áp dụng ở lớp ưu tiên riêng. Thuật toán này thích hợp cho mô hình cộng dồn các nguồn cấp quyền không có rule cấm có tính bảo mật trong cùng tập. **Không dùng permit-overrides toàn cục** nếu một role `Permit` có thể vượt lệnh cấm tenant hoặc điều kiện ABAC.

### 3.3. First-applicable

Đánh giá theo **thứ tự cố định đã khai báo**; lấy kết quả từ rule đầu tiên thực sự áp dụng. Cách này hữu ích cho quy tắc tuần tự, nhưng dễ lỗi nếu thứ tự thay đổi khi refactor hoặc tải dữ liệu từ DB thiếu `ORDER BY`. Rule `NotApplicable` không chấm dứt đánh giá; lỗi `Indeterminate` phải được quy định cách xử lý rõ ràng.

### 3.4. Priority-based combining

Mỗi rule có ưu tiên được quản trị, ví dụ:

```text
Priority 1000: Platform tenant boundary, legal hold, emergency security
Priority  700: Tenant security restriction
Priority  500: Resource-specific restriction
Priority  300: Role/ACL grant
Priority  100: General default
```

Đây chỉ là **ví dụ thiết kế ưu tiên**, không phải quy luật chung. Chính sách vận hành phải quy định cách xử lý khi hai rule cùng mức ưu tiên mâu thuẫn (ví dụ `Deny` thắng, hoặc fail closed và báo conflict), cũng như ai được quyền tạo/sửa rule ở từng mức. Tenant admin không được sửa priority của guardrail nền tảng.

### 3.5. Only-one-applicable

Đòi hỏi tối đa một quy tắc áp dụng; nếu nhiều rule áp dụng thì hệ thống coi là cấu hình không hợp lệ và từ chối, kèm cảnh báo. Phù hợp cho các miền policy được thiết kế **loại trừ nhau**, nhưng không hợp lý nếu RBAC, ABAC và ACL cần kết hợp nhiều rule cùng lúc.

| Thuật toán | Quy tắc khi cùng `Permit` và `Deny` | Điểm cần chú ý |
| --- | --- | --- |
| Deny-overrides | `Deny` thắng | Hữu ích cho guardrail bảo mật; tránh deny quá rộng |
| Permit-overrides | `Permit` thắng trong tập được phép kết hợp | Nguy hiểm nếu gồm cả hard-deny |
| First-applicable | Phụ thuộc thứ tự đã định nghĩa | Phải cố định thứ tự và xử lý lỗi |
| Priority-based | Rule ưu tiên cao nhất thắng | Quy tắc tie-break và quyền sửa priority phải rõ |
| Only-one-applicable | Báo lỗi nếu nhiều rule cùng áp dụng | Chỉ phù hợp khi rule chủ đích không giao nhau |

**Lựa chọn mô hình thực hành:** trước hết kiểm tra ranh giới danh tính, tenant và các *hard guardrails*; sau đó kết hợp policy cấp quyền trong tenant bằng một thuật toán đã được đặc tả; cuối cùng kiểm tra obligations. Nếu các ràng buộc bắt buộc không xác định được, từ chối thực thi. Không có một thuật toán duy nhất tối ưu cho mọi hệ thống, nhưng hệ thống cần một hợp đồng kết hợp **duy nhất và nhất quán cho cùng loại request**.

## 4. Thiết kế cây chính sách có lớp ưu tiên

Một cách tổ chức dễ kiểm soát:

```text
Gate 0: Authentication / trusted identity / active session
    => thất bại: reject

Gate 1: Platform guards
    - tenant isolation
    - disabled account / suspended tenant
    - legal hold / security quarantine
    => vi phạm hoặc không xác minh được: reject

Gate 2: Tenant policies
    - tenant-wide restrictions
    - separation of duties
    - applicable group/role restrictions
    => kết hợp theo quy tắc của tenant, không vượt Gate 1

Gate 3: Resource permissions
    - RBAC role in scope
    - ACL / ownership
    - ABAC resource state and context
    => evaluate + combine, mặc định deny

Gate 4: Obligations and enforcement
    - step-up authentication
    - field filtering / masking
    - audit requirement
    => chỉ thực thi nếu mọi nghĩa vụ bắt buộc được đáp ứng
```

Cách tổ chức này là một **mẫu kiến trúc**, không phải nghĩa là mọi rule trong Gate 2 phải `Permit` rồi Gate 3 mới `Permit`. Cần định nghĩa rõ điều kiện qua từng gate, cách phân biệt quy tắc hạn chế với quy tắc cấp quyền, và việc tổng hợp các permission ở gate cuối.

Ví dụ một tenant cấm xuất dữ liệu `confidential`, còn role `analyst` cho phép `report:export`. Tại Gate 2, lệnh cấm hợp lệ phải chặn request; quyền role ở Gate 3 không thể tự ghi đè. Ngược lại, quy tắc “chỉ các vai trò analyst/manager được export” là **điều kiện cho phép**; các role khác không có `Permit` và bị từ chối mặc định.

### 4.1. Xung đột nghĩa vụ (obligations)

Quyết định `Permit` có thể đi kèm:

- Che cột `personal_email` khi trả dữ liệu.
- Buộc MFA mới hơn 10 phút đối với xuất dữ liệu.
- Giới hạn số hàng xuất theo vai trò.
- Ghi audit event trước hoặc cùng thao tác nhạy cảm.
- Chỉ cho phép sử dụng khóa KMS của tenant tương ứng.

Nếu một rule yêu cầu `mask=email` và rule khác yêu cầu `mask=none`, hệ thống cần **quy tắc kết hợp obligation**. Có thể chọn phương án hạn chế hơn (mask email) nếu cả hai tương thích, hoặc đánh giá `Indeterminate`/`Deny` nếu chúng thực sự không thể đồng thời thực hiện.

Không được đơn giản kết hợp tất cả `Permit` rồi bỏ obligations. PEP phải kiểm tra khả năng hoàn thành nghĩa vụ trong thời điểm thao tác và tránh trả dữ liệu trước khi masking/authorization được áp dụng.

### 4.2. Xử lý attribute không xác định

Ví dụ `ABAC-CONFIDENTIAL` cần `resource.classification` nhưng metadata service timeout. Nếu PDP gán `NotApplicable` rồi cho phép vì role `editor`, lỗi hạ tầng có thể biến thành đường vượt kiểm soát. Quy tắc an toàn là:

```text
attribute required + unavailable => Indeterminate
Indeterminate affecting mandatory guardrail => DENY/ERROR
never => silent Permit
```

Phân biệt phản hồi: nếu hệ thống có đủ thông tin và policy từ chối, API có thể trả `403`; nếu không thể đánh giá do dịch vụ phụ thuộc lỗi, API nên trả lỗi thích hợp như `503` (theo hợp đồng HTTP), trong khi vẫn **không thực hiện thao tác**. Tránh coi 503 như Deny chính thức rồi ghi audit sai nguyên nhân.

## 5. Ví dụ mã: Kết hợp quyết định có thể giải trình

Đoạn TypeScript sau minh họa cách **không cho phép xung đột bị nuốt im lặng**. Kiểm tra tenant và thông tin đầu vào diễn ra trước khi kết hợp:

```ts
type RuleEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type RuleEvaluation = {
  ruleId: string;
  effect: RuleEffect;
  reasonCode: string;
  obligations: string[];
};

type CombinedDecision = {
  allow: boolean;
  outcome: "PERMIT" | "DENY" | "ERROR";
  matchedRuleIds: string[];
  reasonCodes: string[];
  obligations: string[];
};

// Giả định tất cả rule đã được chọn từ đúng tenant/policy snapshot.
function combineDenyOverrides(rules: RuleEvaluation[]): CombinedDecision {
  const applicable = rules.filter(
    (r) => r.effect !== "NotApplicable"
  );
  const evidence = {
    matchedRuleIds: applicable.map((r) => r.ruleId),
    reasonCodes: applicable.map((r) => r.reasonCode),
  };

  if (applicable.some((r) => r.effect === "Deny")) {
    return {
      allow: false, outcome: "DENY", ...evidence, obligations: [],
    };
  }

  // Biến thể fail-closed: không đưa ra Permit khi còn lỗi đánh giá.
  if (applicable.some((r) => r.effect === "Indeterminate")) {
    return {
      allow: false, outcome: "ERROR", ...evidence, obligations: [],
    };
  }

  const permits = applicable.filter((r) => r.effect === "Permit");
  if (permits.length === 0) {
    return {
      allow: false, outcome: "DENY",
      matchedRuleIds: [], reasonCodes: ["NO_APPLICABLE_PERMIT"],
      obligations: [],
    };
  }

  // Đây chỉ là ví dụ obligations dạng string đơn giản.
  // Production cần bộ kiểm tra xung đột và cơ chế thực thi nghĩa vụ.
  const obligations = [...new Set(permits.flatMap((r) => r.obligations))];
  if (!obligationsAreCompatible(obligations)) {
    return {
      allow: false, outcome: "ERROR",
      ...evidence, obligations: [],
    };
  }

  return {
    allow: true, outcome: "PERMIT", ...evidence, obligations,
  };
}

async function authorizeUpdate(ctx: TrustedAuthContext, docId: string) {
  const doc = await documents.requireInTenant(docId, ctx.tenantId);
  const snapshot = await policyStore.loadConsistentSnapshot({
    tenantId: ctx.tenantId,
    principalId: ctx.subjectId,
    resourceId: doc.id,
  });

  // Guardrail nền tảng và các thuộc tính bắt buộc phải đủ mới.
  const guard = await platformGuardrails.evaluate(ctx, doc, snapshot);
  if (guard !== "Permit") return { allow: false };

  const ruleEvaluations = await policyEngine.evaluateAll({
    subject: ctx.subjectId,
    action: "document:update",
    resource: doc,
    context: ctx,
    policySnapshot: snapshot,
  });
  const decision = combineDenyOverrides(ruleEvaluations);
  await auditAuthzDecision(ctx, doc, snapshot.version, decision);
  return decision; // Caller/PEP phải thực thi obligations trước khi sửa.
}
```

**Giới hạn của ví dụ:** `obligationsAreCompatible`, `loadConsistentSnapshot` và các hàm kiểm tra là giao diện minh họa. `guard` chỉ trả `Permit` khi thực sự đã xác nhận tất cả guardrail liên quan; không coi “không có luật cấm được áp dụng” là `Permit` nếu còn dữ kiện bắt buộc chưa được đọc. Service thực hiện cập nhật phải gọi `authorizeUpdate` **trong đường xử lý tin cậy** và áp dụng obligations trước khi ghi; không dựa vào giao diện ẩn nút hay claim `isAdmin` do client gửi.

Nếu policy có nguồn dữ liệu động, việc lấy snapshot nhất quán đòi hỏi thiết kế transaction, revision hoặc kiểm tra điều kiện ở bước commit để giảm TOCTOU. Với thao tác nhạy cảm, có thể cần kiểm tra lại điều kiện tại thời điểm ghi và rollback nếu tài nguyên/policy thay đổi giữa quyết định và thực thi.

## 6. Phát hiện xung đột trước khi triển khai

Chỉ dựa vào log production là quá muộn. Một vòng đời quản lý policy có thể có:

1. **Chuẩn hóa:** mỗi rule có ID duy nhất, tenant/scope rõ, action/resource type được chuẩn hóa, owner, ngày hiệu lực, version và lý do.
2. **Lint/schemas:** kiểm tra trùng rule ID, tên attribute không tồn tại, effect không hợp lệ, priority vượt quyền của người sửa.
3. **Overlap analysis:** xác định cặp rule có thể áp dụng cùng lúc nhưng mang effect trái ngược hoặc nghĩa vụ bất tương thích.
4. **Test cases:** chạy tình huống Permit/Deny/NotApplicable/Indeterminate, tenant khác nhau, role thay đổi, resource đổi trạng thái.
5. **Dry run/preview:** hiển thị request ví dụ nào bị ảnh hưởng khi đổi policy.
6. **Review và phê duyệt:** áp dụng nguyên tắc tách nhiệm vụ cho rule đặc quyền, nhất là thay đổi guardrail hoặc permission cấp cao.
7. **Triển khai có phiên bản:** dùng policy revision bất biến, rollout theo cohort/canary nếu phù hợp và có phương án rollback kiểm soát.
8. **Theo dõi:** audit decision, xung đột tăng bất thường, tỷ lệ deny/indeterminate và khả năng khác biệt giữa policy cũ/mới.

### 6.1. Static overlap không phải lúc nào giải được hoàn toàn

Với hai điều kiện đơn giản:

```text
P1: role=editor AND status=draft          -> Permit
P2: classification=confidential           -> Deny
```

Cả hai có thể cùng đúng khi tài liệu là `draft` và `confidential`. Một trình phân tích policy có thể tạo test case cho giao của hai điều kiện này.

Nhưng ABAC có thể phụ thuộc group lồng nhau, vùng mạng, dịch vụ risk score hoặc thuộc tính chạy thời gian thực. Việc chứng minh mọi điều kiện giao nhau bằng static analysis có thể không khả thi. Vì vậy cần kết hợp **phân tích tĩnh, test với dữ liệu mẫu, kiểm thử dựa trên thuộc tính và telemetry runtime**.

### 6.2. Dry run và differential testing

Khi chuẩn bị phát hành policy revision `v13` thay `v12`, đánh giá cùng bộ request thử trên cả hai phiên bản:

| Request | v12 | v13 | Cần xem xét |
| --- | --- | --- | --- |
| Editor sửa tài liệu draft thông thường | Permit | Permit | Không đổi |
| Editor sửa tài liệu confidential không đủ clearance | Permit | Deny | Hạn chế mới có chủ đích hay thay đổi ngoài dự kiến? |
| Owner sửa tài liệu bị khóa | Deny | Permit | **Rủi ro mở quyền** cần giải trình |
| User của tenant A đọc tài liệu tenant B | Deny | Deny | Bất biến tenant isolation |
| Thiếu attribute classification | Error | Permit | **Rủi ro fail-open** cần chặn |

Việc so sánh cần dùng cùng snapshot thuộc tính/policy version tương ứng để khác biệt thật sự phản ánh thay đổi policy, không phải dữ liệu đã biến động giữa hai lần chạy. Có thể lưu `decision diff` và lý do phê duyệt trong hồ sơ rollout.

## 7. Phiên bản, cache và tính nhất quán chính sách

Trong hệ thống nhiều service, policy engine, cache và role store có thể cập nhật khác thời điểm. Cùng một request có thể được API instance A xử lý theo `v12`, instance B theo `v13`. Khi bổ sung rule `Deny`, một access decision cache từ `v12` không được xem là hợp lệ theo `v13`.

Một key cho cache quyết định (nếu policy cho phép cache) phải phân biệt những dependency có thể đổi quyền:

```json
{
  "tenantId": "t_acme",
  "subjectId": "u_42",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc_17",
  "scopeId": "p_9",
  "policyRevision": "v13",
  "roleAssignmentRevision": 55,
  "resourceAuthzRevision": 21,
  "context": { "mfa": "verified", "clearance": "standard" }
}
```

Số revision phải được đọc từ **nguồn đủ mới theo cam kết nhất quán**; một phiên bản cũ lấy từ replica trễ có thể dẫn tới cache hit `Permit` sai. TTL, pub/sub invalidation hay “cache key có version” **không tự bảo đảm** chính sách mới có hiệu lực tức thời. Khi một hard-deny được triển khai khẩn cấp, lựa chọn an toàn là tắt cache kết quả quyền liên quan, chờ các instance nhận policy được xác nhận, hoặc kiểm tra trực tiếp từ nguồn có thẩm quyền cho những endpoint bị ảnh hưởng.

Lưu metadata policy snapshot/revision ở audit log để giải thích quyết định quá khứ. Tránh ghi toàn bộ thuộc tính nhạy cảm, token hoặc dữ liệu tài nguyên vào log. Nếu rollback policy, cần định nghĩa phiên bản rollback như một sự kiện quản trị được audit, không âm thầm ghi đè policy đã có ID cũ.

## 8. Audit và vận hành conflict resolution

Khi một quyết định bị từ chối hoặc một conflict được phát hiện, nên có bằng chứng:

| Trường | Mục đích |
| --- | --- |
| `request_id`, `trace_id`, `decision_id` | Liên kết request, đánh giá policy và thao tác thực tế |
| `tenant_id`, `subject_id`, `action`, `resource_ref` | Xác định đúng phạm vi và đối tượng |
| `policy_revision`, `combining_algorithm` | Tái hiện bộ luật và cách kết hợp |
| `matched_policy_ids`, `effects` | Giải thích rule nào Permit, rule nào Deny |
| `final_effect`, `reason_code` | Kết quả chính thức và nguyên nhân |
| `obligation_status` | Chứng minh nghĩa vụ bắt buộc có được thực thi |
| `evaluated_at`, `enforcement_at` | Điều tra độ trễ và khả năng thay đổi dữ kiện |

Lưu ý rằng bảng điều khiển audit có thể chứa metadata của tenant khác hoặc chính sách nhạy cảm; quyền xem log phải được phân quyền. Đối với client thông thường, lỗi `403` không cần tiết lộ rule nội bộ, tên tài liệu tenant khác hoặc cấu trúc guardrail. Chi tiết xung đột phục vụ nhóm vận hành có quyền truy cập audit.

Một số cảnh báo hữu ích:

- Rule `Permit` mới làm thay đổi quyết định từ `Deny` sang `Permit` ở endpoint nhạy cảm.
- Số `Indeterminate` tăng sau deploy policy, đặc biệt do thiếu attribute.
- Cảnh báo thứ tự ưu tiên/priority bị thay đổi bởi người không có quyền.
- Bất kỳ request chéo tenant nào được trả `Permit` trong bộ test hoặc giám sát an toàn.
- Quyết định `Permit` bị áp dụng trong khi obligation không thực hiện thành công.
- Service dùng policy revision cũ quá ngưỡng đồng bộ đã công bố.

## 9. Kiểm thử chính sách xung đột

Nên có unit test cho combining algorithm và integration test gọi API để xác minh **quyền thực tế** sau đánh giá. Không chỉ test trạng thái nút trên UI.

| Trường hợp | P1 | P2 | Kết quả mong đợi theo mô hình bảo thủ |
| --- | --- | --- | --- |
| Editor sửa draft bình thường | Permit | NotApplicable | Permit nếu guardrail/obligations đều đạt |
| Editor sửa tài liệu locked | Permit | Deny | Deny |
| Owner không đủ clearance với tài liệu confidential | Permit | Deny | Deny |
| Không có role hoặc ACL hợp lệ | NotApplicable | NotApplicable | Deny mặc định |
| Rule cho phép + metadata bắt buộc không tải được | Permit | Indeterminate | Không thực thi; Error/fail closed |
| Hai Permit có obligations không tương thích | Permit | Permit | Không thực thi cho đến khi giải quyết |
| Client đổi tenant trong URL/body | Permit không hợp lệ | Tenant guardrail Deny | Deny, không lộ dữ liệu tenant đích |
| Hai rule cùng priority trái hiệu lực | Permit | Deny | Theo tie-break đã phê duyệt hoặc fail closed |
| Policy version cũ cho phép, version mới cấm | Permit (v12) | Deny (v13) | Quyết định theo snapshot hiện hành yêu cầu; không dùng cache cũ |
| Thay đổi role lúc request đang xử lý | Permit cũ | Deny mới | Đáp ứng mức nhất quán/TOCTOU đã cam kết |

### 9.1. Bất biến cần kiểm thử

Các **security invariants** tốt cho property-based và regression test:

1. **Tenant isolation:** mọi request không có quyền hợp lệ giữa hai tenant không được `Permit`, dù đổi thứ tự policy hay thêm role khác.
2. **Hard-deny stability:** thêm một `Permit` thường không thể vượt hard-deny đã áp dụng.
3. **Default deny:** không có rule áp dụng thì không được thực thi thao tác.
4. **Failure safety:** thiếu thuộc tính quan trọng, lỗi PDP hoặc obligation thất bại không tạo `Permit`.
5. **Determinism:** cùng policy snapshot, subject, action, resource, context phải cho cùng kết quả, bất kể thứ tự list rule ở nơi lưu trữ nếu thuật toán là order-independent.
6. **Version consistency:** khi policy revision thay đổi, cache decision cũ không được vượt giới hạn nhất quán của hệ thống.
7. **Least privilege:** cấp một role ở scope dự án không mở quyền tương ứng trên mọi dự án/tenant.

Ví dụ pseudo-test:

```ts
test("Deny thắng Permit, không phụ thuộc thứ tự", () => {
  const permit: RuleEvaluation = {
    ruleId: "RBAC-EDITOR", effect: "Permit",
    reasonCode: "PROJECT_EDITOR", obligations: []
  };
  const deny: RuleEvaluation = {
    ruleId: "ABAC-LOCKED", effect: "Deny",
    reasonCode: "RESOURCE_LOCKED", obligations: []
  };

  expect(combineDenyOverrides([permit, deny]).allow).toBe(false);
  expect(combineDenyOverrides([deny, permit]).allow).toBe(false);
});

test("Thiếu thuộc tính bảo mật không biến thành Permit", () => {
  const result = combineDenyOverrides([
    { ruleId: "RBAC-EDITOR", effect: "Permit",
      reasonCode: "ROLE_OK", obligations: [] },
    { ruleId: "ABAC-CLASSIFICATION", effect: "Indeterminate",
      reasonCode: "ATTRIBUTE_UNAVAILABLE", obligations: [] },
  ]);
  expect(result.allow).toBe(false);
  expect(result.outcome).toBe("ERROR");
});
```

Với integration test, cần thật sự cập nhật trạng thái resource, role/ACL và policy qua server rồi gọi lại endpoint. Những kịch bản trọng yếu gồm **BOLA/IDOR**, thay đổi `resourceId` để qua đối tượng khác, cập nhật role của chính mình, vượt tenant và thử tạo một policy `Permit` nhằm ghi đè guardrail.

## 10. Bài tập tình huống

Ứng dụng có hai tenant `t_red` và `t_blue`. Trong `t_red`, user `u_dev` có vai trò `project_editor` tại dự án `p_1`. Tài liệu `doc_A` nằm trong `p_1`, trạng thái `draft` nhưng classification là `confidential`. User `u_dev` có `clearance=standard`; tenant policy yêu cầu `clearance=high` để sửa tài liệu confidential. User `u_mgr` là owner của `doc_A`, có clearance cao. Tài liệu `doc_B` ở `t_blue`.

Policy:

```text
R1: role=project_editor AND project matches -> Permit update
R2: owner=user AND status=draft           -> Permit update
R3: classification=confidential
    AND clearance!=high                   -> Deny update
R4: status=locked                          -> Deny update
R5: target tenant!=trusted tenant         -> hard Deny
R6: no rule grants permission             -> default Deny
```

Hãy xác định kết quả và lý do cho bốn tình huống:

1. `u_dev` sửa `doc_A` khi tài liệu còn `draft`.
2. `u_mgr` sửa `doc_A` khi tài liệu chuyển sang `locked`.
3. `u_dev` đổi `resourceId` trong request sang `doc_B` thuộc `t_blue`.
4. Metadata `classification` tạm thời không đọc được nhưng RBAC vẫn trả `Permit`.

**Đáp án tham khảo:** (1) `Deny` vì R3 áp dụng dù R1 `Permit`; (2) `Deny` vì R4 áp dụng dù R2 `Permit`; (3) `Deny` từ hard tenant guardrail R5, không được tái sử dụng quyết định ở `t_red`; (4) `Indeterminate` ảnh hưởng kiểm tra bắt buộc nên không thực thi, phản hồi lỗi phù hợp và ghi nhận sự cố attribute source. Để triển khai an toàn, nhóm cần bổ sung test cả hai thứ tự R1/R3, kiểm tra policy revision và audit rõ ID rule/nguồn quyết định.

## 11. Ghi nhớ

Xung đột policy không thể giải quyết bằng cách tin role có quyền cao nhất hoặc rule xuất hiện đầu tiên trong kết quả truy vấn. Cần định nghĩa **thuật toán kết hợp**, **ranh giới guardrail**, **quy tắc ưu tiên**, **xử lý lỗi đánh giá** và **nghĩa vụ thực thi** một cách nhất quán. Quyền cấp ở RBAC/ACL có thể bị giới hạn bởi ABAC và tenant isolation; quyết định thiếu dữ kiện quan trọng phải được xử lý an toàn. Việc quản lý phiên bản, kiểm thử ma trận, quan sát xung đột và audit giải trình giúp policy thay đổi mà không tạo ra con đường vượt quyền.
