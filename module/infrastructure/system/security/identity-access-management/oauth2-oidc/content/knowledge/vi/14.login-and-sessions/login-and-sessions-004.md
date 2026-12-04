# SSO qua phiên provider và giới hạn trình duyệt

Single Sign-On (SSO) cho phép người dùng đăng nhập một lần tại nhà cung cấp danh tính (OpenID Provider, OP) rồi tiếp tục truy cập nhiều ứng dụng (Relying Party, RP) mà không phải nhập lại thông tin xác thực ở mỗi ứng dụng. Trong OpenID Connect (OIDC), trải nghiệm này thường dựa trên phiên đăng nhập mà OP duy trì trong trình duyệt. Khi ứng dụng thứ hai chuyển trình duyệt đến OP, OP có thể nhận ra phiên hiện có và hoàn tất authorization request mà không yêu cầu người dùng đăng nhập lại.

SSO không có nghĩa mọi ứng dụng dùng chung một phiên hoặc cookie. Mỗi RP vẫn có phiên ứng dụng riêng và phải tự xác minh kết quả OIDC trước khi tạo phiên. Cơ chế SSO dựa trên trình duyệt cũng chịu ảnh hưởng của chính sách cookie, chống theo dõi, phân vùng lưu trữ và giới hạn iframe của từng trình duyệt. Thiết kế hiện đại nên ưu tiên điều hướng cấp cao nhất (top-level navigation) đến OP với Authorization Code Flow + PKCE, đồng thời có phương án xử lý khi phiên OP không còn khả dụng.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. SSO dựa trên phiên của OpenID Provider

Trong kiến trúc OIDC, OP là hệ thống xác thực và phát hành ID token. RP là ứng dụng muốn xác thực người dùng. Khi người dùng đăng nhập tại OP, OP có thể tạo một phiên đăng nhập phía OP và duy trì phiên đó bằng cookie của domain OP.

Ví dụ một tổ chức có hai ứng dụng:

- `planner.example.test` là ứng dụng quản lý công việc.
- `expenses.example.test` là ứng dụng quản lý chi phí.
- `login.example.test` là OpenID Provider dùng chung.

Người dùng đăng nhập vào Planner. Sau đó, khi mở Expenses, ứng dụng chuyển trình duyệt đến `login.example.test` để thực hiện OIDC. Vì trình duyệt đang có phiên OP, OP có thể nhận ra người dùng và tiếp tục cấp authorization response mà không hỏi lại mật khẩu, tùy chính sách xác thực, consent và mức bảo đảm của giao dịch.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant P as Planner RP
    participant OP as OpenID Provider
    participant E as Expenses RP
    U->>B: Mở Planner
    B->>P: Yêu cầu trang được bảo vệ
    P-->>B: Chuyển đến OP để đăng nhập
    B->>OP: Authorization request
    OP->>U: Xác thực người dùng lần đầu
    OP-->>B: Authorization response
    B->>P: Callback với code/state
    P->>OP: Đổi code và xác minh OIDC
    P-->>B: Tạo phiên Planner
    U->>B: Mở Expenses
    B->>E: Yêu cầu trang được bảo vệ
    E-->>B: Chuyển đến OP
    B->>OP: Authorization request mới
    Note over B,OP: Cookie phiên OP được gửi trong ngữ cảnh top-level của OP
    OP-->>B: Authorization response không cần nhập lại mật khẩu nếu chính sách cho phép
    B->>E: Callback với code/state
    E->>OP: Đổi code và xác minh OIDC
    E-->>B: Tạo phiên Expenses riêng
```

Trong luồng này, OP không chuyển cookie phiên của Planner sang Expenses. OP chỉ dùng phiên của chính mình để quyết định có cần tương tác xác thực lại hay không. Mỗi RP nhận một authorization response dành cho `client_id` của nó, xác minh ID token và tạo phiên cục bộ riêng.

## 2. Phân biệt phiên OP, phiên RP và token

SSO hoạt động tốt khi các thành phần được hiểu đúng vai trò:

| Thành phần | Chủ sở hữu | Mục đích | Có được chia sẻ giữa các RP không? |
|---|---|---|---|
| Phiên OP | OpenID Provider | Duy trì trạng thái đăng nhập tại hệ thống danh tính và hỗ trợ SSO. | Trình duyệt có thể gửi cookie OP khi điều hướng đến cùng OP; RP không đọc hoặc dùng trực tiếp cookie này. |
| Phiên RP | Từng ứng dụng | Duy trì trạng thái đăng nhập và quyền trong ứng dụng cụ thể. | Không. Mỗi RP tạo, quản lý và kết thúc phiên của chính mình. |
| ID token | OP phát hành cho một OIDC client | Truyền kết quả xác thực cho đúng client, với audience phù hợp. | Không dùng lại ID token của RP này để đăng nhập RP khác. |
| Access token | Authorization Server cấp cho resource | Cho phép gọi API/resource có audience và scope phù hợp. | Không mặc nhiên dùng chung; phải đúng audience/resource và chính sách. |
| Refresh token | Authorization Server cấp cho client/grant | Xin access token mới trong phạm vi grant đã cấp. | Không chia sẻ giữa các client hoặc phiên người dùng. |

Một phiên OP còn hiệu lực không đảm bảo phiên RP còn hiệu lực. Ngược lại, phiên RP có thể vẫn tồn tại sau khi phiên OP hết hạn hoặc người dùng đăng xuất tại OP, trừ khi có cơ chế phối hợp logout và RP xử lý tín hiệu đó. Access token cũng có thể còn hiệu lực đến khi hết hạn dù người dùng đã đóng một phiên trình duyệt.

## 3. Điều gì xảy ra khi người dùng mở ứng dụng thứ hai?

Khi người dùng truy cập RP thứ hai, RP thường khởi tạo Authorization Code Flow với các tham số mới:

- `client_id` của RP thứ hai.
- `redirect_uri` đã đăng ký cho RP thứ hai.
- `scope` cần thiết, thường có `openid`.
- `state` ngẫu nhiên cho giao dịch mới.
- PKCE `code_challenge` mới, thường dùng `S256`.
- `nonce` mới nếu client sử dụng nonce trong OIDC request.

Trình duyệt được điều hướng đến authorization endpoint của OP ở top-level. Trong ngữ cảnh đó, OP là website đang được mở trực tiếp nên cookie phiên OP thường được xử lý như cookie first-party. Nếu cookie còn hiệu lực và chính sách OP cho phép, OP có thể tiếp tục mà không yêu cầu người dùng nhập lại thông tin xác thực.

OP vẫn có thể yêu cầu tương tác khi:

- Phiên OP hết hạn hoặc bị xóa.
- Người dùng chưa từng đăng nhập trên browser profile hoặc thiết bị đó.
- Chính sách yêu cầu MFA, xác thực lại hoặc mức bảo đảm cao hơn.
- Authorization request có `prompt=login` hoặc yêu cầu `max_age` khiến lần xác thực cũ không còn đủ mới.
- Người dùng cần consent cho quyền mới hoặc OP cần xác nhận lại consent.
- Quản trị viên, risk engine hoặc chính sách truy cập yêu cầu bước xác minh bổ sung.

Do đó, SSO là khả năng tái sử dụng phiên OP theo chính sách, không phải cam kết bỏ qua mọi bước đăng nhập hoặc consent.

## 4. Top-level navigation và third-party context

Trình duyệt phân biệt website đang được mở trực tiếp với website được nhúng bên trong một trang khác. Sự khác biệt này ảnh hưởng đến cookie và storage.

- **Top-level navigation:** người dùng hoặc ứng dụng điều hướng toàn bộ tab đến OP. OP trở thành website chính trong tab.
- **Third-party context:** OP được nhúng trong iframe hoặc được gọi như một tài nguyên bên thứ ba bên trong trang của RP khác.

Nhiều cơ chế SSO cũ cố kiểm tra phiên OP bằng iframe ẩn. Khi OP nằm trong iframe trên domain của RP, cookie OP có thể bị xem là third-party cookie. Trình duyệt có thể chặn cookie, phân vùng storage hoặc giới hạn quyền truy cập. Khi đó iframe không đọc được phiên OP dù người dùng đã đăng nhập tại OP trong một tab top-level.

Điều này tạo ra khác biệt quan trọng:

| Cách tương tác | Ngữ cảnh cookie của OP | Độ tin cậy vận hành |
|---|---|---|
| Chuyển hướng tab đến OP | OP là top-level site | Thường phù hợp hơn với luồng đăng nhập tương tác và SSO. |
| Mở popup đến OP | OP có thể là top-level browsing context riêng; hành vi phụ thuộc browser và popup policy | Có thể dùng nhưng cần xử lý popup blocking, callback và đóng cửa sổ an toàn. |
| Nhúng OP trong iframe ẩn | OP là third-party context | Có thể thất bại khi third-party cookies bị chặn hoặc storage bị phân vùng. |
| Gọi endpoint OP từ JavaScript cross-site | Chịu CORS, cookie credentials và chính sách third-party storage | Không nên dùng để thay thế authorization flow chuẩn. |

Vì vậy, không nên xây dựng trải nghiệm đăng nhập mới dựa vào giả định rằng iframe ẩn luôn đọc được cookie OP. Hãy thiết kế luồng có thể chuyển trình duyệt đến OP ở top-level khi cần xác minh hoặc lấy authorization response.

## 5. Third-party cookie blocking ảnh hưởng thế nào?

Các trình duyệt hiện đại tăng cường bảo vệ quyền riêng tư bằng cách chặn, giới hạn hoặc phân vùng cookie bên thứ ba. Hành vi cụ thể thay đổi theo trình duyệt, phiên bản, chế độ riêng tư, thiết lập người dùng và chính sách tổ chức.

Khi third-party cookie bị chặn, các tính năng sau có thể không hoạt động như mong đợi:

- Silent authentication qua iframe dùng `prompt=none`.
- Kiểm tra trạng thái phiên OP bằng iframe theo OIDC Session Management.
- Một số triển khai front-channel logout dựa trên iframe.
- Các widget hoặc ứng dụng nhúng cần đọc cookie OP từ context của RP.
- Cơ chế tracking hoặc liên kết người dùng cross-site dựa vào cookie chung.

Điều này không có nghĩa SSO qua top-level navigation bị loại bỏ. Khi trình duyệt điều hướng trực tiếp đến OP, OP thường có thể dùng cookie first-party của domain mình. Người dùng có thể cần thấy một lần chuyển hướng toàn trang, nhưng trải nghiệm vẫn có thể không yêu cầu nhập lại mật khẩu nếu phiên OP hợp lệ.

### Storage partitioning

Một số trình duyệt phân vùng cookie hoặc storage theo top-level site. Khi cùng một OP được nhúng trong hai RP khác nhau, dữ liệu trong iframe có thể được tách thành hai vùng độc lập. Điều này ngăn một RP dùng trạng thái third-party của OP để theo dõi người dùng ở RP khác, nhưng cũng khiến các cơ chế silent SSO cũ không còn chia sẻ trạng thái như trước.

Cookie có thuộc tính `Partitioned` (CHIPS) được thiết kế cho một số trường hợp cookie bên thứ ba cần trạng thái riêng theo từng top-level site. Vì mỗi RP có partition riêng, cookie phân vùng không tự tạo ra một phiên SSO dùng chung xuyên mọi RP. Không nên coi CHIPS là cách khôi phục cơ chế chia sẻ cookie toàn cục.

### Storage Access API và ngoại lệ trình duyệt

Một số nền tảng trình duyệt cung cấp cơ chế để tài liệu nhúng yêu cầu quyền truy cập storage bên thứ ba. Cơ chế này có thể cần tương tác người dùng, điều kiện sử dụng hoặc hỗ trợ riêng của browser. Không nên xem đây là nền tảng phổ quát cho SSO hoặc giả định mọi người dùng đều cấp quyền. Nếu sản phẩm phụ thuộc cơ chế này, cần có fallback top-level navigation và kiểm thử theo từng trình duyệt được hỗ trợ.

## 6. `prompt=none` và silent authentication

OIDC hỗ trợ tham số `prompt=none` để yêu cầu OP không hiển thị giao diện tương tác. Nếu OP có thể hoàn tất yêu cầu dựa trên phiên và consent hiện có, nó trả authorization response bình thường. Nếu cần tương tác, OP trả lỗi phù hợp, thường là `login_required`, `interaction_required`, `consent_required` hoặc lỗi theo đặc tả/provider.

`prompt=none` không phải một grant type riêng và không đảm bảo người dùng được đăng nhập im lặng. Nó chỉ yêu cầu OP xử lý mà không hiển thị UI. Nếu browser chặn cookie OP trong iframe, OP có thể không nhận ra phiên đã tồn tại và trả `login_required`.

### Luồng xử lý phù hợp

1. RP kiểm tra phiên cục bộ của mình.
2. Nếu phiên RP không còn, RP có thể thử xác thực không tương tác khi phù hợp với UX và chính sách.
3. RP gửi authorization request có `prompt=none`, `state`, PKCE và các tham số OIDC cần thiết.
4. Nếu OP trả thành công, RP xác minh callback và token như một giao dịch bình thường.
5. Nếu OP trả `login_required` hoặc `interaction_required`, RP chuyển sang luồng top-level tương tác để người dùng đăng nhập hoặc hoàn tất MFA/consent.
6. Nếu người dùng hủy hoặc vẫn không thể xác thực, RP hiển thị trạng thái phù hợp thay vì lặp lại silent request.

Không tạo vòng lặp iframe liên tục khi `prompt=none` thất bại. Một lỗi có thể lặp vô hạn, tăng tải OP và làm trải nghiệm người dùng bị treo. Cần giới hạn số lần thử, phân biệt lỗi tương tác với lỗi cấu hình và có nút tiếp tục đăng nhập rõ ràng.

## 7. Giới hạn của iframe và OIDC Session Management

OIDC Session Management 1.0 mô tả cách RP có thể theo dõi trạng thái phiên OP thông qua `check_session_iframe` và cơ chế trao đổi thông điệp giữa các iframe. Một số triển khai dùng iframe ẩn để kiểm tra session state hoặc phát hiện thay đổi phiên.

Các cơ chế này có thể phụ thuộc vào việc OP truy cập được cookie hoặc trạng thái trong third-party context. Khi trình duyệt chặn third-party cookies hoặc phân vùng storage, iframe có thể không nhận được trạng thái như thiết kế ban đầu. Kết quả có thể là:

- RP không phát hiện được người dùng đã logout tại OP.
- RP hiểu nhầm session state thay đổi là lỗi hoặc yêu cầu đăng nhập lại.
- Silent re-authentication thất bại dù người dùng có phiên OP trong top-level context.
- Hành vi khác nhau giữa Chrome, Safari, Firefox, trình duyệt nhúng và chế độ riêng tư.

Không nên xem iframe session check là nguồn sự thật duy nhất về trạng thái đăng nhập. Phiên RP phải được quản lý độc lập. Với ứng dụng cần phối hợp logout đáng tin cậy, cân nhắc cơ chế server-to-server như OIDC Back-Channel Logout khi OP và RP hỗ trợ, đồng thời vẫn giữ timeout và thu hồi phiên cục bộ.

## 8. Logout và giới hạn trình duyệt

Đăng xuất khỏi OP và đăng xuất khỏi một RP là hai thao tác khác nhau.

- **RP local logout:** RP hủy phiên cục bộ, xóa cookie của chính RP và xử lý token theo chính sách.
- **OP logout:** người dùng được điều hướng đến OP để kết thúc phiên đăng nhập tại nhà cung cấp.
- **Front-Channel Logout:** OP thông báo đến RP thông qua trình duyệt, thường bằng iframe hoặc điều hướng front-channel. Cơ chế có thể bị ảnh hưởng bởi cookie và giới hạn iframe.
- **Back-Channel Logout:** OP gửi logout token trực tiếp đến endpoint RP qua kênh server-to-server. Cơ chế này không phụ thuộc trình duyệt gửi third-party cookie, nhưng RP phải xác minh logout token và tìm đúng các phiên cần kết thúc.

Top-level navigation đến end-session endpoint thường ít phụ thuộc third-party cookie hơn iframe, nhưng nó chỉ kết thúc phiên OP theo khả năng provider. Không mặc định rằng mọi RP session hoặc access token ở mọi API đã bị vô hiệu hóa tức thời. Mỗi RP cần xử lý local session, back-channel logout hoặc cơ chế thu hồi phù hợp.

Nếu OP hỗ trợ RP-Initiated Logout, RP cần dùng endpoint và redirect URI sau logout đã được đăng ký. Các tham số như `id_token_hint`, `post_logout_redirect_uri` và `state` phải được xử lý theo đặc tả/provider. Không chuyển hướng người dùng đến URL logout tùy ý do client cung cấp.

## 9. SSO trên mobile và desktop native

Ứng dụng native nên dùng trình duyệt hệ thống hoặc user-agent bên ngoài theo RFC 8252 cho OAuth authorization request. Cách này cho phép ứng dụng có thể dùng lại phiên đăng nhập của trình duyệt hoặc authentication session do hệ điều hành quản lý.

Embedded WebView thường có cookie jar riêng hoặc hành vi storage khác trình duyệt hệ thống. Vì vậy, người dùng có thể phải đăng nhập lại trong WebView dù đã đăng nhập ở browser, hoặc WebView có thể tạo bề mặt tấn công do ứng dụng kiểm soát nội dung hiển thị. Không nên dùng embedded user-agent để giả lập SSO.

Các điểm cần lưu ý:

- Dùng Authorization Code + PKCE cho native public client.
- Mở user-agent hệ thống, không nhúng trang đăng nhập OP vào WebView do ứng dụng kiểm soát.
- Dùng redirect URI theo RFC 8252, chẳng hạn claimed HTTPS, private-use URI scheme hoặc loopback cho desktop.
- Không nhúng client secret vào binary mobile/desktop.
- Không giả định mọi browser hoặc OS đều chia sẻ cùng cookie jar; kiểm thử trên các nền tảng được hỗ trợ.
- Nếu hệ điều hành cung cấp authentication session có chia sẻ trạng thái, giải thích hành vi cho người dùng và vẫn xác minh OIDC response như bình thường.

## 10. SSO không thay thế xác minh và chính sách tại RP

Ngay cả khi OP đã có phiên đăng nhập, mỗi RP vẫn phải xử lý authorization response như một giao dịch OIDC mới:

1. Xác minh `state` và liên kết callback với request đang chờ.
2. Đổi authorization code bằng PKCE verifier; confidential client xác thực theo phương thức đã đăng ký.
3. Xác minh chữ ký ID token, `iss`, `aud`, thời hạn, `nonce` và các claim yêu cầu.
4. Liên kết danh tính theo `(iss, sub)`; không chỉ dựa vào email hoặc tên hiển thị.
5. Kiểm tra trạng thái tài khoản, tenant, chính sách truy cập và mức xác thực cần thiết.
6. Tạo session ID mới cho RP; không dùng cookie OP làm cookie ứng dụng.
7. Khi gọi API, dùng access token đúng audience/resource và để Resource Server xác minh scope/permission.

SSO chỉ giúp giảm số lần người dùng phải xác thực tương tác. Nó không làm cho RP tin cậy token của ứng dụng khác, không tự cấp quyền nghiệp vụ và không bỏ qua chính sách MFA, consent hoặc xác thực tăng cường.

## 11. Các tham số OIDC ảnh hưởng trải nghiệm SSO

| Tham số | Tác động | Lưu ý |
|---|---|---|
| `prompt=none` | Yêu cầu không hiển thị UI; có thể thành công nếu phiên/consent đủ điều kiện. | Nếu cần tương tác, xử lý lỗi như `login_required`; tránh lặp vô hạn. |
| `prompt=login` | Yêu cầu OP thực hiện xác thực tương tác theo chính sách. | Dùng khi cần xác thực lại; không giả định chỉ nhập mật khẩu, vì OP có thể dùng MFA/passkey. |
| `prompt=consent` | Yêu cầu hiển thị consent theo OIDC/provider. | Có thể làm gián đoạn SSO; chỉ dùng khi thực sự cần. |
| `max_age` | Yêu cầu lần xác thực của người dùng không cũ hơn khoảng thời gian chỉ định. | OP có thể yêu cầu xác thực lại và trả `auth_time`. |
| `login_hint` | Gợi ý tài khoản người dùng cho OP. | Chỉ là hint, không phải bằng chứng danh tính hoặc quyền. |
| `id_token_hint` | Gửi ID token đã có để hỗ trợ OP nhận diện phiên/ngữ cảnh logout hoặc request theo đặc tả. | Phải bảo vệ token và chỉ dùng theo quy tắc của endpoint. |

Các tham số này không thay thế `state`, PKCE hoặc xác minh ID token. OP vẫn áp dụng chính sách riêng và có thể yêu cầu tương tác dù RP mong muốn SSO im lặng.

## 12. Kiến trúc đề xuất cho SSO bền vững

Đối với ứng dụng web:

- Dùng một OP đáng tin cậy với issuer, client registration và redirect URI riêng cho từng RP.
- Dùng Authorization Code Flow + PKCE; ưu tiên top-level redirect khi cần đăng nhập hoặc tái xác thực.
- Duy trì phiên RP riêng, với cookie `Secure`, `HttpOnly`, `SameSite` phù hợp và timeout rõ ràng.
- Không dựa vào iframe ẩn hoặc third-party cookie để đảm bảo SSO.
- Dùng `prompt=none` như một tối ưu tùy chọn, luôn có fallback tương tác.
- Dùng Back-Channel Logout nếu cần phối hợp kết thúc phiên và provider hỗ trợ.
- Bảo vệ refresh token, áp dụng rotation hoặc sender constraint theo khả năng, và không đồng nhất token lifetime với RP session lifetime.
- Theo dõi lỗi `login_required`, `interaction_required`, callback, logout và sự khác biệt theo browser mà không ghi token hoặc cookie vào log.

Đối với ứng dụng native:

- Dùng system browser và PKCE.
- Dùng callback URI đã đăng ký theo RFC 8252.
- Chấp nhận rằng SSO phụ thuộc browser profile hoặc authentication session của hệ điều hành.
- Không dùng embedded WebView để chia sẻ hoặc trích xuất cookie OP.

Đối với dịch vụ máy-với-máy, không có SSO trình duyệt. Dùng Client Credentials hoặc workload identity và quản lý token service theo danh tính workload.

## 13. Ma trận kiểm thử theo trình duyệt

| Kịch bản | Kết quả cần kiểm tra |
|---|---|
| Cùng browser profile, RP A đã đăng nhập, mở RP B | Top-level authorization đến OP có thể dùng lại phiên OP mà không hỏi lại credential nếu chính sách cho phép. |
| Third-party cookies bị chặn | Silent iframe có thể thất bại; top-level redirect vẫn có fallback hoạt động. |
| Storage partitioning bật | Không giả định iframe OP chia sẻ trạng thái giữa các RP. |
| Browser private/incognito | Không giả định có phiên OP cũ; người dùng có thể phải đăng nhập lại. |
| Browser profile khác | Phiên OP không được chia sẻ; xác thực lại là hành vi bình thường. |
| Cookie OP hết hạn hoặc bị xóa | OP yêu cầu đăng nhập tương tác. |
| Authorization request có `prompt=none` nhưng không có phiên | RP nhận lỗi phù hợp, chuyển sang luồng tương tác và không lặp vô hạn. |
| RP session hết hạn nhưng OP session còn | RP khởi tạo OIDC request mới và có thể SSO. |
| OP logout trong khi RP còn phiên | Kiểm tra Back-Channel/Front-Channel Logout hoặc timeout; không mặc định RP tự biết ngay. |
| Front-channel logout trong browser chặn third-party cookie | Kiểm tra giới hạn iframe và bảo đảm có cơ chế xử lý phiên thay thế. |
| Mobile app dùng system browser | Kiểm tra khả năng dùng lại authentication session và callback đúng ứng dụng. |
| Mobile app dùng embedded WebView | Không dựa vào hành vi này cho SSO; kiểm tra ứng dụng dùng external user-agent theo thiết kế. |

Kiểm thử cần bao gồm các trình duyệt và chế độ riêng tư thực sự được sản phẩm hỗ trợ. Không nên chỉ kiểm tra một phiên bản browser trên máy phát triển rồi giả định mọi môi trường có cùng hành vi cookie.

## 14. Lỗi thiết kế thường gặp

- **Cho rằng một cookie OP tạo ra một phiên chung cho mọi ứng dụng:** mỗi RP vẫn có phiên riêng và phải tự xác minh OIDC.
- **Dựa vào third-party cookie trong iframe ẩn:** browser có thể chặn hoặc phân vùng cookie, làm silent SSO và session check thất bại.
- **Coi `prompt=none` là bảo đảm đăng nhập im lặng:** OP có thể trả `login_required` hoặc `interaction_required`.
- **Lặp iframe khi nhận `login_required`:** tạo vòng lặp và tải không cần thiết; cần chuyển sang tương tác top-level.
- **Dùng ID token của RP A để đăng nhập RP B:** ID token có audience dành cho client cụ thể; RP B phải thực hiện giao dịch của mình.
- **Dùng chung cookie session giữa các subdomain/ứng dụng:** làm tăng phạm vi ảnh hưởng khi một ứng dụng bị xâm nhập; chỉ chia sẻ khi có thiết kế và ranh giới tin cậy rõ ràng.
- **Cho rằng OP logout tự động hủy mọi RP session:** cần cơ chế logout phối hợp và xử lý tại từng RP.
- **Dùng embedded WebView để kế thừa cookie:** WebView có thể tách biệt cookie và tạo rủi ro bảo mật; native app nên dùng system browser.
- **Dùng CHIPS để khôi phục SSO xuyên RP:** cookie phân vùng được tách theo top-level site, không phải cookie SSO toàn cục.
- **Tin rằng SSO đồng nghĩa được phép truy cập:** RP vẫn kiểm tra tài khoản, tenant, quyền nghiệp vụ và access token cho API.

## 15. Ghi nhớ

SSO OIDC thường dựa trên phiên đăng nhập mà OpenID Provider duy trì trong trình duyệt. Khi RP thứ hai chuyển trình duyệt đến OP ở top-level, OP có thể dùng lại phiên đó và cấp authorization response mới; mỗi RP vẫn xác minh ID token và tạo phiên riêng. Third-party cookie blocking và storage partitioning chủ yếu ảnh hưởng các cơ chế silent SSO, iframe session check và một số triển khai front-channel logout. Không dựa vào iframe ẩn hoặc cookie bên thứ ba như điều kiện bắt buộc; dùng Authorization Code + PKCE qua top-level navigation và có fallback tương tác khi `prompt=none` trả `login_required` hoặc `interaction_required`. Phiên OP, phiên RP, ID token, access token và refresh token có mục đích và vòng đời riêng. Native app nên dùng system browser theo RFC 8252; dịch vụ máy-với-máy dùng cơ chế xác thực workload thay vì SSO trình duyệt.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — Authentication Request, `prompt`, `max_age` và ID Token.
- OpenID Connect Session Management 1.0 — `check_session_iframe` và quản lý trạng thái phiên.
- OpenID Connect Front-Channel Logout 1.0 — phối hợp logout qua trình duyệt.
- OpenID Connect Back-Channel Logout 1.0 — phối hợp logout server-to-server.
- OpenID Connect RP-Initiated Logout 1.0 — yêu cầu đăng xuất tại OpenID Provider.
- RFC 8252 — *OAuth 2.0 for Native Apps*, sử dụng external user-agent.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- W3C — *Storage Access API* và các tài liệu trình duyệt liên quan đến quyền truy cập storage bên thứ ba.
