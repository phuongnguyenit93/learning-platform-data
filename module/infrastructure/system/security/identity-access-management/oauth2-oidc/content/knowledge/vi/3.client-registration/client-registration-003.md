# Client ID khác client secret

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vai trò của `client_id` và `client_secret` trong OAuth 2.0/OpenID Connect (OIDC), phân biệt định danh client với thông tin xác thực client, nhận biết public client và confidential client, lựa chọn cách xác thực phù hợp khi đăng ký ứng dụng, và bảo vệ hoặc luân chuyển bí mật client đúng cách.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cũng như phòng vệ cho ứng dụng web, mobile và dịch vụ. Các khái niệm trong bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Hai giá trị có mục đích khác nhau

Khi đăng ký một ứng dụng với authorization server hoặc OpenID Provider (OP), ứng dụng thường nhận được một định danh client và có thể nhận thêm thông tin xác thực client. Hai giá trị thường gặp là:

- **Client ID (`client_id`):** tên định danh mà authorization server dùng để nhận biết ứng dụng đã đăng ký. Giá trị này thường xuất hiện trong authorization request và có thể được nhìn thấy ở trình duyệt hoặc trong cấu hình ứng dụng.
- **Client secret (`client_secret`):** một bí mật dùng để xác thực client trong những trường hợp client có khả năng giữ bí mật. Ai có được secret có thể giả mạo client trong các giao dịch mà authorization server chấp nhận secret đó.

Có thể hình dung `client_id` giống tên tài khoản dùng để nói “tôi là ứng dụng nào”, còn `client_secret` giống một thông tin xác thực để chứng minh client đang kiểm soát thông tin được cấp. Biết tên định danh không chứng minh người gửi là ứng dụng hợp lệ. Client ID không phải mật khẩu, không cần được giữ bí mật và không tự cấp quyền truy cập tài nguyên.

| Thuộc tính | Client ID | Client secret |
|---|---|---|
| Vai trò | Định danh client đã đăng ký. | Xác thực client khi phương thức đăng ký yêu cầu. |
| Có thể công khai? | Thông thường có. | Không; phải được giữ bí mật. |
| Xuất hiện ở đâu? | Thường có trong authorization request và metadata của client. | Thường được gửi trong giao tiếp xác thực client đến token endpoint hoặc endpoint khác có yêu cầu xác thực. |
| Ai có thể sử dụng? | Có thể được biết bởi người dùng và các thành phần nhìn thấy yêu cầu. | Chỉ thành phần đáng tin cậy được phép quản lý bí mật của confidential client. |
| Nếu bị lộ | Kẻ tấn công biết định danh ứng dụng, nhưng chỉ riêng giá trị này thường không đủ để chứng minh quyền kiểm soát client. | Kẻ tấn công có thể giả mạo client trong phạm vi server chấp nhận secret đó; cần đánh giá và xử lý như sự cố lộ thông tin xác thực. |

Ví dụ một authorization request có thể chứa `client_id`:

```http
GET /authorize?response_type=code
    &client_id=calendar-web-client
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=RANDOM_STATE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

Đây là yêu cầu minh họa: `client_id` cho authorization server biết cấu hình client nào đang được sử dụng. Không đưa `client_secret` vào URL hoặc authorization request đi qua trình duyệt.

## Vì sao không thể dùng Client ID thay cho Client Secret?

Client ID thường được phân phối đến nhiều nơi: mã JavaScript của SPA, ứng dụng mobile, URL điều hướng, cấu hình công khai hoặc log request. Nếu authorization server coi Client ID là bí mật, bất kỳ ai quan sát được một yêu cầu đăng nhập cũng có thể lấy định danh đó. Vì vậy, Client ID chỉ nhận diện client, không chứng minh người gửi có quyền kiểm soát client.

Client secret là thông tin xác thực. Khi confidential client gửi yêu cầu đến token endpoint, authorization server có thể yêu cầu client chứng minh danh tính bằng secret hoặc phương thức mạnh hơn đã đăng ký. Việc kiểm tra này giúp phân biệt backend hợp lệ với bên chỉ biết `client_id`.

Tuy nhiên, client secret không phải cơ chế bảo vệ mọi luồng OAuth. Nó chỉ phù hợp nếu client có môi trường đáng tin cậy để lưu giữ bí mật. Nếu đặt secret trong ứng dụng mà người dùng có thể tải về hoặc phân tích, secret sớm muộn cũng có thể bị trích xuất.

## Public client và confidential client

OAuth 2.0 phân biệt client dựa trên khả năng giữ bí mật thông tin xác thực trong môi trường triển khai:

### Confidential client

Confidential client có môi trường phía máy chủ hoặc môi trường được kiểm soát đủ để giữ thông tin xác thực client ngoài tầm truy cập của người dùng cuối. Ví dụ thường gặp là ứng dụng web có backend hoặc dịch vụ chạy trong hạ tầng do tổ chức quản lý.

Một confidential client có thể được cấp `client_id` và `client_secret`. Backend lưu secret trong secret manager hoặc kho bí mật phù hợp, sau đó dùng nó khi xác thực với token endpoint theo phương thức đã đăng ký. Việc secret có tồn tại trong một tệp cấu hình trên máy chủ không tự động làm client an toàn; quyền đọc tệp, quyền truy cập máy chủ, quy trình triển khai, log và bản sao lưu đều phải được kiểm soát.

### Public client

Public client chạy trong môi trường mà ứng dụng không thể giữ bí mật lâu dài trước người sử dụng hoặc bên có quyền kiểm soát thiết bị. Ví dụ:

- Ứng dụng một trang (SPA), nơi mã JavaScript được tải xuống trình duyệt.
- Ứng dụng mobile được cài trên thiết bị người dùng.
- Ứng dụng desktop được phân phối cho nhiều máy tính cá nhân.

Public client có `client_id` để xác định ứng dụng, nhưng không thể dựa vào một `client_secret` được nhúng trong mã hoặc gói cài đặt. Người dùng có thể xem bundle JavaScript, giải nén gói ứng dụng, phân tích binary, theo dõi bộ nhớ hoặc trích xuất cấu hình. Obfuscation, mã hóa secret trong ứng dụng hay đổi tên biến không biến một bí mật có thể phân phối thành bí mật an toàn.

Public client nên dùng Authorization Code Flow với PKCE. PKCE bảo vệ authorization code bằng cách ràng buộc việc đổi code với `code_verifier` do client tạo ở đầu luồng. PKCE không biến public client thành confidential client và không thay thế mọi biện pháp bảo vệ khác, nhưng nó giảm nguy cơ code bị đánh cắp rồi đổi lấy token.

| Loại client | Ví dụ | Có thể giữ client secret? | Cách tiếp cận phù hợp |
|---|---|---|---|
| Confidential | Web có backend, dịch vụ do tổ chức vận hành | Có, nếu hạ tầng và quy trình lưu trữ được bảo vệ. | Xác thực client theo phương thức đã đăng ký; dùng Authorization Code Flow với PKCE khi phù hợp. |
| Public | SPA, ứng dụng mobile, ứng dụng desktop phân phối cho người dùng | Không thể giữ secret tĩnh an toàn. | Dùng Authorization Code Flow với PKCE; không nhúng secret vào ứng dụng. |

## Client registration lưu những thông tin gì?

Đăng ký client tạo ra một mối quan hệ cấu hình giữa ứng dụng và authorization server/OP. Ngoài `client_id` và thông tin xác thực nếu có, cấu hình thường gồm:

- **Client type:** public hay confidential, phản ánh khả năng giữ bí mật của môi trường chạy.
- **Redirect URI:** các địa chỉ callback được phép nhận phản hồi từ authorization server. Server phải so khớp theo quy tắc đăng ký, không chấp nhận URL tùy ý do client hoặc người dùng gửi vào.
- **Allowed grant types / response types:** các luồng và loại phản hồi mà client được phép sử dụng.
- **Authentication method:** cách confidential client xác thực với token endpoint, ví dụ `client_secret_basic`, `private_key_jwt` hoặc mutual TLS (mTLS), tùy khả năng của server.
- **Allowed scopes và resource/audience:** phạm vi quyền và tài nguyên mà client có thể yêu cầu theo chính sách nhà cung cấp.
- **Thông tin hiển thị:** tên ứng dụng, logo, website, thông tin liên hệ và mô tả dùng trong giao diện consent hoặc quản trị.

Đăng ký có thể được thực hiện thủ công qua cổng quản trị của nhà cung cấp hoặc qua Dynamic Client Registration nếu server hỗ trợ và cho phép. Dù dùng cách nào, chỉ nên đăng ký các redirect URI, grant type, scope và phương thức xác thực thực sự cần thiết. Cấu hình client là một phần của ranh giới bảo mật: sai redirect URI hoặc cho phép quá nhiều luồng có thể tạo cơ hội cho tấn công.

## Client secret được sử dụng ở đâu?

Với confidential client dùng shared secret, client thường xác thực ở token endpoint khi đổi authorization code hoặc thực hiện một grant cần client authentication. Một phương thức thường gặp là `client_secret_basic`, trong đó client gửi thông tin xác thực bằng HTTP Basic Authentication qua HTTPS:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=PKCE_VERIFIER
```

Các giá trị trong ví dụ chỉ là placeholder. Trong `client_secret_basic`, phần thông tin xác thực được tạo từ Client ID và Client Secret theo quy tắc HTTP Basic. Base64 chỉ là cách mã hóa biểu diễn, không phải mã hóa bảo mật; HTTPS vẫn bắt buộc để bảo vệ dữ liệu trên đường truyền. Một số nhà cung cấp hỗ trợ `client_secret_post`, gửi thông tin xác thực trong phần thân request, nhưng client phải tuân theo phương thức đã đăng ký và hướng dẫn bảo mật của nhà cung cấp.

Các lựa chọn xác thực client khác có thể phù hợp hơn cho hệ thống có yêu cầu bảo mật cao:

- **`private_key_jwt`:** client ký một JWT bằng khóa riêng của mình và gửi assertion để chứng minh quyền kiểm soát khóa. Authorization server xác minh bằng khóa công khai đã đăng ký.
- **Mutual TLS (mTLS):** client chứng minh danh tính bằng chứng thư số trong quá trình thiết lập kết nối TLS; có thể được dùng để xác thực client và/hoặc ràng buộc token với chứng thư theo cấu hình.

Những phương thức này vẫn cần quản lý khóa, chứng thư, thời hạn, luân chuyển và thu hồi. Chúng không loại bỏ nhu cầu bảo vệ thông tin xác thực của client.

## Client ID và Client Secret trong từng luồng

| Tình huống | Client ID | Client secret hoặc phương thức xác thực khác |
|---|---|---|
| Authorization Code Flow qua trình duyệt | Có trong authorization request để server nhận diện client. | Không gửi qua trình duyệt. Confidential client xác thực khi đổi code ở token endpoint; public client dùng PKCE và không có secret. |
| Làm mới access token | Client ID xác định client theo giao thức và cấu hình endpoint. | Confidential client có thể phải xác thực lại. Public client không thể chứng minh danh tính bằng secret nhúng trong ứng dụng. |
| Client Credentials Grant | Client ID xác định ứng dụng/dịch vụ yêu cầu token. | Client phải xác thực bằng phương thức được server hỗ trợ; grant này dành cho confidential client. |
| Gọi resource API | API kiểm tra access token và quyền; client ID không tự cấp quyền gọi API. | Client secret thường không được gửi đến resource API. API xác minh access token theo chính sách của nó. |

Trong Client Credentials Grant, client xin token cho chính ứng dụng hoặc dịch vụ, không đại diện cho người dùng đang tương tác. Ví dụ, một dịch vụ báo cáo cần gọi API nội bộ để lấy số liệu theo quyền của workload. Client ID định danh dịch vụ; client secret hoặc khóa/certificate được dùng để xác thực dịch vụ với authorization server. Không nên dùng grant này để thay thế luồng đăng nhập người dùng.

## Bảo vệ Client Secret trong vòng đời ứng dụng

Client secret cần được quản lý như mật khẩu dịch vụ hoặc khóa truy cập có quyền hạn. Các thực hành quan trọng gồm:

1. **Sinh secret đủ mạnh.** Dùng giá trị ngẫu nhiên có entropy cao do nhà cung cấp hoặc hệ thống quản lý bí mật tạo ra. Không tự đặt secret dễ đoán, dùng chung mật khẩu người dùng hoặc tái sử dụng secret giữa các môi trường.
2. **Lưu trong kho bí mật phù hợp.** Dùng secret manager, vault hoặc cơ chế bảo vệ bí mật của nền tảng. Giới hạn quyền đọc theo nguyên tắc tối thiểu và ghi nhận hoạt động truy cập. Không commit secret vào Git, không nhúng vào mã nguồn, image/container, bundle frontend hay gói cài đặt mobile.
3. **Truyền qua kênh an toàn.** Chỉ gửi secret đến endpoint đúng của authorization server qua HTTPS. Không đưa secret vào URL, query string, thông báo lỗi, trace hoặc log. Tránh truyền secret qua kênh chat hoặc tài liệu không được bảo vệ.
4. **Tách biệt môi trường.** Dùng client registration và secret riêng cho development, staging và production. Nếu một môi trường thử nghiệm bị lộ, kẻ tấn công không thể dùng cùng secret để giả mạo client production.
5. **Luân chuyển có kế hoạch.** Tạo secret mới, triển khai cấu hình để client sử dụng secret mới, xác nhận hoạt động, sau đó thu hồi secret cũ. Nếu nhà cung cấp chỉ cho phép một secret hoạt động tại một thời điểm, cần phối hợp thời điểm chuyển đổi để tránh gián đoạn.
6. **Thu hồi khi có sự cố.** Khi secret bị lộ hoặc có dấu hiệu bị sử dụng trái phép, thu hồi hoặc thay thế ngay theo quy trình sự cố, rà soát token và grant liên quan, kiểm tra log, giới hạn truy cập và đánh giá phạm vi ảnh hưởng.
7. **Theo dõi nhưng không ghi giá trị bí mật.** Có thể ghi nhận client nào xác thực thất bại, thời điểm và nguồn truy cập theo chính sách; tuyệt đối không ghi secret hoặc toàn bộ header Authorization.

Việc đổi client secret không nhất thiết tự động thu hồi mọi access token đã phát hành. Hành vi phụ thuộc authorization server và cách token được xác minh. Nếu nghi ngờ token đã bị đánh cắp, cần đánh giá riêng việc thu hồi token, refresh token, grant và phiên ứng dụng.

## Ví dụ: một ứng dụng lịch và một dịch vụ nền

### Ứng dụng lịch có backend

Một ứng dụng lịch web có backend đăng ký với nhà cung cấp danh tính. Nhà cung cấp cấp `client_id=calendar-web` và một client secret. Trình duyệt của người dùng chỉ nhận URL đăng nhập có `client_id`; secret được lưu trong kho bí mật phía backend. Sau khi người dùng đăng nhập và consent, backend nhận authorization code tại callback, đổi code ở token endpoint bằng PKCE verifier và phương thức xác thực client đã đăng ký. Backend giữ token và dùng access token gọi API lịch.

Nếu ai đó xem mã HTML hoặc URL đăng nhập, họ có thể biết `calendar-web`, nhưng không thể từ đó suy ra secret. Nếu secret xuất hiện trong mã JavaScript gửi xuống trình duyệt, thiết kế đã làm lộ thông tin xác thực và cần xử lý như một sự cố.

### Ứng dụng mobile

Ứng dụng mobile cũng đăng ký một `client_id`, nhưng đây là public client. Mã ứng dụng được phân phối đến thiết bị người dùng, vì vậy không thể giữ một secret dùng chung an toàn. Ứng dụng dùng Authorization Code Flow với PKCE qua trình duyệt hệ thống. Authorization server nhận biết ứng dụng qua Client ID và kiểm tra PKCE khi ứng dụng đổi code.

### Dịch vụ nền

Một dịch vụ tổng hợp dữ liệu chạy trong hạ tầng tổ chức cần gọi API báo cáo mà không có người dùng trực tiếp. Dịch vụ được đăng ký như confidential client và sử dụng Client Credentials Grant. Client ID nhận diện dịch vụ; secret hoặc khóa riêng được bảo vệ trong hạ tầng. Access token được giới hạn audience và scope cho API báo cáo. Khi dịch vụ không còn cần quyền, tổ chức thu hồi thông tin xác thực hoặc quyền cấp cho client theo cơ chế nhà cung cấp hỗ trợ.

## Những hiểu lầm thường gặp

**“Client ID là bí mật vì nó có trong cấu hình OAuth.”** Không đúng. Client ID là định danh và thường xuất hiện công khai trong authorization request. Cần bảo vệ nó khỏi thay đổi cấu hình trái phép, nhưng không xem nó như mật khẩu.

**“Có Client ID và Client Secret thì ứng dụng được quyền truy cập mọi API.”** Không đúng. Xác thực client chỉ chứng minh client theo phương thức đăng ký. Authorization server vẫn áp dụng grant, scope, audience, consent và chính sách cấp quyền; resource server vẫn phải kiểm tra access token.

**“Có thể nhúng client secret vào SPA hoặc ứng dụng mobile nếu làm rối mã.”** Không đúng. Người dùng kiểm soát thiết bị hoặc mã tải xuống có thể trích xuất secret. Các ứng dụng này là public client và nên dùng PKCE.

**“Client secret và access token là cùng một loại bí mật.”** Không đúng. Client secret xác thực confidential client với authorization server. Access token đại diện cho quyền truy cập tài nguyên và được gửi đến resource server. Mỗi loại có mục đích, nơi sử dụng và vòng đời riêng.

**“Đổi client secret là mọi token cũ lập tức mất hiệu lực.”** Không thể mặc định như vậy. Token có thể được kiểm tra độc lập với secret client; cần dùng cơ chế thu hồi token/grant và quản lý phiên theo khả năng của hệ thống.

## Tự kiểm tra

1. Vì sao Client ID có thể xuất hiện trong URL authorize nhưng Client Secret không được gửi qua trình duyệt?
2. Một SPA có thể giữ client secret an toàn không? PKCE bảo vệ bước nào trong luồng Authorization Code?
3. Điều kiện nào khiến một ứng dụng được xem là confidential client?
4. Client secret được dùng ở đâu khi confidential client đổi authorization code?
5. Vì sao xác thực client thành công không đồng nghĩa với việc client được phép gọi mọi API?
6. Khi nghi ngờ client secret bị lộ, cần xử lý những gì ngoài việc thay secret?

Khi thiết kế đăng ký OAuth/OIDC, trước tiên hãy xác định mã chạy ở đâu và ai có thể truy cập môi trường đó. Sau đó chọn loại client, phương thức xác thực và luồng phù hợp; kiểm tra redirect URI, scope và audience; cuối cùng xác định cách lưu, luân chuyển và thu hồi thông tin xác thực. Phân biệt rõ định danh với bí mật giúp tránh một lỗi phổ biến: cố bảo vệ một giá trị công khai trong khi để lộ thông tin xác thực thực sự.
