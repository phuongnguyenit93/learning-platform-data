# Subject matcher: xác định chủ thể phù hợp trong ngôn ngữ chính sách phân quyền

## 1. Subject matcher giải quyết bài toán gì?

Trong hệ thống phân quyền, một chính sách thường trả lời câu hỏi: **chủ thể nào** (`subject`) được thực hiện **hành động gì** (`action`) trên **tài nguyên nào** (`resource`) trong **ngữ cảnh nào** (`context`)? Phần ngôn ngữ chính sách dùng để mô tả hoặc đánh giá **chủ thể nào phù hợp với một quy tắc** được gọi là *subject matcher*.

Ví dụ, ứng dụng quản lý tài liệu có các quy tắc:

- Chủ sở hữu được đọc tài liệu của mình trong tenant hiện hành.
- Người có vai trò `viewer` của tenant được đọc tài liệu loại `INTERNAL` thuộc tenant đó.
- Tài khoản dịch vụ `report-worker` chỉ được tạo báo cáo qua hành động được giao.
- Người dùng ngoài tenant không được dùng vai trò ở tenant khác để truy cập tài nguyên.

Subject matcher là mảnh ghép để biểu diễn các điều kiện như **`subject.id == resource.owner_id`**, **`subject có role viewer trong tenant T`**, hoặc **`subject.type == service`**. Nó có thể kết hợp với matcher cho action, resource và các điều kiện ABAC để tạo quyết định cuối cùng.

**Quan trọng:** subject matcher chỉ được đánh giá trên danh tính và thuộc tính đã xác minh. Token hoặc session được xác thực hợp lệ mới giúp hệ thống biết chủ thể là ai; *được xác thực* **không đồng nghĩa được cấp quyền**. Nếu subject matcher khớp nhưng action, resource, tenant hoặc context không hợp lệ, kết quả phân quyền vẫn phải là `DENY`.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, subject matcher giúp thể hiện đồng thời cách quản lý quyền **RBAC**, **ABAC**, quyền từng đối tượng và giới hạn **tenant**, đồng thời làm rõ nơi thực thi quyết định ở phía server.

## 2. Phân biệt danh tính, chủ thể và điều kiện khớp

Đường xử lý điển hình:

```mermaid
flowchart TD
  A[Request từ user hoặc service] --> B[Authentication: xác minh credential]
  B --> C[Principal đã xác minh + tenant đang hoạt động]
  C --> D[Authorization: tạo subject/action/resource/context]
  D --> E[Subject matcher của policy]
  E --> F{Subject khớp?}
  F -->|Không| G[Không áp dụng rule cấp quyền này]
  F -->|Có| H[Kiểm tra action, resource, tenant, context]
  H --> I{Đủ mọi điều kiện?}
  I -->|Có| J[ALLOW theo bộ policy hiệu lực]
  I -->|Không| K[DENY nếu không có rule hợp lệ khác]
  G --> K
  J --> L[PEP tiếp tục, kiểm soát tại tầng dữ liệu]
  K --> M[PEP chặn thao tác]
```

Trong hệ thống có nhiều rule, **một matcher không khớp** thường có nghĩa là *rule đó không áp dụng* (`NOT_APPLICABLE`), chưa chắc toàn bộ policy trả `DENY`: một rule khác có thể cho phép. Tuy nhiên, nếu sau khi tổng hợp mọi rule không có `ALLOW` hợp lệ, phải áp dụng **default deny**. Nếu engine không thể đánh giá do thiếu dữ liệu hoặc lỗi, cần xử lý trạng thái `ERROR`/`INDETERMINATE` theo cơ chế *fail closed*; không tự biến thành `ALLOW`.

### Dữ liệu subject nào là đáng tin?

Một object subject dùng trong đánh giá có thể chứa:

```json
{
  "id": "user-104",
  "type": "user",
  "issuer": "https://id.example.test/",
  "active_tenant_id": "tenant-A",
  "roles_in_active_tenant": ["viewer"],
  "groups_in_active_tenant": ["project-17-reviewers"],
  "attributes": {
    "employment_status": "ACTIVE",
    "department": "finance"
  },
  "entitlement_version": 24
}
```

Đây là **snapshot minh họa** được tạo từ kết quả xác thực, dữ liệu thành viên và quyền do server/authorization service xác minh. Không tin các trường `id`, `roles`, `groups`, `active_tenant_id`, `department` mà client tự gửi qua JSON body hoặc header tùy ý. Có thể cần kiểm tra độ mới của group/role và hiệu lực session khi quyền bị thu hồi.

`subject.id` phải được hiểu trong **namespace định danh** thích hợp. Với nhiều IdP, cặp `(issuer, subject_id)` có thể an toàn hơn một ID ngắn đơn lẻ: hai issuer độc lập đều có thể tạo ID `user-104`. Cũng cần tách **user** và **service account** dù cùng chuỗi ID, tránh cấp nhầm quyền cho loại chủ thể khác.

## 3. Các mẫu subject matcher cơ bản

Không có một cú pháp chung bắt buộc cho mọi ngôn ngữ policy. Các ví dụ dưới đây mô tả **toán tử khái niệm**, không phải cú pháp chuẩn của một policy engine cụ thể.

| Matcher | Ví dụ | Ý nghĩa và điều cần tránh |
|---|---|---|
| **Exact subject** | `subject.id == "user-104"` | Khớp một danh tính cụ thể; xét thêm `issuer` và `type` khi có nhiều nguồn định danh. |
| **Subject type** | `subject.type == "service"` | Phân biệt user, service hoặc tác nhân khác. Type khớp chưa đủ quyền thực hiện action. |
| **Role membership (RBAC)** | `subject.roles.contains("viewer")` | Role phải thuộc **đúng tenant/phạm vi** và còn hiệu lực. |
| **Group membership** | `subject.groups.contains("project-17-reviewers")` | Group có thể lồng nhau/kế thừa; phải có quy tắc resolve và cập nhật thành viên. |
| **Attribute predicate (ABAC)** | `subject.employment_status == "ACTIVE"` | Thuộc tính từ nguồn tin cậy, xử lý missing/unknown chặt chẽ. |
| **Object relation** | `subject.id == resource.owner_id` | Phụ thuộc metadata resource; kiểm tra nguồn dữ liệu và thời điểm sử dụng. |
| **Tenant membership** | `subject.active_tenant_id == resource.tenant_id` | Bảo vệ ranh giới tenant; không lấy tenant từ input client làm sự thật. |
| **Danh sách cho phép** | `subject.id in trusted_subject_ids` | Chỉ phù hợp khi danh sách được quản lý an toàn; thu hồi quyền phải làm mới dữ liệu. |
| **Kết hợp điều kiện** | `allOf(type=user, role=editor)` | Một rule thường cần nhiều thuộc tính; phải xác định rõ `allOf`/`anyOf`. |
| **Delegation/acting on behalf of** | `actor được ủy quyền hành động cho subject` | Cần chứng minh quan hệ ủy quyền, scope và thời hạn; không chỉ thay `subject.id`. |

### Exact match, tập hợp và pattern

So khớp subject ID nên dựa trên **định danh canonical**, không dựa trên email hiển thị, tên tài khoản hoặc một phần chuỗi. Ví dụ `id.startsWith("admin")` có thể khớp ngoài ý muốn `administrator-backup` và một ID do người dùng tạo. Regex/wildcard nếu được hỗ trợ phải bị giới hạn, kiểm tra hiệu năng và dùng cho nhu cầu thực sự rõ ràng; không cho policy diễn giải input tùy ý như mã có thể thực thi.

Khi cần áp dụng cho nhiều chủ thể, thường ưu tiên **role, group hoặc relationship** được quản trị rõ ràng thay vì danh sách ID hard-code. Với điều kiện `anyOf`, chỉ cần một nhánh khớp; với `allOf`, tất cả đều phải khớp. Một `not` đặt sai vị trí có thể biến điều kiện loại trừ thành quyền rộng, đặc biệt khi thuộc tính bị thiếu hoặc `null`.

## 4. Ví dụ biểu diễn trong một policy language minh họa

Giả sử hệ thống thiết kế DSL riêng gồm `subject_match`, `action_match`, `resource_match` và `conditions`. **Đây là cú pháp minh họa do bài học định nghĩa**, không được sao chép và giả định chạy trực tiếp trên Cedar, Rego, CEL hoặc engine cụ thể.

```yaml
policy_id: documents.read
version: v4
effect: allow
subject_match:
  any_of:
    - all_of:
        - subject_type: user
        - role_in_active_tenant: viewer
    - all_of:
        - subject_type: user
        - relation: subject_is_resource_owner
action_match:
  exact: document:read
resource_match:
  type: document
conditions:
  - subject_active_tenant_equals_resource_tenant: true
  - resource_status_equals: ACTIVE
default_effect: deny
```

Ý nghĩa: user có role `viewer` **hoặc** là chủ tài liệu *có thể* được đọc, nhưng vẫn phải đúng tenant, đúng action `document:read`, loại tài nguyên `document` và trạng thái `ACTIVE`. Một user có role `viewer` ở tenant B **không tự có quyền** trên tài liệu tenant A. Role cần được resolver trả về cho tenant đang được xác minh.

Đánh giá quy tắc theo công thức khái niệm:

\[
\operatorname{Allow} = \operatorname{SubjectMatch}(s,r,c)
\land \operatorname{ActionMatch}(a)
\land \operatorname{ResourceMatch}(r)
\land \operatorname{ContextMatch}(s,r,c)
\]

Nếu một điều kiện là false thì rule `allow` này không đủ để cấp quyền. Khi có nhiều allow/deny rule, cần một **thuật toán kết hợp quyết định** được xác định rõ (ví dụ deny-overrides hoặc policy thứ tự ưu tiên) cùng default deny. Tránh suy diễn rằng mọi ngôn ngữ đều xử lý `deny`, `unknown` và `not_applicable` giống nhau.

### Ví dụ thay đổi subject matcher nhưng vẫn giữ ranh giới tenant

Một thay đổi từ:

```yaml
subject_match:
  role_in_active_tenant: editor
```

sang:

```yaml
subject_match:
  any_of:
    - role_in_active_tenant: editor
    - role_in_active_tenant: viewer
```

**Mở rộng tập chủ thể** được xét phù hợp. Nếu `action_match` là `document:update`, thay đổi này có thể vô tình cho `viewer` sửa tài liệu. Reviewer phải đọc **toàn bộ rule** để hiểu sự thay đổi quyền, chạy bộ ca `DENY -> ALLOW`, và phê duyệt trước khi kích hoạt policy mới.

## 5. Matcher theo role, group, thuộc tính và quan hệ đối tượng

### 5.1. RBAC: role phải gắn với phạm vi

Một user có thể là `admin` ở `tenant-A` nhưng chỉ là `viewer` ở `tenant-B`. Nếu lưu một mảng `roles = ["admin"]` toàn cục rồi so với mọi tài nguyên, hệ thống có thể tạo lỗi truy cập chéo tenant. Thay vì vậy, resolver đưa về vai trò đã xác minh **trong phạm vi tenant của quyết định**, hoặc dùng mô hình quan hệ `(subject_id, role, tenant_id)`.

```text
user-104:
  tenant-A -> [admin]
  tenant-B -> [viewer]

resource doc-42:
  tenant_id = tenant-B

subject_match(role_in_resource_tenant = admin) = false
```

Kết quả trên vẫn đúng nếu user chọn `tenant-A` làm tenant hiện hành: request đọc `doc-42` phải kiểm tra điều kiện tenant/resource và không được dùng quyền `admin` ở A cho B.

### 5.2. ABAC: thuộc tính phải có nguồn và thời điểm hợp lệ

Rule `subject.attributes.department == "finance"` cần một thuộc tính do hệ thống nhân sự/quản trị xác nhận, có quy định làm mới và xử lý khi thiếu. Không nên tin `department` gửi trong form frontend. Nếu policy yêu cầu `employment_status == ACTIVE` nhưng hệ thống không đọc được trạng thái, không thể kết luận rằng trạng thái không quan trọng: phải chuyển thành lỗi đánh giá hoặc không cấp quyền theo quy tắc fail closed.

### 5.3. Owner và relationship: matcher cần resource

`subject_is_resource_owner` là điều kiện **quan hệ** giữa subject và resource, nên cần lấy `resource.owner_id` từ cơ sở dữ liệu đáng tin cậy. Có thể mở rộng sang `subject_is_project_member`, `subject_is_document_editor` hoặc `subject_can_act_for_owner`, nhưng cần định nghĩa rõ dữ liệu quan hệ, phạm vi tenant, kế thừa quyền và quy trình thu hồi.

```text
doc-42: owner_id=user-104, tenant_id=tenant-A
user-104: active_tenant_id=tenant-A

owner matcher = true
tenant condition = true

doc-42 chuyển owner_id thành user-205
owner matcher cho user-104 = false
```

Khi owner/ACL đổi, phải **invalidate authorization cache** hoặc dùng phiên bản resource đủ mới. Ngay cả khi matcher đã khớp trước đó, repository cần bảo vệ quyền tại thời điểm truy xuất/cập nhật để giảm rủi ro TOCTOU (quyền đổi giữa lúc kiểm tra và lúc sử dụng dữ liệu).

### 5.4. User, service account và ủy quyền

Một cron job có thể hoạt động dưới `subject.type = service`, trong khi API do user gọi có `subject.type = user`. Policy như `subject_type == service` chỉ xác định **loại chủ thể**, không cấp quyền cho *mọi* service. Nên so khớp ID/identity chính xác của workload, action và resource được phép; bảo vệ credential và phân quyền tài khoản dịch vụ theo mức tối thiểu.

Với **impersonation/delegation**, phân biệt `actor` (ai thực sự thực hiện) với `subject`/`on_behalf_of` (đại diện cho ai). Không cho client tự gửi `on_behalf_of = admin` rồi dùng quyền admin. Policy cần xác minh actor được ủy quyền, phạm vi ủy quyền, thời hạn, tenant và mục đích; audit ghi cả actor và chủ thể được đại diện khi thích hợp.

## 6. Ví dụ triển khai một subject matcher có kiểu trong TypeScript

Ví dụ này hiện thực một tập toán tử nhỏ cho policy language: khớp user/service, ID, role, group, owner, và kết hợp `all`/`any`. **Nó không phải engine production hoàn chỉnh**, nhưng đủ để nhìn thấy nơi xử lý điều kiện và điểm thực thi quyền.

```ts
type SubjectType = "user" | "service";

type Subject = {
  id: string;                   // từ principal đã xác thực ở server
  type: SubjectType;
  issuer: string;
  activeTenantId: string;       // tenant đã xác minh membership
  rolesInActiveTenant: readonly string[];
  groupsInActiveTenant: readonly string[];
};

type Resource = {
  id: string;
  type: "document";
  tenantId: string;             // từ authoritative repository
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  authzVersion: number;
};

type SubjectMatcher =
  | { op: "type"; value: SubjectType }
  | { op: "id"; issuer: string; value: string }
  | { op: "role"; value: string }
  | { op: "group"; value: string }
  | { op: "isOwner" }
  | { op: "all"; of: readonly SubjectMatcher[] }
  | { op: "any"; of: readonly SubjectMatcher[] };

function matchesSubject(
  matcher: SubjectMatcher,
  subject: Subject,
  resource: Resource
): boolean {
  switch (matcher.op) {
    case "type":
      return subject.type === matcher.value;
    case "id":
      return subject.issuer === matcher.issuer &&
             subject.id === matcher.value;
    case "role":
      return subject.rolesInActiveTenant.includes(matcher.value);
    case "group":
      return subject.groupsInActiveTenant.includes(matcher.value);
    case "isOwner":
      return subject.type === "user" && subject.id === resource.ownerId;
    case "all":
      // Không coi tập điều kiện rỗng là khớp tất cả.
      return matcher.of.length > 0 &&
             matcher.of.every(m => matchesSubject(m, subject, resource));
    case "any":
      return matcher.of.some(m => matchesSubject(m, subject, resource));
  }
}

const documentReaderMatcher: SubjectMatcher = {
  op: "any",
  of: [
    { op: "all", of: [
      { op: "type", value: "user" },
      { op: "role", value: "viewer" }
    ] },
    { op: "isOwner" }
  ]
};

function canReadDocument(
  subject: Subject,
  action: string,
  resource: Resource
): boolean {
  // Điều kiện ranh giới luôn đi kèm subject matcher.
  if (action !== "document:read") return false;
  if (resource.type !== "document" || resource.status !== "ACTIVE") {
    return false;
  }
  if (subject.activeTenantId !== resource.tenantId) return false;

  return matchesSubject(documentReaderMatcher, subject, resource);
}
```

Trong ví dụ, `rolesInActiveTenant` và `groupsInActiveTenant` **phải được resolve cho tenant đã kiểm tra**; nếu không, điều kiện role/group có thể bị dùng sai phạm vi. Matcher `isOwner` dựa vào `ownerId` đáng tin cậy; với hệ thống dùng cặp `(issuer, subject_id)` cho owner, resource cũng phải lưu đủ namespace để so sánh. Engine production cần **validate schema matcher tại thời điểm publish** và **từ chối toán tử không nhận biết**; không được âm thầm coi lỗi parse/lookup là quyền hợp lệ.

Đoạn mã trả `boolean` vì metadata và matcher đã được giả định hợp lệ. Trên hệ thống thực, khi tải thiếu `resource.ownerId`, không đọc được group membership hoặc PDP lỗi, cần phân biệt `ERROR` với `DENY` ở audit/metric; PEP phải **fail closed**, và nên trả mã lỗi phù hợp thay vì tự kết luận user cố ý truy cập trái quyền.

**Bảo vệ khi thực thi:** `canReadDocument(...) === true` chưa cho phép `repository.getDocument(id)` bỏ qua tenant/owner. Sau lúc kiểm tra, owner/status có thể thay đổi; đường đọc hoặc cập nhật phải dùng transaction, điều kiện query (`tenant_id`, `authz_version`, quyền liên quan) hoặc cơ chế khác đảm bảo quyết định vẫn đúng lúc dữ liệu được sử dụng.

## 7. Một subject có thể khớp matcher nhưng vẫn bị từ chối

Giả sử policy `documents.read@v4` dùng matcher ở phần trước, tài liệu `doc-42` có `tenant_id = tenant-A`, `owner_id = user-205`, `status = ACTIVE`.

| Subject/Context | Subject matcher | Kiểm tra còn lại | Quyết định cuối |
|---|---|---|---|
| `user-104`, role `viewer` ở A, đọc `doc-42` | Khớp qua role | Action, resource, tenant và status đều khớp | `ALLOW` |
| `user-104`, role `viewer` ở B, đọc `doc-42` | Có thể khớp nếu xét role ở tenant B | Không cùng tenant A | `DENY` |
| `user-205`, không có role, cùng tenant A | Khớp qua owner | Các điều kiện còn lại hợp lệ | `ALLOW` |
| `user-104`, role `viewer` ở A, cập nhật `doc-42` | Khớp qua role | Action khác `document:read` | `DENY` |
| `service-7`, không có role, cùng tenant A | Không khớp | Dù tenant đúng cũng chưa đủ | `DENY` |
| `user-104`, role `viewer` ở A, tài liệu `ARCHIVED` | Khớp qua role | Trạng thái resource không hợp lệ | `DENY` |

Nhìn vào cột subject matcher riêng lẻ có thể gây nhầm tưởng là đã cấp quyền. Khi đánh giá nhiều rule, policy engine cần đưa ra **quyết định tổng hợp** từ tất cả rule phù hợp và thông báo đầy đủ những điều kiện bắt buộc. Với policy có explicit deny (ví dụ tài khoản bị khóa), nên quy định rõ thứ tự ưu tiên deny/allow và không để một nhánh subject `anyOf` vô tình bỏ qua lệnh cấm.

## 8. Bảo mật khi thiết kế ngôn ngữ matcher

Một policy language đủ biểu đạt nhưng thiếu kiểm soát có thể tự tạo lỗ hổng. Những quy tắc sau giúp giới hạn lỗi:

1. **Default deny:** không có rule cho phép hợp lệ thì PEP chặn; cú pháp lỗi hoặc thuộc tính thiếu không mở quyền.
2. **Matcher có schema, kiểu dữ liệu:** các operator như `role`, `id`, `all`, `any` phải được parse và kiểm tra kiểu; không thực thi expression tùy ý từ request.
3. **Phạm vi tenant tường minh:** vai trò và nhóm phải được resolve theo tenant tương ứng, đồng thời kiểm tra tenant/resource độc lập.
4. **Danh tính canonical:** đối chiếu issuer + subject ID, loại user/service và namespace khi cần; tránh email, display name và substring.
5. **Thuộc tính đáng tin:** role, group, account status, MFA và metadata resource đến từ nguồn đã xác minh; kiểm tra độ mới và phiên bản.
6. **Giới hạn độ phức tạp:** hạn chế cây `all`/`any` quá sâu, kích thước tập ID, regex và việc truy vấn nhóm lồng nhau để chống tiêu thụ tài nguyên hoặc vòng lặp.
7. **Kiểm soát thay đổi:** policy cần ID/version bất biến, review, test trước khi publish; chỉ người được quyền mới sửa matcher hoặc kích hoạt bản mới.
8. **Duy trì enforcement:** frontend có thể ẩn chức năng theo matcher để cải thiện UI, nhưng server và tầng dữ liệu mới quyết định quyền truy cập thực sự.

### Những lỗi điển hình

| Lỗi | Tình huống bị khai thác | Cách khắc phục |
|---|---|---|
| Dùng role toàn cục | `admin` ở tenant A truy cập tài nguyên B | Gắn role với tenant và kiểm tra resource tenant. |
| Tin `subjectId`/`role` từ body/header | Client tự gán mình thành `admin` | Chỉ xây dựng subject từ kết quả xác thực và entitlement service đáng tin. |
| Chỉ match role, bỏ action | `viewer` gọi endpoint xóa dữ liệu | Kết hợp subject + action + resource + context ở server. |
| `anyOf` thêm điều kiện `everyone` | Một nhánh đúng làm chính sách mở rộng tới mọi user | Review diff hành vi, đặt deny invariant, negative tests. |
| `not(group=blocked)` và thiếu dữ liệu group | Engine coi unknown là false rồi phủ định thành true | Xử lý unknown/error tường minh, fail closed; tránh phủ định trên thuộc tính thiếu. |
| So khớp email/tên hiển thị | Đổi email hoặc dùng tên tương tự để khớp allowlist | Dùng ID ổn định với namespace định danh. |
| Tin quan hệ owner cache cũ | Chủ tài liệu đã đổi nhưng `ALLOW` cũ vẫn còn | Invalidate theo resource/ACL version; enforce lúc truy xuất. |
| Match service type quá rộng | Mọi workload đều gọi được API quản trị | Ràng buộc service identity, action, scope và resource cụ thể. |
| Delegation tự khai báo | Client đặt `on_behalf_of=admin` | Xác minh ủy quyền, actor, thời hạn và tenant từ server. |

## 9. Audit và cache cho subject matcher

Khi có quyết định `DENY` hoặc `ALLOW`, audit event nên ghi **policy ID/version, subject ID/type, action, resource ID/type, tenant, reason code và điểm thực thi** cùng `request_id`/`trace_id`. Có thể ghi **matcher ID hoặc rule ID** đã tham gia đánh giá để điều tra “vì sao user này khớp rule?”. Không nên dump token, toàn bộ group membership hoặc dữ liệu cá nhân không cần thiết vào log. Nếu matcher lỗi, ghi `ERROR`/`INDETERMINATE` riêng để không che mất lỗi vận hành.

Một log đơn giản:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-7f21",
  "subject": { "id": "user-104", "type": "user" },
  "action": "document:read",
  "resource": { "type": "document", "id": "doc-42" },
  "tenant_id": "tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v4",
  "matched_rule": "tenant-viewer-read",
  "decision": "ALLOW",
  "reason_code": "ROLE_AND_RESOURCE_CONDITIONS_MET"
}
```

Cache kết quả subject matcher có thể giảm tải truy vấn role/group, nhưng **kết quả khớp có thể thay đổi** khi user rời nhóm, role bị thu hồi, tenant đổi hoặc tài nguyên thay chủ. Nếu cache cả quyết định quyền, key cần phản ánh subject ID/namespace, tenant, action, resource, policy version, entitlement version, resource authorization version và context liên quan. TTL đơn độc không bảo đảm thu hồi quyền ngay lập tức; với thao tác nhạy cảm phải kiểm tra phiên bản đủ mới hoặc đánh giá lại tại điểm thực thi.

## 10. Kiểm thử matcher và quyết định phân quyền

Nên kiểm thử **đơn vị matcher** cùng **tích hợp PEP/PDP/repository**. Test chỉ xác nhận `matchesSubject=true` chưa chứng minh rằng endpoint không rò rỉ dữ liệu.

| Ca kiểm thử | Kết quả cần xác minh |
|---|---|
| Exact ID và đúng issuer | Matcher khớp ID được chỉ định, không khớp cùng ID của issuer khác. |
| Role `viewer` của tenant A trên resource A | Khớp subject và được cấp quyền nếu action/resource/context hợp lệ. |
| Role `admin` chỉ ở tenant A, resource ở B | `DENY`, không dùng role của A cho B. |
| User là owner của object | Matcher `isOwner` khớp khi metadata tin cậy cho biết đúng owner và tenant. |
| Đổi owner/ACL hoặc thu hồi role sau khi đã cache | Không dùng lại `ALLOW` stale; trạng thái data không bị truy cập trái quyền. |
| Subject khớp nhưng action khác | `DENY` và không thực thi action nhạy cảm. |
| Subject khớp nhưng resource bị khóa/ARCHIVED | `DENY` theo context/resource condition. |
| Group lồng nhau, thay đổi membership | Resolver tuân thủ cấu trúc và phiên bản quyền, có giới hạn vòng lặp. |
| Thiếu attribute `employment_status` | Không biến thiếu dữ liệu thành khớp; xử lý fail closed, quan sát lỗi khi cần. |
| `allOf` và `anyOf` lồng nhau, danh sách rỗng | Ngữ nghĩa rõ ràng, không vô ý cấp quyền cho mọi subject. |
| Client giả `subjectId`, role, tenant, actor | Server bỏ qua dữ liệu giả, dùng principal đã xác minh. |
| Service account thử quyền dành riêng cho user | Bị chặn nếu policy cần `subject.type=user`. |
| Actor chưa có delegation hợp lệ cố đại diện admin | Bị chặn và có dấu vết audit. |
| Policy language có toán tử sai hoặc quá phức tạp | Validation từ chối; PDP không trả `ALLOW` trong trường hợp lỗi. |
| BOLA/IDOR: thay ID object người khác cùng/cross tenant | Không lộ dữ liệu qua API, search, export, job hay repository. |
| BFLA: gọi trực tiếp endpoint quản trị | Server chặn dù giao diện đã ẩn nút. |

### Bài thực hành: đọc một subject matcher

Giả sử `document:read` có subject matcher:

```yaml
subject_match:
  any_of:
    - all_of:
        - subject_type: user
        - role_in_active_tenant: reviewer
    - relation: subject_is_resource_owner
conditions:
  - subject_active_tenant_equals_resource_tenant: true
  - resource_classification_not: RESTRICTED
```

User `user-7` là `reviewer` trong `tenant-A` và muốn đọc tài liệu `doc-99` của `tenant-B`, phân loại `INTERNAL`. Một user khác `user-8` là owner của tài liệu trong `tenant-A`, nhưng tài liệu phân loại `RESTRICTED`.

**Câu hỏi:** hai request có được phép không? Điều gì xảy ra nếu service chỉ kiểm tra subject matcher?

**Gợi ý lời giải:** `user-7` có thể khớp nhánh role nhưng không cùng tenant với resource nên phải `DENY`. `user-8` khớp nhánh owner nhưng không thỏa điều kiện classification nên cũng phải `DENY`. Nếu service dừng kiểm tra sau khi subject matcher trả true, nó sẽ bỏ qua các ràng buộc resource/context và tạo lỗ hổng truy cập. Cần thực thi toàn bộ policy ở server, kèm kiểm tra ranh giới đối tượng/tenant khi truy vấn dữ liệu.

## 11. Checklist khi thiết kế subject matcher trong production

1. **Khởi tạo từ principal đáng tin:** subject ID/type, issuer, tenant, role/group và thuộc tính không lấy từ dữ liệu client chưa kiểm chứng.
2. **Định nghĩa toán tử rõ:** `id`, `type`, `role`, `group`, `attribute`, `owner`, `all`, `any`; quản lý kiểu, dữ liệu thiếu, phủ định và độ phức tạp.
3. **Giữ nguyên phạm vi RBAC/ABAC:** role/group gắn tenant; object relationship lấy từ nguồn authoritative; context có độ mới phù hợp.
4. **Kết hợp tất cả điều kiện:** matcher subject khớp chỉ là một phần; phải kiểm tra action, resource và context rồi tổng hợp decision với default deny.
5. **Thực thi tại server:** PEP tại API, service, background job, search/export và lớp truy cập dữ liệu; xử lý TOCTOU và cache stale.
6. **Kiểm soát ngôn ngữ policy:** version, review, validate, test, rollout và rollback; không để người dùng tự chọn policy hoặc phiên bản được áp dụng.
7. **Theo dõi và kiểm toán:** lưu policy/rule ID, subject, action, resource, reason code, quyết định và correlation ID, tránh log secret/dữ liệu nhạy cảm.

**Subject matcher** giúp mô tả rõ ai *có thể trở thành đối tượng của một rule phân quyền*. Quyết định cuối chỉ an toàn khi toàn bộ subject, action, resource và context được kiểm tra trên dữ liệu đáng tin cậy, với chính sách hiện hành và điểm thực thi quyền ở phía server.
