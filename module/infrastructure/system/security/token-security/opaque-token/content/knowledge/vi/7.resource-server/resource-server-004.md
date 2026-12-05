# Xác định token active

**Chương:** Resource Server  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, Resource Server (RS) nhận access token do Client gửi để quyết định có trả một tài nguyên được bảo vệ hay không. Với **opaque access token**, RS không thể giải mã chuỗi token để biết token được cấp cho ai, còn hạn hay đã bị thu hồi. RS thường xác minh qua **OAuth 2.0 Token Introspection**: gửi token đến endpoint đáng tin cậy của Authorization Server (AS) và kiểm tra trường `active` trong phản hồi.

**Xác định token active** là bước trả lời câu hỏi: *Authorization Server hiện có công nhận token này là đang hoạt động để bên hỏi sử dụng hay không?* Đây là điều kiện cần, nhưng **chưa đủ** để RS cấp quyền. RS còn phải kiểm tra token được cấp **cho API nào (audience)**, **được phép làm gì (scope)**, **có còn trong thời hạn** và **người dùng/client có quyền trên tài nguyên cụ thể** hay không.

Bài học trình bày ý nghĩa của `active` theo RFC 7662, cách gửi yêu cầu introspection an toàn, phân biệt token không hoạt động với lỗi mạng, ảnh hưởng của caching và cách thiết kế khả năng chịu lỗi để không làm suy yếu xác thực token.

## 1. `active` nghĩa là gì theo RFC 7662?

RFC 7662 quy định phản hồi introspection là JSON có trường **`active` kiểu Boolean**. Trường này cho biết token được AS công nhận là đang hoạt động theo cách đánh giá của AS. Thông thường, AS xét token có **do AS phát hành, chưa bị thu hồi, chưa hết hạn** và đáp ứng các điều kiện hiệu lực khác.

Một token có thể được coi là không hoạt động trong những tình huống như:

1. AS **không tìm thấy** token trong kho trạng thái hoặc không nhận ra token.
2. Token **đã hết hạn** hoặc chưa tới thời điểm bắt đầu hiệu lực nếu có ràng buộc này.
3. Token đã **bị thu hồi** (trực tiếp hoặc qua một grant/phiên liên quan theo chính sách).
4. Token bị AS **vô hiệu hóa vì chính sách**: ví dụ tài khoản bị khóa và AS được thiết kế để đánh giá lại trạng thái đó.
5. AS **không cho phép bên introspect được biết hoặc sử dụng** thông tin về token này, tùy chính sách phân quyền của endpoint.

Không phải mọi hệ thống đều tự động liên kết khóa tài khoản hoặc đăng xuất với việc thu hồi access token; hành vi đó **phụ thuộc chính sách và cách AS triển khai**. Vì vậy, đừng diễn giải `active` là một bảo đảm tổng quát rằng người dùng vẫn có mọi quyền nghiệp vụ hiện tại.

### `active` là Boolean thực sự

```json
{
  "active": true
}
```

và

```json
{
  "active": false
}
```

là hai phản hồi có ý nghĩa. **Không** coi `"active": "true"` (chuỗi), `"active": 1` (số), thiếu `active`, `null` hoặc JSON không hợp lệ là đang hoạt động. RS phải parse JSON và chỉ chấp nhận **giá trị Boolean `true`** từ phản hồi introspection đáng tin cậy.

Đối với token không hoạt động, AS thường chỉ trả `{"active":false}` để tránh tiết lộ sự tồn tại, chủ thể hay chi tiết thu hồi của token. RS không cần tìm nguyên nhân chính xác để quyết định từ chối.

### Phân biệt ba kết luận dễ nhầm

| Kết luận | Ý nghĩa | RS có được phép trả dữ liệu? |
|---|---|---|
| **`active: false`** | AS xác nhận token không đang hoạt động hoặc không thể công bố là hoạt động cho bên hỏi. | **Không**. |
| **`active: true`** | AS xác nhận token đang hoạt động theo chính sách introspection. | **Chưa**; phải kiểm tra audience, scope, thời hạn và quyền nghiệp vụ. |
| **Introspection thất bại/timeout/không tin cậy** | RS **chưa xác minh được** trạng thái token. | **Không** suy đoán là `active: true`; áp dụng fail closed. |

**Lỗi HTTP của introspection endpoint không phải là giá trị `active`.** Chẳng hạn, endpoint trả HTTP 401 vì RS xác thực sai với AS là lỗi giữa hai server; đó không có nghĩa Client nhất thiết đã gửi access token không hợp lệ.

## 2. Resource Server lấy trạng thái `active` từ đâu?

Opaque token là chuỗi không mang các claims có thể tự kiểm tra như JWT tự chứa. RS phải sử dụng **nguồn trạng thái có thẩm quyền**. Cách phổ biến là gửi **POST** đến introspection endpoint của AS theo RFC 7662, bằng HTTPS và cơ chế xác thực/phân quyền dành cho RS đã thống nhất.

Các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| **Client** | Nhận access token theo grant hợp lệ; gửi token đến đúng RS, thường với `Authorization: Bearer`. |
| **Resource Server** | Bảo vệ API; xác thực token qua AS và kiểm tra quyền trước khi xử lý request. |
| **Authorization Server** | Phát hành token, quản lý hiệu lực, metadata và chính sách introspection. |
| **Token Store** | Nơi AS lưu hoặc truy xuất trạng thái token; không bắt buộc là cơ sở dữ liệu SQL. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders + Bearer opaque token
    RS->>RS: Trích xuất token và kiểm tra request
    RS->>AS: POST /introspect (HTTPS, xác thực RS)
    AS->>S: Tra cứu trạng thái/hiệu lực token
    S-->>AS: Metadata, hạn, trạng thái thu hồi
    AS-->>RS: JSON active và metadata được phép
    alt active = true và audience/scope/quyền hợp lệ
        RS-->>C: 200 OK + tài nguyên
    else active = false hoặc không đủ quyền
        RS-->>C: 401 / 403 theo lỗi
    else AS không phản hồi hoặc phản hồi không đáng tin
        RS-->>C: Không cấp quyền; lỗi phụ thuộc (ví dụ 503)
    end
```

AS có thể dùng bảng bản ghi token, khóa HMAC tra cứu, kho phân tán hoặc một phương thức trạng thái nội bộ khác. **RS không được tự suy đoán `active` từ hình dạng hoặc tiền tố của opaque token**; chuỗi `opa_...` trông hợp lệ không chứng minh nó đã được cấp.

## 3. Ví dụ HTTP introspection hoàn chỉnh

Giả sử Client đang giữ opaque token giả lập `opa_X7mQ2vR9nL4` và muốn đọc danh sách đơn hàng:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_X7mQ2vR9nL4
```

RS lấy bearer token từ header, giữ bí mật token trong quá trình xử lý, rồi gọi endpoint do AS **được cấu hình sẵn**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-RS-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_X7mQ2vR9nL4&token_type_hint=access_token
```

Các thành phần cần hiểu:

- **`token`** là tham số bắt buộc trong request introspection; khi tạo request thật cần **URL-form-encode** giá trị token chính xác.
- **`token_type_hint`** là tham số gợi ý không bắt buộc. AS có thể dùng nó để tối ưu tra cứu nhưng **không được xem nó là bằng chứng token hợp lệ**.
- **`Authorization: Basic ...`** minh họa một phương thức xác thực RS với AS; môi trường thực tế có thể dùng mTLS, private-key JWT hoặc cơ chế khác theo hợp đồng AS.
- Request được gửi **trực tiếp từ RS đến AS qua HTTPS**; không để Client chọn URL introspection tùy ý.
- Tên miền và token trong ví dụ là giả lập, không phải credential có thể dùng thật.

Khi token đang hoạt động, AS có thể phản hồi:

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

Các trường **ngoài `active` là tùy chọn hoặc theo hợp đồng AS**. RS không được giả định tất cả phản hồi đều có `sub`, `aud`, `iss`, `scope` hoặc `exp`. Đặc biệt, nếu chính sách của API yêu cầu một claim mà AS không cung cấp, RS phải **từ chối hoặc sửa cấu hình/hợp đồng**, không tự điền giá trị mặc định cho phép truy cập.

`exp` và `iat` minh họa thời điểm Unix epoch (giây). Các giá trị là ví dụ, không phản ánh thời gian hiện tại của hệ thống đang chạy. Với API yêu cầu token còn hạn, RS nên kiểm tra `exp` nếu có và thỏa thuận rõ với AS khi metadata hạn sử dụng không xuất hiện.

Khi token không hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 ở đây chỉ cho biết AS xử lý yêu cầu introspection thành công**, không có nghĩa token hợp lệ. RS phải đọc trường `active`; khi nó là `false`, RS không cho Client truy cập tài nguyên.

## 4. Authorization Server xác định `active` như thế nào?

RFC 7662 xác định giao thức và ngữ nghĩa phản hồi, không bắt buộc tất cả AS phải dùng cùng bảng dữ liệu hay cùng thuật toán nội bộ. Một phép đánh giá minh họa:

```text
function compute_active(token, requesting_resource_server):
    if not authorized_to_introspect(requesting_resource_server):
        return HTTP_ERROR  # Không phải active = true

    record = find_token_by_secure_lookup(token)
    if record is absent:
        return false

    now = trusted_server_clock()
    if record.revoked or record.grant_revoked:
        return false
    if now >= record.expires_at:
        return false
    if record.not_before is set and now < record.not_before:
        return false
    if not policy_allows_active(record, now):
        return false
    if not allowed_to_disclose_token(record, requesting_resource_server):
        return false

    return true
```

Đây là **mã giả mô tả chính sách**, không phải đoạn cài đặt được RFC quy định. Trong một AS cụ thể, `policy_allows_active` có thể xét trạng thái tài khoản, trạng thái grant, ràng buộc thiết bị, chính sách doanh nghiệp hoặc các điều kiện khác. Cũng có AS không đánh giá lại mọi quyền người dùng sau khi đã phát hành token; nếu cần phản ứng nhanh với thay đổi đó, phải thiết kế rõ cơ chế cập nhật/thu hồi.

### Thu hồi và thay đổi trạng thái

Nếu AS đánh dấu token đã bị thu hồi, introspection mới phải không coi token đó là `active`. Nhưng các quyết định cũ đã cache ở RS có thể còn hiệu lực đến khi TTL hết hoặc cache bị xóa. **Thay đổi trạng thái ở AS và thời điểm RS nhận biết là hai thời điểm khác nhau.**

Không thể dựa vào việc xóa cookie SSO hoặc đăng xuất Client để kết luận tất cả access token liên quan đã bị thu hồi. Chính sách logout, khóa tài khoản và thu hồi token cần có cách liên kết trạng thái cụ thể.

### Token không có subject người dùng

Với `client_credentials`, token có thể đại diện cho một Client/service mà không có `sub` là người dùng. AS vẫn có thể xác định token `active` dựa trên client, grant, hạn sử dụng và trạng thái. RS phải kiểm quyền theo loại token/loại chủ thể đã được cấp; không áp đặt logic người dùng cho mọi token.

## 5. RS phải kiểm tra gì sau `active: true`?

**`active: true` là đầu vào của quyết định**, không phải quyết định cho phép hoàn chỉnh. Với `orders-api`, các kiểm tra điển hình gồm:

| Điều kiện | Câu hỏi cần trả lời | Khi không đạt |
|---|---|---|
| **Nguồn introspection tin cậy** | Phản hồi đến từ đúng AS đã cấu hình, qua kênh bảo vệ và cơ chế xác thực hợp lệ? | Không cấp quyền; xử lý lỗi cấu hình/kết nối. |
| **`active` đúng Boolean** | Trường `active` có tồn tại và là Boolean `true`? | Không cấp quyền. |
| **Audience (`aud`)** | Token có được cấp cho `orders-api` hay tài nguyên RS chấp nhận? | Từ chối token cho sai API. |
| **Scope (`scope`)** | Token có quyền `orders:read` cho thao tác GET `/orders`? | Từ chối vì không đủ phạm vi. |
| **Thời hạn (`exp`, `nbf`)** | Token có còn hiệu lực theo thời điểm và chính sách AS/RS? | Không chấp nhận token hết hạn/chưa có hiệu lực. |
| **Issuer/tenant/client** | Token có thuộc AS, tenant và loại client mà API được phép tin không? | Từ chối nếu ràng buộc không khớp. |
| **Ràng buộc người gửi (nếu có)** | Nếu token ràng buộc mTLS/DPoP, request có chứng minh đúng khóa/người gửi? | Từ chối khi thiếu hoặc sai bằng chứng. |
| **Quyền trên tài nguyên** | Chủ thể có được xem *đơn hàng cụ thể* theo chính sách hiện tại? | Từ chối thao tác dù token đang active. |

Thông thường, **audience và scope phải được kiểm tra độc lập**. Scope nói *loại hành động* được cấp; audience nói *đích nhận token*. Token dành cho `payments-api` không được dùng tại `orders-api` chỉ vì có một scope tên giống nhau.

Các claim ngoài `active` không được RFC 7662 bảo đảm luôn tồn tại. Vì vậy, phải thỏa thuận với AS schema introspection cho từng API và chọn chính sách **fail closed khi dữ liệu bắt buộc thiếu hoặc sai kiểu**. Nếu hệ thống không dùng `aud` trong phản hồi, nó cần một ràng buộc tài nguyên tương đương đã được bảo đảm bởi AS và RS; không mặc định bỏ kiểm tra audience.

### Ví dụ mã giả quyết định của Resource Server

```text
function authorize_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token is absent or malformed:
        return 401

    result = get_valid_cached_introspection(token)
    if result is absent:
        response = call_configured_AS_introspection(token)
        if response.network_error or response.http_error:
            return 503              # Không đoán token active
        if not valid_trusted_json_response(response):
            return 503
        result = response.json
        if result.active is neither boolean_true nor boolean_false:
            return 503              # Sai hợp đồng introspection
        if AS_cache_policy_permits(response):
            cache_with_bounded_ttl(token, result)

    if result.active is not boolean_true:
        return 401
    if not required_metadata_valid(result):
        return 401
    if not matches_expected_audience(result.aud, "orders-api"):
        return 401
    if token_is_expired_or_not_yet_valid(result):
        return 401
    if not contains_scope(result.scope, "orders:read"):
        return 403
    if not sender_constraint_valid_if_required(request, result):
        return 401
    if not can_read_order(result.sub, order_id):
        return 403

    return order_data(order_id)
```

Mã giả chỉ làm rõ **thứ tự kiểm soát**; hệ thống thực tế cần xử lý claim bắt buộc, độ lệch đồng hồ, API nhiều loại chủ thể, lỗi parse token, concurrency, quyền nghiệp vụ, cache key và cách ánh xạ lỗi HTTP theo giao thức. Không dùng các giá trị mặc định kiểu `sub = anonymous` hoặc `aud = any` để vượt qua kiểm tra thiếu dữ liệu.

### HTTP status khi từ chối request

Với Bearer token theo RFC 6750, cách trả lỗi thông dụng:

- **401 Unauthorized:** Client không gửi token, token không hợp lệ, hết hạn hoặc không đang active; dùng `WWW-Authenticate: Bearer` khi phù hợp, có thể có `error="invalid_token"` nếu token được gửi nhưng không chấp nhận.
- **403 Forbidden:** token đã được xác thực nhưng thiếu scope/quyền truy cập cần thiết; có thể dùng `error="insufficient_scope"` theo RFC 6750.
- **503 Service Unavailable:** RS không thể kiểm tra token vì introspection/AS không sẵn sàng; mã cụ thể phụ thuộc hợp đồng API. Không suy ra token sai khi hạ tầng xác minh thất bại.

Ví dụ token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ token còn hoạt động nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Không tiết lộ chi tiết token bị thu hồi vì sự kiện nội bộ nào, danh tính thuộc tài khoản nào hoặc cấu hình AS cho người gọi không có quyền.

## 6. Caching introspection và độ mới của kết luận active

Nếu RS introspect mọi request, nó có thể nhận trạng thái gần với thời điểm xử lý nhưng tạo độ trễ và tải lên AS. Cache giúp giảm số lần gọi, đồng thời làm tăng nguy cơ **quyết định active đã lỗi thời**.

Giả sử RS cache `active: true` trong **30 giây** lúc 09:00:00. AS thu hồi token lúc 09:00:01. Nếu không có cơ chế invalidation, RS có thể tiếp tục sử dụng kết quả cache cũ cho đến gần 09:00:30. Hệ thống phải coi đây là **cửa sổ chậm thu hồi có chủ ý**, không tuyên bố token bị thu hồi là lập tức bị tất cả RS từ chối.

### Những quy tắc cache cần có

1. **Tôn trọng chỉ thị cache của AS.** Nếu phản hồi có `Cache-Control: no-store` hoặc chính sách AS cấm lưu, RS không cache kết quả; không được tự đặt TTL để vượt quy định đó.
2. **Cache theo token và ngữ cảnh tin cậy.** Dùng HMAC/digest làm khóa khi phù hợp; gồm cả định danh AS/tenant, RS hoặc chính sách đối tượng được phép introspect. Không dùng raw bearer token làm tên khóa trong log, metrics hoặc hệ thống quan sát không kiểm soát.
3. **Giới hạn TTL theo thời hạn token.** Với `exp` được xác minh: `effective_TTL = min(policy_TTL, exp - now)`. Không cache kết quả `active: true` vượt thời điểm token hết hạn; nếu `exp` thiếu, dùng hợp đồng TTL ngắn đã định nghĩa với AS.
4. **Chỉ cache phản hồi đáng tin và được parse đúng.** HTTP 500/timeout, body sai schema hoặc lỗi xác thực của RS **không phải kết quả `active: false` có thể cache như bình thường**.
5. **Cân nhắc cache `active: false`.** Cache âm ngắn hoặc không cache tùy trường hợp để hạn chế tải mà không gây sai lệch lâu khi trạng thái thay đổi; không bao giờ biến cache âm thành cache dương khi gặp lỗi.
6. **Hủy cache khi có sự kiện thu hồi nếu kiến trúc hỗ trợ.** Sự kiện vô hiệu hóa cache phải đáng tin, được phân phối tới mọi RS liên quan và có chính sách xử lý mất sự kiện.
7. **Không cache quyền nghiệp vụ vô thời hạn.** Kết quả `active` chỉ là trạng thái token; quyền truy cập từng đơn hàng có thể thay đổi giữa hai request.

```text
if introspection.active == true:
    ttl = min(policy_max_ttl, max(0, exp - now))  # Nếu exp có mặt
    if ttl > 0:
        cache_result(token_key, introspection, ttl)

# Khi không có exp, dùng giới hạn TTL rõ ràng theo hợp đồng AS.
# Không dùng cache đã quá TTL để quyết định active theo mặc định.
```

Nếu kết quả cache được chia sẻ giữa các API có audience/quyền khác nhau, RS vẫn phải **kiểm lại audience và scope tại từng request** và bảo đảm cache không cấp phát metadata của token cho một dịch vụ không được phép biết.

## 7. Khi introspection lỗi, RS phải xử lý thế nào?

Một hệ thống có xác thực mạnh vẫn có thể gặp lỗi mạng, AS quá tải, kho trạng thái không phản hồi hoặc chứng chỉ TLS hết hạn. Tại các thời điểm đó, RS chưa có câu trả lời mới về `active`.

| Tình huống | Bằng chứng RS đang có | Hành vi bảo mật phù hợp |
|---|---|---|
| AS trả HTTP 200, JSON `active: false`. | Token không đang hoạt động theo kết luận AS. | Từ chối token. |
| AS trả HTTP 200, JSON `active: true` và đủ metadata. | Có bằng chứng token active; cần kiểm quyền. | Kiểm audience/scope/hạn/quyền trước khi trả dữ liệu. |
| AS trả 401/403 tại introspection endpoint. | RS có thể xác thực hoặc phân quyền truy vấn sai. | Không cấp quyền; giám sát/sửa cấu hình RS–AS. |
| AS trả 429/5xx hoặc timeout. | Chưa có trạng thái tin cậy. | Fail closed; có thể trả 503 và retry giới hạn theo chính sách. |
| Phản hồi không phải JSON hợp lệ, thiếu `active` hoặc sai kiểu. | Không có kết quả introspection hợp lệ. | Không cấp quyền; đánh dấu lỗi giao thức/cấu hình. |
| RS có cache `active: true` **vẫn trong TTL và thời hạn token**. | Có kết quả hợp lệ trước đó theo chính sách cache. | Có thể dùng nếu mô hình rủi ro chấp nhận và vẫn kiểm quyền. |
| RS chỉ có cache `active: true` **đã hết TTL**. | Bằng chứng đã quá hạn. | Không tự kéo dài thời gian hiệu lực. |

### Fail closed và khả năng chịu lỗi

**Fail closed** có nghĩa là *không cấp quyền khi không có bằng chứng hợp lệ*; không nhất thiết phải trả HTTP 401 cho mọi lỗi. Khi AS hỏng, trả 503 có thể chính xác hơn vì Client chưa chắc gửi token sai. Việc chọn HTTP status cần nhất quán với API và cách retry phía Client.

Biện pháp vận hành thường gồm:

- **Timeout có giới hạn** khi gọi introspection để tránh giữ request vô hạn.
- **Retry có giới hạn, backoff và jitter** chỉ cho lỗi tạm thời phù hợp, tránh đồng loạt làm AS quá tải.
- **Giới hạn kết nối/concurrency, circuit breaker và autoscaling** để ngăn sự cố AS lan sang toàn bộ API.
- **Cache hợp lệ có TTL ngắn** nếu rủi ro thu hồi cho phép; tuyệt đối không biến timeout thành `active: true` hoặc dùng kết quả đã quá hạn vô thời hạn.
- **Giám sát độ trễ, tỷ lệ lỗi, cache hit, tỷ lệ từ chối token và độ trễ thu hồi**, dùng định danh phi bí mật thay cho access token thật.

Chế độ "*cho qua mọi request khi AS lỗi*" (fail open) là một điểm hỏng nghiêm trọng: kẻ tấn công có thể tận dụng sự cố AS để sử dụng token không hợp lệ hoặc không có token.

## 8. Bảo vệ chính luồng xác minh active

### Kênh và danh tính giữa RS–AS

Introspection endpoint phải dùng HTTPS, xác minh chứng chỉ và endpoint được cấu hình; không nhận URL từ Client để tránh truy cập nhầm hoặc SSRF. AS phải **xác thực và phân quyền bên introspect**; không cung cấp một endpoint công khai giúp ai cũng kiểm tra tình trạng token người khác.

Thông tin xác thực RS dùng để gọi AS cũng là bí mật cần được quản lý, xoay vòng và giới hạn quyền. Việc rò rỉ credential introspection có thể làm lộ metadata token; RS không nên phát tán phản hồi introspection tới Client.

### Bảo vệ bearer token

Opaque không đồng nghĩa được mã hóa đầu cuối. Người giữ **bearer token còn active** có thể thử dùng nó. Do đó:

- Dùng HTTPS trên đường Client → RS và RS → AS.
- Không đưa token vào URL, cookie hoặc log theo cách khiến nó bị lộ; bearer token thường được gửi bằng header `Authorization`.
- Tránh echo token trong exception, trace, metrics, analytics, thông báo lỗi và bản ghi audit công khai.
- Xác định scope/audience tối thiểu và thời hạn phù hợp với rủi ro.
- Với nhu cầu chống replay nâng cao, cân nhắc **mTLS/DPoP sender-constrained token** và thực hiện đầy đủ bước kiểm tra bằng chứng người gửi; chỉ introspection `active: true` không xác nhận người gọi sở hữu khóa.

### Tránh nhầm token và Authorization Server

Trong hệ thống nhiều AS hoặc nhiều tenant, cùng một chuỗi token không được mặc định tra ở AS bất kỳ hay chấp nhận kết quả không rõ nguồn. RS phải biết các issuer được tin, cấu hình introspection tương ứng, tenant/audience được phép và hợp đồng trường dữ liệu.

Đừng nhầm **access token** với **refresh token** hoặc **ID token**: RS chỉ chấp nhận đúng loại token dành cho API của mình. `token_type_hint=access_token` là gợi ý cho AS, **không thay** bước kiểm tra loại token và quyền của token ở AS/RS.

## 9. Kiểm thử theo tình huống thực tế

Hãy giả định `orders-api` yêu cầu token đang active, audience `orders-api` và scope `orders:read` để cho phép GET `/orders/42`. Danh sách kiểm thử tiêu biểu:

| Tình huống | Kết quả introspection | Kỳ vọng từ RS |
|---|---|---|
| Token được phát hành, còn hạn, scope/audience đúng. | `active: true`, đủ metadata. | Tiếp tục kiểm quyền trên đơn hàng 42; trả dữ liệu nếu được phép. |
| Token không tồn tại hoặc bị thu hồi. | `active: false`. | Từ chối, thường 401. |
| Token đã hết hạn. | Thông thường `active: false`. | Từ chối; không dùng cache active cũ. |
| Token còn active nhưng chỉ dành cho `payments-api`. | `active: true`, `aud=["payments-api"]`. | Từ chối dùng token sai audience. |
| Token active, đúng audience nhưng chỉ có `orders:write`. | `active: true`, `scope="orders:write"`. | Không cho phép thao tác đòi `orders:read`, thường 403. |
| Token active và đủ scope nhưng người dùng không thuộc đơn vị sở hữu đơn hàng. | `active: true`. | Từ chối theo quyền nghiệp vụ, thường 403. |
| AS trả HTTP 200 với `"active": "true"`. | JSON sai kiểu Boolean. | Không chấp nhận; ghi lỗi hợp đồng dữ liệu. |
| AS timeout, không có cache hợp lệ. | Không có bằng chứng trạng thái. | Không cấp quyền; xử lý lỗi phụ thuộc. |
| AS vừa thu hồi token nhưng cache active còn 15 giây. | Cache cũ vẫn hợp lệ theo TTL đã thiết kế. | Có thể tiếp tục chấp nhận trong cửa sổ này; cần kiểm thử SLA thu hồi. |

### Câu hỏi tự kiểm tra

**1. Nếu introspection trả HTTP 200, RS có thể coi token hợp lệ ngay không?**  
Không. Phải parse JSON, kiểm `active` là Boolean `true` và thực hiện các bước kiểm tra quyền còn lại.

**2. Vì sao `active: true` vẫn có thể dẫn đến HTTP 403?**  
Vì token có thể thiếu scope hoặc chủ thể không có quyền trên tài nguyên cụ thể.

**3. AS trả 401 khi RS gọi introspection có nghĩa access token của người dùng sai không?**  
Không nhất thiết. 401 từ AS có thể là lỗi xác thực RS với introspection endpoint.

**4. Caching active trong 60 giây có bảo đảm thu hồi tức thời không?**  
Không. RS có thể tiếp tục dựa vào kết quả cũ trong khoảng TTL, trừ khi có cơ chế invalidation đáng tin.

**5. Nếu kết quả introspection thiếu `aud`, RS có thể mặc định token dành cho mình không?**  
Không. Nếu hợp đồng yêu cầu audience, RS phải từ chối và sửa hợp đồng hoặc triển khai một ràng buộc tương đương có thể kiểm chứng.

## 10. Ghi nhớ

- **`active` là Boolean từ Authorization Server** theo RFC 7662, thể hiện AS có công nhận token đang hoạt động cho bên introspect hay không.
- Với opaque access token, **RS không suy ra active từ chuỗi token** mà xác minh qua introspection hoặc nguồn trạng thái có thẩm quyền đã được bảo vệ.
- **`active: true` là điều kiện cần**; RS vẫn kiểm audience, scope, hạn token, loại token, ràng buộc người gửi và quyền nghiệp vụ theo yêu cầu.
- **`active: false` khác với timeout, HTTP lỗi hoặc JSON sai schema**. Không biến sự cố xác minh thành một quyết định cho phép.
- **Caching là đánh đổi giữa hiệu năng và độ mới của trạng thái**. TTL cache phải giới hạn bởi chính sách và hạn token; thu hồi nhanh cần kiểm tra mới hoặc invalidation phù hợp.
- **Fail closed, bảo vệ token và endpoint introspection, cùng giám sát vận hành** là nền tảng để xác minh opaque token an toàn trong hệ thống phân tán.

### Tài liệu tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
