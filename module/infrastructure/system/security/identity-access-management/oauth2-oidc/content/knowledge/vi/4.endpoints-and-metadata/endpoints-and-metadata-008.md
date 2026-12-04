# Không tin discovery hoặc endpoint tùy ý do đầu vào không tin cậy chỉ định

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào một ranh giới tin cậy quan trọng: **không để dữ liệu đầu vào không tin cậy tự quyết định nơi ứng dụng gửi người dùng, authorization code, token hoặc client credential**. Discovery document và endpoint metadata có thể giúp client tìm địa chỉ dịch vụ, nhưng chỉ có ý nghĩa sau khi client đã xác lập được issuer đáng tin cậy và xác minh metadata thuộc về issuer đó.

Phạm vi là bảo mật giao thức và kiến trúc chung. Các ví dụ dùng URL, HTTP, JSON và luồng xử lý độc lập với ngôn ngữ lập trình hay framework. Không có hướng dẫn riêng cho Java hoặc Spring Security.

Sau bài học, người học có thể:

- Giải thích được discovery là cơ chế tìm metadata, không phải cơ chế tự xác lập niềm tin.
- Phân biệt issuer, discovery URL và các endpoint được công bố trong metadata.
- Nhận diện nguy cơ SSRF, endpoint substitution, token exfiltration, cache poisoning và authorization server mix-up.
- Xây dựng quy trình bootstrap issuer, tải metadata, kiểm tra endpoint và xác minh token theo đúng nguồn tin cậy.
- Thiết kế chính sách discovery an toàn cho web app, SPA, ứng dụng native và workload.

## 2. Discovery cung cấp gì và không chứng minh điều gì?

OAuth 2.0 và OIDC sử dụng nhiều endpoint có vai trò khác nhau. Client có thể cần biết authorization endpoint, token endpoint, JWKS URI, UserInfo endpoint, revocation endpoint hoặc các endpoint mở rộng. Thay vì cấu hình từng URL thủ công, client có thể đọc metadata do authorization server hoặc OpenID Provider công bố.

Hai cơ chế discovery thường gặp:

- **OpenID Connect Discovery** công bố Provider Configuration, thường tại đường dẫn **/.well-known/openid-configuration** gắn với issuer.
- **OAuth 2.0 Authorization Server Metadata** theo RFC 8414 công bố metadata tại well-known URI theo quy tắc xây dựng URL của đặc tả.

Hai quy tắc xây dựng well-known URL không hoàn toàn giống nhau. Client nên dùng thư viện hoặc quy trình tuân thủ đúng đặc tả, thay vì tự nối chuỗi URL theo phỏng đoán.

Metadata có thể chứa các trường như:

| Trường | Vai trò |
|---|---|
| **issuer** | Định danh authorization server hoặc OpenID Provider mà metadata mô tả |
| **authorization_endpoint** | Nơi client chuyển user agent để bắt đầu yêu cầu ủy quyền/xác thực |
| **token_endpoint** | Nơi client đổi code hoặc grant lấy token |
| **jwks_uri** | Nơi lấy tập khóa công khai để xác minh chữ ký token |
| **userinfo_endpoint** | Nơi OIDC client lấy thông tin người dùng bằng access token |
| **revocation_endpoint** | Nơi client yêu cầu thu hồi token |
| **introspection_endpoint** | Nơi resource server hỏi trạng thái token opaque |
| **device_authorization_endpoint** | Nơi thiết bị xin device code |
| **pushed_authorization_request_endpoint** | Nơi client gửi yêu cầu authorization qua kênh back-channel |
| **end_session_endpoint** | Endpoint đăng xuất theo cơ chế OIDC nếu Provider hỗ trợ |
| **token_endpoint_auth_methods_supported** | Các phương thức xác thực client được token endpoint hỗ trợ |
| **code_challenge_methods_supported** | Các phương thức PKCE được hỗ trợ |

Discovery giúp client biết một issuer công bố những endpoint và tính năng nào. Nó **không** tự chứng minh issuer đó là nhà cung cấp mà người dùng hoặc tổ chức muốn tin cậy. Nếu ứng dụng nhận một URL issuer từ tham số truy vấn, header, QR code, tệp import hoặc API không đáng tin rồi lập tức tải metadata, ứng dụng có thể bị điều khiển để truy cập máy chủ nội bộ hoặc gửi credential tới endpoint của kẻ tấn công.

Hãy tách hai câu hỏi:

1. **Issuer nào được phép tham gia hệ thống này?** Đây là quyết định trust bootstrap, dựa trên cấu hình, chính sách tổ chức, tenant đã được phê duyệt hoặc trust framework.
2. **Issuer đáng tin cậy này công bố endpoint nào?** Đây là dữ liệu metadata cần được lấy qua kênh an toàn, kiểm tra tính nhất quán và áp dụng chính sách endpoint.

Discovery trả lời câu hỏi thứ hai. Nó không thay thế câu hỏi thứ nhất.

## 3. Chuỗi tin cậy từ issuer đến endpoint

Một client an toàn cần duy trì chuỗi liên kết rõ ràng:

    Cấu hình/trust registry đáng tin cậy
                  |
                  v
          Issuer đã được chọn
                  |
                  v
       Discovery URL theo đặc tả
                  |
                  v
       HTTPS + kiểm tra TLS
                  |
                  v
       Metadata có issuer khớp
                  |
                  v
      Kiểm tra endpoint theo chính sách
                  |
                  v
   Gửi yêu cầu đúng endpoint, đúng mục đích
                  |
                  v
       Xác minh response và token

Issuer là định danh của authorization server/OP. Discovery URL là địa chỉ để tải metadata của issuer. Endpoint URL là địa chỉ cho một chức năng cụ thể. Ba giá trị này có liên quan nhưng không đồng nhất.

Ví dụ, một ứng dụng đã được quản trị viên cấu hình để tin issuer **https://login.example.com/tenant-a**. Client dùng quy tắc OIDC Discovery để tìm Provider Configuration của issuer đó, tải metadata qua HTTPS và yêu cầu trường issuer khớp chính xác với issuer đã cấu hình. Sau đó client kiểm tra các endpoint được công bố trước khi sử dụng.

Không lấy issuer từ một JWT chưa xác minh rồi dùng giá trị đó để tự động tải JWKS. Không lấy jku, x5u hoặc URL tùy ý trong header JWT làm địa chỉ khóa tin cậy. Trước khi có thể dùng claim trong token để chọn nhà cung cấp hoặc khóa, client phải có trust anchor độc lập và xác minh chữ ký theo cấu hình đã được tin cậy.

## 4. Các kiểu tấn công khi tin đầu vào chỉ định discovery hoặc endpoint

### 4.1. Server-Side Request Forgery (SSRF)

Giả sử ứng dụng có chức năng “đăng nhập bằng nhà cung cấp tùy chọn” và nhận tham số issuer_url từ người dùng. Ứng dụng tải discovery document từ URL đó. Kẻ tấn công có thể cung cấp địa chỉ trỏ tới dịch vụ nội bộ, loopback, link-local hoặc một máy chủ chỉ có thể truy cập từ mạng backend. Khi server thực hiện HTTP request theo chỉ dẫn của đầu vào, nó trở thành proxy để truy cập tài nguyên ngoài dự kiến.

SSRF có thể xảy ra ở nhiều bước:

- Tải discovery document từ issuer URL do người dùng nhập.
- Tải jwks_uri hoặc userinfo_endpoint được công bố trong metadata không đáng tin.
- Gọi token, introspection hoặc revocation endpoint được thay bằng URL của kẻ tấn công.
- Theo redirect HTTP từ một URL công khai tới địa chỉ nội bộ.
- Phân giải DNS lần đầu ra địa chỉ công khai nhưng lần kết nối tiếp theo bị đổi sang địa chỉ nội bộ (DNS rebinding).

Rủi ro tăng cao khi server gửi kèm access token, refresh token, authorization code, client secret hoặc client assertion tới URL do kẻ tấn công điều khiển.

### 4.2. Endpoint substitution và token exfiltration

Endpoint substitution xảy ra khi kẻ tấn công thay endpoint hợp lệ bằng một địa chỉ khác. Ví dụ, metadata giả mạo công bố token_endpoint do kẻ tấn công kiểm soát. Client gửi authorization code, client authentication hoặc refresh token tới endpoint này. Credential có thể bị thu thập và dùng để chiếm quyền.

Một endpoint giả mạo cũng có thể trả JWKS do kẻ tấn công kiểm soát, khiến client chấp nhận chữ ký được tạo bằng khóa của kẻ tấn công nếu client không xác minh issuer và nguồn khóa. Trường hợp tương tự có thể xảy ra với UserInfo: client gửi bearer access token tới server không phải resource endpoint đã được tin cậy.

### 4.3. Authorization server mix-up

Ứng dụng hỗ trợ nhiều authorization server có thể bị lừa dùng nhầm token endpoint. Kẻ tấn công điều phối phản hồi từ một authorization server để client tưởng rằng phản hồi đến từ issuer khác. Nếu client không gắn giao dịch với issuer đã chọn và không kiểm tra nguồn phản hồi, client có thể gửi authorization code tới nhầm token endpoint.

State giúp liên kết callback với giao dịch ban đầu, PKCE ràng buộc code với giao dịch, nhưng chúng không thay thế việc kiểm tra issuer trong hệ thống đa nhà cung cấp. Cần xác minh issuer của phản hồi theo cơ chế hỗ trợ, chẳng hạn tham số iss trong authorization response theo RFC 9207, hoặc dùng redirect URI riêng cho từng issuer theo thiết kế phù hợp.

### 4.4. Discovery/cache poisoning và thay khóa bất ngờ

Nếu metadata hoặc JWKS được cache theo khóa không gắn với issuer, dữ liệu của một tenant có thể bị dùng nhầm cho tenant khác. Cache poisoning cũng có thể khiến client sử dụng endpoint hoặc khóa công khai do bên khác đưa vào.

Một client xử lý kid không an toàn có thể bị buộc tải lại JWKS liên tục, tạo tải lớn hoặc tìm khóa từ URL do token chỉ định. Nếu chấp nhận mọi thuật toán hoặc mọi khóa được metadata trả về mà không có chính sách, kẻ tấn công có thể làm yếu bước xác minh chữ ký.

### 4.5. Open redirect và rò rỉ credential qua chuyển hướng

Nếu client tự động theo redirect từ token endpoint, revocation endpoint hoặc UserInfo endpoint, HTTP client có thể chuyển tiếp Authorization header hoặc dữ liệu nhạy cảm sang host mới. Một endpoint hợp lệ cũng có thể trả redirect không mong đợi do cấu hình sai hoặc bị chiếm quyền.

Authorization endpoint có thể chuyển trình duyệt qua các trang đăng nhập và consent theo luồng bình thường. Tuy nhiên, client phải kiểm soát endpoint ban đầu và không tự động gửi credential back-channel qua redirect tới host khác. Redirect URI của client cũng cần được đăng ký chính xác để authorization server không gửi code tới đích tùy ý.

## 5. Bootstrap issuer an toàn

### 5.1. Ưu tiên issuer từ nguồn cấu hình đáng tin cậy

Các nguồn issuer nên được ưu tiên theo mức kiểm soát:

- Cấu hình triển khai do tổ chức quản trị.
- Trust registry hoặc danh sách nhà cung cấp được phê duyệt gắn với tenant.
- Quy trình onboarding có quản trị viên xác minh issuer, tên miền, chủ sở hữu và chính sách.
- Trust framework hoặc federation có trust anchor và quy tắc xác minh chuỗi tin cậy.

Không coi các nguồn sau là trust anchor chỉ vì chúng có vẻ hợp lệ:

- Query parameter hoặc URL fragment do người dùng gửi.
- Header HTTP như Host, Forwarded hoặc X-Forwarded-Host nếu không được proxy tin cậy xác lập.
- URL lấy từ QR code, tệp cấu hình, deep link, email hoặc API bên ngoài.
- Claim iss, jku, x5u hay endpoint trong token chưa xác minh.
- Giá trị do một trang web bên ngoài trả về mà chưa được ràng buộc với issuer đã phê duyệt.

Nếu sản phẩm cần hỗ trợ nhà cung cấp do người dùng lựa chọn, hãy để người dùng chọn trong danh sách được phê duyệt hoặc khởi tạo quy trình onboarding. Không tự động biến bất kỳ URL nào thành issuer chỉ bằng cách tải metadata thành công.

### 5.2. Xác thực issuer identifier

Trong môi trường production, issuer identifier nên dùng HTTPS và được cấu hình chính xác. Client cần giữ nguyên issuer đã được phê duyệt để so sánh với metadata và token theo quy tắc giao thức. Không tự ý chuẩn hóa bằng cách bỏ path, đổi path, giải mã ký tự hoặc loại bỏ dấu slash cuối nếu việc đó làm thay đổi định danh issuer.

Một số quy tắc thực hành:

- Từ chối scheme không an toàn trong production; không cho phép file:, ftp:, gopher: hoặc scheme ngoài HTTP(S) theo giao thức.
- Kiểm tra cấu trúc URL, hostname, port, userinfo và fragment theo chính sách.
- Không suy ra issuer từ request host hiện tại nếu host đó có thể bị người gửi request kiểm soát.
- Không dùng phép kiểm tra chuỗi đơn giản như “hostname kết thúc bằng example.com” để xác nhận tên miền.
- Nếu hỗ trợ issuer có path hoặc nhiều tenant trên cùng host, giữ nguyên path và ràng buộc tenant với issuer cụ thể.

Các môi trường kiểm thử có thể cần ngoại lệ loopback theo quy tắc giao thức. Ngoại lệ này phải được giới hạn rõ cho development/test; không mở rộng sang cấu hình production.

### 5.3. Tải discovery document

Sau khi issuer đã được tin cậy, client mới xây dựng discovery URL theo đúng đặc tả được sử dụng. Khi tải metadata:

1. Chỉ dùng HTTPS trong production và xác minh đầy đủ chứng thư TLS, hostname, chuỗi CA và thời hạn.
2. Dùng HTTP client có timeout kết nối/đọc, giới hạn kích thước response và giới hạn số lần thử.
3. Kiểm soát redirect. Cách an toàn mặc định là từ chối redirect bất ngờ; nếu có lý do phải theo redirect, kiểm tra từng hop và không chuyển credential sang host khác.
4. Kiểm tra HTTP status, content type và cấu trúc JSON trước khi sử dụng.
5. Kiểm tra metadata có trường issuer và giá trị khớp chính xác issuer đã được cấu hình.
6. Chỉ chấp nhận endpoint và phương thức xác thực nằm trong chính sách của ứng dụng.

Nếu metadata không tải được hoặc issuer không khớp, dừng luồng và báo lỗi có kiểm soát. Không tự chuyển sang endpoint suy đoán, issuer khác hoặc URL do request hiện tại cung cấp.

## 6. Kiểm tra endpoint trong metadata

Metadata được lấy từ issuer đáng tin cậy vẫn cần được kiểm tra theo chính sách. Việc một URL xuất hiện trong JSON không tự động cho phép backend gửi mọi loại dữ liệu tới đó.

### 6.1. Kiểm tra cấu trúc và giao thức URL

Với mỗi endpoint:

- Xác nhận scheme là HTTPS trong production.
- Xác nhận URL có hostname hợp lệ; từ chối userinfo, fragment và thành phần bất thường theo chính sách.
- Giới hạn port theo chính sách triển khai; tránh cho phép port tùy ý.
- Xác định host/địa chỉ đích được phép cho issuer đó.
- Không dựa riêng vào regex hoặc kiểm tra hậu tố chuỗi để xác nhận domain.
- Kiểm tra redirect và DNS theo từng kết nối, không chỉ một lần trước khi gửi request.

Không nên áp đặt quy tắc “mọi endpoint bắt buộc cùng origin với issuer” cho tất cả nhà cung cấp. Một số hệ thống hợp lệ công bố endpoint trên các hostname khác nhau. Thay vào đó, xác định chính sách host được phép theo từng issuer và vai trò endpoint. Endpoint khác origin chỉ được dùng khi metadata đến từ issuer đã tin cậy, host đó phù hợp với chính sách và TLS được xác minh.

### 6.2. Kiểm soát SSRF ở tầng mạng

Kiểm tra URL ở tầng ứng dụng là cần thiết nhưng chưa đủ. Hệ thống nên:

- Chặn truy cập tới loopback, private, link-local, multicast, địa chỉ reserved và metadata service của hạ tầng cloud, trừ ngoại lệ hẹp được phê duyệt.
- Kiểm tra cả IPv4, IPv6 và địa chỉ IPv4-mapped IPv6.
- Phân giải DNS và kiểm tra địa chỉ thực tế mà kết nối sử dụng; phòng DNS rebinding bằng cách ràng buộc kiểm tra với kết nối thực.
- Dùng outbound proxy hoặc egress firewall để áp dụng allowlist và chính sách mạng ở một điểm kiểm soát tập trung.
- Không cho HTTP client tự theo redirect tới đích chưa được kiểm tra.
- Đặt timeout, giới hạn response size, connection pool và rate limit cho discovery/JWKS.
- Không cho tiến trình discovery truy cập các mạng nội bộ không cần thiết.

Không chỉ kiểm tra một lần rằng hostname phân giải ra IP công khai rồi mặc định mọi kết nối sau đó an toàn. DNS có thể thay đổi giữa bước kiểm tra và bước kết nối. Chính sách egress và kiểm tra địa chỉ ở thời điểm kết nối giúp giảm rủi ro này.

### 6.3. Chính sách theo loại endpoint

| Endpoint | Dữ liệu có thể gửi tới | Kiểm soát đặc biệt |
|---|---|---|
| Authorization endpoint | Yêu cầu authorization, client_id, scope, state, nonce, code challenge | Chỉ điều hướng tới endpoint của issuer đã chọn; bảo vệ redirect URI và state |
| Token endpoint | Authorization code, verifier, refresh token, client authentication | Endpoint nhạy cảm nhất; không gửi secret/token tới host chưa được tin cậy; từ chối redirect bất ngờ |
| JWKS URI | Không gửi access/refresh token; chỉ tải khóa công khai | Ràng buộc với issuer; kiểm tra khóa và thuật toán; chống SSRF, cache poisoning và tải lặp |
| UserInfo endpoint | Access token | Chỉ gửi bearer token tới endpoint được tin cậy; không chuyển tiếp Authorization header qua redirect |
| Introspection endpoint | Token cần kiểm tra và client authentication nếu yêu cầu | Chỉ resource server được phép gọi; bảo vệ token và credential |
| Revocation endpoint | Token cần thu hồi và client authentication nếu yêu cầu | Không gửi token tới URL từ request; xử lý redirect như lỗi |
| Device authorization endpoint | client_id, scope và dữ liệu yêu cầu thiết bị | Chỉ dùng endpoint được issuer công bố và được client policy cho phép |
| PAR endpoint | Authorization request và client authentication | Back-channel; bảo vệ request object và credential, kiểm tra endpoint |
| End-session endpoint | Tham số đăng xuất, có thể gồm ID token hint | Kiểm soát post-logout redirect URI; không gửi hint tới endpoint tùy ý |

### 6.4. Không tự động tin các URL trong token

JWT có thể chứa header kid để chọn khóa trong JWKS đã được tin cậy. Client không được vì thấy jku hoặc x5u trong header mà tự động tải khóa từ URL đó, trừ khi ứng dụng có chính sách tin cậy rõ ràng và cơ chế xác minh độc lập cho nguồn khóa.

kid chỉ là gợi ý chọn khóa trong tập khóa đã được xác lập. Nó không phải URL, không phải định danh issuer và không đủ để chứng minh chữ ký hợp lệ. Client cần dùng thuật toán allowlist và xác minh chữ ký bằng khóa gắn với issuer mong đợi.

## 7. Xác minh issuer, metadata và token

### 7.1. Đối chiếu issuer trong metadata

Sau khi tải discovery document, so sánh trường issuer với issuer đã được chọn từ trust registry. Việc so sánh phải theo đúng quy tắc định danh của giao thức. Nếu hai giá trị không khớp, từ chối metadata và không dùng endpoint trong tài liệu đó.

Không thay issuer đã cấu hình bằng issuer mà metadata tự khai báo. Nếu ứng dụng hỗ trợ nhiều issuer, mỗi giao dịch phải được gắn với một issuer cụ thể từ lúc bắt đầu.

### 7.2. Xác minh ID token

OIDC client phải xác minh ID token theo issuer đã chọn:

- Chữ ký hợp lệ bằng khóa lấy từ JWKS URI đã tin cậy.
- Thuật toán nằm trong danh sách cho phép; không chấp nhận none hoặc thuật toán không được cấu hình.
- iss khớp issuer đã chọn.
- aud chứa client_id của ứng dụng; xử lý azp theo quy tắc OIDC khi có nhiều audience.
- exp còn hiệu lực và kiểm tra các điều kiện thời gian liên quan.
- nonce khớp giá trị client đã lưu cho giao dịch.
- Các điều kiện auth_time, max_age, acr hoặc amr nếu ứng dụng yêu cầu.

Không dùng ID token của issuer khác chỉ vì chữ ký có thể được xác minh bằng một khóa công khai nào đó. Khóa phải được tin cậy trong ngữ cảnh issuer đã chọn.

### 7.3. Xác minh authorization response trong hệ thống đa issuer

Khi một client hỗ trợ nhiều authorization server, nó cần lưu issuer đã chọn cùng state và các dữ liệu của giao dịch. Tại callback:

1. Tìm giao dịch theo state đã lưu.
2. Xác định issuer mong đợi từ giao dịch, không lấy issuer mới từ tham số do người dùng tùy ý cung cấp.
3. Nếu authorization server hỗ trợ RFC 9207, kiểm tra tham số iss trong authorization response và so khớp với issuer mong đợi.
4. Nếu không có tham số này, dùng thiết kế chống mix-up thích hợp, chẳng hạn redirect URI riêng cho từng issuer và ràng buộc callback với giao dịch đã khởi tạo.
5. Chỉ gửi code tới token endpoint của issuer đã gắn với giao dịch; sau đó tiếp tục kiểm tra PKCE và xác minh ID token.

Tham số iss trong authorization response là một tín hiệu ràng buộc issuer theo giao thức; client vẫn phải dùng TLS, state, redirect URI và kiểm tra token đầy đủ. Không xem một tham số đơn lẻ là thay thế toàn bộ xác minh.

### 7.4. Xác minh access token ở resource server

Resource server cần biết token được phát hành bởi issuer nào và dành cho API nào. Nếu access token là JWT, xác minh chữ ký bằng khóa đã tin cậy, iss, aud, exp, nbf nếu có, thuật toán và quyền/scope. Nếu token opaque, gọi introspection endpoint đã được cấu hình và tin cậy, rồi kiểm tra trạng thái active, audience và quyền theo hợp đồng API.

Không dùng ID token thay access token. Không chấp nhận token chỉ vì có cấu trúc JWT hợp lệ. Token phải đúng issuer, đúng audience, còn hạn và đủ quyền cho hành động trên tài nguyên cụ thể.

## 8. Cache metadata và JWKS an toàn

Metadata và JWKS thường được cache để giảm số lần gọi mạng và tăng khả năng đáp ứng. Cache cần gắn chặt với issuer và có giới hạn thời gian.

- Dùng issuer chính xác làm khóa phân vùng cache; không dùng một cache entry chung cho nhiều tenant chỉ vì hostname gần giống nhau.
- Tôn trọng chính sách cache hợp lý từ HTTP và cấu hình ứng dụng; không giữ metadata vô thời hạn.
- Chỉ cập nhật metadata/JWKS từ nguồn issuer đã được tin cậy và qua HTTPS có xác minh TLS.
- Xử lý key rotation: khi gặp kid chưa biết, có thể làm mới JWKS một cách có kiểm soát, giới hạn tần suất để tránh bị lợi dụng gây request storm.
- Không lấy khóa từ URL mới do token header chỉ định khi kid không tìm thấy.
- Khi metadata đổi endpoint, áp dụng chính sách đánh giá thay đổi và host allowlist trước khi sử dụng endpoint mới.
- Nếu discovery/JWKS tạm thời không sẵn sàng, chỉ dùng dữ liệu cache còn trong giới hạn và vẫn gắn với issuer tin cậy; không fallback sang nguồn không xác minh.

Cache không phải trust anchor. Một metadata document đã được cache từ nguồn tin cậy vẫn phải được gắn với đúng issuer, tenant, thời hạn và chính sách endpoint.

## 9. Ví dụ xử lý không an toàn và cách thiết kế lại

### 9.1. Mẫu xử lý không an toàn

Giả sử ứng dụng nhận provider từ query string rồi thực hiện:

    issuer = request.query["provider"]
    metadata = GET(issuer + "/.well-known/openid-configuration")
    token_endpoint = metadata["token_endpoint"]
    POST(token_endpoint, code, client_secret)

Luồng này có nhiều lỗi:

- Người gửi request tự chọn máy chủ mà backend kết nối tới.
- URL discovery có thể trỏ tới mạng nội bộ hoặc dịch vụ metadata.
- Metadata không được ràng buộc với issuer đã được phê duyệt.
- token_endpoint có thể do kẻ tấn công kiểm soát.
- Client gửi authorization code và client secret tới endpoint không đáng tin.
- Redirect hoặc DNS rebinding có thể vượt qua kiểm tra URL sơ sài.

### 9.2. Quy trình an toàn hơn

    tenant_id
       |
       v
    Trusted issuer registry
       |
       v
    Issuer đã được quản trị viên phê duyệt
       |
       v
    Discovery theo đúng đặc tả
       |
       v
    HTTPS + egress policy + giới hạn request
       |
       v
    Metadata issuer phải khớp chính xác
       |
       v
    Kiểm tra endpoint theo host/role allowlist
       |
       v
    Lưu metadata cache theo issuer
       |
       v
    Tạo authorization request gắn state, nonce, PKCE
       |
       v
    Callback kiểm tra state và issuer response
       |
       v
    Đổi code tại token endpoint đã xác minh
       |
       v
    Xác minh ID token và sử dụng access token đúng audience

Nếu người dùng nhập một issuer mới, ứng dụng có thể lưu nó ở trạng thái chờ phê duyệt. Quản trị viên xác minh tên miền, tổ chức, endpoint và chính sách; sau đó mới thêm vào trust registry. Nếu sản phẩm có trust federation, cần xác minh trust chain theo quy tắc của federation thay vì bỏ qua bước bootstrap.

## 10. Áp dụng theo kiến trúc

### 10.1. Web app có backend

Backend thường là nơi thực hiện discovery và giữ client credential. Issuer nên đến từ cấu hình triển khai hoặc tenant registry đã kiểm duyệt. Backend dùng HTTP client có egress policy, kiểm tra metadata, lưu cache theo issuer và chỉ gửi code/secret/token tới endpoint đã được chấp nhận.

Trình duyệt chỉ được điều hướng tới authorization endpoint của issuer đã chọn. Callback cần kiểm tra state và issuer response; backend đổi code ở token endpoint đã gắn với giao dịch. Cookie phiên ứng dụng, token và client credential cần được bảo vệ riêng.

### 10.2. Single-page application

SPA là public client và không thể giữ client secret. Không để JavaScript tải discovery từ URL tùy ý rồi gửi access token tới endpoint được trả về. Provider nên được cấu hình hoặc lựa chọn từ danh sách tin cậy do backend cung cấp. SPA dùng authorization code với PKCE, xác minh phản hồi OIDC bằng thư viện phù hợp và giảm token tồn tại lâu trong browser.

Nếu dùng Backend for Frontend (BFF), backend thực hiện các thao tác discovery/token nhạy cảm. BFF vẫn phải xác minh issuer, kiểm soát endpoint, bảo vệ cookie và chống CSRF; việc chuyển logic sang backend không loại bỏ nguy cơ SSRF.

### 10.3. Ứng dụng mobile/native

Ứng dụng native nên dùng trình duyệt hệ thống cho tương tác đăng nhập và authorization code với PKCE. Issuer/provider nên lấy từ cấu hình ứng dụng hoặc danh sách nhà cung cấp đã được xác minh. Không cho deep link hoặc nội dung QR tùy ý thay issuer rồi gửi token tới endpoint mới.

Nếu ứng dụng tải metadata trực tiếp, cần thư viện discovery/OIDC đáng tin cậy, kiểm tra issuer, TLS và redirect theo chính sách. Không nhúng client secret. Token lưu trong kho bảo mật của hệ điều hành và chỉ gửi tới resource server đúng audience.

### 10.4. Dịch vụ và workload

Workload thường có issuer được cấu hình tĩnh hoặc được cấp qua hệ thống quản lý danh tính của hạ tầng. Tránh cho workload đọc issuer từ message queue, header hoặc payload do người dùng kiểm soát rồi tự động discovery.

Nếu mỗi tenant có issuer riêng, cần registry có quyền ghi được kiểm soát, kiểm tra endpoint theo tenant, egress policy và cache tách biệt. Token exchange, introspection và client credentials đều phải dùng endpoint thuộc issuer đã được xác minh.

## 11. Checklist bảo vệ discovery và endpoint

- [ ] Issuer đến từ trust registry, cấu hình quản trị hoặc trust framework đã xác minh.
- [ ] Không lấy issuer trực tiếp từ query, header, QR, tệp import hoặc token chưa xác minh.
- [ ] Discovery URL được tạo theo đúng đặc tả OIDC hoặc OAuth metadata.
- [ ] HTTPS và TLS hostname/certificate được xác minh trong production.
- [ ] Metadata có issuer khớp chính xác issuer đã cấu hình.
- [ ] Endpoint URL được kiểm tra scheme, host, port và cấu trúc theo chính sách.
- [ ] Endpoint khác origin chỉ được chấp nhận khi host đó nằm trong chính sách tin cậy cho issuer.
- [ ] SSRF được giảm thiểu ở cả tầng ứng dụng và tầng mạng; có kiểm tra DNS/địa chỉ tại thời điểm kết nối.
- [ ] Redirect không được tự động theo tới host chưa xác minh; không chuyển Authorization header hoặc token sang host khác.
- [ ] Không gửi authorization code, client secret, refresh token hoặc access token tới endpoint tùy ý.
- [ ] JWKS được gắn với issuer; thuật toán được allowlist; không tải jku/x5u tùy tiện.
- [ ] ID token được kiểm tra chữ ký, issuer, audience, thời hạn và nonce.
- [ ] Authorization response đa issuer được gắn với giao dịch và kiểm tra issuer, ví dụ RFC 9207.
- [ ] Cache được phân vùng theo issuer/tenant, có thời hạn và xử lý key rotation có kiểm soát.
- [ ] Có log kiểm toán endpoint/issuer đã chọn nhưng không ghi token, code, secret hoặc private key.

## 12. Bài tập thực hành

1. Một ứng dụng nhận tham số issuer từ URL đăng nhập. Liệt kê ít nhất bốn rủi ro nếu backend tải discovery ngay lập tức; đề xuất cách bootstrap issuer an toàn.
2. Một discovery document có issuer khớp nhưng token_endpoint trỏ tới hostname khác. Xác định những điều kiện cần kiểm tra trước khi chấp nhận endpoint đó.
3. Một endpoint công khai trả HTTP redirect tới địa chỉ private IP. Mô tả cách cấu hình HTTP client và egress firewall để ngăn SSRF.
4. Một ứng dụng hỗ trợ hai authorization server. Kẻ tấn công khiến callback từ issuer A được xử lý như giao dịch của issuer B. Trình bày cách ràng buộc state, issuer response theo RFC 9207 hoặc redirect URI riêng.
5. JWT có kid không tồn tại trong JWKS cache và header có thêm jku trỏ tới server lạ. Xác định cách xử lý an toàn.
6. Một nhà cung cấp xoay khóa ký và công bố JWKS mới. Thiết kế cơ chế refresh cache có giới hạn tần suất và không chấp nhận nguồn khóa mới tùy ý.
7. Với web app, SPA, mobile app và workload, xác định thành phần nào thực hiện discovery, nơi lưu issuer tin cậy và cách ngăn token gửi tới endpoint sai.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Issuer | Định danh authorization server hoặc OpenID Provider |
| Discovery | Cơ chế lấy metadata endpoint và năng lực của issuer |
| Provider Configuration | Metadata OIDC được công bố tại discovery endpoint |
| Authorization Server Metadata | Metadata OAuth theo RFC 8414 |
| Endpoint substitution | Thay endpoint hợp lệ bằng endpoint do bên khác kiểm soát |
| SSRF | Khiến server gửi request tới đích không được phép qua đầu vào do kẻ tấn công kiểm soát |
| DNS rebinding | Thay đổi kết quả DNS để vượt qua kiểm tra địa chỉ trước khi kết nối |
| Mix-up attack | Làm client nhầm lẫn authorization server/issuer của một giao dịch |
| JWKS | Tập khóa công khai được dùng để xác minh chữ ký |
| RFC 9207 | Cơ chế nhận diện issuer trong authorization response |
| Egress policy | Chính sách giới hạn kết nối đi ra từ hệ thống |
| Trust registry | Danh sách issuer/nhà cung cấp đã được xác minh và phê duyệt |

Discovery là một bước tra cứu trong chuỗi tin cậy. Hãy bắt đầu từ issuer đã được xác minh, kiểm tra metadata thuộc về issuer đó, giới hạn endpoint theo vai trò và chính sách mạng, rồi mới gửi yêu cầu hoặc credential. Cách tiếp cận này bảo vệ cả người dùng lẫn backend trước việc đầu vào không tin cậy điều khiển nơi OAuth/OIDC gửi dữ liệu.
