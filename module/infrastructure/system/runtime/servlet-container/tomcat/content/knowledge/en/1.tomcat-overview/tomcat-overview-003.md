# Tomcat, JVM và hệ điều hành phối hợp như thế nào

Apache Tomcat là servlet container chạy bên trong một tiến trình Java. Khi một ứng dụng web nhận request, Tomcat điều phối vòng đời servlet và xử lý HTTP; JVM thực thi mã Java, quản lý bộ nhớ và luồng; hệ điều hành cấp CPU, bộ nhớ ảo, socket mạng, file và quyền truy cập tài nguyên. Ba lớp này cùng tham gia vào một request, vì vậy lỗi hoặc giới hạn ở bất kỳ lớp nào cũng có thể biểu hiện thành lỗi của ứng dụng.

Có thể hình dung một Tomcat instance như một tiến trình Java duy nhất chứa nhiều thành phần Tomcat và có thể phục vụ nhiều web application. Mỗi ứng dụng có Context và classloader riêng, nhưng chúng vẫn chia sẻ JVM, CPU, giới hạn bộ nhớ và tài nguyên của tiến trình. Đây là điểm quan trọng khi triển khai và vận hành Tomcat trong production.

## 1. Ba lớp và trách nhiệm của từng lớp

| Thành phần | Trách nhiệm chính | Ví dụ tài nguyên hoặc hoạt động |
|---|---|---|
| Hệ điều hành (OS) | Quản lý tiến trình, lập lịch CPU, bộ nhớ ảo, TCP/IP, file và quyền truy cập | PID, native thread, socket, file descriptor, filesystem, giới hạn container |
| JVM | Tạo môi trường thực thi Java, nạp class, biên dịch JIT, quản lý heap và garbage collection | Heap, Metaspace, code cache, thread stack, GC, JIT |
| Tomcat | Nhận và phân phối HTTP request, quản lý web application và thực thi Servlet API | Connector, Executor, Engine, Host, Context, Wrapper, Filter, Servlet, Session |

Tomcat không tự quản lý CPU hay mở một hệ điều hành riêng. Nó gọi các API Java; JVM hiện thực các API đó bằng runtime và thư viện nền tảng; JVM tiếp tục sử dụng các dịch vụ của OS. Chẳng hạn, khi Connector mở cổng HTTP, Tomcat yêu cầu JVM tạo socket, còn OS tạo socket trong kernel và quản lý trạng thái TCP tương ứng.

Một Tomcat process thường có quan hệ như sau:

```mermaid
flowchart TB
    OS["Hệ điều hành<br/>CPU · RAM · TCP/IP · Filesystem"]
    JVM["Một tiến trình JVM<br/>Heap · GC · JIT · Native threads"]
    TOMCAT["Apache Tomcat<br/>Catalina · Coyote · Connector"]
    APP1["Web application A<br/>Context + Webapp ClassLoader"]
    APP2["Web application B<br/>Context + Webapp ClassLoader"]
    OS --> JVM
    JVM --> TOMCAT
    TOMCAT --> APP1
    TOMCAT --> APP2
```

Hai ứng dụng có thể tách biệt về namespace class và cấu hình Context, nhưng không có ranh giới tiến trình như hai dịch vụ độc lập. Một ứng dụng tiêu thụ quá nhiều heap, CPU hoặc thread có thể ảnh hưởng đến ứng dụng còn lại trong cùng Tomcat instance.

## 2. Từ lệnh khởi động đến tiến trình Java

Khi quản trị viên khởi động Tomcat bằng service manager hoặc script, OS tạo tiến trình Java. Trên Linux, tiến trình thường được quản lý bởi systemd; trên Windows, nó có thể chạy dưới dạng Windows Service. Các script như `catalina.sh` hoặc `catalina.bat` chuẩn bị biến môi trường và tham số JVM trước khi gọi Java.

Các biến thường gặp:

- `JAVA_HOME`: vị trí JDK/JRE được dùng để chạy Tomcat.
- `CATALINA_HOME`: thư mục cài đặt Tomcat, thường chứa `bin`, `lib` và các file mặc định.
- `CATALINA_BASE`: thư mục cấu hình và dữ liệu của một instance; hữu ích khi chạy nhiều instance dùng chung một bản cài đặt.
- `CATALINA_OPTS`: các tùy chọn JVM dành cho tiến trình Tomcat, ví dụ giới hạn heap hoặc bật ghi log GC.
- `JAVA_OPTS`: tùy chọn Java được script sử dụng ở các lệnh khởi động và một số lệnh quản trị khác; cần cân nhắc phạm vi áp dụng trước khi đặt tham số chỉ dành cho runtime.

Sau khi tiến trình Java chạy, lớp Bootstrap của Tomcat khởi tạo Catalina. Catalina đọc cấu hình máy chủ, tạo Service và Engine, khởi động Connector, sau đó triển khai các web application được cấu hình. Khi một WAR được triển khai, Tomcat tạo Context tương ứng, thiết lập classloader cho ứng dụng và khởi tạo các thành phần web theo vòng đời của chúng.

Sơ đồ rút gọn:

```text
systemd / Windows Service
        |
        v
Tiến trình Java (PID)
        |
        v
JVM khởi tạo
        |
        v
Tomcat Bootstrap -> Catalina
        |
        +--> Service -> Connector
        |
        +--> Engine -> Host -> Context -> Wrapper
                                  |
                                  +--> Filter / Servlet
```

Nếu Tomcat không khởi động, cần xác định lỗi thuộc giai đoạn nào: OS không tạo được tiến trình, JVM không khởi tạo được, Tomcat không đọc được cấu hình, Connector không bind được cổng hay ứng dụng không deploy được. Một thông báo “Tomcat failed to start” tự nó chưa chỉ ra lớp gây lỗi.

## 3. Một HTTP request đi qua ba lớp ra sao?

Khi client gửi request đến Tomcat, đường đi khái quát như sau:

1. Client gửi gói TCP đến địa chỉ và cổng của máy chủ.
2. Kernel của OS xử lý TCP, đưa kết nối đến listening socket mà Connector đã mở.
3. Connector của Tomcat nhận kết nối. Với NIO connector, Acceptor tiếp nhận kết nối mới và Poller theo dõi sự kiện I/O trên các socket.
4. Khi có dữ liệu cần xử lý, Tomcat phân tích HTTP và sử dụng thread xử lý request từ Executor hoặc thread pool tương ứng.
5. Request đi qua cấu trúc Container: Engine → Host → Context → Wrapper. Wrapper đại diện cho Servlet được ánh xạ.
6. Các Filter chạy theo chuỗi đã cấu hình, sau đó Servlet xử lý request và tạo response.
7. Tomcat ghi response qua Connector; JVM gọi API socket và kernel của OS gửi dữ liệu về client.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as OS / TCP kernel
    participant N as Tomcat Connector
    participant E as Tomcat Container
    participant S as Servlet
    C->>K: TCP connection + HTTP bytes
    K->>N: Socket readable
    N->>N: Parse HTTP, dispatch request
    N->>E: Request / Response
    E->>S: Filter chain -> Servlet
    S-->>E: Response
    E-->>N: HTTP response
    N-->>K: Write socket
    K-->>C: TCP packets
```

Đây là mô hình khái niệm. Chi tiết luồng xử lý phụ thuộc Connector, phiên bản Tomcat, cấu hình Executor và trạng thái kết nối. Với NIO, một kết nối đang chờ dữ liệu không nhất thiết chiếm riêng một request thread trong toàn bộ thời gian chờ. Tuy vậy, phần xử lý ứng dụng vẫn cần năng lực thực thi và có thể bị giới hạn bởi thread pool.

### Các giới hạn kết nối không đồng nghĩa với nhau

Một Connector thường có một số giới hạn cần phân biệt:

- `maxConnections`: số kết nối đồng thời mà Connector quản lý.
- `maxThreads`: số thread tối đa được dùng để xử lý request khi Connector sử dụng thread pool nội bộ.
- `acceptCount`: độ dài hàng đợi kết nối chờ khi giới hạn kết nối đã đạt; giá trị thực tế còn chịu ảnh hưởng của OS và backlog của socket.
- `connectionTimeout`: thời gian chờ trong một số giai đoạn đọc request hoặc thiết lập kết nối theo cấu hình Connector.

Ví dụ cấu hình minh họa:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100"
    connectionTimeout="20000" />
```

Các con số trên chỉ là giá trị ví dụ, không phải cấu hình tối ưu mặc định cho mọi hệ thống. Tăng `maxConnections` không tự làm ứng dụng xử lý nhanh hơn; tăng `maxThreads` cũng không giải quyết được truy vấn database chậm hoặc CPU đã bão hòa.

## 4. Thread của Tomcat được OS lập lịch

Thread pool của Tomcat giúp tái sử dụng các thread để xử lý request. Với platform thread thông thường, mỗi Java thread được JVM ánh xạ tới một native thread do OS lập lịch. OS quyết định khi nào thread được chạy trên CPU, bị tạm dừng hoặc chuyển sang trạng thái chờ I/O.

Điều này tạo ra một số hệ quả vận hành:

- Nếu request chờ database hoặc dịch vụ bên ngoài quá lâu, thread xử lý request có thể bị giữ trong trạng thái chờ. Khi nhiều request cùng chờ, pool có thể cạn dù CPU vẫn chưa bận.
- Nếu đặt quá nhiều thread, tiến trình tiêu thụ thêm bộ nhớ stack và OS phải quản lý nhiều native thread hơn. Context switching tăng có thể làm giảm hiệu quả.
- Nếu đặt quá ít thread, request phải chờ được phân phối dù máy chủ còn khả năng xử lý.
- Nếu tác vụ chủ yếu tiêu thụ CPU, thêm thread thường không làm tăng thông lượng vượt quá năng lực CPU hiện có.

Khi điều tra hiện tượng request chậm, hãy xem đồng thời số thread đang bận, số thread đang chờ, thời gian xử lý request, CPU và thời gian chờ ở database hoặc dịch vụ phụ thuộc. Một thread dump giúp xác định thread đang chạy, đang block trên lock hay đang chờ I/O. Không nên chỉ nhìn số lượng thread rồi kết luận pool cần tăng.

## 5. Bộ nhớ JVM và bộ nhớ tiến trình OS

Heap là vùng bộ nhớ JVM dùng để cấp phát phần lớn object Java. `-Xms` đặt heap ban đầu và `-Xmx` đặt giới hạn heap tối đa. Garbage Collector thu hồi object không còn được tham chiếu để tái sử dụng vùng heap.

Tuy nhiên, tổng bộ nhớ tiến trình Tomcat không chỉ là heap:

| Vùng bộ nhớ | Dùng cho |
|---|---|
| Java Heap | Object, collection, dữ liệu session và phần lớn dữ liệu ứng dụng |
| Metaspace | Metadata của class được nạp |
| Code Cache | Mã máy do JIT compiler tạo |
| Thread Stack | Stack riêng của từng thread |
| Direct / Native Memory | Direct buffer, thư viện native và cấu trúc nội bộ JVM |
| Bộ nhớ khác của tiến trình | Thư viện được ánh xạ, cấu trúc runtime và vùng nhớ do ứng dụng/native library cấp phát |

Vì vậy, `-Xmx` không phải giới hạn tổng RSS của tiến trình. Nếu container có giới hạn bộ nhớ 3 GB và JVM được đặt `-Xmx3g`, tiến trình vẫn có thể vượt giới hạn khi tính thêm Metaspace, thread stack, direct buffer và native memory. Khi đó OS hoặc container runtime có thể kết thúc tiến trình, dù heap chưa sử dụng hết.

Một nguyên tắc lập kế hoạch là:

```text
Giới hạn bộ nhớ tiến trình/container
  > Heap tối đa
  + Metaspace và Code Cache
  + Thread stacks
  + Direct / Native memory
  + Bộ nhớ phụ trợ và khoảng dự phòng
```

Ví dụ tham số JVM cơ bản:

```sh
CATALINA_OPTS="$CATALINA_OPTS -Xms2g -Xmx2g"
CATALINA_OPTS="$CATALINA_OPTS -XX:+HeapDumpOnOutOfMemoryError"
CATALINA_OPTS="$CATALINA_OPTS -XX:HeapDumpPath=/var/log/tomcat/heapdump.hprof"
```

Với JDK hỗ trợ unified logging, có thể bật log GC bằng `-Xlog:gc*` và cấu hình đường dẫn, rotation phù hợp với chính sách lưu log. Cú pháp logging cần được đối chiếu với phiên bản JDK đang dùng.

Cần phân biệt hai tình huống:

- `java.lang.OutOfMemoryError`: JVM không thể cấp phát một vùng nhớ cần thiết, chẳng hạn heap hoặc Metaspace.
- Tiến trình bị OS/container kết thúc do vượt giới hạn bộ nhớ: JVM có thể không kịp ghi heap dump hoặc log Java; trên Linux thường thấy trạng thái OOM kill trong log kernel/container runtime.

Khi chẩn đoán, so sánh heap usage, GC, Metaspace, direct memory, số thread và RSS/container memory. Chỉ tăng `-Xmx` khi giới hạn bộ nhớ thực tế còn đủ và dữ liệu cho thấy heap là nguyên nhân.

## 6. Classloader, WAR và ranh giới giữa các ứng dụng

Tomcat sử dụng classloader để nạp class và tài nguyên của web application. Mỗi Context thường có Webapp ClassLoader riêng; các thư viện dùng chung có thể được đặt ở cấp Common hoặc các vị trí cấu hình tương ứng. Cơ chế này giúp ứng dụng có thể dùng phiên bản thư viện khác nhau trong cùng Tomcat, trong giới hạn quy tắc delegation và các class nền tảng.

Khi deploy WAR, Tomcat đọc file từ filesystem, có thể giải nén WAR vào thư mục ứng dụng, sau đó nạp class và tài nguyên theo cấu hình. OS vẫn kiểm soát quyền đọc/ghi, dung lượng đĩa và giới hạn file. Một WAR không đọc được có thể là lỗi quyền filesystem, đường dẫn hoặc dung lượng đĩa, không nhất thiết là lỗi Servlet.

Classloader riêng không có nghĩa là cách ly hoàn toàn. Các ứng dụng vẫn chia sẻ heap, CPU, process và nhiều tài nguyên runtime. Một số tình huống có thể giữ classloader cũ sau khi undeploy, ví dụ thread do ứng dụng tạo nhưng không dừng, `ThreadLocal` còn tham chiếu object của ứng dụng hoặc thư viện đăng ký callback/listener toàn cục mà không hủy đăng ký. Khi đó Metaspace có thể tăng qua nhiều lần redeploy.

## 7. Session, JNDI và tài nguyên bên ngoài

Session HTTP thường được Tomcat quản lý trong bộ nhớ của JVM theo cấu hình ứng dụng. Số lượng session lớn hoặc lưu object nặng làm tăng heap và chi phí GC. Nếu bật cơ chế persistence hoặc clustering, dữ liệu session còn có thể được ghi ra filesystem hoặc trao đổi với thành phần bên ngoài. Cần đánh giá kích thước session, thời gian hết hạn và cách lưu trữ dữ liệu.

JNDI cho phép ứng dụng tra cứu tài nguyên đã cấu hình, thường gặp nhất là DataSource. Tomcat có thể tạo connection pool đến database rồi cung cấp tài nguyên qua JNDI. Dù pool do Tomcat quản lý, mỗi kết nối vẫn tiêu thụ socket và tài nguyên ở OS, database cũng phải dành connection tương ứng.

Nếu đặt pool quá lớn, database có thể quá tải hoặc chạm giới hạn connection. Nếu pool quá nhỏ, request phải chờ connection dù Tomcat còn thread. Vì vậy cần theo dõi đồng thời:

- Số connection đang hoạt động, nhàn rỗi và đang chờ trong pool.
- Thời gian mượn connection và thời gian thực thi truy vấn.
- Giới hạn connection ở database.
- Thread đang chờ lấy connection trong thread dump.

## 8. TLS nằm ở đâu trong mô hình?

Khi cấu hình HTTPS trực tiếp trên Tomcat, Connector tiếp nhận kết nối TLS và xử lý quá trình bắt tay, mã hóa, giải mã trước khi chuyển HTTP request vào Container. Việc xử lý TLS sử dụng năng lực CPU, bộ nhớ và socket của tiến trình; phần triển khai mật mã phụ thuộc cấu hình JSSE hoặc implementation được Tomcat hỗ trợ và kích hoạt.

Chứng chỉ, khóa riêng và cấu hình Connector phải được tiến trình đọc được với quyền phù hợp. Lỗi chứng chỉ, chuỗi tin cậy, alias hoặc quyền đọc file có thể khiến HTTPS không khởi động hoặc handshake thất bại. Nếu TLS được kết thúc ở reverse proxy/load balancer, cần xác định ranh giới TLS thực tế để tránh chẩn đoán nhầm giữa proxy và Tomcat.

## 9. Logging, giám sát và chẩn đoán theo đúng lớp

Một hệ thống production nên kết hợp log ứng dụng, log Tomcat, log JVM và chỉ số OS. Mỗi nguồn trả lời một nhóm câu hỏi khác nhau:

| Nguồn | Câu hỏi cần trả lời |
|---|---|
| Access log | Request nào chậm, mã trạng thái nào tăng, endpoint nào có lưu lượng cao? |
| Catalina / application log | Tomcat hoặc ứng dụng báo lỗi gì, lỗi xuất hiện vào thời điểm nào? |
| GC log / JFR | GC có thường xuyên hoặc kéo dài không, allocation và CPU tiêu thụ ở đâu? |
| Thread dump | Thread đang chạy, block, deadlock hoặc chờ tài nguyên nào? |
| OS metrics | CPU, RSS, disk I/O, socket, file descriptor và giới hạn tài nguyên có bất thường không? |

Một số công cụ thường dùng:

- `jcmd`: xem thông tin JVM, lấy thread dump, heap information hoặc ghi JFR tùy lệnh và JDK.
- `jstack`: lấy thread dump khi cần kiểm tra trạng thái thread.
- `jstat`: quan sát một số chỉ số GC và heap.
- `top`, `ps`, `free`, `vmstat`, `iostat`: kiểm tra tiến trình, CPU, bộ nhớ và I/O trên Linux.
- `ss`, `lsof`: kiểm tra socket và file descriptor trên Linux.
- `journalctl`: đọc log service do systemd quản lý.

Trên Windows, dùng Task Manager, Resource Monitor, Event Viewer và các công cụ chẩn đoán JVM tương ứng. Tên lệnh và quyền thực thi phụ thuộc hệ điều hành, JDK và cách đóng gói Tomcat.

### Ghép triệu chứng với lớp có khả năng gây lỗi

| Triệu chứng | Hướng kiểm tra đầu tiên |
|---|---|
| Không kết nối được cổng Tomcat | Tiến trình Java, Connector bind address/port, firewall và listening socket |
| Request tăng thời gian chờ, CPU thấp | Thread pool, thread dump, database pool, I/O và dịch vụ phụ thuộc |
| CPU tiến trình Java cao liên tục | Thread dump, JFR, vòng lặp ứng dụng, xử lý dữ liệu và GC |
| GC diễn ra dày hoặc pause dài | Heap allocation, object retention, session, cache và heap dump |
| Tiến trình bị OOM kill | Giới hạn container/OS, RSS, heap max, Metaspace, direct memory và thread stack |
| Lỗi “Too many open files” | File descriptor limit, socket không đóng, log/file handle và số kết nối |
| Deploy hoặc đọc log thất bại | Quyền filesystem, owner/group, đường dẫn, dung lượng đĩa |
| HTTPS handshake thất bại | Chứng chỉ, hostname, trust chain, TLS protocol/cipher và cấu hình Connector |

Ví dụ, nếu người dùng thấy HTTP 503, không nên mặc định tăng `maxThreads`. Hãy xác định request bị từ chối vì giới hạn kết nối, thread pool bão hòa, ứng dụng chủ động trả 503 hay reverse proxy không lấy được response. Access log, log Tomcat, thread pool metrics và trạng thái socket sẽ giúp khoanh vùng.

## 10. Quy trình vận hành và điều chỉnh an toàn

Khi thay đổi cấu hình Tomcat production, nên thực hiện theo trình tự có thể đo lường:

1. Ghi nhận baseline: lưu lượng, p95/p99 latency, error rate, CPU, RSS, heap, GC, số thread, số kết nối và tình trạng connection pool.
2. Xác định giới hạn đang chạm: CPU, heap, native memory, thread pool, socket, file descriptor, disk hoặc database.
3. Chỉ thay đổi nhóm tham số liên quan. Ví dụ, thread pool chỉ nên được điều chỉnh sau khi hiểu thời gian xử lý và thời gian chờ I/O.
4. Kiểm tra ngân sách bộ nhớ toàn tiến trình trước khi tăng heap hoặc số thread.
5. Triển khai thay đổi trong môi trường có thể quan sát, theo dõi cùng bộ chỉ số baseline và chuẩn bị cách quay lại cấu hình trước.
6. Đối chiếu log và metrics sau thay đổi; giữ cấu hình mới khi kết quả cải thiện mà không tạo áp lực lên lớp khác.

Checklist ngắn trước khi đưa Tomcat vào production:

- Chạy Tomcat bằng tài khoản dịch vụ có quyền tối thiểu cần thiết.
- Xác định rõ JDK, `CATALINA_HOME`, `CATALINA_BASE` và cách quản lý service.
- Đặt heap phù hợp với giới hạn RAM của máy hoặc container, dành chỗ cho native memory.
- Cấu hình Connector, thread pool, connection pool theo tải đo được.
- Quản lý chứng chỉ, khóa riêng và quyền đọc file an toàn.
- Bật access log, log ứng dụng và GC log với chính sách rotation/lưu trữ.
- Có chỉ số theo dõi request, thread, connection, heap, GC, CPU, RSS và filesystem.
- Kiểm tra cách deploy/undeploy, shutdown graceful, backup cấu hình và phục hồi.

Khi hiểu ranh giới giữa Tomcat, JVM và OS, việc điều tra sự cố trở nên có hệ thống hơn: Tomcat cho biết request được điều phối thế nào, JVM cho biết mã Java và bộ nhớ hoạt động ra sao, còn OS cho biết tiến trình có đủ CPU, RAM, socket và quyền truy cập để tiếp tục phục vụ hay không.
