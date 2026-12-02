# Phân biệt bảo vệ giao thức, cấu hình hạ tầng và kiểm tra quyền nghiệp vụ

## 1. Ba lớp bảo vệ cùng tham gia một HTTP request-response

Một request có thể được gửi qua HTTPS, tuân thủ cú pháp HTTP, đi qua WAF, reverse proxy và API gateway đã cấu hình đúng, đồng thời mang access token hợp lệ — nhưng vẫn phải bị **từ chối** nếu người dùng không có quyền xem hoặc sửa tài nguyên mà request nhắm đến.

Ngược lại, một người dùng có quyền xem đơn hàng không có nghĩa mọi HTTP request do họ gửi đều hợp lệ. Request có cú pháp framing mơ hồ, truyền dữ liệu qua kênh không đáp ứng yêu cầu bảo mật hoặc vượt giới hạn tài nguyên vẫn cần bị chặn.

Vì vậy, trong chương **Bảo mật HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, cần phân biệt rõ ba lớp:

1. **Bảo vệ giao thức và truyền tải:** thông điệp HTTP có cú pháp và ngữ nghĩa đúng không; client-server có trao đổi qua kênh phù hợp không; header, body, phương thức, phiên bản, kết nối và định dạng được xử lý nhất quán không?
2. **Cấu hình và kiểm soát hạ tầng:** gateway, proxy, CDN, WAF, load balancer, DNS, firewall, service mesh và cache có giới hạn luồng truy cập, chuyển tiếp đúng, giữ ranh giới tin cậy và chống lạm dụng không?
3. **Xác thực, phân quyền và quy tắc nghiệp vụ:** ai đang thực hiện thao tác; người đó có quyền đối với **đúng tài nguyên**, **đúng tenant**, **đúng hành động** và **đúng trạng thái nghiệp vụ** không?

Ba lớp có liên quan nhưng **không thay thế lẫn nhau**. Một WAF có thể chặn mẫu request nguy hiểm nhưng không biết đơn hàng thuộc khách hàng nào. TLS có thể bảo vệ nội dung trên đường truyền nhưng không quyết định nhân viên nào được duyệt hoàn tiền. API gateway có thể xác minh access token nhưng ứng dụng vẫn phải kiểm tra quyền trên từng bản ghi.

Sau bài này, bạn có thể:

- Theo dõi một request từ URL, DNS, TLS, HTTP parser, proxy, cache đến handler và database.
- Xác định lớp nào chịu trách nhiệm đối với một biện pháp bảo vệ cụ thể.
- Phân biệt **authentication** với **authorization**, đặc biệt object-level, tenant-level và điều kiện theo trạng thái.
- Giải thích vì sao status code, CORS, HTTPS, WAF, rate limit và access token không tự chứng minh người gọi có quyền nghiệp vụ.
- Thiết kế chính sách, log và kiểm thử xuyên nhiều tầng để tránh những khoảng trống bảo mật.

## 2. Sơ đồ hành trình: một request được kiểm tra ở nhiều ranh giới

Giả sử ứng dụng cung cấp API:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Đường đi khái quát:

```text
                  Browser / HTTP client
                           |
                   DNS + TLS / HTTPS
                           |
                           v
                 CDN / Edge / WAF
                  - TLS termination
                  - HTTP parser
                  - IP/rate policy
                  - cache policy
                           |
                           v
                 Reverse proxy / Gateway
                  - route to service
                  - token check (if configured)
                  - sanitize forwarded headers
                  - timeout / retry limits
                           |
                           v
                    Orders service
                  - authenticate principal
                  - tenant and object lookup
                  - authorize read order
                  - validate business rules
                           |
                           v
                     Database / API
                           |
                           v
                 HTTP response to client
```

Mỗi khâu có thể từ chối request vì một lý do khác nhau. Một số kiểm soát xuất hiện ở nhiều lớp để phòng thủ chiều sâu: chẳng hạn parser nghiêm ngặt ở edge **và** origin, hoặc xác thực token tại gateway **và** service khi kiến trúc yêu cầu.

| Bước | Câu hỏi bảo mật | Tầng chịu trách nhiệm chính |
| --- | --- | --- |
| Kết nối HTTPS | Kết nối có được bảo vệ, endpoint TLS được xác minh đúng? | Giao thức truyền tải và cấu hình TLS/hạ tầng |
| Giải mã HTTP | Request line/header/body có hợp lệ, xác định đúng ranh giới thông điệp? | HTTP parser ở từng hop |
| Chuyển tiếp | Request được đưa đến service nào, header có bị giả mạo, cache có an toàn? | Proxy, gateway, CDN và chính sách hạ tầng |
| Xác thực | Token, session hoặc danh tính workload có hợp lệ? | Thành phần identity được cấu hình, ứng dụng/gateway |
| Phân quyền tài nguyên | User có được đọc **order 7351** của tenant tương ứng không? | Service nghiệp vụ và hệ thống authorization |
| Chuyển trạng thái | Đơn hàng ở trạng thái này có được hủy/hoàn tiền không? | Logic và quy tắc nghiệp vụ |
| Trả response | Nội dung, status, cache và header có phù hợp đối tượng nhận? | Ứng dụng kết hợp gateway/edge |

Điều quan trọng nhất là xác định **chỗ đặt quyền quyết định** (*policy enforcement point*). Một kiểm soát chỉ có hiệu lực nếu nó nằm trên mọi đường thực sự dẫn tới thao tác hoặc dữ liệu cần bảo vệ.

## 3. Lớp thứ nhất: bảo vệ giao thức và truyền tải

### 3.1. HTTP parser, ranh giới và ngữ nghĩa thông điệp

HTTP request có URL hoặc request target, method, header và có thể có body. Ở HTTP/1.1, parser phải xác định chính xác vị trí kết thúc request, ví dụ bằng `Content-Length` hoặc `Transfer-Encoding` phù hợp. Nếu proxy và backend hiểu ranh giới khác nhau, có thể xuất hiện **HTTP request smuggling**.

```http
POST /api/items HTTP/1.1
Host: api.shop.example.test
Content-Type: application/json
Content-Length: 19

{"name":"notebook"}
```

Trong ví dụ trên, body UTF-8 có 19 byte. Parser phải đọc đúng lượng byte, kiểm tra cú pháp và áp dụng giới hạn. Nếu giá trị `Content-Length` sai, request không nên bị ứng dụng tự sửa theo suy đoán.

Các nguyên tắc ở lớp HTTP:

- Từ chối thông điệp malformed và framing mơ hồ.
- Xử lý header trùng lặp, `Content-Length`, `Transfer-Encoding` và chunk đúng đặc tả.
- Thực hiện giới hạn kích thước header/body, thời gian đọc và số request trên kết nối.
- Dùng method đúng ngữ nghĩa: `GET` dành cho truy xuất an toàn theo ngữ nghĩa HTTP, không chủ ý thực hiện thay đổi trạng thái.
- Xác định `Content-Type`/`Accept` chính xác; không parse input bằng định dạng sai.
- Với HTTP/2/HTTP/3, tuân thủ frame/stream và quy tắc header; kiểm tra chỗ chuyển đổi sang HTTP/1.1.

**Giới hạn:** request hợp lệ về cú pháp chưa hề chứng minh caller được phép đọc `/api/orders/7351`. Parser không biết chủ sở hữu của đơn hàng.

### 3.2. HTTPS/TLS bảo vệ điều gì?

HTTPS dùng TLS để hỗ trợ **bí mật và toàn vẹn dữ liệu trên kết nối**, đồng thời xác thực endpoint theo cơ chế certificate được cấu hình đúng. Nhưng không nên coi nó là một lớp phân quyền nghiệp vụ.

```text
Client -- HTTPS/TLS --> Load balancer -- HTTP hoặc HTTPS --> Origin
```

Nếu TLS kết thúc tại load balancer, đường đi từ load balancer đến origin là **kết nối khác**. Nếu đoạn sau truyền HTTP plaintext, rủi ro phụ thuộc mức độ tin cậy của mạng, môi trường và dữ liệu; điều đó cần được quyết định trong kiến trúc, không suy diễn rằng toàn chuỗi đã được mã hóa chỉ vì client thấy biểu tượng ổ khóa.

Những việc cần đánh giá:

- Chứng chỉ, hostname, vòng đời certificate và cấu hình TLS.
- TLS termination ở đâu; có re-encrypt TLS tới origin không.
- Có dùng mTLS để xác thực **dịch vụ với dịch vụ** không.
- Có chặn truy cập trực tiếp tới origin bỏ qua gateway không.
- `Strict-Transport-Security` (HSTS) giúp browser ưu tiên HTTPS trong phạm vi áp dụng, nhưng không phải authorization.
- Secrets có bị lộ qua URL/log/header dù đường truyền được mã hóa không.

**TLS trả lời: “đường kết nối này được bảo vệ ra sao?”; nghiệp vụ trả lời: “caller này được phép làm gì?”** Hai câu hỏi khác nhau.

### 3.3. Header bảo vệ trình duyệt có vai trò riêng

Một response HTML có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; object-src 'none'
Cache-Control: private, no-store
```

Những header này giải quyết từng vấn đề:

| Header/cơ chế | Trọng tâm | Không giải quyết thay |
| --- | --- | --- |
| `Content-Type` và `X-Content-Type-Options` | Định dạng và hạn chế MIME sniffing trong ngữ cảnh hỗ trợ | Authorization |
| `Content-Security-Policy` | Hạn chế tải/thực thi tài nguyên và một số hành vi browser | Kiểm tra quyền sở hữu bản ghi |
| `Referrer-Policy` | Giảm tiết lộ URL nguồn qua `Referer` | Xác thực hoặc bảo mật toàn bộ URL |
| `Set-Cookie: ... Secure; HttpOnly; SameSite=...` | Phạm vi và cách browser gửi/cho script đọc cookie | Kiểm tra quyền theo user/resource |
| `Cache-Control` | Điều khiển việc lưu và tái sử dụng response | Kiểm soát quyền cho request hiện tại |
| CORS | Quy định khả năng JavaScript cross-origin đọc response và một số cách gọi | Kiểm tra user có quyền truy cập dữ liệu |

Một API mở CORS cho origin cụ thể **không có nghĩa** mọi user truy cập từ origin ấy được đọc dữ liệu. CORS không thay thế authentication và object-level authorization.

## 4. Lớp thứ hai: cấu hình hạ tầng và ranh giới chuyển tiếp

Một ứng dụng hiếm khi chỉ gồm browser và một server. Giữa client và handler có thể có CDN, WAF, API gateway, load balancer, reverse proxy, service mesh, egress proxy và nhiều service khác.

### 4.1. TLS termination, routing và truy cập trực tiếp

Ví dụ:

```text
public hostname: api.shop.example.test
        |
        v
edge ingress / gateway
        |
        +--> /api/orders/* → orders-service
        +--> /api/payments/* → payments-service
        +--> /assets/* → static CDN
```

Gateway cần giới hạn đường vào, chuyển tiếp đến đúng upstream và kiểm soát những endpoint public/private. Nhưng nếu origin có thể bị truy cập trực tiếp qua một địa chỉ công khai khác, các kiểm soát chỉ đặt tại gateway có thể bị bỏ qua.

Cách thiết kế thường dùng:

1. Chỉ công bố các entry point được phê duyệt.
2. Giới hạn network policy/firewall để backend chỉ nhận từ các thành phần tin cậy.
3. Áp dụng cùng quy tắc authentication/authorization tại service nếu có nhiều đường gọi hoặc cần phòng vệ chiều sâu.
4. Rà soát health/admin/debug endpoint và cổng vận hành riêng.

### 4.2. Header do proxy thêm vào phải có nguồn tin cậy

Các header như:

```http
Forwarded: for=192.0.2.10;proto=https;host=api.shop.example.test
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.shop.example.test
```

thường truyền thông tin request bên ngoài tới ứng dụng phía sau. Nhưng caller **cũng có thể tự gửi các header có tên tương tự**. Nếu ứng dụng xem chúng là đáng tin bất kể được gửi từ đâu, thông tin IP, scheme, host hoặc URL gốc có thể bị giả mạo.

Kiến trúc cần xác định proxy tin cậy nào được quyền tạo/ghi đè header, đường mạng nào được phép truy cập và cách loại bỏ giá trị từ caller không đáng tin. Đừng suy ra user là “nội bộ” chỉ vì request chứa `X-Forwarded-For: 127.0.0.1`.

### 4.3. WAF và rate limit có ý nghĩa gì?

- **WAF:** kiểm tra request theo mẫu, quy tắc, danh tiếng hoặc ngữ cảnh. Nó có thể chặn một số input nguy hiểm và giảm lưu lượng bất thường.
- **Rate limit:** hạn chế tần suất request theo khóa như account, token, IP hoặc nhóm endpoint.
- **Quota:** kiểm soát mức tiêu thụ tài nguyên trong một khoảng thời gian hoặc trên một khách hàng.
- **Timeout/circuit breaker:** giảm tác động của kết nối chậm, upstream lỗi hoặc quá tải.
- **Egress policy:** hạn chế service được kết nối ra đâu, giảm rủi ro từ các chức năng fetch URL và SSRF.

Giới hạn cần nhớ: **WAF không biết chắc một đơn hàng thuộc người nào**, rate limit không biến một thao tác sai quyền thành hợp lệ, và một request nguy hiểm vẫn có thể lọt qua mẫu phát hiện. Các lớp này giảm rủi ro tổng thể, không thay logic nghiệp vụ.

### 4.4. Cache và CDN có thể tạo thêm ranh giới dữ liệu

Giả sử response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":7351,"amount":125000}
```

Nếu response được tạo riêng cho một user, cache chia sẻ không được phục vụ nhầm response đó cho user khác. Với dữ liệu nhạy cảm, `private` và/hoặc `no-store` là những chỉ thị quan trọng tùy mục tiêu; `no-store` ngăn cache tuân thủ chuẩn lưu response, còn `private` chỉ cho phép cache riêng lưu theo quy tắc áp dụng. Đừng chỉ dựa vào các header này nếu hệ thống CDN tùy biến bỏ qua chúng.

Mọi route có điều kiện theo `Authorization`, cookie, tenant hoặc vai trò cần chính sách cache rõ ràng. Một cache key chỉ chứa path `/api/orders/7351` có thể không đủ phân biệt người nhận.

**Nguy cơ:** một request ban đầu được phân quyền đúng, nhưng tầng cache phía trước lại phân phối response đó cho caller khác. Vì vậy cần kiểm thử **đường phục vụ response** từ CDN/gateway lẫn application.

### 4.5. Retry, timeout và idempotency

Hạ tầng có thể retry request khi upstream lỗi. Tuy nhiên, thao tác nghiệp vụ như trừ tiền hoặc tạo đơn hàng cần thiết kế để không bị thực hiện lặp ngoài ý muốn.

```http
POST /api/payments HTTP/1.1
Host: api.shop.example.test
Idempotency-Key: request-unique-key
Authorization: Bearer <access-token>
Content-Type: application/json

{"orderId":7351,"amount":125000}
```

`Idempotency-Key` có thể là quy ước API riêng được hệ thống hỗ trợ để gắn request lặp với một thao tác đã xử lý; không phải HTTP tự động bảo đảm mọi POST được idempotent khi thêm header này. Server phải lưu trạng thái key, ràng buộc với caller và nội dung thao tác, xác định thời hạn và xử lý cạnh tranh đúng.

Quy tắc **retry ở gateway** phải phù hợp ngữ nghĩa HTTP và nghiệp vụ. Một timeout không chứng minh thao tác phía backend chưa thành công.

## 5. Lớp thứ ba: xác thực, phân quyền và quy tắc nghiệp vụ

### 5.1. Authentication khác Authorization

- **Authentication (xác thực):** hệ thống xác định caller là ai hoặc đại diện cho workload nào, dựa trên session, token, certificate hay cơ chế khác.
- **Authorization (phân quyền):** sau khi xác định caller, hệ thống quyết định caller có được thực hiện **hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại** hay không.

Ví dụ token `Bearer` hợp lệ có thể chứa danh tính user 42. Điều này chưa chứng minh user 42 được đọc đơn hàng 7351. Ứng dụng cần kiểm tra đơn hàng đó thuộc tenant và chủ thể nào, được chia sẻ với ai, có thuộc chính sách quyền hiện hành không.

| Câu hỏi | Ví dụ | Kết quả |
| --- | --- | --- |
| Token có hợp lệ? | Chữ ký, issuer, audience, thời hạn, trạng thái token | Authentication/token validation |
| Token có scope cần thiết? | `orders:read` | Cấp quyền thô ở cấp API/action |
| Đơn hàng thuộc tenant nào? | `order.tenantId` so với tenant của principal | Tenant authorization |
| User có quan hệ gì với đơn hàng? | Owner, người được chia sẻ, nhân viên hỗ trợ được ủy quyền | Object-level authorization |
| Trạng thái có cho phép thao tác? | Đã giao hàng không cho hủy như đơn đang chờ | Business rule |
| Có cần phê duyệt bổ sung? | Hoàn tiền vượt hạn mức cần người thứ hai duyệt | Workflow authorization |

Một gateway có thể kiểm tra token hợp lệ và scope `orders:read`; **service** mới có đủ dữ liệu để xác định `orders/7351` có thuộc quyền đọc của user đó không.

### 5.2. Broken Object Level Authorization (BOLA/IDOR)

Ví dụ cùng API:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <token-user-42>
Accept: application/json
```

Trường hợp 1: đơn hàng 7351 thuộc user 42 trong tenant đã đăng nhập → có thể trả `200 OK` nếu thỏa các điều kiện khác.

Trường hợp 2: đơn hàng 7351 thuộc user 99 hoặc tenant khác → **phải từ chối**, ngay cả khi token của user 42 hoàn toàn hợp lệ, TLS tốt và WAF chấp nhận request.

Lỗi xuất hiện khi handler chỉ làm:

```text
order = repository.findById(request.path.orderId)
return order   // Thiếu kiểm tra quyền đối với order này.
```

Thiết kế đúng phải có bước kiểm tra liên kết giữa caller và đối tượng:

```text
principal = authenticate(request)
order = repository.findByIdWithinTenant(
    id = request.path.orderId,
    tenantId = principal.tenantId
)

if order does not exist:
    return 404

if not policy.canRead(principal, order):
    return 403 (hoặc 404 theo chính sách che giấu tồn tại)

return representation of order
```

`tenantId` và các quyền của `principal` phải đến từ danh tính đã được xác minh và hệ thống tin cậy; không tin `X-Tenant-ID`, body hoặc query do caller tự đưa nếu chưa kiểm chứng.

### 5.3. Phân quyền theo role chưa đủ trong nhiều nghiệp vụ

RBAC (role-based access control) hữu ích, nhưng một quyền như `ROLE_CUSTOMER` không có nghĩa mọi khách hàng đều đọc được đơn hàng của nhau. Cần kết hợp:

- **Tenant boundary:** dữ liệu thuộc tổ chức/nhóm khách hàng nào?
- **Ownership/relationship:** user là chủ tài nguyên, người được ủy quyền hay thành viên liên quan?
- **Action:** đọc, sửa, xóa, phê duyệt, xuất dữ liệu.
- **State:** tài nguyên đang chờ, đã khóa, đã giao, đã hoàn tiền.
- **Context:** môi trường, chính sách phiên, thời điểm, hạn mức và quy định vận hành nếu áp dụng.

Một quản trị viên hệ thống cũng không nhất thiết có quyền thực hiện **mọi thao tác nghiệp vụ**. Quyền hạ tầng, quyền ứng dụng và khả năng phê duyệt giao dịch có thể cần tách theo nguyên tắc đặc quyền tối thiểu.

### 5.4. Không được chỉ kiểm tra quyền ở lớp giao diện

Ẩn nút “Xóa” trên frontend chỉ là quyết định hiển thị. Caller có thể gửi HTTP request trực tiếp. Backend phải kiểm tra quyền khi thực thi.

Tương tự, nếu API dùng cả REST, message consumer và batch job, phải bảo đảm tất cả đường thực thi thao tác nhạy cảm đều áp dụng chính sách phù hợp; một controller annotation chưa chắc bảo vệ được workflow đi qua đường khác.

## 6. Phân biệt ba lớp bằng cùng một tình huống

Giả sử user 42 gọi API để hủy đơn 7351:

```http
POST /api/orders/7351/cancel HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"reason":"Không còn nhu cầu"}
```

Các lớp phải trả lời độc lập:

| Lớp | Ví dụ kiểm tra | Kết quả khi thất bại |
| --- | --- | --- |
| Giao thức | Cú pháp request, method/body framing, media type có hợp lệ? | `400`/`405`/`415` tùy lỗi |
| Truyền tải/hạ tầng | TLS, route tới orders-service, giới hạn kích thước, tốc độ, upstream sẵn sàng? | Chặn ở edge, `413`/`429`/`502`/`504` tùy trường hợp |
| Authentication | Token hợp lệ, issuer/audience/expiry, account còn hiệu lực? | Thường `401 Unauthorized` với cơ chế challenge phù hợp |
| Authorization nghiệp vụ | User có quyền hủy **đơn 7351** trong tenant đó không? | Thường `403 Forbidden` hoặc `404` để che giấu |
| Business state | Đơn đã giao hoặc đã hoàn tất thanh toán có cho phép hủy trực tiếp không? | Có thể `409 Conflict` hoặc lỗi domain cụ thể |
| Ghi nhận kết quả | Thao tác được áp dụng một lần, audit và response hợp lệ? | `200`/`204` hoặc response khác theo API contract |

Mã trạng thái là **biểu hiện của quyết định ở một lớp**, không phải bản thân quyết định quyền. Ví dụ `200 OK` từ proxy có thể chỉ là cached response; muốn kết luận bảo mật phải biết response được tạo, kiểm soát và phân phối như thế nào.

## 7. Mô hình trách nhiệm: kiểm soát nào đặt ở đâu?

| Mối đe dọa / yêu cầu | Giao thức và browser | Hạ tầng | Nghiệp vụ/ứng dụng |
| --- | --- | --- | --- |
| HTTP framing sai, request smuggling | Parser nhất quán, reject input mơ hồ | Đồng bộ parser của proxy và origin, hạn chế desync | Không tự xử lý byte HTTP bằng parser nghiệp vụ |
| Nghe lén giữa client và edge | HTTPS/TLS | Certificate, TLS termination, bảo vệ hop tới origin | Không để secret vào URL/log không cần thiết |
| DDoS/traffic bất thường | Giới hạn protocol/connection | WAF, rate limit, quota, autoscaling, upstream timeout | Hạn mức nghiệp vụ và chống lạm dụng theo tài khoản |
| XSS/HTML injection | Browser CSP, `nosniff` | Header tại edge đúng và không bị ghi đè | Output encoding/sanitizer và DOM API an toàn |
| CSRF với session cookie | Cookie `SameSite`, Origin/Fetch Metadata | CORS/proxy header nhất quán | CSRF token/Origin policy trước state change |
| SSRF khi backend fetch URL | URL/HTTP client parser và redirect policy | Egress firewall/proxy, DNS/IP policy | Chỉ cho đích nghiệp vụ hợp lệ |
| Truy cập đơn hàng người khác | HTTP không tự giải quyết | Gateway có thể kiểm tra scope thô | **Object/tenant-level authorization** |
| Thao tác vi phạm trạng thái | HTTP method có ngữ nghĩa phù hợp | Retry/timeout policy không làm sai thao tác | State machine, validation, idempotency |
| Rò rỉ qua cache | HTTP cache semantics | CDN/gateway cache key và bypass | Đánh dấu response nhạy cảm, auth trước tạo response |
| Log rò rỉ credential | Không có header nào tự thay logging policy | Redaction ở ingress/observability | Không ghi token/secret trong app log |

Bảng cho thấy có những **trách nhiệm chung**, nhưng điểm quyết định cuối cần rõ. Nếu hạ tầng đã xác thực request, service vẫn cần biết **principal tin cậy nào** được truyền xuống và quyền nào còn phải kiểm tra.

## 8. API Gateway được xác thực rồi, ứng dụng còn phải làm gì?

Một gateway có thể chặn request thiếu token, kiểm tra JWT signature hoặc mTLS certificate rồi chuyển tiếp request vào service. Đó là kiểm soát hữu ích, nhưng cần xác định ranh giới tin cậy.

### Những điều gateway có thể biết

- Request có credential hợp lệ theo một issuer và audience đã cấu hình.
- Scope/role tổng quát được cấp.
- Route, HTTP method, host, IP, một số header và giới hạn lưu lượng.
- Chính sách route: endpoint này chỉ nhận caller thuộc nhóm nào.

### Những điều thường chỉ service nghiệp vụ biết đầy đủ

- `orderId` tương ứng tài nguyên nào trong database.
- `tenantId` có đúng với tenant của principal không.
- Tài nguyên có được chia sẻ hoặc ủy quyền cho principal đó không.
- Trạng thái đơn hàng có cho phép thao tác không.
- Hạn mức, phê duyệt bổ sung, điều kiện cạnh tranh và quy tắc giao dịch.

### Cẩn thận với header danh tính chuyển tiếp

Nếu gateway gửi:

```http
X-Authenticated-User: user-42
X-Authenticated-Tenant: tenant-7
```

thì service **chỉ được tin** các header này khi toàn bộ đường vào bảo đảm chúng do gateway tin cậy tạo/ghi đè, client không thể gửi trực tiếp đến service và đường truyền giữa các tầng được bảo vệ phù hợp. Trong nhiều hệ thống, truyền một token đã ký với audience cụ thể để service tự xác minh sẽ rõ ràng hơn; quyết định kiến trúc tùy threat model và hiệu năng.

Không được lấy `X-User-ID`, `X-Role` hoặc `X-Tenant-ID` từ request bên ngoài làm nguồn quyền nghiệp vụ.

## 9. Java: đặt kiểm tra quyền tại nơi có đủ dữ liệu

Ví dụ pseudo-code theo phong cách Spring để đọc một đơn hàng. Mục đích là thể hiện **vị trí đặt authorization**, không phải đoạn mã chạy độc lập:

```java
@GetMapping("/api/orders/{orderId}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID orderId,
        Authentication authentication) {

    // PrincipalContext phải đến từ authentication đã được xác minh.
    PrincipalContext principal =
        (PrincipalContext) authentication.getPrincipal();

    // Chỉ tìm trong tenant đã được xác minh của principal.
    Order order = orderRepository
        .findByIdAndTenantId(orderId, principal.tenantId())
        .orElseThrow(NotFoundException::new);

    // Object-level authorization: kiểm tra quan hệ và quyền đọc.
    orderAuthorization.requireCanRead(principal, order);

    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(OrderDto.from(order));
}
```

Các thành phần `PrincipalContext`, `Order`, `orderAuthorization` và repository ở đây là lớp ứng dụng giả định; production cần định nghĩa và kiểm thử. Ví dụ cố tình **không** lấy tenant từ query hoặc header do caller tự đặt.

Những điểm cần chú ý:

1. Token/session phải được xác minh ở filter/security middleware theo đúng cấu hình ứng dụng.
2. Tenant được lấy từ danh tính tin cậy và chính sách tenant hiện hành.
3. Repository cần lọc dữ liệu theo tenant khi thích hợp.
4. Object-level authorization vẫn chạy sau khi tải đối tượng.
5. Controller trả DTO đã giới hạn trường; không tự trả toàn bộ entity có dữ liệu nhạy cảm.
6. Với dữ liệu cá nhân hóa, cache phải tuân thủ chính sách response.
7. Nếu cùng logic được gọi bởi message consumer hoặc batch job, quyền cần được thực thi ở lớp service/domain thích hợp, tránh phụ thuộc duy nhất vào controller.

### Kiểm tra ở tầng service để tránh bypass

Một cách bố trí dễ tái sử dụng:

```text
HTTP Controller
   |
   v
OrderApplicationService
   |
   +--> Load order within trusted tenant
   |
   +--> OrderAuthorization.requireCanCancel(principal, order)
   |
   +--> BusinessPolicy.requireCancelable(order)
   |
   +--> Persist transition + audit
   |
   v
Return result
```

`Authorization.requireCanCancel` và `BusinessPolicy.requireCancelable` làm hai việc khác nhau:

- Authorization: principal **có quyền** thực hiện hành động hay không.
- Business rule: hành động **có hợp lệ với trạng thái dữ liệu hiện tại** hay không.

Một người có quyền quản lý đơn hàng cũng không nhất thiết được hủy đơn đã giao nếu workflow không cho phép.

## 10. 401, 403, 404, 409, 429, 502: đừng suy luận sai từ status

HTTP status code giúp client hiểu loại kết quả, nhưng không cho biết đầy đủ chính sách bảo mật đã thực thi.

| Status | Ý nghĩa thông dụng | Khi nào liên quan bài này? |
| --- | --- | --- |
| `400 Bad Request` | Request sai cú pháp hoặc không thể xử lý theo contract | Request malformed, dữ liệu đầu vào bất hợp lệ |
| `401 Unauthorized` | Thiếu credential hợp lệ cho tài nguyên cần xác thực | Token hết hạn, không có credential; cơ chế `WWW-Authenticate` theo scheme áp dụng |
| `403 Forbidden` | Server hiểu request nhưng từ chối thực hiện | Caller đã xác thực nhưng thiếu quyền, hoặc chính sách từ chối |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc server không muốn tiết lộ tồn tại trong ngữ cảnh cho phép | ID không có hoặc chính sách che giấu tồn tại |
| `405 Method Not Allowed` | Method không được resource hỗ trợ | Endpoint chỉ chấp nhận POST, client gửi GET |
| `409 Conflict` | Xung đột với trạng thái hiện tại | Hủy đơn đã chốt, phiên bản bản ghi cạnh tranh |
| `413 Content Too Large` | Nội dung request vượt giới hạn | Edge hoặc app từ chối body quá lớn |
| `415 Unsupported Media Type` | Media type của request không được hỗ trợ | API nhận form nhưng chỉ hỗ trợ JSON |
| `429 Too Many Requests` | Quá giới hạn request | Gateway/rate limiter từ chối theo chính sách |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Lỗi proxy/upstream |
| `504 Gateway Timeout` | Gateway hết thời gian chờ upstream | Lỗi mạng, timeout hoặc upstream chậm |

**Không đồng nhất 401 và 403:** 401 thường nói cần xác thực bằng credential phù hợp; 403 thường là request đã hiểu nhưng không được cho phép. Nếu cố tình dùng 404 để tránh tiết lộ sự tồn tại, cần thiết kế chính sách thống nhất và không để metadata, timing hoặc cache vô tình lộ thông tin.

Một `403` do WAF tạo **không phải** bằng chứng application đã kiểm tra ownership. Một `200` không chứng minh response do service hiện tại tạo; CDN có thể trả cache. Cần xem log và quyết định ở từng tầng.

## 11. Cache, conditional request và phân quyền

Một client có thể gửi:

```http
GET /api/orders/7351 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <access-token>
If-None-Match: "order-7351-v7"
Accept: application/json
```

Server có thể sử dụng `ETag`/`If-None-Match` và trả `304 Not Modified` khi representation chưa đổi. Nhưng **conditional request không bỏ qua authentication/authorization**. Trước khi trả 304 cho một representation được bảo vệ, hệ thống phải xác định caller có quyền truy cập tài nguyên đó theo chính sách áp dụng.

Tương tự, một client biết `ETag` của đơn hàng không có nghĩa client được phép đọc tài nguyên. `ETag` là validator cho cache/representation, không phải quyền truy cập.

Các câu hỏi cần kiểm tra:

- Response có dữ liệu cá nhân hóa hay theo tenant không?
- CDN có cache theo `Authorization`/cookie/tenant đúng cách hoặc bypass cache không?
- Có phục vụ 304/206 Range response qua đường kiểm soát quyền giống GET thông thường không?
- Cache có phân biệt representation theo `Accept`, `Accept-Encoding` và `Vary` thích hợp không?
- Có thay quyền giữa các lần request, ví dụ user bị thu hồi quyền khi ETag chưa đổi không?

Một response `304` hoặc `206` hợp lệ về giao thức vẫn có thể làm lộ thông tin nếu authorization bị bỏ qua.

## 12. Cookie, CORS và CSRF: vì sao trình duyệt không phải lớp quyền cuối?

Một ứng dụng web có thể dùng cookie phiên:

```http
GET /account HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=<session-id>
```

Cookie `HttpOnly` giảm khả năng JavaScript đọc giá trị; `SameSite` giảm một số request cross-site mang cookie; `Secure` áp dụng giới hạn truyền cookie. Nhưng các thuộc tính này **không quyết định** user có được thay đổi account của người khác hay không.

Nếu browser tự gửi session cookie trong một request thay đổi trạng thái, backend cần đánh giá CSRF token/Origin/Fetch Metadata theo threat model. Nếu token chống CSRF hợp lệ, **authorization theo tài nguyên vẫn bắt buộc**.

CORS liên quan quyền của script cross-origin đọc response và các cách gọi cross-origin, không chứng minh danh tính hoặc quyền user. Ví dụ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://dashboard.partner.test
Access-Control-Allow-Credentials: true
```

Response này không có nghĩa mọi user đến từ dashboard đối tác đều được đọc `/api/orders/7351`. API vẫn phải xác thực, phân quyền và không mở CORS credential cho origin ngoài chính sách.

Đối với API chỉ dùng bearer token được code chủ động gắn, phân tích CSRF có thể khác API dùng cookie tự gửi. Không đưa ra một quy tắc CSRF chung mà bỏ qua nguồn credential thật.

## 13. SSRF, open redirect và hạ tầng egress

Đôi khi một chức năng nghiệp vụ cho phép backend lấy tài nguyên từ URL người dùng nhập, ví dụ tạo preview, tải ảnh hoặc gửi webhook. Lúc này phát sinh ranh giới mới:

```text
External input URL
       |
       v
Application: kiểm tra đích nghiệp vụ
       |
       v
HTTP client: parse URL, DNS, redirect, connect
       |
       v
Egress proxy/firewall: chặn địa chỉ không được phép
       |
       v
Remote HTTP server
```

- **Giao thức/HTTP client:** parse URL, hiểu `Location`, method và body; không tự theo redirect mơ hồ.
- **Hạ tầng:** chặn egress tới mạng nội bộ/metadata/control-plane hoặc đích ngoài chính sách; kiểm soát nơi thực hiện DNS và kết nối.
- **Nghiệp vụ:** chỉ cho phép URL/endpoint cần thiết, ai được đăng ký webhook nào và payload nào được gửi.

Một URL `https://...` hợp lệ **không chứng minh nó là đích được phép**. DNS có thể trả IP nội bộ; redirect có thể chuyển sang host khác. Lớp egress giảm tác động nhưng không thay logic cấp phép theo mục tiêu của sản phẩm.

## 14. Những "cảm giác an toàn" cần loại bỏ

| Phát biểu | Vấn đề | Kiểm soát còn thiếu |
| --- | --- | --- |
| “Đã dùng HTTPS nên dữ liệu không thể bị truy cập trái phép.” | TLS bảo vệ kết nối, không quyết định quyền user. | Authentication và authorization theo tài nguyên |
| “WAF đã bật nên endpoint không có IDOR.” | WAF không biết ownership trong database. | Object-level authorization |
| “Gateway đã validate JWT nên không cần kiểm tra đơn hàng.” | Token hợp lệ chỉ xác định principal/scope thô. | Tenant/owner/state policy |
| “Frontend đã ẩn nút xóa nên không thể xóa.” | Caller vẫn tự gửi request HTTP được. | Backend enforce quyền khi thực thi |
| “CORS chặn mọi request bên ngoài.” | Một số request vẫn được gửi; CORS chủ yếu giới hạn đọc response và preflight. | Auth, CSRF protection và input validation |
| “Có 403 thì chắc chắn ownership đã được kiểm tra.” | 403 có thể do WAF, gateway hoặc policy khác. | Log quyết định tại handler |
| “Rate limiting đủ ngăn lạm dụng tài khoản.” | Số request thấp vẫn có thể là hành động sai quyền. | Quyền và bất thường nghiệp vụ |
| “Cache giúp giảm tải nên GET cá nhân hóa cứ cache ở CDN.” | Cache key có thể dùng chung giữa principal. | Cache policy và phân đoạn quyền đúng |
| “Retry sau 504 chắc chắn an toàn.” | Backend có thể đã ghi xong dù gateway timeout. | Idempotency và đối soát trạng thái |
| “mTLS service-to-service nghĩa là user có quyền.” | mTLS nhận dạng workload, không thay user authorization. | Principal propagation và quyền nghiệp vụ |

## 15. Quan sát kết quả từ log, trace và metrics

Với một request bị lỗi, cần đối chiếu **nơi từ chối** và **lý do**. Một hệ thống có thể trả 403 ở edge mà application hoàn toàn không nhận request; hoặc 403 do application sau khi kiểm tra ownership.

Ví dụ log minh họa (đã dùng định danh giả):

```text
trace=req-101 edge=ALLOW http_parser=PASS
gateway=ALLOW token=VALID scope=orders:read
service=orders decision=DENY_OBJECT_OWNERSHIP
tenant_match=true object_owner_match=false
response_status=403

trace=req-102 edge=DENY_MALFORMED_HTTP
gateway=NOT_REACHED service=NOT_REACHED
response_status=400

trace=req-103 edge=ALLOW gateway=ALLOW
service=NOT_REACHED upstream=TIMEOUT
response_status=504

trace=req-104 edge=ALLOW cache=HIT
cache_policy=PRIVATE_BYPASS_EXPECTED
decision=INVESTIGATE_CROSS_PRINCIPAL_CACHE
```

Trong hệ thống thật, các trường decision, cache policy và ownership cần instrumentation có chủ đích; HTTP server không tự sinh tất cả những thông tin đó.

Gợi ý trường quan sát:

- Trace/request ID xuyên proxy, gateway và service.
- Route, method, HTTP version, status tại từng hop, upstream và loại lỗi.
- Kết quả xác thực: thành công/thất bại, issuer/audience hoặc policy version ở mức cần thiết.
- Kết quả phân quyền: `ALLOW`/`DENY`, loại tài nguyên, hành động, policy reason ở mức an toàn.
- Cache hit/miss/bypass, retry count, timeout, rate limit decision.
- Service identity, tenant ID đã được mã hóa/ẩn danh khi phù hợp, correlation với audit nghiệp vụ.

**Không ghi raw Authorization token, cookie/session ID, payload thanh toán, dữ liệu cá nhân hoặc secret vào log**. Không log toàn bộ lý do nội bộ vào response cho caller nếu có nguy cơ tiết lộ cấu trúc quyền hoặc sự tồn tại của đối tượng.

### Tìm nguyên nhân theo thứ tự

1. Request có đến edge không? Có bị TLS/HTTP parser từ chối?
2. Có bị WAF/rate limit/route policy chặn không?
3. Proxy có chuyển đến đúng service không? Có cache trả trực tiếp không?
4. Principal có được xác thực đúng và truyền an toàn đến service không?
5. Handler có tải đúng tài nguyên trong đúng tenant không?
6. Authorization đối với action/resource và business state có được kiểm tra trước side effect không?
7. Response hoặc cache có trả đúng representation cho caller không?

Cách phân tích này giúp tránh sửa nhầm: tăng timeout không chữa được lỗi thiếu quyền; bỏ WAF không chữa được parser sai; thêm JWT validation không chữa được BOLA.

## 16. Ma trận kiểm thử ba lớp

Tạo một môi trường lab gồm client thử nghiệm, edge/gateway, orders-service và dữ liệu của ít nhất hai user thuộc hai tenant khác nhau. Mỗi phép thử cần đối chiếu response **và side effect** (dữ liệu trước/sau).

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| HTTP request hợp lệ | URL/method/header/body đúng, token và quyền đúng | Thành công theo contract |
| Framing sai | HTTP/1.1 có độ dài body không hợp lệ trong lab | Parser từ chối an toàn; không thực thi handler |
| Media type sai | POST JSON endpoint nhưng gửi media type không hỗ trợ | 415 trước khi xử lý nghiệp vụ |
| Thiếu token | Gọi route yêu cầu xác thực | 401/challenge phù hợp; không có side effect |
| Token hợp lệ nhưng scope thiếu | Caller không có `orders:read` | 403 hoặc chính sách tương ứng |
| Cùng tenant, khác owner | User A gọi order của user B | Từ chối theo policy; không rò rỉ nội dung |
| Khác tenant | User A thay ID để trỏ order tenant B | Không truy cập chéo tenant |
| Role đúng, state sai | Người có quyền hủy gọi cancel cho đơn đã giao | Từ chối theo business state |
| Gọi origin trực tiếp | Bỏ qua gateway qua đường mạng lab | Origin không thể bị truy cập trái phép, hoặc service vẫn enforce auth |
| Giả header proxy | Caller tự gửi `X-Authenticated-User`/`X-Forwarded-For` | Không thay đổi identity hoặc policy được tin cậy |
| WAF cho request qua | Request nhìn bình thường nhưng target order không thuộc quyền | Service vẫn từ chối |
| Rate limit | Gửi nhiều request hợp lệ trong lab | Rate limit theo khóa thiết kế, không làm rò dữ liệu |
| CDN cache cá nhân hóa | User B truy cập URL vừa được user A tải | Không nhận dữ liệu của user A |
| Conditional GET | User mất quyền sau khi đã có ETag | Không nhận 304/representation ngoài quyền |
| Cookie/CSRF | Browser gửi POST với cookie nhưng thiếu CSRF token khi policy yêu cầu | Từ chối trước side effect |
| Redirect/egress | Backend fetch URL được phép rồi redirect tới mạng cấm | Chặn đích mới tại policy/egress |
| Retry thanh toán | Gateway timeout sau khi service đã ghi giao dịch | Idempotency/đối soát tránh trùng lặp |
| JSON response | Content-Type JSON, frontend hiển thị input người dùng | Không tạo XSS qua DOM sink |
| Upstream timeout | Service không trả kịp | 504 hoặc lỗi phù hợp, không tiết lộ thông tin nội bộ |

Khi một kiểm thử trả `403` như kỳ vọng, vẫn cần xác minh **lớp nào đã từ chối**. Nếu test BOLA bị WAF chặn bởi một input bất thường, kiểm thử đó chưa chứng minh authorization nghiệp vụ hoạt động; phải dùng **request hợp lệ về HTTP** nhưng không có quyền trên tài nguyên để test đúng BOLA.

### Kiểm thử tích cực cũng quan trọng

Ngoài ca từ chối, cần chứng minh caller được cấp quyền có thể hoàn thành thao tác hợp lệ. Một chính sách từ chối mọi request có thể “đạt” nhiều test negative nhưng làm hỏng chức năng sản phẩm.

## 17. Các tình huống tự đánh giá

### Tình huống A — HTTPS và access token đều đúng

User A gọi `GET /api/orders/7351` qua HTTPS, mang token hợp lệ với scope `orders:read`. Order 7351 thuộc user B.

**Câu hỏi:** Tầng nào phải từ chối?

**Trả lời:** Service nghiệp vụ hoặc authorization engine có đủ thông tin tài nguyên phải từ chối quyền đọc. TLS và token validation có thể đều thành công nhưng không cấp quyền trên order của B.

### Tình huống B — WAF trả 403

Một request gửi chuỗi malformed và bị WAF trả `403` trước khi đến service. Đội kiểm thử kết luận handler đã có kiểm tra quyền.

**Trả lời:** Chưa có bằng chứng. Request chưa đến handler; cần một request hợp lệ về cú pháp nhưng không được phép theo ownership để kiểm tra quyền nghiệp vụ.

### Tình huống C — Gateway có JWT validation

API gateway đã kiểm tra chữ ký, `exp`, `iss`, `aud` và scope token. Orders service lấy order theo ID từ URL, trả về mà không kiểm tra tenant/owner.

**Trả lời:** Vẫn có lỗi Broken Object Level Authorization. Gateway không thay logic kiểm tra relationship của resource trong database.

### Tình huống D — User bị thu hồi quyền nhưng CDN còn cache

User A từng có quyền đọc báo cáo và response được cache. Sau khi quyền bị thu hồi, request cùng URL vẫn nhận body từ shared CDN cache.

**Trả lời:** Cần thiết kế lại cache policy và authorization path. Với dữ liệu nhạy cảm cá nhân hóa, có thể bypass shared cache hoặc bảo đảm phân đoạn và hiệu lực quyền chặt. Lớp ứng dụng trả đúng dữ liệu ban đầu vẫn không đủ nếu hạ tầng phân phối sai.

### Tình huống E — Frontend ẩn nút hoàn tiền

Giao diện chỉ hiển thị nút `Refund` cho quản lý. Nhưng nhân viên khác gửi POST trực tiếp và backend thực hiện hoàn tiền.

**Trả lời:** Thiếu authorization ở backend. UI chỉ hỗ trợ trải nghiệm, không phải policy enforcement point tin cậy.

### Tình huống F — POST bị timeout

Gateway trả `504` sau khi gửi request thanh toán. Client tự retry ngay và hệ thống ghi hai giao dịch.

**Trả lời:** Timeout không chứng minh request đầu chưa được thực thi. Cần idempotency, transaction/audit và cơ chế đối soát trạng thái phù hợp nghiệp vụ trước khi retry.

### Tình huống G — Origin bị lộ

Gateway đã có rate limit và token validation. Một IP public dẫn thẳng đến origin và route API ở origin không kiểm tra xác thực.

**Trả lời:** Hạ tầng có đường bypass và service phụ thuộc sai vào gateway. Cần hạn chế network ingress tới origin, xác thực service-to-service và bảo vệ các thao tác nhạy cảm ở service.

### Tình huống H — GET có ETag nhưng không kiểm tra quyền

User lấy ETag của một report trước khi bị thu hồi quyền. Sau đó gửi `If-None-Match` và service luôn trả 304 nếu ETag khớp, không xác thực/kiểm tra quyền.

**Trả lời:** Sai. Conditional request không miễn trừ authorization; phải xác định quyền trước khi xử lý kết quả cache/validator cho tài nguyên bảo vệ.

## 18. Checklist thiết kế HTTP API an toàn

Khi review một API từ client đến database, kiểm tra lần lượt:

1. **Giao thức:** HTTP parser chặt, framing không mơ hồ, method/content type/body limit đúng.
2. **TLS:** Xác định điểm kết thúc TLS, cấu hình certificate, kết nối tới upstream và mTLS nếu cần.
3. **Gateway/edge:** Route, WAF, rate limit, quota, timeout, retry và network ingress được cấu hình phù hợp.
4. **Forwarded headers:** Không tin identity/host/IP do caller tự khai; chỉ nhận từ proxy tin cậy qua đường kiểm soát.
5. **Authentication:** Token/session/certificate được xác minh theo issuer, audience, thời hạn và trạng thái phù hợp.
6. **Authorization:** Kiểm tra action, tenant, owner, relationship và quyền cụ thể trên tài nguyên.
7. **Business state:** Kiểm tra trạng thái và điều kiện trước khi ghi dữ liệu; idempotency cho thao tác có thể bị retry.
8. **Frontend/browser:** CORS, CSRF, cookie flags, output encoding, CSP và MIME type xử lý đúng trách nhiệm.
9. **Response:** Không trả thừa trường nhạy cảm; status/body/Content-Type chính xác; không lộ cấu trúc nội bộ qua lỗi.
10. **Cache:** Dữ liệu cá nhân hóa không bị chia sẻ sai principal, đặc biệt với CDN, ETag và response lỗi.
11. **Observability:** Trace xuyên hop, audit quyết định bảo mật, che token/cookie và dữ liệu riêng tư.
12. **Kiểm thử:** Có ca malformed HTTP, bypass gateway, token thiếu, cross-tenant, cross-owner, state invalid, cache và retry.

Nếu một phần được giao cho gateway hoặc library/framework, cần **đo và xác minh hành vi thực** trên toàn đường đi; không chỉ kiểm tra rằng cấu hình đã được bật.

## 19. Tổng kết và tài liệu tham khảo

Ba lớp bảo vệ trả lời ba nhóm câu hỏi:

- **Giao thức/truyền tải:** “Request-response có được trao đổi và diễn giải đúng, qua kênh được bảo vệ phù hợp không?”
- **Hạ tầng:** “Request đi qua những điểm kiểm soát nào; có thể đi vòng, bị chuyển sai, lạm dụng kết nối hoặc rò rỉ qua cache không?”
- **Nghiệp vụ:** “Principal này có được phép thực hiện hành động này trên tài nguyên này, trong tenant và trạng thái hiện tại không?”

Một hệ thống cần **đúng cả ba**, nhưng mỗi lớp phải làm đúng trách nhiệm của mình. Điều kiện thành công của bảo mật HTTP không chỉ là có HTTPS, WAF và status `200`; mà là mọi request được diễn giải thống nhất, đi qua những ranh giới hạ tầng đáng tin và chỉ thực thi nghiệp vụ khi caller có quyền thật.

Tài liệu tham khảo:

- **RFC 9110 — HTTP Semantics:** method, status, header, authentication và ý nghĩa representation.
- **RFC 9111 — HTTP Caching:** cache controls, shared/private cache và conditional behavior.
- **RFC 9112, RFC 9113, RFC 9114:** HTTP/1.1, HTTP/2 và HTTP/3 framing/transport.
- **RFC 8446 — TLS 1.3:** bảo vệ kết nối ở tầng truyền tải.
- **OWASP API Security Top 10:** đặc biệt Broken Object Level Authorization và các vấn đề quản lý tài nguyên/quyền.
- **OWASP Authorization Cheat Sheet:** deny by default, least privilege, kiểm tra quyền với mọi request và đối tượng.
- **OWASP ASVS:** yêu cầu xác thực, phân quyền, HTTP security, session và kiểm soát dữ liệu.
- **NIST SP 800-207 — Zero Trust Architecture:** xác thực/xác minh rõ ràng, đặc quyền tối thiểu và ranh giới tin cậy.

**Câu hỏi chốt bài:** Một request `GET /api/orders/7351` có HTTPS hợp lệ, được WAF cho qua và có JWT đúng chữ ký. Có thể trả đơn hàng ngay không? **Không.** Orders service vẫn phải xác minh caller có quyền với **đơn hàng 7351** trong đúng tenant và ngữ cảnh nghiệp vụ trước khi tạo response.
