# Trình duyệt hệ thống thay cho embedded webview

Ứng dụng di động thường cần đưa người dùng đến nhà cung cấp danh tính (Identity Provider, IdP) để đăng nhập bằng OAuth 2.0 hoặc OpenID Connect (OIDC). Cách triển khai an toàn là mở **trình duyệt hệ thống hoặc user-agent bên ngoài do hệ điều hành kiểm soát**, thay vì nhúng trang đăng nhập trong một `WebView` do chính ứng dụng quản lý. Trình duyệt bên ngoài tạo ranh giới bảo mật rõ hơn giữa ứng dụng và trang xác thực, cho phép người dùng nhận biết domain đăng nhập, tận dụng phiên SSO của trình duyệt và hạn chế khả năng ứng dụng đọc hoặc can thiệp credential.

Ứng dụng native là **public client**: binary được cài trên thiết bị người dùng không thể giữ client secret lâu dài. Luồng đăng nhập phù hợp là Authorization Code Flow với PKCE, sử dụng external user-agent, redirect URI đã đăng ký và xác minh đầy đủ callback. PKCE bảo vệ authorization code khi bị chặn; `state` liên kết callback với giao dịch do ứng dụng khởi tạo; `nonce` liên kết ID token với yêu cầu OIDC. Các biện pháp này phối hợp với nhau, không thay thế nhau.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này giải thích lựa chọn trình duyệt hệ thống cho ứng dụng di động, cách chuyển từ app sang browser rồi quay lại, và các rủi ro khi dùng embedded webview. Nội dung áp dụng chung cho mobile app, không phụ thuộc Java, Spring hay Spring Security.

## 1. External user-agent và embedded webview

**External user-agent** là trình duyệt hoặc phiên xác thực do hệ điều hành hay một ứng dụng trình duyệt độc lập cung cấp. Ứng dụng di động chuyển người dùng sang đó để thực hiện đăng nhập, rồi nhận kết quả qua redirect URI đã đăng ký. Ví dụ về hình thức triển khai gồm mở trình duyệt mặc định, browser tab tùy chỉnh do trình duyệt cung cấp, hoặc phiên xác thực hệ thống chuyên dụng.

**Embedded webview** là thành phần hiển thị web được nhúng bên trong giao diện của ứng dụng. Ứng dụng thường có quyền kiểm soát vòng đời, cấu hình, nội dung và khả năng tương tác với webview. Chính mức kiểm soát này làm webview không phù hợp để thu thập credential của người dùng tại authorization endpoint.

| Tiêu chí | Trình duyệt hệ thống / external user-agent | Embedded webview |
|---|---|---|
| Ranh giới bảo mật | Được quản lý bởi browser/OS, tách khỏi ứng dụng gọi | Nằm trong tiến trình hoặc vùng điều khiển của ứng dụng |
| Credential người dùng | Người dùng nhập tại domain của IdP trong browser | Ứng dụng có thể kiểm soát hoặc quan sát trang nhập liệu |
| Cookie và SSO | Có thể dùng phiên browser hiện có theo chính sách browser | Thường có cookie store riêng, không chia sẻ SSO với browser mặc định |
| Nhận biết domain | Browser hiển thị domain và tín hiệu bảo mật quen thuộc | Ứng dụng có thể giả lập thanh địa chỉ hoặc che domain |
| Can thiệp nội dung | Ứng dụng gọi không nên đọc/tiêm script vào trang xác thực | Ứng dụng thường có khả năng inject JavaScript, đọc URL hoặc quan sát nội dung |
| Tính tương thích IdP | Phù hợp với luồng đăng nhập được thiết kế cho browser | Nhiều IdP chặn embedded user-agent vì rủi ro bảo mật |
| Trải nghiệm | Có chuyển cảnh giữa app và browser, nhưng hỗ trợ SSO tốt hơn | Có vẻ liền mạch trong app nhưng làm yếu ranh giới tin cậy |

RFC 8252 khuyến nghị ứng dụng native dùng external user-agent cho authorization request. Ứng dụng không nên tự dựng một trang đăng nhập giống IdP hoặc yêu cầu người dùng nhập mật khẩu IdP vào giao diện do ứng dụng kiểm soát.

## 2. Vì sao không dùng embedded webview để đăng nhập?

Ứng dụng nhúng webview có thể có khả năng kiểm soát cao hơn người dùng nhận biết. Nếu người dùng nhập mật khẩu, passkey fallback hoặc mã MFA trong webview, ứng dụng có thể có khả năng đọc nội dung form, quan sát URL, chụp nội dung hoặc chèn script tùy cấu hình và nền tảng. Ngay cả khi nhà phát triển ứng dụng không có ý định xấu, thư viện, plugin hoặc thành phần bị xâm nhập cũng có thể làm rò rỉ credential.

Các rủi ro chính:

- **Credential interception:** ứng dụng hoặc mã trong webview quan sát dữ liệu người dùng nhập.
- **UI spoofing:** ứng dụng có thể vẽ giao diện giống browser nhưng che domain thật, khiến người dùng khó phát hiện trang giả.
- **JavaScript injection:** bridge giữa native code và web content có thể tạo đường truy cập dữ liệu ngoài dự kiến.
- **Cookie isolation:** cookie store riêng làm SSO không hoạt động như người dùng mong đợi và thúc đẩy ứng dụng tự xử lý credential.
- **Phishing khó nhận biết:** người dùng không có tín hiệu domain/chứng thư quen thuộc của browser độc lập.
- **IdP policy bypass:** một số nhà cung cấp có thể chặn embedded user-agent để ngăn ứng dụng quan sát credential.
- **Khó cập nhật bảo mật:** webview, bridge và browser engine có thể theo vòng đời cập nhật khác nhau.

Không nên coi việc tắt JavaScript bridge hoặc ẩn một số API là đủ để biến embedded webview thành external user-agent. Mô hình tin cậy vẫn khác: ứng dụng kiểm soát container hiển thị trang đăng nhập.

## 3. Các dạng external user-agent trên mobile

Tùy hệ điều hành, ứng dụng có thể dùng một trong các hình thức sau:

- **System browser:** mở ứng dụng trình duyệt mặc định bằng cơ chế điều hướng của hệ điều hành.
- **Browser-provided custom tab/session:** mở một tab hoặc phiên browser do trình duyệt cung cấp, vẫn giữ giao diện và bảo vệ của browser.
- **System authentication session:** API xác thực của hệ điều hành trình bày nội dung web bằng một phiên được quản lý riêng, có quy tắc cookie và callback của nền tảng.

Các hình thức cụ thể có thể có tên và hành vi khác nhau giữa hệ điều hành, phiên bản và browser. Điểm quan trọng là trang xác thực được hiển thị trong user-agent bên ngoài mà ứng dụng không có quyền tùy ý đọc credential hoặc điều khiển nội dung trang.

### Chọn browser/session phù hợp

Ứng dụng cần cân nhắc:

- User-agent có được nền tảng công nhận là external user-agent cho native authorization không?
- Có hiển thị domain và chứng thư/HTTPS của IdP rõ ràng không?
- Có hỗ trợ redirect trở lại ứng dụng theo cơ chế an toàn không?
- Phiên browser có được chia sẻ với các ứng dụng khác theo policy và kỳ vọng SSO không?
- Người dùng có thể hủy hoặc chuyển về ứng dụng rõ ràng không?
- Cơ chế có được cập nhật bảo mật cùng hệ điều hành/browser không?

Không tự xây một browser container rồi gọi nó là system browser. Nếu một SDK xác thực cung cấp API hệ thống, cần xác minh SDK thực sự sử dụng external user-agent theo hướng dẫn nền tảng và RFC 8252.

## 4. Ứng dụng native là public client

Ứng dụng mobile được phân phối đến thiết bị người dùng. Người dùng có thể giải nén package, phân tích binary, quan sát network, chạy thiết bị đã root/jailbreak hoặc trích xuất cấu hình. Vì vậy, bất kỳ `client_secret` nào nhúng trong ứng dụng đều có thể bị lấy ra.

Các nguyên tắc:

- Đăng ký ứng dụng mobile là public client.
- Không nhúng client secret hoặc private key dùng chung trong binary.
- Dùng Authorization Code Flow với PKCE `S256`.
- AS phải hỗ trợ và thực thi PKCE; không chỉ dựa vào client tự khai báo.
- Dùng redirect URI theo đúng loại ứng dụng native và đăng ký chính xác.
- Không dùng Implicit Flow cho ứng dụng mới.
- Không dùng Resource Owner Password Credentials Grant để ứng dụng thu thập mật khẩu IdP.
- Access token chỉ dùng cho API có audience phù hợp; ID token chỉ dùng để xác minh đăng nhập OIDC.

`client_id` là định danh public, không phải bí mật. Bảo vệ client registration bằng cách giới hạn redirect URI, grant type, scope, resource và chính sách token.

## 5. Authorization Code Flow với PKCE trên mobile

Một giao dịch đăng nhập điển hình:

1. Ứng dụng tạo `state` ngẫu nhiên để liên kết callback với request.
2. Nếu dùng OIDC, ứng dụng tạo `nonce` ngẫu nhiên.
3. Ứng dụng sinh `code_verifier` ngẫu nhiên có entropy cao.
4. Tính `code_challenge = BASE64URL(SHA256(code_verifier))` và dùng `code_challenge_method=S256`.
5. Lưu `state`, `nonce`, `code_verifier` cùng transaction ID trong bộ nhớ hoặc kho tạm phù hợp, có thời hạn ngắn.
6. Mở authorization request trong external user-agent.
7. Người dùng xác thực và consent trực tiếp tại IdP.
8. IdP redirect về URI đã đăng ký với authorization code và state, hoặc trả lỗi.
9. Ứng dụng nhận callback, kiểm tra state, xác nhận transaction còn hiệu lực và chưa được xử lý.
10. Ứng dụng gửi authorization code cùng `code_verifier` đến token endpoint.
11. Ứng dụng xác minh ID token nếu có OIDC, rồi lưu token theo chính sách an toàn của nền tảng.

```mermaid
sequenceDiagram
    participant App as Mobile App
    participant Browser as System Browser
    participant OP as Authorization Server / OP
    participant API as Resource Server
    App->>App: Sinh state, nonce, code_verifier
    App->>App: Tính code_challenge S256
    App->>Browser: Mở authorization request
    Browser->>OP: /authorize + PKCE + state + nonce
    OP->>Browser: Đăng nhập và consent
    OP-->>Browser: Redirect URI với code + state
    Browser-->>App: Deep link / app link callback
    App->>App: Kiểm tra state và transaction
    App->>OP: /token với code + code_verifier
    OP-->>App: ID token + access token
    App->>App: Xác minh ID token và lưu token an toàn
    App->>API: API request với access token
    API-->>App: Response theo quyền được cấp
```

Ví dụ authorization request rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Đây là ví dụ minh họa. Redirect URI thực tế phải theo client registration và cơ chế callback đã chọn. Không dùng client secret trong token request của public native client.

## 6. PKCE, state và nonce bảo vệ các rủi ro khác nhau

Ba giá trị này thường được dùng cùng nhau nhưng có mục đích riêng:

| Giá trị | Mục đích | Kiểm tra ở đâu? |
|---|---|---|
| `code_verifier` / `code_challenge` | Ràng buộc authorization code với client khởi tạo giao dịch, giảm nguy cơ code interception | AS kiểm tra verifier khi đổi code |
| `state` | Liên kết callback với authorization request do app khởi tạo, chống CSRF/login CSRF và nhầm giao dịch | Ứng dụng kiểm tra callback khớp transaction |
| `nonce` | Liên kết ID token với authentication request OIDC, chống phát lại/gắn ID token sai giao dịch | Ứng dụng kiểm tra claim nonce trong ID token |

PKCE không thay thế `state`; `state` không thay thế `nonce`; `nonce` không chứng minh authorization code thuộc client. Ứng dụng cần triển khai tất cả thành phần phù hợp với flow.

Mỗi lần đăng nhập phải có state, nonce và verifier mới. Không tái sử dụng verifier hoặc nonce giữa các giao dịch, kể cả khi người dùng nhấn “Thử lại”. AS nên yêu cầu `S256`; không hạ xuống `plain` chỉ để tương thích khi không có lý do và policy được đánh giá.

## 7. Redirect URI và callback về ứng dụng

Sau khi người dùng xác thực trong browser, authorization server cần chuyển kết quả về ứng dụng native. Cơ chế redirect có ảnh hưởng trực tiếp đến việc ứng dụng nào nhận được authorization code.

Các kiểu URI thường gặp:

- **Claimed HTTPS URI:** domain HTTPS được liên kết đã xác minh với ứng dụng, ví dụ Android App Links hoặc Apple Universal Links. Đây thường là lựa chọn tốt vì hệ điều hành có thể xác định ứng dụng sở hữu domain.
- **Private-use URI scheme:** scheme riêng của ứng dụng, thường theo dạng reverse-domain, ví dụ `com.example.app:/oauth2redirect`. Cần đăng ký chính xác và dùng PKCE để giảm rủi ro code bị ứng dụng khác chặn.
- **Loopback redirect:** thường phù hợp với ứng dụng native chạy trên máy tính, không phải lựa chọn mặc định cho mobile. Ứng dụng lắng nghe trên loopback interface với port được cấp theo quy tắc phù hợp.

Không dùng wildcard redirect URI rộng. AS phải so khớp redirect URI theo quy tắc đăng ký của client. Ứng dụng không được nhận callback từ mọi host/path chỉ vì query có `code`.

### Claimed HTTPS links

Claimed HTTPS links liên kết một domain với ứng dụng qua cơ chế xác minh của nền tảng. Khi browser redirect về URL thuộc domain đó, hệ điều hành có thể mở đúng ứng dụng đã xác minh thay vì cho ứng dụng bất kỳ chiếm scheme.

Ưu điểm:

- Khó bị ứng dụng khác chiếm callback hơn custom scheme không được bảo vệ.
- Người dùng có thể mở URL trong browser nếu app chưa cài.
- Domain có thể được xác minh qua cơ chế liên kết app-domain của hệ điều hành.

Vẫn cần kiểm tra state, transaction và PKCE. Claimed HTTPS link không thay thế các kiểm tra giao thức; cấu hình association file/domain sai hoặc bị chiếm quyền cũng tạo rủi ro.

### Private-use URI scheme

Custom scheme có thể bị ứng dụng khác đăng ký cùng scheme trên thiết bị, tùy hệ điều hành và cách xử lý. Nếu hai ứng dụng cùng khai báo scheme, callback có thể được chuyển đến ứng dụng không mong muốn hoặc người dùng thấy lựa chọn ứng dụng mơ hồ.

PKCE ngăn ứng dụng chặn callback tự đổi authorization code nếu nó không có verifier. Tuy vậy, ứng dụng độc hại vẫn có thể gây từ chối dịch vụ, theo dõi một phần thông tin callback hoặc lừa người dùng. Vì vậy cần dùng scheme duy nhất theo quy ước, redirect URI chính xác và ưu tiên claimed HTTPS link khi nền tảng hỗ trợ.

## 8. Kiểm tra callback an toàn

Khi ứng dụng nhận deep link/app link, không lập tức tin `code` hoặc tạo phiên. Quy trình:

1. Xác định callback đúng scheme/host/path đã đăng ký.
2. Tra cứu transaction đang chờ tương ứng với state.
3. So sánh `state` chính xác và bảo đảm transaction chưa hết hạn/chưa được dùng.
4. Nếu callback chứa `error`, xử lý lỗi theo giao thức; không gọi token endpoint.
5. Nếu có `code`, chỉ đổi code bằng `code_verifier` thuộc transaction đó.
6. Xóa transaction sau khi xử lý, kể cả khi lỗi, để callback phát lại không dùng được.
7. Xác minh ID token: chữ ký, issuer, audience, thời hạn, nonce và các claim theo OIDC.
8. Chỉ tạo hoặc cập nhật phiên người dùng sau khi toàn bộ kiểm tra đạt.

Không lấy `code_verifier` từ callback URL. Verifier phải đến từ transaction do ứng dụng khởi tạo và lưu trước khi mở browser. Không dùng `state` như nơi chứa dữ liệu tùy ý chưa được bảo vệ.

## 9. Trải nghiệm SSO và cookie browser

Một lợi ích của external user-agent là có thể tận dụng phiên đăng nhập hiện có tại IdP theo chính sách browser và nền tảng. Người dùng có thể đã đăng nhập trong browser cho một ứng dụng khác, nên lần đăng nhập tiếp theo có thể không cần nhập lại credential.

Embedded webview thường có cookie store riêng, nên không nhất thiết nhìn thấy phiên trong browser mặc định. Điều này làm người dùng phải đăng nhập lại và có thể khiến nhà phát triển tìm cách sao chép cookie hoặc credential giữa các môi trường. Không nên sao chép cookie IdP từ browser vào ứng dụng hoặc webview.

SSO vẫn phụ thuộc vào:

- Chính sách cookie và session của IdP.
- User-agent mà hệ điều hành mở.
- Người dùng có chọn phiên xác thực tạm thời/ephemeral hay không.
- Chính sách đăng nhập lại, MFA, consent và `prompt`.
- Phiên OP còn hiệu lực và browser có gửi cookie trong ngữ cảnh đó không.

Không cam kết rằng external browser luôn đăng nhập im lặng. Nếu IdP yêu cầu xác thực lại, consent hoặc chọn tài khoản, ứng dụng phải cho phép tương tác. Không phụ thuộc hidden webview/iframe để ép silent SSO.

## 10. Xác minh ID token và sử dụng access token

Sau khi đổi authorization code, ứng dụng OIDC có thể nhận ID token và access token. Hai token có mục đích khác nhau:

| Token | Dành cho ai? | Sử dụng |
|---|---|---|
| ID token | OIDC client/mobile app | Xác minh sự kiện đăng nhập và danh tính theo OIDC |
| Access token | Resource server/API | Truy cập API đúng audience và scope |
| Refresh token nếu được cấp | Token endpoint | Xin access token mới theo grant đã cấp |

Ứng dụng phải xác minh ID token theo cấu hình OP: chữ ký, issuer, audience có client ID, thời hạn, nonce và các quy tắc khác theo OIDC. Không chỉ decode payload rồi tin `sub` hoặc `email`.

Access token chỉ gửi đến API/resource server mà nó được phát hành cho. API xác minh issuer, chữ ký hoặc introspection, audience, thời hạn, scope và policy tài nguyên. Không gửi ID token đến API như bearer credential.

## 11. Lưu token an toàn trên thiết bị

Sau khi đăng nhập, ứng dụng cần bảo vệ token khỏi ứng dụng khác, backup không an toàn, log, crash report và truy cập trái phép trên thiết bị.

Nguyên tắc:

- Dùng kho lưu trữ bảo mật do hệ điều hành cung cấp cho token cần lưu qua lần chạy, chẳng hạn credential/key store gắn với bảo vệ thiết bị.
- Không hard-code client secret hoặc private key dùng chung trong ứng dụng.
- Không lưu token trong log, analytics, clipboard, screenshot hoặc URL.
- Hạn chế thời gian access token tồn tại trong bộ nhớ và dùng token có lifetime phù hợp.
- Cân nhắc khóa theo trạng thái thiết bị, biometric hoặc user presence theo chính sách sản phẩm.
- Bảo vệ dữ liệu backup/restore; không để token được sao lưu sang thiết bị khác ngoài ý muốn.
- Xóa token khi logout hoặc khi tài khoản/thiết bị bị thu hồi theo policy.
- Dùng refresh token rotation hoặc sender constraint nếu AS hỗ trợ và client được phép nhận refresh token.

Kho bảo mật của hệ điều hành giảm rủi ro trích xuất token, nhưng không bảo vệ hoàn toàn khi thiết bị bị chiếm quyền điều khiển hoặc ứng dụng đang chạy bị instrument. Cần threat model cho thiết bị root/jailbreak, malware, debug build và backup.

## 12. Refresh token trên native app

Refresh token có thể giúp ứng dụng duy trì phiên mà không cần người dùng đăng nhập thường xuyên, nhưng nó là credential có giá trị cao. Với public native client, cần tuân theo OAuth Security Best Current Practice và chính sách AS:

- Nếu AS cấp refresh token, áp dụng rotation hoặc sender constraint theo khả năng hỗ trợ.
- Khi rotation thành công, cập nhật refresh token mới một cách nguyên tử; không tiếp tục dùng token cũ.
- Tránh nhiều request đồng thời refresh bằng cùng một token.
- Nếu phát hiện reuse hoặc nhận `invalid_grant`, dừng retry token cũ và yêu cầu authorization mới khi cần.
- Giới hạn absolute lifetime và idle timeout.
- Thu hồi refresh token khi logout hoặc khi thiết bị bị mất/thu hồi theo policy.
- Không giả định refresh token còn hiệu lực đồng nghĩa phiên browser/OP vẫn đang hoạt động.

Ứng dụng native không dùng Client Credentials cho đăng nhập người dùng. Client Credentials dành cho workload confidential; mobile app cài trên thiết bị người dùng không thể bảo vệ client secret dùng chung.

## 13. Logout và thu hồi phiên trên mobile

Logout có thể gồm nhiều hành động khác nhau:

- Xóa trạng thái phiên cục bộ của ứng dụng.
- Xóa access token/refresh token khỏi kho lưu trữ an toàn.
- Gửi refresh token đến revocation endpoint nếu AS hỗ trợ và policy yêu cầu.
- Kết thúc phiên OP qua cơ chế OIDC logout nếu cần.
- Thu hồi phiên/thiết bị ở server-side theo chức năng quản lý tài khoản.

Xóa token khỏi thiết bị không tự động thu hồi token ở AS. Thu hồi refresh token không nhất thiết lập tức làm access token JWT đã phát hành mất hiệu lực nếu API chỉ xác minh chữ ký và `exp`. Hệ thống cần access token lifetime ngắn, introspection/denylist hoặc cơ chế kiểm tra trạng thái khi cần thu hồi nhanh.

Với thiết bị bị mất, người dùng hoặc quản trị viên cần có cách thu hồi phiên/thiết bị từ một kênh khác. Không phụ thuộc vào việc ứng dụng bị mất có thể tự gửi logout request.

## 14. Chuyển app-browser và xử lý hủy

Khi mở browser, ứng dụng cần duy trì trạng thái UX rõ ràng:

- Hiển thị rằng người dùng đang được chuyển đến domain IdP đã cấu hình.
- Cho phép quay lại ứng dụng hoặc hủy đăng nhập.
- Không coi việc người dùng quay lại app là thành công nếu chưa có callback hợp lệ.
- Xử lý callback lỗi, hủy browser, timeout và mất kết nối.
- Dọn transaction data khi hủy hoặc hết hạn.
- Nếu người dùng bắt đầu lại, sinh state, nonce và PKCE verifier mới.

Không để ứng dụng tiếp tục dùng một callback cũ chỉ vì hệ điều hành gửi lại deep link sau khi app được khởi chạy lại. Transaction cần trạng thái một lần, deadline và ràng buộc state.

## 15. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng embedded webview cho trang đăng nhập | App có thể quan sát credential, cookie và nội dung trang | Dùng external user-agent theo RFC 8252 |
| Nhúng client secret trong binary | Secret có thể bị trích xuất | Đăng ký public client và dùng PKCE |
| Dùng Implicit Flow | Token xuất hiện trong redirect và khó bảo vệ hơn | Authorization Code Flow + PKCE |
| Không dùng PKCE hoặc dùng `plain` tùy tiện | Authorization code có thể bị chặn và đổi | Dùng `S256`, AS thực thi PKCE |
| Không kiểm tra state | Callback có thể bị gắn nhầm giao dịch hoặc CSRF | State ngẫu nhiên, kiểm tra chính xác và một lần |
| Không kiểm tra nonce | ID token có thể bị phát lại/gắn nhầm giao dịch | Nonce mới và kiểm tra claim trong ID token |
| Custom scheme dùng chung hoặc quá phổ biến | Ứng dụng khác có thể chiếm callback | Claimed HTTPS link khi có thể; scheme duy nhất và PKCE |
| Tin callback chỉ vì có `code` | Deep link giả có thể kích hoạt xử lý sai | Kiểm tra scheme/host/path, state và transaction |
| Lưu verifier hoặc token trong log | Rò rỉ credential | Redact log, lưu tạm và xóa sau giao dịch |
| Dùng ID token gọi API | Token có audience cho client, không phải API | Dùng access token đúng audience |
| Copy cookie từ browser sang app/webview | Vi phạm ranh giới phiên và làm lộ credential | Để browser quản lý cookie, dùng redirect callback |
| Dùng Client Credentials trong mobile app | Secret không thể giữ kín | Authorization Code + PKCE cho user login |
| Refresh đồng thời bằng cùng token | Có thể kích hoạt reuse detection | Single-flight refresh và lưu successor nguyên tử |
| Chỉ xóa token cục bộ khi logout | Token server-side có thể còn hoạt động | Revocation và quản lý phiên server-side theo policy |

## 16. Danh sách kiểm tra triển khai

- Ứng dụng có dùng external user-agent/system browser thay cho embedded webview không?
- Domain IdP có được hiển thị rõ trong browser độc lập không?
- Ứng dụng có được đăng ký là public client và không nhúng client secret không?
- Authorization Code Flow có dùng PKCE `S256` và AS có bắt buộc kiểm tra verifier không?
- Mỗi giao dịch có state, nonce và verifier mới không?
- Redirect URI có được đăng ký chính xác và phù hợp cơ chế callback của nền tảng không?
- Có ưu tiên claimed HTTPS links khi nền tảng hỗ trợ không?
- Nếu dùng private-use scheme, scheme có đủ đặc thù và callback có được bảo vệ bằng PKCE không?
- Callback có kiểm tra scheme/host/path, state, transaction expiry và trạng thái one-time không?
- Callback lỗi/hủy có được xử lý mà không tạo phiên giả không?
- ID token có được xác minh chữ ký, issuer, audience, thời hạn và nonce không?
- Access token có chỉ được gửi đến resource server đúng audience không?
- Token có được lưu trong kho bảo mật phù hợp của hệ điều hành, không ghi log hoặc backup ngoài ý muốn không?
- Refresh token có rotation/sender constraint, lifetime và xử lý reuse phù hợp không?
- Logout có xóa token cục bộ và revoke phiên/token theo policy không?
- Có kiểm thử app link bị chiếm, callback giả, code interception, state mismatch, nonce mismatch, browser cancel và device mất không?

## 17. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 for Native Apps – RFC 8252:** yêu cầu dùng external user-agent cho ứng dụng native và các dạng redirect URI.
- **OAuth 2.0 – RFC 6749:** Authorization Code Grant, public client và token endpoint.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** ràng buộc authorization code với client khởi tạo giao dịch.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị hiện hành về PKCE, redirect, refresh token và bảo vệ OAuth client.
- **OpenID Connect Core 1.0:** authentication request, ID token, nonce và xác minh danh tính.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token tại authorization server.

External user-agent giữ trang xác thực trong ranh giới của browser/OS thay vì để ứng dụng native kiểm soát credential. Kết hợp trình duyệt hệ thống với Authorization Code Flow, PKCE `S256`, state, nonce và redirect URI an toàn giúp giảm nguy cơ credential interception, code interception và callback giả mạo. Sau khi quay lại ứng dụng, chỉ tạo phiên khi callback và token đã được xác minh đầy đủ; access token, refresh token và session tiếp tục được bảo vệ theo vòng đời riêng.
