# Proxy và header khi truyền Bearer token

**Chương:** Bearer token  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, Client thường gửi access token tới **Resource Server (RS)** bằng HTTP header `Authorization: Bearer <token>`. Trong kiến trúc thực tế, request thường không đi thẳng tới RS: phía trước có thể là **reverse proxy, API Gateway, ingress controller, CDN, load balancer hoặc service mesh**. Những thành phần này quyết định header nào được chuyển tiếp, thành phần nào xác minh token và danh tính nào được phép tin cậy ở backend.

**Bearer token là credential theo nguyên tắc “ai sở hữu token thì có thể trình token”**. Nếu token bị lộ qua header, log hoặc một backend không đáng tin, bên nắm token có thể thử sử dụng nó trong thời hạn, audience và scope được cấp. Đặc tính này không thay đổi khi access token là **opaque** hay JWT. Điểm khác biệt: với **opaque access token**, proxy/gateway/RS không thể tự giải mã token để biết quyền; bên được giao trách nhiệm xác minh thường phải hỏi **Authorization Server (AS)** bằng **token introspection (RFC 7662)**.

**Mục tiêu bài học:** thiết kế đường đi của header `Authorization` qua proxy một cách an toàn; phân biệt proxy thuần với gateway có xác minh token; tránh lỗi xóa header, làm lộ token hoặc tin header danh tính giả; bảo vệ TLS, cache, CORS và xử lý lỗi trong hệ thống phân tán.

## 1. Bearer token nằm ở header nào?

**RFC 6750** mô tả cách sử dụng OAuth 2.0 Bearer token để truy cập tài nguyên. Phương thức được khuyến nghị là gửi token qua **`Authorization` request header** với authentication scheme `Bearer`.

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_TOKEN_VALUE
Accept: application/json
```

Trong ví dụ, `opa_DEMO_TOKEN_VALUE` là token giả, không phải một secret hoạt động. Client cần gửi **đúng chuỗi token do AS cấp**, không tự giải mã, thêm dấu nháy hoặc sửa ký tự.

### Một số nguyên tắc HTTP

| Thành phần | Ý nghĩa | Lưu ý bảo mật |
|---|---|---|
| **`Authorization`** | Header chứa credential mà Client trình cho tài nguyên được bảo vệ. | Đây là **dữ liệu nhạy cảm**; không ghi giá trị thô vào log. |
| **`Bearer`** | HTTP authentication scheme được RFC 6750 sử dụng. | Scheme được xử lý theo quy tắc HTTP authentication; không phân biệt chữ hoa/thường theo chuẩn, nhưng code parse phải nghiêm ngặt. |
| **Giá trị token** | Chuỗi access token do AS phát hành. | Không suy ra scope, audience hoặc hạn token từ tên/tiền tố chuỗi opaque. |
| **HTTPS** | Kênh bảo mật giữa các điểm truyền token. | Không dùng HTTP plaintext với Bearer token; chú ý từng đoạn khi TLS kết thúc ở proxy. |

Trong HTTP, **tên header không phân biệt chữ hoa/chữ thường**. Ví dụ `Authorization` và `authorization` là cùng tên trường HTTP. Với HTTP/2 và HTTP/3, tên header thường được biểu diễn dạng chữ thường; ứng dụng không được phụ thuộc vào cách viết hoa.

### Dạng Bearer token không phải dữ liệu bất kỳ

RFC 6750 quy định cú pháp Bearer credential phù hợp với `b64token`. Khi truyền qua header, Client phải giữ token đúng nguyên văn trong phạm vi cú pháp cho phép; không dùng Base64 thêm một lần và không mã hóa URL tùy tiện. Những token giả có ký tự xuống dòng, khoảng trắng bên trong hoặc ký tự điều khiển cần bị loại bỏ, không được ép chúng vào header.

**Không chấp nhận hai token trong cùng một request** để rồi tự chọn token “thuận tiện”: nhiều header `Authorization`, một header ghép giá trị bằng dấu phẩy hoặc vừa header vừa query parameter đều có thể tạo sự khác nhau giữa gateway và backend. Hãy xác định **một phương thức trình credential duy nhất** và từ chối biểu diễn mơ hồ.

## 2. Vì sao proxy khiến việc xử lý Bearer token phức tạp?

Một tuyến request điển hình:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization: Bearer"| P["Reverse proxy / API Gateway"]
    P -->|"Request được chuyển tiếp"| RS["orders-api (Resource Server)"]
    P -.->|"Introspection nếu gateway kiểm token"| AS["Authorization Server"]
    RS -.->|"Introspection nếu backend kiểm token"| AS
    RS -->|"Truy cập tài nguyên nếu đủ quyền"| DB["Order data"]
```

Ở đường đi này, chỉ cần cấu hình proxy sai đã có thể gây ra:

- **Mất header:** proxy không chuyển `Authorization` khiến backend thấy request không có token và trả 401.
- **Rò token:** access log, tracing, debug response, header dump hoặc request tới backend khác chứa nguyên Bearer token.
- **Tin nhầm danh tính:** backend nhận `X-User-Id` hay `X-Scopes` do Client tự chèn rồi coi là kết quả xác minh của gateway.
- **Dùng token sai đích:** proxy chuyển token dành cho `orders-api` sang `payments-api` mà không kiểm audience.
- **Bỏ qua xác minh:** gateway hoặc backend tin chỉ cần token “có dạng opaque” là hợp lệ.
- **Lỗi khi TLS termination:** chỉ có đoạn Client → proxy được mã hóa, nhưng proxy → backend đi qua mạng không được bảo vệ.

**Proxy và gateway là thành phần hạ tầng, không tự động trở thành OAuth Resource Server.** Vai trò thực tế phụ thuộc vào nơi đặt trách nhiệm xác thực, phân quyền và kiểm token.

## 3. Ba kiến trúc cần phân biệt

### Kiến trúc A — Reverse proxy thuần: backend tự kiểm Bearer token

Proxy chuyển nguyên `Authorization` qua kênh được bảo vệ tới backend. Backend là RS thật và thực hiện introspection/kiểm quyền.

```text
Client
   -- Bearer opaque-token --> Reverse Proxy
   -- Bearer opaque-token --> orders-api (RS)
   -- POST /introspect --> Authorization Server
```

**Ưu điểm:** RS giữ quyền tự xác minh audience, scope, hạn token và quyền nghiệp vụ. **Điều kiện:** proxy chỉ gửi credential tới **backend được phép nhận** và phải bảo vệ mạng nội bộ; không forward token tới dịch vụ logging, monitoring hoặc upstream không tin cậy.

Ở mô hình này, proxy phải **chuyển tiếp header chính xác**, nhưng không được biến giá trị header thành claim đã xác minh. Nếu proxy không có trách nhiệm kiểm token thì việc nó thấy `Authorization` không có nghĩa nó đã xác thực Client.

### Kiến trúc B — Gateway xác minh trước rồi chuyển tiếp request đã xác thực

Gateway hoạt động như **điểm thực thi kiểm token ở biên**. Nó trích Bearer token, gọi AS introspection, kiểm token và route, rồi chuyển tiếp **ngữ cảnh danh tính đã xác minh** cho backend theo hợp đồng nội bộ.

```text
Client -- Bearer opaque-token --> Gateway
Gateway -- HTTPS + credential RS --> AS introspection
Gateway -- authenticated internal identity context --> Backend
Backend -- object-level authorization --> Data
```

**Ưu điểm:** tập trung xác minh, giảm lặp logic. **Rủi ro:** nếu backend có đường truy cập trực tiếp hoặc tin header do bên ngoài gửi, kẻ tấn công có thể **bỏ qua gateway**. Gateway và backend phải thống nhất bằng chứng nội bộ, kết nối tin cậy, loại bỏ header giả và phân quyền trên đối tượng.

### Kiến trúc C — Gateway xác minh, backend cũng tự kiểm

Gateway chặn request sai token ở biên; backend kiểm lại token/audience hoặc nhận token/credential riêng đáp ứng ranh giới tin cậy.

**Ưu điểm:** kiểm soát sâu hơn, hữu ích với môi trường Zero Trust hoặc nhiều nhóm dịch vụ độc lập. **Đổi lại:** tăng lưu lượng introspection và độ trễ; cần tránh các cache khác nhau cho kết quả mâu thuẫn và bảo vệ token khi forward.

Không có mô hình nào tự động là tốt nhất. **Điều bắt buộc** là biết ai kiểm `active`, `aud`, `scope` và ai kiểm quyền trên từng tài nguyên; không để cả gateway và backend đều tin rằng “bên kia đã làm”.

## 4. `Authorization` khác `Proxy-Authorization`

Đây là hai HTTP header phục vụ **hai quan hệ xác thực khác nhau**:

| Header | Dùng để xác thực với ai? | Mã lỗi liên quan |
|---|---|---|
| **`Authorization`** | Origin server/tài nguyên được bảo vệ; trong OAuth thường chứa Bearer access token gửi RS. | Thường **401** kèm `WWW-Authenticate`. |
| **`Proxy-Authorization`** | Một **HTTP forward proxy** yêu cầu Client xác thực để sử dụng dịch vụ proxy đó. | Thường **407 Proxy Authentication Required** kèm `Proxy-Authenticate`. |
| **`WWW-Authenticate`** | Header **trong response** từ server mô tả challenge xác thực với tài nguyên. | Đi với 401; có thể mang `Bearer`. |
| **`Proxy-Authenticate`** | Header **trong response** từ HTTP proxy mô tả challenge cho kết nối qua proxy. | Đi với 407. |

Ví dụ resource server từ chối token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ một forward proxy yêu cầu xác thực **để dùng proxy**:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

**Không chuyển OAuth access token của Client vào `Proxy-Authorization` chỉ vì API đứng sau reverse proxy.** Trong phần lớn hệ thống API Gateway, token vẫn được trình qua `Authorization`; việc gateway có cần credential riêng để gọi backend hoặc AS là vấn đề **kết nối server-to-server khác**.

Một reverse proxy có thể là origin-facing gateway và dùng một cơ chế xác thực Client riêng; điều đó không làm `Proxy-Authorization` trở thành trường chuẩn chứa access token của API.

## 5. Header nào phải chuyển tiếp, header nào phải loại bỏ?

Quy tắc thực tế phụ thuộc mô hình A/B/C, nhưng phải có **danh sách được kiểm soát** thay vì forward mọi header không điều kiện.

| Header/nhóm header | Proxy thuần | Gateway đã xác minh token |
|---|---|---|
| **`Authorization: Bearer ...`** | Chuyển nguyên tới **đúng RS đích** nếu mô hình giao RS xác minh. | Có thể loại trước khi gọi backend nếu backend chỉ nhận ngữ cảnh đã xác minh; hoặc forward nếu backend cũng phải kiểm token. |
| **`Proxy-Authorization`** | Không dùng làm Bearer token origin; không forward như credential API. | Tương tự; phải phân biệt auth của forward proxy. |
| **`X-User-Id`, `X-Roles`, `X-Scopes`, `X-Client-Id`** | Xem là **dữ liệu chưa đáng tin từ Client** nếu không có bảo đảm khác. | **Xóa bản do Client gửi**, rồi chỉ chèn ngữ cảnh đã xác minh nếu có kênh/hợp đồng nội bộ bảo vệ. |
| **`X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`** | Chỉ dùng sau khi xác định chuỗi proxy tin cậy. | Không dùng trực tiếp làm bằng chứng OAuth; tránh spoofing và tính sai URL/tenant. |
| **`Cookie`** | Chỉ forward khi API/ứng dụng thực sự cần và có chính sách cookie. | Không tự coi cookie và Bearer token là một cơ chế xác thực; xác định rõ ưu tiên/đối tượng nhận. |
| **`Connection` và trường hop-by-hop** | Phải tuân thủ quy tắc HTTP đối với trường kết nối riêng. | Không đưa tùy tiện header hop-by-hop tới backend. |
| **`Traceparent` hoặc request ID** | Có thể forward sau giới hạn/kiểm định. | Hữu ích cho quan sát, nhưng không kèm token hoặc thông tin danh tính nhạy cảm. |

**Chú ý:** `Authorization` nhìn chung là header xác thực dành cho tài nguyên, **không phải header hop-by-hop** chỉ vì có proxy. Tuy nhiên reverse proxy có thể được cấu hình **giữ, thay hoặc xóa** header khi chuyển tiếp. Phải kiểm thử đường đi thực tế; không suy đoán mặc định từ tên sản phẩm.

### Quy tắc header hop-by-hop

HTTP có các trường quản lý kết nối riêng như `Connection`, và các trường được `Connection` liệt kê phải được xử lý theo quy tắc hop-by-hop. Một gateway phải tuân thủ xử lý này, đồng thời **không cho Client lợi dụng biến thể header để khiến thành phần trung gian và backend hiểu khác nhau**.

Với HTTP/2 hoặc HTTP/3, không chuyển nguyên các header kết nối dành riêng HTTP/1.1 sang backend. Cần sử dụng proxy/framework đã triển khai đúng chuyển đổi giao thức thay vì tự nối chuỗi header.

## 6. Xây dựng ranh giới tin cậy cho header danh tính nội bộ

Giả sử gateway đã introspect token và muốn chuyển tới backend:

```http
GET /orders/42 HTTP/1.1
Host: orders.internal.example.test
X-Verified-Subject: employee-123
X-Verified-Scopes: orders:read
X-Verified-Client: orders-web
```

Đây **chỉ là ví dụ header nội bộ**, **không phải chuẩn OAuth**. Backend chỉ được tin chúng khi **đúng kiến trúc bảo vệ**:

1. Gateway xóa mọi header danh tính do Client bên ngoài gửi trước khi đặt header mới.
2. Backend **không thể bị gọi trực tiếp** bởi một Client chưa xác thực, hoặc yêu cầu kết nối đã xác thực tới gateway/service được ủy quyền.
3. Đường gateway → backend có **TLS/mTLS và phân quyền mạng/identity** theo yêu cầu.
4. Ngữ cảnh được ràng buộc với request/route và có cơ chế chống sửa/thay, có thể là **ngữ cảnh đã ký** hoặc kênh tin cậy khác.
5. Backend tiếp tục kiểm **quyền nghiệp vụ** đối với đơn hàng cụ thể; `orders:read` không tự cho phép xem tất cả đơn hàng.

### Kịch bản giả mạo header

Kẻ tấn công gửi:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_ATTACKER_TOKEN
X-Verified-Subject: admin
X-Verified-Scopes: orders:export
```

Nếu backend tin `X-Verified-Scopes` từ Client hoặc gateway không loại bỏ header trước khi forward, kẻ tấn công có thể **nâng quyền bằng header giả**. Vì vậy, **tên header có chữ “Verified” không làm dữ liệu trở nên đáng tin**.

Khi hệ thống có nhiều proxy, cần biết **proxy nào được quyền đặt lại header**, từ chối hoặc làm sạch header ở biên đầu tiên, giới hạn đường tin cậy và tránh để các môi trường/tenant tái sử dụng chung khóa hoặc ngữ cảnh xác thực.

## 7. Opaque token được xác minh tại proxy/gateway ra sao?

Nếu gateway được giao quyền xác minh Bearer access token, nó thường gửi token đến introspection endpoint của AS qua HTTPS với **credential của chính gateway/RS**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>G: GET /orders, Authorization: Bearer opaque-token
    G->>G: Chọn route và expected audience từ cấu hình
    G->>AS: POST /introspect (TLS + xác thực gateway)
    AS-->>G: active, scope, aud, exp, client_id...
    alt Token active và quyền hợp lệ
        G->>RS: Request + ngữ cảnh nội bộ đáng tin
        RS->>RS: Phân quyền trên đơn hàng cụ thể
        RS-->>G: Kết quả nghiệp vụ
        G-->>C: HTTP response
    else Token inactive hoặc sai aud/scope
        G-->>C: 401 / 403 phù hợp
    else AS lỗi và không có cache hợp lệ
        G-->>C: 503 hoặc lỗi phụ thuộc
    end
```

Ví dụ request introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-gateway-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_TOKEN_VALUE&token_type_hint=access_token
```

**`Authorization` trong request này là credential để gateway xác thực với AS**, không phải header `Authorization: Bearer ...` mà Client đã gửi tới Gateway. Hai loại credential phục vụ **hai quan hệ tin cậy khác nhau** và không được trộn hoặc lưu cùng nơi không an toàn.

AS có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**RFC 7662** yêu cầu `active` là trường Boolean trong phản hồi introspection hợp lệ. Các trường `scope`, `aud`, `exp`, `iss` là **tùy chọn ở cấp giao thức**, nhưng có thể được hợp đồng AS–RS quy định **bắt buộc** để bảo vệ API. Không tự điền audience/scope mặc định khi thiếu dữ liệu.

### `active: true` chỉ là điều kiện cần

Gateway/RS phải kiểm:

| Điều kiện | Ví dụ |
|---|---|
| **AS/issuer đáng tin** | Kết quả đến từ đúng introspection endpoint và miền tenant mà route chấp nhận. |
| **`active` Boolean `true`** | `"active": "true"` (chuỗi) **không** phải kết quả hợp lệ. |
| **Audience của route** | `GET /orders` cần `aud` bao gồm `api://orders`; token `api://payments` phải bị từ chối. |
| **Scope của thao tác** | `GET /orders` cần `orders:read`; không so khớp chuỗi con `orders:read-all`. |
| **Thời hạn và trạng thái** | Kiểm `exp`/`nbf` nếu có và theo hợp đồng, không dùng cache quá hạn hoặc token đã thu hồi khi đã biết. |
| **Ràng buộc người gửi nếu có** | Kiểm chứng mTLS/DPoP khi token yêu cầu sender-constraining. |
| **Quyền trên tài nguyên** | Chủ thể có được phép xem `/orders/42` trong tenant cụ thể hay không. |

Một bearer token có thể còn hoạt động nhưng **không dành cho route này**. Nếu gateway chỉ kiểm `active`, token dùng cho API ít quyền có thể bị thử tại API nhạy cảm (token substitution/confused deputy).

## 8. Cấu hình chuyển tiếp header: ví dụ và giới hạn

Trong hệ thống proxy kiểu NGINX, cấu hình minh họa có thể chuyển `Authorization` đến một backend tin cậy:

```nginx
# Minh họa cho kiến trúc proxy thuần. Backend tự xác minh token.
location /orders/ {
    proxy_pass https://orders-backend.internal.example.test;
    proxy_ssl_server_name on;
    proxy_ssl_verify on; # Cần cấu hình CA tin cậy cho upstream.
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Host orders-backend.internal.example.test;
}
```

**Đoạn này không phải cấu hình production hoàn chỉnh**. Nó chỉ giải thích việc **forward đúng header** khi backend là RS tự xác minh. Trước khi triển khai phải kiểm upstream TLS certificate, egress/route allowlist, path rewrite, header sanitization, access log, timeout, nội dung `Host`, các header `X-Forwarded-*` và chính sách kiểm token ở backend.

**Không dùng `proxy_set_header Authorization $http_authorization` cho mọi backend** nếu có dịch vụ không cần token; đây là cách vô tình gửi Bearer token sang nơi không được phép nhận.

### Nếu gateway đã xác thực và backend không cần Bearer token

Kiến trúc khác có thể **không forward Bearer token thô**:

```text
gateway_receive(request):
    bearer = parse_single_authorization_bearer(request)
    route = match_trusted_route(request)
    identity = validate_bearer_for_route(bearer, route)
    if identity invalid:
        deny()

    forwarded = copy_only_approved_request_fields(request)
    remove_external_identity_headers(forwarded)
    remove_external_authorization_header(forwarded)

    verified_context = sign_or_bind_to_authenticated_channel(
        identity, route, short_expiry
    )
    forward_to_authorized_backend(forwarded, verified_context)
```

Mã giả chỉ nêu **hợp đồng bảo mật**. Phải có cơ chế chắc chắn backend chỉ nhận ngữ cảnh do gateway hợp lệ gửi và không thể bị gọi tắt. Nếu backend có nhiệm vụ tự xác minh bearer token, **không được xóa header Authorization** rồi mong backend vẫn xác minh token cũ được.

## 9. Xử lý nhiều header, ký tự và bất đồng khi parse

Proxy và backend có thể dùng thư viện HTTP khác nhau. Cùng một request sai định dạng có thể bị hai bên hiểu khác nhau:

- Hai header `Authorization` chứa hai token khác nhau.
- Header `Authorization` bị ghép thành chuỗi có dấu phẩy.
- Trường `Authorization` chứa ký tự điều khiển hoặc dòng mới.
- Header có khoảng trắng, scheme, escape hoặc chữ hoa/thường bất thường.
- Client đồng thời cung cấp token trong header và `access_token` trong query/body.
- HTTP/2 nhận một bộ header nhưng proxy chuyển sang HTTP/1.1 tạo biểu diễn khác.

**Nguyên tắc:** chỉ nhận **một** Bearer credential đúng cấu trúc, giới hạn độ dài hợp lý, từ chối các biểu diễn mơ hồ và để cùng **một điểm quyết định bảo mật** áp dụng quy tắc nhất quán. Không tự nối header mà khiến gateway kiểm token A còn backend dùng token B.

### Mã giả tách Bearer an toàn

```text
function extract_bearer(request):
    auth_fields = get_all_authorization_fields(request)
    if count(auth_fields) != 1:
        return INVALID

    value = auth_fields[0]
    if has_control_characters(value) or too_long(value):
        return INVALID
    if not matches_exact_HTTP_Bearer_credentials_grammar(value):
        return INVALID
    if request.also_supplies_access_token_via_query_or_form:
        return INVALID

    return exact_token_octets_from_header(value)
```

**Quan trọng:** tham khảo grammar của RFC 6750/RFC 9110 và sử dụng thư viện HTTP đã được kiểm thử để parse. Tránh tự viết `startsWith("Bearer ")` rồi chấp nhận phần dư bất kỳ, hoặc dùng `split(",")` để chọn token đầu tiên. Scheme HTTP có quy tắc không phân biệt hoa/thường; kiểm giá trị token phải giữ nguyên.

## 10. TLS termination, HTTPS và header trên từng chặng

Chỉ nhìn thấy URL `https://api.example.test` ở phía Client không chứng minh toàn bộ đường đi an toàn:

```text
Client -- HTTPS --> Edge / TLS terminator
Edge -- ??? --> API Gateway
Gateway -- ??? --> Backend Resource Server
Backend -- HTTPS --> Authorization Server (introspection)
```

Mỗi đoạn `???` cần chính sách rõ ràng: mạng có tin được không, mã hóa hay mTLS có bắt buộc, dịch vụ được nhận diện bằng gì, và ai có khả năng đọc token.

### Kiểm tra kết nối cần có

1. **Client → edge/gateway:** HTTPS, cấu hình TLS an toàn, không cho Bearer token đi qua plaintext ngoài vùng kiểm soát.
2. **Edge → gateway → backend:** nếu token thô được forward, ưu tiên bảo vệ bằng TLS/mTLS và giới hạn danh tính service nhận token; không mặc định “nội bộ = an toàn”.
3. **Gateway/RS → AS:** introspection qua HTTPS, xác minh chứng chỉ, đúng endpoint đã cấu hình và credential riêng của RS.
4. **Định tuyến:** không forward Bearer token đến host phát sinh từ input Client hoặc redirect không tin cậy.
5. **Chứng chỉ và DNS:** cần kiểm host/SNI, miền đích và egress policy; tránh lộ token sang endpoint tương tự tên nhưng không thuộc hệ thống.

### Reverse proxy có thể làm thay đổi scheme/host

Ứng dụng phía sau proxy có thể chỉ thấy kết nối HTTP nội bộ nên tự tạo redirect URL sai, hoặc tin `X-Forwarded-Proto: https` do caller giả mạo. Chỉ tin `Forwarded`/`X-Forwarded-*` từ **proxy được ủy quyền** và phải cấu hình danh sách proxy đáng tin.

Không dùng header tự khai như `X-Forwarded-Host` để quyết định audience, issuer, tenant hoặc địa chỉ introspection. Những giá trị đó phải xuất phát từ **cấu hình và hợp đồng được bảo vệ**.

### Redirect sang origin khác

Bearer token không được gửi theo redirect sang **origin không tin cậy**. Một số HTTP client có cơ chế loại bỏ `Authorization` khi redirect thay đổi origin, nhưng ứng dụng không được mặc định mọi thư viện hoặc reverse proxy đều xử lý đúng cho mọi chuỗi redirect.

Khi server nhận Bearer token trả redirect, hãy kiểm chính sách redirect, hostname đích, egress và cách HTTP client chuyển tiếp header. Tránh đưa token vào query string để “giữ đăng nhập” qua redirect.

## 11. CORS, cookie và trình duyệt phía trước gateway

Một SPA gọi API khác origin bằng `Authorization: Bearer` thường khiến trình duyệt tạo **CORS preflight** để hỏi server có cho phép gửi header `Authorization` không.

Ví dụ preflight:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Gateway cần xử lý đúng CORS **cho các origin/phương thức/header được phép**. Preflight thông thường **không gửi Bearer token của request thật**. Nếu middleware yêu cầu Bearer token cho mọi `OPTIONS` mà không có nhánh preflight phù hợp, trình duyệt có thể chặn request trước khi tới API.

### CORS không phải xác thực hay phân quyền

- `Access-Control-Allow-Origin` quyết định trình duyệt có cho mã từ một origin đọc phản hồi hay không; nó **không chứng minh token hợp lệ**.
- Không dựa vào `Origin` hoặc `Referer` để thay introspection và kiểm quyền.
- Không phản chiếu mọi origin tùy ý khi API cho phép credential nhạy cảm; chính sách CORS phải phù hợp ứng dụng.
- CORS chỉ áp dụng hành vi của trình duyệt; API có thể được gọi từ script, mobile hoặc backend không bị CORS chặn.

### SPA dùng Bearer token khác BFF dùng cookie

| Kiến trúc | Credential trình từ trình duyệt | Điều cần bảo vệ |
|---|---|---|
| **SPA tự gọi API** | Thường `Authorization: Bearer` trong request fetch. | Giảm lộ token qua XSS, storage, log và cross-origin forwarding. |
| **Backend for Frontend (BFF)** | Thường là session cookie tới BFF; BFF giữ access token ở backend và gọi RS. | `HttpOnly`/`Secure`/`SameSite` cookie phù hợp, CSRF, phiên BFF, bảo vệ Bearer token phía server. |

Không trộn cookie session và Bearer token trong cùng endpoint mà không xác định rõ **cơ chế nào được ưu tiên**. Nếu dùng cookie tự động gửi, phải phân tích CSRF; nếu dùng Bearer token trong JavaScript, phải đặc biệt chú trọng XSS và cách giữ token.

## 12. Log, tracing, cache và những đường rò token

Bearer token có thể rò không chỉ ở chặng truyền mạng mà còn qua **các hệ thống quan sát và cache**.

### Những nơi dễ chứa token

| Nguồn | Ví dụ rủi ro | Biện pháp |
|---|---|---|
| **Proxy access/error log** | Ghi `$http_authorization` hoặc dump toàn bộ request headers. | Redact `Authorization`, `Proxy-Authorization`, cookie và token. |
| **Distributed tracing** | Span attribute chứa header thô, nội dung request hoặc body introspection. | Chỉ ghi mã lỗi/trace ID, không ghi credential. |
| **Analytics/APM** | Capture tự động headers hoặc request samples. | Cấu hình denylist/allowlist dữ liệu nhạy cảm; kiểm thực tế. |
| **Cache CDN/reverse proxy** | Response riêng cho user A bị phục vụ cho user B. | Không cache công khai dữ liệu cá nhân; chính sách cache theo auth/identity được kiểm chứng. |
| **Error response/debug** | Echo giá trị header hoặc token ra response. | Trả mã lỗi chung và request ID, không lộ token. |
| **Redirect/URL/query string** | Token trong URL vào browser history, referrer hoặc access log. | Không truyền bearer token qua URL. |

Với response dữ liệu nhạy cảm, cách đơn giản thường là `Cache-Control: private, no-store` theo chính sách hoặc một biện pháp cache an toàn tương đương. Cache dùng chung cho request có `Authorization` phải tuân thủ **quy tắc HTTP caching (RFC 9111)**; không tự bỏ qua việc response gắn với danh tính và quyền.

### Cache nội dung khác cache introspection

Hai loại cache này thường bị nhầm:

1. **Cache kết quả introspection:** lưu trạng thái `active`, scope, audience và thời hạn của token. Phải được AS cho phép, có TTL hữu hạn, không vượt `exp` và yêu cầu độ trễ thu hồi.
2. **Cache HTTP response của API:** lưu dữ liệu nghiệp vụ trả cho người dùng. Cần ngăn phát tán giữa user/tenant/Client và tuân thủ HTTP cache headers; thời hạn cache response không thể thay thế xác minh quyền.

Một token có thể `active: true` trong cache nhưng đã bị thu hồi tại AS. Nếu không có cơ chế invalidation, RS/gateway có thể chưa biết trong khoảng TTL. **Không có cách nào đảm bảo thu hồi tức thời chỉ bằng việc bật cache**; phải chọn TTL/invalidation phù hợp với rủi ro.

### Bảo vệ khóa cache/token metadata

Tránh dùng raw bearer token làm khóa cache hiển thị trong log/metrics. Có thể dùng **HMAC hoặc digest được thiết kế phù hợp** với ngữ cảnh AS, tenant, gateway/RS, nhưng vẫn cần bảo vệ metadata introspection và không sử dụng cache chéo ranh giới tin cậy.

## 13. Xử lý lỗi và `WWW-Authenticate` qua proxy

Proxy/gateway thường là nơi Client nhận status code cuối cùng. Cần **giữ đúng ý nghĩa lỗi**:

| Tình huống | Bên xác định | Phản hồi thường phù hợp |
|---|---|---|
| Client không gửi Bearer token, header sai cấu trúc. | Gateway hoặc backend RS. | **401 Unauthorized** kèm challenge `WWW-Authenticate: Bearer` khi phù hợp. |
| Token `active: false`, hết hạn hoặc không được chấp nhận. | RS/gateway từ introspection. | **401**; có thể `error="invalid_token"`. |
| Token active, đúng audience nhưng thiếu scope. | RS/gateway theo route policy. | **403 Forbidden**; có thể `error="insufficient_scope"`. |
| Token active nhưng chủ thể không được phép xem đơn hàng. | Backend áp dụng quyền nghiệp vụ. | **403** hoặc mã phù hợp chính sách. |
| Introspection AS trả HTTP 401 do credential gateway sai. | AS từ chối **gateway**, không phải token của Client. | Gateway **không cấp quyền**, báo lỗi phụ thuộc/vận hành; không đánh đồng với `invalid_token`. |
| AS timeout/5xx, không có cache hợp lệ. | Gateway/RS chưa thể xác minh token. | **Fail closed**; có thể **503 Service Unavailable**. |
| HTTP proxy riêng yêu cầu xác thực để đi qua nó. | Forward proxy. | **407 Proxy Authentication Required** với `Proxy-Authenticate`. |

Ví dụ scope không đủ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store
```

Nếu backend RS trả `WWW-Authenticate` cho Client, gateway cần **chuyển hoặc ánh xạ header một cách đúng chuẩn**. Đừng thay lỗi `insufficient_scope` bằng `invalid_token` vì sẽ khiến Client refresh/đăng nhập lại vô ích. Đồng thời, tránh tiết lộ thông tin nội bộ quá chi tiết như tenant, user ID, lý do thu hồi hoặc tên AS secret.

### Không biến 401 từ AS thành 401 của API một cách máy móc

Ví dụ RS introspect nhưng credential RS sai: AS trả HTTP 401. Nếu gateway copy nguyên HTTP 401 này cho Client kèm `WWW-Authenticate: Basic` của introspection endpoint, Client có thể hiểu sai rằng mình phải cung cấp credential Basic tới API. **Đây là lỗi phân tầng xác thực.**

RS/gateway nên ghi nhận lỗi AS (không log secret) và trả lỗi phụ thuộc phù hợp cho Client. **AS authentication là quan hệ RS ↔ AS; Bearer authentication là quan hệ Client ↔ RS**.

## 14. Sender-constrained token và thay đổi đường đi qua proxy

Với Bearer token thuần, sở hữu token thường đủ để trình token; muốn giảm nguy cơ replay, hệ thống có thể dùng **sender-constrained access token**.

### mTLS-bound access token

Token có thể ràng buộc với chứng chỉ client theo **RFC 8705**. RS cần xác minh rằng Client đang trình token **sở hữu đúng khóa/chứng chỉ**. Nếu TLS kết thúc ở gateway, backend có thể không nhìn thấy chứng chỉ gốc trực tiếp.

Do đó, **không thể chỉ forward một header `X-Client-Cert` do bất kỳ caller nào đặt** rồi coi là bằng chứng. Gateway phải xác minh mTLS, truyền ngữ cảnh bằng kênh nội bộ đáng tin hoặc backend phải tự xác minh theo kiến trúc được định nghĩa.

### DPoP

Theo **RFC 9449**, Client có thể trình **DPoP proof** cho request, cùng access token đã được ràng buộc với khóa DPoP. Proof chứa ràng buộc với **HTTP method, URI đích và thời gian** cùng yêu cầu chống replay.

Proxy rewrite path, thay đổi scheme/host hoặc terminate TLS có thể làm **khác biệt giữa URI mà Client ký và URI backend thấy**. Kiến trúc phải xác định thành phần nào xác minh DPoP, cách lấy URI public canonical đáng tin và cách chống phát lại, không tự sửa `htu`/`htm` cho khớp để bỏ kiểm tra.

**Kết luận:** xác minh opaque token qua introspection chỉ trả lời trạng thái/metadata; nó **không tự kiểm bằng chứng người gửi**. Nếu token yêu cầu mTLS/DPoP, việc có proxy càng đòi thiết kế rõ điểm xác minh sender binding.

## 15. Checklist kiểm thử header qua proxy

Với `GET /orders/42` yêu cầu audience `api://orders` và scope `orders:read`, cần kiểm:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Client gửi một `Authorization: Bearer ...` hợp lệ, proxy thuần forward đúng backend. | RS nhận **đúng token**, introspect và kiểm quyền bình thường. |
| Proxy vô tình xóa `Authorization` trước backend tự xác minh. | RS từ chối 401; lỗi cấu hình được phát hiện. |
| Client gửi hai header `Authorization` khác nhau. | Từ chối request mơ hồ, không chọn token tùy tiện. |
| Client dùng `Proxy-Authorization: Bearer ...` thay cho `Authorization`. | Không coi đó là credential chuẩn của RS. |
| Client chèn `X-Verified-Scopes: orders:export`. | Gateway xóa/bỏ qua; backend không tự nâng quyền. |
| Token active nhưng `aud=["api://payments"]`, route `/orders`. | Từ chối audience sai, không forward tới orders-api. |
| Token active, scope thiếu `orders:read`. | Từ chối 403 theo chính sách. |
| Token expired hoặc AS trả `active: false`. | Từ chối 401, không dùng cache cũ quá hạn. |
| AS introspection 401 vì gateway dùng sai credential. | Gateway không cấp quyền, ghi lỗi vận hành, không chuyển Basic challenge của AS cho Client như challenge của API. |
| AS timeout, cache introspection đã quá TTL. | Fail closed, có thể 503. |
| Proxy có TLS ở edge nhưng backend nhận bearer qua mạng plaintext không tin cậy. | Bị đánh giá không đạt yêu cầu bảo vệ kênh; sửa kiến trúc TLS/mTLS. |
| Proxy forward token tới một upstream khác qua redirect hoặc route nhầm. | Không được phép; egress/route allowlist chặn. |
| CDN thử cache response riêng của user và phục vụ user khác. | Không được rò dữ liệu, tuân thủ cache policy theo authorization. |
| SPA gửi CORS preflight `OPTIONS` trước request có `Authorization`. | Trả preflight theo allowlist hợp lệ, không buộc có Bearer token trên preflight; request thật vẫn kiểm quyền. |
| Gateway xác minh token rồi backend có đường gọi trực tiếp. | Backend từ chối direct traffic hoặc tự xác minh; không thể bypass gateway. |
| Token mTLS-bound nhưng proxy chỉ forward `X-Client-Cert` do Client tự khai. | Không chấp nhận bằng chứng giả; cần mTLS/ngữ cảnh tin cậy. |
| DPoP proof gắn với URL public nhưng proxy rewrite URL nội bộ. | Xác minh theo cơ chế canonical/trust được thiết kế, không bỏ kiểm `htu`. |

### Tình huống A — Request đến backend bị 401 dù Client có token

**Triệu chứng:** Client gửi `Authorization: Bearer opa_...` tới gateway, gateway trả 401 từ backend. **Điều tra:** header có bị xóa ở ingress hoặc proxy không? Backend có nhận một header `Authorization` hợp lệ không? Nó có đang introspect đúng issuer/tenant và có quyền gọi AS không? **Không sửa bằng cách bỏ middleware xác thực ở backend.**

### Tình huống B — API bị leo thang quyền qua header nội bộ

**Triệu chứng:** backend tin `X-User-Id=admin` nếu request qua gateway. Kẻ tấn công gọi từ ngoài cùng header đó. **Nguyên nhân:** proxy không xóa header giả hoặc backend thiếu ranh giới tin cậy. **Khắc phục:** strip header ở edge, thiết lập kênh gateway→backend có chứng thực, không cho bypass và kiểm quyền nghiệp vụ.

### Tình huống C — Token lộ qua access log

**Triệu chứng:** truy vấn log cho thấy nguyên header `Authorization`. **Hậu quả:** ai có quyền đọc log có thể lấy bearer token còn hạn. **Khắc phục:** dừng ghi credential, hạn chế truy cập log, điều tra phạm vi lộ, thu hồi token nếu cần và kiểm tra mọi hệ thống lưu bản sao (APM, CDN, error capture, trace).

### Tình huống D — 401 từ AS được chuyển nhầm cho Client

**Triệu chứng:** Client nhận `WWW-Authenticate: Basic realm="introspection"` từ API Gateway. **Nguyên nhân:** gateway copy phản hồi AS khi credential introspection bị từ chối. **Khắc phục:** phân biệt lỗi **gateway ↔ AS** với lỗi **Client ↔ RS**, không leak challenge của hệ thống nội bộ ra Client.

## 16. Ghi nhớ

- **`Authorization: Bearer <token>` là cách phổ biến được RFC 6750 quy định** để Client trình access token cho RS. Nó không giống `Proxy-Authorization`, vốn xác thực với forward proxy.
- **Một proxy không tự động là Resource Server**. Phải chọn rõ backend xác minh token, gateway xác minh token hay cả hai, đồng thời kiểm soát việc forward hoặc strip header.
- Với **opaque token**, bên được giao xác minh thường dùng **RFC 7662 introspection** để kiểm `active`, audience, scope, thời hạn và trạng thái thu hồi; không đoán quyền từ chuỗi token.
- **Header danh tính nội bộ chỉ đáng tin khi có ranh giới bảo vệ**. Xóa header do Client tự khai, ngăn gọi tắt backend, bảo vệ kênh gateway→service và kiểm quyền trên đối tượng.
- **Không chuyển Bearer token tới backend không cần nó**, không ghi header nhạy cảm vào log, tracing, URL hoặc cache chia sẻ không an toàn.
- **Đúng HTTP semantics:** 401/Bearer challenge cho token không hợp lệ, 403/`insufficient_scope` cho thiếu quyền; lỗi xác thực RS với AS không phải lỗi Bearer của Client.
- **CORS, TLS termination, redirect và chuyển đổi giao thức** đều có thể ảnh hưởng cách header đi qua proxy; phải kiểm thử thực tế từng chặng.
- **Sender-constrained access token** cần xác minh mTLS/DPoP riêng, đặc biệt khi proxy kết thúc TLS hoặc rewrite URL.
- **Fail closed và cache có TTL hợp lệ:** không cho phép token khi introspection không đáng tin, không cache quá hạn token hoặc vi phạm `no-store`.

### Tài liệu tiêu chuẩn

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9110 — HTTP Semantics (Authentication và field semantics)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
