# Introspection là gì?

**Chương:** Token introspection  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, khi Client gửi access token để gọi API, **Resource Server (RS)** cần biết token có đang được **Authorization Server (AS)** công nhận là hợp lệ hay không. Với **opaque access token**, chuỗi token không tự trình bày claims như chủ thể, scope hay ngày hết hạn. RS thường cần hỏi nguồn có thẩm quyền thay vì tìm cách giải mã chuỗi token.

**Token introspection** là cơ chế được chuẩn hóa trong **RFC 7662**, cho phép một bên được AS cho phép (điển hình là RS) gửi token đến **introspection endpoint** và nhận một phản hồi mô tả **trạng thái hoạt động** cùng metadata được phép tiết lộ. Mục đích là hỗ trợ RS xác minh token trước khi xử lý tài nguyên được bảo vệ.

Điểm then chốt: **introspection cung cấp bằng chứng về token, không tự thay thế quyết định phân quyền ở API**. Ngay cả khi phản hồi có `"active": true`, RS vẫn phải kiểm tra audience, scope, thời hạn, ràng buộc người gửi nếu có, và quyền trên tài nguyên nghiệp vụ.

## 1. Vì sao cần token introspection?

Giả sử `orders-web` đã nhận một access token để đọc danh sách đơn hàng. Client gửi token đến `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_k7M2q9T4v6R8_example
```

Chuỗi `opa_k7M2q9T4v6R8_example` chỉ là ví dụ. RS không thể nhìn vào chuỗi để trả lời chắc chắn:

- Token này có thật sự do AS được tin cậy phát hành không?
- Token đã hết hạn, bị thu hồi hoặc bị vô hiệu hóa theo chính sách chưa?
- Token có dành cho `orders-api` hay cho một API khác?
- Token có quyền `orders:read` không?
- Token liên quan tới chủ thể nào, và chủ thể đó có được xem đơn hàng cụ thể không?

Introspection giúp RS hỏi AS về **trạng thái hiện tại và metadata**. AS có thể quản lý token bằng cơ sở dữ liệu, kho key-value, trạng thái grant hoặc một giải pháp khác. RS không cần biết chi tiết lưu trữ nội bộ; nó chỉ cần tin tưởng **hợp đồng introspection** và thực hiện các kiểm tra phía mình.

### Introspection giải quyết bài toán thay đổi trạng thái

Một token có thể **từng hợp lệ lúc phát hành** nhưng sau đó bị thu hồi, hết hạn hoặc không còn được AS chấp nhận. Nếu RS chỉ tin vào quyết định tại thời điểm phát hành, việc khóa tài khoản hoặc thu hồi quyền có thể không ảnh hưởng kịp thời tới API.

Khi dùng introspection, AS có thể trả `active: false` trong những lần kiểm tra sau khi token không còn hiệu lực. Tuy nhiên, **thời điểm RS biết điều này phụ thuộc vào lần tra cứu và caching**: nếu RS giữ kết quả `active: true` trong cache, việc thu hồi tại AS chưa chắc có hiệu lực tức thì ở RS.

## 2. Introspection nằm ở đâu trong mô hình OAuth 2.0?

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| **Resource Owner** | Nhân viên sử dụng ứng dụng. | Có thể xác thực và chấp thuận quyền khi grant yêu cầu người dùng. |
| **OAuth Client** | `orders-web`. | Xin access token bằng grant phù hợp, giữ bí mật và gửi token khi gọi API. |
| **Authorization Server (AS)** | `auth.example.test`. | Phát hành token, quản lý hiệu lực và cung cấp introspection endpoint cho bên được phép hỏi. |
| **Resource Server (RS)** | `orders-api`. | Bảo vệ API, xác minh token và kiểm tra quyền đối với tài nguyên. |
| **Token/Grant Store** | Kho trạng thái nội bộ của AS. | Lưu hoặc cung cấp trạng thái, phạm vi, thời hạn và thông tin thu hồi token. |

Trong thiết kế phổ biến, **RS** gọi introspection endpoint **trực tiếp tới AS qua HTTPS** và sử dụng credential dành riêng cho việc introspect. Client không cần và thường không được phép gọi endpoint này. AS phải xác thực, phân quyền bên introspect để không biến endpoint thành một dịch vụ công khai có thể dò token.

### Sơ đồ một lần gọi API

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders + Bearer opaque token
    RS->>RS: Trích xuất token; kiểm tra request
    RS->>AS: POST /introspect + xác thực RS
    AS->>S: Tra cứu token và trạng thái
    S-->>AS: Hiệu lực, thời hạn, scope, audience...
    AS-->>RS: JSON active + metadata được phép
    alt Token active, đúng audience/scope và quyền nghiệp vụ
        RS-->>C: 200 OK + dữ liệu
    else Token inactive hoặc không đủ quyền
        RS-->>C: 401 hoặc 403 tùy trường hợp
    else Không thể introspect do sự cố
        RS-->>C: Không cấp quyền; lỗi phụ thuộc, ví dụ 503
    end
```

**Ranh giới tin cậy:** Client là bên trình token; AS là nguồn xác nhận hiệu lực; RS là bên quyết định truy cập. Không cho Client tự tuyên bố token của nó `active` hoặc gửi claims không có nguồn bảo đảm để RS sử dụng thay introspection.

## 3. RFC 7662 quy định những gì?

**RFC 7662 — OAuth 2.0 Token Introspection** định nghĩa cách một bên được phép hỏi AS về trạng thái token. Phần cốt lõi gồm:

1. **Introspection endpoint:** endpoint do AS cung cấp và bảo vệ. URL cụ thể do AS cấu hình/công bố, không được Client tự chọn trong request tới RS.
2. **Yêu cầu HTTP POST:** body được gửi theo `application/x-www-form-urlencoded`, với tham số bắt buộc `token` và tùy chọn `token_type_hint`.
3. **Xác thực và phân quyền bên gọi:** AS kiểm tra RS/bên introspect có được phép hỏi và nhận thông tin về token.
4. **Phản hồi JSON:** trường `active` kiểu Boolean là bắt buộc trong phản hồi introspection hợp lệ; những trường khác cung cấp metadata tùy trường hợp.
5. **Bảo vệ kênh và thông tin:** giao tiếp qua TLS/HTTPS; AS tránh tiết lộ metadata token không cần thiết cho bên không được phép.

RFC 7662 **không bắt buộc mọi token là opaque**, không quy định schema database và không biến phản hồi introspection thành một quyết định phân quyền nghiệp vụ. Token JWT cũng có thể được introspect nếu hệ thống cần kiểm tra trạng thái tập trung.

### Tham số yêu cầu

| Tham số | Bắt buộc? | Vai trò |
|---|---|---|
| **`token`** | Có | Giá trị token cần kiểm tra; RS chuyển đúng chuỗi đã nhận, form-encode khi tạo request. |
| **`token_type_hint`** | Không | Gợi ý loại token để AS tối ưu tra cứu, ví dụ `access_token`. Không phải bằng chứng loại token hay sự hợp lệ. |

AS có thể hỗ trợ các tham số mở rộng theo hợp đồng riêng, nhưng RS không nên dựa vào chúng nếu không có đặc tả hoặc thỏa thuận rõ ràng.

## 4. Ví dụ request và response

RS gọi endpoint được AS cấu hình, với một cơ chế xác thực riêng dành cho RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_k7M2q9T4v6R8_example&token_type_hint=access_token
```

**Lưu ý khi triển khai:** giá trị sau `Authorization: Basic` trong ví dụ chỉ là placeholder. Thực tế phải tạo đúng header xác thực client theo cơ chế được AS hỗ trợ. Có thể dùng cơ chế khác như mTLS hoặc private-key JWT nếu được cấu hình. Kết nối phải dùng HTTPS, kiểm tra chứng chỉ và endpoint cố định; không in token hoặc thông tin xác thực RS vào log.

### Khi token hoạt động

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "iat": 1893455400
}
```

`active: true` nói rằng AS đang công nhận token là hoạt động **theo cách đánh giá và quyền của bên introspect**. Các trường khác có thể giúp RS kiểm tra điều kiện sử dụng token. AS có thể trả ít trường hơn hoặc thêm trường mở rộng; RS và AS phải thống nhất dữ liệu nào **bắt buộc đối với từng API**.

### Khi token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 ở đây không có nghĩa token hợp lệ.** Nó chỉ có nghĩa yêu cầu introspection được xử lý thành công. Token có thể không tồn tại, hết hạn, bị thu hồi hoặc AS không cho bên hỏi biết trạng thái chi tiết. Với token không hoạt động, phản hồi tối giản giúp tránh tiết lộ thông tin có thể dùng để dò credential hoặc người dùng.

### Khi yêu cầu introspection bị lỗi

Ví dụ RS cấu hình sai credential để gọi AS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

Đây chỉ là **minh họa cách một AS có thể báo lỗi xác thực bên introspect**, không phải cấu trúc JSON bắt buộc cho mọi AS trong trường hợp này. AS có thể trả các lỗi HTTP/giao thức phù hợp với phương thức xác thực đã dùng. **HTTP 401 do AS trả cho RS khác với `active: false`**; RS không được quy tất cả lỗi liên lạc thành token của Client không hợp lệ.

## 5. Hiểu đúng trường `active` và metadata

Phản hồi introspection thường liên quan các trường sau:

| Trường | Diễn giải | Lưu ý |
|---|---|---|
| **`active`** | Boolean cho biết token đang hoạt động theo AS. | **Bắt buộc** trong phản hồi introspection hợp lệ; phải là Boolean, không chấp nhận chuỗi `"true"`. |
| **`scope`** | Chuỗi các scope, phân tách bởi dấu cách, ví dụ `orders:read orders:write`. | Kiểm tra từng scope theo quy tắc riêng; không tìm bằng phép substring. |
| **`client_id`** | Client mà token được cấp cho. | Không mặc định bằng danh tính người dùng. |
| **`sub`** | Chủ thể của token nếu có. | Token `client_credentials` không nhất thiết có chủ thể người dùng. |
| **`username`** | Tên người dùng theo AS nếu cung cấp. | Không dùng làm khóa phân quyền nếu hệ thống cần định danh ổn định. |
| **`aud`** | Đối tượng/tài nguyên dự kiến nhận token. | Dạng chuỗi hoặc danh sách theo cách biểu diễn được hợp đồng chấp nhận. |
| **`iss`** | Issuer của token. | Có thể dùng để kiểm ràng buộc AS/tenant khi hệ thống yêu cầu. |
| **`exp`** | Thời điểm hết hạn, tính bằng giây từ Unix epoch. | Khác `expires_in` của token endpoint; RS phải xử lý đúng kiểu/thời gian. |
| **`iat`, `nbf`** | Thời điểm phát hành, thời điểm bắt đầu hiệu lực. | Kiểm tra theo chính sách và sai lệch đồng hồ có giới hạn. |
| **`token_type`** | Loại token theo cách sử dụng, ví dụ `Bearer`. | Không phải một chứng minh độc lập về token có quyền với API. |
| **`jti`** | Định danh token khi AS cung cấp. | Không tự thay thế `active` hoặc kiểm quyền; hạn chế lộ dữ liệu khi không cần. |

Phần lớn metadata là **tùy chọn theo RFC 7662**. Nếu RS phải kiểm tra audience nhưng phản hồi của AS không có `aud` và cũng không có ràng buộc tài nguyên tương đương đáng tin, RS **không được tự coi token là dành cho mình**. Tương tự, khi endpoint yêu cầu `orders:read`, thiếu `scope` không thể được hiểu là token có mọi scope.

**Cần phân biệt** `exp` trong introspection (Unix timestamp, ví dụ số `1893456000`) với `expires_in` trong token response (số giây token còn hiệu lực tại thời điểm phát hành). Các giá trị ví dụ không phản ánh thời gian thực của môi trường triển khai.

### Phân biệt token active và được phép truy cập

Một token có thể `active: true` nhưng:

- Có `aud = payments-api` trong khi yêu cầu tới `orders-api`.
- Có `scope = orders:read` nhưng Client đang gọi `POST /orders` cần `orders:write`.
- Đủ scope và audience nhưng người dùng không thuộc tổ chức sở hữu đơn hàng cụ thể.
- Được ràng buộc với chứng chỉ mTLS/khóa DPoP nhưng request không chứng minh đúng người gửi.

Trong các tình huống đó, RS **phải từ chối** theo chính sách mặc dù AS đang công nhận token còn hoạt động.

## 6. Cách Resource Server ra quyết định sau introspection

Một quy trình kiểm tra an toàn có thể đi theo thứ tự:

1. Đọc **một** access token từ header `Authorization: Bearer`; từ chối request thiếu, sai định dạng hoặc có cách cung cấp credential mơ hồ.
2. Tìm một kết quả introspection **còn hợp lệ theo cache policy** nếu được phép cache; nếu không có, gọi endpoint đã cấu hình của AS.
3. Nếu gọi introspection thất bại, không có JSON tin cậy hoặc thiếu `active` đúng kiểu Boolean, **không cấp quyền**.
4. Nếu `active === false`, từ chối access token.
5. Nếu `active === true`, kiểm các trường bắt buộc: issuer/tenant khi có chính sách, audience, thời hạn, scope và ràng buộc người gửi nếu áp dụng.
6. Cuối cùng áp dụng **phân quyền nghiệp vụ** đối với resource cụ thể và mới quyết định trả dữ liệu.

### Mã giả minh họa

```text
function authorize_get_order(request, order_id):
    token = extract_one_bearer_token(request)
    if token is missing_or_malformed:
        return 401

    introspection = read_valid_cache_if_permitted(token)
    if introspection is absent:
        response = call_configured_introspection_endpoint(token)
        if response.network_error or response.http_error:
            return 503       # Chưa xác minh được; không suy đoán token active
        if not trusted_json_with_boolean_active(response):
            return 503       # Phản hồi lỗi giao thức hoặc không tin cậy
        introspection = response.json
        cache_only_if_AS_and_local_policy_permit(response)

    if introspection.active is not true:
        return 401
    if not matches_required_audience(introspection.aud, "orders-api"):
        return 401
    if token_expired_or_not_yet_valid(introspection):
        return 401
    if not has_scope(introspection.scope, "orders:read"):
        return 403
    if not sender_constraint_valid_if_required(request, introspection):
        return 401
    if not can_read_order(introspection.sub, order_id):
        return 403

    return 200
```

Mã giả giải thích **quyết định an ninh**, không phải thư viện production. Các triển khai thực phải định nghĩa chính xác hợp đồng claims, kiểu token, chính sách clock skew, key cache, ranh giới tenant và mapping lỗi HTTP. Không dùng giá trị mặc định kiểu `aud = any`, `scope = *` khi AS không cung cấp trường cần thiết.

### 401, 403 và 503 khác nhau

| Tình huống ở RS | Phản hồi thường phù hợp |
|---|---|
| Không có access token hoặc token không được chấp nhận, `active: false`. | **401 Unauthorized**, với `WWW-Authenticate: Bearer` theo RFC 6750 khi phù hợp. |
| Token được xác thực nhưng thiếu scope hoặc không đủ quyền truy cập tài nguyên. | **403 Forbidden**, có thể dùng `insufficient_scope` theo RFC 6750. |
| AS timeout, RS không xác thực được với endpoint introspection, JSON sai schema hoặc AS lỗi. | **503 Service Unavailable** hoặc lỗi phụ thuộc theo hợp đồng API; không tự kết luận Client gửi token sai. |

Một ví dụ `401` với bearer token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Đối với thiếu scope, RS có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Không nên tiết lộ nguyên nhân nội bộ quá chi tiết như token thuộc tài khoản nào, bị thu hồi vì lý do gì, hay tên bảng dữ liệu của AS.

## 7. Introspection và JWT khác nhau như thế nào?

**Opaque token và JWT là các cách biểu diễn access token**, còn **introspection là một giao thức kiểm tra trạng thái**. Chúng không nằm trên cùng một trục lựa chọn.

| Khía cạnh | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Chuỗi token | Bên nhận không thể tự suy ra claims có ý nghĩa từ chuỗi. | Payload của JWT ký số thường đọc được; chữ ký giúp kiểm tra tính toàn vẹn/xuất xứ. |
| Xác minh điển hình | RS tra cứu trạng thái từ AS, thường dùng introspection. | RS có thể kiểm chữ ký và các claims `iss`, `aud`, `exp` tại chỗ. |
| Thu hồi trước hạn | AS có thể thay đổi trạng thái, RS thấy khi tra cứu mới hoặc cache hết hạn. | RS kiểm chữ ký cục bộ không tự biết việc thu hồi; cần cơ chế trạng thái khác nếu muốn thu hồi nhanh. |
| Ảnh hưởng độ trễ | Gọi introspection có thể tăng chi phí mạng/phụ thuộc AS. | Kiểm cục bộ giảm việc gọi AS nhưng cần quản lý khóa/JWKS và chính sách validation. |
| Khả năng lộ metadata | Client không đọc claims trực tiếp từ chuỗi opaque. | Payload JWT ký số không được coi là bí mật; ký số không có nghĩa mã hóa. |

Một **JWT vẫn có thể được introspect** để RS biết tình trạng thu hồi; một **opaque token cũng có thể được kiểm tra qua kho trạng thái nội bộ** mà không dùng HTTP introspection. Điểm quyết định là **RS lấy bằng chứng trạng thái từ đâu, và bằng chứng đó mới đến mức nào**, cùng nhu cầu vận hành.

## 8. Thu hồi token và giới hạn của tính "hiện tại"

Nếu AS thu hồi token theo RFC 7009 hoặc một quy trình quản trị, những lần introspection sau đó có thể trả `active: false`. Đây là lợi thế của thiết kế có trạng thái tập trung, nhưng không có nghĩa mọi RS biết thay đổi ngay tại cùng một thời điểm.

Giả sử:

- 09:00:00 — `orders-api` introspect token, nhận `active: true` và cache 30 giây.
- 09:00:01 — AS thu hồi token.
- 09:00:02 — Client tiếp tục gửi token tới `orders-api`.
- 09:00:30 — cache của RS hết hạn, RS introspect lại và nhận `active: false`.

Không có cơ chế vô hiệu hóa cache, **RS có thể tiếp tục chấp nhận token tới gần 09:00:30** nếu các điều kiện khác vẫn đạt. Vì vậy, một yêu cầu như "khóa tài khoản phải chặn API ngay" cần chuyển thành **mức chậm thu hồi tối đa** có thể đo, kèm chính sách cache và kiểm thử.

**Thu hồi token khác với đăng xuất khỏi SSO.** Xóa cookie của AS hoặc Client không đương nhiên khiến access token đã cấp trở nên inactive. Hệ thống cần quyết định có thu hồi token theo phiên, theo grant hay theo tài khoản và bảo đảm AS cập nhật trạng thái tương ứng.

## 9. Caching introspection: hiệu năng và độ trễ thu hồi

Gọi AS ở mọi request giúp RS có dữ liệu mới nhưng có thể tăng độ trễ, tải và phụ thuộc khả năng sẵn sàng của AS. Cache giảm số lần gọi, song làm phát sinh **cửa sổ sử dụng kết quả cũ**.

### Nguyên tắc cache cần tuân thủ

1. **Tôn trọng chỉ thị của AS**: nếu phản hồi chứa `Cache-Control: no-store` hoặc hợp đồng AS không cho phép lưu, RS không cache kết quả.
2. **Dùng khóa tra cứu không làm lộ bearer token**: có thể dùng HMAC/digest và ràng buộc khóa với AS/tenant, RS cùng ngữ cảnh xác minh phù hợp. Không đưa token thô vào log hoặc tên khóa trong hệ thống telemetry.
3. **Giới hạn thời gian sống của cache**: nếu phản hồi có `exp`, TTL cache dương không được vượt quá phần thời gian còn lại của token; nếu thiếu `exp`, dùng TTL ngắn và hợp đồng có thẩm quyền.
4. **Không cache lỗi hạ tầng như kết luận hợp lệ**: timeout, HTTP 5xx, phản hồi không parse được hoặc RS bị từ chối quyền introspect không phải `active: true` hay `active: false` chuẩn.
5. **Cân nhắc cache âm**: cache `active: false` ngắn hoặc không cache theo yêu cầu để tránh giữ kết luận lỗi thời khi hệ thống phân tán có trễ đồng bộ.
6. **Không cache vô thời hạn quyền nghiệp vụ**: active của token không chứng minh người dùng luôn được phép xem cùng một bản ghi.

Khi AS cho phép cache, có thể tính TTL khái niệm:

```text
effective_ttl = min(
    local_policy_ttl,
    response_cache_max_age_if_any,
    token_expiry - now
)

# Chỉ dùng giới hạn nào được biết rõ; nếu AS cấm cache thì bỏ qua hoàn toàn.
# Không bao giờ cho TTL dương vượt thời hạn token đã xác minh.
```

Trong ví dụ, `response_cache_max_age_if_any` không phải một giá trị OAuth bắt buộc; đó là giới hạn từ chính sách/cache directive nếu có. Nếu cần thu hồi gần như tức thì, một RS có thể introspect mọi request, dùng cache rất ngắn hoặc nhận sự kiện invalidation đáng tin cậy. Mỗi lựa chọn có chi phí khác nhau.

## 10. Khi introspection không sẵn sàng

Endpoint introspection có thể timeout, trả lỗi 5xx, bị quá tải hoặc gián đoạn kết nối với kho token. **Không xác minh được token không có nghĩa token đang active.**

| Tình huống | Phân loại | Quyết định của RS |
|---|---|---|
| HTTP 200 + `active: false`. | Token không được AS công nhận hoạt động. | Từ chối token. |
| HTTP 200 + `active: true` và metadata phù hợp. | Token hoạt động theo kết luận AS. | Tiếp tục kiểm audience, scope và quyền nghiệp vụ. |
| HTTP 401/403 từ introspection endpoint. | RS không được AS xác thực/phân quyền phù hợp. | Không cấp quyền; xử lý lỗi cấu hình giữa RS–AS. |
| HTTP 429, 5xx hoặc timeout. | Trạng thái token chưa thể xác định. | Fail closed; trả lỗi dịch vụ phù hợp, retry có giới hạn nếu nên. |
| Body không phải JSON hợp lệ hoặc `active` sai kiểu. | Lỗi hợp đồng/protocol. | Không cấp quyền. |
| Có cache active hợp lệ, còn hạn và được AS cho phép dùng. | Bằng chứng đã xác minh trước đó trong cửa sổ đã được chấp nhận. | Có thể sử dụng theo chính sách rủi ro, vẫn kiểm các quyền khác. |
| Chỉ có cache đã quá TTL. | Không còn bằng chứng đủ mới. | Không tự kéo dài cache vô hạn để giữ API hoạt động. |

### Fail closed không có nghĩa luôn trả 401

**Fail closed** là nguyên tắc **không cấp quyền khi thiếu bằng chứng hợp lệ**. Khi AS bị lỗi, RS có thể trả **503 Service Unavailable** thay vì **401**, vì Client chưa chắc gửi token sai. Điều này giúp Client không vòng lặp đăng nhập lại vô ích mỗi khi AS tạm không sẵn sàng.

Các biện pháp vận hành thường gồm timeout ngắn, giới hạn concurrency, retry có backoff/jitter, circuit breaker, cache có TTL rõ ràng nếu được phép và quan sát thời gian phản hồi. Không retry vô hạn để tránh làm AS quá tải thêm.

## 11. Bảo vệ endpoint introspection và dữ liệu token

Introspection mang theo **bearer token** và có thể trả metadata nhạy cảm. Vì vậy, bản thân endpoint introspection là một thành phần bảo mật:

| Nguy cơ | Biện pháp thiết kế |
|---|---|
| Bên không được phép dùng endpoint để dò token hoặc tài khoản. | AS xác thực và phân quyền bên introspect; hạn chế metadata trả về. |
| Token lộ trong log, URL, trace hoặc giám sát. | Dùng POST form qua HTTPS; lọc token/credential khỏi log và response lỗi. |
| RS gửi token tới endpoint do bên ngoài chỉ định. | Chỉ dùng endpoint đã cấu hình tin cậy; kiểm HTTPS và chứng chỉ; tránh SSRF. |
| Kẻ tấn công có bearer token đã đánh cắp và thử gọi API. | Scope/audience tối thiểu, hạn ngắn, thu hồi; cân nhắc mTLS/DPoP khi cần bảo vệ replay. |
| Metadata từ AS bị dùng sai mục đích. | Chỉ trả claims cần thiết cho RS được phép; phân quyền đọc và bảo vệ cache. |
| Hệ thống nhiều AS/tenant tin nhầm token. | Gắn introspection với đúng issuer/tenant và kiểm ràng buộc API. |

**Opaque token không phải một cơ chế mã hóa bearer token.** Dù không thể đọc claims từ chuỗi, bên sở hữu bearer token còn hiệu lực có thể thử dùng nó. Introspection kiểm trạng thái nhưng không tự chứng minh người gửi request tới RS là người nhận token ban đầu. Khi dùng token ràng buộc người gửi, RS phải kiểm tra đầy đủ bằng chứng mTLS/DPoP theo thiết kế tương ứng.

## 12. Kiểm thử một Resource Server dùng introspection

Với `GET /orders/42` yêu cầu audience `orders-api` và scope `orders:read`, một số trường hợp có giá trị:

| Dữ liệu/trạng thái | Kết quả mong đợi |
|---|---|
| `active: true`, audience và scope đúng, người dùng có quyền trên đơn hàng 42. | Cho phép đọc dữ liệu. |
| `active: false`, không có metadata. | Từ chối token, thường 401. |
| `active: true`, `aud=["payments-api"]`. | Từ chối token do sai audience. |
| `active: true`, `scope="orders:write"`. | Từ chối thao tác đòi `orders:read`, thường 403. |
| `active: true` và đúng scope nhưng chủ thể không có quyền trên đơn hàng 42. | Từ chối theo quyền nghiệp vụ. |
| HTTP 200, `"active": "true"` (chuỗi thay vì Boolean). | Không coi token là hợp lệ; ghi nhận lỗi hợp đồng AS. |
| AS timeout; không có cache hợp lệ. | Không cấp quyền, báo lỗi phụ thuộc. |
| AS thu hồi token ngay sau một lần cache active. | Đo độ trễ RS ngừng chấp nhận token theo TTL/invalidation đã thiết kế. |
| Token vừa được phát hành nhưng một cụm AS chưa đồng bộ trạng thái. | Phát hiện lỗi nhất quán read-after-write; không cho qua chỉ vì token trông mới. |
| RS bị cấu hình sai credential introspection. | Không cấp quyền; cảnh báo vận hành theo HTTP status của AS. |

Các bài kiểm thử phải xác minh cả **HTTP behavior**, **bất biến bảo mật** và **khả năng chịu lỗi**. Không chỉ kiểm trường hợp "token tốt được trả HTTP 200" rồi coi như tích hợp introspection hoàn chỉnh.

## 13. Ghi nhớ và câu hỏi tự kiểm tra

**Ghi nhớ:**

- **Token introspection (RFC 7662)** là cơ chế RS/bên được phép hỏi AS về trạng thái và metadata của token.
- **`active` là Boolean bắt buộc** của phản hồi introspection hợp lệ. `active: false` khác với timeout, HTTP lỗi hoặc JSON sai schema.
- **`active: true` chưa đủ để cấp quyền.** RS còn kiểm audience, scope, thời hạn, sender-constraining nếu có, và quyền nghiệp vụ.
- **Opaque token thường được kiểm qua introspection**, nhưng introspection cũng có thể áp dụng cho JWT; đây là giao thức xác minh, không phải định dạng token.
- **Cache chỉ dùng khi được phép**, TTL không vượt giới hạn có thẩm quyền; thời gian cache có thể trì hoãn hiệu lực thu hồi.
- **Fail closed và bảo vệ endpoint introspection** giúp hệ thống giữ ranh giới tin cậy khi AS hoặc mạng gặp sự cố.

**Câu hỏi 1:** RS gọi introspection nhận HTTP 200 cùng `{"active": false}`. Token có hợp lệ không?  
**Trả lời:** Không. HTTP 200 chỉ nói yêu cầu introspection được xử lý; `active: false` yêu cầu RS từ chối token.

**Câu hỏi 2:** RS nhận `active: true` nhưng audience là `payments-api`. `orders-api` có thể trả dữ liệu không?  
**Trả lời:** Không. Token không dành cho RS này.

**Câu hỏi 3:** AS mất kết nối. RS có thể tự giả định opaque token còn hợp lệ nếu chuỗi trông giống token thật không?  
**Trả lời:** Không. Chỉ có thể dùng bằng chứng hợp lệ từ cache còn hạn nếu chính sách AS/RS cho phép; nếu không thì fail closed.

**Câu hỏi 4:** Một JWT đã được kiểm chữ ký có cần introspection không?  
**Trả lời:** Tùy kiến trúc. JWT tự chứa có thể xác minh cục bộ, nhưng introspection hoặc kiểm trạng thái bổ sung có ích khi cần nhận biết thu hồi/chính sách mới.

### Tài liệu tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
