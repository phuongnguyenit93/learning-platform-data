# HTTP không lưu trạng thái (stateless) và ý nghĩa ở cấp giao thức

## 1. Bức tranh tổng thể: vì sao HTTP được gọi là stateless?

Giả sử một khách hàng mở trang sản phẩm, đăng nhập, thêm hai cuốn sổ vào giỏ hàng rồi xem đơn hàng của mình. Ứng dụng liên tục trao đổi dữ liệu với server bằng HTTP. Người học thường đặt câu hỏi: **Nếu HTTP là giao thức không lưu trạng thái, vì sao server vẫn nhớ tài khoản đang đăng nhập và giỏ hàng vừa tạo?**

Câu trả lời nằm ở ranh giới giữa **giao thức** và **ứng dụng**:

> **HTTP là stateless ở cấp giao thức:** mỗi request là một thông điệp yêu cầu riêng và có response tương ứng; bản thân HTTP không bắt buộc server phải giữ một “cuộc hội thoại ứng dụng” giữa các request để biết request tiếp theo có nghĩa gì. **Ứng dụng vẫn có thể và thường cần lưu trạng thái**, ví dụ dữ liệu tài khoản, session đăng nhập, giỏ hàng hay đơn hàng.

HTTP đưa ra một ngôn ngữ giao tiếp chung: **URL** xác định đích, **method** mô tả hành động mong muốn, **headers** mang ngữ cảnh và điều kiện, **body** chứa dữ liệu khi cần, **status code** cùng response cho biết kết quả. Cơ chế giao thức không tự quyết định người dùng “đã đăng nhập ở bước trước” hay “đang ở trang thanh toán”; những ý nghĩa đó do ứng dụng biểu diễn bằng thông tin trong request hoặc dữ liệu của server.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, hiểu stateless giúp tránh ba sai lầm: coi cùng một kết nối là cùng một phiên đăng nhập; cho rằng HTTP không thể dùng cookie/session; và tưởng rằng gửi lại request sau timeout luôn an toàn.

## 2. Hai request độc lập về giao thức có thể liên quan chặt chẽ về nghiệp vụ

Xét hai lượt đọc tài nguyên:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"P-42","price":120000,"available":5}
```

Sau đó client gửi request khác:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"P-42","price":125000,"available":4}
```

Hai request cùng method và URL, nhưng representation khác vì tài nguyên sản phẩm có thể đã thay đổi. HTTP không yêu cầu server giữ lịch sử “client vừa nhận giá 120.000 VND” để trả lời request thứ hai. Server xử lý lời gọi dựa trên thông tin request, ngữ nghĩa endpoint và **trạng thái tài nguyên hiện tại**.

Các ví dụ thông điệp HTTP/1.1 trong bài được rút gọn để tập trung vào ý nghĩa method, status, header và body; thông điệp thực tế còn cần tuân thủ quy tắc đóng khung nội dung, có thể dùng `Content-Length`, `Transfer-Encoding` hoặc kết thúc kết nối theo ngữ cảnh hợp lệ.

Ngược lại, hai request khác nhau vẫn có thể thuộc **một quy trình nghiệp vụ**: `POST /v1/orders` tạo đơn, tiếp đó `GET /v1/orders/O-501` hỏi trạng thái thanh toán. Sự liên kết đến từ URI/ID đơn và quy tắc ứng dụng, **không phải từ việc giao thức HTTP tự ghi nhớ một bước trước đó**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: GET /v1/products/P-42
    S-->>C: 200 + giá, tồn kho hiện tại
    Note over S: Tài nguyên có thể được cập nhật
    C->>S: GET /v1/products/P-42
    S-->>C: 200 + representation mới
    Note over C,S: Mỗi lượt có request và response riêng
```

**Stateless không đồng nghĩa “mọi response giống nhau”**. Nó cũng không đồng nghĩa “server không được dùng database”, “không có người dùng đăng nhập” hoặc “cứ kết nối là phải đóng sau một request”.

## 3. Phân loại trạng thái để không nhầm khái niệm

Từ “state” xuất hiện ở nhiều tầng khác nhau. Phân biệt các tầng giúp tìm đúng nơi lưu và chịu trách nhiệm:

| Loại trạng thái | Ví dụ | Nằm ở đâu hoặc do ai quản lý? | Có mâu thuẫn với HTTP stateless? |
|---|---|---|---|
| **Trạng thái tài nguyên (resource state)** | Giá sản phẩm, tồn kho, đơn hàng `O-501` đang chờ thanh toán | Database/cache/service nghiệp vụ | **Không**. Server đọc/ghi trạng thái tài nguyên qua từng request. |
| **Trạng thái ứng dụng phía client** | Trang đang xem, sản phẩm đã chọn, nội dung form chưa gửi | Trình duyệt/ứng dụng di động | **Không**. Đây là ngữ cảnh của client. |
| **Trạng thái phiên (session state)** | User `U-7` đã đăng nhập, giỏ hàng tạm, quyền hiện hành | Có thể nằm ở session store server hoặc được biểu diễn trong token/cookie | **Không**. Cơ chế ứng dụng thêm ngữ cảnh vào các request. |
| **Trạng thái kết nối/transport** | TCP connection, phiên TLS, QUIC connection, stream HTTP/2 | Hệ điều hành, giao thức truyền tải, HTTP stack | **Không**. Kết nối có thể tái sử dụng mà không tạo “phiên nghiệp vụ”. |
| **Trạng thái cache** | Body của `GET`, `ETag`, thời hạn freshness | Browser, proxy, CDN hoặc cache ứng dụng | **Không**. Cache lưu representation theo quy tắc HTTP. |
| **Trạng thái công việc dài** | Báo cáo đang chạy, thanh toán chưa hoàn tất | Job store hoặc hệ thống nghiệp vụ | **Không**. Một request mới có thể tra cứu trạng thái bằng ID công việc. |

Điểm then chốt là **request không tự mang theo toàn bộ lịch sử đã xảy ra**. Nếu ứng dụng cần biết người dùng nào gọi, giỏ hàng nào, hoặc phiên bản dữ liệu nào đang được cập nhật, nó phải thiết kế cách thể hiện ngữ cảnh và cách tra cứu trạng thái đó.

Một hệ thống có thể dùng HTTP stateless nhưng dùng server-side session; ngược lại, dùng access token chứa nhiều claim cũng **không bảo đảm toàn bộ hệ thống trở thành stateless** nếu vẫn phụ thuộc vào trạng thái nghiệp vụ, cơ chế thu hồi token hoặc dữ liệu bên ngoài.

## 4. Một request cần đủ ngữ cảnh để server diễn giải

Một API có endpoint đọc đơn hàng:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>

```

Request thể hiện:

1. **Đích**: resource đơn hàng `O-501`.
2. **Method**: `GET` yêu cầu đọc representation.
3. **Kỳ vọng định dạng**: `Accept: application/json`.
4. **Ngữ cảnh xác thực**: credential trong `Authorization` để server xác định danh tính và quyết định quyền đọc đơn này.

Server phải kiểm tra credential **trong ngữ cảnh request hiện tại** và phân quyền đối với `O-501`. Chỉ biết ID đơn hàng là không đủ để được xem đơn của người khác.

Một kết quả hợp lệ có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"O-501","ownerId":"U-7","status":"pending_payment"}
```

Nếu credential không hợp lệ hoặc thiếu, API có thể trả `401 Unauthorized`; nếu người dùng đã được xác thực nhưng không được phép đọc tài nguyên, có thể trả `403 Forbidden` (một số API chọn `404` để không tiết lộ sự tồn tại của tài nguyên). Quy tắc chính xác thuộc hợp đồng và chính sách bảo mật.

**Không nên hiểu “đủ ngữ cảnh” thành “toàn bộ thông tin đều phải nằm trong body”.** Request có URI, method, header; server vẫn có quyền truy vấn dữ liệu tài nguyên, session store hoặc dịch vụ phân quyền để đưa ra quyết định.

## 5. Cookie và session: HTTP không tự nhớ, ứng dụng có thể xây trí nhớ

Trên website truyền thống, server thường lưu một session và gửi cho browser **session ID** thông qua header `Set-Cookie`.

### Bước 1 — đăng nhập thành công

Request minh họa đã lược bớt thông tin xác thực nhạy cảm:

```http
POST /login HTTP/1.1
Host: shop.example
Content-Type: application/json

{"username":"user@example.test","password":"<password>"}
```

Response giả định:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Signed in"}
```

Server có thể lưu một bản ghi session (ví dụ `sid → userId=U-7`) trong session store; browser lưu cookie phù hợp với thuộc tính được gửi. Cookie `HttpOnly` không được JavaScript thông thường đọc trực tiếp; `Secure` yêu cầu gửi qua kênh bảo mật tương ứng; `SameSite` ảnh hưởng cách browser gửi cookie trong ngữ cảnh cross-site. Chúng hỗ trợ giảm rủi ro, không tự thay thế cơ chế xác thực, phân quyền hay bảo vệ CSRF.

### Bước 2 — request sau gửi lại cookie

```http
GET /account/orders HTTP/1.1
Host: shop.example
Cookie: sid=<opaque-random-session-id>
Accept: application/json

```

Tại request thứ hai, HTTP không bí mật nhận ra người dùng từ request trước. **Browser gửi lại cookie**, server sử dụng `sid` để tìm session và quyết định có trả danh sách đơn hay không. Nếu thiếu cookie, session hết hạn hoặc quyền không phù hợp, server có thể yêu cầu xác thực lại.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Server ứng dụng
    participant DB as Session store
    B->>A: POST /login
    A->>DB: Tạo sid → U-7
    A-->>B: 200 + Set-Cookie: sid=...
    Note over B: Browser lưu cookie
    B->>A: GET /account/orders + Cookie: sid=...
    A->>DB: Tìm session theo sid
    DB-->>A: userId=U-7
    A-->>B: 200 + danh sách đơn của U-7
```

**Stateless ở cấp HTTP và stateful ở cấp ứng dụng cùng tồn tại.** HTTP chỉ chuyển các header theo lượt gọi; cơ chế cookie/session do ứng dụng, trình duyệt và session store phối hợp thực hiện.

### Vì sao server không nên “nhớ người dùng theo TCP connection”?

Cùng một browser có thể mở nhiều kết nối; HTTP/2 có thể gộp nhiều request vào một kết nối; proxy và load balancer có thể phân phối các request sang các instance khác nhau. Một kết nối cũng có thể được tái sử dụng cho nhiều request không cùng trạng thái nghiệp vụ. Buộc danh tính vào “request thứ hai trên cùng socket” sẽ dễ sai và khó mở rộng.

Thiết kế đúng thường là đưa **mã phiên hoặc credential phù hợp vào từng request**, và luôn kiểm tra quyền dựa trên ngữ cảnh của request ấy.

## 6. Bearer token và session cookie: hai cách truyền ngữ cảnh

Ngoài session cookie, API thường nhận Bearer token:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json

```

So sánh một số đặc tính:

| Cơ chế | Client gửi gì ở request tiếp theo? | Server làm gì? | Lưu ý |
|---|---|---|---|
| **Session cookie với session store** | `Cookie: sid=...`; browser có thể tự gắn cookie theo quy tắc | Tra cứu session, kiểm tra hạn và quyền | Có lưu session phía server; cần chính sách hết hạn, logout, CSRF và phân phối phiên nếu có nhiều instance |
| **Bearer access token dạng opaque** | `Authorization: Bearer ...` | Có thể introspect hoặc tra cứu token ở hệ thống xác thực | Token không tự chứa đủ claim để đọc nếu server không tra cứu |
| **Bearer token tự chứa claim, ví dụ JWT** | `Authorization: Bearer ...` | Xác minh chữ ký, issuer, audience, hạn; có thể kiểm tra thêm quyền/thu hồi | “Token tự chứa” không đồng nghĩa không cần database, và không thay thế phân quyền theo tài nguyên |

Mỗi cơ chế có trade-off riêng. Một ứng dụng dùng JWT vẫn có thể cần danh sách token thu hồi, dữ liệu phân quyền hiện tại hoặc giới hạn phiên. Một hệ thống dùng cookie vẫn có thể triển khai các HTTP endpoint độc lập, tự mô tả theo hợp đồng.

**Bearer token là thông tin nhạy cảm**: người cầm token có thể có quyền sử dụng nó trong phạm vi token cho phép. Hãy bảo vệ đường truyền bằng HTTPS, giới hạn phạm vi/hạn sử dụng và tránh đưa token vào URL, log hoặc thông báo lỗi.

## 7. HTTP stateless khác gì ràng buộc stateless trong REST?

HTTP và REST thường xuất hiện cùng nhau nhưng **không phải cùng một khái niệm**.

- **HTTP** là giao thức ứng dụng với request, response, method, status, headers và các cơ chế như cache hoặc redirect. HTTP không xây một session ứng dụng bắt buộc giữa các request.
- **REST (Representational State Transfer)** là phong cách kiến trúc. Ràng buộc *stateless interaction* trong REST nhấn mạnh rằng mỗi request từ client đến server mang đủ thông tin để server hiểu và xử lý, và **server không lưu ngữ cảnh phiên của client giữa các request** theo cách làm request phụ thuộc lịch sử hội thoại.

Vì vậy một API sử dụng HTTP nhưng bắt buộc server giữ một bộ trạng thái phiên để giải thích yêu cầu tiếp theo có thể hoạt động bình thường về mặt HTTP, song **không thỏa trọn ràng buộc stateless của REST** nếu ngữ cảnh phiên client bị lưu trên server. Ngược lại, **lưu trạng thái tài nguyên** như đơn hàng trong database là điều bình thường ở REST: ràng buộc stateless không cấm server sở hữu dữ liệu nghiệp vụ.

Ví dụ đối chiếu:

| Thiết kế | Tính chất cần nhìn nhận |
|---|---|
| `GET /orders/O-501` cùng token và thông tin đích, server tự kiểm tra quyền | Có thể phù hợp với tương tác stateless của REST, dù server vẫn đọc database |
| Gửi `POST /wizard/next`, server tự nhớ người dùng đang ở bước 2 từ session lần trước và request không xác định rõ bước/ID | HTTP vẫn xử lý được; luồng phụ thuộc trạng thái phiên server, không đáp ứng ràng buộc stateless REST theo nghĩa chặt |
| `POST /jobs` trả job ID; `GET /jobs/J-11` đọc trạng thái | Có trạng thái công việc trên server nhưng các request định danh rõ tài nguyên |

Đánh giá một API có “RESTful” hay không cần xét thêm nhiều ràng buộc kiến trúc khác; dùng method HTTP và JSON **không tự chứng minh** API là REST.

## 8. Cùng một request có thể đi qua nhiều kết nối và máy chủ

Stateless ở cấp giao thức dễ bị nhầm với câu “HTTP phải đóng kết nối ngay sau mỗi response”. Thực tế:

| Phiên bản | Kết nối/truyền tải | Liên hệ với stateless |
|---|---|---|
| **HTTP/1.1** | Thường trên TCP; HTTPS thêm TLS; hỗ trợ kết nối giữ lâu (persistent connection) | Nhiều request dùng lại một TCP connection nhưng vẫn là các tương tác HTTP riêng |
| **HTTP/2** | Frame nhị phân và nhiều stream ghép trên cùng kết nối TCP; thường dùng TLS trên web | Các request có thể đồng thời trên những stream khác nhau; không tạo session nghiệp vụ chỉ vì chung kết nối |
| **HTTP/3** | Chạy trên QUIC qua UDP, TLS 1.3 tích hợp, multiplex stream | QUIC có trạng thái kết nối và cơ chế chuyển đường mạng; HTTP vẫn không tự ghi nhớ luồng nghiệp vụ ứng dụng |

Các thành phần trung gian như reverse proxy, API gateway và load balancer có thể giữ connection pool, chuyển tiếp request hoặc chọn một instance khác cho từng lượt gọi.

**TLS session resumption** và việc giữ **TCP/QUIC connection** là những cơ chế tối ưu truyền tải, **khác với session đăng nhập**. Một request được kết nối nhanh hơn sau khi tái sử dụng TLS không có nghĩa ứng dụng mặc nhiên biết người dùng đó là ai.

### Vậy “stateless” giúp mở rộng server ra sao?

Nếu mỗi request mang hoặc tham chiếu được ngữ cảnh cần thiết, một load balancer có thể chuyển request tới các instance khác nhau. Tuy nhiên, **khả năng cân bằng tải không tự động có được** nếu session state bị giữ độc quyền trong RAM của một instance. Khi dùng server-side session, hệ thống cần cơ chế phân phối session (chẳng hạn session store dùng chung) hoặc một chiến lược routing phù hợp.

Như vậy, **HTTP stateless hỗ trợ thiết kế giao tiếp tách biệt theo request**, nhưng ứng dụng có mở rộng tốt hay không còn tùy cách quản lý trạng thái và dữ liệu.

## 9. Cache: giữ bản biểu diễn không biến HTTP thành stateful

Giả sử client đọc sản phẩm:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-json-v7"

{"id":"P-42","price":120000,"available":5}
```

Cache có thể lưu **representation và metadata** theo chính sách; khi cần xác thực lại bản đã lưu, client/cache gửi:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-json-v7"

```

Nếu representation tương ứng chưa đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-json-v7"
Cache-Control: private, max-age=60

```

`304` không mang response body; client/cache sử dụng lại body đã lưu. **Cache lưu dữ liệu để tái sử dụng**, nhưng không tạo một “cuộc hội thoại” bắt buộc trong giao thức. Header `If-None-Match` tự trình bày điều kiện của request hiện tại; server có thể so sánh với validator của representation hiện tại.

Phân biệt:

- `Cache-Control: no-store` yêu cầu cache không lưu response.
- `Cache-Control: no-cache` cho phép lưu nhưng yêu cầu xác thực lại trước khi dùng.
- `private` chỉ cho phép cache riêng tư lưu, không cho shared cache giữ response đó.
- `Vary: Accept-Language` giúp cache phân biệt các representation được chọn theo ngôn ngữ request.

Tài nguyên thay đổi theo thời gian; **cache không bảo đảm tồn kho còn đúng tại thời điểm đặt hàng**. Request tạo đơn phải kiểm tra lại điều kiện nghiệp vụ.

## 10. Redirect và content negotiation không phá vỡ stateless

Một URL có thể được dời sang địa chỉ khác. Ví dụ:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

Client có thể tạo request **mới** đến URI trong `Location`. `307` giữ method và body khi theo redirect; `308` cũng giữ method/body nhưng biểu thị chuyển lâu dài. Với `303 See Other`, client thường dùng `GET` (hoặc `HEAD`) để lấy tài nguyên được chỉ đến. `304 Not Modified` **không** phải redirect đến URL khác.

Một thư viện HTTP có thể tự đi theo redirect. Đó là hành vi của client dựa trên response hiện tại, **không phải server tự nhớ thứ tự từng bước của người dùng**. Với request mang credential, phải kiểm tra origin đích trước khi cho phép chuyển tiếp thông tin nhạy cảm.

Tương tự, **content negotiation** cho phép cùng URI trả representation khác nhau:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi

```

Server có thể chọn JSON tiếng Việt và trả `Content-Type: application/json`, `Content-Language: vi`. Nếu `Accept` khác, server có thể chọn HTML hoặc trả `406 Not Acceptable` theo năng lực và chính sách. **Thông tin lựa chọn nằm trong request hiện tại**, không đòi một session ẩn được lưu từ request trước.

`Content-Type` mô tả body đang gửi, còn `Accept` mô tả media type response client mong muốn. Nếu client gửi body kiểu server không hỗ trợ, `415 Unsupported Media Type` là trường hợp phổ biến.

## 11. HTTP stateless không đảm bảo retry là an toàn

Một hiểu lầm nguy hiểm là: “Các request độc lập, vậy gửi lại một request thất bại cũng độc lập và chắc sẽ ổn”. HTTP stateless **không đảm bảo** request chỉ được thực hiện một lần.

Giả sử client đặt hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

Server tạo đơn thành công, nhưng response bị mất:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order server
    C->>S: POST /v1/orders, Idempotency-Key: order-intent-501
    Note over S: Tạo đơn O-501 thành công
    S--xC: 201 Created bị mất
    Note over C: Timeout: chưa biết kết quả
    C->>S: Tra cứu trạng thái / gửi lại an toàn theo hợp đồng
    S-->>C: Trả kết quả đơn O-501 đã có
```

Nếu server **không hỗ trợ chống lặp**, việc gửi lại `POST` có thể tạo **hai đơn**. Header `Idempotency-Key` chỉ phát huy tác dụng khi server thực sự triển khai cách ghi nhớ khóa, so khớp payload và lưu kết quả trong thời gian hiệu lực theo hợp đồng. Việc cần lưu dữ liệu để chống lặp hoàn toàn tương thích với stateless ở cấp HTTP.

| Khái niệm | Trả lời câu hỏi nào? | Điều không được suy diễn |
|---|---|---|
| **Stateless HTTP** | Bản thân giao thức có yêu cầu nhớ session ứng dụng giữa các request không? | Không có nghĩa server không được lưu trạng thái. |
| **Safe method** | Client có chủ đích yêu cầu server thay đổi trạng thái nghiệp vụ không? | Không đồng nghĩa mọi request trên mạng đều không có tác dụng phụ như log. |
| **Idempotent method** | Lặp cùng yêu cầu có tác động mong muốn tương đương một lần không? | Không có nghĩa mọi lần trả status/body giống nhau. |
| **Idempotency key** | API có thể nhận diện và khử yêu cầu lặp của cùng một ý định không? | Không tự có tác dụng nếu server không triển khai. |
| **Exactly-once nghiệp vụ** | Có đảm bảo tác động quan trọng được ghi nhận đúng một lần không? | HTTP một mình không cấp bảo đảm này. |

`GET`, `HEAD`, `PUT` và `DELETE` có ngữ nghĩa idempotent theo HTTP; `POST` và `PATCH` **không được bảo đảm idempotent mặc định**. Ví dụ `DELETE` đầu tiên có thể trả `204`, lần sau trả `404`, trong khi resource vẫn ở trạng thái đã xóa.

Lỗi DNS, TLS, ngắt kết nối và timeout phía client có thể **không có response HTTP**. Đừng nhầm lỗi “client chờ quá lâu” với `504 Gateway Timeout` — mã `504` chỉ tồn tại khi một gateway **đã thật sự gửi HTTP response**. Sau timeout `POST`, kết quả nghiệp vụ có thể vẫn chưa rõ.

## 12. Tác vụ bất đồng bộ: trạng thái công việc nằm ở resource, không ở phiên HTTP

Giả sử một báo cáo cần ba phút để tạo. Server không cần giữ một request mở suốt ba phút:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"month":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-11

{"jobId":"J-11","status":"queued"}
```

Sau đó client tra cứu:

```http
GET /v1/jobs/J-11 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"J-11","status":"running"}
```

Khi xong, cùng URI có thể trả `status: completed` và một URI tải báo cáo. **`202 Accepted` không bảo đảm xử lý cuối cùng thành công**. Server lưu trạng thái job ở hệ thống nghiệp vụ; các request tiếp theo dùng job ID để lấy kết quả. Không có yêu cầu rằng chúng phải đi qua cùng TCP connection hoặc cùng instance server.

Đây là ví dụ một hệ thống có trạng thái nghiệp vụ kéo dài, nhưng giao tiếp HTTP giữa các lần hỏi vẫn độc lập về ngữ nghĩa.

## 13. Case study: giỏ hàng tồn tại qua nhiều request như thế nào?

Xét quá trình mua hai cuốn sổ với hai cách triển khai hợp lệ:

### Phương án A — session trên server

1. Người dùng đăng nhập, server tạo `sid` và trả `Set-Cookie`.
2. Browser gửi `Cookie: sid=...` khi gọi `POST /cart/items`.
3. Server tra `sid → U-7` và giỏ hàng của người dùng, thêm hai cuốn.
4. Khi browser gọi `GET /cart`, server lại tra session và giỏ hàng để trả representation hiện tại.

Sơ đồ:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as API giỏ hàng
    participant S as Session / Cart store
    B->>A: POST /cart/items + Cookie: sid=...
    A->>S: Tra sid và cập nhật cart
    S-->>A: Cart đã cập nhật
    A-->>B: 200 OK + JSON cart
    B->>A: GET /cart + Cookie: sid=...
    A->>S: Tra sid và đọc cart
    S-->>A: Trạng thái cart hiện tại
    A-->>B: 200 OK + JSON cart
```

### Phương án B — token và resource URI rõ ràng

1. Client gửi Bearer token hợp lệ và `POST /v1/carts/C-17/items` với body mô tả sản phẩm/số lượng.
2. Server xác định người dùng từ token, kiểm tra họ được phép thao tác trên cart `C-17`, cập nhật database.
3. Client gọi `GET /v1/carts/C-17` với token để đọc trạng thái hiện tại.

Cả hai phương án đều dùng **HTTP request–response** và có trạng thái giỏ hàng trong hệ thống. Phương án B có thể giảm phụ thuộc vào session hội thoại ẩn, nhưng vẫn cần xác thực, phân quyền và dữ liệu cart. Phương án A có thể triển khai hiệu quả, nhưng phải quản lý session store khi phân phối trên nhiều instance.

**Không đặt giỏ hàng hay quyền sở hữu đơn chỉ dựa vào mã dễ đoán trong URL.** Cả cookie và token đều cần kiểm tra quyền trên từng thao tác.

## 14. Code Java: hai request dùng cùng HttpClient nhưng không tự chia sẻ phiên ứng dụng

Trong Java 11+, `java.net.http.HttpClient` quản lý kết nối, có thể tái sử dụng TCP/TLS và thương lượng phiên bản HTTP. Nhưng cùng một object `HttpClient` **không có nghĩa** mọi request mặc nhiên được server coi là cùng người dùng.

Ví dụ gửi hai request GET cùng token, mỗi request khai báo URI và headers của riêng nó:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StatelessHttpExample {
    public static void main(String[] args) throws Exception {
        String accessToken = "<access-token>"; // Placeholder; lấy an toàn trong ứng dụng thật.

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest productRequest = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpRequest orderRequest = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders/O-501"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        HttpResponse<String> product = client.send(
            productRequest, HttpResponse.BodyHandlers.ofString());
        HttpResponse<String> order = client.send(
            orderRequest, HttpResponse.BodyHandlers.ofString());

        System.out.println("Product HTTP status = " + product.statusCode());
        System.out.println("Order HTTP status = " + order.statusCode());
    }
}
```

Trong ví dụ, server có thể trả `200` cho sản phẩm công khai, nhưng `401` cho đơn hàng nếu credential không hợp lệ. Một HTTP response `401` vẫn được trả về dưới dạng `HttpResponse`; còn lỗi DNS/TLS/kết nối có thể ném exception.

Nếu ứng dụng cần cookie tự động, `HttpClient` có thể được cấu hình với `CookieHandler` phù hợp (ví dụ `CookieManager`). Đó là **tính năng quản lý trạng thái phía client** được thêm vào; bản chất stateless của ngữ nghĩa request–response HTTP không thay đổi.

Mã mẫu tập trung vào ngữ nghĩa giao thức, chưa bao gồm quản lý token trong production, parse/validate JSON, timeout/retry chính sách riêng, log hoặc xử lý ngoại lệ đầy đủ. Miền `api.shop.example` là địa chỉ minh họa, không phải API đang hoạt động.

## 15. Quan sát bằng curl và DevTools

Để kiểm tra liệu một API có đang yêu cầu ngữ cảnh phiên không, hãy đọc **thông điệp thực tế** thay vì dựa vào việc “browser vẫn nhớ tôi”. Các lệnh sau dùng endpoint giả định:

**Request chỉ xác định tài nguyên:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

**Request gửi ngữ cảnh Bearer token:**

```bash
curl -i 'https://api.shop.example/v1/orders/O-501' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

**Request gửi session cookie giả định:**

```bash
curl -i 'https://shop.example/account/orders' \
  -H 'Cookie: sid=<opaque-random-session-id>'
```

`curl` không tự đoán danh tính người dùng từ request trước. Nếu muốn duy trì cookie qua nhiều lời gọi, có thể dùng tính năng cookie jar của `curl`, nhưng phải bảo vệ file chứa cookie như một credential.

Trên trình duyệt, mở **Developer Tools → Network** rồi:

1. Xem request đăng nhập và header response `Set-Cookie` (nếu hệ thống sử dụng cookie).
2. Xem request tiếp theo có `Cookie`/`Authorization` hay không; tránh chia sẻ giá trị bí mật.
3. So sánh hai request cùng endpoint: status, response body, header `Cache-Control`, `ETag`, `Vary`.
4. Nếu gặp `401` hoặc `403`, kiểm tra ngữ cảnh xác thực/quyền; nếu gặp `304`, xem dữ liệu cache đã có.
5. Nếu request mất kết nối mà không có status, phân biệt lỗi DNS, TLS, timeout client với HTTP `503`/`504` được gửi từ server/gateway.

**CORS không phải session hay cơ chế xác thực.** CORS là chính sách trình duyệt điều khiển việc JavaScript đọc response từ origin khác; preflight `OPTIONS` có thể xuất hiện trước request chính. Server vẫn phải xác thực và phân quyền độc lập; request bị browser chặn đọc response có thể vẫn đã đến server.

## 16. Những nhận định dễ nhầm

| Nhận định | Đúng hay sai? | Lý do |
|---|---|---|
| “HTTP stateless nên server không thể lưu đơn hàng.” | **Sai** | Trạng thái tài nguyên là việc của ứng dụng/database, không phải session tự động của HTTP. |
| “Đăng nhập bằng cookie làm HTTP trở thành một giao thức stateful.” | **Sai** | Cookie mang ngữ cảnh cho từng request; ứng dụng có thể giữ server-side session. |
| “Cùng TCP connection thì request sau tự mang quyền của request trước.” | **Sai** | Kết nối và phiên nghiệp vụ là hai khái niệm khác nhau. |
| “JWT chắc chắn khiến toàn bộ hệ thống stateless.” | **Sai** | Hệ thống còn trạng thái nghiệp vụ, có thể phải tra quyền và thu hồi token. |
| “Gửi lại POST sau timeout luôn an toàn vì HTTP stateless.” | **Sai** | HTTP không tự chống tạo trùng; kết quả request đầu có thể đã được ghi. |
| “Cùng URL và method luôn nhận cùng body.” | **Sai** | Resource thay đổi, cache và content negotiation có thể thay đổi representation. |
| “Cache lưu dữ liệu nghĩa là HTTP không stateless.” | **Sai** | Cache tối ưu việc tái dùng representation, không tạo session hội thoại bắt buộc. |
| “Một API HTTP có session store vẫn có thể hoạt động bình thường.” | **Đúng** | HTTP cho phép ứng dụng thiết kế cơ chế phiên riêng. |
| “Stateless trong REST thường là ràng buộc chặt hơn việc HTTP không có session bắt buộc.” | **Đúng** | REST nhấn mạnh request tự chứa ngữ cảnh tương tác, tránh lưu session client trên server. |

## 17. Bài tập kiểm tra tư duy stateless

### Tình huống 1 — đăng nhập

Sau khi đăng nhập, browser gửi `Cookie: sid=abc...` khi đọc `/account`. Server tìm được user ID trong session store. HTTP có đang tự nhớ danh tính từ request trước không?

**Gợi ý đáp án:** Không. Browser chuyển cookie ở request hiện tại; ứng dụng dùng cookie để tìm ngữ cảnh phiên đã lưu. HTTP chỉ cung cấp cơ chế trao đổi header.

### Tình huống 2 — load balancer

Request thứ nhất đến instance A, request thứ hai đến instance B. Cả hai cần biết ai đang đăng nhập. Có bắt buộc cho hai request chạy trên cùng kết nối hoặc instance không?

**Gợi ý đáp án:** Không bắt buộc. Dùng ngữ cảnh request và cơ chế xác thực/session store dùng chung nếu cần. Nếu server chỉ giữ session trong RAM instance A, hệ thống cần sửa kiến trúc phân phối session hoặc routing để không phụ thuộc ngẫu nhiên vào instance.

### Tình huống 3 — retry

Client gửi `POST /orders`, server tạo đơn thành công nhưng response `201` bị mất. Client có thể kết luận chưa có đơn chỉ vì chưa nhận status không?

**Gợi ý đáp án:** Không. Cần tra cứu kết quả hoặc dùng idempotency key được server triển khai khi gửi lại cùng ý định.

### Tình huống 4 — dữ liệu thay đổi

Hai request `GET /products/P-42` liên tiếp trả giá lần lượt 120.000 và 125.000 VND. Điều này có vi phạm HTTP stateless không?

**Gợi ý đáp án:** Không. Trạng thái tài nguyên có thể thay đổi độc lập; stateless không có nghĩa response là hằng số.

### Tình huống 5 — task chạy nền

Server nhận `POST /reports`, trả `202` kèm `jobId=J-11`. Client sau đó gửi `GET /jobs/J-11`. Server đang giữ trạng thái job; có mâu thuẫn với HTTP không?

**Gợi ý đáp án:** Không. Job là tài nguyên nghiệp vụ có trạng thái; request thứ hai sử dụng ID để định danh tài nguyên cần đọc.

### Tình huống 6 — HTTP/2

Hai lời gọi HTTP/2 cùng dùng một TCP connection. Liệu server có được suy ra đó là một phiên đăng nhập duy nhất?

**Gợi ý đáp án:** Không. Một kết nối có nhiều stream/request; xác thực và quyền phải dựa trên ngữ cảnh phù hợp của từng request.

### Tình huống 7 — cache

Client gửi `If-None-Match: "v1"` và nhận `304`. Server có đang “nhớ client đã đọc phiên bản v1” không?

**Gợi ý đáp án:** Không bắt buộc. Chính client/cache gửi validator trong request hiện tại; server so với representation và quyết định trả `304` hoặc `200`.

## 18. Checklist ứng dụng HTTP stateless vào thiết kế tích hợp

1. **Định danh rõ tài nguyên:** URL/path/query và method có mô tả ý định của request không?
2. **Đủ ngữ cảnh cho từng lượt gọi:** URI, header, token/cookie, ID tài nguyên và body đã đúng hợp đồng chưa?
3. **Phân quyền độc lập:** server có kiểm tra người gọi được phép truy cập đúng resource trong từng request không?
4. **Tách session và resource state:** dữ liệu nghiệp vụ và trạng thái đăng nhập được lưu ở đâu, hết hạn và đồng bộ ra sao?
5. **Không phụ thuộc socket:** nếu server đổi instance hoặc HTTP client tái sử dụng kết nối, lời gọi vẫn hoạt động đúng chứ?
6. **Diễn giải representation:** `Accept`, `Content-Type`, status, body và cache validator có được xử lý đúng không?
7. **Cache/redirect:** client có hiểu `304`, `Location` và an toàn khi đi theo redirect không?
8. **Retry thao tác ghi:** nếu `POST` timeout, có cách xác minh kết quả hoặc chống lặp thật sự không?
9. **Công việc dài:** nếu trả `202 Accepted`, client có cách truy vấn trạng thái qua ID job không?
10. **Quan sát và bảo mật:** log/trace có đủ để ghép các lượt gọi mà không làm lộ cookie, token hoặc dữ liệu cá nhân không?

**Điểm cần ghi nhớ:** *HTTP stateless* nói về **ngữ nghĩa giao thức không tự duy trì ngữ cảnh phiên ứng dụng giữa các request**. Nó không phủ nhận trạng thái tài nguyên, giỏ hàng, đăng nhập, kết nối TCP/QUIC, cache hay tác vụ chạy nền. Khi cần “nhớ”, ứng dụng truyền ngữ cảnh rõ ràng qua URL, header, cookie/token và ID tài nguyên, rồi dùng dữ liệu nghiệp vụ phù hợp để xử lý. Hiểu ranh giới này giúp đọc đúng hành trình HTTP request–response, thiết kế API dễ mở rộng và xử lý chính xác cache, redirect, timeout cùng các lần gửi lại request.
