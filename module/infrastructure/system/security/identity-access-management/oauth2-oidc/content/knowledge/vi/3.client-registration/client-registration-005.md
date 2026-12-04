# Grant type, response type và phương thức xác thực client

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó đi sâu vào authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công. Các kiến thức được áp dụng cho ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào ba cấu hình thường gặp khi đăng ký một OAuth client:

- **Grant type**: client được phép dùng cơ chế nào để nhận token.
- **Response type**: client yêu cầu authorization server trả loại kết quả nào ở authorization endpoint.
- **Client authentication method**: client chứng minh danh tính của chính ứng dụng như thế nào tại endpoint cần xác thực client, thường là token endpoint.

Ba khái niệm liên quan nhưng không thể thay thế nhau. Chọn sai hoặc cấu hình rộng hơn nhu cầu có thể làm tăng bề mặt tấn công, khiến token được cấp theo luồng không phù hợp hoặc khiến authorization server không thể xác minh đúng client.

Sau bài học, người học có thể:

- Phân biệt được grant type, response type và phương thức xác thực client.
- Giải thích được các grant type thường dùng và giới hạn của từng loại.
- Đọc được response type trong OAuth 2.0 và OIDC, nhận diện code flow, implicit và hybrid flow.
- Chọn phương thức xác thực phù hợp cho confidential client và public client.
- Xác định các metadata quan trọng khi đăng ký client và kiểm tra cấu hình có khớp với kiến trúc ứng dụng hay không.

## 2. Ba khái niệm ở ba thời điểm khác nhau

Một giao dịch authorization code minh họa rõ sự khác biệt:

1. Tại authorization endpoint, client gửi **response_type=code** để yêu cầu authorization server trả authorization code qua redirect URI.
2. Sau khi nhận code, client gửi yêu cầu tới token endpoint với **grant_type=authorization_code** để đổi code lấy token.
3. Nếu client là confidential client, client còn phải xác thực tại token endpoint bằng phương thức đã đăng ký, ví dụ **client_secret_basic** hoặc **private_key_jwt**. Public client không có bí mật dài hạn để dùng làm client authentication và thường đăng ký phương thức **none**, đồng thời dùng PKCE.

| Thuộc tính | Grant type | Response type | Client authentication method |
|---|---|---|---|
| Câu hỏi | Client dùng cơ chế nào để nhận token? | Authorization endpoint trả kết quả nào qua user agent? | Client chứng minh danh tính ứng dụng ra sao? |
| Vị trí tiêu biểu | Token endpoint, tham số **grant_type** | Authorization endpoint, tham số **response_type** | Endpoint yêu cầu client authentication, thường là token endpoint |
| Ví dụ | **authorization_code**, **client_credentials**, **refresh_token** | **code**, **id_token**, **token**, tổ hợp hybrid | **client_secret_basic**, **private_key_jwt**, **tls_client_auth**, **none** |
| Ai quyết định? | Client đăng ký và authorization server cho phép | Client yêu cầu trong phạm vi response type đã đăng ký | Client đăng ký phương thức; authorization server kiểm tra theo chính sách |

Một số tham số khác cũng dễ bị nhầm:

- **scope** mô tả quyền hoặc nhóm thông tin client yêu cầu.
- **redirect_uri** xác định nơi authorization server được phép chuyển trình duyệt về.
- **response_mode** quy định cách trả authorization response, ví dụ query, fragment hoặc form_post. Nó không phải response type.
- **client_id** định danh client; bản thân giá trị này không phải bí mật và không chứng minh client sở hữu credential.
- **client_secret** là một loại credential của confidential client, không phải grant type hay response type.

## 3. Grant type: client nhận token bằng cách nào?

Grant type là loại cơ chế cấp quyền mà client dùng tại token endpoint hoặc trong một giao thức mở rộng. Authorization server phải kiểm tra grant type được phép cho client, điều kiện của grant và các ràng buộc liên quan trước khi phát hành token.

### 3.1. Authorization code grant

Đây là grant phổ biến cho ứng dụng có tương tác với người dùng. Client chuyển người dùng tới authorization endpoint; sau khi người dùng xác thực và chấp thuận theo chính sách, client nhận authorization code ở redirect URI rồi đổi code tại token endpoint.

Yêu cầu đổi code có dạng khái quát:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &code_verifier=CODE_VERIFIER

Nếu là confidential client, yêu cầu còn có client authentication theo phương thức đã đăng ký. Với public client, PKCE ràng buộc code với giao dịch ban đầu. Code phải ngắn hạn, dùng một lần, được ràng buộc với client và redirect URI tương ứng.

Trong hệ thống mới, nên dùng authorization code cùng PKCE cho cả public client và confidential client. PKCE đặc biệt quan trọng với ứng dụng native và SPA vì các ứng dụng này không thể bảo vệ client secret lâu dài.

### 3.2. Client credentials grant

Grant này dành cho giao tiếp máy với máy khi client đại diện cho chính workload hoặc ứng dụng dịch vụ, không đại diện cho người dùng đang tương tác. Client gửi credential của mình tới token endpoint để nhận access token.

Yêu cầu minh họa:

    POST /token
    Content-Type: application/x-www-form-urlencoded
    Authorization: Basic <client-credentials>

    grant_type=client_credentials
    &scope=inventory.read

Authorization server xác thực client, áp dụng chính sách cấp quyền và trả access token nếu hợp lệ. Refresh token thường không được cấp cho client credentials grant; workload có thể lấy access token mới bằng cách xác thực lại theo chính sách.

Chỉ confidential client có khả năng bảo vệ credential mới phù hợp với grant này. Không nhúng client secret vào mã JavaScript, ứng dụng mobile hay binary phân phối cho người dùng. Nếu một yêu cầu API phải được ủy quyền thay mặt người dùng cuối, cần mô hình có ngữ cảnh người dùng phù hợp thay vì dùng client credentials để giả lập danh tính người dùng.

### 3.3. Refresh token grant

Khi access token hết hạn, client có thể gửi refresh token tới token endpoint để xin access token mới nếu authorization server đã cấp refresh token và client còn đủ điều kiện sử dụng.

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=REFRESH_TOKEN

Client phải xác thực theo chính sách áp dụng cho client và refresh token. Authorization server có thể trả refresh token mới, xoay vòng token cũ, giới hạn scope hoặc từ chối nếu consent, phiên hay credential đã bị thu hồi.

Refresh token có giá trị cao vì thường sống lâu hơn access token. Cần lưu trữ an toàn, giới hạn đối tượng sử dụng, dùng rotation và phát hiện việc tái sử dụng token đã bị thay thế khi nhà cung cấp hỗ trợ. Không cấp refresh token chỉ vì client yêu cầu; việc cấp phụ thuộc loại client, grant, rủi ro và chính sách.

### 3.4. Device authorization grant

Device authorization grant (có grant identifier **urn:ietf:params:oauth:grant-type:device_code**) dành cho thiết bị có khả năng nhập liệu hoặc hiển thị hạn chế, chẳng hạn TV hoặc thiết bị chuyên dụng. Thiết bị xin device code và user code; người dùng dùng một thiết bị khác có trình duyệt để mở trang xác minh, nhập user code và hoàn tất xác thực/consent.

Thiết bị tiếp tục hỏi token endpoint theo interval và thời hạn được trả về. Client phải xử lý các trạng thái như đang chờ người dùng, người dùng từ chối, device code hết hạn và giới hạn tốc độ polling. Không được polling dồn dập khi authorization server yêu cầu chờ.

Device authorization grant phù hợp với thiết bị không thuận tiện để mở trình duyệt tương tác. Nó không phải cách thay thế chung cho authorization code flow trên ứng dụng web hoặc mobile có khả năng mở trình duyệt.

### 3.5. Các grant mở rộng

OAuth có thể được mở rộng bằng grant phục vụ nhu cầu liên hệ thống. Ví dụ, token exchange dùng grant identifier **urn:ietf:params:oauth:grant-type:token-exchange** để một thành phần đổi một security token lấy token khác theo chính sách; JWT bearer grant dùng **urn:ietf:params:oauth:grant-type:jwt-bearer** để dùng assertion dạng JWT làm cơ sở xin token. Các grant này yêu cầu kiểm tra issuer, audience, thời hạn, chữ ký, subject và quyền theo đặc tả tương ứng.

Chỉ bật grant mở rộng khi kiến trúc thực sự cần và authorization server hỗ trợ đúng đặc tả. Việc một sản phẩm có tên grant riêng không có nghĩa mọi client đều nên sử dụng; cần xác định ai phát hành assertion, ai xác minh, token mới dành cho audience nào và quyền được giới hạn ra sao.

### 3.6. Những grant không nên dùng cho thiết kế mới

- **Implicit grant** trả access token trực tiếp qua authorization response ở front channel. Cách này làm token dễ lộ qua trình duyệt, lịch sử, extension và các thành phần trung gian; không nên chọn cho hệ thống mới.
- **Resource owner password credentials grant** yêu cầu client thu thập mật khẩu người dùng rồi gửi tới authorization server. Nó làm client phải xử lý thông tin xác thực của người dùng, làm suy yếu ranh giới xác thực và không phù hợp với kiến trúc hiện đại.

Với ứng dụng người dùng, chọn authorization code với PKCE. Với workload không có người dùng, xem xét client credentials hoặc cơ chế workload identity được hỗ trợ. Các hệ thống cũ có thể còn gặp implicit/password grant vì lý do tương thích; cần có kế hoạch loại bỏ thay vì mở rộng sử dụng.

## 4. Response type: authorization endpoint trả kết quả nào?

Response type là tham số trong yêu cầu tới authorization endpoint. Nó cho biết client muốn nhận loại kết quả nào sau khi authorization server xử lý yêu cầu. Trong OAuth 2.0 cơ bản, response type **code** yêu cầu authorization code. OIDC định nghĩa thêm các response type có ID token và một số tổ hợp hybrid.

### 4.1. Response type code

Với **response_type=code**, authorization server trả authorization code qua redirect URI. Client đổi code ở token endpoint để nhận token. Đây là lựa chọn nên dùng cho luồng đăng nhập/ủy quyền tương tác mới.

Ví dụ một yêu cầu OIDC:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
      &scope=openid%20profile%20calendar.read
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

Ở đây **openid** kích hoạt yêu cầu OIDC; **profile** yêu cầu nhóm claim hồ sơ; **calendar.read** là scope API do hệ thống định nghĩa. State được client kiểm tra tại callback, nonce được kiểm tra trong ID token, còn code challenge được authorization server dùng để xác minh PKCE ở bước đổi code.

### 4.2. Response type chứa token hoặc ID token

OIDC Core định nghĩa các response type implicit như **id_token**, **id_token token**. Chúng trả ID token, hoặc ID token cùng access token, trực tiếp qua authorization response. Các response type này đưa token qua front channel và làm tăng bề mặt lộ lọt; không nên chọn cho thiết kế mới khi code flow với PKCE đáp ứng được nhu cầu.

Không được nhầm access token với ID token:

- Access token dành cho resource server để kiểm tra quyền truy cập API.
- ID token dành cho OIDC client để xác minh kết quả xác thực và chủ thể.

Việc có token trong response không có nghĩa token đó được phép dùng ở mọi nơi. Client vẫn phải xác minh ID token theo OIDC; API vẫn phải xác minh access token theo audience và chính sách của API.

### 4.3. Hybrid response type

OIDC định nghĩa hybrid flow với các response type kết hợp **code**, **id_token** và **token**, ví dụ **code id_token**, **code token** hoặc **code id_token token**. Một phần kết quả được trả qua authorization endpoint, trong khi authorization code tiếp tục được đổi tại token endpoint.

Hybrid flow có thể xuất hiện trong hệ thống cũ hoặc kiến trúc có yêu cầu đặc biệt về phản hồi front channel. Nó làm tăng số artifact và quy tắc phải xác minh, vì vậy không phải lựa chọn mặc định. Chỉ sử dụng khi có lý do giao thức rõ ràng, hiểu đầy đủ các kiểm tra OIDC và đã đánh giá rủi ro lộ token qua front channel.

### 4.4. Response type và response mode

Response type xác định **nội dung** authorization response; response mode xác định **cách truyền** phản hồi đó về client. Ví dụ:

| Thuộc tính | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| response_type | **code** | Authorization response chứa code |
| response_mode | **query** | Tham số phản hồi được gửi trong query string của redirect URI |
| response_mode | **form_post** | Phản hồi được gửi bằng form POST tới redirect URI |
| response_mode | **fragment** | Tham số phản hồi nằm trong URL fragment; thường gắn với các flow front-channel cũ |

Không tự chọn response mode chỉ theo sở thích giao diện. Hãy dùng giá trị được issuer hỗ trợ và đánh giá cách trình duyệt, proxy, log, lịch sử và ứng dụng nhận callback xử lý dữ liệu. Dù dùng mode nào, callback vẫn phải kiểm tra state và xử lý code/token như credential nhạy cảm.

## 5. Client authentication: ứng dụng chứng minh danh tính thế nào?

Client authentication là việc authorization server xác minh client đang kết nối có đúng là ứng dụng đã đăng ký hay không. Trong authorization code flow, confidential client thường xác thực tại token endpoint khi đổi code. Client authentication là danh tính của ứng dụng, khác với việc người dùng đăng nhập tại authorization server.

**Public client** như SPA hoặc ứng dụng native không thể giữ bí mật lâu dài. Việc nhúng một client secret vào JavaScript, ứng dụng mobile hoặc binary không biến nó thành bí mật. Public client thường dùng phương thức **none** tại token endpoint và phải bảo vệ authorization code bằng PKCE.

### 5.1. none

Phương thức **none** nghĩa là token endpoint không yêu cầu client chứng minh bằng shared secret hoặc khóa riêng theo cơ chế client authentication. Nó phù hợp với public client. Authorization server vẫn xác định client bằng client_id và kiểm tra các ràng buộc khác như redirect URI, grant type, PKCE và code đã được cấp cho client.

none không có nghĩa là bỏ xác minh mọi thứ hoặc cho phép client tùy ý nhận token. PKCE, redirect URI, state, kiểm tra code, scope và chính sách của authorization server vẫn có vai trò riêng.

### 5.2. client_secret_basic

Với **client_secret_basic**, client gửi client_id và client_secret trong HTTP Basic Authorization header theo quy tắc OAuth. Đây là phương thức phổ biến cho confidential client khi tổ chức có thể lưu giữ, bảo vệ và xoay vòng secret an toàn.

Secret cần có entropy đủ mạnh, chỉ được truyền qua TLS, lưu trong secret manager hoặc vùng lưu trữ bảo vệ tương đương, giới hạn người và tiến trình có thể truy cập, không ghi vào log và có quy trình xoay vòng/thu hồi. Không dùng chung một secret cho nhiều client hoặc nhiều môi trường nếu điều đó làm tăng phạm vi ảnh hưởng khi lộ credential.

### 5.3. client_secret_post

Với **client_secret_post**, client gửi client_id và client_secret trong body của yêu cầu token endpoint. Phương thức này tồn tại để hỗ trợ tương thích, nhưng cần thận trọng vì body có thể bị ghi vào log hoặc quan sát bởi middleware, proxy và hệ thống giám sát nếu cấu hình không an toàn.

Ưu tiên phương thức được issuer hỗ trợ có khả năng bảo vệ credential tốt hơn. Nếu buộc phải dùng client_secret_post, bảo đảm TLS, che dữ liệu nhạy cảm khỏi log, giới hạn quyền truy cập và xoay vòng secret. Không gửi secret trong URL hoặc query string.

### 5.4. client_secret_jwt

Với **client_secret_jwt**, client tạo một JWT assertion và ký bằng shared secret đã đăng ký. Assertion được gửi tới token endpoint làm bằng chứng xác thực client. Authorization server xác minh chữ ký, issuer/subject, audience, thời hạn và các điều kiện theo đặc tả.

Phương thức này vẫn phụ thuộc vào shared secret; do đó yêu cầu bảo vệ và xoay vòng secret tương tự client_secret_basic. JWT assertion cần thời hạn ngắn, audience đúng token endpoint và định danh chống phát lại theo quy tắc triển khai.

### 5.5. private_key_jwt

Với **private_key_jwt**, client ký JWT assertion bằng khóa riêng của mình. Authorization server dùng khóa công khai đã đăng ký hoặc được công bố qua JWKS để xác minh. Khóa riêng không cần chia sẻ với authorization server, giúp giảm rủi ro do dùng chung secret.

Assertion thường có các claim như issuer/subject gắn với client, audience là token endpoint, thời gian phát hành/hết hạn ngắn và JWT ID để hỗ trợ chống phát lại. Authorization server phải xác minh chữ ký, khóa được phép, audience, thời hạn và việc assertion chưa bị dùng lại theo chính sách.

Khóa riêng phải được giữ trong kho khóa hoặc môi trường bảo vệ phù hợp; cần quy trình luân chuyển khóa, cập nhật JWKS, xử lý khóa cũ và ứng phó khi khóa bị lộ. Không đặt khóa riêng trong mã nguồn hoặc repository.

### 5.6. tls_client_auth và self_signed_tls_client_auth

Hai phương thức này dùng xác thực client dựa trên chứng thư TLS hai chiều (mutual TLS):

- **tls_client_auth** dựa trên chứng thư client được cấp và tin cậy theo cấu hình PKI của authorization server.
- **self_signed_tls_client_auth** dùng chứng thư tự ký mà khóa công khai tương ứng được đăng ký hoặc tin cậy theo cơ chế của authorization server.

Mutual TLS có thể xác thực client ở tầng kết nối và hỗ trợ ràng buộc token với chứng thư trong các kiến trúc phù hợp. Tổ chức cần quản lý cấp phát, lưu trữ, gia hạn, thu hồi chứng thư và cấu hình proxy/load balancer sao cho danh tính chứng thư không bị giả mạo khi chuyển tiếp kết nối.

### 5.7. Bảng so sánh phương thức

| Phương thức | Credential/chứng minh | Loại client thường phù hợp | Điểm cần quản lý |
|---|---|---|---|
| **none** | Không dùng shared secret hoặc khóa riêng để xác thực client tại token endpoint | Public client | PKCE, redirect URI, ràng buộc code và chính sách client |
| **client_secret_basic** | Shared secret trong Basic Authorization header | Confidential client | Secret mạnh, TLS, lưu trữ, log, xoay vòng |
| **client_secret_post** | Shared secret trong body | Confidential client khi cần tương thích | Nguy cơ log body; tránh nếu có lựa chọn tốt hơn |
| **client_secret_jwt** | JWT assertion ký bằng shared secret | Confidential client | Secret, audience, thời hạn assertion, chống replay |
| **private_key_jwt** | JWT assertion ký bằng khóa riêng | Confidential client | Bảo vệ khóa riêng, JWKS, rotation, audience và chống replay |
| **tls_client_auth** | Chứng thư client được CA tin cậy | Confidential client/workload | PKI, vòng đời chứng thư, mutual TLS |
| **self_signed_tls_client_auth** | Chứng thư client tự ký đã được đăng ký/tin cậy | Confidential client/workload | Đăng ký khóa công khai, rotation, thu hồi và bảo vệ khóa riêng |

Không có một phương thức duy nhất phù hợp với mọi hệ thống. Lựa chọn phụ thuộc năng lực bảo vệ credential, hạ tầng khóa/chứng thư, khả năng hỗ trợ của issuer và yêu cầu vận hành. Với hệ thống mới, ưu tiên cơ chế bất đối xứng như private_key_jwt hoặc mutual TLS khi có hạ tầng phù hợp; client_secret_basic vẫn có thể là lựa chọn hợp lệ nếu quản lý secret tốt.

## 6. Client authentication khác với xác thực người dùng và PKCE

Ba cơ chế thường xuất hiện trong cùng một luồng nhưng giải quyết ba câu hỏi khác nhau:

| Cơ chế | Điều được chứng minh | Thành phần kiểm tra |
|---|---|---|
| User authentication | Người dùng đã xác thực là ai | Authorization server / OpenID Provider |
| Client authentication | Ứng dụng đang kết nối là client nào | Authorization server, thường tại token endpoint |
| PKCE | Bên đổi authorization code có verifier của giao dịch đã khởi tạo không | Token endpoint |

Ví dụ, người dùng đăng nhập thành công tại OP không tự chứng minh backend gọi token endpoint là đúng client. Tương tự, confidential client xác thực thành công không có nghĩa người dùng đã consent. PKCE cũng không thay thế client authentication; nó ràng buộc code với giao dịch, kể cả khi public client không có secret.

DPoP và certificate-bound access token có thể ràng buộc việc sử dụng token với khóa hoặc chứng thư của bên gọi resource server. Đây là các cơ chế sender-constraining ở giai đoạn sử dụng token; không nên nhầm chúng với grant type hay tự xem chúng là phương thức client authentication tại token endpoint.

## 7. Đăng ký client và metadata cần khai báo

Client registration là quá trình tạo một danh tính client và cấu hình cách authorization server chấp nhận yêu cầu từ client đó. Việc đăng ký có thể được thực hiện thủ công qua giao diện quản trị hoặc tự động qua Dynamic Client Registration nếu nhà cung cấp hỗ trợ. Dynamic registration không có nghĩa ai cũng được phép tạo client; endpoint đăng ký có thể yêu cầu access token, quyền quản trị hoặc quy trình phê duyệt.

Các metadata quan trọng:

| Metadata | Mục đích | Nguyên tắc cấu hình |
|---|---|---|
| **client_id** | Định danh client | Dùng đúng ID do authorization server cấp; không xem là secret |
| **client_name** | Tên hiển thị | Dùng tên dễ nhận biết để người dùng hiểu ứng dụng đang xin quyền |
| **redirect_uris** | Danh sách callback được phép | Đăng ký chính xác từng URI; tránh wildcard và open redirect |
| **grant_types** | Grant type client được phép dùng | Chỉ bật grant thực sự cần |
| **response_types** | Response type client được phép yêu cầu | Với luồng tương tác mới, thường chỉ cần **code** |
| **token_endpoint_auth_method** | Phương thức client authentication | Chọn theo public/confidential client và năng lực bảo vệ credential |
| **scope** hoặc chính sách scope | Quyền client có thể yêu cầu | Giới hạn quyền; authorization server vẫn phải áp dụng chính sách cấp quyền |
| **jwks_uri** hoặc khóa đăng ký | Khóa công khai của client | Dùng khi xác thực bằng private_key_jwt hoặc cơ chế dựa trên khóa |
| **post_logout_redirect_uris** | Callback sau đăng xuất OIDC nếu được hỗ trợ | Đăng ký chính xác và kiểm tra quyền chuyển hướng |
| **client_uri**, **logo_uri**, **policy_uri**, **tos_uri** | Thông tin hiển thị và chính sách | Dùng URL tin cậy, cập nhật và thuộc quyền kiểm soát của tổ chức |

### 7.1. Ví dụ metadata cho web app có backend

Một web app có backend do tổ chức kiểm soát có thể là confidential client. Ví dụ minh họa dưới đây dùng authorization code, PKCE và phương thức private_key_jwt:

    {
      "client_name": "Calendar Web",
      "redirect_uris": [
        "https://app.example.com/oidc/callback"
      ],
      "grant_types": [
        "authorization_code",
        "refresh_token"
      ],
      "response_types": [
        "code"
      ],
      "token_endpoint_auth_method": "private_key_jwt",
      "jwks_uri": "https://app.example.com/.well-known/jwks.json"
    }

Metadata này chỉ là ví dụ về cấu trúc. Tên field, giá trị được hỗ trợ và yêu cầu đăng ký phụ thuộc đặc tả và authorization server. Backend phải giữ khóa riêng, xác minh ID token, lưu token an toàn và quản lý phiên ứng dụng.

### 7.2. Ví dụ cấu hình cho SPA hoặc ứng dụng native

SPA và ứng dụng native là public client. Chúng không thể giữ client secret lâu dài, nên thường đăng ký **token_endpoint_auth_method=none**, sử dụng **response_types=code**, **grant_types=authorization_code** và có thể được cấp refresh token nếu authorization server hỗ trợ chính sách phù hợp.

Mỗi giao dịch phải dùng PKCE với S256. SPA cần đánh giá XSS và nơi lưu token; ứng dụng native nên dùng trình duyệt hệ thống cùng redirect URI được ràng buộc với ứng dụng. Nếu refresh token được cấp cho public client, cần rotation hoặc biện pháp sender-constraining theo khả năng của nhà cung cấp.

### 7.3. Ví dụ cấu hình cho workload

Một workload gọi API bằng danh tính của chính nó thường chỉ cần **grant_types=client_credentials** và phương thức client authentication phù hợp, ví dụ private_key_jwt hoặc mutual TLS. Không cần response type tương tác với người dùng. Access token cần audience đúng resource server và quyền tối thiểu cho workload.

Nếu một client có nhiều chức năng, hãy cân nhắc tách thành các client registration riêng để giới hạn credential, grant và phạm vi ảnh hưởng khi một credential bị lộ.

## 8. Ma trận chọn cấu hình theo kiến trúc

| Kiến trúc | Grant type thường dùng | Response type | Client authentication | Kiểm soát cần chú ý |
|---|---|---|---|---|
| Web app có backend | authorization_code; refresh_token nếu cần | code | private_key_jwt, tls_client_auth hoặc client_secret_basic | Backend giữ credential/token; callback chính xác; PKCE; cookie phiên an toàn |
| SPA | authorization_code; refresh_token nếu được cấp | code | none | PKCE S256; không có client secret; giảm rủi ro XSS và token trong browser |
| Mobile/native | authorization_code; refresh_token nếu được cấp | code | none | Trình duyệt hệ thống; PKCE; redirect URI gắn ứng dụng; secure storage |
| Workload/service | client_credentials | Không dùng response type đăng nhập tương tác | private_key_jwt, mutual TLS hoặc client_secret_basic theo chính sách | Audience đúng API; quyền tối thiểu; credential ngắn hạn/rotation |
| Thiết bị hạn chế giao diện | urn:ietf:params:oauth:grant-type:device_code | Device authorization flow, không dùng response type code qua callback thông thường | Theo loại client và quy định của issuer | User code, device code, polling interval và hết hạn |

Ma trận là điểm khởi đầu, không phải cấu hình tự động. Một hệ thống có thể cần nhiều client registration với quyền và chính sách khác nhau. Luôn kiểm tra khả năng hỗ trợ của issuer, yêu cầu của API và đặc tả giao thức trước khi bật grant hoặc phương thức xác thực.

## 9. Quy trình ra quyết định khi đăng ký client

1. **Xác định chủ thể được đại diện.** Client đại diện cho người dùng đang tương tác hay cho chính workload? Nếu là người dùng, dùng luồng ủy quyền có tương tác; nếu là workload, chọn cơ chế máy với máy.
2. **Phân loại client.** Client có thể giữ credential bí mật ngoài tầm kiểm soát của người dùng không? Backend được quản trị có thể là confidential client; SPA và native app là public client.
3. **Chọn grant type.** Dùng authorization_code cho tương tác người dùng; client_credentials cho workload; refresh_token chỉ khi cần duy trì quyền truy cập và có chính sách bảo vệ; device_code cho thiết bị hạn chế giao diện.
4. **Chọn response type.** Với luồng tương tác mới, ưu tiên code. Tránh implicit và hybrid trừ khi có yêu cầu đặc biệt đã được đánh giá.
5. **Chọn client authentication method.** Public client dùng none kết hợp PKCE. Confidential client chọn cơ chế bất đối xứng hoặc shared secret phù hợp hạ tầng và khả năng bảo vệ.
6. **Giới hạn redirect URI, scope và metadata.** Đăng ký chính xác callback, chỉ bật grant/response type cần thiết, giới hạn quyền và công bố khóa công khai đúng cách.
7. **Kiểm thử vòng đời.** Kiểm tra code hết hạn/dùng lại, verifier sai, state/nonce không khớp, token sai audience, secret/khóa hết hạn, refresh token bị replay và callback ngoài danh sách.

## 10. Lỗi cấu hình và rủi ro bảo mật

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Bật grant type không cần thiết | Tăng số đường đi có thể cấp token và khó kiểm soát quyền | Allowlist grant type theo nhu cầu của từng client |
| Dùng implicit cho ứng dụng mới | Token xuất hiện ở front channel và dễ lộ hơn | Authorization code với PKCE |
| Dùng password grant | Client xử lý mật khẩu người dùng và mở rộng vùng tin cậy | Chuyển sang authorization code với PKCE |
| Nhúng client secret vào SPA/mobile | Credential có thể bị trích xuất và dùng lại | Đăng ký public client với none; dùng PKCE |
| Redirect URI quá rộng | Code có thể bị chuyển tới endpoint ngoài dự kiến | So khớp redirect URI chính xác; không dùng wildcard tùy tiện |
| Dùng client_secret_post mà không che log | Secret có thể lọt vào log request/body | Ưu tiên phương thức khác; lọc dữ liệu nhạy cảm và dùng TLS |
| Không xoay secret/khóa/chứng thư | Credential cũ tiếp tục có giá trị sau khi bị lộ | Lịch rotation, thu hồi khẩn cấp, theo dõi credential |
| Chọn response type không được đăng ký | Authorization server từ chối hoặc client xử lý sai phản hồi | Đồng bộ response_types và yêu cầu thực tế |
| Nhầm client authentication với user authentication | Tin rằng client hợp lệ đồng nghĩa người dùng đã đăng nhập/consent | Kiểm tra riêng danh tính client, kết quả xác thực người dùng và consent |
| Bỏ PKCE vì confidential client có secret | Authorization code vẫn có thể bị chặn và khai thác trong một số tình huống | Dùng PKCE cho authorization code flow bất kể loại client |
| Dùng client_credentials để thay người dùng | Mất ngữ cảnh người dùng, dễ cấp quyền dịch vụ quá rộng | Chọn mô hình ủy quyền có user context |
| Bật refresh token thiếu kiểm soát | Credential sống lâu có thể bị lạm dụng | Giới hạn cấp phát, rotation, phát hiện reuse, thu hồi và lưu trữ an toàn |

## 11. Checklist rà soát một client registration

- [ ] Tên và chủ sở hữu client rõ ràng; môi trường development, staging và production được tách biệt hợp lý.
- [ ] Client được phân loại đúng là public hoặc confidential.
- [ ] Grant type chỉ gồm các cơ chế thực sự cần thiết.
- [ ] Response type phù hợp với flow; luồng mới ưu tiên **code**.
- [ ] Client authentication method phù hợp với loại client và cách lưu credential.
- [ ] Redirect URI được đăng ký chính xác; không có wildcard hoặc open redirect ngoài kiểm soát.
- [ ] Authorization code flow dùng PKCE với S256; state và nonce được tạo, lưu và kiểm tra đúng.
- [ ] Scope và audience giới hạn theo chức năng và API đích.
- [ ] Secret, khóa riêng hoặc chứng thư có nơi lưu an toàn, chủ sở hữu, lịch rotation và quy trình thu hồi.
- [ ] Refresh token chỉ được cấp khi cần và có chính sách rotation/reuse phù hợp.
- [ ] Log, telemetry và báo lỗi không làm lộ code, token, secret, assertion hoặc private key.
- [ ] Có kiểm thử trường hợp từ chối: grant/response type không được phép, client auth sai, redirect URI sai, code dùng lại, PKCE sai và token thiếu quyền.

## 12. Bài tập áp dụng

1. Một ứng dụng lịch có backend và cần đọc lịch của người dùng. Xác định client type, grant type, response type và hai phương thức client authentication có thể cân nhắc. Giải thích vì sao backend có thể bảo vệ credential.
2. Một SPA chạy hoàn toàn trong trình duyệt yêu cầu scope **openid profile calendar.read**. Viết các metadata cần đăng ký và giải thích vì sao không được nhúng client secret.
3. Một dịch vụ đồng bộ kho hàng gọi API theo lịch, không có người dùng tương tác. Chọn grant type, audience và client authentication method phù hợp; xác định cách xoay credential.
4. So sánh **response_type=code** với **response_type=id_token token**. Nêu vị trí token xuất hiện và rủi ro front channel.
5. Một client đăng ký **authorization_code** nhưng gửi **grant_type=client_credentials**. Phân tích vì sao authorization server phải từ chối.
6. Một confidential client đã xác thực bằng private_key_jwt nhưng gửi code cùng code_verifier sai. Xác định bước kiểm tra nào thất bại và vì sao client authentication không thay thế PKCE.
7. Một ứng dụng muốn bật refresh token để tránh người dùng đăng nhập lại thường xuyên. Đề xuất các điều kiện cấp, nơi lưu, rotation, phát hiện reuse và hành vi khi thu hồi.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
|---|---|
| Grant type | Cơ chế client dùng để nhận token |
| Response type | Loại kết quả client yêu cầu ở authorization endpoint |
| Client authentication | Xác minh danh tính ứng dụng tại endpoint yêu cầu client credential |
| Authorization code | Mã ngắn hạn được đổi lấy token |
| PKCE | Cơ chế ràng buộc authorization code với giao dịch đã khởi tạo |
| Public client | Client không thể giữ bí mật dài hạn |
| Confidential client | Client có môi trường được bảo vệ để giữ credential |
| client_id | Định danh công khai của client |
| client_secret | Shared secret của confidential client |
| private_key_jwt | Xác thực client bằng JWT assertion ký bởi khóa riêng |
| Mutual TLS | Xác thực hai phía bằng chứng thư TLS |
| Dynamic Client Registration | Cơ chế đăng ký client qua endpoint theo đặc tả hỗ trợ |
| response_mode | Cách authorization response được truyền về client |

Khi xem một cấu hình OAuth/OIDC, hãy đọc riêng ba phần: client được phép dùng **grant type** nào, được yêu cầu **response type** nào và phải chứng minh danh tính bằng **client authentication method** nào. Sau đó đối chiếu với kiến trúc thực tế, nơi giữ credential và nơi token được sử dụng. Cách rà soát này giúp phát hiện sớm cấu hình không phù hợp trước khi đưa client vào vận hành.
