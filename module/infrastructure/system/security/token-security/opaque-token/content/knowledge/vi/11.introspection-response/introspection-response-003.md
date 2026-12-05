# Trường `client_id` trong OAuth 2.0 Token Introspection Response

> **Chương:** Introspection response  
> **Chủ đề:** Trường `client_id`  
> **Phạm vi:** OAuth 2.0, opaque access token và phản hồi introspection theo RFC 7662.  
> **Mục tiêu:** Hiểu chính xác `client_id` mô tả điều gì, khi nào có thể thiếu, cách Resource Server dùng nó để áp dụng chính sách và cách tránh nhầm định danh client với danh tính người dùng hoặc quyền truy cập.

## 1. `client_id` trả lời câu hỏi nào?

Trong OAuth 2.0, **Authorization Server (AS)** cấp access token cho một **client** sau khi xử lý grant hợp lệ. **Resource Server (RS)** nhận token để bảo vệ API. Với **opaque access token**, chuỗi token thường chỉ là handle bí mật; RS cần hỏi AS qua **Token Introspection** để biết trạng thái và metadata.

[RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) định nghĩa:

- `client_id` là **trường tùy chọn (OPTIONAL)**;
- kiểu giá trị là **chuỗi (string)**;
- ý nghĩa là **định danh OAuth 2.0 client đã yêu cầu token đang được introspect**.

Ví dụ, web app `storefront-web` xin một access token để đọc đơn hàng cho người dùng `customer-42`. Khi Orders API introspect token, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Ta có thể đọc phản hồi thành các câu độc lập:

- `active: true`: AS xác định token đang hoạt động theo chính sách của nó.
- `client_id: "storefront-web"`: OAuth client **đã yêu cầu token** này là `storefront-web`.
- `sub: "customer-42"`: chủ thể của token được AS biểu diễn bằng định danh `customer-42`.
- `aud`: token dành cho **Orders API**.
- `scope`: token được cấp quyền `orders:read`.
- `exp`: thời điểm token hết hạn.

**`client_id` không đồng nghĩa với “người dùng”, “Resource Server nhận token” hay “quyền của token”.** Nó là thông tin nguồn gốc về **client được cấp token**. RS có thể sử dụng thông tin đó để bổ sung chính sách, nhưng không được cho qua request chỉ vì một `client_id` trông quen thuộc.

## 2. Vì sao trường này quan trọng với opaque token?

Nếu access token là chuỗi ngẫu nhiên, ví dụ `r8Np...2Qw`, các ký tự trong chuỗi không tiết lộ ứng dụng nào đã yêu cầu nó. AS có thể liên kết token với bản ghi cấp quyền:

```text
Token state ở Authorization Server:
  token_lookup    = HMAC-SHA256(raw_token)
  client_id       = storefront-web
  subject_id      = customer-42
  audience        = https://api.example.com/orders
  scope           = orders:read
  expires_at      = 2030-01-01T11:00:00Z
  revoked_at      = null
```

Đến khi RS gọi introspection, AS mới trả metadata phù hợp với quyền truy vấn của RS. Kết quả `client_id` giúp RS biết token được phát hành trong ngữ cảnh client nào mà không phải hiểu định dạng bí mật của handle.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client: storefront-web
    participant AS as Authorization Server
    participant S as Token State Store
    participant RS as Resource Server: Orders API
    C->>AS: Xin token với grant hợp lệ
    AS->>S: Lưu token + client_id + scope + aud + exp
    AS-->>C: opaque access_token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>S: Tra cứu trạng thái và metadata
    S-->>AS: Token active, client_id=storefront-web
    AS-->>RS: active=true, client_id, scope, aud, exp
    RS->>RS: Kiểm token và chính sách dành cho client
    RS->>RS: Kiểm quyền trên đơn hàng 123
    RS-->>C: Cho phép hoặc từ chối
```

Trong sơ đồ, AS có thể lưu dữ liệu bằng database quan hệ, key-value store hoặc cơ chế khác. RFC 7662 **không quy định schema lưu trữ** hoặc yêu cầu mọi opaque token phải ứng với một hàng cơ sở dữ liệu.

## 3. `client_id` thuộc client nào trong luồng introspection?

Có ít nhất ba định danh dễ nhầm:

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| **Client đã xin access token** | `storefront-web` | Được thể hiện trong `client_id` của metadata token |
| **Resource Server đang dùng token** | `orders-api` | Bên nhận Bearer token từ client, phải kiểm đúng audience |
| **Client/service được phép gọi introspection** | `orders-api-introspection` | Credential của RS khi xác thực tới endpoint introspection |

Ví dụ request introspection:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-api>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

AS xác thực **Orders API** với credential của RS, sau đó tra cứu token để trả `client_id: "storefront-web"`. Hai client ID có thể là các đăng ký khác nhau trong AS, với mục đích riêng.

**Không nhầm `client_id` của token với danh tính bên gọi introspection.** Nếu RS gửi một token do `mobile-app` yêu cầu, phản hồi có thể mang `client_id: "mobile-app"` dù chính Orders API vẫn sử dụng credential `orders-api-introspection` để hỏi AS.

Về mặt bảo mật, RS cần xác minh **nguồn của phản hồi** bằng kênh TLS, địa chỉ AS đã cấu hình và credential phù hợp. Trường `client_id` chỉ có thể dùng làm dữ kiện tin cậy **sau** khi phản hồi introspection được xác minh.

## 4. `client_id` khác với `sub`, `username`, `aud`, `iss` và `scope`

Các trường trong phản hồi có mục đích riêng:

| Trường | Câu hỏi nó trả lời | Ví dụ | Không được suy luận |
| --- | --- | --- | --- |
| `client_id` | **Client nào yêu cầu token?** | `storefront-web` | Không đồng nghĩa người dùng, không tự chứng minh quyền |
| `sub` | **Token đại diện cho chủ thể nào?** | `customer-42` | Không phải lúc nào cũng là người dùng cuối |
| `username` | Tên người dùng dạng dễ đọc nếu AS cung cấp | `linh.nguyen` | Không nên dùng làm khóa phân quyền bất biến |
| `aud` | **Token dành cho tài nguyên nào?** | `https://api.example.com/orders` | Không phải ID của client đã xin token |
| `iss` | **Issuer nào phát hành token?** | `https://auth.example.com` | Không phải định danh client |
| `scope` | **Token có những phạm vi quyền nào?** | `orders:read` | Không bảo đảm quyền trên mọi đối tượng |
| `exp` | **Khi nào token hết hạn?** | `1893495600` | Không cho biết trạng thái thu hồi trước hạn |
| `active` | **AS có xem token còn hoạt động?** | `true` | Không mặc định được truy cập mọi API |

Ví dụ, cùng người dùng `customer-42` đăng nhập vào web và mobile:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

và:

```json
{
  "active": true,
  "client_id": "storefront-mobile",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

Hai token có thể đại diện cho **cùng chủ thể**, cùng scope, cùng audience nhưng được phát hành cho **hai OAuth client khác nhau**. Đó là tình huống hoàn toàn hợp lý: `client_id` phân biệt ứng dụng nhận token, không phân biệt người dùng.

Ngược lại, cùng một `client_id` có thể yêu cầu token cho **nhiều người dùng**, **nhiều scope** và **nhiều audience**. Vì vậy không được gắn cứng `client_id` với một tài khoản hay coi mọi token của cùng client mang quyền ngang nhau.

## 5. Hai grant phổ biến làm rõ ý nghĩa `client_id`

### 5.1. Authorization code: client khác người dùng

Trong luồng authorization code, người dùng tương tác với AS, còn ứng dụng web/mobile là **OAuth client** được cấp token.

```text
Người dùng:      customer-42
OAuth client:    storefront-web
Resource Server: Orders API

Introspection (minh họa):
  active    = true
  client_id = storefront-web
  sub       = customer-42
  aud       = Orders API
  scope     = orders:read
```

Nếu RS phải xác minh ai sở hữu đơn hàng, nó sử dụng **principal đã được AS xác nhận** và dữ liệu nghiệp vụ thích hợp, ví dụ `sub` và tenant. Chỉ dùng `client_id` để xác định **ứng dụng** đã yêu cầu token, không dùng `storefront-web` thay cho chủ đơn.

### 5.2. Client credentials: token đại diện cho workload

Trong luồng client credentials, bản thân ứng dụng hoặc dịch vụ nhận quyền truy cập, thường không có người dùng cuối đang tương tác:

```json
{
  "active": true,
  "client_id": "inventory-sync-worker",
  "scope": "inventory:update",
  "aud": ["https://api.example.com/inventory"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Ở ví dụ này, `client_id` có thể là thông tin quan trọng để nhận biết **workload**. Không được tự tạo `sub = client_id` nếu AS không định nghĩa hoặc không trả `sub`; chính sách RS phải có cách xác định principal dịch vụ dựa trên metadata tin cậy và hợp đồng triển khai.

Một service token có `client_id: "inventory-sync-worker"` **không có quyền mặc nhiên** với mọi endpoint inventory. Nó vẫn phải có audience phù hợp, scope `inventory:update`, chưa hết hạn và qua các chính sách bổ sung như tenant hay giới hạn nguồn truy cập.

### 5.3. Token exchange và chuỗi ủy quyền

Với những hệ thống có token exchange (ví dụ [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)), API trung gian có thể xin một token khác để gọi dịch vụ tiếp theo. Không nên suy từ một `client_id` duy nhất để khôi phục toàn bộ **chuỗi hành động thay mặt** người dùng.

AS phải quy định rõ client nào được ghi vào metadata **của token mới**, chủ thể là ai và dữ liệu actor/delegation nào được cung cấp nếu cần. Nếu hệ thống cần phân biệt “client gọi hiện tại”, “người dùng gốc” và “dịch vụ hành động thay mặt”, hãy dùng hợp đồng token exchange/actor rõ ràng, không ghép các khái niệm vào `client_id` một cách ngầm định.

## 6. `client_id` là định danh công khai, không phải mật khẩu

Theo [RFC 6749, mục 2.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.2), `client_id` **không phải bí mật**. Việc biết `client_id` không tự chứng minh client là ai hoặc đã xác thực thành công.

Phân biệt các khái niệm:

- **`client_id`:** định danh một client đăng ký với AS. Có thể xuất hiện trong cấu hình hoặc luồng OAuth.
- **Client authentication:** quá trình AS xác minh client khi cần, ví dụ dùng client secret, mTLS hoặc private-key JWT theo chính sách; public client thường không giữ được secret an toàn như confidential client.
- **Access token:** credential được cấp cho client và được RS xác minh trước khi sử dụng.
- **`client_id` trong introspection:** metadata do AS cung cấp về token đang được kiểm tra, **không phải bằng chứng client đang trực tiếp gửi request này**.

Ví dụ, nếu kẻ tấn công đánh cắp bearer token của `storefront-web` thì AS vẫn có thể trả `client_id: "storefront-web"` khi token bị sử dụng trái phép. Trường này mô tả nguồn cấp token, **không chứng minh người đang trình bearer token là ứng dụng gốc**.

Muốn hạn chế sử dụng token bị đánh cắp, hệ thống có thể dùng token gắn với bên trình như **mTLS certificate-bound access token** hoặc **DPoP**. Trong các trường hợp đó, RS phải xác minh chứng chỉ/proof theo đặc tả; `client_id` riêng lẻ không thay thế bước chứng minh sở hữu khóa.

## 7. `client_id` có phải trường bắt buộc trong RFC 7662?

**Không.** RFC 7662 quy định trường `active` là **bắt buộc**, còn `client_id` là **tùy chọn**. Vì thế một phản hồi sau vẫn hợp lệ về mặt yêu cầu trường bắt buộc:

```json
{
  "active": true
}
```

Điều đó không có nghĩa RS luôn có đủ dữ kiện để cấp quyền. Nếu một API bắt buộc kiểm audience, scope, expiry hoặc chỉ cho phép một tập client, hệ thống cần **hợp đồng introspection chặt hơn** so với mức tối thiểu của RFC.

Ba tình huống cần phân biệt:

| Tình huống | Tình trạng theo RFC 7662 | RS nên xử lý |
| --- | --- | --- |
| `active: true` và có `client_id` là chuỗi hợp lệ | Metadata được cung cấp | Có thể dùng `client_id` trong chính sách sau các bước xác minh khác |
| `active: true` nhưng không có `client_id` | Không tự động sai RFC | Nếu chính sách RS **cần** `client_id`, từ chối an toàn và báo thiếu hợp đồng; nếu không cần thì không ép phụ thuộc |
| `active: true`, `client_id: 123` hoặc `client_id: null` | Không đúng kiểu string của trường khi xuất hiện | Không ép kiểu hoặc tự đoán client; từ chối theo hợp đồng và ghi nhận lỗi tích hợp |

Một hệ thống có thể chủ động yêu cầu AS luôn trả `client_id` cho access token do mình cấp. Nhưng đó là **quy ước triển khai giữa AS và RS**, không phải nghĩa vụ chung của RFC 7662.

### Token `active: false`

Theo RFC 7662, response cho token không hoạt động là:

```json
{"active": false}
```

AS không nên trả thêm thông tin về token không hoạt động. Vì vậy **không mong đợi `client_id` khi `active: false`**; không cố truy vấn lại để đoán xem token thuộc client nào. RS thường trả `401 invalid_token` cho API nếu đã xác minh được trạng thái inactive.

Nếu introspection endpoint trả HTTP `401` vì **credential của RS** sai, đó là lỗi xác thực của bên introspect, khác với `active: false` của token client. Không đọc một body lỗi upstream như phản hồi metadata token hợp lệ.

## 8. Khi nào Resource Server nên kiểm `client_id`?

Một Resource Server thường cần `active`, `aud`, `scope`, `exp` để kiểm token. Kiểm `client_id` là **một điều kiện bổ sung** khi có chính sách dành riêng cho client.

Ví dụ Orders API có quy định:

- Token cho thao tác đọc đơn hàng chỉ được chấp nhận nếu OAuth client nằm trong danh sách đã phê duyệt.
- Tập client được phép gồm `storefront-web` và `storefront-mobile`.
- Một client `third-party-reporting` chỉ được gọi API báo cáo, không được dùng endpoint quản trị đơn.

Sau khi xác minh kết quả introspection từ AS, RS có thể áp dụng:

```text
allowed =
  active == true
  AND issuer == trusted_issuer
  AND expected_audience IN audiences
  AND token_not_expired
  AND required_scope IN scopes
  AND client_id IN allowed_clients_for_this_endpoint
  AND principal_can_access_requested_resource
```

Điều kiện `client_id` ở đây chỉ giới hạn **client được phép sử dụng endpoint**. Nó không cho phép bỏ qua scope, audience, trạng thái thu hồi hoặc quyền trên từng đơn hàng.

### Ba ví dụ chính sách

| Request | `client_id` từ introspection | Các điều kiện khác | Quyết định |
| --- | --- | --- | --- |
| `GET /orders/123` | `storefront-web` | Active, đúng `aud`, có `orders:read`, đúng owner | Có thể cho phép |
| `GET /orders/123` | `unknown-partner` | Token active và đúng scope, nhưng endpoint chỉ chấp nhận client đã phê duyệt | Từ chối theo chính sách client |
| `GET /orders/123` | `storefront-web` | Token dành cho Payments API | Từ chối do sai audience, bất kể client nằm trong allowlist |
| `POST /orders` | `storefront-mobile` | Token chỉ có `orders:read` | Từ chối do thiếu `orders:write` |
| `GET /orders/999` | `storefront-web` | Đơn thuộc người dùng/tenant khác | Từ chối theo quyền nghiệp vụ |

**Cảnh báo về chính sách client:** nếu AS có thể cấp token cho client không xác thực mạnh (public client), một `client_id` cho phép nhận diện **registration của client**, không chứng minh mọi request được gửi từ bản ứng dụng chính thức không bị sửa đổi. Những API nhạy cảm nên xem xét yêu cầu grant, scope, sender constraint hoặc tín hiệu bảo mật khác ngoài allowlist `client_id`.

## 9. Thuật toán kiểm tra `client_id` trong Resource Server

Một cách triển khai an toàn là **kiểm trạng thái token và metadata bắt buộc trước**, sau đó mới đánh giá chính sách cho client. Ví dụ dưới đây minh họa một hàm thuần cho Orders API; `introspection` được giả định đã lấy qua HTTPS từ AS đáng tin cậy, có xác thực RS và kiểm schema.

```javascript
const TRUSTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";
const ALLOWED_CLIENTS = new Set(["storefront-web", "storefront-mobile"]);

function assessOrdersReadToken(introspection, nowUnixSeconds) {
  // Phản hồi đã được adapter introspection xác minh nguồn và parse JSON.
  if (introspection?.active !== true) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  const audiences = Array.isArray(introspection.aud)
    ? introspection.aud
    : [introspection.aud];

  // Đây là hợp đồng cụ thể của Orders API; các claim này là
  // OPTIONAL theo RFC 7662 nhưng bắt buộc trong triển khai này.
  if (
    introspection.iss !== TRUSTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isSafeInteger(introspection.exp) ||
    introspection.exp <= nowUnixSeconds
  ) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  if (typeof introspection.scope !== "string") {
    // AS không cung cấp trường đã được yêu cầu trong hợp đồng.
    return { allow: false, status: 503, code: "introspection_contract_error" };
  }
  const scopes = new Set(introspection.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allow: false, status: 403, code: "insufficient_scope" };
  }

  if (
    typeof introspection.client_id !== "string" ||
    introspection.client_id.length === 0
  ) {
    // Không gán mặc định hoặc suy client_id từ header do client gửi.
    return { allow: false, status: 503, code: "introspection_contract_error" };
  }

  if (!ALLOWED_CLIENTS.has(introspection.client_id)) {
    return { allow: false, status: 403, code: "client_not_authorized" };
  }

  // Mới xác nhận token và chính sách client.
  // Handler vẫn phải kiểm principal, tenant, owner và quyền đối tượng.
  return {
    allow: true,
    clientId: introspection.client_id,
    subject: introspection.sub ?? null
  };
}
```

**Giới hạn của ví dụ:**

1. `active: false` là kết quả đã xác minh token không hoạt động. Lỗi mạng, HTTP `5xx`, `401` của endpoint introspection hoặc JSON không hợp lệ cần được bắt **ở adapter**, không truyền vào như `active: false`.
2. Nếu token bị ràng buộc bằng DPoP/mTLS, cần xác minh proof hoặc chứng chỉ ở request hiện tại; ví dụ chưa thể hiện bước đó.
3. `scope`, `aud`, `iss`, `exp` và `client_id` được xem là **bắt buộc theo hợp đồng riêng** của Orders API. Không gán yêu cầu này cho mọi phản hồi RFC 7662.
4. Trường `sub` có thể thiếu hoặc mô tả workload, đặc biệt trong grant không có người dùng cuối. Handler phải biết loại principal phù hợp với nghiệp vụ.
5. Mã `403 client_not_authorized` chỉ là một lựa chọn API nội bộ minh họa cho **client không được phép theo chính sách**. Tùy chính sách bảo mật, có thể cần thông báo công khai ít chi tiết hơn để tránh tiết lộ allowlist.

### Không lấy `client_id` từ header của client

Ví dụ sai:

```javascript
// SAI: ai gọi API cũng có thể tự gửi header này.
const clientId = req.headers["x-oauth-client-id"];
if (clientId === "storefront-web") allowRequest();
```

Ví dụ phù hợp về nguyên tắc:

```javascript
// ĐÚNG HƯỚNG: clientId được rút từ phản hồi introspection
// đã xác thực nguồn, sau đó vẫn kiểm đủ điều kiện khác.
const clientId = verifiedIntrospection.client_id;
```

Gateway cũng phải loại bỏ header danh tính do client bên ngoài tự gửi trước khi gắn metadata tin cậy cho backend. Đường truyền gateway–backend cần được bảo vệ và backend phải biết chính xác nguồn header được phép.

## 10. Nếu `client_id` không có hoặc không khớp chính sách

Không nên gộp mọi tình huống thành “token sai” chỉ vì thiếu `client_id`. Nguyên nhân và kết quả phù hợp tùy hợp đồng giữa AS–RS:

| Tình huống | Bản chất | Ứng xử |
| --- | --- | --- |
| `active: false` | Token inactive theo AS | RS từ chối, thường `401 invalid_token` |
| `active: true`, thiếu `client_id`, nhưng RS **không cần** trường này | Response hợp lệ theo RFC 7662 ở khía cạnh này | Có thể tiếp tục các bước kiểm khác |
| `active: true`, thiếu `client_id`, RS **bắt buộc cần** | Thiếu dữ kiện theo hợp đồng triển khai | Fail closed; ghi lỗi hợp đồng AS–RS, thường phản hồi `503` hoặc lỗi tích hợp phù hợp |
| `active: true`, `client_id` sai kiểu | Không đúng schema của trường tùy chọn khi được cung cấp | Không ép kiểu; từ chối và báo lỗi tích hợp |
| `active: true`, `client_id` là chuỗi hợp lệ nhưng không có trong allowlist endpoint | Token có nguồn cấp từ client **không được chính sách này chấp nhận** | Từ chối phân quyền, thường `403` với thông tin công khai tối thiểu |
| Introspection trả HTTP `401` vì credential RS sai | Lỗi xác thực **bên gọi introspection** | Fail closed, xử lý lỗi vận hành; không suy client token sai |
| AS timeout hoặc cache hết hạn | RS không đủ bằng chứng xác minh | Fail closed, chỉ dùng cache còn hợp lệ nếu chính sách cho phép |

Một `client_id` hợp lệ về **kiểu dữ liệu** không bảo đảm nó đã được cấp scope thích hợp hay được quyền truy cập API. Ngược lại, một client ID không xuất hiện trong allowlist không đồng nghĩa token bị giả mạo: đó có thể là token hợp lệ bị **giới hạn bởi chính sách riêng của RS**.

### Tại sao không “fallback” sang `sub`?

Nếu `client_id` bị thiếu và code tự lấy `sub` làm `client_id`, hệ thống có thể vô tình nhầm người dùng với client. Điều đó tạo lỗ hổng phân quyền: một người dùng có cùng chuỗi định danh với client được ưu tiên có thể được gán sai quyền. Khi hợp đồng yêu cầu `client_id`, **thiếu trường này phải được xử lý là thiếu dữ kiện**, không tự suy từ claim khác.

## 11. So khớp client ID đúng cách

`client_id` là một **opaque string do AS định nghĩa**. Không nên áp dụng quy tắc so khớp suy diễn nếu không có hợp đồng tương ứng.

- So khớp **toàn bộ giá trị**, không dùng `startsWith("trusted-")` hoặc biểu thức chính quy quá rộng để cấp quyền.
- Không tự chuyển chữ thường, cắt ký tự, tách theo dấu gạch hoặc chuẩn hóa tùy ý. `storefront-web` và `StoreFront-Web` có thể là hai ID khác nhau theo AS.
- Không suy issuer từ client ID: nhiều AS có thể đăng ký client với cùng chuỗi `client_id`.
- Khi tích hợp nhiều issuer, định danh client dùng cho chính sách thường cần gắn **issuer**: cặp `(iss, client_id)`, trong đó `iss` được xác minh với cấu hình tin cậy.
- Với hệ thống đa tenant, việc cùng một client dùng nhiều tenant không có nghĩa `client_id` xác định tenant. Cần metadata và chính sách tenant riêng.
- Nếu AS có cơ chế cấp client ID động hoặc luân chuyển registration, hãy quản lý allowlist và thay đổi cấu hình có kiểm soát.

Ví dụ có hai AS:

```text
Issuer A: https://auth-eu.example.com
client_id: storefront-web

Issuer B: https://auth-ap.example.com
client_id: storefront-web
```

Hai chuỗi `client_id` trùng nhau **không đồng nghĩa cùng một registration hoặc cùng mức quyền**. RS phải xác minh nguồn AS và áp dụng chính sách phù hợp **theo issuer**.

### Tránh suy quyền từ tên gọi

`client_id: "admin-dashboard"` có thể là tên tùy ý do bên đăng ký client chọn hoặc nhận. Nó không tự cấp quyền `admin`. Quyền phải dựa trên grant được AS phê duyệt, scope/audience và policy của RS, không dựa vào việc chuỗi có chứa `admin` hay `internal`.

## 12. `client_id` trong cache và thu hồi token

Nếu RS cache kết quả introspection, `client_id` có thể được lưu cùng metadata khác để giảm round trip đến AS. Nhưng cần phân biệt:

- **Giá trị `client_id` của một token đã cấp** thường là thông tin nguồn cấp không đổi.
- **Token còn hoạt động hay không** có thể thay đổi khi AS thu hồi token, vô hiệu grant hoặc áp dụng chính sách client.
- **Client còn được phép ở endpoint này không** cũng có thể thay đổi theo allowlist hoặc policy của RS.

Ví dụ:

```text
10:00:00  RS introspect token -> active=true, client_id=storefront-web.
          Cache kết quả trong 30 giây.
10:00:05  AS thu hồi token hoặc khóa client theo chính sách.
10:00:10  RS vẫn có thể dùng bản cache active=true.
10:00:30  Cache hết hạn, RS introspect lại -> active=false (nếu AS đã áp dụng).
```

Không mặc định “AS khóa một client thì tất cả token của client ấy lập tức bị từ chối”. Điều này phụ thuộc policy thu hồi của AS và thời gian lan truyền đến RS. Nếu RS có allowlist riêng và vừa xóa client khỏi allowlist, RS cần bảo đảm **kiểm chính sách hiện tại** thay vì tin vô hạn vào kết quả allowlist đã cache.

Khi tính TTL cache introspection có `exp`, RS có thể dùng giới hạn:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Không cache trạng thái `active: true` vượt hạn token; kiểm `exp` trên mỗi request. Cache key nên bảo vệ token thô (ví dụ HMAC của token), phân biệt issuer và ngữ cảnh RS nếu các bên hỏi nhận metadata khác nhau. Không lưu access token hay credential introspection vào log hoặc metric.

### Các chính sách client có tính tức thời

Một số hệ thống yêu cầu chặn ngay client bị vô hiệu hóa. Khi đó chỉ dựa vào `client_id` đã cache không đủ. Cần thiết kế một trong các cơ chế:

1. Introspection mới hoặc invalidation đáng tin cậy khi client bị khóa.
2. Kiểm trạng thái client trong lớp chính sách độc lập tại RS với độ mới đủ theo yêu cầu.
3. Giảm TTL cache và chấp nhận cửa sổ trễ đã được đo, nếu mức rủi ro cho phép.

Giải pháp nào cũng cần xử lý khi AS hoặc kho trạng thái client không sẵn sàng: **không suy trạng thái “được phép” nếu thiếu bằng chứng cần thiết**.

## 13. Phân quyền, bảo mật dữ liệu và quyền riêng tư

Dù `client_id` thường là định danh công khai trong OAuth, metadata từ introspection vẫn có thể cung cấp thông tin về ứng dụng, người dùng và hành vi truy cập. Endpoint introspection cần được bảo vệ:

- Xác thực và phân quyền RS được phép introspect.
- Chỉ chia sẻ `client_id` và các metadata khác khi caller thực sự cần và được phép biết.
- Với token không hoạt động hoặc caller không được quyền biết trạng thái token, trả `active: false` theo RFC 7662 mà không tiết lộ metadata token.
- Không ghi raw bearer token, client secret, body introspection hoặc session cookie vào log.
- Giới hạn tốc độ và theo dõi hành vi quét token/metadata.
- Cấu hình URL introspection từ nguồn tin cậy, dùng HTTPS và kiểm chứng chỉ; không lấy endpoint từ token hoặc input của client.

**`client_id` không phải bí mật xác thực**, nhưng vẫn có thể là dữ liệu vận hành nhạy cảm trong một số bối cảnh (tên hệ thống nội bộ, tenant hoặc cấu trúc tích hợp). Public API không nên trả toàn bộ phản hồi introspection ra cho client chỉ để thông báo `403`.

Ví dụ log từ chối đã giới hạn dữ liệu:

```json
{
  "event": "access_denied",
  "request_id": "req-3f21",
  "resource_server": "orders-api",
  "reason": "client_policy_denied",
  "trusted_issuer": "auth-primary",
  "client_reference": "internal-client-reference",
  "status": 403
}
```

Dùng `client_reference` đã được chuẩn hóa an toàn hoặc định danh nội bộ theo chính sách logging; tránh in toàn bộ token hay nội dung introspection response. Đối với sự kiện `active: false`, RS không nên tự suy `client_id` của token từ chuỗi hoặc trạng thái cũ quá hạn.

## 14. Trường `client_id` và các lỗi thiết kế thường gặp

| Hiểu nhầm / lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “`client_id` là ID người dùng.” | Một client có thể đại diện cho nhiều người dùng | Dùng `sub` và chính sách principal/tenant phù hợp |
| “`client_id` là audience.” | Audience xác định RS đích, client ID xác định bên xin token | Kiểm `aud` riêng, không so `client_id` với URL API |
| “Client ID là mật khẩu.” | OAuth xác định client ID không phải secret | Xác thực client theo cơ chế riêng; không tin header do caller tự khai |
| “Có `client_id` đáng tin là đủ cho phép request.” | Token có thể bị thu hồi, sai scope/audience, hết hạn | Kiểm `active`, `iss`, `aud`, `exp`, scope và quyền nghiệp vụ |
| “Mọi introspection response phải có `client_id`.” | RFC 7662 quy định trường này OPTIONAL | Ghi hợp đồng AS–RS; thiếu dữ kiện cần thiết phải fail closed |
| “`client_id` public client chứng minh app gốc đang gửi request.” | Bearer token có thể bị đánh cắp và phát lại | Dùng ràng buộc sender khi cần, kiểm proof/chứng chỉ |
| “Client ID giống nhau ở hai AS nghĩa cùng client.” | Client ID có phạm vi định danh theo issuer/registration | Gắn policy với issuer tin cậy |
| “Nếu thiếu client ID, dùng `sub` thay.” | Trộn định danh client và subject | Từ chối theo hợp đồng; không tự gán giá trị |
| “Khóa client ở AS làm cache RS tự cập nhật.” | Cache có thể chứa trạng thái cũ | TTL, invalidation và đo độ trễ thu hồi |

## 15. Ví dụ thiết kế đầy đủ: ba loại client cùng dùng Orders API

Giả sử doanh nghiệp có:

```text
Authorization Server:
  https://auth.example.com

Resource Server:
  https://api.example.com/orders

Clients:
  storefront-web
  storefront-mobile
  partner-reporting-service
```

AS cấp token cho từng client theo những grant và phạm vi quyền khác nhau:

| Client | Grant thường gặp | Scope mẫu | Chính sách Orders API |
| --- | --- | --- | --- |
| `storefront-web` | Authorization code + PKCE | `orders:read`, `orders:write` theo grant | Đọc/ghi theo scope và quyền chủ đơn |
| `storefront-mobile` | Authorization code + PKCE | `orders:read` | Chỉ đọc theo scope và quyền chủ đơn |
| `partner-reporting-service` | Client credentials hoặc grant hợp lệ khác | `orders:report` | Chỉ được gọi endpoint thống kê dành cho đối tác |

Các tình huống:

**Tình huống A — Web đọc đơn của chính mình**

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

RS kiểm token và sau đó kiểm owner của `/orders/123`. Nếu đơn thuộc `customer-42`, request có thể được cho phép.

**Tình huống B — Partner cố gọi endpoint đọc đơn cá nhân**

```json
{
  "active": true,
  "client_id": "partner-reporting-service",
  "scope": "orders:report",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Dù token active, RS từ chối `GET /orders/123` vì thiếu `orders:read` và không thỏa chính sách client dành cho endpoint. Hệ thống không được tự chuyển `orders:report` thành `orders:read` chỉ vì client có tên liên quan đến báo cáo.

**Tình huống C — Mobile có đúng scope nhưng bị chặn vì chính sách client**

AS trả `client_id: "storefront-mobile"`, `scope: "orders:read"`, `aud` đúng. Nếu một endpoint nhạy cảm chỉ cho phép `storefront-web`, RS vẫn có thể từ chối mobile theo allowlist của endpoint. Nhưng phải **ghi rõ quy tắc này trong policy**, không suy luận từ tên `mobile`.

**Tình huống D — Không có `client_id`**

Nếu Orders API bắt buộc `client_id` để áp dụng allowlist, phản hồi `{"active": true, "scope": "orders:read", ...}` thiếu trường đó phải bị từ chối theo hợp đồng tích hợp. Nếu endpoint không có chính sách phụ thuộc client ID, RS có thể không cần trường này và vẫn phải kiểm đủ các điều kiện khác.

**Tình huống E — Web token bị đánh cắp**

Kẻ tấn công trình token do `storefront-web` được cấp. Introspection vẫn có thể trả đúng `client_id: "storefront-web"`, vì trường này mô tả **client đã được cấp token**, không chứng minh ai đang giữ bearer token. Cần các biện pháp bảo vệ token, TTL phù hợp, thu hồi và sender constraint nếu mô hình rủi ro yêu cầu.

## 16. Kiểm thử tích hợp và checklist

### Kiểm thử có ý nghĩa

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| `active: true`, `client_id` đúng client được phép, mọi điều kiện khác hợp lệ | Đến được bước kiểm quyền nghiệp vụ |
| `active: false` | RS từ chối; không đọc hoặc suy đoán `client_id` |
| `active: true`, thiếu `client_id`, endpoint bắt buộc cần | RS fail closed và ghi lỗi hợp đồng |
| `active: true`, `client_id: 123` hoặc `null` | RS từ chối theo hợp đồng; không ép kiểu |
| `client_id` nằm trong allowlist nhưng `aud` sai | RS từ chối token sai audience |
| `client_id` nằm trong allowlist nhưng thiếu scope | RS từ chối với `insufficient_scope` nếu phù hợp |
| `client_id` hợp lệ nhưng resource thuộc tenant khác | RS từ chối quyền đối tượng |
| Hai issuer cùng có `client_id: storefront-web` | RS áp dụng policy theo issuer đã xác minh |
| Credential introspection của RS sai | Không đồng nhất HTTP `401` upstream với token client invalid |
| AS timeout và cache đã hết hạn | Fail closed; không tự lấy `client_id` từ header client |
| Token bị thu hồi khi metadata còn cache | Đo độ trễ thu hồi, TTL và invalidation |
| Client gửi `X-OAuth-Client-Id: storefront-web` giả | Header bị bỏ qua hoặc bị gateway xóa/ghi đè |

### Checklist triển khai

- [ ] Ghi rõ AS nào quản lý namespace `client_id` và issuer nào được RS tin cậy.
- [ ] Nhớ `client_id` **OPTIONAL** trong RFC 7662; quy định rõ khi endpoint nào cần trường này.
- [ ] Khi có `client_id`, kiểm kiểu chuỗi và dùng so khớp toàn bộ giá trị, không suy diễn từ tiền tố.
- [ ] Kiểm `active`, audience, issuer, expiry, scope và quyền nghiệp vụ trước khi cấp quyền.
- [ ] Không dùng `client_id` như bằng chứng người trình bearer token chính là ứng dụng gốc.
- [ ] Phân biệt identity của client xin token với credential của RS đang gọi introspection.
- [ ] Với nhiều issuer, cân nhắc khóa chính sách bằng cặp `(iss, client_id)`.
- [ ] Không fallback `client_id` sang `sub`, `username` hoặc header do client gửi.
- [ ] Bảo vệ endpoint introspection, cache, secret, metadata và log theo quyền tối thiểu.
- [ ] Đặt TTL cache theo `exp` và mục tiêu thu hồi; fail closed khi không còn bằng chứng hợp lệ.

## 17. Câu hỏi tự kiểm tra

**1.** Trong introspection response, `client_id` mô tả client nào?

**Trả lời:** OAuth 2.0 client **đã yêu cầu token đang được kiểm tra**, theo RFC 7662. Nó không nhất thiết là RS đang gọi introspection hoặc chủ thể `sub`.

**2.** `client_id` là trường bắt buộc của RFC 7662 không?

**Trả lời:** Không, trường này OPTIONAL; `active` là trường bắt buộc. RS có thể yêu cầu `client_id` theo hợp đồng riêng nếu policy cần.

**3.** Nếu người dùng `customer-42` đăng nhập cả web và mobile, `sub` giống nhau có buộc `client_id` giống nhau không?

**Trả lời:** Không. Hai ứng dụng có thể có client ID khác nhau nhưng cùng được cấp token thay mặt một chủ thể.

**4.** Token có `client_id: "admin-dashboard"` thì đã có quyền admin chưa?

**Trả lời:** Chưa. Tên client không quyết định quyền. RS vẫn phải xác minh hiệu lực, audience, scope và policy cho thao tác.

**5.** Kẻ tấn công sở hữu một bearer token bị đánh cắp. Introspection trả `client_id` của ứng dụng gốc. Điều đó chứng minh ai đang gửi request?

**Trả lời:** Không. `client_id` cho biết client được cấp token, không chứng minh bên đang trình token. Cần cơ chế ràng buộc sender nếu yêu cầu chống phát lại.

**6.** AS trả `client_id: 456` dưới dạng số. RS có thể đổi thành chuỗi `"456"` và tiếp tục không?

**Trả lời:** Không nên. Khi trường được trả theo RFC 7662, nó có kiểu string. Sai kiểu cần được xử lý như vi phạm schema/hợp đồng.

**7.** Orders API bắt buộc allowlist client ID. AS trả `active: true` nhưng không có `client_id`. Nên xử lý gì?

**Trả lời:** Fail closed và ghi lỗi hợp đồng AS–RS; không tự lấy `sub` hay header ngoài để thay thế.

**8.** Hai AS đều trả `client_id: "storefront-web"`. Có phải cùng một client không?

**Trả lời:** Không thể suy ra. Phải xác minh issuer và áp dụng namespace/policy dành cho issuer đó.

**9.** Một token active, có `client_id` được chấp nhận, nhưng audience dành cho API khác. Có thể cho phép request không?

**Trả lời:** Không. Audience phải khớp Resource Server hiện tại; `client_id` không thay thế kiểm audience.

**10.** AS thu hồi token nhưng RS vẫn cache kết quả có `client_id` và `active: true`. Điều gì ảnh hưởng thời điểm RS từ chối?

**Trả lời:** TTL, expiry, invalidation và độ trễ đồng bộ trạng thái. `client_id` không tự cho biết lệnh thu hồi đã được áp dụng.

## 18. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): định nghĩa `active`, `client_id`, `sub`, `aud`, `scope` và các trường metadata.
- [RFC 6749 — OAuth 2.0 Authorization Framework, mục 2.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.2): ý nghĩa client identifier và lưu ý client ID không phải bí mật.
- [RFC 6749 — OAuth 2.0 Authorization Framework, mục 4.1 và 4.4](https://www.rfc-editor.org/rfc/rfc6749.html): ví dụ grant có người dùng và client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình token và ngữ nghĩa lỗi `invalid_token`, `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): xác định audience/resource đích độc lập với client ID.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): các tình huống token được đổi/ủy quyền qua nhiều tác nhân.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): tham khảo khi access token là JWT và các claim được đóng gói trong token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): các cơ chế ràng buộc access token với người trình.

> **Ghi nhớ:** `client_id` trong introspection response là **định danh OAuth client đã yêu cầu token**, và là trường **tùy chọn** của RFC 7662. Nó hữu ích để áp dụng chính sách theo ứng dụng, ghi nhận nguồn cấp và phân biệt client trong nhiều luồng OAuth. Nhưng `client_id` **không phải danh tính người dùng, không phải audience, không phải credential xác thực và không chứng minh quyền truy cập**. Resource Server chỉ dùng nó sau khi xác minh phản hồi từ AS, đồng thời kiểm đủ `active`, scope, audience, thời hạn và quyền trên tài nguyên.
