# Không lưu thông tin nhạy cảm trực tiếp trong state

Trong OAuth 2.0 và OpenID Connect (OIDC), tham số `state` được client tạo trước khi chuyển người dùng đến authorization server, sau đó nhận lại ở callback. `state` giúp liên kết phản hồi với giao dịch đăng nhập đã khởi tạo và hỗ trợ phòng chống CSRF. Vì giá trị này thường đi qua trình duyệt và có thể xuất hiện trong URL, log hoặc lịch sử điều hướng, client **không nên nhúng thông tin nhạy cảm trực tiếp vào state**.

Một lỗi thiết kế thường gặp là mã hóa JSON thành Base64 rồi đưa vào `state`, ví dụ chứa email, vai trò, địa chỉ quay về, tenant, session ID hoặc thông tin quyền. Base64 chỉ là cách biểu diễn dữ liệu, không phải mã hóa bảo mật. Kể cả khi ký JWT, payload vẫn có thể đọc được nếu không mã hóa; chữ ký chỉ giúp phát hiện thay đổi, không giữ bí mật. Dữ liệu nhạy cảm cần được lưu trong kho giao dịch có kiểm soát truy cập, còn `state` nên là một giá trị ngẫu nhiên, khó đoán và không mang ý nghĩa nghiệp vụ.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, `state`, PKCE và OIDC `nonce` là các cơ chế liên kết và bảo vệ giao dịch có mục đích riêng. Chúng cần được tạo mới cho từng lần đăng nhập, lưu đúng phạm vi và kiểm tra ở đúng thời điểm. Các nguyên tắc dưới đây áp dụng chung cho ứng dụng web, SPA, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## `state` dùng để làm gì?

Client thường tạo một giá trị `state` ngẫu nhiên khi bắt đầu authorization request. Giá trị đó được gửi đến authorization endpoint và authorization server trả lại trong redirect callback nếu giao dịch thành công hoặc có lỗi theo quy tắc áp dụng. Client so sánh state nhận được với giá trị đã lưu để xác định phản hồi có thuộc giao dịch mà client đã khởi tạo hay không.

Ví dụ rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=web-portal&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_OPAQUE_VALUE&
  code_challenge=CHALLENGE_VALUE&
  code_challenge_method=S256
```

Sau khi người dùng xác thực, trình duyệt có thể quay về:

```http
GET /oauth/callback?code=AUTHORIZATION_CODE&state=RANDOM_OPAQUE_VALUE
```

Client chỉ tiếp tục xử lý khi state khớp với một transaction đang chờ, còn hiệu lực và được gắn với đúng trình duyệt/thiết bị hoặc phiên khởi tạo. Nếu state không tồn tại, không khớp, đã dùng hoặc hết hạn, client phải từ chối callback và không đổi authorization code.

`state` là giá trị liên kết giao dịch, không phải access token, ID token, session cookie hay bằng chứng người dùng đã xác thực. Nó không cấp quyền truy cập API và không thay thế việc xác minh token sau khi đổi code.

## Vì sao không đưa dữ liệu nhạy cảm vào state?

Trong Authorization Code Flow, state thường được gửi qua user agent. Tùy response mode và kiến trúc, nó có thể xuất hiện trong query string, request body của callback, lịch sử trình duyệt, log reverse proxy, log ứng dụng, hệ thống phân tích, báo cáo lỗi hoặc ảnh chụp màn hình. URL còn có thể bị truyền trong header referrer nếu trình duyệt điều hướng đến tài nguyên khác mà không có chính sách phù hợp.

Nếu state chứa dữ liệu nhạy cảm, mỗi nơi lưu hoặc quan sát được state có thể trở thành nơi rò rỉ dữ liệu. Một số hậu quả:

- Lộ thông tin định danh như email, số điện thoại, tên hoặc mã khách hàng.
- Lộ thông tin nội bộ như tenant ID, vai trò, quyền, mã hồ sơ hoặc tên tổ chức.
- Lộ session identifier, bearer token, authorization code khác hoặc thông tin xác thực nếu nhà phát triển nhúng nhầm.
- Tiết lộ cấu trúc nội bộ, đường dẫn tài nguyên, workflow hoặc thông tin nghiệp vụ.
- Cho phép kẻ tấn công sửa hoặc phát lại dữ liệu điều hướng nếu ứng dụng tin payload mà không kiểm tra tính toàn vẹn, thời hạn và transaction.

Những cách biểu diễn sau không làm dữ liệu trở nên bí mật:

| Cách đưa dữ liệu vào state | Vấn đề |
| --- | --- |
| JSON thuần | Nội dung có thể đọc trực tiếp. |
| Base64/Base64URL | Chỉ mã hóa biểu diễn, ai có chuỗi đều có thể giải mã. |
| URL encoding | Chỉ phục vụ truyền dữ liệu trong URL, không bảo vệ bí mật. |
| JWT có chữ ký (JWS) | Chữ ký bảo vệ tính toàn vẹn, payload thường vẫn đọc được. |
| Chuỗi đã băm nhưng có dữ liệu đoán được | Dữ liệu đầu vào có thể bị dò bằng từ điển hoặc brute force nếu không có entropy đủ lớn. |
| Chuỗi mã hóa đối xứng | Có thể che nội dung nhưng làm tăng độ phức tạp về khóa, replay, thời hạn và vận hành; không giải quyết nhu cầu vốn chỉ cần một correlation handle. |

Thiết kế tốt nhất thường là giữ state đơn giản và không có ý nghĩa: một chuỗi ngẫu nhiên không chứa thông tin người dùng hoặc quyền. Nếu client cần nhớ dữ liệu để hoàn tất giao dịch, hãy lưu dữ liệu đó trong transaction store hoặc session có kiểm soát truy cập và dùng state làm khóa tra cứu.

## Thiết kế state opaque và transaction store

Một state opaque là giá trị ngẫu nhiên, không thể suy ra danh tính hoặc nội dung nghiệp vụ từ chính chuỗi đó. Client dùng nó để tìm transaction đã lưu trước khi redirect. Có thể tạo state bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), với entropy đủ lớn; mức 128 bit trở lên là lựa chọn thực tế phổ biến cho giá trị chống đoán.

Transaction store có thể lưu các dữ liệu cần thiết cho callback, ví dụ:

| Trường lưu trong transaction | Mục đích |
| --- | --- |
| Hash của `state` hoặc state được bảo vệ | Tìm và xác minh giao dịch tương ứng. |
| Session/browser binding | Gắn giao dịch với phiên hoặc ngữ cảnh đã bắt đầu đăng nhập. |
| `code_verifier` | Dùng đổi authorization code khi PKCE được áp dụng. Đây là dữ liệu nhạy cảm cần bảo vệ. |
| `nonce` | So sánh với claim nonce trong ID token khi dùng OIDC. |
| Issuer/provider identifier | Biết authorization server nào đã được chọn cho giao dịch. |
| Redirect URI đã dùng | Giữ đúng callback đã đăng ký và gửi trong token request theo quy tắc. |
| Return destination | Trang nội bộ cần mở sau đăng nhập; phải được kiểm tra theo allowlist/quy tắc URL an toàn. |
| Thời điểm tạo, thời hạn, trạng thái | Ngăn dùng lại transaction và dọn dữ liệu hết hạn. |

Các trường trên là ví dụ thiết kế, không phải schema bắt buộc. Chỉ lưu thông tin thật sự cần thiết. Không lưu password, access token, refresh token, client secret, private key hoặc dữ liệu hồ sơ không cần thiết trong transaction chỉ để tiện truyền qua callback.

Mô hình xử lý:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant T as Transaction store
    participant AS as Authorization server
    U->>C: Bắt đầu đăng nhập
    C->>C: Tạo state ngẫu nhiên, PKCE verifier và nonce
    C->>T: Lưu transaction có TTL, gắn với phiên hiện tại
    C->>AS: Authorization request với state, challenge và nonce
    AS->>U: Xác thực và consent
    AS-->>C: Callback với code và state
    C->>T: Tra cứu state và kiểm tra binding/trạng thái/TTL
    T-->>C: Transaction hợp lệ, chưa dùng
    C->>T: Consume transaction một lần
    C->>AS: Đổi code với code_verifier
    AS-->>C: Token response
    C->>C: Xác minh ID token và tạo phiên
```

Transaction nên có thời hạn ngắn, tương ứng với thời gian đăng nhập dự kiến. Khi callback được xử lý, client cần consume transaction một lần bằng thao tác nguyên tử hoặc cập nhật có điều kiện. Callback lặp không được tìm thấy transaction đang chờ hoặc không được chuyển transaction đã hoàn tất về trạng thái chờ.

Nếu dùng nhiều instance backend, transaction store phải dùng chung hoặc có cơ chế đồng bộ phù hợp. Một bản ghi chỉ nằm trong RAM của một instance có thể khiến callback được chuyển đến instance khác không tìm thấy transaction; nguy hiểm hơn, hai instance có thể cùng consume transaction nếu thao tác không nguyên tử.

## Luồng khởi tạo và kiểm tra state

Một quy trình tổng quát:

1. Client tạo `state` mới bằng CSPRNG. Không tái sử dụng state của phiên đăng nhập trước hoặc dùng một chuỗi cố định cho mọi người dùng.
2. Client tạo transaction và gắn nó với phiên/trình duyệt đang khởi tạo đăng nhập. Nếu có PKCE, tạo `code_verifier` riêng; nếu dùng OIDC, tạo `nonce` riêng.
3. Client lưu transaction vào session hoặc kho dữ liệu bảo vệ, đặt TTL và trạng thái `PENDING`.
4. Client gửi state cùng authorization request. Không đưa PII, quyền, token, session ID hoặc return URL chưa kiểm tra vào tham số state.
5. Khi callback đến, client tìm transaction theo state nhận được và xác minh state khớp, transaction chưa hết hạn/chưa dùng và binding phù hợp.
6. Client consume transaction một lần trước khi tiếp tục token exchange. Nếu callback không hợp lệ, dừng xử lý và ghi log an toàn.
7. Sau khi hoàn tất hoặc thất bại, xóa state và dữ liệu tạm không còn cần thiết; không giữ transaction vô thời hạn.

Việc kiểm tra state cần thực hiện cả khi authorization server trả `error` thay vì `code`. Nếu người dùng từ chối consent hoặc provider báo lỗi, callback lỗi vẫn phải được liên kết với đúng transaction để tránh một phản hồi không liên quan làm thay đổi phiên ứng dụng.

## Lưu dữ liệu điều hướng ở đâu?

Ứng dụng thường muốn quay người dùng về trang họ đang xem trước khi đăng nhập. Ví dụ, người dùng đang ở `/orders/4821` rồi được chuyển đến provider; sau đăng nhập, ứng dụng quay lại trang đơn hàng. Không nên nhúng URL đó trực tiếp vào state nếu URL có thể chứa mã hồ sơ, bộ lọc, tenant hoặc dữ liệu nhạy cảm.

Thay vào đó, lưu đích quay về trong transaction store và dùng state ngẫu nhiên để tra cứu. Khi nhận callback, ứng dụng lấy destination từ transaction đã được xác minh, sau đó kiểm tra destination:

- Ưu tiên đường dẫn tương đối nội bộ, ví dụ `/orders/4821`.
- Từ chối URL có scheme hoặc host bên ngoài nếu không nằm trong danh sách được phép.
- Chuẩn hóa đường dẫn và kiểm tra tránh `//evil.example`, backslash bất thường, URL mã hóa kép hoặc các dạng có thể vượt qua kiểm tra chuỗi đơn giản.
- Không tin một tham số `return_to` do trình duyệt gửi về nếu nó không được gắn với transaction đã lưu và xác thực.
- Nếu đích không hợp lệ hoặc không còn tồn tại, chuyển đến trang mặc định an toàn.

Điều này giúp tránh open redirect: kẻ tấn công không thể dùng callback hợp lệ để khiến ứng dụng chuyển người dùng đến website giả mạo chỉ bằng cách sửa dữ liệu điều hướng trong state.

Nếu kiến trúc không có transaction store, có thể dùng một định danh opaque có chữ ký hoặc cơ chế bảo vệ khác để tham chiếu dữ liệu. Tuy nhiên, việc ký không làm payload bí mật và không tự ngăn replay. Với nhu cầu correlation đơn giản, một state ngẫu nhiên cùng dữ liệu transaction lưu phía client/server an toàn thường dễ kiểm soát hơn.

## Phân biệt state, PKCE và OIDC nonce

Ba giá trị thường được tạo trong cùng một authorization request nhưng có mục đích khác nhau:

| Giá trị | Vai trò | Lưu và kiểm tra |
| --- | --- | --- |
| `state` | Liên kết callback với transaction do client khởi tạo; hỗ trợ chống CSRF và nhầm lẫn phản hồi. | Client lưu trước redirect, kiểm tra ở callback, consume một lần. Nên là opaque random value. |
| `code_verifier` / `code_challenge` | Ràng buộc việc đổi authorization code với client đã tạo verifier. | Client giữ verifier bí mật theo transaction; authorization server xác minh challenge khi đổi code. |
| `nonce` | Liên kết ID token với yêu cầu OIDC cụ thể, hỗ trợ phát hiện ID token bị phát lại hoặc gắn nhầm. | Client lưu nonce, kiểm tra claim nonce trong ID token sau token exchange. |

PKCE không thay thế state. PKCE bảo vệ code exchange nếu code bị chặn hoặc đánh cắp; state giúp client xác định callback thuộc transaction nào và giảm CSRF/login CSRF. Tương tự, nonce không thay thế state vì nonce được kiểm tra trong ID token, còn state được kiểm tra ở callback trước khi đổi code.

Mỗi giá trị phải mới cho từng transaction. Không dùng state làm nơi chứa code verifier hoặc nonce; lưu chúng như các trường riêng trong transaction store. Không dùng nonce như một khóa phiên hoặc state như access token.

## Rủi ro khi state chứa dữ liệu hoặc có thể bị sửa

Nếu client dùng state dạng JSON như sau:

```json
{
  "email": "user@example.com",
  "tenant": "finance",
  "role": "administrator",
  "return_to": "https://app.example.com/admin",
  "session_id": "session-value"
}
```

thì các trường này có thể bị lộ qua URL/log và có thể bị sửa nếu không có bảo vệ toàn vẹn. Kẻ tấn công có thể thay `return_to` để tạo open redirect, thay tenant hoặc role để kích hoạt lỗi logic nếu ứng dụng tin dữ liệu callback, hoặc dùng session identifier bị lộ để chiếm phiên.

Ngay cả khi payload được ký, client vẫn phải kiểm tra issuer, audience, thời hạn, nonce hoặc transaction binding nếu dùng định dạng token; chữ ký không làm dữ liệu biến mất khỏi URL. Mã hóa payload có thể che nội dung nhưng không tự giải quyết replay, liên kết với browser session, quản lý khóa hay log. Không nên xây một định dạng state phức tạp khi mục đích thực tế chỉ là tìm lại transaction.

Không lưu trực tiếp các loại dữ liệu sau trong state:

- Password, OTP, recovery code, API key, client secret hoặc private key.
- Access token, refresh token, ID token hoặc authorization code.
- Session ID, cookie value hoặc bearer credential.
- Email, số điện thoại, địa chỉ, mã khách hàng, số hồ sơ hoặc thông tin cá nhân nhạy cảm.
- Vai trò, quyền, entitlement, thông tin phân loại bảo mật hoặc dữ liệu nội bộ không cần lộ ra user agent.
- URL điều hướng tùy ý chưa được xác minh, đặc biệt URL chứa query có dữ liệu nhạy cảm.

Nếu cần liên kết với người dùng đã đăng nhập, dùng session hiện có hoặc một tham chiếu transaction được bảo vệ. Không đưa user ID vào state chỉ để callback biết người dùng nào đã bắt đầu đăng nhập; transaction phải được gắn với phiên đúng ở phía lưu trữ.

## Bảo vệ state trước CSRF và replay

State cần khó đoán và được ràng buộc với browser session hoặc transaction context. Một chuỗi ngẫu nhiên nhưng dùng chung cho mọi phiên không đủ bảo vệ. Một state có entropy cao nhưng không được kiểm tra hoặc không được consume một lần cũng không giải quyết được callback giả và replay.

Các biện pháp quan trọng:

1. **Sinh ngẫu nhiên an toàn:** dùng CSPRNG, độ dài đủ lớn; tránh timestamp, counter, email, user ID hoặc chuỗi có thể dự đoán.
2. **Gắn với transaction:** lưu state cùng phiên/browser context đã bắt đầu đăng nhập. Callback phải đến trong đúng ngữ cảnh.
3. **So sánh chính xác:** so khớp toàn bộ giá trị theo cách không vô tình bỏ qua ký tự hoặc chuẩn hóa khác nhau. Nếu lưu hash state, hash giá trị nhận được và so sánh với bản ghi tương ứng.
4. **Dùng một lần:** consume transaction nguyên tử; từ chối callback đã xử lý hoặc hết hạn.
5. **TTL ngắn:** xóa transaction cũ, giới hạn số giao dịch chờ trên mỗi phiên và dọn dữ liệu sau khi hoàn tất.
6. **Kiểm tra issuer/provider:** với nhiều authorization server, gắn transaction với issuer đã chọn; không dùng callback của issuer khác để hoàn tất giao dịch.
7. **Không dựa vào state để xác thực người dùng:** sau token exchange vẫn xác minh ID token hoặc thông tin xác thực theo giao thức.

Cookie dùng để gắn transaction với browser session cũng cần được cấu hình phù hợp. Các thuộc tính `Secure`, `HttpOnly` và `SameSite` cần được lựa chọn theo response mode, luồng điều hướng và khả năng tương thích trình duyệt. Nếu dùng `response_mode=form_post`, hành vi SameSite có thể khác callback GET; hãy kiểm thử trong các trình duyệt mục tiêu và bảo vệ CSRF theo kiến trúc thực tế. Không nới lỏng cookie một cách tùy tiện chỉ để làm callback chạy được.

## Áp dụng cho web có backend, SPA và mobile

| Loại ứng dụng | Nơi lưu state và transaction | Điểm cần chú ý |
| --- | --- | --- |
| **Web có backend** | Lưu transaction phía server, gắn với session cookie của trình duyệt; state chỉ là random handle. | Cookie phiên cần thuộc tính bảo mật; transaction dùng một lần; không ghi callback query vào log; validate return destination. |
| **SPA** | Lưu transaction tạm trong ngữ cảnh trình duyệt phù hợp, thường gắn theo tab hoặc phiên; chỉ lưu dữ liệu cần thiết. | JavaScript có thể bị ảnh hưởng bởi XSS; tránh lưu token và dữ liệu nhạy cảm bền vững; xử lý callback lặp; làm sạch URL sau khi đọc tham số. |
| **Mobile native** | Lưu transaction trong bộ nhớ hoặc kho cục bộ phù hợp, gắn với lần mở trình duyệt hệ thống. | Dùng Authorization Code + PKCE; kiểm tra deep link/universal link; không đặt PII hoặc secret vào callback URI/state; deduplicate callback. |
| **Dịch vụ/backend trung gian** | Transaction store dùng chung, có TTL và cập nhật nguyên tử giữa các worker. | Không dựa vào RAM của một instance; bảo vệ verifier/nonce; chống queue redelivery và callback lặp. |

Với web có backend, browser thường chỉ cần cookie phiên và state opaque. Backend có thể lưu `code_verifier`, nonce, issuer và return destination trong transaction store. Với SPA, nếu dữ liệu transaction nằm trong browser storage thì cần cân nhắc XSS và không lưu access/refresh token vào nơi JavaScript có thể đọc nếu có lựa chọn kiến trúc an toàn hơn như Backend-for-Frontend. Với mobile, dùng trình duyệt hệ thống và liên kết callback đã đăng ký; state không nên chứa mã người dùng hoặc thông tin tài khoản.

## Ví dụ: lưu destination an toàn phía server

Giả sử người dùng đang xem `/orders/4821` rồi chọn đăng nhập. Backend tạo state ngẫu nhiên và lưu transaction:

```json
{
  "state_hash": "HASH_OF_RANDOM_STATE",
  "browser_session_ref": "SERVER_SIDE_SESSION_REFERENCE",
  "code_verifier": "PROTECTED_PKCE_VERIFIER",
  "nonce": "RANDOM_OIDC_NONCE",
  "issuer": "https://id.example.com",
  "redirect_uri": "https://app.example.com/oauth/callback",
  "return_path": "/orders/4821",
  "status": "PENDING",
  "expires_at": "SHORT_TRANSACTION_TTL"
}
```

Các giá trị minh họa trên được lưu trong kho server-side được kiểm soát truy cập; chúng không được ghép thành payload của state. Backend chuyển trình duyệt đến authorization endpoint với state ngẫu nhiên tương ứng, PKCE challenge và nonce. Khi callback về, backend tìm bản ghi theo hash state, kiểm tra browser session reference, issuer, thời hạn và trạng thái, rồi consume transaction. Sau khi đổi code và xác minh ID token, backend tạo phiên ứng dụng và điều hướng về `/orders/4821` đã được lưu và kiểm tra.

Nếu callback chứa state khác hoặc transaction đã dùng, backend dừng xử lý. Nếu `return_path` bị thay bằng `https://evil.example`, backend không lấy URL từ callback mà chỉ dùng destination đã lưu và xác minh theo quy tắc đường dẫn nội bộ. Nhờ đó state không tiết lộ dữ liệu người dùng và cũng không trở thành công cụ chuyển hướng mở.

## Logging, telemetry và làm sạch callback

Ngay cả khi state không chứa PII, vẫn cần xem nó là giá trị transaction không nên ghi tràn lan. Kẻ tấn công có thể dùng state để dò giao dịch đang chờ nếu log bị lộ, hoặc kết hợp với code/cookie bị đánh cắp để khai thác callback.

- Tắt hoặc che query string của callback trong access log, reverse proxy, CDN, analytics và error tracking.
- Không ghi `state`, `code`, `code_verifier`, nonce, access token, refresh token hoặc cookie value ở dạng rõ vào log.
- Dùng correlation ID nội bộ riêng cho log thay vì sao chép nguyên state từ URL.
- Sau khi xử lý callback, chuyển hướng sang URL sạch không chứa state/code; đặt chính sách referrer phù hợp.
- Không gửi callback URL đầy đủ đến công cụ phân tích bên thứ ba hoặc báo cáo lỗi tự động.
- Giới hạn quyền đọc transaction store và thời gian lưu; xóa bản ghi sau khi hoàn tất hoặc hết hạn.

Log vẫn có thể ghi kết quả kiểm tra như `state_match=true`, transaction age, issuer alias đã cấu hình và correlation ID không nhạy cảm. Mục tiêu là hỗ trợ điều tra mà không lưu lại credential hoặc dữ liệu có thể liên kết trực tiếp với người dùng.

## Kiểm thử và xử lý lỗi

Client nên kiểm thử state ở các trường hợp bình thường và bất thường:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Callback có state đúng, transaction còn hạn và chưa dùng | Tiếp tục token exchange sau khi consume transaction. |
| Callback không có state khi client đã gửi state | Từ chối callback, không đổi code. |
| State không khớp | Từ chối callback và ghi log an toàn. |
| State hợp lệ nhưng thuộc browser session khác | Từ chối callback hoặc yêu cầu bắt đầu giao dịch mới. |
| State đã dùng hoặc transaction đã hoàn tất | Không xử lý lại và không gửi token request lần nữa. |
| Transaction hết hạn | Dọn dữ liệu tạm và yêu cầu đăng nhập lại nếu cần. |
| Callback trả `error` với state hợp lệ | Liên kết lỗi với transaction và kết thúc giao dịch đúng cách. |
| Callback trả `error` với state sai | Từ chối phản hồi; không để phản hồi giả thay đổi trạng thái phiên. |
| State chứa JSON/PII do client cũ tạo | Không tin payload; chuyển sang thiết kế opaque và dọn dữ liệu cũ theo kế hoạch. |
| Return destination là URL ngoài allowlist | Bỏ destination và chuyển về trang mặc định an toàn. |
| Hai callback cùng đến một lúc | Chỉ một callback consume transaction thành công. |

Khi state không hợp lệ, không cố đoán transaction dựa vào email, user ID hoặc thông tin trong URL. Không bỏ qua kiểm tra để “giúp người dùng đăng nhập được”. Hãy dừng giao dịch, xóa dữ liệu tạm phù hợp và cho phép người dùng bắt đầu authorization request mới.

## Những lỗi thiết kế thường gặp

- **Đưa JSON hoặc PII trực tiếp vào state.** Dữ liệu có thể lộ qua URL, log và lịch sử trình duyệt. Dùng state ngẫu nhiên opaque và lưu dữ liệu cần thiết trong transaction store.
- **Nghĩ Base64 là mã hóa.** Base64 có thể giải mã công khai; không dùng nó để che thông tin.
- **Nghĩ chữ ký JWT giữ payload bí mật.** JWS bảo vệ tính toàn vẹn nhưng payload vẫn đọc được. Không đặt dữ liệu nhạy cảm trong payload state.
- **Dùng state làm nơi chứa return URL tùy ý.** Có thể tạo open redirect. Lưu destination phía server và chỉ chấp nhận đường dẫn nội bộ/allowlist.
- **Dùng state cố định hoặc có thể đoán.** Kẻ tấn công có thể giả mạo hoặc liên kết phản hồi sai. Sinh state mới bằng CSPRNG cho mỗi transaction.
- **Không gắn state với phiên khởi tạo.** Một state đúng nhưng đến từ browser/session khác vẫn có thể gây nhầm lẫn hoặc login CSRF. Kiểm tra transaction binding.
- **Không consume state một lần.** Callback lặp có thể đổi code nhiều lần hoặc tạo phiên không nhất quán. Dùng trạng thái và thao tác nguyên tử.
- **Coi state thay thế PKCE hoặc nonce.** Ba cơ chế giải quyết các rủi ro khác nhau; triển khai đầy đủ theo luồng OAuth/OIDC.
- **Ghi state và callback URL vào log.** Che query string và dùng correlation ID riêng.
- **Lưu transaction vô thời hạn.** Đặt TTL, giới hạn số lượng giao dịch chờ và xóa dữ liệu sau khi hoàn tất.

Thiết kế an toàn là tạo một state ngẫu nhiên, khó đoán và không chứa dữ liệu nghiệp vụ; lưu thông tin cần thiết như verifier, nonce, issuer và destination trong transaction store có kiểm soát; gắn transaction với đúng phiên; kiểm tra và consume state một lần ở callback; đồng thời không ghi giá trị nhạy cảm vào log. Cách làm này giữ đúng vai trò của state trong OAuth/OIDC, giảm rò rỉ dữ liệu và giúp luồng đăng nhập ổn định trên web, SPA, mobile và các dịch vụ trung gian.
