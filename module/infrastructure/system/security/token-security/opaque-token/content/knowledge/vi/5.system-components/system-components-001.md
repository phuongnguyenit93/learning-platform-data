# Client application trong hệ thống opaque access token

**Chương:** Thành phần hệ thống  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **Client application (OAuth Client)** là ứng dụng yêu cầu quyền truy cập và sử dụng access token để gọi một tài nguyên được bảo vệ. Client có thể là website có backend, ứng dụng JavaScript chạy trong trình duyệt, ứng dụng di động hoặc một dịch vụ backend. Client không nhất thiết là người dùng cuối và cũng **không phải** Authorization Server (AS) hay Resource Server (RS).

Khi AS phát hành **opaque access token**, Client nhận một chuỗi bí mật nhưng **không đọc được thông tin quyền từ nội dung chuỗi**. Nhiệm vụ của Client là xin đúng quyền, bảo vệ token và gửi nó tới đúng API. Resource Server chịu trách nhiệm xác minh hiệu lực token, thường bằng **OAuth 2.0 Token Introspection (RFC 7662)**, rồi quyết định có cấp quyền truy cập tài nguyên hay không.

Bài này tập trung vào thiết kế Client an toàn trong toàn bộ vòng đời sử dụng opaque token: đăng ký client, chọn grant, nhận token, lưu giữ, gọi API, làm mới, xử lý lỗi và giới hạn thiệt hại khi token bị lộ.

## 1. Vị trí và trách nhiệm của Client application

Hãy xét ứng dụng quản lý đơn hàng `orders-web`. Nhân viên đăng nhập qua Authorization Server, ứng dụng xin quyền `orders:read` rồi gọi `orders-api`. Các bên tham gia có trách nhiệm khác nhau:

| Thành phần | Ví dụ | Vai trò chính |
|---|---|---|
| **Resource Owner** | Nhân viên | Người dùng hoặc chủ thể nắm quyền đối với tài nguyên; có thể xác thực và phê duyệt yêu cầu truy cập. |
| **Client application** | `orders-web` | Yêu cầu token theo grant được phép, bảo quản credential và dùng access token để gọi API. |
| **Authorization Server** | `auth.example.test` | Xác thực, kiểm tra grant và chính sách, phát hành token, quản lý hiệu lực và endpoint introspection. |
| **Resource Server** | `orders-api` | Bảo vệ tài nguyên; xác minh token, audience, scope và kiểm tra quyền nghiệp vụ. |

Client **không tự quyết định rằng token đang hoạt động** chỉ vì ứng dụng lưu được token. Client cũng không được cấp thêm scope bằng cách thay đổi request HTTP gửi tới API. Thông tin ủy quyền có thẩm quyền nằm ở AS và được RS kiểm tra khi xử lý yêu cầu.

### Hợp đồng tối thiểu của Client

1. **Định danh đúng AS** và dùng endpoint đã được cấu hình hoặc khám phá qua metadata đáng tin cậy.
2. **Chọn grant phù hợp** với tính chất ứng dụng và việc có người dùng tham gia hay không.
3. **Yêu cầu quyền tối thiểu** theo scope và tài nguyên đích, sau đó tôn trọng quyền AS thực tế cấp.
4. **Giữ bí mật token** theo khả năng bảo vệ của môi trường chạy.
5. **Gửi token đúng API** qua kênh bảo vệ; không phát tán token qua URL, log hoặc bên thứ ba.
6. **Quản lý hạn dùng và lỗi**; yêu cầu token mới khi cần, không dùng lại credential đã hết hiệu lực.

## 2. Phân loại Client: public và confidential

OAuth 2.0 phân biệt Client theo khả năng giữ bí mật **thông tin xác thực của chính Client**.

| Loại/triển khai | Có thể giữ client credential an toàn? | Luồng thường phù hợp | Lưu ý |
|---|---|---|---|
| **Web application có backend** | Có, nếu secret/khóa chỉ tồn tại và được bảo vệ ở server. | Authorization Code + PKCE; xác thực Client tại token endpoint. | Backend có thể giữ token và dùng session cookie cho trình duyệt. |
| **SPA chạy hoàn toàn ở trình duyệt** | Không. Mã JavaScript và cấu hình phân phối cho người dùng có thể bị đọc. | Authorization Code + PKCE dành cho public client. | XSS có thể lấy hoặc sử dụng token trong ngữ cảnh ứng dụng; không nhúng client secret. |
| **Native/mobile application** | Không thể coi secret nhúng trong gói ứng dụng là bí mật. | Authorization Code + PKCE qua trình duyệt hệ thống theo hướng dẫn native apps. | Cần redirect an toàn, secure storage và bảo vệ phiên trên thiết bị. |
| **Backend service-to-service** | Thường có, nếu quản lý secret hoặc khóa đúng cách. | Client Credentials nếu không có người dùng, hoặc grant khác được cho phép. | Token có thể đại diện cho Client, không nhất thiết có `sub` là người dùng. |

**`client_id` là định danh công khai, không phải mật khẩu.** Confidential client cần cơ chế xác thực được AS cho phép, như client secret hoặc private-key JWT; khóa/secret phải được lưu trong môi trường có thể bảo vệ. Public client không thể tăng mức bảo mật chỉ bằng cách hard-code một `client_secret`.

Một ứng dụng có cả frontend và backend cần xác định **thành phần nào là OAuth Client thực sự**, nơi nào xử lý callback và nơi nào giữ token. Ví dụ mô hình Backend for Frontend (BFF) giữ token ở backend, còn trình duyệt chỉ giữ session cookie; điều này khác với SPA gọi token endpoint và Resource Server trực tiếp.

## 3. Client được đăng ký và giới hạn quyền như thế nào?

Trước khi nhận token, Client thường được đăng ký với AS. Thông tin cấu hình có thể bao gồm:

- **`client_id`** và phương thức xác thực client (nếu confidential).
- **`redirect_uri` được đăng ký** để nhận phản hồi Authorization Code, theo chính sách so khớp chính xác của AS.
- **Grant/response type được phép**, chẳng hạn `authorization_code` hoặc `client_credentials`.
- **Scope và tài nguyên có thể yêu cầu**; Client không đương nhiên được quyền với mọi API trong hệ thống.
- **Issuer và endpoint đáng tin cậy**: authorization endpoint, token endpoint, cùng metadata liên quan.
- **Chính sách token**: thời hạn, điều kiện cấp refresh token, PKCE, sender-constraining, giới hạn phiên.

Client phải xác minh cấu hình AS thay vì lấy token endpoint hoặc redirect đích tùy ý từ tham số người dùng. Với Client tương tác cùng lúc với nhiều AS, cần liên kết giao dịch cấp quyền với issuer cụ thể để chống nhầm lẫn máy chủ ủy quyền (**AS mix-up**).

### Scope khác audience

- **`scope`** mô tả phạm vi quyền được cấp, chẳng hạn `orders:read` hoặc `orders:write`.
- **`audience`** xác định token dành cho Resource Server nào. Token có scope `orders:read` nhưng dành cho `reports-api` không được sử dụng tại `orders-api`.

Client có thể yêu cầu tài nguyên đích bằng `resource` nếu AS hỗ trợ **RFC 8707 Resource Indicators**, ví dụ `resource=https://orders.example.test`. Không mặc định rằng tham số tự đặt tên `audience` được tất cả Authorization Server hỗ trợ.

**Scope Client yêu cầu không nhất thiết bằng scope AS cấp.** Client cần đọc trường `scope` trong phản hồi token khi được trả về, vận hành theo quyền được cấp và xử lý trường hợp không đủ quyền.

## 4. Luồng điển hình: Client lấy opaque token bằng Authorization Code + PKCE

Đối với ứng dụng có người dùng và redirect, **Authorization Code + PKCE (S256)** là luồng phổ biến. Ví dụ dưới đây dùng web backend giữ token ở phía server.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client backend (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    U->>B: Mở chức năng đơn hàng
    B->>C: Yêu cầu bắt đầu đăng nhập/cấp quyền
    C->>C: Tạo state, code_verifier, code_challenge S256
    C-->>B: Redirect tới authorization endpoint
    B->>AS: /authorize với state và code_challenge
    AS->>U: Xác thực và yêu cầu chấp thuận nếu cần
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Gọi callback
    C->>C: Kiểm state và issuer/giao dịch
    C->>AS: POST /token: code + code_verifier + xác thực client
    AS-->>C: opaque access_token + token_type + expires_in
    C->>RS: GET /orders với Authorization: Bearer token
    RS->>AS: POST /introspect (xác thực RS)
    AS-->>RS: active, scope, aud, exp...
    RS->>RS: Kiểm token và quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
    C-->>B: Hiển thị dữ liệu theo session ứng dụng
```

**Bước 1 — Client tạo giao dịch cấp quyền.** Client sinh `state` ngẫu nhiên, liên kết với phiên và lưu giá trị để kiểm tra callback. Client tạo `code_verifier` mới rồi tính `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))` với phương thức `S256`. `state` và PKCE bổ trợ nhau: `state` giúp gắn phản hồi với giao dịch; PKCE ràng buộc code với Client khởi tạo yêu cầu.

**Bước 2 — Điều hướng tới Authorization Server.** Browser được redirect đến authorization endpoint qua HTTPS. Yêu cầu chứa `response_type=code`, `client_id`, callback hợp lệ, scope, `state` và PKCE challenge. AS xử lý xác thực người dùng, chính sách và chấp thuận khi cần.

**Bước 3 — Nhận và kiểm tra callback.** AS redirect về Client với `code` và `state`. Client phải xác minh `state`, tính đúng đắn của giao dịch/issuer và xử lý code một lần. Nếu sai `state` hoặc callback bất thường, Client dừng trước khi đổi code.

**Bước 4 — Đổi code lấy token.** Backend gửi code cùng `code_verifier` tới token endpoint qua HTTPS và xác thực Client theo đăng ký. AS kiểm code chưa hết hạn/chưa sử dụng, đúng Client, redirect URI, PKCE và chính sách rồi phát hành token.

**Bước 5 — Dùng token tại API.** Backend gửi opaque access token tới đúng RS trong header `Authorization`. RS introspect token và kiểm quyền; Client không cần biết cấu trúc lưu trữ token bên trong AS.

### Ví dụ HTTP ở phía Client

Yêu cầu authorization được trình bày để dễ đọc; các giá trị `STATE_EXAMPLE` và `CHALLENGE_EXAMPLE` là placeholder:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=STATE_EXAMPLE&code_challenge=CHALLENGE_EXAMPLE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Sau callback hợp lệ, backend đổi code:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

Ví dụ phản hồi từ AS:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_B8k2nX7qR9m1_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in=600` cho biết thời hạn tính bằng giây theo phản hồi, không phải thời điểm Unix epoch. Token là opaque nên Client **không thể tự lấy `sub`, `aud`, `exp` bằng cách giải mã token**. Client sử dụng metadata phản hồi để quản lý vòng đời; RS xác minh hiệu lực thông qua cơ chế của AS.

**PKCE không làm bearer token trở nên không thể bị đánh cắp.** Nó chủ yếu bảo vệ việc đổi authorization code. Việc bảo vệ access token sau khi phát hành vẫn cần TLS, lưu giữ phù hợp và đôi khi cơ chế token ràng buộc người gửi như mTLS hoặc DPoP.

## 5. Client dùng opaque token để gọi API

Ví dụ Client đã nhận token và gửi:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_B8k2nX7qR9m1_example
```

**Bearer** có nghĩa bên sở hữu token có thể trình token để yêu cầu truy cập trong giới hạn hiệu lực và chính sách. Vì vậy, Client phải tránh tiết lộ chuỗi qua URL query, local log, cookie chứa token thô không cần thiết hoặc bên phân tích thứ ba.

RS thường gửi token tới introspection endpoint của AS để kiểm tra trạng thái. Ví dụ RS được phép introspect nhận:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Đây là **phản hồi giữa RS và AS**, không phải dữ liệu Client tự đọc từ opaque token. Các trường ngoài `active` phụ thuộc hợp đồng introspection; RS phải áp dụng chính sách của API, bao gồm audience, scope, hạn dùng và quyền nghiệp vụ. `active: true` là điều kiện cần nhưng **chưa đủ** để cấp quyền.

### Client có nên gọi introspection trực tiếp không?

Trong mô hình thông thường, **RS** là bên gọi introspection, vì RS cần quyết định có chấp nhận token khi xử lý một request hay không. Introspection endpoint phải được AS xác thực và phân quyền; không cung cấp thành API công khai để mọi trình duyệt tra cứu token.

Client có thể đọc `expires_in` để biết khi nào nên làm mới và đọc `scope` của phản hồi token khi được cung cấp, nhưng **không tự kết luận token vẫn được chấp nhận** chỉ dựa trên bộ đếm TTL. Token có thể bị thu hồi sớm, tài khoản bị khóa hoặc policy thay đổi. Một Client có quyền đặc biệt gọi introspection chỉ là cấu hình riêng đã được AS cho phép, không phải yêu cầu mặc định của OAuth Client.

## 6. Lưu token ở đâu theo kiến trúc Client?

Không có một nơi lưu token an toàn giống nhau cho mọi loại ứng dụng. Cần đánh giá **ai có quyền đọc token** và **ai có thể thay mặt người dùng thực hiện request**.

| Kiến trúc | Cách giữ token thường thấy | Điểm cần bảo vệ |
|---|---|---|
| **Backend web / BFF** | Access token và refresh token (nếu có) lưu ở backend, gắn với session. | Kho token server, quyền truy cập, session fixation, CSRF, XSS và logout. |
| **SPA thuần frontend** | Token trong bộ nhớ ứng dụng khi cần; các hình thức lưu bền khác phải được đánh giá rủi ro. | JavaScript bị XSS có thể lấy hoặc dùng token; `localStorage` không tự bảo vệ khỏi XSS. |
| **Ứng dụng mobile/native** | Kho credential có cơ chế bảo vệ của hệ điều hành khi khả dụng. | Thiết bị bị chiếm quyền, backup, log debug, deeplink/redirect và khóa màn hình. |
| **Backend service-to-service** | Secret/khóa lấy từ kho quản lý bí mật; access token có thể được cache server-side đến gần hạn. | Secret rotation, phân quyền service, log, egress và quản lý hạn token. |

### Với web backend và BFF

Trình duyệt có thể chỉ nhận **session cookie** của ứng dụng, còn backend giữ OAuth token. Cookie nên có `Secure`, `HttpOnly` và `SameSite` theo chính sách phù hợp; phiên cần chống CSRF và có khả năng thu hồi. `HttpOnly` giúp JavaScript không trực tiếp đọc cookie, **nhưng XSS vẫn có thể gửi request thay mặt phiên** nên không thay thế việc phòng chống XSS, CSRF hay kiểm soát quyền.

Khi ứng dụng đăng xuất, xóa session và token lưu phía Client; nếu cần làm mất hiệu lực token trước hạn thì yêu cầu AS thu hồi token theo giao thức/chính sách hỗ trợ. **Xóa local session không tự động thu hồi bearer token ở AS**.

### Với SPA và ứng dụng native

Public client không thể bảo vệ client secret nhúng trong mã phân phối cho người dùng. Sử dụng Authorization Code + PKCE; với native app, ưu tiên trình duyệt hệ thống theo hướng dẫn OAuth Native Apps. Không đưa access token vào URL callback, không sử dụng token trong các liên kết có thể bị ghi lịch sử, và không ghi token vào log.

Trong SPA, giữ token ở bộ nhớ có thể giảm lưu lại sau khi đóng trang nhưng **không chống được XSS đang chạy**. Dùng CSP, mã hóa đầu ra an toàn, kiểm soát thư viện phụ thuộc và giới hạn quyền ứng dụng. Khi rủi ro cao, cân nhắc BFF để giảm mức độ phơi lộ bearer token trước JavaScript của trình duyệt.

## 7. Client quản lý hạn dùng, làm mới và thu hồi

Client nên có một trình quản lý credential tập trung để tránh mỗi màn hình tự đọc/lưu token khác nhau.

### Tính thời điểm cần làm mới

Nếu AS trả `expires_in`, Client ghi nhận thời điểm nhận phản hồi và tính hạn dự kiến bằng **đồng hồ đơn điệu khi có thể** hoặc cơ chế đo thời gian phù hợp với nền tảng. Có thể dành một biên an toàn ngắn để làm mới trước khi token hết hạn, tránh request đang thực thi thì token hết hiệu lực.

Ví dụ token có `expires_in=600` giây; ứng dụng có thể chủ động xin token mới trước hạn khoảng 30 giây nếu chính sách AS và grant cho phép. **Đây là chiến lược phía Client**, không phải gia hạn thời gian token được AS chấp nhận.

### Refresh token không phải luôn được cấp

Trong Authorization Code, AS có thể cấp refresh token tùy loại Client, scope và chính sách. Nếu có, Client gửi refresh token **chỉ tới token endpoint của AS**, không gửi cho Resource Server. Refresh token là credential nhạy cảm, cần được lưu bảo vệ hơn cả access token sống ngắn.

Với public client, phải tuân thủ cơ chế bảo vệ refresh token phù hợp, chẳng hạn **refresh token rotation** hoặc sender-constraining theo profile/chính sách AS. Nếu AS xoay refresh token, Client phải thay token cũ bằng token mới theo cách nhất quán và xử lý khi nhiều request cùng cố refresh.

Một Client nên dùng **single-flight refresh**: các request đồng thời cùng đợi một thao tác làm mới thay vì cùng dùng refresh token cũ. Nếu việc làm mới trả `invalid_grant` vì token đã hết hạn hoặc bị thu hồi, hủy trạng thái token không còn dùng được và chuyển sang luồng cấp quyền phù hợp; không retry vô hạn.

### Access token bị thu hồi trước hạn

Client có thể nghĩ token còn hạn theo `expires_in` nhưng RS vẫn từ chối vì AS đã thu hồi. Đây là hành vi đúng của hệ thống có kiểm tra trạng thái. Client phải xử lý phản hồi từ RS thay vì chỉ dựa vào TTL cục bộ.

Nếu RS cache introspection, quyết định thu hồi có thể chậm có hiệu lực cho tới khi cache hết hạn hoặc được vô hiệu hóa. Client **không kiểm soát** độ mới của cache RS; đó là quyết định bảo mật và vận hành giữa RS và AS.

## 8. Xử lý lỗi theo đúng nơi phát sinh

| Tình huống | Ý nghĩa | Client nên làm gì? |
|---|---|---|
| Callback có `state` sai hoặc thiếu. | Có thể là callback giả mạo hoặc giao dịch nhầm. | Dừng xử lý, không đổi code, xóa giao dịch lỗi và ghi log an toàn. |
| Token endpoint trả `invalid_grant`. | Code/refresh token không còn hợp lệ hoặc ràng buộc sai theo ngữ cảnh. | Không lặp vô hạn; khởi tạo cấp quyền lại khi phù hợp. |
| Token endpoint trả `invalid_client`. | Xác thực confidential client thất bại. | Kiểm tra cấu hình/secret phía server, không tiết lộ secret cho browser. |
| API trả `401` với `invalid_token` khi áp dụng RFC 6750. | Thiếu token hoặc token không được chấp nhận. | Làm mới/khởi tạo cấp quyền lại theo chính sách, chỉ retry có giới hạn. |
| API trả `403` hoặc `insufficient_scope`. | Token có thể hợp lệ nhưng không đủ quyền cho thao tác. | Thông báo thiếu quyền hoặc xin quyền bổ sung theo luồng phù hợp; không âm thầm lặp request. |
| Token endpoint tạm không sẵn sàng hoặc timeout. | Chưa biết giao dịch có hoàn tất hay không. | Dùng timeout và backoff có giới hạn, không suy đoán thành công; cẩn trọng khi retry yêu cầu dùng code một lần. |
| API trả `503` vì introspection/AS không sẵn sàng. | RS chưa xác minh được token. | Hiển thị lỗi dịch vụ tạm thời, retry theo chính sách; không coi đó là bằng chứng token sai. |

Client nên phân biệt **lỗi xác thực**, **lỗi thiếu quyền** và **lỗi hạ tầng**. Đổi token liên tục trước mọi `403` hoặc xóa phiên khi API tạm `503` có thể khiến hệ thống kém ổn định và tạo trải nghiệm khó hiểu.

### Mã giả cho backend Client

```text
function call_orders_api(session):
    credentials = load_session_credentials(session)
    if credentials is absent:
        return redirect_to_authorization_code_flow()

    if access_token_near_expiry(credentials):
        credentials = refresh_once_for_session(credentials)
        if refresh_invalid:
            clear_credentials(session)
            return redirect_to_authorization_code_flow()
        if refresh_temporarily_failed:
            return temporary_service_error()

    response = http_get(
        "https://orders.example.test/orders",
        authorization = "Bearer " + credentials.access_token
    )

    if response.status == 401:
        # Có thể token đã bị thu hồi dù chưa hết expires_in.
        # Chỉ thử làm mới một lần nếu grant/chính sách cho phép.
        return handle_invalid_token_with_bounded_retry(session)
    if response.status == 403:
        return insufficient_permission()
    if response.status == 503:
        return temporary_service_error()
    return response
```

Mã giả minh họa thứ tự quyết định. Trong triển khai thực, cần chống refresh đồng thời, timeout, kiểm soát retry, tránh phát tán token trên log và tránh gửi token khi redirect HTTP tới host lạ. Không để HTTP client tự động chuyển tiếp header `Authorization` sang origin không tin cậy.

## 9. Lựa chọn grant theo Client và mục đích

| Bài toán | Grant nên xem xét | Opaque token có dùng được không? |
|---|---|---|
| Người dùng đăng nhập ứng dụng web, SPA hoặc mobile và đồng ý cho Client gọi API. | **Authorization Code + PKCE**. | Có; AS phát opaque access token, RS introspect. |
| Backend cần truy cập API bằng danh tính ứng dụng, không có người dùng trực tiếp. | **Client Credentials** cho confidential client. | Có; token đại diện cho quyền của Client. |
| Client cần lấy access token mới mà không lặp lại bước xác thực người dùng. | **Refresh Token grant** nếu AS đã cấp và cho phép. | Có; token mới có thể là opaque. |
| Một ứng dụng chỉ muốn xác thực danh tính người dùng theo chuẩn. | **OpenID Connect** trên OAuth 2.0 khi phù hợp. | Access token có thể opaque; **ID token** là credential khác mục đích. |

**Không dùng authorization code để gọi API** và **không gửi refresh token hoặc ID token thay access token tới RS**. OAuth 2.0 grant xác định cách Client nhận token; opaque/JWT là lựa chọn định dạng token của AS và hợp đồng xác minh tại RS.

## 10. Những sai lầm thường gặp ở Client

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Nhúng client secret vào JavaScript hoặc gói ứng dụng mobile. | Secret bị đọc và sao chép. | Xem SPA/native là public client; dùng PKCE và cấu hình AS đúng loại Client. |
| Bỏ kiểm tra `state` hoặc cho redirect URI tùy ý. | Callback bị giả mạo hoặc chuyển hướng sai đích. | Ràng buộc giao dịch với session và redirect URI đã đăng ký. |
| Dùng mã PKCE verifier cố định. | Mất bảo vệ cho từng lần đổi code. | Sinh verifier mới, ngẫu nhiên cho mỗi giao dịch. |
| Tự giải mã opaque token như JWT để lấy quyền. | Kết luận sai về token; phụ thuộc định dạng không được bảo đảm. | Dùng token response để quản lý Client; để RS xác minh qua introspection. |
| Gửi cùng một token đến mọi API. | Lộ credential và sử dụng token sai audience. | Gắn yêu cầu token với resource/audience và chỉ gửi đúng origin tin cậy. |
| Lưu access/refresh token trong log hoặc URL. | Lộ bearer token qua lịch sử, proxy, telemetry. | Header Bearer qua HTTPS; lọc bí mật khỏi log và trace. |
| Coi `expires_in` là bảo đảm token còn hợp lệ. | Không xử lý thu hồi, khóa tài khoản hay đổi chính sách. | Tôn trọng `401`, kiểm soát làm mới và làm lại grant khi cần. |
| Refresh đồng thời hoặc retry `invalid_grant` liên tục. | Refresh token bị dùng lại, mất phiên hoặc quá tải AS. | Single-flight, cập nhật token mới nguyên tử, giới hạn retry. |
| Coi `403` đồng nghĩa token hết hạn. | Lặp xin token mà không giải quyết thiếu quyền. | Phân biệt xác thực và phân quyền; hiển thị hoặc xin quyền đúng cách. |
| Bỏ qua HTTPS, CSRF hoặc XSS vì đã dùng PKCE. | Token hoặc phiên vẫn có thể bị chiếm dụng. | Bảo vệ toàn bộ đường đi và môi trường thực thi. |

## 11. Tình huống áp dụng: web app và API đơn hàng

Một công ty có `orders-web` (backend web) và hai API: `orders-api`, `payments-api`. Nhân viên chỉ được xem đơn hàng của đơn vị mình.

1. Backend đăng ký confidential Client với AS, thiết lập callback HTTPS, dùng Authorization Code + PKCE; trình duyệt chỉ nhận session cookie an toàn.
2. Client yêu cầu `scope=orders:read` và tài nguyên `orders-api` theo hợp đồng AS. AS quyết định scope thực tế, audience và thời hạn.
3. Sau callback và đổi code, Client giữ opaque access token ở backend. Nó gửi token trong header Bearer **chỉ** khi gọi `orders-api`.
4. RS introspect token, yêu cầu `active: true`, kiểm `aud=orders-api`, `scope` và thời hạn; tiếp tục kiểm tra đơn hàng có thuộc đơn vị nhân viên hay không.
5. Nếu tài khoản bị khóa, AS thu hồi token. Client có thể còn giữ chuỗi chưa đến hạn nhưng RS sẽ từ chối khi biết trạng thái mới; Client xử lý `401` theo chính sách.
6. Nếu Client cần gọi `payments-api`, nó phải có token dành cho dịch vụ đó với quyền phù hợp, không mặc định tái sử dụng token của `orders-api`.

**Câu hỏi tự kiểm tra:**

- Client có thể quyết định token còn hoạt động bằng cách giải mã opaque token không? **Không.** Đây là một chuỗi không tự cung cấp claims có ý nghĩa.
- Token `active: true` nhưng có `aud=payments-api` được `orders-api` chấp nhận không? **Không.** Audience không khớp.
- Client dùng PKCE có thể lưu access token công khai vì code đã được bảo vệ không? **Không.** Bearer token bị lộ vẫn có thể bị sử dụng trong giới hạn hiệu lực.
- Client có nên tự động đăng nhập lại khi API trả `503` vì introspection tạm lỗi không? **Không mặc định.** Đây có thể là lỗi phụ thuộc; cần xử lý khả năng chịu lỗi phù hợp.

## 12. Ghi nhớ

- **OAuth Client** xin và sử dụng quyền truy cập; **Authorization Server** cấp token; **Resource Server** xác minh token và quyền truy cập.
- **Public client không giữ được client secret an toàn.** Authorization Code + PKCE phù hợp với ứng dụng có người dùng và redirect; Client Credentials dành cho tình huống ứng dụng tự truy cập theo quyền của mình khi phù hợp.
- Với **opaque access token**, Client coi token là bí mật không có cấu trúc có thể đọc; RS thường dùng **introspection** để kiểm tra `active`, audience, scope và thời hạn.
- Thiết kế Client cần tính từ đầu việc lưu token, bảo vệ bearer credential, refresh, logout, thu hồi, sai audience, thiếu scope và lỗi AS.
- Bảo mật cuối cùng phụ thuộc vào cả **Client + AS + RS**: một Client bảo vệ token tốt vẫn cần RS kiểm tra quyền; một RS kiểm tra chặt vẫn không cứu được bearer token đã bị Client tiết lộ.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
