# HTTP và HTTPS: cách chọn giao thức và cổng truy cập

Khi nhìn thấy **http://example.com** hoặc **https://example.com**, bạn đang nhìn thấy hai URL có **scheme khác nhau**. Chỉ một chữ **s** đã thay đổi cách client thiết lập kết nối, cơ chế bảo vệ dữ liệu và cổng mặc định. Đối với ứng dụng web và API, chọn sai scheme hoặc port có thể dẫn đến lỗi kết nối, lỗi TLS, gọi nhầm dịch vụ hoặc làm lộ dữ liệu truyền qua mạng.

Bài học này thuộc chương **Địa chỉ và URL** của module HTTP request-response fundamentals. Mục tiêu không chỉ là nhớ **HTTP thường dùng cổng 80, HTTPS thường dùng cổng 443**, mà còn hiểu toàn bộ đường đi từ URL đến kết nối và request: client xác định đích thế nào, TLS có vai trò gì, HTTP/1.1–HTTP/3 dùng kết nối ra sao, và cách chẩn đoán lỗi bằng thông tin cụ thể.

Sau bài học, bạn có thể:

- Phân biệt **HTTP** với **HTTPS** ở mức URL, kết nối, bảo mật và ý nghĩa giao thức.
- Xác định **effective port** khi URL có hoặc không chỉ rõ cổng.
- Mô tả các bước DNS, kết nối, TLS, chọn phiên bản HTTP, gửi request và nhận response.
- Giải thích quan hệ giữa **scheme, host, port** với **origin**, redirect, cookie và mixed content.
- Phân biệt lỗi mạng/TLS với lỗi HTTP status code.
- Dùng **curl** và **Java HttpClient** để kiểm tra URL, scheme, port và hành vi kết nối.

## 1. Điểm xuất phát: scheme trong URL

Hai URL sau có cùng tên miền và đường dẫn:

~~~text
http://api.example.com/v1/orders/42
https://api.example.com/v1/orders/42
~~~

Tuy nhiên, chúng **không phải cùng URL hoặc cùng origin**, vì scheme khác nhau.

Trong cấu trúc URL HTTP(S):

~~~text
scheme://host[:port]/path?query#fragment
  |       |      |    |
  |       |      |    +-- Đích yêu cầu trên HTTP server
  |       |      +------- Cổng chỉ định tường minh (nếu có)
  |       +-------------- Host cần liên hệ
  +---------------------- Cơ chế truy cập: http hoặc https
~~~

**Scheme** nằm trước dấu hai chấm, cho biết ứng dụng cần dùng cơ chế truy cập nào. Với URL thông dụng:

| URL scheme | Nghĩa thông thường | Port mặc định | Bảo vệ đường truyền |
|---|---|---|---|
| **http** | Gửi thông điệp HTTP qua kết nối phù hợp, thông thường là TCP | **80** | Không được HTTP tự mã hóa, xác thực hoặc bảo vệ toàn vẹn |
| **https** | Truy cập HTTP qua cơ chế kết nối bảo mật bằng TLS | **443** | TLS bảo vệ dữ liệu và xác thực server khi được cấu hình, xác minh đúng |

Với HTTP/3, HTTPS có thể vận chuyển qua **QUIC sử dụng UDP**, thay vì mô hình HTTP/1.1 hoặc HTTP/2 qua TCP. Điều này không làm URL đổi từ **https:** sang một scheme khác.

**Phân biệt:** HTTP là bộ quy tắc về request, response, method, status, header và body; HTTPS là cách dùng HTTP cùng tầng truyền tải bảo mật. “HTTPS” không có một bộ method hay status code hoàn toàn khác HTTP.

### Khi nào client chọn HTTP, khi nào chọn HTTPS?

Client căn cứ trước hết vào **scheme trong URL được cung cấp**:

- **http://**: client chọn cơ chế HTTP không bắt buộc TLS.
- **https://**: client phải dùng cơ chế bảo mật phù hợp với HTTPS; nếu thiết lập bảo mật thất bại thì không được âm thầm xem kết nối thường là “HTTPS thành công”.
- Nếu URL được thay đổi qua **redirect**, người dùng nhập lại, chính sách bảo mật trình duyệt như **HSTS**, hoặc logic cấu hình của client, client có thể chuyển sang URL có scheme khác.

Với website và API trên Internet, lựa chọn mặc định hợp lý là **HTTPS**. HTTP vẫn có thể xuất hiện trong môi trường thử nghiệm cục bộ, các hệ thống cũ hoặc những mô hình được kiểm soát, nhưng phải hiểu rõ giới hạn bảo mật.

> Không suy scheme từ đuôi tên miền, đường dẫn hay response body. **example.com/api** tự nó chưa chỉ rõ HTTP hay HTTPS; ứng dụng cần một URL đầy đủ hoặc có base URL/scheme do môi trường quy định.

## 2. Port là gì, và vì sao 80/443 chỉ là mặc định?

**Port** là số nhận diện một điểm truy cập của dịch vụ trên host. Một máy có thể chạy nhiều dịch vụ cùng lúc nếu chúng lắng nghe ở các tổ hợp địa chỉ, giao thức truyền tải và cổng phù hợp.

Ví dụ:

~~~text
http://localhost:8080/health
https://api.example.com:8443/v1/books
https://api.example.com/v1/books
~~~

- URL đầu chọn **HTTP**, host **localhost**, port **8080**.
- URL thứ hai chọn **HTTPS**, host **api.example.com**, port **8443**.
- URL thứ ba không chỉ rõ port, nên dùng **443** theo scheme HTTPS.

Port mạng được biểu diễn bởi số trong khoảng **0–65535**; một số cổng có ý nghĩa đặc biệt hoặc bị giới hạn bởi hệ điều hành. Với HTTP client thực tế, đừng nhầm “có thể viết một số port trong URL” với “chắc chắn có server đang nghe ở port đó”.

### Effective port: cổng thực sự được chọn từ URL

Nếu URL có port, dùng **port tường minh**. Nếu không, dùng **port mặc định của scheme**.

| URL | Scheme | Port tường minh | Effective port |
|---|---|---|---|
| http://example.com/ | http | Không | **80** |
| http://example.com:80/ | http | 80 | **80** |
| http://example.com:8080/ | http | 8080 | **8080** |
| https://example.com/ | https | Không | **443** |
| https://example.com:443/ | https | 443 | **443** |
| https://example.com:8443/ | https | 8443 | **8443** |
| http://example.com:443/ | http | 443 | **443**, nhưng scheme vẫn là HTTP |
| https://example.com:80/ | https | 80 | **80**, nhưng scheme vẫn là HTTPS |

Hai hàng cuối rất quan trọng: **số cổng không tự quyết định có TLS hay không**. Một client dùng URL **http://example.com:443/** vẫn đang muốn truy cập theo scheme HTTP; nếu dịch vụ ở cổng 443 chỉ chấp nhận TLS, kết nối hoặc trao đổi thông điệp có thể thất bại. Tương tự, URL **https://example.com:80/** cố dùng HTTPS ở cổng 80, dù cổng đó thường phục vụ HTTP thường.

Quy tắc dễ nhớ:

~~~text
URL có :port?  Có  -> dùng số port đó
                 Không -> http dùng 80, https dùng 443

Scheme chọn cơ chế giao tiếp; port chọn điểm truy cập.
~~~

### Cổng ngoài và cổng trong có thể khác nhau

Ví dụ về triển khai:

~~~text
Client -- HTTPS :443 --> Reverse proxy -- HTTP :8080 --> Backend
~~~

Client truy cập **https://api.example.com** trên cổng công khai **443**, còn backend chỉ nghe ở **8080** trên mạng nội bộ. Proxy có thể kết thúc TLS rồi chuyển tiếp HTTP hoặc tiếp tục dùng TLS đến backend tùy cấu hình.

Vì vậy, không nên suy cổng mà client phải gọi từ cổng ứng dụng dùng ở bên trong container, JVM hoặc cluster. Với client bên ngoài, cần dùng **địa chỉ công khai được cấp phát** bởi reverse proxy, load balancer hay API gateway.

## 3. Một URL HTTPS trở thành HTTP request qua các bước nào?

Giả sử ứng dụng gọi:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi
~~~

Luồng xử lý điển hình:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS
    participant S as API server
    C->>C: Parse https, host, port 8443, path, query
    C->>D: Tra cứu địa chỉ api.example.com khi cần
    D-->>C: Địa chỉ IP khả dụng
    C->>S: Mở kết nối tới cổng 8443
    C->>S: Thiết lập TLS, xác thực server
    C->>S: Gửi HTTP request trong kết nối bảo mật
    S-->>C: Trả status, headers, body HTTP
~~~

Sơ đồ mô tả luồng trực tiếp phổ biến của HTTP/1.1 hoặc HTTP/2 qua TLS. Với HTTP/3, phần kết nối và bảo mật được tích hợp trong QUIC; trong các hệ thống có proxy, resolver hoặc kết nối đã được tái sử dụng, một số bước có thể khác.

### Bước 1 — Phân tích URL

Từ URL ví dụ, client xác định:

| Thành phần | Giá trị |
|---|---|
| Scheme | https |
| Host | api.example.com |
| Port | 8443 |
| Path | /v1/books/42 |
| Query | lang=vi |
| Fragment | Không có |

**Path và query** sẽ tạo phần mục tiêu của HTTP request. Host/authority xác định tên dịch vụ. Scheme và port giúp chọn cách liên hệ.

### Bước 2 — Xác định điểm kết nối

Thông thường, tên miền được phân giải để tìm địa chỉ IP phù hợp. Client sau đó mở kết nối đến cổng đích, trừ những trường hợp như dùng proxy hoặc tái sử dụng kết nối hiện có.

**DNS không tự nói URL là HTTP hay HTTPS**, và bản ghi địa chỉ IP thường không thay thế scheme/port trong URL. Một tên miền có thể dùng chung nhiều địa chỉ IP hoặc IP có thể phục vụ nhiều tên miền.

### Bước 3 — Thiết lập bảo mật khi dùng HTTPS

Ở HTTP/1.1 và HTTP/2 qua TLS, client thực hiện **TLS handshake** trước khi trao đổi HTTP ứng dụng. Handshake giúp:

1. Thỏa thuận các tham số bảo mật và khóa mã hóa.
2. Chứng thực danh tính endpoint theo chuỗi tin cậy của chứng chỉ và tên host được yêu cầu.
3. Thiết lập kênh có tính bí mật và toàn vẹn chống sửa đổi trên đường truyền.

Khi hỗ trợ, **SNI** cho phép client gửi tên server mong muốn trong quá trình bắt tay TLS để máy chủ lựa chọn cấu hình/chứng chỉ phù hợp. **ALPN** có thể dùng để thỏa thuận giao thức ứng dụng như **http/1.1** hoặc **h2**. Những cơ chế này không thay thế việc kiểm tra chứng chỉ và tên host.

Nếu client không tin cậy chứng chỉ, tên host không khớp chứng chỉ, TLS handshake bị từ chối hoặc giao thức bảo mật không tương thích, lời gọi thường **thất bại trước khi có HTTP response hợp lệ**. Đừng biến lỗi TLS thành “200” hoặc “404”: đó là các status HTTP chỉ tồn tại sau khi xử lý một HTTP request phù hợp.

### Bước 4 — Gửi HTTP request

Một biểu diễn HTTP/1.1 có thể như sau:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Server xử lý method, request target và headers, rồi có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"id":42,"title":"HTTP"}
~~~

Đây là ví dụ minh họa; nội dung và header thực tế phụ thuộc ứng dụng. **URL không quyết định một mình status code, content type hay response body**.

## 4. HTTP và HTTPS bảo vệ những gì?

HTTP thường không cung cấp mã hóa và xác thực máy chủ ở tầng kết nối. Một bên có khả năng quan sát hoặc can thiệp vào đường truyền có thể đọc hoặc sửa nội dung HTTP không được bảo vệ bởi tầng khác.

HTTPS dùng TLS để bảo vệ trao đổi HTTP giữa những điểm kết thúc của kết nối bảo mật. Khi cấu hình đúng, TLS cung cấp:

- **Tính bí mật:** kẻ nghe lén trên đường truyền không đọc được plaintext HTTP application data.
- **Tính toàn vẹn:** dữ liệu truyền không thể bị sửa đổi mà không bị phát hiện theo cơ chế bảo vệ của TLS.
- **Xác thực server:** client có thể kiểm tra chứng chỉ và mối liên hệ của chứng chỉ với tên host được yêu cầu.

Tuy nhiên, HTTPS **không tự bảo đảm** server có dữ liệu đúng, API không có lỗi, tài khoản đã được ủy quyền, hoặc backend phía sau proxy luôn được mã hóa. TLS thường bảo vệ **từng chặng kết nối**; tại điểm kết thúc TLS, server hoặc proxy cần có quyền truy cập nội dung để xử lý.

Một số thông tin như địa chỉ IP đích và đặc điểm kết nối có thể vẫn lộ ra ở các tầng bên dưới. Không nên nói “HTTPS che giấu toàn bộ mọi metadata” hay “HTTPS làm client ẩn danh”.

### Vì sao không nên gửi thông tin đăng nhập qua HTTP thường?

Ví dụ:

~~~http
POST /login HTTP/1.1
Host: example.com
Content-Type: application/json

{"username":"alice","password":"secret"}
~~~

Nếu truyền trực tiếp bằng HTTP thường trên mạng không đáng tin, body và nhiều thông tin header có thể bị quan sát hoặc sửa đổi. HTTPS cần được dùng cùng kiểm tra chứng chỉ, quản lý session/cookie và cơ chế xác thực/ủy quyền đúng.

**Không tắt xác minh TLS để “sửa” lỗi chứng chỉ trong môi trường thực tế.** Cách đó làm mất ý nghĩa quan trọng của xác thực server và mở cửa cho tấn công xen giữa.

## 5. HTTPS không đồng nghĩa với một phiên bản HTTP duy nhất

Scheme URL và phiên bản HTTP là **hai quyết định liên quan nhưng khác nhau**.

| Phiên bản | Cách truyền phổ biến | Có thể dùng HTTPS? | Ghi chú |
|---|---|---|---|
| **HTTP/1.1** | TCP; TLS nếu HTTPS | Có | Request line, header dạng văn bản trong biểu diễn thường thấy |
| **HTTP/2** | TCP; thường qua TLS với web | Có | Frames nhị phân, multiplexing, pseudo-headers |
| **HTTP/3** | QUIC trên UDP, với TLS 1.3 tích hợp | Có | Không dùng kết nối TCP cho HTTP/3 |

Đối với HTTPS dùng HTTP/1.1/2, **ALPN** trong TLS có thể giúp chọn phiên bản được cả hai bên hỗ trợ. HTTP/3 có cơ chế phát hiện, thông báo và thương lượng riêng trên QUIC; một server có thể quảng bá hỗ trợ HTTP/3, ví dụ qua **Alt-Svc** hoặc DNS HTTPS records trong các triển khai phù hợp.

Cùng URL:

~~~text
https://api.example.com/v1/books
~~~

có thể được truy cập bằng HTTP/1.1, HTTP/2 hoặc HTTP/3 tùy client, server, mạng và cơ chế thương lượng. URL vẫn dùng **https://**.

### Cổng 443 với TCP và UDP

HTTPS thường dùng **443** làm effective port, nhưng phương thức vận chuyển có thể khác:

~~~text
HTTPS + HTTP/1.1 hoặc HTTP/2 -> thường TCP 443 + TLS
HTTPS + HTTP/3              -> QUIC trên UDP 443 + TLS 1.3 tích hợp
~~~

Một tường lửa có thể cho phép TCP 443 nhưng chặn UDP 443. Trong trường hợp này, HTTP/3 có thể không hoạt động dù HTTP/2 hoặc HTTP/1.1 qua HTTPS vẫn dùng được, tùy khả năng fallback của client. Việc có cùng số cổng **không có nghĩa** dùng cùng giao thức truyền tải.

Trường hợp HTTP/2 không mã hóa qua TCP (thường gọi **h2c**) có tồn tại trong những bối cảnh cụ thể, nhưng không nên suy ra rằng mọi URL **http://** sẽ tự động dùng HTTP/2. Với trình duyệt và dịch vụ công khai, HTTPS thường là lựa chọn chuẩn.

## 6. Scheme + host + port quyết định origin

Trong mô hình bảo mật web, **origin** được xác định bởi bộ ba:

~~~text
(scheme, host, effective port)
~~~

Ví dụ:

| URL | Origin xét theo bộ ba | So với https://example.com |
|---|---|---|
| https://example.com/a | (https, example.com, 443) | **Cùng origin** |
| https://example.com:443/b | (https, example.com, 443) | **Cùng origin** |
| https://example.com:8443/a | (https, example.com, 8443) | **Khác origin** |
| http://example.com/a | (http, example.com, 80) | **Khác origin** |
| https://api.example.com/a | (https, api.example.com, 443) | **Khác origin** |

Hai path khác nhau **không làm origin khác nhau**; chỉ riêng việc đổi scheme, host hoặc effective port đã có thể tạo origin mới.

Origin quan trọng khi xét các cơ chế trình duyệt như **same-origin policy** và **CORS**. Nhưng **cookie không sử dụng đúng nguyên tắc phân vùng bằng origin cho mọi thuộc tính**: quy tắc domain, path và thuộc tính **Secure**, **SameSite**, **HttpOnly** có vai trò riêng. Vì vậy, không nên suy diễn “khác port thì cookie chắc chắn bị tách” theo cách CORS tách origin.

### Cookie Secure và mixed content

- Cookie có thuộc tính **Secure** được thiết kế để gửi qua kết nối an toàn, chủ yếu HTTPS; các tình huống đặc biệt liên quan localhost còn tùy user agent.
- Trang HTTPS tải tài nguyên con qua HTTP thường là tình huống **mixed content**. Trình duyệt có thể chặn hoặc tự nâng cấp một số loại nội dung theo chính sách bảo mật hiện hành.
- Đổi một API từ HTTP sang HTTPS có thể làm thay đổi origin và ảnh hưởng CORS, redirect, cookie, cấu hình frontend hoặc callback URL.

**Ví dụ:** Frontend chạy ở **https://app.example.com** gọi **https://api.example.com** vẫn là lời gọi **cross-origin** vì host khác, dù cả hai đều dùng HTTPS cổng 443.

## 7. HTTP chuyển sang HTTPS: redirect, HSTS và các giới hạn

Nhiều website muốn client sử dụng HTTPS ngay cả khi người dùng gõ địa chỉ HTTP.

### Chuyển hướng bằng HTTP response

Server ở cổng HTTP có thể phản hồi:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/docs
Content-Length: 0
~~~

Client hỗ trợ redirect có thể đọc **Location** và thực hiện request mới tới URL HTTPS. **307 Temporary Redirect** và **308 Permanent Redirect** giữ nguyên method khi redirect; với **301/302**, lịch sử và ngữ nghĩa xử lý một số method khác biệt, nên cần chú ý hợp đồng API.

Redirect là một **HTTP response**, tức client đã phải giao tiếp với endpoint HTTP ban đầu để nhận được chỉ thị chuyển hướng. Nếu kẻ tấn công có thể can thiệp vào lượt truy cập HTTP đầu tiên, chỉ redirect thôi không bảo đảm chống mọi kiểu tấn công hạ cấp.

### HSTS: chính sách nâng cấp ở phía user agent

Với các user agent hỗ trợ, **HTTP Strict Transport Security (HSTS)** cho phép một site khai báo yêu cầu dùng HTTPS trong một thời hạn.

Ví dụ header khi trả qua HTTPS hợp lệ:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

- **max-age** quy định thời gian hiệu lực chính sách theo giây.
- **includeSubDomains** mở rộng quy tắc đến các subdomain phù hợp.
- Với tên miền có trạng thái HSTS đã biết hoặc được preload, trình duyệt có thể tự nâng cấp yêu cầu trước khi truy cập qua HTTP.

**Không phải mọi HTTP client tự động có hành vi HSTS giống trình duyệt.** Khi dùng thư viện Java, curl, script hoặc service-to-service, cần kiểm tra cơ chế chính sách cụ thể. Header HSTS nhận từ HTTP thường không đáng tin để thiết lập chính sách HSTS.

### Tránh chuyển ngược sang HTTP

Một API trả redirect từ HTTPS về HTTP có thể làm mất bảo vệ dữ liệu ở request tiếp theo. Với request mang token, cookie hoặc dữ liệu nhạy cảm, ứng dụng cần chính sách redirect rõ ràng; không tự động xem mọi Location là an toàn.

## 8. Host header và request target không giống URL đầy đủ

Với URL:

~~~text
https://api.example.com:8443/orders/42?view=full#history
~~~

Trong trường hợp phổ biến khi client HTTP/1.1 kết nối trực tiếp origin server, nội dung yêu cầu có thể là:

~~~http
GET /orders/42?view=full HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Có ba điểm cần phân biệt:

1. **Scheme** chọn cơ chế kết nối; trong origin-form request target, không viết **https://** vào đầu request line.
2. **Host** header chứa authority phù hợp, trong ví dụ có port **8443**.
3. **Fragment** **#history** không được đưa vào HTTP request target.

Một số trường hợp như request qua forward proxy dùng **absolute-form** trong HTTP/1.1, có thể thấy URL tuyệt đối trong request target. Vì vậy, nhận định “HTTP/1.1 request line không bao giờ chứa scheme” là sai.

Với HTTP/2, biểu diễn tương đương thường dùng pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /orders/42?view=full
accept: application/json
~~~

HTTP/3 dùng pseudo-header với ngữ nghĩa tương tự. **:scheme** là một trường mô tả target URI, không có nghĩa HTTP/2/3 nhất thiết tạo request qua URL đã được viết dưới dạng văn bản thô.

## 9. Cách kiểm tra HTTP/HTTPS và cổng bằng curl

Các lệnh sau minh họa thao tác; kết quả thực tế phụ thuộc DNS, server, proxy và môi trường:

~~~bash
curl -v http://example.com/
curl -v https://example.com/
curl -v https://example.com:8443/health
~~~

Tham số **-v** hiển thị thông tin chẩn đoán về kết nối, yêu cầu, phản hồi, và khi áp dụng có thể gồm thông tin TLS. Không nên sao chép output có cookie, token hay dữ liệu nhạy cảm vào nơi công khai.

Để xem header response mà không tải body cho một yêu cầu HEAD:

~~~bash
curl -I https://example.com/
~~~

Lưu ý, **-I** gửi HEAD, không giống hoàn toàn GET trong mọi ứng dụng. Nếu cần xem header của GET, có thể dùng chế độ hiển thị header cùng request GET tương ứng.

Để quan sát redirect:

~~~bash
curl -I http://example.com/
curl -L -v http://example.com/
~~~

**-L** cho phép curl theo redirect theo chính sách riêng của công cụ. Một server có thể trả **301**, **302**, **307**, **308** hoặc không redirect; không thể đoán chỉ từ URL. Khi kiểm tra API chứa bí mật, nên thận trọng với URL đích và chính sách gửi lại thông tin xác thực.

### Đọc triệu chứng thay vì đoán port

Giả sử:

~~~text
http://localhost:8080/health   -> 200 OK
https://localhost:8080/health  -> TLS handshake thất bại
~~~

Khả năng cao server trên cổng **8080** chỉ lắng nghe HTTP thường, không nói HTTPS. Thay đổi scheme khiến client gửi handshake TLS vào một dịch vụ không hỗ trợ TLS. Cách khắc phục đúng là dùng URL HTTP trong môi trường được cho phép hoặc cấu hình TLS ở cổng phù hợp, không tắt xác minh chứng chỉ để ép kết nối.

## 10. Phân tích và gọi URL trong Java

Java có **java.net.URI** để tách thành phần URL và **java.net.http.HttpClient** để gửi request. Hai API này không mặc định coi mọi URL là khả dụng; vẫn cần kiểm tra scheme, host, port và xử lý lỗi.

### 10.1. Đọc scheme, host và effective port mà không kết nối mạng

~~~java
import java.net.URI;
import java.util.Locale;

public class EffectivePortDemo {
    static int effectivePort(URI uri) {
        String scheme = uri.getScheme();
        if (scheme == null || uri.getHost() == null) {
            throw new IllegalArgumentException("Can phai la URL HTTP(S) co host");
        }

        String normalized = scheme.toLowerCase(Locale.ROOT);
        if (!normalized.equals("http") && !normalized.equals("https")) {
            throw new IllegalArgumentException("Chi ho tro HTTP va HTTPS");
        }

        int explicitPort = uri.getPort();
        if (explicitPort != -1) {
            return explicitPort;
        }
        return normalized.equals("https") ? 443 : 80;
    }

    public static void main(String[] args) {
        URI a = URI.create("https://api.example.com/v1/books");
        URI b = URI.create("http://localhost:8080/health");
        URI c = URI.create("https://api.example.com:8443/v1/books");

        System.out.println(effectivePort(a)); // 443
        System.out.println(effectivePort(b)); // 8080
        System.out.println(effectivePort(c)); // 8443
    }
}
~~~

Đặc điểm quan trọng: **URI.getPort()** trả **-1** khi port không xuất hiện tường minh. Giá trị này **không có nghĩa** client kết nối vào cổng -1; chương trình phải xét scheme để xác định effective port, hoặc giao việc đó cho HTTP client.

Đối với URL đến từ người dùng, cần xác thực thêm quy tắc cho phép truy cập host, port, IP đích và redirect theo yêu cầu của ứng dụng. Ví dụ trên chỉ minh họa cách lấy **effective port** từ một URI HTTP(S) cơ bản, không phải bộ kiểm tra URL cho mọi tình huống bảo mật.

### 10.2. Tạo HTTP client và gửi HTTPS request

Ví dụ Java 11+:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsRequestDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.com/v1/books/42"))
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        System.out.println(response.version());
        System.out.println(response.body());
    }
}
~~~

Điểm cần hiểu:

- **https://** yêu cầu HTTPS; port mặc định sẽ là **443** vì URL không có **:port**.
- **followRedirects(NEVER)** giúp quan sát response redirect ban đầu và tự quyết định có gọi URL trong **Location** hay không.
- **response.version()** phản ánh phiên bản HTTP được sử dụng trong trao đổi theo API client; không suy ra phiên bản chỉ từ scheme HTTPS.
- **connectTimeout** và **timeout** kiểm soát các giai đoạn chờ khác nhau; DNS/TLS và mạng vẫn có thể phát sinh lỗi trước khi có status code.
- Tên miền **api.example.com** là tên minh họa; ví dụ chỉ chạy thành công khi có endpoint thực sự phù hợp.

Không nên thêm cơ chế “bỏ qua chứng chỉ TLS” để làm một endpoint sai cấu hình trông có vẻ hoạt động.

## 11. Những lỗi thường gặp theo tầng

| Triệu chứng | Tầng cần xem trước | Điều cần kiểm tra |
|---|---|---|
| Không phân giải được tên miền | DNS / tên host | Sai host, cấu hình DNS, môi trường mạng |
| Connection refused hoặc timeout | Kết nối / port | Server có lắng nghe cổng đó không, firewall, định tuyến |
| TLS handshake failed | TLS / scheme / port | Có đang dùng HTTPS vào cổng chỉ hỗ trợ HTTP không; cấu hình TLS |
| Certificate mismatch | TLS / host | Tên host yêu cầu có được chứng chỉ bao phủ không |
| HTTPS hoạt động nhưng HTTP/3 không dùng được | QUIC / UDP | Hỗ trợ phía client-server, quảng bá HTTP/3, UDP bị chặn |
| **301/308** | HTTP response / redirect | Giá trị **Location**, chính sách chuyển HTTP sang HTTPS |
| **404** | HTTP application | Path, query, router, tài nguyên, quyền/logic ứng dụng |
| **401/403** | HTTP application / xác thực | Header Authorization, session, quyền truy cập |
| CORS error trên trình duyệt | Web security / origin | Scheme, host, effective port, CORS response headers |
| Mixed content warning | Web security / scheme | Trang HTTPS đang tham chiếu tài nguyên HTTP |

Phân biệt hai tình huống:

~~~text
1) Không thiết lập được kết nối TLS
   -> Thường không có HTTP status code từ origin.

2) Kết nối HTTPS thành công rồi nhận HTTP/1.1 404
   -> TLS đã hoạt động; lỗi thuộc xử lý request hoặc ứng dụng.
~~~

### Quy trình chẩn đoán gợi ý

1. Ghi lại **URL đầy đủ** đã dùng: scheme, host, port tường minh, path, query. Loại bỏ thông tin bí mật khi chia sẻ.
2. Xác định **effective port** từ scheme và port trong URL.
3. Kiểm tra host/DNS và khả năng kết nối tới endpoint đúng cổng.
4. Nếu là HTTPS, kiểm tra lỗi **TLS handshake** và chứng chỉ trước khi suy luận về ứng dụng HTTP.
5. Nếu đã nhận status HTTP, mới phân tích status, redirect, request method, headers, body và log phía server.
6. Nếu client là trình duyệt, kiểm tra thêm origin, CORS, HSTS, mixed content và cookie; nếu là Java/curl, xem riêng cách công cụ xử lý redirect và TLS.

Đừng quy mọi lỗi URL về **404** hoặc “sai API endpoint”. Chỉ cần sai scheme/port, request có thể chưa từng đến được HTTP handler.

## 12. Bài tập thực hành có đáp án

### Bài 1 — Xác định cổng truy cập

Hãy điền effective port của các URL:

~~~text
A. http://example.com/products
B. https://example.com/products
C. https://example.com:9443/products
D. http://localhost:3000/health
E. http://example.com:443/products
~~~

**Đáp án:** A = **80**; B = **443**; C = **9443**; D = **3000**; E = **443**, nhưng E vẫn sử dụng scheme HTTP. Cổng 443 không tự tạo ra HTTPS.

### Bài 2 — Hai URL nào cùng origin?

~~~text
A. https://api.example.com/orders
B. https://api.example.com:443/users
C. http://api.example.com/orders
D. https://api.example.com:8443/orders
~~~

**Đáp án:** **A và B** cùng origin vì có cùng scheme HTTPS, host và effective port 443. C khác scheme; D khác port.

### Bài 3 — Sửa lỗi khi nâng cấp HTTPS

Một backend lắng nghe HTTP thường tại **localhost:8080**. Developer thử đổi URL từ **http://localhost:8080/health** thành **https://localhost:8080/health** nhưng nhận lỗi TLS.

**Giải thích:** Đổi scheme khiến client mong đợi TLS, trong khi service trên 8080 chưa được cấu hình nói HTTPS. Có thể giữ HTTP cho thử nghiệm cục bộ theo chính sách môi trường, hoặc cấu hình TLS/reverse proxy phù hợp và gọi đúng endpoint HTTPS. Đổi scheme không tự bật TLS.

### Bài 4 — URL và request HTTP/1.1

Với URL **https://api.example.com:8443/orders/42?lang=vi#history**, hãy viết request line và header Host khi GET trực tiếp origin server.

**Đáp án:**

~~~http
GET /orders/42?lang=vi HTTP/1.1
Host: api.example.com:8443
~~~

Fragment **#history** không được gửi trong request target.

### Bài 5 — HTTP/3 dùng cổng và giao thức nào?

Một server hỗ trợ HTTP/2 và HTTP/3 qua HTTPS với effective port 443. Nếu firewall chặn UDP 443 nhưng cho phép TCP 443, có phải HTTPS chắc chắn hoàn toàn không hoạt động?

**Đáp án:** **Không.** HTTP/3 dùng QUIC trên UDP và có thể bị ảnh hưởng, còn HTTP/1.1 hoặc HTTP/2 qua TCP 443 vẫn có thể hoạt động nếu client và server hỗ trợ, cấu hình hợp lệ. Việc fallback phụ thuộc khả năng của client và server.

### Bài 6 — Redirect có bảo đảm kết nối an toàn không?

Một website trả **301 Moved Permanently** ở URL HTTP, với Location trỏ sang HTTPS. Có thể kết luận lượt truy cập HTTP ban đầu đã được mã hóa không?

**Đáp án:** **Không.** Client có thể phải gửi request HTTP ban đầu để nhận response 301. Chuyển hướng là một bước ở tầng HTTP; các cơ chế như HSTS hoặc trình duyệt tự nâng cấp HTTPS có thể giảm rủi ro, nhưng không nên gọi request HTTP ban đầu là kết nối TLS.

### Bài 7 — Lỗi HTTP hay lỗi TLS?

Client nhận **HTTP 403 Forbidden** khi gọi **https://example.com/private**. Một bạn kết luận do “cổng 443 bị chặn nên không bắt tay TLS được”.

**Đáp án:** Nếu **403** thực sự được trả qua kết nối HTTPS đã thiết lập thành công thì TCP/QUIC, TLS và HTTP đã đi đủ xa để có response từ một HTTP component. Cần kiểm tra quyền truy cập, xác thực hoặc chính sách server. Nếu TLS handshake thất bại hoàn toàn thì thường không có HTTP 403 từ origin.

## 13. Ghi nhớ và ứng dụng

Hãy dùng quy tắc sau để đọc mọi URL HTTP(S):

~~~text
scheme  -> chọn HTTP hay HTTPS
host    -> chọn tên máy / authority đích
port    -> nếu không có, HTTP = 80; HTTPS = 443
path    -> tài nguyên / route
query   -> thông tin bổ sung trong request target
fragment -> phần tham chiếu ở client, không gửi trong request target
~~~

Trong hệ thống thực tế, **HTTPS** là lựa chọn tiêu chuẩn để bảo vệ dữ liệu và xác thực server; **HTTP và HTTPS khác origin**, ngay cả khi host/path giống nhau. **Cổng không quyết định scheme**: port 80/443 chỉ là mặc định, còn port tường minh là thông tin phải tôn trọng. Phiên bản HTTP/1.1, HTTP/2 và HTTP/3 được chọn dựa trên khả năng giao tiếp và cơ chế thương lượng, không bằng cách đổi URL thành một scheme “http2” hay “http3”.

Khi debug, trước tiên hãy xác định lỗi xảy ra **trước khi có HTTP response** (DNS, kết nối, TLS) hay **sau khi HTTP handler xử lý** (status, headers, body, cache, redirect, content negotiation). Sự phân biệt này giúp tránh sửa nhầm router hoặc business logic khi nguyên nhân thực chất nằm ở scheme hay port.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cú pháp URI, scheme, authority và port.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP/HTTPS target URI, method, status, representation, redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 và các pseudo-header.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 qua QUIC.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): bảo mật kết nối.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client trong Java.
