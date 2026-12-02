# Nhận diện cạn CPU, bộ nhớ, kết nối và luồng xử lý

Trong một sự cố checkout, dashboard báo độ trễ p99 tăng từ 400 ms lên 6 giây. Đội trực thấy CPU ứng dụng chỉ khoảng 45% nên cho rằng không thể là sự cố tài nguyên. Tuy nhiên, **connection pool đến database đã kín 40/40 kết nối**, hàng trăm request đang chờ một connection rảnh và phần lớn worker threads bị chặn khi gọi database. Nếu chỉ mở thêm pod mà không xem khả năng phục vụ của database, tổng số kết nối và áp lực lên downstream có thể tăng, khiến sự cố nặng hơn.

Một tình huống khác: CPU container liên tục chạm quota và bị **throttling** dù CPU host còn rảnh. Hoặc tiến trình dùng nhiều bộ nhớ nhưng phần lớn là cache có thể thu hồi, chưa phải memory leak. Hoặc toàn bộ connection sockets còn ít nhưng **file descriptors** đã cạn vì file/pipe không được đóng. Cả bốn dạng cạn tài nguyên đều có thể gây latency, throughput giảm, timeout và lỗi, song **phương pháp xác minh và giảm thiểu khác nhau**.

Đây là bài thuộc chương **Sự cố hiệu năng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Trọng tâm là nhận diện tài nguyên thực sự giới hạn năng lực phục vụ; đánh giá tác động và severity; tổ chức Incident Command để ứng phó an toàn; xác nhận phục hồi bằng kết quả người dùng; đồng thời chuẩn bị truyền thông, postmortem không đổ lỗi, cải tiến runbook và game day.

**Sau bài học, bạn có thể:**

1. Phân biệt **CPU saturation/throttling**, **memory pressure/OOM**, **connection exhaustion** và **thread/worker starvation**.
2. Đọc các tín hiệu bổ trợ như run queue, GC pause, pool wait, rejected tasks, in-flight requests và queue age thay vì kết luận từ một con số sử dụng tài nguyên.
3. Xác định nút cổ chai ở **host, container, process, application pool, database hoặc dependency** bằng bằng chứng có thời điểm và phạm vi.
4. Lựa chọn biện pháp giảm thiểu với giới hạn, người phê duyệt, tiêu chí kiểm chứng và đường hoàn nguyên.
5. Thiết kế điều kiện Monitoring/Resolved không che giấu tác động nghiệp vụ, dữ liệu hoặc nhóm người dùng ít traffic.

## 1. “Cạn tài nguyên” thực sự có nghĩa gì?

Một tài nguyên được coi là **đang cạn hoặc bão hòa** khi **nhu cầu sử dụng vượt khả năng cung cấp tại thời điểm cần**, khiến công việc phải chờ, bị từ chối, thất bại hoặc làm mất điều kiện an toàn. Số phần trăm sử dụng cao **không tự động** chứng minh có incident.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Utilization** | Tài nguyên đang được dùng bao nhiêu so với định mức? | CPU 90% của giới hạn container; 38/40 DB connections đang dùng. |
| **Saturation/pressure** | Có công việc phải đợi hoặc bị từ chối vì giới hạn không? | CPU runnable queue tăng; pool pending tăng; queue worker già đi. |
| **Capacity** | Trong điều kiện request mix hiện tại, hệ thống hoàn tất được bao nhiêu việc đúng? | 500 logical checkouts/s trong ngưỡng latency và dữ liệu. |
| **Headroom** | Còn dư địa phục vụ khi tải hoặc lỗi dependency tăng? | Connection pool còn 20% nhưng database có thực sự đủ capacity? |
| **User impact** | Khách hàng có hoàn thành thao tác đúng hạn và đúng dữ liệu không? | Checkout timeout hoặc đơn đã thu tiền nhưng chưa xác nhận. |

Ví dụ cache sử dụng gần hết bộ nhớ được dành riêng **có thể là bình thường** nếu hệ thống thu hồi cache đúng lúc và không phát sinh reclaim stall hoặc OOM. Tương tự một hệ thống xử lý batch có thể sử dụng CPU 100% trong thời gian dài mà vẫn đáp ứng deadline đã cam kết.

Ngược lại, **CPU 40%** không chứng minh không bão hòa. Một thread hoặc một CPU core có thể chạm trần trong khi các core khác rảnh; hoặc tiến trình đang chờ DB, lock, disk hay socket nên CPU thấp nhưng latency rất cao.

### Bốn câu hỏi trước khi dùng chữ “cạn”

1. **Giới hạn nào?** CPU quota, bộ nhớ cgroup, max connections, file descriptors, pool size, max workers hay quota nhà cung cấp?
2. **Có hàng chờ/từ chối nào?** CPU scheduler wait, GC/reclaim, connection pending, task queue, lock wait hoặc rejected requests?
3. **Tài nguyên nào bị đo ở đâu?** Host, node, pod, container, process, JVM, application pool, DB server hoặc gateway?
4. **Tác động đến người dùng là gì?** Latency, throughput/goodput, error rate, timeout, tính toàn vẹn dữ liệu và phân đoạn bị ảnh hưởng?

## 2. Bản đồ phân biệt bốn loại cạn tài nguyên

| Dạng cạn | Dấu hiệu điển hình | Tín hiệu hỗ trợ mạnh | Điều dễ nhầm |
|---|---|---|---|
| **CPU** | Request chậm, throughput không tăng theo tải, runnable work tích tụ. | CPU utilization theo core/quota, run queue, CPU throttling, CPU profiling, GC CPU. | CPU cao luôn là nguyên nhân; CPU trung bình thấp tức không nghẽn. |
| **Bộ nhớ** | GC pause tăng, allocation stall, swap/reclaim, OOM kill, restart. | Working set/RSS/heap, heap-after-GC, memory limit/events, major page faults, OOMKilled. | Memory used cao luôn là leak; tăng heap sẽ tự chữa leak. |
| **Kết nối** | Không lấy được DB/HTTP connection, timeout khi acquire, connection refused/reset. | Active/idle/pending/max trong pool, acquisition latency, DB max connections, socket/FD usage. | Tăng pool luôn tăng throughput; mọi timeout là network outage. |
| **Luồng xử lý/worker** | Request xếp hàng dù CPU còn rảnh, worker blocked, task rejected, event loop lag. | Active/max threads, task queue, rejected count, thread state/dump, lock contention, event-loop delay. | Thêm threads luôn giúp; thread count cao tự nó là lỗi. |

**Một incident có thể đồng thời xuất hiện cả bốn.** Ví dụ memory pressure gây GC nhiều → CPU tăng → các request giữ connection lâu → thread pool bị chiếm → throughput giảm. Quan trọng là tìm **chuỗi cơ chế và nguồn giới hạn chính**, không dán nhãn chỉ dựa vào metric đỏ đầu tiên.

## 3. Nhận diện CPU bão hòa và CPU throttling

CPU saturation xảy ra khi **công việc cần thực thi CPU phải chờ** hoặc không được cấp đủ thời gian chạy để đáp ứng mục tiêu latency/throughput.

### 3.1. Những tín hiệu nên xem

| Metric/tín hiệu | Ý nghĩa | Cách đọc trong incident |
|---|---|---|
| **CPU usage theo core** | Thời gian CPU thực sự được tiêu thụ. | Một process tiêu thụ 1 core đầy đủ khác với một container có quota 0,5 core. |
| **CPU utilization so với quota/limit** | Mức sử dụng gần giới hạn được cấp. | Dùng đúng denominator là cgroup quota/CPU limit, không lấy tổng CPU host. |
| **CPU throttled periods/time** | Container bị hạn chế lịch chạy vì đã dùng hết quota trong kỳ. | Tỷ lệ periods bị throttled tăng cùng latency và runnable queue là bằng chứng đáng kiểm tra. |
| **Runnable queue / scheduler wait** | Công việc sẵn sàng chạy nhưng chưa được cấp CPU. | Giúp phân biệt CPU contention với blocked I/O/DB. |
| **Per-core CPU** | Phân bố tải trên các logical CPUs. | Một core 100% có thể bóp nghẹt event loop trong khi CPU tổng chỉ 12,5% trên máy 8 core. |
| **CPU profiler/top stack** | Code nào tiêu tốn CPU: JSON encode, TLS, regex, nén, mã hóa, GC? | Cần profile có kiểm soát để tìm hotspot; cao CPU có thể là triệu chứng của retry. |
| **Latency, goodput, queue** | Kết quả người dùng và năng lực phục vụ. | CPU chỉ là nguyên nhân khả dĩ khi liên hệ với tác động theo cùng cửa sổ. |

### 3.2. Host CPU, process CPU và container quota khác nhau

Một pod chạy trên node 32 core có thể chỉ được cấp **1 CPU core**. Node rảnh 70% không có nghĩa pod còn headroom nếu process đã chạm quota 1 core. Ngược lại, **container CPU usage** đo thời gian CPU đã được cấp; nếu bị throttled thường xuyên, usage có thể không tăng thêm dù request đang chờ.

Trong Kubernetes, cần xem đồng thời:

- **Pod/container CPU usage** và CPU request/limit.
- **Throttling** nếu container có CPU quota phù hợp.
- **Node CPU/CPU steal** khi có bằng chứng host contention hoặc môi trường ảo hóa liên quan.
- **Service latency và queue**, để biết throttling có thực sự ảnh hưởng.

**Tỷ lệ throttled periods** là phần chu kỳ quota có ít nhất một lần bị throttling; nó **không đồng nghĩa tỷ lệ phần trăm CPU time đã mất**, nên không diễn giải “30% throttled periods = mất 30% công suất” theo phép tính đơn giản.

### 3.3. CPU cao nhưng có thể là hậu quả

Retry storm làm tổng request attempts tăng, logging lỗi bùng lên, mã hóa TLS hoặc GC chạy nhiều hơn. CPU tăng cùng sự cố nhưng **căn nguyên khởi đầu có thể là dependency timeout, deploy hoặc chính sách retry**. Do đó:

1. So **logical demand và HTTP attempts** để phát hiện retry amplification.
2. Kiểm tra **CPU profile, GC và các công việc tăng bất thường**.
3. Đối chiếu **change timeline, route/region** và metrics trước/sau.
4. Chọn biện pháp có kiểm chứng; không chỉ tăng CPU limit mà bỏ qua nguồn tạo tải.

### 3.4. CPU thấp nhưng vẫn có CPU bottleneck

Một thread đơn trong event loop bị chạy tác vụ đồng bộ 100% trên một core của host nhiều core. Metric CPU trung bình của pod có thể chưa cao nhưng **event-loop delay** và tail latency tăng. Hoặc một tiến trình CPU-bound bị quota 0,25 core khiến throughput thấp ngay khi tải vừa phải. Cần biết **kiến trúc concurrency** và giới hạn thực, không chỉ xem một số trung bình.

## 4. Nhận diện áp lực bộ nhớ, GC và OOM

Bộ nhớ quan trọng nhưng chỉ số “memory used” không nói đủ. Một chương trình có thể cấp phát nhiều để cache hiệu quả; cũng có thể leak đối tượng sống, tăng working set theo số request hoặc bị OOM dù heap Java chưa đầy vì **native/direct memory**.

### 4.1. Các lớp bộ nhớ

| Lớp | Điều cần biết |
|---|---|
| **Node/host physical memory** | Memory pressure, reclaim, swap và workload khác dùng tài nguyên. |
| **Container/cgroup memory limit** | Giới hạn bộ nhớ container, memory usage, memory.events và nguy cơ cgroup OOM. |
| **Process RSS / resident memory** | Phần bộ nhớ vật lý hiện diện của process, gồm nhiều loại vùng nhớ. |
| **Runtime heap** | Bộ nhớ đối tượng do runtime quản lý, heap used/max, allocation và GC. |
| **Native/direct memory** | Thread stacks, direct buffers, mmap, thư viện native, allocator và vùng ngoài heap. |
| **File cache** | Bộ nhớ cache có thể được kernel thu hồi tùy trạng thái và áp lực. |
| **Swap / page faults** | Tín hiệu reclaim hoặc page-in có thể làm latency tăng; ý nghĩa phụ thuộc cấu hình host. |

### 4.2. Dấu hiệu áp lực thật

- **OOMKilled / exit code hoặc restart tăng** tương ứng với sự kiện cạn bộ nhớ; với Kubernetes thường cần xem cả pod events và lịch sử restart.
- **Heap-after-GC tăng liên tục** cùng workload ổn định có thể gợi ý đối tượng bị giữ ngoài dự kiến; cần phân tích nguyên nhân trước khi kết luận leak.
- **GC pause, GC CPU và allocation rate tăng** đồng thời với p99 latency, timeout hoặc throughput giảm.
- **Memory reclaim stalls/major page faults** làm request chậm dù CPU không luôn cao.
- **RSS/working set tiến sát cgroup limit**, đặc biệt khi memory.events cho thấy near-OOM/reclaim và service có ảnh hưởng.
- **Memory usage tăng theo in-flight, queue hoặc cache entries**, có thể là working set hợp lệ ở tải cao nhưng vượt sizing đã dự báo.

**Working set cao không tự động là memory leak.** Một metric working set ở container có thể chứa phần cache hoặc vùng không dễ thu hồi tùy exporter/kernel; phải đối chiếu với heap, RSS, cgroup events, GC và thay đổi theo tải.

### 4.3. Phân biệt leak, tải cao và fragmentation

| Quan sát | Giả thuyết | Cách xác minh |
|---|---|---|
| Heap-after-GC tăng đều trong nhiều giờ dù lượng request và cache ổn định. | Retained objects/leak. | Heap trend, object retention, allocation profiling trong điều kiện an toàn. |
| Heap/RSS tăng khi in-flight tăng, giảm sau khi tải hạ và queue được xả. | Working set theo concurrency. | Đối chiếu số tác vụ đồng thời, requests và bộ nhớ sau hồi phục. |
| Heap ổn nhưng RSS tăng mạnh. | Native/direct buffers, thread stacks, allocator hoặc mmap. | Native memory/cgroup metrics, số threads, direct buffers; không chỉ heap chart. |
| Memory đạt hạn, pod OOMKilled rồi restart. | Limit quá thấp, burst allocation hoặc leak; nguyên nhân chưa xác định. | Pod/container events, memory events, request mix, heap/native. |
| GC pause tăng nhưng CPU app bình thường hoặc cao dao động. | Allocation pressure, heap sizing, long-lived objects. | GC logs/metrics cùng mốc latency, không đoán GC là nguyên nhân duy nhất. |

### 4.4. Những biện pháp cần thận trọng

Tăng memory limit có thể hữu ích **nếu dữ liệu cho thấy nhu cầu bộ nhớ hợp lệ và node đủ capacity**, nhưng không chữa được leak vô hạn. Restart pod có thể tạm giảm memory leak, song có thể làm mất cache, tăng cold start, ngắt in-flight requests hoặc đẩy traffic sang vùng khác.

**Không tự chạy heap dump lớn trong production đang bão hòa** nếu không biết ảnh hưởng dừng thế giới, chi phí đĩa, dữ liệu nhạy cảm và quyền lưu trữ. Có thể bắt đầu bằng metric/GC logs, sampling an toàn, rồi thu dữ liệu sâu theo quy trình đã phê duyệt.

## 5. Nhận diện cạn kết nối: connection pool, socket, file descriptor

“Connection” trong một incident có thể chỉ nhiều giới hạn khác nhau:

1. **Application pool** dành cho DB, Redis hoặc HTTP client.
2. **Server connection limit** tại PostgreSQL/MySQL/vendor.
3. **TCP sockets**, established/connecting/TIME_WAIT và giới hạn mạng.
4. **File descriptors (FD)** của process/container, bao gồm socket **và cả file, pipe**.
5. **NAT/ephemeral port/connection tracking** ở host, gateway hoặc cloud egress.

Từng giới hạn có dấu hiệu và owner khác nhau; không dùng một dòng “max connections” mơ hồ.

### 5.1. Connection pool của ứng dụng

| Chỉ số | Ý nghĩa | Phối hợp đọc |
|---|---|---|
| **Active connections** | Số connection đang được mượn từ pool. | Active=max liên tục có thể là sát trần; cần thêm pending/wait. |
| **Idle connections** | Số connection đang rảnh trong pool. | Idle=0 không tự là sự cố nếu không có hàng chờ và latency ổn. |
| **Pool max/min** | Giới hạn concurrency tới dependency. | Tổng qua replicas có thể vượt giới hạn server. |
| **Pending/acquire waiters** | Số tác vụ chờ lấy connection. | Tăng kéo dài cùng latency là tín hiệu bão hòa rõ. |
| **Acquisition latency/timeouts** | Thời gian chờ mượn connection và số lần thất bại. | Phân biệt chờ pool với query execution chậm. |
| **Connection hold time** | Khoảng thời gian connection bị giữ bởi một thao tác. | Query chậm, transaction dài hoặc leak có thể giữ pool kín. |

Một pool tối đa 40 kết nối, active=40, pending=200, acquisition p95=2 giây và timeout tăng là ứng viên **pool exhaustion** mạnh. Nhưng nếu query duration tăng từ 50 ms lên 1 giây, nguyên nhân có thể là **mỗi connection bị giữ lâu**, không phải pool cấu hình “quá nhỏ”. Tăng pool lên 200 có thể tạo 200 truy vấn cạnh tranh cùng database và làm tình hình tệ hơn.

### 5.2. Connection leak hay dependency chậm?

- **Leak/không release:** active không giảm sau khi công việc kết thúc hoặc không có tương ứng với request đang xử lý; cần kiểm tra transaction/pool instrumentation.
- **Long-running transaction:** connection được giữ đúng vòng đời nhưng quá lâu do lock, query chậm, mạng hoặc timeout chưa chuẩn.
- **Server quota exceeded:** ứng dụng không mở thêm connection dù local pool chưa tới max; server log “too many connections” hoặc rejected count tăng.
- **Connection churn:** tạo/hủy nhiều connection, TLS handshake, TIME_WAIT tăng; pool và keep-alive có thể bị cấu hình sai.
- **Egress/NAT exhaustion:** một nhóm pod bị lỗi khi gọi ra ngoài dù DB pool riêng còn rảnh; cần chuyên gia networking kiểm tra quota và counters.

**TIME_WAIT nhiều không tự chứng minh cạn cổng.** Muốn kết luận port/FD exhaustion phải có bằng chứng từ errno, giới hạn và trạng thái sử dụng thực, chẳng hạn lỗi mở socket/FD và counter tương ứng.

### 5.3. File descriptors và socket không chỉ là DB pool

Một process có thể báo lỗi “Too many open files” khi số FD tới giới hạn, dù chỉ một phần là TCP sockets. Các file log không đóng, pipe, event handles và watchers cũng tiêu thụ FD.

Khi triage, kiểm tra:

- **Process open FD** và soft/hard limit theo runtime/OS.
- **Socket states** theo namespace/container liên quan, không chỉ host tổng.
- **Connect errors, resets, timeouts**, cổng local/ephemeral hoặc NAT limits khi có bằng chứng.
- **Connection creation rate**, tỷ lệ reuse/keep-alive và active session tuổi dài.

Không tùy tiện tăng **ulimit** hoặc connection pool mà chưa xác định **FD leak, downstream capacity và quyền thay đổi**.

## 6. Nhận diện cạn luồng xử lý, thread pool và event loop

Luồng xử lý có thể là **OS threads**, **thread pool tasks**, **event loop**, **worker processes** hoặc **hệ thống coroutine/async tasks**. Tên “thread exhaustion” thường được dùng rộng, nhưng cần xác định loại concurrency thực tế.

### 6.1. Tín hiệu thread/worker starvation

| Tín hiệu | Khi đáng lo | Phân biệt với |
|---|---|---|
| **Active workers / max workers** | Bám trần cùng task queue tăng và request timeout. | Pool đầy hợp lệ trong vài giây nhưng không có queue/impact. |
| **Task queue depth/age** | Công việc đợi ngày càng lâu so với deadline. | Queue tăng do thay đổi metric hoặc công việc có thể trì hoãn hợp lệ. |
| **Rejected tasks** | Executor từ chối vì pool/queue hết khả năng. | 429 ở gateway không nhất thiết là executor rejection. |
| **Thread states** | Nhiều threads blocked/waiting trên lock, I/O, connection. | CPU-bound runnable threads cần cách xử lý khác. |
| **Lock contention / deadlock** | Wait time tăng, không có tiến triển hoặc vòng khóa. | Tăng worker có thể làm contention nặng hơn. |
| **Event-loop lag** | Callback/synchronous work làm trễ xử lý các event khác. | Thread count không tăng nhưng một event loop vẫn nghẽn. |
| **Worker availability** | Autoscaler báo nhiều pod nhưng số worker ready thực tế thấp. | Pod Ready không phải luôn đã warm cache/connection. |

### 6.2. CPU-bound hay blocked threads?

Hai hệ thống đều có 32 workers active=32/32 và pending=500:

- **A:** workers chủ yếu **RUNNABLE**, CPU quota bão hòa, profile cho thấy nén dữ liệu đồng bộ tốn CPU. Nghi CPU saturation hoặc thuật toán quá nặng.
- **B:** workers chủ yếu **WAITING/BLOCKED** đợi DB connection, CPU chỉ 35% quota. Nghi **pool/lock/dependency starvation** chứ không phải thiếu CPU.

Tăng threads của B có thể chỉ tạo thêm tác vụ đang chờ DB. Tăng CPU của B có thể không cải thiện gì. Trong A, tăng CPU quota/replicas **có thể** hữu ích nếu downstream còn headroom, nhưng vẫn cần xác minh nguyên nhân tăng CPU và dữ liệu đúng.

### 6.3. Ví dụ giới hạn concurrency

Trong mô hình đơn giản, **32 workers** xử lý công việc đồng bộ, mỗi công việc giữ worker trung bình 0,2 giây và không có tài nguyên khác giới hạn: năng lực lý thuyết khoảng \(32/0,2=160\) công việc/s. Nếu mỗi công việc giữ worker 2 giây vì chờ dependency, năng lực chỉ khoảng \(32/2=16\) công việc/s.

Đây là **phép ước lượng minh họa**, không phải benchmark: thời gian thực tế có phân bố, code bất đồng bộ có thể nhả worker trong khi chờ, các tài nguyên khác và retry làm mô hình phức tạp hơn.

### 6.4. Thread leak, deadlock và long blocking

Thread count tăng liên tục sau mỗi request có thể báo thread leak hoặc executor không được đóng, nhưng một pool cố định nhiều threads cũng có thể là thiết kế bình thường. Cần xem **sự tương quan với traffic, số live threads, stack và giới hạn tạo thread**.

Nếu có **deadlock**, phải dựa vào bằng chứng lock cycle/threaddump/profiler, không kết luận chỉ vì request đứng yên. Nếu nhiều threads chờ cùng một lock dài, có thể là lock contention chứ chưa phải deadlock. Với event-loop app, một thao tác đồng bộ dài trên loop có thể gây stall mà không tạo nhiều threads.

## 7. Chuỗi khuếch đại: cạn một tài nguyên dẫn tới cạn tài nguyên khác

Các loại cạn tài nguyên không nên được xem là bốn hộp độc lập:

~~~mermaid
flowchart TD
    A["Dependency DB chậm / lock wait tăng"] --> B["Connection bị giữ lâu hơn"]
    B --> C["Pool active đạt max, pending tăng"]
    C --> D["Worker threads bị chặn / queue tăng"]
    D --> E["p99 latency, timeout tăng"]
    E --> F["Client/service retry"]
    F --> G["Attempt load tăng"]
    G --> A
    F --> H["Allocation/logging tăng"]
    H --> I["GC pressure / CPU tăng"]
    I --> E
~~~

Vòng lặp có thể xuất phát từ **query regression, traffic tăng, dependency outage hoặc thay đổi timeout/retry**. Lúc quan sát, một đội có thể thấy CPU và GC tăng, đội khác thấy pool đầy, đội thứ ba thấy thread blocked. Mỗi metric nói **một phần sự thật**, nhưng biện pháp giảm thiểu cần nhằm vào **cơ chế đang giữ hệ thống suy giảm**.

### Không suy nguyên nhân theo thứ tự cảnh báo

Alert CPU phát đầu tiên có thể do rule cửa sổ ngắn, trong khi database lock wait đã bắt đầu trước nhưng alert của DB dùng cửa sổ dài hơn. Ghi riêng:

- **Event time:** khi triệu chứng/giới hạn thực bắt đầu theo telemetry.
- **Detected time:** khi người/hệ thống nhận được tín hiệu có thể hành động.
- **Declared time:** khi kích hoạt incident.
- **Mitigation/recovery time:** khi biện pháp có hiệu lực và khi người dùng phục hồi.

Postmortem hậu kiểm đối chiếu nhiều nguồn, **không viết lại giả thuyết trong live log thành kết luận đã biết từ đầu**.

## 8. Tạo bộ quan sát đủ để phân biệt nguyên nhân

Một dashboard incident hiệu năng nên có **bốn nhóm tài nguyên và kết quả người dùng** trên cùng trục thời gian:

| Khối quan sát | Bộ số liệu nên có | Mục đích |
|---|---|---|
| **User journey** | Tỷ lệ giao dịch thành công đúng hạn, p50/p95/p99 client và server, 5xx/429/timeout, goodput. | Khẳng định tác động, tránh tối ưu resource metric mà bỏ người dùng. |
| **CPU** | Usage theo core/quota, CPU throttling, runnable queue/CPU wait, per-core hot spot, GC CPU. | CPU-bound, quota hoặc CPU chỉ là hậu quả? |
| **Memory** | RSS/working set, heap live/after-GC, GC pauses, allocation rate, OOM events/restarts. | Leak, burst allocation, native memory hay reclaim? |
| **Connections** | Pool active/idle/pending/max, acquire p95, DB server active/limit, connect failures, FD use. | Pool chờ, server quota, socket/FD hay dependency hold time? |
| **Threads/workers** | Active/max, queue age/depth, rejected tasks, thread states, event-loop delay, lock wait. | Starvation, blocked I/O, contention, scheduler hoặc event loop. |
| **Dependencies** | DB slow queries/locks, vendor p95/errors/quota, cache miss, queue backlog/oldest age. | Chỗ làm việc bị giữ lâu hoặc retry tạo tải. |
| **Change markers** | Deploy, feature flags, pool settings, CPU/memory limits, autoscaler events. | Giúp khoanh vùng mà không mặc nhiên kết luận nhân quả. |

### 8.1. Phân đoạn trước khi kết luận “toàn hệ thống”

Phải có khả năng lọc theo **route, tenant, vùng, phiên bản, pod, dependency và phương thức nghiệp vụ**. Một pod bị CPU throttling nặng có thể làm 5% request chậm trong khi p95 toàn cục chưa đổi. Một payment method có pool riêng có thể lỗi hoàn toàn dù tổng checkout vẫn xanh.

Đồng thời tránh **metric cardinality** quá lớn: không dùng raw user ID, order ID hoặc trace ID làm nhãn time series. Khi cần điều tra giao dịch cụ thể, dùng traces/logs có phân quyền và nguồn dữ liệu đã bảo vệ.

### 8.2. Phân biệt dữ liệu thiếu với tài nguyên khỏe

Pod vừa OOMKilled có thể biến mất khỏi metric p95 vì không xử lý request. Một service bị gateway từ chối hết request có thể báo CPU 0%. Khi biểu đồ trống hoặc sample count giảm:

- Kiểm tra **scrape/telemetry health, pod restarts và routing**.
- Kiểm tra **edge/client outcomes** và synthetic theo luồng đã ảnh hưởng.
- Đánh trạng thái “insufficient data”, không gán 0 lỗi/0 latency như khỏe.

## 9. Triage từng bước: từ tác động tới tài nguyên giới hạn

### Bước 1 — Xác minh người dùng bị ảnh hưởng

Đo **logical operations thành công đúng deadline**, lỗi, timeout, queue và dữ liệu nghiệp vụ. Xác định endpoint/tenant/vùng nào chịu tác động, khoảng bắt đầu và mức chắc chắn. Không chờ root cause mới xác định severity khi rủi ro đã rõ.

### Bước 2 — Đối chiếu offered load với năng lực hoàn thành

So **logical demand, HTTP attempts, accepted, completed, goodput và rejection**. Nếu attempts tăng nhanh hơn logical demand, nghi retry amplification. Nếu completion giảm dù offered load tương đương baseline, có thể năng lực phục vụ suy giảm.

### Bước 3 — Tìm hàng chờ đầu tiên và giới hạn thực

Đi theo đường request:

~~~text
Client → CDN/Gateway → App workers → Connection pool
       → Database / Vendor → Queue worker → Kết quả nghiệp vụ
~~~

Ở mỗi chặng, hỏi: **đang đợi ở đâu?** CPU scheduler, event loop, executor queue, pool acquisition, lock wait, network, vendor quota hay queue xử lý nền?

### Bước 4 — Kiểm tra loại cạn và phản chứng

| Nếu nghi... | Tìm bằng chứng ủng hộ | Tìm bằng chứng bác bỏ/giới hạn |
|---|---|---|
| **CPU** | Quota gần trần, throttling/run queue tăng, profile CPU-bound. | CPU chưa bão hòa, workers đang blocked trên DB, p99 vẫn cao. |
| **Memory** | RSS/heap pressure, GC pauses, reclaim/OOM/restarts cùng mốc. | Memory cao nhưng ổn định/cache reclaim tốt; latency do pool wait. |
| **Connection** | Active=max, pending/acquire latency và connect failures tăng. | Pending=0, acquisition bình thường; chậm xảy ra sau khi đã mượn connection. |
| **Threads** | Active=max, task queue/rejection tăng, thread states bị blocked/runnable. | Workers rảnh, request bị chặn trước app; queue thực ra ở gateway. |

### Bước 5 — Phân biệt nguyên nhân và hệ quả

Ví dụ CPU tăng **sau khi** timeout bắt đầu có thể là retry/logging hậu quả. Pool đầy **sau khi** query duration tăng gợi ý việc giữ connection quá lâu. Phải nhìn mốc và traces cùng nguồn, nhưng **thứ tự thời gian không đủ tự chứng minh nhân quả**.

### Bước 6 — Chọn biện pháp an toàn

IC và Technical Lead thống nhất **mục tiêu giảm tác động, giả thuyết, scope, người thực hiện, người duyệt, rủi ro, rollback và mốc kiểm chứng**. Trong sự cố nghiêm trọng, các nhánh triage và mitigation có thể chạy song song; đừng trì hoãn bảo vệ dữ liệu chỉ để có một chẩn đoán hoàn hảo.

## 10. Metric và truy vấn PromQL minh họa

Các truy vấn dưới đây là **ví dụ cách tư duy**, không phải cấu hình có thể dán chạy cho mọi hệ thống. Metric exporter, labels, đơn vị và cách instrument cần được xác minh với stack thật.

### 10.1. CPU usage theo container

~~~promql
# Core CPU trung bình được sử dụng bởi container có tên checkout:
sum by (pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="production", container="checkout"
  }[5m])
)

# Tỷ lệ CFS periods bị throttling, chỉ khi series có dữ liệu hợp lệ:
sum by (pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="production",container="checkout"
  }[5m])
)
/
sum by (pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace="production",container="checkout"
  }[5m])
)
~~~

**Giới hạn:** CPU usage theo core không phải % host. Cần so với quota/limit của cùng container nếu muốn biết độ gần trần. Một throttled period chỉ cho biết đã bị throttling trong kỳ, **không phải tỷ lệ CPU time mất**. Metric có thể vắng khi runtime/monitoring không phát; denominator 0 cần được diễn giải no-data.

### 10.2. Bộ nhớ và OOM

~~~promql
# Working set theo pod/container; đơn vị byte theo exporter:
sum by (pod, container) (
  container_memory_working_set_bytes{
    namespace="production",container="checkout"
  }
)

# Tăng bộ đếm OOM event nếu exporter/cgroup cung cấp metric này:
increase(container_oom_events_total{
  namespace="production",container="checkout"
}[15m])
~~~

**Lưu ý:** Tên `container_oom_events_total` trong ví dụ là **giả định**, không được bảo đảm tồn tại ở cAdvisor/Kubernetes của mọi hệ thống. Cách kiểm tra đáng tin cậy cần bao gồm **pod termination reason OOMKilled, restart count, node/container events** và các metric được triển khai thực tế.

### 10.3. Connection pool và executor

Giả định ứng dụng tự instrument metric `db_pool_active_connections`, `db_pool_max_connections`, `db_pool_pending_acquires`, `worker_pool_active_threads` và `worker_pool_max_threads`:

~~~promql
# Phần pool đã sử dụng: tránh gộp các pool có giới hạn khác nhau:
db_pool_active_connections{service="checkout"}
/
db_pool_max_connections{service="checkout"}

# Hàng chờ lấy connection (per instance/pool):
db_pool_pending_acquires{service="checkout"}

# Mức bận executor (chỉ hữu ích khi đi cùng queue/rejected metrics):
worker_pool_active_threads{service="checkout"}
/
worker_pool_max_threads{service="checkout"}
~~~

Metric này **không phải chuẩn chung của HikariCP, JDBC, Go, Node, Redis hay HTTP client**. Adapter thực tế có tên và semantic khác nhau. Một pool hoạt động 100% trong vài giây vẫn có thể bình thường; chỉ khi **pending, acquisition latency, timeout và tác động người dùng** tăng mới có lý do mạnh để kết luận exhaustion.

### 10.4. Đo kết quả người dùng để kiểm chứng

~~~promql
# Goodput nếu mỗi logical checkout được ghi đúng một lần khi thành công:
sum(rate(checkout_logical_outcomes_total{
  service="checkout",outcome="success"
}[5m]))

# Tỷ lệ lỗi trên logical outcomes đã kết thúc:
sum(rate(checkout_logical_outcomes_total{
  service="checkout",outcome="failure"
}[5m]))
/
sum(rate(checkout_logical_outcomes_total{
  service="checkout"
}[5m]))
~~~

Chỉ có ý nghĩa khi metric được instrument **đúng logical operation** và có quy định cho outcome cuối, retries, cancellation và pending. Nếu không có mẫu trong cửa sổ, không kết luận failure ratio bằng 0 là khỏe. Với checkout, cần thêm **deadline-miss, timeout phía client, queue và đối soát giao dịch**.

## 11. Công cụ chẩn đoán chỉ đọc và giới hạn an toàn

Trong khi ứng phó, các lệnh **chỉ đọc** có thể giúp xác minh trạng thái, nhưng phải chạy **trong namespace/container/process đúng**, theo quyền truy cập và không tạo thêm tải bất hợp lý.

### 11.1. Kubernetes (ví dụ)

~~~bash
# Tài nguyên CPU/memory hiện tại theo công cụ metrics server:
kubectl top pods -n production
kubectl top nodes

# Sự kiện scheduling, OOMKilled, restart và giới hạn container:
kubectl describe pod checkout-example -n production

# Xem cấu hình và trạng thái controller đã được phân quyền:
kubectl get deployments -n production
~~~

**Giới hạn:** `kubectl top` thường cho snapshot usage, không phải lịch sử p99, CPU throttling, GC, connection pool hay user impact. `describe` có thể chứa environment và metadata nhạy cảm; chia sẻ có chọn lọc. **Không thực thi** các lệnh thay đổi production như rollout restart/scale chỉ vì một metric đỏ.

### 11.2. Linux/process (ví dụ)

~~~bash
# Tổng quan CPU, memory, IO wait, scheduler theo hệ điều hành:
top
vmstat 1 5
free -h

# Process CPU/memory/thread count (cột nlwp là số luồng):
ps -eo pid,comm,pcpu,pmem,nlwp,stat --sort=-pcpu | head

# Tổng quan trạng thái TCP socket trong namespace đang chạy:
ss -s

# Giới hạn của process (thay PID khi đã xác minh đúng process):
cat /proc/1234/limits
~~~

**Giới hạn:** Các lệnh này minh họa trên Linux; availability/phạm vi phụ thuộc môi trường, quyền và container namespace. `vmstat 1 5` lấy vài mẫu ngắn và có chi phí nhỏ nhưng vẫn cần xét tải thực tế. `free` hiển thị cache và “available”; không dùng riêng cột “used” để kết luận memory pressure. `ss -s` là snapshot tổng, không xác định connection leak hay NAT exhaustion một mình.

### 11.3. JVM hoặc runtime có thread/GC metrics

Nếu hệ thống dùng JVM và có quyền hợp lệ, một **thread dump** hoặc GC logs có thể phân biệt **RUNNABLE, WAITING, BLOCKED**, lock contention và thread chờ connection acquisition. Ví dụ công cụ có thể hỗ trợ:

~~~bash
# Minh họa cú pháp khi có JDK tooling và đã xác minh PID:
jcmd 1234 Thread.print
~~~

Việc thu dump/profile có thể phát sinh **chi phí CPU, I/O, pause hoặc dữ liệu nhạy cảm**. Chỉ làm theo runbook/quyền được phê duyệt, lưu nơi phân quyền; với sự cố nghiêm trọng có thể ưu tiên metric thô, sample nhẹ và timeline quyết định trước. Không tự thu heap dump lớn hoặc bật full profiling khi hệ thống đang ở ngưỡng OOM.

## 12. Bảng quyết định nhanh khi bốn chỉ số đều có vẻ bất thường

| Dấu hiệu | Khả năng cần kiểm tra trước | Bước kiểm chứng kế tiếp |
|---|---|---|
| CPU quota gần trần, runnable queue tăng, throttling mạnh, thread pool chủ yếu RUNNABLE. | CPU-bound hoặc CPU quota quá thấp. | CPU profile, per-core, retry amplification, limits và downstream headroom. |
| Memory tăng đến limit, OOMKilled/restarts, GC time tăng trước khi lỗi. | Memory pressure/leak/working set quá cao. | Memory events, heap-after-GC, RSS/native, change và traffic mix. |
| CPU thấp, DB pool active=max, pending nhiều, acquisition p95 tăng. | Connection pool cạn do DB chậm/transaction dài hoặc leak. | Query/lock wait, hold time, server connection limit, thread state. |
| CPU thấp, pool DB rảnh, executor active=max, queue tăng, nhiều threads BLOCKED vào một mutex. | Lock contention hoặc thread starvation. | Thread dump có kiểm soát, lock profiling, queue wait, scope affected. |
| CPU thấp, connection count thấp, lỗi “Too many open files”. | File descriptor exhaustion ngoài DB sockets. | Process open FD, limits, loại descriptors, leak rate. |
| Node có RAM, pod liên tục OOMKilled ở mức limit. | Container memory limit/burst usage. | Cgroup events, memory sizing, heap/native và leak; không dùng node available làm kết luận. |
| App CPU cao nhưng goodput thấp, HTTP attempts tăng gấp nhiều lần logical operations. | Retry amplification hoặc xử lý lỗi tốn CPU. | Attempts/operation, dependency timeout, logging, circuit breaker/retry budget. |
| Một event loop lag cao, CPU tổng dưới 20%, không thấy nhiều threads. | Synchronous blocking trên event loop/core đơn. | Event-loop delay, blocking stack, per-core CPU, phân bố request. |
| DB connections không cao nhưng query latency/lock wait tăng. | Database nghẽn tại query/lock/IO, **không nhất thiết pool limit**. | DB wait events, slow queries, transaction duration. |
| Sau thêm replicas, latency DB tăng và error rate xấu hơn. | Scale app khuếch đại áp lực downstream. | Tổng concurrency/pool, DB saturation, rollback scale nếu an toàn. |

Trong mọi trường hợp, **đừng chọn biện pháp chỉ vì một dòng trong bảng**. Hãy xác nhận tác động, phạm vi, rủi ro và bằng chứng ở ít nhất một lớp độc lập.

### Cây phân loại để chọn nhóm điều tra đầu tiên

~~~mermaid
flowchart TD
    A["Người dùng chậm / lỗi / goodput giảm"] --> B["Xác nhận cohort, timeout, trace và hàng chờ"]
    B --> C{"Pod/process OOM hoặc GC/reclaim tăng?"}
    C -->|"Có"| M["Điều tra memory pressure: heap, RSS, cgroup, native"]
    C -->|"Không / chưa rõ"| D{"CPU runnable wait hoặc quota throttle tăng?"}
    D -->|"Có"| P["Điều tra CPU: per-core, profile, retry, limits"]
    D -->|"Không / chưa rõ"| E{"Pool pending/acquire wait/connect failure tăng?"}
    E -->|"Có"| N["Điều tra connection: DB query/lock, pool, FD, quota"]
    E -->|"Không / chưa rõ"| F{"Worker queue, rejected tasks, event-loop lag tăng?"}
    F -->|"Có"| T["Điều tra threads/worker: state, locks, blocking"]
    F -->|"Không / chưa rõ"| U["Đi tiếp client → edge → dependency; xác minh telemetry"]
    M --> R["Đo tác động và kiểm chứng từng giả thuyết"]
    P --> R
    N --> R
    T --> R
    U --> R
~~~

Các câu hỏi trong sơ đồ **không loại trừ lẫn nhau**: cùng một incident có thể vừa OOM, vừa cạn connection và thread starvation. Dùng nhánh như **điểm bắt đầu phân tích**, không thay thế traces và bằng chứng nguyên nhân–hệ quả.

## 13. Điều phối Incident Command khi tài nguyên đang cạn

Khi tác động đạt tiêu chí incident, tổ chức điều phối giúp tránh hai đội đồng thời chỉnh cấu hình tài nguyên theo hướng trái nhau:

| Vai trò | Quyết định/đầu ra |
|---|---|
| **Incident Commander (IC)** | Severity, phạm vi, mục tiêu ưu tiên, nhịp cập nhật, phân quyền thao tác, chuyển trạng thái và quyết định phục hồi dựa trên bằng chứng. |
| **Technical Lead** | Cây giả thuyết, xác định bottleneck, đề xuất mitigation có rollback, xác minh các tín hiệu kỹ thuật. |
| **App/on-call owner** | Request flow, CPU/heap/thread/connection pool của ứng dụng, config và telemetry. |
| **DB/Cache/Network SMEs** | Server capacity, query/lock, network, quota và phương án giảm rủi ro theo dependency. |
| **Platform/SRE** | CPU/memory limits, autoscaling, node scheduling, routing, quota và khả năng failover. |
| **Data/business owner** | Tính đúng giao dịch, đối soát, số người dùng/giao dịch ảnh hưởng và deadline nghiệp vụ. |
| **Communications Lead** | Thông báo đúng phần bị ảnh hưởng, hạn chế workaround, mốc cập nhật và trạng thái phục hồi. |
| **Scribe** | Timeline, nguồn, độ chắc chắn, actor, quyết định, hành động, kết quả, handoff. |

Đội nhỏ có thể kiêm vai trò. Tuy nhiên, **quyền thay đổi database, giao dịch và môi trường production** vẫn phải theo policy; IC điều phối không đồng nghĩa tự được bỏ qua approval kỹ thuật có kiểm soát.

### Những thông tin tối thiểu lúc declare

- Incident ID, thời điểm, severity tạm và **phạm vi người dùng**.
- IC và kênh chính, Technical Lead, SMEs, Communications và Scribe.
- Tài nguyên nghi cạn **cùng mức chắc chắn và bằng chứng**, không viết như RCA đã xác nhận.
- Hành động giảm tác động cấp thiết, người chịu trách nhiệm và rủi ro.
- Giờ cập nhật nội bộ/khách hàng, bước kiểm chứng tiếp theo.

**Không chờ xác định memory leak hay deadlock mới declare** nếu checkout đang ngừng hoàn thành giao dịch. Điều tra và giảm thiểu có thể chạy đồng thời với các guard an toàn.

### Mẫu thẻ điều phối và biện pháp xử lý

~~~yaml
incident_id: INC-PERF-204
severity: SEV2
state: RESPONDING
impact_summary: 'Checkout vùng A timeout, p99 tăng; goodput giảm'
incident_commander: 'IC ca trực'
technical_lead: 'Checkout TL'
resource_hypotheses:
  - type: db_connection_pool_starvation
    confidence: suspected
    evidence:
      - 'Pool active=40/40, pending tăng, acquisition p95 cao'
      - 'Traces cho thấy query duration tăng'
  - type: cpu_exhaustion
    confidence: not_supported_yet
    evidence:
      - 'CPU app chưa sát quota, chưa thấy throttle tăng'
mitigation:
  proposed_action: rollback_slow_query_path
  owner: 'Checkout on-call'
  approver: 'IC và change approver theo policy'
  risks:
    - 'Giao dịch đang xử lý dở cần đối soát'
    - 'Rollback phải tương thích dữ liệu hiện hành'
  fallback: 'Giảm concurrency và dừng batch không thiết yếu'
  verify_after:
    - 'DB query/pool acquisition latency và pending giảm'
    - 'Logical checkout goodput tăng, client timeout giảm'
    - 'Queue, dead-letter và đối soát dữ liệu đạt ngưỡng'
next_review_at: '2026-12-01T10:22:00+07:00'
~~~

Schema này **chỉ là ví dụ**, không phải cấu hình mặc định của Kubernetes, một connection pool hoặc hệ thống Incident Command cụ thể. Thẻ phải được cập nhật theo bằng chứng mới và giữ lịch sử quyết định; một giả thuyết bị bác bỏ không cần xóa khỏi live timeline.

## 14. Mitigation khi CPU cạn

Các biện pháp nên được đánh giá theo **nguồn CPU work và downstream headroom**:

| Biện pháp | Khi có thể hữu ích | Rủi ro/guard |
|---|---|---|
| **Giảm retry/logging tốn CPU** | CPU tăng do attempts/operation hoặc log lỗi bùng nổ. | Không làm mất khả năng chẩn đoán tối thiểu; giữ audit và idempotency. |
| **Rollback feature/config gây CPU regression** | Có bằng chứng CPU profile hoặc thay đổi request cost. | Compatibility, session, giao dịch đang chạy, đường hoàn nguyên. |
| **Tăng CPU limit/request hợp lý** | Cgroup throttling hạn chế thực dù node đủ capacity. | Quota và contention của workload khác; thay đổi scheduling/cost. |
| **Scale app theo đúng bottleneck** | App CPU-bound và database/vendor còn headroom. | DB connections, cache, quorum hoặc quotas có thể bị khuếch đại. |
| **Giảm tải ưu tiên thấp** | Batch/analytics cạnh tranh CPU với checkout. | Batch backlog và deadline khác phải có owner. |
| **Bỏ/tạm hoãn tính toán đắt** | Chức năng không thiết yếu có chế độ suy giảm được thiết kế trước. | Không làm thay đổi kết quả giao dịch bắt buộc. |

Đặt **kiểm chứng sau từng thay đổi**: p95/p99, CPU throttling/runnable queue, goodput, error, queue và tác động nhóm khác. Chỉ thấy CPU giảm **không đủ** nếu khách hàng vẫn bị 429/503.

## 15. Mitigation khi bộ nhớ cạn

### 15.1. Hành động ngắn hạn có kiểm soát

- **Dừng workload/batch không thiết yếu** đang cấp phát bộ nhớ mạnh, nếu không gây mất dữ liệu.
- **Rollback thay đổi tạo allocation/retention bất thường** khi có căn cứ và guard tương thích.
- **Giới hạn concurrency, kích thước queue, payload hoặc cache** để tránh working set tiếp tục tăng; cần chính sách từ chối/hoãn minh bạch.
- **Điều chỉnh memory limit/heap hoặc số replicas** khi đã xác minh node headroom và hành vi runtime; không đẩy pod sang OOM ở node khác.
- **Restart/rolling replace có kiểm soát** khi leak làm hệ thống không thể phục vụ, bảo đảm đủ replicas, traffic drain, idempotency và chống restart loop.
- **Chuyển traffic** khỏi instance lỗi khi vùng nhận tải và dữ liệu đủ an toàn.

### 15.2. Tránh biện pháp làm tình hình tệ hơn

Nếu pod mới khởi động cần tải cache/heap lớn, restart đồng thời nhiều pod có thể tạo **cache stampede** và tạm sụt công suất. Nếu memory limit tăng vượt node allocatable, pod có thể bị eviction hoặc ảnh hưởng workload khác. Nếu GC chính là bottleneck, chỉ tăng heap mà không hiểu allocation/GC policy có thể thay đổi pause theo hướng không mong muốn.

### 15.3. Đo kết quả sau can thiệp

Cần thấy **OOM/restart ngừng tăng**, memory pressure và GC pause giảm về mức chấp nhận, pod ổn định, latency/goodput phục hồi và không có giao dịch mất/trùng do restart. Nếu không thể loại bỏ leak ngay, phải có **containment, owner và kế hoạch thay đổi lâu dài**; việc restart định kỳ chỉ là workaround có rủi ro.

## 16. Mitigation khi connection pool, socket hoặc FD cạn

| Tình huống | Hướng ứng phó cân nhắc | Điều kiện an toàn |
|---|---|---|
| Pool active=max, acquire wait tăng do query chậm. | Tối ưu/rollback query, giảm workload, giới hạn in-flight tới DB. | Không tăng tổng kết nối vượt khả năng DB; giữ consistency. |
| Transaction giữ connection quá lâu. | Giới hạn duration phù hợp, xử lý lock contention, chấm dứt job không thiết yếu theo phê duyệt. | Không kill transaction đang ghi tiền/dữ liệu khi chưa xét rollback semantics. |
| Pool có connection leak. | Xác minh release path, rollback code, rolling restart an toàn, sửa leak. | Tránh xóa bằng chứng hoặc restart đồng thời mọi pod. |
| DB max_connections/server quota chạm trần. | Chặn attempts, giảm pool trên nhiều replicas, ưu tiên workload, xem tăng server capacity nếu được phép. | Memory/CPU DB và lock overhead của mỗi connection. |
| HTTP client mở quá nhiều kết nối mới. | Reuse/keep-alive, giới hạn concurrency, sửa timeout/retry. | Không giữ stale connections gây reset hàng loạt. |
| FD limit đạt, nhiều file/pipe không đóng. | Khoanh vùng FD types, sửa leak, tăng giới hạn tạm thời nếu sizing đã xác nhận. | Không mở rộng limit vô hạn làm cạn hệ thống. |
| Egress/NAT quota hoặc ephemeral port cạn. | Network SMEs xem reuse, pool, NAT/quota, giảm churn, route an toàn. | Xác minh ở đúng namespace/node/cloud boundary. |

**Tăng connection pool không phải “sửa pool exhaustion” một cách mặc định.** Nếu database chậm, tăng số truy vấn đồng thời có thể hạ goodput. Quyết định cần xem cả **connection hold time, DB server wait, lock/IO, transaction correctness** và tổng pool qua replicas.

## 17. Mitigation khi thread/worker pool cạn

### Chẩn đoán trước khi tăng threads

1. **Active/max cùng task queue và rejection** ra sao?
2. Threads đang **RUNNABLE** cần CPU hay **WAITING/BLOCKED** ở DB/lock/I/O?
3. **Event-loop delay** cao do synchronous work hay không?
4. Workload có **deadline, cancellation và backpressure** chưa?
5. Nếu tăng workers, **dependency nào sẽ nhận thêm concurrency**?

### Hướng xử lý theo trường hợp

| Loại nghẽn | Biện pháp khả dĩ | Cần kiểm tra |
|---|---|---|
| **CPU-bound tasks** | Tối ưu hotspot, giảm tải, scale CPU/replicas có headroom. | Không gây tranh chấp DB/vendor; latency và goodput. |
| **Blocked trên DB pool** | Giảm DB wait/connection hold, giới hạn in-flight, xử lý query/lock. | Tăng workers không chữa pool wait. |
| **Lock contention** | Rollback thay đổi lock scope, giảm critical section, cô lập workload. | Chỉnh synchronization lúc incident có rủi ro race/data. |
| **Executor queue bùng lên** | Admission/backpressure, ưu tiên tác vụ, tạm dừng batch, capacity khi hợp lệ. | Task bị drop/reject phải có outcome rõ. |
| **Event loop bị block** | Di chuyển công việc đồng bộ nặng khỏi loop hoặc rollback code gây stall. | Đừng chỉ thêm thread count nếu runtime chủ yếu event-loop. |
| **Thread leak** | Sửa vòng đời executor, containment/rolling restart an toàn. | Đảm bảo drain requests, memory cho thread stacks. |
| **Deadlock đã xác minh** | Giảm tác động và phục hồi an toàn theo runbook, phân tích lock order trong hậu kiểm. | Không kill tiến trình giữ transaction dữ liệu mà không có kế hoạch. |

**Tăng max threads** có thể làm memory stack tăng, context-switch nhiều hơn và tăng áp lực lên connection pool. Phải có bằng chứng rằng **worker count là nút nghẽn thật và downstream có sức chịu tải**.

## 18. Tình huống xuyên suốt: checkout chậm vì connection bị giữ lâu

**Giả định học tập:** Checkout chạy trên 5 pod, mỗi pod có **DB connection pool tối đa 40**, tổng mức có thể cấp 200 connection, phù hợp giới hạn hiện hành được thiết kế trước. Một thay đổi query làm transaction chậm rõ rệt. Trong giờ cao điểm, nhiều request chờ lấy connection và giữ worker thread. CPU app chỉ khoảng 45% của quota, RSS tương đối ổn định, nên phán đoán “cần thêm CPU/RAM” không giải quyết nguồn chờ.

Các mốc, tỷ lệ và ngưỡng dưới đây **không phải dữ liệu hệ thống thật** và không tạo ra SLO mặc định.

### 18.1. Dashboard tại thời điểm tác động

| Nhóm | Trước incident | Lúc incident 10:11 | Cách hiểu |
|---|---|---|---|
| **p99 checkout E2E** | ~400 ms | ~6.000 ms | Nhiều khách phải chờ quá lâu. |
| **Logical checkout goodput** | ~180/s | ~65/s | Năng lực hoàn thành nghiệp vụ sụt. |
| **Client timeout** | Trong baseline | Tăng mạnh | Một số request không có response app hoàn chỉnh. |
| **App CPU** | ~35% quota | ~45% quota | CPU không cho thấy bão hòa tổng, nhưng cần xem throttle/per-core. |
| **Memory RSS** | ~65% limit | ~70% limit, ổn định | Chưa có bằng chứng OOM hoặc leak trong cửa sổ. |
| **DB pool active** | ~15/40 mỗi pod | ~40/40 mỗi pod | Pool đạt giới hạn. |
| **Pool pending** | Gần 0 | ~120 requests chờ, tổng hệ thống | Áp lực acquire đáng kể. |
| **Pool acquisition p95** | ~10 ms | ~1.500 ms | Nhiều request chưa bắt đầu query đã chờ. |
| **DB query duration p95** | ~100 ms | ~1.200 ms | Connection bị giữ lâu hơn. |
| **Worker threads** | Phần lớn có chỗ | Nhiều worker WAITING trên DB acquire/query | Thread starvation là hậu quả thứ cấp. |
| **DB wait/locks** | Thấp | Tăng trên query mới | Bằng chứng điều tra cơ chế ban đầu. |

Một pool đầy cùng hàng chờ cao chứng minh có **connection bottleneck tại điểm acquire**. Nó **không tự chứng minh pool max=40 quá nhỏ**. Khi query duration tăng 12 lần, connection bị giữ lâu hơn và năng lực phục vụ mỗi connection giảm, dù cấu hình pool không thay đổi.

### 18.2. Timeline xử lý

| Thời điểm (UTC+07:00) | Sự kiện/nhận định lúc đó | Quyết định và bằng chứng |
|---|---|---|
| **10:00** | Deploy thay đổi một đường query checkout; chưa biết nó sẽ gây lỗi. | Ghi change marker, owner và scope rollout. |
| **10:03** | p99 và client deadline misses bắt đầu tăng trong một phân đoạn giao dịch. | Mốc ảnh hưởng **ước lượng**, cần xác minh từ telemetry. |
| **10:05** | Alert success rate/latency phát; on-call acknowledge. | DETECTED; so offered/completed/goodput và sample. |
| **10:07** | IC declare SEV2 tạm theo impact; phân vai checkout, DB, Comms, Scribe. | Incident ID, bridge, next update và owner. |
| **10:11** | Pool active=max, pending/acquire latency tăng; CPU app chưa bão hòa, memory ổn. | **Nghi pool starvation**, chưa xác định leak hay query chậm. |
| **10:13** | Trace và DB wait events cho thấy query mới giữ connection lâu; worker threads đợi DB. | Nâng độ chắc chắn về cơ chế, chưa kết luận duy nhất một yếu tố. |
| **10:18** | IC phê duyệt rollback đường query, giảm batch không thiết yếu và giới hạn in-flight tới DB. | Mitigation có người thực hiện, rủi ro và đường lui. |
| **10:22** | Query duration và pool acquire latency giảm; goodput cải thiện, queue vẫn tồn. | Biện pháp có tác dụng; **chưa phục hồi hoàn toàn**. |
| **10:27** | Pending queue giảm liên tục, E2E checkout cải thiện; kiểm tra giao dịch chưa xác nhận. | Tiếp tục giảm tác động và đối soát. |
| **10:32** | Tất cả nhóm từng lỗi đạt ngưỡng ban đầu; queue đã nằm trong kiểm soát. | IC vào **MONITORING**, đặt cửa sổ ổn định minh họa 15 phút. |
| **10:39** | Không thấy tái phát, DB pool pending thấp, synthetic checkout pass. | Theo dõi tiếp và kiểm tra dữ liệu. |
| **10:47** | Đủ 15 phút liên tục, p99/goodput/error, DB pool, thread queue và đối soát đều đạt. | IC xác nhận **RESOLVED** theo phạm vi. |
| **10:52** | Communications Lead gửi cập nhật phục hồi. | Thời điểm gửi khác mốc phục hồi. |
| **11:00** | Đóng điều phối, bàn giao phân tích query, pool sizing và runbook. | CLOSED; hậu kiểm/action items tiếp tục. |

### 18.3. Tại sao không tăng pool và pods ngay?

Giả sử DB chỉ còn mức headroom hạn chế, và query mới chậm vì lock/IO. Nếu tăng từ 5 lên 10 pod với 40 connections/pod, mức pool có thể yêu cầu lên **400 connections**, nhiều hơn thiết kế ban đầu. Điều đó có thể làm DB lock contention hoặc server connection quota tệ hơn.

Trong khi đó, **rollback query** nhằm giảm thời gian giữ connection; **giới hạn concurrency** và dừng batch làm giảm số truy vấn cạnh tranh. Hiệu quả được kiểm tra bằng giảm **DB wait, pool pending/acquire latency, worker blocked**, đồng thời **goodput tăng và client timeout giảm**.

### 18.4. Các mốc cần ghi đúng

- **Impact start ước lượng:** 10:03.
- **Detected:** 10:05 → detection delay **2 phút**.
- **Declared:** 10:07 → **2 phút** từ phát hiện tới công bố.
- **Action triển khai:** 10:18; **hiệu quả ban đầu:** 10:22.
- **Monitoring:** 10:32–10:47 → **15 phút** ổn định giả định.
- **Xác nhận recovered:** 10:47 → từ 10:03 tới 10:47 là **44 phút** theo quy ước tình huống.
- **Thông báo khách hàng:** 10:52; **Closed:** 11:00; hai mốc này **không tự tính là downtime**.

Đây là thời lượng của **một incident**, không phải MTTD hay MTTR trung bình trên nhiều sự cố. Trong postmortem, nếu trace xác minh mốc tác động sớm hơn, ghi correction có actor, nguồn và thời gian hiệu chỉnh; không sửa lặng lẽ live log.

### 18.5. Dấu hiệu phản chứng quan trọng

Nếu sau rollback pool pending giảm nhưng **client timeout vẫn tăng tại một payment method**, có thể còn sự cố thứ cấp hoặc bottleneck khác. Không đóng toàn bộ incident chỉ vì một pool đã khỏe; phải mở rộng phạm vi điều tra, tìm owner và kiểm tra nghiệp vụ từng nhóm.

## 19. Recovery guard: CPU, memory, pool và worker khỏe nhưng người dùng cũng phải khỏe

Chuyển sang **MONITORING** khi tác động đã được kiểm soát đủ để xác minh, chưa phải tuyên bố dịch vụ đã phục hồi hoàn toàn. Quyết định **RESOLVED** đòi tiêu chí hướng người dùng và dữ liệu.

| Phạm vi | Điều kiện vào Monitoring | Điều kiện xác nhận Resolved |
|---|---|---|
| **CPU** | Quota/throttle/runnable queue không còn tăng mất kiểm soát; latency cải thiện. | CPU/queue trong dải đã định đủ cửa sổ, không còn CPU bottleneck làm vi phạm SLO. |
| **Memory** | Không còn OOM lặp, GC/reclaim giảm và pod ổn định. | Không còn restart/pressure bất thường, kiểm tra workload đại diện và memory headroom hợp lệ. |
| **Connections** | Pending/acquire latency giảm, connect errors ngừng tăng; DB/vendor ổn hơn. | Các nhóm affected có khả năng lấy connection/hoàn tất công việc, không chỉ active<max. |
| **Workers** | Task queue/rejection giảm, blocked/runnable phù hợp với công suất. | Không còn starvation, deadline misses và backlog tồn đáng kể không được xử lý. |
| **Người dùng** | Goodput tăng, errors/timeouts giảm, E2E kiểm tra thành công ban đầu. | Giao dịch thành công đúng hạn trên mọi cohort từng lỗi, ổn định đủ cửa sổ. |
| **Dữ liệu** | Tác vụ tồn đọng có owner, rủi ro được kiểm soát. | Queue, DLQ, giao dịch trùng/mất và đối soát đạt điều kiện phục hồi. |
| **Điều phối** | Có monitoring owner, giờ kiểm tra và điều kiện quay lại RESPONDING. | IC và owner chuyên môn ký nhận bằng chứng, thông báo phù hợp được chuẩn bị. |

### Nguyên tắc không tự đóng theo “metric xanh”

- CPU thấp vì **app crash loop** không phải phục hồi.
- Memory giảm vì **pod vừa restart/OOM** không chứng minh leak đã được sửa.
- Pool pending=0 khi **không còn request được nhận** không chứng minh backend khỏe.
- Threads rảnh vì **gateway trả 503 toàn bộ** không có nghĩa request được xử lý.
- Queue depth=0 vì công việc chuyển sang **dead-letter hoặc bị drop** không chứng minh đúng nghiệp vụ.

Nếu lỗi tái phát trong Monitoring, IC quay lại ứng phó và **reset cửa sổ ổn định** theo policy. Với nhóm ít traffic, cần synthetic hoặc một chu kỳ nghiệp vụ đại diện; không coi **không có mẫu** là đã khỏe.

## 20. Truyền thông trong sự cố cạn tài nguyên

Thông báo cho khách hàng nên mô tả **tác vụ bị ảnh hưởng và tiến độ phục hồi**, không biến “CPU 100%” thành thông điệp duy nhất.

### Mẫu ban đầu

> **10:09 — Đang điều tra.** Một phần người dùng đang gặp tình trạng checkout phản hồi chậm hoặc không hoàn tất. Đội kỹ thuật đang kiểm tra hệ thống xử lý giao dịch và các dịch vụ phụ thuộc. Chúng tôi sẽ cập nhật lúc 10:25.

### Mẫu đang giảm tác động

> **10:23 — Đang giảm tác động.** Chúng tôi đã điều chỉnh một phần luồng xử lý checkout và ghi nhận thời gian phản hồi cải thiện. Một số giao dịch trước đó vẫn cần tiếp tục xử lý và đối soát, nên chúng tôi chưa xác nhận phục hồi hoàn toàn. Cập nhật tiếp lúc 10:35.

### Mẫu Monitoring

> **10:34 — Đang theo dõi.** Checkout hiện hoàn tất ổn định hơn và đội kỹ thuật đang xác minh các nhóm giao dịch từng bị chậm, hàng đợi và tính đúng dữ liệu trước khi xác nhận dịch vụ phục hồi.

### Mẫu Resolved

> **10:52 — Đã xác nhận phục hồi.** Chức năng checkout được xác minh phục hồi lúc 10:47. Các bước kiểm tra giao dịch đầu-cuối, tình trạng xử lý tồn đọng và dữ liệu liên quan đã đạt tiêu chí phục hồi. Chúng tôi tiếp tục đánh giá nguyên nhân để cải thiện độ tin cậy.

**Không tuyên bố “đã khắc phục hoàn toàn” chỉ vì đã tăng memory/CPU limit hoặc restart một pod.** Những thay đổi là hành động kỹ thuật; thông điệp công khai phải dựa trên **tác động người dùng đã được kiểm chứng**.

## 21. Postmortem không đổ lỗi và hành động phòng ngừa

Postmortem cần giải thích **vì sao một giới hạn đã biến thành tác động đến khách hàng**, tại sao guard hoặc biểu đồ chưa giúp phát hiện trước, và cơ chế nào có thể ngăn tái phát.

### Câu hỏi phân tích

1. Giới hạn thật là **CPU quota, RAM/cgroup, DB pool, server connections, FD, executor queue hay lock**?
2. Sự kiện kích hoạt là tải tăng, deploy, query regression, connection leak, GC pressure, retry hay dependency outage?
3. **Điểm đợi đầu tiên** xuất hiện ở đâu theo tracing/metrics? Những tài nguyên khác bị cạn là nguyên nhân hay hệ quả?
4. Telemetry có đúng **đơn vị, điểm đo, tenant/region, thời gian và sample count** không?
5. Vì sao hệ thống không cảnh báo **pool pending/acquire wait, OOM events, runnable queue hoặc rejected tasks** sớm hơn?
6. Khi ra quyết định scale/rollback, đội có **thông tin nào và còn thiếu điều gì**? Tránh đánh giá bằng kiến thức chỉ có sau sự cố.
7. Biện pháp giảm thiểu có gây secondary incident, retry amplification, chuyển quá tải sang vùng khác hoặc rủi ro dữ liệu không?
8. Tại sao recovery guard đã hoặc chưa bảo vệ được user journey, queue và dữ liệu?
9. Runbook, quyền phê duyệt, preproduction load test, fault injection và sizing nào cần cải tiến?
10. Cách kiểm chứng thay đổi sẽ là **test, game day hoặc SLO**, ai sở hữu và khi nào hoàn thành?

**Không đổ lỗi cá nhân** không có nghĩa tránh mô tả quyết định kỹ thuật. Nên giải thích hệ thống đã khuyến khích/cho phép gì: ví dụ pool sizing được chọn khi query chỉ mất 100 ms nhưng không có bài test query 1,2 giây; alert chỉ theo CPU nên không nhìn thấy pool pending; runbook mặc định tăng replicas mà không kiểm tra DB headroom.

### Action items minh họa

| Phát hiện | Hành động cụ thể | Owner minh họa | Bằng chứng nghiệm thu |
|---|---|---|---|
| CPU throttling che sau chỉ số host rảnh. | Thêm CPU quota/usage/throttle cùng user SLI theo pod. | SRE/observability | Game day pod bị quota, alert đúng mà không nhầm host CPU. |
| OOM xảy ra nhưng chỉ có metric memory used. | Bổ sung cgroup memory events, OOMKilled, restart, GC/heap/native breakdown. | Platform/runtime owner | Test memory pressure an toàn, alert và timeline rõ sự kiện. |
| Pool pending không nằm trong alert. | Instrument active/max/pending, acquisition latency và DB wait. | Backend/DB owner | Inject DB chậm; dashboard phân biệt chờ pool với query time. |
| Scale replicas làm DB connections vượt budget. | Thiết kế global DB connection budget và guard autoscaling. | Platform + DB owner | Load test tăng pod, connection quota không bị vượt. |
| Worker blocked nhưng CPU thấp khiến on-call chọn sai. | Runbook phân biệt RUNNABLE/WAITING/BLOCKED và lock/connection wait. | Application owner | Diễn tập worker starvation, đội xác định đúng điểm nghẽn. |
| Tăng memory limit che leak tạm thời. | Bổ sung retention/allocation test và giới hạn queue/payload. | Runtime owner | So heap-after-GC, RSS và số request theo tải dài, không tăng mãi. |
| Resolved khi pool pending giảm nhưng queue chưa xả. | Recovery checklist gồm E2E, pending, DLQ, reconciliation và cohort. | Service/data owner | Game day pool khỏe nhưng dữ liệu còn lỗi: trạng thái chưa Resolved. |
| Thông báo chỉ nói “CPU cao”. | Mẫu truyền thông theo tác động người dùng và mức chắc chắn. | Communications owner | Diễn tập thông điệp đầu, giảm thiểu, Monitoring và phục hồi đúng mốc. |

Mọi action item cần có **owner thật, thời hạn, mức ưu tiên, ticket theo dõi và test chấp nhận**. “Tăng limit” hay “viết runbook” chưa phải hoàn thành nếu không chứng minh điều đó giảm rủi ro cho người dùng.

## 22. Runbook triage cạn tài nguyên

~~~text
1. XÁC MINH TÁC ĐỘNG
   Logical success, p95/p99, timeout, 5xx/429, queue/data, cohort.

2. ĐỌC LOAD VÀ CAPACITY
   Offered, accepted, completed, goodput, retry, concurrency.

3. XÁC ĐỊNH GIỚI HẠN
   Host vs cgroup quota, memory limit, DB pool/server, FD, threads.

4. TÌM ĐIỂM ĐỢI ĐẦU TIÊN
   CPU scheduler, GC/reclaim, pool acquisition, lock, executor queue.

5. PHÂN BIỆT NGUYÊN NHÂN VÀ HỆ QUẢ
   Traces, change markers, dependency/queue, sample and timestamps.

6. KÍCH HOẠT ĐIỀU PHỐI
   Severity, IC, Technical Lead, SMEs, Communications, Scribe.

7. CHỌN MITIGATION AN TOÀN
   Hypothesis, scope, owner, approver, reversal, expected signals.

8. THỰC HIỆN TỪNG BƯỚC
   Tránh tăng pool/threads/pods vô hạn khi downstream hết headroom.

9. ĐO KẾT QUẢ
   Goodput, tail latency, errors/timeouts, resource pressure, backlog.

10. MONITORING
    Cửa sổ đủ dài, người theo dõi, nhánh tái phát, coverage.

11. RESOLVED / CLOSED
    E2E + dữ liệu + IC decision; thông báo và bàn giao follow-up.

12. HẬU KIỂM
    Blameless postmortem, guardrail, capacity/load/fault game day.
~~~

### Checklist cho người điều phối

- [ ] Đã đo **impact người dùng** trước khi chọn một tài nguyên là bottleneck?
- [ ] Có **định nghĩa điểm đo**, CPU host/quota, RAM RSS/heap/cgroup, loại connection/FD và worker pool?
- [ ] Đã kiểm tra **run queue/throttle** thay vì chỉ CPU utilization?
- [ ] Đã xem **GC, reclaim, OOM events, restart** và phân biệt leak với working set?
- [ ] Đã xem **pool active/max/pending/acquire latency** và DB query/lock hold time?
- [ ] Đã xem **FD limits, socket/connect failures** trước khi tăng connection limits?
- [ ] Đã phân biệt threads **RUNNABLE và WAITING/BLOCKED**, queue/rejected tasks, event-loop lag?
- [ ] Đã đối chiếu **logical demand và retry attempts** để tránh hiểu nhầm nguyên nhân tải?
- [ ] Mọi thay đổi có **owner, người duyệt, scope, rollback, thời điểm kiểm chứng**?
- [ ] Khi scale, đã kiểm tra **downstream headroom, quota và rủi ro data consistency**?
- [ ] CPU/RAM/pool/worker tốt lên có đi kèm **goodput, error, latency, timeout** tốt lên?
- [ ] Queue, DLQ, giao dịch đang chờ và đối soát đã đạt guard?
- [ ] Monitoring có **cửa sổ, người theo dõi, nhóm từng lỗi và điều kiện quay lại ứng phó**?
- [ ] IC xác nhận **Recovered/Resolved dựa trên bằng chứng**, không chỉ khi alert ngừng firing?
- [ ] Truyền thông và postmortem có **owner, nguồn, lịch sử quyết định và bài kiểm chứng cải tiến**?

## 23. Game day: nhận diện đúng loại cạn tài nguyên

Một buổi diễn tập nên mô phỏng **bốn triệu chứng giống nhau ở lớp HTTP nhưng nguyên nhân khác nhau**, trong môi trường được phê duyệt và không gây gián đoạn cho khách hàng thật.

| Vòng diễn tập | Fault injection an toàn | Điều đội trực cần chứng minh |
|---|---|---|
| **CPU** | Giới hạn CPU trên một canary, tác vụ CPU-bound được kiểm soát. | Phát hiện quota/throttling hoặc single-core hot spot; không kết luận từ host CPU. |
| **Memory** | Tăng allocation/working set có giới hạn trong sandbox, không vượt rủi ro OOM ngoài phạm vi. | Phân biệt heap, native, GC và OOM event, dùng containment an toàn. |
| **Connection** | Làm dependency query chậm hoặc giảm pool max trong môi trường test. | Xem pool pending và query duration, không tăng pool vô điều kiện. |
| **Threads** | Mô phỏng long blocking/lock wait hoặc queue executor với giới hạn. | Phân biệt blocked và CPU-bound, tránh tăng threads vô ích. |
| **Combined** | Query chậm tạo pending, worker blocked, retries và CPU logging tăng. | Tìm chuỗi nhân quả, chọn hành động ở điểm nghẽn và theo dõi secondary impact. |

### Tiêu chí thành công

- **Phát hiện đúng tác động** từ kết quả người dùng, không chỉ nguồn tài nguyên.
- **Đặt giả thuyết có bằng chứng**, biết điều gì chưa thể kết luận.
- **Declare và phân quyền đúng** theo severity, IC, technical owner, Comms và Scribe.
- **Không làm hỏng downstream** bằng scale/pool/thread vô hạn.
- **Có rollback, điều kiện đo hiệu quả và kiểm soát dữ liệu** cho mọi mitigation.
- **Không tuyên bố phục hồi sớm** khi queue, timeouts hoặc cohort vẫn lỗi.
- **Viết action items kiểm chứng được** sau khi diễn tập, sửa runbook và dashboard.

Không chạy heap dump lớn, stress CPU, mở hàng nghìn connections hoặc deadlock injection trên production đang phục vụ thật khi chưa có phê duyệt và phương án an toàn tương ứng.

## 24. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| CPU cao = root cause. | Retry/GC/logging có thể là hậu quả của lỗi downstream. | CPU profile, timestamps, logical demand và dependencies. |
| CPU thấp = không thể nghẽn CPU. | Throttling theo quota hoặc một event loop/core bị nóng. | Per-core, quota, runnable queue và event-loop delay. |
| Memory used cao = leak. | Cache và working set có thể hợp lệ. | RSS/heap-after-GC, cgroup events, trend theo workload. |
| Không OOM = không có vấn đề bộ nhớ. | Reclaim/GC pauses có thể làm p99 rất cao. | GC pause, allocation, swap/reclaim, user SLI. |
| Tăng heap/RAM vô hạn. | Không chữa leak và có thể gây pressure cho node. | Xác minh giới hạn, containment và sửa cơ chế retention. |
| Pool đầy nên tăng max ngay. | Query chậm/lock có thể làm DB quá tải hơn. | Pending/acquire wait, connection hold, DB headroom. |
| Nhiều TIME_WAIT = chắc chắn cạn port. | TIME_WAIT là trạng thái TCP thông thường, thiếu bằng chứng exhaustion. | Socket errors, FD/port quota và nguồn kết nối. |
| Tăng threads để xử lý queue nhanh. | Blocked DB/lock không nhả nhanh hơn, memory/context switches tăng. | Thread states, dependency wait và backpressure. |
| Hết alert nghĩa là recovered. | App có thể crash hoặc gateway chặn mọi request. | Synthetic E2E, logical success, sample coverage và dữ liệu. |
| Queue rỗng = toàn bộ công việc đã xong. | Drop/dead-letter có thể làm depth về 0. | Reconciliation, DLQ, outcome và oldest age. |
| Một pod khỏe = toàn dịch vụ khỏe. | Pod/vùng/tenant khác có thể còn lỗi. | Recovery theo cohort và điểm đo đầy đủ. |
| Restart mọi pod cùng lúc. | Cold start, cache stampede, thiếu capacity và mất in-flight. | Rolling containment với guard rollback và dữ liệu. |
| Dump/profiler bằng mọi giá. | Thu thập có thể gây pause, tải hoặc lộ dữ liệu. | Công cụ nhẹ trước, quyền và chính sách cho dữ liệu sâu. |
| Quy lỗi cho on-call “không tăng đủ resources”. | Che bottleneck downstream và điều kiện thiết kế. | Postmortem về headroom, guard, observability và quyết định theo bối cảnh. |

## 25. Bài tập tự kiểm tra và đáp án

### Bài 1 — CPU node rảnh nhưng container chậm

Node có 32 cores, tổng CPU host mới dùng 40%. Pod checkout bị giới hạn 0,5 core, thường xuyên có throttled periods và runnable queue tăng khi p99 xấu. Có thể loại trừ CPU saturation không?

**Đáp án:** **Không.** Pod có thể bị **CPU quota throttling** dù node còn rảnh. Đối chiếu usage theo core/quota, throttling, per-core/hotspot và user latency; tăng quota/scale chỉ sau khi xác minh scheduling và downstream headroom.

### Bài 2 — CPU thấp, connection pool đầy

CPU app 35%, pool DB active=40/40, pending=180, acquisition p95=2 giây, DB query duration tăng từ 50 lên 900 ms. Nút chờ cần xử lý trước là gì?

**Đáp án:** **DB connection acquisition và thời gian giữ connection**. Kiểm tra query/lock, transaction duration, DB capacity, retries. Không mặc nhiên tăng CPU hoặc pool max; query chậm có thể khiến pool bão hòa.

### Bài 3 — Memory dùng 85% có phải leak?

Service cache-heavy dùng RAM 85% limit nhiều ngày, không OOM, GC bình thường và latency/goodput đạt SLO. Có thể kết luận memory leak không?

**Đáp án:** **Không đủ căn cứ.** Memory cao có thể là working set/cache hợp lệ. Cần xem RSS, heap-after-GC, trend sau traffic, cgroup events và memory pressure; không declare chỉ vì utilization cao nếu chưa có tác động/rủi ro đáng kể.

### Bài 4 — Heap ổn nhưng pod OOMKilled

JVM heap chỉ khoảng 50% Xmx nhưng container OOMKilled liên tiếp. Điều gì nên xem?

**Đáp án:** **RSS và vùng ngoài heap** như direct/native buffers, thread stacks, mmap, cgroup memory limit/events, memory leak/burst allocation. Heap used không đại diện toàn bộ memory của process/container.

### Bài 5 — Threads hết nhưng CPU thấp

Pool 32/32 threads active, pending tasks tăng; thread dump cho thấy 27 threads WAITING khi mượn DB connection, CPU vẫn 30%. Tăng max threads lên 128 có đúng không?

**Đáp án:** **Không phải bước đầu an toàn.** Chờ DB connection là bottleneck; thêm threads tạo thêm waiters và có thể tăng memory/DB load. Cần kiểm tra pool pending, query/connection hold và hạn chế in-flight.

### Bài 6 — Active threads 32/32 nhưng CPU cao

Executor 32/32 active, queue tăng, nhiều thread RUNNABLE và CPU quota chạm trần; profiler cho thấy nén payload đồng bộ. Hướng điều tra khác bài 5 ra sao?

**Đáp án:** Có bằng chứng **CPU-bound work**. Kiểm tra tính cần thiết/chi phí nén, cấu hình rollout, CPU limits/throttling, scale ở tầng có headroom hoặc giảm tải. Chưa đủ căn cứ kết luận DB pool cạn.

### Bài 7 — FD exhaustion hay DB pool?

Ứng dụng báo “Too many open files”, DB pool chỉ active 5/40, nhưng process open FD gần soft limit. Cần nhận diện kiểu cạn nào?

**Đáp án:** **File descriptor exhaustion** có thể không liên quan pool DB. Kiểm tra loại FD (socket/file/pipe), tốc độ tăng, limits và resource lifetime. Không tăng DB pool để xử lý lỗi này.

### Bài 8 — Nhiều TIME_WAIT có chứng minh cạn port?

Node có hàng nghìn TCP sockets ở TIME_WAIT nhưng không có connect errors, FD còn dư và ứng dụng hoạt động bình thường. Có thể khẳng định hết ephemeral ports không?

**Đáp án:** **Không.** TIME_WAIT là trạng thái TCP bình thường. Cần bằng chứng lỗi kết nối, quota/port range, NAT table/FD usage và phạm vi namespace trước khi gắn nhãn port exhaustion.

### Bài 9 — Tính công suất theo workers

Một executor đồng bộ có 20 workers, mỗi request giữ worker trung bình 0,5 giây, giả định không có bottleneck khác và hoạt động ổn định. Ước lượng năng lực lý thuyết theo mô hình đơn giản?

**Đáp án:** \(20/0,5 = 40\) requests/s. Đây là **ước lượng có giả định**; code async, phân bố latency, contention và queue có thể làm thực tế khác.

### Bài 10 — Scale app và tổng DB connections

Một ứng dụng có 5 pods × max 40 DB connections/pod. Nếu scale lên 10 pods và giữ max 40, mức tối đa có thể yêu cầu là bao nhiêu? Vì sao phải cân nhắc?

**Đáp án:** Từ tối đa **200 lên 400 connections**. Có thể vượt server quota hoặc tăng lock/IO contention; phải kiểm tra DB budget và hành vi query trước khi scale.

### Bài 11 — Pod restart làm memory đẹp hơn

Sau OOMKilled, memory metric pod mới giảm mạnh và CPU thấp, nhưng synthetic checkout thất bại. Có thể báo Resolved?

**Đáp án:** **Không.** Memory giảm vì process mới chưa tải workload, không chứng minh kết quả người dùng. Kiểm tra readiness thực, restarts, E2E, timeout/goodput và dữ liệu.

### Bài 12 — Pool pending đã về 0

Sau khi gateway bật rate limit nghiêm ngặt, pool pending=0 nhưng 35% checkout hợp lệ bị 429. Incident đã khôi phục?

**Đáp án:** **Chưa.** Backend được bảo vệ nhưng người dùng vẫn bị từ chối nhiều. Đây có thể là **giảm thiểu một phần**, phải ghi rejection/goodput và tiếp tục phục hồi capacity hoặc cơ chế phục vụ an toàn.

### Bài 13 — Phân biệt leak và nhu cầu theo tải

Heap tăng khi in-flight tăng từ 100 lên 1.000, nhưng giảm trở lại sau khi queue xả và GC. Có thể gọi đây là leak chắc chắn?

**Đáp án:** **Không.** Đó có thể là working set theo concurrency. Leak cần bằng chứng về đối tượng giữ lại hoặc memory tăng không giải phóng tương xứng sau workload, xét heap/native và GC theo thời gian.

### Bài 14 — Xác định mốc thời gian

Incident bắt đầu ảnh hưởng lúc 10:03, detected 10:05, declared 10:07, rollback lúc 10:18, vào Monitoring 10:32, recovered 10:47, thông báo 10:52 và Closed 11:00. Detection delay và thời gian từ impact start đến recovered?

**Đáp án:** Detection delay **2 phút**; khoảng 10:03–10:47 là **44 phút**. Các mốc rollback, thông báo và Closed phải lưu riêng, không tự cộng vào downtime.

### Bài 15 — Bốn cảnh báo trong cùng một incident

Trong một đợt checkout suy giảm, CPU retry tăng, memory allocation tăng, DB pool pending cao và nhiều worker blocked. Có nên mở bốn incident chỉ vì bốn alert?

**Đáp án:** **Không mặc nhiên.** Nếu cùng đợt tác động cần điều phối, dùng một incident với workstream/owners tương ứng, điều tra chuỗi nguyên nhân–hệ quả. Nếu phát hiện tác động độc lập hoặc secondary incident cần phạm vi/recovery riêng, mới cân nhắc tách theo policy.

## 26. Kết luận

**Nhận diện cạn tài nguyên là tìm giới hạn đang ngăn công việc có ích hoàn thành, không phải tìm biểu đồ nào có phần trăm cao nhất.** CPU có thể bị quota throttling; bộ nhớ có thể tạo GC/reclaim hoặc OOM; connection pool có thể hết vì mỗi query giữ connection quá lâu; worker threads có thể đứng chờ DB hoặc lock dù CPU còn rảnh. Mỗi hiện tượng cần **tín hiệu bão hòa, hàng chờ, lỗi và bằng chứng tác động người dùng** để kết luận.

Khi ứng phó, hãy đo theo chuỗi **client → gateway → application → pool/worker → dependency → kết quả nghiệp vụ**, ghi giả thuyết và quyết định theo thời điểm, đồng thời lựa chọn thay đổi có người chịu trách nhiệm, đường lui và tiêu chí kiểm chứng. Không tăng CPU, RAM, pool hoặc thread count vô hạn mà bỏ qua **downstream headroom, retry, dữ liệu và những nhóm người dùng bị ảnh hưởng**.

Incident Commander chỉ xác nhận phục hồi khi **latency, goodput, errors, resource pressure, queue và kết quả nghiệp vụ** đạt tiêu chí theo phạm vi thực; sau đó dùng postmortem không đổ lỗi, runbook, capacity planning và game day để làm giảm nguy cơ cạn tài nguyên trong những lần tăng tải tiếp theo.
