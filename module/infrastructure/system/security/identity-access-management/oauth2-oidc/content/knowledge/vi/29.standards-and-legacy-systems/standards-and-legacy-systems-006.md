# Vì sao không dùng luồng cũ làm lựa chọn mặc định cho thiết kế mới

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi trong ứng dụng web, mobile và dịch vụ. Bài này giải thích vì sao một số luồng OAuth/OIDC từng phổ biến không còn phù hợp làm mặc định cho hệ thống mới, cách chọn luồng hiện đại và cách chuyển đổi hệ thống đang vận hành.

Các thuật ngữ và hướng dẫn áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Một luồng được định nghĩa trong tiêu chuẩn không có nghĩa nó vẫn là lựa chọn an toàn cho mọi tình huống. Cần phân biệt luồng còn tồn tại để tương thích, luồng bị khuyến cáo tránh và luồng bị hướng dẫn bảo mật hiện hành cấm sử dụng.

## Tiêu chí đánh giá một luồng OAuth/OIDC

Khi chọn luồng, hãy xem xét nơi credential và token đi qua, thành phần nào có thể đọc chúng, client có giữ được bí mật hay không, và authorization server có thể áp dụng chính sách xác thực hiện đại hay không.

Một thiết kế tốt cần:

- Để người dùng nhập mật khẩu và thực hiện xác thực trực tiếp tại authorization server hoặc identity provider đáng tin cậy.
- Giảm việc đưa access token và ID token qua front channel hoặc URL.
- Ràng buộc authorization code với client khởi tạo giao dịch bằng PKCE.
- Ràng buộc phản hồi với yêu cầu ban đầu bằng `state`; với OIDC, kiểm tra `nonce` nếu đã gửi.
- Dùng redirect URI đã đăng ký chính xác và tránh open redirect.
- Giới hạn scope, audience/resource và thời hạn token theo tác vụ.
- Cho phép identity provider áp dụng MFA, passkey, SSO, federation, risk-based authentication và chính sách đăng nhập tập trung.
- Hỗ trợ thu hồi, kết thúc phiên, rotation và điều tra sự cố.

OAuth 2.0 Security Best Current Practice được công bố trong RFC 9700. Tài liệu này cập nhật khuyến nghị bảo mật cho OAuth 2.0, bao gồm việc tránh một số grant cũ và ưu tiên Authorization Code với PKCE trong nhiều loại client. Các phần dưới đây giải thích lý do kỹ thuật phía sau những khuyến nghị đó.

## Implicit Grant: không còn là lựa chọn mặc định cho ứng dụng trình duyệt

Implicit Grant từng được thiết kế cho public client chạy trong browser, nơi ứng dụng JavaScript nhận access token trực tiếp từ authorization endpoint mà không thực hiện bước đổi authorization code tại token endpoint.

Một request điển hình sử dụng `response_type=token`:

```http
GET /authorize?
  response_type=token&
  client_id=browser-app&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
  scope=orders.read&
  state=<random-state>
```

Sau khi người dùng xác thực, access token được trả về trong URI fragment của redirect, ví dụ:

```text
https://app.example.test/callback#access_token=<token>&token_type=Bearer&state=<state>
```

Fragment không được gửi trong HTTP request tới server theo quy tắc URL thông thường, nhưng JavaScript trên trang callback có thể đọc được. Điều này đưa token vào môi trường thực thi frontend và làm tăng rủi ro token bị lộ qua script độc hại, tiện ích mở rộng, mã bên thứ ba hoặc lỗi xử lý URL. Token dạng bearer bị lộ có thể được sử dụng bởi bên nắm giữ nó trong phạm vi quyền và thời hạn được cấp.

Implicit Grant không có bước đổi code để ràng buộc bằng PKCE. Dù có thể dùng `state`, luồng này không có cơ chế proof-of-possession cho authorization code vì không phát hành code. Việc token được trả qua front channel cũng làm việc kiểm soát, che giấu và thu hồi phức tạp hơn.

### Lựa chọn hiện đại: Authorization Code với PKCE

SPA và public client có thể dùng Authorization Code Flow với PKCE. Browser nhận authorization code qua redirect; client gửi code và `code_verifier` đến token endpoint qua HTTPS để nhận token. Access token và ID token không cần được gửi trực tiếp trong redirect URI.

```mermaid
sequenceDiagram
    participant B as Browser client
    participant AS as Authorization server
    participant API as Resource server
    B->>B: Tạo verifier, challenge và state
    B->>AS: Authorization request: response_type=code + challenge
    AS->>AS: Xác thực người dùng và xử lý consent
    AS-->>B: Redirect về callback với code + state
    B->>B: Kiểm tra state
    B->>AS: Token request: code + code_verifier
    AS->>AS: Kiểm tra PKCE và ràng buộc code
    AS-->>B: Access token (và ID token nếu OIDC)
    B->>API: API request với access token
    API->>API: Xác minh token, audience và scope
```

PKCE dùng `code_challenge_method=S256`; client tạo verifier ngẫu nhiên mới cho mỗi giao dịch. Authorization server lưu challenge cùng authorization code và kiểm tra verifier khi đổi code. Bên chỉ chặn được code mà không có verifier sẽ không thể đổi code thành token.

PKCE không tự ngăn XSS. Script độc hại chạy trong origin của ứng dụng vẫn có thể đọc verifier hoặc gọi API trong phiên người dùng. Vì vậy cần kết hợp PKCE với phòng chống XSS, bảo vệ token, CSP, quản lý phiên và giới hạn quyền.

## Resource Owner Password Credentials Grant: không dùng cho thiết kế mới

Resource Owner Password Credentials (ROPC), còn gọi là Password Grant, cho phép ứng dụng nhận trực tiếp username và password của người dùng rồi gửi chúng tới token endpoint để đổi lấy token.

Ví dụ cấu trúc request cũ:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=password&
username=alice&
password=<user-password>&
client_id=legacy-app&
scope=orders.read
```

Vấn đề cốt lõi là ứng dụng phải nhìn thấy mật khẩu của người dùng. Điều này mở rộng phạm vi tin cậy: người dùng phải giao credential cho ứng dụng, ứng dụng phải xử lý và truyền mật khẩu an toàn, và mọi lỗi log, telemetry, crash report hoặc xâm nhập ứng dụng có thể làm lộ mật khẩu. Người dùng cũng có thể bị khuyến khích nhập credential của identity provider vào một giao diện không thuộc identity provider.

ROPC làm suy yếu khả năng triển khai xác thực hiện đại:

- Identity provider khó kiểm soát đầy đủ tương tác đăng nhập, MFA, passkey, WebAuthn, federation và chính sách đăng nhập dựa trên rủi ro.
- Ứng dụng phải tự xử lý thay đổi mật khẩu, lỗi đăng nhập, khóa tài khoản, chính sách credential và các trường hợp xác thực đặc biệt.
- SSO và đăng nhập liên kết khó hoạt động đúng vì ứng dụng trực tiếp thu thập mật khẩu thay cho việc chuyển người dùng đến authorization server.
- Người dùng có thể dùng cùng mật khẩu ở nhiều dịch vụ; việc nhập mật khẩu vào ứng dụng bên thứ ba làm tăng nguy cơ phishing và tái sử dụng credential.
- Mật khẩu thường có vòng đời dài hơn access token; nếu bị lộ, kẻ tấn công có thể tiếp tục đăng nhập và xin token mới.

RFC 9700 nêu rõ Resource Owner Password Credentials grant **MUST NOT** được sử dụng. Vì vậy không nên giữ Password Grant như phương án dự phòng cho hệ thống mới hoặc cho client không tích hợp được luồng redirect.

### Thay thế ROPC bằng luồng phù hợp

Với ứng dụng có người dùng tương tác, dùng Authorization Code Flow với PKCE. Người dùng được chuyển đến authorization server để xác thực; ứng dụng không nhận mật khẩu. Với thiết bị có giao diện nhập liệu hạn chế, xem xét Device Authorization Grant theo RFC 8628. Với service-to-service không có người dùng, dùng Client Credentials Grant và thông tin xác thực workload phù hợp.

Không chuyển mật khẩu người dùng thành một loại token tùy chỉnh để tránh redirect. Điều đó chỉ chuyển rủi ro thu thập credential sang một giao thức riêng và làm mất lợi ích của identity provider.

## OIDC Implicit và Hybrid Flow: hiểu đúng phạm vi sử dụng

OIDC định nghĩa nhiều response type để phục vụ các kiến trúc khác nhau. Trong OIDC Implicit Flow, ID token và có thể cả access token được trả qua authorization endpoint/front channel. Trong Hybrid Flow, authorization response có thể chứa authorization code cùng một hoặc nhiều token tùy `response_type`.

Các luồng này được định nghĩa trong OIDC Core, nhưng không nên mặc định dùng chúng cho ứng dụng mới. Việc đưa token qua front channel làm tăng nơi token có thể xuất hiện và đòi hỏi client xử lý thêm quy tắc xác minh, nonce, hash claim và các điều kiện liên quan đến từng response type. Hybrid Flow cũng có nhiều biến thể và độ phức tạp cao hơn Authorization Code Flow.

Với phần lớn ứng dụng web và native mới, OIDC Authorization Code Flow là lựa chọn đơn giản và phù hợp hơn: authorization endpoint trả code; client đổi code tại token endpoint; client xác minh ID token nhận được theo OIDC. Khi dùng public client, áp dụng PKCE. Với confidential client, PKCE cũng là lớp bảo vệ bổ sung được khuyến nghị trong thực hành bảo mật hiện đại.

Hybrid Flow không đồng nghĩa bị cấm trong mọi trường hợp. Một hệ thống có yêu cầu giao thức cụ thể có thể cần nó, nhưng phải xác định rõ lý do, response type, rủi ro front-channel, quy tắc xác minh và khả năng tương thích. Không chọn chỉ vì luồng có vẻ giảm một request hoặc đã được thư viện cũ hỗ trợ.

## Embedded User-Agent và WebView đăng nhập

Một cách triển khai cũ là mở trang đăng nhập của authorization server trong WebView do chính ứng dụng kiểm soát. Cách này làm suy giảm ranh giới tin cậy vì ứng dụng có thể kiểm soát vùng hiển thị, quan sát điều hướng hoặc can thiệp vào tương tác đăng nhập. Người dùng khó phân biệt giao diện thật của identity provider với giao diện do ứng dụng dựng lại.

Với native app, RFC 8252 khuyến nghị dùng external user-agent, thường là browser hệ thống hoặc phiên xác thực hệ thống được nền tảng cung cấp. Cách này cho phép dùng phiên SSO, cơ chế bảo vệ của browser và giao diện xác thực do identity provider kiểm soát. Native app nhận kết quả qua redirect URI phù hợp và dùng PKCE.

Không dùng WebView nhúng như cách né callback hoặc khắc phục việc authorization server không hỗ trợ redirect. Hãy chọn app-claimed HTTPS, custom URI scheme có PKCE hoặc loopback redirect theo loại ứng dụng và tiêu chuẩn áp dụng.

## Các thực hành cũ cần thay đổi cùng với luồng

Chỉ đổi grant type mà giữ nguyên các thực hành yếu thì hệ thống vẫn có thể không an toàn. Khi nâng cấp, kiểm tra thêm:

| Thực hành cũ | Rủi ro | Thực hành nên dùng |
|---|---|---|
| Trả access token trong URL hoặc fragment | Token có thể lộ qua frontend, lịch sử, script hoặc hệ thống quan sát. | Dùng Authorization Code với PKCE; đổi code tại token endpoint. |
| Không dùng PKCE | Authorization code có thể bị chặn và đổi nếu không có ràng buộc bổ sung. | Bắt buộc PKCE với `S256` cho public client; cân nhắc cho confidential client. |
| Redirect URI wildcard hoặc open redirect | Code/token có thể bị chuyển đến nơi ngoài dự kiến. | Đăng ký redirect URI chính xác và loại bỏ open redirect. |
| Nhúng client secret vào SPA hoặc mobile app | Secret có thể bị trích xuất khỏi gói ứng dụng hoặc mã frontend. | Đăng ký public client; dùng PKCE và các ràng buộc phù hợp. |
| Chấp nhận mọi thuật toán JWT từ header | Có thể tạo lỗi xác minh hoặc chấp nhận cấu hình thuật toán không an toàn. | Dùng thư viện chuẩn và allowlist thuật toán theo issuer/key. |
| Chỉ decode token rồi tin claim | Payload chưa xác minh có thể bị sửa giả. | Xác minh chữ ký/trạng thái, issuer, audience, thời hạn và quyền. |
| Dùng một access token cho nhiều API | Token bị lộ ở một API có thể bị dùng ở API khác. | Ràng buộc audience/resource và scope theo API. |
| Token sống quá lâu và không có rotation | Token bị lộ có thể được dùng trong thời gian dài. | Giới hạn thời hạn, bảo vệ refresh token, rotation và thu hồi. |
| Không kiểm tra `state` hoặc OIDC `nonce` | Callback hoặc ID token có thể bị ghép nhầm với giao dịch khác. | Tạo giá trị mới cho từng giao dịch và xác minh theo giao thức. |
| Đăng nhập qua embedded WebView | Ứng dụng có thể quan sát hoặc can thiệp luồng xác thực. | Dùng external user-agent cho native app. |

## Chọn grant theo loại client và mục đích

| Tình huống | Luồng thường phù hợp | Lưu ý chính |
|---|---|---|
| SPA chạy trong browser | Authorization Code + PKCE | Public client; không nhúng secret. Cân nhắc BFF nếu muốn giữ token phía server. |
| Ứng dụng mobile/native | Authorization Code + PKCE | Dùng external user-agent và redirect URI phù hợp với hệ điều hành. |
| Web application có backend | Authorization Code | Backend là confidential client nếu bảo vệ được credential; dùng redirect URI chính xác, PKCE là lớp bổ sung. |
| API/service gọi API khác thay mặt người dùng | Token Exchange khi AS hỗ trợ và chính sách yêu cầu | Giữ subject/actor, thu hẹp audience và scope cho chặng kế tiếp. |
| Service-to-service không có người dùng | Client Credentials | Dùng danh tính workload và quyền tối thiểu; không giả lập người dùng. |
| Thiết bị có giao diện nhập liệu hạn chế | Device Authorization Grant | Người dùng xác thực trên thiết bị khác; giới hạn thời gian và polling theo tiêu chuẩn. |

Không có một grant dùng cho mọi tình huống. Chọn theo khả năng của client, sự hiện diện của người dùng, cách giữ credential và resource cần truy cập. Authorization Code với PKCE là mặc định phù hợp cho phần lớn luồng tương tác hiện đại; các grant khác có vai trò riêng.

## Ví dụ chuyển một SPA khỏi Implicit Grant

Một SPA cũ nhận access token qua fragment sau khi gọi authorization endpoint với `response_type=token`. Để chuyển đổi:

1. Đăng ký hoặc cập nhật client thành public client và khai báo redirect URI chính xác.
2. Cấu hình authorization server hỗ trợ Authorization Code với PKCE; yêu cầu `S256`.
3. Cập nhật ứng dụng để tạo verifier, challenge và state mới cho mỗi lần đăng nhập.
4. Chuyển sang `response_type=code`; nhận callback và kiểm tra state trước khi xử lý code.
5. Gửi code cùng verifier đến token endpoint qua HTTPS; không gửi client secret từ SPA.
6. Nếu dùng OIDC, xác minh ID token theo issuer, audience, thời hạn, chữ ký và nonce nếu đã gửi.
7. Gọi API bằng access token; resource server kiểm tra audience, scope và thời hạn.
8. Rà soát vị trí lưu token, XSS, CSP, CORS và log; không ghi token hoặc authorization code.
9. Theo dõi tỷ lệ đăng nhập thành công, lỗi callback, lỗi PKCE và hành vi của API trong giai đoạn chuyển tiếp.
10. Khi client mới ổn định, tắt Implicit Grant cho client đó và thu hồi các credential cũ theo chính sách.

Không bật cả hai luồng vô thời hạn chỉ để tránh sửa client. Nếu cần chuyển đổi theo đợt, đặt mốc kết thúc, giới hạn client/redirect URI được phép dùng luồng cũ và theo dõi việc sử dụng.

## Ví dụ chuyển ứng dụng khỏi Password Grant

Một ứng dụng desktop cũ hiển thị form username/password rồi gửi thông tin đến token endpoint. Chuyển đổi cần thay đổi cả trải nghiệm và ranh giới tin cậy:

1. Chuyển màn hình đăng nhập sang external browser để người dùng xác thực tại identity provider.
2. Đăng ký native app là public client; không nhúng client secret.
3. Dùng Authorization Code với PKCE `S256` và redirect URI phù hợp nền tảng.
4. Xử lý MFA, passkey, federation, consent và lỗi đăng nhập qua authorization server.
5. Xóa luồng thu thập mật khẩu trong ứng dụng và loại bỏ password khỏi log, telemetry, crash report cùng dữ liệu lưu cục bộ.
6. Kiểm tra token mới, audience, scope, thời hạn và logout; xây dựng quy trình thu hồi nếu token cũ từng bị lộ.
7. Chỉ tắt Password Grant sau khi các client đã chuyển đổi và có số liệu xác nhận.

Nếu ứng dụng không thể mở browser hoặc không có khả năng nhận callback, xem xét Device Authorization Grant khi loại thiết bị và authorization server hỗ trợ. Không quay lại ROPC chỉ vì tích hợp redirect cần thêm công việc.

## Kế hoạch đánh giá hệ thống đang dùng luồng cũ

Để nâng cấp có kiểm soát, lập danh sách client, grant type, redirect URI, loại token, audience, scope, phương thức xác thực client và phiên bản ứng dụng đang hoạt động. Với mỗi client, xác định người dùng, resource và phụ thuộc nào có thể bị ảnh hưởng.

Đánh giá rủi ro theo các câu hỏi:

- Ứng dụng có trực tiếp nhận mật khẩu người dùng không?
- Access token hoặc ID token có đi qua front channel hoặc xuất hiện trong URL không?
- Client có phải public client nhưng lại chứa secret tĩnh không?
- Authorization code có được ràng buộc bằng PKCE không?
- Redirect URI có được so khớp chính xác và không có open redirect không?
- API có kiểm tra issuer, audience, thời hạn và scope không?
- Refresh token có được bảo vệ, rotation và thu hồi không?
- Người dùng có thể đăng xuất và kết thúc phiên trên các thiết bị không?
- Log, analytics và crash report có chứa credential hoặc dữ liệu giao dịch không?

Triển khai theo từng nhóm client, có giám sát lỗi và kế hoạch kết thúc hỗ trợ. Nếu cần chạy song song trong thời gian ngắn, chỉ cho phép client cụ thể, ghi rõ hạn cuối và giữ kiểm soát chặt. Không hạ chính sách của authorization server cho mọi client để hỗ trợ một tích hợp cũ.

## Những hiểu lầm cần tránh

- **“Luồng có trong tiêu chuẩn thì mặc nhiên an toàn.”** Tiêu chuẩn có thể duy trì một luồng vì lý do tương thích; hướng dẫn bảo mật mới có thể khuyến cáo tránh hoặc cấm sử dụng nó.
- **“PKCE chỉ dành cho mobile.”** PKCE cũng phù hợp và được khuyến nghị cho public client chạy trong browser; nó còn có thể bảo vệ confidential client trước một số tình huống code interception.
- **“SPA không thể dùng Authorization Code.”** SPA có thể dùng Authorization Code với PKCE và token endpoint được cấu hình CORS phù hợp. BFF là một lựa chọn kiến trúc khác, không phải điều kiện bắt buộc để dùng code flow.
- **“Implicit an toàn vì token nằm trong fragment.”** Fragment không được gửi như phần path/query trong HTTP request thông thường, nhưng JavaScript trên trang vẫn đọc được; mã độc cùng origin có thể lạm dụng.
- **“ROPC thuận tiện nên phù hợp với ứng dụng nội bộ.”** Ứng dụng nội bộ vẫn phải bảo vệ mật khẩu và hỗ trợ chính sách xác thực. Phạm vi sử dụng nội bộ không làm mất rủi ro credential.
- **“Dùng client secret trong mobile app sẽ biến app thành confidential client.”** Secret nhúng trong gói ứng dụng có thể bị trích xuất; không thể dựa vào nó như bí mật phía server.
- **“Đổi grant là đủ.”** Nếu vẫn lưu token không an toàn, bỏ kiểm tra audience hoặc ghi credential vào log, rủi ro vẫn còn.

## Checklist cho thiết kế mới

- [ ] Xác định client là public hay confidential dựa trên khả năng bảo vệ credential thực tế.
- [ ] Với luồng tương tác, ưu tiên Authorization Code; dùng PKCE `S256` cho public client.
- [ ] Không dùng Implicit Grant làm mặc định cho SPA.
- [ ] Không dùng Resource Owner Password Credentials Grant.
- [ ] Với OIDC, dùng Code Flow làm mặc định; chỉ chọn Hybrid khi có yêu cầu cụ thể và đánh giá rủi ro.
- [ ] Với native app, dùng external user-agent thay cho embedded WebView.
- [ ] Đăng ký redirect URI chính xác, kiểm tra `state` và `nonce` theo giao thức.
- [ ] Không nhúng client secret trong SPA hoặc native app.
- [ ] Xác minh ID token ở OIDC client và access token ở resource server theo đúng mục đích.
- [ ] Ràng buộc audience/resource và scope theo API; áp dụng thời hạn token hợp lý.
- [ ] Bảo vệ refresh token, dùng rotation và có quy trình thu hồi khi hỗ trợ.
- [ ] Kiểm tra log, telemetry, CORS, CSP, XSS và quy trình logout.
- [ ] Ghi nhận grant cũ còn tồn tại vì tương thích, chủ sở hữu và thời hạn loại bỏ.

Thiết kế mới nên bắt đầu từ luồng phù hợp với loại client và mục đích truy cập. Authorization Code với PKCE cho phần lớn luồng tương tác, Client Credentials cho service-to-service và Device Authorization cho thiết bị hạn chế giao diện là các lựa chọn có vai trò rõ ràng. Việc chuyển khỏi luồng cũ cần đi kèm kiểm soát redirect, token, audience, phiên và credential để giảm rủi ro trong toàn bộ vòng đời OAuth/OIDC.
