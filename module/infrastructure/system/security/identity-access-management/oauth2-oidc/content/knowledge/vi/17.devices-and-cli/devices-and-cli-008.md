# CLI có trình duyệt và lựa chọn Authorization Code với PKCE

CLI (command-line interface) thường cần đăng nhập để gọi API thay mặt người dùng hoặc thực hiện tác vụ quản trị. Dù giao diện là terminal, CLI vẫn là một ứng dụng OAuth client. Nếu máy có trình duyệt, cách phù hợp thường là mở trình duyệt hệ thống để người dùng xác thực tại authorization server, sau đó dùng Authorization Code Flow với PKCE để nhận token.

CLI được cài trên máy người dùng thường là **public client**: người dùng có thể xem file thực thi, cấu hình hoặc bộ nhớ của tiến trình nên ứng dụng không thể giữ một client secret dùng chung như bí mật. PKCE ràng buộc authorization code với giao dịch do chính CLI khởi tạo. Trình duyệt hệ thống giữ phần nhập mật khẩu, MFA và consent; CLI chỉ nhận kết quả qua callback cục bộ đã được kiểm soát.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, cần phân biệt đăng nhập CLI có trình duyệt với luồng dành cho thiết bị không có khả năng nhận callback. Bài học này áp dụng cho CLI đa nền tảng, không phụ thuộc Java, Spring hay một framework cụ thể.

## Vì sao CLI nên dùng trình duyệt hệ thống?

CLI có thể mở trình duyệt mặc định của hệ điều hành để người dùng tương tác trực tiếp với authorization server. Trình duyệt hệ thống có sẵn cookie, password manager, MFA, passkey và các biện pháp bảo vệ mà ứng dụng không nên tự xây dựng lại.

Các lợi ích chính:

- Mật khẩu, passkey và bước MFA được nhập tại trang của identity provider, không nhập vào prompt do CLI tự dựng.
- Người dùng có thể kiểm tra domain của authorization server và consent trước khi chấp thuận.
- CLI không phải nhúng một browser engine hoặc tự quản lý biểu mẫu đăng nhập.
- Phiên đăng nhập và chính sách SSO có thể được dùng lại theo khả năng của trình duyệt.
- Việc cập nhật bảo mật trình duyệt được quản lý độc lập với vòng đời phát hành CLI.

Không nên nhúng trang đăng nhập trong webview do ứng dụng kiểm soát. Embedded user-agent làm giảm khả năng người dùng xác minh đích đến, có thể cho phép ứng dụng quan sát nội dung đăng nhập và thường không tương thích tốt với chính sách của identity provider. Với native app, bao gồm CLI, nên dùng external user-agent như trình duyệt hệ thống.

## CLI là public client

Client ID là định danh của CLI đã đăng ký với authorization server. Client ID có thể được phân phối cùng chương trình và không phải bí mật. Client secret nhúng trong binary, package, script cài đặt hoặc file cấu hình trên máy người dùng có thể bị trích xuất; vì vậy không được dùng nó làm bằng chứng xác thực client đáng tin cậy.

Một CLI native thường được đăng ký như public client và dùng Authorization Code Flow với PKCE. Nếu sản phẩm có backend riêng thực hiện toàn bộ OAuth exchange, backend đó có thể là confidential client, nhưng CLI cài trên máy người dùng vẫn không được giữ secret của backend.

Các nguyên tắc đăng ký:

- Dùng client registration dành riêng cho CLI hoặc native application.
- Chỉ cho phép redirect URI phù hợp với native app, chẳng hạn loopback IP redirect.
- Bật PKCE và yêu cầu phương thức S256.
- Giới hạn scope và resource/audience theo chức năng CLI.
- Không nhúng client secret hoặc private key dùng chung vào bản phát hành công khai.
- Tách client registration giữa môi trường thử nghiệm và production.

## Luồng Authorization Code với PKCE

Quy trình điển hình khi CLI có thể mở trình duyệt và lắng nghe callback cục bộ:

1. CLI tạo code_verifier ngẫu nhiên cho giao dịch hiện tại và tính code_challenge bằng S256.
2. CLI tạo state ngẫu nhiên; nếu request OIDC cần ràng buộc ID token thì tạo thêm nonce.
3. CLI mở một cổng loopback trên máy người dùng và đăng ký callback URI theo định dạng được authorization server chấp nhận.
4. CLI mở trình duyệt hệ thống đến authorization endpoint với client_id, redirect_uri, response_type=code, scope, state, code_challenge và code_challenge_method=S256.
5. Người dùng xác thực và chấp thuận quyền tại trang của authorization server.
6. Authorization server chuyển trình duyệt về loopback callback với authorization code và state.
7. CLI xác minh state, nhận code và gửi code cùng code_verifier đến token endpoint qua TLS.
8. Authorization server kiểm tra code, redirect URI, client và PKCE; nếu hợp lệ thì trả token response.
9. CLI xác minh ID token nếu đang dùng OIDC, rồi lưu token theo chính sách an toàn của hệ điều hành.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant CLI as CLI trên máy
    participant B as Trình duyệt hệ thống
    participant AS as Authorization server
    CLI->>CLI: Tạo verifier, challenge S256 và state
    CLI->>CLI: Mở loopback callback
    CLI->>B: Mở authorization request
    B->>AS: Authorization Code + PKCE
    AS->>U: Xác thực và consent
    AS-->>B: Redirect về loopback với code và state
    B-->>CLI: Callback cục bộ
    CLI->>CLI: Kiểm tra state
    CLI->>AS: Đổi code với verifier qua TLS
    AS-->>CLI: Token response
~~~

PKCE chứng minh bên đổi code đang giữ verifier của giao dịch. State liên kết callback với giao dịch đang chờ và giảm nguy cơ CSRF hoặc callback bị chèn. Nonce ràng buộc ID token với OIDC request. Ba giá trị có vai trò riêng và không thay thế lẫn nhau.

## Loopback redirect URI

CLI native thường không có domain công khai để nhận callback. Một lựa chọn là mở HTTP listener chỉ gắn vào loopback interface trên máy người dùng, rồi dùng redirect URI trỏ về địa chỉ loopback, ví dụ:

~~~text
http://127.0.0.1:{port}/callback
http://[::1]:{port}/callback
~~~

Port có thể được chọn động khi CLI khởi chạy. RFC 8252 cho phép authorization server áp dụng quy tắc đặc biệt cho port của loopback redirect URI trong native app; client vẫn phải tuân theo cách đăng ký và chính sách cụ thể của OP. Không tự mở rộng quy tắc này cho redirect URI web thông thường.

Các biện pháp bảo vệ callback:

- Chỉ bind listener vào loopback, không bind vào mọi network interface như 0.0.0.0.
- Dùng port ngẫu nhiên hoặc port tạm thời phù hợp và đóng listener ngay sau khi nhận callback hoặc timeout.
- Kiểm tra state trước khi chấp nhận authorization response.
- Chỉ xử lý một callback hợp lệ cho giao dịch đang chờ; từ chối callback lặp lại hoặc không khớp.
- Không ghi code, state, token hoặc URL callback đầy đủ vào log.
- Không phục vụ nội dung web tùy ý từ listener cục bộ; trả một trang hoàn tất ngắn gọn rồi đóng listener.
- Không nhận callback từ host ngoài loopback hoặc chuyển tiếp callback đến URL do người dùng cung cấp.

Không để listener tồn tại lâu hơn cần thiết. Một tiến trình khác trên cùng máy có thể thử kết nối đến loopback port; state ngẫu nhiên, PKCE verifier và việc kiểm tra callback giúp giảm nguy cơ chèn phản hồi. PKCE cũng bảo vệ code nếu kẻ khác quan sát được callback nhưng không có verifier.

## Trình tự tạo PKCE và xử lý callback

CLI tạo verifier mới cho mỗi lần đăng nhập. Verifier không được hard-code hoặc tái sử dụng giữa các phiên. Challenge S256 được gửi qua front-channel; verifier chỉ được gửi đến token endpoint khi đổi code.

~~~text
code_verifier = secure_random_string()
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

Authorization request minh họa:

~~~text
response_type=code
client_id=cli-client
redirect_uri=http://127.0.0.1:49152/callback
scope=openid profile api.read
state=<random-state>
nonce=<random-nonce>
code_challenge=<s256-challenge>
code_challenge_method=S256
~~~

Token request minh họa:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=cli-client&
code=<authorization-code>&
redirect_uri=http%3A%2F%2F127.0.0.1%3A49152%2Fcallback&
code_verifier=<original-verifier>
~~~

Ví dụ chỉ minh họa cấu trúc; CLI phải dùng endpoint, redirect URI, scope và tham số được client registration hỗ trợ. Public client không gửi client secret. Giao tiếp với token endpoint phải qua TLS.

## Khi không thể dùng loopback callback

Một số môi trường CLI không thể mở cổng loopback hoặc nhận kết nối callback, ví dụ:

- Máy chủ headless chỉ có SSH terminal.
- Container hoặc môi trường build không có trình duyệt và không thể mở cổng về máy người dùng.
- Thiết bị hạn chế giao diện hoặc chính sách mạng chặn loopback callback.
- Người dùng đang làm việc từ terminal từ xa mà trình duyệt chạy trên máy khác.

Trong trường hợp đó, có thể dùng **Device Authorization Grant** (Device Flow) nếu authorization server hỗ trợ và client được phép sử dụng. CLI yêu cầu device code và user code, hiển thị verification URI cùng mã cho người dùng. Người dùng mở trình duyệt trên thiết bị có khả năng tương tác, nhập mã và hoàn tất xác thực/consent. CLI polling token endpoint theo interval được trả về cho đến khi hoàn tất, hết hạn hoặc bị từ chối.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant CLI as CLI headless
    participant AS as Authorization server
    CLI->>AS: Device authorization request
    AS-->>CLI: device_code, user_code, verification_uri, expires_in
    CLI-->>U: Hiển thị URL và user_code
    U->>AS: Mở URL trên thiết bị có trình duyệt
    U->>AS: Nhập mã và xác thực/consent
    CLI->>AS: Poll token endpoint theo interval
    AS-->>CLI: Pending hoặc token response
~~~

Device Flow là một grant riêng, không phải Authorization Code Flow với PKCE. Nó phù hợp khi thiết bị không thể nhận redirect callback. Không chọn Device Flow chỉ vì CLI có giao diện terminal; nếu CLI có thể mở trình duyệt và nhận loopback callback an toàn, Authorization Code + PKCE thường là lựa chọn phù hợp.

CLI không được tự động polling quá nhanh. Phải tuân thủ interval, xử lý authorization_pending, slow_down, access_denied và expired_token theo RFC 8628/nhà cung cấp. User code cần đủ ngắn để nhập nhưng không được log hoặc hiển thị lại không cần thiết.

## Chọn luồng theo môi trường CLI

| Môi trường | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Máy người dùng có browser và loopback | Authorization Code + PKCE S256 | Người dùng xác thực trong browser hệ thống; CLI nhận callback cục bộ |
| Máy headless hoặc SSH | Device Authorization Grant nếu OP hỗ trợ | Không cần callback đến máy chạy CLI |
| Container trong pipeline không có người dùng | Workload identity hoặc Client Credentials | Không nên buộc một người dùng tương tác để cấp quyền cho workload tự động |
| Tác vụ thay mặt người dùng trong môi trường tự động | Delegation/token exchange hoặc cơ chế được tổ chức phê duyệt | Cần giữ đúng danh tính, consent và phạm vi ủy quyền của người dùng |

Không dùng Resource Owner Password Credentials Grant để thay thế browser flow hoặc Device Flow. CLI không nên yêu cầu người dùng nhập mật khẩu OP vào prompt rồi chuyển mật khẩu cho token endpoint. Cách này làm ứng dụng xử lý credential người dùng và không tương thích tốt với MFA, passkey hoặc chính sách đăng nhập hiện đại.

## Token được sử dụng và lưu trữ như thế nào?

Sau khi nhận token response:

- Access token được gửi đến resource server phù hợp, trong Authorization header qua TLS.
- ID token chỉ dùng làm bằng chứng xác thực OIDC cho client; không gửi ID token đến API thay access token.
- Refresh token chỉ được dùng tại token endpoint nếu OP cấp và chính sách cho phép.
- Token phải được lưu ở vị trí phù hợp với hệ điều hành, ví dụ credential store/keychain hoặc kho bí mật do người dùng kiểm soát.
- Không lưu token trong URL, shell history, source control, file log hoặc thông báo lỗi.

CLI có thể hỗ trợ đăng nhập lại và logout. Khi logout, cần phân biệt xóa token cục bộ, kết thúc phiên tại OP và thu hồi grant/refresh token. Xóa file token không làm bản sao đã bị đánh cắp mất hiệu lực. Nếu OP hỗ trợ revocation endpoint, CLI có thể gọi endpoint theo quy trình và xác thực phù hợp trước khi xóa credential cục bộ.

Đối với token cache, cần gắn token với issuer, client ID, audience/resource, scope và tài khoản/subject phù hợp. Không dùng chung token giữa nhiều tài khoản hoặc API khác nhau. Khi token hết hạn, CLI dùng refresh token nếu được cấp; nếu không có refresh token, CLI yêu cầu người dùng thực hiện authorization flow lại.

## Bảo vệ terminal và môi trường thực thi

CLI hoạt động trong môi trường có thể lưu lịch sử lệnh, log CI, process list, shell trace và file cấu hình. Các biện pháp sau giúp giảm rò rỉ:

- Không nhận access token, refresh token hoặc client secret qua tham số dòng lệnh vì chúng có thể xuất hiện trong process list hoặc shell history.
- Không in token vào stdout/stderr; mặc định che giá trị nhạy cảm trong debug output.
- Không bật shell tracing hoặc HTTP wire logging ở production nếu có thể làm lộ Authorization header.
- Đặt quyền file credential chỉ cho tài khoản hệ điều hành cần sử dụng; ưu tiên keychain/credential manager khi có.
- Không đưa token vào biến môi trường nếu môi trường có thể ghi lại hoặc truyền sang tiến trình con ngoài ý muốn.
- Không ghi token vào artifact của pipeline, cache build, container image hoặc log tập trung.
- Có lệnh xem trạng thái đăng nhập chỉ hiển thị issuer, subject đã rút gọn, scope và thời hạn còn lại; không hiển thị token thô.
- Hỗ trợ xóa credential cục bộ và thu hồi token khi thiết bị bị mất hoặc người dùng không còn sử dụng CLI.

Trong môi trường CI/CD, ưu tiên workload identity hoặc cơ chế federation do nền tảng hỗ trợ thay vì lưu refresh token cá nhân trong secret variable dài hạn. Credential của workload cần giới hạn theo repository, environment, job, audience và thời gian hiệu lực.

## Ví dụ thực tế: CLI quản lý lịch

Một CLI cho phép người dùng xem lịch cá nhân từ Calendar API:

1. CLI đăng ký như public client và yêu cầu scope OIDC cùng scope đọc lịch tối thiểu.
2. CLI tạo PKCE verifier/challenge và state, mở loopback listener trên địa chỉ loopback.
3. CLI mở browser hệ thống; người dùng xác thực và xem consent tại OP.
4. Callback trả code và state. CLI kiểm tra state, đổi code với verifier và xác minh ID token.
5. CLI lưu access token/refresh token nếu được cấp vào credential store của hệ điều hành.
6. Khi người dùng chạy lệnh xem lịch, CLI gửi access token đến Calendar API.
7. Khi token gần hết hạn, CLI dùng refresh token theo chính sách hoặc yêu cầu người dùng đăng nhập lại.
8. Khi người dùng chạy lệnh logout, CLI xóa credential cục bộ và thực hiện revocation nếu OP hỗ trợ.

Nếu cùng CLI được chạy trên máy chủ SSH không có callback loopback, nó có thể chuyển sang Device Flow nếu OP cho phép. Cách chuyển luồng phải được công bố rõ cho người dùng; không được hạ cấp âm thầm sang một grant yếu hơn.

## Checklist triển khai

- [ ] Đăng ký CLI là public/native client; không nhúng client secret dùng chung.
- [ ] Ưu tiên trình duyệt hệ thống thay vì embedded webview.
- [ ] Dùng Authorization Code Flow với PKCE S256 khi có thể nhận loopback callback.
- [ ] Tạo verifier, state và nonce mới theo từng giao dịch phù hợp.
- [ ] Chỉ bind loopback listener vào 127.0.0.1 hoặc ::1; đóng listener sau callback/timeout.
- [ ] Kiểm tra state và chỉ chấp nhận callback đang chờ.
- [ ] Gửi verifier chỉ đến token endpoint qua TLS.
- [ ] Xác minh ID token đầy đủ khi dùng OIDC; dùng access token cho API.
- [ ] Dùng Device Authorization Grant cho môi trường headless nếu OP hỗ trợ, tuân thủ polling interval.
- [ ] Không dùng password grant hoặc yêu cầu người dùng nhập mật khẩu OP vào CLI.
- [ ] Lưu token trong credential store phù hợp; tránh log, URL, shell history và process arguments.
- [ ] Có quy trình logout, xóa credential và thu hồi token/grant.
- [ ] Dùng workload identity/federation cho automation khi nền tảng hỗ trợ.

## Tự kiểm tra

1. Vì sao CLI cài trên máy người dùng thường là public client?
2. Trình duyệt hệ thống có lợi ích bảo mật gì so với embedded webview?
3. Loopback redirect URI hoạt động như thế nào và vì sao listener chỉ nên bind vào loopback?
4. PKCE, state và nonce bảo vệ những phần nào của giao dịch?
5. Khi nào CLI nên dùng Device Authorization Grant thay cho Authorization Code + PKCE?
6. Vì sao Client Credentials hoặc workload identity phù hợp hơn cho pipeline không có người dùng tương tác?
7. Những vị trí nào trong môi trường terminal/CI có thể làm lộ token và cách phòng tránh?

Người học nắm vững bài này khi có thể thiết kế đăng nhập CLI bằng browser hệ thống và Authorization Code + PKCE, bảo vệ loopback callback, chọn Device Flow cho môi trường headless khi phù hợp và quản lý token an toàn trong terminal cũng như automation.
