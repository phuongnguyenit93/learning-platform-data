# Xác định audience và API được phép nhận token

Trong OAuth 2.0, **audience** xác định bên nhận mà access token được phát hành cho. Resource server (API) chỉ được chấp nhận token nếu token được cấp cho chính API đó theo hợp đồng với Authorization Server (AS). Một token hợp lệ về chữ ký nhưng dành cho API khác vẫn phải bị từ chối.

Audience giúp ngăn **token substitution** và **confused deputy**: client không thể lấy token dành cho một dịch vụ ít nhạy cảm rồi dùng nó gọi một API khác có quyền cao hơn. Audience trả lời “token dành cho hệ thống nào?”; scope/permission và authorization policy trả lời “token cho phép làm gì?”. Resource server phải kiểm tra cả hai cùng với issuer, thời hạn, trạng thái token và ngữ cảnh tài nguyên.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, audience liên kết việc cấp access token với API thực sự nhận token. Điều này đặc biệt quan trọng khi một hệ thống có nhiều API, API gateway, microservice hoặc workload M2M. Các nguyên tắc dưới đây áp dụng cho ứng dụng web, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Audience là gì?

Audience là định danh của bên nhận token. Với JWT, audience thường được biểu diễn bằng claim `aud`. Giá trị có thể là một chuỗi hoặc một mảng chuỗi theo định dạng JWT. Resource server so sánh audience trong token với định danh resource/API mà nó được cấu hình để phục vụ.

Ví dụ một access token JWT dành cho API đơn hàng:

```json
{
  "iss": "https://id.example.org",
  "sub": "service:report-worker",
  "aud": "https://api.example.org/orders",
  "client_id": "report-worker",
  "scope": "orders.read",
  "exp": 1796375700
}
```

Đây là payload minh họa, không phải token có thể sử dụng. API đơn hàng có thể chấp nhận token nếu chữ ký và mọi claim bắt buộc đều hợp lệ, `aud` khớp định danh API đơn hàng và scope đủ cho endpoint. API thanh toán không được chấp nhận token này chỉ vì cùng tin issuer `https://id.example.org`.

### Audience không phải client ID

`client_id` xác định ứng dụng hoặc workload đã yêu cầu token. `aud` xác định API/resource được phép nhận token. Hai giá trị có vai trò khác nhau:

| Trường | Câu hỏi | Ví dụ |
|---|---|---|
| `client_id` | Client nào yêu cầu hoặc được gắn với token? | `report-worker` |
| `aud` | API nào được phép nhận token? | `https://api.example.org/orders` |
| `iss` | Authorization Server nào phát hành token? | `https://id.example.org` |
| `sub` | Token đại diện cho chủ thể nào theo profile? | `service:report-worker` hoặc subject người dùng |
| `scope` | Nhóm quyền nào được cấp? | `orders.read` |

Không dùng `client_id` làm audience chỉ vì API biết client đó. Một client có thể gọi nhiều API, nhưng mỗi API cần kiểm tra token được phát hành đúng cho resource của mình.

## 2. Vì sao Resource Server phải kiểm tra audience?

Giả sử một tổ chức có hai API:

- API hồ sơ: `https://api.example.org/profile`.
- API thanh toán: `https://api.example.org/payments`.

Một client có thể được cấp quyền đọc hồ sơ nhưng không được thao tác thanh toán. Nếu cả hai API chỉ kiểm tra chữ ký và issuer mà không kiểm tra audience, token dành cho API hồ sơ có thể bị dùng ở API thanh toán. Đây là lỗi **cross-resource token acceptance**.

Audience ràng buộc token với resource dự kiến. Resource server cần kiểm tra:

1. Token được phát hành bởi issuer tin cậy.
2. Chữ ký hoặc trạng thái token hợp lệ theo loại token.
3. Audience chứa đúng định danh resource server hiện tại.
4. Token còn hạn và đáp ứng các điều kiện thời gian.
5. Scope/permission đủ cho endpoint và hành động.
6. Các điều kiện nghiệp vụ như tenant, chủ sở hữu tài nguyên và trạng thái tài khoản đều đạt.

Chỉ kiểm tra `aud` không đủ để cho phép hành động. Một access token dành cho API thanh toán có thể có audience đúng nhưng chỉ có scope `payments.read`; endpoint tạo giao dịch phải từ chối.

## 3. Phân biệt audience, scope và resource

Ba khái niệm này thường xuất hiện cùng nhau nhưng không thay thế nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Resource | API hoặc tài nguyên mà client muốn truy cập | API đơn hàng |
| Audience | Định danh bên nhận được ghi nhận trong token | `https://api.example.org/orders` |
| Scope | Quyền mà token mang cho resource | `orders.read`, `orders.create` |

Resource mô tả đích truy cập trong yêu cầu cấp quyền. AS có thể dùng resource để quyết định audience của access token. Audience là ràng buộc bên nhận được resource server kiểm tra. Scope mô tả quyền có thể thực hiện tại resource đó.

Ví dụ request khái niệm:

```text
resource=https://api.example.org/orders
scope=orders.read
```

Client đang yêu cầu token cho API đơn hàng với quyền đọc. AS vẫn phải kiểm tra client có được phép xin resource và scope đó không. AS có thể từ chối, cấp ít scope hơn hoặc áp dụng policy bổ sung. Client không được giả định rằng gửi `resource` đồng nghĩa token chắc chắn có `aud` mong muốn.

## 4. Resource Indicators và tham số `resource`

RFC 8707 định nghĩa **Resource Indicators for OAuth 2.0**. Client có thể gửi tham số `resource` trong authorization request hoặc token request theo flow và khả năng của AS để chỉ rõ resource mà access token cần dành cho.

Ví dụ trong một authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=reporting-app&
  redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
  scope=openid%20orders.read&
  resource=https%3A%2F%2Fapi.example.org%2Forders&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=PKCE_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Ví dụ token request cho Client Credentials:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read&
resource=https%3A%2F%2Fapi.example.org%2Forders
```

Các ví dụ là minh họa. Client phải theo tài liệu AS về vị trí tham số `resource`, cách đăng ký resource và cách xử lý nhiều resource. Không tự thêm resource URI tùy ý để thử xin token cho API không được cấp phép.

### Chọn resource identifier ổn định

Resource identifier nên:

- Ổn định qua các phiên bản endpoint nếu API vẫn là cùng một resource.
- Được quản trị và đăng ký trong AS/client policy.
- Không phụ thuộc vào URL do người dùng hoặc request không tin cậy cung cấp.
- Phân biệt được production, staging, tenant hoặc API có ranh giới bảo mật khác nhau.
- Có quy ước rõ về scheme, host, path, trailing slash và canonicalization.

Không dùng quy tắc so khớp lỏng như “aud bắt đầu bằng `https://api.example.org`”. Nếu API có audience `https://api.example.org/orders`, token cho `https://api.example.org/orders-admin` không được tự động coi là khớp. So sánh theo định danh đã đăng ký và quy tắc chính xác của hệ thống.

## 5. JWT access token và claim `aud`

Access token có thể là JWT hoặc opaque string. Nếu AS phát hành JWT theo một profile đã thống nhất, resource server có thể xác minh chữ ký và đọc claim sau khi xác minh thành công.

Ví dụ header và payload minh họa theo JWT access token:

```json
{
  "alg": "RS256",
  "kid": "as-signing-key-2026-02",
  "typ": "at+jwt"
}
```

```json
{
  "iss": "https://id.example.org",
  "sub": "service:report-worker",
  "aud": ["https://api.example.org/orders"],
  "client_id": "report-worker",
  "iat": 1796374800,
  "exp": 1796375700,
  "jti": "access-token-id-81f2",
  "scope": "orders.read"
}
```

Header và payload trong ví dụ không có chữ ký hoàn chỉnh. Chúng chỉ minh họa cấu trúc. Resource server không được tin claim trước khi xác minh chữ ký, issuer, audience, thời hạn và profile token.

### `aud` có thể là chuỗi hoặc mảng

Theo JWT, `aud` có thể là một audience string hoặc một mảng audience. Resource server cần dùng thư viện JWT đã được kiểm chứng để xử lý đúng cả hai dạng theo profile mà AS công bố. Nếu API hiện tại không nằm trong tập audience, từ chối token.

Nếu token có nhiều audience, mỗi resource server trong tập đó có thể là bên nhận hợp lệ theo ý nghĩa claim. Vì vậy, phát hành một token cho nhiều API làm mở rộng phạm vi nơi token có thể được sử dụng. Chỉ dùng nhiều audience khi có nhu cầu và hợp đồng rõ; mặc định nên cấp token riêng cho từng resource server hoặc nhóm resource có cùng ranh giới bảo mật.

## 6. Quy trình xác minh token tại Resource Server

Resource server cần xác định issuer và loại token được chấp nhận từ cấu hình tin cậy. Với JWT access token, quy trình khái niệm:

1. Nhận access token từ vị trí được quy định, thường là `Authorization: Bearer`.
2. Kiểm tra cú pháp và kích thước token; từ chối token sai định dạng hoặc quá lớn.
3. Chọn cấu hình issuer tin cậy dựa trên route/client/tenant đã được quản trị, không chọn issuer tùy ý từ payload chưa xác minh.
4. Xác minh chữ ký bằng public key của đúng issuer, dùng thuật toán trong allowlist.
5. Kiểm tra `iss` khớp chính xác issuer đã cấu hình.
6. Kiểm tra `aud` chứa định danh resource server hiện tại.
7. Kiểm tra `exp`, `nbf`, `iat` và sai lệch đồng hồ theo profile/policy.
8. Kiểm tra token type/profile, ví dụ `typ=at+jwt` nếu AS phát hành theo JWT Access Token Profile.
9. Kiểm tra scope/permission và client identity theo hợp đồng token.
10. Kiểm tra tenant, subject, sender constraint và policy tài nguyên khi endpoint yêu cầu.
11. Chỉ sau khi tất cả kiểm tra đạt mới thực hiện thao tác API.

```mermaid
flowchart TD
    A[Nhận access token] --> B[Kiểm tra cú pháp và loại token]
    B --> C[Xác định issuer tin cậy từ cấu hình]
    C --> D[Xác minh chữ ký / trạng thái token]
    D --> E{Token hợp lệ?}
    E -- Không --> X[401 invalid_token]
    E -- Có --> F[Kiểm tra iss và thời hạn]
    F --> G[Kiểm tra aud có chứa API hiện tại]
    G --> H{Audience khớp?}
    H -- Không --> X
    H -- Có --> I[Kiểm tra scope và client policy]
    I --> J{Đủ quyền?}
    J -- Không --> Y[403 insufficient_scope hoặc access denied]
    J -- Có --> K[Kiểm tra tenant và quyền tài nguyên]
    K --> L{Policy cho phép?}
    L -- Không --> Y
    L -- Có --> M[Thực thi API]
```

### Audience phải được kiểm tra sau khi xác minh token

Không đọc `aud` từ JWT chưa xác minh rồi dùng nó để quyết định chuyển request đến API nào hoặc chọn khóa. Payload có thể bị sửa. Chỉ dùng claim sau khi token được xác minh theo issuer và profile đáng tin cậy.

## 7. Phân biệt access token và ID token

Một lỗi nghiêm trọng là dùng ID token để gọi API. ID token được phát hành cho OIDC client để chứng minh kết quả xác thực. Access token được phát hành cho resource server để truy cập API.

| Đặc điểm | ID token | Access token |
|---|---|---|
| Audience | OIDC client | API/resource server |
| Mục đích | Xác minh sự kiện đăng nhập và danh tính cho client | Truy cập tài nguyên được ủy quyền |
| Claim tiêu biểu | `iss`, `sub`, `aud` client, `exp`, `iat`, `nonce`, `auth_time` | `iss`, `sub`/actor, `aud` API, `exp`, `scope`, `client_id` theo profile |
| Bên xác minh chính | OIDC client | Resource server |
| Dùng làm Bearer credential cho API? | Không | Có thể, nếu token type và policy cho phép |

ID token có thể có chữ ký hợp lệ và issuer đúng nhưng `aud` là client ID. API không được chấp nhận ID token đó chỉ vì nó là JWT do cùng OP ký. Resource server cần chấp nhận đúng loại access token đã được AS phát hành cho API.

## 8. Opaque access token và introspection

Không phải access token nào cũng có claim `aud` mà client/resource server có thể đọc trực tiếp. Opaque token thường là chuỗi ngẫu nhiên hoặc định dạng nội bộ không thể tự xác minh bằng cách giải mã.

Với opaque token, resource server có thể gọi **introspection endpoint** của AS theo RFC 7662. AS trả thông tin trạng thái như `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` hoặc các thuộc tính được provider hỗ trợ. Resource server phải xác thực với introspection endpoint và chỉ tin response từ AS tin cậy.

Ví dụ response introspection minh họa:

```json
{
  "active": true,
  "iss": "https://id.example.org",
  "aud": "https://api.example.org/orders",
  "client_id": "report-worker",
  "scope": "orders.read",
  "exp": 1796375700
}
```

Nếu `active` là `false`, token không được chấp nhận. Nếu `active` là `true`, resource server vẫn cần kiểm tra audience, scope, thời hạn và các policy phù hợp. Không chỉ kiểm tra `active` rồi bỏ qua API-specific authorization.

### Cache introspection

Resource server có thể cache kết quả introspection để giảm độ trễ và tải cho AS. Nhưng cache làm chậm việc nhận biết token bị thu hồi hoặc quyền thay đổi. TTL phải phù hợp với rủi ro và token lifetime; với API nhạy cảm, có thể cần cache ngắn hoặc kiểm tra trạng thái thường xuyên hơn.

Không cache response `active=true` lâu hơn thời hạn token. Cache phải được phân tách theo issuer, token fingerprint và ngữ cảnh; không để response của token này bị dùng cho token khác.

## 9. Một token cho nhiều API hay một token cho từng API?

Trong kiến trúc nhiều API, có hai lựa chọn thường gặp:

### Token riêng theo resource server

Client xin token cho API đơn hàng với audience đơn hàng, sau đó xin token khác cho API thanh toán với audience thanh toán. Ưu điểm là giới hạn phạm vi sử dụng, thu hồi và audit rõ hơn. Nhược điểm là client có thể cần nhiều token và AS xử lý nhiều lần cấp token hơn.

### Token có nhiều audience

AS có thể phát hành token có nhiều audience nếu profile và policy cho phép. Cách này giảm số token nhưng mở rộng tập API có thể nhận token. Một API yếu hơn hoặc bị xâm phạm có thể làm tăng rủi ro nếu token dùng chung có quyền truy cập API nhạy cảm khác.

| Tiêu chí | Token riêng từng API | Token nhiều audience |
|---|---|---|
| Phạm vi sử dụng | Hẹp | Rộng hơn |
| Nguy cơ token bị lộ | Giới hạn theo API được cấp | Có thể ảnh hưởng nhiều API |
| Quản lý quyền | Dễ tách scope/resource | Cần thống nhất policy giữa các API |
| Vận hành client | Có thể quản lý nhiều token | Ít token hơn |
| Thu hồi/audit | Khoanh vùng rõ | Phạm vi tác động rộng hơn |

Ưu tiên token theo resource cụ thể. Chỉ phát hành nhiều audience khi các API có cùng ranh giới tin cậy, cùng chính sách token và đã đánh giá tác động khi token bị lộ.

## 10. API gateway và downstream service

API gateway có thể xác minh access token trước khi chuyển request đến dịch vụ phía sau. Tuy nhiên, việc gateway xác minh token không tự động có nghĩa mọi downstream service đều có thể tin mọi header do gateway gửi.

Các mô hình thường gặp:

- **Gateway là resource server duy nhất:** token có audience là gateway; downstream chỉ nhận request từ gateway qua kênh nội bộ được xác thực và dùng danh tính/ủy quyền nội bộ đã ký hoặc được bảo vệ.
- **Mỗi service là resource server:** token có audience cho service đích và từng service tự xác minh token.
- **Token exchange:** gateway hoặc service đổi token đầu vào lấy token mới dành cho downstream resource, thường với scope hẹp hơn theo RFC 8693 nếu AS hỗ trợ.

Không chuyển nguyên bearer token có audience dành cho gateway sang API khác rồi kỳ vọng API đó chấp nhận. Nếu downstream cần token riêng, dùng token exchange hoặc xin token dành cho đúng resource. Không truyền danh tính người dùng qua header tùy ý như `X-User` hoặc `X-Role` nếu downstream không xác minh được nguồn và tính toàn vẹn của thông tin.

## 11. Audience trong M2M và workload identity

Với Client Credentials Grant, token thường đại diện cho client/workload chứ không phải người dùng. Client cần chỉ rõ API đích và scope tối thiểu. Ví dụ:

```text
client_id=inventory-worker
grant_type=client_credentials
resource=https://api.example.org/inventory
scope=inventory.read
```

AS xác minh client, policy và resource rồi phát hành access token dành cho API tồn kho. API tồn kho kiểm tra audience, issuer, client identity và scope. API thanh toán phải từ chối token này.

Nếu workload gọi nhiều API, nên có token riêng theo resource. Không dùng cùng một access token rộng cho tất cả microservice chỉ để đơn giản hóa cấu hình. Nếu cần chuyển tiếp quyền qua nhiều service, thiết kế delegation/token exchange với audience và actor context rõ ràng.

## 12. Audience, tenant và ranh giới dữ liệu

Audience xác định API nhận token, nhưng không tự xác định tenant hoặc bản ghi người dùng được phép truy cập. Một token dành cho API quản lý tổ chức có thể được dùng trong nhiều tenant theo policy; API vẫn phải kiểm tra tenant context.

Ví dụ access token có:

```json
{
  "iss": "https://id.example.org",
  "sub": "user:subject-123",
  "aud": "https://api.example.org/organizations",
  "scope": "organizations.read",
  "https://claims.example.org/tenant_id": "tenant-42"
}
```

API cần xác minh token trước, sau đó kiểm tra người dùng có quyền đọc tổ chức trong `tenant-42` hay không. Không lấy tenant từ URL/path do client gửi rồi bỏ qua claim hoặc policy đã xác minh. Nếu client có thể truy cập nhiều tenant, cần kiểm tra quan hệ thành viên/ủy quyền theo từng tài nguyên.

## 13. Audience mismatch và phản hồi API

Nếu token hợp lệ nhưng audience không chứa API hiện tại, token không dành cho API đó. Resource server nên từ chối và không cố “sửa” token bằng cách thay claim hoặc chuyển tiếp sang một API khác.

Thông thường:

- Token thiếu, sai chữ ký, sai issuer, sai audience hoặc hết hạn: trả `401 Unauthorized` với lỗi Bearer phù hợp như `invalid_token` theo RFC 6750.
- Token hợp lệ và đúng audience nhưng thiếu scope cần thiết: trả `403 Forbidden`; có thể dùng `insufficient_scope` theo Bearer Token Usage nếu phù hợp.
- Token đúng audience/scope nhưng policy tài nguyên từ chối, ví dụ khác tenant hoặc không phải chủ sở hữu: trả `403 Forbidden` hoặc phản hồi không tiết lộ thông tin tài nguyên theo chính sách API.

Không trả thông tin chi tiết nhạy cảm về khóa, issuer nội bộ hoặc policy cho client không tin cậy. Log nội bộ có thể ghi mã lỗi đã chuẩn hóa và correlation ID, không ghi access token thô.

## 14. Những lỗi thiết kế audience thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Không kiểm tra `aud` | Token dành cho API khác được chấp nhận | Bắt buộc kiểm tra audience tại mỗi resource server |
| Coi `client_id` là audience | Token của client được chấp nhận ở mọi API | Phân biệt client identity và resource recipient |
| Chấp nhận ID token như access token | Token dành cho client bị dùng để gọi API | Kiểm tra token type, audience và profile access token |
| So khớp audience bằng prefix/wildcard rộng | API gần giống hoặc API quản trị có thể bị nhận nhầm | Dùng resource identifier canonical và so sánh theo hợp đồng chính xác |
| Chấp nhận nhiều audience không cần thiết | Token bị lộ có thể truy cập nhiều API | Cấp token riêng theo resource khi có thể |
| Tin `aud` trước khi xác minh chữ ký | Kẻ tấn công sửa payload để chọn API đích | Chỉ dùng claim sau khi token được xác minh |
| Bỏ qua `iss` khi kiểm tra `aud` | Token từ issuer khác có thể được chấp nhận | Kiểm tra đồng thời issuer, chữ ký và audience |
| Dùng một audience chung cho mọi môi trường | Token staging có thể bị nhận tại production | Tách resource identifier theo môi trường và ranh giới tin cậy |
| Chuyển token gateway sang downstream | Downstream chấp nhận token không dành cho nó | Token exchange hoặc token dành riêng cho downstream |
| Coi audience đúng là đủ quyền | Client có thể thực hiện thao tác vượt scope | Kiểm tra scope, permission và policy tài nguyên |
| Bỏ qua audience trong introspection response | Opaque token có thể được dùng sai API | Kiểm tra `aud`/resource từ response theo hợp đồng AS |
| Dùng URL request làm resource tự động | Client có thể xin token cho API ngoài policy | Chỉ chấp nhận resource đã đăng ký/được phép |

## 15. Danh sách kiểm tra cho Resource Server

- API có một resource identifier canonical và được cấu hình rõ không?
- AS có phát hành access token với audience phù hợp cho API không?
- Client có dùng Resource Indicators (`resource`) theo cấu hình AS khi cần không?
- API có xác minh issuer trước khi tin claim không?
- Nếu token là JWT, chữ ký và thuật toán có được xác minh bằng khóa của đúng issuer không?
- API có từ chối token thiếu `aud` hoặc không chứa audience của chính nó không?
- So khớp audience có chính xác, không dùng prefix hoặc wildcard quá rộng không?
- API có phân biệt access token với ID token không?
- Token type/profile có được kiểm tra theo hợp đồng phát hành không?
- API có kiểm tra `exp`, `nbf`, scope và client identity không?
- Opaque token có được introspect qua endpoint tin cậy và kiểm tra audience trong response không?
- Cache introspection có TTL phù hợp và không vượt thời hạn token không?
- Token nhiều audience có thực sự cần thiết và có đánh giá phạm vi tác động không?
- Gateway/downstream có cơ chế audience/token exchange rõ ràng không?
- Tenant, owner và quyền tài nguyên có được kiểm tra sau audience/scope không?
- API có trả 401 cho token không hợp lệ và 403 cho token hợp lệ nhưng thiếu quyền không?
- Log có tránh ghi token thô và có correlation ID để điều tra không?
- Đã kiểm thử token đúng API, sai API, sai issuer, ID token, thiếu scope, nhiều audience và opaque token chưa?

## 16. Ví dụ kiểm thử audience giữa hai API

Giả sử AS phát hành hai token:

| Token | `aud` | `scope` | API được phép nhận |
|---|---|---|---|
| Token A | `https://api.example.org/orders` | `orders.read` | API đơn hàng |
| Token B | `https://api.example.org/payments` | `payments.read` | API thanh toán |

Kết quả mong đợi:

| Request | Token | Kết quả | Lý do |
|---|---|---|---|
| `GET /orders` | Token A | Cho phép nếu các kiểm tra khác đạt | Audience và scope phù hợp |
| `POST /orders` | Token A | Từ chối | Thiếu scope tạo đơn hàng |
| `GET /payments` | Token A | Từ chối 401 | Audience không dành cho API thanh toán |
| `GET /payments` | Token B | Cho phép nếu policy đạt | Audience và scope phù hợp |
| `GET /orders` | Token B | Từ chối 401 | Audience không dành cho API đơn hàng |
| `GET /orders` | ID token có `aud=reporting-app` | Từ chối 401 | ID token dành cho OIDC client, không phải API |

Các test phải xác minh API thật sự từ chối token sai audience, không chỉ kiểm tra client có gửi đúng token. Resource server là ranh giới cuối cùng để thực thi điều kiện bên nhận.

## 17. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** access token, scope, resource owner và authorization server.
- **JSON Web Token (JWT) – RFC 7519:** claim `aud` và quy tắc audience trong JWT.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** tham số `resource` để client chỉ rõ resource server.
- **JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens – RFC 9068:** profile JWT access token, các claim và quy tắc xác minh tại resource server.
- **Bearer Token Usage – RFC 6750:** gửi bearer token và lỗi `invalid_token`/`insufficient_scope`.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái opaque access token.
- **OAuth 2.0 Token Exchange – RFC 8693:** trao đổi token để giới hạn audience/actor trong kiến trúc nhiều dịch vụ.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ token và resource trong triển khai OAuth hiện đại.

Audience xác định API được phép nhận access token. Resource server phải xác minh token từ issuer tin cậy, kiểm tra audience chính xác, rồi mới xét scope và policy tài nguyên. Cấp token riêng cho từng resource giúp giới hạn phạm vi sử dụng; khi token cần đi qua gateway hoặc nhiều dịch vụ, phải có cơ chế delegation/token exchange rõ ràng thay vì chuyển tiếp bearer token cho API không phải audience của nó.
