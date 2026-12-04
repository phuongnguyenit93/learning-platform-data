# User agent, trình duyệt và kênh giao tiếp phía sau

## Mục tiêu bài học

Sau bài học, người học có thể mô tả vai trò của user agent trong một luồng OAuth 2.0/OpenID Connect (OIDC), phân biệt giao tiếp qua trình duyệt (front-channel) với giao tiếp trực tiếp giữa các thành phần phía máy chủ (back-channel), lần theo đường đi của authorization code và token, và xác định dữ liệu nào có thể đi qua trình duyệt cũng như cách bảo vệ từng kênh.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module tập trung vào bảo mật định danh và quản lý quyền truy cập: OAuth 2.0 cho ủy quyền, OIDC cho xác thực, authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cùng các biện pháp phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc hệ thống, áp dụng độc lập với ngôn ngữ lập trình hoặc framework.

## User agent là ai trong luồng OAuth/OIDC?

**User agent** là phần mềm đại diện cho người dùng khi tương tác với các hệ thống. Trong luồng OAuth/OIDC phổ biến, user agent thường là trình duyệt web. Trên điện thoại, đó thường là trình duyệt hệ thống được ứng dụng mobile mở để người dùng đăng nhập. User agent hiển thị trang đăng nhập và consent của nhà cung cấp danh tính, điều hướng đến ứng dụng sau khi hoàn tất, và chuyển các thông điệp giữa các trang theo yêu cầu của giao thức.

User agent không đồng nghĩa với client. Đây là hai vai trò logic khác nhau:

- **User agent:** môi trường tương tác với người dùng và thực hiện điều hướng, thường là trình duyệt.
- **Client:** ứng dụng muốn đăng nhập người dùng hoặc xin quyền truy cập tài nguyên. Client có thể là ứng dụng web có backend, SPA chạy trong trình duyệt, ứng dụng mobile hoặc dịch vụ.
- **Authorization server:** xử lý yêu cầu cấp quyền, xác thực người dùng, thu thập consent và phát hành authorization code hoặc token. Trong OIDC, nhà cung cấp này thường được gọi là OpenID Provider (OP).
- **Resource server:** API bảo vệ dữ liệu và kiểm tra access token trước khi thực hiện yêu cầu.
- **Resource owner:** người dùng có quyền quyết định việc cấp quyền đối với tài nguyên.

Trong SPA, mã client chạy trong trình duyệt nên user agent cũng là môi trường thực thi của client. Trong ứng dụng web có backend, trình duyệt chỉ là môi trường tương tác; backend mới thực hiện phần lớn công việc của client và giữ token. Vì thế, khi phân tích một luồng, cần xác định vai trò và nơi chạy mã, không chỉ nhìn tên thiết bị hoặc phần mềm.

## Hai kênh giao tiếp chính

OAuth/OIDC thường dùng hai đường giao tiếp bổ trợ nhau. Tên gọi mô tả đường đi của thông điệp và thành phần gửi nhận, không đơn thuần mô tả HTTP được dùng hay không.

### Front-channel: thông qua user agent

Front-channel là giao tiếp được chuyển qua user agent. Client điều hướng trình duyệt đến authorization endpoint; authorization server hiển thị giao diện đăng nhập và consent; sau đó trình duyệt được chuyển hướng về redirect URI của client cùng phản hồi của giao thức.

Một số đặc điểm:

- Người dùng có thể nhìn thấy quá trình điều hướng và tương tác với trang của authorization server.
- Trình duyệt là bên vận chuyển thông điệp giữa các trang. URL, cookie, lịch sử duyệt web, tiện ích mở rộng, mã JavaScript và thiết lập trình duyệt có thể ảnh hưởng đến dữ liệu xuất hiện hoặc được xử lý.
- Phản hồi authorization code thường quay về callback của client qua điều hướng trình duyệt. Code là dữ liệu nhạy cảm dù thời hạn ngắn và chỉ dùng một lần.
- Front-channel phù hợp để yêu cầu đăng nhập và consent vì cần tương tác trực tiếp với người dùng. Không nên dùng nó để vận chuyển access token hoặc refresh token trong URL.

### Back-channel: giao tiếp trực tiếp giữa các thành phần

Back-channel là giao tiếp trực tiếp giữa client, authorization server và resource server qua các kết nối mạng của chúng, không cần trình duyệt làm trung gian điều hướng. Ví dụ phổ biến là backend gửi authorization code đến token endpoint để đổi token; backend gọi API bằng access token; hoặc resource server kiểm tra token qua introspection endpoint.

Một số đặc điểm:

- Người dùng thường không nhìn thấy các yêu cầu này trong giao diện trình duyệt.
- Với ứng dụng web có backend, kết nối thường đi từ máy chủ client đến token endpoint hoặc API qua HTTPS.
- Các bên có thể xác thực client ở token endpoint nếu client là confidential client và giao thức/nhà cung cấp yêu cầu.
- Back-channel không tự động an toàn chỉ vì nó ở phía máy chủ. Cần xác minh TLS, danh tính máy chủ, quyền truy cập mạng, thông tin xác thực client và cách lưu token.

Trong SPA, yêu cầu đến token endpoint có thể được gửi bằng `fetch` hoặc XHR từ mã chạy trong trình duyệt. Đây không phải điều hướng front-channel như redirect, nhưng phản hồi token vẫn được trả về môi trường trình duyệt và có thể truy cập bởi mã JavaScript của ứng dụng. Vì vậy SPA là public client và không thể giữ client secret an toàn. Cần phân biệt loại giao tiếp với mức độ tin cậy của nơi thực thi.

## Theo dõi đường đi của Authorization Code Flow

Authorization Code Flow với PKCE minh họa rõ cách hai kênh phối hợp. Sơ đồ dưới đây mô tả một ứng dụng web có backend; với SPA, bước đổi code được thực hiện từ trình duyệt và có các giới hạn bảo mật khác.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as User agent / Trình duyệt
    participant C as Client backend
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>B: Chọn đăng nhập hoặc kết nối tài khoản
    B->>C: Mở điểm bắt đầu đăng nhập
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C-->>B: Redirect đến authorization endpoint (front-channel)
    B->>AS: Yêu cầu authorize kèm scope, state, challenge
    AS->>U: Hiển thị đăng nhập và consent
    U->>AS: Xác thực và quyết định cấp quyền
    AS-->>B: Redirect về callback với authorization code, state
    B->>C: Gửi phản hồi đến callback (front-channel)
    C->>C: Kiểm tra state
    C->>AS: Gửi code và code_verifier đến token endpoint (back-channel)
    AS->>C: Trả access token và ID token nếu là OIDC
    C->>API: Gọi API với access token (back-channel)
    API->>C: Trả dữ liệu được phép
    C-->>B: Trả trang ứng dụng và cookie phiên
```

Các giai đoạn và dữ liệu đi qua từng kênh:

1. **Bắt đầu đăng nhập.** Người dùng chọn đăng nhập hoặc kết nối tài khoản. Client tạo `state` ngẫu nhiên để liên kết phản hồi với yêu cầu đã bắt đầu; nếu dùng OIDC, client tạo thêm `nonce`; với PKCE, client tạo `code_verifier` và tính `code_challenge` (thường dùng `S256`). Các giá trị này cần được gắn với giao dịch đăng nhập cụ thể.
2. **Yêu cầu authorize qua trình duyệt.** Client điều hướng user agent đến authorization endpoint với các tham số như `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state` và `code_challenge`. Với OIDC, yêu cầu có scope `openid` và thường có `nonce`. Đây là front-channel.
3. **Xác thực và consent.** Authorization server hiển thị trang của nhà cung cấp. Người dùng xác thực tại đó và xem các quyền được yêu cầu. Mật khẩu, passkey hoặc yếu tố MFA được gửi trực tiếp đến nhà cung cấp; client không nhận mật khẩu.
4. **Trả authorization code qua callback.** Sau khi cấp quyền, authorization server chuyển trình duyệt về `redirect_uri` đã đăng ký với `code` và `state`. Client kiểm tra `state` khớp với giao dịch đang chờ. Callback phải xử lý phản hồi an toàn, tránh ghi toàn bộ URL hoặc tham số nhạy cảm vào log.
5. **Đổi code ở token endpoint.** Với ứng dụng web có backend, client backend gửi code, `code_verifier` và các thông tin cần thiết đến token endpoint qua back-channel HTTPS. Authorization server xác minh code, client theo phương thức xác thực đã đăng ký (nếu có), redirect URI và PKCE trước khi phát hành token.
6. **Gọi API.** Client gửi access token đến resource server theo cơ chế API yêu cầu, thường qua HTTPS. Resource server xác minh token, audience, thời hạn và quyền trước khi trả dữ liệu. Đây là back-channel khi backend thực hiện yêu cầu.
7. **Tạo phiên ứng dụng.** Backend có thể tạo phiên riêng và gửi cookie phiên cho trình duyệt. Cookie phiên đại diện cho phiên của ứng dụng; nó không phải access token và cũng không phải ID token.

```text
Front-channel:
  Client -- redirect authorize --> Browser --> Authorization Server
  Authorization Server -- redirect callback + code/state --> Browser --> Client

Back-channel (mô hình web có backend):
  Client backend -- code + code_verifier --> Token endpoint
  Client backend -- access token --> Resource server / API
```

Authorization code được phép xuất hiện trong phản hồi callback theo thiết kế của Authorization Code Flow. Access token và refresh token không nên được đặt trong query string hoặc fragment của URL. PKCE giảm nguy cơ kẻ khác lấy được code rồi đổi thành token: người đổi code phải có `code_verifier` tương ứng với challenge đã gửi ở bước authorize.

## Trình duyệt có thể nhìn thấy những gì?

Trong luồng code, trình duyệt thường thấy URL điều hướng đến authorization endpoint và URL callback có authorization code cùng state. Trình duyệt cũng lưu cookie của các domain liên quan theo chính sách cookie, và có thể hiển thị nội dung trang đăng nhập hoặc consent. Với SPA, mã JavaScript trong trình duyệt có thể nhận token từ phản hồi token endpoint. Với web có backend, trình duyệt thường chỉ nhận cookie phiên của ứng dụng; token được giữ ở phía backend.

Các dữ liệu có mức nhạy cảm khác nhau:

| Dữ liệu | Có thể xuất hiện ở trình duyệt? | Cách xử lý |
|---|---|---|
| `state` | Có, trong yêu cầu authorize và phản hồi callback. | Dùng giá trị khó đoán, gắn với phiên/giao dịch và xác minh chính xác khi callback quay về. |
| `nonce` | Có trong yêu cầu OIDC; giá trị tương ứng xuất hiện trong ID token. | Liên kết ID token với yêu cầu đăng nhập và kiểm tra giá trị khi xác minh token. |
| Authorization code | Có trong callback của Authorization Code Flow. | Code ngắn hạn, chỉ dùng một lần; dùng PKCE, redirect URI chính xác, kiểm tra state và tránh ghi log hoặc làm lộ code. |
| Access token | Có thể có trong môi trường JavaScript của SPA; thường không cần xuất hiện trong trình duyệt nếu backend giữ token. | Xem là bí mật bearer; hạn chế nơi lưu, thời gian tồn tại và quyền; không đưa vào URL hoặc log. |
| ID token | Có thể được SPA nhận; backend có thể nhận và giữ ở phía máy chủ. | Client OIDC phải xác minh chữ ký và các claim cần thiết trước khi dùng thông tin xác thực. Không dùng ID token để gọi API. |
| Refresh token | Có thể được cấp cho một số client theo chính sách; nếu SPA nhận thì rủi ro khi JavaScript bị xâm nhập tăng cao. | Bảo vệ chặt, dùng rotation/phát hiện tái sử dụng nếu hỗ trợ; chỉ cấp cho client và tình huống phù hợp. |
| Cookie phiên | Có, được trình duyệt gửi theo domain, path và chính sách cookie. | Với phiên web, cân nhắc `Secure`, `HttpOnly`, `SameSite`, thời hạn hợp lý và biện pháp chống CSRF. |

Trình duyệt không phải kho bí mật đáng tin cậy tuyệt đối. Mã độc trong tiện ích mở rộng, XSS, thiết bị dùng chung, lịch sử duyệt web, log proxy hoặc cấu hình sai có thể làm lộ dữ liệu. Đặc biệt, nếu access token có thể đọc được từ JavaScript, XSS có thể lấy token và sử dụng nó ngoài ứng dụng trong thời hạn token còn hiệu lực.

## Khác biệt giữa web backend, SPA và mobile

| Kiểu ứng dụng | Vai trò của user agent | Nơi thực hiện đổi code và giữ token | Ranh giới bảo mật chính |
|---|---|---|---|
| Web có backend | Trình duyệt điều hướng đến nhà cung cấp và quay về callback của backend. | Backend đổi code và giữ access/refresh token; trình duyệt thường chỉ giữ cookie phiên. | Bảo vệ backend, callback, cookie phiên, CSRF và token phía máy chủ. |
| SPA | Trình duyệt vừa hiển thị giao diện vừa chạy mã client. | JavaScript thực hiện yêu cầu token endpoint; token được trả về môi trường trình duyệt. | SPA là public client; dùng PKCE, không nhúng client secret, giảm rủi ro XSS và bảo vệ token. |
| Mobile | Ứng dụng mở trình duyệt hệ thống để người dùng xác thực rồi nhận callback về ứng dụng. | Ứng dụng mobile thực hiện đổi code bằng PKCE qua kết nối HTTPS và lưu token theo khả năng bảo vệ của hệ điều hành. | Dùng trình duyệt hệ thống, đăng ký redirect URI an toàn, bảo vệ vùng lưu trữ và không dựa vào client secret nhúng trong binary. |

Ứng dụng web có backend có thể dùng mô hình Backend for Frontend (BFF): trình duyệt chỉ tương tác với BFF bằng cookie phiên; BFF thực hiện các thao tác OAuth và gọi API ở phía máy chủ. Cách này giảm việc để access token tiếp xúc với JavaScript của trình duyệt, nhưng vẫn cần bảo vệ cookie, chống CSRF và kiểm soát các endpoint của BFF.

Ứng dụng mobile nên dùng trình duyệt hệ thống hoặc user agent bên ngoài được nền tảng khuyến nghị. Việc nhúng trang đăng nhập vào một webview do ứng dụng tự kiểm soát có thể khiến người dùng khó xác minh họ đang đăng nhập với nhà cung cấp thật, đồng thời làm yếu ranh giới giữa ứng dụng và trang xác thực.

## Bảo vệ front-channel

- **Đăng ký và so khớp redirect URI nghiêm ngặt.** Authorization server chỉ chuyển hướng về địa chỉ callback được đăng ký hợp lệ. Không xây dựng redirect URI từ đầu vào không tin cậy và không cho phép open redirect trên domain callback.
- **Dùng `state` để liên kết giao dịch.** Tạo giá trị khó đoán, lưu theo phiên đăng nhập và từ chối phản hồi có state không khớp. Đây là biện pháp quan trọng để chống giả mạo yêu cầu và nhầm lẫn phản hồi.
- **Dùng PKCE với Authorization Code Flow.** Tạo verifier ngẫu nhiên, dùng challenge `S256` và kiểm tra verifier khi đổi code. PKCE cần được áp dụng cho public client và là biện pháp bảo vệ hữu ích cho nhiều loại client.
- **Dùng `nonce` trong OIDC.** Kiểm tra nonce trong ID token với giá trị đã gắn vào yêu cầu ban đầu để phát hiện token được phát lại hoặc gắn sai giao dịch.
- **Giảm rò rỉ qua URL.** Không đặt access token hoặc refresh token trong query/fragment. Với callback có authorization code, hạn chế ghi URL đầy đủ vào log; chuyển nhanh khỏi URL chứa code sau khi xử lý nếu phù hợp; cấu hình `Referrer-Policy` chặt chẽ và tránh tải tài nguyên bên thứ ba không cần thiết trên trang callback.
- **Dùng HTTPS và cookie phù hợp.** Bảo vệ mọi endpoint và redirect bằng HTTPS. Cookie phiên nên có `Secure`, `HttpOnly` và `SameSite` phù hợp với luồng điều hướng; kiểm tra ảnh hưởng của chính sách cookie đến callback và đăng nhập.
- **Chống XSS và CSRF.** Mã JavaScript có thể đọc dữ liệu mà ứng dụng để lộ cho nó; áp dụng encoding, Content Security Policy và kiểm soát script theo kiến trúc. Với thao tác dựa trên cookie, triển khai biện pháp chống CSRF tương ứng.

## Bảo vệ back-channel

- **Bảo vệ kết nối.** Dùng HTTPS với xác minh chứng thư máy chủ; quản lý DNS, proxy, network policy và cấu hình TLS phù hợp. Không tắt xác minh chứng thư để khắc phục lỗi kết nối.
- **Xác thực client đúng loại.** Confidential client có thể xác thực tại token endpoint bằng phương thức được đăng ký, chẳng hạn client secret hoặc cơ chế khóa bất đối xứng. Public client không thể giữ bí mật tĩnh; không nhúng client secret vào SPA hoặc ứng dụng mobile.
- **Kiểm tra đầy đủ khi đổi code.** Gửi đúng `redirect_uri` khi được yêu cầu, dùng code một lần và gửi đúng `code_verifier`. Không thử lại vô hạn hoặc bỏ qua lỗi xác minh khi token endpoint từ chối yêu cầu.
- **Xác minh token tại nơi sử dụng.** Resource server kiểm tra chữ ký và khóa tin cậy nếu token là JWT; kiểm tra `iss`, `aud`, `exp`, thuật toán được phép và quyền. Với opaque token, dùng introspection hoặc cơ chế do authorization server cung cấp. Client OIDC cũng phải xác minh ID token trước khi dùng claim xác thực.
- **Giữ token ngoài log và kho không an toàn.** Không ghi authorization code, access token, refresh token hoặc client secret vào log, trace, URL, báo cáo lỗi hay dữ liệu phân tích. Hạn chế quyền truy cập kho token và mã hóa dữ liệu lưu trữ theo mô hình đe dọa.
- **Giới hạn quyền và vòng đời.** Yêu cầu scope tối thiểu, giới hạn audience, đặt thời hạn token phù hợp, áp dụng refresh token rotation hoặc sender-constrained token khi hệ thống hỗ trợ và có lý do phù hợp.
- **Giám sát và thu hồi.** Theo dõi sự kiện cấp, làm mới, từ chối và thu hồi quyền mà không ghi bí mật. Khi phát hiện token bị lộ, thu hồi grant/token phù hợp, kết thúc phiên liên quan và điều tra phạm vi ảnh hưởng.

## Các giao tiếp back-channel thường gặp

Ngoài việc đổi authorization code, hệ thống OAuth/OIDC còn có các giao tiếp trực tiếp khác:

| Giao tiếp | Bên gọi và bên nhận | Mục đích |
|---|---|---|
| Token endpoint | Client đến authorization server | Đổi authorization code, làm mới access token bằng refresh token hoặc thực hiện grant phù hợp. |
| Resource API | Client đến resource server | Truy cập tài nguyên bằng access token. |
| Token introspection | Resource server hoặc bên được phép đến authorization server | Kiểm tra trạng thái và thông tin của opaque token hoặc token theo cấu hình hệ thống. |
| Token revocation | Client đến authorization server | Yêu cầu thu hồi token theo khả năng và chính sách của nhà cung cấp. |
| UserInfo endpoint | OIDC client đến OpenID Provider | Lấy claim về người dùng bằng access token có quyền phù hợp. |
| JWKS endpoint | Client hoặc resource server lấy khóa công khai từ nhà cung cấp | Lấy khóa dùng để xác minh chữ ký token; cần tin cậy issuer và quản lý cache/luân chuyển khóa đúng cách. |

Một số endpoint có thể được truy cập bằng trình duyệt trong các kiến trúc cụ thể, nhưng trong mô hình web có backend, các giao tiếp này thường được thực hiện từ backend hoặc dịch vụ. Không được giả định mọi request đến một endpoint đều là back-channel: hãy xem thành phần nào thực sự gửi request và nơi phản hồi được xử lý.

## Ví dụ thực tế: đăng nhập và gọi API hồ sơ

Một ứng dụng web có backend cho phép người dùng đăng nhập bằng nhà cung cấp OIDC và xem hồ sơ của họ.

1. Người dùng chọn “Đăng nhập”. Trình duyệt mở authorization endpoint của nhà cung cấp. Người dùng nhập thông tin xác thực tại nhà cung cấp và chấp thuận scope cần thiết.
2. Nhà cung cấp chuyển trình duyệt về callback của ứng dụng cùng authorization code và state. Backend kiểm tra state và xử lý code.
3. Backend gửi code và PKCE verifier đến token endpoint qua HTTPS. Nhà cung cấp trả ID token và access token. Backend xác minh ID token, bao gồm chữ ký, issuer, audience, thời hạn và nonce theo yêu cầu OIDC.
4. Backend tạo phiên ứng dụng và gửi cookie phiên có thuộc tính bảo vệ cho trình duyệt. Trình duyệt không cần nhận access token để hiển thị trang hồ sơ.
5. Khi người dùng mở trang hồ sơ, trình duyệt gửi cookie phiên đến backend. Backend xác định phiên, dùng access token để gọi resource API ở back-channel và trả dữ liệu phù hợp cho trình duyệt.

Trong thiết kế này, cookie phiên là phương tiện trình duyệt chứng minh phiên với ứng dụng; access token là thông tin ủy quyền backend dùng khi gọi API; ID token là bằng chứng xác thực mà backend xác minh trong OIDC. Mỗi dữ liệu phục vụ một vai trò khác nhau và được xử lý tại ranh giới phù hợp.

## Những hiểu lầm thường gặp

**“Trình duyệt chỉ chuyển trang nên không có rủi ro bảo mật.”** Không đúng. Trình duyệt có thể hiển thị authorization code trong URL callback, giữ cookie và chạy JavaScript. XSS, extension độc hại, log URL và thiết bị dùng chung có thể làm lộ dữ liệu.

**“Back-channel luôn an toàn vì request chạy trên máy chủ.”** Không đúng. Kết nối máy chủ vẫn có thể bị nghe lén, giả mạo endpoint, lộ qua log hoặc bị truy cập bởi tài khoản dịch vụ quá quyền. Cần xác minh TLS, danh tính bên nhận, thông tin xác thực và quyền truy cập.

**“SPA có thể giấu client secret trong mã đã minify.”** Không đúng. Người dùng có thể tải và phân tích mã phía trình duyệt. SPA là public client và cần PKCE cùng biện pháp bảo vệ phù hợp, không dựa vào client secret nhúng trong bundle.

**“Nếu token endpoint được gọi bằng HTTPS thì token có thể lưu ở bất cứ đâu.”** Không đúng. HTTPS bảo vệ dữ liệu trên đường truyền; token vẫn có thể bị lộ qua XSS, storage, log, ảnh chụp lỗi hoặc quyền truy cập máy chủ.

**“Cookie phiên và access token là một loại thông tin xác thực.”** Không đúng. Cookie phiên thường đại diện cho phiên của ứng dụng; access token cấp quyền truy cập API; ID token mang thông tin xác thực OIDC cho client. Không nên dùng thay thế lẫn nhau.

## Tự kiểm tra

1. User agent khác client ở điểm nào? Trong SPA, vì sao hai vai trò có thể cùng nằm trong trình duyệt nhưng vẫn cần được phân biệt?
2. Authorization request và authorization response đi qua front-channel như thế nào?
3. Trong web có backend, vì sao bước đổi authorization code thường được thực hiện qua back-channel? PKCE bảo vệ bước này ra sao?
4. Những rủi ro nào xuất hiện nếu access token hoặc refresh token được đặt trong URL?
5. Vì sao HTTPS không đủ để bảo vệ token nếu ứng dụng có lỗ hổng XSS hoặc ghi token vào log?
6. Hãy mô tả cách trình duyệt dùng cookie phiên trong khi backend dùng access token để gọi API.

Khi đọc một sơ đồ OAuth/OIDC, hãy đánh dấu từng mũi tên là điều hướng qua user agent hay kết nối trực tiếp giữa các thành phần. Sau đó xác định ai có thể đọc phản hồi, dữ liệu nhạy cảm nào đi qua kênh đó và bên nhận cần kiểm tra điều gì. Cách lần theo luồng này giúp tìm đúng ranh giới cần bảo vệ trong ứng dụng web, SPA, mobile và dịch vụ.
