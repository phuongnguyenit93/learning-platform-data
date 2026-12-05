# Kiểm tra token type khi xác minh opaque access token

> **Chương:** Token validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Phân biệt **loại credential**, **token type trong OAuth**, **cách trình token** và **định dạng token**; biết cách Resource Server (RS) từ chối token sai mục đích hoặc sai cơ chế bảo vệ khi dùng **opaque access token** và **introspection**. Kết hợp kiểm tra loại token với trạng thái **active**, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 1. Vì sao phải kiểm tra token type?

Một Resource API nhận yêu cầu:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer U6xQ2aV8pL4mN9rT3yD7
~~~

Chỉ nhìn vào chuỗi **U6xQ2aV8pL4mN9rT3yD7**, API không thể biết đó là:

- Một **access token** được AS cấp để gọi Resource API.
- Một **refresh token** chỉ được dùng ở token endpoint để xin access token mới.
- Một **ID token** nhằm chuyển thông tin xác thực đến OAuth/OIDC Client.
- Một **authorization code** dùng một lần để đổi token.
- Một chuỗi ngẫu nhiên do kẻ tấn công tự tạo.

Nhiều loại credential trong các nhóm này **có thể cùng là chuỗi opaque**, nên việc “trông có vẻ hợp lệ”, có cùng độ dài, hoặc xuất hiện sau từ **Bearer** không chứng minh rằng đó là access token.

Nếu Resource Server chỉ kiểm tra một metadata như **active=true** rồi cho phép gọi API, nó có nguy cơ bị **token substitution / token confusion**: một credential hợp lệ cho mục đích khác bị sử dụng ở ngữ cảnh không được cấp quyền.

**Nguyên tắc:** Resource API phải chỉ chấp nhận **đúng loại access token**, với **cơ chế trình token được cho phép**, được AS tin cậy xác nhận và đáp ứng chính sách audience, scope, thời gian và quyền tài nguyên. Không được dùng token của bước này thay thế token của bước khác.

## 2. Ba nghĩa khác nhau của “token type”

Từ **token type** dễ gây nhầm vì xuất hiện ở nhiều lớp. Khi kiểm tra, phải xác định đang nói đến lớp nào.

| Khái niệm | Câu hỏi | Ví dụ | Nguồn thông tin đúng |
|---|---|---|---|
| **Loại credential / mục đích** | Giá trị này dùng để làm gì? | access token, refresh token, ID token, authorization code | AS, token state, hợp đồng bảo mật |
| **OAuth token type / presentation scheme** | Token được Client trình với cơ chế nào? | Bearer, DPoP | Phản hồi token endpoint, profile và policy RS |
| **Định dạng / biểu diễn** | Chuỗi token chứa hay không chứa claims tự mô tả? | opaque reference token, JWT access token | Hợp đồng giữa AS và RS |
| **Ràng buộc với người gửi** | Ai được phép trình token? | Bearer không ràng buộc, mTLS-bound, DPoP-bound | AS và bằng chứng mật mã tại RS |
| **Vai trò trong luồng** | Token nằm ở endpoint nào? | access token tại Resource API; refresh token tại token endpoint | Định nghĩa grant và endpoint |

Ví dụ một giá trị có thể là **opaque access token** với **token_type = Bearer**, nhưng lại **ràng buộc chứng thư mTLS**. Vì vậy, một chữ **Bearer** không đủ để kết luận token hoàn toàn không có sender constraint trong mọi hệ thống.

Một ví dụ khác là **DPoP-bound opaque access token**: chuỗi access token vẫn có thể opaque; cơ chế sử dụng có token type **DPoP** và yêu cầu bằng chứng sở hữu khóa khi gọi Resource API. **DPoP không đồng nghĩa JWT access token**: DPoP proof là JWT ký số, trong khi chính access token có thể vẫn là chuỗi opaque.

### 2.1. Phân loại theo mục đích

| Credential | Dùng ở đâu? | Resource API có chấp nhận như access token không? |
|---|---|---|
| **Access token** | Resource Server đúng audience/scope | **Có thể**, sau khi xác minh toàn bộ điều kiện |
| **Refresh token** | Token endpoint để xin token mới | **Không** |
| **ID token** | OIDC Client để nhận thông tin xác thực | **Không**, trừ khi hệ thống có cơ chế độc lập được định nghĩa rõ; không đánh đồng ID token với OAuth access token |
| **Authorization code** | Token endpoint trong grant authorization_code | **Không** |
| **Client assertion** | Endpoint yêu cầu Client authentication | **Không** |
| **DPoP proof JWT** | Đi kèm request để chứng minh sở hữu khóa | **Không** dùng thay cho access token |
| **Introspection caller credential** | Bảo vệ quyền RS gọi introspection endpoint | **Không** dùng thay access token của Client |

**Lỗi quan trọng:** một refresh token có thể vẫn đang “active” trong kho AS, nhưng nó **không được phép** trở thành credential gọi API. Kiểm tra trạng thái còn hoạt động và kiểm tra **đúng mục đích** là hai việc khác nhau.

### 2.2. Phân loại theo định dạng

**Opaque** nói về tính chất **không tự giải nghĩa ở phía RS**, còn **JWT** nói về định dạng claim-based có thể được RS xác minh khi có cấu hình và khóa tin cậy.

Một JWT có thể được dùng làm **access token** hoặc **ID token**. Do đó, “đây là JWT” **không** chứng minh nó là OAuth access token dành cho Resource API.

Tương tự, opaque token có thể dùng cho access hoặc refresh. Do đó, “đây là opaque token” **không** chứng minh nó được phép dùng tại Resource API.

### 2.3. Phân loại theo cơ chế trình token

Trong OAuth 2.0, phản hồi thành công của token endpoint có **token_type**, ví dụ:

~~~json
{
  "access_token": "e8Q5mR2uT7cY4zL0pK9s",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**token_type** hướng dẫn cách dùng access token. Trong ví dụ, Client trình token qua header **Authorization: Bearer** khi gọi Resource API.

Giá trị OAuth **token_type** được so sánh **không phân biệt chữ hoa/chữ thường** theo RFC 6749, mục 7.1. Điều này không làm thay đổi yêu cầu kiểm tra đúng loại và cơ chế sử dụng; ví dụ **Bearer** và **bearer** thể hiện cùng một token type, còn **DPoP** là một token type khác.

Giá trị **token_type** không phải một trường tiêu chuẩn dùng để phân biệt **access_token** với **refresh_token**. Với yêu cầu phân biệt mục đích, RS cần sự bảo đảm khác từ AS hoặc metadata riêng đã được tin cậy.

## 3. Những trường và vị trí không được nhầm lẫn

| Vị trí | Trường hoặc header | Nghĩa thực tế |
|---|---|---|
| Token endpoint response | **access_token** | Giá trị token được cấp để gọi RS |
| Token endpoint response | **token_type** | Cách trình access token, ví dụ Bearer hoặc DPoP |
| Token endpoint response | **refresh_token** | Credential để xin token mới, không phải access token |
| Resource API request | **Authorization: Bearer ...** | Client đang dùng Bearer HTTP authentication scheme |
| Resource API request | **Authorization: DPoP ...** | Client dùng DPoP authorization scheme theo profile tương ứng |
| Introspection request body | **token** | Giá trị cần kiểm tra hiệu lực |
| Introspection request body | **token_type_hint** | **Gợi ý** loại token để AS tra cứu |
| Introspection response | **token_type** | Metadata **tùy chọn**, kiểu token theo OAuth 2.0 |
| Introspection response | **active** | Kết luận token đang hoạt động trong ngữ cảnh, **bắt buộc** theo RFC 7662 |
| JWT header | **typ** | Loại đối tượng JWT theo profile; chỉ đáng tin sau kiểm tra JWT đầy đủ |
| Metadata mở rộng của AS | **token_use** / **token_class** | Có thể biểu diễn access/refresh nhưng **không phải trường bắt buộc của RFC 7662** |

Bảng này giải thích tại sao một RS không thể chỉ nhìn tên trường giống nhau để thay thế cho nhau.

**Ví dụ:** **token_type_hint=access_token** ở request introspection **không có giá trị như một tuyên bố có chữ ký** rằng token đang hỏi là access token. Đây chỉ là tối ưu hóa tra cứu, không phải kiểm tra bảo mật.

## 4. token_type_hint: gợi ý, không phải bằng chứng

[RFC 7662, mục 2.1](https://www.rfc-editor.org/rfc/rfc7662#section-2.1) định nghĩa tham số **token_type_hint** tùy chọn. Một request thường có dạng:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opaque-value-here&token_type_hint=access_token
~~~

Ở đây:

- **token** là giá trị thực tế được tra cứu.
- **token_type_hint** là gợi ý để AS chọn kho dữ liệu hoặc loại token cần thử trước.
- AS **không được coi hint là chứng cứ cho phép dùng token tại RS**.
- Bên gọi introspection vẫn phải được AS xác thực/phân quyền theo chính sách.
- Giá trị hint thường được đăng ký như **access_token** hoặc **refresh_token**, không đồng nghĩa token_type trong phản hồi **Bearer**.

Theo quy tắc của RFC 7662, nếu AS không tìm được token theo hint đã cho, AS **phải mở rộng việc tìm kiếm** sang các loại token được nó hỗ trợ. Vì vậy, một token khác loại vẫn có thể được tìm thấy dù hint ban đầu là **access_token**.

### 4.1. Kịch bản token substitution

Giả sử một Client vô tình hoặc cố ý gửi **refresh token** vào header:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <REFRESH_TOKEN>
~~~

RS lại introspect với:

~~~text
token=<REFRESH_TOKEN>
token_type_hint=access_token
~~~

Nếu AS mở rộng tra cứu, nó có thể tìm được **refresh token** và xác định token ấy còn hoạt động theo mục đích refresh. **Kết quả active=true nếu có không tự động biến refresh token thành access token.**

Nếu RS chỉ làm:

~~~text
if response.active == true:
    allow_api_request()
~~~

thì đã tạo cơ hội dùng **credential sai mục đích** để gọi API. Đây là lỗi kiểm soát loại token.

### 4.2. Hướng bảo vệ

Một thiết kế an toàn phải có **bảo đảm về loại credential** từ phía AS hoặc hợp đồng xác minh:

1. AS lưu **token purpose/class** trong bản ghi token.
2. AS có thể **chỉ xác nhận token active cho RS khi đó là access token** trong ngữ cảnh đã đăng ký, hoặc cung cấp metadata đáng tin cậy về token class.
3. RS có policy **chỉ chấp nhận access token**, không tự tin token_type_hint.
4. Nếu AS hỗ trợ extension **token_use = access_token**, RS kiểm tra trường theo hợp đồng đã cấu hình và xác minh nguồn response.
5. Nếu RS không có cách tin cậy để phân biệt, **không mặc nhiên cho phép** token chỉ vì active=true.

**Không cần AS nào cũng phải dùng trường token_use.** Đây chỉ là một ví dụ về metadata mở rộng. Có thể dùng AS introspection policy bảo đảm phân loại theo caller/resource, endpoint tách biệt, token store phân loại hoặc cơ chế khác **thực sự ngăn token sai mục đích được chấp nhận**.

## 5. token_type trong introspection response có ý nghĩa gì?

Theo [RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), introspection response có thể chứa trường **token_type**. Đây là trường **tùy chọn**, mô tả loại token theo khái niệm token type trong OAuth 2.0.

Ví dụ:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Ở đây **token_type=Bearer** cho biết kiểu token/cách dùng theo hợp đồng, nhưng không đủ một mình để chứng minh:

- Đây chắc chắn là **access token** thay vì một credential khác.
- Token chưa bị thu hồi, không cần kiểm tra **active**.
- Token được cấp cho **orders-api**; vẫn phải kiểm tra audience.
- Token có đủ **orders:read**; vẫn phải kiểm tra scope.
- Token thuộc đúng người/tenant cho đơn hàng cần đọc.
- Token không có sender constraint; cần xem profile và metadata binding nếu áp dụng.

### 5.1. Nếu token_type vắng mặt

Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Phản hồi này **không sai RFC 7662 chỉ vì thiếu token_type**. Quyết định nhận token tùy vào hợp đồng RS–AS:

- **Nếu API yêu cầu token_type phải có:** từ chối hoặc coi phản hồi không đáp ứng policy.
- **Nếu AS bảo đảm tất cả access token cho API này dùng Bearer và chỉ access token được coi active cho caller:** có thể dùng bảo đảm tin cậy đó, không tự suy loại từ chuỗi.
- **Nếu RS hỗ trợ nhiều cơ chế trình token:** cần một quy tắc xác định loại phù hợp và sender binding; không mặc định đổi sang Bearer khi metadata mơ hồ.
- **Nếu thiếu cách xác minh token purpose:** không cấp quyền dựa trên active=true đơn độc.

Vì trường là tùy chọn theo chuẩn, **không nên viết mã dùng token_type như một trường luôn có** mà không có chính sách lỗi rõ ràng.

### 5.2. Nếu token_type mâu thuẫn với request

Giả sử Client trình:

~~~http
Authorization: Bearer <opaque-token>
~~~

Nhưng introspection trả:

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

Nếu AS sử dụng token_type để biểu diễn DPoP-bound access token theo profile, **RS không được hạ cấp sang Bearer**. Phải kiểm tra cơ chế DPoP, bằng chứng sở hữu khóa và metadata binding theo chính sách. Với request chỉ có Bearer, từ chối là hướng xử lý an toàn trong profile này.

Tương tự, nếu RS chỉ hỗ trợ Bearer mà phản hồi yêu cầu một loại token khác không được hỗ trợ, **không chấp nhận loại không biết** rồi bỏ qua kiểm tra đặc thù.

### 5.3. Không biến giá trị tùy ý thành chính sách

Client không được quyền thêm metadata như:

~~~http
X-Token-Type: access_token
X-Trusted-Token: true
~~~

rồi khiến RS bỏ qua xác minh. Những header do Client tự tạo chỉ là dữ liệu không đáng tin. Kiểm tra token type phải dựa trên **cấu hình AS/RS và response được xác minh nguồn**, không dựa trên lời khai của Client.

## 6. Bearer: đúng scheme chưa đủ để xác thực token

Trong kiểu sử dụng thông dụng của OAuth 2.0, token endpoint có thể trả:

~~~json
{
  "access_token": "c8K1wM5sP9yX2eF7rQ3n",
  "token_type": "Bearer",
  "expires_in": 600
}
~~~

Client gửi:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer c8K1wM5sP9yX2eF7rQ3n
~~~

Theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), Bearer token cho phép người sở hữu token sử dụng nó trong phạm vi được cấp. Nhưng **scheme Bearer không tự xác thực nội dung sau nó**.

RS phải tách riêng:

1. **Parsing:** chỉ nhận một Authorization credential theo scheme được cấu hình; giới hạn độ dài/ký tự.
2. **Validation:** xác minh token đúng nguồn AS, đúng class access token, active, còn hạn, audience và scope.
3. **Domain authorization:** user/service có quyền truy cập tài nguyên cụ thể hay không.

### 6.1. Nếu Client gửi Basic thay vì Bearer

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Basic <SOME_CREDENTIAL>
~~~

Một Resource API yêu cầu Bearer không nên coi credential Basic là access token. Có thể trả **401 Unauthorized** kèm Bearer challenge thích hợp. Chỉ cho phép các scheme mà Resource API thực sự triển khai và cấu hình.

### 6.2. Nếu Client gửi token trong URL

~~~http
GET /orders/123?access_token=c8K1wM5sP9yX2eF7rQ3n HTTP/1.1
~~~

Dù có cách sử dụng URI query được RFC 6750 mô tả cho trường hợp đặc biệt, **không nên dùng** vì token có thể rò rỉ qua browser history, proxy access log, referrer và telemetry. Ưu tiên **Authorization header** phù hợp và từ chối các cách truyền không được API cho phép.

### 6.3. Không chấp nhận nhiều nguồn token mâu thuẫn

Nếu request đồng thời có **Authorization: Bearer A** và token B trong body/query, RS không nên chọn tùy tiện. Các framework an toàn cần chính sách rõ (thường từ chối request không hợp lệ) để tránh token confusion giữa các tầng proxy, middleware và backend.

## 7. DPoP: khác scheme, khác bằng chứng, access token vẫn có thể opaque

[**RFC 9449 — Demonstrating Proof of Possession**](https://www.rfc-editor.org/rfc/rfc9449) mô tả phương thức dùng khóa bất đối xứng để ràng buộc token với người gửi. Token endpoint có thể trả một **DPoP-bound access token** cùng **token_type = DPoP**.

~~~json
{
  "access_token": "r5F0mK8xT3vC1zN9wQ6p",
  "token_type": "DPoP",
  "expires_in": 300,
  "scope": "orders:read"
}
~~~

**Access token ở đây vẫn có thể là opaque**. Client thường gọi API với scheme DPoP và header chứa **DPoP proof JWT**:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP r5F0mK8xT3vC1zN9wQ6p
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

**Đây là hai giá trị khác nhau:**

- **Access token** ở header Authorization: dùng để xác minh quyền OAuth.
- **DPoP proof JWT** ở header DPoP: chứng minh người gọi sở hữu khóa gắn với token và request.

### 7.1. Kiểm tra DPoP tại Resource Server

Khi hỗ trợ DPoP-bound token, RS cần những kiểm tra theo profile, bao gồm:

- Proof JWT có chữ ký hợp lệ, khóa công khai và thuật toán được phép.
- **htm** khớp HTTP method; **htu** khớp URI theo cách chuẩn hóa của DPoP.
- **iat**/nonce và cửa sổ thời gian được kiểm soát; **jti** được xử lý chống replay theo cơ chế RS thiết kế.
- **ath** trong proof ràng buộc hash của access token đang được dùng.
- Khóa của proof phù hợp với khóa mà AS ràng buộc với access token, ví dụ metadata **cnf.jkt** trong hợp đồng introspection.
- Token còn active, đúng audience/scope/thời hạn và người gọi có quyền tài nguyên.

Nếu thiếu bằng chứng, bằng chứng sai hoặc binding không khớp, **không cấp quyền**. Không có bước an toàn nào là “nếu DPoP lỗi thì thử lại như Bearer” cho token đã bị ràng buộc.

### 7.2. Vì sao chỉ dựa token_type=DPoP vẫn chưa đủ?

Giống Bearer, **token_type chỉ mô tả cơ chế trình token**. Để chống replay, RS phải xác minh cryptographic proof và ràng buộc khóa. Nếu AS trả token_type DPoP nhưng không có metadata tin cậy về key binding, RS cần làm rõ hợp đồng trước khi chấp nhận token.

**Không** suy rằng opaque token không thể dùng DPoP chỉ vì không chứa JWT header. JWT trong DPoP chính là **proof**, không nhất thiết là access token.

## 8. mTLS-bound access token: chữ Bearer chưa chứng minh không có ràng buộc

Theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), OAuth 2.0 có thể sử dụng **certificate-bound access token**. Trong mô hình này, token gắn với chứng thư của Client, và RS cần kiểm tra chứng thư khi Client trình token.

Một phản hồi introspection có thể chứa metadata mở rộng phù hợp profile:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
~~~

**token_type=Bearer** không có nghĩa RS được phép bỏ qua **cnf**. Nếu token được ràng buộc chứng thư, RS cần:

1. Lấy chứng thư Client thực sự được xác minh ở kết nối bảo vệ request.
2. Tính hoặc lấy thumbprint phù hợp với profile.
3. Đối chiếu với thumbprint ràng buộc AS đã công bố đáng tin cậy.
4. Từ chối khi Client không chứng minh được sở hữu chứng thư tương ứng.
5. Vẫn kiểm tra active, exp, audience, scope và quyền dữ liệu.

**Phân biệt hai chiều mTLS:**

- **RS ↔ AS:** mTLS có thể dùng để **Resource Server xác thực khi gọi introspection**.
- **Client ↔ RS:** mTLS có thể dùng để **Client chứng minh sender constraint của access token**.

Chứng thư RS gửi đến AS **không phải bằng chứng** rằng Client đang gọi Resource API có quyền sử dụng token.

### 8.1. Gateway kết thúc TLS

Nếu mTLS kết thúc ở API Gateway, backend không được tin header **X-Client-Cert** do Client tùy ý gửi. Gateway phải loại bỏ header đầu vào không tin cậy, xác minh chứng thư, rồi chuyển identity/binding context qua một kênh nội bộ có xác thực hoặc bằng khẳng định bảo vệ tương đương.

Nếu không duy trì ranh giới tin cậy, backend có thể nhận giả chứng thư và **bỏ qua kiểm tra sender constraint**, dù AS đã phát hành token ràng buộc đúng cách.

## 9. Kiểm tra đúng token class khi AS hỗ trợ nhiều loại token

Một Authorization Server có thể phát hành:

- Opaque access token.
- Opaque refresh token.
- JWT access token cho một số Resource Server.
- ID token JWT cho OIDC Client.
- Token hoặc assertion của các grant mở rộng.

Tất cả có thể tồn tại đồng thời và chia sẻ cơ sở hạ tầng introspection. **RS phải có chính sách rõ về loại credential được phép tại từng endpoint**.

### 9.1. Thiết kế hợp đồng giữa AS và RS

Một hợp đồng mẫu có thể ghi:

~~~yaml
resource_server_policy:
  issuer: "https://auth.example.vn"
  resource_id: "orders-api"
  accepted_credential_class: "access_token"
  accepted_access_token_format: "opaque"
  accepted_presentation_schemes: ["Bearer"]

  introspection_contract:
    caller_authentication_required: true
    active_true_only_for_authorized_access_tokens: true
    audience_required: true
    scope_required: true
    expiry_required: true
    allow_refresh_tokens_as_api_tokens: false
~~~

**Đây là cấu hình minh họa, không phải schema do OAuth RFC bắt buộc.** Ý nghĩa quan trọng là AS phải bảo đảm khi RS đã xác thực và truy vấn trong ngữ cảnh **orders-api**, câu trả lời active=true thực sự tương ứng với **access token được phép dùng tại Resource Server đó**, hoặc cung cấp metadata tin cậy đủ để RS xác minh.

### 9.2. Dùng metadata mở rộng nếu cần phân biệt class

Một AS có thể hỗ trợ trường riêng:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "token_use": "access_token",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**token_use không phải trường chuẩn bắt buộc trong RFC 7662.** Nếu dùng, cần văn bản hóa:

- Giá trị nào được phép: access_token, refresh_token hoặc tập giá trị cụ thể khác.
- Trường có bắt buộc với tất cả token mà RS nhận không.
- AS bảo đảm chính xác nguồn và kiểu của metadata ra sao.
- RS phải làm gì nếu thiếu trường, nhận giá trị lạ hoặc metadata mâu thuẫn.
- Các RS và AS cùng hiểu chính xác loại token được gắn nhãn.

Một trường mở rộng **chỉ hữu ích khi được AS tin cậy cung cấp**. Header như **X-Token-Use: access_token** do Client gửi không thay thế được.

### 9.3. Tách kho hoặc namespace token

AS có thể dùng reference token với prefix/namespace để tiện quản trị:

~~~text
at_<random-reference>    (access token)
rt_<random-reference>    (refresh token)
~~~

Nhưng **prefix không phải bằng chứng**; attacker có thể tự thêm **at_**. AS vẫn phải xác minh bản ghi token, nguồn phát hành, trạng thái và mục đích trong kho tin cậy. Prefix có thể giúp định tuyến tra cứu nếu được thiết kế cẩn thận, nhưng không được thay thế validation.

Tương tự, **độ dài 43 ký tự**, số dấu chấm hoặc ký tự Base64url không chứng minh đây là access token.

## 10. Nếu Resource Server hỗ trợ cả opaque token và JWT

Một số hệ thống chuyển đổi từ opaque sang JWT hoặc có nhiều AS/token profile. Đây là nơi dễ xuất hiện **format confusion** và **cross-JWT confusion**.

### 10.1. Opaque và JWT không phải cùng một quy trình xác minh

~~~mermaid
flowchart TD
    A["API request chứa access token"] --> B["Chọn profile đã cấu hình cho issuer/API"]
    B --> C{"Profile được phép?"}
    C -->|"Opaque access token"| D["Introspection với AS tin cậy"]
    C -->|"JWT access token"| E["Xác minh chữ ký, khóa, issuer, typ, aud, exp..."]
    C -->|"Không nhận biết hoặc không được phép"| X["Từ chối"]
    D --> F["Kiểm tra class, active, audience, scope, exp, binding"]
    E --> G["Kiểm tra JWT access-token profile, claims, binding"]
    F --> H["Phân quyền trên tài nguyên"]
    G --> H
    H --> I["Cho phép hoặc từ chối"]
~~~

**Không** lựa chọn “JWT hay opaque” bằng cách tin dữ liệu do attacker tự đưa vào. Ví dụ chuỗi có ba phần ngăn bằng dấu chấm chưa chắc là access token JWT được AS tin cậy ký, và một JWT có chữ ký hợp lệ vẫn có thể là **ID token** dành cho Client khác.

Nếu hỗ trợ nhiều profile, cần **cấu hình issuer, key, token format và audience riêng**, cùng cơ chế định tuyến đáng tin cậy. Nếu việc phát hiện định dạng cần dựa trên chuỗi, đó chỉ là bước kỹ thuật không có thẩm quyền và **mọi nhánh vẫn phải xác minh đúng profile**, không fallback tùy ý khi một nhánh kiểm tra thất bại.

### 10.2. JWT header typ và OAuth JWT access-token profile

[**RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**](https://www.rfc-editor.org/rfc/rfc9068) định nghĩa profile cho JWT access token, gồm yêu cầu về kiểu token trong JWT header như **at+jwt**. RS sử dụng profile JWT cần xác minh header **typ**, chữ ký, issuer, audience và các claims theo profile, sau khi xác định nguồn tin cậy.

Tuy nhiên:

- **typ** của JWT **không phải** trường **token_type** của phản hồi token endpoint.
- **typ** không được xem là đáng tin trước khi xác minh JWT đầy đủ.
- Một ID token cũng có thể mang định dạng JWT và có chữ ký hợp lệ của cùng issuer, nhưng **không phải access token dành cho API**.
- Nếu RS được cấu hình chỉ nhận opaque token qua introspection, việc nhận và decode JWT tự động là **mở rộng bề mặt chấp nhận token** cần được phê duyệt riêng.

### 10.3. Tránh dùng sai ID token

ID token có mục đích giúp **OIDC Client** xác minh thông tin về quá trình xác thực người dùng. Một Resource API yêu cầu **OAuth access token**, không chấp nhận ID token chỉ vì:

- ID token có **sub** là user.
- ID token có **exp** chưa tới.
- ID token được ký bởi AS/OP cùng tổ chức.
- Client gửi nó trong **Authorization: Bearer**.

**Chữ ký đúng chỉ chứng minh token được ký bởi khóa phù hợp, không chứng minh token được phát hành cho đúng mục đích và audience.**

## 11. Thứ tự kiểm tra type và các điều kiện khác

Một pipeline thực tế nên xử lý **kiểu trình token**, **credential class** và **trạng thái** như các điều kiện riêng biệt.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    participant D as Data service

    C->>R: Authorization: Bearer <opaque access token>
    R->>R: Kiểm tra scheme và input limits
    R->>A: Introspect token, caller credentials của RS
    A->>A: Xác thực/phân quyền caller
    A->>A: Xác định token class, trạng thái và policy
    A-->>R: active, token_type, aud, scope, exp, metadata khác
    R->>R: Xác nhận access token đúng purpose và scheme/binding
    R->>R: Kiểm tra active, hạn, aud, scope
    alt Bất kỳ điều kiện nào không đạt
        R-->>C: 401 hoặc 403 theo trường hợp
    else Điều kiện token đều đạt
        R->>D: Kiểm tra user/service, ownership, tenant
        D-->>R: Quyết định domain authorization
        R-->>C: 2xx hoặc 403/404 theo policy
    end
~~~

Trong nhiều framework, thứ tự kiểm tra có thể được tối ưu; ví dụ tìm cache trước introspection hoặc kiểm tra scope sau khi tạo security context. Nhưng **không được bỏ qua bước kiểm tra nào là điều kiện tiên quyết của truy cập**.

### 11.1. Bảng quyết định

| Điều kiện | Câu hỏi cần trả lời | Nếu không đạt |
|---|---|---|
| **Presentation scheme** | Header Authorization dùng cơ chế API chấp nhận? | 401/challenge phù hợp |
| **Credential class** | Giá trị thực sự là OAuth access token? | Từ chối |
| **Format/profile** | Được phép opaque hay JWT theo AS/RS? | Từ chối |
| **Sender binding** | Có proof/chứng thư đúng nếu token ràng buộc? | Từ chối |
| **active** | AS xác nhận token hoạt động? | 401 invalid_token |
| **Expiration** | Token chưa hết hạn? | 401 invalid_token |
| **Issuer và audience** | Token do nguồn tin cậy cấp, dành cho API này? | Từ chối |
| **Scope** | Token có quyền OAuth cho operation? | 403 insufficient_scope khi phù hợp |
| **Domain authorization** | Chủ thể có quyền trên bản ghi/tenant? | 403 hoặc 404 theo policy |
| **AS unavailable** | Có bằng chứng đã xác minh, còn hiệu lực trong cache? | Fail closed; lỗi hạ tầng tạm thời |

Mục tiêu của kiểm tra token type là **đóng cửa với credential không dành cho Resource API**, chứ không thay thế các lớp xác minh còn lại.

## 12. Xử lý lỗi HTTP khi token type không phù hợp

Theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), Resource Server dùng Bearer authentication có thể phát ra challenge và lỗi chuẩn.

### 12.1. Không có token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Trường hợp không gửi credential, challenge thường không cần error code giải thích token sai.

### 12.2. Token sai hoặc không thể chấp nhận

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Có thể áp dụng khi opaque token không hợp lệ, đã hết hạn, bị thu hồi hoặc không được chấp nhận theo chính sách Resource API. **Không tiết lộ** rằng “token này thực ra là refresh token của user-42” vì thông báo ấy có thể làm lộ thông tin nhạy cảm.

### 12.3. Token đủ điều kiện xác thực nhưng thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

**403 insufficient_scope** dành cho trường hợp access token được chấp nhận như token dùng cho API nhưng thiếu quyền OAuth cụ thể. Không dùng 403 như một cách nói rằng refresh token được chấp nhận nhưng chưa có scope: **refresh token vốn sai loại credential**.

### 12.4. Lỗi introspection không phải token sai

Nếu AS trả **401** do **credential của RS dùng để gọi introspection** bị hỏng, hoặc AS timeout/5xx, RS **chưa có bằng chứng** access token của Client sai. Cần fail closed và có thể trả:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Không trả 401 invalid_token một cách máy móc cho mọi lỗi hạ tầng, vì Client có thể refresh token liên tục mà không khắc phục được sự cố introspection.

Với DPoP, response/challenge cần tuân thủ profile DPoP và các lỗi proof tương ứng; không được biến mọi loại token thành Bearer challenge nếu API yêu cầu DPoP.

## 13. Mã giả Resource Server xác minh token type

Đoạn mã minh họa dùng **opaque Bearer access token** và yêu cầu AS cung cấp bảo đảm về token class thông qua một metadata mở rộng **token_use**. Đây **không phải mã production**, và token_use **không phải field bắt buộc của RFC 7662**. Nếu AS không hỗ trợ field này, hệ thống phải có một hợp đồng xác minh access-token-class tin cậy tương đương.

~~~python
def validate_orders_request(request, now):
    # 1. Chỉ chấp nhận Bearer ở API này; DPoP dùng luồng khác.
    parsed = read_one_authorization_credential(request)
    if parsed is None:
        return reject(401, "missing_token")
    if parsed.scheme.lower() != "bearer":
        return reject(401, "unsupported_authentication_scheme")

    raw_token = parsed.token
    if not bearer_input_is_bounded_and_well_formed(raw_token):
        return reject(401, "invalid_token")

    # 2. Cache key phải phân biệt token đầy đủ và ngữ cảnh RS/AS.
    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "credential_class": "access_token",
        "presentation": "Bearer",
        "policy_version": "orders-v4",
    }
    key = protected_cache_key(raw_token, context)
    result = verified_cache.get_valid(key, now)
    cache_miss = result is None

    if cache_miss:
        try:
            # token_type_hint chỉ giúp AS tìm token, không phải kiểm tra class.
            result = trusted_as.introspect(
                token=raw_token,
                token_type_hint="access_token",
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (NetworkError, TimeoutError, IntrospectionCallerError):
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(result):
            return reject(503, "invalid_introspection_response")

    # 3. AS không xác nhận hoạt động: từ chối.
    if result.get("active") is not True:
        return reject(401, "invalid_token")

    # 4. Loại credential phải là access token do AS xác nhận.
    # token_use là extension của hợp đồng, KHÔNG phải trường RFC bắt buộc.
    if result.get("token_use") != "access_token":
        return reject(401, "invalid_token")

    # 5. Kiểu trình token phải khớp profile RS được phép.
    # Nếu AS cam kết always-Bearer, một hợp đồng khác có thể thay thế field.
    oauth_token_type = result.get("token_type")
    if not isinstance(oauth_token_type, str) or oauth_token_type.lower() != "bearer":
        return reject(401, "invalid_token")

    # 6. Opaque Bearer API không nhận sender-bound token yêu cầu proof
    # nếu middleware này không biết cách xác minh sender constraint.
    if requires_sender_proof(result) and not sender_proof_valid(request, result):
        return reject(401, "invalid_token")

    exp = result.get("exp")
    if type(exp) is not int or now >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audience(result.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(result.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Cache metadata chỉ sau khi type, class, exp, audience và scope hợp lệ.
    # Không cache bằng chứng sender proof như quyền lâu dài cho request khác.
    if cache_miss:
        verified_cache.put_if_safe(key, result, now)

    # 7. Chỉ khi đạt mọi kiểm tra token mới xét quyền trên đối tượng.
    return authorize_order_access(
        principal_from_verified_metadata(result),
        request.path_parameters["order_id"],
    )
~~~

### 13.1. Điểm cần chú ý trong mã giả

- **token_use** là một field tùy biến theo hợp đồng đã nêu. Nếu AS không cung cấp, không copy mã rồi bỏ qua bước kiểm tra loại credential.
- **token_type = Bearer** cũng có thể vắng mặt trong một phản hồi RFC 7662 hợp lệ; ví dụ dùng policy **bắt buộc có token_type** nên từ chối khi thiếu. Hợp đồng khác có thể có bảo đảm Bearer đáng tin cậy ngoài field.
- **requires_sender_proof** phải xác định từ thông tin ràng buộc và policy đã xác minh; không chỉ từ chuỗi Bearer.
- Nếu hệ thống cần nhận DPoP, phải có pipeline xác minh proof JWT và ràng buộc khóa thực sự, không chỉ thêm DPoP vào danh sách scheme.
- **exp** là tùy chọn theo RFC 7662, nhưng ví dụ minh họa policy RS yêu cầu exp bắt buộc.
- **put_if_safe** phải chỉ cache dữ liệu từ AS tin cậy trong ngữ cảnh đúng; các kiểm tra token class, type và sender constraint vẫn được thực hiện cho từng request. Tốt hơn có thể kiểm tra đầy đủ metadata trước khi cache tích cực.
- Không dùng kết quả cache của issuer/API/policy khác hoặc token mới được refresh để thay cho token đang nhận.

### 13.2. Mẫu xác minh dựa trên hợp đồng AS thay vì trường mở rộng

Nếu AS không trả **token_use**, một hợp đồng kiểm tra khác có thể quy định:

~~~text
AS đảm bảo với caller introspection "orders-api":
  active=true CHỈ KHI token:
    - là access token được phát hành hợp lệ;
    - được phép dùng ở audience orders-api;
    - chưa hết hạn và chưa bị thu hồi;
    - không vi phạm trạng thái grant/client.
  Refresh token, ID token và authorization code:
    - không bao giờ được coi active cho caller này.
~~~

Khi đó RS vẫn kiểm tra **active, audience, scope, exp** và các ràng buộc cần thiết. Cách làm này có thể đủ nếu cam kết thực sự được AS bảo đảm và kiểm thử. Không phải chỉ ghi tài liệu mà không cấu hình được AS.

## 14. Caching và kiểm tra loại token

Caching introspection làm tăng tốc độ xác minh nhưng có thể che giấu lỗi **type confusion** nếu key không phân biệt ngữ cảnh hoặc giá trị cache thiếu metadata quan trọng.

### 14.1. Cache key phải phân biệt issuer, audience và policy

Một mẫu khái niệm:

~~~text
cache_key = HMAC(server_secret, raw_token)
          + trusted_issuer
          + resource_server_id
          + accepted_credential_class
          + validation_profile
          + policy_version
~~~

Không đưa raw bearer token vào key dễ bị log hoặc metrics. Tránh chỉ dùng prefix hay chiều dài token làm cache key.

Nếu một cache phục vụ **orders-api** và **payments-api**, không được dùng kết quả **active=true** của orders-api để cấp quyền ở payments-api nếu các API có audience và policy khác nhau.

### 14.2. Không cache “đã xác minh type” mà bỏ điều kiện ràng buộc

Một cache entry xác nhận token là **access_token** không đồng nghĩa token còn active mãi. Cần giới hạn TTL dựa trên:

- **exp** (nếu có) và thời gian còn lại.
- **TTL tối đa theo chính sách RS**.
- **Ngân sách phát hiện thu hồi**.
- **Phiên bản policy hoặc cấu hình AS**.
- **Ngữ cảnh sender constraint**, nếu binding ảnh hưởng quyết định.

Ngay cả cache hit, phải kiểm tra exp, scope, audience, type và **bằng chứng sender constraint ở request hiện tại**. Một proof DPoP hợp lệ ở request trước **không** được cache như chứng cứ cho request mới.

### 14.3. Lỗi AS và fail closed

Nếu AS timeout, trả 5xx hoặc RS không xác thực được với introspection endpoint, **không cấp quyền chỉ vì token có độ dài đúng hoặc bắt đầu bằng tiền tố at_**.

Có thể dùng metadata cache **đã xác minh, còn thời hạn và đúng ngữ cảnh** khi policy cho phép. Nếu không có, fail closed và phản hồi lỗi tạm thời phù hợp. Không tự chuyển sang một loại token khác hoặc mở chế độ “Bearer-only không xác minh” để né lỗi AS.

### 14.4. Thu hồi và thay đổi loại/token profile

Nếu AS đổi chính sách chấp nhận token class, ngừng hỗ trợ một profile hoặc thu hồi token, các cache RS phải được làm mới trong ngân sách rủi ro đã xác định. Có thể dùng **policy_version** trong cache key hoặc invalidation chủ động. Đừng cho token sai profile tiếp tục được nhận vì entry cũ chưa hết TTL quá lâu.

## 15. Những lỗi triển khai phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| **Coi token_type_hint là bằng chứng** | Refresh token có thể bị xử lý như access token | Kiểm tra class bằng trạng thái/policy AS tin cậy |
| **Chỉ kiểm tra active=true** | Token sai audience, scope hoặc mục đích có thể được nhận | Kiểm tra toàn bộ chính sách |
| **Chỉ dựa Authorization: Bearer** | Bất kỳ chuỗi nào sau Bearer cũng được coi token đúng | Introspect và xác minh class, trạng thái |
| **Coi token_type=Bearer là access token class** | Nhầm presentation scheme với mục đích | Hợp đồng token class độc lập |
| **Coi opaque là tên loại token** | Nhận refresh token opaque thay access token | Tách type/purpose khỏi format |
| **Decode JWT không kiểm tra chữ ký** | Tin claims do attacker tạo | Xác minh đầy đủ JWT profile |
| **Chấp nhận ID token vì có sub/exp** | Lỗi cross-token substitution | Chỉ chấp nhận OAuth access token |
| **Cho DPoP token fallback sang Bearer** | Bỏ qua sender binding, tạo replay risk | Từ chối downgrade; xác minh proof |
| **Bỏ qua cnf khi token_type=Bearer** | mTLS-bound token bị dùng không có chứng thư | Kiểm tra sender constraint theo profile |
| **Cache token không phân biệt issuer/API** | Cross-resource token confusion | Cache key có ngữ cảnh |
| **Coi timeout introspection là invalid_token** | Client refresh vô hạn, tăng tải AS | Phân loại lỗi hạ tầng, fail closed |
| **Tin X-Token-Type của Client** | Spoofing, bỏ qua chính sách | Chỉ tin AS/config |
| **Heuristic dấu chấm để chọn JWT verifier** | Token bị đưa vào nhánh kiểm tra không mong muốn | Cấu hình issuer/profile và xác minh nghiêm |
| **Chỉ phân quyền ở Gateway, backend bypass được** | Service nội bộ nhận token sai mục đích | Bảo vệ ranh giới backend và identity context |

Những lỗi này có thể xảy ra dù token có entropy cao, thời hạn ngắn và AS triển khai introspection đúng. Phải kiểm tra **đúng mục đích** ở nơi tiêu thụ token.

## 16. Tình huống thực tế

### 16.1. Sự cố: refresh token gọi API được

**Bối cảnh:** Một AS quản lý cả access token và refresh token dưới dạng opaque reference. RS gửi introspection request với **token_type_hint=access_token**. AS dùng một bảng trạng thái chung và trả **active=true** cho mọi credential chưa bị thu hồi.

**Lỗ hổng:** orders-api không có bước xác minh credential class, nên nhận refresh token ở Authorization header như access token.

**Khắc phục:** AS phải cung cấp **ràng buộc đáng tin** rằng introspection active=true cho orders-api chỉ áp dụng với **access token hợp lệ**, hoặc trả token class metadata được RS kiểm tra. RS tiếp tục kiểm tra audience, scope, exp và domain authorization. Tạo integration test gửi refresh token vào orders-api và yêu cầu từ chối.

### 16.2. Sự cố: token DPoP bị chấp nhận dưới dạng Bearer

**Bối cảnh:** Client được AS cấp token_type DPoP. Một Gateway chỉ kiểm tra chuỗi token qua introspection rồi chuyển tiếp request, không yêu cầu proof.

**Lỗ hổng:** Kẻ lấy được access token có thể dùng nó mà không có khóa của Client, triệt tiêu lợi ích ràng buộc người gửi.

**Khắc phục:** Gateway/RS phải xác minh **DPoP authorization scheme, proof JWT, ath và key binding** theo RFC 9449; loại bỏ khả năng downgrade. Nếu backend phụ thuộc Gateway, identity và kết luận proof phải được truyền qua kênh đáng tin, chống giả header/bypass.

### 16.3. Sự cố: hệ thống chấp nhận JWT ID token thay access token

**Bối cảnh:** Resource API kiểm tra chữ ký JWT và exp bằng cùng bộ khóa AS/OP, không kiểm tra profile token hoặc audience API.

**Lỗ hổng:** Client có thể gửi ID token có sub/exp hợp lệ để truy cập API, mặc dù ID token được phát hành cho Client chứ không phải RS.

**Khắc phục:** Bắt buộc token được phát hành đúng **mục đích access**, đúng issuer/audience và profile, ví dụ RFC 9068 khi dùng JWT access token. Với API được thiết kế opaque, dùng introspection và không tự nhận JWT chỉ vì nó parse được.

## 17. Bảng kiểm thử token type

| Kịch bản | Mong đợi |
|---|---|
| Opaque access token đúng class, đúng Bearer, active=true | Tiếp tục kiểm tra exp, audience, scope, quyền |
| Refresh token opaque đưa vào Bearer header | Từ chối |
| ID token JWT đưa vào API yêu cầu opaque access token | Từ chối |
| Authorization code được gửi như access token | Từ chối |
| Token_type_hint=access_token nhưng token thực tế refresh_token | Không dựa hint để cấp quyền |
| Hint bị bỏ trống | AS vẫn có thể tra cứu; RS vẫn phải xác minh class |
| Introspection trả token_type=Bearer, thiếu bằng chứng access class | Không coi Bearer đủ chứng minh class |
| Introspection không có token_type | Áp chính sách/hợp đồng AS, không tự giả định loại |
| token_type không được API hỗ trợ | Từ chối, không downgrade |
| Client gửi Basic tới API Bearer | Từ chối/challenge scheme phù hợp |
| Client gửi Authorization: DPoP mà thiếu DPoP proof | Từ chối theo profile |
| DPoP proof chữ ký đúng nhưng ath sai | Từ chối |
| DPoP proof replay jti | Từ chối theo cơ chế chống replay |
| DPoP proof key khác cnf.jkt | Từ chối |
| mTLS-bound opaque token thiếu Client cert hợp lệ | Từ chối |
| mTLS-bound token_type=Bearer nhưng cnf không khớp | Từ chối |
| JWT access token đúng profile, chữ ký/audience/exp hợp lệ | Chỉ nhận nếu RS hỗ trợ đúng JWT profile |
| JWT ID token cùng issuer, có chữ ký hợp lệ | Không dùng thay access token |
| Token active nhưng sai audience | Từ chối |
| Token active đúng type/audience nhưng thiếu scope | 403 insufficient_scope khi phù hợp |
| Token đúng toàn bộ metadata nhưng user không có quyền bản ghi | Từ chối theo domain policy |
| Token đã hết hạn hoặc bị thu hồi | 401 invalid_token |
| AS trả HTTP 200 nhưng active=false | Từ chối |
| AS timeout hoặc caller auth lỗi và không có cache hợp lệ | Fail closed; lỗi hạ tầng phù hợp |
| Cache từ orders-api bị dùng tại payments-api | Không được dùng sai ngữ cảnh |
| Client tự gửi X-Token-Use: access_token | Không tin header tự khai |
| Token được refresh sang token mới | Token mới có key và metadata riêng, phải xác minh độc lập |

**Không nên chỉ unit test parser Authorization header.** Cần kiểm thử hợp đồng AS–RS, thử các credential sai class tại Resource API, cache, sender constraint, gateway và các trường hợp AS không sẵn sàng.

## 18. Checklist thiết kế kiểm tra token type

- [ ] Phân biệt **credential class**, **OAuth presentation type** và **token format**.
- [ ] Resource API chỉ nhận OAuth **access token** đúng mục đích; không dùng refresh/ID token/code thay thế.
- [ ] Không dùng **token_type_hint** để chứng minh loại token.
- [ ] Có hợp đồng AS–RS đảm bảo token class tin cậy, hoặc metadata mở rộng được xác minh.
- [ ] Nếu sử dụng extension **token_use**, tài liệu hóa schema, giá trị được chấp nhận và chính sách khi thiếu.
- [ ] Kiểm tra Authorization scheme theo cấu hình: Bearer, DPoP hoặc cơ chế khác được hỗ trợ.
- [ ] Không coi **token_type=Bearer** là bằng chứng về access token class hay không có sender binding.
- [ ] Khi dùng DPoP, xác minh proof JWT, htm/htu, ath, thời gian/jti và cnf.jkt khi phù hợp.
- [ ] Khi dùng mTLS-bound token, xác minh chứng thư Client và ràng buộc cnf.x5t#S256.
- [ ] Không hạ cấp sender-constrained token sang Bearer không ràng buộc.
- [ ] Nếu hỗ trợ JWT, xác minh đúng token profile, typ/chữ ký/issuer/audience/exp và chống token confusion.
- [ ] Khi API chỉ nhận opaque, không tự cho phép JWT chỉ vì chuỗi có ba phần.
- [ ] Kiểm tra **active, exp, audience, scope và quyền trên tài nguyên** sau xác minh class/type.
- [ ] Cache introspection được gắn issuer, audience, credential class và policy; TTL không vượt exp.
- [ ] Cache không thay thế proof của request mới và không che giấu thu hồi vô thời hạn.
- [ ] Phân biệt 401 invalid_token, 403 insufficient_scope và lỗi AS/credential introspection.
- [ ] Fail closed khi không có bằng chứng token hợp lệ, không dựa vào độ dài/prefix/header giả.
- [ ] Tạo test gửi refresh token, ID token, DPoP token sai proof, token sai audience vào API.

## 19. Câu hỏi ôn tập

1. **Access token** và **Bearer** có cùng nghĩa không? Vì sao?
2. **Opaque token** là một credential class hay một loại biểu diễn? Nó có thể là refresh token không?
3. **token_type_hint=access_token** có chứng minh token được hỏi là access token không?
4. Khi AS trả active=true cho refresh token, vì sao RS vẫn phải từ chối ở Resource API?
5. **token_type=Bearer** trong introspection response có bắt buộc theo RFC 7662 không?
6. Nếu token_type vắng mặt, RS nên dựa vào điều gì để quyết định nhận token?
7. Tại sao token_type=Bearer chưa đủ để nói rằng token không bị ràng buộc mTLS?
8. DPoP-bound opaque access token được trình khác Bearer ra sao? Proof JWT đóng vai trò gì?
9. Hai giá trị **DPoP access token** và **DPoP proof JWT** có thể hoán đổi cho nhau không?
10. Khi một JWT có chữ ký và exp hợp lệ, điều gì ngăn nó trở thành access token hợp lệ tại API?
11. Vì sao chỉ so đếm dấu chấm trong token để nhận dạng JWT có thể dẫn đến rủi ro?
12. Cache introspection cần phân biệt những ngữ cảnh nào để tránh token confusion?
13. Nếu AS timeout, RS có nên tự coi token dạng opaque là access token hợp lệ không?
14. Vì sao audience và scope vẫn cần kiểm tra sau khi biết đúng token class?
15. Kiểm thử nào giúp phát hiện Resource API đang nhận refresh token như access token?

**Ghi nhớ:** Kiểm tra token type **không** đơn thuần là so sánh trường **token_type** với **Bearer**. Resource Server cần xác nhận **đúng loại credential được cấp để gọi API**, **đúng cách trình token** và **đúng định dạng/profile được cho phép**. Với opaque token, thông tin loại token phải đến từ **Authorization Server hoặc hợp đồng introspection đáng tin cậy**; **token_type_hint chỉ là gợi ý**, không phải bằng chứng. Chỉ khi kết hợp kiểm tra class/type với **active, exp, audience, scope, sender constraint và quyền tài nguyên**, hệ thống mới tránh được token substitution và token confusion.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, refresh token, token_type trong phản hồi token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách trình Bearer token và lỗi xác thực/phân quyền tại Resource Server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token_type_hint, active và trường token_type tùy chọn.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): token ràng buộc chứng thư và metadata cnf.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): định dạng/kiểm tra JWT access token và typ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): token_type DPoP, proof JWT, sender constraint.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): phòng ngừa nhầm lẫn giữa các loại JWT.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo mật OAuth về token và Resource Server.
