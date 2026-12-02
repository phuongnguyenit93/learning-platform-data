# Action matcher trong policy language

Trong hệ thống phân quyền, một request luôn gắn với hành động mà chủ thể muốn thực hiện: xem tài liệu, sửa đơn hàng, duyệt hóa đơn, xuất dữ liệu hoặc xóa người dùng. **Action matcher** là biểu thức hoặc hàm trong *policy language* dùng để quyết định **hành động được yêu cầu có khớp với hành động mà một policy đề cập hay không**.

Ví dụ, policy quy định vai trò `editor` được thực hiện `document:update` trên tài liệu thuộc tenant mà họ là thành viên. Request gọi API chỉnh sửa tài liệu sẽ có action `document:update`. Action matcher trả về `true` cho cặp này; tuy vậy, hệ thống **chỉ được cho phép** khi các điều kiện khác cũng đạt: người gọi đã xác thực, có vai trò `editor` hiệu lực trong tenant, tài liệu thuộc tenant đó, và điều kiện ngữ cảnh không chặn thao tác.

Bài học thuộc nhóm **Policy language** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu là nắm cách viết, kiểm tra và vận hành điều kiện khớp hành động trong quyết định phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, kết hợp RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant. Xác thực trả lời *ai đang gọi*; action matcher chỉ giải quyết một phần của câu hỏi *người đó có được làm việc này trên tài nguyên này hay không*.

## 1. Action matcher nằm ở đâu trong quyết định phân quyền?

Có thể mô hình hóa yêu cầu cấp quyền bằng bộ bốn:

~~~text
Request = (subject, action, resource, context)

subject  = user-42, đã xác thực
action   = document:update
resource = document-81, tenant-a
context  = tenant-a, thời điểm hiện tại, trạng thái tài liệu
~~~

Một policy thường có thông tin chủ thể hoặc vai trò, mẫu tài nguyên, mẫu hành động, hiệu lực allow/deny và điều kiện bổ sung:

~~~text
Policy = (role, resourcePattern, actionPattern, tenantScope,
          conditions, effect)
~~~

Action matcher xét riêng thành phần action:

~~~text
actionMatch(request.action, policy.actionPattern) -> boolean
~~~

Nếu policy dùng phép khớp chính xác:

~~~text
actionMatch("document:update", "document:update") = true
actionMatch("document:delete", "document:update") = false
~~~

Giá trị `true` chỉ có nghĩa **policy này áp dụng cho hành động đó**, chưa cho phép request. Một cách diễn đạt đầy đủ hơn:

~~~text
policyMatches(request, policy) =
    subjectMatches(request.subject, policy.role)
    AND actionMatch(request.action, policy.actionPattern)
    AND resourceMatches(request.resource, policy.resourcePattern)
    AND tenantMatches(request, policy.tenantScope)
    AND contextMatches(request.context, policy.conditions)

decision = combineEffects(allMatchingPolicies)
~~~

Việc kết hợp hiệu lực (`combineEffects`) phụ thuộc vào thiết kế: *deny overrides*, *allow overrides*, *first applicable* hoặc cơ chế khác. Ví dụ bài học chọn **default deny và explicit deny thắng allow** khi có nhiều policy khớp. Quy tắc kết hợp này phải được định nghĩa rõ ràng; không được tự suy ra từ riêng action matcher.

~~~mermaid
flowchart TD
    A["HTTP / RPC / job / event"] --> B["Server suy ra action chuẩn"]
    B --> C["Principal và membership<br/>đã được xác minh"]
    C --> D["Nạp resource và context<br/>theo tenant"]
    D --> E["Duyệt các policy liên quan"]
    E --> F{"Action matcher<br/>khớp policy?"}
    F -->|Không| G["Bỏ qua policy này"]
    F -->|Có| H{"Subject, resource,<br/>tenant, ABAC khớp?"}
    H -->|Không| G
    H -->|Có| I["Ghi nhận hiệu lực<br/>allow hoặc deny"]
    I --> J["Kết hợp hiệu lực các policy"]
    G --> J
    J --> K["Allow hoặc Deny<br/>mặc định Deny"]
~~~

## 2. Đặt tên action để tránh nhập nhằng

Tên action nên thể hiện **ý định nghiệp vụ** và **loại tài nguyên**, thay vì dựa hoàn toàn vào tên endpoint hay HTTP method. Một quy ước dễ kiểm soát là:

~~~text
<resource-type>:<operation>
~~~

Ví dụ:

| Action chuẩn | Ý nghĩa | Điểm cần phân biệt |
| --- | --- | --- |
| `document:read` | Đọc nội dung một tài liệu | Không bao gồm quyền cập nhật |
| `document:list` | Liệt kê tài liệu trong phạm vi được phép | Cần lọc bản ghi theo tenant/quyền |
| `document:create` | Tạo tài liệu | Không đồng nghĩa được tạo cho tenant bất kỳ |
| `document:update` | Chỉnh sửa nội dung | Không mặc nhiên gồm `document:publish` |
| `document:publish` | Phát hành tài liệu | Có thể cần vai trò và điều kiện nghiệp vụ riêng |
| `document:delete` | Xóa tài liệu | Thường nhạy cảm hơn quyền sửa |
| `report:export` | Tạo bản xuất dữ liệu | Cần chính sách riêng dù người dùng có thể đọc báo cáo |
| `membership:assign-role` | Gán vai trò cho thành viên | Không tự động có từ vai trò `editor` |

Cùng một HTTP method có thể tương ứng những action khác nhau:

~~~http
GET    /tenants/t1/documents/d7             -> document:read
PATCH  /tenants/t1/documents/d7             -> document:update
POST   /tenants/t1/documents/d7/publish     -> document:publish
POST   /tenants/t1/reports/r2/exports       -> report:export
POST   /tenants/t1/members/u8/roles         -> membership:assign-role
~~~

Ví dụ, cả thao tác tạo tài liệu và duyệt phát hành đều có thể dùng `POST`, nhưng không nên cùng mang action `create`. Nếu dùng `POST` ⇒ `create` một cách máy móc, người có quyền tạo nội dung có thể được cấp nhầm quyền phát hành. Ngược lại, không phải mọi `GET` đều có cùng độ nhạy cảm; đọc metadata, xem dữ liệu bí mật và tải tệp đầy đủ có thể cần các quyền khác nhau.

**Nguồn action phải do backend xác định.** Client được gửi dữ liệu nghiệp vụ và chọn endpoint, nhưng không được gửi header như `X-Action: document:read` để yêu cầu backend tự xem thao tác nguy hiểm là thao tác đọc. Với job nền, message queue, GraphQL mutation hay RPC, action cũng phải được ánh xạ từ handler/operation đáng tin cậy.

## 3. Các chiến lược action matcher phổ biến

| Kiểu khớp | Ví dụ policy | Request tương ứng | Ưu điểm và rủi ro |
| --- | --- | --- | --- |
| **Chính xác** | `document:read` | Chỉ `document:read` | Dễ review và an toàn mặc định |
| **Tập liệt kê** | `{document:read, document:list}` | Một trong hai action | Rõ phạm vi, phù hợp RBAC |
| **Nhóm action đặt tên** | `group:document-editor` | Những action đã định nghĩa trong nhóm | Tái sử dụng tốt; cần kiểm soát cập nhật nhóm |
| **Wildcard có giới hạn** | `document:*` | Các action trong domain document | Ngắn gọn nhưng có thể tự mở quyền khi thêm action mới |
| **Biểu thức/regex** | `^document:(read|list)$` | Action khớp mẫu regex | Linh hoạt, nhưng dễ quá rộng hoặc sai khi escape/anchor |

### 3.1. So khớp chính xác

~~~text
actionMatch(request.action, policy.action) =
    request.action == policy.action
~~~

Đây là lựa chọn nên ưu tiên nếu mỗi policy có thể liệt kê action rõ ràng. Nếu dùng chuỗi, cần quy ước canonical cố định và kiểm tra action thuộc danh mục được backend hỗ trợ. Ví dụ `document:Read`, `DOCUMENT:read`, `document:read ` là các chuỗi khác `document:read` theo phép so sánh chính xác; không được âm thầm sửa những giá trị bất thường thành quyền hợp lệ.

### 3.2. Tập action và nhóm action

Có thể khai báo nhóm:

~~~yaml
actionGroups:
  "group:document-viewer":
    - "document:read"
    - "document:list"
  "group:document-editor":
    - "document:read"
    - "document:list"
    - "document:create"
    - "document:update"
~~~

`document:publish` và `document:delete` không nằm trong nhóm editor. Muốn thêm quyền mới phải cập nhật định nghĩa nhóm có review, thay vì để pattern rộng tự khớp mọi hành động tương lai. **Nhóm action không phải role**: role gắn với chủ thể, còn nhóm action mô tả nhiều hành động mà policy có thể nhắc đến.

Một ví dụ TypeScript có thể kiểm tra độc lập:

~~~ts
const ACTIONS = [
  "document:read",
  "document:list",
  "document:create",
  "document:update",
  "document:publish",
  "document:delete",
  "report:export",
] as const;

type Action = (typeof ACTIONS)[number];

const knownActions: ReadonlySet<string> = new Set(ACTIONS);

const actionGroups: ReadonlyMap<string, readonly Action[]> = new Map([
  ["group:document-viewer", [
    "document:read",
    "document:list",
  ]],
  ["group:document-editor", [
    "document:read",
    "document:list",
    "document:create",
    "document:update",
  ]],
]);

/**
 * requestAction lấy từ server handler, policyAction lấy từ
 * policy store do người có quyền quản trị kiểm soát.
 */
function actionMatcher(
  requestAction: string,
  policyAction: string
): boolean {
  // Fail closed nếu action chưa được hệ thống định nghĩa.
  if (!knownActions.has(requestAction)) return false;

  // Quy tắc chính xác.
  if (policyAction === requestAction) return true;

  // Hoặc khớp một nhóm tường minh; không diễn giải regex tùy ý.
  const members = actionGroups.get(policyAction);
  return members?.includes(requestAction as Action) ?? false;
}

actionMatcher("document:update", "group:document-editor");  // true
actionMatcher("document:publish", "group:document-editor"); // false
actionMatcher("report:export", "group:document-editor");    // false
actionMatcher("document:read", "document:read");             // true
actionMatcher("document:delete", "document:update");        // false
~~~

Đoạn code minh họa thành phần **matcher**, không phải middleware phân quyền đầy đủ. Danh mục action và nhóm action phải nằm trong cấu hình/code được kiểm soát; nếu nhận policy từ nơi lưu trữ động, cần thẩm định policy khi lưu và kiểm tra thay đổi theo quy trình quản lý quyền.

### 3.3. Wildcard và regex

Một DSL có thể hỗ trợ `document:*` hoặc biểu thức chính quy. Đây là lựa chọn có khả năng biểu đạt cao nhưng cần thiết kế hạn chế:

- **Chỉ cho phép wildcard ở phía policy**, không để request tùy ý chọn mẫu hành động rộng như `*` nhằm khớp một policy hẹp.
- Xác định rõ `document:*` chỉ bao trùm action thuộc nhóm `document` đã đăng ký. Không dùng `startsWith("document")` vì dễ khớp nhầm `documentAdmin:grant`.
- Khi thêm `document:delete-forever`, rà soát mọi grant dùng `document:*` vì quyền có thể được mở rộng ngoài ý định ban đầu.
- Nếu cho phép regex, quy định rõ cú pháp, anchor toàn chuỗi và giới hạn độ phức tạp; đầu vào user không được trở thành regex hoặc policy thực thi động. Pattern như `read|list` có thể khớp một chuỗi dài hơn nếu engine tìm substring, trong khi `^(read|list)$` ràng buộc toàn chuỗi.
- Không dùng `eval` hoặc biên dịch biểu thức từ payload client để quyết định quyền.

Trong đa số API doanh nghiệp, phép khớp chính xác và nhóm action liệt kê rõ thường dễ audit hơn wildcard hoặc regex.

## 4. Ví dụ policy: matcher chỉ là một điều kiện

Giả sử ứng dụng quản lý tài liệu có ba role theo từng tenant:

- `viewer` được xem và liệt kê tài liệu.
- `editor` được xem, tạo, sửa tài liệu; không có quyền xuất báo cáo, xóa hoặc phát hành mặc định.
- `publisher` được phát hành tài liệu nếu thỏa điều kiện quy trình.

Bảng policy minh họa:

| Tenant | Role | Resource | Action rule | Condition | Effect |
| --- | --- | --- | --- | --- | --- |
| `tenant-a` | `viewer` | `document` | `group:document-viewer` | Thuộc tenant | allow |
| `tenant-a` | `editor` | `document` | `group:document-editor` | Thuộc tenant | allow |
| `tenant-a` | `editor` | `document` | `document:update` | Tài liệu bị khóa (`locked`) | deny |
| `tenant-a` | `publisher` | `document` | `document:publish` | Bản thảo đã được duyệt | allow |
| `tenant-a` | `analyst` | `report` | `report:export` | Tài khoản đã hoàn thành yêu cầu bổ sung | allow |

Hãy xét `user-42` có role `editor` **trong tenant-a**, muốn cập nhật `doc-7` của tenant-a:

1. Backend xác thực phiên/token, lấy principal `user-42`.
2. Backend tải membership hiện hành của `user-42` tại `tenant-a`, xác nhận role `editor` vẫn hiệu lực.
3. Backend lấy `doc-7` bằng truy vấn có điều kiện tenant. Resource này phải thật sự thuộc `tenant-a`.
4. Handler xác định request action `document:update`.
5. Action matcher thấy `document:update` nằm trong `group:document-editor`, nên grant của `editor` có thể áp dụng.
6. Nếu `doc-7` bị khóa, policy `deny` cụ thể cũng khớp. Theo chiến lược **deny overrides**, kết quả cuối là **Deny**. Nếu không bị khóa và các điều kiện khác đạt, kết quả là **Allow**.

Với cùng token/membership nhưng tài liệu nằm trong `tenant-b`, request phải bị từ chối, dù action matcher vẫn có thể trả `true`. Tương tự, nếu `user-42` gọi `document:publish` thì policy editor không khớp action này; hệ thống không được suy quyền phát hành từ quyền cập nhật.

### Minh họa hàm đánh giá policy

Giả mã sau tập trung vào mối quan hệ giữa matcher và quyết định cuối. Các đối tượng `principal`, `membership`, `resource` phải được nạp hoặc xác minh **ở server**. Điều kiện `rule.condition` biểu thị logic được định nghĩa từ policy đáng tin, không phải JavaScript do người gọi API gửi lên.

~~~ts
type Effect = "allow" | "deny";

type Context = {
  principal: { id: string };
  membership: {
    tenantId: string;
    active: boolean;
    roles: readonly string[];
  };
  requestedTenantId: string;
  resource: {
    tenantId: string;
    type: "document" | "report";
    ownerId: string;
    state: "draft" | "approved" | "locked";
  };
  action: string; // Do handler server ánh xạ
};

type Rule = {
  tenantId: string;
  role: string;
  resourceType: "document" | "report";
  actionRule: string;
  effect: Effect;
  condition: (context: Context) => boolean;
};

function authorize(context: Context, policies: readonly Rule[]): boolean {
  // Membership và resource phải cùng tenant được yêu cầu.
  if (!context.membership.active) return false;
  if (context.membership.tenantId !== context.requestedTenantId) {
    return false;
  }
  if (context.resource.tenantId !== context.requestedTenantId) {
    return false;
  }

  const applicable = policies.filter((rule) =>
    rule.tenantId === context.requestedTenantId &&
    context.membership.roles.includes(rule.role) &&
    rule.resourceType === context.resource.type &&
    actionMatcher(context.action, rule.actionRule) &&
    rule.condition(context)
  );

  // Explicit deny thắng các allow khớp; không có allow => deny.
  if (applicable.some((rule) => rule.effect === "deny")) return false;
  return applicable.some((rule) => rule.effect === "allow");
}
~~~

Cách triển khai thực tế có thể dùng policy engine thay vì tự viết hàm. Điểm không thay đổi là thứ tự tin cậy và đầy đủ điều kiện: **danh tính được xác minh → action chuẩn từ server → kiểm tra subject/tenant/resource/context → kết hợp hiệu lực policy**.

Hàm trên cố ý đơn giản: không mô tả tra cứu membership, transaction của thao tác ghi, cache/revocation hay phân quyền theo hàng dữ liệu. Các thành phần này phải được xử lý trong kiến trúc thực tế.

## 5. Action matcher trong cú pháp policy language

Các hệ thống dùng tên khác nhau cho cùng một khái niệm: *matcher expression*, *action condition*, *operation matching*, *permission evaluation*. Một DSL minh họa có thể trông như sau:

~~~text
# Pseudocode; không phải cú pháp bắt buộc của một engine cụ thể
allow if
    authenticated(request.subject)
    and active_member(request.subject, request.tenant)
    and role_match(request.subject, policy.role, request.tenant)
    and action_match(request.action, policy.action)
    and resource_match(request.resource, policy.resource)
    and request.resource.tenant_id == request.tenant
    and conditions_match(request, policy)
~~~

Trong một engine kiểu Casbin, biểu thức matcher thường được ký hiệu `r.act == p.act` cho khớp chính xác: `r` là request và `p` là hàng policy. Nếu cần nhóm action, một hàm nhóm hoặc matcher tùy biến có thể thay phép so sánh chính xác; phải cấu hình semantics của hàm đó rõ ràng và kiểm thử các trường hợp phủ định. Cú pháp cụ thể của từng policy engine, cách gom nhóm và thứ tự đánh giá policy có thể khác nhau.

Các lỗi logic hay gặp khi viết expression:

| Biểu thức hoặc cách làm | Vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| `actionMatch(act, pattern)` rồi trả Allow ngay | Bỏ qua subject, object, tenant, context | Chỉ dùng matcher như một điều kiện trong policy tổng |
| `req.action == "read" || "list"` trong ngôn ngữ có truthiness | Nhánh `"list"` có thể luôn truthy | Viết so sánh đầy đủ hoặc phép `in` theo cú pháp engine |
| `role == "admin" || action == "read"` đặt sai dấu ngoặc | Action read có thể bỏ qua role/tenant | Đặt ranh giới tenant/resource ngoài mọi nhánh cấp quyền |
| `startsWith(act, "read")` | Khớp cả `readSecrets` | Dùng enum action chuẩn và so khớp chính xác |
| `regexMatch(act, policyPattern)` với pattern không giới hạn | Grant rộng, regex lỗi hoặc tốn tài nguyên | Hạn chế pattern, anchor, validate policy, ưu tiên nhóm liệt kê |
| `not actionMatch(act, "delete")` làm điều kiện allow | Mọi action mới (kể cả nhạy cảm) được cấp | Dùng allowlist tường minh và default deny |

Cần chú ý cú pháp phủ định. Ví dụ policy `allow if action != "document:delete"` tự động cho phép `document:publish`, `document:assign-owner` và mọi action mới nếu các điều kiện khác đúng. Đây là lỗi phổ biến khi dùng chính sách theo kiểu “cho mọi thứ trừ…” trong một hệ thống liên tục bổ sung nghiệp vụ.

## 6. Kết hợp RBAC, ABAC và quyền cấp đối tượng

Action matcher không thay thế những mô hình phân quyền này; nó cung cấp điều kiện chung cho chúng:

**RBAC:** Policy ánh xạ role vào tập action. Chẳng hạn `editor` khớp `document:update`, còn `viewer` chỉ khớp `document:read` và `document:list`. Role phải lấy từ membership tin cậy, có tenant scope, thay vì header client hoặc claim chưa được xác minh.

**ABAC:** Action matcher có thể khớp `document:publish`, nhưng điều kiện ABAC chặn nếu tài liệu chưa được duyệt, người phát hành chưa đáp ứng yêu cầu phân tách trách nhiệm, hoặc thao tác xảy ra ngoài giai đoạn cho phép.

**Quyền cấp đối tượng:** Hai tài liệu cùng loại có thể có quyền khác nhau. `document:update` có thể hợp lệ với `doc-7` do người dùng sở hữu, nhưng không hợp lệ với `doc-8` đang thuộc nhóm khác hoặc đã khóa. Chỉ so khớp action không xét quan hệ chủ thể với object.

**Multi-tenant:** `tenant-a` và `tenant-b` có thể cùng định nghĩa nhóm `document-editor`. Chủ thể có role editor trong tenant A không được chỉnh sửa tài liệu tenant B. Phải kiểm tra membership theo tenant **và** ràng buộc tenant trên tài nguyên tại tầng truy vấn/ghi dữ liệu, không chỉ trong chuỗi action.

**Quy tắc an toàn:** `allow = actionMatched && subjectAuthorized && resourceAuthorized && tenantAuthorized && contextAllowed` (và không có policy deny thắng theo thuật toán kết hợp được chọn).

## 7. Chính sách ở server và vòng đời thay đổi quyền

Để matcher hoạt động nhất quán, nên quản lý cùng lúc **registry action**, **định nghĩa nhóm**, **policy** và **handler**:

1. **Khai báo registry hành động chuẩn** tại một nguồn được quản lý phiên bản. Mọi handler cần biết action tương ứng; action không được khai báo phải bị từ chối.
2. **Ánh xạ action từ nghiệp vụ của handler**, không tin field `action` hoặc `role` do client tự khai để cấp quyền. Nếu một endpoint có nhiều nhánh thao tác, kiểm tra action cho từng nhánh thực hiện.
3. **Tạo nhóm action tường minh**, yêu cầu review khi thêm/xóa hành động, đặc biệt với các nhóm cấp quyền rộng. Không tự động cho phép action vừa thêm vào chỉ vì chúng có cùng prefix.
4. **Lưu và kiểm tra policy qua quy trình quản trị**: validate cú pháp và action tham chiếu tồn tại, kiểm tra phạm vi tenant, effect và thứ tự ưu tiên. Chỉ người được ủy quyền mới sửa policy.
5. **Đánh giá ở server tại điểm thực thi**, kể cả API, queue consumer, scheduled job, export và truy cập gián tiếp. Ẩn nút trên UI chỉ hỗ trợ trải nghiệm, không tạo ranh giới bảo mật.
6. **Xử lý độ mới và cache**: thay đổi policy, role, membership, hoặc group action có thể làm cache quyết định cũ không còn đúng. Dùng TTL, version hoặc invalidation phù hợp; thao tác nhạy cảm có thể cần kiểm tra quyền mới nhất.
7. **Audit quyết định** với principal ID, tenant, action chuẩn, resource ID/type, policy/version, allow/deny, reason code và correlation ID. Không đưa credential nhạy cảm vào log.

Với thao tác ghi, còn cần tránh khoảng thời gian giữa lúc kiểm quyền và lúc cập nhật dữ liệu gây lệch điều kiện (TOCTOU). Ví dụ tài liệu được chuyển sang `locked` ngay sau khi kiểm tra. Hãy đưa điều kiện trạng thái và tenant vào câu lệnh cập nhật có tính nguyên tử, hoặc dùng transaction/locking phù hợp.

Khi kiểm toán, cần giải thích “policy nào khớp action và điều kiện nào làm kết quả Deny/Allow”, không chỉ ghi “access denied”. Tránh tiết lộ cấu trúc nội bộ hoặc sự tồn tại tài nguyên thuộc tenant khác qua response.

## 8. Kiểm thử action matcher và quyết định cuối

Các test hàm matcher nên bao phủ các cặp action/pattern sau:

| Requested action | Policy action rule | Matcher | Lý do |
| --- | --- | --- | --- |
| `document:read` | `document:read` | true | Khớp chính xác |
| `document:update` | `document:read` | false | Đọc không bao gồm sửa |
| `document:update` | `group:document-editor` | true | Action được liệt kê trong nhóm |
| `document:publish` | `group:document-editor` | false | Publish không có trong nhóm |
| `document:delete` | `group:document-editor` | false | Delete không có trong nhóm |
| `report:export` | `group:document-editor` | false | Khác loại tài nguyên/action |
| `document:read ` | `document:read` | false | Chuỗi không canonical |
| `document:archive` | `group:document-editor` | false | Action chưa đăng ký; fail closed |
| `document:read` | `group:unknown` | false | Nhóm không tồn tại |

Các test tích hợp phải bổ sung ngữ cảnh để chứng minh **matcher đúng vẫn chưa đủ**:

| Tình huống | Kết quả cuối |
| --- | --- |
| Editor tenant A sửa tài liệu tenant A chưa khóa | Allow nếu tất cả điều kiện khác đạt |
| Editor tenant A sửa tài liệu tenant B | Deny (cross-tenant) |
| Editor tenant A sửa tài liệu tenant A đang khóa | Deny theo explicit deny |
| Viewer tenant A gửi `PATCH`, tự khai `X-Action: document:read` | Deny; backend dùng action `document:update` |
| Editor gọi endpoint publish nhưng policy chỉ cho update | Deny |
| Member bị thu hồi role editor nhưng token còn hạn | Deny theo nguồn role/membership hiện hành và chính sách thu hồi |
| Không có policy nào khớp | Deny mặc định |
| Một allow và một deny cùng khớp | Deny theo thuật toán deny-overrides đã chọn |
| Action mới được thêm vào registry mà chưa cấp policy | Deny |
| Cache policy stale khi vừa sửa quyền | Quyết định phù hợp cơ chế invalidation/TTL được công bố; kiểm tra giới hạn rủi ro |

Cũng cần kiểm tra các lỗi do chính matcher gây ra: chuỗi khác chữ hoa/chữ thường, ký tự trắng, tên action quá dài, ký tự lạ, wildcard sai cú pháp, regex không hợp lệ, policy chứa action chưa đăng ký, policy của tenant khác và sự kiện thay đổi action group. Các bài test này nên áp dụng cho cả các phiên bản schema/policy engine được hỗ trợ.

## 9. Bài tập thực hành

Hệ thống có action:

~~~text
invoice:read
invoice:update
invoice:approve
invoice:refund
~~~

Quy định: role `accountant` trong `tenant-x` được `invoice:read` và `invoice:update`; role `approver` được `invoice:approve` nếu hóa đơn ở trạng thái `pending`. Không ai được `invoice:refund` nếu không có policy riêng. Một người có thể mang nhiều role và chỉ trong tenant mà membership còn hiệu lực.

**Bài 1:** Viết nhóm `group:invoice-accountant` bằng cách liệt kê action. Có nên dùng `invoice:*` không?

**Bài 2:** Người dùng có role accountant gọi `POST /tenants/tenant-x/invoices/i9/approve` và gửi body `{"action":"invoice:update"}`. Backend phải dùng action nào, và quyết định quyền là gì nếu người dùng không có role approver?

**Bài 3:** Người dùng có role approver trong tenant X gọi approve trên hóa đơn `i9` của tenant Y, với `status = pending`. Action matcher trả `true` nhưng quyết định cuối là gì?

**Bài 4:** Một policy `allow action != "invoice:refund"` được dùng để bảo vệ invoice. Nêu một cách lạm quyền có thể xảy ra và thay bằng điều kiện an toàn hơn.

### Đáp án tham khảo

1. Nhóm accountant gồm đúng `invoice:read` và `invoice:update`. Không dùng wildcard `invoice:*` vì sẽ bao gồm approve/refund và có thể tự động bao gồm các action nhạy cảm được tạo sau này.
2. Backend suy action từ handler là `invoice:approve`, bỏ qua body `action` để xác định quyền; nếu không có role approver hoặc policy cho approve, trả **Deny**.
3. **Deny** vì membership của tenant X không cấp quyền với resource tenant Y. Action match chỉ kiểm tra tên hành động.
4. Điều kiện phủ định cho phép mọi action ngoài refund, bao gồm cả approve hay một action mới chưa được xem xét. Thay bằng allowlist action cụ thể cho từng role và default deny, kết hợp kiểm tra resource, tenant và ABAC.

## 10. Checklist khi review action matcher

- Hành động của request có được suy ra từ **operation thực sự trên server** và nằm trong registry canonical?
- Matcher phân biệt rõ hành động nhạy cảm như `read`, `update`, `approve`, `publish`, `export`, `delete`?
- Nhóm action/wildcard có phạm vi xác định và không tự cho phép quyền mới ngoài ý định?
- Kết quả matcher chỉ là một điều kiện, được kết hợp với subject, tài nguyên, quyền đối tượng, tenant và ngữ cảnh?
- Hiệu lực allow/deny, quy tắc ưu tiên và **default deny** đã được định nghĩa và kiểm thử?
- Khi sửa policy hoặc membership, cache/phiên bản quyền và log kiểm toán có phản ánh thay đổi?
- Các request tương đương qua REST, GraphQL, queue, batch/export đều đi qua kiểm quyền tại server?

**Điểm cần ghi nhớ:** Action matcher trả lời “hành động này có khớp điều khoản action trong policy không?”. Quyết định cấp quyền phải trả lời tiếp “chủ thể này được thực hiện hành động ấy trên **đúng tài nguyên**, trong **đúng tenant** và **đúng ngữ cảnh hiện tại** hay không?”. Chỉ khi toàn bộ chính sách hợp lệ và kết hợp hiệu lực cho phép, hệ thống mới được thực thi hành động.
