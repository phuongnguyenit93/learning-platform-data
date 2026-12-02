# Đọc metrics ở cấp node, connection, channel và queue

RabbitMQ có thể hiển thị trạng thái **Running**, CPU của server không cao và cổng AMQP vẫn mở, nhưng người dùng vẫn phàn nàn sự kiện đơn hàng đến muộn. Nguyên nhân có thể nằm ở **disk alarm của một node**, **connection publisher đang blocked**, **channel có hàng nghìn publish chưa được confirm** hoặc **queue đã giao nhiều message nhưng consumer chưa ACK**. Bốn hiện tượng này có cách kiểm tra và cách xử lý khác nhau; nhìn mỗi dòng "Messages: 10.000" trên giao diện không đủ để quyết định tăng số consumer hay nâng cấp broker.

Bài thuộc chương **Quan sát hệ thống** của module RabbitMQ. Ta sẽ đọc các chỉ số theo thứ tự **node → connection → channel → queue**, kết hợp **Management UI, HTTP API, `rabbitmqctl`/`rabbitmq-diagnostics`, plugin `rabbitmq_prometheus`, PromQL và telemetry phía Java/Spring AMQP**. Từng lớp sẽ được giải thích theo quan hệ thực tế giữa publisher, exchange, binding, queue và consumer, gồm publisher confirms, consumer acknowledgements, retry, dead-letter queue, quorum queue và cluster failover.

Nguyên tắc quan trọng: **metric là phép đo hành vi, không phải kết luận nguyên nhân**. Ví dụ `messages_unacknowledged=500` cho thấy 500 delivery đã được broker giao nhưng chưa ACK, **không tự chứng minh consumer chết**: consumer có thể đang xử lý batch lâu, bị kẹt database hoặc có prefetch quá cao. Ta phải kết hợp trạng thái ở các lớp để có bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **node**, **connection**, **channel**, **queue** và mỗi cấp metric đo cái gì.
2. Dùng UI/CLI/API tìm memory alarm, disk alarm, file descriptor, socket, scheduler và liên hệ tới backpressure publisher.
3. Đọc số lượng connection, channel, trạng thái `running/flow/blocked/blocking`, churn rate và dấu hiệu connection leak.
4. Hiểu `messages_unconfirmed` của **publisher channel** khác `messages_unacknowledged` của **consumer channel/queue**.
5. Diễn giải `messages_ready`, `messages_unacknowledged`, `messages`, consumers, redeliveries, consumer capacity và message rates.
6. Cấu hình Prometheus plugin, phân biệt `/metrics`, `/metrics/per-object` và `/metrics/detailed` cùng rủi ro cardinality.
7. Viết PromQL cho backlog, ACK/redelivery rates, connection/channel churn và node resource pressure mà không cộng đôi số liệu cluster-wide.
8. Xây một dashboard/alert theo bằng chứng, thực hành tái hiện queue bị nghẽn và khắc phục trong lab.
9. Kết hợp broker metrics với **Spring Boot/Micrometer** và dữ liệu nghiệp vụ để biết message thật sự được xử lý chưa.

## 2. Hệ phân cấp quan sát: điều gì nằm ở đâu?

```mermaid
flowchart TB
    subgraph C["RabbitMQ cluster"]
        subgraph N1["Node mq-a"]
            CO1["TCP/AMQP connection A"]
            CH1["Channel publisher #1"]
            CH2["Channel consumer #2"]
            CO1 --> CH1
            CO1 --> CH2
        end
        subgraph N2["Node mq-b"]
            CO2["AMQP connection B"]
            CH3["Channel consumer #3"]
            CO2 --> CH3
        end
        EX["Exchange orders.events"]
        Q["Queue orders.created.q"]
    end
    APP["Java/Spring Boot publisher"] --> CO1
    CH1 -->|"basic.publish, confirm"| EX
    EX -->|"routing qua binding"| Q
    Q -->|"basic.deliver"| CH2
    Q -->|"basic.deliver"| CH3
    CH2 -->|"basic.ack/nack"| Q
    CH3 -->|"basic.ack/nack"| Q
```

**Node** là một RabbitMQ server process (Erlang VM). Một **connection** là kết nối AMQP/TCP từ client tới node, chứa nhiều **channel** ảo. Publisher và consumer thực hiện phần lớn thao tác AMQP trên channel. **Queue** lưu trạng thái message/delivery, có thể có leader và replicas trên các node khác nhau. **Cluster** có thể cung cấp namespace chung cho các node, nhưng việc queue được replicate phụ thuộc loại queue.

| Cấp | Chỉ số đặc trưng | Nó trả lời gì? | Nó không trả lời gì? |
|---|---|---|---|
| **Node** | Memory used/limit, disk free/limit, alarm, FD/socket, scheduler, inter-node links | Node có nguy cơ cạn tài nguyên/không xử lý được lưu lượng? | Consumer của một order đã commit DB? |
| **Connection** | Count, state, channels per connection, bytes/packets, open/close churn, blocked | Client/service nào kết nối và có bị backpressure? | Message cụ thể được route tới queue đúng chưa? |
| **Channel** | Consumer count, prefetch, unacked, unconfirmed, publish/ack/redelivery counters | Channel publish đang đợi confirm hay consumer đang giữ delivery? | Toàn bộ queue backlog nằm ở đâu? |
| **Queue** | Ready, unacked, consumers, delivery/ACK rate, capacity, bytes, quorum status | Message đang xếp hàng, đang xử lý hay chưa có consumer? | Business side effect chắc chắn đã commit? |
| **Ứng dụng** | Confirm latency, outbox/inbox, handler duration, retries, business errors | Sự kiện được xử lý end-to-end chưa? | Node có đủ free disk để tiếp tục chạy? |

**Luồng điều tra:** bắt đầu bằng dashboard tổng quan để phát hiện **điểm bất thường**, sau đó đi vào node → connection/channel → queue → application logs/DB theo timestamp và vhost. Không nhất thiết luôn điều tra đủ bốn cấp; chọn những lớp có liên quan tới triệu chứng.

## 3. Gauge, counter và rate: đọc đúng đơn vị trước

| Loại | Ví dụ | Cách đọc | Sai lầm thường gặp |
|---|---|---|---|
| **Gauge** | Số connections đang mở, messages ready, free disk bytes | Snapshot tại thời điểm scrape | Dùng `rate()` trên queue depth rồi gọi là publish rate |
| **Counter** | Tổng channels opened, messages acked, redelivered | Tăng theo hoạt động, có thể reset khi node restart | So sánh số counter tuyệt đối giữa hai node khác uptime |
| **Rate** | `rate(counter[5m])` messages/s | Mức thay đổi trung bình mỗi giây qua cửa sổ | So một phút peak với một giờ average rồi kết luận lỗi |
| **Histogram/Timer** | Confirm duration p95/p99 ở app, handler processing latency | Phân phối độ trễ | Dùng average che tail latency |
| **State** | `running`/`blocked`/`flow`, `mem_alarm=true` | Trạng thái hiện hành | Coi đó là message-count |

Một snapshot ví dụ:

```text
Queue orders.created.q
  messages_ready          = 800
  messages_unacknowledged = 200
  messages                = 1000
  consumers               = 4

Trong cùng snapshot:
  total ≈ ready + unacknowledged = 1000
```

Điều này chỉ cho biết **800 message chờ giao** và **200 delivery đã giao nhưng chưa được ACK**. Nó không nói 800 message được publish mới trong một phút, cũng không nói 200 message "đã thất bại".

### Counter reset và cửa sổ quan sát

Prometheus `rate(counter[5m])` xử lý counter reset tốt hơn lấy chênh lệch hai mẫu thủ công. Khoảng thời gian phải dài đủ so với scrape interval; cửa sổ thường dùng ít nhất **4 lần scrape interval**. Nếu scrape mỗi 30 giây, cửa sổ `[5m]` là điểm bắt đầu hợp lý cho xu hướng, nhưng không đại diện chính xác mọi burst ngắn.

Không lấy tổng tất cả lần "message published" và "message delivered" để suy ra backlog tuyệt đối: cùng một publish có thể route tới nhiều queue, có redelivery, reject, TTL, DLX hoặc consumer ACK khác nhau.

## 4. Chọn công cụ thu thập và hiển thị

| Công cụ | Phù hợp | Hạn chế cần biết |
|---|---|---|
| **RabbitMQ Management UI** | Điều tra nhanh theo node, connection, channel, queue và message rates | Dữ liệu recent, không thiết kế cho lưu metrics dài hạn |
| **Management HTTP API** | Script/troubleshooting, lấy JSON object cụ thể | Query danh sách lớn hoặc polling quá dày tăng tải management |
| **`rabbitmqctl`/`rabbitmq-diagnostics`** | Đọc tức thời, điều tra khi UI lỗi, check alarm/cluster | Không thay thế time series dài hạn; CLI cần quyền/cookie |
| **`rabbitmq_prometheus`** | Metrics production theo thời gian, Prometheus + Grafana + Alertmanager | Phải thiết kế scrape targets/labels/families và tránh high-cardinality |
| **OS/host exporters** | CPU, iowait, filesystem, network, OS OOM | Không tự hiển thị ACK/message state |
| **App Micrometer/OTel** | Confirm latency, retries, handler duration, outbox lag, business outcomes | Không thay thế node RAM/disk metrics |

RabbitMQ khuyến nghị Prometheus/Grafana cho monitoring production và dùng Management UI như công cụ **khám phá/troubleshooting**, không làm kho metrics dài hạn.

### Bản đồ HTTP endpoints

```text
RabbitMQ Management plugin (thường port 15672):
  GET /api/overview                 -> tổng quan cluster
  GET /api/nodes                    -> metrics từng node
  GET /api/nodes/{node}             -> node cụ thể
  GET /api/connections              -> connections
  GET /api/channels                 -> channels
  GET /api/queues/{vhost}/{name}    -> queue cụ thể

rabbitmq_prometheus plugin (thường port 15692):
  GET /metrics                      -> số liệu aggregated theo node mặc định
  GET /metrics/per-object           -> mọi object metrics (có thể rất nặng)
  GET /metrics/detailed?family=...  -> chỉ nhóm chi tiết cần lấy
  GET /metrics/memory-breakdown     -> phân rã memory, khá tốn tài nguyên
```

**Quan trọng với vhost `/`:** trong Management API, vhost phải URL-encode thành `%2F`, ví dụ `/api/queues/%2F/orders.created.q`. RabbitMQ Prometheus plugin là **endpoint riêng**, không phải `/api/metrics` của Management.

## 5. Cấp node — memory usage và high watermark

Trong Management UI, vào mục **Nodes** để xem từng node; qua HTTP API:

```bash
# Monitoring account có quyền Management API phù hợp.
# -u username để curl nhắc nhập password khi không kèm dấu ':'.
curl --user monitor_reader \
  "http://127.0.0.1:15672/api/nodes"
```

JSON node thường có:

| JSON field | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| `mem_used` | Memory RabbitMQ node sử dụng (byte) | Tăng gần `mem_limit` |
| `mem_limit` | High watermark của memory | Không phải RAM máy còn trống |
| `mem_alarm` | Node đang báo memory alarm hay không | Publisher connections có thể bị chặn |
| `disk_free` | Dung lượng disk còn khả dụng theo node/filesystem | Giảm liên tục; cần xem disk low watermark |
| `disk_free_limit` | Ngưỡng free disk tối thiểu | Disk alarm khi free thấp |
| `disk_free_alarm` | Disk alarm hiện hành | Producer backpressure |
| `fd_used` / `fd_total` | Số file descriptors dùng/giới hạn | Cạn FD có thể không nhận connection |
| `proc_used` / `proc_total` | Erlang processes dùng/giới hạn | Nhiều channels/queues/connections ảnh hưởng |
| `run_queue` | Công việc đang chờ Erlang schedulers | Tải CPU/scheduler bất thường |
| `gc_num` | Erlang GC runs | Rate tăng với áp lực memory/runtime |

**Không đồng nhất `mem_limit` với RAM vật lý**. High watermark thường được cấu hình theo tỷ lệ hoặc giá trị tuyệt đối, còn memory báo cáo do Erlang VM/allocator/RabbitMQ tính toán. Cần xem OS memory/cgroup và dấu hiệu Linux OOM riêng. Với container/Kubernetes, các giới hạn cgroup và broker high watermark phải tương thích.

### Bảng tình huống

| Node A | Node B | Điều nên kết luận |
|---|---|---|
| `mem_used=2 GiB`, `mem_limit=4 GiB` | Bình thường | Node A chưa chạm watermark; chưa thể nói còn đủ RAM cho mọi burst |
| `mem_alarm=true` | `mem_alarm=false` | Trong cluster, resource alarms có thể khiến **publishing connections toàn cluster** bị blocked |
| `disk_free` gần `disk_free_limit` | Còn nhiều disk | Cần xử lý disk ở node thiếu, không chỉ chuyển client sang node khác |
| FD usage sát giới hạn | CPU bình thường | Có thể hết connection slots dù CPU không cao |

### CLI tại node

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics listeners
rabbitmq-diagnostics cluster_status
```

`memory_breakdown` giúp xác định memory dùng bởi connections, binaries, quorum/stream processes, code hoặc các thành phần khác. Không suy luận mọi memory pressure do queue Ready; queue payload, Erlang processes, connections và binary allocators có hành vi khác nhau.

## 6. Memory/disk alarm và backpressure không đồng nghĩa broker chết

RabbitMQ dùng **memory high watermark** và **free disk low watermark** để bảo vệ node. Khi một node trong cluster vượt ngưỡng, RabbitMQ có thể **chặn các connections có publish** trên toàn cluster để giảm nguy cơ OOM hoặc hết disk. Connections chỉ consume có thể tiếp tục nhận message.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant N as RabbitMQ Node A
    participant C as Consumer
    P->>N: basic.publish liên tục
    Note over N: Memory / disk alarm
    N-->>P: connection.blocked notification (nếu client hỗ trợ)
    Note over P,N: Broker ngừng đọc thêm publish data
    N->>C: Vẫn có thể deliver message để drain backlog
    C-->>N: basic.ack
    Note over N: Resource pressure giảm
    N-->>P: connection.unblocked
    P->>N: Tiếp tục publish sau recovery
```

**Không nhầm `blocked` với `flow`:** `blocked` thường liên quan resource alarm, trong khi `flow` phản ánh **transient flow control** khi producer gửi nhanh hơn tốc độ broker có thể xử lý. Cả hai đều có thể làm publisher chậm nhưng cần điều tra các chỉ số khác nhau.

**Không có confirm trong timeout ≠ publish chắc chắn thất bại.** Publisher có thể đã gửi data được broker chấp nhận nhưng chưa thấy ACK vì backpressure/reconnect. Với workload quan trọng, dùng **publisher confirms + mandatory returns + durable outbox**, và retry với business event ID ổn định; không vội xóa outbox khi thấy network timeout.

## 7. Cấp node — FD, sockets, Erlang processes, network và cluster

| Dấu hiệu | Liên hệ node | Bước điều tra |
|---|---|---|
| `fd_used/fd_total` tăng sát 1 | Nhiều connection/socket/file; có thể cạn tài nguyên OS | `list_connections`, OS `ulimit`, socket states |
| `proc_used/proc_total` cao | Quá nhiều channels, queues, processes | Channel churn, consumer count, leaked connections |
| CPU/system scheduler cao | Erlang VM hoặc OS quá tải | Host exporter + `rabbitmq-diagnostics observer` |
| Disk I/O latency cao | Persistent/quorum write/flush chậm | Confirm latency, disk metrics, queue types |
| Inter-node network chậm | Quorum leader/followers/metadata bị ảnh hưởng | Cluster status, queue quorum status, network RTT |
| Một node không reachable | Cluster membership thay đổi | Kiểm tra queue members/majority, client endpoint health |

Prometheus node metrics hiện hành (ví dụ tên thật ở `/metrics`) gồm:

```text
rabbitmq_process_resident_memory_bytes
rabbitmq_resident_memory_limit_bytes
rabbitmq_disk_space_available_bytes
rabbitmq_disk_space_available_limit_bytes
rabbitmq_process_open_fds
rabbitmq_process_max_fds
rabbitmq_erlang_processes_used
rabbitmq_erlang_processes_limit
rabbitmq_erlang_scheduler_run_queue
```

**Đừng giả định metric CPU hoặc disk busy chỉ từ RabbitMQ**. Dùng thêm node-exporter/cAdvisor và metrics của filesystem thật; việc broker có RAM chưa chạm watermark không phủ định OS cgroup OOM.

### Quorum queue và streams

Node metrics cần kết hợp **per-queue/stream leader, member placement và quorum status**. Một cluster ba node có thể vẫn nhận TCP khi quorum queue ba members mất hai members, nhưng queue đó không tiến các thao tác cần majority. Kiểm tra:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p / orders.created.q
```

Không chỉ nhìn AMQP port/connection count mà tuyên bố queue HA. Với streams, offset lag/retention/segment metrics có semantics riêng, không dùng `messages_ready` của classic/quorum để thay offset lag của Stream Protocol.

## 8. Cấp connection — bao nhiêu client, mỗi client đang làm gì?

Một AMQP 0-9-1 **connection** là một TCP connection tới RabbitMQ node, có thể chứa nhiều **channel**. Trong Java/Spring Boot, thư viện thường **giữ và tái sử dụng** connection; không nên mở connection mới cho mỗi publish.

Các thông tin nên đọc:

| Chỉ số / field | Ý nghĩa | Câu hỏi khi có bất thường |
|---|---|---|
| `name`, `peer_host/peer_port` | Endpoint nguồn và địa chỉ TCP của client | Pod/service nào tạo connection bất thường? |
| `user`, `vhost` | Identity và namespace | Có client sai tài khoản/vhost không? |
| `state` | Connection running, flow, blocking/blocked… | Publisher bị tài nguyên chặn hay chỉ transient flow? |
| `channels` | Số channels gắn trên connection | App có channel leak hoặc mở/đóng liên tục không? |
| `connected_at` / client properties | Thời điểm, client library, tên connection nếu đặt | Đây là connection mới sau reconnect hay cũ? |
| Bytes/packets in/out | Traffic trên socket | Kết nối đứng yên, bùng nổ hay có burst? |
| Connections opened/closed counters | Churn theo thời gian | Có reconnect storm hoặc pool không ổn định? |

### Kiểm tra trên CLI

```bash
# Kết quả từ node được gọi; cần tổng hợp các node của cluster.
rabbitmqctl list_connections \
  name user vhost state channels peer_host peer_port

# Đọc số channels gắn với từng connection.
rabbitmqctl list_connections name channels

# Xem channels với connections tương ứng.
rabbitmqctl list_channels \
  connection number user vhost consumer_count
```

Management UI có mục **Connections** để drill down từ tên user/vhost/peer đến channels. HTTP API `GET /api/connections` cho danh sách cluster-wide; khi có rất nhiều connections, hạn chế lấy toàn bộ danh sách liên tục để làm monitoring, vì response lớn và tốn memory/CPU.

### Connection churn là gì?

```text
11:00:00   120 connections hiện hữu
11:00:30   120 connections hiện hữu

Số gauge giữ nguyên KHÔNG chứng minh hệ thống ổn định:
  900 connections được mở trong 30 giây
  900 connections bị đóng trong 30 giây
  gauge vẫn có thể bằng 120!
```

Để nhận ra churn, theo dõi **rate của counters opened/closed**, không chỉ count hiện tại. Kết hợp app deployment, client automatic recovery, timeout, heartbeat, DNS/LB, TLS certificate và network.

**Nguyên nhân thường gặp:** code tạo `newConnection()` cho từng message, connection pool bị hủy khi lỗi, health check mở/đóng AMQP mỗi vài giây, network/LB idle timeout sai hoặc app bị crash-loop.

## 9. Connection state: running, flow, blocked, blocking

RabbitMQ có thể báo một số trạng thái connection như:

| State | Cách đọc | Bước điều tra |
|---|---|---|
| `running` | Đang hoạt động bình thường theo broker state | Không chứng minh từng queue có consumer |
| `flow` | Broker dùng transient flow control vì xử lý không theo kịp incoming traffic | Queue/process pressure, disk I/O, publish burst |
| `blocked` | Publisher connection đã bị broker chặn do resource alarm | `rabbitmq-diagnostics alarms`, memory/disk metrics |
| `blocking` | Connection có thể chịu blocking khi publish; broker phân biệt với blocked | Xem alarm toàn cluster, có xuất hiện publish không |
| Đóng/không còn hiện | Connection bị client/broker/ngắt mạng đóng | Open/close rate và app exception |

Trong resource alarm, RabbitMQ có thể chặn publishing connections trên **toàn cluster**, kể cả khi chỉ một node chạm watermark. Các consumer-only connections có thể tiếp tục drain queue. Vì thế chuyển publisher từ node A sang node B **không nhất thiết chữa được** alarm đang tác động cluster-wide.

### Phía Java/Spring

RabbitMQ Java Client có **connection.blocked** notifications khi server kích hoạt resource-based flow control. Một application publisher nên quan sát:

- Số lần connection blocked/unblocked và tổng thời gian blocked.
- Publish confirm latency tăng, in-flight publishes tăng hoặc publish timeout.
- Client recovery attempts, reconnects và endpoint đang kết nối.
- Hàng đợi outbox tăng, duplicate retry; không vứt message khi timeout.

**Không cấu hình riêng liveness probe dựa vào khả năng publish thành công khi broker alarm**: nó có thể restart producer hàng loạt, khiến hệ thống quá tải thêm. Liveness cần khác readiness và business delivery health.

## 10. Cấp channel — multiplexing và rủi ro channel churn

Một connection có thể chứa nhiều channel; đa số thao tác publish, consume, ACK, QoS và confirm được thực hiện **trên channel**, không trên toàn TCP connection. Channels giảm chi phí so với việc mở mỗi TCP connection mới, nhưng không miễn phí: mỗi channel dùng tài nguyên Erlang VM, và lượng channel quá lớn làm tăng memory/CPU.

Trong Spring AMQP, `CachingConnectionFactory` có thể cache channels. Lựa chọn cache size và concurrency phải tương thích với số publishers/listener containers; **không tăng vô hạn channel cache** để che ứng dụng mở channel mà không đóng.

```bash
rabbitmqctl list_channels \
  connection number user vhost \
  consumer_count messages_unacknowledged messages_unconfirmed prefetch_count

# Kiểm tra thông tin channel confirm mode.
rabbitmqctl list_channels vhost connection number confirm
```

| Field | Cấp nào? | Diễn giải |
|---|---|---|
| `number` | Channel | ID channel trong một connection, không phải event ID |
| `consumer_count` | Channel | Số consumer subscriptions gắn với channel |
| `prefetch_count` | Channel | QoS prefetch; có thể khác prefetch của từng consumer |
| `messages_unacknowledged` | Consumer channel | Deliveries đã giao mà chưa nhận ACK |
| `messages_unconfirmed` | **Publisher channel** | Published messages chưa được broker confirm |
| `confirm` | Channel | Channel có bật publisher confirm mode không? |

**Cực kỳ quan trọng:** `messages_unacknowledged` và `messages_unconfirmed` **không phải hai cách gọi của cùng một vấn đề**.

```text
Publisher channel #1
  messages_unconfirmed = 500
  messages_unacknowledged = 0
  -> Nhiều lần publish còn chờ publisher confirms.

Consumer channel #2
  messages_unconfirmed = 0
  messages_unacknowledged = 500
  -> Nhiều deliveries còn chờ consumer ACK.
```

Với channel không bật publisher confirm mode, `messages_unconfirmed` có thể bằng **0 ngay cả khi producer gửi message**, vì channel không theo dõi outstanding confirms. Đừng diễn giải 0 là "mọi publish đã được xác nhận".

### Dấu hiệu channel leak / churn

| Dấu hiệu | Điều có thể xảy ra | Cách xác minh |
|---|---|---|
| Channels count tăng đều, connections ổn định | Channels không được đóng/trả về pool | Kiểm tra Java client channel lifecycle/cache |
| Opened và closed rates cùng rất cao | Channel được tạo lại liên tục | App logs, exception 403/404/406, channel pool settings |
| `messages_unconfirmed` tăng liên tục | Publisher không nhận confirm kịp hoặc broker under pressure | Broker alarms, confirm latency, network, channel mode |
| `messages_unacknowledged` lớn, consumer_count ổn định | Handler chậm, prefetch cao hoặc consumer stalled | DB latency, handler tracing, prefetch |
| Kết nối có vài nghìn channels | Resource exhaustion risk | Số listener concurrency, số publishers, channel limits |

Không dùng một channel chung từ nhiều publisher threads nếu Java Client usage không hỗ trợ đồng thời ở tình huống đó. Tránh publish interleaving hoặc frame corruption; dùng channel-per-thread/pool/template theo khuyến nghị thư viện.

## 11. Publisher confirms và returns đo ở đâu?

AMQP publisher confirm xác nhận broker đã chấp nhận publish theo semantics broker/queue; nó **không đồng nghĩa message đã vào queue mong đợi hoặc consumer đã xử lý**. Khi `mandatory=true` và message unroutable, broker có thể phát **basic.return** rồi vẫn **confirm ACK**.

| Tín hiệu | Ví dụ nguồn | Ý nghĩa chính |
|---|---|---|
| Outstanding confirms | `messages_unconfirmed` trên publisher channel | Số publish chưa được confirm |
| Confirmed publishes | Exchange/channel publish-confirm counters | Broker đã confirm một lần publish |
| Unroutable returned | Returned-message counters; Spring `ReturnsCallback` | Message mandatory không route được tới queue |
| Unroutable dropped | Dropped counters khi non-mandatory | Broker có thể loại message không route được |
| Confirm latency | Đo từ producer app bằng Micrometer timer | Tốc độ ứng dụng nhận confirm; tăng khi pressure/failover |
| Timeout/unknown | Outbox/app metrics | Chưa biết broker đã nhận hay chưa, không được coi là NACK tự động |

Với `/metrics/detailed?family=exchange_metrics`, tài liệu RabbitMQ liệt kê:

```text
rabbitmq_detailed_exchange_messages_published_total
rabbitmq_detailed_exchange_messages_confirmed_total
rabbitmq_detailed_exchange_messages_unroutable_returned_total
rabbitmq_detailed_exchange_messages_unroutable_dropped_total
```

Các metric này là **counter theo exchange**. Đừng suy luận `published - confirmed = lost`: counters có thể đo ở những điểm khác nhau, có publishes không bật confirms, returns, NACK, channel closure, sample timing và retry. Đối chiếu đúng publication semantics và bật correlated confirms/returns ở publisher.

### Spring AMQP minh họa

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Một ứng dụng có thể phát event tới exchange đúng nhưng sai routing key; khi đó **publisher ACK vẫn có thể xảy ra đồng thời return NO_ROUTE**. Monitoring phải có chỉ số cho cả hai: confirmed và unroutable returned.

## 12. Cấp queue — Ready, Unacked, Total là ba phép đo khác nhau

Ba số cơ bản nhất:

\[
\text{Messages (total snapshot)} = \text{Messages Ready} + \text{Messages Unacknowledged}
\]

| Queue field | Ý nghĩa | Các khả năng khi tăng |
|---|---|---|
| `messages_ready` | Message đang nằm trong queue và có thể deliver | Producer gửi nhanh hơn consumer, không có consumer, prefetch đã full, queue leader chậm |
| `messages_unacknowledged` | Deliveries đã giao cho consumer nhưng chưa ACK | Handler chậm/kẹt, prefetch cao, consumer chưa commit, network/ACK delay |
| `messages` | Tổng hai trạng thái trên, trong cùng snapshot | Backlog tăng, nhưng phải xem tỷ lệ Ready/Unacked |
| `consumers` | Consumer registrations hiện tại | 0 có thể là outage hoặc thiết kế intentional |
| `messages_ready_bytes` / `messages_unacknowledged_bytes` | Dung lượng message bodies theo trạng thái | Cùng số message nhưng body size khác, risk memory/disk |

```bash
# Queue state trong vhost "/" trên node có quyền CLI.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages consumers
```

Management UI → **Queues and Streams** → chọn queue; HTTP API:

```bash
curl --user monitor_reader \
  "http://127.0.0.1:15672/api/queues/%2F/orders.created.q"
```

JSON có `messages`, `messages_ready`, `messages_unacknowledged`, `consumers` và `message_stats.*` nếu collection phù hợp. Một số field có thể chưa có/không áp dụng khi queue không hoạt động hoặc statistics chưa được thu thập; **đừng tự thay null bằng 0 và coi là broker báo rỗng**.

### Diễn giải mẫu queue

| Ready | Unacked | Consumers | Điều nghi ngờ đầu tiên |
|---:|---:|---:|---|
| 0 | 0 | 3 | Bình thường nếu không có event; chưa chứng minh hệ thống đã xử lý nghiệp vụ |
| 10.000 | 0 | 0 | Không có consumer, sai queue name/vhost hoặc service down |
| 10.000 | 0 | 10 | Consumers có nhưng không nhận: binding, pause, prefetch, queue leader, availability |
| 0 | 10.000 | 10 | Consumer đã nhận nhưng chưa ACK: handler/DB/backpressure/prefetch |
| 10.000 | 10.000 | 10 | Publish tiếp diễn + in-flight nhiều; vừa backlog vừa xử lý chậm |
| 0 | 0 | 0 nhưng business event thiếu | Có thể publish sai exchange/key, TTL/DLX/drop hoặc downstream issue |

**Không sử dụng mỗi `messages=0` như bằng chứng không mất dữ liệu.** Queue có thể rỗng vì consumer ACK hợp lệ, nhưng cũng có thể do TTL, max-length overflow, purge, auto-delete hoặc message chưa bao giờ được route tới queue. Kiểm tra returns, DLQ, audit và application state.

### Queue length limit và message retention

`x-max-length`, `max-length-bytes`, TTL, overflow policy và DLX ảnh hưởng queue depth. Một producer có thể được broker confirm ACK, sau đó message hết hạn hoặc bị loại bởi queue policy. Với quorum queue, semantics overflow/dead-letter có những điểm khác classic queue. Vì vậy khi phát hiện depth giảm đột ngột, kiểm tra **policies, dead-letter rates, dropped/unroutable events và consumer ACK** trước khi kết luận hiệu năng cải thiện.

## 13. Consumer capacity và prefetch: đọc đúng ngữ nghĩa

RabbitMQ hiển thị **consumer capacity** (tên trước đây là **consumer utilisation**) cho queue; đây là **tỷ phần thời gian queue có thể giao message ngay lập tức cho consumers**, không phải phần trăm CPU của consumer và không phải "phần trăm message đã xử lý".

| Capacity | Consumers | Message flow | Giải thích |
|---|---|---|---|
| 0% | 0 | Bất kỳ | Không có consumer để giao |
| 100% | 5 | Không có message | Không thể kết luận xử lý nhanh, vì không có tải |
| 40% | 5 | Ready tăng | Có thể thêm consumer, giảm handler latency hoặc điều chỉnh prefetch |
| 100% | 5 | Ready tăng rất nhanh | Cần xem publisher rate, queue throughput, consumer capacity calculation và bottleneck khác |

Consumer capacity là **gợi ý**, không phải thước đo SLO duy nhất. Với nhiều handler DB I/O-bound, tăng concurrency có thể giúp. Nếu database đã bão hòa, thêm consumers có thể khiến `messages_unacknowledged` lớn hơn và DB latency xấu đi.

Trong AMQP 0-9-1 với manual ACK, **prefetch** giới hạn số deliveries chưa ACK trên consumer. Với Spring listener `acknowledge-mode=auto`, framework vẫn ACK **sau khi listener method trả về thành công**, không phải RabbitMQ auto-ACK khi phát delivery.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
```

Ví dụ này đặt mức in-flight tối đa **theo consumer/channel semantics của Spring AMQP**; không nhân mọi con số một cách mù quáng. Số deliveries unacked có thể gần tổng prefetch của các consumer instances nếu handler đang giữ nhiều message. Cần xem actual consumer registrations/containers, số channel và cách framework áp QoS.

### Phân biệt ba loại "đang chờ"

```text
Queue Ready               : Chưa được giao cho consumer.
Queue/Channel Unacknowledged: Đã giao, consumer chưa ACK.
Publisher Channel Unconfirmed: Producer chưa thấy publisher confirm.

Ba số thuộc hai chiều truyền khác nhau và không cộng thành
"tổng số message chưa xử lý" của hệ thống.
```

## 14. Delivery, ACK, redelivery, retry và DLQ metrics

Để biết queue có đang tiến triển hay chỉ liên tục xử lý lại, đừng đọc mỗi depth; hãy xem **counter rates**.

| Metric family | Tên ví dụ từ `/metrics/detailed` | Câu hỏi |
|---|---|---|
| Queue delivered | `rabbitmq_detailed_queue_messages_delivered_ack_total` | Broker đã giao cho consumer manual-ACK bao nhiêu? |
| Queue consumer ACK | `rabbitmq_detailed_queue_messages_acked_total` | Consumer đã ACK bao nhiêu deliveries? |
| Queue redelivery | `rabbitmq_detailed_queue_messages_redelivered_total` | Bao nhiêu deliveries được giao lại? |
| Queue basic.get | `rabbitmq_detailed_queue_get_ack_total` | Ứng dụng polling qua basic.get nhiều không? |
| Queue consumers | `rabbitmq_detailed_queue_consumers` | Có consumer đăng ký không? |
| Queue depth | `rabbitmq_detailed_queue_messages_ready` / `unacked` | Backlog ở giai đoạn nào? |

**Redelivery không nhất thiết là lỗi:** consumer có thể bị đóng channel trước ACK, retry có chủ đích hoặc failover làm message được giao lại. Tuy nhiên **redelivery rate tăng liên tục cùng với DLQ rate và application exception** có thể báo retry loop/poison message.

**Consumer ACK count không phải số business transaction thành công tuyệt đối.** Một handler có thể ACK rồi side effect thất bại sau đó; hoặc thực hiện DB commit rồi crash trước ACK, dẫn đến duplicate redelivery. Để đo business outcomes cần outbox/inbox/idempotency, transaction state và application metrics.

### Không dùng DLQ depth làm số lần lỗi hoàn chỉnh

DLQ depth có thể bằng 0 khi:

- Hệ thống chưa có message thất bại.
- DLQ có consumer xử lý nhanh.
- DLX routing/binding sai làm message thất lạc.
- Message bị drop theo policy thay vì dead-letter.
- DLQ có TTL/retention ngắn hoặc đã bị purge.

Theo dõi **lượng message vào DLQ, số xử lý thành công, số replay, oldest message age** và error class theo ứng dụng. Quorum queue có delivery-limit/dead-letter behavior riêng; cần kiểm tra x-death/failed attempts và đảm bảo retry không tạo vòng lặp vô hạn.

## 15. Đo message rates: publish, deliver, ACK không cùng đơn vị

HTTP API có các trường `message_stats.*` như `publish_details.rate`, `deliver_get_details.rate` và một số counter/rate chuyên biệt. Khi đọc:

- **Publish rate**: số lần publish theo exchange/endpoint được đo; **một publish có thể route tới nhiều queues**.
- **Ingress vào queue**: số message thực sự được enqueue tới queue; có thể lớn hơn số publish toàn exchange khi fanout vào nhiều queues.
- **Deliver rate**: broker giao deliveries; **redelivery** có thể khiến số deliveries vượt số message unique.
- **ACK rate**: consumer xác nhận deliveries; không có nghĩa DB commit chắc chắn được ghi đúng cách.
- **Redelivery rate**: message đã giao được giao lại; chưa chắc lỗi nếu có reconnect/lifecycle bình thường.
- **Return/drop rate**: message unroutable; cần phân biệt returned mandatory và silently dropped non-mandatory.

### Ví dụ fanout

```text
Publisher publishes: 100 events/second -> fanout exchange
Exchange routes mỗi event tới:
  queue.analytics     : 100 enqueued/second
  queue.notifications : 100 enqueued/second
  queue.audit         : 100 enqueued/second

Total queue enqueues: có thể 300/second
Publisher publish operations: 100/second

Không gọi chênh lệch 300 - 100 là "200 messages bị duplicate".
```

Với topic exchange, mỗi routing key có thể khớp 0, 1 hoặc nhiều bindings; cần hiểu topology để giải thích chênh lệch publish/queue ingress. Khi message được dead-letter, nó lại đi qua DLX và được publish nội bộ theo đường khác. Đừng cộng mọi rate trong cluster để suy ra số business events duy nhất.

## 16. Bật RabbitMQ Prometheus plugin

Plugin chính thức `rabbitmq_prometheus` tích hợp trong RabbitMQ và thường phục vụ HTTP metrics trên cổng **15692**. Bật plugin trên **mỗi node cần scrape**; không coi một node duy nhất là nguồn metrics của cả cluster:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics listeners

# Trong môi trường đã cho phép truy cập endpoint monitoring:
curl --fail http://127.0.0.1:15692/metrics
```

Ở production, hãy **hạn chế cổng monitoring bằng firewall/network policy**, dùng TLS/authentication phù hợp với topology, không công khai metric endpoint ra Internet. Nhiều môi trường cấu hình plugin để HTTPS hoặc proxy/ingress bảo vệ; ví dụ HTTP trên loopback chỉ dành cho lab.

### Ba endpoint có chi phí khác nhau

| Endpoint | Dữ liệu | Chi phí | Sử dụng |
|---|---|---|---|
| `/metrics` | **Aggregated** theo node mặc định | Thấp, phù hợp scrape mọi node | Cluster/node overview, capacity, churn |
| `/metrics/per-object` | Tất cả metrics theo từng object | Cao khi nhiều queues/connections/channels | Lab nhỏ hoặc điều tra tạm thời |
| `/metrics/detailed?family=...` | Chỉ nhóm per-object được yêu cầu, có lọc vhost/queue | Kiểm soát được | Production queue-level metrics được chọn |
| `/metrics/memory-breakdown` | Chi tiết memory theo thành phần | Tốn xử lý hơn | Scrape thưa/điều tra memory |

**Cực kỳ dễ nhầm:** `/metrics` mặc định **không trả time series theo từng tên queue**. Nếu bạn viết PromQL với label `queue="orders.created.q"` nhưng chỉ scrape endpoint tổng hợp, metric chi tiết **không tồn tại**; không phải queue đang có 0 messages.

### Dùng /metrics/detailed có chọn lọc

Tài liệu RabbitMQ 4.4 mô tả `/metrics/detailed` **không trả metric nào khi thiếu family filters**. Ví dụ:

```bash
# Ready, Unacked, Total và consumers trên mọi queue được host bởi node.
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Chỉ vhost orders-prod và queues bắt đầu orders.
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&vhost=orders-prod&queue=^orders[.]'

# Đọc thêm delivery/ACK/redelivery rate counters:
curl --fail \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_delivery_metrics&vhost=orders-prod'
```

Các metric từ endpoint này dùng prefix **`rabbitmq_detailed_`**, ví dụ:

```text
rabbitmq_detailed_queue_messages_ready
rabbitmq_detailed_queue_messages_unacked
rabbitmq_detailed_queue_messages
rabbitmq_detailed_queue_consumers
rabbitmq_detailed_queue_messages_acked_total
rabbitmq_detailed_queue_messages_redelivered_total
```

Nếu cần kiểm tra connection/channel mức đối tượng:

```text
/metrics/detailed?family=connection_coarse_metrics
/metrics/detailed?family=connection_metrics
/metrics/detailed?family=channel_metrics
/metrics/detailed?family=channel_exchange_metrics
```

**Cảnh báo cardinality:** Nhóm connection/channel chi tiết chứa label phân biệt các Erlang process/channel IDs. Với hàng chục nghìn clients và channels, khối lượng time series/scrape có thể rất lớn. Chỉ thu thập tạm thời hoặc có mục tiêu điều tra; cho dashboard thông thường, ưu tiên **metrics aggregated + queue coarse + consumer count**.

## 17. Cấu hình scrape Prometheus trên từng node

Một ví dụ `prometheus.yml`, chỉ dành cho môi trường có DNS nội bộ và quyền truy cập endpoint:

```yaml
scrape_configs:
  - job_name: "rabbitmq-node"
    scrape_interval: 30s
    metrics_path: "/metrics"
    static_configs:
      - targets:
          - "mq-a:15692"
          - "mq-b:15692"
          - "mq-c:15692"
        labels:
          cluster: "orders-cluster"

  - job_name: "rabbitmq-queues"
    scrape_interval: 30s
    metrics_path: "/metrics/detailed"
    params:
      family:
        - "queue_coarse_metrics"
        - "queue_consumer_count"
        - "queue_delivery_metrics"
        - "exchange_metrics"
      vhost:
        - "orders-prod"
    static_configs:
      - targets:
          - "mq-a:15692"
          - "mq-b:15692"
          - "mq-c:15692"
        labels:
          cluster: "orders-cluster"
```

Các `family` này chọn những nhóm có mục đích rõ. Nếu chỉ cần Ready/Unacked và số consumer, bỏ `queue_delivery_metrics`/`exchange_metrics` để giảm overhead. Không sử dụng cấu hình trên production mà không điều chỉnh hostname, bảo mật transport, certificate và nhãn cluster/node.

### Quy tắc quan trọng khi scrape cluster

1. **Scrape mỗi node riêng**, không scrape một VIP trỏ ngẫu nhiên tới các node rồi coi là tổng cluster: mỗi lần Prometheus có thể đến một node khác.
2. Giữ label phân biệt `cluster`, `instance`, `job`; khi cộng, chỉ cộng **node-local metrics** thực sự cộng được.
3. Một số metric như `rabbitmq_cluster_vhost_status` và exchange bindings là **cluster-wide**, đã giống nhau trên các nodes; **không `sum` nhiều lần**.
4. Với queue metrics, hiểu cách RabbitMQ export theo node/leader và nhãn `vhost,queue`. Kiểm tra xem cùng queue có xuất hiện nhiều series/replica không trước khi cộng; tổng ngây thơ có thể double-count.
5. Không trộn tên metric `rabbitmq_...` và `rabbitmq_detailed_...` như thể chúng chắc chắn cùng aggregation scope.
6. Với Kubernetes, dùng PodMonitor/ServiceMonitor hoặc service discovery lấy **từng pod** nếu cần node-local metrics; đừng trỏ vào Service load balance ngẫu nhiên.

### Scrape interval

Một cấu hình vận hành hợp lý thường dùng **15–30 giây** cho Prometheus. RabbitMQ cũng có `collect_statistics_interval` ảnh hưởng freshness của một số collection; không đặt scrape mỗi 1 giây rồi mong metric gốc được cập nhật mỗi 1 giây. Cửa sổ `rate()` nên đủ dài, thường ít nhất bốn scrape intervals.

Theo tài liệu RabbitMQ, thu thập quá thường xuyên và lấy toàn bộ per-object metrics gây overhead đáng kể; nếu backend có 100.000 channels, một "dashboard nhẹ" lấy mọi channel mỗi 5 giây có thể tự trở thành một phần nguyên nhân quá tải.

## 18. PromQL: đọc node resources và connection/channel churn

Các truy vấn dưới đây mang tính **mẫu thực hành**, dựa trên metric names do exporter RabbitMQ cung cấp; trước khi đưa vào Grafana/Alertmanager, kiểm tra dữ liệu thật trong Prometheus **Explore** và các label trên phiên bản/endpoint đang chạy.

### Node memory pressure

```promql
# Tỷ số memory RSS / watermark theo từng node.
rabbitmq_process_resident_memory_bytes
/
rabbitmq_resident_memory_limit_bytes
```

Tỷ số gần hoặc vượt 1 là tín hiệu cần điều tra resource alarm. Đừng coi đây là tỷ lệ RAM máy vật lý; đây là **reported broker process resident memory** so với watermark. Nếu alert có multiple jobs cùng export hai series, lọc đúng `job="rabbitmq-node"` để tránh nhiều-to-nhiều hoặc nhầm node.

### Disk free safety margin

```promql
# Free disk < 1.2 lần disk low watermark: cảnh báo sớm.
rabbitmq_disk_space_available_bytes
<
1.2 * rabbitmq_disk_space_available_limit_bytes
```

Đây là ví dụ threshold tham khảo, không phải SLA chung. Nếu disk alarm đã phát, cần giải quyết disk/log/retention/backlog trên đúng node và xem tác động cluster-wide, không đơn thuần thay đổi ngưỡng alarm để "xóa" trạng thái.

### File descriptor usage

```promql
rabbitmq_process_open_fds
/
rabbitmq_process_max_fds
```

Sát 1 cho thấy ít headroom mở sockets/files. Kiểm tra connection/channels count, OS limits và các process khác; không tự nâng FD limit khi có connection leak chưa khắc phục.

### Connection và channel churn

```promql
# Kết nối mới trung bình mỗi giây theo RabbitMQ node.
sum by (instance) (
  rate(rabbitmq_connections_opened_total{job="rabbitmq-node"}[5m])
)

# Channels mở/đóng mỗi giây, dùng cùng nguồn aggregated.
sum by (instance) (
  rate(rabbitmq_channels_opened_total{job="rabbitmq-node"}[5m])
)

sum by (instance) (
  rate(rabbitmq_channels_closed_total{job="rabbitmq-node"}[5m])
)
```

Churn cao nhưng **connection gauge** không tăng vẫn là sự cố đáng chú ý. Không dùng `rate(rabbitmq_connections[5m])` để đo churn vì `rabbitmq_connections` là gauge số connection đang mở.

## 19. PromQL: queue backlog, ACK, redelivery và publisher routing

Với scraper dùng `/metrics/detailed`, có thể bắt đầu bằng:

```promql
# Queue Ready theo các nhãn đang có trong time series.
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}

# Queue Unacked; nên đặt cạnh Ready.
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Số consumer trên từng queue.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}
```

Nếu series đã gồm nhãn queue/vhost, dùng **đúng selector của queue**; chỉ dùng `sum by (vhost, queue)` sau khi xác minh queue metric được emit **một lần cho mỗi queue logic**, hoặc dedup theo schema thực tế. Không cộng một metric cluster-wide trên ba node vì sẽ gấp ba.

### ACK và redelivery rates

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)
```

Hai biểu thức trả **deliveries/second** hoặc **acknowledgements/second** theo queue series. Đừng kết luận ratio `redelivered/acked` là tỷ lệ message nghiệp vụ lỗi chính xác: có duplicate hợp lệ, ACK batching và các kiểu consumer acknowledgement khác nhau.

### Publish, confirm, returned ở exchange

```promql
# Exchange-level counters với family=exchange_metrics.
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_exchange_messages_confirmed_total{
    job="rabbitmq-queues"
  }[5m]
)

rate(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-queues"
  }[5m]
)
```

Một return `NO_ROUTE` cùng confirm ACK là **có thể xảy ra**. Dashboard nên thể hiện confirmed, returned và dropped riêng; không dùng `confirmed==published` làm kiểm tra duy nhất về routing. Khi metric family có nhiều nguồn node, đối chiếu labels để không double count và giữ đúng scope cluster.

### Dashboard panel gợi ý

| Panel | Nguồn | Mục tiêu |
|---|---|---|
| Memory/disk headroom theo node | `/metrics` | Dự báo alarm trước khi xảy ra |
| Connections, channels và churn | `/metrics` | Phát hiện connection leak, restart storm |
| Queue Ready/Unacked/Total | `/metrics/detailed` | Phân biệt backlog và in-flight |
| Consumer count và capacity | Detailed queue metrics | Nhận ra consumer rơi, saturated handlers |
| Delivered/acked/redelivered rate | Detailed queue delivery | Phát hiện retry loop hoặc drain |
| Exchange confirmed/returned/dropped | Detailed exchange metrics | Chẩn đoán publisher routing, confirm |
| App confirm p95/p99 và handler latency | Spring Micrometer/OTel | Liên hệ broker với business |
| DLQ age/backlog, outbox lag | App + broker metrics | Đánh giá tác động nghiệp vụ |

## 20. Alerting: điều kiện nào đáng đánh thức người vận hành?

Không có một ngưỡng cố định chính xác cho mọi RabbitMQ workload. Ví dụ queue backlog 20.000 có thể bình thường trong batch pipeline nhưng nghiêm trọng với một thanh toán cần xử lý trong 5 giây. Cần alert theo **SLO, xu hướng, thời gian kéo dài và ảnh hưởng nghiệp vụ**.

| Alert | Điều kiện minh họa | Hành động đầu tiên |
|---|---|---|
| Memory high watermark sắp chạm | Tỷ số resident/limit cao kéo dài | Memory breakdown, queue bytes, OS OOM |
| Disk pressure | Free disk gần disk low watermark | Filesystem thực tế, log/data retention, queue backlog |
| Broker blocked | Memory/disk alarm cùng publisher stalled | Giải quyết node alarm, tránh restart producer hàng loạt |
| Connection churn | Opened/closed rate tăng bất thường | So deployments, network, heartbeat, client recovery |
| Channel churn/leak | Channel count tăng hoặc opened/closed burst | Spring channel cache, code mở/đóng channels |
| Publisher unconfirmed backlog | Nhiều outstanding confirms + confirm latency tăng | Resource alarm, IO, quorum availability, network |
| Consumer absent | Queue critical có `consumers=0` khi phải đang phục vụ | Service down, auth errors, sai queue/vhost |
| Queue backlog | Ready tăng và oldest age vượt SLO | So publish/deliver/ACK rates, handler latency |
| In-flight stalled | Unacked tăng sát tổng prefetch kéo dài | DB/downstream/handler, thread dump |
| Retry loop | Redelivery rate và retry/DLQ tăng liên tục | Xác định poison message, retry policy, idempotency |
| Routing regression | Unroutable returned/dropped tăng sau deploy | Exchange type, bindings, routing keys, mandatory |
| Quorum unavailable | Queue mất leader/majority, confirm timeout | Kiểm tra queue members, nodes và inter-node links |

### Tránh false positives

- Dùng `for: 5m` hoặc thời gian phù hợp để tránh cảnh báo do một sample ngẫu nhiên; với alarm nghiêm trọng có thể cần nhanh hơn.
- Không alert queue Ready bằng một giá trị tuyệt đối nếu workload có seasonal/batch burst; kết hợp **oldest message age** và tốc độ drain.
- Nếu consumer count bằng 0 là trạng thái bình thường lúc ban đêm, đặt lịch hoặc nhãn queue critical phù hợp.
- Khi Prometheus target `up==0`, không coi các metric queue không xuất hiện là giá trị 0; đó có thể là **monitoring outage**.
- Bổ sung inhibit rules cho alert liên quan khi một node đã bị mất, tránh hàng trăm cảnh báo trùng từ từng queue.
- Không tự động purge/DLQ/drop backlog để làm biểu đồ đẹp; đây là thao tác dữ liệu cần phê duyệt.

### Khung alert rule minh họa

```yaml
groups:
  - name: rabbitmq-observability-examples
    rules:
      - alert: RabbitMQNodeMemoryNearWatermark
        expr: |
          rabbitmq_process_resident_memory_bytes{job="rabbitmq-node"}
          /
          rabbitmq_resident_memory_limit_bytes{job="rabbitmq-node"}
          > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ node memory gần high watermark"
      - alert: RabbitMQQueueReadyBacklogExample
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            job="rabbitmq-queues"
          } > 5000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Một queue có backlog Ready kéo dài"
```

**Cảnh báo:** Các số `0.9`, `5000`, `5m`, `10m` chỉ là ví dụ. Trước khi áp dụng, kiểm tra tên metric/labels, duplicate time series, queue criticality và alert ownership. Một queue có dữ liệu quan trọng nên đo **latency/age** thay vì chỉ count.

## 21. Application metrics trong Spring Boot/Spring AMQP

RabbitMQ cho biết trạng thái broker, nhưng để trả lời **tại sao nghiệp vụ chậm**, cần đo thêm ứng dụng:

| Metric ứng dụng | Kỳ vọng đọc được | Ghép với broker metric |
|---|---|---|
| `publisher.confirm.duration` | p50/p95/p99 thời gian chờ confirm | Channel unconfirmed, node disk I/O |
| `publisher.outcome` | ACK, returned, NACK, unknown | Exchange confirmed/returned |
| `outbox.pending` / `outbox.oldest.age` | Work đang chờ publish | Publisher blocked, confirm latency |
| `consumer.handler.duration` | Độ trễ xử lý business | Queue unacked, consumer capacity |
| `consumer.failures` | Handler exception / retry | Redelivery, DLQ |
| `inbox.duplicates` | Message được redeliver/replay trùng | Broker redelivery vs business dedup |
| `business.operation.failures` | Thanh toán/email/order thực sự lỗi | Không luôn tương quan 1:1 với ACK |

Nếu dùng Spring Boot 3.5, có thể thêm:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Tách metrics:** `/actuator/prometheus` là **metrics của ứng dụng Spring Boot**, còn `:15692/metrics` là **metrics của RabbitMQ node**. Cần scrape cả hai, với tên job khác nhau; không nhầm hai nguồn khi thiết kế dashboard.

### Instrument correlated confirm latency

Ví dụ Java Spring AMQP, dành cho ứng dụng có exchange `orders.events` đã provision:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmMetricsPublisher {
    private final RabbitTemplate template;
    private final MeterRegistry meters;

    public ConfirmMetricsPublisher(
            RabbitTemplate template, MeterRegistry meters) {
        this.template = template;
        this.meters = meters;
    }

    public void publish(String eventId, String payload) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);
        Timer.Sample sample = Timer.start(meters);

        try {
            template.convertAndSend(
                    "orders.events",
                    "orders.created.v1",
                    payload,
                    message -> {
                        // Business ID giữ nguyên qua retry.
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException sendError) {
            record(sample, "unknown");
            // Lỗi client khi chưa có confirm không luôn chứng minh
            // broker chưa nhận; lưu outbox và cho quy trình reconcile.
            throw sendError;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            String outcome;
            if (error != null || confirm == null) {
                outcome = "unknown";
            } else if (!confirm.isAck()) {
                outcome = "nack";
            } else if (correlation.getReturned() != null) {
                outcome = "returned";
            } else {
                outcome = "ack";
            }
            record(sample, outcome);
        });
    }

    private void record(Timer.Sample sample, String outcome) {
        sample.stop(Timer.builder("app.rabbitmq.publisher.confirm")
                .tag("flow", "orders")
                .tag("outcome", outcome)
                .register(meters));
        meters.counter("app.rabbitmq.publisher.outcomes",
                "flow", "orders", "outcome", outcome).increment();
    }
}
```

**Lưu ý kỹ thuật:**

- `CorrelationData.getFuture()` hoàn thành bất đồng bộ khi framework có kết quả; cần `publisher-confirm-type=correlated`.
- `getReturned()` chỉ có ý nghĩa như mong đợi nếu bật `publisher-returns=true` và `mandatory=true`, và return callback hoạt động đúng.
- **Không nhầm `unknown` với `nack`** khi mất kết nối hoặc timeout. Ví dụ này không cài timeout state machine; production cần deadline/outbox và xử lý future đến muộn.
- Không dùng `eventId`/`attemptId` làm **metric tags** vì cardinality sẽ tăng không giới hạn. Chỉ dùng labels nhỏ như `flow`, `outcome`, `service`; ID được đưa vào **structured logs/traces** có retention/PII controls.
- Callback phải nhẹ, không làm I/O blocking lâu. Thao tác outbox DB phải thực hiện ở executor/transaction phù hợp, không coi metric callback là persistence layer.

### Instrument consumer processing

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final MeterRegistry meters;

    public OrdersConsumer(MeterRegistry meters) {
        this.meters = meters;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onOrder(String payload) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            // Thực tế: kiểm tra eventId, xử lý idempotent,
            // transaction DB và rollback khi thất bại.
            processBusinessEvent(payload);
        } catch (RuntimeException failure) {
            outcome = "failure";
            throw failure;
        } finally {
            sample.stop(Timer.builder("app.rabbitmq.consumer.handler")
                    .tag("queue_group", "orders")
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }

    private void processBusinessEvent(String payload) {
        // TODO: thay bằng nghiệp vụ thật; không log raw PII payload.
    }
}
```

Với `acknowledge-mode=auto` của Spring AMQP, handler trả bình thường thì listener container sẽ ACK; khi throw, container xử lý lỗi theo retry/requeue/DLQ config. Timer đo **handler duration**, không tự đo thời gian message chờ trong queue. Muốn end-to-end latency, cần timestamp/eventId tin cậy, thống nhất clock và tính metric ở ứng dụng.

## 22. Lab: quan sát RabbitMQ thật qua node, connection, channel và queue

Mục tiêu của lab: tự tạo message ở hai trạng thái **Ready** và **Unacknowledged**, quan sát số liệu theo bốn cấp trong cùng một khoảng thời gian, kiểm tra Prometheus và giải thích vì sao consumer count có thể bằng 0 dù vẫn có `basic.get`.

### 22.1. Chạy broker thử nghiệm độc lập

Chỉ chạy trên máy có Docker, bảo đảm cổng ví dụ chưa bị dùng. Không dùng tài khoản hoặc queue production:

```bash
docker run --rm -d \
  --name rabbitmq-observe \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=obs_lab \
  -e RABBITMQ_DEFAULT_PASS=obs_lab_local_only \
  rabbitmq:4-management

docker exec rabbitmq-observe \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-observe rabbitmq-diagnostics status
docker exec rabbitmq-observe rabbitmq-diagnostics listeners
```

Các cổng trên máy host:

| URL/port | Vai trò |
|---|---|
| `127.0.0.1:5673` | Client AMQP 0-9-1 tới container cổng 5672 |
| `http://127.0.0.1:15673` | Management UI (đăng nhập `obs_lab/obs_lab_local_only`) |
| `http://127.0.0.1:15693/metrics` | Prometheus node metrics từ cổng container 15692 |

**Mật khẩu lab cố định không phải secret an toàn**; port bind loopback chỉ dành cho thử nghiệm cục bộ. Với production, giấu/rotate secrets, bật TLS phù hợp và hạn chế Management/Prometheus endpoints bằng mạng/ACL.

### 22.2. Java Client tạo hai trạng thái trong queue

Trong một project Java có dependency `com.rabbitmq:amqp-client`, tạo class `ObserveQueueLab.java`:

```java
package example.observability;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class ObserveQueueLab {
    static final String EXCHANGE = "obs.lab.events";
    static final String QUEUE = "obs.lab.orders";
    static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(5673);
        factory.setUsername("obs_lab");
        factory.setPassword("obs_lab_local_only"); // Chỉ lab riêng.
        factory.setVirtualHost("/");
        factory.setRequestedHeartbeat(30);

        try (Connection connection =
                     factory.newConnection("observability-lab-producer");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            channel.confirmSelect();
            for (int i = 0; i < 30; i++) {
                String eventId = UUID.randomUUID().toString();
                byte[] body = ("order-" + i + ":" + eventId)
                        .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                        EXCHANGE,
                        ROUTING_KEY,
                        true,
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        body);
            }
            channel.waitForConfirmsOrDie(15_000);
            System.out.println("Published 30 messages to demo queue");

            // basic.get KHÔNG đăng ký consumer subscription thường trực.
            // Lấy 10 messages ở manual-ack mode và tạm chưa ACK.
            List<Long> deliveryTags = new ArrayList<>();
            for (int i = 0; i < 10; i++) {
                GetResponse response = channel.basicGet(QUEUE, false);
                if (response != null) {
                    deliveryTags.add(
                            response.getEnvelope().getDeliveryTag());
                }
            }

            System.out.println(
                    "Unacked deliveries=" + deliveryTags.size());
            System.out.println(
                    "Inspect dashboard during next 45 seconds");
            Thread.sleep(45_000); // Chỉ nhằm quan sát lab.

            for (long tag : deliveryTags) {
                channel.basicAck(tag, false);
            }
            System.out.println("Acknowledged held deliveries");
            Thread.sleep(10_000);
        }
    }
}
```

Giải thích: lab phát 30 message persistent vào direct exchange, chúng được route tới queue. Sau đó `basic.get(..., false)` lấy ra tối đa 10 message **và giữ unacked**. Trong khoảng `Thread.sleep`, kiểm tra UI và CLI sẽ thấy xấp xỉ:

```text
Queue obs.lab.orders
  messages_ready          ~ 20
  messages_unacknowledged ~ 10
  messages                ~ 30
  consumers               = 0

Channel của ObserveQueueLab:
  messages_unacknowledged ~ 10
  messages_unconfirmed    = 0 (sau khi broker confirm xong)
```

**Điểm thú vị:** `consumers=0` dù có 10 messages Unacked, vì `basic.get` là **polling one-shot**, không đăng ký consumer bằng `basic.consume`. Sau ACK, Unacked giảm và Ready vẫn còn khoảng 20. Nếu tắt chương trình **trước khi ACK**, channel đóng làm các messages chưa ACK trở lại trạng thái có thể được giao (redelivery).

**Điều kiện của con số mẫu:** queue phải sạch, không có service khác consume, không có TTL/overflow policy và không chạy lại chương trình nhiều lần với backlog cũ. Nếu cần lặp lại, tạo broker lab mới hoặc dọn **chỉ queue demo trong container thử nghiệm** một cách có chủ đích. Không purge queue production chỉ để biểu đồ khớp ví dụ.

### 22.3. Đọc bốn lớp bằng CLI trong lúc chương trình đang giữ Unacked

```bash
# NODE: memory/disk alarms, listener và resource usage.
docker exec rabbitmq-observe rabbitmq-diagnostics alarms
docker exec rabbitmq-observe rabbitmq-diagnostics status

# CONNECTION: tìm app đang mở TCP connection.
docker exec rabbitmq-observe rabbitmqctl list_connections \
  name user vhost state channels

# CHANNEL: xác định những deliveries đang chưa ACK.
docker exec rabbitmq-observe rabbitmqctl list_channels \
  connection number user \
  messages_unacknowledged messages_unconfirmed

# QUEUE: đối chiếu ready, unacked và consumers.
docker exec rabbitmq-observe rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Đồng thời vào UI `Queues and Streams → obs.lab.orders`, xem Ready/Unacked/Total; vào **Connections** rồi **Channels** để thấy một connection có channel tương ứng, consumer count 0.

### 22.4. Kiểm tra Prometheus cùng lúc

```bash
curl --fail \
  'http://127.0.0.1:15693/metrics'

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=channel_metrics'
```

Kiểm tra metric labels/tên queue từ output thực tế, vì `/metrics` aggregated không có queue name trong mọi series. `/metrics/detailed` cần ít nhất một `family`. Scrape lúc ứng dụng giữ Unacked và sau khi ACK để thấy sự thay đổi. Với mỗi bước, ghi timestamp để có thể đối chiếu với kết quả CLI/UI.

### 22.5. Dọn môi trường

```bash
# Chỉ container demo do chính lab tạo.
docker stop rabbitmq-observe
```

Vì container dùng `--rm` và không mount volume trong ví dụ, việc dừng container **xóa dữ liệu tạm của lab**. Tuyệt đối không áp lệnh xóa, purge hoặc reset queue vào broker đang dùng chung.

## 23. Lab mở rộng: quan sát một vài sự cố điển hình

### Tình huống A — Consumer không chạy

1. Tạo queue có backlog 100 messages và không đăng ký consumer.
2. Xem `messages_ready` tăng, `messages_unacknowledged=0`, `consumers=0`.
3. Khởi chạy consumer manual ACK thật và theo dõi Ready giảm, Unacked xuất hiện rồi giảm khi ACK.
4. Gắn handler duration/app logs để phân biệt consumer không kết nối với consumer xử lý chậm.

### Tình huống B — Consumer bị nghẽn database

1. Tạo consumer test có thời gian xử lý cố ý chậm, dùng manual-ACK hoặc Spring `acknowledge-mode=auto`.
2. Quan sát Unacked tăng đến giới hạn prefetch/concurrency trong khi Ready vẫn tiếp tục tăng.
3. Kết hợp DB latency và handler timer để xác định nguyên nhân.
4. Giảm tải/điều chỉnh prefetch/concurrency phù hợp rồi kiểm tra queue drain. Không ACK khi side effect chưa commit chỉ để làm số Unacked về 0.

### Tình huống C — Publisher confirm trễ

1. Bật correlated confirms và mandatory returns trong publisher test.
2. Đo `app.rabbitmq.publisher.confirm` và outstanding `messages_unconfirmed`.
3. Tạo tải có kiểm soát trong broker lab, theo dõi publish latency so với disk/memory/queue.
4. Không tự diễn giải một timeout là broker chưa nhận message; ghi UNKNOWN và retry theo outbox.

### Tình huống D — Redelivery tăng bất thường

1. Handler test ném exception và requeue với giới hạn an toàn, hoặc đóng consumer trước ACK.
2. Xem redelivery counter/rate, Unacked/Ready biến động, app error logs.
3. Xác nhận idempotency và retry/backoff/DLQ đã cấu hình; tránh infinite immediate requeue loop.
4. Test chỉ trên queue riêng, không cố tình tạo poison-message storm trên production.

### Tình huống E — Sai routing key

1. Publish với exchange tồn tại nhưng routing key không khớp binding.
2. Với `mandatory=true`, quan sát return/unroutable metric; broker vẫn có thể publisher confirm ACK.
3. Queue Ready không tăng; đây không phải consumer chậm.
4. Sửa routing key/binding, kiểm tra ACK + **không return** và message thực sự tới queue.

## 24. Tình huống điều tra tổng hợp: "Đơn hàng đến trễ"

Giả sử sau một deployment, dashboard hiển thị số liệu **minh họa**:

```text
Tại 15:00

Node mq-a:
  mem_used / mem_limit = 0.60
  disk_free lớn hơn disk_free_limit
  mem_alarm = false; disk_free_alarm = false

Connection order-publisher:
  state = running, publish rate ~ 400/s
  channels count ổn định

Channel order-consumer:
  messages_unacknowledged ~ 200
  prefetch = 20, 10 consumers tương ứng

Queue orders.created.q:
  messages_ready = 18,000 và đang tăng
  messages_unacknowledged = 200
  consumer count = 10
  consumer ACK rate ~ 250/s
  redelivery rate thấp

Ứng dụng:
  database query p99 tăng từ 40 ms lên 500 ms
```

**Phân tích:** node chưa có alarm, publisher vẫn publish và channel count bình thường. Queue Ready tăng vì ingress đang lớn hơn khả năng xử lý; Unacked gần với tổng prefetch cho 10 consumers. Đồng thời DB p99 tăng rõ rệt, nên điểm nghi ngờ đầu tiên là **consumer downstream DB bottleneck**, không phải thiếu RabbitMQ node.

**Hành động phù hợp:** kiểm tra DB locks/index/connection pool, giảm burst producer nếu cần backpressure, điều chỉnh prefetch/concurrency cẩn thận, đảm bảo ACK sau DB commit và theo dõi backlog drain. Tăng consumer từ 10 lên 100 khi DB đã nghẽn có thể làm tình hình xấu hơn.

### Một tình huống khác — Cùng Ready=18.000 nhưng nguyên nhân khác

```text
Node mq-b:
  mem_alarm = true

Publisher connections toàn cluster:
  blocked, confirm latency tăng, outbox pending tăng

Queue orders.created.q:
  Ready = 18,000; Unacked giảm dần

Consumer:
  vẫn nhận và ACK, DB latency bình thường
```

Lần này bottleneck nằm ở **resource alarm của broker** chứ không phải DB. Cần tìm memory usage trên node gây alarm, queue bytes/connection memory/binary allocators và khả năng host/cgroup; **không** chủ động restart hàng loạt publisher hoặc xóa queue để clear alarm.

**Bài học:** Cùng một queue depth nhưng đường điều tra khác nhau khi kết hợp node → connection → channel → queue → app. Một dashboard có 100 biểu đồ vẫn không thay được cách giải thích **quan hệ nhân quả và phạm vi metric**.

## 25. Runbook: quy trình đọc metric khi nhận cảnh báo

Một runbook ngắn gọn giúp người trực vận hành không phải thử hàng loạt thao tác làm thay đổi dữ liệu trước khi biết nguyên nhân:

1. **Chốt phạm vi và thời gian:** cluster, node, vhost, queue, service, timestamp UTC, phiên bản app/broker, deployment gần nhất.
2. **Kiểm tra khả năng nhìn thấy:** target Prometheus có `up==1` không? Metrics có stale/missing không? Có đang scrape đúng nodes và families?
3. **Kiểm tra node:** memory/disk alarms, process/FD/socket, CPU iowait, cluster membership, quorum queue availability.
4. **Kiểm tra connections:** ai publish/consume, trạng thái `flow/blocked/running`, churn, user/vhost/client endpoint.
5. **Kiểm tra channels:** unconfirmed publishes, unacked deliveries, prefetch, consumer counts, channel open/close rate.
6. **Kiểm tra queues:** Ready/Unacked, consumers, publish/deliver/ACK/redelivery, age/capacity, TTL/overflow/DLX, quorum leader.
7. **Ghép application metrics:** outbox, confirms, handler latency, DB/API downstream, business failures, idempotency.
8. **Đưa ra giả thuyết có thể kiểm thử:** "DB chậm làm Unacked tăng", "node disk alarm chặn publishers", "binding sai làm returns tăng".
9. **Sửa nguyên nhân tối thiểu:** thay queue binding đúng, khôi phục consumer, xử lý tài nguyên, sửa SQL/DB, điều chỉnh concurrency có kiểm soát.
10. **Xác minh sau thay đổi:** metric trend phục hồi, backlog drain, business SLO đạt, không tăng DLQ/duplicates và không có mất dữ liệu.

### Bảng quyết định nhanh

| Kết hợp metric | Kiểm tra tiếp | Không làm vội |
|---|---|---|
| Ready tăng, consumer=0 | Consumer deployment, auth, queue name/vhost | Purge backlog |
| Ready tăng, Unacked đạt prefetch, DB p99 cao | DB/handler concurrency và locks | Tăng consumer vô hạn |
| Unconfirmed tăng, connection blocked, node alarm | Node memory/disk, outbox lag | Coi timeout là NACK chắc chắn |
| Churn tăng nhưng connections gauge ổn | Client reconnect, LB idle timeout, TLS | Nâng RAM broker ngay |
| ACK rate cao nhưng business SLO fail | App audit/DB transaction, idempotency | Tuyên bố hoàn thành vì ACK |
| Ready giảm nhanh cùng DLQ/TTL spike | Queue policy/overflow/dead-letter | Kết luận đã drain thành công |
| Queue không có metric trong Prometheus | Scrape target/family/vhost, queue tồn tại? | Diễn giải metric thiếu thành 0 |
| Queue leader không có majority, listener sống | Quorum members/cluster health | Đổi host client ngẫu nhiên |

## 26. Các anti-pattern và hiểu nhầm nguy hiểm

| Anti-pattern | Vì sao sai | Thực hành tốt |
|---|---|---|
| Xem queue `messages` và không phân Ready/Unacked | Không biết backlog chờ hay consumer in-flight | Đặt Ready/Unacked cạnh nhau |
| Unacked lớn thì kết luận consumer đã chết | Có thể DB chậm/prefetch lớn/handler dài | Ghép channel/consumer/app latency |
| Unconfirmed = Unacked | Hai chiều ACK khác nhau | Nhìn publisher vs consumer channel |
| `messages_unconfirmed=0` là mọi publish đã ACK | Channel không bật confirm mode cũng có thể báo 0 | Kiểm tra `confirm` và app confirm telemetry |
| Count connections ổn nên không có reconnect | Open/close churn có thể rất cao | Dùng rate counters |
| Connection state `flow` luôn là disk alarm | Flow control transient khác blocked | Kiểm tra broker alarms |
| Một node alarm thì đổi publisher sang node khác | Alarm có thể áp toàn cluster | Xử lý node gây alarm |
| Count queue nhỏ nghĩa là hệ thống healthy | TTL/drop/purge/no routing cũng làm queue rỗng | Returns, DLQ, business metrics |
| Publisher confirmed == consumer processed | Confirm không đo nghiệp vụ | Consumer commit/ACK và app audit |
| `consumers=0` nhưng có Unacked là dữ liệu lỗi | `basic.get` one-shot không tăng consumer count | Phân biệt polling với subscriptions |
| Consumer capacity 100% nghĩa app chưa nghẽn | Khi không có flow, capacity có thể 100% | Đọc throughput, p95/p99, Ready |
| Tăng prefetch từ 20 lên 10.000 để xử lý chậm | Tăng unacked/RAM, gây công bằng kém | Tune theo handler/downstream capacity |
| `sum` mọi metric từ ba nodes | Metric cluster-wide có thể bị nhân ba | Kiểm tra scope và labels |
| Dùng `rate()` cho `messages_ready` | Gauge không phải counter | Dùng gauge và derivative chỉ khi phù hợp |
| Chỉ scrape một node qua load balancer | Lúc nào cũng có thể thiếu node-local metrics | Scrape từng node |
| Bật `/metrics/per-object` với 100.000 channels | Overhead và cardinality lớn | `/metrics/detailed` chọn family/vhost |
| Mỗi eventId thành một Prometheus label | Cardinality nổ, memory tăng | Event ID vào logs/traces |
| Dùng Management UI như TSDB dài hạn | Retention ngắn, overhead | Prometheus/Grafana |
| Đặt health check mở AMQP connection mỗi giây | Gây churn và tải thêm | TCP/lightweight node check phù hợp |
| Tự purge DLQ để clear alert | Mất dữ liệu chưa xử lý | Phê duyệt, replay/reconcile |

## 27. Bài tập thực hành

### Bài tập A — Truy từ node đến queue

Trong cluster ba node, Dashboard hiển thị `mem_alarm=true` trên `mq-b` và 120 publisher connections `blocked`. Hãy nêu các bước kiểm tra, giải thích vì sao publisher nối `mq-a` cũng có thể bị ảnh hưởng, và chỉ ra metric nào xác minh alarm đã được gỡ.

### Bài tập B — So sánh hai channels

Một channel có `messages_unconfirmed=300` và `messages_unacknowledged=0`; channel khác có `messages_unconfirmed=0` và `messages_unacknowledged=300`. Hãy xác định channel publisher/consumer có thể đang làm gì, và nêu hai phép kiểm tra bổ sung cho mỗi channel.

### Bài tập C — Backlog Ready và Unacked

Queue `billing.payments.q` có `Ready=5.000`, `Unacked=100`, `consumers=5`, prefetch mỗi consumer 20. Hãy giải thích khả năng consumer in-flight đã đạt giới hạn và lập kế hoạch kiểm tra DB/API trước khi quyết định tăng concurrency.

### Bài tập D — Metric biến mất trên Prometheus

Exporter `/metrics` vẫn hiển thị `rabbitmq_connections` nhưng truy vấn `rabbitmq_detailed_queue_messages_ready{queue="orders.created.q"}` không trả series. Nêu cách phân biệt queue không tồn tại với việc chưa scrape `/metrics/detailed` đúng family.

### Bài tập E — Trùng khi redelivery

Khi mạng gián đoạn, redelivery rate tăng nhưng app business DB vẫn chỉ tạo một order. Hãy giải thích idempotency đã giúp gì và tại sao broker redelivery counter tăng **không** tự chứng minh double-charge.

### Bài tập F — Truy vấn sai gây double-count

Một dashboard scrape ba nodes và dùng `sum(rabbitmq_cluster_vhost_status)`, nhận giá trị 3 cho một vhost. Hãy xác định lỗi aggregation và sửa theo nguyên tắc chọn **cluster-wide metric một lần** hoặc dùng phép tổng hợp phù hợp trạng thái.

### Bài tập G — Routing sai nhưng confirms ACK

Publisher publish `mandatory=true` với key không khớp binding, nhận confirm ACK và `NO_ROUTE`. Hãy chọn metric ở cấp exchange để xác minh return rate, sau đó kiểm tra queue metrics để chứng minh không có enqueue.

## 28. Câu hỏi tự kiểm tra

1. Một RabbitMQ connection và channel khác nhau thế nào?
2. Vì sao số nodes healthy không đủ để kết luận một quorum queue còn khả dụng?
3. `mem_used`, `mem_limit` và `mem_alarm` quan hệ với nhau ra sao?
4. Resource alarm ở một node có thể tác động publishers nối node khác trong cluster không?
5. `flow` khác `blocked` ở đâu?
6. Khi connection count không đổi nhưng opened/closed counters tăng mạnh, điều gì có thể xảy ra?
7. `messages_unconfirmed` thuộc publisher channel hay consumer delivery?
8. Tại sao channel không bật confirm mode vẫn có thể báo unconfirmed bằng 0?
9. `messages_ready` và `messages_unacknowledged` khác gì?
10. Vì sao `consumers=0` vẫn có thể có Unacked trong bài lab `basic.get`?
11. Queue `messages=0` có chứng minh publisher đã route thành công và consumer xử lý hết không?
12. Tại sao một publish vào fanout exchange có thể tạo nhiều queue enqueues?
13. Publisher confirm ACK có thể xảy ra đồng thời `basic.return(NO_ROUTE)` không?
14. Consumer capacity 100% trên queue không có message có nghĩa consumer xử lý nhanh không?
15. Vì sao prefetch quá cao có thể khiến Unacked tăng và tăng sử dụng memory?
16. `/metrics` khác `/metrics/detailed` thế nào?
17. Tại sao `/metrics/detailed` không trả gì khi không chỉ định family?
18. Vì sao không nên bật per-object metrics mọi channel ở quy mô lớn?
19. Một alert queue Ready nên kết hợp metric nào để giảm false positives?
20. Khi scrape ba nodes, vì sao không thể cộng mọi metric thành tổng cluster?
21. `rate(counter[5m])` khác với cách đọc gauge `messages_ready` thế nào?
22. Vì sao broker ACK không có nghĩa business DB đã commit?
23. Nên đưa `eventId` vào Prometheus label hay structured logs?
24. Khi queue đã được ACK nhưng DB state không thay đổi, cần kiểm tra lớp nào?
25. Với cluster vừa failover, những tín hiệu nào giúp phân biệt queue thiếu majority với client chưa reconnect?

**Đáp án gợi ý:** (1) TCP connection chứa nhiều AMQP channels; (2) queue members/quorum riêng; (3) usage/watermark/alarm; (4) có, alarm cluster-wide có thể chặn publishing connections; (5) transient flow vs resource alarm blocking; (6) connection churn/reconnect storm; (7) publisher outstanding confirmations; (8) không theo dõi confirms; (9) chưa giao vs đã giao nhưng chưa ACK; (10) polling one-shot không tạo subscription; (11) không; (12) một event route nhiều queues; (13) có; (14) không, không có tải; (15) nhiều in-flight deliveries; (16) aggregate node vs per-object có chọn lọc; (17) cần family filter; (18) overhead/cardinality; (19) oldest message age, ACK rate, consumers, SLO; (20) có metric cluster-wide/replica duplicates; (21) rate counter/s không phải queue snapshot; (22) broker không biết kết quả business; (23) structured logs/traces, không label mỗi ID; (24) application audit/transaction/idempotency; (25) quorum_status và cluster membership so với client reconnect/connection state.

## 29. Ghi nhớ

- Quan sát RabbitMQ theo **node → connection → channel → queue → ứng dụng**, không dùng một con số queue depth để chẩn đoán mọi tình huống.
- **Node**: memory/disk high/low watermarks, alarms, FD/sockets, Erlang processes, inter-node availability.
- **Connection**: user/vhost, blocked/flow/running, bytes và churn. Gauge ổn định có thể che hàng trăm reconnect mỗi phút.
- **Channel**: publisher `messages_unconfirmed` khác hoàn toàn consumer `messages_unacknowledged`; prefetch và channel cache ảnh hưởng in-flight.
- **Queue**: `messages = ready + unacknowledged` trong snapshot; xem consumers, capacity, ingress/ACK/redelivery rate và policies/DLQ.
- **Prometheus**: `/metrics` aggregated mặc định; `/metrics/detailed` theo family/vhost/queue để có per-object metrics mà không gây tải quá mức.
- **Metrics có scope**: scrape từng node, phân biệt node-local với cluster-wide, không cộng các time series trùng lặp.
- **Publisher confirms và consumer ACK không xác nhận business side effect**; bổ sung application metrics, outbox/inbox, tracing, idempotency và DB outcome.
- Alert theo SLO/timestamp/ảnh hưởng dữ liệu; xử lý nguyên nhân trước khi tăng concurrency, đổi watermark hoặc xóa backlog.

## Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): các nhóm metrics, node/queue/connection, HTTP API, CLI, application metrics, monitoring overhead.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): plugin, cổng 15692, endpoint `/metrics`, `/metrics/detailed`, metric families và nhãn.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): blocked publishing connections, alarms cluster-wide và transient flow control.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, churn, cache, metrics, concurrency và resource limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): Ready/Unacked, queue metrics, consumer acknowledgements và prefetch.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity/utilisation, prefetch và consumer lifecycle.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): hai loại ACK độc lập, publisher confirms, returns.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): redelivery, retry, data safety, node/client failures.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): members, leader, majority, queue availability và failover.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, offsets/lag, stream replication, metric semantics.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, `list_queues` và các field.
- [RabbitMQ — rabbitmq-diagnostics Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `status`, `alarms`, `memory_breakdown`, `observer` và cluster checks.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/overview`, `/api/nodes`, `/api/channels` và `/api/queues/{vhost}/{name}`.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): RabbitTemplate, RabbitListener và kết nối Spring AMQP.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator endpoint và Prometheus integration.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer.Sample, histogram/percentiles và giới hạn label cardinality.
