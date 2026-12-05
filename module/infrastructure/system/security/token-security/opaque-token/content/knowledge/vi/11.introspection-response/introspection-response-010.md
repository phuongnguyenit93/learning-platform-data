# Trường aud và iss

## 1. Vì sao hai trường này quan trọng trong introspection response?

Khi dùng **opaque access token** trong OAuth 2.0, Resource Server (RS) không thể tự lấy các claim đáng tin cậy từ chuỗi token. RS thường gửi token tới **Authorization Server (AS)** qua **token introspection** theo RFC 7662 để biết token còn hoạt động không và được cấp trong ngữ cảnh nào.

Giả sử một hệ thống có:

- Authorization Server: `https://auth.example.com/realms/commerce`.
- Orders API: `https://api.example.com/orders`.
- Payments API: `https://api.example.com/payments`.
- Client: `shop-web` nhận opaque access token để đọc đơn hàng.

Client hoặc kẻ tấn công có thể gửi **cùng chuỗi Bearer token** đến cả Orders API lẫn Payments API. Nếu Payments API chỉ kiểm tra `active: true` và bỏ qua API đích, nó có nguy cơ chấp nhận token **không dành cho mình**. Nếu API không kiểm tra AS/issuer đáng tin cậy, nó cũng có thể chấp nhận trạng thái token từ **sai vùng tin cậy hoặc sai tenant**.

Hai trường của introspection response giúp diễn đạt những giới hạn đó:

- **`aud` — audience:** Token được phát hành **cho Resource Server hoặc nhóm bên nhận nào**?
- **`iss` — issuer:** **Ai là bên phát hành token**, theo định danh issuer mà hệ thống đã thống nhất?

**Điểm cốt lõi:** `active: true` cho biết token đang hoạt động theo quyết định của AS, **không mặc nhiên** chứng minh token được cấp cho RS hiện tại. Khi AS và RS dùng `aud`/`iss` trong hợp đồng, RS phải kiểm tra chúng **trước khi tạo authentication thành công**. Sau đó RS vẫn kiểm tra scope và quyền trên dữ liệu.

Bài học này thuộc chương **Introspection response** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nó tập trung vào ý nghĩa, kiểu dữ liệu, ranh giới tin cậy và cách sử dụng **`aud`, `iss`** khi xác minh opaque token qua introspection, đồng thời liên hệ đến JWT, scope, hạn dùng, thu hồi, caching và khả năng chịu lỗi.

## 2. RFC 7662 định nghĩa `aud` và `iss` như thế nào?

RFC 7662 quy định định dạng phản hồi introspection. Một ví dụ:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": [
    "https://api.example.com/orders"
  ],
  "client_id": "shop-web",
  "sub": "customer-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Các thông tin trong ví dụ là **metadata minh họa**, không phải token hoặc thông tin tài khoản thật. `iat`, `exp` là Unix timestamp tính bằng **giây**, nếu AS trả các trường này.

| Trường | Kiểu theo RFC 7662 | Bắt buộc theo RFC 7662? | Ý nghĩa đối với RS |
| --- | --- | --- | --- |
| **`active`** | Boolean | **Có**, trong phản hồi introspection thành công | AS có coi token đang hoạt động hay không |
| **`aud`** | Chuỗi hoặc danh sách chuỗi | **Không** | Những audience mà token hướng tới |
| **`iss`** | Chuỗi | **Không** | Định danh issuer của token |
| `scope` | Chuỗi scope phân cách bằng dấu cách | Không | Những quyền đã được cấp |
| `client_id` | Chuỗi | Không | Client đã nhận token |
| `sub` | Chuỗi | Không | Chủ thể theo ngữ cảnh grant/token |
| `exp`, `iat`, `nbf` | Số, theo thời gian Unix | Không | Hết hạn, thời điểm cấp và thời điểm bắt đầu có hiệu lực |
| `token_type` | Chuỗi | Không | Loại token được AS cung cấp |

RFC 7662 sử dụng định nghĩa `aud` và `iss` liên quan tới JWT (RFC 7519), nhưng **response introspection là JSON do AS trả về**, không phải bằng chứng chuỗi opaque tự chứa một JWT. Không cố `Base64url-decode` opaque token để suy ra hai trường này.

**Phân biệt chuẩn với hợp đồng hệ thống:**

- Theo **chuẩn RFC 7662**, `aud` và `iss` **là trường tùy chọn**.
- Trong **hợp đồng AS–RS**, chúng **có thể được quy định bắt buộc** để ngăn chấp nhận token sai audience/issuer.
- Một số AS không trả `aud`/`iss` vì đã ràng buộc token vào caller được phép introspect, hoặc vì sử dụng nguồn định danh issuer từ cấu hình tin cậy. Cách đó chỉ an toàn nếu **được thiết kế, tài liệu hóa và kiểm thử**, không phải giả định chung của mọi AS.

Nếu token không tồn tại, đã hết hạn, bị thu hồi hoặc AS không được phép tiết lộ trạng thái cho caller, response hợp lệ có thể chỉ là:

~~~json
{"active": false}
~~~

**HTTP 200 với `{"active": false}` không có nghĩa token hợp lệ.** Việc một request introspection được xử lý thành công khác với kết luận token được chấp nhận.

## 3. `aud`: Token dành cho API nào?

**Audience** là định danh của bên nhận token được phép sử dụng. Đối với access token, audience thường đại diện **Resource Server** hoặc một nhóm tài nguyên được xác định trong chính sách AS. Identifier có thể là URI hoặc chuỗi do AS/RS đã thống nhất; nó **không nhất thiết là URL đang mở trên trình duyệt** hay đường dẫn endpoint HTTP cụ thể.

Ví dụ:

~~~text
Orders API:
  expected_audience = "https://api.example.com/orders"
Payments API:
  expected_audience = "https://api.example.com/payments"
~~~

Nếu AS phát hành:

~~~json
{
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders.read"
}
~~~

Orders API có thể vượt qua **kiểm tra audience**. Payments API **không được** coi token đó là token dành cho Payments, dù nó cũng tin AS phát hành và token có `active: true`.

### 3.1. `aud` là chuỗi hay mảng?

Trong phản hồi introspection, AS có thể dùng một chuỗi:

~~~json
{"active": true, "aud": "https://api.example.com/orders"}
~~~

Hoặc một danh sách chuỗi:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
~~~

RS cần hỗ trợ những dạng **đã được AS cam kết**. Phân biệt:

- `"aud": "..."`: một audience.
- `"aud": ["...", "..."]`: một danh sách audience.
- `"aud": null`, `"aud": 123` hoặc `"aud": {"value": "..."}`: **sai kiểu** cho hợp đồng dựa trên RFC 7662, không được tự ép kiểu để cho qua.
- **Không có `aud`**: phải xử lý theo quy tắc thiếu trường được xác định trước; không tự đoán audience từ scope.

Một token nhiều audience làm phạm vi sử dụng rộng hơn. Khi không cần thiết, **token riêng cho từng RS** thường giúp giảm nguy cơ token bị lộ được dùng chéo dịch vụ. Dù `aud` chứa nhiều phần tử, mỗi API vẫn phải kiểm tra **scope riêng** và quyền trên dữ liệu của mình.

### 3.2. So sánh audience theo định danh đã đăng ký

Nguyên tắc an toàn là **so khớp đúng định danh audience**, không so sánh gần giống:

~~~text
expected = "https://api.example.com/orders"
actual   = "https://api.example.com/orders-admin"

actual.startsWith(expected)   # true nhưng KHÔNG chứng minh đúng audience
actual == expected            # false, phải từ chối nếu contract yêu cầu exact match
~~~

Các lỗi thường gặp:

- Chỉ kiểm tra một phần hostname rồi cho phép tất cả API cùng domain.
- Tự bỏ path hoặc query, tự thêm/bớt dấu `/`, tự hạ chữ hoa/chữ thường mà không có quy tắc canonical được đăng ký.
- Tin vào header `X-Audience` do client gửi hoặc giá trị `resource` trong request hiện tại.
- Coi scope `orders.read` là bằng chứng token dành cho Orders API.
- Thấy trong token một tiền tố giống định danh API rồi bỏ qua introspection.

**Khuyến nghị:** AS và RS thống nhất một identifier **ổn định và so khớp chính xác**. URI audience không mặc nhiên tương đương với một URL khác chỉ vì DNS trỏ đến cùng máy chủ.

### 3.3. Audience gắn với việc phát hành token

AS nên xác định audience khi **cấp access token**, không lấy từ yêu cầu của RS sau khi token đã phát hành để tự mở rộng phạm vi.

RFC 8707 định nghĩa **Resource Indicators for OAuth 2.0**: client có thể yêu cầu token cho một resource bằng tham số `resource` nếu AS hỗ trợ.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

AS kiểm tra danh tính client, grant được phép, scope được cấp và tài nguyên đích hợp lệ rồi mới phát hành token gắn audience. **`resource` client yêu cầu không tự chứng minh đã được AS cấp**. Với opaque reference token, audience đã cấp thường nằm trong bản ghi trạng thái token ở AS.

## 4. `iss`: Nguồn phát hành token là ai?

**Issuer** định danh bên phát hành token. Ví dụ:

~~~text
trusted_issuer = "https://auth.example.com/realms/commerce"
~~~

Một introspection response có thể trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": "https://api.example.com/orders"
}
~~~

Ở hệ thống tin nhiều Authorization Server, kiểm tra `iss` giúp chống **nhận token thuộc issuer/tenant khác** ngoài cấu hình cho phép.

**Issuer identifier khác introspection endpoint URL.** Ví dụ:

~~~text
Issuer identifier:
  https://auth.example.com/realms/commerce

Introspection endpoint:
  https://auth.example.com/realms/commerce/protocol/openid-connect/token/introspect
~~~

Hai chuỗi trên không giống nhau nhưng có thể thuộc cùng một Authorization Server. **Không** kiểm tra `iss` bằng cách so nó với toàn bộ URL introspection trừ khi hệ thống thật sự đăng ký hai chuỗi giống nhau.

### 4.1. Nguồn cấu hình issuer phải đáng tin

Expected issuer của RS phải đến từ **cấu hình tin cậy** hoặc metadata được khám phá và xác minh an toàn. Nếu dùng **RFC 8414 — OAuth 2.0 Authorization Server Metadata**, issuer được công bố trong trường metadata `issuer` và endpoint introspection có thể được công bố riêng.

Ví dụ metadata giản lược:

~~~json
{
  "issuer": "https://auth.example.com/realms/commerce",
  "token_endpoint": "https://auth.example.com/realms/commerce/oauth2/token",
  "introspection_endpoint": "https://auth.example.com/realms/commerce/oauth2/introspect"
}
~~~

Ví dụ chỉ minh họa mối liên hệ giữa các trường, không khẳng định AS nào cũng dùng đường dẫn trên. Khi sử dụng discovery, RS phải kiểm tra nguồn metadata, TLS và **issuer identifier đúng cấu hình**, không tin bất kỳ tài liệu metadata nào do đầu vào chưa xác thực chỉ tới.

### 4.2. Có `iss` không thay thế việc tin đúng endpoint

Một response JSON chứa `"iss":"https://auth.example.com/realms/commerce"` **không tự là bằng chứng đáng tin**. Bên tấn công có thể tự tạo JSON chứa chuỗi đó nếu RS gọi nhầm endpoint hoặc tin dữ liệu do client gửi.

Đúng trình tự:

1. RS đã chọn **đúng AS/introspection endpoint tin cậy** từ cấu hình.
2. RS thiết lập **kênh TLS được xác minh** và xác thực/ủy quyền caller introspection theo yêu cầu AS.
3. RS nhận và xử lý phản hồi introspection từ kênh tin cậy.
4. Nếu hợp đồng yêu cầu `iss`, RS kiểm tra giá trị đó bằng **đối chiếu chính xác** với expected issuer.
5. RS kiểm tra audience, thời hạn, scope và quyền nghiệp vụ.

Đừng dùng `iss` do client tự nhét vào opaque token, body hoặc header làm cơ sở đổi AS đích. Opaque token không có claim chưa xác minh nào đủ tin cậy để điều khiển địa chỉ introspection.

### 4.3. `iss` không phải `sub` và không phải `client_id`

| Trường | Nội dung | Không nên suy ra |
| --- | --- | --- |
| `iss` | AS phát hành | Không phải user ID hoặc application ID |
| `sub` | Chủ thể của quyền truy cập, nếu có | Không phải danh tính AS |
| `client_id` | Client được cấp token | Không phải Resource Server/audience |
| `aud` | Resource Server được dự định nhận token | Không phải định danh OAuth client |

Với grant `client_credentials`, `sub` có thể không biểu thị người dùng cuối. Nhưng `iss` vẫn phải phù hợp với AS tin cậy, còn `aud` phải phù hợp với RS đang nhận token.

## 5. Hai trục tin cậy: issuer và audience

Khi hai trường được dùng cùng nhau, RS cần xác minh **đúng nguồn cấp** và **đúng bên nhận**:

~~~mermaid
flowchart TD
    R[Resource Server nhận opaque Bearer token] --> I[Introspect qua AS endpoint được cấu hình tin cậy]
    I --> A{active là true?}
    A -->|Không| D401[401: Token không hợp lệ]
    A -->|Có| ISS{Issuer phù hợp?}
    ISS -->|Không| D401
    ISS -->|Có| AUD{Audience chứa RS hiện tại?}
    AUD -->|Không| D401
    AUD -->|Có| EXP{Thời hạn và ràng buộc token đạt?}
    EXP -->|Không| D401
    EXP -->|Có| S{Có required scope?}
    S -->|Không| D403[403: Thiếu scope]
    S -->|Có| ACL{Quyền trên dữ liệu?}
    ACL -->|Không| D403
    ACL -->|Có| OK[Cho phép xử lý request]
~~~

Nếu RS tin nhiều issuer, giá trị cặp `(iss, aud)` có thể là một phần **chính sách routing và chấp nhận token**, nhưng danh tính issuer cần gắn với endpoint đã xác minh, không lấy từ một chuỗi token opaque để đoán đường kết nối.

Ví dụ:

| Metadata đã xác minh | Orders API chấp nhận? | Lý do |
| --- | --- | --- |
| `iss=commerce`, `aud=orders`, `active=true` | Có thể, nếu đúng expected issuer/audience và đủ scope | Cả hai trục phù hợp |
| `iss=commerce`, `aud=payments`, `active=true` | **Không** | Token cho API khác |
| `iss=partner`, `aud=orders`, `active=true` | **Không**, nếu partner không được tin trong ngữ cảnh này | Sai issuer |
| `iss=commerce`, `aud=orders`, `active=false` | **Không** | Token không hoạt động |
| `iss=commerce`, `aud=orders`, thiếu `orders.read` | Chưa đủ quyền GET Orders | Thiếu scope dù đúng nguồn/đích |

Tên ngắn `commerce`, `partner` và `orders` trong bảng là ký hiệu rút gọn cho **identifier đầy đủ được cấu hình**, không được dùng phép so khớp gần đúng trong triển khai.

## 6. Introspection diễn ra qua giao thức nào?

RS thường gửi HTTP POST đến endpoint introspection tin cậy:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Yêu cầu bảo mật quan trọng:**

- Dùng **HTTPS/TLS**; RS phải xác thực và tin đúng AS đích.
- AS xác thực và phân quyền Resource Server/caller được kiểm tra token. Credential introspection của RS **khác vai trò** với `client_id` của token do OAuth client nhận.
- `token_type_hint` là gợi ý tùy chọn, **không** có giá trị xác minh audience, issuer hoặc trạng thái.
- RFC 7662 **không quy định tham số introspection request bắt buộc tên `aud` hay `iss`** để caller tự điền. Một sản phẩm có thể định nghĩa extension riêng, nhưng phải có hợp đồng và chính sách xác minh rõ ràng.
- Không chuyển token đến endpoint tùy ý do client cung cấp; đây vừa là nguy cơ **lộ Bearer token** vừa có thể tạo **SSRF**.

Một response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com/realms/commerce",
  "scope": "orders.read",
  "sub": "customer-42",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

Header `Cache-Control: no-store` trong ví dụ biểu diễn một chính sách tránh cache HTTP không chủ đích. Nếu RS cache **kết quả đã xác minh** ở tầng ứng dụng, nó cần chính sách riêng về TTL, đối tượng truy cập và độ trễ thu hồi, không coi response có thể cache vô hạn.

**AS bảo vệ metadata:** Một RS không nên lấy `sub`, `scope` hoặc `aud` của token dành cho RS khác nếu không được phép. AS có thể từ chối caller hoặc không tiết lộ trạng thái/metadata theo hợp đồng bảo vệ introspection endpoint.

## 7. Kiểm tra `aud`/`iss` trước khi tạo Authentication

Mã giả sau mô tả cơ chế chấp nhận token ở Orders API. Giả sử AS và RS đã thống nhất rằng response phải có cả `aud` và `iss`:

~~~text
EXPECTED_ISSUER = "https://auth.example.com/realms/commerce"
EXPECTED_AUDIENCE = "https://api.example.com/orders"
REQUIRED_SCOPE = "orders.read"

function authenticate_opaque_token(token, request):
    if missing_or_malformed_bearer_token(token):
        return unauthenticated("invalid_token")

    result = introspect_via_trusted_endpoint_or_valid_cache(token)
    if result is TIMEOUT_OR_NETWORK_OR_PROTOCOL_ERROR:
        return verification_unavailable()   # không fail open

    if result.active is not Boolean true:
        return unauthenticated("invalid_token")

    if result.iss is not a string:
        return unauthenticated("missing_or_malformed_issuer")
    if result.iss != EXPECTED_ISSUER:
        return unauthenticated("wrong_issuer")

    audiences = normalize_audience(result.aud)
    if audiences is INVALID:
        return unauthenticated("missing_or_malformed_audience")
    if EXPECTED_AUDIENCE not in audiences:
        return unauthenticated("wrong_audience")

    if not time_and_sender_constraints_pass(result, request):
        return unauthenticated("invalid_token")

    principal = map_trusted_user_or_client(result)
    authorities = parse_granted_scopes(result.scope)
    authentication = create_authentication(principal, authorities)

    # Tiếp tục ở tầng phân quyền, không phải xác thực token:
    if REQUIRED_SCOPE not in authorities:
        return forbidden("insufficient_scope")
    if not principal_may_read_order(principal, request.order_id):
        return forbidden("business_policy_denied")
    return handle_business_request(authentication)
~~~

Đoạn trên là **mã giả**; trong một framework thực tế, kiểm tra scope thường dùng authority được ánh xạ từ scope, chẳng hạn `SCOPE_orders.read`. Hàm `normalize_audience` phải nhận string/danh sách string phù hợp với contract, không chuyển đối tượng hoặc số sang chuỗi một cách tùy tiện.

Điểm mấu chốt là **không tạo Authentication thành công trước khi kiểm tra các điều kiện chấp nhận token bắt buộc**. Nếu thiếu hoặc sai `aud`/`iss`, RS không được chuyển sang logic “`active=true` nên tin” nếu không có một cơ chế ràng buộc khác được thẩm định trước.

## 8. Nếu AS không trả `aud` hoặc `iss` thì sao?

Vì cả hai trường đều **tùy chọn theo RFC 7662**, đây là tình huống tích hợp hoàn toàn có thể xảy ra:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

**Không tự coi response sai chuẩn** chỉ vì thiếu hai trường. Nó vẫn có thể là introspection response hợp lệ theo RFC. Nhưng nó có thể **không đủ cho chính sách bảo mật riêng của RS**.

### 8.1. Khi thiếu `aud`

Các phương án an toàn:

1. **Ưu tiên:** sửa cấu hình/hợp đồng AS để trả `aud` và RS so khớp expected audience.
2. **Audience-aware introspection:** AS xác thực danh tính RS đang hỏi và **cam kết chỉ trả `active: true` nếu token được cấp cho đúng RS đó**. RS có thể dựa vào bảo đảm ấy **nếu nó được ghi thành hợp đồng, kiểm thử chéo API và vận hành đúng**.
3. Nếu không có metadata hoặc bảo đảm tương đương, **không chấp nhận token** cho endpoint cần audience binding.

**RFC 7662 không bắt buộc AS kiểm tra audience của RS caller để quyết định `active`.** Do đó không được dựa vào một giả định không được AS bảo đảm.

### 8.2. Khi thiếu `iss`

Các phương án an toàn:

1. Nếu chính sách RS **bắt buộc nhận `iss` trong response**, từ chối token hoặc báo lỗi tích hợp khi thiếu.
2. Nếu RS được cấu hình dùng **một AS đáng tin cậy duy nhất**, endpoint introspection đã gắn chặt với issuer và AS cam kết chỉ kiểm tra token do issuer đó phát hành, RS có thể dùng **ngữ cảnh AS đã xác minh** làm cơ sở xác định nguồn token mà không cần `iss` trong mỗi response.
3. Với nhiều issuer/tenant, phải có quy tắc routing và bảo đảm nguồn tương ứng; không giả định có thể xác định issuer từ opaque token bằng cách tự parse chuỗi.

**Không dùng `client_id` hoặc `sub` để đoán `iss`.** Cùng một client hoặc một định danh chủ thể có thể tồn tại ở nhiều issuer; cặp giá trị trùng tên không tạo ra ranh giới tin cậy.

### 8.3. Chính sách thiếu trường cần được viết thành hợp đồng

| Tình huống | Bắt buộc theo RFC 7662? | Cách xử lý của RS |
| --- | --- | --- |
| Không có `active` hoặc `active` sai kiểu | Không đáp ứng định dạng phản hồi thành công | Không chấp nhận |
| Không có `aud` | **Được phép theo RFC** | Kiểm tra caller-bound audience đã được AS bảo đảm hoặc từ chối theo policy |
| Không có `iss` | **Được phép theo RFC** | Dùng ràng buộc issuer với AS tin cậy được bảo đảm hoặc từ chối theo policy |
| `aud` là số/object hoặc `iss` không phải chuỗi | Không đúng kiểu metadata hợp lệ | Không chấp nhận nếu trường cần cho policy |
| `aud` đúng nhưng `iss` sai | Response có metadata mâu thuẫn chính sách | Từ chối |
| `iss` đúng nhưng `aud` sai | Token phát đúng AS nhưng không đúng RS | Từ chối |

**Nguyên tắc:** RS không có đủ bằng chứng tin cậy thì không nên cấp quyền, dù bản thân RFC không bắt buộc các metadata mà RS muốn dùng.

## 9. Nhiều issuer, nhiều tenant và bài toán định tuyến an toàn

Trong một tổ chức có thể tồn tại:

~~~text
Commerce issuer:
  https://auth.example.com/realms/commerce
  Orders audience:
    https://api.example.com/commerce/orders

Partner issuer:
  https://partners.example.com/oauth
  Partner Orders audience:
    https://api.example.com/partners/orders
~~~

Một API phục vụ nhiều tenant phải định nghĩa **issuer nào được tin cho từng ngữ cảnh**. Không được hỏi các AS tùy ý để “thử xem token này hợp lệ ở đâu”, vì:

- Có thể làm rò rỉ Bearer token của issuer A sang issuer B.
- Dữ liệu tin cậy của tenant này có thể bị trộn với tenant khác.
- Sự cố hoặc hành vi sai của một AS có thể tác động tới việc xác minh token ở miền khác.
- Kết quả cache có thể bị tái sử dụng chéo issuer.

### Ví dụ phân vùng

~~~mermaid
flowchart LR
    R[Resource Server] --> T{Tenant/context đã xác minh}
    T -->|Commerce| C[Trusted AS Commerce + expected issuer]
    T -->|Partner| P[Trusted AS Partner + expected issuer]
    C --> CV[Introspection + issuer/audience policy]
    P --> PV[Introspection + issuer/audience policy]
    CV --> AUTH[Chỉ tạo authentication nếu đúng context]
    PV --> AUTH
~~~

Trong sơ đồ, tenant/context phải đến từ một **cơ chế xác định đáng tin cậy**: cấu hình route, domain được kiểm soát và mapping tenant có kiểm tra, hoặc một kênh xác thực đã được thẩm định. Không cho một header `X-Issuer` chưa xác thực điều khiển introspection URL.

Trường `iss` trong response có thể đóng vai trò **đối chiếu bổ sung**, nhưng nó không thay thế việc chọn và gọi đúng AS đáng tin cậy ngay từ đầu.

## 10. Audience-aware introspection phía AS

Một AS có thể kiểm tra **RS caller** trước khi trả trạng thái token. Ví dụ:

~~~text
function introspect(token, authenticated_caller):
    require caller_has_introspection_permission(authenticated_caller)

    record = find_token_securely(token)
    if record does not exist or expired or revoked:
        return {"active": false}

    caller_audience = registered_audience_for(authenticated_caller)
    if caller_audience not in record.audiences:
        return {"active": false}   # chính sách AS minh họa

    return {
        "active": true,
        "iss": record.issuer,
        "aud": record.audiences,
        "scope": serialize_scope(record.granted_scopes),
        "exp": record.expiry
    }
~~~

**Đây là một chính sách triển khai, không phải hành vi RFC 7662 bắt buộc.** AS cũng có thể trả metadata đủ để RS tự kiểm tra `aud`, miễn caller introspection đã được xác thực và được phép nhận dữ liệu ấy.

Ưu điểm của việc lọc theo RS caller:

- Hạn chế tiết lộ trạng thái và metadata của token thuộc API khác.
- Giảm nguy cơ một RS bỏ qua `aud` mà vẫn chấp nhận token chéo API, nếu AS bảo đảm mạnh và triển khai đúng.
- Có thể áp dụng quy tắc tenant/issuer cùng cấp độ với đăng ký RS.

Hạn chế:

- Quyết định `active` phụ thuộc **danh tính caller**, nên cache không thể coi response của một RS là toàn cục.
- Cấu hình audience của RS tại AS sai có thể gây chấp nhận nhầm hoặc từ chối nhầm.
- AS trở thành điểm phụ thuộc về khả dụng và tính nhất quán của trạng thái token.

**Thiết kế phòng thủ nhiều lớp:** AS lọc metadata/token theo quyền caller; RS vẫn so khớp `aud`/`iss` nếu các trường đó được trả và policy yêu cầu. Trường hợp AS không trả metadata vì caller-bound contract phải được kiểm thử đúng.

## 11. Caching: không trộn token theo issuer và audience

RS có thể cache kết quả introspection trong thời gian ngắn để giảm độ trễ, nhưng một kết quả `active: true` **không phải sự thật không thay đổi vĩnh viễn**: token có thể hết hạn hoặc bị thu hồi.

### 11.1. Cache key phải phản ánh ngữ cảnh tin cậy

Ví dụ cache **không an toàn**:

~~~text
shared_cache[raw_token] = {
    "active": true,
    "scope": "orders.read"
}
~~~

Nếu nhiều API hoặc tenant cùng dùng cache, Payments API có thể nhận kết quả token đã được kiểm tra cho Orders API mà không có ngữ cảnh đúng.

Một thiết kế an toàn hơn:

~~~text
key = (
    configured_issuer_id,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_secret, raw_token)
)
value = validated_introspection_metadata
~~~

HMAC trong khóa cache là **lựa chọn minh họa**, không phải yêu cầu OAuth. Nó giúp không đặt token thô trong key có thể xuất hiện ở log/metrics, nhưng khóa HMAC và cache vẫn phải được bảo vệ. **Không cache token chưa xác minh như `active:true`** chỉ vì tiền tố hoặc độ dài của nó giống token thật.

### 11.2. TTL không được vượt hạn token

Giả sử chính sách RS:

~~~text
max_positive_cache_ttl = 25 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - current_unix_time - clock_safety_margin
    ))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

Nếu token còn 11 giây trước `exp`, TTL theo ví dụ tối đa **9 giây**. Các con số này là **tham số minh họa**, không phải TTL bắt buộc của RFC 7662.

Những quy tắc còn lại:

- Chỉ dùng cache **chưa hết TTL** và đúng issuer, audience, RS caller.
- AS thay đổi trạng thái token thành revoked thì RS có cache tích cực có thể tiếp tục chấp nhận đến hết TTL; hệ thống phải xác định **độ trễ thu hồi tối đa**.
- Nếu AS không trả `exp`, RS cần một hợp đồng TTL đáng tin cậy; có thể chọn không cache.
- `active: false` có thể cache rất ngắn theo policy, nhưng cần cân nhắc độ trễ đồng bộ; **không cache timeout/5xx như token invalid**.
- Không kéo dài cache đã hết hạn khi AS mất kết nối.
- Kết quả introspection có thể chứa dữ liệu riêng tư; giới hạn quyền đọc và thời hạn lưu trong cache.

## 12. Hết hạn, thu hồi và thay đổi quyền không thay thế `aud`/`iss`

**Issuer** và **audience** thường được ấn định khi phát hành access token. Trong khi đó, trạng thái `active` có thể thay đổi do:

- Token hết hạn.
- AS hoặc client được phép thu hồi token theo chính sách (RFC 7009).
- Grant, client hoặc tài khoản liên quan không còn đủ điều kiện.
- Chính sách truy cập thay đổi và AS áp dụng cơ chế vô hiệu hóa phù hợp.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát hành token với iss và aud
    Active --> Expired: Đạt exp
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant/client không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

Khi token không còn hoạt động, kết quả introspection không cần tiết lộ thêm `aud`/`iss`. Dù token đang `active:true`, RS vẫn phải kiểm tra đúng issuer/audience; **hợp lệ về thời gian và trạng thái không tạo quyền sử dụng tại API khác**.

Nếu doanh nghiệp muốn chuyển token Orders sang Payments, không nên âm thầm sửa `aud` của token đã cấp thành audience rộng hơn. Nên cấp **token mới** theo grant/consent/policy phù hợp hoặc dùng cơ chế trao đổi token được thiết kế rõ, rồi xử lý thu hồi token cũ khi cần. Việc đổi audience mà không quản trị cache/quyền có thể khiến một token trở nên dùng được tại nơi client chưa được cấp phép.

## 13. Khi introspection lỗi: phân biệt với token sai audience/issuer

Không phải mọi phản hồi khác HTTP 200 đều có nghĩa token sai. RS phải phân biệt:

| Kết quả | Kết luận | Hành vi RS thường phù hợp |
| --- | --- | --- |
| HTTP 200, `active: true`, `iss` và `aud` đúng, đủ scope | Token đạt các điều kiện đã kiểm tra | Tiếp tục quyền trên dữ liệu |
| HTTP 200, `active: false` | Token không hoạt động/không được tiết lộ trạng thái | Từ chối token, thường 401 |
| HTTP 200, `active: true` nhưng `aud` sai | Token không dành cho RS này | Thường 401 / `invalid_token` |
| HTTP 200, `active: true` nhưng `iss` sai | Sai issuer/miền tin cậy theo contract | Từ chối token |
| HTTP 200, response thiếu `aud`/`iss` bắt buộc theo policy | Không đủ bằng chứng chấp nhận | Từ chối an toàn; ghi nhận lỗi tích hợp |
| HTTP 200, token đúng nhưng thiếu scope | Đã xác minh token, thiếu quyền thao tác | Thường 403 / `insufficient_scope` |
| AS trả 401 vì credential introspection của RS sai | RS không xác thực được với AS | Không kết luận token invalid; báo lỗi cấu hình/hạ tầng |
| AS timeout, TLS lỗi, 5xx hoặc response sai giao thức | Không thể xác minh | **Fail closed**; có thể trả lỗi hạ tầng như 503 |
| AS lỗi nhưng RS có cache hợp lệ, đúng context và còn TTL | Có quyết định đã kiểm tra trước đó | Có thể dùng theo chính sách, tiếp tục kiểm tra hạn/scope/ACL |

**Fail closed** nghĩa là **không cấp quyền khi không xác minh được và không có dữ liệu cache còn hợp lệ**. Không được:

- Bỏ qua `aud`/`iss` khi AS mất mạng.
- Tin token có tiền tố “đúng issuer”.
- Gọi AS bất kỳ được gợi ý bởi opaque token.
- Coi lỗi DNS/5xx là `active:true`.
- Dùng cache issuer/RS khác hoặc đã quá hạn.

Để tăng khả năng chịu lỗi: AS cần HA, Token Store nhất quán, timeout, retry có giới hạn, connection pooling, circuit breaker và giám sát. Khi xác minh lỗi, phản hồi RS có thể phân biệt **token invalid** và **hạ tầng introspection unavailable** để client không làm mới token vô ích và đội vận hành nhận đúng cảnh báo.

## 14. Ví dụ tích hợp Spring Security Resource Server

Với Spring Security, một Resource Server có thể dùng **opaque token introspection** để tạo authentication từ metadata AS trả về. Cấu hình `application.yml` minh họa:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential introspection thuộc RS backend; phải lấy từ secret manager/cấu hình an toàn, **không đưa vào browser hoặc source repository**. Nếu AS yêu cầu mTLS, private-key JWT hoặc cơ chế khác, phải cấu hình introspector/HTTP client phù hợp.

Endpoint có thể yêu cầu scope bằng một `SecurityFilterChain`:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

**Cấu hình scope chưa bảo đảm `aud`/`iss` đã được kiểm tra.** Các trường cần được xác minh trước khi coi token là authentication hợp lệ, chẳng hạn bằng lớp wrapper quanh `OpaqueTokenIntrospector` đáng tin cậy:

~~~text
function validate_introspection_result(token):
    principal = trusted_delegate_introspector.introspect(token)

    issuer = principal.attributes["iss"]
    audience = principal.attributes["aud"]

    if issuer is missing/malformed or issuer != EXPECTED_ISSUER:
        throw InvalidBearerTokenException("invalid_token")

    aud_set = normalize_audience(audience)
    if aud_set is INVALID or EXPECTED_ORDERS_AUDIENCE not in aud_set:
        throw InvalidBearerTokenException("invalid_token")

    if principal violates exp/nbf or sender constraints:
        throw InvalidBearerTokenException("invalid_token")

    return principal  # Chỉ ánh xạ scope đáng tin cậy thành authorities
~~~

Đây là **pseudocode định hướng**, không phải Java có thể biên dịch. Trong một hệ thống thật:

- Lớp kiểm tra phải chạy trên **mọi request yêu cầu token** trước khi authentication được chấp nhận.
- Nếu response không chứa `iss`/`aud` vì hợp đồng AS đã ràng buộc nguồn/caller một cách khác, hãy triển khai **đúng hợp đồng đó**, không âm thầm bỏ check.
- Dữ liệu `aud` có thể là chuỗi hoặc mảng; phải xử lý đúng kiểu, exact match và danh sách nhiều audience.
- Framework có thể tự ánh xạ scope thành authority dạng `SCOPE_orders.read`, nhưng **không tự biết mọi ràng buộc audience/issuer tùy biến của ứng dụng**.
- Tầng service vẫn phải kiểm tra quyền sở hữu đơn hàng/tenant cụ thể. `SCOPE_orders.read` không cấp quyền đọc mọi đơn hàng.

## 15. So sánh với `aud`/`iss` trong JWT access token

Opaque token và JWT access token có thể dùng **cùng ý nghĩa audience/issuer**, nhưng cách lấy dữ liệu đáng tin cậy khác nhau.

| Khía cạnh | Opaque access token | JWT access token ký số |
| --- | --- | --- |
| Lấy `aud`/`iss` | Từ introspection response tin cậy hoặc hợp đồng ràng buộc tương đương | Từ payload **sau khi** xác minh chữ ký và claim |
| Nguồn tin cậy | AS/introspection endpoint đã xác thực và định danh AS đã cấu hình | Khóa ký tin cậy, thuật toán được phép, issuer và audience đã cấu hình |
| Quyền đọc metadata từ token | RS không cần hiểu chuỗi token | JWT JWS payload thường đọc được nhưng chưa đáng tin nếu chưa verify |
| Thu hồi sớm | AS phản ánh trạng thái qua introspection, chịu giới hạn cache | JWT kiểm tra offline cần cơ chế riêng để biết thu hồi trước `exp` |
| Tính sẵn sàng | Phụ thuộc AS online hoặc cache còn TTL | Có thể kiểm tra offline khi khóa và policy đủ |

Ví dụ JWT JWS payload:

~~~json
{
  "iss": "https://auth.example.com/realms/commerce",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

**Đừng chỉ decode Base64url để tin JWT.** Chữ ký và các claim phải được xác minh theo chuẩn và policy, tránh token của issuer khác hay token audience khác. Với opaque token, **đừng giả định có dấu chấm giống JWT thì có thể đổi sang parser JWT** nếu hợp đồng token không quy định điều đó.

JWT **cũng có thể được introspect** trong một số kiến trúc. Việc lựa chọn định dạng xác minh không làm thay đổi nguyên tắc: API chỉ chấp nhận token được cấp **bởi nguồn tin cậy** và **cho chính API đó**.

## 16. Case study: Commerce và Partner dùng cùng Orders API

Giả sử một Orders API phục vụ hai bối cảnh đã tách biệt:

| Bối cảnh | Issuer tin cậy | Audience được phép | Phạm vi |
| --- | --- | --- | --- |
| Commerce | `https://auth.example.com/realms/commerce` | `https://api.example.com/commerce/orders` | `orders.read` |
| Partner | `https://partners.example.com/oauth` | `https://api.example.com/partners/orders` | `orders.read` với quy tắc partner |

### Tình huống A — Token đúng issuer nhưng sai audience

Commerce AS phát token `T1` còn hạn, audience Commerce Orders. Một client dùng `T1` gọi endpoint Partner Orders. Introspection có thể trả `active:true`, nhưng RS **từ chối** vì `aud` không khớp audience Partner.

### Tình huống B — Token đúng audience text nhưng issuer không được tin

Partner AS hoặc một AS thử nghiệm trả response `active:true` với `aud=Commerce Orders`. Nếu request thuộc tuyến Commerce, API phải từ chối vì **issuer/nguồn xác minh không thuộc danh sách tin cậy cho tuyến này**, dù `aud` tình cờ giống.

### Tình huống C — Introspection không có `iss`

Commerce AS không trả `iss`, nhưng đội vận hành chứng minh và ghi hợp đồng rằng endpoint tin cậy riêng của Commerce chỉ xác minh token thuộc Commerce issuer, không ủy quyền hoặc liên kết token từ issuer khác. Nếu RS xác minh đúng endpoint và không hỗ trợ tenant chéo, chính sách có thể chấp nhận **bảo đảm issuer theo endpoint** thay cho claim `iss`; phải kiểm thử cả trường hợp token Partner gửi nhầm.

Nếu chưa có cam kết ấy, **không suy diễn issuer từ `client_id`** hoặc token text.

### Tình huống D — Token đúng nhưng AS không sẵn sàng

RS không nhận được introspection và không có cache hợp lệ đúng issuer/audience. API **không được** tự cấp authentication. Thay vào đó trả lỗi hạ tầng theo cấu hình, ghi lại sự cố và áp dụng fail closed.

## 17. Ma trận kiểm thử cho `aud` và `iss`

| Trường hợp | Input đã xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Token hợp lệ đúng hai trường | `active:true`, đúng `aud`, đúng `iss` | Vượt kiểm tra token, tiếp tục scope/ACL |
| Sai audience, đúng issuer | `active:true`, `aud=Payments` | Orders RS từ chối |
| Đúng audience, sai issuer | `active:true`, `iss=Partner` | Commerce RS từ chối |
| Token inactive | `active:false`, các trường khác có hoặc không | RS từ chối |
| Audience dạng chuỗi | `aud="https://api.example.com/orders"` | Exact match đúng |
| Audience dạng mảng | `aud=["orders","reports"]` theo ID đã đăng ký | Xác minh membership đúng identifier |
| Audience dạng mảng nhưng không có giá trị cần | `aud=["payments"]` | Từ chối |
| Audience thiếu khi contract yêu cầu | Không có `aud` | Không chấp nhận, trừ bảo đảm caller-bound được thẩm định |
| Issuer thiếu khi contract yêu cầu | Không có `iss` | Không chấp nhận, trừ bảo đảm endpoint-bound được thẩm định |
| `aud` sai kiểu | Number, object hoặc null | Từ chối khi cần audience |
| `iss` sai kiểu | Array, object hoặc null | Từ chối khi cần issuer |
| Audience chỉ cùng prefix | `.../orders-admin` | Không khớp `.../orders` |
| Issuer chỉ cùng domain | `.../realms/other` | Không khớp `.../realms/commerce` |
| Scope đúng nhưng audience sai | `orders.read` + aud Payments | Từ chối vì token sai API |
| Audience đúng nhưng scope không đủ | `orders.write` ở GET đòi `orders.read` | Từ chối thao tác, thường 403 |
| RS introspection caller sai credential | HTTP 401 từ AS | Lỗi xác minh/cấu hình; không cấp quyền |
| AS timeout, không có cache | Network error | Fail closed, có thể 503 |
| Cache có token cùng text nhưng issuer khác | Khác issuer cache context | Không dùng chung cache |
| Cache hợp lệ nhưng `exp` đã qua | Hết hạn dù TTL sai | Không chấp nhận |
| AS thu hồi token, cache đã hết TTL | Introspection `active:false` | Từ chối |
| AS thu hồi token, cache còn TTL | Cache tích cực đã kiểm tra | Chỉ sử dụng trong giới hạn TTL/thu hồi theo policy |
| Introspection response chứa `iss` giả từ endpoint không tin cậy | JSON khớp text nhưng nguồn không đáng tin | Không chấp nhận |
| Opaque token chứa ký tự như JWT | Chuỗi có dấu chấm | Không tự decode/verify theo JWT nếu contract không quy định |

**Ưu tiên kiểm thử**: token `active:true` nhưng sai `aud`, sai `iss`, thiếu trường, trường sai kiểu, nhầm tenant, cache chéo và AS mất kết nối. Đây là những trường hợp một API có thể tưởng rằng “introspection đã thành công” nhưng vẫn chấp nhận nhầm token.

## 18. Checklist triển khai production

1. **Issuer identifier:** RS có định nghĩa issuer tin cậy và nguồn cấu hình/metadata được kiểm tra rõ ràng?
2. **Audience identifier:** Mỗi API có audience canonical, so khớp exact và không dựa vào prefix/domain?
3. **Endpoint tin cậy:** Introspection URL được cấu hình cố định/khám phá an toàn qua TLS, không lấy từ token hoặc request chưa xác thực?
4. **Hợp đồng RFC 7662:** Đã ghi rõ `active` bắt buộc theo chuẩn, còn `aud`/`iss` tùy chọn theo chuẩn nhưng có thể bắt buộc trong policy của RS?
5. **Missing metadata:** AS không trả `aud`/`iss` thì có bảo đảm audience-aware/endpoint-bound thật sự được kiểm thử hoặc RS từ chối?
6. **Kiểu dữ liệu:** Parser có chấp nhận chuỗi/mảng cho `aud`, chuỗi cho `iss`, và từ chối kiểu không phù hợp?
7. **Thứ tự kiểm tra:** RS chỉ tạo authentication sau khi token active, đúng issuer, đúng audience, thời hạn/ràng buộc hợp lệ?
8. **Scope và ACL:** Endpoint có kiểm tra required scope và quyền đối với bản ghi **sau khi** chấp nhận token?
9. **Nhiều tenant:** Có định tuyến issuer/AS dựa trên ngữ cảnh tin cậy, không fan-out token đến AS không liên quan?
10. **Phân quyền introspection:** AS có xác thực RS caller và hạn chế metadata trả cho bên được phép?
11. **Cache:** Key có phân biệt issuer, audience, caller RS; TTL không vượt `exp` và có giới hạn độ trễ thu hồi?
12. **Fail closed:** Lỗi timeout, 5xx, TLS hay sai credential introspection có được xử lý như lỗi xác minh/hạ tầng, không thành `active:true`?
13. **Bảo vệ dữ liệu:** Log/traces có che Bearer token, credential introspection và metadata nhạy cảm?
14. **Kiểm thử vận hành:** Có ma trận wrong issuer/wrong audience, missing field, revoked/expired, multi-audience, multi-tenant, cache và AS outage?

**Kết luận:** Trong response introspection của opaque access token, `aud` trả lời **“token được cấp cho Resource Server nào?”**, `iss` trả lời **“token được phát hành bởi nguồn nào?”**. Hai trường là **tùy chọn theo RFC 7662**, nhưng khi cần bảo đảm nguồn và đích để ngăn token substitution, hệ thống phải kiểm tra chúng hoặc áp dụng **ràng buộc tương đương, đáng tin cậy và được kiểm thử**. `active:true` chỉ là một bước của quyết định; **scope, thời hạn, thu hồi và quyền nghiệp vụ** vẫn phải được áp dụng.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): định dạng response, `active`, `aud`, `iss` và bảo vệ endpoint.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định nghĩa claim `aud` và `iss` được RFC 7662 tham chiếu.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò AS/RS, cấp phát và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): xử lý Bearer token và các lỗi `invalid_token`/`insufficient_scope`.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): định danh issuer và metadata endpoint.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): yêu cầu và ràng buộc tài nguyên đích.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): audience và issuer trong JWT access token dùng để đối chiếu với opaque token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cách Resource Server dùng introspection và tạo authentication.
