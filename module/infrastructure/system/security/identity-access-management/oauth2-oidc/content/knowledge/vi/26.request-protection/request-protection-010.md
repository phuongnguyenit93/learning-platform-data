# Không giả định extension làm mất nhu cầu kiểm tra cơ bản

OAuth 2.0 được thiết kế có các điểm mở rộng để nhiều hệ thống có thể bổ sung cách biểu diễn authorization request, xác thực client, ràng buộc token với người gửi hoặc mô tả quyền chi tiết. Những extension như JWT-Secured Authorization Request (JAR), Pushed Authorization Requests (PAR), Rich Authorization Requests (RAR), Demonstrating Proof of Possession (DPoP), mutual TLS (mTLS) và Token Exchange giải quyết những vấn đề khác nhau. Chúng có thể tăng tính toàn vẹn, giảm lộ dữ liệu trên front channel, ràng buộc token với khóa hoặc biểu đạt quyền cụ thể hơn.

Tuy nhiên, **extension chỉ bổ sung một phần của mô hình bảo mật**. Một request được ký vẫn có thể chứa redirect URI không được đăng ký; một request được đẩy qua PAR vẫn có thể yêu cầu scope quá rộng; DPoP không thay thế xác minh issuer và audience; mTLS không tự chứng minh người dùng có quyền trên tài nguyên; token exchange không phải cơ chế nâng quyền. Authorization Server (AS), client và Resource Server (RS) vẫn phải thực hiện các kiểm tra nền tảng của OAuth/OIDC.

Bài học này thuộc phạm vi OAuth 2.0 và OpenID Connect (OIDC) tổng quát, áp dụng cho web, SPA, native app, API, gateway và workload. Nội dung không phụ thuộc Java, Spring hoặc Spring Security. Mục tiêu là hiểu extension đang bảo vệ ranh giới nào, giới hạn của nó và các kiểm tra cần duy trì xuyên suốt request lifecycle.

## 1. Nguyên tắc: extension không thay thế nền tảng bảo mật

Một extension có thể làm request khó bị sửa, credential khó bị replay hoặc quyền được mô tả rõ hơn. Nhưng hệ thống vẫn phải trả lời các câu hỏi cơ bản:

1. Client nào đang gửi request và client đó có được đăng ký/cho phép dùng endpoint này không?
2. Request có đến đúng issuer/authorization server đã được tin cậy không?
3. Redirect URI có khớp chính xác URI đã đăng ký không?
4. Giao dịch authorization có được liên kết với đúng browser session/client transaction bằng state, PKCE và nonce khi phù hợp không?
5. Response type, response mode, grant, scope và resource có được phép cho client này không?
6. Người dùng hoặc quản trị viên đã chấp thuận đúng quyền và đúng dữ liệu/hành động chưa?
7. Token được cấp có đúng issuer, audience, thời hạn, loại token và sender constraint không?
8. RS có xác minh token và áp dụng policy trên tài nguyên/hành động cụ thể không?
9. Request có chống replay, downgrade, parameter pollution và lỗi xử lý không?
10. Hệ thống có audit, giới hạn tốc độ, xử lý lỗi và khả năng thu hồi phù hợp không?

Không có extension nào tự động trả lời đầy đủ tất cả câu hỏi này. Cần xác định rõ extension bảo vệ điểm nào, thành phần nào chịu trách nhiệm xác minh và những kiểm tra nào vẫn phải diễn ra.

### 1.1. Các lớp bảo vệ trong một authorization request

| Lớp | Ví dụ kiểm tra | Mục tiêu |
| --- | --- | --- |
| Kênh truyền | HTTPS, kiểm tra chứng thư, HSTS ở web endpoint | Bảo vệ dữ liệu khi truyền và xác thực endpoint. |
| Client identity | client registration, client authentication, redirect URI binding | Xác định client và cấu hình được phép. |
| Giao dịch browser | state, PKCE, OIDC nonce | Liên kết request và callback, chống code interception và response injection/replay. |
| Request integrity | JAR signature, PAR request_uri | Bảo vệ nội dung authorization request và giảm lộ tham số trên front channel. |
| Authorization semantics | response_type, scope, resource, authorization_details, consent | Giới hạn quyền được yêu cầu/cấp. |
| Token protection | DPoP, mTLS, access token lifetime | Ràng buộc token với người gửi và giảm replay. |
| Resource enforcement | issuer, audience, signature/introspection, scope, policy | Chỉ chấp nhận token phù hợp và quyền được phép. |
| Operations | audit, rate limit, key rotation, revocation, alerting | Phát hiện và xử lý bất thường. |

## 2. Những kiểm tra nền tảng của OAuth/OIDC

Trước khi thêm extension, hệ thống cần một cấu hình nền tảng đúng.

### 2.1. Tin cậy issuer và endpoint

- Client lấy authorization endpoint, token endpoint, JWKS URI và các endpoint khác từ metadata của issuer đã được cấu hình/tin cậy.
- Không lấy issuer hoặc endpoint từ tham số do người dùng tùy ý cung cấp.
- So khớp issuer chính xác; không tự bỏ qua path, scheme hoặc dấu gạch chéo cuối nếu profile yêu cầu so khớp chính xác.
- Chỉ dùng HTTPS trong môi trường production.
- Kiểm soát việc thay đổi metadata, JWKS và khóa ký; không tự động tin một issuer mới chỉ vì response có định dạng hợp lệ.
- Với nhiều issuer, duy trì cấu hình riêng và ràng buộc transaction với đúng issuer để tránh authorization server mix-up.

### 2.2. Client registration và redirect URI

AS phải xác định client theo client_id và cấu hình đăng ký. Redirect URI cần được so khớp theo quy tắc đăng ký của AS; với web client, dùng exact matching thay vì prefix, wildcard tùy tiện hoặc domain suffix không được kiểm soát.

Không chấp nhận redirect URI chỉ vì nó nằm cùng domain nếu ứng dụng có open redirect. Một URI được đăng ký nhưng dẫn đến endpoint chuyển hướng do người dùng kiểm soát vẫn có thể làm authorization code/token bị chuyển tiếp sai nơi.

### 2.3. State, PKCE và OIDC nonce

- State liên kết authorization response với giao dịch client đã khởi tạo và giúp chống CSRF/response injection ở authorization redirect.
- PKCE ràng buộc authorization code với code_verifier của client, giúp ngăn bên chỉ lấy được code đổi token.
- OIDC nonce liên kết ID token nhận được với authentication request cụ thể, giúp phát hiện ID token replay/injection.

Ba giá trị có vai trò khác nhau. Không nên bỏ state chỉ vì đã bật PKCE, cũng không nên bỏ nonce khi OIDC flow yêu cầu kiểm tra nonce. Client phải lưu và so khớp chúng với đúng transaction, không chấp nhận callback chỉ vì có code.

### 2.4. Kiểm tra quyền và token

AS phải kiểm tra response_type, grant, scope, resource, client policy, consent và các điều kiện cấp quyền. RS phải xác minh access token theo profile: issuer, audience, chữ ký hoặc trạng thái active, thời hạn, loại token và sender constraint nếu có. Sau đó RS mới kiểm tra scope, role, tenant, ownership và policy nghiệp vụ.

## 3. JAR: JWT-Secured Authorization Request

JAR được mô tả trong RFC 9101. Thay vì gửi mọi authorization parameter trực tiếp dưới dạng query/form parameter, client có thể đóng gói request trong một Request Object dạng JWT. Request Object được ký để bảo vệ tính toàn vẹn và nguồn gốc; có thể được mã hóa theo profile và chính sách để bảo vệ tính bí mật.

JAR hữu ích khi request có nhiều tham số, cần chữ ký, cần giảm khả năng bị sửa trên front channel hoặc cần một định dạng request có thể xác minh.

### 3.1. JAR bảo vệ điều gì?

- Chữ ký giúp AS phát hiện Request Object bị sửa sau khi ký.
- AS có thể xác minh Request Object được ký bởi client/khóa được đăng ký.
- Có thể mã hóa Request Object để bảo vệ tham số nhạy cảm khỏi bên quan sát front channel nếu cấu hình phù hợp.
- Các claim thời gian và định danh request có thể hỗ trợ giới hạn thời gian và phát hiện replay khi được triển khai đúng.

JAR không tự chứng minh người dùng đã consent, không thay thế kiểm tra redirect URI, không tự xác minh người dùng và không quyết định quyền nghiệp vụ tại RS.

### 3.2. Kiểm tra Request Object

AS cần kiểm tra ít nhất:

- Chữ ký hợp lệ theo thuật toán được cho phép; thuật toán không được chọn tùy ý bởi dữ liệu không tin cậy trong JWT.
- Khóa ký thuộc client đã đăng ký hoặc nguồn khóa được AS tin cậy.
- Client/request issuer và các claim nhận diện client khớp với client đang thực hiện authorization request.
- Audience hướng đến đúng AS/authorization endpoint theo profile JAR.
- Thời hạn, thời điểm hiệu lực và các giới hạn thời gian hợp lệ.
- Request ID hoặc jti không bị replay nếu profile/chính sách sử dụng cơ chế chống replay.
- redirect_uri, response_type, scope, resource và các tham số khác hợp lệ với client registration và AS policy.
- Không có xung đột mơ hồ giữa tham số bên ngoài và tham số bên trong Request Object.

Nếu Request Object có chữ ký hợp lệ nhưng chứa redirect URI chưa đăng ký, AS vẫn phải từ chối. Chữ ký chỉ xác nhận ai ký và nội dung có bị sửa hay không; nó không biến nội dung không được phép thành hợp lệ.

### 3.3. Tránh parameter ambiguity

Khi Request Object và authorization request bên ngoài cùng chứa tham số, AS cần áp dụng quy tắc precedence theo JAR/profile đã cấu hình. Không được tùy tiện trộn giá trị từ hai nơi để tạo một request mới mà client không ký.

Ví dụ, Request Object đã ký chứa:

~~~json
{
  "client_id": "portal-client",
  "redirect_uri": "https://app.example.com/callback",
  "response_type": "code",
  "scope": "openid profile"
}
~~~

Nếu query bên ngoài lại chứa redirect_uri khác, AS không nên âm thầm lấy giá trị thuận tiện hơn. Nó phải áp dụng quy tắc JAR, phát hiện tham số không được phép hoặc từ chối request theo profile. Mục tiêu là tránh parameter pollution và việc client/attacker làm thay đổi một phần request đã ký.

### 3.4. JAR không thay thế PKCE, state hoặc nonce

Request Object được ký không có nghĩa authorization code tự động gắn với browser transaction. Với public client, PKCE vẫn cần thiết. Client vẫn cần state để liên kết callback với request đã khởi tạo. Nếu dùng OIDC, nonce vẫn cần được kiểm tra trong ID token khi đã gửi trong request.

## 4. PAR: Pushed Authorization Requests

PAR được mô tả trong RFC 9126. Client gửi authorization parameters trực tiếp đến PAR endpoint của AS qua back channel. AS xác thực client theo cấu hình, kiểm tra request và trả một request_uri ngắn hạn. Client sau đó chuyển browser đến authorization endpoint với request_uri này thay vì mang toàn bộ tham số authorization qua front channel.

### 4.1. PAR giải quyết vấn đề nào?

- Giảm lượng authorization parameter xuất hiện trong URL/browser history/referrer.
- Đưa request đến AS qua một kênh server-to-server hoặc client-to-AS có kiểm soát.
- Cho phép AS xác thực client và kiểm tra request trước khi browser được chuyển hướng.
- Giảm rủi ro sửa tham số trên front channel vì browser chỉ mang tham chiếu request_uri.

PAR không tự bảo vệ session của client, không thay thế PKCE, không bỏ qua redirect URI validation và không tự cấp quyền.

### 4.2. Kiểm tra tại PAR endpoint

AS cần:

- Xác thực client theo phương thức đăng ký nếu client thuộc loại cần xác thực; public client vẫn phải được nhận diện và áp dụng policy phù hợp.
- Kiểm tra client_id và ràng buộc request với client đó.
- Kiểm tra redirect_uri khớp registration.
- Kiểm tra response_type, response_mode, scope, resource, prompt, max_age và tham số được phép.
- Kiểm tra JAR signature nếu request dùng Request Object.
- Tạo request_uri đủ khó đoán, có thời hạn ngắn và gắn với client/request đã được chấp nhận.
- Xử lý request_uri theo chính sách one-time hoặc giới hạn reuse phù hợp với profile.
- Không để request_uri trở thành bearer reference có thời gian sống dài và phạm vi rộng.

### 4.3. request_uri không phải giấy phép bỏ qua kiểm tra

Browser gửi request_uri đến authorization endpoint. AS phải tra cứu đúng request đã lưu, xác nhận còn hiệu lực và gắn với client phù hợp. Không chấp nhận một request_uri hết hạn, không tồn tại, thuộc client khác hoặc đã bị sử dụng trái policy.

Nếu PAR request đã được chấp nhận, AS vẫn cần thực hiện xác thực người dùng, consent và authorization policy. RS vẫn phải xác minh token sau khi token được phát hành. Việc “đẩy request lên trước” chỉ bảo vệ và chuẩn hóa bước gửi authorization request.

### 4.4. PAR kết hợp JAR

PAR và JAR có thể được dùng cùng nhau. JAR bảo vệ nội dung Request Object bằng chữ ký/mã hóa; PAR đưa request đến AS qua endpoint chuyên dụng và trả request_uri. Hai cơ chế bổ sung nhau nhưng không thay thế các kiểm tra client, redirect URI, PKCE, state, nonce, consent hoặc token validation.

## 5. RAR: Rich Authorization Requests

RAR được mô tả trong RFC 9396. Thay vì chỉ dùng scope dạng chuỗi, client có thể gửi authorization_details có cấu trúc để mô tả quyền hoặc giao dịch cụ thể hơn. Ví dụ một yêu cầu thanh toán có thể chỉ rõ loại giao dịch, tài khoản nguồn, người nhận và giới hạn số tiền.

### 5.1. Vì sao cần quyền có cấu trúc?

Scope như payments.write có thể quá rộng nếu API cần biết client muốn tạo loại thanh toán nào, với tài khoản nào, cho người nhận nào và giới hạn bao nhiêu. Authorization details giúp AS/RS hiểu ngữ cảnh quyền chi tiết hơn và có thể hiển thị nội dung dễ hiểu cho người dùng.

Ví dụ minh họa:

~~~json
{
  "type": "payment_initiation",
  "instructedAmount": {
    "currency": "EUR",
    "amount": "125.00"
  },
  "creditorName": "Example Merchant",
  "creditorAccount": {
    "iban": "DE02120300000000202051"
  }
}
~~~

Schema thực tế phải theo loại authorization_details đã đăng ký/thỏa thuận giữa client, AS và RS. Ví dụ này chỉ minh họa cách biểu diễn quyền giao dịch, không phải schema chung bắt buộc.

### 5.2. Kiểm tra authorization_details

AS và RS cần:

- Kiểm tra type có được hỗ trợ và client có được yêu cầu loại đó không.
- Kiểm tra schema, kiểu dữ liệu, trường bắt buộc, giới hạn kích thước và giá trị cho phép.
- Ràng buộc authorization details với resource/audience và client phù hợp.
- Hiển thị nội dung consent đủ rõ để người dùng hiểu hành động, người nhận, số tiền hoặc phạm vi dữ liệu.
- Lưu lại đúng nội dung được chấp thuận hoặc fingerprint/version có thể đối chiếu.
- RS thực thi giới hạn cụ thể; không chỉ kiểm tra một scope tổng quát rồi bỏ qua details.
- Từ chối field không hợp lệ, không hỗ trợ hoặc vượt policy.

### 5.3. RAR không thay thế consent và policy

Một request có authorization_details hợp lệ về cú pháp vẫn có thể không được người dùng chấp thuận hoặc vượt hạn mức. AS phải áp dụng consent, risk policy và quyền của client. RS phải kiểm tra giao dịch thực tế khớp với details được cấp. Không coi JSON có cấu trúc là bằng chứng người dùng đã chấp thuận.

## 6. Resource Indicators và audience restriction

RFC 8707 định nghĩa Resource Indicators cho OAuth 2.0. Client có thể chỉ định resource server dự kiến nhận access token. AS dùng thông tin này để phát hành token hướng đến resource phù hợp theo policy.

Ví dụ, client cần token cho orders API thay vì một token có thể dùng ở mọi API:

~~~text
resource=https://api.example.com/orders
~~~

Resource indicator giúp AS hiểu token được yêu cầu cho tài nguyên nào. Nhưng RS vẫn phải kiểm tra audience/resource claim hoặc token introspection response khớp với chính API đó. Không được chấp nhận token chỉ vì client gửi resource parameter trong authorization request.

### 6.1. Không suy ra audience từ request đến

RS phải so sánh audience trong token với định danh resource server đã cấu hình. Nó không được thay audience bằng host header, URL do client gửi hoặc tham số resource không được xác minh. Nếu token dành cho API A được gửi đến API B, API B phải từ chối.

### 6.2. Resource restriction không thay thế scope

Audience/resource xác định token được gửi đến đâu; scope/authorization details xác định loại quyền được cấp trong phạm vi đó. Token có audience đúng nhưng scope không đủ vẫn phải bị từ chối theo authorization policy. Ngược lại, scope có vẻ phù hợp không làm token sai audience trở nên hợp lệ.

## 7. DPoP: ràng buộc token với khóa của client

DPoP được mô tả trong RFC 9449. Đây là cơ chế proof-of-possession ở tầng ứng dụng HTTP: client tạo một DPoP proof JWT được ký bằng private key và gửi kèm request. AS có thể ràng buộc access token với public key của client; RS kiểm tra proof và binding trước khi chấp nhận token.

### 7.1. DPoP giúp giảm rủi ro gì?

Bearer token bị đánh cắp thường có thể được dùng bởi bất kỳ bên nào sở hữu token. Với DPoP-bound token, token gắn với một khóa. Kẻ tấn công chỉ có bản sao access token nhưng không có private key tương ứng sẽ khó dùng token ở một client khác.

DPoP không mã hóa request body, không thay HTTPS và không ngăn mọi loại XSS. Nếu attacker kiểm soát runtime của client và có thể yêu cầu ứng dụng ký proof bằng khóa, attacker vẫn có thể thực hiện request trong ngữ cảnh đó. Khóa không exportable giúp giảm khả năng trích xuất khóa, nhưng không nhất thiết ngăn việc sử dụng khóa như một signing oracle.

### 7.2. Các claim và kiểm tra của DPoP proof

Một DPoP proof thường có các thông tin như:

- htm: HTTP method của request.
- htu: HTTP target URI theo quy tắc DPoP.
- iat: thời điểm tạo proof.
- jti: định danh proof duy nhất để hỗ trợ phát hiện replay.
- ath: hash của access token khi proof được gửi đến RS.
- nonce: nonce do AS/RS cấp nếu cơ chế nonce được sử dụng.
- jwk trong protected header: public key dùng để xác minh chữ ký proof, theo yêu cầu đặc tả.

AS/RS cần xác minh chữ ký, method, URI, thời gian, token binding, nonce và replay theo RFC 9449. Không chấp nhận proof cũ vô thời hạn hoặc proof cho method/URI khác.

### 7.3. DPoP không thay thế kiểm tra access token

RS vẫn phải xác minh:

- Token được phát hành bởi issuer tin cậy.
- Audience dành cho RS.
- Thời hạn và trạng thái token hợp lệ.
- Scope/authorization details đủ cho hành động.
- DPoP proof được ký bởi khóa khớp với binding trong token.
- Proof khớp request hiện tại và chưa bị replay.

DPoP chỉ chứng minh quyền sở hữu khóa gắn với token trong request; nó không chứng minh người dùng có quyền đọc một hóa đơn cụ thể hoặc client đã có consent cho một scope rộng hơn.

## 8. mTLS-bound access tokens

RFC 8705 định nghĩa OAuth mutual TLS client authentication và certificate-bound access tokens. Với mTLS, client và server xác thực chứng thư TLS theo cấu hình. AS có thể ràng buộc access token với chứng thư client; RS xác minh request được gửi qua kết nối có chứng thư phù hợp.

### 8.1. mTLS bảo vệ điều gì?

- Xác thực client ở tầng TLS theo chứng thư được tin cậy.
- Ràng buộc token với chứng thư, giảm khả năng sử dụng token bị sao chép ở một client không có private key.
- Phù hợp với một số workload/backend có khả năng quản lý certificate và private key.

### 8.2. Các kiểm tra vẫn cần thiết

- Xác minh certificate chain, thời hạn, mục đích sử dụng và trạng thái thu hồi theo PKI policy.
- Đảm bảo certificate được ánh xạ đến đúng client identity đã đăng ký.
- Xác minh token có certificate confirmation/binding đúng theo profile.
- Nếu TLS kết thúc tại proxy, chuyển thông tin chứng thư qua trust boundary được xác thực; không tin header do client tự gửi.
- Xác minh issuer, audience, thời hạn, scope và policy nghiệp vụ của token.
- Có quy trình cấp, rotation, revoke và xử lý certificate compromise.

mTLS không tự cấp quyền API. Một client có chứng thư hợp lệ vẫn có thể thiếu scope hoặc không được phép truy cập tài nguyên cụ thể.

## 9. Token Exchange không phải cơ chế nâng quyền

RFC 8693 định nghĩa OAuth 2.0 Token Exchange. Một client có thể gửi subject token và/hoặc actor token đến AS để nhận token mới cho resource hoặc delegation context khác theo policy.

Token exchange hữu ích trong kiến trúc nhiều service, khi một service cần gọi downstream API bằng token dành cho audience đích. Nó không có nghĩa service có thể tự đổi token ít quyền thành token nhiều quyền.

### 9.1. Kiểm tra subject, actor và audience

AS cần xác định:

- Client nào yêu cầu exchange và client đó có được phép không.
- Subject token có hợp lệ, đúng issuer/audience và còn hiệu lực không.
- Actor token (nếu có) đại diện cho actor nào và có quyền thực hiện delegation không.
- Resource/audience đích có được phép theo policy không.
- Scope/authorization details được yêu cầu có nằm trong giới hạn grant/policy không.
- Token mới biểu diễn subject/actor theo semantics đã thống nhất ra sao.

RS nhận token mới vẫn phải xác minh token, audience, scope và policy. Không suy luận quyền chỉ từ việc token được cấp qua token exchange.

### 9.2. Không chuyển tiếp token sai audience

Nếu backend nhận access token dành cho API A rồi gọi API B, không nên gửi nguyên token đó đến B. Backend cần dùng token exchange hoặc cơ chế cấp token khác được AS hỗ trợ để nhận token đúng audience. API B phải kiểm tra audience của token và từ chối token dành cho API A.

## 10. Extension parameters và cách xử lý an toàn

OAuth cho phép một số extension bổ sung tham số vào authorization request, token request hoặc response. Client và AS cần thống nhất extension nào được hỗ trợ, semantics và cách xác thực.

### 10.1. Không tự tin tham số lạ

- AS chỉ chấp nhận extension đã được cấu hình/đăng ký hoặc được profile cho phép.
- Tham số không được hỗ trợ không được làm thay đổi quyền theo cách không rõ ràng.
- Client không được gửi nhiều biến thể tên tham số để thử bypass validation.
- Duplicate parameter phải được phát hiện và xử lý theo quy tắc giao thức; không tùy tiện chọn giá trị đầu hoặc cuối.
- Tham số có cấu trúc cần schema validation, giới hạn kích thước, độ sâu và số phần tử.
- Các extension nhạy cảm cần được ràng buộc với client, resource và grant phù hợp.

### 10.2. Không downgrade khi extension thất bại

Nếu client yêu cầu DPoP hoặc PAR vì policy bảo mật, nhưng AS/RS không hỗ trợ hoặc từ chối extension, client không nên tự động chuyển sang Bearer token hoặc authorization request front-channel yếu hơn mà không có quyết định policy rõ ràng.

Downgrade có thể làm mất chính lớp bảo vệ mà hệ thống dự định sử dụng. Hãy xác định trước capability bắt buộc và capability tùy chọn; nếu cơ chế bắt buộc không khả dụng, dừng request an toàn và báo lỗi phù hợp.

### 10.3. Extension cần versioning và capability discovery

Client cần biết AS hỗ trợ endpoint, grant, signing algorithm, request object, PAR, DPoP, mTLS hoặc authorization details nào. Dùng metadata và tài liệu chính thức của issuer; không phỏng đoán chỉ từ HTTP response hoặc thử lần lượt nhiều chế độ trong production.

Khi thay đổi capability, cần kiểm thử tương thích và bảo đảm client không âm thầm bỏ lớp bảo vệ đã được yêu cầu. Không cho phép attacker điều khiển lựa chọn issuer/endpoint hoặc profile.

## 11. Các kiểm tra chung không được bỏ qua

### 11.1. Kiểm tra authorization request

- Client ID tồn tại và được phép dùng authorization endpoint.
- Redirect URI khớp chính xác cấu hình đăng ký.
- Response type và response mode được phép cho client.
- Scope, resource và authorization_details được hỗ trợ, nằm trong policy và có consent phù hợp.
- Request Object/PAR reference hợp lệ, đúng client, còn hạn và không bị replay.
- State/PKCE/nonce được liên kết với đúng transaction.
- Các tham số trùng lặp hoặc xung đột không tạo request mơ hồ.
- Prompt, max_age, login_hint và các tham số liên quan không bị dùng để bypass policy xác thực/consent.

### 11.2. Kiểm tra token request

- Authorization code còn hiệu lực, đúng client, đúng redirect URI binding và chưa sử dụng.
- PKCE verifier khớp challenge khi transaction yêu cầu PKCE.
- Client authentication đúng phương thức đã đăng ký.
- Refresh token thuộc đúng client/grant, còn hiệu lực và đáp ứng rotation/reuse policy.
- DPoP proof hoặc mTLS binding được xác minh nếu token/grant yêu cầu.
- Scope/resource không vượt quyền đã cấp.
- Không cho phép đổi grant hoặc client identity qua tham số không được hỗ trợ.

### 11.3. Kiểm tra Resource Server

- Token đúng issuer, audience, loại và thời hạn.
- Chữ ký hoặc trạng thái active hợp lệ.
- DPoP/mTLS sender constraint được xác minh nếu có.
- Scope/authorization details đúng với hành động.
- Tenant, owner, relationship và trạng thái nghiệp vụ được kiểm tra.
- Token bị revoke hoặc không còn active được xử lý theo mục tiêu propagation đã công bố.
- Lỗi xác thực khác lỗi phân quyền; không dùng extension để bỏ qua status/policy.

## 12. Ví dụ kết hợp JAR, PAR và PKCE

Một ứng dụng tài chính cần yêu cầu quyền xem giao dịch. Client dùng JAR để ký authorization request, gửi request qua PAR và dùng PKCE cho authorization code.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    actor U as Người dùng
    participant RS as Resource Server

    C->>C: Tạo state, nonce, PKCE verifier/challenge
    C->>C: Tạo và ký Request Object (JAR)
    C->>AS: PAR request với Request Object
    AS->>AS: Xác minh client, chữ ký, redirect URI, scope, thời hạn
    AS-->>C: request_uri + expires_in
    C->>AS: Browser authorization request với request_uri
    AS->>AS: Tra cứu request_uri, kiểm tra còn hạn và đúng client
    AS->>U: Xác thực và hiển thị consent
    U-->>AS: Chấp thuận
    AS-->>C: Authorization code
    C->>AS: Token request + PKCE verifier
    AS->>AS: Kiểm tra code, client, redirect binding, PKCE
    AS-->>C: Access token
    C->>RS: API request với access token
    RS->>RS: Xác minh issuer, audience, scope và policy
    RS-->>C: Kết quả API
~~~

Mỗi cơ chế có nhiệm vụ riêng:

- JAR bảo vệ tính toàn vẹn của authorization request.
- PAR đưa request đến AS qua endpoint chuyên dụng và tạo request_uri.
- PKCE ràng buộc authorization code với client transaction.
- State liên kết callback với giao dịch ban đầu.
- OIDC nonce được dùng nếu client thực hiện authentication request và cần xác minh ID token.
- RS vẫn kiểm tra access token và quyền nghiệp vụ.

Nếu bỏ bất kỳ kiểm tra nền tảng nào, các extension còn lại không tự bù được lỗ hổng đó.

## 13. Ví dụ DPoP không thay thế audience và scope

Giả sử client có DPoP-bound access token dành cho orders API, với scope orders.read. Client ký proof hợp lệ cho request GET đến orders API. Request có thể qua kiểm tra DPoP nhưng vẫn bị từ chối nếu:

- Issuer của token không được orders API tin cậy.
- Audience của token chỉ dành cho profile API.
- Token đã hết hạn hoặc bị thu hồi theo cơ chế status.
- Request thực hiện thao tác orders.cancel nhưng token chỉ có orders.read.
- Người dùng không có quyền truy cập đơn hàng thuộc tenant khác.

DPoP chứng minh request hiện tại được ký bằng khóa gắn với token; nó không làm token đúng audience hoặc mở rộng scope.

## 14. Ví dụ mTLS không thay thế client authorization

Một workload kết nối đến token endpoint bằng certificate hợp lệ. AS xác thực certificate và nhận diện client. Tuy nhiên, client vẫn có thể bị từ chối nếu:

- Client không được đăng ký grant đang yêu cầu.
- Client không được cấp scope/resource đó.
- Certificate không được ánh xạ đến client ID trong request.
- Token request chứa tham số không hợp lệ hoặc grant không còn active.

Khi gọi RS, certificate binding hợp lệ vẫn không cho phép workload truy cập mọi tenant. RS phải kiểm tra token audience, quyền workload và policy dữ liệu.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng JAR ký request nên không cần kiểm tra redirect URI | Client có thể ký một URI chưa được phép hoặc bị open redirect. | Xác minh chữ ký và vẫn so khớp redirect URI với registration. |
| Cho rằng PAR làm request an toàn tuyệt đối | request_uri có thể sai client, hết hạn hoặc bị lạm dụng nếu quản lý kém. | Ràng buộc request_uri, TTL, client và replay policy. |
| Dùng JAR/PAR rồi bỏ PKCE | Authorization code vẫn có thể bị đánh cắp/đổi trong một số kịch bản. | Bật PKCE cho public client và các profile yêu cầu. |
| Dùng PKCE rồi bỏ state/nonce | Mất liên kết transaction hoặc bảo vệ OIDC response cần thiết. | Giữ state và nonce theo đúng vai trò. |
| Coi authorization_details là consent | Request có cấu trúc nhưng người dùng chưa chấp thuận. | Hiển thị consent và kiểm tra policy; RS đối chiếu details được cấp. |
| Coi resource parameter là audience đã xác minh | Token có thể bị dùng nhầm API. | RS kiểm tra audience thực tế trong token/introspection. |
| Coi DPoP proof hợp lệ là token hợp lệ | Token sai issuer/audience/scope vẫn bị chấp nhận. | Xác minh access token và DPoP proof độc lập. |
| Coi mTLS certificate là quyền API | Workload xác thực được nhưng có thể không có permission. | Kiểm tra client registration, token và policy. |
| Dùng token exchange để nâng scope | Downstream service nhận quyền vượt giới hạn. | AS giới hạn subject, actor, audience, scope và policy. |
| Bỏ qua duplicate parameter | Parameter pollution tạo request mơ hồ hoặc bypass validation. | Reject hoặc xử lý đúng grammar/profile, không chọn giá trị tùy tiện. |
| Tự downgrade khi extension lỗi | Request tiếp tục bằng cơ chế yếu hơn policy dự định. | Dừng an toàn nếu extension là yêu cầu bắt buộc. |
| Tin extension parameter không được cấu hình | Client có thể tác động hành vi AS không được dự kiến. | Allowlist extension, validate schema và capability. |
| Bỏ qua TLS vì request đã ký | Token/metadata vẫn có thể bị lộ hoặc endpoint bị giả mạo. | Bắt buộc HTTPS và xác minh endpoint/certificate. |
| Cho rằng gateway đã kiểm tra nên RS không cần policy | Đường gọi trực tiếp hoặc lỗi gateway có thể bỏ qua kiểm tra. | Bảo vệ trust boundary và kiểm tra quyền tại service sở hữu dữ liệu. |

## 16. Ma trận kiểm thử

Kiểm thử extension cần xác nhận cả cơ chế extension và các kiểm tra nền tảng.

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | JAR có chữ ký sai hoặc khóa không thuộc client | AS từ chối request. |
| 2 | JAR ký hợp lệ nhưng redirect URI chưa đăng ký | AS từ chối; chữ ký không thay registration check. |
| 3 | JAR có audience sai hoặc đã hết hạn | AS từ chối Request Object. |
| 4 | JAR và query chứa tham số xung đột | AS áp dụng precedence đã định hoặc từ chối; không trộn giá trị mơ hồ. |
| 5 | PAR request dùng client không hợp lệ | AS từ chối theo client authentication/registration policy. |
| 6 | request_uri hết hạn hoặc thuộc client khác | AS từ chối. |
| 7 | PAR request có scope vượt policy | AS từ chối hoặc yêu cầu consent/approval phù hợp; không tự cấp. |
| 8 | Authorization response thiếu/sai state | Client từ chối callback. |
| 9 | Token request có PKCE verifier sai | AS từ chối đổi authorization code. |
| 10 | OIDC ID token có nonce không khớp | Client từ chối ID token. |
| 11 | RAR có type không hỗ trợ hoặc field sai schema | AS từ chối/không cấp quyền đó. |
| 12 | RAR hợp lệ nhưng người dùng không consent | AS không cấp authorization tương ứng. |
| 13 | DPoP proof ký đúng nhưng htm/htu không khớp request | RS/AS từ chối proof. |
| 14 | DPoP proof cũ bị replay | RS/AS phát hiện theo replay policy và từ chối. |
| 15 | DPoP-bound token gửi không có proof phù hợp | RS từ chối. |
| 16 | DPoP proof hợp lệ nhưng token sai audience | RS từ chối token. |
| 17 | mTLS certificate hợp lệ nhưng client không có scope | AS/RS từ chối quyền. |
| 18 | Token exchange yêu cầu audience/scope vượt policy | AS từ chối hoặc cấp token bị giới hạn theo policy. |
| 19 | Client tự thêm extension parameter không hỗ trợ | AS từ chối hoặc bỏ qua đúng theo profile; không thay đổi quyền ngoài dự kiến. |
| 20 | Extension bắt buộc không khả dụng | Client dừng an toàn, không âm thầm downgrade. |
| 21 | Access token hợp lệ nhưng principal không có quyền trên object | RS từ chối theo business authorization. |
| 22 | RS không thể kiểm tra status/revocation theo policy bắt buộc | Xử lý fail-closed hoặc lỗi có kiểm soát. |

## 17. Checklist thiết kế và vận hành

**Nền tảng OAuth/OIDC**

- [ ] Issuer, metadata, authorization endpoint, token endpoint và JWKS được lấy từ nguồn tin cậy.
- [ ] Client registration và redirect URI được kiểm tra chính xác.
- [ ] HTTPS được dùng cho mọi endpoint production.
- [ ] State, PKCE và OIDC nonce được dùng/kiểm tra đúng vai trò.
- [ ] Response type, response mode, grant, scope và resource nằm trong policy.
- [ ] Duplicate/conflicting parameter được phát hiện và xử lý rõ ràng.

**JAR/PAR/RAR và request extensions**

- [ ] JAR signature, key ownership, issuer, audience, thời hạn và replay được xác minh.
- [ ] Tham số trong Request Object không bị trộn mơ hồ với tham số bên ngoài.
- [ ] PAR request được ràng buộc với client, có TTL ngắn và request_uri được kiểm soát.
- [ ] RAR authorization_details được schema-validate, consent và enforce tại RS.
- [ ] Extension chỉ được bật khi client/AS/RS có capability và semantics thống nhất.
- [ ] Không downgrade âm thầm khi extension bắt buộc thất bại.

**Token và Resource Server**

- [ ] Resource indicator không thay thế audience validation.
- [ ] Access token được xác minh issuer, audience, thời hạn, chữ ký/active status và token type.
- [ ] DPoP proof được kiểm tra method, URI, time, jti, ath, nonce và key binding khi áp dụng.
- [ ] mTLS certificate được xác minh và ánh xạ đúng client; trust proxy không dựa vào header giả.
- [ ] Token exchange giới hạn subject, actor, audience và scope theo policy.
- [ ] RS kiểm tra scope/authorization details và policy trên resource/action cụ thể.
- [ ] Có cơ chế revocation/status, audit, rate limit và xử lý lỗi phù hợp.

Extension giúp giải quyết các rủi ro cụ thể: JAR bảo vệ nội dung request, PAR đẩy request qua endpoint chuyên dụng, RAR mô tả quyền chi tiết, DPoP/mTLS ràng buộc token với người gửi, còn token exchange cấp token cho ngữ cảnh downstream được phép. Chúng không thay thế client registration, redirect URI validation, state/PKCE/nonce, consent, audience, scope, token validation hay business authorization. Hãy ghi rõ mỗi extension bảo vệ điều gì, kiểm tra ở thành phần nào và kiểm thử cả trường hợp extension hợp lệ nhưng request vẫn không được phép.
