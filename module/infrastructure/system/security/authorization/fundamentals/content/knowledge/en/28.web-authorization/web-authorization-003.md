# Method authorization — Phân quyền theo phương thức và hành động trên Web

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **method authorization** trong ứng dụng Web ở hai tầng: phân quyền theo **HTTP method + route/operation** và phân quyền tại **method nghiệp vụ/service** thật sự thực hiện hành động.
2. Phân biệt **GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE** theo ngữ nghĩa HTTP, không tự suy `GET = public` hoặc `POST = admin`; ánh xạ mỗi operation sang **canonical action/permission**.
3. Enforce tại **server-side PEP/PDP/PIP**, kết hợp role/RBAC, ABAC, tenant, ownership/ReBAC, object-level, field-level, trạng thái và separation of duties (SoD).
4. Phát hiện **Broken Function Level Authorization (BFLA)**, **Broken Object Level Authorization (BOLA/IDOR)**, method override/tunneling, route alias, fallback, proxy rewrite và cách bỏ qua bảo vệ chỉ đặt ở UI/router.
5. Viết handler, policy TypeScript, Spring method security minh họa, SQL scoped/conditional DML và bộ kiểm thử trực tiếp qua HTTP với nguyên tắc **deny by default / fail closed** và chống TOCTOU.

## 1. Method authorization là gì?

Khi client gửi một request Web, server biết ít nhất **phương thức HTTP**, **đường dẫn**, **principal đã xác thực** và dữ liệu liên quan. Method authorization xác định **ai được gọi operation nào**, không đơn thuần cho phép một URL.

Ví dụ:

~~~http
GET /api/documents/D-101 HTTP/1.1
Authorization: Bearer <access-token>
~~~

và:

~~~http
DELETE /api/documents/D-101 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Hai request cùng đường dẫn nhưng **hành động hoàn toàn khác**. Người có quyền xem tài liệu không tự có quyền xóa nó.

**Nguyên tắc:** Server cần ánh xạ request đến **business operation** rồi kiểm đúng action, resource và context trước khi đọc dữ liệu hoặc tạo side effect.

### Hai tầng dễ bị nhầm

| Tầng | “Method” có nghĩa gì? | Ví dụ |
| --- | --- | --- |
| **HTTP method authorization** | HTTP verb + route/endpoint được phép gọi bởi subject | `GET /documents/:id` cần `document.read`; `DELETE ...` cần `document.delete` |
| **Service/method-level authorization** | Hàm nghiệp vụ thật thực thi command cũng được bảo vệ | `DocumentService.delete(id, actor)` phải kiểm quyền trước khi xóa, kể cả worker gọi trực tiếp |

Trong Web authorization, hai tầng **bổ trợ** nhau. Chỉ kiểm ở route nhưng có đường gọi service khác sẽ tạo bypass; chỉ đặt annotation ở service nhưng API cho phép serialize dữ liệu trước khi gọi service cũng có nguy cơ rò rỉ.

### Cách diễn giải qua mô hình phân quyền

~~~text
Subject:     Lan, tenant_editor tại T-A
Action:      document.updateContent
Resource:    D-101 thuộc T-A, owner Lan, status=draft
Context:     request đã xác thực, membership active, policy hiện hành
HTTP method: PATCH
Route:       /api/documents/D-101/content

Final Permit chỉ khi:
  token/session và principal hợp lệ;
  operation PATCH này ánh xạ tới document.updateContent;
  role cấp permission đúng tenant;
  Lan có quan hệ được phép trên D-101;
  trạng thái và mọi điều kiện khác đạt;
  PEP thực sự enforce tại server.
~~~

Phương thức HTTP là **một đầu vào chọn operation**, còn Permit đến từ **chính sách cho action/resource cụ thể**. Không có quy tắc “mọi PATCH đều được phép cho editor” nếu có endpoint PATCH thay quyền owner hoặc workflow approval.

## 2. Ngữ nghĩa các HTTP method cần hiểu đúng

| HTTP method | Công dụng thường gặp | Thuộc tính HTTP cơ bản | Rủi ro authorization |
| --- | --- | --- | --- |
| **GET** | Đọc representation | *Safe*, *idempotent* theo ngữ nghĩa HTTP | Đọc IDOR/BOLA, rò dữ liệu nhạy cảm, GET chứa side effect trái chuẩn |
| **HEAD** | Metadata của GET, không có response body | *Safe*, *idempotent* | Rò sự tồn tại, ETag, kích thước, trạng thái tài nguyên |
| **OPTIONS** | Hỏi khả năng/communication options; CORS preflight | *Safe*, *idempotent* | Nhầm CORS với cấp quyền, lộ khả năng endpoint |
| **POST** | Xử lý theo semantic của resource; thường create/command | Thường **không** idempotent mặc định | Có thể là approve, grant role, transfer, export, không chỉ create |
| **PUT** | Tạo/thay thế state của target resource theo contract | *Idempotent* về intended effect | Ghi đè field nhạy cảm, đổi owner/tenant qua replace |
| **PATCH** | Áp dụng sửa đổi một phần | Không idempotent mặc định; **có thể** thiết kế idempotent | Mass assignment, JSON Patch path nhạy cảm, workflow bypass |
| **DELETE** | Yêu cầu xóa target resource | *Idempotent* về intended effect | Xóa trái quyền, vượt tenant, retention/legal hold |

**Safe** nghĩa là client không *yêu cầu* thay đổi trạng thái máy chủ qua method đó theo ngữ nghĩa HTTP; nó không có nghĩa response không nhạy cảm. **Idempotent** nghĩa là nhiều request giống nhau có cùng *intended effect* như một request, không có nghĩa quyền được kiểm một lần là đủ.

Một GET có thể vẫn sinh log, metrics hoặc side effects phụ tùy hạ tầng; **không được thiết kế GET chủ động chuyển tiền, xóa dữ liệu hoặc phê duyệt** rồi dựa vào assumption “GET là an toàn”.

### Method HTTP không tương ứng một-một với permission

Ví dụ:

~~~text
GET  /documents/:id                 -> document.read
HEAD /documents/:id                 -> document.metadata.read
GET  /documents/:id/attachments/:f  -> attachment.download
POST /documents                     -> document.create
PUT  /documents/:id                 -> document.replace
PATCH /documents/:id/content        -> document.updateContent
POST /documents/:id/approve         -> document.approve
POST /documents/:id/export          -> document.export
DELETE /documents/:id               -> document.delete
~~~

Một **GET download** có thể có permission khác với GET metadata. Một **POST approve** không được phép chỉ nhờ `document.create`. Server cần **catalog operation → canonical action** được review.

## 3. Authentication khác authorization theo method

Authentication trả lời: **Ai đang gọi?** Authorization trả lời: **Người đó có được thực thi operation này trên resource này trong điều kiện này không?**

~~~text
Authentication:
  Token hợp lệ -> actor = Minh

Authorization:
  PATCH /documents/D-101/content
  -> action = document.updateContent
  -> Minh có permission không?
  -> D-101 thuộc tenant nào?
  -> Minh có ownership/relationship không?
  -> D-101 có ở trạng thái cho phép sửa không?
~~~

Token hợp lệ nhưng role chỉ có `document.read` **không cấp** quyền PATCH, DELETE hoặc POST approve. Ngược lại, actor có role editor ở tenant `T-A` không được dùng role đó để thực hiện operation trên object `T-B`.

### Một policy mẫu

~~~text
PERMIT document.updateContent IF
  actor authenticated
  AND activeMembership(actor, document.tenantId)
  AND verifiedTenant == document.tenantId
  AND roleGrants(actor, document.tenantId, document.updateContent)
  AND actor.id == document.ownerId
  AND document.status == draft
  AND noApplicableExplicitDeny
  AND mandatoryObligationsSatisfied

ELSE: không thực thi.
~~~

Policy này dành cho ví dụ ở bài, không phải policy phổ quát: có hệ thống cho editor của project sửa document người khác, hoặc yêu cầu step-up cho dữ liệu restricted. Nhưng **mỗi ngoại lệ phải được định nghĩa rõ trong policy server**, không biến thành “có role editor thì bỏ qua ownership”.

## 4. BFLA, BOLA và method authorization

### Broken Function Level Authorization (BFLA)

User Minh chỉ là viewer. UI không hiển thị nút “Delete”, nhưng backend có:

~~~http
DELETE /api/documents/D-101 HTTP/1.1
Authorization: Bearer <valid-viewer-token>
~~~

Nếu server chỉ kiểm token hợp lệ, Minh có thể xóa. **Lỗ hổng là thiếu kiểm action/function** `document.delete`.

### Broken Object Level Authorization (BOLA/IDOR)

Lan có quyền PATCH document `D-101` của mình nhưng đổi URL thành `D-102` của người khác:

~~~http
PATCH /api/documents/D-102/content HTTP/1.1
Authorization: Bearer <valid-editor-token>
Content-Type: application/json

{"title":"Sửa tài liệu người khác"}
~~~

Nếu handler chỉ kiểm role editor, server có thể sửa tài liệu ngoài quyền. **Lỗ hổng là thiếu object/resource authorization**.

### Hai kiểm soát phải cùng có

| Actor | Method/operation | Resource | Function permission | Object permission | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Minh viewer | GET/read | D-101 được chia sẻ | Có | Có | Có thể Permit |
| Minh viewer | PATCH/update | D-101 | Không | Có thể có | Deny |
| Lan editor | PATCH/update | D-101 mình sở hữu | Có | Có | Có thể Permit |
| Lan editor | PATCH/update | D-102 của người khác | Có | Không | Deny |
| Lan editor T-A | DELETE/delete | D-B9 tenant T-B | Tùy role | Không cùng tenant | Deny |
| Admin | POST/approve | Document do chính admin tạo | Có thể có | SoD không đạt | Deny |

**Không chấp nhận**: kiểm action ở router một nơi, nhưng object ở client; hoặc object ở service nhưng không phân biệt method/command.

## 5. Thiết kế route–method–action matrix

Một API cần danh mục operation cụ thể:

| HTTP method | Route | Canonical action | Điều kiện domain điển hình |
| --- | --- | --- | --- |
| `GET` | `/documents/:id` | `document.read` | Membership, owner/ACL, field |
| `HEAD` | `/documents/:id` | `document.metadata.read` | Không lộ metadata ngoài quyền |
| `POST` | `/documents` | `document.create` | Quyền tạo trong tenant/project đích |
| `PUT` | `/documents/:id` | `document.replace` | Quyền thay toàn representation, field allowlist |
| `PATCH` | `/documents/:id/content` | `document.updateContent` | Editor/owner/draft |
| `POST` | `/documents/:id/approve` | `document.approve` | Approver, pending, SoD, step-up |
| `POST` | `/documents/:id/export` | `document.export` | Export scope, permission, classification, quota |
| `DELETE` | `/documents/:id` | `document.delete` | Delete role, retention/hold, owner/approval |
| `GET` | `/documents/:id/files/:f` | `attachment.download` | File thuộc document, tenant, ACL |
| `POST` | `/tenants/:tid/members/:uid/roles` | `membership.grantRole` | Grantable role, tenant, approval, SoD |

### Không chỉ dựa vào method

Không an toàn:

~~~ts
// SAI: mọi GET đều đọc công khai, mọi POST đều là tạo đơn giản.
if (req.method === "GET") return next();
if (req.method === "POST" && user.role === "editor") return next();
~~~

Nếu `POST /approve` sử dụng cùng điều kiện “editor được POST”, BFLA xảy ra. Nếu `GET /audit` cho tất cả authenticated user, dữ liệu kiểm toán có thể bị lộ.

### Không chỉ dựa vào URL

Không an toàn:

~~~ts
// SAI: chỉ xét đường dẫn, bỏ operation.
if (req.path.startsWith("/documents/") && hasDocumentReadPermission) {
  next();
}
~~~

`DELETE /documents/:id` cũng có prefix đó. Route matching cần đúng **method, route pattern và canonical business operation**.

### Không suy permission từ tên router handler

Một handler `updateDocument` có thể đồng thời đổi `status`, `ownerId` và nội dung nếu dùng raw body. Tên method “update” không tự chứng minh nó chỉ làm action `document.updateContent`. Định nghĩa rõ **business contract và field allowlist**.

## 6. Thứ tự xử lý request an toàn

~~~mermaid
flowchart TD
    C["Browser / Mobile / API client"] --> G["Ingress/Gateway"]
    G --> M["Normalize method/path theo routing policy"]
    M --> A["Authenticate caller + token/session"]
    A --> R["Match exact method + route -> canonical action"]
    R --> P["PEP: resolve target object, tenant, membership"]
    P --> D["PDP: action + RBAC + ABAC + ReBAC + SoD"]
    D --> Q{"Final Permit?"}
    Q -->|"Không / lỗi"| X["Deny/Fail closed; no side effect"]
    Q -->|"Có"| O["Enforce obligations + field allowlist"]
    O --> W["Business service + conditional transaction"]
    W --> H["Authorized response + audit"]
~~~

Trong thực tế, router có thể match trước authentication để tìm middleware; sơ đồ mô tả **phụ thuộc logic**, không bắt buộc mọi framework thực thi đúng một thứ tự vật lý. Quan trọng là **không có resource dữ liệu nhạy cảm/side effect được phục vụ trước khi chính sách cuối cùng đạt**.

### Phân chia PEP/PDP/PIP/PAP

| Thành phần | Trách nhiệm |
| --- | --- |
| **PEP (Policy Enforcement Point)** | Giữ execution, chặn Deny/Indeterminate hoặc lỗi policy |
| **PDP (Policy Decision Point)** | Đánh giá canonical action trên subject/resource/context |
| **PIP (Policy Information Point)** | Nạp role, membership, owner, tenant, object relations, state |
| **PAP (Policy Administration Point)** | Định nghĩa policy, permission catalog, method mapping, version |
| **Business layer** | Thực thi operation đúng nghĩa, không lạm quyền khác |
| **Data layer** | Scoped queries, concurrency/version/transaction, row/field defense |

**PEP không được coi một cờ `allowed=true` từ body/browser là quyết định PDP**. Principal và quyền phải có nguồn tin cậy.

## 7. Client-side check chỉ hỗ trợ trải nghiệm

Frontend có thể render:

~~~tsx
function DocumentActions(props: {
  canRead: boolean;
  canUpdate: boolean;
  canDelete: boolean;
}) {
  return (
    <div>
      {props.canRead && <a href="/documents/D-101">View</a>}
      {props.canUpdate && <button>Edit</button>}
      {props.canDelete && <button>Delete</button>}
    </div>
  );
}
~~~

Đây là **UX guard**, không phải security boundary. Người dùng vẫn có thể gửi POST, PATCH, DELETE trực tiếp bằng HTTP client hoặc tự sửa JavaScript. Backend phải kiểm method/action trên mọi request.

### Khi API trả capabilities

~~~json
{
  "documentId": "D-101",
  "capabilities": {
    "read": true,
    "updateContent": false,
    "approve": false,
    "delete": false
  }
}
~~~

Capabilities giúp UI giải thích trạng thái, nhưng có thể stale khi role, owner, policy hoặc document status đổi. Khi người dùng bấm nút, **server đánh giá lại quyền**; không dùng capabilities do client gửi trả làm authority.

## 8. HTTP method override/tunneling và routing mismatch

Một số stack cho phép phương thức HTTP thực bị **thay thế logic** bằng header, query hoặc form field:

~~~http
POST /api/documents/D-101 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{"reason":"cleanup"}
~~~

Hoặc:

~~~text
POST /documents/D-101?_method=DELETE
POST body: _method=DELETE
~~~

Nếu gateway chỉ kiểm **POST** nhưng framework sau đó diễn giải thành **DELETE**, method authorization có thể bị bypass.

### Có hai hướng an toàn

1. **Không hỗ trợ method override:** reject/ignore rõ các override header/form/query theo cấu hình thống nhất, không có middleware downstream tự diễn giải.
2. **Có hỗ trợ theo nhu cầu legacy:** quy định chính xác method nào được override, normalize **trước khi chọn action/authorization**, kiểm **effective method** tại PEP và bảo đảm gateway/service cùng hiểu một method.

**Chỉ xóa header ở frontend không đủ**, vì client khác có thể gửi trực tiếp. Không cho `POST` đi vào operation `DELETE` chỉ với permission POST.

### Proxy và framework có thể khác cách hiểu

- Reverse proxy rewrite path hoặc method trước khi vào app.
- Framework tự hỗ trợ HEAD bằng cách xử lý như GET.
- Router chấp nhận trailing slash, path case, URL encoding hoặc alias khác nhau.
- Một middleware authz chạy **trước** layer đổi method, layer sau chạy command khác.

**Bất đồng giữa cách normalize/match của thành phần kiểm quyền và thành phần thực thi** là nguy cơ method confusion. Cần một contract canonical method/route/action xuyên ingress–router–service.

## 9. HEAD: không có body vẫn có thể lộ thông tin

Theo HTTP, HEAD có thể cung cấp header tương tự GET nhưng không có response body. Các trường như:

~~~http
HTTP/1.1 200 OK
Content-Length: 93471
ETag: "doc-private-v14"
Last-Modified: Sat, 28 Nov 2026 10:00:00 GMT
~~~

có thể cho biết tài liệu tồn tại, kích thước và thời điểm sửa. Vì vậy **HEAD không mặc định public**.

### Hai thiết kế hợp lệ

- Gắn HEAD vào **cùng kiểm soát đọc** như GET và không trả body.
- Định nghĩa riêng `document.metadata.read` nếu metadata có phạm vi quyền khác; phải bảo đảm không rò dữ liệu khi GET/HEAD qua alias/fallback.

**Cảnh báo framework:** Nhiều router tự đáp ứng HEAD bằng handler GET. Nếu chỉ bảo vệ GET với một middleware không bao phủ HEAD, kết quả có thể phụ thuộc cách framework match. Cần kiểm thử cả HEAD, nhất là `200/404`, ETag, Content-Length và cache.

### HEAD không thay đổi resource

Không triển khai kiểu:

~~~text
HEAD /documents/:id/approve -> approve document
~~~

Đây là side effect không phù hợp ngữ nghĩa HTTP và có nguy cơ xảy ra do crawler, proxy hoặc client tự động. Approve cần command POST và action/permission riêng.

## 10. OPTIONS, CORS preflight và quyền API

Browser có thể gửi một preflight:

~~~http
OPTIONS /api/documents/D-101 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
~~~

**OPTIONS/preflight không thực thi DELETE.** Một response CORS cho phép browser thử DELETE từ origin được cấu hình **không có nghĩa** actor có permission `document.delete`.

### Không nhầm hai quyết định

| Loại kiểm tra | Câu hỏi |
| --- | --- |
| **CORS policy** | Origin/header/method nào browser được phép gửi hoặc đọc response? |
| **Method authorization** | Actor có quyền thực hiện DELETE trên document cụ thể không? |

Ngay cả khi preflight thành công, **request DELETE thực tế** vẫn cần authentication và authorization. Ngược lại, CORS chặn một browser không tự làm endpoint an toàn với CLI, service hoặc script không chịu ràng buộc CORS của browser.

### Preflight không nhất thiết có bearer token/cookie như actual request

Một thiết kế có thể cho preflight đi qua middleware CORS **không yêu cầu user authentication**, với response giới hạn thông tin, nhưng phải bảo đảm:

- Preflight **không có side effect nghiệp vụ**.
- Không trả dữ liệu nhạy cảm của resource.
- Không dùng preflight làm bằng chứng user được phép action.
- Actual request vẫn đi qua authentication, scope/function/object authorization.

Nếu ứng dụng có OPTIONS nghiệp vụ riêng không phải preflight, nó vẫn cần threat model và access policy tương ứng.

## 11. GET không được làm thay đổi nghiệp vụ nhạy cảm

Các URL sau là anti-pattern:

~~~text
GET /orders/ORD-9/approve
GET /users/U-7/delete
GET /admin/grant-role?userId=U-7&role=admin
~~~

Chúng có thể được gọi bởi crawler, prefetcher, link preview, browser history, monitoring hoặc một request giả mạo. Việc gắn action có side effect vào GET không những sai ngữ nghĩa HTTP mà còn làm khó CSRF và permission mapping.

### Mẫu tốt hơn

~~~text
GET  /orders/ORD-9                 -> order.read
POST /orders/ORD-9/approve         -> order.approve
DELETE /users/U-7                  -> user.delete
POST /tenants/T-A/members/U-7/roles -> membership.grantRole
~~~

**Không cho rằng đổi GET sang POST là đủ an toàn.** POST vẫn phải xác thực actor, kiểm permission, object, tenant, workflow/SoD, CSRF khi phù hợp và bảo vệ transaction.

### GET download và GET export

Một `GET /reports/export.csv` có thể trả lượng dữ liệu nhạy cảm lớn. Dù là GET, cần action `report.export` (hoặc `report.download`) theo policy, không mặc định dùng `report.read`. Hành động nào được coi là “read” và “export” cần được xác định theo rủi ro dữ liệu.

### Không chứa token/secret trong URL

Query string dễ xuất hiện trong history, log hoặc referrer. Với operation nhạy cảm, không dùng `GET /grant?secret=...` để nhận credential hay kích hoạt action chỉ dựa vào URL.

## 12. PUT, PATCH và mass assignment

**PUT** thường có ngữ nghĩa thay thế representation của resource được chỉ định; **PATCH** áp dụng thay đổi một phần. Nhưng **phạm vi field được sửa luôn do policy server quyết định**.

### Payload tấn công

~~~http
PATCH /api/documents/D-101/content HTTP/1.1
Authorization: Bearer <editor-token>
Content-Type: application/json

{
  "title": "Nội dung hợp lệ",
  "ownerId": "attacker",
  "tenantId": "T-B",
  "status": "approved",
  "accessLevel": "public"
}
~~~

Nếu handler dùng `db.update(id, req.body)`, editor có thể thay ownership, tenant, trạng thái duyệt hoặc quyền truy cập. Đây là **mass assignment** và **function-level bypass** ngay cả khi route PATCH đã được gắn permission `document.updateContent`.

### Kiểm field tại server

~~~ts
type UpdateContentInput = { title: string };

function parseUpdateContentInput(body: unknown): UpdateContentInput {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }
  const obj = body as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length !== 1 || keys[0] !== "title") {
    throw new Error("UNSUPPORTED_FIELDS");
  }
  if (typeof obj.title !== "string" ||
      obj.title.trim().length < 1 ||
      obj.title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  return { title: obj.title.trim() };
}
~~~

Hàm này **chỉ validate payload**, không cấp authorization. Cần cả **quyền method/action** lẫn **field allowlist**. `PUT /documents/:id` cũng không được thay `ownerId` hoặc `tenantId` chỉ vì body “full representation”.

### JSON Patch cần kiểm từng path

Với `Content-Type: application/json-patch+json`:

~~~json
[
  { "op": "replace", "path": "/title", "value": "Được phép" },
  { "op": "replace", "path": "/ownerId", "value": "attacker" }
]
~~~

Policy phải kiểm **mọi operation/path được hỗ trợ**, không chỉ cấu trúc JSON hợp lệ. Có thể reject toàn bộ patch nếu chứa path chưa được phép. Không tin một field `allowedPaths` do client gửi. Các biến thể `merge-patch`, nested object và array index cũng cần schema-specific allowlist.

## 13. DELETE: xóa đúng action, đúng object và trạng thái

DELETE thường được dùng để xóa resource. Một role `editor` có quyền sửa nội dung không tự có `document.delete`.

~~~text
PERMIT document.delete IF
  actor authenticated
  AND membership active đúng tenant
  AND hasPermission(document.delete)
  AND isDirectOwner(actor, document) hoặc grant tương ứng
  AND document.status != approved/locked (theo policy ví dụ)
  AND document.legalHold == false
  AND deleteApprovalVerified nếu được yêu cầu
  AND mandatoryAuditReady
~~~

### Idempotent không có nghĩa khỏi kiểm lại

Hai lần DELETE giống nhau có thể có cùng **intended effect**, nhưng mỗi request vẫn phải được xử lý theo chính sách:

~~~text
T1: Lan có delete permission, xóa D-101.
T2: Admin revoke delete permission của Lan.
T3: Lan gửi lại DELETE D-101.
~~~

Không được coi “đã xóa rồi” là lý do để bỏ authentication/authorization và làm lộ thông tin object; response `204` hay `404` tùy contract và privacy policy. Với soft delete, restore/purge là **action riêng**, có retention/approval khác delete thông thường.

### Xóa file hoặc cascade

Xóa document có thể xóa attachments và phát event. PEP phải bảo vệ **tập side effect liên quan**, không chỉ row chính. Nếu object storage/worker có privilege kỹ thuật lớn, message xóa phải mang provenance và phạm vi tin cậy.

## 14. POST command không cùng quyền với POST create

Một API có thể sử dụng POST cho:

~~~text
POST /documents                     -> document.create
POST /documents/D-101/comments      -> comment.create
POST /documents/D-101/approve       -> document.approve
POST /documents/D-101/share         -> document.share
POST /documents/D-101/transfer      -> document.transferOwnership
POST /documents/D-101/export        -> document.export
POST /documents/D-101/restore       -> document.restore
~~~

**Không có một permission `POST_ALLOWED` nào an toàn để thay mọi action này**. Một người được comment không tự được share, approve, restore hoặc transfer ownership.

### Method + path phải ánh xạ tới action *trước* khi thực thi

~~~text
if POST /documents/:id/approve
  action = document.approve

if POST /documents/:id/transfer
  action = document.transferOwnership

if POST /documents/:id/export
  action = document.export
~~~

**Nếu operation không được nhận diện** thì không có explicit allow; không fallback sang `document.create` hoặc `document.write`.

## 15. TypeScript: một policy chung cho các Web method

Ví dụ dưới đây là **policy minh họa**: actor được xác thực tại server; membership, resource và context được nạp từ PIP/database đáng tin. Các action được tách rõ thay vì để method quyết định tất cả.

### Các kiểu dữ liệu

~~~ts
type DocumentAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.delete";

type Role = "viewer" | "editor" | "approver" | "owner_manager";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  // Quan hệ share đã được resolve ở server/PIP, không lấy từ body.
  sharedReaderIds: readonly string[];
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
  classification: "normal" | "restricted";
  legalHold: boolean;
  version: number;
};

type VerifiedContext = {
  tenantId: string;
  stepUpVerified: boolean;
  explicitDeny: boolean | null;
  mandatoryAuditReady: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly DocumentAction[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"],
  owner_manager: [
    "document.read",
    "document.updateContent",
    "document.delete"
  ]
};
~~~

### Chính sách object/action/tenant, default deny

~~~ts
function decideDocumentAction(input: {
  actor: Actor;
  action: string;
  document: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, document, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (context.explicitDeny === null) {
    return deny("DENY_POLICY_UNVERIFIED");
  }
  if (context.explicitDeny) return deny("EXPLICIT_DENY");

  const supportedActions: readonly string[] = [
    "document.read", "document.updateContent",
    "document.approve", "document.delete"
  ];
  if (!supportedActions.includes(action)) return deny("ACTION_UNKNOWN");
  const canonicalAction = action as DocumentAction;

  const hasFunctionPermission = membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(canonicalAction) === true
  );
  if (!hasFunctionPermission) return deny("FUNCTION_PERMISSION_MISSING");

  if (canonicalAction === "document.read") {
    const objectReadAllowed = document.ownerId === actor.id ||
      document.sharedReaderIds.includes(actor.id);
    if (!objectReadAllowed) return deny("READ_OBJECT_SCOPE_REQUIRED");
    // Policy đơn giản: chỉ direct owner được đọc restricted.
    if (document.classification === "restricted" &&
        (document.ownerId !== actor.id ||
         !context.stepUpVerified)) {
      return deny("RESTRICTED_READ_DENIED");
    }
    return { effect: "Permit", ruleId: "read-document.v1" };
  }

  if (canonicalAction === "document.updateContent") {
    if (document.ownerId !== actor.id) return deny("OWNER_REQUIRED");
    if (document.status !== "draft") return deny("DRAFT_REQUIRED");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (canonicalAction === "document.approve") {
    if (document.status !== "pending") return deny("PENDING_REQUIRED");
    if (document.createdBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditReady) {
      return deny("AUDIT_OBLIGATION_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  if (canonicalAction === "document.delete") {
    if (document.ownerId !== actor.id) return deny("OWNER_REQUIRED");
    if (document.legalHold) return deny("LEGAL_HOLD");
    if (document.status !== "draft") return deny("DELETE_NOT_ALLOWED");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditReady) {
      return deny("AUDIT_OBLIGATION_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "delete-owned-draft.v1" };
  }
  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Định nghĩa quan trọng trong ví dụ:**

- `ROLE_ACTIONS` là role–action catalog **minh họa**, không phải role mặc định toàn hệ thống.
- `actor.id` và membership lấy từ authentication/IAM; **không lấy `userId` hoặc `role` từ request body**.
- `document` phải resolve theo tenant/object thật, không được dựng từ hidden field.
- `explicitDeny` phải được tính theo policy áp dụng; `null` nghĩa là chưa xác minh nên **không Permit**.
- `read` cũng cần quan hệ trực tiếp hoặc `sharedReaderIds` đã được PIP xác minh; sản phẩm có project/folder graph phải xác minh quan hệ và inheritance theo policy. Không lấy mảng share từ payload client.
- `mandatoryAuditReady` mới là điều kiện chính sách; **PEP phải thực hiện nghĩa vụ audit thật**.
- `Permit` tại thời điểm PDP không bỏ qua transaction/check dữ liệu tại commit.

### Vì sao không dùng `actor.role` trực tiếp?

Một người có thể có nhiều role ở nhiều tenant, hoặc role hierarchy và temporary delegation. Role là một thuộc tính của **subject trong scope được xác minh**, không phải một cờ toàn cục gửi từ UI.

## 16. Server-side route mapping: action không do client chọn

Một cách dễ review là khai báo route riêng, mỗi route gắn canonical action:

~~~ts
type RouteOperation = {
  httpMethod: "GET" | "PATCH" | "POST" | "DELETE";
  routeTemplate: string;
  action: DocumentAction;
};

const DOCUMENT_OPERATIONS: readonly RouteOperation[] = [
  {
    httpMethod: "GET",
    routeTemplate: "/documents/:id",
    action: "document.read"
  },
  {
    httpMethod: "PATCH",
    routeTemplate: "/documents/:id/content",
    action: "document.updateContent"
  },
  {
    httpMethod: "POST",
    routeTemplate: "/documents/:id/approve",
    action: "document.approve"
  },
  {
    httpMethod: "DELETE",
    routeTemplate: "/documents/:id",
    action: "document.delete"
  }
];
~~~

**Đây là catalog để minh họa**: framework/router chịu trách nhiệm match route pattern và HTTP method; không lấy `req.path` rồi so chuỗi với `"/documents/:id"` như literal. Handler nhận **action gắn cố định từ route definition**, không dùng `req.body.action` để chọn quyền nhẹ hơn.

### Middleware có thể hỗ trợ nhưng không đủ cho mọi domain policy

~~~ts
// Pseudocode: checkedOperation do route registration tạo tại server.
function requireMethodAuthorization(
  checkedOperation: RouteOperation
) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const actor = await requireAuthenticatedActor(req);
      const tenantId = await resolveVerifiedTenant(req, actor);
      const document = await loadDocumentWithinTenant(
        req.params.id, tenantId
      );
      if (!document) return res.sendStatus(404);

      const membership = await loadTrustedMembership(actor.id, tenantId);
      const context = await buildTrustedContext(
        actor, checkedOperation.action, document
      );

      const decision = decideDocumentAction({
        actor: { id: actor.id, authenticated: true },
        action: checkedOperation.action,
        document,
        membership,
        context
      });

      if (decision.effect !== "Permit") {
        return res.sendStatus(403);
      }

      // Lưu context ở server; không lấy lại từ payload client.
      res.locals.authorizedOperation = {
        actorId: actor.id,
        tenantId,
        action: checkedOperation.action,
        documentId: document.id,
        expectedVersion: document.version,
        policyRule: decision.ruleId
      };
      return next();
    } catch {
      return res.sendStatus(503); // Không fail open.
    }
  };
}
~~~

`Request`, `Response` và `NextFunction` ở đây là kiểu của framework/adapter giả định, **không phải code độc lập chạy ngay**. Việc trả `403` hay `404` phụ thuộc privacy policy, không được lộ object ngoài tenant.

### Gắn đúng route để tránh thiếu check

~~~ts
// Pseudocode kiểu Express. Các handler thực phải có transaction.
router.get(
  "/documents/:id",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[0]),
  readDocumentHandler
);

router.patch(
  "/documents/:id/content",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[1]),
  updateDocumentContentHandler
);

router.post(
  "/documents/:id/approve",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[2]),
  approveDocumentHandler
);

router.delete(
  "/documents/:id",
  requireMethodAuthorization(DOCUMENT_OPERATIONS[3]),
  deleteDocumentHandler
);
~~~

Trong production, tránh sử dụng **chỉ số array dễ lệch** để gắn security: có thể tạo registration helper nhận `{ method, path, action, handler }` và kiểm tự động mọi route có action. Ở đây chỉ số dùng để minh họa cấu trúc.

**Không đặt route admin không có middleware sau một route public catch-all**, hoặc dùng điều kiện kiểu “trừ những route đã liệt kê” rồi cho các route mới auto-Permit. Mọi operation nhạy cảm cần explicit action mapping.

## 17. Đặt authorization ở service method để tránh gọi vòng

Nếu controller có middleware nhưng service có thể được gọi từ nơi khác:

~~~text
HTTP Controller PATCH -> middleware (protected) -> DocumentService.update
GraphQL Mutation -------------------------------> DocumentService.update
Worker Job -------------------------------------> DocumentService.update
Internal RPC -----------------------------------> DocumentService.update
~~~

thì **GraphQL, worker hoặc RPC** có thể bypass kiểm quyền ở HTTP router.

### Hợp đồng service method đề xuất

~~~ts
type TrustedCommandContext = {
  actorId: string;
  tenantId: string;
  authenticated: true;
  // Do server tạo. Không cho client tự chọn permission.
  principalType: "user" | "service";
};

async function updateDocumentContentCommand(input: {
  trustedContext: TrustedCommandContext;
  documentId: string;
  title: string;
  expectedVersion: number;
}) {
  const { trustedContext, documentId } = input;

  // Domain service kiểm lại current authority theo chính sách.
  const facts = await domainPip.loadAuthorizationFacts({
    actorId: trustedContext.actorId,
    tenantId: trustedContext.tenantId,
    documentId
  });
  const decision = decideDocumentAction({
    actor: { id: trustedContext.actorId, authenticated: true },
    action: "document.updateContent",
    document: facts.document,
    membership: facts.membership,
    context: facts.verifiedContext
  });
  if (decision.effect !== "Permit") {
    throw new AccessDeniedError();
  }

  return await repository.updateOwnedDraftConditionally({
    actorId: trustedContext.actorId,
    tenantId: trustedContext.tenantId,
    documentId,
    expectedVersion: input.expectedVersion,
    title: input.title
  });
}
~~~

**Mã giả:** `facts.document` phải tồn tại, đúng tenant, và `title` đã được validate. Service principal có policy riêng; không dùng `authenticated: true` do caller tự đưa nếu method bị expose trực tiếp ra untrusted boundary. Chỉ các adapter đã xác minh danh tính và xây dựng context đáng tin mới được gọi domain command.

### Tránh hai kiểu tổ chức sai

1. **Controller check only:** service có method public tự update theo ID mà worker gọi được không có quyền.
2. **Service check only:** controller load/serialize resource nhạy cảm trước khi gọi service được bảo vệ.

Thiết kế tốt xác định **đường dữ liệu và side effect** tại từng layer, có một chính sách canonical dùng chung và defense-in-depth phù hợp.

## 18. Spring method security: ví dụ trong hệ Java

Trong Spring Security, **method security** có thể áp quy tắc trên method service bằng annotation như `@PreAuthorize` khi đã bật cơ chế tương ứng.

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
    // Bean cấu hình security và authorization domain phù hợp.
}
~~~

Một service:

~~~java
@Service
public class DocumentService {
    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
      "@documentAuthz.canUpdateContent(authentication, #tenantId, #id)"
    )
    @Transactional
    public DocumentDto updateContent(
        String tenantId,
        String id,
        UpdateTitleRequest request
    ) {
        // Repository phải làm conditional UPDATE theo tenant/owner/
        // status/version; không tin owner/role ở request payload.
        return repository.updateTitleConditionally(
            tenantId, id, request.title(), request.expectedVersion()
        );
    }
}
~~~

**Minh họa, không phải mã compile độc lập:** `DocumentRepository`, `DocumentDto`, `UpdateTitleRequest` và bean `documentAuthz` phải được định nghĩa. `documentAuthz.canUpdateContent` cần kiểm authenticated principal, verified tenant, permission action, object owner/status/context. **Không chỉ trả true khi URL chứa PATCH.**

### Method security có những giới hạn quan trọng

- `@PreAuthorize` đánh giá **trước method**. Nếu method có thay đổi quyền/owner giữa check và commit, vẫn cần transaction/version/conditional DML.
- Cơ chế intercept method tùy proxy/aspect và cấu hình; **self-invocation** (method này gọi method khác trong cùng object qua `this`) có thể **không đi qua proxy**, vì vậy không được coi annotation là bảo vệ tuyệt đối mọi đường code.
- Các method không được interceptor quản lý, hoặc gọi repository trực tiếp từ nơi khác, có thể bypass.
- Annotation `@PostAuthorize` sau side effect **không phù hợp làm chốt chặn duy nhất cho command ghi**: kiểm sau khi đã thay đổi có thể quá muộn.
- Tên bean, parameter metadata và security context cần kiểm integration; không phụ thuộc vào biểu thức chưa được resolve như mặc định Allow.
- Method trả list và nested resource vẫn cần item/field-level policy.

**Không có công nghệ annotation nào thay được thiết kế quyền theo chủ thể, action, resource và tenant.** Annotation hữu ích để chuẩn hóa enforcement, nhưng phải kết hợp domain policy và database.

## 19. SQL bảo vệ tại điểm ghi: tenant, role, object và trạng thái

HTTP middleware đã Permit nhưng một DELETE/UPDATE trên database vẫn có thể xảy ra **sau khi resource hoặc quyền thay đổi**. Database nên hỗ trợ điều kiện tương ứng khi action được commit.

### Schema minh họa PostgreSQL

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'pending', 'approved', 'archived')),
    classification TEXT NOT NULL DEFAULT 'normal'
      CHECK (classification IN ('normal', 'restricted')),
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    version BIGINT NOT NULL DEFAULT 1,
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id)
);

CREATE INDEX idx_documents_owner
    ON documents (tenant_id, owner_id, status);
~~~

**Khóa ghép `(tenant_id,id)`** giúp giới hạn document trong tenant. Thiết kế thật có thể dùng ID toàn cục; dù vậy mọi query business vẫn phải có **điều kiện tenant/permission** phù hợp.

### PATCH updateContent với conditional DML

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

Ở đây `:verified_tenant_id` là tenant context đã xác minh, không phải header tự khai; `:authenticated_actor_id` lấy từ authentication; `:validated_title` đã qua schema allowlist. Driver phải dùng **parameterized query** thay vì nối chuỗi SQL.

**Nếu UPDATE trả 0 row, không được báo đã sửa thành công.** Nguyên nhân có thể là permission bị thu hồi, owner khác, status không còn draft, version conflict hoặc resource ngoài tenant. API cần chọn `403`/`404`/`409` theo hợp đồng không lộ thông tin.

### DELETE cũng phải có điều kiện riêng

~~~sql
UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.legal_hold = FALSE
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.delete'
  )
RETURNING d.id, d.deleted_at, d.version;
~~~

Đây là **soft-delete** trong ví dụ. Xóa vĩnh viễn, cascade attachments, legal retention và nghiệp vụ restore/purge cần action/policy khác. Câu lệnh SQL cũng chưa thực hiện step-up/audit obligation hay kiểm mọi permission external; server phải đánh giá đầy đủ trước khi vào transaction.

### Approve là transaction riêng

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = ra.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND ra.status = 'active'
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

**Không dùng UPDATE title với permission `document.updateContent` để đổi `status='approved'`**. Đó là bỏ qua permission riêng của method/command approve. Với approval có workflow hai người và case/hash/version, bổ sung những ràng buộc đó vào transaction hoặc cơ chế tương đương.

## 20. TOCTOU và tính nhất quán giữa route check và method thực thi

**Time-of-check/time-of-use** là khoảng thời gian từ lúc PDP trả Permit đến khi side effect được commit.

~~~text
T1: Lan có role editor, owner D-101, status=draft.
T2: PATCH /documents/D-101/content -> PDP Permit.
T3: Admin thu hồi role editor hoặc đổi owner của D-101.
T4: Handler UPDATE documents WHERE id='D-101'.

=> Rủi ro ghi trái quyền khi điều kiện kiểm trước đã thay đổi.
~~~

### Những cơ chế hỗ trợ

| Cơ chế | Bảo vệ điều gì | Lưu ý |
| --- | --- | --- |
| **Conditional DML** | Owner/tenant/status/version còn khớp | Có thể cần role/approval checks trong cùng transaction |
| **Optimistic locking** | Detect version resource đổi | Không thay object/tenant checks |
| **Row lock/transaction** | Serialize thao tác với bản ghi liên quan | Khóa các auth facts cần thiết theo policy |
| **Permission version** | Detect role/grant bị đổi | Cần PIP/IAM hỗ trợ version đáng tin |
| **Idempotency key** | Retry không tạo side effect lặp | Không phải authorization |
| **Transactional outbox** | Audit/event gắn commit DB | Cần retry, dedupe và bảo đảm giao delivery phù hợp |

Không có một câu SQL nào bảo đảm mọi race nếu role nằm ở IAM ngoài database và resource ở DB riêng. Cần xác định **consistency model, thời điểm hiệu lực thu hồi và điểm tái đánh giá** theo mức rủi ro.

### Method-level annotations không tự giải quyết TOCTOU

`@PreAuthorize` được gọi trước service method. Nếu dữ liệu quyền/owner đổi sau khi annotation chạy, repository vẫn phải ràng buộc điều kiện tại điểm ghi hoặc transaction phải bảo đảm snapshot/locking phù hợp.

### Read cũng có consistency

GET document có thể kiểm owner ở T1 nhưng document đã chuyển tenant ở T2. Đối với dữ liệu nhạy cảm, cần định nghĩa snapshot/freshness và không dùng Permit cached vô hạn; không nhất thiết mọi read đều phải serializable, nhưng **rủi ro phải được chủ động xử lý**.

## 21. CSRF khác method authorization

Một browser có thể tự gửi cookie/session kèm request từ một trang không đáng tin. **Cross-Site Request Forgery (CSRF)** là vấn đề khác với actor thiếu permission.

### Ví dụ

~~~html
<!-- Trang do bên thứ ba kiểm soát; đây là ví dụ mô tả rủi ro. -->
<form method="POST" action="https://app.example.test/documents/D-101/share">
  <input name="recipient" value="attacker">
</form>
~~~

Nếu browser tự gửi session cookie và server thiếu CSRF controls, request có thể được tạo bằng **quyền sẵn có của user** mà user không chủ ý.

### Hai lớp phải cùng tồn tại

- **CSRF protection:** SameSite, anti-CSRF token, Origin/Referer validation phù hợp, method contract và session handling.
- **Method/object authorization:** action `document.share`, role/grant/tenant, target document, recipient, policy.

Chống CSRF không ngăn viewer gọi share trực tiếp khi endpoint thiếu authorization. Ngược lại, actor có quyền share vẫn có thể bị CSRF lợi dụng nếu session-cookie workflow không được bảo vệ.

### Safe method phải thật sự safe

Nếu ứng dụng triển khai `GET /approve`, một link/crawler/prefetch có thể kích hoạt hành động bất kể CSRF token có được thiết kế cho POST hay không. Không dùng GET/HEAD cho command gây side effect nghiệp vụ.

### CORS không phải authorization

CORS chỉ điều tiết một phần hành vi của **browser khi truy cập cross-origin**. CLI hoặc service có thể gửi request dù Origin không được cho phép. Một request DELETE hợp lệ về CORS vẫn cần `document.delete` trên đúng resource.

## 22. Method override, method mapping và path normalization

### Bảng các điểm bất đồng có thể tạo bypass

| Tầng | Xử lý khác nhau | Rủi ro |
| --- | --- | --- |
| Reverse proxy | Rewrite `/v1/documents/:id` sang `/documents/:id` | Rule chỉ có ở một alias |
| Gateway | Chỉ nhìn method thật POST | Downstream dùng override DELETE |
| Framework router | HEAD tự fallback sang GET | HEAD không có policy rõ |
| Router | Trailing slash, case, encoded path | Route được match khác policy |
| API versioning | `/v1` và `/v2` gọi cùng service | v2 thiếu guard |
| Content type | JSON vs form vs multipart vs JSON Patch | Parser khác cho cùng command |
| RPC/GraphQL | Không dùng HTTP verb như domain action | Có route bypass middleware REST |

### Một chính sách normalize nhất quán

~~~text
1. Chỉ chấp nhận method hỗ trợ, reject method lạ.
2. Quy định có/không method override, đồng bộ gateway và app.
3. Decode/normalize path một lần theo routing contract.
4. Match exact method + route -> canonical action.
5. Không fallback permission rộng khi route không được nhận diện.
6. PEP gắn vào operation thực thi và domain service.
7. Integration-test mọi alias, trailing slash, HEAD/OPTIONS,
   method override, content type được hỗ trợ.
~~~

Không nhất thiết mọi hệ thống phải **reject hoàn toàn** encoded path hoặc trailing slash; quan trọng là policy và thực thi **hiểu giống nhau** và không xuất hiện route đặc quyền không có PEP.

### X-HTTP-Method-Override có thể hợp pháp

Một số client legacy không hỗ trợ PUT/PATCH/DELETE và cần tunneling qua POST. Nếu hệ thống chấp nhận cơ chế đó, **authorization cần xét effective business action**. Không nên chặn tùy tiện client hợp lệ mà không có migration, nhưng phải định nghĩa và kiểm thử.

## 23. Trạng thái HTTP: 401, 403, 404, 405 và 409

| Trường hợp | HTTP thường dùng | Hành vi cần giữ |
| --- | --- | --- |
| Chưa xác thực | `401 Unauthorized` | Không thực thi operation; challenge nếu phù hợp |
| Authenticated nhưng thiếu permission | `403 Forbidden` | Không tiết lộ dữ liệu trái quyền |
| Resource không tồn tại/được ẩn theo privacy policy | `404 Not Found` | Không phân biệt ngoài quyền nếu contract yêu cầu |
| HTTP method không được hỗ trợ cho target | `405 Method Not Allowed` | Có thể gửi header `Allow` theo contract HTTP |
| Payload không phù hợp/field bị cấm | `400/422` tùy API | Không ghi field ngoài allowlist |
| Resource version đã thay đổi | `409 Conflict` hoặc `412 Precondition Failed` | Không commit UPDATE stale |
| PDP/PIP/DB đang không thể đánh giá đáng tin | `503` hoặc mã lỗi phù hợp | **Không fail open** |

**405 khác 403:** `405` thường chỉ ra method đó không được hỗ trợ với resource/route, còn `403` có thể chỉ ra một method hợp lệ nhưng subject không có quyền. Tuy nhiên, **thứ tự 404/403/405 và nội dung header có thể tiết lộ resource/route**; cần thiết kế privacy policy nhất quán.

### Header Allow và khả năng rò thông tin

Ví dụ:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE
~~~

Header `Allow` có thể liệt kê các method resource hỗ trợ. Nó **không có nghĩa caller được cấp permission** cho tất cả method. Với endpoint nhạy cảm, phải cân nhắc response của route không tồn tại hoặc resource khác tenant để tránh dùng method discovery làm oracle.

### Không dùng response status làm bằng chứng side effect không xảy ra

Một handler có thể UPDATE rồi phát hiện permission thiếu và trả 403. Test phải kiểm DB, file, event/queue, external API, cache, không chỉ HTTP status.

## 24. GraphQL, gRPC, WebSocket và service call không dùng HTTP verb trực tiếp

GraphQL thường gửi nhiều operation qua một endpoint POST:

~~~graphql
mutation {
  approveDocument(id: "D-101") {
    id
    status
  }
}
~~~

Ở tầng HTTP, đây là POST `/graphql`. **Không được dùng permission “có quyền POST /graphql” làm quyền approve mọi document**. Resolver/domain command phải ánh xạ tới `document.approve` và kiểm SoD/status/tenant.

### Cùng business operation trên nhiều transport

| Transport | Operation | Canonical action |
| --- | --- | --- |
| REST | `POST /documents/:id/approve` | `document.approve` |
| GraphQL | `approveDocument(id)` | `document.approve` |
| gRPC | `DocumentService.Approve` | `document.approve` |
| WebSocket | `{"type":"document.approve"}` message | `document.approve` |
| Worker | `processApprovalJob` | `document.approve` theo job identity/context |

Các transport có thể có authentication/protocol khác nhau, nhưng cùng action phải chịu **cùng domain policy** hoặc một policy chuyên biệt chặt tương đương. Đừng cho WebSocket message bypass vì handshake đã authenticated.

### Nested field resolver

Một root `GET document` hoặc GraphQL `document(id)` có thể Permit nhưng field `riskNote` cần permission riêng. Method authorization theo root không tự cấp quyền đọc mọi field. Response DTO/masking phải enforce ở server.

### WebSocket connection dài hạn

User có thể mở kết nối khi còn role editor, rồi bị revoke. Server cần policy revalidation per command/TTL/subscription khi quyền thay đổi; `authorizedAtConnect=true` không bảo đảm suốt đời socket.

## 25. List, search, bulk và export

Một token/user có `document.read` không có nghĩa API danh sách được lấy mọi document rồi lọc ở client.

~~~sql
-- SAI: client-side filter không bảo vệ dữ liệu.
SELECT * FROM documents;
~~~

Một query ít nhất phải giới hạn tenant:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

**Đây chưa là toàn bộ object-level authorization**: phải bổ sung ACL, ownership, project/folder relationships, restricted classification và explicit deny theo chính sách. Áp filter trước **count, pagination, facets, snippets và autocomplete** để tránh lộ thông tin bị che.

### Bulk action

~~~http
PATCH /api/documents/bulk HTTP/1.1
Content-Type: application/json

{"documentIds":["D-101","D-102","D-B9"],"title":"Đã sửa"}
~~~

Không được Permit cả batch chỉ vì một document hợp lệ. Hai mô hình:

1. **All-or-nothing:** kiểm mọi item, rollback toàn bộ nếu một item trái quyền.
2. **Partial:** mỗi item độc lập được kiểm và chỉ commit item hợp lệ; response không lộ metadata item ngoài quyền.

**Method-level permission và object-level permission cần áp trên từng item** với transaction/freshness phù hợp.

### Export

`GET /documents` là read còn `POST /documents/export` là action export nhạy cảm. Dù phương thức nào, export cần giới hạn:

- Số row và field được phép.
- Tenant/project/object scope.
- Actor/client permission và API scope phù hợp.
- Job TTL và tải file về sau.
- Audit, retention và nguy cơ dữ liệu được copy ra ngoài.

Không cho worker chạy quyền DB rộng rồi bỏ qua các điều kiện ở API.

## 26. File, upload và signed URL cũng phải theo operation

Một endpoint:

~~~text
GET    /documents/D-101/files/F-7       -> attachment.download
POST   /documents/D-101/files           -> attachment.upload
DELETE /documents/D-101/files/F-7       -> attachment.delete
~~~

Đều liên quan `D-101` nhưng permission khác nhau. Người có quyền tải file không được tự upload hoặc xóa file.

### Parent relation phải được xác minh

Với request:

~~~http
DELETE /documents/D-101/files/F-B9 HTTP/1.1
Authorization: Bearer <valid-token>
~~~

Server cần kiểm:

1. `F-B9` thực sự thuộc document `D-101` theo DB, không phải chỉ vì URL chứa ID đó.
2. Document và attachment thuộc tenant đúng.
3. Actor có permission `attachment.delete` và object-level ACL phù hợp.
4. File không thuộc legal hold/retention restriction.
5. Operation phát side effect đúng file; audit actor/resource/tenant/outcome.

Một signed URL đã được cấp cho GET có thể vẫn hiệu lực đến TTL nếu storage không hỗ trợ thu hồi tức thời. Chọn TTL/binding theo rủi ro; **không phát signed URL chỉ vì UI hiển thị nút Download**.

### Upload không đồng nghĩa update document

`POST /documents/:id/files` có thể bị lạm dụng để ghi file cho project ngoài quyền, ghi đè object key hoặc đính kèm file restricted. Server phải cấp tên/key và scope từ nguồn tin cậy, kiểm quyền upload lên đúng parent và giới hạn type/size/quota theo policy.

## 27. Cache, ETag và conditional request

Một response cache theo URL:

~~~text
Key: /documents/D-101
Value: JSON trả cho auditor với field restricted
~~~

nếu được dùng lại cho viewer có thể làm lộ field. Cache phải phân biệt principal/tenant/field scope và các điều kiện quyền cần thiết, hoặc **không cache dữ liệu nhạy cảm** theo cơ chế dùng chung.

### Method-safe không có nghĩa cache-safe

- GET có thể được cache theo HTTP policy; phải xét `Cache-Control`, `Vary`, private/public và nội dung nhạy cảm.
- HEAD có thể tương tác metadata cache/ETag, không bỏ qua authorization.
- `If-None-Match` và response `304 Not Modified` vẫn liên quan quyền truy cập; **không gửi 304 cho actor không còn quyền** nếu việc đó tiết lộ trạng thái/resource.
- PUT/PATCH/DELETE phải tuân theo điều kiện version/precondition nếu dùng optimistic locking.

### ETag, If-Match và race

~~~http
PATCH /documents/D-101/content HTTP/1.1
If-Match: "v17"
Content-Type: application/json

{"title":"Phiên bản mới"}
~~~

Server cần kiểm `document.updateContent` trước và tại điểm ghi phù hợp; `If-Match`/ETag chỉ hỗ trợ **chống ghi đè dữ liệu stale**, không chứng minh permission.

~~~text
If-Match đúng và actor thiếu permission -> Deny.
Permission đúng nhưng If-Match sai -> Conflict/Precondition Failed.
~~~

### Decision cache

Nếu cache `Permit(actor, document.delete, D-101)`, key/invalidation cần phản ánh action, actor, tenant, resource status/owner, role/grant/policy version và context. Không dùng một Permit từ GET để thực thi DELETE.

## 28. Audit: method thực, canonical action và execution outcome

Một event nên ghi cả method và **business action** để phân biệt route:

~~~json
{
  "event": "authorization.web_method",
  "requestId": "req-901",
  "actorId": "user-minh",
  "clientId": "web-editor",
  "httpMethod": "DELETE",
  "effectiveMethod": "DELETE",
  "routeTemplate": "/documents/:id",
  "action": "document.delete",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "policyId": "delete-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "FUNCTION_PERMISSION_MISSING",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Nếu có method override, có thể ghi cả:

~~~json
{
  "transportMethod": "POST",
  "effectiveMethod": "DELETE",
  "overrideSource": "X-HTTP-Method-Override",
  "action": "document.delete"
}
~~~

Điều quan trọng là **action được audit là action thật được thực thi**, không phải method giả lập mà PEP đã kiểm nhầm. Cần quan sát sai lệch giữa gateway method, framework effective method và service command nếu kiến trúc có nhiều tầng.

### Quyết định và kết quả thực thi khác nhau

~~~text
Decision: Permit
DB conditional UPDATE: 0 rows
Execution outcome: Conflict/NotExecuted

Decision: Deny
DB side effect: none
Execution outcome: NotExecuted
~~~

Không ghi `Succeeded` chỉ vì middleware gọi `next()`. Với transaction/outbox, audit nên liên kết đúng bản ghi commit, retry, event delivery và trạng thái thực.

### Quyền xem log cũng cần authorization

Audit log có thể chứa IP, ID user, tenant, resource và nội dung lỗi. Không ghi token/cookie/secret hoặc toàn bộ body nhạy cảm, và không cho mọi admin sửa/xóa log nguồn. Auditor cần case/role/scope riêng, không được mặc nhiên xem mọi tenant.

### Monitoring

- Số request bị từ chối theo method/action/route/policy version.
- Số HEAD/OPTIONS/unknown method hit vào endpoint nhạy cảm.
- Số override attempt và mismatch transport/effective method.
- Số route mới không có canonical action/security metadata.
- Số call service bị chặn dù đã đi qua transport khác.
- Số update trả 0 row nhưng HTTP trả 2xx — mục tiêu **0**.
- Số side effect xảy ra khi thiếu Permit cuối cùng — mục tiêu **0**.

## 29. Unit test TypeScript cho policy và field allowlist

Giả sử nhập `Actor`, `Document`, `Membership`, `VerifiedContext`, `Decision`, `decideDocumentAction` và `parseUpdateContentInput` từ một module đã được cấu hình đầy đủ.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const viewer: Actor = {
  id: "minh", authenticated: true
};
const viewerMembership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const editorMembership: Membership = {
  ...viewerMembership,
  roles: ["editor"]
};
const managerMembership: Membership = {
  ...viewerMembership,
  roles: ["owner_manager"]
};
const document: Document = {
  id: "D-101",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "lan",
  sharedReaderIds: [],
  title: "Example",
  status: "draft",
  classification: "normal",
  legalHold: false,
  version: 3
};
const context: VerifiedContext = {
  tenantId: "T-A",
  stepUpVerified: false,
  explicitDeny: false,
  mandatoryAuditReady: true
};

function effect(input: {
  actor?: Actor;
  action?: string;
  membership?: Membership | null;
  document?: Document;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAction({
    actor: input.actor ?? viewer,
    action: input.action ?? "document.updateContent",
    membership: input.membership === undefined
      ? viewerMembership : input.membership,
    document: input.document ?? document,
    context: input.context ?? context
  }).effect;
}

test("viewer được đọc normal document cùng tenant", () => {
  assert.equal(effect({ action: "document.read" }), "Permit");
});

test("viewer cùng tenant nhưng không owner/ACL thì Deny đọc", () => {
  assert.equal(effect({
    action: "document.read",
    document: { ...document, ownerId: "lan", sharedReaderIds: [] }
  }), "Deny");
  assert.equal(effect({
    action: "document.read",
    document: {
      ...document, ownerId: "lan", sharedReaderIds: ["minh"]
    }
  }), "Permit");
});

test("viewer không được PATCH/updateContent dù biết ID", () => {
  assert.equal(effect(), "Deny");
});

test("editor direct owner chỉ được update khi draft", () => {
  assert.equal(effect({
    membership: editorMembership
  }), "Permit");
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, status: "approved" }
  }), "Deny");
});

test("editor cùng tenant nhưng không owner không được update", () => {
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, ownerId: "another-user" }
  }), "Deny");
});

test("role đúng nhưng tenant khác thì Deny", () => {
  assert.equal(effect({
    membership: editorMembership,
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, tenantId: "T-B" }
  }), "Deny");
});

test("viewer không được DELETE và delete không dùng quyền update", () => {
  assert.equal(effect({ action: "document.delete" }), "Deny");
  assert.equal(effect({
    action: "document.delete",
    membership: editorMembership
  }), "Deny");
});

test("manager có quyền delete nhưng cần step-up và không legal hold", () => {
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership
  }), "Deny");
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership,
    context: { ...context, stepUpVerified: true }
  }), "Permit");
  assert.equal(effect({
    action: "document.delete",
    membership: managerMembership,
    document: { ...document, legalHold: true },
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("approve là action riêng, không dùng editor role", () => {
  const pending: Document = { ...document, status: "pending" };
  assert.equal(effect({
    action: "document.approve",
    membership: editorMembership,
    document: pending
  }), "Deny");
});

test("approver không được tự duyệt document mình tạo", () => {
  const approver: Membership = {
    ...viewerMembership,
    roles: ["approver"]
  };
  const pending: Document = {
    ...document, status: "pending", createdBy: "minh"
  };
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("approver độc lập cần pending, step-up và audit", () => {
  const approver: Membership = {
    ...viewerMembership, roles: ["approver"]
  };
  const pending: Document = {
    ...document, status: "pending", createdBy: "lan"
  };
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Permit");
  assert.equal(effect({
    action: "document.approve",
    membership: approver,
    document: pending,
    context: {
      ...context, stepUpVerified: true, mandatoryAuditReady: false
    }
  }), "Deny");
});

test("role suspended hoặc no membership => không Permit", () => {
  assert.equal(effect({
    membership: { ...editorMembership, status: "suspended" }
  }), "Deny");
  assert.equal(effect({
    membership: null
  }), "Deny");
});

test("deny bắt buộc chưa xác minh thì không Permit", () => {
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, explicitDeny: null }
  }), "Deny");
  assert.equal(effect({
    membership: editorMembership,
    context: { ...context, explicitDeny: true }
  }), "Deny");
});

test("unknown action không fallback sang read/update", () => {
  assert.equal(effect({
    action: "document.transferOwnership",
    membership: managerMembership
  }), "Deny");
  assert.equal(effect({
    action: "toString",
    membership: editorMembership
  }), "Deny");
});

test("payload chỉ có title hợp lệ được chấp nhận", () => {
  assert.deepEqual(
    parseUpdateContentInput({ title: "  Bản mới  " }),
    { title: "Bản mới" }
  );
});

test("mass assignment: chặn ownerId, tenantId, status, ACL", () => {
  for (const key of [
    "ownerId", "tenantId", "status", "accessLevel", "roles"
  ]) {
    assert.throws(() =>
      parseUpdateContentInput({
        title: "Hợp lệ",
        [key]: "attacker"
      })
    );
  }
});
~~~

Unit test xác minh **hàm policy khi đầu vào đã được nạp từ nguồn tin cậy**. Nó không chứng minh method override được xử lý đúng, HTTP router có guard, Spring proxy thực sự intercept, token được xác thực hoặc transaction tránh race. Những phần đó phải được thử ở integration/system level.

## 30. Kiểm thử HTTP method và routing thực tế

### Các test matrix cần có

| Request hoặc tình huống | Kỳ vọng |
| --- | --- |
| Viewer `GET /documents/D-101` có ACL phù hợp | Permit đọc field được cấp |
| Viewer `PATCH /documents/D-101/content` | Deny, không ghi |
| Viewer `DELETE /documents/D-101` | Deny, không soft-delete |
| Viewer `POST /documents/D-101/approve` | Deny, không đổi status |
| Editor owner `PATCH` draft của mình | Permit nếu mọi điều kiện đạt |
| Editor `PATCH` doc người khác trong cùng tenant | Deny (BOLA) |
| Editor `PATCH` doc tenant khác | Deny/404 |
| Editor `PATCH` body có `ownerId/status` | Reject, không mass assignment |
| Approver `POST /approve` document tự tạo | Deny SoD |
| Manager `DELETE` khi legal hold | Deny |
| `HEAD /documents/D-B9` tenant khác | Không lộ ETag/size/existence trái quyền |
| `OPTIONS` preflight xin DELETE | Không chạy DELETE, không tự cấp quyền |
| `POST + X-HTTP-Method-Override: DELETE` | Reject override hoặc enforce DELETE action |
| `POST?_method=DELETE` | Reject override hoặc enforce effective DELETE |
| `GET /documents/:id/approve` nếu không hỗ trợ | Không approve, 405/404 theo contract |
| Route alias `/v1/documents/:id`, trailing slash | Áp cùng action/policy hoặc reject nhất quán |
| Method lạ `TRACE/CONNECT` qua gateway | Không đi vào domain command trái quyền |
| POST qua GraphQL mutation `approveDocument` | Cùng policy `document.approve` |
| gRPC `Approve` khi role thiếu | Deny, không update |
| WebSocket approve khi token role bị revoke | Không commit trái quyền |
| Bulk PATCH có ID không thuộc tenant | Không sửa item trái quyền |
| Token expired/PDP unavailable | Không tiếp tục action |
| Role/owner đổi giữa check và commit | Không commit trái policy freshness |
| HEAD fallback tới GET ở framework | Không bypass read policy |

### Test HTTP trực tiếp, không phụ thuộc UI

Trên môi trường local hoặc test **được phép kiểm thử**:

~~~http
PATCH /api/documents/D-101/content HTTP/1.1
Authorization: Bearer <test-viewer-token>
Content-Type: application/json

{"title":"Thử vượt quyền"}
~~~

Tiếp:

~~~http
POST /api/documents/D-101 HTTP/1.1
Authorization: Bearer <test-viewer-token>
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{"reason":"test"}
~~~

Với request đầu, viewer không có permission update nên Deny. Với request sau, nếu app không cho method override thì không được đi vào DELETE; nếu có hỗ trợ, phải kiểm **document.delete** trước side effect. Test không được dùng hệ thống hay dữ liệu người khác khi chưa được ủy quyền.

### Không chỉ assert HTTP status

~~~text
HTTP:
  Không trả tài liệu/metadata/field ngoài quyền.
  Không có thành công 2xx sai.

Database:
  Title, status, ownerId, tenantId, version đúng điều kiện.
  Không update/delete row khi Deny.

Object storage:
  Không xóa hoặc phát signed URL cho file trái quyền.

Queue/events:
  Không có message/job/email/webhook sai action/tenant.

Cache:
  Không phát lại response quyền cao cho actor quyền thấp.

Audit:
  Ghi đúng transport/effective method, canonical action,
  decision và execution outcome; không ghi token bí mật.
~~~

**Một HTTP 403 trả sau khi đã ghi DB hoặc phát webhook không phải là enforcement đúng.**

## 31. Fault injection và kiểm thử race condition

Method authorization phải giữ nguyên đặc tính **fail closed** khi hệ thống phụ thuộc lỗi.

### Các lỗi nên mô phỏng

1. Authentication service/JWKS/introspection không sẵn sàng.
2. PDP timeout hoặc trả response thiếu effect.
3. PIP không trả membership hoặc owner/resource.
4. Explicit deny chưa được load xong hoặc permission graph lỗi.
5. Policy version mới được deploy nhưng một API instance còn mapping cũ.
6. Gateway kiểm POST, downstream xử lý override DELETE.
7. HEAD fallback đi qua GET handler nhưng thiếu middleware quyền.
8. Route alias/version mới gọi service không đi qua middleware.
9. Audit sink bắt buộc lỗi trước command nhạy cảm.
10. DB update trả 0 row vì optimistic version conflict.
11. WebSocket role được revoke giữa các message.
12. Worker nhận job từ queue chứa tenant/resource scope giả.

**Kỳ vọng chung:** Không có Permit đáng tin thì không thực thi command hoặc trả dữ liệu ngoài quyền. Có thể chọn mã HTTP khác nhau cho Deny và sự cố hệ thống, nhưng không biến exception thành default Allow.

### Race: đổi ownership giữa check và UPDATE

~~~text
1. Lan là editor active, owner D-101, draft, version 7.
2. R1 của Lan PATCH /documents/D-101/content.
3. PDP trả Permit dựa trên owner=Lan.
4. Tạm dừng R1 ngay trước transaction UPDATE.
5. R2 chuyển owner D-101 từ Lan sang Minh và commit.
6. Cho R1 tiếp tục.
7. R1 không được commit trái quyền nếu policy yêu cầu
   owner/current authority tại thời điểm ghi.
8. Kiểm kết quả transaction, outbox và audit outcome.
~~~

Dùng barrier/điểm chờ có kiểm soát trong test, không dựa vào sleep ngẫu nhiên để đoán thứ tự. Nếu policy cho phép snapshot authorization có độ trễ, phải mô tả phạm vi và rủi ro chấp nhận, không coi bất kỳ quyết định cached nào cũng có hiệu lực mãi.

### Race: revoke role ngay trước approve

~~~text
T1: Hà có role approver -> Permit POST /approve.
T2: Role Hà bị revoked trước commit.
T3: Nếu handler chỉ ghi status='approved' WHERE id=...,
    có thể duyệt trái quyền.
~~~

Transaction, versioning hoặc cơ chế ràng buộc permission tại thời điểm commit phải phù hợp với mục tiêu revoke. Chỉ có annotation `@PreAuthorize` trước method chưa giải quyết đầy đủ race này.

### Race: phương thức đúng nhưng side effect khác

Một PATCH content có thể gọi nhầm `approveDocument()` trong service do code refactor. Integration test nên assert không chỉ request được route match mà **field/status/action thật bị thay đổi** đúng contract. Khi business logic thay đổi, permission/action mapping cũng phải được review.

## 32. Bài tập tình huống: ứng dụng tài liệu nhiều tenant

Ứng dụng của module `SECURITY_AUTHORIZATION_FUNDAMENTALS` có:

~~~text
Tenant T-A:
  Minh: viewer
  Lan: editor, owner của D-A1
  Hà: approver
  An: owner_manager, owner của D-A2

Tenant T-B:
  Hoa: editor, owner của D-B1

Documents:
  D-A1 — T-A, owner Lan, creator Lan, draft, normal
  D-A2 — T-A, owner An, creator Minh, pending, normal
  D-A3 — T-A, owner Minh, draft, restricted
  D-B1 — T-B, owner Hoa, draft, normal

Routes:
  GET    /documents/:id
  HEAD   /documents/:id
  PATCH  /documents/:id/content
  POST   /documents/:id/approve
  DELETE /documents/:id
~~~

Policy:

- `document.read` cần role read và direct ownership hoặc shared ACL; restricted cần direct owner + step-up.
- `document.updateContent` cần role editor/manager, direct owner và draft.
- `document.approve` cần role approver, pending, không tự approve, step-up và audit.
- `document.delete` chỉ cho manager là owner, draft, không legal hold, step-up và audit.
- HEAD phải không rò dữ liệu/metadata ngoài scope (có thể dùng cùng policy read).
- OPTIONS preflight không thực thi action.
- Không cho method override, trừ khi được cấu hình theo policy riêng và kiểm effective method.

### Câu hỏi

1. Minh có thể gửi `PATCH /documents/D-A1/content` khi UI ẩn nút Edit không? Vì sao?
2. Lan là editor, owner `D-A1`: có được gọi DELETE chỉ vì PATCH hợp lệ không?
3. Hà có thể duyệt `D-A2` nếu `D-A2` đang pending, Hà không phải creator và đã step-up không?
4. Nếu Hà là creator của một tài liệu khác, việc biết URL `POST /approve` có giúp tự duyệt không?
5. Lan có role editor tại `T-A`, nếu đổi ID sang `D-B1` của tenant `T-B` thì kết quả gì?
6. Một request `HEAD /documents/D-B1` có được trả ETag/Content-Length phân biệt resource tồn tại không?
7. Browser gửi OPTIONS preflight yêu cầu DELETE thành công, có nghĩa user đã được cấp quyền DELETE chưa?
8. Gateway chỉ bảo vệ DELETE; backend cho `POST + X-HTTP-Method-Override: DELETE`. Lỗ hổng nào có thể xảy ra?
9. Nếu `PATCH /content` nhận body `{"title":"X","ownerId":"minh","status":"approved"}`, phải xử lý thế nào?
10. GraphQL mutation `approveDocument(id)` có cần cùng policy như REST POST approve không?
11. Nếu role editor bị revoked sau PEP check nhưng trước UPDATE, hệ thống cần kiểm điều kiện nào?
12. Nếu DB trả 0 row nhưng handler vẫn trả 200, vì sao đó là lỗi kiểm soát thực thi?

### Gợi ý giải

1. **Không.** UI chỉ hỗ trợ UX; Minh thiếu permission update, server PEP phải Deny.
2. **Không.** Permission updateContent không cấp delete; DELETE là action riêng.
3. **Có thể Permit** nếu Hà có role/permission approve đúng tenant/resource, approval/SoD, audit và mọi context bắt buộc đạt.
4. **Không.** Dynamic SoD từ chối self-approval theo actor thực, kể cả đã xác thực và có role approver.
5. **Deny/404**, vì role và membership tenant `T-A` không cấp quyền `T-B`.
6. **Không được lộ metadata ngoài policy.** HEAD cần cùng mức bảo vệ phù hợp với quyền read.
7. **Chưa.** CORS/preflight không quyết định authorization trên actual DELETE.
8. **Method confusion/BFLA:** tầng kiểm quyền nhìn POST nhưng tầng thực thi chạy DELETE; phải disable hoặc normalize/evaluate effective method trước Permit.
9. **Reject payload/unsupported fields**, chỉ cho cập nhật trường title qua action updateContent.
10. **Có.** Mutation phải map tới `document.approve`, không cho bypass qua transport.
11. Kiểm role/membership/owner/status/tenant/version ở điểm ghi theo consistency đã định và không commit trái quyền.
12. Response thành công giả, audit sai và caller tưởng command đã chạy; cần phản ánh Conflict/NotFound/Forbidden theo contract.

### Bài thực hành: sửa một handler không an toàn

Code bị lỗi:

~~~ts
async function insecureDocumentHandler(req: any, res: any) {
  const document = await db.findById(req.params.id);
  if (req.method !== "GET") {
    await db.update(document.id, req.body);
  }
  return res.json(document);
}
~~~

**Yêu cầu sửa:**

1. Tạo method/action catalog cho GET, HEAD, PATCH, POST approve và DELETE.
2. Từ chối method chưa hỗ trợ hoặc method override chưa được policy cho phép.
3. Xác thực actor, resolve tenant và document thật.
4. Nạp membership, ownership/ACL, trạng thái, explicit deny và step-up.
5. Chọn canonical action **theo route server**, gọi PDP.
6. Parse body theo allowlist riêng cho từng method/command.
7. Dùng conditional DML/transaction, audit effect và outcome.
8. Tạo integration tests cho viewer PATCH, editor DELETE, BOLA, cross-tenant, self-approve, HEAD leak, method override và role revoke/TOCTOU.

**Tiêu chí đạt:** Mọi đường request và service method có side effect đều không tạo bất kỳ thay đổi hoặc dữ liệu trái quyền nào khi không có Permit cuối cùng đúng subject–action–resource–context.

## 33. Checklist review method authorization

- [ ] Phân biệt HTTP verb, route/operation và canonical business action.
- [ ] Mỗi operation Web có action/permission được định nghĩa rõ trong catalog.
- [ ] Không dùng quy tắc “mọi GET public” hoặc “mọi POST cho editor”.
- [ ] GET/HEAD không làm side effect nghiệp vụ trái ngữ nghĩa safe method.
- [ ] HEAD được bảo vệ metadata/existence theo chính sách phù hợp, kể cả auto-GET fallback.
- [ ] OPTIONS/CORS preflight không được coi là user authorization hay chạy action.
- [ ] Method override được disable hoặc normalize nhất quán trước khi quyết định và thực thi.
- [ ] Gateway, router, proxy và domain service không bất đồng method/path/action.
- [ ] Method/route mới không mặc định Allow nếu thiếu policy; unknown action bị Deny.
- [ ] PEP tại server bảo vệ toàn bộ route, không chỉ UI/hide button/route guard client.
- [ ] Principal từ auth middleware được xác minh; không tin `userId`/role/permission từ body.
- [ ] Tenant context và owner/ACL/resource status từ PIP/DB có thẩm quyền.
- [ ] Function permission cùng tồn tại với object/tenant/field/ABAC/SoD authorization.
- [ ] POST approve, delete, share, transferOwnership và grantRole có action riêng.
- [ ] PUT/PATCH dùng allowlist field; không spread body vào ORM.
- [ ] JSON Patch/Merge Patch/multipart được validate theo schema và action.
- [ ] Service method hoặc domain command nhạy cảm vẫn kiểm quyền nếu GraphQL/worker/gRPC gọi trực tiếp.
- [ ] Annotation method security được kiểm tra proxy/interceptor/self-invocation và các đường gọi khác.
- [ ] `@PreAuthorize` không thay thế kiểm quyền ở thời điểm transaction/commit.
- [ ] DB query theo tenant/owner/status/version và permission hoặc locking phù hợp.
- [ ] Không dùng ID-only update/delete; không trả thành công khi 0 row affected.
- [ ] Không nhầm safe/idempotent HTTP semantics với permission.
- [ ] CORS, CSRF, TLS, rate limit và token validation không thay domain authorization.
- [ ] GET/list/search/count/facet/pagination giới hạn dữ liệu trước khi trả cho client.
- [ ] Batch/multi-resource kiểm từng item; không dùng một Permit cho cả tập khác scope.
- [ ] Export/file/upload/download/DELETE kiểm parent, tenant, classification và policy riêng.
- [ ] Cache HTTP/decision/ETag không rò quyền hoặc field giữa actor/tenant.
- [ ] Quyền và resource thay đổi được xử lý bằng policy freshness, transaction, version/lock.
- [ ] `Deny`, `NotApplicable`, `Indeterminate` hoặc PDP/PIP lỗi đều không thực thi.
- [ ] Obligation audit/step-up/approval thực sự được enforce, không chỉ là flag UI.
- [ ] Audit ghi transport/effective method, canonical action, actor, tenant, policy và execution outcome.
- [ ] Test HTTP trực tiếp (không qua UI) với GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE, override và alias.
- [ ] Test REST/GraphQL/gRPC/WebSocket/worker và các call path không qua HTTP router.
- [ ] Test BFLA, BOLA/IDOR, cross-tenant, mass assignment, SoD, role revoked, TOCTOU và PDP/PIP failure.
- [ ] Test database, queue, object storage, cache và audit, **không chỉ HTTP status**.

## 34. Ghi nhớ

**Method authorization là kiểm quyền cho hành động thật sự được yêu cầu và thực thi, không chỉ nhìn một URL hay HTTP verb.** GET, HEAD, OPTIONS, POST, PUT, PATCH và DELETE có ngữ nghĩa khác nhau, nhưng mỗi route cần ánh xạ tới **canonical business action**; các action như read, update, approve, delete, share, export và grantRole phải có permission riêng. Một user đã authenticated, một token có scope hợp lệ hoặc một nút đã ẩn ở UI **không chứng minh** quyền đối với mọi method và object. Server phải xét **subject – action – resource – context**, role/RBAC, tenant, ownership/ReBAC, ABAC, field-level, SoD và obligations tại **PEP/PDP/PIP**. Đồng bộ gateway/router/service để tránh method override, HEAD fallback, route alias, GraphQL/worker bypass; chống TOCTOU bằng điều kiện tại transaction và giữ audit đúng execution outcome. Khi không có Permit cuối cùng đáng tin, **deny by default / fail closed** và bảo đảm **không có dữ liệu hoặc side effect nào vượt quyền**.




