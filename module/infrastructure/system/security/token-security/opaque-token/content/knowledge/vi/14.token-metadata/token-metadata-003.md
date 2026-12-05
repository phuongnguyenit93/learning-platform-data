# Client identifier trong metadata của opaque access token

**Chương:** Token metadata  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **Client application** là ứng dụng yêu cầu hoặc sử dụng quyền truy cập vào tài nguyên được bảo vệ. **Client identifier (`client_id`)** là mã định danh mà **Authorization Server (AS)** gán cho Client khi đăng ký, giúp AS xác định ứng dụng nào đang tham gia một giao dịch cấp quyền. Với **opaque access token**, thông tin Client gắn với token thường nằm trong metadata phía AS và có thể được cung cấp cho **Resource Server (RS)** thông qua **token introspection (RFC 7662)**.

**Điểm quan trọng nhất:** `client_id` cho biết *Client nào gắn với token theo dữ liệu của AS*, **không phải** bằng chứng rằng bên đang gửi HTTP request chính là Client đó. `client_id` cũng không phải mật khẩu, không phải định danh người dùng và không thay thế `active`, `scope` hoặc `aud` trong quyết định phân quyền.

Bài học phân tích ý nghĩa và vòng đời của `client_id`, cách trường này xuất hiện trong introspection response, ranh giới tin cậy giữa Client–AS–RS, cách bảo vệ hệ thống đa Client/đa tenant và những lỗi thiết kế thường dẫn đến cấp quyền sai.

## 1. `client_id` là gì và do ai cấp?

Theo **RFC 6749, mục 2.2**, AS cấp một **client identifier** cho Client đã đăng ký. Đây là một chuỗi đại diện cho thông tin đăng ký do AS quản lý. Nó phải **duy nhất trong phạm vi AS** và **không phải bí mật**; không được dùng riêng `client_id` như phương thức xác thực Client.

Ví dụ hệ thống đơn hàng có ba ứng dụng:

| OAuth Client | `client_id` minh họa | Mục đích |
|---|---|---|
| Web backend quản lý đơn hàng | `orders-web` | Xin token để gọi `orders-api` thay mặt nhân viên. |
| Ứng dụng di động | `orders-mobile` | Xin quyền đọc dữ liệu đơn hàng trên điện thoại. |
| Dịch vụ đối soát chạy tự động | `reconciliation-service` | Dùng `client_credentials` để gọi API theo quyền của dịch vụ. |

Các giá trị trên là ví dụ đăng ký trong một AS; **OAuth không quy định** một Client phải có tên theo dạng `orders-web`. AS có thể tạo giá trị ngẫu nhiên hoặc cấu hình theo hệ thống, miễn phù hợp tính duy nhất, giới hạn kích thước và chính sách quản lý Client.

### `client_id` khác `client_secret`

| Thuộc tính | `client_id` | `client_secret` |
|---|---|---|
| Vai trò | **Định danh** đăng ký của Client. | Có thể là **bí mật xác thực** của confidential Client. |
| Có phải bí mật? | **Không.** | **Có**, khi Client có secret được AS cấp. |
| Có thể xuất hiện ở authorization request? | Có, thường là tham số `client_id`. | Không đưa vào URL hoặc mã frontend. |
| Tự nó chứng minh danh tính Client? | **Không.** | Chỉ khi dùng đúng cơ chế xác thực đã đăng ký, kết hợp kiểm tra của AS. |
| SPA/native app có giữ an toàn không? | Có thể sử dụng như định danh công khai. | Không thể coi secret nhúng trong JavaScript/gói mobile là bí mật. |

**Confidential Client** có thể dùng xác thực bằng secret, private-key JWT hoặc cơ chế khác do AS chấp nhận. **Public Client** như SPA/native app không giữ được credential cố định an toàn; thường dùng **Authorization Code + PKCE** để bảo vệ việc đổi code. **PKCE không biến một public Client thành confidential Client.**

## 2. Client identifier xuất hiện ở những điểm nào?

Trong một lần cấp opaque access token, cùng một `client_id` có thể xuất hiện ở nhiều ngữ cảnh, nhưng **mỗi chỗ mang vai trò khác nhau**.

| Vị trí | Dữ liệu | Ý nghĩa |
|---|---|---|
| **Đăng ký Client** | AS lưu `client_id` cùng redirect URI, grant type và chính sách. | Xác định cấu hình của một ứng dụng. |
| **Authorization request** | `client_id=orders-web`. | Client nói ứng dụng nào đang yêu cầu ủy quyền; AS kiểm cấu hình/grant. |
| **Token request** | `client_id` qua body hoặc trong xác thực Client, tùy loại Client/method. | AS kiểm code/grant ràng buộc đúng Client, đồng thời xác thực confidential Client khi cần. |
| **Metadata token phía AS** | `client_id` liên kết với token đã cấp. | Cho AS truy vết Client, áp dụng chính sách/thu hồi và phục vụ introspection. |
| **Introspection response** | `"client_id": "orders-web"` nếu AS trả trường này. | RS biết token được AS liên kết với OAuth Client nào. |
| **Request tới Resource Server** | `Authorization: Bearer <token>`. | RS nhận credential; **không nhận một `client_id` tự khai làm bằng chứng xác thực**. |

Với opaque token, `client_id` **không nằm trong một payload mà RS có thể tự giải mã**. Nếu token mang dạng `opa_...`, RS cần **nguồn đáng tin cậy** để xác minh metadata. Nguồn điển hình là introspection endpoint của AS được cấu hình sẵn.

### Luồng từ đăng ký đến introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant Store as Token Store
    participant RS as Resource Server (orders-api)
    Note over C,AS: Client đã đăng ký với client_id=orders-web
    C->>AS: Authorization Code + PKCE, client_id=orders-web
    AS->>AS: Kiểm grant và ràng buộc Client
    C->>AS: POST /token với code, verifier và xác thực nếu cần
    AS->>Store: Lưu opaque token + metadata client_id=orders-web
    AS-->>C: opaque access_token + token_type + expires_in
    C->>RS: GET /orders, Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + xác thực chính RS
    AS->>Store: Tra cứu token và trạng thái
    Store-->>AS: active, client_id, scope, aud, exp
    AS-->>RS: active=true, client_id=orders-web, scope, aud...
    RS->>RS: Kiểm active, audience, scope, client policy và quyền dữ liệu
    RS-->>C: Trả dữ liệu nếu tất cả điều kiện hợp lệ
```

**Phân biệt hai danh tính trong sơ đồ:** `client_id` trong metadata token là **Client đã được AS gắn với token**. Còn credential mà RS dùng khi gọi `/introspect` là danh tính/quyền của **bên introspect**, **không nhất thiết trùng** với `client_id` của token đang được kiểm tra.

## 3. `client_id` trong introspection response theo RFC 7662

Theo **RFC 7662, mục 2.2**, `client_id` là **trường tùy chọn**, mô tả **OAuth 2.0 client identifier của Client đã yêu cầu token**. Nó thường có dạng chuỗi JSON.

Một request introspection minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_RANDOM_TOKEN_EXAMPLE&token_type_hint=access_token
```

`token` là tham số bắt buộc; `token_type_hint` chỉ là gợi ý tối ưu tra cứu. `Authorization: Basic ...` minh họa RS xác thực với AS theo cơ chế được cấu hình; hệ thống khác có thể dùng mTLS, private-key JWT hoặc cách phù hợp khác. Giao tiếp phải qua HTTPS, xác minh endpoint/chứng chỉ và bảo vệ token trong request.

AS có thể trả một phản hồi hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Đây là ví dụ metadata introspection. Các trường ngoài `active` là **tùy chọn theo RFC 7662**, dù hệ thống có thể quy định chúng bắt buộc trong **hợp đồng AS–RS**. `exp` là thời điểm Unix epoch tính bằng giây; các số liệu được chọn minh họa, không đại diện cho một token đang có hiệu lực vào lúc người đọc thực hành.

### Khi token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

AS không nhất thiết công bố `client_id` của token hết hạn, bị thu hồi hoặc không được phép tiết lộ. **HTTP 200 chỉ nói AS đã xử lý yêu cầu introspection**, không khẳng định token đang hợp lệ. RS phải từ chối token khi `active` là Boolean `false`, bất kể từng biết `client_id` trước đó.

### Khi phản hồi không có `client_id`

Ví dụ:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

Đây **có thể là phản hồi đúng chuẩn RFC 7662** vì `client_id` không phải trường bắt buộc. Nhưng nếu API có chính sách **chỉ cho Client đã đăng ký trong allowlist** truy cập, RS **không được điền `client_id = orders-web` theo phỏng đoán**. Thiếu metadata cần thiết cho chính sách phải dẫn đến không cấp quyền và điều tra hợp đồng AS–RS.

Không trộn lẫn hai tình huống:

- **`active: false`**: AS xác định token không hoạt động hoặc không công bố nó là hoạt động cho bên hỏi.
- **`active: true`, thiếu `client_id`**: token có thể hoạt động nhưng **thiếu thông tin Client cho một chính sách cụ thể**; quyết định của RS phụ thuộc hợp đồng, không được mặc định cấp quyền.

## 4. Phân biệt Client identifier với chủ thể, audience và issuer

Các metadata dưới đây liên quan nhau nhưng **không thay thế nhau**:

| Trường/khái niệm | Trả lời câu hỏi nào? | Ví dụ |
|---|---|---|
| **`client_id`** | **OAuth Client nào** yêu cầu/được gắn với token? | `orders-web`. |
| **`sub` (subject)** | Token liên quan đến **chủ thể nào** nếu có? | `employee-123`; không luôn là người dùng. |
| **`scope`** | Token được cấp **phạm vi thao tác nào**? | `orders:read`. |
| **`aud` (audience)** | Token được cấp **cho Resource Server nào**? | `orders-api`. |
| **`iss` (issuer)** | **AS nào** phát hành hoặc đại diện cho token? | `https://auth.example.test`. |
| **`active`** | AS có công nhận token đang hoạt động không? | `true` hoặc `false`. |
| **`exp`** | Token hết hạn tại thời điểm nào? | Unix epoch giây. |
| **`jti` nếu có** | Định danh **token cụ thể** theo AS/profile. | `token-reference-729`. |

### `client_id` không phải `sub`

Một nhân viên dùng `orders-web` để đọc đơn hàng. AS có thể ghi:

```json
{
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read"
}
```

Ở đây `orders-web` là **ứng dụng** và `employee-123` là **chủ thể**. Nếu hai nhân viên dùng cùng web app, token của họ có thể cùng `client_id` nhưng khác `sub`. Không dùng `client_id` để quyết định nhân viên có được xem đơn hàng của người khác hay không.

Với grant **`client_credentials`**, token có thể đại diện cho một **dịch vụ** không có người dùng tương tác. Introspection có thể trả `client_id` của dịch vụ và có hoặc không có `sub` tùy hợp đồng/profile. **Không giả định `sub = client_id` trong mọi hệ thống**; nếu API cần principal dịch vụ, phải định nghĩa cách suy ra principal đáng tin cậy theo hợp đồng với AS.

### `client_id` không phải `aud`

Token do `orders-web` yêu cầu có thể dành cho `orders-api`, **không phải** cho chính `orders-web`. `client_id` giúp biết ứng dụng xin token; `aud` giúp hạn chế nơi token được chấp nhận.

Ví dụ token có `client_id=orders-web` và `aud=["payments-api"]`. RS `orders-api` **không được chấp nhận** chỉ vì nó biết `orders-web` là một ứng dụng nội bộ. Kiểm audience phải độc lập.

### `client_id` không phải định danh toàn cục

RFC 6749 yêu cầu `client_id` duy nhất **trong phạm vi một AS**; cùng chuỗi `orders-web` có thể tồn tại ở hai issuer khác nhau. Trong hệ thống nhiều AS hoặc nhiều tenant, cần xác định đúng:

```text
trust_identity = (trusted_issuer, tenant_context, client_id)

# "orders-web" ở issuer A không tự bằng "orders-web" ở issuer B.
# Tùy hệ thống, tenant còn có thể nằm trong hoặc ngoài ranh giới issuer.
```

Không tạo allowlist chỉ dựa trên một chuỗi `client_id` nếu có nhiều issuer hoặc miền đăng ký; cần ràng buộc issuer/tenant và endpoint introspection tương ứng.

## 5. `client_id` trong Authorization Code, Client Credentials và Refresh Token

### Authorization Code + PKCE: định danh Client được ràng buộc với code

Khi bắt đầu authorization request, Client có `client_id` và redirect URI được đăng ký. AS xác minh Client/grant, liên kết authorization code với giao dịch. Khi đổi code tại token endpoint, AS phải xác minh code **đúng Client**, chưa bị dùng, chưa hết hạn, phù hợp redirect URI/PKCE và client authentication khi cần.

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

`client_id` là thông tin cần cho AS tìm cấu hình Client, **không phải mật khẩu**. Client không được tự thay `client_id` khi đổi code để nhận token dưới danh tính ứng dụng khác. PKCE bảo vệ việc đổi code nhưng **không chứng minh rằng một bearer access token đang được gửi bởi Client ban đầu**.

### Client Credentials: Client đồng thời là bên được cấp quyền dịch vụ

Một service backend xin token bằng danh tính chính nó:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

AS xác thực confidential Client, kiểm grant type và scope được phép rồi cấp token với metadata `client_id=reconciliation-service` nếu đó là dịch vụ gọi. RS có thể kiểm policy riêng cho Client này **cùng với** scope, audience và trạng thái token. Không suy ra người dùng `employee-123` trong trường hợp không có giao dịch người dùng.

### Refresh Token: giữ liên kết với Client/grant

Nếu AS cấp refresh token, nó thường được **ràng buộc với Client/grant** và có chính sách bảo vệ/rotation. Khi Client xin access token mới, AS kiểm ràng buộc và chính sách trước khi phát hành. Client khác không được dùng refresh token chỉ bằng cách khai báo `client_id` của Client hợp lệ.

Refresh token là **credential gửi tới AS**, không phải access token dành cho RS. Dữ liệu `client_id` của access token mới phải đến từ quyết định cấp token của AS, không từ một tham số không đáng tin do bên gọi API tự điền.

## 6. Resource Server sử dụng `client_id` để kiểm soát truy cập

Một RS có thể có chính sách cho phép một số OAuth Client nhất định dùng chức năng nhạy cảm. Ví dụ:

| Hành động | Điều kiện kiểm tra ví dụ |
|---|---|
| `GET /orders` | Token active, audience `orders-api`, scope `orders:read`, quyền dữ liệu hợp lệ. |
| `POST /orders/{id}/export` | Các điều kiện trên và scope `orders:export`; có thể yêu cầu Client thuộc allowlist export. |
| `POST /internal/reconcile` | Token active, audience riêng, scope `reconcile:run`, Client thuộc nhóm service đã đăng ký. |

**Allowlist `client_id` là một lớp giới hạn quyền bổ sung, không phải xác thực riêng cho request.** Nếu bearer token của Client trong allowlist bị đánh cắp, kẻ tấn công có thể gửi cùng chuỗi token và nhận cùng metadata `client_id` từ AS. Vì vậy, muốn bảo đảm người gửi thật sự sở hữu credential/khóa đã gắn với Client, cần token **ràng buộc người gửi**, chẳng hạn mTLS hoặc DPoP, và RS phải xác minh bằng chứng tương ứng.

### Quy trình quyết định an toàn

```text
function authorize_sensitive_request(request):
    token = extract_single_bearer_token(request)
    if token missing_or_malformed:
        return 401

    result = trusted_introspection_or_valid_permitted_cache(token)
    if result unavailable_or_invalid_protocol:
        return 503                 # Không đoán token đang active

    if result.active is not boolean_true:
        return 401
    if not matches_expected_issuer_and_tenant(result):
        return 401
    if not matches_expected_audience(result.aud, "orders-api"):
        return 401
    if token_expired_or_not_yet_valid(result):
        return 401
    if not has_exact_scope(result.scope, "orders:export"):
        return 403

    # Chính sách export yêu cầu biết ứng dụng đã nhận token.
    if not is_valid_string_client_id(result.client_id):
        return 403                 # Không có bằng chứng Client được cấp
    if not allowed_client_for_issuer_and_tenant(
        result.client_id, result.issuer_context, result.tenant_context
    ):
        return 403

    if not validate_sender_binding_if_required(request, result):
        return 401
    if not subject_can_export_requested_order(result, request.order_id):
        return 403

    return export_order()
```

Mã giả trình bày **nguyên tắc phân quyền**, không phải middleware production. `result.issuer_context` có thể đến từ endpoint introspection đã cấu hình và quan hệ tin cậy, **không nhất thiết là trường `iss`** trong phản hồi. Nếu policy không cần Client allowlist, RS không cần `client_id` cho quyết định đó; nhưng nếu policy **đã yêu cầu**, không được bỏ qua vì field bị thiếu.

### TypeScript: kiểm `client_id` theo whitelist có ràng buộc issuer

```typescript
type Introspection = {
  active?: unknown;
  client_id?: unknown;
  scope?: unknown;
  aud?: unknown;
  exp?: unknown;
};

const exportClients = new Map<string, ReadonlySet<string>>([
  ["https://auth.example.test", new Set(["orders-web", "orders-admin-bff"])]
]);

function isAllowedClient(
  introspection: Introspection,
  trustedIssuer: string
): boolean {
  if (introspection.active !== true) return false;
  if (typeof introspection.client_id !== "string") return false;
  if (introspection.client_id.length === 0) return false;

  const clients = exportClients.get(trustedIssuer);
  return clients !== undefined && clients.has(introspection.client_id);
}

// Đầu vào trustedIssuer phải do cấu hình RS gắn với AS,
// không được nhận trực tiếp từ query/header do Client gửi.
```

**Hàm trên chỉ minh họa kiểm Client allowlist.** Không sử dụng nó một mình để cấp quyền: bắt buộc kết hợp với xác minh kênh introspection, `aud`, `scope`, `exp` và quyền nghiệp vụ. Trong hệ thống nhiều tenant, khóa allowlist phải thêm ngữ cảnh tenant đáng tin.

## 7. Không xem `client_id` là bằng chứng Client đang gọi API

### Bearer token có thể bị lấy cắp

Ví dụ:

1. AS phát hành opaque access token cho `orders-web`, metadata có `client_id=orders-web`.
2. Token bị lộ qua log hoặc máy người dùng bị xâm nhập.
3. Kẻ tấn công gửi **chính token ấy** tới `orders-api`.
4. RS introspect và nhận `client_id=orders-web` cùng `active: true` nếu token còn hiệu lực.

Tại bước 4, **metadata vẫn đúng**: AS thực sự đã phát hành token gắn với `orders-web`. Nhưng RS **không có bằng chứng** rằng HTTP request đến từ Client ban đầu. Vì vậy, `client_id` không thể thay thế xác thực kênh hoặc cơ chế chống replay.

Các lớp bảo vệ bổ sung tùy mô hình rủi ro:

- **Giữ token bí mật**, không ghi token vào log/URL, dùng TLS và bảo vệ kho lưu token.
- **Giới hạn scope, audience và TTL** để giảm phạm vi, thời gian lạm dụng nếu lộ.
- **Thu hồi token/grant** khi phát hiện sự cố; chú ý độ trễ do RS cache introspection.
- **Sender-constrained access token**, ví dụ mTLS/DPoP khi hệ thống hỗ trợ, với bước xác minh chứng minh khóa/người gửi tại RS.

### Client authentication ở token endpoint khác với xác minh người gọi API

AS có thể xác thực confidential Client khi phát hành token; điều này chứng minh Client **tại thời điểm cấp token** theo cơ chế đã dùng. Nó không tự chứng minh **mỗi request Bearer** tới RS sau đó được gửi từ cùng Client. Trường `client_id` trong introspection là metadata của lần cấp, không phải chữ ký của request API.

### Mạo danh Client bằng tham số HTTP

Một request độc hại có thể tự gửi:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_ATTACKER_TOKEN
X-Client-Id: orders-web
```

RS không được tin `X-Client-Id` như nguồn cấp quyền; đây chỉ là dữ liệu do bên gọi kiểm soát. Nếu kiến trúc API gateway sử dụng header nội bộ đã được ký/xác thực, phải thiết kế **ranh giới tin cậy, chống spoofing và loại bỏ header do bên ngoài đưa vào**. Trong luồng OAuth có introspection, nguồn Client metadata tin cậy là AS và hợp đồng xác minh token.

## 8. Thay đổi đăng ký, thu hồi và vòng đời của Client

`client_id` không chỉ xuất hiện lúc cấp token. Nó còn liên quan tới quản trị Client sau này:

| Sự kiện | Tác động cần đánh giá |
|---|---|
| **Đăng ký Client mới** | Tạo định danh duy nhất trong AS, grant, redirect URI, phạm vi và phương thức xác thực cho Client. |
| **Xoay client secret/khóa** | Ảnh hưởng khả năng Client xác thực khi xin token mới; **không mặc định thu hồi token đã cấp**. |
| **Vô hiệu hóa Client** | AS cần xác định có chặn grant mới, thu hồi token hiện tại hoặc khiến introspection đánh giá lại trạng thái hay không. |
| **Thu hẹp scope/đổi quyền Client** | Có thể chỉ ảnh hưởng token mới hoặc yêu cầu thu hồi token cũ theo chính sách. |
| **Đổi tên hiển thị Client** | Không nên làm thay đổi principal/`client_id` một cách bất ngờ. |
| **Xóa đăng ký Client** | Cần chính sách xử lý grant, refresh token và access token đang còn hạn. |
| **Chuyển Client sang issuer/tenant mới** | Không coi `client_id` cũ là định danh được tin cậy toàn cục nếu không có quy trình di chuyển rõ ràng. |

**Vô hiệu hóa Client không nhất thiết khiến mọi access token đã cấp lập tức `active: false`.** AS phải có chính sách rõ về thu hồi token theo Client/grant và cách RS nhận trạng thái mới; nếu introspection được cache, hiệu lực thu hồi ở RS có thể chậm hơn.

### Hết hạn, thu hồi và metadata Client

Nếu AS trả:

```json
{
  "active": false
}
```

RS không được suy diễn Client nào yêu cầu token, kể cả nếu nó từng có bản ghi cache cũ. Kết luận `active: false` yêu cầu từ chối. Nếu RS dùng cache `active: true` có `client_id`, cache chỉ được dùng khi AS cho phép, trong TTL và thời hạn token; **không tái sử dụng metadata cũ sau khi hết hiệu lực**.

### Cache introspection phải có ngữ cảnh

Khi RS cache introspection, key cần phân biệt token và **nguồn tin cậy/tenant/RS**. Dùng HMAC/digest làm khóa có thể tránh phát tán raw bearer token vào telemetry. Cần tôn trọng `Cache-Control: no-store` từ AS và giới hạn TTL theo chính sách cùng `exp` nếu có; **không cache vô hạn khi thiếu `exp`**.

Nếu `client_id` được dùng trong allowlist nhạy cảm, việc thay đổi allowlist cũng cần xem xét **cache quyết định phân quyền**: cache metadata token và cache quyết định allowlist là hai lớp riêng. Một Client vừa bị đưa khỏi allowlist không nên được cấp quyền chỉ vì kết quả cho phép cũ được lưu quá thời gian chính sách cho phép.

## 9. Những lỗi thiết kế và xử lý thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi `client_id` là mật khẩu. | Ai biết tên Client cũng có thể mạo danh khi AS chỉ kiểm chuỗi. | Xác thực confidential Client đúng phương thức; dùng PKCE và grant checks cho public Client. |
| Dùng `client_id` để xác định người dùng. | Quyền của nhiều người dùng chung Client bị trộn. | Dùng `sub`/principal đáng tin và kiểm quyền trên dữ liệu. |
| Tin `client_id` từ header/request do Client tự cung cấp. | Client tùy ý nâng quyền. | Dùng metadata AS đã xác minh; bảo vệ header nội bộ nếu có gateway. |
| Chấp nhận token vì `client_id` nằm trong allowlist mà bỏ qua `aud`. | Token dành cho API khác bị sử dụng chéo. | Kiểm audience độc lập. |
| Coi `client_id` trong introspection chứng minh người đang giữ bearer token. | Token bị đánh cắp vẫn được chấp nhận như Client thật. | Bảo vệ token; dùng sender-constraining nếu cần chứng minh người gửi. |
| Chỉ kiểm `client_id` mà không kiểm `active`. | Chấp nhận token hết hạn, bị thu hồi hoặc không tồn tại. | Bắt buộc kiểm `active` từ AS. |
| Lấy `client_id` làm khóa phân biệt giữa nhiều AS. | Trộn danh tính đăng ký của issuer khác nhau. | Gắn issuer/tenant đáng tin với Client ID. |
| Mặc định `client_id=orders-web` khi introspection thiếu trường. | Vượt kiểm tra Client policy khi metadata không đầy đủ. | Fail closed nếu hợp đồng yêu cầu field. |
| Xoay secret rồi mặc định token cũ đã bị thu hồi. | Hiểu sai trạng thái và mở cửa sổ rủi ro. | Có chính sách thu hồi token/grant độc lập. |
| Ghi raw bearer token vào log để truy dấu theo Client. | Rò rỉ credential có thể dùng gọi API. | Ghi ID nội bộ, audit có phân quyền hoặc HMAC trace được bảo vệ. |

## 10. Kiểm thử hợp đồng AS–RS liên quan `client_id`

Giả sử `orders-api` có chức năng `POST /orders/{id}/export`. Chính sách yêu cầu:

- Introspection đến từ AS `https://auth.example.test` được tin.
- Token `active: true`, audience là `orders-api`, có scope `orders:export` và còn thời hạn.
- `client_id` thuộc allowlist `orders-web` hoặc `orders-admin-bff`.
- Chủ thể được phép xuất chính đơn hàng được yêu cầu.

Các tình huống kiểm thử cần có:

| Tình huống | Kết quả đúng |
|---|---|
| `active=true`, `client_id=orders-web`, đúng aud/scope và quyền dữ liệu. | Cho phép. |
| `active=true`, `client_id=other-app`, đúng aud/scope. | Từ chối theo policy Client. |
| `active=true`, thiếu `client_id`. | Không cấp quyền cho endpoint yêu cầu allowlist Client; cảnh báo hợp đồng nếu cần. |
| `active=true`, `client_id` là array/số thay vì string. | Từ chối theo kiểm schema/hợp đồng, không ép kiểu. |
| `active=true`, `client_id=orders-web`, `aud=payments-api`. | Từ chối do sai audience. |
| `active=true`, `client_id=orders-web`, thiếu `orders:export`. | Từ chối do thiếu scope. |
| `active=true`, đủ mọi metadata nhưng chủ thể không có quyền xuất đơn hàng. | Từ chối theo phân quyền nghiệp vụ. |
| `active=false`, `client_id=orders-web` nếu AS vẫn gửi field đó. | Từ chối vì token inactive. |
| AS timeout, RS chỉ còn cache hết TTL. | Fail closed, không suy từ Client ID cũ. |
| Token cấp bởi issuer B có cùng `client_id=orders-web` với issuer A. | Không trộn danh tính; chỉ tin issuer/tenant được phép. |
| Kẻ tấn công gửi `X-Client-Id: orders-web` với token của Client khác. | Bỏ qua header tự khai; không vượt Client policy. |
| Token của `orders-web` bị đánh cắp nhưng vẫn active. | `client_id` vẫn là orders-web; phải có bảo vệ bearer/sender-constraining nếu yêu cầu chống replay. |

### Tình huống thực hành: chính sách Client bị bỏ sót

**Bối cảnh:** Một API nội bộ chỉ muốn các ứng dụng doanh nghiệp được phép xuất dữ liệu. Middleware đọc `client_id` từ introspection nhưng so sánh:

```text
if introspection.client_id == "orders-web":
    allow_export()
```

**Vấn đề:** Logic này bỏ qua `active`, audience, scope, trạng thái hết hạn và quyền trên dữ liệu; ngay cả bearer token đã bị lộ hoặc sai đích cũng có thể được chấp nhận.

**Thiết kế đúng:** coi `client_id` là **một điều kiện bổ sung**, không phải điều kiện duy nhất. Middleware kiểm:

```text
trusted_introspection_result
AND active == true
AND issuer/tenant được phép
AND audience == orders-api
AND scope contains_exactly_required_rights
AND token còn thời hạn / đáp ứng sender binding nếu có
AND client_id thuộc allowlist của issuer/tenant
AND quyền trên đơn hàng được chấp nhận
```

Các phép kiểm cần dựa trên **metadata có thẩm quyền**, không dùng payload tự khai hay cho phép khi thiếu dữ liệu bắt buộc.

## 11. Checklist triển khai và câu hỏi tự kiểm tra

Trước khi dùng `client_id` trong hệ thống opaque token, hãy xác minh:

1. **AS cấp định danh Client duy nhất trong phạm vi của mình** và giữ đăng ký Client/chính sách grant được quản lý rõ ràng.
2. **Không coi `client_id` là bí mật hoặc bằng chứng xác thực độc lập**; chọn cơ chế xác thực Client đúng theo public/confidential.
3. **Introspection endpoint được bảo vệ** bằng HTTPS và quyền của RS, phản hồi chỉ chứa metadata cần thiết cho bên hỏi.
4. **RS parse `client_id` như dữ liệu tùy chọn**: nếu policy của endpoint yêu cầu Client allowlist, thiếu/sai kiểu phải từ chối.
5. **Không đồng nhất Client với subject, issuer hoặc audience**; kiểm các trường theo hợp đồng và đúng trust boundary.
6. **Trong hệ thống nhiều AS/tenant**, allowlist phải gắn với issuer/tenant đáng tin, không dùng Client ID như mã toàn cục.
7. **`active`, scope, audience, thời hạn và quyền nghiệp vụ** vẫn được kiểm đầy đủ, dù Client ID thuộc danh sách tin cậy.
8. **Kiểm soát TTL cache, thu hồi token và thay đổi Client policy**; không cho metadata cũ tiếp tục cấp quyền sau hạn cho phép.

**Câu hỏi 1 — `client_id` có phải secret không?**  
Không. RFC 6749 nêu `client_id` không phải bí mật và không được dùng riêng để xác thực Client.

**Câu hỏi 2 — Một Client có `client_id=orders-web`, vậy tất cả token của Client có cùng `sub` không?**  
Không. Nhiều người dùng có thể dùng một Client, trong khi `sub` có thể khác nhau. Một số grant không có người dùng.

**Câu hỏi 3 — Introspection `active: true` nhưng thiếu `client_id` có vi phạm RFC 7662 không?**  
Không mặc nhiên. `client_id` là tùy chọn trong phản hồi chuẩn. Nhưng API cần allowlist Client phải từ chối nếu không có thông tin đáng tin để kiểm policy.

**Câu hỏi 4 — Token có `client_id=orders-web` có thể dùng tại `payments-api` không?**  
Chỉ khi token thực sự được cấp cho API đó theo audience và đủ quyền tương ứng. Client ID **không** quyết định audience.

**Câu hỏi 5 — `client_id` từ introspection có chứng minh request hiện tại do đúng Client ban đầu gửi không?**  
Không. Với bearer token bị lộ, kẻ khác có thể trình token và AS vẫn trả cùng Client ID. Muốn bảo vệ người gửi phải thiết kế thêm sender-constrained token.

## 12. Ghi nhớ

- **`client_id` định danh OAuth Client** được AS đăng ký, **không phải mật khẩu** và **không phải chủ thể người dùng**.
- Trong **introspection response RFC 7662**, `client_id` là **metadata tùy chọn**, cho biết Client gắn với token; nguồn tin cậy là AS chứ không phải header do Client tự khai.
- Với opaque token, RS không giải mã Client ID từ chuỗi, mà **xác minh token qua AS** hoặc nguồn trạng thái có thẩm quyền tương đương.
- **Client ID khác subject, audience, issuer và scope**. Phân quyền phải phối hợp các trường: `active`, `aud`, `scope`, hạn sử dụng và quyền nghiệp vụ.
- **Allowlist Client ID không chống được đánh cắp bearer token**; bảo vệ token, giới hạn TTL và dùng mTLS/DPoP khi cần ràng buộc người gửi.
- **Đa AS/tenant cần ràng buộc issuer/tenant**; một chuỗi `client_id` không tự có ý nghĩa duy nhất trên toàn hệ thống.
- Thiếu `client_id` có thể hợp lệ về mặt RFC, nhưng **không thể cấp quyền theo chính sách đòi trường này**. Lỗi xác minh và cache quá hạn cũng không được biến thành quyết định cho phép.

### Tài liệu tiêu chuẩn

- [RFC 6749 `2.2 — Client Identifier](https://www.rfc-editor.org/rfc/rfc6749#section-2.2)
- [RFC 6749 `2.3 — Client Authentication](https://www.rfc-editor.org/rfc/rfc6749#section-2.3)
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
