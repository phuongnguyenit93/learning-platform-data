# Bài toán opaque token giải quyết

**Chương:** Tổng quan opaque token  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, một **access token** là bằng chứng cho phép ứng dụng gọi một tài nguyên được bảo vệ theo phạm vi đã được cấp. Tuy nhiên, khi API nhận token, nó phải trả lời những câu hỏi khó hơn việc kiểm tra xem một chuỗi có đúng định dạng hay không: token còn hiệu lực không, thuộc về ai, được cấp cho API nào, được phép làm gì và đã bị thu hồi chưa?

**Opaque access token** giải quyết bài toán này bằng cách để **Authorization Server** nắm giữ thông tin và quyết định về token, còn **Resource Server** tra cứu trạng thái của token qua một cơ chế đáng tin cậy, phổ biến là **OAuth 2.0 Token Introspection**. Bài học đặt cơ chế đó trong bức tranh thiết kế bảo mật: so sánh với JWT, kiểm soát `scope` và `audience`, xử lý thời hạn và thu hồi, cân nhắc caching và khả năng chịu lỗi.

## 1. Bài toán gốc: API cần kiểm tra *hiệu lực hiện tại*

Giả sử một nhân viên đã đăng nhập ứng dụng quản lý đơn hàng. Ứng dụng có access token để gọi API `orders-api`. Sau đó tài khoản của nhân viên bị khóa vì nghỉ việc, nhưng token được cấp trước đó vẫn còn thời hạn.

API phải quyết định có cho phép yêu cầu tiếp theo hay không. Chỉ biết rằng token **đã từng được cấp hợp lệ** là chưa đủ: chính sách hiện tại có thể đã thay đổi.

Một Resource Server cần ít nhất bốn nhóm thông tin:

1. **Tính hợp lệ:** token có tồn tại, còn trong thời hạn và chưa bị vô hiệu hóa không?
2. **Đúng đối tượng sử dụng:** token có dành cho `orders-api` hay được cấp để gọi dịch vụ khác?
3. **Đủ quyền:** token có phạm vi `orders:read` để đọc đơn hàng, hay chỉ có quyền ở API khác?
4. **Quyền trên tài nguyên cụ thể:** người dùng có thật sự được xem *đơn hàng này* theo quy tắc nghiệp vụ hiện tại không?

Opaque token giúp Resource Server có một điểm hỏi tin cậy để giải quyết ba câu hỏi đầu, và cung cấp danh tính/ngữ cảnh cần thiết để API tiếp tục kiểm tra câu hỏi thứ tư. **Introspection không thay thế kiểm tra quyền ở tầng nghiệp vụ.**

### Opaque có nghĩa là gì?

`Opaque` nghĩa là **bên nhận chuỗi token không thể suy ra các claims có ý nghĩa từ chính chuỗi đó**. Một opaque access token điển hình là giá trị ngẫu nhiên khó đoán, đóng vai trò như **mã tham chiếu** đến bản ghi hoặc trạng thái ủy quyền do Authorization Server quản lý.

Ví dụ minh họa:

```text
Access token: 0aqF7nKpM4xW2rV9...
```

Đây không phải một JSON có thể giải mã để lấy `sub`, `scope` hay `exp`. Resource Server cần hỏi hệ thống có thẩm quyền xác nhận ý nghĩa và trạng thái của chuỗi. Cách lưu trữ phía sau có thể là cơ sở dữ liệu, kho phân tán hoặc cách triển khai khác; **opaque không bắt buộc một kiến trúc lưu trữ cụ thể**.

OAuth 2.0 cũng không bắt buộc mọi access token phải là opaque. Một access token có thể là JWT hoặc định dạng khác. Trong bài này, "opaque token" chỉ loại **access token tham chiếu**, không tự chứa thông tin để Resource Server xác minh hoàn toàn độc lập.

## 2. Những vấn đề opaque token giúp giải quyết

### 2.1. Thu hồi và thay đổi trạng thái sau khi phát hành

Với token tự chứa như JWT, Resource Server thường kiểm chữ ký và các claims sẵn có. Nếu JWT còn hạn và không có cơ chế kiểm tra trạng thái bổ sung, API có thể tiếp tục chấp nhận token ngay cả khi người dùng đã bị khóa.

Với opaque token, Authorization Server có thể đánh dấu token không còn `active` hoặc xóa bản ghi hiệu lực. Lần introspection tiếp theo trả về `active: false` và API từ chối truy cập.

Điều này hữu ích cho đăng xuất bắt buộc, sự cố lộ token, thu hồi quyền truy cập đối tác, khóa tài khoản hoặc chấm dứt phiên. Nhưng **khả năng thu hồi gần như tức thời chỉ đúng khi Resource Server kiểm tra trạng thái đủ mới**. Nếu API cache kết quả introspection, nó có thể tiếp tục tin vào kết quả cũ cho tới khi cache hết hạn hoặc bị vô hiệu hóa.

Ngoài ra, việc thay đổi vai trò trong cơ sở dữ liệu không tự động khiến token mất quyền. Authorization Server cần được thiết kế để đánh giá chính sách mới, cập nhật trạng thái, hoặc thu hồi token bị ảnh hưởng.

### 2.2. Giữ thông tin token ở phía hệ thống cấp quyền

JWT ký số thông dụng chứa header và payload được **biểu diễn bằng Base64URL**, nên payload thường **đọc được** bởi người giữ token, dù không thể sửa hợp lệ nếu không có khóa ký. Không nên đặt dữ liệu bí mật vào payload chỉ vì JWT đã được ký.

Opaque token không mang claims có thể đọc trực tiếp trong chuỗi trao cho client. Authorization Server chỉ tiết lộ thông tin cần thiết cho Resource Server đã được xác thực thông qua introspection. Nhờ đó, hệ thống có thêm quyền kiểm soát việc dịch vụ nào được biết danh tính, phạm vi quyền và các thuộc tính của token.

Tuy nhiên, **opaque không phải mã hóa đầu cuối** và không bảo vệ một bearer token đã bị đánh cắp. Ai nắm được bearer token vẫn có thể dùng nó trong phạm vi token còn hiệu lực nếu không áp dụng thêm cơ chế ràng buộc người gửi như mTLS hoặc DPoP.

### 2.3. Tập trung chính sách xác thực giữa nhiều API

Trong hệ thống có `orders-api`, `payments-api` và `reports-api`, mỗi API không cần hiểu cách nội bộ Authorization Server tạo, lưu hay thu hồi opaque token. Các API dùng một hợp đồng introspection đã thống nhất để nhận trạng thái và metadata.

Điều này giảm nguy cơ từng API tự giải thích token khác nhau, đồng thời giúp quản trị việc cấp quyền theo `audience` và `scope`. Đổi lại, tầng xác thực của API phụ thuộc vào tính đúng đắn và độ sẵn sàng của hệ thống tra cứu token.

### 2.4. Giảm thời gian tồn tại của quyết định cũ

Một quyết định ủy quyền tại thời điểm cấp token có thể trở nên lỗi thời. Introspection cho Authorization Server cơ hội đánh giá tình trạng hiện tại trước khi Resource Server cho phép yêu cầu.

Khả năng này đặc biệt hữu ích với quyền nhạy cảm hoặc tài khoản thay đổi trạng thái thường xuyên. Dù vậy, mức độ "hiện tại" phụ thuộc vào cách Authorization Server tính trường `active`, cách cập nhật chính sách và cách Resource Server cache phản hồi.

## 3. Introspection vận hành như thế nào?

Các thành phần chính:

| Thành phần | Trách nhiệm |
|---|---|
| **Client** | Xin access token theo luồng OAuth 2.0 phù hợp, sau đó gửi token khi gọi API. |
| **Authorization Server (AS)** | Phát hành token; quản lý thời hạn, trạng thái, phạm vi và thông tin ủy quyền; cung cấp introspection endpoint. |
| **Resource Server (RS)** | Bảo vệ tài nguyên; xác minh token và áp dụng kiểm tra quyền trước khi xử lý yêu cầu. |
| **Introspection endpoint** | Nhận token từ bên được phép hỏi và trả về trạng thái cùng metadata thích hợp. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Xin cấp access token theo OAuth 2.0
    AS-->>C: Opaque access token
    C->>RS: GET /orders + Authorization: Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, scope, aud, exp, sub...
    alt Token còn hiệu lực, đúng audience, đủ quyền
        RS->>RS: Kiểm tra quyền trên đơn hàng
        RS-->>C: 200 OK nếu được phép
    else Token không hợp lệ hoặc không đủ quyền
        RS-->>C: 401 hoặc 403
    end
```

### Ví dụ trao đổi theo RFC 7662

Client gọi API với token:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer 0aqF7nKpM4xW2rV9
```

Resource Server gửi token đến introspection endpoint **qua HTTPS** và **xác thực chính nó** theo cấu hình của Authorization Server:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=0aqF7nKpM4xW2rV9&token_type_hint=access_token
```

Địa chỉ endpoint, phương thức xác thực và chính sách truy cập được cấu hình giữa AS và RS; `token_type_hint` chỉ là **gợi ý**, không quyết định token có hợp lệ hay không. Giá trị trong ví dụ hoàn toàn giả lập.

Khi token đang hoạt động, AS có thể phản hồi:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "web-shop",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

`exp` biểu diễn thời điểm hết hạn dưới dạng số giây từ Unix epoch. Các trường ngoài `active` phụ thuộc vào AS và hợp đồng đã thống nhất; đừng giả định phản hồi nào cũng có đủ `sub`, `aud` hoặc `scope`.

Khi token hết hạn, bị thu hồi hoặc không được AS công nhận là đang hoạt động, phản hồi có thể là:

```json
{
  "active": false
}
```

**Không có `active: true` thì không được cấp quyền.** Thông tin về token không hoạt động thường phải được tối giản để tránh tiết lộ tình trạng tài khoản hoặc token cho bên không nên biết.

Phân biệt **kết quả `active: false` của token** với **lỗi HTTP do introspection endpoint trả về** (ví dụ RS xác thực sai, timeout hoặc AS gặp sự cố). Lỗi gọi introspection không cho phép suy ra token hợp lệ hay không; RS cần xử lý như lỗi xác minh và áp dụng chính sách fail closed.

### Resource Server phải xác minh thêm điều gì?

Introspection không đồng nghĩa với việc API được phép chấp nhận mọi token có `active: true`. Cần áp dụng chính sách của *chính API*:

1. **Trạng thái:** chỉ chấp nhận `active === true`; xử lý `exp` và `nbf` nếu được cung cấp, bao gồm dung sai lệch đồng hồ có kiểm soát.
2. **Audience:** chỉ chấp nhận token được cấp cho `orders-api` theo hợp đồng với AS; token cho `payments-api` không được dùng chéo. Nếu chính sách yêu cầu `aud` mà phản hồi thiếu trường này, từ chối.
3. **Scope:** kiểm tra `orders:read` cho thao tác đọc, `orders:write` cho thao tác sửa, theo quy tắc của endpoint. Scope là giới hạn ủy quyền đã cấp, không tự động chứng minh người dùng có quyền trên mọi bản ghi.
4. **Ngữ cảnh nghiệp vụ:** sau xác thực, kiểm tra người dùng có thuộc tổ chức sở hữu đơn hàng, đơn hàng có bị khóa, tài khoản có bị đình chỉ, v.v.
5. **Thông tin nguồn:** chỉ tin kết quả từ introspection endpoint được cấu hình, qua kết nối bảo vệ phù hợp; không tin claims do client tự gửi kèm.

Thông thường, **401 Unauthorized** dành cho trường hợp thiếu hoặc không chấp nhận được thông tin xác thực; **403 Forbidden** dành cho trường hợp token hợp lệ nhưng không đủ quyền. Với bearer token, API nên dùng `WWW-Authenticate` theo quy tắc liên quan trong RFC 6750, tránh tiết lộ chi tiết nội bộ không cần thiết.

## 4. Opaque token và JWT giải quyết bài toán theo hai cách khác nhau

| Tiêu chí | Opaque access token (tham chiếu) | JWT access token tự chứa |
|---|---|---|
| Nội dung chuỗi | Không cho bên nhận đọc được claims có ý nghĩa. | Payload JWT ký số thường đọc được; độ tin cậy đến từ kiểm tra chữ ký. |
| Nguồn quyết định về token | AS hoặc kho trạng thái được ủy quyền, thường thông qua introspection. | Claims đã ký trong JWT, sau khi RS xác thực chữ ký và các ràng buộc. |
| Kiểm tra mỗi yêu cầu | Thường cần tra cứu, có thể dùng cache an toàn. | Thường kiểm tra cục bộ bằng chữ ký, `iss`, `aud`, `exp`... |
| Thu hồi trước hạn | AS có thể làm token `inactive`; hiệu lực tại RS phụ thuộc độ mới của kết quả tra cứu. | Không tự nhận biết thu hồi chỉ bằng chữ ký; muốn thu hồi sớm cần kiểm tra trạng thái bổ sung hoặc TTL ngắn. |
| Thông tin lộ cho bên giữ token | Không đọc trực tiếp được claims từ chuỗi token. | Có thể đọc payload JWT ký số; ký không đồng nghĩa mã hóa. |
| Chi phí vận hành | Gây tải, độ trễ và phụ thuộc tính sẵn sàng của kênh introspection. | Giảm việc gọi AS cho mỗi request; cần quản lý khóa/JWKS, kiểm tra claims và xử lý xoay khóa đúng cách. |
| Nguy cơ thiết kế | Fail-open, cache quá lâu, AS thành nút nghẽn, token bị lộ. | Dùng sai thuật toán/khóa, bỏ qua audience, chấp nhận token đã thu hồi, token bị lộ. |

**Không có loại nào tự động "an toàn hơn" trong mọi hoàn cảnh.** JWT vẫn có thể được introspect hoặc kết hợp cơ chế thu hồi; opaque token cũng có thể được xác minh qua kho trạng thái nội bộ thay vì một HTTP endpoint từ xa. Điểm khác biệt chính là *nơi lưu trạng thái có thẩm quyền* và *cách RS có được thông tin xác minh*.

Ví dụ: hệ thống cần API xác thực tại chỗ với lưu lượng rất lớn, quyền ít thay đổi có thể phù hợp với JWT thời hạn ngắn. Một hệ thống cần thu hồi nhanh, kiểm soát quyền tập trung có thể phù hợp với opaque token và introspection. Cả hai vẫn cần kiểm tra audience, scope và quyền nghiệp vụ.

## 5. Đổi lấy khả năng thu hồi: caching, độ trễ và tính sẵn sàng

Introspection qua mạng cho phép đánh giá trạng thái mới, nhưng gọi AS ở **mọi** request có thể tăng độ trễ và tạo điểm phụ thuộc. Caching là lựa chọn phổ biến, đồng thời tạo một khoảng thời gian mà quyết định đã cache có thể trở nên cũ.

### Quy tắc cache cần quyết định rõ

- Chỉ cache kết quả đã được AS đáng tin cậy trả về và đã được xử lý hợp lệ. Cache theo **định danh token an toàn**, chẳng hạn khóa băm/HMAC, tránh đưa token gốc vào log, metrics hoặc nơi có thể lộ.
- Với kết quả `active: true`, TTL không được vượt quá thời hạn còn lại của token: `TTL = min(TTL_chính_sách, exp - thời_điểm_hiện_tại)`, nếu có `exp`. Khi thiếu `exp`, dùng chính sách TTL ngắn và nhất quán với hợp đồng AS.
- Cache âm (`active: false`) ngắn hoặc không cache tùy hệ thống; tránh khiến kết quả cũ chi phối các trạng thái mới.
- Với quyền nhạy cảm cần thu hồi gần tức thì, xem xét introspect mỗi request, TTL rất ngắn hoặc cơ chế phát sự kiện vô hiệu hóa cache. Mỗi cách có chi phí và yêu cầu tin cậy riêng.
- Phân biệt **token hợp lệ** với **quyết định nghiệp vụ**: việc cache introspection không có nghĩa được cache mãi quyền xem đơn hàng.

Ví dụ: RS cache `active: true` trong 30 giây. Ngay sau khi ghi cache, AS thu hồi token. Nếu không có tín hiệu xóa cache, RS có thể tiếp tục chấp nhận kết quả đó gần 30 giây nữa. Vì thế, câu "thu hồi ngay" phải đi kèm cam kết về thời gian stale tối đa, kiến trúc cache và cách đồng bộ trạng thái.

### AS không phản hồi thì làm gì?

Giả sử introspection timeout. **Không được diễn giải timeout thành `active: true`.** Chính sách thông thường cho tài nguyên được bảo vệ là **fail closed**: không cấp quyền khi chưa có bằng chứng token đang hợp lệ.

Hệ thống có thể trả **503 Service Unavailable** cho sự cố kiểm tra phụ thuộc tạm thời, hoặc mã lỗi phù hợp với giao thức và cách triển khai; đừng báo nhầm rằng client chắc chắn đã gửi token sai. Cấu hình timeout ngắn, giới hạn concurrency, retry có giới hạn và circuit breaker giúp ngăn sự cố AS lan rộng. Không retry vô hạn vì có thể làm AS quá tải hơn.

Một số hệ thống chọn cho phép sử dụng **kết quả `active` đã cache nhưng vẫn trong TTL và chưa hết hạn token** khi AS tạm mất kết nối. Đây là quyết định rủi ro phải được phê duyệt theo loại tài nguyên; không mở rộng TTL vô hạn hoặc dùng cache đã quá hạn để "giữ dịch vụ hoạt động".

### Mã giả kiểm tra tại Resource Server

```text
introspection = read_valid_cache(token)

if introspection is absent:
    introspection = call_trusted_introspection_endpoint(token)
    if request_failed:
        return 503  # Không cấp quyền khi không xác minh được
    if response_invalid_or_untrusted(introspection):
        return 503
    cache_with_bounded_ttl(token, introspection)

if introspection.active is not true:
    return 401
if token_expired_or_not_yet_valid(introspection):
    return 401
if not audience_matches("orders-api", introspection.aud):
    return 401
if not has_scope("orders:read", introspection.scope):
    return 403
if not business_policy_allows(introspection.sub, requested_order):
    return 403

return 200
```

Mã trên minh họa **thứ tự quyết định**, chưa phải thư viện xác thực hoàn chỉnh. Các triển khai thực tế cần chuẩn hóa cách xử lý trường thiếu, đồng hồ, lỗi mạng, khóa cache, phân loại lỗi và quan hệ giữa danh tính người dùng với đối tượng dữ liệu.

## 6. Những biện pháp bảo vệ vẫn bắt buộc

1. **Sinh token khó đoán.** Access token dạng tham chiếu phải có đủ entropy từ nguồn ngẫu nhiên mật mã; không dùng số thứ tự hoặc dữ liệu đoán được.
2. **Bảo vệ bearer token.** Dùng HTTPS từ client đến RS và từ RS đến AS; không đưa token lên URL, log, trace, analytics hoặc thông báo lỗi. Giới hạn quyền truy cập kho token và cân nhắc lưu dấu băm thay vì token thô.
3. **Bảo vệ introspection.** AS phải xác thực và phân quyền bên gọi introspection; phản hồi chỉ chứa metadata cần thiết. Không mở endpoint này thành dịch vụ tra cứu token công khai.
4. **Ràng buộc quyền tối thiểu.** Cấp `scope` và `audience` nhỏ nhất cần thiết, đặt thời hạn phù hợp, phân biệt quyền đọc/ghi và ngữ cảnh tài nguyên.
5. **Thiết kế thu hồi thành quy trình.** Việc revoke token, khóa tài khoản, hủy phiên hoặc đổi chính sách phải có tác động rõ ràng tới trạng thái AS; theo dõi thời gian đồng bộ tới từng RS.
6. **Giám sát đúng dữ liệu.** Theo dõi thời gian introspection, tỷ lệ lỗi/timeout, cache hit, kết quả xác thực tổng hợp; không ghi hoặc hiển thị access token thật.

Opaque token giảm nhu cầu để claims ngay trong token, nhưng **không ngăn việc dùng lại bearer token bị lộ**. Với mô hình đe dọa cần bảo vệ trước replay, cân nhắc token ràng buộc người gửi như mTLS hoặc DPoP bên cạnh cơ chế xác thực và phân quyền.

## 7. Áp dụng vào một quyết định thiết kế

Hệ thống quản lý đơn hàng có ba yêu cầu: nhân viên nghỉ việc phải mất quyền truy cập nhanh; `orders-api` không được nhận token dành cho `payments-api`; người dùng chỉ được xem đơn hàng thuộc bộ phận của mình.

Một thiết kế có thể thực hiện như sau:

1. AS cấp opaque access token với `aud = orders-api`, `scope = orders:read` và thời hạn ngắn phù hợp.
2. Khi `orders-api` nhận request, nó xác thực token qua introspection (hoặc kết quả cache chưa quá TTL), sau đó kiểm tra `active`, `aud`, `scope` và thời hạn.
3. API kiểm tra tiếp quan hệ giữa `sub` và bộ phận sở hữu đơn hàng. Token đủ scope nhưng không có quyền trên đơn hàng cụ thể vẫn bị từ chối.
4. Khi nhân viên rời tổ chức, hệ thống quản trị vô hiệu hóa tài khoản và thu hồi các token liên quan. AS trả `active: false`; các RS hết cache hoặc nhận sự kiện vô hiệu hóa sẽ ngừng chấp nhận token.
5. Nhóm vận hành định nghĩa **ngưỡng chậm thu hồi tối đa** và giám sát tải của endpoint introspection. Nếu yêu cầu không cho phép khoảng trễ do cache, API cần chính sách kiểm tra trực tuyến phù hợp và fail closed khi không thể xác minh.

Điểm cốt lõi là **trạng thái cấp quyền có thể thay đổi sau khi token đã được cấp**. Opaque token tạo một cách tham chiếu trạng thái đó; hiệu quả bảo mật cuối cùng còn phụ thuộc vào cách AS thực thi chính sách và cách RS xử lý kết quả.

## 8. Ghi nhớ

- Opaque access token là **giá trị tham chiếu không tự trình bày claims**, không phải token được bảo đảm an toàn chỉ vì khó đọc.
- OAuth 2.0 Token Introspection (RFC 7662) giúp RS hỏi AS liệu token còn `active` hay không và nhận metadata được phép sử dụng.
- **`active: true` là điều kiện cần, chưa đủ.** RS phải kiểm tra `audience`, `scope`, thời hạn và quyền trên tài nguyên.
- Thu hồi ở AS có tác dụng tại RS khi RS có thông tin đủ mới; **cache và lỗi mạng quyết định độ trễ thu hồi**.
- JWT ưu tiên xác minh cục bộ khi được thiết kế như token tự chứa; opaque ưu tiên tra cứu trạng thái do server nắm giữ. Lựa chọn phải xuất phát từ yêu cầu về thu hồi, độ trễ, tải, mức phân tán và rủi ro nghiệp vụ.

### Tài liệu chuẩn để đọc tiếp

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
