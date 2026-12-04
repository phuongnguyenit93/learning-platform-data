# OAuth 2.0 Token Exchange theo RFC 8693

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này trình bày OAuth 2.0 Token Exchange theo RFC 8693. Cơ chế này cho phép một client gửi một security token hiện có tới authorization server và yêu cầu một token khác phù hợp với ngữ cảnh sử dụng mới, chẳng hạn audience khác, scope hẹp hơn hoặc danh tính actor được thể hiện rõ hơn.

Token Exchange thường xuất hiện trong hệ thống nhiều dịch vụ: một API nhận token từ người dùng, sau đó cần gọi API phía sau thay mặt người dùng; gateway cần đổi token bên ngoài thành token nội bộ; hoặc workload cần đổi một assertion từ môi trường tin cậy thành access token cho resource cụ thể.

Sau bài học, người học có thể:

- Giải thích mục đích của Token Exchange và phân biệt nó với refresh token, client credentials và authorization code.
- Nhận diện subject_token, actor_token, subject_token_type, actor_token_type và requested_token_type.
- Phân biệt impersonation với delegation.
- Hiểu vai trò của act và may_act trong JWT.
- Giới hạn token mới theo audience/resource, scope, thời hạn và policy.
- Thiết kế quy trình on-behalf-of giữa các dịch vụ mà không làm mất ngữ cảnh người dùng.
- Xác minh token đầu vào, xác thực client và bảo vệ token mới.
- Phòng chống confused deputy, token substitution, privilege escalation và rò rỉ credential.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho web app, BFF, mobile, API gateway, workload và hệ thống phân tán. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Token Exchange giải quyết vấn đề gì?

Một access token thường được cấp cho một resource server và một tập quyền cụ thể. Khi service A gọi service B, token ban đầu có thể:

- Có audience dành cho API A, không dành cho API B.
- Có scope quá rộng so với thao tác service B cần thực hiện.
- Đại diện cho một người dùng, nhưng service B cần biết cả người dùng lẫn service đang hành động.
- Được phát hành bởi một hệ thống bên ngoài, trong khi API nội bộ chỉ chấp nhận token từ authorization server nội bộ.
- Có định dạng hoặc trust domain khác với token mà downstream API hỗ trợ.

Không nên chuyển nguyên token ban đầu tới mọi dịch vụ. Việc đó có thể làm token bị sử dụng sai audience, lan truyền quyền quá rộng và khiến một dịch vụ bị xâm nhập có thể dùng token ở nhiều nơi.

Token Exchange cho phép client yêu cầu authorization server phát hành token mới dựa trên một token đầu vào đã được chấp nhận. Authorization server kiểm tra token đầu vào, client, actor và target; sau đó áp dụng policy để quyết định token mới có thể đại diện cho ai và được dùng ở đâu.

Ví dụ:

1. Alice đăng nhập vào ứng dụng và nhận access token dành cho portal-api.
2. portal-api cần gọi orders-api để đọc một đơn hàng.
3. Token ban đầu không có audience orders-api.
4. portal-api gửi token đầu vào tới token endpoint bằng Token Exchange.
5. Authorization server xác minh token và client, rồi cấp token mới có audience orders-api và scope orders.read.
6. portal-api gọi orders-api bằng token mới.

Token mới có thể giữ subject là Alice và ghi nhận portal-api là actor nếu mô hình delegation được dùng. Nhờ vậy, downstream có thể kiểm tra cả danh tính người dùng và dịch vụ đang hành động.

## 3. Token Exchange là một OAuth grant

RFC 8693 định nghĩa Token Exchange như một extension grant type của OAuth 2.0:

    urn:ietf:params:oauth:grant-type:token-exchange

Client gửi request tới token endpoint của authorization server. Đây là giao dịch giữa client và authorization server; người dùng cuối không nhất thiết phải mở browser hoặc tương tác trực tiếp tại thời điểm exchange.

Token Exchange không tự động:

- Đăng nhập người dùng vào ứng dụng.
- Thay thế OIDC Authorization Code Flow.
- Tạo một RP session hoặc OP session.
- Cấp consent mới cho người dùng.
- Bảo đảm token mới có quyền giống token đầu vào.
- Bảo đảm mọi authorization server đều hỗ trợ mọi loại subject/actor token.

Authorization server phải hỗ trợ grant này và xác định rõ client nào được phép dùng, loại token đầu vào nào được chấp nhận, target nào được yêu cầu và policy nào áp dụng.

## 4. Các khái niệm subject và actor

Token Exchange phân biệt hai vai trò quan trọng:

- **Subject:** người dùng, workload hoặc thực thể mà quyền đang được yêu cầu đại diện.
- **Actor:** client hoặc dịch vụ đang thực hiện hành động thay mặt subject.

Ví dụ, Alice là subject; order-gateway là actor khi gateway gọi orders-api thay mặt Alice.

Một request có thể mang:

| Thành phần | Ý nghĩa |
|---|---|
| subject_token | Security token mô tả subject hoặc ngữ cảnh chủ thể |
| subject_token_type | Loại token được gửi trong subject_token |
| actor_token | Token nhận diện actor nếu cần chỉ rõ actor |
| actor_token_type | Loại token được gửi trong actor_token |
| Client authentication | Xác minh client đang yêu cầu exchange |

subject_token là bắt buộc. subject_token_type cũng bắt buộc. actor_token là tùy chọn; nếu gửi actor token thì phải gửi actor_token_type.

Nếu không gửi actor_token, authorization server vẫn có thể nhận diện actor từ client authentication hoặc policy nội bộ. Không được mặc định rằng thiếu actor_token có nghĩa không có actor; cần hiểu rõ mô hình của authorization server.

Subject và actor có thể là hai thực thể khác nhau hoặc cùng một thực thể tùy use case. Điều quan trọng là authorization server phải xác định chính xác ai đang được đại diện và ai đang thực hiện hành động.

## 5. Impersonation và delegation

Token Exchange có thể hỗ trợ hai mô hình authorization khác nhau.

### 5.1. Impersonation

Trong impersonation, actor thực hiện hành động dưới danh tính của subject. Token mới đại diện cho subject và downstream thường xử lý request như thể subject đang trực tiếp thực hiện.

Ví dụ: một hệ thống quản trị nội bộ có dịch vụ hỗ trợ vận hành được phép impersonate một tài khoản người dùng trong một quy trình đã được phê duyệt.

Rủi ro:

- Downstream có thể không biết dịch vụ nào thực sự khởi tạo hành động.
- Audit có thể chỉ ghi nhận subject, làm mất dấu actor.
- Một actor có quyền impersonate rộng có thể vượt quyền của người dùng.

Nếu dùng impersonation, cần policy cấp quyền rõ ràng, audit actor ở một kênh đáng tin cậy và giới hạn đối tượng/phạm vi/thời gian. Không cấp quyền impersonate chỉ vì client có một subject token hợp lệ.

### 5.2. Delegation

Trong delegation, actor vẫn giữ danh tính riêng và hành động thay mặt subject. Token mới có thể thể hiện cả subject lẫn actor để resource server biết ai được đại diện và ai đang thực hiện.

Ví dụ:

- Subject: user:alice
- Actor: service:order-gateway
- Resource: orders-api
- Scope: orders.read

orders-api có thể kiểm tra Alice có quyền đọc đơn hàng hay không, đồng thời ghi nhận gateway là dịch vụ đã gọi API.

Delegation thường phù hợp với chuỗi microservice cần giữ ngữ cảnh người dùng. Tuy nhiên, actor claim không tự cấp quyền; resource server vẫn phải áp dụng policy và kiểm tra scope, audience, tenant, object ownership.

### 5.3. So sánh

| Tiêu chí | Impersonation | Delegation |
|---|---|---|
| Danh tính chính thể hiện trong token | Subject | Subject và actor |
| Actor có danh tính riêng trong token? | Thường không được thể hiện như actor riêng | Có thể được thể hiện qua act |
| Downstream hiểu ai đang hành động? | Có thể chỉ thấy subject nếu không có audit ngoài | Có thể thấy cả subject và actor |
| Rủi ro nổi bật | Mất dấu actor, quyền impersonate quá rộng | Chuỗi delegation phức tạp, actor chain không được kiểm soát |
| Kiểm soát cần thiết | Policy impersonation chặt và audit riêng | Policy delegation, actor trust và giới hạn chuỗi |

Không nên chọn mô hình chỉ theo sự tiện lợi. Hãy xác định yêu cầu audit, quyền của subject, quyền của actor và khả năng kiểm tra của downstream API.

## 6. Request parameters theo RFC 8693

Một Token Exchange request thường có các tham số sau:

| Tham số | Bắt buộc? | Ý nghĩa |
|---|---|---|
| grant_type | Có | Phải là token-exchange grant URN |
| subject_token | Có | Token đầu vào đại diện subject |
| subject_token_type | Có | Token type identifier của subject token |
| actor_token | Không | Token đầu vào nhận diện actor |
| actor_token_type | Khi có actor_token | Token type identifier của actor token |
| requested_token_type | Không | Loại token client muốn nhận |
| audience | Không | Target audience mong muốn |
| resource | Không | Resource identifier mong muốn theo cơ chế resource indicator |
| scope | Không | Quyền mong muốn trên token mới |

Authorization server có thể hỗ trợ một tập con các loại token, audience, resource và scope. Việc client gửi một giá trị không có nghĩa server phải chấp nhận giá trị đó.

### 6.1. Ví dụ request

Ví dụ một gateway đổi token của Alice thành token dành cho Orders API:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:token-exchange
    &subject_token=SUBJECT_ACCESS_TOKEN
    &subject_token_type=urn:ietf:params:oauth:token-type:access_token
    &actor_token=GATEWAY_IDENTITY_TOKEN
    &actor_token_type=urn:ietf:params:oauth:token-type:jwt
    &requested_token_type=urn:ietf:params:oauth:token-type:access_token
    &audience=orders-api
    &scope=orders.read

Đây là ví dụ minh họa. Client authentication method, subject/actor token type, audience và scope phải phù hợp registration và policy thực tế. Không gửi client secret nếu client dùng phương thức xác thực khác như private_key_jwt hoặc mTLS.

### 6.2. Token type identifiers

RFC 8693 định nghĩa các token type identifier dạng URN. Một số giá trị thường gặp:

| Token type | Identifier |
|---|---|
| Access token | urn:ietf:params:oauth:token-type:access_token |
| Refresh token | urn:ietf:params:oauth:token-type:refresh_token |
| ID token | urn:ietf:params:oauth:token-type:id_token |
| JWT | urn:ietf:params:oauth:token-type:jwt |
| SAML 1.1 assertion | urn:ietf:params:oauth:token-type:saml1 |
| SAML 2.0 assertion | urn:ietf:params:oauth:token-type:saml2 |

Token type identifier mô tả loại security token, không chứng minh token hợp lệ. Authorization server vẫn phải kiểm tra nội dung, chữ ký hoặc cơ chế xác minh tương ứng và trust policy của issuer.

Không suy ra token type chỉ từ hình dạng chuỗi. Một JWT có thể là ID token, access token, client assertion hoặc token cho một profile khác; phải dựa vào type identifier, issuer, audience và profile đã được cấu hình.

## 7. Token response

Khi exchange thành công, authorization server trả token response theo RFC 8693. Response có các trường bắt buộc của OAuth token response và trường bổ sung của Token Exchange:

| Trường | Ý nghĩa |
|---|---|
| access_token | Bắt buộc; chứa token được cấp, kể cả khi token type được cấp không phải access token theo nghĩa thông thường |
| issued_token_type | Bắt buộc; token type identifier của token được cấp |
| token_type | Bắt buộc; loại token dùng trong authorization scheme, thường là Bearer khi phù hợp |
| expires_in | Tùy chọn; thời gian sống còn lại tính bằng giây |
| scope | Tùy chọn; scope thực tế được cấp nếu khác hoặc cần được biểu diễn theo response |

Client phải đọc issued_token_type để biết loại token thực tế đã nhận. Không chỉ dựa vào tên trường access_token để suy ra token type. Không giả định server luôn trả đúng loại client mong muốn.

Ví dụ:

    {
      "access_token": "EXCHANGED_ACCESS_TOKEN",
      "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
      "token_type": "Bearer",
      "expires_in": 300,
      "scope": "orders.read"
    }

Response thực tế có thể có các trường khác theo profile và implementation. Client phải bảo vệ response như credential, không ghi token vào log hoặc URL.

## 8. Audience, resource và scope của token mới

Mục đích quan trọng của Token Exchange là cấp token phù hợp với resource đích và quyền tối thiểu cần thiết.

### 8.1. Audience

audience chỉ định target audience mà client muốn token mới dành cho. Authorization server quyết định audience nào được phép theo client, subject, actor và policy.

Resource server phải kiểm tra audience của token mới đúng với API của nó. Không chấp nhận token dành cho orders-api ở billing-api chỉ vì cùng tin một issuer.

### 8.2. Resource

resource xác định resource server đích theo Resource Indicators for OAuth 2.0 (RFC 8707). Một request có thể dùng audience, resource hoặc cả hai theo cơ chế server hỗ trợ.

Client nên chỉ định target cụ thể thay vì yêu cầu token có thể dùng ở nhiều API. Authorization server phải xác minh resource identifier được phép và phát hành token theo policy tương ứng.

### 8.3. Scope

scope mô tả quyền client muốn có trên token mới. Authorization server có thể:

- Cấp đúng scope được yêu cầu.
- Cấp tập con hẹp hơn.
- Từ chối nếu scope không được phép.
- Áp dụng policy dựa trên subject, actor, client, audience, resource hoặc context.

Không được coi scope yêu cầu là quyền đã được cấp. Client phải đọc scope thực tế trong response hoặc token theo profile; resource server phải kiểm tra quyền khi xử lý request.

### 8.4. Downscoping

Downscoping là giảm quyền khi đổi token. Ví dụ token đầu vào có orders.read, orders.write, payments.read, nhưng gateway chỉ cần đọc đơn hàng. Token mới chỉ nên có orders.read và audience orders-api.

Token Exchange không bắt buộc mọi server phải giảm quyền trong mọi trường hợp. Đây là policy cần được thiết kế và kiểm tra tại authorization server. Client không thể tự xóa scope khỏi payload JWT để tạo token ít quyền hơn vì việc đó làm chữ ký không hợp lệ.

## 9. act và may_act trong JWT

RFC 8693 định nghĩa các claim JWT giúp thể hiện actor và quyền actor được phép hành động thay mặt subject.

### 9.1. Claim act

act thể hiện actor hiện tại trong ngữ cảnh delegation. Ví dụ:

    {
      "iss": "https://as.example.com",
      "sub": "user:alice",
      "aud": "orders-api",
      "scope": "orders.read",
      "act": {
        "sub": "service:order-gateway"
      },
      "exp": 1796382300
    }

Trong ví dụ, subject là Alice và actor là order-gateway. Resource server có thể ghi audit theo cả hai danh tính.

Nếu actor chain có nhiều lớp, claim act có thể lồng nhau để thể hiện actor trước đó. Cần giới hạn độ sâu và xác minh semantics theo profile để tránh tạo chuỗi actor mơ hồ hoặc không đáng tin.

Không coi act là bằng chứng tự đủ rằng actor được phép truy cập. Resource server cần tin issuer, xác minh token, kiểm tra audience và áp dụng policy actor/subject.

### 9.2. Claim may_act

may_act có thể xuất hiện trong subject token để chỉ ra actor nào được phép hành động thay mặt subject theo mô hình được issuer hỗ trợ.

Ví dụ khái niệm:

    {
      "sub": "user:alice",
      "may_act": {
        "sub": "service:order-gateway"
      }
    }

Authorization server có thể dùng claim này như một đầu vào policy khi quyết định có cho phép delegation hay không. Claim phải đến từ issuer đáng tin cậy và được xác minh theo profile của subject token.

may_act không thay thế policy phía authorization server. Không cho phép client tự thêm claim này vào token hoặc tự tuyên bố actor được ủy quyền.

## 10. Token Exchange trong mô hình on-behalf-of

Một use case phổ biến là API gọi downstream thay mặt người dùng:

    User
      |
      | đăng nhập qua OIDC
      v
    Client / Frontend
      |
      | access token dành cho API A
      v
    API A / Gateway
      |
      | Token Exchange:
      | subject_token = user access token
      | actor = API A
      | audience = API B
      | scope = quyền tối thiểu
      v
    Authorization Server
      |
      | exchanged access token
      v
    API A
      |
      | Authorization: Bearer exchanged token
      v
    API B

API B nhận token dành riêng cho mình, kiểm tra issuer, audience, thời hạn, chữ ký và scope. Nếu token thể hiện delegation, API B có thể kiểm tra subject và actor theo policy.

### 10.1. Không chuyển tiếp token đầu vào vô hạn

Nếu API A chuyển nguyên access token của người dùng tới API B, token có thể có audience sai hoặc quyền rộng hơn mức cần. Nếu token bị lộ tại API B, phạm vi ảnh hưởng có thể bao gồm các API khác.

Token Exchange giúp cấp token có audience và scope phù hợp với downstream. Nó không tự bảo đảm token mới luôn ít quyền hơn; policy phải quy định rõ.

### 10.2. Giữ ngữ cảnh người dùng

Nếu API B cần kiểm tra quyền của Alice trên một đơn hàng, token mới cần giữ subject hoặc có cơ chế đáng tin cậy để API B nhận diện user context. Nếu chỉ dùng client credentials của API A, API B chỉ thấy service identity và có thể không biết hành động đang thay mặt ai.

Không truyền user_id qua header do frontend tự gửi rồi coi đó là danh tính đã xác minh. Nếu cần truyền context ngoài token, phải có cơ chế xác thực nguồn gửi, bảo vệ tính toàn vẹn và ràng buộc với token exchange transaction.

## 11. Chuyển đổi token từ hệ thống bên ngoài

Token Exchange cũng có thể dùng khi một hệ thống nhận security token từ một trust domain khác và cần token nội bộ.

Ví dụ:

- Một đối tác gửi SAML 2.0 assertion; authorization server đổi assertion thành access token cho API nội bộ.
- Một nền tảng workload cấp JWT identity assertion; authorization server đổi thành access token dành cho một resource cụ thể.
- Một hệ thống cũ cấp token theo định dạng riêng; gateway chuyển token qua cơ chế exchange được cấu hình để nhận token nội bộ.

Điều kiện quan trọng:

- Issuer của token đầu vào phải được tin cậy và được cấu hình rõ.
- Loại token đầu vào phải được khai báo bằng token type identifier phù hợp.
- Token phải được xác minh đầy đủ theo định dạng/profile của nó.
- Subject, actor, audience và thời hạn phải được ánh xạ có kiểm soát.
- Không chấp nhận assertion chỉ vì nó được gửi qua TLS; phải xác minh chữ ký hoặc cơ chế trust tương ứng.

Token Exchange không phải cơ chế tự động liên kết hai hệ thống. Cần cấu hình trust relationship, mapping identity, tenant, issuer và policy giữa các bên.

## 12. Xác minh token đầu vào

Authorization server không được đổi một token chỉ vì client gửi nó tới token endpoint. Nó phải xác minh token đầu vào theo token type và trust configuration.

Các kiểm tra thường gồm:

1. Token type khai báo có được hỗ trợ không.
2. Token có được phát hành bởi issuer được tin cậy không.
3. Chữ ký hoặc cơ chế bảo vệ token có hợp lệ không.
4. Audience của token đầu vào có phù hợp với mục đích exchange không.
5. Token có còn hiệu lực theo exp, nbf và policy thời gian không.
6. Token có bị revoke, hết hạn hoặc vô hiệu hóa không nếu server có trạng thái tương ứng.
7. Subject có tồn tại và được phép tham gia giao dịch không.
8. Actor token, nếu có, có hợp lệ và được phép hành động không.
9. Client đã xác thực có quyền exchange loại token này không.
10. Target audience/resource/scope có nằm trong policy cho phép không.

Với JWT, phải xác minh chữ ký, issuer, audience, thời hạn và token profile. Với opaque token, dùng introspection hoặc cơ chế kiểm tra trạng thái được issuer hỗ trợ. Với SAML assertion, xác minh signature, issuer, recipient/audience, conditions và thời hạn theo SAML profile.

Không tự động tải metadata hoặc public key từ URL do token chưa xác minh cung cấp. Trust configuration phải được thiết lập từ trước.

## 13. Xác thực client và authorization policy

Client yêu cầu Token Exchange phải xác thực với token endpoint theo phương thức đã đăng ký. Có thể là client secret, private_key_jwt, mutual TLS hoặc cơ chế workload identity được authorization server hỗ trợ.

Authorization server cần quyết định dựa trên nhiều yếu tố:

- Client nào đang yêu cầu exchange?
- Subject token đại diện cho ai và được issuer nào phát hành?
- Actor token có hợp lệ và actor có được phép không?
- Client có được phép dùng Token Exchange grant không?
- Subject có cho phép hoặc có quyền thực hiện thao tác không?
- Target audience/resource có được client truy cập không?
- Scope yêu cầu có vượt quyền của subject hoặc actor không?
- Có yêu cầu tenant, device, risk hoặc context khác không?

Client authentication chỉ xác minh client. Nó không tự cấp quyền impersonate mọi user. Subject token hợp lệ cũng không có nghĩa client được phép đổi token sang mọi audience.

## 14. Ngăn privilege escalation và confused deputy

Confused deputy xảy ra khi một thành phần có quyền mạnh hơn bị lợi dụng để thực hiện hành động vượt quyền của caller.

Ví dụ:

1. portal-api có quyền gọi Token Exchange.
2. Alice gửi request yêu cầu đọc tài liệu của Bob.
3. portal-api gửi subject token của Alice nhưng yêu cầu audience và scope quá rộng.
4. Authorization server cấp token mới không kiểm tra quyền của subject hoặc actor.
5. Downstream API nhận token có quyền vượt quá Alice.

Biện pháp:

- Giới hạn client nào được dùng Token Exchange.
- Xác minh subject token và actor token độc lập.
- Ràng buộc actor với subject theo policy.
- Không cấp scope rộng hơn quyền mà subject và actor được phép sử dụng.
- Giới hạn audience/resource cụ thể.
- Giữ tenant context từ nguồn đã xác minh.
- Áp dụng object-level authorization tại downstream API.
- Ghi audit cả subject, actor, client và target resource.
- Giới hạn thời hạn token mới.

Không cho phép client tự chọn một subject bất kỳ bằng cách gửi token của người dùng khác. Authorization server phải kiểm tra token thuộc client/context và policy cho phép delegation.

## 15. Token Exchange khác gì các cơ chế OAuth khác?

| Cơ chế | Đầu vào chính | Token đại diện cho | Use case |
|---|---|---|---|
| Authorization Code | Authorization code + PKCE/client authentication | Quyền được cấp qua tương tác authorization của người dùng | Đăng nhập/ủy quyền user-facing |
| Client Credentials | Danh tính confidential client | Client/workload | Service-to-service không đại diện user |
| Refresh Token | Refresh token | Quyền đã cấp trước đó theo grant/session | Lấy access token mới khi token cũ hết hạn |
| Token Exchange | Subject token và tùy chọn actor token | Subject, actor hoặc workload theo policy | Đổi token theo target, scope hoặc delegation context |

Token Exchange không phải “refresh token nâng cấp”. Refresh thường gia hạn quyền đã được cấp trong grant hiện tại. Token Exchange tạo một token mới theo policy và target mới, có thể thay đổi audience, scope, token type hoặc actor context.

Token Exchange cũng không thay Authorization Code Flow khi ứng dụng cần người dùng xác thực và cấp consent. Nếu cần đăng nhập người dùng, hãy thực hiện OIDC flow phù hợp trước rồi mới dùng token exchange cho các bước gọi downstream.

## 16. Token response và xử lý lỗi

Client cần xử lý các lỗi token endpoint theo ngữ nghĩa OAuth và extension:

| Lỗi | Ý nghĩa thường gặp | Hành động |
|---|---|---|
| invalid_request | Thiếu tham số, sai cấu trúc hoặc tham số không hợp lệ | Sửa request; không retry y nguyên |
| invalid_client | Client authentication thất bại | Kiểm tra registration/credential; không lặp nhanh |
| invalid_grant | Subject/actor token hoặc grant không hợp lệ | Dừng exchange và kiểm tra token/policy |
| unauthorized_client | Client không được phép dùng grant | Cập nhật quyền client qua quy trình quản trị |
| unsupported_grant_type | Server không hỗ trợ grant hoặc grant type sai | Kiểm tra khả năng server và cấu hình |
| invalid_scope | Scope yêu cầu không được phép hoặc không hợp lệ | Yêu cầu scope phù hợp policy |
| invalid_target | Target audience/resource không hợp lệ hoặc không được phép | Kiểm tra target đã đăng ký và policy |

Không retry vô hạn với cùng subject/actor token. Khi token đầu vào hết hạn hoặc bị revoke, cần lấy token đầu vào mới qua flow phù hợp hoặc kết thúc giao dịch.

Không trả chi tiết nội bộ của policy hoặc token validation cho client cuối. Log nội bộ cần có correlation ID và mã lỗi, nhưng không ghi subject token, actor token, access token hoặc client secret nguyên vẹn.

## 17. Bảo vệ token mới

Token mới vẫn là credential. Sau khi nhận response:

- Đọc issued_token_type và xác nhận đúng loại token mong đợi.
- Kiểm tra scope thực tế và metadata liên quan.
- Lưu token trong bộ nhớ hoặc secure store phù hợp với môi trường.
- Giới hạn token theo audience và thời hạn.
- Không ghi token vào log, URL, telemetry, crash report hoặc message không được bảo vệ.
- Chỉ gửi token tới resource server có audience phù hợp.
- Không chuyển token mới sang service khác nếu không có authorization policy.
- Xóa token khỏi cache khi hết hạn hoặc bị thu hồi theo cơ chế hỗ trợ.

Resource server nhận token mới vẫn phải xác minh token độc lập. Không tin token chỉ vì nó được một service nội bộ chuyển tiếp.

## 18. JWT access token sau Token Exchange

Nếu authorization server cấp JWT access token, token có thể chứa:

- iss: issuer.
- sub: subject.
- aud: resource server đích.
- scope hoặc claim quyền tương đương.
- client_id: client được cấp token.
- act: actor trong delegation nếu có.
- exp, iat, jti: claim thời gian và định danh token.

Ví dụ:

    {
      "iss": "https://as.example.com",
      "sub": "user:alice",
      "aud": "orders-api",
      "client_id": "order-gateway",
      "scope": "orders.read",
      "act": {
        "sub": "service:order-gateway"
      },
      "iat": 1796382000,
      "exp": 1796382300,
      "jti": "exchanged-token-123"
    }

Đây là ví dụ minh họa. Tập claim và semantics phải theo token profile mà authorization server và resource server thống nhất. Không giả định mọi JWT access token đều có act hoặc client_id.

Resource server phải xác minh chữ ký, issuer, audience, thời hạn, token type/profile và authorization policy. Nếu dùng opaque token, resource server có thể dùng introspection thay vì tự giải mã JWT.

## 19. Audit và truy vết delegation chain

Trong hệ thống nhiều dịch vụ, cần biết ai là subject, service nào là actor và request đã đi qua những thành phần nào.

Audit event nên ghi:

- Subject reference đã được xác minh.
- Actor/client reference.
- Issuer và audience.
- Scope được cấp.
- Token exchange correlation ID.
- Kết quả policy decision.
- Target resource và thao tác.
- Thời điểm và service thực hiện.

Không ghi token nguyên vẹn hoặc dữ liệu xác thực bí mật. Subject identifier có thể là dữ liệu cá nhân; cần áp dụng pseudonymization, retention và access control phù hợp.

Nếu token chứa actor chain lồng nhau, hệ thống cần giới hạn độ sâu, kiểm tra nguồn claim và tránh chấp nhận actor chain do client tự tạo. Downstream chỉ tin actor chain do issuer đáng tin cậy ký theo profile đã thống nhất.

## 20. Ví dụ kiến trúc

### 20.1. API gateway đổi token theo audience

    Mobile / Web Client
        |
        | user access token (aud = gateway-api)
        v
    API Gateway
        |
        | token exchange:
        | subject_token = user token
        | audience = orders-api
        | scope = orders.read
        v
    Authorization Server
        |
        | exchanged token
        v
    API Gateway
        |
        | Bearer exchanged token
        v
    Orders API

Gateway không gửi token đầu vào tới mọi downstream API. Mỗi API nhận token có audience và scope riêng.

### 20.2. Delegation qua nhiều service

    User Alice
       |
       v
    Frontend -> API A -> API B -> API C
                  |       |       |
                  +-------+-------+
                          |
                     Authorization Server

Mỗi bước cần xác định actor hiện tại, subject được đại diện, audience tiếp theo và scope tối thiểu. Không nên để API A phát token có quyền dùng ở mọi service trong toàn bộ chuỗi.

### 20.3. Đổi assertion từ trust domain ngoài

    External Identity / Workload
        |
        | signed JWT or SAML assertion
        v
    Trusted Token Exchange Client
        |
        | subject_token + subject_token_type
        v
    Authorization Server
        |
        | validate issuer, signature, audience, conditions
        | map identity and apply policy
        v
    Internal Access Token
        |
        v
    Internal Resource API

Trust mapping phải được quản lý rõ. Không ánh xạ subject từ hệ thống ngoài sang tài khoản nội bộ chỉ dựa trên email hoặc chuỗi định danh chưa được xác minh.

## 21. Lỗi triển khai thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Chuyển tiếp token đầu vào tới mọi API | Sai audience và quyền quá rộng | Exchange token theo từng resource |
| Tin subject_token mà không xác minh | Token giả hoặc token từ issuer không tin cậy được đổi | Xác minh theo token type và issuer |
| Bỏ qua actor identity | Audit không biết service nào hành động | Dùng actor token hoặc client identity và policy rõ |
| Coi actor token là quyền impersonate mọi subject | Privilege escalation | Ràng buộc actor-subject bằng policy |
| Cho client tự chọn audience bất kỳ | Token được cấp cho resource không được phép | Allowlist target và kiểm tra policy |
| Cấp mọi scope được yêu cầu | Downstream có quyền vượt nhu cầu | Downscoping và least privilege |
| Dùng client credentials thay delegated token | Mất user context; confused deputy | Token Exchange hoặc delegated flow phù hợp |
| Nhầm ID token với access token | Dùng assertion đăng nhập sai mục đích | Validator và audience riêng theo token type |
| Tin act/may_act từ token chưa xác minh | Actor giả hoặc delegation giả | Xác minh issuer/chữ ký/profile trước |
| Không giới hạn token lifetime | Token bị lộ có thời gian sử dụng dài | Token ngắn hạn và policy revoke |
| Không audit actor và subject | Khó điều tra hành động thay mặt user | Audit hai danh tính và target |
| Log token request/response đầy đủ | Rò rỉ subject/actor/access token | Redact credential và giới hạn log |

## 22. Checklist triển khai

- [ ] Authorization server hỗ trợ Token Exchange grant và client được cấp quyền rõ ràng.
- [ ] Client xác thực bằng phương thức đã đăng ký.
- [ ] subject_token và subject_token_type được cung cấp chính xác.
- [ ] Nếu có actor_token, actor_token_type cũng được cung cấp.
- [ ] Subject token được xác minh theo issuer, signature/introspection, audience, thời hạn và profile.
- [ ] Actor token được xác minh độc lập và ràng buộc với client/subject theo policy.
- [ ] Impersonation và delegation được phân biệt rõ trong thiết kế.
- [ ] act/may_act chỉ được tin khi đến từ issuer đáng tin cậy và đã xác minh.
- [ ] Audience/resource chỉ tới API đích cần thiết.
- [ ] Scope được downscope theo quyền tối thiểu.
- [ ] Token response được kiểm tra issued_token_type, token_type, expiry và scope thực tế.
- [ ] Token mới được lưu và truyền như credential nhạy cảm.
- [ ] Resource server xác minh token mới độc lập.
- [ ] API vẫn kiểm tra tenant và object-level authorization.
- [ ] Có kiểm soát confused deputy và privilege escalation.
- [ ] Audit có subject, actor, client, audience, scope và correlation ID.
- [ ] Có giới hạn thời hạn token và quy trình xử lý thu hồi.
- [ ] Không ghi token, assertion hoặc client credential vào log.
- [ ] Có kiểm thử token sai issuer/type/audience, actor không được phép, scope vượt quyền và target không hợp lệ.

## 23. Bài tập thực hành

1. API A nhận access token của Alice dành cho API A nhưng cần gọi API B. Thiết kế Token Exchange request với subject, actor, audience và scope phù hợp.
2. Phân biệt impersonation và delegation bằng ví dụ user:alice và service:gateway.
3. Một subject token có may_act cho service:gateway. Nêu những kiểm tra authorization server vẫn phải thực hiện trước khi cấp token.
4. Một client yêu cầu audience billing-api dù registration chỉ được phép gọi orders-api. Xác định kết quả mong đợi và lý do.
5. Một token mới có scope orders.read orders.write, trong khi tác vụ chỉ cần đọc. Đề xuất policy downscoping.
6. Một API B nhận token có chữ ký hợp lệ nhưng audience là API A. Giải thích vì sao phải từ chối.
7. Thiết kế audit record để truy vết subject, actor và delegation chain mà không lưu token nguyên vẹn.
8. Một hệ thống bên ngoài gửi SAML assertion. Liệt kê những điều cần xác minh trước khi exchange sang access token nội bộ.

## 24. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Token Exchange | OAuth grant đổi một security token lấy token khác theo policy |
| RFC 8693 | Đặc tả OAuth 2.0 Token Exchange |
| Subject | Thực thể mà quyền hoặc hành động đang được đại diện |
| Actor | Client/service thực hiện hành động thay mặt subject |
| subject_token | Token đầu vào đại diện subject |
| actor_token | Token đầu vào nhận diện actor |
| requested_token_type | Loại token client muốn nhận |
| issued_token_type | Loại token authorization server thực sự cấp |
| Impersonation | Actor hành động dưới danh tính subject |
| Delegation | Actor giữ danh tính riêng và hành động thay mặt subject |
| act | Claim thể hiện actor trong JWT |
| may_act | Claim có thể chỉ định actor được phép hành động thay mặt subject |
| Audience | Resource server dự kiến nhận token |
| Resource indicator | Định danh resource server đích |
| Downscoping | Giảm scope/quyền trong token được cấp |
| On-behalf-of | Mô hình service gọi downstream thay mặt user |
| Confused deputy | Thành phần có quyền mạnh bị lợi dụng để vượt quyền caller |

Token Exchange cho phép chuyển một security token hiện có thành token phù hợp với target và ngữ cảnh mới. Giá trị của nó nằm ở việc giới hạn audience, scope và thể hiện rõ subject/actor khi delegation cần thiết. An toàn phụ thuộc vào việc xác minh token đầu vào, xác thực client, kiểm tra quyền actor-subject và áp dụng policy tại authorization server. Token mới vẫn phải được resource server xác minh và authorization theo tenant, đối tượng, thao tác; không được coi việc exchange thành công là quyền truy cập vô hạn.
