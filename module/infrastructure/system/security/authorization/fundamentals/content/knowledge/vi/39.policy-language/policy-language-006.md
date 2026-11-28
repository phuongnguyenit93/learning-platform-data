# Context matcher — Khớp điều kiện ngữ cảnh trong ngôn ngữ chính sách

> **Chương:** Policy language  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nền tảng phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Một người dùng có vai trò `analyst` và được phép xem báo cáo trong tenant của mình. Nhưng báo cáo được gắn nhãn `restricted`, yêu cầu xác thực đa yếu tố gần đây và mục đích sử dụng đã được phê duyệt trước khi xuất. Hệ thống phải đánh giá **ngữ cảnh của chính yêu cầu đang diễn ra**, bên cạnh vai trò và quyền trên báo cáo. Thành phần xác định những điều kiện ngữ cảnh có được thỏa mãn hay không gọi là **context matcher**.

Ví dụ: An có `reports:export`, thuộc `tenant_A` và được phân công khu vực Nam. Khi An xuất `report_57` lúc 09:00 từ phiên có MFA mới xác thực 2 phút trước, policy có thể cho phép. Nếu cùng người đó gửi lại yêu cầu sau khi MFA đã quá hạn hoặc không có phê duyệt hợp lệ, hệ thống phải từ chối. Trong cả hai trường hợp, danh tính và role đều giống nhau; **context thay đổi khiến quyết định phân quyền khác nhau**.

Bài học tập trung vào cách **mô hình hóa, triển khai, kiểm thử và quản trị context matcher** trong ngôn ngữ chính sách, sao cho điều kiện được thực thi nhất quán tại server và không bị client giả mạo.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa context matcher và phân biệt nó với xác thực danh tính, kiểm tra scope/role, quyền cấp đối tượng và quyết định allow/deny cuối cùng.
2. Xây dựng ngữ cảnh đã được chuẩn hóa từ các nguồn đáng tin cậy: phiên xác thực, thời gian máy chủ, metadata tài nguyên, trạng thái phê duyệt và hạ tầng.
3. Sử dụng các toán tử khớp ngữ cảnh như so sánh bằng, tập hợp, khoảng thời gian, mức độ xác thực, điều kiện mục đích và điều kiện mạng.
4. Thiết kế hành vi **fail-closed** khi thiếu thuộc tính, sai kiểu, hết hạn hoặc không xác minh được nguồn dữ liệu.
5. Kết hợp các điều kiện theo logic AND/OR có kiểm soát, đảm bảo **tenant, ACL và quyền hành động** vẫn là ranh giới bắt buộc.
6. Kiểm thử các trường hợp ngữ cảnh bị giả mạo, điều kiện ranh giới, TOCTOU, cache và khác biệt giữa các điểm thực thi chính sách.

## 2. Context matcher là gì?

Trong mô hình phân quyền, một yêu cầu thường được mô tả như sau:

```text
(subject, action, resource, context) -> authorization decision
```

- **Subject:** người dùng hoặc service principal đã được xác thực, gồm ID, tenant, vai trò, nhóm và các thuộc tính tin cậy.
- **Action:** hành động đang được yêu cầu, ví dụ `reports:read`, `reports:export`, `roles:assign`.
- **Resource:** đối tượng hoặc nhóm dữ liệu đích, gồm ID, tenant sở hữu, owner, ACL và nhãn phân loại.
- **Context:** thông tin bổ sung cần thiết để đánh giá request tại thời điểm diễn ra, ví dụ MFA còn mới không, thời điểm truy cập, trạng thái mục đích được phê duyệt, mức rủi ro hoặc loại phiên.

**Context matcher** là biểu thức hoặc hàm đánh giá một hay nhiều điều kiện trên context, có thể kết hợp với thuộc tính subject và resource. Kết quả cơ bản là `match` hoặc `no match`; một policy engine có thể dùng thêm trạng thái `indeterminate` cho lỗi hoặc thuộc tính không xác định.

```text
matchContext(
  context.mfaAgeSeconds <= 300
  AND context.purposeApproved == true
  AND context.requestTime thuộc khung giờ cho phép
)
```

Trong mô hình đơn giản, **matcher đúng chỉ nghĩa là điều kiện ngữ cảnh được đáp ứng**, không tự cấp quyền trên tài nguyên. Quyết định cuối cùng phải đánh giá đủ subject, action, resource, context và quy tắc kết hợp allow/deny.

| Cơ chế | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Ai đang gọi, bằng phương thức nào? | `user_42` đã xác thực |
| Scope/token check | Token được cấp để gọi hành động nào? | Có `reports:export` |
| RBAC/ABAC | Chủ thể có quyền nghiệp vụ và thuộc tính phù hợp? | Role `analyst`, region `VN-SOUTH` |
| Object/tenant check | Chủ thể có được thao tác đúng đối tượng này? | Report thuộc tenant A, ACL cho phép |
| **Context matcher** | Yêu cầu hiện tại có đáp ứng điều kiện môi trường/nghiệp vụ? | MFA vừa xác thực, phê duyệt chưa hết hạn |
| Policy decision | Tổng hợp các điều kiện thành allow/deny | Từ chối khi thiếu bất kỳ điều kiện bắt buộc |

### 2.1. Ngữ cảnh khác thuộc tính cố định thế nào?

Một số thuộc tính có thể tồn tại lâu dài nhưng vẫn được đưa vào context theo mô hình engine cụ thể. Cần phân định rõ **nguồn, thời hạn hiệu lực và cách sử dụng**:

| Thuộc tính | Nguồn thường gặp | Tính biến động |
|---|---|---|
| `subject.roles` | Hệ thống quản lý quyền | Thay đổi khi cấp/thu hồi role |
| `resource.classification` | Metadata của tài nguyên | Thay đổi khi phân loại lại |
| `context.requestTime` | Đồng hồ đáng tin cậy của server | Thay đổi liên tục |
| `context.mfaAuthenticatedAt` | Phiên đã xác thực/identity provider | Hết hiệu lực theo chính sách |
| `context.purposeApproval` | Bản ghi phê duyệt đã xác minh | Có thể hết hạn/thu hồi |
| `context.networkZone` | Gateway/hạ tầng nhận diện mạng đáng tin | Thay đổi theo kết nối |
| `context.riskLevel` | Dịch vụ đánh giá rủi ro | Có thể cập nhật theo từng request |
| `context.tenantActive` | Trạng thái tenant trong hệ thống | Có thể bị khóa bất kỳ lúc nào |

Không có quy ước bắt buộc rằng tất cả thông tin động phải nằm trong `context`. Điều quan trọng trong thiết kế policy language là **ngữ nghĩa từng trường phải được định nghĩa rõ và người duyệt có thể biết nó đến từ đâu**.

## 3. Ngữ cảnh phải đến từ nguồn đáng tin cậy

Sai lầm phổ biến là cho client gửi thẳng thuộc tính rồi dùng làm căn cứ cho phép:

```json
{
  "reportId": "report_57",
  "tenantId": "tenant_A",
  "mfaPassed": true,
  "purposeApproved": true,
  "networkZone": "corporate"
}
```

Các trường `mfaPassed`, `purposeApproved` và `networkZone` trong body **chỉ là lời khai của client**. Kẻ tấn công có thể sửa chúng thành `true` hoặc `corporate`. Tương tự, `tenantId` không được coi là bằng chứng subject thuộc tenant đó.

Một hệ thống an toàn cần xây dựng *trusted context* ở server:

1. **Xác minh danh tính/token:** kiểm tra issuer, audience, chữ ký hoặc introspection, hạn sử dụng và trạng thái phiên theo mô hình hệ thống.
2. **Lấy subject và tenant:** từ danh tính đã xác thực kết hợp nguồn quyền hiện hành; không lấy role hoặc tenant tin cậy từ tham số tự khai.
3. **Tải resource thật:** đọc metadata, tenant sở hữu, ACL, phân loại và các thuộc tính có liên quan.
4. **Tạo thời điểm quyết định:** dùng đồng hồ server hoặc nguồn thời gian nhất quán đã chọn; không tin timestamp client gửi làm thời gian hiện tại.
5. **Xác minh MFA:** lấy thời điểm/phương thức xác thực từ phiên hoặc identity provider đáng tin cậy; tự tính tuổi MFA.
6. **Xác minh phê duyệt/mục đích:** tra cứu bản ghi phê duyệt, gắn với đúng subject, action, resource, tenant và thời hạn.
7. **Xác định điều kiện mạng/rủi ro:** chỉ tin dữ liệu đã được gateway hoặc dịch vụ đáng tin xác thực và truyền an toàn.
8. **Chuẩn hóa kiểu dữ liệu:** đơn vị thời gian, enum, định dạng IP, ID và giá trị trống trước khi đưa vào policy engine.

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Server xác minh token và session]
    B --> C[Tải subject, tenant và resource từ nguồn tin cậy]
    C --> D[Thu thập thời gian, MFA, approval, network/risk]
    D --> E[Chuẩn hóa và kiểm tra tính hợp lệ của context]
    E --> F{Thiếu dữ liệu bắt buộc hoặc nguồn lỗi?}
    F -->|Có| G[Từ chối an toàn, audit]
    F -->|Không| H[PDP kiểm tra scope, RBAC/ABAC, ACL, context matcher]
    H --> I{Allow?}
    I -->|Không| G
    I -->|Có| J[PEP áp phạm vi và trả dữ liệu/thực hiện hành động]
```

### 3.1. Cẩn trọng với header, IP và proxy

Địa chỉ IP nguồn ở socket có thể là IP của reverse proxy. Các header như `X-Forwarded-For` có thể bị client giả mạo nếu ingress không loại bỏ/ghi đè header không đáng tin. Muốn dùng điều kiện “chỉ từ mạng công ty”, phải xác định rõ danh sách **trusted proxies** và cơ chế lấy client IP đúng theo topology thực tế.

Không kiểm tra IP bằng cách `startsWith("10.")` hay so chuỗi với CIDR. Hãy dùng thư viện xử lý IPv4/IPv6 và CIDR đã được kiểm chứng, chuẩn hóa địa chỉ, xử lý proxy chain và tin cậy thông tin mạng chỉ trong giới hạn được thiết kế. Network location cũng không phải bằng chứng thay thế MFA hay ACL.

### 3.2. Thời gian và múi giờ

Nếu có điều kiện giờ làm việc, cần quy định dùng múi giờ nào (`Asia/Ho_Chi_Minh`, UTC hoặc múi giờ của tenant), xử lý ngày nghỉ, giờ mùa hè khi áp dụng và thời điểm qua nửa đêm. So sánh timestamp dạng chuỗi tự do dễ gây lỗi; nên dùng giá trị thời gian đã chuẩn hóa và thư viện timezone phù hợp.

```text
Quy tắc nghiệp vụ: chỉ được xuất từ 09:00 đến trước 18:00,
ngày làm việc, theo múi giờ được chính sách chỉ định.
```

Một timestamp do client gửi như `2026-11-28T09:30:00+07:00` có thể hữu ích để ghi thông tin mong muốn, nhưng **không nên dùng làm thời gian hiện tại đáng tin** khi đánh giá điều kiện truy cập.

## 4. Các toán tử context matcher thường dùng

Ngôn ngữ chính sách có thể hỗ trợ các toán tử khác nhau. Bảng dưới mô tả ngữ nghĩa mong muốn, không phải cú pháp chung cho mọi engine.

| Kiểu điều kiện | Ví dụ | Cần làm rõ |
|---|---|---|
| **Equal / Not equal** | `authLevel == "phishing-resistant"` | So khớp enum, xử lý giá trị thiếu |
| **Membership** | `networkZone in ["corp", "vpn"]` | Nguồn xác minh zone, tập cho phép |
| **Set contains / subset** | `requestedRegions ⊆ allowedRegions` | Kiểm tra mọi phần tử, tránh điều kiện “có ít nhất một” sai |
| **Numeric range** | `riskScore <= 20` | Đơn vị, khoảng đóng/mở, điểm rủi ro có đáng tin không |
| **Time interval** | `now < approvalExpiresAt` | So sánh từ server, dấu bằng tại ranh giới |
| **Recency** | `0 <= now - mfaAt <= 300s` | Không chấp nhận MFA trong tương lai hoặc quá cũ |
| **CIDR match** | `clientIp ∈ trustedNetworks` | IPv4/IPv6, chain proxy, thư viện chuẩn |
| **String/enum match** | `purpose == "finance_review"` | Canonical value, không chỉ kiểm tra text client khai |
| **Presence/validity** | `approval != null AND approval.valid` | Thiếu dữ liệu phải dẫn tới kết quả xác định |
| **Logical AND/OR/NOT** | `mfaFresh AND approvedPurpose` | Ưu tiên toán tử và quy tắc gộp, tránh OR nới quyền |

### 4.1. Phân biệt “tồn tại” và “có giá trị hợp lệ”

Một trường có mặt không có nghĩa nó thỏa điều kiện:

```json
{
  "mfaAuthenticatedAt": "",
  "purposeApproval": {"status": "approved", "expiresAt": null}
}
```

Nếu matcher chỉ kiểm tra `purposeApproval != null`, yêu cầu có thể được cho phép dù phê duyệt không có thời hạn hoặc không gắn với report cụ thể. Cần xác minh đủ actor, tenant, resource, action, trạng thái, thời hạn và thu hồi.

Với `null`, sai kiểu, enum lạ, giá trị thời gian không parse được hoặc service nguồn lỗi, policy phải có quyết định xác định. Đối với điều kiện bắt buộc, lựa chọn an toàn là **không match và từ chối**; đừng coi thuộc tính thiếu là điều kiện “không áp dụng” nếu nó là ràng buộc truy cập.

### 4.2. Tập hợp và điều kiện danh sách

Giả sử An được xuất dữ liệu hai khu vực `VN-SOUTH` và `VN-CENTRAL`. Yêu cầu xuất ba khu vực, gồm cả `VN-NORTH`, phải bị chặn nếu chính sách yêu cầu *toàn bộ tập yêu cầu nằm trong tập được cấp*:

```text
allowedRegions   = {VN-SOUTH, VN-CENTRAL}
requestedRegions = {VN-SOUTH, VN-NORTH}

requestedRegions subsetOf allowedRegions = FALSE
requestedRegions intersects allowedRegions = TRUE
```

Dùng `intersects` thay cho `subsetOf` sẽ vô tình cho phép yêu cầu vượt quyền. Một hệ thống có thể chọn thu hẹp bộ lọc về giao tập hợp nếu hợp đồng API quy định rõ, nhưng phải thông báo phạm vi thực tế, bảo vệ cột/dòng và không âm thầm xuất dữ liệu vượt phạm vi.

## 5. Kết hợp context matcher với RBAC, ABAC và tenant

Bối cảnh ví dụ:

- An thuộc `tenant_A`, role `analyst`, được phụ trách khu vực Nam.
- Report `report_57` thuộc `tenant_A`, gắn nhãn `restricted`.
- Hành động `reports:export` chỉ dành cho analyst có `reports:export`.
- Với `restricted`, yêu cầu MFA trong 5 phút gần nhất và có phê duyệt xuất cho đúng báo cáo.
- Tenant hoặc resource không khớp phải luôn bị từ chối.

Một biểu thức policy ở mức ý tưởng:

```text
ALLOW reports:export
IF subject.active
AND subject.hasPermission("reports:export")
AND resource.tenantId == subject.tenantId
AND resource.id is covered by subject's ACL
AND requestedRegions subsetOf subject.allowedRegions
AND (
    resource.classification != "restricted"
    OR (context.mfaFresh AND context.approvalValidForThisExport)
)
```

Nhánh `OR` chỉ làm **ngoại lệ cho điều kiện bổ sung của tài nguyên không nhạy cảm**; nó không được bỏ qua các ranh giới tenant, ACL, permission và scope phía ngoài.

Ví dụ **sai**:

```text
ALLOW IF subject.role == "analyst"
      OR (resource.tenantId == subject.tenantId
          AND context.mfaFresh)
```

Khi subject có role `analyst`, toàn bộ điều kiện tenant và MFA ở nhánh bên phải bị bỏ qua. Đây là kiểu lỗi logic cần kiểm tra kỹ khi review biểu thức matcher nhiều toán tử.

### 5.1. Phân biệt điều kiện cần và điều kiện đủ

`context.mfaFresh == true` có thể là **điều kiện cần** để xuất dữ liệu nhạy cảm, nhưng không phải điều kiện đủ. Người dùng ở tenant khác dù có MFA mới vẫn không được xuất report. Tương tự, có `reports:export` trong access token không đủ nếu user không được cấp quyền ở cấp đối tượng.

Có thể diễn tả quyết định theo những “cửa” bắt buộc:

```text
allow =
    validIdentityAndToken
AND authorizedAction
AND authorizedObjectAndTenant
AND authorizedDataScope
AND requiredContextMatches
AND noDenyRuleApplies
```

Khi engine hỗ trợ nhiều rule, cần cấu hình rõ quy tắc kết hợp (deny overrides, first applicable hoặc ngữ nghĩa khác). Không suy luận rằng engine tự “ưu tiên deny” nếu chưa xác minh tài liệu và cấu hình của engine đó.

## 6. Biểu diễn matcher trong policy language

Một matcher có thể được viết bằng DSL, JSON/YAML hay mã trong policy engine. Hãy đảm bảo quy tắc đủ tường minh để người triển khai và người duyệt cùng hiểu.

Ví dụ **ngôn ngữ mô tả minh họa**, không phải cú pháp có thể chạy trực tiếp bằng OPA, Cedar hay một engine bất kỳ:

```yaml
policyId: restricted-report-export
version: 3
effect: allow
action: reports:export
resourceType: report
conditions:
  all:
    - field: subject.active
      operator: eq
      value: true
    - field: subject.tenantId
      operator: equalsField
      otherField: resource.tenantId
    - field: subject.permissions
      operator: contains
      value: reports:export
    - field: request.regions
      operator: subsetOfField
      otherField: subject.allowedRegions
    - field: resource.acl
      operator: grants
      subjectField: subject.id
    - any:
        - field: resource.classification
          operator: neq
          value: restricted
        - all:
            - field: context.mfaAgeSeconds
              operator: range
              min: 0
              max: 300
            - field: context.approvalValid
              operator: eq
              value: true
obligations:
  auditDecision: true
  maxExportRows: 100000
```

Trong một hệ thống cụ thể phải định nghĩa ít nhất:

1. **Schema và kiểu:** `subject.permissions` là set/string array; `context.mfaAgeSeconds` là số không âm; `approvalValid` là boolean đã xác minh ở server.
2. **Toán tử:** `subsetOfField` dùng ngữ nghĩa tập hợp, `equalsField` so hai trường theo kiểu tương thích, `range` quy định ranh giới có bao gồm hay không.
3. **Giá trị thiếu/sai kiểu:** policy từ chối, log lý do an toàn; không tự chuyển chuỗi bất kỳ thành `true`.
4. **Ràng buộc truy cập thuộc tính:** policy chỉ được đọc những thuộc tính đã chuẩn hóa được cho phép, không tùy ý gọi nguồn không đáng tin.
5. **Quy tắc tổng hợp:** nhóm `all` là AND, `any` là OR; deny và lỗi được xử lý thống nhất.
6. **Nghĩa vụ thực thi:** nếu decision cho phép kèm `maxExportRows`, PEP/worker phải áp hạn mức; không được chỉ đọc kết quả boolean.

Một policy as code dễ review cần có version, chủ sở hữu, giải thích mục đích của matcher, bảng test dương/âm và trường hợp chính sách bị thay đổi.

## 7. Ví dụ TypeScript: context matcher có kiểu và thất bại an toàn

Đoạn dưới là ví dụ gần với mã ứng dụng, giúp tách **việc thu thập ngữ cảnh tin cậy** khỏi **hàm so khớp thuần (pure matcher)**. Nó không phải code hoàn chỉnh cho một framework hoặc policy engine.

```ts
type Action = "reports:read" | "reports:export";
type Classification = "internal" | "restricted";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<Action>;
  allowedRegions: ReadonlySet<string>;
};

type Report = {
  id: string;
  tenantId: string;
  regionId: string;
  classification: Classification;
  allowedSubjects: ReadonlySet<string>;
};

type Approval = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: Action;
  expiresAtMs: number;
  revoked: boolean;
};

type VerifiedContext = {
  observedAtMs: number;       // Server clock
  mfaAuthenticatedAtMs: number | null;
  approval: Approval | null;  // Đã tải từ approval store tin cậy
  networkZone: "corp" | "external" | "unknown";
};

type Decision =
  | { allow: false; reason: string }
  | {
      allow: true;
      scope: { tenantId: string; regionIds: readonly string[] };
      obligations: { audit: true; maxRows: number };
    };

function isMfaFresh(
  context: VerifiedContext,
  maxAgeMs: number
): boolean {
  const at = context.mfaAuthenticatedAtMs;
  if (at === null || !Number.isFinite(at)) return false;
  if (!Number.isFinite(context.observedAtMs)) return false;

  const age = context.observedAtMs - at;
  return age >= 0 && age <= maxAgeMs;
}

function approvalMatches(
  subject: Subject,
  report: Report,
  action: Action,
  context: VerifiedContext
): boolean {
  const approval = context.approval;
  if (!approval || approval.revoked) return false;

  return approval.subjectId === subject.id &&
    approval.tenantId === subject.tenantId &&
    approval.resourceId === report.id &&
    approval.action === action &&
    Number.isFinite(approval.expiresAtMs) &&
    context.observedAtMs < approval.expiresAtMs;
}

function evaluateReportPolicy(
  subject: Subject,
  action: Action,
  report: Report,
  context: VerifiedContext
): Decision {
  // Chặn chủ thể/tài nguyên không hợp lệ trước khi áp các nhánh cho phép.
  if (!subject.active) {
    return { allow: false, reason: "inactive_subject" };
  }
  if (subject.tenantId !== report.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!subject.permissions.has(action)) {
    return { allow: false, reason: "missing_permission" };
  }
  if (!report.allowedSubjects.has(subject.id)) {
    return { allow: false, reason: "missing_object_grant" };
  }
  if (!subject.allowedRegions.has(report.regionId)) {
    return { allow: false, reason: "outside_region_scope" };
  }
  if (!Number.isFinite(context.observedAtMs)) {
    return { allow: false, reason: "invalid_context_time" };
  }

  // Quy tắc minh họa: chỉ export dữ liệu restricted mới cần context mạnh.
  if (action === "reports:export" &&
      report.classification === "restricted") {
    if (!isMfaFresh(context, 5 * 60 * 1000)) {
      return { allow: false, reason: "mfa_not_fresh" };
    }
    if (!approvalMatches(subject, report, action, context)) {
      return { allow: false, reason: "approval_missing_or_expired" };
    }
    if (context.networkZone !== "corp") {
      return { allow: false, reason: "network_requirement" };
    }
  }

  return {
    allow: true,
    scope: {
      tenantId: subject.tenantId,
      regionIds: [report.regionId]
    },
    obligations: { audit: true, maxRows: action === "reports:export" ? 100000 : 100 }
  };
}
```

Đây là chính sách ví dụ: trong sản phẩm thực tế, yêu cầu mạng công ty và hạn mức sẽ do chủ sở hữu dữ liệu quyết định. `networkZone` chỉ đáng tin khi được sinh từ hạ tầng mạng có kiểm soát; không được lấy trực tiếp từ JSON body hoặc header do client tự gửi.

### 7.1. Tại sao matcher phải có kiểm tra biên?

Hàm `isMfaFresh` từ chối `mfaAuthenticatedAtMs` thiếu, sai kiểu, `NaN` hoặc nằm ở tương lai so với thời điểm quyết định. Nó phân biệt rõ biên `age = 300000ms` được cho phép theo ví dụ (`<=`), còn `age = 300001ms` bị từ chối.

Hàm `approvalMatches` so sánh đủ subject, tenant, resource, action, thời hạn và trạng thái thu hồi. Nếu chỉ kiểm tra `approval != null`, phê duyệt xuất `report_1` có thể bị dùng lại cho `report_57` hoặc cho user khác.

Việc đưa `observedAtMs` làm đầu vào giúp kiểm thử deterministic. Tuy nhiên, **chỉ server được tạo thời gian này trong môi trường thật**; injection thời gian giả chỉ dành cho test hoặc một cơ chế clock nội bộ đáng tin.

### 7.2. Gắn matcher vào server endpoint

```ts
async function exportReport(authenticatedUserId: string, reportId: string) {
  const subject = await loadAuthenticatedSubject(authenticatedUserId);
  const report = await loadReportWithinTenant(subject.tenantId, reportId);
  if (!report) throw new HttpError(404, "Report not found");

  const context: VerifiedContext = await buildVerifiedContext({
    subject,
    report,
    action: "reports:export",
    nowMs: Date.now()
  });

  const decision = evaluateReportPolicy(
    subject, "reports:export", report, context
  );
  await auditDecision(subject, "reports:export", report, decision);

  if (!decision.allow) throw new HttpError(403, "Access denied");

  // Worker phải thực thi scope và các obligations, đánh giá lại khi cần.
  return enqueueExportJob({
    subjectId: subject.id,
    reportId: report.id,
    scope: decision.scope,
    maxRows: decision.obligations.maxRows
  });
}
```

`buildVerifiedContext` phải tải/xác minh trạng thái MFA, phê duyệt và mạng từ nguồn tin cậy; nếu nguồn bắt buộc bị lỗi thì từ chối an toàn. Với job chạy nền, một quyết định khi nhận yêu cầu không đủ để chứng minh quyền còn hiệu lực tại thời điểm worker thực thi hoặc người dùng tải tệp. Worker/endpoint tải cần chính sách đánh giá lại tương ứng.

Đối với danh sách nhiều tài nguyên, context matcher chỉ giúp xác nhận các điều kiện chung; PEP còn phải đảm bảo truy vấn lọc theo tenant, quyền trên từng hàng và phạm vi cột. Không chạy truy vấn toàn tenant rồi dựa vào client tự ẩn bản ghi trái phép.

## 8. Trạng thái match, no match và indeterminate

Một policy language đủ chặt cần định nghĩa cách xử lý khi điều kiện không thể đánh giá:

| Tình trạng | Ví dụ | Cách xử lý an toàn cho điều kiện bắt buộc |
|---|---|---|
| **Match** | MFA trong 5 phút, approval còn hạn | Tiếp tục đánh giá các điều kiện còn lại |
| **No match** | MFA đã hết hạn hoặc zone không cho phép | Từ chối theo rule hiện hành |
| **Missing attribute** | Không có `mfaAuthenticatedAt` | Từ chối hoặc yêu cầu xác minh lại |
| **Type error** | `mfaAuthenticatedAt="yesterday"` | Từ chối; ghi lỗi cấu hình/ngữ cảnh |
| **Provider unavailable** | Dịch vụ phê duyệt không truy cập được | Fail-closed, không biến “không biết” thành “đã duyệt” |
| **Conflict** | Một rule allow và một rule deny cùng áp dụng | Áp dụng thuật toán kết hợp đã thiết kế và kiểm thử |
| **Policy evaluation error** | Expression lỗi hoặc tham chiếu field không tồn tại | Không tự fallback về allow |

Nếu engine có trạng thái `indeterminate`, cần định nghĩa cách PEP chuyển nó thành phản hồi an toàn. Đối với dữ liệu nhạy cảm, một kết quả không xác định **không được mặc định là allow**. Các màn hình có thể đưa ra thông báo cần xác minh lại, nhưng đó là xử lý trải nghiệm; quyết định quyền trong request hiện tại vẫn phải bị chặn.

## 9. Quy tắc về thời gian, trạng thái động và TOCTOU

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi ngữ cảnh thay đổi sau lần kiểm tra nhưng trước lúc thao tác thật sự diễn ra:

1. 09:00 — An được phê duyệt xuất report và matcher trả `match`.
2. 09:01 — Người duyệt thu hồi phê duyệt; export job vẫn trong hàng đợi.
3. 09:02 — Worker tạo tệp từ quyết định lưu lúc 09:00.
4. 09:05 — An tải tệp nếu endpoint tải chỉ kiểm tra `job.ready`.

Cách xử lý phụ thuộc chính sách, nhưng với hành động nhạy cảm, thường cần **đánh giá lại các điều kiện ngữ cảnh quan trọng tại thời điểm worker chạy và tại thời điểm tải**. Những phê duyệt được phép tồn tại độc lập qua thời gian phải được mô hình hóa như một ủy quyền có phạm vi, thời hạn và khả năng thu hồi rõ ràng; không sử dụng boolean `approved` cũ vô thời hạn.

Không nên cache quyết định `allow` lâu hơn hạn của điều kiện ngữ cảnh mà nó phụ thuộc. Ví dụ MFA còn 20 giây thì một cache quyết định chỉ hợp lệ trong tối đa 20 giây theo ràng buộc đó; nếu approval hết hạn sớm hơn, phải lấy mốc sớm hơn. Ngay cả TTL ngắn cũng không bảo đảm thu hồi tức thì khi phê duyệt bị hủy giữa chừng; cần versioning, invalidation hoặc đánh giá lại từ nguồn tin cậy theo yêu cầu nhất quán.

Khi rủi ro, mạng hoặc phân loại tài nguyên có thể thay đổi nhanh, cần quyết định có nên cache matcher hay không. Quy tắc đơn giản cho trường hợp rủi ro cao là **đánh giá ngữ cảnh mới tại mỗi hành động nhạy cảm**, chấp nhận chi phí kiểm tra để bảo vệ dữ liệu.

## 10. Kiểm thử context matcher

Kiểm thử phải bao phủ cả logic thuần, nguồn cung cấp context và điểm thực thi trên server.

### 10.1. Ma trận kiểm thử tối thiểu

| Ca thử | Ngữ cảnh/điều kiện | Kết quả mong đợi |
|---|---|---|
| Đầy đủ quyền và context hợp lệ | User có ACL, tenant đúng, MFA mới, approval đúng report, mạng cho phép | Allow đúng phạm vi |
| MFA vắng mặt | `mfaAuthenticatedAtMs = null` | Deny export restricted |
| MFA quá cũ | Tuổi 301 giây, ngưỡng 300 giây | Deny |
| MFA vừa đúng ranh giới | Tuổi chính xác 300 giây | Match theo quy ước `<=` của ví dụ |
| MFA trong tương lai | Timestamp MFA lớn hơn `now` | Deny |
| Timestamp sai kiểu/không hữu hạn | `NaN`, chuỗi thay số | Deny, ghi lỗi phù hợp |
| Phê duyệt của user khác | `approval.subjectId` không khớp | Deny |
| Phê duyệt cho resource khác | `approval.resourceId` không khớp | Deny |
| Phê duyệt cho hành động khác | Approval cho `read`, request `export` | Deny |
| Phê duyệt hết hạn | `now >= expiresAt` | Deny |
| Phê duyệt bị thu hồi | `approval.revoked = true` | Deny |
| Giả mạo approval trong body | Client gửi `purposeApproved: true` | Không có tác dụng cấp quyền |
| Giả mạo header mạng | Client tự gửi `X-Forwarded-For` giả | Không tạo `networkZone=corp` đáng tin |
| Token scope đủ nhưng tenant khác | Report thuộc tenant B, subject thuộc A | Deny bất kể MFA mới |
| Role đủ nhưng thiếu ACL | Analyst tenant A chưa được cấp object | Deny |
| Yêu cầu tập vùng vượt quyền | Có một vùng nằm ngoài danh sách được phép | Deny yêu cầu vượt scope |
| Dịch vụ phê duyệt không hoạt động | Không xác minh được approval | Fail-closed |
| Context cache còn cũ | Approval bị thu hồi sau lần cache trước | Deny theo cam kết thu hồi |
| Job chạy muộn | MFA/approval hết hạn trước worker thực thi | Worker đánh giá lại, không tạo dữ liệu trái phép |
| Policy thay đổi | Phiên bản matcher mới yêu cầu điều kiện khác | PEP/PDP dùng phiên bản đúng, cache cũ không vượt quyền |
| Report không nhạy cảm | Rule không yêu cầu MFA bổ sung cho loại internal | Chỉ cho phép khi tenant, permission và ACL đủ |

### 10.2. Ví dụ unit test với thời gian cố định

```ts
const NOW = Date.parse("2026-11-28T09:00:00Z");

const subject: Subject = {
  id: "user_42",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["reports:export"]),
  allowedRegions: new Set(["VN-SOUTH"])
};
const report: Report = {
  id: "report_57",
  tenantId: "tenant_A",
  regionId: "VN-SOUTH",
  classification: "restricted",
  allowedSubjects: new Set(["user_42"])
};
const validContext: VerifiedContext = {
  observedAtMs: NOW,
  mfaAuthenticatedAtMs: NOW - 120000,
  networkZone: "corp",
  approval: {
    subjectId: "user_42",
    tenantId: "tenant_A",
    resourceId: "report_57",
    action: "reports:export",
    expiresAtMs: NOW + 3600000,
    revoked: false
  }
};

describe("restricted report export context matcher", () => {
  it("allow khi mọi điều kiện đúng", () => {
    expect(evaluateReportPolicy(subject, "reports:export", report, validContext).allow)
      .toBe(true);
  });

  it("deny khi MFA quá 5 phút", () => {
    const context = { ...validContext, mfaAuthenticatedAtMs: NOW - 301000 };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });

  it("deny khi approval chỉ dành cho report khác", () => {
    const context = {
      ...validContext,
      approval: { ...validContext.approval!, resourceId: "report_999" }
    };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });

  it("deny bất kể context nếu report nằm ở tenant khác", () => {
    const otherTenant = { ...report, tenantId: "tenant_B" };
    expect(evaluateReportPolicy(subject, "reports:export", otherTenant, validContext).allow)
      .toBe(false);
  });

  it("deny khi zone không còn được xác minh", () => {
    const context = { ...validContext, networkZone: "unknown" as const };
    expect(evaluateReportPolicy(subject, "reports:export", report, context).allow)
      .toBe(false);
  });
});
```

Test trên minh họa đúng hàm ở mục 7. Trong triển khai thực tế, cần thêm integration test chứng minh `buildVerifiedContext` chỉ sử dụng dữ liệu server/issuer/gateway đã xác minh và API **thực sự gọi PEP**, bởi unit test matcher không phát hiện được đường gọi API bỏ qua kiểm tra quyền.

Các test concurrency nên thay đổi approval hoặc ACL ngay trong lúc một job chuẩn bị chạy; kiểm tra rằng dữ liệu kết quả và đường tải vẫn được bảo vệ theo chính sách đã công bố.

## 11. Review và audit các thay đổi context matcher

Một matcher mới có thể mở rộng hoặc thu hẹp quyền trên nhiều tài nguyên cùng lúc. Vì vậy, việc thay đổi điều kiện cần được quản lý như một thay đổi chính sách:

1. **Giải thích mục đích:** điều kiện mới bảo vệ rủi ro gì và tác động đến ai?
2. **Lập ma trận trước–sau:** request nào chuyển từ deny sang allow hoặc ngược lại; có ảnh hưởng tenant khác không?
3. **Xác minh nguồn thuộc tính:** ai chịu trách nhiệm tạo giá trị, định dạng, hạn hiệu lực và kiểm tra tính xác thực?
4. **Kiểm tra ngữ nghĩa expression:** AND/OR, precedence, giá trị thiếu, ranh giới thời gian, set membership, phủ định và rule conflicts.
5. **Chạy test dương/âm:** đặc biệt giả mạo context, thiếu thông tin, expired, revoked, tenant/ACL sai và cache stale.
6. **Phê duyệt và versioning:** lưu diff, owner, người duyệt, phiên bản, điều kiện rollback và cách cập nhật PEP/PDP.
7. **Quan sát sau triển khai:** log lý do deny, metrics tỷ lệ thay đổi quyết định, sự kiện kiểm tra nguồn lỗi và truy cập ngoài scope.

Ví dụ sự kiện audit (không chứa token hoặc payload nhạy cảm):

```json
{
  "event": "authorization.decision",
  "subjectId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:export",
  "resourceId": "report_57",
  "decision": "deny",
  "reasonCode": "approval_missing_or_expired",
  "policyVersion": "restricted-report-export-v3",
  "correlationId": "req_3d7e",
  "evaluatedAt": "2026-11-28T09:00:00Z"
}
```

Chỉ lưu metadata thực sự cần cho truy vết. Không log access token, session cookie, nội dung phê duyệt nhạy cảm, thông tin cá nhân không cần thiết hoặc toàn bộ dữ liệu báo cáo. Truy cập audit log cũng phải được phân quyền.

## 12. Bài thực hành: viết context matcher cho tải báo cáo nhạy cảm

**Bối cảnh:** hệ thống SaaS có tenant `alpha` và `beta`, tài nguyên là báo cáo tài chính có `tenantId`, `ownerId`, `classification` và `regionId`. Một người dùng có thể có role `analyst` và token scope `reports:download`. Chính sách yêu cầu:

- Chỉ tải báo cáo trong tenant và khu vực được cấp, có quyền ACL trên báo cáo.
- Với báo cáo `restricted`, MFA phải trong vòng 5 phút tính theo đồng hồ server.
- Có approval chưa hết hạn, chưa bị thu hồi, được cấp đúng subject và report.
- Mạng được đánh giá là `corp` từ gateway đáng tin cho hành động tải dữ liệu nhạy cảm.
- Mọi thông tin bắt buộc thiếu hoặc không xác minh được đều từ chối.

Hãy thực hiện:

1. Thiết kế schema cho subject, action, resource và verified context, chỉ rõ nguồn của mỗi thuộc tính.
2. Viết biểu thức `all/any` hoặc pseudocode matcher thỏa yêu cầu, dùng dấu ngoặc rõ ràng để tránh lỗi OR bỏ qua tenant/ACL.
3. Thiết kế endpoint server kiểm tra token, scope, tenant, object, gọi PDP và ghi audit; quyết định tải phải được kiểm tra vào thời điểm thực sự phát tệp.
4. Xây dựng test cho ranh giới MFA chính xác 300 giây và 301 giây, approval bị thu hồi, nhầm resource và tenant, `X-Forwarded-For` giả và trường hợp dịch vụ approval gặp lỗi.
5. Mô tả invalidation/versioning khi policy hoặc approval thay đổi trong lúc một job sinh báo cáo đang chờ.
6. Giải thích ngắn gọn vì sao chỉ có context `mfaFresh=true` không đủ để được tải báo cáo tenant khác.

**Tiêu chí hoàn thành:** mọi đường cho phép phải thỏa đồng thời token/action, quyền nghiệp vụ, ranh giới tenant và đối tượng, phạm vi dữ liệu và điều kiện context. Client không thể nâng quyền bằng cách tự thêm trường vào JSON, thay header, đổi giờ hay gửi lại phê duyệt đã hết hạn.

## 13. Những nguyên tắc cần nhớ

1. **Context matcher kiểm tra điều kiện của yêu cầu tại thời điểm đánh giá**, không tự cấp quyền trên mọi tài nguyên.
2. **Context phải được xây từ nguồn tin cậy**, nhất là MFA, trạng thái phê duyệt, thời gian, tenant và thông tin mạng.
3. **Các ranh giới subject–action–resource–tenant và ACL vẫn luôn phải được thực thi**, ngay cả khi mọi điều kiện ngữ cảnh đã match.
4. **Ngữ nghĩa toán tử phải rõ:** phép giao/bao hàm tập hợp, ranh giới thời gian, AND/OR, kiểu dữ liệu và xử lý giá trị thiếu.
5. **Thiếu thông tin hoặc không xác minh được điều kiện bắt buộc thì từ chối an toàn.**
6. **Ngữ cảnh thay đổi theo thời gian:** cache, background job và đường tải cần tái đánh giá theo chính sách để tránh quyết định cũ vượt quyền.
7. **Review, kiểm thử âm tính và audit** giúp phát hiện sai logic context matcher trước khi người dùng khai thác chúng.

