# Đo đường cơ sở trước khi thay cấu hình

Tối ưu hiệu năng Apache Tomcat không bắt đầu bằng việc tăng `maxThreads`, tăng heap hoặc đổi `keepAliveTimeout`. Nó bắt đầu bằng một câu hỏi kiểm chứng được: **hệ thống hiện tại xử lý được loại tải nào, ở mức độ trễ, tỷ lệ lỗi và mức sử dụng tài nguyên bao nhiêu?** Câu trả lời đã đo và ghi lại chính là **đường cơ sở hiệu năng (performance baseline)**.

Một lần thay đổi `server.xml` có thể khiến throughput tăng nhưng p99 latency xấu đi, hoặc làm request nhanh hơn trong benchmark nhân tạo nhưng tăng lỗi khi kết nối thật qua reverse proxy. Không có baseline đủ chuẩn, rất khó biết sự thay đổi có ích, có gây regression hay chỉ là kết quả của cache/JIT/GC/tải backend biến động.

Bài học này thuộc chương **Hiệu năng** của lộ trình vận hành **Apache Tomcat** như một servlet container cho ứng dụng web Java. Ta sẽ xây cách đo lặp lại được, từ HTTP Connector, servlet request, thread/connection pools, JVM và garbage collection đến CPU, bộ nhớ, JNDI DataSource, proxy, database và các dịch vụ phụ thuộc. Kết quả cuối là một hồ sơ **before/after** có căn cứ để đề xuất, thử nghiệm và rollback cấu hình production.

## 1. Baseline là gì và không phải là gì?

### 1.1. Định nghĩa

**Baseline** là tập số đo cùng bối cảnh được cố định đủ rõ để có thể đối chiếu ở các lần sau:

- Đo **điều gì**: throughput, latency percentile, lỗi, connection/thread saturation, CPU, GC, database.
- Đo **ở đâu**: client, edge/proxy, Tomcat, JVM, OS hay backend.
- Đo **trong điều kiện gì**: request mix, đồng thời, arrival rate, payload, cache, JDK/Tomcat/OS, dữ liệu.
- Đo **khi nào và bao lâu**: warm-up, steady state, ramp-up, cooldown, nhiều lần lặp.
- Đo **bằng công cụ nào**: access log, JMX, load generator, tracing, OS metrics.
- Đo **trước phiên bản thay đổi nào**: application build, config snapshot, resource limits.

Baseline tốt là **một mô tả về hành vi hệ thống trong điều kiện xác định**, không phải một con số tốc độ tối đa chung cho mọi loại traffic.

### 1.2. Những điều không phải baseline đáng tin cậy

- Một lần gọi `curl` đến `/health` trả 200 trong 3 ms.
- Một ảnh dashboard vào lúc ít người truy cập nhưng không ghi mốc thời gian hoặc lưu lượng.
- Một lần benchmark từ laptop qua Wi-Fi rồi so với lần khác chạy trong datacenter.
- Con số `maxThreads=200` trong `server.xml` được xem như bằng chứng Tomcat có thể xử lý 200 request/giây.
- Một phép đo average latency mà không có p95/p99, lỗi và số lượng request.
- Chạy test với connection keep-alive ở bản A, nhưng tắt keep-alive ở bản B.
- Test mà database cache và JIT ở trạng thái khác nhau, hoặc phiên bản ứng dụng đã thay.

### 1.3. Vì sao phải đo **trước** khi sửa cấu hình?

Giả sử bạn tăng `maxThreads` từ 200 lên 400 và p95 giảm 20%. Cần hỏi: liệu kết quả do thread count hay do cache vừa được làm nóng, backend lúc đó nhàn hơn, load generator thay đổi hoặc metric aggregation khác? Nếu không ghi trạng thái trước, bạn không biết chắc.

Một thay đổi có thể chuyển nút thắt sang nơi khác: thêm request threads khiến hàng chờ JDBC dài hơn, database CPU tăng, hoặc mức sử dụng RAM/GC tăng. Vì vậy quyết định tuning luôn dựa trên **độ trễ + thông lượng + lỗi + saturation**, không chỉ một chỉ số.

## 2. Xác định mục tiêu và câu hỏi thử nghiệm

### 2.1. Chọn một mục tiêu đo được

Ví dụ một API đặt hàng có mục tiêu:

- Duy trì `POST /api/orders` ở 120 requests/giây trong steady state.
- p95 latency phía client dưới 250 ms và p99 dưới 500 ms.
- HTTP 5xx nhỏ hơn 0,5% trong cửa sổ đo.
- Không có tăng GC pause bất thường hoặc queue JDBC không kiểm soát.
- Không có request bị bỏ hoặc chưa hoàn tất khi kết thúc test.

**Đây là giả định minh họa, không phải SLO chuẩn của Tomcat.** Mục tiêu thật phải xuất phát từ nhu cầu nghiệp vụ, SLO dịch vụ và hạ tầng.

### 2.2. Viết giả thuyết, không chỉ viết “tuning”

Ví dụ:

> Khi p95 cao ở 120 RPS, thread pool của Connector thường xuyên đầy và request phải chờ. Nếu đúng, tăng capacity xử lý request có kiểm soát có thể giảm queue delay mà không làm tăng độ trễ JDBC/GC.

Để kiểm tra cần đo **current busy threads**, cấu hình Executor, active DB connections, waiting threads, CPU và response times **trước** khi điều chỉnh.

Giả thuyết ngược có thể là: thread pool chưa đầy nhưng database connection pool đạt ngưỡng; tăng `maxThreads` sẽ không sửa nguyên nhân và có thể làm nó tệ hơn.

### 2.3. Phân biệt phép thử

| Loại | Câu hỏi chính | Kết quả mong muốn |
|---|---|---|
| Baseline ở tải đại diện | Hệ thống hiện đang ra sao? | Hồ sơ thực tế trước thay đổi |
| Load test | Với tải kỳ vọng, SLO có được đáp ứng? | p95/p99, lỗi, tài nguyên ở mức tải cố định |
| Capacity test | Khi tăng arrival rate, điểm bắt đầu suy giảm ở đâu? | Capacity ceiling và knee point |
| Stress test | Khi vượt công suất, hệ thống thất bại thế nào? | Error mode, queue growth, recovery |
| Soak/endurance test | Khi chạy lâu, có leak/drift không? | Memory, threads, handles, GC, lỗi theo giờ |
| Spike test | Khi tải tăng đột ngột, có phục hồi không? | Queue, autoscaling, latency recovery |
| Microbenchmark | Một đoạn code/hàm có nhanh hơn không? | CPU/allocations/operation trong điều kiện kiểm soát |

**Không thay thế end-to-end baseline của Tomcat bằng microbenchmark.** Một Servlet hoạt động nhanh trên máy local có thể vẫn chậm khi qua TLS, auth, DB và proxy.

## 3. Vẽ đường đi của request trước khi đo

### 3.1. Bản đồ hệ thống

~~~mermaid
flowchart LR
    U[Load generator / Client] --> P[CDN / Proxy / LB]
    P --> T[Tomcat Connector]
    T --> W[Executor / Servlet threads]
    W --> A[Filters + App / JSP]
    A --> D[(JDBC / Database)]
    A --> X[External API / Cache]
    T --> M[AccessLogValve / JMX]
    A --> R[App metrics / tracing]
~~~

Cần biết `wss`, HTTP/2, TLS termination, gzip, cache, keep-alive và connection pooling diễn ra ở tầng nào. Trong test, cùng URL công khai không nhất thiết đi tới cùng Tomcat node nếu load balancer phân phối và có sticky session.

### 3.2. Chọn điểm đo và thời gian cụ thể

| Vị trí | Câu hỏi đo | Nguồn dữ liệu |
|---|---|---|
| Load generator | Người gọi thực sự thấy độ trễ/lỗi gì? | k6, Gatling, JMeter, curl test |
| Proxy / Load balancer | Có upstream queue/retry/timeout không? | Proxy access logs, edge metrics |
| Tomcat | Container xử lý bao lâu, trả HTTP status gì? | AccessLogValve, JMX, Manager status |
| Servlet/filter | Thời gian trong ứng dụng và async lifecycle? | Tracing/metrics theo route |
| JDBC pool | Connection đang bận/chờ bao nhiêu? | DataSource/pool metrics |
| Database | Query time, pool size, locks, CPU? | DB telemetry |
| JVM | Heap/GC/threads/allocations có áp lực không? | JVM metrics, GC logs, JFR |
| Host/container | CPU quota, RSS, I/O, network, FD? | OS/cgroup metrics |

**Latency ở client không bằng latency ở Tomcat.** Thời gian tại client có thể gồm DNS, TCP/TLS, proxy, request upload và response download. Muốn xác định nút thắt phải đo các tầng với cùng test window.

### 3.3. Cần tách các route có bản chất khác nhau

- `GET /health`: trả lời nhanh, không đại diện business.
- `GET /catalog`: có cache, response JSON.
- `POST /orders`: authentication, validation, transaction DB.
- `GET /reports/export`: streaming, response lớn.
- WebSocket/SSE/Servlet async: lifecycle khác request JSON ngắn.

Tối ưu Connector dựa vào `/health` có thể không giúp `/orders`; vì thế baseline phải **có traffic mix và route-specific metrics**.

## 4. Bộ chỉ số tối thiểu để có baseline hữu ích

### 4.1. Bốn nhóm chỉ số cốt lõi

| Nhóm | Chỉ số | Giá trị chẩn đoán |
|---|---|---|
| Traffic | Offered arrival rate, completed RPS, số request, concurrency | Biết mức tải gửi vào và mức hoàn tất |
| Latency | p50, p90, p95, p99, max; ở client và Tomcat | Thấy phần đuôi phân phối, không chỉ trung bình |
| Errors | 4xx/5xx, timeout, connect fail, aborted, bad response | Không “tăng hiệu năng” bằng cách bỏ request |
| Saturation | Busy threads, connections, queue, CPU, GC, DB pool waits | Xác định tài nguyên chạm giới hạn |

Có thể bổ sung throughput tính theo bytes, request/response size, TLS handshake, rate-limit rejects, session count và thời gian phụ thuộc tùy đặc điểm ứng dụng.

### 4.2. Throughput phải chỉ rõ là offered hay completed

Nếu load generator cố tạo 300 requests/giây nhưng chỉ 200 request/giây hoàn tất, hai giá trị có ý nghĩa khác nhau:

- **Offered load = 300 arrivals/s**: tốc độ yêu cầu mà test muốn đưa vào hệ thống.
- **Completed throughput = 200 responses/s**: tốc độ request thực sự hoàn tất.
- 100 request/giây chênh lệch không tự đồng nghĩa request bị mất; chúng có thể đang pending hoặc bị từ chối/timeout tùy khoảng đo.

Báo cáo cả số đã gửi, đã hoàn tất, thất bại và in-flight cuối cửa sổ. Không dùng số VUs làm đồng nghĩa RPS.

### 4.3. Percentile là gì?

- p50: khoảng 50% request có latency không vượt giá trị này.
- p95: khoảng 95% không vượt giá trị này.
- p99: khoảng 99% không vượt giá trị này.

Ví dụ **giả lập**: avg 80 ms, p95 180 ms, p99 700 ms. Trung bình đẹp vẫn có thể đi kèm một nhóm nhỏ request rất chậm.

Đặc biệt, p99 từ vài chục request không đủ tin cậy. Cần số lượng mẫu đủ lớn, chọn cửa sổ ổn định và ghi rõ phương pháp aggregation.

### 4.4. Không tính “p95 của các p95” để ra p95 toàn tập

Nếu hai node có số request khác nhau, trung bình số học của p95 của node A và B **không cho ra p95 chung**. Muốn percentile hợp lệ cho toàn hệ thống cần phân phối/histogram có thể merge đúng phương pháp, hoặc dữ liệu mẫu thích hợp.

Tương tự, đừng đổi microseconds sang milliseconds cho một series mà giữ label đơn vị cũ; cần chuẩn hóa trước khi so sánh.

### 4.5. Error rate có mẫu số phù hợp

Với 10.000 request hoàn tất, 80 response 5xx:

~~~text
http_5xx_rate = 80 / 10000 = 0.8%
~~~

Đây chỉ là HTTP 5xx rate **trên tập request đã hoàn tất và quan sát được**. Connection timeout ở client, TLS handshake fail hoặc request chưa tới Tomcat phải được đếm riêng. Proxy trả 502/504 có thể không có bản ghi Tomcat tương ứng.

Báo cáo success rate, HTTP response distribution, timeout và dropped iterations ở load generator, tránh làm kết quả “tốt hơn” bằng cách bỏ failed requests.

## 5. Ghi chính xác định nghĩa thời gian

### 5.1. Trên Tomcat: %D, %{ms}T và %F

Tomcat `AccessLogValve` hỗ trợ:

| Pattern | Ý nghĩa |
|---|---|
| `%D` | Thời gian xử lý request tính bằng **microseconds** |
| `%{ms}T` | Thời gian xử lý request tính bằng **milliseconds** |
| `%T` | Thời gian xử lý tính bằng seconds |
| `%F` | Thời gian từ bắt đầu request tới lúc **commit response**, milliseconds |
| `%s` | HTTP response status code |
| `%m` | HTTP method |
| `%U` | URL path (không gồm query string) |

**`%F` không phải client-observed TTFB.** Nó chỉ đo lúc Tomcat commit response. Browser còn chịu ảnh hưởng proxy buffering và mạng.

### 5.2. Mẫu AccessLogValve để đo baseline

Khai báo trong `Host` phù hợp của `CATALINA_BASE/conf/server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="baseline-access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       buffered="true"
       encoding="UTF-8"
       pattern="%t &quot;%m %U %H&quot; %s duration_ms=%{ms}T commit_ms=%F bytes=%B" />
~~~

Đây là **snippet**, không phải một `server.xml` hoàn chỉnh. `directory="logs"` là đường dẫn theo `CATALINA_BASE`. Khi production cần JSON schema, có thể dùng `JsonAccessLogValve`, nhưng phải xác nhận tên key và đơn vị mà version tương ứng xuất ra.

### 5.3. Ví dụ đọc log

~~~text
[28/Nov/2026:15:42:11 +0700] "POST /shop/api/orders HTTP/1.1" 201 duration_ms=87 commit_ms=81 bytes=438
~~~

Con số trên chỉ là ví dụ. Nó nói Tomcat ghi response 201 cho một request với processing duration khoảng 87 ms và time-to-commit khoảng 81 ms; **không chứng minh giao dịch DB đã commit** nếu logic app trả 201 trước khi job bất đồng bộ hoàn thành.

### 5.4. Tại load generator: phải ghi time ở góc nhìn client

Một phép đo đơn lẻ với `curl` có thể giúp kiểm tra pipeline đo:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'code=%{http_code} total_s=%{time_total} ttfb_s=%{time_starttransfer}\n' \
  http://127.0.0.1:8080/shop/api/orders
~~~

`curl` báo giá trị tính bằng giây cho các biến thời gian trên; `time_starttransfer` là thời gian từ đầu đến khi nhận byte đầu tiên theo góc nhìn curl. Phép thử này **không phải benchmark có giá trị thống kê** vì chỉ có một request.

Dùng route an toàn cho `GET` trong lab; ví dụ URL `/api/orders` chỉ để minh họa cách ghi output chứ không bảo đảm ứng dụng thật có GET handler.

## 6. Chụp cấu hình và môi trường trước phép đo

### 6.1. Ghi environment fingerprint

Một baseline phải đi kèm inventory:

| Nhóm | Ví dụ cần ghi |
|---|---|
| Ứng dụng | Git commit/build ID, WAR hash, deployment mode |
| Tomcat | Version, `CATALINA_BASE`, Connector protocol, Executor type |
| JVM | Vendor/version, `-Xms`, `-Xmx`, GC, flags, virtual threads |
| Host | CPU model/vCPU quota, RAM/cgroup limit, NUMA, filesystem |
| Network | Proxy/LB, TLS termination, HTTP/1.1 vs HTTP/2, connection reuse |
| Tomcat config | `maxThreads`, `maxConnections`, `acceptCount`, `keepAliveTimeout` |
| Application | DB pool config, servlet async, cache sizes, session behavior |
| Backend | DB version/instance, data volume, index state, cache, downstream latency |
| Observability | Exporter/version, sampling, log pattern, metric unit |
| Generator | CPU/network của load generator, script, version, geographic location |
| Test | Arrival rate, VUs, think time, ramp, warmup, steady window |

Các giá trị này **phải được ghi như dữ liệu đo**, không mặc định Tomcat nào cũng dùng giá trị phổ biến trong hướng dẫn.

### 6.2. maxThreads không luôn kiểm soát số worker thật

Theo tài liệu Tomcat 11 HTTP Connector:

- `maxThreads` của Connector mặc định 200 nếu dùng private internal thread pool truyền thống.
- Nếu Connector trỏ tới một `Executor` chia sẻ, các thuộc tính thread của Connector như `maxThreads` bị **bỏ qua**; cần quan sát Executor thực tế.
- `useVirtualThreads` có thể khiến mô hình thread khác platform-thread pool, tùy Connector/JDK và cấu hình.

Vì vậy trước khi đổi `maxThreads` phải đọc đúng quan hệ `Service`, `Executor` và `Connector`. Không tin một property hiển thị `-1` qua JMX là “Tomcat không có threads”; có thể nó biểu thị property của Connector không được sử dụng vì Executor được cấu hình.

### 6.3. Ba loại giới hạn dễ bị lẫn

| Cấu hình | Vai trò tổng quát |
|---|---|
| `maxThreads` / Executor capacity | Giới hạn số threads xử lý request của thread pool phù hợp |
| `maxConnections` | Giới hạn kết nối đang được Connector accept/process theo implementation |
| `acceptCount` | Gợi ý độ dài queue ở tầng OS khi đã tới connection limit; OS có thể xử lý khác |

**Connection không đồng nghĩa request đang chạy.** Một HTTP keep-alive idle connection vẫn có thể giữ một slot connection nhưng không giữ request worker thread liên tục. HTTP/2 multiplex thêm phức tạp. Do đó không lấy `connectionCount` làm số request đang xử lý.

### 6.4. Tham số baseline cần giữ cố định

Khi so before/after, trừ chính tham số đang thử nghiệm, cần giữ nguyên:

- WAR/build, JDK, Tomcat, image/container.
- Database dataset và điều kiện cache.
- Số node, CPU/memory limits, thread/DB pool settings.
- TLS/compression/keep-alive/protocol.
- Workload profile và script.
- Vị trí generator, proxy routing và network path.
- Thời gian warmup, độ dài steady-state, cách thu metrics.

Nếu một yếu tố không giữ cố định được, ghi rõ nó là **biến nhiễu** và cân nhắc thiết kế A/B song song hoặc loại lần đo bị ảnh hưởng.

## 7. Đo sát thực tế: mô tả workload

### 7.1. Traffic mix phải đại diện nghiệp vụ

Ví dụ giả lập:

| Route | Tỷ lệ | Đặc tính |
|---|---:|---|
| `GET /api/products` | 50% | Read, cacheable, JSON vừa |
| `GET /api/orders/{id}` | 25% | Read qua DB, auth |
| `POST /api/orders` | 20% | Write transaction, validation |
| `GET /api/reports` | 5% | Query dài, payload lớn |

Một test chỉ gửi `GET /health` cho kết quả ít có ý nghĩa với workload giao dịch. Nên lấy traffic mix từ telemetry production đã ẩn danh và điều chỉnh payload/test data hợp lệ.

### 7.2. Tỷ lệ đọc/ghi, hot keys và phân phối ID

Nếu mọi virtual user chỉ đọc cùng một product ID, cache hit sẽ cao bất thường. Nếu dùng random IDs hoàn toàn chưa cache, benchmark lại không giống production có hot items.

Ghi rõ:

- Độ đa dạng của account/tenant và khóa nghiệp vụ.
- Tỷ lệ cache hit dự kiến.
- Payload request/response size.
- Có authentication token/session/cookie không?
- Có retry hoặc pagination không?
- Có image/static assets được CDN phục vụ không?
- Tỷ lệ thao tác write và rollback/cleanup test data.

### 7.3. Think time và connection reuse

Người dùng thực thường có khoảng chờ giữa các thao tác; API machine-to-machine có thể không. Load test cần đặt think time hợp lý nếu dùng virtual users (closed model).

Phải xác định HTTP keep-alive, TLS handshake reuse và số connections mỗi client. Tắt keep-alive ở một lần đo nhưng bật ở lần khác sẽ thay đổi chi phí thiết lập kết nối, không còn là so sánh công bằng.

### 7.4. Đừng để load generator thành nút thắt

Cần theo dõi CPU, network, open file descriptors, ephemeral ports, dropped iterations và lỗi client của **máy phát tải**. Nếu generator bão hòa, Tomcat có thể trông như đạt throughput thấp hơn năng lực thực.

Dùng generator tách khỏi Tomcat khi cần đo end-to-end và số lượng connection lớn. Khi test trực tiếp Tomcat để cô lập backend, ghi rõ **đã bỏ qua** proxy/TLS/caching của production.

## 8. Quan sát Tomcat qua JMX và Manager Status

### 8.1. Không benchmark “mù”

Access log giúp biết latency/status theo request, nhưng không đủ xác định **vì sao** p99 tăng. Cần đo trực tiếp runtime của Tomcat trong cùng thời gian:

- Threads đang bận và pool capacity.
- Connection count và connection limit.
- Request count, error count, bytes sent/received.
- Thời gian xử lý tích lũy/max ở MBeans thích hợp.
- Active sessions nếu webapp dùng HTTP session.
- Executor queue/active threads nếu ứng dụng dùng shared Executor.
- Servlet metrics theo app nếu có instrumentation.

Cần xác nhận các MBeans thực tế của **Connector/Executor đang chạy**. Tên bean phụ thuộc tên Service, Connector, port và cấu hình; đừng gán cứng một tên đã thấy từ máy khác.

### 8.2. Các MBean thường hữu ích

| MBean/phạm vi | Thuộc tính điển hình | Cần chú ý |
|---|---|---|
| `Catalina:type=ThreadPool,name=...` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `connectionCount` | Có thể khác ý nghĩa khi dùng shared Executor hoặc virtual threads |
| `Catalina:type=GlobalRequestProcessor,name=...` | `requestCount`, `errorCount`, `processingTime`, `maxTime`, `bytesSent`, `bytesReceived` | Counters thường là tích lũy; không phải p95/p99 |
| `Catalina:type=Executor,name=...` | Pool size/active/queue metrics tùy implementation | Quan trọng khi Connector dùng shared Executor |
| `Catalina:type=Manager,context=...,host=...` | `activeSessions`, `sessionCounter`, `expiredSessions` | Không suy ra workload CPU từ số sessions |
| JVM `java.lang:type=Memory` | Heap/non-heap usage | Phân biệt used/committed/max |
| JVM `java.lang:type=GarbageCollector,name=...` | Collection counts/time hoặc metrics provider-specific | Cumulative, không tự nói p99 pause |
| DataSource/connection pool MBeans | Active/idle/waiting connections tùy pool | Khác tên nếu dùng DBCP, Tomcat JDBC hoặc HikariCP |

Không suy ra `GlobalRequestProcessor.errorCount` đồng nghĩa số HTTP 5xx trong một khoảng đo. Muốn 5xx rate chính xác, nên dựa trên HTTP status ở access log hoặc metrics có định nghĩa rõ.

### 8.3. Manager Status là nguồn xem nhanh

Tomcat Manager có trang:

~~~text
http://127.0.0.1:8080/manager/status
http://127.0.0.1:8080/manager/status?JSON=true
http://127.0.0.1:8080/manager/status/all?JSON=true
~~~

Chúng chỉ hoạt động nếu ứng dụng Manager được cài và được cấp role thích hợp, ví dụ `manager-status`. JSON thường dễ thu thập metrics hơn HTML; các field có thể khác nhau giữa chế độ status và status/all.

**Không public Manager/JMX proxy ra Internet và không đưa mật khẩu Manager vào lịch sử terminal hoặc log.** Trong production nên dùng giải pháp exporter/JMX được xác thực và giới hạn mạng. Không cài/bật giao diện quản trị chỉ để phục vụ benchmark nếu tổ chức đã có telemetry an toàn.

### 8.4. Truy vấn MBean bằng JMX

Ví dụ trong công cụ JConsole/VisualVM được phép:

~~~text
MBeans
  Catalina
    ThreadPool
      name="<connector-specific-name>"
        currentThreadCount
        currentThreadsBusy
        connectionCount
    GlobalRequestProcessor
      name="<connector-specific-name>"
        requestCount
        errorCount
        bytesSent
        processingTime
~~~

Tên `<connector-specific-name>` là placeholder, không phải tên cố định. Cần khám phá tên thật trong runtime.

Nếu số liệu `maxThreads` trên Connector được báo là `-1`, kiểm tra liệu `executor="..."` đã gắn với Connector hay chưa: tài liệu Tomcat 11 cho biết thuộc tính Connector không còn điều khiển pool khi dùng shared Executor.

### 8.5. Đổi counter tích lũy thành rate

Giả sử `requestCount` tăng từ 1.200.000 lên 1.230.000 trong 60 giây:

~~~text
completed_request_rate = (1,230,000 - 1,200,000) / 60
                       = 500 requests/s
~~~

Ví dụ này giả lập. Cần bảo đảm không restart process giữa hai lần lấy mẫu, vì counter có thể reset. Nên theo dõi process start time hoặc instance ID khi tính delta.

Với `processingTime`, phải xác nhận đơn vị từ MBean/runtime trước khi biến thành average. Phép chia processing time tích lũy cho requestCount có thể ước lượng mean trong điều kiện phù hợp nhưng **không cho p95/p99**.

### 8.6. Phân biệt thread busy và connection count

Một HTTP/1.1 keep-alive connection đang idle có thể còn mở nhưng không giữ worker thread để xử lý request. HTTP/2 có thể có nhiều streams trên một connection. Async Servlet có thể nhả request processing thread trong lúc đợi kết quả.

Do đó:

- `connectionCount` cao không tự chứng minh thread pool bị bão hòa.
- `currentThreadsBusy` cao kéo dài có thể gợi ý saturation, nhưng cần đối chiếu queue, CPU và active requests.
- Một Executor chia sẻ giữa Connectors khiến việc gán toàn bộ busy threads cho một Connector có thể sai.
- Virtual threads làm cách diễn giải “số thread” khác platform threads truyền thống.

## 9. JVM baseline: heap, GC, threads và diagnostics

### 9.1. Heap và non-heap

Ghi:

- Heap used, committed, max, mức sau GC và xu hướng theo tải.
- Metaspace/class loading, direct/native memory nếu liên quan NIO.
- Allocation rate nếu có công cụ đo.
- GC pause duration p95/p99/max và thời gian ứng dụng bị dừng nếu đo được.
- CPU usage của GC và application threads.

Heap thấp không tự chứng minh hiệu năng tốt; heap rất lớn cũng không tự làm hệ thống nhanh hơn. Cần đánh giá latency pauses, allocation churn, memory headroom và OOM risk.

### 9.2. GC logs và JFR

Trong lab/staging, JVM có thể bật unified GC logging (cú pháp dành cho HotSpot JDK hỗ trợ):

~~~text
-Xlog:gc*:file=/srv/tomcat/metrics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Phải tạo trước directory an toàn, có dung lượng và quyền ghi phù hợp. Bật logging khác nhau giữa bản A/B có thể tạo overhead khác nhau; nếu baseline sử dụng GC logs, nên **giữ cùng cấu hình** khi đo lại.

Java Flight Recorder (JFR) hỗ trợ phân tích CPU, allocations, lock contention, I/O và GC chi tiết hơn. Tuy nhiên không giả định mọi event/setting có overhead bằng 0; dùng chế độ và thời lượng có kiểm soát.

### 9.3. Lệnh chẩn đoán JDK trên máy được phép

Các lệnh sau là **ví dụ đọc chẩn đoán trong lab**; dùng process ID của Tomcat thật, với service account/quyền phù hợp:

~~~bash
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> Thread.print
~~~

`<PID>` là placeholder phải thay. `Thread.print` có thể tạo output lớn và overhead khi số thread cao; không lấy liên tục với tần suất lớn trên production. Tránh thu heap dump mặc định: dump có chi phí cao, tốn disk và có thể chứa mật khẩu, token, PII trong RAM.

### 9.4. Thread dump dùng khi nào?

Nếu p99 tăng đồng thời busy threads tăng, thread dump lấy ở thời điểm sự cố giúp thấy các stack:

- Chờ DB pool/lock.
- Chờ socket read hoặc external API.
- Chờ synchronized lock.
- Đang thực thi CPU-heavy logic.
- GC safepoint hoặc thread scheduling issues.

Một thread dump là **ảnh chụp một thời điểm**; không đủ kết luận tất cả requests chậm đều do stack nhìn thấy. Có thể lấy một số mẫu có kiểm soát và đối chiếu trace/JFR.

### 9.5. Đừng đổi GC, heap và Tomcat threads cùng lúc

Đổi `-Xmx`, collector GC, JDK version và `maxThreads` đồng thời làm hỏng khả năng quy nguyên nhân. Baseline phải ghi JVM flags gốc. Nếu đề xuất một thay đổi cấu hình, nên thử từng giả thuyết với cùng traffic và tiêu chí pass/fail.

## 10. OS, container và database cũng cần baseline

### 10.1. CPU không chỉ là % trung bình

Đo:

- CPU usage và load trên **đúng cgroup/container quota**.
- CPU throttling time và throttled periods.
- Context switches, run queue, thread scheduling delay.
- CPU per process/thread khi cần.
- CPU steal time trên máy ảo nếu có.

CPU 50% trung bình trên host có thể che việc container đã bị throttled bởi quota riêng. Một core nóng 100% cũng có thể gây bottleneck dù tổng CPU còn nhiều.

### 10.2. RAM, disk và network

- RSS/container memory working set, heap + native memory.
- Page faults, swap activity, OOM kills.
- Disk IOPS, latency và queue depth; log flush overhead.
- Network throughput, retransmissions, connection resets.
- File descriptors/sockets, ephemeral port exhaustion ở load generator.
- Connection accept/refusal và proxy upstream pool.

Cần biết liệu load test làm chậm **host chạy generator** hay Tomcat. Nếu cả hai trên một máy, CPU/network sẽ tranh chấp và rất khó đo năng lực Tomcat độc lập.

### 10.3. Ví dụ lệnh quan sát Linux

Dùng trong môi trường được cho phép, thay `<PID>` bằng PID thật:

~~~bash
# CPU và bộ nhớ tiến trình
ps -p <PID> -o pid,etime,%cpu,%mem,rss,cmd

# Tình trạng máy theo chu kỳ; dừng bằng Ctrl+C
vmstat 1

# Filesystem và network socket summary
df -h
ss -s

# Lưu ý các công cụ này có thể không cài sẵn
pidstat -p <PID> 1
iostat -xz 1
~~~

`vmstat`/`pidstat`/`iostat` là công cụ đo mẫu theo thời gian, không phải số đo chỉ một thời điểm. Giá trị interval đầu tiên của một số công cụ có thể là thống kê từ lúc boot; khi phân tích nên hiểu cách chúng tính.

Không chạy công cụ profiling nặng hoặc thu heap dump trên production khi chưa có đánh giá tác động.

### 10.4. JNDI DataSource / JDBC pool

Đối với ứng dụng dùng DataSource, ghi:

- Active/idle connections.
- Waiting count hoặc borrow wait time.
- Connection acquire timeout và error count.
- Database transaction duration.
- Query p95/p99 theo loại truy vấn.
- Connection limits của database.

Tên metric phụ thuộc pool: Tomcat JDBC Pool, DBCP2, HikariCP hoặc datasource khác. Không có một MBean tên cố định dùng chung cho tất cả.

### 10.5. Cách nhận biết bottleneck nằm ở DB

Nếu Tomcat CPU thấp, worker threads chủ yếu `WAITING` khi borrow connection, JDBC pool active gần max và DB query p99 tăng, **không nên vội tăng maxThreads**. Thêm threads có thể làm hàng chờ DB dài hơn và tăng timeout.

Nếu DB gần như rảnh nhưng CPU Tomcat bị quota throttling, nên điều tra container resource limits, code/serialization hoặc crypto/compression trước.

## 11. Thiết kế phép thử có thể lặp lại

### 11.1. Closed workload và open workload

**Closed model:** có N virtual users, mỗi user thực hiện request, đợi phản hồi, nghĩ một khoảng rồi gửi tiếp. Khi server chậm, user cũng giảm tốc gửi → offered load tự giảm.

**Open model:** generator tạo request theo tốc độ đến đã định (ví dụ 120 arrivals/s) gần như độc lập với thời gian phản hồi, nếu generator đủ khả năng.

~~~text
Closed:
VU1: request ---wait--- response --think--> next
VU2: request ---wait--- response --think--> next

Open:
t=0ms  -> request
t=8ms  -> request
t=16ms -> request
...      theo arrival schedule
~~~

Cả hai đều hữu ích, nhưng phải ghi mô hình và **không so sánh trực tiếp** kết quả của chúng như thể cùng tải. Open model thường giúp phát hiện queue growth rõ hơn dưới arrival rate cố định.

### 11.2. Coordinated omission

Với closed workload, khi server chậm, generator tự gửi ít request hơn. Các khoảng chờ do không phát sinh request có thể làm các thống kê latency trông đẹp hơn so với một arrival process độc lập đang tiếp tục tạo tải.

Hiện tượng này được gọi là **coordinated omission**. Cách ứng phó là chọn mô hình tải phù hợp mục tiêu, đo offered rate và backlog, dùng latency từ lịch phát request nếu công cụ hỗ trợ, và không che dấu dropped/unscheduled work.

Không cho rằng open load test tự loại bỏ mọi sai lệch: generator thiếu VUs/CPU vẫn có thể không đạt arrival schedule, và kết quả của các request bị bỏ phải được báo cáo riêng.

### 11.3. Các giai đoạn thử nghiệm

~~~text
Prepare -> Warm-up -> Ramp-up -> Steady-state -> Cooldown -> Repeat
             |           |             |
        JIT/cache   tránh shock  lấy số đo chính
~~~

Ví dụ minh họa:

| Giai đoạn | Thời lượng | Tác dụng |
|---|---:|---|
| Prepare | Theo nhu cầu | Kiểm tra environment, data reset, metrics |
| Warm-up | 5 phút | Cho JIT/cache/pools ổn định |
| Ramp-up | 3 phút | Đưa tải tới mức mục tiêu từ từ |
| Steady-state | 10 phút | Ghi latency/rate/errors/saturation |
| Cooldown | 2 phút | Quan sát kết nối và queue drain |
| Repeat | 3 lần trở lên khi khả thi | Ước lượng biến thiên giữa các lần |

Các khoảng này **không phải mặc định kỹ thuật cho mọi hệ thống**. Workload dài, JVM warm-up hoặc test soak có thể cần thời gian khác. Điều quan trọng là dùng cùng kế hoạch cho before và after.

### 11.4. Đặt guardrails để test không gây sự cố

Không nên chạy stress test tự ý vào production. Với staging:

- Giới hạn RPS/concurrency ban đầu.
- Đảm bảo account và test data không phá dữ liệu thật.
- Có max duration, max arrivals, global timeout.
- Theo dõi CPU, memory, DB pool, queue và 5xx liên tục.
- Có điều kiện dừng sớm nếu vi phạm ngưỡng.
- Không dùng payload chứa token/PII thật.
- Duy trì khả năng rollback và cô lập backend phụ thuộc.

Ở production, nếu cần baseline thật, ưu tiên **passive telemetry** hoặc một phép thử nhỏ đã được phê duyệt và có SLO guardrails; không chạy capacity-to-failure ngay trên hệ thống phục vụ người dùng.

## 12. Ví dụ k6: arrival rate cố định trong lab

### 12.1. Ý tưởng

Một phép thử open-model ví dụ phát 60 requests/giây tới endpoint GET an toàn. Kết quả giúp thu latency ở client, success/failure và số iterations bị bỏ khi generator không đủ khả năng.

File `baseline.js` dưới đây là **mã minh họa trong bài học**, không phải file được worker tạo ngoài Markdown:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    baseline: {
      executor: 'constant-arrival-rate',
      rate: 60,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 50,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250', 'p(99)<500'],
  },
};

const base = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export default function () {
  const response = http.get(base + '/shop/api/products', {
    headers: { Accept: 'application/json' },
    timeout: '5s',
    tags: { route: '/api/products' },
  });

  check(response, {
    'HTTP 200': (r) => r.status === 200,
  });
}
~~~

Ở đây `60`, `10m`, `250 ms` và `500 ms` chỉ là dữ liệu giả định để học. Thay đường dẫn bằng endpoint an toàn thực sự tồn tại trong lab.

### 12.2. Cách chạy giả định

~~~bash
BASE_URL=http://127.0.0.1:8080 k6 run baseline.js
~~~

Câu lệnh giả định k6 đã được cài và quyền test được cấp. Không chạy trong cùng host Tomcat khi mục tiêu là đo năng lực backend không bị tranh chấp tài nguyên.

### 12.3. Giải thích kết quả quan trọng

- `http_req_duration` là thời gian gửi/chờ/nhận HTTP response theo định nghĩa k6, **không** bao gồm đầy đủ DNS/connect/TLS theo metric đó.
- `http_req_failed` phụ thuộc expected response/status policy của k6. Một request được ứng dụng mong đợi trả 404 có thể cần quy tắc riêng, không trộn vào success throughput.
- `dropped_iterations` báo generator không kịp khởi chạy iterations theo schedule vì thiếu VUs hoặc lý do khác; không được xem đó là các request đã hoàn tất.
- `checks` là tỷ lệ điều kiện ứng dụng mong đợi được thỏa; khác `http_req_failed` khi check tự định nghĩa khác status policy.
- `vus` là số virtual users, **không** phải requests/s.
- `rate` ở scenario là **arrivals/s dự kiến**, không bảo đảm máy phát tải thực sự đạt được.

Để ghi baseline, thu cả CLI summary, raw metrics/histograms và metrics từ Tomcat/JVM/OS cùng timestamp.

### 12.4. Ví dụ trên chưa mô phỏng đầy đủ nghiệp vụ

Nó chỉ GET một route. Với ứng dụng thật cần script có login, cookie, route mix, write validation, biến số tài khoản, dữ liệu đại diện, think time nếu phù hợp và cleanup. Không tạo dữ liệu đơn hàng hàng loạt trên production mà không có quy trình kiểm soát.

### 12.5. Cảnh báo cardinality ở tags

Tag `route: '/api/products'` là nhãn route **cố định**. Không gán URL path chứa `orderId`/session ID ngẫu nhiên làm metric tag riêng cho mỗi request: số series sẽ tăng rất nhanh.

## 13. Warm-up, cache và cold-start

### 13.1. Vì sao warm-up quan trọng?

Ở JVM, lần đầu xử lý có thể gồm:

- Class loading và dynamic linking.
- JIT compilation.
- Khởi tạo Servlet/JSP.
- Mở database connection pool.
- Điền application cache/CDN cache.
- TLS session setup.
- Lazy initialization của framework.

Vì vậy lấy 30 giây đầu sau restart rồi coi là baseline steady-state có thể đo chủ yếu **startup transient** thay vì hiệu năng khi hệ thống vận hành ổn định.

### 13.2. Cold-start cũng là một mục tiêu riêng

Nếu ứng dụng scale-to-zero, deploy thường xuyên hoặc có khởi động mới sau sự cố, **cold-start latency** rất quan trọng. Hãy đo nó thành scenario riêng, không trộn vào steady-state baseline mà không gắn nhãn.

Ví dụ:

~~~text
scenario=cold_start: start process -> first ready -> first N requests
scenario=warm_steady: pre-warmed -> stable 120 RPS for 10 min
~~~

Hai chỉ số trả lời hai câu hỏi khác nhau.

### 13.3. Quy tắc về cache

Phải quyết định một trong các mô hình:

- Cold cache: mọi thành phần bắt đầu với cache rỗng.
- Warm cache: traffic làm nóng trước rồi đo.
- Production-like cache: mô phỏng hot/cold keys và hit ratio thực tế.

Nếu bản A chạy trước làm ấm DB cache và bản B chạy sau, B có thể thắng mà không do cấu hình Tomcat. Có thể đảo thứ tự thử (ABBA) hoặc reset state có kiểm soát để hạn chế time/order bias.

### 13.4. Thời gian đồng bộ và khoảng đo

Server/generator/proxy cần NTP/time source đủ ổn định để correlate các mốc. Nhưng các phép đo **duration** nên lấy từ metric phù hợp, không dùng phép trừ wall-clock khác node như một thước đo chính.

Ghi chính xác UTC timestamps, test-run ID, process uptime và các sự kiện như deployment/GC/DB failover trong steady window.

## 14. Lặp lại, độ nhiễu và điều kiện so sánh

### 14.1. Một lần đo không đủ chứng minh cải thiện

Nếu p95 trước = 220 ms và sau = 205 ms, khác biệt khoảng 7% có thể là cải thiện thật hoặc biến động tự nhiên. Cần xem:

- Nhiều lần chạy độc lập.
- Số mẫu trong mỗi lần.
- Phân phối latency và p99.
- Error counts, offered vs completed throughput.
- CPU/DB/GC trạng thái tương đương.
- Các thay đổi hạ tầng hoặc ứng dụng giữa hai đợt.

Không được báo “tăng hiệu năng 7%” nếu phương pháp đo không hỗ trợ kết luận đó.

### 14.2. So sánh AB và đảo thứ tự

Một cách đơn giản:

~~~text
Run 1: Config A (baseline)
Run 2: Config B (candidate)
Run 3: Config B
Run 4: Config A
~~~

Nếu có nhiều node có thể dùng canary A/B đồng thời với điều kiện hạ tầng, dữ liệu và traffic phân phối tương đương. Nhưng A/B đồng thời có thể chia sẻ DB và gây can nhiễu lẫn nhau; cần kiểm tra isolation và cân bằng lưu lượng.

### 14.3. Median run và dải biến thiên

Báo cáo ít nhất:

- p50/p95/p99 và errors của **mỗi lần chạy**.
- Tập hợp samples hoặc histogram (nếu hệ thống hỗ trợ).
- Trung vị giữa các lần và khoảng min–max/percentile của số đo theo runs.
- Các runs bị loại và lý do rõ ràng.

Nếu muốn dùng confidence intervals hoặc bootstrap, phải tôn trọng autocorrelation của request timeseries và định nghĩa đơn vị độc lập. Không trình bày CI chính xác giả khi samples không độc lập.

### 14.4. Ngưỡng quyết định phải xác định trước

Ví dụ giữ cấu hình B nếu:

- Completed throughput đạt hoặc cao hơn baseline dưới cùng offered load.
- p95 cải thiện ít nhất 10% và không có regression p99 > 5%.
- HTTP 5xx/timeout không tăng vượt policy.
- CPU/GC/DB pool saturation không xấu đi đáng kể.
- Kết quả lặp lại qua các runs.
- Không có vi phạm bảo mật/chức năng.

Ngưỡng trên chỉ là **ví dụ**. Điều quan trọng là chốt tiêu chí **trước khi nhìn kết quả**, tránh chọn chỉ số thuận lợi để hợp thức hóa quyết định.

## 15. Dùng baseline để tìm nút thắt chứ không đoán

### 15.1. Đọc các tín hiệu theo nhóm

| Tín hiệu trong steady-state | Giả thuyết | Kiểm tra thêm |
|---|---|---|
| p99 tăng, busy request threads tiệm cận giới hạn | Thread pool hoặc code đang blocking | Shared Executor, thread dumps, request queue, downstream |
| CPU gần quota, throttling tăng, RPS không tăng | CPU saturation | CPU profiles, serialization, TLS/compression, cgroup |
| JDBC pool active gần max, borrow waits tăng | DB pool bị tranh chấp | Query latency, DB CPU, connection usage |
| GC pause lớn, heap used tăng, RPS giảm | Memory/allocations pressure | GC logs, heap occupancy, JFR, object allocations |
| Connections tăng mạnh, worker threads không bận | Keep-alive idle/slow clients hoặc nhiều connections | Connection count, accept queue, timeouts, proxy |
| Client p99 tăng nhưng Tomcat p99 ổn | Edge/network/LB/generator | Proxy metrics, TLS, retries, client timings |
| 502/504 chỉ xuất hiện ở proxy | Backend routing/timeout/availability | LB health, upstream connections, Tomcat accept metrics |
| 5xx tăng khi load tăng, app/DB vẫn nhàn | Queue/limit/timing ở một tầng khác | Status detail, connector logs, auth/filters, load generator |
| p95 tốt nhưng p99 tăng mạnh | Tail latency do locks, cache miss, GC hoặc downstream | Trace p99 samples, lock/GC correlation |

**Đây là các dấu hiệu định hướng, không phải phép chẩn đoán tự động.** Một hệ thống có thể gặp nhiều bottlenecks cùng lúc.

### 15.2. Little's Law để kiểm tra tương quan

Trong một hệ ổn định theo các giả định thích hợp:

\[
L = \lambda W
\]

Với:

- `L`: số request trung bình đang ở trong hệ thống (in-flight).
- `λ`: thông lượng hoàn tất trung bình (requests/giây) khi steady state ổn định.
- `W`: thời gian request ở trong hệ thống tương ứng (giây).

Ví dụ giả lập: throughput 120 req/s, mean response time 0,1 giây:

\[
L \approx 120 \times 0.1 = 12
\]

Nghĩa là trung bình có khoảng 12 requests trong hệ thống **theo cùng định nghĩa điểm bắt đầu/kết thúc được đo**. Đừng lấy p99 thay mean trong công thức như thể chúng tương đương.

Nếu offered arrival rate liên tục vượt completed throughput và queue tăng mãi, hệ thống **chưa ở trạng thái ổn định**; không nên dùng Little's Law theo cách đơn giản để kết luận capacity.

### 15.3. Throughput plateau và điểm gãy latency

Khi tăng arrivals:

~~~text
Offered load:    40   80  120  160  200 req/s
Completed RPS:   40   80  119  151  153
p95 latency:     70   90  130  400  1600 ms
5xx+timeout:    ~0   ~0   ~0   rising  high
~~~

Số liệu **giả lập**, không phải kết quả benchmark Tomcat.

Ví dụ cho thấy throughput gần như không tăng từ 160 lên 200 arrivals/s, trong khi latency và lỗi tăng mạnh. Đây là dấu hiệu có thể đã vượt vùng hoạt động an toàn, nhưng cần xác định resource bottleneck bằng CPU/threads/DB/queue/tracing.

### 15.4. Đừng nâng limit mà chưa biết queue đang ở đâu

Một HTTP request có thể chờ:

1. Ở load balancer/proxy.
2. Ở OS socket backlog.
3. Trong khả năng accept/process của Connector.
4. Ở Executor/worker availability.
5. Trong JDBC connection pool.
6. Trong database lock/query.
7. Ở external API hoặc downstream queue.

Tăng `acceptCount` có thể chỉ khiến request chờ lâu hơn ở OS, không giúp xử lý nhanh hơn. Tăng `maxThreads` có thể chuyển bottleneck sang DB. Baseline phải cố gắng xác định **vị trí queue và tốc độ phục vụ**.

### 15.5. Các phép thử xác minh giả thuyết

- Nếu nghi CPU: test cùng RPS với CPU quota khác **trong lab** và đo CPU throttling/profiles.
- Nếu nghi thread pool: đo busy threads, queue, thread state, có shared Executor hay virtual threads không.
- Nếu nghi JDBC: đo borrow wait p95, active connections, slow query và lock contention.
- Nếu nghi GC: đối chiếu p99 spikes với GC pause timestamps; không vội đổi collector.
- Nếu nghi proxy: so request timings tại edge và Tomcat, xác minh retries/connection reuse.
- Nếu nghi compression/TLS: giữ payload, thuật toán và CPU measurement cố định giữa A/B.

## 16. Báo cáo baseline mẫu

### 16.1. Record môi trường

~~~yaml
run_id: baseline-tomcat-lab-01
scenario: orders-mix-120rps
environment: staging-isolated
tomcat_version: "11.0.x"   # Ghi bản thực tế khi chạy
jdk_version: "21.x"        # Chỉ ví dụ
application_build: "build-abc123"
connector: "HTTP/1.1 NIO :8080"
executor: "private-platform-threads"
warmup: "5m"
steady_state: "10m"
repetitions: 3
protocol: "HTTP/1.1 keep-alive"
database_dataset: "staging-snapshot-v3"
proxy_path: "test-lb -> tomcat"
timezone: "UTC"
notes: "Synthetic data; no production credentials"
~~~

Đây là **mẫu metadata giả lập**, không phải mô tả một hệ thống đã được đo. Người thực hiện phải ghi đầy đủ CPU/memory limits, `maxThreads`, `maxConnections`, `acceptCount`, thread/DB pool và JVM flags thật vào artifact baseline chính thức.

### 16.2. Bảng kết quả giả lập

| Chỉ số | Baseline A | Đơn vị / nguồn |
|---|---:|---|
| Offered rate | 120 | arrivals/s từ generator |
| Completed throughput | 119,5 | responses/s |
| Client p50 | 75 | ms, generator |
| Client p95 | 190 | ms, generator |
| Client p99 | 410 | ms, generator |
| Tomcat p95 | 150 | ms, AccessLogValve |
| HTTP 5xx | 0,2 | % hoàn tất |
| Client timeouts | 0,1 | % arrivals |
| CPU usage | 68 | % quota |
| CPU throttling | 0,5 | % periods, ví dụ |
| JVM heap after GC | 44 | % of max |
| GC pause p99 | 12 | ms |
| Busy worker threads p95 | 105 | threads |
| JDBC active p95 | 28 | connections |
| JDBC borrow wait p95 | 8 | ms |
| Generator dropped iterations | 0 | số lần |
| In-flight at test end | 0 | requests |

**Tất cả số liệu trong bảng đều là ví dụ giả lập để minh họa báo cáo.** Chúng không đại diện mặc định của Tomcat 11 hay chỉ tiêu SLO khuyến nghị.

### 16.3. Mỗi chỉ số phải có provenance

Không chỉ ghi số, mà còn cần:

- Metric name chính xác.
- Source/exporter và phiên bản.
- Đơn vị.
- Aggregation method (gauge/max/histogram/cumulative delta).
- Cửa sổ thời gian và time zone.
- Route/status filter.
- Sampling rate và missing samples.
- Node/instance, collector pipeline.
- Query/dashboard ID hoặc đường dẫn nội bộ tới dữ liệu đã lưu.

Nếu p99 đến từ `k6 http_req_duration` còn p95 từ Tomcat `%D`, đó không phải cùng phân phối và không nên đặt vào một bảng duy nhất mà không ghi rõ nguồn.

### 16.4. Giữ artifacts tái lập

Bộ hồ sơ baseline nên lưu có kiểm soát:

~~~text
baseline-run-01/
  environment-and-config-fingerprint
  workload-profile-and-load-script
  generator-summary-and-distributions
  tomcat-access-log-extract
  jmx-and-jvm-time-series
  host-and-database-metrics
  result-table-and-decision-notes
~~~

Đây là **cấu trúc minh họa**, không phải yêu cầu worker tạo thư mục/file ngoài hai file được giao. Trên dự án thực, artifact nên được gắn version/run ID, bảo vệ dữ liệu nhạy cảm và có retention.

## 17. Đánh giá một thay đổi cấu hình theo kiểu A/B

### 17.1. Quy tắc: một biến can thiệp chính

Ví dụ giả thuyết `maxThreads` quá thấp. Quy trình:

1. Chụp snapshot baseline A cùng config/build/metrics.
2. Xác định rõ Connector dùng **private executor hay shared Executor**.
3. Giữ nguyên workload và các tài nguyên khác.
4. Thay đúng một tham số điều khiển thread pool có hiệu lực.
5. Restart/reload theo cách được tài liệu hỗ trợ.
6. Warm-up lại cùng quy trình.
7. Chạy B với cùng offered load và các runs lặp.
8. So sánh p95/p99, success/5xx, throughput, CPU/DB/GC/queue.
9. Chỉ giữ B khi đáp ứng tiêu chí đã chốt; nếu không rollback.

Tăng thread capacity mà không xem JDBC connection pool và CPU có thể là thay đổi sai.

### 17.2. Ví dụ so sánh giả lập

| Metric | A – trước | B – sau | Diễn giải |
|---|---:|---:|---|
| Completed RPS | 120 | 120 | Cùng offered 120 RPS, thông lượng tương đương |
| Client p95 | 230 ms | 185 ms | Có vẻ tốt hơn |
| Client p99 | 480 ms | 620 ms | **Regression tail latency** |
| HTTP 5xx | 0,1% | 0,8% | **Regression lỗi** |
| Busy threads p95 | 185 | 260 | Concurrency tăng |
| JDBC borrow wait p95 | 5 ms | 120 ms | DB pool trở thành bottleneck |
| CPU | 65% | 72% | Tài nguyên tăng |

Dù p95 tốt hơn, B **không nên được chấp nhận** nếu các điều kiện p99/error vượt ngưỡng cho phép. Cần điều tra DB pool/transaction contention trước khi thử hướng khác.

### 17.3. Cùng offered load hay cùng completed throughput?

Hai câu hỏi khác nhau:

- **So sánh ở cùng offered load**: nếu số arrivals như nhau, candidate có cải thiện latency/error không?
- **So sánh ở cùng latency SLO**: candidate có thể phục vụ thêm bao nhiêu completed RPS trước khi vi phạm SLO?

Cần báo rõ mình đang làm bài kiểm tra nào. Không lấy kết quả của hai mức tải khác nhau làm một phép so sánh trực tiếp.

### 17.4. Khi nào phải rollback?

Rollback nếu candidate:

- Tăng 5xx/timeouts hoặc làm mất request.
- Làm p99 hoặc SLO quan trọng xấu đi.
- Tăng GC/CPU/DB contention không chấp nhận.
- Gây memory growth, FD leak hoặc queue chưa drain.
- Thay đổi semantics (sessions, sticky routing, auth, TLS) không mong muốn.
- Không đạt sự ổn định qua nhiều runs.

Phải có file/config snapshot và quy trình khôi phục đã kiểm chứng, không chỉ ghi nhớ con số cũ.

## 18. Những nút cấu hình nên đo, không nên chỉnh theo cảm tính

### 18.1. maxThreads và Executor

- `maxThreads` kiểm soát maximum request processing threads của private internal pool theo Connector truyền thống.
- Với `Executor` chung, thuộc tính `maxThreads` trên Connector bị bỏ qua.
- `StandardThreadExecutor` có các giới hạn về maxThreads/minSpareThreads/queue; cần đo queue/active threads.
- `StandardVirtualThreadExecutor` sử dụng mô hình virtual threads, có bottleneck khác; không so `thread count` theo cùng nghĩa platform threads.

**Baseline quyết định có cần thử điều chỉnh hay không**, thay vì “Tomcat chậm thì cứ tăng maxThreads”.

### 18.2. maxConnections và acceptCount

- `maxConnections` là giới hạn connections Connector có thể nhận/xử lý tại một thời điểm theo connector implementation.
- `acceptCount` liên quan OS accept queue khi limit connections đã đạt; OS có thể không áp dụng đúng giá trị yêu cầu.

Phải đo open connections, refused connections, proxy errors, accept backlog và latency khi tăng tải. Tăng queue chỉ có thể làm nhiều request chờ lâu hơn nếu service rate không tăng.

### 18.3. keepAliveTimeout và connectionTimeout

`keepAliveTimeout` là thời gian chờ request tiếp theo trên một persistent connection; mặc định của HTTP Connector thường lấy từ `connectionTimeout` nếu không khai báo riêng.

Nó **không phải request execution timeout**. Giá trị quá dài có thể giữ nhiều idle connections; quá ngắn có thể tăng reconnect/TLS overhead. Phải đo connection counts, handshake rates, latency và proxy idle timeout trước khi sửa.

### 18.4. Compression, TLS và sendfile

Compression có thể giảm network bytes nhưng tăng CPU; tác động phụ thuộc payload và client `Accept-Encoding`. TLS termination tại proxy và trực tiếp ở Tomcat có chi phí khác nhau.

`sendfile` có thể chuyển một phần file transfer sang cơ chế I/O khác; thời gian/byte trong access log có thể không phản ánh toàn bộ bytes đã tới client theo cách bạn kỳ vọng. Nên đo đúng loại static/download traffic, không suy từ JSON API ngắn.

### 18.5. HTTP/2, Servlet async và WebSocket

HTTP/2 có streams multiplex trên cùng connection; request/connection/thread không có ánh xạ một-một. Servlet async có thể nhả thread khi đợi I/O; WebSocket connection sống lâu nhưng không tạo HTTP request mới cho mỗi message.

Baseline phải theo đúng protocol và workload. Không lấy số open connections hoặc worker threads làm capacity metric duy nhất cho các mô hình này.

### 18.6. DataSource và session

Session replication, serialization, persistent session stores và JNDI DataSource đều có thể ảnh hưởng performance. Nếu ứng dụng có sticky session, chuyển routing strategy có thể làm cache hit/session load thay đổi; khi đo Connector không được vô tình thay cả topology session.

## 19. Những biến nhiễu phổ biến

| Biến nhiễu | Vì sao sai lệch kết quả? | Cách giảm thiểu |
|---|---|---|
| JIT/class loading | First requests chậm hơn steady state | Warm-up giống nhau; đo cold-start riêng |
| App/DB cache | Bản B có cache nóng hơn bản A | Reset/đảo thứ tự/ghi hit ratio |
| Data volume | Bản B query tập dữ liệu nhỏ hơn | Snapshot/test data cố định |
| Shared database tải thay đổi | Downstream latency không ổn định | Isolate hoặc ghi DB telemetry |
| GC/heap | Pause và allocation khác nhau | Giữ JVM flags; đo GC/heap |
| Container CPU quota | Throttling thay đổi theo deployments | Ghi resources/cgroup metrics |
| Generator bão hòa | Không phát đủ arrivals | Theo dõi dropped iterations và CPU generator |
| HTTP/TLS mode | Handshake và connection reuse khác nhau | Giữ protocol/proxy path |
| Log/trace sampling | Thay đổi overhead và quan sát | Cố định instrumentation |
| Time of day | Production traffic/backups khác nhau | So cùng cửa sổ hoặc có control group |
| Autoscaling | Thay số nodes giữa A/B | Giữ replica count hoặc ghi rõ scale events |
| Build không đồng nhất | Code đã thay nên không riêng config effect | Pin artifact hash |
| Network noise | CDN/proxy/route khác nhau | Test location cố định; đo edge |
| Retry policy | Retry che error nhưng tăng load | Ghi attempts, successes, client failures |
| DB locks | Concurrent writes tranh tài nguyên | Dùng dataset/order mix chuẩn |
| Connection pool warm-up | Mở nhiều kết nối mới ở đầu run | Warm-up và đo borrow waits |

### 19.1. Không được "chọn" cửa sổ tốt nhất sau khi xem kết quả

Nếu benchmark 10 phút nhưng báo chỉ 1 phút nhanh nhất, bạn có thể vô tình che timeout, GC spikes hoặc saturation. Cần định nghĩa cửa sổ steady-state trước, ghi mọi exclusion và lý do.

### 19.2. Không tắt bảo mật để benchmark nhanh hơn

Tắt authentication/TLS/authorization, bỏ audit log hay rút ngắn validation có thể làm latency giảm nhưng kết quả không đại diện hệ thống thật. Nếu cần test riêng overhead của một lớp, phải dán nhãn scenario đó và không dùng nó thay baseline end-to-end.

## 20. Runbook đo baseline từ đầu đến cuối

### Bước 1: Phê duyệt phạm vi

Xác định môi trường staging/lab, giới hạn tải, người phụ trách, thời gian đo, phương án dừng, backend được phép chạm và loại dữ liệu test. Production baseline ưu tiên quan sát thụ động hơn là chủ động đẩy tải lớn.

### Bước 2: Ghi phiên bản và config fingerprint

Ghi version Tomcat/JDK/OS, image digest, WAR hash, Connector/Executor, heap/GC flags, DB pool, CPU/memory limits, proxy route và TLS mode.

### Bước 3: Thiết lập quan sát trước test

Chuẩn bị access log có duration/status/route được chuẩn hóa, JMX/Manager status an toàn, JVM/GC, CPU/cgroup, DB pool và load generator metrics. Kiểm tra clocks/time zone và đơn vị mọi field.

### Bước 4: Xác minh script bằng khối lượng nhỏ

Dùng một ít test requests để kiểm tra HTTP status, payload validation, login/session, dữ liệu nhận, cleanup. Thử một request bằng curl chỉ để xác minh đường dẫn và metric, không kết luận performance từ đó.

### Bước 5: Warm-up

Chạy workload thấp/đại diện đến khi JIT, pool và cache đạt trạng thái đủ ổn định theo tiêu chí đã định. Ghi rõ thời gian warm-up và không trộn vào steady-state metrics nếu mục tiêu là warm performance.

### Bước 6: Ramp và steady-state

Đưa arrival rate lên mục tiêu theo lịch cố định, quan sát errors và queue. Dùng khoảng steady đủ dài để có mẫu p99 và thấy GC cycles. Thu load generator metrics cùng Tomcat/OS/DB telemetry.

### Bước 7: Cooldown, drain và kiểm tra tính toàn vẹn

Dừng tạo arrivals, theo dõi in-flight requests/queues drain, không còn jobs chưa hoàn tất, test data được cleanup và không xuất hiện leak bất thường. Ghi exceptions và downtime.

### Bước 8: Lặp lại

Chạy các lần lặp cùng script và cấu hình, ghi nguyên các run IDs. Nếu bị load nền đột biến hoặc backend failover, đánh dấu run bị nhiễu thay vì âm thầm loại bỏ.

### Bước 9: Lập bảng kết quả

Báo cáo offered/completed RPS, p50/p95/p99, HTTP errors, timeouts/drops, CPU/GC, threads/connections, DB pool và route-level differences. Ghi nguồn và đơn vị mỗi metric.

### Bước 10: Chốt giả thuyết và quyết định thay đổi

Dựa trên bằng chứng (ví dụ busy threads, DB waits, CPU throttling) chọn **một cấu hình cần thử** hoặc quyết định chưa cần thay. Viết điều kiện pass/fail và rollback trước khi sửa.

## 21. Troubleshooting khi baseline có dấu hiệu sai

| Triệu chứng | Khả năng | Hành động xác minh |
|---|---|---|
| RPS quá thấp dù target cao | Generator thiếu VUs/CPU/ports | `dropped_iterations`, generator metrics |
| p95 tăng nhưng RPS giảm trong closed test | Coordinated omission / offered load giảm | So offered vs completed, thử open workload phù hợp |
| Tomcat p95 thấp nhưng client p95 cao | Proxy, TLS, network hoặc generator | Edge timings và `curl` decomposition |
| p99 thay đổi lớn giữa runs | GC/cache/load nền/DB variance | Correlate timeseries và repeat |
| JVM memory tăng liên tục | Cache, session, leak, large payload | GC heap after collection, allocations |
| Busy threads gần max nhưng CPU thấp | Blocking I/O, lock, DB pool | Thread dumps, DB wait metrics |
| connectionCount cao, busy threads thấp | Keep-alive idle hoặc long-lived connections | Keep-alive/HTTP2/proxy timeouts |
| `maxThreads=-1` qua JMX | Connector dùng shared Executor | Kiểm tra `executor` và MBean Executor |
| 5xx chỉ ở edge | Proxy không kết nối/timeout upstream | Proxy 502/504, backend health |
| `errorCount` khác 5xx access log | Metric semantics/window khác | Dùng status histogram và counter delta |
| 0 errors nhưng ít completed requests | Dropped iterations/requests pending không tính | Generator stats và drain |
| p99 báo 0 hoặc không có | Sampling/aggregation/thiếu mẫu | Kiểm tra histogram, sample count |
| %CPU > 100 trên process | Metric tính theo nhiều cores | Đổi về cgroup quota/core semantics |
| GC time tăng mạnh trong run | Allocation pressure hoặc heap tuning | GC logs/JFR, app changes |
| DB p99 tăng khi threads tăng | Connection pool/DB bottleneck | Active/wait and locks |
| Kết quả staging tốt, production không | Data/topology/traffic khác | So environment fingerprint |
| Log access quá lớn | Ghi raw headers/URL hoặc instrumentation nặng | Safe pattern, sampling/retention |
| Test chạy lâu làm hệ thống chậm dần | Leak, GC, pool depletion, log/disk | Soak test và resource time series |

## 22. Bài thực hành có kết quả kiểm chứng

### 22.1. Bối cảnh giả lập

Một Tomcat 11 trên staging phục vụ ứng dụng `/shop`, có endpoint GET đọc sản phẩm và POST tạo đơn hàng trên database kiểm thử. Giả sử một kỹ sư muốn tăng `maxThreads` vì p95 order API đang cao.

**Yêu cầu:** chưa thay `server.xml` cho tới khi thu đủ baseline và xác định giả thuyết.

### 22.2. Nhiệm vụ A: lập inventory

Ghi:

1. Tomcat/JDK version và startup args.
2. Connector, private/shared Executor, maxThreads/maxConnections/acceptCount.
3. JVM heap/GC flags, container CPU/memory limits.
4. DB pool size và datasource.
5. Proxy route/TLS/keep-alive mode.
6. Application build và test dataset.
7. Cấu hình access log và metrics.

**Tiêu chí đạt:** biết chính xác thông số nào đang có hiệu lực, không chỉ sao chép giá trị từ snippet tham khảo.

### 22.3. Nhiệm vụ B: thu baseline

Tạo workload gồm GET/POST đúng tỷ lệ đã định trong lab, dùng account và dữ liệu test. Warm-up, ramp rồi đo steady-state ít nhất vài phút phù hợp với tần suất GC và số mẫu.

Thu bảng:

~~~text
run_id | offered_rps | completed_rps | p50_ms | p95_ms | p99_ms
       | http_5xx | timeouts | dropped | cpu | gc_pause_p99_ms
       | busy_threads_p95 | jdbc_borrow_wait_p95 | db_cpu
~~~

Kèm mỗi run là bản cấu hình và timezone để đối chiếu.

### 22.4. Nhiệm vụ C: viết giả thuyết

Ví dụ từ kết quả:

~~~text
p99 client latency tăng mạnh khi offered load > 140 RPS
currentThreadsBusy chưa chạm maximum
CPU Tomcat khoảng 50% quota
JDBC active gần max, borrow wait p95 tăng
~~~

**Gợi ý giải thích:** nhiều khả năng nút thắt ở JDBC/DB, không phải thiếu threads ở Connector. Viết bước kiểm chứng tiếp theo thay vì tăng `maxThreads` ngay.

### 22.5. Nhiệm vụ D: thử một thay đổi nhỏ trong lab

Chỉ khi có bằng chứng thread pool mới là bottleneck, thử điều chỉnh tham số thread pool **thực sự có hiệu lực**, cùng môi trường và arrival schedule. Nếu kết quả không đạt pass/fail, rollback và ghi lý do.

### 22.6. Nhiệm vụ E: báo cáo

Tạo một báo cáo trước–sau (không thay artifact của bài học này) gồm:

- Mục tiêu và SLO.
- Workload profile.
- Environment fingerprint.
- Số liệu A và B, mỗi bên nhiều runs.
- Sai lệch/confounders.
- Bằng chứng chỗ saturation.
- Quyết định giữ/rollback.
- Đầu việc tiếp theo, owner và điều kiện tái đo.

Không được kết luận “nhanh hơn” chỉ từ một điểm số tổng hoặc một ảnh dashboard.

## 23. Checklist trước khi tuning production

### Phạm vi và tính đại diện

1. Đã xác định mục tiêu SLO và business routes quan trọng.
2. Có mô tả arrival rate, concurrency, route mix, think time và payload.
3. Có test data đủ đại diện, bảo vệ dữ liệu người dùng.
4. Có phân biệt cold-start và warm steady-state.
5. Có quy trình rollback và test không gây hại production.

### Hệ thống và phép đo

6. Đã ghi Tomcat/JDK/build/OS/container version.
7. Đã chụp Connector/Executor và các tham số thread/connection thực tế.
8. Đã ghi heap, GC, CPU/memory quota, DB pool và proxy config.
9. Access log có `%{ms}T` hoặc đơn vị duration rõ ràng.
10. Có p50/p95/p99 **cùng phạm vi** và đầy đủ sample counts.
11. Có HTTP status histogram, timeouts và client-side failures.
12. Có offered load, completed throughput và dropped iterations.
13. Có JMX/Manager/GC/OS metrics cùng time window.
14. Có DB/downstream metrics và biết nguồn wait queue.
15. Có request/trace ID và route template được kiểm soát nếu cần.
16. Đồng hồ, timestamp, metric unit và schema đã được kiểm tra.

### Tính lặp lại và so sánh

17. Warm-up/ramp/steady/cooldown được định nghĩa trước.
18. Có nhiều lần chạy hoặc đánh giá biến thiên đáng tin.
19. Generator không bão hòa, không có load nền gây nhiễu không ghi nhận.
20. A/B giữ nguyên workload/build/data/TLS/HTTP mode, trừ biến can thiệp.
21. Không đánh giá chỉ average latency; có tail latency và errors.
22. Không “loại” failed requests hoặc chạy chậm khỏi kết quả mà không giải thích.
23. Có điều kiện pass/fail, guardrails và rollback được xác định trước.
24. Không đổi nhiều thông số cùng lúc khi muốn chứng minh quan hệ nhân quả.
25. Nếu kết quả không rõ ràng, tiếp tục đo và điều tra thay vì ép ra kết luận.

## 24. Tổng kết

**Đo đường cơ sở trước khi thay cấu hình** là nguyên tắc cốt lõi của performance engineering trên Apache Tomcat. Baseline đúng phải chứa workload, môi trường, metric definitions, độ trễ p50/p95/p99, throughput offered/completed, HTTP errors, saturation của Connector/Executor, JVM/GC và database cùng nguồn dữ liệu có thể kiểm chứng.

Trong Tomcat 11, đặc biệt phải phân biệt `maxThreads` trên Connector với shared `Executor`, `maxConnections` với số request đang chạy, và HTTP keep-alive connection với worker thread. `AccessLogValve` cho biết HTTP status và processing duration, JMX/Manager cho biết tình trạng runtime, còn OS/GC/DB metrics giúp xác định nút thắt. **Không một nguồn nào đủ để giải thích toàn bộ độ trễ của người dùng**.

Khi đã có baseline, hãy viết giả thuyết, thử **một biến cấu hình có hiệu lực**, lặp lại cùng tải và so sánh cả latency, lỗi lẫn tiêu thụ tài nguyên. Nếu không chứng minh được cải thiện hoặc có regression, rollback. Một baseline có thể tái lập là nền tảng để tối ưu an toàn và xử lý sự cố production dựa trên bằng chứng, thay vì chỉnh tham số theo cảm tính.

## Tài liệu tham khảo

- [Apache Tomcat 11 – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `keepAliveTimeout`, `useVirtualThreads` và ảnh hưởng của shared Executor.
- [Apache Tomcat 11 – Executor](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): `StandardThreadExecutor`, `StandardVirtualThreadExecutor`, max threads, queue behavior.
- [Apache Tomcat 11 – Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html): JMX và runtime monitoring.
- [Apache Tomcat 11 – Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): Manager Status JSON/XML, MBeans và quyền quản trị.
- [Apache Tomcat 11 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `AccessLogValve`, response status, request duration và commit time.
- [Apache Tomcat – Monitoring (ASF Wiki)](https://cwiki.apache.org/confluence/spaces/TOMCAT/pages/103099000/Monitoring): JMX beans về request, threads và sessions; cần đối chiếu runtime Tomcat 11.
- [Oracle JDK – jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): các lệnh chẩn đoán JVM và tác động của chúng.
- [Oracle – Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): thu JFR để phân tích runtime.
- [Grafana k6 – Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open workload với arrival schedule.
- [Grafana k6 – HTTP request metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): semantics của `http_req_duration`, throughput và dropped iterations.
- [OpenTelemetry – HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): chuẩn hóa tên metrics/route/status và duration.
