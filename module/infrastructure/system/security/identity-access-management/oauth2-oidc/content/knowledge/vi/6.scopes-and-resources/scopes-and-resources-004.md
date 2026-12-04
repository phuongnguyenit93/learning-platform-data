# Resource indicator và xác định API đích

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công. Các kiến thức được áp dụng cho ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào câu hỏi: **client đang xin access token để gọi API nào?** Trong hệ thống có nhiều API, việc xác định rõ tài nguyên đích giúp authorization server phát hành token có audience phù hợp và giúp resource server từ chối token được cấp cho dịch vụ khác.

Resource indicator theo RFC 8707 cung cấp cách tiêu chuẩn để client chỉ ra protected resource mà access token sẽ được dùng. Người học cần phân biệt resource indicator với scope, audience, issuer và endpoint; biết cách chọn API đích từ cấu hình đáng tin cậy; hiểu cách resource server xác minh token; và nhận diện rủi ro khi token bị dùng sai API.

Phạm vi là bảo mật giao thức và kiến trúc chung, không phụ thuộc Java, Spring hay framework cụ thể. Sau bài học, người học có thể:

- Giải thích resource indicator là gì và khi nào cần chỉ định API đích.
- Phân biệt resource URI, scope, audience claim, issuer và endpoint.
- Mô tả cách gửi resource indicator trong authorization request và token request.
- Giải thích cách authorization server ràng buộc access token với resource dự kiến.
- Xác minh audience và quyền tại resource server đối với JWT hoặc opaque token.
- Thiết kế cách chọn tài nguyên đích an toàn cho ứng dụng web, mobile và workload.

## 2. Vì sao phải xác định API đích?

Giả sử một ứng dụng doanh nghiệp có ba API:

- Orders API quản lý đơn hàng.
- Payments API xử lý thanh toán.
- Profile API quản lý thông tin người dùng.

Người dùng đăng nhập vào ứng dụng và đồng ý cho client đọc đơn hàng. Client nhận access token rồi gửi đến Orders API. Nếu token này cũng được Payments API chấp nhận chỉ vì chữ ký hợp lệ hoặc vì token được phát hành bởi cùng một authorization server, ranh giới giữa các API bị phá vỡ.

Mỗi access token cần có phạm vi sử dụng rõ ràng. Resource server phải biết token được phát hành bởi ai, dành cho API nào, còn hiệu lực hay không và mang quyền gì. Nếu client không xác định API đích, authorization server có thể không có đủ ngữ cảnh để giới hạn audience; client cũng dễ gửi token tới nhầm dịch vụ.

Một access token có thể được phát hành bởi cùng một authorization server nhưng dành riêng cho một API. Việc nhiều API dùng chung issuer không có nghĩa chúng phải chấp nhận cùng một token.

## 3. Resource indicator là gì?

**Resource indicator** là một URI xác định protected resource mà client muốn truy cập. OAuth Resource Indicators for Access Tokens (RFC 8707) định nghĩa tham số **resource** để client truyền thông tin này trong authorization request và/hoặc token request, tùy luồng và chính sách của authorization server.

Ví dụ, client muốn xin quyền đọc đơn hàng từ Orders API:

    resource=https://api.example.com/orders

Hoặc client muốn truy cập API thanh toán:

    resource=https://api.example.com/payments

Giá trị resource là định danh tài nguyên đích. Nó thường được biểu diễn bằng URI tuyệt đối và không có fragment. Resource URI có thể là URI định danh API hoặc protected resource theo hợp đồng của hệ thống; không nên mặc định nó phải là URL của từng endpoint HTTP mà client sẽ gọi.

Ví dụ, resource indicator có thể xác định Orders API ở mức dịch vụ, trong khi request thực tế được gửi tới một route như **/v1/orders/123**. Resource indicator không tự tạo route, không thực hiện DNS lookup và không phải lệnh yêu cầu backend tải URL đó.

Điểm quan trọng: **resource indicator là thông tin trong giao thức ủy quyền để xác định token dành cho tài nguyên nào**. Nó không phải một URL tùy ý để client gửi token tới, cũng không tự chứng minh resource server tương ứng đáng tin cậy.

### 3.1. Resource parameter theo RFC 8707

Client truyền resource indicator bằng tham số **resource**. Có thể có nhiều giá trị resource trong một request nếu authorization server hỗ trợ và chính sách cho phép. Mỗi giá trị phải tuân theo quy tắc URI của RFC 8707.

Resource parameter có thể xuất hiện trong:

- Authorization request tới authorization endpoint để nêu API đích ngay từ lúc xin quyền và consent.
- Token request tới token endpoint để xác định resource cho access token được yêu cầu.
- Cả hai request nếu luồng và authorization server yêu cầu hoặc hỗ trợ việc ràng buộc ở cả hai bước.

Client cần tuân thủ hợp đồng của authorization server. Với authorization code flow, resource đã chọn phải được liên kết với giao dịch authorization; khi token request cần chỉ định lại resource, client phải gửi đúng giá trị đã được cho phép trong giao dịch. Không thay resource ở bước đổi code để cố xin token cho một API khác ngoài phạm vi đã được cấp.

Nếu authorization server không hỗ trợ resource indicator, client cần dùng cơ chế được nhà cung cấp tài liệu hóa, chẳng hạn tham số audience riêng. Không tự giả định mọi authorization server hiểu tham số resource hoặc tự ánh xạ nó theo cùng một cách.

Nếu resource indicator không hợp lệ hoặc không được chấp nhận, authorization server có thể trả lỗi **invalid_target** theo RFC 8707. Client cần xử lý lỗi rõ ràng, không tự bỏ tham số resource rồi thử lại với token có audience rộng hơn.

## 4. Phân biệt resource, scope, audience, issuer và endpoint

Các thuật ngữ này thường xuất hiện gần nhau nhưng có chức năng khác nhau.

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Issuer (**iss**) | Ai phát hành token? | **https://login.example.com/tenant-a** |
| Resource indicator (**resource**) | Client xin token để truy cập protected resource nào? | **https://api.example.com/orders** |
| Scope (**scope**) | Client cần những quyền nào trên tài nguyên đó? | **orders.read**, **orders.write** |
| Audience (**aud**) | Token được phát hành cho đối tượng nhận nào? | **https://api.example.com/orders** |
| Endpoint | Client gửi request HTTP cụ thể tới địa chỉ nào? | **https://api.example.com/orders/v1/items** |
| Client ID (**client_id**) | Ứng dụng nào đang yêu cầu quyền? | **orders-web-client** |

### 4.1. Resource indicator và scope

Resource indicator chọn **API đích**; scope mô tả **quyền cần có trên API đó**.

Ví dụ:

    resource=https://api.example.com/orders
    scope=orders.read

Request này có nghĩa client muốn access token dành cho Orders API và cần quyền đọc đơn hàng. Nếu client cần cập nhật đơn hàng, nó có thể yêu cầu scope phù hợp như **orders.write**, nếu authorization server và API định nghĩa quyền đó.

Scope không tự xác định API đích. Hai API có thể cùng dùng chuỗi scope **read**, nhưng ý nghĩa và quyền thực tế khác nhau theo resource. Vì vậy, hệ thống cần định nghĩa rõ scope thuộc API nào, và resource server phải áp dụng đúng chính sách của mình.

Không nên yêu cầu scope quá rộng để tránh lỗi truy cập. Hãy xin đúng quyền cần cho chức năng và để resource server kiểm tra quyền trên từng tài nguyên, từng hành động.

### 4.2. Resource indicator và audience

Resource indicator là thông tin client gửi để chỉ ra resource cần truy cập. Audience là thuộc tính của token do authorization server phát hành để chỉ ra đối tượng nhận token. Trong access token dạng JWT, audience thường được thể hiện bằng claim **aud**.

Authorization server có thể dùng resource indicator để quyết định audience của access token. Tuy nhiên, client không được tự giả định mọi nhà cung cấp ánh xạ hai giá trị giống hệt nhau; cần tuân theo hợp đồng của issuer và kiểm tra token được phát hành thực tế.

Resource server phải xác minh audience có bao gồm chính API đó theo định danh đã thống nhất. Nếu token dành cho Orders API được gửi tới Payments API, Payments API phải từ chối ngay cả khi token có chữ ký hợp lệ và còn hạn.

### 4.3. Resource indicator và issuer

Issuer định danh authorization server hoặc OpenID Provider phát hành token. Resource indicator định danh protected resource mà token hướng tới. Một issuer có thể phát hành token cho nhiều resource; một resource có thể chấp nhận token từ một hoặc nhiều issuer đã được tin cậy theo chính sách.

Không lấy resource URI để suy ra issuer một cách tùy tiện. Cũng không lấy issuer làm audience của mọi API. Client và resource server cần có cấu hình tin cậy riêng cho issuer, resource và quan hệ giữa chúng.

### 4.4. Resource indicator và endpoint

Resource URI có thể đại diện cho một API ở cấp dịch vụ, còn endpoint là địa chỉ HTTP cụ thể dùng để thực hiện request. Resource URI không nhất thiết là URL mà client phải fetch. Việc gọi API vẫn dựa trên cấu hình endpoint của dịch vụ và cơ chế định tuyến đã được tin cậy.

Không lấy endpoint từ nội dung token hoặc tham số do người dùng gửi rồi tự động gửi bearer token tới đó. Resource indicator cũng không thay thế TLS, kiểm tra hostname hay chính sách egress.

## 5. Luồng authorization code với resource indicator

Giả sử người dùng muốn ứng dụng đọc đơn hàng. Client đã có cấu hình tin cậy:

- Issuer: **https://login.example.com/tenant-a**
- Orders resource: **https://api.example.com/orders**
- Scope cần thiết: **orders.read**
- Redirect URI: **https://app.example.com/oauth/callback**

Client khởi tạo authorization code flow với PKCE. Request minh họa:

    GET /authorize?
      response_type=code
      &client_id=orders-web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
      &scope=openid%20orders.read
      &resource=https%3A%2F%2Fapi.example.com%2Forders
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

Authorization server xác thực người dùng, xử lý consent và áp dụng chính sách cấp quyền. Nếu chấp thuận, server trả authorization code về redirect URI. Client xác minh state trước khi tiếp tục.

Ở token endpoint, client đổi code. Tùy chính sách issuer, resource có thể được gửi lại trong token request:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &code_verifier=CODE_VERIFIER
    &resource=https%3A%2F%2Fapi.example.com%2Forders

Confidential client xác thực chính nó theo phương thức đã đăng ký; public client không dùng client secret và dựa vào PKCE để ràng buộc code. Authorization server kiểm tra code, client, redirect URI, verifier, resource và consent trước khi phát hành token.

Sơ đồ:

    Client             Authorization server            Orders API
       |                         |                           |
       |-- authorize + resource ->|                           |
       |   + scope + PKCE         |                           |
       |                         |                           |
       |<-- authorization code --|                           |
       |                         |                           |
       |-- code + verifier ------>|                           |
       |   + resource (nếu cần)  |                           |
       |                         |                           |
       |<-- access token ---------|                           |
       |   audience=Orders API   |                           |
       |                         |                           |
       |-- Bearer access token -------------------------------->|
       |                         |              kiểm tra aud, |
       |                         |              scope, policy |
       |<------------------------- dữ liệu nếu được phép ------|

Sơ đồ mô tả ý nghĩa của luồng. Định dạng access token, cách ánh xạ resource sang audience, việc có gửi resource ở token request hay không và chính sách consent phụ thuộc authorization server.

## 6. Audience binding và xác minh access token

Resource indicator chỉ có giá trị bảo vệ khi authorization server và resource server cùng thực thi ràng buộc tài nguyên. Client không thể tự quyết định claim audience bên trong token; authorization server phát hành token theo chính sách.

### 6.1. Access token dạng JWT

Nếu access token là JWT, resource server cần kiểm tra ít nhất:

1. Chữ ký hợp lệ bằng khóa lấy từ issuer đã được cấu hình tin cậy.
2. Thuật toán nằm trong allowlist; không chấp nhận thuật toán không được phép hoặc **none**.
3. **iss** khớp issuer được API tin cậy.
4. **aud** bao gồm định danh của chính API/resource server đang nhận request.
5. **exp** còn hiệu lực và **nbf** nếu có đã đến thời điểm hợp lệ; xử lý clock skew trong giới hạn nhỏ.
6. Scope, role hoặc quyền nghiệp vụ đáp ứng endpoint và hành động được yêu cầu.
7. Các claim ràng buộc khác như tenant, subject, client hoặc confirmation claim được kiểm tra nếu chính sách API yêu cầu.

Không chấp nhận token chỉ vì giải mã được payload. Không bỏ qua audience vì API và authorization server cùng thuộc một tổ chức. Không dùng ID token thay cho access token.

Ví dụ, token có:

    iss = https://login.example.com/tenant-a
    aud = https://api.example.com/orders
    scope = orders.read

Orders API có thể tiếp tục kiểm tra chữ ký, thời hạn và quyền **orders.read**. Payments API phải từ chối token này vì audience không dành cho Payments API, dù cùng tin issuer.

### 6.2. Access token opaque

OAuth không bắt buộc access token phải là JWT. Với token opaque, resource server thường gọi introspection endpoint đã được cấu hình tin cậy để hỏi trạng thái và thông tin token.

Resource server cần kiểm tra:

- Token đang active theo phản hồi introspection.
- Issuer hoặc authorization server thuộc trust configuration.
- Audience hoặc resource phù hợp với API hiện tại nếu phản hồi/cơ chế cung cấp trường đó.
- Scope, client, subject và thời hạn theo chính sách.
- Token không bị thu hồi hoặc hết hạn theo trạng thái được authorization server trả về.

Không tự phân tích chuỗi opaque để đoán audience. Nếu cơ chế introspection không cung cấp đủ thông tin để xác định token dành cho API nào, cần điều chỉnh hợp đồng phát hành token hoặc cách kiểm tra của resource server.

### 6.3. Audience không thay thế authorization

Audience xác định nơi token được dùng; scope và chính sách xác định token cho phép hành động nào. Một token có audience đúng vẫn có thể không đủ quyền.

Ví dụ, token dành cho Orders API nhưng chỉ có **orders.read** thì không được phép cập nhật hoặc xóa đơn hàng. API còn có thể cần kiểm tra chủ sở hữu đơn hàng, tenant, trạng thái đơn hàng và quy tắc nghiệp vụ. Không nên coi audience đúng là quyết định cho phép cuối cùng.

## 7. Một client truy cập nhiều API

Một ứng dụng có thể gọi nhiều resource server. Có hai cách thiết kế phổ biến:

- Xin token riêng cho từng API/resource. Mỗi token có audience và scope hẹp, giúp giới hạn ảnh hưởng nếu token bị lộ.
- Xin token cho nhiều resource trong một yêu cầu nếu authorization server hỗ trợ và có lý do nghiệp vụ rõ ràng. Khi đó cần hiểu chính xác cách server xử lý nhiều resource indicator và audience của token.

Với hệ thống mới, ưu tiên token riêng theo API khi các API có ranh giới bảo mật hoặc chủ sở hữu khác nhau. Tránh phát hành một bearer token có thể gọi mọi API chỉ để giảm số lần xin token.

Ví dụ:

| Chức năng | Resource indicator | Scope | Token được gửi tới |
|---|---|---|---|
| Xem đơn hàng | **https://api.example.com/orders** | **orders.read** | Orders API |
| Cập nhật đơn hàng | **https://api.example.com/orders** | **orders.write** | Orders API |
| Xem thanh toán | **https://api.example.com/payments** | **payments.read** | Payments API |
| Xem hồ sơ | **https://api.example.com/profile** | **profile.read** | Profile API |

Không gửi cùng một access token tới tất cả API theo thói quen. Client cần biết token nào dành cho resource nào và chọn token theo API đang gọi. Resource server phải kiểm tra audience của chính mình để phát hiện việc gửi nhầm.

### 7.1. Khi cần gọi dịch vụ phía sau

Giả sử Orders API cần gọi Inventory API để kiểm tra tồn kho. Không nên chuyển tiếp nguyên access token dành cho Orders API tới Inventory API nếu token đó không có audience phù hợp.

Các phương án có thể cân nhắc:

- Orders API dùng danh tính workload riêng để lấy token dành cho Inventory API.
- Dùng OAuth Token Exchange theo chính sách nếu cần chuyển tiếp ngữ cảnh người dùng và authorization server hỗ trợ.
- Thiết kế API gateway hoặc service identity để mỗi hop có credential đúng audience và quyền tối thiểu.

Trong mọi trường hợp, token cho dịch vụ phía sau cần thể hiện rõ chủ thể được đại diện, client/workload gọi, audience đích và quyền được cấp. Không biến một token có quyền rộng thành credential dùng chung cho mọi service.

## 8. Protected Resource Metadata và khám phá API

RFC 9728 định nghĩa **OAuth 2.0 Protected Resource Metadata**. Resource server có thể công bố metadata để client biết thông tin về protected resource, authorization server có thể bảo vệ nó và một số năng lực liên quan.

Metadata có thể chứa các trường:

| Trường | Ý nghĩa |
|---|---|
| **resource** | Định danh protected resource |
| **authorization_servers** | Danh sách issuer/authorization server được resource chỉ định |
| **scopes_supported** | Các scope resource hỗ trợ |
| **bearer_methods_supported** | Cách resource chấp nhận bearer token |
| **resource_signing_alg_values_supported** | Thuật toán ký token mà resource hỗ trợ theo metadata |
| **resource_documentation** | Tài liệu về resource |
| **resource_policy_uri** | Chính sách của resource |
| **resource_tos_uri** | Điều khoản sử dụng của resource |
| **dpop_bound_access_tokens** | Thông tin hỗ trợ access token ràng buộc DPoP |
| **tls_client_certificate_bound_access_tokens** | Thông tin hỗ trợ token ràng buộc chứng thư TLS |

Protected Resource Metadata khác Authorization Server Metadata và OIDC Provider Configuration:

| Loại metadata | Mô tả thành phần nào? | Mục đích |
|---|---|---|
| OIDC Provider Configuration | OpenID Provider | Công bố issuer, authorization endpoint, token endpoint, JWKS và tính năng OIDC |
| OAuth Authorization Server Metadata (RFC 8414) | Authorization server | Công bố endpoint và năng lực OAuth |
| OAuth Protected Resource Metadata (RFC 9728) | Resource server | Công bố thông tin resource và authorization server có thể bảo vệ resource đó |

Resource Metadata có thể giúp client khám phá authorization server phù hợp khi client chỉ biết resource. Tuy nhiên, metadata này không tự tạo trust. Client vẫn phải xác minh nguồn metadata, resource identifier, issuer được liệt kê và endpoint theo chính sách tin cậy. Không lấy URL tùy ý từ metadata rồi gửi token tới đó.

### 8.1. Discovery không phải là kiểm tra quyền

Metadata cho biết resource có thể được bảo vệ bởi authorization server nào và hỗ trợ scope nào. Nó không chứng minh người dùng đã consent, client được cấp scope đó hoặc token hiện tại có quyền truy cập.

Sau discovery, client vẫn phải xin token theo luồng OAuth/OIDC hợp lệ. Resource server vẫn phải xác minh token và áp dụng chính sách. Discovery chỉ giúp tìm thông tin cấu hình; nó không thay thế authorization.

## 9. Chọn resource an toàn

### 9.1. Lấy resource từ cấu hình đáng tin cậy

Client nên lấy resource indicator từ cấu hình ứng dụng, registry dịch vụ hoặc metadata đã được xác minh. Ví dụ, chức năng “Xem đơn hàng” được ánh xạ tới Orders API trong cấu hình của ứng dụng.

Không lấy resource trực tiếp từ:

- Query parameter hoặc fragment do người dùng điều khiển.
- Header HTTP, nội dung request hoặc message queue chưa được xác thực.
- URL trong tệp import, QR code hoặc deep link chưa được kiểm tra.
- Claim hoặc header của JWT chưa xác minh.
- Một endpoint do dịch vụ khác trả về mà chưa có trust policy.

Nếu người dùng chọn tenant hoặc dịch vụ, ứng dụng cần ánh xạ lựa chọn đó sang resource đã đăng ký và được phép cho tenant. Không biến chuỗi do người dùng nhập thành resource indicator rồi gửi thẳng tới authorization server.

### 9.2. Kiểm tra URI và quan hệ resource-issuer

Khi nhận resource URI từ registry hoặc metadata:

- Kiểm tra URI theo cú pháp và chính sách của hệ thống.
- Giữ nguyên định danh resource theo hợp đồng; không tùy tiện bỏ path hoặc chuẩn hóa khiến hai resource khác nhau thành một.
- Gắn resource với issuer được phép bảo vệ nó.
- Xác định scope hợp lệ cho resource.
- Xác định API endpoint thực tế từ cấu hình tin cậy riêng.
- Nếu metadata hoặc resource URI thay đổi, yêu cầu quy trình cập nhật và kiểm tra lại.

Không mặc định mọi resource URI phải cùng origin với issuer. Một authorization server có thể cấp token cho nhiều API trên các hostname khác nhau. Mối quan hệ được tin cậy cần được xác lập qua cấu hình và metadata được xác minh.

### 9.3. Xử lý resource không được phép

Nếu client yêu cầu resource không thuộc phạm vi đăng ký hoặc authorization server từ chối target, client cần dừng luồng và hiển thị lỗi có kiểm soát. Không tự động bỏ resource parameter, thay bằng một API khác hoặc yêu cầu audience rộng hơn.

Resource server cũng phải từ chối token thiếu audience, sai audience hoặc có issuer không được tin cậy. Không “thử” token ở nhiều API để tìm nơi chấp nhận nó.

## 10. Rủi ro khi xác định sai API đích

| Rủi ro | Cách xảy ra | Biện pháp giảm thiểu |
|---|---|---|
| Token substitution | Token dành cho API A bị gửi hoặc chấp nhận ở API B | Kiểm tra **aud** tại từng resource server |
| Confused deputy | Gateway/service dùng credential của mình để thực hiện hành động vượt quyền người gọi | Ràng buộc subject, client, audience, scope và chính sách delegation |
| Over-broad audience | Một token được chấp nhận ở nhiều API không cần thiết | Token riêng theo resource, audience hẹp, least privilege |
| Scope confusion | Cùng tên scope nhưng khác nghĩa ở các API | Định nghĩa scope theo resource; kiểm tra trong ngữ cảnh API |
| SSRF qua resource URL | Backend tải URL do người dùng đưa vào hoặc dùng nó để discovery | Resource registry, URL validation, egress policy và không fetch resource indicator tùy tiện |
| Token leakage | Bearer token bị gửi tới host/endpoint sai | Endpoint lấy từ cấu hình tin cậy; TLS; không theo redirect sang host khác |
| Cross-tenant access | Token hoặc resource của tenant này bị dùng cho tenant khác | Ràng buộc tenant, issuer, audience và subject; phân vùng cache/chính sách |
| Token replay | Bearer token bị sao chép và dùng lại trong thời hạn | Token ngắn hạn, bảo vệ lưu trữ/truyền, DPoP hoặc mTLS khi phù hợp |

Bearer token là credential: ai nắm giữ token có thể sử dụng nó trong phạm vi token cho phép nếu không có cơ chế sender-constraining. Việc giới hạn audience giúp giảm phạm vi sử dụng, nhưng không ngăn token bị đánh cắp rồi dùng lại tại đúng API đích. Cần kết hợp bảo vệ token, thời hạn ngắn, rotation/thu hồi và DPoP hoặc mutual TLS khi phù hợp.

## 11. Áp dụng theo kiến trúc

### 11.1. Web app có backend

Backend thường quản lý authorization code flow và token cho nhiều API. Nên có registry ánh xạ chức năng sang resource URI, scope và endpoint tương ứng. Backend xin token dành cho đúng API trước khi gọi API đó; không dùng một token duy nhất cho toàn bộ hệ thống nếu các API có ranh giới quyền khác nhau.

Backend phải xác minh issuer và audience của token nếu chính nó đóng vai trò resource server; khi gọi API khác, API đích phải tự xác minh token. Không chuyển tiếp Authorization header tới host ngoài cấu hình.

### 11.2. Single-page application

SPA là public client, thường dùng authorization code với PKCE. Danh sách API đích và resource indicator nên được cấu hình cùng ứng dụng hoặc lấy từ backend tin cậy. Không cho JavaScript gửi bearer token tới URL do người dùng hoặc nội dung bên ngoài cung cấp.

Khi gọi nhiều API, SPA cần chọn access token theo resource và scope tương ứng. Nếu dùng Backend for Frontend, BFF có thể quản lý token phía server và chỉ cung cấp phiên cho browser; BFF vẫn phải giữ mapping resource/API rõ ràng và không gửi token tới endpoint không được phép.

### 11.3. Ứng dụng mobile/native

Ứng dụng native dùng authorization code với PKCE qua trình duyệt hệ thống. Resource indicator nên đến từ cấu hình ứng dụng hoặc metadata đã xác minh. Khi gọi API, ứng dụng chọn token theo đúng resource, gửi qua TLS và lưu credential trong vùng bảo mật của hệ điều hành.

Không để deep link hoặc QR code thay đổi API đích và khiến ứng dụng gửi token tới server không tin cậy. Nếu ứng dụng hỗ trợ nhiều tenant hoặc nhiều API, mapping resource-issuer-scope phải được xác minh và cập nhật có kiểm soát.

### 11.4. Dịch vụ và workload

Workload thường dùng client credentials hoặc workload identity để xin access token cho một API cụ thể. Resource indicator giúp nêu rõ target resource; token nên có audience đúng API và quyền tối thiểu cho công việc.

Khi service A gọi service B, service B xác minh token dành cho chính nó. Nếu cần chuyển ngữ cảnh người dùng, dùng cơ chế delegation/token exchange phù hợp và giữ lại subject, actor, audience cùng giới hạn quyền. Không chuyển token của service A sang service B chỉ vì cả hai cùng tin một issuer.

## 12. Quy trình thiết kế resource và audience

1. **Liệt kê protected resource.** Xác định API, gateway hoặc dịch vụ nào thực sự kiểm tra access token.
2. **Định danh từng resource.** Chọn URI ổn định, duy nhất theo hợp đồng của hệ thống; ghi rõ tenant hoặc môi trường nếu cần.
3. **Liên kết resource với issuer.** Xác định authorization server nào được phép phát hành token cho resource đó.
4. **Định nghĩa scope theo resource.** Mô tả hành động và quyền cần thiết; tránh tên scope mơ hồ hoặc dùng chung không có ngữ cảnh.
5. **Chọn endpoint riêng.** Lưu địa chỉ API thực tế trong cấu hình tin cậy; không suy ra endpoint từ resource URI hoặc đầu vào request.
6. **Xin token đúng target.** Dùng resource parameter theo RFC 8707 nếu issuer hỗ trợ; kiểm tra token trả về có audience đúng.
7. **Xác minh ở resource server.** Kiểm tra issuer, audience, chữ ký/trạng thái, thời hạn, scope và chính sách nghiệp vụ.
8. **Kiểm thử sai đích.** Gửi token Orders API tới Payments API, token sai tenant, token thiếu scope và token đã hết hạn; tất cả phải bị từ chối.

## 13. Checklist triển khai

- [ ] Mỗi protected resource/API có định danh rõ ràng và ổn định.
- [ ] Resource indicator được lấy từ cấu hình hoặc registry đáng tin cậy.
- [ ] Không nhận resource URI tùy ý từ query, header, payload, QR hoặc token chưa xác minh.
- [ ] Phân biệt resource, scope, audience, issuer và endpoint trong tài liệu/cấu hình.
- [ ] Client chỉ yêu cầu scope tối thiểu cho resource đang cần truy cập.
- [ ] Authorization server hỗ trợ resource parameter theo RFC 8707 hoặc có hợp đồng thay thế được tài liệu hóa.
- [ ] Authorization request và token request sử dụng resource nhất quán theo chính sách issuer.
- [ ] Client kiểm tra token thực tế được phát hành cho audience mong đợi.
- [ ] Resource server xác minh issuer, audience, thời hạn, chữ ký/trạng thái và quyền.
- [ ] Token opaque được kiểm tra qua introspection hoặc cơ chế trạng thái tin cậy; không tự giải mã/đoán nội dung.
- [ ] Token cho từng API được tách riêng khi có ranh giới bảo mật khác nhau.
- [ ] Service-to-service có audience và danh tính workload riêng; không chuyển tiếp token sai đích.
- [ ] Metadata resource và authorization server được xác minh; discovery không được coi là trust anchor.
- [ ] Bearer token không xuất hiện trong URL, log hoặc request gửi tới host không được phép.
- [ ] Có kiểm thử từ chối token sai audience, sai tenant, thiếu scope, hết hạn và bị thu hồi.

## 14. Bài tập thực hành

1. Một hệ thống có Orders API, Payments API và Profile API. Đề xuất resource URI và scope cho từng API; giải thích vì sao không nên dùng chung một access token có audience rộng.
2. Một client gửi **resource=https://api.example.com/orders** nhưng nhận token có audience của Payments API. Xác định thành phần cần từ chối và các bước điều tra cấu hình.
3. Hai API đều dùng scope **read**. Phân tích vì sao tên scope giống nhau không có nghĩa quyền tương đương và cách định nghĩa scope có ngữ cảnh.
4. Một SPA nhận URL API từ query parameter rồi gửi access token tới URL đó. Nêu rủi ro và thiết kế lại bằng resource registry.
5. Orders API gọi Inventory API. So sánh việc lấy token workload riêng với token exchange có delegation context.
6. Một resource server dùng opaque token. Xây dựng checklist introspection gồm active, audience/resource, scope, thời hạn và issuer.
7. Một ứng dụng chỉ biết resource URI và muốn khám phá authorization server. Giải thích vai trò của Protected Resource Metadata theo RFC 9728 và các bước xác minh trust.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Protected resource | API hoặc tài nguyên được bảo vệ bằng access token |
| Resource indicator | URI xác định protected resource client muốn truy cập |
| Resource parameter | Tham số **resource** theo RFC 8707 |
| Scope | Quyền hoặc nhóm hành động được yêu cầu/cấp |
| Audience (**aud**) | Đối tượng nhận token |
| Issuer (**iss**) | Authorization server hoặc OpenID Provider phát hành token |
| Endpoint | Địa chỉ HTTP thực hiện một chức năng cụ thể |
| Resource server | Thành phần bảo vệ API và xác minh access token |
| Introspection | Cơ chế hỏi authorization server về trạng thái token |
| Protected Resource Metadata | Metadata của resource server theo RFC 9728 |
| Token Exchange | Cơ chế đổi security token lấy token khác theo chính sách |
| Sender-constrained token | Token bị ràng buộc với khóa hoặc chứng thư của bên sử dụng |

Khi client xin access token, hãy xác định rõ **token dành cho API nào**, **được phép làm gì trên API đó**, và **resource server sẽ kiểm tra những điều kiện nào**. Resource indicator giúp nêu API đích trong luồng OAuth; audience binding và kiểm tra quyền tại resource server mới thực thi ranh giới đó khi token được sử dụng.
