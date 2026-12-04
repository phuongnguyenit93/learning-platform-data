# URL quay về ứng dụng và kiểm tra allowlist

Trong OAuth 2.0 và OpenID Connect (OIDC), **redirect URI** là địa chỉ mà Authorization Server (AS) được phép chuyển trình duyệt về sau khi xử lý yêu cầu đăng nhập hoặc cấp quyền. Endpoint nhận phản hồi tại ứng dụng thường được gọi là **callback endpoint**. Đây là ranh giới bảo mật quan trọng: nếu AS chuyển authorization code hoặc thông tin lỗi đến một địa chỉ do kẻ tấn công kiểm soát, kẻ đó có thể đánh cắp code, làm sai lệch giao dịch đăng nhập hoặc đưa người dùng đến một trang giả mạo.

Vì vậy, client phải đăng ký redirect URI với AS và AS phải kiểm tra URI trong từng authorization request theo quy tắc chặt chẽ. Client cũng phải kiểm tra callback khi nhận phản hồi: xác minh `state`, xử lý đúng code/error, dùng PKCE để đổi code và xác minh kết quả OIDC trước khi tạo phiên. Allowlist không chỉ là một danh sách domain; nó là chính sách xác định chính xác những URI mà một client được phép nhận phản hồi.

Nội dung áp dụng cho OAuth/OIDC nói chung, bao gồm ứng dụng web, SPA, mobile và dịch vụ. Mỗi loại ứng dụng có cách nhận callback khác nhau, nhưng đều cần ràng buộc phản hồi với đúng client, đúng giao dịch và đúng đích đã đăng ký.

## 1. Redirect URI và callback endpoint

**Redirect URI** là địa chỉ đích mà client gửi trong authorization request qua tham số `redirect_uri`. AS kiểm tra URI này so với các URI đã đăng ký cho `client_id`. Sau khi người dùng đăng nhập và xử lý consent, AS chuyển user-agent về URI hợp lệ đó với authorization code hoặc thông tin lỗi.

**Callback endpoint** là route hoặc handler ở phía client nhận phản hồi. Ví dụ:

```text
https://portal.example.org/oidc/callback
https://portal.example.org/login/return
https://mobile.example.org/auth/complete
```

Các địa chỉ trên chỉ là ví dụ. Callback có thể là một route web do backend xử lý, một trang trong SPA, hoặc một URI ứng dụng di động được hệ điều hành chuyển tiếp đến app. Callback không nhất thiết là một trang hiển thị cho người dùng; nó có thể chỉ xử lý dữ liệu giao dịch rồi chuyển người dùng đến màn hình phù hợp.

Redirect URI có hai vai trò liên quan:

- **Đích nhận phản hồi:** AS chỉ chuyển code hoặc error đến địa chỉ đã được xác minh cho client.
- **Ràng buộc authorization code:** AS gắn code với client và redirect URI trong giao dịch; khi đổi code tại token endpoint, client phải dùng đúng redirect URI theo quy tắc của OAuth.

AS phải kiểm tra redirect URI trước khi phát hành code. Client phải kiểm tra phản hồi thuộc giao dịch đang chờ. Hai bên cùng thực hiện kiểm soát để ngăn phản hồi bị chuyển hướng hoặc gắn nhầm.

## 2. Vì sao phải đăng ký và allowlist redirect URI?

Nếu AS chấp nhận mọi URI mà client gửi, một kẻ tấn công có thể khởi tạo authorization request với redirect URI trỏ đến website của họ. Sau khi người dùng đăng nhập, AS có thể gửi authorization code đến website đó. Kẻ tấn công có thể thử đổi code lấy token nếu các ràng buộc khác không ngăn được.

Các rủi ro thường gặp gồm:

- **Authorization code interception:** code bị chuyển đến domain hoặc ứng dụng ngoài dự kiến.
- **Open redirect:** một endpoint hợp lệ của ứng dụng lại chuyển tiếp người dùng đến URL tùy ý, làm mất tác dụng của allowlist ban đầu.
- **Phishing:** người dùng bị đưa đến trang có giao diện giả mạo sau khi đăng nhập hoặc consent.
- **Login CSRF / session swapping:** phản hồi đăng nhập thuộc tài khoản hoặc giao dịch khác bị gắn vào phiên của người dùng hiện tại.
- **OAuth mix-up:** client nhầm phản hồi đến từ authorization server nào khi hỗ trợ nhiều issuer/provider.
- **Token leakage:** code hoặc token xuất hiện trong URL, browser history, referrer, proxy log hoặc analytics.

Allowlist giảm nguy cơ chuyển phản hồi đến đích không được phê duyệt. Nó cần kết hợp với `state`, PKCE, HTTPS, kiểm tra issuer và xác minh ID token; không một biện pháp đơn lẻ nào thay thế toàn bộ các kiểm soát còn lại.

## 3. Đăng ký redirect URI an toàn

Khi tạo client registration, cần xác định trước callback URI cho từng môi trường và loại ứng dụng. Ví dụ, production và staging nên dùng URI riêng để code production không thể bị chuyển đến môi trường thử nghiệm.

| Loại ứng dụng | Ví dụ redirect URI | Điều cần kiểm soát |
|---|---|---|
| Web app có backend | `https://portal.example.org/oidc/callback` | HTTPS, hostname/path chính xác, callback thuộc domain do tổ chức kiểm soát |
| SPA | `https://app.example.org/auth/callback` | Origin/path chính xác, tránh callback dùng chung với route có redirect tùy ý |
| Mobile app với universal/app link | `https://app.example.org/mobile/callback` | Liên kết domain với ứng dụng qua cơ chế xác minh của hệ điều hành |
| Mobile app với custom scheme | `com.example.learning:/oauth2redirect` | Scheme thuộc quyền kiểm soát của app, đánh giá nguy cơ app khác đăng ký cùng scheme |
| Native app với loopback | `http://127.0.0.1:{port}/callback` | Chỉ dùng loopback trên thiết bị; cho phép port động theo hướng dẫn native app |

Các ví dụ là dạng URI minh họa. Mỗi provider có thể có quy tắc đăng ký riêng; cần kiểm tra tài liệu của AS và hướng dẫn OAuth cho native apps.

### So khớp chính xác

Với web client, redirect URI trong request cần khớp chính xác một URI đã đăng ký, theo quy tắc so sánh của OAuth và provider. Không chỉ so sánh hostname rồi bỏ qua path, scheme hoặc port. Ví dụ, nếu đã đăng ký:

```text
https://portal.example.org/oidc/callback
```

thì các URI sau phải được coi là khác:

```text
http://portal.example.org/oidc/callback
https://portal.example.org/other/callback
https://portal.example.org:8443/oidc/callback
https://portal.example.org.evil.example/oidc/callback
```

Không dùng wildcard rộng như `https://*.example.org/*` để tiện triển khai. Subdomain có thể bị chiếm quyền, được cấp cho bên thứ ba hoặc có mức bảo vệ khác nhau. Nếu thật sự cần nhiều callback, đăng ký từng URI rõ ràng và quản lý quyền sở hữu domain tương ứng.

### Scheme, host, port, path và query

Một URI cần được đánh giá trên toàn bộ thành phần:

- **Scheme:** web callback phải dùng HTTPS trong môi trường thực tế. Không hạ xuống HTTP vì lỗi chứng thư hoặc cấu hình.
- **Host:** phải là hostname đã được phê duyệt và thuộc quyền kiểm soát của tổ chức/client.
- **Port:** phải được kiểm soát; không chấp nhận port tùy ý cho web callback.
- **Path:** phải trỏ đúng callback handler, không phải một route redirect tổng quát.
- **Query:** tránh cho phép tham số do người dùng kiểm soát biến callback thành open redirect; nếu provider hỗ trợ query cố định trong registration, so khớp đúng theo quy tắc của provider.
- **Fragment:** OAuth redirect URI không nên chứa fragment; fragment không được gửi như một phần của HTTP request đến server và có thể gây hiểu nhầm giữa các thành phần.
- **Userinfo:** không dùng dạng `https://user@host/...`; phần userinfo có thể làm người dùng hoặc bộ phân tích URI hiểu sai đích thực tế.

Không tự chuẩn hóa URI theo cách nới lỏng so sánh. Khác biệt về percent-encoding, dấu chấm, dấu gạch chéo, chữ hoa/thường ở path, port mặc định, IDN/punycode hoặc dấu `@` có thể tạo ra cách diễn giải khác nhau giữa proxy, framework, browser và AS. Hãy dùng thư viện URI đã được kiểm chứng và tuân theo quy tắc của OAuth/provider; không tự viết phép so sánh bằng chuỗi con hoặc regex đơn giản.

## 4. Kiểm tra redirect URI tại Authorization Server

AS là thành phần quyết định có được chuyển phản hồi đến URI hay không. Trình tự an toàn:

1. Xác định client từ `client_id`.
2. Lấy danh sách redirect URI đã đăng ký cho đúng client.
3. Kiểm tra client đang hoạt động và được phép dùng response type/grant được yêu cầu.
4. So sánh `redirect_uri` trong request với một URI đã đăng ký theo quy tắc chính xác.
5. Nếu không khớp, dừng yêu cầu; không redirect error đến URI chưa được xác minh.
6. Nếu hợp lệ, gắn authorization code với client, redirect URI, PKCE challenge và các thuộc tính giao dịch.
7. Khi redirect phản hồi, chỉ dùng URI đã được xác minh, không lấy một URL khác từ tham số tùy ý.

AS không được chấp nhận redirect URI chỉ vì nó nằm dưới cùng domain gốc hoặc chứa chuỗi hostname đã đăng ký. Ví dụ `portal.example.org.attacker.test` không phải subdomain của `portal.example.org`. Kiểm tra bằng `endsWith("example.org")` cũng không an toàn nếu không phân tích ranh giới hostname chính xác.

### Trường hợp `redirect_uri` bị bỏ qua

OAuth 2.0 có quy tắc về việc `redirect_uri` có thể không được gửi trong một số tình huống khi chỉ có một URI đã đăng ký; tuy nhiên, trong thiết kế client hiện đại, nên gửi rõ URI và yêu cầu AS kiểm tra. Điều này làm rõ đích của giao dịch, giúp client đổi code nhất quán và giảm nguy cơ khác biệt giữa các cấu hình.

Nếu client có nhiều redirect URI, không để AS tự chọn một URI dựa trên dữ liệu không tin cậy. URI phải được chỉ định và xác minh rõ ràng cho từng authorization request.

## 5. Authorization request và callback response

Ví dụ authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20courses.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Sau khi xác thực và xử lý consent, AS có thể redirect về callback với code:

```http
HTTP/1.1 302 Found
Location: https://portal.example.org/oidc/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
```

Hoặc khi người dùng từ chối/AS không thể xử lý yêu cầu, phản hồi có thể chứa error:

```text
https://portal.example.org/oidc/callback?error=access_denied&state=RANDOM_STATE
```

Các giá trị trên đều giả lập. Trong thực tế, client phải mã hóa URI và query đúng cách, không tự nối chuỗi từ dữ liệu chưa kiểm tra. AS chỉ redirect code/error sau khi đã xác minh redirect URI.

### Callback phải kiểm tra state

Khi nhận callback, client không được tin `code` hoặc `error` chỉ vì chúng xuất hiện trong query. Client cần:

1. Xác định giao dịch đang chờ bằng `state` trả về.
2. So sánh state chính xác với giá trị đã lưu cho yêu cầu đó.
3. Kiểm tra giao dịch chưa hết hạn, chưa được tiêu thụ và thuộc đúng client/issuer.
4. Nếu có `error`, xử lý lỗi theo giao thức và không thử đổi code.
5. Nếu có code, gửi code cùng PKCE verifier đến token endpoint qua HTTPS.
6. Xác minh ID token nếu dùng OIDC; chỉ sau khi tất cả kiểm tra thành công mới tạo phiên ứng dụng.

Callback thiếu state hoặc state không khớp phải bị từ chối. Không dùng state cố định, không dùng một state toàn cục cho nhiều tab và không tự bỏ kiểm tra để “sửa lỗi đăng nhập”.

### Không xử lý callback nhiều lần

Callback có thể bị tải lại, gửi lại do browser retry hoặc bị kẻ tấn công phát lại. Authorization code chỉ dùng một lần và giao dịch phải được đánh dấu đã tiêu thụ một cách an toàn. Với ứng dụng có nhiều instance, thao tác lấy/đánh dấu giao dịch cần tránh hai instance cùng xử lý một callback.

Sau khi callback hoàn tất, ứng dụng nên xóa dữ liệu giao dịch tạm và chuyển người dùng đến URL sạch. Không lưu code trong session lâu hơn cần thiết và không ghi toàn bộ callback URL vào access log.

## 6. Open redirect và cách phòng vệ

Open redirect là endpoint của ứng dụng nhận một URL đích từ request rồi chuyển hướng người dùng đến URL đó mà không kiểm tra chặt chẽ. Một callback URI có thể được allowlist chính xác nhưng vẫn nguy hiểm nếu chính callback đó thực hiện redirect tùy ý.

Ví dụ thiết kế không an toàn:

```text
https://portal.example.org/oidc/callback?code=...&state=...&next=https://attacker.example
```

Nếu callback xử lý code rồi chuyển trình duyệt đến giá trị `next` không được kiểm tra, người dùng có thể bị đưa đến website giả mạo. Trong trường hợp code hoặc token bị gắn vào URL tiếp theo, dữ liệu nhạy cảm còn có thể bị rò rỉ.

### Kiểm soát URL đích sau callback

- Ưu tiên dùng route nội bộ cố định sau đăng nhập.
- Nếu cần quay về trang người dùng chọn, lưu một route nội bộ đã xác minh trong giao dịch trước khi redirect đến AS.
- Chỉ chấp nhận đường dẫn tương đối nội bộ theo quy tắc rõ ràng; từ chối URL tuyệt đối, scheme-relative (`//host`), backslash, userinfo và các dạng encoding gây đổi cách phân tích.
- Không dùng `Host` hoặc `X-Forwarded-Host` chưa được proxy tin cậy xác minh để tự dựng callback URL.
- Không lấy `next`, `returnUrl`, `continue` hoặc `redirect` từ callback rồi chuyển hướng trực tiếp.
- Nếu phải allowlist domain đích, phân tích URI thành phần và so khớp hostname chính xác với danh sách được quản lý; không dùng so sánh chuỗi con.
- Không chuyển tiếp query chứa `code`, `state`, token hoặc lỗi nội bộ sang URL khác.

Một mẫu an toàn là lưu route đích nội bộ trong server-side transaction trước khi bắt đầu OAuth, sau đó callback chỉ lấy route đó từ giao dịch đã xác minh và điều hướng đến route nội bộ hợp lệ. Không tin giá trị `next` được gửi lại tự do trong callback.

## 7. Allowlist trong hệ thống đa tenant và nhiều môi trường

Một hệ thống SaaS có thể có nhiều tenant, mỗi tenant dùng domain riêng hoặc IdP riêng. Không nên cho tenant tự nhập bất kỳ callback URI nào rồi sử dụng ngay. Việc đăng ký redirect URI cần quy trình xác minh quyền sở hữu domain, kiểm tra HTTPS và quản lý thay đổi.

Một quy trình có thể gồm:

1. Tenant khai báo domain và callback path cần dùng.
2. Hệ thống xác minh quyền kiểm soát domain bằng DNS, file challenge hoặc cơ chế quản trị đã phê duyệt.
3. Kiểm tra callback sử dụng HTTPS, không có open redirect và không chứa đường dẫn nguy hiểm.
4. Gắn URI với đúng tenant và client registration; không dùng danh sách chung khiến tenant này nhận code của tenant khác.
5. Ghi nhận người yêu cầu, thời điểm xác minh, phiên bản cấu hình và người phê duyệt.
6. Khi domain/path thay đổi, thực hiện xác minh lại và chuyển đổi theo giai đoạn.

Development, staging và production nên có client registration/redirect URI tách biệt. Không đưa callback staging vào client production chỉ để tiện kiểm thử. Nếu cần preview environment có domain động, dùng cơ chế đăng ký tạm thời có giới hạn, xác minh domain và tự hết hạn; tránh wildcard rộng trên domain chia sẻ.

## 8. Redirect URI theo từng loại ứng dụng

### Web app có backend

Web app có backend thường dùng callback HTTPS trên domain do tổ chức kiểm soát. Backend nhận code, kiểm tra state, lấy PKCE verifier và đổi code tại token endpoint. Sau khi xác minh ID token, backend tạo phiên ứng dụng bằng cookie bảo mật.

Callback route nên tối giản: xử lý tham số OAuth, không tải script bên thứ ba, không render nội dung có thể chứa code và không chuyển tiếp query đến hệ thống analytics. Backend cần đặt giới hạn kích thước request, kiểm tra method/content type nếu provider hỗ trợ response mode khác nhau và bảo vệ callback khỏi CSRF theo cơ chế OAuth/OIDC.

### SPA

SPA có thể nhận callback trên một route HTTPS thuộc origin đã đăng ký. Vì JavaScript trong trình duyệt có thể truy cập URL và bộ nhớ của ứng dụng, cần hạn chế script bên thứ ba, dùng PKCE, state và nonce, xử lý code nhanh rồi xóa query khỏi thanh địa chỉ bằng điều hướng nội bộ an toàn.

Nếu kiến trúc dùng Backend for Frontend (BFF), callback có thể trỏ đến backend; backend xử lý code và giữ token. Trình duyệt chỉ duy trì phiên với BFF bằng cookie. CORS không thay thế allowlist redirect URI và không xác minh callback.

### Ứng dụng di động

Ứng dụng native thường dùng external user-agent/system browser và redirect URI được hệ điều hành chuyển tiếp về app. Các phương án thường gặp gồm:

- **Claimed HTTPS links:** universal links/app links được xác minh để domain liên kết với ứng dụng cụ thể.
- **Private-use URI scheme:** scheme riêng của ứng dụng; cần đánh giá rủi ro ứng dụng khác đăng ký cùng scheme.
- **Loopback redirect:** ứng dụng native mở listener cục bộ trên loopback interface và nhận callback tại port động theo hướng dẫn OAuth for Native Apps.

Ứng dụng mobile phải dùng Authorization Code + PKCE. Không nhúng client secret vào gói cài đặt. Với custom scheme, nếu nhiều ứng dụng có thể đăng ký cùng scheme, code có nguy cơ bị ứng dụng khác chặn; PKCE giúp bảo vệ code khỏi bị đổi nếu ứng dụng kia không có verifier. Claimed HTTPS link và loopback có đặc tính bảo vệ khác nhau; chọn theo nền tảng và hướng dẫn chuẩn.

### Dịch vụ nền

Luồng Client Credentials thường không có redirect URI vì không có người dùng tương tác và không cần authorization endpoint. Dịch vụ gửi token request trực tiếp đến AS bằng danh tính client. Nếu một dịch vụ đóng vai trò OIDC client và xác thực người dùng, nó sẽ cần redirect/callback theo kiến trúc web hoặc user-agent được sử dụng.

Không đăng ký redirect URI giả chỉ để làm cho Client Credentials hoạt động. Chỉ cấu hình endpoint khi grant/flow thực tế cần redirect.

## 9. Redirect URI và OAuth mix-up trong hệ thống nhiều issuer

Khi client hỗ trợ nhiều authorization server, một callback có thể nhận phản hồi từ nhiều issuer. Nếu client không biết phản hồi đến từ AS nào, có thể xảy ra **mix-up attack**: client gửi code đến token endpoint của issuer sai hoặc gắn token với cấu hình trust không đúng.

Các biện pháp giảm thiểu gồm:

- Gắn issuer đã chọn với từng giao dịch đăng nhập và lưu cùng state, nonce, PKCE verifier.
- Dùng redirect URI riêng biệt cho từng issuer khi kiến trúc/provider cho phép.
- Khi hỗ trợ, kiểm tra tham số `iss` trong authorization response theo RFC 9207 và so sánh với issuer đã chọn.
- Đổi code tại token endpoint của đúng issuer đã khởi tạo giao dịch.
- Xác minh `iss` trong ID token và dùng JWKS của chính issuer đó.
- Không lấy issuer từ một token chưa xác minh rồi dùng nó để chọn khóa hoặc tải metadata.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server A
    participant B as Authorization Server B
    C->>C: Tạo giao dịch gắn issuer A, state, nonce, PKCE
    C->>A: Authorization request
    A-->>C: Callback với code, state và issuer (nếu hỗ trợ)
    C->>C: Kiểm tra state và issuer khớp A
    C->>A: Đổi code tại token endpoint của A
    A-->>C: Token do A phát hành
    Note over C,B: Không gửi code của A đến token endpoint B
```

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ allowlist domain, bỏ qua path/port/scheme | Code có thể đến callback ngoài dự kiến | So khớp redirect URI đầy đủ theo quy tắc OAuth/provider |
| Dùng wildcard rộng | Subdomain hoặc path không tin cậy có thể nhận code | Đăng ký URI cụ thể và xác minh quyền kiểm soát domain |
| Cho phép redirect dựa trên `next` không kiểm tra | Open redirect và phishing | Lưu route nội bộ đã xác minh trong giao dịch |
| Tự dựng callback từ Host header | Host header injection hoặc callback sai | Dùng URI cố định đã đăng ký; chỉ tin proxy header từ proxy tin cậy |
| Dùng HTTP trong production | Code có thể bị chặn hoặc sửa trên đường truyền | Dùng HTTPS và xác minh TLS |
| Không kiểm tra state | Callback giả hoặc bị gắn nhầm giao dịch | State ngẫu nhiên, lưu theo giao dịch và kiểm tra chính xác |
| Không dùng PKCE | Kẻ chặn code có thể thử đổi code lấy token | Authorization Code + PKCE S256 |
| Callback tải analytics/script bên thứ ba | Code/state có thể rò qua URL hoặc referrer | Trang callback tối giản, redaction và Referrer-Policy phù hợp |
| Cho phép callback không thuộc tenant | Code có thể đến nhầm ứng dụng/tenant | Allowlist riêng theo client/tenant và xác minh domain |
| Không phân biệt issuer | OAuth mix-up và gửi code đến AS sai | Gắn issuer với giao dịch, kiểm tra response/ID token |
| Cho code vào URL tiếp theo sau callback | Code rò sang website hoặc log khác | Xử lý code tại callback rồi chuyển đến URL sạch |

## 11. Danh sách kiểm tra khi triển khai redirect/callback

- Mỗi client có danh sách redirect URI rõ ràng, được chủ sở hữu phê duyệt không?
- Production, staging và development có client/URI riêng không?
- Web callback dùng HTTPS và hostname/path/port đã được kiểm soát không?
- AS có so khớp URI đầy đủ và từ chối URI không khớp trước khi redirect không?
- Không dùng wildcard rộng hoặc callback trên subdomain không được kiểm soát?
- URI không chứa fragment hoặc userinfo; query không tạo đường chuyển hướng tùy ý?
- Callback có kiểm tra state, giao dịch chưa hết hạn và chưa bị tiêu thụ không?
- Authorization code có được đổi một lần bằng PKCE verifier tại đúng token endpoint không?
- ID token có được xác minh chữ ký, issuer, audience, thời hạn và nonce không?
- Callback có tránh ghi code/token vào log, analytics, browser referrer hoặc URL tiếp theo không?
- Có xử lý callback lặp, lỗi AS, người dùng từ chối và nhiều tab đăng nhập đồng thời không?
- Hệ thống nhiều issuer có chống OAuth mix-up và gắn đúng issuer với giao dịch không?
- Mobile có dùng external user-agent, PKCE và redirect URI phù hợp với nền tảng không?
- Client Credentials có tránh cấu hình redirect URI không cần thiết không?
- Quy trình thêm/sửa/xóa redirect URI có audit, xác minh domain và rollback không?

## 12. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** quy tắc redirect URI, authorization endpoint, callback và Authorization Code Grant.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị về redirect URI, open redirect, code interception và OAuth mix-up.
- **Proof Key for Code Exchange – RFC 7636:** PKCE ràng buộc authorization code với client.
- **OAuth 2.0 for Native Apps – RFC 8252:** redirect URI, external user-agent, claimed HTTPS và loopback cho ứng dụng native.
- **OAuth 2.0 Authorization Server Issuer Identification – RFC 9207:** tham số issuer trong authorization response để giảm nguy cơ mix-up.
- **OpenID Connect Core 1.0:** authorization request, callback, ID token và xác minh kết quả đăng nhập.

Redirect URI là một phần của ranh giới tin cậy OAuth/OIDC. Khi AS chỉ redirect đến URI đã đăng ký chính xác, callback kiểm tra state và PKCE, client gắn phản hồi với đúng issuer, đồng thời ứng dụng không tạo open redirect sau callback, authorization code và kết quả đăng nhập sẽ được giữ trong đúng luồng đã dự định.
