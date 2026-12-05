# Nhận bearer token tại Resource Server

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **Bearer access token** là gì và Resource Server (RS) nhận token ở đâu trong một HTTP request.
- Phân tích header `Authorization: Bearer <token>` theo OAuth 2.0 Bearer Token Usage (RFC 6750), bao gồm trường hợp thiếu, sai cú pháp hoặc có nhiều nguồn token.
- Phân biệt rõ **nhận/trích xuất token**, **xác minh token** và **cấp quyền thực hiện thao tác**.
- Mô tả cách RS chuyển opaque access token đến Authorization Server (AS) để **introspection** theo RFC 7662; kiểm tra `active`, audience, scope, thời hạn và quyền nghiệp vụ.
- Trả lỗi 400/401/403/503 đúng bối cảnh và không làm lộ token trong response, log, URL hay trace.
- Thiết kế điểm nhận token an toàn khi có API gateway, reverse proxy, caching, thu hồi và sự cố kết nối tới AS.

## 1. Bearer token là gì và ai nhận?

**Bearer token** là token được sử dụng theo cơ chế: bên nào **sở hữu giá trị token hợp lệ** đều có thể trình token để yêu cầu quyền truy cập trong phạm vi token được cấp. Theo [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), RS hỗ trợ kiểu xác thực Bearer thông qua HTTP header `Authorization`.

Trong OAuth 2.0, một luồng điển hình là:

1. **Client** được AS cấp access token thông qua một grant phù hợp.
2. Client gửi access token khi gọi API của **Resource Server**.
3. RS đọc token và xác minh token bằng cơ chế tin cậy.
4. RS kiểm tra token có đúng mục đích, đủ quyền truy cập endpoint và có quyền đối với dữ liệu cụ thể.
5. RS cho phép hoặc từ chối request và trả phản hồi phù hợp.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Authorization: Bearer <opaque-token>
    RS->>RS: Trích xuất Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, scope, aud, exp, sub...
    RS->>RS: Kiểm tra trạng thái, phạm vi và quyền đơn hàng
    RS-->>C: 200 nếu hợp lệ / 4xx hoặc 5xx phù hợp
~~~

Trong module này, **opaque access token** được coi là chuỗi không thể tự diễn giải bởi RS. RS không giải mã token để suy ra danh tính, scope hoặc ngày hết hạn; RS thường hỏi AS bằng **token introspection**. Chuỗi token có thể trông như sau (chỉ là dữ liệu giả):

~~~text
opq_Y6vN1tH8pQ4sR7xK2
~~~

Không thể kết luận token đó còn hiệu lực hay dành cho API nào chỉ bằng cách nhìn chuỗi.

**Điểm cần nhớ:** **nhận được Bearer token ≠ token hợp lệ ≠ request được phép thực hiện.** Đây là ba bước kiểm tra tách biệt.

## 2. Nhận token trong HTTP Authorization header

### 2.1. Cách gửi khuyến nghị

Client gửi một HTTP request tới RS:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_Y6vN1tH8pQ4sR7xK2
Accept: application/json
~~~

Cấu trúc chính gồm:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Authorization** | Tên HTTP header | Nơi Client trình thông tin ủy quyền cho RS. |
| **Bearer** | Tên authentication scheme | Báo rằng giá trị theo sau là Bearer token. |
| **Một hoặc nhiều dấu cách** | `Bearer <token>` | Phân cách scheme với giá trị token theo cú pháp của Bearer. |
| **Token** | `opq_Y6vN1tH8pQ4sR7xK2` | Giá trị bí mật cần giữ **nguyên vẹn**, dùng để xác minh. |

RFC 6750 yêu cầu Resource Server **hỗ trợ phương thức dùng header Authorization**. OAuth 2.0 cũng mô tả cách chuyển token qua form body hoặc URI query trong những điều kiện nhất định, nhưng **header là lựa chọn ưu tiên**. Với API mới, nên định rõ hợp đồng chỉ nhận token từ Authorization header trừ khi có yêu cầu tương thích được đánh giá riêng.

Các lưu ý khi đọc header:

- Tên header `Authorization` và tên scheme `Bearer` được so khớp không phân biệt chữ hoa/chữ thường theo ngữ nghĩa HTTP; **giá trị token phải được giữ nguyên chữ hoa/chữ thường**.
- RS phải trích xuất đúng **một** credential Bearer cho request. Không nối các token, không tự thử lần lượt nhiều token.
- Token không nhất thiết có dạng JWT ba phần hoặc Base64 có thể giải mã. Opaque token nên được xem là dữ liệu không có cấu trúc do AS phát hành.
- Không đưa token vào log/debug, dù request bị từ chối. Việc kiểm tra cú pháp chỉ nhằm lấy token; nó không chứng minh token do AS cấp.

### 2.2. Cú pháp Bearer và xử lý input lỗi

Theo RFC 6750, cú pháp Bearer credential có dạng:

~~~text
Authorization: Bearer <b64token>

b64token = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
~~~

Ký hiệu `b64token` là tên quy tắc cú pháp của RFC, **không có nghĩa RS phải Base64-decode opaque token**. Chuỗi token hợp lệ theo một AS có thể khác nhau về độ dài; RS có thể áp dụng giới hạn kích thước header và token phù hợp chính sách để giảm nguy cơ DoS.

Các ví dụ cần phân biệt:

| Request | Hướng xử lý |
|---|---|
| `Authorization: Bearer opq_ABC123` | Trích xuất chuỗi, sau đó xác minh; chưa được tự cấp quyền. |
| Không có `Authorization` | Trả Bearer challenge thích hợp nếu endpoint yêu cầu token. |
| `Authorization: Bearer` | Credential thiếu giá trị, coi là request sai định dạng. |
| `Authorization: Basic ...` | Scheme không phải Bearer; nếu endpoint chỉ hỗ trợ Bearer, không dùng credential này để gọi introspection. |
| `Authorization: Bearer tokenA tokenB` | Sai cú pháp; không tự lấy một phần rồi cho qua. |
| Hai header `Authorization` hoặc hai credential không rõ ràng | Từ chối request thay vì ngầm ưu tiên một giá trị. |
| `Authorization: Bearer opq_abc` kèm `access_token` ở query | Không âm thầm chọn token thứ nhất hay thứ hai; xử lý theo chính sách chống nhiều phương thức truyền token. |

Trong triển khai, **web server, framework hoặc reverse proxy có thể chuẩn hóa header** trước khi middleware chạy. RS cần dựa vào API đọc header có thể nhận biết tình huống trùng lặp hoặc cấu hình proxy loại bỏ request mơ hồ. Việc đọc và so khớp header phải nhất quán giữa gateway và ứng dụng để tránh hai tầng hiểu các credential khác nhau.

### 2.3. Vì sao tránh query parameter và form body?

RFC 6750 đề cập các cách đưa access token qua:

- **Authorization request header:** `Authorization: Bearer <token>`; phương thức chuẩn được khuyến nghị.
- **Form-encoded body:** chỉ trong điều kiện giới hạn của RFC; không phải phương thức phổ biến cho API JSON.
- **URI query parameter:** `?access_token=<token>`; được nêu trong RFC nhưng **không nên sử dụng** vì dễ rò rỉ qua URL và hạ tầng trung gian.

Ví dụ cần tránh:

~~~http
GET /orders/123?access_token=opq_Y6vN1tH8pQ4sR7xK2 HTTP/1.1
Host: api.example.test
~~~

URL thường đi vào proxy log, browser history, monitoring, analytics hoặc liên kết được chia sẻ; token có thể bị lộ ngoài ý muốn. Khi thiết kế API, nên **không hỗ trợ query token** để giảm đường nhận token và tránh mơ hồ.

RFC 6750 cũng quy định Client **không được dùng nhiều phương thức truyền token trong cùng một request**. Một RS cần chính sách rõ ràng đối với request cố tình gửi token qua nhiều vị trí; không thử từng vị trí cho tới khi tìm ra token hợp lệ.

## 3. Trích xuất token khác xác minh token

Sau khi nhận HTTP request, RS đi qua các lớp quyết định sau:

| Lớp | Câu hỏi cần trả lời | Nguồn bằng chứng |
|---|---|---|
| **1. Trích xuất** | Request có đúng một Bearer credential theo hợp đồng API không? | HTTP header qua parser đáng tin. |
| **2. Xác minh** | Token đang hoạt động và được AS tin cậy cấp/ghi nhận không? | Introspection hoặc cơ chế xác minh đáng tin. |
| **3. Ràng buộc API** | Token dành cho RS này, có scope đủ và còn trong thời hạn? | Metadata đáng tin và chính sách RS. |
| **4. Phân quyền dữ liệu** | Chủ thể có được thao tác với tài nguyên cụ thể không? | Quy tắc nghiệp vụ, dữ liệu sở hữu và các ràng buộc hệ thống. |

~~~mermaid
flowchart TD
    A["HTTP request tới RS"] --> B{"Đúng một Bearer token?"}
    B -->|"Thiếu"| C["401 + Bearer challenge"]
    B -->|"Sai cú pháp / nhiều token"| D["400 invalid_request hoặc lỗi theo chính sách"]
    B -->|"Có"| E["Xác minh với AS / cache còn hiệu lực"]
    E --> F{"Kết quả tin cậy?"}
    F -->|"AS lỗi / timeout"| G["503: không thể xác minh"]
    F -->|"Có"| H{"active === true?"}
    H -->|"Không"| I["401 invalid_token"]
    H -->|"Có"| J{"Đúng aud, thời hạn, scope?"}
    J -->|"Sai audience / hết hạn"| I
    J -->|"Thiếu scope"| K["403 insufficient_scope"]
    J -->|"Đúng"| L{"Được phép truy cập tài nguyên cụ thể?"}
    L -->|"Không"| M["403/404 theo chính sách"]
    L -->|"Có"| N["Thực thi API"]
~~~

**Vì sao cần bốn lớp?** Một token có thể đang hoạt động và có scope `orders:read`, nhưng được cấp cho `payments-api`; orders-api phải từ chối. Ngay cả khi audience đúng, `user-42` vẫn không mặc nhiên được xem đơn hàng của `user-99`.

## 4. Resource Server xác minh opaque token qua introspection

### 4.1. RS là bên gọi, không phải Client công khai

Với mô hình opaque token phổ biến, RS gửi token tới **introspection endpoint** của AS theo [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_Y6vN1tH8pQ4sR7xK2&token_type_hint=access_token
~~~

Ở request thật, tham số `token` phải được **form URL-encode đúng chuẩn**. `token_type_hint=access_token` là gợi ý tùy chọn, không thay thế xác minh; AS có thể bỏ qua hint.

AS bảo vệ endpoint bằng xác thực/ủy quyền RS phù hợp với hệ thống. Basic authentication ở ví dụ là một khả năng; AS cũng có thể hỗ trợ các phương thức khác. **Không dùng credential của RS ở SPA/mobile hay nhận introspection URL từ input Client.**

Vì Bearer token mang quyền truy cập khi bị chiếm đoạt, **Client → RS** và **RS → AS** cần được bảo vệ bằng TLS; RS cũng cần xác minh máy chủ AS. Giữ token khỏi URL, log, trace và thông báo lỗi.

### 4.2. Phản hồi đang hoạt động

AS có thể trả:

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

**Đây là phản hồi ví dụ**, không phải danh sách trường bắt buộc. Theo RFC 7662, trường bắt buộc trong phản hồi introspection là **`active`** dạng Boolean. Các trường `scope`, `aud`, `exp`, `client_id`, `sub`, `iss` là **tùy chọn**; AS có thể giới hạn metadata theo loại token và quyền của RS đang hỏi.

- **active:** AS đánh giá token đang hoạt động trong ngữ cảnh introspection.
- **scope:** các quyền đã được cấp, thường là chuỗi các scope phân cách bởi dấu cách.
- **aud:** tập tài nguyên/audience đích mà token được phép dùng; cần đối chiếu với `orders-api`.
- **exp / nbf:** thời điểm hết hạn / bắt đầu hiệu lực nếu được cung cấp; sử dụng NumericDate tính theo **giây Unix**, không phải mili giây.
- **sub:** chủ thể gắn với token, không tự động cho phép truy cập mọi dữ liệu của chủ thể khác.
- **client_id:** định danh Client được cấp token, không phải scope hay bằng chứng quyền nghiệp vụ.

**RS phải kiểm tra audience theo hợp đồng tin cậy với AS.** Nếu metadata thiếu một trường mà chính sách RS cần, phải có ràng buộc tin cậy khác đã được thiết kế, hoặc **từ chối request**; không diễn giải trường vắng mặt thành “được phép tất cả”.

### 4.3. Phản hồi không hoạt động

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Đây là kết quả introspection hợp lệ: token **không hoạt động**. Nó có thể đã hết hạn, bị thu hồi, không tồn tại hoặc AS không tiết lộ thông tin cho bên hỏi. Không suy ra chính xác nguyên nhân chỉ từ `active: false`.

**HTTP 200 ở introspection không có nghĩa Bearer token hợp lệ.** RS phải kiểm tra `active === true` trước khi đánh giá quyền.

Nếu introspection endpoint trả **401 vì credential RS sai**, **5xx**, **timeout** hoặc JSON sai schema, RS chưa có kết quả xác minh tin cậy. Đây là lỗi phụ thuộc/cấu hình cần xử lý an toàn, **không được tự chuyển thành `active: true`** và cũng không gán sai là “token đã bị thu hồi”.

## 5. Mã giả cho lớp nhận Bearer token

Ví dụ sau tách phần **đọc HTTP header** khỏi phần **xác minh token** và **phân quyền tài nguyên**. Đây là mã giả độc lập ngôn ngữ, không phải một middleware sản xuất hoàn chỉnh.

~~~text
function authenticateAndAuthorize(request):
    // Bước 1: chỉ nhận đúng một header Authorization.
    authHeaders = request.getAllHeaderValues("Authorization")
    if authHeaders.count == 0:
        return 401 with WWW-Authenticate: Bearer realm="orders-api"
    if authHeaders.count != 1:
        return 400 with Bearer error="invalid_request"

    // Bước 2: kiểm tra scheme/cú pháp, không giải mã token.
    auth = parseAuthorizationHeader(authHeaders[0])
    if auth.scheme case-insensitively != "Bearer":
        return 401 with Bearer challenge
    if auth.token missing or not matchesSupportedBearerSyntax(auth.token):
        return 400 with Bearer error="invalid_request"
    if request.alsoContainsTokenInQueryOrBody:
        return 400 with Bearer error="invalid_request"

    // Bước 3: xác minh bằng AS tin cậy.
    // Endpoint, credential, timeout phải là cấu hình phía RS.
    try:
        metadata = getUnexpiredTrustedIntrospectionResult(
            auth.token, expectedRS="orders-api"
        )
        if metadata is absent:
            metadata = postIntrospectionToConfiguredAS(auth.token)
            validateIntrospectionSchema(metadata)
            cacheWithinApprovedTTL(metadata)
    catch introspectionUnavailable or responseUntrusted:
        return 503 Service Unavailable

    if metadata.active is not exactly true:
        return 401 with Bearer error="invalid_token"
    if metadata.exp is present and now >= metadata.exp:
        return 401 with Bearer error="invalid_token"
    if metadata.nbf is present and now < metadata.nbf:
        return 401 with Bearer error="invalid_token"

    // Bước 4: đúng API và đủ scope.
    if not trustedAudienceMatches(metadata, "orders-api"):
        return 401 with Bearer error="invalid_token"
    if not scopeContains(metadata.scope, "orders:read"):
        return 403 with Bearer error="insufficient_scope"

    // Bước 5: kiểm tra quyền nghiệp vụ theo đơn hàng.
    principal = resolveTrustedPrincipal(metadata)
    if not mayReadOrder(principal, request.path.orderId):
        return 403 or 404 according to resource policy

    return continueProcessingRequest()
~~~

Khi một reverse proxy hoặc framework đã xử lý header trước middleware, `getAllHeaderValues` có thể không trả được mọi giá trị gốc; gateway cần chặn request trùng lặp/sai cú pháp từ sớm và bảo đảm một cách hiểu nhất quán. Những nhánh riêng như `OPTIONS` preflight, endpoint công khai, refresh/retry, nhiều issuer, clock skew và response challenge cần triển khai theo chính sách thực tế.

**Không được dùng tiêu chí “chuỗi bắt đầu bằng `opq_`” để xác minh token.** Tiền tố chỉ có ý nghĩa minh họa; kẻ tấn công có thể tự tạo chuỗi cùng tiền tố.

## 6. HTTP status và WWW-Authenticate khi RS từ chối

Lỗi thường gặp nằm ở việc RS trả **401 cho tất cả trường hợp**, hoặc coi lỗi AS là token sai. RFC 6750 đưa ra Bearer error codes và cách sử dụng `WWW-Authenticate`.

| Trường hợp | Phản hồi thông dụng | Cách Client hiểu |
|---|---|---|
| Không có thông tin xác thực | **401**, challenge `Bearer` (thường không kèm error). | Cần trình access token đúng. |
| Cú pháp Bearer hỏng, nhiều phương thức truyền token | **400**, có thể `invalid_request`. | Sửa request; không thử từng token. |
| Token không được chấp nhận, hết hạn, inactive hoặc sai audience | **401**, `invalid_token` khi thích hợp. | Ngừng dùng token; xin token mới nếu có luồng hợp lệ. |
| Token hợp lệ nhưng thiếu scope | **403**, `insufficient_scope`. | Cần quyền bổ sung đúng quy trình; refresh cùng quyền không tự giải quyết. |
| Token hợp lệ nhưng không có quyền trên đối tượng cụ thể | **403** hoặc **404** theo chính sách API. | Không được phép truy cập tài nguyên đó. |
| Không thể xác minh vì AS timeout/lỗi/cấu hình sai | Thường có thể **503** hoặc lỗi phụ thuộc phù hợp. | Xử lý sự cố tạm thời; không suy ra token bị thu hồi. |

**Không có token:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

**Token không hợp lệ:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Token thiếu scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store
~~~

Các đoạn này là ví dụ. Không đưa giá trị token, credential introspection hoặc chi tiết nội bộ vào header `error_description`. Đối với lỗi AS, RS nên giữ **mã lỗi phân biệt sự cố phụ thuộc với lỗi token**, để Client không lặp vô hạn luồng đăng nhập hoặc refresh.

## 7. Nhận token khi có API gateway hoặc reverse proxy

Trong sản phẩm thực tế, HTTP request có thể đi qua nhiều tầng:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS + Authorization: Bearer"| G["API Gateway / Reverse Proxy"]
    G -->|"Kênh tin cậy + thông tin xác thực được bảo vệ"| RS["Resource Server"]
    RS -->|"Introspection qua TLS"| AS["Authorization Server"]
    AS -->|"active + metadata"| RS
    RS -->|"Quyết định và phản hồi"| G
    G --> C
~~~

Những câu hỏi cần giải quyết trước khi triển khai:

1. **TLS kết thúc ở đâu?** Nếu TLS termination tại gateway, đường từ gateway đến RS vẫn cần bảo vệ phù hợp (ví dụ TLS/mTLS hoặc mạng tin cậy có kiểm soát), vì Bearer token và dữ liệu request vẫn nhạy cảm.
2. **Gateway chuyển tiếp Authorization header không?** Một số proxy bỏ hoặc dùng header này cho xác thực riêng. Cấu hình cần chỉ rõ RS sẽ tự xác minh Bearer hay gateway đã xác minh thay RS.
3. **Ai được phép ghi thông tin nhận dạng đã xác minh?** Nếu gateway xác minh token rồi chuyển metadata nội bộ, RS chỉ được tin header/identity context từ **gateway đã được xác thực**, và phải chặn Client tự gửi giả mạo các header đó.
4. **Có thể có hai header Authorization?** Gateway và RS phải xử lý nhất quán, tránh parser khác nhau giữa tầng ngoài và tầng trong.
5. **Có nhiều API/tenant/AS?** RS phải dùng ánh xạ AS và audience được cấu hình tin cậy; không để Client chỉ định introspection endpoint tùy ý.

### Hai mô hình phân chia trách nhiệm

**Mô hình A — RS tự xác minh:** Gateway chuyển tiếp token đến RS an toàn; RS gọi AS và thực thi toàn bộ chính sách. Đơn giản để xác định trách nhiệm nhưng mỗi RS phải có cấu hình xác minh đúng.

**Mô hình B — Gateway kiểm tra token:** Gateway có thể introspect rồi đưa ngữ cảnh đã xác thực tới RS qua kênh nội bộ. RS cần bảo đảm **chỉ gateway tin cậy mới có thể tạo ngữ cảnh đó**, không bỏ qua kiểm tra scope/audience/quyền nghiệp vụ nếu gateway chưa thực thi đầy đủ. Để giảm rủi ro, chặn truy cập trực tiếp tới RS từ mạng không đáng tin và loại bỏ header identity do Client tự khai.

Không nên “xác thực hai lần” hoặc “tin mù quáng kết quả proxy” theo mặc định; kiến trúc phải mô tả rõ **thành phần nào xác minh gì** và cách bảo vệ ranh giới giữa chúng.

## 8. Scope, audience và quyền nghiệp vụ sau khi nhận token

Một RS thường có nhiều endpoint với yêu cầu khác nhau:

| Endpoint | Scope tối thiểu minh họa | Audience | Kiểm tra nghiệp vụ |
|---|---|---|---|
| `GET /orders/123` | `orders:read` | `orders-api` | Chủ thể có quyền xem đơn 123. |
| `POST /orders` | `orders:write` | `orders-api` | Chủ thể có quyền tạo đơn trong tài khoản liên quan. |
| `DELETE /orders/123` | `orders:delete` | `orders-api` | Chủ thể được phép hủy/xóa đơn trong trạng thái tương ứng. |

Đây là **chính sách ví dụ**, không phải scope chuẩn OAuth bắt buộc. Scope chỉ cho biết **nhóm thao tác được cấp**; audience giới hạn **RS đích**; còn chính sách nghiệp vụ quyết định **đối tượng được phép thao tác**.

Giả sử token có:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Trường hợp `GET /orders/123`: RS vẫn phải kiểm tra user-42 có sở hữu hoặc được cấp quyền đọc đơn 123. Trường hợp `DELETE /orders/123`: ngay từ scope đã không đủ quyền, dù token active và đúng audience.

Một token có audience `payments-api` không được RS chấp nhận tại `orders-api` chỉ vì hai API cùng AS hoặc scope trông tương tự. Kiểm tra audience chống **token substitution** giữa các dịch vụ.

## 9. Tính đến thời hạn và thu hồi khi dùng introspection cache

Nếu mỗi HTTP request đều gọi AS, RS chịu thêm độ trễ và tạo tải lớn cho endpoint introspection. **Caching kết quả introspection** giúp giảm các cuộc gọi mạng nhưng làm tăng thời gian RS có thể chấp nhận token đã bị thu hồi.

Ví dụ:

| Thời điểm | Sự kiện | Trạng thái RS |
|---|---|---|
| 10:00:00 | RS introspect token, nhận `active: true`. | Cache kết quả 30 giây. |
| 10:00:05 | AS thu hồi token do phát hiện thiết bị bị mất. | AS đã coi token inactive. |
| 10:00:10 | Client hoặc kẻ giữ bản sao token gọi RS. | RS có thể vẫn chấp nhận nếu cache còn hạn và các quyền khác đạt. |
| 10:00:30 | Cache RS hết hạn. | RS phải introspect lại để thấy `active: false` khi AS đã đồng bộ. |

Khoảng thời gian chấp nhận sau thu hồi trong ví dụ có thể lên đến **25 giây** tại RS này, chưa tính trễ đồng bộ AS hoặc nhiều instance RS.

Quy tắc cơ bản khi AS trả `exp`:

~~~text
remainingTokenLifetime = max(0, exp - currentTime)
positiveCacheTTL = min(policyMaxTTL, remainingTokenLifetime)
~~~

Đồng hồ và dữ liệu thời hạn phải dùng cùng đơn vị, thường là **giây Unix**. Nếu AS không trả `exp`, dùng TTL hữu hạn theo chính sách và hợp đồng AS/RS; không cache `active: true` vô thời hạn.

Cache phải đúng **AS/issuer, RS, tenant và ngữ cảnh bên introspect** nếu kết quả có thể khác nhau; giữ token/metadata khỏi log và khóa cache công khai. Có thể cache kết quả `active: false` rất ngắn theo chính sách, nhưng không nên tự suy đoán lý do inactive.

Khi AS bị lỗi và cache đã hết hạn, mặc định **fail closed**: RS không cấp quyền nếu không có xác minh đáng tin. Việc dùng **cache quá hạn** để tiếp tục phục vụ trong sự cố là quyết định rủi ro riêng, cần giới hạn rất rõ vì có thể chấp nhận token đã thu hồi.

## 10. Khả năng chịu lỗi khi nhận và xác minh token

Một API có thể nhận Bearer header đúng cú pháp nhưng không trả kết quả bình thường vì nhiều nguyên nhân khác nhau.

| Sự cố | Rủi ro | Cách xử lý |
|---|---|---|
| **AS timeout** | RS không xác minh được trạng thái token. | Timeout hữu hạn, retry giới hạn, báo lỗi phụ thuộc; không tự cho qua. |
| **AS trả 5xx/429** | Quá tải hoặc lỗi dịch vụ xác minh. | Backoff, giới hạn đồng thời, circuit breaker và đo tỷ lệ lỗi. |
| **Credential RS với AS hết hiệu lực** | Introspection bị AS từ chối. | Cảnh báo vận hành, cập nhật/rotate secret; không giải nghĩa là token bị thu hồi. |
| **AS trả JSON sai schema** | RS có thể chấp nhận `active` sai kiểu. | Validate response: `active` phải là Boolean; thiếu/sai thì không cấp quyền. |
| **Nhiều RS cache khác nhau** | Cùng token bị từ chối ở RS A nhưng tạm chấp nhận tại RS B. | Đo nút chậm nhất; TTL, sự kiện thu hồi và đồng bộ được thiết kế thống nhất. |
| **Gateway làm mất Authorization header** | RS tưởng Client thiếu token. | Sửa chính sách chuyển tiếp và quan sát log đã che token. |
| **Đầu vào token quá lớn/sai cú pháp** | Gây lãng phí CPU/IO hoặc DoS. | Giới hạn kích thước header, từ chối sớm, rate limit. |
| **Request trùng lặp credential** | Gateway và RS hiểu khác nhau. | Chặn từ tầng đầu và xử lý parser nhất quán. |

Các chỉ số vận hành hữu ích gồm tỷ lệ 401/403/503, lỗi parse header, độ trễ introspection, cache hit/miss, tỷ lệ `active: false`, lỗi TLS và mức độ chậm nhận biết thu hồi sau sự kiện. **Không ghi lại token thô để chẩn đoán**. Dùng request ID, thời gian, API route và trạng thái xử lý; nếu cần tương quan theo token, phải dùng phương pháp nhận diện bảo mật phù hợp và kiểm soát truy cập nghiêm ngặt.

## 11. Bearer token, JWT và token ràng buộc bên gửi

### 11.1. Bearer là cách sử dụng, opaque/JWT là cách biểu diễn

Một **opaque access token** có thể được trình bằng scheme **Bearer**. Một **JWT access token có chữ ký** cũng có thể được trình theo scheme Bearer. Từ **Bearer** không nói token là opaque hay JWT.

| Tiêu chí | Bearer opaque access token | Bearer JWT access token |
|---|---|---|
| Client gửi vào RS | `Authorization: Bearer <token>` | `Authorization: Bearer <token>` |
| RS xác minh phổ biến | Hỏi AS qua introspection, hoặc tra cứu trạng thái tin cậy tương đương. | Xác minh chữ ký và claim cục bộ bằng khóa tin cậy, có thể kèm kiểm tra trạng thái. |
| Thu hồi trước hạn | Thường phản ánh qua introspection mới; cache có thể gây trễ. | Không thể biết chỉ nhờ chữ ký/exp; cần denylist, phiên, introspection hoặc sự kiện. |
| Rủi ro khi bị lộ | Bên giữ token có thể thử dùng trong phạm vi token. | Tương tự nếu token được dùng dưới dạng Bearer. |

**JWT không phải tự động an toàn trước lộ token**: chữ ký bảo vệ toàn vẹn và nguồn phát hành, không chứng minh người gửi request là chủ sở hữu hợp pháp của token.

### 11.2. Token ràng buộc bên gửi thay đổi cách nhận

Một số hệ thống cần giảm khả năng phát lại token bị đánh cắp bằng **sender-constrained access token**:

- Với **mTLS-bound token** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)), RS phải kiểm tra ràng buộc giữa token và chứng chỉ Client phù hợp, ngoài trạng thái/quyền token.
- Với **DPoP** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)), Client sử dụng bằng chứng sở hữu khóa và scheme tương ứng theo giao thức, không được coi là chỉ một Bearer header thông thường.

Đây là các cơ chế mở rộng cần kiểm tra bằng chứng ràng buộc cụ thể. Nếu token được phát hành với yêu cầu ràng buộc bên gửi, RS không thể bỏ qua kiểm tra đó chỉ vì introspection trả `active: true`.

## 12. Tình huống thực hành: ba request tới orders-api

**Request A — Đủ điều kiện**

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_VALID_FOR_ORDERS
~~~

AS trả `active: true`, `scope: orders:read`, `aud: ["orders-api"]`, `sub: "user-42"`. Đơn hàng 123 thuộc user-42. **RS trả dữ liệu** nếu các kiểm tra còn lại đều đạt.

**Request B — Token vẫn active, nhưng sai quyền**

~~~http
DELETE /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_VALID_FOR_ORDERS
~~~

Token chỉ có `orders:read`, endpoint yêu cầu `orders:delete`. **RS trả 403 insufficient_scope**, không coi token đã bị thu hồi và không cho Client tự tăng scope.

**Request C — Token bị thu hồi**

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_REVOKED
~~~

AS trả `{"active":false}`; RS không được trả dữ liệu dù HTTP status introspection là 200. **RS trả 401 invalid_token**. Client có thể xin token mới theo grant được phép hoặc yêu cầu ủy quyền lại; không retry liên tục cùng token.

### Checklist kiểm thử điểm nhận Bearer token

| Kiểm thử | Kỳ vọng |
|---|---|
| Không có Authorization header | 401, challenge Bearer thích hợp. |
| Header có scheme khác Bearer | Không chuyển nhầm credential cho introspection; phản hồi theo hợp đồng API. |
| Bearer không có token hoặc có thêm phần sai cú pháp | 400 invalid_request hoặc lỗi cú pháp phù hợp. |
| Hai header Authorization / token qua nhiều phương thức | Từ chối request mơ hồ. |
| Token ngẫu nhiên có tiền tố `opq_` nhưng AS không nhận diện | 401 invalid_token. |
| Introspection HTTP 200 nhưng `active:false` | 401 invalid_token. |
| Introspection trả `active: "true"` dưới dạng chuỗi | Không cấp quyền: response sai schema. |
| Token active nhưng audience của API khác | Từ chối vì sai audience. |
| Token active nhưng thiếu scope endpoint | 403 insufficient_scope. |
| Token active, đủ scope nhưng không có quyền với đơn hàng | 403/404 theo chính sách. |
| Token bị thu hồi trong khi cache `active:true` còn TTL | Chỉ có thể chấp nhận trong cửa sổ đã quy định, không quá exp. |
| AS lỗi và RS không có cache còn hạn | Không cấp quyền; báo lỗi phụ thuộc, ví dụ 503. |
| Gateway loại bỏ Authorization header | Phát hiện lỗi cấu hình, không bỏ qua cơ chế xác minh. |
| Request mang token bị gửi vào hệ thống logging/tracing | Token phải được che/loại khỏi log và trace. |

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Nhận được Bearer token nghĩa là request đã được xác thực.” | Phải xác minh token bằng nguồn tin cậy trước khi coi là hợp lệ. |
| “Bearer luôn là JWT.” | Bearer là cơ chế sử dụng token; token có thể opaque hoặc JWT. |
| “Opaque token cần giải mã để đọc `exp`.” | RS thường hỏi AS/introspection; Client không suy đoán claim từ chuỗi. |
| “RS chỉ cần kiểm tra `active:true`.” | Còn cần audience, scope, thời hạn, ràng buộc sender nếu có và quyền nghiệp vụ. |
| “HTTP 200 từ introspection nghĩa là được phép.” | `{"active":false}` vẫn có thể đi cùng HTTP 200. |
| “Có thể đưa token lên URL cho dễ debug.” | Token dễ rò rỉ; ưu tiên Authorization header và không log token. |
| “Client_id hoặc tiền tố token chứng minh token đúng.” | Định danh/tiền tố không thay thế kiểm chứng AS. |
| “AS tạm lỗi thì cho qua để đảm bảo uptime.” | Không có kết quả tin cậy thì mặc định fail closed; cache stale là ngoại lệ có rủi ro. |
| “JWT có chữ ký thì không thể bị phát lại.” | Chữ ký không chống phát lại Bearer token bị chiếm đoạt. |
| “403 và 401 đều có thể xử lý bằng cách refresh vô hạn.” | 401 có thể liên quan hiệu lực token; 403 thường là thiếu quyền, refresh cùng quyền không đủ. |

## 14. Câu hỏi tự kiểm tra

1. Tại sao RS nên nhận access token qua `Authorization: Bearer <token>` thay vì qua query string?
2. Tại sao một chuỗi bắt đầu bằng `opq_` chưa chứng minh nó là opaque access token hợp lệ?
3. Hãy nêu sự khác biệt giữa **trích xuất token**, **xác minh token** và **phân quyền tài nguyên**.
4. AS trả HTTP 200 cùng `{"active":false}`. RS phải làm gì?
5. RS nhận token có `aud: ["payments-api"]` nhưng request tới `orders-api`. Kết quả phải thế nào nếu `active: true`?
6. Vì sao RS cần kiểm tra quyền xem đơn hàng cụ thể dù token có `orders:read`?
7. Điều gì xảy ra nếu gateway và backend phân tích hai Authorization header theo hai cách khác nhau?
8. Khi introspection timeout, vì sao **503** có thể mô tả tình huống đúng hơn **401 invalid_token**?
9. RS cache `active:true` 30 giây, AS thu hồi token sau 5 giây. Tại sao RS có thể chấp nhận token cũ thêm gần 25 giây?
10. Trong kiến trúc mTLS-bound token hoặc DPoP, RS cần thêm kiểm tra gì ngoài việc nhận chuỗi token?

**Ghi nhớ:** **Resource Server nhận Bearer token từ HTTP request, nhưng chỉ cho phép truy cập sau khi xác minh và thực thi chính sách**. Với opaque access token, xác minh thường được thực hiện qua introspection của Authorization Server. Một thiết kế an toàn phải đọc đúng một credential, bảo vệ token trên mọi chặng, kiểm tra trạng thái, scope, audience, quyền trên tài nguyên và xử lý thu hồi/cache/lỗi AS một cách nhất quán.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
