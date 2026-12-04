# OAuth không tự định nghĩa cách người dùng đăng nhập

Khi một ứng dụng có nút **Đăng nhập bằng tài khoản khác**, người dùng thường nghĩ rằng OAuth là giao thức đăng nhập. Cách gọi này dễ hiểu trong giao tiếp sản phẩm, nhưng chưa chính xác về mặt kỹ thuật. OAuth 2.0 được thiết kế để **ủy quyền truy cập tài nguyên**. Nó cho phép người dùng cấp cho một ứng dụng quyền gọi API thay mặt họ. OAuth không chuẩn hóa cách ứng dụng xác định danh tính người dùng, cũng không định nghĩa một token danh tính thống nhất.

OpenID Connect (OIDC) bổ sung lớp xác thực danh tính trên nền OAuth 2.0. OIDC định nghĩa cách client yêu cầu thông tin xác thực và nhận **ID token** để biết người dùng nào đã đăng nhập. Vì vậy, khi cần đăng nhập người dùng, cách triển khai phổ biến là dùng OIDC; khi cần cấp quyền truy cập API, dùng các cơ chế ủy quyền của OAuth 2.0. Một luồng OIDC vẫn sử dụng nhiều thành phần OAuth, nhưng hai giao thức giải quyết hai câu hỏi khác nhau.

## OAuth 2.0 giải quyết bài toán ủy quyền

Giả sử người dùng muốn một ứng dụng quản lý lịch đọc các sự kiện trong lịch trực tuyến của họ. Ứng dụng cần được cấp quyền đọc lịch, nhưng không nên yêu cầu người dùng gửi mật khẩu tài khoản lịch cho ứng dụng. OAuth 2.0 cho phép ứng dụng chuyển người dùng đến máy chủ ủy quyền của dịch vụ lịch. Người dùng xác thực với dịch vụ đó, xem quyền được yêu cầu và chấp thuận hoặc từ chối. Nếu được chấp thuận, ứng dụng nhận một **access token** để gọi API lịch trong phạm vi được cấp.

OAuth 2.0 mô tả vai trò và cách các thành phần trao đổi thông tin:

| Thành phần | Vai trò |
| --- | --- |
| **Resource owner** | Chủ sở hữu tài nguyên; thường là người dùng có dữ liệu cần được truy cập. |
| **Client** | Ứng dụng muốn truy cập tài nguyên thay mặt resource owner hoặc bằng danh tính của chính ứng dụng. |
| **Authorization server** | Máy chủ xác thực yêu cầu ủy quyền, xử lý consent và cấp token. |
| **Resource server** | API hoặc dịch vụ bảo vệ tài nguyên và kiểm tra access token trước khi trả dữ liệu. |

Trong ví dụ trên, dịch vụ lịch đóng vai trò authorization server và resource server; ứng dụng quản lý lịch là client. Một hệ thống lớn có thể tách hai vai trò máy chủ này thành các dịch vụ riêng.

Authorization server thường phải xác thực người dùng trước khi cho họ chấp thuận quyền. Tuy nhiên, OAuth không quy định màn hình đăng nhập, loại thông tin xác thực, chính sách MFA hay ý nghĩa chuẩn hóa của một danh tính người dùng. Các chi tiết đó thuộc chính sách và cơ chế của authorization server, hoặc được chuẩn hóa bởi một giao thức khác như OIDC.

Access token là thông tin client trình cho resource server để chứng minh quyền truy cập đã được cấp. Token có thể là chuỗi opaque mà API cần tra cứu, hoặc JWT có thể kiểm tra chữ ký và các claim. Dù ở định dạng nào, access token được phát hành cho mục đích truy cập tài nguyên. Nó không mặc nhiên là bằng chứng đăng nhập có thể dùng ở mọi ứng dụng.

OAuth cũng có những luồng không gắn với người dùng. Ví dụ, một dịch vụ nền có thể dùng client credentials để lấy access token và gọi API bằng quyền của chính dịch vụ đó. Trường hợp này cho thấy OAuth có thể cấp quyền mà không cần có một người dùng đăng nhập.

## OIDC bổ sung lớp xác thực danh tính

OpenID Connect xây dựng trên OAuth 2.0 và thêm quy ước để client xác minh một người dùng đã được OpenID Provider xác thực. Khi client gửi scope `openid`, yêu cầu được hiểu là một yêu cầu OIDC. Sau khi hoàn tất luồng, client nhận **ID token** chứa các claim về danh tính và sự kiện xác thực.

ID token thường là JWT có chữ ký. Một số claim quan trọng gồm:

| Claim | Ý nghĩa |
| --- | --- |
| `iss` | Issuer, định danh OpenID Provider đã phát hành token. |
| `sub` | Subject, định danh người dùng trong phạm vi issuer. Đây thường là khóa định danh ổn định để liên kết tài khoản. |
| `aud` | Audience, client hoặc các bên nhận mà ID token được phát hành cho. Client phải xác nhận audience có chứa `client_id` của mình. |
| `exp` | Thời điểm token hết hạn. Client không được chấp nhận token đã hết hạn. |
| `iat` | Thời điểm token được phát hành. |
| `nonce` | Giá trị liên kết ID token với yêu cầu xác thực ban đầu nếu client đã gửi nonce. |
| `auth_time`, `acr`, `amr` | Các thông tin bổ sung về thời điểm hoặc mức độ/phương thức xác thực, nếu provider phát hành và hệ thống có quy ước sử dụng chúng. |

OIDC cũng định nghĩa UserInfo endpoint để client yêu cầu thêm thông tin người dùng bằng access token phù hợp. Client chỉ nên yêu cầu các claim cần thiết. Chẳng hạn, `profile` và `email` yêu cầu một số nhóm thông tin hồ sơ; chúng không thay thế quyền truy cập API nghiệp vụ.

Khi tạo tài khoản nội bộ từ thông tin OIDC, nên dùng cặp `iss` và `sub` làm định danh liên kết với nhà cung cấp. Email có thể thay đổi, có thể chưa được xác minh hoặc có thể được tái sử dụng theo chính sách của nhà cung cấp; vì vậy không nên mặc định email là khóa định danh bất biến. Nếu nghiệp vụ cần dựa vào email, hãy kiểm tra trạng thái xác minh như `email_verified` và áp dụng quy tắc riêng của hệ thống.

Hai token có mục đích và audience khác nhau:

| Tiêu chí | Access token | ID token |
| --- | --- | --- |
| Dùng để | Gọi resource server/API | Cho client biết kết quả xác thực và danh tính subject |
| Audience | API hoặc tài nguyên đích | Client đã yêu cầu xác thực |
| Nội dung | Quyền, scope, subject hoặc thông tin phục vụ API tùy thiết kế | Các claim OIDC về issuer, subject, audience và sự kiện xác thực |
| Định dạng | Có thể opaque hoặc JWT | JWT theo OIDC |
| Nơi kiểm tra | Resource server | OIDC client |

Không gửi ID token đến API để thay access token. Ngược lại, không lấy access token rồi tự suy ra rằng người dùng đã đăng nhập vào ứng dụng. Một access token có thể đại diện cho quyền của dịch vụ, có audience dành riêng cho một API, hoặc không chứa thông tin danh tính theo định dạng mà client có thể hiểu.

## Luồng Authorization Code với PKCE

Với ứng dụng web, ứng dụng di động và các client hiện đại, luồng **Authorization Code kết hợp PKCE** là lựa chọn nền tảng phổ biến. Khi dùng OIDC, client thêm scope `openid` và xử lý ID token. Luồng này tách việc xác thực người dùng tại provider khỏi việc trao đổi token của ứng dụng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Ứng dụng (client)
    participant AS as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Chọn Đăng nhập
    C->>C: Tạo state, nonce, code_verifier
    C->>AS: /authorize với code_challenge và scope
    AS->>U: Xác thực người dùng và xử lý consent
    U->>AS: Hoàn tất xác thực / chấp thuận
    AS-->>C: Redirect về callback với authorization code và state
    C->>C: Kiểm tra state
    C->>AS: /token với authorization code và code_verifier
    AS-->>C: ID token, access token và có thể có refresh token
    C->>C: Xác minh ID token, tạo phiên ứng dụng
    C->>API: Gọi API bằng access token
    API-->>C: Trả dữ liệu nếu token và quyền hợp lệ
```

Các bước chính:

1. **Chuẩn bị yêu cầu.** Client tạo một giá trị `state` ngẫu nhiên, khó đoán và gắn với phiên/trình duyệt đang bắt đầu đăng nhập. Với OIDC, client tạo thêm `nonce` để liên kết ID token với yêu cầu. Client cũng tạo `code_verifier` ngẫu nhiên đủ mạnh, sau đó tính `code_challenge` bằng phép băm SHA-256 theo phương thức `S256`.
2. **Chuyển đến authorization endpoint.** Client gửi yêu cầu có `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state` và `code_challenge`. Với OIDC, scope phải có `openid`; có thể yêu cầu thêm `profile`, `email` hoặc scope của API nếu thực sự cần.
3. **Xác thực và consent.** Authorization server tự thực hiện quy trình xác thực theo chính sách của mình. Người dùng xem ứng dụng đang yêu cầu quyền gì và chấp thuận hoặc từ chối. Consent không có nghĩa ứng dụng được toàn quyền truy cập; nó chỉ cấp các quyền được mô tả trong yêu cầu và chính sách của provider.
4. **Nhận authorization code.** Nếu được chấp thuận, authorization server chuyển hướng trình duyệt về `redirect_uri` đã đăng ký, kèm authorization code và `state`. Client phải đối chiếu `state` với giá trị đã lưu trước khi tiếp tục. Authorization code có thời hạn ngắn, chỉ dùng một lần và gắn với client/redirect URI theo quy tắc của authorization server.
5. **Đổi code lấy token.** Client gửi authorization code cùng `code_verifier` đến token endpoint. Authorization server tính lại challenge và chỉ cấp token nếu verifier khớp với challenge đã nhận ở bước đầu. Client confidential còn phải xác thực với authorization server theo phương thức đã đăng ký; public client không thể giữ một client secret bí mật trong ứng dụng phân phối cho người dùng.
6. **Xác minh danh tính và tạo phiên.** Với OIDC, client xác minh ID token trước khi tin vào các claim. Sau đó ứng dụng có thể tạo phiên đăng nhập riêng. Nếu cần gọi API, client gửi access token đến đúng resource server.

PKCE làm cho authorization code bị đánh cắp trên đường chuyển hướng không đủ để đổi token: kẻ tấn công còn cần `code_verifier` tương ứng. PKCE đặc biệt quan trọng với public client như ứng dụng di động và ứng dụng chạy trong trình duyệt; nó cũng là lớp bảo vệ nên dùng cho confidential client.

`state`, `nonce` và PKCE có liên quan nhưng không thay thế nhau. `state` liên kết phản hồi với yêu cầu do client khởi tạo và giúp phòng chống CSRF/login CSRF. `nonce` liên kết ID token với yêu cầu OIDC, giúp phát hiện token bị phát lại hoặc gắn nhầm vào phiên. PKCE ràng buộc việc đổi authorization code với client đã khởi tạo yêu cầu.

## Scope, consent và quyền thực tế

Scope mô tả phạm vi quyền mà client yêu cầu. Tên và ý nghĩa của scope do authorization server hoặc API định nghĩa. Ví dụ:

- `openid`: yêu cầu thực hiện xác thực theo OIDC và nhận ID token.
- `profile`, `email`: yêu cầu các nhóm claim hồ sơ hoặc email theo quy tắc OIDC và provider.
- `calendar.read`: quyền đọc lịch do API lịch định nghĩa.
- `orders.read`, `orders.write`: các quyền đọc và cập nhật đơn hàng do API nghiệp vụ định nghĩa.

Scope không phải là danh tính, cũng không tự mô tả đầy đủ quyền trên từng bản ghi. API có thể cần kiểm tra thêm người dùng có sở hữu đơn hàng hay thuộc tenant tương ứng hay không. Vì vậy, resource server phải kiểm tra cả token lẫn quy tắc phân quyền của nghiệp vụ.

Client nên yêu cầu quyền tối thiểu cần cho tác vụ hiện tại. Có thể dùng cấp quyền tăng dần: ban đầu chỉ xin quyền đọc hồ sơ, sau đó mới yêu cầu quyền lịch hoặc đơn hàng khi người dùng bật tính năng tương ứng. Điều này giúp người dùng hiểu lý do cấp quyền và giảm hậu quả nếu token bị lộ.

Consent có thể do người dùng chấp thuận, do quản trị viên tổ chức phê duyệt hoặc được provider xử lý theo chính sách đã cấu hình. Client không nên tự giả định mọi scope đều cần màn hình consent riêng, hoặc consent của người dùng thay thế việc kiểm tra quyền ở API. API vẫn phải giới hạn hành động theo audience, scope, subject, tenant và chính sách tài nguyên.

## Xác minh token đúng nơi

Việc giải mã JWT chỉ cho thấy nội dung claim; nó không chứng minh token được phát hành bởi một issuer đáng tin cậy hoặc chưa bị sửa đổi. Hệ thống phải xác minh token theo đúng loại và đúng vai trò.

**Client xác minh ID token OIDC** trước khi dùng nó để đăng nhập:

- Chỉ tin issuer đã cấu hình. Có thể dùng metadata discovery và JWKS của issuer qua HTTPS để tìm khóa xác minh; không lấy khóa từ nguồn tùy ý do token tự chỉ ra.
- Kiểm tra chữ ký bằng thuật toán được cho phép và khóa phù hợp. Không chấp nhận thuật toán không an toàn hoặc chữ ký bị bỏ qua.
- So khớp chính xác `iss`; kiểm tra `aud` có chứa `client_id` của ứng dụng. Nếu có nhiều audience, xử lý `azp` theo quy tắc OIDC.
- Kiểm tra `exp` và các giới hạn thời gian liên quan; chỉ chấp nhận `nbf` nếu token đã đến thời điểm có hiệu lực. Có thể cho phép sai lệch đồng hồ nhỏ theo cấu hình.
- Nếu yêu cầu đã gửi `nonce`, phải kiểm tra claim `nonce` trong ID token khớp với giá trị đã lưu và chỉ dùng một lần. Nếu yêu cầu chính sách thời điểm xác thực gần đây, kiểm tra thêm `auth_time` theo điều kiện đã yêu cầu.

**Resource server xác minh access token** theo hợp đồng của API:

- Nếu token là JWT, kiểm tra chữ ký, issuer, audience của API, thời hạn và các claim/scope cần thiết theo profile token mà hệ thống chấp nhận.
- Nếu token là opaque, dùng introspection endpoint hoặc cơ chế kiểm tra được authorization server cung cấp. Chỉ xử lý token là hợp lệ khi trạng thái và thông tin trả về đáp ứng yêu cầu.
- Sau khi xác minh token, tiếp tục kiểm tra quyền trên tài nguyên cụ thể. Một scope `orders.read` không có nghĩa người gọi được đọc mọi đơn hàng.

API nên nhận access token qua header `Authorization: Bearer ...` trên kết nối TLS. Không đặt token trong URL, nơi chúng có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, header referrer hoặc hệ thống phân tích. Không ghi token, authorization code, refresh token hay client secret vào log.

## Phiên đăng nhập, refresh và thu hồi

Một hệ thống thường có ba vòng đời khác nhau:

1. **Phiên tại OpenID Provider.** Provider có thể giữ cookie phiên sau khi người dùng đăng nhập. Nhờ đó lần ủy quyền tiếp theo có thể không cần nhập lại thông tin xác thực, tùy chính sách của provider.
2. **Phiên của ứng dụng.** Sau khi xác minh ID token, ứng dụng thường tạo phiên riêng để duy trì trạng thái đăng nhập. Với web, phiên có thể được biểu diễn bằng cookie `Secure`, `HttpOnly` và `SameSite` phù hợp; cần bảo vệ CSRF cho các thao tác dựa trên cookie. Nên đổi session identifier sau khi đăng nhập hoặc nâng quyền, và đặt thời hạn không hoạt động cùng thời hạn tối đa.
3. **Vòng đời access token.** Access token có thời hạn riêng và được gửi đến API. Phiên ứng dụng có thể còn hiệu lực trong khi access token đã hết hạn, hoặc access token có thể còn hiệu lực sau khi người dùng đăng xuất khỏi giao diện.

Khi access token hết hạn, client có thể dùng refresh token nếu authorization server đã cấp và chính sách cho phép. Refresh token chỉ gửi đến token endpoint để xin token mới; không gửi nó đến API. Đây là thông tin có giá trị cao vì nó có thể kéo dài khả năng truy cập. Client phải lưu trữ refresh token an toàn, giới hạn nơi sử dụng và không đưa vào log.

Với refresh token cho client công khai, nên dùng **rotation**: mỗi lần refresh, server cấp refresh token mới và vô hiệu hóa token cũ. Nếu token cũ bị dùng lại, server có thể phát hiện dấu hiệu bị đánh cắp và thu hồi cả nhóm token liên quan. Khi nền tảng hỗ trợ, sender-constrained token như DPoP hoặc mTLS có thể ràng buộc token với khóa của client, giảm nguy cơ kẻ lấy được token dùng lại token đó từ nơi khác.

OAuth có cơ chế token revocation để client yêu cầu thu hồi token. Tuy nhiên, hiệu lực thu hồi phụ thuộc cách resource server kiểm tra token. Một JWT access token tự chứa được API xác minh hoàn toàn ngoại tuyến có thể tiếp tục được chấp nhận đến `exp`, trừ khi API có thêm cơ chế kiểm tra trạng thái, denylist hoặc thời hạn rất ngắn. Vì vậy, nếu cần thu hồi gần như tức thời, kiến trúc phải tính đến introspection hoặc cơ chế đồng bộ trạng thái thu hồi.

Đăng xuất khỏi ứng dụng thường cần xóa phiên cục bộ và thu hồi refresh token nếu phù hợp. Nếu sản phẩm cần đăng xuất cả phiên tại provider, phải tích hợp cơ chế logout OIDC/provider tương ứng. Không nên giả định xóa cookie ứng dụng sẽ tự động đăng xuất người dùng khỏi provider, hoặc thu hồi ngay mọi access token đã phát hành.

## Áp dụng theo loại ứng dụng

| Loại ứng dụng | Cách triển khai thường dùng | Điểm cần chú ý |
| --- | --- | --- |
| **Web có backend** | Backend đóng vai confidential client, dùng Authorization Code + PKCE, đổi code ở server và tạo phiên ứng dụng bằng cookie. | Giữ token ở phía server khi có thể; cookie cần thuộc tính bảo mật và cơ chế chống CSRF. Không để token xuất hiện trong URL hoặc log. |
| **Single-page application (SPA)** | Là public client, dùng Authorization Code + PKCE. Có thể dùng Backend-for-Frontend (BFF) để backend giữ token và trình duyệt chỉ giữ cookie phiên. | Không nhúng client secret vào mã frontend. Nếu trình duyệt giữ token, cần giảm nguy cơ XSS, hạn chế thời gian và phạm vi token, tránh lưu bền vững ở nơi JavaScript có thể đọc nếu kiến trúc cho phép. |
| **Ứng dụng di động native** | Dùng trình duyệt hệ thống để người dùng xác thực, sau đó quay lại ứng dụng qua universal link/app link hoặc callback đã đăng ký; dùng Authorization Code + PKCE. | Ứng dụng di động là public client; không nhúng client secret dùng chung. Lưu token trong kho bảo mật của hệ điều hành và xác minh liên kết callback để giảm nguy cơ ứng dụng khác chiếm luồng trả về. |
| **Dịch vụ gọi dịch vụ** | Thường dùng client credentials hoặc cơ chế danh tính workload để lấy access token có audience và quyền hẹp. | Đây là quyền của workload, không phải đăng nhập người dùng. Bảo vệ thông tin xác thực của workload, giới hạn scope và kiểm tra audience ở API. |

Trong ứng dụng web hoặc di động có giao diện đăng nhập người dùng, OIDC giúp client nhận biết người dùng; access token vẫn dành cho API. Trong giao tiếp giữa dịch vụ, OAuth có thể cấp quyền cho workload mà không cần ID token của người dùng. Việc lựa chọn flow phải dựa trên loại client, nơi có thể giữ bí mật và chủ thể mà token đại diện.

## Các lỗi thiết kế thường gặp

- **Dùng access token làm bằng chứng đăng nhập.** Token có thể dành cho API khác hoặc đại diện cho một dịch vụ. Dùng OIDC và xác minh ID token để thiết lập danh tính người dùng.
- **Chỉ giải mã JWT rồi tin claim.** Phải xác minh chữ ký, issuer, audience, thời hạn và các điều kiện liên quan trước khi sử dụng.
- **Gửi ID token đến API.** API cần access token có audience dành cho API và phải tự kiểm tra quyền.
- **Coi scope là toàn bộ phân quyền.** Scope thường là quyền ở mức API; vẫn phải kiểm tra quyền sở hữu, tenant và chính sách nghiệp vụ.
- **Bỏ PKCE hoặc dùng redirect URI quá rộng.** Luôn dùng PKCE với `S256`, đăng ký redirect URI chính xác và tránh chuyển hướng mở.
- **Đặt client secret trong SPA hoặc ứng dụng di động.** Mã phân phối đến thiết bị người dùng không thể giữ bí mật dùng chung; hãy đăng ký client là public và dùng PKCE.
- **Nghĩ rằng logout sẽ thu hồi mọi token ngay lập tức.** Phải quản lý riêng phiên ứng dụng, phiên provider, refresh token và thời hạn access token.
- **Xin quá nhiều quyền ngay từ đầu.** Yêu cầu scope tối thiểu, giải thích lý do và chỉ xin thêm khi tính năng cần.

Trong thiết kế mới, nên ưu tiên Authorization Code với PKCE và tránh các luồng cũ không phù hợp với ứng dụng hiện đại như Implicit Flow hoặc Resource Owner Password Credentials Grant. Mọi endpoint trao đổi token và callback phải dùng HTTPS; redirect URI phải khớp chính xác với giá trị đã đăng ký. `state`, `nonce`, PKCE, thời hạn token, kiểm tra audience và lưu trữ an toàn là các lớp bảo vệ bổ sung cho nhau.

## Tự kiểm tra qua một tình huống

Một ứng dụng bán hàng muốn cho người dùng đăng nhập bằng một OpenID Provider và sau đó đọc đơn hàng từ API bán hàng. Thiết kế hợp lý có thể diễn ra như sau:

1. Ứng dụng khởi tạo OIDC Authorization Code + PKCE với `openid profile` và scope API tối thiểu như `orders.read`.
2. Sau khi nhận authorization code, ứng dụng đổi code cùng `code_verifier` lấy token. Ứng dụng xác minh ID token, dùng `iss` và `sub` để liên kết tài khoản, rồi tạo phiên đăng nhập riêng.
3. Khi cần đọc đơn hàng, ứng dụng gửi access token đến API bán hàng. API kiểm tra token được phát hành bởi issuer tin cậy, có audience dành cho API, chưa hết hạn và có quyền `orders.read`; sau đó API kiểm tra người dùng có quyền xem đơn hàng cụ thể hay không.
4. Khi người dùng đăng xuất, ứng dụng xóa phiên của mình và xử lý refresh token theo chính sách thu hồi. Nếu access token là JWT được API xác minh ngoại tuyến, API có thể vẫn chấp nhận token đó cho đến khi hết hạn nếu không có cơ chế thu hồi bổ sung.

Tình huống này thể hiện ranh giới trách nhiệm: **OIDC giúp ứng dụng xác minh người dùng đã đăng nhập; OAuth 2.0 giúp cấp quyền để ứng dụng gọi API; API vẫn chịu trách nhiệm kiểm tra quyền trên tài nguyên.** Các nguyên tắc này áp dụng chung cho web, mobile và dịch vụ, độc lập với ngôn ngữ lập trình hay framework triển khai.
