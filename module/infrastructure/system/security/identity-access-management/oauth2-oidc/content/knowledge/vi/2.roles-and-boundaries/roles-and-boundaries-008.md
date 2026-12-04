# Luồng chuyển hướng khác với lời gọi server-to-server

Trong OAuth 2.0 và OpenID Connect (OIDC), một quy trình có thể vừa dùng **chuyển hướng qua trình duyệt** vừa dùng **lời gọi trực tiếp giữa các máy chủ**. Hai cách trao đổi này phục vụ những vai trò khác nhau. Chuyển hướng đưa người dùng đến Authorization Server để đăng nhập và cấp quyền; lời gọi server-to-server cho phép ứng dụng đổi authorization code lấy token hoặc dùng token để gọi API.

Phân biệt đúng hai kênh giúp xác định thành phần nào đang gửi yêu cầu, dữ liệu nào đi qua trình duyệt, nơi nào phải giữ bí mật và nơi nào chịu trách nhiệm xác minh phản hồi. Đây là nền tảng khi thiết kế đăng nhập liên kết, SSO và truy cập API cho ứng dụng web, ứng dụng di động và dịch vụ.

## 1. Hai cách giao tiếp có mục đích khác nhau

### Chuyển hướng qua trình duyệt (front-channel)

Chuyển hướng là cách ứng dụng yêu cầu trình duyệt điều hướng đến một địa chỉ khác. Trong OAuth/OIDC, ứng dụng thường chuyển người dùng đến **authorization endpoint** của Authorization Server (AS). Trình duyệt gửi yêu cầu đến AS, hiển thị trang đăng nhập hoặc consent và sau đó được AS chuyển về `redirect_uri` đã đăng ký.

Đây thường được gọi là **front-channel** vì thông điệp đi qua user-agent của người dùng, thường là trình duyệt hệ thống hoặc trình duyệt tích hợp theo cơ chế nền tảng. Trình duyệt tham gia điều hướng và có thể nhìn thấy URL, trạng thái điều hướng cùng dữ liệu phản hồi được đưa vào URL hoặc nội dung trang.

Chuyển hướng phù hợp khi cần tương tác với người dùng, ví dụ:

- Đưa người dùng đến IdP để đăng nhập bằng tài khoản tổ chức.
- Hiển thị yêu cầu xác thực đa yếu tố hoặc xin consent.
- Trả người dùng về ứng dụng sau khi AS xử lý xong yêu cầu.

Chuyển hướng **không phải** là lời gọi API trực tiếp từ backend của ứng dụng đến backend của AS. Trình duyệt là bên thực hiện điều hướng HTTP. Ứng dụng nhận kết quả tại `redirect_uri` sau khi trình duyệt quay lại.

### Lời gọi trực tiếp giữa các máy chủ (back-channel)

Lời gọi server-to-server là yêu cầu HTTP(S) do một thành phần phía máy chủ gửi trực tiếp đến một endpoint của hệ thống khác. Trình duyệt người dùng không tham gia truyền yêu cầu đó. Trong OAuth/OIDC, ví dụ điển hình là backend của ứng dụng gửi authorization code đến **token endpoint** để đổi lấy token.

Back-channel thường được dùng cho các thao tác máy-với-máy như:

- Đổi authorization code lấy ID token, access token và có thể cả refresh token.
- Gửi refresh token đến token endpoint để xin access token mới.
- Gọi API bằng access token từ một backend hoặc dịch vụ.
- Gửi yêu cầu introspection hoặc revocation đến AS khi hệ thống hỗ trợ.
- Một dịch vụ xác thực trực tiếp với AS để lấy access token theo luồng Client Credentials.

Back-channel cho phép các thành phần máy chủ trao đổi dữ liệu qua kết nối bảo mật và thực hiện xác thực client khi cần. Các bí mật của confidential client, chẳng hạn client secret hoặc khóa riêng, phải được giữ ở phía máy chủ hoặc kho quản lý bí mật phù hợp.

## 2. Nhận diện front-channel và back-channel

| Tiêu chí | Chuyển hướng qua trình duyệt (front-channel) | Lời gọi server-to-server (back-channel) |
|---|---|---|
| Bên gửi yêu cầu | Trình duyệt/user-agent điều hướng theo yêu cầu của ứng dụng | Backend, client hoặc dịch vụ gửi HTTP trực tiếp |
| Người dùng có tương tác không? | Thường có: đăng nhập, MFA, consent | Thường không; xử lý tự động giữa các thành phần |
| Endpoint thường gặp | Authorization endpoint, redirect URI của client | Token endpoint, introspection/revocation endpoint, API |
| Dữ liệu thường đi qua | URL điều hướng, query/form response và nội dung trang | HTTP request/response trực tiếp giữa các máy chủ hoặc client và API |
| Khả năng giữ bí mật | Không nên coi dữ liệu qua trình duyệt là bí mật lâu dài | Có thể dùng xác thực client và lưu bí mật trong môi trường máy chủ |
| Ví dụ | Trình duyệt mở trang đăng nhập của IdP rồi quay về ứng dụng | Backend gửi code và PKCE verifier đến token endpoint |

Hai kênh không loại trừ nhau. Một quy trình OIDC Authorization Code thường kết hợp cả hai: front-channel để người dùng xác thực và quay về ứng dụng; back-channel để client đổi code lấy token. Đây là điểm quan trọng nhất cần ghi nhớ khi đọc sơ đồ luồng OAuth/OIDC.

## 3. Authorization Code: kết hợp hai kênh trong một quy trình

Với Authorization Code Flow, client không nhận token trực tiếp qua URL chuyển hướng. AS trả về một **authorization code** ngắn hạn, dùng một lần và gắn với client cùng redirect URI. Client dùng code này tại token endpoint để nhận token.

Quy trình OIDC khái quát:

1. Client tạo `state` ngẫu nhiên, `nonce` và cặp PKCE gồm `code_verifier` cùng `code_challenge`.
2. Client yêu cầu trình duyệt điều hướng đến authorization endpoint. Yêu cầu gồm `response_type=code`, `client_id`, `redirect_uri`, scope có `openid`, `state`, `nonce`, `code_challenge` và `code_challenge_method=S256`.
3. Trình duyệt gửi yêu cầu đến AS. AS xác thực người dùng, có thể thực hiện MFA, kiểm tra chính sách và xử lý consent.
4. Khi yêu cầu được chấp thuận, AS chuyển hướng trình duyệt về `redirect_uri`, kèm authorization code và `state` ban đầu. Nếu có lỗi, AS có thể trả thông tin lỗi theo giao thức.
5. Client nhận callback và so sánh `state` với giá trị đã lưu cho giao dịch. Nếu không khớp, client phải từ chối phản hồi.
6. Client gửi yêu cầu HTTPS trực tiếp đến token endpoint, gồm authorization code, `redirect_uri`, `client_id` và `code_verifier`. Confidential client còn xác thực bằng phương thức đã đăng ký.
7. AS kiểm tra code, thời hạn, trạng thái sử dụng, client, redirect URI, PKCE và xác thực client nếu áp dụng. Nếu hợp lệ, AS trả ID token, access token và có thể cả refresh token.
8. Client xác minh ID token theo OIDC, tạo phiên ứng dụng và sử dụng access token cho API phù hợp.

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant C as Ứng dụng / Client
    participant AS as Authorization Server / IdP
    participant API as Resource Server
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>U: Yêu cầu trình duyệt điều hướng
    U->>AS: Authorization request (front-channel)
    AS->>U: Trang đăng nhập / consent
    U->>AS: Thông tin xác thực và lựa chọn của người dùng
    AS->>U: Redirect về redirect_uri với code và state
    U->>C: Callback (front-channel)
    C->>C: Kiểm tra state
    C->>AS: POST code + code_verifier đến token endpoint (back-channel)
    AS->>C: ID token + access token (có thể có refresh token)
    C->>C: Xác minh ID token và tạo phiên
    C->>API: Gửi access token khi gọi API
    API->>API: Xác minh token và quyền truy cập
    API-->>C: Kết quả API
```

Trong sơ đồ, đoạn từ trình duyệt đến authorization endpoint và quay lại ứng dụng là front-channel. Đoạn client gửi code đến token endpoint là back-channel. Nếu backend của ứng dụng gọi API, đó cũng là một lời gọi trực tiếp giữa các thành phần máy chủ. Nếu SPA gọi API bằng `fetch` từ trình duyệt, đó là yêu cầu browser-to-API; nó vẫn là HTTP request đến API nhưng không phải server-to-server.

## 4. Vì sao chỉ chuyển authorization code qua redirect?

Authorization code là một thông tin trung gian để client hoàn tất giao dịch. Nó không phải access token và không nên được sử dụng để gọi API. AS ràng buộc code với client, redirect URI và giao dịch PKCE; code chỉ được dùng một lần và có thời hạn ngắn.

Nếu token được đưa trực tiếp vào URL redirect, token có thể xuất hiện trong lịch sử trình duyệt, nhật ký proxy, hệ thống phân tích truy cập, ảnh chụp màn hình hoặc header `Referer` trong một số tình huống. Bên thứ ba có thể lấy được token và sử dụng token bearer nếu không có biện pháp ràng buộc bổ sung. Authorization Code Flow giảm việc đưa token qua front-channel: trình duyệt chỉ mang code, còn token được trả qua token endpoint.

Điều này không có nghĩa authorization code có thể công khai tùy ý. Code vẫn là dữ liệu nhạy cảm trong thời gian ngắn. Ứng dụng cần tránh ghi code vào log, không chuyển tiếp callback URL cho bên thứ ba và xử lý callback cẩn thận. PKCE giúp kẻ chỉ lấy được code nhưng không có verifier không thể đổi code thành token.

## 5. PKCE, state và nonce bảo vệ các phần khác nhau

Ba giá trị thường xuất hiện trong Authorization Code Flow nhưng không thể thay thế nhau:

| Giá trị | Mục đích | Nơi kiểm tra |
|---|---|---|
| `state` | Liên kết phản hồi redirect với yêu cầu đăng nhập đã khởi tạo; giúp phòng CSRF và login CSRF | Client kiểm tra ở callback |
| `nonce` | Liên kết ID token với yêu cầu xác thực OIDC ban đầu | Client kiểm tra claim `nonce` trong ID token nếu đã gửi |
| `code_verifier` / `code_challenge` | Chứng minh bên đổi code nắm giữ bí mật ngẫu nhiên được tạo lúc bắt đầu giao dịch | AS kiểm tra verifier với challenge đã nhận ở authorization request |

Client tạo `code_verifier` ngẫu nhiên đủ mạnh và tính challenge theo `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Client gửi challenge qua front-channel trong authorization request, sau đó giữ verifier để gửi đến token endpoint. AS chỉ đổi code thành công khi verifier khớp challenge đã gắn với code. Không gửi verifier trong redirect URL hoặc lưu ở nơi mà bên khác có thể đọc tùy tiện.

PKCE cần được dùng cho public client như SPA và ứng dụng di động vì các client này không thể giữ client secret lâu dài. Confidential client phía máy chủ cũng nên dùng PKCE. PKCE không thay thế xác thực client của confidential client, kiểm tra `state`, xác minh ID token hoặc bảo vệ token sau khi nhận được.

## 6. Lời gọi server-to-server trong các luồng OAuth khác

### Đổi code và làm mới token

Ở ứng dụng web có backend, backend thường gửi code đến token endpoint. Khi access token hết hạn, backend có thể gửi refresh token đến token endpoint để xin access token mới. Cả hai thao tác đều là back-channel; người dùng không cần mở trang đăng nhập mỗi lần nếu refresh token và chính sách còn cho phép.

Refresh token là thông tin xác thực có giá trị cao. Backend cần lưu trữ an toàn, giới hạn quyền và thời hạn, tránh log, đồng thời hỗ trợ rotation và phát hiện việc sử dụng lại token cũ khi AS cung cấp. Nếu refresh token hết hạn, bị thu hồi hoặc không còn hợp lệ, ứng dụng phải yêu cầu người dùng xác thực lại theo quy trình phù hợp.

### Client Credentials cho máy-với-máy

Khi một dịch vụ cần gọi API bằng danh tính của chính nó, luồng Client Credentials thường phù hợp. Dịch vụ gửi yêu cầu trực tiếp đến token endpoint, xác thực client bằng phương thức được AS hỗ trợ và đề nghị scope cần thiết. AS cấp access token; dịch vụ gửi token đến API.

```mermaid
sequenceDiagram
    participant S as Dịch vụ gọi API
    participant AS as Authorization Server
    participant API as Resource Server
    S->>AS: Token request + xác thực client
    AS->>AS: Kiểm tra client và chính sách scope
    AS-->>S: Access token
    S->>API: API request + Bearer access token
    API->>API: Xác minh token và quyền
    API-->>S: Kết quả
```

Luồng này không cần trình duyệt, redirect URI, trang đăng nhập người dùng hoặc consent tương tác. Nó không tạo ra ID token vì mục tiêu là cấp quyền cho client/dịch vụ, không phải xác thực một người dùng đã đăng nhập. Vì vậy, không dùng Client Credentials để giả lập đăng nhập người dùng hoặc để chứng minh một người cụ thể đã đồng ý.

Client secret, khóa riêng hoặc chứng thư dùng để xác thực dịch vụ phải được lưu trong kho quản lý bí mật, giới hạn người và tiến trình được phép truy cập, xoay vòng khi cần và không đóng gói trong mã nguồn hay ứng dụng phân phối cho người dùng.

### Gọi API sau khi đăng nhập người dùng

Sau khi có access token, ứng dụng có thể gọi resource server. Nếu backend gọi API thì đó là server-to-server. Nếu SPA gửi request từ trình duyệt đến API thì đó là browser-to-API. Trong cả hai trường hợp, API phải xác minh access token và quyền; không được mặc định rằng yêu cầu hợp lệ chỉ vì người dùng đã đăng nhập ở IdP.

Đối với ủy quyền thay mặt người dùng, access token phải mang ngữ cảnh chủ thể và quyền được AS cấp theo mô hình của hệ thống. Một token Client Credentials chỉ thể hiện danh tính client/dịch vụ; nó không tự mang quyền của người dùng đang thao tác trên giao diện.

## 7. Khác biệt theo kiến trúc ứng dụng

### Web app có backend

Ứng dụng web có backend thường giữ vai trò confidential client. Trình duyệt chuyển hướng đến IdP và quay về callback của ứng dụng; backend xử lý callback, kiểm tra `state`, gửi code cùng PKCE verifier đến token endpoint và xác minh ID token. Backend có thể giữ token ở phía máy chủ, tạo phiên cục bộ và gửi cookie phiên được bảo vệ về trình duyệt.

Khi cần dữ liệu từ API, backend có thể dùng access token để gọi API qua back-channel. Cách này giúp token không cần được JavaScript trong trình duyệt truy cập trực tiếp. Cookie phiên vẫn phải có cấu hình an toàn và ứng dụng vẫn cần chống CSRF, XSS cùng các rủi ro phiên.

### Ứng dụng một trang (SPA)

SPA là public client vì mã ứng dụng được tải xuống trình duyệt và người dùng có thể kiểm tra nó. SPA dùng Authorization Code + PKCE; không nhúng client secret vào mã JavaScript. Authorization request vẫn đi qua chuyển hướng trình duyệt. SPA nhận code ở redirect URI rồi đổi code tại token endpoint theo cấu hình của AS.

Trong kiến trúc SPA gọi API trực tiếp, request đến API được gửi từ trình duyệt. Vì vậy, cần cấu hình CORS cho đúng origin và phương thức/header cần thiết, đồng thời bảo vệ token khỏi XSS. CORS chỉ kiểm soát cách trình duyệt cho phép JavaScript đọc phản hồi cross-origin; CORS không xác thực token, không thay thế kiểm tra quyền và không phải cơ chế bảo vệ cho lời gọi server-to-server.

Một lựa chọn khác là Backend for Frontend (BFF): trình duyệt dùng cookie phiên để gọi BFF, còn BFF giữ token và gọi API từ phía máy chủ. BFF giảm việc để token xuất hiện trong môi trường JavaScript, nhưng vẫn cần thiết kế cookie, CSRF, XSS và kiểm soát quyền phù hợp.

### Ứng dụng di động

Ứng dụng di động thường mở trình duyệt hệ thống để người dùng xác thực tại IdP. Sau đó IdP chuyển hướng về ứng dụng qua redirect URI đã đăng ký, chẳng hạn universal link hoặc app link được xác minh. Ứng dụng dùng Authorization Code + PKCE để đổi code tại token endpoint.

Ứng dụng di động là public client; không nhúng client secret vào gói cài đặt vì người dùng có thể trích xuất. Token và refresh token cần được lưu trong kho lưu trữ an toàn do nền tảng cung cấp. Redirect URI phải được cấu hình chặt chẽ và ứng dụng cần xác minh `state`, PKCE cùng ID token trước khi tạo phiên người dùng.

### Dịch vụ nền

Dịch vụ nền thường không có người dùng và trình duyệt tương tác. Nếu dịch vụ truy cập API bằng danh tính riêng, Client Credentials cho phép trao đổi hoàn toàn qua back-channel. Nếu dịch vụ cần thay mặt người dùng, kiến trúc phải dùng mô hình delegated authorization phù hợp để giữ đúng ngữ cảnh người dùng và quyền đã được cấp; không thay thế bằng credential máy-với-máy có quyền rộng.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Redirect là backend gọi AS | Redirect là trình duyệt điều hướng đến AS hoặc quay về client; backend call là HTTP request trực tiếp giữa các thành phần máy chủ |
| Authorization code là access token | Code chỉ là mã trung gian để đổi token, ngắn hạn và dùng một lần |
| Token endpoint được gọi bằng redirect | Client gửi HTTP request trực tiếp đến token endpoint; trình duyệt không cần điều hướng đến endpoint này trong mô hình backend |
| Mọi bước của Authorization Code Flow đều server-to-server | Bước authorization và callback đi qua trình duyệt; bước đổi code là back-channel |
| Client Credentials là đăng nhập người dùng | Client Credentials cấp quyền cho chính client/dịch vụ và không tạo ID token |
| SPA gọi API là server-to-server | Nếu JavaScript gửi request thì đó là browser-to-API; BFF mới là thành phần máy chủ gọi API thay SPA |
| CORS bảo vệ token hoặc API | CORS là chính sách của trình duyệt đối với request/response cross-origin; API vẫn phải xác minh token và quyền |
| PKCE thay thế client authentication | PKCE ràng buộc code với giao dịch; confidential client vẫn phải xác thực theo cấu hình AS |
| Có access token nghĩa là đã được phép mọi thao tác | API phải kiểm tra issuer, audience, thời hạn, scope và quyền trên tài nguyên cụ thể |

## 9. Các yêu cầu bảo mật theo từng kênh

### Khi dùng chuyển hướng trình duyệt

- Chỉ dùng HTTPS cho authorization endpoint và callback trong môi trường triển khai thực tế.
- Đăng ký `redirect_uri` chính xác; không dùng wildcard rộng hoặc endpoint có thể chuyển tiếp đến domain tùy ý.
- Tạo và kiểm tra `state` cho từng giao dịch; không chấp nhận callback không gắn với yêu cầu đang chờ.
- Dùng PKCE với `S256`, kể cả khi client có khả năng xác thực ở token endpoint.
- Dùng `nonce` trong yêu cầu OIDC và kiểm tra claim tương ứng trong ID token.
- Chỉ nhận authorization code một lần; xử lý lỗi, timeout và giao dịch đăng nhập đồng thời một cách rõ ràng.
- Không đưa access token, refresh token hoặc client secret vào URL redirect.
- Hạn chế script bên thứ ba trên trang callback; tránh ghi query chứa code vào log, analytics hoặc hệ thống theo dõi.
- Sau khi xử lý callback, chuyển người dùng đến URL sạch nếu phù hợp và áp dụng chính sách referrer hạn chế.

### Khi dùng lời gọi server-to-server

- Dùng TLS và xác minh chứng thư máy chủ đích; không tắt kiểm tra chứng thư để xử lý lỗi kết nối.
- Xác thực client theo phương thức đã đăng ký; ưu tiên cơ chế mạnh phù hợp như private-key JWT hoặc mTLS khi AS hỗ trợ và kiến trúc cần.
- Lưu secret và khóa riêng trong hệ thống quản lý bí mật; giới hạn quyền truy cập, xoay vòng và ghi nhận việc sử dụng.
- Chỉ yêu cầu scope tối thiểu và kiểm tra audience của access token cho đúng API.
- Không ghi authorization code, access token, refresh token, client secret hoặc verifier vào log.
- Đặt timeout, xử lý retry có kiểm soát và không retry các thao tác không an toàn một cách mù quáng.
- Kiểm tra token theo hợp đồng của AS: chữ ký hoặc introspection, issuer, audience, thời hạn, loại token và quyền.

### Khi nhận callback và tạo phiên

Client OIDC cần xác minh ID token theo quy tắc của OIDC, gồm chữ ký, issuer, audience, thời hạn và nonce khi đã gửi. Với ứng dụng dùng nhiều issuer, phải ràng buộc callback và token với đúng issuer đã được chọn trong giao dịch. Sau đăng nhập, ứng dụng tạo session ID mới, bảo vệ cookie và áp dụng thời hạn phiên. Đăng xuất ứng dụng, đăng xuất IdP và thu hồi token là các hành động khác nhau; cần thiết kế rõ phạm vi từng hành động.

## 10. Ví dụ tổng hợp: nhân viên đăng nhập cổng nội bộ

Một nhân viên mở cổng nội bộ bằng trình duyệt. Cổng muốn dùng IdP của tổ chức để xác thực người dùng và sau đó lấy dữ liệu từ API nhân sự.

1. Cổng tạo giao dịch OIDC với `state`, `nonce` và PKCE, rồi yêu cầu trình duyệt chuyển đến IdP.
2. Nhân viên đăng nhập tại IdP và hoàn tất MFA nếu được yêu cầu. Đây là tương tác front-channel.
3. IdP chuyển trình duyệt về callback của cổng với authorization code và `state`.
4. Backend cổng kiểm tra `state`, sau đó gửi code và verifier đến token endpoint qua HTTPS. Đây là lời gọi back-channel.
5. Backend nhận token, xác minh ID token và tạo phiên ứng dụng. Refresh token, nếu được cấp, được giữ trong kho lưu trữ phù hợp.
6. Khi nhân viên mở trang hồ sơ, backend dùng access token để gọi API nhân sự. API xác minh token, scope và quyền xem hồ sơ của nhân viên.
7. Khi access token hết hạn, backend có thể dùng refresh token để xin token mới. Khi nhân viên đăng xuất, cổng xóa phiên cục bộ và thực hiện logout/revocation theo chính sách.

Nếu cổng là SPA không có backend, trình duyệt của SPA sẽ nhận code và thực hiện token request theo cấu hình public client cùng PKCE; khi gọi API trực tiếp, request xuất phát từ trình duyệt. Nếu cổng dùng BFF, trình duyệt giữ phiên với BFF còn BFF thực hiện đổi code và gọi API ở phía máy chủ. Cả hai kiến trúc đều có thể dùng OIDC, nhưng nơi giữ token và thành phần gửi back-channel request khác nhau.

## 11. Cách chọn luồng giao tiếp

- Cần người dùng đăng nhập hoặc đồng ý cấp quyền: dùng authorization request qua trình duyệt với OIDC/OAuth phù hợp.
- Cần hoàn tất Authorization Code Flow: nhận code qua callback, kiểm tra giao dịch rồi gửi code đến token endpoint bằng HTTP request trực tiếp.
- Cần làm mới token: gọi token endpoint bằng refresh token theo chính sách và khả năng của AS.
- Dịch vụ cần gọi API bằng danh tính của chính dịch vụ: xem xét Client Credentials và scope tối thiểu.
- Trình duyệt gọi API trực tiếp: xử lý CORS, bảo vệ token ở client và để API xác minh token cùng quyền.
- Backend gọi API thay ứng dụng: giữ token ở phía máy chủ và kiểm soát chặt quyền, lưu trữ, log cùng vòng đời token.

Khi đọc một sơ đồ OAuth/OIDC, hãy lần theo **ai gửi từng HTTP request**. Nếu trình duyệt điều hướng người dùng đến AS hoặc quay về ứng dụng, đó là front-channel. Nếu backend hoặc dịch vụ gửi request trực tiếp đến token endpoint hay API, đó là back-channel. Với cách nhìn này, có thể xác định chính xác nơi đặt PKCE verifier, client authentication, token storage, kiểm tra callback và kiểm soát quyền.

## 12. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** mô tả authorization endpoint, token endpoint, Authorization Code và Client Credentials.
- **Proof Key for Code Exchange – RFC 7636:** mô tả PKCE và cách ràng buộc authorization code với client.
- **OpenID Connect Core 1.0:** mô tả Authorization Code Flow, ID token và các bước xác minh.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo mật cho các luồng và triển khai OAuth hiện đại.
- **OAuth 2.0 for Native Apps – RFC 8252:** hướng dẫn triển khai OAuth cho ứng dụng native, bao gồm dùng trình duyệt hệ thống và PKCE.

Các endpoint, phương thức xác thực client, loại token và cách quản lý phiên có thể khác nhau theo nhà cung cấp. Cần thống nhất hợp đồng giữa client, AS và resource server, sau đó kiểm tra cấu hình triển khai thực tế theo tiêu chuẩn và tài liệu của hệ thống đang dùng.
