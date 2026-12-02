# Connector và bộ xử lý giao thức của Coyote

Trong Apache Tomcat, **Connector** là điểm tiếp nhận kết nối từ client và chuyển dữ liệu giao thức thành request/response mà container có thể xử lý. Phần lớn công việc mạng và HTTP được thực hiện bởi tầng **Coyote**. Coyote quản lý endpoint, socket, bộ xử lý giao thức và kết nối với Catalina thông qua một adapter. Catalina sau đó định tuyến request qua Engine, Host, Context và pipeline của ứng dụng web.

Hiểu ranh giới giữa Connector, Coyote và Catalina giúp bạn đọc đúng cấu hình `server.xml`, giải thích được một request đi qua Tomcat như thế nào, và khoanh vùng sự cố ở tầng mạng, giao thức, thread pool hay ứng dụng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò của Connector, ProtocolHandler, Endpoint, Processor, Adapter và Catalina.
- Mô tả đường đi của một kết nối TCP và một HTTP request trong Tomcat.
- Giải thích cách NIO Endpoint dùng Acceptor, Poller và Executor để phục vụ nhiều kết nối.
- Đọc các thuộc tính quan trọng như `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout` và `keepAliveTimeout`.
- Nhận biết sự khác nhau giữa HTTP/1.1, HTTP/2 và các giao thức được nâng cấp trên cùng connector.
- Dùng log, JMX và số liệu hệ điều hành để tìm điểm nghẽn của connector.

## 1. Connector, Coyote và Catalina có vai trò gì?

Tomcat có thể được nhìn thành hai vùng lớn: tầng kết nối/giao thức ở phía trước và servlet container ở phía sau. Connector là thành phần cấu hình tại ranh giới giữa hai vùng này.

| Thành phần | Vai trò | Ví dụ hoặc tên lớp |
|---|---|---|
| Connector | Cấu hình một điểm tiếp nhận kết nối và kết nối tầng giao thức với container | `org.apache.catalina.connector.Connector` |
| ProtocolHandler | Điều phối cách giao thức được khởi tạo, chạy và dừng | `org.apache.coyote.ProtocolHandler` |
| Endpoint | Quản lý socket và cơ chế I/O của transport | NIO Endpoint, NIO2 Endpoint |
| Processor | Phân tích và xử lý dữ liệu theo giao thức cụ thể | `Http11Processor` |
| Coyote Request/Response | Biểu diễn request và response ở tầng giao thức nội bộ | `org.apache.coyote.Request`, `Response` |
| Adapter | Chuyển request/response Coyote sang đối tượng mà Catalina sử dụng | `CoyoteAdapter` |
| Catalina | Định tuyến và thực thi pipeline của container, filter và servlet | Engine, Host, Context, Wrapper |

Một Connector thường có một ProtocolHandler. ProtocolHandler sử dụng Endpoint để nhận và theo dõi kết nối; khi dữ liệu sẵn sàng, một Processor xử lý byte theo giao thức. Sau khi tạo được request, Coyote gọi Adapter để đưa request vào Catalina.

```text
Client
  |
  | TCP socket (và TLS nếu có)
  v
Connector (cấu hình cổng, giao thức, giới hạn)
  |
  v
ProtocolHandler
  |
  +--> Endpoint: accept socket, theo dõi I/O
          |
          | sự kiện socket được dispatch
          v
       Processor: phân tích HTTP / xử lý stream
          |
          v
       Coyote Request / Response
  |
  v
Adapter (CoyoteAdapter)
  |
  v
Catalina: Engine -> Host -> Context -> Wrapper
  |
  v
Filter -> Servlet -> ứng dụng
  |
  v
Response đi ngược qua Adapter và Coyote tới socket
```

Sơ đồ mô tả các ranh giới chính. Chi tiết dispatch socket, số lượng Processor và cách tái sử dụng đối tượng nội bộ phụ thuộc phiên bản Tomcat và loại ProtocolHandler.

### 1.1. Connector không phải là một thread hay một socket

Một Connector là đối tượng cấu hình và điều phối. Nó không tương đương với một thread phục vụ request, cũng không tương đương với một kết nối TCP duy nhất. Một Connector có thể quản lý rất nhiều kết nối đồng thời thông qua Endpoint và Executor.

Một Tomcat Service có thể có nhiều Connector, ví dụ một connector HTTP nội bộ và một connector HTTPS công khai. Các connector này có thể dùng chung Engine/Host/Context ở phía Catalina nhưng có cổng, TLS, timeout và giới hạn tài nguyên khác nhau.

## 2. Vòng đời của Connector và ProtocolHandler

Khi Tomcat khởi động, cấu hình `server.xml` được đọc và các thành phần trong Server/Service được tạo. Connector tạo hoặc nhận ProtocolHandler tương ứng với thuộc tính `protocol`. Trong vòng đời của container, Connector gọi các thao tác khởi tạo và khởi chạy ProtocolHandler; khi Tomcat dừng, connector ngừng nhận kết nối mới và giải phóng tài nguyên.

Các bước khái quát:

1. **Khởi tạo cấu hình:** Tomcat tạo Connector và gắn Adapter kết nối Coyote với Catalina.
2. **Khởi tạo giao thức:** ProtocolHandler tạo hoặc cấu hình Endpoint, connection handler, processor cache và các thành phần liên quan.
3. **Mở endpoint:** Endpoint mở server socket tại địa chỉ và cổng được cấu hình.
4. **Nhận kết nối:** Acceptor nhận kết nối mới; Endpoint đăng ký hoặc đưa socket vào cơ chế xử lý I/O.
5. **Xử lý request:** Processor đọc dữ liệu, phân tích giao thức, tạo Coyote Request/Response và gọi Adapter.
6. **Dừng:** ProtocolHandler dừng acceptor/poller hoặc cơ chế I/O tương ứng, đóng kết nối theo quy trình shutdown và giải phóng thread/tài nguyên.

Các thao tác lifecycle thực tế còn có trạng thái lỗi. Ví dụ, nếu cổng đã được tiến trình khác sử dụng hoặc địa chỉ bind không hợp lệ, Endpoint có thể không khởi động được và Connector không phục vụ được request. Vì vậy, log startup là nơi đầu tiên cần kiểm tra khi connector không mở cổng.

## 3. ProtocolHandler và Endpoint

### 3.1. ProtocolHandler lựa chọn giao thức

ProtocolHandler xác định cách Tomcat xử lý một giao thức trên một endpoint. Với HTTP/1.1, một implementation phổ biến là `org.apache.coyote.http11.Http11NioProtocol`. ProtocolHandler phối hợp connection handler để gắn trạng thái xử lý với socket và chọn Processor phù hợp.

Thuộc tính `protocol` trong Connector có thể dùng tên giao thức rút gọn như `HTTP/1.1` hoặc tên lớp ProtocolHandler tường minh. Dạng rút gọn được ánh xạ theo mặc định của phiên bản Tomcat và runtime đang chạy. Khi cần biết chắc implementation nào được sử dụng, hãy kiểm tra cấu hình hiệu lực, log khởi động và tài liệu đúng phiên bản; không suy ra implementation chỉ từ tên rút gọn.

Các implementation thường gặp trong tài liệu Tomcat gồm:

- **NIO:** dùng Java NIO và selector để theo dõi nhiều socket.
- **NIO2:** dùng Java NIO.2 với cơ chế I/O bất đồng bộ và completion handler.
- **Native/APR:** các lựa chọn native từng được cung cấp qua thư viện Tomcat Native; khả năng, tên implementation và mức hỗ trợ phụ thuộc phiên bản Tomcat, hệ điều hành và thư viện native.

Không nên chọn connector chỉ dựa trên suy nghĩ rằng một tên implementation luôn nhanh hơn tên khác. Hãy kiểm tra khả năng hỗ trợ của phiên bản đang dùng và benchmark trên workload thực tế.

### 3.2. Endpoint quản lý socket

Endpoint là tầng transport. Với NIO Endpoint, các thành phần thường được nhắc tới là:

- **Acceptor:** chấp nhận kết nối TCP mới trên server socket.
- **Poller:** dùng selector theo dõi trạng thái sẵn sàng đọc/ghi của các socket đã đăng ký.
- **SocketProcessor:** đóng gói công việc xử lý một sự kiện socket và chuyển nó tới executor phù hợp.
- **Executor:** cung cấp thread thực thi công việc xử lý kết nối/request.

Acceptor không phân tích HTTP. Nó nhận kết nối ở tầng socket. Poller cũng không thực thi servlet; nó theo dõi sự kiện I/O để biết khi nào socket có thể đọc hoặc ghi. Processor của giao thức mới hiểu request line, header, frame và quy tắc của HTTP.

Với NIO, một thread Poller có thể theo dõi nhiều socket đang chờ I/O. Điều này khác mô hình tạo một thread riêng cho mọi kết nối. Khi dữ liệu sẵn sàng, công việc xử lý được đưa tới executor; một worker thread thực hiện phần công việc cần CPU hoặc tương tác với container. NIO2 có mô hình completion khác, vì vậy tên và chi tiết các thành phần nội bộ không hoàn toàn giống NIO.

### 3.3. TLS nằm ở đâu?

Với HTTPS, TLS được xử lý ở tầng kết nối/socket trước khi byte HTTP đã giải mã được đưa vào bộ phân tích giao thức. Connector cấu hình chứng thư, giao thức TLS và các tham số SSL thông qua cấu hình SSL của Tomcat. Sau khi TLS handshake thành công, dữ liệu HTTP đi tới Processor tương ứng.

Trong HTTPS, ALPN có thể được dùng để thương lượng giao thức ứng dụng, ví dụ `h2` hoặc `http/1.1`. Nếu TLS kết thúc tại reverse proxy, việc thương lượng này xảy ra ở proxy; connector phía Tomcat có thể chỉ nhận một kết nối HTTP nội bộ khác. Khi điều tra, luôn xác định TLS kết thúc tại đâu và giao thức được dùng trên từng chặng.

## 4. Processor xử lý HTTP như thế nào?

Processor là thành phần xử lý dữ liệu theo giao thức cụ thể. Với HTTP/1.1, `Http11Processor` chịu trách nhiệm diễn giải byte thành request và tạo dữ liệu response theo quy tắc HTTP/1.1.

Một lượt xử lý HTTP/1.1 có thể mô tả như sau:

1. Processor đọc request line, ví dụ `GET /orders/42 HTTP/1.1`.
2. Processor phân tích header, kiểm tra cú pháp và xác định cách đọc body nếu request có nội dung.
3. Coyote Request được điền các trường như method, URI, protocol, header và thông tin body.
4. Processor gọi Adapter để chuyển request sang Catalina.
5. Catalina chọn Host/Context/Wrapper và chạy pipeline của ứng dụng.
6. Khi ứng dụng hoàn tất, trạng thái response được chuyển về Coyote Response.
7. Processor mã hóa status line, header và body rồi ghi dữ liệu qua Endpoint.

Đối tượng Coyote Request/Response là biểu diễn nội bộ ở tầng giao thức. Catalina Request/Response là lớp mà ứng dụng Servlet nhìn thấy qua API Servlet. Adapter là ranh giới chuyển đổi giữa hai mô hình này.

### 4.1. Keep-Alive và tái sử dụng kết nối

HTTP/1.1 hỗ trợ persistent connection. Sau khi response hoàn tất, nếu message và cấu hình cho phép giữ kết nối, socket có thể được dùng cho request kế tiếp. Connector không cần tạo một TCP connection mới cho từng request. Connection handler quản lý trạng thái kết nối và Processor có thể được tái sử dụng theo cơ chế nội bộ của Tomcat.

Giữ kết nối giúp giảm chi phí bắt tay TCP/TLS, nhưng socket nhàn rỗi vẫn tiêu thụ tài nguyên. Vì vậy cần điều chỉnh `keepAliveTimeout`, `maxKeepAliveRequests` và giới hạn kết nối phù hợp với kiểu client và tải thực tế.

### 4.2. HTTP/2 có mô hình Processor khác

HTTP/2 không xử lý một connection như chuỗi request/response HTTP/1.1 tuần tự. Một connection HTTP/2 có nhiều stream; frame của các stream có thể xen kẽ. Tomcat cần bộ xử lý HTTP/2 để giải mã frame, quản lý stream và tạo request tương ứng cho Adapter/container khi header đã được phân tích.

HTTP/2 thường được đăng ký trên connector bằng `UpgradeProtocol` và có thể được chọn qua ALPN khi dùng TLS. Vì HTTP/2 và HTTP/1.1 có framing khác nhau, không thể giả định `Http11Processor` trực tiếp phân tích các frame HTTP/2. Khi header của một stream đã đủ để tạo request, bộ xử lý HTTP/2 có thể dispatch request qua Adapter; body tiếp tục được đọc theo cơ chế stream khi ứng dụng tiêu thụ. Số stream đồng thời cũng không đồng nghĩa với số worker thread cố định: mỗi stream tiêu thụ tài nguyên khi được xử lý, còn cách dispatch phụ thuộc triển khai và trạng thái ứng dụng.

### 4.3. Upgrade và WebSocket

HTTP có cơ chế Upgrade cho một số giao thức chuyển tiếp trên kết nối hiện có. WebSocket là ví dụ quen thuộc: client gửi yêu cầu handshake HTTP/1.1 với header Upgrade; khi handshake hợp lệ, kết nối chuyển sang giao thức WebSocket và không tiếp tục được xử lý như chuỗi request HTTP thông thường.

Tomcat có cơ chế đăng ký protocol handler/upgrade protocol để chuyển cách diễn giải dữ liệu của kết nối. Sau khi nâng cấp, dữ liệu đi theo giao thức mới và vòng đời kết nối có thể dài hơn request HTTP thông thường. Vì vậy, khi vận hành WebSocket cần theo dõi số kết nối mở, timeout, giới hạn tài nguyên và cơ chế đóng kết nối.

## 5. Cấu hình Connector trong server.xml

Một cấu hình HTTP/1.1 dùng NIO có thể có dạng:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    redirectPort="8443" />
```

Đây là ví dụ để minh họa các nhóm thuộc tính. Các giá trị cần được kiểm thử và điều chỉnh theo phiên bản Tomcat, số client, tải và năng lực của ứng dụng.

| Thuộc tính | Ý nghĩa vận hành |
|---|---|
| `port` | Cổng TCP mà connector bind để nhận kết nối |
| `protocol` | ProtocolHandler hoặc tên giao thức được ánh xạ tới implementation mặc định |
| `connectionTimeout` | Thời gian chờ ở giai đoạn nhận request ban đầu theo quy tắc connector |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên persistent connection |
| `maxKeepAliveRequests` | Giới hạn số request được phục vụ trên một kết nối keep-alive |
| `maxConnections` | Giới hạn số kết nối mà endpoint quản lý đồng thời |
| `acceptCount` | Kích thước backlog cho các yêu cầu kết nối đang chờ được accept; khi backlog đầy, hành vi từ chối hoặc timeout phụ thuộc hệ điều hành và trạng thái endpoint |
| `redirectPort` | Cổng HTTPS dùng khi ứng dụng yêu cầu chuyển hướng kết nối bảo mật theo cấu hình bảo mật của container |

Không phải thuộc tính nào cũng điều khiển cùng một loại tài nguyên. `maxConnections` giới hạn socket/kết nối; `maxThreads` giới hạn worker thread của executor; `acceptCount` liên quan tới hàng đợi chấp nhận kết nối. Đặt một giá trị lớn cho một thuộc tính không tự động làm tăng năng lực của hai thuộc tính còn lại.

### 5.1. Dùng Executor dùng chung

Khi có nhiều connector hoặc nhiều thành phần cần chia sẻ thread pool, có thể khai báo Executor trong Service rồi tham chiếu nó từ Connector:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatExecutor"
        namePrefix="catalina-exec-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatExecutor"
        maxConnections="10000"
        acceptCount="100" />

    <!-- Engine và các thành phần khác của Service -->
</Service>
```

Khi Connector tham chiếu Executor, các thuộc tính thread pool của Executor là nơi cần xem xét để điều chỉnh số worker. Không nên đồng thời giả định `maxThreads` trên Connector sẽ điều khiển một Executor dùng chung. Hãy đọc log cấu hình và tài liệu phiên bản Tomcat để biết thuộc tính nào có hiệu lực trong cấu hình thực tế.

### 5.2. Đọc đúng ba giới hạn thường bị nhầm

| Giới hạn | Đang giới hạn điều gì? | Khi chạm giới hạn |
|---|---|---|
| `maxThreads` | Số worker thread xử lý công việc đồng thời trong executor của connector | Công việc mới phải chờ worker rảnh hoặc chờ trong hàng đợi nội bộ phù hợp |
| `maxConnections` | Số kết nối đồng thời endpoint quản lý | Kết nối mới có thể phải chờ accept backlog hoặc bị từ chối tùy trạng thái endpoint/hệ điều hành |
| `acceptCount` | Số yêu cầu kết nối tối đa có thể chờ trong backlog của socket lắng nghe | Khi backlog đầy, client có thể gặp timeout hoặc lỗi kết nối tùy hệ điều hành |

Với NIO, một kết nối keep-alive đang nhàn rỗi không nhất thiết giữ một worker thread suốt thời gian chờ. Do đó số kết nối mở có thể lớn hơn số request đang được xử lý đồng thời. Ngược lại, một ứng dụng có request chạy lâu hoặc chờ I/O đồng bộ có thể làm cạn worker dù số kết nối chưa đạt `maxConnections`.

## 6. Từ request đến thread: synchronous và asynchronous

Với Servlet xử lý đồng bộ, một worker thread thực hiện pipeline của request cho tới khi response hoàn tất. Nếu servlet gọi cơ sở dữ liệu hoặc dịch vụ bên ngoài và chờ kết quả, worker thread vẫn bị chiếm trong thời gian chờ đó.

Với Servlet asynchronous, ứng dụng gọi `request.startAsync()` để tạm kết thúc lượt xử lý đồng bộ ban đầu. Container có thể trả worker thread về pool trong lúc ứng dụng chờ sự kiện hoặc kết quả bất đồng bộ. Khi ứng dụng gọi `complete()` hoặc dispatch lại, container tiếp tục hoàn tất response theo vòng đời async. Async giúp giảm việc giữ worker trong thời gian chờ, nhưng không tự biến mã blocking thành non-blocking và không làm biến mất nhu cầu quản lý timeout, callback hay lỗi.

HTTP/2 có thể giữ nhiều stream trên một kết nối, nhưng mỗi request vẫn đi qua cơ chế dispatch và pipeline của container. Đừng đặt giới hạn stream cực cao nếu thread pool, database pool hoặc dịch vụ downstream không đủ khả năng phục vụ lượng công việc đó.

## 7. Ví dụ lần theo một request thực tế

Giả sử trình duyệt gửi `GET /catalog/items/42` tới Tomcat ở cổng 8080:

1. Hệ điều hành hoàn tất việc thiết lập TCP connection với server socket của connector.
2. Acceptor nhận socket mới. Endpoint đăng ký socket vào cơ chế theo dõi I/O.
3. Khi dữ liệu có thể đọc, NIO Poller phát hiện sự kiện và đưa công việc xử lý socket tới executor.
4. ProtocolHandler chọn Processor HTTP/1.1 phù hợp. Processor đọc request line và header, sau đó xây dựng Coyote Request.
5. Processor gọi CoyoteAdapter. Adapter tạo/điền đối tượng request/response phía Catalina và gọi container pipeline.
6. Engine chọn Host theo tên máy chủ; Host chọn Context theo ứng dụng; Context chọn Wrapper chứa servlet đích.
7. Filter chain và servlet xử lý request. Servlet ghi status, header và body vào response.
8. Adapter chuyển kết quả về Coyote. Processor mã hóa HTTP response và Endpoint ghi byte ra socket.
9. Nếu response cho phép keep-alive, kết nối có thể chờ request kế tiếp; nếu không, kết nối được đóng theo quy tắc giao thức.

```text
Socket được accept
      |
      v
Endpoint theo dõi I/O
      |
      v
ProtocolHandler / Processor
      |
      v
Coyote Request
      |
      v
CoyoteAdapter
      |
      v
Engine -> Host -> Context -> Wrapper
      |
      v
Filter chain -> Servlet
      |
      v
Coyote Response -> Processor -> Endpoint -> Client
```

Nếu request bị treo, hãy xác định nó đang dừng ở giai đoạn nào. Kết nối chưa vào được endpoint, socket đã nhận nhưng chưa có worker, worker đang parse request, ứng dụng đang chờ database, hay response đang bị chặn khi ghi ra client là những tình huống khác nhau và cần số liệu khác nhau.

## 8. Giám sát Connector và chẩn đoán sự cố

### 8.1. Log khởi động và log truy cập

Khi connector không khởi động, đọc log Catalina từ thời điểm Tomcat start. Tìm lỗi bind port, lỗi khởi tạo ProtocolHandler, lỗi đọc keystore/chứng thư hoặc lỗi cấu hình thuộc tính. Một dòng log cho biết connector đã khởi động thành công cũng hữu ích để xác nhận cổng và implementation thực tế.

Access Log Valve ghi lại request đã đi tới tầng xử lý truy cập của container. Nó hữu ích để xem URI, status, thời gian xử lý và địa chỉ client theo cấu hình. Tuy nhiên, request bị từ chối trước khi được đưa vào pipeline hoặc kết nối không thiết lập được có thể không xuất hiện trong access log. Khi đó cần xem log connector, proxy và hệ điều hành.

### 8.2. JMX và số liệu connector

Tomcat cung cấp các MBean liên quan tới thread pool và GlobalRequestProcessor. Tùy phiên bản và tên connector, có thể quan sát các số liệu như:

- Số request đã xử lý và số lỗi.
- Tổng byte nhận/gửi.
- Thời gian xử lý tích lũy, thời gian lớn nhất và thông tin thời gian request.
- Số worker đang hoạt động, số worker tối đa và số kết nối hiện tại nếu MBean tương ứng cung cấp.

Tên ObjectName và thuộc tính cụ thể phụ thuộc phiên bản, loại connector và cấu hình JMX. Hãy kiểm tra MBean thực tế thay vì sao chép cứng một ObjectName từ môi trường khác.

### 8.3. Một số triệu chứng phổ biến

**Tomcat báo không bind được cổng:** kiểm tra cổng đã bị tiến trình khác sử dụng, địa chỉ IP bind, quyền của tài khoản chạy service và cấu hình connector trùng cổng.

**Số thread đang hoạt động luôn sát giới hạn:** kiểm tra thời gian xử lý Servlet, truy vấn database, gọi HTTP downstream, deadlock và các đoạn code blocking. Thread dump giúp xác định worker đang chờ ở đâu. Tăng `maxThreads` chỉ hữu ích nếu CPU, heap và các pool phụ thuộc còn đủ năng lực.

**Kết nối mới timeout khi tải tăng:** xem số kết nối hiện tại, `maxConnections`, `acceptCount`, số file descriptor, backlog của hệ điều hành và giới hạn tại reverse proxy. Kiểm tra cả thời gian handshake TLS và khả năng client tái sử dụng kết nối.

**Nhiều kết nối keep-alive nhưng ít request:** xem `keepAliveTimeout`, `maxKeepAliveRequests` và hành vi client. Kết nối nhàn rỗi có thể chiếm slot kết nối dù không giữ worker thread liên tục.

**Request lớn hoặc gửi chậm làm giữ tài nguyên lâu:** xem timeout đọc request, giới hạn header/body, giới hạn upload và cấu hình proxy. Timeout quá dài có thể giữ kết nối không cần thiết; timeout quá ngắn có thể làm gián đoạn client hợp lệ trên mạng chậm.

**HTTPS hoạt động nhưng HTTP/2 không được dùng:** xác minh TLS endpoint, ALPN, giao thức mà client thương lượng và cấu hình `UpgradeProtocol`. Nếu TLS kết thúc ở proxy, kiểm tra giao thức frontend và backend riêng biệt.

**Ứng dụng chậm dù connector còn thread:** kiểm tra CPU, GC, lock, database pool, cache và dịch vụ phụ thuộc. Connector chỉ là cửa nhận và chuyển request; tăng thread không thể sửa một truy vấn SQL chậm hoặc một downstream bị nghẽn.

## 9. Quy trình kiểm tra khi tối ưu connector

Khi cần thay đổi connector trong production, nên thực hiện theo trình tự có thể đo lường:

1. **Xác định đường đi:** client kết nối trực tiếp Tomcat hay qua load balancer/reverse proxy; TLS kết thúc ở đâu; giao thức từng chặng là gì.
2. **Đo trạng thái ban đầu:** thu thập throughput, p95/p99 latency, error rate, active threads, connection count, CPU, heap/GC và mức sử dụng database pool.
3. **Tìm tài nguyên bão hòa:** xác định giới hạn nằm ở worker, số kết nối, backlog, file descriptor, CPU hay dịch vụ downstream.
4. **Thay đổi một nhóm tham số có liên quan:** ví dụ timeout/keep-alive, thread pool hoặc connection limit; ghi lại giá trị cũ và lý do thay đổi.
5. **Kiểm thử tải và lỗi:** thử tải bình thường, tải đỉnh, request chậm, client ngắt kết nối và tình huống downstream lỗi.
6. **So sánh và hoàn tác nếu cần:** đối chiếu cùng loại workload, theo dõi p95/p99 và error rate, giữ lại cấu hình tốt đã được kiểm chứng.

Không dùng một con số cố định cho mọi hệ thống. Ví dụ, `maxThreads=500` có thể làm tăng số request chạy đồng thời nhưng cũng làm tăng áp lực lên heap, CPU và database. Nếu database chỉ chịu được 50 truy vấn đồng thời, thread pool lớn hơn có thể chỉ tạo thêm hàng đợi ở tầng database.

## 10. Những điểm cần nhớ

- Connector là điểm cấu hình tiếp nhận kết nối; Coyote thực hiện transport và giao thức; Catalina xử lý pipeline của servlet container.
- Endpoint quản lý socket. ProtocolHandler điều phối giao thức. Processor phân tích dữ liệu giao thức. Adapter chuyển request/response giữa Coyote và Catalina.
- Với NIO, Acceptor nhận kết nối, Poller theo dõi I/O và Executor chạy công việc xử lý. Một kết nối nhàn rỗi không nhất thiết giữ một worker thread riêng.
- `maxConnections`, `maxThreads` và `acceptCount` điều khiển ba loại giới hạn khác nhau; cần đọc số liệu trước khi thay đổi.
- HTTP/2, TLS ALPN và WebSocket có thể làm thay đổi cách một kết nối được xử lý sau khi tiếp nhận. Luôn kiểm tra giao thức thực tế trên từng chặng.

Khi hiểu được các ranh giới này, bạn có thể lần theo request từ socket tới servlet, đọc cấu hình connector có cơ sở và phân biệt sự cố ở transport, protocol processor, executor hay chính ứng dụng web.
