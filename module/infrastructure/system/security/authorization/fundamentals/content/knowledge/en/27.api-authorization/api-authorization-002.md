# API scope — Giới hạn phạm vi quyền truy cập API

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **API scope** là một cách biểu diễn **phạm vi quyền được cấp cho một access token hoặc một client**, khác với authentication, role và quyền trên từng object.
2. Phân biệt **scope được yêu cầu**, **scope được cấp thực tế**, **scope nằm trong access token**, **permission của người dùng** và **quyền hiệu lực tại API resource server**.
3. Thiết kế scope theo nguyên tắc **least privilege**, có tên gọi/action rõ ràng, audience và tenant/resource boundary được xác minh; tránh wildcard scope quá rộng.
4. Enforce scope tại **server-side PEP**, kết hợp subject – action – resource – context, RBAC, ABAC, ownership/ReBAC, tenant, field-level và SoD; nhận diện **BFLA, BOLA/IDOR, confused deputy, token replay, scope confusion**.
5. Viết policy TypeScript, handler và SQL tenant-scoped, xây dựng kiểm thử scope thiếu/sai audience/tenant/actor, xử lý expiry, revocation, batch, async worker, audit và TOCTOU.

## 1. API scope là gì?

Một ứng dụng có thể cung cấp nhiều API: đọc tài liệu, sửa nội dung, duyệt tài liệu, xuất báo cáo hay quản lý thành viên. Không phải **mọi access token** được phép gọi **mọi API**.

**API scope** diễn tả tập loại thao tác/phạm vi mà một token được cấp phép yêu cầu. Trong các hệ thống dùng OAuth 2.0, `scope` thường là một hay nhiều chuỗi định danh quyền, ví dụ:

~~~text
documents.read
documents.write
documents.approve
reports.export
~~~

Một access token chỉ có `documents.read` không được tự gọi endpoint `PATCH /documents/:id` vốn yêu cầu `documents.write`. Nếu muốn xét `document.approve`, cần một scope approval riêng theo thiết kế minh họa.

**Nhưng scope chỉ là một phần của authorization.** Token có `documents.read` **không tự chứng minh** actor được đọc document `D-701` thuộc tenant khác, folder khác hoặc có phân loại restricted.

### Ví dụ trong ứng dụng đa tenant

~~~text
Actor: Minh
Client: mobile-app
Tenant membership: editor ở T-A
Access token audience: document-api
Access token scopes: documents.read, documents.write

Document D-A1:
  tenant = T-A
  owner = Minh
  status = draft

Document D-B9:
  tenant = T-B
  owner = Hoa
  status = draft
~~~

Theo policy mẫu:

- Minh **có thể được phép** đọc `D-A1` và cập nhật nội dung nếu mọi điều kiện khác đạt.
- Minh **không được** sửa `D-B9` dù token có `documents.write`: token không cấp membership/ownership ở `T-B`.
- Minh **không được** duyệt `D-A1` chỉ nhờ `documents.write`: approval là action riêng, còn phải kiểm permission, trạng thái và SoD.

Điều này phù hợp với module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: xác định rõ **ai** (subject), **làm gì** (action), **trên tài nguyên nào** (resource), **trong điều kiện nào** (context), rồi server quyết định và thực thi.

## 2. Scope không phải role, permission hay object grant

| Khái niệm | Trả lời câu hỏi | Ví dụ | Không chứng minh được |
| --- | --- | --- | --- |
| **Authentication** | Ai hoặc client nào đang gọi? | Access token hợp lệ của Minh | Minh có thể sửa `D-A1` |
| **API scope** | Token được dùng để yêu cầu loại API/action nào? | `documents.write` | Minh có quyền với mọi document |
| **Role / RBAC** | Actor có nhóm permission nào tại phạm vi được gán? | `editor` tại `T-A` | Token đã được cấp scope write |
| **Object-level** | Có quyền trên đúng đối tượng? | Minh là owner `D-A1` | Được làm mọi action trên `D-A1` |
| **Tenant isolation** | Subject/resource có cùng ranh giới khách hàng hợp lệ? | Membership active `T-A` | Được đọc mọi row ở `T-A` |
| **ABAC/context** | Trạng thái/điều kiện có đạt? | Document `draft` | Được sửa tài liệu đã approved |
| **Field-level** | Được đọc/sửa cột nào? | Đọc `title`, không đọc `bankAccount` | Được serialize toàn bộ ORM entity |
| **Delegation/ACL** | Có grant quan hệ hoặc ủy quyền cụ thể? | Lan đọc `D-A1` theo grant còn hạn | Có thể truyền grant tiếp vô hạn |

Một điều kiện hợp lệ thường là giao của nhiều kiểm soát:

\[
\operatorname{Permit}
=\operatorname{ValidToken}
\land\operatorname{CorrectAudience}
\land\operatorname{HasRequiredScope}
\land\operatorname{RoleAllows}
\land\operatorname{ResourceAllows}
\land\operatorname{TenantAllows}
\land\operatorname{ContextAllows}
\]

**Không được thay các điều kiện bắt buộc bằng OR.** Ví dụ sai:

~~~text
if (tokenHas("documents.write") || userIsOwner || sameTenant) Permit;
~~~

Chỉ cần token có write scope là biểu thức trên cho phép ghi tài liệu của người khác hoặc tenant khác. Scope là **điều kiện cần** trong policy ví dụ, nhưng **không phải điều kiện đủ**.

## 3. Scope được yêu cầu khác scope được cấp

Trong OAuth 2.0, client có thể **đề nghị** scope ở authorization request hoặc token request. Authorization server quyết định scope thực được cấp theo client registration, người dùng, consent, policy và grant type.

~~~text
Client yêu cầu:
  scope = "documents.read documents.write reports.export"

Authorization server cấp:
  scope = "documents.read"

Resource server nhận access token:
  được xét như token chỉ có documents.read.
~~~

**Không dùng tập scope client đã yêu cầu làm quyền thực tế.** Access token được cấp có thể **hẹp hơn** đề nghị; resource server phải lấy scope từ token đã xác minh hoặc introspection của authorization server.

### Ba thời điểm khác nhau

| Thời điểm | Bên kiểm soát | Điều cần bảo vệ |
| --- | --- | --- |
| **Đăng ký/định nghĩa scope** | API owner/PAP và authorization server | Ý nghĩa scope, scope nào có thể cấp cho client nào |
| **Cấp access token** | Authorization server | Người dùng/client, consent, grant type, token audience, scopes thực cấp |
| **Sử dụng token** | Resource server / PEP + PDP | Signature/introspection, issuer/audience, scope, actor/resource/tenant/context |

Từ “scope” trong OAuth **không buộc mọi API phải dùng cùng quy ước tên**. `documents.read` và `documents:read` đều có thể là tên scope do hệ thống định nghĩa. Ý nghĩa và cách ánh xạ action phải được ghi trong contract và permission catalog, không được tự suy chỉ bằng dấu chấm hoặc dấu hai chấm.

### Consent không tự cấp mọi quyền nghiệp vụ

Người dùng bấm “Cho phép ứng dụng đọc tài liệu” có thể chấp thuận client yêu cầu scope, nhưng không vì thế được đọc tài liệu của người khác hoặc tenant khác. Consent là một phần của cấp quyền cho client, **không thay thế** authorization trên tài nguyên đích.

## 4. Scope được mang qua access token ra sao?

### Token chứa scope ở dạng chuỗi

Nhiều hệ thống biểu diễn scope trong một claim chuỗi phân tách bằng khoảng trắng:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-minh",
  "aud": "document-api",
  "exp": 1893456000,
  "client_id": "mobile-app",
  "scope": "documents.read documents.write"
}
~~~

**Đây là payload JSON minh họa, không phải access token thật hoặc bằng chứng đã được ký.** JWT cần được xác minh bằng thư viện chuẩn với issuer, audience, signature, thuật toán, expiry và các điều kiện phù hợp. Không parse JSON từ một bearer string rồi tin các claim.

Một số nhà cung cấp có thể dùng `scp`, claim chứa danh sách hoặc quyền dạng ứng dụng riêng. **Cách ánh xạ tùy nhà cung cấp**: adapter authentication phải chuẩn hóa về tập scope hợp lệ **sau khi xác minh token** và phân biệt nguồn/loại quyền. Không tự gộp mọi claim có tên giống “permissions” thành OAuth scopes.

### Token không bắt buộc là JWT

Access token có thể là **opaque token**, không thể giải nghĩa trong resource server. Khi đó API có thể sử dụng **token introspection** hoặc cơ chế xác thực tin cậy tương đương để xác minh tính active, audience, scope, expiry và các thuộc tính cần thiết.

**Không có quy tắc “mọi access token đều phải giải mã JWT”.** Chiến lược xác minh tùy kiến trúc của authorization server/resource server.

### Access token khác ID token

Trong hệ thống dùng OpenID Connect, **ID token** chủ yếu là bằng chứng thông tin đăng nhập dành cho client và có audience/semantics riêng. **Không dùng ID token thay access token để gọi API** trừ khi có một giao thức được thiết kế rõ cho trường hợp đó. Resource server cần xác minh token đúng loại và audience của chính API.

### Scope không thể “nối thêm” bởi client

Không an toàn:

~~~http
PATCH /documents/D-A1 HTTP/1.1
Authorization: Bearer <read-only-access-token>
X-OAuth-Scopes: documents.write
Content-Type: application/json

{"title":"Thay đổi"}
~~~

Header `X-OAuth-Scopes` do client tự gửi **không thêm quyền vào token**. Server chỉ dùng token/introspection đã được xác minh cùng các policy liên quan.

## 5. Kiểm issuer, audience và token type trước khi xét scope

**Scope có cùng tên nhưng cấp cho API khác không nhất thiết có ý nghĩa tại API hiện tại.**

~~~text
Token A:
  aud = document-api
  scope = documents.write

Token B:
  aud = analytics-api
  scope = documents.write
~~~

Document API phải chấp nhận **Token A** nếu mọi điều kiện khác đạt; **không chấp nhận Token B chỉ vì có chuỗi `documents.write`**. Nếu audience không đúng, token không phải căn cứ quyền ở resource server này.

### Các kiểm tra tối thiểu ở lớp xác thực

- Token do **issuer đáng tin** phát hành; issuer phải được cấu hình cụ thể.
- Chữ ký/JWK/thuật toán được xác minh an toàn khi áp dụng JWT.
- `aud` chứa đúng resource server/API được thiết kế; không dùng nhầm token của service khác.
- Token còn hạn `exp` và đáp ứng `nbf` nếu có.
- Token type và các binding liên quan đúng với endpoint.
- Token không bị vô hiệu hóa theo cơ chế revocation/introspection/freshness của hệ thống.
- Client/token binding được xác minh nếu giải pháp có sender-constrained token.
- Chỉ sau đó **chuẩn hóa và xét scope được cấp thực tế**.

**Scope check không được đứng trước xác minh token** như một “đường tắt” xử lý JSON chưa được chứng thực.

### Audience confusion và replay

Nếu hai API dùng chung JWT key và cùng tin mọi audience, attacker có thể đưa token cấp cho API ít đặc quyền sang API nhạy cảm. Cần xác minh `aud` tại **mỗi resource server**, không coi việc token “đúng chữ ký” là đủ.

Bearer token bị lộ có thể bị dùng lại bởi bên thứ ba trong thời gian còn hiệu lực. TLS, lưu token an toàn, TTL ngắn, revocation và các mô hình sender-constrained (khi cần) hỗ trợ giảm rủi ro; nhưng không thay kiểm resource scope.

## 6. Thiết kế tên scope và ý nghĩa nghiệp vụ

Một catalog scope mẫu:

| Scope | Ý nghĩa chính | Action API tương ứng | Điều không được suy ra |
| --- | --- | --- | --- |
| `documents.read` | Cho phép token yêu cầu đọc tài liệu | `document.read` | Không mở document ngoài tenant/owner/ACL |
| `documents.write` | Cho phép token yêu cầu sửa nội dung thông thường | `document.updateContent` | Không tự cấp approve/delete/transfer |
| `documents.approve` | Cho phép token yêu cầu duyệt | `document.approve` | Không bỏ qua SoD, trạng thái, approval workflow |
| `documents.export` | Cho phép token yêu cầu xuất | `document.export` | Không tự xuất mọi field/tenant |
| `attachments.download` | Cho phép yêu cầu tải file | `attachment.download` | Không bỏ qua parent object và classification |
| `memberships.read` | Cho phép đọc danh sách thành viên đúng scope | `membership.read` | Không đọc mọi tenant |
| `memberships.manage` | Cho phép đề nghị thao tác thành viên | `membership.invite` | Không cấp role nhạy cảm tùy ý |
| `audit.events.read` | Cho phép token yêu cầu đọc audit | `audit.events.read` | Không bỏ qua audit case, field masking |

Những tên scope này là **quy ước minh họa trong bài**; không phải scope chuẩn được mọi authorization server hỗ trợ. Chúng cần được đăng ký, tài liệu hóa và mapping nhất quán.

### Scope quá rộng dễ dẫn đến lỗi gì?

Ví dụ một scope duy nhất `admin` cho mọi API:

~~~text
admin
  -> đọc mọi document?
  -> đổi IAM?
  -> xóa audit?
  -> tạo export?
  -> duyệt mọi expense?
~~~

Một chuỗi rộng với ngữ nghĩa mơ hồ khiến authorization khó review. Nếu client chỉ cần `documents.read`, không nên cấp wildcard `*` hoặc `admin`. Ngay cả khi scope rộng được cấp hợp pháp, domain policy vẫn phải giới hạn tenant, object, action và context.

### Scope đặt theo capability, không chỉ theo URL

Một API có thể dùng:

~~~text
GET  /documents/:id            -> documents.read
GET  /documents/:id/attachments -> attachments.download (hoặc read metadata riêng)
PATCH /documents/:id/content   -> documents.write
POST /documents/:id/approve    -> documents.approve
POST /documents/:id/export     -> documents.export
~~~

**Không suy toàn bộ permission chỉ bằng method GET/POST.** Một GET có thể xuất dữ liệu nhạy cảm; một POST có thể là search chỉ đọc; một PATCH có thể thực thi approve. Scope phải gắn **canonical business action** mà server thực hiện.

## 7. Token scope và RBAC là hai lớp giao nhau

Giả sử:

~~~text
Actor Minh:
  editor tại tenant T-A
  permissions: document.read, document.updateContent

Client web-app:
  access token granted scopes: documents.read

Request:
  PATCH /documents/D-A1/content
~~~

Mặc dù Minh có role editor, token chỉ có `documents.read` nên **Deny** khi cập nhật. Ngược lại:

~~~text
Actor Hoa:
  viewer tại T-A
  permissions: document.read

Client desktop:
  access token scopes: documents.read documents.write

Request:
  PATCH /documents/D-A1/content
~~~

Dù token có write scope, Hoa không có permission update từ role, nên **Deny**.

### Ma trận căn cứ Permit

| Scope của token | Role permission của actor | Quan hệ object/context | Kết quả cập nhật |
| --- | --- | --- | --- |
| `documents.write` | `document.updateContent` | Đúng owner/tenant/draft | Có thể Permit |
| Thiếu write | Có update | Đúng owner/tenant/draft | Deny vì scope |
| Có write | Thiếu update | Đúng owner/tenant/draft | Deny vì role |
| Có write | Có update | Không phải owner | Deny vì object |
| Có write | Có update | Resource khác tenant | Deny vì tenant |
| Có write | Có update | Status approved | Deny vì context |
| Có write | Có update | PDP/PIP lỗi | Không thực thi |

### Vì sao “có scope” chưa phải user consent cho mọi action?

OAuth scope giới hạn **quyền client có thể yêu cầu** theo grant được cấp. Hệ thống authorization vẫn phải quyết định actor có đủ quyền trên resource cụ thể không. Không dùng scope như lối đi tắt để bỏ kiểm membership, SoD hoặc classification.

## 8. Scope với người dùng và service account khác nhau

Một ứng dụng có thể dùng nhiều cách lấy access token. Hai tình huống thường gặp:

### Delegated/user-context access token

~~~text
actor = Minh
client = reporting-web
token scopes = documents.read
resource = D-A1
~~~

API cần xét **scope token, quyền của Minh, tenant, resource** và context. Với OAuth authorization code, client nhận token được cấp trong ngữ cảnh user và chính sách consent/authorization server.

### Application/client-credentials access token

~~~text
actor/service principal = nightly-indexer
client = indexing-worker
token scopes/permissions = documents.index
resource = document D-A1
~~~

Trong client credentials, có thể **không có end-user**. Quyền phải gắn với **client/service principal và service authorization policy**. Không tự đặt `userId=admin` để biến app-only token thành quyền user.

Một số nhà cung cấp phân biệt **delegated scopes** với **application permissions/app roles** bằng claim hoặc grant type khác nhau. Resource server phải xác định loại token/claim theo hợp đồng issuer. **Không lấy claim scope của app-only token rồi suy ra nó có role user nào đó**.

### Bảng so sánh

| Tiêu chí | User-delegated token | App-only/service token |
| --- | --- | --- |
| Danh tính quan trọng | User + client + effective subject | Service/client principal |
| Scope/permission | Grant cho client trong context user | Grant cho workload/service theo policy |
| Object authorization | Thường theo user role/owner/relation | Theo resource scope của service và task |
| Tenant | Tenant membership/context của user | Tenant/service grant cụ thể, không wildcard |
| SoD/impersonation | Actor thực và effective subject | Không giả làm user nếu không có delegation |
| Audit | User, client, token/grant provenance | Service principal, job/actor nguồn nếu acting-on-behalf |

**Scope cùng tên nhưng grant type khác nhau có thể mang ý nghĩa khác nhau**. Bảo đảm authorization service phân biệt principal type và action semantics để tránh confused deputy.

## 9. Tenant, object và field: ba lớp scope cần rõ

Chữ “scope” có thể dùng cho nhiều khái niệm:

1. **OAuth API scope:** `documents.read` — loại API/action token được dùng.
2. **Tenant scope:** `T-A` — tổ chức/khách hàng mà principal được phép làm việc.
3. **Resource/field scope:** `D-A1`, `title` — đúng object và dữ liệu được phép đọc.

Chúng không tự thay thế nhau.

~~~text
Access token: documents.read
Membership:  Minh là viewer active tại T-A
Resource:    D-B9, thuộc T-B

Token scope đúng cho read, nhưng tenant sai -> Deny.
~~~

~~~text
Access token: documents.read
Membership:  Minh là viewer active tại T-A
Resource:    D-A1, thuộc T-A, classification restricted
Field:       bankAccount

Token scope đúng, tenant đúng, nhưng field chưa được cấp -> Deny field.
~~~

### Scope trong JWT không tự xác định tenant resource

Một claim `tenantId=T-A` có thể biểu thị ngữ cảnh token được phát. Server phải xác minh **resource.tenantId** từ database/PIP và membership/đối tượng tương ứng. Với user có nhiều tenant, client chuyển tenant phải qua cơ chế verified tenant context, không tự sửa header rồi gọi API khác.

### Scope toàn cục cũng không tự cho quyền tenant toàn cục

Nếu có scope `documents.read.all`, phải mô tả rõ “all” là toàn bộ object **trong tenant được cấp**, tập project được cấp hay platform. Tên “all” không có ngữ nghĩa bắt buộc trong mọi hệ thống; policy vẫn phải enforce giới hạn chính xác.

## 10. Threat model: scope có thể bị dùng sai thế nào?

| Sai lầm | Kịch bản | Hậu quả |
| --- | --- | --- |
| Tin `scope` từ request body/header | Client gửi `documents.write` giả | Privilege escalation |
| Bỏ xác minh audience | Token analytics-api gọi document-api | Token confusion/lateral movement |
| Dùng ID token thay access token | API chỉ decode token rồi xem `sub` | Sai token type/binding |
| Chỉ kiểm role, bỏ scope | Viewer app token gọi endpoint viết qua user editor | Vượt giới hạn cấp cho client |
| Chỉ kiểm scope, bỏ role/object | `documents.read` đọc mọi document ID | BOLA/IDOR |
| Scope wildcard quá rộng | Một integration bị chiếm và gọi mọi action | Blast radius lớn |
| Scope theo method, không theo command | `POST /approve` bị xem là write thông thường | BFLA/workflow bypass |
| Scope theo string prefix | `documents.read.anything` bị coi là `documents.read` | False Permit |
| Gộp scope của nhiều token | Scope read từ token A + write từ token B | Gộp quyền trái thiết kế |
| Gộp scope của nhiều tenant | Client được write ở T-A dùng sang T-B | Cross-tenant access |
| Không phân biệt user/app token | Service token thành quyền user | Confused deputy |
| Không xét revoke/expiry | Token cũ còn được dùng | Stale authorization |
| Trả ORM entity raw | Scope read lộ secret fields | Excessive data exposure |
| Bỏ kiểm scope ở worker | Export chạy app DB superuser | Bypass qua async |

### Scope string phải so khớp chính xác

Không an toàn:

~~~ts
if (rawScopes.includes("documents.write")) {
  // rawScopes có thể là chuỗi "documents.writeAll"
}
~~~

Đúng hơn, **sau khi token đã được xác minh**, normalize theo định dạng mà issuer hỗ trợ và dùng tập scope có token boundary:

~~~ts
const granted = new Set(["documents.read", "documents.write"]);
const permitted = granted.has("documents.write"); // exact match
~~~

Một token có `documents.write.all` **không tự bao hàm** `documents.write`. Nếu hệ thống muốn hierarchy/wildcard, phải định nghĩa quy tắc và test rõ, không dùng prefix/substring tùy tiện.

## 11. Mapping endpoint thành action và required scope

Thiết kế API nên có **catalog nhất quán**:

| Endpoint/operation | Canonical action | Required scope | Bổ sung domain policy |
| --- | --- | --- | --- |
| `GET /documents/:id` | `document.read` | `documents.read` | Tenant/owner/ACL/field |
| `PATCH /documents/:id/content` | `document.updateContent` | `documents.write` | Editor/owner/draft/allowlist |
| `POST /documents/:id/approve` | `document.approve` | `documents.approve` | Approver/status/SoD/step-up |
| `POST /documents/:id/export` | `document.export` | `documents.export` | Dataset/field/rate/retention |
| `GET /documents/:id/files/:fileId` | `attachment.download` | `attachments.download` | Parent/tenant/classification |
| `GET /tenants/:id/members` | `membership.read` | `memberships.read` | Member list scope/field |
| `POST /tenants/:id/invites` | `membership.invite` | `memberships.manage` | Grantable role, SoD, tenant |
| `GET /audit/events` | `audit.events.read` | `audit.events.read` | Audit case, tenant, field |

### Khi một endpoint hỗ trợ nhiều action

Nếu `POST /documents/:id/actions` nhận `{"action":"approve"}`, server phải:

1. Parse và validate enum action ở server.
2. Ánh xạ tới **canonical action** `document.approve` (không tin scope do body tự ghi).
3. Kiểm `documents.approve` và domain policy.
4. Không fallback sang `documents.write` khi action không nhận diện được.

**Nên ưu tiên endpoint/command rõ nghĩa** cho hành động nhạy cảm. Càng nhiều hành vi gộp chung một route, nguy cơ scope mapping sai càng lớn.

### Multi-scope policy: AND hay OR?

Một operation có thể yêu cầu hai scope:

~~~text
report.downloadSensitive:
  required ALL = { reports.export, sensitive.read }
~~~

Operation khác có thể chấp nhận một trong hai cơ chế:

~~~text
document.read:
  required ANY = { documents.read, documents.read.restricted }
  + field/context policy riêng
~~~

**Không tự mặc định “có một scope bất kỳ là đủ”.** Trong catalog phải chỉ rõ `ALL` / `ANY`, ngữ nghĩa, fallback và test; chỉ chấp nhận scope đã được issuer cấp đúng audience.

## 12. Sơ đồ luồng cấp token và kiểm API scope

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client App
    participant AS as Authorization Server
    participant RS as Document API / PEP
    participant PIP as Membership/Resource PIP
    participant PDP as Policy Decision Point
    U->>C: Muốn đọc tài liệu D-A1
    C->>AS: Authorization request: documents.read
    AS->>AS: Authenticate/consent/client policy
    AS-->>C: Access token đã cấp scopes thực
    C->>RS: GET /documents/D-A1 + access token
    RS->>RS: Verify token type, issuer, audience, expiry
    RS->>RS: Check required scope documents.read
    RS->>PIP: Resolve actor, tenant, document, role/ACL
    PIP-->>RS: Trusted attributes
    RS->>PDP: Actor + action + resource + context
    PDP-->>RS: Permit/Deny/Indeterminate
    alt Final Permit và obligations đạt
        RS-->>C: Authorized document DTO
    else Không có Permit
        RS-->>C: Không tiết lộ dữ liệu
    end
~~~

Sơ đồ là **mô hình khái niệm**: authorization server có nhiều giao thức/grant khác nhau; không phải mọi resource request đều chạy consent hoặc gọi AS trực tiếp. Với opaque token, introspection có thể bổ sung bước truy vấn AS; với JWT, xác minh có thể dùng khóa công khai được cache.

### Điểm quyết định phải ở server

Không cho client gửi:

~~~json
{
  "tokenScopes": ["documents.write"],
  "canUpdate": true
}
~~~

để thay scope được cấp. UI có thể hiển thị capabilities sau khi nhận dữ liệu từ server, nhưng khi thực sự gọi API, resource server **tự xác minh access token và đánh giá request hiện tại**.

## 13. PEP, PDP, PIP, PAP trong scope authorization

| Thành phần | Vai trò |
| --- | --- |
| **PAP** | Định nghĩa scope catalog, action mapping, chính sách cấp token/client registration |
| **Authorization Server** | Xác thực/ủy quyền và cấp access token với scopes được phép |
| **API PEP** | Kiểm token, required scope, điều kiện Permit và thực thi/không thực thi |
| **PDP** | Đánh giá RBAC/ABAC/ReBAC/ownership/SoD/tenant/context cho action/resource |
| **PIP** | Cung cấp membership, role, resource owner, tenant, grants, workflow status |
| **Business service** | Thực hiện command sau Permit, bảo vệ transaction/TOCTOU |
| **Audit service** | Lưu actor, client, action, scope, resource, quyết định và execution outcome |

### Vì sao scope check ở gateway chưa đủ?

Gateway có thể thấy `PATCH /documents/D-A1` và kiểm `documents.write`. Nó có thể **không biết**:

- Document thuộc tenant nào.
- Actor có còn owner hoặc role editor không.
- Status đã approved hay chưa.
- Step-up/SoD có đạt không.

Vì vậy, scope check có thể là **lớp coarse-grained** ở gateway, còn domain service cần **fine-grained authorization**. Nếu worker/gRPC gọi service trực tiếp, không được bỏ qua domain policy vì giả định “đã qua gateway”.

## 14. Khi token scope là danh sách — normalize an toàn

Một access token có thể biểu diễn scope dưới dạng chuỗi. Hàm dưới đây chỉ xử lý **giá trị đã được xác minh từ token hoặc introspection**, không xử lý chuỗi tự khai từ client.

~~~ts
type ApiScope =
  | "documents.read"
  | "documents.write"
  | "documents.approve"
  | "documents.export"
  | "attachments.download";

const ALLOWED_SCOPES: ReadonlySet<string> = new Set<ApiScope>([
  "documents.read",
  "documents.write",
  "documents.approve",
  "documents.export",
  "attachments.download"
]);

function parseVerifiedScopeClaim(
  rawClaim: unknown
): ReadonlySet<ApiScope> | null {
  // Ứng dụng minh họa sử dụng chuỗi theo contract issuer.
  // Sai định dạng => null, không fallback sang read/write.
  if (typeof rawClaim !== "string") return null;
  if (rawClaim.length > 2048) return null;
  if (rawClaim.trim() === "") return new Set<ApiScope>();

  const parts = rawClaim.trim().split(/\s+/u);
  if (parts.length > 64) return null;

  const normalized = new Set<ApiScope>();
  for (const part of parts) {
    // Scope không thuộc catalog của API thì bỏ qua; KHÔNG
    // tự ánh xạ một scope lạ thành scope nhạy cảm.
    if (ALLOWED_SCOPES.has(part)) {
      normalized.add(part as ApiScope);
    }
  }
  return normalized;
}
~~~

Lược đồ này dùng **allowlist** và exact matching. Trong production, tùy issuer có thể dùng `scope` hoặc `scp` với định dạng khác; phải có adapter **cho từng issuer đáng tin**, không tự ép mọi kiểu dữ liệu về chuỗi rồi coi có quyền.

**Scope lạ** bị bỏ qua nghĩa là không cấp Permit cho scope lạ, nhưng có thể là lỗi cấu hình nên cần telemetry/alert. **Không biến scope không biết thành wildcard.**

### Quyền nhiều token không được tự gộp

Nếu request gửi token A có `documents.read` và token B có `documents.write`, API phải xử lý token/credential được chọn theo giao thức, không tự hợp nhất tập scope của hai token để tạo authority lớn hơn. Chỉ nên có token exchange/aggregation khi có **giao thức và policy ủy quyền tường minh**.

## 15. TypeScript: đánh giá scope **và** quyền object/tenant

Ví dụ domain có bốn action:

- `document.read` yêu cầu `documents.read`.
- `document.updateContent` yêu cầu `documents.write`.
- `document.approve` yêu cầu `documents.approve`.
- `document.export` yêu cầu `documents.export`.

Token **được xác minh** là user-delegated token dành cho `document-api`. Ví dụ về application/service token sẽ có policy khác ở mục sau; không tự coi service principal là user.

### Các kiểu dữ liệu và mapping

~~~ts
type DocumentAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.export";

type Role = "viewer" | "editor" | "approver" | "exporter";

// Chỉ Auth middleware đã xác minh token mới tạo kiểu này.
type VerifiedUserPrincipal = {
  kind: "user";
  subjectId: string;
  clientId: string;
  issuer: string;
  audience: string;
  expiresAtMs: number;
  notBeforeMs: number;
  grantedScopes: ReadonlySet<ApiScope>;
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
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
};

type VerifiedContext = {
  tenantId: string;
  nowMs: number;
  stepUpVerified: boolean;
  auditObligationReady: boolean;
  exportCaseValid: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const REQUIRED_SCOPE: Readonly<Record<DocumentAction, ApiScope>> = {
  "document.read": "documents.read",
  "document.updateContent": "documents.write",
  "document.approve": "documents.approve",
  "document.export": "documents.export"
};

const ROLE_PERMISSIONS:
  Readonly<Record<Role, readonly DocumentAction[]>> = {
    viewer: ["document.read"],
    editor: ["document.read", "document.updateContent"],
    approver: ["document.read", "document.approve"],
    exporter: ["document.read", "document.export"]
  };
~~~

### Hàm policy deny-by-default

~~~ts
function decideDocumentAction(input: {
  principal: VerifiedUserPrincipal;
  action: string;
  document: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { principal, action, document, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  // Defense in depth: middleware PHẢI xác minh chữ ký,
  // type, issuer, audience, thời hạn trước khi tạo principal.
  if (principal.kind !== "user" ||
      principal.issuer !== "https://identity.example.test/" ||
      principal.audience !== "document-api" ||
      !Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(principal.expiresAtMs) ||
      !Number.isSafeInteger(principal.notBeforeMs) ||
      context.nowMs < principal.notBeforeMs ||
      context.nowMs >= principal.expiresAtMs) {
    return deny("INVALID_TOKEN_CONTEXT");
  }

  if (!Object.prototype.hasOwnProperty.call(REQUIRED_SCOPE, action)) {
    return deny("ACTION_NOT_SUPPORTED");
  }
  const canonicalAction = action as DocumentAction;
  const requiredScope = REQUIRED_SCOPE[canonicalAction];
  if (!principal.grantedScopes.has(requiredScope)) {
    return deny("INSUFFICIENT_TOKEN_SCOPE");
  }

  if (context.tenantId !== document.tenantId ||
      !membership ||
      membership.userId !== principal.subjectId ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active") {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  const roleAllows = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(canonicalAction) === true
  );
  if (!roleAllows) return deny("MISSING_ROLE_PERMISSION");

  if (canonicalAction === "document.read") {
    if (document.classification === "restricted" &&
        (document.ownerId !== principal.subjectId ||
         !context.stepUpVerified)) {
      return deny("RESTRICTED_DOCUMENT_READ_DENIED");
    }
    return { effect: "Permit", ruleId: "document-read.v1" };
  }

  if (canonicalAction === "document.updateContent") {
    if (document.ownerId !== principal.subjectId) {
      return deny("NOT_DOCUMENT_OWNER");
    }
    if (document.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (canonicalAction === "document.approve") {
    if (document.status !== "pending") return deny("NOT_PENDING");
    if (document.createdBy === principal.subjectId) {
      return deny("SELF_APPROVAL");
    }
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.auditObligationReady) {
      return deny("MANDATORY_AUDIT_NOT_READY");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  if (canonicalAction === "document.export") {
    if (!context.exportCaseValid) return deny("EXPORT_CASE_REQUIRED");
    if (!context.auditObligationReady) {
      return deny("MANDATORY_AUDIT_NOT_READY");
    }
    if (document.classification !== "normal") {
      return deny("RESTRICTED_EXPORT_NOT_ALLOWED");
    }
    return { effect: "Permit", ruleId: "export-scoped.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Giải thích các lớp kiểm soát:**

1. `issuer`, `audience`, `exp` là **rào chắn token** sau khi auth middleware đã xác minh cryptography. Hàm này không được gọi với principal tự dựng từ body.
2. `REQUIRED_SCOPE` ánh xạ action → scope từ catalog server, không dựa vào `scopeName` tùy ý do client gửi.
3. `membership.roles` là quyền hiệu lực **theo tenant của document**, nạp từ nguồn tin cậy.
4. `ownerId`, `createdBy`, `status` và `classification` đến từ document thật.
5. `stepUpVerified`, `exportCaseValid` và `auditObligationReady` đến từ service đáng tin, không từ client toggle.
6. **Permit chỉ áp dụng cho đúng action/document/context này**, không phải một quyền ghi bất kỳ.

### Phân biệt “scope đủ” với “decision đủ”

~~~text
Token Minh: documents.write
Membership Minh: editor tại T-A
Document D-A1: tenant T-A, owner Hoa, draft

Token scope: PASS
Role:        PASS
Tenant:      PASS
Object:      FAIL — Minh không phải owner

=> Deny.
~~~

Ví dụ policy này chỉ minh họa ownership đơn giản. Trong hệ thống có project editor/ACL hoặc ReBAC, điều kiện object có thể mở rộng, nhưng **phải giữ tất cả ràng buộc tenant, token scope, role/action và context**.

## 16. User-delegated token và application token không nên dùng chung policy mù quáng

Ở mục 15, `VerifiedUserPrincipal.kind` luôn là `"user"`: token app-only phải bị **authentication middleware phân loại và chặn** khỏi route chỉ dành cho người dùng.

### Một policy riêng cho service read

~~~ts
type VerifiedServicePrincipal = {
  kind: "service";
  serviceId: string;
  clientId: string;
  issuer: string;
  audience: string;
  expiresAtMs: number;
  grantedServicePermissions: ReadonlySet<string>;
};

type ServiceResourceGrant = {
  serviceId: string;
  tenantId: string;
  resourceIds: ReadonlySet<string>;
  status: "active" | "revoked";
};

function decideServiceDocumentRead(input: {
  principal: VerifiedServicePrincipal;
  document: Document;
  serviceGrant: ServiceResourceGrant | null;
  nowMs: number;
}): Decision {
  const { principal, document, serviceGrant, nowMs } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (principal.kind !== "service" ||
      principal.issuer !== "https://identity.example.test/" ||
      principal.audience !== "document-api" ||
      !Number.isSafeInteger(principal.expiresAtMs) ||
      !Number.isSafeInteger(nowMs) ||
      nowMs >= principal.expiresAtMs) {
    return deny("INVALID_SERVICE_TOKEN");
  }
  if (!principal.grantedServicePermissions.has("documents.read")) {
    return deny("SERVICE_PERMISSION_MISSING");
  }
  if (!serviceGrant ||
      serviceGrant.status !== "active" ||
      serviceGrant.serviceId !== principal.serviceId ||
      serviceGrant.tenantId !== document.tenantId ||
      !serviceGrant.resourceIds.has(document.id)) {
    return deny("SERVICE_RESOURCE_SCOPE_MISMATCH");
  }
  if (document.classification !== "normal") {
    return deny("RESTRICTED_SERVICE_READ_DENIED");
  }
  return { effect: "Permit", ruleId: "service-scoped-read.v1" };
}
~~~

**Mã chỉ là ví dụ:** `grantedServicePermissions` phải được chuẩn hóa theo claim/authorization server dành cho application token; không nhất thiết là OAuth `scope` theo đúng cùng dạng user token. Service grant phải có provenance, tenant, resource, status/expiry/purpose theo policy, và **không được nạp từ body request**.

### Nếu service hành động thay mặt user

Trường hợp worker gọi API để xuất tài liệu cho Lan:

~~~text
Service principal: reporting-worker
Effective user:    Lan
User request:      export D-A1
Service credential: cho phép worker chạy workflow export
~~~

Resource server cần bảo vệ cả **authority kỹ thuật của service** lẫn **authority nghiệp vụ của Lan**, theo giao thức delegation/on-behalf-of đáng tin. Không gán `subjectId=admin` hoặc coi scope service rộng là đủ để xuất mọi document. Audit cần lưu **actor thực / service principal / effective subject / client / tenant / action**.

## 17. PEP tại server: kiểm access token và scope rồi mới gọi domain policy

Ví dụ handler `PATCH /documents/:id/content`:

~~~ts
async function patchDocumentContent(
  request: Request,
  documentId: string
) {
  // requireVerifiedUserAccessToken phải kiểm token signature/
  // introspection, issuer, audience, type, expiry và revocation.
  const principal: VerifiedUserPrincipal =
    await requireVerifiedUserAccessToken(request, "document-api");
  const tenantId = await resolveVerifiedTenantContext({
    principal, request
  });

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentInTenant(documentId, tenantId);
    if (!doc) return notFound();
    membership = await pip.loadUserMembership({
      userId: principal.subjectId,
      tenantId
    });
  } catch {
    // Không có dữ liệu đáng tin thì không thực thi action.
    return serviceUnavailable();
  }

  const decision = decideDocumentAction({
    principal,
    action: "document.updateContent", // Canonical action tại server.
    document: doc,
    membership,
    context: {
      tenantId,
      nowMs: Date.now(),
      stepUpVerified: false,
      auditObligationReady: true,
      exportCaseValid: false
    }
  });
  if (decision.effect !== "Permit") {
    await auditDeniedAttemptBestEffort({
      actorId: principal.subjectId,
      clientId: principal.clientId,
      documentId,
      tenantId,
      reasonCode: decision.reasonCode
    });
    return forbiddenOrNotFound();
  }

  // Chỉ cho sửa field nội dung được định nghĩa cho command này.
  const body = await request.json();
  const patch = validateDocumentContentPatch(body);

  return await db.transaction(async tx => {
    const updated = await tx.updateOwnedDraftConditionally({
      documentId: doc.id,
      tenantId,
      actorId: principal.subjectId,
      expectedVersion: doc.version,
      title: patch.title
    });
    if (!updated) return conflictOrNotFound();

    await tx.appendMandatoryAuditOutbox({
      actorId: principal.subjectId,
      clientId: principal.clientId,
      action: "document.updateContent",
      requiredScope: "documents.write",
      documentId: doc.id,
      tenantId,
      decision: "Permit",
      executionOutcome: "Succeeded"
    });
    return ok(toAuthorizedDocumentView(updated));
  });
}
~~~

Đây là **pseudocode TypeScript**, các API `auth`, `db`, `pip`, `audit`, `response` là abstraction minh họa, không phải SDK được cài sẵn.

### Điều gì quan trọng nhất?

- Middleware không được chỉ `decode` JWT; phải **verify** token theo hợp đồng issuer/resource.
- `requireVerifiedUserAccessToken` không được chấp nhận application token như user token.
- `tenantId` là context đã được kiểm membership, và `db.findDocumentInTenant` phải thật sự lọc tenant.
- `membership` đến từ IAM/PIP và có version/freshness phù hợp.
- `validateDocumentContentPatch` dùng **server-side allowlist**, không spread raw JSON vào ORM.
- `updateOwnedDraftConditionally` phải kiểm owner, tenant, status, version, permission còn hiệu lực theo consistency đã chọn.
- Nếu audit là nghĩa vụ bắt buộc, cần đảm bảo durable audit/outbox theo thiết kế; `auditObligationReady=true` **không tự chứng minh** đã ghi audit.
- Khi transaction rollback, không ghi execution outcome `Succeeded`.

### Handler không được nhận `requiredScope` tùy ý từ client

Không an toàn:

~~~ts
const requiredScope = req.body.requiredScope ?? "documents.read";
if (principal.grantedScopes.has(requiredScope)) {
  await db.updateDocument(req.params.id, req.body);
}
~~~

Một attacker có thể đặt `requiredScope="documents.read"` rồi chạy update. **Canonical action và required scope phải đến từ route/domain command trên server**.

## 18. SQL: scope ở API, quyền object ở dữ liệu

Token scope được xác minh ở API PEP; database có thể thêm lớp phòng vệ về **tenant, owner, role, trạng thái, version**. Hai lớp không thay nhau.

### Schema PostgreSQL minh họa

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE documents (
    id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'pending', 'approved')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal', 'restricted')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);
~~~

`(tenant_id,id)` là khóa ghép để ID có thể chỉ duy nhất **bên trong một tenant**. Một query chỉ dùng `WHERE id=?` có thể đọc nhầm hoặc cập nhật nhiều row của các tenant khác.

### Conditional UPDATE nội dung

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_user_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_user_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

**Điều kiện access-token scope `documents.write` không nằm trong SQL** vì đã được PEP kiểm từ token đáng tin. SQL **không thể tự biết token claim thực** nếu ứng dụng chỉ truyền principal ID; do đó DB-side guard **không thay thế** scope check ở API.

### Những giới hạn còn lại

- SQL chưa xét project relationship, object share, step-up hoặc policy external.
- Role permission mapping có thể thay đổi đồng thời; isolation/locking/version cần thiết kế rõ.
- Nếu UPDATE trả **0 row**, không báo đã cập nhật thành công.
- Không cập nhật `tenantId`, `ownerId` hay `status` qua endpoint content; các action đó cần policy riêng.
- Query parameter phải bind qua driver, không nối chuỗi SQL từ request.
- Audit/outbox cần nhất quán với transaction và execution outcome.

## 19. Scope và TOCTOU: token hợp lệ lúc kiểm chưa chắc đủ ở commit

**Time-of-check/time-of-use** xảy ra khi quyền hoặc resource đổi sau thời điểm đánh giá.

~~~text
T1: Token Minh có documents.write, còn hạn.
T2: Role editor của Minh active ở T-A -> PDP Permit update D-A1.
T3: Admin thu hồi role editor hoặc document chuyển owner.
T4: Handler UPDATE chỉ theo id vì đã được Permit tại T2.

=> Có thể commit trái quyền nếu không bảo vệ điểm ghi.
~~~

### Các yếu tố có thể thay đổi

| Yếu tố | Cách kiểm soát phù hợp |
| --- | --- |
| Token hết hạn/revoked | Middleware verify/introspection, TTL/freshness; với action dài cần chốt thời điểm |
| Role/membership bị thu hồi | Conditional transaction, role version, lock hoặc cơ chế thu hồi được định nghĩa |
| Document chuyển owner/tenant | Tenant/owner/expected version ở WHERE |
| Status draft → approved | Check status và optimistic version |
| Grant delegation hết hạn | Revalidate grant/issuer theo chính sách |
| Policy thay đổi | Policy version, invalidate decision cache hoặc tái đánh giá |
| Approval/SoD thay đổi | Revalidate approval, actor và transaction |

**Không có một câu lệnh WHERE duy nhất loại bỏ được mọi race** giữa database và external IAM. Cần xác định consistency model và mục tiêu hiệu lực revoke. Với action nhạy cảm, không nên dùng một Permit cũ không TTL để chạy job sau nhiều giờ.

### Token scope không phải “vé miễn xét lại”

Một scope token thường là snapshot của việc authorization server cấp tại một thời điểm. Resource server vẫn phải áp **quyền hiện tại** theo domain policy. Với client credentials, service grant cũng có thể bị thu hồi hoặc xuống scope.

### Nếu access token hết hạn trong lúc request đang chạy?

Hệ thống phải định nghĩa thời điểm xác thực được coi là có hiệu lực cho request, yêu cầu revalidation cho action kéo dài và chính sách xử lý long-running jobs. Không khẳng định mọi request hợp lệ ở T1 phải bị hủy ngay tại đúng millisecond hết hạn T2 nếu kiến trúc không thiết kế như vậy; nhưng **không được cho job dùng token cũ vô hạn mà không có cơ chế authorization thích hợp**.

## 20. Scope không tự bảo vệ các field nhạy cảm

Một token `documents.read` có thể cho phép đọc:

~~~json
{
  "id": "D-A1",
  "title": "Kế hoạch",
  "status": "draft"
}
~~~

Nhưng resource đầy đủ có thể chứa:

~~~json
{
  "id": "D-A1",
  "title": "Kế hoạch",
  "status": "draft",
  "riskNote": "Thông tin điều tra nội bộ",
  "bankAccount": "Thông tin ngân hàng",
  "internalOwnerToken": "không được trả ra"
}
~~~

Nếu backend serialize raw ORM entity, dữ liệu bị lộ **dù UI ẩn field**. Một scope read rộng không tự cấp tất cả cột.

~~~ts
function toAuthorizedDocumentView(document: {
  id: string; title: string; status: string;
  riskNote?: string; bankAccount?: string;
}) {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

Nếu ứng dụng có field-level policy, projection phải được xây theo **permission của actor, classification, purpose, tenant và obligations**, chứ không chỉ dựa scope.

### Export cần scope và permission riêng

`documents.read` không đồng nghĩa `documents.export`. Một API xuất hàng nghìn record hoặc file CSV cần:

- Scope export riêng (trong ví dụ `documents.export`).
- Domain permission `document.export` hoặc `report.export`.
- Tập resource/tenant đúng scope và field allowlist.
- Hạn mức số hàng, thời gian, mục đích/case, TTL/download.
- Audit create job, execution và download.
- Không dùng quyền DB superuser của worker để bỏ qua phạm vi được cấp.

## 21. Scope trên REST, GraphQL, gRPC và WebSocket

Một backend có thể expose nhiều entry point cho cùng một domain action. **Không để cách transport quyết định độ mạnh authorization.**

| Kênh | Tình huống | Scope và policy cần áp |
| --- | --- | --- |
| REST | `PATCH /documents/:id/content` | `documents.write` + owner/tenant/draft |
| GraphQL mutation | `updateDocumentContent(id,title)` | Cùng action/scope như REST |
| GraphQL nested field | `document.riskNote` | Field-level permission riêng ngoài read |
| gRPC | `DocumentService.UpdateContent` | Verify service/user token, action/scope |
| WebSocket | Message `approveDocument` | Kiểm **từng command**, không chỉ handshake |
| SSE/subscription | Stream document changes | Read scope, resource/tenant, revalidation |
| Bulk API | Update nhiều document IDs | Scope đúng và object authorization **từng ID** |
| Internal API | Service A gọi service B | Audience/scope dành cho B và domain policy |
| File endpoint | Signed URL download | Scope download + parent/attachment/tenant |

### GraphQL không được kiểm scope chỉ ở root

~~~graphql
mutation {
  updateDocumentContent(
    id: "D-A1",
    title: "Nội dung mới"
  ) {
    id
    title
  }
}
~~~

Mutation trên phải ánh xạ tới `document.updateContent` và scope `documents.write`. Một GraphQL resolver chưa kiểm PEP có thể trở thành đường vòng dù route REST tương ứng đã bảo vệ.

~~~ts
// Pseudocode: dùng cùng domain command có PEP chung.
async function graphqlUpdateDocument(
  _: unknown,
  args: { id: string; title: string },
  ctx: GraphQLServerContext
) {
  return ctx.documentCommands.updateContent({
    verifiedPrincipal: ctx.principal,
    documentId: args.id,
    title: args.title
  });
}
~~~

`ctx.principal` phải do server tạo sau khi token được xác minh; domain command cần enforce **required scope và object policy** ngay cả khi được gọi từ GraphQL, không chỉ middleware REST.

### WebSocket và subscription

Handshake hợp lệ có thể diễn ra ở T1 nhưng scope/role bị thu hồi ở T2. Một kết nối dài không được dùng `authorizedAtHandshake=true` để thực hiện mọi command vô hạn.

~~~text
WS handshake -> verify token/audience.
WS message "joinDoc D-A1" -> check document.read scope + object policy.
WS message "updateDoc D-A1" -> check documents.write scope + role/owner.
WS message "approveDoc D-A1" -> check documents.approve + SoD/step-up.
~~~

Cần có chính sách **reauthorization, token refresh, token expiry và subscription cancellation** theo độ nhạy. Không suy `documents.read` thành `documents.write` vì cùng kết nối.

## 22. Bulk, list, search và pagination

### Scope được kiểm ở request, object permission ở từng phần tử

Nếu client gửi:

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

Ngay cả khi token có một scope ghi phù hợp, **không thể** áp Permit của `D-A1` lên `D-A2` và `D-B9`. Hệ thống phải có:

- **Canonical action** cho archive (ví dụ `document.archive` và scope riêng nếu cần).
- Tenant/object policy cho **từng ID**.
- Chống duplicate, giới hạn batch size, rate/quotas và transaction semantics.
- Phản hồi an toàn khi một ID ngoài quyền xuất hiện.

### Hai lựa chọn về tính nguyên tử

| Mô hình | Cách thực thi | Rủi ro cần giải quyết |
| --- | --- | --- |
| **All-or-nothing** | Chỉ commit khi mọi item được Permit và điều kiện giữ nguyên | Phải kiểm/lock toàn bộ tập phù hợp |
| **Partial success** | Chỉ xử lý item hợp lệ, báo kết quả riêng có kiểm soát | Không lộ tài nguyên ngoài tenant qua status/detail |

**Dù chọn mô hình nào, scope đúng vẫn không là Permit cho toàn bộ danh sách.**

### Search và aggregate

`GET /documents?query=...` có `documents.read` không có nghĩa caller được xem mọi kết quả:

~~~text
Sai:
  SELECT * FROM documents; 
  gửi lên browser;
  dùng JS lọc theo tenant/owner.

Đúng:
  xác minh token + scope + tenant;
  query object set có quyền;
  lọc trước count, facet, sort, paginate;
  trả DTO theo field policy.
~~~

Response count, autocomplete, thumbnail, snippet và faceted search cũng có thể làm lộ sự tồn tại hoặc metadata của document ngoài quyền. Scope read phải kết hợp row-level và field-level filtering **trước** những phép tính đó.

## 23. Background job và token scope trong xử lý bất đồng bộ

Một export được yêu cầu ở T1 nhưng worker thực hiện ở T2:

~~~text
T1: Lan có token scopes = documents.export, tạo job export D-A1.
T2: Token hết hạn hoặc role exporter bị thu hồi.
T3: Worker dùng service credential toàn database để chạy job.
~~~

Nếu worker chỉ tin `{"canExport":true}` trong payload do client gửi hoặc một Permit cached không thời hạn, dữ liệu có thể bị xuất trái quyền.

### Job metadata minh họa

~~~json
{
  "jobId": "job-601",
  "requestedBy": "user-lan",
  "initiatingClientId": "reporting-web",
  "verifiedTenantId": "T-A",
  "canonicalAction": "document.export",
  "requiredScopeAtIssue": "documents.export",
  "resourceIds": ["D-A1"],
  "policyVersion": "authz-v5",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z"
}
~~~

**Các field này phải được tạo/ghi bởi API tin cậy và bảo vệ integrity của queue**, không do client tự đặt tên “verified”. Worker cần:

1. Xác thực nguồn job và principal/tenant tương ứng.
2. Xác minh action, scope/ủy quyền đã được chốt theo một chính sách hợp lệ, **hoặc** tái đánh giá khi worker chạy.
3. Giới hạn resource set, field, project/tenant, expiry và classification.
4. Không dùng DB service principal để bỏ qua permission nghiệp vụ của người yêu cầu.
5. Kiểm quyền khi user tải file đã tạo, nếu policy yêu cầu.
6. Audit issue, run, download, failure và revoke.

**Token end-user hết hạn không nên được giữ plaintext trong queue/log để worker tái sử dụng tùy ý.** Có thể dùng delegated credential/token exchange với scope hẹp và TTL ngắn hoặc mô hình workflow authorization tin cậy khác.

### Token exchange và downscoping

Khi service A gọi service B thay user, có thể cần token mới:

~~~text
User token -> Service A:
  aud = report-api
  scope = reports.create

Downscoped token -> Service B:
  aud = document-api
  scope = documents.read
  resource scope = tập tài liệu đã được phép
~~~

**Không gửi thẳng user token dành cho report-api sang document-api và bỏ kiểm audience.** Token exchange/delegation phải được authorization server và policy hỗ trợ; service B không tự chấp nhận header `X-Effective-User` không có integrity.

### Scope của service không phải quyền sở hữu dữ liệu

Worker có `documents.read` ở cấp service có thể cần chỉ mục tài liệu thuộc một tập tenant được duyệt, không phải tất cả tenant. Cần **service resource grant, workload identity, task scope và retention/audit** rõ. Một scope kỹ thuật rộng không phải lý do bỏ row-level isolation.

## 24. Tối thiểu hóa quyền và vòng đời scope

Scope không chỉ được thiết kế một lần; còn được **cấp, sử dụng, thay đổi, thu hồi và audit**.

### Least-privilege khi phát token

- Mobile viewer chỉ cần `documents.read`, không xin `documents.write` “để sau này”.
- Integration xuất báo cáo chỉ nhận `documents.export` trong phạm vi công việc được cấp, không nhận wildcard admin.
- Service indexer chỉ nhận quyền index/read nội bộ cần thiết; không có `memberships.manage`.
- Client dùng quyền nhạy cảm có thể cần consent, step-up hoặc approval theo chính sách.
- Token có TTL phù hợp; refresh token và khả năng xin scope tăng thêm phải được kiểm riêng.

### Incremental authorization

Ứng dụng có thể ban đầu chỉ xin `documents.read`. Khi user thực sự chọn “Xuất báo cáo”, client mới kích hoạt luồng xin scope `documents.export` nếu hệ thống hỗ trợ. **Không được coi việc user bấm Export là đồng ý tự cấp scope**, vì chỉ authorization server mới quyết định scope được cấp sau kiểm policy.

### Refresh và revoke

- Refresh token có thể cho phép xin token mới trong **phạm vi grant hiện có** theo policy; không tự là quyền nâng scope.
- Thu hồi token/grant cần có cơ chế introspection/denylist/TTL/session invalidation phù hợp.
- JWT offline verification có thể chấp nhận token tới expiry nếu không có kênh revoke; phải cân nhắc rủi ro.
- Nếu scope catalog thay đổi, cần quản lý token phiên bản cũ và giới hạn compatibility.
- Log issuance/usage nên ghi **scope names và client ID cần thiết**, không ghi access token/refresh token plaintext.

### Scope “đã bị bỏ” không được fallback rộng hơn

Khi thay `documents.all` bằng `documents.read` và `documents.write`, không nên mặc định các token cũ thiếu scope mới sẽ nhận quyền tổng hợp. Có thể có giai đoạn chuyển đổi với mapping được review và có hạn sử dụng; phải test các client legacy và cảnh báo token còn sử dụng scope deprecated.

## 25. Quản trị scope catalog và tránh scope explosion

Nếu mỗi endpoint/field mới lại tạo một scope, hệ thống có thể có hàng nghìn scope khó cấp và kiểm soát. Ngược lại, một scope `*` quá rộng không thể hạn chế blast radius.

### Phân cấp hợp lý

Ví dụ:

~~~text
API scope:
  documents.read
  documents.write
  documents.approve
  documents.export

Domain policy:
  user role/tenant
  owner/project relationship
  resource status/classification
  field-level visibility
  SoD/approval/step-up
~~~

**Scope thích hợp cho coarse-grained API capability**, còn policy engine thực hiện chi tiết theo object/context. Không nhất thiết tạo `documents.read.D-A1` cho từng document; làm vậy có thể tạo token quá lớn và khó thu hồi. Nếu cần token bị giới hạn một resource, cân nhắc **resource-bound grant, token exchange/attenuation, audience/resource indicators hoặc policy binding** có contract rõ.

### Mỗi scope nên có metadata quản trị

| Metadata | Câu hỏi |
| --- | --- |
| Name | Tên canonical, namespace tránh trùng |
| Description | Cho phép client yêu cầu hành động nào? |
| Resource server | Scope có hiệu lực ở API/audience nào? |
| Required actions | Endpoint/command nào cần scope này? |
| Sensitive/risk tier | Có cần consent/step-up/approval không? |
| Eligible clients | Client/service nào được phép yêu cầu? |
| Grant types | User-delegated, app-only hay loại nào hỗ trợ? |
| Scope inheritance | Có alias/hierarchy/ANY/ALL không? |
| Token version/deprecation | Từ khi nào có hiệu lực; khi nào ngừng cấp? |
| Audit owner | Ai chịu trách nhiệm review quyền? |

### Câu hỏi review trước khi tạo scope mới

1. Nếu scope này bị lộ qua token, blast radius là gì?
2. Scope cần truy cập dữ liệu nhạy cảm, tiền, IAM, audit hay quyền cấp role không?
3. Action có thể tách khỏi read/write thông thường không?
4. Scope hiện tại có trùng ngữ nghĩa hoặc quá rộng không?
5. Scope có thể cấp cho client credentials hay chỉ user-delegated token?
6. Mapping endpoint/command có thể được test tự động không?
7. Khi thu hồi, nguồn nào cập nhật token/grant và resource server sẽ biết khi nào?
8. Có bộ test đảm bảo client thiếu scope không thể bypass qua transport khác không?

## 26. Response khi token thiếu hoặc sai scope

Một số quy ước HTTP/OAuth Bearer thường gặp:

| Tình huống | HTTP thường dùng | Cách xử lý |
| --- | --- | --- |
| Thiếu token khi endpoint bắt buộc | `401 Unauthorized` | Không tiếp tục operation |
| Access token không hợp lệ/hết hạn | `401 Unauthorized` | Challenge/refresh theo hợp đồng |
| Token hợp lệ nhưng thiếu required scope | Thường `403 Forbidden` | `insufficient_scope` nếu dùng Bearer convention phù hợp |
| Scope đúng nhưng user thiếu role | `403` hoặc `404` theo privacy policy | Không dùng scope thay role |
| Scope/role đúng nhưng resource ngoài tenant | `403` hoặc `404` | Không lộ sự tồn tại resource |
| PDP/PIP/introspection unavailable | Có thể `503`/lỗi phù hợp | **Fail closed**, không biến thành Permit |
| Permit nhưng record/status đổi trước commit | `409` hoặc kết quả an toàn | Không báo đã cập nhật |

### Ví dụ Bearer challenge cho thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="document-api",
  error="insufficient_scope",
  scope="documents.write"
Content-Type: application/json

{"error":"insufficient_scope"}
~~~

Đây là ví dụ trình bày, dòng `WWW-Authenticate` cần được xuất theo cú pháp HTTP header thực tế (có thể trên một dòng) và theo hợp đồng Bearer được hệ thống hỗ trợ.

**Không bắt buộc tiết lộ mọi thông tin permission trong response.** Với resource ngoài tenant, việc trả chính xác owner, tenant và permission bị thiếu có thể làm lộ dữ liệu. Có thể dùng mã lỗi ít chi tiết hơn với telemetry nội bộ giàu thông tin.

### Phân biệt “invalid token” và “insufficient scope”

- Token sai chữ ký/audience/expiry không phải một quyền đáng tin: **không được tiếp tục xét scope từ nó**.
- Token đúng nhưng thiếu scope cho action hiện tại: request không được phép.
- Token đúng, scope đủ nhưng resource/role/tenant không đạt: vẫn Deny vì domain policy.

**Không tự động thử một endpoint ít bảo mật hơn** hoặc dùng `documents.read` như fallback để thực thi update khi thiếu write scope.

## 27. Audit một quyết định API scope

Một event kiểm quyền có thể chứa:

~~~json
{
  "event": "authorization.api_scope_decision",
  "requestId": "req-801",
  "actorId": "user-minh",
  "clientId": "mobile-app",
  "principalKind": "user",
  "audience": "document-api",
  "tenantId": "T-A",
  "action": "document.updateContent",
  "requiredScope": "documents.write",
  "grantedScopes": ["documents.read"],
  "resourceId": "D-A1",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "INSUFFICIENT_TOKEN_SCOPE",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

**Không ghi access token, refresh token, client secret, private key hoặc payload nhạy cảm**. Các scope có thể tiết lộ loại tích hợp và quyền của client; log phải có quyền xem, retention và masking phù hợp.

### Tách effect khỏi execution outcome

~~~text
Token scope: documents.write
Domain authorization: Permit
DB update: 0 row vì version conflict

Audit:
  decision = Permit
  executionOutcome = Conflict/NotExecuted
~~~

Không ghi “Succeeded” chỉ vì PDP Permit. Với endpoint export bất đồng bộ, cần audit **job queued, job executed, file downloaded** tách biệt.

### Tín hiệu giám sát hữu ích

- Tỷ lệ `insufficient_scope` theo client/action/audience.
- Token bị từ chối vì audience/issuer/type sai.
- Tình trạng client xin scope rộng hơn cần thiết hoặc scope deprecated.
- Số request token có scope hợp lệ nhưng domain policy Deny.
- Số lỗi introspection/PIP/PDP và hành vi fail closed.
- Số worker/GraphQL route không gọi scope check/canonical action PEP.
- Số token/service grant bị revoke nhưng còn dùng thành công ngoài thời hạn đã định.
- **Số side effect khi thiếu scope hoặc không có Permit cuối cùng phải bằng 0.**

## 28. Ma trận quyết định API scope

**Dữ liệu mẫu:**

- Tenant `T-A`: Minh là editor, Lan là viewer, Hà là approver, An là exporter.
- Tenant `T-B`: Hoa là editor; Minh không có membership.
- `D-A1`: tenant `T-A`, owner Minh, creator Minh, `draft`, `normal`.
- `D-A2`: tenant `T-A`, owner Lan, creator Lan, `pending`, `normal`.
- `D-A3`: tenant `T-A`, owner Minh, `restricted`.
- `D-B1`: tenant `T-B`, owner Hoa, `draft`, `normal`.
- Mobile token Minh: scope `documents.read`, audience `document-api`.
- Web token Minh: scopes `documents.read documents.write`, audience `document-api`.
- Token Hà: scopes `documents.read documents.approve`, audience `document-api`.
- Token An: scope `documents.export`, audience `document-api`.

| Request / hoàn cảnh | Kết quả mong đợi | Giải thích |
| --- | --- | --- |
| Minh đọc `D-A1` bằng mobile token | **Permit** | Read scope + role + tenant/resource |
| Minh sửa `D-A1` bằng mobile token | **Deny** | Thiếu `documents.write` |
| Minh sửa `D-A1` bằng web token | **Permit** nếu current authority hợp lệ | Scope/role/owner/draft đạt |
| Minh sửa `D-A2` bằng web token | **Deny** | Không phải owner; pending |
| Minh sửa `D-B1` bằng web token | **Deny** | Khác tenant, dù scope write |
| Lan có viewer role nhưng token xin/có write | **Deny update** | Scope không thay RBAC |
| Hà approve `D-A2` khi step-up và audit đạt | **Permit** | Scope approve, role, status, khác creator |
| Hà approve tài liệu do chính Hà tạo | **Deny** | Separation of duties |
| Minh dùng write scope để approve `D-A2` | **Deny** | Thiếu scope/role approve |
| Minh dùng scope read để export | **Deny** | Export là action riêng |
| An có export scope nhưng export case không hợp lệ | **Deny** | ABAC/obligation |
| An export document restricted không được policy cho phép | **Deny** | Field/classification |
| Minh đọc `D-A3` khi không step-up | **Deny** | Restricted read policy |
| Token audience `analytics-api` gọi Document API | **Deny trước scope** | Audience sai |
| Token hết hạn hoặc chưa đến `nbf` | **Không xác thực** | Token lifecycle |
| Body thêm `{"scope":"documents.write"}` | **Không tăng quyền** | Client không cấp token scope |
| Token `documents.write.all` nhưng thiếu `documents.write` | **Deny update** | Không suy prefix |
| `document.approve` gọi từ GraphQL mutation không có scope | **Deny** | Cùng policy ở mọi transport |
| Worker dùng service credential nhưng không có resource grant | **Deny** | App scope không tự mở mọi document |
| Role bị thu hồi giữa check và commit | **Không commit trái quyền** | Transaction/consistency |
| PDP/PIP hoặc introspection lỗi | **Không thực thi** | Fail closed |
| Bulk export có một ID ngoài tenant | **Không xuất dữ liệu ngoài quyền** | Item-level + tenant |

### Lưu ý khi đọc bảng

Một ô **Permit** trong bảng là kết quả **theo dữ liệu và policy mẫu**. Bất cứ điều kiện bắt buộc nào còn thiếu, như grant ở project, approval, case, device trust hoặc audit, vẫn có thể khiến kết quả cuối cùng là Deny. Khi policy yêu cầu tất cả điều kiện, **không được biến “scope đúng” thành Permit mặc định**.

## 29. Unit test TypeScript với `node:test`

Giả định các kiểu/hàm `ApiScope`, `VerifiedUserPrincipal`, `Membership`, `Document`, `VerifiedContext`, `decideDocumentAction`, `parseVerifiedScopeClaim` và `decideServiceDocumentRead` ở trên được đặt trong module có export phù hợp. Test sử dụng **verified principal giả lập**, không thay thế test xác thực token thật.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;

const scopeSet = (...scopes: ApiScope[]): ReadonlySet<ApiScope> =>
  new Set<ApiScope>(scopes);

const principal: VerifiedUserPrincipal = {
  kind: "user",
  subjectId: "minh",
  clientId: "web-app",
  issuer: "https://identity.example.test/",
  audience: "document-api",
  expiresAtMs: now + 60_000,
  notBeforeMs: now - 1_000,
  grantedScopes: scopeSet("documents.read", "documents.write")
};

const editor: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["editor"]
};

const document: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "minh",
  status: "draft",
  classification: "normal",
  version: 1
};

const context: VerifiedContext = {
  tenantId: "T-A",
  nowMs: now,
  stepUpVerified: false,
  auditObligationReady: true,
  exportCaseValid: false
};

function effect(overrides: {
  principal?: VerifiedUserPrincipal;
  action?: string;
  document?: Document;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAction({
    principal: overrides.principal ?? principal,
    action: overrides.action ?? "document.updateContent",
    document: overrides.document ?? document,
    membership: overrides.membership === undefined
      ? editor : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("token write, editor, owner, draft đúng tenant mới được update", () => {
  assert.equal(effect(), "Permit");
});

test("scope read-only không được dùng để update", () => {
  const readOnly = {
    ...principal,
    grantedScopes: scopeSet("documents.read")
  };
  assert.equal(effect({ principal: readOnly }), "Deny");
  assert.equal(effect({
    principal: readOnly,
    action: "document.read"
  }), "Permit");
});

test("scope approve không tự thay scope write", () => {
  assert.equal(effect({
    principal: {
      ...principal,
      grantedScopes: scopeSet("documents.approve")
    }
  }), "Deny");
});

test("scope write nhưng role viewer không được sửa", () => {
  assert.equal(effect({
    membership: { ...editor, roles: ["viewer"] }
  }), "Deny");
});

test("cùng role và scope nhưng khác owner/status vẫn Deny", () => {
  assert.equal(effect({
    document: { ...document, ownerId: "lan" }
  }), "Deny");
  assert.equal(effect({
    document: { ...document, status: "approved" }
  }), "Deny");
});

test("khác tenant hoặc membership bị suspended thì Deny", () => {
  assert.equal(effect({
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    membership: { ...editor, status: "suspended" }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, tenantId: "T-B" }
  }), "Deny");
});

test("token sai audience hoặc issuer không dùng được scope", () => {
  assert.equal(effect({
    principal: { ...principal, audience: "analytics-api" }
  }), "Deny");
  assert.equal(effect({
    principal: { ...principal, issuer: "https://unknown.test/" }
  }), "Deny");
});

test("token hết hạn hoặc chưa hợp lệ bị Deny", () => {
  assert.equal(effect({
    principal: { ...principal, expiresAtMs: now }
  }), "Deny");
  assert.equal(effect({
    principal: { ...principal, notBeforeMs: now + 1 }
  }), "Deny");
});

test("action lạ/prototype property không được ánh xạ scope", () => {
  assert.equal(effect({ action: "document.delete" }), "Deny");
  assert.equal(effect({ action: "toString" }), "Deny");
});

test("approver có scope riêng nhưng không được tự duyệt", () => {
  const approverPrincipal = {
    ...principal,
    subjectId: "ha",
    grantedScopes: scopeSet("documents.approve")
  };
  const approverMembership: Membership = {
    userId: "ha",
    tenantId: "T-A",
    status: "active",
    roles: ["approver"]
  };
  const pending = { ...document, status: "pending" as const };

  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Permit");

  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: { ...pending, createdBy: "ha" },
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("approve thiếu step-up hoặc audit obligation => Deny", () => {
  const approverPrincipal = {
    ...principal,
    grantedScopes: scopeSet("documents.approve")
  };
  const approverMembership: Membership = {
    ...editor, roles: ["approver"]
  };
  const pending = {
    ...document, status: "pending" as const, createdBy: "lan"
  };
  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending
  }), "Deny");
  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending,
    context: {
      ...context,
      stepUpVerified: true,
      auditObligationReady: false
    }
  }), "Deny");
});

test("export cần scope, role, case và classification phù hợp", () => {
  const exporterPrincipal = {
    ...principal,
    grantedScopes: scopeSet("documents.export")
  };
  const exporterMembership: Membership = {
    ...editor, roles: ["exporter"]
  };
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export",
    context: { ...context, exportCaseValid: true }
  }), "Permit");
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export"
  }), "Deny");
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export",
    document: { ...document, classification: "restricted" },
    context: { ...context, exportCaseValid: true }
  }), "Deny");
});

test("scope claim phải exact-match, không chấp nhận body sai kiểu", () => {
  const normalized = parseVerifiedScopeClaim(
    "documents.read documents.write.all documents.export"
  );
  assert.ok(normalized);
  assert.equal(normalized.has("documents.read"), true);
  assert.equal(normalized.has("documents.export"), true);
  assert.equal(normalized.has("documents.write"), false);

  assert.equal(parseVerifiedScopeClaim(["documents.write"]), null);
  assert.equal(parseVerifiedScopeClaim({ scope: "documents.write" }), null);
});

test("app-only service phải có grant đúng tenant/resource", () => {
  const service: VerifiedServicePrincipal = {
    kind: "service",
    serviceId: "indexer",
    clientId: "indexer-client",
    issuer: "https://identity.example.test/",
    audience: "document-api",
    expiresAtMs: now + 60_000,
    grantedServicePermissions: new Set(["documents.read"])
  };
  const resourceGrant: ServiceResourceGrant = {
    serviceId: "indexer",
    tenantId: "T-A",
    resourceIds: new Set(["D-A1"]),
    status: "active"
  };
  assert.equal(decideServiceDocumentRead({
    principal: service, document,
    serviceGrant: resourceGrant, nowMs: now
  }).effect, "Permit");
  assert.equal(decideServiceDocumentRead({
    principal: service,
    document: { ...document, tenantId: "T-B" },
    serviceGrant: resourceGrant, nowMs: now
  }).effect, "Deny");
  assert.equal(decideServiceDocumentRead({
    principal: service, document,
    serviceGrant: { ...resourceGrant, status: "revoked" },
    nowMs: now
  }).effect, "Deny");
});
~~~

**Lưu ý về giới hạn kiểm thử:** Test policy không chứng minh JWT signature, JWKS, issuer discovery, introspection, token type, CORS/CSRF hoặc HTTP middleware được triển khai đúng. `principal` được giả lập như **đã xác thực** để kiểm logic domain. Tầng authentication/PEP thực phải có integration test riêng với token hợp lệ, token sai chữ ký, token sai audience và lỗi từ authorization server.

## 30. Integration test và fault injection

### Kiểm trên API thật, không chỉ trên UI

Mô phỏng môi trường thử nghiệm được phép, gửi request trực tiếp tới resource server:

~~~http
PATCH /api/documents/D-A1/content HTTP/1.1
Authorization: Bearer <test-read-only-token>
Content-Type: application/json

{"title":"Thử sửa"}
~~~

Kỳ vọng: token chỉ có `documents.read` không được update. Test phải xác minh **database row và version không đổi**, không phát event/export/file và audit ghi từ chối đúng.

### Những negative test quan trọng

1. **Thiếu token:** endpoint bắt buộc authentication trả lỗi, không query/update trái quyền.
2. **Token giả chữ ký/không tin issuer:** reject trước khi parse scope thành authority.
3. **Sai audience:** token `aud=analytics-api` không được dùng tại Document API.
4. **Token sai loại:** ID token hoặc app-only token không được coi như user-delegated token.
5. **Token hết hạn/`nbf` tương lai:** reject theo quy tắc validation và clock skew được cấu hình.
6. **Missing scope:** token read gọi update/approve/export.
7. **Scope name gần giống:** `documents.write.all` không tự coi là `documents.write`.
8. **Forged header/body:** client tự khai `scope=documents.write` hoặc `isAdmin=true`.
9. **Role thiếu quyền:** token write của viewer bị Deny khi update.
10. **Object/tenant khác:** editor token write không sửa document của user khác/tenant khác.
11. **Status/SoD:** approve khi draft/approved hoặc approver là creator.
12. **Field bypass:** write scope không sửa `ownerId`, `tenantId`, `status` qua content PATCH.
13. **GraphQL/gRPC bypass:** cùng domain command không bị thiếu scope check ở transport khác.
14. **Bulk:** một item trái quyền không được xử lý nhờ scope của item khác.
15. **Search/export:** scope read không trả aggregate/field ngoài quyền; export đòi scope riêng.
16. **Service principal:** app-only token không dùng được route user-only; service grant sai resource bị Deny.
17. **Token exchange:** token dành cho report-api không dùng lại ở document-api khi không có exchange hợp lệ.
18. **Cache:** Permit/response từ user/scope/tenant khác không bị tái sử dụng.
19. **Policy/role revoked:** token có scope nhưng quyền domain đã hết hiệu lực không tạo update.
20. **PDP/PIP/introspection timeout:** không tự fallback Permit.
21. **Audit obligation lỗi:** action nhạy cảm không commit khi thiếu nghĩa vụ bắt buộc.
22. **Queue/job:** metadata giả hoặc token cũ không cho worker xuất ngoài scope.

### Assertions sau một request Deny

~~~text
Response:
  Không có success sai.
  Không tiết lộ tenant/owner/field trái quyền.

Database:
  0 row trái quyền bị update/delete.
  Version/status/owner không đổi.

Queue/Storage:
  Không có webhook, email, file/export vượt quyền.

Cache:
  Không lưu hoặc phát lại response/Permit sai actor/scope.

Audit:
  Có effect, reason, actor/client, action, tenant, outcome.
  Không chứa token hoặc secret.
~~~

**HTTP 403 không đủ chứng minh an toàn** nếu handler đã ghi database rồi mới phát hiện thiếu scope hoặc đã gửi event trước khi rollback.

### Test race condition bằng barrier

~~~text
1. Minh có documents.write, editor T-A, owner D-A1, version 7.
2. Request R1 đánh giá scope + domain policy -> Permit.
3. Dừng R1 tại barrier ngay trước UPDATE.
4. Request R2 revoke role editor hoặc chuyển owner, commit.
5. Cho R1 tiếp tục.
6. Xác minh R1 không commit trái quyền theo consistency model.
7. Đối chiếu audit: authorization-at-check vs execution outcome.
~~~

Nếu hệ thống chấp nhận một cửa sổ stale ngắn theo kiến trúc, cần xác định SLA revocation và đánh giá rủi ro; **không bỏ hẳn kiểm freshness mà không có chủ đích**.

## 31. Bài tập tình huống: tích hợp API với công cụ báo cáo

Một công ty có:

~~~text
Tenant T-A:
  Minh: editor
  Lan: viewer
  Hà: approver
  An: exporter

Tenant T-B:
  Hoa: editor

Documents:
  D-A1 — T-A, owner Minh, draft, normal
  D-A2 — T-A, owner Lan, pending, normal
  D-B1 — T-B, owner Hoa, draft, normal

Clients:
  mobile-app -> xin documents.read
  web-editor -> xin documents.read documents.write
  reporting-app -> xin documents.read documents.export
  nightly-worker -> application token để chạy job nội bộ
~~~

Các API:

~~~text
GET  /documents/:id
PATCH /documents/:id/content
POST /documents/:id/approve
POST /documents/:id/export
GET /exports/:jobId/download
~~~

### Câu hỏi

1. Minh dùng mobile token có `documents.read` để sửa `D-A1` được không?
2. Web-editor token Minh có `documents.write`, nhưng Minh thử sửa `D-B1` — scope có đủ không? Vì sao vẫn phải Deny?
3. Lan có viewer role tại `T-A` nhưng client được cấp `documents.write`. Lan có quyền update `D-A1` không?
4. Hà có role approver, nhưng token chỉ có `documents.write`. Có thể approve bằng endpoint content không?
5. Khi `reports.export` cần chạy lâu, có nên đưa access token người dùng vào queue rồi cho worker dùng vô hạn không?
6. Nếu authorization server chỉ cấp `documents.read` dù reporting-app xin thêm `documents.export`, API cần tin scope nào?
7. Khi Document API nhận token có `aud=analytics-api` và `scope=documents.read`, phải xử lý thế nào?
8. Nếu JWT có claim `scp` thay vì `scope`, API nên làm gì để chuẩn hóa an toàn?
9. Một service app-only có `documents.read` nhưng không có resource grant `D-A1`, có được đọc không?
10. Một user có scope `documents.export` nhưng export case hết hạn, phải trả kết quả gì?
11. Nếu PATCH content nhận `{"status":"approved"}`, vì sao cần field allowlist và action riêng?
12. Viết ít nhất 12 negative tests cho REST, GraphQL, multi-tenant, token type, audience, cache, job và TOCTOU.

### Gợi ý giải

1. **Không**, vì token thiếu `documents.write`.
2. Token đủ scope write, nhưng **thiếu quyền tại tenant và object đích**; scope chỉ là một gate.
3. **Không**, vì scope không tự cấp role permission hoặc ownership.
4. **Không**, approval yêu cầu action/scope riêng, status/SoD và step-up nếu policy có.
5. **Không**, cần job context/tín nhiệm có scope hẹp, TTL, revalidation hoặc mô hình chốt quyền rõ.
6. Phải tin **scope đã được cấp thực tế trong access token/introspection**, không tin tập xin ban đầu.
7. **Reject token sai audience**, không dùng scope để bypass.
8. Dùng adapter cho issuer đã xác minh với schema/claim mapping đã được cấu hình; unknown claim không tạo Allow.
9. **Không**, application token cũng cần đúng tenant/resource grant và action policy.
10. **Deny hoặc không thực thi** vì context export chưa đạt, kể cả scope đúng.
11. Một PATCH nội dung không có permission approve; không để mass assignment bypass workflow.
12. Bao gồm scope thiếu, role sai, owner sai, tenant sai, audience sai, issuer sai, token expired, app-only misuse, GraphQL mutation bypass, export không có case, cache stale, PIP timeout, worker scope giả và role revoked trước commit.

### Bài thực hành

Hãy tạo một permission catalog:

~~~yaml
actions:
  document.read:
    requiredScope: documents.read
  document.updateContent:
    requiredScope: documents.write
  document.approve:
    requiredScope: documents.approve
  document.export:
    requiredScope: documents.export
~~~

Sau đó thiết kế hai lớp:

1. **API/PEP:** xác thực đúng token, kiểm issuer/audience/expiry/token type, xác định canonical action và required scope.
2. **Domain PDP + repository:** nạp membership, owner/tenant/status, quyết định Permit, enforce allowlist và conditional update.

Viết test gửi trực tiếp request **không qua UI** với token chỉ có read scope và một token service sai audience. **Tiêu chí đạt:** không có dữ liệu/side effect trái quyền ở database, queue, object storage hoặc response.

## 32. Checklist triển khai API scope an toàn

- [ ] Scope có định nghĩa rõ action/API/resource server, không dùng một tên mơ hồ cho mọi quyền.
- [ ] Phân biệt scope client **yêu cầu** với scope authorization server **thực cấp**.
- [ ] API xác minh đúng access token: issuer, signature/introspection, audience, type, expiry và các binding liên quan.
- [ ] Không dùng ID token thay access token hoặc claim chưa xác minh làm authority.
- [ ] Scope được normalize theo **contract issuer**, exact-match với catalog được cho phép.
- [ ] Scope lạ, sai định dạng hoặc thiếu không tự map sang wildcard/permission khác.
- [ ] Canonical action và required scope do server xác định từ route/domain command.
- [ ] Mỗi action nhạy cảm như approve, role grant, export có scope và domain policy rõ.
- [ ] Không coi scope đúng là Permit: vẫn cần RBAC, tenant, owner/ACL/ReBAC, ABAC và SoD.
- [ ] Scope của token không tự xác định tenant/resource/field; target thật từ database/PIP.
- [ ] User-delegated token được phân biệt với app-only/service principal và application permission.
- [ ] Service account có task/resource/tenant scope riêng; không giả user admin.
- [ ] Nếu service acting-on-behalf, dùng cơ chế delegation/token exchange tin cậy và ghi cả service/actor.
- [ ] Không gửi token của audience A đến API B mà bỏ kiểm audience.
- [ ] Token có TTL, revocation và policy freshness phù hợp với rủi ro action.
- [ ] Scope rộng/wildcard được hạn chế; client chỉ được cấp quyền tối thiểu cần thiết.
- [ ] Không suy hierarchy/wildcard bằng substring/prefix thiếu quy tắc.
- [ ] Nếu operation yêu cầu nhiều scope, contract ghi rõ `ALL` hoặc `ANY`.
- [ ] API gateway kiểm scope thô; domain service enforce object/context trên mọi entry point.
- [ ] REST, GraphQL, gRPC, WebSocket, worker, bulk, file và export đều dùng policy thống nhất.
- [ ] Field-level masking/DTO allowlist diễn ra ở server, không để UI tự che dữ liệu raw.
- [ ] Database query có tenant/object guard, conditional update và version/transaction phù hợp.
- [ ] Không có Permit khi PDP/PIP/introspection lỗi, missing scope, sai audience hoặc wrong principal type.
- [ ] Obligations như audit, step-up, approval được thực hiện, không chỉ hiển thị một cờ.
- [ ] Response 401/403/404/409/503 theo hợp đồng nhưng không lộ resource ngoài quyền.
- [ ] Audit ghi actor, client, audience, action, required/granted scope đã tối thiểu hóa, decision và execution outcome.
- [ ] Không ghi access token, refresh token, client secret hoặc sensitive payload vào log.
- [ ] Có negative tests cho missing scope, invalid token, stale role, cross-tenant, BOLA/BFLA, mass assignment và TOCTOU.
- [ ] Kiểm **database/file/queue/cache side effects**, không chỉ status HTTP.
- [ ] Scope catalog có chủ sở hữu, review định kỳ, policy version và migration/deprecation an toàn.

## 33. Ghi nhớ

**API scope là một giới hạn quyền được cấp cho access token hoặc client, không phải “quyền trên mọi dữ liệu của API”.** Client có thể xin nhiều scope nhưng resource server chỉ tin **những scope authorization server đã thực cấp trong token được xác minh**, đúng issuer, audience, token type, thời hạn và binding. Scope phải được ánh xạ tới **canonical action** bởi server; role, membership, tenant, object ownership/ACL, ABAC, field-level và separation of duties vẫn được kiểm **độc lập và kết hợp** để đi tới Permit. User-delegated token khác với app-only/service token; worker và service phải dùng resource/task scope rõ ràng, không mượn đặc quyền kỹ thuật làm quyền user. Khi scope thiếu/sai, policy lỗi hoặc quyền nguồn đã thay đổi, **PEP phải deny by default / fail closed**, chống TOCTOU và chỉ ghi/đưa ra dữ liệu khi có Permit cuối cùng đúng action–subject–resource–context. **Một token có scope hợp lệ chưa bao giờ là lý do bỏ kiểm quyền đối tượng hoặc tenant.**



