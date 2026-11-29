# Đặt mục tiêu độ trễ, thông lượng và mức tải đồng thời

Một ứng dụng Java triển khai trên Apache Tomcat không thể được gọi là “chịu tải tốt” chỉ vì đạt nhiều request mỗi giây. Nếu 1.000 request/giây được gửi đến nhưng chỉ 700 request hoàn thành thành công, p99 tăng lên 10 giây và hàng đợi tiếp tục phình to, hệ thống đang tiến gần quá tải chứ không thực sự đáp ứng yêu cầu.

Bài học thuộc chương **Hiệu năng** của module vận hành Apache Tomcat. Nội dung hướng dẫn cách đặt mục tiêu **latency, throughput, concurrency và saturation** cho Servlet/Connector, phân biệt request đang chạy với số connection và số user, sử dụng SLI/SLO và Little’s Law, thiết kế ngân sách tài nguyên JDBC, đo qua AccessLogValve/JMX và kiểm thử tải có khả năng tái lập.

> **Nguyên tắc:** Một mục tiêu hiệu năng cần đi kèm workload, ranh giới đo, percentile, tỷ lệ lỗi, thời gian thử nghiệm, điều kiện hạ tầng và bằng chứng nghiệm thu. Không lấy `maxThreads`, số session hay RPS lớn nhất trong một đợt test làm “năng lực hệ thống” khi chưa kiểm tra tail latency và dependency.

## 1. Phân biệt bốn đại lượng

| Đại lượng | Câu hỏi | Đơn vị |
|---|---|---|
| **Latency** | Một request/operation mất bao lâu? | ms, s; p50/p95/p99 |
| **Throughput** | Bao nhiêu operation thực sự hoàn thành trong một giây? | RPS, TPS, jobs/s |
| **Concurrency** | Bao nhiêu operation cùng đang ở trong hệ thống? | In-flight request, active task, DB lease |
| **Saturation** | Tài nguyên/hàng đợi tiến sát giới hạn tới đâu? | CPU %, busy threads, pool waiters, queue depth |

Các số này liên quan nhau nhưng không thay thế nhau. Chẳng hạn tăng concurrency có thể giúp throughput cho workload I/O-bound ở tải thấp, nhưng khi database bão hòa, concurrency tăng chỉ làm thêm request phải chờ.

### 1.1. Traffic khác throughput

Cần phân biệt:

- **Offered load:** lượng request client muốn gửi tới hệ thống.
- **Accepted load:** request được ingress/backend chấp nhận.
- **Completed throughput:** request thực sự hoàn tất trên một giây, kể cả response lỗi.
- **Goodput:** request/operation hoàn tất **đúng** theo business contract; có thể yêu cầu hoàn tất trong latency deadline.

Ví dụ offered 900 RPS, 850 response/giây, 820 operation hợp lệ/giây và chỉ 760 operation hoàn tất đúng hạn. Khi đó không được tuyên bố hệ thống “đạt 900 RPS tốt” chỉ dựa trên load generator.

### 1.2. Không chỉ định nghĩa “users”

Một session tồn tại không đồng nghĩa user đang gửi request. 500 virtual users có think time 10 giây không tương đương 500 requests cùng in-flight. 500 TCP keep-alive connections cũng không đồng nghĩa 500 Servlet threads bận.

## 2. Chọn ranh giới đo latency

~~~mermaid
flowchart LR
    U["User / Load generator"] --> E["CDN / WAF / Ingress"]
    E --> T["Tomcat Connector"]
    T --> A["Servlet / Framework"]
    A --> D["Database / Downstream"]
    D --> A
    A --> T
    T --> E
    E --> U
~~~

Các nguồn đo khác nhau:

| Đo tại đâu | Thường bao gồm | Không bảo đảm bao gồm |
|---|---|---|
| Client HTTP | Gửi request đến nhận response theo tool | Thời gian render UI |
| Edge/LB | Proxy processing, upstream latency | DNS/browser rendering |
| Tomcat access log | Thời gian xử lý phía container | Các chặng Internet |
| Servlet method | Thời gian đoạn code đo | Thời gian chờ trước khi vào method |
| JDBC query | Thời gian thực thi SQL | Thời gian chờ lấy Connection |
| DB pool borrow | Thời gian đợi Connection | Query và commit sau đó |

Khi nói “p99 dưới 500 ms”, phải ghi rõ đo ở đâu. p99 server 200 ms và p99 client 420 ms hoàn toàn có thể cùng đúng.

### 2.1. Không cộng các percentile như số thường

Một request có thể có thời gian chờ proxy, queue ở Tomcat, thực thi Java, chờ DB và trả response. Tuy nhiên **p99 toàn request không nhất thiết bằng tổng p99 của từng bước**; các percentile đó thuộc những phân phối khác nhau.

Muốn điều tra chặng nào gây chậm, dùng trace cùng request ID và histogram của các thành phần; không tự cộng p99 từ dashboard.

## 3. SLI, SLO, SLA và acceptance target

- **SLI:** chỉ số chất lượng được định nghĩa bằng phép đo, phạm vi và population.
- **SLO:** mục tiêu của SLI trong một khoảng thời gian, ví dụ 28 ngày.
- **SLA:** cam kết có hệ quả hợp đồng; không tự động giống chỉ tiêu vận hành.
- **Load-test acceptance target:** tiêu chí phải đạt ở một workload kiểm thử cụ thể.

Ví dụ SLO:

> Trong cửa sổ 28 ngày, ít nhất 99,5% request hợp lệ đến `GET /catalog` tại public ingress phải nhận response thành công trong 500 ms.

Cần xác định rõ request “hợp lệ” là gì và thành công có yêu cầu HTTP 200, schema JSON hay điều kiện nghiệp vụ nào khác.

Ví dụ tiêu chí load test:

> Ở 600 offered RPS trong 30 phút sau warm-up, p95 không quá 250 ms, p99 không quá 700 ms, lỗi dưới 0,5%, không có dropped arrivals và queue không tăng liên tục.

Hai tiêu chí đo ở hai bối cảnh khác nhau; test 30 phút đạt không chứng minh SLO 28 ngày sẽ luôn đạt.

### 3.1. Mỗi loại request có target riêng

| Request | Đặc điểm | Target minh họa |
|---|---|---|
| `GET /catalog` | Đọc nhiều, có cache | p95 250 ms, p99 700 ms |
| `GET /product/{id}` | Đọc DB/cache | p95 350 ms |
| `POST /checkout` | Giao dịch, idempotency | p95 800 ms và tỷ lệ lỗi chặt hơn |
| `POST /reports` | Khởi tạo async job | Thời gian accept thấp, thời gian job theo SLO riêng |
| `GET /health/ready` | Readiness | Phải phản ánh khả năng phục vụ thực, không thay thế user SLO |

Các con số chỉ dùng cho **bài tập**, không phải tiêu chuẩn mặc định của Tomcat.

## 4. Percentile latency: p50, p95, p99

Nếu có 10.000 duration samples:

- p50=90 ms: khoảng một nửa request không chậm hơn 90 ms.
- p95=250 ms: khoảng 95% request không chậm hơn 250 ms.
- p99=700 ms: khoảng 99% request không chậm hơn 700 ms; nhóm đuôi chậm chiếm khoảng 1%.

Số liệu mang tính minh họa. Công thức nội suy percentile có thể khác nhau giữa công cụ.

### 4.1. Vì sao chỉ nhìn mean là nguy hiểm?

Giả sử 99% request nhanh, nhưng 1% request mất 8 giây do đợi DB. Giá trị trung bình có thể che phần trải nghiệm tệ này. Dùng mean để tính Little’s Law, nhưng dùng p95/p99 để đánh giá tail latency.

### 4.2. Không lấy trung bình p95 giữa các node

Nếu node A có p95 120 ms và node B có p95 500 ms, p95 cluster **không tự bằng** 310 ms. Cần tổng hợp các observation/histogram có trọng số số request, không lấy mean của các percentile.

Tương tự, p99 toàn giờ không phải trung bình p99 của 60 phút.

### 4.3. Số mẫu và window

p99 với chỉ 100 request phụ thuộc vào rất ít sample, nên thiếu độ tin cậy. Cần:

- Ghi request count và khoảng đo.
- Dùng histogram buckets đủ chi tiết ở vùng SLO.
- Theo dõi timeout/error riêng, không lặng lẽ loại response lỗi.
- So sánh cùng phiên bản, route mix và điều kiện.
- Với route ít traffic, cân nhắc SLI kiểu count of good events hoặc SLO window dài hơn.

## 5. Định nghĩa response thành công

Không phải HTTP 200 nào cũng thành công nghiệp vụ, và không phải mọi HTTP 4xx đều là lỗi server.

Ví dụ:

~~~text
GET /catalog:
  HTTP 200
  JSON hợp lệ theo contract
  Hoàn tất dưới deadline

POST /checkout:
  Outcome hợp lệ, không trùng giao dịch
  Idempotency hoạt động
  Hoàn tất dưới deadline
~~~

Các nhóm cần chính sách rõ:

- HTTP 5xx thường được tính là lỗi service.
- HTTP 429/503 do quá tải có thể tính là lỗi availability theo contract.
- HTTP 404 của resource không tồn tại có thể là phản hồi đúng.
- Client timeout, connection reset và request bị hủy cần được ghi nhận/tính theo định nghĩa.
- HTTP 200 chứa business error thường không nên tính là goodput.
- Retry attempts và business transactions phải được thống kê tách biệt.

Đừng báo 100% success chỉ vì test generator không tính timeout vào mẫu có response.

## 6. Error budget và cửa sổ thời gian

Với 10.000.000 eligible requests và SLO success 99,9%:

\[
\text{Error budget} = 10\,000\,000 \times (1-0.999) = 10\,000
\]

Với success SLO 99,5%:

\[
10\,000\,000 \times 0.005 = 50\,000
\]

Đây là số request lỗi tối đa tương ứng với SLO trong **cửa sổ đo đã định**, không phải “được phép làm lỗi 10.000 request tùy ý”.

### 6.1. Budget có thể bị tiêu thụ rất nhanh

Một outage ngắn nhưng traffic lớn có thể tiêu thụ phần lớn error budget của nhiều ngày. Cần cảnh báo burn rate theo window ngắn và dài, kết hợp root-cause analysis.

### 6.2. Error budget và capacity test không thay nhau

SLO đo chất lượng đã trải nghiệm trong một window; capacity test dự đoán ngưỡng khi tải tăng, failover hoặc downstream chậm. Cả hai cần để đưa ra quyết định mở rộng Tomcat.

## 7. Offered load, throughput, goodput và retries

Ở trạng thái bình thường, completed throughput có thể gần offered load. Khi overload, offered load tăng nhưng goodput có thể giảm.

| Offered RPS | Completed RPS | Goodput RPS | p99 | Lỗi trong response hoàn tất |
|---:|---:|---:|---:|---:|
| 300 | 300 | 299 | 200 ms | 0,3% |
| 500 | 500 | 498 | 350 ms | 0,4% |
| 700 | 690 | 650 | 1.500 ms | 5,8% |
| 900 | 720 | 600 | 6.000 ms | 16,7% |

Bảng minh họa cho thấy **saturation**: tăng request arrival không mang lại thêm goodput.

### 7.1. Retry amplification

Nếu một user transaction tạo trung bình 1,3 backend attempts:

\[
100\text{ transactions/s} \times 1.3 = 130\text{ attempts/s}
\]

Nếu client, proxy và service đều retry độc lập, tải lên Tomcat/downstream có thể lớn hơn nhiều. Ghi rõ retry budget, timeout, backoff/jitter và idempotency trong workload profile.

## 8. Concurrency không phải threads hoặc connections

Một server có thể đồng thời có:

~~~text
Logged-in sessions:         15.000
Open keep-alive sockets:     2.000
Servlet worker threads busy:    80
Requests in flight:            100
JDBC connections active:        20
JDBC pool waiters:              35
~~~

Các chỉ số này không mâu thuẫn nhau. Với Tomcat NIO, nhiều connection có thể idle mà không chiếm request processing thread; một request synchronous có thể chiếm thread nhưng chưa có JDBC Connection.

| Đại lượng | Ranh giới |
|---|---|
| Active sessions/users | Danh tính/trạng thái đăng nhập |
| TCP connections | Kết nối socket tại Connector |
| Busy worker threads | Threads đang chạy xử lý request |
| Requests in flight | Request nhận nhưng chưa hoàn tất |
| JDBC active leases | Connection đang mượn |
| Queue depth | Công việc đang chờ xử lý |

Servlet asynchronous processing có thể trả worker thread về pool trong lúc request vẫn in flight. Virtual threads, nếu runtime và phiên bản hỗ trợ, có thể giảm chi phí một số loại blocking, nhưng không làm database hoặc CPU tăng capacity tự động.

## 9. Little’s Law: liên hệ throughput, latency và concurrency

Trong một hệ thống **ổn định**, khi ranh giới đo nhất quán:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số operation trung bình trong hệ thống.
- \(\lambda\) là throughput trung bình operation/giây ở trạng thái ổn định.
- \(W\) là **mean** time trong hệ thống, đơn vị giây.

Ví dụ 500 RPS và mean response duration 120 ms:

\[
L = 500 \times 0.120 = 60\text{ in-flight requests (mean)}
\]

**Không sử dụng p99 thay mean trong công thức.** Kết quả là số trung bình, không phải peak/max concurrency.

### 9.1. Khi latency tăng thì in-flight tăng

Ở throughput/arrival 500 RPS ổn định:

| Mean duration | Mean in-flight |
|---|---:|
| 50 ms | 25 |
| 100 ms | 50 |
| 200 ms | 100 |
| 500 ms | 250 |
| 1.000 ms | 500 |

Nếu database chậm 5 lần, số request trong hệ thống có thể tăng 5 lần dù arrival rate giữ nguyên. Với Servlet đồng bộ, việc nhiều request cùng chờ có thể chiếm worker threads và tạo hiệu ứng lan truyền.

### 9.2. Điều kiện không được bỏ qua

- Hệ thống ổn định: queue không tăng vô hạn trong window.
- Ranh giới đo của throughput, duration và in-flight phải giống nhau.
- Thời gian đổi sang giây trước khi nhân với RPS.
- Phân biệt HTTP attempts với business operations.
- Dùng mean của **tập mẫu đồng nhất**.
- Peak concurrency cần đo trực tiếp, không suy từ `RPS × p99`.

## 10. Ước lượng mục tiêu concurrency từ workload

Một quy trình thực tế:

1. Chọn peak offered load theo business forecast.
2. Đo mean latency ở load ổn định gần target.
3. Dùng Little’s Law ước tính mean in-flight.
4. Đo actual peak in-flight/burst variability.
5. Phân biệt blocking synchronous, async và dependency wait.
6. Xác định admission cap/queue capacity có headroom phù hợp.
7. Chạy stress/spike/N-1 test để kiểm tra sự phục hồi.
8. Đặt cách xử lý overload: 429/503, timeout, bounded queue, bulkhead.

Ví dụ:

~~~text
Target offered load: 800 RPS
Mean HTTP duration: 180 ms = 0.180 s

Predicted mean in-flight = 800 × 0.180 = 144
Measured burst peak in-flight = 310

Nếu đặt cap=144 chỉ từ mean:
  có thể từ chối request hợp lệ khi burst.
Nếu đặt cap=10.000 mà downstream chỉ có 24 DB leases:
  có thể chuyển sự tắc nghẽn sang JDBC/DB.
~~~

Không có một giá trị cap đúng cho mọi hệ thống; phải xem tail latency, queue, dependency và error behavior khi test.

## 11. Workload profile quyết định mục tiêu

Thay vì chỉ viết “600 RPS”, mô tả traffic mix:

~~~text
GET  /catalog           55%
GET  /product/{id}      25%
POST /cart/items        12%
POST /checkout           5%
GET  /account            3%

Payload:
  GET small JSON: 1–5 KiB
  POST body: 2–20 KiB
Cache hit/miss distribution:
  Measured from staging/production data
Authentication:
  Stateful sessions and CSRF flow, as applicable
Think time:
  Modelled separately when testing user journeys
~~~

Cần thêm dataset size, read/write ratio, response size, geographical location, session continuity, retry policy, background jobs và load generator network constraints.

### 11.1. Một endpoint rẻ không đại diện cho tất cả

Test 1.000 RPS chỉ gọi `/health` hoặc static file có thể đo khả năng route trả response nhẹ, không phản ánh 1.000 RPS checkout cần transaction, DB, authentication và serialization.

### 11.2. Phải test cả hot và cold cache

Năng lực hệ thống có thể giảm mạnh khi cache miss đồng loạt sau deploy/restart. Ghi rõ cache warm-up, key distribution và tỷ lệ hit/miss trong từng test.

## 12. Tomcat Connector và các giới hạn

Với HTTP/1.1 NIO Connector trên Tomcat 10.1, những thuộc tính thường xét:

| Thuộc tính | Ý nghĩa | Không đồng nghĩa |
|---|---|---|
| `maxThreads` | Giới hạn worker khi Connector quản lý thread pool riêng | RPS tối đa |
| `maxConnections` | Số kết nối được Connector quản lý | Request đồng thời đang thực thi |
| `acceptCount` | Connection backlog liên quan khả năng accept, chịu ảnh hưởng OS | Queue ứng dụng không giới hạn |
| `connectionTimeout` | Timeout đọc/chờ dữ liệu ở Connector theo semantics | Deadline nghiệp vụ end-to-end |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên keep-alive | Request processing timeout |
| `maxKeepAliveRequests` | Giới hạn request tái sử dụng connection | Total throughput |
| `Executor` | Shared worker pool nếu Connector tham chiếu | Tăng năng lực database |

Nếu Connector sử dụng Executor riêng, `maxThreads` đặt trên Connector có thể không còn là worker limit thực tế. Kiểm tra cấu hình Executor đang được dùng.

### 12.1. Fragment server.xml minh họa

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="160"
           maxConnections="2000"
           acceptCount="100"
           connectionTimeout="20000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100" />
~~~

Những giá trị này chỉ để làm bài lab; không phải khuyến nghị production. Tùy protocol handler, các defaults và giới hạn có thể khác. Cần benchmark trên đúng hardware/workload.

### 12.2. Tăng maxThreads có thể gây hậu quả ngược

Tăng worker từ 160 lên 320 đôi khi giúp khi thread là bottleneck và downstream còn dư capacity. Nhưng nếu pool JDBC chỉ có 24 connections, nhiều threads hơn có thể đồng thời chờ DB, tăng GC, tail latency và timeout.

Đừng “tuning” bằng cách tăng mọi thông số cùng lúc.

## 13. Servlet synchronous và asynchronous

Với Servlet đồng bộ, request thường giữ worker thread trong lúc thực thi và đợi JDBC/HTTP blocking. Khi dependency chậm, thread bị giữ lâu.

Với Servlet async:

- Request vẫn chưa hoàn tất dù thread đã được trả về.
- Request completion/callback vẫn cần executor hoặc thread.
- DB connections, sockets, CPU và downstream concurrency vẫn là giới hạn.
- Timeout, cancellation và cleanup cần được thiết kế.
- Busy thread count không còn đủ để suy ra requests in flight.

Async có thể giải quyết một dạng thread starvation, không thay thế capacity planning.

## 14. JDBC pool là ngân sách concurrency riêng

Ví dụ Context-local DataSource dùng DBCP 2 của Tomcat:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="SECRET_FROM_MANAGED_SOURCE"
              maxTotal="24"
              initialSize="2"
              maxIdle="12"
              maxWaitMillis="1000"
              testOnBorrow="true"
              validationQuery="SELECT 1" />
</Context>
~~~

Đây là fragment minh họa, không phải config dùng trực tiếp với secret thật. `maxTotal`/`maxWaitMillis` là tên thuộc tính DBCP 2; Tomcat JDBC pool có các tên khác như `maxActive`/`maxWait`.

### 14.1. DB borrow wait khác query duration

Một request có thể mất:

~~~text
Borrow JDBC Connection: 450 ms
Execute SQL query:        30 ms
Commit and return:       10 ms
Other application work:  20 ms
Total server time:      ~510 ms
~~~

Nếu dashboard chỉ báo SQL execution 30 ms, đội vận hành có thể bỏ qua bottleneck 450 ms chờ mượn connection. Cần đo pool waiters, borrow wait và transaction time.

### 14.2. Tính pool budget của cả cluster

Ví dụ database cho phép 220 connections; reserve 40 cho quản trị, 30 cho dịch vụ khác:

\[
C_{\mathrm{available}} = 220 - 40 - 30 = 150
\]

Sáu Tomcat instances, mỗi instance pool tối đa 24:

\[
C_{\mathrm{configured}} = 6 \times 24 = 144
\]

Nếu rollout tạm thời có tám instances:

\[
8 \times 24 = 192 > 150
\]

Vì thế tính peak replica count, parallel deployments và connection pool của các application khác trên cùng node, không chỉ số replica ở steady state.

### 14.3. Little’s Law cho DB work

Nếu một DB operation có throughput ổn định 300 ops/s và mean connection-hold time 40 ms:

\[
L_{\mathrm{DB}} = 300 \times 0.040 = 12\text{ active DB leases (mean)}
\]

Đây không phải bằng chứng pool tối đa 12 đã đủ. Cần đo burst, query tail và headroom. Một HTTP request có thể thực hiện nhiều DB operations, nên sử dụng số ops/s của database, không thay thẳng bằng HTTP RPS.

## 15. Các điểm nghẽn phổ biến

| Dấu hiệu | Khả năng | Kiểm tra tiếp |
|---|---|---|
| Busy servlet threads cao, CPU thấp, DB waiters cao | Blocking trên JDBC pool | Pool max, borrow wait, transaction length |
| CPU cao, DB wait thấp | CPU-bound work hoặc GC | Profiler, allocation, GC logs |
| Nhiều TCP connections nhưng busy threads thấp | Keep-alive idle | Connection/keep-alive metric |
| Request queue tăng, DB active thấp | Connector/proxy/lock khác | Thread dump, LB pending requests |
| p50 ổn nhưng p99 tăng | Queueing, outlier node, GC, dependency tail | Histograms, traces theo node |
| Offered load tăng, goodput giảm | Saturation/collapse | Queue, CPU, DB, errors |
| 502/504 tăng tại LB | Backend timeout/failure | Proxy and Tomcat timing |
| 429/503 tăng | Admission control/rate limit | Load shedding policy và SLO |
| Load generator không đạt target rate | Generator bottleneck | CPU/network/VUs, dropped arrivals |

Trước khi sửa `maxThreads`, hãy xác định tài nguyên đang thật sự bị tắc.

## 16. Queueing và điểm đầu gối capacity

Ở mức sử dụng thấp, tăng offered RPS có thể làm goodput tăng gần tuyến tính. Gần saturation, queue wait tăng nhanh; p99 thường suy giảm trước khi throughput sụp đổ.

~~~text
Latency
   ^
   |                           /
   |                        __/
   |                    ___/
   |                ___/
   |______________/
   +----------------------------------> Offered RPS
                 vùng bắt đầu saturation
~~~

Target production nên thấp hơn điểm đầu gối đủ để xử lý burst, failover, GC pause, cache miss và maintenance.

### 16.1. Headroom không có một giá trị chuẩn

Có thể bắt đầu với heuristic CPU headroom 20–30% cho một số workload, nhưng không coi đó là tiêu chuẩn của Tomcat. Workload I/O-bound có thể nghẽn khi CPU còn rảnh. Dùng load test và N-1 để xác định biên thực sự.

## 17. Steady, peak và degraded-mode targets

Một capacity plan hữu ích có ba chế độ:

| Chế độ | Điều kiểm thử |
|---|---|
| Steady | Workload thường ngày; latency SLO, error, cost ổn định |
| Peak/spike | Burst/campaign; không queue tăng vô hạn, tail trong mục tiêu peak |
| Degraded/N-1 | Mất node hoặc dependency chậm; vẫn ưu tiên business-critical operations |

Ví dụ tham khảo **chỉ dùng trong bài tập**:

~~~text
Steady: 400 RPS trong 30 phút
  p95 < 250ms; p99 < 700ms; lỗi < 0.5%

Peak: 700 RPS trong 10 phút
  p95 < 450ms; p99 < 1200ms; lỗi có giới hạn

N-1: mất 1/4 nodes
  Critical requests được phục vụ theo policy
  Không tăng queue không giới hạn
  Thời gian phục hồi có mục tiêu rõ
~~~

Khi một node trong cụm 4 node bị loại, ba node còn lại có thể nhận khoảng 4/3 tải bình thường mỗi node nếu traffic cân bằng, nhưng sticky session/cache/DB có thể làm phân phối không đều.

## 18. AccessLogValve và thời gian xử lý tại Tomcat

Tomcat có `AccessLogValve` với các token:

| Token | Ý nghĩa | Đơn vị |
|---|---|---|
| `%D` | Request processing time | **Microseconds** |
| `%T` | Request processing time | **Seconds** |
| `%F` | Time until response commit | **Milliseconds** |
| `%s` | HTTP status | Integer |
| `%b` | Response bytes không tính header | Bytes |
| `%m` | HTTP method | Text |
| `%U` | URI path, không query string | Text |

Ví dụ fragment Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="perf_access."
       suffix=".log"
       rotatable="true"
       maxDays="7"
       pattern='%t "%m %U" %s %b %D' />
~~~

Nếu log `%D=250000` nghĩa là khoảng **250 ms**, không phải 250.000 ms. `%F` chỉ đo đến lúc response commit; với streaming/async cần xem semantics đầy đủ.

Không thêm `Authorization`, cookie, query chứa token hoặc body vào access log chỉ để đo performance. Đưa record an toàn tới histogram/metrics pipeline phù hợp thay vì tính p99 từ một counter tổng processing time.

## 19. JMX và các metric saturation

Tomcat có các MBean liên quan ThreadPool/GlobalRequestProcessor/Connector và JNDI datasource theo cấu hình.

Ví dụ dạng ObjectName thường gặp:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Tên MBean chính xác phụ thuộc runtime, protocol/Connector name, domain và Executor. Hãy khám phá từ node thật trước khi xây dashboard.

| Loại metric | Ví dụ | Mục đích |
|---|---|---|
| Gauge | `currentThreadsBusy`, `currentThreadCount` | Bận worker |
| Gauge | Connection count, in-flight requests | Socket/request occupancy |
| Counter | Request count, error count | Throughput/error |
| Histogram | HTTP request duration, DB borrow duration | p95/p99 |
| Gauge | JDBC active/idle/waiters | Pool saturation |
| JVM metrics | CPU, GC pause, heap, Metaspace | Compute/memory pressure |
| LB metrics | Pending, upstream latency, 502/504 | Queue trước Tomcat |

Với shared Executor, busy thread metric phải được hiểu theo Executor thực sự đang xử lý request.

### 19.1. Counters không tự tạo ra p99

Tổng `processingTime` và `requestCount` có thể ước tính mean nếu metric và reset semantics phù hợp, nhưng không suy được p99. Cần histogram/distribution với buckets đủ phân giải quanh SLO.

## 20. Open và closed load-testing models

| Mô hình | Cách tạo request | Lợi ích | Hạn chế |
|---|---|---|---|
| Closed | N virtual users; user thường đợi response trước lần tiếp theo | Test hành trình có session/think time | Khi server chậm, arrival rate tự giảm |
| Open | Đặt arrival rate độc lập với response duration | Test năng lực chịu arrival/peak RPS | Cần load generator đủ resources |
| Hybrid | Ghép workload theo hành trình và arrival | Gần workload thực tế | Khó mô hình/giải thích hơn |

### 20.1. Coordinated omission

Trong closed model, nếu Tomcat pause 5 giây, virtual users đang chờ có thể không gửi request mới suốt 5 giây. Tool ghi ít request chậm hơn so với thực tế khi arrival của người dùng ngoài đời vẫn tiếp tục.

Đó là một dạng **coordinated omission**. Khi kiểm tra capacity theo arrival rate, ưu tiên open model và theo dõi offered/achieved RPS, dropped arrivals, generator saturation và client-observed duration.

Không có nghĩa closed model vô ích: nó phù hợp test user journeys, miễn kết luận phản ánh đúng mô hình đã dùng.

## 21. Ví dụ k6 constant-arrival-rate

k6 là công cụ riêng, không đi kèm Tomcat. Ví dụ này chỉ dùng trên hệ thống lab/staging bạn có quyền thử tải.

~~~javascript
import http from 'k6/http';
import { Rate } from 'k6/metrics';

const badOutcome = new Rate('bad_outcome');

export const options = {
  scenarios: {
    catalog: {
      executor: 'constant-arrival-rate',
      rate: 400,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 150,
      maxVUs: 500
    }
  },
  thresholds: {
    'http_req_duration{endpoint:catalog}': [
      'p(95)<250',
      'p(99)<700'
    ],
    bad_outcome: ['rate<0.005'],
    dropped_iterations: ['count==0']
  }
};

export default function () {
  const base = __ENV.BASE_URL;
  if (!base) {
    throw new Error('BASE_URL is required');
  }

  const response = http.get(base + '/catalog', {
    tags: { endpoint: 'catalog' },
    timeout: '5s'
  });

  badOutcome.add(response.status !== 200);
}
~~~

Chạy trong môi trường kiểm thử được phép:

~~~bash
BASE_URL="https://staging.example.test" k6 run catalog.js
~~~

Giải thích:

- `rate=400` là target **iterations bắt đầu/giây**, không bảo đảm 400 completed successful RPS.
- `dropped_iterations` cho biết arrival bị bỏ do tool không tạo kịp; cần đo thêm CPU/network của generator.
- `preAllocatedVUs`/`maxVUs` là capacity của generator, không phải Tomcat worker limit.
- `http_req_duration` gồm sending, waiting và receiving theo k6 metric; không bao gồm mọi thời gian DNS/connect/TLS.
- `bad_outcome` kiểm tra HTTP status 200; nghiệp vụ phức tạp nên bổ sung validation body/outcome.
- Một bài 5 phút chỉ là ví dụ ngắn; soak/steady acceptance có thể cần lâu hơn.

## 22. Thiết kế chiến dịch kiểm thử tải

Một chương trình đo hiệu năng nên có:

1. **Smoke:** test đúng endpoint, correctness, trace/metrics.
2. **Warm-up:** ổn định JVM JIT, pools, caches.
3. **Steady:** giữ offered RPS mục tiêu đủ lâu.
4. **Ramp:** tăng RPS từng bước tìm vùng điểm đầu gối.
5. **Stress:** vượt target có kiểm soát, quan sát overload.
6. **Spike:** mô phỏng burst và khả năng recover.
7. **Soak:** tải lâu để phát hiện connection/memory/thread leak.
8. **N-1/failover:** loại node hoặc làm dependency chậm trong lab.
9. **Recovery:** giảm tải, xác minh queues và latency về baseline.

### 22.1. Điều kiện dừng an toàn

Dừng khi lỗi/latency vượt hard limit đã phê duyệt, DB gần cạn, request queue tăng không có giới hạn, disk/heap/GC/network đạt ngưỡng nguy hiểm hoặc generator không đủ năng lực tạo tải. Không cần làm server crash để chứng minh giới hạn.

### 22.2. Giữ điều kiện so sánh ổn định

Lưu lại:

~~~text
Tomcat version / JDK / JVM options
WAR release ID, deploy mode, session strategy
Node CPU/RAM, zone, replicas, autoscaling
Connector/Executor settings
DB pool config and database dataset
Proxy routing and retry policy
Traffic mix, payload size, cache state
Generator location, version and open/closed model
Warm-up, test duration, offered RPS and expected result
Latency percentiles, errors, goodput and queue metrics
~~~

Nếu test A có cache warm còn test B cold, không thể kết luận thay đổi `maxThreads` gây toàn bộ khác biệt.

## 23. Đọc capacity curve và xác định target thực tế

Bảng **giả định**:

| Offered RPS | Goodput RPS | p95 | p99 | Errors | CPU | DB waiters |
|---:|---:|---:|---:|---:|---:|---:|
| 200 | 200 | 100 ms | 220 ms | 0% | 28% | 0 |
| 400 | 399 | 140 ms | 320 ms | 0,25% | 45% | 0 |
| 600 | 595 | 220 ms | 650 ms | 0,83% | 66% | 2 |
| 800 | 730 | 700 ms | 3.500 ms | 8,75% | 83% | 45 |
| 1.000 | 690 | 2.800 ms | 9.000 ms | 31% | 89% | 100 |

Nếu acceptance yêu cầu errors dưới 0,5%, p99 dưới 700 ms, thì 600 RPS **không đạt** dù p99 còn trong mục tiêu. 400 RPS có thể đạt ở test này nhưng vẫn cần headroom và N-1.

Không chọn offered RPS lớn nhất vì hệ thống đã chạy tại đó vài phút. Capacity phải đạt **đồng thời** latency, goodput, errors, queue stability và dependency budgets.

## 24. Admission control, bounded queues và backpressure

Một hệ thống tốt biết khi nào phải từ chối hoặc trì hoãn công việc thay vì giữ mọi request vô hạn.

Các biện pháp:

- Rate limit/429 theo API contract.
- Server overload 503 có kiểm soát.
- Concurrency limiter/bulkhead theo dependency.
- Bounded queue và rejection policy.
- Deadline/timeout gồm cả thời gian chờ.
- Retry budget, exponential backoff và jitter.
- Ưu tiên operation quan trọng.
- Bảo vệ JDBC và HTTP client pools.

Nếu DB chỉ xử lý bền vững 250 operations/s mà Tomcat tiếp nhận 1.000 operations/s, việc tăng threads và queue có thể chỉ làm timeout lan rộng. Từ chối sớm một phần traffic có thể giúp giữ hệ thống phục hồi được.

**Tuy nhiên:** 429/503 vẫn phải được tính theo SLO policy. Load shedding có chủ đích không cho phép xóa response lỗi khỏi báo cáo để nhìn số đẹp.

## 25. Chẩn đoán CPU, I/O, GC và lock contention

### 25.1. CPU-bound

Serialization lớn, nén, tính toán hoặc template render có thể khiến CPU cao. Tăng threads có thể tạo nhiều context switching mà không tăng throughput. Dùng CPU profiler, tối ưu thuật toán, caching và scale compute khi hợp lý.

### 25.2. I/O-bound

Request đợi JDBC/HTTP dependency thường có busy threads cao nhưng CPU thấp. Cần quan sát wait time, connection pool và downstream latency, không chỉ tăng `maxThreads`.

### 25.3. GC/allocation-bound

p99 spike có thể trùng GC pause hoặc allocation quá cao do JSON/logging/buffering. Xem GC logs, heap pressure, allocation profile và memory limit; tăng concurrency có thể làm tình trạng xấu hơn.

### 25.4. Lock contention

Một `synchronized` lock chung hoặc shared cache lock có thể nối hàng request ngay trong ứng dụng dù DB/CPU chưa bão hòa. Dùng thread dump, profiler và lock wait metrics.

## 26. So sánh test trực tiếp Tomcat với test qua LB

~~~text
Client -> CDN/WAF -> Reverse proxy/LB -> Tomcat -> DB
~~~

| Test | Mục đích chính | Giới hạn |
|---|---|---|
| Tomcat direct trong lab | Baseline code/container latency | Không đo toàn bộ edge/TLS |
| Qua ingress staging | Proxy routing, queueing, HTTP/TLS behavior | Chưa chắc giống user Internet |
| Từ client region | End-to-end HTTP latency | Ít chi tiết root cause |
| DB benchmark | Query throughput và connection limits | Không tính Servlet/auth/JSON |
| Full user journey | Business correctness/session/cookie | Cần telemetry thêm để tìm bottleneck |

Nếu Tomcat direct đạt 900 RPS nhưng qua proxy chỉ 650 RPS, cần xem ingress workers, TLS, buffering, network, upstream connections và retries; không tự kết luận Connector là thủ phạm.

## 27. Dashboard và cảnh báo phù hợp

| Nhóm | Metric quan trọng | Phân nhóm hữu ích |
|---|---|---|
| Latency | p50/p95/p99 histogram | Route template, node, version |
| Traffic | Offered, completed, goodput | Ingress, endpoint |
| Errors | 5xx, timeout, 429/503, business failures | Error category |
| Saturation | CPU/GC, busy threads, connections | Connector, node |
| Database | Borrow wait, active/idle/waiters | DataSource, DB |
| Queues | Depth, wait duration, rejects | Queue/bulkhead |
| Deployment | Ready replicas, version, rollback | Cluster/release |
| Test validity | Generator dropped arrivals, VU usage | Test run |

Không dùng raw URL, session ID, user ID hoặc token làm metric labels. Nếu cần request cụ thể, dùng tracing/log có redaction và quyền truy cập hạn chế.

Cảnh báo nên kết hợp SLO burn rate, p99, error rate, pool waiters, queue growth và readiness. CPU cao một mình không đủ kết luận overload; hệ thống có thể nghẽn ở DB khi CPU chỉ 20%.

## 28. Bài lab: tìm capacity dưới SLO

**Mục tiêu:** xác định mức offered load cao nhất đạt các điều kiện latency, errors, goodput và ổn định hàng đợi của một ứng dụng Tomcat 10.1 trong lab/staging.

### Bước 1. Chuẩn bị

- Tomcat 10.1 và JDK được hỗ trợ.
- WAR có `GET /catalog`, `GET /product/{id}` và `POST /cart` dùng dữ liệu giả.
- Database test đủ dữ liệu, cache policy được ghi nhận.
- LB/ingress staging nếu production sử dụng.
- Metrics: request latency histograms, busy threads, CPU/GC, pool waiters, DB query.
- Load generator hỗ trợ open arrival rate, chạy từ vùng mạng được phép.

### Bước 2. Chốt acceptance contract

~~~text
Load profile:
  GET /catalog       70%
  GET /product/{id}  25%
  POST /cart          5%

Steady phases:
  300, 400, 500, 600 RPS; mỗi pha 15 phút sau warm-up

Acceptance:
  p95 < 250ms, p99 < 700ms
  unexpected outcomes < 0.5%
  no dropped arrivals
  goodput được tính riêng
  no unbounded queue growth
~~~

Số minh họa, không phải chuẩn chung. Đo riêng nhóm endpoint để tránh traffic GET rẻ che tail latency của POST.

### Bước 3. Đo baseline

Ghi:

~~~text
Tomcat/JDK/WAR:
Node CPU/RAM/replica count:
Connector/Executor:
JDBC pool maxTotal:
DB max_connections:
Cache warm/cold:
Proxy/ingress:
Baseline throughput:
Mean/p50/p95/p99:
Error ratio:
~~~

### Bước 4. Chạy ramp và steady

Tăng từng pha, quan sát offered/achieved RPS, p50/p95/p99, error, CPU, GC, busy threads, DB waiters và queue. Kiểm tra generator không drop arrival. Dừng sớm nếu vượt ngưỡng an toàn.

### Bước 5. Kiểm tra Little’s Law

Ở một pha ổn định:

~~~text
Completed throughput: 400 RPS
Mean HTTP duration: 150 ms
Predicted mean in-flight = 400 × 0.15 = 60

Observed mean in-flight: 63
~~~

Sai lệch có thể do measurement boundaries, sampling hoặc traffic variance; không so predicted mean với **max** in-flight.

### Bước 6. Tạo dependency bottleneck trong lab

Giảm pool size hoặc thêm delay ở fake dependency trong lab. Quan sát request in-flight, busy threads, pool waiters, p99 và goodput. Không thực hiện trên production DB dùng chung.

### Bước 7. Thử một thay đổi mỗi lần

Ví dụ tối ưu query, caching, JDBC borrow timeout, concurrency limiter, Connector threads hoặc replica count. So sánh test cùng workload và kiểm tra không “cải thiện p99” chỉ bằng cách reject nhiều request hơn.

### Bước 8. N-1 và recovery

Drain một node trong staging, tiếp tục steady load, đo tail/errors và pool. Khôi phục node, xác nhận queue giảm, session/auth vẫn đúng và latency quay về baseline.

### Bước 9. Báo cáo

| Pha | Offered RPS | Goodput RPS | p95 | p99 | Error % | In-flight avg/max | Busy threads | DB waiters | PASS? |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |
| 300 RPS | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |
| 400 RPS | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |
| 500 RPS | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |
| 600 RPS | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |
| N-1 | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Ghi đo | Đánh giá |

Chỉ điền số đo thực tế. Gắn version/config, timestamp, tool output và đồ thị để người khác tái lập.

## 29. Checklist production

### SLI/SLO

- [ ] SLI có ranh giới đo, endpoint, user/traffic population và success contract?
- [ ] p50/p95/p99 có đủ sample và histogram bucket phù hợp?
- [ ] Đã tách mean khỏi percentile khi áp dụng Little’s Law?
- [ ] Timeout, 5xx, 429/503 và business errors được tính rõ?
- [ ] Phân biệt SLO dài hạn với load-test acceptance?
- [ ] Có error budget và alert burn rate?

### Capacity và Tomcat

- [ ] Đo offered, accepted, completed throughput và goodput?
- [ ] Phân biệt sessions, users, sockets, busy threads và in-flight?
- [ ] Kiểm tra Connector `maxThreads`/`maxConnections`/`acceptCount` và shared Executor?
- [ ] Biết synchronous/async work ảnh hưởng busy threads khác nhau?
- [ ] Pool JDBC có ngân sách toàn cluster và replica surge?
- [ ] Có timeout, bounded queue, admission control và retry budget?
- [ ] Có headroom cho spike, failover và cache miss?

### Kiểm thử

- [ ] Test chỉ chạy trên hệ thống được phép, có stop conditions?
- [ ] Traffic mix/payload/data/cache tương đương production?
- [ ] Có warm-up, steady, ramp, spike, soak và recovery theo nhu cầu?
- [ ] Chọn đúng open/closed model và biết coordinated omission?
- [ ] Generator có đủ capacity, không dropped arrivals ngoài policy?
- [ ] So sánh cùng hardware/JDK/WAR/DB config và thời lượng?
- [ ] Đã test N-1, rolling deployment và overload recovery?
- [ ] Có rollback/canary và báo cáo số liệu đủ tái lập?

### Quan sát và bảo mật

- [ ] Dashboard có latency, traffic, errors, saturation?
- [ ] Có DB borrow wait, busy threads, CPU/GC, queue metric?
- [ ] Không ghi credential, session ID, token hoặc PII vào metric labels/log?
- [ ] Biết dùng thread dump/trace/GC metrics để xác định bottleneck?
- [ ] Chỉ tuning một điểm có giả thuyết và đo trước/sau?

## 30. Kết quả cần đạt sau bài học

Sau bài này, người học cần có thể:

1. Phân biệt latency, throughput/goodput, concurrency và saturation.
2. Viết SLI/SLO có success semantics, percentile, cửa sổ và phạm vi đo.
3. Giải thích p95/p99 và vì sao không cộng hoặc lấy trung bình percentiles.
4. Áp dụng Little’s Law với throughput và **mean** duration của một hệ thống ổn định.
5. Phân biệt HTTP in-flight, users/sessions, TCP connections, Servlet workers và DB leases.
6. Giải thích `maxThreads`, `maxConnections`, `acceptCount` và shared Executor của Tomcat.
7. Tính JDBC connection budget toàn cluster kể cả rolling surge.
8. Nhận diện điểm nghẽn CPU, JDBC, GC, lock và queue qua metric kết hợp.
9. Thiết kế test open arrival-rate và hiểu coordinated omission.
10. Chọn capacity target đạt đồng thời latency, errors, goodput và độ ổn định, có headroom và N-1.

**Kết luận:** Một hệ thống Tomcat có hiệu năng tốt không phải hệ thống đạt RPS cực đại bất chấp hậu quả; đó là hệ thống phục vụ đủ số operation đúng hạn, không tạo hàng đợi không giới hạn, không làm sập dependency và phục hồi khi tải/hạ tầng biến động.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): giới hạn worker/connection, accept backlog và timeout.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared worker pools.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): AccessLogValve timing tokens.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX và runtime metrics.
- [Apache Tomcat 10.1 — JNDI DataSource Examples](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): JDBC pool và connection handling.
- [Apache Tomcat 10.1 — Tomcat JDBC Connection Pool](https://tomcat.apache.org/tomcat-10.1-doc/jdbc-pool.html): pool saturation và timeout.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLI/SLO và error budgets.
- [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, saturation.
- [Grafana k6 — Open and Closed Models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/): arrival vs concurrent virtual users.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): rate-controlled test.

