# OAuth 2.0, OIDC, JWT và SAML trong cùng bức tranh

Khi một ứng dụng yêu cầu người dùng đăng nhập, xin quyền đọc dữ liệu từ một dịch vụ khác hoặc cho phép nhân viên dùng tài khoản công ty để truy cập nhiều hệ thống, các thuật ngữ OAuth 2.0, OpenID Connect (OIDC), JWT và SAML thường xuất hiện cùng nhau. Chúng có liên quan, nhưng giải quyết những bài toán khác nhau. Hiểu đúng ranh giới giữa chúng giúp thiết kế luồng đăng nhập và cấp quyền an toàn, tránh dùng nhầm token hoặc coi một cơ chế ủy quyền là bằng chứng xác thực danh tính.

Trong phạm vi quản lý danh tính và truy cập, OAuth 2.0 là nền tảng ủy quyền cho phép một ứng dụng nhận quyền truy cập tài nguyên; OIDC bổ sung lớp xác thực danh tính trên OAuth 2.0; JWT là một định dạng biểu diễn thông tin có thể được ký hoặc mã hóa; còn SAML 2.0 là một chuẩn liên kết danh tính thường dùng cho đăng nhập một lần (Single Sign-On, SSO) giữa các tổ chức. Một hệ thống có thể dùng OIDC để đăng nhập, OAuth 2.0 để gọi API, JWT làm định dạng cho một số token và SAML để liên kết với hệ thống doanh nghiệp khác.

## 1. Bốn khái niệm, bốn vai trò

| Thành phần | Câu hỏi chính | Vai trò |
|---|---|---|
| OAuth 2.0 | Ứng dụng được phép làm gì với tài nguyên nào? | Khung ủy quyền, cấp quyền truy cập có giới hạn cho client. |
| OpenID Connect (OIDC) | Người dùng đang đăng nhập là ai? | Lớp xác thực danh tính xây dựng trên OAuth 2.0, cung cấp ID token và thông tin người dùng. |
| JSON Web Token (JWT) | Thông tin được đóng gói và kiểm tra tính toàn vẹn theo định dạng nào? | Một định dạng token/claim; không phải giao thức đăng nhập hay cơ chế cấp quyền độc lập. |
| SAML 2.0 | Một tổ chức có thể gửi bằng chứng xác thực cho ứng dụng ở tổ chức khác như thế nào? | Chuẩn trao đổi assertion dựa trên XML, phổ biến trong liên kết danh tính và SSO doanh nghiệp. |

Điểm phân biệt quan trọng nhất là **ủy quyền** và **xác thực**. Xác thực (authentication) trả lời “ai đang truy cập?”. Ủy quyền (authorization) trả lời “chủ thể đó được phép thực hiện hành động nào trên tài nguyên nào?”. Người dùng có thể đã được xác thực thành công nhưng vẫn không có quyền gọi một API cụ thể. Ngược lại, một dịch vụ có thể nhận quyền truy cập API bằng thông tin xác thực của chính dịch vụ mà không có người dùng cuối đăng nhập.

OAuth 2.0 tự nó không định nghĩa cách client chứng minh danh tính người dùng. Nếu ứng dụng chỉ nhận được một access token OAuth 2.0, ứng dụng không nên suy luận rằng token đó là bằng chứng đăng nhập người dùng. Khi cần đăng nhập theo chuẩn, hãy dùng OIDC và kiểm tra ID token theo quy tắc OIDC.

JWT cũng không đồng nghĩa với access token. OAuth 2.0 không bắt buộc access token phải có định dạng JWT: máy chủ có thể phát hành token dạng chuỗi ngẫu nhiên (opaque token) và giữ thông tin tương ứng ở phía máy chủ. Một access token có thể là JWT, nhưng JWT còn có thể được dùng cho nhiều mục đích khác. ID token của OIDC là JWT theo chuẩn OIDC; access token thì không nhất thiết.

## 2. Các vai trò tham gia

Trong một triển khai OAuth 2.0/OIDC điển hình, các thành phần có trách nhiệm như sau:

- **Resource Owner (chủ tài nguyên):** thường là người dùng có dữ liệu hoặc quyền cần được bảo vệ.
- **Client:** ứng dụng muốn thay mặt người dùng truy cập tài nguyên, chẳng hạn ứng dụng web hoặc ứng dụng di động.
- **Authorization Server (máy chủ ủy quyền):** xác thực người dùng khi cần, xử lý consent và chính sách, rồi phát hành token cho client.
- **Resource Server (máy chủ tài nguyên):** API nhận access token và quyết định có cho phép yêu cầu hay không.
- **End User:** người đang sử dụng ứng dụng; trong OIDC, danh tính người này được xác nhận qua ID token và các endpoint thông tin người dùng.

Trong OIDC, Authorization Server thường đồng thời đảm nhiệm vai trò **OpenID Provider (OP)**. Ứng dụng OIDC là **Relying Party (RP)**: nó tin cậy OP theo cấu hình và kiểm tra kết quả xác thực trước khi tạo phiên đăng nhập của riêng mình.

Trong SAML, **Identity Provider (IdP)** xác thực người dùng và phát hành SAML assertion; **Service Provider (SP)** nhận assertion, xác minh nó rồi tạo phiên cho người dùng. Các tên vai trò này tương tự về mục đích liên kết danh tính, nhưng thông điệp và quy tắc giao thức của SAML khác OIDC.

## 3. OAuth 2.0 và luồng Authorization Code

OAuth 2.0 cung cấp các luồng (grant) để client nhận quyền truy cập. Với ứng dụng có người dùng tương tác qua trình duyệt, lựa chọn phổ biến hiện nay là **Authorization Code Flow**. Khi dùng cho đăng nhập OIDC, client thêm scope `openid` và xử lý ID token theo chuẩn OIDC.

Luồng cơ bản diễn ra như sau:

1. Client tạo yêu cầu ủy quyền và chuyển trình duyệt đến authorization endpoint. Yêu cầu thường chứa `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state` và các tham số PKCE. Với OIDC, yêu cầu có thêm `openid` trong scope và thường có `nonce`.
2. Authorization Server xác thực người dùng theo chính sách của mình. Người dùng có thể được yêu cầu đăng nhập, xác thực đa yếu tố hoặc chọn tài khoản.
3. Authorization Server hiển thị consent nếu cần, đánh giá quyền mà client yêu cầu và chính sách đã được cấp trước đó.
4. Nếu yêu cầu hợp lệ, máy chủ chuyển trình duyệt về `redirect_uri` đã đăng ký kèm authorization code và giá trị `state` tương ứng.
5. Client kiểm tra `state`, sau đó gửi authorization code cùng `code_verifier` đến token endpoint. Client bí mật (confidential client) còn xác thực với máy chủ theo phương thức đã đăng ký.
6. Authorization Server kiểm tra code, client, redirect URI và PKCE. Nếu hợp lệ, máy chủ trả access token; có thể trả refresh token và, khi là OIDC, ID token.
7. Client dùng access token để gọi resource server. Resource server kiểm tra token và quyền trước khi trả dữ liệu.

Authorization code có thời hạn ngắn, chỉ dùng một lần và được đổi ở token endpoint. Cách này giúp token không phải đi qua URL chuyển hướng của trình duyệt. Không ghi code, access token, refresh token hoặc ID token vào log, URL hay hệ thống theo dõi lỗi.

### PKCE bảo vệ authorization code như thế nào?

PKCE (Proof Key for Code Exchange, phát âm “pixy”) bổ sung bằng chứng để client chứng minh rằng bên đổi authorization code chính là bên đã khởi tạo yêu cầu. Cơ chế này đặc biệt quan trọng với public client như ứng dụng di động và ứng dụng chạy trong trình duyệt, nơi không thể giữ an toàn một `client_secret` cố định.

Trước khi chuyển trình duyệt, client tạo một giá trị ngẫu nhiên khó đoán gọi là `code_verifier`, rồi tính `code_challenge` từ giá trị đó. Với phương thức khuyến nghị `S256`, challenge là phép băm SHA-256 của verifier, được mã hóa Base64 URL-safe không padding. Client gửi challenge và `code_challenge_method=S256` trong yêu cầu ủy quyền, nhưng giữ verifier ở phía client. Khi đổi code, client gửi verifier. Authorization Server tính lại challenge và chỉ cấp token nếu hai giá trị khớp.

Nếu kẻ tấn công chặn được authorization code nhưng không có verifier, họ không thể đổi code thành token. PKCE không thay thế TLS, kiểm tra `state`, xác thực client hoặc kiểm soát redirect URI; nó bổ sung một lớp bảo vệ cho việc đổi code.

### Những luồng khác và trường hợp sử dụng

- **Client Credentials:** dịch vụ dùng danh tính của chính client để lấy token gọi API. Luồng này phù hợp cho giao tiếp máy-với-máy, không đại diện cho phiên đăng nhập của người dùng cuối và không tạo ra một đăng nhập OIDC cho người dùng.
- **Device Authorization:** thiết bị có bàn phím hoặc trình duyệt hạn chế hiển thị mã để người dùng hoàn tất xác thực trên một thiết bị khác. Máy chủ liên kết việc chấp thuận với yêu cầu của thiết bị.
- **Implicit Flow:** không còn là lựa chọn phù hợp cho ứng dụng mới; Authorization Code với PKCE cung cấp mô hình an toàn hơn.
- **Resource Owner Password Credentials:** không nên dùng cho ứng dụng mới vì buộc client thu thập mật khẩu người dùng và làm suy yếu lợi ích của ủy quyền liên kết.

Với ứng dụng web có backend, backend thường giữ token ở phía máy chủ và tạo phiên ứng dụng cho trình duyệt. Với ứng dụng di động, nên dùng trình duyệt hệ thống để thực hiện đăng nhập và dùng Authorization Code với PKCE. Với SPA chạy hoàn toàn trong trình duyệt, cần cân nhắc kỹ nguy cơ XSS và cách lưu token; mô hình Backend for Frontend (BFF) có thể giữ token ở backend và chỉ cấp cookie phiên cho trình duyệt.

## 4. Scope, consent và giới hạn quyền

`scope` mô tả nhóm quyền client đang yêu cầu. Ví dụ, một ứng dụng có thể xin quyền đọc hồ sơ và xem lịch thay vì yêu cầu toàn quyền trên tài khoản. Tên scope và ý nghĩa cụ thể do Authorization Server hoặc hệ thống API quy định; không có một danh sách scope chung áp dụng cho mọi nhà cung cấp.

Client nên yêu cầu đúng quyền tối thiểu cần thiết cho tác vụ hiện tại. Authorization Server có thể giới hạn scope được cấp so với scope được yêu cầu, dựa trên consent, chính sách tổ chức, loại client, người dùng và tài nguyên. Vì vậy, client cần đọc quyền thực tế được cấp và xử lý trường hợp chỉ nhận một phần quyền.

**Consent** là sự chấp thuận của người dùng đối với việc client truy cập một số dữ liệu hoặc thực hiện một số hành động. Consent không tự động biến yêu cầu thành quyền hợp lệ trong mọi tình huống: máy chủ vẫn phải áp dụng chính sách, kiểm tra trạng thái tài khoản và giới hạn quyền. Người dùng hoặc quản trị viên có thể thu hồi consent; khi đó client cần xử lý việc không thể tiếp tục sử dụng quyền đã cấp.

Scope không thay thế kiểm tra quyền ở resource server. API vẫn cần kiểm tra token có dành cho API đó hay không, token còn hiệu lực không, và scope/role/permission có cho phép thao tác cụ thể không. Không nên chỉ dựa vào việc client đã hiển thị một nút hoặc ẩn một màn hình để bảo vệ dữ liệu.

## 5. Access token, ID token, refresh token và JWT

Ba loại token thường gặp có mục đích khác nhau:

| Token | Đối tượng sử dụng chính | Mục đích | Quy tắc quan trọng |
|---|---|---|---|
| Access token | Resource Server | Cho phép truy cập API trong phạm vi và thời hạn được cấp. | Gửi đến API đích; resource server phải xác minh token và quyền. |
| ID token | OIDC Client/Relying Party | Mang thông tin xác thực về người dùng và phiên xác thực. | Client xác minh theo OIDC; không dùng ID token thay access token để gọi API. |
| Refresh token | Client gửi đến Authorization Server | Xin access token mới khi access token hết hạn hoặc cần làm mới. | Giữ bí mật, chỉ gửi đến token endpoint, bảo vệ và thu hồi khi cần. |

### JWT gồm những gì?

JWT thường có ba phần được nối bằng dấu chấm: header, payload và signature. Header mô tả loại token và thuật toán; payload chứa các claim; signature cho phép bên nhận kiểm tra tính toàn vẹn và nguồn phát hành theo khóa tin cậy. Các phần JSON thường được mã hóa Base64URL, đây chỉ là cách biểu diễn chứ không phải mã hóa bí mật. Người có token thường có thể đọc payload.

Một số claim thường gặp:

- `iss` (issuer): bên phát hành token.
- `sub` (subject): chủ thể mà token nói đến; trong OIDC đây là định danh người dùng trong phạm vi issuer.
- `aud` (audience): đối tượng nhận token.
- `exp` (expiration time): thời điểm token hết hạn.
- `iat` (issued at): thời điểm token được phát hành.
- `nbf` (not before): thời điểm trước đó token chưa được chấp nhận.
- `scope` hoặc claim quyền tương đương: phạm vi truy cập được cấp, tùy hệ thống.

JWT có thể được ký (JWS) hoặc mã hóa (JWE). Một JWT chỉ được ký không che giấu nội dung payload. Vì thế, không đặt mật khẩu, bí mật, dữ liệu cá nhân nhạy cảm hoặc thông tin không cần thiết vào claim với giả định rằng người dùng không thể đọc chúng.

### Xác minh ID token OIDC

Client phải xác minh ID token trước khi coi người dùng đã đăng nhập. Việc giải mã Base64URL để đọc payload không phải là xác minh. Một quy trình kiểm tra thường bao gồm:

1. Lấy cấu hình OIDC đáng tin cậy từ issuer đã cấu hình, dùng metadata discovery và JWKS URI để tìm khóa công khai.
2. Kiểm tra chữ ký bằng khóa phù hợp; chỉ chấp nhận thuật toán đã cho phép theo cấu hình, từ chối thuật toán không mong đợi hoặc cấu hình yếu.
3. So khớp `iss` chính xác với issuer đã tin cậy và bảo đảm `aud` chứa client ID của ứng dụng. Khi có nhiều audience, kiểm tra thêm `azp` theo quy tắc OIDC.
4. Kiểm tra `exp`, `iat` và các điều kiện thời gian liên quan, có tính đến sai lệch đồng hồ nhỏ trong giới hạn hợp lý.
5. Nếu yêu cầu đăng nhập đã gửi `nonce`, so khớp nonce trong ID token với giá trị đã lưu cho đúng giao dịch để chống phát lại hoặc tráo phản hồi.
6. Chỉ sau khi các kiểm tra thành công mới dùng `sub` kết hợp với `iss` làm định danh ổn định trong ngữ cảnh issuer. Không dùng email hoặc tên hiển thị làm khóa định danh duy nhất nếu nhà cung cấp không bảo đảm tính ổn định và duy nhất của chúng.

`state` và `nonce` phục vụ hai mục đích khác nhau. `state` liên kết phản hồi ủy quyền với yêu cầu đã khởi tạo ở client và giúp chống CSRF trong luồng chuyển hướng. `nonce` liên kết ID token với yêu cầu xác thực OIDC cụ thể và giúp chống phát lại token. Cả hai cần được tạo ngẫu nhiên, khó đoán, gắn với phiên/giao dịch và kiểm tra đúng một lần.

### Xác minh access token tại API

Resource server cần xác minh access token theo hợp đồng của issuer và API. Nếu token là JWT, các kiểm tra thường gồm chữ ký, issuer, audience, thời hạn và các claim quyền cần thiết. API phải từ chối token có audience dành cho client hoặc API khác. Nếu token là opaque, resource server có thể dùng introspection endpoint hoặc cơ chế xác minh phía máy chủ do nhà cung cấp quy định.

Không phải mọi JWT đều là access token hợp lệ. API cần biết loại token được chấp nhận và kiểm tra đúng audience, issuer, mục đích cùng quyền. Chỉ kiểm tra chữ ký hoặc chỉ đọc claim `sub` là chưa đủ. Không chấp nhận thuật toán tùy ý lấy từ header token; chính sách thuật toán và khóa phải đến từ cấu hình tin cậy.

## 6. Phiên đăng nhập, làm mới và thu hồi

Token và phiên ứng dụng là hai vòng đời có liên quan nhưng không đồng nhất. Sau khi xác minh ID token, ứng dụng thường tạo phiên đăng nhập riêng. Phiên này có thể được biểu diễn bằng cookie phiên có entropy cao và được lưu phía máy chủ. Cookie trình duyệt nên dùng `Secure`, `HttpOnly` và chính sách `SameSite` phù hợp; ứng dụng cần bảo vệ các thao tác thay đổi trạng thái trước CSRF, xoay session ID sau đăng nhập hoặc nâng quyền và hết hạn phiên theo chính sách.

Access token thường có thời hạn ngắn để giảm tác động nếu bị lộ. Khi cần tiếp tục truy cập, client có thể dùng refresh token tại token endpoint. Với public client, nên dùng refresh token rotation hoặc biện pháp phát hiện tái sử dụng theo khả năng của Authorization Server. Nếu một refresh token cũ đã bị dùng lại sau khi được xoay, máy chủ có thể coi đó là dấu hiệu token bị sao chép và thu hồi cả nhóm token liên quan.

Refresh token có giá trị cao vì có thể tạo ra access token mới. Chỉ lưu nó ở nơi phù hợp với loại ứng dụng: backend nên giữ ở phía máy chủ; ứng dụng di động nên dùng kho lưu trữ an toàn của hệ điều hành; ứng dụng trình duyệt cần cân nhắc mô hình BFF hoặc biện pháp giảm thiểu rủi ro XSS. Không đưa refresh token vào URL, log, phân tích sự kiện hoặc mã phía client có thể bị đọc bởi bên thứ ba.

**Thu hồi token** và **đăng xuất** không phải một hành động duy nhất. Client có thể gọi revocation endpoint để yêu cầu Authorization Server vô hiệu hóa refresh token hoặc access token theo chính sách. Với JWT tự chứa, resource server có thể tiếp tục chấp nhận token đã phát hành cho đến khi hết hạn nếu không có danh sách thu hồi, introspection hoặc cơ chế kiểm tra trạng thái khác. Vì vậy, thời hạn token ngắn, kiểm soát phiên và chiến lược thu hồi cần được thiết kế cùng nhau.

Khi người dùng đăng xuất, ứng dụng tối thiểu phải hủy phiên cục bộ và cookie phiên. Nếu sản phẩm yêu cầu đăng xuất khỏi nhà cung cấp danh tính hoặc nhiều ứng dụng, cần triển khai cơ chế logout liên quan của OIDC/SAML và hiểu rõ phạm vi của nó. Hủy phiên tại một ứng dụng không mặc nhiên kết thúc phiên SSO ở IdP; thu hồi token cũng không tự động xóa mọi cookie phiên đang tồn tại.

## 7. SAML 2.0 trong bức tranh liên kết danh tính

SAML 2.0 (Security Assertion Markup Language) là chuẩn dựa trên XML để trao đổi thông tin xác thực và thuộc tính giữa các miền bảo mật. Trong mô hình SSO phổ biến, SP gửi AuthnRequest đến IdP; người dùng xác thực tại IdP; IdP trả SAML Response, thường qua trình duyệt bằng HTTP POST binding, đến Assertion Consumer Service (ACS) của SP. SP xác minh phản hồi và assertion rồi tạo phiên ứng dụng.

SAML assertion có thể chứa Subject, điều kiện hiệu lực, thông tin xác thực (AuthnStatement) và thuộc tính người dùng (AttributeStatement). Assertion thường được ký để SP kiểm tra tính toàn vẹn và nguồn phát hành. SP phải xác minh tối thiểu các yếu tố phù hợp với luồng: chữ ký và chứng thư tin cậy, issuer, audience, recipient, `InResponseTo` khi có yêu cầu tương ứng, điều kiện thời gian, trạng thái giao dịch và chống phát lại. Việc xử lý XML cũng phải an toàn, tránh lỗ hổng phân tích XML và các kiểu tấn công XML Signature Wrapping.

IdP và SP thường trao đổi metadata để mô tả entity ID, endpoint, binding và khóa/chứng thư. Chứng thư ký có vòng đời và cần được luân chuyển có kế hoạch; hệ thống phải hỗ trợ thời gian chuyển tiếp khi thay khóa. Việc chỉ kiểm tra rằng XML có chữ ký là chưa đủ: chữ ký phải bao phủ đúng assertion mà SP sử dụng và SP phải kiểm tra các điều kiện ngữ cảnh.

SAML và OIDC cùng giải quyết nhu cầu liên kết danh tính/SSO, nhưng khác định dạng và mô hình thông điệp. SAML thường gặp trong hệ thống doanh nghiệp đã triển khai lâu năm, tích hợp cổng nhân sự hoặc nhiều ứng dụng nội bộ. OIDC thường thuận tiện cho ứng dụng web và di động hiện đại, API và hệ sinh thái phát triển dựa trên JSON/HTTP. Có thể cần hỗ trợ cả hai khi tổ chức tích hợp với nhiều đối tác hoặc hệ thống hiện hữu.

| Tiêu chí | OIDC | SAML 2.0 |
|---|---|---|
| Mục đích | Xác thực danh tính trên nền OAuth 2.0; thường dùng cho đăng nhập ứng dụng. | Liên kết danh tính và SSO giữa IdP và SP. |
| Dữ liệu chính | ID token dạng JWT; có thể lấy thêm claim từ UserInfo endpoint. | XML Response và Assertion. |
| Trao đổi phổ biến | Redirect trình duyệt và trao đổi code tại token endpoint. | AuthnRequest và SAML Response qua các binding như HTTP Redirect/POST. |
| Hệ sinh thái | Ứng dụng web, mobile và dịch vụ hiện đại. | SSO doanh nghiệp và tích hợp hệ thống tổ chức. |
| Điểm cần xác minh | Chữ ký, issuer, audience, thời hạn, nonce và trạng thái giao dịch. | Chữ ký, issuer, audience, recipient, điều kiện thời gian, request correlation và chống phát lại. |

Không chuyển đổi hoặc sử dụng SAML assertion như thể đó là JWT/access token. Nếu một hệ thống cần kết nối SAML với API OAuth, hãy dùng một thành phần liên kết danh tính đáng tin cậy để xác minh assertion, ánh xạ danh tính/quyền theo chính sách và phát hành token phù hợp cho API.

## 8. Các rủi ro thường gặp và cách phòng vệ

| Rủi ro | Hậu quả | Biện pháp chính |
|---|---|---|
| Redirect URI quá rộng hoặc có open redirect | Authorization code hoặc phản hồi bị chuyển đến nơi không tin cậy. | Đăng ký và so khớp redirect URI chính xác; không cho phép chuyển tiếp tùy ý qua URL do người dùng kiểm soát. |
| Thiếu `state` hoặc không kiểm tra giá trị | Kẻ tấn công có thể gắn phản hồi vào phiên/giao dịch của người khác. | Tạo state ngẫu nhiên, ràng buộc với phiên và xác minh khi callback. |
| Thiếu PKCE hoặc dùng verifier yếu | Authorization code bị chặn có thể bị đổi lấy token. | Dùng Authorization Code với PKCE, phương thức S256 và verifier ngẫu nhiên đủ mạnh. |
| Không xác minh `nonce` trong OIDC | ID token có thể bị phát lại hoặc gắn với yêu cầu khác. | Gửi nonce khi phù hợp và kiểm tra chính xác trong ID token. |
| Dùng ID token để gọi API | API nhận nhầm token dành cho client đăng nhập. | Chỉ gửi access token đến resource server và kiểm tra audience. |
| Kiểm tra JWT không đầy đủ | Token giả, hết hạn hoặc phát hành cho dịch vụ khác có thể được chấp nhận. | Xác minh chữ ký, issuer, audience, thời hạn, loại token và quyền theo cấu hình tin cậy. |
| Lộ token qua log, URL, trình duyệt hoặc mã phân tích | Kẻ khác có thể sử dụng token như bearer credential. | Chỉ truyền qua TLS, tránh URL, che dữ liệu log, giới hạn quyền và thời hạn, bảo vệ nơi lưu trữ. |
| XSS hoặc CSRF chiếm phiên | Kẻ tấn công thao tác dưới phiên người dùng hoặc lấy token. | Phòng vệ XSS, cookie an toàn, CSRF protection, CSP phù hợp và cân nhắc BFF. |
| Refresh token bị sao chép hoặc tái sử dụng | Kẻ tấn công duy trì quyền truy cập sau khi access token hết hạn. | Rotation, phát hiện reuse, lưu trữ an toàn và thu hồi khi có dấu hiệu xâm phạm. |
| Không quản lý khóa/chứng thư | Khóa cũ hoặc khóa bị lộ tiếp tục được tin cậy. | Luân chuyển khóa, dùng JWKS/metadata tin cậy, có kế hoạch chuyển tiếp và giám sát lỗi xác minh. |
| SAML assertion bị phát lại hoặc kiểm tra sai ngữ cảnh | Phiên có thể được tạo từ assertion không dành cho SP hoặc giao dịch hiện tại. | Kiểm tra thời gian, audience, recipient, InResponseTo, chữ ký đúng assertion và chống replay. |

Một access token dạng bearer có thể được bất kỳ bên nào nắm giữ sử dụng trong giới hạn quyền và thời hạn của nó. Vì vậy, bảo vệ token là bảo vệ quyền truy cập thực tế. Với hệ thống có yêu cầu bảo đảm cao, có thể xem xét token gắn với người gửi (sender-constrained) như mTLS hoặc DPoP nếu cả client, Authorization Server và API hỗ trợ; các cơ chế này cần được triển khai đồng bộ và không thay thế kiểm tra token cơ bản.

## 9. Chọn cơ chế phù hợp cho từng ứng dụng

- **Đăng nhập người dùng vào ứng dụng web hoặc mobile:** dùng OIDC Authorization Code Flow với PKCE. Client xác minh ID token, sau đó tạo phiên ứng dụng theo kiến trúc của mình.
- **Ứng dụng cần gọi API thay mặt người dùng:** dùng OAuth 2.0 để xin access token với scope tối thiểu; API kiểm tra audience và quyền. Nếu đồng thời cần đăng nhập, kết hợp OIDC.
- **Dịch vụ gọi dịch vụ:** dùng Client Credentials hoặc cơ chế workload identity phù hợp; giới hạn scope/audience theo từng dịch vụ và quản lý bí mật hoặc khóa của workload.
- **Thiết bị hạn chế khả năng nhập liệu:** cân nhắc Device Authorization Flow và hiển thị rõ mã xác thực cùng thiết bị mà người dùng đang phê duyệt.
- **Tích hợp SSO với hệ thống doanh nghiệp hỗ trợ SAML:** dùng SAML 2.0 qua IdP/SP, xác minh đầy đủ assertion và ánh xạ thuộc tính sang mô hình danh tính nội bộ.
- **API cần token tự chứa:** có thể chọn JWT nếu lợi ích của xác minh cục bộ và claim có cấu trúc phù hợp với yêu cầu vận hành. Nếu cần thu hồi tức thời hoặc thay đổi quyền thường xuyên, cân nhắc opaque token/introspection hoặc thiết kế kiểm tra trạng thái bổ sung.

Không nên chọn JWT chỉ vì nó phổ biến. JWT giúp resource server xác minh token mà không cần tra cứu trạng thái ở mỗi yêu cầu, nhưng đổi lại việc thu hồi sớm, cập nhật quyền và quản lý khóa phức tạp hơn. Opaque token có thể giúp máy chủ kiểm soát trạng thái tập trung hơn, nhưng thường cần gọi introspection hoặc tra cứu nội bộ. Quyết định phụ thuộc vào yêu cầu độ trễ, khả năng sẵn sàng, quy mô, thu hồi và mô hình tin cậy.

## 10. Ví dụ ghép các thành phần trong một lần đăng nhập

Giả sử một nhân viên mở ứng dụng quản lý công việc. Ứng dụng chuyển người dùng đến OpenID Provider bằng Authorization Code Flow với PKCE. Người dùng xác thực và chấp thuận quyền cần thiết. Ứng dụng nhận code, đổi code cùng verifier và nhận ID token, access token, có thể cả refresh token.

Ứng dụng xác minh ID token để xác nhận danh tính và tạo phiên đăng nhập cục bộ. Khi người dùng mở danh sách công việc, ứng dụng gửi access token đến API. API kiểm tra token được phát hành bởi issuer tin cậy, dành cho đúng API, còn hiệu lực và chứa quyền đọc danh sách công việc. Nếu access token là JWT, API kiểm tra chữ ký và claim theo chính sách; nếu là opaque token, API dùng cơ chế introspection hoặc xác minh trạng thái tương ứng.

Khi access token hết hạn, ứng dụng có thể gửi refresh token đến token endpoint để lấy token mới nếu phiên và quyền vẫn hợp lệ. Khi nhân viên đăng xuất, ứng dụng hủy phiên cục bộ và xử lý thu hồi/logout theo yêu cầu của hệ thống. Nếu doanh nghiệp dùng SAML để SSO với một ứng dụng cũ, IdP có thể xác thực nhân viên qua SAML cho ứng dụng đó; luồng SAML này vẫn cần xác minh assertion và tạo phiên riêng tại SP.

Trong ví dụ này, OIDC xác nhận danh tính nhân viên, OAuth 2.0 giới hạn quyền gọi API, JWT có thể là định dạng của một token, còn SAML là một lựa chọn liên kết danh tính cho hệ thống khác. Mỗi thành phần có một hợp đồng xác minh và vòng đời riêng.

## 11. Những nguyên tắc cần ghi nhớ

1. Dùng OIDC khi ứng dụng cần xác thực người dùng; OAuth 2.0 khi cần ủy quyền truy cập API. Có thể dùng cả hai trong cùng ứng dụng.
2. Access token dành cho resource server; ID token dành cho client OIDC; refresh token chỉ dùng với Authorization Server để làm mới token.
3. JWT là định dạng, không phải bảo đảm rằng token hợp lệ. Phải kiểm tra chữ ký, issuer, audience, thời hạn, loại token và quyền.
4. Ưu tiên Authorization Code với PKCE cho ứng dụng có người dùng; ràng buộc callback bằng state và phản hồi xác thực bằng nonce khi dùng OIDC.
5. Yêu cầu scope tối thiểu, xử lý consent rõ ràng và để API tự kiểm tra quyền trên từng tài nguyên/hành động.
6. Thiết kế phiên, refresh, logout và thu hồi như một vòng đời thống nhất; bảo vệ token ở nơi lưu trữ, truyền tải và log.
7. Dùng SAML khi cần tương thích liên kết danh tính/SSO theo chuẩn đó; xác minh assertion theo ngữ cảnh và không coi assertion là access token.

Khi đọc tài liệu hoặc thiết kế một hệ thống, hãy luôn xác định: ai phát hành thông tin, ai là đối tượng nhận, token/assertion chứng minh điều gì, quyền nào được cấp, bên nào phải xác minh và cơ chế nào kết thúc quyền truy cập. Trả lời được các câu hỏi đó sẽ giúp phân biệt đúng OAuth 2.0, OIDC, JWT và SAML trong toàn bộ vòng đời truy cập.
