# Authorization header: gửi và kiểm tra Bearer opaque access token an toàn

Trong OAuth 2.0, client thường gọi API bằng cách đặt **access token** vào HTTP header `Authorization`. Với cơ chế **Bearer** theo RFC 6750, dạng phổ biến là `Authorization: Bearer <access_token>`. Đây là một giao diện nhỏ nhưng quan trọng: nếu token bị lộ, bị gửi nhầm API hoặc bị Resource Server chấp nhận mà không kiểm tra hiệu lực/quyền, kẻ tấn công có thể sử dụng cùng credential để thực hiện request trái phép.

Trong hệ thống dùng **opaque access token**, token có thể chỉ là chuỗi ngẫu nhiên khó đoán, không có cấu trúc JSON hoặc JWT để Resource Server tự đọc. Resource Server (RS) phải xác minh token qua **introspection** từ Authorization Server (AS) hoặc cơ chế kiểm tra trạng thái tương đương được tin cậy. Header `Authorization` giúp **trình bày credential**, chứ không tự chứng minh rằng token còn hoạt động, đúng audience, đủ scope hay hợp lệ đối với dữ liệu cụ thể.

Bài học thuộc chương **Bearer token**, tập trung trực tiếp vào **Authorization header**: cú pháp và ngữ nghĩa theo RFC 6750, phân biệt các chiều gửi credential, cách Resource Server tiếp nhận và xác minh opaque token, phản hồi `WWW-Authenticate`, an toàn khi có gateway/proxy/trình duyệt, caching/thu hồi, DPoP/mTLS và các lỗi cần tránh.

## 1. Authorization header làm nhiệm vụ gì?

HTTP `Authorization` là **request header** để client cung cấp credential cho máy chủ đích. Trong OAuth 2.0 Bearer Token Usage, credential thường là access token đã được AS phát hành sau một authorization grant hợp lệ.

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer tO1eZq7wT4_opaque-example
```

Ý nghĩa của các thành phần:

| Thành phần | Vai trò | Ghi chú bảo mật |
|---|---|---|
| `Authorization` | Tên HTTP request header mang thông tin xác thực | Tên header của HTTP không phân biệt hoa/thường |
| `Bearer` | **Authentication scheme** cho bearer access token theo RFC 6750 | Tên scheme không phân biệt hoa/thường theo quy tắc HTTP auth |
| Dấu cách sau `Bearer` | Phân tách scheme với credential | RFC 6750 định nghĩa `1*SP`, tức một hoặc nhiều ASCII space |
| `tO1eZq7wT4_opaque-example` | Giá trị access token được phát hành | Phải giữ nguyên từng ký tự; token là bí mật |
| `Host`/URL API | Resource Server mà client muốn gọi | Không chứng minh token được cấp cho audience đó |

Một client **không tự chứng minh** token hợp lệ bằng cách gửi đúng tên header. API phải quyết định có chấp nhận token không dựa trên **nguồn phát hành đáng tin, trạng thái, audience, scope, hạn dùng và quyền nghiệp vụ**.

### 1.1. Bearer là cơ chế sử dụng, không phải định dạng token

Hai giá trị access token khác nhau có thể đều đi trong cùng kiểu header:

```http
Authorization: Bearer <opaque-random-access-token>
```

```http
Authorization: Bearer <signed-jwt-access-token>
```

**Bearer** nói về cách bên cầm token trình bày credential. Nó **không đồng nghĩa với JWT** và cũng **không bảo đảm token opaque**. Nếu là JWT, RS có thể xác minh chữ ký và claims theo profile; nếu là opaque, RS thường dùng introspection. Trong cả hai trường hợp, chỉ nhận được header không đủ để cấp quyền.

## 2. Tại sao Bearer token phải được giữ bí mật?

Bearer token thuần túy hoạt động theo nguyên tắc: **bên nào đang sở hữu credential hợp lệ có thể trình bày nó để sử dụng quyền token**, không phải chứng minh thêm một private key đã được ràng buộc theo cơ chế proof-of-possession.

Điều đó dẫn đến rủi ro:

1. Client hợp lệ gửi bearer token cho API.
2. Token vô tình bị ghi vào log, browser extension, crash report hoặc bị malware đánh cắp.
3. Kẻ tấn công sao chép **nguyên giá trị** token.
4. Nếu token còn hiệu lực, đúng audience/scope và không có ràng buộc bên sở hữu khác, API có thể chấp nhận token sao chép.

**Entropy cao** khiến token khó bị *đoán*, nhưng **không ngăn được việc sử dụng lại** một token đã bị lộ. Để giảm rủi ro cần phối hợp TLS, bảo vệ lưu trữ, TTL phù hợp, scope/audience hẹp, thu hồi/introspection, hạn chế log và sender-constrained token khi cần.

### 2.1. Authorization header không mã hóa hay che giấu token

Trong HTTP, token nằm trong header **dưới dạng dữ liệu client gửi**, không được bảo vệ mật mã chỉ bởi tên `Authorization`. Muốn bảo vệ token khi truyền, cần **HTTPS/TLS**, xác minh đúng máy chủ và tránh các thành phần trung gian ghi/công bố token.

`Authorization: Bearer ...` **không phải** mã hóa Base64 toàn bộ header. Bearer credential có định dạng token riêng, nhưng mã hóa ký tự không phải mã hóa bảo mật. Kẻ tấn công đọc được header đầy đủ có thể sử dụng chính credential đó.

## 3. Cú pháp RFC 6750 của Bearer Authorization header

RFC 6750 mô tả dạng Bearer trong `Authorization` như sau:

```text
Authorization: Bearer <b64token>
```

Về mặt ngữ pháp, `b64token` sử dụng các ký tự:

```text
ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/"
```

và có thể có ký tự `=` ở **phần cuối** theo quy tắc token của RFC 6750. Điều này **không có nghĩa** bearer token bắt buộc là Base64 chuẩn hoặc một JWT. Authorization Server quyết định giá trị token cụ thể, miễn tuân thủ hợp đồng cách dùng và cú pháp.

### 3.1. Ví dụ hợp lệ theo hình thức

```http
Authorization: Bearer A6LqU5r1xJ_ePm7sz9
```

```http
Authorization: Bearer opaque.token_part-1
```

```http
Authorization: Bearer ZHh4cDg9PQ==
```

Chỉ kết luận những chuỗi trên **có hình dạng phù hợp** với cú pháp Bearer; chưa thể kết luận token đã được cấp, còn hạn, có scope hay đúng audience.

### 3.2. Những lỗi cú pháp cần phân biệt

| Header client gửi | Vấn đề | Hành động của Resource Server |
|---|---|---|
| Không có `Authorization` | Thiếu credential cho endpoint được bảo vệ | Challenge/từ chối theo chính sách |
| `Authorization: Bearer` | Không có token sau scheme | Từ chối |
| `Authorization: Bearer   ` | Chỉ có khoảng trắng sau scheme | Từ chối |
| `Authorization: Basic abc` | Không phải Bearer credential | Xử lý theo scheme API được phép, không tự chuyển Basic thành token |
| `Authorization: Bearer "AT1"` | Credential được đặt trong dấu nháy không thuộc cú pháp Bearer thông thường | Từ chối token không đúng định dạng |
| `Authorization: Bearer AT1, Bearer AT2` | Nhiều credential/giá trị nhập nhằng | Từ chối, không tùy tiện chọn một |
| Hai header `Authorization` | Dữ liệu nhập nhằng giữa proxy/framework | Từ chối hoặc xử lý lỗi request theo policy an toàn |
| `Authorization: Bearer <JWT-có-3-phần>` | Chỉ là hình dạng của một token có dấu chấm | Không suy đoán định dạng/xác minh từ cấu trúc |
| `Authorization: Bearer AT1` | Cú pháp bình thường | Còn phải xác minh token và quyền |

**Tên header** và **tên authentication scheme** theo HTTP không phân biệt hoa/thường, nhưng **giá trị token thường là chuỗi bí mật phải so khớp chính xác, có phân biệt hoa/thường**. Không dùng `token.toLowerCase()`, `trim()` tùy tiện hay giải mã rồi mã hóa lại token trước khi introspection.

### 3.3. Header không phải nơi chứa metadata của token

Không nên tự tạo các header client-side như:

```http
X-User-Id: admin
X-Token-Scope: orders:write
X-Token-Audience: payments-api
```

rồi cho Resource Server coi chúng là metadata đáng tin. Client có thể tự đặt bất kỳ giá trị nào. Scope, audience và principal phải đến từ **token đã được xác minh** hoặc một cơ chế truyền identity nội bộ có ranh giới tin cậy và chống giả mạo rõ ràng.

## 4. Ba chiều gửi Authorization header rất dễ nhầm

Trong một luồng OAuth 2.0 có thể có **nhiều request đều mang header `Authorization`**, nhưng chúng **không dùng cùng một credential**.

| Đường HTTP | Header minh họa | Credential đại diện cho ai? |
|---|---|---|
| **Client → Resource Server** | `Authorization: Bearer <access-token>` | Credential của client/subject được AS cấp để gọi API |
| **Resource Server → AS introspection** | `Authorization: Basic <RS-client-credentials>` | Credential **riêng của Resource Server** xác thực với AS |
| **Confidential client → AS token endpoint** | `Authorization: Basic <OAuth-client-credentials>` | Credential của client xin token, không phải access token đang kiểm tra |
| **Resource Server → API khác** | Có thể cần access token mới cho audience đích | Không mặc nhiên chuyển tiếp token nhận từ client |

### 4.1. Client → Orders API

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-orders
```

Header này là **bằng chứng sở hữu bearer access token AT1** do client trình bày. Orders API vẫn phải xác minh AT1 trước khi cấp quyền.

### 4.2. Orders API → Authorization Server

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-client-id-and-secret-encoded>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-orders&token_type_hint=access_token
```

**Hai dữ liệu tách biệt:**

- `Authorization: Basic ...` chứng minh **Orders API** là bên được phép hỏi introspection. AS có thể hỗ trợ mTLS, private_key_jwt hoặc cơ chế khác thay Basic.
- `token=AT1-opaque-orders` là **token đang được kiểm tra**, truyền trong form body theo RFC 7662.

**Không gửi** `Authorization: Bearer AT1` đến introspection endpoint như một cách tự xác thực cho Resource Server, trừ khi AS có một cơ chế xác thực riêng được định nghĩa rõ; token đang kiểm tra không thay được credential của caller introspection.

### 4.3. Client → token endpoint

Một confidential client dùng `client_credentials` có thể gọi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

Authorization header ở đây xác thực **client với AS để xin token**. Nó không mang bearer access token để gọi Inventory API. Các hệ thống phải tách credential, chính sách luân chuyển và quyền hạn giữa ba luồng trên.

## 5. Luồng hoàn chỉnh: opaque Bearer token được kiểm tra ra sao?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    participant S as Token Store
    C->>A: Authorization grant được xử lý hợp lệ
    A->>S: Lưu opaque AT1 với scope, aud, exp, trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token=AT1, token_type=Bearer, expires_in
    C->>R: GET /orders/123 + Authorization: Bearer AT1
    R->>R: Kiểm tra header và route policy
    R->>A: POST /introspect, token=AT1 (xác thực RS riêng)
    A->>S: Tra AT1, hạn, revoke và grant
    S-->>A: Trạng thái và metadata
    A-->>R: active=true, aud=orders-api, scope=orders:read, exp
    R->>R: Kiểm tra active, aud, scope, exp và quyền dữ liệu
    R-->>C: 200 khi đủ quyền; ngược lại 401/403
```

**Chú ý:** access token vừa được cấp **không phải** là quyết định quyền cuối cùng của API. AS giới hạn quyền khi phát hành, còn Resource Server xác minh token tại thời điểm sử dụng và áp dụng chính sách theo đối tượng dữ liệu.

### 5.1. Request Bearer từ client

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-orders
```

Orders API phải biết endpoint `GET /orders/123` yêu cầu ít nhất `orders:read` và token dành cho audience `orders-api`.

### 5.2. Introspection response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "token_type": "Bearer",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Theo RFC 7662, `active` là **trường bắt buộc** của introspection response; `token_type`, `sub`, `aud`, `scope` và `exp` là metadata có thể được công bố theo token/hợp đồng. Với API bắt buộc scope/audience, nếu metadata thiếu và không có nguồn ràng buộc thay thế đáng tin, **không được tự suy đoán quyền**.

### 5.3. Thứ tự kiểm tra

Một quy trình Resource Server có thể:

1. Chỉ nhận **một** Bearer credential tại header `Authorization` đúng hợp đồng.
2. Xác định issuer/AS tin cậy **từ cấu hình**, không từ URL client chỉ định.
3. Lấy kết quả introspection được xác minh hoặc cache còn hạn.
4. Kiểm tra `active` đúng kiểu boolean `true`.
5. Xác minh token đúng **loại sử dụng** và không bỏ qua sender constraint được yêu cầu.
6. Kiểm tra `aud` chứa `orders-api`.
7. Kiểm tra `scope` đủ `orders:read` với so khớp tên quyền chính xác.
8. Kiểm tra `exp` và điều kiện thời hạn theo hợp đồng.
9. Kiểm tra subject và tenant được đọc **đơn hàng 123**.
10. Chỉ thực thi truy vấn/hành động nếu toàn bộ điều kiện đạt.

Mặc dù thứ tự một số bước có thể khác theo implementation, **mỗi điều kiện bảo mật cần thiết đều phải được thực thi**.

## 6. Header `Authorization` và phản hồi `WWW-Authenticate`

`Authorization` là **request header client gửi tới API**. Khi API không chấp nhận credential hoặc cần quyền khác, HTTP cho phép API phản hồi bằng header **`WWW-Authenticate`** để mô tả cách xác thực và mã lỗi. Với Bearer token, RFC 6750 định nghĩa `invalid_request`, `invalid_token` và `insufficient_scope`.

### 6.1. Thiếu token: thường HTTP 401

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Khi request thiếu thông tin xác thực, một challenge `Bearer` có thể được trả mà **không kèm error code**, để không phát sinh thông tin lỗi không cần thiết.

### 6.2. Token không hợp lệ/hết hạn/bị thu hồi

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Những tình huống thường bị coi là token không được chấp nhận: introspection trả `active:false`, token hết hạn hoặc token sai audience. Mã lỗi cụ thể có thể phụ thuộc chính sách API, nhưng **không được biến token sai đích thành quyền truy cập hợp lệ**.

### 6.3. Token hợp lệ nhưng thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Ở đây token có thể còn `active:true` và đúng audience, nhưng endpoint yêu cầu `orders:write` trong khi token chỉ có `orders:read`. API trả **403** để biểu đạt thiếu quyền thay vì coi user hoàn toàn chưa có credential.

`scope` trong challenge có thể chỉ ra quyền cần thiết khi phù hợp, nhưng không nên tiết lộ quá nhiều chi tiết nội bộ về tenant, vai trò hoặc resource.

### 6.4. Yêu cầu Bearer bị nhập nhằng

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

Đây là **ví dụ** xử lý request chứa credential sai cấu trúc/nhiều cách truyền token đồng thời. Không phải mọi lỗi cú pháp đều bắt buộc trả cùng mã HTTP; API nên có bộ mapping nhất quán theo RFC 6750 và chính sách endpoint.

### 6.5. Lỗi kết nối AS là lỗi dịch vụ

Nếu Orders API không thể introspect token do AS timeout/`5xx`, **không có bằng chứng mới rằng token bị thu hồi**, cũng **không có bằng chứng mới rằng token đang active**. Khi không có cache xác minh còn hạn theo policy, API nên **fail closed** và trả lỗi dịch vụ thích hợp, chẳng hạn:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

Không trả `invalid_token` giả cho timeout chỉ để hệ thống nhìn giống lỗi người dùng, vì điều đó có thể khiến client xóa phiên hợp lệ hoặc refresh/login không cần thiết.

## 7. Phân biệt hai loại HTTP 401

Một lỗi đặc biệt nguy hiểm là nhầm **HTTP 401 từ introspection endpoint** với **HTTP 401 mà Resource Server trả cho client**.

| Vị trí nhận 401 | Chủ thể đang xác thực | Ngữ nghĩa điển hình | Hành động đúng |
|---|---|---|---|
| **Client nhận từ Orders API** | Bearer access token của client | Token thiếu/không hợp lệ theo API | Client có thể xin token mới hoặc cấp quyền lại theo hợp đồng |
| **Orders API nhận từ AS introspection** | Credential riêng của **Orders API** | AS không xác thực được quyền gọi introspection | Báo lỗi nội bộ/điều tra secret hoặc cấu hình, không kết luận AT user bị revoke |
| **Confidential client nhận từ token endpoint** | Client credential của client xin token | Lỗi xác thực client ở AS | Xử lý credential client, không coi là lỗi Bearer request tới API |

Trong RFC 7662, **token không hoạt động** thường được trả bằng **HTTP 200 với JSON `{"active":false}`** cho bên gọi introspection đã được chấp thuận. Vì vậy:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

khác hoàn toàn với việc AS không xác thực được **Resource Server** và trả `401`. Ở phía API, cả hai trường hợp phải từ chối cấp quyền, nhưng **phân loại lỗi và cách vận hành không giống nhau**.

## 8. Có nên gửi access token bằng URL, cookie hoặc request body?

RFC 6750 có mô tả một số cách truyền bearer token, nhưng **`Authorization` header là cách được khuyến nghị và phổ biến** cho API HTTP.

### 8.1. Header: lựa chọn ưu tiên

```http
Authorization: Bearer <opaque-access-token>
```

Ưu điểm: giao thức HTTP auth rõ ràng, các thư viện API hỗ trợ trực tiếp, token không nằm trong URL, dễ tách khỏi dữ liệu nghiệp vụ. **Tuy vậy header vẫn có thể bị log**, nên cần redaction và TLS.

### 8.2. Form-encoded body: có điều kiện theo RFC 6750

RFC 6750 mô tả cách gửi `access_token` trong form body `application/x-www-form-urlencoded` với một số điều kiện hạn chế. Đây **không phải lựa chọn mặc định** cho API mới, và **không được dùng nhiều phương thức truyền token trong cùng request**.

```http
POST /legacy-endpoint HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&operation=read
```

Không nên chọn cách này chỉ để né việc cấu hình header. Có thể khiến gateway, middleware và API xử lý authentication không thống nhất; body có nguy cơ vào application log.

### 8.3. Query parameter: nên tránh

```text
GET /orders?access_token=<opaque-access-token>
```

Đặt token trong URL có nguy cơ rò qua access log, lịch sử trình duyệt, proxy, monitoring, referer hoặc analytics. RFC 6750 có mô tả cách truyền này cho các tình huống giới hạn, nhưng **không khuyến nghị sử dụng trừ khi không thể truyền token theo cách tốt hơn**. Với thiết kế mới, dùng `Authorization` header là lựa chọn rõ ràng hơn.

### 8.4. Cookie không đồng nghĩa Bearer Authorization header

Một hệ thống BFF (*Backend for Frontend*) có thể dùng **session cookie** giữa trình duyệt và BFF, còn BFF giữ access token tại server và đặt `Authorization: Bearer ...` khi gọi API. Đây là kiến trúc hợp lệ nhưng:

- Cookie trình duyệt và Bearer header là **hai credential hoặc hai lớp bảo vệ khác nhau**.
- Cookie có thể cần `HttpOnly`, `Secure`, `SameSite` và biện pháp **CSRF** phù hợp.
- BFF phải bảo vệ access token ở phía server và giới hạn gọi API theo session/user.
- Không đặt raw access token vào cookie dễ bị JavaScript đọc rồi giả định đó là giải pháp an toàn tuyệt đối.

Không gộp “bảo vệ CSRF cho cookie” và “bảo vệ bearer token khỏi XSS/trộm credential” thành cùng một vấn đề: hai mô hình tấn công và cách phòng ngừa khác nhau.

## 9. Cách viết client HTTP đúng cách

### 9.1. Ví dụ cURL

```bash
curl --request GET \
  'https://orders.example.test/orders/123' \
  --header 'Authorization: Bearer <opaque-access-token>' \
  --header 'Accept: application/json'
```

Đây là ví dụ minh họa. Trong production, tránh đưa token thật trực tiếp vào command history, process arguments hoặc output debug có thể bị thu thập. Có thể dùng secret injection và cơ chế quản lý credential phù hợp với môi trường chạy.

### 9.2. Ví dụ JavaScript `fetch`

```javascript
async function loadOrder(accessToken, orderId) {
  const response = await fetch(
    "https://orders.example.test/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      }
    }
  );

  if (response.status === 401) {
    throw new Error("Token missing, invalid or no longer accepted");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permission for this order");
  }
  if (response.status === 503) {
    throw new Error("Authentication service temporarily unavailable");
  }
  if (!response.ok) {
    throw new Error("API request failed");
  }
  return response.json();
}
```

Ví dụ này **không chỉ cách lấy và lưu access token**. Cần chọn kiến trúc client phù hợp: backend có secret manager, mobile có secure storage, browser có nguy cơ XSS và có thể cân nhắc BFF. Đừng đưa access token vào `console.log` hoặc tạo `Error` chứa raw token.

### 9.3. Authorization header trong cross-origin browser request

Khi JavaScript ở origin A gửi request đến API origin B với `Authorization`, trình duyệt thường thực hiện **CORS preflight**. API/gateway cần cấu hình CORS phù hợp, chẳng hạn cho phép header `Authorization` đối với origin đã được phê duyệt.

**Preflight `OPTIONS` không phải request chứa bearer credential của ứng dụng**. Middleware nên xử lý CORS preflight theo cấu hình mà không đòi access token như một request nghiệp vụ thông thường.

**CORS không phải cơ chế xác thực hoặc ủy quyền.** Một API cho phép origin không có nghĩa một access token bất kỳ được chấp nhận; AS introspection, audience, scope và quyền nghiệp vụ vẫn phải được kiểm tra. Ngược lại, cấu hình CORS quá rộng có thể làm tăng rủi ro trong bối cảnh browser/credential và cần được đánh giá theo kiến trúc.

## 10. Parsing Authorization header tại Resource Server

Một API nên **trích xuất đúng một credential** theo cách xác định, rồi chuyển nguyên vẹn giá trị token sang bước xác minh. Không nên cắt token theo dấu chấm, ký tự gạch nối hoặc giả định mọi token đều dài 43 ký tự.

### 10.1. Giả mã

```text
extract_bearer(request):
    headers = get_all_authorization_header_instances(request)
    if count(headers) != 1:
        return REJECT_MISSING_OR_AMBIGUOUS

    value = headers[0]
    if value contains forbidden HTTP control characters:
        return REJECT_MALFORMED

    scheme, separator, token = parse_http_auth_scheme_and_credential(value)
    if !equals_ignore_case(scheme, "Bearer"):
        return REJECT_UNSUPPORTED_SCHEME
    if separator != one_or_more_ascii_spaces:
        return REJECT_MALFORMED
    if token empty or contains characters outside supported RFC6750 grammar:
        return REJECT_MALFORMED

    return token  # Giữ nguyên từng byte/ký tự credential.
```

Một framework/gateway có thể đã parse header và chuẩn hóa cách truyền. Cần kiểm tra hành vi thực tế của stack, đặc biệt với **header lặp**, header chứa dấu phẩy và các nguồn forwarded header.

### 10.2. Ví dụ TypeScript: hàm parse đơn lẻ

```typescript
function parseBearerAuthorization(
  authorization: unknown
): string | null {
  if (typeof authorization !== "string") return null;

  // RFC 6750: 1*SP sau Bearer; token gồm các ký tự b64token.
  // Đây là ví dụ parse chuỗi; kiểm tra duplicate header ở HTTP adapter.
  const match = /^Bearer +([A-Za-z0-9._~+\/-]+={0,})$/i.exec(authorization);
  if (!match) return null;
  return match[1]; // Không lowercase/biến đổi token.
}

parseBearerAuthorization("Bearer A1b_7");      // "A1b_7"
parseBearerAuthorization("bearer A1b_7");      // "A1b_7"
parseBearerAuthorization("Bearer ");           // null
parseBearerAuthorization('Bearer "A1b_7"');    // null
parseBearerAuthorization("Basic Zm9vOmJhcg=="); // null
```

**Giới hạn của ví dụ:**

- Hàm nhận **một chuỗi header đã được HTTP adapter cung cấp**, nên **chưa phát hiện header `Authorization` lặp**. Hệ thống thực phải kiểm soát duplicate/merged header trước đó.
- Regex kiểm tra cú pháp Bearer, **không xác minh** token có `active`, đúng audience/scope hoặc được AS phát hành.
- Nếu sản phẩm hỗ trợ thêm loại token hoặc dùng grammar riêng, cần parser tương ứng; không hạ cấp DPoP thành Bearer.
- Giới hạn kích thước header và token nên được đặt ở web server/gateway; request header quá lớn có thể bị từ chối theo HTTP policy (ví dụ `431 Request Header Fields Too Large`).

### 10.3. HTTP/2 và tên header

Trong HTTP/2, **tên field được truyền bằng chữ thường** theo giao thức, chẳng hạn `authorization`; HTTP/1.1 có thể là `Authorization`. Bộ xử lý không nên phụ thuộc vào chữ hoa/chữ thường của **tên header**.

Tuy nhiên, **giá trị credential sau `Bearer` là bí mật phân biệt ký tự**. Việc gateway chuẩn hóa tên header không cho phép gateway tùy ý sửa chuỗi token.

## 11. API Gateway, reverse proxy và ranh giới tin cậy

Trong microservice, request có thể đi qua:

```text
Browser / Client
    |
    v
CDN / Load Balancer
    |
    v
API Gateway / Auth Middleware
    |
    v
Orders API
    |
    v
Authorization Server (introspection)
```

**Vấn đề không chỉ là header có được forward hay không**, mà là **thành phần nào thực sự xác minh token và thành phần nào được phép tin kết quả**.

### 11.1. Những nguy cơ phổ biến

| Tình huống | Nguy cơ | Biện pháp |
|---|---|---|
| Proxy không forward `Authorization` | API nhận request như chưa xác thực | Cấu hình forward có kiểm soát; kiểm thử end-to-end |
| Proxy/gateway log mọi header | Lộ bearer token trong log và tracing | Redaction `Authorization`/credential ở mọi tầng |
| Gateway cho phép client chèn `X-User-Id` | Client giả danh principal | Xóa header nội bộ từ ingress; chỉ gateway đáng tin mới tạo |
| Backend được truy cập trực tiếp bỏ qua gateway | Bỏ qua xác minh token | Kiểm soát network/service authentication hoặc API tự verify |
| Gateway introspect token nhưng downstream tin header không ký/bảo vệ | Giả mạo danh tính/permission | mTLS, token nội bộ có chữ ký hoặc kênh trust rõ, không nhận từ public ingress |
| Gateway chia sẻ cache introspection giữa các API | Tái sử dụng quyền/audience ngoài ngữ cảnh | Ràng buộc cache với AS/issuer và Resource Server/policy |
| Header lặp được proxy hợp nhất | Request ambiguity/auth bypass | Từ chối hoặc chuẩn hóa có quy tắc thống nhất |
| Mesh/gateway chuyển token sai destination | Token bị lộ hoặc dùng nhầm API | Audience enforcement và allowlist đích |

### 11.2. Gateway xác minh thay backend có được không?

Có thể, **nếu kiến trúc thiết kế ranh giới tin cậy chặt chẽ**:

1. Gateway xác minh token và audience/scope theo policy được phê duyệt.
2. Client không thể truy cập trực tiếp backend ngoài gateway.
3. Identity context chuyển từ gateway sang backend được bảo vệ và không thể bị client giả mạo.
4. Backend vẫn thực hiện **object-level authorization** phù hợp với dữ liệu.
5. Khi thêm endpoint, scope hoặc audience mới, policy gateway/backend được cập nhật cùng nhau.

Nếu không đáp ứng các điều kiện trên, downstream cần tự xác minh token hoặc kết quả xác minh có bằng chứng nguồn tin cậy, thay vì tin bất kỳ `X-Auth-User`/`X-Scope` nào.

## 12. Bearer header và audience/scope: hai câu hỏi khác nhau

Giả sử AS cấp opaque token:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "operations-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Client có thể gửi cùng một chuỗi header Bearer tới nhiều API, nhưng:

| API đích | Header | Kiểm tra bắt buộc | Kết quả |
|---|---|---|---|
| Orders API | `Bearer AT1` | `aud=orders-api` và `orders:read` | Có thể cho phép nếu quyền dữ liệu đủ |
| Payments API | `Bearer AT1` | `aud=payments-api` | Từ chối vì sai audience |
| Orders API endpoint ghi | `Bearer AT1` | `orders:write` | Từ chối vì thiếu scope |
| Orders API, đơn hàng tenant khác | `Bearer AT1` | Quyền object/tenant | Từ chối dù scope đúng |
| Orders API sau revoke | `Bearer AT1` | `active` hiện tại | Từ chối sau khi cache hết hạn/invalidation |

**Header giống hệt không làm các request có cùng quyền.** Phân quyền gắn với **token đã được xác minh + resource đích + endpoint + object đang truy cập**.

### 12.1. Không tự chuyển tiếp Bearer token giữa microservice

Một backend nhận Bearer token dành cho `frontend-api`, sau đó muốn gọi `payments-api`. Không nên mặc nhiên forward cùng token khi audience không chứa `payments-api`. Nếu AS và kiến trúc hỗ trợ, có thể sử dụng **token exchange** theo RFC 8693 hoặc mô hình delegation/on-behalf-of để nhận token mới cho đúng audience và phạm vi được phép.

**Token exchange không tự cấp thêm quyền**: AS vẫn phải xác minh subject/actor, client, resource và scope.

## 13. Cache introspection và tác động lên Authorization header

Mỗi request của client có thể mang cùng bearer token cho đến khi token hết hạn. Với opaque token, RS có thể cache kết quả `active:true` cùng metadata để giảm độ trễ khi introspection.

Ví dụ AS trả:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Một TTL cache dương có thể được giới hạn:

```text
cache_ttl = min(policy_cache_ttl, max(0, token_exp - now))
```

Giả sử chính sách cache 15 giây nhưng token chỉ còn 4 giây: không tiếp tục sử dụng cache dương quá mốc hết hạn token.

### 13.1. Thu hồi không tự xóa header đang được client gửi

Khi AS revoke token, client hoặc kẻ tấn công **vẫn có thể gửi**:

```http
Authorization: Bearer AT1
```

nhưng AS có thể trả `active:false` cho introspection mới. Nếu RS đang cache `active:true` còn TTL, token **có thể vẫn được chấp nhận trong khoảng trễ**. Vì vậy cần TTL hợp lý, invalidation khi cần hoặc kiểm tra mới ở thao tác nhạy cảm.

### 13.2. Cache key và rò token

Không nên đưa nguyên bearer token vào cache key dễ xuất hiện trong dashboard, tracing hay log. Có thể dùng **HMAC/fingerprint** làm khóa cache, gắn với **issuer/AS và Resource Server/policy** để ngăn dùng kết quả sai ngữ cảnh.

Cache không được sống lâu hơn hạn token, không tự gia hạn vì AS outage và không được dùng dữ liệu scope/audience cũ sau khi có kết quả `active:false` mới đáng tin.

### 13.3. Khi introspection không khả dụng

- Nếu có **cache dương còn hạn** phù hợp policy, RS có thể dùng kết quả đã xác minh trong TTL.
- Nếu không có cache hợp lệ, **fail closed** và trả lỗi dịch vụ theo hợp đồng.
- **Không** tự chấp nhận token chỉ vì header Bearer có cú pháp đúng.
- **Không** coi timeout là chứng cứ token đã bị thu hồi.
- Cần timeout, retry/backoff và circuit breaker để tránh một đợt outage AS khiến gateway tạo retry storm.

## 14. Sender-constrained token: không phải cứ có access token là dùng Bearer

Bearer thuần túy có nguy cơ replay khi chuỗi bị sao chép. OAuth 2.0 hỗ trợ các cơ chế **sender-constrained access token** trong những profile nhất định.

### 14.1. DPoP

Với DPoP (RFC 9449), client có thể được cấp access token ràng buộc với một khóa công khai. API nhận:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
```

API cần xác minh proof (chữ ký/khóa, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu có), ràng buộc khóa của token và audience/scope/expiry. **Không được hạ cấp DPoP token thành `Authorization: Bearer ...`** chỉ vì token introspection báo `active:true`.

### 14.2. mTLS-bound access token

Với mTLS certificate-bound access token (RFC 8705), access token có thể vẫn được trình bày qua:

```http
Authorization: Bearer <certificate-bound-access-token>
```

nhưng Resource Server phải xác minh **chứng thư của client** khớp ràng buộc được AS xác nhận. Vì vậy, **`token_type=Bearer` không luôn đồng nghĩa “không có sender constraint”**. Cần xét metadata `cnf`/profile và bằng chứng của kết nối hiện tại.

### 14.3. Không suy ra cơ chế từ định dạng opaque/JWT

Opaque token và JWT đều có thể là bearer; cũng có thể nằm trong một mô hình sender-constrained. Chính **hợp đồng AS–RS và token metadata đã xác minh** quyết định cơ chế được phép, không phải số dấu chấm hoặc độ dài token.

## 15. Lưu trữ và log Authorization header an toàn

### 15.1. Chặn rò rỉ tại mọi lớp

Những nơi hay làm lộ bearer token:

- HTTP access log của reverse proxy, gateway hoặc sidecar.
- Application log ghi nguyên request headers.
- Distributed tracing và APM tự thu thập header.
- Debug dump, exception và crash report.
- Công cụ hỗ trợ khách hàng thu thập HAR/network trace.
- Browser extension, XSS hoặc malware lấy token ở frontend.
- Process arguments, shell history hoặc notebook dùng token thật.

Chính sách nên có: **xóa hoặc mask `Authorization` và form field `token` trước khi log**, hạn chế quyền xem telemetry, TTL dữ liệu audit và quy trình thu hồi khi sự cố. Mask ở một tầng không đủ nếu các tầng khác vẫn giữ nguyên header.

### 15.2. Không log token thô để “dễ debug”

Sai:

```text
INFO request Authorization: Bearer AT1-opaque-secret
```

Đúng hơn:

```text
INFO request_id=abc123 auth_scheme=Bearer
     token_fingerprint=<non-reversible-server-side-HMAC>
     introspection_active=true audience_match=true scope_match=true
```

**Fingerprint/HMAC** không phải lý do để công bố mọi metadata người dùng; vẫn cần giới hạn quyền đọc và retention. Không ghi `client_secret` hay raw refresh token ở bất kỳ lớp nào.

### 15.3. Phòng chống request/header injection

HTTP server, gateway và framework hiện đại có kiểm tra cấu trúc header, nhưng application cũng cần tránh:

- Ghép giá trị header trực tiếp vào log/template/HTTP response chưa được xử lý.
- Chấp nhận CR/LF điều khiển trong chuỗi header do client đưa.
- Ghép nhiều credential thành một mà không xác định quy tắc.
- Tự viết parser dựa trên dấu phẩy, dấu chấm hoặc `split(" ")` không kiểm soát.

Cách an toàn là dùng parser HTTP đã được kiểm thử, **giới hạn kích thước**, phát hiện credential trùng và chỉ đưa token thô vào chức năng xác minh đã được bảo vệ.

## 16. Pseudocode Resource Server: từ header đến quyết định

Giả mã sau cho thấy cách API sử dụng Bearer header cùng introspection. Đây **không phải code production**; triển khai thực cần xử lý TLS, AS authentication, token grammar, retry/cache, sender constraint và kiểm tra quyền nghiệp vụ.

```text
authorize_orders_get(request, order_id):
    header_values = get_all_authorization_headers(request)
    if count(header_values) != 1:
        return HTTP_401_OR_INVALID_REQUEST

    token = parse_single_bearer_credential(header_values[0])
    if token invalid:
        return HTTP_401_OR_INVALID_REQUEST

    verified = introspect_or_use_valid_cache(
        token,
        configured_trusted_authorization_server,
        orders_api_introspection_credentials,
        context="orders-api"
    )

    if verified.service_failure:
        return HTTP_503
    if verified.introspection_caller_auth_failed:
        audit_internal_credentials_error()
        return HTTP_503
    if verified.http_status != 200 or invalid_json(verified.body):
        return HTTP_503

    metadata = verified.body
    if type(metadata.active) != BOOLEAN:
        return HTTP_503
    if metadata.active == false:
        return HTTP_401_INVALID_TOKEN

    if not audience_matches(metadata.aud, "orders-api"):
        return HTTP_401_INVALID_TOKEN
    if not allowed_token_type_and_sender_binding(metadata, request):
        return HTTP_401_INVALID_TOKEN
    if not token_within_time_policy(metadata):
        return HTTP_401_INVALID_TOKEN
    if not scope_set(metadata.scope).contains_exact("orders:read"):
        return HTTP_403_INSUFFICIENT_SCOPE
    if not principal_can_read_order(metadata.sub, order_id):
        return HTTP_403_OR_404_AS_POLICY

    return ALLOW
```

Những bất biến phải duy trì:

1. `Authorization` **có đúng một credential được phép**, không nhập nhằng với token từ query/body.
2. Cú pháp header đúng **không** bỏ qua introspection.
3. `active:true` **không** bỏ qua scope/audience/expiry/quyền dữ liệu.
4. Sender-constrained token phải có **bằng chứng của request hiện tại**.
5. AS lỗi không khiến API **tự động cho phép** request.

## 17. Tình huống thực tế: Orders API qua gateway

Một nền tảng có `Orders Portal`, `Orders API` và `Payments API`. AS phát hành opaque access token cho Orders Portal:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Portal gửi:

```http
GET /orders/123 HTTP/1.1
Host: gateway.example.test
Authorization: Bearer AT-opaque-orders
```

Gateway nhận header, chuyển đến Orders API theo route đã cấu hình. Tùy kiến trúc, gateway có thể introspect và truyền identity context được bảo vệ, hoặc backend tự introspect. Hai mô hình đều cần đảm bảo **không thể bypass bước xác minh**.

| Tình huống | Header từ client | Điều kiện thực tế | Kết quả đúng |
|---|---|---|---|
| Đọc đơn hàng trong tenant được phép | Bearer AT-Orders | `active:true`, đúng aud/scope, đúng tenant | Cho phép |
| Ghi đơn hàng | Cùng Bearer AT-Orders | Thiếu `orders:write` | 403 / `insufficient_scope` |
| Gọi Payments API | Cùng Bearer AT-Orders | Sai `aud=payments-api` | Từ chối token |
| Đọc đơn hàng tenant khác | Cùng Bearer AT-Orders | Thiếu object-level permission | Từ chối |
| Token đã bị revoke | Cùng Bearer AT-Orders | Introspection mới `active:false` | 401 / `invalid_token` |
| Gateway ghi nguyên `Authorization` vào log | Header có raw token | Rò bearer credential | Bịt log và xử lý sự cố token |
| Proxy loại mất header | Không có Authorization tại backend | Thiếu credential sau forward | Từ chối hoặc sửa cấu hình; không cho qua ẩn |
| AS timeout, cache đã hết hạn | Bearer có cú pháp đúng | Không thể xác minh | Fail closed, lỗi dịch vụ |
| Client gửi hai `Authorization` | Credential nhập nhằng | Có thể gây HTTP parser disagreement | Từ chối theo policy |

**Bài học từ tình huống:** `Authorization: Bearer ...` là cách token được **mang qua HTTP**, không phải bằng chứng token được **cấp đúng quyền**. Tính an toàn phụ thuộc toàn bộ chuỗi gateway → RS → AS → policy.

## 18. Kiểm thử Authorization header và xử lý lỗi

Một bộ test cần bao phủ **cú pháp**, **logic token**, **các lớp trung gian** và **khả năng chịu lỗi**.

| Ca kiểm thử | Request hoặc trạng thái | Kỳ vọng |
|---|---|---|
| Header Bearer hợp lệ | `Authorization: Bearer AT1` | Qua bước parse, tiếp tục introspection |
| Scheme viết thường | `authorization: bearer AT1` | Parser hỗ trợ quy tắc HTTP |
| Token khác chữ hoa/thường | `ATx` và `atx` | Không tự chuyển thành cùng token |
| Không có header | API yêu cầu access token | 401/challenge Bearer phù hợp |
| Header chỉ có scheme | `Authorization: Bearer` | Từ chối |
| Token trong dấu nháy | `Authorization: Bearer "AT1"` | Từ chối cú pháp sai |
| Hai header Authorization | Request có hai credential | Từ chối/invalid request an toàn |
| Header chứa dấu phẩy/ghép nhiều token | `Bearer A, Bearer B` | Không chọn tùy tiện |
| API nhận Basic | `Authorization: Basic ...` | Không coi credential Basic là Bearer |
| Token query/body đi kèm Bearer header | Một token truyền nhiều cách | Từ chối/invalid request theo policy |
| Token opaque không chứa dấu chấm | Token vẫn có thể hợp lệ | Không ép token phải theo định dạng JWT |
| Token bị sửa một ký tự | Không còn đúng secret | Introspection inactive/không hợp lệ |
| Token hết hạn | `exp <= now` | 401 / invalid_token khi thích hợp |
| Token bị thu hồi | AS trả `active:false` | 401 / invalid_token |
| HTTP 200 introspection, `active:false` | Có response hợp lệ nhưng token không active | Không cho phép |
| Scope thiếu | Active, đúng audience, thiếu `orders:write` | 403 / insufficient_scope |
| Audience sai | Active, scope đúng, `aud=payments-api` | Từ chối |
| Sai tenant/object | Active và scope đúng | Từ chối theo dữ liệu nghiệp vụ |
| Credential RS introspection sai | AS trả HTTP 401 tại introspection | Lỗi nội bộ, không kết luận user token bị revoke |
| AS timeout/5xx | Không có cache dương còn hạn | Fail closed, lỗi dịch vụ |
| Cache stale sau revoke | Dương cũ chưa hết TTL | Đo độ trễ; không vượt TTL/invalidation policy |
| Gateway loại Authorization | Backend không thấy token | Không tự cho phép |
| Bypass gateway | Request trực tiếp tới backend | Bị chặn hoặc backend tự xác minh |
| CORS preflight | Browser gửi OPTIONS trước GET | Xử lý preflight theo policy, không yêu cầu bearer nghiệp vụ |
| Log redaction | Request có token thật | Không xuất raw token trong log/tracing |
| DPoP token dùng như Bearer | Token cần proof nhưng request không có | Từ chối, không downgrade |
| mTLS-bound token sai cert | Bearer header có token còn active | Từ chối do sender binding |

Nên chạy test cả **HTTP/1.1 và HTTP/2**, qua gateway thực tế, load balancer, API middleware và AS nhiều instance. Unit test parser đơn lẻ không thể phát hiện mọi lỗi forward/redaction/header merging trong hệ thống phân tán.

## 19. Những hiểu lầm cần tránh

**“Authorization header tự mã hóa token.”** Sai. Header chỉ mang credential; TLS và biện pháp bảo vệ ở từng thành phần mới giúp giữ bí mật.

**“Bearer nghĩa là JWT.”** Sai. Opaque token và JWT access token đều có thể được dùng theo scheme Bearer.

**“Token có ba phần ngăn bởi dấu chấm mới hợp lệ.”** Sai. Opaque access token không cần có cấu trúc JWT; phải theo cơ chế phát hành/xác minh của AS.

**“Gửi header đúng là API phải cho phép.”** Sai. API còn cần kiểm tra `active`, audience, scope, hạn dùng, sender constraint và quyền trên đối tượng.

**“`Authorization` và `WWW-Authenticate` là cùng một header.”** Sai. `Authorization` do client gửi; `WWW-Authenticate` là challenge do server trả.

**“Resource Server dùng Bearer của user để tự xác thực introspection.”** Sai trong mô hình tiêu chuẩn: RS có credential riêng, token cần kiểm tra ở form body `token`.

**“Gửi token trong URL cũng bảo mật vì dùng HTTPS.”** Chưa đủ. URL có thể xuất hiện ở log, lịch sử, monitoring và referer; ưu tiên header.

**“Chỉ cần CORS đúng thì request đã được ủy quyền.”** Sai. CORS là kiểm soát truy cập phản hồi trong môi trường browser, không thay OAuth authentication/authorization.

**“Gateway đã nhận header thì backend có thể tin bất kỳ `X-User-Id` nào.”** Sai. Header nội bộ phải được bảo vệ và không thể bị client giả mạo.

**“Token bị thu hồi thì header sẽ biến mất.”** Sai. Client vẫn có thể tiếp tục gửi token, nhưng AS/RS phải từ chối khi trạng thái không còn hợp lệ.

**“AS timeout thì nhận Bearer token có dạng đúng là đủ.”** Sai. Không có xác minh tin cậy hoặc cache còn hạn phải fail closed.

**“`token_type=Bearer` nghĩa là không cần kiểm tra mTLS.”** Không luôn đúng. Token có thể bị ràng buộc với chứng thư theo profile; RS phải áp dụng đúng sender binding.

**“Có thể đổi DPoP sang Bearer cho dễ debug.”** Sai. Bỏ proof sẽ làm suy yếu cơ chế chống replay/đánh cắp token.

## 20. Checklist triển khai Authorization header

1. **Client gửi token đúng nơi:** `Authorization: Bearer <access-token>` qua HTTPS tới Resource Server được cấp quyền.
2. **Không dùng ID token hoặc refresh token để gọi API** thay access token.
3. **Giữ nguyên credential:** không lowercase, cắt, tự mã hóa lại hoặc parse opaque token thành JWT.
4. **Parser header chặt:** nhận đúng một credential, xác minh scheme và cú pháp, xử lý duplicate/merged header an toàn.
5. **Giới hạn request/header size** và từ chối dữ liệu điều khiển/format không hợp lệ.
6. **Issuer/introspection endpoint tin cậy**, không lấy endpoint kiểm tra token từ dữ liệu client tùy ý.
7. **Tách credential Resource Server:** introspection được AS xác thực riêng, token đang tra cứu gửi ở body form theo RFC 7662.
8. **Kiểm tra `active` đúng kiểu boolean** và xử lý `active:false` trước khi cấp quyền.
9. **Kiểm tra audience, scope, expiry và sender constraint** theo policy API.
10. **Kiểm tra quyền dữ liệu cụ thể/tenant** sau khi token đã vượt qua các điều kiện bảo mật.
11. **Phân biệt 401/403/503** và trả `WWW-Authenticate`/`invalid_token`/`insufficient_scope` đúng ngữ cảnh.
12. **Không để raw bearer token vào URL, log, trace, exception hoặc telemetry**; có cơ chế redaction ở mọi lớp.
13. **Gateway và backend có ranh giới trust rõ**, ngăn bypass và header nội bộ giả mạo.
14. **CORS đúng cho browser request**, nhưng không dùng CORS thay authentication/authorization.
15. **Cache introspection có TTL giới hạn** theo `exp`/policy; xử lý thu hồi và invalidation.
16. **Fail closed khi AS lỗi** và không có cache dương còn hạn; đặt timeout, retry/backoff.
17. **Hỗ trợ sender-constrained token đúng profile**, tránh hạ cấp DPoP hoặc bỏ kiểm tra mTLS.
18. **Kiểm thử end-to-end** qua HTTP/1.1, HTTP/2, gateway, proxy, auth middleware và các ca token sai.

## 21. Kết luận

**Authorization header** là cách chuẩn để client trình bày **Bearer access token** với Resource Server theo RFC 6750. Với **opaque access token**, header mang một chuỗi credential khó đoán nhưng **không trực tiếp mang bằng chứng scope, audience hay trạng thái hiệu lực**. Resource Server phải xác minh token qua introspection của AS hoặc cơ chế tin cậy tương đương, rồi áp dụng quyền theo endpoint, đối tượng và tenant.

Sự an toàn phụ thuộc vào **cú pháp header đúng, TLS, giữ bí mật token, phân biệt các chiều sử dụng credential, kiểm tra `active`/audience/scope/hạn dùng, xử lý `WWW-Authenticate`/401/403 chính xác, bảo vệ gateway/proxy, quản lý caching/thu hồi và fail-closed**. Khi hệ thống dùng DPoP hoặc mTLS-bound token, còn phải kiểm tra bằng chứng sở hữu tương ứng thay vì coi mọi credential là Bearer thuần túy.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), **RFC 6750 (OAuth 2.0 Bearer Token Usage)**, RFC 7009 (Token Revocation), **RFC 7662 (Token Introspection)**, RFC 8414 (Authorization Server Metadata), RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens), RFC 8693 (OAuth 2.0 Token Exchange), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice) và RFC 9110 (HTTP Semantics).
