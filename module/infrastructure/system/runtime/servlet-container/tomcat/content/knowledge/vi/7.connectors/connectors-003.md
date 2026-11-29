# Acceptor, Poller và luồng xử lý giao thức

Khi Tomcat nhận một kết nối HTTP, công việc không được thực hiện bởi một thread duy nhất từ đầu đến cuối. Connector chia việc tiếp nhận kết nối, theo dõi trạng thái I/O và xử lý giao thức thành các phần riêng. Với NIO Connector, ba thành phần thường được nhắc đến là **Acceptor**, **Poller** và nhóm thread xử lý request. Cách tổ chức này cho phép Tomcat quản lý nhiều kết nối đồng thời mà không cần giữ một thread xử lý riêng cho mọi socket đang chờ dữ liệu.

Điểm cần nắm vững:

- **Acceptor** chấp nhận kết nối TCP mới từ socket đang lắng nghe.
- **Poller** theo dõi sự kiện I/O của các kết nối đã được đăng ký, chẳng hạn socket có dữ liệu để đọc hoặc có thể ghi tiếp.
- **Worker/SocketProcessor** xử lý sự kiện socket, gọi bộ xử lý giao thức và đưa request vào phần còn lại của Tomcat.
- **Protocol Processor** phân tích byte theo giao thức cụ thể, ví dụ HTTP/1.1, tạo request/response Coyote và chuyển request vào Catalina.

Acceptor xử lý kết nối, Poller theo dõi khả năng đọc/ghi, còn processor xử lý nội dung giao thức. Ba vai trò này liên quan chặt chẽ nhưng không thay thế nhau. Đặc biệt, một kết nối TCP không đồng nghĩa với một HTTP request: HTTP/1.1 có thể tái sử dụng kết nối cho nhiều request, còn HTTP/2 có thể mang nhiều stream/request trên cùng một kết nối.

## 1. Vị trí của Acceptor và Poller trong Connector

Tomcat sử dụng kiến trúc Coyote để tiếp nhận và xử lý các giao thức kết nối. Một Connector thường gồm ProtocolHandler và Endpoint:

- **Connector** là điểm cấu hình kết nối trong server.xml, ví dụ cổng HTTP 8080.
- **ProtocolHandler** triển khai giao thức ở phía Coyote, quản lý processor và phối hợp với Endpoint.
- **Endpoint** quản lý tài nguyên mạng và cơ chế I/O cụ thể.
- **Acceptor, Poller và SocketProcessor** là các thành phần quan trọng trong cách Endpoint NIO quản lý kết nối.
- **Processor** phân tích và xử lý dữ liệu theo giao thức, sau đó chuyển request vào Adapter để nối với Catalina.

Sơ đồ khái quát:

~~~text
Client
  |
  | TCP connection
  v
ServerSocketChannel / listening socket
  |
  v
Acceptor
  |
  | accept() -> socket mới
  v
NioChannel / SocketWrapper
  |
  | đăng ký sự kiện I/O
  v
Poller + Selector
  |
  | OP_READ / OP_WRITE
  v
SocketProcessor -> Executor / worker thread
  |
  v
ProtocolHandler -> HTTP Processor
  |
  | parse request line, headers, body
  v
Coyote Request / Response
  |
  v
Adapter -> Catalina Container -> Servlet / Application
~~~

Đây là sơ đồ khái niệm cho NIO Endpoint. Tên lớp nội bộ, cách phân phối SocketProcessor và một số chi tiết triển khai có thể thay đổi giữa các phiên bản Tomcat. Khi điều tra một bản Tomcat cụ thể, cần đối chiếu đúng source và tài liệu của phiên bản đó.

## 2. Acceptor: tiếp nhận kết nối TCP mới

Acceptor là thread chuyên chờ kết nối mới đến listening socket của Connector. Khi client bắt đầu TCP connection đến cổng Tomcat, hệ điều hành hoàn tất quá trình bắt tay TCP và đưa kết nối vào hàng đợi chờ ứng dụng chấp nhận. Acceptor gọi thao tác accept để lấy socket mới từ hàng đợi đó.

Các công việc chính của Acceptor:

1. Chờ kết nối mới trên socket đang lắng nghe.
2. Chấp nhận kết nối TCP khi có kết nối sẵn sàng.
3. Áp dụng các tùy chọn socket cần thiết theo cấu hình Endpoint.
4. Tạo hoặc bọc socket trong cấu trúc nội bộ của Tomcat.
5. Đăng ký socket mới với Poller để theo dõi các sự kiện I/O tiếp theo.

Acceptor không phân tích URL, không chạy servlet và không xử lý logic nghiệp vụ. Tại thời điểm accept, nó mới biết có một kết nối TCP được thiết lập; dữ liệu HTTP có thể chưa đến hoặc chưa đầy đủ.

### Kết nối TCP khác với HTTP request

Một client có thể thiết lập kết nối TCP rồi gửi request sau đó. Với HTTP/1.1 keep-alive, sau khi response đầu tiên hoàn tất, client có thể gửi request tiếp theo trên cùng socket. Acceptor chỉ nhận socket lúc kết nối được thiết lập; nó không chạy lại cho mỗi request trên kết nối đó.

Vì vậy:

- Một kết nối được Acceptor chấp nhận có thể mang nhiều HTTP request theo thời gian.
- Một HTTP request có thể được gửi qua kết nối đã tồn tại từ trước.
- Khi kết nối bị đóng và client kết nối lại, Acceptor mới nhận một socket mới.
- Với HTTP/2, nhiều stream có thể cùng tồn tại trên một TCP connection; số request không bằng số lần accept.

### Nếu Acceptor bị nghẽn thì sao?

Nếu tốc độ kết nối mới cao hơn khả năng accept hoặc Acceptor bị chặn quá lâu, hàng đợi kết nối ở tầng hệ điều hành có thể tăng. Client có thể thấy kết nối chậm, timeout hoặc bị từ chối tùy trạng thái listen backlog, giới hạn hệ điều hành và cấu hình mạng.

Nguyên nhân có thể gồm:

- Lượng kết nối mới tăng đột biến.
- Hệ điều hành hoặc giới hạn file descriptor không đủ.
- Endpoint đã đạt giới hạn kết nối.
- CPU hoặc tài nguyên hệ thống bị bão hòa.
- Cấu hình socket hoặc mạng khiến việc thiết lập kết nối bị chậm.

Không nên kết luận Acceptor thiếu thread chỉ từ số lượng kết nối cao. Cần đối chiếu connection rate, số connection đang mở, backlog, CPU, lỗi bind/accept và metrics của Connector.

## 3. Poller: theo dõi sự kiện I/O của socket

Sau khi Acceptor chấp nhận socket, NIO Endpoint đăng ký socket đó với Poller. Poller sử dụng cơ chế Selector của Java NIO để theo dõi các sự kiện I/O mà socket có thể thực hiện mà không phải chờ chặn trên từng socket.

Các sự kiện thường gặp:

- **OP_READ:** socket có dữ liệu sẵn sàng để đọc hoặc có trạng thái đọc cần xử lý.
- **OP_WRITE:** socket có thể ghi thêm dữ liệu mà không bị chặn tại thời điểm đó.
- **OP_CONNECT:** sự kiện hoàn tất kết nối trong những tình huống dùng non-blocking connect; với socket server đã accept, đây không phải luồng xử lý request thông thường.
- **OP_ACCEPT:** sự kiện accept trên listening channel; trong Tomcat, Acceptor thường đảm nhiệm việc chấp nhận kết nối mới, còn Poller theo dõi socket đã được đăng ký.

Poller chờ Selector báo các key sẵn sàng. Khi có sự kiện, nó kích hoạt xử lý socket tương ứng, thường bằng cách đưa SocketProcessor vào Executor. Worker thread sau đó thực hiện đọc/ghi và xử lý protocol theo trạng thái socket.

Poller không phải thread chạy controller. Nó cũng không parse toàn bộ HTTP request hoặc truy vấn database. Trách nhiệm chính của nó là điều phối sự kiện I/O để worker chỉ được đánh thức khi socket có việc cần xử lý.

### Vì sao NIO cần Poller?

Nếu mỗi socket phải có một thread ngồi chờ dữ liệu, một hệ thống với hàng nghìn kết nối keep-alive có thể cần rất nhiều thread dù phần lớn kết nối đang rảnh. Mỗi thread còn tiêu thụ stack memory và tạo thêm chi phí scheduling.

NIO dùng Selector để theo dõi nhiều socket trên một hoặc một số Poller thread. Thread xử lý request chỉ được sử dụng khi có công việc cần đọc, parse, xử lý hoặc ghi dữ liệu. Nhờ đó số kết nối đồng thời có thể lớn hơn đáng kể số worker thread, trong giới hạn tài nguyên và cấu hình của hệ thống.

Điều này không có nghĩa Poller có thể xử lý mọi tải mà không giới hạn. Poller vẫn dùng CPU, bộ nhớ và selector; worker vẫn có thể cạn; socket vẫn chiếm tài nguyên; dữ liệu lớn và TLS vẫn tiêu thụ CPU. NIO giảm nhu cầu thread chờ I/O, không loại bỏ chi phí xử lý request.

## 4. Worker, SocketProcessor và Protocol Processor

Khi Poller phát hiện socket có sự kiện cần xử lý, Tomcat chuyển công việc đến tầng xử lý socket. Trong NIO Endpoint, SocketProcessor đại diện cho tác vụ xử lý sự kiện của một socket. Tác vụ thường được thực thi bởi Executor của Endpoint hoặc một Executor được cấu hình dùng chung.

Worker thread thực hiện các công việc như:

1. Lấy trạng thái socket và sự kiện I/O.
2. Đọc byte từ socket khi dữ liệu sẵn sàng.
3. Gọi Protocol Processor tương ứng.
4. Tiếp tục parse request, gọi adapter khi request hoàn chỉnh và có thể được xử lý.
5. Chuẩn bị response, ghi dữ liệu ra socket hoặc đăng ký sự kiện ghi tiếp nếu socket chưa thể ghi hết.
6. Trả socket về trạng thái chờ I/O nếu kết nối vẫn được giữ.

Với HTTP/1.1, processor thường là Http11Processor. Nó phân tích request line, header và body theo HTTP/1.1; kiểm tra giới hạn, method, URI và trạng thái kết nối; sau đó tạo Coyote Request/Response và chuyển request qua Coyote Adapter đến Catalina.

Ở tầng Catalina, request tiếp tục đi qua Engine, Host, Context, Wrapper, Filter và Servlet. Servlet hoặc framework xử lý nghiệp vụ rồi tạo response. Response đi ngược lại qua adapter, protocol processor và Endpoint để được ghi ra socket.

### Không phải mỗi request đều cần một kết nối mới

Với HTTP/1.1 keep-alive, sau khi xử lý một request, nếu kết nối được phép giữ lại thì processor chuẩn bị trạng thái cho request tiếp theo và socket quay về Poller chờ dữ liệu. Khi client gửi request kế tiếp, Poller lại phát sự kiện đọc và worker xử lý tiếp. Acceptor không cần chạy lại.

Với HTTP/1.1 pipelining, nhiều request có thể được gửi liên tiếp mà không chờ response trước; tuy nhiên khả năng triển khai và thứ tự response của server cần tuân theo giao thức. Ứng dụng hiện đại thường dựa vào keep-alive và nhiều kết nối hoặc HTTP/2 thay vì chủ động phụ thuộc pipelining.

## 5. Luồng xử lý từ accept đến response

Ví dụ client truy cập:

~~~http
GET /shop/products/42 HTTP/1.1
Host: app.example.com
Connection: keep-alive
Accept: application/json
~~~

Đường đi khái quát:

1. Client mở TCP connection đến địa chỉ và cổng Connector.
2. Acceptor nhận socket mới.
3. NIO Endpoint tạo wrapper/channel và đăng ký socket với Poller.
4. Client gửi byte của HTTP request.
5. Selector báo socket có thể đọc; Poller nhận sự kiện và kích hoạt SocketProcessor.
6. Worker thread gọi Http11Processor để đọc và phân tích request line, headers và body.
7. Coyote tạo Request/Response và Adapter chuyển request vào Catalina.
8. Catalina chọn Engine, Host, Context và Wrapper; Filter/Servlet xử lý request.
9. Ứng dụng tạo response; Coyote processor chuẩn bị byte HTTP và Endpoint ghi ra socket.
10. Nếu response hoàn tất và keep-alive còn hiệu lực, socket được đăng ký lại để Poller theo dõi request tiếp theo; nếu không, socket được đóng.

Sơ đồ sequence:

~~~mermaid
sequenceDiagram
    participant Client
    participant Acceptor
    participant Poller
    participant Worker as Worker / SocketProcessor
    participant Protocol as Http11Processor
    participant Catalina
    Client->>Acceptor: TCP connect
    Acceptor->>Poller: Register socket
    Client->>Poller: Send HTTP bytes
    Poller->>Worker: Read-ready event
    Worker->>Protocol: Process socket
    Protocol->>Catalina: Coyote Request via Adapter
    Catalina-->>Protocol: Application response
    Protocol-->>Worker: Encode HTTP response
    Worker-->>Client: Write response
    Worker->>Poller: Re-register for next read (keep-alive)
~~~

Sơ đồ thể hiện một request HTTP/1.1 đơn giản. TLS handshake, xử lý request body lớn, asynchronous I/O, HTTP/2 và các nhánh lỗi có thể làm luồng thực tế phức tạp hơn.

## 6. Keep-alive và giới hạn kết nối

Keep-alive cho phép tái sử dụng TCP connection cho nhiều request HTTP/1.1. Cơ chế này giảm chi phí thiết lập TCP và TLS lặp lại, nhưng socket nhàn rỗi vẫn chiếm một slot connection và tài nguyên kernel/Tomcat.

Một số thuộc tính Connector thường liên quan:

| Thuộc tính | Ý nghĩa vận hành |
|---|---|
| maxConnections | Giới hạn số kết nối đồng thời mà Endpoint quản lý; không phải số HTTP request/giây |
| acceptCount | Độ dài backlog chờ kết nối khi giới hạn kết nối đã đạt; hành vi cuối cùng còn phụ thuộc hệ điều hành |
| maxThreads | Số worker thread tối đa của Executor nội bộ khi Connector dùng pool mặc định; nếu dùng Executor ngoài thì pool ngoài quản lý thread |
| connectionTimeout | Thời gian chờ ở giai đoạn thiết lập/nhận request ban đầu theo semantics của Connector |
| keepAliveTimeout | Thời gian chờ request tiếp theo trên một kết nối keep-alive |
| maxKeepAliveRequests | Số request tối đa trên một kết nối keep-alive trước khi đóng; giá trị đặc biệt và mặc định tùy phiên bản |
| maxHeaderCount | Giới hạn số lượng header được chấp nhận |
| maxHttpRequestHeaderSize | Giới hạn kích thước request line và header theo phiên bản/cấu hình |

Phải phân biệt ba giới hạn:

- **maxConnections** giới hạn socket/kết nối đồng thời.
- **maxThreads** giới hạn năng lực xử lý đồng thời bằng worker thread trong pool tương ứng.
- **acceptCount** kiểm soát backlog chờ accept khi hệ thống đã đạt giới hạn kết nối.

Ví dụ, có thể có nhiều socket keep-alive đang mở nhưng phần lớn không có request cần xử lý. Khi đó số connection cao không nhất thiết đồng nghĩa worker thread đang bận. Ngược lại, số connection thấp nhưng request chậm ở database vẫn có thể làm toàn bộ worker thread bị giữ lâu.

## 7. Cấu hình NIO Connector minh họa

Một Connector HTTP/1.1 có thể được khai báo như sau:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200"
    maxKeepAliveRequests="100"
    maxHeaderCount="100"
    maxHttpRequestHeaderSize="16384" />
~~~

Các con số trên chỉ là ví dụ để giải thích thuộc tính, không phải cấu hình production dùng chung. Giá trị phù hợp phụ thuộc CPU, RAM, số kết nối nhàn rỗi, tỷ lệ request, thời gian xử lý ứng dụng, database pool, giới hạn file descriptor, proxy và phiên bản Tomcat.

Nếu dùng Executor riêng:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="25" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

Khi Connector dùng Executor được khai báo, pool ngoài chịu trách nhiệm cấp worker thread. Không nên giả định thuộc tính maxThreads đặt trực tiếp trên Connector vẫn điều khiển số thread của Executor ngoài. Hãy kiểm tra cấu hình và tài liệu đúng phiên bản.

## 8. HTTP/2: nhiều stream trên một kết nối

HTTP/2 thay đổi cách tổ chức request ở tầng giao thức. Một TCP connection có thể chứa nhiều stream độc lập, mỗi stream mang một request/response. Các frame của nhiều stream được multiplex trên cùng kết nối.

Điều này tạo ra một số khác biệt:

- Acceptor vẫn nhận TCP connection, không nhận từng HTTP/2 request riêng.
- Poller vẫn theo dõi sự kiện I/O của socket theo cơ chế Endpoint.
- Protocol handler HTTP/2 phân tích frame và quản lý trạng thái connection/stream.
- Nhiều request có thể đang hoạt động trên cùng connection.
- Giới hạn connection không thể được hiểu đơn giản là giới hạn số request đồng thời.

HTTP/2 thường được kích hoạt qua TLS ALPN hoặc cơ chế upgrade phù hợp với cấu hình Connector và phiên bản Tomcat. Mỗi stream có trạng thái, flow control và giới hạn đồng thời riêng. Khi chẩn đoán, cần phân biệt số TCP connection với số HTTP/2 stream đang mở.

HTTP/2 multiplexing loại bỏ kiểu head-of-line blocking ở tầng HTTP/1.1 do một response chậm chặn response tiếp theo trên cùng connection, nhưng vẫn có thể chịu ảnh hưởng của TCP-level packet loss và các giới hạn tài nguyên khác. HTTP/3 sử dụng QUIC trên UDP và không đi qua Tomcat TCP NIO Connector theo cùng mô hình này.

## 9. NIO, NIO2 và Native/APR

Acceptor/Poller là cách mô tả quen thuộc cho NIO Endpoint sử dụng Java NIO Selector. Tomcat còn có thể chạy với các cơ chế I/O khác tùy phiên bản và môi trường:

| Cơ chế | Đặc điểm khái quát | Cần lưu ý |
|---|---|---|
| NIO | Non-blocking I/O dựa trên Selector; Poller theo dõi readiness của socket | Đây là mô hình Acceptor/Poller thường được dùng để giải thích |
| NIO2 | Dựa trên asynchronous channel và completion handler | Mô hình callback/completion khác với vòng lặp Selector/Poller; không áp dụng nguyên xi mọi chi tiết NIO |
| Native/APR | Dựa trên thư viện native được Tomcat hỗ trợ ở các phiên bản/môi trường tương ứng | Tính sẵn có, tên protocol và khuyến nghị sử dụng phụ thuộc phiên bản Tomcat và thư viện native |

Tên protocol thường được chọn trong Connector, ví dụ Http11NioProtocol hoặc Http11Nio2Protocol ở các phiên bản hỗ trợ. Giá trị protocol rút gọn HTTP/1.1 có thể để Tomcat chọn implementation mặc định theo phiên bản và thư viện sẵn có. Khi cần biết Endpoint thực tế, kiểm tra log khởi động và cấu hình của bản Tomcat đang chạy.

Không nên thay NIO bằng NIO2 hoặc Native chỉ vì tên gọi nghe nhanh hơn. Hãy đo latency, throughput, CPU, memory, TLS cost, số kết nối, thread usage và độ ổn định dưới workload đại diện.

## 10. Quan hệ với Servlet asynchronous processing

Servlet API hỗ trợ asynchronous processing thông qua AsyncContext. Khi servlet gọi startAsync, container có thể trả worker thread ban đầu về pool trong khi ứng dụng chờ một tác vụ bất đồng bộ hoàn thành. Sau đó ứng dụng có thể gọi dispatch hoặc complete theo hợp đồng Servlet.

AsyncContext và Poller giải quyết hai vấn đề khác nhau:

- Poller là cơ chế của Connector NIO để theo dõi khả năng đọc/ghi trên socket.
- AsyncContext là API Servlet để ứng dụng điều khiển vòng đời xử lý request bất đồng bộ.

Một request dùng AsyncContext vẫn đi qua Connector và protocol handler. Ứng dụng có thể dùng executor riêng để thực hiện công việc nền; khi cần gửi response, container tiếp tục xử lý theo trạng thái request. Không nên dùng Poller như một thread pool nghiệp vụ hoặc tự tạo thread không giới hạn trong servlet.

## 11. Tuning và chẩn đoán theo từng tầng

Khi hệ thống chậm, hãy tìm xem thời gian bị tiêu tốn ở accept, chờ I/O, worker, protocol parsing hay ứng dụng.

### Dấu hiệu ở tầng Acceptor / kết nối

- Client timeout khi mở TCP connection.
- Tỷ lệ connection reset/refused tăng.
- Số kết nối mới tăng mạnh hoặc listen backlog thường xuyên đầy.
- Cổng Connector không bind được hoặc tiến trình không lắng nghe.

Kiểm tra:

- Cổng, địa chỉ bind, firewall và route mạng.
- Giới hạn file descriptor và socket của hệ điều hành.
- Connection rate, current connections, maxConnections và accept backlog.
- CPU và trạng thái tiến trình Tomcat.

### Dấu hiệu ở tầng Poller / I/O

- Nhiều kết nối mở nhưng dữ liệu đọc/ghi tiến triển chậm.
- Socket write bị chậm vì client đọc response chậm.
- CPU tăng ở tầng I/O hoặc TLS.
- Số connection keep-alive lớn và giữ tài nguyên lâu.

Kiểm tra:

- Poller/Endpoint metrics nếu phiên bản và monitoring expose chúng.
- Network throughput, retransmission, packet loss và socket state.
- Timeout, keepAliveTimeout, kích thước response và tốc độ đọc của client.
- TLS handshake, cipher và chi phí mã hóa nếu Connector xử lý HTTPS.

### Dấu hiệu ở worker / protocol processor

- Worker thread bận gần chạm giới hạn.
- Request queue tăng hoặc latency p95/p99 cao.
- CPU tăng khi parse header/body hoặc xử lý protocol.
- Request lớn, header bất thường hoặc client gửi dữ liệu chậm.

Kiểm tra:

- maxThreads hoặc Executor đang dùng.
- Thread dump để xác định worker đang chạy code, chờ lock hay chờ dependency.
- Request/header/body size và giới hạn bảo vệ.
- HTTP/1.1 keep-alive hoặc HTTP/2 stream concurrency.

### Dấu hiệu ở tầng ứng dụng

- Worker thread chủ yếu chờ database, HTTP client hoặc lock.
- Một endpoint có latency cao hơn hẳn endpoint khác.
- Tomcat nhận request nhanh nhưng response hoàn tất chậm.

Kiểm tra application trace, SQL latency, connection pool, external API timeout, retry và transaction duration. Tăng maxThreads khi database đã bão hòa có thể làm số request chờ database lớn hơn và khiến hệ thống tệ hơn.

## 12. Các lệnh và số liệu hữu ích

Trên Linux, có thể kiểm tra socket đang lắng nghe:

~~~bash
ss -lntp
~~~

Đếm kết nối theo trạng thái cho một cổng cụ thể:

~~~bash
ss -ant | grep ':8080'
~~~

Gửi request có hiển thị thông tin kết nối:

~~~bash
curl -v -i http://127.0.0.1:8080/
~~~

Lấy thread dump khi có quyền truy cập JVM:

~~~bash
jcmd <pid> Thread.print
~~~

Thay <pid> bằng process ID Tomcat. Bảo vệ thread dump và log vì chúng có thể chứa đường dẫn, tên lớp, URL hoặc dữ liệu nội bộ.

Các chỉ số nên theo dõi:

| Nhóm | Chỉ số |
|---|---|
| Kết nối | current connections, max connections, connection rate, connection errors |
| Endpoint | accept count/backlog nếu hệ điều hành expose, socket read/write, poller/endpoint activity nếu có |
| Worker | current threads, busy threads, max threads, queue length hoặc rejected tasks |
| HTTP | request rate, status distribution, request size, keep-alive reuse, latency p50/p95/p99 |
| JVM | CPU, heap, GC pause, thread count, file descriptors |
| Dependency | database pool wait, query latency, external API latency và timeout |

Không phải mọi phiên bản Tomcat đều expose cùng tên hoặc cùng bộ metrics cho Acceptor và Poller. Có thể cần JMX, Micrometer, Prometheus exporter hoặc công cụ giám sát của nền tảng để thu thập. Đừng suy diễn một metric không tồn tại từ tên thành phần nội bộ.

## 13. Tình huống: kết nối tăng nhưng request vẫn chậm

Giả sử hệ thống có 7.000 kết nối TCP đến Tomcat. Dashboard cho thấy số busy worker thread chỉ khoảng 80 trên giới hạn 200, nhưng một số request API có latency p99 cao.

Nếu chỉ nhìn số connection, có thể nghĩ Tomcat thiếu worker. Tuy nhiên:

1. Nhiều connection đang ở trạng thái keep-alive và không có request đang chạy.
2. Acceptor đã nhận các socket mới và Poller đang theo dõi chúng.
3. Worker chỉ được dùng khi có sự kiện I/O và cần xử lý request.
4. Các request chậm có trace cho thấy phần lớn thời gian nằm ở truy vấn database.
5. Database connection pool thường xuyên hết connection rảnh.

Trong trường hợp này, tăng maxThreads không giải quyết nguyên nhân. Nó có thể cho phép nhiều request cùng chờ database hơn, làm pool và database chịu tải nặng hơn. Hướng điều tra nên tập trung vào query, transaction, pool sizing, giới hạn concurrency và thời gian phản hồi dependency.

Một tình huống khác: số connection mới tăng đột biến, backlog đầy và client không thiết lập được TCP. Khi đó cần điều tra Acceptor, maxConnections, acceptCount, giới hạn socket và năng lực hệ điều hành. Hai biểu hiện đều được gọi chung là “Tomcat chậm” nhưng nằm ở các tầng khác nhau.

## 14. Checklist vận hành Connector

1. Xác định Connector dùng NIO, NIO2 hay implementation khác từ cấu hình và log khởi động.
2. Xác nhận Acceptor có thể nhận kết nối mới và cổng đang bind đúng địa chỉ.
3. Kiểm tra current connections so với maxConnections.
4. Đối chiếu backlog/acceptCount và lỗi kết nối từ phía client.
5. Theo dõi Poller/Endpoint và network I/O nếu có metrics.
6. Kiểm tra worker busy threads, queue và Executor thực tế.
7. Phân biệt HTTP/1.1 connection với request; nếu dùng HTTP/2, kiểm tra stream concurrency.
8. Đo thời gian protocol, servlet và dependency bằng access log/trace.
9. Điều chỉnh timeout, keep-alive, maxConnections, acceptCount và worker pool dựa trên số liệu.
10. Kiểm thử dưới tải đại diện, theo dõi cả latency, throughput, error rate, CPU và memory trước khi triển khai rộng.

## Kết luận

Trong NIO Connector của Tomcat, Acceptor nhận kết nối TCP mới, Poller dùng Selector để theo dõi sự kiện đọc/ghi, còn SocketProcessor và worker phối hợp với Protocol Processor để phân tích giao thức và chuyển request vào Catalina. Keep-alive cho phép nhiều HTTP/1.1 request dùng lại một socket; HTTP/2 cho phép nhiều stream trên một TCP connection. Vì vậy cần tách biệt số kết nối, số request và số worker đang xử lý. Khi vận hành, hãy đo từng tầng từ accept, I/O, worker đến ứng dụng và dependency trước khi thay đổi thread pool hoặc giới hạn kết nối.
