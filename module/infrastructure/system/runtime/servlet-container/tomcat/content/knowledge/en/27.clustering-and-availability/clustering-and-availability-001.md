# Scale up, scale out và giới hạn một instance

Apache Tomcat có thể chạy một ứng dụng Java web dưới dạng **một JVM trên một máy chủ**, nhiều JVM trên cùng máy hoặc nhiều instance ở các máy/container khác nhau. Khi lưu lượng tăng, hai cách mở rộng thường gặp là **scale up (vertical scaling)**: cấp thêm tài nguyên cho instance hiện tại; và **scale out (horizontal scaling)**: thêm instance để chia tải. Cả hai có thể cải thiện thông lượng, nhưng không tự động bảo đảm tính sẵn sàng cao.

Một Tomcat instance dù được cấp nhiều CPU/RAM đến đâu vẫn có thể bị giới hạn bởi **JVM, Connector, Executor, GC, file descriptors, database pool, network**, hoặc một dependency chung. Ngược lại, một cụm có 10 Tomcat nodes không thể xử lý an toàn 10 lần số giao dịch nếu tất cả cùng dùng một database đang chạm ngưỡng I/O hoặc lock contention. Nếu ứng dụng giữ `HttpSession` trong bộ nhớ node, việc thêm load balancer còn có thể gây mất đăng nhập khi request chuyển node.

Trong chương **Cụm và tính sẵn sàng** của mô-đun học kiến trúc/vận hành Tomcat, bài này tập trung vào **scale up, scale out và giới hạn một instance**. Mục tiêu không phải gắn nhãn một mô hình “tốt nhất”, mà là xác định **nút nghẽn thực sự**, thiết kế mức chịu lỗi và chọn cấu hình có thể đo, thử tải, triển khai và rollback an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vertical scaling, horizontal scaling, availability và fault tolerance.
2. Xác định các giới hạn thực tế của một Tomcat JVM: CPU, heap, native memory, threads, connections, buffers, FD và downstream.
3. Hiểu vì sao `maxThreads` và `maxConnections` không tương đương số request đang xử lý.
4. Ước lượng khả năng phục vụ của một node bằng throughput, latency, resource utilization và Little's Law.
5. Tính năng lực cụm trong kịch bản **N-1**, rollout, zone outage và nghẽn tài nguyên dùng chung.
6. Thiết kế load balancer, health/readiness, routing, retry và graceful draining.
7. Lựa chọn cách quản lý session khi scale out: stateless, sticky sessions, replication hoặc external session store.
8. Nhận diện giới hạn đặc thù của WebSocket, HTTP/2, long-polling và background jobs.
9. Đánh giá autoscaling mà không làm database hoặc dịch vụ downstream quá tải.
10. Lập kế hoạch load test, failure test, canary, monitoring và runbook production.

## 2. Scale up, scale out và high availability không đồng nghĩa

| Khái niệm | Hành động | Tác dụng chính | Không tự giải quyết |
|---|---|---|---|
| **Scale up** | Thêm CPU/RAM/IOPS hoặc nâng VM cho instance | Tăng năng lực trên một tiến trình/máy | Single point of failure, lỗi release |
| **Scale out** | Thêm Tomcat instances/nodes | Chia tải, có thể tăng throughput và redundancy | DB bottleneck, shared state, retry storm |
| **High availability (HA)** | Loại bỏ/giảm single point of failure, chuyển tải khi lỗi | Giảm thời gian gián đoạn | Không bảo đảm throughput vô hạn |
| **Fault tolerance** | Hệ thống vẫn phục vụ khi một thành phần hỏng theo kịch bản thiết kế | Chịu lỗi trong failure domain xác định | Không loại trừ lỗi đồng thời/correlated failure |
| **Disaster recovery (DR)** | Khôi phục sau sự cố vùng/site lớn | Giảm RTO/RPO của thảm họa | Không thay thế HA thường ngày |

Một máy Tomcat 64 vCPU có thể nhanh hơn máy 8 vCPU ở workload phù hợp nhưng vẫn là **một điểm lỗi**. Hai JVM đặt trên cùng host có thể cho phép một JVM restart khi JVM kia còn chạy, nhưng **không chịu được host hoặc node power failure**. Hai node khác host nhưng cùng zone, cùng database, cùng storage hoặc cùng ingress có thể vẫn có những điểm lỗi chung.

HA phải được định nghĩa bằng **failure model và SLO cụ thể**, không chỉ dựa trên số JVM.

## 3. Sơ đồ một instance và cụm nhiều instance

```mermaid
flowchart TB
  subgraph Single["Scale up: một Tomcat JVM"]
    U1[Clients] --> T1[Tomcat instance lớn]
    T1 --> DB1[(Database)]
  end
  subgraph Cluster["Scale out: nhiều Tomcat JVM"]
    U2[Clients] --> LB[Reverse proxy / Load balancer]
    LB --> A[Tomcat A]
    LB --> B[Tomcat B]
    LB --> C[Tomcat C]
    A --> DB2[(Shared database)]
    B --> DB2
    C --> DB2
  end
```

Cụm bên phải có thêm các điều kiện:

- Load balancer phải biết instance nào **sẵn sàng nhận request**.
- Ứng dụng phải xử lý state/session khi request đi sang instance khác.
- Nhiều instance đồng thời mở JDBC connections, gây tải lên database.
- Logging, metrics, secrets, cấu hình, certificate và release phải nhất quán.
- Khi một node lỗi, hai node còn lại cần đủ capacity để nhận lưu lượng còn lại.
- Một database hoặc reverse proxy đơn độc vẫn có thể là single point of failure.

Scale out chỉ thực sự hiệu quả khi **mỗi node có thể xử lý một phần công việc tương đối độc lập** và dependencies không bị bão hòa.

## 4. Một Tomcat instance thực sự là gì?

Trong vận hành, “một Tomcat instance” thường là **một JVM Tomcat với cấu hình CATALINA_BASE**, các Service/Connector/Engine/Host/Context và tập ứng dụng của nó. Có thể triển khai:

- Một Tomcat JVM cho một WAR.
- Một Tomcat JVM chạy nhiều WAR/Context.
- Nhiều Tomcat JVM trên cùng host vật lý/VM với cổng và `CATALINA_BASE` riêng.
- Một JVM Tomcat trong mỗi container/pod.
- Tomcat nhúng trong ứng dụng Java, thường có lifecycle do framework quản lý.

Mỗi JVM có các nguồn tài nguyên của riêng mình: heap, GC, classloaders, TCP listeners, worker pools và những DataSource được cấu hình per process/Context.

**Hai WAR trong cùng một JVM không phải hai Tomcat instances độc lập.** Nếu tiến trình bị `OutOfMemoryError` nghiêm trọng hoặc JVM crash, cả hai WAR có thể mất availability.

## 5. Scale up: tăng sức mạnh một instance

Các hướng vertical scaling có thể gồm:

1. Cấp thêm CPU/vCPU hoặc nâng CPU quota/container requests và limits.
2. Cấp thêm RAM và điều chỉnh `-Xmx`/heap ergonomics sau khi lập ngân sách native.
3. Tăng network throughput hoặc cải thiện storage latency nếu workload phụ thuộc I/O.
4. Tối ưu JVM GC/JDK, Servlet logic, SQL, serialization và caching.
5. Điều chỉnh Tomcat Connector/Executor và số JDBC connections **dựa trên số liệu**.
6. Chuyển workload background nặng ra worker process nếu tranh tài nguyên với HTTP requests.

Ưu điểm: ít thành phần phân tán hơn; không phải ngay lập tức xử lý cross-node session và load balancing. Có thể phù hợp ở hệ thống nhỏ, có database mạnh và yêu cầu availability chưa cao.

Hạn chế: giới hạn phần cứng/VM, bước nhảy chi phí, GC/native memory footprint lớn, thời gian restart/heap warm-up, khó chuyển tải khi máy lỗi, và **một điểm hỏng cho cả traffic**.

**Tăng `-Xmx` không đồng nghĩa tăng throughput** nếu thực tế đang chờ database. Tăng vCPU cũng không giúp nếu một lock hoặc synchronized bottleneck làm code chỉ chạy hiệu quả trên một core.

## 6. Scale out: thêm instance độc lập sau load balancer

Trong horizontal scaling, mỗi node nhận một phần request. Điều kiện cần là ứng dụng **có thể chạy song song**:

- Không phụ thuộc file local hoặc static mutable state chỉ tồn tại trên một JVM.
- Có chiến lược HttpSession và authentication phù hợp.
- Các thao tác ghi vào DB có transaction/idempotency đúng.
- Các task định kỳ có cơ chế tránh chạy trùng ngoài ý muốn.
- Files upload được đưa vào shared object storage hoặc hệ thống có thiết kế nhất quán.
- Cache invalidation, routing và version rollout đã được tính đến.
- Readiness/health check phản ánh đúng khả năng node phục vụ.

Ví dụ một request tạo đơn hàng được gửi tới Tomcat A, request đọc đơn được gửi tới B. Nếu dữ liệu đã được commit vào shared DB và B đọc qua DB nhất quán, hai request có thể hoạt động bình thường. Nhưng nếu A giữ đơn vừa tạo trong **in-memory map** mà không ghi vào shared store, B không nhìn thấy nó.

Khả năng scale out bắt đầu từ **kiến trúc trạng thái**, không phải chỉ thêm pod count.

## 7. Các giới hạn tài nguyên của một Tomcat instance

| Tài nguyên | Cách bộc lộ nút nghẽn | Nguồn quan sát |
|---|---|---|
| CPU | Saturation, throttling, p99 tăng | OS/cgroup CPU, profiling/JFR |
| Java heap | GC pressure, heap OOM, retained objects | JMX Memory, GC logs/JFR |
| Metaspace | Class metadata tăng, lỗi `Metaspace` | MemoryPool, classloading, NMT |
| Direct/native memory | RSS tăng dù heap ổn, direct OOM | BufferPoolMXBean, NMT, RSS |
| Platform threads | Nhiều thread waiting/runnable, stack cost | ThreadPool/Executor JMX, thread dump |
| TCP connections | Connector đạt ngưỡng, socket/FD pressure | Connector/JMX, OS, proxy |
| Listen backlog | TCP connect latency/refused khi accept chậm | OS listen queue, proxy logs |
| File descriptors | `Too many open files` | Process FD metrics, OS |
| Network | Throughput thấp, retransmit/timeout | Interface/host/proxy metrics |
| JDBC pool | Borrow wait, active=max | Pool metrics, DB telemetry |
| Database/downstream | SQL locks, quota, remote service latency | Tracing, database/API metrics |
| Application state | Session/cache/queue không được giới hạn | Heap, application metrics |

Một instance có thể chạm **bất kỳ** giới hạn nào trước tiên. “Máy còn 70% RAM” không chứng minh Tomcat còn capacity nếu database pool đã hết connections.

## 8. `maxThreads` không phải số lượng người dùng đồng thời

Một Tomcat NIO HTTP Connector có thể cấu hình:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="160"
           minSpareThreads="20"
           maxConnections="3000"
           acceptCount="100" />
```

Các thuộc tính có phạm vi khác nhau:

- `maxThreads`: giới hạn worker thread phục vụ công việc khi dùng pool thread nội bộ tương ứng.
- `minSpareThreads`: số worker dự phòng theo chính sách quản lý pool.
- `maxConnections`: số connection Connector quản lý/cho phép theo semantics của implementation.
- `acceptCount`: tham số backlog đưa cho hệ điều hành cho kết nối chờ được accept, không phải queue HTTP requests.

**160 threads ≠ 160 users ≠ 160 sockets.** Một user có nhiều tabs/connections, một connection keep-alive có thể idle, HTTP/2 multiplexes nhiều streams, WebSocket giữ connection dài hạn và Servlet async có thể giải phóng worker trong lúc request chưa xong.

Đừng dùng bốn thông số này như một công thức linear scaling. Cần đo busy threads, in-flight requests, connection count, queue wait và loại giao thức thực tế.

## 9. Shared Executor thay đổi nơi đặt giới hạn worker

Tomcat có thể dùng một `Executor` chung cho nhiều Connector:

```xml
<Service name="Catalina">
    <Executor name="httpWorkers"
              namePrefix="http-worker-"
              maxThreads="160"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="httpWorkers"
               maxConnections="3000"
               acceptCount="100" />

    <!-- Engine, Host và các thành phần Service thật cần được giữ nguyên. -->
</Service>
```

Khi Connector chỉ định `executor`, giới hạn worker hiệu dụng thường do Executor quyết định, không phải `maxThreads` đặt riêng trên Connector. Nếu hai Connector cùng tham chiếu `httpWorkers`, chúng chia sẻ worker và queue; không có “160 workers cho mỗi Connector”.

Lưu ý `maxQueueSize` chỉ áp dụng nếu Executor implementation/phiên bản Tomcat hỗ trợ thuộc tính đó. Khi queue đầy, phản ứng thực có thể là từ chối task/connection, timeout hoặc lỗi theo implementation — không được giả định mọi overload trả HTTP 503.

Với Executor virtual threads hỗ trợ ở một số Tomcat/JDK, mô hình concurrency khác platform thread pool; phải đánh giá workload riêng và không mặc định mọi thuộc tính đều tương đương.

## 10. Giới hạn file descriptors và socket buffers

Tomcat thường sử dụng một hoặc nhiều file descriptors cho socket, file và tài nguyên OS. Trên Linux, `ulimit -n` và per-process/per-container limits có thể chặn số socket thực dùng được.

Ví dụ kiểm tra một tiến trình được quản trị:

```bash
# Chỉ chạy trên host/container được phép.
ulimit -n
cat /proc/12345/limits
ls /proc/12345/fd | wc -l
```

`12345` chỉ là PID minh họa, không phải PID chắc chắn của Tomcat. Nếu tiến trình ở container, PID host và PID namespace có thể khác.

Một kết nối mạng còn có kernel socket buffers, JVM request objects và đôi khi TLS/direct buffers. Tăng `maxConnections` lên 50.000 mà không dự trù FD, heap/native memory, keep-alive timeout và load balancer behavior có thể gây lỗi trước khi đạt mức đó.

**Số connection không phải request throughput.** Một WebSocket mở lâu có thể ít dùng CPU nhưng vẫn chiếm connection slot và memory.

## 11. CPU quota, GC và heap: mở rộng lên trên không vô hạn

Trong container/Kubernetes, Tomcat có thể thấy giới hạn CPU/RAM theo cgroup/JDK support. Một instance chỉ được 2 vCPU không đạt hiệu năng của máy 16 cores chỉ bằng cách cấu hình 400 worker threads.

Khi tăng CPU/heap:

- Kiểm tra CPU throttling, runnable threads, GC CPU và context-switch cost.
- Đo heap after GC, allocation rate, p95/p99 GC pause thay vì chỉ heap used.
- Dành headroom cho Metaspace, direct memory, thread stacks và native allocators; `-Xmx` không giới hạn tổng RSS.
- Tăng heap có thể giảm GC frequency nhưng cũng có thể thay đổi pause behavior và thời gian restart/warm-up.
- Với CPU-bound workload, số request chạy song song hữu ích có giới hạn theo cores, contention và độ hiệu quả của code.
- Với I/O-bound workload, concurrency cao hơn có thể hữu ích cho tới khi database/downstream bão hòa.

Không có “max heap” hay “max thread” tối ưu cho mọi WAR. Mốc cần tìm là **throughput bền vững dưới SLO**, không phải ngưỡng mà JVM vừa kịp tránh crash trong một phép đo ngắn.

## 12. Connection pool là giới hạn toàn cụm dễ bỏ sót

Giả sử mỗi Tomcat node dùng JNDI `javax.sql.DataSource` với pool tối đa 20 physical connections, ứng dụng có 6 nodes:

```text
Total potential JDBC connections = 6 nodes × 20 = 120.
```

Nếu database chỉ cho phép 100 connections và còn cần slots cho migrations, monitoring, admin hoặc dịch vụ khác, cụm có thể **chạm giới hạn DB trước khi Tomcat thiếu CPU**.

Ngoài ra, rolling/parallel deployment có thể tạm tạo **hai pool theo hai WAR versions trên mỗi node**, làm tổng số kết nối tiềm năng tăng thêm.

Một số giới hạn phải theo dõi:

- Pool size **per Context/per JVM**.
- Số nodes đang thực sự chạy, bao gồm canary và old/new instances.
- Database `max_connections` và các session dự phòng.
- Thời gian transaction giữ connection.
- Pending waiters và acquisition latency.
- SQL lock/contention/IOPS/CPU trên database.

Scale out nên đi kèm **capacity planning của downstream**, không chỉ chỉnh HPA max replicas.

## 13. Ước lượng concurrency bằng Little's Law

Một quan hệ hữu ích trong hệ thống tương đối ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình trong phạm vi hệ thống được đo.
- \(\lambda\): throughput hoàn tất (requests/giây).
- \(W\): thời gian trung bình một request ở trong phạm vi đó (giây).

Ví dụ một instance hoàn tất 300 requests/s và mỗi request giữ worker trung bình 0,12 giây:

\[
L \approx 300 \times 0{,}12 = 36
\]

Khoảng **36 workers đang bận trung bình** trong workload giả định này. Tuy nhiên:

1. Nếu `W` là end-to-end latency gồm proxy queue hoặc Servlet async wait, phép tính không trực tiếp cho busy threads.
2. Tail latency, bursts và lock waits làm concurrency peak cao hơn trung bình.
3. Offered rate có thể lớn hơn completed throughput khi hệ thống overload.
4. Mỗi endpoint có CPU/DB cost khác nhau; một giá trị trung bình cần đi cùng traffic mix.
5. Không dùng kết quả 36 để kết luận chắc chắn `maxThreads=36` là tối ưu.

Đây là cách kiểm tra giả định ban đầu; load test mới cho biết mức tải ổn định dưới SLO.

## 14. Định nghĩa capacity theo SLO, không chỉ RPS

Một báo cáo “Tomcat chịu 2.000 RPS” không đủ nếu chưa biết:

- Request mix GET cache hit, POST giao dịch, báo cáo chậm và payload size.
- p50/p95/p99 latency được đo ở client, proxy hay Servlet.
- Error budget và loại lỗi: 4xx dự kiến, 5xx, timeout, connection reset.
- CPU, heap/GC, JDBC wait, database lock và downstream usage.
- Trạng thái warm-up/caches/JIT của JVM.
- Thời gian chạy đủ lâu để queue/GC đạt trạng thái ổn định.
- Hành vi khi một node bị rút khỏi cluster hoặc failover.

Ví dụ định nghĩa có thể kiểm chứng:

```text
Traffic mix: 70% reads, 25% writes, 5% reports
Target completed throughput per node: 300 req/s
SLO: p95 <= 250 ms, p99 <= 800 ms
5xx + timeout errors: dưới ngưỡng thỏa thuận
Sustained: 30 phút, sau warm-up
Database và proxy chưa vượt resource budgets
```

Đây chỉ là **kịch bản minh họa**. Một test chỉ gọi `/health` hoặc trả static JSON không chứng minh capacity của endpoint thực hiện SQL transaction.

## 15. Nút nghẽn và điểm gãy throughput

Trong load test, tăng offered load từng bậc và quan sát:

```mermaid
flowchart TD
  A[Tăng offered RPS] --> B[Đo completed RPS, p95/p99 và lỗi]
  B --> C{Throughput tăng và SLO đạt?}
  C -->|Có| D[Giữ bậc tải rồi thử mức tiếp]
  C -->|Không| E[Knee point / Bottleneck]
  E --> F[CPU/GC, Threads, JDBC, DB, Proxy, Network]
  F --> G[Tối ưu hoặc đặt giới hạn an toàn]
```

“Knee point” là vùng mà tăng tải đầu vào chỉ làm latency/queue/error tăng nhưng throughput hoàn tất không còn tăng tương ứng. Vượt vùng này, hệ thống có thể tích lũy các request không còn hữu ích và bị retry storm.

Một instance có thể hoạt động bền vững ở 300 RPS nhưng **không** ở 600 RPS dù heap vẫn còn nhiều. Đó là lý do giới hạn một instance phải được đo với **nút nghẽn thật**, không chỉ bằng `maxThreads` hay `-Xmx`.

## 16. Scale up hay scale out: tiêu chí chọn lựa

| Tiêu chí | Scale up | Scale out |
|---|---|---|
| Thêm capacity nhanh khi code stateful | Ít thay đổi ứng dụng hơn | Cần chiến lược session/shared state |
| Chống một JVM/node crash | Không nếu chỉ một instance | Có thể, nếu health/routing/failure domains đúng |
| Tăng CPU cho CPU-bound workload | Tốt đến giới hạn parallelism thực | Tốt với request độc lập, nếu DB còn capacity |
| Database shared bottleneck | Không tự chữa | Không tự chữa, đôi khi làm nặng hơn |
| Chi phí vận hành | Ít instance hơn | Thêm deployment, LB, logging, metrics, autoscaler |
| Giới hạn phần cứng/VM | Có ceiling | Có thể mở rộng theo node availability |
| Hành vi GC và heap | Một heap lớn hơn | Nhiều heap nhỏ; overhead cơ bản nhân theo số JVM |
| Rolling deployment | Có thể gián đoạn nếu chỉ một node | Dễ hơn khi có spare capacity và draining |
| Failure domain | Tập trung | Có thể phân tán host/zone |
| Local filesystem / in-memory state | Dễ trong một instance | Phải giải quyết nhất quán hoặc externalize |

Một lựa chọn phổ biến là **scale up đến mức hiệu quả/kinh tế** cho từng node rồi **scale out** để đạt HA và thêm throughput, nhưng đó không phải quy luật tuyệt đối. Thử tải và chi phí thực tế mới quyết định.

## 17. Hiệu quả scale out không phải luôn tuyến tính

Mô hình lý tưởng:

```text
Capacity lý tưởng = nodes × capacity mỗi node.
```

Nhưng thực tế:

- Load balancer không chia tải hoàn toàn đều.
- Sticky sessions có thể giữ “hot users” trên một node.
- Mỗi node mở thêm JDBC connections, gây DB contention.
- Shared cache/messaging/session store có thể thành bottleneck.
- TLS/HTTP2/WebSocket connection distribution khác per-request distribution.
- JVM warm-up, deployment mix và tài nguyên hạ tầng không đồng nhất.
- Metrics/logging agents và GC tạo overhead riêng trên mỗi node.

Thử tải ở 1, 2, 3, 4 nodes với **cùng traffic mix** và so completed throughput + p95/p99. Nếu 2 nodes chỉ cải thiện 20% throughput, đừng thêm 10 nodes trước khi biết bottleneck ở đâu.

## 18. Năng lực cụm khi một node mất: N-1

Giả sử mỗi Tomcat node đã được đo xử lý **300 RPS bền vững** với SLO thỏa mãn, và cluster gồm 5 nodes. Công suất danh nghĩa lý tưởng là:

```text
5 nodes × 300 RPS = 1.500 RPS.
```

Nếu một node bị mất/rút khi deploy, còn 4 nodes:

```text
N-1 capacity = (5 - 1) × 300 = 1.200 RPS.
```

Với peak demand mục tiêu 900 RPS, năng lực còn lại trong mô hình đơn giản:

```text
Headroom trong N-1 capacity = 1.200 - 900 = 300 RPS,
tương đương 25% của N-1 capacity.
```

**Những phép tính này chỉ đúng nếu 300 RPS/node còn đạt được sau failover**, backend DB/proxy còn sức xử lý, tải được cân bằng hợp lý và session/connection routing không làm thay đổi profile.

Với một workload thực sự cần chịu mất cả **availability zone**, hãy tính theo số nodes và capacity mất trong **zone lớn nhất**, không chỉ trừ một node.

## 19. Tính cả dependency chung trong N-1

Công suất cụm không chỉ là tổng capacity của Tomcat:

```text
Effective sustainable throughput <= minimum of:
  (available Tomcat application capacity),
  (load balancer / network capacity),
  (database transaction capacity),
  (cache/session-store capacity),
  (downstream services capacity),
  (other shared bottlenecks).
```

Ví dụ 5 Tomcat nodes có thể đạt 1.500 RPS danh nghĩa, nhưng database chỉ xử lý bền vững 800 transactions/s và mỗi request yêu cầu một DB transaction. Khi đó **không thể cam kết 900 RPS** chỉ dựa vào Tomcat nodes. Cần tối ưu SQL/cache, tăng DB capacity hoặc giảm số giao dịch trên request.

Nếu 20% requests gọi một bên thứ ba có quota 100 RPS, riêng quota này cũng có thể giới hạn throughput theo traffic mix. Giải pháp cần đo **mọi dependency chung**.

## 20. High availability là chuyện phân tán failure domains

Hai Tomcat JVM trên cùng VM có thể giảm ảnh hưởng một JVM restart, nhưng không bảo vệ khỏi:

- VM/host mất nguồn hoặc kernel panic.
- Cùng ổ đĩa/log volume bị đầy.
- Node network outage.
- Toàn availability zone lỗi.
- Shared database/storage/secret manager/LB gặp sự cố.
- Cùng cấu hình sai được rollout toàn cluster.
- Một schema migration không tương thích với nhiều WAR versions.

Các nguyên tắc:

1. Chạy các replicas trên **nhiều host** và, khi yêu cầu, nhiều zones.
2. Dùng anti-affinity/topology spread để tránh dồn pods cùng một node.
3. Thiết kế load balancer/ingress và database HA không phụ thuộc một instance.
4. Có capacity để mất một node hoặc một zone theo SLO.
5. Tránh đồng loạt deploy/restart mọi node.
6. Giới hạn blast radius bằng canary và version compatibility.

“Có 3 replicas” là điểm khởi đầu, không phải chứng nhận availability.

## 21. Reverse proxy/load balancer là bộ điều phối traffic

Một sơ đồ điển hình:

```mermaid
flowchart LR
    U[Client HTTPS] --> LB[Load balancer / reverse proxy]
    LB --> T1[Tomcat A HTTP private]
    LB --> T2[Tomcat B HTTP private]
    LB --> T3[Tomcat C HTTP private]
    T1 --> D[(Database)]
    T2 --> D
    T3 --> D
    T1 --> S[(Session/cache store nếu có)]
    T2 --> S
    T3 --> S
```

Load balancer chịu trách nhiệm:

- Chọn backend theo thuật toán/routing.
- Phát hiện backend unavailable và ngừng gửi request mới.
- Chuyển tải sang node còn khỏe.
- Quản lý upstream connections, timeout, retry và TLS forwarding.
- Hỗ trợ maintenance/draining theo khả năng cụ thể.
- Thu metrics theo từng backend và sự kiện chuyển trạng thái.

Khi TLS kết thúc tại proxy, Tomcat backend có thể thấy HTTP. Phải cho Tomcat hiểu đúng **scheme/host/port công khai** qua trusted proxy metadata (ví dụ `RemoteIpValve` nếu cấu hình phù hợp), không tin header do client tự khai báo.

## 22. Nginx upstream minh họa cho ba Tomcat nodes

Một cấu hình **mẫu staging** với backend riêng tư:

```nginx
upstream tomcat_app {
    least_conn;

    server 10.10.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.10.1.12:8080 max_fails=3 fail_timeout=10s;
    server 10.10.1.13:8080 max_fails=3 fail_timeout=10s;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://tomcat_app;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;
    }
}
```

Giải thích:

- `least_conn` cân nhắc số kết nối upstream đang hoạt động, không tự hiểu CPU/DB workload của mỗi request.
- `max_fails`/`fail_timeout` trong Nginx open-source là cơ chế **passive failure handling** theo loại lỗi/config, **không phải active readiness probe** có thể kiểm tra mọi điều kiện nghiệp vụ.
- `keepalive` duy trì các upstream connections nhàn rỗi theo cơ chế Nginx, không đặt tổng quota business requests.
- Header proxy được đặt theo public vhost đã kiểm chứng; nhiều lớp proxy/CDN cần thiết kế trusted header chain thay vì tin `X-Forwarded-For` từ client.
- `proxy_read_timeout` không bảo đảm toàn bộ request kết thúc trước 30 giây trong mọi điều kiện; cần hiểu semantics timeout theo proxy.

Không đưa cấu hình lab này vào production mà chưa có health/readiness, certificate rotation, network ACL, overload handling và runbook. Nginx/vhost này không tự cấu hình WebSocket upgrade, sticky sessions hoặc active health checks.

## 23. Khi load balancer không chia tải đều

Với một cụm có sticky sessions, long-lived WebSockets hoặc HTTP/2 connections:

- Một node có thể giữ nhiều kết nối cũ trong khi node mới ít kết nối.
- Least-connections không nhất thiết cân bằng CPU khi workloads khác nhau.
- Round-robin không tính một report request nặng bằng 100 request nhẹ.
- Sticky cookie/IP hashing có thể khiến node chứa nhiều “heavy users”.
- Autoscaler tạo node mới nhưng traffic hiện hữu không chuyển sang nó.
- Một proxy upstream pool có thể giữ kết nối lâu tới node cũ ngay khi muốn drain.

Hãy đo **per-node** completed RPS, in-flight requests, busy threads, GC, JDBC active/wait và p99. Không suy cụm “cân bằng” chỉ vì replica count giống nhau.

Nếu workload rất không đồng đều, tách endpoint nặng hoặc dùng load-aware routing/queueing phù hợp có thể hiệu quả hơn thêm replicas ngẫu nhiên.

## 24. Health, liveness và readiness khác nhau

| Tín hiệu | Câu hỏi | Hành động hệ thống thường gắn với nó |
|---|---|---|
| **Liveness** | JVM/app còn hoạt động hay bị kẹt không thể tự hồi phục? | Restart process/container khi thật sự cần |
| **Readiness** | Node **hiện** có nên nhận request mới không? | Thêm/bỏ khỏi pool nhận traffic |
| **Startup probe** | Ứng dụng đang khởi động/warm-up hợp lệ không? | Trì hoãn liveness/readiness checks thích hợp |
| **Business dependency health** | DB/cache/downstream có khả dụng không? | Alert/degrade; cân nhắc ảnh hưởng đến readiness |

Một endpoint luôn trả 200 chỉ chứng minh container trả được response; nó có thể không biết migrations chưa xong, cache chưa warm-up hay pool đang shutdown.

Ngược lại, dùng **liveness** kiểm tra đồng bộ database quá sâu có thể tạo **restart storm**: DB chung lỗi, tất cả Tomcat pods cùng bị đánh “dead” và restart lặp lại. Readiness có thể phụ thuộc vào critical resources, nhưng phải thiết kế để tránh thổi phồng sự cố khi dependency chung down.

Bảo vệ health endpoints khỏi lộ dữ liệu và thao tác nhạy cảm; health check nên nhẹ và có timeout rõ.

## 25. Ví dụ readiness Servlet nhẹ có lifecycle state

Một ứng dụng Jakarta Servlet có thể lưu readiness state trong `ServletContext`; endpoint không cần thực hiện SQL query mỗi lần được probe:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

@WebListener
public class LifecycleReadiness implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Ứng dụng phải bảo đảm init/config hợp lệ trước khi set ready.
        event.getServletContext().setAttribute("app.ready", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().setAttribute("app.ready", Boolean.FALSE);
    }
}
```

Endpoint:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        boolean ready = Boolean.TRUE.equals(
                getServletContext().getAttribute("app.ready"));

        resp.setStatus(ready ? HttpServletResponse.SC_OK
                             : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "not ready");
    }
}
```

Đây chỉ là **khung minh họa**: `contextInitialized` không bảo đảm JIT/cache/DB warm-up đã hoàn tất. Trong ứng dụng thực, readiness phải được chuyển sang true **sau** các điều kiện startup quan trọng; khi drain phải chuyển false **trước** shutdown. Nếu application sở hữu readiness state bất đồng bộ, dùng một thread-safe state holder thay vì chỉ một Boolean set lúc listener callback.

Với Tomcat 9/Java EE, namespace Servlet thường là `javax.servlet.*`; không dùng `jakarta.servlet.*` nếu deployment/runtime không tương thích.

## 26. Tại sao cần graceful drain trước khi dừng Tomcat?

Giả sử một node đang có:

```text
120 HTTP requests in-flight
300 HTTP keep-alive connections
50 WebSocket connections đang mở
Một số transaction database chưa hoàn tất
```

Nếu kill JVM ngay, các request đang chạy có thể bị reset, transaction có thể không trả được response, và WebSocket bị đóng bất thường. Client có thể retry; với POST không idempotent, retry đôi khi tạo **double write** hoặc kết quả không rõ ràng.

Một trình tự **graceful draining** điển hình:

1. Đặt node ở trạng thái **not ready/maintenance** tại nguồn mà load balancer tin.
2. Ngừng gửi **request mới** tới node, sau thời gian propagation phù hợp.
3. Cho các HTTP requests đang chạy hoàn tất trong **deadline hữu hạn**.
4. Hạn chế/đóng keep-alive và WebSocket connections có chính sách reconnect.
5. Dừng background jobs và ngừng nhận công việc mới, bảo toàn transaction semantics.
6. Đóng JDBC pools, timers, executors và Webapp resources đúng owner.
7. Dừng Tomcat process theo cơ chế graceful stop đã được kiểm chứng.
8. Theo dõi in-flight, errors và node removal; nếu quá deadline, xử lý force termination theo runbook.

Không có một cấu hình `SIGTERM` hoặc `shutdown` bảo đảm mọi connection sẽ luôn hoàn tất. Hành vi phụ thuộc service manager, Tomcat version, embedded framework, timeout, WebSocket/app lifecycle và LB.

## 27. Readiness false chưa có nghĩa connection cũ đã biến mất

Một load balancer có thể **ngừng cấp request mới** sau khi node not ready, nhưng:

- Client hoặc proxy vẫn còn established keep-alive sockets.
- HTTP/2 connection có thể còn active streams.
- WebSocket không tự chuyển sang node khác.
- Requests đã được gửi tới backend có thể tiếp tục chạy.
- Một service mesh/Ingress cần thời gian cập nhật endpoint routing.
- Trong Kubernetes, termination grace period và `preStop` hooks có sequencing riêng.

Cần đo **active requests**, **open connections**, **WebSocket sessions**, **JDBC active transactions** và thời gian drain thực tế trước khi chọn termination grace period.

Đối với long-lived WebSocket, không thể luôn chờ hàng giờ. Thường phải có application protocol để thông báo server sắp đóng, đóng kết nối có kiểm soát và client reconnect với backoff.

## 28. Stateless application là đường scale out đơn giản nhất

Một ứng dụng càng ít giữ trạng thái cục bộ quan trọng, càng dễ phân tán request. **Stateless ở tầng web** thường có nghĩa:

- Request có thể xử lý trên bất kỳ Tomcat node khỏe nào.
- Dữ liệu nghiệp vụ được lưu ở database/shared store, không chỉ trong map static.
- Authentication/session state có thể xác minh/đọc ở node khác.
- File upload/download không phụ thuộc local temporary path của một node.
- Background jobs được điều phối tách với HTTP request handling.
- Cache local được coi là **cache có thể mất/evict**, không phải source of truth.

Không có nghĩa “ứng dụng không được dùng cache” hoặc “không được có JVM state”. Cache có thể dùng với TTL/invalidations và chấp nhận eventual consistency phù hợp. Điều quan trọng là **mất một node không đồng nghĩa mất dữ liệu duy nhất**.

## 29. Sticky sessions: lợi ích và giới hạn

Sticky session/session affinity khiến load balancer có xu hướng chuyển các requests cùng session về một Tomcat node.

Ưu điểm:

- Giảm khả năng request tới node không có local `HttpSession` state.
- Có thể giảm chi phí session replication hoặc remote session fetch.
- Hữu ích khi chuyển đổi dần một ứng dụng stateful sang cluster.

Hạn chế:

- Node crash làm mất local session nếu không có cơ chế failover/persistence/replication.
- Tải phân bổ không đều nếu có session nặng.
- Scale-in/drain khó hơn với session sống lâu.
- Sticky cookie/IP hash có thể bị ảnh hưởng bởi proxy, NAT hoặc session routing.
- Auth/session state cục bộ vẫn là rủi ro ở các node restart/upgrade.
- Sticky affinity không đảm bảo cùng node cho mọi WebSocket reconnection.

**Sticky session không phải session replication** và không nên được coi là đảm bảo HA cho state. Nó là chính sách routing, không phải cơ chế lưu dữ liệu bền vững.

## 30. Tomcat session replication và Cluster Manager

Tomcat có cơ chế cluster/session replication trong các cấu hình thích hợp. Các thành phần như `SimpleTcpCluster`, `DeltaManager` hoặc `BackupManager` thường được nhắc đến khi thiết kế sao chép `HttpSession` giữa nodes.

Khái niệm:

- **`DeltaManager`** có thể chuyển thay đổi session tới các cluster members theo cơ chế triển khai; chi phí sao chép tăng theo số members/session changes.
- **`BackupManager`** có mô hình lưu một bản sao trên node backup theo thiết kế implementation, giảm một số kiểu overhead nhưng có trade-off failover/membership.
- Ứng dụng có thể cần khai báo `<distributable/>` và bảo đảm session attributes có thể serializable/replicable theo yêu cầu.
- Cluster membership, transport, mạng nội bộ, trust boundary và tương thích Tomcat versions cần được thiết kế/kiểm thử cẩn thận.

Đây **không** phải tính năng bật tự động chỉ bằng cách chạy hai Tomcat nodes sau LB. Không copy một `<Cluster>` XML rời rạc vào production mà chưa hiểu version-specific configuration, network/multicast/unicast, session mutation semantics và security.

## 31. Session replication khác session persistence

| Cơ chế | Tác dụng | Giới hạn |
|---|---|---|
| Sticky affinity | Route cùng session về một node | Node chết có thể mất local session |
| Session replication | Sao chép session state giữa nodes | Network/CPU/memory cost, consistency và failover rules |
| Local session persistence | Lưu/khôi phục session theo Manager và lifecycle nhất định | Không tự tạo shared session store cho mọi node |
| External session store | Session ở Redis/DB/hệ phân tán qua framework/adapter | Thêm dependency, latency, expiry/consistency |
| Stateless token/auth | Giảm nhu cầu server-side session cho một số flow | Revocation, token lifecycle và security trade-offs |

**Không mặc định Tomcat core tự có Redis session manager**. Nếu dùng Redis hoặc một store khác, phải kiểm tra framework/session adapter cụ thể, serialization format, TTL, bảo mật, cluster topology và failover behavior.

Session chứa object không serializable, tham chiếu file/socket/JDBC Connection hoặc large object graph là rủi ro cho replication và heap. Một session nhỏ, rõ format và dễ invalidate thường vận hành tốt hơn.

## 32. Nên lưu gì trong HttpSession khi có cluster?

Các nguyên tắc:

1. Chỉ lưu dữ liệu cần thiết, nhỏ và serializable khi cơ chế replication yêu cầu.
2. Không lưu `Connection`, `ResultSet`, file handles, threads, sockets hoặc executor.
3. Không lưu toàn bộ object graph ORM lớn nếu chỉ cần user ID/authorization state.
4. Khi set field bên trong một mutable object, xác minh replication manager có nhận ra thay đổi hay không; không giả định mọi deep mutation được phát hiện.
5. Có TTL/idle timeout và quy trình invalidate logout.
6. Kiểm tra class compatibility khi rolling deploy hai WAR versions.
7. Tránh lưu secret không cần thiết trong session dump/replication.
8. Theo dõi bytes/session, active sessions, replication latency và lỗi deserialize.
9. Thử kill node chứa session giữa một flow đăng nhập quan trọng trên staging.

Một chiến lược stateless có thể giảm coupling, nhưng không loại trừ CSRF state, OAuth callback state hoặc các nhu cầu session thực. Thiết kế theo threat model và nghiệp vụ.

## 33. Parallel deployment và tính tương thích state

Tomcat hỗ trợ triển khai nhiều phiên bản cùng context path theo convention phù hợp, ví dụ `orders##v1.war` và `orders##v2.war`. Hai phiên bản có thể tạm cùng tồn tại.

Điều cần tính:

- Mỗi version có thể có Webapp ClassLoader, Manager, DataSource/pool và background tasks riêng.
- Tổng heap, Metaspace, JDBC connections và request capacity có thể tăng trong rollout.
- Session có thể bị gắn với version; client cũ chưa chắc chuyển sang version mới tự động.
- Một session serialized từ v1 có thể không tương thích class schema của v2.
- Database migrations phải tương thích giai đoạn **old + new** cùng chạy.
- Cần biết khi nào old version được rút và Context/resources được dọn.

Không chỉ đo memory/connection pool ở trạng thái sau khi rollout hoàn tất; phải kiểm tra **đỉnh tài nguyên trong quá trình đổi phiên bản**.

## 34. WebSocket và long-lived connections khi scale out

Một kết nối WebSocket gắn với **một TCP connection tới một Tomcat node cụ thể**. Khi node bị rút hoặc lỗi:

- Kết nối hiện hữu không thể “dịch chuyển” sống sang node khác.
- Client cần reconnect và reauthenticate theo cơ chế ứng dụng.
- Application-level subscriptions, cursor/offset hoặc state phải được khôi phục.
- Broadcast tới nhiều nodes cần shared pub/sub hoặc broker nếu message phải đến toàn bộ clients.
- Backpressure và outbound queues phải giới hạn theo từng node/session.
- Load balancer cần hỗ trợ WebSocket upgrade/proxy timeout/connection draining theo topology.

`HttpSession` replication **không tự sao chép một WebSocket connection đang mở**. Với SSE hoặc long-polling cũng cần xử lý reconnect/Last-Event-ID/offset và trạng thái nghiệp vụ tương ứng.

Nếu một node nhận nhiều long-lived connections, capacity theo RPS có thể vẫn tốt nhưng memory/socket/FD đã gần giới hạn; autoscaling theo CPU đơn thuần có thể không nhận ra.

## 35. File upload, local disk và background jobs

Scale out dễ làm lộ những giả định single-node:

**File tạm:** nếu upload xong lưu `/tmp/uploads/a.pdf` ở Tomcat A, request download đến B không đọc được file đó. Giải pháp thường là object storage/shared filesystem với quyền và lifecycle rõ, hoặc một protocol upload/download tách node.

**Scheduled jobs:** `@Scheduled`, Quartz local hoặc Timer chạy trong mỗi WAR có thể **nhân đôi việc xử lý** khi thêm nodes. Cần leader election, distributed lock, durable queue hoặc chạy worker riêng, tùy tính chất job và giao dịch.

**Cache local:** cache trên node A có thể stale so với B. Dùng TTL, invalidation, cache versioning hoặc shared cache theo yêu cầu nhất quán.

**Logs:** file log trên local disk không tự xuất hiện ở node khác. Cần centralized logging/tracing với instance ID và request correlation.

Một hệ thống scale out tốt phải đưa những tài nguyên **không nên phụ thuộc vào một JVM** ra khỏi vòng đời node.

## 36. Idempotency và retry trong cụm

Một failure phổ biến:

1. Client gửi POST tạo đơn đến Tomcat A.
2. A ghi thành công vào DB.
3. A chết hoặc proxy timeout trước khi response đến client.
4. Client/LB retry POST sang Tomcat B.
5. Nếu logic không idempotent, B tạo đơn thứ hai.

HA không có nghĩa “retry càng nhiều càng an toàn”. Đối với operations có side effects:

- Dùng idempotency key hoặc business unique constraints.
- Phân biệt lỗi connect-before-send với timeout sau khi request đã được gửi.
- Giới hạn retry attempts và exponential backoff + jitter.
- Chỉ retry tự động khi method/operation được thiết kế an toàn.
- Đặt transaction boundaries rõ, đặc biệt khi tương tác database/message broker.
- Có logic đối soát khi client không biết giao dịch đã commit hay chưa.

Cần kiểm thử kịch bản kill node **sau commit nhưng trước HTTP response** ở staging có data giả; đây là bài test nghiệp vụ quan trọng hơn một health-check switch đơn thuần.

## 37. Autoscaling: tăng replicas theo tải có ích

Horizontal Pod Autoscaler hoặc cơ chế tương tự có thể tăng/giảm số Tomcat instances dựa trên CPU, memory hoặc custom metrics.

Những tín hiệu có thể hữu ích:

| Metric | Phù hợp khi | Điều còn thiếu |
|---|---|---|
| CPU utilization | Workload CPU-bound hoặc CPU phản ánh tải | Không thấy DB wait bottleneck |
| In-flight requests per pod | Request handling capacity có thể đo | Phải xem latency, protocol mix |
| Busy worker ratio | Servlet sync workload | Shared Executor/virtual thread semantics |
| Request queue/pending | Có hàng đợi hữu hạn và metric tin cậy | Queue tăng có thể báo overload đã diễn ra |
| Response latency p95/p99 | Liên quan trực tiếp SLO | Có độ trễ/lag, phải tránh scale noise |
| WebSocket active connections | Long-lived connection workload | Không phản ánh message rate hay CPU |
| JDBC borrow wait | DB/pool saturation | Scale out đôi khi làm DB tệ hơn |

Autoscaling hiệu quả cần **startup/warm-up delay**, min/max replicas, scale-down stabilization, termination draining và cấu hình database budget. Không để HPA đẩy số pods tăng đến mức **tổng JDBC pool maxima vượt `max_connections`**.

## 38. Scale out không chữa được database bottleneck

Giả sử database xử lý an toàn khoảng 500 transaction/s, còn Tomcat nhận 900 requests/s và mỗi request cần một transaction. Nếu thêm 3 nodes:

- Tomcat có thể nhận request nhanh hơn.
- JDBC pool aggregate size tăng.
- Database vẫn xử lý tối đa ở giới hạn đã đo, hoặc chậm hơn do contention.
- Requests chờ DB nhiều hơn; p99 tăng, proxy timeout.
- Retry làm offered load lên nữa và hệ thống có thể sụp.

Khả năng khắc phục có thể là:

1. Cải thiện index/query plans và rút ngắn transaction.
2. Bỏ thao tác I/O ngoài DB khỏi transaction khi có thể.
3. Cache các reads phù hợp và kiểm soát invalidation.
4. Tách read/write workload hoặc phân vùng dữ liệu khi kiến trúc cho phép.
5. Dùng admission control/bulkheads thay vì unlimited concurrency.
6. Nâng database capacity/IOPS theo số liệu.
7. Điều chỉnh JDBC pool tổng cluster và borrow timeout.

Thử scale-out chỉ có ý nghĩa khi **bottleneck mà replicas giải quyết được** là thật.

## 39. CPU-bound và I/O-bound ảnh hưởng hiệu quả scale như thế nào?

**CPU-bound:** phần lớn thời gian CPU hoạt động, throughput mỗi node có thể tăng khi cấp thêm cores hoặc chia request sang nhiều nodes. Tuy nhiên, locks/shared state/GC vẫn có thể giới hạn parallelism.

**I/O-bound:** nhiều worker đồng thời có thể che độ trễ network nếu downstream còn headroom. Khi DB/pool hoặc remote API chạm quota, thêm workers/nodes chỉ tạo thêm người chờ.

**Mixed workload:** ví dụ 70% GET cache hit và 30% POST ghi DB, tổng throughput có thể tăng theo CPU cho reads nhưng writes vẫn bị giới hạn bởi database.

Tách metrics theo route/business operation và theo tài nguyên sử dụng để biết nên scale cái gì. Một chỉ số CPU trung bình toàn cluster có thể che một nhóm endpoint p99 rất tệ.

## 40. Kế hoạch load test một instance trước khi scale out

Thử tải trên staging với traffic mix gần production:

1. **Baseline:** một Tomcat node, số CPU/RAM, Connector/Executor, JDBC pool và DB được ghi rõ.
2. **Warm-up:** JIT, caches, class loading, connection pool và query plans ở trạng thái ổn định.
3. **Ramp:** tăng offered load theo các bậc với request mix thực tế.
4. **Steady state:** giữ đủ lâu để thấy GC/queue/SQL contention.
5. **Burst:** kiểm tra peak ngắn theo mô hình traffic.
6. **Soak:** chạy lâu hơn ở mức dưới SLO để phát hiện leak, queue growth, FD creep.
7. **Failure:** làm chậm downstream **trên môi trường được phép**, kiểm tra timeout/admission control.
8. **Recovery:** giảm tải và xác nhận p99/queue/memory hồi phục.
9. **Repeat:** thử CPU, heap, threads hoặc pool size khác **mỗi lần một thay đổi**.
10. **Report:** completed throughput, p95/p99, errors, CPU, heap, GC, busy threads, JDBC latency.

Không coi request từ load generator là “được phục vụ” nếu chỉ được gửi mà chưa hoàn thành. Phải đo **offered và completed** riêng.

## 41. Load test hai, ba, năm nodes và đo scaling efficiency

Khi đã xác định throughput bền vững của một node dưới SLO, lặp lại test với nhiều nodes và cùng database/backends.

Một số chỉ tiêu:

```text
Ideal speedup at N nodes = N
Measured speedup = throughput_N / throughput_1
Scaling efficiency = measured speedup / N
```

Ví dụ:

```text
1 node: 300 completed RPS
3 nodes: 780 completed RPS
Measured speedup = 780/300 = 2.6
Efficiency = 2.6/3 ≈ 86.7%
```

**86,7% không tự động là tốt hay xấu**: phải kiểm tra SLO, DB CPU, cache contention và không chỉ throughput. Nếu với 5 nodes chỉ tăng lên 800 RPS, khả năng dependency chung đã gần bão hòa.

Test còn phải đo **N-1** sau khi mất một node tại peak, và cân đối headroom khi rolling deployment.

## 42. Kịch bản failure test/chaos có kiểm soát

Trên một cụm staging hoặc canary được phép:

1. Xác minh tất cả Tomcat nodes healthy và có metrics per-node.
2. Tạo traffic mix hợp lệ, dưới ngưỡng an toàn đã đo.
3. Rút một node khỏi LB bằng cơ chế maintenance/readiness.
4. Quan sát latency/error của requests mới và requests đang xử lý trên node bị rút.
5. Kiểm tra node còn lại tăng lưu lượng mà **không vượt SLO**.
6. Ngừng một Tomcat process theo kịch bản **graceful stop**, ghi số request hoàn tất/failed.
7. Thử crash một node **chỉ trên staging**, xác nhận LB phát hiện, retry policy và session behavior.
8. Kiểm thử reconnect WebSocket nếu ứng dụng sử dụng.
9. Đánh giá callback login, cart/session, file upload và POST idempotency.
10. Đưa node trở lại, quan sát warm-up, rebalancing và không tạo connection storm.

Không thực hiện kill/delay trên production hoặc database dùng chung nếu chưa có quyền, cửa sổ, ngưỡng dừng và kế hoạch khôi phục phù hợp.

## 43. Ví dụ Kubernetes: resources và probes

Nếu chạy Tomcat trong Kubernetes, mẫu Deployment **rút gọn** dưới đây chỉ minh họa ý tưởng, cần thay image/namespace/health endpoints và policy bảo mật:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.internal.example/orders:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1536Mi"
          readinessProbe:
            httpGet:
              path: /orders/internal/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /orders/internal/live
              port: 8080
            periodSeconds: 15
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /orders/internal/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
```

Giải thích:

- `replicas=3` là mục tiêu ban đầu, không bảo đảm pods nằm trên ba failure domains; cần topology spread/anti-affinity nếu yêu cầu.
- `maxSurge=1` có thể tạm có thêm một pod, kéo theo một JDBC pool mới; tính DB capacity.
- `maxUnavailable=0` giới hạn số pod unavailable trong rolling update theo strategy, không bảo đảm zero failed requests nếu drain/health sai.
- Memory limit phải lớn hơn JVM heap cap cộng các vùng native; `-Xmx` không nên bằng trọn 1536 MiB.
- Probe paths phải tồn tại thật và có semantics đúng; ví dụ giả định ứng dụng expose endpoints dưới Context `/orders`.
- `terminationGracePeriodSeconds=60` không tự làm Tomcat drain đủ 60 giây; lifecycle/startup/shutdown và ingress propagation phải được kiểm tra.

Kubernetes có thể scale và reschedule pods, nhưng **vòng đời state, JDBC, WebSocket và DB transaction** vẫn cần thiết kế trong ứng dụng.

## 44. Bổ sung PodDisruptionBudget và topology spread

Khi cần tránh quá nhiều pods bị rút cùng lúc trong maintenance, có thể cân nhắc **PodDisruptionBudget**:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-tomcat-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-tomcat
```

PDB chủ yếu ảnh hưởng tới **voluntary disruptions qua cơ chế eviction được hỗ trợ**; không chống node crash, toàn zone outage hoặc mọi cách xóa/rollout. `minAvailable: 2` chỉ có ý nghĩa khi biết workload cần ít nhất hai pods và capacity của chúng đáp ứng SLO.

Để tránh cả ba pods chạy trên cùng node, cần dùng **topologySpreadConstraints**, anti-affinity hoặc scheduler policy phù hợp. Phải kiểm tra node pools/zones thực sự đủ capacity, nếu không constraints chặt quá có thể làm pods không được schedule.

Không coi PDB là thay thế cho load balancer health, readiness hoặc N-1 capacity.

## 45. Một HPA có thể làm hại hệ thống nếu dùng sai metric

Ví dụ tình huống:

- Tomcat request p99 tăng do DB lock.
- JVM CPU mỗi pod chỉ 25% vì workers đang chờ DB.
- Autoscaler theo CPU **không scale**, dù người dùng gặp timeout.

Nếu autoscaler theo HTTP in-flight tăng replicas:

- Thêm Tomcat nodes và JDBC pools.
- Database nhận thêm cạnh tranh, lock chờ nặng hơn.
- Retry tạo thêm traffic, gây sụp dây chuyền.

Vì vậy:

1. Xác định bottleneck có thể giải quyết bằng replicas không.
2. Đặt min/max pods và scale-up/down policies có giới hạn.
3. Theo dõi aggregate DB connection budget theo số replicas tối đa.
4. Dùng application SLO, queue lengths và DB wait như **tín hiệu chẩn đoán**, không chỉ một trigger mù.
5. Có admission control để bảo vệ node trong khi autoscaler chưa kịp tạo capacity.
6. Đo startup/readiness delay của pods mới trước khi coi là thêm capacity.
7. Thiết kế graceful scale-in với session/long-lived connections.

Autoscaling là công cụ thích nghi tải **trong một vùng năng lực đã biết**, không phải biện pháp chữa mọi nút nghẽn.

## 46. Quan sát per-node và toàn cụm

Những metric nên thu đồng thời:

| Nhóm | Per-node / per-Context | Cluster / shared resources |
|---|---|---|
| HTTP | Completed RPS, 4xx/5xx, p95/p99 | Offered/completed RPS, overall SLO |
| Threads | Busy/max, Executor queue | Saturation distribution |
| Connections | Open H1/H2/WS, keep-alive | LB backend connections, connect errors |
| JVM | Heap after GC, GC pause, RSS, native | Restarts/OOM by node |
| Sessions | ActiveSessions/Manager, session bytes | Failover/session continuity |
| JDBC | Active/idle/pending, borrow p99 | Aggregate possible DB connections |
| Database | Errors và query latency của app | DB CPU/IOPS/locks/max_connections |
| Routing | Ready/not-ready, per-node backend errors | Healthy backend count, drain events |
| Deployment | WAR version, warm-up status | Old/new versions, rollout progress |
| Availability | Liveness/readiness/status | Error budget, N-1 capacity/headroom |

Các JMX MBeans hữu ích: `Catalina:type=ThreadPool,*`, `Catalina:type=Executor,*`, `Catalina:type=GlobalRequestProcessor,*`, `Catalina:type=Manager,*` và JVM Memory/GC. Khi dùng shared Executor, phải theo dõi **đúng Executor**, không giả định tất cả worker nằm dưới Connector MBean.

Không scrape metrics qua một LB chọn backend ngẫu nhiên: time series sẽ trộn các JVM, counter reset và tình trạng node khác nhau. Thu từng instance rồi tổng hợp tại backend giám sát.

## 47. Alert phải phản ánh HA và capacity thật

Một số tín hiệu:

- **Healthy/ready backends dưới số lượng N-1 kế hoạch** trong khoảng thời gian đáng kể.
- Còn healthy nodes nhưng tải per-node tăng vượt mức bền vững.
- p95/p99 latency hoặc error budget burn tăng theo cụm.
- Tomcat busy workers và Executor queue tăng đồng thời.
- JDBC pool active=max và waiters/borrow p99 tăng.
- DB max_connections, CPU, locks hoặc replica lag vượt giới hạn.
- CrashLoop/OOMKilled/restart bất thường.
- WebSocket reconnect rate tăng sau node removal.
- Session lookup failures hoặc logout bất thường sau rebalancing.
- Rollout kéo dài do pods mới không ready hoặc thiếu scheduling capacity.

Không chỉ alert “replicas < desired”: đôi khi desired có đủ nhưng ba pods vẫn cùng failure domain, hoặc DB shared đã bão hòa. SLO hữu ích nhất nằm ở **trải nghiệm request và khả năng chịu lỗi**, kết hợp metrics tài nguyên.

## 48. Bảng troubleshooting scale up/scale out

| Triệu chứng | Nút nghẽn/thiếu sót có thể | Kiểm tra |
|---|---|---|
| Tăng CPU một node nhưng RPS không tăng | DB lock, network, serialized bottleneck | CPU profile, SQL wait, p99 |
| Tăng `maxThreads` nhưng request chậm hơn | Nhiều workers chờ DB, contention | Busy threads, JDBC wait, DB locks |
| Thêm Tomcat nodes nhưng tổng RPS đứng yên | Database/cache/downstream shared bottleneck | Aggregate DB/query/connection telemetry |
| Node mới ready nhưng hầu như không có traffic | Sticky sessions, WS/connection reuse | LB routing, active connections |
| Người dùng logout ngẫu nhiên sau scale-out | Session local không được replicate/share | LB affinity, Manager, session storage |
| WebSocket đứt khi rolling deploy | Kết nối gắn node bị rút, thiếu reconnect | Connection drain, client reconnect policy |
| Pod OOM sau scale up heap | Không đủ native memory trong cgroup | RSS, Metaspace, direct, thread stacks |
| DB báo too many connections sau scale-out | Tổng JDBC pool maxima tăng | Pods/versions × pool max |
| Node rút nhưng vẫn nhận request | Readiness propagation/drain/keepalive | Ingress routes, logs, in-flight |
| PDB có nhưng zone lỗi vẫn mất app | PDB không ngăn involuntary disruption | Failure domain, multi-zone placement |
| Scale-out tạo duplicate jobs | Scheduler chạy trên mọi replica | Job leader/lock/queue, app logs |
| 503/504 khi burst dù node CPU thấp | Proxy backlog, Executor queue, DB wait | Offered/completed, timeout chain |
| Node A quá tải, B rảnh | Sticky/hot sessions, uneven placement | Per-node p99, CPU, connection count |
| HPA tăng pods nhưng latency tăng | Bottleneck ở shared DB, scale storm | DB locks/connections, autoscaling history |
| Rollout tạo lỗi ở chỉ một version | Schema/session incompatibility | Build ID, database migrations, session format |

Điều tra từ **client → proxy → Tomcat → JVM → JDBC/DB → downstream** theo cùng request correlation ID và thời gian. Không thay nhiều thông số/kiến trúc cùng lúc khi chưa xác định nguyên nhân.

## 49. Bài lab 1: scale up một Tomcat instance

Thực hiện trên staging riêng, không tác động dịch vụ thật:

1. Chuẩn bị Tomcat + WAR test có một GET CPU-light và một endpoint đọc DB test.
2. Thu baseline 1 node với CPU/RAM, `-Xmx`, `maxThreads`, JDBC pool max.
3. Warm-up và tăng tải có kiểm soát, ghi completed RPS, p95/p99, errors, CPU, heap/GC, DB wait.
4. Đặt traffic mix cố định rồi tăng vCPU hoặc CPU quota **một bước**.
5. Chạy lại test, kiểm tra CPU-bound endpoint có tăng throughput thật không.
6. Thử tăng heap nếu có bằng chứng GC pressure; không tăng chỉ vì RAM còn trống.
7. Thử worker limit khi biết downstream còn capacity.
8. Tính hiệu quả throughput/chi phí và điểm mà tăng tài nguyên không giúp thêm.
9. Kiểm tra failover: một node vẫn là single point of failure.
10. Ghi bảng so sánh và hoàn nguyên cấu hình lab.

**Không** áp kết quả benchmark `/health` cho nghiệp vụ có transaction nặng.

## 50. Bài lab 2: scale out và đo hiệu quả cụm

1. Dựng một load balancer staging và 1 Tomcat node với cùng WAR/config.
2. Đo completed throughput dưới SLO ở traffic mix đã định.
3. Thêm node thứ hai ở host/container khác, kiểm tra readiness và backend routing.
4. Lặp lại test với 2, 3 nodes, giữ cùng DB và cấu hình node.
5. Tính scaling efficiency = throughput_N / (N × throughput_1).
6. Đo DB CPU/IOPS/locks, aggregate pool connections và session behavior.
7. So per-node RPS/latency để phát hiện phân bố không đều.
8. Kiểm tra GC/memory overhead nhân theo số JVM.
9. Thử rút một node ở mức tải dưới N-1 capacity và quan sát SLO.
10. Kết luận giới hạn hiện tại nằm ở Tomcat hay dependency chung.

Khi test, tránh dùng synthetic endpoint chỉ trả 200 mà không chạm DB nếu nghiệp vụ thực sự phụ thuộc DB.

## 51. Bài lab 3: session affinity và node failure

1. Tạo WAR staging dùng `HttpSession` lưu một counter thử nghiệm nhỏ.
2. Đặt hai Tomcat nodes sau LB **không bật sticky** và chưa bật replication.
3. Gửi nhiều request từ cùng browser, quan sát counter có thể khác nhau giữa nodes.
4. Bật sticky routing, kiểm tra counter ổn hơn khi các request tới cùng node.
5. Dừng node giữ session, quan sát session continuity/failure.
6. Thử một cơ chế đã thiết kế: Tomcat session replication hoặc external session adapter.
7. Kiểm tra các session attributes có serialization/compatibility đúng.
8. Lặp lại failover, kiểm tra login/cart/callback flow theo application contract.
9. Thử parallel WAR versions để phát hiện session schema incompatibility.
10. Dọn resources và lập bảng ưu/nhược của từng chiến lược.

Sticky sessions giúp routing ổn định nhưng **không tự làm session bền vững sau node crash**.

## 52. Bài lab 4: draining và graceful rollout

1. Dựng 3 Tomcat nodes staging, có readiness endpoint thật.
2. Tạo request sync ngắn, request chậm có kiểm soát và WebSocket test clients nếu có.
3. Ghi active connections, in-flight requests, errors, build ID từng node.
4. Đặt một node `not ready`/maintenance, đợi LB ngừng phân phối request mới.
5. Theo dõi requests đã vào node và thời gian chúng kết thúc.
6. Cho client WebSocket nhận tín hiệu maintenance/reconnect nếu protocol hỗ trợ.
7. Gửi stop signal theo lifecycle app, chờ graceful window hữu hạn.
8. Xác nhận 2 nodes còn lại giữ p95/p99 và error dưới SLO.
9. Đưa node mới vào và xem warm-up/rebalancing.
10. Thử rollback nếu node mới không ready, bảo đảm no duplicate background jobs.

Nếu thử crash không graceful, chỉ làm trên staging được cho phép với dữ liệu giả và quy trình khôi phục.

## 53. Runbook triển khai scale-out production

1. **Inventory:** Tomcat/JDK/proxy versions, Connector/Executor, WARs, JDBC pools, session strategy, backend dependencies.
2. **Capacity baseline:** đo một node và cả cụm: completed RPS, p95/p99, errors, CPU, heap, memory/FD và DB.
3. **Failure model:** chọn N-1, multi-zone hoặc kịch bản cần chịu; ghi SLO/RTO/RPO liên quan.
4. **Architectural readiness:** externalize state/files/jobs khi cần, idempotency và compatible database schema.
5. **LB controls:** health/readiness, timeout, retry budget, trusted proxy headers, backend routing.
6. **Connection budget:** tính tổng JDBC max ở trạng thái replicas tối đa và old/new rollout.
7. **Staging:** load test 1→N, session failover, WebSocket reconnect, graceful drain, DB slowness.
8. **Canary rollout:** thêm một node/version, xác nhận health và SLO trước khi mở rộng.
9. **Scale-out:** thêm nodes từng bước, theo dõi shared resources và saturation.
10. **Graceful scale-in:** rút traffic, chờ drain, cleanup JDBC/schedulers/Context rồi stop.
11. **Observability:** per-node JMX, app/proxy metrics, tracing, logs và DB telemetry.
12. **Rollback:** giữ cấu hình/artefact trước, version compatibility và cách đưa node cũ trở lại.
13. **Post-change review:** cập nhật capacity model, failure runbook và min replicas theo số liệu thực.

Không coi việc chỉnh `replicas` hoặc `maxThreads` là đã hoàn thành HA khi chưa test node failure và ứng dụng stateful.

## 54. Checklist production

- [ ] Đã xác định instance = JVM/Context theo kiến trúc thực, không nhầm WAR với node.
- [ ] Có mục tiêu throughput, latency/error SLO và failure model rõ ràng.
- [ ] Đã đo giới hạn từng node: CPU, heap/native, GC, threads, FD, connections, DB wait.
- [ ] `maxThreads`/Executor/`maxConnections`/`acceptCount` phù hợp với protocol mix và load test.
- [ ] Scale up dựa trên bottleneck; không tăng heap/threads theo cảm tính.
- [ ] Scale out dựa trên tính độc lập của requests/state và downstream headroom.
- [ ] Có load balancer/proxy HA, healthy backend detection và readiness đúng nghĩa.
- [ ] Đã test N-1 hoặc mất failure domain theo SLO, có capacity dự phòng.
- [ ] Tính aggregate JDBC pool max ở cả trạng thái rollout/parallel deployment.
- [ ] Session strategy được chọn rõ: stateless, sticky, replication hoặc external store.
- [ ] Không tin sticky session bảo vệ state khi node crash.
- [ ] Session attributes nhỏ/serializable/compatible nếu dùng replication.
- [ ] WebSocket/SSE/long-poll clients có reconnect/resubscribe/backoff.
- [ ] Files, scheduled jobs, cache và logs không phụ thuộc duy nhất một node.
- [ ] POST side effects có idempotency/reconciliation khi proxy/client retry.
- [ ] Có health/liveness/readiness/startup probe đúng semantics, không tạo restart storm.
- [ ] Có graceful drain trước scale-in/redeploy và termination deadline đo thực.
- [ ] CPU/replica autoscaling có max budget tương thích database và shared services.
- [ ] Có per-node metrics/trace, không scrape JMX qua LB ngẫu nhiên.
- [ ] Đã chạy load/burst/soak/failover tests trên staging và có ngưỡng dừng.
- [ ] Có anti-affinity/topology spread hoặc phân tán fault domains nếu SLA yêu cầu.
- [ ] Có canary, rollback và database/session schema tương thích old/new WAR versions.
- [ ] Không công bố capacity cluster bằng phép nhân node count mà không đo shared bottleneck.

## 55. Câu hỏi tự kiểm tra

1. Scale up và scale out khác nhau về thao tác, chi phí vận hành và failure domain như thế nào?
2. Vì sao một Tomcat instance rất lớn vẫn không đạt high availability?
3. Hai Tomcat JVM trên một VM có chịu được host failure không?
4. Những tài nguyên nào thường giới hạn một Tomcat instance trước khi hết heap?
5. `maxThreads`, `maxConnections` và `acceptCount` thuộc những giới hạn khác nhau nào?
6. Với shared Executor, vì sao không thể coi maxThreads của mỗi Connector là worker capacity riêng?
7. HTTP keep-alive, HTTP/2 và WebSocket làm số connections khác số requests như thế nào?
8. Nếu một node xử lý 300 RPS bền vững, 5 nodes có N-1 capacity lý tưởng bao nhiêu?
9. Vì sao N-1 capacity lý tưởng có thể không đạt được khi database bão hòa?
10. Nếu hai WAR versions cùng chạy, tổng JDBC connections và Metaspace thay đổi ra sao?
11. Readiness, liveness và startup probe nên trả lời những câu hỏi khác nhau nào?
12. Vì sao liveness phụ thuộc hoàn toàn vào DB có thể tạo restart storm?
13. Đặt node not ready có đồng nghĩa toàn bộ keep-alive/WS connections biến mất không?
14. Vì sao sticky session không đủ để giữ login khi node chứa session bị crash?
15. Tomcat `DeltaManager`/`BackupManager` giải quyết loại state nào và có hạn chế gì?
16. Vì sao WebSocket session không được chuyển sống sang node khác bằng HTTP session replication?
17. Những giả định local filesystem/background scheduler nào khiến app khó scale out?
18. Một POST đã commit nhưng response mất phải được xử lý retry như thế nào?
19. Vì sao HPA tăng replicas có thể làm DB chậm hơn?
20. Khi nào nên scale up trước, khi nào scale out trước?
21. Làm sao đo scaling efficiency thay vì chỉ nhân RPS một node với node count?
22. Khi một availability zone lỗi, N-1 tính theo node có đủ không?
23. Kịch bản load/failure test nào cần được hoàn thành trước khi gọi cụm là HA?
24. Những metric nào giúp biết load balancer chia tải không đều giữa các nodes?
25. Tại sao một PodDisruptionBudget không ngăn mọi dạng node/zone failure?

## 56. Kết luận

**Scale up** giúp tăng năng lực của một Tomcat JVM trong giới hạn CPU, RAM, GC, threads, connections, FD và dependencies; **scale out** phân phối workload sang nhiều instances và có thể cải thiện availability khi node bị lỗi. Nhưng **nhiều Tomcat nodes không tự tạo một hệ thống highly available**: load balancer, database, session state, file storage, background jobs, retry semantics và failure domains phải được thiết kế đồng bộ.

Hướng đi thực tế là **đo capacity một node với traffic mix thật**, tìm bottleneck, xây **N-1 capacity và headroom** ở toàn chuỗi, quản lý state để request có thể đi đến node khỏe khác, rồi thử failure/drain/rolling deployment trước production. Sticky sessions, session replication, external session store và stateless design có trade-offs khác nhau; WebSocket và các kết nối lâu sống cần cơ chế reconnect riêng. Autoscaling phải tôn trọng giới hạn database và startup/drain latency thay vì chỉ tăng replica count.

Mục tiêu cuối là một cụm Tomcat **đáp ứng SLO cả khi tải tăng và khi một thành phần được bảo trì hoặc hỏng**, đồng thời có telemetry, runbook và khả năng rollback rõ ràng — không chỉ một cụm “có nhiều server”.

