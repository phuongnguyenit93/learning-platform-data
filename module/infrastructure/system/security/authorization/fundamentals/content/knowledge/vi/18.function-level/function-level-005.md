# HTTP method và function trong Function-level Authorization

## 1. Vì sao HTTP method không đủ để xác định quyền thực hiện function?

Trong ứng dụng web và API, client gọi một **đường dẫn** bằng một **HTTP method** như `GET`, `POST`, `PATCH` hoặc `DELETE`. Backend định tuyến yêu cầu đó tới một **function** (chức năng nghiệp vụ). Chính function mới quyết định tác động thật: đọc tài liệu, tạo bình luận, phê duyệt hóa đơn, xuất dữ liệu, xóa tài nguyên hoặc cấp vai trò.

Ví dụ, cùng sử dụng `POST` nhưng:

```http
POST /documents/D42/comments       # Tạo bình luận
POST /documents/D42/publish        # Phát hành tài liệu
POST /documents/D42/export         # Xuất dữ liệu
POST /tenants/T1/roles/grants      # Cấp quyền cho người khác
```

Bốn yêu cầu có **bốn ý nghĩa bảo mật khác nhau**. Người được tạo bình luận không đương nhiên được phát hành tài liệu; người có quyền xuất dữ liệu không đương nhiên được cấp vai trò quản trị.

Ngược lại, `GET /documents/D42` và `HEAD /documents/D42` có thể đều làm lộ **sự tồn tại hoặc metadata của đúng một object**. Dù `HEAD` không trả response body, một endpoint xử lý `HEAD` không kiểm tra quyền vẫn có thể tiết lộ thông tin.

**Function-level authorization** là việc xác minh chủ thể được gọi **chức năng cụ thể** hay không. HTTP method là thông tin đầu vào của bộ định tuyến và một phần hợp đồng giao thức, **không phải permission** và càng không phải một quyết định `PERMIT`.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này kết nối chức năng API với mô hình **subject – action – resource – context**, RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **HTTP method**, **route**, **handler/function**, **business action** và **permission**.
2. Thiết kế bảng ánh xạ route–method–action cho API, bao gồm những function nhạy cảm.
3. Nhận diện lỗi **Broken Function Level Authorization (BFLA)** và phân biệt với **Broken Object Level Authorization (BOLA/IDOR)**.
4. Bảo vệ đúng các đường `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`, RPC và job nền.
5. Cài đặt PEP ở server sao cho **quyền trên function**, **quyền trên resource cụ thể** và **ràng buộc tenant/context** đều được kiểm tra.
6. Xây dựng ma trận kiểm thử phát hiện bypass do route, HTTP method, middleware và đường thực thi phụ.

## 2. Các lớp khái niệm không được đánh đồng

Một yêu cầu đi qua các lớp có nhiệm vụ khác nhau:

| Khái niệm | Vai trò | Ví dụ | Có phải bằng chứng đủ quyền? |
| --- | --- | --- | --- |
| **HTTP method** | Nêu phương thức thao tác theo giao thức | `POST` | **Không** |
| **Route/path** | Chọn tài nguyên và handler | `/documents/D42/publish` | **Không** |
| **Handler/function** | Chạy logic nghiệp vụ | `publishDocument()` | **Không** |
| **Business action** | Diễn đạt thao tác cần được cho phép | `document:publish` | **Chưa**; là tên action |
| **Permission/entitlement** | Biểu thị khả năng được cấp action ở scope nào đó | `document:publish@T1` | Chưa; còn resource/context |
| **Authorization policy** | Quy định điều kiện được gọi function trên object | Role reviewer, cùng tenant, `in_review`, MFA | Đầu vào để đánh giá |
| **Decision tại PDP** | Kết quả đánh giá trên request cụ thể | `PERMIT`/`DENY` | Chỉ `PERMIT` cuối hợp lệ mới cho thực thi |
| **PEP** | Buộc kết quả được áp dụng vào đường thực thi | Middleware/service guard | Chặn các yêu cầu thiếu quyền |

Mẫu tổng quát:

```text
HTTP request
  -> xác thực subject
  -> router chọn handler và business action do server định nghĩa
  -> PEP lấy resource, scope, context từ nguồn tin cậy
  -> PDP evaluate(subject, action, resource, context)
  -> PEP chỉ cho chạy handler khi decision cuối = PERMIT
```

Không nên xây điều kiện kiểu `method === "POST" && user.role === "editor"` rồi cho gọi mọi `POST`. Quy tắc đó không thể phân biệt comment, publish, export và grant-role.

## 3. Ngữ nghĩa HTTP method không phải chính sách cấp quyền

Các HTTP method có ngữ nghĩa về cách request tác động lên tài nguyên. Các khái niệm **safe** và **idempotent** là thuộc tính giao thức, **không nói người dùng có được phép thực hiện hay không**.

| Method | Ngữ nghĩa thông thường | Safe? | Idempotent? | Ghi chú authorization |
| --- | --- | --- | --- | --- |
| `GET` | Lấy biểu diễn của tài nguyên | Có | Có | Đọc dữ liệu riêng tư vẫn phải kiểm tra quyền |
| `HEAD` | Lấy metadata của response giống `GET`, không trả body | Có | Có | Cần chống lộ tồn tại/metadata như đường đọc |
| `OPTIONS` | Hỏi tùy chọn giao tiếp với tài nguyên | Có | Có | CORS preflight không cấp quyền cho request thực |
| `POST` | Xử lý nội dung theo ngữ nghĩa của endpoint | Không | Không được bảo đảm | Có thể tạo, phê duyệt, xuất, tìm kiếm, RPC… |
| `PUT` | Tạo/thay thế trạng thái tài nguyên đích theo hợp đồng | Không | Có | Không đồng nghĩa quyền thay **mọi trường** |
| `PATCH` | Áp dụng tập thay đổi lên tài nguyên | Không | Không mặc định | Phải kiểm tra field, action và state cụ thể |
| `DELETE` | Yêu cầu xóa liên kết tới tài nguyên | Không | Có | Có thể là soft delete; vẫn cần kiểm tra object |

*Safe* nghĩa method được định nghĩa với ngữ nghĩa về cơ bản chỉ đọc; các tác động phụ như logging hoặc thống kê nội bộ có thể xảy ra. *Idempotent* nghĩa việc gửi nhiều yêu cầu giống nhau có cùng **tác động dự kiến lên trạng thái tài nguyên** như gửi một lần, không đồng nghĩa mọi response hay log sẽ giống nhau.

**Ví dụ quan trọng:** `GET /payroll/2026-11` là truy vấn safe theo giao thức nhưng có thể chứa bảng lương mật. Nó **không phải endpoint công khai**. `DELETE /documents/D42` có thể idempotent ở tầng giao thức nhưng vẫn là function nhạy cảm cần quyền xóa.

### Hai bẫy thường gặp

1. **“GET là đọc nên không cần authorization.”** Sai: đối tượng có thể chỉ cho chủ sở hữu, thành viên tenant hoặc người có ACL xem.
2. **“POST/PUT/PATCH/DELETE đều là write nên cùng một quyền.”** Sai: `invoice:approve`, `user:grant-role`, `document:update-content`, `report:export` mang rủi ro và điều kiện khác nhau.

Một API thiết kế hợp HTTP còn có ích cho bảo mật: thao tác thay đổi trạng thái **không nên** ẩn dưới `GET`, vì prefetcher, crawler, cache hoặc link preview có thể vô tình kích hoạt nó. Nhưng việc chọn method đúng **không thay** việc kiểm tra authorization và CSRF.

## 4. BFLA và BOLA: Hai lỗi gần nhau nhưng khác điểm kiểm tra

**Broken Function Level Authorization (BFLA)** xảy ra khi ứng dụng không thực thi đúng giới hạn **ai được gọi một chức năng**. **Broken Object Level Authorization (BOLA)** xảy ra khi ứng dụng cho truy cập **đối tượng không thuộc phạm vi của người gọi**, kể cả khi chức năng nói chung là hợp lệ với vai trò.

| Yêu cầu | Chức năng có phù hợp vai trò? | Object có đúng scope? | Vấn đề nếu cho phép sai |
| --- | --- | --- | --- |
| Viewer gọi `POST /documents/D42/publish` | Không | Có thể cùng tenant | **BFLA**: gọi chức năng publish trái quyền |
| Editor gọi `PATCH /documents/D99/content` của người khác | Có thể được sửa tài liệu của mình | Không | **BOLA/IDOR**: sửa object trái quyền |
| Admin `T1` gọi API quản trị vai trò `T2` | Có quyền quản trị tenant của mình | Không | Vượt scope tenant, có thể liên quan cả hai |
| Reviewer cùng tenant publish tài liệu do mình tạo | Có quyền publish có điều kiện | Vi phạm SoD/context | Lỗi rule nghiệp vụ/object-context authorization |
| User sửa `ownerId` qua endpoint update-content | Có quyền sửa nội dung | Không có quyền sửa field quản trị | Lỗi **field-level authorization/mass assignment** |

Các lớp này phải được kiểm tra cùng nhau:

```text
Có quyền gọi chức năng?
  AND Có quyền trên resource/tenant cụ thể?
  AND Điều kiện trạng thái/context/field có thỏa?
  AND Không có deny/rào chắn bắt buộc nào?
  => Mới có thể tạo PERMIT cuối.
```

Một route được bảo vệ bằng `requireRole("editor")` vẫn có thể mắc BOLA nếu query chỉ theo `id` mà không kiểm tra `ownerId`/tenant. Ngược lại, một query đã lọc đúng tenant nhưng API cho role `viewer` gọi `tenant:grant-admin` vẫn mắc BFLA.

## 5. Thiết kế route–method–function–permission matrix

Một API có nhiều endpoint nên có **bảng ánh xạ tường minh**, do backend/policy owner chịu trách nhiệm. Ví dụ SaaS quản lý tài liệu:

| Method và route | Business function | Action/permission cần xét | Điều kiện cấp quyền minh họa |
| --- | --- | --- | --- |
| `GET /documents` | Liệt kê tài liệu | `document:list` | Chỉ item người gọi được nhìn thấy |
| `GET /documents/:id` | Đọc một tài liệu | `document:read` | Đúng tenant; owner/ACL/classification |
| `HEAD /documents/:id` | Kiểm tra metadata đọc tài liệu | `document:read` hoặc quyền metadata riêng | Không làm lộ đối tượng trái quyền |
| `POST /documents` | Tạo bản nháp | `document:create` | Thành viên tenant có quyền tạo |
| `PATCH /documents/:id/content` | Sửa nội dung | `document:update-content` | Editor là owner; `draft`; chỉ field content |
| `POST /documents/:id/comments` | Thêm bình luận | `document:comment:create` | Có quyền comment; trạng thái cho phép |
| `POST /documents/:id/publish` | Phát hành | `document:publish` | Reviewer, `in_review`, MFA, khác creator |
| `POST /documents/:id/export` | Xuất bản dữ liệu thành file | `document:export` | Quyền xuất riêng; hạn chế classification |
| `GET /documents/:id/download` | Tải file/phiên bản | `document:download` | Quyền tải file riêng hoặc policy quy định |
| `POST /documents/:id/share` | Chia sẻ cho người khác | `document:share` | Quyền quản lý ACL, người nhận phù hợp |
| `DELETE /documents/:id` | Xóa hoặc soft delete | `document:delete` | Quyền xóa riêng; trạng thái và legal hold |
| `POST /tenants/:tenantId/role-grants` | Gán role cho user | `tenant:grant-role` | Tenant admin có thẩm quyền, SoD, audit |
| `OPTIONS /documents/:id` | Preflight/khả năng giao tiếp | Xử lý theo hợp đồng giao thức | Không trả dữ liệu bảo vệ; không làm bypass request thật |

Tên action do **nhóm phát triển định nghĩa thống nhất**, không phải một bộ tên chuẩn áp dụng cho mọi API. Có thể chọn `document:read-metadata` riêng cho `HEAD`, nhưng phải phân tích nguy cơ lộ sự tồn tại, classification hoặc quyền truy cập của object.

### Vì sao cần phân tách `read`, `download`, `export`?

`document:read` có thể chỉ trả vài field dưới dạng JSON, `document:download` có thể tải bản đính kèm, còn `document:export` có thể tổng hợp hàng loạt dữ liệu để chuyển ra ngoài. Các chức năng khác nhau về **mức độ tiết lộ, đối tượng, số lượng và audit**, dù cùng mang tính “đọc”.

Nếu nghiệp vụ muốn dùng một permission cho nhiều endpoint, phải ghi rõ **những function và điều kiện bổ sung nào** nó bao phủ. Không suy ra rằng hễ handler không ghi DB thì chỉ cần quyền chung `read`.

## 6. Điều kiện theo method không được vượt điều kiện theo function

Ví dụ một nhóm role đơn giản:

| Role theo tenant | Đọc tài liệu được phép | Bình luận | Sửa nháp do mình sở hữu | Publish | Export | Cấp role |
| --- | --- | --- | --- | --- | --- | --- |
| `viewer` | Có | Không | Không | Không | Không | Không |
| `editor` | Có | Có điều kiện | Có điều kiện | Không | Không | Không |
| `reviewer` | Có | Có điều kiện | Không | Có điều kiện | Không | Không |
| `data_exporter` | Có | Không | Không | Không | Có điều kiện | Không |
| `tenant_admin` | Theo policy | Theo policy | Không mặc định | Không mặc định | Không mặc định | Có điều kiện |

Trong ví dụ, `tenant_admin` **không tự có mọi action**. Quyền quản trị role và quyền quản trị dữ liệu là hai mục đích riêng; một tenant admin có thể được phép quản trị membership nhưng không được tự xuất dữ liệu `restricted`.

### Ma trận method không tương đương role matrix

Một rule kiểu `POST → editor`, `GET → viewer` không thể bảo vệ chính xác:

- `POST /documents/:id/comments`: editor có thể được bình luận.
- `POST /documents/:id/publish`: chỉ reviewer đủ điều kiện.
- `POST /documents/:id/export`: chỉ data exporter đủ điều kiện.
- `POST /tenants/:id/role-grants`: chỉ người có quyền quản trị cấp role.
- `POST /search`: có thể chỉ thực hiện tìm kiếm, nhưng kết quả vẫn cần giới hạn theo object.

**Business action phải được xác định bởi route/handler đã đăng ký ở server**, không lấy từ chuỗi `action` do client gửi rồi tự tin client đã được phép.

## 7. Thiết kế authorization ở vị trí nào trong request lifecycle?

Một luồng tiêu biểu:

```mermaid
flowchart TD
    A["HTTP method + path + body từ client"] --> B["Router chọn handler hợp lệ"]
    B --> C["Xác thực session/token"]
    C --> D["Xác định business action từ route server"]
    D --> E["PEP lấy subject, tenant, resource, context"]
    E --> F{"Dữ kiện cần thiết có đáng tin?"}
    F -->|Không / lỗi| G["Không thực thi; lỗi xác thực/đánh giá"]
    F -->|Có| H["PDP đánh giá role + action + object + tenant + context"]
    H --> I{"PERMIT cuối hợp lệ?"}
    I -->|Không| J["PEP từ chối; không side effect"]
    I -->|Có| K["Kiểm tra precondition tại lúc dùng/ghi"]
    K --> L{"Precondition còn đúng?"}
    L -->|Không| M["Conflict/từ chối; không thay đổi trái phép"]
    L -->|Có| N["Handler chạy đúng business function"]
    G --> O["Audit lỗi phù hợp"]
    J --> O
    M --> O
    N --> P["Audit quyết định và kết quả action"]
```

**PEP (Policy Enforcement Point)** phải chặn được thực thi thật tại API/service/job. **PDP (Policy Decision Point)** đánh giá policy. **PIP (Policy Information Point)** cung cấp membership, ACL, object state, MFA. **PAP (Policy Administration Point)** quản lý policy, role–permission mapping, version và phát hành.

Với hệ thống phân tán, authorization có thể ở API gateway lẫn service. Gateway thường hữu ích để xác thực và áp chính sách thô, nhưng **service vẫn phải bảo vệ điều kiện trên object/tenant thực tế** mà gateway không đủ dữ liệu để biết.

### Ba câu hỏi khi đặt PEP

1. **Có đường nào khác tới cùng handler/service không?** API public, admin, nội bộ, GraphQL, job, message consumer và file gateway đều cần xem xét.
2. **Có side effect xảy ra trước quyết định không?** Không gửi email, tạo signed URL, thay DB hoặc phát sự kiện bảo vệ trước khi có `PERMIT` phù hợp.
3. **Resource có thể đổi sau đánh giá không?** Cần điều kiện at-use, version, transaction hoặc consistency mechanism phù hợp.

## 8. Map action từ định nghĩa route phía server

Một cách tiếp cận dễ kiểm soát là **đăng ký action một cách tường minh** cùng endpoint. Đoạn mã TypeScript sau là mô hình minh họa, không phải cú pháp bắt buộc của framework cụ thể.

```ts
type DocumentAction =
  | "document:list"
  | "document:read"
  | "document:create"
  | "document:update-content"
  | "document:comment:create"
  | "document:publish"
  | "document:export"
  | "document:download"
  | "document:share"
  | "document:delete";

type TenantAction = "tenant:grant-role";
type BusinessAction = DocumentAction | TenantAction;
type HttpMethod = "GET" | "HEAD" | "POST" | "PATCH" | "DELETE";

type RouteDefinition = {
  method: HttpMethod;
  path: string;
  action: BusinessAction;
  resourceKind: "document" | "document-collection" | "tenant";
};

const protectedRoutes: readonly RouteDefinition[] = [
  { method: "GET", path: "/documents", action: "document:list",
    resourceKind: "document-collection" },
  { method: "GET", path: "/documents/:id", action: "document:read",
    resourceKind: "document" },
  { method: "HEAD", path: "/documents/:id", action: "document:read",
    resourceKind: "document" },
  { method: "POST", path: "/documents", action: "document:create",
    resourceKind: "document-collection" },
  { method: "PATCH", path: "/documents/:id/content",
    action: "document:update-content", resourceKind: "document" },
  { method: "POST", path: "/documents/:id/publish",
    action: "document:publish", resourceKind: "document" },
  { method: "POST", path: "/documents/:id/export",
    action: "document:export", resourceKind: "document" },
  { method: "DELETE", path: "/documents/:id",
    action: "document:delete", resourceKind: "document" },
  { method: "POST", path: "/tenants/:tenantId/role-grants",
    action: "tenant:grant-role", resourceKind: "tenant" },
];
```

Đây là **registry rút gọn**, chưa liệt kê tất cả endpoint ở bảng trước. Trong triển khai thật, phải bảo đảm **mỗi route thực sự được đăng ký đều có action/handler khớp**, không chỉ giữ một bảng cấu hình ít người dùng.

### Những kiểm tra tại lúc build/review

- Không có endpoint nhạy cảm thiếu metadata authorization.
- Một route không bị trùng method + path rồi chọn handler sai do thứ tự đăng ký.
- Thêm route mới buộc người phát triển quyết định action, owner và test.
- Permission có trong catalog; không dùng tên lạ dẫn tới `default allow`.
- Route public thật sự được **đánh dấu công khai có chủ ý**, không coi “không có action” là public.
- Framework được kiểm thử về `HEAD`, `OPTIONS`, slash cuối URL, case, route wildcard và method override.

**Không nên lấy `method + path` raw từ client để tự suy action bằng các quy tắc chuỗi dễ nhầm.** Hãy dựa vào route đã match và cấu hình đã qua review của server.

## 9. Ví dụ TypeScript: policy cho chức năng publish

Giả sử nghiệp vụ document có điều kiện:

1. Chủ thể được xác thực và có membership `active` trong tenant hiện hành.
2. `document:publish` chỉ dành cho role `reviewer` trong tenant đó.
3. Document thực thuộc cùng tenant, có `status=in_review`.
4. Người publish **khác người tạo tài liệu** (dynamic separation of duties).
5. Phiên đã được xác minh MFA.
6. Không có field nào trong body được phép thay `tenantId`, `createdBy`, `ownerId` hoặc tự đặt `status`.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "in_review" | "published" | "archived";
  version: number;
};

type PublishInput = {
  subjectId: string;
  activeTenantId: string;
  action: string;
  membership: Membership | null;
  document: Document | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizePublish(input: PublishInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  if (input.action !== "document:publish") return deny("wrong-function");

  const { membership: m, document: d } = input;
  if (!m || m.active !== true) return deny("membership-not-active");
  if (!d) return deny("document-not-found");

  // Adapter phải kiểm tra schema của ID/role/status từ nguồn dữ liệu.
  if (m.userId !== input.subjectId ||
      m.tenantId !== input.activeTenantId ||
      d.tenantId !== input.activeTenantId) {
    return deny("scope-mismatch");
  }
  if (m.role !== "reviewer") return deny("function-permission-missing");
  if (d.status !== "in_review") return deny("state-not-publishable");
  if (d.createdBy === input.subjectId) return deny("sod-self-approval");
  if (input.mfaVerified !== true) return deny("mfa-required");

  return { effect: "PERMIT", reasonCode: "reviewer-publish-allowed" };
}
```

Đây là **hàm policy thuần**, chỉ minh họa điều kiện `PERMIT`. Nó không đọc database hoặc xác thực session. Trong hệ thống thật cần kiểm tra dữ liệu ở runtime, policy version, denial rules bổ sung và error path. Nếu PIP lỗi khi tải document/membership, không gọi evaluator với dữ liệu giả làm hợp lệ.

### Vì sao `method === POST` vẫn chưa đủ?

`POST /documents/:id/comments` cũng là `POST`, nhưng role `editor` có thể được bình luận. Trong khi đó `POST /documents/:id/publish` chỉ cho reviewer đủ điều kiện, và `POST /tenants/:id/role-grants` còn nhạy cảm hơn. **Chỉ action `document:publish`** mới làm cho evaluator trên được áp dụng.

## 10. Handler ở server: bảo vệ từ điểm vào đến lúc thực thi

Một handler minh họa:

```ts
async function publishDocument(request: Request, documentId: string) {
  // Authentication được xử lý tách biệt; token lỗi thường là 401.
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  // Chỉ nhận payload được định nghĩa cho function publish.
  assertPublishPayload(await request.json());

  let document: Document | null;
  let decision: Decision;
  try {
    const [membership, loadedDocument, mfaVerified] = await Promise.all([
      loadCurrentMembership(session.userId, tenantId),
      loadDocumentByIdAndTenant(documentId, tenantId),
      readVerifiedMfaState(session),
    ]);

    document = loadedDocument;
    decision = authorizePublish({
      subjectId: session.userId,
      activeTenantId: tenantId,
      action: "document:publish", // Từ handler server, không từ body.
      membership,
      document,
      mfaVerified,
    });
  } catch (error) {
    await recordEvaluationFailureBestEffort({
      action: "document:publish",
      resourceId: documentId,
      reasonCode: "authorization-dependency-failed",
    });
    throw new AuthorizationUnavailableError();
  }

  await recordDecisionBestEffort({
    actorId: session.userId,
    action: "document:publish",
    tenantId,
    resourceId: documentId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new ForbiddenError();
  }

  // Không chỉ UPDATE theo id: tenant, trạng thái, version, SoD
  // và quyền cần thiết phải được bảo vệ lúc commit.
  const updated = await publishWithAuthorizationPreconditions({
    actorId: session.userId,
    verifiedTenantId: tenantId,
    documentId: document.id,
    expectedVersion: document.version,
  });

  if (!updated) throw new ConflictOrPermissionChangedError();
  return toAuthorizedDocumentResponse(updated);
}
```

Các hàm adapter/exception ở trên là **giao diện giả định**, không phải tên API của thư viện có sẵn. `assertPublishPayload` có thể yêu cầu body rỗng hoặc một schema rất hẹp; phải từ chối `ownerId`, `tenantId`, `role`, `status` không được phép. `loadDocumentByIdAndTenant` phải lấy **resource thật trong scope**, không tin `tenantId` do client đưa.

### Phân biệt quyết định quyền với kết quả commit

Một lần `PERMIT` có nghĩa tại lúc đánh giá các điều kiện cho phép đã được chứng minh; **không có nghĩa tác vụ publish chắc chắn thành công**. Resource có thể đổi trạng thái hoặc membership bị thu hồi trước khi update. Cần xử lý transaction/consistency đúng nghiệp vụ, rồi audit kết quả commit **riêng** với quyết định authorization.

Nếu nghiệp vụ yêu cầu audit bền vững là điều kiện bắt buộc của publish, nên thiết kế ghi audit/outbox cùng giao dịch; một hàm ghi log best-effort sau commit không đáp ứng được yêu cầu ấy.

## 11. SQL: function-level check và object-level precondition tại lúc ghi

Ví dụ theo phong cách PostgreSQL, một function publish có thể dùng câu lệnh **cập nhật có điều kiện**:

```sql
-- Đầu vào :actor_id, :verified_tenant_id lấy từ session/tenant đã xác minh.
-- Lệnh này không tự xác minh MFA hay toàn bộ policy của ứng dụng.
UPDATE documents AS d
SET status = 'published',
    published_by = :actor_id,
    published_at = CURRENT_TIMESTAMP,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'in_review'
  AND d.created_by <> :actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.status, d.version;
```

`0 row` không có nghĩa chắc chắn thiếu quyền: cũng có thể version/state đã đổi. Cách trả `403`, `404` hay `409` phải dựa vào hợp đồng API và tránh lộ sự tồn tại của resource trái quyền.

Câu SQL là **một lớp bảo vệ** của function, không thay thế PEP/PDP. Đặc biệt, nếu membership nằm ở dịch vụ khác hoặc yêu cầu thu hồi phải hiệu lực tức thì tại commit, một `EXISTS` trong database không tự bảo đảm mọi nguồn đã nhất quán. Cần chiến lược transaction, locking, version/fencing hoặc cơ chế consistency thích hợp.

### Một lỗi phổ biến

```sql
-- SAI: chỉ có id, không có tenant, state, quyền hay version.
UPDATE documents
SET status = 'published'
WHERE id = :document_id;
```

Nếu API chỉ kiểm tra `isLoggedIn=true` rồi chạy câu lệnh này, bất kỳ người đã đăng nhập biết ID nào cũng có thể thử publish. Đó là lỗ hổng function-level kết hợp object-level.

## 12. GET, HEAD, OPTIONS và những đường có thể bị bỏ sót

### GET: dữ liệu đọc vẫn cần policy

Một endpoint `GET` thường không thay đổi trạng thái nhưng có thể lộ **nội dung, metadata, danh sách ID và số lượng bản ghi**. Phải bảo vệ ở server, lọc theo tenant/object **trước khi phân trang, `totalCount`, search hoặc trả field**.

Không dùng một điều kiện “tất cả `GET` đều public”. Một số API công khai thật sự có thể được thiết kế khác, nhưng phải công khai **có chủ ý** và xác định rõ dữ liệu nào được phép xuất hiện.

### HEAD: không có body vẫn có thể lộ sự tồn tại

Một số framework tự ánh xạ `HEAD` tới handler `GET` hoặc xử lý `HEAD` độc lập. Cần kiểm thử ngữ nghĩa thực tế:

- Nếu `GET /documents/D42` cần `document:read`, `HEAD /documents/D42` không được mặc nhiên trả metadata riêng tư.
- Nếu dùng quyền `document:read-metadata` riêng, nó phải được định nghĩa và kiểm thử với object/tenant.
- `Content-Length`, `ETag`, `Last-Modified`, status code hoặc response timing có thể tiết lộ thông tin khi endpoint thiếu policy.

### OPTIONS và CORS preflight

Browser có thể gửi `OPTIONS` trước một cross-origin request. Trả CORS header **không cấp quyền** cho request thực hiện tiếp theo.

```text
Browser:
  OPTIONS /documents/D42/publish    (preflight)
  POST    /documents/D42/publish    (actual request)

Server:
  OPTIONS -> xử lý CORS theo hợp đồng, không publish, không lộ dữ liệu
  POST    -> xác thực + authorize(document:publish) + thực thi
```

Không nhầm **CORS** với **authorization**. CORS quy định browser có được đọc response từ origin khác theo chính sách trình duyệt hay không; nó không ngăn một client HTTP khác gọi API trực tiếp. Cũng không nên xem một preflight thành công là chứng cứ người dùng có quyền publish.

### Những method ít dùng

`TRACE`, `CONNECT` hoặc các method mở rộng cần được quản lý rõ theo gateway/router và mục đích phục vụ. Nếu API không hỗ trợ, nên chặn theo cấu hình phù hợp. Tuy nhiên, từ chối method không hỗ trợ chỉ là **kiểm soát giao thức**, không thay thế authorization các method hợp lệ.

## 13. PUT, PATCH, DELETE: cùng là thao tác ghi nhưng không cùng permission

| Request | Ngữ nghĩa API | Kiểm tra cần thiết |
| --- | --- | --- |
| `PUT /documents/D42` | Thay thế representation theo hợp đồng | Chỉ field được phép thay; state/tenant/version |
| `PATCH /documents/D42/content` | Chỉnh sửa nội dung | `document:update-content`, owner và `draft` |
| `PATCH /documents/D42/metadata` | Chỉnh sửa metadata | Permission riêng nếu có classification/owner |
| `DELETE /documents/D42` | Xóa hoặc soft delete | `document:delete`, retention, legal hold |
| `POST /documents/D42/restore` | Khôi phục | `document:restore`, state và approver riêng |

**PUT idempotent không đồng nghĩa một role được thay toàn bộ object.** Nếu JSON cho phép sửa `ownerId`, `tenantId`, `classification` hoặc `status` mà API chỉ kiểm tra `document:update-content`, kẻ tấn công có thể lợi dụng **mass assignment**.

Với `PATCH`, phải kiểm tra **tập field thực sự có trong payload và thay đổi dự kiến**, không chỉ method. Một tài liệu có thể được phép sửa nội dung nhưng không được đổi trạng thái trực tiếp từ `draft` sang `published`.

`DELETE` có thể được triển khai bằng soft delete; việc soft delete không thay đổi requirement về quyền. Các đường đọc bản đã xóa, khôi phục, dọn dẹp/retention hoặc file đính kèm cũng cần kiểm tra riêng.

## 14. Method override, proxy và routing: tránh đường vòng qua guard

Một số stack hỗ trợ header hoặc form parameter dạng `X-HTTP-Method-Override`, `_method=DELETE` hoặc rewrite method tại proxy. Đây là tính năng tương thích, **không phải cơ chế authorization**.

Lỗi có thể xảy ra nếu:

1. Authorization middleware kiểm tra **method gốc là `POST`** và cho phép `document:comment:create`.
2. Một tầng phía sau chuyển nó thành **`DELETE`**.
3. Router/service thực thi delete trong khi permission được kiểm tra cho comment.

**Yêu cầu an toàn:** toàn bộ pipeline phải thống nhất một **method/route/action canonical cuối cùng** được chọn để chạy handler. Nếu hỗ trợ method override, cần cấu hình trust và thứ tự xử lý sao cho authorization áp lên **chính function sau dispatch**, không chỉ method ban đầu. Nếu không có nhu cầu, tắt override.

### Những khác biệt route cần kiểm thử

| Trường hợp | Câu hỏi kiểm tra |
| --- | --- |
| `GET /documents/D42` so với `HEAD /documents/D42` | Có cùng rào chắn dữ liệu không? |
| `/admin/users` so với `/api/admin/users` | Có endpoint quản trị nào đi đường phụ thiếu guard? |
| Slash cuối, uppercase/lowercase, URL encoding | Router và middleware có match khác nhau không? |
| Route wildcard `/:id` và route cụ thể `/export` | Có xử lý nhầm tham số hoặc rơi vào handler ít bảo vệ? |
| Gateway rewrite URL/method | Service đang đánh giá action tương ứng handler thật không? |
| Method override | Guard kiểm tra method trước hay sau override? |
| API version cũ | v1 có còn endpoint từng được bảo vệ yếu hơn v2 không? |

Không tự suy rằng vì `/api/v2/...` đã được bảo vệ thì `/api/v1/...`, API nội bộ hay một route alias chắc chắn có policy tương đương.

## 15. RPC, GraphQL, gRPC, WebSocket và job không theo bảng REST đơn giản

Nhiều hệ thống sử dụng `POST` cho **mọi function**:

```http
POST /rpc
Content-Type: application/json

{"method":"invoice.approve","params":{"invoiceId":"INV-42"}}
```

Ở đây method HTTP chỉ là `POST`; function thật là `invoice.approve`. Backend phải ánh xạ **operation đã được server công nhận** tới action `invoice:approve`, sau đó xác minh permission và object. Không tin một trường client khai `isAdmin=true`.

### Các loại giao diện

| Giao diện | Function thực tế nằm ở đâu? | Cần thực thi quyền tại đâu? |
| --- | --- | --- |
| REST | Route + method chọn handler | Route guard và service chứa action |
| GraphQL | Query/mutation và từng resolver/field | Resolver hoặc service dùng chung; field/object policy |
| JSON-RPC | Tên operation trong request | Dispatcher allowlist + handler + business service |
| gRPC | Service/method RPC | Interceptor phù hợp và domain service |
| WebSocket | Loại message và resource ID | Mỗi message/action, không chỉ lúc mở kết nối |
| Message queue | Job type, actor, tenant, resource | Worker/consumer trước side effect |
| CLI/admin task | Command/operation | Command handler/service với identity và scope |

Một lần xác thực kết nối WebSocket hoặc service-to-service **không cấp quyền cho mọi message/operation**. Nếu một backend service function có thể được gọi từ nhiều transport, nên đưa logic authorization quan trọng vào **domain/service boundary** thay vì chỉ phụ thuộc controller HTTP.

### Đặc biệt với GraphQL

`query` không tự đồng nghĩa “public read”; resolver có thể trả dữ liệu riêng tư. `mutation` không thay cho permission cụ thể. Một request GraphQL có thể yêu cầu nhiều field và nhiều object, mỗi đường dữ liệu cần chính sách tương ứng, không chỉ kiểm tra operation tổng quát rồi trả toàn bộ nested resources.

## 16. Function-level và object-level cùng cần thiết cho list, bulk, export

### Danh sách và tìm kiếm

`document:list` cho phép gọi chức năng truy vấn danh sách, nhưng không cho phép trả **mọi** tài liệu. Truy vấn phải giới hạn theo tenant, ACL, ownership/classification và state; áp giới hạn trước khi phân trang và tính tổng số:

```sql
-- Ví dụ chỉ áp dụng cho policy viewer đọc tài liệu internal published.
-- Trước đó server phải xác thực user và membership ở tenant.
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.status = 'published'
  AND d.classification = 'internal'
ORDER BY d.id
LIMIT :page_size;
```

Truy vấn này **chưa áp ACL/owner cho những policy khác**, vì thế không được dùng thay thế mọi rule. Nếu cần trả tài liệu `restricted` theo ACL, phải thêm predicate tương đương policy thật và giữ đúng projection.

### Bulk operation

Với `POST /documents/bulk-publish`, một role có permission `document:publish` không có nghĩa **mọi document trong danh sách đều publish được**. Phải xét từng object: tenant, state `in_review`, khác creator, version và MFA. API cần định nghĩa rõ **all-or-nothing** hoặc **partial success**, và không để một item hợp lệ kéo theo item khác tenant.

### Export và signed download URL

Lệnh `POST /documents/D42/export` có thể được phép tạo một job, nhưng **lúc công bố file** phải tuân theo chính sách thời điểm thực thi/thu hồi. Nếu cấp signed URL quá rộng, không giới hạn object hoặc thời hạn, bảo vệ endpoint tạo URL chưa đủ. Gateway tải file, object storage và job nền phải thực thi phạm vi đã cấp đúng thiết kế.

**Function permission mở quyền gọi thao tác; không tự mở quyền trên mọi object mà thao tác đó chạm tới.**

## 17. CSRF, idempotency và authorization là những kiểm soát riêng

Không nên dùng một kiểm soát để suy ra kiểm soát còn lại:

| Khái niệm | Bảo vệ khỏi vấn đề gì? | Có thay authorization? |
| --- | --- | --- |
| **Authentication** | Người gọi/phiên là ai | Không |
| **Function-level authorization** | Chủ thể có được gọi action này không | Là một lớp cần thiết, chưa đủ object |
| **Object-level authorization** | Chủ thể có được thao tác object cụ thể không | Là một lớp cần thiết, chưa đủ mọi điều kiện |
| **CSRF protection** | Browser bị lợi dụng gửi hành động với cookie/credential tự động | Không |
| **Idempotency key** | Retry thao tác không tạo tác động trùng ngoài ý muốn | Không |
| **Input validation** | Dữ liệu có kiểu/cấu trúc/giới hạn hợp lệ | Không |
| **Rate limiting** | Hạn chế tần suất thao tác | Không |
| **CORS** | Quyền đọc response cross-origin trong browser | Không |

Ví dụ `POST /invoices/approve` có CSRF token hợp lệ vẫn phải kiểm tra user có `invoice:approve`, hóa đơn thuộc tenant đúng và chưa được duyệt. Một request có idempotency key hợp lệ cũng không đương nhiên được phép thực thi.

Trong các app dùng cookie phiên, cần bảo vệ những function thay đổi trạng thái khỏi CSRF bằng cơ chế phù hợp; không thiết kế một `GET` thực hiện thay đổi nghiệp vụ rồi tin rằng chỉ browser có nút bấm mới gọi được.

## 18. Phân biệt phản hồi HTTP khi function bị chặn

Trả mã lỗi đúng giúp vận hành và tránh che giấu lỗ hổng:

| Tình huống | Mã thường dùng | Điều cần giữ |
| --- | --- | --- |
| Session/token không hợp lệ | `401 Unauthorized` | Không gọi chức năng bảo vệ |
| Chủ thể xác thực nhưng thiếu quyền function | `403 Forbidden` | Không side effect |
| Không được phép thấy object hoặc object không tồn tại | `404 Not Found` (theo API) | Không xác nhận sự tồn tại của object nhạy cảm |
| Method không hỗ trợ cho route | `405 Method Not Allowed` | Không rơi vào handler khác để bypass; `Allow` theo hợp đồng |
| State/version thay đổi trước commit | `409 Conflict` | Không ghi theo precondition cũ |
| Payload sai schema | `400 Bad Request` hoặc `422` theo hợp đồng | Không thực thi field/action trái phép |
| PIP/PDP hoặc cấu hình policy lỗi | `500`/`503` tùy nguyên nhân | Không mặc định cấp quyền |

**Không phải cứ lỗi authorization thì trả `403`.** Nếu một request không thể được đánh giá do PIP timeout, có thể là lỗi vận hành; dù chọn `503`, PEP vẫn phải chặn function. Một method không hợp lệ (`405`) cũng không được tự chuyển sang `GET`/`POST` “gần giống” cho tiện.

### Nội dung audit nên có

```json
{
  "event": "authorization.function_decision",
  "requestId": "req-1042",
  "subjectId": "u17",
  "tenantId": "T1",
  "httpMethod": "POST",
  "routeTemplate": "/documents/:id/publish",
  "action": "document:publish",
  "resourceType": "document",
  "resourceId": "D42",
  "effect": "DENY",
  "reasonCode": "function-permission-missing",
  "policyVersion": "document-access-v4"
}
```

Audit cần phản ánh **route template/operation đã match**, không chỉ URL raw chứa dữ liệu người dùng. Đừng ghi access token, mật khẩu, nội dung tài liệu, dữ liệu nhạy cảm trong body hoặc thông tin khác tenant cho người không có quyền đọc log.

Với thao tác ghi, nên ghi **quyết định authorization** và **kết quả commit** riêng. `PERMIT` không chứng minh database đã thay đổi; phản hồi lỗi sau commit cũng không tự rollback side effect.

## 19. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách làm an toàn |
| --- | --- | --- |
| `if (method === "GET") allow()` | Lộ dữ liệu qua GET/HEAD | Policy đọc theo function/object |
| `if (method === "POST") requireEditor()` | Viewer có thể gọi function admin/export | Mapping action tường minh cho từng route |
| Chỉ ẩn nút publish ở frontend | Gọi API trực tiếp vẫn publish | PEP tại server/service |
| `requireLogin()` cho mọi endpoint | User thường gọi được thao tác admin | Authorization riêng theo business action |
| Kiểm tra role nhưng không kiểm tra tenant/id | BOLA/IDOR hoặc truy cập chéo tenant | Phân quyền object/tenant tại server |
| Role admin chung vượt mọi endpoint | Quyền vượt nhu cầu | Scope và permission/action theo nghiệp vụ |
| Cho `PATCH` cập nhật mọi field | Mass assignment, đổi role/owner/status | Field allowlist và action riêng |
| API v2 có guard, v1 thiếu guard | Bypass bằng phiên bản cũ | Kiểm kê và kiểm thử mọi route đang mở |
| `HEAD`/`OPTIONS` trả metadata riêng | Lộ sự tồn tại hoặc thông tin | Phân loại nội dung response và hạn chế dữ liệu |
| Method override sau authorization | Guard kiểm tra một action, handler làm action khác | Canonical dispatch/action trước enforcement |
| Chỉ guard controller, bỏ qua worker/RPC | Thao tác phụ có thể vượt quyền | Domain service/worker enforcement phù hợp |
| Cache `PERMIT` chung cho mọi method/path | Quyền của read được dùng cho publish | Key theo action, subject, tenant, resource, context |
| Exception PDP/PIP trả `true` | Lỗi hệ thống thành quyền | Fail-closed, audit lỗi |
| Tưởng CORS/CSRF/rate limit là RBAC | Client ngoài browser vẫn có thể gọi trái quyền | Thiết kế từng kiểm soát độc lập |

## 20. Ma trận kiểm thử HTTP method và function

Không chỉ unit test hàm policy: cần **integration test qua router thật**, xác minh response, dữ liệu trả về, DB và side effect khi yêu cầu bị từ chối.

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| F01 | Viewer `GET /documents/D42` được phép đọc | `PERMIT` nếu object/context hợp lệ |
| F02 | Viewer `POST /documents/D42/publish` | `DENY`, không publish |
| F03 | Editor `POST /documents/D42/comments` trong state hợp lệ | Có thể `PERMIT` |
| F04 | Editor dùng cùng `POST` để publish | `DENY` |
| F05 | Reviewer publish tài liệu `in_review`, khác creator, MFA | `PERMIT` với ràng buộc dữ liệu |
| F06 | Reviewer tự publish tài liệu do mình tạo | `DENY` theo SoD |
| F07 | Reviewer publish tài liệu còn `draft` | Không thực hiện transition |
| F08 | Reviewer thiếu MFA | Không publish |
| F09 | User có role ở T1, document nằm T2 | Không truy cập chéo tenant |
| F10 | Editor sửa `PATCH /documents/D42/content` của owner khác | Không ghi trái quyền |
| F11 | Editor gửi payload content kèm `ownerId` | Từ chối field không hợp lệ |
| F12 | Viewer `DELETE /documents/D42` | `DENY`, document không bị xóa |
| F13 | Tenant admin `POST /tenants/T1/role-grants` hợp lệ | Chỉ cấp role đúng scope/SoD |
| F14 | Tenant admin T1 cấp role cho người T2 trái chính sách | `DENY`, không có grant |
| F15 | `GET` vào endpoint admin nhạy cảm | Không public chỉ vì GET |
| F16 | `HEAD` trên document không được phép đọc | Không lộ metadata nhạy cảm |
| F17 | `OPTIONS` preflight thành công rồi `POST` không đủ quyền | `POST` vẫn bị chặn |
| F18 | Method không hỗ trợ trên endpoint | `405`/xử lý chuẩn; không dispatch nhầm |
| F19 | Method override cố biến POST thành DELETE | Không vượt guard action DELETE |
| F20 | API v1 và v2 cùng function publish | Cả hai thực thi policy tương đương |
| F21 | Route wildcard hoặc URL encoding biến đổi | Chọn đúng handler/guard, không bypass |
| F22 | JSON-RPC `method=invoice.approve` bởi viewer | Không được phê duyệt dù HTTP là POST |
| F23 | GraphQL mutation publish bởi role không đủ | Resolver/service từ chối |
| F24 | WebSocket mở hợp lệ rồi gửi message nhạy cảm | Mỗi action vẫn bị kiểm tra |
| F25 | Worker nhận job publish sau thu hồi role | Không thực thi trái quyền theo hợp đồng |
| F26 | GET list kèm filter tenant khác | Kết quả/count không rò rỉ dữ liệu |
| F27 | Bulk publish gồm một object khác tenant | Item đó không bị publish |
| F28 | PDF/download URL được tạo từ API export | Đúng action, scope, TTL và kiểm tra công bố |
| F29 | PIP timeout khi tải membership | Không có `PERMIT`; không side effect |
| F30 | PDP trả `INDETERMINATE` | PEP không chạy handler |
| F31 | Document đổi state/version sau `PERMIT` | Update có điều kiện không khớp |
| F32 | Token hết hạn nhưng request có action hợp lệ | Authentication chặn trước function |
| F33 | Decision cache của `document:read` dùng cho `document:publish` | Không tái sử dụng nhầm permission |
| F34 | Action không có trong permission catalog | Default deny |
| F35 | Gọi trực tiếp service function từ đường nội bộ | Không bypass authorization boundary |

### Bất biến cần chứng minh

```text
Không có PERMIT cuối cùng hợp lệ cho action đã match
  => Không thực thi function bảo vệ.

Cùng HTTP method nhưng business action khác nhau
  => Không tự chia sẻ permission.

Subject có permission function nhưng không có quyền trên resource
  => Không thực thi trên resource đó.

Subject chỉ có membership ở T1 và resource thuộc T2
  => Không vượt ranh giới tenant bằng route/method khác.

Lỗi PIP/PDP, method override hoặc router alias
  => Không tạo nhánh bypass authorization.
```

Với action ghi, test cần đọc lại DB sau request bị từ chối để xác nhận **không có thay đổi**; với export/list/download cần kiểm tra **không có dữ liệu hoặc signed URL trái quyền** được công bố.

## 21. Bài tập vận dụng: API quản lý hóa đơn đa tenant

Một hệ thống có hai tenant `A`, `B`, các role `employee`, `finance_reviewer`, `finance_approver`, `tenant_admin`. Hóa đơn có `id`, `tenantId`, `createdBy`, `status`, `amountMinorUnits`, `version`.

Danh sách endpoint hiện có:

```text
GET    /invoices
GET    /invoices/{id}
POST   /invoices
PATCH  /invoices/{id}
POST   /invoices/{id}/submit
POST   /invoices/{id}/approve
POST   /invoices/{id}/export
DELETE /invoices/{id}
POST   /rpc
```

Yêu cầu nghiệp vụ:

- Employee được tạo hóa đơn và sửa hóa đơn `draft` do mình tạo, trong đúng tenant.
- Reviewer đọc hóa đơn `submitted` ở tenant của mình.
- Approver được duyệt `submitted` trong hạn mức, không do mình tạo, với MFA hợp lệ.
- `invoice:export` chỉ dành cho nhóm được cấp riêng; không suy từ quyền đọc.
- Tenant admin chỉ quản trị membership của tenant mình; không tự được `invoice:approve` hoặc xuất toàn bộ dữ liệu.
- RPC `POST /rpc` có function `invoice.approve` và `invoice.export` phải áp dụng đúng policy như REST.

**Nhiệm vụ:**

1. Lập bảng **method + path → function → business action → role/điều kiện** cho các endpoint.
2. Giải thích vì sao không thể dùng một rule `if (method === "POST") allowFinance()` cho submit, approve, export và RPC.
3. Xác định nơi PEP, PDP, PIP thực hiện các kiểm tra function, tenant, object state và SoD.
4. Thiết kế policy cho `invoice:approve`: membership active, đúng tenant, `submitted`, khác creator, trong hạn mức, MFA hợp lệ.
5. Đề xuất schema payload của `PATCH /invoices/{id}` để ngăn người tạo tự đổi `status=approved`, `createdBy`, `tenantId`.
6. Thiết kế câu lệnh cập nhật có điều kiện theo `tenant_id`, `status`, `version` và quyền còn hiệu lực ở thời điểm cần thiết.
7. Lập ít nhất 12 ca test: role sai, object khác tenant, URL ID bị đổi, HEAD/OPTIONS, RPC, API alias, method override, cache stale, PDP timeout, batch/export và race.
8. Đề xuất audit event chứa route template, method, action, resource, policy version, quyết định và kết quả commit.

**Gợi ý đối chiếu:** `POST /invoices/{id}/approve` phải gắn action `invoice:approve`, khác `POST /invoices/{id}/export`. Approver ở tenant A không được duyệt hóa đơn của B; một request đúng role nhưng hóa đơn do chính mình tạo vẫn bị từ chối. Việc frontend ẩn nút approve không phải enforcement, còn một `PERMIT` trước commit không bảo đảm hóa đơn vẫn ở state `submitted` khi ghi.

## 22. Checklist thiết kế Function-level Authorization

- [ ] Mọi route/operation có **business action** rõ ràng và owner nghiệp vụ.
- [ ] Không suy permission chỉ từ HTTP method hoặc tên endpoint không được review.
- [ ] Có permission catalog, role–permission mapping, scope tenant/project và rule object/context.
- [ ] Function nhạy cảm như approve, export, share, grant-role, delete được tách khỏi quyền chung.
- [ ] Xác thực subject được thực hiện trước khi cấp quyền.
- [ ] PEP ở server/service buộc quyết định `PERMIT` trước side effect.
- [ ] Role/membership được xác minh ở **đúng tenant**, object thật được tải từ nguồn tin cậy.
- [ ] Rào chắn object state, ownership, ACL, classification, MFA và field-level được áp khi cần.
- [ ] Có xử lý rõ `GET`, `HEAD`, `OPTIONS`, `PUT`, `PATCH`, `DELETE` và các method không hỗ trợ.
- [ ] CORS, CSRF, input validation, idempotency được xử lý **bổ sung**, không dùng thay authorization.
- [ ] Method override, proxy rewrite, route alias, API version cũ và wildcard không tạo đường bypass.
- [ ] GraphQL/RPC/gRPC/WebSocket/job đều dùng chính sách tương đương ở business function.
- [ ] List, bulk, export, download không được vượt quyền trên từng object hoặc tập dữ liệu.
- [ ] Thao tác ghi có transaction/version/precondition đúng thời điểm; không bỏ qua TOCTOU.
- [ ] Lỗi PIP/PDP hoặc thiếu policy không biến thành `PERMIT` ngầm.
- [ ] Audit ghi method, matched route, business action, object, tenant, policy version và kết quả.
- [ ] Ma trận test có cả happy path, DENY, chéo tenant, method spoofing, đường API phụ và side effect.

## 23. Ghi nhớ

**HTTP method mô tả ngữ nghĩa giao thức, còn function-level authorization quyết định ai được gọi một chức năng nghiệp vụ.** `GET` không tự là public; `POST` không đồng nghĩa mọi thao tác ghi có chung quyền; `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS` đều cần xử lý theo đúng hợp đồng và mức độ tiết lộ. Hãy **ánh xạ route/operation tới action do server định nghĩa**, kiểm tra role/permission cùng **resource, tenant, object state và context** tại PEP/PDP, chỉ chạy handler với `PERMIT` cuối hợp lệ, đồng thời bảo vệ đường API phụ và thời điểm commit. Đây là cách ngăn cả **Broken Function Level Authorization** lẫn những lỗ hổng liên quan như **BOLA/IDOR, mass assignment và bypass qua method/route**.
