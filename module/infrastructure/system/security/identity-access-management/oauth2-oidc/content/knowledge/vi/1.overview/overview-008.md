# Thuật ngữ và lộ trình học từ luồng cơ bản đến bảo mật nâng cao

## 1. Mục tiêu và phạm vi

Bài học này mở đầu module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module xây dựng kiến thức về cách OAuth 2.0 hỗ trợ ủy quyền và cách OpenID Connect (OIDC) bổ sung cơ chế xác thực danh tính. Người học sẽ đi từ luồng authorization code, PKCE, scope và token đến xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước các kiểu tấn công thường gặp. Những kiến thức này áp dụng cho ứng dụng web, ứng dụng di động và dịch vụ giao tiếp qua mạng.

Phạm vi của module là bảo mật định danh và truy cập nói chung. Các ví dụ tập trung vào giao thức, vai trò, thông điệp HTTP và quyết định kiến trúc; không phụ thuộc vào một ngôn ngữ lập trình, nền tảng Java hay framework cụ thể.

Sau bài tổng quan, người học có thể:

- Giải thích được OAuth 2.0 giải quyết bài toán ủy quyền nào và OIDC giải quyết bài toán xác thực nào.
- Nhận diện được các vai trò, endpoint, artifact và loại token trong một hệ thống OAuth 2.0/OIDC.
- Mô tả được authorization code flow có PKCE và biết khi nào chọn các flow khác.
- Phân biệt access token, ID token, refresh token, scope và claim.
- Nắm được các điểm kiểm tra cốt lõi khi xác minh token, quản lý phiên và bảo vệ vòng đời token.
- Xây dựng lộ trình học từ luồng cơ bản đến triển khai an toàn trong web, mobile và dịch vụ.

## 2. Hai bài toán khác nhau: ủy quyền và xác thực

**Ủy quyền (authorization)** trả lời câu hỏi: một ứng dụng hoặc chủ thể được phép làm gì với tài nguyên nào? Ví dụ, người dùng cho phép ứng dụng lịch đọc danh sách lịch của họ. OAuth 2.0 là framework để ứng dụng nhận quyền truy cập có giới hạn tới tài nguyên thông qua access token.

**Xác thực (authentication)** trả lời câu hỏi: chủ thể đang đăng nhập là ai? OpenID Connect mở rộng OAuth 2.0 bằng một lớp định danh. Khi yêu cầu scope **openid**, client tham gia một luồng OIDC và nhận ID token chứa các claim về lần xác thực và chủ thể.

| Khía cạnh | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Mục tiêu chính | Ủy quyền truy cập tài nguyên | Xác thực người dùng và trao đổi thông tin định danh |
| Câu hỏi cần trả lời | Client được phép truy cập gì? | Người dùng đã xác thực là ai? |
| Artifact tiêu biểu | Access token, refresh token, authorization code | ID token; thường vẫn dùng access token để gọi UserInfo hoặc API |
| Nơi kiểm tra kết quả | Resource server kiểm tra access token và quyền | OIDC client kiểm tra ID token và ngữ cảnh xác thực |
| Phạm vi | Có thể hoạt động mà không cần đăng nhập người dùng theo nghĩa OIDC | Dựa trên OAuth 2.0 và yêu cầu scope **openid** |

Không nên dùng access token làm bằng chứng đăng nhập cho ứng dụng. Access token được phát hành để resource server quyết định có cho phép một yêu cầu tới API hay không. ID token được phát hành cho OIDC client để mô tả kết quả xác thực. Hai token có mục đích, audience và quy tắc xử lý khác nhau.

Một hệ thống có thể dùng cả hai giao thức trong cùng một lần tương tác: OIDC giúp ứng dụng biết người dùng đã đăng nhập, còn OAuth 2.0 giúp ứng dụng gọi API với quyền đã được cấp. Đăng nhập thành công không tự động có nghĩa người dùng được phép thực hiện mọi hành động trong API.

## 3. Vai trò trong hệ thống

Các vai trò được xác định theo trách nhiệm trong giao thức. Một tổ chức có thể vận hành nhiều vai trò trên cùng hạ tầng, nhưng khi phân tích luồng cần giữ rõ ranh giới trách nhiệm.

| Vai trò | Ý nghĩa | Trách nhiệm chính |
|---|---|---|
| Resource owner | Chủ sở hữu tài nguyên, thường là người dùng | Quyết định có cấp quyền truy cập tài nguyên hay không |
| Client | Ứng dụng yêu cầu quyền | Khởi tạo yêu cầu ủy quyền, nhận và sử dụng token đúng mục đích |
| Authorization server (AS) | Máy chủ ủy quyền; trong OIDC thường đồng thời là OpenID Provider (OP) | Xác thực người dùng khi cần, lấy consent, cấp code và token, công bố metadata và khóa |
| Resource server (RS) | Máy chủ bảo vệ API hoặc tài nguyên | Xác minh access token, kiểm tra quyền và thực thi chính sách truy cập |
| User agent | Tác nhân người dùng, thường là trình duyệt hệ thống | Hiển thị trang đăng nhập/consent và chuyển hướng giữa client với AS |
| OpenID Provider (OP) | Nhà cung cấp danh tính theo OIDC | Xác thực chủ thể và phát hành ID token cho client |

Trong một hệ thống nhỏ, AS/OP và RS có thể do cùng một nhà cung cấp vận hành. Điều đó không làm mất đi sự khác biệt về trách nhiệm: nơi phát hành token không nhất thiết là nơi thực thi quyền trên từng tài nguyên.

### 3.1. Loại client

- **Confidential client** có thể giữ bí mật thông tin xác thực của client trong môi trường được bảo vệ, ví dụ một ứng dụng chạy trên máy chủ do tổ chức kiểm soát. Client có thể xác thực với token endpoint bằng phương thức được AS hỗ trợ.
- **Public client** không thể giữ bí mật lâu dài, ví dụ ứng dụng native trên thiết bị người dùng hoặc mã chạy trực tiếp trong trình duyệt. Không được xem client secret được nhúng trong ứng dụng là bí mật.

Phân loại này ảnh hưởng đến cách client xác thực tại token endpoint. Nó không thay thế PKCE: public client cần PKCE để ràng buộc authorization code với lần khởi tạo yêu cầu, và confidential client cũng nên sử dụng PKCE khi có thể.

## 4. Thuật ngữ và artifact cốt lõi

| Thuật ngữ | Ý nghĩa và cách dùng |
|---|---|
| Authorization endpoint | Endpoint nhận yêu cầu ủy quyền qua trình duyệt hoặc user agent |
| Token endpoint | Endpoint đổi authorization code lấy token hoặc thực hiện một grant được hỗ trợ |
| Redirect URI | Địa chỉ callback mà AS chuyển trình duyệt về sau khi xử lý yêu cầu |
| Authorization code | Mã ngắn hạn, dùng một lần để client đổi lấy token |
| Access token | Thông tin xác thực để gọi resource server trong phạm vi và audience được cấp |
| Refresh token | Credential dài hạn hơn access token, dùng để xin access token mới theo chính sách của AS |
| ID token | JWT theo OIDC, mang thông tin về lần xác thực và subject dành cho client |
| Scope | Các quyền hoặc nhóm năng lực client yêu cầu, ví dụ **calendar.read** |
| Claim | Một thuộc tính được khẳng định trong token hoặc phản hồi định danh, ví dụ **sub**, **iss**, **aud** |
| Issuer (**iss**) | Định danh bên phát hành token |
| Subject (**sub**) | Định danh chủ thể trong phạm vi issuer |
| Audience (**aud**) | Đối tượng nhận token; giúp ngăn token bị dùng ở sai dịch vụ |
| Consent | Quyết định cấp quyền của resource owner theo cách trình bày và chính sách của AS |
| PKCE | Cơ chế chứng minh client đang đổi code là client đã khởi tạo yêu cầu ban đầu |
| State | Giá trị ngẫu nhiên do client tạo và đối chiếu ở callback để liên kết phản hồi với yêu cầu ban đầu, đồng thời giảm nguy cơ CSRF |
| Nonce | Giá trị client đưa vào yêu cầu OIDC và kiểm tra trong ID token để liên kết token với phiên xác thực |
| JWKS | Tập khóa công khai mà issuer công bố để bên nhận xác minh chữ ký token |
| Introspection | Cơ chế hỏi authorization server về trạng thái và thông tin của một token, thường dùng với token opaque |
| Revocation | Cơ chế yêu cầu thu hồi token hoặc credential theo khả năng của authorization server |

### 4.1. Scope và claim không giống nhau

Scope mô tả quyền hoặc nhóm quyền mà client yêu cầu và được cấp. Claim là dữ liệu được khẳng định về chủ thể, lần xác thực hoặc token. Chẳng hạn, **profile** là một scope OIDC chuẩn; **name** có thể là một claim hồ sơ. Một scope có thể cho phép client nhận một nhóm claim, nhưng tên scope không phải bản thân claim.

Scope cũng không nhất thiết là vai trò nghiệp vụ. API cần ánh xạ scope và các thông tin liên quan sang chính sách cụ thể, rồi kiểm tra quyền trên tài nguyên và hành động đang được yêu cầu. Có scope **orders.read** không đồng nghĩa người gọi được đọc mọi đơn hàng của mọi người dùng.

### 4.2. JWT và token opaque

JWT là một định dạng biểu diễn claim có cấu trúc và thường được ký. Token opaque là chuỗi định danh không mang nội dung mà resource server có thể tự diễn giải. Access token có thể là JWT hoặc opaque; OAuth 2.0 không bắt buộc mọi access token phải là JWT. ID token của OIDC được định nghĩa theo định dạng JWT.

Không thể kết luận token hợp lệ chỉ vì giải mã được payload JWT. Bên nhận vẫn phải kiểm tra chữ ký, issuer, audience, thời hạn và các điều kiện của giao thức. Với token opaque, resource server thường dựa vào introspection hoặc cơ chế kiểm tra trạng thái được thiết kế riêng.

## 5. Luồng authorization code với PKCE

Authorization code flow là lựa chọn mặc định phù hợp cho phần lớn ứng dụng có tương tác người dùng. PKCE bổ sung bằng chứng để chỉ client nắm giữ **code_verifier** tương ứng mới đổi được authorization code. Cách này đặc biệt quan trọng với public client như ứng dụng mobile và ứng dụng chạy trong trình duyệt.

### 5.1. Trình tự tổng quát

1. Client tạo các giá trị ngẫu nhiên khó đoán: **state**, **code_verifier**; nếu là OIDC thì tạo thêm **nonce**. Client tính **code_challenge** từ **code_verifier**, thường dùng phương thức **S256**.
2. Client chuyển trình duyệt tới authorization endpoint với **response_type=code**, **client_id**, **redirect_uri**, **scope**, **state**, **code_challenge** và **code_challenge_method=S256**. Yêu cầu OIDC có scope **openid** và thường có **nonce**.
3. Authorization server kiểm tra client, redirect URI, yêu cầu và phiên đăng nhập. Người dùng xác thực nếu cần, xem thông tin xin quyền và đưa ra consent theo chính sách.
4. Nếu yêu cầu được chấp thuận, authorization server chuyển trình duyệt về redirect URI cùng authorization code và giá trị state.
5. Client đối chiếu state với giá trị đã lưu cho yêu cầu ban đầu. Nếu không khớp hoặc thiếu trong tình huống bắt buộc, client từ chối callback.
6. Client gửi authorization code, redirect URI và **code_verifier** tới token endpoint. Confidential client đồng thời xác thực client bằng phương thức đã đăng ký. Public client không gửi một client secret giả định là bí mật.
7. Authorization server kiểm tra code còn hạn, chưa dùng, được cấp cho client và redirect URI phù hợp; sau đó xác minh PKCE. Nếu hợp lệ, server trả token theo yêu cầu và chính sách.
8. OIDC client xác minh ID token. Khi cần truy cập API, client gửi access token tới resource server; resource server tự xác minh token và quyền trước khi trả dữ liệu.

Sơ đồ rút gọn:

    Client                 User agent                 Authorization server
       |                         |                               |
       |-- tạo state, verifier --|                               |
       |                         |                               |
       |-- authorize request --->|------------------------------>|
       |                         |<-- đăng nhập / consent ------->|
       |<-- redirect với code ---|<------------------------------|
       |                         |                               |
       |-- code + verifier -------------------------------------->|
       |<-- access token, có thể có ID/refresh token -------------|
       |                         |                               |
       |-- access token -----------------------------------------> Resource server
       |<-- dữ liệu nếu token và quyền hợp lệ --------------------|

Sơ đồ chỉ thể hiện các chặng chính. Cách xác thực người dùng, consent, định dạng token, phương thức xác thực client và chính sách cấp refresh token phụ thuộc vào cấu hình của authorization server.

### 5.2. PKCE hoạt động như thế nào?

Client tạo một **code_verifier** ngẫu nhiên cho mỗi giao dịch. Với phương thức **S256**, client tính:

    code_challenge = BASE64URL(SHA256(code_verifier))

Client gửi **code_challenge** trong yêu cầu authorization, nhưng giữ **code_verifier** cho đến khi đổi code. Khi nhận code, token endpoint yêu cầu verifier và tính lại challenge để so sánh. Kẻ tấn công chỉ chặn được authorization code sẽ không thể đổi code nếu không có verifier phù hợp.

PKCE không thay thế TLS, redirect URI an toàn, state, nonce hay việc xác minh token. Nó bảo vệ một ranh giới cụ thể: liên kết authorization code với client đã khởi tạo yêu cầu.

### 5.3. Vì sao cần state và nonce?

- **state** liên kết callback với yêu cầu mà client đã tạo. Client phải lưu state theo giao dịch và đối chiếu chính xác ở callback; không chấp nhận một giá trị do bên ngoài tự chọn.
- **nonce** liên kết ID token với yêu cầu xác thực OIDC. Client kiểm tra nonce trong ID token với giá trị đã lưu.
- **code_verifier** chứng minh bên đổi code có dữ liệu bí mật tạm thời của giao dịch PKCE.

Ba giá trị giải quyết các rủi ro khác nhau. Không nên dùng một giá trị thay cho tất cả hoặc bỏ kiểm tra chỉ vì luồng đã có PKCE.

## 6. Chọn flow theo loại ứng dụng

| Tình huống | Cách tiếp cận thường dùng | Lưu ý |
|---|---|---|
| Web app có backend | Authorization code + PKCE; client xác thực tại token endpoint nếu là confidential client | Backend giữ token; trình duyệt thường chỉ giữ cookie phiên ứng dụng an toàn |
| Single-page application (SPA) | Authorization code + PKCE | Mã chạy trong trình duyệt là public client; không nhúng client secret. Cần cân nhắc mô hình Backend for Frontend để giảm token hiện diện trong JavaScript |
| Ứng dụng mobile/native | Authorization code + PKCE qua trình duyệt hệ thống | Dùng redirect URI được ràng buộc với ứng dụng; ưu tiên Universal Links/App Links hoặc cơ chế callback an toàn do nền tảng hỗ trợ |
| Dịch vụ gọi dịch vụ | Client credentials khi phù hợp với mô hình quyền | Không đại diện cho người dùng cuối; credential của workload phải được quản lý và xoay vòng an toàn |
| Thiết bị có giao diện nhập liệu hạn chế | Device authorization grant | Người dùng xác thực trên thiết bị khác; client phải tuân thủ polling interval và thời hạn của device code |
| API nhận token | Resource server xác minh access token | Kiểm tra audience, issuer, chữ ký hoặc trạng thái, thời hạn và quyền |

Các grant cũ như implicit grant và resource owner password credentials không phù hợp với thiết kế mới. Implicit grant đưa token qua front channel và làm tăng rủi ro lộ token; password grant khiến client trực tiếp xử lý mật khẩu người dùng và phá vỡ ranh giới của giao thức. Nên dùng authorization code với PKCE cho ứng dụng có người dùng và chọn cơ chế workload phù hợp cho giao tiếp máy với máy.

## 7. Xác minh và sử dụng token đúng cách

Token là credential có thể bị đánh cắp hoặc sử dụng sai mục đích. Bên nhận phải xác minh token theo vai trò của mình và theo metadata/chính sách của issuer.

### 7.1. Resource server xác minh access token

Với access token dạng JWT, resource server thường cần:

1. Lấy cấu hình issuer và khóa xác minh từ nguồn tin cậy, thường là metadata discovery và JWKS của issuer đã cấu hình trước.
2. Chỉ chấp nhận thuật toán chữ ký nằm trong danh sách cho phép. Không tin thuật toán hoặc khóa do token tự chỉ định nếu chúng không khớp chính sách tin cậy.
3. Xác minh chữ ký bằng khóa phù hợp; xử lý luân chuyển khóa và **kid** theo JWKS.
4. Kiểm tra **iss** đúng issuer mong đợi và **aud** bao gồm chính API đang nhận token.
5. Kiểm tra **exp**, **nbf** nếu có, cùng các giới hạn thời gian và độ lệch đồng hồ hợp lý.
6. Kiểm tra scope, quyền, tenant, subject và các điều kiện nghiệp vụ cần thiết cho endpoint và tài nguyên cụ thể.
7. Từ chối token sai định dạng, hết hạn, sai issuer/audience, chữ ký không hợp lệ hoặc thiếu quyền. Không tự hạ mức kiểm tra khi gặp lỗi xác minh.

Với access token opaque, resource server có thể gọi introspection endpoint qua kênh được bảo vệ hoặc dùng cơ chế trạng thái được nhà cung cấp quy định. Phản hồi introspection cần được kiểm tra, bao gồm trạng thái active và các thuộc tính quyền/audience liên quan. Không đưa token vào log hoặc thông báo lỗi.

### 7.2. OIDC client xác minh ID token

OIDC client xác minh ID token theo quy tắc OIDC, gồm:

- Chữ ký và thuật toán theo cấu hình tin cậy của issuer.
- **iss** khớp chính xác issuer mà client đã chọn.
- **aud** chứa client ID của ứng dụng. Nếu có nhiều audience, kiểm tra thêm **azp** theo quy tắc OIDC.
- **exp** còn hiệu lực và các điều kiện thời gian liên quan.
- **nonce** khớp với yêu cầu đăng nhập đã khởi tạo nếu client đã gửi nonce.
- Các điều kiện bổ sung khi dùng **max_age**, **auth_time**, **acr** hoặc **amr**.

ID token chứng minh thông tin xác thực dành cho client có audience tương ứng; nó không phải credential để gửi tới API thay cho access token. Tương tự, không dùng một access token có audience của API khác để xác lập phiên đăng nhập cho ứng dụng.

### 7.3. Quy tắc sử dụng an toàn

- Chỉ gửi access token tới resource server và audience dự kiến, thường qua header Authorization với Bearer scheme khi giao thức và API quy định.
- Không đặt token trong URL, query string, lịch sử trình duyệt hoặc referrer.
- Không ghi access token, refresh token, authorization code, client secret hay cookie phiên vào log.
- Giới hạn thời hạn và quyền của token theo nhu cầu; không cấp quyền rộng chỉ để tránh xử lý lỗi phân quyền.
- Xem token là credential: bảo vệ khi lưu, khi truyền, khi sao lưu và khi hiển thị lỗi.

## 8. Phiên đăng nhập, consent và vòng đời token

### 8.1. Phiên của authorization server và phiên của ứng dụng

Phiên đăng nhập tại authorization server và phiên ứng dụng là hai phiên riêng. Người dùng có thể đã đăng nhập tại OP nhưng chưa có phiên tại client; ngược lại, client có thể duy trì phiên ứng dụng trong khi phiên OP đã hết hạn.

Ứng dụng web thường tạo phiên riêng sau khi hoàn tất callback OIDC. Cookie phiên nên có thuộc tính **Secure**, **HttpOnly** và **SameSite** phù hợp với luồng điều hướng; cần xoay session identifier sau khi đăng nhập hoặc thay đổi mức đặc quyền. Cookie không thay thế biện pháp chống CSRF ở các thao tác thay đổi trạng thái.

Đăng xuất khỏi ứng dụng có thể chỉ xóa phiên cục bộ. Đăng xuất khỏi OP, đăng xuất một phiên ở nhiều ứng dụng (single logout) và thu hồi token là các thao tác khác nhau; cần xác định rõ phạm vi và bảo đảm giao diện thông báo đúng kết quả.

### 8.2. Consent và nguyên tắc tối thiểu quyền

Consent là quyết định của người dùng về việc cấp quyền cho client. Authorization server có thể ghi nhớ consent trước đó, yêu cầu consent lại khi scope tăng, hoặc áp dụng chính sách quản trị cho tổ chức. Giao diện consent cần nêu rõ ứng dụng nào đang yêu cầu quyền và quyền đó cho phép làm gì.

Client nên yêu cầu scope tối thiểu cần thiết cho chức năng hiện tại. Tránh yêu cầu tất cả quyền ngay lần đăng nhập đầu tiên nếu có thể xin quyền theo nhu cầu. Resource server vẫn phải thực thi kiểm tra quyền; việc người dùng đã consent không tự động cho phép mọi thao tác nghiệp vụ.

### 8.3. Refresh token

Refresh token cho phép client xin access token mới mà không bắt người dùng xác thực lại ở mỗi lần access token hết hạn. Do có thời gian sử dụng dài và quyền nhạy cảm, refresh token cần được bảo vệ nghiêm ngặt.

- Chỉ cấp refresh token khi client và luồng được phép; lưu trữ trong vùng bảo vệ phù hợp với nền tảng.
- Dùng refresh token rotation khi nhà cung cấp hỗ trợ: mỗi lần refresh cấp token mới và vô hiệu hóa token cũ.
- Phát hiện việc tái sử dụng refresh token đã bị thay thế; tùy chính sách có thể thu hồi cả token family và yêu cầu xác thực lại.
- Ràng buộc refresh token với client, thiết bị hoặc cơ chế sender-constrained khi có hỗ trợ.
- Thu hồi khi người dùng đăng xuất, gỡ quyền, thiết bị mất, tài khoản bị khóa hoặc phát hiện rủi ro.

Refresh token rotation giúp phát hiện một số trường hợp token bị sao chép, nhưng không ngăn mọi hình thức đánh cắp credential. Client vẫn phải bảo vệ nơi lưu trữ và xử lý lỗi refresh an toàn.

### 8.4. Thu hồi token và đăng xuất

Revocation endpoint cho phép client yêu cầu authorization server thu hồi token theo chính sách. Introspection cho phép resource server hỏi trạng thái token. Hai cơ chế có mục đích khác nhau và khả năng áp dụng phụ thuộc loại token, nhà cung cấp và cách API xác minh.

JWT access token tự xác minh có thể tiếp tục được chấp nhận đến khi hết hạn nếu resource server không kiểm tra trạng thái trực tuyến hoặc không có cơ chế chặn bổ sung. Vì vậy, thiết kế cần cân bằng thời hạn token, độ trễ thu hồi, khả năng sẵn sàng và chi phí kiểm tra trạng thái. Với thao tác nhạy cảm, có thể cần kiểm tra trạng thái hoặc phiên bản quyền gần thời điểm thực thi.

Không giả định việc xóa cookie ứng dụng sẽ tự thu hồi refresh token; cũng không giả định thu hồi refresh token lập tức làm mọi access token đã phát hành mất hiệu lực. Hãy định nghĩa rõ hành vi đăng xuất, thu hồi, hết hạn và đăng nhập lại.

## 9. Các rủi ro bảo mật thường gặp

| Rủi ro | Cách xảy ra | Biện pháp phòng vệ |
|---|---|---|
| Authorization code interception | Kẻ tấn công lấy được code trên đường callback | PKCE với S256, redirect URI chặt chẽ, TLS, code dùng một lần và thời hạn ngắn |
| CSRF hoặc login CSRF | Phản hồi callback bị gắn với phiên/giao dịch khác | Sinh và kiểm tra state; quản lý giao dịch theo trình duyệt và phiên |
| Replay hoặc nhầm phản hồi OIDC | ID token bị phát lại hoặc ghép với yêu cầu khác | Nonce, kiểm tra thời hạn, issuer, audience và chữ ký |
| Redirect URI manipulation | Client chấp nhận callback ngoài danh sách hợp lệ | Đăng ký và so khớp redirect URI chính xác; không dùng wildcard tùy tiện; tránh open redirect |
| Token substitution/confusion | Token hợp lệ nhưng dành cho issuer, client hoặc API khác bị chấp nhận | Kiểm tra issuer, audience, loại token và ngữ cảnh sử dụng |
| Lộ token qua trình duyệt hoặc log | Token xuất hiện trong URL, log, telemetry hoặc công cụ phân tích | Không đưa token vào URL/log; giới hạn quyền truy cập log; bảo vệ bộ nhớ và kho lưu trữ |
| XSS đánh cắp token | Script độc hại chạy trong origin của ứng dụng đọc token | Giảm bề mặt XSS, CSP phù hợp, encode output, dependency hygiene; cân nhắc BFF và cookie HttpOnly |
| CSRF trên phiên ứng dụng | Trình duyệt tự gửi cookie trong yêu cầu giả mạo | SameSite phù hợp, CSRF token hoặc biện pháp tương đương, kiểm tra Origin/Referer theo chính sách |
| Refresh token reuse | Token cũ bị dùng lại sau rotation | Rotation, phát hiện reuse, thu hồi token family và yêu cầu xác thực lại |
| Quyền quá rộng | Scope hoặc quyền API vượt nhu cầu thực tế | Least privilege, consent rõ ràng, kiểm tra quyền theo tài nguyên và hành động |
| Khóa ký bị quản lý kém | Khóa riêng bị lộ hoặc khóa công khai không được xoay đúng | Bảo vệ khóa riêng, JWKS có kiểm soát, quy trình rotation và xử lý khóa cũ |
| Mix-up giữa nhiều authorization server | Client gửi code/token tới nhầm issuer hoặc endpoint | Gắn giao dịch với issuer đã chọn, xác minh issuer/metadata, dùng biện pháp chống mix-up phù hợp |

TLS bảo vệ dữ liệu trên đường truyền nhưng không sửa được lỗi logic như audience sai, redirect URI quá rộng hay quyền cấp quá mức. PKCE cũng không bảo vệ token sau khi token đã được cấp. Cần kết hợp kiểm soát ở client, authorization server, resource server và hạ tầng vận hành.

## 10. Áp dụng theo kiến trúc

### 10.1. Ứng dụng web có backend

Backend thường là confidential client và có thể giữ token ở phía máy chủ. Sau callback, backend xác minh phản hồi OIDC, tạo phiên ứng dụng và gửi cookie phiên tới trình duyệt. Token được lưu trong kho phù hợp ở phía server; chỉ chuyển access token tới API đích. Cần bảo vệ cookie, chống CSRF, xoay session identifier và có chính sách hết hạn phiên.

### 10.2. Single-page application

SPA là public client vì mã JavaScript được phân phối tới trình duyệt. SPA không thể giữ client secret. Khi tích hợp trực tiếp, dùng authorization code với PKCE, giới hạn token trong bộ nhớ khi khả thi và đánh giá rủi ro của mọi cơ chế lưu trữ lâu dài trong browser. XSS có thể chiếm quyền trong origin và đọc hoặc sử dụng token, vì vậy phòng chống XSS là một phần của bảo vệ phiên.

Với hệ thống cần giảm token trong trình duyệt, mô hình Backend for Frontend (BFF) có thể giữ token ở backend và để browser dùng cookie phiên. BFF vẫn cần kiểm soát CSRF, cookie, phiên và quyền API; nó không tự động loại bỏ mọi rủi ro.

### 10.3. Ứng dụng mobile/native

Ứng dụng native nên mở trang xác thực bằng trình duyệt hệ thống để tận dụng phiên và cơ chế bảo vệ của nền tảng. Dùng authorization code với PKCE và redirect URI gắn với ứng dụng. Tránh embedded webview do ứng dụng kiểm soát để thu thập thông tin đăng nhập; không đóng gói client secret trong binary.

Lưu token trong vùng lưu trữ bảo mật do hệ điều hành cung cấp khi phù hợp. Cần tính đến thiết bị bị root/jailbreak, backup, log chẩn đoán, deep link bị chiếm dụng, thông báo đẩy và việc người dùng mất thiết bị. Logout cần xóa credential cục bộ và gọi revocation khi phù hợp.

### 10.4. Dịch vụ và workload

Giao tiếp máy với máy thường dùng client credentials hoặc cơ chế workload identity tương đương. Quyền nên gắn với workload cụ thể, có audience đúng API, thời hạn ngắn và khả năng xoay vòng credential. Không dùng client credentials để giả lập một phiên người dùng. Nếu hành động cần gắn với người dùng cuối, phải có mô hình ủy quyền thể hiện được danh tính và quyền của người dùng đó.

## 11. Lộ trình học từ cơ bản đến bảo mật nâng cao

| Chặng | Nội dung cần học | Kết quả cần đạt |
|---|---|---|
| 1. Nền tảng định danh và truy cập | Authentication, authorization, principal, resource, client, session, trust boundary | Phân biệt được đăng nhập, cấp quyền và kiểm tra quyền tại API |
| 2. OAuth 2.0 căn bản | Vai trò, endpoint, redirect URI, authorization code, access token, scope, grant | Vẽ và giải thích được một luồng ủy quyền cơ bản |
| 3. OIDC và đăng nhập | OP, ID token, issuer, subject, audience, claim, discovery, UserInfo | Giải thích được cách client xác minh danh tính sau callback |
| 4. Authorization code và PKCE | State, nonce, verifier, challenge, token endpoint, public/confidential client | Mô tả được toàn bộ luồng và giải thích mỗi giá trị bảo vệ điều gì |
| 5. Xác minh và thực thi quyền | JWT/opaque, chữ ký, JWKS, introspection, audience, scope, policy | Xây dựng được checklist xác minh token cho client và API |
| 6. Vòng đời và phiên | Cookie, session, consent, refresh rotation, revocation, logout | Thiết kế được vòng đời phiên và credential có hành vi hết hạn/thu hồi rõ ràng |
| 7. Bảo mật nâng cao | CSRF, XSS, code interception, mix-up, token replay, key rotation, least privilege | Phân tích được mối đe dọa và chọn biện pháp phòng vệ theo ranh giới tin cậy |
| 8. Áp dụng theo nền tảng | Web backend, SPA/BFF, mobile, workload, API gateway | Chọn flow và nơi lưu token phù hợp với từng kiến trúc |

### 11.1. Bài thực hành gợi ý

1. Vẽ sơ đồ các vai trò và trust boundary của một ứng dụng ghi chú có API riêng.
2. Mô tả authorization code flow với PKCE bằng các request/response giả lập; đánh dấu state, nonce và code verifier được tạo, lưu và kiểm tra ở đâu.
3. Cho một access token mẫu, lập danh sách điều kiện để API quyết định chấp nhận hoặc từ chối. Bao gồm issuer, audience, thời hạn, chữ ký/trạng thái và quyền.
4. So sánh phiên ứng dụng với phiên OP trong ba tình huống: hết hạn cookie, thu hồi refresh token và đăng xuất khỏi nhà cung cấp danh tính.
5. Phân tích một SPA và một ứng dụng mobile: xác định client type, nơi giữ token, redirect URI, nguy cơ XSS/deep link và phương án giảm thiểu.
6. Xây dựng ma trận quyền cho một API đơn giản, bảo đảm scope yêu cầu và quyền trên từng tài nguyên đều được kiểm tra.

## 12. Những nhầm lẫn cần tránh

- **“OAuth 2.0 là giao thức đăng nhập.”** OAuth 2.0 tập trung vào ủy quyền. Dùng OIDC khi cần xác thực người dùng theo chuẩn.
- **“Có access token nghĩa là biết người dùng là ai.”** Access token dành cho resource server; thông tin subject trong đó, nếu có, không biến nó thành ID token.
- **“Mọi access token đều là JWT.”** OAuth 2.0 không bắt buộc định dạng này. Hệ thống có thể dùng token opaque.
- **“Giải mã JWT là xác minh JWT.”** Giải mã chỉ đọc được nội dung; xác minh phải kiểm tra chữ ký và các claim cần thiết.
- **“Scope là vai trò người dùng.”** Scope là quyền client được cấp; quyền thực tế còn phụ thuộc chính sách và tài nguyên.
- **“PKCE làm cho state và nonce không cần thiết.”** Mỗi cơ chế bảo vệ một phần khác nhau của luồng.
- **“Client secret trong ứng dụng mobile hoặc SPA là bí mật.”** Mã và cấu hình phía client công khai có thể bị trích xuất.
- **“Đăng xuất đồng nghĩa mọi token lập tức mất hiệu lực.”** Phiên, refresh token và access token có vòng đời, cơ chế thu hồi khác nhau.
- **“Consent đồng nghĩa API phải cho phép.”** Resource server vẫn phải xác minh token và thực thi chính sách truy cập.

## 13. Checklist khởi đầu cho một tích hợp an toàn

- [ ] Xác định rõ cần ủy quyền, xác thực hay cả hai; chọn OAuth 2.0 và OIDC đúng mục đích.
- [ ] Phân loại client là public hay confidential và xác định nơi có thể giữ credential.
- [ ] Chọn authorization code với PKCE cho luồng người dùng; dùng S256 và redirect URI được đăng ký chặt chẽ.
- [ ] Sinh, lưu và kiểm tra state; với OIDC, sinh và kiểm tra nonce.
- [ ] Chỉ yêu cầu scope tối thiểu và trình bày consent dễ hiểu.
- [ ] Xác minh ID token ở OIDC client và access token ở resource server theo đúng audience.
- [ ] Xác định chính sách lưu token, thời hạn, refresh rotation, phát hiện reuse và revocation.
- [ ] Bảo vệ phiên ứng dụng, cookie, callback và các thao tác thay đổi trạng thái.
- [ ] Có quy trình quản lý khóa, log an toàn, xử lý lỗi và phản ứng khi credential bị lộ.
- [ ] Kiểm thử các trường hợp token sai chữ ký, sai issuer/audience, hết hạn, thiếu scope, state/nonce không khớp và redirect URI không hợp lệ.

## 14. Từ vựng cần nhớ

| Nhóm | Từ khóa |
|---|---|
| Giao thức | OAuth 2.0, OpenID Connect, grant, authorization code flow |
| Vai trò | Resource owner, client, authorization server, resource server, OP |
| Quyền và định danh | Scope, claim, consent, subject, issuer, audience |
| Credential | Access token, ID token, refresh token, authorization code |
| Bảo vệ luồng | PKCE, code verifier, code challenge, state, nonce, redirect URI |
| Xác minh | JWT, opaque token, signature, JWKS, introspection, expiration |
| Vòng đời | Session, refresh rotation, revocation, logout |

Khi học các bài tiếp theo, hãy luôn đặt ba câu hỏi: **ai đang yêu cầu quyền**, **token được phát hành cho ai và dùng ở đâu**, và **thành phần nào chịu trách nhiệm xác minh rồi thực thi quyền**. Trả lời được ba câu hỏi này sẽ giúp nối các khái niệm OAuth 2.0/OIDC với quyết định thiết kế và kiểm soát bảo mật trong từng kiến trúc.
