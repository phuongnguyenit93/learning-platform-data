# Phân biệt hoàn tất giao thức với tạo phiên ứng dụng

Trong Authorization Code Flow, việc Authorization Server đổi authorization code thành công và trả token mới chỉ hoàn tất một bước của giao thức OAuth 2.0. Ứng dụng vẫn phải xử lý và xác minh kết quả theo đúng mục đích trước khi coi người dùng đã đăng nhập vào chính ứng dụng đó. Với OpenID Connect (OIDC), client phải xác minh ID token và các điều kiện xác thực liên quan; sau đó ứng dụng mới quyết định tạo phiên cục bộ. **Hoàn tất trao đổi code/token không tự động tạo phiên ứng dụng.**

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài trình bày ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Hai mốc hoàn tất khác nhau

Khi người dùng đăng nhập qua OIDC, có thể quan sát ít nhất hai mốc:

1. **Giao dịch OAuth/OIDC hoàn tất ở tầng giao thức:** client nhận authorization code, kiểm tra phản hồi, gửi code đến token endpoint cùng `code_verifier`, và nhận token response. Với OIDC, client còn phải xác minh ID token theo đặc tả trước khi chấp nhận kết quả xác thực.
2. **Phiên ứng dụng được tạo:** sau khi kết quả xác thực được chấp nhận, ứng dụng ánh xạ danh tính vào tài khoản nội bộ theo chính sách, tạo session identifier mới và thiết lập trạng thái phiên mà ứng dụng sẽ dùng cho các request tiếp theo.

Hai mốc này liên quan nhưng không đồng nhất. Authorization Server không tự tạo cookie phiên cho ứng dụng của bạn. Token endpoint cũng không biết ứng dụng cần lưu những thuộc tính phiên nào, thời hạn phiên cục bộ bao lâu, hoặc người dùng có được phép vào một khu vực nghiệp vụ cụ thể hay không.

Với OAuth 2.0 thuần, client có thể nhận access token để gọi API mà không có bất kỳ khẳng định chuẩn hóa nào về danh tính người dùng cuối. Không được coi việc đổi code thành công là bằng chứng người dùng đã đăng nhập vào ứng dụng. Khi cần xác thực người dùng qua nhà cung cấp danh tính, dùng OIDC và xác minh ID token. Nếu ứng dụng chỉ dùng OAuth để kết nối một API bên ngoài, có thể tạo một bản ghi kết nối/ủy quyền cho tài khoản đã được liên kết theo cơ chế riêng, nhưng không được suy ra danh tính đăng nhập chỉ từ access token.

## 2. Các bên tham gia và trạng thái được tạo ra

| Thành phần | Trách nhiệm | Trạng thái hoặc dữ liệu liên quan |
|---|---|---|
| Người dùng | Đăng nhập tại nhà cung cấp danh tính và chấp thuận quyền khi cần | Trạng thái xác thực và quyết định consent. |
| OpenID Provider / Authorization Server | Xác thực người dùng theo chính sách, xử lý authorization request, phát hành code và token | Phiên đăng nhập tại nhà cung cấp; authorization code; token response. |
| OIDC client / ứng dụng | Khởi tạo giao dịch, kiểm tra callback, đổi code, xác minh ID token và tạo phiên ứng dụng | `state`, PKCE verifier, nonce, danh tính đã xác minh, application session. |
| Resource Server | Nhận access token và quyết định quyền truy cập API | Trạng thái xác thực token, scope/permission và quyết định truy cập tài nguyên. |
| Kho phiên ứng dụng | Lưu trạng thái phiên do ứng dụng quản lý | Session ID, subject, thời điểm tạo, thời hạn và các thuộc tính phiên cần thiết. |

Trong nhiều hệ thống, OpenID Provider và Authorization Server do cùng một nền tảng vận hành. Dù vậy, phiên đăng nhập tại nhà cung cấp và phiên ứng dụng vẫn là hai trạng thái khác nhau. Access token và refresh token cũng có vòng đời riêng, không phải tên gọi khác của session cookie.

## 3. Luồng Authorization Code với OIDC và PKCE

Một luồng đăng nhập OIDC điển hình có các bước sau:

1. Người dùng chọn đăng nhập. Client tạo `state` ngẫu nhiên; nếu dùng OIDC, client tạo `nonce` khi yêu cầu theo profile; client tạo `code_verifier` và tính `code_challenge` theo PKCE, thường dùng `S256`.
2. Client chuyển trình duyệt hoặc user-agent hệ thống đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, scope có `openid`, `state`, PKCE challenge và `nonce` nếu được dùng.
3. OpenID Provider xác thực người dùng. Nếu chính sách yêu cầu, người dùng xem và chấp thuận consent. Provider trả trình duyệt về redirect URI kèm authorization code và `state`.
4. Client kiểm tra `state` khớp với giao dịch đang chờ, kiểm tra phản hồi đến từ issuer/authorization server mong đợi và xử lý lỗi nếu có.
5. Client gửi authorization code đến token endpoint cùng `code_verifier`, redirect URI và thông tin xác thực client nếu là confidential client.
6. Authorization Server kiểm tra code còn hiệu lực, chưa dùng, thuộc client và redirect URI tương ứng, đồng thời kiểm tra PKCE. Nếu hợp lệ, server trả token response, có thể gồm ID token, access token và refresh token.
7. OIDC client xác minh ID token: chữ ký, issuer, audience, thời hạn và nonce cùng các điều kiện khác được OIDC yêu cầu.
8. Sau khi xác thực thành công, ứng dụng quyết định tài khoản nội bộ tương ứng, tạo phiên ứng dụng mới và gửi cookie hoặc thiết lập trạng thái phiên phù hợp với nền tảng.
9. Khi cần gọi API, client gửi access token đúng audience/resource đến Resource Server. API xác minh token và quyền độc lập với phiên ứng dụng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser / user-agent
    participant C as Ứng dụng OIDC
    participant OP as OpenID Provider / AS
    participant S as Kho phiên ứng dụng
    participant API as Resource Server
    U->>C: Chọn đăng nhập
    C->>C: Tạo state, nonce và PKCE
    C->>B: Mở authorization endpoint
    B->>OP: Authorization request
    OP->>U: Xác thực và consent nếu cần
    OP-->>B: Redirect kèm code và state
    B-->>C: Callback
    C->>C: Kiểm tra state và phản hồi
    C->>OP: Đổi code + code_verifier
    OP-->>C: ID token + access token (+ refresh token)
    C->>C: Xác minh ID token
    C->>S: Tạo application session mới
    S-->>C: Session ID
    C-->>B: Thiết lập cookie/trạng thái phiên
    C->>API: Gọi API với access token khi cần
    API->>API: Xác minh token và quyền
    API-->>C: Kết quả API
```

Sơ đồ nhấn mạnh thứ tự: callback và đổi code chưa phải điểm tạo phiên; ứng dụng chỉ tạo phiên sau khi chấp nhận kết quả OIDC. Nếu chỉ triển khai OAuth 2.0 mà không có OIDC, bước xác minh ID token không tồn tại và client không được tự coi access token là bằng chứng đăng nhập.

## 4. Khi nào giao thức được xem là hoàn tất?

### Phía OAuth 2.0

Ở tầng OAuth, token endpoint trả thành công nghĩa là authorization code đã được đổi thành token theo grant. Client cần kiểm tra phản hồi giao thức và xử lý token an toàn. Tuy nhiên, OAuth 2.0 không định nghĩa một kết quả xác thực người dùng chuẩn hóa. Access token là thông tin cấp quyền cho resource, không phải khẳng định đăng nhập cho ứng dụng client.

### Phía OpenID Connect

Với OIDC, client không nên coi việc token endpoint trả HTTP thành công là đủ. Nó phải xác minh ID token theo OIDC Core. Các kiểm tra thường bao gồm:

- Chữ ký ID token hợp lệ bằng khóa tin cậy gắn với issuer đã cấu hình.
- `iss` khớp chính xác issuer dự kiến.
- `aud` bao gồm `client_id` của OIDC client; xử lý `azp` theo quy tắc khi cần.
- `exp` chưa qua và các điều kiện thời gian như `iat` hợp lý theo chính sách.
- `nonce` khớp giá trị client lưu cho giao dịch nếu request đã gửi nonce.
- Các điều kiện bổ sung như `auth_time` khi request dùng `max_age`, hoặc yêu cầu `acr`/phương thức xác thực theo chính sách.

Chỉ khi các kiểm tra bắt buộc thành công, client mới chấp nhận kết quả xác thực và tiếp tục quy trình tạo phiên. Nếu ID token không hợp lệ, không được tạo phiên rồi hy vọng API sẽ phát hiện vấn đề sau.

## 5. Tạo phiên ứng dụng sau xác minh

Phiên ứng dụng là trạng thái mà ứng dụng quản lý để nhận diện các request tiếp theo thuộc cùng một lần sử dụng. Với ứng dụng web có backend, một mô hình phổ biến là tạo session record ở phía máy chủ và gửi cho trình duyệt một session cookie chứa mã định danh khó đoán.

Quy trình tạo phiên an toàn có thể gồm:

1. Xác minh hoàn tất OIDC và lấy định danh chủ thể từ cặp `(iss, sub)`.
2. Tìm tài khoản nội bộ đã liên kết hoặc áp dụng chính sách tạo tài khoản mới. Không dùng email làm khóa định danh duy nhất nếu chưa có quy tắc xác minh và liên kết tài khoản an toàn.
3. Kiểm tra tài khoản nội bộ đang hoạt động và được phép đăng nhập; xác thực tại IdP không tự động vượt qua chính sách khóa tài khoản, tenant hoặc điều kiện truy cập của ứng dụng.
4. Hủy hoặc thay thế session ID trước xác thực để chống session fixation; tạo session ID mới với entropy đủ mạnh.
5. Lưu trạng thái tối thiểu cần thiết, ví dụ subject, issuer, thời điểm xác thực, thời điểm tạo phiên, thời hạn, mức xác thực nếu cần và các thông tin phục vụ logout.
6. Thiết lập cookie hoặc trạng thái phiên theo nền tảng. Không đưa access token, refresh token hoặc ID token vào URL.
7. Áp dụng thời hạn idle và absolute timeout, xoay session ID khi có thay đổi mức đặc quyền và ghi log sự kiện phiên mà không ghi bí mật.

Ứng dụng có thể lưu access/refresh token phía backend để gọi API thay mặt người dùng. Khi đó session cookie chỉ tham chiếu đến phiên phía máy chủ; không cần gửi token OAuth đến trình duyệt trong mỗi request. Đây là mô hình Backend-for-Frontend (BFF) thường dùng cho ứng dụng web có backend, nhưng kiến trúc cụ thể cần theo mô hình đe dọa của hệ thống.

### Thuộc tính cookie phiên cho web

Một session cookie thường cần các thuộc tính:

| Thuộc tính | Mục đích |
|---|---|
| `Secure` | Chỉ gửi cookie qua HTTPS. |
| `HttpOnly` | Ngăn JavaScript phía trình duyệt đọc cookie trực tiếp. |
| `SameSite` | Giảm nguy cơ cookie tự động gửi trong một số ngữ cảnh cross-site; lựa chọn `Lax`, `Strict` hoặc `None` phải phù hợp luồng điều hướng và callback. |
| `Path` | Giới hạn đường dẫn cookie được gửi đến. |
| `Domain` | Nếu không cần chia sẻ subdomain, tránh đặt Domain rộng để giảm phạm vi cookie. |
| `Max-Age` / `Expires` | Xác định thời hạn cookie phía trình duyệt; cần đồng bộ với chính sách phiên phía server. |

Cookie `HttpOnly` không tự chống CSRF. Nếu trình duyệt tự gửi cookie trong request cross-site, ứng dụng vẫn cần biện pháp chống CSRF phù hợp như SameSite, anti-CSRF token, kiểm tra Origin/Referer và thiết kế request thay đổi trạng thái an toàn.

## 6. Phiên đăng nhập tại IdP, phiên ứng dụng và token API

Một hệ thống OAuth/OIDC thường có nhiều trạng thái song song:

| Trạng thái | Được quản lý bởi | Dùng để làm gì? | Kết thúc khi nào? |
|---|---|---|---|
| Phiên IdP / OpenID Provider | Nhà cung cấp danh tính | Giữ trạng thái người dùng đã đăng nhập tại nhà cung cấp, có thể hỗ trợ SSO. | Người dùng đăng xuất tại IdP, phiên hết hạn, quản trị viên thu hồi hoặc chính sách IdP kết thúc phiên. |
| Phiên ứng dụng (RP session) | Ứng dụng relying party | Nhận diện người dùng giữa các request trong ứng dụng. | Người dùng logout, timeout, tài khoản bị khóa hoặc ứng dụng thu hồi phiên. |
| Access token | Authorization Server; được client và Resource Server sử dụng | Cấp quyền gọi API trong thời hạn và phạm vi cụ thể. | Hết hạn, bị thu hồi hoặc Resource Server không còn chấp nhận. |
| Refresh token | Authorization Server cấp; client bảo vệ | Xin access token mới theo grant đã cấp. | Hết hạn, bị thu hồi, bị rotation thay thế hoặc grant/client bị vô hiệu hóa. |
| ID token | OpenID Provider phát hành; client xác minh | Truyền kết quả xác thực tại thời điểm phát hành. | Claim `exp` hết hạn; token không phải session cookie kéo dài phiên ứng dụng. |

Người dùng có thể đăng xuất khỏi ứng dụng nhưng vẫn còn phiên tại IdP. Khi quay lại và chọn đăng nhập, IdP có thể SSO mà không hỏi lại mật khẩu, tùy chính sách. Ngược lại, phiên ứng dụng có thể hết hạn dù phiên IdP còn tồn tại. Access token có thể còn hiệu lực sau khi người dùng đã logout cục bộ nếu token chưa hết hạn và Resource Server không kiểm tra trạng thái thu hồi tức thời.

Không nên đồng bộ mọi thời hạn một cách máy móc. Phiên ứng dụng thường có idle timeout và absolute timeout riêng; access token có thời hạn do Authorization Server quy định; refresh token có vòng đời và chính sách rotation riêng. Ứng dụng phải quyết định khi phiên cục bộ hết hạn thì token phía backend được xóa, thu hồi hay giữ theo chính sách và nhu cầu tích hợp.

## 7. Phiên ứng dụng không thay thế kiểm tra quyền API

Một request có cookie phiên hợp lệ chứng minh trình duyệt đang tiếp tục một phiên với ứng dụng. Nó không tự chứng minh access token gọi API vẫn còn hiệu lực hoặc có quyền cho resource đích.

Nếu backend gọi API thay mặt người dùng, backend cần chọn access token phù hợp và Resource Server phải xác minh token độc lập: chữ ký hoặc trạng thái, issuer, audience/resource, thời hạn, scope/permission và quyền trên tài nguyên. Phiên ứng dụng có thể bị thu hồi trước khi access token hết hạn; backend cần kiểm tra trạng thái phiên trước khi thực hiện hành động nhạy cảm và tránh dùng token đã gắn với phiên không còn hợp lệ.

Tương tự, có access token không có nghĩa người dùng đang có phiên đăng nhập vào giao diện ứng dụng. Một service-to-service client có thể dùng app-only access token mà không có người dùng hoặc application session tương tác nào.

## 8. Khác biệt theo loại ứng dụng

### Web có backend

Backend thường giữ trạng thái giao dịch OIDC, đổi code tại token endpoint, xác minh ID token và tạo phiên phía máy chủ. Trình duyệt nhận session cookie có `Secure`, `HttpOnly` và `SameSite` phù hợp. Nếu backend lưu token để gọi API, token được bảo vệ trong kho phía server và liên kết với phiên/người dùng tương ứng.

### Ứng dụng chạy hoàn toàn trong trình duyệt

Ứng dụng trình duyệt thường là public client và không thể bảo vệ client secret cố định. Nó dùng Authorization Code + PKCE. Trạng thái phiên và token phải được thiết kế theo nguy cơ XSS, CSRF và khả năng truy cập của JavaScript. Tránh lưu refresh token dài hạn trong nơi JavaScript không tin cậy có thể đọc; có thể cân nhắc BFF để giữ token ở phía server khi kiến trúc cho phép.

### Ứng dụng mobile native

Ứng dụng mobile nên dùng user-agent hệ thống cho Authorization Code + PKCE, kiểm tra callback và xác minh ID token. Trạng thái phiên ứng dụng được quản lý trong tiến trình và có thể dùng vùng lưu trữ bảo mật của hệ điều hành cho thông tin xác thực cần tồn tại qua lần khởi động. Không nhúng client secret vào gói cài đặt. Khi logout, xóa dữ liệu phiên cục bộ và xử lý refresh/access token theo chính sách.

### Dịch vụ và workload

Dịch vụ máy-với-máy thường dùng Client Credentials hoặc workload identity. Nó có thể nhận access token app-only mà không có ID token hay phiên người dùng. Nếu một dịch vụ cần thực hiện hành động thay mặt người dùng, cần dùng cơ chế delegated hoặc token exchange được hỗ trợ; không tự tạo application session giả cho một người dùng.

## 9. Logout và kết thúc phiên

Logout là một quy trình có thể bao gồm nhiều thao tác độc lập:

1. **Logout cục bộ:** ứng dụng hủy session record, xóa cookie phiên hoặc trạng thái cục bộ, vô hiệu hóa CSRF token và xóa dữ liệu tạm liên quan.
2. **Thu hồi token:** nếu chính sách yêu cầu, client gửi refresh token hoặc token phù hợp đến revocation endpoint theo RFC 7009. Việc thu hồi access token phụ thuộc hỗ trợ của Authorization Server.
3. **Đăng xuất tại IdP:** ứng dụng có thể chuyển người dùng đến end-session endpoint theo OIDC RP-Initiated Logout khi provider hỗ trợ. Cần dùng các tham số và kiểm tra redirect URI theo đặc tả, tránh redirect tùy ý.
4. **Thông báo các phiên khác:** nếu triển khai OIDC Front-Channel Logout hoặc Back-Channel Logout, RP có thể nhận tín hiệu để kết thúc các phiên tương ứng theo đặc tả và cấu hình.

Không phải logout cục bộ nào cũng phải đăng xuất khỏi IdP. Ví dụ, người dùng có thể muốn thoát ứng dụng hiện tại nhưng giữ SSO để vào ứng dụng khác. Sản phẩm cần quyết định hành vi này và giải thích rõ khi cần.

Đối với JWT access token tự chứa, thu hồi ở Authorization Server không đảm bảo mọi Resource Server lập tức biết token đã bị thu hồi nếu chúng chỉ xác minh chữ ký và claim cục bộ. Cách giảm cửa sổ rủi ro gồm thời hạn token ngắn, introspection hoặc trạng thái thu hồi được chia sẻ, và các cơ chế ràng buộc token phù hợp. Không nên tuyên bố logout đã vô hiệu hóa ngay mọi access token nếu kiến trúc không đảm bảo điều đó.

## 10. Xử lý lỗi trước khi tạo phiên

Không tạo phiên ứng dụng nếu một trong các kiểm tra bắt buộc thất bại.

| Tình huống | Xử lý đúng |
|---|---|
| `state` không khớp hoặc callback không gắn với giao dịch đang chờ | Từ chối callback, không đổi code, ghi nhận sự kiện bảo mật. |
| Authorization code hết hạn hoặc đã dùng | Không thử dùng lại; khởi tạo giao dịch mới nếu người dùng tiếp tục. |
| PKCE verifier không khớp | Token endpoint từ chối; không tạo phiên. |
| Token endpoint trả lỗi hoặc phản hồi không hợp lệ | Không tạo phiên; xử lý lỗi theo giao thức và không log token. |
| Chữ ký ID token không hợp lệ | Từ chối kết quả xác thực; không tạo phiên. |
| `iss` không khớp issuer tin cậy | Từ chối; xem xét lỗi cấu hình hoặc issuer mix-up. |
| `aud` không bao gồm client ID | Từ chối ID token. |
| `nonce` không khớp khi đã yêu cầu | Từ chối ID token và giao dịch xác thực. |
| ID token hết hạn hoặc claim thời gian không hợp lệ | Từ chối; không tạo phiên dựa trên token đó. |
| Tài khoản nội bộ bị khóa hoặc không được phép | Không tạo phiên ứng dụng dù IdP xác thực thành công. |
| Không thể lưu phiên hoặc cấp cookie an toàn | Không báo đăng nhập thành công; xử lý lỗi và yêu cầu thử lại khi phù hợp. |

Callback cần được xử lý theo cách tránh lộ code trong log, analytics hoặc trang đích. Sau khi xử lý callback, ứng dụng nên chuyển hướng đến URL nội bộ sạch, không còn chứa authorization code hoặc tham số nhạy cảm.

## 11. Các rủi ro khi nhầm lẫn hai mốc

- **Tạo phiên trước khi xác minh ID token:** kẻ tấn công có thể lợi dụng token giả hoặc phản hồi không hợp lệ để chiếm phiên ứng dụng.
- **Dùng access token như bằng chứng đăng nhập:** OAuth không chuẩn hóa danh tính người dùng trong access token; có thể chấp nhận sai chủ thể hoặc app-only token.
- **Không xoay session ID sau xác thực:** có thể dẫn đến session fixation nếu kẻ tấn công biết hoặc ép nạn nhân dùng một session ID trước đăng nhập.
- **Đồng nhất phiên IdP với phiên ứng dụng:** logout hoặc timeout ở một nơi không tự động kết thúc nơi còn lại.
- **Đồng nhất session cookie với access token:** cookie giữ phiên ứng dụng, access token cấp quyền API; chúng có audience, nơi lưu và vòng đời khác nhau.
- **Giữ token sau logout mà không có chính sách:** backend có thể tiếp tục gọi API bằng token gắn với phiên đã hủy.
- **Dùng email làm định danh liên kết duy nhất:** email có thể thay đổi hoặc được tái cấp; ưu tiên cặp `(iss, sub)` và quy trình liên kết tài khoản rõ ràng.
- **Cho rằng revocation luôn tức thời:** JWT tự chứa có thể tiếp tục được chấp nhận cho đến khi hết hạn nếu Resource Server không kiểm tra trạng thái.

## 12. Ma trận kiểm thử phiên và giao thức

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Code exchange thành công, ID token hợp lệ, tài khoản được phép | Ứng dụng tạo session ID mới và thiết lập phiên. |
| Code exchange thành công nhưng ID token sai chữ ký | Không tạo phiên. |
| ID token hợp lệ nhưng `aud` sai | Không tạo phiên. |
| ID token hợp lệ nhưng nonce sai | Không tạo phiên. |
| OAuth-only access token nhận được nhưng không có OIDC | Không suy luận danh tính người dùng hoặc tạo phiên đăng nhập dựa trên token đó. |
| IdP session còn nhưng application session hết hạn | Ứng dụng yêu cầu đăng nhập lại; IdP có thể SSO theo chính sách. |
| Application session bị logout nhưng access token còn hạn | Phiên ứng dụng bị hủy; backend không tiếp tục dùng token của phiên đã hủy theo chính sách. |
| Refresh token bị thu hồi | Không dùng tiếp refresh token; xử lý yêu cầu xác thực/ủy quyền mới. |
| Session ID trước đăng nhập được gửi lại sau xác thực | Session ID phải được thay mới; ID cũ không còn dùng được. |
| Cookie thiếu `Secure` hoặc `HttpOnly` trong môi trường yêu cầu | Kiểm thử cấu hình thất bại. |
| CSRF request sử dụng cookie phiên | Bị chặn bởi các biện pháp chống CSRF phù hợp. |
| Người dùng logout khỏi ứng dụng | Phiên cục bộ bị hủy; hành vi logout IdP và token revocation theo chính sách đã công bố. |

## 13. Ghi nhớ

Đổi authorization code thành token là bước hoàn tất trao đổi ở tầng OAuth. Với OIDC, client còn phải xác minh ID token theo issuer, chữ ký, audience, thời hạn, nonce và các điều kiện liên quan trước khi chấp nhận kết quả đăng nhập. Sau đó, ứng dụng mới ánh xạ `(iss, sub)` vào tài khoản nội bộ, kiểm tra chính sách và tạo session ID mới cho phiên cục bộ. Phiên IdP, phiên ứng dụng, ID token, access token và refresh token là những trạng thái khác nhau, có mục đích và vòng đời riêng. Logout cục bộ không tự động kết thúc phiên IdP hoặc vô hiệu hóa tức thời mọi access token. Khi thiết kế web, mobile và dịch vụ, hãy giữ ranh giới giữa xác thực giao thức, phiên ứng dụng và quyền truy cập API; chỉ tạo phiên sau khi kết quả xác thực đã được xác minh đầy đủ.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Authorization Code Grant và token endpoint.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- OpenID Connect Core 1.0 — Authentication, ID Token Validation và Session Management.
- OpenID Connect RP-Initiated Logout 1.0 — quy trình yêu cầu đăng xuất tại OpenID Provider.
- OpenID Connect Front-Channel Logout 1.0 và Back-Channel Logout 1.0 — phối hợp kết thúc phiên tại các relying party.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
