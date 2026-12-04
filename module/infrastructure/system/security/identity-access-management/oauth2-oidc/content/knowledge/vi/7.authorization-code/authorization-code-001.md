# Luồng đầy đủ từ yêu cầu ủy quyền đến gọi API

## Mục tiêu bài học

Sau bài học, người học có thể lần theo toàn bộ Authorization Code Flow từ lúc client tạo authorization request, chuyển người dùng đến authorization server, nhận authorization code, đổi code lấy token và gọi resource API; phân biệt trách nhiệm của client, user agent, authorization server và resource server; giải thích vai trò của `state`, PKCE, `nonce`, scope, access token và ID token; đồng thời nhận diện các điểm cần xác minh và bảo vệ trong từng bước.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cùng các biện pháp phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Authorization Code Flow giải quyết việc gì?

Authorization Code Flow là luồng OAuth 2.0 trong đó client chuyển người dùng đến authorization server để xác thực và quyết định cấp quyền. Nếu người dùng chấp thuận, authorization server trả một **authorization code** về redirect URI đã đăng ký. Client gửi code đến token endpoint để đổi lấy access token và có thể nhận thêm refresh token. Nếu yêu cầu là OIDC, client cũng có thể nhận ID token.

Authorization code chỉ là mã tạm thời dùng để đổi token. Nó không phải access token, không dùng để gọi API và không tự chứa quyền có thể sử dụng trực tiếp. Việc tách bước nhận code khỏi bước đổi token giúp client thực hiện phần trao đổi token qua kênh phù hợp và, khi kết hợp PKCE, ràng buộc code với client đã khởi tạo giao dịch.

Authorization Code Flow phù hợp với ứng dụng web có backend, SPA và ứng dụng mobile. Với public client như SPA hoặc mobile, cần sử dụng PKCE. Với confidential client có backend, client xác thực tại token endpoint theo phương thức đã đăng ký; PKCE vẫn là lớp bảo vệ hữu ích và được khuyến nghị áp dụng.

## Các vai trò tham gia

| Thành phần | Trách nhiệm trong luồng |
|---|---|
| Resource owner | Người dùng sở hữu tài nguyên và quyết định có cấp quyền cho client hay không. |
| User agent | Thường là trình duyệt; hiển thị trang đăng nhập/consent và chuyển hướng giữa client với authorization server. |
| Client | Ứng dụng muốn truy cập tài nguyên thay mặt người dùng; tạo yêu cầu, xử lý callback, đổi code và sử dụng token. |
| Authorization server | Xác thực người dùng, kiểm tra client và redirect URI, xử lý consent, phát hành authorization code và token. Trong OIDC, đây thường là OpenID Provider (OP). |
| Resource server | API bảo vệ tài nguyên; xác minh access token và quyền trước khi xử lý yêu cầu. |

Trong một hệ thống, authorization server và resource server có thể do cùng một nhà cung cấp vận hành, nhưng chúng vẫn là hai vai trò logic khác nhau. Client cũng có thể chạy ở backend hoặc trong trình duyệt/thiết bị người dùng; vị trí chạy ảnh hưởng đến cách bảo vệ thông tin xác thực và token.

## Sơ đồ toàn bộ luồng

Sơ đồ sau mô tả ứng dụng web có backend. Backend quản lý PKCE verifier và token; trình duyệt chỉ vận chuyển yêu cầu authorize và phản hồi callback.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt (User Agent)
    participant C as Client / Backend
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>B: Chọn kết nối hoặc đăng nhập
    B->>C: Mở điểm bắt đầu luồng
    C->>C: Tạo state, PKCE verifier/challenge, nonce nếu OIDC
    C-->>B: Redirect đến authorization endpoint
    B->>AS: Authorization request
    AS->>U: Hiển thị đăng nhập và consent
    U->>AS: Xác thực và chấp thuận quyền
    AS-->>B: Redirect callback với code và state
    B->>C: Gửi callback
    C->>C: Kiểm tra state và giao dịch đang chờ
    C->>AS: POST code + code_verifier đến token endpoint
    AS->>AS: Kiểm tra code, client, redirect URI và PKCE
    AS-->>C: Access token, có thể refresh token và ID token
    C->>C: Xác minh ID token nếu dùng OIDC
    C->>API: Gọi API với access token
    API->>API: Xác minh token và kiểm tra quyền
    API-->>C: Trả dữ liệu được phép
    C-->>B: Trả nội dung ứng dụng / tạo phiên
```

Có thể chia luồng thành hai chặng:

- **Front-channel:** trình duyệt được chuyển đến authorization endpoint và quay về callback cùng authorization code, `state` và có thể có thông tin nhận diện issuer. Đây là phần có tương tác người dùng.
- **Back-channel:** client trao đổi trực tiếp với token endpoint để đổi code và gọi resource API bằng access token. Với SPA, yêu cầu token endpoint được gửi từ trình duyệt nên phản hồi token nằm trong môi trường JavaScript; SPA vẫn là public client.

## Bước 1: Client chuẩn bị giao dịch

Trước khi điều hướng người dùng, client tạo các giá trị gắn với một lần đăng nhập hoặc cấp quyền:

- **`state`:** giá trị khó đoán, liên kết callback với yêu cầu ban đầu. Client lưu state trong trạng thái giao dịch và so khớp khi nhận phản hồi. Nó giúp chống giả mạo yêu cầu và nhầm lẫn callback.
- **`code_verifier`:** chuỗi ngẫu nhiên do client tạo cho PKCE. Client giữ verifier trong suốt giao dịch và không gửi nó qua authorization request.
- **`code_challenge`:** giá trị được tính từ verifier, thường theo phương thức `S256`. Client gửi challenge đến authorization server ở bước authorize.
- **`nonce`:** giá trị ngẫu nhiên được gửi trong yêu cầu OIDC để ràng buộc ID token với yêu cầu xác thực. Client lưu lại và kiểm tra claim nonce trong ID token.

`state`, `code_verifier` và `nonce` phục vụ các mục đích khác nhau. Không nên dùng một giá trị thay cho tất cả hoặc bỏ kiểm tra vì cho rằng PKCE đã bảo vệ toàn bộ giao dịch.

Với PKCE `S256`, phép tính về mặt khái niệm là:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

`code_verifier` phải được tạo ngẫu nhiên theo giới hạn độ dài và tập ký tự của đặc tả PKCE. Không tự đặt verifier cố định, dùng lại giữa các giao dịch hoặc ghi verifier vào log.

## Bước 2: Gửi authorization request

Client điều hướng user agent đến authorization endpoint của issuer đã tin cậy. Một authorization request điển hình:

```http
GET /authorize?response_type=code
    &client_id=calendar-web
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=STATE_VALUE
    &nonce=NONCE_VALUE
    &code_challenge=CHALLENGE_VALUE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Đây là ví dụ OIDC vì có scope `openid` và tham số `nonce`. Với OAuth 2.0 chỉ dùng để ủy quyền, client có thể không gửi `openid` và `nonce`. Các tham số chính:

| Tham số | Vai trò |
|---|---|
| `response_type=code` | Yêu cầu authorization code. |
| `client_id` | Định danh client đã đăng ký; đây không phải bí mật. |
| `redirect_uri` | Địa chỉ callback đã đăng ký để nhận phản hồi. |
| `scope` | Quyền client muốn yêu cầu; `openid` kích hoạt yêu cầu OIDC. |
| `state` | Liên kết phản hồi với giao dịch đã bắt đầu. |
| `code_challenge` và `code_challenge_method` | Ràng buộc authorization code với PKCE verifier. |
| `nonce` | Ràng buộc ID token với yêu cầu OIDC. |

Authorization server kiểm tra `client_id`, `redirect_uri`, response type, scope và chính sách áp dụng. Client phải sử dụng redirect URI được đăng ký chính xác theo quy tắc của provider; không lấy callback tùy ý từ tham số do người dùng kiểm soát.

## Bước 3: Xác thực người dùng và xử lý consent

Authorization server hiển thị trang đăng nhập của chính provider. Người dùng có thể xác thực bằng mật khẩu, passkey, MFA hoặc phương thức mà provider hỗ trợ. Thông tin đăng nhập được nhập tại provider; client không nhận mật khẩu của tài khoản đó.

Sau khi xác thực, authorization server đánh giá yêu cầu quyền. Giao diện consent có thể cho người dùng biết ứng dụng nào đang xin quyền gì, chẳng hạn đọc lịch hoặc xem hồ sơ. Người dùng có thể chấp thuận hoặc từ chối theo chính sách của provider.

Scope yêu cầu không phải quyền chắc chắn được cấp. Provider có thể từ chối yêu cầu, cấp ít quyền hơn, yêu cầu consent bổ sung hoặc áp dụng chính sách quản trị. Client cần kiểm tra scope thực tế được cấp trong phản hồi token và chỉ gọi các chức năng nằm trong quyền đó.

## Bước 4: Authorization server trả authorization code

Nếu người dùng chấp thuận, authorization server tạo authorization code và chuyển user agent về `redirect_uri` đã đăng ký. Phản hồi dạng query có thể trông như sau:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/oauth/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE
```

Authorization code thường có các đặc tính:

- Có thời hạn ngắn.
- Chỉ được sử dụng một lần; sau khi đổi thành công, code không thể đổi lại.
- Được gắn với client và redirect URI trong giao dịch.
- Khi dùng PKCE, được gắn với `code_challenge` và phương thức đã gửi ở bước authorize.
- Không phải token truy cập API và không được gửi đến resource server.

Client cần kiểm tra `state` khớp với giao dịch đang chờ trước khi xử lý code. Nếu ứng dụng hỗ trợ nhiều authorization server, cần ràng buộc phản hồi với issuer đã chọn; khi provider hỗ trợ tham số `iss` trong authorization response, client cần kiểm tra nó theo cơ chế chống mix-up. Không đổi code của provider này tại token endpoint của provider khác.

Callback nên được xử lý cẩn thận vì code có thể xuất hiện trong URL. Không ghi toàn bộ query string vào log, không đưa URL callback chứa code vào công cụ phân tích và hạn chế tải tài nguyên bên thứ ba trên trang callback. Sau khi xử lý, ứng dụng có thể điều hướng đến URL sạch để loại code khỏi thanh địa chỉ và lịch sử tiếp theo.

Nếu người dùng từ chối, authorization server có thể trả lỗi như `access_denied` cùng `state`. Client cũng phải xác minh state trong phản hồi lỗi và hiển thị kết quả phù hợp; không coi phản hồi từ chối là callback thành công.

## Bước 5: Đổi authorization code lấy token

Sau khi xác minh callback, client gửi code đến token endpoint qua HTTPS. Yêu cầu minh họa:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=ORIGINAL_CODE_VERIFIER
```

Nếu client là confidential client, nó còn phải xác thực theo phương thức đã đăng ký, ví dụ `client_secret_basic`, `private_key_jwt` hoặc mTLS. Phần xác thực client không được đặt trong URL. Public client không thể giữ client secret tĩnh và không gửi secret nhúng trong ứng dụng; nó chứng minh quyền đổi code bằng PKCE.

Authorization server kiểm tra:

1. Code có tồn tại, còn hạn và chưa được sử dụng không?
2. Code có được phát hành cho đúng `client_id` không?
3. `redirect_uri` trong yêu cầu token có khớp URI được dùng khi authorize theo yêu cầu giao thức không?
4. Client có xác thực đúng phương thức đã đăng ký nếu là confidential client không?
5. `code_verifier` có tạo ra `code_challenge` đã gắn với code không?
6. Grant, scope và các chính sách cấp token có còn hợp lệ không?

Nếu các kiểm tra hợp lệ, authorization server phát hành token. Nếu một kiểm tra thất bại, server từ chối yêu cầu; client không được bỏ qua lỗi hoặc thử dùng code nhiều lần tùy tiện.

## Bước 6: Nhận và phân biệt token

Phản hồi token có thể có dạng:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_VALUE",
  "scope": "openid profile calendar.read",
  "id_token": "ID_TOKEN_VALUE"
}
```

Đây là phản hồi minh họa cho một luồng OIDC; provider không nhất thiết cấp refresh token trong mọi trường hợp. Trong OAuth 2.0 không có yêu cầu OIDC, phản hồi không có ID token.

| Token | Dùng để làm gì? | Bên nào xử lý? |
|---|---|---|
| Access token | Gọi resource API trong phạm vi và audience được cấp. | Client gửi đến API; resource server xác minh và kiểm tra quyền. |
| Refresh token | Xin access token mới khi access token hết hạn hoặc cần làm mới. | Client gửi đến token endpoint; không gửi đến resource API. |
| ID token | Chứng minh kết quả xác thực người dùng trong OIDC và mang claim về phiên xác thực. | Client xác minh chữ ký và claim trước khi dùng. Không dùng ID token thay access token. |

Access token có thể là JWT hoặc opaque token. Client không nên giả định có thể đọc nội dung access token. Refresh token phải được giữ bí mật và có thể được cấp lại theo rotation. ID token thường là JWT và cần được xác minh theo issuer, audience, thời hạn, chữ ký, nonce và các yêu cầu OIDC khác.

## Bước 7: Xác minh ID token khi dùng OIDC

Khi phản hồi có ID token, client cần xác minh trước khi tạo phiên đăng nhập hoặc sử dụng claim người dùng. Những kiểm tra cơ bản gồm:

- **Chữ ký:** xác minh bằng khóa công khai lấy từ JWKS URI gắn với issuer tin cậy. Chỉ chấp nhận thuật toán đã được cấu hình cho provider.
- **`iss`:** phải khớp chính xác issuer đã cấu hình.
- **`aud`:** phải bao gồm `client_id` của client nhận token. Nếu có nhiều audience, kiểm tra `azp` theo quy tắc OIDC khi áp dụng.
- **`exp`:** token chưa hết hạn; kiểm tra các claim thời gian liên quan theo yêu cầu giao thức.
- **`nonce`:** nếu đã gửi nonce trong authorization request, giá trị trong ID token phải khớp với giao dịch đang chờ.
- **Ngữ cảnh xác thực:** kiểm tra `auth_time`, `acr` hoặc `amr` nếu ứng dụng có yêu cầu cụ thể về thời điểm hoặc mức độ xác thực.

Giải mã payload JWT chỉ cho phép đọc dữ liệu; nó không chứng minh chữ ký hợp lệ. Không chấp nhận ID token chỉ vì có claim `sub` hoặc email. Khi dùng UserInfo endpoint, client cần gọi bằng access token phù hợp và xác nhận `sub` trong UserInfo khớp với `sub` trong ID token đã xác minh.

Trong OAuth 2.0 thuần túy không có ID token. Client không được diễn giải access token thành bằng chứng xác thực người dùng nếu giao thức hoặc hợp đồng API không định nghĩa điều đó.

## Bước 8: Gọi resource API bằng access token

Sau khi có access token, client gửi token đến resource server theo cách API quy định. Với bearer token, cách phổ biến là header `Authorization`:

```http
GET /v1/calendar/events HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
```

Access token là thông tin nhạy cảm. Bất kỳ ai có bearer token đều có thể thử sử dụng token trong phạm vi và thời hạn cho phép. Vì vậy:

- Chỉ truyền token qua HTTPS.
- Không đưa token vào query string, fragment, log, URL analytics hoặc thông báo lỗi.
- Gửi token đến đúng resource server/audience, không chuyển tiếp token tùy tiện sang API khác.
- Dùng scope tối thiểu phù hợp với chức năng.
- Bảo vệ nơi lưu token theo loại client; với web có backend, có thể giữ token ở phía máy chủ và chỉ gửi cookie phiên cho trình duyệt.

Resource server phải xác minh access token trước khi thực hiện yêu cầu. Nếu token là JWT, API kiểm tra chữ ký, issuer, audience, thời hạn và quyền theo chính sách. Nếu token là opaque, API có thể gọi introspection endpoint hoặc dùng cơ chế xác minh do authorization server cung cấp. API cần kiểm tra scope/permission cho thao tác cụ thể; token hợp lệ về chữ ký không đồng nghĩa mọi hành động đều được phép.

Nếu token hợp lệ và có quyền cần thiết, resource server trả tài nguyên. Nếu thiếu hoặc sai thông tin xác thực, API có thể trả lỗi `401 Unauthorized`; nếu token hợp lệ nhưng không đủ quyền, API thường trả `403 Forbidden`. Client cần phân biệt hai trường hợp và không refresh vô hạn khi lỗi thực chất là thiếu scope hoặc sai audience.

## Bước 9: Tạo và quản lý phiên ứng dụng

Sau khi xác minh kết quả OIDC và/hoặc nhận quyền truy cập phù hợp, ứng dụng có thể tạo phiên cục bộ để người dùng tiếp tục sử dụng. Với web có backend, backend thường gửi cookie phiên có các thuộc tính bảo vệ như `Secure`, `HttpOnly` và `SameSite` phù hợp. Cookie phiên đại diện cho phiên của ứng dụng; nó không phải access token, refresh token hay ID token.

Ứng dụng cần xác định rõ:

- Phiên cục bộ tồn tại bao lâu và điều kiện hết hạn/thu hồi là gì.
- Đăng xuất cục bộ có xóa token và kết thúc phiên ứng dụng hay không.
- Khi nào cần kết thúc phiên tại OpenID Provider nếu hỗ trợ RP-Initiated Logout hoặc cơ chế logout khác.
- Refresh token được lưu ở đâu, làm mới và rotation ra sao.
- Khi người dùng thu hồi consent, token bị lộ hoặc tài khoản bị vô hiệu hóa, ứng dụng kết thúc phiên và chặn yêu cầu mới như thế nào.

Refresh token chỉ cho phép xin access token mới theo grant hiện có. Nó không tự động gia hạn phiên đăng nhập tại provider và không làm ID token cũ trở thành token mới. Hệ thống phải quản lý vòng đời phiên và token như các trạng thái liên quan nhưng riêng biệt.

## Khác biệt khi triển khai theo loại client

| Loại client | Nơi nhận callback và đổi code | Nơi giữ token | Lưu ý bảo mật |
|---|---|---|---|
| Web có backend | Trình duyệt quay về callback backend; backend đổi code qua back-channel. | Backend giữ access/refresh token; trình duyệt thường chỉ giữ cookie phiên. | Xác minh state, PKCE, redirect URI; bảo vệ cookie, chống CSRF và không ghi token vào log. |
| SPA | Trình duyệt nhận callback; mã JavaScript gửi yêu cầu token endpoint. | Token được trả về môi trường trình duyệt. | Là public client; bắt buộc dùng PKCE, không nhúng client secret; giảm rủi ro XSS và hạn chế lưu token dài hạn. |
| Mobile | Trình duyệt hệ thống quay về ứng dụng qua redirect URI đã đăng ký; ứng dụng đổi code với PKCE. | Ứng dụng lưu token trong vùng lưu trữ bảo mật của hệ điều hành khi có thể. | Không nhúng client secret dùng chung; tránh thu thập mật khẩu trong webview tự kiểm soát; bảo vệ callback và token trên thiết bị. |
| Dịch vụ nền | Nếu có người dùng, luồng code có thể được thực hiện qua user agent và backend. Nếu không có người dùng, xem xét grant dành cho dịch vụ như Client Credentials. | Hạ tầng dịch vụ giữ token và credential trong kho bảo mật. | Không dùng Authorization Code Flow cho tác vụ không có người dùng chỉ vì có thể tạo callback; chọn grant theo mô hình tin cậy. |

## Lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `invalid_request` ở authorization endpoint | Thiếu tham số, tham số sai định dạng hoặc yêu cầu không phù hợp. | Kiểm tra request theo metadata và tài liệu provider; không bỏ qua xác thực tham số. |
| `unauthorized_client` hoặc `unsupported_response_type` | Client chưa được phép dùng response type hoặc luồng này. | Kiểm tra cấu hình đăng ký và khả năng provider hỗ trợ. |
| `access_denied` | Người dùng từ chối consent hoặc chính sách provider chặn yêu cầu. | Hiển thị kết quả rõ ràng; không tự động lặp yêu cầu để ép người dùng đồng ý. |
| `invalid_grant` khi đổi code | Code hết hạn, đã dùng, sai client/redirect URI hoặc PKCE verifier không khớp. | Hủy giao dịch hiện tại và khởi tạo luồng mới; không thử code cũ vô hạn. |
| `invalid_client` tại token endpoint | Phương thức hoặc thông tin xác thực client không đúng. | Kiểm tra cấu hình client ở phía tin cậy; không ghi secret vào log. |
| API trả `401` | Access token hết hạn, sai issuer/audience, không hợp lệ hoặc bị thu hồi. | Kiểm tra phản hồi API; chỉ refresh khi lỗi thực sự có thể giải quyết bằng token mới. |
| API trả `403` | Token hợp lệ nhưng thiếu scope/quyền hoặc bị chính sách từ chối. | Kiểm tra quyền được cấp; yêu cầu authorization/consent mới nếu thật sự cần thêm quyền. |

Không đưa thông tin nhạy cảm như code, access token, refresh token, client secret hoặc toàn bộ header Authorization vào log lỗi. Log nên chứa mã giao dịch, thời điểm và loại lỗi đủ để điều tra mà không làm lộ credential.

## Các biện pháp bảo vệ xuyên suốt

- Chỉ dùng issuer và endpoint đã được xác minh; dùng HTTPS và kiểm tra chứng thư.
- Đăng ký redirect URI chính xác; không cho phép open redirect và không nhận callback tùy ý.
- Dùng Authorization Code Flow với PKCE `S256`; kiểm tra `state` ở callback và `nonce` trong ID token khi dùng OIDC.
- Với nhiều provider, gắn giao dịch với issuer đã chọn và kiểm tra thông tin issuer trong phản hồi nếu cơ chế được hỗ trợ.
- Giới hạn scope và audience theo nhu cầu; kiểm tra quyền thực tế được cấp trước khi gọi API.
- Xác minh ID token tại client OIDC; xác minh access token tại resource server. Không hoán đổi hai loại token.
- Bảo vệ code và token khỏi URL, log, XSS, CSRF, thiết bị dùng chung và kho lưu trữ không an toàn.
- Giới hạn thời hạn token, bảo vệ refresh token, áp dụng rotation/sender constraint khi phù hợp và hỗ trợ thu hồi.
- Xử lý lỗi theo trạng thái thực tế; không hạ thấp kiểm tra hoặc retry vô hạn để vượt qua lỗi xác thực.

## Ví dụ xuyên suốt: ứng dụng đọc lịch

Một ứng dụng web có backend muốn hiển thị sự kiện từ tài khoản lịch của người dùng. Ứng dụng đăng ký với provider và có `client_id`, redirect URI đã đăng ký cùng cấu hình PKCE. Khi người dùng chọn “Kết nối lịch”, backend tạo `state`, `code_verifier` và `code_challenge`; vì ứng dụng dùng OIDC để đăng nhập, backend tạo thêm `nonce` và gửi yêu cầu với `scope=openid profile calendar.read`.

Trình duyệt mở trang provider. Người dùng xác thực và chấp thuận quyền đọc lịch. Provider chuyển trình duyệt về callback với authorization code và state. Backend kiểm tra state, gửi code cùng verifier đến token endpoint, đồng thời xác thực client theo phương thức đã đăng ký nếu cần. Provider xác minh code và PKCE rồi trả access token, có thể kèm ID token và refresh token.

Backend xác minh ID token để thiết lập danh tính người dùng. Sau đó backend gửi access token đến API lịch. API xác minh token, kiểm tra audience và quyền `calendar.read`, rồi trả sự kiện được phép. Backend trả dữ liệu cho trình duyệt qua phiên ứng dụng. Nếu access token hết hạn, backend dùng refresh token để xin token mới theo grant; nếu người dùng ngắt kết nối, backend dừng gọi API, thu hồi token khi provider hỗ trợ và xóa credential đã lưu.

Trong toàn bộ quy trình, mật khẩu chỉ được nhập tại provider; authorization code chỉ dùng để đổi token; access token chỉ dùng cho API; ID token được client xác minh để xử lý xác thực; refresh token chỉ được gửi đến token endpoint. Mỗi loại dữ liệu đi qua đúng thành phần và được bảo vệ theo vai trò của nó.

## Tự kiểm tra

1. Vì sao Authorization Code Flow dùng authorization code thay vì trả access token trực tiếp trong redirect?
2. `state`, PKCE `code_verifier` và OIDC `nonce` giải quyết những vấn đề bảo mật nào?
3. Authorization server kiểm tra những thông tin nào khi client đổi code tại token endpoint?
4. Access token, refresh token và ID token khác nhau về mục đích và nơi sử dụng ra sao?
5. Vì sao client phải xác minh ID token còn resource server phải xác minh access token?
6. Nếu API trả `403` do thiếu scope, vì sao refresh access token không nhất thiết giải quyết được vấn đề?
7. Hãy mô tả cách Authorization Code Flow khác nhau giữa web có backend, SPA và mobile.

Khi triển khai Authorization Code Flow, hãy lần theo từng thông điệp từ authorization request đến resource API, ghi rõ bên gửi, bên nhận, kênh truyền và dữ liệu được mang theo. Xác minh giao dịch ở callback, ràng buộc code bằng PKCE, xác minh token đúng nơi sử dụng và chỉ cho phép API thực hiện quyền đã cấp. Đây là nền tảng để triển khai OAuth 2.0 và OIDC an toàn trên nhiều loại ứng dụng.
