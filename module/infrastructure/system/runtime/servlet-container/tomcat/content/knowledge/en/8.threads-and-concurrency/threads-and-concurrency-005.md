# Hàng đợi socket, hàng đợi tác vụ và giới hạn tài nguyên

## 1. Vì sao cần phân biệt các loại hàng đợi?

Khi Tomcat nhận nhiều kết nối và request hơn khả năng xử lý hiện tại, công việc có thể phải chờ ở nhiều tầng. Một kết nối TCP mới có thể chờ trong hàng đợi của hệ điều hành; một socket đã được Tomcat nhận có thể chờ sự kiện I/O; một tác vụ xử lý request có thể chờ worker thread; và chính request đang chạy có thể tiếp tục chờ database hoặc dịch vụ bên ngoài.

Các hàng đợi này giữ những loại công việc khác nhau và chịu những giới hạn khác nhau. Nếu chỉ tăng `acceptCount` khi thread pool bị bão hòa, hệ thống có thể giữ thêm kết nối chờ nhưng không tăng năng lực xử lý. Nếu chỉ tăng `maxThreads`, ứng dụng có thể tạo quá nhiều truy vấn đồng thời đến database và làm cạn connection pool. Muốn điều chỉnh đúng, cần xác định request đang chờ ở tầng nào.

Trong Tomcat, các giới hạn quan trọng thường gặp là:

| Thành phần | Giới hạn tiêu biểu | Kiểm soát điều gì? |
|---|---|---|
| Hàng đợi TCP của hệ điều hành | `acceptCount` cùng giới hạn kernel | Số kết nối mới có thể chờ được accept. |
| Số kết nối Tomcat quản lý | `maxConnections` | Số connection đồng thời mà Endpoint có thể quản lý. |
| Bộ xử lý request | `maxThreads` hoặc Executor | Số tác vụ có thể được xử lý đồng thời bằng worker thread. |
| Hàng đợi tác vụ | `maxQueueSize` của Executor | Số tác vụ có thể chờ worker xử lý. |
| Tài nguyên hệ điều hành | File descriptor, bộ nhớ, CPU, socket | Giới hạn vật lý và giới hạn của tiến trình/máy chủ. |
| Tài nguyên phụ thuộc | Connection pool database, HTTP client pool, thread pool ứng dụng | Số thao tác đồng thời mà các dịch vụ phụ trợ có thể tiếp nhận. |

Không có một con số duy nhất đại diện cho “sức chứa Tomcat”. Năng lực thực tế là kết quả của các giới hạn này, thời gian xử lý request và khả năng của những dependency phía sau.

## 2. Đường đi của kết nối và request trong Tomcat NIO

Với HTTP/1.1 Connector dùng NIO, Tomcat sử dụng acceptor để nhận kết nối, poller để theo dõi sự kiện socket và worker thread để xử lý công việc request. Sơ đồ khái quát:

```text
Client
  |
  | TCP handshake
  v
Hàng đợi TCP của hệ điều hành
  |  SYN backlog / completed accept queue
  |  (acceptCount là backlog yêu cầu cho socket listen)
  v
Acceptor của Tomcat
  |
  | accept socket, kiểm tra giới hạn kết nối
  v
NIO Endpoint / Poller
  |  Theo dõi socket và sự kiện đọc/ghi
  |  Kết nối nhàn rỗi không cần giữ worker thread liên tục
  v
Phân tích HTTP / tạo tác vụ xử lý
  |
  v
Hàng đợi tác vụ của Executor
  |  maxQueueSize
  v
Worker threads
  |  maxThreads
  v
Servlet / Filter / ứng dụng
  |
  v
Database, HTTP client pool, message broker...
```

Đây là sơ đồ khái niệm; chi tiết nội bộ thay đổi theo phiên bản Tomcat, loại Connector và cách cấu hình Executor. NIO và NIO2 có cơ chế I/O khác nhau, nhưng vẫn cần phân biệt số kết nối, sự kiện I/O, tác vụ được xếp hàng và luồng thực thi ứng dụng.

Một socket đã được accept không đồng nghĩa với một request đang chạy. Kết nối HTTP keep-alive có thể ở trạng thái nhàn rỗi để chờ request tiếp theo. Với NIO, Tomcat có thể theo dõi nhiều socket nhàn rỗi bằng poller mà không cần dành riêng một worker thread cho mỗi socket trong toàn bộ thời gian chờ. Tuy vậy, mỗi socket vẫn tiêu thụ file descriptor, bộ nhớ và một phần giới hạn `maxConnections`.

Khi request đến trên một kết nối đã mở, Tomcat đọc dữ liệu, phân tích message và đưa công việc xử lý vào cơ chế thực thi. Worker thread chạy filter, servlet và code ứng dụng; nếu ứng dụng gọi database đồng bộ, thread có thể tiếp tục bị chiếm trong lúc chờ database.

## 3. Hàng đợi TCP: SYN backlog và accept backlog

Trước khi Tomcat có thể xử lý một socket, TCP phải thiết lập kết nối. Trên Linux, có thể phân biệt hai hàng đợi ở phía server:

- **SYN backlog:** giữ trạng thái của những kết nối đang trong quá trình bắt tay TCP, chưa hoàn tất. Nó chịu ảnh hưởng bởi các thiết lập kernel như `tcp_max_syn_backlog` và cơ chế SYN cookies.
- **Completed accept queue:** giữ những kết nối đã hoàn tất TCP handshake nhưng ứng dụng server chưa gọi `accept()` để nhận. Đây là hàng đợi mà tham số backlog của socket listen tác động đến.

`acceptCount` của Tomcat chỉ định độ dài backlog được yêu cầu khi tạo server socket. Giá trị thực tế có thể bị hệ điều hành giới hạn, ví dụ bởi `net.core.somaxconn` trên Linux. Vì vậy, đặt `acceptCount="1000"` không đảm bảo kernel thực sự giữ được 1.000 kết nối chờ; cần kiểm tra giới hạn của hệ điều hành và loại endpoint.

`acceptCount` không phải số request HTTP được xếp hàng. Nó cũng không phải số worker thread hay số connection tối đa mà Tomcat quản lý. Khi hàng đợi accept đầy, kết nối mới có thể bị từ chối, bị reset hoặc chờ đến timeout tùy hệ điều hành, client và tình trạng mạng.

Ví dụ cấu hình Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8192"
    acceptCount="200"
    connectionTimeout="20000" />
```

Các giá trị trên chỉ minh họa. Backlog phù hợp phụ thuộc tốc độ kết nối mới, thời gian accept, giới hạn kernel và khả năng phục vụ phía sau. Tăng backlog có thể giúp hấp thụ một đợt kết nối đến ngắn, nhưng nếu server đã quá tải kéo dài, nó chỉ làm client chờ lâu hơn trước khi nhận lỗi.

## 4. `maxConnections`: giới hạn số socket đồng thời

`maxConnections` xác định số kết nối đồng thời tối đa mà Tomcat Endpoint quản lý. Đây là giới hạn connection, không phải số request được chạy đồng thời. Một client có thể mở kết nối keep-alive rồi để socket nhàn rỗi; socket đó vẫn chiếm một connection slot dù không có servlet thread đang xử lý request.

Khi số kết nối đạt `maxConnections`, Endpoint hạn chế việc nhận thêm kết nối. Các kết nối mới có thể phải chờ ở tầng TCP backlog; khi backlog đầy, client có thể gặp lỗi kết nối hoặc timeout. Cách xử lý chi tiết phụ thuộc loại Connector và hệ điều hành.

Ví dụ, nếu `maxConnections` là 8.000 và có 7.000 socket keep-alive đang nhàn rỗi, chỉ còn khoảng 1.000 slot cho các kết nối mới trước khi chạm giới hạn. Điều đó không có nghĩa Tomcat đang xử lý 7.000 request. Số worker thread bận có thể chỉ là vài chục.

Khi chọn `maxConnections`, hãy tính đến:

- Số client đồng thời và số connection mỗi client mở.
- Tỷ lệ kết nối keep-alive nhàn rỗi và thời gian `keepAliveTimeout`.
- Số kết nối backend do reverse proxy mở đến Tomcat.
- File descriptor giới hạn cho tiến trình và toàn hệ thống.
- Bộ nhớ native, socket buffer và tài nguyên kernel cho mỗi connection.
- Khả năng xử lý của thread pool và dependency phía sau.

Đặt `maxConnections` quá cao có thể khiến tiến trình giữ nhiều socket và file descriptor hơn khả năng máy chủ. Đặt quá thấp có thể làm từ chối kết nối dù CPU và worker thread còn rảnh. Cần quan sát số connection thực tế thay vì chỉ dựa vào số client hoặc số request mỗi giây.

## 5. `maxThreads`: số request worker có thể xử lý đồng thời

`maxThreads` là giới hạn số worker thread dùng để xử lý request khi Connector sử dụng thread pool nội bộ. Mỗi thread có thể chạy filter, servlet, gọi dịch vụ bên ngoài hoặc chờ I/O đồng bộ. Nếu tất cả thread đều bận, công việc mới phải chờ cơ chế xếp hàng hoặc không thể được tiếp nhận ngay.

Ví dụ Connector không tham chiếu Executor riêng:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="200" />
```

`minSpareThreads` đặt số worker nhàn rỗi tối thiểu mà thread pool cố duy trì theo cơ chế của Connector. `maxThreads` không đồng nghĩa số kết nối tối đa; với NIO, nhiều connection nhàn rỗi có thể được theo dõi mà không cần một thread xử lý riêng cho từng connection.

Tăng `maxThreads` có thể tăng concurrency nếu CPU và dependency còn dư năng lực. Nhưng nếu request thường chờ database, tăng thread có thể tạo thêm nhiều truy vấn đồng thời, làm connection pool cạn nhanh hơn và tăng tải lên database. Nếu CPU đã bão hòa, nhiều thread hơn còn có thể tăng context switching và giảm throughput.

Khi thread pool bão hòa, cần xác định thread đang làm gì:

- Nếu thread tiêu thụ CPU, kiểm tra thuật toán, serialization, nén, xử lý JSON hoặc vòng lặp tốn CPU.
- Nếu thread chờ database, kiểm tra pool size, query latency, lock và số connection khả dụng.
- Nếu thread chờ HTTP client, kiểm tra timeout, pool đến dịch vụ ngoài và độ trễ dependency.
- Nếu thread bị giữ bởi khóa, xem thread dump để tìm deadlock hoặc contention.

Thread dump tại nhiều thời điểm giúp phân biệt thread đang làm việc, chờ I/O hay mắc kẹt. Một ảnh chụp duy nhất có thể không đủ để xác định xu hướng.

## 6. Hàng đợi tác vụ và Executor

Tomcat có thể dùng Executor dùng chung cho nhiều Connector. Khi Connector tham chiếu Executor bằng thuộc tính `executor`, các tác vụ xử lý request được gửi đến thread pool đó. Với `org.apache.catalina.core.StandardThreadExecutor`, các thuộc tính quan trọng gồm `maxThreads`, `minSpareThreads`, `maxQueueSize`, `maxIdleTime` và `namePrefix`.

Ví dụ khai báo Executor trong `Service` trước Connector tham chiếu nó:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatThreadPool"
        namePrefix="tomcat-exec-"
        maxThreads="200"
        minSpareThreads="25"
        maxQueueSize="300"
        maxIdleTime="60000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatThreadPool"
        maxConnections="8192"
        acceptCount="200" />
</Service>
```

Trong ví dụ này, `maxQueueSize="300"` giới hạn số tác vụ có thể chờ trong hàng đợi của Executor. Khi cấu hình Connector dùng Executor riêng, thuộc tính `maxThreads` và `minSpareThreads` trên Connector không điều khiển thread pool đó; hãy cấu hình giới hạn trên chính Executor.

Hàng đợi tác vụ hấp thụ chênh lệch ngắn hạn giữa tốc độ task đến và tốc độ worker hoàn thành. Nếu task đến lâu dài nhanh hơn tốc độ xử lý, hàng đợi sẽ đầy. Khi đó task mới có thể bị từ chối, request thất bại hoặc kết nối bị đóng tùy vị trí và thời điểm quá tải.

Một hàng đợi quá lớn không làm hệ thống xử lý nhanh hơn. Nó giữ thêm request chờ, làm tăng thời gian phản hồi và bộ nhớ sử dụng. Client có thể timeout trước khi task bắt đầu chạy, trong khi Tomcat vẫn giữ task cũ trong queue. Điều này làm tăng công việc vô ích và tạo hiệu ứng dồn tải khi hệ thống hồi phục.

Nên đặt queue có giới hạn dựa trên độ trễ chờ tối đa có thể chấp nhận. Nếu thời gian xử lý trung bình là 100 ms và có 200 worker bận, queue 300 task đã có thể tạo thời gian chờ đáng kể khi toàn bộ worker bị giữ lâu. Con số thực tế phải dựa trên phân phối latency, không chỉ trung bình.

## 7. Phân biệt bốn giới hạn thường bị nhầm

| Tham số | Giới hạn | Khi chạm giới hạn, điều gì xảy ra? |
|---|---|---|
| `acceptCount` | Backlog kết nối TCP chờ accept do OS quản lý. | Kết nối mới có thể bị từ chối hoặc timeout khi queue đầy. |
| `maxConnections` | Số kết nối mà Tomcat Endpoint quản lý cùng lúc. | Tomcat hạn chế accept connection mới; chúng có thể chờ ở backlog. |
| `maxThreads` | Số worker xử lý tác vụ đồng thời. | Task mới phải chờ queue hoặc bị từ chối khi không còn khả năng tiếp nhận. |
| `maxQueueSize` | Số task chờ trong Executor. | Task mới có thể bị reject khi queue đầy và pool đã đạt giới hạn thread. |

Ví dụ một instance có:

- `maxConnections=5000`
- `maxThreads=200`
- `maxQueueSize=300`
- `acceptCount=100`

Các con số này không có nghĩa hệ thống xử lý được 5.000 request đồng thời. Tomcat có thể giữ tối đa khoảng 5.000 connection, có tối đa 200 worker thực thi cùng lúc và một số lượng task chờ được giới hạn bởi Executor. Các kết nối mới vượt giới hạn connection có thể chờ ở backlog TCP. Số request thực tế được xử lý còn phụ thuộc HTTP/2 stream, async processing, thời gian request và cấu hình khác.

Với HTTP/2, một TCP connection có thể mang nhiều stream đồng thời. Do đó `maxConnections` không phải giới hạn trực tiếp số HTTP/2 request/stream đang hoạt động. Cần xem thêm giới hạn stream của HTTP/2 và cơ chế thực thi request trong phiên bản Tomcat đang chạy.

## 8. Backpressure và hành vi khi quá tải

Backpressure là cách hệ thống làm chậm, giới hạn hoặc từ chối công việc mới khi một tầng phía sau không còn khả năng tiếp nhận. Tomcat có nhiều giới hạn hỗ trợ kiểm soát áp lực, nhưng không tự động tạo ra một chính sách backpressure hoàn chỉnh cho toàn ứng dụng.

Khi tải tăng, có thể quan sát các tình huống:

1. Hàng đợi accept tăng vì tốc độ kết nối mới cao hơn tốc độ Tomcat accept.
2. Connection count tiến sát `maxConnections`, khiến connection mới phải chờ hoặc thất bại.
3. Worker thread bận gần `maxThreads`, task queue tăng.
4. Queue đầy, task bị reject hoặc request timeout.
5. Database pool hoặc HTTP client pool cạn, worker thread bị giữ lâu hơn và queue tiếp tục tăng.

Một chính sách tốt cần giới hạn cả số công việc đang chạy lẫn số công việc chờ. Khi quá tải kéo dài, từ chối sớm bằng lỗi phù hợp thường tốt hơn giữ request quá lâu rồi timeout. Ở tầng ứng dụng hoặc API gateway, có thể áp dụng rate limit, bulkhead, circuit breaker, request deadline và giới hạn concurrency theo loại endpoint.

Không phải mọi lỗi quá tải đều trả `503`. Nếu TCP connection chưa được accept, client có thể nhận connection refused/reset hoặc timeout. Nếu request đã vào HTTP processing, ứng dụng hoặc proxy có thể trả `429` cho giới hạn theo client hoặc `503` cho năng lực dịch vụ tạm thời không đủ. Hãy thiết kế client retry có backoff và jitter; retry tức thì có thể khuếch đại quá tải.

## 9. Tính toán sơ bộ concurrency và queue

Có thể dùng định luật Little để ước lượng số request đồng thời trung bình:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là số request trung bình đang ở trong hệ thống.
- `λ` là throughput (request/giây).
- `W` là thời gian trung bình một request ở trong hệ thống (giây).

Ví dụ hệ thống xử lý 600 request/giây, thời gian response trung bình 0,2 giây:

\[
L = 600 \times 0.2 = 120
\]

Trung bình có khoảng 120 request đang ở trong hệ thống. Đây không phải khuyến nghị đặt `maxThreads=120`: cần cộng headroom cho burst, biến động latency, request dài và các công việc không đồng nhất. Đồng thời phải kiểm tra CPU và khả năng của database.

Nếu thời gian xử lý tăng từ 0,2 lên 1 giây trong khi arrival rate vẫn 600 request/giây, số request trung bình trong hệ thống tăng lên 600. Nếu worker pool chỉ có 200 thread, queue hoặc timeout sẽ tăng nhanh. Khi dependency chậm, tăng thread không nhất thiết giúp; điều cần làm có thể là giảm concurrency, tối ưu query, đặt deadline hoặc trả lỗi sớm.

Để ước lượng queue, cần xem thời gian chờ tối đa chấp nhận được. Một queue 500 task có thể quá lớn nếu client timeout sau 2 giây và mỗi task cần 100 ms worker time trong điều kiện bình thường. Hãy dùng tải thử và phân phối latency để chọn giới hạn, sau đó quan sát p95/p99 queue wait trong production.

## 10. Các giới hạn tài nguyên của hệ điều hành

Tomcat có thể được cấu hình với số connection và thread lớn, nhưng hệ điều hành vẫn giới hạn tài nguyên mà tiến trình có thể sử dụng.

**File descriptor**

Mỗi TCP socket thường chiếm một file descriptor. Ngoài socket, tiến trình còn cần descriptor cho log, file cấu hình, WAR, JAR, pipe và các tài nguyên khác. Trên Linux, giới hạn thường được kiểm tra bằng:

```bash
ulimit -n
cat /proc/<PID>/limits
ls /proc/<PID>/fd | wc -l
```

Giới hạn của service chạy dưới systemd có thể khác terminal shell; cần kiểm tra đúng PID và cấu hình unit. Khi chạm giới hạn, log có thể xuất hiện lỗi `Too many open files`, Connector không accept được connection hoặc ứng dụng không mở được file.

**Socket và backlog của kernel**

Trên Linux, có thể xem một số giới hạn mạng:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
```

`somaxconn` ảnh hưởng trần backlog accept được kernel cho phép; `tcp_max_syn_backlog` liên quan hàng đợi bắt tay chưa hoàn tất. Đây là hai vấn đề khác nhau và không thể thay thế bằng việc chỉ tăng `acceptCount`.

**Bộ nhớ và CPU**

Mỗi connection tiêu thụ bộ nhớ kernel cho socket buffer và bộ nhớ trong tiến trình. Mỗi worker thread cần stack và metadata; request đang chạy còn giữ object, buffer và dữ liệu ứng dụng. Tăng `maxConnections`, `maxThreads` và `maxQueueSize` cùng lúc có thể làm tăng bộ nhớ đáng kể.

CPU cũng là giới hạn chung. Nếu CPU đã bão hòa, tăng số thread không tạo thêm năng lực xử lý; nó có thể tăng context switching. Theo dõi CPU utilization, run queue, GC pause, RSS và heap để xác định nút thắt.

## 11. Giới hạn tài nguyên phía sau Tomcat

Một request thường đi qua nhiều pool: Tomcat worker thread, datasource pool, HTTP client pool, message producer hoặc executor riêng của ứng dụng. Các pool cần có giới hạn phù hợp với nhau.

Ví dụ, Tomcat có 200 worker thread nhưng datasource chỉ cho phép 30 connection. Nếu phần lớn request đều cần database, nhiều thread sẽ chờ lấy connection. Việc tăng worker lên 400 có thể làm tăng số thread chờ mà không tăng throughput database.

Một số nguyên tắc:

- Đặt tổng số connection database từ tất cả Tomcat instance không vượt quá ngân sách database.
- Dùng timeout lấy connection và timeout query để thread không chờ vô hạn.
- Dùng HTTP client connection pool riêng với giới hạn theo dependency.
- Đặt deadline cho request và truyền deadline đến lời gọi downstream nếu thư viện hỗ trợ.
- Dùng bulkhead để một dependency chậm không chiếm hết worker của mọi chức năng.
- Đảm bảo queue ở các tầng không cộng dồn thành một chuỗi chờ rất dài.

Nếu mỗi tầng đều có queue lớn, request có thể chờ ở Tomcat, rồi chờ tiếp ở datasource, rồi chờ ở database. Tổng thời gian chờ có thể vượt timeout của client dù từng queue riêng lẻ có vẻ chưa đầy. Thiết kế nên ưu tiên queue ngắn, deadline rõ ràng và phản hồi sớm.

## 12. Điều chỉnh timeout và keep-alive cùng giới hạn connection

`connectionTimeout` điều khiển thời gian chờ dữ liệu request ban đầu theo cấu hình Connector; `keepAliveTimeout` điều khiển thời gian Tomcat chờ request tiếp theo trên kết nối persistent sau response trước. Hai timeout này có vai trò khác nhau.

Nếu `keepAliveTimeout` quá dài, nhiều client nhàn rỗi có thể giữ connection slot và file descriptor lâu hơn cần thiết. Nếu quá ngắn, client phải tạo kết nối mới thường xuyên, làm tăng TCP/TLS handshake và áp lực lên accept path. Cần chọn theo mẫu request giữa các client và timeout của proxy phía trước.

Khi dùng reverse proxy, timeout của proxy và Tomcat phải tương thích. Nếu proxy giữ backend connection lâu hơn Tomcat, proxy có thể thử dùng socket đã bị Tomcat đóng. Nếu proxy timeout ngắn hơn nhiều, request có thể bị hủy trong khi Tomcat vẫn tiếp tục xử lý. Hãy đối chiếu timeout nhàn rỗi, timeout request và cơ chế hủy request trên cả hai phía.

## 13. Giám sát hàng đợi và dấu hiệu quá tải

Không nên chỉ nhìn CPU hoặc số thread tổng. Hãy theo dõi các nhóm metric sau:

| Nhóm | Metric cần quan sát | Dấu hiệu cảnh báo |
|---|---|---|
| Connection | Số connection hiện tại, connection tối đa, số lần accept, connection bị đóng | Tiến sát `maxConnections`, tăng connection refused/reset |
| TCP backlog | Listen queue, số lần overflow/drop theo hệ điều hành | Queue thường xuyên chạm giới hạn, tăng overflow |
| Thread pool | Current thread count, busy threads, max threads | Busy threads duy trì gần giới hạn |
| Executor queue | Queue size, remaining capacity, rejected task | Queue tăng liên tục hoặc gần đầy |
| Request | Throughput, p50/p95/p99 latency, error rate | Latency tăng cùng throughput giảm hoặc lỗi tăng |
| JVM | Heap, GC pause, RSS, thread count | GC kéo dài, bộ nhớ tăng, số thread bất thường |
| OS | File descriptor, CPU, run queue, memory pressure | Chạm limit, CPU bão hòa hoặc thiếu RAM |
| Dependency | DB pool active/idle/wait, query latency, HTTP client pool | Pool cạn, wait tăng, timeout downstream |

Tomcat có thể cung cấp thông tin Connector/ThreadPool qua JMX. Tên MBean và thuộc tính cụ thể phụ thuộc loại Connector, Executor và phiên bản. Trên Linux, công cụ như `ss` có thể cho biết listen queue và socket state; metric kernel hoặc công cụ giám sát mạng giúp phát hiện backlog overflow. Kết hợp metric Tomcat, JVM, hệ điều hành và database để xác định nơi request đang chờ.

Ví dụ một số lệnh kiểm tra trên Linux:

```bash
# Socket đang listen và queue
ss -ltnp

# Tổng file descriptor của tiến trình Tomcat
ls /proc/<PID>/fd | wc -l

# Giới hạn file descriptor của tiến trình
cat /proc/<PID>/limits

# Thread của tiến trình Java
ps -o nlwp= -p <PID>
```

Thay `<PID>` bằng PID Tomcat thực tế. Các lệnh này là ảnh chụp tại thời điểm chạy; cần thu thập định kỳ để quan sát xu hướng và đối chiếu với thời điểm lỗi.

## 14. Quy trình xử lý khi Tomcat quá tải

Khi response time tăng hoặc client timeout, hãy lần lượt xác định vị trí chờ:

1. **Kiểm tra kết nối:** số connection hiện tại có tiến sát `maxConnections` không? AJP/HTTP/HTTPS có đang listen đúng interface không? Có nhiều keep-alive connection nhàn rỗi không?
2. **Kiểm tra TCP backlog:** listen queue có tăng hoặc overflow không? `acceptCount` có vượt giới hạn kernel không?
3. **Kiểm tra worker:** số thread bận có gần `maxThreads` không? Lấy nhiều thread dump cách nhau vài giây để biết thread đang chờ ở đâu.
4. **Kiểm tra Executor:** queue có tăng liên tục, gần `maxQueueSize` hoặc bị reject không? Thời gian chờ queue có vượt request deadline không?
5. **Kiểm tra dependency:** datasource/HTTP client pool có cạn không? Database query hoặc dịch vụ ngoài có tăng latency không?
6. **Kiểm tra JVM/OS:** CPU, GC, heap, RSS, file descriptor và kernel backlog có chạm giới hạn không?
7. **Giảm áp lực:** rate limit, giảm concurrency, tạm ngừng tác vụ nền, loại endpoint nặng khỏi traffic hoặc scale out nếu dependency còn capacity.
8. **Điều chỉnh sau khi có bằng chứng:** thay đổi từng giới hạn, chạy load test và so sánh latency, throughput, error rate cùng tài nguyên.

Không tăng đồng thời `acceptCount`, `maxConnections`, `maxThreads` và `maxQueueSize` để “mở rộng” khi chưa xác định bottleneck. Thay đổi nhiều tham số cùng lúc làm mất khả năng biết điều gì đã cải thiện hoặc làm hệ thống tệ hơn.

## 15. Ví dụ cấu hình có giới hạn và cách đọc

Ví dụ dưới đây minh họa một Connector HTTP/1.1 NIO dùng Executor chung, giới hạn cả worker lẫn queue:

```xml
<Service name="Catalina">
    <Executor
        name="boundedExecutor"
        namePrefix="http-worker-"
        maxThreads="160"
        minSpareThreads="20"
        maxQueueSize="240"
        maxIdleTime="60000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="boundedExecutor"
        maxConnections="6000"
        acceptCount="150"
        connectionTimeout="20000"
        keepAliveTimeout="15000" />
</Service>
```

Đọc cấu hình này như sau:

- Endpoint quản lý tối đa 6.000 connection đồng thời theo giới hạn đã cấu hình.
- Khi cần thêm connection trong lúc endpoint không thể accept, backlog yêu cầu là 150; kernel có thể áp dụng trần thấp hơn.
- Executor có tối đa 160 worker thread và tối đa 240 task chờ theo `maxQueueSize`.
- `minSpareThreads` duy trì một số worker nhàn rỗi để giảm độ trễ tạo thread khi tải tăng.
- `keepAliveTimeout` giới hạn thời gian chờ request kế tiếp trên kết nối persistent.

Các con số phải được hiệu chỉnh bằng tải thử đại diện. Nếu request chờ database lâu, 160 worker có thể vẫn quá nhiều so với capacity database; nếu request ngắn và CPU còn dư, cấu hình có thể cần concurrency khác. Cũng cần kiểm tra các Connector khác dùng chung Executor vì chúng cùng chia sẻ giới hạn worker và queue.

## 16. Checklist vận hành

- Phân biệt SYN backlog, completed accept queue, Tomcat connection count và Executor task queue.
- Đặt `acceptCount` theo tốc độ kết nối mới và giới hạn kernel; không coi đây là HTTP request queue.
- Đặt `maxConnections` theo socket, file descriptor và bộ nhớ có thể cấp.
- Đặt `maxThreads` theo CPU, thời gian xử lý và capacity dependency.
- Nếu dùng Executor, cấu hình giới hạn trên Executor; không dựa vào `maxThreads` của Connector.
- Giới hạn `maxQueueSize` theo thời gian chờ cho phép và request deadline.
- Cân đối datasource pool, HTTP client pool và executor riêng của ứng dụng.
- Đặt timeout kết nối, keep-alive và downstream nhất quán.
- Theo dõi connection count, backlog, busy threads, queue size, rejection, latency và lỗi.
- Dùng thread dump và metric để tìm nguyên nhân trước khi tăng giới hạn.
- Thử nghiệm cả tải đều, burst, dependency chậm và trường hợp queue đầy.
- Thiết kế rate limit, backpressure và retry có backoff để tránh khuếch đại quá tải.

Tomcat xử lý kết nối và request qua nhiều tầng có giới hạn riêng. Hiểu đúng hàng đợi TCP, `maxConnections`, worker thread và Executor queue giúp xác định nơi request đang chờ, chọn giới hạn phù hợp và giữ hệ thống phản hồi có kiểm soát khi tải vượt năng lực.
