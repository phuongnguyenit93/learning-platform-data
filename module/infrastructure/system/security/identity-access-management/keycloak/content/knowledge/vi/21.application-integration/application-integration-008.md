# Phân biệt ID token với access token tại API

## Mục tiêu và tình huống cần giải quyết

Sau khi đăng nhập Keycloak bằng OIDC, ứng dụng có thể nhận cả ID token và access token. Hai giá trị này có thể cùng là JWT, do cùng realm phát hành và chứa cùng subject. Tuy vậy, chúng được tạo cho những mục đích khác nhau và không được dùng thay thế nhau tại API nghiệp vụ.

Một lỗi tích hợp nguy hiểm là lấy ID token gửi vào `Authorization: Bearer`, rồi API chấp nhận vì chữ ký đúng và có thông tin người dùng. Khi đó API đã chấp nhận bằng chứng đăng nhập dành cho client như một credential truy cập tài nguyên.

Sau bài này, người học có thể:

- Xác định bên nhận và mục đích của từng loại token.
- Đọc đúng audience, authorized party, subject, scope và role trong ngữ cảnh API.
- Thiết kế validation chỉ chấp nhận access token phù hợp.
- Cấu hình audience trong Keycloak mà không làm mờ ranh giới frontend/API.
- Kiểm chứng API từ chối ID token kể cả khi token có chữ ký hợp lệ.

Nội dung áp dụng cho API và ứng dụng nói chung, độc lập với ngôn ngữ hay framework.

## 1. Hai token trả lời hai câu hỏi khác nhau

| Tiêu chí | ID token | Access token |
|---|---|---|
| Mục đích | Cung cấp kết quả xác thực người dùng cho OIDC client | Cho phép truy cập resource server trong phạm vi được cấp |
| Bên tiêu thụ chính | Relying Party, ví dụ `portal-web` | API đích, ví dụ `orders-api` |
| Audience cần quan tâm | Phải bao gồm client ID của RP theo OIDC | Phải phù hợp tài nguyên/API nhận token theo hợp đồng |
| Dữ liệu thường gặp | Subject và thông tin xác thực, profile tùy scope/mapper | Subject, scope, role hoặc dữ liệu quyền tùy cấu hình |
| Dùng tại API đơn hàng | Không dùng làm bearer credential cho API này | Dùng nếu đã xác thực đầy đủ và đủ quyền |
| Cách quản lý | RP xác thực trong luồng OIDC | Resource server xác thực trên request truy cập tài nguyên |

OIDC Core định nghĩa ID token là token chứa các claim về việc xác thực người dùng và yêu cầu audience bao gồm client ID của RP. Xem [OpenID Connect Core, phần ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Đừng hiểu “ID token dùng cho client” là nó không nhạy cảm. ID token có thể chứa dữ liệu cá nhân và thông tin phiên/xác thực. Nó vẫn cần được bảo vệ, chỉ không có vai trò thay access token tại API nghiệp vụ.

Một token response minh họa:

```json
{
  "access_token": "<access-token>",
  "id_token": "<id-token>",
  "refresh_token": "<refresh-token-neu-duoc-cap>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

Đây là minh họa cấu trúc, không phải một response thật. `token_type` mô tả cách dùng access token trong response; nó không biến bất kỳ chuỗi nào sau `Bearer` thành access token hợp lệ.

## 2. Theo dõi đúng luồng từ đăng nhập đến gọi API

Giả sử:

```text
Issuer: https://id.example.test/realms/workforce
OIDC client: portal-web
Resource server: orders-api
```

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Portal as Portal / OIDC client
    participant KC as Keycloak
    participant API as Orders API
    User->>Portal: Đăng nhập
    Portal->>KC: Bắt đầu Authorization Code flow
    KC-->>Portal: Kết quả OIDC qua luồng callback và token endpoint
    Note over Portal: Xác thực ID token để xử lý kết quả đăng nhập
    Portal->>API: Authorization: Bearer access_token
    Note over API: Xác thực access token dành cho orders-api
    API->>API: Kiểm tra scope/role và quyền trên đơn hàng
    API-->>Portal: Kết quả được phép
```

Với backend/BFF, client OIDC có thể nằm tại server và trình duyệt chỉ có cookie phiên. Với SPA, phần xử lý OIDC có thể nằm trong browser runtime. Kiến trúc lưu token khác nhau không thay đổi vai trò của ID token và access token.

Khi API downstream cần được gọi, thành phần gọi phải lấy đúng `access_token` do thư viện quản lý. Một object có tên `token`, `jwt` hoặc `sessionToken` trong wrapper ứng dụng chưa đủ rõ nghĩa; hãy kiểm tra nó thật sự chứa loại nào.

Refresh token cũng không dùng làm bearer credential tại API. Nó được client sử dụng với token endpoint theo chính sách để xin token mới.

## 3. Đọc payload: giống hình dạng không có nghĩa giống quyền sử dụng

Ví dụ ID token đã rút gọn:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "user-minh",
  "aud": "portal-web",
  "azp": "portal-web",
  "nonce": "login-transaction-value",
  "name": "Minh",
  "email": "minh@example.test",
  "iat": 1796000000,
  "exp": 1796000300
}
```

Ví dụ access token dự kiến dành cho Orders API:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "user-minh",
  "aud": ["orders-api"],
  "azp": "portal-web",
  "scope": "openid orders:read",
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  },
  "iat": 1796000000,
  "exp": 1796000300
}
```

Các payload chỉ để so sánh khái niệm, không có chữ ký và không dùng để gọi API. Claim thực tế phụ thuộc phiên bản, mapper, client scope và cấu hình của deployment.

Điểm cần đọc:

- Cùng `iss` nghĩa là cùng nguồn phát hành, không có nghĩa cùng mục đích.
- Cùng `sub` có thể chỉ cùng chủ thể, không có nghĩa hai token có thể thay nhau.
- `aud` cho biết tập bên nhận dự kiến; Orders API phải tìm định danh của chính nó trong audience được phép.
- `azp` thể hiện authorized party trong ngữ cảnh token; không thay thế audience của API.
- Scope `openid` trong access token không làm token đó thành ID token.
- Role của `orders-api` là dữ liệu phân quyền theo cấu hình, không phải bằng chứng độc lập rằng token có đúng loại.

Một ID token có thể được mapper thêm role. Access token cũng có thể chứa tên hoặc email. Do đó, không phân loại token bằng cách hỏi “có role không” hoặc “có thông tin cá nhân không”.

## 4. Vì sao chỉ kiểm tra chữ ký là chưa đủ?

Giả sử Orders API có logic:

```text
Nếu JWT được ký bởi khóa của realm workforce:
    lấy subject làm người dùng
    cho xử lý request
```

Một ID token hợp lệ do realm đó phát hành cũng có thể vượt kiểm tra chữ ký. Nếu API bỏ qua audience và hợp đồng loại token, nó có thể chấp nhận token dành cho `portal-web`.

Đây là vấn đề **token substitution**, trong đó token được phát hành cho một ngữ cảnh bị dùng ở ngữ cảnh khác. RFC 8725 gọi một dạng của vấn đề này là Cross-JWT Confusion và yêu cầu có các quy tắc ngăn nhầm lẫn giữa các loại JWT. Xem [RFC 8725, mục 2.8](https://www.rfc-editor.org/rfc/rfc8725.html#section-2.8).

Cũng không đủ nếu API chỉ kiểm tra:

```text
Token có sub.
Token có email đã xác minh.
Token chưa hết hạn.
Token có azp là portal-web.
```

Những điều kiện đó có thể đúng với ID token. Token hợp lệ về mặt mật mã vẫn có thể không phải credential mà API được phép chấp nhận.

Tên header HTTP cũng không xác thực được loại token:

```http
Authorization: Bearer <id-token>
```

Đặt ID token vào vị trí này không chuyển đổi mục đích của token. API phải từ chối theo quy tắc validation của resource server.

## 5. API cần hợp đồng chấp nhận access token rõ ràng

Một hợp đồng cho Orders API có thể mô tả:

```text
Nguồn issuer được tin cậy: realm workforce đã cấu hình
Audience bắt buộc: orders-api
Loại credential: access token theo profile của deployment
Thuật toán và nguồn khóa: tập đã được cấu hình
Thời hạn: kiểm tra exp và các điều kiện thời gian liên quan
Principal được chấp nhận: theo từng endpoint
Quyền: scope/role và quyền tài nguyên cần cho thao tác
```

Đây là đặc tả ứng dụng, không phải schema cấu hình trực tiếp của Keycloak.

### 5.1. Thứ tự xác thực và phân quyền

Pseudocode minh họa:

```text
function getOrder(request):
    rawToken = requireBearerAccessToken(request)

    claims = verifyJwtAccessToken(
        rawToken,
        trustedIssuer = configuredIssuer,
        allowedAlgorithms = configuredAlgorithms,
        trustedKeys = issuerKeyProvider,
        requiredAudience = "orders-api",
        expectedAccessTokenProfile = deploymentContract,
        validateTime = true
    )

    principal = buildPrincipal(claims)
    requireScopeOrRole(principal, "orders:read", "order-reader")

    order = loadOrder(request.orderId)
    requirePermissionOnOrder(principal, order)
    return allowedOrderFields(order)
```

`verifyJwtAccessToken` và các tên khác là trách nhiệm khái niệm, không phải một API thư viện cụ thể. Thư viện thực tế phải được cấu hình để thực hiện các điều kiện này, thay vì chỉ decode payload.

Một số điểm triển khai:

- Chọn issuer từ cấu hình tin cậy, không tự tin issuer mới do token khai báo.
- Khóa phải đến từ nguồn khóa đã liên kết với issuer đó; không tải URL tùy ý trong token chưa xác thực.
- Audience có thể là chuỗi hoặc mảng; dùng phép so khớp định danh chính xác, không tìm chuỗi con.
- `exp` được xử lý theo thời gian số của JWT, không phải chuỗi ngày do caller tự đặt.
- Độ lệch đồng hồ phải có giới hạn hợp lý; không bỏ thời hạn để sửa lỗi đồng hồ.
- Sau validation, API vẫn kiểm tra tenant, chủ sở hữu và trạng thái nghiệp vụ.

### 5.2. Đúng audience vẫn cần đúng loại token

Một cấu hình có thể đưa cùng một client ID vào nhiều vai trò hoặc thêm audience ngoài dự kiến vào ID token. Khi đó chỉ kiểm tra audience có thể chưa phân biệt hết các loại credential.

Cần dùng bộ quy tắc được thiết kế riêng cho access token, gồm dấu hiệu loại token hoặc profile mà issuer và resource server đã thống nhất, kết hợp với issuer, audience, thời hạn và chữ ký. Không xây một hàm “chấp nhận mọi JWT của realm” dùng chung cho ID token, access token và các JWT phục vụ giao thức khác.

Không dùng một ID token verifier của thư viện OIDC cho access token chỉ vì nó cũng có phương thức kiểm tra issuer và chữ ký. Quy tắc xác minh ID token phục vụ RP và access token phục vụ API cần được lựa chọn đúng vai trò.

## 6. Hiểu đúng `typ`: header JWT và claim payload không phải một

JWT có JOSE header và payload. Hai vị trí này có thể cùng chứa một tên trường nhưng ý nghĩa và quy tắc xử lý không giống nhau.

RFC 9068 định nghĩa profile JWT access token với header `typ` là `at+jwt` hoặc `application/at+jwt`, cùng các yêu cầu validation của profile. Xem [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html).

Tuy nhiên:

- Không giả định mọi access token Keycloak trong mọi deployment đều tự tuân profile RFC 9068.
- Header `typ: JWT` chỉ mô tả định dạng chung, không đủ phân biệt ID token và access token.
- Một trường `typ` trong payload theo quy ước sản phẩm khác với `typ` trong JOSE header.
- Không tin dấu hiệu loại token trước khi hoàn tất các kiểm tra mật mã và ngữ nghĩa bắt buộc.

Vì vậy, nếu deployment dùng RFC 9068, hãy dùng validator thực thi profile đó. Nếu deployment dùng hợp đồng access token của Keycloak với định dạng khác, đối chiếu token thực tế, tài liệu và khả năng thư viện để thực thi đúng quy tắc nhận dạng loại token.

Đừng sửa lỗi tương thích bằng cách bỏ mọi kiểm tra loại token. Cũng không ép cứng `at+jwt` vào một deployment chưa phát hành profile đó rồi kết luận Keycloak không hỗ trợ API.

## 7. Cấu hình audience trong Keycloak để API nhận đúng token

Tách vai trò frontend và API giúp hợp đồng rõ ràng:

```text
portal-web: client tham gia đăng nhập
orders-api: resource server nhận access token
```

Trong Keycloak, audience của access token chịu ảnh hưởng cấu hình mapper và client scope. Audience Resolve có thể liên quan client role; Hardcoded audience phục vụ trường hợp cần đưa một audience cố định theo cấu hình. Không tự suy ra “client đã đăng nhập” nghĩa là access token có audience của API.

Tài liệu Keycloak khuyến nghị giới hạn audience, cấu hình dịch vụ kiểm tra audience và không dùng cùng một client làm frontend lẫn REST service theo cách làm mờ hai vai trò. Xem [Audience support](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience).

Một quy trình cấu hình khái niệm:

1. Xác định audience mà Orders API chấp nhận.
2. Cấu hình client scope/mapper phù hợp để access token phục vụ luồng gọi Orders API có audience đó.
3. Chỉ liên kết scope này với các client được phép tham gia luồng.
4. Kiểm tra access token thực tế cho tổ hợp user, client và scope.
5. Kiểm tra ID token không bị biến thành một credential mà API cũng chấp nhận.
6. Bật audience validation tại API và chạy các ca bị từ chối.

Khi thiếu audience, sửa hợp đồng phát hành token hoặc yêu cầu scope phù hợp. Không thay `requiredAudience=orders-api` bằng `portal-web` chỉ vì ID token đang có audience đó.

Với nhiều API, hạn chế tập audience theo nhu cầu. Một token hợp lệ cho Orders API không mặc định được dùng tại Payments API.

## 8. Các tình huống thường bị nhầm

### 8.1. “ID token có đầy đủ role hơn access token”

Đây có thể là vấn đề mapper hoặc role scope mappings. Cần đưa dữ liệu quyền thích hợp vào access token theo thiết kế, không đổi API sang dùng ID token để tránh sửa cấu hình.

Cũng cần xác định role nào thật sự thuộc API. Một role quản trị client khác không tự cấp quyền đọc đơn hàng.

### 8.2. “Access token không có email nên không xác định được người dùng”

Định danh principal nên dựa trên issuer và subject đã xác thực, không phụ thuộc việc email có xuất hiện hay không. Email là thuộc tính có vòng đời riêng và có thể không được phát hành cho API vì yêu cầu tối thiểu hóa dữ liệu.

Nếu API cần dữ liệu hồ sơ, chọn cách truy xuất hoặc mapping đã được thiết kế. Không gửi thêm ID token để API tùy ý tin mọi claim của nó.

### 8.3. “Token có scope openid thì chỉ dành cho đăng nhập”

`openid` là scope của OIDC trong yêu cầu. Access token được phát hành trong luồng OIDC có thể mang scope đó và vẫn là access token. API cần xem scope nghiệp vụ và hợp đồng quyền của chính nó, không dùng sự có mặt của `openid` để suy ra loại token.

### 8.4. “UserInfo dùng token nên ID token cũng gọi API được”

UserInfo là endpoint giao thức có cách sử dụng access token riêng. Keycloak mô tả UserInfo được bảo vệ bằng bearer token trong [OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers). Việc có một endpoint cung cấp thông tin danh tính không thay đổi loại credential mà API đơn hàng chấp nhận.

### 8.5. “Access token luôn là JWT và luôn đại diện người dùng”

OAuth không bắt buộc mọi access token đều có cùng một định dạng. Ngay trong một hệ thống, API cần biết hợp đồng token của issuer, có thể dùng validation JWT hoặc introspection theo thiết kế và khả năng deployment.

Access token cũng có thể đại diện service account trong luồng client credentials. `sub` tồn tại không chứng minh có người dùng đang đăng nhập. Endpoint chỉ dành cho người dùng cần một chính sách principal riêng.

### 8.6. “Thông tin MFA trong ID token đủ để API bỏ kiểm tra khác”

Nếu API cần mức xác thực cao, phải có hợp đồng đáng tin cậy để truyền và kiểm tra thông tin như assurance hoặc thời điểm xác thực theo yêu cầu. Không gửi một header `X-MFA: true` hay một ID token bổ sung rồi bỏ qua loại token, audience và quyền truy cập tài nguyên.

ID token có thể được dùng đúng vai trò trong một số thao tác giao thức, chẳng hạn làm hint cho logout theo chuẩn. Điều đó không biến nó thành bearer credential của API nghiệp vụ.

## 9. Trả lỗi và điều tra mà không làm lộ token

Theo cách dùng bearer token, token thiếu hoặc không hợp lệ thường dẫn đến `401`, còn access token hợp lệ nhưng không đủ scope có thể dẫn đến `403`. RFC 6750 mô tả `invalid_token`, `insufficient_scope` và header `WWW-Authenticate`; xem [Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).

Ví dụ phản hồi cho credential không được chấp nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Không nhất thiết công khai chi tiết toàn bộ validation ra ngoài. Log nội bộ có thể lưu mã nguyên nhân như sai audience, sai profile hoặc hết hạn, kèm mã tương quan để điều tra.

Không ghi toàn bộ ID token, access token hoặc refresh token vào log, URL hay ticket hỗ trợ. Khi cần so sánh, chỉ xem claim tối thiểu trong môi trường kiểm soát và che dữ liệu cá nhân.

Trong BFF hoặc SDK frontend, đặt tên biến rõ ràng như `accessTokenForOrdersApi`, `idTokenForOidcSession`. Tránh một biến chung `jwt` được dùng ở cả callback đăng nhập và HTTP client gọi API.

## 10. Kiểm chứng bằng các ca cố tình gửi sai token

Các kịch bản dưới đây là tiêu chí kiểm chứng cho triển khai, chưa phải kết quả chạy thử trong bài học.

| Đầu vào gửi tới Orders API | Kết quả mong đợi |
|---|---|
| Access token đúng issuer, audience, profile và đủ quyền | Cho phép trong phạm vi tài nguyên đã được cấp |
| ID token đúng chữ ký dành cho portal-web | Từ chối |
| ID token được thêm role order-reader | Vẫn từ chối vì sai credential |
| Access token dành cho Payments API | Từ chối vì không dành cho Orders API |
| Access token có azp portal-web nhưng thiếu audience orders-api | Từ chối theo hợp đồng audience |
| Access token đúng audience nhưng hết hạn | Từ chối |
| JWT sửa payload hoặc dùng thuật toán không được phép | Từ chối |
| Token cùng realm nhưng sai profile/mục đích | Từ chối |
| Refresh token trong Authorization header | Từ chối |
| Access token hợp lệ nhưng thiếu quyền đọc đơn hàng | Từ chối phân quyền |
| Access token của service account gọi endpoint chỉ dành cho người dùng | Theo chính sách principal; không mặc định coi là người dùng |
| Access token hợp lệ của tenant A yêu cầu đơn tenant B | Từ chối theo quyền tài nguyên |

Một phép thử đặc biệt có giá trị là lấy ID token và access token từ cùng một giao dịch đăng nhập, rồi gửi lần lượt tới cùng endpoint. API phải phân biệt được hai loại credential bằng hợp đồng validation, chứ không chỉ bằng việc cả hai đều có chữ ký của Keycloak.

Nếu cả hai đều được chấp nhận, hãy kiểm tra audience validation, loại validator đang dùng, mapper và các quy tắc nhận dạng access token. Đừng coi đó là dấu hiệu tích hợp linh hoạt.

API được bảo vệ đúng khi nó chỉ chấp nhận access token dành cho mình, xác thực token theo hợp đồng đã định nghĩa và tiếp tục kiểm tra quyền trên tài nguyên. ID token hoàn thành vai trò trong luồng đăng nhập của RP; access token hoàn thành vai trò truy cập resource server.