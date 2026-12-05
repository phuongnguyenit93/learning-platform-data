# Introspect token trong vòng đời opaque access token

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích **token introspection** là gì, mục đích và vị trí của nó trong vòng đời **opaque access token** thuộc OAuth 2.0.
- Mô tả luồng giữa **Client**, **Resource Server (RS)** và **Authorization Server (AS)**; phân biệt bên *trình token* với bên *hỏi trạng thái token*.
- Tạo và đọc yêu cầu/phản hồi introspection theo **RFC 7662**, bao gồm **active**, **scope**, **aud**, **exp**, **sub**, **client_id** và các trường tùy chọn khác.
- Quyết định quyền gọi API dựa trên **trạng thái token**, **scope**, **audience** và phân quyền nghiệp vụ, kể cả trường hợp một số metadata không được AS trả về.
- Thiết kế cache introspection có giới hạn, xử lý thu hồi/hết hạn, bảo vệ endpoint và ứng phó khi AS bị lỗi.
- Phân biệt **introspection** với **token issuance**, **token refresh**, **token revocation** và cách JWT được xác minh cục bộ.

## 1. Introspect token là gì?

**Token introspection** là cơ chế cho phép một thành phần được ủy quyền, điển hình là **Resource Server**, hỏi **Authorization Server** về trạng thái và các thuộc tính của một token. Chuẩn giao thức được mô tả trong **[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)**.

Trong bài này, “introspect token” là hành động **kiểm tra trạng thái token** qua **introspection endpoint**; nó **không phải** lệnh giải mã token hay lệnh thu hồi token.

Đặt vào hệ thống dùng opaque access token:

- **Client** nhận opaque access token từ AS sau một luồng OAuth hợp lệ, sau đó chuyển nó đến API qua kênh bảo vệ.
- **Resource Server (RS)** cần biết token có đang được chấp nhận hay không, được cấp cho API nào và có quyền gì.
- **Authorization Server (AS)** là nguồn có thẩm quyền quản lý thông tin token và cung cấp introspection nếu tính năng này được triển khai.
- **Resource Owner** (nếu luồng có người dùng) có thể cấp quyền truy cập cho Client; việc xác thực/cho phép người dùng không phải nhiệm vụ của request introspection.

Ví dụ về opaque token giả định:

~~~text
opq_L8xN4sW3qR7yT5aK2dP9
~~~

Không thể nhìn chuỗi này mà kết luận danh tính người dùng, ngày hết hạn hay quyền được cấp. RS cần kết quả từ nguồn tin cậy. Trong một kiến trúc khác, RS cũng có thể sử dụng một kho trạng thái nội bộ được kiểm soát, nhưng **RFC 7662** là giao thức phổ biến để hỏi AS qua HTTP.

**Điểm mấu chốt:** AS có thể trả lời **token hiện có hoạt động trong ngữ cảnh tra cứu hay không**; còn **RS tự quyết định request có được truy cập tài nguyên cụ thể hay không**.

## 2. Introspection nằm ở đâu trong vòng đời token?

Vòng đời thường gặp gồm: phát hành → sử dụng → kiểm tra → hết hạn hoặc thu hồi → từ chối sử dụng tiếp.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Hoàn tất luồng xin token phù hợp
    AS-->>C: Opaque access token + expires_in
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (token; RS được xác thực)
    AS-->>RS: active: true + metadata được phép
    RS->>RS: Kiểm tra audience, scope và quyền đơn hàng
    RS-->>C: 200 OK nếu được phép
    Note over AS: Token hết hạn hoặc bị thu hồi
    C->>RS: Gọi lại API với cùng token
    RS->>AS: POST /introspect (hoặc hết hạn cache rồi hỏi lại)
    AS-->>RS: active: false
    RS-->>C: 401 Unauthorized
~~~

Introspection có thể diễn ra **trước mỗi request**, sau khi cache hết hạn hoặc tại điểm kiểm soát được thiết kế rõ ràng. Tần suất hỏi AS ảnh hưởng trực tiếp đến **độ trễ**, **tải hệ thống** và **thời gian RS nhận biết một token đã bị thu hồi**.

### Phân biệt các thao tác trong vòng đời

| Thao tác | Nơi thực hiện phổ biến | Mục đích |
|---|---|---|
| **Token issuance** | Client ↔ AS | Cấp access token qua grant được phép. |
| **Token usage** | Client → RS | Gửi access token khi gọi API. |
| **Token introspection** | RS → AS | Hỏi trạng thái và thuộc tính token để RS đánh giá request. |
| **Token refresh** | Client ↔ AS | Xin access token mới bằng refresh token nếu có và được phép. |
| **Token revocation** | Client/đơn vị được phép → AS | Yêu cầu vô hiệu hóa token trước hạn theo chính sách; tham khảo RFC 7009. |
| **Token expiration** | AS, RS | Token hết hiệu lực sau thời hạn; RS không tiếp tục chấp nhận. |

**Introspection chỉ là truy vấn**, không tự tạo access token mới, không kéo dài hạn token và không tự thu hồi token.

## 3. Điều kiện tiên quyết để introspection an toàn

Trước khi RS có thể sử dụng kết quả introspection để bảo vệ API, hệ thống phải xác định rõ:

1. **AS tin cậy:** RS được cấu hình **introspection endpoint cố định** thuộc AS đáng tin. Không lấy URL introspection trực tiếp từ token, header hay tham số do Client cung cấp.
2. **Kết nối bảo vệ:** Gửi request tới AS qua **HTTPS/TLS**, xác thực máy chủ và bảo vệ thông tin xác thực trên đường truyền.
3. **Xác thực RS:** Introspection endpoint theo RFC 7662 cần bảo vệ quyền truy cập, thông thường xác thực RS bằng client authentication được cấu hình hoặc cơ chế xác thực/ủy quyền tương đương.
4. **Phân quyền thông tin:** AS chỉ tiết lộ thông tin token phù hợp với bên đang hỏi. Không phải RS nào cũng được nhận mọi claim.
5. **Hợp đồng metadata:** RS biết trường nào cần có cho chính sách an toàn (ví dụ scope, audience), AS sẽ trả về những gì và xử lý thế nào khi trường bị thiếu.
6. **Cơ chế xử lý lỗi:** Khi không thể xác minh token vì AS/network lỗi, RS **không được mặc định cho qua**.

Một **public client** trên trình duyệt/thiết bị người dùng thường không có quyền introspect token của bất kỳ ai và không thể giữ client secret an toàn như RS/backend. Không đưa thông tin xác thực introspection của RS vào frontend.

## 4. Gửi yêu cầu introspection theo RFC 7662

RFC 7662 quy định introspection endpoint **phải hỗ trợ HTTP POST** với dữ liệu được mã hóa theo `application/x-www-form-urlencoded`. Một yêu cầu minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_L8xN4sW3qR7yT5aK2dP9&token_type_hint=access_token
~~~

Ở đây, các phần quan trọng là:

| Thành phần | Ý nghĩa |
|---|---|
| **token** | Tham số **bắt buộc**; giá trị token mà RS muốn kiểm tra. |
| **token_type_hint** | Tham số **tùy chọn**; gợi ý như `access_token` hoặc `refresh_token` để AS tra cứu hiệu quả hơn. |
| **Authorization** | Ví dụ phương thức xác thực bên gọi introspection; cách thực tế do AS và RS thỏa thuận. |
| **Content-Type** | Dữ liệu body được gửi dưới dạng form URL encoded. |
| **HTTPS** | Bảo vệ token và thông tin xác thực trong quá trình trao đổi. |

**token_type_hint không phải bằng chứng token hợp lệ.** AS có thể bỏ qua gợi ý và vẫn phải tự kiểm tra token. Nếu gợi ý không khớp loại token, không được kết luận token là hợp lệ hay không hợp lệ chỉ từ gợi ý đó.

Giá trị token trong request thực phải được **URL-encode đúng quy tắc form**; đoạn minh họa dùng token chỉ gồm ký tự đơn giản để dễ đọc. Basic authentication sử dụng mã hóa Base64 cho credentials, **không phải mã hóa bí mật**: TLS và quản lý secret phía máy chủ mới bảo vệ thông tin đó.

Không chuyển token bằng query string như:

~~~text
GET /oauth2/introspect?token=opq_L8xN4sW3qR7yT5aK2dP9
~~~

URL có thể xuất hiện trong log, lịch sử và hạ tầng giám sát. Client và RS cũng nên tránh đưa Bearer access token của API vào URL; cách phổ biến là header **Authorization: Bearer**.

## 5. Cách đọc phản hồi introspection

### 5.1. Token đang hoạt động

AS có thể trả về:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read profile:read",
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "iat": 1893452400,
  "token_type": "Bearer"
}
~~~

Đây là ví dụ mô phỏng **tập trường có thể được trả về**, không có nghĩa mọi AS buộc phải trả tất cả. Theo RFC 7662:

- **active** là trường **bắt buộc**, có kiểu **Boolean** (`true` hoặc `false`).
- Các trường còn lại là **tùy chọn** và có thể bị giới hạn theo bên introspect, loại token hoặc cấu hình AS.
- **exp**, **iat**, **nbf** nếu xuất hiện thường dùng **NumericDate** — số giây kể từ Unix epoch, không phải mili giây.
- **scope** thường là **một chuỗi chứa các scope cách nhau bằng dấu cách**, không nhất thiết là mảng JSON.
- **aud** có thể được biểu diễn theo hợp đồng AS bằng một giá trị hoặc danh sách audience; RS phải phân tích đúng kiểu dữ liệu mà AS trả.
- **sub** là định danh chủ thể; trong client credentials không nên mặc nhiên suy ra nó biểu diễn một người dùng đang đăng nhập.

### 5.2. Token không hoạt động

Với token đã hết hạn, bị thu hồi, không tồn tại hoặc RS không được biết về token, AS thường trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

Một phản hồi `active: false` **không chỉ ra nguyên nhân cụ thể**. Đây là hành vi có chủ đích: RFC 7662 cho phép AS không tiết lộ thêm về token không hoạt động hoặc token mà bên hỏi không được phép kiểm tra.

Cần phân biệt:

- **HTTP 200 + active: true:** introspection thành công, token được AS xem là đang hoạt động. RS vẫn phải kiểm tra quyền.
- **HTTP 200 + active: false:** introspection thành công, nhưng token **không được chấp nhận**.
- **HTTP 401/403 từ introspection endpoint:** có thể là **RS không xác thực/không có quyền gọi introspection**; không tự diễn dịch là token bị thu hồi.
- **HTTP 429, 5xx, timeout, lỗi TLS, body sai định dạng:** RS chưa có kết quả xác minh tin cậy; không tự chuyển thành `active: true`.

### 5.3. Ý nghĩa các trường chính

| Trường | Ví dụ | Ứng dụng tại RS | Sai lầm cần tránh |
|---|---|---|---|
| **active** | `true` | Điều kiện đầu tiên để tiếp tục xác minh. | Chỉ nhìn HTTP 200 rồi cho phép request. |
| **scope** | `orders:read` | Kiểm tra quyền tối thiểu của endpoint. | Coi token hợp lệ là có mọi quyền. |
| **aud** | `["orders-api"]` | Đảm bảo token dành cho API này. | Chấp nhận token dành cho `billing-api`. |
| **exp** | `1893456000` | Giới hạn thời gian sử dụng và thời gian cache nếu AS cung cấp. | Cache kết quả qua thời điểm hết hạn. |
| **nbf** | `1893452400` | Không chấp nhận trước thời điểm được phép dùng, nếu có. | Bỏ qua thời điểm hiệu lực khi chính sách yêu cầu. |
| **iss** | `https://auth.example.test` | Đối chiếu với AS/issuer tin cậy khi được cung cấp/cấu hình. | Tin issuer được tự khai không qua cấu hình. |
| **sub** | `user-42` | Liên kết chủ thể với chính sách dữ liệu. | Để `sub` một mình cấp quyền xem dữ liệu. |
| **client_id** | `shopping-web` | Nhận diện ứng dụng được cấp quyền theo chính sách. | Coi `client_id` là quyền truy cập tài nguyên. |
| **token_type** | `Bearer` | Kiểm tra cách sử dụng token khi được áp dụng. | Nhầm access token với ID token hay refresh token. |
| **jti** | `tok-724` | Tương quan hoặc nhận diện token nếu hợp đồng hệ thống có dùng. | Giả định mọi opaque token đều có `jti`. |

Nếu RS cần một trường để thực thi chính sách, nhưng AS **không trả trường đó**, RS phải dựa trên **ràng buộc tin cậy đã thiết kế trước** hoặc **từ chối request**. Không mặc định scope/audience vắng mặt là “được truy cập tất cả”. Ví dụ, một AS có thể giới hạn token theo một RS xác thực nhất định ngay tại introspection; trong trường hợp này cần có hợp đồng rõ để RS biết ràng buộc audience được áp dụng ở đâu.

## 6. Resource Server quyết định quyền truy cập thế nào?

Introspection giúp kiểm tra **hiệu lực của token**. Quyết định ủy quyền cần nhiều bước độc lập:

1. Lấy access token từ vị trí được hỗ trợ, thường là `Authorization: Bearer <token>`.
2. Xác minh token với AS tin cậy hoặc đọc kết quả cache hợp lệ.
3. Chỉ chấp nhận khi **active có giá trị Boolean đúng là true**.
4. Kiểm tra ràng buộc thời hạn/issuer theo chính sách và hợp đồng AS.
5. Kiểm tra **audience** của token khớp RS hiện tại.
6. Kiểm tra **scope** yêu cầu, ví dụ `orders:read`.
7. Kiểm tra **phân quyền nghiệp vụ**: chủ thể có quyền với đối tượng cụ thể hay không.
8. Chỉ sau đó mới xử lý thao tác API.

~~~mermaid
flowchart TD
    A["Nhận Bearer token"] --> B{"Có token?"}
    B -->|"Không"| C["401 Unauthorized"]
    B -->|"Có"| D["Tra cứu cache hợp lệ<br/>hoặc introspect tại AS"]
    D --> E{"Có phản hồi tin cậy?"}
    E -->|"Không / lỗi"| F["503 Service Unavailable<br/>hoặc xử lý lỗi phụ thuộc"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401: invalid_token"]
    G -->|"Có"| I{"audience và thời hạn hợp lệ?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Có scope yêu cầu?"}
    J -->|"Không"| K["403: insufficient_scope"]
    J -->|"Có"| L{"Được phép truy cập dữ liệu cụ thể?"}
    L -->|"Không"| M["403 hoặc 404 theo chính sách API"]
    L -->|"Có"| N["Tiếp tục xử lý request"]
~~~

Ví dụ: AS trả `active: true`, `scope: orders:read`, `aud: ["orders-api"]`, `sub: "user-42"`. Token đã qua kiểm tra của RS. Nhưng nếu request đọc đơn hàng thuộc `user-99`, **orders-api vẫn phải kiểm tra quyền sở hữu hoặc chính sách chia sẻ dữ liệu**, và từ chối nếu không được phép.

### 401, 403 và 503 khác nhau ra sao?

Khi xử lý Bearer access token theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

- **401 Unauthorized** thường phù hợp khi request thiếu hoặc có token không hợp lệ; có thể đính kèm `WWW-Authenticate: Bearer` với lỗi `invalid_token` nếu thích hợp.
- **403 Forbidden** thường phù hợp khi token hợp lệ nhưng thiếu scope hoặc không được phép thực hiện hành động; `insufficient_scope` có thể được dùng trong thử thách Bearer.
- **503 Service Unavailable** có thể phù hợp khi RS không thể liên lạc/nhận phản hồi hợp lệ từ AS, tức **không thể xác minh**, thay vì kết luận token chắc chắn sai.

Không tiết lộ token, secret, kết quả introspection nhạy cảm hoặc chi tiết hệ thống nội bộ trong phản hồi lỗi.

## 7. Ví dụ triển khai introspection ở RS

Đoạn mã giả sau thể hiện cách một RS sử dụng endpoint introspection cho `orders-api`:

~~~text
authorize(request, requiredScope="orders:read", expectedAudience="orders-api"):
    bearerToken = extractBearerHeader(request)
    if bearerToken is missing:
        return 401 Unauthorized

    try:
        result = introspectionCache.getValidEntry(bearerToken, trustedContext)
        if result is absent:
            result = callTrustedIntrospectionEndpoint(
                token=bearerToken,
                rsCredentials=serverSideCredentials,
                timeout=shortFiniteTimeout
            )
            validateResponseSchema(result)
            introspectionCache.storeWithSafeTTL(bearerToken, trustedContext, result)
    catch malformed_response or tls_failure or timeout or dependency_failure:
        return 503 Service Unavailable

    if result.active is not exactly true:
        return 401 Unauthorized

    if result.exp is present and currentTime >= result.exp:
        return 401 Unauthorized

    if result.nbf is present and currentTime < result.nbf:
        return 401 Unauthorized

    if not hasTrustedAudience(result, expectedAudience):
        return 401 Unauthorized

    if not containsScope(result.scope, requiredScope):
        return 403 Forbidden

    principal = resolvePrincipalFromTrustedMetadata(result)
    if not isAllowedOnOrder(principal, request.orderId):
        return 403 Forbidden

    return allowRequest()
~~~

Đây là **mã giả**, chưa chứa đầy đủ cơ chế đồng hồ lệch, retry, bộ đệm, tracing và error handler của một framework thực tế. Ý nghĩa chính: **kết quả introspection là dữ liệu đầu vào cho chính sách RS**, không thay thế chính sách đó.

Nếu dùng framework bảo mật hỗ trợ OAuth opaque token, nên tích hợp tại lớp xác thực của RS để kiểm soát nhất quán ở mọi endpoint. Cần xác định rõ cấu hình URL, phương thức xác thực RS, timeout, mapping scope/audience, caching và chính sách phản hồi lỗi theo hành vi AS thực tế.

### Lưu ý về mã giả và trust boundary

**Không cho Client truyền introspection URL**, và không cho Client chỉ định “issuer đáng tin” theo request. Nếu dùng nhiều AS/tenant, RS phải ánh xạ token tới AS đáng tin theo một thiết kế đã được cấu hình và chống lẫn issuer, thay vì thử bất kỳ URL không kiểm soát.

**Không bỏ qua TLS** kể cả trên mạng nội bộ. Token truy vấn và thông tin xác thực RS đều nhạy cảm.

## 8. Introspection khi token hết hạn và bị thu hồi

Giả sử AS cấp opaque access token lúc **10:00** với thời hạn **10 phút**.

| Thời điểm | Sự kiện | Kết quả dự kiến khi AS đã cập nhật trạng thái |
|---|---|---|
| 10:00 | Token được cấp, có quyền `orders:read`. | `active: true` nếu các điều kiện khác thỏa. |
| 10:03 | Người dùng vẫn đang sử dụng ứng dụng. | RS có thể nhận `active: true`. |
| 10:05 | Quản trị viên thu hồi token do nghi ngờ lộ thông tin. | AS chuyển sang trạng thái không hoạt động. |
| Sau 10:05 | RS introspect lại token đã bị thu hồi. | `active: false` khi trạng thái thu hồi đã hiển thị tại AS. |
| 10:10 | Token cũng đã đến hạn hết hiệu lực tự nhiên. | Không được chấp nhận, ngay cả khi không có sự kiện thu hồi. |

**Cần phân biệt trạng thái AS với quyết định tại RS.** Nếu RS vẫn dùng kết quả `active: true` đã cache từ trước, nó có thể tiếp tục chấp nhận token một thời gian sau khi AS thu hồi. Vì vậy, introspection **hỗ trợ** thu hồi tập trung nhưng **không tự bảo đảm thời điểm thu hồi có hiệu lực tức thì** ở toàn bộ API.

Tham khảo **[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)** cho cách Client yêu cầu AS thu hồi token; RFC 7009 là cơ chế **đổi trạng thái**, còn RFC 7662 là cơ chế **truy vấn trạng thái**. Hai chức năng thường được dùng cùng nhau nhưng không thay thế nhau.

Nếu Client xóa token lúc đăng xuất mà không thu hồi trên AS, bản sao token bị lộ trước đó vẫn có thể hoạt động. Nếu chỉ thu hồi **refresh token**, các access token đã cấp có bị vô hiệu hóa ngay hay không phụ thuộc cách AS quản lý quan hệ giữa chúng.

## 9. Caching kết quả introspection và đánh đổi an toàn

### 9.1. Tại sao cần cache?

Nếu có 10.000 request/giây và mỗi request đều gọi introspection, AS có thể phải tiếp nhận tải tương ứng. Mỗi lần gọi làm tăng độ trễ của API và khiến RS phụ thuộc vào kết nối đến AS. Một cache nội bộ có TTL ngắn có thể giảm tải nhưng phải đánh đổi bằng **cửa sổ token đã bị thu hồi vẫn có thể được chấp nhận**.

Ví dụ:

- **10:02:00:** RS introspect, nhận `active: true`, cache kết quả trong **30 giây**.
- **10:02:01:** AS thu hồi token.
- **10:02:02–10:02:29:** RS có thể vẫn dùng kết quả cache `active: true`.
- **Từ 10:02:30:** Cache hết hạn; RS phải introspect lại. Khi AS đã cập nhật, kết quả là `active: false`.

Trong ví dụ này, thu hồi có thể bị nhận biết chậm gần **29 giây**, chưa tính độ trễ đồng bộ trạng thái giữa các AS node.

### 9.2. Quy tắc TTL cơ bản

Khi metadata introspection có **exp**, một giới hạn thông dụng là:

~~~text
remainingLifetime = max(0, exp - currentTime)
cacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

Quy tắc này đòi hỏi thống nhất đơn vị giây, đồng hồ tin cậy và không gia hạn cache vượt quá thời điểm token hết hạn. Nếu API có yêu cầu thu hồi trong tối đa 5 giây, **TTL 60 giây không đáp ứng mục tiêu**, dù kỹ thuật introspection chính xác.

Nếu AS **không trả exp**, RS không được tự coi token có hiệu lực vô hạn. Cache phải theo TTL hữu hạn do chính sách và hợp đồng tin cậy quy định; cân nhắc không cache kết quả active cho tài nguyên nhạy cảm.

### 9.3. Thiết kế cache cần chú ý

1. **Phạm vi khóa cache:** Cùng token có thể nhận metadata khác nhau tùy Resource Server/định danh bên introspect hoặc quyền tiết lộ. Khóa cache cần gắn đúng **AS, RS, tenant, phạm vi tin cậy và ngữ cảnh chính sách**.
2. **Bảo vệ token:** Không đưa token thô vào metric, log, trace hay khóa cache công khai. Cache nội bộ cần giới hạn truy cập và bảo vệ dữ liệu trong bộ nhớ/kho lưu trữ khi cần.
3. **Cache kết quả active:** TTL phải hữu hạn và phù hợp yêu cầu thu hồi; không cache qua `exp`.
4. **Cache kết quả inactive:** Có thể cache ngắn nếu AS cho phép và mô hình trạng thái phù hợp; tránh vô hiệu hóa lâu một token vì kết quả sai ngữ cảnh.
5. **Nhiều instance:** Cache ở RS A và RS B có thể hết hạn ở thời điểm khác nhau; đo thời gian nhận biết thu hồi ở **instance chậm nhất**.
6. **Giảm tải đồng thời:** Có thể gộp các truy vấn introspection đồng thời cho cùng khóa tin cậy hoặc giới hạn đồng thời; vẫn phải bảo vệ mỗi request bằng cùng chính sách xác thực.

Đừng áp dụng các chiến lược “cache vô hạn đến khi có sự kiện thông báo” nếu không có cơ chế chắc chắn về sự kiện bị mất, đồng bộ lại và điều kiện từ chối khi dữ liệu trạng thái không đủ tin cậy.

## 10. Khả năng chịu lỗi của hệ thống introspection

Introspection thêm một phụ thuộc chạy thời gian thực giữa RS và AS. Khi mạng chậm, AS quá tải hoặc introspection endpoint không khả dụng, API được bảo vệ phải xử lý rõ ràng.

| Tình huống | Hành vi RS nên cân nhắc | Lý do |
|---|---|---|
| AS trả `active: false` hợp lệ | Từ chối token. | Token không hoạt động trong ngữ cảnh tra cứu. |
| AS trả 401 do credentials RS sai | Từ chối xử lý request; cảnh báo cấu hình/hạ tầng. | Không có kết quả xác minh token. |
| AS trả 5xx hoặc timeout | Không cấp quyền khi chưa xác minh; có thể trả 503. | Lỗi phụ thuộc không tương đương xác nhận token hợp lệ. |
| Body thiếu `active` hoặc sai kiểu | Coi phản hồi không đáng tin; không cấp quyền. | Không thể sử dụng dữ liệu sai hợp đồng. |
| Cache còn hạn và được cho phép | Có thể dùng theo chính sách đã được phê duyệt. | TTL hữu hạn đã tính đến cửa sổ thu hồi. |
| Cache đã hết hạn, AS lỗi | Mặc định **fail closed**. | Không được dùng kết quả cũ vô thời hạn. |

Các cơ chế vận hành hữu ích:

- **Timeout hữu hạn** cho kết nối và phản hồi; không để request treo vô hạn.
- **Retry có giới hạn và backoff**, tránh làm AS quá tải thêm; không lặp vô hạn.
- **Connection pooling và giới hạn concurrency** để dùng kết nối hiệu quả.
- **Circuit breaker** để tránh bão request vào dịch vụ introspection đang lỗi, đồng thời đảm bảo request vẫn chịu chính sách từ chối an toàn.
- **Metrics và cảnh báo:** độ trễ, tỷ lệ `active: false`, tỷ lệ cache hit/miss, lỗi 401 do RS auth, 429/5xx, timeout và thời điểm đồng bộ trạng thái.
- **Kiểm thử chaos/failure:** AS mất kết nối, DNS/TLS lỗi, response JSON sai, dữ liệu cache stale, một instance AS chưa đồng bộ thu hồi.

Có thể có hệ thống chấp nhận dùng cache quá hạn trong sự cố vì mục tiêu liên tục dịch vụ, nhưng đó là **quyết định chấp nhận rủi ro cụ thể**. Nếu triển khai, phải quy định rõ loại endpoint, thời gian tối đa, bằng chứng dữ liệu cache và cách kiểm toán; không nên mặc định dùng cho giao dịch nhạy cảm.

## 11. Các ranh giới bảo mật và quyền riêng tư

### 11.1. Bảo vệ introspection endpoint

- AS cần **xác thực/ủy quyền** thành phần introspect, áp dụng nguyên tắc ít quyền nhất.
- AS chỉ nên trả metadata phù hợp với RS được xác thực. Không để một RS dùng introspection như “API tìm kiếm người dùng” hoặc tra cứu tùy ý các token của hệ thống khác.
- Cấu hình **TLS, xác thực máy chủ và quản lý credentials** an toàn; không gửi bí mật qua các kênh không được bảo vệ.
- Cân nhắc **rate limit**, audit truy cập introspection và chống lạm dụng, nhưng không ghi toàn bộ token hoặc dữ liệu nhạy cảm vào log.
- Có thể dùng client authentication, mTLS hoặc phương thức phù hợp với AS; đừng giả định mọi AS cung cấp chính xác một cách xác thực.

### 11.2. Bảo vệ Resource Server

- Không chấp nhận phản hồi introspection do Client gửi thay cho AS, dù JSON có `active: true`.
- Không cho Client cấu hình AS/URL introspection tùy ý, tránh tấn công đưa RS gọi các địa chỉ nội bộ (**SSRF**).
- Không dùng trường `scope` không tin cậy từ input request; scope để phân quyền phải đến từ AS tin cậy hoặc nguồn đã được thiết kế.
- Nếu token có audience dành cho API khác, từ chối ngay cả khi `active: true`.
- Phân quyền nghiệp vụ vẫn bắt buộc: `orders:read` không cho phép xem đơn hàng của mọi người.
- Xác minh cấu trúc response đúng schema, giới hạn kích thước và xử lý nội dung lỗi không đáng tin.

### 11.3. Log, trace và theo dõi sự cố

Token và thông tin xác thực của RS là bí mật. Không ghi:

~~~text
Authorization: Bearer opq_L8xN4sW3qR7yT5aK2dP9
token=opq_L8xN4sW3qR7yT5aK2dP9
Authorization: Basic <credentials-cua-resource-server>
~~~

Các dòng trên chỉ là **minh họa dữ liệu cần được loại khỏi log**. Để điều tra sự cố, có thể dùng request ID, AS ID, endpoint, kết quả active, mã lỗi, độ trễ và dấu vết tương quan **không tiết lộ token**. Nếu buộc phải đối chiếu nhiều lần sử dụng cùng token, hãy dùng dấu nhận diện một chiều có khóa và giới hạn truy cập theo quy trình bảo mật, tránh lưu giá trị token thô.

## 12. So sánh introspection và xác minh JWT tại chỗ

**Opaque và JWT** nói về định dạng/cách bên nhận diễn giải token. **Introspection** nói về cơ chế lấy trạng thái từ nguồn có thẩm quyền.

| Câu hỏi | Opaque access token + introspection | JWT access token + xác minh chữ ký cục bộ |
|---|---|---|
| RS biết token còn hoạt động thế nào? | Hỏi AS hoặc dùng kết quả introspection còn hạn. | Kiểm tra chữ ký, issuer, audience, thời hạn và các claim liên quan. |
| RS biết token đã bị thu hồi trước hạn thế nào? | Thường nhận `active: false` khi hỏi lại AS. | Không biết chỉ qua chữ ký/exp; cần denylist, phiên, sự kiện hoặc introspection bổ sung. |
| Độ trễ xác minh | Có thể tốn mạng/IO; cache giảm chi phí. | Chủ yếu là xử lý cục bộ và khóa xác minh tin cậy. |
| Khả năng phục vụ khi AS lỗi | Phụ thuộc cache/chính sách lỗi nếu cần hỏi AS. | Có thể tiếp tục với khóa/cấu hình tin cậy và JWT còn hạn. |
| Quyền scope/audience | RS kiểm tra trên metadata tin cậy. | RS kiểm tra claim đã được xác minh. |

**JWT cũng có thể được introspect** nếu AS hỗ trợ. Ngược lại, opaque token không nhất thiết bắt buộc gọi HTTP introspection từng request nếu hệ thống có cách kiểm tra trạng thái tin cậy khác. Không nên suy luận tính năng thu hồi từ tên token mà bỏ qua cache và cách RS xác minh.

Một hệ thống yêu cầu **thu hồi nhanh**, kiểm soát quyền tập trung và thay đổi trạng thái linh hoạt thường thấy lợi ích từ introspection. Hệ thống yêu cầu **độ trễ tối thiểu và ít phụ thuộc AS khi gọi API** có thể ưu tiên xác minh JWT cục bộ với token ngắn hạn hoặc bổ sung cơ chế thu hồi. Cả hai phải đáp ứng yêu cầu bảo vệ API thực tế.

## 13. Tình huống thiết kế: orders-api

Giả sử một doanh nghiệp có **shopping-web** là Client, **orders-api** là RS và **auth.example.test** là AS.

**Yêu cầu nghiệp vụ:**

- Chỉ token đang hoạt động mới được gọi API.
- Endpoint `GET /orders/{id}` đòi hỏi scope **orders:read**.
- Token phải dành cho **orders-api**.
- Người dùng chỉ được xem đơn hàng của mình hoặc đơn hàng được chia sẻ hợp lệ.
- Khi người dùng thu hồi phiên, RS phải nhận biết trạng thái trong **tối đa 15 giây** với điều kiện AS đồng bộ đúng cam kết.

**Thiết kế tham khảo:**

1. AS phát opaque access token có thời hạn rõ ràng.
2. RS dùng introspection qua TLS và xác thực của RS; chỉ tin endpoint AS cấu hình.
3. RS cache kết quả `active: true` tối đa **10 giây**, và không quá thời hạn token nếu biết `exp`.
4. RS kiểm tra active, audience, scope và phân quyền đơn hàng ở mỗi request (từ kết quả xác minh còn hạn).
5. Khi AS không thể xác minh, RS không tự cho phép; giám sát lỗi và trả phản hồi phù hợp.
6. Hệ thống đo độ trễ đồng bộ của AS và của mọi instance RS, chứng minh tổng trễ trong giới hạn 15 giây. **TTL cache 10 giây đơn lẻ không đủ chứng minh toàn hệ thống đáp ứng 15 giây.**

### Bộ kịch bản kiểm thử cần có

| Kịch bản | Kết quả kỳ vọng |
|---|---|
| Token hợp lệ, đúng aud/scope, đúng chủ đơn | API cho phép. |
| Token đã thu hồi, RS cache vừa hết hạn | Introspection trả inactive, API từ chối. |
| Token hết hạn nhưng cache chưa hết TTL cấu hình | RS không tiếp tục chấp nhận qua exp. |
| Token active nhưng aud là `payments-api` | API từ chối. |
| Token active nhưng thiếu `orders:read` | API từ chối do thiếu quyền. |
| Token active, scope đúng nhưng đơn hàng của người khác | API từ chối theo chính sách dữ liệu. |
| AS trả 200 nhưng `active` thiếu/sai kiểu | RS không cho phép truy cập. |
| AS trả 401 do RS cấu hình sai secret | RS báo lỗi phụ thuộc/cấu hình; không coi token tự động sai hoặc hợp lệ. |
| AS timeout và cache đã hết hạn | RS từ chối theo chính sách lỗi; không dùng cache vô hạn. |
| Nhiều instance RS có cache ở các thời điểm khác nhau | Giới hạn trễ thu hồi vẫn được đo và đáp ứng trên mọi instance. |

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Sửa lại |
|---|---|
| “Introspection là giải mã opaque token.” | Là **hỏi AS về trạng thái/metadata**; không yêu cầu RS đọc cấu trúc token. |
| “HTTP 200 từ AS đồng nghĩa token hợp lệ.” | Phải kiểm tra **active**; `active: false` cũng thường đi cùng HTTP 200. |
| “active true là được truy cập mọi endpoint.” | RS còn kiểm tra scope, audience, thời gian và phân quyền dữ liệu. |
| “Introspection tự thu hồi token.” | Thu hồi là cơ chế khác (ví dụ RFC 7009); introspection đọc trạng thái. |
| “Introspection luôn trả tất cả claim.” | Ngoài **active**, nhiều trường metadata là tùy chọn hoặc bị hạn chế. |
| “Mọi Client đều được gọi endpoint introspection.” | Endpoint cần được bảo vệ và chỉ bên được ủy quyền mới có thể dùng. |
| “Cache làm thu hồi vẫn tức thời.” | Cache kéo dài cửa sổ RS dùng dữ liệu token còn hiệu lực trước đó. |
| “AS timeout thì token chắc là sai.” | Đây là lỗi không xác minh được; cần xử lý như lỗi phụ thuộc, không tự gán trạng thái. |
| “JWT không bao giờ introspect được.” | JWT có thể được introspect nếu AS hỗ trợ và hệ thống cần kiểm tra trạng thái. |

## 15. Tự kiểm tra kiến thức

1. Vì sao RS không thể xác minh opaque token chỉ bằng cách “decode” chuỗi token?
2. AS trả **HTTP 200** và body `{"active":false}`. RS phải quyết định gì?
3. Nếu AS trả `active: true` nhưng không có `scope`, trong khi endpoint yêu cầu `orders:read`, RS nên xử lý ra sao?
4. Resource Server và Client có cần dùng chung credential để gọi introspection không? Vì sao?
5. Một RS cache introspection 45 giây. Token bị thu hồi ngay sau một lần cache hợp lệ. Điều này ảnh hưởng thế nào đến thời gian thu hồi có hiệu lực?
6. Token active và đúng scope nhưng có audience của một API khác. RS nên cho phép không?
7. Endpoint introspection timeout; vì sao trả 503 có thể đúng hơn việc tự cho rằng token không hợp lệ?
8. Nêu khác biệt về mục đích giữa **token introspection**, **token revocation** và **token refresh**.
9. Nếu hệ thống muốn thu hồi token trên mọi instance RS trong tối đa 5 giây, cần kiểm tra những nguồn độ trễ nào ngoài TTL cache?

**Ghi nhớ:** Token introspection cho phép Resource Server hỏi Authorization Server **token đang hoạt động hay không** và nhận **metadata được phép tiết lộ**. Một kết quả `active: true` chỉ là điểm khởi đầu: RS còn phải thực thi scope, audience, thời hạn và phân quyền dữ liệu. Chất lượng thiết kế phụ thuộc vào **bảo vệ endpoint, chính sách cache, giới hạn trễ thu hồi và cách xử lý lỗi khi AS không sẵn sàng**.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
