# Scope theo thao tác trong OAuth 2.0 và opaque access token

## 1. Scope theo thao tác giải quyết bài toán gì?

Một access token không nên cấp quyền “dùng mọi chức năng của API” chỉ vì Client đã đăng nhập hoặc đã nhận token từ Authorization Server (AS). Với OAuth 2.0, **scope** là một cách diễn đạt **phạm vi ủy quyền**. Khi thiết kế **scope theo thao tác** (*operation-based scope*), các scope được đặt theo **hành động mà Client được phép thực hiện** trên một API, ví dụ:

- `tasks:read` — yêu cầu quyền đọc công việc.
- `tasks:create` — yêu cầu quyền tạo công việc.
- `tasks:update` — yêu cầu quyền sửa công việc.
- `tasks:delete` — yêu cầu quyền xóa công việc.
- `tasks:export` — yêu cầu quyền xuất dữ liệu công việc.

**Đây là các tên scope do ứng dụng tự định nghĩa**, không phải danh sách chuẩn mà OAuth 2.0 bắt buộc mọi nhà cung cấp phải dùng.

Ví dụ người dùng cấp quyền cho một ứng dụng báo cáo chỉ đọc công việc. AS phát **opaque access token** có scope thực cấp là `tasks:read` và audience là `https://tasks-api.example.com`. Resource Server (RS) nhận token rồi kiểm tra qua **token introspection**. Ngay cả khi AS trả `active=true`, RS cũng phải từ chối yêu cầu `DELETE /tasks/42` vì thao tác xóa yêu cầu `tasks:delete`. Ngược lại, request đọc có scope phù hợp vẫn phải kiểm quyền xem **task số 42** thuộc dự án nào.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, scope theo thao tác giúp nối các phần: AS cấp quyền, RS xác minh opaque token qua introspection, so scope với thao tác, kiểm audience và quyền dữ liệu, giới hạn thời hạn/thu hồi, cache an toàn và xử lý lỗi khi AS không khả dụng.

> **Nguyên tắc:** Scope trả lời **Client được ủy quyền thực hiện loại hành động nào trên tài nguyên đích**. Scope không thay audience, không tự chứng minh chủ thể sở hữu một bản ghi và không có tác dụng nếu API không thực thi kiểm tra tương ứng.

## 2. Phân biệt scope, audience, vai trò và quyền trên đối tượng

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Audience (`aud`)** | Token được cấp cho **API/tài nguyên nào**? | `https://tasks-api.example.com`. |
| **Scope (`scope`)** | Token được cấp **phạm vi thao tác nào**? | `tasks:read tasks:update`. |
| **Subject (`sub`) / Client (`client_id`)** | Chủ thể và OAuth Client nào liên quan? | `user-42`, `tasks-web`. |
| **Role / permission** | Vai trò và quyền nghiệp vụ của người dùng/dịch vụ là gì? | Thành viên dự án, quản trị viên của một workspace. |
| **Ownership / tenant / object policy** | Có được thao tác trên **bản ghi cụ thể** không? | Chỉ cập nhật task thuộc dự án được cấp phép. |
| **Thời hạn / revocation** | Token còn được chấp nhận không? | `exp` chưa qua, `active=true`. |

Một token có `scope=tasks:read` nhưng `aud=https://billing-api.example.com` **không dùng được** ở Tasks API. Một token đúng audience, scope `tasks:update` nhưng người dùng không thuộc dự án của task **không thể** chỉnh sửa task đó.

**Đừng đồng nhất scope với role.** `project-admin` có thể là một role tại ứng dụng, còn `tasks:delete` là một scope AS cho Client. Một Client được cấp scope xóa cũng không có nghĩa mọi người dùng của Client đó được xóa mọi task. Chính sách đối tượng nằm ở RS hoặc một Policy Decision Point đáng tin.

### 2.1. Tại sao gọi là “theo thao tác”?

Cách đặt tên này hướng tới **các loại hành động ổn định** của API, không tạo một scope khác cho mỗi bản ghi:

```text
Hành động:  tasks:read
Đối tượng:  task-42
Điều kiện:  subject là thành viên dự án sở hữu task-42

Điều kiện cấp phép = token hợp lệ
                AND đúng audience
                AND có scope tasks:read
                AND subject có quyền đọc task-42
```

Một thiết kế `tasks:read:42` cho từng task ID có thể khiến số lượng scope rất lớn, làm token và chính sách khó quản lý, quyền nhanh lỗi thời. Quyền theo ID, dự án, tổ chức hoặc tenant thường nên được kiểm trong **policy của RS**, trừ khi có một mô hình ủy quyền giới hạn chi tiết được thiết kế riêng.

## 3. Từ hành động nghiệp vụ đến tên scope

Trước khi đặt tên scope, hãy kiểm kê **hành động thực sự thay đổi hoặc đọc dữ liệu gì**, thay vì chỉ dựa vào các phương thức HTTP.

Ví dụ của ứng dụng công việc:

| Hành động nghiệp vụ | Scope đề xuất | Mức rủi ro tương đối | Điều kiện quyền bổ sung |
|---|---|---|---|
| Liệt kê/xem task | `tasks:read` | Thấp hơn thao tác sửa/xóa nhưng vẫn có thể lộ dữ liệu. | Thành viên của project/tenant. |
| Tạo task | `tasks:create` | Có tác động ghi dữ liệu. | Có quyền tạo trong project đích. |
| Cập nhật tiêu đề/hạn chót | `tasks:update` | Thay đổi trạng thái tài nguyên. | Quyền sửa task cụ thể. |
| Xóa task | `tasks:delete` | Phá hủy/khó khôi phục. | Chính sách xóa, vai trò và audit. |
| Gán người phụ trách | `tasks:assign` | Có thể ảnh hưởng quyền và quy trình. | Được phép gán cho người/dự án đó. |
| Đổi trạng thái sang “đã duyệt” | `tasks:approve` | Nhạy cảm theo quy trình. | Chính sách phê duyệt, separation of duties. |
| Xuất danh sách task | `tasks:export` | Có thể làm lộ khối lượng dữ liệu lớn. | Giới hạn dữ liệu, phê duyệt export nếu cần. |
| Cấu hình quyền dự án | `projects:manage-access` | Đặc quyền cao. | Quyền quản trị, kiểm toán và xác thực bổ sung. |

Tên chính xác là **hợp đồng do đội AS và RS thống nhất**, không có một mẫu duy nhất cho mọi hệ thống. Mục tiêu là scope diễn đạt được loại quyền để đội API áp dụng nhất quán và đội Client xin theo nguyên tắc **least privilege**.

### 3.1. Granularity: hai scope hay năm scope?

Một API đơn giản có thể bắt đầu với:

```text
tasks:read
tasks:write
```

Cách này dễ vận hành nhưng `tasks:write` có thể bao trùm tạo, sửa, xóa và phê duyệt. Nếu những hành động có rủi ro rất khác nhau, tách `tasks:create`, `tasks:update`, `tasks:delete`, `tasks:approve` sẽ giảm việc cấp quyền thừa.

Chọn mức chia dựa trên các tiêu chí:

1. **Có cần Client chỉ làm một nhóm hành động không?** Nếu Client báo cáo chỉ đọc thì `tasks:read` là ranh giới hữu ích.
2. **Có thao tác nhạy cảm đáng tách không?** Xóa hàng loạt, xuất dữ liệu, chỉnh quyền thường nên tách riêng.
3. **Scope có duy trì ổn định qua các thay đổi API không?** Scope gắn chặt với tên endpoint tạm thời khiến Client phải xin lại quyền sau mỗi refactor.
4. **Có làm người dùng hiểu consent không?** Danh sách hàng trăm scope chi tiết làm consent khó hiểu.
5. **Có kiểm thử và audit được không?** Mỗi scope mới kéo theo policy, tài liệu, telemetry, test và vòng đời migration.

Không có số lượng scope chuẩn chung. Quá ít scope tạo **quyền quá rộng**; quá nhiều scope dễ gây **quản trị phức tạp và sai cấu hình**.

## 4. Thiết kế scope theo hành động, không chỉ theo HTTP verb

HTTP verb là tín hiệu tốt để bắt đầu ánh xạ, nhưng không phải bằng chứng đầy đủ về hành động nghiệp vụ.

| HTTP request | Hành động thực tế | Scope có thể cần |
|---|---|---|
| `GET /v1/tasks` | Xem danh sách task | `tasks:read`. |
| `GET /v1/tasks/{id}` | Xem một task | `tasks:read`. |
| `POST /v1/tasks` | Tạo task | `tasks:create`. |
| `PATCH /v1/tasks/{id}` | Sửa thuộc tính task | `tasks:update`. |
| `DELETE /v1/tasks/{id}` | Xóa task | `tasks:delete`. |
| `POST /v1/tasks/{id}/approve` | Phê duyệt | `tasks:approve`. |
| `POST /v1/tasks/export` | Khởi tạo xuất dữ liệu | `tasks:export`. |
| `GET /v1/exports/{id}/download` | Tải bản xuất | `tasks:export`, cùng quyền dữ liệu liên quan. |
| `POST /v1/projects/{id}/members` | Cấp quyền truy cập dự án | `projects:manage-access`. |

**POST không luôn có nghĩa tạo**, vì có endpoint dùng POST để tìm kiếm, duyệt, export, chạy job hoặc thực thi một workflow. **GET không mặc nhiên ít rủi ro**: một GET có thể đọc dữ liệu cá nhân, dữ liệu tài chính hoặc hàng nghìn bản ghi.

Tốt nhất mỗi route định nghĩa một **operation ID/hành động nghiệp vụ** và policy scope được bảo vệ bằng middleware hoặc controller đã được kiểm thử, thay vì suy quyền tùy ý từ HTTP method.

### 4.1. HEAD, OPTIONS và endpoint hỗ trợ

- `HEAD` thường là biến thể chỉ lấy metadata của `GET`; nếu nó tiết lộ trạng thái tồn tại hoặc kích thước dữ liệu nhạy cảm, cần policy thích hợp, không mặc định mở.
- `OPTIONS` phục vụ CORS/preflight có thể được xử lý riêng để trình duyệt hoạt động, nhưng **CORS không thay thế authorization** của request thực.
- Health check và metrics nội bộ nên có cơ chế bảo vệ riêng (network boundary/service authentication), không phải bỏ kiểm tra bảo mật chỉ vì endpoint “không CRUD”.
- Endpoint download có thể đọc dữ liệu đã được tạo trong một tác vụ export; nên kiểm quyền tải xuống và ownership job, không suy “đã có URL là ai cũng tải được”.

## 5. AS quyết định scope được cấp theo thao tác như thế nào?

Trong OAuth 2.0, **Client yêu cầu scope**; **AS quyết định scope thực tế được cấp**. RS phải dùng metadata đã được AS xác minh, **không tin chuỗi scope Client tự gửi** trong header tùy ý.

Một mô hình quyết định:

```mermaid
flowchart TD
    A[Client yêu cầu scope cho API] --> B[AS xác thực hoặc nhận diện Client]
    B --> C{Scope có trong registry?}
    C -->|Không| X[Từ chối / invalid_scope]
    C -->|Có| D{Client + grant được phép yêu cầu?}
    D -->|Không| X
    D -->|Có| E{Audience/resource được phê duyệt?}
    E -->|Không| X
    E -->|Có| F[Kiểm user/service, tenant, consent, risk]
    F --> G{Điều kiện cấp quyền đạt?}
    G -->|Không| X
    G -->|Có| H[Chốt granted scope và lifetime]
    H --> I[Phát access token gắn metadata]
    I --> J[RS xác minh rồi so với operation policy]
```

Ví dụ Client `tasks-web` xin `tasks:read tasks:delete` nhưng tài khoản chỉ được ủy quyền đọc. Theo chính sách, AS có thể:

- Từ chối yêu cầu do xin scope không được phép, ví dụ lỗi `invalid_scope` ở nơi phù hợp; hoặc
- Chỉ cấp `tasks:read` nếu sản phẩm/luồng hỗ trợ **cấp một tập con**, đồng thời công bố **granted scope** cho Client đúng giao thức.

**Không được âm thầm cấp `tasks:delete`** chỉ vì người dùng đã đăng nhập hoặc Client biết client secret.

### 5.1. Đăng ký scope với Client và resource

Danh mục quản trị nội bộ có thể có:

```yaml
# Chỉ minh họa policy/registry nội bộ, không phải định dạng chuẩn RFC.
scopeRegistry:
  tasks:read:
    audience: https://tasks-api.example.com
    description: Read tasks visible to authorized subject
    risk: normal
  tasks:update:
    audience: https://tasks-api.example.com
    description: Update tasks subject may edit
    risk: elevated
  tasks:delete:
    audience: https://tasks-api.example.com
    description: Delete tasks subject may remove
    risk: privileged

clients:
  tasks-web:
    grantTypes: [authorization_code, refresh_token]
    allowedScopes: [tasks:read, tasks:update]
  report-worker:
    grantTypes: [client_credentials]
    allowedScopes: [tasks:read]
```

Trong cấu hình ví dụ, `tasks-web` không được xin `tasks:delete` dù endpoint xóa tồn tại. `report-worker` chỉ được xin scope đọc bằng Client Credentials. Tên thuộc tính YAML là tùy thiết kế.

### 5.2. Consent và quyền theo thao tác

Mô tả consent cần diễn đạt được hậu quả:

| Scope | Mô tả hiển thị cho người dùng |
|---|---|
| `tasks:read` | “Xem những công việc bạn có quyền truy cập.” |
| `tasks:update` | “Thay đổi công việc trong dự án bạn được phép chỉnh sửa.” |
| `tasks:delete` | “Xóa công việc theo quyền đã được cấp.” |
| `tasks:export` | “Tải xuống dữ liệu công việc mà bạn có quyền xuất.” |

AS kiểm consent ở nơi loại grant yêu cầu; không được giả định **mọi** grant có người dùng để hiện màn hình consent. Với Client Credentials, quyền thuộc Client/service và được xác định bằng đăng ký Client/chính sách AS.

## 6. Phát opaque access token với các scope đã được cấp

Opaque access token có thể là reference token: AS tạo chuỗi bí mật khó đoán và gắn nó với metadata phía server. Ví dụ logic, không phải schema bắt buộc:

```text
token_digest:   HMAC hoặc digest bảo vệ của chuỗi token
client_id:      tasks-web
subject:        user-42
audience:       https://tasks-api.example.com
granted_scopes: { tasks:read, tasks:update }
issued_at:      thời điểm UTC
expires_at:     thời điểm UTC
revoked_at:     null
grant_id:       grant-17
```

**Scope không được suy từ hình dạng chuỗi opaque.** Client không tự đổi scope bằng cách thay ký tự token. Nếu muốn thêm `tasks:delete`, Client phải qua một quyết định ủy quyền phù hợp của AS.

### 6.1. Token response và granted scope

Ví dụ Client đổi authorization code đã được xác minh với PKCE để nhận token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_R8b_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read tasks:update"
}
```

`expires_in` là thời lượng **tính bằng giây**. Theo RFC 6749, khi AS cấp scope khác scope Client yêu cầu, AS phải trả `scope` để Client biết phạm vi thực cấp. Client không được suy “request đã xin delete nên token có delete” nếu response không chứng minh điều đó.

### 6.2. Scope khi refresh token

Nếu AS có cấp refresh token, Client có thể xin access token mới trong giới hạn grant. **Refresh không cho phép mở rộng scope ngoài phạm vi authorization grant ban đầu**. Nếu cần thêm `tasks:delete`, phải thực hiện luồng ủy quyền/cấp quyền phù hợp với AS, consent và chính sách rủi ro; không chỉ sửa tham số `scope` trong refresh request.

Một token mới có thể có lifetime, audience và granted scope theo chính sách hiện hành. Token cũ không tự được “nâng scope” vì Client vừa nhận token mới.

## 7. Resource Server xác minh scope của opaque token thế nào?

RS nhận token ở header Bearer:

```http
PATCH /v1/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_R8b_demo
Content-Type: application/json

{
  "title": "Cập nhật kế hoạch"
}
```

RS introspect token qua endpoint AS đáng tin, với credential của RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_R8b_demo&token_type_hint=access_token
```

Ví dụ response theo **RFC 7662**:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read tasks:update",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS phải kiểm:

1. Response được nhận từ endpoint introspection **đã cấu hình**, qua TLS, với RS đã xác thực/được ủy quyền.
2. `active` có kiểu Boolean và bằng `true`.
3. Issuer và **audience** phù hợp hợp đồng của Tasks API.
4. Token chưa hết hạn, có loại/profile được chấp nhận và các điều kiện sender constraint nếu áp dụng.
5. Scope thực cấp chứa **đúng** `tasks:update` cần cho request `PATCH /v1/tasks/42`.
6. `user-42` được phép sửa **task 42** theo chính sách dự án/tenant/ownership.

Chỉ khi **tất cả điều kiện** đều đạt RS mới cho phép thay đổi dữ liệu.

### 7.1. `active=true` không phải quyền thao tác

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com"
}
```

Nếu một request sửa task yêu cầu `tasks:update`, kết quả introspection trên **không đủ quyền**, dù token còn hoạt động. Hệ thống phải trả lỗi thiếu quyền thay vì kiểm `active` rồi cho phép.

Theo RFC 7662, trường **`active` là bắt buộc**, còn `scope`, `aud`, `exp` và nhiều metadata khác **tùy chọn**. Nhưng nếu RS yêu cầu chúng để bảo vệ API, hợp đồng tích hợp phải coi chúng là **bắt buộc đối với RS**. Không có `scope` không được hiểu là “mọi scope”.

### 7.2. Không tin scope từ Client

Các giá trị như `X-Scope: tasks:delete`, `requested_scope=tasks:delete` hay một object `permissions` trong JSON body **không có giá trị cấp quyền** nếu Client tự gửi. Scope để xác minh phải đến từ AS qua introspection, hoặc claims của JWT đã được xác minh chữ ký/profile và tin cậy.

## 8. Xây mapping thao tác → scope tại API

**Route/operation registry** nên là nguồn chính thức cho việc bảo vệ API. Một mẫu YAML để minh họa tư duy, không phải định dạng bắt buộc:

```yaml
# Policy do Resource Server quản lý, không phải YAML OAuth chuẩn
resourceServer:
  issuer: https://auth.example.com
  expectedAudience: https://tasks-api.example.com
  operations:
    listTasks:
      method: GET
      path: /v1/tasks
      requireAllScopes: [tasks:read]
    createTask:
      method: POST
      path: /v1/tasks
      requireAllScopes: [tasks:create]
    editTask:
      method: PATCH
      path: /v1/tasks/{id}
      requireAllScopes: [tasks:update]
      objectPolicy: canEditTask
    deleteTask:
      method: DELETE
      path: /v1/tasks/{id}
      requireAllScopes: [tasks:delete]
      objectPolicy: canDeleteTask
    approveTask:
      method: POST
      path: /v1/tasks/{id}/approve
      requireAllScopes: [tasks:approve]
      objectPolicy: canApproveTask
```

Các ràng buộc trong `objectPolicy` chỉ mô tả các kiểm tra bổ sung; implementation phải xác định được task và thực thi quyền trong nguồn dữ liệu đáng tin.

### 8.1. Bảo vệ đường đi mặc định

Không được quên rằng một endpoint mới có thể được triển khai mà **chưa đăng ký scope**. Nếu middleware mặc định “không có required scope = public”, endpoint nhạy cảm sẽ bị lộ.

**Khuyến nghị:** mặc định **deny** với route được bảo vệ nhưng chưa có mapping; cho phép public endpoint chỉ khi có khai báo rõ và được review. Test coverage nên báo lỗi nếu controller mới không có policy.

### 8.2. Ánh xạ theo business operation thay vì regex URL

Đường dẫn có thể có biến `{id}`; nên dùng routing framework để xác định operation đã đăng ký. Không tự kiểm chuỗi thô kiểu `path.startsWith("/v1/tasks")` vì đường dẫn gần giống, phiên bản API hoặc route đặc biệt có thể bị xử lý sai.

Hệ thống GraphQL/RPC cũng cần xác định operation theo **resolver/method/field thực sự được truy cập**, không chỉ theo một URL chung.

## 9. Kiểm tra scope chính xác: tập hợp, không phải substring

Theo RFC 6749, `scope` thường là chuỗi các giá trị **phân tách bởi dấu cách**. RS cần parse theo hợp đồng rồi kiểm **phần tử chính xác**.

```text
introspection.scope = "tasks:read tasks:update"

granted = { "tasks:read", "tasks:update" }

require("tasks:read")   => true
require("tasks:update") => true
require("tasks:delete") => false
```

Sai lầm nguy hiểm:

```javascript
// KHÔNG dùng cho authorization:
const allowed = scopeString.includes("tasks:read");
```

Vì `tasks:read-all`, `other:tasks:read` hoặc chuỗi bất thường có thể bị so khớp nhầm. Đừng suy luận scope theo chữ hoa/thường hoặc tiền tố nếu contract không định nghĩa tương ứng.

### 9.1. So khớp phần tử không đồng nghĩa kiểm role

Một API có thể quy định `tasks:write` bao hàm `tasks:update`, nhưng đó là **quan hệ chính sách nội bộ cần khai báo rõ**, không phải quy tắc OAuth 2.0 tự động.

Ví dụ nếu tổ chức quyết định:

```text
tasks:write -> cho phép tasks:create + tasks:update
tasks:delete -> chỉ cho phép xóa, không mặc định có quyền read
```

RS cần mã hóa quan hệ này trong **policy được kiểm soát**, có kiểm thử và audit. Một lựa chọn khác là AS cấp cả các scope thực tế cần thiết để RS chỉ so khớp trực tiếp. Quan trọng là tránh mỗi microservice tự suy quan hệ quyền khác nhau.

## 10. Khi thao tác cần nhiều scope: ALL hay ANY?

Một operation có thể yêu cầu nhiều loại quyền. Cần phân biệt **tất cả scope bắt buộc** và **một trong các scope được phép**.

### 10.1. Require ALL

Ví dụ export dữ liệu chứa thông tin nhạy cảm phải được phép **đọc** lẫn **xuất**:

```text
operation: exportTasks
requiredAll = { tasks:read, tasks:export }

tokenScope = { tasks:read, tasks:export } -> ĐỦ
tokenScope = { tasks:export }             -> THIẾU
tokenScope = { tasks:read }               -> THIẾU
```

Policy cần ghi rõ điều kiện trên. Nếu chỉ có `tasks:export` đã đủ theo hợp đồng, đó cũng là lựa chọn hợp lệ; **không có quy tắc chung** rằng export luôn cần hai scope. Ví dụ chỉ thể hiện cách kiểm kết hợp.

### 10.2. Require ANY

Một operation có thể hỗ trợ **hai quyền thay thế** theo chính sách:

```text
operation: readSharedReport
requiredAny = { reports:read, reports:read-shared }

tokenScope = { reports:read }         -> ĐỦ
tokenScope = { reports:read-shared }  -> ĐỦ
tokenScope = { tasks:read }           -> THIẾU
```

Cần cẩn thận: dùng `ANY` sai chỗ biến một thao tác đặc quyền thành chỉ cần một quyền yếu. Khi policy phức tạp, tốt hơn mô tả thành biểu thức Boolean rõ ràng:

```text
allow = has("tasks:read")
    AND (has("tasks:export") OR has("reports:admin"))
    AND businessPolicy.canExport(request.subject, request.project)
```

**Đây là ví dụ chính sách nội bộ**, không phải biểu thức thuộc OAuth specification.

### 10.3. Scope “siêu quyền”

Một scope `admin:all` cho phép bỏ qua mọi scope có thể tiện nhưng thường làm tăng rủi ro. Nếu thực sự có scope quản trị, hãy giới hạn Client nào được xin, xác thực mạnh, audience riêng khi phù hợp, TTL ngắn, audit và kiểm tra quyền nghiệp vụ. Không tự thiết kế `scope="*"` với ý nghĩa cho phép tất cả trừ khi một chính sách đặc biệt rất chặt được phê duyệt.

## 11. Một endpoint thực hiện nhiều thao tác

Có trường hợp endpoint không ánh xạ 1:1 với hành động. Ví dụ:

```http
POST /v1/tasks/bulk HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo
Content-Type: application/json

{
  "operations": [
    {"action": "update", "taskId": "t1", "title": "New title"},
    {"action": "delete", "taskId": "t2"}
  ]
}
```

Nếu RS chỉ kiểm scope cho **POST /bulk** mà không kiểm từng phần tử, Client có thể giấu yêu cầu xóa trong một endpoint nhìn như chỉ cập nhật.

### 11.1. Cách xác định quyền cho bulk

1. Parse và **xác thực schema** toàn bộ danh sách operations.
2. Chuyển từng action đã được hỗ trợ sang scope bắt buộc: `update → tasks:update`, `delete → tasks:delete`.
3. Với mỗi object, kiểm quyền owner/project/tenant và các điều kiện trạng thái nghiệp vụ.
4. Chọn semantics giao dịch: **atomic** (một phần tử không đủ quyền → toàn bộ batch từ chối) hoặc **partial results** (mỗi item có quyết định và kết quả riêng) theo hợp đồng API.
5. Không thực thi bất kỳ thay đổi nào trước khi đã có một chiến lược authorization rõ ràng, tránh ghi một phần bất ngờ.

```text
requiredForBatch = union(requiredScopesForEachOperation)

if not tokenHasAll(requiredForBatch):
    reject entire atomic batch
else:
    for each item:
        check resource-level permission
    commit only if all items are authorized and valid
```

Đối với partial results, cần định nghĩa response, kiểm thử lỗi từng item và tránh tiết lộ thông tin về resource mà người dùng không có quyền. Không tự phản hồi “thành công toàn bộ” khi một phần tử đã bị chặn.

### 11.2. Import và export là thao tác riêng

Import có thể tạo/sửa nhiều bản ghi; export có thể đọc toàn bộ dữ liệu theo tenant. Vì vậy nên cân nhắc scope `tasks:import`, `tasks:export` và thêm giới hạn khối lượng, loại dữ liệu, duyệt quyền theo object và audit. Một request đọc danh sách 10 task không mặc nhiên có cùng mức rủi ro với export 100.000 task.

## 12. GraphQL, RPC và async job: scope theo thao tác không phụ thuộc REST

### 12.1. GraphQL

GraphQL có thể dùng một endpoint `POST /graphql` để chứa nhiều field và mutation:

```graphql
mutation {
  updateTask(id: "t1", title: "Done") { id }
  deleteTask(id: "t2") { success }
}
```

Nếu RS kiểm mỗi route HTTP `POST /graphql` một scope chung, một Client có thể qua mặt chính sách nếu resolver nội bộ không kiểm đúng hành động. Cần **authorization trên resolver/field hoặc operation** với scope tương ứng, cộng kiểm quyền object/tenant.

Ví dụ:

```text
Mutation.updateTask -> tasks:update + canEditTask
Mutation.deleteTask -> tasks:delete + canDeleteTask
Query.tasks         -> tasks:read + visibleTaskFilter
```

Không chỉ kiểm operation name do Client tự đặt; tên đó có thể tùy ý. Phải kiểm các field/resolver thực sự được thực thi, kể cả aliases và nested operations.

### 12.2. gRPC/RPC

Với RPC, một phương thức `ApproveTask` yêu cầu `tasks:approve` dù không có HTTP verb giống REST. Có thể cấu hình policy theo **service + method** và middleware áp dụng trước khi gọi handler.

### 12.3. Job chạy nền

API `POST /exports` có thể chỉ tạo job, còn worker chạy sau đó mới đọc dữ liệu. Cần làm rõ:

- Người dùng/Client được quyền **khởi tạo** job không?
- Job mang quyền của **người dùng tại thời điểm nào**? Có cần kiểm lại trước khi lấy dữ liệu?
- Worker dùng **token/credential của chính service** hay token trao đổi để đại diện người dùng?
- Nếu scope/grant bị thu hồi lúc job đang chờ, xử lý thế nào?
- Link tải kết quả có kiểm owner/tenant, TTL và scope hay cơ chế ủy quyền tương đương không?

Không lưu raw bearer token của người dùng vào queue để một worker dùng nhiều giờ sau mà bỏ qua expiration/revocation. Thiết kế service-to-service cần credential và delegation rõ ràng.

## 13. Scope theo thao tác và phân quyền từng trường dữ liệu

Ngay cả một endpoint `PATCH /tasks/{id}` cũng có thể thay đổi các trường có mức rủi ro khác nhau:

```json
{
  "title": "Sửa tiêu đề",
  "owner_id": "other-user",
  "status": "approved"
}
```

Một scope `tasks:update` có thể được phép sửa `title`, nhưng thay `owner_id` cần `tasks:assign` và đổi `status` thành approved cần `tasks:approve`.

**Không dựa duy nhất vào endpoint scope để bảo vệ field nhạy cảm**. Cần:

- Allowlist các trường được phép cập nhật theo action và quyền.
- Từ chối hoặc bỏ qua có giải thích rõ những trường ngoài policy; **tránh mass assignment**.
- Xác minh quyền object/tenant và state transition.
- Dùng cơ chế kiểm tra transaction phù hợp để tránh TOCTOU khi quyền/trạng thái thay đổi giữa kiểm tra và commit.
- Có audit phù hợp cho thao tác nhạy cảm, không ghi bí mật token.

Ví dụ policy:

```text
PATCH /v1/tasks/{id}
  change title, due_date -> require tasks:update
  change owner           -> require tasks:assign
  set status=approved    -> require tasks:approve
  any change             -> require canModifyThisTask
```

Một request chứa **nhiều nhóm thay đổi** phải đáp ứng tất cả điều kiện cần, hoặc bị từ chối theo policy. Đây là cách scope theo thao tác hỗ trợ thiết kế API thực sự an toàn, thay vì chỉ bảo vệ route ngoài cùng.

## 14. Pseudocode kiểm scope tại Resource Server

Một RS nên chuẩn hóa metadata đã xác minh thành **security context**, sau đó xét policy route và resource.

```text
function verifyOpaqueToken(token, trustedAsContract):
    result = introspectWithRsAuthentication(token, trustedAsContract)

    if result is timeout / TLS_error / HTTP_5xx:
        return INDETERMINATE   // Fail closed, lỗi hạ tầng

    if response is not valid JSON or active is not Boolean:
        return INDETERMINATE   // Hợp đồng response lỗi

    if response.active != true:
        return REJECTED

    if issuer/audience/type/time do not meet RS policy:
        return REJECTED

    return VERIFIED {
        scopes = parseExactScopeSet(response.scope)
        subject = response.sub
        clientId = response.client_id
        audience = response.aud
        expiresAt = response.exp
    }


function authorizeOperation(request, policy):
    token = extractSingleBearerToken(request)

    outcome = verifyOpaqueToken(token, policy.asContract)

    if outcome is REJECTED:
        return 401
    if outcome is INDETERMINATE:
        return 503  // Lỗi dịch vụ phù hợp, không cho request đi qua

    context = outcome.verifiedContext
    operation = resolveTrustedOperationFromRouter(request)

    if operation is undefined or policy missing:
        return DENY_BY_DEFAULT

    required = policy.requiredScopesFor(operation, request.validatedPayload)

    if not satisfiesAllAndAnyRules(context.scopes, required):
        return 403  // insufficient_scope

    if not policy.canAccessObject(context, request.resource):
        return 403_OR_404_ACCORDING_TO_DISCLOSURE_POLICY

    return EXECUTE_AUTHORIZED_OPERATION
```

Đây là **pseudocode**, không phải mã thay thế thư viện OAuth. Đối với cache introspection, `verifyOpaqueToken` có thể lấy metadata đã xác minh và còn hạn từ cache nội bộ, nhưng vẫn phải kiểm audience/scope theo **route mới** và quyền object hiện hành. Khi thiếu metadata bắt buộc theo RS contract, không cho phép request.

### 14.1. Kiểm scope theo toán tử logic

```text
function hasAll(granted, requiredAll):
    return every scope in requiredAll is a member of granted

function hasAny(granted, requiredAny):
    return requiredAny is empty
        or at least one scope in requiredAny is a member of granted

function isAuthorizedByScope(granted, policy):
    return hasAll(granted, policy.requiredAll)
       and hasAny(granted, policy.requiredAny)
```

Trong ví dụ, tập `requiredAny` rỗng có nghĩa **không có ràng buộc ANY**, chứ không phải toàn bộ operation được mở. Scope chỉ là một điều kiện trong policy và phải có khai báo đầy đủ cho route.

## 15. Mã HTTP và thông báo lỗi đúng ngữ nghĩa

Kết quả token validation và request authorization không phải lúc nào cũng là cùng một lỗi.

| Tình huống | Kết luận | HTTP thường dùng |
|---|---|---|
| Không có access token | Thiếu xác thực cho API bảo vệ. | `401 Unauthorized`, Bearer challenge. |
| Token không hoạt động/hết hạn/sai audience | RS không chấp nhận token. | `401`, có thể `invalid_token`. |
| Token còn hoạt động và đúng audience nhưng **thiếu scope theo thao tác** | Token hợp lệ, chưa được cấp quyền hành động. | `403 Forbidden`, có thể `insufficient_scope`. |
| Token đủ scope nhưng không có quyền trên bản ghi | Quyền nghiệp vụ không đạt. | `403` hoặc `404` theo chính sách tránh lộ sự tồn tại tài nguyên. |
| AS introspection timeout, không có cache hợp lệ | Không xác minh được token do lỗi hạ tầng. | Fail closed, lỗi dịch vụ như `503` khi phù hợp. |
| Đủ scope, đúng object policy | Request được phép. | `2xx` hoặc mã thành công của thao tác. |

Theo **RFC 6750**, lỗi `insufficient_scope` có thể đi kèm `WWW-Authenticate`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:delete"
Cache-Control: no-store
```

Ví dụ này dành cho endpoint yêu cầu `tasks:delete`. Việc công bố tên scope trong header phải theo chính sách tiết lộ của API. Không để message nói “hãy tự thêm scope vào header request”; Client phải xin quyền qua AS.

Khi introspection lỗi 5xx, **đừng tự trả `401 invalid_token`** như thể token đã bị thu hồi; làm vậy khiến Client refresh/login lại vô ích và che lấp sự cố AS.

## 16. Scope với JWT access token có khác không?

Với **JWT access token** theo profile phù hợp như RFC 9068, scope có thể là claim trong token. RS phải **xác minh chữ ký, issuer, audience, thời hạn và token type/profile** trước khi dùng scope.

| Khía cạnh | Opaque access token | JWT access token |
|---|---|---|
| Nguồn scope đáng tin | Introspection response từ AS được xác thực/ủy quyền hoặc cache hợp lệ. | Claims trong JWT **đã xác minh chữ ký và profile**. |
| Kiểm scope của route | Parse và so khớp tập scope chính xác. | Cùng logic, sau khi chuẩn hóa claims đáng tin. |
| Revocation sớm | AS có thể trả `active=false` khi introspection mới, nhưng cache làm trễ. | JWT offline vẫn hợp lệ tới `exp` trừ khi có cơ chế trạng thái bổ sung. |
| Độ trễ | Introspection có round trip nếu cache miss. | Xác minh JWT có thể thực hiện cục bộ. |
| Sai audience | RS phải từ chối. | RS cũng phải từ chối. |
| Quyền object/tenant | RS vẫn phải kiểm. | RS vẫn phải kiểm. |

**Một chuỗi JWT đọc được scope không có nghĩa scope đáng tin** nếu chưa xác minh chữ ký và các claims. Không chấp nhận **ID token** ở RS chỉ vì nó chứa `sub`/`email` và có định dạng JWT.

Trong giai đoạn chuyển đổi opaque ↔ JWT, nên chuẩn hóa cả hai thành cùng một tập granted scope và áp dụng **chung operation policy**, tránh nhánh opaque kiểm scope còn nhánh JWT vô tình bỏ qua.

## 17. Thu hồi scope, thay đổi quyền và caching

Một token có thể đang mang `tasks:delete` nhưng người dùng vừa bị gỡ quyền xóa hoặc AS đã revoke grant. Cách RS nhận thay đổi phụ thuộc cơ chế xác minh:

- **Opaque:** AS có thể cập nhật trạng thái và introspection mới trả `active=false` hoặc metadata được giới hạn theo chính sách; RS cache dương có thể giữ thông tin cũ một thời gian.
- **JWT offline:** claims được ký tại thời điểm phát hành; việc AS sửa policy không tự sửa token cũ. Cần hạn ngắn hoặc trạng thái bổ sung nếu muốn thu hồi sớm.
- **Quyền object:** có thể được RS kiểm động mỗi request, nhưng nếu kết quả permission cũng cache thì phải tính tuổi dữ liệu và SLO.

### 17.1. TTL cache và thời hạn

Ví dụ với introspection metadata có `exp`:

```text
positive_cache_ttl = max(
    0,
    min(policy_max_ttl, exp - now - clock_safety_margin)
)
```

Không cache `active=true` quá thời hạn token. Nếu `exp` không có theo hợp đồng cho phép, RS phải có TTL riêng ngắn, giới hạn. Không cache mãi một scope chỉ vì AS từng cấp nó.

**Ví dụ trễ thu hồi:** RS cache `tasks:delete` trong 30 giây lúc 10:00:00; AS revoke lúc 10:00:05. Nếu không có sự kiện invalidation và không kiểm trạng thái mới, RS có thể chấp nhận metadata cũ đến khoảng 10:00:30. Nếu nghiệp vụ yêu cầu thu hồi trong 5 giây, cấu hình này không đạt.

### 17.2. Cache metadata, không cache quyền chung

Không dùng cache `token → canDoEverything=true`. Cache cần phân vùng theo AS/issuer, tenant, introspection-client visibility và token digest an toàn; trên **từng request** cần kiểm expected audience, required scope của operation và quyền trên object.

### 17.3. Thay đổi scope policy tại RS

Nếu đổi route từ `tasks:update` sang `tasks:approve`, phải test Client đang dùng, token còn sống và khả năng rollout. Một policy mới không nên mặc định cho phép scope cũ rộng hơn chỉ để tránh lỗi 403. Khi cần migration:

1. Xác định operation mới và scope mới, chủ sở hữu và mức rủi ro.
2. Cập nhật AS registry/Client registration/consent khi phù hợp.
3. Cập nhật RS mapping theo từng giai đoạn, có số liệu lỗi và canary.
4. Tính thời hạn token cũ, refresh token, introspection cache và khả năng revoke.
5. Gỡ scope cũ khi không còn phụ thuộc được hỗ trợ, không mở cửa hậu vĩnh viễn.

### 17.4. Lỗi AS introspection

Nếu AS timeout và cache đã hết hạn, RS **fail closed**. Không hạ policy “chỉ cần token có dạng opq_” hoặc cho phép endpoint đọc mặc định. Tăng availability bằng AS redundancy, timeout/rate limiting, connection pooling, cache có kiểm soát và monitoring, **không** bằng bỏ authorization.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Một scope `all` cho mọi thao tác | Một Client bị lộ token có quyền rất rộng. | Tách quyền theo hành động và mức rủi ro. |
| Dựa hoàn toàn vào HTTP method | POST approve/export không được phân biệt; GET có thể lộ dữ liệu. | Ánh xạ operation nghiệp vụ cụ thể. |
| Dùng `includes` để so scope | Scope gần giống bị nhận nhầm. | Parse tập scope và exact-match. |
| Dùng `tasks:write` mặc nhiên suy ra mọi quyền | Có thể cho cả xóa, duyệt, export không dự kiến. | Khai báo quan hệ scope rõ và test. |
| Chỉ kiểm `active=true` | Token active nhưng thiếu scope/sai audience vẫn lọt. | Kiểm issuer, audience, thời hạn, scope, object policy. |
| Route mới mặc định public | Endpoint chưa gắn policy bị lộ. | Deny-by-default và CI test policy coverage. |
| Batch chỉ kiểm scope ngoài cùng | Payload chứa action delete trái phép. | Parse/authorize từng action trong batch. |
| GraphQL chỉ kiểm `POST /graphql` | Resolver nhạy cảm không được bảo vệ. | Scope theo field/mutation/resolver. |
| Cập nhật field nhạy cảm qua scope sửa chung | Mass assignment, thay owner/approve trái phép. | Field-level/action-level policy. |
| Cho `403` khi AS lỗi | Che giấu lỗi xác minh; Client khó xử lý. | Phân biệt indeterminate và deny, fail closed. |
| Cache kết luận `allowed` cho mọi object | Rò dữ liệu giữa task hoặc tenant. | Cache metadata có context; kiểm object mỗi request. |
| Token đúng scope nhưng sai audience | Dùng token của API khác. | Bắt buộc expected audience đúng RS. |
| Cho phép refresh tự tăng scope | Tăng quyền ngoài consent/grant. | AS giới hạn refresh theo grant ban đầu. |
| Nhầm Client Credentials với user grant | Gán quyền người dùng cho service. | Service policy theo client/grant, kiểm subject đúng nghĩa. |

## 19. Ma trận kiểm thử scope theo thao tác

Một bộ test hữu ích phải đo **cấp scope tại AS** và **thực thi tại RS**, gồm cả trường hợp token đúng nhưng request thiếu quyền.

| Kịch bản | Token/request | Kỳ vọng |
|---|---|---|
| Đọc được phép | `tasks:read`, đúng audience, đọc task được quyền. | `2xx`. |
| Tạo thiếu quyền | Chỉ `tasks:read`, `POST /tasks` cần `tasks:create`. | `403 insufficient_scope`. |
| Sửa thiếu quyền | Chỉ `tasks:create`, `PATCH /tasks/42`. | `403`. |
| Xóa có quyền | Có `tasks:delete`, đúng audience, có quyền xóa object. | Thao tác theo policy. |
| Xóa sai quyền object | Có `tasks:delete` nhưng task thuộc tenant khác. | Từ chối dữ liệu/đối tượng. |
| Phê duyệt không có scope | Có `tasks:update` nhưng `approveTask` cần `tasks:approve`. | `403`. |
| Export thiếu quyền | Có `tasks:read` nhưng policy export cần thêm `tasks:export`. | `403`. |
| ALL-of | Token có một trong hai scope bắt buộc. | Từ chối. |
| ANY-of | Token có một scope hợp lệ trong nhóm thay thế. | Có thể đạt điều kiện scope, vẫn kiểm object. |
| Substring | Token `tasks:read-all`, yêu cầu `tasks:read`. | Không tự khớp. |
| Scope chưa biết | Client yêu cầu `tasks:superadmin`. | AS từ chối hoặc không cấp; không được cấp quyền trái policy. |
| Scope không được đăng ký | Client chỉ được `tasks:read` nhưng xin `tasks:delete`. | AS không cấp `tasks:delete`. |
| Scope cấp tập con | Xin read+update, AS chỉ cấp read. | Token response phản ánh scope thực cấp; RS không cho update. |
| Sai audience | Token `aud=billing-api` dù có `tasks:read`. | `401 invalid_token` ở Tasks API. |
| Sai issuer | Token từ AS không tin cậy. | `401`. |
| Token đã revoke | Introspection trả `active=false`. | `401`. |
| Introspection lỗi | Timeout/5xx, cache miss. | Fail closed, lỗi dịch vụ phù hợp. |
| Cache đã hết hạn | Cache metadata active quá TTL. | Không dùng lại để cho phép. |
| Cache từ tenant khác | Scope giống nhau, AS/tenant khác. | Từ chối vì trust binding. |
| Bulk update+delete | Token chỉ có `tasks:update`. | Không được xóa; atomic batch fail hoặc kết quả partial theo contract. |
| GraphQL mutation | Mutation chứa `deleteTask` nhưng token chỉ có read. | Resolver từ chối. |
| Field-level | PATCH sửa `owner_id`, token chỉ `tasks:update`. | Từ chối nếu policy cần `tasks:assign`. |
| RPC privileged | `ApproveTask` gRPC, scope thiếu `tasks:approve`. | Từ chối. |
| Permission service outage | Token đủ scope nhưng không kiểm được quyền object. | Fail closed, không tự `PERMIT`. |
| JWT so sánh | JWT chữ ký sai nhưng payload chứa `tasks:delete`. | Từ chối, không tin claims chưa xác minh. |

**Test không chỉ nhìn 200/403:** nên kiểm danh sách operation policy bao phủ hết endpoint, kiểm trường nhạy cảm, và xác nhận không có thay đổi dữ liệu khi request bị từ chối. Với async job, cần kiểm cả **khởi tạo job, thực thi và tải kết quả**, không chỉ một endpoint ban đầu.

## 20. Case study: scope cho hệ thống quản lý công việc

### 20.1. Bối cảnh

Một nền tảng có:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Client web `tasks-web` dùng Authorization Code + PKCE.
- Client `report-worker` dùng Client Credentials.
- AS phát opaque access token; Tasks RS introspect token qua RFC 7662.

Các thao tác được bảo vệ:

| Operation | Scope yêu cầu | Kiểm tra bổ sung |
|---|---|---|
| `listTasks` | `tasks:read` | Lọc project/tenant. |
| `createTask` | `tasks:create` | Có quyền tạo trong project. |
| `updateTask` | `tasks:update` | Có quyền sửa task. |
| `assignTask` | `tasks:assign` | Có quyền giao việc và người nhận hợp lệ. |
| `approveTask` | `tasks:approve` | Phê duyệt theo workflow và separation of duties. |
| `deleteTask` | `tasks:delete` | Có quyền xóa, audit. |
| `exportTasks` | `tasks:read` + `tasks:export` theo policy ví dụ | Chỉ xuất tập dữ liệu được phép. |

### 20.2. Hai token minh họa

AS cấp:

```text
Token A:
  client=tasks-web
  sub=user-42
  aud=https://tasks-api.example.com
  scope="tasks:read tasks:update"
  active=true

Token B:
  client=report-worker
  aud=https://tasks-api.example.com
  scope="tasks:read"
  active=true
```

**Request 1:** Token A gọi `GET /tasks` và chỉ thấy task thuộc dự án của user-42. RS kiểm `tasks:read`, đúng audience, và lọc quyền trên dữ liệu. Kết quả có thể `200`.

**Request 2:** Token A gọi `DELETE /tasks/42`. Token đang hoạt động và đúng audience nhưng thiếu `tasks:delete`. RS trả `403 insufficient_scope`, **không xóa dữ liệu**.

**Request 3:** Token A gọi `PATCH /tasks/42` đổi `owner_id`. Token có `tasks:update` nhưng thao tác gán người phụ trách cần `tasks:assign`. RS kiểm nội dung payload và từ chối theo field-level policy; không xem mọi PATCH là một quyền giống nhau.

**Request 4:** Token B gọi `POST /tasks`. `report-worker` chỉ được cấp `tasks:read`, không có `tasks:create`. RS từ chối; việc service dùng Client Credentials không tự cấp toàn bộ quyền.

**Request 5:** Client gửi Token A tới Billing RS. `active=true` không đủ; `aud` chỉ Tasks API. Billing RS trả `401` do sai audience.

### 20.3. Khi scope cần thay đổi

Đội sản phẩm muốn tách `tasks:update` thành `tasks:update-text` và `tasks:assign`:

1. Định nghĩa rõ thao tác nào cần quyền mới, giữ policy đối tượng.
2. Cập nhật AS registry và đăng ký Client, quy trình consent nếu cần.
3. Cập nhật mapping API và test các token cũ còn hạn.
4. Nếu phải tương thích, khai báo thời gian và phạm vi chấp nhận scope cũ rõ ràng; không mặc định scope cũ mở thêm đặc quyền.
5. Theo dõi lượng Client dùng policy cũ, thời hạn token và cache; dọn khi hết cửa sổ hỗ trợ.

### 20.4. Chỉ số cần theo dõi

- Số request theo **operation ID** và kết quả `PERMIT`/`DENY_INSUFFICIENT_SCOPE`/`DENY_RESOURCE_POLICY`.
- Tỷ lệ `401` vì inactive/issuer/audience, `403` vì scope và quyền trên tài nguyên.
- Số lần AS từ chối `invalid_scope`/scope chưa đăng ký hoặc chỉ cấp tập con.
- Tỷ lệ route thiếu scope policy, thay đổi sau khi deploy.
- Độ trễ introspection p95/p99, cache hit/miss và tỷ lệ timeout.
- Thời gian AS thu hồi token đến khi RS ngừng chấp nhận; lỗi invalidation.
- Các lần gọi bulk/export/approve và kết quả audit ở mức metadata an toàn.

Không ghi raw access token, refresh token, Client secret hoặc toàn bộ introspection response vào log. Dùng request ID, operation ID và reason code đã chuẩn hóa; hạn chế dữ liệu định danh nhạy cảm.

## 21. Câu hỏi tự kiểm tra

**1.** Token có `active=true`, `aud=tasks-api` và `scope=tasks:read`. Client gọi `DELETE /tasks/42`. Kết luận?  
**Trả lời:** Không đủ scope xóa. RS từ chối thao tác, thường `403 insufficient_scope`, và không thực hiện xóa.

**2.** Token có `tasks:delete` nhưng user không có quyền xóa task trong dự án B. Có cho xóa không?  
**Trả lời:** Không. Scope là điều kiện cần cho loại hành động; quyền object/tenant vẫn phải được kiểm riêng.

**3.** Token có scope `tasks:read-all`. Endpoint yêu cầu `tasks:read`. Có thể dùng `string.includes` để cho qua không?  
**Trả lời:** Không. Phải so khớp phần tử scope chính xác; quan hệ bao hàm (nếu có) phải được định nghĩa rõ trong policy.

**4.** Một request bulk chứa update và delete nhưng token chỉ có `tasks:update`. Nên xử lý thế nào?  
**Trả lời:** Không được xóa. Nếu API atomic, từ chối toàn bộ batch trước khi ghi. Nếu API cho partial results, phải quyết định riêng từng item theo contract và tránh tiết lộ dữ liệu ngoài quyền.

**5.** GraphQL dùng một URL `POST /graphql`. Có cần kiểm scope ở từng mutation không?  
**Trả lời:** Có. Scope phải gắn với resolver/field/hành động thực thi, không chỉ phương thức POST chung.

**6.** AS trả `active=true` nhưng không có `scope`, trong khi API bắt buộc `tasks:update`. Có thể giả định token có mọi scope không?  
**Trả lời:** Không. Thiếu metadata bắt buộc theo hợp đồng là điều kiện không đạt xác minh/authorization; fail closed và xử lý sai tích hợp.

**7.** AS timeout và cache introspection không còn hiệu lực. RS có được bỏ qua scope để tránh lỗi cho người dùng không?  
**Trả lời:** Không. RS chưa có bằng chứng token đáng tin nên phải fail closed, thường trả lỗi dịch vụ phù hợp và báo sự cố.

**8.** Client có refresh token của grant chỉ cho `tasks:read`. Có thể yêu cầu refresh thành `tasks:delete` không?  
**Trả lời:** Không được tự tăng scope ngoài phạm vi grant ban đầu; cần một luồng cấp quyền mới với AS nếu chính sách cho phép.

## 22. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope, granted scope, authorization grants và token response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): gửi Bearer access token, lỗi `invalid_token` và `insufficient_scope` tại RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, `aud` và metadata xác minh opaque token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước khi hết hạn và tác động tới kiểm tra quyền.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience đích.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): scope/claims trong JWT access token và kiểm tra profile.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): trao đổi token được AS phê duyệt cho downstream API khi cần.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành an toàn về cấp quyền, bearer token và refresh token.

**Kết luận:** Scope theo thao tác là **hợp đồng giữa Authorization Server, Client và Resource Server về những loại hành động mà access token được phép dùng**. AS chỉ cấp scope đã được phê duyệt; RS lấy granted scope của opaque token qua introspection đáng tin rồi ánh xạ với **operation thực sự được thực thi**, kể cả bulk, GraphQL, field-level và async job. Quyết định cho phép còn đòi **đúng audience, chưa hết hạn/thu hồi và đủ quyền trên từng tài nguyên**. So khớp scope chính xác, deny-by-default, cache có giới hạn và fail-closed khi lỗi là nền tảng để scope theo thao tác thực sự bảo vệ API.
