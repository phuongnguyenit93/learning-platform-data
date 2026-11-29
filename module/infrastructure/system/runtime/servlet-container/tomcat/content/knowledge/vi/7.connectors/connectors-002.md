# HTTP/1.1 NIO và NIO2: mô hình xử lý và phạm vi hỗ trợ

Apache Tomcat có thể phục vụ HTTP/1.1 bằng nhiều cách triển khai tầng I/O. Hai lựa chọn thường gặp là **NIO** và **NIO2**. Cả hai đều dùng cùng ngữ nghĩa HTTP/1.1, nhưng khác nhau ở cách Java nhận biết socket sẵn sàng đọc/ghi và cách Tomcat nhận kết quả I/O.

NIO dựa trên `SocketChannel` ở chế độ non-blocking và `Selector` để theo dõi nhiều socket. NIO2 dựa trên API asynchronous channel của Java NIO.2, dùng completion handler để nhận thông báo khi thao tác I/O hoàn tất. Cả hai đều cho phép Tomcat quản lý nhiều kết nối đồng thời mà không cần giữ một worker thread riêng cho mọi socket nhàn rỗi.

Việc chọn NIO hay NIO2 là quyết định ở tầng connector/transport. Nó không thay đổi API Servlet mà ứng dụng sử dụng và cũng không tự động làm code ứng dụng trở thành non-blocking. Hiệu năng thực tế phụ thuộc JDK, hệ điều hành, TLS, cấu hình thread pool, workload và cách ứng dụng sử dụng tài nguyên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt Java NIO với NIO2 và mô tả cách Tomcat triển khai HTTP/1.1 trên mỗi loại.
- Giải thích vai trò của Acceptor, Poller, Selector, completion handler và Executor.
- Cấu hình rõ `Http11NioProtocol` hoặc `Http11Nio2Protocol` trong `server.xml`.
- Phân biệt giới hạn kết nối, worker thread và hàng đợi accept.
- Nhận biết thuộc tính chỉ áp dụng cho NIO hoặc NIO2 và kiểm tra hỗ trợ theo phiên bản.
- Đo, so sánh và chẩn đoán hai connector trong môi trường gần production.

## 1. Connector HTTP/1.1 và ProtocolHandler

Một Connector là điểm tiếp nhận kết nối TCP và kết nối tầng giao thức với servlet container. Thuộc tính `protocol` chọn ProtocolHandler chịu trách nhiệm xử lý HTTP. Với hai implementation đang xét, tên lớp là:

| Implementation | ProtocolHandler |
|---|---|
| HTTP/1.1 NIO | `org.apache.coyote.http11.Http11NioProtocol` |
| HTTP/1.1 NIO2 | `org.apache.coyote.http11.Http11Nio2Protocol` |

ProtocolHandler phối hợp Endpoint để nhận kết nối và thực hiện I/O. Khi byte HTTP đã sẵn sàng, bộ xử lý giao thức phân tích request, tạo Coyote Request/Response và chuyển request qua Adapter tới Catalina. Phần ứng dụng vẫn được xử lý theo pipeline Engine, Host, Context, Wrapper, Filter và Servlet.

```text
Client
  |
  | TCP (TLS nếu dùng HTTPS)
  v
Connector
  |
  v
HTTP/1.1 ProtocolHandler
  |
  v
Endpoint NIO hoặc NIO2
  |
  v
HTTP/1.1 Processor
  |
  v
Coyote Request/Response
  |
  v
CoyoteAdapter -> Catalina -> Servlet
```

Điểm khác nhau giữa NIO và NIO2 nằm chủ yếu ở Endpoint và cơ chế I/O. HTTP method, status code, header, body, keep-alive và quy tắc HTTP/1.1 vẫn tuân theo cùng giao thức.

## 2. NIO: non-blocking I/O với Selector và Poller

Java NIO cung cấp `SocketChannel` và `Selector`. Socket channel có thể được đặt ở chế độ non-blocking; một selector theo dõi nhiều channel và báo khi channel sẵn sàng cho thao tác đọc hoặc ghi.

Trong Tomcat, NIO Endpoint thường tổ chức công việc qua các thành phần:

- **Acceptor:** chấp nhận TCP connection mới từ server socket.
- **Poller:** chạy vòng lặp selector để theo dõi sự kiện I/O của nhiều socket đã đăng ký.
- **SocketProcessor:** đóng gói việc xử lý một socket khi có sự kiện và chuyển công việc tới executor phù hợp.
- **Executor:** cung cấp worker thread để chạy phần xử lý giao thức và request.

Luồng xử lý khái quát:

```text
Client mở TCP connection
          |
          v
       Acceptor
          |
          v
SocketChannel ở chế độ non-blocking
          |
          v
       Poller
   (Selector theo dõi)
          |
          | READ / WRITE ready
          v
    SocketProcessor
          |
          v
      Executor
          |
          v
HTTP/1.1 Processor -> Coyote -> Catalina
```

Poller không cần chờ một socket cụ thể có dữ liệu. Nó có thể theo dõi nhiều socket và chỉ dispatch công việc khi selector báo sự kiện. Nhờ vậy, một số lượng nhỏ thread I/O có thể quản lý nhiều kết nối đang mở hoặc keep-alive ở trạng thái nhàn rỗi.

### 2.1. Poller không xử lý nghiệp vụ

Poller theo dõi trạng thái sẵn sàng của socket. Nó không chạy servlet, không truy vấn database và không quyết định logic nghiệp vụ. Khi cần xử lý request, Tomcat dispatch công việc tới executor. Nếu servlet gọi một API blocking và chờ database, worker thread xử lý request vẫn có thể bị chiếm trong thời gian chờ đó.

Đây là lý do NIO không đồng nghĩa với việc toàn bộ ứng dụng chạy non-blocking. NIO tối ưu cách quản lý I/O socket ở tầng connector; hiệu quả end-to-end vẫn phụ thuộc code ứng dụng và các dịch vụ phía sau.

### 2.2. Điểm cần quan sát ở NIO

Khi chẩn đoán NIO, hãy xem số kết nối, số worker đang hoạt động, hàng đợi executor, CPU và trạng thái I/O. Nếu Poller liên tục nhận sự kiện nhưng executor không có worker rảnh, request có thể bị chậm ở giai đoạn dispatch. Nếu worker bị chiếm bởi các lời gọi blocking, tăng số kết nối tối đa sẽ không giải quyết được điểm nghẽn.

Một số thuộc tính như `pollerThreadCount` và `selectorTimeout` liên quan tới mô hình NIO/selector. Ý nghĩa, giá trị mặc định và khả năng cấu hình phải được kiểm tra trong tài liệu đúng phiên bản Tomcat; không nên sao chép các thuộc tính riêng của NIO sang NIO2 rồi kỳ vọng chúng có tác dụng.

## 3. NIO2: asynchronous channel và completion handler

NIO2 là phần mở rộng của Java NIO, cung cấp các API asynchronous channel như `AsynchronousServerSocketChannel` và `AsynchronousSocketChannel`. Thay vì ứng dụng liên tục kiểm tra selector để biết channel sẵn sàng, code gửi một thao tác I/O bất đồng bộ và nhận callback khi thao tác hoàn tất hoặc thất bại.

Trong Tomcat, NIO2 Endpoint sử dụng cơ chế asynchronous channel và completion handler để xử lý accept, read và write. Cấu trúc khái quát:

```text
Client mở TCP connection
          |
          v
AsynchronousServerSocketChannel
          |
          | accept hoàn tất
          v
AsynchronousSocketChannel
          |
          | read/write được đăng ký
          v
CompletionHandler
          |
          | hoàn tất hoặc lỗi
          v
Dispatch công việc xử lý
          |
          v
HTTP/1.1 Processor -> Coyote -> Catalina
```

Với asynchronous channel, lời gọi I/O trả quyền điều khiển trước khi thao tác hoàn tất; completion handler được gọi sau đó để thông báo kết quả. Việc triển khai asynchronous channel bên dưới có thể sử dụng nhóm thread và cơ chế của JDK/hệ điều hành. Do đó, NIO2 không có nghĩa là không cần thread hoặc mọi thao tác đều miễn phí.

### 3.1. Completion handler xử lý điều gì?

Một completion handler nhận kết quả của một thao tác I/O, ví dụ số byte đã đọc/ghi hoặc ngoại lệ nếu thao tác thất bại. Tomcat dùng kết quả này để tiếp tục trạng thái xử lý socket, đọc thêm dữ liệu, ghi phần dữ liệu còn lại hoặc dispatch xử lý giao thức.

Ứng dụng Servlet không trực tiếp làm việc với completion handler của Connector. Nó tiếp tục nhận `HttpServletRequest` và `HttpServletResponse`. Nếu muốn xử lý request bất đồng bộ ở tầng Servlet, ứng dụng sử dụng Servlet Async API; đó là cơ chế riêng, độc lập với việc connector dùng NIO hay NIO2.

### 3.2. Điểm cần quan sát ở NIO2

Khi chẩn đoán NIO2, cần xem số kết nối, worker/executor, mức sử dụng CPU và các thread liên quan tới asynchronous channel group. Tên thread và cách JDK phân phối callback có thể khác theo JDK và hệ điều hành. Không nên giả định một số lượng thread cố định chỉ từ tên NIO2.

NIO2 không bảo đảm hiệu năng cao hơn NIO trên mọi máy. Với một workload có nhiều kết nối nhàn rỗi, cả hai có thể hoạt động tốt; với workload nhiều request ngắn, TLS hoặc ghi response lớn, kết quả phụ thuộc chi tiết triển khai và cấu hình. Hãy benchmark thay vì suy ra từ chữ asynchronous.

## 4. So sánh NIO và NIO2

| Khía cạnh | NIO | NIO2 |
|---|---|---|
| API Java chính | `SocketChannel`, `Selector` | `AsynchronousSocketChannel`, `AsynchronousServerSocketChannel` |
| Mô hình thông báo I/O | Selector báo channel sẵn sàng đọc/ghi | Completion handler báo thao tác I/O hoàn tất |
| Thành phần dễ nhận diện trong Tomcat | Acceptor, Poller, Selector, SocketProcessor | Acceptor/asynchronous channel, completion handler và dispatch xử lý |
| Cách quản lý nhiều socket | Poller theo dõi nhiều channel trong selector | Đăng ký các thao tác I/O bất đồng bộ và xử lý callback hoàn tất |
| Thread | Thread Poller và executor worker | Thread của asynchronous channel group/callback và executor worker tùy triển khai |
| Thuộc tính riêng | Có thuộc tính liên quan Poller/Selector | Không dùng cấu hình Poller như NIO; có cấu hình riêng theo implementation |
| HTTP semantics | HTTP/1.1 | HTTP/1.1 |
| Servlet API | Giữ nguyên | Giữ nguyên |

Điểm quan trọng là cả hai đều là mô hình I/O của connector. Chúng không thay đổi cách ứng dụng định nghĩa servlet, filter, session hay mapping URL.

## 5. Cấu hình HTTP/1.1 NIO trong Tomcat

Để chọn NIO một cách tường minh, khai báo tên lớp ProtocolHandler trong `server.xml`:

```xml
<Connector
    port="8080"
    address="0.0.0.0"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    maxThreads="200" />
```

Các con số trên chỉ là ví dụ minh họa, không phải cấu hình tối ưu chung. `address` quyết định địa chỉ bind; trong production nên giới hạn interface theo kiến trúc mạng. Không mở cổng quản trị hoặc cổng nội bộ ra Internet nếu không cần.

## 6. Cấu hình HTTP/1.1 NIO2 trong Tomcat

Để dùng NIO2, đổi ProtocolHandler sang lớp NIO2:

```xml
<Connector
    port="8081"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    maxThreads="200" />
```

Trong ví dụ này connector chỉ bind loopback để minh họa môi trường nội bộ. Nếu cần client ngoài máy kết nối trực tiếp, hãy cấu hình địa chỉ phù hợp với mạng và firewall.

Không nên khai báo hai connector cùng bind một địa chỉ/cổng. Nếu muốn so sánh NIO và NIO2 trên cùng Tomcat, dùng hai cổng khác nhau trong môi trường kiểm thử, hoặc triển khai hai instance tương đương để giảm nhiễu do chia sẻ tài nguyên.

### 6.1. Dùng tên protocol rút gọn

Tomcat có thể ánh xạ tên `HTTP/1.1` sang implementation mặc định của bản phân phối/phiên bản. Nếu cần kiểm soát chính xác NIO hay NIO2, khai báo tên lớp ProtocolHandler đầy đủ. Khi nâng cấp Tomcat, hãy kiểm tra lại lớp có tồn tại, cấu hình có được chấp nhận và log startup cho biết connector nào thực sự được khởi tạo.

## 7. Những thuộc tính connector cần hiểu đúng

NIO và NIO2 có nhiều thuộc tính chung ở cấp Connector, nhưng không phải mọi thuộc tính đều điều khiển cùng một loại tài nguyên.

| Thuộc tính | Ý nghĩa |
|---|---|
| `maxThreads` | Số worker tối đa của executor nội bộ khi Connector không dùng Executor bên ngoài |
| `executor` | Tên Executor dùng chung được khai báo trong Service; khi dùng thuộc tính này, cần điều chỉnh thread pool tại Executor |
| `maxConnections` | Số kết nối đồng thời endpoint quản lý |
| `acceptCount` | Backlog của socket lắng nghe cho các kết nối đang chờ được accept |
| `connectionTimeout` | Thời gian chờ ở giai đoạn nhận request ban đầu theo quy tắc connector |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên persistent connection |
| `maxKeepAliveRequests` | Số request tối đa trên một kết nối keep-alive |
| `acceptorThreadCount` | Số thread chấp nhận kết nối; ý nghĩa và phạm vi phụ thuộc implementation |
| `pollerThreadCount` | Số thread Poller trong NIO Endpoint; không phải tham số Poller để tinh chỉnh NIO2 |

### 7.1. Phân biệt connection, thread và backlog

- `maxConnections` giới hạn số socket/kết nối endpoint có thể quản lý.
- `maxThreads` giới hạn số worker thread xử lý công việc đồng thời.
- `acceptCount` liên quan backlog của server socket khi năng lực accept/kết nối đạt giới hạn.

Một kết nối keep-alive đang nhàn rỗi có thể chiếm slot kết nối nhưng không nhất thiết giữ worker thread trong suốt thời gian chờ. Ngược lại, request blocking kéo dài có thể giữ worker thread dù số kết nối vẫn còn dưới giới hạn. Vì vậy, hãy quan sát cả ba chỉ số thay vì chỉ tăng một giới hạn.

Nếu Connector dùng Executor được khai báo bên ngoài, thread pool cần được cấu hình ở Executor. Không giả định đặt `maxThreads` trên Connector sẽ thay đổi số worker của một Executor dùng chung.

### 7.2. Thuộc tính riêng theo implementation

Các tham số liên quan Selector/Poller thuộc mô hình NIO. NIO2 dùng asynchronous channel nên không có cùng vòng lặp Poller để điều chỉnh. Tương tự, tên thread, queue hoặc cấu hình channel group có thể phụ thuộc phiên bản Tomcat và JDK. Trước khi thêm thuộc tính vào `server.xml`, kiểm tra tài liệu Connector/Endpoint đúng phiên bản; Tomcat có thể cảnh báo thuộc tính không hợp lệ hoặc bỏ qua thuộc tính không được hỗ trợ.

## 8. TLS, HTTPS và HTTP/2

NIO và NIO2 có thể được sử dụng cho connector HTTPS khi Tomcat/JDK và cấu hình SSL tương ứng hỗ trợ. TLS handshake và mã hóa dữ liệu tiêu thụ CPU, bộ nhớ và I/O; vì vậy benchmark HTTPS cần dùng cùng chứng thư, cipher, TLS version và điều kiện kết nối.

Ví dụ minh họa cấu hình TLS với NIO:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystorePassword="load-from-secret-store"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

Đây là cấu hình minh họa; cách cấp mật khẩu, loại keystore, chứng thư và TLS policy phải phù hợp môi trường. Không đưa mật khẩu production vào source control hoặc file cấu hình có quyền đọc rộng.

HTTP/2 là một giao thức ứng dụng khác với HTTP/1.1. Khi bật HTTP/2, Tomcat cần đăng ký `UpgradeProtocol` phù hợp và, với HTTPS, thương lượng giao thức qua ALPN. NIO/NIO2 mô tả cách xử lý I/O ở endpoint; chúng không tự bật HTTP/2 và không thay thế cấu hình HTTP/2.

Nếu TLS kết thúc tại reverse proxy, client có thể dùng HTTP/2 tới proxy trong khi proxy kết nối tới Tomcat bằng HTTP/1.1. Hãy xác định giao thức trên từng chặng trước khi kết luận connector Tomcat đang nhận HTTP/2.

## 9. Phạm vi hỗ trợ và tương thích phiên bản

Khả năng dùng NIO hoặc NIO2 phụ thuộc phiên bản Tomcat, phiên bản Java và cách đóng gói runtime. Tên lớp ProtocolHandler nêu trong bài là tên triển khai phổ biến; trước khi triển khai cần kiểm tra tài liệu đúng nhánh Tomcat và log startup của chính instance.

Các điểm cần xác minh khi nâng cấp:

1. Phiên bản Tomcat có cung cấp `Http11NioProtocol` và `Http11Nio2Protocol` hay không.
2. Phiên bản Java có hỗ trợ API và mức TLS cần thiết hay không.
3. Thuộc tính connector hiện tại còn được hỗ trợ, có đổi tên hoặc đổi mặc định không.
4. Các thư viện native, TLS provider, reverse proxy và load balancer có tương thích không.
5. Ứng dụng có phụ thuộc vào timeout, keep-alive, concurrency hoặc hành vi socket cụ thể không.

Không suy ra hỗ trợ chỉ từ việc cấu hình có thể parse. Hãy khởi động instance trong môi trường thử nghiệm, xác nhận log cho biết ProtocolHandler mong muốn đã được tạo, sau đó gửi request và quan sát giao thức thực tế.

## 10. Kiểm tra connector đang chạy

### 10.1. Đọc log startup

Khi Tomcat khởi động, tìm log của ProtocolHandler/Connector. Xác nhận đúng cổng, địa chỉ bind và implementation đã được khởi tạo. Nếu cổng không mở, kiểm tra lỗi bind, cổng bị chiếm, quyền, cấu hình TLS và class ProtocolHandler.

### 10.2. Kiểm tra cổng trên hệ điều hành

Linux:

```bash
ss -ltnp | grep -E ':8080|:8081'
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8081 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Lệnh hệ điều hành xác nhận có socket lắng nghe và PID sở hữu; nó không tự chứng minh giao thức HTTP nào đang được thương lượng.

### 10.3. Gửi request thử nghiệm

```bash
curl -v --http1.1 http://127.0.0.1:8080/health
curl -v --http1.1 http://127.0.0.1:8081/health
```

Với HTTPS:

```bash
curl -v --http1.1 https://example.test/health
```

Trong môi trường kiểm thử, có thể dùng `curl -k` để chẩn đoán chứng thư tự ký, nhưng không dùng tùy chọn bỏ xác minh chứng thư trong production. Request thành công xác nhận đường đi HTTP hoạt động; muốn xác nhận NIO hay NIO2, cần kết hợp cấu hình hiệu lực và log startup vì cả hai đều nói HTTP/1.1 với client.

## 11. Đo hiệu năng và chọn NIO hay NIO2

Không có một lựa chọn thắng trong mọi tình huống. NIO thường là lựa chọn phổ biến, trưởng thành và có nhiều hướng dẫn vận hành. NIO2 cung cấp mô hình asynchronous channel của Java; nó đáng được thử nghiệm khi môi trường JDK/hệ điều hành hỗ trợ tốt và workload phù hợp.

Một phép so sánh có ý nghĩa nên:

1. Dùng cùng phiên bản Tomcat, JDK, ứng dụng, cấu hình TLS và giới hạn tài nguyên.
2. Dùng cùng máy hoặc hai môi trường tương đương, cùng CPU, RAM, network và filesystem.
3. Tạo tải với nhiều kiểu request: response nhỏ, response lớn, request chờ database, keep-alive và kết nối đồng thời cao.
4. Đo throughput, p50/p95/p99 latency, error rate, CPU, heap/GC, số thread, số kết nối và queue.
5. Chạy đủ lâu để loại ảnh hưởng warm-up/JIT và lặp lại nhiều lần.
6. Thử tình huống lỗi như client ngắt giữa response, backend chậm, TLS handshake tăng và tải vượt giới hạn.

Không chỉ nhìn throughput trung bình. Nếu NIO2 tăng throughput nhưng làm p99 hoặc error rate xấu đi, cấu hình đó có thể không phù hợp. Nếu hai lựa chọn gần tương đương, ưu tiên implementation dễ vận hành, được hỗ trợ trong phiên bản và phù hợp với năng lực đội ngũ.

## 12. Xử lý sự cố thường gặp

**Connector không khởi động:** xác minh tên ProtocolHandler, phiên bản Tomcat, cổng đang dùng, địa chỉ bind, TLS keystore và log startup. Đảm bảo class NIO/NIO2 tồn tại trong runtime đang chạy.

**NIO có nhiều kết nối nhưng request chậm:** kiểm tra Poller có theo dõi socket, worker thread có bị cạn, executor queue có tăng và ứng dụng có đang chờ database/dịch vụ ngoài không. Kiểm tra `pollerThreadCount` chỉ khi có bằng chứng Poller là điểm nghẽn.

**NIO2 dùng CPU hoặc thread cao:** xem JDK, channel group, số callback, executor và workload. Asynchronous channel vẫn cần tài nguyên để hoàn tất thao tác và chạy callback; đừng kết luận đây là lỗi chỉ từ tên thread.

**Số kết nối chạm `maxConnections`:** xem keep-alive timeout, client tái sử dụng connection, số kết nối nhàn rỗi và giới hạn ở proxy. Cân nhắc tăng giới hạn chỉ khi file descriptor, memory và các tầng phía sau đủ khả năng.

**Worker thread luôn bận:** lấy thread dump và tìm các stack đang chờ database, HTTP client, lock hoặc I/O blocking. NIO/NIO2 không giải phóng worker đang thực thi servlet đồng bộ.

**HTTPS hoạt động nhưng HTTP/2 không hoạt động:** kiểm tra `UpgradeProtocol`, ALPN và nơi TLS kết thúc. NIO/NIO2 không tự động bật HTTP/2.

**Khác biệt giữa môi trường dev và production:** so sánh JDK, Tomcat, hệ điều hành, JVM flags, connector class, TLS provider, proxy và cấu hình executor. Không sao chép riêng một thuộc tính Poller hoặc timeout mà bỏ qua các giới hạn tài nguyên liên quan.

## 13. Bài thực hành: so sánh hai endpoint

Trong môi trường lab, tạo hai Connector HTTP/1.1 trên hai cổng khác nhau: một dùng `Http11NioProtocol`, một dùng `Http11Nio2Protocol`. Dùng cùng một ứng dụng và endpoint `/health` hoặc endpoint trả dữ liệu cố định.

Thực hiện:

1. Chạy `configtest`, khởi động Tomcat và xác nhận cả hai ProtocolHandler xuất hiện trong log.
2. Kiểm tra hai cổng bằng `ss` hoặc `Get-NetTCPConnection`.
3. Gửi request bằng curl với HTTP/1.1 tới cả hai cổng.
4. Dùng công cụ tạo tải để kiểm tra request nhỏ, response lớn và nhiều kết nối keep-alive.
5. Ghi throughput, p95/p99, error rate, CPU, active threads và số connection.
6. Tăng tải từng bước để quan sát thời điểm chạm `maxThreads`, `maxConnections` hoặc backlog.
7. Lặp lại phép đo sau warm-up và lưu cấu hình, JDK, Tomcat cùng kết quả.

Không chạy hai connector trên cùng cổng hoặc cùng địa chỉ bind. Không dùng một lần đo ngắn để kết luận NIO2 luôn nhanh hơn NIO. Khi hoàn thành, giải thích được khác biệt giữa selector/poller và completion handler, đồng thời chỉ ra tài nguyên nào thực sự giới hạn throughput trong phép đo.

## 14. Những điểm cần nhớ

- NIO dùng non-blocking channel cùng Selector/Poller để theo dõi nhiều socket.
- NIO2 dùng asynchronous channel và completion handler để nhận kết quả thao tác I/O.
- Cả hai có thể phục vụ HTTP/1.1 và chuyển request vào cùng Servlet container; API ứng dụng không thay đổi.
- I/O bất đồng bộ ở connector không đồng nghĩa servlet hoặc truy vấn database tự động non-blocking.
- `maxConnections`, `maxThreads` và `acceptCount` quản lý các giới hạn khác nhau; `pollerThreadCount` là tham số riêng của NIO.
- Hỗ trợ và mặc định phụ thuộc phiên bản Tomcat/JDK; cần kiểm tra lớp ProtocolHandler, log startup và benchmark thực tế.

Khi hiểu đúng hai mô hình I/O, bạn có thể chọn connector theo workload, cấu hình đúng phạm vi và tìm điểm nghẽn ở socket, executor hay ứng dụng thay vì chỉ thay NIO bằng NIO2 theo cảm tính.
