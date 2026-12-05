# Gửi token để kiểm tra: Resource Server gọi OAuth 2.0 Token Introspection

**Token introspection** là cơ chế để một thành phần được phép, thường là **Resource Server (API)**, gửi token đến **Authorization Server (AS)** nhằm hỏi token có còn hiệu lực hay không và lấy các metadata cần thiết để quyết định quyền truy cập. RFC 7662 chuẩn hóa một introspection endpoint nhận **HTTP POST** và trả về JSON có trường `active`.

Khi hệ thống sử dụng **opaque access token**, API thường không thể tự giải mã chuỗi token để biết `scope`, `audience`, hạn dùng hay trạng thái thu hồi. Thay vì đoán ý nghĩa của chuỗi token, Resource Server gửi nó tới introspection endpoint mà hệ thống đã tin cậy, xác thực chính mình với AS, sau đó **kiểm tra cả trạng thái token lẫn quyền áp dụng cho request**.

Đây là một thao tác bảo mật nhạy cảm. Gửi token sai nơi có thể làm lộ bearer credential; hiểu nhầm HTTP `200` là “token hợp lệ” có thể dẫn đến cấp quyền sai; cache kết quả `active: true` quá lâu có thể làm chậm việc thu hồi. Bài viết trình bày toàn bộ quy trình từ lúc API nhận access token, tạo request introspection, diễn giải kết quả, đến xử lý lỗi, caching và thiết kế chịu lỗi.

## 1. Tại sao phải gửi token đến Authorization Server?

Giả sử client có token:

```text
opaque-access-token = "mD-1r0A_j3OrN...<chuoi-ngau-nhien>"
```

Chuỗi này chỉ là **bí mật để tham chiếu** đến trạng thái do AS quản lý, không phải payload JSON mà Resource Server có thể đọc ra trực tiếp. Thông thường, API không thể biết từ chuỗi token:

- Token có được AS tin cậy phát hành hay không.
- Token đã hết hạn hoặc bị thu hồi chưa.
- Token dành cho API nào (`aud`/resource).
- Token được cấp những quyền nào (`scope`).
- Token gắn với client, subject, grant hoặc ràng buộc nào.

AS có thể lưu một bản ghi nội bộ gắn token với metadata và chính sách. **Introspection** là hợp đồng chuẩn cho phép Resource Server được ủy quyền hỏi trạng thái/metadata cần thiết, không yêu cầu hai bên dùng chung database token.

**Lưu ý:** introspection không chỉ dành cho token opaque. RFC 7662 có thể được áp dụng cho các loại token mà Authorization Server hỗ trợ, kể cả một JWT. Tuy nhiên, với JWT access token tự chứa, API thường có khả năng kiểm tra chữ ký/claims cục bộ; với opaque access token, introspection hoặc nguồn tra cứu tương đương thường đóng vai trò chính.

### Các thành phần và đường truyền

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server / Orders API
    participant A as Authorization Server
    participant S as Token Store / Grant Store
    C->>R: GET /orders, Authorization: Bearer AT1
    R->>R: Trích xuất AT1 và xác định policy endpoint
    R->>A: POST /introspect, token=AT1 (xác thực API)
    A->>A: Xác thực/phân quyền bên gọi introspection
    A->>S: Tra cứu token + trạng thái grant + hạn dùng
    S-->>A: Trạng thái, scope, audience, subject...
    A-->>R: JSON active + metadata được phép công bố
    R->>R: Kiểm tra active, aud, scope, exp, quyền tài nguyên
    R-->>C: 200 khi đủ quyền; nếu không thì 401/403
```

Trong mô hình này có **hai credential không được nhầm**: access token của **client** được API kiểm tra, và credential của **Resource Server** dùng để xác thực khi gọi introspection endpoint. Client không được tự nắm credential nội bộ của Resource Server.

## 2. Trách nhiệm ở từng điểm của quy trình

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| **Client** | Nhận access token đúng grant, lưu an toàn và gửi tới API được chỉ định | Gửi refresh token hoặc ID token thay access token |
| **Resource Server** | Nhận token; gửi introspection an toàn; xác minh trạng thái, audience, scope, quyền nghiệp vụ | Chỉ thấy HTTP 200 rồi tự cho phép; bỏ qua audience; tin token theo hình dạng |
| **Authorization Server** | Xác thực/ủy quyền bên introspect, kiểm tra trạng thái token và trả metadata phù hợp | Cung cấp công khai thông tin của bất kỳ token nào cho bên gọi không được phép |
| **Token/Grant Store** | Giữ trạng thái, hạn dùng, scope, audience, grant và thông tin thu hồi | Coi “có record” là bằng chứng token còn hiệu lực mà không kiểm tra policy |
| **API Gateway** (nếu có) | Có thể introspect ở biên và chuyển tiếp danh tính/quyền an toàn | Để client giả mạo header nội bộ hoặc cho phép downstream bị truy cập vòng qua gateway |

Đích cuối cùng của introspection là **cung cấp dữ kiện xác minh**, không thay thế toàn bộ quyết định ủy quyền. API vẫn cần biết một user có được phép đọc **đơn hàng cụ thể**, hay tenant có đúng không.

## 3. Bước 1 — Resource Server nhận access token từ client

Với bearer token theo RFC 6750, cách thường dùng là header:

```http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-access-token-AT1
```

Đây là request **Client → Resource Server**. Token `AT1` không nhất thiết là JWT, không cần có ba phần ngăn bởi dấu chấm, và không được suy ra scope/subject chỉ từ số ký tự.

Khi nhận request, API nên:

1. **Chỉ nhận token ở vị trí đã định nghĩa**, thường là header `Authorization`. Không khuyến khích truyền bearer token trong query string vì có nguy cơ rò rỉ qua URL, log, lịch sử trình duyệt và referer.
2. **Kiểm tra cú pháp tối thiểu:** có một giá trị bearer token duy nhất, không có header lặp/nhập nhằng hoặc chuỗi quá dài vượt giới hạn vận hành. Kiểm tra cú pháp không đồng nghĩa xác nhận token hợp lệ.
3. **Không log raw token** trong tracing, reverse proxy, exception hoặc audit. Nếu cần liên kết sự kiện, có thể dùng fingerprint/HMAC server-side.
4. **Xác định policy endpoint:** `GET /orders/123` cần scope `orders:read` và audience của `Orders API`; quyền đối với đơn hàng 123 phải được kiểm tra thêm.
5. **Tra cứu cache introspection hợp lệ** nếu hệ thống cho phép. Nếu không có cache hit còn hạn, Resource Server gọi AS.

API không nên thử “giải mã” opaque token bằng Base64 rồi coi dữ liệu đọc được là claims đáng tin. Opaque token có thể chỉ là chuỗi ngẫu nhiên khó đoán; định dạng của nó là chi tiết triển khai của AS.

## 4. Bước 2 — Gửi token tới introspection endpoint bằng HTTP POST

Theo RFC 7662, request introspection thường có những đặc điểm bắt buộc sau:

- Gửi **HTTP POST** đến introspection endpoint mà AS đã công bố/cấu hình.
- Body sử dụng **`application/x-www-form-urlencoded`** (UTF-8).
- Có tham số **`token`** chứa chuỗi token cần kiểm tra.
- Có thể có **`token_type_hint`** để gợi ý loại token, ví dụ `access_token`. Đây là **gợi ý**, không phải lời khẳng định đáng tin; AS có thể bỏ qua hint và kiểm tra các loại token khác mà nó hỗ trợ.
- Resource Server phải được **xác thực/ủy quyền** theo cơ chế AS hỗ trợ; một bearer token của người dùng không phải credential thay thế cho việc Resource Server xác thực với AS.
- Sử dụng **TLS**, xác minh máy chủ và giới hạn kết nối tới endpoint tin cậy.

### 4.1. Request minh họa: confidential Resource Server dùng HTTP Basic

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-api-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-AT1&token_type_hint=access_token
```

Đây là request **Resource Server → Authorization Server**. Header `Authorization: Basic ...` xác thực **Resource Server**. Token cần được kiểm tra nằm trong body dưới khóa `token`. Nếu dữ liệu token chứa ký tự đặc biệt, client HTTP phải **form-encode đúng cách**, không tự ghép chuỗi thô khi chưa encode.

Ví dụ với token có ký tự `+`, `/` hoặc `=`, nếu nối vào body không được percent-encode đúng, server có thể nhận giá trị khác với token gốc. Nên dùng thư viện HTTP có chức năng gửi form thay vì tự ghép chuỗi thủ công.

### 4.2. Cách xác thực khác

HTTP Basic trong ví dụ chỉ là **một lựa chọn**. Tùy sản phẩm, AS có thể chấp nhận mTLS, private_key_jwt hoặc cơ chế xác thực client khác được cấu hình riêng. Điểm bắt buộc là:

1. Credential thuộc về **thành phần được phép introspect**, không phải token nghiệp vụ mà client vừa đưa.
2. AS xác định bên gọi có quyền hỏi trạng thái của token theo chính sách, ví dụ chỉ được introspect access token của API/audience tương ứng.
3. Bí mật/khóa xác thực introspection được bảo vệ, có khả năng thay đổi/thu hồi và không được cấp cho trình duyệt hoặc mobile client.

Nếu dùng API Gateway, gateway có thể là một client introspection riêng. Trong mô hình nhiều Resource Server, không nên dùng một credential introspection có quyền đọc metadata toàn hệ thống khi từng API chỉ cần một tập quyền hẹp.

### 4.3. Nên lấy introspection URL ở đâu?

URL có thể được cấu hình cố định từ **Authorization Server đã tin cậy**, hoặc lấy từ metadata do AS công bố theo RFC 8414 khi triển khai hỗ trợ. Resource Server phải xác minh nguồn cấu hình và TLS; không xây URL introspection từ một phần chuỗi token do client đưa lên.

Với nhiều issuer/AS, có thể cần cấu hình tuyến hoặc tenant đáng tin để chọn endpoint đúng. **Không thử gửi cùng bearer token lần lượt đến nhiều Authorization Server không liên quan** vì có thể làm lộ token cho bên không được phép.

## 5. Bước 3 — Authorization Server nhận và xử lý request

Authorization Server không chỉ “tìm chuỗi token trong database”. Một quy trình an toàn thường gồm:

1. **Kiểm tra request:** POST, body đúng định dạng, có đúng tham số `token` và giới hạn kích thước yêu cầu.
2. **Xác thực bên gọi:** kiểm tra credential/certificate/assertion được cấu hình cho Resource Server.
3. **Phân quyền introspection:** bên gọi có được phép biết trạng thái và metadata của token này không?
4. **Tra cứu token:** tìm bản ghi hoặc kiểm tra token theo cơ chế AS hỗ trợ; nếu lưu HMAC/fingerprint thì tính lookup key tương ứng.
5. **Kiểm tra hiệu lực:** token tồn tại, đúng loại theo chính sách, chưa hết hạn (`exp`), chưa trước thời điểm hiệu lực (`nbf` nếu có), chưa bị thu hồi và grant/phiên thỏa các điều kiện mà AS áp dụng.
6. **Áp dụng chính sách đối với tài nguyên/bên gọi:** chỉ công bố thông tin mà bên introspect được quyền biết; tránh lộ dữ liệu cá nhân hoặc metadata nội bộ không cần thiết.
7. **Trả JSON:** tối thiểu `active` là boolean. Nếu còn hiệu lực, AS có thể trả thêm scope, client, subject, audience, thời hạn và các trường khác theo chính sách.

Thông tin token hợp lệ còn chịu ảnh hưởng bởi trạng thái grant và người dùng nếu kiến trúc AS gắn chúng với access token. Tuy nhiên, **một thay đổi ở Identity Provider không mặc nhiên làm token bị thu hồi** trừ khi AS đã định nghĩa và triển khai cơ chế liên kết trạng thái.

### 5.1. Tra cứu không nhất thiết dùng raw token làm khóa

Một thiết kế opaque token phổ biến:

```text
token_from_request = "opaque-access-token-AT1"
lookup_key = HMAC_SHA256(server_secret, "access-token:" + token_from_request)
record = token_store.find(lookup_key)
```

HMAC chỉ là **cách tra cứu và giảm nhu cầu lưu bearer token thô**, không chứng minh token còn active. AS tiếp tục kiểm tra `status`, `exp`, grant, resource và quyền công bố metadata.

Nên sinh opaque token bằng CSPRNG có entropy cao; token có thể dùng 32 byte ngẫu nhiên được mã hóa Base64URL như một lựa chọn thiết kế. RFC 7662 **không** bắt buộc opaque token dài một số ký tự cố định.

## 6. Bước 4 — Đọc đúng phản hồi introspection

### 6.1. Token còn hiệu lực: HTTP 200 với `active: true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "username": "alice",
  "token_type": "Bearer",
  "exp": 1796400600,
  "iat": 1796400000,
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "iss": "https://auth.example.test",
  "jti": "opaque-token-record-987"
}
```

Ý nghĩa từng nhóm trường:

| Trường | Ý nghĩa | Cách sử dụng thận trọng |
|---|---|---|
| **`active`** | Boolean cho biết token có đang hoạt động theo AS không | **Bắt buộc** kiểm tra `true`, không coi một giá trị string `"true"` là tương đương |
| `scope` | Chuỗi các scope cách nhau bằng khoảng trắng | Phân tách đúng, kiểm tra scope yêu cầu; không suy ra quyền nghiệp vụ từ scope chung |
| `client_id` | Client đã yêu cầu/được cấp token | Hữu ích cho policy về client; không thay subject khi grant là user |
| `username` | Tên người dùng dễ đọc nếu AS công bố | Có thể đổi/trùng; không dùng làm khóa định danh bền vững khi không có chính sách |
| `token_type` | Loại sử dụng token, thường `Bearer` | Kiểm tra nếu hợp đồng API yêu cầu |
| `exp` | Thời gian hết hạn dưới dạng Unix timestamp giây | Không cache/cho phép quá hạn; kiểm tra đơn vị giây, tránh nhầm mili-giây |
| `iat` | Thời điểm phát hành token | Có thể phục vụ audit và kiểm tra chính sách |
| `nbf` | Thời điểm token chưa có hiệu lực trước đó nếu có | Từ chối trước mốc, cho phép lệch đồng hồ nhỏ nếu policy quy định |
| `sub` | Chủ thể liên quan đến token | Xác định ngữ nghĩa user/client theo grant; không dựa vào email |
| **`aud`** | Audience/Resource Server đích | **Bắt buộc kiểm tra** nếu policy API yêu cầu audience |
| `iss` | Issuer được AS công bố | So khớp nguồn phát hành tin cậy nếu policy sử dụng |
| `jti` | ID token nếu AS sử dụng | Không coi đây là bearer secret hoặc bằng chứng quyền |

**`active` là trường chuẩn cốt lõi trong RFC 7662; các trường khác là tùy chọn hoặc phụ thuộc token/policy.** Resource Server không được mặc định mọi phản hồi có đủ `scope`, `aud`, `exp`, `sub`. Nếu API yêu cầu audience nhưng phản hồi thiếu `aud`, cách an toàn là **từ chối** hoặc áp dụng cơ chế thông tin đáng tin cậy khác đã được thiết kế, không tự chấp nhận mọi audience.

Trong ví dụ, `active: true` mới chỉ cho biết AS xác nhận token đang hoạt động. API vẫn phải kiểm tra scope `orders:read` cho `GET /orders/123`, audience cho Orders API và quyền thực tế trên đơn hàng 123.

### 6.2. Token không có hiệu lực: HTTP 200 với `active: false`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Theo RFC 7662, đây là phản hồi hợp lệ khi token không hoạt động hoặc không được nhận diện theo chính sách công bố. AS có thể trả `active:false` khi token:

- Không tồn tại, không được AS phát hành hoặc không được nhận dạng.
- Đã hết hạn hoặc bị thu hồi.
- Chưa được sử dụng theo điều kiện có hiệu lực, hoặc grant liên quan đã bị vô hiệu.
- Không được công bố trạng thái chi tiết cho Resource Server đang hỏi.

**Không cố phân loại lý do từ một phản hồi chỉ có `active:false`.** Đây là cơ chế giảm lộ metadata: caller không cần biết token từng tồn tại hay chủ thể nào sở hữu nó. Resource Server nên từ chối bearer token tương ứng, thông thường trả HTTP `401 Unauthorized` cho client với mô tả lỗi tối thiểu theo RFC 6750.

### 6.3. Ba trường hợp tuyệt đối không được nhập làm một

| HTTP từ introspection | Body mẫu | Ý nghĩa | Resource Server xử lý |
|---|---|---|---|
| **`200 OK`** | `{"active": true, ...}` | AS xác nhận token đang hoạt động theo phạm vi công bố | Tiếp tục kiểm tra aud/scope/exp/quyền; chưa mặc nhiên trả `200` cho client |
| **`200 OK`** | `{"active": false}` | Token không hoạt động hoặc không được công bố là hoạt động | Từ chối access token; thường `401` ở API |
| **`401 Unauthorized`** từ introspection endpoint | Không có JSON hợp lệ/chi tiết lỗi | Resource Server chưa được AS xác thực/ủy quyền introspection | Lỗi cấu hình/xác thực của API; **không** kết luận token người dùng đã bị thu hồi |
| **`429`, `5xx`, timeout** | Lỗi dịch vụ/mạng | Không có kết quả xác minh tin cậy mới | Dùng cache còn hạn nếu policy cho phép; nếu không thì fail closed và phản hồi dịch vụ thích hợp |
| **`200 OK`** nhưng JSON sai schema | `{"active":"yes"}` | Phản hồi không đáp ứng contract | Không cho phép token; ghi sự kiện kiểm tra lỗi contract |

**HTTP 200 của introspection không phải HTTP 200 của API nghiệp vụ.** API có thể nhận `active:true` nhưng vẫn phải trả `403 Forbidden` nếu thiếu scope/quyền, hoặc `401` nếu token không phù hợp yêu cầu xác thực.

## 7. Bước 5 — Resource Server quyết định cho phép hay từ chối

Sau introspection, quyết định tại Resource Server nên được chia thành các lớp:

1. **Tin cậy kết quả:** introspection do đúng AS trả, qua TLS và client HTTP tin cậy; cấu trúc JSON được kiểm tra chặt.
2. **Token hoạt động:** `active === true`, token đúng loại mà endpoint chấp nhận và không quá hạn theo metadata/policy.
3. **Audience:** token dành cho API này. Không nhận token cấp cho `payments-api` tại `orders-api`.
4. **Scope:** token có đủ quyền cho HTTP method/endpoint, ví dụ `orders:read` cho `GET` và `orders:write` cho `POST /orders`.
5. **Context nghiệp vụ:** chủ thể có được phép đọc/sửa **đối tượng cụ thể** không? Tenant, ownership, trạng thái đơn hàng và quy tắc phê duyệt vẫn do API kiểm tra.
6. **Ràng buộc bổ sung:** nếu token là sender-constrained (mTLS/DPoP) và API hỗ trợ, phải xác minh proof tương ứng; introspection `active:true` không thay thế chứng minh sở hữu khóa.

Ví dụ:

```text
Endpoint:  GET /orders/123
Required:  aud=orders-api, scope=orders:read, tenant=company-A

Introspection: active=true
               aud=orders-api
               scope="orders:read"
               sub=user-123

Authorization: user-123 được đọc order 123?
  true  -> trả dữ liệu
  false -> từ chối, dù token vẫn active=true
```

### 7.1. Mã lỗi phía API: 401, 403 hay 503?

| Tình huống | Hành vi API điển hình | Giải thích |
|---|---|---|
| Thiếu access token | `401 Unauthorized` | Client chưa cung cấp thông tin xác thực phù hợp |
| Token `active:false` hoặc hết hạn | `401` với `invalid_token` khi thích hợp | Credential không còn được chấp nhận |
| Token sai audience/issuer | Từ chối, thường `401` | Token không dành cho Resource Server này |
| Token hợp lệ nhưng không đủ scope | `403 Forbidden`, có thể `insufficient_scope` | Cần quyền khác; refresh đơn thuần không tự tăng scope |
| Token hợp lệ nhưng không được truy cập đối tượng | `403` hoặc `404` theo policy chống lộ tài nguyên | Quyền trên dữ liệu cụ thể không đủ |
| AS không khả dụng và không có cache hợp lệ | Fail closed; thường `503 Service Unavailable` | Không thể xác minh do lỗi hạ tầng, không thể kết luận token bị thu hồi |

Ví dụ response API khi access token hết hạn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ response khi thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Thông tin trong header lỗi nên hạn chế, không phản chiếu token thô hay metadata người dùng. Các mã HTTP cụ thể phụ thuộc hợp đồng API và RFC 6750 trong ngữ cảnh bearer authentication.

## 8. Mẫu pseudocode Resource Server gọi introspection

Giả mã sau tập trung vào **ràng buộc kiểm tra và an toàn khi lỗi**, không phải implementation hoàn chỉnh. Trong sản phẩm thật, thư viện HTTP phải có TLS verification, timeout, DNS/endpoint allowlist, client authentication và JSON parsing an toàn.

```text
authorize_order_read(http_request, order_id):
    token = extract_single_bearer_token(http_request)
    if token is missing_or_malformed:
        return HTTP_401

    # Cache phải phân biệt token, AS, resource và policy liên quan.
    key = secure_cache_key(token, trusted_issuer, "orders-api")
    entry = introspection_cache.get(key)

    if entry exists and entry.verified_until > now():
        metadata = entry.metadata
    else:
        result = post_form_to_configured_introspection_endpoint(
            token=token,
            token_type_hint="access_token",
            authentication=resource_server_credential,
            tls_verify=true,
            timeout=short_timeout
        )

        if result.network_error or result.http_5xx or result.http_429:
            return HTTP_503  # Không coi lỗi mạng là active=false.

        if result.http_401 or result.http_403:
            audit_service_auth_failure()
            return HTTP_503  # Lỗi quyền gọi introspection của API.

        if result.http_status != 200 or not valid_json_schema(result.body):
            audit_introspection_contract_error()
            return HTTP_503

        metadata = result.body
        if metadata.active is not boolean:
            return HTTP_503

        if metadata.active == false:
            cache_negative_briefly_if_policy_allows(key)
            return HTTP_401

        ttl = bounded_ttl(policy_cache_limit, metadata.exp, now())
        if ttl > 0:
            introspection_cache.put(key, metadata, ttl)

    if metadata.active != true:
        return HTTP_401

    if metadata.exp is required and now() >= metadata.exp:
        return HTTP_401

    if not audience_contains(metadata.aud, "orders-api"):
        return HTTP_401

    if not scope_contains(metadata.scope, "orders:read"):
        return HTTP_403

    if not subject_can_read_order(metadata.sub, order_id):
        return HTTP_403_or_404_according_to_policy

    return ALLOW
```

Điểm đáng chú ý: cache chỉ tái sử dụng **kết quả đã được AS xác minh trong TTL**. Pseudocode không có nhánh “AS đang lỗi nên coi như active”. Việc phân quyền theo tenant, scope phức tạp, sender constraint và hành động nghiệp vụ cần được thêm theo policy thực tế.

### 8.1. Vì sao không để client gọi introspection thay API?

Trong kiến trúc tiêu chuẩn, **client gửi access token đến Resource Server**, Resource Server xác minh. Nếu để client tự gọi introspection rồi gửi kết quả `active:true` cho API, client có thể:

- Giả mạo JSON phản hồi, bỏ qua thời điểm AS kiểm tra thật.
- Dùng kết quả của token khác hoặc của API khác.
- Cố tình bỏ qua audience/scope hoặc truyền metadata không được xác thực.

API chỉ được tin **phản hồi do chính mình nhận từ AS đáng tin**, hoặc một assertion nội bộ có ràng buộc và nguồn phát hành được bảo vệ, không tin kết quả xác minh do client tự khẳng định.

## 9. Cache introspection: giảm tải nhưng phải giữ giới hạn an toàn

Introspection thường tạo **network round-trip** từ Resource Server tới AS. Nếu mọi request API đều gọi AS, một endpoint có lưu lượng lớn có thể gặp độ trễ tăng và tạo tải lớn cho AS. Cache phản hồi giúp cải thiện hiệu năng, nhưng đổi lại **thông tin `active:true` có thể lạc hậu**.

### 9.1. Cache kết quả dương

Giả sử AS trả:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Một chính sách cache minh họa:

```text
ttl_positive = min(policy_ttl, max(0, token_exp - current_time))
```

Nếu policy TTL là 15 giây nhưng token chỉ còn 7 giây đến `exp`, cache dương phải hết hạn **không muộn hơn 7 giây** (có thể sớm hơn để trừ sai số đồng hồ). Nếu response không có `exp`, Resource Server phải dùng **TTL tối đa độc lập và chặt chẽ**; không mặc định cache vô hạn.

Cache key cần tránh token confusion và trùng ngữ cảnh, có thể dựa trên **HMAC của token + định danh AS/issuer và Resource Server hoặc policy**, không dùng giá trị hash không có khóa làm căn cứ duy nhất nếu muốn hạn chế khả năng correlation. Token raw không nên nằm trong log cache, key dễ đọc của dashboard hoặc hệ thống observability công khai.

### 9.2. Cache kết quả âm

Cache `active:false` trong thời gian rất ngắn có thể giảm chi phí quét token, nhưng cần cân nhắc:

- Không nhầm **`active:false` thật sự** với timeout/`5xx` hoặc credential introspection sai.
- Không kéo dài cache âm khiến một token tạm chưa hiệu lực do thời điểm `nbf` trở nên bị từ chối lâu hơn chính sách.
- Giới hạn số lượng cache key để tránh kẻ tấn công gửi lượng lớn token ngẫu nhiên làm đầy cache.
- Không lưu metadata nhạy cảm không cần thiết trong bản ghi cache âm.

Một số hệ thống không cache negative responses vì rủi ro và tần suất sử dụng; lựa chọn tùy mô hình tải/đe dọa. **Không có TTL chung bắt buộc trong RFC 7662** cho mọi API.

### 9.3. Tác động đến thu hồi

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant A as Authorization Server
    participant K as Cache introspection
    R->>A: Introspect AT1
    A-->>R: active=true, exp=...
    R->>K: Cache positive 15 giây
    Note over A: AT1 bị thu hồi
    R->>K: Request tiếp theo dùng AT1
    K-->>R: active=true còn hạn theo cache
    Note over R: Có thể còn chấp nhận AT1 trong phần TTL
    Note over K: Hết TTL hoặc được invalidation
    R->>A: Introspect AT1 lần nữa
    A-->>R: active=false
    R-->>R: Từ chối token
```

**Thu hồi ở AS không tự làm mọi cache đang giữ `active:true` được xóa ngay.** Nếu sản phẩm đòi khóa phiên gần tức thời, cần giảm TTL hoặc có cơ chế invalidation đáng tin cậy, hoặc kiểm tra trạng thái mới cho hành động nhạy cảm. Độ trễ thu hồi phải được **đo ở đường request thực tế**, gồm cả nhiều instance và vùng mạng.

## 10. Bảo vệ dữ liệu khi gửi token và nhận metadata

### 10.1. Token là bearer credential, không phải chuỗi vô hại

Người có bearer access token hợp lệ có thể gọi API trong phạm vi quyền mà token được cấp, trừ khi token được ràng buộc với bên sở hữu. Vì vậy:

- Chỉ gửi token đến **API và introspection endpoint tin cậy**, qua HTTPS/TLS.
- Không đưa token vào query string, URL, referer, browser history hoặc thông điệp lỗi.
- Cấu hình reverse proxy, tracing và APM để **mask hoặc loại bỏ Authorization header và form field `token`** trước khi log.
- Không gửi nguyên token tới hệ thống giám sát, analytics hay queue chỉ để debug.
- Bảo vệ credential Resource Server dùng gọi introspection: dùng secret manager/mTLS/private key khi phù hợp, luân chuyển và giới hạn quyền.
- Chỉ trả metadata introspection cần thiết cho API được phép; AS có thể hạn chế thông tin theo caller và audience.

### 10.2. Chống SSRF và nhầm issuer

Resource Server không nên chấp nhận một URL introspection do client tự gửi trong header hoặc query. Nếu hệ thống có nhiều AS, hãy chọn endpoint theo cấu hình đáng tin, chẳng hạn tenant đã được xác định qua route/registration. Không dùng ký tự trong opaque token để suy ra domain rồi gửi token ra ngoài.

Khi AS công bố metadata, xác minh nguồn và danh tính endpoint trước khi sử dụng. Một phản hồi có nội dung `"iss": "..."` chỉ là một phần metadata được kiểm tra trong ngữ cảnh **AS mà Resource Server đã tin**; không biến `iss` thành lý do tin một máy chủ mới.

### 10.3. Sender-constrained access token

Nếu token thuộc mô hình **DPoP-bound** hoặc **mTLS-bound**:

1. Authorization Server phát hành token có liên hệ với khóa/chứng thư người giữ.
2. Introspection có thể cung cấp metadata liên quan, ví dụ `cnf`, nếu chính sách giao thức hỗ trợ.
3. Resource Server phải xác minh proof sở hữu khóa trong **request tới API**, theo giao thức áp dụng; không chỉ kiểm tra `active:true`.

Trong mô hình bearer thông thường, không có bước chứng minh sở hữu; vì vậy việc giữ bí mật token, TTL ngắn và thu hồi hiệu quả đặc biệt quan trọng.

## 11. Chịu lỗi khi Authorization Server không sẵn sàng

Introspection bổ sung phụ thuộc mạng và trạng thái AS. Trong kiến trúc microservice, cần thiết kế trước các tình huống timeout, overload và mất kết nối để bảo vệ cả **an toàn** lẫn **khả năng sẵn sàng**.

### 11.1. Quy trình khi xảy ra timeout

```text
Client -> Orders API (opaque AT1)
Orders API -> introspection endpoint (timeout)

Nếu có cache dương của AT1 còn hạn và policy cho phép:
    áp dụng lại kết quả đã xác minh trong TTL của nó
Nếu không:
    KHÔNG cấp quyền dựa vào hình dạng token
    trả lỗi dịch vụ phù hợp, ví dụ HTTP 503
```

**Không biến timeout thành `active:false` như thể AS xác nhận token bị thu hồi**, vì điều này làm sai trạng thái và có thể kích hoạt logout/refresh không cần thiết. Cũng không biến timeout thành `active:true` để tăng availability.

### 11.2. Timeout, retry và circuit breaker

- Đặt timeout connect/read phù hợp độ trễ nội bộ; không để một HTTP request API chờ vô hạn.
- Nếu retry, giới hạn số lần, dùng backoff/jitter khi cần và tránh retry đồng loạt tạo **retry storm** lên AS.
- Dùng connection pooling, hạn chế concurrency và rate limiting ở lớp gọi introspection.
- Circuit breaker có thể ngăn tiếp tục gửi nhiều request thất bại, nhưng **không được tự cấp quyền khi breaker đang mở**.
- Phân biệt lỗi xác thực Resource Server (sai credential, thường 401 tại introspection) với lỗi hạ tầng (timeout, 5xx) và token inactive (HTTP 200, `active:false`).
- Có thể sử dụng introspection cache dương trong TTL hợp lệ; không tự kéo dài TTL vì hệ thống danh tính gặp sự cố nếu không có cơ chế chính sách rõ ràng.

### 11.3. Phụ thuộc tính nhất quán ở AS

Nếu AS lưu token/grant ở nhiều instance, introspection cần nhận thấy trạng thái phát hành và thu hồi nhất quán với mục tiêu dịch vụ. Một token vừa được cấp nhưng record chưa replicate có thể bị trả `active:false` bất thường; một token vừa thu hồi nhưng read replica cập nhật chậm có thể vẫn `active:true`.

Vì vậy, kiến trúc cần:

1. Lưu/commit bản ghi token trước khi trả token cho client.
2. Xác định mức nhất quán cần thiết cho introspection và revocation.
3. Theo dõi `issuance-to-introspection lag` và `revocation-to-denial lag`.
4. Kiểm thử trường hợp AS failover, chậm replication và nhiều Resource Server cache cùng token.

## 12. Trường hợp thực tế: Orders API và Payments API

Một nền tảng có hai Resource Server cùng dùng một Authorization Server:

- **Orders API** cần `scope=orders:read`, `aud=orders-api`.
- **Payments API** cần `scope=payments:create`, `aud=payments-api`.

AS phát hành opaque access token `AT-ORDERS` dành riêng cho Orders API. Client gửi token đến Orders API:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-ORDERS
```

Resource Server gửi:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=AT-ORDERS&token_type_hint=access_token
```

AS trả:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

| Thao tác | Kết quả đúng | Lý do |
|---|---|---|
| `GET /orders/123` khi user được đọc đơn hàng | Cho phép | Token còn active, đúng audience/scope và quyền tài nguyên |
| `POST /orders/123` yêu cầu `orders:write` | Từ chối, thường 403 | `orders:read` không tự bao gồm quyền ghi |
| Dùng `AT-ORDERS` gọi Payments API | Từ chối | Sai audience; AS có thể không công bố metadata cho API khác |
| Token bị thu hồi sau lúc được cache | Từ chối khi cache hết hạn hoặc invalidation có hiệu lực | Cache dương có thể làm chậm sự kiện thu hồi |
| Orders API gọi introspection bằng credential sai | Lỗi phía tích hợp/API | Không được coi HTTP 401 từ introspection là `active:false` |
| AS timeout và không có cache hợp lệ | Fail closed, lỗi dịch vụ | API chưa có bằng chứng token đang hợp lệ |

Ví dụ cho thấy thao tác **gửi token để kiểm tra** không kết thúc ở lệnh HTTP POST. Resource Server cần kết hợp phản hồi AS với **policy của chính API** trước khi thực thi nghiệp vụ.

## 13. Kiểm thử tích hợp introspection

Một kế hoạch test nên bao gồm các nhóm sau:

| Ca kiểm thử | Dữ liệu / điều kiện | Kỳ vọng |
|---|---|---|
| Token hợp lệ | Access token active, đúng scope/audience | API gọi introspection và cho phép khi đủ quyền dữ liệu |
| Token không tồn tại | Token ngẫu nhiên chưa được cấp | AS `200 {"active":false}`; API từ chối |
| Token hết hạn | `exp` ở quá khứ | AS đánh dấu inactive hoặc API từ chối theo policy |
| Token bị thu hồi | Grant/token đã revoke | AS trả inactive khi trạng thái cập nhật; cache không giữ vượt TTL |
| Sai audience | Token của API A gửi tới API B | API B từ chối |
| Thiếu scope | `orders:read` dùng cho endpoint ghi | API từ chối, thường `403` |
| Caller introspection không xác thực | API secret/certificate sai | AS từ chối introspection, không tiết lộ metadata token |
| `token_type_hint` thiếu hoặc sai | Token hợp lệ, hint không đúng | AS xử lý theo hỗ trợ; hint không tự quyết định hợp lệ |
| HTTP 200 nhưng JSON lỗi | `active` là string hoặc field không đúng type | API từ chối an toàn, không coi là token active |
| Timeout/`5xx` | AS unavailable | Cache còn hạn hoặc fail closed, không `active:true` giả |
| Cache dương gần hết hạn | `exp` còn 3 giây, policy TTL 15 giây | Cache không tồn tại quá thời điểm hết hạn token |
| Request chứa token trong URL | `?access_token=...` ngoài contract | API không dùng vị trí token không được phép |
| Metadata nhạy cảm | Token có nhiều claim nội bộ | AS giới hạn field theo quyền introspection của Resource Server |

Ngoài unit test, nên kiểm thử **tải đồng thời**, **failover AS**, **thay đổi credential Resource Server**, **TTL đa instance** và **thu hồi token trong lúc có request đang xử lý**.

### 13.1. Quan sát và audit mà không làm lộ token

Theo dõi tối thiểu:

- Số lần introspection, latency phân vị (p95/p99) và tỷ lệ `active:true/false`.
- Lỗi xác thực caller introspection, lỗi mạng, timeout và `5xx`.
- Cache hit/miss, TTL thực tế và lượng cache entry.
- Tỷ lệ API từ chối do thiếu scope, sai audience hoặc hết hạn.
- Độ trễ từ lúc revoke tại AS đến lúc API từ chối token.
- Các dấu hiệu thử token ngẫu nhiên hoặc bị replay ở mức bất thường.

**Không ghi raw token** vào metric label hoặc log để tổng hợp. Khi cần liên kết sự kiện, sử dụng fingerprint/HMAC, mã request và metadata ít nhạy cảm.

## 14. Những hiểu lầm phổ biến

**“HTTP 200 từ introspection nghĩa là token hợp lệ.”** Sai. HTTP 200 chỉ cho biết yêu cầu introspection được xử lý; `{"active":false}` vẫn là câu trả lời hợp lệ cho token không hoạt động.

**“Resource Server có thể gửi access token của user trong header Authorization để xác thực introspection.”** Không mặc định. Token đang kiểm tra thuộc tham số `token` của form; Resource Server phải dùng credential được AS cấp và chấp thuận riêng.

**“Introspection thành công thì không cần kiểm tra scope/audience.”** Sai. `active:true` không đồng nghĩa mọi quyền; API phải kiểm tra scope, audience và quyền trên dữ liệu.

**“`token_type_hint=access_token` là một bằng chứng token đúng loại.”** Sai. Hint giúp AS tối ưu tìm kiếm, không phải thông tin xác thực đáng tin và không quyết định trạng thái.

**“Token opaque không chứa thông tin nên không cần TLS.”** Sai. Opaque bearer token là credential; người có chuỗi hợp lệ có thể sử dụng nó theo quyền đã cấp.

**“AS timeout đồng nghĩa token đã bị revoke.”** Sai. Timeout nghĩa là không thể xác minh tại thời điểm đó; chỉ `active:false` hợp lệ từ AS mới là câu trả lời không hoạt động theo contract.

**“Có cache `active:true` thì cứ dùng đến khi AS hoạt động lại.”** Sai. Cache chỉ hợp lệ trong TTL đã cho phép, không được tự gia hạn vì AS gặp sự cố.

**“Introspection là chức năng riêng của JWT.”** Sai. RFC 7662 định nghĩa cơ chế tra cứu trạng thái token; opaque access token thường là một trường hợp điển hình.

**“Client tự gửi JSON `active:true` thì API có thể tin.”** Sai. Kết quả xác minh phải đến từ AS hoặc nguồn tin cậy mà Resource Server tự sử dụng và bảo vệ.

## 15. Checklist triển khai thao tác gửi token để kiểm tra

1. **Nhận token đúng cách:** client gửi Bearer access token vào vị trí API quy định, không dùng refresh token hoặc ID token.
2. **Xác định AS đáng tin:** introspection URL và issuer đến từ cấu hình/metadata đáng tin, không từ token do client tự cung cấp.
3. **Gửi HTTP đúng chuẩn:** POST, content type form URL encoded, tham số `token` bắt buộc và `token_type_hint` chỉ là gợi ý.
4. **Bảo vệ kết nối:** HTTPS/TLS được xác minh, timeout hợp lý, chống SSRF và rò token qua log/URL.
5. **Xác thực Resource Server:** credential introspection riêng, quyền tối thiểu, hỗ trợ rotation và thu hồi credential.
6. **Xử lý phản hồi đúng:** kiểm tra HTTP status và JSON schema; `active` phải là boolean `true` mới được xem là đang hoạt động.
7. **Kiểm tra quyền:** issuer, audience, scope, thời hạn, loại token, sender constraint nếu có và quyền nghiệp vụ.
8. **Phân biệt lỗi:** `200 active:false` khác với HTTP `401` của introspection, timeout và `5xx`.
9. **Cache an toàn:** TTL giới hạn, không vượt `exp`, cache theo token/issuer/resource phù hợp, xử lý kết quả âm cẩn thận.
10. **Đáp ứng thu hồi:** xác định độ trễ do cache và cơ chế invalidation cho API nhạy cảm.
11. **Fail closed:** không chấp nhận credential chưa được xác minh khi AS không khả dụng và không có cache dương còn hạn.
12. **Giám sát:** audit đầy đủ tỷ lệ lỗi, cache và độ trễ thu hồi nhưng không để lộ token hoặc metadata nhạy cảm.

## 16. Kết luận

**Gửi token để kiểm tra** trong OAuth 2.0 là quy trình bảo mật do **Resource Server** thực hiện: trích xuất access token từ request, gửi **POST `application/x-www-form-urlencoded`** đến **introspection endpoint tin cậy** với tham số `token`, tự xác thực với AS, rồi đọc **`active` và metadata** trước khi quyết định cho phép truy cập.

Với **opaque access token**, introspection giúp API kiểm soát hiệu lực, scope, audience, hạn dùng và việc thu hồi mà không cần hiểu định dạng nội bộ của token. Tuy nhiên, độ an toàn của toàn hệ thống còn phụ thuộc vào cách **Resource Server xác thực request introspection, xử lý lỗi mạng, cache kết quả và kiểm tra quyền nghiệp vụ**. Quy tắc cốt lõi: **`active:true` là điều kiện cần để xét quyền, không phải một giấy phép truy cập vô điều kiện.**

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Access Token Profile), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
