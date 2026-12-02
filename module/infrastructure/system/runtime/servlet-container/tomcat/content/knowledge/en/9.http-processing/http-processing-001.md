# Tiếp nhận socket và phân tích dòng yêu cầu

## 1. Từ kết nối TCP đến request HTTP

Trước khi một Servlet có thể xử lý request, Tomcat phải nhận kết nối mạng, đọc dữ liệu từ socket và xác định cấu trúc HTTP. Với HTTP/1.1 Connector dùng NIO, công việc này đi qua nhiều thành phần: socket listen của hệ điều hành, acceptor, NIO Endpoint/Poller, bộ xử lý giao thức Coyote và bộ phân tích HTTP.

Luồng khái quát:

```text
Client
  |
  | 1. TCP handshake
  v
Kernel: SYN backlog / completed accept queue
  |
  | 2. accept()
  v
Tomcat Acceptor
  |
  | 3. kiểm tra giới hạn connection, tạo socket wrapper
  v
NIO Endpoint / Poller
  |
  | 4. theo dõi sự kiện đọc socket
  v
SocketProcessor / worker executor
  |
  | 5. TLS decode nếu dùng HTTPS
  v
Coyote HTTP/1.1 Processor
  |
  | 6. đọc và phân tích request line
  | 7. phân tích header
  v
Coyote Request / Catalina Adapter
  |
  | 8. định tuyến Engine -> Host -> Context -> Wrapper
  v
Servlet
```

Đây là mô hình để hiểu trách nhiệm của từng tầng. Tên lớp nội bộ, cách phân phối tác vụ và chi tiết I/O có thể thay đổi theo phiên bản Tomcat, loại Connector và cấu hình Executor. Điểm quan trọng là socket được nhận trước, dữ liệu HTTP được phân tích sau, rồi request mới được chuyển vào cây container để định tuyến đến ứng dụng.

Một cổng TCP đang mở không chứng minh ứng dụng đã sẵn sàng. Cổng chỉ cho biết tiến trình đang listen; request vẫn có thể thất bại vì TLS handshake, request line không hợp lệ, header quá lớn, Host không phù hợp hoặc Context chưa khởi động.

## 2. TCP handshake và hàng đợi kết nối

Khi client kết nối đến địa chỉ IP và cổng của Tomcat, kernel thực hiện TCP handshake. Trên máy chủ, có thể phân biệt:

- **SYN backlog:** theo dõi các kết nối đang thực hiện handshake và chưa hoàn tất.
- **Completed accept queue:** giữ các kết nối đã hoàn tất handshake nhưng ứng dụng chưa lấy socket bằng `accept()`.

Acceptor của Tomcat lấy socket từ listen socket. Với NIO Endpoint, Tomcat đăng ký socket vào cơ chế theo dõi sự kiện I/O để biết khi nào có dữ liệu cần đọc hoặc ghi. Nhiều socket có thể ở trạng thái nhàn rỗi mà không cần giữ một worker thread riêng cho toàn bộ thời gian chờ.

Một số thuộc tính Connector ảnh hưởng đến giai đoạn này:

| Thuộc tính | Phạm vi | Ý nghĩa |
|---|---|---|
| `port` | Socket listen | Cổng TCP mà Connector nhận kết nối. |
| `address` | Socket listen | Địa chỉ local mà Connector bind; nên giới hạn vào interface cần thiết. |
| `acceptCount` | Kernel listen backlog | Độ dài backlog mà Tomcat yêu cầu khi tạo socket listen; hệ điều hành có thể áp dụng giới hạn thấp hơn. |
| `maxConnections` | Tomcat Endpoint | Số connection đồng thời tối đa mà Endpoint quản lý. |
| `connectionTimeout` | Đọc request ban đầu | Thời gian chờ dữ liệu request theo cơ chế Connector sau khi kết nối được chấp nhận. |

Ví dụ cấu hình HTTP/1.1 NIO:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="4000"
    acceptCount="150" />
```

Các giá trị trên chỉ minh họa. `acceptCount` không phải số request HTTP đang chờ và `maxConnections` không phải số request đang được xử lý đồng thời. Với NIO, socket keep-alive nhàn rỗi vẫn chiếm connection slot và file descriptor, nhưng không nhất thiết chiếm worker thread.

Khi `maxConnections` đạt giới hạn, Tomcat hạn chế accept thêm kết nối. Các kết nối mới có thể chờ ở accept queue; nếu queue đầy, client có thể gặp timeout, reset hoặc lỗi kết nối tùy hệ điều hành và tình trạng mạng. Nếu chỉ thấy client timeout, cần kiểm tra cả kernel backlog, connection count và worker pool thay vì kết luận ngay request parser bị lỗi.

## 3. Vai trò của Acceptor, Poller và worker thread

Với NIO Connector, các thành phần chính có nhiệm vụ khác nhau:

- **Acceptor:** chờ kết nối mới trên server socket và nhận socket đã hoàn tất TCP handshake.
- **Poller:** theo dõi sự kiện I/O trên các socket đã đăng ký, chẳng hạn socket có dữ liệu để đọc hoặc có thể ghi tiếp.
- **SocketProcessor/Executor:** đưa công việc xử lý socket vào cơ chế thực thi, thường sử dụng worker thread.
- **Coyote Processor:** quản lý trạng thái giao thức và phân tích dữ liệu HTTP thành request/response.

Poller giúp Tomcat theo dõi nhiều socket mà không cần một thread cho mỗi kết nối. Worker thread được dùng khi cần thực hiện công việc xử lý request. Nếu worker pool đã bận, tác vụ có thể phải chờ trong cơ chế thực thi hoặc bị từ chối khi các giới hạn đã đầy.

Điều này tạo ra các tình huống khác nhau:

1. Nhiều socket nhàn rỗi: connection count cao nhưng thread bận có thể thấp.
2. Nhiều request ngắn: worker thread được sử dụng luân phiên, throughput có thể cao dù số connection ổn định.
3. Request chờ database: worker thread bị chiếm trong lúc chờ dependency, khiến thread pool bão hòa.
4. Kết nối mới tăng đột biến: accept backlog và `maxConnections` có thể trở thành giới hạn trước khi Servlet chạy.

Không nên suy ra số request đang chạy chỉ từ số socket hoặc số thread tổng. Cần xem đồng thời connection count, current/busy threads, queue size và thời gian xử lý request.

## 4. HTTPS: TLS handshake diễn ra trước khi phân tích HTTP

Với HTTPS, client trước tiên thiết lập TCP rồi thực hiện TLS handshake. Trong handshake, client và server thương lượng phiên bản TLS, cipher suite và xác thực chứng thư; client có thể gửi SNI (*Server Name Indication*) để server chọn cấu hình TLS phù hợp với tên miền.

Sau khi TLS handshake thành công, dữ liệu HTTP được truyền bên trong TLS records. Tomcat giải mã lớp TLS trước khi Coyote HTTP/1.1 parser đọc request line. Vì vậy:

- Lỗi chứng thư, SNI hoặc TLS handshake xảy ra trước khi Tomcat có một request line HTTP hợp lệ để phân tích.
- Request line không chứa thông tin chứng thư; tên miền trong request line không thay thế SNI.
- Nếu TLS được kết thúc ở reverse proxy, Tomcat có thể chỉ nhận HTTP hoặc HTTPS backend tùy kiến trúc. Proxy phải chuyển tiếp đúng Host và thông tin scheme mà ứng dụng cần.

Không dùng công cụ đọc HTTP thuần như `nc` để kiểm tra trực tiếp một HTTPS Connector rồi kết luận parser lỗi. Với HTTPS, dùng `curl -v`, `openssl s_client` hoặc công cụ hiểu TLS để phân biệt lỗi handshake với lỗi HTTP.

## 5. Cấu trúc dòng yêu cầu HTTP/1.1

Trong HTTP/1.1, request line có cấu trúc:

```text
method SP request-target SP HTTP-version CRLF
```

Trong đó:

- `method`: tên phương thức HTTP như `GET`, `POST`, `PUT`, `DELETE`, `HEAD` hoặc `OPTIONS`.
- `SP`: một ký tự dấu cách ASCII.
- `request-target`: mục tiêu request, thường là đường dẫn và query string.
- `HTTP-version`: phiên bản giao thức, thường là `HTTP/1.1`.
- `CRLF`: cặp ký tự carriage return và line feed (`\r\n`) kết thúc dòng.

Ví dụ:

```http
GET /products?id=42 HTTP/1.1

```

Request line được theo sau bởi các header, một dòng trống CRLF, rồi đến message body nếu request có body:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Content-Length: 15

{"item":"book"}
```

Parser cần xác định chính xác ranh giới giữa method, request-target và HTTP-version trước khi có thể xử lý header. Nếu dòng yêu cầu thiếu thành phần, có dấu phân cách sai hoặc chứa dữ liệu không hợp lệ theo cú pháp giao thức, Tomcat có thể từ chối request bằng lỗi client, thường là `400 Bad Request`.

Tên method tuân theo cú pháp token và phân biệt chữ hoa/chữ thường theo giao thức. Các method chuẩn thường viết hoa, nhưng server không nên tự động coi mọi method tùy chỉnh là một method chuẩn. Việc method có được ứng dụng hỗ trợ hay không còn phụ thuộc Servlet mapping, security constraint, filter và logic ứng dụng sau giai đoạn parse.

## 6. Các dạng request-target

HTTP/1.1 định nghĩa nhiều dạng request-target, tùy loại request và vai trò của client:

| Dạng | Cú pháp ví dụ | Trường hợp sử dụng |
|---|---|---|
| Origin-form | `/orders/42?expand=items` | Dạng phổ biến khi client gửi request đến origin server. |
| Absolute-form | `http://shop.example.com/orders/42` | Client gửi request qua HTTP proxy theo dạng URI tuyệt đối. |
| Authority-form | `shop.example.com:443` | Request `CONNECT` để thiết lập tunnel đến host và port. |
| Asterisk-form | `*` | Request `OPTIONS *` áp dụng cho toàn bộ server. |

Với request thông thường đến Tomcat, dạng phổ biến nhất là origin-form:

```http
GET /catalog/search?q=tomcat&page=2 HTTP/1.1
Host: shop.example.com

```

Request-target có thể chứa path và query string. Query string bắt đầu bằng `?`; việc phân tích các parameter thường diễn ra ở bước tiếp theo của xử lý request. Không nhầm giới hạn độ dài request line với giới hạn số lượng parameter. Tomcat có các giới hạn riêng cho kích thước header/request và số lượng parameter; tên thuộc tính cụ thể phụ thuộc phiên bản.

Với absolute-form, proxy có thể nhận URI tuyệt đối rồi chuyển tiếp request đến origin. Khi đi qua nhiều proxy, cần đảm bảo mỗi tầng diễn giải URI, Host và path nhất quán. Với authority-form, `CONNECT` thường được xử lý tại proxy để tạo tunnel; không phải một request Servlet thông thường. Asterisk-form thường chỉ xuất hiện với `OPTIONS *`.

## 7. Tomcat phân tích request line như thế nào?

Trong HTTP/1.1 Connector, Coyote sử dụng bộ xử lý giao thức HTTP để đọc byte từ socket. Với các phiên bản Tomcat hiện đại, logic đọc request line nằm trong thành phần như `Http11InputBuffer`, còn `Http11Processor` điều phối việc phân tích request line, header và xử lý message.

Ở mức khái niệm, parser thực hiện các bước:

1. Đọc dữ liệu có sẵn từ socket hoặc buffer nội bộ.
2. Tìm method và dấu phân cách đầu tiên.
3. Đọc request-target cho đến dấu phân cách tiếp theo.
4. Đọc HTTP-version và xác nhận kết thúc dòng theo cú pháp mong đợi.
5. Kiểm tra các giới hạn kích thước và tính hợp lệ của các thành phần.
6. Lưu method, URI và version vào đối tượng request của Coyote.
7. Tiếp tục phân tích header cho đến dòng trống kết thúc phần header.

Parser phải xử lý trường hợp request line đến thành nhiều lần đọc. TCP là luồng byte, không bảo đảm một lần `read()` tương ứng với một dòng HTTP hoặc một request hoàn chỉnh. Ví dụ, client có thể gửi `GET /orders` trong một packet và phần còn lại ` HTTP/1.1\r\n` trong packet tiếp theo. Tomcat giữ trạng thái buffer để tiếp tục phân tích khi có thêm dữ liệu.

Sau khi parse thành công, request line chưa đồng nghĩa với request đã được định tuyến đến Servlet. Tomcat còn cần phân tích header, xác định framing của body, kiểm tra Host, tạo request object và chuyển qua Catalina Adapter. Engine chọn Host, Host chọn Context và Context chọn Wrapper theo mapping. Nếu Context hoặc servlet không tồn tại, request có thể bị trả 404 dù request line hoàn toàn hợp lệ.

## 8. Giới hạn kích thước request line và header

Request line và header do client gửi đều là dữ liệu đầu vào không đáng tin cậy. Tomcat cần giới hạn kích thước để tránh client gửi một dòng hoặc tập header quá lớn, chiếm bộ nhớ và tài nguyên xử lý.

Các giới hạn thường cần xem xét:

| Giới hạn | Tác dụng | Điều cần phân biệt |
|---|---|---|
| Kích thước request line/header | Giới hạn lượng byte dùng cho request line và header theo cấu hình Connector. | Request line thường nằm trong ngân sách header request; tên thuộc tính có thể khác theo phiên bản. |
| Số lượng header | Giới hạn số field header được chấp nhận. | Một request có thể có nhiều header nhỏ nhưng vẫn gây chi phí parse. |
| Số lượng parameter | Giới hạn số parameter được parse từ query string hoặc form body. | Không phải giới hạn byte của request line. |
| Kích thước body | Được kiểm soát qua giới hạn upload/body của ứng dụng hoặc Connector. | Body được đọc sau request line và header; đây là một lớp giới hạn khác. |

Trong các phiên bản hỗ trợ, có thể cấu hình `maxHttpRequestHeaderSize` để giới hạn kích thước request line và request headers. Một số phiên bản cũ sử dụng hoặc tài liệu hóa `maxHttpHeaderSize`; hãy kiểm tra đúng tài liệu của phiên bản Tomcat đang chạy trước khi áp dụng. Ví dụ minh họa:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
```

Các giá trị là ví dụ, không phải khuyến nghị mặc định. Tăng giới hạn có thể cần thiết nếu ứng dụng dùng cookie hoặc header xác thực lớn, nhưng cũng làm tăng lượng dữ liệu mà mỗi connection có thể buộc server phải giữ. Hãy đặt giới hạn vừa đủ theo request thực tế và kiểm tra tương thích với reverse proxy phía trước.

Nếu request line vượt giới hạn, parser từ chối request trước khi Servlet được gọi. Mã phản hồi cụ thể có thể phụ thuộc phiên bản và điểm phát hiện lỗi. Không nên chỉ tăng giới hạn khi gặp lỗi; trước hết hãy xem access log, proxy log và kích thước request thực tế để xác định client có gửi dữ liệu bất thường hay không.

## 9. Ký tự không hợp lệ, URI encoding và chuẩn hóa đường dẫn

Request-target chứa URI path và query string. Một số ký tự cần được percent-encode theo quy tắc URI; byte UTF-8 được biểu diễn bằng các chuỗi `%HH`. Tomcat cần phân biệt cú pháp request line với việc giải mã và chuẩn hóa URI ở các bước sau.

Ví dụ:

```text
/search?q=java%20servlet
/files/report%20final.pdf
```

`%20` biểu diễn byte space trong URI. Không nên gửi dấu cách thô bên trong request-target vì dấu cách là dấu phân cách giữa các thành phần request line. Một request line như `GET /search?q=java servlet HTTP/1.1` không còn có cấu trúc rõ ràng và có thể bị parser từ chối.

Tomcat kiểm tra các ký tự không hợp lệ trong request line và URI. Một số thuộc tính như `relaxedPathChars` hoặc `relaxedQueryChars` cho phép nới lỏng một tập ký tự nhất định trong path/query ở những trường hợp tương thích đặc biệt. Chỉ thêm ký tự thật sự cần thiết, sau khi kiểm tra tác động đến proxy, firewall ứng dụng và framework. Không dùng cấu hình nới lỏng rộng để che một lỗi encode ở client.

Việc giải mã URI và chuẩn hóa đường dẫn có ảnh hưởng đến định tuyến và bảo mật. Các chuỗi percent-encoded, dấu chấm `.`/`..`, dấu gạch chéo lặp hoặc dấu gạch chéo được mã hóa có thể được xử lý khác nhau giữa reverse proxy và Tomcat nếu cấu hình không thống nhất. Điều này có thể tạo sai lệch giữa URL mà proxy kiểm tra và path mà Tomcat thực sự định tuyến.

Không tự giải mã URI nhiều lần trong filter hoặc ứng dụng. Double decoding có thể biến dữ liệu ban đầu thành ký tự điều khiển đường dẫn ngoài dự kiến. Hãy để container xử lý theo quy tắc URI của phiên bản, sau đó dùng API Servlet phù hợp để lấy path/parameter đã được container cung cấp.

## 10. Header Host và bước định tuyến sau parse

Request line chỉ cho biết method, request-target và HTTP-version. Với HTTP/1.1, header `Host` cung cấp tên host mà client muốn truy cập. Sau khi phân tích header, Tomcat có thể dùng thông tin này để Engine chọn virtual Host tương ứng.

Ví dụ:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json

```

Quá trình tiếp theo có thể hình dung:

```text
Request line parsed
       |
       v
Headers parsed (Host, Connection, Content-Length, ...)
       |
       v
Coyote Request / Catalina Adapter
       |
       v
Engine selects Host
       |
       v
Host selects Context by context path
       |
       v
Context selects Wrapper by servlet mapping
       |
       v
Servlet handles request
```

Nếu `Host` không khớp cấu hình, Engine có thể dùng `defaultHost` theo cấu hình. Nếu Host đúng nhưng context path không tồn tại, request có thể trả 404. Nếu request line hợp lệ nhưng method không được Servlet hoặc security constraint hỗ trợ, kết quả có thể là 405 hoặc lỗi khác tùy mapping và ứng dụng.

Không dùng riêng header `Host` để xác thực người dùng hoặc phân quyền tenant. Host header là dữ liệu client có thể kiểm soát; reverse proxy nên kiểm tra danh sách domain hợp lệ và ghi đè các header chuyển tiếp nhạy cảm trước khi gửi đến Tomcat.

## 11. Phân tích header và ranh giới với message body

Sau request line, Tomcat phân tích các header cho đến dòng trống. Mỗi header có dạng tổng quát `field-name: field-value`; tên header không phân biệt chữ hoa/chữ thường theo HTTP. Các header cung cấp thông tin về host, content type, content length, transfer coding, cookie, xác thực và điều khiển kết nối.

Ví dụ:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 15
Connection: keep-alive

{"sku":"A-100"}
```

Request line và header xác định cách đọc phần body. `Content-Length` khai báo độ dài body; `Transfer-Encoding: chunked` xác định cách body được truyền theo chunk trong HTTP/1.1. Tomcat phải áp dụng quy tắc framing chính xác để biết byte nào thuộc body và khi nào request hoàn tất.

Không nhầm việc parse request line với việc parse body. Request line có thể được phân tích thành công nhưng header sau đó không hợp lệ, framing không nhất quán hoặc body vượt giới hạn. Khi đó request vẫn có thể bị từ chối trước khi ứng dụng nhận được body hoàn chỉnh.

## 12. Request smuggling và sự nhất quán giữa proxy với Tomcat

HTTP request smuggling có thể xảy ra khi reverse proxy và backend diễn giải ranh giới request khác nhau. Một nhóm tình huống rủi ro liên quan đến cách xử lý `Content-Length` và `Transfer-Encoding`, header trùng lặp hoặc dữ liệu framing không hợp lệ.

Ví dụ, nếu proxy cho rằng một request kết thúc theo `Content-Length` nhưng Tomcat lại diễn giải theo `Transfer-Encoding`, các byte còn lại có thể bị một tầng coi là phần thân request trước nhưng tầng kia coi là request kế tiếp. Kẻ tấn công có thể lợi dụng sai lệch đó để đưa request ngoài dự kiến vào kết nối backend dùng chung.

Để giảm rủi ro:

- Cập nhật Tomcat và reverse proxy lên phiên bản đã vá bảo mật.
- Dùng cấu hình parser nghiêm ngặt; không nới lỏng cú pháp chỉ để tương thích một client chưa được xác minh.
- Đảm bảo proxy và Tomcat có cách xử lý nhất quán với `Content-Length`, `Transfer-Encoding` và header trùng lặp.
- Không để client truy cập trực tiếp backend nếu kiến trúc yêu cầu mọi request phải qua proxy kiểm tra.
- Đóng kết nối hoặc từ chối request có framing mơ hồ theo chính sách của phiên bản đang chạy.
- Kiểm tra log và cảnh báo khi xuất hiện request bất thường hoặc lỗi parse tăng đột biến.

Không thử payload request smuggling trên hệ thống production hoặc hệ thống không thuộc quyền quản trị. Kiểm tra tính nhất quán nên được thực hiện trong môi trường thử nghiệm với proxy và Tomcat cùng phiên bản/cấu hình dự kiến.

## 13. Kiểm tra request line bằng công cụ

Với endpoint HTTP/1.1 không mã hóa trong môi trường thử nghiệm, `curl` giúp quan sát kết nối và request:

```bash
curl -v --http1.1 http://127.0.0.1:8080/health
```

Để kiểm tra tên Host khi truy cập backend trực tiếp:

```bash
curl -v --http1.1 \
  -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders
```

Với HTTPS, dùng:

```bash
curl -v --http1.1 https://shop.example.com/orders
```

Hoặc kiểm tra riêng TLS handshake và SNI:

```bash
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com
```

Để quan sát raw HTTP/1.1 trong lab, có thể dùng `nc`:

```bash
printf 'GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n' \
  | nc 127.0.0.1 8080
```

Lệnh này chỉ dành cho HTTP Connector thuần, không dùng cho HTTPS hoặc AJP. Khi kiểm tra parser, cần ghi nhận status code, response header, access log và log Catalina. Đảm bảo request đi đến đúng instance và đúng Connector.

## 14. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Kết nối TCP timeout trước khi có HTTP response | Backlog đầy, `maxConnections` đạt giới hạn, firewall hoặc route lỗi. | Kiểm tra `ss`, connection count, `acceptCount`, kernel limit và firewall. |
| TLS handshake thất bại | Chứng thư, SNI, protocol/cipher hoặc cấu hình TLS không phù hợp. | Dùng `openssl s_client`, xem log TLS và xác định nơi kết thúc TLS. |
| Tomcat trả `400 Bad Request` | Request line hoặc header sai cú pháp, ký tự không hợp lệ hoặc framing có vấn đề. | Xem request thực tế ở proxy, access log và log Connector; tránh ghi dữ liệu nhạy cảm. |
| Request dài bị từ chối | Request line/header vượt giới hạn kích thước hoặc số lượng header. | Đo kích thước thực tế, kiểm tra cấu hình giới hạn ở proxy và Tomcat. |
| URL có dấu cách hoặc ký tự đặc biệt bị lỗi | Client không percent-encode URI đúng hoặc cấu hình relaxed character không tương thích. | Kiểm tra URL thô, encode tại client và đối chiếu quy tắc proxy/Tomcat. |
| Request hợp lệ nhưng đến sai website | Host header không đúng, proxy viết lại Host hoặc Engine dùng defaultHost. | Kiểm tra Host header tại backend và cấu hình Engine/Host. |
| Request line parse thành công nhưng trả 404 | Context path hoặc tài nguyên không tồn tại, ứng dụng chưa deploy. | Kiểm tra context path, log deploy và servlet mapping. |
| Request parse thành công nhưng body bị lỗi | Header framing, `Content-Length`, `Transfer-Encoding` hoặc giới hạn body không phù hợp. | Kiểm tra proxy/backend parser, header framing và giới hạn upload. |

Khi điều tra, hãy phân loại lỗi theo thứ tự: TCP accept, TLS handshake, request line, header, body framing, Host/Context routing và Servlet. Cách phân tầng này giúp xác định request đã đi đến bước nào trước khi thất bại.

## 15. Checklist vận hành

- Xác định đúng Connector và giao thức đang nhận request: HTTP/1.1, HTTPS hay AJP.
- Kiểm tra socket bind, TCP backlog, `maxConnections` và giới hạn hệ điều hành.
- Phân biệt lỗi TCP với lỗi TLS và lỗi HTTP parser.
- Hiểu cú pháp request line: method, request-target, HTTP-version và CRLF.
- Nhận biết origin-form, absolute-form, authority-form và asterisk-form.
- Đặt giới hạn kích thước request line/header và số lượng header theo nhu cầu thực tế.
- Không nới lỏng path/query character nếu chưa đánh giá tác động bảo mật.
- Đảm bảo proxy và Tomcat thống nhất về URI, Host và message framing.
- Kiểm tra `Content-Length`/`Transfer-Encoding` và từ chối request mơ hồ.
- Theo dõi mã lỗi parse, latency, connection count và log của proxy/backend.
- Dùng `curl`, `openssl s_client` hoặc `nc` đúng loại Connector khi kiểm tra.
- Cập nhật Tomcat và proxy để nhận các bản vá xử lý HTTP parser và request smuggling.

Tiếp nhận socket và phân tích request line là bước đầu tiên để biến luồng byte TCP thành một HTTP request có cấu trúc. Khi hiểu rõ acceptor, poller, TLS, cú pháp request line, giới hạn parser và bước chuyển sang header/body, người vận hành có thể xác định chính xác request thất bại ở tầng nào và cấu hình Tomcat an toàn hơn.
