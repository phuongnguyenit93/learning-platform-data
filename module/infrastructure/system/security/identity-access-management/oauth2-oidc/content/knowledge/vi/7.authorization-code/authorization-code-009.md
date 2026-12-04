# Không để code lộ qua log, URL chuyển tiếp hoặc lịch sử

Trong Authorization Code Flow của OAuth 2.0 và OpenID Connect (OIDC), **authorization code** là mã tạm thời mà Authorization Server trả về cho client sau khi người dùng hoàn tất bước cấp quyền hoặc xác thực. Client gửi mã này đến token endpoint để đổi lấy access token và, trong giao dịch OIDC, thường cả ID token. Authorization code là một credential dùng một lần: nếu bị lộ trước khi client đổi mã, kẻ tấn công có thể tìm cách đổi mã và chiếm quyền của giao dịch.

Authorization code thường đi qua trình duyệt trong một redirect đến callback đã đăng ký. Với response mode phổ biến, mã xuất hiện trong query string của URL callback. Việc mã xuất hiện tạm thời ở callback là một phần của luồng; nhiệm vụ của client là giới hạn nơi mã được gửi đến, đổi mã ngay, xóa mã khỏi URL hiển thị và ngăn các hệ thống log, analytics, referrer hoặc browser history lưu giữ mã ngoài ý muốn.

Các nguyên tắc trong bài áp dụng cho web server, SPA, native app và dịch vụ có callback OAuth/OIDC. OAuth 2.0 phục vụ ủy quyền, OIDC bổ sung xác thực danh tính; cả hai đều cần bảo vệ authorization code trong suốt quá trình chuyển tiếp và đổi mã.

## 1. Vì sao authorization code phải được bảo vệ?

Authorization code không phải access token và không được dùng trực tiếp để gọi API. Tuy nhiên, nó là bằng chứng tạm thời cho phép client yêu cầu token tại token endpoint. Nếu kẻ tấn công lấy được code, khả năng đổi code phụ thuộc vào các ràng buộc của giao dịch:

- Code được cấp cho một client cụ thể.
- Code gắn với redirect URI đã dùng trong yêu cầu authorization.
- Code có thời hạn ngắn và chỉ được sử dụng một lần.
- Với PKCE, token endpoint yêu cầu `code_verifier` khớp với `code_challenge` đã gắn với code.
- Confidential client còn phải xác thực tại token endpoint theo phương thức đã đăng ký.

Các ràng buộc này làm giảm giá trị của code bị chặn, nhưng không phải lý do để cho phép code xuất hiện trong log hoặc chuyển tiếp qua các trang không liên quan. Nếu cả code và thông tin cần để đổi code cùng bị lộ, hoặc mã độc chạy trong ngữ cảnh client lấy được dữ liệu giao dịch, rủi ro vẫn còn.

### 1.1. Các vị trí code có thể bị lộ

| Vị trí | Cách rò rỉ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| URL callback | Code nằm trong query string sau redirect từ Authorization Server. | Bị ghi vào access log, proxy log, browser history hoặc công cụ phân tích URL. |
| Reverse proxy, CDN, WAF | Thiết bị ghi toàn bộ request target hoặc query string để điều tra. | Code xuất hiện trong log hạ tầng có nhiều người được quyền truy cập. |
| Application log | Ứng dụng ghi raw request, exception, callback URL hoặc token request. | Code bị sao chép vào log tập trung, bản sao lưu hoặc hệ thống cảnh báo. |
| APM, tracing, analytics | Agent tự thu thập URL, query parameter, breadcrumb hoặc request body. | Code bị lưu ở bên thứ ba hoặc dashboard ngoài phạm vi kiểm soát. |
| HTTP `Referer` | Trang callback tải tài nguyên hoặc điều hướng sang origin khác trước khi URL được làm sạch. | Trình duyệt có thể gửi URL callback trong header `Referer`. |
| Browser history | Callback URL vẫn chứa `code` sau khi ứng dụng đã đăng nhập. | Người có quyền truy cập hồ sơ trình duyệt hoặc thiết bị có thể nhìn thấy URL cũ. |
| URL chuyển tiếp | Ứng dụng nối code vào `returnUrl`, deep link hoặc redirect tiếp theo. | Code có thể đến domain hoặc ứng dụng không được dự định nhận nó. |
| Error page và hỗ trợ người dùng | Trang lỗi, ảnh chụp màn hình hoặc báo cáo sự cố hiển thị URL đầy đủ. | Code và tham số giao dịch bị chia sẻ ngoài ý muốn. |

Không chỉ code cần được bảo vệ. `state`, `nonce`, `code_verifier`, access token, refresh token, ID token và client credential cũng cần được loại khỏi log và URL theo đúng vai trò của chúng. Đặc biệt, `code_verifier` là bí mật PKCE; tuyệt đối không đưa nó vào front-channel hoặc log.

## 2. Authorization Code Flow và điểm xuất hiện của code

Với response mode `query`, Authorization Server chuyển trình duyệt về callback với `code` và `state`. Client phải kiểm tra giao dịch, đổi code tại token endpoint rồi điều hướng người dùng đến một URL sạch.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client / RP
    participant AS as Authorization Server / OP

    U->>B: Bắt đầu đăng nhập
    B->>C: Yêu cầu đăng nhập
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C-->>B: Chuyển hướng đến authorization endpoint
    B->>AS: Authorization request
    AS->>U: Xác thực và consent nếu cần
    U->>AS: Hoàn tất
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Gửi callback có code và state
    C->>C: Kiểm tra state, lấy verifier đã lưu
    C->>AS: POST token endpoint với code và code_verifier
    AS-->>C: Token response
    C->>C: Xác minh ID token nếu dùng OIDC
    C-->>B: Redirect đến URL sạch và tạo phiên
```

Code xuất hiện ở callback trong một khoảng ngắn. Client không nên chuyển người dùng đến trang khác, tải script analytics hoặc render nội dung có tài nguyên bên ngoài trước khi xử lý callback. Đổi code qua back-channel bằng HTTPS và không đưa code vào URL tiếp theo.

### 2.1. Những giá trị phải được giữ riêng

| Giá trị | Mục đích | Nơi nên lưu trong giao dịch |
| --- | --- | --- |
| `code` | Đổi lấy token tại token endpoint. | Chỉ giữ tạm trong bộ nhớ xử lý callback; không ghi log hoặc lưu lâu dài. |
| `state` | Liên kết callback với yêu cầu do client khởi tạo, chống CSRF và nhầm giao dịch. | Giá trị ngẫu nhiên gắn với phiên/giao dịch đang chờ; thường lưu trạng thái phía server. |
| `nonce` | Liên kết ID token với yêu cầu xác thực OIDC. | Trạng thái giao dịch đang chờ; đối chiếu với claim `nonce` của ID token. |
| `code_verifier` | Chứng minh client khởi tạo giao dịch PKCE đang đổi code. | Phía client hoặc server theo kiến trúc; không gửi qua URL, không ghi log. |
| `code_challenge` | Giá trị dẫn xuất từ verifier gửi trong authorization request. | Có thể xuất hiện trong front-channel; không thay thế việc bảo vệ verifier. |

Không nhúng dữ liệu nhạy cảm hoặc toàn bộ URL quay lại vào `state`. Có thể dùng một giá trị ngẫu nhiên khó đoán làm khóa tra cứu trạng thái lưu phía server. Nếu cần lưu đường dẫn quay lại, hãy lưu riêng trong phiên và chỉ cho phép đường dẫn nội bộ đã được kiểm tra.

## 3. Ngăn code xuất hiện trong log

Log thường được chuyển đến hệ thống tập trung, công cụ tìm kiếm, nền tảng giám sát hoặc nhà cung cấp dịch vụ. Nhiều người có quyền đọc log hơn số người có quyền truy cập token trong hệ thống sản xuất. Vì vậy, cần ngăn code đi vào log ngay từ nguồn, thay vì chỉ dựa vào việc xóa log sau này.

### 3.1. Những lớp log cần rà soát

- **Authorization Server:** log request/response của authorization endpoint, token endpoint và hệ thống phát hiện gian lận.
- **Ingress, load balancer và reverse proxy:** access log thường ghi request target đầy đủ, bao gồm query string.
- **CDN và WAF:** log sự kiện có thể lưu URL, tham số, body hoặc dữ liệu request để phân tích.
- **Ứng dụng:** log debug, exception, request dump, middleware ghi HTTP và trang lỗi.
- **APM và distributed tracing:** span attributes, URL, breadcrumb và payload được agent tự động thu thập.
- **Analytics và session replay:** công cụ theo dõi hành vi có thể ghi URL hoặc nội dung trang callback.
- **Công cụ hỗ trợ:** báo cáo lỗi, ảnh chụp màn hình, ticket và bản ghi phiên người dùng.

Không giả định rằng chỉ cần tắt log ở ứng dụng là đủ. Cần kiểm tra toàn bộ đường đi của request qua các lớp hạ tầng và dịch vụ quan sát.

### 3.2. Redact query parameter nhạy cảm

Với callback, lựa chọn an toàn là không ghi query string. Nếu hạ tầng bắt buộc ghi URL để phục vụ vận hành, hãy phân tích query theo cấu trúc và loại bỏ các trường nhạy cảm trước khi lưu. Những tên trường thường cần loại khỏi log gồm:

```text
code
state
id_token
access_token
refresh_token
code_verifier
client_secret
```

Danh sách trên là điểm khởi đầu; hệ thống có thể có thêm tên trường riêng. Cần xử lý không phân biệt chữ hoa/chữ thường khi phù hợp, xử lý URL encoding đúng cách và tránh lọc bằng một biểu thức đơn giản chỉ khớp một định dạng. Với `form_post`, phải rà soát cả body logging vì code có thể nằm trong form body.

Ví dụ log an toàn nên ghi sự kiện và mã tương quan không nhạy cảm:

```json
{
  "event": "oauth_callback_processed",
  "client_id": "collaboration-app",
  "transaction_id": "txn-7c91",
  "result": "success",
  "duration_ms": 142
}
```

Không ghi raw URL, raw request, code, state, verifier hoặc token vào trường message. `client_id` thường là định danh công khai của client, nhưng vẫn cần tuân theo chính sách log và không ghép nó với dữ liệu cá nhân không cần thiết.

### 3.3. Không để exception tiết lộ code

Một lỗi đổi code có thể khiến thư viện hoặc middleware đưa request URL, form body hoặc token endpoint response vào exception. Hãy xử lý lỗi theo mã lỗi và transaction ID; không nối toàn bộ request vào thông báo lỗi hoặc gửi URL callback nguyên vẹn tới dịch vụ báo cáo lỗi.

Nếu cần chẩn đoán, ghi các dữ kiện không nhạy cảm như loại lỗi (`invalid_grant`, timeout, state mismatch), issuer đã cấu hình, client ID, thời điểm và transaction ID. Không ghi code để có thể thử lại sau này. Authorization code có thời hạn ngắn và chỉ dùng một lần; nếu việc đổi code gặp kết quả không xác định, xử lý theo trạng thái giao dịch và có thể yêu cầu người dùng bắt đầu lại luồng thay vì lưu code trong log để retry thủ công.

## 4. Ngăn code rò rỉ qua URL chuyển tiếp

Một lỗi thường gặp là nhận callback xong rồi chuyển hướng người dùng đến URL tiếp theo bằng cách giữ nguyên query string. Điều này có thể làm code đi qua nhiều hệ thống hơn mức cần thiết.

Ví dụ không an toàn:

```text
/continue?next=https://portal.example.com/home&code=AUTH_CODE
```

Hoặc:

```text
https://portal.example.com/home?code=AUTH_CODE&state=...
```

Code chỉ nên được gửi đến redirect URI đã đăng ký của client. Sau khi nhận callback, client đổi code tại token endpoint và chuyển người dùng đến URL sạch, không mang theo `code`, `state`, token hay verifier.

### 4.1. Dùng redirect URI chính xác

- Đăng ký callback cụ thể với Authorization Server; không dùng wildcard rộng cho domain hoặc đường dẫn.
- So sánh redirect URI theo quy tắc của giao thức và nhà cung cấp; không nhận URI do người dùng tùy ý truyền vào callback.
- Không dùng callback trên domain chia sẻ với bên không tin cậy hoặc nơi người khác có thể tạo nội dung tùy ý.
- Không dùng open redirect để chuyển code từ callback sang domain khác.
- Nếu cần quay lại một trang trong ứng dụng, lưu đường dẫn nội bộ ở trạng thái giao dịch và kiểm tra allowlist; không dùng URL ngoài do người dùng cung cấp.

### 4.2. Không chuyển code qua query của ứng dụng

Sau khi xử lý callback, không nối code vào `returnUrl`, tham số `next`, fragment, deep link hoặc URL của trang đích. Không truyền code qua postMessage cho cửa sổ không được xác thực origin. Không đưa code vào clipboard, notification, analytics event hay thuộc tính HTML.

Nếu callback nằm trong SPA, hãy đọc code và state, xác nhận giao dịch đang chờ rồi thay URL hiện tại bằng đường dẫn sạch trước khi gửi yêu cầu đổi code. Không dùng `pushState` để tạo một mục lịch sử mới vẫn giữ callback URL; cần thay thế mục hiện tại bằng `replaceState` ngay sau khi đã giữ các giá trị cần thiết trong bộ nhớ.

## 5. Giảm rò rỉ qua browser history và Referer

Với response mode `query`, code thường xuất hiện trong thanh địa chỉ sau redirect. Trình duyệt có thể ghi URL đó vào history. Nếu trang callback tải ảnh, script, font hoặc điều hướng sang origin khác trước khi làm sạch URL, URL callback cũng có thể xuất hiện trong `Referer` tùy chính sách trình duyệt.

### 5.1. Làm sạch URL ngay sau callback

Đối với web server, cách thường dùng là xử lý callback phía backend, đổi code ngay và trả redirect (thường là `303 See Other`) đến một đường dẫn sạch. Phản hồi callback không nên render trang có nhiều tài nguyên trước khi chuyển hướng.

Đối với SPA, cần xử lý code càng sớm càng tốt:

1. Đọc `code` và `state` từ URL callback vào bộ nhớ tạm.
2. Kiểm tra `state` với giao dịch đang chờ và lấy `code_verifier` tương ứng.
3. Ngay sau khi đã xác nhận giao dịch và giữ các giá trị cần thiết trong bộ nhớ, gọi `history.replaceState` để xóa query nhạy cảm khỏi URL hiện tại.
4. Gửi code cùng verifier đến token endpoint qua HTTPS.
5. Không lưu code vào `localStorage`, IndexedDB, cookie hoặc state bền vững; không đưa nó vào log hoặc telemetry.
6. Điều hướng ứng dụng đến route sạch và tiếp tục tạo phiên theo kiến trúc.

Ví dụ minh họa việc thay URL sau khi đã kiểm tra state và lấy các giá trị cần thiết từ callback:

```javascript
// Chạy ngay sau khi đã đọc tham số và xác nhận state của giao dịch đang chờ.
const cleanUrl = window.location.pathname;
window.history.replaceState({}, document.title, cleanUrl);
```

Đoạn mã chỉ minh họa thao tác làm sạch URL; nó không thay thế kiểm tra `state`, PKCE, token exchange hoặc xác minh ID token. Ứng dụng cần giữ lại các tham số không nhạy cảm thực sự cần thiết theo thiết kế, thay vì mặc định giữ toàn bộ query string.

### 5.2. Đặt Referrer-Policy cho callback

Trang callback nên gửi header:

```http
Referrer-Policy: no-referrer
```

Header này yêu cầu trình duyệt không gửi URL callback trong `Referer` khi tải tài nguyên hoặc điều hướng. Tuy vậy, không nên dựa riêng vào header này: hãy tránh tải tài nguyên bên thứ ba trên callback và làm sạch URL ngay khi có thể.

Callback nên là trang xử lý tối giản, không chứa analytics, quảng cáo, session replay, widget chat, script ngoài hoặc liên kết tự động mở sang origin khác. Nếu kiến trúc cần nội dung HTML, chỉ tải tài nguyên cùng origin đã được kiểm soát sau khi URL đã sạch.

### 5.3. Cache-Control và nội dung callback

Phản hồi callback không nên được lưu trong cache dùng chung hoặc cache trình duyệt. Có thể dùng các header sau:

```http
Cache-Control: no-store, max-age=0
Pragma: no-cache
Referrer-Policy: no-referrer
```

`no-store` yêu cầu cache không lưu phản hồi. `Pragma: no-cache` hỗ trợ một số thành phần cũ. Các header này không xóa URL đã được ghi vào log hoặc history; chúng chỉ giảm một số dạng lưu trữ phản hồi HTTP.

## 6. Xử lý callback an toàn trên web server

Với web server có backend, nên để backend nhận callback và đổi code tại token endpoint. Trình duyệt chỉ cần nhận cookie phiên ứng dụng sau khi backend xác minh kết quả OIDC và tạo phiên.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web backend
    participant AS as Authorization Server

    B->>W: GET /oauth/callback?code=...&state=...
    W->>W: Tìm giao dịch theo state và phiên trình duyệt
    W->>W: Lấy code_verifier từ trạng thái server-side
    W->>AS: POST /token (code, redirect_uri, code_verifier, client authentication)
    AS-->>W: Token response
    W->>W: Xác minh ID token và tạo phiên cục bộ
    W-->>B: 303 Location: /home (URL sạch)
    Note over W,B: Set cookie phiên Secure, HttpOnly và SameSite phù hợp
```

Quy trình phía backend:

1. Nhận callback qua HTTPS trên redirect URI đã đăng ký.
2. Kiểm tra `state` khớp giao dịch được lưu và liên kết với phiên trình duyệt đã khởi tạo đăng nhập.
3. Lấy `code_verifier` và các tham số cần thiết từ trạng thái giao dịch; không nhận verifier từ query hoặc form do trình duyệt tùy ý gửi.
4. Gửi authorization code đến token endpoint qua back-channel TLS, kèm redirect URI đúng và client authentication nếu client là confidential.
5. Xử lý lỗi mà không ghi code hoặc request body vào log.
6. Nếu dùng OIDC, xác minh ID token đầy đủ trước khi tạo phiên: chữ ký, `iss`, `aud`, `exp`, `nonce` và các điều kiện liên quan.
7. Tạo session identifier mới, đặt cookie bảo mật và trả redirect đến URL nội bộ sạch.

Cookie phiên thường cần `Secure` và `HttpOnly`; chọn `SameSite` theo cách callback được gửi và kiến trúc ứng dụng. Không mặc định một giá trị SameSite phù hợp cho mọi response mode. Cookie phiên cần được xoay vòng sau đăng nhập để tránh session fixation.

Ví dụ phản hồi sau khi hoàn tất callback:

```http
HTTP/1.1 303 See Other
Location: /home
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
Set-Cookie: __Host-app_session=SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

`SESSION_VALUE` trong ví dụ là giá trị phiên ứng dụng, không phải authorization code hoặc access token. Cấu hình cookie phải phù hợp với domain, path và luồng đăng nhập thực tế; tiền tố `__Host-` yêu cầu cookie Secure, Path=/ và không có thuộc tính Domain.

## 7. SPA và native app cần chú ý gì?

### 7.1. Single-Page Application (SPA)

SPA chạy trong trình duyệt nên callback URL và JavaScript có thể tiếp cận cùng một ngữ cảnh. SPA là public client và phải dùng Authorization Code Flow với PKCE; không nhúng `client_secret` vào JavaScript.

- Dùng callback route riêng, không tải analytics hoặc script bên thứ ba trên route này.
- Kiểm tra `state` và lấy đúng verifier của giao dịch trước khi đổi code.
- Đổi code bằng PKCE qua HTTPS tại token endpoint đã cấu hình; nếu dùng BFF thì để BFF nhận callback và thực hiện việc đổi code theo thiết kế đó.
- Làm sạch URL bằng `history.replaceState` ngay sau khi kiểm tra state và lấy các giá trị cần thiết, trước khi thực hiện token exchange.
- Không lưu code trong Web Storage, cookie hoặc dữ liệu telemetry.
- Giảm nguy cơ XSS bằng CSP, kiểm soát dependency và mã hóa đầu ra; mã độc cùng origin có thể đọc dữ liệu giao dịch mà SPA truy cập.
- Cân nhắc Backend for Frontend (BFF) để backend nhận callback và giữ token; trình duyệt chỉ dùng cookie phiên. BFF vẫn cần phòng vệ CSRF và XSS.

PKCE giảm nguy cơ kẻ khác chặn code rồi đổi code mà không có verifier. PKCE không ngăn được XSS hoặc mã độc đang chạy trong cùng ứng dụng lấy code và verifier từ ngữ cảnh trình duyệt.

### 7.2. Native app trên mobile và desktop

Native app là public client vì nhà phát triển không thể giữ một client secret chung bí mật trên thiết bị người dùng. Ứng dụng nên mở external user-agent (thường là trình duyệt hệ thống), dùng Authorization Code Flow với PKCE và nhận callback qua redirect URI phù hợp.

- Ưu tiên app-claimed HTTPS URI đã được hệ điều hành xác minh khi nền tảng hỗ trợ; private-use URI scheme có thể bị ứng dụng khác đăng ký trùng.
- Ràng buộc callback với giao dịch đang chờ bằng `state` và PKCE verifier.
- Không ghi URL deep link hoặc intent chứa code vào log hệ thống, crash report hay analytics.
- Không chuyển code qua ứng dụng trung gian, clipboard, notification hoặc custom URL chuyển tiếp.
- Gửi code cùng verifier đến token endpoint qua HTTPS; lưu token theo kho bảo mật của nền tảng nếu cần duy trì phiên.
- Xử lý callback một lần và từ chối code đến từ giao dịch không tồn tại hoặc đã hết hạn.

Nếu dùng `response_mode=form_post`, native app cần kiểm tra khả năng hỗ trợ của OP và cách nền tảng nhận callback. Không tự giả định mọi ứng dụng mobile có thể nhận form POST theo cùng cách như web server.

### 7.3. Workload và service-to-service

Workload tự động thường dùng Client Credentials hoặc cơ chế workload identity thay vì Authorization Code Flow vì không có người dùng tương tác và callback trình duyệt. Nếu một kiến trúc dịch vụ có thành phần điều phối đăng nhập người dùng, code vẫn phải được bảo vệ tại callback của thành phần đó. Không chuyển authorization code qua message queue, job payload hoặc log để một worker khác đổi sau này.

## 8. Có nên dùng `response_mode=form_post`?

OIDC hỗ trợ response mode `form_post` ở những nhà cung cấp triển khai cơ chế này. Thay vì đưa code vào query string của redirect GET, Authorization Server trả về một HTML form tự submit bằng POST đến redirect URI; code nằm trong form body.

**Lợi ích:** code không xuất hiện trực tiếp trong query string của URL callback, nên giảm nguy cơ lưu trong browser history hoặc được gửi trong `Referer` do URL.

**Giới hạn:** request body có thể bị ghi bởi reverse proxy, WAF, application middleware hoặc APM nếu body logging được bật. Form POST cross-site cũng ảnh hưởng cách cookie `SameSite` được gửi; ứng dụng phải thiết kế state binding và cookie phù hợp. `form_post` không loại bỏ nhu cầu PKCE, kiểm tra `state`, TLS, redaction log và xử lý callback an toàn.

Chỉ sử dụng khi OP và client hỗ trợ, đã kiểm tra tương thích trình duyệt/cookie và đã tắt hoặc redact body logging trên callback. Đây là một biện pháp giảm lộ qua URL, không phải giải pháp duy nhất.

## 9. PKCE, thời hạn ngắn và xác thực client là các lớp bảo vệ

Authorization Server nên tạo code khó đoán, thời hạn ngắn và chỉ dùng một lần; ràng buộc code với client và redirect URI của giao dịch. Client nên dùng PKCE với phương thức `S256` cho Authorization Code Flow, kể cả khi confidential client còn xác thực tại token endpoint.

PKCE hoạt động như sau:

1. Client tạo `code_verifier` ngẫu nhiên và giữ bí mật trong giao dịch.
2. Client tính `code_challenge` từ verifier bằng SHA-256 và gửi challenge trong authorization request.
3. Authorization Server gắn challenge với authorization code.
4. Khi đổi code, client gửi `code_verifier` đến token endpoint.
5. Authorization Server tính lại challenge và chỉ cấp token nếu verifier khớp.

Không ghi verifier vào log hoặc đưa nó vào URL. Nếu verifier bị lộ cùng code, lợi ích chống chặn code của PKCE bị suy giảm. Với confidential client, client authentication vẫn cần thiết; PKCE và client authentication giải quyết các rủi ro khác nhau và bổ sung cho nhau.

## 10. Khi phát hiện authorization code đã bị lộ

Nếu phát hiện code xuất hiện trong log, URL chia sẻ hoặc hệ thống analytics:

1. Xác định issuer, client, callback và khoảng thời gian có thể bị ảnh hưởng; kiểm tra log truy cập và nơi dữ liệu đã được chuyển đến.
2. Hạn chế quyền truy cập log và dữ liệu telemetry có chứa code; áp dụng quy trình xóa hoặc rút ngắn thời gian lưu theo chính sách lưu trữ và điều tra sự cố.
3. Xác định code còn hiệu lực hay đã được đổi. Code hết hạn hoặc đã sử dụng không thể dùng lại; nếu code còn hiệu lực, hủy giao dịch đăng nhập đang chờ hoặc vô hiệu hóa code theo khả năng của Authorization Server.
4. Nếu code đã bị đổi thành token, xử lý như sự cố lộ token: thu hồi refresh/access token theo cơ chế được hỗ trợ, kết thúc phiên liên quan và đánh giá hoạt động API.
5. Kiểm tra liệu `code_verifier`, client credential hoặc session cookie có bị lộ cùng code hay không. Nếu có, mở rộng phạm vi ứng phó tương ứng.
6. Sửa nguồn ghi log, referrer, URL chuyển tiếp hoặc browser callback gây ra rò rỉ; kiểm tra bằng log thử nghiệm đã che dữ liệu.

OAuth token revocation endpoint tiêu chuẩn được thiết kế để thu hồi token, không phải là cơ chế thu hồi authorization code chung cho mọi nhà cung cấp. Authorization code thường được bảo vệ bằng thời hạn ngắn, sử dụng một lần và các ràng buộc giao dịch; nếu nhà cung cấp có khả năng hủy giao dịch/code đang chờ thì dùng theo tài liệu của họ. Nếu không, để code hết hạn và yêu cầu người dùng bắt đầu lại là cách xử lý phù hợp hơn việc cố dùng lại code đã lộ.

## 11. Ví dụ cấu hình và vận hành an toàn

Các nguyên tắc dưới đây có thể chuyển thành yêu cầu triển khai cho nhóm ứng dụng và hạ tầng:

| Thành phần | Yêu cầu |
| --- | --- |
| Authorization Server | Code ngẫu nhiên, ngắn hạn, một lần; ràng buộc client, redirect URI và PKCE; không log code/token response. |
| Redirect URI | HTTPS, đăng ký chính xác, không open redirect; callback tối giản. |
| Reverse proxy/CDN/WAF | Không log query string callback hoặc redact `code`, `state`; tắt body logging nếu dùng `form_post`. |
| Backend | Xử lý callback và token exchange server-side; không log raw request/exception; redirect ngay đến URL sạch. |
| SPA | PKCE S256, kiểm tra state, không tải third-party script ở callback, dùng `replaceState`, cân nhắc BFF. |
| Browser | `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, không để callback URL trong analytics/history sau xử lý. |
| APM/analytics | Loại bỏ URL/query/body nhạy cảm, tắt session replay trên callback, chỉ ghi transaction ID và kết quả. |
| Native app | External user-agent, PKCE, redirect URI đã xác minh, không log deep link hoặc intent chứa code. |

Ví dụ chính sách ghi log cho callback:

```text
Allowed fields:
  event_name
  transaction_id
  client_id
  issuer_id
  callback_result
  error_category
  duration_ms

Never record:
  full_request_url
  query_string
  authorization_code
  state_value
  code_verifier
  token_response
  session_cookie
```

Tên trường và cấu hình cụ thể tùy nền tảng. Điều quan trọng là quy tắc phải được áp dụng đồng nhất tại proxy, ứng dụng, APM, WAF, CDN và công cụ hỗ trợ.

## 12. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Ghi toàn bộ URL callback vào access log | Authorization code và state bị lưu lâu trong hệ thống log. | Bỏ query string hoặc redact tham số nhạy cảm trước khi ghi. |
| Chuyển tiếp nguyên query string đến trang đích | Code bị gửi qua nhiều URL và domain hơn dự kiến. | Đổi code trước, sau đó redirect đến URL sạch. |
| Tải analytics hoặc script ngoài trên callback | URL callback có thể bị gửi trong `Referer`; script bên thứ ba có thể đọc URL. | Callback tối giản, không tải tài nguyên bên thứ ba, đặt `Referrer-Policy: no-referrer`. |
| Không làm sạch URL sau callback | Code còn trong thanh địa chỉ và browser history. | Backend trả redirect sạch hoặc SPA dùng `history.replaceState`. |
| Chỉ dùng PKCE rồi bỏ qua bảo vệ log | Code vẫn có thể bị lưu cùng verifier hoặc bị khai thác trong ngữ cảnh client. | Bảo vệ code, verifier, log, URL và phiên theo nhiều lớp. |
| Dùng `form_post` nhưng vẫn log request body | Code chuyển từ URL sang body nhưng vẫn bị lưu. | Redact body hoặc tắt body logging trên callback. |
| Dùng callback wildcard hoặc open redirect | Code có thể bị chuyển tới endpoint của kẻ tấn công. | Đăng ký URI chính xác và kiểm soát đường dẫn quay lại. |
| Đưa code vào ticket hoặc ảnh chụp màn hình | Credential tạm thời bị chia sẻ với người không cần truy cập. | Che URL và chỉ chia sẻ transaction ID cùng lỗi đã lọc. |
| Lưu code để retry thủ công | Code có thể hết hạn hoặc bị dùng lại; log trở thành nơi lưu credential. | Xử lý lỗi theo giao dịch, yêu cầu bắt đầu lại nếu kết quả đổi code không xác định. |

## 13. Checklist bảo vệ authorization code

**Authorization request và callback**

- [ ] Dùng Authorization Code Flow với PKCE `S256`.
- [ ] Dùng HTTPS và redirect URI đã đăng ký chính xác.
- [ ] Kiểm tra `state` và liên kết callback với phiên/giao dịch đã khởi tạo.
- [ ] Không dùng open redirect hoặc URL quay lại do người dùng tùy ý cung cấp.
- [ ] Đổi code ngay tại token endpoint và không dùng code nhiều lần.

**Log, URL và lịch sử**

- [ ] Proxy, CDN, WAF và ứng dụng không ghi raw query string callback.
- [ ] APM, tracing, analytics và session replay loại bỏ URL, query, body nhạy cảm.
- [ ] Không ghi `code`, `state`, `code_verifier`, token hoặc client credential.
- [ ] Backend redirect đến URL sạch; SPA dùng `history.replaceState` sau xử lý.
- [ ] Callback không tải tài nguyên bên thứ ba; có `Referrer-Policy: no-referrer`.
- [ ] Callback response có `Cache-Control: no-store` và không hiển thị code trong lỗi.

**Token và phiên**

- [ ] `code_verifier` được giữ riêng và không xuất hiện trong front-channel.
- [ ] Confidential client xác thực tại token endpoint theo cấu hình.
- [ ] ID token được xác minh trước khi tạo phiên OIDC.
- [ ] Session identifier được xoay vòng sau đăng nhập; cookie có thuộc tính bảo mật phù hợp.
- [ ] Có quy trình xử lý code/token bị lộ và thu hồi token/phiên nếu code đã được đổi.

Authorization code chỉ nên tồn tại trong đúng giao dịch, đúng callback và đúng thời gian cần thiết để đổi token. Hãy thiết kế đường đi của code từ Authorization Server đến token endpoint, kiểm tra từng nơi có thể ghi hoặc chuyển tiếp URL, rồi xác nhận rằng sau khi đăng nhập thành công không còn log, trang đích hay browser history nào cần giữ code đó.
