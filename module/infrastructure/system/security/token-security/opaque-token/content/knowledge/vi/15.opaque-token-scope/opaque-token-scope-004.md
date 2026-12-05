# Scope theo API trong hệ thống opaque access token

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao **scope cần được thiết kế theo API và hành động** thay vì cấp một quyền chung cho mọi dịch vụ.
- Phân biệt **scope** (được làm gì), **audience/resource** (token dành cho API nào), **chủ thể** (ai đang gọi) và **quyền trên đối tượng dữ liệu** (được thao tác trên bản ghi nào).
- Xây dựng **danh mục scope**, ánh xạ các endpoint sang chính sách AND/OR, đồng thời áp dụng nguyên tắc **least privilege** và tránh quyền quá rộng.
- Hiểu cách Client yêu cầu scope, Authorization Server (AS) cấp quyền, còn Resource Server (RS) lấy metadata của **opaque access token** qua **RFC 7662 Token Introspection** để kiểm tra.
- Tránh **cross-API token substitution**: không chấp nhận token được cấp cho API khác, kể cả khi hai API dùng cùng AS hoặc tên scope giống nhau.
- Thiết kế cách dùng scope cho microservices, nhiều tenant, gateway, service-to-service và chuỗi gọi API mà không vô tình chuyển tiếp quyền vượt phạm vi.
- Kiểm thử các nhánh **active/inactive, sai audience, thiếu scope, phân quyền dữ liệu**, cùng ảnh hưởng của thu hồi, thời hạn, introspection cache và lỗi AS.

## 1. Scope theo API giải quyết vấn đề gì?

Trong OAuth 2.0, **scope** diễn tả một hoặc nhiều phạm vi truy cập mà hệ thống ủy quyền cho access token. Nó không phải mật khẩu, không phải tên người dùng, cũng không phải một chứng cứ rằng token luôn còn hiệu lực.

Giả sử một ứng dụng mua sắm dùng ba API:

| API (Resource Server) | Dữ liệu/nghiệp vụ | Một số quyền ví dụ |
|---|---|---|
| **orders-api** | Đơn hàng | `orders:read`, `orders:create`, `orders:cancel` |
| **payments-api** | Thanh toán | `payments:read`, `payments:charge`, `payments:refund` |
| **inventory-api** | Hàng tồn kho | `inventory:read`, `inventory:adjust` |

Nếu hệ thống chỉ dùng một scope như `api:all` để gọi mọi API, khi token bị lộ, kẻ tấn công có thể thử nhiều hành động không cần thiết. Nếu mỗi API và hành động có scope riêng, AS có thể chỉ cấp **quyền nhỏ nhất phù hợp nhu cầu của Client**.

Ví dụ một giao diện chỉ hiển thị đơn hàng nên được cấp token cho **orders-api** có `orders:read`, thay vì có thêm `payments:refund` hoặc `inventory:adjust`.

**Scope theo API** là cách tổ chức, đặt tên và kiểm tra các quyền phù hợp với **ranh giới Resource Server và chức năng được bảo vệ**. Đây là **quy ước thiết kế của sản phẩm**: OAuth 2.0 định nghĩa cơ chế scope, nhưng **không quy định** tên cụ thể như `orders:read`.

### Bốn câu hỏi khác nhau

Một request được phép hay không cần xem ít nhất bốn phương diện:

| Câu hỏi | Thuộc tính/cơ chế | Ví dụ |
|---|---|---|
| **Token có thật và còn được dùng không?** | `active`, thời hạn, trạng thái thu hồi | AS trả `active: true`. |
| **Token dành cho API nào?** | **Audience/resource** | `aud = ["orders-api"]`. |
| **Token được làm thao tác gì?** | **Scope** | `scope = "orders:read"`. |
| **Chủ thể được thao tác với dữ liệu nào?** | Phân quyền theo chủ thể, tenant, đối tượng, trạng thái | `user-42` chỉ được đọc các đơn hàng mà họ có quyền. |

Không nên gộp tất cả thành kiểm tra `active === true`. Một token **active** có thể hoàn toàn không phù hợp với API hoặc request cụ thể.

## 2. Tư duy least privilege và ranh giới API

Một scope tốt có **phạm vi vừa đủ để diễn tả một nhóm hành động hữu ích** nhưng không cấp quyền quá lớn. Hãy thiết kế từ nhu cầu sử dụng thực tế, không từ sự tiện lợi của việc có một token “làm được tất cả”.

### 2.1. Nguyên tắc khi đặt scope

1. **Gắn với tài nguyên/nghiệp vụ rõ ràng.** Ví dụ `orders:read` dễ quản lý hơn `read` khi nhiều API cùng dùng một AS.
2. **Phân biệt đọc và sửa.** `orders:read` khác `orders:cancel`; xóa/hủy/hoàn tiền có thể cần scope riêng và chính sách chặt hơn.
3. **Không mặc định quyền rộng bao hàm quyền hẹp.** `orders:write` không tự có `orders:read` nếu policy không quy định.
4. **Không dùng wildcard không được định nghĩa.** `orders:*` không có ngữ nghĩa mặc định trong OAuth; nếu tổ chức hỗ trợ thì phải định nghĩa chính xác.
5. **Không coi tên scope là bằng chứng đúng audience.** Tên `orders:read` không tự chứng minh token dành cho orders-api.
6. **Giữ tên ổn định theo hành vi**, không theo URL nội bộ dễ thay đổi. Đổi route `/v1/orders` sang `/v2/orders` không nhất thiết phải đổi scope nếu quyền nghiệp vụ không đổi.
7. **Phân tách quyền nhạy cảm.** `payments:refund` hoặc `inventory:adjust` thường cần quy trình cấp quyền và audit chặt hơn quyền xem thông tin.

### 2.2. Một danh mục scope minh họa

| API | Scope | Hành động cho phép ở cấp API | Điều không tự được cho phép |
|---|---|---|---|
| orders-api | `orders:read` | Đọc thông tin đơn hàng được phép. | Đọc đơn hàng của người khác, thay đổi đơn. |
| orders-api | `orders:create` | Khởi tạo đơn hàng. | Tạo đơn cho tenant không được cấp quyền. |
| orders-api | `orders:cancel` | Yêu cầu hủy đơn hàng. | Hủy đơn đã hoàn tất hoặc đơn không thuộc quyền. |
| payments-api | `payments:read` | Xem tình trạng thanh toán được phép. | Xem dữ liệu thẻ/khách hàng không thuộc quyền. |
| payments-api | `payments:charge` | Yêu cầu thu tiền qua quy trình được phê duyệt. | Tự ý chọn số tiền/người nhận không hợp lệ. |
| payments-api | `payments:refund` | Yêu cầu hoàn tiền. | Hoàn tiền vượt hạn mức hoặc bỏ qua bước duyệt. |
| inventory-api | `inventory:read` | Tra cứu tồn kho được phép. | Xem dữ liệu kho của tenant khác. |
| inventory-api | `inventory:adjust` | Điều chỉnh tồn kho theo quy trình. | Sửa một kho không được phân quyền. |

Bảng này là **hợp đồng quyền của hệ thống ví dụ**, không phải danh sách chuẩn RFC. Scope chỉ cho phép **loại hành động**; quy tắc đối tượng, hạn mức, tenant, chủ sở hữu hoặc trạng thái dữ liệu cần được kiểm tra riêng.

## 3. Scope và audience phải kết hợp, không thay thế nhau

Đây là điểm quan trọng nhất của thiết kế scope theo API.

Giả sử AS phát token với metadata:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "client_id": "shopping-web",
  "sub": "user-42"
}
~~~

Token này phù hợp với **orders-api** cho hành động đọc đơn được phép. Nó **không được dùng tại payments-api**, ngay cả khi payments-api có một endpoint đọc và muốn tối ưu bằng cách chấp nhận một scope tên giống `read`.

### 3.1. Hai kiểu lỗi dễ xảy ra

**Lỗi A — Chỉ kiểm tra scope, bỏ qua audience:**

~~~text
Token do AS cấp:
    aud   = orders-api
    scope = orders:read

Request:
    GET /payments/123

RS payments-api chỉ hỏi: "Token active không?"
=> Sai: request phải bị từ chối vì token không dành cho payments-api.
~~~

**Lỗi B — Chỉ kiểm tra audience, bỏ qua scope:**

~~~text
Token do AS cấp:
    aud   = orders-api
    scope = orders:read

Request:
    DELETE /orders/123  (cần orders:cancel)

RS orders-api chỉ hỏi: "Token dành cho orders-api không?"
=> Sai: token không đủ scope cho thao tác hủy.
~~~

**Kết luận:** Audience trả lời **“token dành cho ai?”**; scope trả lời **“token được làm gì?”**. Cả hai đều phải đạt trước khi xét quyền nghiệp vụ.

### 3.2. Resource Indicators theo RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) định nghĩa tham số **`resource`** để Client chỉ định dịch vụ/tài nguyên đích khi xin token, trong các trường hợp AS hỗ trợ.

Ví dụ một confidential client gửi request đến token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

Trong ví dụ này:

- `scope=orders:read` là **quyền được yêu cầu**.
- `resource=https://api.example.test/orders` là **Resource Server được chỉ định** theo cơ chế RFC 8707.
- AS xác thực Client, đánh giá quyền, quyết định phạm vi thực sự được cấp và ràng buộc token với resource/audience thích hợp.
- Cách biểu diễn audience cuối cùng (URI hay định danh logic như `orders-api`) là **hợp đồng AS–RS**, phải được cấu hình tin cậy.

Không phải AS nào cũng hỗ trợ `resource`; một số sản phẩm dùng cơ chế đăng ký audience riêng. **Không coi tham số tự đặt `audience` là thay thế tiêu chuẩn tự động ở mọi hệ thống**. RS phải có quy tắc cụ thể để xác minh audience được cấp.

### 3.3. Một token cho nhiều API có nên dùng không?

Một hệ thống có thể cho phép **một token có nhiều audience**, nhưng điều này mở rộng tập dịch vụ có thể chấp nhận token. Phải đánh giá rủi ro:

| Phương án | Ưu điểm | Rủi ro/đánh đổi |
|---|---|---|
| Token riêng cho từng API, scope hẹp | Giới hạn phạm vi lộ token; dễ áp dụng least privilege và revoke theo API. | Client cần quản lý nhiều token/cache key và xin token phù hợp. |
| Một token có nhiều audience | Có thể giảm số lần xin token khi nghiệp vụ thực sự cần nhiều API. | Token bị lộ có thể được dùng ở nhiều RS; cần policy rõ cho từng audience. |
| Một token “toàn hệ thống” không ràng buộc API | Triển khai ban đầu có vẻ đơn giản. | Nguy cơ token substitution và cấp quyền quá rộng; **không nên dùng làm mặc định**. |

Với hệ thống có các API nhạy cảm khác nhau (ví dụ orders và payments), **ưu tiên token audience-specific, scope-specific**. Nếu sử dụng multi-audience, mỗi RS vẫn kiểm tra **chính nó xuất hiện trong audience hợp lệ** và chỉ nhận các scope thực sự áp dụng cho nó theo hợp đồng.

## 4. Cấp scope theo API: từ Client request đến AS

**Client được phép yêu cầu, AS mới là bên quyết định cấp scope.** Không tin một header hoặc query parameter do Client tự khai như bằng chứng đã được cấp quyền.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Yêu cầu token cho orders-api + orders:read
    AS->>AS: Xác thực grant/Client/chủ thể
    AS->>AS: Đối chiếu quyền tối đa, resource, policy
    AS-->>C: Opaque access token (scope thực cấp)
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: Introspection qua kênh tin cậy
    AS-->>RS: active, aud, scope, sub...
    RS->>RS: Kiểm tra token + endpoint policy + object ACL
    RS-->>C: 200, 401, 403 hoặc lỗi phụ thuộc
~~~

### 4.1. Scope Client yêu cầu có thể bị thu hẹp

Ví dụ Client xin:

~~~text
orders:read orders:cancel
~~~

AS kiểm tra Client và chủ thể chỉ được cấp `orders:read`, rồi trả:

~~~json
{
  "access_token": "opq_Z9mD7xT3vP2kQ8rY",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Với RFC 6749, nếu scope được cấp **khác** scope được yêu cầu, AS phải thông báo scope được cấp trong token response. Client không được nghĩ rằng `orders:cancel` đã được cấp chỉ vì nó xuất hiện ở request ban đầu.

### 4.2. Khác nhau giữa quyền Client và quyền người dùng

Đối với **Authorization Code + PKCE**, scope được cấp có thể phụ thuộc vào Client được đăng ký, người dùng, chấp thuận, chính sách tổ chức và resource được yêu cầu.

Đối với **Client Credentials Grant**, token thường mang quyền của chính **workload/client**, không nhất thiết có người dùng tương tác. Trong trường hợp này:

- `client_id` có thể đại diện cho công việc backend như `inventory-sync`.
- `scope=inventory:read` cho phép loại hành động đọc tồn kho trong phạm vi được cấp.
- RS vẫn phải kiểm tra **tenant, kho hàng cụ thể, điều kiện nghiệp vụ**.
- Không diễn giải `sub` của một client-credentials token là ID của người dùng cuối nếu hợp đồng AS không quy định như vậy.

Một Client có thể có quyền tối đa `orders:read orders:cancel` ở AS, nhưng nên **yêu cầu chỉ `orders:read`** cho nghiệp vụ chỉ xem đơn. Cấp quyền tối đa và yêu cầu quyền tối thiểu là **hai bước riêng** của least privilege.

## 5. Resource Server kiểm tra scope từ opaque token như thế nào?

Opaque access token thường không chứa claim mà RS có thể tự giải mã để tin. RS cần kết quả từ **AS đáng tin** qua [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), hoặc một cơ chế trạng thái tin cậy tương đương.

### 5.1. Request introspection

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_Z9mD7xT3vP2kQ8rY&token_type_hint=access_token
~~~

- **`token`** là tham số bắt buộc; phải form-encode đúng chuẩn khi chứa ký tự đặc biệt.
- **`token_type_hint`** là gợi ý tùy chọn, không làm token tự hợp lệ.
- Credential của RS phải được giữ ở backend; introspection endpoint được xác thực và phân quyền.
- RS chỉ gửi token đến AS đã được **cấu hình tin cậy** qua **TLS**, không gửi đến URL do Client tùy chọn.

### 5.2. Introspection response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Theo RFC 7662:

- **`active`** là trường **bắt buộc**, kiểu Boolean.
- **`scope`** là trường **tùy chọn**, nếu được trả theo chuẩn thì là **chuỗi các scope phân cách bằng khoảng trắng**.
- **`aud`**, `iss`, `exp`, `client_id`, `sub` là metadata tùy chọn; sự hiện diện và nội dung phải theo hợp đồng AS–RS.
- **`active: true`** chỉ cho biết AS coi token đang hoạt động tại thời điểm truy vấn; chưa đủ để cho phép request.

Một token không hoạt động có thể được trả:

~~~json
{"active": false}
~~~

**HTTP 200 của introspection không nói token active**. RS phải đọc đúng Boolean `active`. Nếu AS trả `active: false`, RS từ chối token trước khi xét scope. Nếu AS timeout/5xx/401 do credential RS lỗi thì RS **chưa xác minh được token**, không được tự coi là `active: false` hoặc `active: true`.

### 5.3. Scope của API nào được tin?

Hãy giả sử hệ thống dùng một AS cấp token cho cả orders-api và payments-api. Một RS chỉ được dùng metadata do **AS tin cậy** cung cấp, sau đó **đối chiếu audience của chính mình**.

Ngay cả nếu `scope` chứa `orders:read`, RS **không suy ra audience đúng**. Ngược lại, `aud=["orders-api"]` không cho phép RS bỏ qua scope. Nếu AS không trả trường bắt buộc cho policy, RS cần một ràng buộc tin cậy khác được thiết kế trước hoặc **từ chối truy cập**.

## 6. Ánh xạ endpoint sang scope tại Resource Server

Để giữ chính sách nhất quán, mỗi API nên có một **catalog scope** và một **ma trận route → hành động → scope**.

### 6.1. Ma trận ví dụ cho orders-api

| Endpoint | Scope tối thiểu | Kiểm tra nghiệp vụ bổ sung |
|---|---|---|
| `GET /orders` | `orders:read` | Lọc danh sách theo chủ thể/tenant, không trả mọi đơn. |
| `GET /orders/{id}` | `orders:read` | Chủ thể có quyền xem đơn `id`. |
| `POST /orders` | `orders:create` | Có quyền tạo đơn, tenant và giá trị đầu vào hợp lệ. |
| `PATCH /orders/{id}` | `orders:update` | Chủ thể được sửa, đơn đang ở trạng thái có thể sửa. |
| `POST /orders/{id}/cancel` | `orders:cancel` | Có quyền hủy, đơn chưa giao hoặc thỏa điều kiện hủy. |
| `GET /orders/{id}/audit` | `orders:audit:read` | Chủ thể thuộc nhóm được phép xem audit. |

### 6.2. Ma trận ví dụ cho payments-api

| Endpoint | Scope tối thiểu | Kiểm tra nghiệp vụ bổ sung |
|---|---|---|
| `GET /payments/{id}` | `payments:read` | Chủ thể có quyền đọc thanh toán. |
| `POST /payments/charges` | `payments:charge` | Xác minh số tiền, đích nhận, chống thanh toán trùng. |
| `POST /payments/{id}/refunds` | `payments:refund` | Quyền hoàn tiền, hạn mức, lý do và phê duyệt. |

Các scope trên chỉ là **ví dụ thiết kế**, không phải các tên OAuth bắt buộc. Khi đặt tên cần có **đơn vị sở hữu rõ ràng** (API/team), văn bản quy định ý nghĩa, danh sách Client có thể xin và những luồng cấp quyền được phép.

### 6.3. Policy AND / OR / điều kiện

Một số API có thể đòi nhiều scope:

~~~text
GET /orders/export
    cần orders:read AND reports:export
~~~

Một số khác chấp nhận quyền thay thế:

~~~text
GET /orders/{id}
    chấp nhận orders:read OR orders:read:all
    nhưng vẫn kiểm tra quyền dữ liệu theo profile policy
~~~

Không được suy ra rằng `orders:read:all` tự bao hàm `orders:read` chỉ vì có dấu hai chấm. **OR ở đây là một chính sách được khai báo tường minh**.

Ví dụ cấu hình đọc được bằng máy:

~~~yaml
api: orders-api
policies:
  - route: GET /orders/{id}
    anyScopes: [orders:read, orders:read:all]
    objectCheck: mayReadOrder
  - route: POST /orders/{id}/cancel
    allScopes: [orders:cancel]
    objectCheck: mayCancelOrder
  - route: GET /orders/export
    allScopes: [orders:read, reports:export]
    objectCheck: mayExportOrders
~~~

Đây là **cấu hình minh họa**, không phải YAML của dự án hoặc cú pháp chuẩn OAuth. Trong triển khai thật, cần ràng buộc route đã được chuẩn hóa và bảo đảm middleware áp dụng đúng policy sau khi framework xác định endpoint; không để client chọn `route`, `allScopes` hoặc `objectCheck`.

## 7. So khớp scope chính xác: không dùng chuỗi con

Theo [RFC 6749, mục 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), `scope` là **các scope-token phân cách bằng ký tự SPACE**; mỗi tên scope-token **phân biệt chữ hoa và chữ thường**.

Ví dụ:

~~~text
scope = "orders:read payments:read"
~~~

Đây là **hai scope tách biệt**, không phải một chuỗi quyền có thể dò bằng cách tìm từ khóa.

| Granted scope | Required scope | Kết luận |
|---|---|---|
| `orders:read` | `orders:read` | Đạt. |
| `orders:read:any` | `orders:read` | Không đạt nếu không có policy ánh xạ riêng. |
| `Orders:Read` | `orders:read` | Không đạt: case-sensitive. |
| `orders:write` | `orders:read` | Không mặc định đạt. |
| `payments:refund` | `payments:read` | Không mặc định đạt. |
| `orders:*` | `orders:cancel` | Không mặc định đạt: wildcard không phải ngữ nghĩa chuẩn. |
| `orders:read payments:read` | `payments:read` | Đạt nếu audience cũng đúng. |

**Không được viết:**

~~~javascript
// Sai: "orders:read:any" chứa "orders:read" nhưng không phải scope đó.
if (introspection.scope.includes("orders:read")) {
  authorize();
}
~~~

### Ví dụ TypeScript parse scope theo hợp đồng RFC

~~~typescript
// Theo RFC 6749: scope-token chứa các ký tự ASCII cho phép,
// không chứa SPACE và được phân cách bằng đúng một SPACE.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string") {
    throw new Error("scope_not_a_string");
  }
  if (raw === "") return new Set();

  const items = raw.split(" ");
  if (items.some(s => !s || !SCOPE_TOKEN.test(s))) {
    throw new Error("invalid_scope_format");
  }
  return new Set(items);
}

function satisfiesScopes(
  granted: ReadonlySet<string>,
  allOf: readonly string[] = [],
  anyOf: readonly string[] = []
): boolean {
  const allMatched = allOf.every(s => granted.has(s));
  const anyMatched = anyOf.length === 0 || anyOf.some(s => granted.has(s));
  return allMatched && anyMatched;
}

const scopes = parseScopeSet("orders:read payments:read");
console.log(satisfiesScopes(scopes, ["orders:read"])); // true
console.log(satisfiesScopes(scopes, ["payments:refund"])); // false
console.log(satisfiesScopes(scopes, [], ["orders:cancel", "orders:read"])); // true
~~~

Đoạn mã trên chỉ **phân tích và so sánh dữ liệu scope đã đến từ nguồn tin cậy**, không tự xác minh access token. Chỉ sử dụng các tên scope mà policy của API biết rõ ý nghĩa. **Không ép kiểu**, không `toLowerCase()`, không coi mọi tên scope hợp lệ về cú pháp là một quyền được công nhận.

Nếu `scope` bị thiếu trong introspection response, đó có thể là một response RFC 7662 hợp lệ về mặt cấu trúc vì `scope` tùy chọn. Nhưng một endpoint **bắt buộc scope** không được diễn giải thiếu scope thành “quyền không giới hạn”; phải có hợp đồng/nguồn ràng buộc tin cậy khác hoặc từ chối.

## 8. Pipeline xác minh trước khi xét scope

Việc so khớp tên scope đúng vẫn vô ích nếu token chưa được xác minh. Hãy sắp xếp các lớp quyết định tại RS:

~~~mermaid
flowchart TD
    A["Nhận request tại RS"] --> B{"Bearer token hợp lệ về cú pháp?"}
    B -->|"Không / thiếu"| C["400 / 401 theo ngữ cảnh"]
    B -->|"Có"| D["Đọc introspection cache còn hạn<br/>hoặc hỏi AS"]
    D --> E{"Có kết quả tin cậy?"}
    E -->|"Không"| F["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Audience đúng API này?<br/>Token còn trong thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Scope đáp ứng policy endpoint?"}
    J -->|"Không"| K["403 insufficient_scope<br/>hoặc lỗi metadata phù hợp"]
    J -->|"Có"| L{"Chủ thể/Client có quyền<br/>với tài nguyên cụ thể?"}
    L -->|"Không"| M["403 / 404 theo chính sách"]
    L -->|"Có"| N["Thực thi API"]
~~~

### Mã giả cho orders-api

~~~text
authorize(request, endpointPolicy):
    token = extractExactlyOneBearerToken(request)
    if token missing:
        return 401 with Bearer challenge
    if token syntax invalid:
        return 400 invalid_request

    try:
        info = introspectOrUseApprovedCache(token, trustedAS, rsContext)
        validateIntrospectionSchema(info)
    catch timeout, as_unavailable, invalid_response, as_auth_error:
        return 503 Service Unavailable

    if info.active is not exactly true:
        return 401 invalid_token

    if not trustedAudienceMatches(info.aud, "orders-api"):
        return 401 invalid_token
    if info.exp exists and now >= info.exp:
        return 401 invalid_token

    grantedScopes = parseScopeUnderTrustedContract(info.scope)
    if requiredMetadataMissingOrMalformed(grantedScopes):
        return rejectByAuthorizationMetadataPolicy()

    if not evaluateScopePolicy(grantedScopes, endpointPolicy):
        return 403 insufficient_scope

    principal = resolveTrustedPrincipal(info)
    if not canActOnObject(principal, request.resourceId, endpointPolicy):
        return 403 or 404 according to policy

    return processRequest()
~~~

Đây là **mã giả**, không phải middleware production. Cần bổ sung kiểm tra `nbf` và issuer theo hợp đồng, sender-constrained token nếu có, timeouts, mTLS/TLS, cơ chế nhiều AS và xử lý lỗi parser. Quan trọng nhất: **không dùng scope làm lối tắt thay `active`/audience**.

### Phản hồi HTTP cần phân biệt

Theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

| Tình huống | Phản hồi RS thông dụng | Ý nghĩa cho Client |
|---|---|---|
| Thiếu token | **401** và Bearer challenge phù hợp | Cần có access token. |
| Token không hoạt động/hết hạn/sai audience | **401**, có thể `invalid_token` | Xin token phù hợp nếu được phép; không dùng lại token bị từ chối. |
| Token active nhưng thiếu scope endpoint | **403** `insufficient_scope` | Cần quyền được cấp thêm, không retry vô hạn với cùng token. |
| Token đủ scope nhưng không có quyền đối tượng | **403/404** theo chính sách | Không được phép thực hiện nghiệp vụ. |
| Introspection timeout/5xx/schema sai | Có thể **503** lỗi phụ thuộc | Không có bằng chứng token hợp lệ; không mặc định token bị thu hồi. |

Ví dụ lỗi thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Ví dụ token bị AS coi không hoạt động:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Không đưa token gốc, credential introspection hay thông tin chính sách nội bộ nhạy cảm vào `error_description`, log hoặc query string.

## 9. Scope theo API khi có gateway và microservices

### 9.1. API gateway kiểm tra gì?

Một API gateway có thể nhận Bearer token trước các RS phía sau:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["Gateway"]
    G -->|"orders-api request"| O["Orders RS"]
    G -->|"payments-api request"| P["Payments RS"]
    G -->|"Introspection nếu được cấu hình"| AS["Authorization Server"]
    O -->|"Introspection hoặc identity context tin cậy"| AS
    P -->|"Introspection hoặc identity context tin cậy"| AS
~~~

Cần phân định rõ trách nhiệm:

- **Gateway có thể** xác minh token, audience và scope sơ bộ dựa trên route/API được cấu hình.
- **RS vẫn phải** kiểm tra quyền nghiệp vụ (ví dụ user-42 có quyền hoàn tiền thanh toán 123 không), trừ khi một lớp policy tin cậy khác thực sự đã làm điều đó.
- Nếu gateway chuyển metadata đến RS, kết nối phải được xác thực và bảo vệ; RS không tin header `X-Scopes` hoặc `X-User` mà Client tự gửi vào.
- Cần tránh gateway dùng **audience của gateway** để suy ra mọi API phía sau đều được cấp quyền. Hợp đồng audience phải thể hiện đúng tài nguyên được bảo vệ.
- RS không được tiếp nhận truy cập trực tiếp bỏ qua gateway nếu mô hình tin cậy bắt buộc mọi request đi qua gateway.

### 9.2. Service-to-service: không tự chuyển tiếp token đầu vào

Một request đi qua các dịch vụ:

~~~text
shopping-web --> orders-api --> payments-api
~~~

Token `aud=["orders-api"]`, `scope="orders:read"` được cấp để **shopping-web gọi orders-api**. **orders-api không được đơn giản forward token đó cho payments-api** và mong nó được chấp nhận.

Đối với việc orders-api cần gọi payments-api, cân nhắc:

1. **Client credentials** cho quyền riêng của workload orders-api khi đây là thao tác của dịch vụ, không cần danh tính người dùng cuối.
2. **OAuth 2.0 Token Exchange ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693))** hoặc cơ chế on-behalf-of được AS hỗ trợ khi cần truyền ngữ cảnh ủy quyền người dùng sang một API khác.
3. AS phải kiểm tra quyền, resource đích, actor/delegation và **không cấp scope vượt thẩm quyền** của Client/chủ thể; token mới cần audience dành cho payments-api và scope tối thiểu.

Không phải AS nào cũng hỗ trợ token exchange; đây là **lựa chọn kiến trúc**, không phải yêu cầu bắt buộc của opaque token.

### 9.3. Scope không thay thế tenant isolation

Nếu token có `inventory:read` và audience `inventory-api`:

~~~text
GET /tenants/tenant-B/inventory
~~~

request vẫn phải bị từ chối nếu Client chỉ được truy cập **tenant-A**. Tenant ID ở URL do Client chọn **không phải bằng chứng quyền**. RS phải dùng danh tính/metadata AS đã xác minh hoặc một dịch vụ phân quyền đáng tin để quyết định.

Một thiết kế có thể thêm metadata tenant vào token/introspection response, nhưng cách thực thi tenant isolation cần nhất quán ở cả API, truy vấn database và cache dữ liệu.

## 10. Scope thay đổi trong vòng đời token

Có hai câu hỏi khác nhau:

1. **Token được cấp scope gì ban đầu?**
2. **Tại thời điểm RS xử lý request, quyền đó còn được phép áp dụng không?**

RFC 7662 không buộc mọi AS phải tự tính lại toàn bộ quyền nghiệp vụ mỗi khi introspection. Hai mô hình thường gặp:

| Mô hình | Điều AS trả khi quyền thay đổi | Điều cần lưu ý |
|---|---|---|
| **Scope snapshot khi phát hành** | AS tiếp tục trả scope ban đầu tới khi token hết hạn hoặc bị thu hồi. | Muốn gỡ quyền sớm có thể cần **revoke token/phiên** hoặc kiểm tra quyền hiện tại ở RS. |
| **Scope được tính/giới hạn lại khi introspect** | AS có thể trả scope đã giảm hoặc `active:false`. | RS nhận biết sau lần introspection mới; cache có thể vẫn giữ kết quả cũ. |

Ví dụ lúc **10:00:00** AS xác nhận token:

~~~json
{"active":true,"scope":"orders:read orders:cancel","aud":["orders-api"]}
~~~

Lúc **10:00:05** người quản trị gỡ quyền `orders:cancel`. Nếu AS cập nhật scope trả về còn `orders:read`, một RS introspect **ngay** có thể từ chối thao tác cancel. Nhưng nếu RS đã cache metadata cũ trong 30 giây, nó **có thể** tiếp tục nhìn thấy quyền cancel tới khi cache hết hạn.

### Caching introspection và TTL

Khi AS trả `exp`:

~~~text
remainingLifetime = max(0, exp - now)
positiveCacheTTL  = min(configuredMaxTTL, remainingLifetime)
~~~

Nếu không có `exp`, dùng TTL hữu hạn theo hợp đồng bảo mật với AS. Không cache token active vô thời hạn. Ngoài ra:

- Cache cần phân tách theo **issuer/AS, tenant, Resource Server, ngữ cảnh quyền introspection** khi metadata có thể khác nhau giữa các bên hỏi.
- **Không cache quyết định `allow=true` từ route policy cũ** nếu RS vừa cập nhật policy scope; cần áp dụng chính sách hiện tại vào metadata còn hạn hoặc invalidation phù hợp.
- Cần tính thời gian AS phân phối trạng thái tới các replica, gateway và RS instance; cam kết thu hồi quyền phụ thuộc **nút nhận biết chậm nhất**.
- Không log raw Bearer token hoặc khóa cache có thể lộ token nguyên vẹn.
- Cache `active:false` và cache lỗi AS là hai vấn đề khác nhau; **không gán timeout/5xx thành inactive**.

### Thu hồi và scope hẹp

Khi quyền nhạy cảm như `payments:refund` bị gỡ khẩn cấp, cần quyết định dùng:

- **Thu hồi token** qua cơ chế AS (có thể sử dụng RFC 7009 nếu triển khai).
- **Giảm scope hiệu lực** khi AS hỗ trợ đánh giá lại quyền.
- **Token có thời gian sống ngắn**, giảm cửa sổ lộ quyền.
- **Kiểm tra trạng thái/ACL riêng tại RS** cho giao dịch rủi ro cao, ngay cả khi token có scope.
- **Cache TTL/invalidation** được đo kiểm theo SLO thu hồi.

Opaque token **không bảo đảm thu hồi scope tức thời** chỉ vì có introspection: RS có thể còn cache cũ, AS có thể đồng bộ chậm và hệ thống có thể xảy ra sự cố mạng.

## 11. Chống cấp quyền quá rộng khi vận hành scope

### 11.1. Quy trình quản trị một scope mới

Khi tạo `payments:refund`, nên có bản mô tả gồm:

| Trường quản trị | Nội dung cần ghi |
|---|---|
| **Tên scope** | `payments:refund`, phân biệt chữ hoa/chữ thường. |
| **Owner** | Nhóm phụ trách payments-api và chính sách cấp quyền. |
| **Mục tiêu** | Cho phép khởi tạo yêu cầu hoàn tiền theo quy trình. |
| **Audience hợp lệ** | payments-api (theo ràng buộc AS/RS). |
| **Endpoint/policy** | `POST /payments/{id}/refunds` và các kiểm tra nghiệp vụ. |
| **Client được phép xin** | Danh sách confidential/public clients phù hợp từng grant. |
| **Có yêu cầu chấp thuận/step-up không?** | Theo mức rủi ro và mô hình người dùng. |
| **Thời hạn token, thu hồi, audit** | Chính sách cho hành động nhạy cảm. |
| **Kế hoạch thay đổi** | Phát hành, tài liệu, migrate, deprecate, test và theo dõi. |

**Tên scope càng rõ, khả năng kiểm toán và tránh nhầm quyền giữa các API càng tốt.** Tuy nhiên tránh số lượng scope quá chi tiết đến mức khó quản lý; mỗi scope nên có ý nghĩa nghiệp vụ dễ xác định và một phạm vi cấp quyền hợp lý.

### 11.2. Phiên bản API và scope

Không phải mọi lần tăng version API đều cần scope mới:

- Nếu `GET /v1/orders/{id}` và `GET /v2/orders/{id}` thực hiện cùng hành vi đọc đơn với cùng mức nhạy cảm, có thể cùng dùng `orders:read`.
- Nếu phiên bản mới mở thêm thông tin nhạy cảm, cần xem xét scope mới như `orders:sensitive:read` hoặc policy bổ sung.
- Nếu một scope cũ đã quá rộng, việc đổi nghĩa âm thầm có thể phá vỡ Clients hoặc mở rộng quyền ngoài ý muốn. Nên có kế hoạch migration với giai đoạn chuyển tiếp, AS cấp quyền theo chính sách và RS giám sát việc sử dụng.
- Không dùng `v2` trong tên scope chỉ vì route là `/v2`; chỉ dùng khi khác biệt quyền thực sự cần phân biệt.

### 11.3. Tránh privilege escalation qua scope “admin”

Một token có `orders:admin` có thể được coi là mạnh theo nghĩa sản phẩm, nhưng **OAuth không tự diễn giải quyền phân cấp**. Nếu policy của API cho phép `orders:admin` thay thế `orders:read`, hãy mô tả quy tắc **tường minh**:

~~~text
canReadOrderScope = has("orders:read") OR has("orders:admin")
canCancelOrderScope = has("orders:cancel") OR has("orders:admin")
~~~

Đồng thời phải kiểm tra **ai được xin scope admin**, có cần phê duyệt/step-up hay không, audience và quyền theo đối tượng. Không cấp admin chỉ vì Client tự gửi `scope=orders:admin` trong một token request.

## 12. Xử lý lỗi và khả năng chịu lỗi

Một RS bảo vệ API bằng opaque token phụ thuộc vào việc introspection có thể cung cấp metadata đáng tin. Cần phân biệt:

| Vấn đề | Ví dụ | Hành vi đúng |
|---|---|---|
| Token **inactive** | AS trả HTTP 200, `active:false`. | 401 invalid_token; không cần kiểm tra scope nữa. |
| Token active nhưng **thiếu scope** | `scope="orders:read"`, endpoint đòi `orders:cancel`. | 403 insufficient_scope. |
| Token active nhưng **sai audience** | `aud=["payments-api"]`, request tới orders-api. | Từ chối token cho API hiện tại, thường 401. |
| Token active, scope đúng nhưng **sai tenant/object** | user-42 truy cập đơn hàng của user-99. | 403/404 theo chính sách nghiệp vụ. |
| **Thiếu scope metadata** tại endpoint yêu cầu scope | AS không trả scope; không có ràng buộc tin cậy khác. | Không cấp quyền; phân biệt lỗi policy/hợp đồng với inactive. |
| **AS trả 401/403** do credential RS sai | Endpoint introspection từ chối RS. | Không suy ra token inactive; xử lý cấu hình/phụ thuộc. |
| **AS timeout, 429, 5xx, JSON sai** | Không có trạng thái tin cậy. | Fail closed, có thể trả 503; retry có giới hạn. |

**Không cho phép quyền truy cập chỉ vì AS bị lỗi.** Khi không có kết quả introspection còn hạn và tin cậy, RS nên fail closed. Kết quả cache quá hạn chỉ nên dùng theo một ngoại lệ rủi ro được phê duyệt, giới hạn chặt và quan sát rõ; không phải mặc định an toàn.

Các biện pháp resilience cần xem xét gồm timeout hữu hạn, backoff/jitter, giới hạn retry, connection pooling, circuit breaker, single-flight cho các yêu cầu introspection cùng token và giám sát độ trễ/cửa sổ thu hồi. Chúng giúp bảo vệ hệ thống nhưng **không tự tạo quyền truy cập**.

## 13. Case study: một Client gọi hai API

### Bối cảnh

Ứng dụng **shopping-web** có hai chức năng:

1. Hiển thị lịch sử đơn hàng qua **orders-api**.
2. Hiển thị tình trạng thanh toán qua **payments-api**.

AS hỗ trợ cấp token với resource/audience riêng. Thiết kế được lựa chọn:

| Token | Audience | Scope | Mục đích |
|---|---|---|---|
| **Token O** | orders-api | `orders:read` | Đọc các đơn hàng được phép. |
| **Token P** | payments-api | `payments:read` | Đọc các thanh toán được phép. |

Client quản lý hai token riêng, không gộp thành `scope="orders:read payments:read"` với audience không giới hạn chỉ để tiết kiệm một token request.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api
    participant P as payments-api
    C->>AS: Xin Token O (orders-api, orders:read)
    AS-->>C: Opaque Token O
    C->>AS: Xin Token P (payments-api, payments:read)
    AS-->>C: Opaque Token P
    C->>O: GET /orders + Bearer Token O
    O->>AS: Introspect Token O
    AS-->>O: active=true, aud=orders-api, scope=orders:read
    O-->>C: Danh sách đơn đã phân quyền
    C->>P: GET /payments + Bearer Token P
    P->>AS: Introspect Token P
    AS-->>P: active=true, aud=payments-api, scope=payments:read
    P-->>C: Thanh toán đã phân quyền
    C->>P: GET /payments + Bearer Token O (gửi nhầm)
    P->>AS: Introspect Token O
    AS-->>P: Thông tin được phép hoặc active=false theo policy
    P-->>C: Từ chối vì token không dành cho payments-api
~~~

**Lưu ý:** AS có thể trả `active:false` cho một RS không được phép tra cứu token của API khác, thay vì tiết lộ audience của token. Dù AS xử lý theo cách nào, payments-api **không được cho phép Token O** vì không có bằng chứng token được cấp hợp lệ cho chính payments-api.

### Bài toán thay đổi quyền

Lúc **10:00**, Client có Token O (`orders:read`) và Token P (`payments:read`). Lúc **10:05**, quyền xem thanh toán bị thu hồi.

- AS có thể thu hồi Token P hoặc thay đổi trạng thái/metadata trả về khi introspect Token P.
- Token O cho orders-api **không tự mất hiệu lực** trừ khi chính sách AS/phiên yêu cầu điều đó.
- Nếu payments-api cache kết quả `active:true` của Token P, quyền cũ có thể còn được chấp nhận trong TTL cache cho phép.
- Nếu AS tạm không khả dụng khi cache hết hạn, payments-api không được cho qua theo giả định “token cũ chắc còn hợp lệ”.
- Với hành động nhạy cảm như hoàn tiền, payments-api còn áp dụng hạn mức, quyền sở hữu, phê duyệt và chống lặp nghiệp vụ.

### Bộ kiểm thử scope theo API

| Tình huống | Kết quả kỳ vọng |
|---|---|
| Token O active, aud=orders-api, scope=orders:read, người dùng có quyền trên đơn | orders-api cho phép GET. |
| Token O active, aud=orders-api, scope=orders:read, request cancel | 403 insufficient_scope nếu endpoint đòi orders:cancel. |
| Token O được gửi đến payments-api | payments-api từ chối dù token còn active ở nơi khác. |
| Token P active, aud=payments-api, scope=payments:read | payments-api cho phép GET nếu quyền đối tượng đạt. |
| Token P active, chỉ có payments:read nhưng request refund | 403 insufficient_scope. |
| Token O có scope `orders:read:any` nhưng endpoint đòi `orders:read` | Không trùng tên theo exact match nếu không có policy OR riêng. |
| Token O có `Orders:Read`, endpoint đòi `orders:read` | Không trùng do case-sensitive. |
| Token O có scope đúng nhưng thuộc tenant khác | Từ chối theo phân quyền dữ liệu. |
| AS trả `active:false` cho Token O | 401 invalid_token, không xét scope. |
| AS timeout khi RS không có cache còn hạn | Không cấp quyền, lỗi phụ thuộc phù hợp. |
| AS vừa gỡ `orders:cancel`, RS còn cache cũ | Kiểm tra giới hạn độ trễ áp dụng thay đổi quyền. |
| Client gửi `X-Scope: payments:refund` | Không tin header do Client tự khai. |
| Client xin `payments:refund` ngoài quyền đã đăng ký | AS phải từ chối/giảm quyền theo chính sách. |
| RS nhận `scope` là mảng thay vì string theo RFC 7662 | Không tự cấp quyền; chỉ dùng adapter được phê duyệt theo hợp đồng AS. |
| Gateway xác minh nhưng Client truy cập trực tiếp backend | RS/gateway phải ngăn bypass theo ranh giới tin cậy. |

## 14. Những hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| “Scope `orders:read` tự chứng minh token dành cho orders-api.” | Vẫn phải kiểm tra **audience** từ nguồn tin cậy. |
| “Một token active thì có thể dùng ở mọi API chung AS.” | API đích phải là audience hợp lệ và scope tương ứng phải đạt. |
| “Client xin scope là đã được cấp scope.” | **AS** quyết định phạm vi thực cấp, có thể giảm hoặc từ chối. |
| “Tên scope có `:write` luôn bao hàm `:read`.” | Không có phân cấp quyền mặc định trong OAuth. |
| “Có `:admin` thì mọi RS đều hiểu như nhau.” | Quan hệ quyền phải được định nghĩa rõ theo API và policy. |
| “Dùng `string.includes()` để kiểm tra scope.” | Dễ khớp nhầm chuỗi con; phải so khớp từng scope-token chính xác. |
| “Có scope thì được xem mọi bản ghi.” | RS vẫn kiểm tra **tenant, object ownership và quyền nghiệp vụ**. |
| “RS chỉ cần check scope ở gateway, backend không cần bảo vệ.” | Chỉ có thể tin gateway qua ranh giới xác thực chặt; backend vẫn cần policy phù hợp. |
| “Có thể forward access token từ API A sang API B.” | Token của A không mặc định hợp lệ cho B; cân nhắc token đích riêng/token exchange. |
| “Thu hồi một scope ở AS sẽ tức thì được mọi RS biết.” | Còn phụ thuộc snapshot/dynamic scope, cache và đồng bộ trạng thái. |
| “JWT tự cập nhật scope khi người dùng mất quyền.” | Claim đã ký không tự cập nhật; phải có token mới hoặc cơ chế trạng thái. |
| “Introspection trả HTTP 200 là đủ.” | Phải xem **`active`**, audience, scope, thời hạn và quyền đối tượng. |
| “AS lỗi thì cho API qua để giữ uptime.” | Không có xác minh tin cậy thì mặc định **fail closed**. |

## 15. Câu hỏi tự kiểm tra

1. Hãy phân biệt **audience**, **scope**, **chủ thể** và **quyền trên một đơn hàng cụ thể** bằng ví dụ orders-api.
2. Tại sao token `aud=["orders-api"]` và `scope="orders:read"` không được dùng tại payments-api?
3. Scope theo API có phải tên bắt buộc của RFC OAuth 2.0 không? Nếu không, tổ chức cần quản trị tên scope thế nào?
4. AS nhận request xin `orders:read orders:cancel` nhưng chỉ cấp `orders:read`. RS phải tin nguồn nào để quyết định quyền?
5. `orders:read:any` có tự thỏa `orders:read` không? Vì sao?
6. Khi một endpoint cần hai scope theo điều kiện **AND**, cách đánh giá khác điều kiện **OR** ra sao?
7. Scope `orders:cancel` đã đạt, nhưng đơn hàng đã giao và người dùng không có quyền hủy. RS nên làm gì?
8. Trong microservices, tại sao không nên forward nguyên token dành cho orders-api sang payments-api?
9. RFC 8707 dùng tham số nào để Client chỉ định resource đích khi xin token? Nó khác scope ra sao?
10. Với token opaque, RS lấy scope ở đâu và cần bảo vệ kênh trao đổi nào?
11. AS trả `active:true` nhưng không có scope metadata; endpoint bắt buộc `payments:refund`. RS có được mặc định cho phép không?
12. AS thu hồi quyền refund lúc 10:00:05, RS cache introspection 30 giây từ 10:00:00. Hãy nêu rủi ro và biện pháp giảm.
13. Khi introspection timeout, tại sao RS không nên trả `insufficient_scope` như thể nó đã kiểm tra được scope?
14. Khi chuyển `GET /v1/orders` sang `GET /v2/orders`, trường hợp nào nên giữ `orders:read`, trường hợp nào cần scope riêng?
15. Hãy thiết kế danh mục scope cho API quản lý vé sự kiện, ít nhất gồm quyền xem, đặt, hủy và hoàn tiền; chỉ ra các bước kiểm tra ngoài scope.

**Ghi nhớ:** **Scope theo API** giúp giới hạn hành động mà token được phép thực hiện tại **đúng Resource Server**, giảm quyền dư thừa khi một hệ thống có nhiều API. Resource Server phải kết hợp **`active`**, **audience**, **scope được AS xác nhận**, **thời hạn**, **ràng buộc bên gửi (nếu có)** và **phân quyền dữ liệu**. Với **opaque access token**, introspection cung cấp metadata tin cậy nhưng độ mới của quyền còn chịu ảnh hưởng từ cách AS quản lý scope, thời hạn token, cache, thu hồi và khả năng chịu lỗi của hệ thống.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, mục 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
