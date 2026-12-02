# Tìm nút thắt CPU, mạng, bộ nhớ, IOPS và ứng dụng nhận

> **Chương:** Hiệu năng và dung lượng  
> **Phạm vi:** RabbitMQ AMQP 0-9-1 với Java/Spring AMQP, classic queue, quorum queue, cluster, Linux/container/Kubernetes và hệ thống giám sát. Các ngưỡng, IP, cấu hình và kết quả trong bài là **ví dụ minh họa**, không phải số liệu thực nghiệm hay giới hạn mặc định được RabbitMQ bảo đảm.

## 1. Bài toán: queue đang tăng, nhưng lỗi nằm ở đâu?

Một hệ thống xử lý đơn hàng dùng RabbitMQ có 3 node. Trong 15 phút cao điểm, producer gửi khoảng 8.000 message/giây nhưng consumer chỉ hoàn thành 5.000 message/giây. `messages_ready` tăng liên tục. Nhóm phát triển đề xuất thêm CPU cho broker, nhóm vận hành muốn tăng RAM, đội backend muốn tăng số consumer và bộ phận hạ tầng nghi ngờ disk IOPS.

**Không thể chọn cách sửa chỉ từ biểu đồ queue depth.** Cùng triệu chứng backlog tăng có thể xuất phát từ:

- Queue leader đang bão hòa **một scheduler/CPU core**, dù tổng CPU cluster còn thấp.
- Disk fsync chậm do persistent messages, quorum write-ahead log hoặc storage chia sẻ.
- Broker gặp **memory/disk alarm**, chặn publisher và làm publisher confirm chậm.
- Network/Load Balancer bị nghẽn, RTT cao, TCP retransmit hoặc connection liên tục bị cắt.
- Consumer có quá ít worker, database pool chật, downstream HTTP API chậm hoặc retry vô hạn.
- Prefetch/ACK policy khiến message nằm lâu ở `unacked` thay vì ở `ready`.
- Load generator hoặc publisher bị giới hạn trước cả broker.

**Mục tiêu bài học:** xây một quy trình có thể lặp lại để **tìm bằng chứng → lập giả thuyết → làm phép thử phân biệt → sửa đúng nút thắt → đo lại toàn bộ SLO**.

Bạn sẽ biết đo đồng thời throughput, p95/p99 latency, message flow, CPU, memory, IOPS, network và thành công nghiệp vụ; hiểu đặc điểm của từng loại queue; sử dụng RabbitMQ CLI, Management API, Prometheus, lệnh hệ điều hành, PerfTest và instrumentation Spring AMQP.

## 2. Nút thắt là tài nguyên giới hạn thông lượng ở một điểm cụ thể

Một **bottleneck** là công đoạn giới hạn năng lực hoàn thành của hệ thống trong một workload đã định nghĩa. Khi một tầng xử lý chậm hơn tầng trước, công việc tích tụ hoặc upstream bị backpressure.

```mermaid
flowchart LR
    P["Producer / Outbox"] --> PUB["AMQP publish + confirms"]
    PUB --> EX{{"Exchange / Routing"}}
    EX --> Q[("Queue / Disk / Replication")]
    Q --> C["Consumer + Prefetch"]
    C --> DB["DB / API / Business commit"]
    DB --> ACK["Consumer ACK"]
    ACK -. "ACK về broker" .-> Q
```

Nút thắt có thể **di chuyển** sau mỗi lần tối ưu: tăng consumer concurrency làm nghẽn database; nâng disk IOPS làm queue leader CPU bão hòa; tăng queue partition làm mạng intra-cluster chịu thêm tải. Không có “bottleneck RabbitMQ” cố định cho mọi khối lượng công việc.

| Vấn đề người dùng nhìn thấy | Đặc trưng cần phân biệt |
| --- | --- |
| Publish được nhưng tiêu thụ chậm | Ready/Unacked tăng, ACK/business success thấp |
| Producer bị chậm | Confirm latency tăng, pending confirms tăng, connection blocked, network/CPU producer |
| Giao message bị giật cục | Queue delivery/ACK bị ngắt, burst, connection churn, consumer prefetch |
| Thông lượng vẫn cao nhưng p99 xấu | Tail latency do disk/GC/downstream/queue waiting |
| Tăng node nhưng throughput không tăng | Hot queue leader, client load imbalance, shared disk/DB bottleneck |
| “Không thấy lỗi” nhưng SLO không đạt | Sai đơn vị/đối tượng đo, thiếu business metric, timeout bị bỏ khỏi histogram |

**Định nghĩa điểm cuối:** Nếu SLO là số đơn hàng đã commit/s, metric `basic.publish` hoặc `basic.deliver` không thay thế được số **business success**. Việc tìm nút thắt cần gắn với thành công thực, không chỉ với số message được broker giao.

## 3. Chốt workload, baseline và ngưỡng trước khi điều tra

Đầu tiên cố định khoảng thời gian và phạm vi:

1. **Workload:** loại event, payload p50/p95/p99, rate và burst, fanout, số queues/exchanges, queue type, replica count, TLS, persistent messages.
2. **Producer:** số instance/connection/channel, confirm mode, outstanding window, message batching, outbox/retry.
3. **Consumer:** số instance, `@RabbitListener` concurrency, prefetch, ACK mode, batch, CPU và DB connection pool.
4. **Hạ tầng:** RabbitMQ/Erlang version, node resources, disk type/IOPS, network bandwidth, region/AZ, vhost, leader placement.
5. **SLO:** confirmed publish/s, queue wait p99, processing p99, end-to-end p99, backlog drain time, mất dữ liệu/duplicate được phép, N-1 behavior.

| Tín hiệu | Thời điểm bình thường | Lúc lỗi (giả định) | Nhận xét |
| --- | ---: | ---: | --- |
| Producer confirmed publish | 5.000/s | 8.000/s | Producer có thể đẩy nhanh hơn consumer |
| Queue enqueue | 5.000/s | 8.000/s | Chỉ đúng nếu exchange route 1:1 |
| Consumer ACK | 5.000/s | 5.000/s | Consumer có vẻ chạm trần công suất |
| Ready | ~100 | Tăng 180.000 sau 60 giây | Nút thắt tồn tại, chưa biết tầng nào |
| Unacked | ~200 | 2.000 | Có thể gần trần prefetch × consumers |
| DB p99 | 40 ms | 600 ms | Có bằng chứng hướng tới downstream |
| Broker CPU trung bình | 30% | 35% | **Không đủ loại trừ** một queue replica nóng |

Các số chỉ là ví dụ để phân tích. Ghi **timestamp, timezone, run ID và deployment changes**; so những đồ thị cùng khoảng đo và cùng queue/vhost. Không so publish rate toàn cluster với ACK rate của một queue fanout.

### 3.1. Đo cả rate và state

- **Counter rate:** publish, delivery, consumer ACK, redelivery, publisher confirms, I/O reads/writes, network bytes.
- **Gauge:** `messages_ready`, `messages_unacknowledged`, number of consumers, RAM used, disk free, pending confirms, connection count.
- **Latency distributions:** p50/p95/p99 confirm, queue waiting, consumer processing, database query và end-to-end.
- **Error signals:** timeout, NACK, unroutable returns, memory/disk alarm, reconnect, retries và DLQ.

Không dùng `rate()` với `messages_ready` vì đây là gauge; cũng không suy “delivery/s > publish/s = broker gửi trùng” khi có fanout, backlog drain hoặc redelivery.

## 4. Bảng nhận diện nhanh bottleneck theo dấu vết

| Nghi vấn | Bằng chứng nên cùng xuất hiện | Dấu hiệu phản chứng / phép thử |
| --- | --- | --- |
| CPU queue leader | Một scheduler/core rất bận, queue process có nhiều reductions/mailbox, các node khác rảnh | Chia tải sang nhiều queues/leader, xem throughput có tăng |
| CPU tổng node | `beam.smp` dùng nhiều core, run queue tăng, per-node latency tăng | Giảm TLS/connection churn hoặc giảm routing fanout rồi đo |
| Network | NIC throughput sát khả năng thực, retransmits/drops, RTT tăng, outgoing pending tăng | Dùng payload nhỏ hoặc chuyển generator gần broker, xem latency đổi |
| RAM | Memory alarm, `mem_used` sát watermark, connection blocked; tăng do nhiều queue/connection/backlog | `memory_breakdown`, giảm tải/buffer trong lab; xác minh alarm clear |
| Disk IOPS/fsync | `await`/I/O latency cao, disk queue dài, confirm p99 tăng, write/sync time tăng | Đổi storage IOPS/latency trên lab, giữ workload khác cố định |
| Consumer/DB | Ready/Unacked tăng, ACK thấp, consumer timer/DB pool p99 tăng, broker còn headroom | Chạy consumer giả cực nhẹ hoặc tăng DB capacity có kiểm soát |
| Publisher/load generator | CPU producer 100%, confirm window đầy, broker nhàn | Thêm publisher host, profile Java/GC, kiểm tra limit tạo tải |
| Retry loop | Redelivery rất cao, business success không tăng, poison message lặp | Bounded retry/DLQ; xem good-message throughput hồi phục |
| Routing/topology | Publish in cao nhưng queue không nhận; returns/unroutable tăng | Kiểm tra exchange/binding/vhost/mandatory |

**Một tín hiệu đơn lẻ hiếm khi đủ kết luận.** Ví dụ CPU thấp và `iowait` cao có thể cho thấy tiến trình đang chờ disk; network throughput cao có thể là **hậu quả** của fanout hoặc retry, không hẳn là nguyên nhân gốc.

## 5. Thu thập dữ liệu đúng tầng và tránh phép đo gây tải

Có ba tầng cần giám sát đồng thời:

| Tầng | Công cụ thích hợp | Những thứ cần ghi |
| --- | --- | --- |
| OS/VM/container | Node exporter, `top`, `pidstat`, `iostat`, `sar`, `ss`, cgroup metrics, cloud monitoring | CPU user/system/iowait, RSS/cache, disk latency/IOPS, NIC và TCP retransmits |
| RabbitMQ node, queue và connection | Management UI/API, `rabbitmq-diagnostics`, Prometheus Plugin, `rabbitmq_top` | Message flows, memory/disk alarms, scheduler run queue, memory breakdown, I/O time, queue metrics |
| Java/Spring AMQP + DB | Micrometer/OpenTelemetry, JVM GC, Spring listener metrics, JDBC pool, DB slow query log | Confirm p99, in-flight publish, listener success/exception, processing p99, connection pool wait |

Các lệnh dưới đây **chỉ đọc trạng thái** và cần quyền tương ứng tại broker hoặc host:

```bash
# Trên một RabbitMQ node, kiểm tra nhanh node/cluster/queue.
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmqctl cluster_status
rabbitmqctl list_queues -p "perf.lab" \
  name type messages_ready messages_unacknowledged consumers

# Trên Linux host (các tiện ích cần cài theo distro).
top
vmstat 1
iostat -xz 1
sar -n DEV 1
ss -s
df -h
```

Không giả định có `pidstat`, `iostat` hoặc `sar` trong container tối giản. Với Kubernetes, dùng host monitoring/Node exporter và số liệu cgroup; `kubectl top` không cho biết IOPS/fsync latency. Xem metric từ **nơi có tài nguyên thực** (disk của node hoặc volume provisioner), không chỉ Pod CPU.

### 5.1. Ghi nhận metadata để tái lập

Mỗi kết quả đo cần kèm: tên cluster/node, vhost/queue, queue type, replicas, leader placement, payload, producer/consumer counts, prefetch, confirms, ACK mode, TLS, disk class, rate target, rate đạt, window và phần trăm timeout.

Đo theo cửa sổ ít nhất vài khoảng scrape; RabbitMQ khuyến nghị production scrape Prometheus theo chu kỳ vừa phải (thường 15–30 giây, tùy hệ thống) và không thường xuyên poll từng queue/channel qua Management API. Monitoring quá dày cũng có thể **tự tạo CPU bottleneck**.

## 6. Tìm nút thắt CPU: nhìn một core, scheduler và hot queue

Một queue replica có **đường xử lý nóng giới hạn ở một CPU core**. Vì vậy, trên node 16 vCPU, một queue rất bận có thể chạm trần của một scheduler/core trong khi **CPU trung bình chỉ vài phần trăm đến vài chục phần trăm**. Đây là lý do sai lầm khi chỉ xem tổng CPU cluster.

Dấu vết thường gặp:

- Một queue/leader có publish hoặc delivery rate chạm trần ổn định khi tăng load.
- Một hoặc vài Erlang schedulers rất bận; Erlang run queue tăng, queue process có nhiều reductions/mailbox.
- Các node khác nhàn; thêm consumer vào **cùng một queue** không tăng throughput tương ứng.
- Confirm/queue latency tăng nhưng disk/network chưa thấy saturation.
- Thêm CPU vào node không tỷ lệ thuận throughput khi giới hạn nằm trên một queue replica.

### 6.1. Đọc CPU đúng ở OS và BEAM

```bash
# Trên Linux, thay PID bằng PID thật của beam.smp đã được xác minh.
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head
top -H -p <BEAM_PID>

# RabbitMQ: breakdown thời gian và top Erlang processes ở môi trường có quyền.
rabbitmq-diagnostics status
rabbitmq-diagnostics observer
```

`top -H` cần PID thật, không chạy nguyên chuỗi `<BEAM_PID>`. `observer` là công cụ chẩn đoán interactive, có thể tạo overhead; chỉ dùng trong thời gian ngắn và theo chính sách vận hành.

Cần phân biệt:

- **CPU usage:** `beam.smp` thực sự chiếm core để xử lý Erlang scheduling, TLS, routing, garbage collection.
- **Run queue:** các Erlang processes runnable đang chờ scheduler, nhưng cần tương quan với CPU, I/O và pattern thời gian để suy luận nguyên nhân.
- **System iowait:** CPU có vẻ rảnh do tiến trình chờ disk, **không phải** cứ tăng CPU là giải quyết.
- **CPU throttling trong Kubernetes:** container có CPU limit bị throttled dù node host chưa bão hòa; kiểm tra `container_cpu_cfs_throttled_seconds_total`/cgroup metrics theo phiên bản.
- **Connection churn/TLS handshakes:** tạo/đóng nhiều TCP/TLS connection có thể làm CPU cao mà message rate không tăng.

### 6.2. Phép thử xác nhận CPU hot queue

Trên cluster lab, giữ nguyên payload, persistence, confirms, consumer ACK và disk:

1. Tăng publish rate một queue từ thấp lên cao; ghi publish confirmed/s, ACK/s, p99, CPU/scheduler, disk và NIC.
2. Khi throughput không tăng mà queue process nóng, tạo **N queue độc lập** với producer routing ổn định theo hash của `orderId`.
3. Phân phối queue leaders trên các node và tạo cùng tổng traffic.
4. Kiểm tra throughput tổng có tăng, p99 giảm và CPU được sử dụng đều hơn không.
5. Quan sát tác động ordering/partitioning; **không** tự chuyển một queue production sang nhiều queue nếu yêu cầu giữ thứ tự toàn cục chưa được đánh giá.

**Giải pháp có thể phù hợp:** sharding workload qua nhiều queues, phân bố leader, giảm routing/priority overhead, tối ưu TLS/connection count, hoặc dùng streams/partitioned streams khi use case phù hợp. Chỉ tăng số consumer trên một queue **không chắc** khắc phục giới hạn core của queue leader.

## 7. Nút thắt ở application CPU khác CPU broker

Một producer Java có thể bão hòa CPU vì JSON serialization, compression, encryption, GC hoặc tạo quá nhiều object, trong khi broker CPU thấp. Một consumer có thể bị giới hạn bởi decode/validation/cryptography hoặc business logic.

| Quan sát | Nghi vấn | Phép thử |
| --- | --- | --- |
| Publisher CPU 100%, broker nhàn, publish rate không lên | Serialization/GC, synchronous confirm hoặc client load generator | Java Flight Recorder/async-profiler và kiểm tra outstanding confirms |
| Listener JVM CPU cao, DB nhanh | Business logic/JSON/crypto, GC | Profile CPU, GC pause, phân tích stack |
| GC pause p99 cao, ACK rate nhấp nhô | Heap pressure/allocations, batch size quá lớn | GC logs, allocation profile, listener timer |
| CPU thấp nhưng threads chờ | DB pool, socket/read timeout, lock contention | Thread dump, Hikari metrics, downstream spans |
| Node CPU cao nhưng ứng dụng nhàn | RabbitMQ queue leader/replication/routing | Node/queue/scheduler metrics, đổi topology test |

**Đừng tăng số broker node trước khi đo JVM consumer và DB pool.** Hệ thống có thể chậm ở downstream dù broker hoàn toàn đủ capacity.

## 8. Nút thắt mạng: byte/s, RTT, retransmit và đường liên node

RabbitMQ chuyển dữ liệu trên nhiều đường mạng:

```mermaid
flowchart LR
    P["Publisher"] -->|"AMQP/TLS ingress"| A["Node A: connection"]
    A -->|"route / replicate nội cluster"| B["Node B: queue leader"]
    B -->|"replica replication"| C["Node C: follower"]
    B -->|"AMQP delivery/TLS egress"| CON["Consumer"]
```

Đường mạng có thể bị giới hạn ngay khi broker CPU và disk còn dư:

- **Băng thông:** NIC, cloud egress quota, pod CNI, overlay/VXLAN hoặc LB throughput.
- **RTT/packet loss:** đặc biệt ảnh hưởng publisher chờ confirms đồng bộ, flow control và các consumer có prefetch quá thấp.
- **TCP retransmits:** packet loss, NIC errors, buffer bloat hoặc network path không ổn định.
- **Nhiều hop giữa node:** producer kết nối A nhưng queue leader ở B và replica C; fanout/retry tạo thêm network traffic.
- **Connection churn:** LB idle timeout, firewall reset, hostname/DNS đổi hoặc heartbeat timeout.
- **TLS:** certificate handshake và encrypt/decrypt chiếm CPU; TLS không thay thế network capacity.

### 8.1. Tính bandwidth sơ bộ nhưng không nhầm với nhu cầu thật

Một đường mạng `1 Gbit/s` có trần lý thuyết:

```text
1.000.000.000 bit/s / 8 = 125.000.000 byte/s
                              ≈ 119,21 MiB/s

Nếu payload 4 KiB và publish 10.000 message/s:
  Ingress body-only ≈ 39,06 MiB/s
```

Đây là **body-only**, chưa gồm AMQP framing, TLS/TCP/IP overhead, routing fanout, consumer egress, quorum replication hay retransmits. Nếu cùng một NIC xử lý cả ingress và nhiều egress, tải hai chiều có thể khác xa 39 MiB/s. Hãy đo thật theo giao diện mạng và giới hạn nhà cung cấp cloud.

**Bandwidth-delay product:** Khi RTT cao, để sử dụng tốt băng thông phải cho phép đủ dữ liệu in-flight. Publisher đồng bộ chờ từng confirm, consumer prefetch quá nhỏ hoặc TCP buffers quá nhỏ có thể làm throughput thấp dù đường truyền còn băng thông.

### 8.2. Thu thập số liệu mạng

```bash
# Linux host; chỉ đọc thống kê, không sửa mạng.
sar -n DEV 1
sar -n TCP,ETCP 1
ip -s link
ss -ti
ss -s

# Từ phía broker/admin đã được cấp phép:
rabbitmqctl list_connections name user vhost state peer_host
rabbitmq-diagnostics -s listeners
```

Cần ghi TCP `retransmits`, packet drops, NIC errors, RTT, connection resets, network in/out bytes/s và kết nối bị broker chặn. Nếu ứng dụng dùng TCP load balancer, đo **cả hai phía LB**; backend health pass không chứng minh đã có AMQP end-to-end throughput.

### 8.3. Phép thử phân biệt network với broker CPU/disk

Trên môi trường được phép:

1. Chạy cùng một payload/rate giữa publisher–broker ở cùng zone rồi khác zone, giữ cấu hình RabbitMQ và queue type.
2. Đo publish-to-confirm p95/p99, broker CPU, disk wait và network retransmits.
3. Thử payload kích thước khác nhau (1 KiB, 8 KiB, 64 KiB) nhưng giữ **tổng byte/s hoặc tổng msg/s** theo mục tiêu thí nghiệm.
4. Nếu p99 tăng chủ yếu theo RTT khi chờ confirm đồng bộ, thử **confirm window hữu hạn có nhiều publish in-flight**, không tắt confirms.
5. Nếu throughput sát giới hạn NIC/egress và retransmits tăng, xử lý phân đoạn mạng, giới hạn hạ tầng, fanout/retry hoặc bố trí workload; không mặc định thêm RAM giải quyết.

Dùng `iperf3` hoặc `tc netem` **chỉ trong network lab có quyền và phạm vi rõ**, vì tạo traffic/packet loss chủ động có thể ảnh hưởng dịch vụ khác. Không mở cổng Erlang distribution ra Internet để “giảm hop”.

## 9. Nút thắt bộ nhớ: memory alarm, BEAM RSS, page cache và leak

RabbitMQ có cơ chế `vm_memory_high_watermark` để bảo vệ node khi footprint tăng. Theo tài liệu hiện hành, ngưỡng tương đối mặc định thường là **60%** RAM được RabbitMQ nhận biết. Khi node kích hoạt **memory alarm**, publisher connections trong cluster có thể bị chặn để giảm áp lực; hiệu ứng đi kèm có thể là confirm latency tăng, producer pending tăng và throughput publish giảm.

**Memory watermark không phải hard cap**: bộ nhớ thực tế có thể vượt ngưỡng trước khi hệ thống phản ứng. Trên Kubernetes/container, RabbitMQ khuyến nghị **absolute memory threshold** vì việc phát hiện giới hạn cgroup/host có thể không luôn phản ánh đúng khả năng sử dụng.

### 9.1. Không đồng nhất mọi dạng memory

| Khái niệm | Đo ở đâu | Diễn giải |
| --- | --- | --- |
| RabbitMQ `mem_used` | Node status / HTTP API / Prometheus | Footprint theo chiến lược tính bộ nhớ đã cấu hình |
| `mem_limit` | RabbitMQ | Watermark kích hoạt alarm, **không phải dung lượng tối đa** |
| RSS của `beam.smp` | OS/process metrics | Bộ nhớ vật lý resident của tiến trình |
| Erlang allocator reserved/allocated | Runtime/memory breakdown | Có thể khác phần “currently used” |
| Kernel page cache | OS/cgroup | Cache filesystem, đặc biệt quan trọng với streams |
| Kubernetes memory working set | cgroup/container exporter | Cần đọc cùng RSS, page cache và OOM events |
| Java consumer heap | JVM metrics | Tách hoàn toàn với RabbitMQ node RAM |
| Outstanding confirms/outbox | Application | Bộ đệm của publisher, không đo bằng queue Ready |

Một cache lớn không tự chứng minh memory leak. RabbitMQ streams/quorum/classic v2 có thể dùng disk/page cache nhiều hơn cách hiểu cũ “mọi message nằm hết trên heap”. Hãy **kiểm tra memory breakdown và xu hướng** trước khi xóa queue hoặc tăng watermark.

### 9.2. Lệnh điều tra memory, alarm và connection

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmqctl list_connections name state user vhost

# Linux host: phân biệt RAM và page cache.
free -h
cat /proc/meminfo
vmstat 1
```

Xác định memory tăng cùng biến nào:

- **Connections/channels/queues tăng:** có thể rò rỉ topology/client connection, nhiều channel hoặc polling/monitoring quá dày.
- **Ready/backlog tăng:** producer vào nhanh hơn consumer, phần metadata/buffer tăng; không mặc định toàn bộ body ở heap.
- **Unacked tăng:** prefetch cao, consumer không ACK, channel giữ delivery; một phần trạng thái nằm ở broker.
- **Memory tăng theo thời gian dù traffic/queue count không đổi:** cần đọc breakdown và process/ETS stats để xác nhận leak hoặc allocator behavior.
- **Page cache lớn nhưng còn reclaimable:** chưa chắc xấu; xem memory pressure, PSI, major page faults và disk I/O khi cache bị thu hồi.
- **OOMKill trong cgroup dù broker chưa alarm:** kiểm tra ngưỡng absolute, cgroup limit, hiệu lực cấu hình và container runtime.

### 9.3. Sửa theo nguyên nhân, không nâng watermark mù quáng

| Nguyên nhân | Cách giảm áp lực có kiểm chứng |
| --- | --- |
| Consumer chậm kéo dài | Sửa bottleneck DB/API; kiểm soát incoming rate, prefetch, concurrency |
| Kết nối/channel tăng liên tục | Dùng connection pooling/caching đúng; sửa leak, heartbeat và reconnect |
| Backlog giữ quá dài | Phân định retention/TTL/DLQ, capacity disk và backpressure theo hợp đồng an toàn |
| Quá nhiều queue/metadata | Xem lại topology, giới hạn provisioning, gom workloads phù hợp |
| Trần cgroup thấp | Tăng resource request/limit có đo đạc; dùng absolute watermark phù hợp |
| Publisher buffer/outbox lớn | Bounded outstanding confirms, retry có backoff và quota ứng dụng |

**Không** nâng `vm_memory_high_watermark` gần 100% để “làm alarm biến mất”. Điều đó tăng nguy cơ OOM kill và có thể khiến sự cố nặng hơn. Không xóa message/backlog nếu nghiệp vụ không cho phép mất dữ liệu.

## 10. Nút thắt disk: IOPS, bandwidth, fsync latency và disk alarms

Persistent messages, quorum queue replication, streams và nhiều queue có backlog tạo tải disk. Disk bottleneck có thể khiến CPU trông **không bận**, do tiến trình đang đợi thao tác lưu trữ.

Ba khái niệm khác nhau:

- **IOPS:** số thao tác đọc/ghi mỗi giây.
- **Disk throughput:** byte/s đọc/ghi; payload lớn thường bị giới hạn theo throughput.
- **I/O latency/fsync:** thời gian hoàn tất read/write/sync; một hàng đợi có thể bị chậm vì p99 fsync cao dù IOPS chưa đạt “trần” được quảng cáo.

```text
Hai workload cùng 100 MiB/s ghi body:
  - message nhỏ, rất nhiều write/sync ops → dễ chịu giới hạn IOPS
  - message lớn, ít ops hơn              → dễ chịu giới hạn throughput

Cả hai vẫn có thể bị giới hạn bởi p99 fsync hoặc quorum replication.
```

Quorum queue dùng cơ chế replication/consensus và write-ahead log; khi disk chậm, publisher confirm latency có thể tăng. Streams có retention, segment và page cache; đo I/O phù hợp kiểu dữ liệu. Disk free thấp kích hoạt `disk_free_limit` alarm và có thể **block publishing**; disk free cao **không** chứng minh disk IOPS còn dư.

### 10.1. Dữ liệu cần quan sát

| Nguồn | Metric/tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Linux `iostat -xz 1` | `r/s`, `w/s`, `rkB/s`, `wkB/s` | IOPS và throughput thiết bị |
| Linux `iostat` | `r_await`, `w_await`, `aqu-sz` | Latency và queue depth disk |
| Linux `iostat` | `%util` | Tham khảo mức bận, **không** dùng riêng trên NVMe/multiqueue |
| Cloud volume | Provisioned IOPS, burst credits, throttling, latency | Giới hạn bởi storage service thay vì CPU |
| RabbitMQ node | `disk_free`, `disk_free_limit`, disk alarm | Hết khả năng lưu thêm, resource protection |
| RabbitMQ persister metrics | Read/write/sync ops, bytes, time counters | Dấu vết disk I/O do broker báo |
| Queue metrics | Ready, Unacked, publish/ACK, quorum state | Đơn vị công việc nào đang gây I/O |

Trong Linux, `await` là thống kê thời gian I/O hoàn tất của **thiết bị được đo**, không đồng nghĩa p99 fsync tại RabbitMQ; nó có thể che tail và chứa thời gian queueing. `%util=100` trên storage NVMe/multiqueue không đủ chứng minh “disk đã hết khả năng”; cần đối chiếu latency, throughput, IOPS, cloud throttling và p99 ứng dụng.

### 10.2. Lệnh read-only trên node

```bash
iostat -xz 1
df -h
lsblk -o NAME,TYPE,SIZE,ROTA,MOUNTPOINT

rabbitmq-diagnostics status
rabbitmqctl list_queues -p "perf.lab" \
  name type messages_ready messages_unacknowledged
```

Trong Kubernetes, đĩa có thể do network block storage provisioner cấp cho PVC; `iostat` bên trong container không cho thấy đúng volume backend. Cần xem cloud disk latency/IOPS, Node exporter trên host và cấu hình storage class.

### 10.3. Phép thử xác nhận disk bottleneck

Trên cluster test:

1. Chạy PerfTest với payload/persistence/confirms/queue type giống production và đo confirm p99, ACK, throughput, node disk metrics.
2. Giữ tổng msg/s cố định, thay payload size để xem throughput/latency bám theo bytes/s hay IOPS.
3. Giữ workload cố định, tăng disk throughput/IOPS **ở môi trường lab** hoặc thay volume class để xem p99/throughput cải thiện không.
4. Với quorum queue, đo **mọi replica node** và đường liên node, không chỉ node client kết nối.
5. Chạy đủ lâu để thấy WAL/segment/compaction, page cache behavior và queue backlog; test 15 giây thường chưa đủ.

Giảm số `fsync` bằng cách tắt publisher confirms hoặc sử dụng messages transient có thể làm số benchmark đẹp nhưng **không hợp lệ** nếu an toàn dữ liệu là yêu cầu. Nếu cần throughput cao hơn, cân nhắc disk phù hợp, nhiều queue/leader, batching hợp lệ, topology và loại queue tương thích với RPO.

## 11. Phân biệt memory alarm, disk alarm và bottleneck “chưa chạm alarm”

| Trạng thái | Publish | Metric chung | Kết luận |
| --- | --- | --- | --- |
| Memory alarm bật | Publisher có thể bị chặn | `mem_used ≥ mem_limit`, connection blocked | Alarm bảo vệ node; tìm nguồn RAM áp lực |
| Disk alarm bật | Publisher có thể bị chặn | `disk_free ≤ disk_free_limit` | Thiếu dự trữ disk; không nhất thiết IOPS saturation |
| Disk I/O chậm, còn disk free | Confirms/ACK/throughput có thể chậm | `w_await`, sync latency, storage throttling | Nút thắt latency/IOPS dù alarm = false |
| CPU queue leader nóng | Một queue đạt ceiling | Core/scheduler nóng, queue process activity cao | Nút thắt xử lý queue; thêm consumer chưa chắc giúp |
| Network congested | Connection reset/confirm chậm | Retransmit, RTT, NIC/LB throughput | Phải điều tra đường mạng và endpoint |
| Consumer DB chậm | Publish có thể vẫn ổn, backlog tăng | Processing p99 và DB pool waits tăng | Sửa ứng dụng, không tự tăng broker RAM |

RabbitMQ **resource alarms là tín hiệu bảo vệ**, không phải công cụ phát hiện **mọi loại bottleneck**. Một hệ thống có CPU/disk p99 quá cao vẫn có thể không có alarm. Ngược lại, memory alarm có thể kích hoạt khi publisher/consumer bất cân xứng chứ không phải thiếu CPU.

## 12. Ứng dụng nhận: consumer ACK, prefetch, concurrency và DB pool

Một ứng dụng nhận có thể là giới hạn chính ngay khi RabbitMQ không bận. Xem các tín hiệu cùng queue/vhost:

- `messages_ready`: message chờ giao.
- `messages_unacknowledged`: delivery đã giao, chưa ACK.
- `consumers`: consumer đang đăng ký.
- `deliver_get` và `ack`: lượt giao và xác nhận.
- `redeliver`: giao lại (đã nằm trong delivery count).
- **Business success/s** và p95/p99 processing time: nằm ở ứng dụng.
- Pool wait/active connections, DB query p99, HTTP client retries: nằm ở downstream.

| Dấu hiệu | Giả thuyết | Phép thử |
| --- | --- | --- |
| Ready tăng, consumers=0 | Listener không chạy hoặc connection sai | Kiểm tra Spring container, credentials, vhost |
| Ready tăng, Unacked xấp xỉ prefetch × consumers | Consumer nhận đủ quota nhưng xử lý/ACK chậm | DB/API timer, thread dump, giảm thời gian xử lý |
| Ready gần 0, Unacked cao, ACK thấp | Consumers giữ message quá lâu | Thread pool, deadlocks, batch/blocking code |
| Ready cao, Unacked thấp, consumer CPU thấp | Prefetch quá nhỏ, channel idle, consumer capacity config | Thử tăng prefetch có kiểm soát và đo ACK |
| ACK/s cao, business success/s thấp | ACK quá sớm hoặc “bỏ qua” message lỗi | Kiểm tra transaction boundary, logging |
| Redelivery/s tăng, ACK thấp | NACK requeue loop, timeout và reconnect | Retry policy, poison message, DLQ |
| Tăng consumer instances nhưng throughput đứng | DB pool/API quota/lock contention | DB active/idle/wait, queueing ở downstream |
| Publisher confirms chậm đồng thời ACK thấp | Có thể broker resource alarm hoặc shared infrastructure | CPU/disk/network, alarms, app downstream |

### 12.1. Nhiều thread không đồng nghĩa nhiều công suất

Ví dụ một consumer xử lý trung bình 100 ms/message (bao gồm DB):

```text
Một worker thực hiện tuần tự ~ 1 / 0,1 = 10 message/s.
Mục tiêu 1.000 message/s đòi 100 concurrent work slots (lý thuyết).

Nếu DB pool chỉ có 20 connections mà mỗi transaction chiếm 100 ms:
  DB service capacity tối đa xấp xỉ 20 / 0,1 = 200 txn/s
  (chưa xét lock contention, network, overhead).

Tăng listener lên 100 workers không biến DB thành 1.000 txn/s;
  thời gian chờ DB pool có thể tăng, tail latency tệ hơn.
```

Đây là mô hình sơ bộ, không phải công thức bảo đảm latency/throughput của framework. Cần đo p99, số connection thực sự hoạt động, wait time và transaction cost trong workload thật.

### 12.2. Prefetch và ACK không nên cấu hình theo trực giác

Với Spring AMQP:

- `AcknowledgeMode.AUTO` nghĩa container gửi consumer ACK sau listener thành công, **không** phải AMQP no-ack.
- `AcknowledgeMode.MANUAL` yêu cầu code gửi `basicAck`/`basicNack` trên channel hiện tại.
- `AcknowledgeMode.NONE` nghĩa broker không chờ ACK.
- `prefetch=100` cho mỗi consumer có thể giữ nhiều delivery chưa ACK, nhưng không làm tăng số worker threads.
- `defaultRequeueRejected=true` với exception lặp có thể tạo hot requeue loop; cần retry có giới hạn, backoff, DLX/DLQ và idempotency.

Nếu listener ACK **trước DB commit**, broker không thể tự khôi phục event sau app crash. Nếu DB commit rồi connection mất trước ACK, RabbitMQ có thể **redeliver**, nên consumer phải xử lý idempotent. Thay đổi ACK mode chỉ để tăng throughput có thể làm sai hợp đồng dữ liệu.

## 13. Thử nghiệm phân biệt “broker chậm” và “consumer chậm”

Một thí nghiệm mạnh phải **giữ workload và topology cố định**, thay đúng một biến:

1. Đo baseline với consumer thật, ghi publish confirmed/s, ACK/s, business success/s, Ready/Unacked, disk/NIC/CPU.
2. Trong **test**, thay consumer thật bằng “sink consumer” chỉ kiểm tra envelope rồi ACK, không gọi DB/API. **Không** làm việc này trên queue production vì bỏ business effect.
3. Nếu queue drain nhanh và broker resource vẫn ổn với sink, nhiều khả năng nghẽn nằm ở ứng dụng/DB.
4. Nếu sink vẫn không đạt tốc độ mục tiêu và broker CPU/disk/network cho dấu bão hòa, điều tra broker/hạ tầng.
5. Chạy lại consumer thật với DB được tăng capacity hoặc mock có latency cố định, xem ACK/s và p99 thay đổi.
6. Kiểm tra **nguy cơ sai kết luận**: sink consumer có processing size/rate khác nhiều, tăng ACK rate có thể chuyển bottleneck từ app sang broker; cần giữ payload/rate/failure semantics hợp lý.

**Lưu ý:** Một queue có backlog lớn mà consumer ACK chậm không chứng minh “RabbitMQ không đủ sức”. Broker chỉ biết giao và ACK; không biết business transaction đang chờ lock hay API bên ngoài.

## 14. Prometheus: chọn metric đúng tầng và đúng scope

RabbitMQ Prometheus Plugin có endpoint tổng hợp `/metrics` và endpoint chọn lọc `/metrics/detailed`. Với cluster lớn, **không** bật per-object metrics cho mọi channel/connection chỉ để tìm một bottleneck. Phải chọn nhóm metric cần thiết và đo cùng thời gian.

### 14.1. Kích hoạt trên broker test

```bash
# Chỉ thao tác trên RabbitMQ test / node được phép.
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners

# Ví dụ metrics private endpoint, dùng port mặc định.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=node_coarse_metrics&family=node_metrics&family=node_persister_metrics"
```

Tùy phiên bản, cần chọn family `queue_coarse_metrics`, `queue_delivery_metrics` và filter `vhost`/`queue` để thấy dữ liệu theo queue:

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=perf.lab&queue=^orders\\."
```

**Kiểm tra URL encoding** cho dấu chấm, backslash và vhost trong môi trường thực, đồng thời xác minh metric thực sự xuất hiện. `/metrics/detailed` chỉ xuất các families được chỉ định. Endpoint Prometheus thường `15692`; giới hạn nguồn ở private monitoring network hoặc bật TLS/auth theo thiết kế, không mở public.

### 14.2. Tên metric đã được RabbitMQ tài liệu hóa

| Family | Metric detailed | Loại | Mục đích |
| --- | --- | --- | --- |
| `node_coarse_metrics` | `rabbitmq_detailed_process_resident_memory_bytes` | Gauge | Footprint của RabbitMQ process |
| `node_coarse_metrics` | `rabbitmq_detailed_disk_space_available_bytes` | Gauge | Disk free node |
| `node_coarse_metrics` | `rabbitmq_detailed_process_open_fds` | Gauge | File descriptors đang dùng |
| `node_metrics` | `rabbitmq_detailed_resident_memory_limit_bytes` | Gauge | Memory high watermark |
| `node_metrics` | `rabbitmq_detailed_disk_space_available_limit_bytes` | Gauge | Disk free low watermark |
| `node_metrics` | `rabbitmq_detailed_erlang_scheduler_run_queue` | Gauge | Erlang runnable work waiting |
| `node_persister_metrics` | `rabbitmq_detailed_io_read_ops_total` | Counter | Broker read operations |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_ops_total` | Counter | Broker write operations |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_bytes_total` | Counter | Broker bytes written |
| `node_persister_metrics` | `rabbitmq_detailed_io_sync_ops_total` | Counter | Broker sync operations |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_time_seconds_total` | Counter | Cộng dồn thời gian write |
| `node_persister_metrics` | `rabbitmq_detailed_io_sync_time_seconds_total` | Counter | Cộng dồn thời gian sync |
| `queue_coarse_metrics` | `rabbitmq_detailed_queue_messages_ready` | Gauge | Message còn chờ |
| `queue_coarse_metrics` | `rabbitmq_detailed_queue_messages_unacked` | Gauge | Message chưa ACK |
| `queue_delivery_metrics` | `rabbitmq_detailed_queue_messages_acked_total` | Counter | Consumer ACK |
| `queue_delivery_metrics` | `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redelivery |

Ngoài ra `connection_coarse_metrics` có `rabbitmq_detailed_connection_incoming_bytes_total` và `rabbitmq_detailed_connection_outgoing_bytes_total` để điều tra theo connection, nhưng **rất tốn cardinality** nếu thu mọi connection. Ưu tiên NIC OS/node-level metrics để tìm giới hạn bandwidth trước.

### 14.3. PromQL chẩn đoán theo node và queue

**Tỷ lệ footprint so với memory watermark** theo từng `instance`:

```promql
rabbitmq_detailed_process_resident_memory_bytes
/
clamp_min(rabbitmq_detailed_resident_memory_limit_bytes, 1)
```

Chỉ số này là **ratio**, không phải xác suất OOM hay % RAM vật lý; tính chính xác còn phụ thuộc cách RabbitMQ report RSS/limit. Dùng nó cùng `memory alarm` và OS/cgroup metrics.

**Disk free so với ngưỡng alarm:**

```promql
rabbitmq_detailed_disk_space_available_bytes
/
clamp_min(rabbitmq_detailed_disk_space_available_limit_bytes, 1)
```

Giá trị gần hoặc dưới 1 là tín hiệu cần kiểm tra. Không dùng tỷ lệ này thay IOPS/latency: disk có nhiều chỗ trống vẫn có thể ghi rất chậm.

**I/O write operations/s:**

```promql
rate(rabbitmq_detailed_io_write_ops_total[5m])
```

**I/O write bytes/s:**

```promql
rate(rabbitmq_detailed_io_write_bytes_total[5m])
```

**Giá trị trung bình thời gian write theo một operation** (giây/op):

```promql
rate(rabbitmq_detailed_io_write_time_seconds_total[5m])
/
clamp_min(rate(rabbitmq_detailed_io_write_ops_total[5m]), 0.001)
```

**Lưu ý:** Đây là thời gian I/O write **trung bình theo counters của RabbitMQ**, không phải p95/p99 fsync latency của storage backend; không dùng nó để thay histograms từ OS/cloud storage. Với `io_sync_time_seconds_total` và `io_sync_ops_total` có thể tạo phép đo tương tự cho sync; phải xác minh series có tồn tại và scope/labels khớp.

**Backlog theo queue:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**Consumer ACK/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

**Redelivery/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

**Không trộn metric từ các scope**: Node-level metrics có thể phân theo `instance`, trong khi queue metrics cần `vhost` và `queue`. Nếu scrape cluster nhiều node, phải kiểm tra queue metrics trên leader/replica có bị xuất lặp hay không trước khi `sum`; metric cluster-wide được xuất trên nhiều node cũng không được cộng bừa.

### 14.4. Ghép OS/network exporter và DB metrics

RabbitMQ chỉ có một phần bức tranh. Khi điều tra thực, cần thêm:

- Node exporter CPU `node_cpu_seconds_total{mode="iowait"}`, IRQ/system/user/idle, disk IO times và network bytes/drops.
- Cgroup/Kubernetes CPU throttling và memory OOM events.
- Cloud volume latency/throughput/IOPS/throttling.
- JVM `jvm_gc_pause_seconds`, JVM CPU, Hikari `hikaricp_connections_pending` và pool active/idle.
- Application counter/histogram: `app_order_processed_total`, `app_order_processing_seconds`, DB transaction time, HTTP client latency.

Tên JVM/Hikari/Micrometer có thể thay đổi theo registry/bindings/phiên bản Spring Boot; kiểm tra tên **thực sự** trong /actuator/prometheus trước khi dùng dashboard cố định. Thống nhất labels app/cluster/vhost/queue và **không** đưa `eventId`, `orderId` hay payload vào metrics labels.

## 15. Instrument Spring AMQP để thấy nút thắt consumer

RabbitMQ broker biết `basic.deliver` và `basic.ack`, nhưng không biết thời điểm database commit hoặc API downstream trả về. Dùng Micrometer đo **business outcome**, processing latency và phân biệt lỗi xử lý với thời gian chờ.

### 15.1. Cấu hình baseline có ACK và prefetch rõ ràng

Ví dụ `application-perf.yml` dùng RabbitMQ **lab**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: perf.lab
    username: perf-app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

Cấu hình dùng port không TLS **chỉ khi broker test cô lập**. Trong production dùng TLS/hostnames/credentials thích hợp. `default-requeue-rejected=false` có thể làm message bị reject không requeue; nếu không có DLX/DLQ, message sẽ bị drop. Không dùng chính sách này nếu nghiệp vụ không cho phép mất message.

### 15.2. Lớp đo ứng dụng, tránh label cardinality cao

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class ConsumerWorkMetrics {
    private final MeterRegistry registry;

    public ConsumerWorkMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public long begin() {
        return System.nanoTime();
    }

    public void finish(String result, long startedNanos) {
        registry.counter("app.orders.processed", "result", result)
                .increment();
        Timer.builder("app.orders.processing")
                .tag("result", result)
                .register(registry)
                .record(System.nanoTime() - startedNanos,
                        TimeUnit.NANOSECONDS);
    }
}
```

`result` chỉ có các giá trị cố định như `success`/`failure`. Không gắn `orderId`, `eventId`, `correlationId` hay exception message làm tag.

### 15.3. Listener ACK sau transaction nghiệp vụ

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrdersBusinessService service;
    private final ConsumerWorkMetrics metrics;

    public OrdersConsumer(
            OrdersBusinessService service,
            ConsumerWorkMetrics metrics) {
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "orders.work")
    public void onMessage(String payload) {
        long started = metrics.begin();
        try {
            // Service nghiệp vụ phải tự bảo đảm idempotency
            // và transaction thực sự commit trước khi method trả về.
            service.processAndCommitIdempotently(payload);
            metrics.finish("success", started);
        } catch (RuntimeException e) {
            metrics.finish("failure", started);
            throw e; // Container áp dụng ACK/NACK/retry policy.
        }
    }
}
```

`OrdersBusinessService` là **service do ứng dụng tự định nghĩa**, không phải class của Spring AMQP. Một triển khai thực tế phải parse event envelope, kiểm tra schema/tenant, lưu event ID vào inbox cùng transaction và áp dụng retry/DLQ phù hợp.

Khi Spring `acknowledge-mode=auto`, container ACK **sau khi listener trả thành công**. Nếu business commit chưa thật sự xảy ra tại thời điểm method trả về, metric/ACK có thể đánh lừa. Khi xử lý có lỗi phải throw hoặc đưa về trạng thái DLQ đúng hợp đồng.

**Cách đọc số liệu cùng nhau:**

| Broker ACK/s | App success/s | App latency p99 | Diễn giải |
| ---: | ---: | ---: | --- |
| Cao | Cao | Thấp | Tiến triển tốt, cần xem queue wait và tail |
| Cao | Thấp | Thấp | Có thể ACK lỗi/sai semantics hoặc metric scope khác |
| Thấp | Thấp | Cao | Nút thắt ứng dụng/DB/API khả dĩ |
| Thấp | Thấp | Thấp | Có thể thiếu delivery/consumer, prefetch/connection hoặc queue không nhận |
| Cao | Cao | Cao | Throughput ổn nhưng tail SLO có thể không đạt |

**Điểm giới hạn:** Bằng chứng thật về xử lý thành công cần kiểm tra business DB/side effect, không chỉ một counter tự tăng trong code. Dùng trace spans và metric DB pool để xác nhận.

## 16. Xác minh publisher không phải nút thắt

Publisher có thể bị giới hạn bởi synchronous confirms, pending window, serialization, network hoặc resource alarms. Đo:

- Số `publish attempts/s` so với **broker-confirmed publishes/s**.
- `confirm latency` p50/p95/p99; ACK/NACK/returned.
- `pending confirms` và thời gian chờ semaphore/window.
- CPU/GC producer, outbound bytes và TCP RTT.
- `connection.blocked` do memory/disk alarms và socket timeouts.

### 16.1. Ví dụ đo confirm latency

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservablePublisher {
    private final RabbitTemplate template;
    private final MeterRegistry registry;

    public ObservablePublisher(
            RabbitTemplate template, MeterRegistry registry) {
        this.template = template;
        this.registry = registry;
    }

    public String publish(byte[] body) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);
        long started = System.nanoTime();

        data.getFuture().whenComplete((confirm, error) -> {
            registry.timer("app.publish.confirm.duration")
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
            String result = error != null || confirm == null
                    || !confirm.isAck() ? "failed" :
                    data.getReturned() != null ? "returned" : "ack";
            registry.counter(
                    "app.publish.confirm", "result", result).increment();
        });

        template.convertAndSend(
                "orders.events",
                "orders.created",
                body,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                data);
        return eventId;
    }
}
```

**Đây là đoạn đo latency, chưa phải producer production hoàn chỉnh:** không xử lý exception đồng bộ từ `convertAndSend`, không có timeout cho futures, giới hạn outstanding confirms, outbox và retry. Trong sản phẩm thật cần bổ sung tất cả các cơ chế đó.

Publisher confirm ACK **không chứng minh consumer đã xử lý thành công**. `CorrelationData#getReturned()` phụ thuộc mandatory/returns để nhận biết message unroutable. Không “sửa” throughput kém bằng cách tắt confirms nếu SLA yêu cầu an toàn dữ liệu.

## 17. PerfTest: phép thử phân biệt với application-level load

RabbitMQ **PerfTest** cho phép tạo workload AMQP có giới hạn rate, persistent messages, confirms, consumer QoS và số producer/consumer. Nó giúp kiểm tra **broker/data path độc lập khỏi business code**, nhưng benchmark đơn giản có thể không mô phỏng workload production.

Ví dụ trên **RabbitMQ lab có vhost và queue riêng**, `PERFTEST_URI` là biến môi trường trỏ tới endpoint được cấp phép:

```bash
# Một producer, một consumer, payload 2 KiB, persistent,
# manual consumer ACK, max 200 unconfirmed publishes.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "bottleneck-baseline" \
  -x 1 -y 1 -u "perf.bottleneck.001" \
  -s 2048 -f persistent -q 100 -c 200 \
  --rate 1000 -z 180
```

`--rate 1000` áp dụng **cho mỗi producer**, `-c 200` đặt publisher confirm window, `-q 100` consumer prefetch, `-f persistent` chỉ message delivery mode. Nếu muốn benchmark quorum queue, predeclare đúng queue type theo tài liệu PerfTest và xác minh broker không bị mismatch `PRECONDITION_FAILED`.

### 17.1. Năm phép thử cô lập biến

| Thử nghiệm | Giữ nguyên | Thay một biến | Nếu throughput thay đổi |
| --- | --- | --- | --- |
| CPU queue bottleneck | Payload, queue type, disk/network | Một queue vs nhiều queues/leader phân tán | Scale với số queue gợi ý hot queue |
| Network saturation | Queue, confirms, consumer ACK | RTT/khoảng cách hoặc payload bytes/s | Scale theo bytes/RTT gợi ý network |
| Disk pressure | Payload, rate, queue type | Volume IOPS/disk class lab | Confirm p99 giảm khi disk nhanh hơn |
| Consumer bottleneck | Broker, queue, arrival rate | Consumer thật vs sink nhẹ | Sink nhanh hơn gợi ý app/DB |
| Prefetch bottleneck | Queue, consumers, DB latency | Prefetch 10/50/200 | Throughput/Unacked/fairness thay đổi |

Giữ **safety semantics** khi so: persistent messages, publisher confirms, ACK, replica count, queue type phải nhất quán. Nếu bật no-ack và tắt confirms, số throughput cao hơn có thể chỉ vì test **bỏ những bảo đảm production yêu cầu**.

### 17.2. Khi PerfTest và ứng dụng thật cho kết quả khác

PerfTest có thể đạt 15.000 msg/s trong khi Spring app chỉ đạt 4.000 business success/s. Kiểm tra:

1. PerfTest có dùng cùng payload distribution, fanout, TLS, queue type và persistent/confirms không?
2. PerfTest có consumer ACK thủ công hay đang no-ack?
3. Spring app có gọi DB/API và làm idempotency mà PerfTest không mô phỏng?
4. Producer app có serialize JSON/Avro, nén dữ liệu hoặc chờ confirm từng message?
5. DB connection pool, CPU/JVM GC, tracing overhead và retries có giới hạn?
6. Có cùng thời gian steady-state và cùng tải không, hay PerfTest chỉ đo burst?
7. Số rate là target `--rate` hay actual throughput đo được?

**Kết luận đúng:** PerfTest là một bằng chứng cho năng lực **broker/AMQP path**, không phải kết quả end-to-end business SLO.

## 18. Runbook chẩn đoán từ triệu chứng đến root cause

Khi `Ready` tăng hoặc p99 end-to-end vượt SLO, xử lý theo **thứ tự ít gây rủi ro nhất**:

1. **Xác định đúng scope:** Cluster/node/vhost/queue, exchange, queue type, leader, traffic window, thay đổi gần đây.
2. **Phân biệt publish và processing:** Đo confirmed publishes/s, enqueues/s, deliveries/s, ACK/s và business success/s. Nếu chỉ publisher chậm, đi nhánh producer/broker; nếu Ready tăng vì ACK thấp, đi nhánh consumer.
3. **Kiểm tra dấu hiệu protection:** Memory/disk alarms, connection blocked và disk free; không tăng rate khi broker đang bảo vệ tài nguyên.
4. **Kiểm tra CPU:** Node/process/scheduler/queue process, CPU throttling và load generator CPU. Có hot queue hay mọi core đều bận?
5. **Kiểm tra I/O:** Disk `await`, cloud storage throttling, RabbitMQ sync/write times; confirm p99 có tăng tương quan?
6. **Kiểm tra mạng:** NIC in/out, RTT, retransmits, LB idle timeout, intra-cluster traffic và TLS overhead.
7. **Kiểm tra consumer:** Consumer count, Unacked, prefetch × consumers, JVM/GC, DB pool wait, downstream API và retry loop.
8. **Đặt một giả thuyết có thể bác bỏ:** “Nếu DB pool là giới hạn thì thay bằng sink consumer trong lab sẽ tăng ACK/s đáng kể trong khi broker resources không tăng đột biến”.
9. **Kiểm thử an toàn:** Chỉ đổi một biến trên cluster test, giữ message safety, payload/rate và đo cả p95/p99, timeout, loss/duplicate.
10. **Sửa có kiểm soát:** Chọn giải pháp đúng tầng; không mở rộng toàn cluster theo cảm tính.
11. **Đo lại tải peak và failure mode:** Khi sửa bottleneck, bottleneck kế tiếp có thể xuất hiện. Không kết luận chỉ từ một lần smoke test.
12. **Ghi kết quả:** Evidence, giả thuyết, thay đổi, rollback, before/after metrics, run ID và owner.

```mermaid
flowchart TD
    A["SLO fail hoặc backlog tăng"] --> B{"Broker có memory/disk alarm?"}
    B -->|"Có"| C["Kiểm tra mem/disk, giữ backpressure, bảo vệ dữ liệu"]
    B -->|"Không"| D{"Publish confirmed rate đạt yêu cầu?"}
    D -->|"Không"| E["Producer CPU/confirm window; queue hot CPU; disk sync; network"]
    D -->|"Có"| F{"Consumer ACK và business success thấp?"}
    F -->|"Có"| G["Ready/Unacked; prefetch; JVM; DB pool; HTTP API; retries"]
    F -->|"Không"| H["Đo queue wait p99, routing, fanout, SLO/end-to-end"]
    C --> I["Lập phép thử phân biệt có kiểm soát"]
    E --> I
    G --> I
    H --> I
    I --> J["Đo lại throughput + p99 + safety"]
```

### 18.1. Dấu hiệu “đã đạt ngưỡng” cần sự liên hệ nguyên nhân

Nếu `publish confirmed/s` không tăng khi tăng `--rate`:

- **Có thể CPU:** queue process/scheduler đạt trần, tăng số queue phân tán giúp.
- **Có thể disk:** I/O sync p99 cao, tăng disk IOPS/tối ưu storage giúp.
- **Có thể network:** bytes/s sát trần hoặc RTT/retransmission lớn, thay đường mạng giúp.
- **Có thể producer:** client CPU/GC hoặc confirm window đã đầy; tăng client capacity có thể giúp.
- **Có thể blocked:** memory/disk alarm đang bảo vệ broker; tăng load chỉ làm tệ hơn.

Mỗi phương án phải chỉ ra **metric ủng hộ** và **kịch bản phản chứng**. Không coi việc “thêm CPU rồi đỡ hơn” đủ kết luận CPU là nguyên nhân gốc nếu bạn đồng thời thay storage/queue placement.

## 19. Ca nghiên cứu thực hành: cùng backlog, nguyên nhân khác nhau

### 19.1. Ca A — CPU tổng thấp nhưng một queue đạt trần

**Triệu chứng giả định:**

- RabbitMQ cluster ba node, mỗi node 16 vCPU; trung bình CPU node A khoảng 18%.
- Một queue `orders.single` có ACK/s dừng tăng ở mức nhất định khi publish tăng.
- Một Erlang scheduler bận cao; disk latency và network chưa bão hòa.
- Tăng consumer từ 8 lên 32 không tăng ACK/s tương ứng.

**Giả thuyết:** queue replica/hot path là giới hạn CPU cục bộ, không phải toàn cluster.

**Phép thử:** Chia workload theo hash `orderId` thành 8 queues riêng trong lab, phân tán leaders, giữ tổng rate/payload/safety. Nếu throughput tăng và p99 tốt hơn, giả thuyết được hỗ trợ.

**Cẩn trọng:** Sharding thay đổi thứ tự tương đối giữa các queues; chỉ bảo đảm ordering theo key nếu hệ thống định nghĩa rõ. Không thay ngay queue production khi chưa có kế hoạch migration.

### 19.2. Ca B — CPU còn dư nhưng publisher confirm p99 rất xấu

**Triệu chứng giả định:**

- Disk free còn nhiều, memory alarm=false.
- Confirm p99 tăng cao khi persistent publish vào quorum queues.
- `iostat` cho thấy `w_await` tăng; cloud volume có throttling IOPS.
- Disk write/sync counters tăng cùng thời điểm.

**Giả thuyết:** disk latency/IOPS hoặc storage service đang giới hạn, không phải thiếu RAM.

**Phép thử:** Trên môi trường test, giữ message/payload/queue/replica giống hệt, đổi storage class hoặc cấp thêm IOPS. Nếu p99 confirm giảm, có thêm bằng chứng. Cần đo cả network liên node, vì replica quorum cũng có thể chờ đường mạng.

**Không sửa bằng:** tắt publisher confirms hoặc đổi message sang non-persistent nếu business yêu cầu bảo toàn event.

### 19.3. Ca C — Ready tăng khi DB pool hết connection

**Triệu chứng giả định:**

- Publish confirmed/s vẫn cao, broker CPU/disk/network bình thường.
- Consumer `Unacked` gần `prefetch × consumers`, ACK thấp.
- `hikaricp_connections_pending` tăng, DB query p99 và wait time cao.
- Tăng consumer concurrency làm lỗi timeout nhiều hơn.

**Giả thuyết:** database downstream là giới hạn, không phải broker.

**Phép thử:** Sink consumer **trên queue test** không gọi DB giúp ACK/s tăng mạnh; khi giảm DB query time hoặc tăng capacity hợp lý, consumer thật cũng cải thiện.

**Hướng xử lý:** tối ưu query/index/transaction, giới hạn concurrency để không gây queueing vô ích; cân nhắc cache/batching hợp đồng. Không dùng no-ack chỉ để queue trống.

### 19.4. Ca D — RAM alarm nhưng node không “thiếu CPU”

**Triệu chứng giả định:**

- Producer có `connection.blocked`, pending confirms tăng.
- RabbitMQ `mem_used` gần watermark, queue/connection count tăng.
- Memory breakdown cho thấy connection/channels hoặc metadata tăng theo thời gian.
- Worker/business success vẫn dưới target.

**Giả thuyết:** memory pressure phát sinh từ số connection/channel hoặc backlog, broker chặn publish để tự bảo vệ.

**Phép thử:** Sửa connection leak hoặc giảm backlog source trong lab; kiểm tra alarm clear và publisher hồi phục. Nếu tăng watermark mà chưa giải quyết nguyên nhân, khả năng OOM vẫn còn.

### 19.5. Ca E — mạng liên node mới là giới hạn

**Triệu chứng giả định:**

- Producer kết nối node A nhưng quorum leader và replica trên B/C.
- Network interface A–B hoặc AZ cross-link sát quota; retransmits/RTT tăng.
- Broker CPU/disk không quá cao, publisher confirm p99 tăng khi payload lớn.
- Đưa producer gần leader/điều chỉnh placement trong lab giúp giảm p99.

**Giả thuyết:** network path/cross-zone bandwidth và intra-cluster replication là giới hạn.

**Phép thử:** Giữ workload, đo NIC per-node và link/cloud quota; so latency/success khi dùng placement khác. Không tự hardcode consumer/producer vào một leader luôn cố định vì leader có thể chuyển sau failover.

## 20. Tám bài thực hành kiểm chứng nút thắt

> **An toàn thực hành:** Chỉ chạy trên broker/cluster/vhost **của riêng bài lab**. Không thử NACK loop, node failure, network loss, ép RAM/disk cạn hoặc load cực đại trên broker production/shared. Không dùng `purge_queue`/`delete_queue` để “làm sạch kết quả” khi còn message nghiệp vụ.

### Bài A — baseline với đủ metric

1. Tạo queue và exchange trong `perf.lab`.
2. Chạy PerfTest persistent + confirms + consumer ACK với payload 2 KiB, rate thấp.
3. Thu publish confirmed/s, ACK/s, Ready/Unacked, CPU, disk, NIC, p99.
4. Ghi version, flags, node/queue placement và thời gian.
5. Kiểm tra số event/ACK phản ánh đúng topology (không fanout ngoài ý muốn).

**Đạt:** Có report đủ app/broker/OS baseline và mô tả chính xác đơn vị của mỗi metric.

### Bài B — hot queue CPU và nhiều queues

1. Giữ một queue và tăng traffic tới khi throughput plateau.
2. Đo per-core/scheduler, queue leader process và disk/RTT.
3. Chuyển sang nhiều queue trong cluster lab, phân phối leaders.
4. Giữ tổng payload/confirm/ACK và traffic như cũ.
5. So throughput/latency, nhận xét ordering theo key.

**Đạt:** Phân biệt CPU tổng cluster với giới hạn single queue replica.

### Bài C — network bandwidth và RTT

1. Tạo baseline publisher gần RabbitMQ trong cùng zone.
2. Đo NIC bytes/s và RTT; tăng payload size theo bước.
3. Chạy lại từ vị trí mạng khác **được phép**.
4. Quan sát confirm p99, retransmits, connection resets và load generator CPU.
5. Thử confirm window hữu hạn nếu publisher đang chờ từng confirm đồng bộ.

**Đạt:** Chỉ ra bằng chứng network bottleneck hoặc bác bỏ nó.

### Bài D — memory pressure từ connection/queue growth

1. Trên broker test, tăng số connection hoặc số queue có giới hạn.
2. Quan sát `mem_used`, `memory_breakdown` và OS RSS.
3. Kiểm tra memory alarm, nhưng không cố đẩy broker đến OOM.
4. Thu hồi kết nối test, xem bộ nhớ và metric thay đổi.
5. Phân biệt allocator/page cache với leak.

**Đạt:** Không kết luận “tăng watermark” là chữa nguyên nhân.

### Bài E — disk IOPS và durable/quorum

1. Dùng persistent messages và queue type đúng yêu cầu.
2. Đo `iostat`, storage cloud metrics, publisher confirm p99, RabbitMQ I/O sync time.
3. Thử payload nhỏ/nhiều IOPS và payload lớn/ít ops với traffic kiểm soát.
4. Trên lab, đổi class disk hoặc IOPS provisioned, giữ workload.
5. Chạy đủ lâu để thấy flush/segment/compaction.

**Đạt:** Phân biệt disk free với disk performance và p99 fsync.

### Bài F — consumer/DB bottleneck

1. Dùng Spring consumer thật có metric business success và Hikari DB pool.
2. Gửi traffic sao cho Ready tăng, ghi Unacked và processing p99.
3. Trong lab, thay bằng sink consumer hoặc mock DB.
4. Nếu ACK/s cải thiện, phân tích DB wait/CPU/app logic.
5. Đặt concurrency/prefetch để không vượt capacity downstream.

**Đạt:** Không nhầm RabbitMQ backlog với RabbitMQ CPU bottleneck.

### Bài G — retry loop và message safety

1. Trên queue test, dùng một poison message có consumer NACK requeue nhiều lần **trong thời gian rất ngắn, có giới hạn**.
2. Quan sát delivery/redelivery/s và business success/s.
3. Dừng loop, thay bằng bounded retry/backoff/DLQ.
4. So throughput message tốt và resource usage.
5. Kiểm tra event IDs để tránh duplicate business effect.

**Đạt:** Nêu được vì sao delivery cao có thể là dấu hiệu xấu.

### Bài H — báo cáo nguyên nhân gốc có bằng chứng

1. Nhận một trong năm ca giả định mục 19.
2. Viết rõ: triệu chứng, metric, giả thuyết, phép thử bác bỏ.
3. Chọn **một** thay đổi rồi chạy benchmark lại.
4. Báo trước/sau: business success/s, p99, backlog, CPU, disk, NIC, memory alarm, retries.
5. Ghi giới hạn, tác động đến data safety, rollback và owner.

**Đạt:** Người khác có thể tái hiện phép thử, và kết luận không chỉ dựa vào “cảm giác hệ thống nhanh hơn”.

## 21. Checklist áp dụng trước khi tối ưu production

Một thay đổi hiệu năng chỉ nên được xem là hoàn thành khi trả lời được tất cả câu hỏi:

- [ ] Đã định nghĩa **SLO**: confirmed publish/s, business success/s, p95/p99, loss/duplicate và backlog drain.
- [ ] Đã xác nhận exchange, binding, vhost, queue type, quorum replicas, leader placement và routing fanout.
- [ ] Các metric producer, broker, consumer, OS và DB được thu **cùng cửa sổ thời gian**.
- [ ] Phân biệt **counter, rate, gauge**; không nhầm delivery với business success.
- [ ] Đã so CPU **theo core/scheduler**, không chỉ CPU trung bình cluster.
- [ ] Đã kiểm tra container CPU throttling, JVM/BEAM GC, scheduler run queue và connection churn.
- [ ] Đã đo NIC throughput, RTT, retransmit, load balancer và lưu lượng nội cluster.
- [ ] Đã đối chiếu `mem_used`, `mem_limit`, cgroup/OS RSS, page cache và memory alarms.
- [ ] Đã đo disk latency/IOPS/throughput, sync/write counters, disk free và disk alarm.
- [ ] Đã kiểm tra Ready, Unacked, prefetch, consumers, ACK/s và redelivery/s theo queue.
- [ ] Đã đo DB pool wait, query latency, downstream API, application processing p99 và business success/s.
- [ ] Không có phương án “tối ưu” dựa trên **tắt confirms, bật no-ack hoặc xóa backlog** khi business cấm mất message.
- [ ] Mỗi giả thuyết có **phép thử phản chứng** được thực hiện trên môi trường riêng, giữ biến khác cố định.
- [ ] Đã xem bottleneck tiếp theo sau tối ưu, không chỉ một con số throughput tăng.
- [ ] Đã đo ở baseline, peak, burst, soak và trường hợp mất node/consumer nếu SLO yêu cầu.
- [ ] Có report trước/sau, dữ liệu thô, timestamp, workload profile, version và run ID.
- [ ] Có kế hoạch rollback, owner và phương án giữ dữ liệu khi thay đổi queue/topology/policy.

### 21.1. Hành động đúng theo từng nguyên nhân

| Nguyên nhân được xác nhận | Hướng cải thiện | Cần đo lại sau thay đổi |
| --- | --- | --- |
| Single queue CPU hot path | Chia workload thành nhiều queue/partition; tối ưu leader placement; cân nhắc streams | Ordering, throughput, p99, disk/network |
| Node CPU toàn bộ bão hòa | Giảm connection churn/TLS overhead, routing không cần thiết, cân đối workload hoặc tăng CPU | p99, scheduler, node resource |
| Network bandwidth/RTT | Giảm fanout không cần, tối ưu traffic placement, tăng bandwidth, chỉnh confirm window hữu hạn | Confirm p99, loss/retransmit, network bytes |
| Memory pressure | Sửa connection leak/slow consumers, đặt bounded buffers, sizing/cgroup hợp lý | Alarm, RSS, Ready/Unacked, publisher blocked |
| Disk IOPS/fsync | Dùng storage phù hợp, cân đối queue leaders/replicas, kiểm soát backlog | Confirm p99, I/O latency, disk growth |
| Consumer DB/API | Tối ưu query/pool, giới hạn concurrency, batching phù hợp, cache đúng semantics | Business success/s, p99, DB wait, ACK |
| Requeue/poison loop | Bounded retries + backoff + DLQ + idempotent consumers | Redelivery, DLQ, good-message latency |
| Publisher giới hạn | Tối ưu serialization, quản lý confirms bất đồng bộ, giới hạn pending, scale producer đúng nhu cầu | Actual confirmed rate, CPU client, timeout |

**Quy tắc chốt:** Giải pháp đúng là giải pháp giúp **business success và latency SLO** tốt hơn mà **không suy giảm yêu cầu an toàn dữ liệu**, không phải giải pháp làm mỗi một biểu đồ CPU hoặc queue depth trông thấp hơn.

## 22. Câu hỏi tự kiểm tra

1. Vì sao một cluster có CPU trung bình 20% vẫn có thể bị nghẽn một queue?
2. Một queue replica trên RabbitMQ có giới hạn đặc trưng nào về đường xử lý nóng?
3. Tại sao tăng số consumer trên một queue chưa chắc tăng throughput?
4. Bằng chứng nào phân biệt queue leader CPU bottleneck và disk fsync bottleneck?
5. `iowait` cao có nghĩa nên tăng CPU hay trước tiên phải đo I/O?
6. Khi nào `beam.smp` CPU cao đến từ connection churn/TLS thay vì routing?
7. Vì sao cần đo CPU throttling của container dù host CPU còn rảnh?
8. CPU publisher JVM 100% nhưng broker nhàn gợi ý điều gì?
9. Network ingress body-only khác tổng traffic fanout/replication như thế nào?
10. Vì sao tăng payload size trong khi giữ msg/s có thể làm NIC chạm trần?
11. RTT và publisher chờ từng confirm đồng bộ ảnh hưởng throughput ra sao?
12. Tín hiệu nào xác nhận network congestion ngoài số byte/s?
13. Vì sao load balancer health check TCP không chứng minh message processing healthy?
14. Memory alarm khác một giới hạn RAM hard cap ở điểm nào?
15. Memory watermark mặc định thường là bao nhiêu phần RAM RabbitMQ nhận biết?
16. Vì sao container/Kubernetes thường nên dùng absolute memory watermark?
17. `memory_breakdown` giúp phân biệt những nhóm nguyên nhân nào?
18. Page cache lớn khi chạy streams có luôn nghĩa broker memory leak không?
19. `messages_unacked` cao có thể liên quan memory pressure và consumer như thế nào?
20. Disk free còn 40% có chứng minh disk IOPS không nghẽn không?
21. IOPS, byte throughput, `await` và fsync p99 có cùng ý nghĩa không?
22. Vì sao `%util=100` trên NVMe không đủ kết luận storage đã đạt trần?
23. Disk alarm khác disk IOPS bottleneck ở điểm nào?
24. Vì sao cần đo disk của **các quorum replica nodes**, không chỉ node nhận AMQP?
25. Metric nào từ `node_persister_metrics` phản ánh thời gian write/sync tích lũy?
26. Tại sao `rate(messages_ready[5m])` không phải truy vấn đúng cho queue depth?
27. Khi nào nên dùng `/metrics/detailed` thay vì thu mọi per-object metric?
28. Vì sao consumer ACK/s thấp chưa chắc do broker chậm?
29. `AcknowledgeMode.AUTO` của Spring khác no-ack protocol thế nào?
30. Nếu DB pool có 20 connection và transaction chiếm 100 ms, thêm 200 listener threads có chắc đạt 2.000 msg/s không?
31. Vì sao ACK trước business commit gây rủi ro mất event?
32. Vì sao business commit trước ACK vẫn cần idempotent consumer?
33. Redelivery/s rất cao nhưng success/s không tăng báo hiệu khả năng nào?
34. Sink consumer trong test giúp chứng minh/bác bỏ giả thuyết gì?
35. Vì sao PerfTest có thể đạt rate cao hơn application-level load test?
36. Những yếu tố nào phải giữ cố định khi so sánh persistent vs transient hoặc classic vs quorum?
37. Publisher confirm ACK có đồng nghĩa consumer đã commit DB chưa?
38. Khi nào nên chọn sharding queues thay vì chỉ thêm RabbitMQ node?
39. Vì sao tối ưu disk có thể khiến CPU hoặc network trở thành bottleneck tiếp theo?
40. Một báo cáo root cause chất lượng cần nêu giả thuyết, phép thử, bằng chứng và rollback như thế nào?

## Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Queues: CPU Utilisation and Parallelism](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Runtime Tuning](https://www.rabbitmq.com/docs/runtime)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Reasoning About Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — PerfTest](https://perftest.rabbitmq.com/)
- [Spring Boot — AMQP Messaging with RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/publisher-confirms-returns.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
