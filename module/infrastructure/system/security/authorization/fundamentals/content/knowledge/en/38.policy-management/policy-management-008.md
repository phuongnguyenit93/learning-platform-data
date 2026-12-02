# Policy testing: kiểm thử chính sách phân quyền từ quy tắc đến API

## 1. Mục tiêu và phạm vi

**Policy testing** là quá trình kiểm tra xem chính sách phân quyền có trả về quyết định đúng với các tổ hợp **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)** hay không; đồng thời xác nhận hệ thống **thực thi** đúng quyết định đó tại mọi đường truy cập. Đây là nội dung thiết yếu của chương **Policy management** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**.

Sau bài học, người học có thể:

- Chuyển yêu cầu quyền truy cập thành quy tắc và bảng trường hợp thử có thể kiểm chứng.
- Viết kiểm thử cho RBAC, ABAC, quyền từng đối tượng và giới hạn tenant; bao phủ trường hợp **cho phép** lẫn **từ chối**.
- Phân biệt kiểm thử bộ máy quyết định chính sách (**PDP**) với kiểm thử điểm thực thi (**PEP**), dữ liệu thuộc tính (**PIP**) và quá trình quản lý/phát hành policy (**PAP**).
- Xây dựng kiểm thử đơn vị, tích hợp, xuyên suốt, hồi quy và các bất biến bảo mật; đưa chúng vào CI/CD và quy trình thay đổi policy.
- Phát hiện lỗ hổng như BOLA/IDOR, truy cập chéo tenant, bypass endpoint, chính sách cho phép quá rộng, dữ liệu quyền cũ và lỗi xử lý khi thiếu thuộc tính.

**Điều kiện tiên quyết:** API phải xác thực token/phiên đúng cách trước khi xây dựng principal đáng tin. Policy testing dùng principal đã xác minh để kiểm tra quyết định **authorization**; một token hợp lệ hoặc người dùng đăng nhập thành công không mặc nhiên được quyền đối với mọi tài nguyên.

## 2. Ta đang kiểm thử điều gì?

Về mặt logic, một chính sách nhận bộ dữ liệu:

~~~text
decision = evaluate(subject, action, resource, context, policyVersion)
~~~

Một triển khai có thể dùng hai kết quả **PERMIT**/**DENY**, hoặc biểu diễn chi tiết hơn như **Permit / Deny / NotApplicable / Indeterminate**. Với mô hình nhiều kết quả, tầng thực thi phải có quy tắc kết hợp rõ ràng và **không tự chuyển NotApplicable hay Indeterminate thành Permit**. Lỗi không truy xuất được thuộc tính, cấu hình sai hoặc policy engine gặp sự cố phải dẫn tới xử lý an toàn theo thiết kế, thông thường là từ chối tại PEP.

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Câu hỏi kiểm thử |
| --- | --- | --- |
| **PAP** (Policy Administration Point) | Soạn, duyệt, phiên bản hóa, phân phối policy | Chính sách mới có được kiểm tra, phê duyệt và phát hành đúng phiên bản không? |
| **PDP** (Policy Decision Point) | Quyết định quyền theo policy và dữ liệu đã nhận | Với đầu vào xác định, kết quả **PERMIT/DENY** có đúng đặc tả không? |
| **PIP** (Policy Information Point) | Cung cấp thuộc tính về membership, vai trò, chủ sở hữu, trạng thái… | Thuộc tính có lấy đúng nguồn tin cậy, tenant và thời điểm cần thiết không? |
| **PEP** (Policy Enforcement Point) | Chặn hoặc cho thực hiện thao tác thực tế | Có endpoint, truy vấn, tác vụ nền hoặc export nào bỏ qua quyết định không? |

~~~mermaid
flowchart LR
    C[Client gửi yêu cầu] --> A[Authn: xác minh token]
    A --> E[PEP: endpoint / service]
    E --> P[PDP: đánh giá policy]
    I[PIP: membership, resource, context] --> P
    M[PAP: policy có phiên bản] --> P
    P -->|PERMIT| E
    P -->|DENY / lỗi| X[Chặn yêu cầu]
    E -->|Chỉ khi PERMIT| D[(Dữ liệu / hành động)]
~~~

**Hai dạng lỗi cần tìm:** policy quyết định sai dù đầu vào đúng; hoặc policy quyết định đúng nhưng có đường thực thi thực tế không gọi/không tuân theo policy. Chỉ kiểm thử hàm `evaluate` không bắt được nhóm lỗi thứ hai.

## 3. Viết đặc tả kiểm thử trước khi viết test

Xét ứng dụng quản lý tài liệu nhiều tenant. Một request bao gồm:

- **Subject:** định danh người dùng từ phiên đã xác thực; tài khoản có bị đình chỉ không; membership và role hiện hành trong tenant.
- **Action:** `documents:read`, `documents:update` hoặc `documents:delete` do server ánh xạ từ thao tác API.
- **Resource:** tài liệu do server tải, gồm `id`, `tenantId`, `ownerId`, `status` và `classification`.
- **Context:** mức xác thực và việc MFA có đủ gần thời điểm thao tác nhạy cảm không.

Đặt **quy ước nghiệp vụ minh họa** như sau; đây là đặc tả của ví dụ, không phải quy tắc mặc định của mọi ứng dụng:

1. Chỉ thành viên **đang hoạt động**, tài khoản **không bị đình chỉ** mới có thể được cấp quyền. Tenant trên membership phải trùng tenant thật của tài nguyên. Tài liệu đã lưu trữ (`archived`) bị từ chối mọi hành động trong ví dụ.
2. Access token phải có **scope chính xác** cho hành động. Membership/role hiện hành lấy từ server; không tin role hoặc tenant do request body cung cấp.
3. Tài liệu `restricted` chỉ được truy cập bởi thành viên có clearance `restricted`; quy tắc này áp dụng kể cả tenant admin.
4. **Read:** role `viewer`, `editor` hoặc `tenant_admin` có thể đọc khi các ràng buộc chung đều thỏa.
5. **Update:** `editor` chỉ được sửa tài liệu mình sở hữu; `tenant_admin` được sửa mọi tài liệu trong tenant của mình, nếu điều kiện chung thỏa.
6. **Delete:** chỉ `tenant_admin` với MFA gần đây mới được xóa; vẫn phải qua scope, tenant, trạng thái và clearance.
7. Mọi hành động/role không nhận diện, thuộc tính thiếu hoặc không có quy tắc cho phép đều bị từ chối (**default deny**).

Trong hệ thống thực tế, hãy chốt cùng product owner/security các chi tiết như quyền admin đọc tài liệu hạn chế, ý nghĩa của `ownerId`, thời gian “MFA gần đây”, vòng đời tài liệu và cách xử lý dữ liệu không tồn tại. Nếu không chốt đặc tả, việc “test pass” chỉ chứng minh mã phù hợp với giả định của người viết test.

### 3.1. Decision table: từ yêu cầu sang bằng chứng

Giả định mặc định: user `u1` đang hoạt động, là `editor` của `tenant_A`; tài liệu `doc_A` thuộc `tenant_A`, do `u1` sở hữu, `active` và `internal`; token có đủ scope; MFA gần đây = `false`.

| # | Biến thể so với mặc định | Action | Kỳ vọng | Quy tắc được kiểm tra |
| --- | --- | --- | --- | --- |
| 1 | Giữ mặc định | Read | **PERMIT** | Editor có quyền đọc |
| 2 | Tài liệu thuộc `tenant_B` | Read | **DENY** | Cách ly tenant |
| 3 | Membership đã bị vô hiệu | Read | **DENY** | Trạng thái membership |
| 4 | Chủ thể bị đình chỉ | Read | **DENY** | Trạng thái account |
| 5 | Thiếu scope `documents:read` | Read | **DENY** | Scope theo action |
| 6 | Tài liệu `archived` | Read | **DENY** | Trạng thái tài nguyên |
| 7 | `restricted`, clearance `internal` | Read | **DENY** | ABAC phân loại dữ liệu |
| 8 | `restricted`, clearance `restricted` | Read | **PERMIT** | Trường hợp cho phép có điều kiện |
| 9 | Tài liệu do `u2` sở hữu | Update | **DENY** | Quyền trên object |
| 10 | Giữ mặc định, đủ update scope | Update | **PERMIT** | Editor sửa tài liệu mình sở hữu |
| 11 | Role `viewer`, đủ update scope | Update | **DENY** | RBAC ưu tiên hơn scope |
| 12 | Role `tenant_admin`, tài liệu của `u2` | Update | **PERMIT** | Quy tắc admin theo tenant |
| 13 | Role `tenant_admin`, đủ delete scope, MFA cũ | Delete | **DENY** | Step-up cho thao tác nhạy cảm |
| 14 | Role `tenant_admin`, đủ delete scope, MFA mới | Delete | **PERMIT** | Trường hợp delete hợp lệ |
| 15 | Role không xác định hoặc action không hỗ trợ | Bất kỳ | **DENY** | Default deny |
| 16 | Thiếu `tenantId`, thiếu membership hoặc PIP lỗi | Read | **DENY / lỗi được xử lý an toàn** | Input không hợp lệ, fail closed |

**Đọc hai chiều:** mỗi yêu cầu nghiệp vụ cần ít nhất một trường hợp cho phép và các trường hợp từ chối đặc trưng; ngược lại, mỗi dòng bảng phải gắn với một yêu cầu cụ thể để reviewer biết vì sao kỳ vọng đó đúng.

### 3.2. Chọn dữ liệu bằng lớp tương đương và biên

Không cần liệt kê mọi người dùng × mọi tài liệu, nhưng cần đại diện cho từng lớp có hành vi khác nhau: `viewer/editor/admin`, member active/inactive, tenant same/different, owner/non-owner, document active/archived, clearance đủ/thiếu, scope đủ/thiếu. Ở các điều kiện theo thời gian, kiểm thử **ngay trước, đúng tại và ngay sau** ngưỡng hiệu lực theo quy tắc so sánh đã chọn, bằng đồng hồ giả lập. Với giá trị rỗng, sai kiểu, trùng lặp, không tồn tại hoặc viết hoa khác chuẩn, xác nhận parser và policy không vô tình mở quyền.

## 4. Ví dụ hiện thực policy có thể kiểm thử đơn vị

Mã TypeScript dưới đây minh họa **hàm quyết định thuần** nhận dữ liệu đã chuẩn hóa. Nó chưa thực hiện xác thực token hay truy vấn dữ liệu; PEP/PIP sẽ đảm nhiệm các bước đó. Các kiểu TypeScript giúp lập trình viên phát hiện sai khi biên dịch, nhưng tại ranh giới mạng phải có **kiểm tra dữ liệu runtime**.

~~~ts
type Action = "documents:read" | "documents:update" | "documents:delete";
type Role = "viewer" | "editor" | "tenant_admin";
type Clearance = "internal" | "restricted";

type PolicyInput = {
  action: Action;
  subject: {
    id: string;
    suspended: boolean;
    scopes: ReadonlySet<string>;
  };
  membership: {
    subjectId: string;
    tenantId: string;
    role: Role;
    active: boolean;
    clearance: Clearance;
  } | null;
  document: {
    id: string;
    tenantId: string;
    ownerId: string;
    status: "active" | "archived";
    classification: Clearance;
  } | null;
  context: { recentMfa: boolean };
};

type Decision = { effect: "PERMIT" | "DENY"; reason: string };

function evaluatePolicy(p: PolicyInput): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const allow = (): Decision => ({ effect: "PERMIT", reason: "RULE_MATCH" });

  // Đầu vào đã được kiểm tra schema ở PEP; vẫn phòng thủ khi thiếu dữ liệu.
  if (!p || !p.subject || !p.membership || !p.document || !p.context) {
    return deny("MISSING_ATTRIBUTES");
  }
  const s = p.subject, m = p.membership, d = p.document;
  if (!s.id || !m.subjectId || !m.tenantId || !d.id || !d.tenantId || !d.ownerId) {
    return deny("MISSING_IDENTIFIERS");
  }
  if (typeof s.suspended !== "boolean" || typeof m.active !== "boolean" ||
      typeof p.context.recentMfa !== "boolean" ||
      !s.scopes || typeof s.scopes.has !== "function") {
    return deny("INVALID_ATTRIBUTES");
  }
  if (!["viewer", "editor", "tenant_admin"].includes(m.role) ||
      !["internal", "restricted"].includes(m.clearance)) {
    return deny("UNKNOWN_ROLE_OR_CLEARANCE");
  }
  if (s.suspended || !m.active || m.subjectId !== s.id) {
    return deny("INACTIVE_SUBJECT_OR_MEMBER");
  }
  if (m.tenantId !== d.tenantId) return deny("TENANT_MISMATCH");
  if (d.status !== "active") return deny("UNAVAILABLE_RESOURCE");
  if (d.classification !== "internal" &&
      d.classification !== "restricted") return deny("UNKNOWN_CLASSIFICATION");
  if (d.classification === "restricted" && m.clearance !== "restricted") {
    return deny("INSUFFICIENT_CLEARANCE");
  }
  if (!(p.action === "documents:read" ||
        p.action === "documents:update" ||
        p.action === "documents:delete")) return deny("UNKNOWN_ACTION");
  if (!s.scopes.has(p.action)) return deny("MISSING_SCOPE");

  if (p.action === "documents:read") {
    return ["viewer", "editor", "tenant_admin"].includes(m.role)
      ? allow() : deny("ROLE_DENIED");
  }
  if (p.action === "documents:update") {
    if (m.role === "tenant_admin") return allow();
    if (m.role === "editor" && d.ownerId === s.id) return allow();
    return deny("OBJECT_OR_ROLE_DENIED");
  }
  if (p.action === "documents:delete") {
    return m.role === "tenant_admin" && p.context.recentMfa === true
      ? allow() : deny("DELETE_CONDITIONS_FAILED");
  }
  return deny("NO_MATCH");
}
~~~

**Ranh giới áp dụng:** trong ứng dụng thật, `subject.id` phải được ánh xạ đúng từ issuer và subject của token đã xác thực; membership được tải theo cặp định danh chủ thể và tenant, từ nguồn đáng tin; `document.tenantId` phải đến từ bản ghi trong cơ sở dữ liệu. Cần kiểm tra runtime rằng `scopes` thực sự là một tập chuỗi hợp lệ, `role` có trong danh mục và các trường boolean không phải chuỗi. Hàm ví dụ chưa thay thế tầng xác thực, kiểm tra đầu vào hoặc cơ chế audit.

### 4.1. Kiểm thử bảng dữ liệu (table-driven)

Sử dụng fixture mới cho **mỗi test** để tránh rò rỉ state giữa các trường hợp. Mẫu Vitest/Jest sau mang tính minh họa; `validFixture` tạo input đúng đặc tả trên, đã có ba scope, `editor` sở hữu tài liệu nội bộ đang hoạt động trong `tenant_A`.

~~~ts
const cases = [
  { name: "editor reads", edit: (_: PolicyInput) => {}, want: "PERMIT" },
  { name: "cross tenant", edit: (p: PolicyInput) => {
      p.document!.tenantId = "tenant_B";
    }, want: "DENY" },
  { name: "inactive membership", edit: (p: PolicyInput) => {
      p.membership!.active = false;
    }, want: "DENY" },
  { name: "missing scope", edit: (p: PolicyInput) => {
      p.subject.scopes = new Set(["documents:update"]);
    }, want: "DENY" },
  { name: "restricted without clearance", edit: (p: PolicyInput) => {
      p.document!.classification = "restricted";
    }, want: "DENY" },
  { name: "editor updates another owner's document", edit: (p: PolicyInput) => {
      p.action = "documents:update";
      p.document!.ownerId = "u2";
    }, want: "DENY" },
  { name: "admin deletes without recent MFA", edit: (p: PolicyInput) => {
      p.action = "documents:delete";
      p.membership!.role = "tenant_admin";
    }, want: "DENY" },
  { name: "admin deletes with recent MFA", edit: (p: PolicyInput) => {
      p.action = "documents:delete";
      p.membership!.role = "tenant_admin";
      p.context.recentMfa = true;
    }, want: "PERMIT" }
] as const;

it.each(cases)("$name", ({ edit, want }) => {
  const input: PolicyInput = validFixture(); // fixture mới, không dùng chung
  edit(input);
  expect(evaluatePolicy(input).effect).toBe(want);
});
~~~

Trong test, assert thêm **reason code** khi cần chứng minh lý do từ chối đã đúng: nếu cross-tenant bị từ chối chỉ vì thiếu scope, test chưa thật sự chứng minh ranh giới tenant. Tránh chỉ assert `DENY` cho một input đang sai nhiều điều kiện; hãy bắt đầu từ fixture hợp lệ và thay đổi **một yếu tố chủ đích**.

## 5. Kiểm thử ở các lớp của hệ thống

### 5.1. Unit test: chính sách quyết định đúng

Chạy `evaluatePolicy` trong bộ kiểm thử nhanh, không cần HTTP/database. Tập trung vào:

- Kết quả cho từng rule cho phép, rule từ chối và rule mặc định.
- Mối quan hệ giữa role, scope, ownership, classification, trạng thái member và tenant.
- Quy tắc ưu tiên: điều kiện cấm toàn cục phải được kiểm tra trước các nhánh cho phép; không để một nhánh admin “đi tắt”.
- Giá trị thiếu, giá trị sai kiểu, enum lạ, lỗi lấy thuộc tính (qua lớp chuẩn hóa), thời gian biên và kết quả nhiều rule kết hợp.
- Kiểm tra rằng một lần đánh giá không tự gây tác dụng phụ, không dùng thời gian thật/ngẫu nhiên nếu chính sách cần tính lặp lại.

Nếu dùng engine như OPA/Rego, Cedar hay một DSL khác, chạy bộ fixture trên **chính engine và phiên bản policy được triển khai**, vì một bản sao logic bằng mã ứng dụng có thể không phản ánh cách engine xử lý `undefined`, bộ sưu tập, thứ tự rule hoặc kết hợp kết quả.

### 5.2. Integration test: PEP thật có chặn được không?

Dựng API thử nghiệm với dữ liệu cách ly giữa `tenant_A` và `tenant_B`. Gửi yêu cầu qua **đúng middleware, router, service, repository, policy adapter và cơ chế xác thực** dự định dùng trong production. Ví dụ một số kiểm tra:

~~~text
GET    /documents/doc_A        -> 200 khi có quyền đọc
GET    /documents/doc_B        -> 403 hoặc 404 theo chính sách che tồn tại
PATCH  /documents/doc_A        -> 403 nếu editor không sở hữu
DELETE /documents/doc_A        -> 403 nếu admin chưa step-up MFA
GET    /documents             -> kết quả chỉ gồm tài liệu được phép xem
POST   /documents/export       -> file xuất không chứa dữ liệu ngoài phạm vi
~~~

Mã trạng thái phụ thuộc hợp đồng API; thường token thiếu/hết hạn/sai audience dẫn đến `401`, còn **token hợp lệ nhưng thiếu quyền** dẫn đến `403`. Có thể trả `404` để không tiết lộ sự tồn tại tài liệu; hãy kiểm tra nhất quán, kể cả thời gian phản hồi hoặc metadata vô tình tiết lộ thông tin nhạy cảm.

Kiểm tra cả **tác dụng phụ**, không chỉ HTTP status: response của thao tác bị từ chối phải không sửa database, không tạo job, không phát event, không gửi thông báo và không tạo file xuất. Với thao tác được phép, xác minh bản ghi chính xác đã thay đổi. Test danh sách có paging, sort, filter, search, aggregate/count và export; dữ liệu cấm không được lộ qua tổng số bản ghi hoặc gợi ý tìm kiếm nếu các thông tin đó nằm trong phạm vi bảo vệ.

### 5.3. End-to-end, batch và các đường đi khác

Rà soát mọi đường chạm tài nguyên, không chỉ endpoint “chính”: REST/GraphQL, WebSocket, download URL, file đính kèm, batch update, import/export, thao tác nền, retry job và API nội bộ. Với mỗi đường, phải có **điểm thực thi quyền** hoặc bằng chứng tài nguyên được lọc trong một tầng dữ liệu có kiểm soát. Kiểm tra mối quan hệ delegate/service account và “confused deputy”: một service có quyền rộng không được thay mặt người dùng thực hiện hành động vượt quá quyền người dùng khi use case yêu cầu đại diện.

Khi dữ liệu thay đổi giữa lúc kiểm tra và lúc cập nhật, kiểm thử tình huống race/TOCTOU: quyền hoặc trạng thái object có thể bị thu hồi trước thao tác ghi. Dùng transaction, điều kiện ghi hoặc chiến lược đồng bộ phù hợp để duy trì bất biến đã đặc tả.

## 6. Kiểm thử bất biến bảo mật và kiểm thử sinh dữ liệu

Một **bất biến** là khẳng định phải đúng với nhiều tổ hợp input, thay vì chỉ một ví dụ:

- **Tenant isolation:** với subject chỉ có membership trong `tenant_A`, mọi tài nguyên `tenant_B` phải bị từ chối, dù role là `tenant_admin` và token có scope rộng.
- **Scope restriction:** bỏ scope cần thiết, khi các thuộc tính khác giữ nguyên, không được biến `DENY` thành `PERMIT`.
- **Suspension:** người dùng bị đình chỉ hoặc membership không hoạt động không bao giờ được `PERMIT`.
- **Clearance:** tài liệu `restricted` không được cho phép khi clearance không đủ, kể cả khi subject sở hữu object.
- **No matching rule:** role/action không được nhận diện phải bị từ chối.
- **Consistent enforcement:** cùng subject/action/resource/context và phiên bản policy, các entry point tương đương phải thống nhất quyết định.

Có thể áp dụng **property-based testing** sinh nhiều tổ hợp role, tenant, action và trạng thái để kiểm tra bất biến, kết hợp fuzz input sai schema. Cần dùng dữ liệu có kiểm soát, seed tái lập được và giới hạn trường hợp sinh để lỗi có thể được tái hiện. Sinh ngẫu nhiên không thay thế bảng tình huống đã được duyệt.

**Mutation testing** kiểm tra sức mạnh của bộ test bằng cách cố ý đảo một toán tử trong bản sao mã policy (ví dụ `===` thành `!==` ở kiểm tra tenant; hoặc bỏ kiểm tra `recentMfa`). Nếu bộ test vẫn xanh, có thể thiếu trường hợp giúp phát hiện việc cấp quyền sai. Không đưa bản policy đã bị đột biến lên môi trường thực tế.

## 7. Kiểm thử tình huống lỗi, thay đổi quyền và cache

| Sự kiện | Điều cần xác nhận |
| --- | --- |
| PIP/database timeout hoặc trả lỗi | PEP từ chối hoặc xử lý lỗi an toàn; không tự cho phép vì thiếu thuộc tính. |
| PDP mất kết nối hoặc nhận policy chưa sẵn sàng | Không cho phép theo mặc định; quyết định fallback phải được đặc tả, giới hạn và kiểm thử. |
| User bị gỡ role hoặc membership | Quyền mới phản ánh trong thời gian cam kết; access token còn sống không kéo dài đặc quyền ngoài thiết kế. |
| Policy thay đổi từ v4 sang v5 | Quyết định mới đúng đặc tả, rollback dùng đúng phiên bản và cache được làm mới. |
| Cache key không chứa tenant/action/resource/version | Test không tái sử dụng nhầm `PERMIT` giữa các ngữ cảnh khác nhau. |
| Event thu hồi đến chậm hoặc sai thứ tự | Hệ thống không phục hồi quyền cũ ngoài cửa sổ nhất quán đã chấp nhận. |
| Token hợp lệ nhưng sai audience, expired hoặc giả mạo | Middleware xác thực từ chối trước khi vào policy; test phân quyền không che lấp lỗi xác thực. |
| Đầu vào có giá trị `null`, enum lạ, role không hỗ trợ | Từ chối an toàn, không lỗi 500 làm rò rỉ nội dung hoặc tự bật quyền. |

**Đặc biệt với cache:** kiểm thử theo trục chủ thể × tenant × action × object × policy version × các thuộc tính thay đổi. Cache kết quả `PERMIT` phải có khóa phù hợp và cơ chế hết hạn/vô hiệu hóa; sau khi thu hồi membership hoặc sửa policy, test phải chứng minh không còn cấp quyền từ kết quả cũ quá SLA đã đặt. Không mặc định rằng JWT chứa role là dữ liệu luôn mới.

Nếu policy phụ thuộc giờ làm việc hoặc thời điểm xác thực, tiêm **clock** vào lớp policy và test khoảng biên chính xác. Nếu policy phụ thuộc địa chỉ mạng, thiết bị hoặc vị trí, phải xác định thuộc tính nào đáng tin, ai cung cấp và cách xử lý khi thuộc tính đó không khả dụng; không tin header do client tự khai mà chưa có cơ chế xác minh.

## 8. Quản lý test khi policy tiến hóa

Chính sách phân quyền thay đổi theo sản phẩm, khách hàng và quy định nội bộ. Với mỗi thay đổi, tạo một **gói bằng chứng** liên kết:

1. **Yêu cầu/đặc tả:** ai được làm gì, trên loại tài nguyên nào và với ngoại lệ nào; định nghĩa deny-by-default và cách kết hợp rule.
2. **Policy version + schema:** định danh phiên bản, danh sách attribute bắt buộc, nguồn cung cấp và hợp đồng hiệu lực.
3. **Decision table:** test cho trường hợp cho phép, từ chối, biên, thiếu thuộc tính, nhiều tenant và đường truy cập khác nhau.
4. **Kết quả hồi quy:** chạy test cũ và mới trên phiên bản policy dự kiến, giải thích từng thay đổi từ `DENY → PERMIT` hay `PERMIT → DENY`.
5. **Chứng cứ triển khai:** kiểm tra API tích hợp, phát hành dần/rollback, monitoring quyết định và audit phục vụ điều tra.

Lưu các fixture ở cùng nơi quản lý policy hoặc gắn với phiên bản policy trong repository; quy trình review thay đổi policy cũng phải review test. Đừng cập nhật expected output hàng loạt chỉ để bộ test xanh: mỗi thay đổi cho phép mới cần cơ sở nghiệp vụ và phê duyệt phù hợp.

### 8.1. Phân tích khác biệt quyết định giữa phiên bản

Ví dụ chạy cùng bộ yêu cầu lịch sử đã khử dữ liệu nhạy cảm trên policy v4 và v5:

| Input | v4 | v5 | Cách xem xét |
| --- | --- | --- | --- |
| Viewer đọc tài liệu `internal` cùng tenant | PERMIT | PERMIT | Không đổi |
| Editor sửa tài liệu của người khác | DENY | DENY | Không đổi |
| Admin đọc `restricted` khi không có clearance | DENY | PERMIT | **Mở rộng quyền**: cần lý do và phê duyệt |
| Member đã bị đình chỉ đọc tài liệu | DENY | DENY | Bất biến bảo mật vẫn giữ |

**Diff test**/golden test giúp phát hiện thay đổi ngoài ý muốn. Tuy nhiên expected result cũ có thể sai hoặc yêu cầu đã đổi; cần người chịu trách nhiệm chính sách đánh giá, không coi snapshot là chân lý tuyệt đối.

Trong một đợt rollout, có thể **shadow evaluate** policy mới để so sánh quyết định mà chưa thực thi quyền mới. Tất cả request vẫn phải do policy đang có hiệu lực quyết định; ghi lại thống kê khác biệt có chọn lọc, tránh log dữ liệu nhạy cảm. Trước khi bật policy mới, kiểm tra sự tương thích của PEP/PIP với schema, quy tắc cache và khả năng rollback.

### 8.2. Đưa test vào pipeline

~~~mermaid
flowchart LR
    PR[Thay đổi policy + test] --> S[Schema, lint, validate]
    S --> U[Unit / decision table]
    U --> I[Integration / enforcement]
    I --> D[Diff / review thay đổi quyền]
    D --> G{Được phê duyệt?}
    G -->|Có| R[Staging / canary / audit]
    G -->|Không| B[Chặn phát hành]
~~~

- **Pull request:** tự động chạy test nhanh, kiểm tra schema, các bất biến cốt lõi và diff quyết định. Quyền mới phải có reviewer phù hợp.
- **Staging:** chạy thử với tenant và object giả lập cách ly; kiểm tra endpoint, migration thuộc tính và cache.
- **Release:** theo dõi lỗi đánh giá, tỷ lệ `DENY`/`PERMIT` bất thường, độ trễ PDP và quyết định không khớp. Tăng hoặc giảm tỷ lệ rollout theo cơ chế được duyệt; rollback phải có bài test xác minh.
- **Sau phát hành:** lưu audit gồm subject định danh an toàn, action, resource/tenant phù hợp, policy version, decision/reason code và request ID. Tránh lưu token nguyên bản hoặc dữ liệu nhạy cảm vào log.

Chỉ số “rule coverage” hoặc “100% branch coverage” không đủ chứng minh hệ thống an toàn. Giá trị lớn hơn nằm ở **bao phủ yêu cầu, trường hợp bị từ chối, đường thực thi thật, thay đổi quyền và các bất biến đa tenant**.

## 9. Bài thực hành: viết bộ kiểm thử cho policy

**Đề bài:** triển khai đặc tả ở mục 3 cho một API quản lý tài liệu. Tạo tối thiểu hai tenant, ba người dùng có role khác nhau, tài liệu thuộc sở hữu khác nhau, một tài liệu `restricted` và một tài liệu `archived`. Dùng các thuộc tính do server cấp thay cho role/tenant do client gửi.

Thực hiện theo thứ tự:

1. Hoàn thiện decision table với ít nhất 12 test, trong đó có trường hợp **PERMIT** cho từng loại hành động được hỗ trợ, trường hợp **DENY** cho từng ràng buộc và ít nhất hai test cross-tenant.
2. Viết unit test cho policy theo fixture độc lập; kiểm tra cả effect và reason code của những tình huống từ chối quan trọng.
3. Viết integration test qua HTTP cho đọc/sửa/xóa; xác minh response, database và audit; thêm test cho list, search hoặc export để chống lộ dữ liệu qua đường phụ.
4. Thay đổi role của một thành viên sau khi cấp token, rồi kiểm tra hành vi khi cache và token còn hiệu lực; đối chiếu với cam kết độ trễ thu hồi đã chọn.
5. Thử cố ý bỏ kiểm tra tenant ở một nhánh của policy trong môi trường test; xác nhận ít nhất một test thất bại, sau đó khôi phục policy đúng.
6. Đổi một quy tắc để mở quyền, tạo diff quyết định và giải thích tại sao thay đổi này hợp lệ hoặc phải bị từ chối khi review.

**Tiêu chí đạt:** tất cả trường hợp cho phép đúng đặc tả; mọi trường hợp cấm đều bị từ chối; không có tác dụng phụ với yêu cầu bị chặn; không thấy dữ liệu tenant khác trong list/search/export; kiểm thử phát hiện được khi bỏ rào chắn tenant hoặc phạm vi object; policy và test đều gắn với phiên bản đã duyệt.

### Câu hỏi tự kiểm tra

**1. Một unit test cho thấy PDP trả DENY khi đọc tài liệu tenant khác. Đã đủ chứng minh chống BOLA chưa?** Chưa. Phải kiểm thử PEP qua endpoint và các đường khác (list, export, tác vụ nền) để phát hiện luồng bỏ qua hoặc thực thi sai quyết định.

**2. Nếu thay đổi role làm nhiều golden test thất bại, có nên sửa toàn bộ expected output theo kết quả mới?** Không. Phải so sánh với yêu cầu nghiệp vụ và phê duyệt từng thay đổi có thể mở rộng quyền, nhất là chuyển từ DENY sang PERMIT.

**3. Vì sao test cross-tenant nên bắt đầu từ một fixture vốn được phép đọc?** Khi mọi điều kiện khác đều hợp lệ, việc chỉ thay tenant của tài nguyên rồi nhận DENY chứng minh rõ hơn ràng buộc tenant; một fixture đồng thời thiếu scope có thể bị từ chối vì lý do không liên quan.

**4. Token có role admin nhưng đã bị thu hồi quyền thì test gì?** Test hiệu lực quyền theo nguồn hiện tại, cache/token hết hạn và thời gian thu hồi cam kết; xác minh hành động nhạy cảm không dựa vào role cũ quá thời hạn chấp nhận.

**5. Khi PIP không trả được membership, kết quả an toàn là gì?** Không cấp quyền. API có thể trả mã lỗi thích hợp theo hợp đồng, nhưng không được biến việc thiếu dữ liệu hay lỗi PDP/PIP thành quyết định cho phép.

## 10. Những nguyên tắc cần nhớ

Một bộ **policy test** tốt phải trả lời được ba câu: **quy tắc có đúng không**, **hệ thống có áp quy tắc ở mọi đường thực thi không**, và **khi quyền, tài nguyên hoặc phiên bản policy thay đổi, hệ thống còn giữ các bất biến bảo mật không**. Hãy bắt đầu từ đặc tả rõ ràng, dùng bảng quyết định với cả PERMIT lẫn DENY, kiểm thử RBAC/ABAC và quyền trên từng object/tenant, cố định đầu vào để tái lập, và kiểm tra tích hợp thật trước khi phát hành. Quy tắc chung là **mặc định từ chối, kiểm tra ở server và không cho phép dữ liệu đầu vào chưa được xác minh quyết định quyền truy cập**.

### Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — nguyên tắc kiểm tra quyền phía server, least privilege, deny by default và test phân quyền.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — kiểm tra quyền trên từng đối tượng.
- [NIST SP 800-162: Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/final) — mô hình quyết định quyền dựa trên thuộc tính.
- [Open Policy Agent — Policy Testing](https://www.openpolicyagent.org/docs/policy-testing) — ví dụ về kiểm thử chính sách với OPA/Rego.
