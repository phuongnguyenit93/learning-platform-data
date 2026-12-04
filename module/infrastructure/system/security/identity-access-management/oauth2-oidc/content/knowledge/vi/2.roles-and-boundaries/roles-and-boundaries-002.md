# Client và ứng dụng yêu cầu quyền truy cập

Trong OAuth 2.0, **client** là ứng dụng yêu cầu quyền truy cập tài nguyên được bảo vệ. Ứng dụng có thể thay mặt người dùng gọi API sau khi người dùng cấp quyền, hoặc đại diện cho chính một dịch vụ trong giao tiếp giữa các máy. Client có thể là ứng dụng web chạy ở máy chủ, ứng dụng một trang chạy trong trình duyệt (SPA), ứng dụng di động, ứng dụng desktop hoặc tiến trình nền.

Client là một vai trò trong giao thức, không phải tên gọi khác của người dùng, máy chủ cấp quyền hay API được bảo vệ. Xác định đúng vai trò và ranh giới tin cậy giúp chọn luồng OAuth phù hợp, bảo vệ thông tin xác thực và tránh dùng nhầm token. OAuth 2.0 tập trung vào **ủy quyền**; khi ứng dụng cần xác thực người dùng và nhận thông tin danh tính, OpenID Connect (OIDC) bổ sung lớp xác thực trên OAuth 2.0.

## 1. Client trong mô hình OAuth 2.0 và OpenID Connect

Một hệ thống OAuth 2.0 thường có bốn vai trò chính:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Resource owner (chủ tài nguyên) | Có quyền cho phép truy cập tài nguyên được bảo vệ. Trong ứng dụng hướng người dùng, vai trò này thường là người dùng cuối. | Người dùng cho phép ứng dụng đọc lịch của mình. |
| Client | Yêu cầu cấp quyền, nhận token và dùng token để gọi tài nguyên trong phạm vi được cấp. | Ứng dụng lịch trên web hoặc ứng dụng di động. |
| Authorization server (máy chủ ủy quyền) | Xác thực người dùng khi cần, xử lý yêu cầu cấp quyền, consent và phát hành token. | Dịch vụ đăng nhập và cấp token của tổ chức. |
| Resource server (máy chủ tài nguyên) | Lưu giữ API hoặc dữ liệu được bảo vệ và kiểm tra access token trước khi phục vụ yêu cầu. | API lịch kiểm tra quyền `calendar.read`. |

Trình duyệt hoặc ứng dụng hệ thống mở trang xác thực là **user-agent**. Nó chuyển hướng người dùng giữa client và authorization server, nhưng không nhất thiết là client OAuth. Với SPA, mã JavaScript trong trình duyệt chính là client; với ứng dụng web có backend, backend thường là client còn trình duyệt chủ yếu là user-agent.

Trong OIDC, authorization server có thể đồng thời đóng vai trò **OpenID Provider (OP)**. OP xác thực người dùng và phát hành ID token cho client. Resource server thường chỉ cần access token để quyết định một yêu cầu API có được phép hay không. Một sản phẩm có thể triển khai nhiều vai trò trên cùng hạ tầng, nhưng trách nhiệm và mục đích của từng vai trò vẫn cần được phân biệt.

Luồng tin cậy cơ bản diễn ra như sau:

1. Client tạo yêu cầu ủy quyền và chuyển người dùng đến authorization server.
2. Authorization server xác thực người dùng, kiểm tra chính sách và yêu cầu consent nếu cần.
3. Authorization server trả kết quả về redirect URI đã đăng ký của client, thường bằng authorization code.
4. Client đổi code lấy token tại token endpoint. Với Authorization Code Flow, PKCE ràng buộc code với yêu cầu ban đầu.
5. Client gửi access token đến resource server. Resource server kiểm tra token, quyền và các điều kiện truy cập trước khi trả dữ liệu.

Client không tự quyết định rằng người dùng đã cấp mọi quyền mà ứng dụng mong muốn. Authorization server quyết định quyền nào được cấp; resource server thực thi quyền đó khi nhận yêu cầu.

## 2. Phân loại client theo khả năng bảo vệ thông tin xác thực

OAuth 2.0 phân biệt **confidential client** và **public client** dựa trên khả năng giữ bí mật thông tin xác thực của client trong môi trường triển khai.

| Loại client | Đặc điểm | Ví dụ thường gặp | Cách xác thực client |
|---|---|---|---|
| Confidential client | Chạy trong môi trường do đơn vị vận hành kiểm soát và có thể bảo vệ thông tin xác thực khỏi người dùng cuối. | Backend của ứng dụng web, dịch vụ chạy trên máy chủ, tiến trình tích hợp nội bộ. | Có thể dùng client secret được bảo vệ, `private_key_jwt`, mutual TLS hoặc phương thức được authorization server hỗ trợ. |
| Public client | Mã và môi trường chạy nằm trên thiết bị hoặc trình duyệt mà người dùng có thể kiểm soát; không thể giữ một bí mật dùng chung một cách đáng tin cậy. | SPA chạy trực tiếp trong trình duyệt, ứng dụng mobile hoặc desktop được phân phối đến thiết bị người dùng. | Không dựa vào client secret nhúng trong ứng dụng; dùng PKCE trong Authorization Code Flow. |

Tên nền tảng hay ngôn ngữ lập trình không quyết định loại client. Điều quyết định là ai kiểm soát môi trường chạy và ai có thể đọc được thông tin xác thực. Một ứng dụng mobile vẫn là public client dù gói cài đặt đã được ký; người dùng có thể phân tích ứng dụng và trích xuất chuỗi bí mật được nhúng bên trong. Tương tự, biến môi trường hoặc file cấu hình chỉ có tác dụng bảo vệ secret nếu máy chủ và quy trình triển khai thực sự kiểm soát được chúng.

`client_id` là định danh công khai để authorization server biết ứng dụng nào đang gửi yêu cầu. Bản thân `client_id` không phải mật khẩu. `client_secret` là thông tin xác thực dành cho confidential client; đưa secret vào mã JavaScript, ứng dụng mobile, desktop hoặc kho mã nguồn công khai sẽ làm mất tính bí mật. Việc đổi tên secret thành API key hoặc obfuscate mã không biến public client thành confidential client.

Với ứng dụng web có backend, backend thường giữ token và thông tin xác thực phía máy chủ. Trình duyệt có thể chỉ giữ cookie phiên của ứng dụng. Kiến trúc Backend for Frontend (BFF) là một cách triển khai mô hình này: trình duyệt trao đổi với BFF, còn BFF quản lý token và gọi API. Cookie phiên vẫn cần các thuộc tính bảo vệ như `Secure`, `HttpOnly`, `SameSite` phù hợp và cơ chế chống CSRF.

## 3. Client đăng ký và khai báo điều gì?

Trước khi sử dụng authorization server, client thường được đăng ký để thiết lập danh tính ứng dụng và giới hạn những yêu cầu được phép. Thông tin đăng ký có thể gồm:

- **Client ID:** định danh dùng trong yêu cầu ủy quyền và token.
- **Redirect URI:** địa chỉ nhận kết quả sau khi người dùng hoàn tất hoặc từ chối yêu cầu. Authorization server cần so khớp URI với giá trị đã đăng ký theo quy tắc chặt chẽ; wildcard hoặc kiểm tra lỏng có thể mở đường cho việc đánh cắp authorization code.
- **Loại client và phương thức xác thực:** cho biết client là public hay confidential và cách xác thực tại token endpoint nếu có.
- **Grant type/response type được phép:** giới hạn các luồng mà client được sử dụng.
- **Scope được phép yêu cầu:** xác định nhóm quyền mà client có thể đề nghị.
- **Thông tin khóa hoặc chứng thư:** dùng với phương thức xác thực dựa trên khóa công khai hoặc mutual TLS.

Đăng ký client không đồng nghĩa với việc client đã được cấp quyền truy cập mọi tài nguyên. Client chỉ có thể yêu cầu các scope được chính sách cho phép; authorization server còn xét người dùng, consent, quan hệ giữa client và tài nguyên, cũng như chính sách của tổ chức.

### Scope là yêu cầu về quyền

`scope` mô tả quyền client muốn có. Ví dụ, `calendar.read` có thể biểu thị quyền đọc lịch và `files.write` có thể biểu thị quyền ghi tệp. Tên scope cụ thể do hệ thống định nghĩa; client và authorization server cần thống nhất ý nghĩa của chúng.

Trong OIDC, scope `openid` yêu cầu xử lý xác thực OIDC. Các scope như `profile` và `email` yêu cầu một số nhóm thông tin hồ sơ. Những scope này không tự động thay thế quyền truy cập API. Client nên yêu cầu quyền tối thiểu cần thiết, giải thích rõ mục đích và kiểm tra quyền thực tế được cấp trong phản hồi. Nếu authorization server cấp ít quyền hơn yêu cầu ban đầu, client phải xử lý theo phạm vi đã được cấp.

## 4. Client thực hiện Authorization Code Flow với PKCE

Đối với ứng dụng có người dùng tương tác, Authorization Code Flow kết hợp PKCE là lựa chọn phù hợp cho cả public client và confidential client. PKCE đặc biệt quan trọng với public client vì ứng dụng không thể bảo vệ client secret. Nó cũng tăng khả năng chống đánh cắp và sử dụng lại authorization code trong các luồng phù hợp.

Trước khi chuyển hướng, client tạo các giá trị riêng cho yêu cầu:

- `state`: giá trị ngẫu nhiên để liên kết phản hồi với yêu cầu đã khởi tạo và chống giả mạo yêu cầu trong luồng chuyển hướng.
- `code_verifier`: chuỗi ngẫu nhiên do client giữ lại để dùng khi đổi code.
- `code_challenge`: giá trị dẫn xuất từ verifier, thường dùng phương pháp `S256`, được gửi trong yêu cầu ủy quyền.
- `nonce`: giá trị do client tạo khi dùng OIDC, để liên kết ID token nhận được với yêu cầu xác thực ban đầu và giảm nguy cơ phát lại token.

Ví dụ rút gọn về yêu cầu ủy quyền:

```http
GET /authorize?
  response_type=code&
  client_id=web-portal&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Đây là ví dụ minh họa các tham số; trong HTTP thực tế chúng thường nằm trên một dòng URL được mã hóa đúng cách. Client lưu `state`, `nonce` và `code_verifier` gắn với phiên hoặc giao dịch đang chờ. Không đưa verifier vào URL hay gửi verifier cho resource server.

Sau khi người dùng xác thực và hoàn tất consent, authorization server chuyển hướng về redirect URI kèm authorization code và `state`. Client kiểm tra `state` khớp với giao dịch đang chờ, xử lý lỗi nếu người dùng từ chối, rồi gửi code cùng `code_verifier` đến token endpoint. Confidential client còn xác thực chính nó theo phương thức đã đăng ký. Authorization server kiểm tra code, redirect URI và PKCE trước khi phát hành token.

Authorization code có thời hạn ngắn và chỉ được sử dụng một lần. Client phải bảo vệ callback, tránh ghi code hoặc token vào log, không chấp nhận phản hồi đến từ giao dịch không tồn tại và xử lý lỗi một cách an toàn. `state`, PKCE và `nonce` có mục đích khác nhau: `state` liên kết phản hồi với yêu cầu, PKCE bảo vệ việc đổi code, còn `nonce` ràng buộc ID token OIDC với yêu cầu xác thực.

## 5. Client quản lý access token và ID token đúng mục đích

Hai token thường xuất hiện khi ứng dụng dùng OIDC:

| Token | Dùng để làm gì? | Bên nhận dự kiến | Client cần lưu ý |
|---|---|---|---|
| Access token | Cho phép truy cập API trong phạm vi được cấp. | Resource server được token nhắm đến. | Gửi token đến API qua TLS, thường trong header `Authorization: Bearer`. Không giả định token luôn là JWT hoặc có thể tự xác minh chỉ bằng cách giải mã. |
| ID token | Mang thông tin về kết quả xác thực và danh tính người dùng theo OIDC. | OIDC client có `client_id` tương ứng trong claim audience. | Xác minh chữ ký và các claim theo OIDC trước khi tạo phiên đăng nhập; không dùng ID token làm thông tin xác thực để gọi API. |

ID token thường là JWT có chữ ký. Client phải kiểm tra token đến từ issuer đáng tin cậy, chữ ký hợp lệ theo khóa công khai đã công bố, `iss` đúng, `aud` chứa client ID, `exp` còn hiệu lực và `nonce` khớp với yêu cầu ban đầu nếu đã gửi nonce. Tùy trường hợp, client còn cần kiểm tra `azp`, `iat`, `auth_time` và các điều kiện được yêu cầu. Chỉ giải mã phần payload không chứng minh token hợp lệ.

Access token có thể là chuỗi opaque hoặc JWT. Resource server chịu trách nhiệm xác minh access token theo cơ chế của hệ thống, chẳng hạn kiểm tra chữ ký và claim, introspection hoặc cơ chế tương đương. Resource server cần kiểm tra issuer, audience, thời hạn, trạng thái token nếu áp dụng và quyền cần thiết cho endpoint. Client không được coi một access token là hợp lệ chỉ vì nó có cấu trúc giống JWT.

Không hoán đổi mục đích hai token: ID token chứng minh thông tin xác thực dành cho client; access token cho phép gọi tài nguyên được bảo vệ. Một API nên từ chối ID token được gửi thay access token, vì audience và mục đích của hai loại token khác nhau. Tương tự, client không nên dùng access token như bằng chứng đăng nhập nếu giao thức không định nghĩa cách đó.

Client cần bảo vệ token khỏi lộ qua log, URL, analytics, crash report hoặc mã chạy không đáng tin cậy. Ứng dụng trình duyệt cần cân nhắc rủi ro mã JavaScript bị chèn (XSS) khi lưu token. Giữ token ngắn hạn trong bộ nhớ hoặc dùng BFF để token ở phía máy chủ có thể giảm một số rủi ro; lựa chọn cụ thể phải phù hợp kiến trúc và mô hình đe dọa. Không có cách lưu trữ phía client nào thay thế được việc ngăn XSS và giới hạn quyền token.

## 6. Các kiểu ứng dụng và luồng sử dụng phổ biến

### Ứng dụng web có backend

Backend là confidential client vì chạy trong hạ tầng do đơn vị vận hành kiểm soát. Người dùng mở trình duyệt, được chuyển đến authorization server, rồi quay lại callback của ứng dụng. Backend kiểm tra `state`, đổi authorization code tại token endpoint và giữ token ở phía máy chủ. Sau khi xác minh kết quả OIDC, ứng dụng có thể tạo phiên riêng cho người dùng bằng cookie bảo mật. Khi cần gọi API, backend gửi access token đến resource server.

Phiên ứng dụng, phiên đăng nhập tại authorization server và thời hạn token là ba trạng thái liên quan nhưng không đồng nhất. Xóa cookie ứng dụng không nhất thiết đăng xuất người dùng khỏi authorization server hoặc thu hồi token đã phát hành. Hệ thống cần xác định rõ hành vi đăng xuất, hết hạn và thu hồi theo yêu cầu bảo mật.

### SPA chạy trong trình duyệt

SPA là public client vì mã chạy trong trình duyệt có thể được người dùng kiểm tra. SPA dùng Authorization Code Flow với PKCE, không nhúng client secret. Redirect URI phải được đăng ký và kiểm soát chặt. Ứng dụng kiểm tra `state`, đổi code bằng verifier, xác minh ID token nếu dùng OIDC và gửi access token đến đúng API.

Token lưu trong bộ nhớ có thể mất khi tải lại trang; token lưu bền vững thuận tiện hơn nhưng tăng hậu quả nếu XSS xảy ra. Với ứng dụng có yêu cầu bảo vệ cao, BFF giúp giữ access token và refresh token ở backend, còn trình duyệt dùng phiên cookie. Dù chọn kiến trúc nào, ứng dụng vẫn phải chống XSS, bảo vệ cookie và giới hạn scope.

### Ứng dụng mobile hoặc desktop

Ứng dụng được cài trên thiết bị người dùng là public client. Ứng dụng nên mở trang xác thực bằng user-agent bên ngoài hoặc trình duyệt hệ thống theo hướng dẫn nền tảng, rồi nhận callback qua redirect URI phù hợp đã đăng ký. Authorization Code Flow với PKCE bảo vệ code trong quá trình chuyển hướng. Không nhúng client secret hoặc khóa riêng dùng chung trong gói cài đặt. Cần bảo vệ dữ liệu phiên bằng kho lưu trữ an toàn của hệ điều hành khi phù hợp và xử lý callback để ứng dụng khác không thể giả mạo phản hồi.

### Giao tiếp giữa dịch vụ

Khi một dịch vụ gọi API bằng danh tính của chính nó, client có thể dùng Client Credentials Grant. Không có người dùng cuối tham gia vào yêu cầu đó, vì vậy không có consent tương tác hay ID token đại diện người dùng. Authorization server cấp access token theo quyền của service account hoặc danh tính workload; resource server kiểm tra quyền trước khi phục vụ. Mỗi dịch vụ nên có danh tính riêng, scope tối thiểu và thông tin xác thực có thể luân chuyển hoặc thu hồi. Không dùng chung một client secret rộng quyền cho nhiều dịch vụ.

## 7. Consent và ranh giới trách nhiệm

Consent là quyết định cho phép client truy cập một nhóm dữ liệu hoặc thực hiện một nhóm hành động. Authorization server có thể hiển thị màn hình consent, ghi nhận lựa chọn trước đó hoặc áp dụng chính sách cấp quyền sẵn có. Việc người dùng đăng nhập thành công không có nghĩa họ đã đồng ý mọi scope. Client phải hiển thị mục đích hợp lý, yêu cầu ít quyền nhất và xử lý trường hợp bị từ chối hoặc chỉ được cấp một phần quyền.

| Thành phần | Phải chịu trách nhiệm | Không nên giả định |
|---|---|---|
| Client | Khởi tạo luồng đúng, bảo vệ `state`/verifier/nonce, xử lý callback, bảo vệ token và chỉ yêu cầu scope cần thiết. | Có thể tự cấp quyền, tự xác nhận access token hợp lệ hoặc dùng ID token gọi API. |
| Authorization server / OP | Xác thực người dùng theo chính sách, kiểm tra client và redirect URI, xử lý consent, phát hành token đúng audience và scope. | Mọi client đều có thể giữ secret hoặc mọi yêu cầu đều được chấp thuận. |
| Resource server | Xác minh access token, kiểm tra audience và quyền trên từng tài nguyên hoặc hành động. | Chỉ cần tin client vì client đã đăng nhập người dùng. |
| Người dùng / resource owner | Quyết định cấp quyền khi consent được yêu cầu và quản lý quyền truy cập theo cơ chế được cung cấp. | Đăng nhập đồng nghĩa với việc cấp mọi quyền mà ứng dụng yêu cầu. |

Ranh giới này vẫn quan trọng khi một sản phẩm gộp nhiều vai trò vào cùng một dịch vụ. Ví dụ, một backend vừa là OAuth client khi gọi dịch vụ bên ngoài, vừa là resource server khi cung cấp API cho ứng dụng khác. Mỗi giao tiếp cần được đánh giá theo vai trò đang thực hiện, token đang nhận và tài nguyên đang bảo vệ.

## 8. Những lỗi thiết kế thường gặp

- **Nhúng client secret trong ứng dụng public:** bất kỳ ai lấy được ứng dụng đều có thể trích xuất secret. Hãy đăng ký đúng loại public client và dùng PKCE.
- **Cho phép redirect URI quá rộng:** kẻ tấn công có thể chuyển code hoặc phản hồi đến địa chỉ ngoài dự kiến. Hãy so khớp URI đã đăng ký một cách nghiêm ngặt và kiểm soát callback.
- **Bỏ qua `state`, PKCE hoặc `nonce`:** mỗi cơ chế bảo vệ một ranh giới khác nhau. Hãy tạo giá trị ngẫu nhiên cho từng giao dịch, lưu an toàn và kiểm tra khi nhận phản hồi.
- **Dùng ID token gọi API:** ID token dành cho client, còn API cần access token có audience phù hợp. Resource server phải từ chối token sai mục đích.
- **Tin nội dung JWT sau khi giải mã:** giải mã không kiểm tra chữ ký, issuer, audience hay thời hạn. Mỗi bên phải xác minh token theo vai trò và giao thức của mình.
- **Yêu cầu scope quá rộng:** quyền dư thừa làm tăng thiệt hại nếu token hoặc client bị xâm phạm. Chỉ yêu cầu và cấp quyền tối thiểu.
- **Coi đăng xuất ứng dụng là thu hồi token:** cookie phiên, phiên tại OP và token có vòng đời riêng. Thiết kế rõ quy trình hết hạn, đăng xuất và thu hồi.

## 9. Checklist khi thiết kế một client

Trước khi đưa ứng dụng vào sử dụng, hãy xác định:

1. Ứng dụng chạy ở đâu, ai kiểm soát môi trường chạy và nó là public hay confidential client?
2. Client cần truy cập API nào, với scope tối thiểu nào và token phải có audience nào?
3. Redirect URI nào được đăng ký, callback được bảo vệ ra sao và `state` được kiểm tra thế nào?
4. Authorization Code Flow có PKCE `S256` được sử dụng không? Nếu là OIDC, `nonce` và các claim của ID token có được xác minh không?
5. Secret, private key, access token và refresh token được lưu, luân chuyển, ghi log và thu hồi như thế nào?
6. Resource server có tự xác minh access token và quyền cho từng yêu cầu không?
7. Hành vi khi người dùng từ chối consent, quyền bị thu hẹp, token hết hạn hoặc phiên đăng nhập kết thúc đã được xử lý chưa?

Khi trả lời được các câu hỏi này, nhóm phát triển có thể xác định rõ client đang đại diện cho ai, đang yêu cầu quyền gì, token được gửi đến đâu và thành phần nào chịu trách nhiệm kiểm tra quyền. Đó là nền tảng để triển khai OAuth 2.0 và OIDC an toàn trên web, mobile, desktop và hệ thống dịch vụ.
