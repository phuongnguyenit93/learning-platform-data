# Access token trong mô hình OAuth 2.0

**Access token** là thông tin ủy quyền mà **Authorization Server** cấp cho một **client** để client truy cập tài nguyên được bảo vệ ở **Resource Server** trong phạm vi cho phép. Khi gọi API, client trình token; Resource Server phải xác minh token có hợp lệ và được phép sử dụng cho **API, hành động và tài nguyên cụ thể** hay không.

Trong hệ thống sử dụng **opaque access token**, token thường là một chuỗi ngẫu nhiên không tự diễn giải được. Client không cần biết nội dung bên trong; Resource Server có thể xác minh qua **OAuth 2.0 Token Introspection**. Bài này đặt access token vào mô hình OAuth 2.0, phân biệt nó với những loại token khác, và làm rõ cách quản lý **scope, audience, thời hạn, thu hồi, cache kết quả xác minh và khả năng chịu lỗi** để xây dựng hệ thống an toàn.

## 1. Access token nằm ở đâu trong mô hình OAuth 2.0?

OAuth 2.0 tách việc **cấp quyền truy cập** khỏi việc **cung cấp tài nguyên**:

| Vai trò | Trách nhiệm đối với access token |
| --- | --- |
| **Resource Owner** (thường là người dùng) | Sở hữu hoặc có quyền đối với tài nguyên; có thể đồng ý cấp quyền cho client theo luồng ủy quyền. |
| **Client** | Yêu cầu access token bằng grant thích hợp, bảo vệ token, trình token khi gọi API và xử lý hết hạn. |
| **Authorization Server (AS)** | Đánh giá yêu cầu cấp quyền, phát hành token, gắn scope/audience/thời hạn và quản lý trạng thái token. |
| **Resource Server (RS)** | Nhận token, xác minh hiệu lực, kiểm tra quyền và chỉ trả tài nguyên khi các điều kiện đều được đáp ứng. |

Ví dụ: ứng dụng quản lý bán hàng muốn đọc đơn hàng của người dùng. Authorization Server có thể cấp một access token có quyền `orders.read`, dành riêng cho `orders-api`. Client dùng token này khi gọi `GET /orders/42`. Resource Server vẫn cần kiểm tra người dùng có quyền xem **đơn hàng số 42** không; có scope đọc đơn hàng chưa đồng nghĩa được đọc mọi đơn hàng.

### Luồng sử dụng điển hình

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: OAuth 2.0 grant (ví dụ Authorization Code + PKCE)
    AS-->>C: access_token + token_type + expires_in
    C->>RS: GET /orders/42 + Authorization: Bearer token
    opt Token opaque cần introspection và chưa có cache hợp lệ
        RS->>AS: Introspection + xác thực Resource Server
        AS-->>RS: active + metadata được phép công bố
    end
    RS->>RS: Kiểm tra hiệu lực, audience, scope, quyền tài nguyên
    alt Được phép
        RS-->>C: 200 OK + dữ liệu đơn hàng
    else Không hợp lệ hoặc không đủ quyền
        RS-->>C: 401 / 403 theo loại lỗi
    end
```

Sơ đồ lược bớt các lượt chuyển hướng và bước đổi authorization code lấy token. Với luồng **Client Credentials**, một backend service cũng có thể xin access token nhân danh chính nó, không cần người dùng tương tác. Dù được cấp theo grant nào, access token vẫn chỉ có giá trị trong điều kiện mà Authorization Server và Resource Server công nhận.

## 2. Access token chứa gì, và những gì không thể suy ra từ chuỗi token?

Client thường nhận phản hồi từ **token endpoint** dưới dạng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_x6Pz2Qd8",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Ví dụ dùng các giá trị giả, không phải token thật. `expires_in: 900` nghĩa là thời hạn được thông báo khi cấp token là **900 giây (15 phút)**; điều đó **không bảo đảm** token không bị thu hồi trước mốc này. `scope` trong phản hồi có thể bị lược bỏ khi bằng đúng phạm vi yêu cầu, tùy quy định OAuth và triển khai. Trường `aud` cũng không bắt buộc xuất hiện trong token response; Resource Server phải lấy audience từ dữ liệu xác minh mà nó tin cậy.

Các thuộc tính thường liên quan đến một access token:

| Thuộc tính | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| **Token value** | Giá trị client phải trình khi gọi API. | Là bí mật nếu dùng dưới dạng bearer; không log hoặc chia sẻ. |
| **Token type** | Cách trình token, ví dụ `Bearer`. | Token type không cho biết token là opaque hay JWT. |
| **Scope** | Quyền được cấp, như `orders.read`. | RS còn phải kiểm tra quyền trên đối tượng cụ thể. |
| **Audience / resource** | API hoặc dịch vụ được phép nhận token. | Không sử dụng token của API A cho API B. |
| **Subject (`sub`)** | Chủ thể mà token liên quan đến, khi AS cung cấp. | Có thể là người dùng hoặc chủ thể dịch vụ; không giả định luôn có user. |
| **Client ID** | Ứng dụng đã được cấp token. | Không thay thế việc kiểm tra quyền của người dùng/tài nguyên. |
| **Expiration (`exp`)** | Thời điểm hết hạn, nếu được biểu diễn trong metadata. | Hết hạn là điều kiện từ chối; token cũng có thể bị thu hồi sớm. |
| **Issuer (`iss`)** | Bên phát hành token, nếu được biểu diễn. | Dùng để tránh nhầm token từ Authorization Server không đáng tin cậy. |

**Không có một định dạng bắt buộc duy nhất cho access token.** Chuỗi như `opq_example_x6Pz2Qd8` chỉ là ví dụ về opaque token; token thật có thể là chuỗi ngẫu nhiên hoàn toàn khác. Client không được suy ra quyền, người dùng hoặc thời hạn bằng cách tách chuỗi token theo dấu chấm hay tự giải mã tùy tiện.

## 3. Phân biệt access token, refresh token và ID token

Ba loại token phục vụ mục đích khác nhau và có thể xuất hiện trong cùng hệ thống:

| Loại | Mục đích | Đối tượng sử dụng | Có gửi đến API nghiệp vụ? |
| --- | --- | --- | --- |
| **Access token** | Cho phép yêu cầu truy cập tài nguyên được bảo vệ. | Client trình cho Resource Server; RS xác minh. | **Có**, nếu dành cho API đó. |
| **Refresh token** | Xin access token mới tại token endpoint theo chính sách AS. | Client và Authorization Server. | **Không**. |
| **ID token** (OpenID Connect) | Mang thông tin về sự kiện xác thực/người dùng cho client theo OIDC. | OIDC client xác minh theo quy tắc OIDC. | **Không dùng thay access token**. |

Đặc biệt, **OAuth 2.0 là giao thức ủy quyền**. Một access token có thể được cấp bằng Client Credentials mà không có người dùng đăng nhập. Do đó, việc API nhận token hợp lệ không tự chứng minh người dùng đã đăng nhập trong một phiên tương tác; API phải hiểu đúng ngữ cảnh grant và các thuộc tính được xác nhận.

## 4. Opaque access token và JWT access token

*Opaque* và *JWT* là cách biểu diễn token; *Bearer* là cách sử dụng token. Một opaque token có thể là bearer token, cũng như một JWT có thể được trình theo bearer scheme.

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Hình thức | Chuỗi không tự mô tả theo định dạng công khai. | Token có cấu trúc header/payload/signature theo JWT; claim có thể đọc được nếu không mã hóa. |
| Cách RS biết token hợp lệ | Thường dùng introspection tới AS hoặc cơ chế xác minh đáng tin cậy khác. | Thường xác minh chữ ký và các claim như issuer, audience, thời hạn tại RS. |
| Thu hồi trước hạn | AS có thể báo `active: false` qua introspection; cache có thể gây trễ nhận biết. | Xác minh chữ ký riêng lẻ không tự cho biết token đã bị thu hồi; cần thiết kế bổ sung nếu cần thu hồi sớm. |
| Độ trễ / phụ thuộc | Có thể phát sinh lời gọi mạng tới AS, trừ khi có cache. | Có thể xác minh cục bộ sau khi có khóa xác minh đáng tin cậy. |
| Tính kín của metadata | Client không giải mã được nội dung từ chuỗi token theo quy ước công khai. | Payload JWT ký thông thường là **mã hóa base64url, không phải mã hóa bí mật**. |
| Rủi ro khi bị lấy cắp | Bearer token có thể bị phát lại khi còn hiệu lực. | Bearer JWT cũng có nguy cơ phát lại tương tự. |

JWT **không mặc nhiên an toàn hơn** opaque token. RS phải giới hạn thuật toán được chấp nhận, xác minh chữ ký với khóa tin cậy, kiểm tra `iss`, `aud`, `exp`, `nbf` khi áp dụng và các điều kiện cấp quyền. Với opaque token, RS không được coi việc chuỗi token có hình thức “hợp lý” là bằng chứng hợp lệ.

Lựa chọn giữa hai cách biểu diễn phụ thuộc vào nhu cầu kiểm soát thu hồi, chi phí xác minh, mức phụ thuộc AS và cấu trúc hệ thống. Dù chọn loại nào, **kiểm tra quyền tại Resource Server** vẫn bắt buộc.

## 5. Client trình access token như thế nào?

Với `token_type: Bearer`, RFC 6750 quy định cách phổ biến và được khuyến nghị là dùng HTTP `Authorization` header:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_x6Pz2Qd8
Accept: application/json
```

Client phải sử dụng **HTTPS**, gắn đúng token cho **đúng API** và truyền token nguyên vẹn. Không đặt token trong query string (ví dụ `?access_token=...`) vì URL có thể lọt vào log, lịch sử trình duyệt, analytics và các hệ thống trung gian. Không đưa access token vào log, exception, trace hay báo cáo sự cố.

Bearer token chứng minh **bên gọi đang nắm giữ token** chứ không tự chứng minh bên gọi chính là người được cấp token ban đầu. Ai lấy cắp được bearer token còn hiệu lực có thể thử sử dụng lại nó. Khi yêu cầu chống replay mạnh hơn, hệ thống có thể dùng sender-constrained access token như **mTLS** hoặc **DPoP**, nhưng client và RS phải thực hiện đúng cơ chế tương ứng; không thể chỉ đổi tên header để đạt ràng buộc này.

## 6. Scope, audience và phân quyền trên tài nguyên

Ba câu hỏi kiểm tra khác nhau thường phải cùng được trả lời:

1. **Token có đang hợp lệ không?** Token được AS công nhận, chưa hết hạn, chưa bị thu hồi và thỏa chính sách xác minh.
2. **Token có được dùng cho API và thao tác này không?** Audience khớp RS, scope đủ cho hành động.
3. **Chủ thể có quyền trên dữ liệu cụ thể này không?** Chẳng hạn `sub=user-123` có được xem đơn hàng `42` thuộc tenant hiện tại không?

Ví dụ:

| Request | Audience mong đợi | Scope cần thiết | Kiểm tra bổ sung |
| --- | --- | --- | --- |
| `GET /orders/42` | `orders-api` | `orders.read` | Chủ thể có quyền xem đơn `42`. |
| `POST /orders` | `orders-api` | `orders.write` | Chủ thể được tạo đơn trong tổ chức tương ứng. |
| `GET /invoices/77` | `billing-api` | `invoices.read` | Chủ thể có quyền xem hóa đơn `77`. |

Nếu token chỉ dành cho `orders-api`, `billing-api` phải từ chối dù token vẫn đang `active` và có scope được biểu diễn giống nhau. Client có thể dùng **resource indicators** theo RFC 8707 nếu AS hỗ trợ để yêu cầu token dành cho resource cụ thể. RS không nên suy ra audience chỉ từ nơi client gửi HTTP request; nó phải đối chiếu audience từ dữ liệu token tin cậy.

Scope thường là một danh sách giá trị phân tách bằng khoảng trắng theo OAuth 2.0, chẳng hạn `orders.read orders.write`. Kiểm tra scope phải dựa trên **tập các scope nguyên vẹn**, không kiểm tra chuỗi con (ví dụ không được xem `orders.read_all` là chứa scope `orders.read`). Scope là một tầng phân quyền, không thay thế kiểm soát sở hữu bản ghi, tenant hay vai trò nội bộ.

## 7. Resource Server introspect opaque access token

RFC 7662 định nghĩa **token introspection**: một thành phần được ủy quyền (thường là RS) hỏi AS về trạng thái token. AS quyết định thông tin nào có thể tiết lộ và yêu cầu bảo vệ endpoint theo chính sách của mình. RS phải xác thực với introspection endpoint theo cơ chế được AS quy định (ví dụ client authentication thích hợp, mTLS hoặc cơ chế khác được hỗ trợ).

Ví dụ request từ **RS tới AS**, tách biệt với request của client tới API:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_x6Pz2Qd8&token_type_hint=access_token
```

Trong ví dụ, `token_type_hint` là gợi ý tùy chọn; `Basic` chỉ minh họa một hình thức xác thực RS, không phải yêu cầu bắt buộc cho mọi triển khai. Giao tiếp introspection cũng phải chạy qua TLS và tránh làm lộ token trong log.

Phản hồi có thể chứa:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-sales",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1924992000
}
```

Theo RFC 7662, `active` là trường cốt lõi; các trường khác **không được bảo đảm luôn có** và phụ thuộc AS/cấu hình. RS phải có hợp đồng xác minh rõ ràng: trường nào bắt buộc cho API, kiểu dữ liệu nào hợp lệ, và từ chối nếu không đủ căn cứ đáng tin cậy để cấp quyền.

Nếu token không tồn tại, hết hiệu lực hoặc không được phép introspect, AS thường có thể trả:

```json
{
  "active": false
}
```

RS phải từ chối token này. **Không có kết nối đến AS** là một tình huống khác với **AS trả `active: false`**; không được diễn giải lỗi timeout thành bằng chứng token đã bị thu hồi, cũng không được mặc định cho phép truy cập khi chưa xác minh.

### Một quy trình xác minh ở RS

```text
Nhận request tới orders-api
    |
    v
Đọc Authorization: Bearer <token>
    |
    +-- Thiếu/sai định dạng --> 401
    |
    v
Tra kết quả xác minh còn hiệu lực trong cache phù hợp
    |
    +-- Không có --> Introspection qua kênh được bảo vệ
    |                 +-- Timeout/lỗi AS --> xử lý unavailable (ví dụ 503)
    |                 +-- active=false --> 401
    |
    v
Kiểm tra active, exp, audience, scope, issuer/chính sách nếu áp dụng
    |
    +-- Token không hợp lệ --> 401
    +-- Thiếu quyền --> 403
    |
    v
Kiểm tra quyền trên đối tượng / tổ chức / tenant
    |
    +-- Không được phép --> 403 (hoặc 404 theo chính sách)
    |
    v
Trả dữ liệu
```

Lưu ý: việc ánh xạ lỗi thành `401`, `403`, `404` hay `503` phụ thuộc nguyên nhân và thiết kế API; tránh trả chi tiết nhạy cảm làm lộ sự tồn tại của tài nguyên cho người không có quyền.

## 8. Thời hạn, refresh và thu hồi

**Thời hạn sử dụng** giới hạn khoảng thời gian token có thể được chấp nhận. **Thu hồi (revocation)** cho phép AS ngừng công nhận token trước khi đến hạn, chẳng hạn khi người dùng đăng xuất khỏi một phiên, phát hiện token bị lộ hoặc quyền bị rút lại.

- **Access token ngắn hạn:** giảm khoảng thời gian kẻ tấn công có thể sử dụng token bị lộ. Giá trị cụ thể (ví dụ 5–15 phút) là lựa chọn chính sách, không phải thời hạn bắt buộc trong OAuth.
- **Refresh token:** nếu AS cấp cho client, client gửi nó tới token endpoint để xin access token mới. Refresh token có cơ chế lưu trữ, rotation, ràng buộc và thu hồi riêng; không gửi refresh token đến API nghiệp vụ.
- **Revocation endpoint:** RFC 7009 mô tả cách client yêu cầu AS thu hồi token. Việc API thấy token trở nên vô hiệu nhanh đến đâu còn tùy cách RS xác minh và cache.
- **Thay đổi quyền:** khi scope, nhóm người dùng hoặc quyền truy cập tổ chức thay đổi, AS/RS cần chính sách nhất quán để ngăn token cũ tiếp tục cấp quyền không phù hợp. Kiểm tra quyền trên tài nguyên có thể cần đánh giá trực tiếp cả khi token còn hợp lệ.

Ví dụ: token dự kiến hết hạn sau 15 phút, nhưng bị thu hồi ở phút thứ 3. Nếu RS introspect mỗi lần, trạng thái thu hồi có thể được nhận biết ngay ở lần xác minh tiếp theo; nếu RS cache kết quả `active: true` trong 30 giây, token có thể tiếp tục được chấp nhận trong **khoảng cache còn hiệu lực**. Do đó, “có revocation” không tự đồng nghĩa mọi API biết việc thu hồi ngay lập tức.

Client chỉ nên thử refresh khi cơ chế cấp token cho phép. Khi gặp `401 invalid_token`, có thể refresh rồi thử lại một lần; khi gặp `403 insufficient_scope`, việc refresh cùng quyền cũ thường không giải quyết được vấn đề và có thể cần luồng xin thêm quyền.

## 9. Cache introspection: giảm tải nhưng phải kiểm soát độ trễ thu hồi

Introspection mỗi request giúp cập nhật trạng thái hơn nhưng tăng **độ trễ, lưu lượng và phụ thuộc sẵn sàng của AS**. Cache kết quả introspection giảm chi phí nhưng kéo dài thời gian dùng được của token vừa bị thu hồi nếu kết quả cũ vẫn còn được chấp nhận.

Một chiến lược thiết kế cho RS:

1. Chỉ cache phản hồi xác minh từ **AS tin cậy** và qua kênh đã xác thực. Khóa cache phải gắn đúng token và ngữ cảnh kiểm tra như issuer/AS, resource hoặc audience cần thiết; tránh dùng lẫn giữa các hệ thống bảo mật.
2. Quy định **TTL tối đa ngắn** theo mức nhạy cảm của API. Không giữ kết quả `active: true` quá thời gian hết hạn của token. Nếu có `exp`, giới hạn TTL bằng thời gian còn lại sau khi xét lệch đồng hồ phù hợp.
3. Với endpoint nhạy cảm hoặc yêu cầu thu hồi tức thời, cân nhắc **không cache**, cache rất ngắn hoặc cơ chế invalidation chủ động; phải xác định rõ giới hạn độ trễ chấp nhận được.
4. Không đưa token thô vào cache key dễ bị ghi log/quan sát; cân nhắc khóa băm có bảo vệ và không để metadata nhạy cảm trong cache ngoài phạm vi tin cậy.
5. Giới hạn số request introspection đồng thời, retry có backoff và timeout rõ ràng. Cache kết quả âm (`active: false`) nếu cần cũng phải có TTL và chính sách riêng.

Minh họa ý tưởng tính TTL cho một kết quả `active: true` có `exp`:

```text
remaining = exp - current_time - allowed_clock_skew
cache_ttl = max(0, min(max_introspection_cache_ttl, remaining))
```

`allowed_clock_skew` và `max_introspection_cache_ttl` do hệ thống xác định. Công thức là nguyên tắc giới hạn TTL, không phải đoạn mã đầy đủ: RS còn phải kiểm tra kiểu dữ liệu, thời điểm hiện tại, trạng thái `active` và chính sách audience/scope trước khi sử dụng cache.

## 10. Khi Authorization Server hoặc mạng gặp sự cố

Hệ thống opaque token phụ thuộc vào khả năng xác minh từ AS ở thời điểm cache không còn sử dụng được. Cần thiết kế rõ đường đi lỗi:

| Tình huống | Diễn giải | Hành vi phù hợp ở RS |
| --- | --- | --- |
| AS trả `active: false` | Có kết quả xác minh đáng tin cậy rằng token không hoạt động. | Từ chối token; thường trả `401`. |
| AS trả `active: true` nhưng thiếu audience/scope bắt buộc | Chưa đủ điều kiện cấp quyền. | Từ chối theo lỗi token/quyền tương ứng; không suy đoán quyền mặc định. |
| Introspection timeout / AS trả lỗi `5xx` | Chưa xác minh được trạng thái token. | **Không mặc định cho qua**; timeout, retry giới hạn và báo tình trạng unavailable (ví dụ `503`). |
| Cache có kết quả còn trong TTL đã phê duyệt | Có thể sử dụng dữ liệu xác minh cũ trong giới hạn đã chọn. | Áp dụng đúng chính sách cache và kiểm tra quyền đối tượng; không kéo dài TTL vô hạn khi AS lỗi. |
| Quyền truy cập thay đổi khi cache còn hiệu lực | Token có thể hợp lệ nhưng không còn được phép dùng với tài nguyên. | Áp dụng kiểm tra quyền hiện tại hoặc cơ chế invalidation phù hợp rủi ro. |

Các biện pháp vận hành hữu ích gồm **timeout ngắn có giới hạn**, retry có backoff và jitter ở nơi phù hợp, circuit breaker, rate limiting để tránh gây quá tải AS, theo dõi latency/tỷ lệ lỗi introspection, và cảnh báo khi kết quả cache quá cũ. Không ghi access token thô trong metric hoặc log.

Nếu doanh nghiệp yêu cầu vẫn phục vụ khi AS ngắt kết nối, việc dùng kết quả xác minh cũ vượt TTL phải được coi là **một quyết định rủi ro được phê duyệt**, giới hạn theo loại endpoint, thời gian và chính sách thu hồi; không được ngầm chuyển sang “cho qua mọi token”.

## 11. Mã HTTP khi xác minh thất bại

RFC 6750 mô tả các phản hồi lỗi bearer token thường gặp:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

| Phản hồi | Ý nghĩa thường gặp | Hành động của client |
| --- | --- | --- |
| `401`, thiếu token hoặc `invalid_token` | Không có hoặc không chấp nhận được thông tin xác thực. | Xin hoặc đổi access token nếu được phép, giới hạn số lần thử lại. |
| `403`, `insufficient_scope` | Token không đủ scope cho thao tác. | Không lặp lại token cũ; cân nhắc yêu cầu thêm quyền nếu chính sách cho phép. |
| `403` do quyền tài nguyên | Token có thể hợp lệ nhưng chủ thể không có quyền trên dữ liệu cụ thể. | Thông báo không đủ quyền; không coi refresh là cách sửa mặc định. |
| `503` khi hệ thống xác minh không sẵn sàng | RS chưa thể xác minh an toàn. | Xử lý lỗi dịch vụ; retry có giới hạn, không mặc định đăng nhập lại. |

Không phải mọi API đều công bố toàn bộ mã lỗi trong `WWW-Authenticate`, và các phản hồi còn phụ thuộc thiết kế dịch vụ. Quan trọng là phân biệt **token không hợp lệ**, **token hợp lệ nhưng thiếu quyền**, và **không thể xác minh vì lỗi hạ tầng**.

## 12. Rủi ro bảo mật thường gặp và biện pháp phòng tránh

| Rủi ro | Cách giảm thiểu |
| --- | --- |
| Kẻ khác lấy được bearer access token | TLS mọi chặng, bảo vệ nơi lưu trữ, không log token, thời hạn và scope tối thiểu; cân nhắc DPoP/mTLS khi cần. |
| Token dành cho API này bị dùng ở API khác | Audience/resource cụ thể và kiểm tra audience tại từng RS. |
| API chỉ kiểm tra `active` rồi cấp mọi quyền | Kiểm tra scope, audience, subject và quyền trên đối tượng, tổ chức, tenant. |
| Nhầm ID token hoặc refresh token với access token | Tách mục đích token và xác minh đúng loại được API chấp nhận. |
| Token đã thu hồi nhưng kết quả introspection còn cache | TTL giới hạn, chiến lược vô hiệu hóa cache, chính sách riêng cho thao tác nhạy cảm. |
| AS lỗi khiến API bỏ qua xác thực | Mặc định từ chối khi chưa đủ căn cứ xác minh; phản hồi lỗi dịch vụ và dùng khả năng chịu lỗi có giới hạn. |
| Token bị lộ trong trình duyệt | Chống XSS, hạn chế script bên thứ ba, cân nhắc BFF giữ OAuth token ở backend; không xem `localStorage` là kho bí mật chống XSS. |
| JWT payload bị hiểu như nội dung đã mã hóa | Hiểu JWT ký thường chỉ bảo vệ tính toàn vẹn; không đặt bí mật trong claim có thể đọc được. |

## 13. Tình huống thực tế: token bị thu hồi giữa phiên

Giả sử `sales-portal` nhận opaque bearer access token với scope `orders.read`, audience `orders-api`, thời hạn 15 phút. Resource Server cache introspection tối đa 20 giây.

1. **09:00:** Client gọi `GET /orders/42`; RS introspect, AS trả `active: true`. RS xác minh audience/scope, kiểm tra quyền trên đơn hàng rồi trả dữ liệu.
2. **09:03:** Bộ phận bảo mật thu hồi token sau khi phát hiện nghi vấn lộ token; AS đổi trạng thái token thành không hoạt động.
3. **09:03:10:** Nếu RS còn dùng cache hợp lệ được tạo trước khi thu hồi, nó **có thể chưa biết ngay** token đã mất hiệu lực. Thời gian có thể chấp nhận token bị thu hồi phải được xác định từ chính sách TTL và mức nhạy cảm của API.
4. **Khi cache hết hạn:** RS introspect lại; AS trả `active: false`; RS từ chối với `401`. Client cần cơ chế lấy token mới hợp lệ hoặc yêu cầu xác thực lại, không thử token cũ vô hạn.
5. **Nếu AS đang mất kết nối** khi cache hết hạn: RS không được coi timeout là `active: true`; trả lỗi dịch vụ theo chính sách và tiếp tục bảo vệ tài nguyên.

Tình huống cho thấy ba yếu tố luôn liên quan nhau: **quyết định cấp quyền**, **độ tươi của trạng thái token** và **khả năng xác minh khi hạ tầng có sự cố**.

## 14. Câu hỏi tự kiểm tra

1. Vì sao `token_type: Bearer` không cho biết token có phải JWT hay opaque?
2. Vì sao một token `active: true` và có `orders.read` vẫn chưa đủ để đọc đơn hàng của người dùng khác?
3. Khi introspection endpoint timeout, RS có thể kết luận token đã bị thu hồi hoặc vẫn hợp lệ không?
4. Vì sao cache introspection có thể trì hoãn việc phát hiện token bị thu hồi?
5. Refresh token và ID token khác access token ở mục đích sử dụng nào?
6. API cần đối chiếu những dữ liệu gì trước khi cho phép một access token truy cập tài nguyên?

**Điểm cần nhớ:** access token là thông tin ủy quyền có phạm vi và vòng đời cụ thể. Với **opaque access token**, Resource Server thường dựa vào **introspection** để biết trạng thái token, sau đó vẫn phải kiểm tra **audience, scope và quyền nghiệp vụ**. An toàn tổng thể còn phụ thuộc thời hạn, thu hồi, chiến lược cache và hành vi khi AS không sẵn sàng.

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
