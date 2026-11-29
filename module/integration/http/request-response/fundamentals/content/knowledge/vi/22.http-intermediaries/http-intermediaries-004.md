# Host, :authority và thông tin máy chủ đích qua trung gian

Client gọi `https://api.example/v1/orders/42` nhưng request có thể đi qua CDN, reverse proxy, API gateway và vài backend nội bộ. Khi đọc log ở gateway, bạn thấy `Host: api.example`; ở backend lại thấy `Host: orders.internal`. Liệu client đã truy cập sai website? Không nhất thiết. **Địa chỉ public mà client yêu cầu, authority trong HTTP request, TLS server name và máy chủ upstream thực sự được kết nối có thể khác nhau** vì mỗi chặng có cách định tuyến và hợp đồng riêng.

Để hiểu chính xác hành trình HTTP request–response, ta phải biết:

- **Target URI** của tài nguyên mà request muốn thao tác, gồm scheme, authority, path và query.
- **`Host`** của HTTP/1.1 và **`:authority`** của HTTP/2–HTTP/3 dùng để mang thông tin authority cho request.
- **Endpoint kết nối thực tế** mà mỗi bên mở TCP/QUIC tới, có thể là proxy hoặc một instance backend.
- **SNI**, chứng thư TLS, ALPN, routing, forwarded metadata và những ranh giới tin cậy khác nhau tại mỗi hop.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mô-đun tập trung hiểu toàn bộ request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, cũng như đọc thông điệp, cache, redirect, content negotiation và lỗi truyền tải. Trong bài này, ta dùng thông tin máy chủ đích làm sợi chỉ xuyên suốt các kiến thức ấy.

Sau khi học, bạn có thể:

1. Tách được scheme, host, port, path, query trong URI và phân biệt **authority** với DNS/IP hoặc tên upstream.
2. Giải thích quy tắc `Host` trong HTTP/1.1, gồm thiếu/trùng/sai giá trị và **absolute-form** qua forward proxy.
3. Đọc các pseudo-header `:scheme`, `:authority` và `:path` ở HTTP/2–HTTP/3; biết vì sao không sao chép request line HTTP/1.1 vào field block.
4. Phân tích request-target **origin-form**, **absolute-form**, **authority-form** và **asterisk-form**.
5. Theo dõi việc proxy chọn đích, chuyển `Host`/`:authority`, sửa path và tạo thông tin `Forwarded` một cách có kiểm soát.
6. Nhận diện sự khác biệt giữa HTTP target authority, DNS address, TLS SNI và certificate identity.
7. Phòng tránh Host header injection, virtual-host confusion, request smuggling, open redirect, SSRF và cache trộn tenant.
8. Thực hành mô phỏng định tuyến trong Java 11 mà **không thực hiện kết nối mạng**.

## 1. Năm khái niệm thường bị gọi chung là “host”

Một URI minh họa:

~~~text
https://api.example:8443/v1/orders/42?view=summary
└─┬─┘   └─────┬────────┘└────┬──────┘└─────┬────┘
scheme    authority        path          query
          ├─ host: api.example
          └─ port: 8443
~~~

Để phân tích request qua proxy, đừng dùng một biến duy nhất `host` cho mọi trường hợp:

| Khái niệm | Nó nói về điều gì? | Ví dụ |
|---|---|---|
| **URI host** | Thành phần host trong authority của target URI | `api.example` |
| **Target authority** | Thông tin authority của URI đích, thường gồm host và port nếu có | `api.example:8443` |
| **HTTP `Host`/`:authority`** | Cách mang thông tin authority trong HTTP message ở phiên bản tương ứng | `Host: api.example:8443` |
| **TLS SNI/identity** | Tên được gợi ý trong TLS handshake và danh tính server phải xác thực | SNI `api.example`; chứng thư phù hợp `api.example` |
| **Connection peer/upstream endpoint** | Địa chỉ socket/QUIC endpoint mà hop hiện tại kết nối tới | Edge IP, `orders.internal:8443` hoặc một pod cụ thể |

Chúng thường có quan hệ, nhưng **không đồng nghĩa và không được tự động tin là bằng nhau**. Ví dụ, DNS có thể phân giải `api.example` thành địa chỉ của CDN; CDN lại mở kết nối tới `orders.internal`. URI mà browser nhìn thấy vẫn là `https://api.example/...`.

### 1.1. Authority không phải path

Hai URI sau có **cùng authority** nhưng **khác tài nguyên**:

~~~text
https://api.example/orders
https://api.example/users
~~~

Hai URI sau có **cùng path** nhưng **khác authority**:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

Không được xem hai request tới hai tenant là cùng target chỉ vì path giống nhau. Định tuyến và cache cần xét target URI đầy đủ theo ngữ nghĩa HTTP, không chỉ một chuỗi path.

### 1.2. Scheme ảnh hưởng origin và mặc định cổng

Thông thường `http://api.example/` và `https://api.example/` là **hai origin khác nhau**, cho dù có thể dùng cùng hostname. Port mặc định gắn với scheme (thường 80 cho `http` và 443 cho `https`). Việc URI **không viết port** và URI có viết port mặc định cần được canonicalize theo quy tắc URI/origin phù hợp, không nối chuỗi thủ công.

Không coi `api.example:8080` và `api.example:8443` là cùng authority chỉ vì host trùng. Port có thể quyết định virtual host, service, TLS endpoint và policy truy cập.

## 2. HTTP/1.1 Host: authority bắt buộc ở request

Một request HTTP/1.1 điển hình:

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example
Accept: application/json

~~~

HTTP/1.1 start-line ở đây chứa method và **origin-form request-target**; bản thân dòng `GET /v1/orders...` không có hostname. `Host` mang thông tin authority cần thiết để server xác định host đích, phục vụ virtual hosting và routing.

### 2.1. Các quy tắc quan trọng

- HTTP/1.1 client **phải sinh `Host`** trong request, kể cả khi request-target có dạng absolute-form.
- Server phải trả `400 Bad Request` cho request HTTP/1.1 **thiếu `Host`**, có **nhiều hơn một field line `Host`**, hoặc giá trị `Host` không hợp lệ.
- `Host` không phải một custom header muốn viết gì cũng được: nó mang host và port theo cú pháp authority liên quan, không chứa path/query.
- **Field name không phân biệt hoa–thường**: `Host` và `host` là cùng tên field, không thể dùng hai cách viết để tạo hai loại authority.
- Giá trị port, IPv6 literal, cú pháp tên host và quy tắc URI cần được parse đúng; không dùng phép tách chuỗi giản đơn dựa trên dấu `:` cho mọi trường hợp.

Hai request sau minh họa lỗi:

~~~http
GET /items HTTP/1.1
Accept: application/json

~~~

~~~http
GET /items HTTP/1.1
Host: api.example
host: admin.example

~~~

Request đầu **thiếu `Host`**. Request sau chứa **hai field line `Host`** bất kể chữ hoa–thường, nên không được lấy ngẫu nhiên giá trị đầu hoặc cuối.

### 2.2. Host phải phù hợp với target URI

~~~http
GET /items HTTP/1.1
Host: api.example:8443

~~~

Khi server nhận request trực tiếp và biết connection/scheme, nó có thể kết hợp request-target với authority theo quy tắc định tuyến để xác định tài nguyên đích. Nhưng nó vẫn phải kiểm tra authority **nằm trong tập origin mà server được cấu hình phục vụ**, thay vì nhận mọi host từ Internet như một yêu cầu nội bộ hợp lệ.

### 2.3. Host không được mang path hoặc scheme

Các giá trị minh họa:

| Field value | Đánh giá |
|---|---|
| `Host: api.example` | Dạng host hợp lệ thông thường |
| `Host: api.example:8443` | Dạng host và port |
| `Host: [2001:db8::1]:8443` | IPv6 literal trong dấu ngoặc vuông và port |
| `Host: https://api.example` | **Sai mục đích/cú pháp**: đây là URL có scheme, không phải Host value |
| `Host: api.example/orders` | **Sai**: Host không mang path |
| `Host: api.example?x=1` | **Sai**: query không thuộc Host |

`2001:db8::1` là IPv6 dùng trong tài liệu; không phải máy chủ ứng dụng thật. Với IPv6 và port, **dấu ngoặc vuông có ý nghĩa**, nên `split(":")` không phải cách parse authority đúng.

## 3. Bốn dạng request-target của HTTP/1.1

Theo HTTP/1.1, request-target không luôn là một chuỗi path. Có bốn dạng có mục đích khác nhau:

| Dạng | Ví dụ | Trường hợp tiêu biểu |
|---|---|---|
| **origin-form** | `GET /orders/42?view=full HTTP/1.1` | Request thông thường tới origin |
| **absolute-form** | `GET http://api.example/orders HTTP/1.1` | Request HTTP thông thường gửi qua forward proxy |
| **authority-form** | `CONNECT api.example:443 HTTP/1.1` | Yêu cầu proxy tạo tunnel đến authority |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS áp dụng tới server nói chung |

Việc nhìn thấy `api.example` trong request line **không đủ** để kết luận request là absolute-form: `CONNECT api.example:443` dùng authority-form và có ngữ nghĩa tunnel khác hẳn `GET http://api.example/...`.

### 3.1. Origin-form

~~~http
GET /products?page=2 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

Server dùng `Host` kết hợp scheme và request-target để xử lý đích. Query `page=2` nằm trong request-target, **không nằm trong `Host`**.

### 3.2. Absolute-form khi client nói chuyện với forward proxy

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: api.example:8080
Accept: application/json

~~~

Client **kết nối tới forward proxy** đã cấu hình, nhưng URI trong request line chỉ rõ **origin mà client muốn truy cập**. Forward proxy phân tích URI tuyệt đối rồi chọn destination connection phù hợp.

Đây là khác biệt giữa **địa chỉ socket đang mở tới proxy** và **tài nguyên đích nằm trong request HTTP**.

### 3.3. Authority-form với CONNECT

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Client yêu cầu proxy mở tunnel tới authority được chỉ định. Sau khi `CONNECT` được chấp nhận và response thành công hoàn tất phần header, các byte tiếp theo thuộc **tunnel**, thường chở TLS tới origin.

`CONNECT` không mang một path như `/v1/orders` và `200 Connection Established` cho tunnel **không phải** `200 OK` của request API chạy bên trong tunnel.

### 3.4. Asterisk-form với OPTIONS

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

`*` ở đây có nghĩa request được hướng tới server nói chung theo ngữ nghĩa OPTIONS. Nó **không phải wildcard host** hay cú pháp yêu cầu mọi backend chạy OPTIONS.

## 4. Forward proxy: absolute URI có quyền quyết định authority

Trường hợp quan trọng nhất khi đọc `Host` qua proxy là request HTTP/1.1 dạng **absolute-form**. Xem một thông điệp cố tình mâu thuẫn:

~~~http
GET http://catalog.example:8080/items HTTP/1.1
Host: attacker.example
Accept: application/json

~~~

Trong trường hợp này, **forward proxy phải xác định target dựa trên absolute request-target**, không tin `Host` mâu thuẫn. Khi proxy forward đến origin, nó phải tạo `Host` dựa trên authority từ URI tuyệt đối đã nhận.

Một request upstream có thể là:

~~~http
GET /items HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

Đây là quy tắc cốt lõi của HTTP/1.1 proxy forwarding nhằm hạn chế việc attacker đánh lừa định tuyến bằng hai nguồn authority mâu thuẫn.

### 4.1. Chọn IP không phải chọn Host

Proxy có thể phân giải `catalog.example` thành một hoặc nhiều IP, rồi dùng pool kết nối tới một endpoint cụ thể. Tuy vậy, **đích HTTP logic vẫn là catalog.example:8080**. IP chỉ nói về kết nối mạng được sử dụng; nhiều virtual hosts có thể cùng IP và một host có thể có nhiều IP.

### 4.2. Client không phải sửa URL tài nguyên thành URL proxy

Ứng dụng client muốn gọi:

~~~text
http://catalog.example/items
~~~

Proxy được cấu hình:

~~~text
proxy.corp.example:3128
~~~

Đừng đổi URI ứng dụng thành `http://proxy.corp.example/items`. Thay vào đó, HTTP client quản lý **proxy selection** riêng và gửi request-target theo quy tắc phiên bản/proxy. Nhầm lẫn hai địa chỉ dễ tạo lỗi DNS, sai Host, sai certificate và gửi credentials tới đích không mong muốn.

### 4.3. HTTPS qua forward proxy thường dùng CONNECT

Với HTTPS, HTTP forward proxy thông thường nhận:

~~~http
CONNECT catalog.example:443 HTTP/1.1
Host: catalog.example:443

~~~

Sau đó client thiết lập TLS qua tunnel và gửi HTTP request bên trong; proxy **không tự nhìn thấy `Host`/`:authority` của HTTP đã mã hóa** trong tunnel thông thường. TLS inspection được ủy quyền là một mô hình khác với điểm kết thúc TLS riêng, phải được phân tích theo trust boundary tương ứng.

## 5. HTTP/2: `:authority`, `:scheme` và `:path`

HTTP/2 không dùng request line văn bản như HTTP/1.1. Một request H2 thông thường được biểu diễn qua **pseudo-header fields**:

~~~text
:method: GET
:scheme: https
:authority: api.example:8443
:path: /v1/orders/42?view=summary
accept: application/json
~~~

Đây là **cách hiển thị logic** của field block cho mục đích học tập, **không phải byte wire của HTTP/2**. Trên wire, H2 sử dụng binary framing và cơ chế mã hóa field block.

### 5.1. Vai trò của từng pseudo-header

| Pseudo-header | Ý nghĩa |
|---|---|
| `:method` | HTTP method, ví dụ `GET`/`POST` |
| `:scheme` | Scheme của target URI, ví dụ `https` |
| `:authority` | Authority của target URI, ví dụ `api.example:8443` |
| `:path` | Path và query của target URI, ví dụ `/v1/orders?x=1` |
| `:status` | Status trong **response** HTTP/2/3, không phải request |

Các pseudo-header **không phải custom fields** muốn tự đặt sao cũng được: chúng có tên, thứ tự và các quy tắc sử dụng do giao thức định nghĩa. Ví dụ `:hostname` không phải tên thay thế hợp lệ cho `:authority`.

### 5.2. Khi nào dùng Host ở H2?

HTTP/2 có yêu cầu nghiêm ngặt về định dạng và tính nhất quán của thông tin authority. **Client tạo request mới nên sử dụng `:authority` để mang authority** theo quy tắc của HTTP/2; `Host` có ngữ nghĩa lịch sử của HTTP/1.1 và không nên được tự thêm như một “authority thứ hai” tùy ý.

Nếu một request H2 có cả `:authority` và field `host`, hai giá trị **không được mâu thuẫn** theo quy tắc của phiên bản. Một gateway không được nhận hai đích khác nhau rồi cho routing dựa vào một cái, authentication dựa vào cái còn lại. Khi chuyển H2 → H1, gateway cần **tạo `Host` hợp lệ từ target URI đã xác định**.

### 5.3. HTTP/2 không dùng Connection để mô tả authority

Các field kiểu HTTP/1.1 dành cho kết nối như `Connection`, `Keep-Alive`, `Proxy-Connection` và `Transfer-Encoding` bị cấm trong HTTP/2. Không viết:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
connection: keep-alive
~~~

Đây là **message sai quy tắc H2**. Authority là một phần ngữ nghĩa của request, còn chính sách giữ/đóng kết nối của HTTP/2 thuộc các cơ chế stream/frame/transport riêng.

### 5.4. CONNECT trong HTTP/2 không giống GET

Một CONNECT thường trong HTTP/2 dùng `:method: CONNECT` và `:authority` theo ngữ nghĩa tunnel; các pseudo-header khác được xử lý theo quy tắc CONNECT thay vì máy móc yêu cầu cùng bộ `:scheme`/`:path` như request GET thông thường.

~~~text
:method: CONNECT
:authority: api.example:443
~~~

Đây là ví dụ **CONNECT cơ bản**, không phải extended CONNECT cho WebSocket hoặc protocol extension khác. Với extended CONNECT, đặc tả riêng có thể dùng pseudo-header bổ sung và các điều kiện support tương ứng. Không suy rằng mọi CONNECT luôn dùng chính xác cùng header set.

## 6. HTTP/3: cùng ngữ nghĩa authority, khác cách vận chuyển

HTTP/3 cũng biểu diễn HTTP requests bằng pseudo-header và field sections, nhưng chạy trên **QUIC**, không phải HTTP/2 qua TCP. Ví dụ logic:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /catalog?page=2
accept-language: vi
~~~

Những điều vẫn đúng:

- `:authority` biểu diễn authority của target URI.
- Tên field trong HTTP/2/3 được truyền bằng **chữ thường**.
- Các field connection-specific kiểu HTTP/1.1 không được sao chép vào H3.
- Gateway cần xử lý nhất quán `:scheme`, `:authority` và `:path` trước khi định tuyến.

Những điều khác:

- HTTP/3 dùng **QUIC streams** và field sections thay vì TCP-based H2 frames.
- TLS 1.3 được tích hợp trong bảo mật/handshake QUIC.
- Request có thể đi qua H3 public edge rồi thành H2/H1 ở upstream; **origin không bắt buộc hỗ trợ H3**.

### 6.1. Một request có ba cách biểu diễn qua gateway

~~~mermaid
flowchart LR
    C["Browser: HTTP/3"] -->|"GET + :authority api.example"| E["CDN"]
    E -->|"HTTP/2 :authority api.example"| G["Gateway"]
    G -->|"HTTP/1.1 Host orders.internal"| O["Orders service"]
~~~

Đây là **một request logic qua nhiều hop**, không phải ba URL người dùng tự gõ. Gateway có thể thay **upstream target authority** khi gọi service nội bộ nhưng cần giữ/ngăn rò **public target identity** theo hợp đồng ứng dụng.

## 7. Từ request line/field block đến target URI đầy đủ

Khi debug, thay vì chỉ hỏi “Host là gì?”, hãy cố xác định **target URI** của request mà intermediary được phép xử lý.

### 7.1. HTTP/1.1 origin-form

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example

~~~

Với ngữ cảnh kết nối **HTTPS** của origin và `Host: api.example` hợp lệ, target URI logic là:

~~~text
https://api.example/v1/orders/42?view=summary
~~~

Không có nghĩa có thể suy scheme từ `Host` **một mình**: `Host` không mã hóa scheme. Thông tin scheme đến từ kết nối/giao thức/những quy tắc tái tạo target URI tương ứng.

### 7.2. HTTP/1.1 absolute-form

~~~http
GET http://api.example:8080/v1/items HTTP/1.1
Host: wrong.example

~~~

Trong trường hợp proxy nhận absolute-form, target URI là URI nằm **trực tiếp trong request-target**; proxy không được dùng `wrong.example` để thay authority của URI đó.

### 7.3. HTTP/2/3

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/items?limit=10
~~~

Các pseudo-header cho biết target URI logic:

~~~text
https://api.example/v1/items?limit=10
~~~

Nhưng `:authority` vẫn **không** phải địa chỉ IP mà QUIC/TCP connection phải kết nối tới; DNS, proxy route, CDN/service discovery sẽ xác định endpoint mạng.

### 7.4. CONNECT là ngoại lệ về ý nghĩa target

`CONNECT api.example:443` hoặc một H2/H3 CONNECT tương ứng mô tả **authority của tunnel endpoint**, không tự tạo `GET https://api.example/`. Sau khi tunnel được thiết lập, giao thức chạy bên trong có thể gửi request đến một target khác theo chính sách và khả năng của tunnel. Không ghép thêm `/` và gọi đó là resource request của CONNECT.

## 8. Reverse proxy: public Host và upstream Host có thể khác

Kiến trúc:

~~~mermaid
flowchart LR
    C["Client"] -->|"https://api.example/v1/orders/42"| E["Reverse proxy"]
    E -->|"http://orders.internal:8080/orders/42"| O["Orders backend"]
    O --> E
    E --> C
~~~

Hai request thực tế có thể được trình bày:

**Hop A — client → reverse proxy:**

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

**Hop B — reverse proxy → backend (một cấu hình minh họa):**

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8080
Accept: application/json

~~~

Proxy đã thực hiện hai biến đổi theo hợp đồng:

1. **Path rewrite:** bỏ prefix `/v1` trước khi gọi backend.
2. **Target authority/upstream:** chọn `orders.internal:8080` làm authority của request tới backend và kết nối tới một endpoint tương ứng.

Client **không** biết hoặc không cần biết tên `orders.internal`. Hành vi này không tự là lỗi HTTP; nó thuộc thiết kế của reverse proxy.

### 8.1. Hai chiến lược Host thường gặp

| Chiến lược | Upstream Host | Khi nào phù hợp |
|---|---|---|
| **Giữ public authority** | `Host: api.example` | Backend được thiết kế xử lý virtual host công khai, route theo public host |
| **Dùng upstream authority** | `Host: orders.internal:8080` | Backend định tuyến theo service host nội bộ, proxy chuyển thông tin origin công khai bằng cơ chế tin cậy khác khi cần |

Cả hai có thể xuất hiện trong hệ thống hợp lệ. Không có một quy tắc “reverse proxy **luôn** phải giữ `Host`” hoặc “reverse proxy **luôn** phải thay `Host`”. Điều phải bảo đảm là **target URI của hop đầu ra nhất quán với routing, TLS và policy bảo mật**, đồng thời những tính năng dùng URL public không bị hỏng.

### 8.2. HTTP Host không phải bằng chứng backend nhận kết nối từ client

Backend thấy `Host: api.example` không chứng minh client **kết nối trực tiếp** đến backend. Reverse proxy có thể đã giữ public Host, còn TCP peer của backend là IP của gateway.

Ngược lại, backend thấy `Host: orders.internal` không có nghĩa browser truy cập URL nội bộ. Hãy đối chiếu **upstream URL**, `Forwarded`, trace và cấu hình proxy.

### 8.3. Không thể tự sao chép Host khi đã đổi target

Proxy chuyển sang endpoint upstream mới phải xác định rõ authority mà backend phục vụ. Nếu giữ `Host: api.example` nhưng backend chỉ nhận `orders.internal`, backend có thể trả `404`/`421`/`400` hoặc route nhầm. Nếu thay `Host` nhưng backend cần public host để tạo link, nó có thể phát sinh redirect nội bộ.

Đó là **bài toán hợp đồng end-to-end của kiến trúc**, không thể sửa bằng một quy tắc copy string chung.

## 9. SNI, TLS certificate, DNS và ALPN: thông tin đích của từng tầng

Sơ đồ ví dụ:

~~~text
Browser
   DNS api.example → edge address
   TLS A: SNI api.example, certificate phù hợp public origin
   HTTP/2: :authority api.example
       ↓
   Edge / gateway
       DNS/service discovery orders.internal → backend address
       TLS B: SNI orders.internal, certificate phù hợp upstream identity
       HTTP/1.1: Host orders.internal
       ↓
   Orders backend
~~~

**DNS, TLS và HTTP giải quyết các câu hỏi khác nhau**.

### 9.1. DNS nói “kết nối tới địa chỉ nào?”

DNS thường giúp phân giải host name thành địa chỉ mạng. Một host có thể có nhiều IP; một IP có thể phục vụ nhiều tên. DNS result **không chứng minh** hostname trong `Host` là được phép hoặc certificate server hợp lệ.

Trong hệ thống có proxy, DNS còn có thể được thực hiện **bởi proxy** hoặc **bởi client**, tùy kiến trúc. Đừng giả định nếu browser biết `api.example` thì nó phải kết nối trực tiếp tới IP origin.

### 9.2. TLS SNI nói “đang gợi ý tên TLS server nào?”

SNI là phần của TLS handshake khi được dùng, giúp phía nhận chọn TLS context/chứng thư. Nó không chứa HTTP path và **không phải credentials**. Tên SNI có thể khác `Host`/`:authority` trong những tình huống hợp lệ hoặc sai cấu hình; server phải kiểm tra **đúng authority request** theo chính sách origin.

### 9.3. TLS certificate nói về identity của endpoint TLS

Client xác thực chứng thư của điểm kết thúc TLS theo host/identity được phép, chain và trust policy. Nếu proxy kết thúc TLS:

- Browser xác thực **edge** cho public origin.
- Edge tạo TLS upstream và xác thực **backend** theo identity upstream đã cấu hình.
- Hai hop có **hai TLS sessions độc lập**; chứng thư public và chứng thư backend không nhất thiết có cùng tên.

Không tắt hostname verification chỉ vì upstream dùng một host khác public Host. Hãy sửa certificate SAN, service identity hoặc cấu hình tên endpoint đúng.

### 9.4. ALPN nói “trên kết nối này nói giao thức gì?”

ALPN trong TLS handshake có thể thương lượng `h2` hoặc `http/1.1`. Một gateway có thể nhận H2 bên ngoài và gọi H1 bên trong. **ALPN của hop A không quyết định phiên bản HTTP của hop B**.

HTTP/3 chạy qua QUIC với TLS 1.3 tích hợp. Nó không phải “HTTP/2 qua TCP đổi số version”, và gateway nhận H3 vẫn có thể chuyển sang H2/H1 upstream.

### 9.5. `421 Misdirected Request` và connection coalescing

Với HTTP/2, client có thể tái sử dụng một TLS connection cho nhiều origin trong **những điều kiện cho phép**. Nếu server không được cấu hình/không có quyền xử lý origin được yêu cầu trên connection đó, `421 Misdirected Request` có thể phù hợp.

Khi gặp `421`, hãy kiểm tra **`:authority`, chứng thư/TLS, connection reuse và virtual-host routing**, không mặc định rằng DNS luôn sai.

## 10. `Forwarded` và `X-Forwarded-Host`: mô tả public origin qua proxy

Khi reverse proxy thay `Host` thành tên upstream, backend có thể vẫn cần **public host/scheme** để tạo redirect, absolute URL hoặc cookie. Một cơ chế là trường chuẩn `Forwarded`:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

Hoặc những convention thường gặp:

~~~http
X-Forwarded-Host: api.example
X-Forwarded-Proto: https
X-Forwarded-For: 192.0.2.10
~~~

`192.0.2.10` là địa chỉ ví dụ dành cho tài liệu. Các field này có thể mô tả request gốc theo cách proxy đã quan sát, nhưng **không tự mang tính xác thực**.

### 10.1. Forwarded không phải Host thay thế mặc định

`Host`/`:authority` tham gia xác định target URI của **request hiện tại**. `Forwarded` mô tả một hoặc nhiều thuộc tính mà proxy khai báo về request đã đi qua trung gian. Chúng có **ngữ nghĩa và ranh giới tin cậy khác nhau**.

Nếu backend nhận:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Forwarded: proto=https;host=api.example

~~~

thì request hiện tại được gửi tới upstream authority `orders.internal`, còn `Forwarded` có thể cho biết public origin trước đó theo chính sách proxy.

**Không dùng giá trị `Forwarded` do bất kỳ client nào tự gửi để ghi đè Host/routing hoặc tạo link nhạy cảm.**

### 10.2. Tấn công spoofing

Client từ Internet có thể gửi:

~~~http
GET /reset-password HTTP/1.1
Host: api.example
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: http

~~~

Nếu edge không loại/chuẩn hóa những field này và backend tin chúng, backend có thể tạo:

~~~http
Location: http://attacker.example/reset-password
~~~

Đó là một **lỗi trust boundary có thể dẫn đến open redirect hoặc link poisoning**, không phải đặc tính được HTTP yêu cầu.

### 10.3. Chính sách trust proxy nên rõ ràng

1. **Edge nhận request bên ngoài** phải phân biệt metadata do client đưa vào với metadata nó tự quan sát/xác minh.
2. Edge **xóa hoặc chuẩn hóa** `Forwarded` và `X-Forwarded-*` không tin cậy trước khi truyền thông tin nguồn.
3. Backend chỉ tin metadata khi hop kết nối đến từ **proxy nằm trong danh sách tin cậy**, qua kênh được bảo vệ thích hợp.
4. Với nhiều proxy, xác định thuật toán xử lý **chuỗi các phần tử**; không lấy đại phần tử đầu/cuối làm client IP hoặc public host.
5. Với login/reset password/payment, ưu tiên **public base URL được cấu hình/allowlist**, không tự nối Host/Forwarded tùy ý.

### 10.4. `Via` là một field khác

~~~http
Via: 1.1 edge-proxy
~~~

`Via` giúp ghi nhận các HTTP intermediaries tham gia chuyển tiếp theo quy tắc HTTP. Nó **không phải** `Connection` và cũng không tự chứng thực danh tính proxy; không dùng một giá trị `Via` tự khai báo làm điều kiện cấp quyền.

## 11. Định tuyến theo host và path ở API gateway

Một gateway thường sử dụng **cả authority và path**, không chỉ một field đơn lẻ:

| Public authority | Path rule | Upstream pool |
|---|---|---|
| `api.example` | `/v1/orders` và các segment con | `orders-service` |
| `api.example` | `/v1/users` và các segment con | `users-service` |
| `admin.example` | `/dashboard` và các segment con | `admin-service` |
| `static.example` | `/assets` và các segment con | `static-service` |
| Authority không được cấp phép | Bất kỳ | **Reject** |

### 11.1. Host validation trước khi route

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Authority hợp lệ và được phục vụ?"}
    B -->|"Không"| X["Reject / error"]
    B -->|"Có"| C{"Path rule phù hợp?"}
    C -->|"Không"| Y["404 hoặc fallback có chủ đích"]
    C -->|"Có"| D["Policy auth / quota / cache"]
    D --> E["Upstream pool"]
    E --> F["Backend instance"]
~~~

Đây là pipeline minh họa; thứ tự policy cụ thể tùy sản phẩm. Điều quan trọng là **client không được chọn một backend đặc quyền chỉ bằng cách tùy ý gửi Host hoặc path** khi hệ thống chưa kiểm soát authority và authorization.

### 11.2. Exact host, wildcard và default

Một hệ thống có thể có route:

~~~text
api.example              → public API
admin.example            → admin application
*.tenant.example         → tenant router
unknown host             → reject
~~~

Không có bảo đảm mọi sản phẩm cùng ưu tiên exact/wildcard/default theo một thứ tự mặc định. Phải xác định và kiểm thử precedence cụ thể, tránh cấu hình wildcard tràn sang host nhạy cảm.

### 11.3. Path matching phải nhất quán

Nếu prefix route là `/api` theo **ranh giới segment**, `/api` và `/api/users` match; `/apis`, `/api-v2` không match. Một phép `startsWith("/api")` thô sẽ match sai.

Các dạng `/api/../admin`, `/api/%2e%2e/admin`, `/api%2Fadmin` phải được xử lý theo **URI canonicalization policy nhất quán** giữa gateway và backend. Không dùng raw path để cấp quyền trong khi backend normalize lại theo cách khác.

### 11.4. Route không đồng nghĩa authorization

`Host: admin.example` và path `/dashboard` không chứng minh người dùng là admin. Gateway/backend vẫn cần xác thực principal, kiểm tra roles/scopes/tenant và quyền của tài nguyên. `Forwarded: host=admin.example` do client gửi **càng không** phải chứng cứ cấp quyền.

## 12. Absolute URL, Location và redirect sau reverse proxy

Backend được cấu hình dùng `orders.internal` có thể trả:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

Nếu gateway forward nguyên `Location`, client có thể nhận hostname không truy cập được hoặc thông tin mạng nội bộ. URL công khai cần được tạo theo **hợp đồng API**:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

### 12.1. `201 Created` không tự là redirect

`201` báo tạo tài nguyên thành công; `Location` có thể chỉ định URI của tài nguyên mới. Nó **không buộc client tự gửi request GET mới** như một redirect `3xx`.

### 12.2. Redirect 3xx tạo request mới

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

Đây là **response hướng dẫn client**. Nếu follow, client tạo request mới đến target trong `Location`, cần áp dụng redirect policy và đánh giá credentials/body, đặc biệt khi đổi origin. Đây không phải hành vi tương đương gateway **nội bộ forward cùng request** sang một backend khác.

### 12.3. Relative Location

Một response có thể dùng URI reference tương đối:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/42
Content-Length: 0

~~~

Client giải quyết `Location` tương đối theo target URI của response phù hợp quy tắc URI. Cách này có thể tránh một số lỗi hard-code hostname backend, nhưng **không tự sửa được mọi vấn đề**: path prefix, reverse proxy rewrite, scheme và public origin vẫn phải nhất quán.

### 12.4. Redirect loop vì sai scheme/host

~~~text
Client GET https://api.example/login
 → Edge kết thúc TLS, gửi http://backend/login
 → Backend nghĩ public request là HTTP và trả:
   301 Location: https://api.example/login
 → Client gọi lại chính URL ban đầu
 → Lặp lại
~~~

Khắc phục bằng **trusted public scheme**/base URL và phân định nơi áp dụng HTTPS redirect. Không chọn `X-Forwarded-Proto` bất kỳ từ client bên ngoài để “cứu” loop.

## 13. Cookie, Origin và CORS theo authority công khai

### 13.1. Cookie scope không dựa vào hostname backend

Browser gọi `https://api.example`, trong khi gateway gọi `orders.internal`. Một response:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

được browser đánh giá theo **public response URL, cookie attributes và cookie policy**. Nếu backend cố phát:

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Path=/
~~~

thì cookie thường không có domain hợp lệ đối với `api.example` mà browser đang truy cập. Gateway/backend cần bảo đảm `Domain`, `Path` và `Secure` phù hợp public origin; không sao chép hostname nội bộ ra browser.

### 13.2. Host không quyết định mọi scope bảo mật

Cookie có domain/path scope và các điều kiện như `Secure`, `SameSite`; `Origin` trong CORS lại có **scheme + host + port**. Hai URL:

~~~text
https://app.example
https://api.example
~~~

là **khác origin** theo mô hình browser dù có thể cùng registrable domain. Browser `fetch` có thể cần CORS khi gọi chéo origin. Không thể chỉ so một phần hostname rồi kết luận “cùng site = cùng origin”.

### 13.3. Origin request header không phải authority target

Ví dụ:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example

~~~

- `Host` nêu authority request đích.
- `Origin`, khi được gửi, mô tả **origin của ngữ cảnh tạo request** theo quy tắc browser/web.

Không route tới `app.example` vì nhìn thấy `Origin: https://app.example`. CORS xử lý xem browser có được phép đọc response cross-origin, **không xác thực người dùng**.

### 13.4. CORS qua gateway

Preflight có thể là:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

~~~

Một gateway có thể trả response CORS hợp lệ theo policy mà không forward tới backend, hoặc backend có thể phụ trách. Dù chọn kiến trúc nào, **Host của request đích** và **Origin của browser** phải được xử lý như hai khái niệm tách biệt.

## 14. Cache key, Vary và nguy cơ trộn dữ liệu nhiều host

Giả sử một CDN phục vụ:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

Nếu cache key sai chỉ gồm path `/profile`, response của tenant A có thể bị dùng cho tenant B. **Target URI/authority là thành phần quan trọng của ngữ nghĩa chọn response**, không thể xem hai host khác nhau như một tài nguyên chỉ vì chúng cùng IP hoặc cùng backend.

### 14.1. Cacheable response và biến thể

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120

~~~

Cache phải xem target URI, freshness, `Vary` và các hạn chế sử dụng response. Không chỉ dựa trên path và bỏ qua `Accept-Language` hoặc `Accept-Encoding` nếu chúng ảnh hưởng biểu diễn.

### 14.2. Public Host và upstream Host trong cache

Nếu CDN/Gateway chuyển `Host: api.example` thành `Host: orders.internal`, không được để shared cache vô tình gộp tất cả public host thành một cache entry chỉ vì backend host giống nhau. Cần một mô hình **cache key tương ứng với target URI logic, representation và ranh giới tenant**.

### 14.3. Authorization và cookie

Với request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

shared cache có các hạn chế đặc biệt với request chứa `Authorization`, cùng quy tắc `Cache-Control` và scope. Với dữ liệu cá nhân nhạy cảm, API thường dùng:

~~~http
Cache-Control: private, no-store
~~~

Không thay authentication bằng `Vary: X-User-ID` hoặc bằng cách đặt cookie vào cache key tùy tiện. **Host validation, authorization và cache policy phải cùng bảo vệ ranh giới tenant.**

## 15. Hop-by-hop fields, framing và Host: không được đánh đồng

Một proxy chuyển HTTP message qua nhiều hop cần loại hoặc xử lý các **connection-specific fields** như `Connection`. Nhưng **`Host` không phải tùy chọn kết nối kiểu `Connection: close`**; nó có vai trò xác định target authority theo quy tắc HTTP.

### 15.1. Ví dụ Connection options

Client gửi:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Connection: X-Hop-Trace, close
X-Hop-Trace: edge-7
Accept: application/json

~~~

Khi forward, proxy phải loại `Connection` và `X-Hop-Trace` được nêu. `close` chỉ áp dụng cho kết nối hiện tại, không ép upstream connection đóng theo. `Host` cần được **xử lý nhất quán với target của hop đầu ra**, không tùy tiện xóa để origin tự đoán.

### 15.2. Không dùng Connection để đánh dấu Host hop-only

Một message đáng ngờ:

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Host

~~~

Sender **không được dùng `Connection` để nêu field cần thiết cho thông điệp end-to-end** như `Host` trong một request thông thường. Gateway nên phát hiện input bất thường và áp dụng rejection/validation phù hợp, không để attacker khiến tầng trung gian loại Host rồi định tuyến tới một default virtual host nhạy cảm.

### 15.3. HTTP/1.1 framing khác HTTP/2/3

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

~~~

Một proxy đổi H1 → H2 phải giải mã **chunk framing** rồi gửi năm byte ASCII `hello` qua H2 DATA frames. Nó **không** chỉ xóa `Transfer-Encoding` trong khi vẫn chuyển các marker `5`/`0` làm application data.

### 15.4. Content-Encoding không giống Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

`Content-Encoding: gzip` mô tả representation coding; `Transfer-Encoding: chunked` mô tả transfer coding/framing H1 ở hop hiện tại. Proxy dechunk không tự giải nén gzip; nếu biến đổi content phải sửa metadata và framing tương ứng.

### 15.5. Framing mâu thuẫn có thể gây request smuggling

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender không được tạo message có đồng thời `Transfer-Encoding` và `Content-Length`. Nếu proxy và origin bất đồng về ranh giới request, đó là nguy cơ request smuggling. Gateway nên từ chối input mơ hồ hoặc xử lý theo các quy tắc RFC nghiêm ngặt, không chọn tùy tiện cách hiểu dựa trên parser nào “dễ”.

**Một Host/authority chính xác không cứu được request có framing sai**, và ngược lại framing đúng không cứu được định tuyến nhầm authority.

## 16. Các lỗ hổng thường gặp từ Host và authority

### 16.1. Host header injection

Ứng dụng tạo link:

~~~text
passwordResetUrl = "https://" + request.host + "/reset?token=..."
~~~

Nếu attacker có thể gửi `Host: attacker.example` và server không kiểm tra authority, email reset password có thể chứa link do attacker điều khiển. Tương tự, `Location` redirect hoặc canonical links có thể bị poison.

**Giảm thiểu:** cấu hình public base URL, allowlist authority, mapping tenant có kiểm chứng và validate cả scheme/port; không xây URL nhạy cảm bằng chuỗi từ Host chưa tin cậy.

### 16.2. Virtual-host confusion

Một edge phục vụ cả `api.example` và `admin.example`. Nếu default route chấp nhận Host lạ rồi forward vào admin backend, attacker có thể truy cập chức năng ngoài ý định. Luôn có **default-deny hoặc fallback an toàn**, không dùng host wildcard để vượt qua authentication.

### 16.3. Domain fronting và SNI/authority mismatch

TLS SNI và HTTP target authority là các tín hiệu ở **hai tầng khác nhau**. Một hệ thống có thể gặp request có SNI của một host nhưng `Host`/`:authority` yêu cầu host khác. Không tự coi điều đó là hợp lệ hoặc không hợp lệ trong mọi trường hợp; cần xét **origin coalescing, TLS identity, routing policy và sự cho phép của dịch vụ**.

Nếu policy yêu cầu chúng khớp theo một quan hệ cụ thể, phải **enforce** tại edge/gateway, không chỉ dựa vào DNS hoặc tin một giá trị duy nhất.

### 16.4. Authority parsing: IPv6, port, IDNA và ký tự lạ

Một parser tự viết có thể nhầm:

~~~text
api.example:8443
[2001:db8::1]:8443
api.example.
API.EXAMPLE
xn--example-idna.example
~~~

Không có một phép cắt chuỗi đơn giản xử lý đúng mọi host/port. Cần URI/HTTP parser tuân thủ chuẩn, chính sách hostname canonicalization, IDNA và IPv6 phù hợp, đồng thời kiểm tra port/allowlist. Không tự decode percent-encoding nhiều lần hoặc xóa dấu chấm cuối hostname mà không có quy tắc thống nhất.

### 16.5. Forwarded Host spoofing

~~~http
Host: api.example
X-Forwarded-Host: admin.example
~~~

Nếu client trực tiếp tới edge và có thể tự gửi `X-Forwarded-Host`, backend **không được** dùng nó làm authority đã xác thực hoặc tenant identity. Edge phải loại/chuẩn hóa metadata trước khi tạo header tin cậy cho upstream.

### 16.6. Open redirect và SSRF

Một service nhận đích từ Host/Forwarded hoặc input URL rồi tạo `Location` hoặc fetch URL đó có thể bị dẫn tới domain attacker hoặc mạng nội bộ. Với outbound HTTP fetch:

1. Allowlist scheme, host/port và đích sử dụng.
2. Kiểm tra địa chỉ IP sau DNS resolution và đích kết nối thực tế theo policy.
3. Kiểm tra lại **từng redirect hop**, không chỉ URL đầu tiên.
4. Chặn loopback/private/link-local/metadata endpoints nếu không được phép.
5. Không cho custom Host/Forwarded override một URL đã được kiểm tra mà không tái kiểm.

### 16.7. Host và Content-Length mâu thuẫn là hai lớp lỗi riêng

Một request có hai `Host` field lines đã sai về target authority. Một request có hai framing mechanisms mâu thuẫn lại sai về message boundaries. **Cả hai đều có thể gây bất đồng giữa edge và origin**; parser nên từ chối rõ input không hợp lệ và thống nhất quyết định giữa các hop.

### 16.8. Log và privacy

Ghi log public authority, route name và upstream identity giúp debug; nhưng không ghi nguyên `Authorization`, `Cookie`, `Set-Cookie`, credential trong URL hoặc query chứa token. Các forwarded fields có thể do attacker tạo nên phải **sanitize** trước khi đưa vào log/tracing hoặc hiển thị trên giao diện quản trị.

## 17. Java 11+: dựng target URI và mô phỏng route, không gửi mạng

Ví dụ dưới đây dùng `java.net.URI` và `HttpRequest` để **hiển thị host/scheme/port/path mà ứng dụng Java nhìn thấy**, sau đó chọn upstream bằng một tập route cho phép. Nó **không mở socket**, không thực hiện TLS handshake và không là reverse proxy thật.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;

public class AuthorityRoutingDemo {
    static final class Route {
        final String publicHost;
        final String prefix;
        final URI upstreamBase;

        Route(String publicHost, String prefix, URI upstreamBase) {
            this.publicHost = publicHost;
            this.prefix = prefix;
            this.upstreamBase = upstreamBase;
        }
    }

    // Hợp đồng minh họa, không phải discovery hoặc config production.
    static final List<Route> ROUTES = List.of(
        new Route("api.example", "/v1/orders",
            URI.create("https://orders.internal:8443")),
        new Route("api.example", "/v1/users",
            URI.create("https://users.internal:8443")),
        new Route("static.example", "/assets",
            URI.create("https://static.internal:8443"))
    );

    static boolean segmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    static Route chooseRoute(URI publicTarget) {
        // Demo chấp nhận một nhóm URL hẹp, không thay thế parser ở edge.
        if (!"https".equalsIgnoreCase(publicTarget.getScheme())
            || publicTarget.getUserInfo() != null
            || publicTarget.getHost() == null
            || !(publicTarget.getPort() == -1
                 || publicTarget.getPort() == 443)) {
            throw new IllegalArgumentException("Invalid public target");
        }

        String host = publicTarget.getHost().toLowerCase(Locale.ROOT);
        String path = publicTarget.getRawPath();

        // Mô hình nhỏ từ chối encoded/ambiguous paths.
        if (path == null || path.isEmpty() || path.contains("%")
            || path.contains("//") || path.contains("/../")
            || path.contains("/./")) {
            throw new IllegalArgumentException("Unsupported path");
        }

        for (Route route : ROUTES) {
            if (route.publicHost.equals(host)
                && segmentPrefix(path, route.prefix)) {
                return route;
            }
        }
        throw new IllegalArgumentException("No permitted route");
    }

    public static void main(String[] args) {
        URI target = URI.create(
            "https://api.example/v1/orders/42?view=summary");
        HttpRequest request = HttpRequest.newBuilder(target)
            .header("Accept", "application/json")
            .GET()
            .build();

        Route route = chooseRoute(request.uri());
        System.out.println("Public URI: " + request.uri());
        System.out.println("Scheme: " + request.uri().getScheme());
        System.out.println("Host: " + request.uri().getHost());
        System.out.println("Port: " + request.uri().getPort());
        // -1: URI không ghi port; HTTPS thường dùng mặc định 443
        System.out.println("Raw path: " + request.uri().getRawPath());
        System.out.println("Route prefix: " + route.prefix);
        System.out.println("Upstream base: " + route.upstreamBase);
        // https://orders.internal:8443
    }
}
~~~

### 17.1. Những gì ví dụ chứng minh

1. **Public target URI** và **upstream base URI** là hai giá trị tách biệt.
2. `getHost()` lấy host từ URI; `getPort() == -1` biểu thị **port không được viết tường minh**, không có nghĩa kết nối dùng port -1.
3. Bài toán routing cần kiểm tra **scheme + host + path**, không chỉ route theo path.
4. `segmentPrefix("/v1/orders/42", "/v1/orders")` là đúng, nhưng `/v1/orders-admin` không match.
5. `HttpRequest.newBuilder` tạo request object; nó **không cho thấy byte H1 `Host` hay H2 `:authority` trên wire**, vì chúng được thư viện và protocol xử lý khi thực sự gửi.

### 17.2. Giới hạn bảo mật — không dùng code làm gateway production

- Mã **không đọc request HTTP trên wire**, không validate duplicate `Host`, H2 pseudo-header ordering, SNI, ALPN hoặc TLS certificate.
- Mã **không canonicalize IDNA/IPv6/port** đầy đủ. `getHost()` của URI không thay thế parser HTTP và danh sách public origins được cấu hình đúng.
- Mã cố ý từ chối percent-encoded path; một API thật có thể cần path encoding hợp lệ và phải có một **canonicalization policy thống nhất** thay vì dùng các phép kiểm tra chuỗi đơn giản.
- Mã **không rewrite path**, tạo upstream request, cân bằng tải, kiểm tra healthy instances hay xác thực user.
- Mã **không thực hiện cache, CORS, redirects, cookies, framing, trailers, HTTP/2/3 conversion hoặc security middleware**.
- Muốn chuyển tiếp HTTP thực tế phải dùng HTTP server/proxy framework hiểu request-target, URI, message framing, connection lifecycle và trust boundary theo chuẩn.

### 17.3. Một vài tình huống test route

| URI | Kết quả theo ví dụ |
|---|---|
| `https://api.example/v1/orders/42` | `https://orders.internal:8443` |
| `https://api.example/v1/users/7` | `https://users.internal:8443` |
| `https://static.example/assets/a.css` | `https://static.internal:8443` |
| `https://api.example/v1/orders-admin` | Không match |
| `https://unknown.example/v1/orders` | Không được phép |
| `http://api.example/v1/orders` | Scheme không được phép |
| `https://api.example:9443/v1/orders` | Port không được phép |
| `https://api.example/v1/orders%2Fadmin` | Ví dụ từ chối encoded path |

Đây là **test của mô hình route minh họa**, không phải lời khẳng định rằng mọi gateway chuẩn phải từ chối percent-encoded URI hoặc mọi port khác 443.

## 18. Quy trình debug Host/authority qua nhiều hop

Khi gặp lỗi “Host sai”, “404 ở gateway nhưng backend chạy được”, “421 trên H2” hoặc “Location về domain nội bộ”, hãy vẽ đường đi trước.

~~~text
Browser
  URL: https://api.example/v1/orders/42
  TLS: SNI api.example
  HTTP: :authority api.example
      ↓
CDN / edge
  public origin / virtual host
  gateway route và proxy trust
      ↓
API gateway
  upstream target: orders.internal:8443
  TLS: server identity orders.internal
  HTTP/1.1: Host orders.internal:8443
      ↓
Backend
  tạo response theo hợp đồng public URL
      ↓
Browser nhận status / Location / Cookie / content
~~~

### 18.1. Checklist theo thứ tự

1. **Target public URL:** scheme, authority, explicit port, path và query của request ban đầu là gì?
2. **Request-target format:** origin-form, absolute-form, CONNECT authority-form hay H2/H3 pseudo-header?
3. **Host validation:** request H1 có thiếu hoặc lặp `Host`, Host sai ngữ pháp không?
4. **Authority consistency:** có thông tin đích mâu thuẫn giữa request-target, `Host` hoặc `:authority` không?
5. **TLS/DNS:** client đã kết nối tới đâu, SNI và certificate có phù hợp public origin không?
6. **Virtual host routing:** exact/wildcard/default và route priority quyết định backend nào?
7. **Path rewrite:** upstream nhận URI/path nào, có encoded-path confusion không?
8. **Upstream connection:** server identity, SNI, ALPN, IP/port, TLS policy của hop đó?
9. **Forwarded metadata:** `Forwarded`/`X-Forwarded-Host` đến từ nguồn tin cậy hay client tự khai?
10. **Response fields:** `Location`, `Set-Cookie`, `Cache-Control`, `Vary`, `Content-Encoding` có phù hợp public origin không?
11. **Framing/version:** H1 `Transfer-Encoding`/`Content-Length`, H2/H3 field block và DATA frames có đúng?
12. **Status source:** response do edge, gateway, cache hay origin tạo; đã che secrets trong log chưa?

### 18.2. Triệu chứng thường gặp

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
|---|---|---|
| H1 nhận `400` ngay tại edge | Thiếu/trùng/sai `Host` hoặc malformed request | Đọc raw HTTP message hợp lệ, sửa client/parser |
| `404` chỉ với một domain | Virtual host không match, default route sai | Kiểm tra Host/authority allowlist và route table |
| `421` chỉ trên HTTP/2 | Origin/connection coalescing/authority mismatch | Kiểm tra TLS, `:authority`, policy origin |
| Backend log `orders.internal`, client gọi `api.example` | Proxy thay upstream Host có chủ đích | Đối chiếu public URL và upstream contract |
| Redirect tới `http://orders.internal` | Backend tạo Location từ upstream host | Dùng public base URL hoặc trusted proxy metadata |
| Vòng redirect HTTPS → HTTPS | Backend không biết public scheme | Xác minh edge TLS termination/Forwarded |
| Cookie không được lưu | Domain/Path/Secure/SameSite sai public origin | Xem `Set-Cookie` mà browser thực nhận |
| H2 malformed request | Field connection-specific kiểu H1 hoặc pseudo-header sai | Sửa protocol conversion, không copy H1 header lines |
| CDN trả dữ liệu tenant khác | Cache key bỏ authority hoặc auth policy sai | Xem target URI/cache key và response reuse |
| Gateway tạo link tới attacker domain | Host/Forwarded spoofing | Public host allowlist, xóa forwarded fields không tin |
| GET vào backend đúng nhưng 502 từ gateway | TLS upstream/ALPN/framing mismatch | Xem phase của hop gateway → backend |
| Gọi API bằng IP bị certificate error | TLS identity không khớp tên được xác thực | Dùng hostname/certificate hợp lệ, không tắt kiểm tra |

## 19. Bài tập tình huống có đáp án

### Bài A — Host khác IP?

Client gọi `https://api.example`; DNS trả địa chỉ của một CDN. 

**Hỏi:** Target HTTP có tự đổi thành URI dùng IP CDN không?

**Lời giải:** Không. Target URI vẫn là `https://api.example`. IP là endpoint mạng được chọn; HTTP authority, TLS identity và caching vẫn có ngữ nghĩa của public origin.

### Bài B — Thiếu Host trong HTTP/1.1

~~~http
GET /items HTTP/1.1
Accept: application/json

~~~

**Hỏi:** Server nên lấy hostname theo địa chỉ IP socket?

**Lời giải:** Không. HTTP/1.1 request thiếu `Host` là không hợp lệ; server phải trả `400 Bad Request` theo quy tắc H1.

### Bài C — Host viết hoa hai dòng

~~~http
GET /items HTTP/1.1
Host: api.example
host: admin.example

~~~

**Hỏi:** Có thể coi đây là hai tên header khác nhau không?

**Lời giải:** Không. Tên field không phân biệt hoa–thường, đây là hai field lines `Host`; H1 server phải từ chối thay vì chọn một giá trị.

### Bài D — Absolute-form mâu thuẫn Host

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: attacker.example

~~~

**Hỏi:** Forward proxy dùng authority nào?

**Lời giải:** Với absolute-form request-target, proxy phải dùng authority của **URI tuyệt đối** để xác định đích và tạo lại `Host` khi forward; không tin `attacker.example` mâu thuẫn.

### Bài E — CONNECT có phải GET?

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

**Hỏi:** Đây có phải GET `https://api.example/`?

**Lời giải:** Không. Đây là yêu cầu tạo **tunnel** đến authority `api.example:443`. Request HTTPS thực có thể được gửi bên trong tunnel sau khi kết nối thành công.

### Bài F — IPv6 trong Host

~~~http
Host: [2001:db8::1]:8443
~~~

**Hỏi:** Parser có thể lấy phần host bằng cách tách chuỗi ở dấu hai chấm đầu tiên không?

**Lời giải:** Không. IPv6 literal có nhiều dấu `:` và được bao trong `[ ]`. Dùng parser URI/authority hiểu IPv6 và port.

### Bài G — H2 pseudo-header

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42
~~~

**Hỏi:** Trường nào nêu authority và trường nào nêu path?

**Lời giải:** `:authority` chứa authority `api.example`; `:path` chứa `/orders/42`. `:scheme` chứa `https`. Đừng tự tạo start-line HTTP/1.1 trong field block H2.

### Bài H — H2 có Host khác :authority

Một gateway đọc được `:authority: api.example` nhưng một field `host` lại mang `admin.example`.

**Hỏi:** Có nên route theo `:authority` và cấp quyền theo `host`?

**Lời giải:** Không. Hai nguồn authority mâu thuẫn là trường hợp cần validation/rejection theo quy tắc phiên bản, không được để routing và security diễn giải hai đích khác nhau.

### Bài I — H3 có phải H2 qua TCP?

**Lời giải:** Không. H3 dùng QUIC, còn H2 thường dùng TCP/TLS khi HTTPS. Hai phiên bản có pseudo-header semantics tương tự nhưng transport và framing khác.

### Bài J — Reverse proxy đổi upstream Host

Client gọi `https://api.example/v1/orders/42`, backend thấy `Host: orders.internal`.

**Hỏi:** Có phải client đã gửi request sai host?

**Lời giải:** Không nhất thiết. Proxy có thể chuyển public target thành upstream request dùng internal authority theo hợp đồng. Cần kiểm tra policy route và cách giữ public origin cho links/cookies.

### Bài K — Keep public Host

Gateway giữ `Host: api.example` khi gọi backend `orders.internal:8080`.

**Hỏi:** Cách này luôn sai hay luôn đúng?

**Lời giải:** Không. Có thể hợp lệ nếu backend được thiết kế phục vụ virtual host public ấy; cũng có thể gây lỗi routing/certificate nếu không phù hợp. Phải định nghĩa authority/upstream identity riêng cho từng hop.

### Bài L — :authority không phải DNS address

H2 request nêu `:authority: api.example`, socket client kết nối tới một IP CDN.

**Lời giải:** Đây là tình huống bình thường. `:authority` chỉ target authority của HTTP request, không phải yêu cầu socket peer phải có string giống hệt nó.

### Bài M — SNI và :authority

Client dùng TLS SNI `api.example`, H2 request đòi `:authority: other.example`.

**Lời giải:** Không tự kết luận hợp lệ. Server phải kiểm tra chứng thư, quyền phục vụ origin/coalescing và routing; `421` có thể được dùng nếu request bị gửi sai connection.

### Bài N — X-Forwarded-Host giả mạo

~~~http
Host: api.example
X-Forwarded-Host: attacker.example
~~~

**Hỏi:** Backend được tạo reset-password URL từ `X-Forwarded-Host` đó không?

**Lời giải:** Không nếu giá trị có thể đến từ client không tin cậy. Chỉ tin metadata do trusted edge chuẩn hóa hoặc dùng cấu hình public URL đã allowlist.

### Bài O — Route host và path

Gateway có `api.example /v1/orders` và `admin.example /dashboard`.

**Hỏi:** Request `Host: api.example` với path `/dashboard` có được vào admin backend không?

**Lời giải:** Không theo bảng route minh họa. Host và path phải được so cùng nhau; nếu không match, trả lỗi/fallback an toàn, không dùng path một mình để chọn backend đặc quyền.

### Bài P — Absolute Location nội bộ

Backend trả:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

**Hỏi:** Client ngoài Internet có thể gặp vấn đề gì?

**Lời giải:** Host nội bộ có thể không truy cập được và bị lộ. Public API nên tạo URI tương ứng như `https://api.example/v1/orders/42`. `201` không phải redirect tự động.

### Bài Q — Host khác Origin

~~~http
Host: api.example
Origin: https://app.example
~~~

**Hỏi:** Gateway nên route request tới host nào?

**Lời giải:** Target authority của request là `api.example`; `Origin` dùng trong ngữ cảnh browser/CORS, không phải hostname đích để route.

### Bài R — Cache key chỉ gồm path

Hai tenant có URL `https://a.example/profile` và `https://b.example/profile`; cache key chỉ là `/profile`.

**Lời giải:** Nguy cơ trả nhầm response giữa các authority/tenant. Cache phải xét target URI và chính sách auth/Vary phù hợp; không dựa vào path duy nhất.

### Bài S — Host trong Connection

~~~http
Host: api.example
Connection: Host
~~~

**Hỏi:** Có nên dùng cách này để làm origin bỏ qua Host?

**Lời giải:** Không. Sender không được biến field cần thiết cho thông điệp thành connection option tùy ý. Gateway nên kiểm tra và từ chối input mâu thuẫn/đáng ngờ theo chính sách.

### Bài T — Content-Length và Transfer-Encoding

~~~http
Transfer-Encoding: chunked
Content-Length: 100
~~~

**Hỏi:** Việc `Host` hợp lệ có khiến request framing hợp lệ không?

**Lời giải:** Không. Sender không được phát sinh cả hai framing indicators như vậy; gateway cần xử lý/reject theo RFC, tránh request smuggling.

### Bài U — Proxy và 407

Client gửi `CONNECT api.example:443` tới forward proxy nhưng nhận `407 Proxy Authentication Required`.

**Hỏi:** API origin đã từ chối user bằng `Authorization` chưa?

**Lời giải:** Chưa thể kết luận. `407` liên quan authentication với proxy, trước khi tunnel được mở thành công; origin có thể chưa nhận HTTP request nào.

### Bài V — Redirect vòng HTTPS

Browser gọi `https://api.example/login` nhưng backend sau TLS termination liên tục trả `301 Location: https://api.example/login`.

**Lời giải:** Backend có thể không biết scheme công khai, hoặc có hai tầng cùng redirect. Xác minh trusted forwarded scheme, public base URL và hop tạo `301`.

### Bài W — Cookie Domain là hostname nội bộ

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Secure
~~~

**Hỏi:** Browser đang dùng `api.example` có chắc lưu cookie này không?

**Lời giải:** Không. Domain nội bộ không phù hợp public host nên cookie có thể bị từ chối. Thiết kế `Domain`/`Path` theo origin browser nhìn thấy.

### Bài X — Mối quan hệ giữa Host và TLS upstream

Gateway gọi `https://orders.internal` nhưng giữ `Host: api.example` cho backend.

**Hỏi:** Chứng thư upstream có bắt buộc mang tên `api.example` không?

**Lời giải:** Không mặc định. TLS B xác thực danh tính upstream mà gateway cấu hình, có thể là `orders.internal`. HTTP Host phục vụ target/virtual-host semantics theo hợp đồng khác; phải bảo đảm cả hai được phép và nhất quán với security policy, không tắt hostname verification.

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Bản đồ thông tin đích

~~~text
CLIENT URL:
  https://api.example/v1/orders/42
       ├─ scheme: https
       ├─ authority: api.example
       └─ path: /v1/orders/42

HOP A (HTTP/2):
  TLS SNI: api.example
  HTTP :authority: api.example
  TCP peer: CDN / edge

HOP B (HTTP/1.1):
  Upstream target: https://orders.internal:8443/orders/42
  TLS peer identity: orders.internal
  HTTP Host: orders.internal:8443
  Forwarded: proto=https;host=api.example  (chỉ tin nếu do proxy tạo)

RESPONSE VỀ CLIENT:
  Location và Cookie: dùng public URI contract
  Cache: phân biệt target authority, representation và principal
~~~

### 20.2. Checklist nhớ lâu

1. **Không nhầm target URI với IP, socket peer hay upstream host.**
2. **HTTP/1.1 `Host`:** phải có đúng một field line hợp lệ; thiếu/trùng/sai gây lỗi.
3. **Absolute-form qua forward proxy:** authority của URI tuyệt đối quyết định target; không để `Host` mâu thuẫn dẫn đường.
4. **HTTP/2/3 `:authority`:** đọc cùng `:scheme` và `:path`; kiểm tra tính nhất quán, không tự phát minh pseudo-header.
5. **Host và SNI khác tầng:** kiểm tra TLS identity/origin routing theo từng hop.
6. **Reverse proxy có thể đổi Host:** phải có hợp đồng public origin, upstream routing và trust rõ.
7. **Forwarded không phải chứng cứ:** chỉ tin metadata từ proxy đã xác thực và đã loại field giả mạo.
8. **Location, Cookie và cache** phải phù hợp public URI, không để leak internal host hoặc trộn tenant.
9. **Framing và authority đều quan trọng:** không dùng một Host hợp lệ để bỏ qua Transfer-Encoding/Content-Length xung đột.
10. **Debug từng hop:** tìm nơi authority, scheme, path hoặc identity thay đổi trước khi sửa backend.

**Kết luận:** `Host` và `:authority` mô tả **authority của request**, chứ không đơn giản là tên máy đang giữ socket. Trong một kiến trúc có proxy, bạn phải theo dõi **target công khai**, **authority của từng hop**, **TLS/DNS endpoint**, và **metadata do proxy khai báo** như các thông tin khác nhau. Chỉ khi các giá trị ấy nhất quán với định tuyến và ranh giới tin cậy, hành trình HTTP request–response mới đúng cả về ngữ nghĩa lẫn bảo mật.

### 20.3. Tài liệu quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): target URI, authority, origin, Host, `:authority`, routing, forwarding, status và representations.
- [RFC 9110 — mục 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, Host và xử lý qua intermediary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): bốn dạng request-target, Host, absolute-form forward proxy, framing và persistent connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): request pseudo-headers, `:authority`, origin coalescing, `421` và giới hạn các field connection-specific.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP request fields qua QUIC, pseudo-header và gateway interoperability.
- [RFC 3986 — Uniform Resource Identifier Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): scheme, authority, host, port, path, query, IPv6 literal và tham chiếu URI tương đối.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp `Forwarded`, `for`, `host`, `proto` và thông tin proxy.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache key, `Vary`, `Cache-Control`, `Age` và caching có authentication.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, identity và security properties.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066.html): Server Name Indication (SNI).
- [RFC 7301 — TLS ALPN](https://www.rfc-editor.org/rfc/rfc7301.html): application protocol negotiation.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html) và [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html): QUIC/TLS cho HTTP/3.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie scope theo Domain/Path/Secure và user-agent rules.
