# Public client và confidential client theo khả năng giữ bí mật

Khi đăng ký một ứng dụng với authorization server trong OAuth 2.0 hoặc OpenID Connect (OIDC), cần xác định ứng dụng là **public client** hay **confidential client**. Phân loại này dựa trên khả năng bảo vệ thông tin xác thực của chính client trong môi trường nó chạy. Một ứng dụng chỉ được xem là confidential khi nó có thể giữ bí mật thông tin xác thực khỏi người dùng cuối và những bên không được phép. Nếu mã ứng dụng hoặc môi trường chạy nằm trong quyền kiểm soát của người dùng, không thể dựa vào một bí mật dùng chung được nhúng trong ứng dụng.

Sự phân biệt này ảnh hưởng trực tiếp đến cách đăng ký client, xác thực tại token endpoint, lưu trữ thông tin xác thực và lựa chọn luồng ủy quyền. OAuth 2.0 là giao thức ủy quyền; OIDC bổ sung xác thực người dùng. Dù ứng dụng dùng OAuth hay OIDC, quy tắc phân loại client vẫn dựa trên ranh giới tin cậy của môi trường chạy, không dựa trên ngôn ngữ lập trình, tên framework hoặc việc ứng dụng đã được đóng gói.

## 1. Hai loại client và tiêu chí phân loại

OAuth 2.0 định nghĩa hai loại client cơ bản:

- **Confidential client:** có khả năng giữ bí mật thông tin xác thực của client. Thường là ứng dụng chạy trên máy chủ hoặc hạ tầng do tổ chức kiểm soát.
- **Public client:** không thể giữ bí mật thông tin xác thực của client một cách đáng tin cậy. Thường là ứng dụng chạy trong trình duyệt hoặc được phân phối đến thiết bị của người dùng.

Hãy đặt câu hỏi: *Ai có thể kiểm tra mã, đọc bộ nhớ, lấy cấu hình hoặc điều khiển môi trường chạy của ứng dụng?* Nếu người dùng cuối có thể lấy được một giá trị bí mật dùng chung từ gói cài đặt, mã JavaScript, cấu hình phía trình duyệt hoặc thiết bị của họ, giá trị đó không thể đóng vai trò client secret đáng tin cậy.

| Tiêu chí | Confidential client | Public client |
|---|---|---|
| Môi trường chạy | Được đơn vị vận hành kiểm soát, ví dụ backend hoặc dịch vụ trong hạ tầng riêng. | Nằm trên trình duyệt hoặc thiết bị do người dùng kiểm soát. |
| Bảo vệ bí mật dùng chung | Có thể lưu và giới hạn quyền truy cập thông tin xác thực. | Không thể bảo vệ một bí mật dùng chung được phân phối cùng ứng dụng. |
| Xác thực tại token endpoint | Có thể xác thực client bằng phương thức đã đăng ký. | Không thể chứng minh danh tính bằng một client secret nhúng trong ứng dụng. |
| Biện pháp quan trọng | Bảo vệ, luân chuyển và thu hồi credential; giới hạn quyền máy chủ. | Dùng Authorization Code Flow với PKCE; không nhúng client secret. |
| Ví dụ | Backend của website, dịch vụ nền, ứng dụng tích hợp chạy trên máy chủ. | SPA chạy trực tiếp trong trình duyệt, ứng dụng mobile hoặc desktop phân phối cho người dùng. |

Phân loại này nói về **khả năng giữ bí mật**, không nói ứng dụng có đáng tin hay không. Public client vẫn có thể là ứng dụng hợp lệ, được nhà cung cấp phát hành và được đăng ký chính thức. Confidential client cũng có thể bị xâm phạm nếu máy chủ cấu hình sai hoặc thông tin xác thực bị lộ.

## 2. Confidential client: ứng dụng có thể bảo vệ credential

Confidential client thường có một thành phần phía máy chủ nằm trong phạm vi quản trị của tổ chức. Ví dụ, người dùng truy cập website bằng trình duyệt, nhưng backend của website mới là OAuth client: backend tạo yêu cầu ủy quyền, nhận callback, đổi authorization code và giữ token để gọi API. Người dùng không tải mã backend hoặc credential của backend về thiết bị của họ.

Một confidential client có thể dùng một hoặc nhiều phương thức xác thực được authorization server hỗ trợ:

- **Client secret:** một giá trị bí mật được cấp riêng cho client. Máy chủ phải lưu trong secret manager hoặc kho credential được bảo vệ, giới hạn quyền đọc và có quy trình luân chuyển.
- **`private_key_jwt`:** client dùng khóa riêng để ký một assertion xác thực; authorization server xác minh bằng khóa công khai đã đăng ký. Khóa riêng cần được bảo vệ và thay thế có kiểm soát.
- **Mutual TLS (mTLS):** client chứng minh quyền sở hữu chứng thư trong kết nối TLS. Chứng thư và khóa riêng phải được quản lý theo vòng đời, bao gồm cấp phát, gia hạn và thu hồi.

Tên phương thức và mức hỗ trợ tùy thuộc authorization server. Không nên tự chọn một phương thức chỉ vì nó có vẻ mạnh hơn; cần đăng ký đúng phương thức, cấu hình hai phía nhất quán và vận hành được vòng đời credential.

Ví dụ cấu hình ở mức khái niệm:

```yaml
client:
  client_id: orders-backend
  client_type: confidential
  token_endpoint_auth_method: private_key_jwt
  redirect_uris:
    - https://orders.example.com/oidc/callback
  allowed_scopes:
    - openid
    - profile
    - orders.read
```

Đây là ví dụ mô tả metadata, không phải cấu hình chuẩn có thể áp dụng trực tiếp cho mọi nhà cung cấp. Khóa riêng tương ứng không nằm trong file cấu hình công khai; ứng dụng lấy khóa từ hệ thống quản lý khóa phù hợp.

Khả năng giữ bí mật phải được duy trì trong vận hành. Nếu credential xuất hiện trong log, mã nguồn, ảnh container công khai, bản sao lưu không được bảo vệ hoặc pipeline triển khai có quyền truy cập quá rộng, ranh giới confidential đã bị suy yếu. Khi nghi ngờ credential bị lộ, cần thu hồi hoặc xoay vòng, kiểm tra dấu vết sử dụng và đánh giá token đã phát hành theo chính sách hệ thống.

## 3. Public client: ứng dụng không thể giữ bí mật dùng chung

Public client thường chạy ở nơi người dùng có quyền kiểm soát. Việc đóng gói mã, mã hóa chuỗi, làm rối mã (obfuscation) hoặc ký ứng dụng không tạo ra một vùng bí mật mà người dùng không thể kiểm tra. Những kỹ thuật đó có thể tăng chi phí phân tích, nhưng không biến credential được phân phối đến mọi bản cài đặt thành bí mật.

Các trường hợp phổ biến:

- **Single-page application (SPA):** mã JavaScript chạy trong trình duyệt và có thể được tải xuống, kiểm tra hoặc thay đổi bởi người dùng. Nếu SPA gọi authorization server trực tiếp, nó là public client.
- **Ứng dụng mobile:** gói cài đặt được phân phối đến thiết bị người dùng. Người dùng có thể phân tích gói ứng dụng, quan sát bộ nhớ hoặc kiểm soát thiết bị, vì vậy không thể giữ một client secret dùng chung.
- **Ứng dụng desktop:** chương trình cài trên máy người dùng cũng nằm ngoài ranh giới kiểm soát tuyệt đối của nhà phát triển. Một secret nhúng trong file thực thi có thể bị trích xuất.

Public client vẫn có `client_id` để authorization server nhận biết bản đăng ký đang gửi yêu cầu. `client_id` là định danh, không phải mật khẩu và không cần giữ bí mật. Không được nhầm việc gửi `client_id` với việc đã xác thực mạnh danh tính của client.

Public client dùng Authorization Code Flow với **Proof Key for Code Exchange (PKCE)**. Ứng dụng tạo `code_verifier` ngẫu nhiên, gửi `code_challenge` tương ứng trong yêu cầu ủy quyền và dùng verifier khi đổi authorization code. Authorization server chỉ đổi code nếu phép kiểm tra PKCE thành công. Với ứng dụng native, nên thực hiện đăng nhập qua trình duyệt hệ thống hoặc user-agent bên ngoài theo hướng dẫn OAuth cho native apps, thay vì nhúng trang đăng nhập trong webview do ứng dụng tự kiểm soát.

Ví dụ yêu cầu ủy quyền rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-app&
  redirect_uri=com.example.app%3A%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Ví dụ này minh họa một public client dùng PKCE với phương thức `S256`; URL thực tế cần được mã hóa và gửi theo đúng quy định của authorization server. Ứng dụng phải giữ `code_verifier` gắn với giao dịch đang chờ và không đưa verifier vào URL.

PKCE không phải client secret. Nó là bằng chứng rằng bên đổi authorization code nắm giữ verifier của giao dịch đã khởi tạo. Cơ chế này giảm nguy cơ kẻ khác lấy được code rồi đổi code thành token, nhưng không thay thế việc kiểm tra `state`, bảo vệ redirect URI, chống XSS hoặc bảo vệ token sau khi nhận được. Nên dùng `S256`; không dùng `plain` khi có thể dùng `S256`.

## 4. Phân loại theo kiến trúc triển khai

Tên sản phẩm có thể gây nhầm lẫn vì một ứng dụng thường gồm nhiều thành phần. Hãy phân loại đúng thành phần thực sự giao tiếp với authorization server.

| Kiến trúc | Thành phần đóng vai trò OAuth/OIDC client | Phân loại thường gặp | Lý do |
|---|---|---|---|
| Website có backend | Backend nhận callback và đổi code | Confidential | Backend chạy trong hạ tầng do tổ chức kiểm soát và bảo vệ credential. |
| SPA gọi authorization server trực tiếp | Mã JavaScript trong trình duyệt | Public | Mã và dữ liệu chạy có thể bị người dùng kiểm tra. |
| Mobile hoặc desktop cài trên thiết bị người dùng | Ứng dụng trên thiết bị | Public | Gói cài đặt và môi trường chạy không thể giữ secret dùng chung. |
| Dịch vụ nền gọi API bằng danh tính riêng | Tiến trình dịch vụ trên máy chủ | Confidential | Dịch vụ có thể giữ credential hoặc khóa riêng trong hạ tầng được kiểm soát. |
| SPA sử dụng Backend for Frontend (BFF) | BFF phía máy chủ | Confidential đối với BFF | BFF giữ token và credential; trình duyệt trao đổi với BFF qua phiên ứng dụng. |

Với mô hình BFF, trình duyệt vẫn là user-agent và có thể có mã giao diện, nhưng backend mới là thành phần OAuth client nếu nó thực hiện luồng với authorization server. BFF cần bảo vệ phiên cookie, chống CSRF, kiểm tra nguồn yêu cầu và giới hạn những API mà trình duyệt được phép gọi. Không nên chuyển access token hoặc refresh token về trình duyệt chỉ để đơn giản hóa giao tiếp.

Một hệ thống có thể có nhiều client đăng ký: một client cho website backend, một client cho SPA, một client cho ứng dụng mobile và các client riêng cho từng dịch vụ. Không dùng chung một đăng ký hoặc credential cho các môi trường có ranh giới tin cậy khác nhau, vì điều đó làm khó giới hạn quyền, luân chuyển credential và điều tra sự cố.

## 5. Xác thực client khác với xác thực người dùng

Hai khái niệm này trả lời hai câu hỏi khác nhau:

- **Xác thực client:** thành phần đang gọi token endpoint có chứng minh được nó là client đã đăng ký hay không? Confidential client có thể dùng client secret, chữ ký bằng khóa riêng hoặc mTLS. Public client không thể dùng secret nhúng để chứng minh quyền sở hữu một bí mật.
- **Xác thực người dùng:** người đang sử dụng ứng dụng là ai? Authorization server thực hiện bước này theo chính sách đăng nhập. OIDC cung cấp ID token để client nhận và xác minh kết quả xác thực.

Một người dùng đăng nhập thành công không tự động chứng minh backend đang gọi token endpoint là client hợp lệ. Ngược lại, confidential client xác thực thành công cũng không chứng minh người dùng đã đăng nhập hoặc đã đồng ý cấp quyền. Authorization server xử lý hai lớp kiểm tra này theo vai trò và luồng tương ứng.

Sau khi token được phát hành, resource server vẫn phải xác minh access token và quyền truy cập. Việc client đã được đăng ký hoặc xác thực tại token endpoint không cho phép resource server bỏ qua việc kiểm tra token, audience, thời hạn và scope.

## 6. Đăng ký client với authorization server

Khi tạo một client registration, cần khai báo thông tin phù hợp với loại client và kiến trúc thực tế. Tùy nhà cung cấp, các trường có thể được đặt tên khác nhau, nhưng những quyết định chính thường gồm:

1. **Client ID và loại client:** định danh duy nhất và loại public/confidential.
2. **Redirect URI:** chỉ đăng ký địa chỉ callback cần dùng. Với web backend, dùng HTTPS và đối chiếu URI chính xác. Với native app, chọn cơ chế redirect phù hợp nền tảng, chẳng hạn claimed HTTPS link hoặc private-use URI scheme theo hướng dẫn nền tảng.
3. **Grant type và response type:** chỉ bật luồng ứng dụng cần. Ứng dụng tương tác thường dùng Authorization Code Flow; dịch vụ gọi API bằng danh tính của chính nó có thể dùng Client Credentials Grant nếu là confidential client.
4. **Token endpoint authentication method:** confidential client khai báo phương thức xác thực thực tế sẽ dùng. Public client không cấu hình một secret nhúng làm phương thức xác thực; metadata thường dùng giá trị `none` nếu authorization server hỗ trợ.
5. **Scope và API được phép:** giới hạn quyền có thể yêu cầu và tài nguyên mà client cần truy cập.
6. **Thông tin khóa hoặc chứng thư:** nếu dùng `private_key_jwt` hoặc mTLS, đăng ký khóa công khai/chứng thư theo cơ chế của authorization server.
7. **Thông tin vận hành:** tên ứng dụng, chủ sở hữu, môi trường, URI hỗ trợ và chính sách liên hệ khi có sự cố nếu hệ thống yêu cầu.

Không bật mọi grant type hoặc scope theo mặc định. Ví dụ, một ứng dụng mobile tương tác với người dùng thường không cần Client Credentials Grant; một dịch vụ nền không cần yêu cầu `openid` chỉ để gọi API bằng danh tính của chính nó. Quyền cần thiết phụ thuộc vào mục đích của client và chính sách tài nguyên.

## 7. Vòng đời credential của confidential client

Credential của confidential client cần được quản lý như tài sản bảo mật:

- **Cấp phát riêng:** mỗi client và mỗi môi trường (development, staging, production) có credential riêng. Tránh chia sẻ cùng một secret giữa nhiều ứng dụng hoặc môi trường.
- **Lưu trữ an toàn:** dùng secret manager, hệ thống quản lý khóa hoặc kho credential có kiểm soát truy cập. Không commit secret vào repository, không ghi secret vào log và không đưa vào tài liệu triển khai công khai.
- **Giới hạn quyền:** chỉ workload và người vận hành cần thiết mới được đọc hoặc sử dụng credential. Theo dõi truy cập và cảnh báo hoạt động bất thường.
- **Luân chuyển:** hỗ trợ thay credential mà không làm gián đoạn dịch vụ ngoài dự kiến. Khi có thể, triển khai giai đoạn chấp nhận khóa cũ và khóa mới trong thời gian ngắn, sau đó thu hồi khóa cũ.
- **Thu hồi khi có sự cố:** vô hiệu hóa credential bị lộ, đánh giá token và phiên liên quan, xem log để xác định phạm vi ảnh hưởng, rồi cấp credential mới.
- **Kiểm thử khôi phục:** bảo đảm quy trình thay khóa, hết hạn chứng thư và sự cố secret manager có thể được vận hành an toàn.

Không có một thời hạn luân chuyển cố định phù hợp với mọi hệ thống. Tần suất nên dựa trên chính sách tổ chức, mức độ nhạy cảm, khả năng phát hiện lộ lọt và khả năng tự động hóa. Khóa bất đối xứng hoặc mTLS có thể giảm một số rủi ro so với secret dùng chung, nhưng vẫn cần bảo vệ khóa riêng và quản lý vòng đời chứng thư.

## 8. Những cách hiểu sai cần tránh

- **“Ứng dụng đã ký nên secret trong đó an toàn.”** Chữ ký giúp xác minh nguồn gốc và tính toàn vẹn gói cài đặt; nó không ngăn chủ thiết bị phân tích nội dung ứng dụng.
- **“Client ID là credential bí mật.”** Client ID là định danh công khai. Bảo vệ client ID không thay thế xác thực client.
- **“Có thể dùng chung một client secret cho mọi bản cài mobile.”** Một người dùng trích xuất được secret có thể chia sẻ nó cho người khác. Public client không được dựa vào bí mật dùng chung.
- **“Mã hóa hoặc obfuscate secret là đủ.”** Ứng dụng cần giải mã hoặc sử dụng giá trị đó khi chạy, vì vậy người kiểm soát thiết bị vẫn có thể tìm cách lấy nó.
- **“Mọi ứng dụng web đều là confidential client.”** SPA chạy trực tiếp trong trình duyệt là public client. Backend của website có thể là confidential client.
- **“PKCE biến public client thành confidential client.”** PKCE bảo vệ authorization code; nó không tạo ra khả năng giữ bí mật credential lâu dài.
- **“Confidential client không cần PKCE.”** PKCE vẫn là lớp bảo vệ hữu ích cho Authorization Code Flow, kể cả khi client có xác thực tại token endpoint.
- **“Đăng ký client là đã cấp mọi quyền.”** Client registration xác định danh tính và giới hạn yêu cầu; authorization server vẫn xét scope, consent, người dùng và chính sách cấp quyền.

## 9. Checklist chọn loại và đăng ký client

Trước khi hoàn tất đăng ký, hãy xác nhận:

1. Thành phần nào thực sự giao tiếp với authorization server và nó chạy ở môi trường nào?
2. Người dùng cuối có thể lấy mã, bộ nhớ hoặc cấu hình chứa credential của thành phần đó không?
3. Nếu là public client, ứng dụng đã bỏ client secret nhúng và dùng Authorization Code Flow với PKCE `S256` chưa?
4. Nếu là confidential client, phương thức xác thực tại token endpoint có phù hợp và credential có được lưu, giới hạn quyền, luân chuyển và thu hồi an toàn không?
5. Redirect URI, grant type, response type, scope và audience có được giới hạn đúng nhu cầu không?
6. Mỗi ứng dụng và môi trường đã có client registration riêng khi cần thiết chưa?
7. Hệ thống đã phân biệt xác thực client, xác thực người dùng và kiểm tra quyền tại resource server chưa?

Việc chọn đúng public hoặc confidential client bắt đầu từ ranh giới kiểm soát của môi trường chạy. Khi phân loại chính xác, nhóm phát triển có thể chọn cách xác thực client phù hợp, bảo vệ credential đúng chỗ và thiết kế đăng ký OAuth 2.0/OIDC nhất quán cho website, SPA, ứng dụng mobile, desktop và dịch vụ nền.
