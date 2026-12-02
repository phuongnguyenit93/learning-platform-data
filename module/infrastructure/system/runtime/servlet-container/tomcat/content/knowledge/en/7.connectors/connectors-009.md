# HTTP/2, ALPN và lựa chọn nâng cấp giao thức

HTTP/2 là phiên bản HTTP cải tiến cách truyền dữ liệu giữa client và server. Giao thức này dùng framing nhị phân, multiplex nhiều request/response trên cùng một kết nối và nén header bằng HPACK. Với HTTPS, client và server thường thương lượng HTTP/2 ngay trong TLS handshake thông qua ALPN (Application-Layer Protocol Negotiation). Khi dùng Apache Tomcat, HTTP/2 được cấu hình trên HTTP Connector bằng một UpgradeProtocol; ứng dụng Servlet tiếp tục nhận request qua API quen thuộc mà không phải tự xử lý HTTP/2 frame.

Nâng cấp giao thức cần được đánh giá ở cả hai đầu kết nối. Một trình duyệt có thể nói chuyện HTTP/2 với reverse proxy, trong khi proxy vẫn chuyển tiếp HTTP/1.1 đến Tomcat. Nếu TLS kết thúc tại Tomcat, cấu hình ALPN và HTTP/2 phải hoạt động trên Connector của Tomcat. Hiểu rõ hai trường hợp này giúp kiểm chứng đúng nơi, tránh nhầm rằng chỉ bật HTTP/2 ở một tầng là toàn bộ đường đi đã dùng HTTP/2.

Bài viết thuộc chương Connector của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Nội dung kết nối cấu hình Connector với TLS, proxy, hiệu năng, logging và xử lý sự cố production.

## 1. HTTP/1.1 và vấn đề HTTP/2 giải quyết

HTTP/1.1 là giao thức dạng văn bản. Một kết nối có thể được tái sử dụng qua keep-alive, nhưng mô hình truyền request/response truyền thống và cách trình duyệt quản lý kết nối thường khiến client mở nhiều kết nối song song tới cùng origin. Khi có nhiều tài nguyên nhỏ, việc thiết lập và quản lý nhiều kết nối tạo thêm chi phí TCP, TLS và header lặp lại.

HTTP/2 thay đổi cách biểu diễn và ghép các thông điệp:

- **Binary framing:** dữ liệu được chia thành frame có cấu trúc nhị phân thay vì chỉ là dòng văn bản HTTP/1.1.
- **Multiplexing:** nhiều stream độc lập có thể cùng truyền trên một kết nối TCP.
- **HPACK:** header được nén và tham chiếu bảng trạng thái để giảm dữ liệu header lặp lại.
- **Flow control:** giới hạn lượng dữ liệu đang truyền để bên nhận có thể điều tiết tốc độ.
- **Stream lifecycle:** mỗi request/response được biểu diễn bằng stream với các frame tương ứng.

HTTP/2 không thay đổi ý nghĩa của HTTP method, status code, URI hay header nghiệp vụ. Servlet application vẫn xử lý request/response theo mô hình Servlet. Tomcat chịu trách nhiệm chuyển frame của HTTP/2 thành đối tượng request/response nội bộ.

### 1.1. Multiplexing không có nghĩa là vô hạn request song song

HTTP/2 cho phép nhiều stream cùng tồn tại trên một kết nối. Điều đó loại bỏ giới hạn kiểu một request đang chờ có thể giữ các request HTTP khác phía sau trên cùng kết nối ở tầng giao thức HTTP/1.1. Tuy nhiên, ứng dụng vẫn bị giới hạn bởi:

- Số stream đồng thời được cho phép.
- Thread hoặc executor dùng để xử lý request.
- CPU, heap, direct memory và băng thông.
- Kết nối đến database, cache và dịch vụ bên ngoài.
- Giới hạn của reverse proxy, load balancer và client.

Multiplexing cũng không loại bỏ hoàn toàn head-of-line blocking ở tầng truyền tải: HTTP/2 vẫn chạy trên TCP, nên mất một TCP segment có thể làm chậm dữ liệu của nhiều stream trên cùng kết nối cho đến khi segment được truyền lại. HTTP/2 vì vậy không bảo đảm mọi workload sẽ nhanh hơn; cần đo trên đường đi thực tế.

### 1.2. HTTP/2 không bắt buộc thay đổi code Servlet

Một request HTTP/2 vẫn được ánh xạ thành request mà Servlet container xử lý. Servlet, Filter, Listener, authentication, session và mapping URL vẫn hoạt động theo mô hình web application. Ứng dụng không tự đọc HEADERS frame, DATA frame hay HPACK.

Điểm khác biệt mà ứng dụng có thể quan sát là giao thức request, số lượng request đồng thời và đặc điểm kết nối. Không nên giả định một HTTP/2 connection tương ứng với một thread ứng dụng hoặc một request duy nhất.

## 2. ALPN là gì và nó hoạt động ở đâu?

ALPN là phần mở rộng của TLS cho phép client thông báo các giao thức ứng dụng mà nó hỗ trợ trong quá trình handshake. Server chọn một giao thức chung, sau đó hai bên dùng giao thức đã thương lượng trên kết nối TLS đó.

Ví dụ, trình duyệt có thể quảng bá:

~~~text
h2
http/1.1
~~~

Nếu server chọn h2, dữ liệu ứng dụng sau TLS sẽ dùng HTTP/2. Nếu server chọn http/1.1, client tiếp tục HTTP/1.1. ALPN diễn ra trước khi trao đổi HTTP request thông thường; nó không phải một HTTP request header và cũng không phải nội dung của HTTP Upgrade.

### 2.1. Phân biệt ALPN và HTTP Upgrade

Hai cơ chế này thường bị gọi lẫn vì Tomcat cấu hình HTTP/2 thông qua thành phần có tên UpgradeProtocol.

| Cơ chế | Thời điểm | Mục đích |
|---|---|---|
| ALPN | Trong TLS handshake | Thương lượng giao thức ứng dụng, ví dụ h2 hoặc http/1.1 |
| HTTP/1.1 Upgrade | Sau khi đã có kết nối HTTP/1.1 | Đề nghị chuyển kết nối đang dùng HTTP/1.1 sang giao thức khác, ví dụ h2c hoặc WebSocket |

Với HTTPS, trình duyệt hiện đại thường dùng ALPN để thương lượng h2. Với HTTP không mã hóa, HTTP/2 có thể dùng cơ chế h2c (HTTP/2 cleartext) và thủ tục upgrade/prior knowledge tùy client và server. Không nên dùng h2c làm giả định cho traffic trình duyệt public; HTTP/2 của trình duyệt thông thường được triển khai trên TLS.

### 2.2. ALPN được thương lượng theo từng kết nối TLS

Nếu trình duyệt kết nối HTTPS đến reverse proxy, ALPN được thương lượng giữa trình duyệt và proxy. Nếu proxy mở một kết nối TLS riêng đến Tomcat, kết nối thứ hai có một lần thương lượng ALPN khác. Hai kết nối không tự động dùng cùng giao thức.

Do đó, khi kiểm tra HTTP/2, phải xác định rõ đang kiểm tra:

1. Client đến reverse proxy/load balancer.
2. Reverse proxy/load balancer đến Tomcat.
3. Client kết nối trực tiếp đến Tomcat.

## 3. HTTP/2 trên Apache Tomcat

Tomcat hỗ trợ HTTP/2 thông qua protocol handler HTTP/1.1 cùng thành phần Http2Protocol. Cấu hình này gắn với một Connector cụ thể; thêm HTTP/2 vào một Connector không tự bật giao thức cho mọi Connector khác trong cùng Server.

Với Tomcat 10.1, một Connector HTTPS dùng NIO có thể được cấu hình như sau:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    maxThreads="200">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol"
        maxConcurrentStreams="100" />

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/keys/site.p12"
            certificateKeystorePassword="INJECT_SECRET_AT_RUNTIME"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đây là ví dụ cấu trúc để minh họa vị trí của UpgradeProtocol. Hãy dùng đường dẫn chứng thư, kiểu certificate, mật khẩu và thuộc tính phù hợp với môi trường. Không commit password thật vào server.xml hoặc repository. Cơ chế cấp secret phải được thống nhất với service manager, container secret hoặc property source mà hệ thống sử dụng.

Các điểm quan trọng:

- Connector vẫn dùng protocol handler HTTP/1.1 như Http11NioProtocol.
- Thuộc tính SSLEnabled bật TLS trên Connector.
- UpgradeProtocol đăng ký hỗ trợ HTTP/2 cho Connector đó.
- SSLHostConfig chứa cấu hình chứng thư và giao thức TLS.
- ALPN được dùng để chọn h2 khi client và TLS implementation hỗ trợ.
- maxConcurrentStreams giới hạn số stream đồng thời mà server chấp nhận trên một kết nối HTTP/2; giá trị cần được cân chỉnh theo tải.

Có thể dùng NIO2 protocol handler nếu môi trường đã chọn NIO2 và đã kiểm tra tương thích. Việc chuyển từ NIO sang NIO2 không tự tạo ra lợi ích hiệu năng; cần đo trước khi đổi.

### 3.1. Cấu hình TLS là điều kiện quan trọng

HTTP/2 qua TLS cần TLS stack hỗ trợ ALPN. Với các nhánh Tomcat mới, phiên bản JDK tối thiểu được hỗ trợ có sẵn API ALPN qua JSSE. Các nhánh cũ hơn có thể có yêu cầu khác tùy JDK và Tomcat Native/OpenSSL. Luôn kiểm tra hướng dẫn HTTP/2 và TLS của đúng nhánh Tomcat đang chạy.

Trong môi trường production:

- Dùng TLS 1.2 hoặc TLS 1.3 theo chính sách và khả năng client.
- Cài certificate chain hợp lệ, tên miền khớp và thời hạn còn hiệu lực.
- Chỉ cho phép cipher suite phù hợp với HTTP/2 và client mục tiêu.
- Cập nhật JDK, Tomcat và TLS provider để nhận bản vá bảo mật.
- Kiểm tra SNI nếu một Connector phục vụ nhiều hostname.

Không coi việc mở được cổng 8443 là bằng chứng ALPN đã chọn h2. TLS handshake có thể thành công nhưng giao thức được chọn vẫn là http/1.1.

### 3.2. Cấu hình HTTP/2 cleartext (h2c)

Một HTTP Connector không TLS cũng có thể được cấu hình hỗ trợ HTTP/2 cleartext nếu client và phiên bản Tomcat hỗ trợ cách kết nối tương ứng:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol">
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Với h2c, client có thể sử dụng HTTP/1.1 Upgrade hoặc cơ chế prior knowledge tùy công cụ và cấu hình. Cần kiểm thử đúng phương thức mà client/proxy sử dụng. Không bật h2c trên mạng công khai nếu không có yêu cầu rõ ràng; backend nội bộ vẫn cần giới hạn mạng và xác thực phù hợp.

## 4. Chọn nơi kết thúc TLS và HTTP/2

Một quyết định kiến trúc quan trọng là TLS kết thúc tại Tomcat hay tại reverse proxy/load balancer.

### 4.1. Client kết nối HTTPS trực tiếp đến Tomcat

~~~text
Browser
   |
   | TLS handshake + ALPN: h2
   v
Tomcat HTTPS Connector
   |
   v
Http2Protocol -> Engine -> Host -> Context -> Servlet
~~~

Trong mô hình này, Tomcat trực tiếp trình certificate và thương lượng ALPN với client. HTTP/2 được xử lý trên Connector HTTPS đã cấu hình UpgradeProtocol. Đây là mô hình dễ xác định nơi kiểm tra protocol, nhưng Tomcat phải trực tiếp đảm nhiệm chứng thư, TLS policy, kết nối Internet, giới hạn traffic và bảo vệ endpoint.

### 4.2. TLS kết thúc tại reverse proxy

~~~text
Browser
   |
   | TLS + ALPN: h2
   v
Reverse proxy / Load balancer
   |
   | HTTP/1.1 hoặc TLS riêng đến backend
   v
Tomcat Connector
   |
   v
Engine -> Host -> Context -> Servlet
~~~

Trong mô hình này, trình duyệt có thể sử dụng HTTP/2 đến proxy, nhưng proxy chuyển tiếp HTTP/1.1 đến Tomcat. Đây là kiến trúc phổ biến và hoàn toàn hợp lệ. Không cần bật HTTP/2 ở backend nếu proxy đã xử lý giao thức phía client và backend HTTP/1.1 đáp ứng yêu cầu.

Nếu muốn proxy dùng HTTP/2 đến Tomcat, phải xác nhận proxy hỗ trợ giao thức upstream đó, thiết lập TLS/h2 hoặc h2c phù hợp, và cấu hình Connector Tomcat tương ứng. ALPN trên kết nối client-proxy không chứng minh kết nối proxy-Tomcat cũng là HTTP/2.

Khi TLS kết thúc ở proxy, cần cấu hình đúng forwarded headers và chỉ tin header từ proxy đáng tin cậy. Ứng dụng phải hiểu scheme gốc, host và địa chỉ client theo topology thực tế. Không để client Internet tự gửi header giả mạo rồi Tomcat coi đó là thông tin proxy đáng tin.

## 5. Lợi ích và giới hạn khi nâng cấp HTTP/2

| Khía cạnh | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Dạng văn bản | Binary frames |
| Multiplexing | Không multiplex nhiều stream độc lập theo mô hình HTTP/2 | Nhiều stream trên một kết nối |
| Header | Lặp lại nhiều dữ liệu header | HPACK nén header |
| Kết nối | Client thường mở nhiều kết nối song song | Có thể tái sử dụng ít kết nối hơn |
| Flow control | Không có flow control theo stream của HTTP/2 | Có flow control ở stream và connection |
| Servlet application | Request/response Servlet | Vẫn là request/response Servlet |

Lợi ích thường thấy:

- Giảm số lượng TCP/TLS connection khi tải nhiều tài nguyên.
- Giảm overhead của header lặp lại.
- Cho phép nhiều request cùng tiến triển trên một kết nối.
- Có thể giảm độ trễ khi tải nhiều tài nguyên nhỏ.

Giới hạn cần hiểu:

- HTTP/2 không làm database nhanh hơn hoặc tự tăng số thread xử lý.
- Một connection HTTP/2 có thể mang nhiều stream, nên một client tạo tải đồng thời đáng kể.
- Flow control và giới hạn stream cần được cấu hình phù hợp.
- TCP packet loss vẫn có thể ảnh hưởng nhiều stream trên cùng connection.
- Reverse proxy, WAF, CDN hoặc load balancer có thể chuyển giao thức giữa các chặng.
- Workload ít request hoặc bị giới hạn ở backend có thể không cải thiện rõ rệt.

Không nên tuyên bố hiệu năng tăng một tỷ lệ cố định chỉ từ việc bật HTTP/2. Hãy đo latency percentile, throughput, CPU, memory, số connection, số stream, lỗi reset và tải database trước/sau thay đổi.

## 6. Các giới hạn và tham số cần cân nhắc

HTTP/2 thay đổi số lượng request có thể cùng tồn tại trên một kết nối. Vì vậy, các giới hạn của Connector và Http2Protocol cần được xem xét cùng với thread pool và connection pool.

| Tham số/nhóm giới hạn | Vai trò | Điều cần đánh giá |
|---|---|---|
| maxConcurrentStreams | Giới hạn stream đồng thời trên một connection | Client có thể gửi nhiều request; đặt giới hạn phù hợp tài nguyên |
| maxConnections | Giới hạn connection của Connector | Một connection có thể chứa nhiều stream; không so trực tiếp với số request |
| maxThreads / Executor | Luồng thực thi request | Multiplexing không làm thread pool vô hạn |
| Header size/count | Giới hạn header đầu vào | Tránh header quá lớn hoặc quá nhiều |
| Connection/stream timeout | Giới hạn thời gian đọc/ghi và giữ kết nối | Tránh giữ tài nguyên vô hạn khi client chậm |
| Flow-control window | Điều tiết lượng dữ liệu đang truyền | Cân bằng throughput, memory và client chậm |
| TLS settings | Bảo vệ kết nối và cho phép ALPN | Protocol/cipher/certificate tương thích client |

Các thuộc tính cụ thể và giá trị mặc định phụ thuộc phiên bản Tomcat. Đừng sao chép một giá trị maxConcurrentStreams hoặc timeout từ blog mà không đọc tài liệu của nhánh đang triển khai.

### 6.1. maxConcurrentStreams không phải maxThreads

maxConcurrentStreams giới hạn số stream mà peer có thể duy trì đồng thời trên một HTTP/2 connection. maxThreads giới hạn luồng xử lý của Connector/executor. Hai giới hạn này tác động lên hai tầng khác nhau.

Ví dụ, một client có thể mở một connection với nhiều stream. Nếu ứng dụng cần database cho mọi request nhưng pool chỉ có 20 connection, tăng maxConcurrentStreams lên vài trăm không làm database phục vụ nhanh hơn. Request có thể chờ pool lâu hơn, làm tăng latency và timeout.

Khi tuning, xem đồng thời:

- Số client và connection HTTP/2.
- Stream đồng thời trung bình và peak.
- Thread đang bận, request queue và executor.
- Connection pool database và thời gian chờ.
- Heap, direct memory, CPU và network.

### 6.2. Giới hạn header và request

HTTP/2 dùng HPACK để nén header nhưng server vẫn phải giải nén và kiểm tra dữ liệu. Giới hạn header count/size vẫn cần được đặt để bảo vệ tài nguyên. Không nới giới hạn chỉ để một request bất thường vượt qua; hãy xác định ứng dụng có gửi header hợp lý hay không.

Request body lớn, upload chậm và stream mở lâu cũng cần timeout và giới hạn ở proxy/Connector. Bảo vệ nhiều tầng giúp tránh việc một client tiêu thụ tài nguyên quá lâu.

## 7. Kiểm chứng HTTP/2 đã được thương lượng

Kiểm tra phải đi qua đúng đường kết nối mà người dùng thực sự sử dụng. Nếu có reverse proxy, kiểm tra hostname public để biết giao thức giữa browser và proxy; muốn kiểm tra backend thì gọi trực tiếp backend trong môi trường quản trị.

### 7.1. Kiểm tra curl có hỗ trợ HTTP/2

~~~bash
curl --version
~~~

Trong phần Features hoặc Protocols, xác nhận bản curl được build có hỗ trợ HTTP/2. Nếu không có, dùng một client khác có hỗ trợ hoặc cài bản curl phù hợp.

### 7.2. Thử HTTPS với HTTP/2

~~~bash
curl -v --http2 https://app.example.test/health
~~~

Trong verbose output, tìm thông tin ALPN client đề xuất và server chấp nhận. Khi thương lượng thành công, curl thường hiển thị thông tin tương tự:

~~~text
ALPN: server accepted h2
using HTTP/2
< HTTP/2 200
~~~

Thông báo chính xác có thể khác theo phiên bản curl. Nếu curl fallback sang HTTP/1.1, kiểm tra ALPN và cấu hình server/proxy. Dùng --http1.1 để xác nhận đường tương thích HTTP/1.1 vẫn hoạt động:

~~~bash
curl -v --http1.1 https://app.example.test/health
~~~

### 7.3. Kiểm tra ALPN bằng OpenSSL

~~~bash
openssl s_client -connect app.example.test:8443 -servername app.example.test -alpn h2 -tls1_2
~~~

Trong kết quả, tìm dòng ALPN protocol: h2. Nếu không có giao thức được chọn, cần kiểm tra TLS endpoint, cấu hình UpgradeProtocol và khả năng ALPN của TLS provider. Dùng hostname thật với SNI để server chọn đúng SSLHostConfig/certificate.

### 7.4. Kiểm tra trong browser và access log

Trong Developer Tools của trình duyệt, mở Network và bật cột Protocol nếu trình duyệt hỗ trợ. Request dùng HTTP/2 thường hiển thị h2. Nếu request đi qua CDN/proxy, kết quả này phản ánh giao thức phía browser đến edge.

Tomcat AccessLogValve có thể ghi protocol của request bằng pattern token phù hợp, thường là %H. Khi thêm trường này vào log, có thể phân biệt request HTTP/1.1 và HTTP/2 đến Tomcat. Kiểm tra format của AccessLogValve trong tài liệu đúng phiên bản.

## 8. Các lỗi thường gặp khi bật HTTP/2

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HTTPS hoạt động nhưng curl dùng HTTP/1.1 | ALPN không chọn h2 hoặc Connector chưa đăng ký HTTP/2 | Kiểm tra UpgradeProtocol, ALPN output và TLS provider |
| Không có dòng ALPN protocol | Client không gửi ALPN, server không hỗ trợ hoặc TLS kết thúc ở tầng khác | Kiểm tra curl/OpenSSL, proxy topology và JDK/native TLS |
| TLS handshake thất bại | Certificate, SNI, protocol hoặc cipher không phù hợp | Kiểm tra SSLHostConfig và TLS handshake độc lập với HTTP/2 |
| Tomcat không khởi tạo Connector | Sai cấu hình UpgradeProtocol hoặc cấu hình TLS | Đọc Catalina log ở thời điểm startup |
| Browser dùng h2 nhưng backend access log ghi HTTP/1.1 | Reverse proxy kết thúc HTTP/2 và dùng HTTP/1.1 upstream | Kiểm tra giao thức từng chặng; đây có thể là thiết kế bình thường |
| Request HTTP/2 bị reset hoặc GOAWAY | Connection đóng, stream limit, timeout, proxy hoặc lỗi giao thức | Đối chiếu client, proxy và Tomcat log; kiểm tra giới hạn |
| HTTP/2 có latency cao hơn dự kiến | Backend/thread/database bị giới hạn hoặc tuning không phù hợp | Đo stream, executor, pool, CPU, memory và network |
| Chỉ một hostname không thương lượng h2 | SNI/SSLHostConfig hoặc proxy virtual host khác nhau | Kiểm tra hostname, certificate và cấu hình TLS theo host |

### 8.1. Cấu hình UpgradeProtocol nhưng không thấy h2

Kiểm tra các điểm sau:

1. UpgradeProtocol được đặt bên trong đúng Connector.
2. Connector có bật SSLEnabled nếu muốn HTTP/2 qua HTTPS.
3. Connector đang bind đúng cổng mà client gọi.
4. TLS provider và JDK hỗ trợ ALPN.
5. Reverse proxy có thể đang kết thúc TLS trước Tomcat.
6. Client thực sự hỗ trợ HTTP/2 và gửi ALPN.

Nếu proxy kết thúc TLS, việc kiểm tra trực tiếp Tomcat bằng URL public không cho biết giao thức backend. Dùng proxy log hoặc kiểm tra backend từ mạng quản trị.

### 8.2. HTTP/2 hoạt động nhưng ứng dụng trả 500

Khi ALPN chọn h2 thành công, điều đó chỉ chứng minh thương lượng giao thức và kết nối đã đi vào HTTP/2. Lỗi 500 vẫn có thể do servlet, filter, framework, database hoặc logic nghiệp vụ. Đọc application log và access log như với HTTP/1.1; không quy mọi lỗi sau khi bật HTTP/2 cho bản thân giao thức.

## 9. Lộ trình nâng cấp giao thức trong production

Không nên bật HTTP/2 đồng thời với nhiều thay đổi khác như nâng JDK, thay TLS certificate, chuyển NIO sang NIO2 và nâng cấp framework. Tách thay đổi giúp xác định nguyên nhân nếu phát sinh lỗi.

Một lộ trình triển khai có kiểm soát:

1. **Xác định topology:** ghi rõ TLS kết thúc ở CDN, load balancer, reverse proxy hay Tomcat; xác định giao thức từng chặng.
2. **Kiểm tra tương thích:** đối chiếu phiên bản Tomcat, JDK, TLS provider, proxy, WAF, client và chính sách TLS.
3. **Chuẩn bị Connector:** thêm UpgradeProtocol vào đúng Connector, cấu hình certificate/TLS và giới hạn HTTP/2 cần thiết.
4. **Kiểm tra staging:** dùng curl/OpenSSL/browser xác nhận ALPN, h2, fallback HTTP/1.1 và endpoint nghiệp vụ.
5. **Đo tải:** so sánh latency percentile, throughput, connection, stream, thread, database pool, CPU và memory.
6. **Triển khai canary:** bật trên một nhóm instance hoặc một hostname thử nghiệm nếu kiến trúc hỗ trợ.
7. **Theo dõi:** quan sát lỗi TLS, reset stream, GOAWAY, timeout, 4xx/5xx và log proxy.
8. **Mở rộng hoặc rollback:** chỉ tăng phạm vi khi kết quả đạt; giữ cấu hình HTTP/1.1 có thể dùng làm đường fallback theo kiến trúc.

Khi rollback, cần biết thay đổi nằm ở proxy hay Tomcat. Nếu chỉ tắt HTTP/2 trên proxy, Tomcat có thể vẫn hỗ trợ h2 cho client nội bộ. Nếu gỡ UpgradeProtocol khỏi Connector, tất cả client đến Connector đó sẽ không còn thương lượng HTTP/2.

## 10. Bảo mật và vận hành

HTTP/2 có thể cho phép một client gửi nhiều stream đồng thời trên một connection. Vì vậy, cấu hình bảo mật cần xem xét cả connection lẫn stream:

- Giữ Tomcat, JDK, TLS provider, reverse proxy và WAF ở phiên bản đã nhận bản vá bảo mật.
- Giới hạn số stream đồng thời, connection, header size/count và request body theo nhu cầu.
- Đặt timeout đọc/ghi và timeout upstream để tránh kết nối chậm giữ tài nguyên vô hạn.
- Dùng TLS hiện đại, certificate hợp lệ và ALPN được kiểm chứng.
- Giới hạn cổng backend ở mạng tin cậy; không phơi cổng quản trị hoặc Connector nội bộ.
- Theo dõi tỷ lệ reset, GOAWAY, timeout, lỗi TLS và mức sử dụng thread/memory.
- Bảo vệ log khỏi secret, cookie, authorization header và dữ liệu cá nhân.

HTTP/2 không thay thế xác thực, phân quyền, CSRF protection hay kiểm tra đầu vào của ứng dụng. Giao thức mới cũng không làm cho một endpoint nhạy cảm an toàn hơn nếu endpoint đó vốn thiếu kiểm soát truy cập.

## 11. Chọn cấu hình theo tình huống

| Tình huống | Lựa chọn phù hợp để đánh giá |
|---|---|
| Tomcat trực tiếp phục vụ HTTPS cho client | Bật Http2Protocol trên HTTPS Connector, xác minh ALPN tại Tomcat |
| CDN hoặc reverse proxy kết thúc TLS | Kiểm tra HTTP/2 ở edge; backend HTTP/1.1 thường đã đủ |
| Proxy cần dùng HTTP/2 đến Tomcat | Xác nhận upstream h2/h2c được hỗ trợ và cấu hình cả hai đầu |
| Backend nội bộ cần h2c | Chỉ bật trên mạng nội bộ, xác minh client upgrade/prior knowledge |
| Ứng dụng bị giới hạn bởi database | Đo pool và latency trước; HTTP/2 không giải quyết bottleneck database |
| Một số client cũ chỉ hỗ trợ HTTP/1.1 | Duy trì fallback phù hợp và kiểm thử tương thích |

Không phải mọi hệ thống đều cần HTTP/2 end-to-end. Mục tiêu là cải thiện trải nghiệm và hiệu quả ở chặng có lợi ích đo được, đồng thời giữ khả năng tương thích với các client và hạ tầng hiện hữu.

## 12. Checklist trước khi bật HTTP/2

- [ ] Đã xác định TLS kết thúc tại Tomcat hay proxy/load balancer.
- [ ] Đã xác định giao thức trên từng chặng client-edge và edge-backend.
- [ ] Nhánh Tomcat, JDK và TLS provider hỗ trợ ALPN theo tài liệu phiên bản.
- [ ] Đã cấu hình Http2Protocol bên trong đúng Connector.
- [ ] Certificate, SNI, TLS protocol và cipher suite đã được kiểm chứng.
- [ ] Đã xác nhận client thương lượng ALPN h2 bằng curl hoặc OpenSSL.
- [ ] Đã kiểm tra fallback HTTP/1.1.
- [ ] Đã kiểm tra đúng context path và endpoint nghiệp vụ.
- [ ] maxConcurrentStreams, connection, thread/executor, timeout và header limits phù hợp tải.
- [ ] Đã kiểm thử qua reverse proxy/WAF/CDN thực tế.
- [ ] Có dashboard/log để theo dõi protocol, latency, reset, GOAWAY và lỗi.
- [ ] Có phương án canary và rollback rõ ràng.

## 13. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - HTTP/2 How-To](https://tomcat.apache.org/tomcat-10.1-doc/http2.html): cách cấu hình HTTP/2, ALPN và h2c trong Tomcat.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): cấu hình Connector và protocol handler.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): cấu hình TLS, certificate và connector bảo mật.
- [RFC 7301 - TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): đặc tả ALPN trong TLS.
- [RFC 9113 - HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): framing, stream, multiplexing và các yêu cầu HTTP/2 hiện hành.

Các ví dụ cấu hình dùng Tomcat 10.1 làm mốc. Thuộc tính, giá trị mặc định và yêu cầu TLS có thể khác giữa các nhánh Tomcat và JDK; đối chiếu tài liệu đúng phiên bản trước khi triển khai.

HTTP/2 là nâng cấp ở tầng giao thức truyền tải HTTP, còn ứng dụng Servlet tiếp tục xử lý request/response như trước. Trong Tomcat, cần đăng ký Http2Protocol trên đúng Connector và bảo đảm TLS stack thương lượng ALPN khi dùng HTTPS. Trước khi triển khai, hãy xác định giao thức ở từng chặng, đo giới hạn stream/thread/dependency và xác minh bằng công cụ client. Cách tiếp cận này giúp chọn đúng nơi bật HTTP/2, giữ fallback tương thích và vận hành giao thức mới một cách có kiểm soát.
