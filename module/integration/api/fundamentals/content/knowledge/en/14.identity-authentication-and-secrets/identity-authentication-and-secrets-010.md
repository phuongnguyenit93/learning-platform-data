# Thời hạn, phạm vi, đối tượng nhận và kiểm tra tính hợp lệ của token

## 1. Chữ ký hợp lệ chưa đủ để được sử dụng API

Một nền tảng tích hợp có hai dịch vụ, **Orders API** và **Billing API**. Client gọi:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Việc request chứa **Authorization: Bearer** không có nghĩa token được phép sử dụng. Orders API phải biết token **do ai cấp**, **còn hiệu lực không**, **được cấp cho API nào**, **cho phép thao tác gì**, và **caller có quyền trên đơn ord_42 hay không**.

| Token | Chữ ký | Thời điểm | Audience | Scope | Kết luận ở Orders API |
| --- | --- | --- | --- | --- | --- |
| **A** | Hợp lệ | Còn hạn | orders-api | orders:read | Tiếp tục kiểm tra quyền trên tài nguyên |
| **B** | Hợp lệ | **Hết hạn** | orders-api | orders:read | Từ chối token |
| **C** | Hợp lệ | Còn hạn | **billing-api** | orders:read | Từ chối vì sai đối tượng nhận |
| **D** | Hợp lệ | Còn hạn | orders-api | **orders:create** | Không được đọc đơn vì thiếu scope |
| **E** | Hợp lệ | Còn hạn | orders-api | orders:read | Vẫn bị từ chối nếu ord_42 thuộc tenant không được phép |

Những kiểm tra này thuộc bài **“Thời hạn, phạm vi, đối tượng nhận và kiểm tra tính hợp lệ của token”** trong chương **Danh tính, xác thực và thông tin bí mật** của module **INTEGRATION_API_FUNDAMENTALS**. Module xem API như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response, HTTP và dữ liệu trao đổi đến lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng.

**Mục tiêu sau bài học:**

1. Phân biệt access token, ID token, refresh token và API key.
2. Hiểu các claim **iss**, **aud**, **sub**, **exp**, **nbf**, **iat**, **scope**, **client_id**.
3. Thiết kế validation cho JWT và opaque access token, bao gồm nguồn tin, chữ ký, thời hạn và mục đích sử dụng.
4. Phân biệt **scope**, **role**, **tenant**, **ownership** và quyền thực hiện thao tác cụ thể.
5. Xử lý **401/403**, expiration, revocation, key rotation, introspection và sự cố xác thực.
6. Kiểm thử token giả mạo, đúng chữ ký nhưng sai audience, quá hạn, quyền stale, token bị lộ và việc dùng token sai loại.

> **Quy tắc quan trọng:** Token hợp lệ về mặt mật mã không tự đồng nghĩa **hợp lệ cho API nhận**, và token được API chấp nhận không tự đồng nghĩa **được phép truy cập mọi tài nguyên**.

## 2. Access token, ID token, refresh token và API key khác nhau

| Loại | Công dụng | Đối tượng nhận thông thường | Nguy cơ dùng nhầm |
| --- | --- | --- | --- |
| **OAuth access token** | Client chứng minh quyền được cấp khi gọi resource server | API/resource được chỉ định | Dùng sai audience hoặc chuyển token giữa dịch vụ |
| **OpenID Connect ID token** | Thông tin về sự kiện xác thực dành cho client/Relying Party | Client ID của ứng dụng | API chấp nhận ID token như access token |
| **OAuth refresh token** | Client xin access token mới tại authorization server | Authorization server/token endpoint | Đưa refresh token sang resource server |
| **API key** | Credential theo quy tắc riêng của dịch vụ | Dịch vụ cấp/chấp nhận API key | Tưởng có sẵn claim JWT và semantics OAuth |
| **Session cookie** | Duy trì phiên trình duyệt với web application | Ứng dụng/phiên tương ứng | Dùng cookie như bearer token xuyên API |

Bài này tập trung vào **access token** dùng để gọi API.

### 2.1. Bearer token không nói lên định dạng token

~~~http
Authorization: Bearer <token>
~~~

**Bearer** mô tả cách sử dụng token trong HTTP: một bên có thể sử dụng token nếu sở hữu nó và server chấp nhận. Token có thể là **JWT**, chuỗi **opaque**, hoặc loại được hệ thống cấp phép định nghĩa. Không được kết luận token là JWT chỉ từ chữ Bearer.

Bearer token cần TLS và chính sách bảo vệ nơi lưu vì bị sao chép có thể dẫn tới lạm dụng trong khoảng thời gian token còn hiệu lực, trừ khi có cơ chế ràng buộc người gửi bổ sung.

### 2.2. JWT khác opaque access token

- **JWT access token** chứa claims trong payload. Resource server có thể xác minh chữ ký và claims cục bộ với cấu hình tin cậy.
- **Opaque access token** không có cấu trúc mà resource server được quyền tự diễn giải. Resource server có thể sử dụng **introspection** hoặc tra cứu trạng thái qua một cơ chế tin cậy.

JWT thường giúp giảm số lần gọi authorization server nhưng làm bài toán thu hồi quyền trước khi hết hạn phức tạp hơn. Opaque token cho phép kiểm tra active tập trung nhưng thêm phụ thuộc network, caching và latency.

**Không có lựa chọn luôn tốt hơn**: phải cân nhắc mức nhạy cảm, độ trễ, quy mô, điều kiện thu hồi và trust boundaries.

### 2.3. API không nên chấp nhận ID token

ID token thường có **aud** là client ID của ứng dụng và dùng cho ngữ cảnh xác thực OpenID Connect. Nếu Orders API chỉ kiểm tra chữ ký JWT và bỏ qua **token type/audience**, ID token có thể bị dùng sai như access token.

Resource server phải chấp nhận **đúng token profile dành cho mình**. Với JWT access token theo RFC 9068, trường **typ: at+jwt** giúp phân biệt với các loại JWT khác; hợp đồng của issuer/API phải nêu rõ profile thực tế.

### 2.4. Refresh token không gửi đến Orders API

Refresh token, nếu được cấp, dành cho luồng xin access token mới qua authorization server. Nó cần lưu trữ, rotation và revocation nghiêm ngặt. **Không forward refresh token qua Authorization: Bearer đến một endpoint nghiệp vụ.**

Với **client credentials**, client thường xin access token mới bằng cơ chế xác thực client, không được giả định luôn có refresh token.

## 3. Bốn chiều của token validation

Một quy trình xác minh hữu ích gồm các câu hỏi độc lập:

~~~mermaid
flowchart TD
    C["Caller gửi Bearer access token"] --> I{"Issuer/token type/crypto hợp lệ?"}
    I -->|Không| U["401 invalid_token"]
    I -->|Có| T{"exp/nbf và quy tắc thời gian hợp lệ?"}
    T -->|Không| U
    T -->|Có| A{"audience có đúng API này?"}
    A -->|Không| U
    A -->|Có| S{"Scope có đủ cho thao tác?"}
    S -->|Không| F["403 insufficient_scope"]
    S -->|Có| R{"Có quyền trên resource cụ thể?"}
    R -->|Không| D["403/404 theo chính sách"]
    R -->|Có| OK["Thực hiện thao tác theo hợp đồng"]
~~~

Sơ đồ mô tả **điều kiện cần kiểm tra**, không bắt buộc gateway và backend phải thực thi theo cùng một thứ tự kỹ thuật. Một gateway có thể trả 413/429 trước auth; quyền resource thường chỉ được kiểm tra trong service sau khi xác thực.

| Chiều | Mục đích | Thông tin kiểm tra |
| --- | --- | --- |
| **Nguồn và tính xác thực** | Token có đến từ bên được tin và chưa bị chỉnh sửa/thu hồi? | iss, typ, signature/JWKS hoặc introspection active |
| **Thời gian** | Token hiện đã được phép sử dụng và chưa hết hạn? | exp, nbf, iat, clock skew |
| **Đối tượng nhận** | Token có được phát cho resource server này? | aud, resource identifier |
| **Quyền** | Có đủ khả năng thao tác và quyền trên đối tượng? | scope, roles, user/client, tenant, ownership |

**Issuer**, **audience** và **scope** không thể thay thế lẫn nhau. Cùng issuer cấp token cho Orders và Billing không có nghĩa hai API đều phải chấp nhận một token.

## 4. Cấu trúc JWT và các claim thường gặp

JWT ký theo JWS Compact Serialization thường có dạng:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Ví dụ header đã decode:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "integration-key-2026-11"
}
~~~

Ví dụ payload đã decode:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "sub": "user_42",
  "aud": "orders-api",
  "exp": 1795770900,
  "nbf": 1795770000,
  "iat": 1795770000,
  "jti": "tok_7b9c",
  "client_id": "partner-portal",
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-a"
}
~~~

Đây là **giá trị mô phỏng**, không phải một token có thể sử dụng.

| Claim | Ý nghĩa | Điều phải ghi nhớ |
| --- | --- | --- |
| **iss** | Issuer: bên phát hành | Khớp issuer cấu hình tin cậy |
| **sub** | Chủ thể token mô tả | Có thể là user hoặc service principal tùy grant/profile |
| **aud** | Audience: resource nhận dự kiến | API phải kiểm tra audience của chính mình |
| **exp** | Expiration time | Sau hạn token không còn được chấp nhận theo policy |
| **nbf** | Not Before | Trước mốc này token chưa được dùng |
| **iat** | Issued At | Mốc phát hành, không phải hạn dùng |
| **jti** | JWT ID | Có thể dùng cho nhận diện/denylist, không tự bảo đảm chống replay |
| **client_id** | Ứng dụng OAuth client | Khác với danh tính user khi có cả hai |
| **scope** | Các phạm vi được cấp | Không thay thế quyền theo tài nguyên |
| **tenant_id** | Extension theo issuer | Chỉ tin theo token profile đã xác minh |

Một số claim ngoài RFC 7519 là **claim/profile đặc thù OAuth hoặc ứng dụng**, ví dụ scope, client_id và tenant_id. Không mặc định mọi issuer đều phát các field này dưới cùng tên/kiểu.

### 4.1. Decode không phải verify

Bất kỳ người giữ JWT không mã hóa đều có thể đọc header và payload bằng Base64URL decode. Kẻ tấn công cũng có thể tạo một JWT giả có **sub=admin**, **scope=orders:read** hoặc **aud=orders-api**.

**Không bao giờ cấp quyền từ claims chưa được xác minh.** Một hàm tên **decodeJwt** có thể chỉ parse dữ liệu, không kiểm tra chữ ký. Chỉ sử dụng claims sau khi token vượt validation đầy đủ.

### 4.2. JWT được ký thường không bảo mật nội dung

JWS có thể bảo vệ tính toàn vẹn/nguồn phát hành, **không mã hóa các claims**. Không đưa credential, dữ liệu thanh toán hoặc PII không cần thiết vào JWT chỉ vì nó “có chữ ký”.

Nếu cần giữ bí mật nội dung, cân nhắc token opaque, authenticated encryption/profile được hỗ trợ, hoặc tối thiểu hóa claims.

### 4.3. Kiểm tra kiểu claim

Ví dụ JSON dưới đây parse được nhưng sai profile:

~~~json
{
  "aud": 42,
  "exp": "tomorrow",
  "scope": {"orders": ["read"]}
}
~~~

**exp** phải theo quy tắc NumericDate của JWT, **aud** theo kiểu hợp lệ, **scope** theo profile đã công bố. Không tự ép kiểu bừa bãi hoặc xem một object scope không hợp lệ thành quyền tất cả.

## 5. Thời hạn: exp, nbf, iat và NumericDate

### 5.1. exp là mốc hết hạn

JWT dùng **NumericDate** biểu diễn thời gian từ Unix epoch theo **giây**, không phải mili-giây JavaScript Date. Ví dụ:

~~~json
{
  "iat": 1795770000,
  "nbf": 1795770000,
  "exp": 1795770900
}
~~~

Trong ví dụ, token có thời hạn danh nghĩa **900 giây (15 phút)** tính từ iat đến exp. Đây không phải TTL chung của OAuth.

~~~text
now < exp     -> Chưa hết hạn theo điều kiện cơ bản
now >= exp    -> Đã hết hạn
~~~

Có thể áp **leeway rất nhỏ theo policy** cho clock skew, không biến leeway thành cách kéo dài token vô thời hạn.

### 5.2. nbf là thời điểm bắt đầu được sử dụng

Nếu **nbf** nằm ở tương lai, token chưa hợp lệ dù signature đúng. Validation cơ bản yêu cầu thời điểm hiện tại không trước nbf, có thể xét leeway nhỏ.

### 5.3. iat là thời điểm cấp, không phải hạn dùng

**iat** không thay **exp**. Hệ thống có thể đặt thêm quy tắc như:

~~~text
exp phải hiện diện theo access token profile.
iat không được ở tương lai quá xa.
exp - iat không vượt tuổi thọ token tối đa theo policy.
~~~

Đây là **những ràng buộc bổ sung của profile/hệ thống**, không phải mọi JWT đều buộc có cùng tập claims.

### 5.4. Sai đơn vị thời gian tạo lỗi lớn

Trong JavaScript:

~~~javascript
const nowEpochSeconds = Math.floor(Date.now() / 1000);
// JWT NumericDate so với nowEpochSeconds, không so với Date.now() trực tiếp.
~~~

Nếu so **exp (giây)** với **Date.now() (mili-giây)**, token có thể bị coi là đã hết hạn ngay. Nếu cấp token với giá trị mili-giây nhưng consumer đọc như giây, token có thể trông như còn hiệu lực hàng thiên niên kỷ.

### 5.5. Clock skew và đồng bộ đồng hồ

Các node backend có đồng hồ lệch nhau có thể cho kết quả 401 khác nhau gần thời điểm exp/nbf. Cần:

- Đồng bộ thời gian hệ thống.
- Cấu hình skew leeway nhỏ theo threat model, ví dụ 30–60 giây nếu policy cho phép.
- Theo dõi sai lệch clock; sửa nguyên nhân thay vì liên tục tăng leeway.
- Đánh giá token dựa trên **đồng hồ tin cậy phía server**, không lấy thời gian caller khai báo.

### 5.6. Token hết hạn giữa một request dài

Không có một quy tắc HTTP/OAuth tổng quát buộc hủy một request đang xử lý ngay tại exp. Service cần chính sách:

- Kiểm tra token khi request được nhận.
- Với thao tác nhạy cảm kéo dài, có thể kiểm tra lại quyền/trạng thái ở mốc quan trọng.
- Khi GET kết quả của async job, kiểm tra danh tính và quyền **ở request đọc kết quả hiện tại**.
- Không đưa token của user vào hàng đợi rồi dùng lại hàng giờ sau khi hết hạn.

## 6. Chọn thời hạn token và chính sách quyền hết hạn

Token sống lâu giúp client ít xin token nhưng kéo dài thời gian bearer token bị đánh cắp còn có thể dùng được. Token quá ngắn làm tăng token refresh, clock skew và phụ thuộc authorization server.

| Chính sách | Lợi ích | Điểm cần cân nhắc |
| --- | --- | --- |
| Access token ngắn | Giảm cửa sổ token bị lộ | Refresh load và retry |
| Access token thời hạn vừa phải | Cân bằng hiệu năng/bảo mật | Cần revocation và quản lý quyền |
| Access token quá dài | Ít xin lại | Khó giảm nhanh quyền bị đánh cắp |

**Không có con số chung bắt buộc**. Chọn TTL theo nhạy cảm dữ liệu, loại client, khả năng token binding, revocation SLO và tải.

### 6.1. Expiration không đồng nghĩa revocation

JWT tự kiểm tra offline có thể tiếp tục được chấp nhận đến exp dù user bị khóa trước đó, nếu API không tra cứu danh sách thu hồi hoặc quyền hiện tại. TTL ngắn **giới hạn rủi ro**, không tự bảo đảm thu hồi ngay.

### 6.2. Session, access token và refresh token có vòng đời riêng

Không đồng nhất:

- **Session lifetime**: phiên của người dùng tại hệ thống đăng nhập.
- **Access token lifetime**: khoảng token được phép dùng để gọi API.
- **Refresh token lifetime**: chính sách đổi token, rotation, thu hồi.
- **Authorization state**: quyền hiện tại theo tenant/resource và phiên bản chính sách.

Logout, khóa account hoặc thay membership có thể cần nhiều cơ chế để tác động tới các lớp trên.

## 7. Issuer (iss): định nghĩa rõ nguồn tin

Token chứa:

~~~json
{
  "iss": "https://identity.example.test/realms/integration"
}
~~~

Resource server chỉ nên chấp nhận **issuer đã được cấu hình đáng tin cậy**, cùng profile và tập signing keys của issuer đó.

### 7.1. Không tự tin issuer vì token tự khai

Một thiết kế nguy hiểm:

~~~text
Decode JWT chưa verify
-> đọc iss tùy ý
-> tải JWKS từ URL do iss quyết định
-> kiểm tra chữ ký bằng key tải được
-> coi issuer là đáng tin
~~~

Kẻ tấn công có thể tự tạo issuer/JWKS và ký token cho mình. Việc cho token tự quyết định URL còn có thể gây **SSRF**.

**Đúng hơn:** Issuer identifiers và JWKS endpoints phải đến từ cấu hình/metadata discovery có điểm khởi đầu tin cậy. Claim iss chỉ được dùng để chọn trong một allowlist đã tin, không cấp quyền mở rộng trust.

### 7.2. Discovery cần kiểm tra issuer thực tế

OAuth Authorization Server Metadata hoặc OIDC discovery có thể giúp tìm JWKS URL. Nhưng resource server vẫn cần bảo vệ **mối liên hệ giữa issuer cấu hình và metadata nhận được**. Không chấp nhận metadata tự quảng cáo issuer khác khi không nằm trong chính sách.

### 7.3. Trust nhiều issuer cần tách chính sách

Một hệ thống đa đối tác có thể tin nhiều issuer, nhưng phải xác định:

- Issuer nào được cấp token cho resource nào.
- Audience và scope mapping của từng issuer.
- Token type/profile, signing algorithms và key sources.
- Cách phân biệt subject cùng tên giữa hai issuers.
- Không gộp cùng **sub=user_42** từ issuer A và B thành một chủ thể duy nhất nếu không có mapping tin cậy.

## 8. Chữ ký: thuật toán, key và kid

JWT header ví dụ:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-2026-11"
}
~~~

Header do token cung cấp, vì vậy **alg/kid không tự có thẩm quyền**.

### 8.1. Cấu hình thuật toán và key phù hợp

API cần allowlist thuật toán theo issuer/profile, kiểm tra key type và usage. Cần ngăn:

- Chấp nhận **alg: none** trong access-token profile bắt buộc chữ ký.
- Algorithm confusion giữa HMAC và RSA.
- Dùng public key như shared secret.
- Dùng key của issuer khác để xác minh.
- Bỏ qua signature check khi không tìm thấy key.

Dùng thư viện JWT/JWS có cơ chế verify thực, không tự viết thuật toán mật mã.

### 8.2. kid không được biến thành URL hay file path

**kid** giúp chọn một key trong **JWKS tin cậy**. Nó không phải đường dẫn tệp hoặc URL nên được mở theo đúng giá trị token.

JWKS minh họa:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-2026-11",
      "alg": "RS256",
      "n": "<base64url-rsa-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

**n** là placeholder, không phải RSA key hợp lệ. Các header **jku**, **jwk**, **x5u** do token cung cấp không được dùng để mở rộng trust hay tải URL tùy ý nếu không có profile và cơ chế bảo vệ rất cụ thể.

### 8.3. typ hạn chế dùng nhầm loại JWT

RFC 9068 định nghĩa profile JWT access token có **typ: at+jwt**. Một issuer có thể phát cả ID token, access token và các token chuyên dụng khác. Resource server phải kiểm tra profile dành cho API của mình, thay vì verify bất kỳ JWT cùng issuer/key nào.

### 8.4. Key rotation

Một quy trình an toàn có thể:

1. Công bố key mới trong JWKS tin cậy.
2. Bắt đầu phát hành token mới bằng key mới.
3. Trong thời gian overlap phù hợp, vẫn verify token cũ chưa hết hạn bằng key cũ.
4. Sau thời hạn token/rotation policy, ngừng chấp nhận key cũ.
5. Nếu key bị xâm phạm, áp quy trình thu hồi khẩn cấp và theo dõi tác động.

Với **unknown kid**, chỉ refresh JWKS từ nguồn tin cậy có kiểm soát rồi verify lại. **Không fail-open** bằng cách bỏ verify để tránh lỗi 401.

## 9. Audience (aud): token dành cho đúng người nhận

Token:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "aud": "billing-api",
  "scope": "orders:read"
}
~~~

Dù scope có chữ **orders:read**, Orders API vẫn phải từ chối vì **aud=billing-api**.

### 9.1. aud không bắt buộc trùng URL DNS

Một hệ thống dùng **aud=orders-api**, một hệ thống khác dùng URI resource. Cả hai có thể hợp lệ theo policy. API phải so sánh với **resource identifier đã công bố**, không tự suy luận “hostname có chữ orders nên token đúng”.

### 9.2. aud có thể là một hoặc nhiều đối tượng nhận

~~~json
{
  "aud": ["orders-api", "reporting-api"]
}
~~~

Nếu profile cho phép multiple audiences, resource server phải xác minh chính mình nằm trong tập phù hợp và các điều kiện bổ sung. Cấp token cho quá nhiều resource làm tăng bề mặt lạm dụng; nên ưu tiên audience hẹp theo **least privilege** khi phù hợp.

### 9.3. Resource indicators

OAuth **RFC 8707** cho phép client chỉ rõ resource dự kiến khi xin token nếu authorization server hỗ trợ:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Forders.example.test%2F&scope=orders%3Aread
~~~

Ví dụ rút gọn, **chưa thể hiện bước xác thực client cần thiết**. Khi thực hành phải dùng cơ chế client authentication thực tế và không đưa secret vào tài liệu/log.

**Audience phải được issuer cấp đúng**, không phải client tự thêm aud vào JWT payload rồi gửi.

## 10. Scope: quyền thao tác ở mức nào?

Token có thể mang:

~~~json
{
  "scope": "orders:read orders:create"
}
~~~

Trong mô hình OAuth phổ biến, **scope** là chuỗi các giá trị được phân tách bằng dấu cách; tên scope do hệ thống định nghĩa, không có danh mục scope chung cho mọi API.

| Scope ví dụ | Cho phép đề nghị thao tác | Không tự bảo đảm |
| --- | --- | --- |
| orders:read | Đọc đơn hàng | Được xem mọi đơn thuộc mọi tenant |
| orders:create | Tạo đơn | Được tạo cho customerId bất kỳ |
| orders:update | Cập nhật đơn | Được sửa mọi field/trạng thái |
| inventory:reserve | Giữ tồn kho | Được giữ vượt mức có thể bán |
| reports:export | Xuất báo cáo | Được truy cập dữ liệu tenant khác |

### 10.1. Scope khác role và ownership

Scope mô tả năng lực đã cấp, role có thể mô tả nhóm quyền nghiệp vụ, còn **authorization trên resource** xem caller có quyền với object cụ thể không.

Một token có **orders:read** không tự mở quyền tới **ord_private_b**. Một user có role “sales” cũng không tự được phép truy cập mọi tenant nếu hợp đồng phân quyền theo tenant.

### 10.2. Least privilege

Một ứng dụng chỉ cần đồng bộ đơn hàng nên được cấp **orders:read**, không cần quyền hoàn tiền hay xóa tài khoản. Scope rộng làm tăng tác động khi token bị đánh cắp.

### 10.3. Tên claim scope phụ thuộc token profile

Một số issuer dùng **scope** chuỗi, số khác dùng **scp** array hoặc **roles/permissions** theo profile. Không tự coi tất cả claim có tên giống quyền là nguồn đáng tin nếu profile chưa công bố chúng.

### 10.4. Trong client credentials, sub không nhất thiết là user

Token của ứng dụng server-to-server có thể đại diện **service principal**. Đừng dùng sub rồi giả định đó luôn là user cuối. Cần xác định grant type, subject mapping và scope/tenant policy theo issuer đáng tin cậy.

## 11. Quyền trên tài nguyên: chặn truy cập chéo tenant

Một access token hợp lệ:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "aud": "orders-api",
  "sub": "user_42",
  "scope": "orders:read",
  "tenant_id": "tenant-a"
}
~~~

Client gọi:

~~~http
GET /v1/orders/ord_private_b HTTP/1.1
Host: orders.example.test
Authorization: Bearer <token-for-tenant-a>
~~~

Nếu ord_private_b thuộc tenant B, API phải từ chối. Không dùng parameter do client tự gửi như **tenantId=tenant-b** để thay thế tenant được xác thực.

### 11.1. Kiểm tra quyền cùng truy vấn nguồn dữ liệu

~~~text
auth = validateAccessToken(request.Authorization)
requireScope(auth, "orders:read")

order = repository.findVisibleOrder(
    id = request.path.orderId,
    tenantScope = auth.allowedTenantScope,
    actor = auth.subject
)

if order is not visible:
    return 403 hoặc 404 theo chính sách

return order
~~~

Một API có thể dùng 404 để **che sự tồn tại tài nguyên** không được phép biết; việc phân loại public phải thống nhất và không tiết lộ owner/tenant khác.

### 11.2. Token scope không đóng băng quyền hiện tại

Membership tenant, tài khoản user và quyền có thể thay đổi sau lúc token được cấp. Nếu cần thu hồi nhanh, phải kết hợp token lifetime ngắn với kiểm tra quyền hiện tại, introspection, denylist hoặc permission version theo chính sách.

Không dựa hoàn toàn vào claims cũ khi nghiệp vụ yêu cầu xác nhận entitlement mới ở mỗi lần đọc.

## 12. Quy trình kiểm tra token tại resource server

~~~text
1. Nhận đúng một access token qua cơ chế được hỗ trợ.
   Kiểm tra header syntax, token size, không chấp nhận nhập nhằng.

2. Chọn token profile và issuer trong allowlist cấu hình.
   Không tải JWKS từ URL do token chưa xác minh tự chỉ định.

3. Xác minh chữ ký/key/algorithm (JWT) hoặc active (opaque).
   Không coi decode hoặc introspection HTTP 200 là xác minh đủ.

4. Kiểm tra claim bắt buộc và kiểu dữ liệu.
   iss, aud, exp, nbf, iat, client_id, typ... theo profile.
   So sánh thời gian bằng server clock và leeway nhỏ.

5. Kiểm tra audience của resource server này.
   Reject token dành cho resource khác.

6. Kiểm tra scope cho thao tác.
   GET orders cần orders:read; POST orders cần orders:create.

7. Kiểm tra resource authorization.
   Tenant, ownership, role, state và các business constraints.

8. Thực hiện request hoặc trả lỗi theo hợp đồng.
   Không log token raw hoặc claims nhạy cảm.
~~~

**Các bước không bắt buộc là các process riêng**. Tùy gateway/framework, một số điều kiện được kiểm tra ở lớp khác; kết quả cuối vẫn phải được bảo vệ trước khi truy cập resource.

### 12.1. Không chấp nhận token thiếu claim bắt buộc

Nếu access-token profile yêu cầu **exp, iss, aud, client_id**, không tự điền giá trị mặc định cho claim bị thiếu. Việc “cho qua” như vậy là mở rộng quyền do resource server tự suy đoán.

### 12.2. Token validity và authorization result là hai đầu ra khác nhau

Một middleware có thể trả **AuthContext** sau validation, nhưng application service phải tiếp tục quyết định **AuthContext có quyền đọc ord_42**. Không truyền raw claims chưa xác minh xuống business layer.

## 13. Pseudocode bảo đảm kiểm tra nhiều điều kiện

~~~typescript
type AuthContext = {
  subject: string;
  clientId: string;
  scopes: Set<string>;
  tenantScope?: string;
};

async function authenticateOrdersRequest(request: HttpRequest): Promise<AuthContext> {
  const token = parseSingleBearerHeader(request.headers);

  const trustedIssuer = resolveFromConfiguredIssuerAllowlist(token);
  // Không tải key từ URL do token tự khai.

  const claims = await verifyAccessToken(token, {
    issuer: trustedIssuer.id,
    trustedJwks: trustedIssuer.jwks,
    allowedAlgorithms: ["RS256"],
    requiredType: "at+jwt",
    audience: "orders-api",
    requiredClaims: ["iss", "sub", "aud", "exp", "iat", "client_id"],
    clockSkewSeconds: 30
  });

  return {
    subject: claims.sub,
    clientId: claims.client_id,
    scopes: parseAllowedScopeFormat(claims.scope),
    tenantScope: extractTrustedTenantScope(claims)
  };
}

async function readOrder(request: HttpRequest) {
  const actor = await authenticateOrdersRequest(request);

  if (!actor.scopes.has("orders:read")) {
    throw new InsufficientScopeError();
  }

  const order = await ordersRepository.findVisible({
    id: request.path.orderId,
    tenantScope: actor.tenantScope,
    actor: actor.subject
  });

  if (!order) {
    throw new NotVisibleError();
  }

  return order;
}
~~~

Đây là **pseudocode**, các hàm verify/resolve/parse chỉ là tên giả mô tả trách nhiệm, **không phải thư viện thực có thể copy chạy**. Triển khai thật phải dùng thư viện xác minh JWT/OAuth đã được kiểm chứng và cấu hình đúng issuer, audience, algorithm, profile, clock skew và cách mapping quyền.

### 13.1. “Decode” và “verify” phải được phân biệt trong code review

Một số SDK có hàm decode claims mà **không verify**. Đừng lấy kết quả decode xây AuthContext đáng tin cậy. Test phải đưa token đã bị sửa chữ ký để bảo đảm server từ chối.

### 13.2. Cho nhiều issuer không đồng nghĩa tin mọi issuer

Hàm chọn issuer có thể đọc iss chưa tin **chỉ để tra trong allowlist cấu hình sẵn**. Nếu không khớp, từ chối; không tự khám phá endpoint mới chỉ vì token yêu cầu.

## 14. Opaque access token và token introspection

Với **opaque access token**, resource server không thể tự giải thích chuỗi token thành claims được tin cậy. Khi hệ thống hỗ trợ **RFC 7662 Token Introspection**, API có thể yêu cầu authorization server kiểm tra trạng thái token.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API
    participant A as Authorization Server
    C->>R: GET /orders + Bearer opaque token
    R->>A: Introspect token qua kênh được xác thực
    A-->>R: active + metadata được phép
    R->>R: Kiểm tra audience, scope và quyền
    R-->>C: Resource hoặc lỗi HTTP
~~~

Ví dụ introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "partner-portal",
  "sub": "user_42",
  "aud": "orders-api",
  "iss": "https://identity.example.test/realms/integration",
  "exp": 1795770900
}
~~~

Token không còn active có thể trả:

~~~json
{
  "active": false
}
~~~

### 14.1. HTTP 200 của introspection không có nghĩa token hợp lệ

Authorization server có thể trả **HTTP 200** với JSON **active: false**. 200 chỉ cho biết **request introspection đã được xử lý**, không phải bearer token được chấp nhận.

Ngay cả với **active: true**, Orders API vẫn cần kiểm tra **audience, scope và quyền resource**, theo thông tin được trả và hợp đồng introspection. Nếu thiếu metadata cần thiết cho quyết định bảo mật, không được tự cho qua.

### 14.2. Resource server phải xác thực tới introspection endpoint

Introspection endpoint cung cấp thông tin về token; nếu mở công khai, nó có thể bị dùng để dò token và danh tính. Client/resource server gọi introspection phải dùng cơ chế bảo vệ/ủy quyền đã thỏa thuận, TLS và chính sách chỉ tiết lộ dữ liệu cần thiết.

Không chuyển nội dung response introspection thô về client ngoài như một error body, nhất là khi chứa chủ thể hoặc scope nhạy cảm.

### 14.3. Introspection caching có đánh đổi

Mỗi lần gọi introspection qua mạng làm tăng latency và tải authorization server. Cache kết quả có thể hữu ích, nhưng kéo dài thời gian token đã thu hồi vẫn được xem là active.

Một cache an toàn cần:

- TTL không vượt **exp** và chính sách thu hồi.
- Phân biệt resource/client context nếu cùng token có metadata được tiết lộ khác nhau.
- Không dùng kết quả cache của tenant hoặc ngữ cảnh quyền khác.
- Có chiến lược khi server introspection timeout.
- Không lưu raw token ở nơi có thể bị đọc trái quyền.
- Giám sát tỷ lệ hit, trạng thái stale và độ trễ.

**Không cache active=true vô thời hạn** và không **fail-open** khi authorization server không phản hồi.

## 15. Thu hồi token trước khi hết hạn

Token có thể cần bị vô hiệu trước exp khi:

- User đăng xuất hoặc tài khoản bị khóa.
- Client secret bị lộ.
- Service account bị thu hồi.
- User mất quyền trên tenant.
- Phát hiện refresh token reuse.
- Issuer signing key bị xâm phạm.

### 15.1. JWT offline không mặc nhiên thu hồi ngay

Một API chỉ xác minh chữ ký và exp cục bộ có thể tiếp tục chấp nhận JWT cũ đến khi hết hạn. Để giảm cửa sổ thu hồi:

- Dùng access token lifetime đủ ngắn.
- Dùng denylist theo **jti** hoặc định danh token khi cần.
- Kiểm tra permission/account state hiện tại cho thao tác nhạy cảm.
- Dùng introspection hoặc cơ chế token status theo chính sách.
- Sử dụng permission version/tenant membership version khi phù hợp.
- Thu hồi signing key trong sự cố nghiêm trọng, đồng thời đánh giá tác động lên nhiều token.

Mỗi cách có chi phí availability, consistency và vận hành. Không có một thuộc tính JWT nào tự cung cấp revocation tức thời ở tất cả resource servers.

### 15.2. Revocation endpoint khác việc mọi resource server biết token đã thu hồi

OAuth Token Revocation (RFC 7009) cung cấp một cơ chế để client yêu cầu authorization server thu hồi token theo điều kiện hỗ trợ. Nhưng resource server verify JWT offline còn cần kênh **nhận biết trạng thái thu hồi** hoặc dựa vào TTL ngắn. Không được hứa “logout xong token lập tức vô hiệu ở mọi API” nếu cơ chế hiện tại chưa làm được.

### 15.3. Đặt yêu cầu về độ trễ thu hồi

Với hệ thống nhạy cảm, cần định nghĩa thời gian tối đa từ khi **tài khoản bị khóa** đến khi API từ chối một access token đã cấp trước đó. Nếu introspection cache sống 5 phút mà không có invalidation, không thể đồng thời cam kết thu hồi tức thời trong vài giây.

**Expiry**, **revocation** và **authorization state** là ba nguồn thông tin riêng, dù cùng ảnh hưởng quyết định cuối.

## 16. Refresh token, rotation và xin lại access token

Một client không nên sửa **exp** trong token đã cấp hoặc tự phát token mới. Nó phải liên hệ authorization server theo grant/cơ chế được cho phép.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant O as Orders API
    C->>A: Xin access token bằng grant phù hợp
    A-->>C: Access token + expires_in (có thể refresh token)
    C->>O: Bearer access token
    O-->>C: Response theo API
    Note over C: Token gần hết hạn
    C->>A: Xin token mới bằng cơ chế được hỗ trợ
    A-->>C: Access token mới
    C->>O: Bearer token mới
    O-->>C: Response theo API
~~~

### 16.1. expires_in và đồng hồ client

Token endpoint có thể trả **expires_in** là số giây cho biết tuổi thọ token. Client có thể dùng để chủ động lấy token mới trước hạn, với một khoảng đệm hợp lý. Nhưng **resource server mới là bên xác minh token theo chính sách**, không tin đồng hồ hoặc tính toán expiry từ client.

### 16.2. Refresh token rotation

Trong một số profile, authorization server cấp refresh token mới ở mỗi lần refresh và vô hiệu token cũ. Client phải cập nhật token mới đủ **nguyên tử** để nhiều worker không cùng dùng refresh token đã được rotate, gây reuse detection.

Nếu một refresh request bị timeout, client cần thực hiện theo chính sách provider, không tự gửi lại token cũ vô hạn.

### 16.3. Lưu trữ token

- Không commit access token, refresh token hoặc client secret vào source control.
- Dùng secret manager/kho credential phù hợp cho server-to-server.
- Với browser/mobile, áp kiến trúc OAuth/OIDC và cơ chế lưu đúng nền tảng.
- Không ghi token vào ticket, screenshot, request logs và trace.
- Không dùng refresh token như một credential dài hạn được chia sẻ tùy tiện cho nhiều service.

## 17. 401 và 403: validation khác authorization

### 17.1. Thiếu token: 401 với challenge

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

**WWW-Authenticate** là cơ chế challenge của HTTP. 401 cần challenge phù hợp; nó không phải nơi công bố secret hoặc toàn bộ cấu hình issuer.

### 17.2. Token không được chấp nhận: 401 invalid_token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Access token không được chấp nhận",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_auth_42"
}
~~~

Token có thể sai do **signature, issuer, audience, type, exp, nbf hoặc revoked**. Không nhất thiết tiết lộ nguyên nhân sâu trong public response: ví dụ nói rõ **aud là payroll-api** có thể lộ cấu hình.

### 17.3. Token hợp lệ nhưng thiếu scope: 403

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Không đủ phạm vi quyền",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
~~~

Theo RFC 6750 Bearer Token Usage, **insufficient_scope** phù hợp với **403**. Chỉ công bố chi tiết **scope="orders:read"** nếu đó là thông tin được phép tiết lộ; API có thể trả thông báo chung theo threat model.

### 17.4. 403 và 404 với tài nguyên không có quyền

Caller có thể đã được xác thực, có **orders:read**, nhưng không được xem một đơn của tenant khác. Dịch vụ có thể dùng **403** hoặc **404** để che sự tồn tại tài nguyên theo chính sách, đồng thời không tiết lộ owner, tenant, số lượng hoặc trạng thái của đơn.

### 17.5. Client nên xử lý thế nào?

| Status/nhóm lỗi | Hành động phù hợp |
| --- | --- |
| 401 thiếu token | Xin access token bằng luồng được phép |
| 401 hết hạn | Xin token mới/refresh theo policy, retry có giới hạn |
| 401 sai audience/issuer/type | Sửa cấu hình cấp token, không refresh cùng sai đích vô hạn |
| 403 insufficient_scope | Xin grant/scope phù hợp; không retry mù quáng |
| 403/404 do quyền tài nguyên | Không dò ID khác để né phân quyền |
| 429 | Backoff và tôn trọng Retry-After khi có |
| 503 từ dịch vụ xác thực | Không coi token là valid chỉ vì dependency bị lỗi |

**Không phải mọi 401 đều tự sửa được bằng refresh.** Nếu client luôn xin token billing-api, việc xin 100 token mới không làm Orders API chấp nhận nó.

### 17.6. Retry request ghi sau 401 và Idempotency-Key

Khi một POST tạo đơn nhận **401** vì access token đã hết hạn, client có thể xin **access token mới** rồi gửi lại request sau khi khắc phục lỗi xác thực, theo retry policy. Nhưng nếu đó là **cùng một ý định nghiệp vụ**, client nên giữ nguyên **Idempotency-Key** và business key theo hợp đồng, không tự sinh key mới chỉ vì Authorization thay đổi.

**Access token** chứng minh ngữ cảnh xác thực/quyền của caller; **Idempotency-Key** liên kết các lần thử với cùng một intent để chống tạo trùng. Chúng có mục đích và vòng đời khác nhau. Nếu một response bị mất hoặc bị thay thế qua nhiều tầng proxy, caller không nên tự khẳng định việc ghi chưa xảy ra chỉ từ một lỗi quan sát không đầy đủ; phải đối soát theo operationId/business key khi cần.

## 18. Bảo vệ token khi truyền và lưu

### 18.1. Gửi qua Authorization header với TLS

~~~http
GET /v1/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Đây là cách phổ biến. Dùng HTTPS và kiểm tra chứng chỉ server; không gửi bearer token qua HTTP thuần.

### 18.2. Tránh access token trong URL query

Không khuyến nghị:

~~~http
GET /v1/orders?access_token=<secret> HTTP/1.1
Host: orders.example.test
~~~

URL/query có thể bị lưu trong history, reverse proxy, browser, logs, analytics, monitoring, screenshot hoặc referrer. RFC 6750 nêu các rủi ro khi truyền bearer token trong URI query; ưu tiên Authorization header.

### 18.3. Authorization không được forward trái audience

HTTP client hoặc gateway có thể tự đi theo redirect. Nếu target đổi sang một host/resource không được phép, **không tự chuyển tiếp Authorization**. Token ban đầu được cấp cho Orders không tự hợp lệ cho Inventory, Billing hay host bên thứ ba.

### 18.4. Log an toàn

- Redact header Authorization ở mọi dạng chữ hoa/chữ thường.
- Không đưa token vào Error Detail, WWW-Authenticate hoặc Problem Details.
- Không ghi decoded JWT payload hay raw opaque token vào metrics labels.
- Dùng requestId/traceId và phân loại lỗi như **wrong_audience**, **expired** trong telemetry có phân quyền.
- Kiểm tra cả gateway, tracing middleware, proxy và job logs; tránh chỉ redact ở controller.

## 19. Bearer và sender-constrained access token

Bearer token bị sao chép có thể bị sử dụng trong khoảng thời gian còn hiệu lực. Một số hệ thống có thể cần thêm ràng buộc người gửi:

| Cơ chế | Kiểm tra bổ sung | Giới hạn |
| --- | --- | --- |
| **Bearer JWT** | Signature/claims | Không tự ràng buộc thiết bị/người giữ token |
| **Bearer opaque** | Active/metadata qua introspection | Tương tự bearer nếu token bị lộ |
| **mTLS-bound access token** | Chứng chỉ TLS client khớp binding của token | Vẫn cần aud/scope/quyền |
| **DPoP-bound token** | Proof ký đúng key, method, target URL, thời gian, anti-replay và binding | Vẫn cần bảo vệ private key và authorization |

### 19.1. DPoP không chỉ là “gửi thêm một JWT”

Một DPoP proof theo RFC 9449 có ràng buộc với HTTP method, URI đích, thời điểm, định danh chống replay và key binding/token binding. Nếu API chỉ kiểm tra chữ ký proof mà không kiểm tra **method/URI/replay/binding**, bảo vệ không đầy đủ.

### 19.2. Token binding không thay scope và quyền

Client có private key hợp lệ vẫn không được tự đọc đơn tenant khác, và token đúng mTLS certificate vẫn phải có **audience đúng**.

## 20. Gọi downstream: không forward token của API A sang API B tùy tiện

Giả sử Orders API gọi Inventory API:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant I as Inventory API
    C->>O: Bearer token aud=orders-api
    O->>O: Verify token và quyền Orders
    O->>AS: Xin credential/token phù hợp Inventory
    AS-->>O: Token aud=inventory-api
    O->>I: Bearer token aud=inventory-api
    I->>I: Verify issuer, aud, scope, quyền
    I-->>O: Kết quả reservation
    O-->>C: Kết quả hợp đồng Orders
~~~

Orders API có thể dùng **client credentials**, **OAuth Token Exchange (RFC 8693)** hoặc cơ chế delegated/on-behalf-of phù hợp, tùy kiến trúc. Không mặc định token downstream có cùng **sub** hay có quyền không giới hạn.

### 20.1. Confused deputy

Nếu Inventory API chấp nhận token có **aud=orders-api** chỉ vì cùng issuer, Orders API có thể vô tình trở thành cầu nối mở rộng quyền của token. **Audience checking ở mỗi resource server** giúp hạn chế việc sử dụng token sai đích.

### 20.2. Tránh header giả mạo danh tính

Không lấy header do external caller tự gửi như **X-User-Id: admin** làm danh tính đã xác thực của downstream. Nếu truyền user context qua hạ tầng nội bộ, cần xác thực trust boundary và chặn injection/spoofing.

## 21. Async job khi token ban đầu đã hết hạn

Một API có thể nhận công việc lâu hơn lifetime access token:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/order-exports/job_42"
}
~~~

Nếu job chạy 30 phút nhưng token ban đầu sống 15 phút, worker không nên lưu token người dùng thô vào queue và dùng lại như token còn hạn.

### 21.1. Tách quyền khởi tạo, thực thi và truy cập kết quả

Một thiết kế có thể:

1. Xác minh token và scope **reports:export** khi tiếp nhận.
2. Lưu actor, tenant, intent và policy version trong bản ghi job được bảo vệ.
3. Worker chạy bằng service identity phù hợp; áp các quy tắc quyền tại các bước nghiệp vụ cần thiết.
4. Theo dõi kết quả job độc lập với việc token của caller ban đầu hết hạn.
5. Khi user GET job hoặc tải tệp, **kiểm tra access token hiện tại và quyền truy cập kết quả**.

### 21.2. Thu hồi quyền trong khi job chạy

Cần công bố chính sách: hủy job ngay, cho hoàn tất theo ủy quyền lúc khởi tạo, nhưng chặn tải kết quả, hoặc thực hiện kiểm tra quyền bổ sung trước khi xuất. Không có quy tắc duy nhất cho mọi sản phẩm; exp đơn thuần không quyết định lifecycle của job.

## 22. JWKS cache, introspection cache và độ tin cậy

### 22.1. Ba cache khác nhau

| Cache | Lưu gì? | Rủi ro stale |
| --- | --- | --- |
| **JWKS cache** | Public signing keys của issuer tin cậy | Không thấy key mới/không biết key cũ bị thu hồi |
| **Introspection cache** | Active và metadata token | Tiếp tục tin token đã bị revoke |
| **Authorization cache** | Role, tenant membership hoặc entitlement | Tiếp tục cho truy cập sau khi đổi quyền |

**JWKS cache hợp lệ không chứng minh user chưa bị khóa**. Public key chỉ hỗ trợ xác minh chữ ký, không mang trạng thái tài khoản.

### 22.2. Khi JWKS unavailable

Nếu có key tin cậy còn trong thời hạn cache, API có thể verify token theo policy. Nếu **unknown kid** và không thể tải từ issuer đáng tin cậy, **không được tắt signature verification**. Có thể từ chối hoặc trả lỗi phụ thuộc thích hợp tùy tình huống, nhưng không cho qua token chưa xác minh.

### 22.3. Khi introspection unavailable

Không fail-open. API có thể dựa vào cache còn hiệu lực theo chính sách rủi ro, hoặc trả lỗi tạm thời. Phân biệt **token đã xác định invalid** với **không thể xác minh do phụ thuộc lỗi** để client có hành động đúng.

### 22.4. Quan sát và hạn chế dữ liệu log

Các metric ví dụ:

~~~text
token_validation_total{reason="expired"}
token_validation_total{reason="wrong_audience"}
token_validation_total{reason="invalid_signature"}
token_validation_total{reason="insufficient_scope"}
jwks_refresh_total{result="failure"}
introspection_latency_seconds
authorization_denied_total{policy="tenant"}
~~~

Không đưa token raw, sub, email, jti hoặc user ID vào metric label có cardinality cao. Các ID phù hợp hơn với logs/traces có phân quyền, retention và redaction.

## 23. Error contract cho xác thực: đủ để sửa, không lộ bí mật

| Tình huống | Status thường dùng | Public code ví dụ | Hành động client |
| --- | --- | --- | --- |
| Thiếu credential | 401 | AUTHENTICATION_REQUIRED | Xin token |
| Signature/type/issuer/audience sai | 401 | INVALID_ACCESS_TOKEN | Sửa cấu hình/cơ chế cấp token |
| Token hết hạn/chưa hiệu lực | 401 | INVALID_ACCESS_TOKEN | Xin token đúng hạn/kiểm tra clock |
| Token revoked/active=false | 401 | INVALID_ACCESS_TOKEN | Xác thực/cấp lại theo chính sách |
| Thiếu scope | 403 | INSUFFICIENT_SCOPE | Xin quyền phù hợp |
| Không có quyền với resource | 403/404 | ACCESS_DENIED hoặc RESOURCE_NOT_FOUND | Không truy cập trái quyền |
| Không thể introspect do outage | 503 hoặc mã phù hợp | AUTH_SERVICE_UNAVAILABLE | Retry có kiểm soát |
| Rate limit | 429 | RATE_LIMIT_EXCEEDED | Backoff, theo Retry-After |
| Lỗi nội bộ bất ngờ | 500 | INTERNAL_ERROR | Cung cấp requestId cho hỗ trợ |

### 23.1. Problem Details an toàn

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_auth_42

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Access token không được chấp nhận",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_auth_42"
}
~~~

**code** và **requestId** là extension theo hợp đồng API, không phải fields bắt buộc của RFC 9457. Không echo Authorization, JWT payload, signing key, scopes nhạy cảm hoặc thông tin tenant khác trong detail.

### 23.2. 401 và thiếu scope khác nhau về semantics

Khi token đã hợp lệ nhưng thiếu quyền, **403 insufficient_scope** thường giúp client hiểu nên xin quyền khác. Khi token chưa được chấp nhận, **401 invalid_token** phù hợp hơn. Không dùng 500 cho một token bị sửa chữ ký hoặc hết hạn; đó là lỗi credential đầu vào.

### 23.3. Không tiết lộ chi tiết kiểm tra bảo mật quá mức

Một lỗi public chung **INVALID_ACCESS_TOKEN** có thể là đủ, trong khi log nội bộ phân loại **expired**, **wrong_audience**, **invalid_signature** để vận hành. Việc nói token “cấp cho service X, user Y, tenant Z” có thể tạo kênh rò rỉ cấu hình và dữ liệu.

## 24. OpenAPI 3.1 cho OAuth scopes và security requirements

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://orders.example.test
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      description: >
        Orders API chỉ chấp nhận access token từ issuer được tin cậy,
        dành cho audience orders-api, còn hiệu lực và có scope phù hợp.
        Quyền theo tenant và resource được kiểm tra riêng.
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth2/token
          scopes:
            orders:read: Đọc đơn được phép.
            orders:create: Tạo đơn theo chính sách.
            orders:update: Cập nhật đơn được phép.
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn hàng
      security:
        - ordersOAuth: [orders:read]
      responses:
        '200':
          description: Các đơn được phép.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Order'
        '401':
          description: Thiếu hoặc sai access token.
          headers:
            WWW-Authenticate:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Không đủ quyền.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
    post:
      summary: Tạo đơn hàng
      security:
        - ordersOAuth: [orders:create]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId]
              properties:
                externalOrderId:
                  type: string
      responses:
        '201':
          description: Tạo đơn thành công theo hợp đồng.
        '401':
          description: Token không được chấp nhận.
        '403':
          description: Không có quyền tạo đơn.
~~~

### 24.1. OpenAPI giúp gì?

**securitySchemes** mô tả mô hình OAuth2 và các scope được hỗ trợ; **security** theo operation mô tả scope yêu cầu. Response 401/403 giúp SDK biết cách phân loại lỗi.

### 24.2. OpenAPI không tự validate token

Chỉ khai báo **tokenUrl** không làm API tự verify signature, issuer, audience, exp/nbf, revocation, tenant ownership hoặc proof-of-possession. Những điều này cần runtime policy, thư viện, tests và tài liệu profile cụ thể.

Ví dụ chỉ minh họa **client credentials** cho giao tiếp server-to-server. User-facing clients có thể cần Authorization Code + PKCE hoặc flow khác phù hợp; không biến ví dụ thành quy tắc chung cho mọi client.

## 25. Thực hành curl và quan sát lỗi token

**identity.example.test** và **orders.example.test** là địa chỉ giả minh họa. Thay bằng staging/lab được phép; không thử với credential production thật chỉ để chụp log.

### 25.1. Gọi endpoint với Bearer token

~~~bash
# ACCESS_TOKEN đã được nạp bằng cơ chế secret management phù hợp.
curl -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  'https://orders.example.test/v1/orders'
~~~

**Lưu ý:** Command-line arguments và environment variables vẫn có thể bị lộ qua process inspection, shell history, scripts hoặc telemetry tùy hệ thống. Với môi trường nhạy cảm, dùng cơ chế quản lý credential an toàn của công cụ và không in/token vào logs.

### 25.2. Thử thiếu token

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://orders.example.test/v1/orders'
~~~

Theo contract ví dụ: **401** và **WWW-Authenticate**. Nếu nhận HTML 200 login page thay vì HTTP API error như dự kiến, cần kiểm tra gateway/redirect và tài liệu.

### 25.3. Thử token thiếu scope

Dùng token hợp lệ chỉ có **orders:create**, gọi **GET /v1/orders**. Kỳ vọng theo chính sách: **403 insufficient_scope**.

**Không sửa chuỗi JWT** bằng cách decode, thêm scope rồi encode lại. Một hệ thống verify chữ ký đúng sẽ từ chối; nếu token đã sửa được chấp nhận, đó là lỗ hổng bảo mật.

### 25.4. Không gửi output verbose chứa token

~~~bash
curl -i -v \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  'https://orders.example.test/v1/orders'
~~~

Verbose có thể hiển thị request headers tùy tool/version/config. Chỉ sử dụng khi thực sự cần, kiểm soát quyền lưu output và **redact trước khi chia sẻ**.

### 25.5. HTTP status khác exit code curl

Curl có thể hoàn tất transfer và trả exit code 0 dù HTTP response là **401/403**, tùy chế độ. Test phải đọc **HTTP status**, **WWW-Authenticate** và body lỗi, không chỉ dựa vào process exit code.

## 26. Những anti-pattern cần tránh

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Decode JWT rồi tin claim | Token tự giả mạo được | Verify chữ ký và toàn bộ profile |
| Chỉ verify signature | Sai audience/type/expiry vẫn có thể qua | Validate iss, aud, exp, nbf, scope |
| Chấp nhận ID token như access token | Cross-JWT confusion | Phân loại token profile |
| Cho token tự chỉ JWKS URL | SSRF/mở trust tới attacker | Issuer và JWKS allowlist |
| Chấp nhận alg=none | Bỏ bảo vệ signature | Allowed algorithm cố định |
| Không có key vẫn cho qua | Fail-open | Từ chối/token validation unavailable |
| Aud của Billing được Orders chấp nhận | Cross-resource reuse | Audience validation |
| Scope orders:read xem mọi orderId | IDOR/BOLA | Kiểm tra tenant/ownership |
| User mất quyền nhưng token dài vẫn hoạt động | Stale authorization | Revocation/entitlement checks |
| Ghi raw token vào access logs | Credential leakage | Redaction và allowlist |
| Đưa refresh token đến API | Dùng nhầm loại token | Token endpoint riêng |
| Forward token Orders sang Inventory | Confused deputy | Token đúng audience/token exchange |
| Mọi 401 đều refresh liên tục | Refresh storm | Chính sách retry giới hạn |
| Exp được hiểu là logout mọi phiên | Vòng đời bị nhầm | Phân biệt session/token/revocation |
| Opaque introspection HTTP 200 được coi active | Dùng token đã bị thu hồi | Kiểm tra active=true |
| Token hết hạn giữa job là bỏ qua auth GET kết quả | Dữ liệu có thể bị lộ | Reauthorize lúc đọc kết quả |

## 27. Ma trận kiểm thử tính hợp lệ và quyền của token

Kiểm thử phải bao gồm **đúng chữ ký nhưng sai ngữ nghĩa**, không chỉ token hoàn toàn giả.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Token đúng issuer/audience/scope, còn hạn | Qua validation; vẫn kiểm tra quyền resource |
| 2 | Không có Authorization | 401 với challenge phù hợp |
| 3 | Authorization scheme không được hỗ trợ | Không được coi là Bearer hợp lệ |
| 4 | Header Authorization lặp/nhập nhằng | Từ chối theo policy |
| 5 | JWT sai format/segment | Không 500/stack trace |
| 6 | JWT có payload đúng nhưng signature giả | Từ chối |
| 7 | alg=none trong profile yêu cầu chữ ký | Từ chối |
| 8 | HMAC/RSA algorithm confusion | Không chấp nhận |
| 9 | kid không tồn tại | Refresh trusted JWKS có kiểm soát, rồi từ chối nếu không có key |
| 10 | kid chứa URL hoặc file path | Không truy cập đường dẫn tùy ý |
| 11 | jku trỏ host attacker | Không nới issuer trust/SSRF |
| 12 | iss sai issuer cấu hình | 401 invalid_token |
| 13 | Issuer đúng, aud=billing-api | Orders API từ chối |
| 14 | aud array hợp lệ có Orders | Xử lý theo multiple-audience policy |
| 15 | aud sai kiểu number/object | Từ chối |
| 16 | Thiếu aud trong token profile bắt buộc | Từ chối |
| 17 | exp nằm trong quá khứ | Token hết hạn, 401 |
| 18 | exp tại mốc now | Áp expiry/leeway đúng policy |
| 19 | nbf tương lai vượt leeway | Từ chối |
| 20 | iat hoặc lifetime vi phạm profile | Từ chối |
| 21 | Thiếu exp trong access-token profile bắt buộc | Từ chối |
| 22 | Hai node lệch clock | Hành vi theo giới hạn skew và giám sát clock |
| 23 | ID token có chữ ký đúng gửi tới resource API | Từ chối token type/audience |
| 24 | Refresh token được gửi tới Orders | Từ chối |
| 25 | Opaque token introspection active=false | Từ chối |
| 26 | Introspection HTTP 200 nhưng active=false | Không nhầm thành token valid |
| 27 | Introspection endpoint timeout | Không fail-open |
| 28 | Introspection cache hết TTL | Không dùng stale active mãi |
| 29 | Token chỉ orders:create dùng GET | 403 insufficient_scope |
| 30 | Token orders:read truy cập order tenant khác | 403/404 theo policy |
| 31 | User bị khóa sau token issuance | Thu hồi theo SLO/chính sách quyền |
| 32 | Token Orders gửi sang Inventory | Inventory reject nếu audience không khớp |
| 33 | mTLS/DPoP token binding không khớp | Từ chối |
| 34 | DPoP proof bị replay/đổi method/URI | Replay/binding validation hoạt động |
| 35 | Signing key rotate trong TTL | Hỗ trợ overlap hoặc policy thu hồi rõ |
| 36 | Key cũ bị thu hồi khẩn cấp | Từ chối theo trust policy mới |
| 37 | JWKS unavailable nhưng cached key còn được tin | Hành vi theo policy, vẫn verify |
| 38 | JWKS unavailable với unknown kid | Không nhận token chưa verify |
| 39 | Token bị gửi trong query | Chính sách từ chối/cảnh báo, không ghi log nhạy cảm |
| 40 | Redirect tới host không được tin | Không forward bearer token trái policy |
| 41 | 401 khi token hết hạn ở nhiều request đồng thời | Client tránh refresh/retry storm |
| 42 | 403 thiếu scope | Không refresh cùng scope sai vô hạn |
| 43 | 401/403 response | HTTP status, WWW-Authenticate, Problem Details đúng |
| 44 | Proxy trả HTML 502/503 | Client fallback theo status/content type |
| 45 | Token hết hạn khi async job còn chạy | Worker không dùng token cũ, GET job reauthorize |
| 46 | Quyền tenant thay đổi khi job đang chạy | Theo policy job và quyền đọc kết quả |
| 47 | Token/credential xuất hiện trong request lỗi | Logs và Problem Details đã redact |
| 48 | Introspection cache chéo context | Không cấp quyền nhầm giữa tenant/principal |
| 49 | JWT sửa scope mà không ký lại được | Signature verification từ chối |
| 50 | Guessable orderId của tenant khác | Resource authorization ngăn BOLA/IDOR |

### 27.1. Test theo ba lớp

**Unit tests:** time policy, claim types, issuer/audience allowlist, scope mapping và error mapping.

**Integration tests:** dùng issuer/JWKS hoặc introspection server thử nghiệm theo profile thật, kiểm tra gateway, revocation, key rotation và token exchange.

**Security/failure tests:** tamper, wrong audience, ID token, stale roles, introspection outage, clock skew, cross-tenant access, leaked token, long-running jobs và concurrency.

Một token tự tạo rất hữu ích cho **negative tests**, nhưng positive test nên dùng token phát hành theo quy trình đúng của issuer thử nghiệm.

## 28. Bài tập tình huống: “Chữ ký đúng mà Orders API vẫn trả 401”

Một đối tác gọi Orders API, decode token:

~~~json
{
  "iss": "https://identity.example.test/realms/integration",
  "sub": "partner-service",
  "aud": "billing-api",
  "iat": 1795770000,
  "nbf": 1795770000,
  "exp": 1795770900,
  "scope": "orders:read",
  "client_id": "partner-service"
}
~~~

Đối tác kiểm tra signature bằng JWKS của issuer rồi kết luận: “Token ký đúng, có orders:read, API trả 401 là bug”.

### 28.1. Chẩn đoán

1. **iss** có thể đúng với issuer đáng tin.
2. **signature** có thể đúng, không bị chỉnh sửa.
3. **exp/nbf** chỉ có thể xác nhận hợp lệ nếu đối chiếu server clock hiện tại và policy.
4. **aud=billing-api** là **sai audience** cho Orders API: đây là lý do đủ để từ chối.
5. **scope=orders:read** không thay đổi đối tượng nhận của token.
6. **sub=partner-service** nhiều khả năng là service principal theo grant/profile, không mặc định là user cuối.
7. Khi cấp lại token đúng aud, API vẫn cần scope và quyền trên order cụ thể.

### 28.2. Hướng khắc phục

- Client xin access token cho **orders-api** theo resource indicators/audience policy của authorization server.
- Authorization server cấp token có issuer/type/aud/scope phù hợp.
- Orders API verify đầy đủ, không tự sửa payload, không tắt audience checking.
- Nếu cần gọi Billing hoặc Inventory, dùng token đúng resource và mô hình delegation phù hợp.

### 28.3. Câu hỏi tự đánh giá

1. exp khác nbf và iat thế nào?
2. Tại sao decode JWT không chứng minh tính hợp lệ?
3. Vì sao chữ ký đúng nhưng audience sai vẫn bị từ chối?
4. orders:read có cho quyền đọc mọi đơn của tenant khác không?
5. sub trong client credentials có bắt buộc là user không?
6. Unknown kid thì có thể tạm bỏ verify signature không?
7. Introspection trả active=false thì có được dùng token không?
8. Refresh token có nên gửi tới Orders API không?
9. 401 invalid_token khác 403 insufficient_scope thế nào?
10. JWT offline cần gì để thu hồi quyền sớm?
11. DPoP/mTLS có thay thế scope và ownership không?
12. Quyền GET kết quả job được đánh giá khi nào?

**Gợi ý:** (1) Hết hạn, bắt đầu hiệu lực và thời điểm cấp. (2) Decode chỉ đọc payload. (3) Token dành cho nơi nhận khác. (4) Không. (5) Không. (6) Không. (7) Không. (8) Không. (9) Credential không chấp nhận được vs thiếu quyền. (10) Revocation/entitlement check và TTL thích hợp. (11) Không. (12) Tại thời điểm caller truy cập kết quả.

## 29. Checklist thiết kế token cho một API tích hợp

1. **Token type:** Chỉ access token đúng profile, không nhận nhầm ID/refresh token?
2. **Issuer:** iss khớp allowlist, JWKS discovery tin cậy?
3. **Audience:** API biết resource identifier, từ chối token của resource khác?
4. **Chữ ký:** algorithms/key types cho phép, ngăn none/algorithm confusion?
5. **Key rotation:** kid, JWKS caching, key overlap và emergency revocation có quy tắc?
6. **Thời hạn:** exp/nbf/iat, NumericDate, max lifetime và skew có rõ?
7. **Scope:** Mỗi operation yêu cầu scope đúng nguyên tắc least privilege?
8. **Danh tính:** sub/client_id có profile rõ user vs service principal?
9. **Resource:** Tenant/owner/business policy được kiểm tra ở từng request?
10. **Revocation:** Độ trễ thu hồi quyền có đáp ứng yêu cầu?
11. **Opaque token:** Introspection active/metadata, endpoint auth và fail-closed?
12. **Caching:** JWKS/introspection/permission caches có TTL và invalidation riêng?
13. **Refresh:** Client xin token mới qua authorization server, không forward refresh token?
14. **Downstream:** Token propagation/exchange đúng audience và ranh giới tin cậy?
15. **Transport/storage:** TLS, header, secret storage, log redaction, URL/redirect?
16. **Binding:** Có cần mTLS/DPoP, proof validation và anti-replay?
17. **Error contract:** 401/403/404, WWW-Authenticate, code và Problem Details?
18. **Client retry:** Tránh refresh storm và retry vô hạn khi sai issuer/audience?
19. **Async:** Worker không dùng user token hết hạn; job/result được reauthorize?
20. **Telemetry:** Không lộ access/refresh tokens, claims nhạy cảm và IDs trong metrics?
21. **Versioning:** Thay issuer, audience, scopes/token profile có migration plan?
22. **Tests:** Đã thử wrong iss/aud/type, tamper, exp/nbf, revoked, stale permission, tenant và JWKS outage?

## 30. Ghi nhớ

- **Access token khác ID token và refresh token**. Resource server chỉ chấp nhận token đúng loại và mục đích.
- **Chữ ký hợp lệ chưa đủ**: còn phải kiểm tra issuer, token type, thời gian, audience, scope và quyền tài nguyên.
- **exp** là hạn dùng, **nbf** là mốc bắt đầu, **iat** là lúc cấp; JWT NumericDate tính bằng giây.
- **iss** trả lời ai phát hành; **aud** trả lời token dành cho resource nào. Scope không thể sửa lỗi sai audience.
- **Scope** giới hạn năng lực được cấp; resource authorization vẫn bảo vệ tenant/owner/state.
- **JWT ký không tự mã hóa payload**. Base64URL không phải công cụ giữ bí mật.
- **JWKS/introspection phải có nguồn tin cậy**. Không fail-open khi không xác minh được; revocation cần cơ chế ngoài exp khi yêu cầu thu hồi sớm.
- **401** thường dành cho token thiếu/không hợp lệ; **403** cho quyền/scope không đủ; dùng challenge và error contract an toàn.
- **Không chuyển access token sai audience sang downstream, không gửi refresh token đến resource server**.
- **Vận hành xác thực** còn gồm đồng bộ clock, key rotation, TTL/cache, thu hồi quyền và kiểm thử an ninh dưới lỗi phụ thuộc.

**Tài liệu chuẩn tham khảo:** [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), [RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707), [RFC 8693 — Token Exchange](https://www.rfc-editor.org/rfc/rfc8693), [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449), [RFC 8705 — Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

Một API an toàn không chỉ hỏi **“token này có tồn tại không?”** mà phải trả lời **“ai phát hành, dành cho ai, hiệu lực khi nào, được cấp quyền gì và tại thời điểm request này caller có được thao tác trên tài nguyên cụ thể không?”**. Đó là cơ sở cho một hợp đồng tích hợp có thể kiểm thử và phát triển bền vững.
