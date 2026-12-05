# Xác minh scope hiệu lực của opaque access token tại Resource Server

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích **scope** trong OAuth 2.0 là một cách mô tả phạm vi quyền đã được cấp cho access token, và phân biệt **scope Client yêu cầu**, **scope Authorization Server (AS) cấp**, **scope AS trả về khi introspect** với **quyền thực tế của một request**.
- Xác minh **scope hiệu lực** khi Resource Server (RS) nhận **opaque Bearer access token**, trên cơ sở kết quả **token introspection** theo RFC 7662 cùng các ràng buộc về trạng thái, audience và thời hạn.
- Đọc chính xác chuỗi scope cách nhau bằng dấu cách, so khớp **chính xác từng scope token**, tránh lỗi so sánh chuỗi con, nhầm chữ hoa/chữ thường hoặc tự ngầm cấp quyền cao hơn.
- Thiết kế chính sách scope theo endpoint, phương thức HTTP, thao tác và quan hệ **AND/OR**, đồng thời duy trì kiểm tra quyền nghiệp vụ đối với từng đối tượng dữ liệu.
- Phân biệt tình huống **token không hợp lệ (401)**, **token hợp lệ nhưng không đủ scope (403)** và **không xác minh được do AS lỗi (503)**.
- Hiểu ảnh hưởng của thay đổi quyền, thu hồi, thời hạn token, introspection cache và lỗi hệ thống tới việc xác minh scope trên các RS phân tán.

## 1. Scope hiệu lực nghĩa là gì?

Trong OAuth 2.0, **scope** là tập định danh quyền giúp Client và hệ thống ủy quyền mô tả **phạm vi truy cập** mà access token được phép thực hiện. Các tên như `orders:read`, `orders:write`, `invoice:send` chỉ là **ví dụ do một hệ thống định nghĩa**, không phải bộ tên scope phổ quát do OAuth 2.0 chuẩn hóa.

Trong chương **Token validation**, “**xác minh scope hiệu lực**” nghĩa là RS kiểm tra **quyền đã được xác minh và có giá trị áp dụng với token/request hiện tại**, chứ **không** tin những scope do Client tự khai trong request API.

Cần phân biệt ba lớp:

1. **Token validity:** token thực sự tồn tại, **đang hoạt động**, còn trong thời gian được phép và đến từ nguồn tin cậy.
2. **Token authorization context:** token dành cho **RS hiện tại (audience)** và mang **các scope cần thiết**.
3. **Business authorization:** Client/chủ thể được phép thực hiện hành động đối với **tài nguyên cụ thể**, có thể phụ thuộc tenant, chủ sở hữu, trạng thái dữ liệu hoặc quy tắc tổ chức.

Một token có scope `orders:read` không nhất thiết cho phép đọc **mọi đơn hàng**. Tương tự, một token có scope `orders:write` không đương nhiên được dùng tại một API khác như `payments-api`.

Ta có thể biểu diễn điều kiện truy cập tổng quát:

~~~text
Allowed(request)
  = TokenIsTrustedAndActive
    AND TimeAndTokenBindingValid
    AND AudienceMatchesThisResourceServer
    AND RequiredScopesSatisfied
    AND BusinessPolicyAllowsActionOnTarget
~~~

Biểu thức này mô tả **các điều kiện cùng cần thỏa mãn**, không phải thuật toán bắt buộc của RFC. Tùy hệ thống, có thể cần thêm ràng buộc xác thực bên gửi (ví dụ mTLS-bound token), tenant, chính sách rủi ro hoặc điều kiện phiên.

## 2. Scope được hình thành và biến đổi ở đâu?

Từ lúc Client xin token đến lúc RS cho phép API request, có nhiều giá trị scope có thể xuất hiện:

| Bối cảnh | Giá trị minh họa | Ai kiểm soát? | RS có được coi là quyền đã cấp? |
|---|---|---|---|
| **Scope Client yêu cầu** tại authorization/token endpoint | `orders:read orders:delete` | Client đề xuất; AS đánh giá. | **Không.** Đó mới là yêu cầu. |
| **Scope AS quyết định cấp** | `orders:read` | AS theo quyền Client/chủ thể, grant, resource, chính sách. | Có, khi nhận bằng chứng đáng tin theo hợp đồng. |
| **Scope trong token response** | `scope: "orders:read"` | AS thông báo cho Client. | Client được biết phạm vi, nhưng **không phải nguồn để RS tin** nếu Client tự chuyển tiếp. |
| **Scope trong introspection response** | `scope: "orders:read"` | AS trả về cho RS đã được phép introspect. | **Có thể dùng** sau khi xác minh phản hồi và ngữ cảnh tin cậy. |
| **Scope do Client tự gửi kèm API request** | `X-Scope: orders:delete` | Client tự đặt. | **Không.** Không phải bằng chứng cấp quyền. |
| **Scope endpoint yêu cầu** | `orders:delete` | Chính sách tại RS/API. | Dùng làm tiêu chí so sánh, không phải scope được cấp. |

**Điểm cần nhớ:** Scope Client **xin** không đồng nghĩa scope AS **cấp**. Scope AS đã cấp cũng không đủ nếu token sai audience, đã bị thu hồi hoặc request không vượt qua phân quyền đối tượng.

### Ví dụ AS giảm phạm vi yêu cầu

Client muốn:

~~~text
scope = "orders:read orders:write"
~~~

AS có thể cấp ít quyền hơn theo chính sách:

~~~json
{
  "access_token": "opq_q7K3vN2wD8fA9zR6",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Client **không được** suy ra token có `orders:write` chỉ vì nó đã yêu cầu. Ở Resource Server, một kết quả introspection đáng tin có thể trả:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Đó mới là thông tin RS dùng để đánh giá quyền trong kiến trúc opaque token này, bên cạnh chính sách của chính RS.

## 3. Luồng xác minh scope từ Client tới Resource Server

Giả sử hệ thống có:

- **Client:** `shopping-web`.
- **Authorization Server:** `auth.example.test`.
- **Resource Server:** `orders-api`.
- **Opaque access token:** chuỗi bí mật mà Client/RS không tự suy luận cấu trúc.
- **Endpoint đọc đơn:** `GET /orders/{id}` yêu cầu `orders:read`.
- **Endpoint hủy đơn:** `DELETE /orders/{id}` yêu cầu `orders:delete`.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)

    C->>AS: Xin token với scope yêu cầu
    AS->>AS: Xác thực/ủy quyền, tính scope được cấp
    AS-->>C: Opaque token + scope được cấp
    C->>RS: GET /orders/123 + Authorization: Bearer token
    RS->>AS: POST /introspect, xác thực RS
    AS-->>RS: active: true, scope: orders:read, aud: orders-api
    RS->>RS: active + audience + scope + quyền đơn hàng
    RS-->>C: 200 nếu mọi điều kiện đạt
    C->>RS: DELETE /orders/123 với cùng token
    RS->>RS: Token active nhưng thiếu orders:delete
    RS-->>C: 403 insufficient_scope
~~~

### Bước 1 — RS trích xuất Bearer access token

Client gọi API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_q7K3vN2wD8fA9zR6
Accept: application/json
~~~

Theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), RS hỗ trợ cơ chế nhận Bearer token qua **Authorization header**. Không dùng token trong query string nếu có thể tránh; không log nguyên văn token và không lấy scope từ các header không tin cậy như `X-User-Scopes`.

**Nhận được token không có nghĩa token hợp lệ**. Opaque token không được RS “decode” để tìm scope; cần nguồn xác minh tin cậy.

### Bước 2 — RS introspect token với AS

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_q7K3vN2wD8fA9zR6&token_type_hint=access_token
~~~

Trong request thực, giá trị token phải được **form URL-encode**; `token_type_hint` là gợi ý tùy chọn. Introspection endpoint phải được bảo vệ, RS được AS xác thực/ủy quyền và trao đổi qua **HTTPS/TLS**.

Đối với một token đang hoạt động, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "shopping-web",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), **`active` là trường bắt buộc** của phản hồi introspection thành công; **`scope` là trường tùy chọn** và nếu có được biểu diễn như **chuỗi các scope cách nhau bằng dấu cách**. Những trường khác như `aud`, `exp`, `sub`, `client_id` cũng có thể vắng mặt hoặc bị giới hạn tùy hợp đồng AS/RS.

Nếu token đã hết hạn, bị thu hồi, không tồn tại hoặc không được AS tiết lộ cho RS, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Khi **`active: false`**, RS phải từ chối token, **không tiếp tục tính scope**. HTTP 200 của introspection chỉ cho biết AS xử lý được truy vấn; không chứng minh token hợp lệ.

### Bước 3 — RS kiểm tra audience, thời hạn và scope

Sau khi có phản hồi **`active: true`** đáng tin, RS đối chiếu:

1. **Audience:** token dành cho `orders-api`. Token có scope `orders:read` nhưng audience `payments-api` vẫn phải bị từ chối tại `orders-api`.
2. **Thời hạn:** token chưa hết hạn; nếu có `exp`, RS không cho kết quả cache kéo dài qua mốc này.
3. **Scope bắt buộc:** endpoint `GET /orders/123` cần `orders:read`; tập scope được cấp phải chứa **chính xác** tên này.
4. **Chủ thể và quyền nghiệp vụ:** `user-42` có được đọc đơn hàng 123 không?

**Scope là điều kiện cần, không phải thay thế phân quyền tài nguyên.** Một token có `orders:read` của user-42 không đồng nghĩa được đọc đơn hàng của user-99.

## 4. Đọc và so khớp chuỗi scope chính xác

### 4.1. Scope không phải chuỗi con

Theo [RFC 6749, mục 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), giá trị `scope` là danh sách các **scope-token** phân tách bằng ký tự **SPACE**; từng token có tính **phân biệt chữ hoa/chữ thường (case-sensitive)**.

Ví dụ:

~~~text
scope = "orders:read orders:write profile:read"
~~~

Tập quyền tương ứng:

~~~text
{
  "orders:read",
  "orders:write",
  "profile:read"
}
~~~

Đúng:

~~~text
hasScope("orders:read") === true
hasScope("orders:delete") === false
~~~

**Sai nghiêm trọng:**

~~~javascript
// Không làm như vậy: kiểm tra chuỗi con có thể khớp nhầm scope!
if (scopeString.includes("admin")) {
  allowAdminAction();
}
~~~

Ví dụ `scopeString = "not-admin"` cũng chứa chuỗi `"admin"` dù **không có scope `admin`**. Tương tự, tìm `"orders:read"` trong `"orders:read:any"` là một khớp chuỗi con, **không phải trùng scope-token**.

### 4.2. Các quy tắc cần giữ nguyên

| Trường hợp | Kết luận theo so khớp chính xác |
|---|---|
| Scope được cấp `orders:read`, yêu cầu `orders:read`. | Đạt. |
| Scope được cấp `orders:read:any`, yêu cầu `orders:read`. | **Không đạt**, trừ khi có chính sách phân cấp được khai báo riêng. |
| Scope được cấp `Orders:Read`, yêu cầu `orders:read`. | **Không đạt** do khác chữ hoa/chữ thường. |
| Scope được cấp `orders:read profile:read`, yêu cầu `profile:read`. | Đạt. |
| Scope được cấp `orders:write`, yêu cầu `orders:read`. | **Không mặc định đạt**; `write` không tự bao hàm `read`. |
| Scope được cấp `orders:*`, yêu cầu `orders:delete`. | **Không mặc định đạt**; ký tự `*` không có ngữ nghĩa wildcard chung của OAuth. |
| Scope được cấp `orders:read-archive`, yêu cầu `orders:read`. | Không đạt. |
| Scope được cấp `orders:read`, yêu cầu `orders:write`. | Không đạt. |

**Không có hệ thống phân cấp tên scope bắt buộc trong OAuth.** Muốn `orders:admin` bao hàm các thao tác khác hoặc `orders:write` bao hàm `orders:read`, hệ thống phải định nghĩa, kiểm tra và quản trị **quan hệ quyền** đó như một chính sách rõ ràng; tránh suy ra chỉ từ tên chuỗi.

### 4.3. Ví dụ hàm parse scope bằng TypeScript

Đoạn mã sau minh họa cách nhận scope từ một **introspection response đã được xác minh**. Nó không tự gọi AS và không phải một middleware hoàn chỉnh:

~~~typescript
// Theo RFC 6749: scope-token là các ký tự ASCII hợp lệ,
// cách nhau bằng một ký tự SPACE. Không ép kiểu hay toLowerCase.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("missing_or_invalid_scope_metadata");
  }

  const tokens = raw.split(" ");
  if (tokens.some((s) => s.length === 0 || !SCOPE_TOKEN.test(s))) {
    throw new Error("malformed_scope_metadata");
  }
  return new Set(tokens);
}

function hasAllScopes(
  granted: ReadonlySet<string>,
  required: readonly string[]
): boolean {
  return required.every((scope) => granted.has(scope));
}

function hasAnyScope(
  granted: ReadonlySet<string>,
  alternatives: readonly string[]
): boolean {
  return alternatives.some((scope) => granted.has(scope));
}

const granted = parseScopeSet("orders:read profile:read");
console.log(hasAllScopes(granted, ["orders:read"])); // true
console.log(hasAnyScope(granted, ["orders:delete", "orders:write"])); // false
~~~

Hàm dùng **kiểm tra exact match**, không đổi chữ hoa/chữ thường. Quy tắc từ RFC cho phép một số ký tự ASCII nhất định và không cho phép SPACE nằm trong tên một scope-token. Trong sản phẩm, chỉ sử dụng các **tên scope đã đăng ký/được phê duyệt**, tránh coi mọi tên hợp lệ về cú pháp là quyền thực sự có ý nghĩa.

Nếu `scope` bị thiếu, sai kiểu hoặc không đúng hợp đồng AS, **endpoint yêu cầu scope phải từ chối request** hoặc đi theo cơ chế ràng buộc tin cậy khác đã được thiết kế. Đoạn mã trên cố ý báo lỗi để buộc caller xử lý rõ ràng; **không được bắt lỗi parse rồi mặc định cấp mọi quyền**.

### 4.4. Scope dạng mảng có được không?

Trong **RFC 7662**, trường `scope` được định nghĩa dưới dạng **string**. Một số AS, gateway hoặc framework có thể cung cấp claim `scp` là mảng hoặc một dạng ánh xạ khác. Đó là **hợp đồng sản phẩm/profile**, không được nhầm với kiểu dữ liệu chuẩn của `scope` trong introspection.

Nếu RS cần hỗ trợ `scp` hoặc metadata mở rộng:

- Xác định rõ **AS/issuer và profile nào** được phép dùng cấu trúc đó.
- Chỉ chuyển đổi bằng **adapter đáng tin**, có kiểm tra schema và giới hạn quyền.
- Không gộp tùy ý `scope`, `scp` và header do Client tự khai để có tập quyền “lớn nhất”.
- Nếu hai nguồn dữ liệu mâu thuẫn, áp dụng chính sách an toàn đã định nghĩa và điều tra; không mặc định lấy tập hợp quyền.

## 5. Định nghĩa scope bắt buộc cho endpoint

Resource Server phải có **chính sách riêng** ánh xạ route/hành động tới scope bắt buộc, độc lập với scope mà Client đề nghị.

Ví dụ:

| API | Scope yêu cầu | Điều kiện bổ sung |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Chủ thể có quyền xem đơn hàng cụ thể. |
| `POST /orders` | `orders:create` | Chủ thể được tạo đơn trong tenant hiện tại. |
| `PATCH /orders/{id}` | `orders:update` | Chủ thể có quyền sửa, đơn đang ở trạng thái cho phép. |
| `DELETE /orders/{id}` | `orders:delete` | Chủ thể được phép hủy/xóa theo chính sách. |
| `GET /orders/{id}/audit` | `orders:audit:read` | Vai trò nội bộ, tenant và cấp quyền audit phù hợp. |

Những tên scope trên là **đề xuất cho hệ thống ví dụ**, không phải danh sách scope chuẩn của OAuth 2.0.

### 5.1. Yêu cầu đồng thời nhiều scope (AND)

Giả sử một API báo cáo nhạy cảm cần **`orders:read` VÀ `reports:export`**. Nếu chỉ có một scope, request phải bị từ chối:

~~~text
requiredAll = ["orders:read", "reports:export"]
granted     = ["orders:read"]

requiredAll.every(scope => granted.includes(scope)) // false
~~~

Nếu dùng mảng `granted` trong minh họa, đó là **mảng sau khi đã parse** từ chuỗi introspection tin cậy, không phải trực tiếp từ input Client.

### 5.2. Chấp nhận một trong nhiều scope (OR)

Một API có thể chấp nhận **`orders:read` HOẶC `orders:read:all`** theo chính sách:

~~~text
requiredAny = ["orders:read", "orders:read:all"]
granted     = ["orders:read:all"]

Một trong hai scope xuất hiện => đạt điều kiện scope
~~~

Đây là **quy tắc OR được chủ động cấu hình**. Không suy luận rằng tên có hậu tố `:all` tự bao hàm các scope khác.

### 5.3. Chính sách phức hợp

Một endpoint có thể dùng biểu thức:

~~~text
scopePolicy =
    has("orders:read")
    AND (
        has("orders:export")
        OR has("orders:admin")
    )
~~~

Bên cạnh chính sách scope, RS vẫn phải kiểm tra **audience, tenant, vai trò/quyền truy cập đối tượng**, và mọi ràng buộc dữ liệu liên quan.

**Không nên để Client tự chọn `requiredScope` hoặc `resourceOwnerId` tin cậy.** Tên scope bắt buộc đến từ cấu hình endpoint/policy của RS, còn quyền trên đối tượng phải được xác minh bằng nguồn tin cậy.

## 6. “Scope được cấp” và “scope hiệu lực hiện tại” có thể khác nhau

Một sai lầm phổ biến là nghĩ rằng nếu token ban đầu được cấp `orders:write`, quyền đó sẽ luôn có hiệu lực cho đến khi token tự hết hạn, **bất kể chính sách hoặc quyền người dùng thay đổi**. Điều này phụ thuộc thiết kế của AS/RS.

Có ít nhất hai mô hình:

| Mô hình | Khi quyền ở hệ thống thay đổi | Điều RS có thể quan sát |
|---|---|---|
| **Scope được cố định lúc phát hành (snapshot)** | Token đã cấp có thể vẫn mang các scope ban đầu, cho tới khi hết hạn hoặc AS thu hồi token/phiên. | Nếu introspection vẫn trả scope cũ và `active: true`, RS cần cơ chế revocation/phiên/chính sách bổ sung để áp dụng thu hồi quyền. |
| **Scope được đánh giá lại theo chính sách AS** | AS có thể thu hẹp scope trả về hoặc làm token inactive khi quyền bị gỡ. | RS có thể thấy scope đã giảm hoặc `active: false` **khi introspect lại**. |

**RFC 7662 không tự quy định AS luôn tính lại quyền hiện tại từ cơ sở dữ liệu nghiệp vụ ở mỗi lần introspection.** Do đó, khi tổ chức nói “scope hiệu lực”, phải xác định rõ **nguồn có thẩm quyền** và **thời gian thay đổi quyền có hiệu lực**.

Ví dụ người quản trị thu hồi quyền `orders:delete` của user-42:

- Nếu AS **chủ động thu hồi token**, introspection mới có thể trả `active: false`.
- Nếu AS **giảm scope hiện hành**, introspection mới có thể trả `scope: "orders:read"`.
- Nếu AS **chỉ lưu snapshot**, token cũ có thể vẫn được coi là active với `orders:delete`; cần cơ chế thu hồi/token ngắn hạn hoặc kiểm tra quyền nghiệp vụ tại RS.
- Nếu RS có **introspection cache**, phản hồi cũ có thể còn được sử dụng tới lúc cache hết hạn hoặc bị invalidated.

**Không cam kết thu hồi scope “tức thì” chỉ vì hệ thống dùng opaque token.** Phải chứng minh hành vi của AS, thời gian đồng bộ quyền và cache của RS.

### Scope không thay thế quyền người dùng hoặc quyền trên từng object

Giả sử token có `scope: "orders:read"` và audience đúng. Client yêu cầu `GET /orders/123`, nhưng đơn hàng thuộc user-99.

- **Scope:** đạt.
- **Audience:** đạt.
- **Trạng thái token:** có thể active.
- **Quyền sở hữu đơn hàng:** **không đạt**.

RS **phải từ chối**. Đây là tình huống thường dẫn đến lỗi Broken Object Level Authorization (BOLA) khi hệ thống chỉ kiểm tra token/scope mà bỏ qua đối tượng dữ liệu.

Với **client credentials grant**, token thường đại diện cho **workload** chứ không nhất thiết cho người dùng. RS có thể cần dùng `client_id` cùng các ràng buộc tenant và quyền dịch vụ thay vì giả định `sub` luôn là user ID.

## 7. Kiểm tra scope đúng thứ tự cùng các thuộc tính khác

Một pipeline phù hợp cho RS:

~~~mermaid
flowchart TD
    A["Nhận API request"] --> B{"Có đúng Bearer token?"}
    B -->|"Không / sai cú pháp"| C["401 / 400 theo ngữ cảnh"]
    B -->|"Có"| D["Introspect hoặc dùng cache hợp lệ"]
    D --> E{"Kết quả từ AS tin cậy?"}
    E -->|"Không, AS lỗi"| F["503 hoặc lỗi phụ thuộc<br/>Không cấp quyền"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng audience và thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Có metadata scope hợp lệ<br/>cho policy endpoint?"}
    J -->|"Không"| K["Không cấp quyền;<br/>xử lý thiếu metadata"]
    J -->|"Có"| L{"Đủ scope theo AND/OR?"}
    L -->|"Không"| M["403 insufficient_scope"]
    L -->|"Có"| N{"Được phép với đối tượng dữ liệu?"}
    N -->|"Không"| O["403 / 404 theo policy"]
    N -->|"Có"| P["Xử lý request"]
~~~

### Mã giả cho một Resource Server

~~~text
authorize(request, requiredPolicy):
    bearer = extractExactlyOneBearerCredential(request)
    if bearer missing:
        return 401 with WWW-Authenticate: Bearer
    if bearer malformed:
        return 400 invalid_request

    try:
        meta = lookupTrustedIntrospectionCache(bearer, rsContext)
        if meta missing:
            meta = introspectWithConfiguredAS(
                token=bearer,
                rsAuthentication=serverSideCredentials,
                timeout=finiteTimeout
            )
            validateIntrospectionResponse(meta)
            cacheWithApprovedTTL(bearer, rsContext, meta)
    catch AS_failure or malformed_response or network_timeout:
        return 503 Service Unavailable

    if meta.active is not exactly true:
        return 401 invalid_token

    if not hasTrustedAudience(meta, "orders-api"):
        return 401 invalid_token
    if meta.exp exists and now >= meta.exp:
        return 401 invalid_token
    if meta.nbf exists and now < meta.nbf:
        return 401 invalid_token

    try:
        granted = parseCanonicalScopeSet(meta.scope)
    catch missing_scope or malformed_scope:
        return rejectByMandatoryScopePolicy()

    if not evaluateEndpointScopePolicy(requiredPolicy, granted):
        return 403 insufficient_scope

    if not isAllowedOnResource(meta, request.method, request.resourceId):
        return 403 Forbidden

    return continueProcessing()
~~~

Đây là **mã giả**, không phải thư viện hoàn chỉnh. Những điểm cần hiện thực rõ: mapping scope per route, kiểm tra `active` đúng kiểu Boolean, phân tích `aud` theo hợp đồng AS, giới hạn response, xử lý đa issuer/tenant và ràng buộc token với bên gửi nếu có.

Nếu **`scope` vắng mặt nhưng API yêu cầu scope**, RS **không được mặc định cho phép**. Việc trả lỗi 403 do thiếu quyền hoặc báo lỗi hợp đồng AS/RS là quyết định tích hợp cần thống nhất; nếu AS trả metadata **sai kiểu**, nên phân biệt đây là **lỗi xác minh/hợp đồng** thay vì khẳng định token bị thu hồi.

## 8. HTTP 401, 403 và 503: không đánh đồng các nguyên nhân

Theo OAuth 2.0 Bearer Token Usage ([RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)), các trạng thái được phân biệt:

| Trường hợp | Phản hồi RS thường phù hợp | Ý nghĩa |
|---|---|---|
| Thiếu token ở endpoint cần xác thực | **401 Unauthorized**, Bearer challenge. | Client cần access token phù hợp. |
| Introspection trả `active: false` | **401**, thường `invalid_token`. | Token không được chấp nhận. |
| Token active nhưng dành cho audience khác | Thường **401 invalid_token**. | Token không phù hợp RS đang nhận. |
| Token active, đúng audience nhưng thiếu scope yêu cầu | **403 Forbidden**, `insufficient_scope`. | Quyền đã cấp không đáp ứng hành động. |
| Token active và đủ scope nhưng không có quyền với đối tượng cụ thể | **403**, đôi khi **404** theo chính sách. | Lỗi phân quyền nghiệp vụ. |
| Introspection HTTP 401/403 do RS xác thực sai với AS | Lỗi phụ thuộc/cấu hình, có thể **503** cho Client. | **Không kết luận** access token bị thu hồi. |
| Introspection timeout, 429/5xx, JSON sai schema | Lỗi xác minh, có thể **503**. | Không có bằng chứng token đáng tin cậy. |

**Ví dụ Client thiếu scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:delete"
Cache-Control: no-store
~~~

**Ví dụ token inactive:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Ví dụ introspection không khả dụng:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

Body JSON 503 chỉ là **quy ước minh họa của orders-api**, không phải lỗi nội dung bắt buộc của RFC 7662. Trong lỗi trả cho Client, không lộ token, credential RS, tên policy nội bộ nhạy cảm hoặc dữ liệu đối tượng mà Client không được phép xem.

### Client phải phản ứng thế nào?

- Với **401 invalid_token**, ngừng dùng token cũ; có thể xin token mới qua grant phù hợp nếu được phép và giới hạn số lần retry.
- Với **403 insufficient_scope**, **refresh cùng quyền không tự tạo quyền mới**; cần quy trình bổ sung scope hoặc sửa chính sách cấp quyền tại AS khi được phép.
- Với **403/404 nghiệp vụ**, không thử vượt quyền bằng cách đổi ID đối tượng hoặc thêm header scope tự khai.
- Với **503**, áp dụng retry có giới hạn/backoff nếu thao tác an toàn; không kết luận credential Client sai hay token đã bị thu hồi.

## 9. Cache introspection ảnh hưởng đến “scope hiệu lực” thế nào?

Resource Server có thể cache kết quả introspection để giảm số lượt hỏi AS. Tuy nhiên, cache giữ cả **trạng thái active và metadata scope đã quan sát tại thời điểm trước đó**.

Giả sử token được cấp `orders:read orders:delete` và RS cache introspection trong **30 giây**:

| Thời điểm | Tại AS | Tại RS |
|---|---|---|
| **10:00:00** | Token active, có hai scope. | Introspect, cache `active: true` và hai scope đến 10:00:30. |
| **10:00:05** | AS thu hồi `orders:delete` bằng cơ chế giảm scope. | Cache chưa tự đổi theo AS. |
| **10:00:10** | AS đã trả phạm vi mới nếu được hỏi. | RS **có thể vẫn thấy scope cũ**, tùy chính sách cache. |
| **10:00:30** | AS trả scope đã giảm. | Cache hết hạn; RS introspect lại và từ chối thao tác delete. |

Trong ví dụ này, RS có thể tiếp tục xem `orders:delete` là scope được cấp thêm **gần 25 giây** sau khi AS giảm quyền. Nếu AS **thu hồi toàn bộ token**, nó có thể trả `active:false` khi RS hỏi lại.

**TTL cache phải được chọn theo mục tiêu đồng bộ quyền và thu hồi**, không chỉ theo hiệu năng. Nếu một scope có thể bị thu hồi khẩn cấp trong 5 giây, cache 60 giây không đáp ứng mục tiêu mà không có cơ chế invalidation đáng tin.

### Giới hạn TTL cơ bản

Nếu AS cung cấp `exp` đáng tin:

~~~text
remainingTokenLifetime = max(0, exp - currentTime)
positiveCacheTTL = min(configuredMaximumTTL, remainingTokenLifetime)
~~~

- Không cache kết quả `active:true` **qua mốc hết hạn token**.
- Nếu AS không trả `exp`, áp dụng TTL hữu hạn theo hợp đồng; không coi scope còn hiệu lực vô hạn.
- Cache phải được phân tách đúng **AS/issuer, RS, tenant, ngữ cảnh introspection** khi metadata phụ thuộc bên hỏi.
- Khi **policy mapping scope của RS thay đổi**, RS cần đánh giá **policy mới** trên metadata còn hạn, hoặc invalidation quyết định đã cache; không nên cache kết quả `allow=true` bất biến qua đợt thay đổi policy.
- Nếu dùng sự kiện thu hồi/quyền để xóa cache sớm, cần thiết kế xử lý **sự kiện bị mất**, đồng bộ lại và quan sát độ trễ ở instance chậm nhất.
- Không đặt token thô trong cache key có thể lộ qua log/metrics hoặc thông báo lỗi.

### Thiết kế cache cho các endpoint nhạy cảm

Một API có rủi ro cao có thể cần TTL ngắn hơn, introspection ở mỗi request hoặc cơ chế kiểm tra trạng thái bổ sung. Không nên giả định cùng một TTL là phù hợp cho mọi loại thao tác. Thời gian thu hồi quyền ở nhiều vùng còn phụ thuộc **AS replica, gateway, RS instance và cache policy**.

## 10. Khi Authorization Server bị lỗi

**Không thể introspect token** không đồng nghĩa **token không đủ scope** hoặc **token bị thu hồi**.

| Tình huống | RS biết gì? | Hành vi tham khảo |
|---|---|---|
| AS trả `active:true`, scope hợp lệ | Có dữ liệu quyền từ nguồn tin cậy. | Kiểm tra audience/scope/đối tượng. |
| AS trả `active:false` | Token inactive trong ngữ cảnh tra cứu. | 401 invalid_token. |
| AS trả HTTP 401 vì credential introspection RS sai | RS không được phép hỏi; không có kết quả token. | Không cấp quyền; báo lỗi cấu hình/phụ thuộc. |
| AS trả HTTP 200 nhưng `scope` là mảng trái hợp đồng | Metadata không đúng schema chuẩn dự kiến. | Không cấp quyền qua dữ liệu không tin; lỗi tích hợp nếu policy cần scope. |
| AS trả 5xx/timeout, cache còn hạn và hợp lệ | Có thể dùng kết quả đã xác minh trong TTL được phê duyệt. | Kiểm tra lại các điều kiện khác theo policy hiện tại. |
| AS trả 5xx/timeout, cache đã hết hạn | Không còn kết quả đủ tin cậy. | **Fail closed**; có thể trả 503. |

**Fail closed** nghĩa là không cấp quyền khi thiếu xác minh đáng tin. Không có nghĩa mọi lỗi phải trở thành 401; một 503 có thể phản ánh đúng lỗi phụ thuộc mà không khiến Client rơi vào vòng lặp refresh/login.

Các cơ chế vận hành có ích:

1. **Timeout hữu hạn**, giới hạn retry và backoff đối với introspection.
2. **Connection pooling**, giới hạn đồng thời, circuit breaker chống quá tải AS.
3. Metrics phân biệt **token inactive**, **insufficient_scope**, **sai audience**, **lỗi AS** và **lỗi parser**.
4. Kiểm soát việc log/tracing: không ghi Bearer token, Client secret hoặc credential introspection nguyên văn.
5. Kiểm thử khi AS bị phân vùng mạng, AS replica chậm, RS cache vừa hết hạn và policy scope vừa đổi.
6. Nếu phải dùng **cache quá TTL** trong sự cố, cần phê duyệt rủi ro riêng với giới hạn thời gian/endpoint; đây **không phải mặc định an toàn** vì có thể chấp nhận quyền đã bị thu hồi.

## 11. Phân quyền nhiều API, nhiều tenant và các token khác nhau

### 11.1. Audience và scope phải cùng đúng

Một token cấp cho **billing-api** có thể mang scope `invoices:read`. Nếu gửi token đó đến **orders-api**, RS phải từ chối ngay cả khi Client tự gọi đúng route và token vẫn `active:true`.

Trong hệ thống nhiều API, không nên đặt tên scope mơ hồ như `read` hoặc `write` mà thiếu quy tắc ngữ cảnh rõ ràng. Hệ thống có thể quy ước scope theo tài nguyên, ví dụ `orders:read`, `payments:read`, nhưng **tên scope tự nó không thay thế audience**.

### 11.2. Tenant là ranh giới độc lập

Token có `orders:read` không mặc nhiên được xem **tenant B** nếu chủ thể chỉ thuộc **tenant A**. Scope là quyền thao tác ở cấp API; kiểm tra tenant và object phải xuất phát từ metadata/nguồn tin cậy, không từ query parameter do Client tự khai.

Ví dụ:

~~~text
active        = true
aud           = orders-api
scope         = orders:read
principal     = service-inventory-A
allowedTenant = tenant-A

GET /tenants/tenant-B/orders/123
=> Từ chối theo chính sách tenant dù scope hợp lệ.
~~~

### 11.3. Scope của JWT khác gì scope của opaque token?

- Với **opaque access token**, RS thường nhận scope từ **introspection response** đáng tin, có thể là chuỗi theo RFC 7662.
- Với **JWT access token** có chữ ký, RS có thể lấy scope từ claim đã được xác minh, theo **profile token** được AS và RS thống nhất (ví dụ [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)).
- Dù token là loại nào, phải kiểm tra **issuer, audience, thời hạn, quyền** và cơ chế thu hồi theo kiến trúc.
- Nếu RS tự xác minh JWT mà không có trạng thái trực tuyến, việc AS vừa thay đổi scope/thu hồi quyền **không được RS tự động nhận biết** trước hạn token; cần token ngắn hạn, denylist, phiên, sự kiện hoặc introspection khi phù hợp.

**Không dùng ID token để gọi Resource Server thay access token.** ID token dùng cho ngữ cảnh nhận dạng người dùng của OpenID Connect, không tự thay thế quyền API.

## 12. Case study: thay đổi scope của token đang hoạt động

### Yêu cầu

Một doanh nghiệp có hai API:

- `GET /orders/{id}` yêu cầu `orders:read`.
- `DELETE /orders/{id}` yêu cầu `orders:delete`.

Client được cấp opaque access token cho `orders-api` với scope:

~~~text
orders:read orders:delete
~~~

Lúc **14:00:00**, AS trả introspection `active:true` với hai scope. RS cache kết quả trong **20 giây**. Lúc **14:00:03**, quản trị viên gỡ quyền xóa và AS được cấu hình **giảm scope hiệu lực trong introspection** thay vì làm token inactive.

### Dòng thời gian

| Thời điểm | Hành động | Phán quyết có thể xảy ra |
|---|---|---|
| 14:00:00 | RS introspect; cache active + cả hai scope đến 14:00:20. | GET/DELETE có thể vượt qua bước scope, nhưng vẫn cần phân quyền đối tượng. |
| 14:00:03 | AS thay đổi trạng thái quyền, bỏ `orders:delete`. | AS sẵn sàng trả scope giảm khi được hỏi lại, nếu cập nhật đã đồng bộ. |
| 14:00:05 | Client gọi DELETE qua cùng RS, cache còn hạn. | **Có thể** vẫn vượt bước scope từ dữ liệu cũ; rủi ro chấp nhận quyền vừa bị gỡ. |
| 14:00:20 | Cache RS hết hạn. | Introspection mới thấy chỉ còn `orders:read` nếu AS đã cập nhật. |
| 14:00:21 | Client gọi GET. | Đạt bước scope, nếu token còn active và các điều kiện khác đều đạt. |
| 14:00:22 | Client gọi DELETE. | **403 insufficient_scope** do thiếu `orders:delete`. |

**Đánh giá:** Một thiết kế muốn “quyền xóa bị gỡ có hiệu lực trong 5 giây” **không đáp ứng** nếu cache active có TTL 20 giây và không có cơ chế invalidation. Cần chỉnh TTL, thêm thông báo thu hồi đáng tin, kiểm tra quyền hiện hành ở RS hoặc áp dụng chính sách khác được đo kiểm.

### Ma trận kiểm thử

| Đầu vào từ introspection / ngữ cảnh | Kết quả kỳ vọng |
|---|---|
| `active:false`, bất kể scope nào | Từ chối token, thường 401. |
| `active:true`, đúng audience và scope `orders:read`; gọi GET trên đơn được phép | Cho phép. |
| `active:true`, chỉ có `orders:read`; gọi DELETE yêu cầu `orders:delete` | 403 insufficient_scope. |
| `active:true`, scope `orders:read:any`; endpoint yêu cầu `orders:read` | Không khớp theo exact match. |
| `active:true`, scope `Orders:Read`; endpoint yêu cầu `orders:read` | Không khớp do case-sensitive. |
| `active:true`, `aud: ["payments-api"]`; gọi orders-api | Từ chối do sai audience. |
| `active:true`, đủ scope nhưng truy cập dữ liệu tenant khác | Từ chối theo quyền nghiệp vụ. |
| `active:true`, thiếu trường scope tại endpoint yêu cầu `orders:delete` | Không cấp quyền; thiếu metadata bắt buộc theo policy. |
| `active:true`, scope có kiểu mảng thay vì string | Không âm thầm diễn giải rộng quyền; lỗi schema/hợp đồng nếu không có adapter tin cậy. |
| `active:true`, scope chứa tên dài bất thường, dữ liệu không đúng encoding/cú pháp | Validate input, giới hạn kích thước, không cấp quyền do parse lỗi. |
| `active:true` nhưng `exp` đã qua | Từ chối token. |
| AS timeout, không có cache còn hạn | Fail closed; xử lý lỗi phụ thuộc, có thể 503. |
| Cache active có scope cũ trước khi quyền bị gỡ | Chấp nhận tối đa trong cửa sổ rủi ro đã phê duyệt; hết TTL phải kiểm tra lại. |
| RS thay đổi route policy từ read sang write nhưng còn cache metadata active | Áp dụng **policy mới** vào từng request, không tái sử dụng kết quả allow từ policy cũ. |

## 13. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Client xin scope gì thì chắc chắn token có scope đó.” | AS có thể từ chối hoặc cấp scope hẹp hơn; RS chỉ tin dữ liệu được xác minh. |
| “`active:true` nghĩa là có mọi scope.” | Active chỉ nói token đang hoạt động; không quyết định phạm vi hành động. |
| “Chỉ cần `scopeString.includes('read')`.” | So khớp chuỗi con có thể cấp quyền nhầm; phải parse scope-token và so khớp chính xác. |
| “`orders:write` luôn bao hàm `orders:read`.” | Không có quy tắc phân cấp mặc định trong OAuth. |
| “`Orders:Read` và `orders:read` như nhau.” | Scope-token phân biệt chữ hoa/chữ thường. |
| “`scope` trong introspection lúc nào cũng là mảng.” | RFC 7662 định nghĩa **chuỗi** các scope cách nhau bằng dấu cách. |
| “Thiếu trường scope nghĩa là được toàn quyền.” | Scope là optional trong introspection; RS phải có hợp đồng/ràng buộc tin cậy hoặc từ chối endpoint cần scope. |
| “Đúng scope thì được phép với mọi object.” | Quyền dữ liệu, tenant, sở hữu và điều kiện nghiệp vụ vẫn bắt buộc. |
| “Gỡ scope ở AS lập tức được mọi RS biết.” | Còn phụ thuộc cách AS phản ánh thay đổi, cache RS/gateway và đồng bộ nhiều node. |
| “HTTP 401 của introspection nghĩa token inactive.” | Có thể RS xác thực sai với AS; đó là lỗi không xác minh được. |
| “Có thể dùng scope từ header do Client gửi.” | Header tự khai không phải nguồn ủy quyền đáng tin. |
| “JWT mang scope sẽ tự biết quyền bị thu hồi.” | Claim đã ký không cập nhật sau khi phát hành; cần cơ chế trạng thái nếu muốn thu hồi sớm. |

## 14. Câu hỏi tự kiểm tra

1. **Scope hiệu lực** khác **scope Client yêu cầu** như thế nào? Khi nào hai tập có thể khác nhau?
2. AS trả `{"active":true,"scope":"orders:read","aud":["orders-api"]}`. Client gọi `DELETE /orders/123` yêu cầu `orders:delete`. RS trả lỗi gì?
3. Vì sao `scopeString.includes("admin")` là cách kiểm tra quyền nguy hiểm?
4. `orders:read:any` có tự động thỏa mãn scope `orders:read` không? Nếu muốn phân cấp quyền, hệ thống phải làm gì?
5. Scope có phân biệt chữ hoa/chữ thường không? Vì sao parser không nên tự `toLowerCase()`?
6. `active:true` nhưng audience là `payments-api`: `orders-api` phải hành xử thế nào dù scope trông đúng?
7. Tại sao scope `orders:read` vẫn không cho phép đọc đơn hàng của một tenant khác?
8. AS giảm scope của token lúc 14:00:03, RS cache metadata trước đó đến 14:00:20. Rủi ro xảy ra trong khoảng này là gì?
9. Nếu AS không trả scope nhưng API bắt buộc `orders:delete`, RS được phép suy rằng token có quyền không?
10. Phân biệt kết quả HTTP 401 từ **RS khi token inactive** và HTTP 401 từ **introspection endpoint khi credential RS sai**.
11. Kể một tình huống mà điều kiện **AND** giữa hai scope phù hợp hơn điều kiện **OR**.
12. JWT có scope đã ký, còn opaque token được xác minh qua introspection. Khi quyền của chủ thể bị gỡ, vì sao hai kiến trúc có thể nhận biết thay đổi với độ trễ khác nhau?
13. Các điểm nào (AS replica, RS, gateway, cache, policy engine) cần đo khi cam kết “scope bị gỡ sẽ có hiệu lực trên mọi API trong tối đa 5 giây”?

**Ghi nhớ:** **Xác minh scope hiệu lực** là trách nhiệm của Resource Server dựa trên **thông tin được AS xác nhận**, chứ không dựa trên scope Client xin hoặc tự khai. Quyết định cho phép phải đồng thời đáp ứng **token active**, **audience**, **thời hạn**, **scope chính xác** và **phân quyền tài nguyên**. Thay đổi scope chỉ được RS nhận biết theo cơ chế cấp/thu hồi, introspection, cache và đồng bộ đã thiết kế; khi không xác minh được, hệ thống phải xử lý lỗi an toàn thay vì tự cấp quyền.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, mục 3.3 Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
