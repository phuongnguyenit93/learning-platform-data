# Access token opaque

## 1. Access token opaque là gì?

Trong OAuth 2.0, **access token** là thông tin mà client sử dụng để yêu cầu truy cập tài nguyên được bảo vệ tại **Resource Server** (ví dụ: API đơn hàng). **Opaque access token** là access token mà bên nhận **không thể tự giải mã hoặc suy ra đáng tin cậy** danh tính, quyền hạn và thời hạn chỉ bằng cách đọc chuỗi token.

Ví dụ minh họa (đã rút gọn, không phải token hợp lệ):

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer T9x7n_3KdR...mQ
~~~

Chuỗi ký tự trong header `Authorization` chỉ đóng vai trò **bằng chứng về quyền truy cập**. Resource Server không được suy luận rằng token hợp lệ vì nó có độ dài đúng, có tiền tố quen thuộc hoặc từng dùng thành công trước đó.

Điểm cốt lõi:

- **Opaque nói về khả năng diễn giải token tại bên nhận**, không bắt buộc một định dạng byte duy nhất. Cách triển khai phổ biến là chuỗi ngẫu nhiên đóng vai trò **reference/handle** trỏ tới bản ghi do Authorization Server quản lý.
- Token opaque không nhất thiết được **mã hóa**. Một chuỗi ngẫu nhiên khó đoán không có payload để người nhận giải mã; dữ liệu về token nằm ở nơi phát hành hoặc trong cơ chế kiểm tra do nơi phát hành kiểm soát.
- Opaque cũng không đồng nghĩa với bearer. Trong ví dụ này token được sử dụng theo **Bearer scheme**: ai sở hữu token có thể trình nó, trừ khi hệ thống còn ràng buộc token với bên gửi (như mTLS/DPoP).
- Access token phục vụ **truy cập API**; nó không thay thế ID token dùng cho đăng nhập, cũng không phải refresh token dùng để xin access token mới.

Mục tiêu của bài là hiểu cách access token opaque được tạo, sử dụng, kiểm tra, thu hồi và vận hành an toàn. Đây là nền tảng để phân biệt opaque token với JWT trong một kiến trúc OAuth 2.0.

## 2. Các thành phần và luồng truy cập

| Thành phần | Vai trò |
| --- | --- |
| **Client** | Ứng dụng web, mobile hoặc dịch vụ gọi API; lấy access token qua một grant OAuth 2.0 phù hợp. |
| **Authorization Server (AS)** | Xác thực/ủy quyền, phát hành token, quản lý trạng thái, cung cấp endpoint introspection và có thể cung cấp endpoint thu hồi. |
| **Resource Server (RS)** | API nhận access token, xác minh hiệu lực, kiểm tra scope/audience và quyết định cho phép thao tác. |
| **Introspection endpoint** | Endpoint bảo vệ tại AS để RS hỏi về trạng thái và metadata của token, theo RFC 7662. |

Ví dụ: người dùng đồng ý cho ứng dụng quản lý đơn hàng xem đơn của mình. Client lấy token có scope `orders.read` và audience hướng tới Orders API. Khi client gọi `GET /api/orders/123`, Orders API cần xác minh token và quyền truy cập đơn hàng 123.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API / Resource Server
    C->>AS: Xin access token theo OAuth 2.0 grant
    AS->>AS: Ghi trạng thái, scope, audience, hạn dùng
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Bearer token
    RS->>AS: POST /introspect (token + xác thực RS)
    AS-->>RS: active, scope, aud, exp, sub, ...
    RS->>RS: Kiểm tra token, quyền API, quyền trên đơn hàng
    RS-->>C: 200 / 401 / 403
~~~

**Không nhất thiết phải gọi introspection trên mọi request.** Resource Server có thể dùng cache ngắn hạn sau khi nhận được kết quả đáng tin cậy. Khi có cache, quyết định về hiệu lực token có thể chậm cập nhật so với trạng thái vừa bị thu hồi tại Authorization Server.

## 3. Token được phát hành và lưu như thế nào?

Một triển khai phổ biến thực hiện các bước sau:

1. Authorization Server nhận yêu cầu cấp quyền hợp lệ, xác định client, chủ thể (nếu có), scope được chấp thuận, audience, thời điểm phát hành và hết hạn.
2. AS tạo token bằng **bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG)**. Ví dụ 32 byte ngẫu nhiên tương đương khoảng 256 bit entropy trước khi mã hóa Base64url.
3. AS lưu metadata cùng chỉ mục để tra cứu token. Một thiết kế tốt là lưu **digest/HMAC của token**, hạn chế lưu nguyên token tại cơ sở dữ liệu.
4. AS trả chuỗi token cho client qua HTTPS. Client gửi chuỗi đó đến RS trong `Authorization: Bearer ...`.

Mô hình dữ liệu nội bộ minh họa:

~~~text
token_handle  = BASE64URL(CSPRNG(32 bytes))
token_index   = HMAC-SHA256(server_lookup_key, token_handle)

token_store[token_index] = {
    client_id: "shop-web",
    subject: "user-42",
    scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: ...,
    expires_at: ...,
    revoked: false
}
~~~

Đây là **mã giả**, không phải hợp đồng định dạng của OAuth 2.0. Hệ thống thực tế cần quản lý khóa HMAC, đồng bộ dữ liệu giữa các node và xác định rõ quy tắc scope/audience theo hợp đồng với Resource Server. Không dùng giá trị dự đoán được như mã người dùng tăng dần hoặc timestamp làm token; không đặt thông tin cá nhân vào chính token chỉ để tiện truy vấn.

Với grant **authorization code + PKCE**, client nhận access token sau khi hoàn tất luồng ủy quyền. Với **client credentials**, `sub` có thể đại diện cho một dịch vụ/client thay vì một người dùng. Vì thế **không được mặc định mọi access token đều gắn với người dùng**.

## 4. Resource Server kiểm tra qua introspection

Theo **RFC 7662**, Resource Server gọi một endpoint đã cấu hình và được tin cậy của Authorization Server. Đây là giao tiếp **server-to-server qua HTTPS**; thông thường endpoint yêu cầu RS tự xác thực bằng client credentials hoặc cơ chế được AS chấp nhận.

Yêu cầu minh họa (giá trị xác thực và token đều là placeholder):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Trường `token_type_hint` là **gợi ý tùy chọn**, không chứng minh token hợp lệ. RS không nên lấy token từ tham số URL của API hoặc để trình duyệt gọi endpoint introspection bằng bí mật của Resource Server.

Ví dụ phản hồi tích cực:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

Các giá trị `iat` và `exp` ở ví dụ là **Unix timestamp tính bằng giây**. Trong RFC 7662, `active` là trường Boolean cốt lõi; nhiều trường còn lại là tùy chọn và chỉ xuất hiện khi AS có thể cung cấp, theo chính sách tiết lộ thông tin. `scope` là chuỗi các scope **cách nhau bằng dấu cách** khi có nhiều scope, ví dụ `"orders.read orders.write"`. `aud` có thể là chuỗi hoặc mảng chuỗi.

Token không hoạt động hoặc không được phép tiết lộ thường nhận phản hồi:

~~~json
{
  "active": false
}
~~~

`active: false` có thể có nhiều nguyên nhân: token không tồn tại, hết hạn, bị thu hồi hoặc không hợp lệ đối với ngữ cảnh truy vấn. Không nên đưa thông tin chẩn đoán nội bộ về token ra client.

**HTTP 200 từ introspection endpoint không đồng nghĩa token hợp lệ.** HTTP 200 chỉ báo yêu cầu introspection đã được xử lý; RS vẫn phải kiểm tra trường `active`. Nếu gọi endpoint lỗi mạng, timeout, 5xx hoặc phản hồi không xác thực được, đó là **lỗi xác minh**, không phải câu trả lời `active: false`.

### Những điều kiện Resource Server cần quyết định

Resource Server chỉ nên cho phép request khi đồng thời đáp ứng các điều kiện áp dụng:

1. **Nguồn tin cậy:** phản hồi đến từ AS/introspection endpoint đã cấu hình, kết nối bảo vệ và RS được phép truy vấn; không lấy URL introspection từ token hay tham số client cung cấp.
2. **Hiệu lực:** `active === true`; nếu có `exp`, `nbf` hoặc dữ liệu thời gian tương đương thì áp dụng quy tắc thời gian và độ lệch đồng hồ hợp lý. Không tự bỏ qua một giới hạn hết hạn được cung cấp.
3. **Issuer và audience:** token phải thuộc đúng AS được tin cậy và **được cấp cho API đang gọi**. Nếu chính sách API yêu cầu audience mà phản hồi không cung cấp hoặc không khớp, phải từ chối hoặc dùng một cơ chế ràng buộc được cấu hình rõ với AS.
4. **Quyền API:** scope cần thiết phải nằm trong tập scope đã được cấp. Ví dụ, `orders.read` không cấp quyền `orders.write`.
5. **Quyền nghiệp vụ:** kiểm tra chủ thể có được truy cập đúng tài nguyên hay không. Scope `orders.read` không tự động cho phép xem **mọi** đơn hàng.

Ví dụ mã giả kiểm tra tại RS:

~~~text
result = introspect_or_get_fresh_cache(token)

if result is unavailable_or_untrusted:
    return 503  # tạm thời không xác minh được
if result.active != true or token_has_expired(result):
    return 401  # token thiếu, không hợp lệ hoặc hết hạn
if not issuer_and_audience_match_policy(result):
    return 401  # token không được chấp nhận tại API này
if "orders.read" not in parse_scopes(result.scope):
    return 403  # token hợp lệ nhưng thiếu scope
if not may_view_order(result.sub, order_id):
    return 403  # thiếu quyền trên tài nguyên cụ thể

return 200
~~~

HTTP `401 Unauthorized` thường dành cho thông tin xác thực thiếu/không hợp lệ và có thể đi kèm `WWW-Authenticate: Bearer`; `403 Forbidden` dành cho token đã được chấp nhận nhưng không đủ quyền. Với lỗi AS tạm thời, `503 Service Unavailable` hoặc mã lỗi hạ tầng phù hợp tránh đánh đồng sự cố xác minh với token sai.

## 5. Phân biệt opaque access token và JWT access token

| Khía cạnh | Opaque access token (triển khai reference phổ biến) | JWT access token (có chữ ký, tự chứa claim) |
| --- | --- | --- |
| Dạng biểu diễn | Chuỗi khó đoán, không có claim để RS tự đọc | Có header, payload và chữ ký; payload thường đọc được sau khi Base64url-decode |
| Kiểm tra tại RS | Thường gọi AS/introspection hoặc cache kết quả | Thường xác minh chữ ký bằng khóa tin cậy, sau đó kiểm tra `exp`, `iss`, `aud`, scope và các claim liên quan |
| Phụ thuộc mạng trên mỗi lần kiểm tra | Có nếu không cache | Không nhất thiết, khi khóa xác minh đã sẵn có |
| Thu hồi trước thời hạn | AS đổi trạng thái, RS thấy khi introspection/cache được cập nhật | Khó thấy ngay nếu RS chỉ xác minh JWT offline; có thể bổ sung danh sách chặn, introspection hoặc token ngắn hạn |
| Metadata lộ cho client/đường trung gian | Ít thông tin có thể đọc trực tiếp từ chuỗi token | Payload có thể đọc được, dù chữ ký ngăn sửa trái phép |
| Chi phí vận hành | Phụ thuộc endpoint/DB, độ trễ, HA và cache | Cần phân phối/luân chuyển khóa ký, kiểm tra claim chuẩn xác và xử lý thu hồi |

**JWT không mặc nhiên an toàn hơn hoặc kém hơn opaque.** JWT vẫn có thể được introspect; opaque có thể dùng cách kiểm tra riêng ngoài RFC 7662. Sự khác nhau quan trọng là **Resource Server có thể tự xác minh từ nội dung token hay cần một nguồn trạng thái bên ngoài**.

Chọn opaque khi tổ chức muốn kiểm soát trạng thái tập trung, không muốn đưa claim vào access token và chấp nhận vận hành một dịch vụ xác minh có độ sẵn sàng cao. Với hệ thống có lưu lượng API lớn hoặc nhiều vùng mạng, cần lượng hóa chi phí introspection và độ trễ trước khi chọn.

## 6. Scope, audience và quyền trên dữ liệu

Ba khái niệm dễ bị trộn lẫn:

| Yếu tố | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| **Scope** | Token được phép thực hiện nhóm thao tác nào? | `orders.read`, `orders.write` |
| **Audience (aud)** | Token được phát hành **cho Resource Server nào**? | `https://api.example.com/orders` |
| **Quyền nghiệp vụ** | Chủ thể được thao tác trên bản ghi cụ thể nào? | Người dùng 42 chỉ xem đơn của chính họ |

Giả sử token A có `scope="orders.read"` và `aud=["https://api.example.com/orders"]`. Orders API có thể chấp nhận token A để **xem** đơn hàng khi chủ thể có quyền. Payments API không được chấp nhận token A chỉ vì nó được cùng AS phát hành; audience của token không dành cho Payments API.

Không suy ra quyền từ tên client hay từ `sub` đơn lẻ; không xem sự hiện diện của `scope` là đủ khi chưa kiểm tra audience. Nếu các API chia sẻ chung endpoint introspection, mỗi RS vẫn phải thực thi **chính sách chấp nhận token riêng của nó**.

## 7. Thời hạn, thu hồi và hiệu lực thực tế

Một opaque access token thường chuyển qua các trạng thái nghiệp vụ:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Phát hành hợp lệ
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: Thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
~~~

- **Hết hạn:** AS lưu `expires_at` hoặc quy tắc tương đương; token đã hết hạn trả `active: false`.
- **Thu hồi:** AS vô hiệu hóa token (ví dụ người dùng đăng xuất tất cả thiết bị, quản trị viên chặn phiên, client bị lộ bí mật). RFC 7009 định nghĩa token revocation endpoint, nhưng khả năng thu hồi access token phụ thuộc hỗ trợ và chính sách của AS.
- **Cấp lại:** client có thể dùng refresh token nếu được cấp và còn hợp lệ để lấy **access token mới**. Thu hồi access token không đồng nghĩa thu hồi mọi refresh token hoặc mọi phiên liên quan; chính sách phải quy định rõ.
- **Token bị lộ:** với Bearer token, người lấy được chuỗi token có thể sử dụng trong thời gian nó còn được chấp nhận. Giảm thời hạn sống, bảo vệ truyền/lưu trữ và cân nhắc sender-constrained token giúp giảm rủi ro.

**Thu hồi tại AS không đồng nghĩa tất cả RS ngừng chấp nhận ngay lập tức.** Một kết quả introspection `active: true` đã được cache có thể còn được dùng cho đến khi cache hết hạn hoặc được xóa chủ động. Đây là đánh đổi thiết kế cần được nêu bằng một giới hạn độ trễ thu hồi đo được.

## 8. Caching introspection và khả năng chịu lỗi

Nếu mỗi API request đều gọi AS, độ trễ và lưu lượng của endpoint introspection tăng theo số request. Cache ở RS giảm tải nhưng làm giảm độ tươi của trạng thái token.

Ví dụ chính sách cache **minh họa**:

~~~text
max_positive_cache_ttl = 30 giây
clock_safety_margin    = 3 giây

Nếu có exp:
    ttl = max(0, min(30 giây, exp - now - 3 giây))
Nếu không có exp:
    ttl = TTL ngắn theo chính sách AS/RS, hoặc không cache

cache_key = HMAC-SHA256(local_cache_key, token)
cache_value = kết quả introspection + issuer/RS context
~~~

Nếu token chỉ còn 12 giây đến hạn, công thức trên cho cache tối đa **9 giây**; không được cache vượt thời điểm hết hạn token. Các con số 30/3 giây là giả định vận hành, cần chọn theo yêu cầu an ninh, độ lệch đồng hồ, lưu lượng và độ trễ thu hồi cho phép.

Những nguyên tắc quan trọng:

- **Độ tươi:** đặt TTL hữu hạn và ngắn cho kết quả `active: true`. Cache chính sách phân quyền hoặc quyền theo tài nguyên có thể có thời hạn **khác** với cache trạng thái token.
- **Phạm vi cache:** khóa cache nên là digest an toàn của token, kèm thông tin ngữ cảnh nếu AS trả kết quả khác nhau theo danh tính RS/audience. Không dùng chung kết quả xác minh của Orders API để cấp quyền cho Payments API.
- **Kết quả âm:** có thể cache `active: false` rất ngắn nếu phù hợp với AS, tránh chặn nhầm token vừa được phát hành do độ trễ đồng bộ. Không cache lỗi timeout/5xx như kết quả `active: false`.
- **Bảo mật:** giới hạn quyền truy cập cache; không ghi token thô, client secret hay toàn bộ phản hồi introspection có thông tin nhạy cảm vào log.
- **Tải đột biến:** dùng connection pooling, timeout có giới hạn, giới hạn số request đồng thời, cache và coalescing cho các lần introspect trùng token để tránh dồn tải lên AS.
- **Thu hồi khẩn cấp:** nếu yêu cầu vô hiệu hóa rất nhanh, xem xét cơ chế xóa cache, sự kiện thu hồi hoặc TTL thấp hơn. Cần tính cả thời gian lan truyền giữa các node và vùng mạng.

### Khi introspection thất bại

| Tình huống | Hành vi an toàn |
| --- | --- |
| AS trả `active: false` | Từ chối token, thường trả 401. |
| AS trả `active: true`, đủ audience/scope/quyền | Tiếp tục xử lý request; có thể cache theo TTL đã giới hạn. |
| AS không phản hồi, timeout, TLS lỗi hoặc phản hồi bất thường; **không có cache còn hiệu lực** | **Fail closed:** không cấp quyền dựa trên suy đoán; trả lỗi hạ tầng phù hợp, ví dụ 503. |
| AS lỗi nhưng **còn cache hợp lệ, chưa hết TTL** | Có thể dùng cache theo chính sách đã phê duyệt, vẫn kiểm tra hạn dùng token và quyền nghiệp vụ. |
| Cache đã hết TTL trong khi AS tiếp tục lỗi | Từ chối cấp quyền; không âm thầm kéo dài TTL nếu chính sách yêu cầu trạng thái thu hồi mới. |

Để vận hành bền vững, AS/introspection endpoint cần dự phòng, giám sát latency và tỷ lệ lỗi, timeout/retry có giới hạn và circuit breaker. Retry vô hạn có thể khuếch đại sự cố. Chỉ báo `active` và thời gian còn lại đến `exp` không thay thế các kiểm tra scope/audience.

## 9. Ví dụ tích hợp: Spring Security Resource Server

Với Spring Boot/Spring Security hỗ trợ opaque token, RS có thể cấu hình endpoint introspection và thông tin xác thực của chính RS. Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${INTROSPECTION_CLIENT_ID}
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

Các biến môi trường được cung cấp bởi nơi quản lý secret; không commit client secret thật vào source code. Ứng dụng cần dependency Resource Server tương ứng với phiên bản Spring Boot đang sử dụng.

Ví dụ quy định scope cho endpoint:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

Trong cấu hình phổ biến, Spring chuyển scope hợp lệ thành authority có tiền tố `SCOPE_`. **Đoạn code chỉ minh họa kiểm tra scope.** Triển khai thực tế còn phải ràng buộc `iss`/`aud` theo hợp đồng token, kiểm tra chủ sở hữu đơn hàng ở tầng nghiệp vụ và kiểm tra cấu hình bảo mật của ứng dụng. Không giả định framework tự thực thi mọi chính sách audience hoặc quyền dữ liệu chỉ từ cấu hình introspection.

Ví dụ minh họa kết quả:

| Request | Kết quả kỳ vọng |
| --- | --- |
| GET đơn hàng với token `active: false` | 401 |
| GET đơn hàng với token hợp lệ nhưng thiếu `orders.read` | 403 |
| GET đơn hàng với `orders.read` nhưng audience là Payments API | 401 theo chính sách token của Orders API |
| GET đơn hàng với token đúng audience/scope nhưng đơn thuộc người khác | 403 hoặc đáp ứng che giấu tài nguyên theo chính sách ứng dụng |
| GET đơn hàng với token hợp lệ, đúng audience/scope và có quyền trên đơn | 200 |

## 10. Những lỗi thiết kế thường gặp

1. **Dùng opaque token như JWT:** cố tách chuỗi theo dấu chấm rồi đọc claim. Chuỗi opaque không có hợp đồng cấu trúc để RS diễn giải.
2. **Chỉ kiểm tra `active`:** bỏ qua audience, scope và phân quyền trên dữ liệu khiến token của API khác hoặc người dùng khác có thể bị chấp nhận sai.
3. **Đặt bí mật introspection ở frontend:** client secret của RS chỉ thuộc về dịch vụ đáng tin cậy; ứng dụng chạy trong browser/mobile không thể giữ bí mật lâu dài.
4. **Tin vào HTTP 200 của introspection:** `{"active": false}` vẫn có thể được trả với HTTP 200; phải đọc nội dung xác minh.
5. **Cache đến vô hạn:** biến một token đã thu hồi thành quyền truy cập còn hiệu lực; TTL phải có giới hạn và phải tính tới `exp`.
6. **Fail open khi AS lỗi:** bỏ qua xác minh để giữ API hoạt động làm mất tác dụng của cơ chế bảo vệ.
7. **Log toàn bộ bearer token:** token là thông tin có thể được dùng để truy cập tài nguyên; chỉ ghi mã truy vết và thông tin đã che/mã hóa thích hợp.
8. **Dùng token để suy ra danh tính đăng nhập:** access token dành cho API; khi cần bằng chứng danh tính cho client, sử dụng cơ chế phù hợp với OpenID Connect.

## 11. Kết nối các quyết định thiết kế

Trong hệ thống có Orders API, Payments API và Authorization Server, một chính sách nhất quán có thể là: phát hành opaque access token ngẫu nhiên có audience riêng cho từng API; đặt thời hạn sống ngắn; RS xác thực với introspection endpoint qua HTTPS; kiểm tra `active`, audience, scope và quyền nghiệp vụ; cache kết quả tối đa một khoảng ngắn không vượt `exp`; khi không còn cách xác minh đáng tin cậy thì tạm từ chối request; giám sát lỗi/độ trễ introspection và độ trễ thu hồi.

Chính sách đó tạo ra một ranh giới tin cậy rõ ràng: **Authorization Server quyết định token còn hiệu lực và những quyền đã cấp; Resource Server quyết định quyền đó có đủ để thực hiện thao tác cụ thể trên tài nguyên của mình hay không.**

### Tài liệu chuẩn để tra cứu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò và luồng cấp access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền bearer token, các lỗi 401/403 liên quan.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): yêu cầu, phản hồi `active`, bảo vệ endpoint và các lưu ý caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): giao thức thu hồi token.
