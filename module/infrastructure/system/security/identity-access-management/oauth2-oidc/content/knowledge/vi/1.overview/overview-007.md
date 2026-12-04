# Những vấn đề giao thức giải quyết và phần ứng dụng vẫn phải chịu trách nhiệm

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài học này đặt OAuth 2.0 và OpenID Connect (OIDC) vào đúng vai trò của chúng trong quản lý danh tính và quyền truy cập. OAuth 2.0 cung cấp cơ chế ủy quyền để một ứng dụng được phép truy cập tài nguyên trong phạm vi đã cấp. OIDC bổ sung lớp xác thực danh tính dựa trên OAuth 2.0. Cả hai giúp các hệ thống phối hợp với nhau qua những thông điệp và token có quy ước chung, nhưng không tự động làm cho ứng dụng trở nên an toàn.

Phạm vi ở đây là bảo mật ứng dụng và dịch vụ nói chung, áp dụng cho web, mobile và giao tiếp giữa các dịch vụ. Các khái niệm, luồng và ví dụ độc lập với ngôn ngữ lập trình hoặc framework; không đi vào kiến thức chỉ dành riêng cho Java hay Spring Security.

## 1. Bài toán trước khi có OAuth 2.0 và OIDC

Một ứng dụng thường cần biết người dùng là ai và người dùng được phép làm gì. Hai câu hỏi này có liên quan nhưng khác nhau:

- **Xác thực (authentication):** xác minh chủ thể đang đăng nhập là ai.
- **Ủy quyền (authorization):** quyết định chủ thể hoặc ứng dụng được phép thực hiện hành động nào trên tài nguyên nào.

Giả sử người dùng muốn cho một ứng dụng quản lý lịch truy cập lịch cá nhân. Nếu ứng dụng yêu cầu người dùng cung cấp mật khẩu của tài khoản lịch, ứng dụng có thể phải giữ mật khẩu, có khả năng truy cập quá nhiều dữ liệu và khó bị thu hồi quyền riêng lẻ. OAuth 2.0 giải quyết bài toán ủy quyền bằng cách để ứng dụng chuyển người dùng đến máy chủ ủy quyền. Người dùng xác thực và cấp quyền tại nơi quản lý tài khoản; ứng dụng nhận một access token giới hạn theo chính sách đã cấp.

Một bài toán khác xuất hiện khi nhiều ứng dụng cần đăng nhập bằng cùng một nhà cung cấp danh tính. Chỉ OAuth 2.0 không định nghĩa đầy đủ cách ứng dụng nhận và kiểm chứng một tuyên bố đăng nhập chuẩn hóa. OIDC bổ sung quy ước đó, bao gồm ID token và các thông tin về chủ thể đã xác thực.

Các giao thức này giúp chuẩn hóa sự phối hợp giữa nhiều bên. Chúng không thay thế việc thiết kế quyền nghiệp vụ, bảo vệ tài khoản, quản lý phiên hay vận hành an toàn.

## 2. Các bên tham gia và ranh giới tin cậy

Một triển khai OAuth 2.0 thường có những vai trò sau:

| Thành phần | Trách nhiệm |
|---|---|
| Resource owner | Chủ thể có quyền cấp quyền truy cập; thường là người dùng |
| Client | Ứng dụng yêu cầu quyền truy cập thay mặt người dùng hoặc chính ứng dụng |
| Authorization server | Xác thực người dùng khi cần, thu thập consent, cấp và quản lý token |
| Resource server | API hoặc dịch vụ bảo vệ tài nguyên; kiểm tra access token và quyết định có chấp nhận yêu cầu hay không |

Trong OIDC, authorization server đóng vai trò **OpenID Provider (OP)** khi cung cấp dịch vụ xác thực danh tính. Ứng dụng sử dụng OIDC được gọi là **Relying Party (RP)**. Resource server có thể là một thành phần riêng hoặc nằm trong cùng hệ thống với API.

Sơ đồ dưới đây thể hiện luồng ủy quyền phổ biến. Trình duyệt chuyển hướng người dùng giữa client và authorization server; access token được gửi đến API qua một kênh riêng sau khi client nhận token.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Yêu cầu truy cập chức năng
    C->>U: Chuyển hướng đến authorization endpoint
    U->>AS: Đăng nhập và xem yêu cầu quyền
    AS->>U: Hiển thị consent khi cần
    U->>AS: Chấp thuận
    AS->>C: Chuyển hướng kèm authorization code
    C->>AS: Đổi code và PKCE verifier lấy token
    AS->>C: Access token và có thể có ID/refresh token
    C->>API: Gửi access token qua HTTPS
    API->>API: Xác minh token và kiểm tra quyền
    API->>C: Trả kết quả được phép
~~~

Mỗi ranh giới là một điểm cần kiểm soát. Client không được mặc nhiên tin dữ liệu chỉ vì dữ liệu đến từ trình duyệt. API không được mặc nhiên tin một chuỗi token chỉ vì client đã nhận nó. Authorization server cũng cần xác minh client, redirect URI, yêu cầu và chính sách cấp quyền.

## 3. OAuth 2.0 giải quyết điều gì?

OAuth 2.0 là một framework ủy quyền. Nó chuẩn hóa cách client yêu cầu quyền, nhận thông tin cấp quyền và sử dụng access token để gọi resource server. Những lợi ích chính gồm:

- **Ủy quyền có giới hạn:** client chỉ nhận quyền nằm trong phạm vi được cấp, thay vì cần mật khẩu hoặc quyền truy cập toàn bộ tài khoản.
- **Tách thông tin xác thực khỏi ứng dụng:** người dùng đăng nhập tại authorization server; client không cần nhận mật khẩu của người dùng.
- **Tách vai trò:** authorization server cấp token, còn resource server chịu trách nhiệm bảo vệ API và tài nguyên.
- **Có thể thu hồi và quản lý quyền:** người dùng hoặc quản trị viên có thể thay đổi consent, thu hồi refresh token hoặc vô hiệu hóa quyền theo chính sách của nhà cung cấp.
- **Hỗ trợ nhiều kiểu client:** ứng dụng web phía máy chủ, ứng dụng chạy trong trình duyệt, ứng dụng mobile và dịch vụ máy chủ có thể dùng các grant phù hợp.

OAuth 2.0 không tự định nghĩa một giao thức đăng nhập người dùng hoàn chỉnh. Một access token cho biết client hoặc chủ thể có quyền truy cập theo những điều kiện nhất định; chỉ riêng việc nhận được access token không chứng minh rằng người dùng đã đăng nhập theo một quy trình xác thực cụ thể. Dùng OAuth thuần túy như một giao thức đăng nhập, rồi tự suy ra danh tính từ token hoặc từ một API tùy biến, dễ tạo ra các giả định không nhất quán.

## 4. OIDC bổ sung điều gì cho xác thực?

OIDC xây dựng trên OAuth 2.0 và chuẩn hóa cách client yêu cầu xác thực, nhận kết quả xác thực và đọc thông tin danh tính. Một yêu cầu OIDC sử dụng scope đặc biệt là **openid**. Kết quả xác thực thường được biểu diễn bằng **ID token**, một token có cấu trúc và các claim theo quy ước OIDC.

ID token thường chứa những claim như:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-12345",
  "aud": "calendar-client",
  "exp": 1800000000,
  "iat": 1799996400,
  "nonce": "transaction-specific-value"
}
~~~

Đây là payload minh họa, không phải token có thể sử dụng. Các claim quan trọng gồm:

- **iss** xác định nhà cung cấp phát hành token.
- **sub** là định danh ổn định của chủ thể trong phạm vi issuer đó.
- **aud** xác định client mà ID token hướng tới.
- **exp** xác định thời điểm token hết hạn.
- **iat** cho biết thời điểm token được phát hành.
- **nonce** liên kết ID token với yêu cầu đăng nhập do client khởi tạo, nếu client đã gửi nonce.

Client phải xác minh chữ ký và các claim theo OIDC trước khi coi kết quả là một lần đăng nhập hợp lệ. Khi lưu liên kết tài khoản, nên dùng cặp **(iss, sub)** làm khóa định danh liên kết. Email có thể thay đổi, được tái sử dụng hoặc chưa được xác minh; vì vậy email không nên tự động thay thế định danh chủ thể ổn định.

OIDC có thể cung cấp UserInfo endpoint để client lấy thêm claim về người dùng bằng access token. Client vẫn phải hiểu nguồn, phạm vi và độ tin cậy của từng claim. Một claim về tên hoặc email không tự động chứng minh người dùng được phép thao tác trên dữ liệu nghiệp vụ của ứng dụng.

## 5. Authorization Code và PKCE

Với ứng dụng web, mobile và các public client, luồng **Authorization Code** kết hợp **PKCE** là lựa chọn phổ biến. Client khởi tạo một giao dịch đăng nhập hoặc ủy quyền, chuyển người dùng đến authorization server, nhận authorization code qua redirect URI, rồi đổi code lấy token tại token endpoint.

PKCE (Proof Key for Code Exchange) ràng buộc authorization code với client đã khởi tạo giao dịch. Client tạo một **code_verifier** ngẫu nhiên cho từng giao dịch và gửi giá trị dẫn xuất **code_challenge** trong authorization request. Với phương thức **S256**, challenge được tính bằng cách băm SHA-256 verifier rồi mã hóa Base64URL. Khi đổi code, client gửi verifier gốc. Authorization server chỉ chấp nhận nếu verifier khớp challenge đã lưu cùng authorization code.

Các bước chính:

1. Client tạo giá trị ngẫu nhiên khó đoán cho **state**, **nonce** (khi dùng OIDC) và **code_verifier**.
2. Client tính **code_challenge** bằng phương thức S256, sau đó chuyển trình duyệt đến authorization endpoint với **response_type=code**, **client_id**, **redirect_uri**, **scope**, **state**, **code_challenge** và các tham số OIDC cần thiết.
3. Authorization server xác thực người dùng, áp dụng chính sách và yêu cầu consent khi cần.
4. Sau khi chấp thuận, authorization server chuyển trình duyệt về redirect URI đã đăng ký, kèm authorization code và state.
5. Client so sánh state nhận về với state đã lưu cho đúng giao dịch. Nếu không khớp, client dừng xử lý.
6. Client gửi authorization code, redirect URI và **code_verifier** đến token endpoint. Client confidential còn phải xác thực theo phương thức đã đăng ký.
7. Authorization server kiểm tra code, client, redirect URI, thời hạn, trạng thái sử dụng và PKCE; nếu hợp lệ, server trả token.

**state** giúp liên kết phản hồi redirect với giao dịch do client khởi tạo và phòng chống CSRF trong luồng chuyển hướng. **nonce** liên kết ID token với yêu cầu xác thực, giúp phát hiện việc phát lại hoặc tráo ID token. PKCE chống việc kẻ tấn công lấy cắp authorization code rồi tự đổi code đó lấy token. Ba cơ chế này có mục đích khác nhau và không thay thế cho nhau.

PKCE nên dùng **S256**; không nên dùng phương thức **plain** khi có thể dùng S256. Authorization code cần có thời hạn ngắn, chỉ sử dụng một lần và được ràng buộc với client cùng redirect URI. Redirect URI phải được so khớp chặt với URI đã đăng ký, tránh wildcard hoặc các quy tắc khớp quá rộng.

## 6. Scope, consent và giới hạn của quyền được cấp

**Scope** mô tả nhóm quyền mà client yêu cầu hoặc được cấp. Ví dụ, một dịch vụ lịch có thể định nghĩa các scope như **calendar.read** và **calendar.write**. Scope nên được đặt theo nhu cầu chức năng, dễ hiểu và đủ nhỏ để người dùng hoặc quản trị viên đánh giá được.

Cần phân biệt ba khái niệm:

- **Requested scope:** quyền client đề nghị trong authorization request.
- **Granted scope:** quyền authorization server thực tế cấp sau khi áp dụng chính sách và consent.
- **Effective permission:** quyền resource server cho phép sau khi kiểm tra token, chính sách và ngữ cảnh nghiệp vụ.

Granted scope có thể ít hơn requested scope. Client phải xử lý trường hợp người dùng từ chối hoặc chỉ cấp một phần quyền. Resource server phải kiểm tra quyền thực tế trên từng tài nguyên và hành động. Ví dụ, scope **document.read** có thể cho phép đọc tài liệu nói chung, nhưng API vẫn cần kiểm tra người gọi có quyền đọc tài liệu cụ thể hay không.

Consent là quyết định cấp quyền trong một ngữ cảnh cụ thể. Authorization server có thể ghi nhớ consent, yêu cầu lại khi scope thay đổi hoặc áp dụng chính sách tổ chức. Màn hình consent cần nêu rõ ứng dụng nào yêu cầu quyền gì và quyền đó dùng để làm gì. Consent không thay thế kiểm soát truy cập phía API, cũng không tự chứng minh rằng một yêu cầu phù hợp với chính sách pháp lý hoặc chính sách nội bộ của tổ chức.

## 7. Phân biệt access token, ID token và refresh token

Ba loại token có mục đích khác nhau:

| Token | Dùng cho ai và việc gì? | Cách xử lý chính |
|---|---|---|
| Access token | Client gửi đến resource server để truy cập API | API xác minh token, audience, thời hạn và quyền |
| ID token | Client nhận kết quả xác thực từ OpenID Provider | Client xác minh token theo quy tắc OIDC để thiết lập danh tính |
| Refresh token | Client gửi đến authorization server để xin access token mới | Bảo vệ như thông tin xác thực dài hạn; áp dụng rotation và thu hồi |

Access token có thể là token opaque (không có cấu trúc để client tự đọc) hoặc JWT. Với token opaque, resource server thường dùng introspection hoặc cơ chế xác minh được nhà cung cấp hỗ trợ. Với JWT, resource server phải xác minh chữ ký và claim theo profile token mà hệ thống đã thống nhất. Không được chỉ giải mã payload rồi tin nội dung.

Một quy trình xác minh JWT thường cần kiểm tra:

1. Chữ ký hợp lệ bằng khóa tin cậy của issuer; chỉ chấp nhận thuật toán nằm trong danh sách cho phép.
2. **iss** đúng authorization server được cấu hình.
3. **aud** chứa định danh resource server dự kiến nhận token.
4. **exp** chưa hết hạn và **nbf** (nếu có) đã đến thời điểm hiệu lực; xử lý sai lệch đồng hồ trong giới hạn nhỏ.
5. Loại token và các claim quyền phù hợp với mục đích sử dụng.
6. Scope, client hoặc subject phù hợp với chính sách truy cập của API.

Khóa xác minh thường được công bố qua JWKS. Resource server cần lấy khóa từ issuer đã cấu hình, xử lý **kid** an toàn, cache hợp lý và cập nhật khóa khi có rotation. Không tải khóa từ URL tùy ý lấy trong token. Cũng không tự suy đoán thuật toán từ header không đáng tin cậy.

ID token dành cho client để xác minh sự kiện xác thực. Không gửi ID token thay access token đến API. Ngược lại, không coi access token là bằng chứng đăng nhập của người dùng ở client. Nếu API chấp nhận nhầm audience hoặc nhầm loại token, token được cấp cho một mục đích có thể bị sử dụng ở một mục đích khác.

Refresh token thường có thời hạn dài hơn access token và có khả năng cấp token mới. Vì vậy, refresh token phải được bảo vệ như thông tin xác thực nhạy cảm. Nên dùng refresh token rotation: mỗi lần đổi, server cấp refresh token mới và vô hiệu hóa token cũ. Nếu token cũ đã bị dùng lại, server có thể nhận diện dấu hiệu đánh cắp và thu hồi cả nhóm token liên quan theo chính sách.

## 8. Phiên ứng dụng, đăng xuất và thu hồi

Phiên đăng nhập tại ứng dụng và phiên SSO tại authorization server là hai trạng thái riêng. Khi người dùng đăng nhập qua OIDC, ứng dụng thường tạo phiên của chính nó sau khi xác minh ID token. Phiên đó có thể được quản lý bằng cookie hoặc cơ chế phiên tương đương. Việc access token hết hạn không nhất thiết làm phiên ứng dụng kết thúc ngay; ngược lại, đăng xuất khỏi ứng dụng cũng không nhất thiết đăng xuất người dùng khỏi mọi ứng dụng dùng chung nhà cung cấp danh tính.

Ứng dụng cần tự xác định chính sách phiên, gồm:

- Thời hạn tuyệt đối và thời hạn không hoạt động.
- Thời điểm xoay vòng session identifier, đặc biệt sau đăng nhập hoặc thay đổi đặc quyền.
- Cách xử lý đăng nhập đồng thời, thiết bị đã ghi nhớ và thay đổi trạng thái tài khoản.
- Cách đăng xuất cục bộ, đăng xuất khỏi nhà cung cấp danh tính và đăng xuất liên ứng dụng nếu hệ thống hỗ trợ.
- Cách xử lý phiên khi tài khoản bị khóa, quyền bị thay đổi hoặc có dấu hiệu xâm nhập.

Với cookie phiên trên web, các thuộc tính **Secure**, **HttpOnly** và **SameSite** cần được cấu hình phù hợp. Ứng dụng vẫn phải chống CSRF cho các thao tác thay đổi trạng thái và giảm nguy cơ XSS vì mã chạy trong trình duyệt có thể tác động đến phiên của người dùng.

**Thu hồi (revocation)** cũng có nhiều lớp. Authorization server có thể thu hồi refresh token hoặc grant đã cấp. Access token JWT đã phát hành có thể tiếp tục được chấp nhận đến khi hết hạn nếu resource server chỉ kiểm tra chữ ký cục bộ và không có cơ chế thu hồi tức thời. Hệ thống cần chọn cách cân bằng giữa thời hạn token ngắn, introspection, denylist hoặc cơ chế kiểm tra trạng thái khác tùy yêu cầu bảo mật và độ trễ chấp nhận được.

Đăng xuất không đồng nghĩa mọi token ở mọi dịch vụ đã bị vô hiệu hóa. Nếu yêu cầu nghiệp vụ là chặn truy cập ngay khi tài khoản bị khóa hoặc nhân viên rời tổ chức, cần có cơ chế truyền trạng thái thu hồi đến resource server và kiểm tra lại quyền trong những tình huống thích hợp.

## 9. Phần ứng dụng vẫn phải chịu trách nhiệm

OAuth 2.0 và OIDC cung cấp giao thức trao đổi, token và một số cơ chế bảo vệ giao dịch. Ứng dụng và tổ chức triển khai vẫn chịu trách nhiệm cho các quyết định sau:

| Giao thức hỗ trợ | Ứng dụng hoặc tổ chức vẫn phải quyết định và thực thi |
|---|---|
| Cấp access token theo scope | Quyền nghiệp vụ trên từng đối tượng, bản ghi và hành động |
| ID token và claim danh tính | Liên kết tài khoản, vai trò nội bộ, trạng thái tài khoản và quy trình cấp/thu hồi danh tính |
| Authorization code và PKCE | Bảo vệ redirect URI, state, nonce, trình duyệt, deep link và dữ liệu giao dịch |
| Token có thời hạn | Chính sách phiên, đăng xuất, refresh, thu hồi và phản ứng khi token bị lộ |
| Consent | Nội dung giải thích quyền, chính sách tổ chức và xử lý khi người dùng từ chối |
| Chữ ký và metadata khóa | Cấu hình issuer tin cậy, audience, thuật toán, cache JWKS, rotation và giám sát lỗi xác minh |
| Chuẩn giao tiếp giữa client và server | Bảo mật thiết bị, lưu trữ token, quản lý secret, TLS, log, kiểm soát truy cập và vận hành |

Một API phải tự kiểm tra quyền trên tài nguyên. Ví dụ, access token có scope đọc hóa đơn không có nghĩa người dùng được đọc hóa đơn của mọi khách hàng. API cần xác định chủ thể, tenant, quan hệ sở hữu, trạng thái tài nguyên và quy tắc nghiệp vụ trước khi trả dữ liệu.

Ứng dụng cũng phải quản lý vòng đời danh tính: tạo tài khoản, liên kết tài khoản, thay đổi thuộc tính, khóa tài khoản, khôi phục tài khoản và xóa quyền. OIDC cho biết issuer khẳng định subject nào đã xác thực; nó không tự quyết định cách tổ chức ánh xạ subject đó sang hồ sơ nội bộ hoặc quyền của nhân viên.

## 10. Áp dụng theo loại ứng dụng

### Ứng dụng web phía máy chủ

Ứng dụng web phía máy chủ thường có thể giữ token ở backend. Trình duyệt nhận cookie phiên của ứng dụng; backend thực hiện việc đổi code và gọi API. Cách tiếp cận backend-for-frontend (BFF) giúp giảm việc đưa access token hoặc refresh token vào JavaScript phía trình duyệt. Cookie vẫn phải được bảo vệ bằng thuộc tính phù hợp, kiểm soát CSRF và quản lý thời hạn phiên.

### Ứng dụng chạy hoàn toàn trong trình duyệt

SPA là public client: mã nguồn và dữ liệu gửi xuống trình duyệt có thể được người dùng quan sát, do đó không thể giữ client secret một cách bí mật. SPA nên dùng Authorization Code + PKCE, kiểm soát redirect và state, đồng thời cân nhắc rủi ro XSS khi lưu token. Lưu token dài hạn trong vùng lưu trữ mà JavaScript truy cập được làm tăng hậu quả khi XSS xảy ra. Với ứng dụng có dữ liệu nhạy cảm, BFF có thể là lựa chọn phù hợp hơn.

### Ứng dụng mobile

Ứng dụng mobile cũng là public client và không thể bảo vệ một client secret được nhúng trong gói cài đặt. Nên dùng trình duyệt hệ thống để người dùng đăng nhập, Authorization Code + PKCE và redirect URI được ràng buộc với ứng dụng bằng cơ chế app link hoặc universal link phù hợp. Token cần được lưu trong vùng lưu trữ bảo mật do hệ điều hành cung cấp khi có thể. Embedded WebView tùy biến có thể làm suy yếu ranh giới tin cậy và trải nghiệm đăng nhập SSO.

### Giao tiếp giữa các dịch vụ

Khi một dịch vụ gọi dịch vụ khác mà không đại diện cho người dùng, grant **client_credentials** thường phù hợp. Mỗi workload cần danh tính riêng, quyền tối thiểu và audience dành cho API đích. Có thể dùng phương thức xác thực client mạnh như mTLS hoặc private key JWT nếu authorization server hỗ trợ.

Nếu một dịch vụ gọi API thay mặt người dùng, cần dùng cơ chế ủy quyền chuyển tiếp phù hợp với hệ thống. Không nên biến token của dịch vụ thành quyền truy cập không giới hạn hoặc làm mất thông tin chủ thể gốc. **client_credentials** biểu diễn danh tính ứng dụng, không tự chứng minh người dùng cuối đã đăng nhập.

## 11. Các kiểu tấn công thường gặp và biện pháp phòng vệ

- **Đánh cắp hoặc phát lại authorization code:** dùng PKCE S256, code ngắn hạn và chỉ dùng một lần; ràng buộc code với client và redirect URI.
- **CSRF hoặc tráo phản hồi đăng nhập:** tạo và kiểm tra state theo từng giao dịch; với OIDC, kiểm tra nonce trong ID token.
- **Redirect URI hoặc open redirect không an toàn:** đăng ký URI cụ thể, so khớp chặt và tránh chuyển tiếp đến đích do người dùng tùy ý cung cấp.
- **Rò rỉ token:** không đặt token trong URL, không ghi token hoặc authorization code vào log, không đưa secret vào mã client; chỉ truyền token qua HTTPS.
- **XSS và đánh cắp phiên:** giảm bề mặt XSS, áp dụng chính sách nội dung phù hợp, bảo vệ cookie và hạn chế thời gian lưu token phía trình duyệt.
- **Nhầm lẫn token hoặc issuer:** xác minh chữ ký, issuer, audience, thời hạn và loại token; không dùng ID token thay access token.
- **Sai cấu hình JWT/JWKS:** giới hạn thuật toán, chỉ lấy khóa từ issuer tin cậy, xử lý kid an toàn và hỗ trợ rotation.
- **Đánh cắp refresh token:** lưu trữ an toàn, rotation, phát hiện reuse và thu hồi theo nhóm khi có dấu hiệu bị lộ.
- **Tấn công nhầm authorization server (mix-up):** ràng buộc giao dịch với issuer dự kiến, xác minh issuer trong phản hồi khi giao thức triển khai hỗ trợ và cấu hình redirect phù hợp.
- **Cấp quyền quá rộng:** yêu cầu scope tối thiểu, rà soát consent và kiểm tra quyền nghiệp vụ tại resource server.

TLS bảo vệ dữ liệu trên đường truyền nhưng không sửa được lỗi cấu hình, lưu trữ hoặc xác minh token ở hai đầu. Tương tự, PKCE bảo vệ authorization code nhưng không ngăn XSS đọc token sau khi token đã được cấp. Cần ghép từng biện pháp với đúng rủi ro mà nó xử lý.

## 12. Ví dụ tổng hợp: ứng dụng lịch truy cập API lịch

Một ứng dụng lịch muốn đọc lịch của người dùng. Client đăng ký redirect URI cụ thể và yêu cầu scope **calendar.read**. Client tạo state, nonce và PKCE verifier, sau đó chuyển người dùng đến OpenID Provider. Người dùng đăng nhập, xem consent và chấp thuận. Client nhận authorization code, kiểm tra state, đổi code cùng verifier lấy token và xác minh ID token theo OIDC.

Sau đó, client gửi access token đến API lịch. API kiểm tra issuer, audience, chữ ký hoặc trạng thái token, thời hạn và scope. API tiếp tục kiểm tra người dùng có quyền đọc lịch được yêu cầu hay không. Khi người dùng thu hồi quyền, authorization server vô hiệu hóa grant hoặc refresh token theo khả năng của nó; ứng dụng và API áp dụng chính sách để các token còn hiệu lực không tiếp tục cho phép truy cập ngoài ý muốn.

Trong ví dụ này, OAuth 2.0 xử lý việc cấp quyền truy cập API; OIDC xác nhận danh tính đăng nhập cho client. Ứng dụng vẫn chịu trách nhiệm quản lý phiên, bảo vệ token, quyết định quyền đọc từng lịch, xử lý đăng xuất và phản ứng với việc thu hồi quyền.

## 13. Những điểm cần ghi nhớ

- OAuth 2.0 là framework ủy quyền; OIDC bổ sung lớp xác thực danh tính chuẩn hóa.
- Authorization Code + PKCE phù hợp với phần lớn ứng dụng web và mobile; public client không thể giữ client secret.
- **state**, **nonce** và PKCE bảo vệ các khía cạnh khác nhau của giao dịch.
- Access token dành cho resource server; ID token dành cho client; refresh token dùng để xin token mới.
- Scope là một phần của quyết định cấp quyền, còn API phải kiểm tra quyền nghiệp vụ trên từng tài nguyên.
- Xác minh token phải bao gồm chữ ký hoặc introspection, issuer, audience, thời hạn, loại token và quyền.
- Phiên ứng dụng, consent, vòng đời danh tính, lưu trữ token, thu hồi và giám sát vẫn cần chính sách cùng cơ chế thực thi ở cấp ứng dụng và tổ chức.

Khi thiết kế tích hợp OAuth 2.0/OIDC, hãy xác định rõ ai xác thực người dùng, ai cấp token, API nào nhận token, token đại diện cho chủ thể nào, quyền nào được cấp và thành phần nào chịu trách nhiệm kết thúc quyền truy cập. Trả lời được những câu hỏi đó giúp tránh nhầm lẫn giữa đăng nhập, ủy quyền và kiểm soát truy cập thực tế.

