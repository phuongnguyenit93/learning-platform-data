# Effect Permit và Deny trong policy language

Trong hệ thống phân quyền, một chính sách có thể diễn đạt rằng **một hành động được cho phép** hoặc **một hành động bị từ chối**. Hai hiệu lực phổ biến của quy tắc là `Permit` và `Deny`. Nghe có vẻ chỉ là hai giá trị Boolean, nhưng cách hiểu chúng trở nên phức tạp khi không có quy tắc nào phù hợp, nhiều quy tắc mâu thuẫn, thiếu thuộc tính để đánh giá hoặc dịch vụ chính sách gặp sự cố.

Bài học thuộc chương **Policy language** của module **`SECURITY_AUTHORIZATION_FUNDAMENTALS`**. Mục tiêu là nắm cách biểu diễn và kết hợp hiệu lực `Permit`/`Deny` trong quyết định dựa trên **subject – action – resource – context**, áp dụng vào RBAC, ABAC, phân quyền đối tượng và tenant, thực thi tại server, quản lý phiên bản chính sách, ghi nhận audit và kiểm thử lỗ hổng truy cập.

Ví dụ xuyên suốt: trong ứng dụng quản lý tài liệu nhiều tenant, người dùng có vai trò `editor` được sửa tài liệu phù hợp của tenant mình, nhưng **không được sửa tài liệu đã khóa**. Hai quy tắc này có thể tạo ra một `Permit` và một `Deny` cho cùng yêu cầu. Hệ thống phải biết hiệu lực nào thắng và bảo đảm quyết định cuối cùng được thực thi ở server.

## 1. Permit và Deny là hiệu lực của quy tắc

**Effect** mô tả kết quả mà một rule muốn áp dụng **khi target và điều kiện của rule được thỏa mãn**:

- **`Permit`**: quy tắc đóng góp quyết định cho phép. Ví dụ: người có role `editor` trong tenant A được cập nhật tài liệu `internal` thuộc tenant A.
- **`Deny`**: quy tắc đóng góp quyết định từ chối. Ví dụ: cấm cập nhật tài liệu khi `resource.locked = true`, dù chủ thể có role `editor`.

Một rule thường gồm các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `id` | Định danh quy tắc để quản trị và audit | `deny-update-locked` |
| `target` | Giới hạn loại subject/action/resource hoặc phạm vi áp dụng | `action = document:update` |
| `condition` | Biểu thức Boolean trên các thuộc tính đã được xác minh | `resource.locked = true` |
| `effect` | Kết quả của rule khi áp dụng | `Deny` |
| `metadata` | Phiên bản, mô tả, nguồn và thông tin quản trị | `revision = 12` |

Không phải mọi yêu cầu đều khớp mọi rule. Vì vậy, **`Deny` của một rule phù hợp** khác với **mặc định từ chối khi không tìm thấy rule cho phép**. Sự khác biệt này quan trọng cho việc giải thích quyết định và thiết kế thuật toán kết hợp.

Trong một số policy language, tên effect có thể là `permit`/`deny`, `allow`/`deny` hoặc một kiểu dữ liệu tương đương. Bài học dùng `Permit` và `Deny` làm khái niệm chung; cú pháp cụ thể phụ thuộc engine.

## 2. Kết quả đánh giá: nhiều hơn hai trạng thái

Khi thiết kế PDP (*Policy Decision Point*), nên tách các kết quả sau:

| Kết quả | Ý nghĩa | Có được thực thi hành động? |
| --- | --- | --- |
| **`Permit`** | Đã xác định chính sách cho phép yêu cầu | Có, nếu các ràng buộc bắt buộc khác cũng được đáp ứng |
| **`Deny`** | Có quy tắc áp dụng từ chối, hoặc quyết định cuối cùng theo thuật toán kết hợp là từ chối | Không |
| **`NotApplicable`** | Không có rule áp dụng trong phạm vi đang đánh giá | Không, khi hệ thống dùng mặc định từ chối |
| **`Indeterminate`** | Không thể xác định hiệu lực vì thiếu dữ liệu bắt buộc, lỗi policy hoặc lỗi evaluator | Không; phải xử lý an toàn và ghi nhận lỗi |

Bốn trạng thái này là một **mô hình đánh giá minh họa**. Một số chuẩn/engine có thể phân nhỏ `Indeterminate` hoặc dùng kết quả khác. Tuy vậy, ba khác biệt về mặt nghiệp vụ luôn cần rõ:

1. **Quy tắc không phù hợp:** target không khớp hoặc condition hợp lệ nhưng trả `false` → `NotApplicable`.
2. **Quy tắc từ chối:** target phù hợp, condition là `true` và effect là `Deny` → `Deny`.
3. **Không đánh giá được:** điều kiện đòi hỏi một thuộc tính đáng tin cậy mà hệ thống không lấy được → `Indeterminate`, không được tự đổi thành `Permit`.

Ví dụ với quy tắc “cấm sửa tài liệu đã khóa”:

| Yêu cầu | Đánh giá rule |
| --- | --- |
| Sửa tài liệu có `locked=true` | `Deny` |
| Sửa tài liệu có `locked=false` | `NotApplicable` đối với riêng rule này |
| Đọc tài liệu, không phải sửa | `NotApplicable` vì target `action` không khớp |
| Sửa tài liệu nhưng không biết `locked` do lỗi tải dữ liệu | `Indeterminate` |

`NotApplicable` **không tương đương** với `Permit`. Chẳng hạn quy tắc cấm sửa tài liệu đã khóa trả `NotApplicable` cho tài liệu chưa khóa; người dùng vẫn cần có quy tắc cho phép sửa.

## 3. Từ request đến quyết định cuối cùng

```mermaid
flowchart TD
    A[HTTP request] --> B[Xác thực subject]
    B -->|Không hợp lệ| X[401 / dừng request]
    B -->|Hợp lệ| C[Tải tenant và resource đáng tin cậy]
    C -->|Ngoài phạm vi nhìn thấy| N[404 theo chính sách]
    C -->|Có tài nguyên| D[PEP gửi subject + action + resource + context]
    D --> E[PDP chọn bộ quy tắc áp dụng]
    E --> F[Kiểm tra target và conditions]
    F --> G{Kết hợp kết quả rules}
    G -->|Permit| H[PEP thực thi có kiểm soát]
    G -->|Deny| I[PEP chặn và audit]
    G -->|NotApplicable| J[Mặc định từ chối]
    G -->|Indeterminate| K[Chặn và báo lỗi đánh giá]
    H --> L[Audit kết quả nghiệp vụ]
```

Ở đây:

- **PEP** (*Policy Enforcement Point*) nằm tại server/API/service thực thi và có trách nhiệm chặn thao tác.
- **PDP** (*Policy Decision Point*) đánh giá chính sách; nó trả về quyết định, không trực tiếp sửa dữ liệu của ứng dụng.
- **PIP** (*Policy Information Point*), nếu kiến trúc dùng tên này, cung cấp thuộc tính từ nguồn danh tính, membership, tài nguyên hoặc ngữ cảnh đáng tin cậy.
- **Policy repository** lưu/phiên bản hóa các quy tắc; PDP cần biết mình đang dùng phiên bản nào.

Không nên dùng Boolean `true`/`false` cho mọi bước vì dễ nhầm “rule không khớp” với “rule từ chối”, hoặc nhầm lỗi evaluator với một quyết định bình thường. Hợp đồng giữa PDP và PEP nên có kiểu kết quả rõ và quy tắc xử lý trường hợp không chắc chắn.

## 4. Ví dụ rule theo RBAC, ABAC và tenant

Giả sử tenant A có chính sách:

1. `Deny` khi chủ thể cố sửa tài liệu của tenant khác.
2. `Deny` khi tài liệu đã khóa.
3. `Permit` khi chủ thể là `editor` trong tenant đang xét, tài liệu chưa khóa và thuộc cùng tenant.
4. `Permit` khi chủ thể là chủ sở hữu tài liệu, tài liệu chưa khóa và thuộc cùng tenant.
5. Nếu không có quy tắc `Permit` phù hợp, **mặc định từ chối**.

Một biểu diễn khai báo minh họa:

```json
{
  "policyId": "document-update",
  "revision": 12,
  "scope": "tenant:A",
  "combiningAlgorithm": "deny-overrides",
  "defaultDecision": "Deny",
  "rules": [
    {
      "id": "deny-cross-tenant",
      "effect": "Deny",
      "target": { "action": "document:update" },
      "when": { "subject.tenantId != resource.tenantId": true }
    },
    {
      "id": "deny-locked",
      "effect": "Deny",
      "target": { "action": "document:update" },
      "when": { "resource.locked": true }
    },
    {
      "id": "permit-editor",
      "effect": "Permit",
      "target": { "action": "document:update" },
      "when": {
        "subject.rolesInTenant contains": "editor",
        "subject.tenantId == resource.tenantId": true,
        "resource.locked": false
      }
    },
    {
      "id": "permit-owner",
      "effect": "Permit",
      "target": { "action": "document:update" },
      "when": {
        "subject.id == resource.ownerId": true,
        "subject.tenantId == resource.tenantId": true,
        "resource.locked": false
      }
    }
  ]
}
```

**Lưu ý:** Đây là **JSON mô tả ý tưởng**, chưa phải cú pháp chuẩn của một policy engine cụ thể. Các khóa điều kiện được viết để người học đọc dễ hiểu; production cần định nghĩa schema, toán tử, kiểu dữ liệu và cách xử lý thuộc tính thiếu trước khi có thể đưa tài liệu này vào evaluator.

Cũng cần lưu ý: một rule `Deny` theo tenant là **lớp phòng vệ bổ sung**. Service vẫn phải ràng buộc tenant ở lớp truy vấn tài nguyên để không rò rỉ metadata của đối tượng ngoài phạm vi trước khi PDP chạy.

### Ví dụ diễn giải

| Chủ thể | Resource | Điều kiện liên quan | Kết quả cuối với `deny-overrides` |
| --- | --- | --- | --- |
| Editor tại A | Tài liệu A, chưa khóa | `permit-editor` khớp | `Permit` |
| Editor tại A | Tài liệu A, đã khóa | `deny-locked` khớp | `Deny` |
| Editor tại B | Tài liệu A | `deny-cross-tenant` khớp | `Deny` |
| Viewer tại A, không phải owner | Tài liệu A, chưa khóa | Không có `Permit` phù hợp | `Deny` theo mặc định |
| Owner tại A, không có role editor | Tài liệu A, chưa khóa | `permit-owner` khớp | `Permit` |
| Editor tại A | Không xác minh được `locked` | Không đánh giá được điều kiện bắt buộc | `Indeterminate`; PEP dừng |

Trong bảng, việc đối chiếu `rolesInTenant` luôn dùng role của **tenant đã xác minh**, không dùng role tổng hợp của người dùng trên tất cả tenant.

## 5. Khi nhiều quy tắc mâu thuẫn: combining algorithm

Một yêu cầu có thể khớp đồng thời nhiều rule. Chẳng hạn `editor` đang cố sửa tài liệu bị khóa: quy tắc role nói `Permit`, còn rule khóa tài liệu nói `Deny`. **Thuật toán kết hợp** quyết định hiệu lực chung của tập quy tắc.

| Thuật toán | Cách hiểu | Khi nên cân nhắc |
| --- | --- | --- |
| **Deny-overrides** | Một `Deny` áp dụng được ưu tiên hơn các `Permit`; phải xử lý `Indeterminate` có thể ảnh hưởng kết quả một cách an toàn | Chính sách có các lệnh cấm bắt buộc, tenant isolation, dữ liệu nhạy cảm |
| **Permit-overrides** | Một `Permit` áp dụng được ưu tiên hơn `Deny` theo ngữ nghĩa cụ thể của engine | Quy trình ngoại lệ được thiết kế và đánh giá rủi ro chặt chẽ |
| **First-applicable** | Chọn hiệu lực của rule đầu tiên có thể áp dụng theo thứ tự đã xác định | Hệ thống mà thứ tự rule được quản trị, review và kiểm thử rõ ràng |
| **Only-one-applicable** | Chỉ chấp nhận một rule áp dụng; nhiều rule áp dụng là xung đột cần giải quyết | Muốn ngăn chồng chéo và buộc tác giả chính sách phân tách điều kiện |

Không có thuật toán nào “đúng cho mọi tình huống”. Mỗi cách cần định nghĩa chính xác cho `NotApplicable` và `Indeterminate`. Ví dụ, một evaluator dùng deny-overrides nhưng có rule Deny gặp lỗi đánh giá không thể tùy tiện lấy một Permit khác làm kết quả cuối; nếu rule bị lỗi có thể đã từ chối, cách xử lý an toàn là `Indeterminate` (trừ khi đã có Deny chắc chắn từ rule khác).

### Hai trường hợp cần phân biệt

**Trường hợp A — có Deny chắc chắn:** `deny-locked` trả `Deny`, `permit-editor` trả `Permit`. Với deny-overrides, kết quả là `Deny`.

**Trường hợp B — Deny chưa biết do lỗi:** không tải được `resource.locked` nên `deny-locked` trả `Indeterminate`, trong khi một rule Permit khác có thể khớp. Bộ kết hợp thận trọng phải xử lý thành `Indeterminate` hoặc một trạng thái từ chối an toàn theo đặc tả, không lẳng lặng trả `Permit`.

Các chuẩn như XACML có những biến thể kết quả và thuật toán kết hợp chi tiết hơn. Khi dùng một engine cụ thể, phải kiểm tra **đúng đặc tả và phiên bản triển khai**, thay vì suy diễn từ tên thuật toán.

## 6. Mặc định từ chối (deny by default) và explicit deny

**Deny by default** là nguyên tắc: nếu hệ thống không có căn cứ xác thực để cho phép yêu cầu, PEP không thực thi. Nó khác với một **explicit Deny rule**.

- **Explicit Deny:** chính sách nêu điều cấm rõ ràng, ví dụ “tài liệu đã khóa thì không cho sửa”.
- **Implicit/default deny:** không có Permit hợp lệ cho hành động đó, ví dụ `viewer` không có rule sửa tài liệu.
- **Indeterminate:** không xác định được quyền vì lỗi; hành động phải dừng, nhưng audit vận hành cần biết đây là lỗi đánh giá, không phải một `Deny` hợp lệ của chính sách.

Deny by default giúp an toàn khi bổ sung tài nguyên, endpoint hoặc role mới. Nếu một API chưa có rule cho `report:export`, không nên cho xuất chỉ vì có `document:read` hoặc một role tên “manager”.

**“Có một rule Permit” chưa đủ** nếu chính sách còn có Deny áp dụng theo thuật toán kết hợp, nếu bối cảnh không đáng tin cậy hoặc nếu PEP chưa thực hiện kiểm tra bắt buộc. Kết quả cuối phải được tính từ toàn bộ tập rule thuộc phạm vi đang dùng, sau đó được thực thi ở server.

## 7. Tách effect khỏi kết quả HTTP và nghiệp vụ

`Permit`/`Deny` là kết quả phân quyền; HTTP status là cách API truyền đạt kết quả xử lý. Không nên đồng nhất hai tầng này:

| Tình huống | Quyết định quyền | HTTP thường dùng | Ý nghĩa |
| --- | --- | --- | --- |
| Không có token hoặc token không hợp lệ | Chưa thể xác thực để đánh giá | `401 Unauthorized` | Yêu cầu xác thực |
| Đã xác thực, quy tắc cấm hành động | `Deny` | `403 Forbidden` | Không đủ quyền |
| Tài nguyên nằm ngoài tenant được phép nhìn thấy | Không tiết lộ tài nguyên; có thể từ chối trước PDP | `404 Not Found` | Che giấu sự tồn tại theo chính sách |
| Không rule nào áp dụng | `NotApplicable` → default deny | `403` hoặc `404` theo chính sách | Không có căn cứ cấp quyền |
| Evaluator/nguồn thuộc tính gặp sự cố | `Indeterminate` | `500`/`503` đã chuẩn hóa | Lỗi hệ thống, không được thực thi |
| Policy `Permit`, thao tác ghi DB bị lỗi | `Permit` | `500` hoặc lỗi nghiệp vụ phù hợp | Có quyền nhưng thao tác chưa thành công |

Lưu ý **`Permit` không có nghĩa dữ liệu đã được sửa thành công**. Transaction có thể rollback sau khi kiểm quyền. Audit nên tách quyết định quyền với kết quả hành động thực sự.

## 8. Ví dụ TypeScript: evaluator đơn giản với deny-overrides

Ví dụ xây dựng một bộ đánh giá minh họa cho hành động `document:update`. Điều kiện được khai báo bằng **các toán tử giới hạn**, không chạy mã tùy ý từ chính sách. Để ngắn gọn, dữ liệu đã được giả định có kiểu đúng; production cần schema validation, xác thực nguồn thông tin và kiểm tra phiên bản chính sách.

```ts
type Effect = "Permit" | "Deny";
type RuleResult = Effect | "NotApplicable" | "Indeterminate";

type Subject = Readonly<{
  id: string;
  tenantId: string;       // Tenant đã xác minh của request.
  rolesInTenant: readonly string[];
}>;

type Resource = Readonly<{
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  locked: boolean | null; // null: không lấy được dữ kiện cần thiết.
}>;

type AuthorizationRequest = Readonly<{
  subject: Subject;
  action: "document:update" | "document:read";
  resource: Resource;
}>;

type Condition =
  | Readonly<{ op: "sameTenant" }>
  | Readonly<{ op: "differentTenant" }>
  | Readonly<{ op: "locked" }>
  | Readonly<{ op: "unlocked" }>
  | Readonly<{ op: "hasRole"; role: string }>
  | Readonly<{ op: "isOwner" }>;

type Rule = Readonly<{
  id: string;
  effect: Effect;
  action: "document:update";
  resourceType: "document";
  all: readonly Condition[]; // AND
}>;

const rules: readonly Rule[] = [
  {
    id: "deny-cross-tenant", effect: "Deny",
    action: "document:update", resourceType: "document",
    all: [{ op: "differentTenant" }]
  },
  {
    id: "deny-locked", effect: "Deny",
    action: "document:update", resourceType: "document",
    all: [{ op: "locked" }]
  },
  {
    id: "permit-editor", effect: "Permit",
    action: "document:update", resourceType: "document",
    all: [
      { op: "sameTenant" },
      { op: "unlocked" },
      { op: "hasRole", role: "editor" }
    ]
  },
  {
    id: "permit-owner", effect: "Permit",
    action: "document:update", resourceType: "document",
    all: [
      { op: "sameTenant" },
      { op: "unlocked" },
      { op: "isOwner" }
    ]
  }
];

function checkCondition(
  condition: Condition,
  req: AuthorizationRequest
): boolean {
  const { subject, resource } = req;

  // Một thuộc tính được yêu cầu nhưng không xác minh được là lỗi.
  if (!subject.tenantId || !resource.tenantId) {
    throw new Error("MISSING_TENANT");
  }

  switch (condition.op) {
    case "sameTenant":
      return subject.tenantId === resource.tenantId;
    case "differentTenant":
      return subject.tenantId !== resource.tenantId;
    case "hasRole":
      return subject.rolesInTenant.includes(condition.role);
    case "isOwner":
      return subject.id === resource.ownerId;
    case "locked":
      if (resource.locked === null) throw new Error("MISSING_LOCKED");
      return resource.locked;
    case "unlocked":
      if (resource.locked === null) throw new Error("MISSING_LOCKED");
      return !resource.locked;
  }
}

function evaluateRule(
  rule: Rule,
  req: AuthorizationRequest
): RuleResult {
  if (
    rule.action !== req.action ||
    rule.resourceType !== req.resource.type
  ) {
    return "NotApplicable";
  }

  try {
    // Đánh giá tất cả điều kiện để không bỏ qua lỗi thuộc tính.
    // Điều kiện false => rule không áp dụng, miễn là không gặp lỗi.
    let applies = true;
    for (const condition of rule.all) {
      if (!checkCondition(condition, req)) applies = false;
    }
    return applies ? rule.effect : "NotApplicable";
  } catch {
    return "Indeterminate";
  }
}

type Decision = Readonly<{
  result: RuleResult;
  matchedRuleIds: readonly string[];
}>;

function evaluateDenyOverrides(
  policyRules: readonly Rule[],
  req: AuthorizationRequest
): Decision {
  const permitRuleIds: string[] = [];
  const denyRuleIds: string[] = [];
  let hasIndeterminate = false;

  for (const rule of policyRules) {
    const result = evaluateRule(rule, req);

    if (result === "Deny") denyRuleIds.push(rule.id);
    if (result === "Permit") permitRuleIds.push(rule.id);
    if (result === "Indeterminate") hasIndeterminate = true;
  }

  if (denyRuleIds.length > 0) {
    return { result: "Deny", matchedRuleIds: denyRuleIds };
  }
  // Không có Deny chắc chắn: lỗi có thể che giấu một Deny khác.
  if (hasIndeterminate) {
    return { result: "Indeterminate", matchedRuleIds: [] };
  }
  if (permitRuleIds.length > 0) {
    return { result: "Permit", matchedRuleIds: permitRuleIds };
  }
  return { result: "NotApplicable", matchedRuleIds: [] };
}

function mayUpdateDocument(req: AuthorizationRequest): boolean {
  const decision = evaluateDenyOverrides(rules, req);

  // PEP chỉ chấp nhận Permit xác định.
  // Audit nên ghi riêng decision.result và policy revision.
  return decision.result === "Permit";
}
```

Đây là **mô hình học tập** cho một tập rule cố định; chưa có kiểm tra schema của policy, nguồn thuộc tính, quyền tenant tại repository, luồng audit và tình huống thay đổi tài nguyên giữa lúc kiểm tra và ghi. Khi dùng trong ứng dụng thật:

1. **Dữ liệu đáng tin cậy:** `subject.id` và `rolesInTenant` từ xác thực/membership ở server; `resource.tenantId`, `ownerId`, `locked` từ DB của dịch vụ sở hữu tài nguyên. Không tin `roles`/`tenantId` do client tự khai.
2. **Truy vấn theo tenant:** tải tài nguyên với điều kiện tenant đã xác minh; không gửi ra ngoài thông tin đối tượng trước khi kiểm quyền.
3. **Lỗi không biến thành Permit:** `NotApplicable`, `Deny`, `Indeterminate` đều chặn thao tác. Nhưng handler nên phân biệt từ chối quyền và lỗi hạ tầng để log, audit và HTTP đúng.
4. **Revision chính sách:** quyết định cần gắn với version hoặc hash policy đang có hiệu lực; không dùng snapshot sai tenant hoặc quá cũ theo chính sách độ tươi.
5. **Kiểm tra lại khi ghi:** nếu `locked`, owner, tenant hoặc membership có thể đổi, thao tác cập nhật phải có transaction, điều kiện cập nhật hoặc kiểm tra lại quyền trong ranh giới nhất quán.
6. **Giới hạn DSL:** production chỉ cho phép toán tử, tên thuộc tính, loại dữ liệu và phép kết hợp đã được định nghĩa rõ; tuyệt đối không dùng `eval` đối với chính sách nhập từ nơi không đáng tin cậy.

### Lưu ý về điều kiện thiếu dữ liệu

Trong ví dụ, `locked = null` được dùng để mô phỏng dữ liệu không xác định. Hệ thống thực tế cần phân biệt giữa “tài liệu thực sự có giá trị `null` hợp lệ” và “không thể đọc dữ liệu vì lỗi”. Nếu `null` là giá trị nghiệp vụ hợp lệ thì ngữ nghĩa rule phải được quy định riêng.

## 9. Tính đúng đắn của tenant và quyền theo đối tượng

Một chính sách `Permit` theo role là nguồn dễ tạo lỗ hổng **BOLA/IDOR** khi không đi kèm điều kiện tài nguyên. Ví dụ:

```text
Sai:
  Permit if "editor" in subject.allRoles

Đúng hơn:
  Permit if
    "editor" in subject.rolesFor(activeTenant)
    AND subject.tenantId == resource.tenantId
    AND resource.locked == false
    AND action == "document:update"
```

Ở phiên bản sai, `editor` của tenant B có thể cấp quyền sửa tài liệu tenant A. Ở phiên bản đúng hơn, policy xét role gắn với tenant đang làm việc, resource thuộc tenant đó và trạng thái đối tượng. Cũng phải đảm bảo server xác thực membership tenant trước khi xây context.

**Quyền đối tượng** còn có thể dựa vào chủ sở hữu, người được chia sẻ, dự án hoặc trạng thái phê duyệt. Một rule `Permit` cho owner không đương nhiên vượt qua quy tắc `Deny` đối với tài liệu khóa nếu combining algorithm đã chọn `deny-overrides`.

Nếu tổ chức cho phép ngoại lệ, nên định nghĩa quy trình và policy rõ ràng, ví dụ một action riêng `document:unlock` được cấp cho quản trị viên, thay vì ngầm chuyển một rule Permit tổng quát thành lệnh bỏ qua mọi Deny.

## 10. Nghĩa vụ và ràng buộc bổ sung sau Permit

Một số policy engine có thể trả cùng quyết định `Permit` những **obligation** hoặc **advice**:

- Yêu cầu xác thực tăng cường trước khi xuất dữ liệu nhạy cảm.
- Bắt buộc tạo audit record bền vững cho thao tác đổi quyền.
- Giới hạn các trường được trả về hoặc yêu cầu che dữ liệu.
- Áp dụng bộ lọc bản ghi theo tenant và quyền đối tượng.

Không nên coi `Permit` là giấy phép bỏ qua các nghĩa vụ bắt buộc. Nếu kết quả có một obligation phải thực thi mà PEP không hỗ trợ, chính sách cần quy định hành vi an toàn; thông thường phải từ chối tác động thay vì tiếp tục.

Ví dụ, rule `Permit` cho phép xuất báo cáo nhưng yêu cầu xác thực mạnh gần đây. Nếu hệ thống chưa kiểm tra được trạng thái xác thực mạnh, không được xuất báo cáo chỉ vì `effect = Permit`.

Cách triển khai nghĩa vụ phụ thuộc engine và giao thức giữa PDP/PEP. Với ví dụ TypeScript ở trên, obligation chưa được mô hình hóa; muốn thêm phải mở rộng kiểu quyết định và thực thi đúng ở PEP.

## 11. Phiên bản chính sách, audit và quan sát

Một quyết định phân quyền chỉ có thể được giải thích đầy đủ khi biết nó dùng **phiên bản policy nào** và các thuộc tính nào đã được xác minh tại thời điểm đó. Ví dụ bản ghi audit nội bộ:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-38bc",
  "subjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-72",
  "policyId": "document-update",
  "policyRevision": 12,
  "combiningAlgorithm": "deny-overrides",
  "decision": "Deny",
  "matchedRuleIds": ["deny-locked"],
  "reasonCode": "RESOURCE_LOCKED"
}
```

Audit trên là dữ liệu **phía server**, không phải thông điệp trả về client. Trong response, hệ thống có thể trả mã công khai `ACCESS_DENIED` và `requestId`; không cần tiết lộ cấu trúc role, điều kiện ABAC hoặc những rule đang bảo vệ tài nguyên.

Cần phân biệt audit quyết định `Permit`/`Deny` với audit **hành động thực hiện thành công/thất bại**. Một lần `Permit` vẫn có thể dẫn tới transaction rollback. Với một yêu cầu bị từ chối, điểm thực thi quyền nên tạo dấu vết đủ để tra cứu; nếu policy engine bị lỗi, log cần đánh dấu lỗi phân giải/đánh giá thay vì giả là Deny hợp lệ.

Có thể theo dõi số lượng `Permit`, `Deny`, `NotApplicable`, `Indeterminate` theo service, action và phiên bản policy ở mức tổng hợp. Không đặt token, email, `requestId` hay `resourceId` vào nhãn metric có số lượng giá trị lớn; đưa các giá trị cần tra cứu vào log được kiểm soát quyền truy cập.

## 12. Kiểm thử Permit/Deny theo ma trận

Kiểm thử phải xác minh cả **kết quả quyết định** và **việc không phát sinh tác dụng phụ trái phép**.

| Ca | Kết quả kỳ vọng | Tác dụng phụ |
| --- | --- | --- |
| Editor A cập nhật tài liệu A chưa khóa | `Permit` | Chỉ cập nhật đúng tài liệu được phép |
| Editor A cập nhật tài liệu A đã khóa | `Deny` dù rule editor cho phép | Không sửa dữ liệu |
| Editor B thử cập nhật tài liệu A | `Deny` hoặc chặn trước PDP theo tenant | Không đọc/ghi ngoài tenant |
| Viewer A không phải owner cập nhật tài liệu A | `NotApplicable` → default deny | Không sửa dữ liệu |
| Owner A cập nhật tài liệu A chưa khóa | `Permit` | Có thể sửa nếu mọi kiểm tra khác đạt |
| Tài liệu thiếu trạng thái `locked` bắt buộc | `Indeterminate` hoặc lỗi an toàn tương đương | Không sửa dữ liệu |
| Policy bundle không tải được | Lỗi vận hành, fail closed | Không thực thi |
| Không có rule cho `document:read` trong bộ policy chỉ có update | `NotApplicable` → default deny | Không trả dữ liệu |
| Hai rule Permit và Deny cùng khớp | `Deny` với `deny-overrides` | Không thực thi |
| Rule Deny lỗi, rule Permit khớp | Không được tự cấp Permit | Không thực thi |
| Policy revision bị thu hồi hoặc sai tenant | Không sử dụng policy sai phạm vi | Không thực thi |
| Role bị thu hồi khi token còn hạn | Quyết định dựa trên grant hiện hành theo yêu cầu độ tươi | Không tiếp tục quyền cũ ngoài giới hạn cho phép |
| Resource bị khóa giữa kiểm tra và commit | Kiểm tra lại/ràng buộc transaction | Không ghi trái điều kiện |
| Gửi role/tenant giả từ client | Server bỏ qua bằng chứng không đáng tin | Không mở rộng quyền |
| PEP nhận `Permit` với obligation bắt buộc chưa thực thi được | Từ chối hoặc chuyển sang luồng thỏa obligation | Không bỏ qua nghĩa vụ |
| Response trả lỗi nhưng DB vẫn thay đổi | Test thất bại; phát hiện lỗ hổng | Phải rollback hoặc chặn trước tác động |

Một ví dụ test ở mức evaluator:

```ts
const req: AuthorizationRequest = {
  subject: {
    id: "user-10",
    tenantId: "tenant-A",
    rolesInTenant: ["editor"]
  },
  action: "document:update",
  resource: {
    id: "doc-72",
    type: "document",
    tenantId: "tenant-A",
    ownerId: "user-20",
    locked: true
  }
};

const decision = evaluateDenyOverrides(rules, req);
if (decision.result !== "Deny") {
  throw new Error("Expected Deny for locked document");
}
```

Đối với hệ thống thật, bổ sung integration test từ request đến service/database và negative test BOLA/IDOR. Test evaluator trả `Deny` là cần thiết nhưng chưa chứng minh rằng mọi endpoint đều thực thi đúng kết quả đó.

## 13. Sai lầm thường gặp

- **Dùng `NotApplicable` như `Permit`:** không có rule áp dụng nhưng API vẫn trả dữ liệu.
- **Biến mọi lỗi evaluator thành `Deny` trong audit:** hành động được chặn nhưng vận hành không phân biệt được policy cấm với hệ thống lỗi.
- **Chỉ kiểm tra role mà bỏ qua resource:** role editor ở một tenant thành quyền sửa ở tenant khác.
- **Áp dụng sai combining algorithm:** cho một rule Permit vượt lệnh cấm bắt buộc vì dùng `permit-overrides` ngoài chủ đích.
- **Phụ thuộc vào thứ tự rule không được quản lý:** một policy mới đưa lên đầu khiến `first-applicable` thay đổi quyền ngoài dự kiến.
- **Có rule `Deny` nhưng quên PEP:** endpoint/worker vẫn thực thi vì không gọi policy engine.
- **Ghi `Permit` là hoàn tất nghiệp vụ:** log sai khi transaction hoặc worker thất bại.
- **Không có default deny:** action mới hoặc resource mới vô tình mở quyền truy cập.
- **Cache quyết định thiếu subject/action/resource/tenant:** tái sử dụng `Permit` cho yêu cầu khác.
- **Cho evaluator chạy mã tùy ý trong rule:** biến policy thành bề mặt thực thi mã và khó kiểm soát thay đổi.

## 14. Bài tập thực hành

Ứng dụng quản lý đơn hàng có các yêu cầu:

- Role `sales` trong tenant được xem đơn hàng của tenant mình.
- Role `manager` trong tenant được cập nhật đơn hàng chưa khóa.
- Không người dùng nào được cập nhật đơn hàng của tenant khác.
- Đơn hàng đã `archived` thì không được cập nhật, kể cả manager.
- Mọi action chưa được khai báo đều bị từ chối.

Hãy thiết kế các rule `Permit` và `Deny` có target, condition, effect rõ ràng, chọn combining algorithm và giải thích lựa chọn đó. Sau đó xét các yêu cầu: manager cập nhật đơn chưa khóa; manager cập nhật đơn đã lưu trữ; manager của tenant B cập nhật đơn tenant A; sales đọc đơn của tenant mình; và yêu cầu cập nhật khi không lấy được thuộc tính `archived`.

**Gợi ý đánh giá:** Với `deny-overrides`, một `Deny` cấm cập nhật đơn đã lưu trữ phải thắng `Permit` theo role manager. Cùng tenant vẫn là điều kiện cần, còn thuộc tính `archived` không xác định phải chặn cập nhật. Cần kiểm quyền tại server và ràng buộc tenant khi tải đơn, không chỉ ghi ra JSON policy.

## 15. Checklist áp dụng

Trước khi phát hành một policy language mới hoặc sửa các rule hiện có, xác nhận:

1. Mỗi rule có target, condition và effect `Permit`/`Deny` rõ ràng, dùng thuộc tính từ nguồn đáng tin cậy.
2. `NotApplicable` và `Indeterminate` có cách xử lý được định nghĩa, an toàn và được kiểm thử.
3. Combining algorithm được lựa chọn công khai, đặc biệt khi có mâu thuẫn Permit/Deny.
4. Mặc định từ chối khi không có căn cứ Permit hợp lệ; không bỏ qua các nghĩa vụ bắt buộc.
5. Tenant, quyền đối tượng, action và trạng thái resource đều được kiểm tra tại server, kể cả ở worker hoặc endpoint nội bộ.
6. Có policy revision, audit quyết định, test thay đổi quyền và biện pháp rollback khi phát hành sai.
7. Test tiêu cực xác minh rằng thao tác bị chặn **không gây thay đổi dữ liệu hoặc rò rỉ tài nguyên**.

Hiểu đúng `Permit` và `Deny` giúp lập trình viên biến yêu cầu bảo mật thành chính sách có thể đọc, đánh giá và kiểm thử. Sự an toàn đến từ **ngữ nghĩa nhất quán**, **dữ liệu tin cậy**, **thuật toán kết hợp được xác định rõ** và **thực thi quyết định tại server** cho đúng chủ thể, hành động, tài nguyên và ngữ cảnh.
