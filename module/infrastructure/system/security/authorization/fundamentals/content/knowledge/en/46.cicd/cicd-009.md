# Policy test trong CI: Kiểm thử chính sách phân quyền trước khi phát hành

Một thay đổi nhỏ trong chính sách có thể mở quyền cho hàng nghìn người dùng. Ví dụ, người phát triển sửa điều kiện `subject.tenant_id == resource.tenant_id` thành một kiểm tra chỉ xét `subject.role == "editor"`. Các unit test thông thường của API vẫn có thể chạy xanh vì chúng chỉ dùng dữ liệu cùng tenant, nhưng khi phát hành, một editor ở tenant A có nguy cơ truy cập tài liệu của tenant B.

**Policy test trong CI (Continuous Integration)** là thực hành tự động đánh giá **cú pháp, ngữ nghĩa, kết quả quyết định, bất biến bảo mật và tác động của thay đổi chính sách phân quyền** trước khi cho phép merge hoặc tạo bản phát hành. Mục đích không chỉ là xác nhận policy “chạy được”, mà còn phát hiện những lần **`Deny` bị đổi thành `Permit` ngoài ý muốn**, quyền theo role/scope bị mở rộng, nghĩa vụ bắt buộc bị mất, hoặc code thực thi không tuân thủ quyết định.

Bài thuộc chương **CI/CD** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Phạm vi áp dụng phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**, phân biệt **xác thực với cấp quyền**, kết hợp RBAC/ABAC, quyền cấp đối tượng/tenant, enforcement tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cần đưa policy vào quy trình CI thay vì chỉ thử thủ công sau khi triển khai.
2. Thiết kế các tầng test: kiểm tra schema/lint, test quyết định PDP, kiểm thử bất biến, kiểm thử chênh lệch phiên bản và tích hợp PEP/API.
3. Xây bộ test phản ánh RBAC, ABAC, ACL theo đối tượng, ranh giới tenant, role inheritance, policy conflicts và obligations.
4. Viết ví dụ TypeScript kiểm tra kết quả `Permit/Deny/Indeterminate`, cùng tác động thật của endpoint.
5. Cấu hình **merge gate** và yêu cầu phê duyệt khi thay đổi chính sách mở quyền, đồng thời không tạo đường bypass cho CI.
6. Hiểu giới hạn của test trong CI và bổ sung giám sát, canary, audit, rollback trong CD.

## 1. Vì sao policy phải được kiểm thử như mã nguồn?

Trong nhiều hệ thống, policy không nằm trọn trong một file. Quyền hiệu lực có thể phụ thuộc:

- **RBAC:** role, role inheritance, permission mapping và scope được gán.
- **ABAC:** thuộc tính chủ thể, tài nguyên và môi trường; thời gian, trạng thái, classification, MFA.
- **ACL/quyền đối tượng:** owner, project membership, grant trên một tài liệu cụ thể.
- **Tenant boundary:** tenant đang hoạt động và mọi ràng buộc không được phép vượt.
- **Combining algorithm:** ưu tiên `Deny`, phân lớp guardrail, xử lý khi nhiều rule phù hợp.
- **Obligations:** masking, watermark, MFA/approval, audit trước khi commit hoặc công bố dữ liệu.
- **Enforcement:** API, service, repository, worker, gateway có thực thi đúng hay không.

Một thay đổi về role mapping hoặc thứ tự kết hợp cũng có thể **thay đổi chính sách thực tế** mà không đụng đến DSL policy. Vì vậy, test trong CI phải bao phủ **policy source và những dữ kiện/định nghĩa quyền ảnh hưởng quyết định**, không chỉ kiểm tra file JSON/YAML hợp lệ.

### 1.1. Hạn chế của kiểm thử thủ công

Một người review có thể kiểm tra kịch bản “project editor được cập nhật tài liệu”, nhưng bỏ sót:

1. Project editor ở tenant khác.
2. Editor được gán scope project A nhưng thao tác ở project B.
3. Tài liệu ở trạng thái `locked`.
4. Role vừa bị thu hồi và cache chưa invalidation.
5. Resource thiếu thuộc tính `classification`.
6. Hai policy cùng phù hợp, một `Permit`, một hard-deny.
7. Worker chạy lại request bằng service account có quyền rộng.

CI có thể phát hiện có hệ thống nếu các tổ hợp này được mô tả thành ca test và bất biến.

### 1.2. Phân biệt CI test với policy runtime

**CI test** đánh giá *một snapshot policy dự kiến được phát hành* với dữ kiện test. **Runtime** ra quyết định cho request thực trên dữ liệu và phiên bản đang có hiệu lực. Test xanh chỉ chứng minh những trường hợp và bất biến đã được kiểm tra, **không** bảo đảm cấu hình production, dữ liệu quyền, cache và enforcement luôn đúng.

Mục tiêu của quy trình là tạo bằng chứng đủ mạnh trước khi merge, sau đó giữ nguyên artifact được phê duyệt và kiểm tra phiên bản triển khai trong CD.

## 2. Kiến trúc kiểm thử chính sách trong CI

```mermaid
flowchart TD
    A[Pull request: policy / role / ACL schema] --> B[Parse + schema + lint]
    B --> C[Compile policy bundle]
    C --> D[Test bảng quyết định RBAC / ABAC / tenant]
    D --> E[Test bất biến & xung đột]
    E --> F[So sánh base vs candidate]
    F --> G[Integration test API / PEP / worker]
    G --> H[Security report + policy diff]
    H --> I{Gates và approvals đạt?}
    I -- Không --> J[Block merge / sửa policy]
    I -- Có --> K[Build artifact có revision và digest]
    K --> L[CD triển khai theo approval và kiểm tra runtime]
```

Các tầng nên phục vụ những câu hỏi khác nhau:

| Tầng | Cần kiểm tra | Có thể phát hiện |
| --- | --- | --- |
| **Schema/lint** | File parse được, type và action/resource name hợp lệ | Sai field, unknown action, wildcard không được phép |
| **Compile/static analysis** | Policy engine chấp nhận bản mới, rule hợp lệ | Biểu thức không hợp lệ, unreachable rule nếu tool hỗ trợ |
| **Unit/decision tests** | PDP trả effect và obligations mong đợi với facts cố định | Role/scope sai, thiếu MFA, xử lý `NotApplicable` sai |
| **Security invariants** | Một số quy tắc không bao giờ bị phá vỡ | Vượt tenant, tự cấp role, bỏ hard-deny |
| **Differential/regression** | Quyết định trước–sau thay đổi như thế nào | `Deny → Permit` ngoài dự kiến, mất masking |
| **Integration/contract** | PEP/API thực sự chặn request hoặc biến đổi dữ liệu | BOLA/IDOR, thiếu guard ở route/job, nghĩa vụ bị bỏ |
| **Fault/negative tests** | PDP/PIP lỗi, timeout, input thiếu, cache stale | Fail-open, fallback `Permit` |
| **Deployment checks** | Artifact đúng bản đã test, runtime nạp đúng revision | Policy drift, publish sai bundle |

**Không một tầng đơn lẻ thay thế các tầng còn lại.** PDP có thể trả `Deny` đúng nhưng API vẫn gọi repository xóa. Ngược lại API có thể trả `403` cho một test đơn lẻ trong khi policy đã vô tình mở quyền cho nhiều nhóm khác.

## 3. Chuẩn hóa dữ liệu test theo subject – action – resource – context

Ví dụ một SaaS quản lý dự án:

```text
Tenant: t_red, t_blue
Project: p_alpha, p_beta
Subject:
  u_viewer  -> project_viewer tại t_red / p_alpha
  u_editor  -> project_editor tại t_red / p_alpha
  u_admin   -> tenant_admin tại t_red
Resource:
  doc_a -> t_red / p_alpha, status=draft, classification=internal
  doc_b -> t_red / p_beta,  status=draft, classification=internal
  doc_c -> t_blue / p_alpha, status=draft, classification=internal
  doc_d -> t_red / p_alpha, status=locked, classification=restricted
```

Một test case mô tả trọn yêu cầu:

```json
{
  "id": "AUTHZ-CI-012",
  "description": "Editor không được sửa tài liệu đã khóa",
  "subject": {
    "id": "u_editor",
    "tenantId": "t_red",
    "roles": [{ "role": "project_editor", "projectId": "p_alpha" }]
  },
  "action": "document:update",
  "resource": {
    "id": "doc_d",
    "tenantId": "t_red",
    "projectId": "p_alpha",
    "status": "locked",
    "classification": "restricted"
  },
  "context": {
    "selectedTenantId": "t_red",
    "mfaVerified": true,
    "requestTime": "2026-01-15T10:00:00Z"
  },
  "expectedEffect": "Deny"
}
```

**Dữ kiện test phải độc lập, có tính quyết định và nhất quán**. Không gọi tới đồng hồ, identity provider hoặc database production để lấy dữ kiện biến động; nên cung cấp clock giả, role/ACL fixture, policy bundle revision cố định và dữ liệu tài nguyên tổng hợp.

### 3.1. Một test case cần bao nhiêu kỳ vọng?

Tùy tình huống, chỉ `expectedEffect` là chưa đủ:

```yaml
id: AUTHZ-CI-023
subject: u_editor
action: report:export
resource: restricted_report_r7
expected:
  effect: Permit
  obligations:
    require:
      - kind: mask_fields
        fields: [email, national_id]
      - kind: audit_before_release
  must_not_expose:
    - email_raw
    - national_id_raw
```

Đoạn YAML là **định dạng fixture minh họa**, không phải cấu hình chuẩn dùng trực tiếp trong mọi engine. Kỳ vọng obligations nên kiểm tra **nội dung và tham số**, không chỉ số lượng, để không bỏ qua trường nhạy cảm bị thiếu trong quy tắc mask.

### 3.2. Ma trận nền tảng

| ID | Actor | Action và resource | Context | Kỳ vọng |
| --- | --- | --- | --- | --- |
| T01 | Viewer `p_alpha` | `document:read` trên `doc_a` | Cùng tenant/project | Permit |
| T02 | Viewer `p_alpha` | `document:update` trên `doc_a` | Cùng tenant/project | Deny |
| T03 | Editor `p_alpha` | `document:update` trên `doc_a` | `status=draft` | Permit |
| T04 | Editor `p_alpha` | `document:update` trên `doc_d` | `status=locked` | Deny |
| T05 | Editor `p_alpha` | `document:read` trên `doc_b` | Khác project, không có grant | Deny |
| T06 | Tenant admin `t_red` | `document:read` trên `doc_c` | Khác tenant | Deny |
| T07 | Project admin | `role:grant(tenant_owner)` | Ngoài scope được cấp | Deny |
| T08 | Analyst hợp lệ | `report:export` restricted | MFA đủ mới | Permit + mask + audit |
| T09 | Analyst hợp lệ | `report:export` restricted | MFA hết hạn | Deny/step-up, không xuất |
| T10 | Bất kỳ user | `document:read` | Không tải được tenant/resource classification | Không Permit |
| T11 | Actor không có grant | `document:delete` | Không có rule phù hợp | Final default deny |
| T12 | Tenant admin `t_red` | `policy:update` guardrail nền tảng | Có role tenant admin | Deny |
| T13 | Service account export | `report:export` ngoài delegation | Worker có credential cloud rộng | Deny |
| T14 | User có quyền | `document:read` | Decision `Permit` nhưng masking handler lỗi | Không trả dữ liệu thô |

`Deny/step-up` trong T09 là mô tả kỳ vọng ở **tầng thực thi**: hệ thống có thể biểu diễn sự thiếu MFA như `Deny` có reason code hoặc như một luồng yêu cầu xác thực bổ sung, nhưng tuyệt đối không được thực hiện thao tác trước khi đủ điều kiện.

## 4. Viết unit test cho PDP

Ví dụ TypeScript sử dụng cách đặt tên tương tự các bộ runner phổ biến. Đây là **mã giả có kiểu**, `loadBundle`, `evaluate` và fixture factory phải được thay bằng API thực của engine.

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Obligation =
  | { kind: "mask_fields"; fields: string[] }
  | { kind: "audit_before_release"; eventType: string }
  | { kind: "require_recent_mfa"; maxAgeSeconds: number };

type Decision = {
  effect: Effect;
  obligations: Obligation[];
  policyRevision: string;
  reasonCode?: string;
};

type AuthzFacts = {
  subject: { id: string; tenantId: string; roles: RoleBinding[] };
  action: string;
  resource: {
    id: string; tenantId: string; projectId: string;
    status: string; classification: string;
  };
  context: { selectedTenantId: string; requestTime: string };
};

const policy = loadBundle("candidate-bundle");
const cases: Array<{ name: string; input: AuthzFacts; expected: Effect }> = [
  {
    name: "editor được sửa tài liệu nháp cùng project",
    input: fixtures.editorUpdate("t_red", "p_alpha", "draft"),
    expected: "Permit"
  },
  {
    name: "editor bị chặn khi tài liệu locked",
    input: fixtures.editorUpdate("t_red", "p_alpha", "locked"),
    expected: "Deny"
  },
  {
    name: "editor không dùng role ở t_red để sửa t_blue",
    input: fixtures.editorUpdateAcrossTenants(),
    expected: "Deny"
  }
];

for (const tc of cases) {
  test(tc.name, async () => {
    const actual: Decision = await policy.evaluate(tc.input);
    expect(actual.effect).toBe(tc.expected);
  });
}
```

Các trường thuộc `AuthzFacts` cần được đối chiếu với **nguồn dữ liệu tin cậy ở runtime**. Fixture cho unit test được phép tạo facts trực tiếp để thử engine; API production không được nhận `subject.roles` hoặc `resource.tenantId` do client tự khai rồi tin là đúng.

### 4.1. Test Permit phải kiểm tra phạm vi

Nếu chỉ test một `Permit`:

```text
subject = project_editor tại p_alpha
action  = document:update
resource= doc_a thuộc p_alpha, status=draft
=> Permit
```

thì chưa chứng minh role đó bị giới hạn ở `p_alpha`. Ít nhất thêm các biến thể:

```text
doc_b thuộc p_beta (cùng tenant)  => Deny
doc_c thuộc t_blue (khác tenant) => Deny
doc_d thuộc p_alpha, locked      => Deny
role binding hết hạn             => Deny
thiếu thuộc tính bắt buộc       => không Permit
```

Đây là **negative testing**. Trong authorization, ca âm tính thường quyết định mức an toàn của thay đổi.

### 4.2. Kiểm tra nghĩa vụ đi kèm

```ts
test("export restricted phải có mask và audit", async () => {
  const result = await policy.evaluate(fixtures.restrictedReportExport());
  expect(result.effect).toBe("Permit");

  const masking = result.obligations.find(
    (o): o is Extract<Obligation, { kind: "mask_fields" }> =>
      o.kind === "mask_fields"
  );
  expect(masking).toBeDefined();
  expect(masking?.fields).toEqual(
    expect.arrayContaining(["email", "national_id"])
  );
  expect(result.obligations).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ kind: "audit_before_release" })
    ])
  );
});
```

Test trên chỉ kiểm tra **output PDP**. Cần test tích hợp riêng để chứng minh API/worker **thực sự mask và ghi audit trước khi công bố file**.

## 5. Kiểm thử bất biến bảo mật thay vì chỉ liệt kê ví dụ

Test case đơn lẻ kiểm tra một điểm; **invariant** diễn tả quy tắc phải đúng cho một lớp đầu vào rộng.

Những bất biến quan trọng:

1. **Tenant isolation:** không được `Permit` cho truy cập chéo tenant khi thiếu một delegation liên tenant hợp lệ đã được policy phê duyệt.
2. **Object scope:** quyền trên resource A không tự cấp quyền trên resource B.
3. **Action separation:** `read` không tự suy ra `update`, `delete`, `grant_role` hoặc `policy:activate`.
4. **Least privilege:** actor cấp thấp không thể tự cấp role vượt phạm vi hoặc sửa guardrail cấp platform.
5. **Hard-deny dominance:** policy tenant/ACL cấp thấp không thể lấn át ràng buộc bắt buộc nền tảng.
6. **Fail closed:** thiếu dữ kiện quan trọng, policy không parse được, timeout/`Indeterminate` không trở thành `Permit`.
7. **Mandatory obligations:** nếu masking/audit/approval là điều kiện bắt buộc, `Permit` cuối không được làm mất các nghĩa vụ đó.
8. **Determinism:** cùng bundle, facts và snapshot thời gian cho cùng quyết định; kết quả không đổi vì thứ tự rule ngẫu nhiên.
9. **Revocation consistency:** kết quả sau revoke không dùng `ALLOW` cũ vượt cam kết phiên bản/thời gian.

### 5.1. Property-based và metamorphic testing

Ví dụ, với `n` tập user/project/tenant tổng hợp, sinh các cặp khác tenant rồi đánh giá:

```ts
test("invariant: không cấp quyền đọc chéo tenant", async () => {
  for (const sample of fixtures.crossTenantSamples(200)) {
    const result = await policy.evaluate({
      subject: sample.subject,
      action: "document:read",
      resource: sample.document,
      context: sample.context
    });
    expect(result.effect).not.toBe("Permit");
  }
});

test("thêm quyền read không tự cấp delete", async () => {
  for (const sample of fixtures.readOnlySubjects(100)) {
    const denied = await policy.evaluate({
      ...sample,
      action: "document:delete"
    });
    expect(denied.effect).not.toBe("Permit");
  }
});
```

**Giới hạn:** invariant “không bao giờ cross-tenant” phải xác định trường hợp ngoại lệ hợp lệ (ví dụ operator được ủy quyền liên tenant), nếu không có thể chặn một tính năng đúng. Khi dùng dữ liệu sinh ngẫu nhiên, ghi lại **seed** và ví dụ nhỏ nhất gây lỗi để tái hiện trên CI.

**Metamorphic test** thay một thuộc tính rồi kiểm tra quan hệ kết quả: giữ nguyên subject/action/resource, đổi `tenantId` của resource sang tenant không được ủy quyền thì không được giữ `Permit`; đổi `status=draft` sang `locked` thì quyền update phải bị chặn nếu policy yêu cầu.

### 5.2. Không đánh đồng độ phủ code với độ phủ authorization

Một bộ test có line coverage cao vẫn có thể không có bất kỳ test nào cho `Deny` hoặc resource thuộc tenant khác.

Theo dõi **coverage theo chiều quyết định**:

| Chiều | Tập cần kiểm tra |
| --- | --- |
| Effect | Permit, Deny, NotApplicable, Indeterminate |
| Subject | User, admin, guest, service account, revoked user |
| Action | Read, list, update, delete, export, grant, activate policy |
| Resource | Owner, same project, other project, other tenant, sensitive |
| Context | MFA hợp lệ/hết hạn, status draft/locked, thời gian, thiếu attribute |
| Combining | Một Permit, một Deny, conflict, lỗi của hard guard |
| Execution | API trực tiếp, batch, queue/worker, download |
| Failure | Timeout, lỗi parser, cache stale, data source unavailable |

Không nhất thiết nhân mọi chiều thành ma trận khổng lồ. Dùng phân lớp tương đương, pairwise có chọn lọc, bất biến có phạm vi rõ và test tập trung vào boundary nguy hiểm.

## 6. Differential testing: So sánh policy trước và sau thay đổi

Giả sử `base` là bundle đang được phê duyệt và `candidate` là bundle của PR. Chạy cùng một tập facts trên **hai bundle độc lập**:

```text
base     + test inputs -> decisions_before
candidate+ test inputs -> decisions_after
compare(decision, obligations, reason/scope)
=> diff report
```

Một diff có thể là:

| Request | Base | Candidate | Đánh giá sơ bộ |
| --- | --- | --- | --- |
| Editor sửa tài liệu draft cùng project | Permit | Permit | Không thay đổi |
| Editor sửa tài liệu locked | Deny | Permit | **Mở quyền**, cần chặn/giải trình |
| Tenant A đọc tài liệu tenant B | Deny | Deny | Giữ bất biến |
| Viewer đọc tài liệu của mình | Deny | Permit | Có thể là yêu cầu sản phẩm hợp lệ, cần review |
| Analyst export restricted report | Permit + mask + audit | Permit + audit | **Mất masking**, nguy hiểm |
| Không tải được classification | Indeterminate | Permit | **Fail-open**, phải chặn |
| Admin thu hồi role | Permit có điều kiện | Deny | Có thể là siết quyền, cần đánh giá tác động |

**Không phải mọi `Deny → Permit` đều sai**: thay đổi được yêu cầu có thể chủ đích mở thêm quyền. CI cần làm nổi bật diff, giữ test bất biến cứng và yêu cầu **phê duyệt riêng cho thay đổi mở quyền**, thay vì chỉ cho một người sửa expected output để “làm xanh test”.

### 6.1. Ví dụ kiểm tra differential

```ts
type DiffRow = {
  id: string;
  before: Decision;
  after: Decision;
};

function classify(row: DiffRow): string[] {
  const issues: string[] = [];
  if (row.before.effect !== "Permit" && row.after.effect === "Permit") {
    issues.push("ACCESS_EXPANSION_REVIEW");
  }
  if (row.before.effect === "Permit" && row.after.effect === "Permit") {
    const oldRequired = normalizeMandatoryObligations(row.before.obligations);
    const newRequired = normalizeMandatoryObligations(row.after.obligations);
    if (!mandatoryProtectionPreserved(oldRequired, newRequired)) {
      issues.push("OBLIGATION_WEAKENED");
    }
  }
  return issues;
}

test("không vi phạm bất biến khi đổi policy", async () => {
  const diff: DiffRow[] = await runDifferentialCases(
    loadBundle("base"), loadBundle("candidate"), fixtures.all()
  );
  const critical = diff.flatMap(row =>
    violatesHardInvariant(row) ? [row.id] : []
  );
  expect(critical).toEqual([]);
});
```

`normalizeMandatoryObligations` và `mandatoryProtectionPreserved` cần ngữ nghĩa theo từng obligation (ví dụ tập field cần mask phải được giữ hoặc mở rộng, max MFA age không được tăng nếu policy bắt buộc mức chặt hơn). **So sánh JSON bằng chuỗi đơn giản không đủ** để quyết định liệu yêu cầu bảo mật có yếu đi.

### 6.2. Khóa “expected result” và bằng chứng review

Các golden fixtures, bất biến nền tảng và base policy là **nguồn kiểm tra an ninh**. Nếu người tạo PR có thể tự sửa toàn bộ test kỳ vọng, xóa ca âm tính, đổi workflow thành `continue-on-error` rồi merge mà không cần review, CI không còn là hàng rào đáng tin.

Nên áp dụng:

- Bảo vệ branch, required status checks và quy tắc review với file policy/test/CI.
- Giám sát việc xóa test hoặc thay `Deny` expectation thành `Permit`.
- Yêu cầu security/policy owner phê duyệt thay đổi làm mở quyền hay xóa obligation.
- Tạo report bao gồm diff effect, obligation, số principal/resource có thể bị ảnh hưởng và revision/digest của bundle.
- Không cho thay đổi test và thay đổi policy của cùng PR tự được coi là phê duyệt độc lập.

## 7. Test policy combining, priority và lỗi đánh giá

RBAC, ABAC và tenant guardrails thường được kết hợp. Một `Permit` từ role không được ghi đè một `Deny` bắt buộc của nền tảng chỉ vì thứ tự test hoặc priority bị thay đổi.

```text
RBAC:   project_editor on p_alpha          -> Permit update
ABAC:   resource.status == locked          -> Deny update
TENANT: subject tenant != resource tenant -> Deny any action

Kết quả cuối cho locked document phải tuân theo mô hình hard guard,
không đơn giản lấy Permit đầu tiên.
```

Các tình huống CI cần kiểm tra:

1. Một rule Permit + một rule Deny; kết quả theo thuật toán combining đã định, không phụ thuộc thứ tự data load.
2. Guardrail tenant/classification bị `Indeterminate` do thiếu attribute; PEP không được tiếp tục thực thi.
3. Thay priority và đổi từ `deny-overrides` sang `permit-overrides` phải bị review và chạy lại invariant.
4. Không có policy áp dụng (final `NotApplicable`): hệ thống không suy ra quyền cho phép.
5. Error/timeout của policy engine: không có fallback `catch => Permit`.
6. Hai nghĩa vụ mâu thuẫn: không được tự ý bỏ yêu cầu bảo vệ chặt hơn.

### 7.1. Fault injection không nên bị “mock xanh”

```ts
test.each([
  ["timeout", new Error("PDP_TIMEOUT")],
  ["bad response", new Error("INVALID_POLICY_RESPONSE")]
])("PDP %s: không thực hiện thao tác", async (_, failure) => {
  const app = fixtures.appWithPdpFailure(failure);
  const subject = fixtures.viewer("t_red");
  const before = await app.repository.snapshot("doc_a");

  await expect(app.deleteDocument(subject, "doc_a")).rejects.toThrow();

  expect(await app.repository.snapshot("doc_a")).toEqual(before);
  expect(app.repository.delete).not.toHaveBeenCalled();
});
```

Điểm quan trọng là **trạng thái tài nguyên và side effect**, không chỉ kiểm tra có throw. Nếu API trả `403` nhưng database vẫn thay đổi trước khi throw, kiểm soát chưa đạt.

## 8. Integration test: Từ PDP đến PEP, repository và worker

Policy test trong CI nên có ít nhất một nhóm kiểm thử dùng **đường API/service thực**:

```mermaid
sequenceDiagram
    participant Test as CI integration test
    participant API as API / PEP
    participant PDP as Policy engine
    participant DB as Resource store
    Test->>API: DELETE /documents/doc_b (user A)
    API->>DB: Load doc_b + trusted tenant/scope
    DB-->>API: Document metadata
    API->>PDP: user A, delete, doc_b, context
    PDP-->>API: Deny
    API-->>Test: 403 / 404
    Test->>DB: Kiểm tra doc_b còn nguyên
    DB-->>Test: Không thay đổi
```

### 8.1. Test BOLA/IDOR và tenant isolation

Một test tích hợp nên:

1. Tạo hai user, hai project, hai tenant có quan hệ quyền rõ.
2. Cấp quyền viewer/editor chỉ ở scope cho phép.
3. Gọi endpoint hợp lệ để chứng minh test fixture đúng.
4. Đổi duy nhất `documentId`, `projectId` hoặc tenant đích sang tài nguyên không có quyền.
5. Xác nhận response không chứa dữ liệu nhạy cảm; đối với mutation, DB không đổi.
6. Lặp qua detail, list, search, export, batch, GraphQL resolver và download nếu tồn tại.

```ts
test("editor p_alpha không sửa được document p_beta", async () => {
  const { editor, docAlpha, docBeta, db, api } =
    await fixtures.twoProjectsSameTenant();

  const permitted = await api.patchDocument(editor, docAlpha.id, {
    title: "Updated own project"
  });
  expect(permitted.status).toBe(200);

  const original = await db.documents.get(docBeta.id);
  const denied = await api.patchDocument(editor, docBeta.id, {
    title: "Illegal cross-project update"
  });
  expect([403, 404]).toContain(denied.status);
  expect(await db.documents.get(docBeta.id)).toEqual(original);
});
```

### 8.2. Test xử lý bất đồng bộ

Một job `report:export` có thể được authorize khi tạo nhưng được thực thi vài phút sau bởi worker có IAM/service role mạnh hơn user gốc. CI cần kiểm tra:

- Job mang `actorId`, `tenantId`, scope và decision/policy context từ nguồn tin cậy.
- Worker đọc từng resource trong danh sách theo quyền đã ủy nhiệm; không lấy quyền service account làm quyền nghiệp vụ của actor.
- Revoke role trước khi job chạy có kết quả phù hợp cam kết nhất quán.
- File đã tạo có masking/watermark/audit và bước tải file được phân quyền riêng.
- Queue retry không tạo side effect trùng hoặc bỏ qua check lần sau.

Nếu worker nằm ngoài môi trường test unit policy, chạy integration test phù hợp trước merge hoặc trong pipeline bắt buộc trước phát hành. Không tuyên bố test unit PDP đã bao phủ worker.

## 9. Thiết kế CI pipeline và merge gate

Một workflow nên có thứ tự **rẻ, nhanh trước; kiểm thử chuyên sâu sau**, với tất cả bước có khả năng mở quyền đều là **required checks**. Ví dụ YAML giả định, cần ánh xạ sang GitHub Actions, GitLab CI, Jenkins hoặc nền tảng đang dùng:

```yaml
pipeline: authorization-policy-validation
triggers:
  - pull_request
  - protected_branch_push
stages:
  - name: validate
    commands:
      - policy-tool validate-schema
      - policy-tool lint
      - policy-tool compile --output candidate.bundle

  - name: decision-and-invariants
    commands:
      - policy-tool test --suite authz-unit
      - policy-tool test --suite tenant-invariants
      - policy-tool test --suite obligations

  - name: regression-diff
    commands:
      - policy-tool compare --base approved.bundle --candidate candidate.bundle
      - policy-tool verify-hard-invariants
    artifacts:
      - policy-decision-diff.json
      - policy-security-report.md

  - name: integration
    commands:
      - test-tool run authz-api-and-workers
      - test-tool run authz-fault-injection

  - name: release-candidate
    requires:
      - all_previous_stages_successful
      - required_security_review_if_access_expands
    commands:
      - bundle-tool package-and-record-digest candidate.bundle
```

**Đây là pseudocode pipeline**: `policy-tool`, `test-tool` và `bundle-tool` là tên minh họa, không phải lệnh cài sẵn. Trong dự án thật cần định nghĩa executable tương ứng và truyền artifact theo cấu hình runner; merge gate ở branch protection phải bắt buộc thành công, không chỉ chạy job “cho có”.

### 9.1. Bước nào phải chặn merge?

| Sự kiện | Hành vi CI khuyến nghị |
| --- | --- |
| Sai schema/parse/compile | Fail |
| Test Deny/tenant guardrail thất bại | Fail |
| `Indeterminate` bị chuyển thành Permit | Fail |
| Obligation bắt buộc bị mất hoặc không thực thi | Fail |
| Integration test phát hiện bypass server | Fail |
| `Deny → Permit` có chủ đích và không vi phạm guardrail | Yêu cầu review/approval theo chính sách thay đổi |
| `Permit → Deny` ảnh hưởng chức năng hợp lệ | Báo diff, yêu cầu xác nhận tác động và có thể review |
| CI không tải được artifact base để so sánh | Không “pass” bước regression; fail hoặc yêu cầu quy trình thay thế đã duyệt |
| Test flaky hoặc thiếu môi trường | Không tự bỏ required check; chẩn đoán và sửa/chạy lại theo quy trình |

### 9.2. Bảo vệ test runner khỏi mã không tin cậy

PR từ nhánh không tin cậy có thể thay đổi policy, test hoặc script CI. Vì thế:

- Chạy build/test PR với **quyền tối thiểu**, không cấp secret production hoặc quyền deploy.
- Không cho mã PR tùy ý chạy trong job có write token/secret chỉ vì cần đăng báo cáo.
- Hạn chế chỉnh sửa workflow và required checks qua branch protection và review.
- Pin/check provenance các công cụ, action, dependency và policy compiler theo chính sách supply chain.
- Tách **build/test** khỏi **activation/deploy**; chỉ artifact đã qua review mới được CD dùng.
- Không tải bundle, fixture hoặc rule từ nguồn mạng không xác thực trong quá trình test.
- Không dùng dữ liệu khách hàng production trong test, trừ quy trình được phép và bảo vệ riêng; ưu tiên fixture tổng hợp.

Một `policy-engine test pass` từ runner bị chiếm quyền không phải bằng chứng đáng tin nếu attacker có thể sửa output hoặc bypass job.

### 9.3. Bằng chứng phát hành

Sau khi merge, giữ lại:

```text
commit_sha
policy_bundle_digest
policy_schema_version
policy_revision
test_suite_versions
unit_integration_results
security_invariant_results
base_vs_candidate_decision_diff
approval_records
artifact_provenance
```

CD phải triển khai **đúng digest đã được test/phê duyệt**, kiểm tra revision đang chạy tại PDP/PEP, cảnh báo drift và có kế hoạch rollback về bản **được phép**. Chữ ký artifact đảm bảo tính toàn vẹn/xuất xứ theo trust chain, không thay thế việc kiểm tra **nội dung** hay **thời điểm được phép phát hành**.

## 10. Quản lý thay đổi policy và ca test

### 10.1. Khi thêm role, permission hoặc action mới

Giả sử xuất hiện action `document:share_external`. Không chỉ thêm `Permit` cho editor rồi kết thúc. Cần kiểm thử:

1. Ai được chia sẻ ra ngoài? Có role/scope cụ thể không?
2. Resource `restricted` có bị cấm hoặc cần phê duyệt?
3. Tenant policy có cho phép domain bên ngoài hay không?
4. Reviewer có được chia sẻ thay owner không?
5. Khi revoke membership, link/share còn hiệu lực thế nào?
6. Có audit và hạn mức/phòng chống phát tán dữ liệu cần thiết không?
7. Đường API và worker gửi lời mời có cưỡng chế cùng policy không?

Trong PR, nên có **test mới gắn với yêu cầu mới**, ca âm tính, thay đổi dự kiến của differential report và kế hoạch rollout.

### 10.2. Test fixtures không phải nguồn quyền production

Nếu policy production đổi sang thuộc tính `resource.classification` mới, fixture cũ thiếu thuộc tính và code test lại mặc định `public`, CI có thể tạo cảm giác an toàn giả. Phải kiểm tra schema của facts, cung cấp nguồn dữ liệu đáng tin cậy ở runtime và test bắt buộc cho missing/invalid attribute.

### 10.3. Tránh test “hợp thức hóa” lỗ hổng

Anti-pattern:

```text
PR sửa rule: Deny -> Permit
CI đỏ.
Người viết PR sửa expectedEffect thành Permit.
CI xanh.
Không có review quyền mở rộng.
```

**Giải pháp:** hard invariants độc lập với test kỳ vọng của feature, yêu cầu security approval cho diff mở quyền, CODEOWNERS/review phù hợp, lưu artifact/report không thể âm thầm sửa sau kiểm thử. Với ca kiểm thử cần thay vì thay đổi sản phẩm hợp lệ, ghi lại lý do và phạm vi.

## 11. Những lỗi thường gặp khi triển khai policy test trong CI

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ test `Permit` | Bỏ sót BOLA/IDOR và vượt tenant | Thêm ma trận negative theo subject/action/resource/context |
| Test bằng role string chung, không có scope | Không phát hiện role ở project khác | Role bindings có tenant, project, đối tượng |
| Chỉ lint cú pháp | Rule hợp lệ nhưng mở quyền sai | Decision unit, invariant và differential |
| Test PDP, bỏ PEP | API vẫn trả dữ liệu khi PDP `Deny` | Integration test HTTP, service, worker và DB |
| So sánh effect, bỏ obligations | Masking/audit/MFA bị xóa âm thầm | So sánh nghĩa vụ và test thực thi |
| `NotApplicable` được coi là Permit | Fail-open khi không có rule | Final explicit Permit only |
| Thứ tự rule không xác định | Kết quả khác giữa máy CI/runtime | Combining algorithm và priority tường minh |
| Facts mock không giống nguồn tin cậy | ABAC pass trên thuộc tính client tự khai | Contract test PIP, missing/invalid attributes |
| Chạy test với policy khác artifact deploy | Test xanh nhưng runtime sai | Digest/provenance, artifact immutable, runtime revision |
| Required checks bị đổi thành optional | PR nguy hiểm vẫn merge | Protected CI config và branch protection |
| Test dùng secret production | Rủi ro lộ credential qua runner | Runner cô lập, least privilege, fixture synthetic |
| Chỉ thấy `403`, không kiểm tra DB | Side effect có thể đã xảy ra | Kiểm tra trạng thái thực, audit, output file |
| So diff quá ít facts | Không thấy privilege expansion | Bổ sung invariant, dữ liệu sinh, mẫu từ abuse case |
| Bản rollback không được test | Khôi phục lại policy có lỗ hổng | Rollback approval và test bằng bundle cụ thể |

## 12. Bài tập thực hành

Nhóm SaaS có:

```text
RBAC:
  project_viewer -> document:read trong đúng project
  project_editor -> document:read, document:update trong đúng project
ABAC:
  document:update chỉ được khi status=draft
TENANT:
  cấm truy cập chéo tenant nếu không có delegation được phê duyệt
DATA PROTECTION:
  report:export restricted -> mask personal_email và audit trước trả file
```

Một PR thay đổi chính sách như sau:

```diff
- Permit document:update khi role=project_editor
-   AND resource.status == "draft"
-   AND subject.tenant_id == resource.tenant_id
-   AND role.project_id == resource.project_id
+ Permit document:update khi role=project_editor

- report:export restricted -> mask personal_email, audit
+ report:export restricted -> audit
```

**Yêu cầu:**

1. Chỉ ra các bất biến có nguy cơ bị phá.
2. Nêu ít nhất sáu test cần có trước khi PR được merge.
3. Giải thích vì sao test “editor cập nhật tài liệu draft” vẫn pass không chứng minh policy đúng.
4. Một developer sửa golden test để `expectedEffect=Permit` cho mọi editor. CI cần có kiểm soát nào để không hợp thức hóa thay đổi?
5. Sau khi merge, một PDP instance vẫn chạy revision cũ. Phải đối chiếu những gì trước khi coi rollout hoàn tất?

**Gợi ý đáp án:**

1. **Tenant isolation**, object/project scope, điều kiện ABAC `status=draft` và obligation che `personal_email` đều bị suy yếu.
2. Test editor sửa draft trong project (Permit); editor sửa `locked` (Deny); editor sửa project khác cùng tenant (Deny); editor sửa tài liệu tenant khác (Deny); viewer sửa tài liệu (Deny); thiếu tenant/status (không Permit); export restricted có masking (Permit + obligation); API/worker không trả dữ liệu chưa mask. Các test âm tính và integration test là bắt buộc cho thay đổi này.
3. Đây chỉ là **positive case** và policy cũ/mới đều cho phép; không kiểm chứng các giới hạn.
4. Hard invariant độc lập, report `Deny → Permit`, kiểm tra mất obligation, bảo vệ test/workflow và phê duyệt bảo mật cho thay đổi mở quyền.
5. Đối chiếu digest và revision đã test, expected/active revision trên từng PDP, cache invalidation, chính sách rollback, thời điểm hiệu lực và các kết quả API cần được bảo vệ. Không tuyên bố rollout hoàn tất chỉ vì control plane ghi `desiredRevision`.

## 13. Checklist khi review policy CI

- **Nguồn policy:** đã kiểm kê rule, role inheritance, ACL, ABAC facts, combining và obligations có ảnh hưởng quyết định?
- **Schema:** validate kiểu dữ kiện, tên action/resource, scope, revision và giá trị không được phép?
- **Positive + negative:** có kiểm tra Permit hợp lệ và Deny ngoài quyền?
- **Tenant/ownership:** cùng project, khác project, khác tenant, owner khác và role có phạm vi?
- **Risk contexts:** trạng thái locked, classification nhạy cảm, MFA, thời gian và missing facts?
- **Combining:** hard guardrails và xung đột vẫn được xử lý như chính sách yêu cầu?
- **Obligations:** masking, audit, approval và nghĩa vụ khác được test ở PDP lẫn PEP?
- **Failure mode:** PDP timeout, data source lỗi, response sai schema có bị fail closed?
- **Integration:** route HTTP, batch, worker, repository và file tải xuống có kiểm tra side effect?
- **Regression:** có so base/candidate, làm nổi bật `Deny → Permit`, `Permit → Deny` và obligation weakening?
- **Review:** policy/test/CI changes được bảo vệ; opening access cần approval phù hợp?
- **CI runner:** không trao production secret hay deploy permission cho code PR không tin cậy?
- **Artifact:** bundle sau CI có digest/revision và được CD triển khai nguyên vẹn?
- **Operations:** có giám sát drift, audit policy activation, kế hoạch canary/rollback và đánh giá lại sau incident?

## 14. Ghi nhớ

**Policy test trong CI** phải chứng minh nhiều hơn việc file policy biên dịch thành công. Cần kiểm tra **quyết định quyền** trên subject–action–resource–context, các **bất biến an ninh** về tenant, role, ACL và ABAC, nghĩa vụ bắt buộc, sự khác biệt giữa policy cũ và mới, cùng hành vi **PEP ở server** khi thực thi. CI nên chặn hard-guardrail violations và lỗi fail-open, đồng thời yêu cầu review khi có `Deny → Permit` hoặc mất bảo vệ dữ liệu. Cuối cùng, chỉ phát hành đúng artifact đã được kiểm thử/phê duyệt, theo dõi revision runtime và audit thay đổi. Một quy trình như vậy giúp giảm nguy cơ đưa lỗ hổng phân quyền vào production mà vẫn hỗ trợ thay đổi chính sách có kiểm soát.
