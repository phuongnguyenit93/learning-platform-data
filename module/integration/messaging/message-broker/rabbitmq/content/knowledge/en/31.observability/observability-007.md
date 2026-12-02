# Theo dõi bộ nhớ, đĩa, file descriptor và cảnh báo tài nguyên trong RabbitMQ

## Mục tiêu bài học

RabbitMQ là một thành phần trung tâm trong kiến trúc nhắn tin bất đồng bộ. Khi publisher Java/Spring AMQP gửi message nhanh hơn consumer có thể xác nhận, backlog tăng lên; quorum queue và stream có thể ghi dữ liệu lớn xuống đĩa; mỗi client connection tiêu thụ bộ nhớ, socket và **file descriptor (FD)**. Một broker có thể đang nhận kết nối nhưng sắp hết RAM, đĩa hoặc số file/socket được phép mở. Nếu chỉ quan sát số message trong queue, đội vận hành thường phát hiện vấn đề quá muộn.

Bài học thuộc chương **Quan sát hệ thống** của module RabbitMQ. Trọng tâm là **đo lường, nhận diện xu hướng và đặt cảnh báo sớm** cho ba tài nguyên quan trọng ở **cấp node**: RAM, dung lượng đĩa trống và file descriptors; đồng thời liên hệ chúng với publisher confirms, consumer acknowledgements, retry, dead-letter và quorum queue.

Sau bài này, bạn có thể:

1. Phân biệt **chỉ số đang dùng**, **ngưỡng broker**, **resource alarm** và **cảnh báo vận hành**.
2. Đọc đúng các chỉ số RAM, free disk và FD từ CLI, Management HTTP API, Prometheus và hệ điều hành.
3. Hiểu **memory/disk alarms chặn publisher** trên phạm vi cluster, còn **cạn FD không có resource alarm tương đương**.
4. Thiết kế dashboard và Prometheus alert rules với threshold minh họa, theo dõi xu hướng và độ dự phòng trước khi chạm ngưỡng.
5. Điều tra và xử lý có kiểm soát các kịch bản memory alarm, disk alarm, FD gần hết, container bị OOM kill và publisher confirm bị chậm.
6. Kiểm thử cảnh báo trong staging mà không làm hỏng dữ liệu hoặc tạo phản ứng dây chuyền ở production.

> **Phạm vi phiên bản:** Các cơ chế và metric name minh họa được đối chiếu theo tài liệu RabbitMQ 4.x hiện hành, đặc biệt Prometheus plugin và monitoring guide của RabbitMQ 4.4. Luôn kiểm tra metric thực tế tại endpoint của phiên bản triển khai; threshold cảnh báo bên dưới là **ví dụ thiết kế**, không phải giá trị SLO hoặc cấu hình mặc định áp dụng cho mọi cluster.

## 1. Hiểu ba loại tài nguyên trước khi đặt cảnh báo

| Tài nguyên | Chỉ số đang dùng | Giới hạn/ngưỡng so sánh | Khi tiến gần hoặc vượt giới hạn | Phản ứng của RabbitMQ |
| --- | --- | --- | --- | --- |
| **Bộ nhớ node** | `mem_used`, RSS/allocated memory, memory breakdown | `vm_memory_high_watermark`, `mem_limit` | RAM tăng do connection, queue, binary, backlog, allocator; có nguy cơ OOM | **Memory alarm** khi mức dùng vượt watermark; điều tiết các publisher |
| **Đĩa chứa dữ liệu node** | `disk_free`, byte còn trống, tốc độ ghi/đọc | `disk_free_limit` | Dữ liệu quorum/stream, queue backlog, WAL/segments/index tăng; có nguy cơ hết chỗ ghi | **Disk alarm** khi free space thấp hơn limit; điều tiết các publisher |
| **File descriptors của node** | `fd_used`, `fd_total`, open TCP sockets | Giới hạn OS `nofile` và Erlang runtime `ERL_MAX_PORTS` | Không còn khả năng mở file/socket; connection mới hoặc thao tác I/O có thể lỗi | **Không có memory/disk resource alarm riêng cho FD**; có thể gặp lỗi accept/open file |

Ba câu hỏi phải trả lời cho **từng node**:

- **Hiện tại:** đã dùng bao nhiêu RAM/FD, đĩa còn bao nhiêu byte?
- **Khoảng cách tới giới hạn:** còn bao nhiêu tài nguyên trước khi RabbitMQ hoặc OS không thể làm việc bình thường?
- **Xu hướng:** khoảng cách ấy đang giảm nhanh tới mức nào, và đội vận hành có đủ thời gian ứng phó không?

Chỉ số hiện tại và xu hướng có ý nghĩa hơn một con số đứng riêng. Ví dụ, còn 20 GiB đĩa có thể an toàn với tải 1 GiB/ngày nhưng rất nguy hiểm nếu quorum queue đang ghi thêm hàng chục GiB trong một giờ.

### 1.1. Resource alarm không phải monitor threshold

```text
BỘ NHỚ (used tăng):       bình thường --> ngưỡng cảnh báo sớm --> watermark --> memory alarm
ĐĨA (free giảm):          bình thường --> ngưỡng cảnh báo sớm --> disk_free_limit --> disk alarm
FILE DESCRIPTOR (used):   bình thường --> ngưỡng cảnh báo sớm --> giới hạn FD --> lỗi mở socket/file
```

- **Resource alarm của broker** là biện pháp tự bảo vệ khi tài nguyên đã rơi vào vùng nguy hiểm. Đó không phải là lúc bắt đầu quan sát.
- **Monitoring alert** do Prometheus/Alertmanager hoặc hệ thống vận hành cấu hình, ví dụ “RAM đã đạt 80% watermark trong 10 phút”.
- **Threshold cảnh báo phải nhỏ hơn mức sử dụng nguy hiểm** đối với RAM/FD; đối với đĩa, cảnh báo khi **dung lượng trống vẫn còn lớn hơn** `disk_free_limit`.
- Một node thiếu tài nguyên có thể gây **memory/disk alarm trên các connection publish của toàn cluster**. Vì vậy không chỉ theo dõi node mà Java/Spring client đang kết nối.

### 1.2. Kết nối, queue và vhost chia sẻ tài nguyên node

Virtual host cách ly tên exchange/queue, user và permissions; **không tự chia quota CPU/RAM/FD/đĩa**. Một workload nhiều connection hoặc backlog lớn trong vhost khác vẫn có thể kích hoạt alarm ảnh hưởng publishers của toàn cluster.

Mỗi node có giới hạn riêng. Với quorum queue/stream, dữ liệu replica còn liên quan đến lưu trữ của nhiều node; **số replica không thể suy ra từ số queue**. Khi lên dashboard phải nhận diện workload theo node, vhost, queue type và cách phân bố replicas.

## 2. Quan sát ở ba tầng để xác định nguyên nhân

```mermaid
flowchart TB
    A["Ứng dụng Java / Spring AMQP<br/>confirm latency · retry · ack · reconnect"]
    B["RabbitMQ broker<br/>mem_used · disk_free · fd_used · alarms · queue backlog"]
    C["Hệ điều hành / container / storage<br/>RSS · cgroup OOM · filesystem · IOPS · nofile"]
    A --> B --> C
    C -.->|"Giới hạn tài nguyên tác động ngược"| B
    B -.->|"Back-pressure và lỗi tới client"| A
```

| Tầng | Nhóm dữ liệu cần thu thập | Tác dụng |
| --- | --- | --- |
| **OS/VM/Kubernetes** | Cgroup memory limit, RSS, page cache, OOM kills, filesystem free bytes, I/O latency, file handle limits, TCP states | Phân biệt giới hạn thật của node/container và tác động của storage/network |
| **RabbitMQ node/cluster** | Watermark, memory breakdown, disk free/limit, FD used/total, memory/disk alarm, resource alarms toàn cluster | Xác định broker đang gần ngưỡng nào, node nào là nguồn cảnh báo |
| **Queue/connection** | Ready/unacked messages, queue bytes/type, publish/deliver/ack rates, active connections/channels/consumers, blocked connections | Tìm workload tạo áp lực và tác động tới message flow |
| **Application** | Publisher confirm duration/nack/timeout, callback blocked/unblocked, consumer processing time, ack/reject/retry/DLQ, business backlog age | Đo tác động người dùng và phân biệt lỗi broker với consumer downstream chậm |

**Không dùng `curl /metrics` hoặc Management UI làm nguồn quan sát duy nhất**: khi node mất mạng/đã OOM kill, endpoint cũng biến mất. Monitor nên theo dõi cả **scrape availability** và metric của OS/container, từ tất cả nodes.

## 3. Theo dõi bộ nhớ: mức dùng, watermark và nguyên nhân

### 3.1. Memory watermark hoạt động như thế nào?

RabbitMQ 4.x mặc định dùng:

```ini
# Ngưỡng memory alarm tương đương 60% tổng RAM mà node nhận diện
vm_memory_high_watermark.relative = 0.6
```

Khi memory footprint của RabbitMQ **vượt** ngưỡng, broker kích hoạt memory alarm và chặn/điều tiết các connection đang publish. Khi sử dụng RAM hạ xuống dưới ngưỡng và alarm được gỡ, publisher có thể tiếp tục. Memory alarm có thể lan tới những node khác trong cluster vì RabbitMQ muốn chặn nguồn ghi làm rủi ro toàn cụm tăng.

**Watermark là một điểm bắt đầu back-pressure, không phải hard cap của tiến trình.** RabbitMQ có thể vượt watermark trong một khoảng thời gian; OS/container vẫn có thể OOM kill broker nếu vượt memory limit thật.

Cách biểu diễn ngưỡng:

```ini
# Tùy chọn A: VM chuyên dụng, RAM node nhận diện chính xác
vm_memory_high_watermark.relative = 0.5

# Tùy chọn B: pod/container có memory limit cố định
# Chỉ chọn MỘT chế độ cho cấu hình thực tế:
# vm_memory_high_watermark.absolute = 2Gi
```

**Trên Kubernetes/Docker, nên ưu tiên absolute watermark** vì RabbitMQ không phải lúc nào cũng nhận diện đúng giới hạn cgroup. Ví dụ pod được cấp 4 GiB RAM, đặt watermark tuyệt đối 2 GiB chỉ là một lựa chọn minh họa; cần đo đạc thực tế để dành khoảng trống cho OS/page cache, memory allocator và đột biến.

### 3.2. Những chỉ số bộ nhớ cần xem cùng nhau

| Chỉ số | Nguồn | Cách đọc |
| --- | --- | --- |
| `mem_used` | Management API `/api/nodes` | Bộ nhớ RabbitMQ node đang sử dụng theo cơ chế báo cáo của broker |
| `mem_limit` | Management API `/api/nodes` | Ngưỡng byte kích hoạt memory alarm |
| `mem_alarm` | Management API `/api/nodes` | Trạng thái alarm ở node |
| `rabbitmq_process_resident_memory_bytes` | Prometheus `/metrics` | Bộ nhớ resident node theo metric của RabbitMQ |
| `rabbitmq_resident_memory_limit_bytes` | Prometheus `/metrics` | Memory high watermark, đơn vị byte |
| `rabbitmq_alarms_memory_used_watermark` | Prometheus `/metrics` | Trạng thái memory alarm |
| `memory_breakdown` | `rabbitmq-diagnostics` | Phân rã bộ nhớ theo nhóm component/allocator để tìm nguyên nhân |
| RSS/cgroup, swap, OOM | OS/Kubernetes | Rủi ro node bị kernel hoặc container runtime kết thúc |

Công thức chỉ báo cảnh báo sớm:

```text
memory_watermark_ratio =
    rabbitmq_process_resident_memory_bytes
    / rabbitmq_resident_memory_limit_bytes

Ví dụ cảnh báo ở 0.80:
    RabbitMQ đã dùng khoảng 80% memory watermark,
    KHÔNG phải 80% RAM host và KHÔNG phải memory alarm đã kích hoạt.
```

Không nhầm `mem_limit` với tổng RAM của máy. Với relative watermark `0.6` trên VM 16 GiB, watermark là khoảng 9,6 GiB; nếu ứng dụng cảnh báo khi dùng 80% watermark thì điểm cảnh báo nằm trước 9,6 GiB, không phải 80% tổng RAM.

### 3.3. Phân tích bộ nhớ khi tăng bất thường

Một số nguyên nhân thường gặp:

- Nhiều **connection/channel** được mở đồng thời, đặc biệt khi client không tái sử dụng connection.
- **Consumer prefetch** quá lớn làm tăng unacknowledged deliveries, message payload giữ trong bộ nhớ, trong khi consumer xử lý chậm.
- Queue backlog tích lũy vì tốc độ publish lớn hơn consume; classic/quorum/stream dùng bộ nhớ theo cách khác nhau.
- Plugin/metrics collection có cardinality cao, nhiều queue/consumer, topology hoặc metadata lớn.
- Erlang memory allocator/binary memory và garbage collection khiến RSS thay đổi không đồng đều với số message.
- Container nhận diện sai memory limit hoặc ứng dụng chạy cùng máy chiếm RAM lớn, dẫn đến áp lực hệ điều hành.

Các lệnh read-only:

```bash
# Tóm tắt tài nguyên, phiên bản và các ngưỡng node
rabbitmq-diagnostics -n rabbit@rmq-a status

# Phân rã RAM theo component/allocator
rabbitmq-diagnostics -n rabbit@rmq-a memory_breakdown

# Xem cấu hình hiệu lực (cẩn trọng khi chia sẻ output có thông tin nội bộ)
rabbitmq-diagnostics -n rabbit@rmq-a environment

# Số connection/channel/queue để đối chiếu workload
rabbitmqctl -n rabbit@rmq-a list_connections name state channels
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers
```

**Phân tích theo xu hướng:** nếu `mem_used` tăng nhưng `messages_ready` không đổi, kiểm tra số connection/channel, unacked, memory breakdown, binary usage và gần đây có thay đổi ứng dụng/metrics không. Không kết luận “queue đang quá đầy” chỉ vì RAM tăng.

## 4. Theo dõi đĩa: phân vùng dữ liệu, free bytes và tốc độ tăng backlog

### 4.1. Disk alarm đo dung lượng **còn trống**

Giá trị mặc định của RabbitMQ 4.x là khoảng **50 MB** free disk; mức này thường **quá thấp** cho production. Disk alarm xảy ra khi dung lượng trống của filesystem chứa **RabbitMQ node data directory** giảm xuống dưới `disk_free_limit`:

```ini
# Ví dụ production giả định có PVC/disk đủ lớn:
disk_free_limit.absolute = 10GB
```

Không nhầm `disk_free_limit.absolute = 10GB` với “queue chỉ được dùng tối đa 10 GB”. Đây là **mức trống tối thiểu** mà RabbitMQ cố giữ. RabbitMQ có thể tiếp tục ghi từ lúc alarm bắt đầu đến lúc flow control có hiệu lực; kiểm tra filesystem cũng theo chu kỳ, vì vậy đĩa vẫn có thể đầy trước khi broker phản ứng hoàn toàn.

RabbitMQ hỗ trợ một chế độ relative disk free limit; **relative ở đây được tính theo RAM node**, không phải phần trăm dung lượng ổ. Để vận hành dễ kiểm chứng, ví dụ trong bài dùng absolute disk free limit.

### 4.2. Chọn đúng filesystem đang chứa dữ liệu

Trên Linux/VM, không chỉ chạy `df -h /`: dữ liệu RabbitMQ có thể nằm trên disk riêng, PVC, volume hoặc mount khác. Hãy lấy database directory thực từ `rabbitmq-diagnostics status` và kiểm tra filesystem tương ứng:

```bash
# Giả định data dir thực ở /var/lib/rabbitmq/mnesia.
# Thay bằng đường dẫn lấy từ rabbitmq-diagnostics status.
df -h /var/lib/rabbitmq/mnesia
df -i /var/lib/rabbitmq/mnesia

# Kiểm tra mount và dung lượng filesystem ở OS
findmnt -T /var/lib/rabbitmq/mnesia

# Không chạy lệnh xóa dữ liệu RabbitMQ để "giải phóng đĩa".
```

`df -h` đo byte trống, `df -i` đo inode trống: một filesystem có thể còn nhiều byte nhưng hết inode. RabbitMQ disk free alarm theo free bytes; inode exhaustion có thể gây lỗi I/O riêng, không nên giả định disk alarm sẽ phát hiện mọi vấn đề lưu trữ.

Trong Kubernetes, kiểm tra **PVC gắn vào RabbitMQ data directory**, filesystem quota, ephemeral disk của pod và volume chứa log nếu khác data dir. Metrics của CSI/node exporter có thể cho biết free bytes/latency ở cấp volume; metric của RabbitMQ là góc nhìn từ chính broker.

### 4.3. Các chỉ số đĩa nên ghép thành một dashboard

| Chỉ số | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `disk_free` | Management API `/api/nodes` | Dung lượng còn trống của filesystem dữ liệu node |
| `disk_free_limit` | Management API | Ngưỡng kích hoạt disk alarm |
| `disk_free_alarm` | Management API | Node đang bị disk alarm hay không |
| `rabbitmq_disk_space_available_bytes` | Prometheus | Dung lượng trống hiện tại |
| `rabbitmq_disk_space_available_limit_bytes` | Prometheus | Mức trống tối thiểu broker yêu cầu |
| `rabbitmq_alarms_free_disk_space_watermark` | Prometheus | Trạng thái disk alarm |
| Disk write/read rate, fsync latency | OS + RabbitMQ | Tốc độ tiêu thụ dung lượng và mức nghẽn I/O |
| `messages_ready`, unacked, queue bytes | Queue metrics | Giải thích vì sao dung lượng dữ liệu tăng |
| Retention và Raft WAL/segment | Quorum queue / Streams | Phần lưu trữ phụ trợ có thể tăng độc lập với count của message ready |

Hai giá trị dễ diễn giải:

```text
disk_headroom_bytes =
    rabbitmq_disk_space_available_bytes
    - rabbitmq_disk_space_available_limit_bytes

disk_headroom_time ≈ disk_headroom_bytes / net_disk_fill_rate_bytes_per_second
    (chỉ ước lượng nếu tốc độ ghi ròng > 0 và tương đối ổn định)
```

Một alert giỏi có thể cảnh báo “khoảng trống trước disk alarm còn dưới mức dự phòng dự kiến” thay vì chỉ chờ `disk_free_alarm = true`. Để ước lượng thời gian tới hạn, phải đo cả **tốc độ tăng dung lượng thực tế**, không chỉ lượng message ở queue.

### 4.4. Quorum queue/stream và đĩa

Đối với quorum queues và streams, message data, Raft/WAL/index/segments cùng replica placement đều ảnh hưởng sử dụng đĩa. Mỗi replica nằm trên **một node riêng có disk riêng**. Vì vậy:

- Cùng một queue có thể tạo tải đĩa ở nhiều node.
- Queue message count giảm **không bảo đảm** filesystem free bytes tăng ngay lập tức; giải phóng, segment retention và compaction có độ trễ.
- Disk full trên một replica có thể ảnh hưởng sức khỏe quorum/leader, chứ không đơn giản là “node ấy tạm không nhận message”.
- Không xóa thủ công các file WAL, segment, Mnesia/quorum data directory trong lúc broker chạy.

## 5. Theo dõi file descriptor: số lượng socket và file mà node có thể mở

### 5.1. File descriptor là gì?

Trên Linux/Unix, FD là handle mà một process dùng để tham chiếu **TCP socket, file, pipe và một số tài nguyên I/O khác**. Với RabbitMQ, mỗi client connection thường cần ít nhất một socket/FD, ngoài ra node còn mở data files, logs, inter-node connections và nhiều handle nội bộ khác.

Khi `fd_used` tiến gần `fd_total`, node có thể:

- Không accept được client connection mới.
- Không mở được file dữ liệu/log hoặc một socket nội bộ.
- Ghi lỗi kiểu `too many open files`, `EMFILE`, connection refused/closed hoặc các dấu hiệu gián đoạn I/O.

**Không có resource alarm chuyên dụng tương đương memory/disk alarm cho FD.** Vì vậy phải đặt **cảnh báo chủ động** cho `fd_used / fd_total`, kết hợp log và connection churn.

### 5.2. Giới hạn nào thực sự áp dụng?

| Giới hạn | Vai trò | Kiểm tra |
| --- | --- | --- |
| **Per-process soft/hard `nofile`** | Giới hạn số FD process RabbitMQ có thể mở | `/proc/<beam-pid>/limits`; `rabbitmq-diagnostics status` |
| **OS system-wide limits** | Giới hạn FD và quản lý file handles toàn hệ thống | `sysctl fs.file-max` / kernel metrics |
| **`ERL_MAX_PORTS`** | Giới hạn port/handle nội bộ của Erlang runtime; cần cân đối với `nofile` | `rabbitmqctl eval 'erlang:system_info(port_limit).'` |
| **`fd_total` và `fd_used`** | Giới hạn được RabbitMQ báo cáo và mức sử dụng hiện tại | Management API và Prometheus metrics |

Tài liệu RabbitMQ khuyến nghị cho production **ít nhất hàng chục nghìn FD**, thường bắt đầu khoảng **65.536** cho dịch vụ RabbitMQ, rồi tăng theo tải thực tế. Đây **không phải mặc định bắt buộc**, cũng không có nghĩa node tự nhận được 65.536 FD chỉ vì đã sửa `rabbitmq.conf`.

Một ước lượng thô có thể dùng để lập kế hoạch:

```text
minimum_fd_capacity
    ≈ 1.5 × peak_concurrent_client_connections_per_node
      + additional_files_for_queues_logs_and_replicas
      + operational_headroom
```

Thực tế FD cũng phụ thuộc connection churn, số queue, stream segments và kiểu storage. Với workload có rất nhiều socket, kiểm tra đồng thời RAM TCP buffers, Erlang processes và network.

### 5.3. Kiểm tra và cấu hình trên Linux/systemd

**Kiểm tra hiện tại** (không thay đổi cấu hình):

```bash
rabbitmq-diagnostics -n rabbit@rmq-a status

# Đọc limits của tiến trình beam.smp thực đang chạy.
# PID phải lấy từ rabbitmq-diagnostics status hoặc công cụ quản lý process.
cat /proc/<beam-pid>/limits

# Kiểm tra runtime port limit có hiệu lực
rabbitmqctl -n rabbit@rmq-a eval 'erlang:system_info(port_limit).'

# Lệnh ulimit -n của shell chỉ phản ánh SHELL HIỆN TẠI,
# không nhất thiết là limit của RabbitMQ service dưới systemd:
ulimit -n
```

Nếu cần tăng `nofile` cho một systemd service, ví dụ có thể đặt drop-in:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

Sau đó phải áp dụng theo quy trình triển khai phù hợp, chẳng hạn `systemctl daemon-reload` rồi **restart service có kiểm soát**, và kiểm tra **limit thực tế của PID mới**. Không ghi một file drop-in qua bài học này; đây chỉ là mẫu cấu hình. Nếu tăng FD vượt 65.536, kiểm tra và điều chỉnh `ERL_MAX_PORTS` cùng giới hạn OS tương ứng. Tránh tăng một giới hạn quá cao mà không đánh giá RAM cấp phát và footprint của Erlang runtime.

Trong Docker/Kubernetes, giá trị có thể đến từ `ulimits` của container runtime, runtime configuration hoặc cách Operator tạo pod; sửa host `ulimit` trong terminal không thay đổi giới hạn process đang chạy trong pod.

### 5.4. Tỷ lệ sử dụng FD và dấu hiệu rò rỉ

```text
fd_usage_ratio = fd_used / fd_total

Ví dụ:
    fd_used  = 40.000
    fd_total = 65.536
    ratio ≈ 61%

Nếu fd_used tăng liên tục nhưng concurrent connections ổn định,
cần kiểm tra connection/channel churn, logs và file handles khác.
```

Ví dụ threshold tham khảo:

- **Warning:** `fd_usage_ratio > 0.75` liên tục trong 10 phút.
- **Critical:** `fd_usage_ratio > 0.90` trong 2 phút, hoặc tỷ lệ tăng nhanh.
- Ngoài tỷ lệ, theo dõi **số FD còn trống tuyệt đối** để tránh node có limit nhỏ nhưng phần trăm chưa cao đã hết khả năng accept một spike.

Đây là threshold **vận hành tự chọn**; hãy hiệu chỉnh theo peak connections per node, tốc độ reconnect và khả năng xử lý sự cố.

## 6. Quan sát nhanh bằng RabbitMQ CLI và Management UI

### 6.1. Lệnh CLI read-only cho từng node và cluster

```bash
# Tình trạng node: memory, disk, file descriptors, run queue...
rabbitmq-diagnostics -n rabbit@rmq-a status

# Phân rã RAM để chẩn đoán nguyên nhân
rabbitmq-diagnostics -n rabbit@rmq-a memory_breakdown

# Xem resource alarms toàn cluster từ một node có thể truy cập
rabbitmq-diagnostics -n rabbit@rmq-a alarms

# Health check: thất bại khi cluster có resource alarm
rabbitmq-diagnostics -n rabbit@rmq-a check_alarms

# Health check riêng node A
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms

# Kiểm tra connection state (bao gồm blocked/blocking nếu có)
rabbitmqctl -n rabbit@rmq-a list_connections name state channels

# Kiểm tra backlog theo vhost
rabbitmqctl -n rabbit@rmq-a -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers

# Xem cluster members và network partitions
rabbitmq-diagnostics -n rabbit@rmq-a cluster_status
```

Phân biệt:

- `alarms` và `check_alarms` giúp kiểm tra phạm vi cluster; `check_local_alarms` chỉ xét node đích.
- `rabbitmq-diagnostics status` chỉ cung cấp trạng thái **tại thời điểm chạy**, không thay thế time-series monitoring.
- Khi một node unreachable, lệnh CLI từ node đó có thể không trả kết quả. Đừng coi “không đọc được” là “không có alarm”.
- Health check về resource alarms nên dùng cẩn trọng cho readiness/giám sát. **Không cấu hình liveness probe tự động restart node chỉ vì memory/disk alarm**, bởi restart có thể khiến outage nặng hơn và không giải quyết backlog.

### 6.2. Management UI và HTTP API

Plugin `rabbitmq_management` cung cấp UI và REST API. Hai endpoint thường dùng:

```http
GET /api/nodes
GET /api/nodes/{node}
```

Trong JSON node metrics có thể thấy:

```json
{
  "name": "rabbit@rmq-a",
  "mem_used": 3221225472,
  "mem_limit": 4294967296,
  "mem_alarm": false,
  "disk_free": 30000000000,
  "disk_free_limit": 10000000000,
  "disk_free_alarm": false,
  "fd_used": 12000,
  "fd_total": 65536
}
```

Đây là **ví dụ rút gọn**, không phải toàn bộ API response thực tế. Giá trị tính bằng byte khi là RAM/disk, FD là số lượng handle. Những trường giúp xây dựng dashboard:

- `mem_used / mem_limit`: mức dùng so với watermark.
- `disk_free - disk_free_limit`: khoảng trống trước disk alarm.
- `fd_used / fd_total`: tỷ lệ FD đang dùng.
- `mem_alarm` / `disk_free_alarm`: trạng thái đã kích hoạt, cần điều tra ngay.

Nếu sử dụng HTTP API để giám sát, giới hạn quyền bằng tài khoản riêng và TLS; không gửi password trong URL, commit script có credential hoặc mở Management API ra Internet. Management UI hữu ích cho điều tra nhưng lưu metric gần đây, **không nên dùng làm kho lưu trữ lịch sử chính cho production**.

## 7. Thu thập metric lâu dài với Prometheus và Grafana

### 7.1. Bật exporter và scrape từng node

RabbitMQ cung cấp plugin `rabbitmq_prometheus`, có metric endpoint mặc định ở **TCP 15692**, đường dẫn `/metrics`.

```bash
# Trên các node cần giám sát
rabbitmq-plugins enable rabbitmq_prometheus

# Xác nhận listener
rabbitmq-diagnostics listeners

# Từ nơi có quyền truy cập metrics (private network)
curl --fail --silent http://rmq-a.internal:15692/metrics | head -n 20
```

Ví dụ cấu hình Prometheus scrape cả ba node:

```yaml
scrape_configs:
  - job_name: "rabbitmq"
    scrape_interval: 30s
    metrics_path: /metrics
    static_configs:
      - targets:
          - "rmq-a.internal:15692"
          - "rmq-b.internal:15692"
          - "rmq-c.internal:15692"
```

Giữ endpoint metrics trong mạng giám sát, dùng TLS/proxy và authentication nếu yêu cầu. **Không** scrape duy nhất qua load balancer chung vì có thể liên tục nhận metric của một node và bỏ qua node khác. Thu thập mỗi node để phát hiện resource alarm ở bất kỳ thành viên nào.

Tài liệu RabbitMQ gợi ý scrape khoảng **15–30 giây** cho Prometheus exporter; lựa chọn theo quy mô và hạ tầng monitoring. Một dashboard về memory/disk/FD cần time series của ít nhất vài giờ và lịch sử ngày/tuần để thấy xu hướng.

### 7.2. Metric names chính thức, dễ dùng cho cảnh báo

Với endpoint mặc định `/metrics` (Prometheus plugin RabbitMQ 4.x):

| Metric Prometheus | Kiểu ý nghĩa | Dùng cho |
| --- | --- | --- |
| `rabbitmq_process_resident_memory_bytes` | Gauge, byte RAM đang dùng | Memory usage |
| `rabbitmq_resident_memory_limit_bytes` | Gauge, memory watermark (byte) | Giới hạn memory alarm |
| `rabbitmq_disk_space_available_bytes` | Gauge, số byte còn trống | Disk capacity |
| `rabbitmq_disk_space_available_limit_bytes` | Gauge, ngưỡng free disk tối thiểu | Giới hạn disk alarm |
| `rabbitmq_process_open_fds` | Gauge, số FD đang mở | FD capacity |
| `rabbitmq_process_max_fds` | Gauge, số FD cho phép | Giới hạn FD |
| `rabbitmq_process_open_tcp_sockets` | Gauge, TCP sockets đang mở | Phân tích FD và connection pressure |
| `rabbitmq_alarms_memory_used_watermark` | Gauge, alarm state | Memory alarm đã kích hoạt |
| `rabbitmq_alarms_free_disk_space_watermark` | Gauge, alarm state | Disk alarm đã kích hoạt |

Lưu ý một số dashboard và exporter phiên bản khác có metric names khác. Kiểm tra `/metrics` của chính cluster và phiên bản exporter, **không tự suy ra metric name từ JSON field**. Các dòng `rabbitmq_alarms_*` thể hiện tình trạng alarm (thông thường 0/1); nếu series không tồn tại do plugin/configuration khác, đừng coi absent metric là alarm đã cleared.

### 7.3. Truy vấn PromQL phục vụ dashboard

Độ đầy của memory watermark, đơn vị phần trăm:

```promql
100 *
rabbitmq_process_resident_memory_bytes
/
clamp_min(rabbitmq_resident_memory_limit_bytes, 1)
```

Mức trống trước disk alarm, đơn vị GiB:

```promql
(
  rabbitmq_disk_space_available_bytes
  - rabbitmq_disk_space_available_limit_bytes
) / (1024 * 1024 * 1024)
```

Tỷ lệ sử dụng FD, đơn vị phần trăm:

```promql
100 *
rabbitmq_process_open_fds
/
clamp_min(rabbitmq_process_max_fds, 1)
```

Phát hiện memory/disk alarm đang bật:

```promql
rabbitmq_alarms_memory_used_watermark > 0
or
rabbitmq_alarms_free_disk_space_watermark > 0
```

Khi vẽ theo cluster, không lấy trung bình qua các node để kết luận mọi thứ an toàn. Một node ở `99%` FD nhưng hai node khác ở `10%` có thể bị che khuất nếu biểu đồ chỉ hiển thị trung bình. Cần biểu đồ **per node** hoặc `max by (cluster)` khi có cluster label đáng tin từ Prometheus discovery.

### 7.4. Ví dụ Prometheus alert rules

Threshold dưới đây **chỉ là mẫu để tùy biến**. Lựa chọn disk headroom phải phản ánh tốc độ ghi và thời gian đội vận hành cần để xử lý sự cố, không dùng mặc định production nếu chưa phân tích.

```yaml
groups:
  - name: rabbitmq-resource-alerts
    rules:
      - alert: RabbitMQMemoryApproachingWatermark
        expr: |
          rabbitmq_process_resident_memory_bytes
          / clamp_min(rabbitmq_resident_memory_limit_bytes, 1) > 0.80
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ memory is above 80% of its watermark"

      - alert: RabbitMQMemoryAlarm
        expr: rabbitmq_alarms_memory_used_watermark > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "RabbitMQ memory alarm: publishers may be blocked"

      - alert: RabbitMQDiskHeadroomLow
        # Ví dụ cần ít nhất 10 GiB HEADROOM phía trên disk_free_limit.
        # Điều chỉnh theo net write rate và thời gian khắc phục.
        expr: |
          (rabbitmq_disk_space_available_bytes
          - rabbitmq_disk_space_available_limit_bytes)
          < 10 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ disk headroom below planned reserve"

      - alert: RabbitMQDiskAlarm
        expr: rabbitmq_alarms_free_disk_space_watermark > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "RabbitMQ disk alarm: publishers may be blocked"

      - alert: RabbitMQFileDescriptorsHigh
        expr: |
          rabbitmq_process_open_fds
          / clamp_min(rabbitmq_process_max_fds, 1) > 0.80
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ used over 80% of open FD limit"

      - alert: RabbitMQMetricsUnavailable
        expr: up{job="rabbitmq"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus cannot scrape a RabbitMQ node"
```

**Đọc kỹ điều kiện cảnh báo:**

- Ngưỡng `80% memory watermark` là cảnh báo **trước** memory alarm, không phải “RabbitMQ dùng 80% tổng RAM”.
- `disk headroom < 10 GiB` không có nghĩa disk trống dưới 10 GiB; nó có nghĩa **free disk cao hơn disk limit ít hơn 10 GiB**. Nếu disk limit là 10 GB và free disk là 15 GB, headroom chỉ 5 GB.
- `FD used > 80%` là cảnh báo **vận hành**, không phải resource alarm mà RabbitMQ gửi tới publisher.
- `up == 0` chỉ chứng minh endpoint exporter không được scrape thành công; cần kết hợp RabbitMQ CLI, infrastructure checks và network để kết luận broker thật sự down hay monitoring bị lỗi.
- Khi setup HA cho Prometheus/Alertmanager, loại trừ các quy tắc đang được silence có chủ đích trong maintenance window; không dùng silence để che giấu kéo dài tình trạng tài nguyên nguy hiểm.

### 7.5. `/metrics/detailed` và chi phí giám sát

RabbitMQ còn cung cấp endpoint:

```text
/metrics/per-object
/metrics/detailed?family=node_coarse_metrics&family=node_metrics
/metrics/memory-breakdown
```

`/metrics/detailed` cho phép chỉ định metric families và trả metric với prefix **`rabbitmq_detailed_`**, ví dụ:

```text
rabbitmq_detailed_process_open_fds
rabbitmq_detailed_process_max_fds
rabbitmq_detailed_process_resident_memory_bytes
rabbitmq_detailed_resident_memory_limit_bytes
rabbitmq_detailed_disk_space_available_bytes
rabbitmq_detailed_disk_space_available_limit_bytes
```

**Không viết query dùng `rabbitmq_process_open_fds` rồi scrape `/metrics/detailed` và kỳ vọng metric vẫn giữ cùng tên.** Phải chọn đúng endpoint và prefix.

`/metrics/per-object` có thể tạo response rất lớn với hàng chục nghìn queues/connections; không dùng cho dashboard node memory/disk/FD nếu không cần. `/metrics/memory-breakdown` có chi phí cao hơn vì thống kê nhiều Erlang processes; nên scrape ít thường xuyên hoặc dùng lúc điều tra chuyên sâu.

## 8. Liên hệ cảnh báo broker với Java/Spring AMQP

### 8.1. Điều gì xảy ra khi memory/disk alarm kích hoạt?

Khi một node RabbitMQ phát hiện vượt memory watermark hoặc free disk xuống dưới disk limit, RabbitMQ **tạm chặn luồng publish** trên các connection phát message. Trong cluster, tác động có thể áp dụng cả publisher đang kết nối node khác.

AMQP 0-9-1 RabbitMQ có extension `connection.blocked` và `connection.unblocked` mà RabbitMQ Java Client có thể quan sát. Một số điểm cần nhớ:

- Publisher confirm có thể tăng latency, timeout hoặc chưa có kết quả rõ ràng.
- Client có thể bị chặn ở TCP/write hoặc mất connection khi network quá tải; đừng coi “chưa thấy confirm” là “message chắc chắn chưa vào broker”.
- Consumer-only connections có thể tiếp tục nhận message và ack; điều này hỗ trợ giảm backlog.
- Nếu dùng **cùng một connection cho publisher và consumer**, connection bị chặn có thể ảnh hưởng cả khả năng xử lý consumer. Cân nhắc tách connection factory/connection theo vai trò.

Ví dụ Java Client theo dõi trạng thái blocked:

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;

public final class RabbitMqBlockedMonitoring {
    public static void register(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) throws IOException {
                // Ghi metric/cảnh báo và giảm hoặc tạm dừng publish.
                System.err.println("RabbitMQ publisher blocked: " + reason);
            }

            @Override
            public void handleUnblocked() throws IOException {
                // Bỏ cờ blocked, gửi theo rate limit có kiểm soát.
                System.out.println("RabbitMQ publisher unblocked");
            }
        });
    }
}
```

Đây chỉ là **đoạn minh họa listener**, không phải chương trình biên dịch độc lập. Trong production phải kết nối callback với mechanism điều tiết publisher, confirm tracking, retry có backoff và metrics của ứng dụng. Java/Spring AMQP vẫn cần publisher confirms và consumer acknowledgements đúng semantics.

### 8.2. Chỉ số ứng dụng để xác nhận ảnh hưởng người dùng

| Triệu chứng ở broker | Chỉ số Java/Spring cần đối chiếu | Hành động dự kiến |
| --- | --- | --- |
| Memory alarm | Blocked connections, confirm latency, publish queue/pending, retry count | Giảm tốc producer, tăng khả năng consume theo điều kiện cho phép, tìm nguồn memory |
| Disk alarm | Confirm latency/timeout, publish rate, backlog age | Ưu tiên mở rộng/free disk an toàn; tránh retry dồn tải |
| FD gần giới hạn | Connection open failures, reconnect rate, TCP errors, channels | Giảm churn, tái sử dụng connection, phân tích `nofile`/Erlang limits |
| Queue backlog tăng | Consumer processing latency, ack throughput, DLQ volume | Tối ưu consumer, prefetch, data store phụ thuộc |
| Metrics endpoint unavailable | Client heartbeat/reconnect, OS/K8s pod status | Phân biệt broker down với scrape/network lỗi |

Với **publisher confirms**, message đã có confirm và message còn pending phải được theo dõi riêng. Nếu connection mất trước confirm, kết quả có thể bất định; gửi lại có thể tạo duplicate. Với consumer manual ack, message đã commit business transaction nhưng ack thất lạc có thể được giao lại. **Idempotency** theo event/message ID bảo vệ nghiệp vụ.

## 9. Runbook 1 — Memory alarm hoặc RAM tăng không kiểm soát

**Dấu hiệu:** `mem_alarm = true`, `rabbitmq_alarms_memory_used_watermark > 0`, RAM tiến sát watermark, publisher bị blocked, confirm latency tăng.

**Quy trình an toàn:**

1. Xác định **node đầu tiên** kích hoạt alarm và trạng thái toàn cluster bằng `rabbitmq-diagnostics alarms`; so sánh `mem_used`/`mem_limit` của từng node.
2. Đối chiếu `memory_breakdown`, RSS/cgroup, OOM events, `messages_ready`/`unacknowledged`, connection/channel count, queue types và tác động của plugin.
3. Nếu backlog do publisher đẩy nhanh, áp dụng **back-pressure/rate limiting tại producer**, giảm burst và tránh retry loop. Nếu consumer xử lý chậm do DB/HTTP downstream, sửa nguồn nghẽn thay vì tăng prefetch vô tội vạ.
4. Nếu RAM tăng do connection churn/leak, kiểm tra connection factory Java/Spring, tần suất tạo connection/channel, heartbeat và lifecycle đóng.
5. Nếu workload lớn hơn capacity thiết kế, bổ sung CPU/RAM hoặc scale workload/consumer/broker phù hợp; với container kiểm tra memory limit và absolute watermark.
6. Chỉ cân nhắc đổi memory watermark sau khi đã xác nhận mức RAM node thực và có đủ khoảng trống cho OS/cache; **không tăng watermark đơn giản để xóa alarm**.
7. Theo dõi alarm đã clear, confirm latency trở lại bình thường và không có message pending không được đối soát.

**Không** làm: giết process RabbitMQ vì alarm, restart liên tục, xóa queue để giảm RAM, hoặc đặt watermark sát cgroup limit mà không đánh giá OOM.

## 10. Runbook 2 — Disk alarm hoặc disk headroom giảm nhanh

**Dấu hiệu:** `disk_free_alarm = true`, free bytes gần/nhỏ hơn `disk_free_limit`, publisher bị chặn toàn cluster, một/một số node quorum queue ghi nhiều.

**Quy trình an toàn:**

1. Xác định đúng **mount chứa RabbitMQ data directory** và free bytes bằng `status`, `df`, PVC/CSI metrics; đừng nhìn nhầm root filesystem.
2. Tính `disk_headroom_bytes`, quan sát tốc độ ghi ròng (write rate trừ giải phóng) và dự báo thời gian còn lại tới giới hạn.
3. Phân tích queue/stream backlog, TTL/retention, dead-letter, số replica và WAL/segments, kiểm tra consumer lag, disk latency và lỗi I/O.
4. Ưu tiên **mở rộng volume** theo quy trình storage đã kiểm tra, hoặc giảm dữ liệu bằng cơ chế tiêu thụ/retention/delete có xác nhận của chủ dữ liệu.
5. Giảm tốc publisher tạm thời để ngăn backlog tăng nhanh; với stream/quorum, tính tới replica disk trên mọi node.
6. Không xóa các file trong `/var/lib/rabbitmq/mnesia`, quorum Raft logs hoặc stream segments bằng tay. Việc đó có thể phá cấu trúc dữ liệu và cluster.
7. Sau khi free disk phục hồi trên limit, xác minh alarm được gỡ; kiểm tra confirm, application backlog và trạng thái queue/replica vì giải phóng disk có thể không xảy ra ngay.

**Không** làm: hạ disk limit xuống vài MB để cho phép publish trong lúc filesystem gần đầy; đây là hành vi đẩy hệ thống tới nguy cơ outage và mất dữ liệu.

## 11. Runbook 3 — File descriptors gần hết

**Dấu hiệu:** `fd_used/fd_total` cao, nhiều connection handshake failures, error kiểu `EMFILE` / `too many open files` trong log, client Java/Spring liên tục reconnect hoặc ứng dụng không mở được channel.

**Quy trình an toàn:**

1. Kiểm tra `rabbitmq-diagnostics status` và `fd_used`/`fd_total` từ mỗi node; xem `rabbitmq_process_open_tcp_sockets` để phân biệt FDs của TCP và FDs cho file khác.
2. So sánh `/proc/<beam-pid>/limits` với giới hạn systemd/container; kiểm tra `ERL_MAX_PORTS` nếu `nofile` đã tăng. Không suy ra từ `ulimit -n` của shell quản trị.
3. Tìm nguồn connection churn: ứng dụng có mở một TCP connection cho mỗi message không? Có bug tạo connection/channel không đóng? Proxy/LB có health checks mở socket liên tục không?
4. Đếm số queue/stream, file handles của storage, logs và các thay đổi workload; đối chiếu thời điểm tăng FD với deploy mới.
5. Giảm kết nối không cần thiết, tái sử dụng connection pool/caching của client, giới hạn số connections hợp lý; cân nhắc scale node hoặc tăng FD limit qua runbook có kiểm soát.
6. Nếu phải nâng `LimitNOFILE`/`ERL_MAX_PORTS`, kiểm tra giới hạn kernel và áp dụng restart theo kế hoạch bảo trì (rolling, bảo đảm quorum), rồi xác minh FD limit thực của PID mới.
7. Giám sát ratio và absolute headroom sau sửa; kiểm tra không còn tình trạng kết nối lỗi hàng loạt.

**Không** làm: restart cả cluster cùng lúc để “giải phóng FD”; không tăng vô hạn giới hạn process mà chưa xử lý bug tạo connection.

## 12. Thiết kế cảnh báo theo môi trường và mức độ nghiêm trọng

Đây là **bảng ví dụ** để xây dựng runbook. Điều chỉnh bằng dữ liệu thực của RabbitMQ cluster và năng lực xử lý sự cố; không xem là chính sách chuẩn cho mọi môi trường.

| Môi trường | Memory sớm | Disk sớm | FD sớm | Khi broker có alarm |
| --- | --- | --- | --- | --- |
| **Development** | > 80% watermark trong 10 phút | Disk free tiến sát limit; xét tổng disk nhỏ | > 80% limit trong 10 phút | Ghi nhận để thử nghiệm và học cách chẩn đoán |
| **Staging** | > 75–80% watermark trong 5–10 phút | Dự phòng đủ cho bài thử tải/failover | > 75–80% FD limit | Alert người phụ trách, thực hành runbook |
| **Production VM** | Warning > 80%, critical gần watermark hoặc alarm thật | Headroom theo tốc độ ghi/khả năng mở rộng, không dùng đơn độc % disk | Warning > 75–80%, critical > 90% | **Critical**, đánh giá publisher blocked, ảnh hưởng ứng dụng và SLA |
| **Production Kubernetes** | Kết hợp absolute watermark, cgroup memory limit và OOM metrics | Theo dõi PVC free bytes, storage latency, disk alarm | Theo dõi process nofile, container runtime và TCP socket usage | Critical với owner ứng dụng và hạ tầng, kiểm tra pod health và quorum |

**Cảnh báo sớm không nên chỉ dựa vào %:** free disk 20 GiB có thể ít hơn lượng ghi trong một giờ; FD còn 1.000 có thể không đủ khi 5.000 clients đồng thời reconnect. Dùng thêm **tốc độ tiêu thụ tài nguyên, thời gian đến ngưỡng và peak load đã quan sát**.

### 12.1. Khi nào gửi cảnh báo cho ai?

- **Warning chủ động:** dashboard theo node, người trực vận hành xem xét xu hướng và mở ticket capacity.
- **Critical resource alarm:** pager/incident của nhóm RabbitMQ + owner publisher/consumer; xác minh impact và kích hoạt runbook.
- **FD exhaustion hoặc disk near-zero:** xử lý khẩn cấp dù chưa có memory/disk alarm, vì node có thể sắp mất khả năng nhận kết nối hoặc ghi dữ liệu.
- **Exporter unreachable:** kích hoạt kiểm tra hạ tầng; không tự coi là broker down và restart pod.
- **Sau incident:** lưu thời gian bắt đầu alarm, node, workload, tốc độ backlog, quyết định remediation, kết quả publisher confirms/consumer acks và hành động phòng ngừa.

## 13. Thực hành kiểm thử giám sát trong staging

Chỉ thử nghiệm trên **node/cluster staging biệt lập** với ứng dụng giả lập, không dùng dữ liệu khách hàng. Mục tiêu là kiểm chứng dashboard, alarm và phản ứng client, không làm đầy RAM/đĩa/FD của môi trường thật.

### 13.1. Kiểm thử memory alarm có thể khôi phục

RabbitMQ cho phép tạm đặt watermark bằng CLI. Trong **lab một node độc lập**:

```bash
# LAB ONLY: đặt watermark bằng 0 để ép kích hoạt memory alarm
rabbitmqctl set_vm_memory_high_watermark 0

# Xem broker báo alarm và exporter metric
rabbitmq-diagnostics alarms
rabbitmq-diagnostics check_local_alarms

# Dự kiến publisher bị blocked, consumer-only có thể tiếp tục xử lý.
# Kết thúc lab: trả lại ngưỡng đã lưu trước thí nghiệm.
rabbitmqctl set_vm_memory_high_watermark 0.6

# Xác minh cảnh báo đã clear nếu không còn nguyên nhân khác
rabbitmq-diagnostics alarms
```

Để không phá cấu hình ban đầu, **phải ghi lại watermark hiện tại trước khi thử**. `0.6` chỉ là mặc định của RabbitMQ 4.x; nếu lab ban đầu sử dụng absolute 2 GiB, khôi phục đúng absolute setting đã dùng. Lệnh CLI có hiệu lực tạm thời đến khi node dừng/restart; cấu hình bền vững nằm trong `rabbitmq.conf` hoặc automation tương ứng.

**Không chạy thí nghiệm watermark 0 trên node đang thuộc cluster production**, bởi alarm một node có thể chặn publisher toàn cluster. Không thử disk alarm bằng cách ghi kín PVC dữ liệu thật.

### 13.2. Kiểm thử FD alert không cần làm cạn FD

Thay vì cố mở hàng chục nghìn socket để chạm hard limit, trong staging có thể:

1. Tạo workload với số connection vừa phải và quan sát `rabbitmq_process_open_fds` tăng.
2. Kiểm tra dashboard hiển thị ratio chính xác với `rabbitmq_process_max_fds`.
3. Trong Prometheus rule test hoặc môi trường thử nghiệm, thay threshold tạm thời thấp hơn baseline để xác minh alert → Alertmanager → notification → runbook.
4. Khôi phục threshold thực; không giảm `LimitNOFILE` xuống quá thấp trên node có dữ liệu thật.

### 13.3. Checklist đầu ra của bài thử

- [ ] `/metrics` của mỗi RabbitMQ node được scrape; `up` theo đúng node.
- [ ] Dashboard thể hiện memory used/watermark, disk free/limit và fd used/total, đơn vị nhất quán.
- [ ] Memory/disk alarms xuất hiện trong CLI và Prometheus đúng lúc, được gỡ sau khi điều kiện phục hồi.
- [ ] Application nhận ra blocked publisher và đo confirm latency, không tạo vòng retry vô hạn.
- [ ] Consumer manual ack và idempotency bảo vệ nghiệp vụ khi message redelivery.
- [ ] Alert rule gửi đúng người, có runbook và không tự restart RabbitMQ vì resource alarm.
- [ ] FD alert có trigger test, không cần cố làm cạn hệ thống.
- [ ] Toàn bộ cấu hình thử nghiệm được rollback và trạng thái cluster sạch sau test.

## 14. Sai lầm phổ biến và câu hỏi tự kiểm tra

### 14.1. Sai lầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Memory watermark là giới hạn RAM cứng.” | Watermark là điểm **bắt đầu điều tiết publisher**, process vẫn có thể vượt và bị OOM. |
| “Disk free limit là quota tổng dung lượng queue.” | Là **mức byte còn trống tối thiểu** trên filesystem chứa node data. |
| “Một node có memory alarm chỉ ảnh hưởng các publisher tới node đó.” | Resource alarm có thể **chặn publishing toàn cluster**. |
| “FD dùng cao sẽ sinh RabbitMQ `fd_alarm` giống disk_alarm.” | **Không có loại alarm cùng cơ chế**; phải theo dõi FD chủ động. |
| “Có 3 node, cứ lấy trung bình RAM/FD là ổn.” | Một node nghẽn vẫn có thể làm broker/cluster gián đoạn; cần per-node và max. |
| “FD = số client connections.” | FD gồm sockets **và nhiều file/handle khác**. |
| “`ulimit -n` trong terminal cho biết limit của rabbitmq-server.” | Service/container có limit khác; kiểm tra PID `beam.smp` và `status`. |
| “Management UI đủ để lưu lịch sử một tháng.” | Nên dùng Prometheus/time-series ngoài broker cho lưu trữ dài hạn. |
| “Cứ tăng watermark hoặc giảm disk limit là hết sự cố.” | Có thể che vấn đề và tăng nguy cơ OOM/full disk; sửa root cause và capacity. |
| “`up == 0` nghĩa là RabbitMQ chắc chắn chết.” | Có thể do exporter, firewall, DNS hoặc scrape lỗi; cần xác minh nhiều nguồn. |
| “Queue ready giảm nghĩa là disk sẽ trống tức thì.” | WAL/segment/retention, compaction và replica có thể khiến dung lượng giảm chậm. |

### 14.2. Câu hỏi tự kiểm tra

**Câu 1.** Node có `mem_used = 3.2 GiB`, `mem_limit = 4 GiB`. Dùng bao nhiêu phần trăm memory watermark?

> **80%**, không phải 80% tổng RAM. Đây có thể là điểm cảnh báo sớm, chưa đồng nghĩa memory alarm.

**Câu 2.** Disk còn 15 GB và `disk_free_limit = 10GB`. Disk alarm đã kích hoạt chưa? Có thể đặt warning như thế nào?

> Theo điều kiện free disk thấp hơn limit thì **chưa**. Khoảng trống trước alarm chỉ còn khoảng 5 GB; có thể cảnh báo sớm theo headroom, xu hướng ghi và thời gian ứng phó.

**Câu 3.** `fd_used = 60.000` và `fd_total = 65.536`, nhưng không có memory/disk alarm. Có an toàn không?

> **Không nên kết luận an toàn**. FD gần cạn (trên 90%); client connection mới hoặc mở file có thể thất bại dù hai resource alarms kia đều false.

**Câu 4.** Vì sao phải scrape exporter **từng RabbitMQ node** thay vì một tên LB chung?

> LB có thể chỉ đưa request tới một node. Resource usage và FD limits là **per node**; cần thấy cả node đang bị disk/memory alarm hoặc scrape unavailable.

**Câu 5.** `rabbitmq-diagnostics check_local_alarms` thành công trên B nhưng publisher tới B vẫn bị blocked. Kiểm tra gì?

> Chạy `rabbitmq-diagnostics alarms` hoặc `check_alarms` trên cluster để xem **node khác đang có memory/disk alarm**. Đồng thời phân biệt transient flow control với resource alarm.

**Câu 6.** Một Java publisher chưa nhận confirm khi disk alarm xuất hiện. Có thể coi message chưa tồn tại để retry không?

> **Không thể khẳng định**. Có thể message đã được broker nhận/commit nhưng confirm thất lạc; retry phải dùng message ID ổn định và consumer idempotent.

**Câu 7.** Tăng `LimitNOFILE` của systemd lên 200.000 nhưng RabbitMQ vẫn báo giới hạn khoảng 65.536, cần kiểm tra gì?

> Xác nhận process đã restart với nofile limit mới, kiểm tra `ERL_MAX_PORTS`/Erlang port limit, kernel/container runtime limits; đừng chỉ kiểm tra file drop-in đã lưu.

**Câu 8.** Disk còn nhiều byte nhưng tiến trình lỗi mở file. Ngoài FD, kiểm tra tài nguyên nào?

> Kiểm tra inode (`df -i`), I/O errors, filesystem read-only/quota, storage latency và limit khác; disk free alarm chỉ bảo vệ theo free bytes.

## Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): kết hợp metrics RabbitMQ, OS và ứng dụng; HTTP API, CLI health checks và tần suất thu thập.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, endpoint `/metrics`, `/metrics/detailed`, metric families và chi phí giám sát.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): điều kiện kích hoạt, tác động chặn publisher và phạm vi cluster.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermark, cgroups, runtime update và giới hạn watermark.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free threshold, filesystem dữ liệu và rủi ro disk đầy.
- [RabbitMQ — Networking / Open File Handle Limit](https://www.rabbitmq.com/docs/networking): nofile, `ERL_MAX_PORTS`, socket/FD limits và ảnh hưởng khi cạn.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): monitoring, memory/disk capacity, production FD limits và kiểm soát tài nguyên.
- [RabbitMQ — Runtime Memory Usage](https://www.rabbitmq.com/docs/memory-use): hiểu memory breakdown, Erlang allocator và các thành phần RAM.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phân biệt publisher và consumer acknowledgements.
- [RabbitMQ Prometheus — Metrics Reference](https://github.com/rabbitmq/rabbitmq-server/blob/main/deps/rabbitmq_prometheus/metrics.md): tên metric Prometheus exporter theo nhóm.

**Ghi nhớ:** theo dõi RabbitMQ tài nguyên không chỉ là nhìn cảnh báo đã bật. Cần thấy **memory used so với watermark, disk free so với minimum limit, file descriptors used so với process limit**, cùng **tốc độ biến động** và tác động tới publisher/consumer. Memory/disk alarms là biện pháp bảo vệ cuối cùng, còn FD phải được cảnh báo chủ động; dashboard, alert rules và runbook phải kết nối với ứng dụng Java/Spring AMQP để bảo vệ dữ liệu khi broker bị quá tải.
