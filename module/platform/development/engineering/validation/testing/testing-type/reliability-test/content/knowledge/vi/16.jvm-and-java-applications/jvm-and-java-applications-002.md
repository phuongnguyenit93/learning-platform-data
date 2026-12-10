# GC pause kéo dài và ảnh hưởng đến timeout hoặc heartbeat

*Chương: JVM và ứng dụng Java*

Một ứng dụng Java có thể ngừng phản hồi trong một khoảng thời gian dù process vẫn còn sống. Một nguyên nhân cần kiểm thử là garbage collection (GC) pause: JVM tạm dừng một phần hoặc toàn bộ application thread để thực hiện công việc quản lý heap, đồng bộ trạng thái hoặc xử lý tại safepoint. Trong khoảng dừng đó, request đang xử lý không trả response, scheduler không chạy đúng thời điểm, heartbeat không được gửi và thread quản lý lease có thể không gia hạn kịp.

Hệ quả có thể lan ra ngoài JVM. Load balancer đánh dấu instance unhealthy, service mesh reset kết nối, client timeout rồi retry, cluster coordinator loại node khỏi membership, queue consumer mất quyền sở hữu message hoặc distributed lock hết lease. Khi JVM hoạt động trở lại, nhiều request retry có thể dồn về cùng lúc, làm tăng tải và tạo một đợt suy giảm thứ hai. Một pause đơn lẻ vì vậy có thể biến thành failure cascade nếu timeout, heartbeat, retry và recovery không được thiết kế phù hợp.

Bài học này hướng dẫn cách mô hình hóa GC pause kéo dài, đo ảnh hưởng đến timeout/heartbeat, thiết kế fault injection và xác minh hệ thống phục hồi. Trọng tâm là phân biệt thời gian JVM tạm dừng với thời gian request thực sự chậm, nhận biết failure detector phản ứng ra sao, kiểm tra tính an toàn của retry và lease, đồng thời đối chiếu kết quả với SLI/SLO của dịch vụ VALIDATION_TESTING_TYPE_RELIABILITY_TEST.

## 1. GC pause là gì và vì sao ảnh hưởng đến ứng dụng

Garbage collection thu hồi vùng nhớ heap không còn được chương trình sử dụng. Tùy collector và giai đoạn thu gom, JVM có thể cần dừng application thread để quan sát hoặc di chuyển object, cập nhật reference, thay đổi vùng heap hoặc đạt một trạng thái đồng bộ an toàn.

Một số công việc GC chạy đồng thời với application thread; một số giai đoạn vẫn cần stop-the-world (STW). STW pause là khoảng thời gian application thread bị dừng tại safepoint. Khi các thread liên quan bị dừng, code Java không tiếp tục xử lý request, gửi heartbeat hoặc thực hiện callback cho đến khi JVM cho phép tiếp tục.

Không phải mọi GC đều tạo cùng một kiểu pause. Thời lượng phụ thuộc collector, heap size, allocation rate, live-set size, object graph, fragmentation, CPU, memory bandwidth, cấu hình JVM và tải của máy. Một ứng dụng có thể có nhiều pause ngắn nhưng vẫn đạt SLO; một pause hiếm nhưng kéo dài có thể gây timeout cho nhiều request cùng lúc.

### 1.1. GC pause và thời gian process sống

Process có thể vẫn tồn tại, socket có thể chưa đóng và operating system vẫn thấy JVM đang chạy, nhưng application thread không tiến triển. Health check thực hiện bên trong JVM cũng có thể không trả lời trong thời gian pause. Từ góc nhìn bên ngoài, instance có thể giống như bị treo.

Phân biệt ba trạng thái:
- **Process alive:** operating system chưa thấy process kết thúc.
- **Application progressing:** thread và request vẫn được scheduler xử lý.
- **Service ready:** instance đáp ứng được các probe và operation cần thiết trong giới hạn latency.

Liveness chỉ phản ánh process hoặc runtime còn hoạt động theo định nghĩa của probe. Readiness cần phản ánh khả năng phục vụ workload. Một GC pause ngắn không nhất thiết là process chết; nhưng nếu readiness hoặc heartbeat timeout quá ngắn, hệ thống có thể loại một instance vẫn có khả năng phục hồi.

### 1.2. Stop-the-world và concurrent work

Collector hiện đại thường kết hợp các giai đoạn STW với công việc concurrent hoặc parallel. Ví dụ, G1 có các evacuation pause STW và các giai đoạn concurrent marking; ZGC và Shenandoah hướng đến pause ngắn bằng cách chuyển nhiều công việc sang concurrent phase, nhưng vẫn có các điểm đồng bộ/pause và vẫn chịu giới hạn CPU, memory, allocation cùng safepoint.

Không được kết luận rằng một collector là không pause. Cần đo pause thực tế trên đúng JDK, collector, cấu hình heap, container limit và workload đang chạy.

### 1.3. Full GC và allocation pressure

Allocation rate cao, heap không đủ headroom hoặc live set tăng có thể làm GC chạy thường xuyên hơn. Khi collector không thu hồi đủ nhanh, JVM có thể thực hiện chu kỳ thu gom nặng hơn hoặc Full GC. Full GC thường đáng chú ý vì có thể kéo dài và làm tăng tail latency, nhưng phải đọc log cụ thể thay vì giả định mọi Full GC đều có cùng thời lượng hoặc semantics.

OOM là một failure mode khác: process có thể kết thúc sau khi GC không giải phóng đủ heap. Test cần phân biệt pause dài nhưng JVM tiếp tục hoạt động với OOM/restart thực sự.

## 2. Chuỗi tác động từ GC pause đến timeout và heartbeat

Một GC pause không chỉ ảnh hưởng request đang chạy trong JVM. Nó có thể làm trễ mọi hoạt động cần application thread, timer callback hoặc scheduler.

~~~mermaid
flowchart TD
    A[Allocation pressure hoặc heap pressure] --> B[GC phase / safepoint]
    B --> C[Application threads tạm dừng]
    C --> D[Request và callback không tiến triển]
    C --> E[Heartbeat hoặc lease renewal bị trễ]
    D --> F[Client / gateway timeout]
    E --> G[Failure detector nghi node mất kết nối]
    F --> H[Retry và reconnect tăng]
    G --> I[Instance bị loại hoặc partition thay đổi]
    H --> J[Traffic dồn sang instance còn lại]
    I --> J
    J --> K[CPU, queue và allocation pressure tăng]
    K --> A
    J --> L[Kiểm tra recovery và data invariants]
~~~

Vòng lặp này có thể tạo hiệu ứng khuếch đại:
1. GC pause làm một nhóm request chậm.
2. Client timeout trước khi server xử lý xong.
3. Client retry làm số request tăng.
4. Gateway hoặc cluster đánh dấu instance unhealthy.
5. Traffic chuyển sang các instance còn lại.
6. Instance còn lại chịu tải lớn hơn, allocation rate tăng và GC cũng nặng hơn.
7. Queue backlog và retry tiếp tục tăng.

Bài test phải đo cả nguyên nhân ban đầu và hiệu ứng dây chuyền. Chỉ xem GC log sẽ bỏ sót việc cluster đã loại node; chỉ xem HTTP 5xx sẽ không chỉ ra pause là nguyên nhân.

## 3. Các loại timeout cần phân biệt

Timeout thường tồn tại ở nhiều lớp. Mỗi timeout đo một đoạn khác nhau và có thể bị kích hoạt bởi cùng một GC pause.

| Lớp | Ví dụ | Hậu quả khi pause vượt ngưỡng |
|---|---|---|
| Client | HTTP/gRPC request deadline | Caller ngừng chờ và có thể retry |
| Gateway/load balancer | Upstream response timeout | Request bị đóng hoặc upstream bị đánh dấu lỗi |
| Service mesh/proxy | Idle/request timeout | Connection reset hoặc retry theo policy |
| Application | Future, scheduler hoặc transaction timeout | Task bị hủy hoặc báo timeout |
| Database | Statement/transaction timeout | Query hoặc transaction bị hủy |
| Queue consumer | Poll interval, session timeout, visibility timeout | Consumer mất ownership hoặc message được giao lại |
| Cluster membership | Heartbeat/session timeout | Node bị nghi ngờ hoặc loại khỏi membership |
| Distributed lock | Lease TTL | Quyền sở hữu hết hạn |
| Orchestrator | Liveness/readiness probe timeout | Container restart hoặc bị loại khỏi endpoint |

Không giả định timeout của các lớp có cùng ý nghĩa. Ví dụ, HTTP client timeout có thể chỉ dừng việc chờ response ở client; nó không đảm bảo server đã hủy transaction. Queue visibility timeout có thể khiến message được giao cho worker khác dù worker cũ vẫn tiếp tục sau khi GC kết thúc.

### 3.1. Timeout budget xuyên suốt request

Một request có thể đi qua gateway, application, database và dependency. Cần xác định tổng deadline và phần thời gian dành cho từng bước. Timeout ở lớp ngoài thường phải tương thích với timeout bên trong và thời gian xử lý tối đa được cam kết.

Ví dụ minh họa:
- Client deadline: 2,5 giây.
- Gateway timeout: 2,2 giây.
- Application operation deadline: 2,0 giây.
- Database statement timeout: 1,2 giây.
- Dependency call timeout: 800 ms.

Đây chỉ là ví dụ về quan hệ ngân sách; không phải cấu hình khuyến nghị chung. Nếu GC pause chiếm 1,8 giây, phần thời gian còn lại cho request rất ít. Nếu mọi lớp timeout cùng đặt 1 giây, nhiều thành phần có thể đồng loạt kết luận lỗi và tạo retry.

Đo deadline theo monotonic clock trong process để tránh thay đổi wall clock làm sai duration. Khi truyền deadline qua service boundary, chuyển thành remaining budget phù hợp với protocol; không reset deadline tổng ở mỗi hop.

### 3.2. Timeout không đồng nghĩa với cancellation

Khi caller timeout, server có thể chưa nhận request, đang chờ worker, đang chạy code, đã commit database nhưng chưa gửi response, đã gửi side effect ra dependency hoặc đã hoàn tất nhưng response bị mất.

Do đó, timeout không tự chứng minh operation đã dừng. Với thao tác ghi, dùng operation ID/idempotency key, status query, transaction marker và reconciliation. Khi request tiếp tục sau GC pause, nó cần kiểm tra cancellation/deadline và tránh tạo tác dụng phụ lần hai.

## 4. Heartbeat, lease và failure detector

Heartbeat thường được gửi theo chu kỳ để báo rằng process hoặc node còn hoạt động. Failure detector xem node là nghi ngờ hoặc mất kết nối khi không nhận heartbeat trong một khoảng thời gian. GC pause có thể khiến heartbeat bị bỏ lỡ dù process chưa chết.

### 4.1. Heartbeat interval và timeout

Giả sử heartbeat được gửi mỗi 1 giây và coordinator loại node sau 5 giây không nhận heartbeat. Một pause 6 giây có thể khiến node bị đánh dấu unreachable. Tuy nhiên, chỉ biết interval và timeout chưa đủ: cần tính network delay, scheduler delay, queueing, coordinator load, packet loss và jitter.

Failure detector nên có ngưỡng phù hợp với latency distribution của môi trường. Ngưỡng quá ngắn gây false positive khi có pause hoặc network jitter; ngưỡng quá dài làm phát hiện node chết chậm và kéo dài recovery.

### 4.2. Lease renewal

Một worker có thể giữ lease trong 30 giây và gia hạn mỗi 10 giây. Nếu JVM pause dài hơn thời gian còn lại của lease, worker khác có thể được cấp lease mới. Khi worker cũ tiếp tục, cả hai có thể nghĩ mình đang sở hữu cùng một công việc nếu storage không fencing stale owner.

Lease TTL phải được xem cùng GC pause distribution, scheduling delay, network delay và thời gian gia hạn. Fencing token/epoch tăng đơn điệu giúp storage từ chối write của owner cũ sau khi quyền sở hữu đã chuyển.

### 4.3. Heartbeat chạy trong JVM hay ngoài JVM

Heartbeat chạy bằng Java scheduler, application thread hoặc event loop trong cùng JVM có thể bị pause. Một sidecar hoặc agent bên ngoài JVM có thể tiếp tục báo process tồn tại, nhưng điều đó không chứng minh application thread đang phục vụ request. Cần xác định heartbeat đang đo process liveness, application progress hay readiness.

Không thay heartbeat ứng dụng bằng tín hiệu process còn sống nếu mục tiêu thực sự là biết service có thể xử lý công việc.

### 4.4. Failure detector và membership change

Khi node bị loại, cluster có thể rebalance partition, reassign queue, elect leader hoặc chạy failover. Nếu node chỉ pause rồi quay lại, cluster cần xử lý stale membership và fencing. Kiểm tra quá trình node rejoin, catch-up, partition assignment và việc tránh hai owner cùng commit.

## 5. Tác động lên queue và message processing

GC pause trong consumer có thể vượt poll interval, session timeout hoặc visibility timeout. Broker có thể xem consumer đã mất, giao partition/message cho consumer khác và bắt đầu redelivery.

Các trường hợp cần kiểm thử:
- Consumer đã nhận message nhưng pause trước khi xử lý.
- Consumer đã ghi database nhưng pause trước khi ACK.
- Visibility timeout hết hạn trong lúc consumer cũ vẫn còn xử lý.
- Consumer mới nhận cùng message trong khi consumer cũ tiếp tục.
- Consumer cũ thức dậy và gửi ACK hoặc commit offset sau owner mới.

Dùng idempotent consumer, inbox/dedup record, transaction boundary rõ ràng và fencing/epoch khi cần. Xác minh mỗi message chỉ tạo tác dụng phụ theo đúng delivery semantics. Với hệ thống at-least-once, duplicate delivery có thể hợp lệ; duplicate business effect ngoài contract mới là lỗi.

Ghi message ID, partition/offset hoặc delivery tag, consumer generation, attempt, processing start/end, commit marker, ACK time và fault ID. Không chỉ đếm số message ACK; đối chiếu business record sau khi queue drain.

## 6. Vì sao GC pause kéo dài xảy ra

GC pause có thể tăng do nhiều nguyên nhân; test nên tạo hoặc tái hiện điều kiện có thể đo được thay vì chỉ bật một cờ gây delay tùy tiện.

### 6.1. Allocation rate cao

Tạo nhiều object ngắn hạn trong parsing, serialization, mapping, logging, request context hoặc buffer có thể làm GC chạy thường xuyên. Tăng request concurrency thường làm số object sống cùng lúc tăng, đặc biệt khi request giữ payload, response hoặc context lâu.

Đo allocation rate theo thời gian và theo operation type. So sánh allocation bytes/request giữa baseline và stress profile.

### 6.2. Live set lớn

Object còn được tham chiếu không thể thu hồi. Cache không giới hạn, session, request backlog, queue in-memory hoặc collection tích lũy có thể làm live set lớn. Khi live set tăng, collector phải xử lý nhiều object hơn và heap có ít headroom hơn.

Theo dõi heap occupancy sau GC, old-generation occupancy, promotion, humongous allocation nếu collector hỗ trợ và xu hướng tăng theo thời gian.

### 6.3. Object graph phức tạp và reference processing

Nhiều object liên kết, weak/soft/phantom reference, finalization hoặc cấu trúc dữ liệu lớn có thể tăng công việc GC. Đây là vấn đề cần xác minh bằng heap dump, JFR hoặc profiling; không kết luận chỉ từ tổng heap size.

### 6.4. Heap sizing và container limit

Heap quá nhỏ có thể khiến GC chạy thường xuyên; heap quá lớn có thể làm tăng lượng dữ liệu phải quản lý và thời gian xử lý trong một số collector/giai đoạn. Container memory limit còn phải chứa metaspace, thread stack, direct buffer, code cache, native library và overhead khác. Đặt Xmx sát memory limit có thể dẫn đến container OOM dù heap chưa đạt Xmx.

Ghi lại Xms/Xmx, container memory limit, direct memory, metaspace, thread count và RSS. Không thay heap size, collector và concurrency trong cùng một experiment nếu mục tiêu là xác định tác động riêng.

### 6.5. CPU contention và safepoint delay

GC parallel work cần CPU. Khi container bị CPU throttling hoặc host có noisy neighbor, GC phase có thể kéo dài. Một số safepoint có thể mất thời gian để thread đạt trạng thái an toàn, nên thời gian từ yêu cầu safepoint đến khi pause thực sự bắt đầu cũng cần xem xét.

Đọc log safepoint và GC phase; phân biệt thời gian đạt safepoint, thời gian STW và thời gian concurrent phase. Đo CPU throttling và host contention cùng timestamp.

### 6.6. Explicit GC và diagnostic side effect

Một số ứng dụng hoặc thư viện gọi System.gc() hoặc dùng diagnostic action có thể kích hoạt collection. Heap dump, class unloading và tooling cũng có thể gây overhead. Xác định nguồn gọi qua log, JFR hoặc code/telemetry đã được phép truy cập. Không dùng explicit GC làm cách dọn sạch trong test nếu mục tiêu là mô phỏng workload tự nhiên.

## 7. Đo GC pause và tác động thực tế

### 7.1. GC log

Với JDK 9 trở lên, unified logging có thể bật bằng cấu hình tương tự:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Với một số bản JDK 8, các tùy chọn legacy thường dùng gồm:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
~~~

Tùy chọn cụ thể phụ thuộc JDK vendor và update version. Xác nhận flag bằng đúng runtime của môi trường; không copy cấu hình từ JDK khác mà chưa kiểm tra.

GC log giúp xác định loại collection, pause duration, heap before/after, region/generation behavior, allocation failure, concurrent cycle và safepoint. Giữ log rotation và dung lượng hợp lý để tránh ổ đĩa đầy.

### 7.2. JFR và runtime diagnostics

Java Flight Recorder có thể cung cấp GC pause, allocation, thread park, monitor contention, CPU sample, socket/file activity và event liên quan đến safepoint tùy phiên bản. JFR giúp nối timeline giữa pause và latency spike.

Ví dụ khởi động recording trên runtime hỗ trợ:

~~~text
jcmd <pid> JFR.start name=gc-investigation settings=profile duration=5m filename=/tmp/gc-investigation.jfr
~~~

Cú pháp và khả năng JFR phụ thuộc JDK. Một số môi trường cần cấu hình quyền hoặc attach policy. Dùng recording duration có giới hạn và kiểm tra overhead trước khi bật trong bài test tải lớn.

### 7.3. JVM và application metrics

Thu thập:
- GC pause count và pause duration theo collector/cause.
- Time spent in GC theo cửa sổ.
- Heap used/committed/max trước và sau GC.
- Old-generation occupancy sau collection.
- Allocation rate và promotion rate.
- Safepoint time và time-to-safepoint nếu có.
- Thread count, runnable/blocked/parked.
- CPU usage và throttling.
- Process RSS, direct memory và container memory.
- Request latency và timeout theo endpoint.
- Scheduler lag và heartbeat send/ack delay.

### 7.4. Correlate theo timestamp

Đồng bộ timestamp giữa JVM, gateway, client, database, broker và coordinator. Dùng monotonic duration trong mỗi process, còn wall-clock timestamp dùng để nối timeline giữa hệ thống. Ghi run ID, instance ID, JVM start ID và fault ID.

Vẽ hoặc truy vấn cùng cửa sổ GC pause interval, request p50/p95/p99, timeout/error count, heartbeat interval và missed heartbeat, queue depth/age, CPU throttling, rebalance/failover events và retry rate/downstream load.

Nếu latency tăng trước GC pause, có thể workload hoặc dependency đã gây áp lực heap; GC có thể là hệ quả chứ không phải nguyên nhân đầu tiên. Phân tích thứ tự sự kiện thay vì chỉ nhìn hai đường metric cùng tăng.

## 8. Thiết kế SLI/SLO cho pause và availability

Không nên đặt SLO chỉ dựa trên “GC pause dưới X ms” nếu người dùng quan tâm đến request completion hoặc operation correctness. GC pause là tín hiệu kỹ thuật; SLI nên phản ánh dịch vụ thực sự phục vụ ra sao.

Các SLI có thể gồm:
- Tỷ lệ request hoàn tất trong deadline.
- p95/p99 end-to-end latency theo operation class.
- Tỷ lệ timeout hoặc retry do instance không phản hồi.
- Heartbeat miss/late rate.
- Tỷ lệ false eviction hoặc unnecessary failover.
- Queue age và processing completion latency.
- Tỷ lệ message redelivery tạo duplicate business effect.
- Tỷ lệ operation có outcome xác định sau timeout.
- Thời gian phục hồi service sau pause/failover.

GC-specific indicators:
- Pause duration distribution.
- Pause frequency.
- Total STW time / observation window.
- Longest pause.
- Time-to-safepoint.
- Heap occupancy after GC.

SLO cần đặt theo workload và business contract. Ví dụ một API tương tác có deadline ngắn hơn batch job; heartbeat cho node membership có thể có ngưỡng khác heartbeat lease. Định nghĩa cửa sổ đo, mẫu số, loại request được tính và cách loại traffic test/health probe.

### 8.1. Error budget và pause budget

Nếu một phần error budget được tiêu thụ bởi request timeout trong GC pause, nhóm cần xác định tần suất và độ dài pause nào còn chấp nhận được. Không cộng tổng pause duration thành downtime nếu pause chỉ ảnh hưởng một phần request; cần đo tỷ lệ request thực sự bị ảnh hưởng.

### 8.2. Tail latency quan trọng hơn average

Một pause dài có thể tác động đến một nhóm request trong vài giây nhưng average latency của cả ngày vẫn thấp. Dùng histogram và percentile với đủ mẫu, đồng thời ghi số request bị ảnh hưởng trong mỗi pause. Đừng gộp percentile từ các cửa sổ khác nhau bằng phép lấy trung bình đơn giản.

## 9. Fault injection: tái hiện pause có kiểm soát

Fault injection phải diễn đạt đúng điều muốn kiểm tra. Có ít nhất hai cách tiếp cận khác nhau:

1. **GC-induced pause:** tạo allocation pressure hoặc heap pressure trong JVM test để collector thực sự chạy và tạo pause theo cấu hình.
2. **Application-thread pause:** tạm dừng hoặc làm chậm một nhóm thread để kiểm tra timeout/heartbeat behavior mà không giả định GC là nguyên nhân.

Hai loại fault không tương đương. Dừng process hoặc pause cả container có thể mô phỏng node unresponsive nhưng không chứng minh GC là nguyên nhân. Ghi chính xác fault type để kết luận không bị sai.

### 9.1. Tạo GC pressure trong môi trường test

Dùng workload tạo object allocation có giới hạn, payload và concurrency đã biết. Điều chỉnh duration, allocation rate và heap profile để tạo GC activity quan sát được. Có thể dùng workload harness riêng trong JVM test hoặc endpoint test-only đã được kiểm soát.

Không dùng một vòng lặp allocate vô hạn hoặc ép heap đến OOM như cách mặc định. Đặt max duration, memory guardrail và stop condition. Nếu mục tiêu là một pause dài cụ thể, ưu tiên cấu hình test có thể tái lập và xác minh pause thực tế qua GC log/JFR.

### 9.2. Pause thread có kiểm soát

Có thể dùng test hook, barrier hoặc scheduler stall để ngăn một nhóm worker/heartbeat thread tiến triển trong khoảng thời gian xác định. Dùng cách này để kiểm tra failure detector, timeout và lease behavior. Ghi rõ đây là thread stall, không phải GC pause.

Không dùng Thread.sleep ngẫu nhiên trong production path để tạo fault. Fault hook chỉ bật trong môi trường test và phải có kill switch.

### 9.3. Ma trận pause duration

Chọn các mức dựa trên timeout/heartbeat contract:
- Nhỏ hơn một heartbeat interval.
- Gần một heartbeat interval.
- Lớn hơn một interval nhưng nhỏ hơn detector timeout.
- Gần detector timeout.
- Vượt detector timeout một khoảng có kiểm soát.
- Gần lease renewal window hoặc lease TTL.
- Vượt request deadline của một số operation.

Các giá trị phải được tính từ cấu hình và mục tiêu đã xác nhận. Không dùng một con số pause tùy tiện cho mọi hệ thống.

### 9.4. Một biến mỗi experiment

Bắt đầu bằng một instance và một loại workload. Giữ nguyên request mix, heap size, replica count và timeout configuration khi thay đổi pause duration. Sau đó chạy các experiment riêng để khảo sát heap pressure, CPU throttling, concurrency hoặc network jitter.

## 10. Kịch bản kiểm thử timeout và heartbeat

### 10.1. Request timeout trong GC pause

1. Gửi request có operation ID ổn định.
2. Đảm bảo request đang chạy trên instance test.
3. Tạo GC pause có thể xác nhận trong GC log/JFR.
4. Đặt pause giao với thời gian request deadline.
5. Quan sát client/gateway timeout.
6. Khi JVM tiếp tục, xác minh request cũ có tiếp tục side effect hay đã được hủy.
7. Retry cùng idempotency key nếu policy cho phép.
8. Đối soát business effect và trạng thái operation.

Kết quả mong đợi phải phù hợp contract: caller có thể nhận timeout, nhưng không được tạo duplicate effect hoặc báo trạng thái sai khi operation gốc đã commit.

### 10.2. Heartbeat miss nhưng process còn sống

1. Ghi membership state và heartbeat baseline.
2. Kích hoạt pause trên JVM node được chọn.
3. Đo heartbeat gửi cuối cùng, missed interval và thời điểm detector đánh dấu suspect.
4. Cho JVM tiếp tục trước hoặc sau detector timeout tùy scenario.
5. Quan sát node có bị evict, partition có rebalance và request có bị route lại.
6. Xác minh node rejoin an toàn, không có hai owner cùng xử lý.
7. Đo thời gian membership ổn định trở lại.

### 10.3. Lease hết hạn trong pause

1. Worker nhận lease và ghi epoch/fencing token.
2. Worker bắt đầu operation, sau đó pause trước bước ghi hoặc gia hạn.
3. Đợi lease hết hạn và cho worker khác claim lease mới.
4. Resume worker cũ.
5. Xác minh storage từ chối write mang token cũ.
6. Xác minh worker mới có thể hoàn tất đúng một business effect.
7. Đối chiếu lease history, operation ledger và data invariant.

### 10.4. Queue consumer mất session

1. Consumer nhận message và bắt đầu xử lý.
2. Pause JVM vượt session/visibility timeout.
3. Broker reassign hoặc redeliver theo semantics.
4. Consumer mới xử lý message.
5. Resume consumer cũ.
6. Xác minh stale consumer không commit/ACK theo cách gây mất message hoặc duplicate effect.
7. Đối chiếu offset, delivery attempt và business record.

### 10.5. Retry storm sau pause

1. Chạy nhiều client với timeout và retry policy đã biết.
2. Tạo pause trên một phần instance.
3. Quan sát client timeout và retry rate.
4. Kiểm tra backoff/jitter có phân tán retry không.
5. Quan sát traffic chuyển sang instance còn lại và queue backlog.
6. Resume instance bị pause.
7. Đo thời gian hệ thống trở lại trạng thái ổn định.
8. Xác minh không có retry amplification kéo dài hoặc duplicate business effect.

## 11. Thiết kế timeout và heartbeat phù hợp

Không giải quyết mọi pause bằng cách tăng timeout thật lớn. Timeout dài có thể giảm false positive nhưng cũng kéo dài phát hiện node chết, giữ request/lease lâu và làm chậm recovery.

Thiết kế cần cân bằng:
- Pause distribution quan sát được trên runtime thực.
- Network jitter và scheduler delay.
- Request deadline theo loại operation.
- Heartbeat interval và detector timeout.
- Lease TTL và renewal cadence.
- Queue visibility/session timeout.
- Recovery time mục tiêu.
- Failure detection objective.

Có thể dùng adaptive failure detector, nhưng phải có semantics rõ và test được. Nếu timeout được tự động điều chỉnh theo latency, cần giới hạn min/max để một sự cố kéo dài không làm detector mất khả năng phát hiện lỗi thật.

### 11.1. Timeout margin

Timeout nên có margin cho pause, network và scheduling. Margin không phải một hệ số chung; tính từ phân bố quan sát và yêu cầu phát hiện lỗi. Đánh giá cả false positive và detection delay trong nhiều run.

### 11.2. Heartbeat thread và scheduler isolation

Nếu heartbeat dùng chung executor với request task, queue dài có thể làm heartbeat trễ dù không có GC pause. Nếu dùng thread riêng, GC STW vẫn có thể dừng thread đó. Tách executor giúp giảm contention thông thường nhưng không loại bỏ STW.

Kiểm tra thread priority, scheduler backlog, CPU starvation và callback duration. Không giả định một dedicated thread bảo đảm heartbeat đúng giờ.

### 11.3. Lease và fencing

Nếu quyền sở hữu có thể chuyển khi worker pause, mọi write quan trọng cần được bảo vệ bởi fencing token hoặc cơ chế tương đương ở nơi lưu trạng thái. Kiểm tra token ở điểm commit cuối cùng, không chỉ trong application memory.

### 11.4. Retry và idempotency

Retry nên dùng backoff có jitter, giới hạn attempt và deadline tổng. Với thao tác ghi, giữ idempotency key qua mọi attempt. Timeout của client không đồng nghĩa với server đã rollback; cần query trạng thái hoặc reconciliation trước khi tạo operation mới.

## 12. Phân biệt GC pause với các nguyên nhân tương tự

Một latency spike không đủ chứng minh GC là nguyên nhân. Những nguyên nhân khác có thể tạo biểu hiện tương tự:

| Dấu hiệu | Nguyên nhân có thể | Evidence cần xem |
|---|---|---|
| JVM không xử lý request, GC log có STW cùng thời điểm | GC pause | GC log, JFR, safepoint |
| JVM runnable nhưng CPU throttled | CPU quota/host contention | Container metrics, scheduler, CPU profile |
| Thread bị BLOCKED | Monitor/lock contention | Thread dump, JFR monitor events |
| Thread WAITING/PARKED lâu | Pool/condition/queue wait | Thread dump, executor metrics |
| Request chờ database | DB/network/dependency latency | Trace span, pool wait, DB metrics |
| Gateway timeout nhưng app hoàn tất muộn | Timeout mismatch hoặc response path | Gateway log, trace, client timing |
| Heartbeat trễ nhưng GC pause không có | Scheduler backlog, network jitter | Executor queue, packet/network metrics |
| Process restart và uptime reset | OOM, crash, orchestrator restart | Exit code, container events, heap/native memory |
| Safepoint time-to-reach dài | Thread không đến safepoint nhanh | Safepoint log, thread state, runtime event |

Dùng timeline có correlation ID và timestamp để xác định sự kiện nào xảy ra trước. Nếu GC pause xuất hiện sau khi queue đã tăng hoặc CPU đã bị throttling, pause có thể là một phần của chuỗi nguyên nhân.

## 13. Đọc thread dump và phân tích thread state

Thread dump tại nhiều thời điểm có thể cho thấy thread RUNNABLE nhưng không tiến triển do CPU starvation, thread BLOCKED chờ monitor, thread WAITING/TIMED_WAITING ở queue/future/condition, scheduler thread trễ hoặc backlog, request worker chờ connection pool và heartbeat thread đợi executor hoặc lock.

Một thread dump được chụp trong STW có thể bị trì hoãn hoặc chỉ lấy được sau khi JVM tiếp tục, tùy công cụ và cách thu thập. Ghi thời điểm yêu cầu dump và thời điểm dump thực sự được tạo. Kết hợp nhiều dump và JFR để tránh kết luận từ một snapshot.

Không chia sẻ thread dump công khai nếu có dữ liệu nhạy cảm trong stack, request context hoặc tên tài nguyên. Lưu evidence theo chính sách môi trường.

## 14. Recovery sau khi JVM tiếp tục

Khi pause kết thúc, ứng dụng có thể nhận một lượng công việc dồn lại: request đang chờ được tiếp tục, timer callback chạy muộn, heartbeat được gửi lại, lease renewal đến trễ, queue consumer tiếp tục poll, client retry cùng lúc, connection pool tạo lại connection, cache refresh hoặc scheduled job chạy bù.

Đây là giai đoạn recovery quan trọng. Đo thời gian từ pause end đến khi request latency trở về baseline/SLO, heartbeat cadence ổn định, membership không còn thay đổi ngoài kế hoạch, queue backlog bắt đầu giảm và drain, retry rate trở về bình thường, CPU/allocation/GC ổn định, operation ledger và business invariants được đối soát.

Nếu pause gây failover, recovery có thể dài hơn pause rất nhiều do rebalance, cache warm-up, reconnect và replay. RTO cần phản ánh thời điểm service phục vụ lại workload quan trọng, không chỉ thời điểm GC hoàn tất.

## 15. Observability: log, metric và trace

### 15.1. Log cần liên kết

Ghi run ID và fault ID, instance ID, JVM start ID và JDK/collector version, GC cause/collector phase/pause duration, safepoint requested/reached/ended nếu có, heap occupancy before/after, request/operation ID và attempt, timeout layer và configured deadline, heartbeat sequence/send/ack time và detector state, lease owner/epoch và renewal result, queue partition/offset/message ID và delivery count, rebalance/failover event, retry delay/idempotency key reference/hash và final business state/result reference.

Không log credential, raw token hoặc payload nhạy cảm.

### 15.2. Metric đề xuất

| Metric | Mục đích |
|---|---|
| jvm_gc_pause_seconds | Phân bố thời lượng GC pause |
| jvm_gc_pause_total | Tổng pause theo cửa sổ |
| jvm_gc_events_total | Số GC event theo cause/type |
| jvm_heap_used_bytes | Heap đang sử dụng |
| jvm_heap_after_gc_bytes | Heap occupancy sau GC |
| jvm_allocation_bytes_total | Allocation rate |
| jvm_safepoint_duration_seconds | Thời gian safepoint |
| jvm_safepoint_sync_seconds | Thời gian chờ thread đạt safepoint |
| jvm_cpu_throttled_seconds | CPU bị throttling |
| app_request_duration_seconds | Latency request |
| app_request_timeout_total | Request timeout |
| app_scheduler_lag_seconds | Timer/scheduler chạy trễ |
| heartbeat_send_delay_seconds | Độ trễ gửi heartbeat |
| heartbeat_missed_total | Heartbeat bị miss |
| membership_suspect_total | Node bị đánh dấu suspect |
| membership_eviction_total | Node bị loại |
| lease_renewal_late_total | Lease renewal đến trễ |
| lease_fencing_rejection_total | Write stale owner bị từ chối |
| queue_redelivery_total | Message được giao lại |
| retry_attempts_total | Retry phát sinh |
| queue_oldest_message_age_seconds | Tuổi message lâu nhất |
| business_duplicate_suppressed_total | Duplicate bị idempotency ngăn |
| service_recovery_duration_seconds | Thời gian service ổn định lại |

Không dùng request ID, message ID hoặc tenant ID có cardinality cao làm label metrics. Dùng trace/log để truy vết chi tiết.

### 15.3. Dashboard theo timeline

Một dashboard hữu ích xếp GC pause, safepoint, CPU throttling, p99 latency, timeout, heartbeat, membership, queue depth và retry trên cùng timeline. Đánh dấu fault start/end và các mốc recovery. Cần có cả service-wide view và instance-level view để phát hiện một node bị ảnh hưởng khác biệt.

## 16. Ma trận experiment và fault injection

| ID | Fault/scenario | Quan sát chính | Invariant cần giữ |
|---|---|---|---|
| GC-01 | Allocation pressure tạo pause ngắn | Pause và request latency | Không duplicate write |
| GC-02 | Pause gần request deadline | Client/gateway timeout | Operation outcome xác định |
| GC-03 | Pause vượt heartbeat interval | Missed heartbeat | Node rejoin an toàn |
| GC-04 | Pause vượt detector timeout | Suspect/eviction/rebalance | Không dual owner |
| GC-05 | Pause gần lease TTL | Renewal delay | Fencing từ chối owner cũ |
| GC-06 | Pause vượt queue session timeout | Reassignment/redelivery | Message không mất |
| GC-07 | Pause đồng thời nhiều instance | Capacity và cascading latency | SLO và data integrity |
| GC-08 | GC pressure cùng CPU throttling | Pause duration và CPU | Phân biệt hai nguyên nhân |
| GC-09 | Pause trong request đã gửi DB write | Commit outcome | Không partial/duplicate effect |
| GC-10 | Pause trước response sau commit | Client retry | Cùng idempotency key trả cùng result |
| GC-11 | Pause khi scheduler có backlog | Timer lag | Timer không chạy bù gây burst vô hạn |
| GC-12 | Pause rồi resume với retry storm | Recovery duration | Retry budget và backoff được giữ |
| GC-13 | Pause trên consumer trước ACK | Redelivery | Consumer idempotent |
| GC-14 | Pause trong membership coordinator | Cluster state | Không split brain |
| GC-15 | Pause lặp lại trong soak | GC trend và SLO | Không tích lũy backlog vô hạn |

Mỗi scenario cần có giả thuyết, baseline, fault duration, target instance, workload profile, timeout/heartbeat settings, stop condition, expected state và evidence query. Chạy một fault tại một thời điểm trước khi ghép nhiều fault.

## 17. Ví dụ thực hành: heartbeat bị trễ trong một JVM service

Giả sử một service Java có heartbeat interval 2 giây, membership timeout 8 giây, HTTP request deadline 3 giây, lease TTL 20 giây, renewal mỗi 5 giây và ba instance phục vụ cùng workload. Đây là số liệu giả định để minh họa; trước tiên xác nhận giá trị thực trong cấu hình đang chạy.

### 17.1. Giả thuyết

Một pause STW khoảng 5 giây trên một instance có thể làm trễ heartbeat và một phần request, nhưng chưa vượt membership timeout. Một pause dài hơn timeout có thể khiến coordinator đánh dấu node suspect và rebalance. Khi node tiếp tục, nó phải rejoin mà không ghi bằng lease cũ hoặc tạo duplicate operation.

### 17.2. Thiết lập

- Pin JDK, collector, heap size và container CPU/memory limit.
- Chạy workload đại diện với request mix và allocation rate được ghi.
- Ghi heartbeat sequence, membership state và lease epoch.
- Gắn operation ID/idempotency key vào request ghi.
- Thu GC log, JFR, application metrics và coordinator events.
- Đặt stop condition nếu error rate, queue age hoặc memory vượt ngưỡng.

### 17.3. Chạy và quan sát

Chạy baseline, sau đó tạo các mức pause ngắn hơn heartbeat interval, nằm giữa heartbeat interval và detector timeout, rồi vượt detector timeout. Xác minh pause thực tế bằng GC log/JFR. Với từng run, ghi GC pause start/end, heartbeat gửi cuối và heartbeat đầu sau pause, thời điểm node suspect/evicted/rejoined, request timeout và retry, lease renewal/owner/fencing epoch, queue redelivery/backlog, business effect count và final operation state.

### 17.4. Kết quả mong đợi

Nếu pause dưới detector timeout, node có thể không bị loại; request có thể timeout nhưng retry cùng key phải trả cùng kết quả hoặc trạng thái pending rõ ràng. Nếu pause vượt detector timeout, coordinator có thể failover/reassign; node cũ khi quay lại phải được fencing và rejoin đúng protocol. Không có hai worker cùng tạo side effect cho một operation.

## 18. Mẫu đặc tả GC pause experiment

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "gc-pause-timeout-heartbeat"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"

runtime:
  jdk_vendor_version: "<vendor-and-version>"
  collector: "<collector-name>"
  heap_initial: "<xms>"
  heap_max: "<xmx>"
  container_memory_limit: "<limit>"
  container_cpu_limit: "<limit>"
  gc_logging: "<configuration-reference>"
  jfr_recording: "<artifact-reference>"

workload:
  profile: "<representative-workload-reference>"
  arrival_rate: "<rate>"
  concurrency: "<count>"
  allocation_rate: "<measured-rate>"
  operation_mix: "<profile-reference>"
  operation_id_prefix: "<run-scoped-prefix>"

timeouts:
  client_deadline: "<duration>"
  gateway_timeout: "<duration>"
  application_deadline: "<duration>"
  heartbeat_interval: "<duration>"
  failure_detector_timeout: "<duration>"
  lease_ttl: "<duration>"
  lease_renewal_interval: "<duration>"
  queue_session_or_visibility_timeout: "<duration>"

fault:
  fault_id: "<unique-fault-id>"
  type: "gc-induced-pause | application-thread-stall"
  target_instance: "<instance-reference>"
  trigger: "<allocation-profile-or-test-hook>"
  target_pause_duration: "<duration>"
  observed_pause_duration: "<duration-or-unknown>"
  start_time_utc: "<timestamp>"
  end_time_utc: "<timestamp>"

expected:
  no_duplicate_business_effects: true
  stale_lease_writes_rejected: true
  heartbeat_recovery_deadline: "<duration>"
  membership_recovery_deadline: "<duration>"
  request_outcome_resolution_deadline: "<duration>"
  queue_drain_deadline: "<duration>"
  rto_target: "<duration>"

evidence:
  gc_log: "<artifact-reference>"
  jfr: "<artifact-reference>"
  application_traces: "<artifact-reference>"
  heartbeat_timeline: "<artifact-reference>"
  membership_events: "<artifact-reference>"
  lease_history: "<artifact-reference>"
  queue_metrics: "<artifact-reference>"
  business_reconciliation: "<artifact-reference>"

assessment:
  result: "pass | fail | inconclusive"
  longest_observed_pause: "<duration>"
  request_timeout_count: "<count>"
  missed_heartbeat_count: "<count>"
  node_eviction_count: "<count>"
  duplicate_effect_count: "<count>"
  observed_recovery_time: "<duration>"
  limitations: ["<evidence-gap>"]
~~~

Không điền số liệu giả định vào báo cáo kết quả. Nếu fault hook không tạo ra pause quan sát được hoặc thiếu GC evidence, không kết luận đây là GC pause experiment thành công.

## 19. Những sai lầm thường gặp

- **Coi process còn sống là service khỏe:** application thread có thể không tiến triển. Đo readiness và request progress.
- **Cho rằng mọi collector đều không pause:** collector concurrent vẫn có các điểm dừng. Đo trên đúng runtime.
- **Tăng timeout vô hạn:** giảm false positive nhưng làm chậm phát hiện node chết và recovery.
- **Chỉ xem average latency:** pause dài thường ảnh hưởng tail latency. Dùng histogram/percentile và số request bị ảnh hưởng.
- **Chỉ xem GC log:** bỏ sót timeout, eviction, retry và queue redelivery ở các lớp khác.
- **Gọi thread stall là GC pause:** không có GC evidence thì phải ghi đúng loại fault.
- **Dùng System.gc() làm mô hình production:** explicit GC có thể không đại diện allocation pressure tự nhiên.
- **Retry với key mới sau timeout:** có thể nhân đôi giao dịch đã commit.
- **Cho worker cũ tiếp tục ghi sau lease expiry:** cần fencing ở điểm commit cuối.
- **Heartbeat dùng chung executor bị nghẽn:** scheduler backlog có thể giống GC pause. Đo executor lag.
- **Không đo CPU throttling:** pause có thể dài do thiếu CPU chứ không chỉ do heap.
- **Bỏ qua queue session timeout:** message có thể redeliver trong lúc consumer cũ vẫn chạy.
- **Chỉ test một instance:** bỏ sót retry storm và traffic redistribution.
- **Không đo recovery sau pause:** GC kết thúc chưa có nghĩa queue và SLO đã ổn định.
- **Đổi nhiều biến cùng lúc:** khó quy kết nguyên nhân và không thể tái lập.

## 20. Checklist xác nhận

- [ ] GC pause được phân biệt với process crash và application-thread stall.
- [ ] JDK, collector, heap và container limits được ghi lại.
- [ ] GC log/JFR có timestamp và pause duration.
- [ ] Safepoint delay được xem xét khi có dữ liệu.
- [ ] Request latency được đo theo operation class và percentile.
- [ ] Timeout ở client, gateway, app, database và dependency được lập bản đồ.
- [ ] Heartbeat interval và failure detector timeout được xác định.
- [ ] Lease TTL, renewal cadence và fencing token được kiểm tra.
- [ ] Queue session/visibility timeout và redelivery được kiểm tra.
- [ ] Timeout không bị hiểu nhầm là rollback hoặc cancellation.
- [ ] Retry dùng idempotency key ổn định và retry budget.
- [ ] Node rejoin không tạo dual owner hoặc stale write.
- [ ] Load generator và CPU throttling không làm sai kết quả.
- [ ] Fault duration có các mức quanh timeout/heartbeat boundary.
- [ ] Fault được xác minh bằng GC evidence khi tuyên bố là GC-induced.
- [ ] Retry storm, rebalance và queue backlog được theo dõi.
- [ ] Business invariant được đối soát sau mỗi run.
- [ ] Recovery time được đo đến khi workload ổn định.
- [ ] SLI/SLO, RTO và stop condition được xác định trước.
- [ ] PASS/FAIL/INCONCLUSIVE dựa trên evidence đầy đủ.

## 21. Tiêu chí kết luận

Một bài kiểm thử đạt khi pause được đo và xác định đúng loại fault; ảnh hưởng đến request deadline và tail latency được định lượng; heartbeat/failure detector phản ứng theo contract; lease expiry không cho phép stale owner ghi dữ liệu; queue redelivery và client retry không tạo duplicate business effect; node quay lại cluster an toàn hoặc được loại bỏ có kiểm soát; retry, reconnect và backlog không tạo failure cascade kéo dài; business outcome sau timeout có thể xác định và đối soát; service phục hồi trong RTO và các SLI/SLO mục tiêu; evidence đủ để nối GC pause với timeout/heartbeat và timeline recovery.

- **PASS:** GC evidence khớp fault; hệ thống giữ data invariant; timeout/heartbeat behavior theo contract; recovery đạt mục tiêu.
- **FAIL:** duplicate/lost effect, stale lease write, false eviction ngoài contract, retry cascade, hoặc SLO/RTO vi phạm.
- **INCONCLUSIVE:** không xác nhận được pause, thiếu timestamp/trace, generator bão hòa, hoặc không phân biệt được GC với CPU/network/executor bottleneck.

GC pause kéo dài là một sự kiện trong JVM nhưng hậu quả có thể trải qua nhiều lớp của hệ thống. Kiểm thử đáng tin cậy phải nối được pause với request deadline, heartbeat, lease, queue, retry và trạng thái dữ liệu cuối. Khi mỗi lớp có timeout budget rõ, retry giữ idempotency, lease được fencing và recovery được đo đến lúc workload ổn định, nhóm mới có thể kết luận hệ thống chịu được pause thực tế mà vẫn đáp ứng mục tiêu độ tin cậy.
