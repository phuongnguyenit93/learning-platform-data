# maxThreads, minSpareThreads và lựa chọn nơi cấu hình

Tomcat xử lý request HTTP bằng các worker thread. `maxThreads` đặt giới hạn trên cho số thread xử lý request đồng thời; `minSpareThreads` quy định số thread nhàn rỗi tối thiểu mà pool duy trì để sẵn sàng nhận việc. Hai thuộc tính này ảnh hưởng đến khả năng chịu tải, độ trễ khi traffic tăng và mức tài nguyên JVM sử dụng.

Vị trí cấu hình phụ thuộc cách Connector lấy thread. Nếu Connector tự quản lý pool nội bộ, đặt các thuộc tính trên `<Connector>`. Nếu Connector tham chiếu một `<Executor>` dùng chung, cấu hình pool tại `<Executor>`; các thuộc tính thread trên Connector khi đó không điều khiển pool được dùng. Chọn đúng vị trí là bước đầu tiên trước khi tuning.

## 1. Tomcat dùng thread để xử lý request như thế nào?

Với HTTP Connector truyền thống, Tomcat tiếp nhận kết nối và giao công việc xử lý request cho worker thread. Trong mô hình Servlet đồng bộ, một request thường chiếm một worker thread trong khoảng thời gian servlet/filter xử lý request đó. Thread có thể dùng thời gian để chạy code CPU, chờ database, gọi HTTP service khác hoặc chờ I/O.

Một luồng xử lý khái quát:

```mermaid
flowchart TD
    A[Client gửi request] --> B[HTTP Connector nhận kết nối]
    B --> C[Request được đưa vào xử lý]
    C --> D{Có worker thread rảnh?}
    D -->|Có| E[Worker thread xử lý request]
    D -->|Không| F[Chờ theo cơ chế hàng đợi và giới hạn]
    F --> E
    E --> G[Filter và Servlet]
    G --> H[Trả response]
    H --> I[Worker thread trở về pool]
```

Thread pool giúp tái sử dụng thread thay vì tạo một thread mới cho từng request. Tạo thread có chi phí về stack memory, native resource và scheduling; tái sử dụng thread giúp Tomcat kiểm soát số lượng thread và giảm chi phí tạo/hủy liên tục.

Sơ đồ trên mô tả request đồng bộ. Với Servlet asynchronous processing, ứng dụng có thể gọi `startAsync()` để trả thread ban đầu về pool trong khi request vẫn còn tồn tại. Khi có kết quả, một thread có thể tiếp tục bằng `dispatch()` hoặc hoàn tất bằng `complete()`. Vì vậy, số request đang mở không nhất thiết bằng số worker thread đang bận.

## 2. `maxThreads` là gì?

`maxThreads` là giới hạn tối đa số worker thread mà pool có thể sử dụng để xử lý request. Khi pool đạt giới hạn, công việc mới phải chờ theo cơ chế tiếp nhận và hàng đợi của Connector/Executor; nếu hệ thống tiếp tục quá tải, latency tăng và kết nối có thể bị từ chối.

Ví dụ Connector dùng pool nội bộ:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200" />
```

Giá trị `200` chỉ minh họa cú pháp, không phải khuyến nghị cho mọi hệ thống. Một thread xử lý request có thể tiêu tốn stack memory và thời gian CPU; tăng `maxThreads` quá cao có thể làm tăng context switching, native memory và số request đồng thời tranh chấp database hoặc downstream service.

`maxThreads` không phải số lượng kết nối TCP tối đa và cũng không phải số request tối đa mỗi giây. Throughput phụ thuộc thời gian xử lý, CPU, I/O, dependency, số kết nối, kích thước request và nhiều giới hạn khác.

## 3. `minSpareThreads` là gì?

`minSpareThreads` là số worker thread nhàn rỗi tối thiểu mà thread pool cố gắng duy trì. Các thread nhàn rỗi này đã được tạo và sẵn sàng nhận request mới, giúp giảm độ trễ tạo thread khi traffic tăng đột ngột.

Ví dụ:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200"
           minSpareThreads="20" />
```

Trong ví dụ, pool có thể duy trì ít nhất 20 thread nhàn rỗi theo cơ chế của implementation. Khi tải tăng, pool có thể tăng số thread đang hoạt động cho tới giới hạn tối đa. Khi tải giảm, các thread vượt mức tối thiểu có thể được thu hồi theo chính sách idle timeout của pool.

`minSpareThreads` không phải số thread đang xử lý request tối thiểu, không phải số thread được dành riêng cho một ứng dụng và cũng không bảo đảm request sẽ không phải chờ. Nếu tất cả thread đang bận, số thread nhàn rỗi có thể bằng 0 dù giá trị `minSpareThreads` lớn hơn 0; pool cần thời gian và còn chịu giới hạn `maxThreads` để mở rộng.

Đặt `minSpareThreads` quá cao làm tăng số thread luôn tồn tại, stack memory và chi phí scheduling ngay cả khi traffic thấp. Đặt quá thấp có thể làm pool phải tạo thêm thread khi tải tăng, gây thêm chi phí trong giai đoạn burst. Chọn giá trị dựa trên mức traffic nền, độ biến động tải và khả năng cấp phát tài nguyên.

## 4. Hai nơi có thể cấu hình thread pool

Tomcat hỗ trợ hai mô hình phổ biến:

1. **Pool nội bộ của Connector:** Connector tự tạo và quản lý pool thread của mình. Cấu hình `maxThreads`, `minSpareThreads` và các thuộc tính liên quan ngay trên `<Connector>`.
2. **Executor dùng chung:** khai báo `<Executor>` bên trong `<Service>`, sau đó Connector tham chiếu qua thuộc tính `executor`. Cấu hình thread pool tại `<Executor>`.

Không nên cấu hình cùng một pool ở hai nơi rồi kỳ vọng các giá trị được cộng hoặc ghi đè lẫn nhau. Khi Connector tham chiếu Executor, các thuộc tính `maxThreads` và `minSpareThreads` trên Connector không được dùng để điều khiển Executor đó.

## 5. Cấu hình pool nội bộ trên Connector

Nếu một Connector cần pool riêng và không cần chia sẻ thread với Connector khác, có thể đặt các thuộc tính trực tiếp trên Connector:

```xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               connectionTimeout="20000"
               maxThreads="200"
               minSpareThreads="20"
               maxConnections="8192"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Trong mô hình này:

- `maxThreads` giới hạn worker thread của Connector.
- `minSpareThreads` quy định mức thread nhàn rỗi tối thiểu.
- `maxConnections` giới hạn số kết nối mà Connector quản lý đồng thời theo protocol handler.
- `acceptCount` điều khiển backlog kết nối chờ khi khả năng xử lý kết nối đã đạt giới hạn.

Các giá trị trong ví dụ chỉ minh họa. Tên thuộc tính, giá trị mặc định và hành vi cụ thể cần được kiểm tra theo phiên bản Tomcat và protocol handler đang chạy.

Pool nội bộ phù hợp khi cấu hình đơn giản, mỗi Connector có ngân sách thread riêng và không cần điều phối một pool chung giữa nhiều endpoint.

## 6. Cấu hình Executor dùng chung trong Service

Khi nhiều Connector cần dùng chung một pool, khai báo `<Executor>` bên trong `<Service>` rồi tham chiếu từ Connector:

```xml
<Service name="Catalina">

    <Executor name="tomcatThreadPool"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="20"
              maxIdleTime="60000"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="tomcatThreadPool"
               connectionTimeout="20000"
               maxConnections="8192"
               acceptCount="100" />

    <Connector port="8081"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="tomcatThreadPool"
               connectionTimeout="20000"
               maxConnections="4096"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Executor được khai báo trước các Connector tham chiếu tới nó. Trong ví dụ, hai Connector cùng sử dụng pool có tên `tomcatThreadPool`; pool được chia sẻ thay vì mỗi Connector tự tạo một pool độc lập.

Các thuộc tính quan trọng:

| Thuộc tính Executor | Ý nghĩa |
|---|---|
| `name` | Tên để Connector tham chiếu qua `executor` |
| `namePrefix` | Tiền tố tên thread, hữu ích khi đọc thread dump |
| `maxThreads` | Số worker thread tối đa trong pool |
| `minSpareThreads` | Số worker thread nhàn rỗi tối thiểu được duy trì |
| `maxIdleTime` | Thời gian idle liên quan tới việc thu hồi thread vượt mức tối thiểu, theo đơn vị và semantics của phiên bản |
| `maxQueueSize` | Giới hạn hàng đợi tác vụ của Executor |

Khi Connector có thuộc tính `executor`, các thuộc tính thread pool như `maxThreads` và `minSpareThreads` trên Connector không điều khiển pool dùng chung. Hãy đặt chúng tại Executor. Những thuộc tính khác như `maxConnections`, timeout hoặc TLS vẫn thuộc phạm vi Connector và tiếp tục có ý nghĩa riêng.

Executor dùng chung giúp giới hạn tổng số worker thread giữa nhiều Connector, nhưng cũng tạo một miền tranh chấp chung. Nếu một Connector nhận burst lớn hoặc request kéo dài, nó có thể chiếm phần lớn worker của pool và ảnh hưởng traffic qua Connector khác. Cần quan sát theo từng endpoint và cân nhắc pool riêng nếu các nhóm traffic có yêu cầu cách ly khác nhau.

## 7. Phân biệt thread, connection và backlog

`maxThreads`, `maxConnections` và `acceptCount` thường bị nhầm là ba cách đặt cùng một giới hạn. Thực tế chúng quản lý các tài nguyên khác nhau:

| Tham số | Quản lý | Khi chạm giới hạn |
|---|---|---|
| `maxThreads` | Worker thread xử lý request | Công việc mới phải chờ pool hoặc bị từ chối theo cơ chế xử lý quá tải |
| `maxConnections` | Kết nối đồng thời Connector quản lý | Kết nối mới bị giới hạn; hành vi chờ/từ chối còn phụ thuộc OS và protocol handler |
| `acceptCount` | Backlog kết nối chờ được hệ điều hành nhận theo socket listener | Khi backlog đầy, kết nối mới có thể bị từ chối hoặc timeout |
| `maxQueueSize` của Executor | Tác vụ chờ trong queue của Executor | Khi queue đầy, việc submit task có thể bị từ chối theo chính sách Executor |

Một kết nối keep-alive có thể đang mở nhưng không chiếm worker thread trong lúc chờ request tiếp theo. Ngược lại, một request đang xử lý đồng bộ thường giữ worker thread trong suốt thời gian xử lý. Do đó, số connection có thể lớn hơn số thread rất nhiều.

`acceptCount` không phải hàng đợi request servlet. `maxQueueSize` của Executor cũng không phải backlog TCP. Khi điều tra quá tải, phải xác định request đang chờ ở tầng socket, Connector, Executor hay dependency của ứng dụng.

## 8. Chọn giá trị `maxThreads` theo workload

Không có một giá trị `maxThreads` phù hợp cho mọi Tomcat. Cần xem request dành bao nhiêu thời gian chạy CPU và bao nhiêu thời gian chờ I/O.

### 8.1. Workload CPU-bound

Nếu request chủ yếu thực hiện tính toán, nén dữ liệu hoặc xử lý ảnh, nhiều thread hơn số CPU core không nhất thiết làm tăng throughput. Khi có quá nhiều thread runnable, JVM và hệ điều hành phải chia CPU giữa nhiều công việc, tăng context switching và làm latency xấu đi.

Với workload CPU-bound, bắt đầu từ một pool vừa phải, đo CPU utilization, throughput và p95/p99 latency. Không dùng số core như công thức cố định; cần tính cả thread của JVM, GC, framework và các tiến trình khác trên máy.

### 8.2. Workload I/O-bound

Nếu request thường chờ database, HTTP service hoặc file I/O, worker thread có thể bị giữ trong lúc chờ. Một pool lớn hơn số core có thể tăng concurrency trong giới hạn hợp lý vì nhiều thread đang chờ I/O không sử dụng CPU liên tục.

Tuy nhiên, tăng thread chỉ giúp nếu dependency chịu được concurrency tương ứng. Nếu database connection pool chỉ có 30 connection mà Tomcat cho 300 request đồng thời cùng truy vấn database, nhiều thread sẽ chờ lấy connection. Điều này làm tăng queue time và memory mà không tăng throughput của database.

### 8.3. Ước lượng ban đầu bằng Little's Law

Little's Law có thể dùng để ước lượng số request đang ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- (L): số request trung bình đang được xử lý hoặc chờ trong hệ thống.
- λ: tốc độ request đến, tính bằng request/giây.
- (W): thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, ứng dụng nhận trung bình 100 request/giây và mỗi request mất trung bình 0,2 giây. Số request đồng thời trung bình xấp xỉ:

\[
L = 100 \times 0.2 = 20
\]

Với request đồng bộ chiếm worker trong gần toàn bộ thời gian đó, ước lượng 20 thread bận trung bình là điểm tham khảo ban đầu. Thực tế cần thêm headroom cho burst, biến động latency và request chậm; đồng thời kiểm tra p95/p99 và dependency pool. Không lấy kết quả 20 làm `maxThreads` cố định.

## 9. Chọn `minSpareThreads` theo traffic nền

`minSpareThreads` chủ yếu ảnh hưởng số thread idle được giữ sẵn. Giá trị nên đủ để hấp thụ traffic nền và các burst ngắn mà không phải tạo thread liên tục, nhưng không quá lớn đến mức giữ hàng trăm thread nhàn rỗi trên mỗi instance.

Một số nguyên tắc:

- Với traffic thấp và ổn định, giữ mức spare vừa phải để tiết kiệm tài nguyên.
- Với traffic có burst ngắn và thường xuyên, tăng vừa đủ để pool có worker sẵn khi tải tăng.
- Với nhiều instance trên cùng host, tính tổng số thread idle của tất cả pool.
- Với Executor dùng chung, cấu hình spare thread ở Executor; không đặt riêng trên từng Connector.
- Quan sát current thread count và busy thread count trước khi tăng.

Không nhầm `minSpareThreads` với warm-up của ứng dụng. Thread có sẵn không có nghĩa class, connection pool, JIT compilation hoặc cache của ứng dụng đã sẵn sàng. Readiness và warm-up cần được thiết kế ở tầng ứng dụng.

## 10. Các yếu tố giới hạn số thread an toàn

Trước khi tăng `maxThreads`, hãy kiểm tra các giới hạn sau:

1. **CPU:** nhiều thread runnable có thể làm tăng context switching và tranh chấp CPU.
2. **Heap và native memory:** mỗi Java thread có stack riêng ngoài heap; số thread lớn làm tăng native memory.
3. **Database pool:** số request đồng thời truy cập database không nên vượt xa khả năng connection và throughput của database.
4. **HTTP client pool:** các request gọi dịch vụ khác có thể xếp hàng nếu connection pool của client nhỏ.
5. **Rate limit của dependency:** dịch vụ bên ngoài có thể giới hạn số request đồng thời hoặc request/giây.
6. **File descriptor và socket:** nhiều kết nối cùng thread tạo áp lực lên giới hạn hệ điều hành.
7. **Timeout:** request chờ dependency quá lâu giữ worker lâu và làm pool cạn.
8. **Số instance:** tổng thread của tất cả Tomcat instance phải được tính trên cùng máy hoặc node.

Ví dụ: nếu Tomcat có 200 worker thread nhưng datasource chỉ cho phép 20 connection, không có nghĩa 200 request có thể truy vấn database hiệu quả cùng lúc. Có thể cần semaphore, bulkhead, queue hoặc giới hạn concurrency ở tầng nghiệp vụ để bảo vệ dependency.

## 11. Theo dõi thread pool bằng JMX và metric

Các metric hữu ích gồm:

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| `currentThreadCount` | Số thread hiện có trong pool | Tăng liên tục có thể phản ánh pool mở rộng theo tải |
| `currentThreadsBusy` | Số thread đang bận xử lý | Duy trì gần `maxThreads` cho thấy pool thường xuyên bão hòa |
| `maxThreads` | Giới hạn thread tối đa | Dùng để đối chiếu busy thread và cấu hình |
| `connectionCount` | Số kết nối đang được quản lý | Cao nhưng busy thread thấp có thể do keep-alive hoặc async |
| Request count/processing time | Lượng request và thời gian xử lý | Giúp phân biệt thiếu thread với request/dependency chậm |
| Queue size/rejected tasks | Tác vụ chờ và bị từ chối trong Executor | Queue tăng kéo dài hoặc reject là dấu hiệu quá tải |

Tomcat công bố thông tin pool qua JMX MBean. Tên MBean cụ thể phụ thuộc tên Connector, Executor và phiên bản Tomcat. Nếu dùng Executor chung, quan sát MBean của Executor thay vì chỉ nhìn thread pool của Connector như mô hình nội bộ.

Nên kết hợp JMX với thread dump. Khi `currentThreadsBusy` gần giới hạn trong thời gian dài, lấy thread dump để xác định thread đang chạy CPU, chờ database, chờ lock hay gọi HTTP service. Chỉ tăng `maxThreads` khi biết thread đang chờ ở đâu và dependency có khả năng xử lý concurrency lớn hơn.

## 12. Quy trình tuning có kiểm soát

Một quy trình thực tế:

1. Xác định Connector dùng pool nội bộ hay Executor.
2. Ghi lại `maxThreads`, `minSpareThreads`, `maxConnections`, `acceptCount` và giới hạn dependency.
3. Đo baseline ở tải bình thường và tải cao: throughput, p95/p99 latency, CPU, heap, thread, queue, database pool và error rate.
4. Phân loại workload CPU-bound, I/O-bound, synchronous hay asynchronous.
5. Thay một nhóm tham số tại đúng nơi cấu hình.
6. Chạy lại cùng workload và so sánh kết quả.
7. Kiểm tra hành vi khi dependency chậm hoặc không sẵn sàng.
8. Ghi lại cấu hình, lý do thay đổi và ngưỡng rollback.

Không tối ưu chỉ theo throughput. Nếu throughput tăng nhưng p99 latency, lỗi timeout hoặc queue wait tăng mạnh, cấu hình có thể đang đẩy quá nhiều request vào hệ thống và làm trải nghiệm xấu hơn.

## 13. Ví dụ chọn nơi cấu hình theo hai tình huống

### Tình huống A: một Connector, một pool riêng

Một instance chỉ có một HTTP Connector và không cần chia sẻ thread pool. Có thể đặt `maxThreads` và `minSpareThreads` trực tiếp trên Connector:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="120"
           minSpareThreads="15" />
```

### Tình huống B: HTTP và HTTPS chia sẻ pool

Một Service có HTTP Connector nội bộ và HTTPS Connector trực tiếp. Nếu cả hai có thể dùng chung ngân sách worker, tạo Executor và để hai Connector tham chiếu nó:

```xml
<Service name="Catalina">
    <Executor name="sharedPool"
              namePrefix="shared-exec-"
              maxThreads="240"
              minSpareThreads="25" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedPool" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedPool"
               SSLEnabled="true">
        <SSLHostConfig>
            <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                         certificateKeystoreType="PKCS12" />
        </SSLHostConfig>
    </Connector>
</Service>
```

Ví dụ minh họa cách tham chiếu pool; cấu hình TLS và các thuộc tính mạng khác cần hoàn thiện theo môi trường. Nếu traffic HTTPS có đặc điểm khác biệt lớn hoặc cần bảo đảm tài nguyên riêng, dùng pool tách biệt có thể dễ kiểm soát hơn.

## 14. Lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tăng `maxThreads` nhưng throughput không tăng | Database hoặc downstream đã bão hòa; workload CPU-bound | Kiểm tra thread dump, CPU, datasource pool và latency dependency |
| Busy threads luôn sát giới hạn | Request chậm, timeout dài hoặc pool quá nhỏ so với tải | Phân tích stack trace, thời gian xử lý và số request đồng thời |
| Thread count cao dù traffic thấp | `minSpareThreads` lớn hoặc nhiều pool/instance | Kiểm tra từng Connector/Executor và tổng thread toàn JVM |
| Đặt `maxThreads` trên Connector nhưng không có tác dụng | Connector đang tham chiếu Executor | Chuyển cấu hình sang `<Executor>` và kiểm tra MBean runtime |
| Hai Connector ảnh hưởng lẫn nhau | Cùng dùng một Executor | Theo dõi traffic từng Connector, tách pool hoặc giới hạn concurrency |
| Request chờ dù còn connection | Worker pool bão hòa hoặc Executor queue đầy | Kiểm tra busy thread, queue size và rejected task |
| Lỗi tạo thread hoặc thiếu native memory | Quá nhiều thread, stack size lớn hoặc giới hạn OS | Kiểm tra thread count, native memory, process/thread limit |
| Latency tăng khi queue lớn | Hàng đợi giữ request lâu hơn khả năng xử lý | Giảm admission/concurrency, bảo vệ dependency và điều chỉnh queue policy |

Khi cần điều tra sâu, thu thập thread dump nhiều lần cách nhau vài giây. Nếu các thread lặp lại cùng stack ở trạng thái chờ, có thể xác định dependency hoặc lock đang gây nghẽn. Nếu thread liên tục chạy CPU, kiểm tra profiling và thuật toán trước khi tăng pool.

## 15. Checklist production

- Xác định Connector đang dùng pool nội bộ hay tham chiếu Executor.
- Đặt `maxThreads` và `minSpareThreads` đúng nơi cấu hình.
- Không nhầm số worker thread với số kết nối TCP hoặc backlog.
- Chọn `maxThreads` dựa trên workload và giới hạn CPU/dependency.
- Chọn `minSpareThreads` theo traffic nền và chi phí giữ thread idle.
- Tính tổng thread và native memory khi có nhiều Connector hoặc nhiều instance.
- Nếu dùng Executor chung, đánh giá nguy cơ một loại traffic chiếm hết pool.
- Theo dõi busy threads, current thread count, queue, rejected task và latency.
- Có timeout cho database/HTTP client để worker không bị giữ vô hạn.
- Benchmark với tải đại diện và kiểm tra p95/p99, error rate, CPU, GC và dependency pool.
- Ghi lại baseline, lý do thay đổi và kế hoạch rollback.

## 16. Tự kiểm tra kiến thức

1. `maxThreads` giới hạn điều gì và vì sao nó không đồng nghĩa với `maxConnections`?
2. `minSpareThreads` có phải số worker đang xử lý request tối thiểu không? Giải thích.
3. Khi Connector tham chiếu một Executor, nên cấu hình `maxThreads` và `minSpareThreads` ở đâu?
4. Hai Connector cùng dùng một Executor có lợi ích và rủi ro gì?
5. Vì sao tăng `maxThreads` có thể làm database chậm hơn?
6. Dùng Little's Law để ước lượng số request đồng thời khi ứng dụng nhận 80 request/giây với thời gian xử lý trung bình 0,25 giây.
7. Nếu `currentThreadsBusy` thường xuyên bằng `maxThreads`, cần thu thập dữ liệu gì trước khi tăng giới hạn?
8. Vì sao `minSpareThreads` quá cao có thể gây lãng phí tài nguyên trên máy chạy nhiều Tomcat instance?

## 17. Kết luận

`maxThreads` kiểm soát số worker thread tối đa; `minSpareThreads` giữ một lượng worker nhàn rỗi để sẵn sàng nhận request. Nếu Connector dùng pool nội bộ, cấu hình hai thuộc tính tại Connector. Nếu Connector tham chiếu Executor, cấu hình chúng tại Executor và xem xét ảnh hưởng chia sẻ giữa các Connector. Hãy chọn giá trị dựa trên thời gian xử lý, tỷ lệ chờ I/O, CPU, database pool, native memory và số instance. Theo dõi busy threads, queue và latency rồi benchmark từng thay đổi để bảo đảm hệ thống tăng khả năng phục vụ mà không đẩy quá tải sang dependency.
