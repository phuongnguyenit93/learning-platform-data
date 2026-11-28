# Route authorization: Phân quyền đường dẫn trong ứng dụng web

## 1. Route authorization là gì?

**Route authorization** là việc đánh giá và thực thi chính sách **ai được truy cập một đường dẫn web hoặc thực hiện chức năng gắn với đường dẫn ấy**, trên tài nguyên và tenant nào, trong ngữ cảnh nào. Route có thể là trang HTML render ở server, trang giao diện SPA, server loader, server action hoặc endpoint chuyên dùng để nhận dữ liệu.

Ví dụ một SaaS quản lý tài liệu có các route:

```text
/login                                  → trang đăng nhập
/t/T1/dashboard                         → tổng quan tenant T1
/t/T1/documents                         → danh sách tài liệu trong T1
/t/T1/documents/D42                     → chi tiết tài liệu D42
/t/T1/documents/D42/edit                → giao diện sửa D42
/t/T1/documents/D42/approval            → giao diện duyệt D42
/platform/support                       → console hỗ trợ toàn hệ thống
```

Đăng nhập hợp lệ không có nghĩa một user được mở mọi route; có `editor@T1` không cho phép xem trang quản trị `T2`; và **được mở giao diện chỉnh sửa không tự cấp quyền gọi API sửa tài liệu**. Quyết định cuối phải xem **subject – action – resource – context** tại server, không chỉ dựa vào địa chỉ URL hoặc state của trình duyệt.

Ví dụ nếu An là `viewer@T1` và D42 là bản nháp riêng của Bình, nhập thẳng URL `/t/T1/documents/D42/edit` không được trả nội dung nháp hoặc form có dữ liệu nhạy cảm. Chỉ ẩn liên kết “Chỉnh sửa” trên sidebar là **điều chỉnh UX**, không phải rào chắn bảo mật.

Bài thuộc chương **Web authorization**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**: nắm nền tảng phân quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh, phân biệt xác thực với cấp quyền; thực hành RBAC, ABAC, quyền object/tenant, server-side enforcement, policy, audit và kiểm thử truy cập trái phép.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **route authorization**, authentication, điều hướng UI, quyền gọi API và quyền theo object/field.
2. Lập danh mục route → route action → resource loader → rule với **default deny** cho route được bảo vệ.
3. Thiết kế guard cho **SSR, SPA, nested/dynamic route, loader, server action, RPC/GraphQL**.
4. Đối chiếu **tenant membership, permission, object ownership/state, SoD, MFA** từ dữ liệu đáng tin cậy.
5. Giải thích giới hạn của redirect, protected layout, ẩn menu, middleware và cache/prefetch.
6. Thiết kế ví dụ TypeScript/SQL có PEP/PDP, bộ lọc field và precondition tại commit.
7. Kiểm thử deep link, thay URL, back/forward, nhiều tab, role revocation và các đường bypass.

## 2. Những khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller thật là ai? | Session đã xác minh là `user-an` |
| **Route authorization** | Caller có được truy cập chức năng của route không? | `document:read-page` tại `/documents/D42` |
| **Function-level authorization** | Có được gọi thao tác nghiệp vụ không? | `document:publish` |
| **Object-level authorization** | Có quyền với object cụ thể không? | Chỉ tài liệu thuộc T1 và được chia sẻ |
| **Tenant isolation** | Có giữ ranh giới tenant không? | Role ở T1 không dùng trên T2 |
| **Field-level authorization** | Được xem/sửa field nào? | Có title nhưng không có `internalNotes` |
| **Navigation guard** | UI có hiển thị/chuyển trang không? | Ẩn nút, điều hướng sang `/forbidden` |
| **PEP** | Ai ngăn dữ liệu/side effect trái quyền? | Server loader/handler hoặc domain service |
| **PDP/PIP/PAP** | Ai quyết định, cung cấp dữ kiện, quản lý policy? | Policy engine, membership store, policy admin |

**Route authorization không thay API authorization.** Trang `/documents/D42/edit` có thể bị từ chối, nhưng nếu `PATCH /api/documents/D42` vẫn được gọi trực tiếp và sửa thành công, hệ thống vẫn có lỗ hổng. Ngược lại, API an toàn nhưng trang server-rendered công bố dữ liệu nháp trong HTML trước khi redirect cũng là lỗi.

### Hai hành động khác nhau trên cùng đường dẫn

```http
GET  /t/T1/documents/D42/edit      -> document:edit-page (đọc dữ liệu form)
POST /t/T1/documents/D42/edit      -> document:update-content (ghi dữ liệu)
```

Không tự gộp hai request thành một permission. `GET` cần quyền **đọc nội dung cho form**; `POST` cần quyền **sửa** với field allowlist và điều kiện state/version tại commit. Nếu framework dùng server action có URL khác hoặc một ID action ẩn trong body, vẫn phải map đến action nghiệp vụ **do server xác định**.

## 3. Mô hình bốn thành phần cho route

Một quyết định cần bốn trục:

```text
subject: user-binh, editor@T1, membership active
action:  document:edit-page
resource: D42, tenant=T1, creator=user-binh, status=draft
context: verifiedTenant=T1, trusted session, policyVersion=v4
```

Khi route `/t/T1/documents/D42/edit` được yêu cầu, **`T1` và `D42` trong URL chỉ là tham số do caller lựa chọn**, không phải chứng minh quyền. Backend phải:

1. Xác minh danh tính actor từ session/token.
2. Xác minh actor có membership hợp lệ tại tenant được chọn.
3. Tải D42 từ nguồn có thẩm quyền và kiểm D42 thuộc đúng tenant.
4. Xác định action từ route/handler đã match, không từ `body.action` tự khai.
5. Xét role, owner/ACL, state, context và các deny bắt buộc.
6. Chỉ lấy/serialize dữ liệu khi có `PERMIT` hợp lệ và đúng field policy.

```text
canViewEditPage(actor, doc, ctx) =
  authenticated(actor)
  AND activeMembership(actor, ctx.verifiedTenant)
  AND hasPermission(actor, "document:edit-page", ctx.verifiedTenant)
  AND doc.tenantId == ctx.verifiedTenant
  AND doc.creatorId == actor.id
  AND doc.state == draft
  AND doc.classification == internal
  AND noMandatoryDeny
```

Đây là một **policy mẫu**, không phải yêu cầu bắt buộc cho mọi hệ thống. Một ứng dụng có thể cho editor sửa tài liệu thuộc team, nhưng lúc đó cần thêm relationship/ACL có provenance và scope chính xác.

## 4. Ví dụ xuyên suốt: Portal đa tenant

Giả định:

| Chủ thể | Quyền theo tenant | Quan hệ |
| --- | --- | --- |
| An | `viewer@T1` | Xem tài liệu published của T1 |
| Bình | `editor@T1` | Người tạo D42, D43 |
| Chi | `reviewer@T1` | Duyệt tài liệu in_review, không tự duyệt tài liệu mình tạo |
| Dũng | `viewer@T2` | Không có membership T1 |
| Support-7 | `support_agent@platform` | Chỉ vào support console theo ticket/phê duyệt |

| Resource | Tenant | State | Creator | Classification |
| --- | --- | --- | --- | --- |
| D42 | T1 | `draft` | Bình | `internal` |
| D43 | T1 | `in_review` | Bình | `internal` |
| D44 | T1 | `published` | Bình | `internal` |
| D90 | T2 | `published` | Dũng | `internal` |

Chính sách mẫu:

- User đã xác thực nhưng **không thuộc T1** không được dùng T1 URL để lấy dữ liệu.
- `viewer@T1` có thể xem D44, không xem nháp D42 hay D43 đang review.
- `editor@T1` có thể xem/sửa D42 do mình tạo khi còn `draft`.
- `reviewer@T1` có thể xem D43 khi `in_review`, nhưng publish D43 chỉ khi MFA hợp lệ và khác creator.
- Support console là **control-plane route**, không đồng nghĩa support agent có quyền đọc mọi object của khách hàng.

**Không suy quyền từ điều kiện “user có bất kỳ role nào ở tenant này”.** Quyền đọc trang và thực thi action nhạy cảm phụ thuộc role cụ thể, resource và context.

## 5. Lập ma trận route–action–resource–policy

| Route và method | Action cần xét | Resource/parent | Rule cốt lõi |
| --- | --- | --- | --- |
| `GET /login` | `public:login-view` | Không có dữ liệu tenant | Public theo khai báo tường minh |
| `GET /me` | `account:read-self` | Actor thật | Authenticated, chỉ profile của mình |
| `GET /t/:tid/dashboard` | `tenant:view-dashboard` | Tenant | Membership active; số liệu theo scope |
| `GET /t/:tid/documents` | `document:list` | Collection T1 | Tenant + row-level filtering |
| `GET /t/:tid/documents/:id` | `document:read` | Document thực | Role/owner/state/tenant |
| `GET /t/:tid/documents/:id/edit` | `document:edit-page` | Document thực | Editor, owner, draft |
| `POST /t/:tid/documents/:id/edit` | `document:update-content` | Document thực | Editor, owner, draft; field+version |
| `GET /t/:tid/documents/:id/approval` | `document:review-page` | Document thực | Reviewer, in_review |
| `POST /t/:tid/documents/:id/publish` | `document:publish` | Document thực | Reviewer, khác creator, MFA, version |
| `GET /t/:tid/settings/members` | `tenant:members:view` | Tenant membership | Tenant admin có permission cụ thể |
| `POST /t/:tid/settings/members` | `tenant:invite-member` | Tenant + target | Grant permission/ceiling/approval |
| `GET /platform/support` | `platform:support-console` | Platform | Global policy riêng, không dùng tenant admin |

**Những route danh sách và dashboard** yêu cầu kiểm soát dữ liệu trả ra: `PERMIT` vào trang không phải `PERMIT` xem tất cả row/count/chart của tenant. Tương tự, link tới trang settings không tự có quyền gửi yêu cầu thay đổi thành viên.

### Route protected và route public

Mọi route phải được gắn với **một** quyết định phân loại đã review: `public`, `authenticated` với policy, hoặc bị chặn/không deploy. Đừng coi route thiếu metadata là public. Trang đăng nhập public vẫn phải chống lộ session, open redirect và các vấn đề đầu vào khác; “public” không có nghĩa bỏ mọi kiểm soát bảo mật.

## 6. Authentication guard và authorization guard khác nhau

Ví dụ anti-pattern:

```tsx
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  return currentUser ? children : <Navigate to="/login" />;
}
```

Component này chỉ phản ánh **state frontend** và đưa người dùng tới trang login nếu thiếu `currentUser`. Nó không chứng minh quyền đối với tenant, tài liệu hoặc action, và người dùng có thể:

- Truy cập thẳng API dưới trang đó bằng curl/Postman.
- Gọi server action không qua component.
- Dùng route khác hoặc URL deep link chưa có UI guard.
- Giữ state frontend cũ dù role/session đã bị thu hồi.
- Gửi cùng request với ID object của tenant khác.

**Authentication guard** hữu ích cho trải nghiệm đăng nhập; **authorization PEP** phải có ở server-side data/action boundary. Với một SPA, client guard có thể không render menu hoặc trang nhưng không được làm nguồn quyền cuối.

### UI không nên “đọc trước rồi quyết định sau”

Sai:

```text
1. GET /documents/D42 trả toàn bộ JSON.
2. SPA tải JSON và render.
3. Client thấy user không có editor role.
4. Client chuyển sang /forbidden.
```

Đã rò dữ liệu ở bước 1. Đúng là backend cần authorize trước khi công bố; frontend có thể thêm redirect thân thiện sau khi server trả quyết định.

## 7. Khác biệt giữa SPA, SSR và server-rendered loaders

| Mô hình web | Nơi route được render | Điểm phải bảo vệ |
| --- | --- | --- |
| SPA client-side router | Trình duyệt dựng giao diện sau khi tải JS | API/loader/BFF thật trả dữ liệu và xử lý write |
| SSR | Server dựng HTML từ dữ liệu người dùng | Server loader/render path trước khi serialize HTML |
| Server components | Một phần component chạy trên server | Server data function/action và output streaming |
| Static generation/CDN | HTML tạo sẵn, có thể được cache chia sẻ | Không embed dữ liệu riêng tư trong trang public/static |
| BFF (Backend for Frontend) | Server web gọi nhiều API downstream | BFF PEP và domain PEP ở service dữ liệu |
| Hybrid route (loader + action) | Trang có GET loader và mutation POST | Guard **cả loader và action** |

SSR không tự an toàn chỉ vì code chạy trên server. Nếu loader tải D42 rồi render nội dung trước khi kiểm quyền, response HTML vẫn lộ dữ liệu. Một framework có thể chạy nested loader đồng thời hoặc stream response từng phần; **không phụ thuộc parent redirect để chắc chắn child loader chưa gửi dữ liệu**.

### Luồng SSR được bảo vệ

```mermaid
sequenceDiagram
    actor User as Browser
    participant Router as Web router / PEP
    participant IAM as Session + Tenant PIP
    participant Doc as Resource store
    participant PDP as Authorization PDP
    User->>Router: GET /t/T1/documents/D42
    Router->>IAM: Xác thực actor, xác minh T1 membership
    IAM-->>Router: Actor và tenant context tin cậy
    Router->>Doc: Tải D42 trong scope T1
    Doc-->>Router: D42 hoặc không có object hợp lệ
    Router->>PDP: document:read trên D42
    PDP-->>Router: PERMIT hoặc không
    alt PERMIT
        Router-->>User: HTML chỉ chứa field được phép
    else Không PERMIT
        Router-->>User: Không công bố D42
    end
```

Thực tế có thể tải resource qua PIP bên trong PDP hoặc repository, nhưng **server không được gửi thông tin bảo vệ trước khi quyết định quyền**.

## 8. Nested routes: parent layout không tự bảo vệ child

Một cấu trúc router có thể là:

```text
/t/:tid                           -> TenantLayout
  /dashboard                      -> DashboardPage
  /documents                      -> DocumentList
    /:id                          -> DocumentDetails
      /edit                       -> EditDocument
      /approval                   -> ReviewDocument
```

Parent `TenantLayout` thường xác minh user có membership T1. Điều này cần thiết nhưng **không đủ**:

- `DocumentDetails` phải kiểm D42 có thuộc T1 và actor có quyền đọc không.
- `EditDocument` cần rule editor/owner/state; membership T1 không tự cho edit.
- `ReviewDocument` cần reviewer và trạng thái `in_review`.
- Server action bên dưới có thể được gọi mà không qua render parent, vẫn phải kiểm riêng.
- Nếu framework chạy child loaders song song với parent loader, child phải tự bảo vệ dữ liệu thay vì tin parent sẽ redirect kịp.

### Tái sử dụng guard theo domain, không sao chép từng rule

Để tránh khác biệt chính sách, có thể dùng hàm `authorizeDocumentAction(...)` dùng chung cho loader, action và domain service. **Chia sẻ code không đồng nghĩa một lần gọi ở parent đã bảo vệ mọi thao tác con**: mỗi action phải lấy data/resource state phù hợp tại thời điểm của chính nó.

## 9. Dynamic routes, deep link và URL tham số không đáng tin

Các URL chứa:

```text
/t/T1/documents/D42
/t/T2/documents/D42
/users/u17/profile
/projects/P1/reports/R9
/invoices/INV-90/attachment/F4
```

Tất cả `tid`, `id`, `userId`, `projectId`, `reportId`, `fileId` là **đầu vào caller có thể thay**. Kẻ tấn công đã đăng nhập thường không cần biết mật khẩu người khác để thử thay ID, nên không thể dùng URL khó đoán làm kiểm soát quyền.

### Truy vấn an toàn theo tenant

```sql
SELECT id, tenant_id, created_by, state, classification, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` đến từ server sau khi kiểm tra membership, không chỉ từ path `:tid`. Ngoài điều kiện tenant còn phải kiểm object ACL, state và action. Nếu document không thuộc tenant của actor, có thể trả `404` để không tiết lộ sự tồn tại object T2.

### Nested resource phải kiểm từng liên kết

Với `/projects/P1/reports/R9` cần xác minh **R9 thuộc P1 và cùng tenant**, không chỉ P1 thuộc T1. Với `/documents/D42/attachments/F4`, cần kiểm F4 gắn đúng D42 và parent tenant/ACL. Một ID trẻ em nằm dưới URL của parent được phép **không tự tạo quan hệ sở hữu đó trong database**.

## 10. Redirect UX, status code và tránh rò tồn tại object

Một hệ thống có thể điều hướng:

| Tình huống | Trải nghiệm gợi ý | Yêu cầu bảo mật |
| --- | --- | --- |
| Chưa đăng nhập, mở protected page | Redirect login | Không công bố dữ liệu trước redirect |
| Đã đăng nhập nhưng thiếu quyền route | Trang `403`/forbidden | Không trả body/headers nhạy cảm |
| Object không có trong scope | Trang `404`/not found | Không để lộ object thuộc tenant khác |
| Session hết hạn | Login lại | Không tự khôi phục identity từ URL |
| PIP/PDP lỗi | Trang lỗi tạm thời phù hợp | Không fallback allow |
| Role mới bị thu hồi | Chuyển về trang an toàn | API/action phía server cũng phải chặn |

**Không có một HTTP status duy nhất cho mọi trường hợp.** Với HTML navigation, redirect có thể phù hợp UX; với XHR/API, thường nên trả mã lỗi JSON và để client quyết định điều hướng. Nhưng các lựa chọn UI không thay kết luận **không thực thi khi thiếu PERMIT**.

### Return URL sau đăng nhập

Ví dụ `/login?returnTo=/t/T1/documents/D42` có thể giúp người dùng quay lại trang mong muốn **sau authentication**. Tuy nhiên:

- Chỉ cho return URL **tương đối nội bộ hoặc nằm trong allowlist an toàn** để chống open redirect.
- Phải **authorize route lại** sau khi login; `returnTo` không là bằng chứng quyền.
- Không để token, impersonation credential hoặc secret ở query string.
- Với tenant khác, xác minh active tenant và membership thay vì tin `returnTo`.

## 11. Bất biến Route authorization

```text
RA1: Route được bảo vệ không có policy/descriptor => không thực thi.

RA2: Client-side redirect/hidden UI không thay PEP tại server.

RA3: Route params, query và body không là nguồn tin cậy về actor/tenant/role.

RA4: Loader/SSR không trả HTML/JSON/metadata trước khi có PERMIT.

RA5: Parent layout permission không thay object/action policy ở child.

RA6: Có quyền xem trang không tự có quyền thực thi mutation tương ứng.

RA7: Không có PERMIT cuối hợp lệ => không ghi DB, gửi event, tạo file.

RA8: Role/policy/session thay đổi => cached permission không được dùng sai.

RA9: Dữ liệu tenant khác không được xuất hiện trong body, count, link, file,
     error, cache hoặc subscription khi không có policy chia sẻ hợp lệ.

RA10: Mọi entry point thực sự có cùng business action phải enforce tương đương.
```

Các bất biến là cơ sở để review router, viết test và xác định phạm vi audit. Một test `GET /D42/edit` trả `403` **không chứng minh** `POST /D42/edit` an toàn nếu POST không có server guard.

## 12. Policy-as-data cho route đã được deploy

Một route-policy descriptor nên mô tả **route ID, method/operation thật, action, resource type, resource loader, điều kiện bắt buộc và policy version**. Ví dụ YAML mang tính minh họa, không là cấu hình thực thi của framework cụ thể:

```yaml
policyId: web-document-routes
version: 4
defaultDecision: DENY

routes:
  - routeId: tenant.dashboard.get
    method: GET
    pathPattern: /t/:tid/dashboard
    access: authenticated
    action: tenant:view-dashboard
    resourceKind: tenant
    requiredRules:
      - verifiedTenantMembership
      - tenantDashboardPermission

  - routeId: document.detail.get
    method: GET
    pathPattern: /t/:tid/documents/:id
    access: authenticated
    action: document:read
    resourceKind: document
    resourceLoader: byIdAndVerifiedTenant
    requiredRules:
      - verifiedTenantMembership
      - tenantMatch
      - documentReadPolicy

  - routeId: document.edit.post
    method: POST
    pathPattern: /t/:tid/documents/:id/edit
    access: authenticated
    action: document:update-content
    resourceKind: document
    resourceLoader: byIdAndVerifiedTenant
    requiredRules:
      - verifiedTenantMembership
      - tenantMatch
      - creatorDraftEdit
      - authorizedWriteFields
      - writePreconditions

onMissingRouteDescriptor: DENY
onMissingRequiredAttribute: DO_NOT_PERMIT
onEvaluationError: DO_NOT_PERMIT
```

Trong ví dụ, `requiredRules` nghĩa là các **ràng buộc bắt buộc đồng thời thỏa**, không phải danh sách mà chỉ cần một rule cho phép. Nếu PDP dùng combining algorithm cho các nhánh cấp quyền `OR`, phải giữ tenant isolation, explicit deny, trạng thái và rào chắn SoD **không bị rule permit khác ghi đè**.

### Quản trị policy

PAP hoặc quy trình quản trị cần có owner, version, review, approval, thử nghiệm và rollback. Khi thêm route mới, **route chưa có descriptor phải bị chặn** hoặc không được deploy. Không coi việc document URL nằm dưới `/t/:tid` là một rule quyền đã được review.

## 13. TypeScript: registry gắn route thực với business action

Phần này sử dụng pseudocode TypeScript không phụ thuộc framework; router thực phải cung cấp **route ID đã match** sau chuẩn hóa path và method. Không nhận `matchedRouteId` từ query/body do client khai.

```ts
type WebAction =
  | "tenant:view-dashboard"
  | "document:list"
  | "document:read"
  | "document:edit-page"
  | "document:update-content"
  | "document:review-page"
  | "document:publish"
  | "tenant:members:view";

type ResourceKind = "tenant" | "collection" | "document";
type RouteDefinition = {
  method: "GET" | "POST";
  action: WebAction;
  resourceKind: ResourceKind;
  access: "authenticated";
};

const WEB_ROUTE_POLICY = {
  "tenant.dashboard.get": {
    method: "GET",
    action: "tenant:view-dashboard",
    resourceKind: "tenant",
    access: "authenticated",
  },
  "document.list.get": {
    method: "GET",
    action: "document:list",
    resourceKind: "collection",
    access: "authenticated",
  },
  "document.detail.get": {
    method: "GET",
    action: "document:read",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.edit.get": {
    method: "GET",
    action: "document:edit-page",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.edit.post": {
    method: "POST",
    action: "document:update-content",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.approval.get": {
    method: "GET",
    action: "document:review-page",
    resourceKind: "document",
    access: "authenticated",
  },
  "document.publish.post": {
    method: "POST",
    action: "document:publish",
    resourceKind: "document",
    access: "authenticated",
  },
  "tenant.members.get": {
    method: "GET",
    action: "tenant:members:view",
    resourceKind: "tenant",
    access: "authenticated",
  },
} as const satisfies Record<string, RouteDefinition>;

type WebRouteId = keyof typeof WEB_ROUTE_POLICY;

function routePolicyFor(
  matchedRouteId: string,
  effectiveMethod: string,
): RouteDefinition {
  // Chống key kế thừa từ prototype, thiếu/nhầm route ID.
  if (!Object.prototype.hasOwnProperty.call(
    WEB_ROUTE_POLICY, matchedRouteId
  )) {
    throw new MissingWebRoutePolicyError();
  }
  const def = WEB_ROUTE_POLICY[matchedRouteId as WebRouteId];
  if (def.method !== effectiveMethod) {
    throw new RouteMethodPolicyMismatchError();
  }
  return def;
}
```

### Những giả định không được bỏ quên

- `matchWebRoute` của framework phải tạo ra ID **từ router đáng tin cậy**, không lấy `X-Route-ID` từ request internet.
- Route `POST` thực thi server action khác `GET` phải có descriptor riêng hoặc policy action rõ.
- `HEAD` được framework tự ánh xạ sang GET cần bảo vệ tương đương đối với metadata nhạy cảm.
- `OPTIONS` preflight không được lộ dữ liệu object; có thể có chính sách framework riêng cho CORS.
- Route `public` nên được liệt kê trong manifest chuyên biệt và review, không đi qua nhánh “không tìm thấy descriptor thì public”.
- Registry chỉ map chức năng; **chưa phải** toàn bộ kiểm soát object/field/tenant.

## 14. TypeScript: evaluator theo RBAC, ABAC, object và tenant

Ta định nghĩa policy đơn giản cho portal đã nêu. Đây là **hàm quyết định thu nhỏ**; adapter cần xác minh đầy đủ schema và provenance của session, membership, resource trước khi gọi.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";

type TenantMembership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type WebDocument = {
  id: string;
  tenantId: string;
  creatorId: string;
  state: "draft" | "in_review" | "published" | "archived" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

type TrustedRouteContext = {
  actorId: string;
  verifiedTenantId: string;
  membership: TenantMembership | null;
  document: WebDocument | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeWebRoute(
  action: WebAction,
  ctx: TrustedRouteContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  const m = ctx.membership;
  if (!m || m.active !== true ||
      m.userId !== ctx.actorId ||
      m.tenantId !== ctx.verifiedTenantId) {
    return deny("inactive-or-wrong-tenant-membership");
  }
  if (!["viewer", "editor", "reviewer", "tenant_admin"]
      .includes(m.role) || typeof ctx.mfaVerified !== "boolean") {
    throw new Error("invalid-trusted-context");
  }

  if (action === "tenant:view-dashboard" ||
      action === "document:list") {
    // Chỉ cho phép vào route; dữ liệu list/chart vẫn phải lọc.
    return { effect: "PERMIT", reasonCode: "tenant-collection-route" };
  }
  if (action === "tenant:members:view") {
    return m.role === "tenant_admin"
      ? { effect: "PERMIT", reasonCode: "tenant-member-admin" }
      : deny("missing-tenant-member-permission");
  }

  const d = ctx.document;
  if (!d) return deny("resource-not-in-authorized-scope");
  if (d.tenantId !== ctx.verifiedTenantId) {
    return deny("resource-tenant-mismatch");
  }
  if (!["draft", "in_review", "published", "archived", "deleted"]
      .includes(d.state) ||
      !["internal", "restricted"].includes(d.classification) ||
      !Number.isSafeInteger(d.version) || d.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (d.state === "deleted") return deny("deleted-resource");
  // Quy tắc mẫu chưa cấp quyền cho restricted.
  if (d.classification !== "internal") {
    return deny("restricted-requires-separate-policy");
  }

  const ownerDraft = m.role === "editor" &&
    d.creatorId === ctx.actorId && d.state === "draft";
  const reviewerCanRead = m.role === "reviewer" &&
    d.state === "in_review";

  switch (action) {
    case "document:read":
      if (d.state === "published" || ownerDraft || reviewerCanRead) {
        return { effect: "PERMIT", reasonCode: "document-readable" };
      }
      break;
    case "document:edit-page":
    case "document:update-content":
      if (ownerDraft) {
        return { effect: "PERMIT", reasonCode: "owner-draft-editor" };
      }
      break;
    case "document:review-page":
      if (reviewerCanRead) {
        return { effect: "PERMIT", reasonCode: "reviewer-page" };
      }
      break;
    case "document:publish":
      if (m.role === "reviewer" && d.state === "in_review" &&
          d.creatorId !== ctx.actorId && ctx.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "independent-publish" };
      }
      break;
  }
  return deny("no-applicable-web-route-rule");
}
```

**Điểm đáng chú ý:** `reviewer` được xem trang review D43 nhưng không nhất thiết được `publish` nếu MFA chưa đủ. `viewer@T1` đọc được D44 nhưng không sửa D42. **Tenant admin** chỉ được xem member list trong ví dụ; không tự bypass owner, state hoặc SoD đối với document.

Trong production, một user có thể có nhiều role và quyền đến từ group/ACL/delegation; lúc đó `membership.role` đơn lẻ phải được thay bằng **effective entitlements theo tenant**, có thời hạn/revision phù hợp. Khi PIP trả thiếu dữ liệu cần thiết, **không được tự suy ra role thuận lợi**.

## 15. TypeScript: server route guard và protected loader

Một server loader/handler nên thực hiện:

```text
Router match route và effective method
→ Lấy descriptor từ registry
→ Xác thực principal
→ Resolve tenant đã xác minh
→ Tải membership và document thuộc tenant
→ PDP authorize action của route
→ Nếu PERMIT: tải/serialize đúng field để render
→ Nếu không: không trả dữ liệu; redirect/error theo hợp đồng
```

Pseudocode:

```ts
async function authorizeMatchedWebRequest(request: Request) {
  const match = matchActualServerRoute(request); // Trusted router.
  const def = routePolicyFor(match.routeId, match.effectiveMethod);
  const session = await requireAuthenticatedSession(request);

  // :tid từ path chỉ là tenant được chọn, phải verify với IAM.
  const verifiedTenantId = await resolveVerifiedTenant(
    session, match.params.tid
  );

  let membership: TenantMembership | null;
  let document: WebDocument | null = null;
  let mfaVerified: boolean;
  try {
    membership = await loadActiveMembership(
      session.actorId, verifiedTenantId
    );
    if (def.resourceKind === "document") {
      document = await findDocumentInTenant(
        match.params.id, verifiedTenantId
      );
    }
    mfaVerified = await getVerifiedMfaState(session);
  } catch (err) {
    await auditRouteEvaluationFailureBestEffort({
      routeId: match.routeId,
      actorId: session.actorId,
      verifiedTenantId,
    });
    throw new AuthorizationUnavailableError();
  }

  const context: TrustedRouteContext = {
    actorId: session.actorId,
    verifiedTenantId,
    membership,
    document,
    mfaVerified,
  };
  const decision = authorizeWebRoute(def.action, context);
  if (decision.effect !== "PERMIT") {
    await auditRouteDenyBestEffort({
      actorId: session.actorId,
      action: def.action,
      routeId: match.routeId,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }
  return { match, def, session, context };
}

async function renderDocumentEditPage(request: Request) {
  const authorized = await authorizeMatchedWebRequest(request);
  if (authorized.def.action !== "document:edit-page" ||
      !authorized.context.document) {
    throw new RouteActionMismatchError();
  }
  const d = authorized.context.document;
  // HTML/JSON chỉ chứa field được phép cho form, không spread ORM entity.
  return renderPrivateHtml({
    documentId: d.id,
    state: d.state,
    expectedVersion: d.version,
  });
}
```

Các helper như `matchActualServerRoute`, `resolveVerifiedTenant`, `renderPrivateHtml` là **adapter giả định**. Ví dụ minh họa logic PEP, không phải code chạy được nguyên xi trong một framework. Khi HTML cần `title`/`body`, repository phải lấy **dữ liệu nội dung thuộc scope**, sau đó serializer bảo đảm không công bố field thừa; mã rút gọn ở đây chỉ render metadata được duyệt.

### Không bắt lỗi thiếu quyền rồi trả HTML dữ liệu

Nếu code `catch(ForbiddenError) { return renderPageWithData() }`, cơ chế từ chối bị vô hiệu. Lỗi authorization có thể chuyển thành redirect hoặc trang 403/404 **không chứa dữ liệu bảo vệ**, không được tự đánh giá “người dùng đã đăng nhập nên cho qua”.

## 16. Server actions: route GET an toàn chưa đủ

Framework web có thể hỗ trợ server action được invoke bằng POST, form submission, RPC ID hoặc callback được serialize. **Server action phải có authorization như một API mutation**.

```ts
async function saveDocumentForm(
  request: Request,
  rawForm: unknown,
) {
  const authorized = await authorizeMatchedWebRequest(request);
  if (authorized.def.action !== "document:update-content" ||
      !authorized.context.document) {
    throw new RouteActionMismatchError();
  }

  // Cookie-authenticated write cần CSRF protection thích hợp.
  await verifyCsrfForBrowserMutation(
    request, authorized.session
  );
  const input = parseAuthorizedEditFields(rawForm);

  const affected = await documentStore.updateDraftWithPreconditions({
    actorId: authorized.session.actorId,
    tenantId: authorized.context.verifiedTenantId,
    documentId: authorized.context.document.id,
    expectedVersion: input.expectedVersion,
    allowedTitle: input.title,
    allowedBody: input.body,
  });
  if (affected !== 1) throw new ConflictOrForbiddenError();
  return redirectAfterSuccessfulMutation(
    `/t/${encodeURIComponent(authorized.context.verifiedTenantId)}/documents/` +
    encodeURIComponent(authorized.context.document.id)
  );
}
```

Đây là pseudocode có helper phụ thuộc ứng dụng; trong production, handler/router phải gắn action `document:update-content` **vào chính server action đang chạy**, không lấy method/action thuận lợi từ request. `expectedVersion` được dùng làm **precondition**, không là một quyền. Nếu `updateDraftWithPreconditions` bỏ `tenant_id` hoặc state check, route guard riêng không bảo đảm write sau khi resource đổi.

### Form từ tab cũ sau khi mất quyền

Trang edit được mở khi Bình còn là editor; sau đó role bị revoke, Bình vẫn giữ tab và submit. **POST phải đánh giá lại authorization tại thời điểm thực thi**, không sử dụng cờ `canEdit=true` do loader cũ gửi. Tương tự, client có thể sửa hidden input `documentId`, `tenantId` và `expectedVersion`; server phải xác minh giá trị đó với nguồn thẩm quyền.

## 17. Write policy cho trường form và chống mass assignment

Đầu vào từ form không được phép tự đổi:

```json
{
  "title": "Báo cáo mới",
  "body": "Nội dung",
  "tenantId": "T2",
  "creatorId": "admin-T2",
  "state": "published",
  "approvedBy": "user-binh"
}
```

Nếu server có:

```ts
// SAI: dữ liệu form thành mọi field của ORM entity.
await documents.update({
  where: { id: documentId },
  data: { ...requestBody },
});
```

người sửa draft có thể cố vượt field-level authorization hoặc đổi owner/state/tenant.

Một parser minh họa chỉ nhận field hợp lệ:

```ts
type EditForm = {
  title: string;
  body: string;
  expectedVersion: number;
};

function parseAuthorizedEditFields(raw: unknown): EditForm {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new BadRequestError();
  }
  const v = raw as Record<string, unknown>;
  const keys = new Set(["title", "body", "expectedVersion"]);
  if (Object.keys(v).some(key => !keys.has(key))) {
    throw new BadRequestError("unexpected-form-field");
  }
  if (typeof v.title !== "string" || v.title.length > 200 ||
      v.title.length < 1 ||
      typeof v.body !== "string" || v.body.length > 100_000 ||
      typeof v.expectedVersion !== "number" ||
      !Number.isSafeInteger(v.expectedVersion) ||
      v.expectedVersion < 0) {
    throw new BadRequestError("invalid-form-fields");
  }
  return {
    title: v.title,
    body: v.body,
    expectedVersion: v.expectedVersion,
  };
}
```

Parser này chỉ giải quyết **schema/allowlist đầu vào**; không chứng minh quyền sửa. Phải kết hợp action PDP, tenant/object state và version precondition ở database. Với JSON Patch, cần allowlist **từng path** và kiểm việc sửa nested field.

## 18. SQL: kiểm tra ranh giới tenant/state tại lúc commit

Nếu loader GET kiểm Bình là editor/creator lúc 10:00 nhưng lúc 10:01 D42 được submit sang review, POST lưu form cũ phải **không ghi ngược** một document đã đổi trạng thái.

```sql
-- :actor_id và :verified_tenant_id do server xác minh.
-- Permission còn phải được PDP đánh giá, dữ liệu IAM ngoài DB cần
-- có cơ chế nhất quán theo policy.
UPDATE documents AS d
SET title = :validated_title,
    body = :validated_body,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.created_by = :actor_id
  AND d.state = 'draft'
  AND d.classification = 'internal'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.subject_id = :actor_id
      AND m.tenant_id = :verified_tenant_id
      AND m.role = 'editor'
      AND m.active = TRUE
  )
RETURNING d.id, d.version;
```

Nếu trả `0 row`, không được báo “đã lưu thành công”: có thể object khác tenant, state/version thay đổi, role không còn hiệu lực hoặc object không tồn tại. Có thể chọn `403`, `404` hoặc `409` theo hợp đồng và quy tắc tránh dò object.

### TOCTOU và hệ thống nhiều dịch vụ

`UPDATE` có conditional predicate bảo vệ state/tenant/role **nằm trong DB minh họa**. Nếu role được quản lý bởi IAM ngoài database, snapshot membership local có thể bị trễ. Kiến trúc phải định nghĩa thời điểm chốt quyền, tính nhất quán hoặc fencing/short-lived capability cho mutation nhạy cảm. Không thể gọi một `SELECT` từ IAM rồi mặc nhiên coi nó được khóa nguyên tử với `UPDATE` ở DB khác.

Với publish, thêm điều kiện `state='in_review'`, `created_by <> :actor_id`, role reviewer, expected version và kiểm MFA theo policy. Một action gửi event hoặc tạo file cần xử lý transaction/outbox để không phát hành trước khi quyết định/commit hợp lệ.

## 19. Trang danh sách, dashboard và quyền dữ liệu bên trong

`GET /t/T1/documents` có thể `PERMIT` cho mọi thành viên T1, nhưng **danh sách trả ra phải được lọc theo object policy**, không phải mọi document trong tenant.

```sql
-- Ví dụ logic tương ứng với policy học tập ở trên.
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'internal'
  AND (
    d.state = 'published'
    OR (:role = 'editor'
        AND d.created_by = :actor_id AND d.state = 'draft')
    OR (:role = 'reviewer' AND d.state = 'in_review')
  )
ORDER BY d.id
LIMIT :validated_limit OFFSET :validated_offset;
```

**`totalCount`, facet, pagination cursor, search snippets và chart aggregate** phải tuân cùng phạm vi dữ liệu bảo vệ. Nếu backend đếm tất cả document T1 nhưng chỉ trả 2 row được phép, metadata số lượng vẫn có thể tiết lộ thông tin nhạy cảm.

### Bảo vệ dashboard widgets

Trang dashboard có thể chứa nhiều phần với quyền khác nhau:

| Widget/loader | Permission cần xét |
| --- | --- |
| Tài liệu published | `document:list/read` trên tập object cho phép |
| Nháp của tôi | `document:read` với creator/state |
| Hàng chờ review | `document:review-page`/collection rule reviewer |
| Số liệu tài chính | `finance:dashboard:read` riêng |
| Danh sách người dùng tenant | `tenant:members:view` |
| Báo cáo audit | `audit:read` và field filtering |

**Có quyền mở `/dashboard` không tạo quyền mở mọi widget**. Một widget bị từ chối có thể hiển thị “không có quyền” mà trang vẫn hoạt động nếu các widget là các hành động độc lập; nhưng không gửi dữ liệu widget đó vào HTML/JSON cho frontend rồi chỉ ẩn bằng CSS.

## 20. Chuyển tenant và route context trong cùng phiên

Một user có thể thuộc cả T1 và T2, nhưng role khác nhau:

```text
An:
  viewer@T1
  editor@T2

URL:
  /t/T1/documents/D44         → có thể read D44 published
  /t/T2/documents/D90/edit    → chỉ cho edit nếu owner/state thỏa
  /t/T1/documents/D90/edit    → không hợp lệ dù An là editor ở T2
```

Đổi tenant là đổi **authorization context**, không chỉ đổi prefix URL. Server cần:

1. Đọc `requestedTenantId` từ route/tenant selector.
2. Xác minh actor có membership hợp lệ ở tenant đích.
3. Tạo `verifiedTenantId` cho request và truy vấn role theo **scope đó**.
4. Kiểm resource thực thuộc đúng tenant và parent.
5. Không sử dụng lại cached `PERMIT`, object hoặc UI data từ tenant cũ.
6. Giữ phiên actor thật bất biến; không lấy role của T2 để xét object T1.

### Tenant switch không được cho phép leo quyền

Nếu `GET /t/T1/settings/members` được bảo vệ nhưng `GET /t/T2/settings/members` không, attacker chỉ cần thay URL. Do đó route guard phải xét **tenant context trên mỗi request**. Tương tự, role `tenant_admin@T1` không tạo quyền `platform_admin`.

### Tenant được ghi ở nhiều chỗ

Có ứng dụng sử dụng subdomain `t1.example.test`, path `/t/T1`, session active tenant và header `X-Tenant-ID`. Nếu chúng không nhất quán, đừng tùy tiện chọn một giá trị thuận lợi. Hãy định nghĩa **canonical tenant resolver** và từ chối/xử lý mismatch, tránh dùng ID được caller tự khai làm căn cứ quyền.

## 21. Menu, navigation, button và feature flags

Để UX rõ ràng, có thể dùng dữ liệu `canRead`, `canEdit`, `canPublish` từ server (đã tính tại thời điểm hiển thị) để **ẩn/vô hiệu hóa** link hoặc nút không hợp lệ.

```tsx
// Đây chỉ là UI hint, KHÔNG phải enforcement.
function DocumentToolbar(props: {
  documentId: string;
  canEdit: boolean;
  canPublish: boolean;
}) {
  return (
    <nav>
      {props.canEdit && <a href={`/documents/${props.documentId}/edit`}>
        Chỉnh sửa
      </a>}
      {props.canPublish && <button type="submit">
        Xuất bản
      </button>}
    </nav>
  );
}
```

**Hai giới hạn quan trọng:**

- UI hint có thể stale khi role, ACL hoặc object state thay đổi; server vẫn phải authorize khi GET trang và POST action.
- Link ẩn không ngăn gửi request bằng tool. Feature flag giới hạn rollout **không tự là permission**; “feature enabled” và “user được phép thao tác” là hai câu hỏi khác nhau.

Đối với accessibility và UX, nếu nút disabled, nên cung cấp lý do phù hợp mà không tiết lộ thông tin nhạy cảm. Không gửi “vai trò quản trị bí mật”, danh sách object bị cấm hoặc các giá trị policy nội bộ cho client chỉ để hiển thị tooltip.

## 22. Prefetch, SSR streaming, hydration và nội dung đã đệm

Framework web hiện đại có thể **prefetch** dữ liệu route khi người dùng hover link hoặc cuộn trang, thậm chí trước khi click. Nếu prefetch loader không kiểm quyền, dữ liệu có thể đã về trình duyệt dù navigation sau đó bị chặn.

```text
Hover link tới /documents/D42
  -> prefetch server loader D42
  -> cache payload trong browser
  -> người dùng không click

Nếu loader thiếu authz: D42 vẫn đã bị lộ!
```

### Những điểm cần kiểm tra

| Kỹ thuật | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Route prefetch | Tải nội dung trước khi click | PEP trong loader/prefetch request |
| SSR streaming | Chunk nhạy cảm được flush trước khi deny | Authorize trước khi stream dữ liệu bảo vệ |
| Server components | Server function tải object nhưng không check role | Authz ở data function/server boundary |
| Hydration payload | Dữ liệu nhạy cảm nằm trong script state | Serialize theo field policy |
| Static HTML build | Embed dữ liệu tenant vào page static | Không build public chứa dữ liệu riêng tư |
| Browser back-forward cache | Hiện lại nội dung cũ sau logout/revoke | Policy cache/UX, server reauth ở action tiếp theo |
| CDN/edge cache | Tái sử dụng HTML/JSON của user khác | Cache-Control và partition theo authorization context |
| Revalidation | Refetch tự động khi tab focus | Mọi lần refetch vẫn phải authorize |

### Không thể thu hồi dữ liệu đã gửi

Sau khi HTML/JSON đã tới thiết bị, thu hồi role **không thể xóa chắc chắn mọi bản sao**. Có thể dùng `Cache-Control: no-store` cho nội dung nhạy cảm, xóa client state khi logout/switch tenant và không render dữ liệu thừa. Nhưng biện pháp quyết định là **không công bố dữ liệu trái quyền ngay từ đầu**.

### Một redirect xuất hiện sau khi đã stream dữ liệu

Nếu server gửi `<script>window.__DATA__=...` chứa nội dung D42, rồi cuối stream mới redirect `403`, đã có lỗ hổng. Authz cho dữ liệu phải hoàn tất **trước chunk đầu tiên có thông tin bảo vệ**; nếu stream có nhiều resource, từng phần phải áp policy trước khi được công bố.

## 23. Cache HTML/JSON theo subject, tenant, resource và policy

Quyền vào route và dữ liệu trên trang phụ thuộc nhiều trục. Ví dụ cache sai:

```text
cache["/t/T1/documents/D43"] = HTML của reviewer

viewer@T1 mở cùng URL
  -> nhận HTML reviewer với internal review notes
```

Một cache key đúng cần thể hiện hoặc bảo đảm được ngữ cảnh **tác động tới representation**:

```text
routeId + verifiedActor/permission-scope + verifiedTenant
+ resourceId + resourceVersion + fieldSet
+ policy/entitlementRevision + relevantContext
```

Đây là **mô hình tư duy**, không phải lệnh ghép chuỗi bắt buộc. Với dữ liệu đặc biệt nhạy cảm, phương án tốt hơn có thể là **không dùng shared cache**.

### Bảng phân tích

| Cache | Trường hợp phải tránh |
| --- | --- |
| Cache HTML phía server | Dùng HTML của Chi cho An vì path giống nhau |
| CDN edge cache | Public cache cho response có cookie hoặc token |
| Data loader cache | Dùng dữ liệu target impersonation cho actor gốc |
| PDP decision cache | `PERMIT` cũ sau khi role bị thu hồi |
| GraphQL normalized cache | Field reviewer còn ở client khi đổi user/tenant |
| IndexedDB/local storage | Lưu bản nháp riêng tư dài hạn không được phê duyệt |
| Browser HTTP cache | `304` dùng representation trước revoke mà không tái check |

Đặc biệt, response `304 Not Modified` **không thay thế authorization**. ETag phải phù hợp với representation mà actor hiện được phép xem; không cho user ít quyền tiếp tục dùng bản cache chứa field nhạy cảm chỉ vì tài nguyên chưa đổi phiên bản.

## 24. Browser history, deep link và tài khoản vừa bị thu hồi

Các trạng thái trình duyệt có thể sai so với server:

- User mở trang edit, sau đó admin revoke editor role.
- User chuyển từ T1 sang T2 trong tab khác.
- User dùng back để quay lại trang cũ khi đã logout.
- Token hết hạn trong lúc tab background.
- WebSocket subscription vẫn nhận event sau khi không còn quyền.
- Một route được cache offline và app hiển thị khi không có mạng.

**Hành vi đúng:** server từ chối request/operation sử dụng quyền đã hết hiệu lực theo policy consistency đã định nghĩa. Frontend nên xóa state và dẫn tới trang an toàn; nhưng không có quyền lấy một bản `PERMIT` cũ từ cache để thực hiện mutation.

### Trường hợp offline

Ứng dụng offline-first có thể hiển thị bản dữ liệu đã tải hợp lệ trước đó để phục vụ công việc. Nếu sản phẩm cần bảo mật cao, phải định nghĩa **mức chấp nhận hiển thị dữ liệu offline, mã hóa local, expiry và remote wipe khi có thể**. Không nên nhận một hành động offline thành “đã được authorize” mà không có cơ chế đồng bộ và kiểm tra lại khi gửi lên server.

## 25. HTTP GET, HEAD, OPTIONS, CSRF và redirect semantics

Web route guard cần hiểu method thật và tình huống browser tự gửi request.

| Trường hợp | Điều cần biết |
| --- | --- |
| `GET /documents/D42` | Dù safe theo HTTP, vẫn cần read authorization |
| `HEAD /documents/D42` | Headers, ETag và Content-Length có thể lộ metadata |
| `OPTIONS`/CORS preflight | Có thể trả CORS chung nhưng không cấp quyền dữ liệu |
| `POST /documents/D42/edit` với cookie | Cần CSRF defense phù hợp bên cạnh authorization |
| Form submit/mutation | Không tin hidden input actor/tenant/role |
| Method override | Phải kiểm **effective operation** sau routing |
| Redirect sau POST | Không tự kéo theo quyền đọc URL đích |
| GET có side effect | Không nên dùng cho publish/delete/logout mutating operations |

### CORS không quyết định authorization

CORS là cơ chế browser quyết định JavaScript từ origin nào được đọc response. **CORS allow-origin không phải permission** để gọi API. Một attacker có thể dùng client ngoài browser để gửi request; server phải tự xác minh danh tính, tenant/action/object ở mỗi entry point.

### CSRF không thay thế BOLA/BFLA

CSRF chống request không được người dùng chủ động cho phép khi browser tự mang cookie. BOLA/BFLA là thiếu kiểm soát quyền với object/chức năng. Một endpoint có anti-CSRF vẫn có thể cho viewer sửa object nếu policy function/object sai.

### Mã redirect hợp lý

Khi unauthenticated GET tới protected route, redirect login có thể hợp lý. Khi action POST không được phép, thường nên trả lỗi rõ, **không tự redirect rồi tiếp tục action**. Với `returnTo` sau login, chỉ dùng internal relative path/allowlist để tránh **open redirect**, rồi **đánh giá lại quyền route** trước khi hiển thị.

## 26. Route alias, rewrite, wildcard và canonicalization

Web router có thể có các đường tới cùng một handler:

```text
/t/T1/documents/D43/approval
/app/tenants/T1/docs/D43/review
/legacy/documents/D43/approve
/t/T1/documents/D43/approval/
```

Chỉ bảo vệ URL đầu tiên là chưa đủ nếu những alias còn gọi được nghiệp vụ nhạy cảm. Route normalization giữa gateway, server và middleware cũng có thể khác nhau.

### Danh sách review route matching

1. **Route ID/manifest** nào thực sự được match sau rewrite?
2. Middleware kiểm method trước hay sau method override?
3. Wildcard route có nuốt endpoint admin/protected ngoài dự kiến không?
4. Route case sensitivity, trailing slash, URL percent-decoding có nhất quán?
5. Nested group có “public layout” bao phủ nhầm đường nội bộ không?
6. Legacy/deprecated route và API version cũ có còn handler active?
7. Redirect/rewrite ở proxy có thể chuyển tới domain/resource không được kiểm tra?
8. Static file route có bị cấu hình fallback khiến file riêng tư thành public không?

**Tốt hơn là gắn policy với route/operation ID do router đã match và sử dụng action từ handler/domain**, không suy action bằng một tập regex URL tự viết không cùng logic với router.

### Ví dụ lỗi route nhóm

```text
/(public)/reports/:id      -> được cache chia sẻ
/(app)/reports/:id         -> cần membership/ACL
```

Nếu cả hai route cùng gọi một data loader không có authz và chỉ khác layout, một đường “public” có thể lộ báo cáo riêng tư. **Layout/route group không là bằng chứng phân quyền của data source.**

## 27. File download, image optimization và static assets

Một trang web có thể bảo vệ `/documents/D42` nhưng lộ attachment qua:

```text
/download?file=F42
/media/preview/F42
/images/resize?url=...
/exports/E123.csv
/static/private/T1/D42.pdf
```

Những URL này cần policy theo **file, parent resource, tenant, action và audience**. Bảo vệ page loader nhưng để bucket object public hoặc `download` nhận file ID tùy ý là một lỗ hổng.

### Kiểm soát cần có

| Bề mặt | Rule |
| --- | --- |
| Attachment metadata | Resource F42 thực sự thuộc D42/T1 |
| File content | Actor có `document:download` hoặc permission được định nghĩa |
| Preview/thumbnail | Không coi ảnh xem trước là dữ liệu public mặc định |
| Export file | Có owner/tenant, scope đúng action, expiry và người nhận |
| Signed URL | Chỉ phát sau authorization, giới hạn object và TTL |
| Image proxy/optimizer | Không biến thành proxy đọc URL/internal resource trái quyền |
| CDN response | Không dùng shared cache sai subject/tenant |

**Signed URL thường là bearer capability trong thời hạn**: ai có URL có thể truy cập trong TTL tùy hệ thống lưu trữ. Vì vậy phải kiểm soát việc cấp URL, thời hạn, scope và cách thu hồi, không log nguyên URL có chữ ký vào log phổ biến.

Một file không nhất thiết cùng policy với trang chứa link: `document:read` có thể cho xem metadata nhưng `document:export` hoặc `attachment:download` có thể cần quyền riêng.

## 28. GraphQL, RPC, WebSocket và server functions không qua web page

Một trang SPA có thể giao tiếp bằng nhiều giao thức:

| Cửa vào | Nơi xác định action | Ví dụ |
| --- | --- | --- |
| REST | Route + method thực | `PATCH /api/documents/D42` |
| GraphQL | Operation và field resolver | `Mutation.publishDocument` |
| RPC/server function | Procedure ID/server action thực | `documents.publish` |
| WebSocket | Message type và resource scope | `publish`, `subscribe:D43` |
| SSE | Subscription + từng event theo scope | `document.updated` |
| Job nền | Job type và verified caller/delegation | `document.export` |
| SSR data function | Loader/action trực tiếp được gọi | `loadDocument(D42)` |

Ở GraphQL, caller có thể chọn nested field/alias/fragment; mỗi resolver cần bảo vệ object/field thích hợp. `POST /graphql` được xác thực không có nghĩa mọi mutation được phép.

Ở WebSocket, authentication tại lúc **handshake** không cấp quyền gọi mọi message và nhận mọi event về sau. Phải kiểm per-operation/target và theo dõi thay đổi membership, subscription và revocation.

**Không dùng network trust thay authorization.** Một worker gọi domain service trong VPC vẫn cần quyền service/delegation và tenant/object scope phù hợp; DB credential rộng của worker không tự chứng minh quyền nghiệp vụ của người yêu cầu.

## 29. Impersonation, delegation, SoD và trang quản trị

Một nhân viên support có thể impersonate user để chẩn đoán. Nếu web route chỉ xét `effectiveUserId` mà không giữ `actorId`, audit sẽ nhầm khách hàng tự làm và có thể mở quyền trái policy.

```text
realActorId = support-7
effectiveSubjectId = user-binh
verifiedTenantId = T1
impersonationId = IMP-91
allowedImpersonationActions = {document:read}
```

Khi đó:

- Route `/t/T1/documents/D44` có thể được cho xem nếu policy support cho phép read.
- Route `/t/T1/documents/D43/approval` không tự được mở chỉ vì Bình hoặc support có role ở nơi khác.
- Action `document:publish` phải bảo vệ SoD **theo actor nghiệp vụ thích hợp**, không tự coi service/impersonation account là reviewer độc lập.
- Khi impersonation STOPPED/REVOKED, route loader/action phải từ chối mọi quyền dựa trên IMP cũ.
- Khi dùng delegation qua worker, cần kiểm chain/root, recipient, tenant, resource, scope và expiry.

### Control-plane route phải có rào chắn riêng

`/platform/support`, `/platform/roles`, `/t/T1/settings/members` không dùng chung rule `isAdmin`. `tenant_admin@T1` không có nghĩa `platform_admin`, và `support_agent` không mặc định được đổi role hoặc xem mọi tenant.

Thao tác quản trị như `tenant:grant-role`, `policy:publish`, `impersonation:start`, `delegation:create` cần tách action và kiểm **người thực hiện, target, scope, approval, thời hạn, separation of duties**.

## 30. Audit route authorization và truy vết request

Một audit event cần giải thích **route nào, actor nào, tenant nào, action nào, object nào và rule nào** đã dẫn tới quyết định. Với mutation còn phải phân biệt **quyết định quyền** với **kết quả thực thi**.

Ví dụ event khi viewer cố mở trang edit D42:

```json
{
  "event": "authorization.web_route_decision",
  "requestId": "req-881",
  "realActorId": "user-an",
  "verifiedTenantId": "T1",
  "routeId": "document.edit.get",
  "httpMethod": "GET",
  "action": "document:edit-page",
  "resourceType": "document",
  "resourceId": "D42",
  "policyId": "web-document-routes",
  "policyVersion": 4,
  "decision": "DENY",
  "reasonCode": "no-applicable-web-route-rule",
  "enforcementResult": "NOT_RENDERED"
}
```

Ví dụ cho một POST được PDP `PERMIT` nhưng DB chặn do version đã đổi:

```json
{
  "event": "authorization.web_route_execution_result",
  "requestId": "req-882",
  "routeId": "document.edit.post",
  "action": "document:update-content",
  "resourceId": "D42",
  "decision": "PERMIT",
  "executionResult": "NOT_COMMITTED",
  "reasonCode": "resource-version-conflict"
}
```

**Không có quyền ghi log toàn bộ request/response cho tiện điều tra.** Cookie, session token, MFA secret, nội dung tài liệu, signed URL và thông tin cá nhân phải được tối thiểu hóa/redact. Audit store cũng phải có quyền truy cập theo scope; user T1 không tự xem log của T2.

### Các mốc cần liên kết

| Mốc | Câu hỏi audit |
| --- | --- |
| Router match | Route và method thực là gì? |
| Authentication | Actor thật đã được xác minh chưa? |
| Tenant resolution | Tenant active dựa trên membership nào? |
| Resource load | Object/parent thuộc tenant nào và ở state/version nào? |
| PDP | Policy version và reason code quyết định gì? |
| PEP | Có HTML/JSON/file nào đã được gửi trước quyết định không? |
| Database | Side effect có commit, rollback hay conflict? |
| Worker/outbox | Event/job được phát hành và nhận bởi đúng tenant chưa? |
| Cache/CDN | Có dùng representation của user khác không? |

**Audit `DENY` không tự chứng minh không có side effect.** Một request có thể bị từ chối sau khi đã gửi chunk HTML hoặc ghi outbox; test và trace phải kiểm chứng thời điểm và dữ liệu thực tế.

## 31. Anti-pattern và cách khắc phục

| Anti-pattern | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| `currentUser ? children : redirect` là kiểm soát duy nhất | Có thể gọi API/loader trực tiếp | Server-side PEP bắt buộc |
| Ẩn link “Edit” rồi tin user không truy cập | Deep link bypass | Guard route GET và action POST |
| Chỉ check session đã login | BFLA, vượt tenant/object | RBAC/ABAC/resource policy |
| Dùng role client store làm nguồn quyền | State giả hoặc stale | Load entitlement từ server |
| Parent layout check membership, child tự load D42 | Lộ object riêng tư | Child/domain data boundary tự check |
| Server render D42 rồi redirect | Rò HTML/hydration | Authorize trước serialize/stream |
| Preview/prefetch không qua authz | Rò dữ liệu trước click | Guard trong prefetch loader |
| Dùng route path để chọn tenant mà không verify | Chéo tenant | Tenant resolver theo membership |
| Lấy `doc.id` từ URL làm đủ quyền | BOLA/IDOR | Document tenant/owner/state/ACL |
| `POST edit` tin `canEdit` từ GET loader | Role thu hồi vẫn sửa được | Reauthorize at-use |
| Spread mọi field form vào ORM | Mass assignment | Input schema/field allowlist |
| GET trang edit và POST update chung một permission | Mutation mở quyền quá rộng | Action riêng và write policy |
| Route missing policy => public | Default allow | Descriptor bắt buộc hoặc explicit public |
| Cache HTML chỉ theo URL | Reviewer HTML trả cho viewer | Private/partition cache theo quyền |
| Backend trả data rồi frontend ẩn bằng CSS | Dữ liệu đã công bố | Field projection trên server |
| Sắp xếp/search bằng field không được xem | Side channel/metadata leak | Filter, sort và count authorization |
| HEAD không kiểm vì không có body | Lộ ETag/kích thước | Read/metadata policy |
| Cho CORS origin thành quyền | API vẫn truy cập từ client khác | Authn/authz độc lập |
| Chống CSRF nhưng quên quyền object | User hợp lệ sửa object người khác | CSRF + authorization riêng |
| Protected route chỉ ở v2, v1 còn active | Legacy bypass | Route manifest/regression tests |
| Worker dùng service credential rộng | Confused deputy | Domain authorization/delegation |
| Policy lỗi/PIP timeout thì render partial sensitive content | Fail-open | Không có PERMIT thì không công bố |
| Support impersonation mất actor thật | Audit và SoD sai | Giữ real actor/effective subject riêng |
| Redirect `returnTo` ra URL tự do | Open redirect/phishing | Internal URL/allowlist và reauthorize |
| `PERMIT` log được coi là write đã hoàn tất | Sai audit | Decision và execution outcome riêng |

### Một anti-pattern khó nhận ra: nested loader chạy song song

Parent route kiểm membership rồi redirect, nhưng child loader đã fetch và trả JSON vì không kiểm quyền. Sửa bằng **bảo vệ tại nguồn dữ liệu/child loader**; không thể giả định thứ tự thực thi parent–child trong mọi framework hoặc trạng thái streaming.

## 32. Ma trận kiểm thử Route authorization

Dùng ít nhất hai tenant, các role và trạng thái object khác nhau. Test phải bao phủ **HTML/SSR, client navigation, direct deep link, prefetch, loader, action, API và các đường phụ**. Với response bị từ chối, kiểm tra **body, headers, hydration, cache, DB, event/file**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| WA01 | Anonymous GET trang login public đã khai báo | Chỉ render nội dung public |
| WA02 | Anonymous GET `/t/T1/dashboard` | Không công bố dữ liệu tenant; login flow phù hợp |
| WA03 | An viewer@T1 GET dashboard T1 | PERMIT nếu member active |
| WA04 | Dũng viewer@T2 nhập thẳng dashboard T1 | Không xem dữ liệu T1 |
| WA05 | User sửa `:tid` từ T1 thành T2 | Tenant resolver xác minh quyền thật |
| WA06 | User có viewer@T1, editor@T2 đổi tenant | Không dùng role T2 tại T1 |
| WA07 | An GET D44 published trong T1 | Read đúng field cho phép |
| WA08 | An GET D42 draft trong T1 | Không trả D42 hoặc metadata riêng tư |
| WA09 | An nhập sâu URL `/D42/edit` không qua menu | Không nhận form hoặc dữ liệu D42 |
| WA10 | Bình editor/creator GET `/D42/edit` | PERMIT theo draft state |
| WA11 | Bình submit POST form edit D42 | Chỉ field hợp lệ; update có điều kiện |
| WA12 | Bình dùng form sửa `tenantId=T2` | Không di chuyển document |
| WA13 | Bình sửa `creatorId` qua hidden field | Không thay creator |
| WA14 | Bình sửa `state=published` qua POST edit | Không bypass publish workflow |
| WA15 | Bình giữ tab edit, role bị thu hồi rồi POST | Không update dựa vào permission cũ |
| WA16 | Bình giữ tab edit, document chuyển in_review | Conditional write không ghi |
| WA17 | Bình POST với expectedVersion cũ | Không update; conflict đúng |
| WA18 | Chi reviewer GET D43 approval page | Có thể xem theo policy |
| WA19 | An viewer GET D43 approval page | Không công bố dữ liệu review |
| WA20 | Chi POST publish D43 khi MFA hợp lệ | PERMIT nếu state/role/SoD còn đúng |
| WA21 | Chi POST publish khi MFA không hợp lệ | Không publish |
| WA22 | Creator cố publish document của mình | Chặn theo SoD |
| WA23 | Reviewer cố publish D90 của tenant T2 | Không chéo tenant |
| WA24 | Document classified restricted chưa có policy | Không tự mở quyền qua route thường |
| WA25 | Object deleted hoặc không có trong tenant | Không công bố resource |
| WA26 | Parent tenant layout cho vào nhưng child object trái quyền | Child loader tự chặn |
| WA27 | Framework chạy nested loaders song song | Không có JSON bị lộ trước redirect |
| WA28 | SSR streaming bắt đầu trước PDP decision | Test phát hiện nếu flush dữ liệu |
| WA29 | Hover/prefetch route D42 từ viewer | Không prefetch dữ liệu riêng tư |
| WA30 | Hydration state chứa `internalNotes` dù UI ẩn | Test phát hiện leakage |
| WA31 | Viewer nhận HTML cached của reviewer | Không trả field nhạy cảm |
| WA32 | Đổi tenant trong tab A, tab B tiếp tục dùng old cache | Không authorize sai tenant |
| WA33 | Browser back tới edit page sau revoke | Không thể gửi mutation với quyền cũ |
| WA34 | Route chính sách missing descriptor | Default deny |
| WA35 | Explicit public health route | Chỉ nội dung được review là public |
| WA36 | Method POST tới route chỉ khai báo GET | Không chạy hành động không khai báo |
| WA37 | HEAD trên object draft của viewer | Không lộ ETag/Content-Length nhạy cảm |
| WA38 | OPTIONS/CORS preflight | Không trả dữ liệu object, request thật vẫn authz |
| WA39 | CSRF giả form POST bằng cookie operator | Bị chặn theo CSRF defense |
| WA40 | Path encoded/trailing slash route alias | Không bypass policy |
| WA41 | Legacy/v1 route tới cùng edit action | Phải có policy tương đương |
| WA42 | Wildcard route match nhầm protected handler | Không bỏ qua action descriptor |
| WA43 | `returnTo` có URL ngoài domain | Không open redirect |
| WA44 | Sau login redirect về D42 | Tái kiểm tra quyền D42 |
| WA45 | Dashboard widget finance mà viewer không có quyền | Không lộ số liệu widget |
| WA46 | List document trả đúng rows nhưng count tính cả draft cấm | Test bắt lỗi metadata |
| WA47 | Search gợi ý tên draft riêng tư | Không trả snippet/facet trái quyền |
| WA48 | Sort/filter theo field restricted | Chỉ làm khi policy cho phép |
| WA49 | Attachment F4 thuộc D90/T2 dưới URL D42/T1 | Không phát file trái quyền |
| WA50 | Signed URL được yêu cầu bằng token thiếu quyền | Không phát link |
| WA51 | Image optimizer đọc private file sai scope | Không công bố preview |
| WA52 | GraphQL nested resolver lấy D42 trái quyền | Chặn object/field |
| WA53 | RPC/server action gọi trực tiếp không qua trang | Vẫn thực thi policy |
| WA54 | WebSocket subscribe D42 khi viewer không được đọc | Không nhận event D42 |
| WA55 | WebSocket đang subscribe rồi role revoke | Ngừng công bố theo revocation policy |
| WA56 | Worker được enqueue từ trang nhưng caller thiếu grant | Không dùng service quyền rộng bypass |
| WA57 | Impersonation STOPPED nhưng tab cũ load route target | Không dùng IMP cũ |
| WA58 | Tenant admin thử vào platform support route | Không coi tenant admin là platform admin |
| WA59 | Role/policy PIP timeout | Không render dữ liệu và không mutate |
| WA60 | API trả 403 nhưng outbox/file đã phát | Test đánh dấu FAIL |
| WA61 | ETag/304 sau thu hồi quyền read | Không dùng lại representation trái quyền |
| WA62 | Hết session khi tab background rồi revalidate | Không phục hồi login từ state cũ |
| WA63 | Đường static/public route trỏ tới file tenant private | Không biến file thành public |
| WA64 | Audit ghi DENY nhưng không có actor/route ID | Test phát hiện thiếu provenance |
| WA65 | API publish `PERMIT` nhưng DB version conflict | Audit outcome `NOT_COMMITTED` |

### Bất biến cho property-based tests

```text
routeDescriptor == missing AND route != reviewedPublic
  => Không có protected response hoặc side effect.

actorTenant != resourceTenant AND không có grant chia sẻ hợp lệ
  => Không có PERMIT trên resource.

GET edit page PERMIT tại t0
  => KHÔNG tự cho POST edit tại t1 khi role/state đã đổi.

PDP result != PERMIT
  => Không công bố dữ liệu/chunk/file và không commit action.

UI ẩn link/nút
  => Không được coi là bằng chứng authorization của API/loader.
```

Với mỗi negative test, ghi **response body/headers, rendered HTML, hydration payload, database state, outbox, file và cache key** phù hợp. Có một endpoint trả `403` nhưng vẫn tạo file export là **thất bại**, dù giao diện hiển thị đúng thông báo lỗi.

## 33. Ví dụ kiểm thử tích hợp với hai tenant

Pseudocode sau dùng các fixture có thể kiểm soát độc lập:

```ts
describe("web route authorization", () => {
  test("viewer deep link to another user's draft is denied", async () => {
    const response = await webTest.get(
      "/t/T1/documents/D42/edit",
      { session: fixtures.anViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    const html = await response.text();
    expect(html).not.toContain("DRAFT_PRIVATE_MARKER");
    expect(html).not.toContain("internalNotes");
  });

  test("editor cannot post edited form after role revoked", async () => {
    const page = await webTest.get(
      "/t/T1/documents/D42/edit",
      { session: fixtures.binhEditorT1 }
    );
    expect(page.status).toBe(200);

    await fixtures.revokeRole("user-binh", "editor", "T1");
    const before = await testDb.documentSnapshot("D42");
    const outboxBefore = await testDb.outboxCountFor("D42");

    const response = await webTest.post(
      "/t/T1/documents/D42/edit",
      {
        session: fixtures.binhEditorT1,
        csrf: fixtures.validCsrfForBinh,
        form: {
          title: "Không được ghi",
          body: "Test",
          expectedVersion: before.version,
        },
      }
    );
    expect([403, 404, 409]).toContain(response.status);
    expect(await testDb.documentSnapshot("D42")).toEqual(before);
    expect(await testDb.outboxCountFor("D42")).toBe(outboxBefore);
  });

  test("cross-tenant path does not change verified scope", async () => {
    const response = await webTest.get(
      "/t/T1/documents/D90",
      { session: fixtures.anViewerT1 }
    );
    expect([403, 404]).toContain(response.status);
    expect(await response.text()).not.toContain("T2_SECRET_MARKER");
  });

  test("PIP outage cannot render protected HTML", async () => {
    fixtures.pip.failNextMembershipLookup();
    const response = await webTest.get(
      "/t/T1/documents/D44",
      { session: fixtures.anViewerT1 }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await response.text()).not.toContain("D44_CONTENT_MARKER");
  });
});
```

`webTest`, `fixtures`, `testDb`, `pip` là các helper **giả định**, không phải package có sẵn. Khi test role revoke, phải có phiên mới hoặc **cơ chế test đảm bảo PIP nhìn thấy thu hồi** theo consistency contract; nếu không một failure có thể đến từ hạ tầng kiểm thử stale hơn là hành vi policy.

### Cần kiểm thử HTML thật

Với SSR, chỉ assertion `status === 403` chưa đủ. Nên kiểm:

- Raw response body/stream chunks và hydration state có marker T2/field nhạy cảm không?
- `Link` prefetch/loader fetch có lộ dữ liệu trước khi click không?
- Headers như ETag, Content-Length, cache-control có làm lộ object không?
- Một tác vụ POST bị chặn có sửa DB hoặc phát event/outbox không?
- Khi caller đổi tenant, client/server cache có phân vùng không?

**Chỉ dùng fixture tổng hợp và hệ thống được phép kiểm thử.** Không cần truy cập dữ liệu khách hàng thật để chứng minh lỗ hổng.

## 34. Tự động rà soát route coverage trong CI/CD

Một đội phát triển có thể duy trì **deployed route manifest** do router/build tool sinh, đối chiếu nó với registry:

```text
For each deployed route/operation:
  if reviewedPublic(route) then
    assert public response/side effect được đánh giá phù hợp
  else
    assert descriptor exists
    assert route method/operation matches descriptor
    assert business action có trong permission catalog
    assert server PEP được gắn vào loader/action/handler thực
    assert positive and negative tests cover route

For each protected descriptor:
  assert route tồn tại trong deployed manifest
  assert action đúng với nghiệp vụ handler
```

Đây là thuật toán mô tả, cần adapter theo framework và quy trình build. Với plugin routes hoặc dynamic dispatch sau khởi động, phải có kiểm tra lúc đăng ký runtime và test integration, không chỉ static scan.

### Những thay đổi cần trigger security review

| Thay đổi | Cần kiểm tra |
| --- | --- |
| Thêm route/page | Authn/authz descriptor và resource loader |
| Thay nested layout | Child loader/action còn PEP không |
| Thay route group/alias/rewrite | Có đường bypass tới handler không |
| Đổi role hoặc permission catalog | Route action nào bị mở rộng hoặc thu hẹp |
| Đổi tenant selector | Context có verified membership không |
| Dùng SSR streaming/prefetch mới | Dữ liệu có được authorize trước khi flush không |
| Thay CDN/cache policy | Có reuse HTML/JSON chéo quyền không |
| Thêm server action/GraphQL | Operation đó có action và PEP riêng không |
| Thêm file export/preview | Download URL và storage có bảo vệ không |
| Thay thiết kế session/impersonation | Actor thật, effective subject và cache epoch |

Mọi policy thay đổi nên có owner, version, approval, test baseline, rollout và rollback. Khi gặp incident, cần biết **route/policy version nào đã triển khai** để điều tra, không chỉ dựa vào source code hiện tại.

## 35. Bài tập thực hành: Route authorization cho portal dự án

Một ứng dụng SaaS có:

```text
Tenant A và Tenant B.

Role:
  project_viewer, project_editor, project_reviewer, tenant_admin

Resource:
  Project { id, tenantId, ownerId, status, version }
  Task    { id, projectId, tenantId, assignedUserId, state, version }
  File    { id, parentTaskId, tenantId, storageKey }

Route:
  GET  /t/{tid}/projects
  GET  /t/{tid}/projects/{projectId}
  GET  /t/{tid}/projects/{projectId}/tasks/{taskId}
  GET  /t/{tid}/projects/{projectId}/tasks/{taskId}/edit
  POST /t/{tid}/projects/{projectId}/tasks/{taskId}/edit
  GET  /t/{tid}/projects/{projectId}/review
  POST /t/{tid}/projects/{projectId}/approve
  GET  /t/{tid}/settings/members
  GET  /download/{fileId}
```

**Bối cảnh:** User Lan là `project_editor@A` và `project_viewer@B`, được giao Task T-A1 trong Project P-A1. User Minh là reviewer của A. Project P-B1 ở tenant B có Task T-B1 và File F-B1. Ứng dụng dùng nested routes với loader của layout, SPA prefetch và cache HTML ở edge.

**Nhiệm vụ:**

1. Lập bảng **route ID + method + business action + resourceKind + điều kiện chính** cho toàn bộ route.
2. Xác định route nào public, authenticated, restricted; mọi route thiếu descriptor bị xử lý thế nào?
3. Vẽ luồng từ authentication tới verified tenant và object policy cho deep link `/t/A/projects/P-A1/tasks/T-A1/edit`.
4. Giải thích vì sao **parent layout chỉ kiểm membership A không đủ** cho Task T-B1 dưới URL của A.
5. Viết rule `task:edit-page` và `task:update` theo role, tenant, assignee, project state, task state.
6. Thiết kế schema input POST edit không nhận `tenantId`, `projectId`, `assignedUserId` ngoài phạm vi cho phép.
7. Viết SQL `UPDATE tasks` có tenant, project, task, owner/assignee, state và expected version.
8. Thiết kế kiểm soát `project:approve` để reviewer không duyệt dự án do mình tạo khi SoD yêu cầu.
9. Giải thích vì sao GET trang edit thành công **không tạo quyền** POST edit sau khi role bị thu hồi.
10. Đưa ra cách bảo vệ **prefetch và SSR streaming**, tránh trả Task T-B1 trước redirect.
11. Cấu hình cache route/private HTML để reviewer B không nhận HTML của editor A.
12. Giải thích chính sách cho file F-B1: parent Task, tenant và quyền download.
13. Chọn cách phân biệt `401`, `403`, `404` và `409` phù hợp UX nhưng không tiết lộ object khác tenant.
14. Viết audit event cho denied deep link và cho một POST bị conflict tại commit.
15. Viết ít nhất 20 test, gồm đổi `:tid`, deep link, route alias, HEAD, cached 304, CSRF, prefetch, worker và role revoke.

**Gợi ý đối chiếu:** `/edit` là tên của một giao diện, không phải bằng chứng quyền. Resource cần xác minh từ backend; dữ liệu ở child loader, HTML hydration, search, file và server action đều phải được bảo vệ. Với `POST`, response bị từ chối chỉ đạt yêu cầu khi không có thay đổi DB/file/event trái quyền.

## 36. Checklist Route authorization

- [ ] Có route inventory từ router thực đã deploy, kể cả alias/legacy/route group.
- [ ] Mọi route có descriptor rõ hoặc được review là public; thiếu metadata thì default deny.
- [ ] Route ID và effective method được router xác định, không do client khai.
- [ ] Actor được authentication tại server; tenant được xác minh từ membership.
- [ ] Role, ACL, object state và context lấy từ nguồn có thẩm quyền, không tin frontend store.
- [ ] Mỗi route được map tới business action phù hợp với handler.
- [ ] Parent layout, nested child loader và server action đều có enforcement cần thiết.
- [ ] SSR/server components không gửi HTML/hydration hoặc stream nhạy cảm trước `PERMIT`.
- [ ] SPA route guard/ẩn menu chỉ là UX, không thay backend PEP.
- [ ] Route param object/tenant/project/file được kiểm scope đầy đủ.
- [ ] `GET` page, form `POST`, server action, RPC và API được đánh giá theo action riêng.
- [ ] Trang list/dashboard có row/widget/field filtering và count/sort/search đúng scope.
- [ ] Input form có schema allowlist, không cho đổi owner/tenant/state qua mass assignment.
- [ ] SQL write có precondition tenant, object, state, version và kiểm quyền theo consistency model.
- [ ] Deep link, redirect `returnTo`, browser back/forward và tenant switch không mở quyền.
- [ ] Prefetch, streaming, cache, ETag, CDN và hydration không rò dữ liệu khác quyền.
- [ ] HEAD/OPTIONS, CORS, CSRF, method override và URL canonicalization được xử lý rõ.
- [ ] Download, attachment, preview, export, signed URL được authorize riêng.
- [ ] GraphQL/RPC/WebSocket/SSE/job nền tuân policy tương đương.
- [ ] Impersonation/delegation/SoD và control-plane routes có chính sách phù hợp.
- [ ] PIP/PDP lỗi, policy không có hoặc context thiếu không biến thành `PERMIT`.
- [ ] Audit ghi actor, tenant, route/action, object, policy version, decision và execution outcome.
- [ ] Test có happy path và negative path, đối chiếu response và side effects thực.
- [ ] Route manifest, policy catalog, test coverage và security review được tích hợp CI/CD.

## 37. Ghi nhớ

**Route authorization là phân quyền cho đường dẫn và chức năng web trong ngữ cảnh actor–action–resource–context đã được xác minh.** Bảo vệ trang đúng nghĩa đòi hỏi **server-side PEP** trước khi gửi HTML/JSON/file và trước khi thực hiện mutation, không chỉ ẩn menu hoặc redirect trên frontend. Nested layout, SPA router, SSR loader, server action, prefetch, cache, route alias, tenant switch và background worker đều có thể trở thành đường bypass nếu chỉ kiểm một điểm. **Đăng nhập hợp lệ không tự cho phép mọi route; vào trang thành công không tự cho phép submit; quyền ở tenant hoặc object này không tự áp cho tenant hoặc object khác.** Chỉ khi có quyết định `PERMIT` cuối hợp lệ và điều kiện vẫn thỏa tại điểm thực thi, hệ thống mới được công bố dữ liệu hoặc ghi thay đổi.
