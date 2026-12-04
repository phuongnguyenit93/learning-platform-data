# Bảo vệ API bằng access token đúng audience và scope

## Bối cảnh và mục tiêu

Bài thực hành thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Thực hành**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là bài thực hành bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong bài lab này, bạn xây dựng chính sách bảo vệ cho một API quản lý đơn hàng. API chỉ chấp nhận access token được phát hành cho chính API đó và chỉ cho phép hành động phù hợp với scope đã được cấp. Bài tập cũng kiểm tra các trường hợp token sai audience, thiếu scope, hết hạn, sai chữ ký hoặc bị dùng nhầm ID Token.

Hai lớp kiểm soát phải cùng đúng:

- **Audience** xác định resource server nào được nhận token. Token dành cho Inventory API không thể được dùng tại Orders API chỉ vì chữ ký hợp lệ.
- **Scope** mô tả nhóm hành động client được cấp quyền yêu cầu trên resource. Token có `orders.read` có thể đọc đơn hàng nếu các kiểm tra quyền khác cũng đạt; nó không mặc nhiên cho phép sửa hoặc xóa đơn hàng.

Scope không thay thế audience, và cả audience lẫn scope không thay thế kiểm tra quyền trên từng tài nguyên. API vẫn phải xác minh issuer, chữ ký/trạng thái, thời hạn, token type, tenant và quyền sở hữu object theo chính sách.

Sau bài thực hành, người học có thể:

- Cấu hình một resource server với issuer và audience được tin cậy.
- Phân biệt JWT access token với opaque access token và chọn cách xác minh phù hợp.
- Kiểm tra `iss`, `aud`, chữ ký, thời hạn và token profile trước khi xử lý request.
- Ánh xạ endpoint/action sang scope tối thiểu.
- Phân biệt `401 invalid_token` với `403 insufficient_scope`.
- Kiểm thử token hợp lệ, token sai audience, token thiếu scope và ID Token bị dùng nhầm.
- Kiểm tra quyền trên tenant và object sau khi xác minh token.
- Thu thập log phục vụ điều tra mà không làm lộ bearer token.

## Kịch bản thực hành

> Một ứng dụng bán hàng gọi Orders API để đọc và tạo đơn. Hệ thống còn có Inventory API để đọc tồn kho. Cùng một Authorization Server phát hành token cho cả hai API.

Bạn cần bảo vệ hai endpoint:

| Endpoint | Scope tối thiểu | Hành động |
|---|---|---|
| `GET /v1/orders` | `orders.read` | Đọc danh sách đơn hàng mà principal được phép xem. |
| `GET /v1/orders/{orderId}` | `orders.read` | Đọc một đơn hàng sau khi kiểm tra tenant/ownership. |
| `POST /v1/orders` | `orders.write` | Tạo đơn hàng sau khi kiểm tra quyền và dữ liệu nghiệp vụ. |

Orders API có audience `https://api.example.com/orders`. Inventory API có audience `https://api.example.com/inventory`. Cả hai có thể dùng cùng issuer nhưng phải kiểm tra audience riêng.

### Thành phần và luồng

```mermaid
flowchart LR
    U[User / Workload] --> C[OAuth Client]
    C -->|Authorization Code + PKCE hoặc Client Credentials| AS[Authorization Server]
    AS -->|Access token: aud Orders API, scope được cấp| C
    C -->|Bearer access token| O[Orders API]
    O --> V[Token validation]
    V --> A[Audience + scope + resource policy]
    A --> D[(Orders data)]
    C -->|Token có aud Inventory API| I[Inventory API]
```

Orders API không cần biết client đã lấy token bằng Authorization Code hay Client Credentials để xác minh token. API cần kiểm tra token theo profile và chính sách của resource server; cách xác định subject/actor có thể khác theo grant.

## Thông số lab

Sử dụng các giá trị giả lập sau trong toàn bộ bài tập:

| Thuộc tính | Giá trị |
|---|---|
| Issuer tin cậy | `https://identity.example.com` |
| Orders API audience | `https://api.example.com/orders` |
| Inventory API audience | `https://api.example.com/inventory` |
| Client ID | `storefront-web` |
| Scope đọc đơn | `orders.read` |
| Scope tạo đơn | `orders.write` |
| Scope đọc tồn kho | `inventory.read` |
| Endpoint kiểm tra | `GET /v1/orders` |
| Endpoint tạo | `POST /v1/orders` |

Các domain và token trong bài chỉ là dữ liệu minh họa. Không dùng credential hoặc token production trong môi trường lab.

### Tiền điều kiện

- Có Authorization Server/OP test đã đăng ký client `storefront-web`.
- Authorization Server hỗ trợ phát hành access token cho resource/audience cụ thể. Nếu hỗ trợ Resource Indicators theo RFC 8707, có thể dùng tham số `resource`.
- Có Orders API test và Inventory API test, hoặc mock resource server tương đương.
- Biết issuer, metadata/discovery endpoint và JWKS URI đã được xác minh từ cấu hình tin cậy.
- Có thể tạo token test với các scope khác nhau và audience khác nhau.
- Có công cụ gửi HTTP request như `curl`, REST client hoặc test harness.
- Có log ứng dụng đã redaction header `Authorization`.

Nếu Authorization Server chỉ phát hành opaque token, thực hiện phần introspection. Nếu phát hành JWT access token, thực hiện phần xác minh chữ ký/JWKS. Không ép opaque token phải có JWT claims hoặc decode opaque token như JWT.

## Bước 1: Đăng ký resource server và audience

Định nghĩa một identifier ổn định cho từng API. Audience nên đại diện cho resource server, không phải tên người dùng hoặc tên client.

```text
Orders API audience:
https://api.example.com/orders

Inventory API audience:
https://api.example.com/inventory
```

Trong Authorization Server, cấu hình client `storefront-web` được phép yêu cầu scope liên quan và truy cập resource tương ứng. Cấu hình có thể được biểu diễn khái niệm như sau:

```yaml
resources:
  - identifier: "https://api.example.com/orders"
    allowed_scopes:
      - "orders.read"
      - "orders.write"

  - identifier: "https://api.example.com/inventory"
    allowed_scopes:
      - "inventory.read"

clients:
  - client_id: "storefront-web"
    allowed_resources:
      - "https://api.example.com/orders"
      - "https://api.example.com/inventory"
    allowed_scopes:
      - "orders.read"
      - "orders.write"
      - "inventory.read"
```

Đây là cấu hình minh họa, không phải schema bắt buộc của OAuth. Authorization Server phải quyết định scope nào thực sự được cấp dựa trên client registration, grant, user consent và policy. Client gửi yêu cầu scope không có nghĩa scope đó chắc chắn được cấp.

### Yêu cầu token cho Orders API

Nếu Authorization Server hỗ trợ Resource Indicators, client có thể yêu cầu resource và scope phù hợp trong authorization/token flow theo profile hỗ trợ:

```text
resource=https://api.example.com/orders
scope=orders.read orders.write
```

Trong Authorization Code Flow, resource/scope có thể được gửi trong authorization request theo khả năng server và profile. Với Client Credentials, client yêu cầu token cho resource cần gọi theo policy của Authorization Server.

Không tự ghép audience vào JWT hoặc sửa token sau khi nhận. Chỉ Authorization Server mới có quyền phát hành token và quyết định audience/claims.

### Kiểm tra kết quả cấp quyền

Sau khi token được cấp, kiểm tra scope thực tế trong token response hoặc introspection result. Server có thể cấp tập scope hẹp hơn yêu cầu. Ứng dụng client phải xử lý đúng quyền được cấp và không giả định request ban đầu đã được chấp thuận đầy đủ.

## Bước 2: Cấu hình trust của Orders API

Orders API phải có cấu hình tin cậy rõ ràng:

```yaml
security:
  trusted_issuer: "https://identity.example.com"
  expected_audience: "https://api.example.com/orders"
  allowed_signing_algorithms:
    - "RS256"
  required_token_type: "at+jwt"
  clock_skew_seconds: 60
```

Ví dụ này giả định JWT access token theo profile tương ứng và `typ=at+jwt`. Nếu Authorization Server sử dụng token profile khác, hãy cấu hình theo hợp đồng đã thống nhất; không áp đặt `at+jwt` lên opaque token hoặc một profile không công bố trường này.

Không lấy issuer hoặc JWKS URI từ token chưa xác minh. Issuer phải được cấu hình từ discovery/configuration tin cậy. `kid` chỉ dùng để chọn key trong JWKS đã gắn với issuer đó.

### Xác minh JWT access token

Khi token là JWT access token, Orders API cần thực hiện các bước sau theo token profile:

1. Nhận token từ `Authorization: Bearer` qua HTTPS.
2. Kiểm tra cấu trúc và loại token theo profile đã cấu hình.
3. Chọn issuer từ trusted configuration, không tin `iss` chưa xác minh.
4. Lấy khóa từ JWKS đã xác minh của issuer; chọn khóa phù hợp với `kid`, key type và thuật toán được phép.
5. Xác minh chữ ký bằng allowlist thuật toán; không chấp nhận `alg=none` hoặc algorithm confusion.
6. Kiểm tra `iss` khớp chính xác issuer tin cậy.
7. Kiểm tra `aud` chứa audience của Orders API theo quy tắc token profile.
8. Kiểm tra `exp`, `nbf` nếu có và các giới hạn thời gian theo policy.
9. Kiểm tra token type/profile, ví dụ `typ=at+jwt` khi dùng JWT Access Token Profile.
10. Đọc scope/permission sau khi token đã được xác minh.

Không chỉ decode JWT rồi tin payload. Chữ ký hợp lệ cũng chưa đủ nếu `aud` không dành cho Orders API.

Ví dụ payload minh họa của JWT access token:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-2048",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "scope": "orders.read orders.write",
  "iat": 1893452400,
  "exp": 1893452700,
  "jti": "at-7c1d9a"
}
```

Header JWT theo profile JWT access token có thể dùng `typ: at+jwt`. Payload trên chỉ là ví dụ; claim bắt buộc và semantics thực tế phải tuân theo token profile của Authorization Server và resource server.

### Xác minh opaque access token

Opaque token không thể được xác minh bằng cách đọc JWT header/payload. Orders API dùng introspection endpoint của Authorization Server theo RFC 7662 hoặc cơ chế trạng thái đã được triển khai.

Ví dụ request introspection từ resource server đã được xác thực:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Ví dụ response:

```json
{
  "active": true,
  "iss": "https://identity.example.com",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "sub": "user-2048",
  "scope": "orders.read orders.write",
  "exp": 1893452700
}
```

Orders API chỉ tiếp tục nếu token active và các thuộc tính issuer, audience, thời hạn, scope cùng policy phù hợp. Introspection response phải được bảo vệ như dữ liệu bảo mật; không ghi raw token hoặc response đầy đủ vào log nếu có dữ liệu nhạy cảm.

Nếu introspection endpoint không khả dụng, resource server phải có chính sách fail-closed phù hợp. Không bỏ qua introspection và chấp nhận token chỉ vì API đang cần hoạt động.

## Bước 3: Viết policy scope cho từng endpoint

Tạo bảng ánh xạ endpoint/action sang scope:

| Method | Path | Scope bắt buộc | Điều kiện bổ sung |
|---|---|---|---|
| `GET` | `/v1/orders` | `orders.read` | Chỉ trả các đơn thuộc tenant/principal được phép xem. |
| `GET` | `/v1/orders/{orderId}` | `orders.read` | Kiểm tra ownership hoặc quan hệ được ủy quyền với đơn hàng. |
| `POST` | `/v1/orders` | `orders.write` | Kiểm tra quyền tạo đơn, hạn mức và trạng thái tài khoản. |
| `DELETE` | `/v1/orders/{orderId}` | Không triển khai trong lab | Không suy ra quyền xóa từ `orders.write`; cần scope/policy riêng nếu có chức năng xóa. |

Scope là chuỗi phân biệt theo giá trị. Nếu token có `orders.read.all` thì không được coi đó là `orders.read` chỉ vì có cùng tiền tố. Hãy parse scope thành tập giá trị theo định dạng profile, rồi so khớp chính xác.

### Pseudocode kiểm tra request

```text
handle(request):
    token = extract_bearer_token(request)
    if token is missing:
        return 401 with WWW-Authenticate: Bearer

    result = validate_access_token(token)
    if result is invalid:
        return 401 with error="invalid_token"

    principal = result.principal
    granted_scopes = parse_exact_scope_values(result.scope)

    required_scope = policy_for(request.method, request.path)
    if required_scope is not in granted_scopes:
        return 403 with error="insufficient_scope"

    if not authorize_resource(principal, request.resource):
        return 403 or 404 according to disclosure policy

    return execute_business_operation(request)
```

Pseudocode mô tả thứ tự logic, không phải implementation hoàn chỉnh. Hàm `validate_access_token` phải kiểm tra issuer, audience, chữ ký/trạng thái, thời hạn và token profile trước khi trả principal hoặc scope.

### Scope không thay thế object-level authorization

Người dùng có `orders.read` vẫn không được đọc mọi đơn hàng. Ví dụ Alice có thể đọc đơn của tenant A nhưng không được đọc đơn của tenant B. API cần kiểm tra:

- Tenant của session/token context đã được xác minh.
- Membership hoặc relationship hiện tại của principal.
- Tenant của order trong database.
- Ownership hoặc quan hệ được ủy quyền với object.
- Policy bổ sung như trạng thái đơn, vùng dữ liệu hoặc vai trò nghiệp vụ.

Không chỉ lọc theo `orderId` do caller gửi rồi trả dữ liệu. Query/resource lookup phải gắn với tenant/principal được phép để ngăn IDOR/BOLA và cross-tenant access.

## Bước 4: Gửi request hợp lệ

Giả sử client có access token với:

- `iss=https://identity.example.com`.
- `aud=https://api.example.com/orders`.
- `scope=orders.read`.
- Token còn hiệu lực và chữ ký/trạng thái hợp lệ.

Request đọc danh sách đơn:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-read-access-token>
Accept: application/json
```

Kết quả mong đợi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "ord-1001", "status": "processing"},
    {"id": "ord-1002", "status": "shipped"}
  ]
}
```

Response chỉ chứa các đơn mà principal được phép xem. Scope hợp lệ không miễn trừ kiểm tra quyền trên từng object.

## Bước 5: Kiểm tra thiếu scope

Dùng token có audience đúng cho Orders API nhưng chỉ có scope `orders.read`, rồi gửi request tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-read-access-token>
Content-Type: application/json

{
  "productId": "SKU-42",
  "quantity": 2
}
```

Kết quả mong đợi là `403 Forbidden` vì token đã được xác minh nhưng không có quyền `orders.write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
Content-Type: application/json

{
  "error": "insufficient_scope",
  "message": "Access token does not grant the required permission."
}
```

Không trả `200` rồi dựa vào UI để ẩn chức năng tạo đơn. Authorization phải được thực thi ở API server.

## Bước 6: Kiểm tra sai audience

Lấy token được phát hành cho Inventory API:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-2048",
  "aud": "https://api.example.com/inventory",
  "scope": "inventory.read",
  "exp": 1893452700
}
```

Gửi token này đến Orders API:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <inventory-access-token>
```

Kết quả mong đợi là `401 Unauthorized` với `invalid_token` hoặc lỗi token tương đương theo API error contract. Token được ký bởi issuer đúng nhưng audience dành cho API khác; Orders API phải từ chối trước khi kiểm tra scope nghiệp vụ.

Không sửa cấu hình Orders API để chấp nhận cả hai audience chỉ vì hai API cùng thuộc một công ty. Nếu một service thực sự cần nhận token cho nhiều resource, hãy thiết kế audience/policy rõ ràng và đánh giá blast radius; mặc định nên dùng token riêng cho từng resource server.

## Bước 7: Kiểm tra các token không hợp lệ khác

Thực hiện từng trường hợp và ghi lại status/reason code:

| Trường hợp | Dữ liệu thay đổi | Kết quả mong đợi |
|---|---|---|
| Không có token | Bỏ `Authorization` header | `401`; không thực hiện business logic. |
| Token sai chữ ký | Thay đổi payload hoặc dùng key không tin cậy | `401 invalid_token`. |
| Token hết hạn | `exp` nằm trong quá khứ | `401 invalid_token`. |
| Token chưa có hiệu lực | `nbf` ở tương lai ngoài clock skew | `401 invalid_token`. |
| Sai issuer | `iss` không khớp issuer đã cấu hình | `401 invalid_token`. |
| Sai audience | `aud` không chứa Orders API | `401 invalid_token`. |
| ID Token gửi đến API | Gửi ID Token thay access token | `401 invalid_token`/token type rejected. |
| Opaque token inactive | Introspection trả `active=false` | `401 invalid_token`. |
| Token đúng nhưng thiếu scope | Token có audience đúng, thiếu `orders.write` | `403 insufficient_scope`. |
| Scope chỉ gần giống | Token có `orders.read.all`, endpoint cần `orders.read` | Từ chối nếu policy không định nghĩa quan hệ kế thừa. |
| Token hợp lệ nhưng sai tenant | Principal không thuộc tenant của order | `403` hoặc `404` theo disclosure policy. |

Với token sai chữ ký, không sửa payload để tạo một JWT “gần giống” rồi mong API chấp nhận. Mục tiêu là xác nhận verifier từ chối token không hợp lệ.

## Bước 8: Kiểm tra client xin token đúng resource và scope

Client phải yêu cầu đúng quyền cần thiết. Ví dụ, một thao tác chỉ đọc danh sách đơn không nên yêu cầu `orders.write` hoặc `inventory.read`.

Authorization request minh họa:

```http
GET /authorize?response_type=code&client_id=storefront-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders&state=<random-state>&nonce=<random-nonce>&code_challenge=<S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Đây là ví dụ khi Authorization Server hỗ trợ Resource Indicators và các tham số tương ứng trong authorization request. Dùng đúng endpoint/flow và policy của provider.

Sau token exchange, kiểm tra token thực tế có audience Orders API và scope được cấp phù hợp. Nếu Authorization Server chỉ cấp `orders.read`, client không được suy diễn rằng `orders.write` cũng được cấp chỉ vì đã yêu cầu cả hai.

Nếu client cần gọi cả Orders API và Inventory API, nên yêu cầu token riêng theo resource khi Authorization Server hỗ trợ. Không chuyển tiếp token của Orders API sang Inventory API.

## Bước 9: Phân biệt xác thực token và phân quyền

Resource server cần phân loại kết quả:

| Tình huống | Lớp thất bại | Phản hồi thường dùng |
|---|---|---|
| Thiếu token | Authentication | `401 Unauthorized` |
| Chữ ký/issuer/audience/expiry sai | Token validation | `401 Unauthorized`, `invalid_token` |
| Token inactive/revoked | Token status | `401 Unauthorized`, `invalid_token` |
| Token hợp lệ nhưng thiếu scope | Authorization | `403 Forbidden`, `insufficient_scope` |
| Scope đúng nhưng không sở hữu object | Object-level authorization | `403` hoặc `404` theo policy |
| Token introspection/JWKS dependency unavailable | Dependency/availability | Fail closed; có thể `503` thay vì giả vờ token không hợp lệ |

Không trả `403 insufficient_scope` cho token sai audience. Điều đó làm mờ ranh giới giữa token dành cho resource server khác và token đã xác thực nhưng thiếu quyền.

Thông tin lỗi trả ra bên ngoài cần đủ để client xử lý nhưng không tiết lộ chi tiết nội bộ như key URI, thuật toán riêng, stack trace hoặc trạng thái account nhạy cảm. Log nội bộ có thể ghi reason code chi tiết hơn.

## Bước 10: Kiểm tra token lifecycle và thu hồi

Access token có thời hạn. Khi hết hạn hoặc bị thu hồi, API phải từ chối token theo cơ chế kiểm tra trạng thái được thiết kế.

Với JWT tự xác minh offline, Resource Server có thể không biết token bị thu hồi ngay lập tức nếu không có denylist, introspection hoặc cơ chế cập nhật trạng thái. Với opaque token, introspection thường cho biết `active` tại thời điểm kiểm tra, nhưng cache kết quả có thể tạo độ trễ thu hồi.

Thực hiện kiểm thử:

1. Gọi API bằng token còn hiệu lực: request đạt nếu audience/scope/permission đúng.
2. Chờ token hết hạn hoặc dùng token test đã hết hạn: API từ chối.
3. Thu hồi token/grant ở Authorization Server theo cơ chế test: xác nhận thời gian để API ngừng chấp nhận token.
4. Nếu dùng introspection, kiểm tra cache TTL và hành vi khi `active=false`.
5. Nếu dùng JWT offline, kiểm tra chiến lược denylist/event/revocation phù hợp với yêu cầu thu hồi.
6. Xác nhận refresh token không được gửi đến Resource Server và không bị log.

Không khẳng định JWT đã thu hồi ngay lập tức nếu kiến trúc không có cơ chế truyền trạng thái thu hồi. Ghi rõ SLA thu hồi thực tế và kiểm thử theo SLA đó.

## Bảng test case end-to-end

| ID | Token | Audience | Scope | Request | Kết quả mong đợi |
|---|---|---|---|---|---|
| T01 | Hợp lệ | Orders API | `orders.read` | `GET /v1/orders` | `200` nếu resource policy cho phép. |
| T02 | Hợp lệ | Orders API | `orders.read` | `POST /v1/orders` | `403 insufficient_scope`. |
| T03 | Hợp lệ | Inventory API | `inventory.read` | `GET /v1/orders` | `401 invalid_token` do sai audience. |
| T04 | Hết hạn | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T05 | Sai chữ ký | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T06 | Sai issuer | Orders API | `orders.read` | `GET /v1/orders` | `401 invalid_token`. |
| T07 | ID Token | Client ID RP | Không phải API scope | `GET /v1/orders` | `401`/token type rejected. |
| T08 | Opaque inactive | Orders API | Bất kỳ | `GET /v1/orders` | `401 invalid_token`. |
| T09 | Hợp lệ | Orders API | `orders.read.all` | `GET /v1/orders` | Từ chối nếu không có mapping scope được định nghĩa. |
| T10 | Hợp lệ | Orders API | `orders.read` | Đọc order tenant khác | `403` hoặc `404`. |
| T11 | Bị thu hồi | Orders API | `orders.read` | `GET /v1/orders` | Từ chối trong SLA thu hồi đã cam kết. |
| T12 | Hợp lệ | Orders API | `orders.read orders.write` | `POST /v1/orders` | `201` nếu kiểm tra nghiệp vụ/resource đạt. |

## Ví dụ thực hành với HTTP client

Thay placeholder bằng token test được Authorization Server cấp. Không dán token thật vào tài liệu, ticket hoặc terminal history dùng chung.

### Test 1: đọc đơn hàng bằng scope đúng

```bash
curl --request GET \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <orders-read-token>' \
  --header 'Accept: application/json'
```

Mong đợi `200 OK` và dữ liệu chỉ thuộc phạm vi principal được phép.

### Test 2: thiếu scope ghi

```bash
curl --request POST \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <orders-read-token>' \
  --header 'Content-Type: application/json' \
  --data '{"productId":"SKU-42","quantity":2}'
```

Mong đợi `403 Forbidden` với `insufficient_scope` vì token chỉ có `orders.read`.

### Test 3: token của API khác

```bash
curl --request GET \
  --url https://api.example.com/v1/orders \
  --header 'Authorization: Bearer <inventory-token>'
```

Mong đợi `401 Unauthorized` vì audience của token là Inventory API.

### Test 4: không gửi token

```bash
curl --request GET \
  --url https://api.example.com/v1/orders
```

Mong đợi `401 Unauthorized`. API không trả dữ liệu hoặc thực hiện business operation khi chưa có credential hợp lệ.

## Logging và vận hành an toàn

Ghi log phục vụ chẩn đoán nhưng không làm lộ token:

| Nên ghi | Không ghi |
|---|---|
| Correlation ID/request ID | Raw access token hoặc refresh token |
| Issuer ID nội bộ đã cấu hình | Toàn bộ JWT payload có dữ liệu cá nhân nếu không cần |
| Audience dự kiến và kết quả match | `Authorization` header |
| `kid` và JWKS cache version | Private key/client secret |
| Endpoint/action và scope decision | Authorization code/PKCE verifier |
| HTTP status và reason code | Cookie phiên hoặc introspection credential |
| Resource/tenant reference đã pseudonymize | Dữ liệu đơn hàng nhạy cảm không cần thiết |

Các metric hữu ích:

- Tỷ lệ token validation thành công/thất bại theo reason code.
- Số request sai audience và thiếu scope.
- JWKS refresh failure hoặc introspection latency/error.
- Thời gian propagation sau token/grant revocation.
- Số lần API từ chối do tenant/object authorization.
- Số request gửi ID Token hoặc token type không phù hợp.

Không dùng raw token làm metric label hoặc trace attribute. Không tạo metric label từ user ID tùy ý vì cardinality và privacy risk.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Chỉ xác minh chữ ký | Token của API khác có thể được chấp nhận | Kiểm tra `iss`, `aud`, thời hạn, token type và profile. |
| Bỏ qua audience | Token bị dùng xuyên resource server | Mỗi API có expected audience và kiểm tra chính xác. |
| Coi scope là audience | Token có scope phù hợp nhưng dành cho API khác | Kiểm tra audience trước, scope sau. |
| Kiểm tra scope bằng substring | `orders.read.all` có thể vô tình khớp `orders.read` | Parse scope thành tập token và so khớp chính xác. |
| Dùng ID Token để gọi API | Sai mục đích và audience | Chỉ dùng access token cho Resource Server. |
| Tin scope mà chưa xác minh chữ ký | Attacker có thể tự sửa claim scope | Chỉ đọc scope sau khi token validation thành công. |
| Coi scope đúng là đủ quyền trên mọi object | BOLA/IDOR/cross-tenant access | Kiểm tra ownership, tenant membership và object policy. |
| Chấp nhận token khi introspection lỗi | Fail open, token không xác định trạng thái vẫn được dùng | Fail closed theo policy; báo dependency unavailable. |
| Không tính độ trễ revocation | Token bị thu hồi vẫn được chấp nhận qua cache | Đặt cache TTL/SLA và kiểm thử propagation. |
| Cấp scope rộng hơn nhu cầu | Token bị lộ gây thiệt hại lớn | Least privilege và scope theo action/resource. |
| Log bearer token để debug | Credential bị lộ qua log/trace | Redaction, correlation ID và reason code. |

## Tiêu chí hoàn tất

Bài lab đạt yêu cầu khi:

- Orders API chỉ tin issuer đã cấu hình.
- Orders API xác minh đúng JWT access token hoặc introspection result theo token type.
- Token có audience Inventory API bị từ chối tại Orders API.
- Token thiếu `orders.write` không thể tạo đơn.
- Token có `orders.read` chỉ đọc được dữ liệu mà principal được phép xem.
- ID Token không được chấp nhận làm access token.
- Token hết hạn, sai chữ ký, sai issuer hoặc inactive bị từ chối.
- Scope được so khớp chính xác, không dùng substring.
- Tenant/object authorization được kiểm tra độc lập với scope.
- API trả lỗi phân biệt authentication và authorization theo error contract.
- Log/trace không chứa raw token hoặc credential.
- Hành vi thu hồi và độ trễ cache được ghi nhận, kiểm thử theo SLA.

### Bài nộp thực hành

Chuẩn bị các bằng chứng sau trong môi trường học tập:

1. Bảng cấu hình issuer, audience và scope của Orders API/Inventory API.
2. Sơ đồ luồng client lấy token và gọi resource server.
3. Bảng mapping endpoint/action sang scope và kiểm tra object-level policy.
4. Kết quả test T01–T12, gồm HTTP status và reason code; không đính kèm token thật.
5. Một ví dụ log đã redaction cho trường hợp sai audience và một trường hợp thiếu scope.
6. Mô tả cách API xử lý token hết hạn/thu hồi và cách đo revocation propagation.

## Nguyên tắc ghi nhớ

- Access token phải được phát hành cho đúng resource server; audience không khớp thì API từ chối dù chữ ký hợp lệ.
- Scope là quyền được cấp cho hành động; scope không thay thế audience và không tự chứng minh quyền trên object.
- Xác minh issuer, chữ ký/trạng thái, audience, thời hạn và token profile trước khi đọc scope.
- JWT access token cần được xác minh bằng JWKS tin cậy; opaque token cần introspection hoặc cơ chế trạng thái tương ứng.
- ID Token dành cho RP, access token dành cho Resource Server; không dùng hai loại thay thế nhau.
- So khớp scope theo giá trị chính xác; không dùng substring hoặc tiền tố.
- `401` phù hợp với token thiếu/không hợp lệ; `403 insufficient_scope` phù hợp khi token hợp lệ nhưng thiếu quyền.
- Sau scope check vẫn phải kiểm tra tenant, ownership và quyền trên resource cụ thể.
- Không log bearer token, refresh token, authorization code, verifier hoặc client credential.
- Kiểm thử cả token hợp lệ lẫn token sai audience/scope/profile và ghi nhận SLA thu hồi thực tế.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
