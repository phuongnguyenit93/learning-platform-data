# Giới hạn kết nối, tái sử dụng kết nối và áp lực tài nguyên

Một kết nối mạng đang hoạt động không chỉ là một đường truyền logic giữa hai ứng dụng. Nó thường chiếm socket, file descriptor hoặc handle, bộ đệm gửi/nhận, trạng thái giao thức, bộ nhớ kernel, cấu trúc theo dõi timeout và tài nguyên ở các thiết bị trung gian. Ở phía ứng dụng còn có connection object, TLS state, buffer, task xử lý và slot trong connection pool.

Khi số kết nối tăng, những tài nguyên này cộng dồn. Một dịch vụ có thể chạm giới hạn file descriptor, cạn ephemeral port, tăng hàng đợi accept, tiêu thụ quá nhiều bộ nhớ hoặc làm CPU bận vì handshake và connection churn. Giới hạn kết nối vì thế không chỉ là một con số cấu hình; nó là kết quả của ngân sách tài nguyên ở cả client, server, hệ điều hành và mạng trung gian.

**Tái sử dụng kết nối (connection reuse)** giúp giảm chi phí thiết lập lặp lại. Persistent connection, keep-alive, connection pool và multiplexing có thể giảm handshake, socket churn và độ trễ. Tuy nhiên, tái sử dụng quá mức hoặc pool cấu hình sai có thể tạo nghẽn, giữ tài nguyên nhàn rỗi, dùng connection đã stale hoặc gây head-of-line blocking.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các khái niệm áp dụng cho socket, TCP/UDP, HTTP, TLS, database connection, IPC qua network và các dịch vụ chạy lâu dài; chi tiết API và giới hạn cụ thể phụ thuộc OS, runtime, giao thức và hạ tầng triển khai.

## 1. Kết nối là một tài nguyên có chi phí

Khi một client kết nối tới server, hệ thống thường phải tạo và duy trì nhiều trạng thái:

- Socket và mục trong bảng descriptor/handle của process.
- Trạng thái giao thức như TCP sequence number, window và state machine.
- Bộ đệm gửi/nhận ở kernel và có thể ở user space.
- Thông tin peer/local address, port và routing.
- Trạng thái TLS như session keys, cipher state và chứng thư liên quan.
- Connection object, timer, callback, task hoặc worker ở runtime.
- Entry trong firewall, NAT, load balancer hoặc connection tracking.
- Tài nguyên phía server như slot trong pool, transaction hoặc session.

Không phải mọi kết nối đều tiêu thụ cùng lượng tài nguyên. Một socket TCP idle, một kết nối TLS đang truyền dữ liệu lớn và một database connection đang giữ transaction có chi phí khác nhau.

~~~mermaid
flowchart TD
    C["Một kết nối logic"]
    C --> P["Process: socket / handle / object"]
    C --> K["Kernel: buffers / protocol state"]
    C --> N["Network: NAT / firewall / conntrack"]
    C --> A["Application: TLS / pool / task"]
    P --> R["Tổng ngân sách tài nguyên"]
    K --> R
    N --> R
    A --> R
~~~

Vì vậy, capacity planning phải xét cả số lượng kết nối và đặc điểm hoạt động của chúng.

## 2. Phân biệt connection, socket và request

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Socket:** endpoint giao tiếp do OS/runtime cung cấp. Socket có thể chưa kết nối, đang lắng nghe, đã kết nối hoặc ở trạng thái khác tùy loại.
- **Connection:** quan hệ giao tiếp logic giữa hai endpoint hoặc giữa client và dịch vụ. Với TCP, connection thường được nhận diện bởi cặp địa chỉ/port ở hai phía cùng protocol.
- **Request:** một đơn vị công việc hoặc thông điệp ứng dụng được truyền qua connection.

Một connection HTTP persistent có thể phục vụ nhiều request tuần tự. Với HTTP/2 hoặc HTTP/3, một connection có thể mang nhiều stream/request đồng thời. Ngược lại, một request có thể đi qua nhiều connection hoặc service hop.

~~~mermaid
flowchart LR
    S["Socket / transport connection"]
    S --> R1["Request 1"]
    S --> R2["Request 2"]
    S --> R3["Request 3"]
    R3 --> H["Có thể multiplex nhiều stream"]
~~~

Do đó, không thể lấy số request làm số socket, cũng không thể lấy số socket làm số request đồng thời. Cần xác định đang giới hạn connection, stream, request in-flight hay worker.

## 3. Những lớp giới hạn kết nối

Một ứng dụng có thể bị giới hạn ở nhiều lớp cùng lúc:

1. **Application:** giới hạn pool, số request in-flight, số session hoặc số worker.
2. **Process:** số file descriptor/handle, memory limit, thread/task và cấu hình runtime.
3. **Operating system:** giới hạn socket, ephemeral port, listen backlog, kernel memory và connection tracking.
4. **Host/network:** NAT table, firewall state, load balancer capacity, proxy connection limit.
5. **Remote service:** giới hạn client, user, tenant, database session hoặc API quota.
6. **Infrastructure:** container quota, cgroup, VM, network interface và giới hạn của nền tảng cloud.

~~~mermaid
flowchart TD
    A["Ứng dụng"]
    P["Process / runtime"]
    O["Operating system"]
    N["Network middleboxes"]
    R["Remote service"]
    I["Infrastructure"]
    A --> P --> O --> N --> R
    I -.-> P
    I -.-> O
    I -.-> N
~~~

Giới hạn hiệu lực là giới hạn đầu tiên bị chạm trong đường đi của thao tác. Tăng một giới hạn đơn lẻ có thể không cải thiện gì nếu bottleneck nằm ở lớp khác.

## 4. Giới hạn file descriptor và handle

Trên nhiều hệ Unix-like, socket được biểu diễn bằng file descriptor. Vì vậy, process mở nhiều file, pipe, log và socket sẽ cùng tiêu thụ một ngân sách descriptor.

Một số giới hạn thường gặp:

- Giới hạn descriptor mềm/cứng của process.
- Giới hạn file table toàn hệ thống.
- Giới hạn socket hoặc kernel object theo tài nguyên và cấu hình OS.
- Giới hạn handle trong process trên Windows.
- Giới hạn riêng của container hoặc service manager.

Nếu process đã mở nhiều file và pipe, số descriptor còn lại cho socket có thể ít hơn dự kiến. Khi chạm giới hạn, thao tác tạo socket hoặc accept connection có thể thất bại dù CPU và RAM vẫn còn.

Không nên đặt giới hạn bằng tổng số connection mục tiêu mà quên descriptor dành cho log, file, pipe, DNS, metrics, control channel và các thư viện khác. Hãy dành headroom cho hoạt động vận hành và tình huống tăng tải.

## 5. Ephemeral port và giới hạn phía client

Khi client mở kết nối TCP ra ngoài, OS thường chọn một **ephemeral port** từ một dải port động. Port này kết hợp với địa chỉ IP, địa chỉ/port phía server và protocol để phân biệt connection.

Nếu một client tạo quá nhiều kết nối ngắn tới cùng đích, nó có thể tiêu thụ nhiều ephemeral port hoặc gặp giới hạn do các tuple mạng đang tồn tại, kể cả trong trạng thái chờ đóng như TIME_WAIT.

Những yếu tố ảnh hưởng:

- Dải ephemeral port được cấu hình.
- Số địa chỉ IP nguồn có thể sử dụng.
- Số destination IP/port.
- Thời gian connection tồn tại và trạng thái sau close.
- NAT hoặc proxy có giới hạn mapping riêng.
- Cách OS tái sử dụng tuple theo quy tắc TCP.

Không nên khắc phục bằng cách tùy tiện mở rộng port range hoặc giảm thời gian TIME_WAIT mà chưa hiểu tác động. Reuse port không đúng có thể làm tăng nguy cơ nhầm lẫn segment cũ, xung đột mapping hoặc ảnh hưởng độ tin cậy TCP.

## 6. TCP lifecycle và TIME_WAIT

TCP connection đi qua một state machine. Sau khi đóng, một phía có thể giữ trạng thái **TIME_WAIT** trong một khoảng thời gian theo quy tắc TCP để xử lý segment đến muộn và bảo đảm kết thúc kết nối an toàn.

Điều này có nghĩa socket đã close ở ứng dụng không nhất thiết khiến mọi trạng thái liên quan biến mất ngay lập tức.

~~~mermaid
stateDiagram-v2
    [*] --> SYN_SENT: Client connect
    SYN_SENT --> ESTABLISHED: Handshake hoàn tất
    ESTABLISHED --> FIN_WAIT: Bắt đầu đóng
    FIN_WAIT --> TIME_WAIT: Phía chủ động đóng
    TIME_WAIT --> [*]: Hết thời gian chờ
    ESTABLISHED --> CLOSE_WAIT: Peer đóng
    CLOSE_WAIT --> LAST_ACK: Ứng dụng close
    LAST_ACK --> [*]: Hoàn tất
~~~

Số lượng TIME_WAIT cao có thể xuất hiện khi hệ thống tạo và đóng nhiều connection ngắn. Nó là dấu hiệu cần phân tích connection churn, không tự động chứng minh lỗi hoặc rò rỉ.

Cần phân biệt TIME_WAIT với CLOSE_WAIT. CLOSE_WAIT thường cho biết peer đã đóng nhưng ứng dụng local chưa đóng socket tương ứng; số lượng tăng kéo dài có thể gợi ý code path không hoàn tất cleanup.

## 7. Listen backlog và hàng đợi accept

Server TCP thường có socket ở trạng thái listening. Khi client kết nối, hệ thống xử lý handshake và duy trì các connection đang chờ ứng dụng accept theo cơ chế OS.

**Listen backlog** liên quan tới số kết nối có thể chờ được chấp nhận hoặc hoàn tất một số bước thiết lập. Nó không đồng nghĩa với tổng số connection đang hoạt động mà server có thể phục vụ.

Nếu server không accept đủ nhanh:

- Hàng đợi có thể đầy.
- Client có thể thấy timeout, reset hoặc lỗi kết nối tùy OS và tình huống.
- Burst connection có thể thất bại dù server xử lý request bình thường sau khi đã kết nối.
- Tăng backlog chỉ hấp thụ burst; nó không làm tăng tốc độ xử lý lâu dài.

Cần đo tốc độ accept, queue overflow, handshake failure và thời gian từ connect tới accept. Cấu hình backlog phải phù hợp giới hạn kernel và khả năng xử lý phía ứng dụng.

## 8. Connection tracking, NAT và load balancer

Kết nối có thể đi qua nhiều thiết bị duy trì trạng thái:

- NAT giữ mapping giữa địa chỉ/port nội bộ và bên ngoài.
- Firewall có thể giữ connection state để lọc packet.
- Load balancer duy trì mapping hoặc trạng thái backend.
- Proxy giữ connection ở cả phía client và backend.
- Hệ thống chống DDoS có thể áp dụng giới hạn connection theo IP, tenant hoặc vùng.

Một connection từ client tới proxy và một connection từ proxy tới backend là hai transport connection riêng, dù ứng dụng nhìn thấy một luồng request logic.

~~~mermaid
flowchart LR
    C["Client"] -->|"Connection A"| L["Load balancer / proxy"]
    L -->|"Connection B"| S["Backend service"]
    L --> T["NAT / firewall state"]
    S --> D["Database / downstream"]
~~~

Giới hạn có thể nằm ở connection table, số connection mỗi backend, idle timeout, số connection mỗi source IP hoặc tổng bandwidth. Khi điều tra, cần xem cả số connection frontend và backend; một proxy có thể gộp nhiều client connection vào ít backend connection hoặc ngược lại.

## 9. Connection churn: chi phí của mở và đóng liên tục

**Connection churn** là tình trạng tạo và đóng kết nối thường xuyên thay vì tái sử dụng kết nối phù hợp.

Mỗi lần tạo connection có thể tốn:

- DNS lookup hoặc service discovery.
- TCP handshake.
- TLS handshake và xác thực chứng thư.
- Allocation socket và buffer.
- Authentication/session setup ở tầng ứng dụng.
- Tài nguyên NAT, firewall và load balancer.
- CPU cho crypto, scheduling và state initialization.

Khi đóng, hệ thống vẫn có thể giữ trạng thái TIME_WAIT hoặc connection tracking trong một thời gian.

Connection churn cao có thể gây latency tăng, CPU tăng, ephemeral port pressure và nhiều trạng thái ngắn hạn trong kernel. Tuy nhiên, reuse không phải lúc nào cũng đúng: một số giao thức hoặc workload cần connection ngắn, và connection quá cũ có thể bị peer hoặc middlebox đóng.

## 10. Persistent connection và keep-alive

**Persistent connection** cho phép giữ transport connection mở để gửi nhiều request hoặc thông điệp theo thời gian, thay vì tạo kết nối mới cho mỗi lần.

Với HTTP/1.1, persistent connection thường được dùng để gửi nhiều request tuần tự trên cùng một TCP connection. Keep-alive ở tầng transport hoặc application có thể giúp connection không bị đóng ngay khi tạm idle.

Lợi ích:

- Giảm số lần TCP/TLS handshake.
- Giảm connection churn và TIME_WAIT.
- Giảm CPU và latency cho request lặp lại.
- Có thể tận dụng congestion window và trạng thái transport đã được thiết lập.

Đánh đổi:

- Connection idle vẫn giữ socket và tài nguyên.
- Peer, proxy hoặc load balancer có thể đóng connection theo idle timeout.
- Connection stale có thể khiến request đầu tiên sau idle thất bại.
- Giữ connection quá lâu có thể tạo phân bố tải không đều hoặc giữ backend cũ sau deployment.

Keep-alive cần phối hợp với idle timeout, maximum lifetime, health check và retry policy phù hợp.

## 11. Connection pool là gì?

**Connection pool** là một tập connection đã được tạo và quản lý để nhiều request hoặc task có thể mượn dùng, rồi trả lại pool sau khi hoàn tất.

~~~mermaid
flowchart TD
    R["Request / task"]
    P["Connection pool"]
    A["Connection A"]
    B["Connection B"]
    C["Connection C"]
    S["Remote service"]
    R -->|"acquire"| P
    P --> A
    P --> B
    P --> C
    A --> S
    B --> S
    C --> S
    R -->|"release sau khi xong"| P
~~~

Pool thường quản lý:

- Minimum và maximum connection.
- Số connection idle.
- Hàng đợi request đang chờ connection.
- Connection lifetime và idle timeout.
- Health check hoặc validation trước khi reuse.
- Quy tắc reset session/transaction trước khi trả pool.
- Retry khi connection bị đóng hoặc lỗi.
- Metrics về wait time, usage và saturation.

Pool không làm remote service có khả năng xử lý vô hạn. Nó kiểm soát số connection và chia sẻ chúng giữa các request; khi pool đầy, caller phải chờ, bị reject hoặc dùng chính sách khác.

## 12. Pool size: quá nhỏ và quá lớn đều có hại

Pool quá nhỏ có thể khiến request chờ connection dù server còn capacity. Pool quá lớn có thể tạo quá nhiều connection tới database hoặc service, làm tăng memory, context switching, lock contention và tải backend.

Một số yếu tố cần xem xét:

- Số request đồng thời thực sự cần connection.
- Thời gian giữ connection cho mỗi operation.
- Khả năng xử lý đồng thời của remote service.
- Số instance ứng dụng và tổng pool trên toàn hệ thống.
- Số connection dành cho admin, migration, monitoring và failover.
- Tỷ lệ connection idle so với active.
- Thời gian chờ trong pool và thời gian thực hiện I/O.
- Connection được multiplex hay chỉ phục vụ một request tại một thời điểm.

Ví dụ, 20 instance ứng dụng, mỗi instance có pool tối đa 50, có thể tạo tới 1.000 connection tới database. Cần tính tổng trên toàn fleet, không chỉ nhìn cấu hình của một process.

Không có công thức pool size duy nhất cho mọi hệ thống. Hãy bắt đầu từ concurrency thực tế, giới hạn backend và đo wait time, utilization, throughput cùng tail latency.

## 13. Multiplexing: nhiều luồng logic trên một connection

Multiplexing cho phép nhiều stream hoặc request logic cùng sử dụng một transport connection. HTTP/2 và HTTP/3 là những ví dụ phổ biến ở tầng ứng dụng.

~~~mermaid
flowchart TD
    C["Một transport connection"]
    C --> S1["Stream / request 1"]
    C --> S2["Stream / request 2"]
    C --> S3["Stream / request 3"]
    C --> S4["Stream / request N"]
~~~

Lợi ích:

- Giảm số socket cần thiết cho cùng số request in-flight.
- Giảm handshake và connection churn.
- Cho phép chia sẻ một kết nối đã xác thực.
- Có thể cải thiện utilization khi nhiều request nhỏ.

Đánh đổi:

- Có giới hạn số stream đồng thời.
- Một connection có thể trở thành điểm nóng.
- Flow control và congestion control vẫn có thể giới hạn thông lượng.
- Sự cố một connection có thể ảnh hưởng nhiều stream.
- Với HTTP/2 chạy trên TCP, packet loss có thể gây head-of-line blocking ở tầng transport cho các stream cùng connection; HTTP/3 dùng QUIC để giảm dạng blocking liên stream do mất packet, nhưng vẫn có giới hạn flow control và congestion.

Multiplexing làm thay đổi quan hệ giữa connection count và request concurrency. Cần theo dõi cả connection lẫn stream.

## 14. Keep-alive, pooling và multiplexing giải quyết vấn đề khác nhau

Ba kỹ thuật thường đi cùng nhau nhưng có vai trò riêng:

| Kỹ thuật | Mục tiêu chính | Tác động |
| --- | --- | --- |
| **Keep-alive / persistent connection** | Giữ connection mở để tái sử dụng | Giảm handshake và connection churn |
| **Connection pool** | Quản lý tập connection để nhiều caller mượn | Kiểm soát concurrency, reuse và wait queue |
| **Multiplexing** | Chia sẻ một connection cho nhiều stream/request | Giảm số connection cần thiết cho nhiều request đồng thời |

Một client có thể dùng persistent connection nhưng không có pool; có thể có pool nhiều connection nhưng mỗi connection chỉ xử lý một request tại một thời điểm; hoặc dùng một số connection multiplex nhiều stream.

Cần chọn theo giao thức và semantics của client library, không giả định mọi pool đều hoạt động giống nhau.

## 15. Idle timeout, maximum lifetime và stale connection

Connection được giữ mở lâu có thể bị peer, proxy, firewall hoặc load balancer đóng khi idle. Ứng dụng có thể không biết connection đã stale cho tới khi gửi request tiếp theo.

Các khái niệm cần phân biệt:

- **Idle timeout:** thời gian không có hoạt động trước khi connection bị đóng hoặc loại khỏi pool.
- **Maximum lifetime:** tuổi tối đa của connection kể từ khi tạo.
- **Keepalive probe:** tín hiệu kiểm tra transport peer còn phản hồi hay không.
- **Health validation:** kiểm tra connection có thể dùng theo contract của ứng dụng hay không.
- **Stale connection:** connection được giữ trong pool nhưng không còn dùng được.

Một pool nên phối hợp idle timeout và maximum lifetime với timeout ở proxy, server và database. Nếu client giữ connection lâu hơn middlebox, nó có thể liên tục lấy phải connection đã bị đóng từ xa.

Validation trước khi dùng có chi phí; kiểm tra quá thường xuyên có thể tạo tải phụ. Một số hệ thống chọn phát hiện lỗi khi thực hiện request và xử lý retry an toàn.

## 16. Timeout phải bao phủ cả thời gian chờ connection

Một request có thể tiêu tốn thời gian ở nhiều giai đoạn:

1. Chờ slot trong pool.
2. DNS/service discovery.
3. Connect TCP hoặc QUIC.
4. TLS handshake.
5. Chờ gửi dữ liệu và nhận response.
6. Xử lý retry hoặc chuyển backend.
7. Đọc/ghi dữ liệu và hoàn tất.

~~~mermaid
flowchart LR
    A["Pool wait"] --> B["Resolve / connect"]
    B --> C["TLS handshake"]
    C --> D["Request / response"]
    D --> E["Retry nếu cần"]
    E --> F["Hoàn tất"]
~~~

Nếu mỗi giai đoạn có timeout riêng nhưng không chia sẻ deadline tổng, một request có thể kéo dài lâu hơn mong muốn. Cần xác định deadline end-to-end và phân bổ ngân sách cho từng bước.

Pool acquisition timeout khác connect timeout; connect timeout khác request timeout; idle timeout khác read timeout. Không nên dùng một giá trị timeout cho tất cả mà không hiểu semantics.

## 17. Retry storm và áp lực kết nối

Khi remote service chậm hoặc lỗi, nhiều client có thể cùng retry. Retry tạo thêm connection, handshake và request, làm backend vốn đang quá tải càng khó phục hồi.

Một số nguyên tắc:

- Retry chỉ lỗi có khả năng tạm thời và operation an toàn để retry.
- Dùng exponential backoff và jitter để phân tán thời điểm thử lại.
- Giới hạn số lần retry và tổng deadline.
- Không tạo connection mới cho mỗi lần retry nếu pool/reuse còn phù hợp.
- Giới hạn concurrency của retry.
- Dùng circuit breaker hoặc load shedding khi downstream không khỏe.
- Ưu tiên phục hồi tải bình thường trước khi cho retry backlog chạy lại.

Retry không có idempotency có thể tạo side effect trùng. Với connection bị reset sau khi gửi request, client có thể không biết server đã xử lý hay chưa; cần request ID hoặc cơ chế tra cứu kết quả.

## 18. Admission control và giới hạn request in-flight

Connection limit và request limit nên được tách biệt. Một HTTP/2 connection có thể mang nhiều stream; một database connection thường chỉ cho phép một số operation theo semantics driver; một service có thể có connection rảnh nhưng CPU đã bão hòa.

**Admission control** quyết định có nhận thêm công việc hay không dựa trên capacity hiện tại.

Các cơ chế:

- Semaphore giới hạn request in-flight.
- Giới hạn stream đồng thời trên connection.
- Giới hạn connection pool.
- Per-tenant quota.
- Queue bounded với thời gian chờ tối đa.
- Reject sớm khi quá tải.
- Load shedding theo mức ưu tiên.

Mục tiêu là giữ hệ thống trong vùng có thể xử lý, thay vì nhận vô hạn rồi để latency và memory tăng tới khi sụp đổ.

## 19. Queueing và Little's Law

Một quan hệ hữu ích trong hệ thống ổn định là **Little's Law**:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang ở trong hệ thống.
- \(\lambda\) là throughput trung bình, số công việc hoàn tất mỗi đơn vị thời gian.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Nếu throughput giữ nguyên nhưng thời gian chờ tăng, số request/connection đang chiếm tài nguyên cũng tăng. Đây là lý do backend chậm có thể làm số connection in-flight tăng nhanh dù lượng request đến không đổi.

Ví dụ, nếu hệ thống hoàn tất trung bình 200 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang tồn tại xấp xỉ 50. Nếu thời gian tăng lên 2 giây mà throughput vẫn 200/giây, số request trung bình có thể lên khoảng 400.

Little's Law mô tả trung bình trong điều kiện phù hợp; nó không tự dự đoán burst, tail latency hoặc giới hạn capacity.

## 20. TLS và chi phí thiết lập kết nối bảo mật

TLS handshake có thể tiêu tốn CPU, round trip và bộ nhớ. Một kết nối mới có thể cần xác thực certificate, thương lượng cipher suite và thiết lập session keys. Session resumption có thể giảm một phần chi phí, nhưng không làm handshake biến mất trong mọi trường hợp.

Tái sử dụng connection TLS giúp amortize chi phí handshake qua nhiều request. Tuy nhiên, connection lâu sống cũng có thể giữ session và tài nguyên lâu hơn; deployment, certificate rotation hoặc thay đổi policy có thể cần giới hạn lifetime và tái kết nối có kiểm soát.

Cần đo:

- Thời gian DNS/connect/TLS riêng biệt.
- Tỷ lệ handshake mới so với reuse/resumption.
- CPU crypto.
- Lỗi certificate và handshake.
- Connection lifetime và số request trên mỗi connection.

Không nên vô hiệu hóa TLS hoặc hạ bảo mật chỉ để giảm connection setup cost. Hãy tối ưu reuse, session resumption và kiến trúc phù hợp.

## 21. Connection pool tới database

Database connection thường đắt hơn một socket TCP đơn giản vì có thể gắn với authentication, session variables, transaction state, prepared statement cache và tài nguyên backend.

Một pool database cần bảo đảm:

- Connection được reset về trạng thái sạch trước khi trả pool.
- Transaction dang dở được rollback hoặc xử lý rõ.
- Connection lỗi/stale được loại bỏ.
- Không giữ connection trong lúc thực hiện công việc CPU dài không cần database.
- Không chia sẻ một connection đồng thời nếu driver/database không hỗ trợ.
- Tổng pool trên mọi application instance không vượt capacity database.
- Có pool riêng hoặc quota cho migration, admin và background task nếu cần.

Nếu pool cạn, request có thể chờ dù database vẫn phản hồi. Nếu pool quá lớn, database có thể tốn tài nguyên cho session nhàn rỗi và chuyển context. Pool sizing phải dựa trên concurrency thực tế và khả năng backend.

## 22. Connection reuse trong proxy và service mesh

Proxy hoặc service mesh có thể duy trì pool connection tới backend và tái sử dụng chúng cho nhiều client request. Nó giúp giảm kết nối backend và tập trung retry, timeout, circuit breaker hoặc load balancing.

Nhưng cần phân biệt:

- Client-to-proxy connections.
- Proxy-to-backend connections.
- Request/stream đang in-flight.
- Connection đang idle trong pool.
- Connection bị draining khi backend rời khỏi service.
- Connection mới được tạo sau endpoint rotation hoặc deployment.

Một proxy có thể giữ connection tới backend cũ sau khi service discovery cập nhật. Graceful draining cần ngừng cấp request mới, chờ request đang chạy hoàn tất trong deadline rồi đóng connection.

Nếu proxy retry request, phải hiểu request có idempotent không và side effect đã xảy ra ở backend chưa. Retry ở nhiều tầng có thể nhân số lần gọi ngoài dự kiến.

## 23. Graceful shutdown và connection draining

Khi process hoặc backend cần dừng, đóng tất cả connection ngay lập tức có thể làm mất request đang xử lý. Graceful shutdown thường gồm:

1. Ngừng nhận connection hoặc request mới.
2. Đánh dấu instance không còn nhận traffic mới.
3. Ngừng cấp connection từ pool cho operation mới.
4. Cho request/stream đang chạy thời gian hoàn tất.
5. Hủy hoặc từ chối công việc vượt quá shutdown deadline.
6. Đóng connection và release tài nguyên còn lại.
7. Flush log/metrics hoặc trạng thái cần thiết.

~~~mermaid
stateDiagram-v2
    [*] --> Serving
    Serving --> Draining: Ngừng nhận việc mới
    Draining --> Waiting: Chờ request đang chạy
    Waiting --> Closing: Hết việc hoặc hết deadline
    Closing --> Stopped: Close connection và release
    Stopped --> [*]
~~~

Draining cần phối hợp giữa load balancer, proxy, server và client. Nếu chỉ dừng process mà không cập nhật routing hoặc chờ in-flight request, client có thể gặp reset và retry.

## 24. Quan sát connection pressure

Để hiểu hệ thống chạm giới hạn ở đâu, cần đo cả số lượng, trạng thái, thời gian và lỗi.

| Nhóm metric | Chỉ số nên theo dõi | Ý nghĩa |
| --- | --- | --- |
| Connection | Active, idle, opening, closing, failed | Quy mô và churn |
| Pool | In-use, idle, pending acquire, wait time, timeout | Pool saturation |
| TCP | State counts, retransmission, reset, TIME_WAIT, CLOSE_WAIT | Transport behavior |
| Listener | Accept rate, backlog pressure, handshake failures | Khả năng tiếp nhận |
| Ports | Ephemeral port usage, bind/connect failures | Áp lực port |
| Kernel/process | FD/handle count, socket memory, limits | Ngân sách tài nguyên |
| Application | In-flight requests/streams, queue depth, latency | Tải logic |
| TLS | Handshake rate, duration, failure, resumption | Chi phí bảo mật |
| Downstream | Connection quota, session count, throttling | Giới hạn phía dịch vụ đích |

Không chỉ nhìn average. P95/P99 wait time, connection lifetime, queue age và burst rate thường giúp phát hiện vấn đề trước khi tổng số connection chạm ngưỡng.

## 25. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Không tạo được socket mới | FD/handle hoặc ephemeral port cạn | Process limits, port range, TIME_WAIT |
| Client connect timeout | Backlog, network, firewall hoặc server quá tải | SYN/accept metrics, packet loss, server CPU |
| Pool acquire timeout | Pool quá nhỏ hoặc connection giữ quá lâu | In-use, pending, wait duration, leak |
| Nhiều CLOSE_WAIT | Ứng dụng chưa close sau khi peer đóng | Socket owner, cleanup path, thread/task |
| Nhiều TIME_WAIT | Connection churn cao | New connection rate, reuse, close pattern |
| Nhiều reset/stale connection | Idle timeout không khớp, peer/proxy đóng | Timeout config, validation, retry |
| Database từ chối connection | Vượt session quota hoặc DB quá tải | Tổng pool trên fleet, DB connection metrics |
| Latency tăng khi traffic burst | Queueing, handshake hoặc backend saturation | Pool wait, accept rate, TLS time, queue age |
| CPU tăng dù request không tăng | Retry storm, reconnect hoặc TLS handshake | Retry rate, connection creation rate |
| Memory tăng theo thời gian | Pool/queue không giới hạn, buffer hoặc session leak | Active/idle connection, heap/native memory |

Các lệnh quan sát phụ thuộc OS và quyền quản trị. Trên Linux, những công cụ như ss, lsof, /proc và thống kê hệ thống có thể giúp xem socket, FD và trạng thái TCP. Trên Windows, công cụ như Get-NetTCPConnection, Resource Monitor hoặc Process Explorer có thể cung cấp góc nhìn tương tự.

## 26. Capacity planning và giới hạn an toàn

Để ước tính capacity, cần xác định:

- Số instance và số worker mỗi instance.
- Pool max trên từng instance.
- Số connection tối đa tới mỗi downstream.
- Số request/stream in-flight trên mỗi connection.
- Tỷ lệ connection active/idle.
- Buffer memory trung bình cho mỗi socket.
- TLS/session overhead.
- FD/handle dành cho tài nguyên ngoài mạng.
- Headroom cho deployment, failover, retry và burst.
- Giới hạn của NAT, firewall, load balancer và remote service.

Một phép tính đơn giản cho tổng pool:

~~~text
total_possible_connections =
    application_instances * pool_max_per_instance
~~~

Nếu một service có 12 instance và mỗi instance có pool max 40, tổng lý thuyết là 480 connection. Nếu rolling deployment tạm thời chạy thêm 4 instance, tổng có thể tăng lên 640. Phải tính cả peak replica và pool phụ trợ.

Không đặt max pool đúng bằng quota remote service. Cần dành headroom cho admin, monitoring, migration, failover và những client khác. Cũng cần thử tải với tình huống mất một backend để xem connection có dồn sang backend còn lại hay không.

## 27. Những nhầm lẫn cần tránh

**“Mỗi request cần một TCP connection.”** Không. Persistent connection và multiplexing có thể mang nhiều request trên cùng connection.

**“Tăng max connection luôn tăng throughput.”** Không. Backend, CPU, memory hoặc lock contention có thể là bottleneck; nhiều connection hơn có thể làm hệ thống chậm hơn.

**“Socket đã close thì tài nguyên mạng biến mất ngay.”** Không. TIME_WAIT, NAT và connection tracking có thể giữ state thêm một thời gian.

**“TIME_WAIT luôn là leak.”** Không. Nó là trạng thái TCP hợp lệ; cần đánh giá cùng connection churn và giới hạn port.

**“CLOSE_WAIT giống TIME_WAIT.”** Không. CLOSE_WAIT thường cho biết peer đã đóng nhưng ứng dụng local chưa hoàn tất close.

**“Pool càng lớn càng tốt.”** Không. Pool lớn có thể vượt quota backend và tăng memory/context switching.

**“Keep-alive đảm bảo connection luôn sống.”** Không. Peer hoặc middlebox có thể đóng connection khi idle hoặc theo policy.

**“Multiplexing xóa mọi giới hạn connection.”** Không. Nó giảm socket cần thiết nhưng vẫn có giới hạn stream, flow control, CPU và connection failure domain.

**“Send request thành công nghĩa server đã commit.”** Không. Connection write thành công chỉ nói dữ liệu được chấp nhận ở một tầng; response/ack và transaction semantics mới xác định kết quả nghiệp vụ.

**“Retry giúp hệ thống tự phục hồi.”** Không. Retry thiếu backoff, jitter, deadline và idempotency có thể tạo retry storm.

**“Connection pool giải quyết mọi vấn đề tài nguyên.”** Không. Pool chỉ quản lý connection; request queue, thread, buffer, descriptor, downstream quota và memory vẫn cần giới hạn riêng.

## 28. Quy trình thiết kế và vận hành connection

1. Liệt kê các loại connection: inbound, outbound, database, proxy, service-to-service và control channel.
2. Xác định tài nguyên mỗi connection chiếm ở application, process, OS và network.
3. Thu thập giới hạn ở từng lớp, gồm FD/handle, ephemeral port, backlog, conntrack và remote quota.
4. Chọn persistent connection, pooling hoặc multiplexing theo giao thức.
5. Đặt pool max, idle timeout, maximum lifetime và acquire timeout có headroom.
6. Đặt giới hạn request/stream in-flight và queue capacity.
7. Thiết kế backpressure, admission control và load shedding.
8. Dùng deadline end-to-end, retry có giới hạn, backoff, jitter và idempotency.
9. Thiết kế health validation, stale connection handling và graceful draining.
10. Theo dõi connection creation rate, pool wait, TCP state, FD/handle, queue age và downstream saturation.
11. Load test cả steady state, burst, backend failure và rolling deployment.
12. Điều chỉnh theo bằng chứng đo được, sau đó xác minh không chuyển bottleneck sang lớp khác.

## 29. Ghi nhớ

Kết nối mạng là một tài nguyên có chi phí ở nhiều lớp: ứng dụng, process, kernel, network middlebox và dịch vụ đích. Giới hạn hiệu lực có thể đến từ FD/handle, ephemeral port, listen backlog, connection tracking, memory, CPU hoặc quota remote service.

**Tái sử dụng kết nối** qua keep-alive và connection pool giúp giảm handshake và connection churn. **Multiplexing** cho phép nhiều stream dùng chung một transport connection. Nhưng reuse và multiplexing vẫn cần giới hạn lifetime, idle timeout, stream concurrency, backpressure và graceful shutdown.

Khi vận hành, hãy nhớ:

1. **Đếm đúng thứ cần giới hạn:** socket, connection, stream, request in-flight và worker là những đại lượng khác nhau.
2. **Tính tổng trên toàn hệ thống:** pool của nhiều instance cộng lại, kể cả lúc scale hoặc rolling deployment.
3. **Giảm connection churn:** reuse khi phù hợp, nhưng loại stale connection và xử lý timeout đúng cách.
4. **Giữ tải trong capacity:** bounded pool/queue, admission control, backpressure và load shedding.
5. **Retry có kiểm soát:** deadline, backoff, jitter, idempotency và circuit breaker.
6. **Đo trước khi tăng giới hạn:** theo dõi TCP state, FD/handle, pool wait, queue age, TLS handshake và remote quota.

Mục tiêu là duy trì đủ kết nối để phục vụ công việc đồng thời mà không làm cạn tài nguyên hoặc đẩy hệ thống vào trạng thái quá tải. Đây là bài toán vận hành của runtime và phần mềm nói chung, không phụ thuộc một ngôn ngữ lập trình cụ thể.
