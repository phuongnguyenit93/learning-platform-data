# Bearer token và rủi ro khi người khác sở hữu token

Khi một hệ thống gọi API, nó thường cần chứng minh rằng mình đã được xác thực và có quyền thực hiện yêu cầu. Một cách phổ biến là gửi **access token theo cơ chế Bearer** trong HTTP request. Cơ chế này dễ tích hợp vì client chỉ cần đính kèm token hợp lệ vào mỗi yêu cầu. Nhưng chính sự đơn giản đó dẫn tới rủi ro quan trọng: **bất kỳ bên nào nắm được bearer token hợp lệ đều có thể sử dụng nó như người sở hữu hợp pháp, trong phạm vi quyền của token**, trừ khi có một cơ chế bảo vệ bổ sung.

Bài học thuộc chương **Danh tính, xác thực và thông tin bí mật** của module **INTEGRATION_API_FUNDAMENTALS**. Khi thiết kế API như hợp đồng giao tiếp giữa các hệ thống, cần hiểu token đại diện cho danh tính và quyền gì, token được chuyển đi và lưu ở đâu, server phải xác minh điều gì, cùng cách giảm tác hại nếu token lọt vào tay người khác.

## 1. Bearer token là gì?

*Bearer* có nghĩa là “người mang theo”. **Bearer token** là một thông tin xác thực mà **quyền sử dụng dựa trên việc xuất trình token**. Với OAuth 2.0, access token dạng bearer được mô tả trong **RFC 6750**. Resource server nhận token và quyết định chấp nhận request sau khi xác thực token, kiểm tra phạm vi sử dụng và phân quyền theo hợp đồng.

Ví dụ gọi API đơn hàng:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

**Authorization** là HTTP request header, **Bearer** là tên cơ chế xác thực và **access-token** là giá trị bí mật được cấp cho client. Trong ví dụ này, chuỗi trong dấu ngoặc nhọn chỉ là ký hiệu minh họa; không phải một token thực.

Quy trình tổng quát:

~~~mermaid
sequenceDiagram
    participant C as Client tích hợp
    participant AS as Authorization Server
    participant RS as Resource Server / API
    C->>AS: Xác thực client hoặc người dùng theo luồng được hỗ trợ
    AS-->>C: Cấp access token với phạm vi sử dụng
    C->>RS: GET /orders + Authorization: Bearer token
    RS->>RS: Xác thực token, kiểm tra quyền và tài nguyên
    RS-->>C: Trả dữ liệu hoặc lỗi 401/403
~~~

Trong hệ thống dùng OAuth 2.0, authorization server thường cấp token, còn API đóng vai trò resource server xác minh token. Trong hệ thống đơn giản hơn, cùng một dịch vụ có thể đảm nhiệm nhiều vai trò. Sơ đồ minh họa luồng tin cậy; không quy định cụ thể client dùng *authorization code*, *client credentials* hay luồng cấp token nào khác.

### 1.1. Token không nhất thiết có định dạng JWT

**Bearer** nói về **cách chứng minh quyền bằng việc sở hữu token**, không quy định cấu trúc byte bên trong:

| Dạng access token | Đặc điểm | API có thể xác minh bằng cách nào? |
| --- | --- | --- |
| **Opaque token** | Chuỗi không mang ý nghĩa công khai đối với client | Tra cứu trạng thái hoặc dùng cơ chế introspection mà hệ thống hỗ trợ |
| **JWT access token** | Token có các thành phần header, payload, signature | Kiểm tra chữ ký cùng các claim và chính sách áp dụng |
| **Định dạng riêng** | Do hệ thống phát hành định nghĩa | Theo cơ chế xác minh được công bố nội bộ cho resource server |

Một JWT được ký **không mặc nhiên được mã hóa**. Phần payload của JWT thông thường có thể giải mã để đọc mà không cần khóa bí mật. Không nên đặt mật khẩu, khóa API hay dữ liệu cá nhân nhạy cảm vào JWT chỉ vì token có chữ ký.

Ngược lại, một opaque token khó đọc nội dung cũng **không an toàn trước việc bị đánh cắp**: kẻ nắm token không cần hiểu cấu trúc token để đưa nó vào header **Authorization**.

### 1.2. Bearer token khác gì mật khẩu, API key và refresh token?

| Thông tin | Mục đích điển hình | Điều phải bảo vệ |
| --- | --- | --- |
| **Mật khẩu** | Xác thực một tài khoản với hệ thống định danh | Không để lộ; tránh dùng lại trực tiếp ở nhiều API |
| **API key** | Nhận diện client hoặc cấp quyền gọi API theo thiết kế của dịch vụ | Nếu chỉ cần trình ra để dùng được, nó cũng mang rủi ro giống thông tin bearer |
| **Access token** | Cho phép truy cập tài nguyên với quyền/phạm vi và thời hạn được cấp | Không để lộ trong lúc còn hiệu lực |
| **Refresh token** | Xin access token mới theo chính sách authorization server | Có thể sống lâu hơn access token; cần bảo vệ đặc biệt, xoay vòng/giới hạn theo khả năng hệ thống |
| **ID token** (OpenID Connect) | Cung cấp khẳng định về sự kiện xác thực người dùng cho client | Không dùng thay access token để gọi API chỉ vì nó cũng có dạng JWT |

**Bearer là một tính chất bảo mật, không phải tên một loại chuỗi cụ thể.** Một API key được chấp nhận chỉ dựa trên việc trình ra cũng có nguy cơ bị phát lại khi người khác có khóa; JWT chỉ trở thành bearer khi hệ thống chấp nhận nó theo cơ chế đó.

## 2. Vì sao người khác sở hữu token lại là rủi ro lớn?

Giả sử hệ thống kế toán A có quyền đọc đơn hàng từ API bán hàng. A nhận một access token có thể gọi **GET /v1/orders** trong 10 phút. Token vô tình xuất hiện trong log của ứng dụng và log được chia sẻ ngoài phạm vi dự kiến.

Nếu token còn hợp lệ và không bị ràng buộc với bên gửi, người đọc được log có thể trình token với API. API thông thường chỉ biết **token hợp lệ**, chứ không thể chỉ dựa vào token bearer để xác nhận **request được gửi bởi đúng chương trình A**. Đó là nguy cơ **token theft và token replay** (đánh cắp và sử dụng lại token).

~~~mermaid
flowchart LR
    A[Client A được cấp access token] -->|Gửi bearer token hợp lệ| API[Resource Server]
    A -->|Ghi nhầm token vào log| L[Hệ thống log]
    L -->|Bị xem hoặc bị lộ| X[Bên không được phép]
    X -->|Trình lại cùng bearer token| API
    API -->|Kiểm tra hiệu lực và quyền của token| R{Được phép theo token?}
    R -->|Có| D[Có thể truy cập trong phạm vi token]
~~~

**Những điều cần nhớ:**

- Bên sử dụng lại token **không nhất thiết cần biết mật khẩu** của người dùng hoặc client đã nhận token.
- Việc token được **ký đúng** giúp server phát hiện token bị sửa, nhưng **không chứng minh người gửi hiện tại là người được cấp token**.
- Token chỉ có quyền đọc vẫn có thể gây **rò rỉ dữ liệu**; token có quyền ghi/xóa có thể tạo **thay đổi trái phép**.
- Token hết hạn, bị thu hồi hoặc bị giới hạn phạm vi sẽ giảm cơ hội lạm dụng; các biện pháp này **không làm token đã lộ trở nên vô hại ngay lập tức** nếu token còn được chấp nhận.
- Nếu API sử dụng thêm **sender-constrained token** (ví dụ ràng buộc với khóa chứng minh quyền sở hữu), bên có mỗi chuỗi token có thể chưa đủ điều kiện sử dụng. Đây là **cơ chế khác với bearer thuần** và đòi hỏi cả phía cấp lẫn resource server cùng hỗ trợ.

### 2.1. Rủi ro tăng theo quyền, thời gian và phạm vi

Để đánh giá hậu quả khi token lộ, cần xét ít nhất bốn chiều:

| Chiều | Token rủi ro thấp hơn | Token rủi ro cao hơn |
| --- | --- | --- |
| **Thời hạn** | Hết hạn nhanh | Có thể dùng trong thời gian dài |
| **Quyền** | Chỉ đọc tài nguyên cần thiết | Có quyền ghi, xóa hoặc quản trị |
| **Phạm vi tài nguyên** | Một API, một tổ chức/tenant và một tập dữ liệu nhỏ | Nhiều API, nhiều tenant hoặc dữ liệu toàn hệ thống |
| **Khả năng thu hồi** | Có cơ chế vô hiệu hóa và kiểm tra kịp thời | Token tự chứa còn hiệu lực lâu, không có đường thu hồi khả dụng |

Một token có thời hạn 5 phút không hoàn toàn an toàn: trong 5 phút đó, một script có thể gửi nhiều request. Ngược lại, phạm vi quyền hẹp giảm thiệt hại nếu sự cố xảy ra. Cách thiết kế tốt kết hợp **nhiều giới hạn** và cơ chế phát hiện lạm dụng thay vì đặt niềm tin vào một biện pháp đơn lẻ.

## 3. Những nơi bearer token thường bị lộ

Token là **secret** theo ngữ cảnh sử dụng. Đường truyền, bộ nhớ, log, hệ thống lưu trữ và quy trình vận hành đều nằm trong phạm vi bảo vệ:

| Nơi có thể lộ | Tình huống | Biện pháp phù hợp |
| --- | --- | --- |
| **HTTP không mã hóa** | Token bị đọc trên đường truyền | Bắt buộc **HTTPS/TLS** và xác minh máy chủ đúng cách |
| **URL/query string** | Token xuất hiện trong lịch sử trình duyệt, log máy chủ, referrer, hệ thống phân tích | Gửi token qua **Authorization** header; không đưa vào URL |
| **Application/gateway logs** | Middleware ghi toàn bộ request header | Che hoặc loại bỏ **Authorization**, cookie xác thực và các secret khác |
| **Exception hoặc debug trace** | In giá trị biến khi lỗi, gửi telemetry thô | Redact secret và kiểm soát dữ liệu được xuất ra công cụ quan sát |
| **Mã nguồn, cấu hình, CI/CD** | Commit token hoặc in token trong log build | Dùng kho secret phù hợp, phân quyền, xoay vòng khi nghi ngờ lộ |
| **Trình duyệt** | XSS hoặc extension có quyền đọc token trong JavaScript | Chống XSS, giảm khả năng JavaScript truy cập credential, cân nhắc BFF |
| **Kho lưu trữ trên máy/thiết bị** | Token nằm trong file, local storage hoặc backup không được bảo vệ | Dùng cơ chế lưu trữ bí mật của nền tảng; giới hạn quyền truy cập |
| **Kênh hỗ trợ/ticket/chat** | Người vận hành dán request cURL chứa token | Dùng ví dụ đã ẩn token và quy trình kiểm soát chia sẻ |
| **Dịch vụ trung gian** | Reverse proxy hoặc agent giám sát nhìn thấy header | Giảm bên nhận secret, kiểm soát quyền và chính sách ghi log |

### 3.1. Tránh đưa token vào URI

Ví dụ không nên thiết kế:

~~~http
GET /v1/orders?access_token=SECRET_VALUE HTTP/1.1
~~~

Token trong query dễ bị ghi lại ở nhiều hệ thống, dù endpoint chạy HTTPS. RFC 6750 có mô tả các phương pháp truyền bearer token, nhưng khuyến nghị cách dùng **Authorization: Bearer** và cảnh báo không dùng phương án query string nếu có thể. Trong hợp đồng API hiện đại, **tránh nhận token qua query parameter** là lựa chọn an toàn và dễ kiểm soát hơn.

Không nên đặt token trong **fragment**, local URL hay tên file rồi kỳ vọng nó không bị lộ ở các lớp khác. Nếu một cơ chế token trên URL có mục đích đặc biệt (ví dụ liên kết tải xuống được ký với thời hạn và phạm vi rất hẹp), đó là một **thiết kế cấp quyền riêng**, cần mô hình đe dọa và biện pháp bảo vệ cụ thể.

### 3.2. Token trong cookie và trong JavaScript

Với ứng dụng web chạy trên trình duyệt, không có một cách lưu duy nhất phù hợp cho mọi kiến trúc:

- **Lưu access token trong JavaScript memory**: tránh lưu bền vững nhưng token vẫn có thể bị lấy nếu mã JavaScript độc hại chạy trong cùng ngữ cảnh (XSS). Token cũng mất khi trang được tải lại, cần cơ chế khôi phục phiên làm việc thích hợp.
- **localStorage/sessionStorage**: dễ dùng nhưng JavaScript trong cùng origin có thể đọc; XSS có thể lấy token. Không nên xem đây là kho bí mật an toàn chỉ vì dữ liệu nằm trong trình duyệt.
- **Cookie HttpOnly; Secure; SameSite phù hợp**: giảm khả năng JavaScript đọc giá trị cookie; **không tự loại bỏ nguy cơ CSRF**, và XSS vẫn có thể thực hiện hành động dưới phiên hiện có. Cần kiểm soát CSRF, origin, CORS và quyền theo thiết kế.
- **Backend-for-Frontend (BFF)**: backend giữ access token, trình duyệt chỉ giữ session cookie bảo vệ phù hợp. Cách này giảm việc token API trực tiếp đi vào môi trường JavaScript, nhưng vẫn phải chống CSRF, session hijacking và các rủi ro của backend.

**Bearer token trong Authorization header** được client chủ động đính kèm; còn **cookie** có thể được trình duyệt tự gửi theo quy tắc cookie. Vì vậy không được đánh đồng cơ chế lưu cookie với việc sử dụng Authorization bearer, hoặc kết luận rằng **SameSite** là giải pháp cho mọi trường hợp.

## 4. Resource server phải xác minh token như thế nào?

Việc có một chuỗi trong header **Authorization** chưa chứng minh gì. API phải xác minh token bằng cơ chế phù hợp với loại token đã được cấp, **trước khi dùng các claim hoặc ID trong token để quyết định truy cập**.

### 4.1. Quy trình kiểm tra phía API

Ví dụ checklist cho một API nhận bearer token:

1. **Kiểm tra HTTPS/TLS** được sử dụng trong các đường truyền cần thiết; không chấp nhận secret qua kết nối yếu hoặc không được xác thực theo chính sách.
2. **Đọc đúng thông tin xác thực** theo hợp đồng, ví dụ một trường **Authorization: Bearer ...** hợp lệ; từ chối trường hợp nhập nhằng hoặc sai cú pháp theo chính sách.
3. **Xác minh tính hợp lệ của token**: chữ ký và bộ tham số JWT được cho phép, hoặc đối chiếu opaque token với nguồn có thẩm quyền; không chỉ giải mã payload.
4. **Kiểm tra issuer và audience** khi token có những thuộc tính này theo hợp đồng; token cấp cho API A không mặc nhiên dùng được với API B.
5. **Kiểm tra thời gian hiệu lực và trạng thái** như **exp**, **nbf**, revoked/inactive nếu hệ thống hỗ trợ. Mức dung sai đồng hồ phải được xác định và nhỏ.
6. **Kiểm tra scope/quyền của token** tương ứng thao tác, chẳng hạn **orders:read** cho đọc đơn hàng.
7. **Kiểm tra phân quyền trên tài nguyên cụ thể**, như tenant, chủ sở hữu, chi nhánh và trạng thái; scope rộng không thể thay thế kiểm tra quyền từng bản ghi.
8. **Chỉ sau khi vượt các bước trên** mới thực hiện nghiệp vụ và trả response đúng hợp đồng.

Kiểm tra phân quyền không được thực hiện duy nhất ở gateway nếu backend vẫn có đường truy cập trực tiếp hoặc các dữ liệu/quan hệ riêng chưa được xác minh. Các thành phần trong kiến trúc cần thống nhất ranh giới tin cậy và trách nhiệm kiểm tra.

### 4.2. Ví dụ claims của JWT access token

Đây là **payload JSON minh họa**, không phải JWT đã ký và không thể dùng để truy cập API:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "svc_accounting",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "iat": 1795766400,
  "nbf": 1795766400,
  "exp": 1795767000,
  "tenant_id": "tenant_42"
}
~~~

Trong ví dụ, **iss** là bên phát hành, **sub** là chủ thể, **aud** là đối tượng nhận token dự kiến, **scope** giới hạn thao tác và **exp** là thời điểm hết hạn theo Unix timestamp. Thuộc tính **tenant_id** là claim riêng, chỉ đáng tin khi token đã được xác minh và bên phát hành được phép khẳng định phạm vi đó.

API không được giả định các claim bắt buộc giống hệt nhau trong mọi hệ thống OAuth. Những gì phải kiểm tra phụ thuộc **profile token, authorization server, hợp đồng API và thư viện xác thực**. Với JWT, phải dùng thư viện xác thực được cấu hình **thuật toán cho phép**, nguồn khóa tin cậy, issuer/audience đúng và các điều kiện liên quan; không chấp nhận thuật toán do token tự đề xuất một cách mù quáng.

Không nên sử dụng **JWT ID token** làm access token chỉ vì các claim của nó có vẻ đủ: ID token có đối tượng nhận và ý nghĩa khác, thường hướng tới client đăng nhập, không phải resource server.

### 4.3. Scope vẫn chưa đủ cho phân quyền

Một access token chứa **scope: orders:read** có thể cho phép gọi **GET /orders**, nhưng không tự quyết định người gọi được đọc **mọi đơn hàng của mọi tenant**.

~~~text
Token hợp lệ + scope orders:read
                  |
                  v
Kiểm tra order_id có tồn tại trong phạm vi được phép
                  |
          +-------+--------+
          |                |
     Có quyền          Không có quyền
          |                |
    Trả dữ liệu      Từ chối theo chính sách
~~~

Để tránh lỗ hổng truy cập đối tượng ngoài quyền (thường liên quan đến **BOLA/IDOR**), server phải kiểm tra quan hệ giữa chủ thể, tenant, tài nguyên và hành động **ở mỗi request**. Việc một ID khó đoán không phải hàng rào phân quyền.

## 5. Ví dụ lỗi HTTP khi token thiếu, không hợp lệ hoặc thiếu quyền

Client cần phân biệt ba tình huống vì cách phục hồi khác nhau:

### 5.1. Không gửi thông tin xác thực

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

Response có thể là:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Yêu cầu cần access token hợp lệ."
}
~~~

Mã **401 Unauthorized** nghĩa là request chưa được xác thực hợp lệ theo cơ chế áp dụng; header **WWW-Authenticate** công bố thử thách xác thực. Không nên chứa token hoặc secret thực trong response.

### 5.2. Token đã hết hạn hoặc không được chấp nhận

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401,
  "code": "ACCESS_TOKEN_INVALID"
}
~~~

Với token đã hết hạn, client có thể đi qua luồng lấy access token mới **nếu hợp đồng và bối cảnh xác thực cho phép**; cần giới hạn số lần thử lại để tránh vòng lặp lấy token vô tận. Nếu token bị thu hồi vì sự cố, client không nên âm thầm bỏ qua chính sách thu hồi.

### 5.3. Token hợp lệ nhưng thiếu quyền

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "ORDERS_WRITE_SCOPE_REQUIRED"
}
~~~

Lỗi **403 Forbidden** biểu thị resource server hiểu yêu cầu nhưng không cho phép thao tác. Ví dụ trên áp dụng cho endpoint **yêu cầu orders:write**; client chỉ có quyền đọc không nên thử gửi lại cùng token với hy vọng được chấp nhận. Server phải tránh công bố chi tiết quyền hoặc tài nguyên nhạy cảm không phù hợp; tùy chính sách có thể dùng **404 Not Found** để không tiết lộ sự tồn tại của tài nguyên.

Theo RFC 6750, các giá trị **invalid_token** và **insufficient_scope** trong **WWW-Authenticate** có ý nghĩa xác định. Trường **code** trong JSON là **mở rộng theo hợp đồng riêng**, không phải trường bắt buộc của RFC.

## 6. Hạn chế tác hại khi bearer token bị lộ

Không có cấu hình đơn lẻ nào bảo đảm token không thể bị đánh cắp. Thiết kế API đáng tin cậy sử dụng các lớp kiểm soát có tác dụng khác nhau.

| Kiểm soát | Mục đích | Giới hạn cần hiểu |
| --- | --- | --- |
| **HTTPS/TLS** | Ngăn nghe lén và sửa đổi trên đường truyền | Không bảo vệ token khi đã bị log ra hoặc lộ trong ứng dụng |
| **Thời hạn access token ngắn** | Giảm khoảng thời gian một token bị lộ có thể bị dùng | Không ngăn sử dụng trái phép trước thời điểm hết hạn |
| **Scope tối thiểu** | Giảm loại thao tác có thể thực hiện | Vẫn cần phân quyền từng tài nguyên và tenant |
| **Audience giới hạn** | Ngăn dùng token đúng chuẩn nhưng cấp cho API khác | Chỉ hiệu quả khi resource server kiểm tra audience |
| **Lưu secret an toàn** | Giảm khả năng rò rỉ tại client, CI/CD và cấu hình | Không thay thế kiểm soát XSS và quyền truy cập ứng dụng |
| **Redaction trong log** | Tránh rò rỉ token qua observability và hỗ trợ | Cần kiểm tra trên mọi lớp ghi log, không chỉ mã ứng dụng |
| **Thu hồi/rotation** | Giảm thời gian token hoặc credential tiếp tục sử dụng sau sự cố | Tốc độ hiệu lực phụ thuộc mô hình xác minh và cache |
| **Phát hiện bất thường và rate limit** | Phát hiện/giới hạn một số mẫu truy cập lạm dụng | Không phải bằng chứng chắc chắn xác định đúng chủ token |
| **Sender-constrained token** | Yêu cầu chứng minh thêm quyền sử dụng token | Chỉ có tác dụng khi phía cấp và resource server triển khai/xác minh đúng |

### 6.1. Scope nhỏ, audience đúng và thời gian ngắn

Ví dụ ứng dụng kế toán chỉ đọc đơn hàng:

~~~json
{
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "sub": "svc_accounting",
  "tenant_id": "tenant_42"
}
~~~

Token trên không nên được chấp nhận để **POST /orders/{id}/cancel** hoặc truy cập **API thanh toán** nếu chúng nằm ngoài phạm vi quyền/audience. Server kiểm tra chặt chẽ là điều kiện tiên quyết. Không nên cấp **orders:admin** chỉ vì thao tác cấp quyền tối thiểu làm quy trình tích hợp phức tạp hơn.

### 6.2. Thu hồi token và những giới hạn thực tế

Token opaque thường có thể được vô hiệu hóa bằng cách thay đổi trạng thái ở nơi phát hành/tra cứu, nhưng resource server có thể có cache xác minh nên hiệu lực thu hồi không phải lúc nào cũng tức thì.

JWT tự chứa thường có thể được resource server xác minh offline bằng chữ ký và thời hạn. Nếu không có một cơ chế kiểm tra trạng thái thu hồi, **JWT vẫn có thể được chấp nhận cho đến khi hết hạn** dù người dùng đã đăng xuất hoặc quyền vừa bị thay đổi. Có thể áp dụng lifetime ngắn, denylist, version của phiên, kiểm tra token status hoặc cơ chế khác tùy kiến trúc.

**Đổi khóa ký JWT** có thể ảnh hưởng đến nhiều token hợp lệ, vì vậy không phải cách thu hồi một token đơn lẻ trong mọi tình huống. Khi xử lý sự cố, đội vận hành phải biết token được xác minh thế nào và **thời gian lớn nhất để quyết định thu hồi lan tới tất cả resource server**.

### 6.3. Sender-constrained access token

Với **bearer thuần**, chuỗi token đủ để một bên có thể xuất trình nó. Một số kiến trúc có nhu cầu cao hơn sử dụng token ràng buộc với bên gửi, chẳng hạn:

- **Mutual TLS (mTLS) sender-constrained tokens**: token được liên kết với chứng chỉ của client theo profile phù hợp; resource server kiểm tra liên kết này khi xử lý request.
- **DPoP (Demonstrating Proof of Possession)**: client gửi proof được ký bằng khóa riêng cho request; server kiểm tra proof, ràng buộc token và các điều kiện chống phát lại theo profile.

Những cơ chế này giảm khả năng **chỉ có được chuỗi token là sử dụng được**, nhưng cũng tăng yêu cầu quản lý khóa, cấu hình client và kiểm tra ở server. Chúng không tự giải quyết toàn bộ rủi ro trên một client đã bị chiếm quyền kiểm soát: mã độc có thể sử dụng khóa hoặc môi trường gửi request hợp lệ trong phạm vi bị xâm nhập.

Không nên tự chế một header như **X-Device-Id** rồi gọi đó là proof-of-possession. Một định danh thiết bị có thể bị sao chép không chứng minh quyền giữ khóa mật mã.

## 7. Tích hợp giữa các hệ thống: bảo vệ token suốt vòng đời

Khi một service chạy theo lịch dùng OAuth client credentials để gọi API khác, các thao tác thường gồm:

1. Service được cấu hình **client identity** và cơ chế xác thực hợp lệ với authorization server.
2. Service yêu cầu access token cho đúng **audience/resource** và quyền tối thiểu cần thiết, theo profile của hệ thống.
3. Service giữ token trong bộ nhớ hoặc kho phù hợp với vòng đời của tiến trình, không ghi token vào log.
4. Service gọi API đích qua HTTPS và gửi token trong **Authorization** header.
5. Khi token hết hạn, service xin token mới theo chính sách; khi gặp **403**, không tự tăng scope hoặc thử token của tài khoản quản trị.
6. Khi kết thúc hoặc xảy ra sự cố, service và đội vận hành thực hiện thu hồi/rotation theo khả năng của bên phát hành và hợp đồng tích hợp.

Ví dụ TypeScript minh họa cách truyền token từ một nguồn đã được quản lý:

~~~typescript
type AccessTokenProvider = {
  getToken(): Promise<string>;
};

async function getOrder(
  orderId: string,
  tokenProvider: AccessTokenProvider
): Promise<unknown> {
  const token = await tokenProvider.getToken();

  const response = await fetch(
    "https://api.example.test/v1/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      }
    }
  );

  // Không log token, Authorization header hoặc toàn bộ request.
  if (response.status === 401) {
    throw new Error("Cần xác thực lại theo chính sách tích hợp");
  }
  if (response.status === 403) {
    throw new Error("Không được cấp quyền đọc đơn hàng này");
  }
  if (!response.ok) {
    throw new Error("Lỗi API, HTTP " + response.status);
  }
  return response.json();
}
~~~

Mã trên tập trung vào **cách gắn token và phân biệt 401/403**, chưa triển khai timeout, kiểm tra schema dữ liệu, retry, cơ chế lấy token, xác thực ID của người dùng hoặc observability. **AccessTokenProvider** cần được triển khai bằng cơ chế cấp/lưu token có thẩm quyền, có cache và làm mới phù hợp; không được hardcode secret trong source code hoặc ghi token khi debug.

### 7.1. Không chia sẻ một token cho mọi hệ thống

Giả sử dịch vụ A cần gọi cả API đơn hàng và API thanh toán. Dùng một token với audience rộng và quyền quản trị mọi API khiến phạm vi ảnh hưởng khi A bị xâm nhập rất lớn. Ưu tiên **token riêng theo mục đích, audience, quyền, môi trường và hệ thống gọi** khi hạ tầng định danh hỗ trợ.

Đối với hệ thống đa tenant, cần xác định identity được cấp token đại diện cho **toàn bộ tổ chức** hay **một tenant**, và resource server phải kiểm tra cả tenant/tài nguyên. Token hợp lệ từ tenant A không được dùng để lấy dữ liệu tenant B chỉ bằng cách thay ID trong URI.

### 7.2. Tên gọi “token còn hợp lệ” chưa đủ cho độ tin cậy

Một request có bearer token xác thực hợp lệ vẫn có thể bị từ chối vì:

- Token không có scope yêu cầu.
- API không nằm trong audience của token.
- Người gọi không có quyền với tài nguyên cụ thể.
- Tài nguyên đã bị xóa, khóa hoặc thay đổi trạng thái.
- Request vi phạm quota, rate limit hoặc điều kiện cập nhật.

Những tình huống này cần được công bố bằng **HTTP status và hợp đồng lỗi** phù hợp. Đừng chỉ trả một mã **401** cho mọi thất bại, vì client sẽ không thể phân biệt việc cần lấy token mới với việc phải sửa quyền hoặc dữ liệu.

## 8. Khi nghi ngờ bearer token đã bị lộ

Một token có thể bị lộ khi phát hiện **Authorization** trong log, secret xuất hiện trong repository hoặc hệ thống giám sát ghi request chưa được che. Xử lý phải dựa vào khả năng thu hồi của hệ thống, không chỉ xóa bản ghi log rồi coi như sự cố kết thúc.

### 8.1. Các bước ứng phó

1. **Hạn chế tiếp tục lộ**: ngừng ghi token, tắt hoặc sửa cấu hình log/debug, giới hạn người truy cập nơi chứa secret.
2. **Thu hồi hoặc vô hiệu hóa token đã lộ** theo cơ chế được bên phát hành hỗ trợ; khi không thể thu hồi ngay, giảm thời hạn sử dụng thực tế qua biện pháp kiểm soát thích hợp.
3. **Xoay vòng credential nguồn nếu cần**: ví dụ client secret hoặc refresh token cũng bị lộ thì phải xử lý chúng riêng, tránh chỉ thay access token.
4. **Kiểm tra phạm vi ảnh hưởng**: thời hạn, audience, scope, tenant, những API đã truy cập và hoạt động bất thường trong khoảng token còn hiệu lực.
5. **Khôi phục tích hợp an toàn**: cấp lại token/credential theo quy trình, bảo đảm service sử dụng bí mật mới, hạn chế gián đoạn và kiểm tra phân quyền.
6. **Sửa nguyên nhân gốc**: redaction tự động, kiểm tra CI, giới hạn log, phân quyền nơi lưu secret và kiểm thử ngăn rò rỉ tái diễn.

**Xóa token khỏi một commit hiện tại không bảo đảm nó biến mất khỏi lịch sử Git, bản sao, log CI hoặc những nơi đã đồng bộ.** Khi secret từng được công khai, cần xem xét nó đã bị lộ và xử lý thu hồi/rotation tương ứng.

### 8.2. Nên ghi log những gì để điều tra?

Thay vì ghi token gốc, hệ thống có thể ghi **request ID**, định danh client hoặc chủ thể đã được xác minh, operation, tenant (khi được phép), kết quả xác thực, status và timestamp. Nếu cần tương quan một token giữa các log, chỉ dùng **định danh không nhạy cảm** do hệ thống phát hành cung cấp hoặc dấu vết một chiều được thiết kế cẩn thận; đừng mặc định in hash token là an toàn trong mọi môi trường, đặc biệt với secret entropy thấp.

Một sự kiện kiểm tra có thể có dạng:

~~~json
{
  "request_id": "req_784",
  "client_id": "svc_accounting",
  "operation": "GET /v1/orders/{id}",
  "tenant_id": "tenant_42",
  "auth_result": "accepted",
  "http_status": 200,
  "logged_at": "2026-11-27T08:00:00Z"
}
~~~

Ví dụ **không chứa token**. Dữ liệu log cũng phải tuân thủ chính sách phân quyền, thời hạn lưu và bảo vệ thông tin cá nhân.

## 9. Các ngộ nhận và cách sửa

| Nhận định dễ sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “JWT có chữ ký nên người khác không dùng được.” | Chữ ký bảo vệ tính toàn vẹn, không ràng buộc người gửi với token bearer | Token bị đánh cắp vẫn có thể bị trình lại khi còn hiệu lực |
| “Không nhìn được nội dung opaque token thì an toàn.” | API chỉ cần token hợp lệ, không cần người gọi hiểu cấu trúc | Opaque token cũng phải giữ bí mật |
| “Bearer token chỉ nguy hiểm nếu có quyền admin.” | Token read-only có thể lộ dữ liệu nhạy cảm | Giới hạn quyền và phạm vi mọi token |
| “Dùng HTTPS là đủ.” | Token có thể lộ trong log, JavaScript, cấu hình hoặc CI | Bảo vệ cả lưu trữ, xử lý và vận hành |
| “Thêm exp sẽ ngăn mọi replay.” | Token vẫn dùng được trước khi hết hạn nếu chưa bị chặn | Kết hợp hạn ngắn, phát hiện lạm dụng và thu hồi |
| “Có scope orders:read là được xem mọi order.” | Scope không thay thế kiểm tra chủ sở hữu/tenant | Phân quyền theo đối tượng tại mỗi request |
| “Đổi password sẽ tự thu hồi mọi access token.” | Hiệu lực phụ thuộc hệ thống phát hành và kiểm tra token | Công bố cơ chế thu hồi, phiên và cache |
| “Cookie HttpOnly giải quyết tất cả rủi ro web.” | Cookie vẫn có thể bị sử dụng trong request bị CSRF; XSS vẫn có thể điều khiển ứng dụng | Phối hợp CSRF, XSS, session và kiểm soát quyền |
| “Bị 403 thì lấy token mới rồi thử liên tục.” | 403 thường phản ánh thiếu quyền hoặc chính sách cấm | Dừng, giải thích quyền và xử lý theo hợp đồng |

## 10. Kiểm thử hợp đồng và bảo mật liên quan đến bearer token

Một bộ kiểm thử cần kiểm tra cả trường hợp hợp lệ lẫn các tình huống bị từ chối:

| Tình huống | Kỳ vọng |
| --- | --- |
| Không có Authorization | **401** với challenge theo hợp đồng |
| Token sai cú pháp, hết hạn hoặc không được tin cậy | Từ chối; không trả dữ liệu bảo vệ |
| JWT bị sửa nội dung | Chữ ký không hợp lệ; bị từ chối |
| Token hợp lệ nhưng **audience** của API khác | Bị từ chối |
| Token hợp lệ, thiếu **orders:write** | Không thực hiện thao tác ghi; **403** phù hợp |
| Token có scope đọc nhưng truy cập order của tenant khác | Từ chối theo chính sách; không lộ dữ liệu chéo tenant |
| Token bị thu hồi | Không còn truy cập được sau thời gian hiệu lực thu hồi đã công bố |
| Log và telemetry khi request thất bại | Không chứa Authorization hoặc credential gốc |
| Token được gửi trong query | API không chấp nhận nếu hợp đồng chỉ hỗ trợ header |
| Hai service dùng token có audience khác nhau | Service đích từ chối token dành cho service khác |
| Client nhận 401/403 | Không retry vô hạn, không tự mở rộng scope hoặc quyền |

Nếu dùng mTLS sender-constrained token hoặc DPoP, cần thêm các kiểm thử về **ràng buộc token với chứng chỉ/khóa**, proof hợp lệ, proof sai, request bị thay đổi và kiểm soát replay theo profile áp dụng. Việc kiểm thử chỉ kiểm tra chữ ký access token là chưa đủ để kết luận ràng buộc bên gửi hoạt động.

### 10.1. Checklist khi công bố API dùng Bearer

Trước khi cho phép một hệ thống tích hợp sử dụng API, hợp đồng nên chỉ ra:

1. Authorization server hoặc cơ chế cấp token, luồng phù hợp cho người dùng và service-to-service.
2. Cách truyền token qua header **Authorization** và yêu cầu HTTPS/TLS.
3. Audience, scope, thời hạn token và quy tắc kiểm tra quyền từng tài nguyên.
4. Cách làm mới và thu hồi, cùng độ trễ tối đa nếu có thể cam kết.
5. HTTP status và **WWW-Authenticate** khi token thiếu, không hợp lệ, hoặc không đủ scope.
6. Yêu cầu bảo vệ token trong log, telemetry, repository, trình duyệt và môi trường chạy.
7. Cơ chế xử lý sự cố, rotation và trách nhiệm của bên cấp/bên gọi/resource server.

## 11. Tình huống vận dụng

Một API có hai endpoint:

~~~http
GET /v1/orders/ord_901
POST /v1/orders/ord_901/cancel
~~~

Service A chỉ cần đọc đơn hàng. Tuy nhiên, vì tiện cấu hình, đội triển khai cấp cho A một token **orders:read orders:write**, hiệu lực 24 giờ và không giới hạn audience. Một middleware debug lại ghi đầy đủ **Authorization** header vào hệ thống log mà nhiều nhóm có quyền đọc.

Hãy phân tích:

1. Nếu token bị sao chép, người sở hữu có thể thực hiện những việc gì, và yếu tố nào quyết định phạm vi thiệt hại?
2. Vì sao HTTPS và chữ ký JWT vẫn chưa đủ bảo vệ trong tình huống này?
3. Bạn sẽ thay đổi **scope**, **audience**, **thời hạn token**, cấu hình log và phân quyền trên từng đơn hàng như thế nào?
4. Khi nhận **401 invalid_token** và **403 insufficient_scope**, service A nên xử lý khác nhau ra sao?
5. Nếu token đã xuất hiện trong log, cần những bước ứng phó gì ngoài việc xóa dòng log?
6. Nếu tổ chức muốn ngăn việc chỉ sao chép chuỗi token để trình lại, cơ chế sender-constrained nào đáng xem xét và nó yêu cầu hai bên triển khai gì?

**Hướng giải:** A chỉ nên nhận **orders:read** với audience cụ thể của API đơn hàng và thời hạn ngắn phù hợp. Resource server phải kiểm tra token, scope và quyền trên đơn hàng; middleware cần loại bỏ credential khỏi log. Token đã lộ cần được thu hồi theo cơ chế hiện có, kiểm tra hoạt động bất thường, kiểm soát bản sao log và sửa nguyên nhân. Nếu cần bảo đảm mạnh hơn, có thể đánh giá mTLS-bound access token hoặc DPoP cùng khả năng quản lý khóa và xác minh ở resource server.

**Điểm cần ghi nhớ:** Với bearer token, **sở hữu token hợp lệ là điều kiện đủ để thử sử dụng quyền đã được cấp**, miễn là server không yêu cầu thêm bằng chứng về người gửi. Vì vậy API an toàn cần bảo vệ token như secret, xác minh đúng issuer/audience/thời hạn/quyền, giảm phạm vi và thời gian sử dụng, hạn chế khả năng replay và có kế hoạch thu hồi khi token bị lộ.
