# Prompt=login, prompt=none và yêu cầu tương tác

Trong OpenID Connect (OIDC), tham số `prompt` cho OpenID Provider (OP) biết client muốn xử lý bước đăng nhập và consent như thế nào. Hai giá trị thường gặp là `prompt=login` và `prompt=none`: `login` yêu cầu OP thực hiện lại bước đăng nhập; `none` yêu cầu OP xử lý yêu cầu mà không hiển thị giao diện tương tác. Nếu OP không thể hoàn tất trong điều kiện đó, nó trả lỗi giao thức để client quyết định bước tiếp theo.

Hai giá trị này phục vụ các mục tiêu khác nhau. `prompt=login` hữu ích khi ứng dụng muốn người dùng xác thực lại, chẳng hạn trước thao tác nhạy cảm. `prompt=none` hữu ích khi ứng dụng muốn kiểm tra xem phiên đăng nhập/consent hiện có đã đủ để tiếp tục hay chưa mà không làm gián đoạn người dùng. Cả hai đều không thay thế việc kiểm tra `state`, PKCE, `nonce`, xác minh ID token hoặc chính sách phiên của ứng dụng.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, các tham số này kết nối xác thực OIDC, authorization request OAuth 2.0 và quản lý phiên. Ứng dụng cần phân biệt phiên tại OP với phiên cục bộ của chính mình, xử lý lỗi tương tác đúng cách và bảo vệ giao dịch khi chuyển trình duyệt. Các nguyên tắc dưới đây áp dụng cho web app, SPA, mobile và dịch vụ có luồng đăng nhập người dùng; không phụ thuộc Java, Spring hay Spring Security.

## 1. `prompt` điều khiển điều gì?

`prompt` là tham số trong authentication request OIDC gửi đến authorization endpoint. Nó mô tả loại tương tác mà client mong muốn OP thực hiện với người dùng. `prompt` không phải một lệnh trực tiếp để client tự đăng nhập hoặc tạo phiên; OP vẫn áp dụng chính sách, kiểm tra phiên, xác thực người dùng và quyết định có thể hoàn tất request hay không.

OIDC định nghĩa các giá trị prompt phổ biến:

| Giá trị | Ý nghĩa | Hành vi mong muốn |
|---|---|---|
| `login` | Yêu cầu đăng nhập lại | OP nên yêu cầu người dùng thực hiện lại bước xác thực, kể cả khi đã có phiên OP |
| `none` | Không tương tác | OP không được hiển thị UI đăng nhập hoặc consent; nếu không thể hoàn tất im lặng thì trả lỗi |
| `consent` | Yêu cầu consent | OP nên hiển thị bước xin chấp thuận theo chính sách |
| `select_account` | Yêu cầu chọn tài khoản | OP nên cho người dùng chọn tài khoản nếu có nhiều tài khoản phù hợp |

Một request có thể chứa nhiều giá trị prompt phân tách bằng dấu cách, ví dụ `prompt=login%20consent`. Tuy nhiên, `none` không được kết hợp với các giá trị prompt khác. Request chứa `none` cùng `login`, `consent` hoặc `select_account` là không hợp lệ theo OIDC.

### `prompt` không quyết định mọi chính sách xác thực

Client có thể yêu cầu một kiểu tương tác, nhưng OP quyết định cách đáp ứng dựa trên cấu hình, phương thức xác thực được hỗ trợ và chính sách bảo mật. `prompt=login` không tự đảm bảo MFA, passkey hoặc một mức assurance cụ thể. Nếu thao tác cần mức xác thực cao, client phải dùng các tham số và claim phù hợp như `max_age`, `acr_values`, sau đó kiểm tra kết quả xác thực theo hợp đồng với OP.

## 2. Phân biệt phiên OP và phiên ứng dụng

Người dùng thường có ít nhất hai phiên độc lập trong một hệ thống OIDC:

- **Phiên tại OP/Identity Provider:** được duy trì trên miền của nhà cung cấp danh tính, thường bằng cookie phiên của OP. Phiên này cho phép SSO giữa các client cùng tin cậy OP.
- **Phiên tại client/ứng dụng:** được tạo sau khi client nhận và xác minh kết quả OIDC. Ứng dụng quản lý session cookie, timeout, quyền cục bộ và trạng thái đăng nhập riêng.

Ví dụ, người dùng đăng nhập vào cổng học tập thông qua IdP của tổ chức. Khi mở một ứng dụng nội bộ khác, ứng dụng thứ hai có thể chuyển trình duyệt đến cùng OP. Nếu phiên OP còn hiệu lực và chính sách cho phép, OP có thể hoàn tất yêu cầu mà không cần người dùng nhập lại mật khẩu. Đây là SSO.

Ngược lại, nếu người dùng logout khỏi cổng học tập, điều đó không mặc nhiên xóa phiên OP hoặc phiên của các ứng dụng khác. Tương tự, cookie OP còn tồn tại không có nghĩa cookie phiên cổng học tập vẫn hợp lệ. Client phải quản lý phiên ứng dụng của mình và dùng logout/revocation theo thiết kế khi cần đồng bộ trạng thái.

## 3. `prompt=login`: yêu cầu xác thực lại

`prompt=login` yêu cầu OP thực hiện lại bước đăng nhập thay vì chỉ dựa vào phiên đăng nhập hiện có. OP nên yêu cầu người dùng xác thực lại, ví dụ nhập credential, dùng passkey hoặc hoàn tất phương thức được tổ chức cho phép.

Các tình huống thường dùng:

- Người dùng chuẩn bị thay đổi email, thông tin bảo mật hoặc phương thức khôi phục tài khoản.
- Người dùng sắp thực hiện thao tác quản trị hoặc giao dịch có tác động lớn.
- Ứng dụng cần giảm rủi ro khi phiên đã tồn tại lâu hoặc thiết bị vừa được mở khóa lại.
- Người dùng chủ động chọn “Đăng nhập bằng tài khoản khác” hoặc muốn xác thực lại.
- Chính sách yêu cầu đăng nhập lại trước khi thay đổi quyền hoặc liên kết danh tính.

Ví dụ authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=login&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Các giá trị là giả lập. Client vẫn cần dùng redirect URI đã đăng ký, sinh `state`, `nonce` và PKCE verifier riêng cho giao dịch. Không gửi mật khẩu của người dùng trong authorization request.

### `prompt=login` khác `max_age`

`prompt=login` yêu cầu OP thực hiện lại tương tác đăng nhập. `max_age` đặt giới hạn tuổi của lần xác thực gần nhất. Hai tham số có liên quan nhưng không đồng nghĩa:

| Tham số | Mục đích | Bằng chứng cần kiểm tra |
|---|---|---|
| `prompt=login` | Yêu cầu OP thực hiện lại bước đăng nhập | Kết quả OIDC hợp lệ; nếu cần biết chính xác thời điểm xác thực, yêu cầu `max_age` và kiểm tra `auth_time` |
| `max_age=300` | Chỉ chấp nhận lần xác thực gần nhất không cũ hơn 300 giây theo chính sách | ID token có `auth_time` và giá trị đáp ứng giới hạn |
| `max_age=0` | Yêu cầu lần xác thực phải mới ngay tại thời điểm request | Kiểm tra `auth_time` theo chính sách đồng hồ và sai lệch cho phép |

Khi `max_age` được gửi, OP phải đưa claim `auth_time` vào ID token. Client cần xác minh `auth_time`; không chỉ dựa vào việc đã gửi tham số. Nếu yêu cầu một mức xác thực như MFA hoặc một authentication context cụ thể, client có thể gửi `acr_values` theo thỏa thuận với OP và kiểm tra claim `acr` trả về. Không suy ra MFA chỉ từ `prompt=login`.

## 4. `prompt=none`: kiểm tra phiên mà không hiển thị UI

`prompt=none` yêu cầu OP xử lý authentication request mà không hiển thị giao diện đăng nhập hoặc consent. Nếu phiên OP hiện có, tài khoản và consent đã đủ, cùng các điều kiện khác đều hợp lệ, OP có thể hoàn tất request và trả authorization response bình thường.

Nếu cần người dùng tương tác, OP không được tự hiển thị màn hình rồi coi như vẫn đáp ứng `prompt=none`. Thay vào đó, OP trả lỗi về redirect URI đã xác minh. Client dùng lỗi này để quyết định có chuyển sang luồng tương tác hay không.

Các trường hợp phù hợp:

- Kiểm tra xem người dùng còn phiên SSO tại OP không.
- Thử hoàn tất đăng nhập không gián đoạn trước khi hiển thị màn hình đăng nhập.
- Kiểm tra xem consent đã có đủ cho một scope đã được cấp trước đó chưa.
- Duy trì trải nghiệm giữa các ứng dụng khi OP còn phiên và trình duyệt cho phép sử dụng phiên đó.
- Thực hiện một yêu cầu OIDC không tương tác theo chính sách đã thống nhất.

Ví dụ request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=none&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Nếu request có thể hoàn tất im lặng, OP redirect về callback với authorization code và state. Client kiểm tra state, đổi code bằng PKCE verifier rồi xác minh ID token trước khi tạo hoặc gia hạn phiên ứng dụng.

### `prompt=none` không phải là refresh token request

`prompt=none` là authorization request tại authorization endpoint, dùng để kiểm tra/hoàn tất luồng đăng nhập OIDC mà không tương tác. Refresh token được gửi đến token endpoint để xin access token mới theo grant đã cấp. Hai cơ chế khác nhau về endpoint, mục đích và chính sách.

Refresh token còn hiệu lực không nhất thiết chứng minh phiên OP đang hoạt động hoặc người dùng vừa xác thực gần đây. Ngược lại, `prompt=none` có thể thất bại dù ứng dụng vẫn còn một access token chưa hết hạn. Client phải chọn cơ chế dựa trên điều cần kiểm tra.

## 5. Các lỗi khi `prompt=none` không thể hoàn tất

OP có thể trả các lỗi OIDC cho biết vì sao yêu cầu không thể hoàn tất nếu không tương tác. Những lỗi thường gặp:

| Error | Ý nghĩa | Ví dụ tình huống | Hướng xử lý |
|---|---|---|---|
| `login_required` | Người dùng chưa đăng nhập hoặc không có phiên phù hợp | Cookie phiên OP không tồn tại, đã hết hạn hoặc không đáp ứng chính sách | Nếu người dùng đang hoạt động, chuyển sang request tương tác |
| `consent_required` | Cần consent nhưng request không cho phép hiển thị UI | Client xin scope mới chưa được cấp | Bắt đầu request tương tác để xin consent nếu chức năng cần quyền đó |
| `interaction_required` | Cần một tương tác bổ sung để hoàn tất | OP cần MFA, xác nhận điều kiện hoặc bước tương tác khác | Chuyển sang luồng tương tác; giải thích lý do phù hợp |
| `account_selection_required` | Cần người dùng chọn tài khoản | Có nhiều tài khoản phù hợp nhưng không thể tự chọn an toàn | Dùng luồng tương tác, có thể hỗ trợ `prompt=select_account` |
| `invalid_request` | Request không hợp lệ | Kết hợp `none` với prompt khác hoặc tham số sai | Sửa request; không lặp lại nguyên trạng |

Các error code và cách xử lý cụ thể cần theo OIDC/provider. Client không nên coi mọi lỗi là `login_required`: `consent_required` có thể cần xin quyền mới, còn `interaction_required` có thể cần MFA hoặc xác nhận bổ sung.

### Xử lý callback lỗi

Nếu OP trả lỗi qua callback, client phải:

1. Kiểm tra `state` khớp chính xác với giao dịch đang chờ.
2. Xác nhận callback thuộc đúng issuer/authorization server đã chọn cho giao dịch.
3. Kiểm tra giao dịch chưa hết hạn và chưa bị tiêu thụ.
4. Đọc `error` và các thông tin mô tả an toàn; không hiển thị nguyên văn dữ liệu nội bộ không tin cậy.
5. Không gọi token endpoint để đổi code khi callback là lỗi.
6. Kết thúc hoặc đánh dấu giao dịch đã xử lý để callback phát lại không thể thay đổi trạng thái.
7. Chọn bước tiếp theo dựa trên lỗi, trạng thái người dùng và chức năng đang thực hiện.

Không tạo phiên chỉ vì callback quay về đúng URL. Không dùng `error_description` làm nội dung HTML mà không encode và không ghi token/code hoặc URL callback đầy đủ vào log.

## 6. Chuyển từ silent authentication sang tương tác

Một mẫu phổ biến là thử `prompt=none` trước, sau đó chỉ yêu cầu tương tác khi OP báo cần thiết:

1. Client kiểm tra phiên ứng dụng cục bộ. Nếu phiên còn hợp lệ, có thể tiếp tục theo chính sách mà không cần gửi authorization request mới.
2. Nếu cần xác nhận trạng thái SSO hoặc thiết lập phiên OIDC, client tạo authorization request với `prompt=none`, state, nonce và PKCE.
3. OP hoàn tất im lặng nếu phiên/consent/chính sách cho phép.
4. Nếu OP trả `login_required`, `consent_required`, `interaction_required` hoặc lỗi chọn tài khoản, client kiểm tra ngữ cảnh người dùng và quyết định có cần tương tác.
5. Nếu chức năng cần tiếp tục, client tạo một authorization request mới cho luồng tương tác. Có thể bỏ `prompt` để OP áp dụng mặc định, hoặc dùng `prompt=login`/`prompt=consent`/`prompt=select_account` khi mục tiêu yêu cầu cụ thể.
6. Client xác minh callback và token như giao dịch độc lập rồi mới cập nhật phiên.

```mermaid
flowchart TD
    A[Ứng dụng cần xác nhận đăng nhập OIDC] --> B[Tạo giao dịch mới: state, nonce, PKCE]
    B --> C[Gửi authorization request với prompt=none]
    C --> D{OP hoàn tất không cần UI?}
    D -- Có --> E[Callback với code và state]
    E --> F[Kiểm tra state, đổi code và xác minh ID token]
    F --> G[Tạo/cập nhật phiên nếu mọi kiểm tra đạt]
    D -- Không --> H[Callback với error và state]
    H --> I[Kiểm tra state và phân loại lỗi]
    I --> J{Có cần người dùng tương tác?}
    J -- Không --> K[Thông báo lỗi hoặc dừng chức năng]
    J -- Có --> L[Tạo giao dịch mới cho authorization request tương tác]
    L --> M[Đăng nhập, MFA hoặc consent theo chính sách]
    M --> N[Callback, đổi code và xác minh token]
    N --> G
```

Không tái sử dụng code, nonce hoặc PKCE verifier của giao dịch `prompt=none` cho request tương tác tiếp theo. Giao dịch mới cần state, nonce và verifier mới để tránh trộn phản hồi hoặc phát lại callback.

## 7. `prompt=login` trong step-up và thao tác nhạy cảm

Một phiên ứng dụng có thể vẫn hợp lệ nhưng quá cũ đối với một thao tác nhạy cảm. Ứng dụng có thể yêu cầu OP xác thực lại bằng `prompt=login`, hoặc đặt `max_age` để yêu cầu lần xác thực gần đây. Khi cần assurance cụ thể, client và OP cần thống nhất giá trị `acr_values` và cách diễn giải `acr`/`amr`.

Ví dụ, trước khi người dùng thay đổi phương thức MFA:

1. Ứng dụng kiểm tra chính sách yêu cầu xác thực gần đây.
2. Ứng dụng tạo authorization request mới với `prompt=login` và/hoặc `max_age=0` tùy mục tiêu.
3. OP thực hiện xác thực lại theo chính sách; có thể yêu cầu mật khẩu, passkey hoặc MFA.
4. Client đổi code, xác minh ID token và kiểm tra `auth_time` nếu đã yêu cầu `max_age`.
5. Ứng dụng kiểm tra assurance claim nếu chính sách cần mức xác thực cụ thể.
6. Chỉ sau đó mới cho phép thao tác nhạy cảm.

`prompt=login` không phải cơ chế ủy quyền. Người dùng xác thực lại thành công vẫn có thể không có quyền sửa tài nguyên. API phải kiểm tra access token và authorization policy như bình thường.

## 8. Ảnh hưởng của browser và cookie đến `prompt=none`

Silent authentication thường dựa vào việc trình duyệt gửi cookie phiên OP khi client chuyển đến authorization endpoint. Trong một số kiến trúc cũ, client gọi OP trong iframe ẩn để tránh điều hướng trang. Cách này có thể thất bại trên trình duyệt hiện đại do chặn third-party cookies, tracking prevention, partitioned storage, chính sách iframe hoặc yêu cầu tương tác bảo mật.

Các điểm cần hiểu:

- Cookie OP có thể không được gửi trong ngữ cảnh iframe hoặc third-party.
- OP có thể từ chối hiển thị UI trong iframe vì chính sách chống clickjacking hoặc CSP `frame-ancestors`.
- Người dùng có thể đăng nhập ở top-level OP nhưng iframe của client không nhìn thấy phiên đó.
- Trình duyệt có thể giới hạn thời gian sống hoặc phân vùng cookie, làm SSO im lặng không ổn định giữa các site.
- Một request `prompt=none` thất bại không nhất thiết có nghĩa người dùng đã logout khỏi mọi phiên; có thể chỉ là cookie không được gửi trong ngữ cảnh hiện tại.

Không nên phụ thuộc hoàn toàn vào hidden iframe hoặc silent renew để duy trì đăng nhập. Cần có luồng tương tác dự phòng, thông báo phù hợp và kiến trúc phiên/token phù hợp với browser privacy. Với web app, có thể cân nhắc Backend for Frontend (BFF) để backend giữ token và trình duyệt giữ cookie phiên bảo mật. Với SPA, dùng Authorization Code + PKCE và lựa chọn refresh token theo chính sách provider, rotation/sender constraint và khả năng lưu trữ an toàn.

## 9. Ứng dụng theo từng loại client

### Web app có backend

Backend có thể lưu transaction state, nonce và PKCE verifier phía server. Khi cần kiểm tra SSO, trình duyệt được chuyển đến OP bằng `prompt=none`. Nếu OP trả code, backend kiểm tra state, đổi code và xác minh ID token. Nếu OP trả lỗi tương tác, backend có thể bắt đầu một request mới với prompt phù hợp.

Không tạo phiên ứng dụng mới trước khi xác minh ID token. Khi xác thực lại thành công, cân nhắc xoay session ID để giảm session fixation. Cookie phiên cần `Secure`, `HttpOnly`, `SameSite` phù hợp và thời hạn idle/absolute rõ ràng.

### SPA

SPA có thể dùng `prompt=none` để thử SSO, nhưng không nên giả định browser sẽ gửi cookie OP trong iframe. Cần xử lý lỗi và fallback top-level redirect. Mỗi giao dịch phải có state, nonce và PKCE riêng; dữ liệu giao dịch phải được liên kết với đúng tab/request và hết hạn nhanh.

Nếu dùng BFF, backend có thể giữ token và quản lý transaction. Nếu SPA giữ token, cần giảm thời gian lưu, hạn chế script bên thứ ba và bảo vệ khỏi XSS. `prompt=none` không phải giải pháp thay thế refresh token hoặc quản lý phiên.

### Ứng dụng di động

Ứng dụng native thường dùng external user-agent/system browser. `prompt=login` có thể yêu cầu người dùng xác thực lại tại OP; `prompt=none` có thể hoàn tất nếu browser session được chia sẻ và provider hỗ trợ. Nếu không thể hoàn tất im lặng, ứng dụng chuyển sang trải nghiệm tương tác rõ ràng. Callback qua universal/app link hoặc loopback cần được liên kết với đúng giao dịch và dùng PKCE.

Không nên cố mô phỏng phiên OP bằng cách lưu mật khẩu trong ứng dụng. Ứng dụng mobile không thể giữ client secret; dùng Authorization Code + PKCE và kho lưu trữ token an toàn của nền tảng theo hướng dẫn provider.

### Dịch vụ và máy-với-máy

Luồng Client Credentials không xác thực người dùng tương tác qua OP và thường không dùng `prompt`. Nếu dịch vụ cần xác thực người dùng, nó phải đóng vai trò OIDC client trong một luồng người dùng phù hợp. Không gửi `prompt=login` hoặc `prompt=none` trong token request Client Credentials.

## 10. Kết hợp `prompt` với các tham số OIDC khác

| Tham số | Quan hệ với `prompt=login` | Quan hệ với `prompt=none` |
|---|---|---|
| `state` | Dùng để liên kết callback với request; luôn kiểm tra | Bắt buộc nên dùng để bảo vệ callback và phân loại lỗi |
| `nonce` | Dùng trong OIDC để liên kết ID token với request | Vẫn cần nếu request OIDC gửi nonce; phải kiểm tra ID token |
| PKCE | Ràng buộc code với client khởi tạo giao dịch | Vẫn dùng trong Authorization Code Flow; không bỏ vì request không tương tác |
| `max_age` | Giới hạn tuổi lần xác thực; kiểm tra `auth_time` | Nếu phiên không đáp ứng, OP có thể trả lỗi thay vì yêu cầu tương tác |
| `acr_values` | Gợi ý authentication context/assurance theo thỏa thuận | Nếu cần step-up hoặc context không đạt, request có thể không hoàn tất im lặng |
| `login_hint` | Gợi ý tài khoản để giảm thao tác nhập | Chỉ là gợi ý; không thay thế xác thực hoặc chọn tài khoản khi cần tương tác |
| `scope` | Xác định quyền/dữ liệu yêu cầu; `openid` cần cho OIDC | Scope mới có thể dẫn đến `consent_required` |
| `response_type=code` | Thường dùng với PKCE trong Authorization Code Flow | Có thể trả code nếu OP hoàn tất mà không cần UI |

Không dùng `prompt` như một tham số của token endpoint. Nó thuộc authorization/authentication request tại authorization endpoint. Khi chuyển sang luồng tương tác, tạo request mới và không sao chép giá trị giao dịch cũ.

## 11. Xử lý lỗi và quyết định UX

Client cần phân loại lỗi thay vì hiển thị một thông báo chung “Đăng nhập thất bại”. Hướng xử lý phụ thuộc mục tiêu của request:

| Tình huống | Hành vi client phù hợp |
|---|---|
| `login_required` khi kiểm tra SSO | Nếu người dùng đang hoạt động, hiển thị tùy chọn đăng nhập; nếu không, giữ trạng thái chưa đăng nhập |
| `consent_required` khi xin scope mới | Giải thích chức năng cần quyền và mở consent tương tác khi người dùng chọn tiếp tục |
| `interaction_required` | Chuyển sang UI OP để hoàn tất MFA/xác nhận hoặc bước cần thiết |
| `account_selection_required` | Yêu cầu chọn tài khoản; không tự chọn tài khoản bằng suy đoán email |
| `access_denied` trong luồng tương tác | Tôn trọng việc từ chối; giữ các chức năng không cần quyền nếu có |
| `invalid_request` | Ghi nhận lỗi cấu hình và sửa request; không tự retry nguyên trạng |
| OP tạm thời không sẵn sàng | Thông báo thử lại sau; không tạo phiên giả hoặc bỏ xác minh token |

Không lặp `prompt=none` liên tục sau khi OP đã trả lỗi cần tương tác. Việc retry không làm xuất hiện phiên hoặc consent mới; nó chỉ tạo tải và có thể khiến trải nghiệm khó hiểu.

## 12. Rủi ro bảo mật khi xử lý prompt sai

### Bỏ qua xác thực lại cho thao tác nhạy cảm

Nếu ứng dụng cần xác thực gần đây nhưng chỉ kiểm tra cookie phiên cục bộ, một session bị bỏ quên trên thiết bị có thể được dùng để thực hiện thay đổi nhạy cảm. Dùng `prompt=login` hoặc `max_age` theo chính sách và kiểm tra kết quả xác thực.

### Coi `prompt=none` là bằng chứng người dùng đang đăng nhập

Client có thể tạo phiên sai nếu coi việc redirect callback là thành công mà không kiểm tra state, code, ID token và claim. Chỉ chấp nhận khi toàn bộ giao dịch hoàn tất hợp lệ.

### Coi lỗi `prompt=none` là logout toàn hệ thống

Cookie có thể bị chặn trong ngữ cảnh hiện tại hoặc OP yêu cầu tương tác bổ sung. Phân biệt lỗi kỹ thuật, thiếu consent, thiếu phiên và logout thực tế. Không xóa mọi phiên hoặc dữ liệu người dùng chỉ vì một silent request thất bại.

### Retry bằng giao dịch cũ

Tái sử dụng state, nonce hoặc PKCE verifier có thể làm callback cũ bị gắn nhầm vào request mới. Mỗi authorization request phải có giao dịch mới và chỉ được tiêu thụ một lần.

### Chấp nhận ID token mà không kiểm tra `auth_time`

Client gửi `max_age` nhưng không kiểm tra `auth_time` sẽ không biết OP đã đáp ứng yêu cầu về độ mới hay chưa. Khi `max_age` được gửi, xác minh claim và giới hạn thời gian theo chính sách.

### Dùng `prompt=login` thay cho MFA

Đăng nhập lại không đồng nghĩa đã đạt assurance cần thiết. Nếu yêu cầu MFA hoặc phương thức cụ thể, phải thống nhất authentication context với OP và kiểm tra claim kết quả.

## 13. Ví dụ hoàn chỉnh: kiểm tra SSO rồi yêu cầu tương tác

Giả sử người dùng mở cổng học tập. Ứng dụng cần xác định có thể dùng phiên OP hiện có không trước khi hiển thị nội dung cá nhân.

1. Client tạo giao dịch A gồm state `S_A`, nonce `N_A` và PKCE verifier `V_A`.
2. Client chuyển trình duyệt đến OP với `prompt=none`, `scope=openid profile`, redirect URI đã đăng ký và challenge từ `V_A`.
3. Nếu phiên OP và consent đủ, OP trả code cùng state `S_A`. Client kiểm tra state, đổi code với `V_A`, xác minh ID token có nonce `N_A`, rồi tạo phiên ứng dụng.
4. Nếu OP trả `login_required`, client kiểm tra state, kết thúc giao dịch A và hiển thị nút đăng nhập.
5. Khi người dùng chọn đăng nhập, client tạo giao dịch B mới với state `S_B`, nonce `N_B` và verifier `V_B`; gửi request tương tác, có thể dùng `prompt=login` nếu cần xác thực lại.
6. OP xác thực người dùng và trả code cho giao dịch B. Client kiểm tra `S_B`, đổi code bằng `V_B`, xác minh ID token và nonce `N_B`.
7. Client xoay session ID và tạo phiên mới sau khi mọi kiểm tra đạt.

Giao dịch A thất bại không được tái sử dụng dữ liệu trong giao dịch B. Nếu người dùng hủy đăng nhập, ứng dụng giữ trạng thái chưa xác thực và không tạo phiên dựa trên dữ liệu cũ.

## 14. Danh sách kiểm tra triển khai

- `prompt` có được gửi đúng authorization endpoint và theo giá trị OIDC hợp lệ không?
- Request có tránh kết hợp `none` với prompt value khác không?
- Ứng dụng có phân biệt phiên OP và phiên ứng dụng không?
- `prompt=login` có được dùng khi thật sự cần xác thực lại không?
- Nếu cần độ mới xác thực, client có gửi `max_age` và kiểm tra `auth_time` không?
- Nếu cần assurance cụ thể, client có thống nhất `acr_values` và kiểm tra `acr`/`amr` theo hợp đồng không?
- `prompt=none` có được xử lý như một request không tương tác, không kỳ vọng OP hiển thị UI không?
- Client có xử lý riêng `login_required`, `consent_required`, `interaction_required` và `account_selection_required` không?
- Callback lỗi có kiểm tra state và issuer; không gọi token endpoint khi không có code không?
- Mỗi request mới có state, nonce, PKCE verifier/challenge mới không?
- Client có xác minh chữ ký, issuer, audience, thời hạn và nonce của ID token trước khi tạo phiên không?
- Silent authentication có fallback tương tác rõ ràng không?
- Ứng dụng có tránh phụ thuộc tuyệt đối vào hidden iframe/third-party cookie không?
- Refresh token và `prompt=none` có được dùng đúng mục đích, endpoint và vòng đời không?
- Logout, session timeout và token revocation có được thiết kế riêng và giải thích rõ không?
- Log có loại bỏ authorization code, token, cookie, verifier và dữ liệu xác thực không?
- Đã kiểm thử trường hợp SSO còn hiệu lực, OP session hết hạn, consent thiếu, MFA, nhiều tài khoản, callback lặp và browser chặn cookie chưa?

## 15. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** authentication request, tham số `prompt`, `max_age`, `auth_time`, lỗi tương tác và ID token.
- **OAuth 2.0 – RFC 6749:** authorization endpoint, redirect response và Authorization Code Grant.
- **Proof Key for Code Exchange – RFC 7636:** PKCE ràng buộc authorization code với giao dịch client.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization flow, redirect và token.
- **OpenID Connect Session Management 1.0:** các khái niệm quản lý phiên OP/client và kiểm tra trạng thái phiên trong kiến trúc OIDC.

`prompt=login` và `prompt=none` giúp client điều khiển trải nghiệm xác thực theo trạng thái phiên và yêu cầu tương tác. Để dùng an toàn, ứng dụng cần phân biệt phiên OP với phiên cục bộ, xử lý chính xác các lỗi OIDC, tạo giao dịch mới khi chuyển sang tương tác và chỉ tạo phiên sau khi xác minh đầy đủ kết quả OIDC. Khi cần xác thực gần đây hoặc assurance cao, phải kiểm tra các claim tương ứng thay vì suy luận từ tên prompt.
