# Đo tải, quan sát metrics và điều chỉnh cấu hình theo số liệu

## Mục tiêu của bài thực hành

Sau khi hoàn thành lab này, bạn có thể:

1. Thiết kế một phép thử tải RabbitMQ có **giả thuyết, baseline, biến độc lập, số lần lặp, điều kiện dừng và tiêu chí PASS/FAIL**.
2. Tạo tải **đã giới hạn** bằng RabbitMQ PerfTest; phân biệt **publish attempts**, publisher confirm, deliveries, consumer ACK và số **business events hoàn tất**.
3. Thu thập **queue ready/unacked, publish/deliver/ACK/redelivery rates, consumer count, memory, disk, connection/channel state**, kết hợp số liệu Java/Spring AMQP.
4. Dùng Prometheus/PromQL để phân biệt **publisher bottleneck, consumer bottleneck, network backpressure, quorum replication/disk I/O, retry loop và DB bottleneck**.
5. Điều chỉnh từng tham số một: `prefetch`, `concurrency`, publisher confirm window, batch ACK, message size, số queues, queue type/membership và giới hạn tốc độ.
6. Thực hiện **baseline → giả thuyết → thay đổi → đo lại → so sánh → rollback hoặc giữ cấu hình**, không tuning theo cảm giác.
7. Tính toán throughput bền vững, in-flight budget, backlog growth, drain time, latency P95/P99, error budget và disk headroom.
8. Viết một báo cáo tối ưu hóa có thể tái hiện, nêu rõ **đã đo được gì, chưa đo được gì và trade-off về độ an toàn dữ liệu**.

Đây là bài **Thực hành tổng hợp** thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống bất đồng bộ dựa trên exchange, queue, binding, Java/Spring AMQP, publisher confirms, consumer ACK, retry/DLX, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

> **Bất biến trong toàn bộ lab:** Không lấy tốc độ cao nhờ **tắt publisher confirms**, bật AMQP `autoAck=true`, dùng message transient thay persistent, hoặc thay quorum queue bằng classic queue rồi tuyên bố cùng mức reliability. Đo hiệu năng **với cùng các điều kiện bảo vệ dữ liệu** mà sản phẩm cần.

## 1. Bối cảnh: dịch vụ OrderCreated → Inventory

Giả định pipeline:

~~~mermaid
flowchart LR
    U["Order API"] --> O["Orders DB<br/>+ transactional outbox"]
    O --> P["Outbox publisher<br/>publisher confirms"]
    P --> X{"orders.events.x<br/>direct/topic"}
    X --> Q[("inventory.orders.q<br/>quorum queue")]
    Q --> C["Spring AMQP consumers<br/>prefetch + concurrency"]
    C --> D["Inventory DB<br/>idempotent COMMIT"]
    Q -->|"reject/limit"| L[("inventory.parking.q")]
    P -.-> M["Metrics / traces"]
    Q -.-> M
    C -.-> M
    D -.-> M
~~~

Để làm thử nghiệm an toàn, chia hai lớp:

| Lớp thử | Công cụ | Đo được | **Không** chứng minh |
| --- | --- | --- | --- |
| **Transport baseline** | RabbitMQ PerfTest với queue **lab riêng**, persistent messages, publisher confirms, manual consumer ACK | Broker+client AMQP throughput, queue, broker disk/memory, giao/ACK và độ trễ synthetic | DB transaction, JSON/schema thật, side effects |
| **Application E2E** | Java/Spring AMQP listener + producer synthetic, DB idempotency, Micrometer | Queue → parse → business transaction → ACK, duplicate control, business latency | Hiệu năng mọi business paths nếu workload giả khác production |
| **Reliability/failure** | Fault injection trong staging, quorum failover, bad payload, DB stall | Recovery, backpressure, redelivery và loss/duplicate risk | Không thay được diễn tập disaster recovery đầy đủ |

**Không dùng PerfTest consume trên queue production**: PerfTest consumer sẽ lấy message khỏi queue và ACK chúng mà không thực thi nghiệp vụ Inventory, gây **mất công việc về mặt business**. Luôn dùng vhost/queues riêng hoặc staging được cô lập.

### 1.1. Mục tiêu SLO cho bài lab (mang tính ví dụ)

| Mục tiêu | Ngưỡng lab đề xuất | Vì sao |
| --- | --- | --- |
| Offered load | 200 messages/s steady, 600/s burst ngắn | Tạo baseline có giới hạn |
| Payload | 1 KiB và 32 KiB | Thấy tác động kích thước |
| Queue | Một durable quorum queue ba members trong **cluster staging thật** | Đo replicated work queue |
| Publisher confirm | Bắt buộc bật; max outstanding được khai báo | Không đo publish “fire-and-forget” để so ngang |
| Consumer | Manual ACK sau xử lý thành công | Bảo toàn unacked và redelivery semantics |
| Sustained throughput | `ack/s≥offered/s` ở steady-state khi mục tiêu cần không tăng backlog | Tải ổn định |
| E2E business latency | P95 ≤ 300 ms, P99 ≤ 800 ms (synthetic test DB) | Kiểm tra tail, không chỉ trung bình |
| Redelivery | Gần 0 trong steady-state khỏe, có lý do rõ khi failover | Phát hiện vòng lặp |
| Disk/memory alarm | Không xuất hiện | Không “đạt throughput” nhờ sắp đầy disk |
| Backlog recovery | Có công thức dự toán và hoàn tất trước deadline | Có năng lực phục hồi sau outage |

**Chỉ là mục tiêu thí nghiệm**. Khi áp dụng production, lấy từ business SLO, peak ingestion, kích thước message thật, DB P95/P99 và traffic model. Không mặc định 200 messages/s là an toàn với bất kỳ laptop/cluster nào; nếu cấu hình yếu, bắt đầu 10–50/s rồi nâng theo quan sát.

## 2. Chuẩn bị môi trường có khả năng tái hiện

### 2.1. Mô hình triển khai

Khuyến nghị **hai môi trường**:

1. **Lab một node** để học PerfTest flags, cài Prometheus và quan sát queue metrics. Quorum queue trên một node **không có HA 3 replicas**; **không** ngoại suy throughput/durability từ đây cho production quorum ba nodes.
2. **Staging ba nodes RabbitMQ đã join cluster thực**, mỗi node có disk riêng và topology QQ ba members; dùng để đo replicated throughput, member placement, disk/IO, failover và capacity.

~~~text
Load generator (máy riêng nếu có thể)
   ├── AMQP/AMQPS: 5672/5671  --> RabbitMQ A/B/C
   └── Stats JSON/logs       --> Measurement worksheet

Prometheus / Grafana
   ├── scrape rabbitmq_prometheus:15692 từng broker node
   ├── scrape ứng dụng Spring Actuator metrics
   └── dashboard rates / backlog / disk / CPU / DB / business SLO
~~~

Tách load generator khỏi RabbitMQ nodes nếu muốn đo **capacity của broker**, vì generator có thể chiếm CPU/network cùng máy và tạo bottleneck giả. Khi chạy trên laptop chung, ghi rõ đây là **developer lab**, không phải throughput production.

### 2.2. Khởi chạy RabbitMQ một node bằng Docker (lab tùy chọn)

Ví dụ Docker Compose **chỉ chạy trên máy phát triển, không copy nguyên vào production**:

~~~yaml
# compose.yml – nội dung tham khảo để người học tự tạo ở máy lab.
services:
  rabbitmq-lab:
    image: rabbitmq:4.3-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: bench
      RABBITMQ_DEFAULT_PASS: bench-lab-only
      RABBITMQ_DEFAULT_VHOST: /benchmark
    volumes:
      - rabbitmq-bench-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 15s
      timeout: 10s
      retries: 10

volumes:
  rabbitmq-bench-data:
~~~

~~~bash
# Chạy trên máy LAB có Docker Compose; không dùng credential mẫu ngoài localhost.
docker compose up -d
docker compose exec rabbitmq-lab rabbitmq-plugins enable rabbitmq_prometheus
docker compose exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker compose exec rabbitmq-lab rabbitmqctl list_queues -p /benchmark \
  name type messages_ready messages_unacknowledged consumers

# Kiểm tra Prometheus exporter:
curl -fsS http://127.0.0.1:15692/metrics
~~~

**Giới hạn an toàn:** image tag 4.3 là một ví dụ có thể pin rõ, không khẳng định mới nhất. Kiểm tra image registry và chính sách bảo mật của tổ chức trước khi tải. Bind ports vào `127.0.0.1`, dùng password **chỉ cho lab**, không đưa credentials production vào Compose. Volume có thể chứa message/dữ liệu; không xóa volume khi còn bằng chứng cần giữ.

### 2.3. Preflight trên cluster staging ba nodes

~~~bash
# Chạy trên broker được cấp phép; các lệnh chỉ đọc.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_local_alarms
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p /benchmark \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_connections name user vhost state channels
~~~

Nếu đã có quorum queue đích:

~~~bash
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

**Chỉ thực hiện test replicated queue khi:**

- Cluster có đủ nodes, majority healthy, member placement đã xác minh bằng `quorum_status`.
- Vhost `/benchmark` không dùng chung business messages, không có consumers lạ.
- Disk còn headroom, không có memory/disk alarm.
- Account benchmark có quyền `configure/write/read` trong **vhost lab** đúng phạm vi, hoặc topology được provision sẵn và account runtime chỉ `write/read`.
- Load generator không bị giới hạn CPU/network quá thấp; đồng bộ giờ nếu dùng timestamps cross-host.
- Số queues, producer/consumer instances và message size đã được giới hạn.

**Không đổi queue type in-place**: nếu `bench.orders.qq` đã được tạo kiểu classic, thêm `--quorum-queue` không biến nó thành quorum; có thể gây `PRECONDITION_FAILED`. Dùng tên queue mới hoặc chỉ xóa **queue lab được sở hữu đã xác nhận rỗng** qua change-control.

## 3. Quy tắc thí nghiệm: đo để quyết định, không tuning theo cảm giác

### 3.1. Phân tách các loại throughput

| Đại lượng | Viết tắt | Ý nghĩa |
| --- | --- | --- |
| Producer attempted rate | `λ_attempt` | Client **thử** publish bao nhiêu message/s |
| Broker-confirmed rate | `λ_confirm` | Publisher được broker confirm ACK bao nhiêu message/s |
| Queue ingress rate | `λ_queue` | Bao nhiêu messages thực sự vào queue đích |
| Delivery rate | `μ_deliver` | Bao nhiêu deliveries/s từ queue tới consumers, **gồm redelivery** |
| ACK rate | `μ_ack` | Broker nhận ACK cho bao nhiêu deliveries/s |
| Business goodput | `μ_business` | Bao nhiêu **unique eventId** có durable business commit/s |
| Redelivery rate | `ρ_redeliver` | Bao nhiêu deliveries/s là redelivery |

Ví dụ 1.000 messages/s được publish; 100 message lỗi được requeue năm lần:

~~~text
Unique events accepted        = 1.000
Total deliveries có thể       = 1.500
Redelivery events              =   500
Business completed unique IDs =   900  (100 còn retry/parking)
~~~

Không được kết luận throughput thành công là 1.500/s vì đó là **delivery rate đã khuếch đại bởi retry**.

### 3.2. Công thức backlog và recovery

Trong cửa sổ quan sát ngắn, nếu chỉ có một queue và không tính DLX/TTL/drop:

\[
\Delta B \approx (\lambda_{\mathrm{queue}}-\mu_{\mathrm{ack}})\Delta t
\]

Khi tính **business backlog**, phải theo eventId/terminal outcomes, vì một message đã vào DLQ có thể biến mất khỏi main queue nhưng chưa hoàn tất business.

Thời gian xả tồn đọng khi hệ thống phục hồi:

\[
T_{\mathrm{drain}}\approx
\frac{B_0}{\mu_{\mathrm{business}}-\lambda_{\mathrm{new}}}
\quad\text{khi}\quad
\mu_{\mathrm{business}}>\lambda_{\mathrm{new}}
\]

Ví dụ tồn 60.000 unique events, tốc độ hoàn tất bền vững 800/s và traffic mới 500/s:

~~~text
Net drain = 800 - 500 = 300 unique events/s
Estimated drain time = 60.000/300 = 200 s (3 phút 20 giây)
~~~

Nếu `μ_business≤λ_new`, **backlog không thể giảm bền vững** bằng cấu hình hiện tại; phải tăng consumer/DB capacity hoặc giảm ingress có kiểm soát.

### 3.3. Số in-flight và prefetch budget

Với `N` consumers, prefetch mỗi consumer `P`, số unacked tối đa xấp xỉ:

\[
U_{\max}\approx N\times P
\]

Ví dụ 4 consumers × prefetch 250 → tối đa khoảng **1.000 unacked**. Nếu message body trung bình 32 KiB, chỉ riêng raw payload đang in-flight đã xấp xỉ 31,25 MiB, **chưa** tính Java heap overhead, headers, converter objects, DB tasks và broker storage.

**RabbitMQ `basic.qos` mặc định là per-consumer prefetch** (không phải shared-channel limit). `prefetch=0` là **unlimited**, rủi ro heap nếu ứng dụng xử lý chậm. Global QoS theo channel bị deprecated/disabled by default trong RabbitMQ 4.3; không dùng `basicQos(P,true)` để “tối ưu”.

### 3.4. Đặt giả thuyết có thể kiểm chứng

Không viết “tăng prefetch chắc chắn nhanh hơn”. Một giả thuyết có ích là:

> Ở workload 1 KiB, publisher confirms bật và DB vẫn còn CPU headroom, tăng consumer prefetch từ 20 → 100 sẽ làm `μ_business` tăng ít nhất 10% mà P99 business latency tăng không quá 15% và memory vẫn dưới ngưỡng.

Điều kiện thay đổi hợp lệ:

- Chỉ **một biến độc lập** đổi giữa các runs A/B.
- Giữ nguyên queue type, node count, publisher confirms, ACK mode, payload, ingress rate, DB dataset, topology.
- Chạy một khoảng warm-up, đo steady-state trong cửa sổ xác định; lặp ≥3 lần nếu có thể.
- Tránh GC/JVM JIT, compaction, disk cache, node recovery và network background traffic không đồng nhất.
- Dùng median/variance của các runs, không chọn “run đẹp nhất”.
- Nếu thay đổi làm **mất dữ liệu/reliability**, đánh giá FAIL dù throughput tăng.

## 4. PerfTest: tạo tải RabbitMQ có giới hạn

 RabbitMQ cung cấp công cụ **PerfTest** độc lập: [RabbitMQ PerfTest documentation](https://perftest.rabbitmq.com/). Tải JAR theo hướng dẫn từ dự án và kiểm tra version/help:

~~~bash
java -version
java -jar perf-test.jar --help
~~~

Không chạy generator vô hạn trên cluster chia sẻ. Khi dùng ví dụ dưới, cần:

~~~bash
# URI này CHỈ dành cho vhost lab. Trong CI/prod, nạp qua secret manager.
export BENCH_URI='amqp://bench:bench-lab-only@127.0.0.1:5672/%2Fbenchmark'
~~~

Trong production/staging bảo mật, ưu tiên `amqps://`, CA trust/hostname verification và **không in URI chứa secret vào CI logs**. `/benchmark` trong AMQP URI cần percent-encoding (`%2Fbenchmark`). Nếu user/vhost khác, thay đúng ở cả client lẫn broker.

### 4.1. Baseline có một producer, hai consumers

~~~bash
java -jar perf-test.jar \
  --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  --producers 1 --consumers 2 \
  --flag persistent \
  --size 1024 \
  --qos 50 \
  --confirm 100 \
  --rate 200 \
  -z 120 \
  --id "baseline-qq-p50-c2"
~~~

**Giải thích flags** (đối chiếu với `--help` của đúng PerfTest JAR):

| Flag | Ý nghĩa |
| --- | --- |
| `--quorum-queue` | Tạo queue quorum mới, durable/non-auto-delete; phải đặt tên queue |
| `--queue bench.orders.qq` | Tên queue lab, tránh server-generated name trên QQ |
| `--producers 1` | Một producer, giới hạn nguồn cạnh tranh |
| `--consumers 2` | Hai consumer benchmark |
| `--flag persistent` | Durable/persistent message publish; không đo transient để thay thế |
| `--size 1024` | Payload synthetic 1.024 bytes |
| `--qos 50` | Prefetch mỗi consumer 50 |
| `--confirm 100` | Publisher confirmations bật, tối đa khoảng 100 outstanding publishes |
| `--rate 200` | Giới hạn tốc độ publisher khoảng 200 message/s cho một producer |
| `-z 120` | Dừng run sau 120 giây |
| `--id` | Gắn nhãn để phân biệt logs/output từng run |

**Lưu ý phiên bản PerfTest:** một số releases dùng short flags `-x`, `-y`, `-q`, `-c`, `-z` hoặc `-f`. Luôn kiểm tra `--help` trước khi chạy. `--rate` áp vào producer theo semantics PerfTest; để dễ tính offered load tổng, lab cố định **một producer** trong các run so sánh. `--consumer-rate` nếu sử dụng áp theo **từng consumer**, không phải toàn nhóm.

Không thêm `--auto-ack`/`-a` vào baseline. Đó là protocol auto acknowledgement và sẽ làm phép đo giảm độ tin cậy. PerfTest baseline chỉ giả lập ACK từ consumer của tool, **không thực thi database business transaction**.

### 4.2. Không nhầm quorum một node với quorum ba nodes

Với Compose một node, có thể chạy một quorum queue duy nhất để học commands; khi đưa lên staging ba nodes:

~~~bash
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

Yêu cầu ba members **thực tế** nếu kết luận benchmark dành cho quorum ba replicas. Quorum throughput phụ thuộc node placement, số replicas, disk IOPS, leader locality, network và RabbitMQ release. Không gộp một-node và ba-node results vào cùng cột A/B như thể chỉ có prefetch thay đổi.

### 4.3. Khoanh phạm vi: không để queue lab ăn business events

PerfTest có khả năng tạo queues, tự định tuyến test messages và tiêu thụ chúng. **Không trỏ `--queue` vào queue production**, kể cả “chỉ muốn xem ACK rate”. Nếu target queue đã tồn tại với type/arguments khác, broker có thể trả `PRECONDITION_FAILED` và đóng channel; kiểm tra queue metadata, không tự xóa queue đang chứa messages.

## 5. Bật và thu thập metrics đúng nguồn

### 5.1. RabbitMQ Prometheus endpoints

Plugin `rabbitmq_prometheus` thường phục vụ port `15692`. Có các endpoints khác nhau:

| Endpoint | Đặc điểm | Nên dùng khi nào |
| --- | --- | --- |
| `/metrics` | Aggregated/basic endpoint, ít label queues | Tổng quan node/cluster và alerts rẻ |
| `/metrics/detailed` | Lọc theo `family`, `vhost` và `queue` regex; prefix `rabbitmq_detailed_*` | Đo riêng queue/experiment |
| `/metrics/per-object` | Nhiều per-object metrics, chi phí lớn khi nhiều resources | Chỉ dùng nếu thực sự cần và đã kiểm tra overhead |

Ví dụ:

~~~bash
# Metrics hẹp cho vhost lab, chỉ những family cần thiết:
curl -G --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed" \
  --data-urlencode "family=queue_coarse_metrics" \
  --data-urlencode "family=queue_delivery_metrics" \
  --data-urlencode "family=queue_consumer_count" \
  --data-urlencode "vhost=/benchmark" \
  --data-urlencode "queue=^bench\.orders\.qq$"

# Node resource metrics (không cần queue regex):
curl -G --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed" \
  --data-urlencode "family=node_coarse_metrics" \
  --data-urlencode "family=node_metrics" \
  --data-urlencode "family=node_persister_metrics"
~~~

**Lưu ý:** những tham số `family` lặp lại là chủ đích để yêu cầu nhiều metric families; query param `queue` là **regular expression**, không phải substring. `/metrics/detailed` chỉ trả các families được yêu cầu: nếu không scrape `queue_delivery_metrics`, query ACK/redelivery ở Prometheus sẽ rỗng dù broker vẫn phục vụ bình thường.

Các metric names bên dưới được ghi theo RabbitMQ Prometheus detailed endpoint trong tài liệu hiện hành. **Trước khi áp dashboard vào một broker version khác**, xác minh tên và labels thật từ endpoint; đừng hardcode metric không tồn tại rồi suy rằng giá trị bằng 0.

### 5.2. Prometheus scrape config (minh họa)

~~~yaml
# prometheus.yml – ví dụ local, phải tích hợp vào Prometheus hiện có.
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: rabbitmq-benchmark-queue
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
        - queue_consumer_count
      vhost:
        - /benchmark
      queue:
        - "^bench\\.orders\\.qq$"
    static_configs:
      - targets: ["127.0.0.1:15692"]
        labels:
          environment: lab
          cluster: rabbitmq-local

  - job_name: rabbitmq-benchmark-node
    metrics_path: /metrics/detailed
    params:
      family:
        - node_coarse_metrics
        - node_metrics
        - node_persister_metrics
    static_configs:
      - targets: ["127.0.0.1:15692"]
        labels:
          environment: lab
          cluster: rabbitmq-local
~~~

Khi Prometheus chạy trong container, `127.0.0.1` trỏ về **container Prometheus** chứ không phải container RabbitMQ; cần dùng DNS/service name phù hợp trên Docker network. Với staging ba nodes, scrape exporter từng node và gắn `cluster`/`instance` rõ ràng. Không coi việc cộng ba bản scrape của cùng **cluster-wide metric** là đúng; tìm hiểu metric đó node-local hay cluster-wide trước khi dùng `sum`.

Không expose endpoint `15692` ra public Internet; cấu hình network restriction và TLS/authorization theo môi trường. Scrape mỗi 1 giây trên cluster rất lớn có thể tạo overhead; 15–30 giây là điểm khởi đầu tham khảo, thử thêm khi cần độ phân giải cao.

### 5.3. Nhóm metrics bắt buộc

| Metric RabbitMQ | Loại | Cách đọc |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Messages đợi giao tới consumer |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Deliveries đang chờ ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | Ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Gauge | Số consumer registrations |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Deliveries manual-ACK đã gửi |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | ACKed messages; đo bằng `rate` |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redeliveries do broker phát lại |
| `rabbitmq_detailed_process_resident_memory_bytes` | Gauge | Erlang VM resident memory |
| `rabbitmq_detailed_disk_space_available_bytes` | Gauge | Disk free theo broker node |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | Gauge | Disk free alarm threshold |
| `rabbitmq_detailed_io_write_ops_total` | Counter | Disk write operations của node |

Nhóm node metrics ở endpoint `/metrics/detailed` yêu cầu family khác với queue metrics. Nhiều bản Prometheus exporter cũng có aggregated counterparts trên `/metrics`; **không trộn hai định dạng cùng tên giả định**. Nếu scrape failed hoặc metric absent, kết quả là **UNKNOWN**, không tự đặt 0.

### 5.4. PromQL mẫu cho dashboard queue

Backlog Ready:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

Unacked:

~~~promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

ACK rate 1 phút:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-benchmark-queue",
    vhost="/benchmark",
    queue="bench.orders.qq"
  }[1m])
)
~~~

Redelivery rate 1 phút:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-benchmark-queue",
    vhost="/benchmark",
    queue="bench.orders.qq"
  }[1m])
)
~~~

Consumer count:

~~~promql
rabbitmq_detailed_queue_consumers{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
}
~~~

In-flight ratio theo cấu hình `2 consumers × prefetch 50`:

~~~promql
rabbitmq_detailed_queue_messages_unacked{
  job="rabbitmq-benchmark-queue",
  vhost="/benchmark",
  queue="bench.orders.qq"
} / 100
~~~

**Diễn giải:** mẫu ratio chỉ hợp lệ khi thực sự có đúng hai consumers và mỗi consumer prefetch 50, không có consumers khác. Khi tune số consumers/prefetch, thay denominator bằng giá trị của run hoặc metric đo chính xác từng consumer. `unacked≈N×P` lâu dài có thể báo consumers đã đầy credit; không tự suy rằng broker là bottleneck.

### 5.5. Node headroom và disk alarm

~~~promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

~~~promql
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

Điều kiện cần cảnh báo: disk free **tiệm cận threshold**; áp dụng `available_bytes - limit_bytes` theo **từng node**, không tổng ba nodes vì một node có thể hết disk trước các node khác.

~~~promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-benchmark-node"
}
-
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-benchmark-node"
}
~~~

Node write IOPS:

~~~promql
rate(rabbitmq_detailed_io_write_ops_total{
  job="rabbitmq-benchmark-node"
}[1m])
~~~

Nếu IOPS tăng và publisher confirms P99 cũng tăng, đây là **tín hiệu nghi ngờ** disk bottleneck, không phải bằng chứng duy nhất. Đối chiếu thêm OS/iostat/volume metrics, Raft leader/member placement, network, CPU và GC. Một cluster quorum ba nodes có thể bị giới hạn ở node chậm nhất trong write path.

### 5.6. P95/P99: broker metrics chưa đủ

RabbitMQ queue counters **không cung cấp business E2E latency của ứng dụng**. Cần một trong hai cách:

1. PerfTest output/Prometheus exporter cho **synthetic message latency** và publisher confirm latency. Đây là thời gian đo của tool, không gồm business DB transaction.
2. Micrometer timer/histogram ở ứng dụng, đo **event source timestamp → DB commit** khi clocks đồng bộ và kết hợp durable completion ledger.

**Không lấy `rate(delivered_total)` làm latency**, và không gọi P99 của RabbitMQ publish confirm là P99 business completion. Phân biệt latency:

~~~text
Publisher confirm latency = basic.publish → broker confirm
Queue waiting time        = enqueue → consumer delivery
Handler time              = delivery → DB commit
Business E2E              = source event commit → downstream DB commit
~~~

Khi producer và consumer PerfTest chạy khác máy, PerfTest mặc định dùng `System.nanoTime()` **không so sánh được giữa processes/hosts**. Sử dụng `--use-millis` và đồng bộ NTP/chrony nếu muốn tool tính cross-host latency; độ phân giải khi đó chỉ ở mili giây.

## 6. Kịch bản tải A: baseline, steady, burst, soak

### A0 — Warm-up trước khi lấy số

Để tránh nhầm JVM JIT/disk cache và connection setup:

~~~bash
# Warm-up nhỏ 30 giây, không đưa số này vào kết quả A/B.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 100 -z 30 --id "warmup-p50"
~~~

Sau warm-up, xác minh queue đang **không có backlog bất thường**, consumers của PerfTest đã đóng, node disk/memory ổn định. Không bắt đầu run tiếp khi còn message từ run trước (nó có thể làm throughput/latency sai).

### A1 — Steady baseline 200/s

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 200 -z 120 \
  --id "steady-200-p50-c2"
~~~

Trong hai phút, ghi mỗi 15 giây:

- Sent, publisher confirmed ACK/NACK, returned messages (nếu theo dõi tại client).
- Received/ACK/s, ready/unacked, consumers, redeliveries.
- Disk free, node RSS, IO write ops/s, AMQP connection/channels.
- Client CPU/GC, PerfTest consumer latency P95/P99 và confirm latency.

Nếu có alarm, network timeout hoặc data discrepancy, **dừng run**, ghi lý do FAIL và không lấy “tốc độ cuối” làm baseline hợp lệ.

### A2 — Burst 600/s trong thời gian ngắn

~~~bash
# Burst có giới hạn 30 giây, chỉ tăng nếu A1 khỏe.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 \
  -s 1024 --rate 600 -z 30 \
  --id "burst-600-p50-c2"
~~~

**Câu hỏi:** broker/consumers có giữ `ACK rate≈600/s` được không? Nếu không, `ready` tăng bao nhanh, disk/CPU thay đổi ra sao, sau burst bao lâu queue mới drain?

Nếu cần mô phỏng **steady rồi burst rồi hồi về**, PerfTest có `--variable-rate`:

~~~bash
# Tài liệu PerfTest: --variable-rate RATE:DURATION.
# Run đủ lâu để quan sát nhiều giai đoạn theo chu kỳ.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --variable-rate 200:60 \
  --variable-rate 600:30 \
  --variable-rate 200:60 \
  -z 150 --id "step-burst-200-600"
~~~

**Tại sao không chỉ xem trung bình 150 giây?** Một spike 30 giây có thể làm P99 latency vượt SLO, nhưng trung bình cả run che khuất tail. Đánh dấu annotation cho thời điểm burst bắt đầu/kết thúc trên Grafana.

### A3 — Soak 10–30 phút (chỉ trên staging đủ capacity)

~~~bash
# 10 phút ở tải đã được xác minh an toàn; mở rộng sau khi xem disk.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --rate 200 -z 600 --id "soak-200-10min"
~~~

Soak hữu ích để phát hiện:

- Queue backlog drift +1–2/s nhỏ nhưng tích lũy theo giờ.
- GC/JVM heap tăng dần, consumers chậm khi memory pressure.
- Node disk IO/compaction hoặc disk available giảm dù peak ngắn vẫn pass.
- Publisher confirm tail latency tăng theo thời gian.
- Connections/channels tăng nếu client leak, retry/reconnect bất thường.

Không tăng thời gian soak “cho chắc” trên broker chia sẻ khi số liệu disk cho thấy không đủ headroom. **Stop criteria** có giá trị hơn duration cố định.

### A4 — Ghi dữ liệu vào worksheet

| Run ID | Offered /s | Broker-confirmed /s | ACK /s | P95 synthetic (ms) | P99 synthetic (ms) | Ready max | Unacked max | Redeliver /s | Disk min | Kết luận |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| warmup-p50 | 100 | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | **Không tính vào baseline** |
| steady-200-p50-c2 | 200 | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | PASS/FAIL |
| burst-600-p50-c2 | 600 | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | PASS/FAIL |
| soak-200-10min | 200 | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | (đo) | PASS/FAIL |

**Không điền “số đẹp dự đoán” vào cột đo**. Nếu PerfTest không export một chỉ số, ghi `N/A` và dùng broker/ứng dụng metric thay thế; tuyệt đối không giả định 0.

## 7. Kịch bản tải B: thay đổi một tham số, đo lại

Khi A1 đã ổn định và không có anomaly, tiến hành **one-factor-at-a-time**:

### B1 — Tuning consumer prefetch

Giữ `x=1`, `y=2`, payload 1 KiB, confirm window 100, offered rate 200/s, duration 120s. Đổi **chỉ `-q`**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 10 --id "prefetch-10"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 50 --id "prefetch-50"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -c 100 -s 1024 \
  --rate 200 -z 120 -q 200 --id "prefetch-200"
~~~

**Giả thuyết:** tăng `prefetch` từ 10 lên 50 làm consumer ít bị “đói message” do RTT/ACK credit; tăng lên 200 có thể không tăng throughput thêm nhưng tăng unacked/heap/recovery blast radius.

Không chọn run chỉ dựa ACK rate nếu offered 200/s và cả ba đều đã đạt 200/s; khi đó ưu tiên cấu hình có **P99 thấp, unacked hợp lý, khả năng phục hồi tốt và memory ổn**.

### B2 — Tuning concurrency

Giữ `prefetch=50`, confirm 100, payload 1 KiB, offered 200/s. Đổi **chỉ số consumers**:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 1 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-1"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-2"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 4 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "consumers-4"
~~~

Với `y=4`, target in-flight tối đa có thể là 4×50=200, tăng gấp đôi B1. Khi thêm consumers mà queue không còn bottleneck, CPU/DB connection pressure có thể tăng nhưng throughput không đổi. Nếu ứng dụng dùng **Single Active Consumer**, nhiều standby registrations **không** tạo song song processing.

### B3 — Tuning publisher confirm window

Giữ consumer count=2, prefetch=50, payload=1 KiB, offered rate 200/s, chỉ đổi `-c`:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 10 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-10"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-100"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 500 -f persistent -s 1024 \
  --rate 200 -z 120 --id "confirm-500"
~~~

Với confirm window nhỏ và RTT lớn, producer có thể bị giới hạn bởi số outstanding confirms. Tăng window cho phép **pipelining**, nhưng khi mất connection, số publish outcomes `UNKNOWN`/in-flight có thể lớn hơn, làm tăng áp lực outbox/idempotency. Không đo throughput bằng cách **bỏ hẳn confirms**.

### B4 — Tác động của message size

Giữ concurrency/prefetch/confirm, offered 200/s, chỉ đổi `--size`:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent \
  -s 1024 --rate 200 -z 120 --id "payload-1k"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -q 50 -c 100 -f persistent \
  -s 32768 --rate 200 -z 120 --id "payload-32k"
~~~

1 KiB × 200/s ≈ 0,20 MiB/s **body only**; 32 KiB × 200/s ≈ 6,25 MiB/s body only, trước replication/network/headers/WAL overhead. Với QQ ba members, replicated write traffic và disk footprint sẽ cao hơn một queue classic nonreplicated; phải đo từng node.

Nếu payload 32 KiB làm broker/disk kẹt, thử **giữ message nhỏ và đặt large object vào object storage** (nếu business semantics, security và consistency chấp nhận), rồi chỉ gửi reference/id; đừng tự động làm vậy khi event cần snapshot bất biến hoặc object có TTL không đáp ứng retry duration.

### B5 — So sánh A/B đủ công bằng

| Yếu tố | Đảm bảo giữ nguyên khi so B1 | Nếu không giữ nguyên |
| --- | --- | --- |
| RabbitMQ version | Cùng release/config/policies | Optimizations giữa versions có thể chi phối |
| Queue type + members | Cùng quorum 3 members | Classic 1 node và QQ 3 replicas không so trực tiếp |
| Producer confirm | Luôn bật, cùng window | Benchmark sai mức reliability |
| Consumer ACK | Manual ACK | Auto ACK làm số đo dễ hơn nhưng data safety khác |
| Payload | Cùng size/distribution | Disk/CPU/network throughput đổi |
| Offered rate | Cùng tổng rate | ACK/s bằng offered khi chưa saturate |
| App/DB dataset | Cùng synthetic state/baseline | Unique constraints/cache ảnh hưởng latency |
| Thời gian đo | Cùng warm-up/steady duration | Đo lúc broker còn backlog/GC |
| Cluster health | Không alarm/leader changes ngoài kế hoạch | Không xác định biến gây khác biệt |

**Đổi nhiều biến một lúc không thể biết tham số nào giúp ích.** Sau one-factor experiments có thể thử **matrix nhỏ** (prefetch × concurrency) để đánh giá interactions, nhưng phải ghi từng kết hợp và số lần lặp.

## 8. Ứng dụng Spring AMQP: đo business E2E thay vì chỉ đo broker

PerfTest là bước đo **AMQP path thuần**, giúp cô lập broker/network. Bước này thêm một ứng dụng **synthetic Inventory** để biết prefetch/concurrency có thực sự cải thiện **DB commit throughput** hay chỉ khiến unacked tăng.

### 8.1. Hợp đồng lab và dependencies

Tạo ứng dụng Spring Boot với Java 17+, RabbitMQ AMQP **0-9-1** (`RabbitTemplate`/`@RabbitListener`), Spring JDBC, PostgreSQL, Spring Actuator và Micrometer Prometheus registry.

**Quan trọng khi chọn starter:** Trong Spring Boot **4.1+**, AMQP 0-9-1 dùng `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` theo Spring Boot 4.1+ là generic AMQP **1.0**, không phù hợp với các `RabbitTemplate`/`@RabbitListener` AMQP 0-9-1 trong bài. Spring Boot 3.x/4.0 có naming khác, kiểm tra [Spring Boot AMQP reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) theo version được pin.

Ví dụ Maven dependencies cho dự án Boot 4.1+ đã có BOM/parent:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Không tự gán version Spring AMQP khác với BOM nếu dự án đã dùng Spring Boot BOM. Khi chạy Boot 3.x, dùng starter tương ứng của nhánh đó; **không** copy một starter/namespace chưa tương thích rồi suy rằng broker lỗi.

### 8.2. Topology dành riêng cho bài thực hành

~~~mermaid
flowchart LR
    P["Synthetic publisher"] --> X{"bench.orders.x"}
    X --> Q[("bench.orders.app.qq<br/>quorum")]
    Q --> C["@RabbitListener"]
    C --> DB["PostgreSQL<br/>idempotent commit"]
    Q -->|invalid/exhausted| PX{"bench.parking.x"}
    PX --> PQ[("bench.orders.parking.q")]
~~~

Trong project Spring, topology được provision **trước** bằng IaC hoặc một bean `Declarables` dành riêng cho lab:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BenchmarkTopology {
    @Bean
    Declarables benchmarkResources() {
        DirectExchange source = new DirectExchange(
            "bench.orders.x", true, false);
        DirectExchange parking = new DirectExchange(
            "bench.parking.x", true, false);

        Queue work = QueueBuilder
            .durable("bench.orders.app.qq")
            .withArgument("x-queue-type", "quorum")
            .withArgument(
                "x-dead-letter-exchange", "bench.parking.x")
            .withArgument(
                "x-dead-letter-routing-key", "parked")
            .build();

        Queue parkingQueue = QueueBuilder
            .durable("bench.orders.parking.q")
            .withArgument("x-queue-type", "quorum")
            .build();

        return new Declarables(
            source, parking, work, parkingQueue,
            BindingBuilder.bind(work).to(source)
                .with("order.created"),
            BindingBuilder.bind(parkingQueue).to(parking)
                .with("parked"));
    }
}
~~~

**Ràng buộc:** với một node Docker, queue quorum chỉ có một member. Trong staging ba nodes, kiểm tra `quorum_status` và replication/membership thật. Nếu runtime identity không có quyền `configure`, **không bật auto declaration bằng admin credentials** chỉ để code chạy; dùng IaC để tạo tài nguyên và application account chỉ có read/write đúng phạm vi. Không chạy bean này trên vhost production có cùng tên queue khác type.

### 8.3. PostgreSQL synthetic business ledger

~~~sql
CREATE TABLE IF NOT EXISTS lab_received_events (
    event_id VARCHAR(64) PRIMARY KEY,
    payload_hash VARCHAR(64) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lab_applied_orders (
    event_id VARCHAR(64) PRIMARY KEY
        REFERENCES lab_received_events(event_id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Sự kiện synthetic có định dạng văn bản đơn giản `eventId|occurredAtEpochMillis|sku|quantity`, ví dụ:

~~~text
e5dcbe0e-aad4-4e6e-b65e-b69ceff220ff|1795851000000|SKU-LAB|1
~~~

Định dạng này dễ nhìn/đo và **không phải** schema JSON/Protobuf production. Nếu muốn kết luận về serializer/converter thật, thay bằng message schema thực cùng compression, headers, validation và payload size distribution.

### 8.4. Parsing và xác minh input

~~~java
import java.nio.charset.StandardCharsets;

public record LabOrder(
        String eventId,
        long occurredAtEpochMillis,
        String sku,
        int quantity) {

    public static LabOrder parse(byte[] body) {
        String raw = new String(
            body, StandardCharsets.UTF_8);
        String[] tokens = raw.split("\\|", -1);
        if (tokens.length != 4) {
            throw new IllegalArgumentException(
                "Invalid lab event shape");
        }

        String id = tokens[0].trim();
        String sku = tokens[2].trim();
        long at = Long.parseLong(tokens[1]);
        int qty = Integer.parseInt(tokens[3]);
        if (id.isEmpty() || sku.isEmpty()
                || at <= 0 || qty <= 0) {
            throw new IllegalArgumentException(
                "Invalid lab event values");
        }
        return new LabOrder(id, at, sku, qty);
    }
}
~~~

### 8.5. Service transaction và idempotency

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LabOrderService {
    private final JdbcTemplate jdbc;

    public LabOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(LabOrder order, byte[] payload)
            throws Exception {
        String hash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(payload));

        int inserted = jdbc.update("""
            INSERT INTO lab_received_events(event_id, payload_hash)
            VALUES (?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """, order.eventId(), hash);

        if (inserted == 0) {
            String prior = jdbc.queryForObject("""
                SELECT payload_hash FROM lab_received_events
                WHERE event_id = ?
                """, String.class, order.eventId());
            if (!hash.equals(prior)) {
                throw new IllegalStateException(
                    "Same eventId with different payload");
            }
            return false; // Trùng ID, không áp dụng effect nữa.
        }

        jdbc.update("""
            INSERT INTO lab_applied_orders(
                event_id, sku, quantity)
            VALUES (?, ?, ?)
            """,
            order.eventId(), order.sku(), order.quantity());
        return true; // DB COMMIT tại transaction proxy boundary.
    }
}
~~~

**Tại sao phải là bean khác listener?** Spring `@Transactional` thường dựa vào proxy; listener gọi service bean sẽ chờ transaction commit khi `applyOnce` trả về. Nếu đặt transaction trong một method tự gọi nội bộ cùng bean, proxy có thể không được kích hoạt. Khi ACK thất lạc, broker redeliver; unique eventId bảo vệ tránh ghi business effect hai lần.

### 8.6. Listener đo durable business completion

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LabOrderListener {
    private final LabOrderService service;
    private final MeterRegistry registry;
    private final Timer e2e;

    public LabOrderListener(
            LabOrderService service,
            MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
        this.e2e = Timer.builder("lab.business.e2e")
            .description("Synthetic publish to DB commit")
            .publishPercentileHistogram()
            .register(registry);
    }

    @RabbitListener(
        queues = "bench.orders.app.qq",
        id = "labOrderConsumer")
    public void receive(Message message) throws Exception {
        LabOrder order;
        try {
            order = LabOrder.parse(message.getBody());
            String declaredId = message
                .getMessageProperties().getMessageId();
            if (!order.eventId().equals(declaredId)) {
                throw new IllegalArgumentException(
                    "messageId != payload eventId");
            }
        } catch (IllegalArgumentException ex) {
            // Work queue phải có DLX/parking đã kiểm tra.
            registry.counter(
                "lab.business.failures", "cause", "schema")
                .increment();
            throw new AmqpRejectAndDontRequeueException(
                "Invalid synthetic event", ex);
        }

        // Service dùng DB transaction; chỉ return khi commit.
        boolean newlyApplied = service.applyOnce(
            order, message.getBody());

        if (!newlyApplied) {
            registry.counter(
                "lab.business.outcome", "result", "duplicate")
                .increment();
            return; // Container AUTO ACK duplicate an toàn.
        }

        registry.counter(
            "lab.business.outcome", "result", "applied")
            .increment();

        long latencyMs =
            System.currentTimeMillis()
                - order.occurredAtEpochMillis();
        if (latencyMs >= 0 && latencyMs <= 3_600_000) {
            e2e.record(Duration.ofMillis(latencyMs));
        } else {
            // Không ép giá trị âm về 0 vì clock skew.
            registry.counter(
                "lab.business.clock_invalid").increment();
        }
    }
}
~~~

**Metric semantics:**

- `lab_business_outcome_total{result="applied"}` đếm **unique DB commits**, không đếm mọi deliveries.
- `...{result="duplicate"}` đếm những lần nhận lại eventId đã commit; nó không phải business effect mới.
- `lab_business_e2e_seconds_bucket` (khi Micrometer Prometheus histogram được bật) là duration **synthetic publisher timestamp → listener sau DB commit**.
- Nếu dùng hai máy, đồng bộ NTP. Nếu timestamp không hợp lệ, đo `clock_invalid`, đừng sửa giá trị âm thành 0 hoặc âm thầm bỏ sample mà không cảnh báo.
- Độ trễ trong ví dụ bao gồm publish → queue waiting → consumer → DB commit, nhưng **không** gồm source Orders DB outbox commit. Nó không thay thế business E2E đầy đủ.
- Spring listener AUTO ACK **sau khi listener return**; ACK không có broker-side consumer confirm. Nếu ACK mất sau commit, có thể redelivery và metric duplicate tăng.

**Giới hạn SQL:** PostgreSQL dùng `ON CONFLICT DO NOTHING`; với database khác phải thay bằng cách atomic claim/dedup tương đương. Không mang schema synthetic này vào bảng payment/order production.

### 8.7. Application config để A/B test

~~~yaml
spring:
  rabbitmq:
    # URI/username/password/SSL lấy từ môi trường hoặc secret store.
    virtual-host: /benchmark
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
~~~

**Trước khi chạy:** xác nhận broker có `bench.parking.x` và `bench.orders.parking.q`; nếu không, `default-requeue-rejected=false` khi lỗi có thể làm message bị drop. Với dependency tạm lỗi, cần bounded retry/delayed retry riêng; không bật hot requeue để benchmark trông có tốc độ lớn.

Để test `prefetch=10,50,200` hoặc `concurrency=1,2,4`, thay **một property**, rollout lại app synthetic, đợi consumer registrations ổn định và so sánh trong cùng cửa sổ tải. **Không** đồng thời đổi Spring auto-recovery, DB connection pool, queue type hoặc số replicas.

### 8.8. Producer synthetic: confirm + returned messages

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class LabOrderPublisher {
    private final RabbitTemplate rabbit;

    public LabOrderPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public String sendOne() throws Exception {
        String eventId = UUID.randomUUID().toString();
        long occurredAtMs = System.currentTimeMillis();
        byte[] body = (
            eventId + "|" + occurredAtMs + "|SKU-LAB|1"
        ).getBytes(StandardCharsets.UTF_8);

        MessageProperties props = new MessageProperties();
        props.setContentType("text/plain");
        props.setMessageId(eventId);
        props.setCorrelationId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        CorrelationData correlation =
            new CorrelationData(eventId);
        rabbit.send(
            "bench.orders.x",
            "order.created",
            new Message(body, props),
            correlation);

        var confirm = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK or not confirmed: "
                    + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Mandatory return: unroutable");
        }
        return eventId;
    }
}
~~~

**Thử một message:** gọi `sendOne()` trong một CommandLineRunner/test được chủ động kích hoạt, ghi eventId, rồi query DB:

~~~sql
SELECT event_id, committed_at, sku, quantity
FROM lab_applied_orders
WHERE event_id = :event_id;
~~~

Nó chỉ được tính là **E2E PASS** khi có đúng một row sau durable commit, publisher confirm ACK, không mandatory return, application/lab SLO đạt và queue/DLQ không có dấu hiệu lỗi. `sendOne()` blocking chờ confirm mỗi message là **một correctness probe**, **không** phải một producer tối ưu throughput. Dùng PerfTest cho broker capacity, và để đo business load cao thì viết generator đa luồng/async có **bounded in-flight confirms** và stable eventId/outbox.

**Cẩn thận:** `CorrelationData` returned message được cập nhật trước future ACK khi cả confirms+returns được bật, nhưng cần kiểm tra đúng Spring AMQP version. Nếu confirm timeout, trạng thái là **UNKNOWN**, không chắc broker chưa nhận; retry cùng eventId và consumer idempotent.

## 9. Query business metrics và PromQL cho E2E

### 9.1. Expose Spring Actuator Prometheus

Đối với app synthetic đã cấu hình Micrometer Prometheus:

~~~bash
# Chỉ từ môi trường nội bộ/lab, không expose actuator public.
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

Prometheus scrape job ví dụ:

~~~yaml
- job_name: inventory-synthetic-app
  metrics_path: /actuator/prometheus
  scrape_interval: 15s
  static_configs:
    - targets: ["127.0.0.1:8080"]
      labels:
        environment: lab
        service: inventory-synthetic
~~~

Nếu Prometheus chạy ở Docker, đổi target thành service DNS/port thật. Cấp quyền truy cập endpoint nội bộ, không xuất actuator management nhạy cảm ra Internet.

### 9.2. Business goodput

~~~promql
sum(
  rate(lab_business_outcome_total{
    result="applied",
    service="inventory-synthetic"
  }[5m])
)
~~~

Duplicate delivery processing rate:

~~~promql
sum(
  rate(lab_business_outcome_total{
    result="duplicate",
    service="inventory-synthetic"
  }[5m])
)
~~~

**Đừng nhầm tên:** `lab.business.outcome` là custom Micrometer counter trong ví dụ; Prometheus thường đổi thành `lab_business_outcome_total`. Kiểm tra tên thực từ `/actuator/prometheus`, nhất là khi đã đặt custom metric naming filter trong ứng dụng.

### 9.3. P95 và P99 business latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_business_e2e_seconds_bucket{
      service="inventory-synthetic"
    }[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(lab_business_e2e_seconds_bucket{
      service="inventory-synthetic"
    }[5m])
  )
)
~~~

**Đơn vị kết quả là giây**, ví dụ `0.25` là 250 ms. Những truy vấn trên chỉ có kết quả khi histogram buckets được xuất và có đủ samples trong 5 phút. Nếu `μ_business` bằng 0 vì consumer đã chết, histogram có thể **im lặng và trông đẹp trước đó**; luôn có **outstanding event age/pending IDs** và no-progress alerts.

### 9.4. Phân biệt Spring Micrometer tự động và custom timers

Spring AMQP hỗ trợ `observationEnabled` cho `RabbitTemplate` và listener containers; khi bật Observation, những Micrometer timers cũ của listener container có thể bị **tắt để tránh đo trùng**. Có thể theo dõi:

- **Spring listener timer/observation**: thời gian gọi listener, useful để đo handler.
- **Custom `lab.business.e2e`**: timestamp producer → sau DB commit, useful để đo end-to-end synthetic.
- **DB driver/pool metrics**: JDBC/Hikari active/idle/pending, transaction latency, lock waits.
- **PerfTest synthetic**: đo broker isolated.

Đừng đặt `messageId`, `correlationId`, SKU hoặc `orderId` vào Prometheus labels; dùng low-cardinality labels như `service`, `queue`, `result`, `error_class` (đã giới hạn), còn event IDs trong traces/DB ledger.

### 9.5. Khi nào kết luận bottleneck là DB?

Dấu hiệu điển hình:

~~~text
Producer confirmations OK (200/s)
Queue ingress ≈ 200/s
Deliveries/s cao
Unacked tiến tới N × prefetch
Business commits chỉ đạt 120/s
DB pool active gần max, wait time tăng
Queue ready tăng ≈ 80/s
~~~

Trong tình huống này, **tăng prefetch từ 50 lên 500** có thể chỉ làm tăng in-flight/unacked và recovery blast radius, không tăng `μ_business`. Điều tra transaction queries, connection pool, locks, indexes, downstream APIs và tối ưu database đúng điểm nghẽn trước khi tăng consumer concurrency.

## 10. Phân tích một bộ kết quả A/B hoàn chỉnh

Toàn bộ số liệu trong phần này là **GIẢ ĐỊNH để luyện ra quyết định**, **không phải benchmark đã chạy** trên cluster nào. Cấu hình giả định: quorum queue ba members, 1 KiB persistent payload, publisher confirms bật, một publisher với offered target 200/s, consumer manual ACK, thời gian đo hai phút sau warm-up, không có node alarms.

### 10.1. Kết quả giả định của thử prefetch

| Run | Prefetch | Consumers | Confirmed/s | ACK/s | Ready growth/s | Max unacked | P99 synthetic | Node RSS peak | Nhận xét |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| P10 | 10 | 2 | 200 | 180 | +20 | 20 | 8.5 s | 1.6 GiB | Thiếu consumer credit; backlog tăng |
| P50 | 50 | 2 | 200 | 199–200 | ≈0 | 73 | 310 ms | 1.7 GiB | Đạt target |
| P200 | 200 | 2 | 200 | 200 | ≈0 | 230 | 520 ms | 2.0 GiB | Không tăng goodput, unacked/RSS lớn |

Giải thích từng bước:

1. `P10` đạt ACK 180/s khi ingress 200/s; sau 120 s, backlog dự kiến thêm khoảng **2.400 messages**. P99 cao do queue waiting, không nên kết luận broker network chậm chỉ từ số P99.
2. `P50` gần đạt throughput offered và không tích lũy backlog; P99 dưới 800 ms theo SLO synthetic ví dụ.
3. `P200` không làm throughput vượt offered limit, nhưng số in-flight và memory tăng đáng kể; nếu crash có nhiều unacked phải redeliver.
4. **Chọn P50 trong ví dụ**, trừ khi có phép thử peak khác chứng minh P200 lợi ích đủ lớn để bù rủi ro.

**Nếu chỉ so ACK/s = 200 ở P50 và P200**, bạn có thể chọn sai vì không nhìn P99/in-flight/disk. Khi offered load thấp hơn capacity, throughput không cho biết “có thể đạt tối đa bao nhiêu”. Muốn tìm saturation knee, làm **step-load có kiểm soát** và xem nơi P99 hoặc backlog bắt đầu mất ổn định.

### 10.2. Kết quả giả định khi tăng consumers

Giữ prefetch=50; kết quả minh họa ứng dụng có DB:

| Consumers | Unique business commits/s | DB pool wait P99 | CPU app peak | P99 E2E | Quyết định |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 145 | 20 ms | 25% | 4.2 s | Không đạt offered load |
| 2 | 195 | 40 ms | 48% | 550 ms | Gần mục tiêu, cần đo thêm |
| 4 | 196 | 280 ms | 85% | 1.3 s | Không cải thiện goodput, tail xấu |

**Giả thuyết hợp lý:** tại 4 consumers, bottleneck đã chuyển sang DB pool/locks. Nếu tăng lên 8 consumers nữa, có thể làm latency/DB errors tệ hơn. Tối ưu SQL/index/pool/DB throughput hoặc điều tiết upstream rồi đo lại, không tăng concurrency mù.

### 10.3. Confirm window với latency broker

Ví dụ giả định một producer, RTT/confirm time đủ lớn:

| Max outstanding confirms | Actual confirmed/s | P99 confirm latency | Memory producer | Kết luận |
| ---: | ---: | ---: | --- | --- |
| 10 | 160 | 45 ms | Thấp | Window giới hạn pipe |
| 100 | 200 | 55 ms | Vừa | Đạt offered target |
| 500 | 200 | 85 ms | Cao hơn | Chưa có lợi ích tại 200/s |

`λ≈window / confirm_latency` là một **giới hạn trực giác** khi chỉ có một producer/channel, không phải định luật đủ để dự đoán throughput của toàn cluster; broker batching và client scheduling làm kết quả thực khác đi.

Nếu window 500 cho hơn 10% throughput ở peak mà P99/heap vẫn trong SLO, có thể chọn nó. Nếu không, 100 có thể tốt hơn vì giảm **số publish chưa xác định outcome khi mất connection**. Mọi kết luận cần dựa vào số đo nhiều lần, không chọn từ ví dụ.

### 10.4. Metric nào là nguyên nhân, metric nào chỉ là hệ quả?

~~~mermaid
flowchart TD
    A{"Observed ACK/business rate<br/>below ingress?"} -->|No| Z["Check P95/P99, disk headroom,<br/>recovery risk; do not overtune"]
    A -->|Yes| B{"Publisher confirmed rate<br/>also below offered?"}
    B -->|Yes| P["Producer/confirm window, returns,<br/>network, broker disk alarms"]
    B -->|No| C{"Queue ready increasing?"}
    C -->|No| U["Check unacked, retry/DLQ,<br/>duplicate deliveries, DB ledger"]
    C -->|Yes| D{"Unacked near prefetch budget?"}
    D -->|Yes| E{"DB/app CPU or pool saturated?"}
    E -->|Yes| F["Optimize handler/DB, cap concurrency"]
    E -->|No| G["Test modest prefetch/concurrency increase"]
    D -->|No| H["Check consumer count, network,<br/>queue availability/leader, blocked connections"]
~~~

**Tránh ngụy nhân quả:** redelivery cao có thể đến từ consumer crash, retry loop hoặc failover; disk write cao có thể do message size/replication; publisher confirm timeout có thể là resource alarm. Muốn xác nhận nguyên nhân, thay đúng một tham số hoặc thiết kế negative control trong staging.

## 11. Tuning consumer: prefetch, concurrency, ACK và batch

### 11.1. Tại sao prefetch là giới hạn in-flight quan trọng?

Consumer manual ACK cần có đủ deliveries để không chờ RTT sau mỗi ACK. Khi prefetch rất nhỏ, pipelining thiếu:

~~~text
Prefetch=1:
  broker -> deliver one
  listener -> process, ACK
  broker -> deliver next

Prefetch=100:
  broker -> deliver up to 100
  listeners/processors -> ACK as work completes
  broker -> refill credit
~~~

Tuy nhiên, prefetch cao cũng làm nhiều deliveries `unacked` bị **requeue hàng loạt** khi consumer/process chết, tăng heap và có thể làm workload không được phân phối công bằng giữa consumers. Queue quorum với nhiều consumers và disk replication có thể hưởng lợi từ prefetch vừa đủ, nhưng không có “giá trị chuẩn” áp cho mọi queue.

### 11.2. Tuning cùng lúc ACK timing và DB transaction là không công bằng

So sánh:

| Chế độ | Ý nghĩa | Có thể dùng để so throughput cùng reliability? |
| --- | --- | --- |
| AMQP protocol `autoAck=true` | Broker coi message xong ngay khi deliver | **Không**, có rủi ro loss khi consumer crash |
| Manual `basicAck` sau DB commit | Consumer xác nhận sau durable effect | **Có**, baseline data-safe |
| Spring `AcknowledgeMode.AUTO` | Container ACK sau listener trả về thành công | **Có**, nếu listener đồng bộ đợi DB commit |
| `basicAck(tag,true)` batch ACK | ACK nhiều deliveries trên cùng channel | Có thể, nhưng tăng batch-loss/redelivery scope |
| `basicNack(tag,false,true)` loop | Requeue lỗi ngay lập tức | **Không** là business success |

Batch ACK có thể giảm protocol frame overhead nhưng làm **nhiều message ở trạng thái unacked lâu hơn** nếu đợi đủ batch; khi channel chết, các messages đã xử lý nhưng chưa ACK có thể redeliver. Nếu dùng transaction DB từng message rồi batch ACK theo 100, durable idempotency là bắt buộc.

### 11.3. Bài thử batch ACK có giới hạn

PerfTest hỗ trợ `--multi-ack-every`, ví dụ:

~~~bash
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -s 1024 \
  -q 200 -c 100 --multi-ack-every 1 \
  --rate 200 -z 120 --id "ack-every-1"

java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -s 1024 \
  -q 200 -c 100 --multi-ack-every 50 \
  --rate 200 -z 120 --id "ack-every-50"
~~~

**Không chạy nếu tool version không hỗ trợ flag**; xác nhận `--help`. Đo ACK rate, unacked/P99, broker IO/CPU và đỏ/ xanh của business invariants. Cảnh báo rằng PerfTest batch ACK **không tự chứng minh app transaction đã commit**, nên một production listener phải được thiết kế riêng trước khi dùng `multiple=true`.

### 11.4. Spring listener tuning chính xác

Ví dụ dùng cấu hình ngoài cho từng run:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false
~~~

Đối với SimpleMessageListenerContainer, `max-concurrency` lớn hơn `concurrency` cho phép scale động theo workload/container config. Để so sánh ổn định **N consumers**, đặt hai số **bằng nhau** trong một run; xác minh thực tế qua `rabbitmq_detailed_queue_consumers`.

Nếu dự án dùng **DirectMessageListenerContainer**, thông số concurrency được quản lý khác (ví dụ consumers-per-queue), không giả định những keys `simple.*` điều khiển nó. Nếu có `@RabbitListener(containerFactory=...)` custom, đo **effective factory** vì file YAML có thể không tác động.

### 11.5. Đừng đổi sang global prefetch

RabbitMQ `basic.qos(P,false)` là per-consumer. Trong RabbitMQ 4.3, global QoS bị deprecated và disabled by default; với quorum queue không dùng global QoS như cơ chế tối ưu. Nếu queue có Single Active Consumer, tăng registrations dự phòng không tăng xử lý song song.

**Kết luận thực hành:** tăng prefetch có lợi khi consumer bị giới hạn bởi credit/RTT; tăng concurrency có lợi khi workload thật có xử lý song song được và DB/CPU còn headroom. Khi đã chạm DB/disk/network, hai tham số này có thể chỉ khuếch đại áp lực.

## 12. Tuning publisher: confirms, mandatory returns và backpressure

### 12.1. Ba loại outcome phải phân biệt

| Outcome | Ý nghĩa | Hành động với outbox |
| --- | --- | --- |
| Confirm ACK và **không có mandatory return** | Broker đã chấp nhận publish/routing theo hợp đồng | Có thể đánh dấu broker accepted; **chưa** là DB destination commit |
| Confirm NACK hoặc mandatory return | Publisher không hoàn thành yêu cầu routing/durability | Giữ event pending, sửa topology/capacity, retry có backoff |
| Timeout/connection lost trước confirm | Outcome **UNKNOWN** | Giữ eventId, đối soát và retry idempotent, không tạo ID mới |

Ngay cả với confirm ACK, transaction bên consumer vẫn có thể fail; nghiệp vụ chỉ hoàn tất khi **destination durable state** được xác nhận.

### 12.2. Confirm window không phải batch commit

PerfTest `--confirm 100` hạn chế số outstanding messages đang chờ broker ACK. Nó không có nghĩa publisher gửi 100 events thành một AMQP transaction, cũng không bảo đảm mọi eventId sau confirm đã được consumer ACK.

Trong ứng dụng Java:

~~~java
// Pseudocode: giữ tối đa N publish chưa confirm.
Semaphore permits = new Semaphore(100);

for (BusinessEvent event : durableOutbox) {
    permits.acquire();
    publishWithCorrelation(event, outcome -> {
        recordOutcome(event.eventId(), outcome);
        permits.release();
    });
}
~~~

Đây là **pseudocode**, không phải chương trình có đủ class/imports. `recordOutcome` phải là logic durable/correctness-aware, callback error paths phải trả permit và failure state đúng, tránh deadlock hay outbox loss. Nếu thấy confirm window bị đầy, đo confirm latency/broker alarms trước khi tăng lên 10.000.

### 12.3. Số producers không đồng nghĩa throughput tuyến tính

Một publisher connection/channel có thể đạt throughput cao; tăng producers từ 1 → 20 đôi khi chỉ tăng:

- TCP connections/channels và context switches.
- Disk quorum leader contention và network saturation.
- Publisher confirms outstanding, memory và unknown outcomes khi failover.
- Scheduler contention trên load generator.

Thử thêm producers **sau** khi chứng minh client là bottleneck, không mặc định “thêm thread = nhanh hơn”. Mỗi Java Client Channel không được dùng publish đồng thời từ nhiều threads một cách thiếu kiểm soát.

### 12.4. Khi broker block publishers

RabbitMQ dùng memory/disk alarms để áp flow control, đôi khi publisher bị `connection.blocked`. Trong cùng một connection vừa publish vừa consume, publisher block có thể ảnh hưởng ACK/drain. Với workload quan trọng, tách producer và consumer connections để tránh deadlock-like pressure; với Spring AMQP, cân nhắc publisher connection strategy theo phiên bản.

~~~text
Symptom:
  publisher confirm latency spikes
  connection blocked event
  disk available near watermark
  ACK rate can drop if producer and consumer share connection

Do NOT:
  lower disk watermark near zero
  disable confirms
  declare queue durable=false

Instead:
  stop increasing load, restore headroom,
  cap ingress, provision disk/IO capacity,
  split producer/consumer connections where justified
~~~

## 13. Tuning quorum queue: replication, message size và disk I/O

### 13.1. Quorum 3 replicas không phải single classic

Quorum queues dùng Raft log và durable storage, nên phụ thuộc:

- Số members (3, 5...), healthy **majority** và leader/follower placement.
- Disk write throughput/latency của từng replica và catch-up.
- Message size/headers; payload 32 KiB có cost khác 1 KiB.
- ACK throughput, Raft log reclaim/compaction và time under backlog.
- Network node-to-node, CPU/Erlang scheduler load và RabbitMQ version.

Một benchmark classic queue không replicated có thể nhanh hơn hoặc chậm hơn một QQ tùy workload; **không dùng điều đó để quyết định loại bỏ data safety**. So sánh chỉ hợp lệ nếu business requirements, persistence, confirms, ACK behavior và failure tolerance được giữ tương đương.

### 13.2. Disk budget khi backlog tăng

Ví dụ 300/s ingress, 200/s consumer ACK, trung bình payload + metadata 4 KiB, kéo dài 1 giờ:

\[
B_{\mathrm{new}}=(300-200)\times 3600=360{,}000
\quad\text{messages}
\]

\[
\text{Logical payload+metadata}
=360{,}000\times 4096
=1{,}474{,}560{,}000\ \text{bytes}\approx 1.37\ \text{GiB}
\]

Với quorum ba members, **logical replication overhead** lớn hơn ~3× raw data trên toàn cluster, chưa tính WAL/index/compaction/retention/retry/DLQ/OS disk reserve. Nếu mỗi member nằm trên một node, riêng backlog đó đã chiếm khoảng 1.37 GiB raw data mỗi node trước overhead. Một số throughput estimates từ disk throughput cần phân biệt **bytes published**, **bytes replicated** và **bytes persist/reclaimed**.

**Đừng dùng công thức trên để đặt disk production chính xác**: đo message size distribution (P95/P99 size), burst duration, retry count, DLX duplication và current disk footprint; sau đó thêm headroom và check RabbitMQ disk alarm threshold.

### 13.3. Phân bố leader và members

~~~bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /benchmark bench.orders.qq
~~~

Trên cluster có nhiều QQs, kiểm tra **node nào là leader, những nodes nào giữ members**. `queue-leader-locator=balanced` cố cân leader, **không** bảo đảm members/disk data chia đều. Khi node A quá nhiều leaders hoặc members, disk/CPU hotspot có thể chi phối kết quả dù tổng cluster còn headroom.

Không tự điều chỉnh membership hoặc kill leader trên production chỉ để đo. Dùng staging, change-control và đủ snapshots/monitoring cho việc rebalance.

### 13.4. Tuning quorum không bằng cách tăng prefetch vô hạn

Quorum có thể hưởng lợi từ prefetch vừa đủ để tránh consumer bị đói trong lúc acknowledgements đi qua Raft; nhưng tăng từ 200 lên 5.000 có thể:

- Làm client tăng heap/GC, scheduler latency.
- Giữ quá nhiều unacked khi consumer crash, tăng redelivery.
- Tạo DB overload nếu application lập thêm nhiều threads/tasks.
- Che đi việc broker/DB đang không theo kịp ingress.

Tìm **điểm gối** nơi throughput không tăng đáng kể nhưng P99/unacked/memory bắt đầu tăng. Đây thường là mục tiêu tuning tốt hơn “đạt prefetch lớn nhất”.

## 14. Các dấu hiệu bottleneck và hành động thích hợp

| Tín hiệu kết hợp | Khả năng chính | Kiểm tra thêm | Thay đổi thử nghiệm |
| --- | --- | --- | --- |
| Offered 500, confirmed 300, consumers còn rảnh | Publisher/confirm/network/disk bottleneck | Confirm P99, returns/NACK, resource alarms | Tăng confirm window nhỏ có giới hạn; kiểm tra disk/network |
| Confirmed≈offered, ready tăng, unacked gần `N×P`, DB khỏe | Prefetch thấp/consumer CPU bottleneck | App CPU, listener execution P99 | Tăng prefetch hoặc consumer count một bước |
| Confirmed≈offered, ready tăng, DB pool pending cao | DB bottleneck | SQL P99, locks/index, pool metrics | Tối ưu DB, giảm concurrency/ingress |
| Ready thấp, unacked cao kéo dài, app timeout | Handler kẹt hoặc ACK sai | Exceptions, thread dumps, ACK timeout | Fix handler/transaction/ACK lifecycle |
| Redeliver/s cao, business goodput gần 0 | Requeue loop/poison/outage | Exception class, DLQ, x-death | Bounded delayed retry, parking, circuit breaker |
| Publisher confirms chậm + disk watermark gần | Disk/headroom/flow control | Per-node IOPS/free, connection blocked | Dừng tăng tải, thêm disk/IO headroom |
| CPU broker tăng, connection/channel count tăng nhanh | Connection churn/leak | Client recovery logs, LB/heartbeat | Reuse long-lived connections, fix recovery |
| Throughput giảm khi payload từ 1→32 KiB | Disk/network/serialization | Bytes/s, disk IOPS, JVM GC | Điều chỉnh size, compression/object reference có điều kiện |
| Quorum mất majority hoặc leader flapping | Cluster/network/replication issue | `quorum_status`, node alarms, inter-node RTT | Khôi phục quorum/links, không tăng concurrency |
| ACK/s cao nhưng DB commits thấp | ACK quá sớm hoặc PerfTest-only measurement | App transaction evidence | Đo E2E và sửa ACK-after-commit |

**Luôn xác minh bằng thử nghiệm có kiểm soát**: bảng là đường chẩn đoán ưu tiên, không phải hệ thống tự động kết luận nguyên nhân. Một workload có thể đồng thời bị DB và disk bottleneck.

## 15. Kịch bản tải C: tạo backlog và đo khả năng phục hồi

Một hệ thống có thể đạt 1.000 ACK/s khi queue luôn gần rỗng, nhưng **không xả kịp backlog** khi consumer ngừng 10 phút. Bài thử này xác minh cả `steady state` và `recovery`.

### C1 — Tạo backlog có giới hạn (chỉ trong lab)

Chọn **queue lab riêng chưa có business consumers**. Tắt synthetic Inventory listener nếu đang dùng cùng queue hoặc dùng tên `bench.orders.qq` chỉ dành PerfTest:

~~~bash
# Chỉ có producer, không có PerfTest consumer.
# Cap 100 msg/s × 30 s = tối đa khoảng 3.000 messages.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 0 -f persistent -c 100 -s 1024 \
  --rate 100 -z 30 --id "backlog-create"
~~~

Kiểm tra:

~~~bash
rabbitmqctl list_queues -p /benchmark \
  name type messages_ready messages_unacknowledged consumers
~~~

Yêu cầu `bench.orders.qq` có `messages_ready` tăng trong giới hạn, `messages_unacknowledged=0` khi không có consumer, không có resource alarms. **Nếu queue vẫn có consumer khác**, test sẽ không tạo backlog như dự tính; dừng và kiểm tra ownership, không tăng rate để “cố làm đầy”.

### C2 — Chỉ chạy consumer để xả backlog

~~~bash
# --predeclared: dùng queue đã tồn tại, không tái khai báo topology.
# Một lần đo 60 giây, dừng theo thời gian.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --predeclared --queue bench.orders.qq \
  -x 0 -y 2 -q 50 -z 60 --id "backlog-drain-c2-p50"
~~~

Đo:

1. `ready+unacked` tại thời điểm bắt đầu/xong.
2. ACK rate 1 phút và actual drain duration.
3. P95/P99 synthetic delivery latency của backlog — có thể cao vì messages đã chờ trước khi consumer start.
4. Disk free trên các quorum members, IO write/recovery effects.
5. Redeliveries; nếu có nhiều redelivery ngoài dự đoán phải tìm consumer crash/ACK timeout.

PerfTest chỉ ACK benchmark messages, **không tạo business completion**. Để đo recovery của ứng dụng thật, tạo backlog **synthetic events có eventId** qua producer được xác nhận, sau đó bật Spring listener và đối soát bảng `lab_applied_orders`.

### C3 — Tính thời gian xả và so với thực tế

Ví dụ giả định:

~~~text
Start backlog B0      = 3.000 messages
Consumer ACK throughput = 220 messages/s
New producer ingress   = 0 messages/s
Theoretical drain time = 3.000/220 ≈ 13.6 s
Measured drain time    = 17 s
Difference              ≈ 3.4 s
~~~

Vì sao thực tế lâu hơn? Consumer startup, network/ACK credit, disk read, scheduler, snapshot sampling, prefetch và cuối batch. Nếu measured drain > theoretical nhiều lần, kiểm tra actual ACK rate theo thời gian, retry/DLQ hoặc total messages có tính cả in-flight hay không.

**Nếu muốn kiểm tra khi producer vẫn chạy**, đừng dùng run C2 `-x 0`; chạy producer khác có cap rate đồng thời theo kế hoạch và dùng công thức `μ_success-λ_new`. Lúc đó event IDs/DB ledger bắt buộc để biết queue ready giảm có phải do business completion hay chỉ chuyển sang DLX.

### C4 — Thử consumer chậm

PerfTest hỗ trợ mô phỏng xử lý mỗi message mất một khoảng thời gian:

~~~bash
# --consumer-latency tính theo microseconds.
# 5.000 microseconds = 5 ms xử lý giả định.
java -jar perf-test.jar --uri "$BENCH_URI" \
  --quorum-queue --queue bench.orders.qq \
  -x 1 -y 2 -f persistent -q 50 -c 100 -s 1024 \
  --rate 200 --consumer-latency 5000 \
  -z 120 --id "slow-consumer-5ms"
~~~

Mục tiêu là thấy throughput và unacked thay đổi khi consumer không ACK ngay. **Không dùng latency giả 5 ms này để suy chính xác DB query P99**: nó không có lock contention, transaction logging, network DB, connection pool và cache effects.

## 16. Thí nghiệm độ tin cậy và negative controls trong staging

### D1 — Một message cố ý sai schema

Trong **synthetic app lab**, publish payload thiếu eventId/invalid quantity:

- Listener parse/validate phải từ chối.
- Đảm bảo message đến **parking queue đã provision**, không bị ACK giả hoặc requeue nóng vô hạn.
- Redelivery rate/parking count tăng đúng mức thử, có audit eventId/reason.
- Consumer lành vẫn xử lý các messages còn lại.
- Không xóa message lỗi khỏi DLQ nếu chưa ghi evidence/replay plan.

### D2 — DB tạm ngừng vài giây

Chỉ dùng PostgreSQL **staging**, không dừng DB production:

1. Tạo 100 synthetic IDs có publisher confirms.
2. Khi consumer đang xử lý, inject DB timeout trong phạm vi đã kiểm soát.
3. Không cho listener ACK trước DB commit.
4. Event gặp lỗi đi retry với backoff/parking theo policy; không `basicNack(requeue=true)` mỗi mili giây.
5. Khôi phục DB, replay/delayed retry; đối soát **100 eventIds** (completed hoặc pending/parked có owner).
6. Xác nhận số **business effects** không vượt 100.

### D3 — Consumer crash sau DB commit nhưng trước ACK

Trong staging có hooks fault injection:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Quorum queue
    participant C as Consumer
    participant DB as PostgreSQL
    P->>Q: Publish evt-1 (confirm)
    Q->>C: Deliver evt-1
    C->>DB: Transaction COMMIT
    DB-->>C: COMMITTED
    Note over C,Q: Connection dies before ACK
    Q->>C: Redelivery evt-1 after recovery
    C->>DB: Unique eventId already applied
    DB-->>C: Duplicate, no effect
    C-->>Q: ACK
~~~

Số lần delivery có thể là 2 nhưng unique `lab_applied_orders` row đúng **1**. Nếu app gửi email/thanh toán ra ngoài DB, unique constraint trong DB chưa đủ; cần outbox/idempotency key với external provider.

### D4 — Quorum mất một replica (staging ba nodes thật)

1. Kiểm tra baseline `quorum_status` ba members và alerts.
2. Gửi một tập eventId đã biết trước fault, với producer confirms.
3. Dừng **một** node/replica theo kế hoạch staging; quan sát leader election/majority còn 2/3.
4. Publisher confirm latency có thể tăng trong failover; consumer redelivery có thể xảy ra.
5. Khôi phục node, kiểm tra Raft member catch-up và per-node disk.
6. Đối soát **mọi confirmed eventId**, không chỉ queue count.

**Không** chạy thử mất hai nodes production; khi quorum ba members chỉ còn 1/3, queue không có majority. Benchmark lúc này **không còn đo steady performance** mà đo failure availability.

### D5 — Điều kiện dừng và những hành động cấm

Dừng thí nghiệm lập tức khi:

- Node disk available gần thấp hơn disk alarm threshold.
- Có memory alarm, producer bị block liên tục hoặc TCP/AMQP reconnect storm.
- Queue tăng nhanh mà không có dự toán disk/retention.
- ACK/business goodput sụt và P99 vượt SLO trong một observation window.
- DLQ/parking tăng không rõ nguyên nhân, có nguy cơ mất thông điệp do topology sai.
- Quorum mất majority, unacknowledged/unknown publish outcomes tích lũy.

**Không hạ disk alarm, xóa node data directory, tắt TLS, tắt publisher confirms, dùng autoAck hay purge business queues để ép test PASS.** Những hành động đó làm mất các bảo đảm bạn đang muốn đo.

## 17. Tự động hóa ma trận thử có giới hạn

Một script Bash (dành cho máy lab) chạy **lần lượt**, không tạo tải song song bất ngờ. Nó chỉ thử prefetch khi bạn đã kiểm tra broker/vhost/queue ownership:

~~~bash
#!/usr/bin/env bash
set -eo pipefail

if [ -z "$BENCH_URI" ]; then
  echo "BENCH_URI missing (lab only)" >&2
  exit 1
fi
set -u

if [ ! -f "./perf-test.jar" ]; then
  echo "Missing ./perf-test.jar" >&2
  exit 1
fi

RUN_ID="lab-$(date -u +%Y%m%dT%H%M%SZ)"
echo "run_id=$RUN_ID"
echo "RabbitMQ target must be LAB /benchmark only."

for QOS in 10 50 200; do
  echo "BEGIN run=$RUN_ID qos=$QOS"
  java -jar ./perf-test.jar \
    --uri "$BENCH_URI" \
    --quorum-queue --queue bench.orders.qq \
    -x 1 -y 2 -f persistent \
    -q "$QOS" -c 100 -s 1024 \
    --rate 200 -z 120 \
    --id "$RUN_ID-p$QOS"
  echo "END run=$RUN_ID qos=$QOS"

  # Không xóa queue giữa các runs.
  # Đọc metrics và chỉ chạy run sau nếu backlog/alarm OK.
done
~~~

**Không xem script này là production-grade orchestration:** nó chưa tự kiểm tra broker alarms/queue empty giữa các runs. Vì vậy không chạy ở cluster chia sẻ nếu chưa có **external preflight/gates**. Mỗi run có giới hạn `-z 120` và rate 200/s (một producer); cần điều chỉnh thấp hơn nếu lab yếu. Script để người học tự thực thi, bài viết **không chạy** hoặc sửa bất kỳ cluster nào.

### 17.1. Chạy tuần tự có thể vẫn sai A/B

Ba runs nối tiếp có thể chịu ảnh hưởng bởi:

- Broker disk cache nóng hơn ở run sau.
- JVM/connection warm-up, compaction và WAL.
- Dữ liệu tồn từ run trước khi consumer không theo kịp.
- Background workload khác theo thời gian.

Để giảm bias: warm-up riêng, kiểm tra backlog về mức baseline, lặp các runs theo thứ tự đảo hoặc randomized (ví dụ P50 → P10 → P200 rồi P200 → P50 → P10), lấy median và khoảng biến thiên. **Không reset cluster/data volumes production giữa runs.**

### 17.2. Lưu manifest của mỗi run

~~~yaml
run_id: "lab-2026-11-28-001"
environment: staging
broker_release: "4.3.x (ghi chính xác từ cluster)"
queue_type: quorum
members_expected: 3
members_actual: 3
queue: bench.orders.qq
vhost: /benchmark
payload_bytes: 1024
producers: 1
consumers: 2
prefetch: 50
confirm_window: 100
message_delivery_mode: persistent
consumer_ack_mode: manual
offered_target_per_sec: 200
duration_sec: 120
warmup_sec: 30
measurement_window_sec: 120
network: "client-to-broker network context"
generator_cpu_limit: "record"
broker_disk_type: "record"
result: "fill after metrics and reconciliation"
~~~

Đặt **run manifest** cùng dashboard snapshot, PerfTest output, app logs (đã redact PII), Prometheus/Grafana query snapshots và baseline revision. Nếu không ghi version, queue members, message size và ACK mode, kết quả không đủ thông tin để người khác tái hiện.

## 18. Mẫu báo cáo hiệu năng và quyết định tuning

### 18.1. Báo cáo 1 trang

~~~text
BENCHMARK / TUNING REPORT

Environment:
  RabbitMQ version / topology / quorum members: ...
  Client JVM / PerfTest version: ...
  CPU, RAM, disk type, network RTT: ...
  DB version / schema / pool size (if E2E): ...
  Safety: publisher confirms=ON; manual ACK after commit=ON

Workload:
  Payload size/distribution: ...
  Producers / consumers: ...
  Prefetch / confirm window: ...
  Offered rate and duration: ...
  Synthetic vs real business processing: ...

Baseline:
  Confirmed/s: ...
  ACK/s: ...
  Unique business commits/s: ...
  P50/P95/P99 latency: ...
  Ready/unacked/retry/DLQ: ...
  Node CPU / memory / disk alarm headroom: ...

Change:
  Only changed variable: ...
  Hypothesis: ...
  A/B repeats: ...

Result:
  Relative change in goodput: ...
  Relative change in P99: ...
  In-flight, disk and DB resource differences: ...
  Data integrity / duplicate check: ...
  Unexpected alarms or reconnects: ...

Decision:
  KEEP / ROLLBACK / INCONCLUSIVE
  Evidence dashboard + query IDs: ...
  Owner and follow-up action: ...
~~~

### 18.2. Cách tính mức cải thiện

Khi baseline throughput là 180/s, new throughput 200/s:

\[
\text{Improvement}=
\frac{200-180}{180}\times100\%\approx 11.1\%
\]

Nếu baseline P99 310 ms, new P99 520 ms:

\[
\text{P99 penalty}=
\frac{520-310}{310}\times100\%\approx 67.7\%
\]

**Một tối ưu phải cân đối goodput, tail latency, memory, disk, reliability và khả năng phục hồi**, không lấy throughput improvement độc lập làm điều kiện GO.

### 18.3. Quy tắc quyết định

| Quan sát | Hành động gợi ý |
| --- | --- |
| Goodput tăng rõ, P99 và headroom đạt, integrity PASS, nhiều runs đồng thuận | **KEEP**, ghi cấu hình/revision |
| Goodput không tăng, P99/unacked/RSS tăng | **ROLLBACK** thay đổi |
| Goodput tăng nhưng mất confirms/ACK safety hoặc DB duplicates | **ROLLBACK / FAIL** bất kể tốc độ |
| Metrics thiếu, scrapes fail, chưa có baseline queue members | **INCONCLUSIVE**, không promote |
| Broker/DB đã thay đổi phiên bản giữa A/B | **INCONCLUSIVE**, thiết kế lại |
| Prometheus đánh dấu no data trong khi công cụ “thành công” | Điều tra exporter/scrape, không điền 0 |

**Không thay đổi cấu hình vận hành thực chỉ vì một run đã pass.** Một thử load 2 phút là **dữ kiện**, cần bổ sung soak, burst, fault/recovery và business acceptance trước khi rollout.

## 19. Ma trận kiểm thử tổng hợp và tiêu chí nghiệm thu

| ID | Kịch bản | Quan sát bắt buộc | PASS/FAIL |
| --- | --- | --- | --- |
| T01 | Preflight broker/vhost/queue | RabbitMQ version, type, member count, alarms | Đúng topology lab |
| T02 | Prometheus queue scrape | `queue_coarse_metrics` + `queue_delivery_metrics` | Metrics hiện theo queue/vhost |
| T03 | Prometheus node scrape | `node_coarse_metrics`, disk threshold, IO metrics | Có đủ per-node data |
| T04 | Baseline persistent+confirms | Actual confirmed/s, returns/NACK, ACK/s | Các outcome hợp đồng đúng |
| T05 | Negative route | Trong lab bỏ binding hoặc dùng routing key sai | Mandatory return được phát hiện |
| T06 | Manual vs auto ACK | So sánh trong môi trường cô lập | Không dùng autoAck kết quả để thay reliability baseline |
| T07 | Prefetch=10 | ACK/s, ready/unacked, P99 | Ghi số liệu, không thiếu samples |
| T08 | Prefetch=50 | Cùng offered, duration, payload | A/B hợp lệ so với T07 |
| T09 | Prefetch=200 | In-flight, memory, P99, ACK/s | Chỉ giữ nếu trade-off tốt |
| T10 | Consumers=1/2/4 | Actual registrations, ACK/DB goodput | Tìm saturation knee |
| T11 | Confirm window=10/100/500 | Confirmed/s và confirm P99 | Không tắt confirms |
| T12 | Payload=1/32 KiB | Network bytes/s, disk/IO, tail latency | Đánh giá đúng bytes vs msg/s |
| T13 | Burst 600/s (bounded) | Queue growth, P99, disk headroom | Không vượt stop criterion |
| T14 | Soak 10 phút | Drift backlog, GC, disk, resource alarms | Không hidden degradation |
| T15 | Backlog producer-only | Ready tăng có giới hạn, no unexpected consumers | Không consume business queue |
| T16 | Backlog drain | ACK throughput, actual drain duration | Đạt deadline theo dự toán |
| T17 | Slow consumer 5ms synthetic | Unacked/capacity, handler rate | Không nhầm CPU giả với DB |
| T18 | Spring synthetic good path | Confirm + matching eventId + DB row | Một durable business commit |
| T19 | Duplicate eventId | Replay cùng payload | Không tạo business effect thêm |
| T20 | Same eventId khác body | Inject cố ý trong lab | Integrity violation bị phát hiện |
| T21 | Malformed payload | Parser fail, parking DLX | Không mất event thầm lặng |
| T22 | Transient DB outage | Bounded retry, recovery | Không requeue nóng vô hạn |
| T23 | DB commit rồi ACK lost | Force network break staging | Redelivery, một effect |
| T24 | Consumer crash | Đóng connection khi có unacked | Broker redeliver có đối soát |
| T25 | Quorum mất một member | Staging ba members | Majority còn, recovery đạt RTO |
| T26 | Quorum mất majority | Staging hoàn toàn cô lập | Gate FAIL, không giả availability |
| T27 | Disk alarm staging | Ngưỡng test riêng | Load generator dừng, không bỏ alarms |
| T28 | Connection/channel churn | Broker/node + client logs | Không tăng vô hạn |
| T29 | Prometheus missing data | Tắt scrape **chỉ ở lab** | INCONCLUSIVE, không điền số 0 |
| T30 | A/B reproducibility | Chạy lại ≥3 lần, đổi thứ tự | Kết luận không dựa vào outlier |
| T31 | Clock skew synthetic | Tạo timestamp sai có chủ đích | `clock_invalid` tăng, không ghi P99 giả |
| T32 | Business SLO breach | P99 > ngưỡng hoặc outstanding age tăng | NO-GO theo mục tiêu |
| T33 | Kết thúc run | PerfTest shutdown, consumers giải phóng | Không còn leaked connections |
| T34 | Cleanup lab | Đối soát queue/dữ liệu/logs trước xóa | Không purge dữ liệu không thuộc sở hữu |

**Phân cấp chạy:** T01–T20, T28–T34 thường có thể chạy trong lab đủ resources. T21–T27 là fault/negative controls **chỉ trong staging hoặc sandbox cô lập**, phải có quota/time budget và người phụ trách. Không tạo resource alarms, kill quorum members hay sửa routing trên production.

### 19.1. Rubric đánh giá bài tập

| Hạng mục | Tỉ trọng | Yêu cầu để đạt |
| --- | ---: | --- |
| Đặt bài toán và baseline | 20% | SLO, workload, data safety và run manifest đầy đủ |
| Thu thập/đọc metrics | 25% | Có query đúng, cảnh báo cluster-wide double-count, P95/P99 |
| Thiết kế A/B | 20% | Đổi một biến, lặp, ghi kết quả thật |
| Tuning và chẩn đoán bottleneck | 20% | Kết luận có evidence, không hi sinh confirms/ACK |
| Recovery/data integrity | 15% | Backlog drain, duplicate, DB completion/parking audit |

**Đạt bài** khi có đủ run manifest, dữ liệu đo thật, bảng so sánh, kết luận KEEP/ROLLBACK/INCONCLUSIVE và giải thích vì sao thay đổi được chọn. Việc copy bảng số liệu giả định của bài **không** được xem là kết quả thực hành.

## 20. Troubleshooting trong lúc benchmark

### 20.1. PerfTest không kết nối

| Triệu chứng | Cần kiểm tra | Biện pháp an toàn |
| --- | --- | --- |
| `Connection refused` | Container/port 5672, hostname, LB, firewall | Đúng địa chỉ listener; không thử password liên tục |
| `ACCESS_REFUSED` | User/vhost permissions, TLS cert | Cấp đúng least-privilege cho vhost lab |
| `NOT_FOUND` queue | Chưa provision hoặc sai vhost | Tạo queue qua owner/IaC, không tái declare production |
| `PRECONDITION_FAILED` queue type | Đã có classic queue cùng tên QQ | Tên lab mới, không đổi queue type in-place |
| AMQPS handshake fail | CA/truststore, hostname, SNI | Sửa trust chain, không disable hostname verification |
| Connection reset giữa test | LB idle, heartbeat, memory/disk alarms | Lấy broker/client logs trước khi điều chỉnh |

Nếu test tạo queue tự động, account cần `configure` phù hợp; nếu dùng `--predeclared` và queue đã sẵn có, account không cần mở rộng `configure` ngoài yêu cầu của topology/test. Không cấp administrator toàn cluster để giải quyết lỗi một queue lab.

### 20.2. PerfTest “sent 200/s” nhưng RabbitMQ ACK chỉ 40/s

Làm theo thứ tự:

1. Xác minh `sent` là **attempted** hay actual publishes; xem confirms/NACKs/returns.
2. Kiểm tra label `vhost/queue/cluster` của PromQL có đúng **queue của PerfTest**.
3. Xem broker queue `ready` và `unacked`; nếu `ready` tăng, consumer hoặc broker delivery path không theo kịp.
4. Xem consumer process logs/GC và `--consumer-latency`/`--consumer-rate`; giới hạn đặt sai có thể làm ACK thấp theo thiết kế.
5. Xem disk/memory alarms, TCP blocked events và quorum member availability.
6. Kiểm tra có consumers khác trên queue lab đang cạnh tranh hoặc non-manual ACK làm metric family khác.
7. Nếu mọi chỉ số không khớp, đánh dấu INCONCLUSIVE và sửa instrumentation trước khi tuning.

### 20.3. PromQL query trả “No data”

Không đoán rằng queue không có message. Kiểm tra:

~~~bash
curl -fsS http://127.0.0.1:15692/metrics
curl -G --fail --silent --show-error \
  http://127.0.0.1:15692/metrics/detailed \
  --data-urlencode "family=queue_coarse_metrics" \
  --data-urlencode "vhost=/benchmark"
~~~

Sau đó xem:

- Prometheus targets có `UP=1` không và đúng IP/port/metrics_path?
- `family=queue_coarse_metrics` đã được scrape chưa?
- Vhost/queue label regex/URI encoding có khớp?
- Queue đã thực sự tồn tại ở target node?
- Metrics có prefix `rabbitmq_detailed_*` hay `rabbitmq_*`?
- Query time range có bao phủ run? Trước run queue chưa tạo thì series có thể chưa xuất hiện.
- Prometheus scrape config có scrape nhiều nodes và label filtering đúng không?

**Không dùng `or vector(0)` để che metric absent trong báo cáo A/B** khi chưa biết vì sao vắng; điều đó biến “không quan sát được” thành “broker không có vấn đề”.

### 20.4. P99 tăng nhưng ACK rate vẫn ổn

Nguyên nhân có thể:

- Queue chờ lâu khi burst nhưng đã drain về mức cũ trước khi kết thúc.
- P99 JVM GC pause hoặc DB transaction lock/connection wait.
- Producer confirm ACK thường nhanh nhưng một số tail bị network/disk jitter.
- Metric quantile từ ít samples; bucket resolution không đủ tốt.
- Clock skew giữa producer/consumer tạo E2E giả.
- Redelivery/ACK lost làm cùng event đến hai lần; histogram đang bỏ qua failed/pending events.

Phân tích theo time windows (trước/during/after burst), có annotation và sample count. **Không báo một P99 trung bình của các run** như một percentiles được gộp đúng; để gộp histogram, phải cộng bucket counts theo nhãn phù hợp và tính lại `histogram_quantile`.

### 20.5. Backlog không giảm dù tăng consumers

Hỏi:

1. `μ_business` có tăng? Nếu không, có thể DB/app bottleneck.
2. `unacked` đã chạm `N×P` chưa?
3. DB pool/CPU/lock waits và downstream API latency thế nào?
4. Có requeue loop làm deliver/s cao nhưng unique completed thấp không?
5. Quorum queue có Single Active Consumer (chỉ một active) không?
6. Queue có đủ majority, leader khỏe, disk free headroom không?
7. Ingress mới có lớn hơn effective goodput không?

Nếu ingress cao hơn business throughput, phải giảm ingress/điều tiết upstream hoặc tăng năng lực đúng bottleneck; việc gắn thêm consumers không vượt được một database đã saturated.

## 21. Câu hỏi tự đánh giá

1. Trong RabbitMQ, khác nhau thế nào giữa `publish attempt`, publisher confirm, delivery, ACK và durable business completion?
2. Vì sao PerfTest benchmark có thể đạt 10.000 ACK/s nhưng ứng dụng thật chỉ commit 500 events/s?
3. Tại sao `messages_ready=0` chưa chứng minh queue đã xử lý xong?
4. `rabbitmq_detailed_queue_messages_acked_total` là counter hay gauge? Cần dùng hàm PromQL gì?
5. Khi dùng `/metrics/detailed`, tại sao phải chọn đúng `family`?
6. Khi scrape cùng RabbitMQ cluster ba nodes, có phải metric nào cũng được phép `sum` cả ba?
7. `basic.qos(0)` có nghĩa unlimited; khi nào nó nguy hiểm?
8. Với 4 consumers × prefetch 250, tối đa khoảng bao nhiêu unacked messages?
9. Vì sao tăng prefetch lên 200 có thể làm P99 xấu hơn dù throughput không đổi?
10. Tại sao `--auto-ack` không thể dùng để so ngang với manual ACK baseline?
11. `--confirm 100` có phải lệnh gộp 100 messages thành một AMQP transaction?
12. Khi publisher confirm timeout, tại sao không được tạo eventId mới cho retry cùng business event?
13. Khi offered rate là 200/s mà ACK rate chỉ 180/s trong 120 giây, backlog tăng bao nhiêu (đơn giản hóa)?
14. Tại sao phải đo quorum disk/leader/members thay vì chỉ CPU trung bình toàn cluster?
15. Quorum trên một broker Docker có thể dùng để kết luận HA của quorum ba members không?
16. Nếu có 60.000 backlog, business commits 800/s, ingress mới 500/s, drain time lý thuyết bao lâu?
17. Vì sao latency P99 của PerfTest có thể khác E2E P99 của ứng dụng Spring/DB?
18. Khi producer/consumer chạy khác hosts, cần xử lý timestamps thế nào?
19. Vì sao đo success histogram mà không đếm outstanding/failures có thể cho dashboard xanh giả?
20. Spring `AcknowledgeMode.AUTO` khác AMQP protocol auto-ACK như thế nào?
21. Khi listener return trước DB commit, data-loss risk xuất hiện thế nào?
22. Vì sao unique constraint DB chưa chắc đủ chống side effects trùng ở email/payment?
23. Vì sao đưa `eventId` vào Prometheus label gây vấn đề cardinality?
24. Khi P99 tăng cùng disk IOPS, cần phép kiểm tra nào nữa để khẳng định disk bottleneck?
25. Tại sao một tối ưu throughput phải ghi rõ trade-off về memory, pending confirms và recovery?
26. Có nên chọn cấu hình dựa vào đúng một run nhanh nhất không? Vì sao?
27. Vì sao chạy benchmark trước/sau thay RabbitMQ version không phải A/B một biến?
28. Những tín hiệu nào buộc phải dừng test khi broker/queue đang bị resource pressure?
29. Khi publisher confirm ACK nhưng mandatory return xuất hiện, message có đến queue dự kiến không?
30. Điều kiện nào đủ để chuyển thay đổi `prefetch` mới vào rollout production?

## 22. Tài liệu tham khảo chính thức

- [RabbitMQ PerfTest — Documentation](https://perftest.rabbitmq.com/): cấu hình `--producers`, `--consumers`, `--quorum-queue`, `--queue`, `--flag persistent`, `--qos`, `--confirm`, `--size`, `--rate`, `-z`, `--variable-rate`, `--consumer-latency` và Prometheus exporter của PerfTest.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, `/metrics`/`/metrics/detailed`, queue/node metric families, Prometheus labels và official Grafana dashboards.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue depth, consumer capacity, node resources, rates và monitoring principles.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer `basic.qos`, prefetch zero, shared/global QoS semantics theo phiên bản.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirms, redelivery, prefetch, các ranh giới data-safety.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, persistent publish, confirms, blocked connections và backpressure.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, majority, performance/disk, prefetch, delivery limit, at-least-once dead lettering.
- [RabbitMQ — Performance Tuning](https://www.rabbitmq.com/docs/performance): CPU, disks, network, queue counts và workload-specific decisions.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): flow control/resource limits và data safety khi cạn resource.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk low watermark và capacity planning.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): at-least-once, publisher confirm unknown outcomes, idempotency/recovery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, confirms, consumer ACK, connection recovery và concurrency.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring Boot AMQP 0-9-1 starter theo version, `spring.rabbitmq.*` config.
- [Spring AMQP — AmqpTemplate/RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns, `CorrelationData` và handling unknown outcomes.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container, ACK modes, prefetch/concurrency và transactions.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): RabbitTemplate/listener observations, timers và low-cardinality tags.
- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy listener timers và conversion to Prometheus.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, histogram percentiles và tags.
- [Prometheus — Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/): `rate`, counters, sample windows, no-data semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile` và cách tổng hợp buckets đúng.

> **Ghi nhớ:** đo tải không phải cuộc thi “messages/s lớn nhất”. Quy trình đúng là **cô lập queue lab → giữ publisher confirms và consumer ACK → tạo offered load có giới hạn → đo Ready/Unacked/ACK/Redelivery cùng disk/IO/P99 → thay một tham số → lặp và đối chiếu → chỉ giữ thay đổi khi business goodput, latency, headroom và data integrity đều đáp ứng**. Với RabbitMQ quorum queue, luôn kiểm tra membership/majority thực tế và tránh lấy benchmark một node thay cho cluster ba replicas. Nếu số liệu thiếu hoặc chưa xác minh durable business completion, kết luận là **INCONCLUSIVE**, không phải PASS.
