# connectionTimeout và thời gian chờ dữ liệu

Trong Tomcat, một kết nối HTTP có thể trải qua nhiều khoảng chờ khác nhau: chờ client gửi request đầu tiên, chờ phần thân request được tải lên, chờ request tiếp theo trên kết nối keep-alive, hoặc chờ một xử lý bất đồng bộ hoàn tất. Các khoảng chờ này có mục đích và cơ chế riêng.

Thuộc tính **connectionTimeout** của Connector thường bị hiểu nhầm là thời gian tối đa để xử lý một request. Thực tế, nó chủ yếu điều khiển thời gian Tomcat chờ dữ liệu ban đầu từ client sau khi chấp nhận kết nối. Thời gian upload, thời gian chờ request tiếp theo và thời gian xử lý ứng dụng có thể chịu ảnh hưởng bởi các thiết lập khác.

Bài này tập trung vào cách đọc và cấu hình các timeout liên quan đến việc chờ dữ liệu ở Connector, cách chúng tương tác với keep-alive và asynchronous processing, cùng cách khoanh vùng sự cố trong production.

## 1. Phân biệt các giai đoạn chờ trong một kết nối

Một request HTTP không chỉ có một khoảng thời gian chờ duy nhất. Với HTTP/1.1, có thể chia vòng đời một kết nối thành các giai đoạn:

1. Hệ điều hành chấp nhận kết nối TCP và Connector nhận socket.
2. Tomcat chờ request line và dữ liệu header từ client.
3. Tomcat đọc request body nếu request có body và ứng dụng/container cần đọc dữ liệu đó.
4. Servlet xử lý nghiệp vụ và tạo response.
5. Nếu kết nối được giữ lại, Tomcat chờ request tiếp theo.
6. Kết nối được tái sử dụng hoặc đóng.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    Accept["TCP connection accepted"] --> Initial["Chờ request line / headers<br/>connectionTimeout"]
    Initial --> Body{"Có request body cần đọc?"}
    Body -->|"Có"| Upload["Đọc body / upload<br/>connectionTimeout hoặc<br/>connectionUploadTimeout"]
    Body -->|"Không"| App["Servlet / application processing"]
    Upload --> App
    App --> Response["Gửi HTTP response"]
    Response --> Keep{"Có giữ kết nối?"}
    Keep -->|"Có"| Idle["Chờ request tiếp theo<br/>keepAliveTimeout"]
    Idle --> Next{"Request mới đến kịp?"}
    Next -->|"Có"| Initial
    Next -->|"Không"| Close["Đóng kết nối"]
    Keep -->|"Không"| Close
~~~

Các timeout ở sơ đồ là thời gian chờ ở những ranh giới khác nhau. Chúng không cộng lại thành một giới hạn tổng cho toàn bộ request. Một request có thể mất nhiều phút do xử lý nghiệp vụ dù thời gian chờ dữ liệu trên socket chỉ được đặt ở mức vài giây.

## 2. connectionTimeout là gì?

**connectionTimeout** là thuộc tính của Connector, tính bằng mili giây. Nó xác định thời gian Tomcat chờ dữ liệu request ban đầu sau khi chấp nhận kết nối, đặc biệt là request line. Trong giai đoạn đọc request, timeout cũng liên quan đến việc chờ dữ liệu tiếp theo từ socket theo cơ chế của Connector.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Giá trị **20000** tương đương 20 giây.

Nếu client mở kết nối TCP nhưng không gửi request line trong khoảng thời gian được phép, Tomcat có thể đóng kết nối. Cơ chế này ngăn các socket bị giữ quá lâu bởi client không gửi dữ liệu.

Một số điểm cần nhớ:

- Đơn vị là mili giây.
- Giá trị mặc định của thuộc tính Connector thường là 60.000 ms (60 giây), trong khi file server.xml mẫu đi kèm Tomcat thường cấu hình 20.000 ms (20 giây). Cần kiểm tra cấu hình hiệu lực của instance đang chạy và tài liệu đúng phiên bản.
- Thuộc tính này áp dụng ở phía server sau khi kết nối đã được chấp nhận.
- Nó không phải thời gian client được phép dùng để hoàn tất bắt tay TCP.
- Nó không phải giới hạn tổng thời gian thực thi servlet hoặc thời gian tạo response.
- Nếu client gửi dữ liệu nhỏ giọt, cần hiểu timeout như khoảng thời gian chờ đọc dữ liệu trên socket; nó không nhất thiết là một deadline tổng cho toàn bộ request.

### 2.1. connectionTimeout không phải TCP connect timeout

Có hai phía có thể cấu hình thời gian chờ kết nối:

| Timeout | Nơi cấu hình | Điều gì được giới hạn? |
|---|---|---|
| TCP connect timeout | HTTP client, SDK hoặc hệ điều hành client | Thời gian client chờ thiết lập kết nối TCP đến server |
| Connector connectionTimeout | Tomcat server.xml | Thời gian Tomcat chờ dữ liệu request ban đầu sau khi accept socket |

Ví dụ, client có thể timeout khi cố kết nối đến cổng 8080 vì firewall chặn hoặc server không phản hồi SYN. Khi đó request chưa đến giai đoạn mà connectionTimeout của Tomcat có thể xử lý.

Ngược lại, TCP đã kết nối thành công nhưng client không gửi HTTP request line. Đây mới là tình huống mà connectionTimeout ở phía Tomcat có ý nghĩa trực tiếp.

### 2.2. Timeout đọc dữ liệu và slow client

Một client có thể kết nối thành công nhưng gửi request line hoặc header rất chậm. Nếu thời gian giữa các lần gửi dữ liệu vượt quá giới hạn đọc, Tomcat có thể kết thúc kết nối.

Tình huống này liên quan đến các kiểu tấn công giữ kết nối bằng cách gửi header chậm, thường được gọi là slow HTTP request hoặc Slowloris. Một connectionTimeout hữu hạn giúp giới hạn thời gian chờ dữ liệu ban đầu. Tuy nhiên, bảo vệ đầy đủ còn cần giới hạn số kết nối, kích thước/số lượng header, reverse proxy và cơ chế rate limiting phù hợp.

## 3. Thời gian chờ khi đọc request body và upload

Sau request line và headers, request có thể chứa body. Ví dụ:

- POST JSON gửi dữ liệu nghiệp vụ.
- PUT gửi nội dung tài nguyên.
- multipart/form-data tải file lên.
- Request có body lớn được truyền theo từng phần qua mạng.

Khi Tomcat đọc request body, khoảng chờ đọc dữ liệu có thể tiếp tục chịu ảnh hưởng của connectionTimeout. Nếu cần cho phép upload chậm hơn giai đoạn đọc request line/header, Connector có thể cấu hình **connectionUploadTimeout** cùng với **disableUploadTimeout**.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="300000" />
~~~

Trong ví dụ:

- **connectionTimeout="20000"** đặt khoảng chờ đọc dữ liệu ban đầu ở mức 20 giây.
- **disableUploadTimeout="false"** cho phép dùng timeout riêng trong lúc upload.
- **connectionUploadTimeout="300000"** đặt timeout đọc dữ liệu upload ở mức 5 phút.

Thuộc tính **disableUploadTimeout** mặc định là **true**, nên cấu hình riêng cho upload chỉ có hiệu lực khi đặt nó thành **false**. Giá trị mặc định được tài liệu Tomcat mô tả cho **connectionUploadTimeout** là 300.000 ms; khi cần áp dụng trong production, vẫn phải kiểm tra tài liệu của đúng phiên bản và protocol handler đang sử dụng.

### 3.1. Vì sao upload cần timeout riêng?

Một request JSON nhỏ thường được gửi trong thời gian rất ngắn. Upload file dung lượng lớn có thể kéo dài hơn vì:

- Băng thông client thấp.
- Client gửi dữ liệu qua mạng di động hoặc VPN.
- File có dung lượng lớn.
- Reverse proxy phải nhận và chuyển tiếp body.
- Ứng dụng đọc body theo từng phần thay vì nạp toàn bộ ngay lập tức.

Nếu dùng cùng một timeout ngắn cho cả request line và upload, client hợp lệ có thể bị ngắt giữa chừng. Một timeout upload dài hơn cho phép điều chỉnh hai tình huống độc lập.

### 3.2. connectionUploadTimeout không phải giới hạn dung lượng file

Timeout kiểm soát thời gian chờ dữ liệu. Nó không quy định số byte tối đa mà ứng dụng được phép nhận.

Giới hạn dung lượng cần được kiểm tra ở các lớp khác, chẳng hạn:

- Giới hạn request body hoặc multipart của ứng dụng.
- Cấu hình multipart trong Servlet, ví dụ max-file-size và max-request-size.
- Giới hạn body tại reverse proxy hoặc API gateway.
- Các thuộc tính Connector liên quan đến việc phân tích form hoặc xử lý body, theo đúng mục đích của từng thuộc tính.

Không nên dùng timeout để thay thế giới hạn dung lượng. Một upload nhỏ nhưng rất chậm và một upload lớn nhưng truyền nhanh là hai tình huống khác nhau.

### 3.3. Đọc body có thể xảy ra trong lúc Servlet đang chạy

Ứng dụng có thể đọc request body khi Servlet đang thực thi, ví dụ gọi getInputStream() hoặc getReader(). Vì vậy, về mặt quan sát, thread xử lý request có thể đang bận chờ client gửi phần body còn lại.

Nếu upload bị chậm, cần xem cả thời gian đọc body và mức sử dụng worker thread. Một lượng lớn request upload chậm có thể làm cạn thread xử lý, ngay cả khi CPU không cao.

## 4. keepAliveTimeout: chờ request tiếp theo

HTTP/1.1 thường sử dụng persistent connection (keep-alive) để client gửi nhiều request trên cùng một kết nối TCP. Sau khi Tomcat gửi xong response, kết nối có thể vẫn mở để chờ request tiếp theo.

**keepAliveTimeout** xác định thời gian Tomcat chờ request tiếp theo trên kết nối đã xử lý xong response trước đó.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

Trong ví dụ này, Tomcat chờ tối đa 15 giây cho request tiếp theo trên kết nối keep-alive. Nếu không có request mới trong khoảng thời gian đó, kết nối có thể bị đóng.

Nếu không khai báo keepAliveTimeout, giá trị mặc định thường lấy theo connectionTimeout. Hãy kiểm tra tài liệu của phiên bản Tomcat đang chạy để xác nhận mặc định cụ thể.

### 4.1. keepAliveTimeout khác connectionTimeout

| Thuộc tính | Thời điểm áp dụng | Mục tiêu |
|---|---|---|
| connectionTimeout | Sau khi accept kết nối, chờ request ban đầu | Không giữ socket mở quá lâu khi client chưa bắt đầu gửi request |
| keepAliveTimeout | Sau khi response hoàn tất, chờ request tiếp theo | Cân bằng tái sử dụng kết nối và giải phóng socket nhàn rỗi |
| connectionUploadTimeout | Trong giai đoạn đọc dữ liệu upload khi được bật | Cho phép upload có khoảng chờ dài hơn |
| asyncTimeout | Khi request đang ở chế độ Servlet async | Giới hạn thời gian xử lý bất đồng bộ |

Không nên đặt tất cả các giá trị bằng nhau chỉ vì chúng đều có đơn vị mili giây. Mỗi thuộc tính bảo vệ một giai đoạn khác nhau.

### 4.2. maxKeepAliveRequests

**maxKeepAliveRequests** giới hạn số request được phục vụ trên một kết nối persistent. Khi đạt giới hạn, Tomcat đóng kết nối sau response tương ứng.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

Giá trị giới hạn giúp tái sử dụng kết nối trong một khoảng hợp lý. Giá trị quá thấp làm tăng số lần TCP/TLS handshake; giá trị quá cao hoặc không giới hạn cần được cân nhắc cùng tải, proxy, tài nguyên socket và chính sách vận hành.

HTTP/2 có mô hình multiplexing theo stream trên một kết nối, vì vậy không nên suy luận toàn bộ hành vi HTTP/2 chỉ từ ví dụ keep-alive HTTP/1.1 này.

## 5. asyncTimeout và thời gian xử lý bất đồng bộ

Servlet asynchronous processing cho phép ứng dụng tạm rời khỏi thread xử lý ban đầu trong khi công việc chờ một tác vụ hoặc sự kiện khác hoàn tất. Ví dụ, ứng dụng gọi dịch vụ bên ngoài, chờ callback hoặc thực hiện long polling.

Tomcat cung cấp thuộc tính **asyncTimeout** trên Connector để đặt timeout mặc định cho asynchronous request.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    asyncTimeout="60000" />
~~~

Giá trị 60.000 ms tương đương 60 giây.

Giá trị mặc định của asyncTimeout trong Tomcat thường là 30.000 ms (30 giây). Timeout thực tế của một AsyncContext có thể được ứng dụng điều chỉnh riêng.

Trong Servlet API, ứng dụng cũng có thể điều chỉnh timeout cho một AsyncContext cụ thể:

~~~java
AsyncContext asyncContext = request.startAsync();
asyncContext.setTimeout(60000);
~~~

Để sử dụng async, Servlet và các Filter tham gia chuỗi xử lý phải cho phép asynchronous processing. Điều này có thể được khai báo qua web.xml hoặc annotation phù hợp.

Điểm quan trọng:

- asyncTimeout áp dụng cho vòng đời request asynchronous.
- Nó không thay thế connectionTimeout.
- Nó không phải thời gian chờ client thiết lập TCP.
- Nó không tự động giới hạn thời gian của mọi lời gọi database hoặc HTTP client mà ứng dụng thực hiện.
- Ứng dụng vẫn cần đặt timeout riêng cho các dependency như JDBC, HTTP client, message broker và tác vụ nền.

Nếu request đồng bộ bị treo trong một Servlet, asyncTimeout không tự động cắt bỏ đoạn code đang chạy đó.

## 6. Các timeout thuộc những lớp khác nhau

Một request đi qua nhiều thành phần, mỗi thành phần có thể có timeout riêng:

~~~mermaid
flowchart LR
    Client["Client / SDK"] --> Proxy["Reverse proxy / LB"]
    Proxy --> Tomcat["Tomcat Connector"]
    Tomcat --> Servlet["Servlet / Application"]
    Servlet --> DB["Database / downstream service"]

    Client -. "connect / response timeout" .-> Client
    Proxy -. "idle / upstream timeout" .-> Proxy
    Tomcat -. "connection / keep-alive / upload" .-> Tomcat
    Servlet -. "async / app deadline" .-> Servlet
    DB -. "query / socket timeout" .-> DB
~~~

| Lớp | Ví dụ timeout | Phạm vi |
|---|---|---|
| Client | Connect timeout, response/read timeout, overall call deadline | Thời gian client chờ kết nối hoặc kết quả |
| Load balancer / reverse proxy | Idle timeout, upstream read timeout, request body timeout | Kết nối và trao đổi giữa proxy với client/Tomcat |
| Tomcat Connector | connectionTimeout, keepAliveTimeout, connectionUploadTimeout | Chờ dữ liệu trên kết nối và tái sử dụng socket |
| Servlet async | asyncTimeout hoặc AsyncContext.setTimeout | Vòng đời request asynchronous |
| Application | Deadline nghiệp vụ, timeout xử lý | Logic trong Servlet/controller/service |
| Database | Query timeout, socket timeout, pool acquisition timeout | Truy vấn và lấy kết nối database |
| Downstream HTTP client | Connect/read/response timeout | Gọi dịch vụ bên ngoài |

Một tầng có thể đóng kết nối trước khi tầng khác hết timeout. Ví dụ, proxy có upstream read timeout 30 giây nhưng ứng dụng mất 45 giây mới trả response. Proxy có thể đóng kết nối trước khi Tomcat hoặc ứng dụng hoàn tất.

Do đó, cần thống nhất timeout giữa client, proxy, Tomcat và dependency. Timeout ở lớp ngoài thường phải đủ dài để cho phép lớp trong hoàn thành công việc dự kiến, nhưng vẫn phải có giới hạn để tránh giữ tài nguyên vô thời hạn.

## 7. Cấu hình mẫu theo từng tình huống

Các giá trị dưới đây là ví dụ để hiểu cách phối hợp, không phải cấu hình mặc định phù hợp cho mọi hệ thống.

### 7.1. API thông thường

Với API nhận request nhỏ và phản hồi nhanh:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

Mục tiêu là giới hạn thời gian chờ request ban đầu và giải phóng kết nối keep-alive nhàn rỗi sau một khoảng hợp lý.

### 7.2. API nhận file upload

Với endpoint nhận file lớn từ client có băng thông không ổn định:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="300000"
    keepAliveTimeout="15000" />
~~~

Cần phối hợp thêm giới hạn multipart ở ứng dụng và giới hạn body ở proxy. Không nên chỉ tăng timeout mà bỏ qua dung lượng tối đa, quyền ghi file tạm, dung lượng đĩa và chính sách dọn file.

### 7.3. Endpoint asynchronous hoặc long polling

Với endpoint có xử lý asynchronous:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    asyncTimeout="60000" />
~~~

Ứng dụng cần xác định deadline nghiệp vụ, xử lý callback hoàn tất và xử lý trường hợp timeout/cancel. Proxy phía trước cũng cần timeout tương thích với thời gian chờ mà endpoint công bố.

### 7.4. Lưu ý khi cấu hình HTTPS

HTTPS Connector có thể dùng cùng các thuộc tính timeout liên quan đến HTTP, nhưng còn có các giai đoạn TLS handshake và chính sách timeout ở tầng TLS/socket tùy protocol handler.

Ví dụ:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    connectionTimeout="20000"
    keepAliveTimeout="15000">
    <!-- Cấu hình SSLHostConfig và certificate phù hợp -->
</Connector>
~~~

Không nên xem connectionTimeout là cấu hình đầy đủ cho mọi timeout TLS. Khi gặp lỗi handshake, cần kiểm tra cấu hình SSL, chứng thư, SNI, proxy và các thuộc tính TLS liên quan của đúng phiên bản Tomcat.

## 8. Chọn timeout dựa trên hành vi tải

Không có một giá trị duy nhất phù hợp với mọi Connector. Hãy dựa vào loại request và đặc tính client:

| Loại lưu lượng | Đặc điểm | Cách tiếp cận |
|---|---|---|
| API JSON nhỏ | Body nhỏ, xử lý nhanh | connectionTimeout hữu hạn; keepAliveTimeout vừa phải |
| Trình duyệt tải trang | Nhiều request nhỏ, tái sử dụng kết nối | keepAliveTimeout cân bằng với proxy và client |
| Upload file | Body lớn, tốc độ truyền biến động | connectionUploadTimeout dài hơn; giới hạn kích thước riêng |
| Streaming response | Response được ghi theo thời gian | Xem timeout proxy/client và cơ chế flush; không nhầm với upload timeout |
| Long polling | Request async chờ sự kiện | asyncTimeout và proxy timeout phải tương thích |
| WebSocket | Kết nối sống lâu, dữ liệu hai chiều | Xem cấu hình WebSocket idle timeout và proxy; không dùng keepAliveTimeout HTTP để thay thế |
| Client nội bộ ổn định | Độ trễ thấp, kiểm soát được | Có thể dùng timeout ngắn hơn, nhưng vẫn cần xét retry và đỉnh tải |

Timeout quá ngắn có thể cắt request hợp lệ. Timeout quá dài có thể giữ socket, thread hoặc trạng thái request lâu hơn cần thiết. Cần quan sát phân vị độ trễ, thời gian upload thực tế và số lượng kết nối đồng thời trước khi thay đổi.

## 9. Ảnh hưởng đến tài nguyên và bảo vệ Connector

Timeout không chỉ ảnh hưởng trải nghiệm client mà còn tác động đến tài nguyên server.

### 9.1. Kết nối nhàn rỗi

Nếu keepAliveTimeout quá dài, nhiều kết nối không gửi request vẫn chiếm socket và cấu trúc quản lý kết nối. Nếu quá ngắn, client phải mở lại kết nối thường xuyên, làm tăng chi phí TCP/TLS handshake.

### 9.2. Client gửi chậm

Nếu connectionTimeout quá dài và server cho phép quá nhiều kết nối, client có thể giữ tài nguyên bằng cách gửi request line/header rất chậm. Cần kết hợp:

- connectionTimeout hữu hạn.
- maxConnections phù hợp với năng lực máy chủ.
- Giới hạn kích thước và số lượng header.
- Reverse proxy có cơ chế bảo vệ slow client.
- Rate limiting hoặc giới hạn kết nối ở lớp biên nếu phù hợp.

### 9.3. Upload chậm

Upload timeout quá dài có thể khiến kết nối upload chậm tồn tại lâu. Khi tải cao, cần theo dõi số request đang đọc body, dung lượng file tạm, disk I/O và số worker thread đang bận.

### 9.4. Không tăng timeout để che lỗi dependency

Nếu request bị chậm vì database pool cạn hoặc downstream service treo, tăng connectionTimeout thường không giải quyết nguyên nhân. Cần tìm đúng timeout ở lớp database, HTTP client, queue hoặc logic ứng dụng.

## 10. Đọc log và metrics để tìm timeout

Khi Tomcat đóng kết nối, client có thể chỉ nhìn thấy lỗi reset, EOF hoặc timeout. Hãy đối chiếu log và metrics ở nhiều lớp:

- Access log: request có đến Tomcat không, status code là gì, thời gian xử lý được ghi nhận ra sao.
- Catalina log: có thông báo lỗi parse request, socket, connector hoặc deploy hay không.
- Application log: request đã vào Filter/Servlet chưa, có request ID hay không, đang chờ dependency nào.
- Connector metrics/JMX: số kết nối hiện tại, số thread đang bận, số request, thời gian xử lý, bytes received/sent.
- Reverse proxy log: upstream connect time, header time, response time và lý do đóng kết nối.
- Client telemetry: connect time, time to first byte và overall request duration.

Một số thuộc tính của GlobalRequestProcessor thường hữu ích khi quan sát qua JMX gồm requestCount, errorCount, processingTime, maxTime, bytesReceived, bytesSent, currentThreadCount và currentThreadsBusy. Tên MBean và thuộc tính có thể khác theo phiên bản, connector hoặc cách bật JMX.

Khi phân tích, hãy dùng cùng một request ID xuyên qua proxy và ứng dụng nếu có thể. Điều đó giúp xác định request dừng trước Connector, trong lúc đọc body, trong Servlet hay khi trả response.

## 11. Bảng khoanh vùng lỗi theo triệu chứng

| Triệu chứng | Giai đoạn có thể liên quan | Hướng kiểm tra |
|---|---|---|
| Client không thiết lập được TCP | Trước khi Tomcat accept socket | DNS, firewall, listener, route và client connect timeout |
| TCP đã kết nối nhưng client không gửi request | Chờ request ban đầu | connectionTimeout, client và proxy |
| Request header bị gửi chậm | Đọc request line/header | connectionTimeout, giới hạn header, proxy chống slow client |
| Upload bị ngắt giữa chừng | Đọc request body | connectionUploadTimeout, disableUploadTimeout, proxy body timeout và giới hạn upload |
| Client gửi nhiều request trên một kết nối rồi bị đóng | Keep-alive | keepAliveTimeout, maxKeepAliveRequests và timeout proxy |
| API async kết thúc quá sớm | Async request | asyncTimeout, AsyncContext timeout và proxy read timeout |
| Servlet chạy lâu rồi client timeout | Xử lý ứng dụng | Application deadline, DB/downstream timeout và proxy response timeout |
| CPU thấp nhưng nhiều request bị treo | Thread hoặc I/O chờ | currentThreadsBusy, thread dump, upload chậm và dependency |
| Upload trả 413 hoặc bị từ chối do kích thước | Giới hạn body | Proxy body limit, multipart max-file-size/max-request-size và cấu hình ứng dụng |
| WebSocket bị đóng khi idle | Kết nối WebSocket | WebSocket idle timeout, ping/pong và proxy idle timeout |

## 12. Quy trình kiểm tra sau khi thay đổi

Khi thay đổi timeout trên Connector, nên thực hiện theo thứ tự:

1. Xác định chính xác Connector và protocol handler đang phục vụ traffic.
2. Ghi lại giá trị hiện tại và xác định timeout đang tác động đến giai đoạn nào.
3. Kiểm tra timeout ở client, reverse proxy, load balancer và dependency.
4. Thay đổi một nhóm giá trị có quan hệ trực tiếp, chẳng hạn connectionTimeout và connectionUploadTimeout.
5. Kiểm tra cấu hình XML hợp lệ và khởi động/reload theo quy trình vận hành của instance.
6. Gửi request bình thường để xác nhận không phát sinh lỗi mới.
7. Thử client không gửi request line, upload chậm, upload lớn và keep-alive idle trong môi trường kiểm thử.
8. Theo dõi access log, connector metrics, thread usage và proxy log.
9. So sánh tỷ lệ timeout, số kết nối, latency và lỗi trước/sau thay đổi.
10. Ghi lại giá trị mới cùng lý do, phạm vi ảnh hưởng và cách rollback.

Không nên thử nghiệm slow client hoặc tải lớn trên production nếu chưa có kế hoạch kiểm soát lưu lượng và ảnh hưởng tài nguyên.

## 13. Ghi nhớ

Hãy gắn mỗi timeout với đúng giai đoạn:

- **connectionTimeout:** chờ dữ liệu request ban đầu sau khi Tomcat accept kết nối.
- **connectionUploadTimeout:** khoảng chờ đọc dữ liệu upload khi cấu hình cho phép dùng timeout riêng.
- **keepAliveTimeout:** chờ request tiếp theo sau khi response trước đã hoàn tất.
- **maxKeepAliveRequests:** giới hạn số request trên một kết nối persistent.
- **asyncTimeout:** thời gian chờ mặc định cho request Servlet asynchronous.
- **Application, proxy và client timeout:** giới hạn ở những lớp khác của đường đi.

connectionTimeout không phải deadline tổng của request và cũng không phải TCP connect timeout ở phía client. Khi phân biệt được thời gian chờ dữ liệu với thời gian xử lý ứng dụng, người vận hành có thể chọn giá trị phù hợp cho API, upload, keep-alive và asynchronous request, đồng thời khoanh vùng lỗi timeout theo đúng thành phần gây ra.

