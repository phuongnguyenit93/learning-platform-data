# keepAliveTimeout và giới hạn request trên kết nối

Một HTTP connection có thể được dùng cho một request rồi đóng, hoặc được giữ mở để client gửi thêm request tiếp theo. Cơ chế thứ hai thường được gọi là **persistent connection** hay HTTP keep-alive. Nó giúp giảm số lần thiết lập TCP/TLS, giảm độ trễ và tiết kiệm tài nguyên khi client gọi nhiều endpoint trên cùng một máy chủ.

Apache Tomcat cho phép điều chỉnh thời gian chờ giữa hai request trên cùng kết nối bằng thuộc tính `keepAliveTimeout`, đồng thời giới hạn số request được phục vụ trên một kết nối bằng `maxKeepAliveRequests`. Hai thuộc tính này tác động tới cách Connector tái sử dụng kết nối HTTP và cần được phối hợp với timeout, giới hạn connection, thread pool và cấu hình reverse proxy.

## 1. HTTP persistent connection hoạt động như thế nào?

### 1.1. Một kết nối có thể mang nhiều request

Với HTTP/1.1, kết nối được duy trì sau response theo mặc định, trừ khi một phía yêu cầu đóng hoặc có điều kiện khiến kết nối không thể tiếp tục sử dụng. Client có thể gửi request tiếp theo trên cùng TCP connection thay vì mở socket mới.

Ví dụ, trình duyệt tải một trang có nhiều tài nguyên:

~~~text
TCP connection #1
  GET /index.html
  <- 200 OK

  GET /assets/app.css
  <- 200 OK

  GET /assets/app.js
  <- 200 OK

  GET /images/logo.svg
  <- 200 OK
~~~

Nếu các request cùng scheme, host, port và kết nối vẫn còn hợp lệ, trình duyệt có thể tái sử dụng connection. Mỗi request vẫn có request line, header và body riêng; mỗi response vẫn có status line, header và body riêng.

Nếu không sử dụng persistent connection, mỗi request có thể phải thiết lập TCP connection mới. Với HTTPS, việc này còn có thể phát sinh TLS handshake. Khi một trang tải nhiều tài nguyên, chi phí thiết lập kết nối lặp lại có thể đáng kể.

### 1.2. Keep-alive không có nghĩa là một request chạy mãi

Cần phân biệt hai khoảng thời gian:

- **Thời gian xử lý request:** từ lúc Tomcat nhận request cho đến khi hoàn thành response.
- **Thời gian idle giữa các request:** khoảng thời gian sau khi response trước đã hoàn tất và Tomcat chờ request tiếp theo trên cùng connection.

`keepAliveTimeout` điều khiển khoảng chờ thứ hai. Nó không phải giới hạn tổng thời gian chạy của servlet, không phải timeout xử lý truy vấn database và không phải timeout của một response đang truyền dữ liệu.

Ví dụ, servlet xử lý báo cáo mất 30 giây mới trả response. `keepAliveTimeout=5000` không có nghĩa Tomcat cắt request sau 5 giây. Sau khi response hoàn tất, Tomcat mới bắt đầu chờ tối đa khoảng 5 giây cho request tiếp theo trên connection đó.

### 1.3. HTTP/1.1 và header Connection

Trong HTTP/1.1, persistent connection là hành vi mặc định. Client hoặc server có thể yêu cầu đóng connection bằng:

~~~http
Connection: close
~~~

Khi một phía gửi chỉ thị đóng, connection không được tiếp tục dùng cho request tiếp theo sau response tương ứng.

Header `Connection: keep-alive` thường gắn với cơ chế duy trì kết nối trong HTTP/1.0 và các hệ thống cũ. Với HTTP/1.1, ứng dụng không cần thêm header này vào mọi request để có persistent connection.

Keep-alive là hành vi ở tầng HTTP trên một TCP connection. Nó không đồng nghĩa với TCP keepalive của hệ điều hành; hai cơ chế này có mục đích và cấu hình khác nhau.

## 2. keepAliveTimeout trong Tomcat

### 2.1. Ý nghĩa

Thuộc tính `keepAliveTimeout` xác định số mili giây Connector chờ request HTTP tiếp theo trước khi đóng một persistent connection đang idle.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="5000" />
~~~

Trong cấu hình trên:

- `connectionTimeout="20000"`: timeout chờ request ban đầu theo cấu hình Connector là 20 giây.
- `keepAliveTimeout="5000"`: sau khi response hoàn tất, Tomcat chờ tối đa 5 giây cho request kế tiếp trên cùng connection.
- Nếu client gửi request tiếp theo trong khoảng chờ và connection còn hợp lệ, Tomcat có thể tiếp tục xử lý trên connection đó.
- Nếu hết thời gian mà không có request mới, Tomcat đóng connection.

Đơn vị của thuộc tính là mili giây. Giá trị 5000 tương ứng 5 giây.

### 2.2. Giá trị mặc định

Nếu không cấu hình `keepAliveTimeout`, Tomcat sử dụng giá trị của `connectionTimeout` làm giá trị mặc định cho thời gian chờ keep-alive.

Trong tài liệu HTTP Connector, giá trị mặc định của `connectionTimeout` là 60000 ms. File `server.xml` mẫu được phân phối cùng Tomcat có thể đặt giá trị khác, ví dụ 20000 ms. Vì vậy, hãy kiểm tra cấu hình đang chạy thay vì chỉ suy luận từ giá trị mặc định của API.

Nên khai báo tường minh `keepAliveTimeout` khi cần kiểm soát khoảng idle giữa các request độc lập với timeout nhận request đầu tiên.

### 2.3. Điều gì xảy ra khi timeout hết hạn?

Giả sử Tomcat đã gửi xong response cho request thứ nhất:

1. Connector chuyển connection sang trạng thái chờ request tiếp theo.
2. Bộ đếm thời gian keep-alive bắt đầu.
3. Nếu request tiếp theo đến trước khi hết thời gian, connection được tái sử dụng.
4. Nếu không có request mới trong thời gian cấu hình, Tomcat đóng connection.
5. Client muốn gửi request sau đó phải mở connection mới.

Việc đóng connection idle giúp giải phóng socket, file descriptor và một phần tài nguyên theo dõi kết nối. Nó cũng tránh giữ quá nhiều connection không hoạt động trong thời gian dài.

Connection có thể bị đóng sớm hơn timeout nếu client gửi `Connection: close`, proxy đóng kết nối, server dừng, network gặp lỗi hoặc một giới hạn khác đã đạt tới. Do đó, `keepAliveTimeout` là thời gian chờ tối đa do Connector đặt ra, không phải cam kết connection luôn tồn tại đủ lâu.

### 2.4. Chọn timeout quá ngắn hoặc quá dài

| Cấu hình | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Quá ngắn | Giải phóng connection idle nhanh | Client phải mở lại TCP/TLS thường xuyên, tăng handshake và độ trễ |
| Vừa phải | Cân bằng tái sử dụng và số connection idle | Cần đo lưu lượng và phối hợp với proxy |
| Quá dài | Tăng cơ hội tái sử dụng connection | Nhiều socket idle có thể chiếm connection capacity và file descriptor |

Không có một giá trị phù hợp cho mọi hệ thống. Website có nhiều tài nguyên nhỏ liên tiếp có thể hưởng lợi từ thời gian giữ connection đủ dài để trình duyệt tải xong các tài nguyên. API có lưu lượng thưa hoặc nhiều client có thể cần timeout ngắn hơn để hạn chế socket idle.

Hãy đo tỷ lệ connection được tái sử dụng, số connection đồng thời, độ trễ, CPU dành cho TLS handshake và tình trạng giới hạn file descriptor trước khi quyết định.

## 3. maxKeepAliveRequests: giới hạn số request trên một connection

### 3.1. Ý nghĩa

Thuộc tính `maxKeepAliveRequests` đặt số request HTTP tối đa mà Tomcat phục vụ trên một persistent connection trước khi đóng connection đó.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="100" />
~~~

Với giá trị 100, một connection có thể được tái sử dụng cho tối đa 100 request theo giới hạn của Connector. Khi đã đạt giới hạn, Tomcat đóng connection sau response cuối cùng trong giới hạn đó. Client có thể tạo connection mới để tiếp tục gửi request.

### 3.2. Giá trị mặc định và giá trị đặc biệt

Các giá trị thường dùng:

| Giá trị | Ý nghĩa |
|---|---|
| 100 | Giá trị mặc định của Tomcat nếu không chỉ định |
| 1 | Tắt việc tái sử dụng HTTP keep-alive; mỗi connection phục vụ một request |
| -1 | Không giới hạn số request theo thuộc tính này |

Giá trị 1 hữu ích khi cần kiểm tra hoặc tạm thời vô hiệu hóa keep-alive để khoanh vùng một vấn đề kết nối. Không nên dùng nó làm lựa chọn mặc định cho production nếu chưa đo tác động, vì mỗi request sẽ cần một connection mới.

Giá trị -1 không có nghĩa connection tồn tại mãi mãi. Connection vẫn có thể bị đóng bởi `keepAliveTimeout`, client, proxy, giới hạn tài nguyên, lỗi mạng hoặc quá trình shutdown.

### 3.3. Giới hạn request khác giới hạn request đồng thời

`maxKeepAliveRequests` giới hạn số request được xử lý nối tiếp trên một connection HTTP/1.1. Nó không giới hạn:

- Tổng số request mà toàn bộ Tomcat có thể xử lý.
- Số client được kết nối.
- Số request đang chạy đồng thời trên toàn server.
- Số stream đồng thời của HTTP/2.
- Số request mà một người dùng được phép gửi trong một khoảng thời gian.

Muốn giới hạn concurrency hoặc lưu lượng, cần xem xét các thuộc tính connection/thread, rate limiting, reverse proxy và chính sách ở tầng ứng dụng.

### 3.4. Ví dụ với giá trị 3

Giả sử `maxKeepAliveRequests="3"` và client gửi các request liên tiếp:

~~~text
Connection A
  Request 1 -> Response 1
  Request 2 -> Response 2
  Request 3 -> Response 3
  Connection A đóng sau response thứ 3

Connection B
  Request 4 -> Response 4
  Request 5 -> Response 5
~~~

Client không cần nhận lỗi ở request thứ tư. Nó có thể mở connection mới để gửi request tiếp theo. Nếu client hoặc connection pool không xử lý việc server đóng connection đúng cách, có thể xuất hiện lỗi khi tái sử dụng socket cũ; vì vậy cần kiểm tra hành vi của client library và proxy.

## 4. Phân biệt các timeout và giới hạn kết nối

Các thuộc tính của Connector thường được đọc cùng nhau nhưng mỗi thuộc tính kiểm soát một tài nguyên hoặc giai đoạn khác nhau.

| Thuộc tính | Kiểm soát | Ví dụ tác động |
|---|---|---|
| `connectionTimeout` | Thời gian chờ request line sau khi chấp nhận kết nối | Client mở TCP nhưng gửi request quá chậm |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo sau một response | Connection idle giữa hai request |
| `maxKeepAliveRequests` | Số request tối đa trên một persistent connection | Xoay connection sau một số request |
| `maxConnections` | Số connection đồng thời Connector chấp nhận và xử lý | Giới hạn số socket đang được quản lý |
| `acceptCount` | Độ dài hàng đợi kết nối khi đạt giới hạn connection | Kết nối mới chờ được chấp nhận hoặc bị từ chối |
| `maxThreads` | Số thread tối đa trong thread pool nội bộ để xử lý request | Giới hạn concurrency xử lý bằng worker thread |
| `connectionUploadTimeout` | Thời gian chờ dữ liệu upload trong chế độ upload timeout tương ứng | Client gửi request body chậm |
| `asyncTimeout` | Timeout mặc định cho xử lý Servlet asynchronous | Async request chưa hoàn tất |

### 4.1. connectionTimeout không giống keepAliveTimeout

`connectionTimeout` chủ yếu kiểm soát thời gian Connector chờ request line sau khi chấp nhận TCP connection. Nó liên quan đến giai đoạn client vừa kết nối nhưng chưa gửi request đầy đủ.

`keepAliveTimeout` kiểm soát thời gian chờ request kế tiếp sau khi response trước đã hoàn tất.

Ví dụ:

- Client mở socket nhưng không gửi request line: xem xét `connectionTimeout`.
- Client gửi request, nhận response rồi giữ connection idle: xem xét `keepAliveTimeout`.
- Client gửi request body lớn hoặc chậm: cần xem xét cơ chế timeout đọc body và cấu hình upload tương ứng, không dùng keep-alive timeout để giải quyết.

### 4.2. maxConnections không giống maxThreads

Với các Connector non-blocking như NIO, Tomcat có thể quản lý nhiều socket connection hơn số worker thread. Một connection keep-alive đang idle vẫn tiêu thụ connection slot và socket, nhưng không nhất thiết giữ một request-processing thread trong suốt thời gian idle.

- `maxConnections` giới hạn số connection mà Connector quản lý đồng thời.
- `maxThreads` giới hạn số worker thread xử lý request trong thread pool nội bộ.
- `acceptCount` điều khiển hàng đợi kết nối mới khi đã đạt giới hạn connection.

Nếu cấu hình một Executor bên ngoài cho Connector, việc quản lý thread có thể thuộc Executor đó và `maxThreads` của Connector có thể không còn là giới hạn có hiệu lực. Cần kiểm tra cấu hình thực tế.

### 4.3. Connection idle vẫn tiêu thụ tài nguyên

Keep-alive giảm chi phí tạo kết nối mới nhưng không miễn phí. Mỗi connection idle vẫn có thể chiếm:

- Một socket/file descriptor ở phía server.
- Bộ nhớ và trạng thái quản lý connection.
- Một slot trong giới hạn `maxConnections`.
- Tài nguyên tương ứng ở client, proxy hoặc load balancer.

Với NIO, socket idle không đồng nghĩa với một thread bị chiếm dụng liên tục. Tuy nhiên, hàng nghìn connection idle vẫn có thể làm tăng bộ nhớ và áp lực lên giới hạn socket. Đây là lý do cần phối hợp `keepAliveTimeout`, `maxConnections` và khả năng chịu tải của máy chủ.

## 5. Cấu hình HTTP Connector trong Tomcat

### 5.1. Ví dụ cấu hình cơ bản

Ví dụ sau dành cho HTTP/1.1 với NIO Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200" />
~~~

Ý nghĩa:

- Request đầu tiên cần được gửi trong khoảng timeout đã cấu hình.
- Sau response, connection idle tối đa 5 giây để chờ request tiếp theo.
- Mỗi connection phục vụ tối đa 100 request trước khi được đóng.
- Connector quản lý tối đa số connection theo giới hạn đã đặt.
- Khi đạt giới hạn, connection mới được xử lý theo cơ chế hàng đợi và giới hạn của hệ điều hành.
- Thread pool nội bộ có giới hạn 200 worker thread nếu Connector không dùng Executor ngoài.

Các con số trên chỉ là cấu hình minh họa. Giá trị mặc định của `maxConnections` phụ thuộc implementation Connector; giá trị trong ví dụ không phải khuyến nghị chung cho mọi máy chủ.

### 5.2. Tách timeout nhận request và timeout keep-alive

Một cấu hình khác có thể dùng timeout nhận request dài hơn khoảng idle giữa hai request:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="30000"
    keepAliveTimeout="3000"
    maxKeepAliveRequests="200" />
~~~

Trong ví dụ này, Tomcat chờ tối đa 30 giây cho request line sau khi chấp nhận kết nối, nhưng chỉ chờ 3 giây cho request tiếp theo trên persistent connection sau khi response trước hoàn tất.

Cách tách này hữu ích khi server muốn dành thời gian đủ cho client bắt đầu request nhưng không muốn giữ quá lâu các connection đã hoàn tất request và đang idle.

### 5.3. Đặt maxKeepAliveRequests để kiểm soát vòng đời connection

Ví dụ đặt giới hạn 50 request:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="5000"
    maxKeepAliveRequests="50" />
~~~

Giới hạn thấp hơn làm connection được xoay vòng thường xuyên hơn. Điều này có thể giảm thời gian sống của một socket nhưng tăng số lần thiết lập TCP/TLS. Giới hạn cao hơn giúp client tái sử dụng kết nối lâu hơn nhưng không làm giảm số connection idle nếu timeout vẫn dài.

Không nên dùng `maxKeepAliveRequests` như biện pháp rate limit. Một client vẫn có thể gửi nhiều request bằng cách mở nhiều connection mới.

## 6. TCP keepalive và HTTP keep-alive là hai cơ chế khác nhau

Tên gọi gần giống nhau nhưng hai cơ chế nằm ở hai tầng khác nhau:

| Cơ chế | Tầng | Mục đích |
|---|---|---|
| HTTP persistent connection | HTTP | Tái sử dụng một TCP connection cho nhiều HTTP request |
| TCP keepalive | TCP/hệ điều hành | Gửi probe để phát hiện peer hoặc đường truyền không còn phản hồi |
| Tomcat `keepAliveTimeout` | HTTP Connector | Đóng connection khi chờ request kế tiếp quá lâu |
| Tomcat socket `soKeepAlive` | TCP socket | Bật TCP keepalive theo cơ chế của hệ điều hành |

TCP keepalive không thay thế HTTP keep-alive timeout. Một socket có thể vẫn còn sống ở tầng TCP nhưng Tomcat đã đóng nó vì HTTP idle timeout. Ngược lại, một connection HTTP đang được giữ để tái sử dụng vẫn có thể bị network hoặc peer làm đứt.

Nếu bật TCP keepalive, chu kỳ probe và số lần thử thường phụ thuộc hệ điều hành. Không nên kỳ vọng TCP keepalive phát hiện peer mất kết nối trong vài giây nếu OS đang dùng khoảng thời gian probe dài hơn nhiều.

## 7. Reverse proxy và load balancer

Trong production, Tomcat thường nhận kết nối từ Nginx, Apache HTTP Server, ingress controller hoặc load balancer. Khi đó có ít nhất hai chặng connection:

~~~text
Browser / API client
       |
       | HTTP hoặc HTTPS
       v
Reverse proxy / Load balancer
       |
       | HTTP/1.1 upstream connection hoặc HTTP/2
       v
Tomcat Connector
~~~

Timeout ở hai chặng có thể độc lập:

- Client giữ kết nối tới proxy theo timeout phía client.
- Proxy quản lý connection pool tới Tomcat theo timeout upstream.
- Tomcat giữ connection từ proxy theo `keepAliveTimeout` và các giới hạn của Connector.

### 7.1. Tránh tái sử dụng connection upstream đã bị đóng

Giả sử proxy giữ một socket upstream trong pool lâu hơn thời gian Tomcat cho phép. Tomcat có thể đã đóng socket idle, trong khi proxy vẫn coi socket đó là có thể tái sử dụng. Khi request tiếp theo được gửi qua socket cũ, proxy có thể gặp reset hoặc lỗi upstream và trả 502.

Để giảm tình huống này:

1. Xác định timeout idle upstream của proxy.
2. Xác định `keepAliveTimeout` của Tomcat.
3. Cấu hình proxy chủ động loại bỏ connection pool idle trước khi Tomcat đóng connection, có một khoảng đệm phù hợp.
4. Xác nhận proxy phát hiện connection đã đóng và xử lý retry theo chính sách an toàn.
5. Kiểm tra cả timeout ở load balancer hoặc ingress nếu có thêm một lớp trung gian.

Không nên chỉ nhìn timeout phía browser. Timeout cần so khớp là timeout của connection giữa proxy và Tomcat.

### 7.2. maxKeepAliveRequests ảnh hưởng chặng nào?

`maxKeepAliveRequests` trên Tomcat áp dụng cho connection mà Tomcat nhận từ peer trực tiếp, thường là reverse proxy hoặc load balancer trong kiến trúc có proxy.

Giới hạn keep-alive ở browser-to-proxy và proxy-to-Tomcat được cấu hình riêng. Một browser có thể giữ kết nối tới proxy trong thời gian dài, trong khi proxy luân phiên nhiều connection upstream tới Tomcat.

Khi debug, hãy xác định socket đang quan sát thuộc chặng nào. Đóng connection ở Tomcat không nhất thiết làm browser mất kết nối tới proxy.

## 8. HTTP/2 và giới hạn request trên connection

HTTP/2 cũng sử dụng persistent connection, thường trên một kết nối TCP/TLS, nhưng mô hình xử lý khác HTTP/1.1:

- Một connection HTTP/2 có thể mang nhiều stream đồng thời.
- Mỗi stream biểu diễn một trao đổi request/response.
- Nhiều stream được multiplex trên cùng connection.
- HTTP/2 không dùng header hop-by-hop `Connection: keep-alive` như HTTP/1.1.

Do đó, `maxKeepAliveRequests` không phải giới hạn số stream đồng thời của HTTP/2. Nếu triển khai HTTP/2, cần đọc cấu hình HTTP/2 của đúng phiên bản Tomcat, đặc biệt các giới hạn stream và tài nguyên liên quan như `maxConcurrentStreams`.

Cũng cần phân biệt số request/stream đang hoạt động với thời gian connection idle. Giới hạn stream đồng thời bảo vệ khả năng xử lý song song; timeout idle kiểm soát thời gian duy trì connection không có hoạt động phù hợp. Hãy kiểm thử trên đúng giao thức mà client và proxy thực sự thương lượng.

## 9. Chọn giá trị theo đặc điểm tải

Không nên sao chép một bộ thông số Connector từ môi trường khác mà không xem xét hành vi client.

### 9.1. Website có nhiều tài nguyên nhỏ

Website tải HTML, CSS, JavaScript, font và hình ảnh liên tiếp thường hưởng lợi từ connection reuse.

Có thể bắt đầu bằng:

- `keepAliveTimeout` đủ để trình duyệt gửi các request tiếp theo trong cùng lượt tải trang.
- `maxKeepAliveRequests` ở mức mặc định hoặc cao hơn nếu đo đạc cho thấy cần thiết.
- Theo dõi connection idle và số lần TLS handshake.
- Kiểm tra cache, HTTP/2 và cấu hình proxy trước khi tăng giới hạn.

### 9.2. API có lưu lượng thưa

API client có thể gửi một request rồi chờ vài chục giây hoặc vài phút mới gọi tiếp.

Nếu timeout quá dài, nhiều socket idle có thể chiếm connection capacity. Có thể cân nhắc timeout keep-alive ngắn hơn, đồng thời kiểm tra connection pooling của client để tránh tạo quá nhiều kết nối mới.

### 9.3. API có lưu lượng cao và connection pool ổn định

Một pool client được quản lý tốt thường tái sử dụng connection đều đặn. Khi đó timeout quá ngắn có thể làm pool liên tục mở và đóng socket, tăng TCP/TLS handshake và tải lên CPU.

Nên đo:

- Số connection đang mở và số connection idle.
- Tỷ lệ connection được tái sử dụng.
- Thời gian thiết lập TCP/TLS.
- Số lần đóng connection do idle timeout.
- Số lỗi reset, broken pipe hoặc 502 ở proxy.

### 9.4. Dịch vụ có nhiều client không đáng tin cậy

Với endpoint công khai, cần bảo vệ cả giai đoạn chờ request ban đầu và giai đoạn xử lý request. `keepAliveTimeout` chỉ giải quyết connection idle giữa các request; nó không thay thế giới hạn tốc độ gửi header/body, kích thước request, giới hạn connection hoặc rate limiting.

Có thể phối hợp:

- Timeout nhận request và timeout đọc dữ liệu phù hợp.
- Giới hạn số connection đồng thời.
- Giới hạn request/header/body size.
- Rate limiting ở reverse proxy hoặc gateway.
- Giới hạn thread và hàng đợi theo năng lực máy chủ.

## 10. Kiểm chứng cấu hình keep-alive

### 10.1. Kiểm tra tái sử dụng HTTP/1.1 bằng curl

Có thể gửi nhiều URL trong cùng một lần chạy curl để quan sát việc tái sử dụng connection:

~~~bash
curl --http1.1 -v \
  http://localhost:8080/health \
  http://localhost:8080/health \
  http://localhost:8080/health
~~~

Trong verbose output, quan sát thông tin kết nối được tạo mới hoặc tái sử dụng. Cần bảo đảm các URL cùng scheme, host và port, server không trả `Connection: close`, và không có proxy hoặc client option làm thay đổi hành vi.

### 10.2. Kiểm tra maxKeepAliveRequests

Trong môi trường thử nghiệm, tạm đặt:

~~~xml
maxKeepAliveRequests="2"
~~~

Sau đó gửi ít nhất ba request HTTP/1.1 tuần tự trên cùng client process. Quan sát bằng verbose output của curl hoặc packet capture xem request thứ ba có phải mở connection mới sau khi hai request đầu đã dùng connection cũ hay không.

Kết quả còn phụ thuộc client có tái sử dụng connection hay không. Không dùng một lần chạy curl thất bại để kết luận thuộc tính Tomcat không hoạt động nếu client đã tự đóng connection.

### 10.3. Kiểm tra keepAliveTimeout

Để kiểm tra timeout idle, cần một client thử nghiệm có thể:

1. Mở một TCP connection.
2. Gửi request HTTP/1.1 và đọc hết response.
3. Giữ socket mở nhưng không gửi request mới.
4. Chờ lâu hơn giá trị `keepAliveTimeout`.
5. Quan sát socket bị đóng, sau đó thử gửi request tiếp theo trên socket đó.

Có thể dùng một HTTP test client, chương trình socket nhỏ hoặc công cụ kiểm thử tải hỗ trợ giữ connection. Khi kiểm tra bằng packet capture, quan sát FIN/RST và thời điểm server đóng socket.

### 10.4. Quan sát connection trên máy chủ

Trên Linux, có thể xem socket tới cổng Tomcat bằng:

~~~bash
ss -tanp | grep ':8080'
~~~

Các trạng thái ESTAB cho biết socket đang được thiết lập. Dùng công cụ này kết hợp access log, log connector và metric hệ thống để phân biệt connection đang hoạt động với connection idle.

Access log ghi nhận request; một dòng access log riêng lẻ không đủ để kết luận request đó dùng socket mới hay socket đã tái sử dụng. Khi cần xác minh reuse, hãy kết hợp công cụ phía client hoặc packet capture.

### 10.5. Theo dõi trong production

Nên theo dõi ít nhất:

| Chỉ số | Ý nghĩa |
|---|---|
| Số connection đang mở | Áp lực lên maxConnections và file descriptor |
| Số connection idle | Connection được giữ để chờ request tiếp theo |
| Request count và request rate | Mức tải ứng dụng |
| Số connection được tạo mới | Chi phí thiết lập TCP/TLS |
| Thời gian response | Ảnh hưởng tới trải nghiệm và thời gian giữ connection |
| Số lỗi 502/reset/broken pipe | Dấu hiệu timeout giữa proxy và Tomcat không đồng bộ |
| CPU và memory | Chi phí TLS, thread và quản lý connection |

Không nên tối ưu keep-alive chỉ dựa vào số request/giây. Cần xem cả phân bố thời gian giữa các request, thời gian response, connection pool của client và giới hạn tài nguyên máy chủ.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nhiều TCP/TLS handshake | Keep-alive bị tắt hoặc timeout quá ngắn | Kiểm tra response Connection, keepAliveTimeout và proxy |
| Số socket idle tăng cao | keepAliveTimeout quá dài hoặc lượng client lớn | Đo connection idle, maxConnections và file descriptor |
| Proxy trả 502 khi tái sử dụng upstream | Proxy giữ socket lâu hơn Tomcat hoặc socket bị đóng giữa hai lần dùng | Đồng bộ idle timeout và kiểm tra retry |
| Client gặp connection reset | Peer hoặc proxy đóng connection trong lúc client tái sử dụng | Kiểm tra pool validation, timeout và packet capture |
| Request tiếp theo mở socket mới thường xuyên | Đạt maxKeepAliveRequests, timeout hết hạn hoặc client chủ động đóng | Kiểm tra cấu hình và verbose output |
| Tomcat đạt maxConnections | Quá nhiều socket hoạt động hoặc idle | Kiểm tra keepAliveTimeout, connection pool và giới hạn tải |
| Request bị chậm khi tải cao | Thread pool hoặc downstream bị nghẽn | Kiểm tra maxThreads, Executor, database và hàng đợi |
| Client upload chậm bị ngắt | Timeout đọc request body hoặc proxy timeout | Kiểm tra connectionUploadTimeout và timeout của proxy |

### 11.1. Đặt maxKeepAliveRequests bằng 1

Giá trị 1 vô hiệu hóa reuse của HTTP keep-alive. Nếu hệ thống chỉ hoạt động ổn định với giá trị này, đó có thể là dấu hiệu cần điều tra:

- Client hoặc proxy quản lý connection pool không đúng.
- Một thành phần trung gian xử lý header Connection sai.
- Có lỗi trong triển khai HTTP hoặc TLS ở một chặng.
- Connection cũ bị tái sử dụng sau khi peer đã đóng.

Dùng giá trị 1 để khoanh vùng trong môi trường thử nghiệm, sau đó tìm nguyên nhân và khôi phục cấu hình phù hợp. Để keep-alive bị tắt lâu dài có thể làm tăng handshake, socket churn và độ trễ.

### 11.2. keepAliveTimeout dài nhưng connection vẫn đóng

Timeout là giới hạn tối đa phía Tomcat chờ request tiếp theo. Connection vẫn có thể đóng sớm vì:

- Client gửi `Connection: close`.
- Proxy hoặc load balancer có idle timeout ngắn hơn.
- Client đóng socket hoặc chuyển mạng.
- Connector bị shutdown hoặc reload.
- Hệ điều hành/network phát hiện lỗi.
- Connection đạt giới hạn request.

Kiểm tra cả hai đầu của connection và các thành phần trung gian trước khi kết luận lỗi nằm ở Tomcat.

## 12. Checklist cấu hình production

Trước khi thay đổi keep-alive, hãy xác nhận:

1. Connector đang dùng HTTP/1.1 hay HTTP/2.
2. Giá trị `connectionTimeout` đang áp dụng.
3. Giá trị `keepAliveTimeout` và đơn vị mili giây.
4. Giá trị `maxKeepAliveRequests` và hành vi khi đạt giới hạn.
5. `maxConnections`, `acceptCount` và `maxThreads` phù hợp năng lực máy chủ.
6. Nếu dùng Executor ngoài, đã kiểm tra giới hạn thread thực sự có hiệu lực.
7. Timeout upstream của reverse proxy/load balancer đã được phối hợp với Tomcat.
8. Client connection pool có phát hiện connection đã đóng và quản lý reuse đúng cách.
9. Đã thử nghiệm bằng HTTP/1.1 và HTTP/2 theo giao thức thực tế.
10. Đã theo dõi connection idle, handshake, reset, 502 và file descriptor.
11. Đã kiểm tra request upload, async request, long polling hoặc WebSocket bằng timeout chuyên biệt.
12. Đã có phương án rollback cấu hình nếu độ trễ hoặc lỗi kết nối tăng.

## 13. Kết luận

`keepAliveTimeout` xác định thời gian Tomcat chờ request tiếp theo sau khi response trước hoàn tất. `maxKeepAliveRequests` giới hạn số request được phục vụ trên một persistent connection trước khi connection được đóng. Một thuộc tính kiểm soát thời gian idle, thuộc tính còn lại kiểm soát số lần tái sử dụng.

Hai thuộc tính cần được cân bằng với `connectionTimeout`, `maxConnections`, `acceptCount`, `maxThreads` và timeout của reverse proxy. Connection keep-alive giúp tiết kiệm TCP/TLS handshake, nhưng connection idle vẫn tiêu thụ socket và connection capacity. Cấu hình phù hợp cần dựa trên mẫu lưu lượng thực tế, giao thức HTTP đang sử dụng và số liệu quan sát production.

## Tài liệu tham khảo

- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): thuộc tính `connectionTimeout`, `keepAliveTimeout`, `maxKeepAliveRequests`, `maxConnections`, `acceptCount` và thread pool.
- [Apache Tomcat 11 – HTTP/2 Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html): cấu hình HTTP/2 và giới hạn stream.
- [Apache Tomcat 11 – Connector Overview](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): tổng quan các cấu hình Connector HTTP.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): ngữ nghĩa kết nối HTTP/1.1 và persistent connections.
- [RFC 9113 – HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): mô hình stream và multiplexing của HTTP/2.

