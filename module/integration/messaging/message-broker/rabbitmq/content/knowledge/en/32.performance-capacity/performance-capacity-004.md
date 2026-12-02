# RabbitMQ PerfTest và thiết kế kịch bản đo gần tải thực tế

Một nhóm phát triển chạy RabbitMQ PerfTest với **một queue, message 12 byte, không giới hạn tốc độ gửi, không bật publisher confirms và consumer auto-ack**. Công cụ báo throughput rất cao. Nhưng khi triển khai hệ thống đặt hàng thật, ứng dụng phải gửi JSON 4–32 KiB vào **quorum queue ba thành viên**, đợi publisher confirms, xử lý database 15 ms và ack message sau commit. Throughput giảm, p99 latency tăng, backlog tích tụ. Kết quả thử nghiệm đầu tiên **không sai**, nhưng nó chỉ đo một workload **khác hoàn toàn**.

Bài học thuộc chương **Hiệu năng và dung lượng** của module RabbitMQ. Trọng tâm là sử dụng **RabbitMQ PerfTest** để xây dựng kịch bản gần với publisher/consumer Java hoặc Spring AMQP trong hệ thống nhắn tin bất đồng bộ: exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, giới hạn tải và vận hành cluster. Không có một con số “RabbitMQ đạt X msg/s” đúng cho mọi máy, mọi loại queue hoặc mọi SLA.

**Phạm vi phiên bản:** Các ví dụ sử dụng PerfTest **2.26.0** (tài liệu chính thức cập nhật tháng 11/2026), RabbitMQ 4.x và giao thức **AMQP 0-9-1**. PerfTest thông thường **không** phải công cụ đo RabbitMQ Streams qua stream protocol; nếu cần benchmark stream protocol, dùng **Stream PerfTest** riêng. Luôn kiểm tra flags bằng `java -jar perf-test.jar --help` trên chính bản phát hành đã pin trước khi chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **baseline/saturation benchmark**, **realistic load test**, **soak/endurance test**, **burst test** và **failure-recovery test**.
2. Cài/chạy PerfTest qua JAR hoặc container, xác minh version, tránh vô tình gây tải cho RabbitMQ production.
3. Lựa chọn đúng flags cho publisher/consumer count, queue type, persistent messages, confirms, acknowledgements, prefetch, payload, rate và duration.
4. Thiết kế profile có **nhiều queue**, fan-out, hỗn hợp kích thước message, consumer chậm, backlog và peak traffic.
5. Hiểu khác biệt giữa **offered load**, **achieved publish rate**, **confirmed throughput**, **consumer ack/processed rate** và số message còn tồn.
6. Đọc latency **p50/p95/p99**, publisher confirm latency, in-flight messages và xác định điểm bắt đầu mất ổn định.
7. Phân biệt giới hạn từ **bộ sinh tải, network, broker node, quorum replication, disk** và **ứng dụng consumer**.
8. Ghi lại đầy đủ điều kiện thí nghiệm, thực hiện warm-up, chạy lặp, giữ nguyên biến đối chứng và đánh giá SLO.
9. Xây dựng ma trận thử nghiệm với các lỗi thật: mất node, leader failover, network partition, retry và redelivery.
10. Viết báo cáo capacity có thể dùng để lựa chọn số node/replica, khoảng headroom và kế hoạch scale.

## 2. PerfTest đo được gì và **không** đo được gì?

RabbitMQ PerfTest do nhóm RabbitMQ duy trì, sử dụng **RabbitMQ Java Client** để tạo producer/consumer và tổng hợp kết quả theo khoảng thời gian. Nó có thể cấu hình payload, topology, publisher confirms, consumer acknowledgement, prefetch, rate, số client, thậm chí xuất Prometheus metrics.

| Đo được tương đối trực tiếp | Cần công cụ/dữ liệu khác để kết luận |
| --- | --- |
Message sent/received theo giây với cấu hình PerfTest | Throughput **business transaction** thực trong Spring Boot |
Publisher confirm rate và confirm latency khi bật confirms | Cam kết DB commit sau consumer acknowledgement |
PerfTest message latency giữa publisher/consumer | E2E latency của HTTP → outbox → RabbitMQ → DB downstream |
Ảnh hưởng của queue type, số queue, payload và prefetch | CPU/GC/connection pooling của ứng dụng thật nếu không chạy app |
Backlog khi consumer chậm hoặc tạm dừng | Tác động của database, cache, REST call, business validation |
Ảnh hưởng của việc tăng publishers/consumers | Chi phí schema conversion, Jackson, tracing, authz phức tạp |
Khả năng chịu lỗi broker trong lab | RPO/RTO thực của cả hệ thống nếu app không được kiểm thử |

**Tách hai cấp benchmark:**

- **Broker capacity benchmark:** Dùng PerfTest cố ý loại bỏ nhiều chi phí ứng dụng để xác định giới hạn tương đối của RabbitMQ và hạ tầng. Đây là baseline, **không phải cam kết SLA ứng dụng**.
- **Workload-representative benchmark:** Giữ những tính chất quan trọng của hệ thống thật (persistent, confirms, manual ack, quorum, queue count, size distribution, consumer delay, WAN/TLS). Dùng PerfTest kết hợp **ứng dụng/consumer thật** nếu cần đo giới hạn end-to-end.

Với workloads sử dụng RabbitMQ Stream native protocol, Kafka API hoặc HTTP APIs, **PerfTest AMQP 0-9-1 không phải mô hình đầy đủ** cho giao thức đích. Không chuyển kết quả giữa các giao thức mà bỏ qua sự khác nhau về batching, offset, retention và replication.

## 3. Các loại bài đo và câu hỏi cần trả lời

| Loại bài đo | Câu hỏi chính | Cách chạy gợi ý |
| --- | --- | --- |
| **Smoke** | Có kết nối được, routing/ack/confirm đúng không? | Số message nhỏ, thời gian ngắn, 1 queue |
| **Baseline** | Broker xử lý được bao nhiêu với topology tối giản? | 1–2 producers, 1 queue, cấu hình được cố định |
| **Steady-state load** | Ở tải mục tiêu, queue có ổn định và p99 đạt SLO không? | Rate cố định, chạy đủ lâu, backlog không tăng |
| **Step-load** | Bắt đầu từ mức nào latency/backlog tăng mạnh? | Tăng tải theo nấc, đo từng nấc |
| **Burst** | Peak 30–120 giây tạo backlog bao nhiêu, bao lâu thì drain? | `--variable-rate` kết hợp consumer rate |
| **Soak/endurance** | Sau vài giờ, bộ nhớ/disk/throughput có trôi, leak không? | Rate ổn định, thời gian dài, giám sát node/client |
| **Backlog/drain** | Nếu consumer ngừng 10 phút, mất bao lâu để xử lý hết? | Producer-only → consumer-only hoặc chạy consumer chậm |
| **Failure/recovery** | Mất leader/node/network, confirm và redelivery phản ứng thế nào? | Fault injection trên cluster lab, audit IDs |
| **Capacity planning** | Cần bao nhiêu node/headroom để đạt peak thực tế? | Nhiều lần chạy trên topology tương đương production |

Đặt một mục tiêu định lượng trước khi chọn flags. Ví dụ **giả định**:

> Dịch vụ orders có tải mục tiêu 4.000 events/s bình thường, burst 8.000 events/s trong 60 giây; p99 publish confirm dưới 250 ms; p99 event delivery latency dưới 1 giây ở steady state; không mất message đã confirm khi một node trong quorum queue ba thành viên bị mất; sau burst, backlog phải về baseline trong 5 phút.

Các giá trị này **không phải benchmark hay khuyến nghị mặc định của RabbitMQ**. Chúng minh họa cách viết yêu cầu kiểm thử; trong hệ thống thật phải lấy từ traffic, SLO và giới hạn tài nguyên đã đo.

## 4. Lấy workload profile từ dữ liệu production

Trước khi chạy PerfTest, thu thập dữ liệu **đã được cho phép** từ RabbitMQ Management/Prometheus, application metrics và architecture diagram. Nếu production không cho phép xuất dữ liệu nhạy cảm, chỉ thu **thống kê phân phối và payload giả cùng đặc tính**, không sao chép message thật.

| Chiều workload | Cần thu thập | Vì sao ảnh hưởng hiệu năng |
| --- | --- | --- |
| Offered publish rate | avg, p95 phút, peak theo 1 s/30 s/5 phút, chu kỳ ngày | Tải đều khác burst |
| Số publishers và connections | Replica, số connection/channel/worker thật | Chi phí connection, channel, heartbeat, CPU |
| Exchange/bindings | direct/topic/fanout, số binding và số queue nhận mỗi publish | Fan-out nhân số bản ghi queue |
| Số queues hoạt động | Queue hot/cold, queues per tenant, DLQ/retry | Một queue hot không đại diện 100 queue |
| Queue type | Classic, quorum (member count), streams nếu phù hợp | Disk, replication và latency khác |
| Message durability | Persistent hay transient, durable queue | I/O và bảo đảm lưu trữ |
| Payload | p50/p95/p99 bytes, JSON/binary, entropy/compression | Network, memory, disk, serialization |
| Publisher confirms | On/off, async outstanding, timeout, mandatory returns | Độ bền, latency và backpressure |
| Consumers | Concurrency, ack mode, prefetch, batch ack | Throughput, redelivery và in-flight |
| Business processing | Handler CPU/DB/HTTP time distribution | Consumer bottleneck, backlog |
| Retry/DLX/DLQ | Failure ratio, TTL/delayed retry, dead-letter rate | Tạo tải bổ sung, không phải traffic “mới” |
| Retention/backlog | Ready/unacked, age, backlog khi outage | Disk/capacity và drain rate |
| Cluster topology | Node count, leader/member placement, AZ, disk class | Quorum consensus, cross-AZ RTT |
| Security/network | TLS, LB, VPC/region, bandwidth/RTT | Handshake/CPU/network jitter |
| Operational risk | Memory/disk alarm, rolling upgrade, leader changes | Giảm capacity sẵn có lúc lỗi |

### 4.1. Ví dụ profile giả lập: orders + billing

| Thuộc tính | Giả định dùng trong bài đo |
| --- | --- |
| Mục tiêu trung bình | 2.000 logical events/s |
| Peak 1 phút | 6.000 events/s |
| Message size | 70%: 1 KiB, 25%: 8 KiB, 5%: 64 KiB |
| Loại queue | 24 quorum queues, mỗi queue ba members |
| Fan-out | Trung bình 1,3 queue copies cho một publish |
| Producer | 4 replicas, mỗi replica dùng connection/channel pool |
| Consumer | 48 consumers, manual ack, prefetch 100 |
| Handler | Median 8 ms, tail 50–200 ms, phụ thuộc database |
| Mục tiêu steady | Backlog không tăng dài hạn; confirms p99 dưới 250 ms |

Đây chỉ là **fixture giả**, không phải dữ liệu hệ thống của người dùng. PerfTest cơ bản không có một flag “70% 1 KiB, 25% 8 KiB, 5% 64 KiB” theo trọng số tùy ý. Để mô phỏng, dùng **nhiều PerfTest processes chạy đồng thời** với rate và size tương ứng, hoặc bộ sinh tải tùy biến. `--variable-size` thay kích thước **theo thời gian**, không đồng nghĩa phân phối hỗn hợp cùng thời điểm.

### 4.2. Sơ đồ điều kiện cần đúng giữa thử nghiệm và thực tế

```mermaid
flowchart LR
    M["Metrics workload thật<br/>rate, size, routing, ack"] --> PROFILE["Workload profile<br/>SLO + phân phối"]
    PROFILE --> CFG["PerfTest scenario<br/>topology + flags"]
    CFG --> GEN["Load generator tách biệt"]
    GEN --> MQ["RabbitMQ cluster test<br/>node/AZ/disk gần production"]
    MQ --> OBS["Prometheus/Grafana<br/>node, queue, client"]
    OBS --> RESULT["Throughput/latency/backlog<br/>capacity & headroom"]
    RESULT -. "điều chỉnh profile<br/>khi có chênh lệch" .-> PROFILE
```

**Đừng chọn tham số vì PerfTest mặc định như vậy.** Những mặc định rất hữu ích để tạo baseline nhưng phải được thay đổi chủ đích khi mục tiêu là **gần tải thực tế**.

## 5. Chuẩn bị an toàn và cài RabbitMQ PerfTest

### 5.1. Tách môi trường benchmark

**Không chạy PerfTest không giới hạn rate lên broker production** nếu chưa có kế hoạch, quota, thời gian và quyền vận hành được phê duyệt. Mặc định PerfTest có thể publish nhanh hết khả năng generator, khiến broker bị resource alarm, disk đầy hoặc ảnh hưởng người dùng thật.

Checklist trước khi thử:

1. Có một **RabbitMQ cluster lab/staging** riêng, hoặc vhost/queue benchmark được phê duyệt và giới hạn tài nguyên.
2. Tạo tài khoản `perf_lab` với quyền chỉ trên vhost `perf_lab`; không dùng `guest` hoặc tài khoản admin production.
3. Ghi version RabbitMQ/Erlang/PerfTest/JDK; pin container image và PerfTest JAR version.
4. Chọn **queue names có prefix riêng**, không reuse queue/consumer production. Không bật `--predeclared` với queue chứa message thật.
5. Đặt giới hạn runtime (`-z`) và publishing rate (`--rate`) cho những lần chạy đầu tiên.
6. Kiểm monitoring, disk free, file descriptors, giới hạn kết nối, network và khả năng dừng test an toàn.
7. Chuẩn bị phương án xóa **chỉ** queue benchmark sau test; không xóa DLQ/queue còn dữ liệu quan trọng.

### 5.2. Cài dạng JAR

PerfTest phát hành dưới dạng **uber JAR** trên trang GitHub Releases của dự án; tài liệu khuyến nghị dùng JAR thay cho các archive `zip/tar.gz` đang bị loại dần. Tải từ nguồn phát hành chính thức, kiểm tra SHA256/checksum hoặc provenance theo quy trình tổ chức, rồi:

```bash
# Đường dẫn trong bài giả định file đã được tải và kiểm tra trước.
java -version
java -jar perf-test.jar --help
java -jar perf-test.jar --metrics-help
```

Không viết script tự tải `latest` trong pipeline đánh giá so sánh: nếu công cụ thay đổi giữa lần chạy A và B, số liệu không còn cùng điều kiện.

### 5.3. Chạy PerfTest qua container

Docker image chính thức được công bố theo tên `pivotalrabbitmq/perf-test`. Ví dụ chỉ in trợ giúp:

```bash
docker run --rm pivotalrabbitmq/perf-test:latest --help
```

**Trong benchmark có đối chứng**, thay `latest` bằng tag/digest đã pin, ghi lại image digest thực tế. Container phải ở mạng **truy cập được RabbitMQ broker**; `localhost` bên trong container không phải `localhost` của host. Nếu đặt broker và PerfTest chung một máy, hãy ghi rõ CPU/memory contention; tốt hơn để load generator ở VM/node khác.

### 5.4. URI, vhost và bảo mật

Ví dụ lab:

```bash
# Không đặt password thật trong một lệnh được lưu vào lịch sử shell.
# Ví dụ giả định export từ secret store/CI và shell đang ở mạng lab.
export PERFTEST_AMQP_URI="amqp://perf_lab@rabbitmq.lab.internal:5672/perf_lab"

java -jar perf-test.jar \
  --uri "$PERFTEST_AMQP_URI" \
  --producers 1 --consumers 1 \
  --queue perf.lab.smoke \
  --rate 100 --size 1024 \
  -z 30 --id smoke-01
```

URI trong ví dụ **không chứa password**, chỉ có tính minh họa. Tùy policy broker, client vẫn cần thông tin xác thực qua credential provider hoặc TLS/mTLS. Với sản xuất, dùng `amqps://` và truststore/hostname verification đúng, không bỏ xác minh TLS để tăng điểm benchmark. Khi buộc phải truyền credential bằng URI, tránh lưu plain text trong history, process list hoặc dashboard chia sẻ; dùng secret injection theo chuẩn tổ chức.

**Giá trị mặc định quan trọng:** PerfTest bản chuẩn sử dụng message kích thước nhỏ (12 bytes), mặc định publisher gửi nhanh nhất có thể, không nhất thiết bật confirms; cơ chế ack phụ thuộc flag `-a`. Hãy chỉ định rõ các lựa chọn trong báo cáo test.

## 6. Bảng flags thiết yếu và những nhầm lẫn thường gặp

Tham khảo chính: <https://perftest.rabbitmq.com/> (PerfTest 2.26.0). Cú pháp trong bảng là flags của bản tài liệu này; dùng `--help` để xác nhận đúng phiên bản đang chạy.

| Flag | Ý nghĩa | Lưu ý gần tải thực |
| --- | --- | --- |
| `--uri` | URI AMQP 0-9-1 đến broker/vhost | Chọn node/LB/zone đúng mạng thực tế |
| `--producers` / `-x` | Số publisher clients | Không bằng số HTTP threads hoặc tổng service instances |
| `--consumers` / `-y` | Số consumer clients | Cân đối concurrency với downstream thật |
| `--queue` / `-u` | Tên queue | Cố định tên, không tạo queue ngẫu nhiên nếu muốn reuse có kiểm soát |
| `--queue-pattern`, `--queue-pattern-from/to` | Tạo dãy nhiều queue | Tránh đo chỉ một queue hot |
| `--exchange` | Exchange đích để publish | Cần bindings phù hợp, không chỉ declare exchange |
| `--routing-key` | Routing key cho publisher | Dùng topology gần thực tế |
| `--predeclared` | Dùng topology có sẵn | Không ghi đè queue hoặc khai báo sai queue type |
| `--quorum-queue` | Khai báo quorum queue | Cần tên queue rõ ràng; không so với classic mà quên replication |
| `-f persistent` | Gửi persistent messages | Không đồng nghĩa exactly-once hoặc consumer đã xử lý |
| `--size` / `-s` | Kích thước body, bytes | 12 B mặc định **khác xa** JSON thật |
| `--json-body` | Tạo dữ liệu JSON ngẫu nhiên | Giá trị không có nghĩa nghiệp vụ; đo synthetic body |
| `--body`, `--body-content-type` | Payload từ file/loại nội dung | Fixture giả an toàn, chuẩn bị trước test |
| `--rate` / `-r` | Giới hạn tốc độ publish **mỗi producer** | Tổng offered rate xấp xỉ `producers × rate` |
| `--variable-rate` | Các giai đoạn rate theo giây | Mô phỏng burst/step, thay vì flat tải |
| `--variable-size` | Thay đổi size theo thời gian | **Không** phải weighted-size mix trong cùng giây |
| `--consumer-rate` | Giới hạn tốc độ **mỗi consumer** | Tổng khả dụng ≈ `consumers × consumer-rate` |
| `--consumer-latency` | Giả lập xử lý chậm theo **microseconds** | 1000 µs = 1 ms; không phải gọi DB thật |
| `--variable-latency` | Đổi thời gian xử lý theo pha | Có thể mô phỏng downstream chậm đột xuất |
| `-q` / `--qos` | Prefetch của consumer | Khi manual ack, ảnh hưởng unacked và fairness |
| `--multi-ack-every` | Ack nhiều message mỗi lần | Khác ack từng message; phản ánh batching |
| `-a` / `--auto-ack` | Tự động acknowledge delivery | Không dùng nếu app thật ack sau commit |
| `-c` / `--confirm` | Bật confirms; số publish **tối đa outstanding** | `-c 200` không phải “timeout 200 ms” |
| `--message-properties` | AMQP headers/properties | Dùng contentType/priority/expiration nếu workload có |
| `-z` | Giới hạn thời gian chạy bằng giây | Bắt buộc hữu ích cho CI và lab an toàn |
| `--id` | Định danh run | Dễ đối chiếu nhiều lần chạy |
| `--metrics-prometheus` | Xuất metrics của **PerfTest process** | Khác exporter `rabbitmq_prometheus` của broker |
| `--use-millis` | Dùng millisecond clock cho latency giữa processes/hosts | Phải đồng bộ đồng hồ, mất độ chính xác microsecond |

### 6.1. Cẩn thận “per producer” và “per consumer”

Ví dụ `--producers 4 --rate 500` nghĩa là **mỗi producer được giới hạn khoảng 500 msg/s**, nên offered rate toàn bài **xấp xỉ 2.000 msg/s**, nếu generator/broker đủ khả năng. `--consumers 4 --consumer-rate 300` đặt giới hạn khoảng **1.200 deliveries/s**. Nếu workload là một queue có một copy/message, đang gửi khoảng 2.000 nhưng chỉ tiêu thụ khoảng 1.200 thì backlog sẽ tăng gần **800 msg/s** trước khi tính sai khác do retry, startup và throttling.

Nếu một exchange fan-out sang **3 queues**, broker có thể ghi **ba queue deliveries** cho mỗi publish; tổng queue enqueue/consumer delivery có thể cao hơn số published events. Khi tính thông lượng, phải ghi rõ đơn vị đang dùng là `publisher messages`, `routed queue copies` hay `consumer deliveries`.

### 6.3. Một cạm bẫy mặc định: **có tên queue** và **không có tên queue** khác nhau

Theo tài liệu chính thức PerfTest:

- Khi chỉ định `--queue perf.lab.orders`, tất cả producers publish vào queue đó qua routing tương ứng, và nhiều consumers cùng queue sẽ là **competing consumers**. Mỗi message thông thường chỉ được giao một consumer tại một thời điểm.
- Khi **không chỉ định tên queue**, PerfTest có thể tạo một routing key ngẫu nhiên và **một queue tự động riêng cho mỗi consumer**, cùng bind tới exchange theo key đó. Mỗi consumer nhận **một bản copy** của message.

Ví dụ: `--producers 1 --consumers 4` **không có `--queue`** có thể tạo bốn queue và nhận tổng khoảng bốn deliveries cho mỗi publish, còn nếu thêm `--queue perf.lab.orders` thì bốn consumers chia công việc của **một** queue. Kết quả throughput/received rate hai lần đo **không thể so trực tiếp**.

Do đó mọi lệnh benchmark đại diện cho workload thật phải khai báo rõ `--queue`, `--queue-pattern` hoặc `--predeclared --exchange/--routing-key` với topology đã kiểm tra. Đây cũng là lý do nên chụp queue/binding definitions trước khi chốt số liệu.

### 6.2. Prefetch, manual ack và batch acknowledgements

Một kết quả PerfTest auto-ack có thể rất cao nhưng không phản ánh consumer Spring AMQP cần commit database mới ack. Ví dụ:

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.manual-ack \
  --producers 1 --consumers 4 \
  --size 4096 -f persistent \
  --rate 500 \
  --qos 100 \
  --multi-ack-every 50 \
  --confirm 200 \
  -z 120 --id manual-ack-01
```

Lệnh trên **không có `--auto-ack`**: manual ack được dùng, và consumer có thể ack theo batch 50. Dùng `--multi-ack-every 1` để so với ack từng message. Batch ack giúp giảm frame/overhead nhưng **tăng số message có thể redeliver sau consumer crash** trước khi ack được gửi; cần mô hình retry/idempotency tương ứng.

**Lưu ý về so sánh:** Nếu app dùng `@RabbitListener` với prefetch 250 và 12 consumer, benchmark dùng prefetch 1 và chỉ 2 consumer sẽ đo một regime khác. Khi đổi prefetch để tìm tối ưu, giữ nguyên message size, queue type, confirm policy, rate và các biến còn lại.

## 7. Bài thử cơ sở: baseline rồi mới tiến tới workload thật

### 7.1. Baseline tối giản — chỉ để biết môi trường hoạt động

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --producers 1 --consumers 2 \
  --queue perf.lab.baseline \
  --size 1024 \
  --rate 300 \
  -z 60 --id baseline-classic-01
```

Mục tiêu là kiểm connection, đo rates và cách thu metrics. **Không dùng kết quả như số đo production**, vì chưa bật persistent messages, publisher confirms, quorum queue, consumer processing delay hay mô hình nhiều queue.

### 7.2. Bật độ tin cậy giống ứng dụng

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --producers 2 --consumers 4 \
  --queue perf.lab.qq-reliable \
  --quorum-queue \
  --size 4096 --json-body \
  -f persistent \
  --confirm 200 --qos 100 \
  --multi-ack-every 1 \
  --rate 500 \
  -z 300 --id qq-reliable-01
```

Giải thích:

- `--quorum-queue` tạo quorum queue với cấu hình group size theo broker và số node có sẵn; phải kiểm tra **số member thực tế và placement**. Nếu cluster chỉ có một node, bài đo không đại diện 3-member replication.
- `-f persistent` dùng persistent delivery mode; trên quorum queues, dữ liệu được xử lý theo cơ chế durability của queue.
- `--confirm 200` giới hạn **tối đa 200 publish outstanding trước khi xác nhận**, không đặt timeout 200 ms.
- `--qos 100`/`--multi-ack-every 1` mô phỏng consumer manual ack từng message.
- `--rate 500` với 2 producers có offered rate mục tiêu khoảng **1.000 msg/s**, không phải 500 tổng.
- `-z 300` chạy tối đa khoảng 300 giây; dữ liệu đầu pha warm-up cần phân tích riêng.

Lệnh này là bài đo broker gần ứng dụng hơn baseline, **nhưng vẫn chưa có Spring container, JSON deserialization của ứng dụng, database commit, nghiệp vụ, tracing hay hệ thống downstream thật**. Nên bổ sung bước end-to-end khi cần quyết định capacity.

### 7.3. Đọc output thô một cách tỉnh táo

Ví dụ **giả định** về thống kê từng khoảng:

```text
time: 45.000s, sent: 990 msg/s, received: 985 msg/s,
min/median/75th/95th/99th latency: 4/12/18/65/140 ms
```

Không thể kết luận “service xử lý 985 giao dịch/giây” từ dòng này:

1. `sent` là tốc độ publisher client; nếu bật confirms, phải xem **confirmed/nacked/returned** riêng.
2. `received` là số deliveries mà PerfTest consumer nhận, **không phải số database commits**.
3. Latency do PerfTest tính là thời gian giữa publisher/consumer theo cách đóng dấu thời gian và chế độ clock; **không bao gồm** tất cả business stages.
4. Một dòng 1 giây/5 giây không đại diện toàn bộ run; cần percentiles theo steady-state window và nhiều lần lặp.
5. Nếu message fan-out sang nhiều queues, `received > sent` có thể bình thường chứ không mặc nhiên duplicate.

**Nguyên tắc:** Đọc cùng **latency, throughput, backlog, confirms và resource utilization**. Một phép đo đẹp với throughput nhưng backlog tăng không phải trạng thái ổn định.

## 8. Thiết kế kịch bản **nhiều queue** và phân bố tải

Tài liệu RabbitMQ PerfTest cảnh báo benchmark **một queue đơn lẻ** có thể tận dụng CPU của cluster kém và không mô tả workload nhiều queue/tenants thật. Một quorum queue có một leader, còn một cluster với nhiều quorum queues có thể phân bổ leaders và replica I/O qua các node. Đo throughput qua một queue rồi nhân tuyến tính với 100 queues **không đáng tin**.

### 8.1. Phân 24 queues trên cluster lab

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue-pattern 'perf.lab.orders-%02d' \
  --queue-pattern-from 1 --queue-pattern-to 24 \
  --quorum-queue \
  --producers 24 --consumers 48 \
  --size 4096 -f persistent \
  --confirm 200 --qos 100 \
  --multi-ack-every 1 \
  --rate 100 -z 300 --id qq-24-queues
```

**Đọc đúng các con số:**

- 24 queue names được tạo từ `perf.lab.orders-01` đến `perf.lab.orders-24`.
- 24 producers và 48 consumers được phân bổ round-robin lên 24 queues; mô hình gần **1 producer + 2 consumers / queue**.
- `--rate 100` là khoảng 100 msg/s **mỗi producer**, nghĩa là offered rate tổng khoảng **2.400 msg/s** nếu cấu hình/thực tế cho phép.
- Với mỗi queue có hai consumers và message **không fan-out sang nhiều queue**, hai consumers cạnh tranh nhận deliveries của **cùng một queue**; không phải mỗi consumer đều nhận bản copy.
- Mỗi quorum queue cần kiểm tra **group size và leader placement**. Nếu 24 leaders đều ở một node, tài nguyên node đó có thể nóng dù tổng cluster còn headroom.

Khi chỉ muốn đo 24 queues đã tồn tại với topology chính xác kiểu application, khai báo trước bằng hạ tầng ứng dụng rồi dùng `--predeclared`; kiểm tra `--queue-pattern`, queue names và policy trùng khớp. Tránh tạo queue vô tình khác kiểu/arguments dẫn đến `PRECONDITION_FAILED`.

### 8.2. Nhiều queue vẫn chưa mô phỏng fan-out

Nếu production publish `orders.created` qua topic exchange vào **3 queues**, mỗi publish có thể khiến broker ghi ba bản logical delivery (tuỳ queue routing). Một test với 24 queues và mỗi producer đi đến **một** queue không tự thể hiện chi phí fan-out.

```mermaid
flowchart LR
    P["Producer<br/>1 event"] --> X{{"topic exchange<br/>orders.events"}}
    X --> Q1["orders.billing<br/>quorum"]
    X --> Q2["orders.analytics<br/>quorum"]
    X --> Q3["orders.audit<br/>quorum"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Analytics consumer"]
    Q3 --> C3["Audit consumer"]
```

Để benchmark fan-out, **khai báo exchange, bindings và queues trước**, sau đó publisher PerfTest dùng `--predeclared --exchange ... --routing-key ...`. Consumers có thể chạy ở các PerfTest processes khác nhau hoặc dùng ứng dụng thật. Kiểm tra queuing/copies và mandatory returns; publisher confirms chỉ cho biết broker xử lý publish, không cho biết mọi consumer đã hoàn tất nghiệp vụ.

### 8.3. Kiểm tra leader balance và queue placement

Một cluster ba node nhưng hầu hết quorum leaders ở cùng một node có thể có performance profile khác khi leaders trải đều. Trong cả hai trường hợp, **không dùng leader rebalancing trong lúc đo** nếu không phải kịch bản chủ đích. Ghi lại trạng thái trước run:

```bash
# Chạy bởi quản trị viên trên cluster LAB.
rabbitmqctl cluster_status
rabbitmqctl list_queues -p perf_lab name type state

# Kiểm tra từng quorum queue quan trọng (tên ví dụ):
rabbitmq-queues quorum_status --vhost perf_lab perf.lab.orders-01
```

Đừng coi kết quả nhiều queue trên 1 node là bằng chứng capacity của cluster quorum 3 node/3 AZ. Replication và network cross-AZ ảnh hưởng đến disk/network và publisher confirms.

## 9. Mô phỏng **tải biến động** thay vì gửi max speed liên tục

### 9.1. Step/burst rate bằng `--variable-rate`

Flag `--variable-rate` dùng cú pháp `RATE:DURATION` (đơn vị rate là msg/s **mỗi publisher**, duration là giây). Các giai đoạn sẽ **lặp vòng** sau pha cuối nếu bài đo vẫn chạy.

```bash
# Một producer: baseline 500/s trong 180s, burst 1500/s trong 60s,
# rồi recovery 500/s trong 120s; chuỗi lặp nếu chạy lâu hơn.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.burst --quorum-queue \
  --producers 1 --consumers 2 \
  -f persistent --size 4096 --confirm 200 --qos 100 \
  --variable-rate 500:180 \
  --variable-rate 1500:60 \
  --variable-rate 500:120 \
  -z 360 --id burst-500-1500
```

**Thí nghiệm cần trả lời:**

- Broker có đáp ứng đủ 1.500/s trong 60 giây không?
- Nếu consumer throughput thấp hơn producer rate, backlog tăng tối đa bao nhiêu?
- Sau burst, tốc độ xử lý ròng còn lại có đủ **drain backlog** trong SLA không?
- Confirm p99 tăng trong burst hay chỉ tăng khi disk/broker đã đầy?
- Khi trở lại baseline, backlog giảm đều hay bị mắc kẹt do DLQ/retry?

Không chỉ so average cả 360 giây: một hệ thống có thể đạt average nhưng trong 60 giây burst, latency vượt SLO nghiêm trọng.

### 9.2. Phân phối message sizes đúng cách

Nếu muốn thử **thay đổi size theo thời gian**, dùng:

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.sizes --quorum-queue \
  --producers 1 --consumers 2 \
  --confirm 200 -f persistent \
  --variable-size 1024:120 \
  --variable-size 8192:120 \
  --variable-size 65536:60 \
  -z 300 --id size-phases
```

**Nhưng** profile thực có 70% 1 KiB + 25% 8 KiB + 5% 64 KiB **cùng lúc**, không phải lần lượt. Để mô phỏng gần hơn, dùng **ba PerfTest processes**, mỗi process một size, rate tương ứng:

| Process | Size | Offered rate nếu tổng mục tiêu 2.000/s |
| --- | ---: | ---: |
| A | 1 KiB | 1.400 msg/s |
| B | 8 KiB | 500 msg/s |
| C | 64 KiB | 100 msg/s |

Ví dụ các lệnh phải chạy **đồng thời**, với queue/exchange routing phù hợp và không tạo ra ba nhóm message ngoài ý muốn:

```bash
# Terminal A:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-small --producers 1 --consumers 1 \
  --size 1024 --rate 1400 -f persistent --confirm 200 \
  -z 300 --id mix-small

# Terminal B:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-medium --producers 1 --consumers 1 \
  --size 8192 --rate 500 -f persistent --confirm 200 \
  -z 300 --id mix-medium

# Terminal C:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.mix-large --producers 1 --consumers 1 \
  --size 65536 --rate 100 -f persistent --confirm 200 \
  -z 300 --id mix-large
```

**Độ trung thực của mô hình:** Ba queues khác nhau thay đổi leader/consumer scheduling so với **một queue chứa message hỗn hợp**. Nếu production dùng một queue trộn kích thước, tốt hơn là **ba publishers đi vào cùng một topology đã khai báo** (`--predeclared` và exchange/routing key/queue dùng chung) và một tập consumers riêng. Tắt producer/consumer mặc định không phù hợp để không làm tăng số consumers so với thực tế. Đây là điểm phải ghi rõ trong báo cáo.

### 9.3. Random JSON và body từ fixture

```bash
# PerfTest tự chuẩn bị JSON payloads; body ~16 KiB.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.json \
  --json-body --size 16000 \
  --producers 1 --consumers 1 \
  --rate 300 -f persistent --confirm 200 \
  -z 180 --id json-16k
```

PerfTest tạo trước một **pool** JSON payloads và tái sử dụng chọn ngẫu nhiên để tốc độ tạo dữ liệu không làm méo benchmark. Có thể điều chỉnh `--body-count` và `--body-field-count` khi cần tăng độ đa dạng, nhưng **pool quá lớn + payload lớn** có thể làm chính **load generator** cạn memory/GC.

Nếu dữ liệu production có cấu trúc phức tạp, dùng JSON fixture **giả đã loại PII**, chuẩn bị sẵn từ nguồn được phép:

```bash
# orders-a.json/orders-b.json là fixture tự tạo từ trước, không phải file
# worker tạo trong repository lúc soạn bài.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.json-fixture \
  --body orders-a.json,orders-b.json \
  --body-content-type application/json \
  --producers 1 --consumers 1 \
  -f persistent --confirm 200 --rate 300 \
  -z 180 --id json-fixture-01
```

Nếu tách **publisher-only** và **consumer-only** thành hai PerfTest processes, tài liệu yêu cầu cấu hình `--body` hoặc `--json-body` tương ứng ở phía consumer để PerfTest biết cách trích timestamp đo latency. Đừng tưởng consumer deserialization, Jackson validation, signature verification hay database write đã được benchmark chỉ vì payload là JSON.

### 9.4. Simulate consumer chậm

`--consumer-latency` mô phỏng processing delay cố định theo **microseconds**, còn `--variable-latency` cho các giai đoạn chậm khác nhau:

```bash
# Giả lập mỗi delivery tốn khoảng 10 ms ở consumer, không thực sự gọi DB.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.slow-consumer --quorum-queue \
  --producers 1 --consumers 4 \
  -f persistent --size 4096 --confirm 200 \
  --rate 500 --qos 100 --multi-ack-every 1 \
  --consumer-latency 10000 \
  -z 300 --id slow-consumer-10ms
```

Với bốn consumers, nếu mỗi consumer **xử lý tuần tự** 10 ms/message thì capacity lý thuyết sơ bộ khoảng 4 × (1/0,010) = **400 messages/s**, chưa tính network, ack và scheduler. Producer cố 500/s sẽ làm backlog tăng nếu không có scaling hoặc throttling.

Đây là một phép tính để dự báo hiện tượng, **không phải throughput đo được**. PerfTest consumer delay là synthetic: nó không mô phỏng connection pool DB, contention, remote API timeouts, GC, transaction rollbacks hoặc duplicate-idempotency checks. Dùng ứng dụng consumer thật cho capacity acceptance.

### 9.5. Không dùng `--variable-size` để giả lập độ đa dạng bản ghi đồng thời

Một ứng dụng nhiều tenants thường có payload nhỏ/lớn xen kẽ và workload skew. Biến kích thước theo từng pha có thể làm kết quả nhảy theo thời gian, nhưng nó **không cho thấy head-of-line blocking do message lớn xen với nhỏ** trong cùng queue hoặc consumer. Muốn test điểm này phải tạo concurrent size mix và giữ đúng queue routing.

## 10. Producer-only, consumer-only và đo backlog/drain

Một lỗi vận hành phổ biến là chỉ thử `sent ≈ received` khi queue rỗng. Khi consumer thật dừng 10 phút hoặc DB chậm, queue có thể chứa hàng triệu messages, disk index và delivery latency thay đổi.

### 10.1. Pre-populate một queue với message persistent

```bash
# Tạo tối đa 100.000 message 4 KiB, KHÔNG khởi động consumer.
# Dùng -C để giới hạn số messages, tránh test chạy vô hạn.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.backlog --quorum-queue \
  --producers 1 --consumers 0 \
  -f persistent --size 4096 --confirm 200 \
  --rate 500 -C 100000 \
  -z 300 --id backlog-fill
```

Tài liệu PerfTest dùng `-C` cho giới hạn **số message publish**, `-z` cho **thời gian** và `-D` cho giới hạn số **message được consume**. Không đặt số published thấp hơn số consumed cần đạt mà thiếu timeout, vì consumer có thể chờ mãi lượng message không bao giờ được publish.

Trên production-like staging, kiểm tra disk free và queue length trước khi pre-populate. Với 100.000 × 4.096 bytes, payload **chưa tính metadata, quorum replication hoặc index** đã khoảng **409,6 MB** (đơn vị thập phân); ba replica có thể tiêu thụ nhiều hơn và chưa tính overhead. Không dùng kích thước body nhân số message như dự báo disk cuối cùng.

### 10.2. Chạy consumer-only để đo tốc độ drain

```bash
# Queue đã tồn tại và có backlog, không được tự khai báo lại kiểu khác.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared \
  --queue perf.lab.backlog --quorum-queue \
  --producers 0 --consumers 4 \
  --qos 100 --multi-ack-every 1 \
  -z 300 --id backlog-drain
```

**Giám sát:** `messages_ready`, `messages_unacknowledged`, consumer delivery/ack rate, queue disk usage và memory usage trước/sau. Khi một queue có quorum member lag hoặc disk pressure, drain throughput của backlog lớn có thể khác throughput lúc queue gần rỗng.

### 10.3. Drain khi producer vẫn chạy

Đặt:

```text
arrival_rate λ = số queue copies mới/s
service_rate μ = tổng messages đã xử lý và ack/s
backlog_change ≈ λ - μ

Nếu μ > λ:
  drain_time ≈ existing_backlog / (μ - λ)
```

Ví dụ producer đưa 2.000 deliveries/s vào queue, consumer ack 2.500/s ổn định và backlog ban đầu 150.000 messages, thời gian drain lý thuyết ≈ 150.000 / 500 = **300 giây**. Nếu consumer chỉ đạt 2.000/s, backlog **không giảm**. Nếu service rate giảm khi disk đầy, phép tính trở nên quá lạc quan.

Đây là **ước lượng steady-state**, không thay log thực nghiệm: fan-out, retry/requeue, queue dead-letter, consumer crashes, warm-up và resource alarms làm `λ` và `μ` thay đổi. Khi báo cáo phải dùng **observed drain slope** và latency thực tế.

## 11. Thu thập metrics: **PerfTest**, **broker** và **ứng dụng** là ba nguồn khác nhau

Một report tốt cần quan sát cả **tải yêu cầu**, **tải thực sự đạt**, **latency** và **resource health**. PerfTest có metrics của chính client, RabbitMQ Prometheus exporter có metrics của broker, còn Java/Spring application thật cần metrics consumer/business riêng.

### 11.1. PerfTest Prometheus exporter

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue perf.lab.metrics --quorum-queue \
  --producers 2 --consumers 4 \
  --rate 300 --size 4096 \
  -f persistent --confirm 200 --qos 100 \
  -z 300 --id metrics-run-01 \
  --metrics-prometheus \
  --metrics-prometheus-port 8090
```

Theo tài liệu PerfTest 2.26.0, khi bật `--metrics-prometheus`, công cụ mở một HTTP exporter trên port **8080 mặc định**, path `/metrics`. Ví dụ đổi thành 8090 để tránh xung đột:

```bash
curl --fail http://localhost:8090/metrics

# Xem chính xác các metric options đang có:
java -jar perf-test.jar --metrics-help
```

PerfTest cung cấp metrics về **published, confirmed, nacked, returned, consumed, message latency và publisher confirm latency** khi cấu hình phù hợp, cùng tùy chọn JVM/client metrics. **Tên series cụ thể có thể thay đổi theo version/exporter**, vì thế kiểm tra `/metrics` của chính process thay vì đoán suffix hoặc dùng dashboard copy chưa xác nhận.

**Không nhầm exporter này với RabbitMQ broker:** `8090/metrics` thuộc **load generator**, còn plugin `rabbitmq_prometheus` của broker thường dùng **15692/metrics** (nếu chưa đổi cấu hình). PerfTest báo “sent” không đồng nghĩa broker báo “confirmed”, cũng không chứng minh consumer đã commit database.

### 11.2. Broker Prometheus

```bash
# Trên RabbitMQ cluster LAB, khi admin cho phép:
rabbitmq-plugins enable rabbitmq_prometheus

# Scrape mỗi broker node:
curl --fail http://rabbit-a1.lab:15692/metrics
```

Các nhóm nên theo dõi:

| Tầng | Chỉ số/quan sát | Dùng để kết luận gì? |
| --- | --- | --- |
| Node | CPU, Erlang process/scheduler, RAM, disk free, file descriptors | Tài nguyên sắp chạm trần? |
| Network | Throughput bytes/s, RTT giữa nodes, TCP retransmit | Bandwidth/packet loss có giới hạn? |
| Connections/channels | Count, churn, blocked/unblocked connections | Load generator/ứng dụng có tạo quá nhiều connection? |
| Exchange | Publish/confirm/unroutable returned/dropped | Routing và broker acceptance có đúng? |
| Queue | `messages_ready`, `messages_unacknowledged`, ingress/egress rate | Backlog có tăng, consumer có chậm? |
| Quorum queue | Leader/member count, replication và rafts state/health | Có node lag/election ảnh hưởng confirms không? |
| Persistence | Disk I/O, fsync latency, queue storage usage | Persistent/quorum bottleneck có ở disk không? |
| Alarms | Memory/disk resource alarm, blocked publisher | Broker đang tự bảo vệ, throughput không còn bình thường |

Không khẳng định mỗi đại lượng đều có sẵn dưới **một tên Prometheus metric cố định**. Một số cần kết hợp RabbitMQ exporter, node exporter, cloud storage metrics và `rabbitmq-diagnostics`. Đối với chi tiết per-queue/per-exchange, ưu tiên `/metrics/detailed` theo family cần thiết thay vì luôn bật `/metrics/per-object` trên cụm lớn.

### 11.3. Lệnh chẩn đoán tối thiểu

```bash
# Tất cả lệnh sau chỉ chạy trên broker LAB được cấp quyền:
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name user vhost channels state
rabbitmqctl list_queues -p perf_lab \
  name type messages_ready messages_unacknowledged consumers
```

Trước và sau mỗi run, chụp trạng thái queue/cluster. Nếu `messages_ready` chưa quay về baseline và mục tiêu là steady-state-empty-queue, không thể so hai lần chạy như thể cùng điều kiện.

### 11.4. Prometheus scrape config mẫu

```yaml
scrape_configs:
  - job_name: perftest-load-generator
    static_configs:
      - targets:
          - loadgen-01.internal:8090

  - job_name: rabbitmq-brokers
    static_configs:
      - targets:
          - rabbit-a1.internal:15692
          - rabbit-b1.internal:15692
          - rabbit-c1.internal:15692
```

Đây là ví dụ cấu trúc. Network/firewall/TLS cần cấu hình theo hạ tầng thật; không mở metrics công khai. Nếu chạy nhiều PerfTest processes, cho mỗi exporter một port/host khác nhau và scrape **tất cả**; tránh ghi đè hoặc lẫn series. Cần có label `scenario`/`run_id`/`environment` ở tầng scrape hoặc dashboard để không gộp số đo của các thử nghiệm khác nhau.

### 11.5. PerfTest client có thể là bottleneck

Khi số producers/consumers rất lớn, PerfTest có thể cạn **OS file descriptors**, **native threads**, heap/GC hoặc network NIC trước broker. Tài liệu chính thức mô tả mỗi producer/consumer có chi phí connection/thread đáng kể trong cấu hình mặc định. Có thể chia tải ra **nhiều PerfTest processes/hosts**, dùng `--heartbeat-sender-threads`, `--producer-scheduler-threads`, `--consumers-thread-pools` hoặc `--netty-threads` theo đúng workload và phiên bản.

Ví dụ dành cho **rất nhiều client tốc độ thấp**, không phải cần thiết cho 1–4 producers:

```bash
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --queue-pattern 'perf.lab.iot-%d' \
  --queue-pattern-from 1 --queue-pattern-to 100 \
  --producers 100 --consumers 100 \
  --publishing-interval 5 \
  --producer-random-start-delay 30 \
  --heartbeat-sender-threads 10 \
  --consumers-thread-pools 10 \
  -z 300 --id iot-low-rate
```

Trong trường hợp `--publishing-interval 5`, mỗi publisher phát một message sau khoảng 5 giây (tốc độ lý thuyết khoảng 0,2 msg/s/client), thay vì cố tối đa throughput. Nếu dùng khoảng lấy mẫu quá ngắn với publishers chậm, số msg/s có thể nhảy về 0 rồi tăng theo mỗi mẫu; điều chỉnh PerfTest `--interval` để tránh diễn giải sai.

**Chẩn đoán client bottleneck:** Nếu `offered_rate` được cấu hình 8.000/s nhưng PerfTest chỉ gửi 3.000/s trong khi CPU broker thấp, đừng kết luận broker chỉ chịu được 3.000/s. Kiểm CPU/GC/threads/network của load generator, số connections và actual send loop trước khi tăng broker resources.

## 12. Đọc kết quả: **offered, achieved, confirmed, consumed và latency**

Các thuật ngữ cần dùng chính xác trong báo cáo:

| Ký hiệu | Định nghĩa | Ví dụ |
| --- | --- | --- |
| `λ_target` | Tốc độ **yêu cầu** theo flag `--rate` | 2.000 msg/s |
| `λ_sent` | Tốc độ publishers thực sự gửi `basic.publish` | 1.950 msg/s |
| `λ_confirmed` | Tốc độ broker trả publisher confirms ACK | 1.900 msg/s |
| `λ_routed` | Tốc độ publish đã route thành công theo contract | Có thể thấp hơn ACK nếu có returns |
| `λ_delivered` | Tốc độ broker giao tới consumers | Có thể cao hơn sent nếu fan-out/redelivery |
| `μ_acked` | Tốc độ consumers ack deliveries | Không phải business commits nếu PerfTest chỉ ack |
| `Q_ready` | Messages nằm chờ consumers | Có thể tăng trong overload |
| `Q_unacked` | Messages đã giao nhưng chưa ack | Phụ thuộc prefetch/concurrency |
| `L_confirm` | Thời gian send→publisher confirm | Liên quan publisher durability |
| `L_delivery` | Latency PerfTest đo từ producer tới consumer | Phụ thuộc clock và cách timestamp |
| `L_business` | Event created→business DB commit | Chỉ đo bằng app thật hoặc tracing end-to-end |

**Không cộng/trừ bừa bãi:** `λ_sent-λ_confirmed` tại một thời điểm có thể chỉ là **in-flight confirms**, không phải mất message. Returns có thể đồng thời được ACK. Consumer deliveries có thể có redelivery do crash; DLQ/retry tạo thêm traffic. Hãy lấy **message IDs/audit** khi cần kết luận toàn vẹn dữ liệu.

### 12.1. Latency trên cùng process và nhiều process

PerfTest mặc định dùng timestamp dựa trên `System.nanoTime()` trong message để đo latency. Giá trị này **chỉ có ý nghĩa khi producer và consumer chạy trong cùng JVM/process**.

Khi tách producer/consumer sang hai máy hoặc hai PerfTest processes, thêm `--use-millis` **ở cả hai bên**:

```bash
# Máy A / process publisher-only. Topology đã được khai báo từ trước.
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared --queue perf.lab.shared \
  --producers 1 --consumers 0 \
  --size 4096 -f persistent --confirm 200 \
  --rate 300 --use-millis \
  -z 180 --id producer-a

# Máy B / process consumer-only:
java -jar perf-test.jar --uri "$PERFTEST_AMQP_URI" \
  --predeclared --queue perf.lab.shared \
  --producers 0 --consumers 1 \
  --qos 100 --use-millis \
  -z 180 --id consumer-b
```

`--use-millis` dùng millisecond precision và **cần đồng bộ đồng hồ** (NTP/chrony) giữa các máy. Nếu clock lệch 50 ms, một message thực mất 20 ms có thể bị tính thành giá trị vô nghĩa. Với workload latency thấp mức microsecond, phép đo cross-host trên `currentTimeMillis` có giới hạn phân giải; không hứa đo sub-millisecond chính xác chỉ nhờ đồng bộ NTP.

Nếu dùng `--body`/`--json-body` trong bài đo tách process, cần cung cấp tùy chọn body tương ứng cho consumer để nó biết cách trích timestamp đúng. Nếu những message do **ứng dụng ngoài PerfTest** phát, PerfTest không mặc nhiên biết timestamp format để đo message latency.

### 12.2. Little's Law cho outstanding confirms

Ở trạng thái gần ổn định, định luật Little cho một hệ thống xác nhận publish:

```text
L ≈ λ × W

L = outstanding messages trung bình
λ = throughput confirmed (messages/second)
W = mean time from publish to confirmation (seconds)
```

Ví dụ nếu throughput ổn định `λ=2.000 msg/s`, **mean** confirm latency `W=0,08 s` thì outstanding trung bình khoảng **160 messages**. Dùng `--confirm 200` có headroom rất nhỏ nếu p95/p99 tăng. Tăng window có thể tăng throughput khi bị giới hạn do mạng, nhưng cũng làm tăng message in-flight/heap và lượng kết quả UNKNOWN khi connection rơi.

**Lưu ý:** Đây là **mean**, không được lấy p99 trực tiếp thay mean vào định luật Little. Nó mô tả workload ổn định, không thay thế mô phỏng burst và failure windows.

### 12.3. Vì sao p95/p99 quan trọng hơn chỉ một average?

Ví dụ **giả định**:

| Tải mục tiêu | Achieved confirmed | p50 confirm | p95 confirm | p99 confirm | Backlog sau 10 phút |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1.000/s | 990/s | 8 ms | 20 ms | 55 ms | 0 |
| 2.000/s | 1.980/s | 12 ms | 45 ms | 120 ms | 0 |
| 3.000/s | 2.970/s | 25 ms | 150 ms | 360 ms | 0 |
| 4.000/s | 3.400/s | 70 ms | 680 ms | 1.400 ms | Tăng liên tục |

Nếu SLO p99 xác nhận ≤ 250 ms, test 3.000/s **không đạt** dù throughput gần mục tiêu. Test 4.000/s còn cho thấy saturation vì attempted rate tăng nhưng confirmed throughput không theo kịp, latency và backlog cùng tăng. Không chọn “maximum observed throughput” làm capacity hoạt động bình thường.

Với reporting, ưu tiên histogram cho p95/p99; không lấy trung bình của các p99 theo node/interval rồi tuyên bố đó là p99 toàn workload. PerfTest output định kỳ có thể giúp quan sát sự thay đổi, còn Prometheus histogram cần tổng hợp bucket trong **steady-state window**.

### 12.4. SLO theo nhiều tiêu chí

Một kịch bản được xem là đạt chỉ khi **cùng lúc**:

1. Confirm/return/NACK/timeout outcomes đáp ứng chính sách loss/routing.
2. Achieved throughput đạt yêu cầu tải trong giai đoạn đo.
3. Confirm latency và delivery latency thỏa p95/p99 SLO tương ứng.
4. Backlog không tăng kéo dài ở steady state; nếu có burst, drain trong giới hạn cam kết.
5. Node CPU, disk I/O, memory, file descriptors, network và quorum health vẫn có headroom.
6. Khi tắt một node theo failure model, ứng dụng vẫn recover trong mục tiêu RTO/RPO.

Điểm cao nhất thỏa tất cả tiêu chí là **sustainable capacity** cho topology và cấu hình đã đo. Nếu thay queue type, disk, node count hoặc app consumer logic, phải kiểm thử lại trước khi ngoại suy.

## 13. Phương pháp thử nghiệm có khả năng tái lập

Một kết quả capacity chỉ đáng tin khi có thể **lặp lại trên cùng điều kiện** và giải thích những biến đã thay đổi.

### 13.1. Ba giai đoạn đo

| Giai đoạn | Ví dụ duration | Việc làm | Có đưa vào báo cáo steady-state? |
| --- | --- | --- | --- |
| **Warm-up** | 2–5 phút | Khởi tạo connection/channel/queue, JVM JIT/GC, disk/OS cache ổn định | Thường **không** |
| **Steady state** | 10–30 phút hoặc theo SLO | Đo throughput, histograms, backlog slope, resource usage | **Có** |
| **Cool-down/drain** | Đến khi queue về trạng thái mục tiêu | Giảm/dừng publish, kiểm backlog và node recover | Báo riêng |

Các khoảng thời gian trên là **gợi ý thiết kế bài đo**, không phải yêu cầu bắt buộc của PerfTest. Với soak test tìm memory leak, thời gian có thể cần hàng giờ; với burst 30 giây, độ phân giải metrics phải nhỏ hơn một phút để nhìn thấy biến động.

**Lưu ý triển khai:** Lệnh `-z 300` chỉ giới hạn **toàn bộ run**. Nó **không tự đánh dấu** phút đầu là warm-up và tự loại khỏi thống kê. Người đo cần phân tách cửa sổ trong Prometheus/Grafana hoặc công cụ phân tích, giữ nguyên nguồn timestamps.

### 13.2. Kiểm soát biến và lặp lại

Một lần chạy A/B có thể khác nhau do node nóng, JVM JIT, page cache, disk compaction, network contention hoặc queue backlog từ lần trước. Nên:

1. Ghi lại **versions và effective config** của broker, PerfTest, JDK/Erlang/OTP, OS/kernels/container limits.
2. Pin **queue type, durability, quorum member count, leader placement, policies**.
3. Giữ nguyên **host generator**, CPU/memory limits, NIC, LB routing và TLS settings.
4. Giữ cùng **payload sizes/distribution, rate profile, confirms, acknowledgements, consumer count và prefetch** khi thử một biến mới.
5. Chạy **ít nhất vài lần lặp độc lập** theo khả năng lab, lấy median/p95 và khoảng biến động giữa các runs.
6. Sắp xếp thứ tự A/B luân phiên nếu cache/thermal/compaction có thể tạo thiên lệch.
7. Kiểm tra **backlog ban đầu**: queue sạch cho test clean-state, còn test backlog phải được prepopulate đúng số lượng.
8. Ghi cả kết quả **không đạt** và lý do (resource alarm, lỗi reconnect, generator maxed-out); không chỉ giữ lần chạy đẹp nhất.

### 13.3. Một biến tại một thời điểm

**Thử prefetch:**

| Run | Prefetch | Những biến giữ nguyên |
| --- | ---: | --- |
| A | 20 | 3 quorum members, 2 producers, 4 consumers, 4 KiB, confirms 200, persistent |
| B | 100 | Như A |
| C | 500 | Như A |

Đừng đồng thời đổi prefetch, số consumer, message size và disk type rồi kết luận “prefetch 500 nhanh hơn” — thí nghiệm không cô lập được nguyên nhân. Khi tối ưu theo nhiều tham số, có thể dùng factorial design, nhưng phải ghi và phân tích từng factor/interactions.

### 13.4. Test ở mức tải thực tế, không chỉ “tối đa chịu đựng”

Một **open-loop load generator** đặt rate cố định giúp phát hiện queueing và backlog khi hệ thống không theo kịp. Nếu generator tự chậm theo broker/connection, achieved send rate giảm, khiến latency nhìn tương đối tốt nhưng workload không được phục vụ đúng tốc độ yêu cầu. Điều này là một dạng **coordinated omission** khi diễn giải latency dưới overload.

Để hạn chế:

- Luôn ghi **target offered rate và actual send/confirm rate** cạnh latency.
- Xem **missed/late scheduled publishes**, queue growth và client CPU nếu có metric phù hợp.
- Dùng rate target theo workload thực, cố định khoảng đo thay vì chỉ chạy “as fast as possible”.
- Nếu generator không thể giữ rate, dùng nhiều máy/phân tải; không giải thích rằng broker đã đáp ứng rate đã đặt.
- Với consumer latency cần phân biệt **synthetic sleep** và thời gian xử lý nghiệp vụ; đo thêm application end-to-end khi cần.

PerfTest đủ mạnh để cung cấp baseline, nhưng việc lựa chọn thống kê và acceptance criteria vẫn là trách nhiệm người thiết kế bài thử.

## 14. Quy hoạch dung lượng từ số liệu PerfTest

Để ước lượng quy mô broker, cần hiểu cả **số message**, **bytes**, **copies**, **replication**, **backlog** và **độ bền**.

### 14.1. Tính traffic bytes thực tế

Ví dụ profile ở phần 4:

```text
70% message: 1 KiB
25% message: 8 KiB
 5% message: 64 KiB

Weighted mean payload size =
    0.70 * 1 + 0.25 * 8 + 0.05 * 64
  = 5.9 KiB / logical event
```

Nếu có `2.000 logical events/s` và trung bình `1,3 queue copies/event`:

```text
Ingest payload throughput:
  2,000 * 5.9 KiB = 11,800 KiB/s ≈ 11.52 MiB/s

Queue copy payload throughput (ước lượng):
  2,000 * 1.3 * 5.9 KiB = 15,340 KiB/s ≈ 14.98 MiB/s
```

Các số này chỉ là **dung lượng payload**, chưa tính AMQP frame/properties, queue metadata, message store/index, Raft log, fsync, disk compaction, retransmits, headers, TLS và overhead do replication. **Không lấy 14,98 MiB/s nhân một hằng số rồi coi là disk IOPS thực.**

Với quorum queue ba members, cùng dữ liệu sẽ tham gia replication qua nhiều nodes, nhưng chi phí network/disk tùy leader placement, compression, batching, queue implementation và chính sách lưu trữ. Đo **disk bytes written, IOPS, fsync latency và inter-node bytes** thực tế.

### 14.2. Ước lượng backlog capacity

Giả sử một hệ thống có `λ=2.000 events/s`, fan-out `1,3`, và **không consumer nào xử lý trong 15 phút**:

```text
queue deliveries accumulating ≈ 2,000 * 1.3 * 900
                              = 2,340,000 queue copies

payload-only backlog ≈ 2,340,000 * 5.9 KiB
                    ≈ 13.2 GiB
```

Đây **không** phải dung lượng disk cần provision. Với quorum 3-member replication, disk overhead, persisted indexes/metadata, retention/DLX, headroom và disk alarms, nhu cầu có thể lớn hơn đáng kể. Hãy đo các queue thật theo kịch bản backlog với **dung lượng disk giám sát liên tục** và dừng trước khi chạm alarm.

### 14.3. Headroom tính theo kịch bản mất node

Giả sử cluster ba node, mỗi node bình thường khoảng 50–60% mức sử dụng tài nguyên chi phối. Khi một node bị mất, quorum queue còn hai members có thể dồn leadership và I/O, và client reconnect tới những node còn lại. **Không thể suy ra** ba node chạy bình thường 60% thì mất một node vẫn an toàn, vì bottleneck có thể chuyển sang disk, network, CPU, memory hoặc LB.

Một bài capacity đúng cần:

- Chạy **normal steady state** tại peak mục tiêu.
- Giữ load tương tự, **dừng một follower** và đo throughput/latency.
- Khôi phục, sau đó dừng **leader** để đo election/recovery.
- Kiểm tra **two remaining members still have quorum**, disk capacity và app reconnect.
- Xác định khả năng **nhận traffic trong degraded mode** phù hợp RTO/RPO; phục hồi node rồi kiểm replica catch-up.

Nếu hệ thống chỉ đạt 4.000/s khi đủ ba node nhưng giảm còn 1.800/s khi mất một node và SLO yêu cầu 3.000/s, cluster **chưa đủ headroom** dù điểm peak benchmark có vẻ cao.

### 14.4. “Bao nhiêu queue thì cần bao nhiêu node?”

Không có quy tắc một node cho X queues chính xác cho mọi RabbitMQ deployment. Một queue ít message khác rất xa một queue hot 20 MiB/s, quorum 5-member khác 3-member, và 100 queues với 100 consumers khác 1.000.000 queues không consumer.

Nên đo:

1. Nhu cầu message copies/s và bytes/s.
2. Số queue hot/cold và phân bố leaders/followers.
3. Concurrency/prefetch/ack batching.
4. Disk IOPS, bandwidth, CPU, memory và file descriptors.
5. Sự phân bố trên AZ và **nút hẹp nhất** khi một node down.
6. Backlog tối đa trong sự cố và tốc độ drain.

Đối với queue có retry/DLQ, tính thêm traffic từ **redelivery và dead-letter**. Không giả định tất cả queue đều có workload giống nhau; nên có một số “hot queues” trong thử nghiệm nếu production có skew theo tenant hoặc routing key.

## 15. Test failover và độ tin cậy dưới tải

Capacity trong điều kiện node khỏe 100% là chưa đủ cho hệ thống yêu cầu HA. Các kịch bản sau **chỉ thực hiện trên cluster lab**, có quy trình restart/rollback, không xóa persistent volume:

| Kịch bản | Cách chuẩn bị | Điều cần đo |
| --- | --- | --- |
| Mất một follower quorum | 3-member quorum ở 3 AZ, load steady | Confirm tail latency, throughput, leader/member health |
| Mất leader | Xác định leader trước rồi stop node | Leader election, reconnect, pending confirms, recovery time |
| Network RTT tăng | Fault injection trên đường app↔broker hoặc inter-node lab | p99, timeout, retransmit, queue growth |
| Consumer down 5–15 phút | Publish tiếp, giữ backlog | Disk growth, flow control, drain time |
| Consumer DB/REST chậm | Dùng app thật hoặc `--consumer-latency` synthetic | Ready/unacked, ack throughput, retry/DLQ |
| Cluster rolling upgrade | Thay từng node trong lab | Headroom trong degraded mode, no lost confirms |
| Broker memory/disk alarm | Simulation an toàn, không ép production disk đầy | Blocked publisher, reconnect/backpressure, alerting |
| Publisher mất connection trước confirm | Giữ event IDs để replay | UNKNOWN, duplicates và consumer idempotency |

### 15.1. Publisher confirm mất không chứng minh message mất

```mermaid
sequenceDiagram
    participant P as PerfTest / Publisher
    participant Q as RabbitMQ Quorum
    participant C as Consumer
    P->>Q: Publish E1
    Q->>Q: Replicate to majority
    Q--xP: Confirm ACK bị mất do link lỗi
    Note over P: Outcome UNKNOWN
    P->>Q: Retry E1 sau reconnect
    Q->>C: Delivery E1 (lần 1)
    Q->>C: Delivery E1 (lần 2)
    C->>C: Inbox dedupe theo eventId
```

PerfTest có thể đo throughput/latency và confirm failures, nhưng **không thay thế** một bài test application với **stable event IDs, outbox, consumer inbox, transaction commit và business assertion**. Nếu mất confirm rồi publisher retry, một logical event có thể được publish hai lần. Cần chống xử lý trùng ở consumer.

### 15.2. Thời gian hồi phục và RPO/RTO

Khi leader failover, không chỉ hỏi “sau 15 giây broker lại nhận message chưa?” mà cần đo:

- Từ lúc sự cố xảy ra tới lúc **app publisher nhận confirm bình thường** (client-visible recovery).
- Các message đã confirm trước sự cố có còn ở queue theo điều kiện chịu lỗi được thiết kế không?
- Các attempt UNKNOWN được reconcile/retry thế nào?
- Consumer reconnect/re-ack, redeliveries và DLQ có gây business duplicate không?
- Sau khi node quay lại, replication catch-up có làm p99 latency/throughput xuống thấp kéo dài không?

Nếu kịch bản có two-node simultaneous failures trên queue chỉ ba members, có thể mất quorum; **không dùng destructive recovery chỉ để bài đo qua**. Đợi restore node/data đúng runbook.

### 15.3. Network topology gần production

Một generator chạy **cùng host** với broker có RTT thấp khác với app ở AZ khác. Nếu production dùng TLS qua LB và RabbitMQ quorum replication giữa ba AZ, benchmark phải phản ánh:

- Điểm đặt producers và consumers (same AZ, different AZ, cross-region).
- Tên DNS/LB endpoints, idle timeout, TLS cipher/key material.
- Inter-node network latency và availability domain.
- Storage latency/throttling của cloud volume.
- Số client connections, reconnect behavior và cluster leader distribution.

Nếu vì ngân sách chỉ có một cluster single-node lab, ghi rõ kết quả chỉ là **sanity/baseline**, không hợp lệ để quyết định khả năng chịu lỗi quorum/AZ.

## 16. Kết hợp PerfTest với Java/Spring AMQP để đo gần hệ thống thật

PerfTest hữu ích để tách **độ lớn broker** khỏi **độ lớn application**. Nhưng khi SLO tính theo “từ HTTP order accepted đến invoice được ghi DB”, cần ít nhất một vòng đo dùng các thành phần ứng dụng thật.

### 16.1. Cấu hình so sánh đúng giữa PerfTest và Spring AMQP

| PerfTest | Spring AMQP / Java app | Điều đối chiếu |
| --- | --- | --- |
| `--producers N` | Replica × số publisher threads/channels | Concurrency thực không nhất thiết bằng HTTP request threads |
| `--confirm N` | Correlated publisher confirms và bounded outstanding requests | Confirm latency/timeout/backpressure |
| `--size`, `--body` | Jackson MessageConverter và DTO schema | Kích thước body/headers, CPU serialization |
| `--quorum-queue` | `x-queue-type=quorum` + policy | Group size, leaders, member placement |
| `--consumers N` | `@RabbitListener` concurrency | N consumer instances nhận delivery |
| `--qos N` | `prefetch` / container QoS | In-flight deliveries |
| `--multi-ack-every` | Listener ack mode, batch ack nếu được cấu hình | Ack timing, redelivery window |
| `--consumer-latency` | DB transaction, REST latency, CPU handling | Synthetic delay ≠ transaction contention |
| `--rate` | Scheduled command/event generation | Offered load và app throughput |
| PerfTest latency | App metrics/tracing & outbox timestamps | Producer→consumer ≠ business E2E |

Một Spring Boot consumer có thể dùng:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: perf_lab
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        concurrency: 4
        max-concurrency: 4
        prefetch: 100
        acknowledge-mode: auto
```

Ở đây `acknowledge-mode: auto` của Spring AMQP **khác** RabbitMQ Java Client `autoAck=true` hoặc PerfTest `--auto-ack`: Spring listener container ACK sau khi listener xử lý thành công theo cấu hình, không phải broker coi message đã xử lý ngay lúc giao. Khi listener gọi service có transaction DB, cần xem commit/rollback và error handler của ứng dụng trước khi diễn giải “business processed”.

**Không dùng ví dụ này như một manifest production hoàn chỉnh:** credentials/TLS, retry/DLQ, concurrency thread pools, `RabbitTemplate` confirm callback và transaction boundaries cần được quản trị riêng.

### 16.2. Dùng PerfTest làm **publisher-only**, chạy real Spring consumer

Đây là bài thử phù hợp khi nghi vấn **database/handler** là bottleneck:

1. Khởi động RabbitMQ staging với topology queue/exchange giống production.
2. Khởi động Spring Boot consumer thật, kết nối **chỉ** vào vhost/queue benchmark, có test database riêng.
3. Dùng PerfTest `--producers N --consumers 0 --predeclared` gửi message có schema fixture mà listener parse được.
4. Đặt offered rate theo từng nấc và quan sát consumer DB commit latency, transaction errors, Hikari pool saturation, retry/DLQ.
5. So `publisher confirm rate` với `consumer business commit rate`; nếu broker có headroom nhưng DB throughput trần, tăng RabbitMQ nodes sẽ không xử lý được nút nghẽn.
6. Dọn staging data sau chạy theo quy trình dữ liệu test và bảo đảm không có side effect ra email/thanh toán/webhook production.

**Lưu ý:** Message JSON ngẫu nhiên từ `--json-body` thường **không** khớp DTO nghiệp vụ. Dùng `--body` với payload fixture hợp lệ và `--body-content-type application/json`, hoặc custom publisher tạo schema có event ID phân biệt. Nếu fixture giống hệt và consumer có idempotency theo `eventId`, sau message đầu mọi message có thể bị dedupe, dẫn tới **benchmark giả nhanh**. Tạo **event IDs khác nhau** theo contract (mà không lộ PII), hoặc dùng một workload generator có hỗ trợ thay đổi ID.

### 16.3. Dùng real producer và PerfTest consumer

Khi nghi vấn **producer Jackson/outbox/confirm callback** là bottleneck, chạy publisher thật vào queue benchmark và PerfTest consumer đọc từ đó. Một cảnh báo quan trọng: PerfTest consumer cần hiểu timestamp format trong message để tính **message latency**; message do ứng dụng khác phát không mặc nhiên chứa đúng timestamp PerfTest yêu cầu. Khi không tương thích, dùng metrics broker cho throughput, publisher confirm timer riêng và app traces để đo E2E, **không báo cáo latency PerfTest giả sai**.

### 16.4. Các giới hạn không được ngoại suy

- PerfTest không tự mô phỏng **retry storm** do consumer exception nếu test không được thiết kế riêng.
- `--consumer-latency 10000` không mô tả sự tăng tail latency khi 50 threads cùng tranh 10 DB connections.
- Thực hiện ack của PerfTest không đồng nghĩa **exactly-once business effect**.
- Một synthetic JSON 16 KiB không tự có header/correlation/schema/decompression costs giống service thật.
- Load generator có thể tự saturate CPU/GC khiến broker “khỏe” nhưng không đạt offered rate.
- Publisher confirm trên broker không chứng minh consumer đã xử lý; báo cáo theo đúng ranh giới.

## 17. Ma trận kịch bản khuyến nghị cho một vòng capacity review

Thay vì tùy hứng chạy một lệnh rồi chụp ảnh throughput, thiết kế ma trận có **mục tiêu, biến giữ cố định, tín hiệu và acceptance criteria**.

| ID | Workload | Biến chính | Chứng cứ cần lưu |
| --- | --- | --- | --- |
| `PT-01` | Smoke, 1 queue classic | Connection, queue declare, basic ack | Tool version, no errors, routes đúng |
| `PT-02` | 1 quorum queue, persistent, confirms, manual ack | Reliability options | Confirm p95/p99, ack rate |
| `PT-03` | 24 quorum queues, cùng tổng offered rate | Số queue/leader spread | Throughput/node utilization |
| `PT-04` | Size 1/8/64 KiB theo weighted mix | Payload bytes | Network/disk and p99 |
| `PT-05` | 4 nấc rate 1k→2k→3k→4k | Offered rate | Saturation knee, backlog slope |
| `PT-06` | 500/s → burst 1500/s → 500/s | Peak phase | Peak backlog, drain seconds |
| `PT-07` | Consumers 1, 2, 4, 8 | Consumer count | Fairness, unacked, business CPU |
| `PT-08` | Prefetch 20/100/500 | QoS | p99, throughput, unacked |
| `PT-09` | Auto-ack vs manual vs batch ack | Ack semantics | Performance **và** redelivery risk |
| `PT-10` | Backlog 100k events, producer off | Disk/backlog | Drain throughput, queue resource usage |
| `PT-11` | DB consumer thật | Business handler | DB commit p95/p99, pool wait |
| `PT-12` | Leader failover dưới tải | Failure/reconnect | RTO, confirm UNKNOWN, data integrity |
| `PT-13` | Soak trong nhiều giờ | Time | Memory/GC/disk trend, stable rate |

**Chỉ nhận “đạt”** khi kịch bản tương ứng đáp ứng SLO đã công bố và không có broker/client failure bị bỏ qua. Không so `PT-01` (classic, nonpersistent, không confirms) với `PT-02` (quorum, persistent, confirms) rồi kết luận “quorum chậm hơn X%” mà bỏ qua **nhiều biến đã đổi cùng lúc**.

### 17.1. Kịch bản step-load có bảng ghi dữ liệu

```text
RUN_ID: PT-05
RabbitMQ: 4.x; PerfTest: 2.26.0; JDK: (ghi version)
Topology: 24 quorum queues, RF=3, 3 AZ, balanced leaders
Publishers: 4 processes, 1 producer/process
Consumers: 48 total; manual ack; prefetch 100
Message: persistent; size mix 70/25/5 percent
Confirm window: 200 outstanding per publisher
Phases: 1000/s, 2000/s, 3000/s, 4000/s
Steady period per phase: 15 minutes after warm-up
Acceptance: p99 confirm <250 ms, no backlog slope,
            no resource alarm, no routing failures
Observed confirmed rate by phase: (fill during run)
Observed p95/p99 by phase: (fill during run)
Broker max CPU/disk utilization: (fill during run)
Queue backlog slope: (fill during run)
Pass/fail and bottleneck: (fill during run)
```

Đây là **mẫu biên bản**, mọi con số là yêu cầu giả định chứ không phải kết quả đã đo. Đừng điền số “observed” bằng target. Đối với nhiều PerfTest processes, tổ chức thời điểm bắt đầu/kết thúc các giai đoạn theo một lịch đồng nhất và lưu logs của từng process.

## 18. Troubleshooting: khi benchmark cho kết quả bất thường

| Triệu chứng | Khả năng xảy ra | Cách xác nhận |
| --- | --- | --- |
| Broker CPU thấp, sent rate vẫn thấp | PerfTest generator CPU/GC/NIC, rate flag quá thấp | Load generator metrics, offered vs achieved, thread/FD |
| `messages_ready` tăng mãi | Consumer dưới tốc độ producer | Arrival vs ack rate, consumer count, DB latency |
| `messages_unacknowledged` tăng gần prefetch | Consumer bị chậm/không ack | Consumer processing time, prefetch, error handler |
| Confirm p99 tăng khi dùng quorum | Disk/fsync, Raft replication, inter-node RTT | Node disk latency, leader/follower, memory/disk alarm |
| Throughput 1 queue thấp, nhiều queue cao hơn | Leader/CPU utilization một queue hot | Leader placement, node CPU, run-many-queues |
| Broker connection bị blocked | Memory/disk alarm hoặc resource pressure | `rabbitmq-diagnostics alarms`, connection state |
| PerfTest OOM/native thread error | Quá nhiều clients trong một load generator | FD limits, memory/threads, chia processes |
| Confirm rate bằng 0 | Chưa bật `--confirm` hoặc kết nối/queue lỗi | CLI flags, client logs, broker confirms |
| Latency cực lớn/âm giữa hai máy | Dùng nanoTime cross-process hoặc clock lệch | `--use-millis` cả hai bên, NTP/chrony |
| Dung lượng disk tăng qua các lần A/B | Queue backlog chưa dọn hoặc retention/DLQ | Queue inventory, ready/unacked, disk |
| `PRECONDITION_FAILED` khi start PerfTest | Queue đã tồn tại với loại/args khác | Existing queue, `--quorum-queue` và `--predeclared` |
| Consumer nhận message nhưng business throughput bằng 0 | Payload synthetic bị validator reject/dedupe | Application logs, DTO/schema và event IDs |
| `returned`/`dropped` tăng | Exchange/binding/routing sai | Mandatory returns, exchange metrics, topology |
| Một node nóng dù cluster còn CPU | Leader/member skew hoặc connection concentration | Queue leaders, CPU per node, LB routing |
| Kết quả lần đầu cao hơn lần sau | Cache khác, compaction, warmed disk hoặc backlog | Lặp lại A/B, steady-state window, disk trend |

### 18.1. Runbook khi throughput thấp hơn target

1. Kiểm `--rate` đang là **per producer** và số producers đang chạy thật.
2. So target offered vs actual sent vs confirmed; nếu **sent không đạt**, kiểm PerfTest process trước.
3. Nếu sent đạt nhưng confirmed không theo, kiểm publisher outstanding window, returns/NACK, blocked connections và broker alarms.
4. Nếu confirmed đạt nhưng received/acked chậm, kiểm prefetch, consumer delay, DB pool hoặc routing/fan-out.
5. Nếu backlog tăng, phân biệt peak tạm thời và trạng thái **không ổn định**; tính slope theo thời gian.
6. Kiểm node/queue leader/disk/network để xác định bottleneck trước khi tăng số nodes.
7. Thử đổi **một biến** và chạy lặp; không chỉnh nhiều tham số trong cùng lượt.
8. Ghi kết quả và đối chiếu lại SLO, kể cả khi throughput tăng nhưng p99 tệ hơn.

### 18.2. Runbook khi báo throughput cao nhưng business chậm

1. Kiểm xem PerfTest consumers có **auto-ack** hoặc chỉ delay giả lập thay vì gọi DB hay không.
2. Xác minh message schema thực, JSON validation, tracing và downstream call có tham gia bài thử không.
3. So RabbitMQ broker acceptance với app business commit rate, DB query latency và DLQ.
4. Xác minh data fixtures có **logical event ID duy nhất** nếu consumer dedupe.
5. Nếu bottleneck là DB hoặc idempotency lock, tối ưu application/DB trước khi tăng broker capacity.

### 18.3. Đừng chữa benchmark bằng cách loại bỏ bảo đảm dữ liệu

Tắt publisher confirms, chuyển quorum sang classic, bật auto-ack hoặc bỏ persistent message thường làm số throughput tăng. Nhưng điều đó có thể làm **hệ thống không đáp ứng durability/at-least-once contract ban đầu**. Nếu thay reliability semantics, hãy **đánh dấu thành một kịch bản khác** với rủi ro khác, không công bố là tối ưu “không đổi behavior”.

## 19. Bài thực hành có hướng dẫn

**Chuẩn bị:** RabbitMQ lab 4.x, PerfTest JAR đã pin phiên bản, Java 17+ (hoặc runtime được PerfTest hỗ trợ), một vhost `perf_lab`, khả năng xem broker metrics và queue/cluster status. Nếu dùng cluster quorum, cần đủ nodes, disk và network để chạy **không ảnh hưởng production**. Bài tập có thể thực hiện lần lượt, không bắt buộc phải có Grafana nếu logs/CLI đủ để kiểm tra, nhưng Prometheus giúp giữ time series.

### Lab A — so sánh baseline và cấu hình đảm bảo dữ liệu

1. Ghi RabbitMQ version, JDK, PerfTest version, node count và loại disk.
2. Chạy baseline một queue classic, payload 1 KiB, 1 producer/2 consumers, rate giới hạn 300/s trong 60s.
3. Chạy kịch bản một quorum queue ba member (nếu lab có đủ nodes), payload 4 KiB persistent, publisher confirms và manual ack.
4. Thu throughput, p95/p99, confirms, queue backlog và CPU/disk của các nodes.
5. Viết rõ **nhiều yếu tố đã thay đổi**: queue type, message size, persistence, confirms. Kết quả chỉ minh họa chênh lệch **hai workload**, không chứng minh nguyên nhân do một flag đơn lẻ.
6. Tạo thêm các lượt A/B chỉ đổi **một biến** để rút ra ảnh hưởng riêng của confirms và payload.

**Điều kiện đạt:** Nêu được sự khác nhau giữa “đo nhanh để kiểm tra sức tải tối đa” và “đo cấu hình reliability giống production”; không tuyên bố baseline là khả năng ứng dụng thật.

### Lab B — nhiều queue và leader placement

1. Dùng `--queue-pattern` tạo 24 quorum queues, 24 producers và 48 consumers.
2. Kiểm tra mỗi queue type là quorum và membership/leader theo thực tế; không suy từ cluster node count.
3. Giữ tổng offered rate gần bằng test một queue, so throughput và CPU/disk/node.
4. Nếu nhiều queue hoạt động tốt hơn, kiểm leader distribution, per-node bottleneck và sự thay đổi queue contention.
5. Chạy lại khi leader placement được cân bằng **trước khi** bài đo, ghi rõ đã thay topology, không sửa placement giữa steady-state window.

**Điều kiện đạt:** Có evidence danh sách queue/leaders, hiểu vì sao benchmark một queue không mô tả tổng capacity cluster.

### Lab C — tìm saturation knee với step-load

1. Chạy ít nhất bốn nấc offered rate, ví dụ `500 → 1000 → 1500 → 2000 msg/s` trên một topology cố định.
2. Ở mỗi nấc, đo **sau warm-up**, ghi achieved sent/confirmed, confirm p99, consumer ack rate, backlog slope và tài nguyên.
3. Tìm nấc đầu tiên xuất hiện p99 vượt SLO, backlog tăng hoặc broker alarm.
4. Chạy lại nấc ngay dưới ngưỡng đó vài lần, đủ lâu để xác nhận ổn định.
5. Tính headroom cho burst và một node down; không chọn nấc cao nhất chỉ vì một lần chạy chưa lỗi.

**Điều kiện đạt:** Báo được **sustainable throughput** cùng latency/backlog/resource constraints, không chỉ một số msg/s đỉnh.

### Lab D — mô phỏng burst và đo backlog drain

1. Chạy `--variable-rate` với baseline 500/s, burst 1500/s và recovery 500/s trong những khoảng hữu hạn.
2. Giới hạn consumer để burst tạo backlog dự kiến; có thể dùng `--consumer-latency 10000` hoặc app handler giả lập.
3. Ghi peak queue ready/unacked, peak event latency và thời gian quay về baseline.
4. Tính drain time ước lượng theo `backlog/(μ−λ)` rồi so với quan sát.
5. Kiểm tra có retry, DLQ, redelivery hoặc node pressure khiến slope thực khác lý thuyết không.

**Điều kiện đạt:** Có cả **độ lớn backlog** và **thời gian drain**, không chỉ tốc độ publish trung bình.

### Lab E — synthetic consumer so với Spring Boot + database thật

1. Chạy PerfTest consumer với `--consumer-latency` để đo giới hạn synthetic.
2. Khởi động Spring Boot consumer thật với database staging, cùng queue type/prefetch/concurrency.
3. Dùng PerfTest publisher-only với **fixture hợp lệ có event IDs phân biệt**.
4. So broker confirmed rate, listener delivery/ack rate và **business DB commits/s**; theo dõi Hikari pool, GC và transaction latency.
5. Tăng concurrency rồi quan sát điểm mà DB trở thành bottleneck.
6. Thử lỗi dữ liệu/tạm thời rồi xem DLQ/retry ảnh hưởng traffic, không gộp vào primary accepted events.

**Điều kiện đạt:** Phát hiện được trường hợp broker còn headroom nhưng application/DB không đáp ứng SLO.

### Lab F — fault injection với quorum queue

1. Đảm bảo quorum queue ba members, mỗi member ở một failure domain thực nếu lab cho phép.
2. Publish messages persistent với confirms, lưu số lượng/IDs đã confirm.
3. Dừng một **follower** trong lab, theo dõi p99 confirm/throughput và queue health.
4. Khôi phục; sau khi tất cả members đồng bộ, dừng **leader** để đo election/reconnect.
5. Đối chiếu publisher unknown attempts, messages đã confirm trước sự cố và những lần redelivery/retry.
6. Chạy consumer idempotent với inbox/unique event ID để chứng minh không tăng side effect hai lần.

**Điều kiện đạt:** Có thời gian phục hồi nhìn từ client, xác định đúng kết quả UNKNOWN và không làm thử nghiệm phá hủy dữ liệu.

### Lab G — long-running soak test

1. Chạy workload ổn định quanh mức peak thường ngày, không phải tải tối đa vô hạn.
2. Theo dõi CPU/heap/GC của PerfTest và app, disk/queue storage, memory, file descriptors, connections/channels.
3. Kiểm rate/latency theo cửa sổ thời gian: có memory leak hoặc p99 tăng dần sau nhiều giờ không?
4. Bảo đảm queue backlog đạt trạng thái ổn định và test không bị giới hạn bởi generator.
5. Sau khi dừng, ghi thời gian dọn backlog và trạng thái disk/alarms.

**Điều kiện đạt:** Không có xu hướng tăng tài nguyên không kiểm soát; hiệu năng và tài nguyên ổn định trong thời lượng được định nghĩa bởi kế hoạch.

## 20. Checklist bàn giao báo cáo capacity

Một báo cáo có thể dùng cho quyết định vận hành nên trả lời tất cả câu hỏi:

| Nội dung | Bằng chứng cần đính kèm |
| --- | --- |
| Mục đích đo | Baseline, SLA, burst, backlog, failover hay max capacity? |
| Phiên bản | RabbitMQ, Erlang/OTP, JDK, PerfTest, container image |
| Hạ tầng | CPU, RAM, storage class/IOPS, NIC, AZ, node count |
| Bảo mật | TLS/AMQP endpoint, vhost, test credentials đã che |
| Queue topology | Classic/quorum, RF, queue count, exchange/binding, leaders |
| Message profile | Size p50/p95/p99, persistence, headers, schema/fixture |
| Producer profile | Connections, producers, target/actual rate, confirms, timeout |
| Consumer profile | Consumers, prefetch, ack mode, handler time, DB hay synthetic |
| Test phases | Warm-up, steady, burst, failure, recovery, soak |
| PerfTest commands | Exact command/options đã dùng, trừ secret |
| Broker metrics | CPU/memory/disk/network, ready/unacked, alarms, quorum |
| Client metrics | Offered, sent, confirmed, returns, nacks, in-flight |
| Latency | p50/p95/p99 confirm, delivery, business nếu có |
| Sự cố dữ liệu | UNKNOWN, duplicate, DLQ, retries, queue retention |
| Bài đo lặp | Median/variation giữa runs, có giải thích outliers |
| Tiêu chí đạt | SLO, sustainable throughput, headroom và degraded mode |
| Hạn chế | Những điều PerfTest chưa mô phỏng, điều kiện khác production |
| Khuyến nghị | Quy mô/bottleneck, phương án scale, kiểm thử lại khi thay đổi |

**Mẫu kết luận có thể kiểm chứng:**

> Trong topology thử nghiệm `X` với 24 quorum queues, ba node/ba AZ, payload mix và config publisher/consumer `Y`, nhóm đo quan sát được sustainable offered rate `A` với confirmed rate `B`, p99 confirm latency `C` và backlog slope gần 0 suốt khoảng steady-state `T`. Khi một node down, throughput giảm còn `D`, RTO là `E`. Vì các giá trị này đến từ môi trường lab với handler synthetic, chúng **không chứng minh** DB/REST business throughput của hệ thống thật. Cần thêm integration benchmark trước khi chốt capacity.

Những ký hiệu `A`–`E` phải được điền bằng kết quả thật; **không** biến mẫu này thành một kết quả đo giả.

## 21. Câu hỏi tự kiểm tra

1. Vì sao PerfTest với một queue, 12-byte messages, no-confirm không đại diện cho một Spring Boot service dùng quorum queue?
2. RabbitMQ PerfTest dùng AMQP 0-9-1 hay native RabbitMQ Stream protocol?
3. Một lệnh `--producers 4 --rate 500` yêu cầu tổng offered rate gần bao nhiêu, giả sử không có giới hạn khác?
4. `--consumers 4 --consumer-rate 300` nghĩa là giới hạn 300 msg/s tổng hay mỗi consumer?
5. `--confirm 200` là tối đa outstanding messages hay timeout 200 ms?
6. Tại sao không thể coi `-a`/`--auto-ack` là tương đương listener Spring AMQP ack sau database commit?
7. `--multi-ack-every 100` ảnh hưởng frame ACK và redelivery risk ra sao?
8. `--quorum-queue` có bảo đảm queue có đúng ba member trên ba AZ khi cluster không đủ node không?
9. Vì sao thêm 24 queues có thể làm cluster sử dụng CPU khác hẳn một queue hot?
10. Khi exchange fan-out ba queues, `consumer deliveries/s` và `publisher messages/s` khác nhau thế nào?
11. `--variable-rate` có dùng để mô phỏng burst không và các giai đoạn được lặp lại như thế nào?
12. `--variable-size` có tạo ra 70% 1 KiB, 25% 8 KiB, 5% 64 KiB **đồng thời** không?
13. Khi dùng random JSON, vì sao tăng `--body-count` quá cao có thể khiến load generator OOM?
14. Vì sao `--consumer-latency 10000` không tương đương một handler làm database transaction 10 ms?
15. Khi chỉ chạy consumer-only trên queue đã có, vì sao nên dùng `--predeclared`?
16. Vì sao đưa nhiều PerfTest processes lên cùng máy broker có thể làm méo capacity?
17. Hai PerfTest processes ở hai host cần `--use-millis` vì lý do gì? NTP ảnh hưởng ra sao?
18. PerfTest exporter và RabbitMQ Prometheus exporter thuộc hai thành phần nào?
19. Vì sao đạt target published/s nhưng backlog tăng là dấu hiệu không đạt steady-state?
20. Nếu `published−confirmed` tăng trong một khoảng, có được kết luận số chênh lệch đã mất không?
21. Khi consumer bị chậm, `messages_ready` và `messages_unacknowledged` phản ánh hai nhóm delivery thế nào?
22. Hãy áp dụng Little's Law cho throughput 2.000/s và mean confirm latency 80 ms.
23. Vì sao **p99 confirm latency** và **oldest backlog age** quan trọng hơn chỉ throughput trung bình?
24. Nếu generator chỉ gửi được 3.000/s dù yêu cầu 8.000/s và broker CPU thấp, cần điều tra gì đầu tiên?
25. Với backlog ban đầu 150.000, tốc độ mới 2.000/s và ack 2.500/s, ước lượng drain time là bao nhiêu?
26. Vì sao tính disk capacity cho quorum queue không thể chỉ lấy số messages × body size?
27. Thử mất một node đang chạy dưới tải cao cần đo thêm điều gì ngoài throughput khi cluster khỏe?
28. Khi PerfTest consumer báo nhận đủ messages nhưng business commits thấp, bạn nên benchmark tầng nào tiếp theo?
29. So sánh p99 của hai runs chỉ có ý nghĩa khi những biến môi trường nào được giữ ổn định?
30. Tại sao việc tắt confirms hoặc đổi quorum sang classic để tăng throughput có thể làm báo cáo capacity đánh lừa người ra quyết định?

## Tài liệu tham khảo

- [RabbitMQ PerfTest — tài liệu chính thức](https://perftest.rabbitmq.com/): cài đặt, flags, confirms, ack, queues, variable rate/size, latency, many-clients, monitoring và hướng dẫn cách đọc kết quả.
- [RabbitMQ PerfTest — mã nguồn và Releases](https://github.com/rabbitmq/rabbitmq-perf-test): project chính thức, phát hành JAR, CLI và versioning.
- [RabbitMQ PerfTest — HTML tools](https://github.com/rabbitmq/rabbitmq-perf-test/tree/main/html): tự động hóa bộ benchmark và xuất biểu đồ HTML.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, majority replication, sizing/placement, disk I/O và performance trade-offs.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): recommendations cho broker cluster và hạ tầng.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): khác nhau giữa confirms, returns và consumer acks.
- [RabbitMQ — Networking Guide](https://www.rabbitmq.com/docs/networking): connections, file descriptors và networking constraints.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): giới hạn RAM/disk và blocked connections.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring production, metrics, node/queue observability.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): exporter endpoints, per-object/detailed metrics và dashboards.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message safety, failures, recovery và client retry.
- [Spring AMQP — Rabbit Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): consumer concurrency, prefetch, acknowledgement và processing.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection/channel caching và publisher confirms.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram quantiles và cách tổng hợp p95/p99.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): limits/requests ảnh hưởng load generator và broker pods.

**Ghi nhớ:** **PerfTest chỉ trả lời đúng bài toán mà bạn đã cấu hình.** Muốn đo RabbitMQ gần tải thực, hãy mô phỏng **đúng số queue, loại queue/replication, số publishers/consumers, size distribution, persistent messages, publisher confirms, acknowledgements, prefetch, consumer delay, burst, backlog và sự cố**. Đọc kết quả bằng **offered vs achieved vs confirmed rate, p95/p99, backlog slope và tài nguyên**, chạy lặp có kiểm soát và kiểm thử thêm ứng dụng thật trước khi quyết định capacity production.
