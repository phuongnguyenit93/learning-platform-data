# Chọn tài nguyên CPU, bộ nhớ, đĩa và giới hạn hệ điều hành cho RabbitMQ

## Mục tiêu bài học

Một hệ thống nhắn tin bất đồng bộ dùng RabbitMQ có thể trông đơn giản: Java hoặc Spring AMQP publish vào exchange, RabbitMQ định tuyến bằng binding/routing key tới queue, consumer nhận message và gửi acknowledgement. Nhưng khi triển khai thật, broker phải đồng thời duy trì TCP/TLS connections, Erlang processes, queue leaders, quorum replicas, write-ahead logs (WAL), message persistence, publisher confirms, consumer acknowledgements, retry/DLX và các metrics vận hành.

**Số CPU, RAM hoặc GB đĩa được cấp không thể xác định chỉ bằng tổng số message/ngày.** Hai workload đều 10 triệu message/ngày có thể cần hạ tầng rất khác nhau nếu một bên gửi đều message 300 B không lưu lâu, còn bên kia có burst 10.000 message/giây, payload 16 KiB, quorum queue ba replica và consumer có thể dừng 30 phút.

Bài thuộc chương **Triển khai** của module RabbitMQ. Sau bài này, bạn có thể:

1. Xác định yêu cầu đầu vào: số queue/connection, tốc độ publish/ack, payload, retention/backlog, replication và SLO phục hồi.
2. Chọn **CPU và mô hình phân phối tải** dựa trên benchmark, tránh hiểu nhầm nhiều CPU/nhiều node luôn tăng throughput tuyến tính.
3. Chọn **RAM và memory watermark** để tránh OOM và để hệ điều hành đủ page cache; phân biệt memory alarm với memory limit của container.
4. Chọn **disk capacity, IOPS và latency**, tính thêm dữ liệu quorum/stream replicas, disk headroom và chi phí compaction/recovery.
5. Cấu hình **file descriptors (nofile)**, Erlang port limit, một số giới hạn OS/container và nhận biết tác động của network/TCP.
6. Triển khai trên VM/systemd hoặc Kubernetes/Operator, kiểm tra cấu hình thật qua CLI/Prometheus và hiệu chỉnh dựa trên tải giống production.

> **Phiên bản và nguồn:** Các ngưỡng mặc định và hướng dẫn nền được đối chiếu với tài liệu RabbitMQ 4.4. Những con số trong **kịch bản sizing** chỉ để minh họa cách tính, không phải cấu hình tối ưu hoặc bảo đảm hiệu năng cho mọi hệ thống. Tải thực tế phải được đo bằng cùng loại queue, persistence, TLS, confirms, ack, replica placement và đặc tính storage của production.

## 1. Bắt đầu từ workload, không bắt đầu từ cấu hình máy

Trước khi mua VM, cấp Kubernetes resources hoặc chọn volume, lập hồ sơ yêu cầu:

| Thông số | Câu hỏi phải trả lời | Vì sao ảnh hưởng sizing? |
| --- | --- | --- |
| **Arrival rate** | Trung bình, p95, peak message/giây; burst kéo dài bao lâu? | CPU, network, lưu trữ và backlog tăng theo lượng ghi thực |
| **Payload** | Kích thước body p50/p95/p99, headers, persistence? | Byte lưu trữ, network, TLS CPU và disk I/O khác nhau |
| **Routing fan-out** | Một event được copy vào bao nhiêu queue? | 1 event có thể tạo 1, 3 hoặc 10 queue-message insertions |
| **Queue/stream type** | Classic queue, quorum queue hay stream? | Dữ liệu/log/replica và đường ghi có yêu cầu RAM, CPU, disk khác nhau |
| **Replica placement** | Có bao nhiêu replica cho từng quorum queue/stream? | Một ghi có thể kéo theo nhiều node và nhiều disk |
| **Retention/backlog** | Consumer có thể dừng bao lâu; cần giữ message bao lâu? | Dung lượng đĩa, thời gian catch-up, không chỉ tốc độ đến |
| **Consumers** | Successful ack/s, prefetch, concurrency, p95 DB/API latency? | Quyết định queue tăng hay giảm |
| **Connections** | Bao nhiêu publisher/consumer/IoT clients đồng thời, TLS? | FD, TCP buffers, RAM và scheduler/process overhead |
| **Topology** | Bao nhiêu vhosts, queues, bindings, consumers, dynamic queues? | Metadata memory, process scheduling, file handles và churn |
| **SLO** | P95 publish confirm, processing lag, RPO/RTO và thời gian failover? | Buộc giữ dư năng lực khi một node/consumer chết |
| **Growth** | Tăng tải 6–12 tháng, batch/replay từ outbox hoặc DLQ? | Quyết định reserve thay vì chỉ đủ cho tải hôm nay |

Ví dụ hồ sơ:

```text
Service: orders-event-ingestion
Peak accepted to queue: 2.000 message/s
P95 payload: 4 KiB
Destination: một quorum queue có 3 replicas
Backlog khi consumer dừng: tối đa 30 phút
Nhiều queue khác dùng chung broker: có
Client connections toàn cluster: khoảng 1.500
Mục tiêu: vẫn phục vụ nếu một node mất và đủ chỗ để replay
```

**Phạm vi phải nhất quán:** `publish_rate` của exchange không luôn bằng `ingress_rate` của từng queue. Nếu một event match ba bindings, mỗi queue có lượt ghi riêng; memory/disk phải dự toán theo queue và replica, không theo event đầu nguồn một cách máy móc.

### 1.1. Xác định bốn “ngân sách” riêng

- **CPU budget:** đủ xử lý protocol, routing, TLS, queue operations, Raft consensus, timers, metrics.
- **Memory budget:** đủ Erlang VM/processes, connections, queues/WAL, nhưng không đẩy OS/container vào OOM.
- **Storage budget:** đủ dữ liệu hiện có, backlog/retention, indexes/WAL/compaction, replica recovery và *free-space reserve*.
- **OS resource budget:** đủ open files/sockets, Erlang ports/processes, network bandwidth và những giới hạn container/cgroup.

Không dùng disk lớn để bù cho CPU thiếu, hoặc thêm RAM để che lỗi consumer chậm. Capacity plan tốt xác định **nút cổ chai thật**.

## 2. Các mốc production ban đầu và cách hiểu đúng

Tài liệu RabbitMQ Production Deployment Guidelines đưa **mức tối thiểu tham khảo trên mỗi node production**:

- **4 CPU cores**;
- **4 GiB RAM**;
- storage có độ bền và hiệu năng phù hợp workload;
- không colocate RabbitMQ với database hoặc dịch vụ gây tải disk/network I/O lớn.

Đây là **điểm khởi đầu để kiểm thử**, không phải lời khẳng định 4 vCPU/4 GiB chạy tốt mọi quorum queue/stream. Các môi trường dev/QA nhẹ có thể thấp hơn, nhưng một node CPU đơn lẻ hoặc storage cạnh tranh nặng không phù hợp định hướng production.

| Hạ tầng | Mức khởi đầu minh họa | Mục tiêu | Điều phải kiểm tra trước dùng thật |
| --- | --- | --- | --- |
| Dev/lab | 1–2 vCPU, 1–2 GiB RAM, disk thử nghiệm | Hiểu CLI, AMQP, thử cơ chế | Không đại diện throughput/HA |
| Production tải nhẹ–vừa | **Ít nhất 4 cores, 4 GiB RAM/node** theo hướng dẫn | Có nền đủ kiểm thử | Watermark, queue counts, TLS, CPU throttling |
| Quorum workload nhiều message | Có thể cần 4–8+ cores, 8–16+ GiB/node | WAL/replication và backlog tốt hơn | Đo Raft WAL, IOPS, p95 confirm, peak backlog |
| Stream throughput/retention lớn | Sizing bằng tốc độ byte/s, retention và disk I/O | Lưu/đọc log ổn định | SSD/NVMe, network, segment retention, replication |
| Nhiều client connections | Sizing RAM/FD và TCP buffers | Tránh socket exhaustion | Peak connections/node, FD, memory/process count |

Các khoảng 4–8+ và 8–16+ GiB là **gợi ý kịch bản để thử nghiệm**, không phải số liệu RabbitMQ cam kết. Cần test tải với application thực và độ dự phòng khi node down.

## 3. Chọn CPU: đo work thực tế trước khi scale

### 3.1. RabbitMQ dùng CPU cho những hoạt động nào?

| Hoạt động | CPU thường tiêu thụ ở đâu? |
| --- | --- |
| Chấp nhận nhiều TLS/AMQP connections | TLS handshakes, xác thực, frame encode/decode, heartbeat |
| Exchange routing | Match routing keys/bindings, fan-out sang nhiều queue |
| Classic queues | Queue processes, delivery, persistence/index |
| Quorum queues | Leader + followers, Raft coordination, log management, replication |
| Streams | Message append, compression (nếu có), retention/index, consumers |
| Consumer delivery/ack | Lập lịch Erlang processes, thông điệp in-flight, ack bookkeeping |
| Metrics/management | Thu thập/serialize số liệu, đặc biệt nhiều queues/connections |
| Connection/channel churn | Tạo và dọn processes/handles, sockets và metadata liên tục |

Erlang runtime sử dụng scheduler threads để chạy Erlang processes trên nhiều CPU. Tuy vậy, **một queue hot hoặc một queue leader có thể trở thành nút cổ chai**: nâng node từ 4 lên 16 vCPU không có nghĩa throughput của một queue đơn lẻ tăng bốn lần.

### 3.2. Chỉ số cần nhìn để biết thiếu CPU hay thiếu thứ khác

- CPU usage theo **từng node**, theo phút và p95; trong container xem cả **CPU throttling**.
- Erlang scheduler utilization/run queue khi workload căng.
- Publisher confirm throughput/latency; consumer delivery/ack throughput.
- Queue leader placement và number of hot queues; số connections/channels.
- Disk IOPS, fsync latency, disk utilization và TCP retransmits.
- Application DB/API p95 latency và consumer successful commits/s.

Ví dụ:

```text
RabbitMQ node A: CPU 95%, confirm latency tăng
RabbitMQ node B: CPU 30%, node C: CPU 25%
Một quorum queue leader đang ở node A, còn các queue khác ít tải

=> Cần kiểm tra leader placement, partitioning và queue topology;
   tăng 4 vCPU cho cả B, C có thể không giải quyết nút cổ chai ở A.
```

Ngược lại, nếu CPU chỉ 30% nhưng disk fsync p99 tăng hàng trăm ms, cần xem **storage latency**, không ưu tiên mua thêm CPU.

### 3.3. Sizing CPU thực nghiệm

Một phương pháp có thể tái lập:

1. Cấp một cấu hình ban đầu theo production minimum và chạy RabbitMQ đúng queue type/replicas.
2. Chạy payload p95, TLS, publisher confirms, manual consumer acknowledgements và DB mock/realistic delay.
3. Tăng arrival rate theo bậc có giới hạn; ghi CPU, throttling, confirm latency, ack rate, disk p99 latency.
4. Xác định throughput **bền vững** trước khi latency hoặc alarms tăng mạnh.
5. Để dư CPU cho peak/replay/failover; chạy thêm test khi một node không phục vụ.
6. Chỉ thêm vCPU/nodes sau khi biết nút cổ chai đang là Erlang scheduler, một queue leader, storage, network hay backend DB.

**Tránh CPU overcommit quá mức trên VM và CPU limit quá thấp trên Kubernetes.** Cgroup throttling có thể làm tăng tail latency, khiến broker chậm trả publisher confirms dù CPU trên máy host còn đủ.

### 3.4. Tăng node không thay thế thiết kế queue

Khi mở rộng từ ba node lên năm node:

- Số connection có thể phân tán rộng hơn.
- Queue leaders/replicas có thêm vị trí đặt; một số workload nhiều queues có thể tăng throughput.
- **Một queue duy nhất** không tự biến thành năm queue độc lập.
- Cluster metadata và replication có overhead; số node tăng không kéo theo hiệu năng tuyến tính.

Nếu một queue hot đang là giới hạn, cân nhắc sharding theo tenant/hash business key hoặc dùng stream/super stream phù hợp, đồng thời giữ thứ tự message theo key nếu nghiệp vụ yêu cầu.

## 4. Chọn RAM: watermark không phải memory hard limit

### 4.1. Cơ chế memory alarm

Mặc định RabbitMQ dùng:

```ini
# RabbitMQ 4.x default: khoảng 60% RAM node được runtime nhận diện
vm_memory_high_watermark.relative = 0.6
```

Khi footprint RabbitMQ vượt ngưỡng, memory alarm được kích hoạt và **publishing connections có thể bị chặn trên toàn cluster**. Khi bộ nhớ giảm xuống ngưỡng an toàn, broker có thể bỏ alarm. Mức này **không phải hard cap**: Erlang VM vẫn có thể dùng thêm RAM; nếu hết RAM/cgroup limit, OS có thể kết thúc process.

Không xem câu “node có 8 GiB” là “RabbitMQ dùng được toàn bộ 8 GiB”:

```text
VM/node RAM           : 8 GiB
RabbitMQ watermark    : 0,6 × 8 = 4,8 GiB
Phần dành cho OS/cache: khoảng 3,2 GiB trong mô hình đơn giản

Memory alarm phát tại khoảng 4,8 GiB RabbitMQ footprint;
không phải đến khi VM dùng đủ 8 GiB mới bắt đầu bảo vệ.
```

Tài liệu hướng dẫn khoảng `vm_memory_high_watermark.relative = 0.4–0.7` với VM production, và cảnh báo cẩn trọng trên `0.7` vì cần RAM cho OS/filesystem cache. **Không hạ/tăng ngưỡng chỉ để làm biến mất alarm**; phải kiểm tra áp lực backlog, connections, binaries, quorum WAL và available memory thật.

### 4.2. Container/Kubernetes: ưu tiên absolute watermark

Trong container, RabbitMQ có thể không luôn phát hiện chính xác cgroup memory limit. Vì vậy thường nên đặt **absolute memory watermark**, hoặc sử dụng RabbitMQ Cluster Operator để Operator cấu hình phù hợp:

```ini
# Ví dụ pod/VM có 8 GiB RAM dành riêng cho RabbitMQ.
# Đây là ví dụ sizing, không phải giá trị tự động an toàn.
vm_memory_high_watermark.absolute = 4Gi
```

Điểm cần cân nhắc khi đặt 4Gi:

- Headroom cho Erlang allocator, kernel/socket buffers, OS filesystem page cache.
- Cgroup limit và `OOMKilled` của container; cả page cache có thể ảnh hưởng container memory usage.
- Quorum/stream WAL/segments và load tăng trong lúc catch-up.
- Runtime có thể dùng **nhiều hơn** watermark, vì đây là cơ chế flow control chứ không giới hạn OS.
- Nếu dùng Operator, kiểm tra cấu hình nó tự sinh trước khi ghi đè; tránh song song hai nguồn cấu hình xung đột.

Ví dụ cấu hình **không nên làm**:

```ini
# Pod memory limit chỉ 4Gi nhưng watermark cũng 4Gi.
# RabbitMQ có thể OOM trước/sau khi alarm kịp phát huy tác dụng.
vm_memory_high_watermark.absolute = 4Gi
```

Nếu pod giới hạn 4Gi, phải chọn watermark thấp hơn **với khoảng trống được đo** thay vì đặt bằng hard limit.

### 4.3. Những thành phần ăn RAM

| Thành phần | Lý do sử dụng bộ nhớ |
| --- | --- |
| Erlang VM và process heap | Queue processes, consumers, timers, internal state |
| Connections/channels | TCP buffers, protocol state, heartbeats, security/TLS |
| Message binaries và in-flight deliveries | Payload, unacked messages, consumer prefetch |
| Queue metadata/topology | Queue, exchange, binding, policy, tracking state |
| Quorum queue Raft/WAL | Log entries đang được gom/ghi xuống đĩa, replication state |
| Streams | Buffers, index/cache, delivery state và OS page cache |
| Metrics/management | Thống kê số lượng lớn object, charts và endpoint response |

Không lấy `messages_ready × average_body_bytes` làm chính xác RAM của broker. Nhiều durable messages nằm trên đĩa, nhưng bộ nhớ vẫn tăng vì metadata, queue/consumer state và log buffers.

### 4.4. Lưu ý riêng quorum queue WAL

Quorum queues ghi qua Raft log/WAL. Một số tham số như:

```ini
# Chỉ điều chỉnh sau benchmark và theo đúng phiên bản RabbitMQ.
# Ví dụ giảm ngưỡng WAL, không phải tuning mặc định production:
# raft.wal_max_size_bytes = 64000000
```

có thể tác động cả memory và disk/flush frequency. Tài liệu RabbitMQ 4.4 nhấn mạnh **cấp ít nhất khoảng ba lần kích thước giới hạn WAL hiệu lực cho memory node**, nhiều hơn cho throughput cao (bốn lần là điểm thử tham khảo). Điều này **không** có nghĩa mỗi queue riêng có thêm từng ấy RAM hay tự chọn WAL size rồi nhân với số queue.

Trong production ưu tiên đo `memory_breakdown`, WAL metrics, allocator/RSS và performance trước khi thay giá trị. Không tự giảm WAL limit như biện pháp sửa mọi memory alarm.

## 5. Chọn đĩa: capacity và hiệu năng I/O là hai bài toán

### 5.1. Không dùng storage tạm cho dữ liệu quan trọng

Quorum queues và streams dựa trên dữ liệu bền vững. Node mất volume sau restart có thể phải đồng bộ lại toàn bộ replica; trong trường hợp xấu có thể mất khả năng khôi phục quorum hoặc làm quá tải network/leader.

**Nguyên tắc thiết kế:**

- Dùng **persistent volumes** với đặc tính fsync và durability đáng tin.
- Ưu tiên **SSD/NVMe** có latency ổn định, đặc biệt với quorum queues/streams.
- Mỗi RabbitMQ node có **data directory của riêng mình**; **không chia sẻ** cùng thư mục Mnesia/quorum/stream data cho nhiều node, dù filesystem dùng chung hỗ trợ POSIX.
- Tránh đặt RabbitMQ data directory trên distributed filesystem/NFS có semantics fsync/latency không phù hợp, trừ khi đã kiểm chứng với backend cụ thể.
- Quản lý mount/PVC cùng định danh node ổn định, khôi phục node/cụm theo runbook; không biến RabbitMQ stateful broker thành pod ephemeral tùy tiện.
- Snapshot/backup chiến lược riêng; một volume snapshot không tự thay thế high availability hoặc backup được kiểm tra restore.

### 5.2. Xác định backlog tối đa

Giả sử queue nhận ổn định:

```text
λ = 2.000 messages/s
Consumer down = 30 phút = 1.800 giây
B0 = 0, RabbitMQ vẫn chấp nhận publish

Backlog = λ × thời gian
        = 2.000 × 1.800
        = 3.600.000 messages
```

Nếu payload p95 khoảng **4 KiB** (4.096 byte), payload logic ở một queue:

```text
3.600.000 × 4.096
    = 14.745.600.000 bytes
    ≈ 13,73 GiB payload logic
```

Đây mới là **body bytes của message**, chưa có headers, index, Raft WAL, segment files, compaction/reclamation, DLQ/retry queue, phần publisher outstanding hoặc OS/filesystem overhead. Với quorum queue có ba replica, mỗi replica có data/log riêng; **tổng payload tương ứng trên ba node** khoảng:

```text
3 × 13,73 GiB = 41,19 GiB (payload replicated tối thiểu, xấp xỉ)

Giả định 1 replica nằm ở mỗi node:
    khoảng 13,73 GiB payload / node
    + dữ liệu queue khác, WAL, metadata, compaction
    + free disk reserve / node
```

**Không cấp mỗi node đúng 13,73 GiB disk**: con số trên chỉ là payload. Dung lượng đủ dùng cần tính **dung lượng đang có**, hoạt động phục hồi, retention/delayed retry/DLX và **dự phòng**.

### 5.3. Dùng disk overhead đo được

Một công thức planning hữu ích cho **từng node**:

```text
required_usable_disk(node)
   >= base_used(node)
      + Σ [peak_backlog_messages(queue_on_node)
           × measured_effective_bytes_per_message_per_replica]
      + stream_retention_bytes_on_node
      + recovery_compaction_temp_headroom
      + operating_free_space_reserve
```

Ví dụ kiểm thử cho thấy body 4 KiB tạo ra **5,5 KiB disk hiệu dụng/replica** trong giai đoạn backlog; giá trị 5,5 KiB này chỉ là **giả định test**:

```text
3.600.000 × 5.632 bytes
    = 20.275.200.000 bytes ≈ 18,88 GiB / replica

Nếu một node giữ 1 replica của queue này:
    18,88 GiB data growth dự báo
    + khoảng lưu trữ đã sử dụng
    + overhead của queue khác
    + khoảng trống cho compaction/recovery
    + disk_free_limit và buffer vận hành
```

Với topology nhiều queue, tính theo **replica placement thực tế**; không lấy tổng disk cả cluster chia ba khi các queue leader/replica hoặc streams không phân bố đều.

### 5.4. Disk free watermark: đủ chỗ để broker phanh

RabbitMQ mặc định:

```ini
disk_free_limit.absolute = 50MB
```

Mức **50MB phù hợp tutorial/dev**, nhưng thường không an toàn cho production. Khi disk free của node xuống dưới limit, RabbitMQ kích hoạt **disk alarm và chặn publisher**; trong khoảng chuyển trạng thái hoặc khi dữ liệu đang được flush, disk vẫn có thể hết trước khi alarm ngăn hoàn toàn mọi ghi.

RabbitMQ Production Deployment Guidelines gợi ý **disk free minimum watermark ít nhất cỡ memory high watermark**. Ví dụ nếu node có memory watermark 4GiB, disk free limit khoảng **4GiB trở lên** là điểm đánh giá tối thiểu; hệ thống backlog lớn có thể cần nhiều hơn.

```ini
# Ví dụ với volume/queue sizing đủ lớn
disk_free_limit.absolute = 8GB
```

**Phân biệt:** `disk_free_limit.absolute = 8GB` **không** giới hạn queue tổng cộng 8GB; broker muốn luôn còn **ít nhất 8GB trống** trên filesystem data dir. Nếu còn 9GB free mà disk đang mất 2GB/phút, đội vận hành cần alert từ trước, không đợi free nhỏ hơn 8GB.

### 5.5. Dung lượng đĩa đủ nhưng disk chậm vẫn thất bại

Quorum queues persist data xuống đĩa và streams cũng rất disk-I/O-heavy. Hai SSD cùng ghi “1 TB” có thể có:

- IOPS random write khác nhau.
- Fsync latency p95/p99 khác nhau.
- Throughput tuần tự khác nhau.
- Burst credit/IOPS cap, noisy-neighbor effects khác nhau.
- Latency khi volume snapshot/replication hoặc compaction khác nhau.

Các chỉ số phải đo:

- Node disk read/write bytes/s, IOPS.
- Fsync/write latency p95/p99, disk queue depth, utilization/iowait.
- RabbitMQ publisher confirm latency (gắn với persistence/replication).
- Quorum leader/follower lag, WAL/segments, compaction.
- Disk free bytes so với `disk_free_limit` và tốc độ tăng backlog.

**Không giải quyết IOPS thiếu bằng việc chỉ tăng disk GB.** Với cloud block storage, capacity và provisioned IOPS/throughput đôi khi là những tham số độc lập.

## 6. CPU, RAM, disk phải tính cùng với replication và mạng

Một quorum queue ba replica có thể ghi lên ba disks và trao đổi dữ liệu giữa các node. Tăng disk của node A không giải quyết được node B có network yếu hoặc node C thiếu free disk.

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"AMQPS + confirms"| A["Node A / quorum leader"]
    A -->|"Raft replication"| B["Node B / follower"]
    A -->|"Raft replication"| C["Node C / follower"]
    A --- DA["Disk A"]
    B --- DB["Disk B"]
    C --- DC["Disk C"]
    A -.->|"publisher confirm khi đạt điều kiện quorum"| P
```

Đối với network, RabbitMQ production guide dùng một công thức sơ bộ cho throughput tối thiểu:

```text
minimum_link_bits_per_second ≈ MR × MS × 1,10 × 8

MR: p95 messages/s
MS: p95 message size, bytes
1,10: phần dự phòng protocol metadata
```

Ví dụ 2.000 message/s × 4.096 byte × 1,1 × 8 ≈ **72,1 Mbit/s** cho **một luồng dữ liệu** theo ước lượng thô. Nó chưa cộng đầy đủ fan-out, quorum replication giữa các node, management traffic, client consumes, TLS overhead thực hoặc burst/sync. Không dùng 72 Mbit/s làm bảo đảm network minimum của toàn cluster ba node.

### 6.1. Failover làm tăng tải trên node còn lại

Nếu cluster ba node được sizing sát 100% CPU/IOPS/connection capacity khi cả ba chạy, một node mất sẽ dồn client và queue responsibilities lên hai node. Bảo đảm quorum queue có hai replica sống **không có nghĩa** hai node còn lại đủ năng lực throughput/SLO.

Cần thử:

- Đóng một node qua planned maintenance/`drain` theo runbook.
- Quan sát publisher confirm p95/p99, consumer throughput, disk IOPS và memory headroom.
- Để backlog phát sinh trong gián đoạn, sau đó đo thời gian catch-up.
- Kiểm tra replica recovery khi node quay lại: resynchronization tạo tải disk/network mới.
- Không rollout node tiếp theo trước khi replica và tài nguyên của cluster ổn định.

## 7. Giới hạn OS: file descriptors, sockets và Erlang ports

### 7.1. FD gồm cả TCP sockets và files

Trên Linux, RabbitMQ process tiêu thụ file descriptors cho:

- TCP sockets của publishers, consumers, cluster peers và listeners.
- Log/data/queue store files, segments/WAL.
- Pipes và các handle I/O khác.

Nếu FD gần hết, client mới có thể không kết nối được, các thao tác mở file bị chậm hoặc lỗi `EMFILE: too many open files`. RabbitMQ **không có resource alarm FD tương tự memory/disk alarm**, vì vậy cần monitor proactive.

Tài liệu RabbitMQ khuyến nghị production tối thiểu **cỡ 50K open file handles**, và hướng dẫn cài đặt trên Linux thường dùng **65.536** làm mốc khởi đầu. Hệ thống nhiều client/queues cần lớn hơn theo tính toán và đo thực tế.

### 7.2. Công thức sơ bộ cho `nofile`

Hướng dẫn production đưa gợi ý:

```text
recommended_open_file_handles
    ≈ 2 × p95_concurrent_connections_per_node
      + number_of_queues_on_node
```

Đây là **ước lượng ban đầu**, không phải giới hạn cứng. Ngoài queue count còn có file handles cho logs, stream segments và workload storage riêng; nên thêm operational reserve và kiểm thử.

Ví dụ:

```text
p95 connections/node = 10.000
Queue resources/node = 2.000

Ballpark nofile ≈ 2 × 10.000 + 2.000 = 22.000
Chọn mức triển khai ví dụ 65.536 FD để có headroom,
rồi đo fd_used / fd_total ở peak và sau failover.
```

Nếu cluster có 60.000 client connections và ba node phân bố đều, mỗi node dự kiến 20.000 connections **khi cả ba sống**; khi một node mất, LB/clients có thể dồn 30.000 hoặc hơn lên mỗi node còn lại. Sizing FD phải tính **peak sau failover** thay vì chỉ lấy số trung bình bình thường.

### 7.3. Per-process limit và runtime port limit

Có ít nhất hai lớp:

| Lớp | Cấu hình/nguồn | Kiểm tra |
| --- | --- | --- |
| Linux process limit | systemd `LimitNOFILE`, container runtime ulimit | `/proc/<beam-pid>/limits` |
| Erlang runtime port limit | `ERL_MAX_PORTS` | `rabbitmqctl eval 'erlang:system_info(port_limit).'` |
| Kernel-wide handles | `fs.file-max`, process/file usage | `sysctl fs.file-max`, OS metrics |

RabbitMQ Networking Guide lưu ý `ERL_MAX_PORTS` thường mặc định khoảng **65.536**. Nếu đặt `nofile` cao hơn đáng kể, cần chỉnh `ERL_MAX_PORTS` phù hợp; chỉ tăng ulimit nhưng runtime vẫn thấp có thể không đạt số kết nối mong muốn.

Đo trên **PID của RabbitMQ process đang chạy**, không lấy `ulimit -n` của terminal administrator làm bằng chứng server đã nhận giới hạn mới.

### 7.4. Ví dụ systemd drop-in

Trên VM Linux dùng systemd, một ví dụ:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

Sau khi được triển khai có kiểm soát, áp dụng:

```bash
sudo systemctl daemon-reload

# Restart chỉ trong maintenance window, đảm bảo HA/quorum trước.
sudo systemctl restart rabbitmq-server

# Kiểm tra trạng thái service và limits thực tế
sudo systemctl status rabbitmq-server
rabbitmq-diagnostics status
rabbitmqctl eval 'erlang:system_info(port_limit).'
```

Nếu cần limit > 65.536, có thể phải đặt `ERL_MAX_PORTS` qua cấu hình môi trường của service trước khi restart. Không tự tăng lên hàng trăm nghìn mà không kiểm tra RAM, client connection churn, CPU và resource usage thực.

### 7.5. Kiểm tra limit trên Linux

```bash
# Xem server đang báo FD, memory, disk, Erlang runtime
rabbitmq-diagnostics status

# Lấy PID Erlang VM theo diagnostic status hoặc service manager,
# thay <BEAM_PID> bằng PID thực:
cat /proc/<BEAM_PID>/limits

# Kiểm tra kernel-wide maximum file handles
sysctl fs.file-max

# Trên host systemd: cấu hình limit của service
systemctl show rabbitmq-server -p LimitNOFILE
```

Chú ý: trên Kubernetes, PID namespace và quyền truy cập `/proc` khác VM. Cần chạy lệnh trong đúng container hoặc môi trường quản trị được phép; không giả định đổi config trên host đã tác động lên process đang chạy.

### 7.6. Những giới hạn hệ điều hành liên quan khác

| Giới hạn/yếu tố | Tình huống cần quan tâm | Thực hành |
| --- | --- | --- |
| TCP listen backlog | Nhiều client reconnect cùng lúc | Kiểm tra kernel `net.core.somaxconn` và backlog listener thật |
| TCP buffers | Hàng chục nghìn connections hoặc payload lớn | Theo dõi memory per connection, cân nhắc sizing buffers có kiểm thử |
| Ephemeral ports / TIME_WAIT | Ứng dụng tạo connection cho mỗi message hoặc proxy churn cao | Ưu tiên connection reuse; không vội vã chỉnh kernel timeouts |
| Process/thread scheduling | Quá nhiều channels/processes/queues, CPU throttling | Đo Erlang scheduler/run queue và resource footprint |
| Filesystem inode/quota | Disk còn byte nhưng tạo file lỗi | Kiểm tra `df -i`, mount quotas, read-only/errors |
| Page cache và swap | RAM sát cgroup limit/host pressure | Chừa RAM OS/cache, kiểm tra swap/OOM events |
| DNS và file/network firewall | Cluster/CLI không tìm peer, failover khó | Node names ổn định, DNS hai chiều và distribution ports đúng |
| Clock synchronization | Metrics, tracing và audit timestamps lệch | Dùng NTP/time sync, đo time drift |

**Không copy một bộ `sysctl` ngẫu nhiên từ Internet** vào production. Các tham số kernel liên quan TCP queue, limits và memory cần được xem theo Linux/kernel version, container runtime, network topology, rồi load test.

## 8. Ví dụ cấu hình production trên VM Linux

Giả sử một node có:

- VM chuyên dụng: **4 vCPU, 8 GiB RAM**;
- NVMe/SSD volume bền vững, **200 GiB** cho RabbitMQ data;
- Cụm ba node, các queue quan trọng dùng quorum queue ba replica;
- Một network private ổn định, TLS cho publisher/consumer và quyền truy cập giới hạn.

Đây là **bài toán minh họa**, không phải cấu hình tối ưu mặc định.

### 8.1. `rabbitmq.conf`: bảo vệ tài nguyên

```ini
# Ví dụ trên VM 8 GiB. Chừa headroom OS/page cache.
vm_memory_high_watermark.absolute = 4Gi

# Chọn theo backlog dự báo và thời gian phản ứng.
disk_free_limit.absolute = 8GB

# Mọi thông số khác như TLS listener, users/vhosts,
# queue policies, cluster settings phải được quản lý riêng.
```

`vm_memory_high_watermark.absolute` là ngưỡng RabbitMQ bắt đầu chặn publishers; không phải giới hạn OS. `disk_free_limit.absolute` là **free bytes tối thiểu**, không phải quota queue.

### 8.2. FD/process và thư mục dữ liệu

- Đặt `LimitNOFILE=65536` trên service.
- Đảm bảo `ERL_MAX_PORTS` đủ nếu hệ thống đòi trên mức mặc định.
- Mount volume bền vững đến **RabbitMQ data directory thật**. Không đo nhầm filesystem root.
- Mỗi node có thư mục dữ liệu riêng, đúng node name; không clone live data directory qua node khác.
- Giám sát log, đĩa và bộ nhớ trên từng node; tránh cài DB chung IOPS-heavy với RabbitMQ.

### 8.3. Đọc lại sau khi khởi động

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics alarms
rabbitmq-diagnostics listeners

rabbitmqctl eval 'erlang:system_info(port_limit).'

# Kiểm tra thư mục dữ liệu thực tế được status báo;
# ví dụ đường dẫn mặc định trên nhiều Linux installation:
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

Nếu `status` báo memory limit hoặc disk free limit khác điều dự kiến, phải điều tra **cấu hình nào có hiệu lực** trước khi đưa node vào cluster production. Đọc các tham số trong `rabbitmq.conf` không đủ xác minh runtime có dùng chúng.

## 9. Ví dụ Kubernetes: resource requests/limits và PVC

Kubernetes thêm cgroups, CPU throttling, PVC, storage class, network policy, pod eviction và node scheduling vào bài toán. RabbitMQ khuyến nghị dùng **RabbitMQ Cluster Operator** để quản lý cluster/pod, vì Operator biết các yêu cầu đặc thù của stateful broker và có thể tự cấu hình memory threshold từ resources.

### 9.1. Ý nghĩa của requests và limits

| Cấu hình Kubernetes | Nghĩa | Rủi ro nếu đặt sai |
| --- | --- | --- |
| `resources.requests.cpu` | CPU scheduler dùng để bố trí pod | Quá thấp dễ colocate quá nhiều workload, tranh chấp CPU |
| `resources.limits.cpu` | CPU có thể bị throttled khi đạt quota | Đặt quá thấp gây confirm latency và tail latency tăng |
| `resources.requests.memory` | Memory scheduler dự kiến dành cho pod | Quá thấp có thể đặt node quá đông, tạo áp lực |
| `resources.limits.memory` | Cgroup hard memory limit | Vượt limit có thể OOMKilled, kể cả memory watermark thấp hơn |
| PVC size | Dung lượng volume yêu cầu | Không cam kết IOPS/throughput hoặc latency |
| StorageClass | Backend lưu trữ, fsync/latency và reclaim policy | Chọn loại chậm làm quorum confirm kéo dài |

Ví dụ **fragment Kubernetes** mô tả mong muốn tài nguyên **cho một container RabbitMQ**, không phải manifest RabbitmqCluster hoàn chỉnh:

```yaml
# Fragment thuộc pod spec/container spec, KHÔNG deploy trực tiếp.
containers:
  - name: rabbitmq
    resources:
      requests:
        cpu: "4"
        memory: "8Gi"
      limits:
        cpu: "4"
        memory: "8Gi"
```

Khi dùng Operator, đặt resources qua **trường API của Operator phiên bản đang dùng**, không copy fragment trên vào sai vị trí của custom resource. Operator có thể tự sinh `vm_memory_high_watermark.absolute` từ memory limit; **không ghi đè bằng giả định khác** khi chưa kiểm tra cấu hình hiệu lực.

### 9.2. PVC và scheduling

- Mỗi pod/node cần **PVC riêng** có storage đủ nhanh và độ bền phù hợp; không dùng cùng data dir.
- Ưu tiên phân bố replicas trên nhiều worker nodes/availability zones khi hạ tầng cho phép và latency liên vùng đáp ứng yêu cầu cluster.
- Không tùy tiện dùng ephemeral storage cho Mnesia/quorum/stream data.
- Kiểm tra `volumeBindingMode`, topology/zone của storage, khả năng reschedule pod với PVC.
- Dùng `PodDisruptionBudget` và rolling update có kiểm tra quorum; đừng evict đồng thời hai trong ba node khi quorum queue có ba replica.
- Duy trì định danh node ổn định qua StatefulSet/headless Service, tránh thay hostname và mất liên hệ với dữ liệu cũ.

### 9.3. CPU throttling, OOMKilled và disk pressure

Khi ứng dụng thấy publisher confirm p99 tăng:

1. Xem `container_cpu_cfs_throttled_seconds_total` hoặc metric tương ứng của Kubernetes/runtime.
2. Kiểm tra CPU use và limit/request, scheduler run queue, node oversubscription.
3. Xem `container_memory_working_set_bytes`, memory limit và OOMKilled reason.
4. Xem PVC free/latency/IOPS, kubelet disk pressure, RabbitMQ alarms.
5. Phân biệt network/DB dependency với broker bottleneck.

**OOMKilled có thể diễn ra trước khi memory alarm giải cứu hệ thống** nếu watermark sát hard limit hoặc memory tăng đột ngột. Đặt readiness/liveness probes đúng; tránh dùng memory/disk alarm để tự restart liên tục một node stateful đang thiếu tài nguyên.

## 10. Giám sát resource usage và rủi ro trước khi alarm

### 10.1. Chỉ số RabbitMQ cấp node

| Chỉ số | Nguồn | Dùng để làm gì? |
| --- | --- | --- |
| `mem_used`, `mem_limit`, `mem_alarm` | Management API `/api/nodes` | RAM so với watermark và alarm state |
| `disk_free`, `disk_free_limit`, `disk_free_alarm` | Management API | Free disk so với low-watermark |
| `fd_used`, `fd_total` | Management API | FD ratio và headroom |
| `rabbitmq_process_resident_memory_bytes` | Prometheus `/metrics` | Resident memory theo node |
| `rabbitmq_resident_memory_limit_bytes` | Prometheus | Memory watermark byte |
| `rabbitmq_disk_space_available_bytes` | Prometheus | Free disk thực |
| `rabbitmq_disk_space_available_limit_bytes` | Prometheus | Disk free watermark |
| `rabbitmq_process_open_fds` | Prometheus | Đang dùng bao nhiêu FD |
| `rabbitmq_process_max_fds` | Prometheus | FD limit node |
| `rabbitmq_alarms_memory_used_watermark` | Prometheus | Memory alarm (0/1) |
| `rabbitmq_alarms_free_disk_space_watermark` | Prometheus | Disk alarm (0/1) |

Các metric names dựa trên RabbitMQ Prometheus exporter 4.x. Kiểm tra `/metrics` ở version thực tế trước khi dùng rule; dashboard sẽ sai nếu scrape endpoint/detailed-family khác nhưng vẫn dùng tên metric cũ.

### 10.2. Cảnh báo nên đặt trước điểm nguy hiểm

Ví dụ công thức vận hành:

```text
memory_headroom_bytes = memory_watermark_bytes - memory_used_bytes

disk_headroom_bytes   = disk_free_bytes - disk_free_limit_bytes

fd_headroom_count     = fd_total - fd_used
fd_usage_ratio        = fd_used / fd_total
```

Nếu disk free còn 20 GiB, disk limit 8 GiB và tốc độ đầy đĩa 2 GiB/phút:

```text
headroom = 20 - 8 = 12 GiB
time_to_disk_alarm ≈ 12 / 2 = 6 phút
```

Dù free disk đang còn **20 GiB**, với tốc độ ghi hiện tại incident có thể ở sát ngưỡng! Alert phải xét **tốc độ thay đổi**, không chỉ free GB.

### 10.3. Các biểu đồ không thể thiếu

```text
Dashboard / node
 ├─ CPU usage + throttling + Erlang scheduler pressure
 ├─ RabbitMQ RSS / memory watermark / cgroup memory / OOM
 ├─ Disk free / disk limit / fill rate / fsync latency / IOPS
 ├─ Open FDs / FD limit / socket count / connection churn
 ├─ Queue ready + unacked + bytes, publish & ack rates
 ├─ Publisher confirm p95/p99, blocked state, nack/timeout
 ├─ Quorum/stream replica status, WAL/leader and recovery
 ├─ Network throughput, retransmits and inter-node RTT
 └─ Scrape availability, cluster partitions and pod/service status
```

Từng metric cần có **per-node view**, vì node A chạm disk limit có thể chặn publish toàn cluster dù trung bình disk usage còn tốt. Cảnh báo dựa trên `max`/`min` theo node phù hợp, không trung bình toàn cluster rồi che hotspot.

## 11. Cách nhận diện nút cổ chai từ dấu hiệu thực tế

| Dấu hiệu | Khả năng chính | Cần đo trước khi tăng tài nguyên |
| --- | --- | --- |
| CPU gần 100%, disk latency vẫn thấp | CPU-bound routing/queue/TLS/metadata | Per-node CPU, scheduler, leader, channel/connection churn |
| CPU thấp nhưng confirm p99 rất cao | Disk fsync/IOPS, network replication, quorum leader | Disk latency, queue member health, RTT |
| RSS gần watermark, publishers bị chặn | Memory pressure, connections/queues, WAL | `memory_breakdown`, cgroup, page cache, backlog |
| Disk free thấp, disk alarm | Backlog/retention, queue replicas, logs | Data directory mount, queue/stream bytes, reclaim/compaction |
| FD gần limit, connections mới lỗi | High connection count hoặc churn/file handles | `fd_used/fd_total`, OS `nofile`, Erlang port limit |
| CPU/IO/disk thấp mà ack/s không tăng | DB/API bottleneck, consumer concurrency/prefetch | DB p95 latency, successful ack, retry rate |
| Sau 1 node failover, cả hai node còn lại bị nghẽn | Sizing không có failover headroom | Rebalanced connections/queue leaders, quorum health |
| Network throughput cao, retries tăng | Payload/replication/reconnect, packet loss | Bytes/s per node, RTT, retransmits, QoS/MTU |
| Queue count tăng theo request ID | Tạo queue per request/tenant churn | Queue creation rate, metadata usage, owner/lifecycle |

**Nguyên tắc:** không tăng RAM vì CPU cao, không tăng CPU vì disk chậm, không chỉ tăng disk capacity khi IOPS thấp. Đặt một giả thuyết, đo đúng tầng và thử thay đổi có kiểm soát.

## 12. Kịch bản sizing đầy đủ: hệ thống đơn hàng ba node

### 12.1. Đầu vào giả định

```text
Cluster: 3 nodes, quorum queue 3 replicas
Arrival peak: 2.000 messages/s tới orders.created.q
Payload p95: 4 KiB (4.096 bytes)
Consumer outage cần chịu: 30 phút
Connections toàn cluster: 1.500 bình thường, 2.400 sau failover/burst
Topology: còn nhiều queue khác không tính trong bài này
SLO: publisher confirm ổn định khi 1 node bị bảo trì
```

### 12.2. Tính backlog và disk

```text
Outage seconds = 1.800
Backlog messages = 2.000 × 1.800 = 3.600.000

Payload/replica = 3.600.000 × 4.096
                = 14.745.600.000 bytes ≈ 13,73 GiB

Nếu 3 replicas:
    tổng payload logic across replicas ≈ 41,19 GiB
    mỗi node lưu 1 replica ≈ 13,73 GiB payload
```

Sau đó cộng:

- Quorum WAL/index/segment/compaction theo **bytes/message thực đo**.
- Queue/stream khác có replica trên node ấy.
- Retention backlog sau khi consumer khôi phục, DLQ/retry, spike/replay.
- Base filesystem/data usage của RabbitMQ hiện có.
- `disk_free_limit` và headroom trước alarm.
- Volume resize/migration time, snapshots/logs, khả năng chịu một disk failure.

Ví dụ chọn **200 GiB SSD/PVC mỗi node** là **ứng viên để benchmark** trong kịch bản trên, không thể xác nhận đủ chỉ từ 3,6 triệu message của một queue. Hệ thống có nhiều queue/streams có thể cần gấp nhiều lần.

### 12.3. CPU/RAM/FD đề xuất **để thử nghiệm**

| Thành phần | Giá trị lab/staging production-like đề xuất thử | Vì sao phải đo tiếp? |
| --- | --- | --- |
| CPU | 4 vCPU/node để bắt đầu, nâng nếu benchmark cần | Quorum leader placement, TLS, queue routing, replication |
| RAM | 8 GiB/node | Quorum WAL, Erlang runtime, TCP buffers, OS page cache |
| Memory watermark | 4 GiB absolute/node | Cần đo RSS/cgroup để không OOM |
| Disk | 200 GiB SSD/NVMe bền/node | Backlog + replica + free headroom + stream/queue khác |
| Disk free limit | 8GB/node | Tốc độ tăng disk có thể yêu cầu reserve lớn hơn |
| FD | 65.536/node làm khởi điểm | Test connections sau failover, queue/file count |
| Network | Private link đủ throughput/latency thấp | Raft replication, client delivery, failover catch-up |
| Queue replicas | 3 theo nhu cầu HA đã chọn | Phải phân bố đúng node; đa số 2/3 để ghi an toàn |

Bảng trên **không phải bill of materials đã được duyệt**. Chỉ sau khi chạy workload có messages/s, bytes/s, ack delay, publisher confirms, consumer failure, disk latency và RAM/FD thực tế mới có thể chốt production sizing.

### 12.4. Ước lượng nhu cầu xả backlog

Sau 30 phút outage có `3.600.000` message. Khi hệ thống phục hồi, producer vẫn gửi `2.000/s`:

```text
Nếu consumer xử lý 4.000 successful ack/s:
    net drain = 4.000 - 2.000 = 2.000/s
    clear time = 3.600.000 / 2.000 = 1.800 s = 30 phút

Nếu cần xả trong 15 phút (900 s):
    μ_required = λ_new + backlog / target_seconds
               = 2.000 + 3.600.000 / 900
               = 6.000 successful ack/s
```

Điều này có thể yêu cầu scale consumer, DB, network/queue topology **và** broker; chỉ tăng disk giúp **giữ backlog**, không làm backlog tự xả nhanh hơn.

## 13. Load test và xác nhận cấu hình trước go-live

### 13.1. Dùng workload tương đương production

Một bài PerfTest thuần RabbitMQ chỉ phản ánh những gì công cụ đã được cấu hình mô phỏng. Khi sản phẩm thực dùng quorum queues, persistence, publisher confirms, manual ack và Java/Spring processing:

- Benchmark phải bật queue type và replication chính xác.
- Payload có distribution kích thước thực; dùng p95/p99, không chỉ 100-byte message.
- Publisher confirms và số outstanding in-flight phải tương đương.
- Consumers ack thủ công/khối lượng xử lý hợp lý; DB/API latency cần được đo riêng.
- TLS, DNS, network path và LB tương tự production.
- Data volume đã có queue backlog/compaction; không chỉ test queue luôn rỗng.
- Thử cả steady load, peak burst, consumer outage, node loss và catch-up.

### 13.2. Quy trình đo theo bước

1. **Baseline:** CPU/RAM/disk/FD/IOPS khi không có traffic; log config và versions.
2. **Steady state:** chạy tải đến trung bình, ghi p50/p95/p99 publish confirm và ack throughput.
3. **Peak:** tăng arrival rate theo bậc, không vượt disk limit; ghi throughput ổn định và điểm latency tăng.
4. **Backlog:** tạm dừng consumer trong staging (không dừng broker), đo disk growth và RAM; đối chiếu công thức.
5. **Recovery:** mở lại consumer, đo `μ_success`, thời gian clear backlog, replica compaction.
6. **Failover:** có kiểm soát dừng/drain một node, đo CPU/disk/FD của hai node còn lại.
7. **Reconnect storm:** mô phỏng clients reconnect theo kịch bản thực, không tạo hàng chục nghìn kết nối ngoài kiểm soát.
8. **Acceptance:** so sánh với SLO và headroom tối thiểu, lưu kết quả; chỉ nâng cấu hình nếu nút cổ chai rõ ràng.

### 13.3. Tiêu chí nghiệm thu có thể dùng làm mẫu

| Tiêu chí | Ví dụ điều kiện cần chứng minh bằng test |
| --- | --- |
| Publishing | Không có message mất ngoài semantics đã chấp nhận; xác định rõ confirm/nack/timeout |
| Consumer processing | Ack/s đạt nhu cầu, idempotency và retry/DLX hoạt động |
| CPU | Không sustained throttling hoặc saturation nguy hiểm ở peak |
| RAM | Memory dùng còn headroom trước watermark, không OOMKilled |
| Đĩa | Free > disk limit và còn buffer đáp ứng incident response time |
| I/O | Fsync latency không phá publisher confirm SLO |
| FD | Còn dư FD/ports ngay cả sau failover/reconnect |
| Replication | Quorum có đa số, replica recovery không gây resource alarm dây chuyền |
| Observability | Scrape từng node; alerts gửi tới đúng owner/runbook |
| Recovery | T_clear và event end-to-end lag đạt mục tiêu |

## 14. Runbook cho các lỗi tài nguyên sau triển khai

### 14.1. CPU cao và publisher confirm chậm

1. Kiểm tra CPU từng node, cgroup throttling/VM steal time, RabbitMQ scheduler run queue.
2. Đo queue leader placement, TLS connection churn và fan-out.
3. So sánh disk fsync latency/network RTT và application DB latency.
4. Nếu CPU thực sự là giới hạn, tăng cores hoặc phân bố workload/queue leaders; nếu queue hot, cân nhắc sharding.
5. Duy trì publisher confirms, không tắt để đạt benchmark cao hơn mà đánh mất bảo đảm cần thiết.

### 14.2. Memory alarm hoặc OOMKilled

1. Xem `rabbitmq-diagnostics alarms`, memory breakdown, watermark hiện tại.
2. Kiểm tra node/pod memory limit và cgroup/OOM events, number of connections, queue memory/WAL.
3. Giảm tốc publisher có kiểm soát, tăng consumer processing nếu downstream còn capacity.
4. Chọn thêm RAM hoặc điều chỉnh watermark **sau khi đo**; không đặt watermark ngang hard memory limit.
5. Khôi phục publisher confirm/outbox pending sau khi alarm clear, tránh replay ồ ạt.

### 14.3. Disk alarm hoặc I/O latency cao

1. Xác định **đúng filesystem data dir** và disk headroom.
2. Xem queue/stream backlog, WAL segments, retention và compaction, đo IOPS/fsync.
3. Mở rộng SSD/PVC hoặc bổ sung IOPS khi cần; phân biệt thiếu space với thiếu performance.
4. Không xóa thủ công RabbitMQ data/WAL/segment files để giải phóng dung lượng.
5. Khi storage phục hồi, theo dõi delayed messages, DLQ, publisher confirms và quorum health.

### 14.4. Cạn FD/connection lỗi

1. Xem `fd_used`/`fd_total`, process `nofile`, `ERL_MAX_PORTS`.
2. So sánh connections đang mở với connection churn, source client và queue files.
3. Sửa ứng dụng tạo connection/channel mỗi message, dùng pooling/caching đúng cách.
4. Nếu cần tăng `nofile`/runtime port limit, thực hiện rolling restart có kiểm tra quorum.
5. Xác minh limit thực của PID mới và tỷ lệ FD sau peak/failover.

## 15. Checklist triển khai và câu hỏi tự kiểm tra

### 15.1. Checklist trước production

- [ ] Có hồ sơ workload: message/s, payload p95, fan-out, queue type, replicas, retention/outage.
- [ ] Đã chọn CPU theo benchmark, không chỉ theo số message/ngày.
- [ ] Node production thử từ mốc 4 cores/4 GiB theo hướng dẫn và tăng theo workload.
- [ ] RAM cho RabbitMQ **và** OS/page cache, có memory watermark phù hợp; container ưu tiên absolute.
- [ ] Quorum/stream WAL và data directory nằm trên durable SSD/NVMe phù hợp, không share thư mục giữa nodes.
- [ ] Disk sizing tính backlog, replica placement, overhead/compaction và disk free reserve.
- [ ] `disk_free_limit` production đã được chọn lớn hơn mức tutorial 50MB.
- [ ] OS `nofile`, Erlang `ERL_MAX_PORTS`, sockets/FD đủ cho peak và failover; kiểm tra PID thực.
- [ ] Kubernetes resources, operator-generated config, PVC và pod scheduling không xung đột.
- [ ] CPU throttling, RAM/cgroup OOM, IOPS, fsync, FD, RabbitMQ alarms được monitor từng node.
- [ ] Publisher confirms, consumer manual acknowledgements, retry/DLX và idempotency được test dưới tải.
- [ ] Đã test mất một node, consumer outage, backlog catch-up và replica recovery mà không chạm alarm.
- [ ] Có quyền vận hành, secret/TLS, runbook, backup/restore plan và người chịu trách nhiệm cảnh báo.

### 15.2. Câu hỏi ôn tập

**Câu 1.** RabbitMQ production cần tối thiểu 4 cores và 4 GiB RAM/node. Có thể kết luận đó là cấu hình đủ cho 20.000 quorum messages/s?

> **Không.** Đây là mức tối thiểu tham khảo theo production guide; queue type, payload, replicas, confirms và disk latency quyết định capacity thực.

**Câu 2.** Container giới hạn memory 4Gi, đặt `vm_memory_high_watermark.absolute=4Gi` có an toàn không?

> **Không nên.** Watermark không phải hard cap, cần headroom OS/cgroup/allocator và đo trước khi chọn giá trị thấp hơn.

**Câu 3.** Cluster ba node, quorum queue ba replicas và backlog payload 10 GiB. Chỉ cần 10 GiB disk cho toàn cluster?

> **Không.** Mỗi replica lưu dữ liệu riêng; tổng payload replicated khoảng 30 GiB trước overhead. Cấp dung lượng theo từng node và tính disk free reserve.

**Câu 4.** Disk 500 GiB nhưng fsync p99 cao, publisher confirms chậm. Có cần ưu tiên tăng lên 1 TB không?

> Không nhất thiết. Cần đo **IOPS/latency**, có thể phải đổi storage class/provisioned IOPS/NVMe thay vì chỉ tăng GB.

**Câu 5.** `fd_used=50.000`, `fd_total=65.536`; memory/disk alarms đều false. Có thể bỏ qua FD không?

> **Không.** FD đang dùng hơn 75%, cần cảnh báo chủ động, kiểm tra số connections/file handles và peak reconnect/failover.

**Câu 6.** Đặt `LimitNOFILE=200000` nhưng RabbitMQ vẫn nhận ít connections hơn kỳ vọng. Cần kiểm tra gì?

> Process đã restart với limit mới chưa, `ERL_MAX_PORTS` có đủ không, RAM per connection và kernel/container limits. Không suy ra từ `ulimit` của shell.

**Câu 7.** Queue leader node A đang CPU 95%, B/C còn nhiều CPU. Thêm vCPU chỉ cho B/C có chắc tăng tốc queue A không?

> **Không.** Cần xác định queue leader bottleneck, phân phối tải, sharding hoặc tăng năng lực node đúng chỗ.

**Câu 8.** Quorum queue còn đủ hai trong ba replicas nên chắc chắn vẫn đáp ứng cùng throughput khi một node bị mất?

> **Không.** Quorum cho phép tiếp tục đồng thuận nhưng CPU/disk/network và client connections có thể dồn lên các node còn lại.

**Câu 9.** RabbitMQ disk alarm bật khi disk đã dùng 8GB hay khi disk trống xuống dưới 8GB với `disk_free_limit.absolute=8GB`?

> Khi **dung lượng trống** của filesystem dữ liệu xuống thấp hơn mức limit; không phải quota tổng dữ liệu queue.

**Câu 10.** Khi broker memory/disk alarm, publisher Java chưa có confirm nhưng ứng dụng đã phát sinh event. Có thể tính event nằm chắc trong queue không?

> Không. Confirm chưa về thì kết quả có thể không rõ. Cần giữ trạng thái pending ở outbox, retry idempotent và theo dõi backlog ngoài RabbitMQ.

## Tài liệu tham khảo

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): mức tối thiểu CPU/RAM, memory/disk thresholds, FD, lưu trữ và network, clustering.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermark, container cgroups và memory alarms.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit`, disk alarms và đặc điểm filesystem.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher back-pressure và tác động toàn cluster.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): file handle limit, `ERL_MAX_PORTS`, TCP sockets, bandwidth và ports.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): classic/quorum/stream storage và WAL.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, resource needs, disk/compaction và majority.
- [RabbitMQ — RabbitMQ on Kubernetes](https://www.rabbitmq.com/docs/kubernetes): Operator, resources, PVC và vận hành node.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): metrics và scrape per node.
- [RabbitMQ — Performance Testing](https://perftest.rabbitmq.com/): đo throughput và latency bằng RabbitMQ PerfTest.
- [RabbitMQ — Linux Installation](https://www.rabbitmq.com/docs/install-debian): systemd `LimitNOFILE`, container ulimits và verify.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): xử lý publish và consumer delivery bền vững.

**Ghi nhớ:** chọn CPU/RAM/disk/OS limits là **bài toán theo workload và mục tiêu phục hồi**, không phải cuộc thi chọn node mạnh nhất. Bắt đầu từ số queue, message size, peak arrival, replica placement, thời gian consumer down và SLO; thử nghiệm trên cấu hình sản xuất tương tự, giữ memory/disk/FD headroom, quan sát từng node và mở rộng đúng nút cổ chai.
