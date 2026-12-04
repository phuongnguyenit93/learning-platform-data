# Chuẩn bị response_type=code, client_id, redirect_uri và scope

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, Authorization Code bắt đầu bằng một authorization request từ client đến authorization server. Request này cho biết ứng dụng nào đang yêu cầu quyền, muốn nhận loại phản hồi nào, sẽ nhận phản hồi ở địa chỉ nào và cần những scope nào. Cấu hình chính xác các tham số giúp authorization server áp dụng đúng chính sách, người dùng hiểu quyền được yêu cầu và client nhận authorization code tại đúng nơi.

OAuth 2.0 là framework ủy quyền; OpenID Connect (OIDC) bổ sung lớp xác thực danh tính trên OAuth 2.0. Vì vậy, một request có thể chỉ xin quyền truy cập API bằng OAuth hoặc đồng thời yêu cầu xác thực người dùng bằng OIDC. Bài học tập trung vào chuẩn bị authorization request với response_type=code, client_id, redirect_uri và scope, cùng các tham số bảo vệ giao dịch như state, PKCE và nonce. Phạm vi là bảo mật ứng dụng và dịch vụ nói chung cho web, SPA, mobile và workload; không phụ thuộc Java hoặc Spring Security.

## 1. Authorization request nằm ở đâu trong luồng?

Authorization Code Flow tách việc người dùng tương tác với authorization server khỏi việc client đổi authorization code lấy token. Client chuyển trình duyệt hoặc user agent đến authorization endpoint. Người dùng xác thực tại authorization server, xem consent nếu cần và quyết định có cấp quyền hay không. Nếu request được chấp thuận, authorization server chuyển user agent về redirect URI đã đăng ký, kèm authorization code và state nếu client đã gửi state.

~~~mermaid
sequenceDiagram
    participant U as Người dùng / User Agent
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Bắt đầu đăng nhập hoặc kết nối tài khoản
    C->>C: Tạo state, PKCE verifier và challenge
    C->>U: Chuyển đến authorization endpoint
    U->>AS: Authorization request
    AS->>U: Xác thực và hiển thị consent khi cần
    AS->>U: Redirect về redirect_uri với code và state
    U->>C: Callback chứa authorization response
    C->>C: Kiểm tra state và giao dịch
    C->>AS: Đổi code và PKCE verifier tại token endpoint
    AS->>C: Access token và có thể có ID/refresh token
    C->>API: Gọi API bằng access token
~~~

Authorization request đi qua front-channel, thường là trình duyệt. Vì các tham số trong URL có thể xuất hiện trong lịch sử, log và hệ thống trung gian, không được đặt client secret, access token hay refresh token vào request này. Authorization code được trả về qua redirect chỉ là mã dùng để đổi token; client phải xử lý nó như dữ liệu nhạy cảm và không ghi vào log.

Authorization endpoint phải được lấy từ cấu hình tin cậy hoặc metadata discovery của issuer đã chọn. Client không nên nhận một authorization endpoint tùy ý từ tham số do người dùng kiểm soát, vì điều đó có thể dẫn đến gửi yêu cầu hoặc thông tin giao dịch đến máy chủ giả mạo.

## 2. Bốn tham số cốt lõi

Một authorization request sử dụng Authorization Code thường có các tham số chính:

| Tham số | Vai trò | Cách chuẩn bị |
|---|---|---|
| response_type | Chọn kiểu phản hồi mong muốn | Đặt là code cho Authorization Code Flow |
| client_id | Xác định client đã đăng ký | Dùng đúng ID được authorization server cấp cho ứng dụng và môi trường |
| redirect_uri | Xác định địa chỉ nhận authorization response | Dùng URI đã đăng ký, so khớp chính xác |
| scope | Nêu các quyền hoặc thông tin được yêu cầu | Chỉ yêu cầu phạm vi cần thiết; với OIDC phải có openid |

Ví dụ, một ứng dụng lịch muốn người dùng đăng nhập bằng OIDC và cho phép đọc lịch có thể gửi:

~~~text
response_type=code
client_id=calendar-web-prod
redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
scope=openid%20profile%20calendar.read
~~~

Các giá trị trên là minh họa. Tên miền, client ID và scope thực tế phải do hệ thống triển khai đăng ký và quản trị. Trong URL, các giá trị có ký tự đặc biệt hoặc khoảng trắng phải được percent-encode đúng cách.

Bốn tham số có quan hệ với nhau nhưng không thay thế cho nhau. response_type quyết định kiểu response; client_id xác định ứng dụng; redirect_uri xác định nơi gửi kết quả; scope mô tả quyền hoặc thông tin được yêu cầu. Một request hợp lệ vẫn cần thêm các kiểm soát bảo vệ giao dịch như state và PKCE.

## 3. response_type=code: chọn Authorization Code

response_type cho authorization server biết client muốn nhận kiểu phản hồi nào. Với Authorization Code Flow, giá trị là **code**. Nếu client gửi một response_type không được đăng ký hoặc không được server hỗ trợ, authorization server phải từ chối request theo quy tắc của mình.

Ví dụ:

~~~text
response_type=code
~~~

Authorization server trả authorization code qua redirect URI sau khi người dùng và policy cho phép. Code có thời hạn ngắn, gắn với client và redirect URI theo quy trình cấp phát, đồng thời chỉ được sử dụng một lần. Client gửi code đến token endpoint để đổi lấy token; code không phải access token và không được gửi đến resource server như bearer credential.

Authorization Code Flow được dùng rộng rãi cho web backend, SPA và mobile. Public client như SPA hoặc mobile cần PKCE vì không thể bảo vệ client secret trong môi trường người dùng kiểm soát. Confidential client như backend có thể xác thực tại token endpoint theo phương thức đã đăng ký; vẫn nên dùng PKCE để tăng khả năng bảo vệ authorization code.

Không nên chọn Implicit Flow cho ứng dụng mới. Việc trả access token trực tiếp trong front-channel làm tăng nguy cơ token bị lộ. Authorization Code kết hợp PKCE là lựa chọn hiện đại cho các client tương tác.

## 4. client_id: xác định đúng ứng dụng

client_id là định danh công khai của một client registration. Nó cho authorization server biết request đến từ registration nào để tra cứu redirect URI, grant type, scope được phép, phương thức xác thực client và các policy liên quan.

client_id không phải mật khẩu. Nó có thể xuất hiện trong mã ứng dụng, cấu hình frontend hoặc authorization URL. Việc biết client_id không đủ để lấy token. Với confidential client, client còn phải xác thực tại token endpoint theo phương thức đã đăng ký. Với public client, server không thể dựa vào secret nhúng trong ứng dụng; cần dùng PKCE và các kiểm soát phù hợp.

Một hệ thống có thể có nhiều client registration:

| Client | Loại | Môi trường | Mục đích |
|---|---|---|---|
| calendar-web-dev | Confidential | Development | Kiểm thử backend web |
| calendar-web-prod | Confidential | Production | Người dùng truy cập ứng dụng thật |
| calendar-spa-prod | Public | Production | Ứng dụng chạy trong trình duyệt |
| calendar-mobile-prod | Public | Production | Ứng dụng trên thiết bị di động |

Client phải dùng client_id tương ứng với đúng registration. Không lấy ID của staging rồi gửi redirect URI production, hoặc dùng một ID chung cho các ứng dụng có mô hình tin cậy khác nhau. Việc tách registration giúp giới hạn quyền và thu hồi độc lập khi có sự cố.

client_id cũng không phải định danh người dùng. Người dùng được xác định trong OIDC qua claim subject của ID token sau khi client xác minh token. Không dùng client_id để kết luận ai đang đăng nhập hoặc người dùng có quyền nghiệp vụ gì.

## 5. redirect_uri: nơi nhận authorization response

redirect_uri là địa chỉ authorization server chuyển user agent về sau khi xử lý authorization request. Vì authorization response có thể chứa authorization code, URI này là một phần quan trọng của ranh giới tin cậy.

Client cần đăng ký trước các redirect URI hợp lệ. Khi gửi request, redirect_uri phải khớp chính xác với một URI đã đăng ký theo quy tắc của authorization server. Tránh wildcard, so khớp tiền tố hoặc xây dựng callback từ dữ liệu người dùng nhập. Redirect URI phải là URI tuyệt đối và không được chứa fragment. Với web callback trong môi trường thực tế, dùng HTTPS.

Ví dụ:

~~~text
https://app.example.com/oidc/callback
~~~

Nếu registration đã có URI trên, các giá trị khác như dưới đây không được mặc nhiên coi là tương đương:

~~~text
https://app.example.com/callback
https://app.example.com/oidc/callback/
https://app.example.com/oidc/callback?next=https://other.example
~~~

Sự khác nhau về path, dấu gạch chéo cuối hoặc query có thể làm URI không còn khớp. Client nên gửi đúng chuỗi URI đã cấu hình và không tự biến đổi URI giữa lúc khởi tạo request và đổi code tại token endpoint.

OAuth 2.0 cho phép một số trường hợp bỏ redirect_uri khi chỉ có một URI được đăng ký, nhưng client hiện đại nên gửi rõ redirect_uri trong authorization request và dùng cùng giá trị khi đổi code. Authorization server phải kiểm tra giá trị nhận được theo registration và ràng buộc code với URI đã dùng.

### Redirect URI theo loại ứng dụng

- **Web backend:** dùng HTTPS callback trên domain do tổ chức kiểm soát. Backend nhận code qua callback, xác minh state rồi đổi code tại token endpoint.
- **SPA:** dùng callback cụ thể trên origin của ứng dụng. CORS origin và redirect URI là hai cấu hình riêng; bật CORS không thay thế kiểm tra redirect URI.
- **Mobile:** dùng redirect URI được nền tảng và authorization server hỗ trợ, chẳng hạn claimed HTTPS link hoặc URI scheme đã liên kết với ứng dụng. Ưu tiên trình duyệt hệ thống và PKCE.
- **Service-to-service:** client_credentials thường không cần redirect URI vì không có user-agent redirect. Không thêm redirect URI chỉ để làm registration trông giống client tương tác.

Open redirect trên domain của ứng dụng có thể làm suy yếu bảo vệ redirect ngay cả khi URI đã được đăng ký chính xác. Callback và mọi điểm chuyển tiếp sau callback phải tránh chuyển hướng đến đích tùy ý.

## 6. scope: yêu cầu quyền tối thiểu

scope là danh sách các chuỗi biểu thị quyền hoặc nhóm thông tin client muốn được cấp. Trong authorization request OAuth 2.0, scope được biểu diễn bằng các giá trị phân cách bởi khoảng trắng; khi đưa vào URL, khoảng trắng phải được mã hóa.

Ví dụ:

~~~text
scope=openid%20profile%20calendar.read
~~~

Trong đó:

- **openid** yêu cầu một giao dịch xác thực theo OIDC. Đây là scope bắt buộc để một request được coi là OIDC Authentication Request.
- **profile** yêu cầu nhóm claim hồ sơ theo định nghĩa OIDC, nếu provider hỗ trợ và policy cho phép.
- **calendar.read** là ví dụ scope do hệ thống API định nghĩa để đọc lịch.

Scope có phân biệt chữ hoa/chữ thường và ý nghĩa của scope API do authorization server cùng resource server thống nhất. Không nên giả định mọi provider đều có cùng tên scope hoặc cách ánh xạ scope sang quyền. Client phải đọc và xử lý granted scope thực tế trong token response hoặc theo cơ chế provider hỗ trợ.

Cần phân biệt:

- **Requested scope:** scope client gửi trong authorization request.
- **Granted scope:** scope authorization server cấp sau khi áp dụng policy và consent.
- **Effective permission:** quyền API thực tế cho phép sau khi kiểm tra token, tài nguyên và quy tắc nghiệp vụ.

Nếu client yêu cầu calendar.read và calendar.write nhưng người dùng chỉ chấp thuận quyền đọc, client phải xử lý trạng thái chỉ có quyền đọc. Resource server cũng phải kiểm tra scope và quyền trên lịch cụ thể; scope đọc lịch không có nghĩa người dùng được đọc lịch của mọi tài khoản.

### Yêu cầu scope theo nhu cầu

Một số nguyên tắc thực tế:

- Chỉ yêu cầu scope cần cho chức năng người dùng đang thực hiện.
- Tránh yêu cầu quyền ghi, xóa hoặc quản trị nếu chức năng chỉ cần đọc.
- Giải thích rõ cho người dùng vì sao ứng dụng cần quyền đó.
- Không suy diễn rằng scope có trong request chắc chắn sẽ được cấp.
- Xử lý trường hợp người dùng từ chối consent hoặc chỉ cấp một phần quyền.
- Rà soát scope khi chức năng thay đổi và thu hồi quyền không còn cần thiết.

Scope không thay thế audience. Scope nói về loại quyền, còn audience xác định resource server hoặc bên nhận token. Một token có scope calendar.read vẫn phải được cấp cho API lịch đúng audience; API khác không nên chấp nhận token đó chỉ vì tên scope có vẻ phù hợp.

## 7. Các tham số bảo vệ giao dịch: state, PKCE và nonce

Ngoài bốn tham số cốt lõi, authorization request cần các tham số bảo vệ giao dịch.

### state

state là giá trị do client tạo để liên kết authorization response với giao dịch đã khởi tạo. Client tạo state khó đoán, lưu cùng trạng thái giao dịch và so sánh giá trị nhận lại trong callback. Nếu state không khớp hoặc giao dịch đã hết hạn, client phải từ chối response.

state giúp phòng chống CSRF và việc tráo phản hồi giữa các giao dịch. Không dùng một state tĩnh cho mọi lần đăng nhập. Cần gắn state với phiên hoặc ngữ cảnh trình duyệt phù hợp và chỉ sử dụng một lần.

### PKCE

PKCE (Proof Key for Code Exchange) ràng buộc authorization code với client đã khởi tạo giao dịch. Client tạo code_verifier ngẫu nhiên, tính code_challenge và gửi challenge trong authorization request. Khi đổi code, client gửi verifier gốc để authorization server kiểm tra.

Ví dụ tham số:

~~~text
code_challenge=BASE64URL_SHA256_CODE_VERIFIER
code_challenge_method=S256
~~~

Nên sử dụng S256. Client phải giữ code_verifier bí mật trong suốt giao dịch và không đưa verifier vào URL. Nếu code bị chặn hoặc sao chép nhưng kẻ tấn công không có verifier, họ không thể đổi code thành token. PKCE không thay thế state; hai cơ chế giải quyết những rủi ro khác nhau.

### nonce trong OIDC

nonce là giá trị client tạo và gửi trong Authentication Request OIDC. Provider đưa nonce tương ứng vào ID token. Client kiểm tra nonce sau khi xác minh chữ ký và các claim của ID token để liên kết token với yêu cầu xác thực ban đầu, qua đó giảm nguy cơ phát lại hoặc tráo ID token.

nonce không phải tham số bắt buộc của mọi authorization request OAuth thuần túy. Nó thuộc quy trình xác thực OIDC. Client cần lưu nonce theo giao dịch và từ chối ID token nếu nonce không khớp khi request đã gửi nonce.

## 8. Authorization request OIDC và OAuth thuần túy

OAuth 2.0 và OIDC có thể dùng cùng Authorization Code Flow nhưng mục đích request khác nhau.

| Nội dung | OAuth 2.0 ủy quyền | OIDC xác thực |
|---|---|---|
| Mục đích | Cấp quyền truy cập resource | Xác thực người dùng và có thể cấp quyền truy cập |
| Scope | Scope API hoặc quyền do hệ thống định nghĩa | Phải có openid; có thể thêm profile, email hoặc scope API |
| Kết quả quan trọng | Authorization code rồi access token | Authorization code rồi ID token và có thể access/refresh token |
| Danh tính người dùng | Không được chuẩn hóa chỉ từ access token | ID token chứa claim danh tính theo OIDC |
| nonce | Không phải tham số OAuth cốt lõi | Dùng để ràng buộc kết quả xác thực với request |

Ví dụ một request OAuth thuần túy để đọc lịch:

~~~text
response_type=code
client_id=calendar-api-client
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
scope=calendar.read
state=RANDOM_TRANSACTION_STATE
code_challenge=CHALLENGE_VALUE
code_challenge_method=S256
~~~

Ví dụ request OIDC để đăng nhập và đọc lịch:

~~~text
response_type=code
client_id=calendar-web-prod
redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
scope=openid%20profile%20calendar.read
state=RANDOM_TRANSACTION_STATE
nonce=RANDOM_OIDC_NONCE
code_challenge=CHALLENGE_VALUE
code_challenge_method=S256
~~~

Các giá trị state, nonce, challenge trong ví dụ chỉ là chỗ giữ chỗ. Client phải sinh giá trị ngẫu nhiên phù hợp cho từng giao dịch và lưu thông tin liên kết ở nơi an toàn. Với OIDC, provider có thể trả ID token ở token response sau khi code được đổi thành công.

## 9. Ví dụ authorization URL hoàn chỉnh

Giả sử authorization endpoint đã được lấy từ issuer đáng tin cậy là:

~~~text
https://identity.example.com/oauth2/authorize
~~~

Một URL minh họa có thể có dạng:

~~~text
https://identity.example.com/oauth2/authorize?response_type=code&client_id=calendar-web-prod&redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback&scope=openid%20profile%20calendar.read&state=st_7F4k_example&nonce=n_2P9m_example&code_challenge=Z2VuZXJhdGVkLWNoYWxsZW5nZQ&code_challenge_method=S256
~~~

URL này minh họa cấu trúc, không phải request production có thể sao chép và sử dụng. State, nonce và challenge phải được tạo bằng bộ sinh số ngẫu nhiên mật mã; code_challenge phải thực sự được tính từ code_verifier tương ứng. Tên miền, client ID, redirect URI và scope phải khớp cấu hình thực tế.

Trình duyệt sẽ điều hướng người dùng đến authorization endpoint. Authorization server xác minh client và redirect URI, kiểm tra grant và scope, yêu cầu người dùng xác thực và hiển thị consent khi policy yêu cầu. Nếu request không hợp lệ, server trả lỗi theo authorization response hoặc hiển thị lỗi phù hợp mà không chuyển code đến một redirect URI chưa được xác minh.

## 10. Xử lý authorization response tại callback

Khi người dùng hoàn tất hoặc từ chối yêu cầu, authorization server chuyển user agent về redirect URI. Response thành công thường chứa code và state; response lỗi có thể chứa error, error_description và state.

Ví dụ response thành công:

~~~text
https://app.example.com/oidc/callback?code=AUTHORIZATION_CODE&state=st_7F4k_example
~~~

Client cần thực hiện các bước:

1. Tìm giao dịch đang chờ tương ứng với state và xác minh state nhận về khớp chính xác.
2. Kiểm tra giao dịch chưa hết hạn, chưa được xử lý và thuộc đúng phiên hoặc ngữ cảnh đã khởi tạo.
3. Nếu response chứa error, xử lý lỗi và không cố đổi code.
4. Nếu response có code, gửi code đến đúng token endpoint đã cấu hình, kèm redirect_uri và code_verifier nếu dùng PKCE.
5. Với confidential client, xác thực client theo phương thức đã đăng ký tại token endpoint.
6. Xử lý token response và xác minh ID token nếu request là OIDC.

Không dùng authorization code sau khi đã đổi thành công. Không ghi code hoặc toàn bộ callback URL vào log. Callback cần tránh tải script hoặc nội dung bên thứ ba không cần thiết trước khi loại bỏ dữ liệu nhạy cảm khỏi URL. Sau khi xử lý, ứng dụng có thể chuyển người dùng đến trang sạch không chứa code và state.

Nếu ứng dụng hỗ trợ nhiều authorization server, client cần ràng buộc giao dịch với issuer dự kiến và xác minh response theo issuer đó để giảm nguy cơ mix-up. Không để một callback chung tự chọn token endpoint dựa trên dữ liệu không đáng tin cậy từ query.

## 11. Những tham số tùy chọn và policy của provider

Authorization request có thể có thêm tham số tùy chọn hoặc extension. Chỉ sử dụng khi provider hỗ trợ và client hiểu rõ tác dụng:

- **response_mode:** chỉ định cách authorization response được trả về, chẳng hạn query hoặc form_post nếu được hỗ trợ. Không tự ý chọn mode không tương thích với callback.
- **prompt (OIDC):** gợi ý hành vi tương tác đăng nhập, ví dụ yêu cầu xác thực lại hoặc không hiển thị màn hình đăng nhập nếu có phiên phù hợp. Provider quyết định theo quy tắc OIDC và policy.
- **login_hint (OIDC):** gợi ý định danh đăng nhập để cải thiện trải nghiệm; không phải bằng chứng xác thực.
- **max_age (OIDC):** yêu cầu thời gian tối đa kể từ lần xác thực người dùng gần nhất; client cần kiểm tra claim auth_time trong ID token khi áp dụng.
- **acr_values (OIDC):** yêu cầu mức hoặc ngữ cảnh xác thực cụ thể nếu provider hỗ trợ; client cần hiểu cách provider ánh xạ giá trị.
- **resource hoặc audience extension:** một số hệ thống dùng tham số mở rộng để chỉ định resource server đích. Đây không phải tham số có thể giả định giống nhau ở mọi provider.

Không thêm tham số chỉ vì thấy nó trong ví dụ trên Internet. Client cần xác nhận tham số thuộc chuẩn nào, provider có hỗ trợ không, có yêu cầu policy nào và response được xác minh ra sao. Các tham số tùy chọn không thay thế response_type, client_id, redirect_uri, scope, state hoặc PKCE.

## 12. Các lỗi thường gặp khi chuẩn bị request

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng response_type không phù hợp | Server từ chối hoặc client nhận response không mong muốn | Dùng code cho Authorization Code Flow |
| Dùng nhầm client_id | Áp dụng sai registration, scope hoặc redirect URI | Chọn ID theo đúng ứng dụng và môi trường |
| redirect_uri không khớp | Request bị từ chối hoặc có nguy cơ chuyển response sai nơi nếu server cấu hình lỏng | So khớp chính xác với URI đã đăng ký |
| Dùng wildcard redirect | Authorization code có thể bị chuyển đến callback ngoài ý muốn | Chỉ đăng ký callback cụ thể |
| scope quá rộng | Người dùng cấp quyền vượt nhu cầu, tăng tác động khi token bị lộ | Least privilege và consent rõ ràng |
| Quên openid khi muốn đăng nhập OIDC | Request không phải OIDC Authentication Request hợp lệ | Thêm scope openid |
| Không có state hoặc state dùng lại | Tăng nguy cơ CSRF và tráo response | State ngẫu nhiên, gắn giao dịch, dùng một lần |
| Bỏ PKCE ở public client | Authorization code bị chặn có thể bị đổi thành token | Bắt buộc PKCE S256 cho public client |
| Gửi client secret trong authorization URL | Secret có thể lộ qua browser history và log | Xác thực confidential client ở token endpoint |
| Dùng nonce như state | Không kiểm soát đúng cả hai rủi ro | Tạo và xác minh state, nonce độc lập |
| Không xử lý granted scope | Client có thể gọi chức năng chưa được cấp quyền | Đọc token response và xử lý quyền thực tế |

## 13. Checklist trước khi chuyển user agent đến authorization endpoint

Trước khi điều hướng người dùng, client nên xác nhận:

- [ ] Authorization endpoint thuộc issuer đã được cấu hình và tin cậy.
- [ ] response_type được đặt là code.
- [ ] client_id đúng registration, đúng môi trường và đúng loại ứng dụng.
- [ ] redirect_uri là URI tuyệt đối, đã đăng ký chính xác và dùng HTTPS cho web production.
- [ ] scope chỉ bao gồm quyền cần thiết; nếu yêu cầu OIDC thì có openid.
- [ ] state được sinh ngẫu nhiên, lưu theo giao dịch và có thể xác minh ở callback.
- [ ] Public client sử dụng PKCE S256; code_verifier được giữ bí mật.
- [ ] Nếu dùng OIDC, nonce được sinh, lưu và kiểm tra trong ID token.
- [ ] Không có client secret, access token hoặc refresh token trong authorization URL.
- [ ] Client có thể xử lý consent bị từ chối, scope cấp một phần, lỗi callback và giao dịch hết hạn.
- [ ] Có cơ chế ngăn xử lý lặp authorization response và không ghi code vào log.

## 14. Những điểm cần ghi nhớ

- Authorization request khởi đầu Authorization Code Flow tại authorization endpoint.
- response_type=code yêu cầu authorization code; client đổi code tại token endpoint để nhận token.
- client_id xác định registration, không phải secret và cũng không phải định danh người dùng.
- redirect_uri xác định nơi nhận response và phải khớp URI đã đăng ký; không dùng wildcard hoặc open redirect.
- scope mô tả quyền hoặc claim được yêu cầu; requested scope có thể khác granted scope và effective permission.
- OIDC Authentication Request phải có scope openid; nonce liên kết ID token với request.
- state liên kết callback với giao dịch client khởi tạo; PKCE ràng buộc authorization code với code_verifier.
- Authorization URL là front-channel; không đặt secret hoặc token vào URL.
- Client phải xác minh callback, xử lý lỗi và đổi code đúng token endpoint trước khi sử dụng token.

Khi chuẩn bị authorization request, hãy kiểm tra đồng thời danh tính client, nơi nhận phản hồi, quyền cần xin và dữ liệu liên kết giao dịch. Cấu hình đúng các thành phần này tạo nền tảng để Authorization Code Flow hoạt động an toàn trên web, mobile và các ứng dụng dịch vụ có tương tác người dùng.

