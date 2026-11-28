# Prometheus Plugin, thu thập metrics và dashboard Grafana

## Mục tiêu học tập

Khi RabbitMQ nhận message qua exchange, định tuyến theo binding/routing key đến queue và consumer xử lý rồi ACK, hệ thống cần được quan sát **liên tục**, không chỉ kiểm tra broker còn chạy. Nếu Ready backlog tăng nhưng Unacked bằng 0, có thể consumer chưa start; nếu Unacked gần `prefetch × consumers`, có thể handler đang chậm; nếu message giảm vì TTL/DLX/overflow, queue rỗng chưa chắc đã xử lý thành công.

Bài thuộc chương **Quan sát hệ thống** của module RabbitMQ, tập trung xây dựng pipeline **RabbitMQ Prometheus Plugin → Prometheus → Grafana → cảnh báo**, kết hợp ứng dụng Java/Spring AMQP và quy trình vận hành cụm. Học xong bạn có thể:

1. Bật `rabbitmq_prometheus`, kiểm tra cổng listener và endpoint metrics.
2. Phân biệt `/metrics` (aggregated), `/metrics/per-object` và `/metrics/detailed?family=...`.
3. Cấu hình Prometheus scrape từ **mọi RabbitMQ node**, chọn metric families, interval và labels.
4. Đọc Ready, Unacked, Total, consumer count, publisher metrics, ACK/redelivery rate và node health.
5. Nhập dashboard Grafana chính thức, tạo panel PromQL và biến lọc vhost/queue.
6. Thiết kế cảnh báo theo backlog, availability, consumer health và SLO thay vì chỉ chọn threshold cố định.
7. Bổ sung application metrics bằng Spring Boot Actuator/Micrometer để biết **business processing** đã hoàn tất chưa.
8. Thực hành thử tải, dừng consumer, mô phỏng mất metrics và xử lý sự cố.
9. Quản trị cardinality, bảo mật endpoint, retention và quy trình production.

> **Phạm vi:** RabbitMQ AMQP 0-9-1, classic/quorum queues, Prometheus và Grafana, với cú pháp RabbitMQ 4.x. Tên metric/family có thể thay đổi theo phiên bản; kiểm tra chính endpoint broker đang chạy trước khi áp dụng PromQL. RabbitMQ Streams có metrics offset/retention riêng, không dùng queue depth thay cho stream consumer lag.

## 1. Pipeline quan sát RabbitMQ từ đầu đến cuối

```mermaid
flowchart LR
    P["Publisher<br/>Java/Spring"] -->|"basic.publish"| E{{"Exchange"}}
    E --> Q[("orders.billing.q")]
    Q --> C["Consumer<br/>ACK/NACK"]
    B["rabbitmq_prometheus<br/>trên từng broker node"] -->|"/metrics"| M[("Prometheus TSDB")]
    B -->|"/metrics/detailed"| M
    A["Spring Boot Actuator<br/>Micrometer"] -->|"/actuator/prometheus"| M
    M --> G["Grafana dashboard"]
    M --> R["Alert rules / Alertmanager"]
    R --> O["On-call / runbook"]
    Q -. "queue gauges" .-> B
    C -. "handler latency" .-> A
```

| Nguồn | Nên đo | Không tự chứng minh được |
| --- | --- | --- |
| Broker RabbitMQ | Ready/Unacked/Total, deliver/ack/redeliver, queue consumers, publish/returns, disk/RAM, Raft metrics | Database đã commit, ứng dụng gọi API thành công hay không |
| Ứng dụng Java/Spring Boot | Handler latency, success/failure, inbox duplicate, outbox backlog, dependency latency | Tất cả cluster nodes còn quorum hoặc message đã route đúng nếu app chưa nhận |
| Hạ tầng | CPU, disk volume, packet loss, container restarts, saturation | Consumer đã ACK hay business event có tác động đúng |

**Nguyên tắc:** sử dụng metrics RabbitMQ cho **trạng thái broker**, metrics ứng dụng cho **kết quả nghiệp vụ**, logs/traces để điều tra một event ID cụ thể. Không gắn eventId/messageId vào Prometheus labels.

## 2. Bật RabbitMQ Prometheus Plugin

`rabbitmq_prometheus` là exporter tích hợp trong RabbitMQ, phát HTTP text exposition format. Không cần viết riêng một service Java poll Management API nếu exporter đã cung cấp metrics cần thiết.

| Port mặc định | Chức năng | Đối tượng |
| --- | --- | --- |
| `5672` / `5671` | AMQP / AMQPS (TLS) | Publisher, consumer |
| `15672` | Management UI và HTTP API | Quản trị viên/operator |
| `15692` | Prometheus HTTP metrics | Prometheus scraper trong mạng monitoring |
| `15691` | Prometheus HTTPS metrics (nếu cấu hình) | Scraper TLS |

Trên **mỗi broker node**:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-plugins list -e
rabbitmq-diagnostics -s listeners

# Chỉ truy vấn ở môi trường được cấp quyền.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics | head -n 20
```

Trong container, dùng `docker exec` (hoặc phương án thích hợp trên Kubernetes) để chạy CLI **trong node**. Plugin bật trên node A không bảo đảm đã bật trên B/C. Xem output `rabbitmq-diagnostics -s listeners` để biết cổng thật.

Ví dụ cấu hình `rabbitmq.conf`:

```ini
prometheus.tcp.port = 15692
prometheus.return_per_object_metrics = false
collect_statistics_interval = 10000
```

`prometheus.return_per_object_metrics = false` giữ endpoint mặc định ở dạng aggregated, hạn chế chi phí. `collect_statistics_interval` tính bằng **mili giây**, ở đây 10 giây. Đừng mở `prometheus.tcp.ip = 0.0.0.0` ra mạng công cộng nếu không có network policy/firewall phù hợp.

**Đừng nhầm:** `http://broker:15672/api/overview` thuộc Management API, còn `http://broker:15692/metrics` thuộc plugin Prometheus. Cả hai cũng không thay thế publisher confirms hoặc consumer ACK.

## 3. Chọn endpoint: aggregate hay chi tiết theo queue?

| Endpoint | Trả về | Dùng khi nào? |
| --- | --- | --- |
| `GET /metrics` | **Aggregated metrics** theo mặc định, không phải một series cho mỗi queue | Cluster/node overview, scrape thường xuyên |
| `GET /metrics/per-object` | **Toàn bộ** per-object metrics, có thể rất tốn chi phí | Lab hoặc điều tra có phạm vi hẹp, đã benchmark |
| `GET /metrics/detailed` | Chỉ các `family` và filters được yêu cầu | Queue/exchange panel, alert theo ứng dụng |
| `GET /metrics/memory-breakdown` | Chi tiết memory allocation, có thể tốn CPU | Điều tra RAM, scrape thưa hơn |

### 3.1. Endpoint tổng hợp

```bash
curl http://rabbit1:15692/metrics
```

Để ý `/metrics` mặc định **không cung cấp mọi metric theo tên từng queue**. Bật `prometheus.return_per_object_metrics=true` trên hệ thống có hàng nghìn queue/connection có thể tạo hàng trăm nghìn series, tăng tải cho broker lẫn Prometheus. **Ưu tiên giữ false**.

### 3.2. Endpoint chọn family

```bash
# Ready, Unacked, Total, số consumer theo queue.
curl 'http://rabbit1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Thêm ACK và redelivery counters.
curl 'http://rabbit1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Điểm đặc biệt: `/metrics/detailed` **mặc định không trả metrics** nếu không có `family` phù hợp. Các metric từ endpoint này bắt đầu bằng `rabbitmq_detailed_`, còn endpoint aggregated dùng prefix `rabbitmq_` cho các metric tương ứng.

Lọc ngay trên exporter:

```bash
curl --get \
  --data-urlencode 'family=queue_coarse_metrics' \
  --data-urlencode 'family=queue_consumer_count' \
  --data-urlencode 'vhost=/orders' \
  --data-urlencode 'queue=^orders\.' \
  'http://rabbit1:15692/metrics/detailed'
```

`vhost` có thể xuất hiện nhiều lần; `queue` nhận **một regex**; `family` có thể lặp lại. Lọc tại exporter khác với việc scrape toàn bộ rồi chọn subset bằng Grafana/PromQL: cách sau vẫn phải trả chi phí serialize và lưu mọi series.

### 3.3. Các family nên biết

| Family | Dữ liệu | Chi phí/nhận xét |
| --- | --- | --- |
| `queue_coarse_metrics` | Ready, Unacked, Total | Nhẹ, phù hợp thường xuyên |
| `queue_consumer_count` | Số consumer theo queue | Nhẹ hơn `queue_metrics` đầy đủ |
| `queue_delivery_metrics` | Deliver/get, ACK, redelivery counters | Hữu ích xử lý backlog |
| `exchange_metrics` | Publisher rate, confirms, unroutable returns | Gỡ lỗi định tuyến |
| `node_coarse_metrics` | RAM, disk free, descriptors, sockets | Node health |
| `node_metrics` | Resource limits, uptime và chỉ số node sâu hơn | Giám sát chi tiết |
| `queue_metrics` | Consumer capacity, message bytes, queue memory | Đắt hơn coarse |
| `ra_metrics` | Raft/quorum/stream | Khi dùng quorum queue/cluster |
| `connection_churn_metrics` | Connections/channels opened/closed | Reconnect storms |

Nếu muốn xem `consumer_capacity`, `queue_metrics` phải được yêu cầu; `queue_consumer_count` chỉ đủ cho consumer count. Không copy toàn bộ danh sách family vào scrape production nếu dashboard chưa sử dụng.

## 4. Khởi động một broker lab

Chỉ chạy các lệnh sau trên máy thử nghiệm có Docker; **không động chạm broker production**:

```bash
docker run -d --name rabbitmq-obs-lab \
  -e RABBITMQ_DEFAULT_USER=lab_admin \
  -e RABBITMQ_DEFAULT_PASS=change_this_in_lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -p 127.0.0.1:15692:15692 \
  rabbitmq:4.4-management

# Đợi node khởi động thành công rồi bật plugin:
docker exec rabbitmq-obs-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail http://127.0.0.1:15692/metrics
curl 'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'
```

Khi RabbitMQ container chưa ready, `docker exec`/`curl` có thể thất bại tạm thời; đợi readiness rồi thử lại. Nếu image version không được registry cho phép, thay bằng tag được đội vận hành phê duyệt. Ví dụ `RABBITMQ_DEFAULT_PASS` chỉ là password **lab**, tuyệt đối không dùng cho production.

**Networking:** `127.0.0.1` là loopback trên Docker host. Nếu Prometheus chạy ở **container khác**, `localhost:15692` trong Prometheus container sẽ không trỏ tới RabbitMQ; cần cùng Docker network và dùng DNS alias/container name, hoặc host gateway theo runtime.

Để tạo traffic, dùng publisher Java/Spring AMQP vào queue lab, có consumer `autoAck=false` rồi tạm dừng ACK:

1. Chưa có consumer → Ready tăng.
2. Consumer nhận delivery chưa ACK → Ready giảm, Unacked tăng, Total chưa giảm.
3. Consumer ACK → Unacked và Total giảm, ACK counter tăng.
4. Consumer disconnect khi còn unacked → broker có thể requeue, sau đó redelivery tăng.

Không kỳ vọng mọi gauge cập nhật tức thì vì metrics được lấy theo chu kỳ. Khi hoàn tất lab:

```bash
# Chỉ xóa container riêng đã tạo cho bài học.
docker rm -f rabbitmq-obs-lab
```

## 5. Prometheus scrape mọi RabbitMQ node

RabbitMQ cluster không phải một exporter chung: **mỗi node cung cấp metrics của chính nó**. Với cluster A/B/C, Prometheus phải có **target riêng** cho mỗi node. Đặt một load balancer trả về ngẫu nhiên một node cho cùng một target có thể bỏ sót metrics và tạo số liệu khó diễn giải.

### 5.1. Cấu hình Prometheus YAML mẫu

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: rabbitmq-nodes
    metrics_path: /metrics
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab

  - job_name: rabbitmq-queues
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
        - exchange_metrics
        - node_coarse_metrics
      vhost: ["/orders"]
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab
```

Tên `rabbit1`/`rabbit2`/`rabbit3` chỉ là **DNS ví dụ**. Trên Kubernetes, dùng PodMonitor/ServiceMonitor hoặc service discovery phù hợp nhưng bảo đảm scrape từng pod/node chứ không chỉ một service endpoint bất kỳ. Prometheus tự gắn `job`/`instance`, có thể bổ sung `cluster` và `environment` từ inventory.

**Khoảng lấy mẫu:** RabbitMQ mặc định thường cập nhật `collect_statistics_interval` mỗi 5 giây; tài liệu khuyến nghị production scrape Prometheus **ít nhất 15 giây** và RabbitMQ statistics interval khoảng **10 giây**. Chọn cửa sổ `rate()` dài đủ để có nhiều mẫu (ví dụ 5 phút với scrape 15 giây). Scrape 1 giây không bảo đảm nhìn thấy từng event và có thể gây tải không cần thiết.

Kiểm tra Prometheus **Status → Targets**: tất cả targets của hai jobs phải `UP`. Khi một target hiện `DOWN`, xem DNS/network/firewall, plugin listener, TLS/authentication, exporter CPU và scrape timeout. Cần đo thời gian scrape và số series chứ không chỉ kiểm tra HTTP 200.

### 5.2. Bảo mật metrics endpoint

RabbitMQ hỗ trợ HTTP authentication và TLS:

```ini
# Bật xác thực HTTP nếu hạ tầng giám sát sử dụng cơ chế này.
prometheus.authentication.enabled = true

# HTTPS listener ví dụ; đường dẫn certificate chỉ minh họa.
prometheus.ssl.port = 15691
prometheus.ssl.cacertfile = /etc/rabbitmq/certs/ca.pem
prometheus.ssl.certfile = /etc/rabbitmq/certs/server.pem
prometheus.ssl.keyfile = /etc/rabbitmq/certs/server-key.pem

# Có thể tắt HTTP plaintext theo chính sách:
# prometheus.tcp.listener = none
```

Nếu bật TLS, Prometheus cần `scheme: https` và `tls_config` CA/hostname verification phù hợp; nếu bật authentication, cấu hình `basic_auth` hoặc secret được hỗ trợ. Không lưu password trực tiếp trong Git/Grafana dashboard, không vô hiệu hóa certificate verification để “chữa” lỗi scrape. Giới hạn port 15692/15691 chỉ từ mạng observability tin cậy; hạn chế retention/quyền truy cập vì metrics có thể lộ thông tin tên queue/vhost/nodes.

**Quy tắc quan trọng:** bảo mật metrics khác với AMQP TLS trên 5671 và Management UI auth trên 15672; không giả định bật TLS ở một listener sẽ tự bảo vệ các listener còn lại.

## 6. Metric names và ý nghĩa: chọn đúng gauge/counter

Prometheus sử dụng **metric name + tập labels + timestamp + value** để ghi nhận một mẫu. RabbitMQ cung cấp gauges cho số lượng đang tồn tại và counters cho số sự kiện đã xảy ra. Nhầm loại sẽ khiến biểu đồ khó hiểu và cảnh báo sai.

### 6.1. Ready, Unacked, Total

Khi scrape `/metrics/detailed` với `queue_coarse_metrics`:

| Tên metric chính thức | Loại | Ý nghĩa |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Message đang sẵn sàng giao cho consumer |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Delivery đã giao nhưng broker chưa nhận ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | **Total = Ready + Unacked** |

Những metric này có labels như `vhost` và `queue`, cho phép lọc queue cụ thể. Không nhầm tên `rabbitmq_detailed_queue_messages_unacked` với Management API/CLI `messages_unacknowledged`.

\[
\text{Total}=\text{Ready}+\text{Unacknowledged}
\]

Ví dụ Ready=800, Unacked=200, Total=1.000: chỉ 800 message chưa được giao, còn 200 delivery đang in-flight theo góc nhìn broker. Số Unacked **không chứng minh** 200 transaction đang chạy CPU hay đã commit database.

### 6.2. ACK và redelivery rates

Khi scrape thêm family `queue_delivery_metrics`:

| Tên metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_acked_total` | Tổng số delivery được consumer ACK |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Tổng số delivery được giao lại |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Delivery cần manual acknowledgement |
| `rabbitmq_detailed_queue_messages_delivered_total` | Delivery auto-ack của consumer |
| `rabbitmq_detailed_queue_get_ack_total` | Số lần `basic.get` nhận message với manual ACK |
| `rabbitmq_detailed_queue_get_empty_total` | Số lần `basic.get` không lấy được message |

Hậu tố `_total` trên counter là một dấu hiệu, nhưng hãy kiểm tra metadata `# TYPE ... counter` ngay trong exporter. Counter có thể reset khi node restart; sử dụng `rate()`/`increase()` thay vì trừ hai điểm thiếu kiểm tra reset.

**Một consumer ACK hai lần delivery trùng do redelivery** có thể làm ACK counter tăng 2 trong khi business side effect đúng một lần nhờ idempotency. Vì vậy ACK rate **không phải** unique-event processing rate.

### 6.3. Resource, exchange và Raft metrics

| Family | Metric ví dụ | Câu hỏi |
| --- | --- | --- |
| `queue_consumer_count` | `rabbitmq_detailed_queue_consumers` | Queue còn consumer nào không? |
| `queue_metrics` | `rabbitmq_detailed_queue_consumer_capacity` | Broker có thể lập tức giao message cho consumer thường xuyên không? |
| `queue_metrics` | `rabbitmq_detailed_queue_messages_bytes` | Bao nhiêu byte body đang được giữ? |
| `node_coarse_metrics` | `rabbitmq_detailed_process_resident_memory_bytes` | Node dùng bao nhiêu RAM? |
| `node_coarse_metrics` | `rabbitmq_detailed_disk_space_available_bytes` | Disk free còn bao nhiêu? |
| `node_coarse_metrics` | `rabbitmq_detailed_process_open_fds` | Open file descriptors có tăng cao? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_published_total` | Exchange nhận bao nhiêu publishes? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_confirmed_total` | Có bao nhiêu publishes được confirm tại exchange? |
| `exchange_metrics` | `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Có mandatory publishes không route được? |
| `ra_metrics` | Các metric `rabbitmq_detailed_raft_*` | Raft log/term/commit/elections đang biến động ra sao? |

`consumer_capacity` (trước đây còn được gọi là consumer utilisation) cần diễn giải cùng traffic. Capacity 100% khi queue gần như không có message không tự chứng minh worker xử lý nhanh hay business SLO đạt.

Các metric `node_coarse_metrics` là **node-specific**; không tự dùng `sum` memory usage theo cluster nếu mục tiêu cảnh báo là **một node** sắp vượt ngưỡng. Với quorum queue, xem cả disk/replication/leader, không chỉ Ready backlog.

## 7. PromQL cơ bản cho dashboard queue-level

Giả định đã cấu hình job `rabbitmq-queues`, vhost `/orders` và queue `orders.billing.q`. Những PromQL bên dưới có thể dán vào Prometheus expression browser hoặc panel Grafana **nếu series thực sự được scrape**.

### 7.1. Ready

```promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

### 7.2. Unacknowledged

```promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

### 7.3. Total

```promql
rabbitmq_detailed_queue_messages{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

Trong Grafana, có thể đặt ba queries vào một time series panel **Queue depth**. `Total` đã chứa Ready và Unacked, **không cộng thêm** Total lần nữa.

### 7.4. Active consumers

```promql
rabbitmq_detailed_queue_consumers{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.q"
}
```

Consumer count khác consumer **đang thực sự xử lý**; listener có thể đang idle, chờ database, prefetched nhiều message hoặc là replica standby. Đừng chỉ dùng consumer count làm SLO.

### 7.5. ACK và redelivery rate

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[5m]
)
```

```promql
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[5m]
)
```

`rate` trả kết quả mỗi **giây**. Nếu redelivery tăng, kiểm tra disconnect, NACK requeue, poison loop, leader changes và prefetch. Đừng suy producer nhất định đã gửi trùng.

### 7.6. Backlog tăng hay giảm?

```promql
delta(
  rabbitmq_detailed_queue_messages_ready{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[10m]
)
```

`delta` biểu diễn **biến thiên ròng của gauge** trong cửa sổ 10 phút, không phải tổng số publish. Nếu Ready tăng 1.500 trong 300 giây, tốc độ tăng ròng trung bình khoảng 5 message/s; nhưng publish rate thực tế có thể lớn hơn nhiều, vì consumer vẫn xử lý một phần.

Không dùng `rate()` trực tiếp lên Ready/Unacked/Total như thể chúng là counters monotonic. Khi muốn dự báo thời gian drain backlog, đo **ACK throughput thực** và **queue ingress** trong cùng scope rồi ước lượng:

\[
\text{Thời gian drain}\approx\frac{\text{Ready}}
{\text{Processing capacity}-\text{Incoming rate}}
\]

Chỉ có ý nghĩa nếu năng lực processing lớn hơn incoming và các tốc độ ổn định; cần xem thêm retry, DLQ, TTL, message sizes và app latency.

### 7.7. Exchange publish và returns

```promql
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-queues",
    vhost="/orders",
    exchange="orders.events"
  }[5m]
)
```

```promql
increase(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-queues",
    vhost="/orders",
    exchange="orders.events"
  }[10m]
)
```

Một publish có thể route tới **nhiều queues**; không lấy exchange publish trừ ACK của một queue để kết luận tồn đọng một cách máy móc. Nếu `mandatory=true`, một publish unroutable có thể tạo **basic.return** rồi vẫn được publisher confirm ACK. Cần xử lý returns và confirms riêng.

### 7.8. Scrape UP vs queue healthy

```promql
up{job="rabbitmq-nodes"}
```

`up=1` chứng minh Prometheus vừa lấy metrics thành công, không chứng minh broker có khả năng publish tới quorum queue hoặc consumer đã xử lý nghiệp vụ. Một target có thể **biến mất khỏi service discovery** thay vì còn một series `up=0`; cần thêm inventory/expected-node check.

## 8. Lưu ý cluster: scrape từng node, không đếm hai lần

RabbitMQ Prometheus plugin trả node-specific metrics. Queue leader có thể đổi node trong failover; cùng một queue có thể xuất hiện dưới `instance`/`node` khác nhau theo thời gian. Khi xử lý dữ liệu:

1. Scrape từng RabbitMQ node riêng thay vì qua load balancer random node.
2. Giữ labels `environment`, `cluster`, `node`/`instance` rõ ràng; kiểm tra labels thật ở exporter.
3. Không mặc định `sum by(queue)` mọi metrics: nếu có series trùng đại diện **cùng logical queue** từ nhiều node/replica, phép cộng sẽ đếm sai.
4. Trước khi tạo recording rule tổng hợp, đối chiếu với `rabbitmqctl list_queues` hoặc Management UI ở trạng thái bình thường **và khi leader failover**.
5. Đặt alert riêng nếu thiếu target hoặc queue series bất thường; một series mất hẳn không đồng nghĩa giá trị gauge bằng 0.
6. Giữ history qua node restarts; đánh giá counter reset, relabeling và staleness trong Prometheus.

```promql
# Số RabbitMQ nodes được scrape thành công trong cluster lab.
count(up{job="rabbitmq-nodes"} == 1)
```

Với cluster mong đợi 3 nodes, kết quả cần là 3. Nếu chỉ có 2 target trong Prometheus, có thể một target đã biến mất khỏi discovery và không hề hiện DOWN. Lưu danh sách **expected nodes** ở inventory hoặc hệ thống cấu hình, không suy hoàn toàn từ targets còn lại.

## 9. Grafana: dùng dashboard chính thức và tự xây dashboard dịch vụ

RabbitMQ cung cấp dashboard được duy trì cho **RabbitMQ-Overview**, Erlang memory/runtime, inter-node links và **RabbitMQ-Raft**. Chúng có nhóm panels và conventions hữu ích, nhưng các ngưỡng mặc định không biết SLA từng ứng dụng.

### 9.1. Import RabbitMQ-Overview

1. Vào danh sách chính thức: <https://grafana.com/orgs/rabbitmq/dashboards>.
2. Chọn **RabbitMQ-Overview**, xem mô tả phiên bản/requirements và lấy Dashboard ID hoặc JSON.
3. Trong Grafana, chọn **Dashboards → New → Import** (tên menu tùy bản).
4. Dán Dashboard ID hoặc tải JSON, chọn Prometheus data source.
5. Chọn cluster/instance, xác minh panels có dữ liệu; nếu `No data` hãy kiểm tra metric prefix, jobs, labels và target availability.
6. Import thêm **RabbitMQ-Raft** nếu đang giám sát quorum queues, Streams hoặc Raft internals.
7. Tùy chỉnh thresholds, đơn vị, panel links và SLO; màu xanh mặc định **không** đồng nghĩa mọi event đã được xử lý.

Hướng dẫn và liên kết dashboard JSON chính thức: <https://www.rabbitmq.com/docs/prometheus>.

### 9.2. Cấu hình data source Prometheus

Trong Grafana web UI: **Connections → Data sources → Add data source → Prometheus**, đặt URL `http://prometheus:9090` nếu Grafana và Prometheus có chung Docker network, rồi **Save & test**.

Ví dụ provisioning YAML dành cho một Grafana instance độc lập:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
```

`localhost:9090` bên trong Grafana container chỉ là loopback **Grafana**, không tự trỏ sang Prometheus container. Với môi trường TLS/auth, bổ sung cấu hình đúng và bảo vệ credentials.

### 9.3. Dashboard RabbitMQ cho một queue nghiệp vụ

| Hàng | Panel | Query hoặc nguồn |
| --- | --- | --- |
| **Health** | Stat: Scrape UP từng node | `up` |
| | Stat: Consumer count | `rabbitmq_detailed_queue_consumers` |
| | Stat: Ready / Unacked / Total | Ba queue coarse gauges |
| **Flow** | Time series: Queue depth | Ready, Unacked, Total trong cùng cửa sổ |
| | Time series: ACK/s, Redelivery/s | `rate` trên queue delivery counters |
| | Time series: Publish/Returns | `exchange_metrics` |
| **Resources** | Time series: RAM, disk free | `node_coarse_metrics` |
| | Time series: Raft state | `ra_metrics` nếu cần |
| **Business** | p95/p99 handler latency | Spring Boot/Micrometer |
| | Oldest pending event age | Application outbox metric |
| | DLQ backlog / failure rate | Queue DLQ + app metrics |

Đặt đơn vị: counts = `short`, rates = `ops/s` hoặc messages/s, memory/disk = `bytes`, latency = `seconds`. Biểu đồ time series thường hữu ích hơn một giá trị đơn để phát hiện độ dốc tăng backlog.

### 9.4. Biến lọc theo vhost/queue

Ví dụ Grafana Prometheus variables:

```text
Variable: vhost
Type: Query (Prometheus)
Query: label_values(rabbitmq_detailed_queue_messages_ready, vhost)

Variable: queue
Type: Query (Prometheus)
Query: label_values(
  rabbitmq_detailed_queue_messages_ready{vhost="$vhost"}, queue)
```

Query panel:

```promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost=~"$vhost",
  queue=~"$queue"
}
```

Grafana multi-value variables thường cần `=~`; với value chứa dấu chấm hoặc ký tự regex đặc biệt phải đảm bảo Grafana escape đúng. Nếu dashboard cần chỉ một queue cố định, có thể dùng match `=` để tránh match vô tình.

### 9.5. Dashboard cần giúp người trực hệ thống ra quyết định

Một dashboard chỉ có 20 biểu đồ kỹ thuật vẫn chưa đủ. Nên có:

- **Overview**: node status, disk/memory, publish/ack rates, total backlog theo service.
- **Queue drill-down**: Ready/Unacked/Total, consumers, delivery/ACK/redelivery, TTL/DLX, queue type và leader.
- **Application**: consumer handler latency, retry outcomes, failed event type, business event completion.
- **Alert context**: ngưỡng/tần suất, dashboard link, log query, runbook, owner, scope vhost/queue.

**Không đưa raw message bodies hoặc thông tin nhạy cảm lên Grafana dashboard**. Kết hợp logs/traces với `eventId` khi điều tra nhưng tránh dùng ID đó làm Prometheus label; cardinality có thể tăng theo từng message.

## 10. Cảnh báo Prometheus: ưu tiên hành vi và SLO

Ngưỡng `Ready > 1000` cho mọi queue là anti-pattern: queue Analytics throughput lớn có thể bình thường, nhưng Billing chậm 50 message quá 10 phút đã vi phạm SLA. Cảnh báo nên có **độ trễ thời gian** (`for`), kết hợp nhiều tín hiệu và phân biệt severity.

### 10.1. Alert rules YAML minh họa

Các rule dưới đây giả định một **queue quan trọng** và scrape job như mục 5. Thay thresholds bằng baseline/SLO đã được đo của dịch vụ.

```yaml
groups:
  - name: rabbitmq-orders-alerts
    interval: 30s
    rules:
      - alert: RabbitMQNodeMetricsUnavailable
        expr: up{job="rabbitmq-nodes"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không scrape được RabbitMQ node"
          description: "Kiểm tra exporter, network, TLS và node health"

      - alert: RabbitMQBillingReadyBacklog
        expr: |
          rabbitmq_detailed_queue_messages_ready{
            job="rabbitmq-queues",vhost="/orders",
            queue="orders.billing.q"
          } > 1000
        for: 10m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "Billing queue Ready backlog cao kéo dài"
          description: "Xem consumer count, ACK/s, DB latency, DLQ"

      - alert: RabbitMQBillingUnackedHigh
        expr: |
          rabbitmq_detailed_queue_messages_unacked{
            job="rabbitmq-queues",vhost="/orders",
            queue="orders.billing.q"
          } > 80
        for: 5m
        labels:
          severity: warning
          team: billing
        annotations:
          summary: "Billing có nhiều delivery chưa ACK"
          description: "Đối chiếu prefetch, consumers, xử lý DB"

      - alert: RabbitMQBillingConsumersMissing
        expr: |
          (
            rabbitmq_detailed_queue_messages_ready{
              job="rabbitmq-queues",vhost="/orders",
              queue="orders.billing.q"
            } > 0
          )
          and on(job,instance,vhost,queue)
          (
            rabbitmq_detailed_queue_consumers{
              job="rabbitmq-queues",vhost="/orders",
              queue="orders.billing.q"
            } == 0
          )
        for: 3m
        labels:
          severity: critical
          team: billing
        annotations:
          summary: "Billing có backlog nhưng không có consumer"
```

**Lưu ý:** bộ rule trên là **snippet cho file rule được Prometheus load**, không phải toàn bộ `prometheus.yml`. Khi đưa vào production, thêm `rule_files` và kiểm tra syntax/logic bằng công cụ quản lý Prometheus phù hợp. `on(job,instance,vhost,queue)` giả định hai series cùng labels và cùng node ở job này; nếu scrape/aggregation khác, phải điều chỉnh vector matching.

### 10.2. Alert về DLQ hoặc redelivery

```promql
# Số message chưa xử lý trên DLQ, tùy SLO mà chọn ngưỡng.
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-queues",
  vhost="/orders",
  queue="orders.billing.dead.q"
} > 0
```

```promql
# Có ít nhất 100 redeliveries trong 10 phút.
increase(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }[10m]
) > 100
```

Một DLQ được cố ý dùng cho nghiệp vụ có thể có retention nhiều giờ; threshold phải theo quy trình triage, không mặc định mọi DLQ >0 đều critical. Redelivery tăng cũng có thể do deploy rolling restart; kết hợp release/consumer health context.

### 10.3. Queue mất series không tự bằng 0

Nếu `rabbitmq_detailed_queue_messages_ready` **biến mất**, rule `> 1000` không fire vì biểu thức trả vector rỗng. Với queue bắt buộc tồn tại, dùng một rule **absence có scope** kết hợp inventory:

```promql
absent(
  rabbitmq_detailed_queue_messages_ready{
    job="rabbitmq-queues",
    vhost="/orders",
    queue="orders.billing.q"
  }
)
```

Không dùng `absent(...)` làm bằng chứng queue bị xóa: có thể exporter down, scope vhost filter sai, queue leader chuyển node, scrape failed hoặc queue không phát metrics ở node bạn chọn. Alert cần dẫn tới kiểm tra topology, expected queue inventory và targets.

### 10.4. Độ tuổi business event quan trọng hơn depth tuyệt đối

RabbitMQ có thể expose `rabbitmq_detailed_queue_head_message_timestamp` trong family `queue_metrics`, nhưng cách hiểu/khả dụng phụ thuộc queue type/version và nó không phải chuẩn “oldest unprocessed business event” cho mọi workload.

Với hệ thống quan trọng, nên phát `eventId` và `occurredAt` theo schema, lưu timestamp nguồn trong **outbox/inbox**, rồi expose gauge từ ứng dụng:

```text
app_outbox_oldest_pending_age_seconds{service="orders"} 182
app_inbox_oldest_unprocessed_age_seconds{service="billing"} 150
```

Các metric ở đây chỉ là **tên thiết kế minh họa**, không phải RabbitMQ builtin metric. Alert khi oldest age vượt ngưỡng nghiệp vụ giúp tìm lỗi mà Ready gần bằng 0 vẫn không phát hiện được.

## 11. Spring Boot Actuator/Micrometer: đo kết quả xử lý của consumer

RabbitMQ broker không biết một message `OrderCreated` có thật sự tạo được hóa đơn trong database hay không. RabbitMQ nhận ACK chỉ biết **delivery đã được consumer xác nhận**. Một listener có thể:

- ACK sau khi transaction thành công (đúng).
- Bắt lỗi rồi return mà quên báo thất bại, khiến container ACK mặc dù business chưa commit (sai).
- Commit xong nhưng mất ACK do connection lỗi, dẫn tới redelivery và xử lý idempotent.
- NACK vào DLX; Total của queue nguồn giảm nhưng DLQ tăng.

Vì vậy dashboard phải ghép **broker metrics** với **application metrics**.

### 11.1. Maven dependencies

Ví dụ với Spring Boot dùng dependency management chính thức:

```xml
<!-- Spring Boot 3.x / 4.0–4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<!-- Spring Boot 4.2+: thay starter trên bằng
     spring-boot-starter-rabbitmq cho AMQP 0-9-1. -->

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Chọn **một** starter RabbitMQ phù hợp version đang dùng, không copy nguyên các dependency và comment thành hai starter. Để Spring Boot BOM quản lý phiên bản Spring AMQP/Micrometer phù hợp.

### 11.2. Cấu hình metrics ứng dụng

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        billing.rabbitmq.processing: true
```

**Giải thích:** Spring AMQP `acknowledge-mode: auto` thường là **container-managed ACK sau handler thành công**, không phải broker `autoAck=true`. Histogram cho timer tạo `_bucket` để Prometheus tính p95/p99; nếu không bật histogram, series bucket không xuất hiện và `histogram_quantile` không có dữ liệu như ví dụ.

`/actuator/prometheus` là **metrics endpoint của ứng dụng**, khác `:15692/metrics` của RabbitMQ. Cần giới hạn quyền và network, không expose Actuator toàn bộ trên internet.

### 11.3. Code Java ghi nhận thời gian xử lý

```java
package com.example.billing;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedBillingListener {
    private final BillingService service;
    private final MeterRegistry registry;

    public ObservedBillingListener(
            BillingService service, MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    @RabbitListener(queues = "orders.billing.q")
    public void onOrderEvent(String jsonPayload) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            // processOnce() phải commit transaction và xử lý
            // idempotent theo eventId trước khi return.
            service.processOnce(jsonPayload);
            registry.counter(
                    "billing.rabbitmq.processed",
                    "result", "success").increment();
        }
        catch (RuntimeException failure) {
            result = "failure";
            registry.counter(
                    "billing.rabbitmq.processed",
                    "result", "failure").increment();
            // Không swallow exception: để listener container
            // thực hiện retry/reject theo chính sách cấu hình.
            throw failure;
        }
        finally {
            sample.stop(registry.timer(
                    "billing.rabbitmq.processing",
                    "result", result));
        }
    }
}
```

`BillingService` là bean nghiệp vụ do project hiện thực, ví dụ:

```java
package com.example.billing;

public interface BillingService {
    // Transaction + unique eventId/inbox để chống xử lý trùng.
    void processOnce(String jsonPayload);
}
```

**Lưu ý quan trọng:**

1. Metric `success` chỉ ghi sau khi `service.processOnce` trả thành công; nếu transaction được commit sau khi method return trong một cấu trúc khác, cần thay điểm đặt metric.
2. Khi listener throw lỗi và container retry nội bộ, một event có thể làm counter `failure` tăng nhiều lần. Counters phản ánh **attempts**, không mặc định unique business events.
3. Tên label `result` chỉ có hai giá trị `success`/`failure`, cardinality thấp. **Không gắn eventId, orderId, messageId hoặc exception message** vào labels.
4. Việc converter lỗi trước khi gọi listener method sẽ **không được đếm** trong code này; phải theo dõi container error handler/observation hoặc instrument đúng chỗ.
5. Spring AMQP có cơ chế Micrometer/Observation tùy version và cấu hình; tránh bật đồng thời nhiều instrumentation tạo duplicate metrics mà dashboard tưởng là hai sự kiện độc lập.
6. Số `success` không chứng minh ACK tới broker: nếu connection lỗi sau commit, broker có thể redeliver. Hãy kiểm tra idempotency và `redelivery`.

### 11.4. PromQL xử lý p95/p99

Nếu app `/actuator/prometheus` có histogram buckets với tên phù hợp:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      billing_rabbitmq_processing_seconds_bucket{
        result="success"
      }[5m]
    )
  )
)
```

Metric bucket name và labels thực tế cần xem trực tiếp từ `/actuator/prometheus`. Histogram quantile là **ước lượng** dựa trên buckets; nếu cần tính p99 riêng theo service/queue, giữ labels ổn định trong `sum by(le,service,queue)`. Không gộp histogram của workflows khác SLA chỉ để có một số đẹp.

### 11.5. Scrape ứng dụng và broker là hai jobs khác nhau

```yaml
scrape_configs:
  - job_name: spring-billing
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - billing1:8080
          - billing2:8080
```

Đây là **snippet bổ sung** vào `scrape_configs`, không thay thế jobs RabbitMQ ở mục 5. Với container/Kubernetes, dùng hostname thực sự resolve được từ Prometheus. Hệ thống cần secrets/auth nếu Actuator không phải anonymous endpoint trên mạng monitoring.

## 12. Cảnh báo theo từng lớp và mối liên hệ nguyên nhân

Một số tổ hợp metrics rất hữu ích:

| Ready | Unacked | ACK rate | Consumers | Giả thuyết đầu tiên |
| --- | --- | --- | --- | --- |
| Tăng | Gần 0 | 0 | 0 | Consumer chưa start, sai vhost/queue, ACL hoặc deployment |
| Tăng | Gần `prefetch × consumers` | Thấp | Lớn hơn 0 | Handler/DB/API chậm, consumer giữ in-flight |
| Thấp | Cao | 0 hoặc thấp | Lớn hơn 0 | Manual ACK bị quên, thread stuck, connection chưa phát hiện lỗi |
| Giảm | Giảm | Cao | Lớn hơn 0 | Queue đang drain; xác minh business success |
| Giảm rất nhanh | Không đổi | 0 | Bất kỳ | TTL expire, max-length drop, DLX hoặc purge |
| 0 | 0 | 0 | Lớn hơn 0 | Có thể queue khỏe **hoặc** publisher không route được |

Điểm đặc biệt: **message count giảm không chứng minh hệ thống xử lý thành công**. Ví dụ cấu hình `overflow=drop-head` có thể khiến Ready giảm, trong khi ACK rate bằng 0 và business events bị loại. Luôn đối chiếu TTL/DLX/overflow, publisher returns, outbox và inbox.

### 12.1. Prioritise signals cho production

- **Availability:** `up` cho mỗi node, consumer count, publisher connect/confirm, quorum queue leader/majority, disk/memory alarms.
- **Queue lag:** Ready/Total trends, oldest pending age, backlog drain time, consumer capacity và message bytes.
- **Data safety:** NACK, returns, DLQ backlog, redeliver rate, outbox UNKNOWN, inbox idempotency.
- **Business SLO:** age của event chưa xử lý, p95/p99 processing, tỷ lệ side effect thành công.

Một alert tốt phải trả lời **ai xử lý**, **mức nghiêm trọng**, **đường link Grafana**, **các metric đối chiếu** và **runbook**. Tránh gửi paging cho mọi dao động vài giây khi consumer rolling restart.

## 13. Giới hạn cardinality và chi phí monitoring

Mục tiêu của observability là giảm thời gian chẩn đoán, không phải tạo thêm một bottleneck.

### 13.1. Vì sao per-object bùng nổ?

Giả sử bạn scrape:

```text
Queues = 10.000
Metric series trên mỗi queue ≈ 30
Một nhóm labels node/vhost/queue ổn định

Số series thô có thể ≈ 300.000
Chưa tính replicas, channels, connection metrics và labels khác.
```

Con số chỉ minh họa; số series thực tế phụ thuộc family, version và topology. Nếu bật `prometheus.return_per_object_metrics=true` toàn broker, số metrics thu thập tăng theo các objects và có thể làm scrape chậm, CPU serialization cao, Prometheus TSDB nở lớn.

### 13.2. Kế hoạch giảm chi phí

1. Giữ `/metrics` aggregated làm nguồn node overview mặc định.
2. Chỉ bật `/metrics/detailed` với `queue_coarse_metrics`, `queue_consumer_count` và `queue_delivery_metrics` cho queue quan trọng.
3. Lọc `vhost` và `queue` ngay ở endpoint khi cần, không chỉ lọc sau scrape.
4. Không scrape `/metrics/per-object` rộng toàn bộ cluster chỉ để vẽ hai panels.
5. Scrape `/metrics/memory-breakdown` thưa và chỉ khi có use case cụ thể.
6. Dùng metric labels **ổn định**; không thêm identifiers per message.
7. Kiểm tra `scrape_samples_scraped`, `scrape_duration_seconds`, Prometheus `prometheus_tsdb_head_series` và cardinality theo job.
8. Thiết lập data retention phù hợp chi phí/quy định, dùng recording rules cho aggregations thường xuyên đã kiểm chứng.
9. Nếu cần monitoring nhiều clusters, chuẩn hóa `cluster`, `environment` và discovery; không gộp metric cùng tên khi ngữ nghĩa không tương đồng.

### 13.3. Application metrics: không dùng ID làm label

**Không nên:**

```text
billing_event_duration_seconds{
  orderId="DH-10000291",
  eventId="evt-9ce8d7f4",
  queue="orders.billing.q"
} ...
```

**Nên:**

```text
billing_event_duration_seconds{
  queue="orders.billing.q",
  eventType="order.created.v1",
  outcome="success"
} ...
```

Ngay cả `eventType` phải đến từ một danh sách schema được cho phép, không lấy tùy ý từ producer message. Muốn truy lại một event, dùng structured log/tracing với `eventId` được bảo vệ quyền, không qua Prometheus labels.

## 14. Troubleshooting: Prometheus hoặc Grafana không hiện số liệu

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `curl :15692/metrics` lỗi connection refused | Plugin chưa bật, sai port, listener khác interface | `rabbitmq-plugins list -e`, `rabbitmq-diagnostics -s listeners` |
| HTTP 401/403 | Metrics authentication bật nhưng scraper thiếu/sai quyền | Credential, auth logs, secret mount |
| HTTP TLS handshake error | Dùng HTTP vào HTTPS hoặc CA/hostname không hợp lệ | `scheme`, certificate chain, TLS verification |
| `/metrics` không có tên từng queue | Aggregated endpoint mặc định | Dùng `/metrics/detailed?family=queue_coarse_metrics` |
| `/metrics/detailed` rỗng | Thiếu `family`, sai vhost/queue regex | Thử family đơn giản, bỏ filter tạm ở lab |
| Grafana `No data` nhưng curl có metrics | Data source URL sai, job/label/metric name không đúng | Prometheus Targets/Explore, Grafana variable |
| Không thấy ACK/redelivery counters | Chỉ scrape `queue_coarse_metrics` | Bổ sung `queue_delivery_metrics` |
| Không thấy consumer capacity | Chưa lấy `queue_metrics` | Bổ sung có chủ đích, đo chi phí |
| Một số queue không còn series | Queue/node leader đổi, filter vhost sai, node down | Scrape mọi nodes, xem queue inventory |
| Dashboard chỉ có một broker node | Scrape qua LB thay vì từng node | Tạo targets riêng cho mỗi node/pod |
| Series stale hoặc có nhiều mẫu giống nhau | Stats update interval và scrape interval khác | `collect_statistics_interval`, timestamps |
| Metrics trả chậm khi số queue lớn | Per-object quá nhiều hoặc scrape quá dày | Chuyển sang aggregated + detailed families |
| `up=1` nhưng publish không hoàn tất | Broker có socket nhưng queue mất leader/quorum, disk alarm | Quorum/Raft, broker logs, confirms |
| Alert không fire khi queue biến mất | Rule so sánh threshold nhận vector rỗng | `absent` + expected queue inventory |

### Quy trình điều tra panel No data

1. Gọi trực tiếp endpoint từ **máy Prometheus** để xác nhận mạng và body có metric mong muốn.
2. Trong Prometheus `Status → Targets` kiểm tra target, scrape duration, scrape error và timestamp.
3. Query chỉ **metric name**, sau đó thêm `job`, `vhost` và `queue` từng bước để tìm label lệch.
4. Trong Grafana, kiểm tra data source URL, time range, dashboard variables và panel transformations.
5. Xem queue ownership/leader, labels `instance`/`node` khi cluster failover.
6. Đối chiếu metric family/label thực sự với docs **đúng version RabbitMQ**; không tự đổi tên bằng suy đoán.

Không “sửa” No data bằng cách tắt TLS hoặc bật `return_per_object_metrics=true` toàn cluster khi chưa đánh giá hậu quả.

## 15. Runbook: từ cảnh báo đến backlog được xử lý

**A — Xác minh tình trạng và tác động:**

1. Xác nhận `environment/cluster/vhost/queue`, ownership và thời điểm alert bắt đầu.
2. Kiểm tra RabbitMQ targets có `up=1` và đủ số node kỳ vọng không; thiếu metrics không nghĩa queue bằng 0.
3. Đọc Ready, Unacked, Total cùng timeline 5–30 phút và kiểm tra queue type/leader.
4. So sánh consumer count, ACK/s, redelivery/s, producer confirms/returns, oldest age và processing p95/p99.
5. Kiểm tra node disk/memory alarms, lỗi mạng/quorum và app DB/API latency.

**B — Phân loại nguyên nhân:**

| Tổ hợp tín hiệu | Giả thuyết ưu tiên | Hành động thận trọng |
| --- | --- | --- |
| Ready↑, consumers=0 | Listener không chạy, sai queue/vhost/ACL | Sửa startup và connection |
| Ready↑, Unacked≈prefetch limit | Handler/API/DB chậm | Sửa bottleneck, scale có giới hạn |
| Ready≈0, Unacked↑, ACK/s≈0 | ACK quên, consumer kẹt, connection chưa phát hiện lỗi | Kiểm tra handler, manual ACK, network |
| Redelivery/s↑ | NACK requeue, crash, retries, failover | Chặn hot loop, backoff, idempotency |
| Returns↑ | Exchange/binding/routing key sai | Sửa topology, giữ outbox event |
| Total↓, ACK/s≈0 | TTL, drop-head, NACK false, DLX hoặc purge | Đối soát DLQ/event IDs, kiểm tra mất dữ liệu |
| Exporter UP nhưng queue unavailable | Raft leader/majority, resource alarms | Runbook quorum/network, không reset mù |

**C — Xác nhận phục hồi:**

1. Sửa đúng root cause thay vì chỉ tăng prefetch khiến Ready giảm và Unacked tăng.
2. Đo ACK throughput cao hơn queue ingress đủ lâu để backlog drain.
3. Xác minh oldest pending age và application processing latency giảm.
4. Kiểm tra DLQ, outbox UNKNOWN, publisher returns và event IDs trùng.
5. Đối soát source outbox và downstream inbox/DB, không tuyên bố “xử lý xong” chỉ vì Total=0.
6. Lưu postmortem, biểu đồ trước/sau, alert thresholds và quy trình tái phát.

**Không thực hiện:** purge/delete queue, giảm TTL xuống 0, bật drop-head hoặc `force_reset` broker chỉ để biểu đồ đẹp lên. Những thao tác đó có thể mất dữ liệu và phải có quyết định vận hành riêng, không phải cách khắc phục backlog chuẩn.

## 16. Bài thực hành

**Bài 1 — Bật exporter:** dùng `rabbitmq-plugins enable rabbitmq_prometheus` trên broker lab; tìm port 15692 trong `rabbitmq-diagnostics -s listeners` và kiểm tra response `/metrics`.

**Bài 2 — Chọn endpoint:** so sánh `/metrics`, `/metrics/per-object` và `/metrics/detailed` cùng số lượng series/bytes. Giải thích vì sao per-object tốn chi phí hơn aggregated.

**Bài 3 — Ready/Unacked/Total:** gửi 20 messages có publisher confirms vào queue lab, không chạy consumer; bật consumer manual ACK nhận 5 messages nhưng chưa ACK, rồi ACK 3. Đo ba gauge sau mỗi bước.

**Bài 4 — Redelivery:** đóng channel khi còn unacked; quan sát Ready tăng trở lại, Unacked giảm và redelivered counter tăng khi consumer mới nhận.

**Bài 5 — Ba broker targets:** trên cluster lab ba node, kiểm tra `up` cho từng node, không dùng một LB target thay thế. Chặn metrics port của một node trong lab và xem `up=0`.

**Bài 6 — Dashboard:** tạo panels Ready, Unacked, Total, consumers, ACK/s, redelivery/s, memory, disk; thêm variables `vhost`/`queue` và kiểm tra từng filter.

**Bài 7 — Publisher mandatory returns:** gửi một publish có `mandatory=true` và routing key không match binding, xác minh callback return và exchange metric `unroutable_returned_total`. So sánh với publisher confirm.

**Bài 8 — DLQ:** tạo source queue có DLX, NACK requeue=false một delivery. Đo Total nguồn giảm và DLQ Ready tăng. Giải thích vì sao “drain” không có nghĩa business success.

**Bài 9 — Tuning interval:** thay đổi `scrape_interval` từ 15s sang giá trị khác trong lab, đo scrape duration/series và ảnh hưởng khi tính rate trên cửa sổ quá ngắn.

**Bài 10 — Cardinality:** tạo nhiều queue test có giới hạn, so per-object và detailed family response; tránh tạo hàng chục nghìn tài nguyên trên broker dùng chung.

**Bài 11 — Spring Boot:** thêm `MeterRegistry` timer cho listener, bật `/actuator/prometheus`; kiểm tra metric success/failure, p95 sau khi bật histogram.

**Bài 12 — Consumer stop:** dừng listener khi backlog còn Ready; xác minh alert consumers missing sau khoảng `for`, start lại rồi xem ACK/s phục hồi.

**Bài 13 — Missing metrics:** làm target DOWN và sau đó giả lập target biến mất khỏi discovery; giải thích khác biệt `up==0` với không có series `up`.

**Bài 14 — Quorum queue failover:** trong cluster lab 3-node, kiểm tra Raft metrics/leader và labels theo node khi một follower hoặc leader tạm dừng; không lẫn logical queue với từng replica.

**Bài 15 — Thiết kế SLO:** với Billing Ready chỉ 30 nhưng oldest pending age 180 giây, SLA 60 giây, hãy tạo alert theo age và đề xuất runbook. Vì sao một threshold Ready>1.000 lại bỏ sót sự cố?

## 17. Câu hỏi tự kiểm tra

1. `rabbitmq_prometheus` khác Management UI về endpoint, định dạng và mục đích gì?
2. Vì sao mỗi RabbitMQ node nên là một Prometheus target riêng?
3. `/metrics` khác `/metrics/per-object` và `/metrics/detailed` như thế nào?
4. Vì sao `/metrics/detailed` không có `family` thường không đủ dữ liệu?
5. Family nào cung cấp Ready, Unacked, Total theo queue với chi phí tương đối thấp?
6. Tên metric Unacked của Prometheus detailed có phải `messages_unacknowledged` không?
7. `rate()` phù hợp hơn với ACK counter hay Ready gauge, và tại sao?
8. Vì sao ACK/s không phải số unique business events thành công mỗi giây?
9. `up=1` có chứng minh quorum queue còn leader và xử lý publish thành công không?
10. Nếu queue series mất hẳn, có được kết luận Ready=0 không?
11. Khi nào nên bổ sung `queue_delivery_metrics`, `queue_metrics` và `ra_metrics`?
12. Giá trị `collect_statistics_interval=10000` có đơn vị gì?
13. Một dashboard Grafana có biến `queue`/`vhost` dễ bị lỗi nào khi sử dụng regex?
14. Vì sao không nên gắn `eventId`/`orderId` làm labels Prometheus?
15. Vì sao cần ứng dụng Spring Boot/Micrometer dù đã có RabbitMQ ACK metrics?
16. Ready giảm đột ngột nhưng ACK/s gần 0 có thể do những cơ chế nào?
17. Alert chỉ dùng `Ready>1000` có thể bỏ sót tình huống nghiệp vụ nào?
18. Khi consumer bị crash sau DB commit nhưng trước broker ACK, điều gì xảy ra với redelivery và application metrics?
19. Đâu là khác biệt giữa target DOWN và target biến mất khỏi Prometheus service discovery?
20. Khi gặp network partition, vì sao không được chạy reset/delete queue để xử lý alert?

## 18. Checklist production

- [ ] Plugin Prometheus được bật trên **mọi RabbitMQ node** cần quan sát.
- [ ] Kiểm tra ports/listeners thật, không nhầm AMQP, Management API và metrics endpoint.
- [ ] `/metrics` giữ aggregated, `/metrics/detailed` chỉ scrape families cần thiết.
- [ ] Prometheus có targets riêng cho từng node, labels `cluster/environment/instance` rõ ràng.
- [ ] Scrape interval và RabbitMQ statistics interval có kế hoạch, benchmark và SLO phù hợp.
- [ ] Endpoint được giới hạn bằng firewall/network policy, TLS và authentication nếu yêu cầu.
- [ ] Dashboard có Ready, Unacked, Total, consumers, ACK/redelivery rate và publisher returns.
- [ ] Có metric memory/disk alarms và Raft/quorum status nếu dùng quorum queues.
- [ ] Import dashboard RabbitMQ-Overview; tạo queue drill-down và app business panels.
- [ ] PromQL kiểm tra đúng tên metrics, family, vhost, queue và nhãn node/instance.
- [ ] Không `sum` queue replicas một cách vô thức khiến logical queue bị đếm trùng.
- [ ] Cảnh báo dùng `for`, thresholds theo workload, oldest pending age và business SLO.
- [ ] Có kiểm tra **missing series/expected targets**, không coi dữ liệu vắng là 0.
- [ ] Có Spring Boot application metrics cho handler latency, success/failure, outbox/inbox.
- [ ] Metrics labels không chứa eventId/messageId/orderId/payload, bảo đảm cardinality.
- [ ] Test được các failure scenarios: stop consumer, requeue, DLX, unroutable và node scrape lỗi.
- [ ] Runbook và dashboard links có owner/alert route, phục hồi không làm mất message.
- [ ] Sau sự cố, đối soát business event IDs, không kết luận thành công chỉ từ queue depth.

## Tài liệu tham khảo

- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Monitoring: Metrics and Best Practices](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers and Consumer Capacity](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Queue Length Limits and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [Official RabbitMQ Grafana Dashboards](https://grafana.com/orgs/rabbitmq/dashboards)
- [Prometheus — Configuration Reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana — Import Dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/import-dashboards/)
- [Spring Boot — Metrics and Prometheus Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
