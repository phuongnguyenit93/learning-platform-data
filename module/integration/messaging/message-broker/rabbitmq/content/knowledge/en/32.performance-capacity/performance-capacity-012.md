# Thử tải kéo dài, tải đột biến và thời gian giải phóng tồn đọng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế ba nhóm bài kiểm thử RabbitMQ: **soak test/tải kéo dài**, **spike hoặc burst test/tải đột biến**, **backlog recovery/drain test/giải phóng tồn đọng**.
2. Phân biệt tốc độ **publish vào queue**, **deliver**, **consumer ACK thành công**, publisher confirms, redelivery, queue depth và business completion; tránh kết luận năng lực xử lý từ một metric riêng.
3. Tính **backlog hình thành** khi tốc độ đến lớn hơn tốc độ hoàn tất, và **thời gian drain** khi vừa xử lý backlog vừa tiếp tục nhận message mới.
4. Dùng công cụ chính thức **RabbitMQ PerfTest** để mô phỏng message size, tỷ lệ publish/consume, số kết nối, publisher confirms, manual ACK và nhiều pha tốc độ.
5. Viết harness Java/AMQP 0-9-1 để bơm tải theo pha, kiểm tra xác nhận publish và thu thập số lượng xử lý; dùng Spring AMQP/Micrometer để đo độ trễ thực tế.
6. Xác định bottleneck CPU, RAM, disk I/O, disk/memory alarms, leader/replica, prefetch, connection, application database, retry/DLX và stream consumer lag.
7. Thiết lập tiêu chí pass/fail lặp lại được: warm-up, đo theo cửa sổ, SLO P95/P99, recovery deadline, integrity/duplicate count, resource headroom và kết quả sau sự cố.

Đây là bài thuộc chương **Hiệu năng và dung lượng** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, học cách xây dựng hệ thống nhắn tin bất đồng bộ bằng exchange, queue, binding, routing, Java hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

> **Trọng tâm:** Không đánh giá hiệu năng RabbitMQ bằng số message/giây tối đa trong vài giây. Hệ thống tốt phải **duy trì tải trong thời gian dài**, **chịu được đỉnh ngắn**, **không âm thầm mất message**, và **xả hết tồn đọng trong thời hạn nghiệp vụ** khi consumer phục hồi.

## 1. Ba kiểu thử tải giải quyết ba câu hỏi khác nhau

| Kiểu kiểm thử | Đường tải | Câu hỏi chính | Rủi ro chỉ thấy khi thử đúng kiểu |
| --- | --- | --- | --- |
| **Soak / endurance** | Đều trong nhiều chục phút đến nhiều giờ | Throughput, latency và disk/RAM có giữ ổn định không? | Memory leak, WAL/compaction backlog, connection churn, GC, disk growth |
| **Burst / spike** | Tăng đột ngột trong vài giây/phút rồi về nền | Hệ thống hấp thu đỉnh mà không vượt SLO/disk alarm không? | Publisher blocked, queue swell, consumer lag, confirm timeout, retry storm |
| **Backlog recovery / drain** | Tạo tồn đọng, sau đó tăng khả năng xử lý | Cần bao lâu để trở về trạng thái bình thường **trong khi vẫn nhận traffic mới**? | Drain quá chậm, DB quá tải khi scale consumer, duplicate sau reconnect |

Soak và burst có thể cùng đạt throughput trung bình mục tiêu, nhưng mô hình hệ thống hoàn toàn khác. Một queue rỗng sau 30 giây không bảo đảm nó không bị đầy sau hai giờ. Một burst kéo dài 20 giây có thể làm P99 tăng đột biến dù throughput trung bình 10 phút vẫn đẹp.

### Vòng đời một bài thử có ý nghĩa

~~~mermaid
flowchart LR
    A["Provision topology<br/>và baseline"] --> B["Warm-up"]
    B --> C["Soak steady load"]
    C --> D["Burst / degraded consumer"]
    D --> E["Recovery / catch-up"]
    E --> F["Cool-down + integrity check"]
    F --> G["Report SLO và bottleneck"]
~~~

**Không gộp warm-up vào kết quả chính** nếu quá trình tạo TCP connections, warm JVM/JIT, cache và disk page cache tạo phân phối latency khác trạng thái ổn định. Ngược lại, nếu yêu cầu SLO bao gồm cold start hoặc failover, cần **một test cold-start riêng**, không loại bỏ nó khỏi mọi báo cáo.

## 2. Mô hình toán học: cái gì đi vào, cái gì thực sự rời queue?

Đặt:

- `λ(t)`: **tốc độ message vào queue** tại thời điểm `t`, tính trên **một queue cụ thể** sau exchange routing, message/s.
- `μ_ack(t)`: tốc độ **delivery được ACK thành công** và hoàn tất khỏi work queue, message/s; khác consumer delivery rate.
- `Q_ready(t)`: ready messages.
- `Q_unacked(t)`: message đã giao nhưng consumer chưa ACK.
- `B(t)`: số message còn là công việc chưa hoàn tất, thường xấp xỉ `ready + unacked` với work queue.

Trong mô hình đơn giản bỏ qua TTL/overflow/dead-letter/cancel/requeue vào luồng khác và không có message count trùng:

\[
B(t+\Delta t)\approx
\max\left(0,\;B(t)+\lambda(t)\Delta t-\mu_{\mathrm{ack}}(t)\Delta t\right)
\]

Tổng quát hơn, nếu có nhiều khoảng với tốc độ khác nhau:

\[
B_{\mathrm{end}}\approx
\max\left(0,\;B_0+\sum_k \lambda_k \Delta t_k-
\sum_k \mu_{\mathrm{ack},k}\Delta t_k\right)
\]

**Hệ số rất quan trọng:** một producer phát 1.000 message/s vào một exchange fanout nối ba queues sẽ tạo khoảng **1.000 message/s cho mỗi queue**, không phải tổng cộng 1.000 bản trên cả ba. Nếu nhiều producers cùng publish, phải cộng tất cả; nếu consumer share cùng queue, tốc độ ACK là **tổng** của các consumers và chịu giới hạn DB/downstream.

### 2.1. Tốc độ publish không phải tốc độ ACK

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    participant DB as Business DB
    P->>X: basic.publish
    X->>Q: Route message
    Q-->>P: Publisher confirm ACK
    Q->>C: basic.deliver (unacked)
    C->>DB: Transaction / commit
    DB-->>C: Success
    C-->>Q: basic.ack
    Note over Q: Confirm publisher != consumer ACK
~~~

| Metric/biến | Cấp đo | Có thể được dùng làm `μ_ack` không? |
| --- | --- | --- |
| Producer `sent` | Client producer | **Không**; chưa chắc broker confirm |
| Publisher confirms `ACK` | Broker → producer | **Không**; không chứng minh consumer xử lý |
| Queue `publish rate` | RabbitMQ broker | **Không**; dùng làm ingress `λ` nếu đã xét routing |
| Queue `deliver rate` | RabbitMQ broker | **Không**; có thể gồm delivery chưa ACK hoặc lặp |
| Consumer ACK rate | Broker/client consumer | **Gần đúng**, khi ACK chỉ sau business commit |
| Business completion counter | Ứng dụng | **Chính xác hơn** cho throughput nghiệp vụ nếu dedup và commit đúng |
| Redelivery/requeue rate | Broker | **Không**; báo hiệu công việc lặp và chi phí phụ |

Đối với queue dùng `autoAck`, RabbitMQ không chờ consumer xác nhận xử lý; tốc độ deliver không đại diện số business transactions thành công. Bài test tin cậy dùng **persistent messages, publisher confirms, manual consumer acknowledgement**, cùng số lượng và idempotency checks.

### 2.2. Ready khác unacked

~~~text
messages_ready                 : chưa giao đến consumers
messages_unacknowledged        : đã giao, consumer chưa ACK
messages = ready + unacknowledged (work queue)
~~~

Tăng prefetch có thể làm `ready` giảm rất nhanh nhưng `unacked` tăng tương ứng. Đây **không phải** drain thành công: công việc chưa hoàn tất vẫn tồn tại; mất consumer connection có thể làm message redeliver. Vì vậy dashboard phục hồi theo dõi đồng thời cả hai, **không tuyên bố backlog về 0 chỉ dựa trên ready=0**.

## 3. Công thức thời gian xả tồn đọng (drain time)

Tại thời điểm phục hồi, queue đã có `B_0` công việc chưa hoàn tất. Traffic mới vẫn đến với tốc độ `λ_{\mathrm{rec}}` và toàn bộ consumers ACK thành công với tốc độ `μ_{\mathrm{rec}}`:

\[
T_{\mathrm{drain}}\approx
\frac{B_0}{\mu_{\mathrm{rec}}-\lambda_{\mathrm{rec}}}
\quad\text{khi}\quad
\mu_{\mathrm{rec}}>\lambda_{\mathrm{rec}}
\]

Nếu `μ_rec ≤ λ_rec`, backlog **không thể giảm** về 0 trong trạng thái đó: mẫu số không dương, không có “thời gian giải phóng” hữu hạn.

**Điều kiện của công thức:** tốc độ gần ổn định, không có backlog khác tranh tài nguyên, message size và processing time gần đại diện, không bị limit disk/network, và chưa tính retry/redelivery/poison messages. Trong thực tế cần đo theo mỗi cửa sổ rồi **tích phân tốc độ ròng**:

\[
\mathrm{net\_drain}(t)=
\mu_{\mathrm{ack}}(t)-\lambda(t)
\]

Và tìm thời điểm sớm nhất tổng tốc độ ròng từ lúc phục hồi đạt ít nhất `B_0`.

### 3.1. Worked example: nền → burst → xả backlog

Giả sử có một quorum queue nhận cùng loại event `OrderCreated`, producer và consumer đã được warm-up:

| Giai đoạn | Thời lượng | `λ` vào queue | `μ_ack` | Backlog thay đổi |
| --- | ---: | ---: | ---: | ---: |
| Degraded baseline | 10 phút = 600 s | 500/s | 450/s | +30.000 |
| Burst | 90 s | 2.500/s | 600/s | +171.000 |
| Recovery | Cho tới khi drain xong | 500/s | 1.100/s | −600 mỗi giây |

Sau degraded baseline:

~~~text
ΔB_baseline = (500 − 450) × 600
            = 30.000 messages
~~~

Sau burst:

~~~text
ΔB_burst = (2.500 − 600) × 90
         = 171.000 messages

B_peak = 30.000 + 171.000 = 201.000 messages
~~~

Khi giảm về tải nền nhưng consumers được tăng năng lực:

~~~text
Net drain rate = 1.100 − 500 = 600 messages/s
T_drain         = 201.000 / 600
                = 335 giây = 5 phút 35 giây
~~~

Nếu chỉ chia `201.000 / 1.100 ≈ 183 giây` sẽ **sai**, vì đã quên 500 messages/s **mới tiếp tục đến** trong suốt recovery. Sau 183 giây còn khoảng 91.500 messages mới được gửi (trước khi trừ ACK), không thể nói queue đã được giải phóng.

### 3.2. Khi thay consumer rate và ingress

| `B_0` | Ingress khi recovery | ACK throughput | Net drain | Lý thuyết drain |
| ---: | ---: | ---: | ---: | ---: |
| 201.000 | 500/s | 1.100/s | +600/s | 335 s |
| 201.000 | 500/s | 800/s | +300/s | 670 s |
| 201.000 | 500/s | 600/s | +100/s | 2.010 s (33 phút 30 s) |
| 201.000 | 500/s | 500/s | 0/s | Không giảm |
| 201.000 | 500/s | 400/s | −100/s | Backlog tăng thêm |
| 201.000 | 0/s (producer dừng) | 1.100/s | +1.100/s | ≈183 s |

**Diễn giải:** càng gần cân bằng `μ≈λ`, thời gian xả tồn đọng càng dài. Capacity planning vì thế không thể chỉ bảo đảm consumer “đủ phục vụ trung bình”; còn phải có **catch-up headroom** sau sự cố.

### 3.3. Thời gian trở lại SLO khác thời gian queue rỗng

Ứng dụng có thể cần:

- `T_first_recovered`: thời gian từ khi service/consumer sống lại đến ACK đầu tiên.
- `T_backlog_half`: thời gian backlog giảm 50%.
- `T_drain_full`: thời điểm ready + unacked đạt ngưỡng ổn định, không phải lúc sample đầu tiên thấy ready=0.
- `T_SLO_recovered`: thời điểm E2E latency P95/P99 trở lại ngưỡng, thường đến **sau** khi queue bắt đầu giảm.

Một backlog đã giảm còn 1.000 messages vẫn có thể chứa event rất cũ hoặc poison event. Ngược lại queue chưa rỗng nhưng đang xử lý message mới theo SLA nếu có priority/partitioning; cần định nghĩa **tiêu chí nghiệp vụ** bên cạnh drain math.

## 4. Chuẩn bị môi trường kiểm thử để kết quả có thể tin được

### 4.1. Những gì phải giữ giống production

| Thành phần | Cần ghi lại |
| --- | --- |
| RabbitMQ | Version, plugins, queue type, quorum members, stream retention, policies, vhost |
| Broker cluster | Số nodes, CPU cores, RAM, disk SSD/NVMe/IOPS, mạng và RTT giữa nodes |
| Queue topology | Số queues, exchange type, binding fanout, DLX/retry, queue leader/replica placement |
| Message | Phân phối body size, headers, deliveryMode, compression, routing key distribution |
| Publisher | Số connections/channels, rate, confirms, outstanding window, mandatory returns |
| Consumer | Số instances, concurrency, prefetch, manual ACK, batch/individual ACK, work time, DB connection pool |
| Failure scenario | Consumer chậm, broker node lỗi, DB timeout, network latency, destination blocked |
| Monitoring | Sampling period, Prometheus scrape, host/node disk metrics, clock sync, trace IDs |
| Exit criterion | Kết thúc theo thời gian và theo **end-to-end completion**, không chỉ khi PerfTest dừng gửi |

**Đừng chạy thẳng một PerfTest mạnh trên production:** có thể tạo hàng triệu message thật, kích hoạt disk alarm, làm nghẽn consumers hoặc tạo side effects. Sử dụng cluster/vhost **cô lập**, queue names duy nhất, nguồn dữ liệu giả và quotas/budget hữu hạn.

### 4.2. Một cluster thực hay ba container độc lập?

Ba RabbitMQ containers chỉ trở thành cluster sau khi các nodes đã join thành công; **số container không tự quyết định membership** của quorum queue hoặc stream.

~~~bash
# Kiểm tra trên RabbitMQ LAB:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_queues -p perf-lab \
  name type messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p perf-lab perf.orders.quorum.q
~~~

Nếu kiểm thử **khả năng throughput/failover của quorum queue ba member**, phải xác nhận có ba members phân bố trên các nodes thực, healthy. Một quorum queue chỉ có một member không đại diện replication overhead hoặc failure tolerance của ba-member queue.

### 4.3. Một queue nóng và nhiều queues

PerfTest thường benchmark một queue nóng để tìm giới hạn của **một queue leader**. Production có thể có hàng chục/hàng trăm queues với leaders được trải đều; kết quả một queue **không** tự mô tả khả năng sử dụng CPU của cả cluster.

Ngược lại, một benchmark chia tải đều cho 20 queues không chứng minh một queue `orders.critical.q` riêng lẻ có thể nhận toàn bộ traffic đỉnh. Khi thiết kế:

1. Chạy baseline một queue để tìm limit resource per-leader.
2. Chạy workload nhiều queues/instances với phân bố routing thật.
3. Theo dõi node nào có nhiều leaders, node nào làm follower replication.
4. So sánh quorum/classic/stream **đúng semantics**, không coi chênh lệch throughput khi tắt durability/confirms là tối ưu hợp lệ.

## 5. Đặt chỉ tiêu trước khi bơm tải

Một test run tốt có **acceptance criteria được ký duyệt trước khi chạy**:

| Chỉ tiêu | Ví dụ trong lab | Tại sao quan trọng |
| --- | --- | --- |
| Sustained ingress | 500 messages/s trong 60 phút | Khả năng giữ tải ổn định |
| Burst | 2.500 messages/s trong 90 s | Khả năng hấp thu đỉnh |
| Recovery ACK | 1.100 messages/s trong pha drain | Đủ headroom xử lý backlog |
| Drain deadline | Dưới 8 phút sau burst | Có dư sai số so với tính toán lý thuyết 5:35 |
| Publisher confirm P99 | Dưới 250 ms khi soak, giới hạn khác khi burst | Bảo đảm broker chấp nhận dữ liệu đúng hạn |
| Business E2E P95 | Dưới 2 s ở steady state | Đo hiệu quả người dùng |
| Integrity | 100% event IDs đã broker-confirmed có terminal outcome đã đối soát | Không âm thầm mất message |
| Disk/memory alarms | Không kích hoạt trong workload yêu cầu | Tránh chặn publisher |
| Retry/duplicate | Nằm trong budget và consumer idempotent | Không đánh đổi safety để có throughput |
| Resource headroom | CPU/IOPS/memory/disk còn đủ cho failover | Không chạy sát giới hạn không thể phục hồi |

**Các ngưỡng trên là số minh họa**, phải thay bằng SLO thực và capacity budget cụ thể. Publisher confirm ACK là xác nhận từ broker, không đảm bảo business DB đã commit; integrity check cần phân biệt accepted events, finished events và expired/rejected/dead-letter outcomes.

## 6. RabbitMQ PerfTest: công cụ chuẩn để tạo tải

**RabbitMQ PerfTest** là công cụ benchmark dùng **RabbitMQ Java Client/AMQP 0-9-1**; nó cho phép mô phỏng producers, consumers, xác nhận publish, ACK, message sizes, rates và đo latency. Đối với **RabbitMQ Streams qua Stream Protocol**, dùng **Stream PerfTest** thay vì lấy kết quả PerfTest AMQP 0-9-1 suy rộng cho native stream workload.

Các cú pháp ví dụ bên dưới dựa trên tài liệu chính thức của PerfTest 2.x; trước khi triển khai, chạy:

~~~bash
java -jar perf-test.jar --help
java -jar perf-test.jar --metrics-help
~~~

**Mỗi lệnh là một experiment**, không phải benchmark bắt buộc phải chạy trên production. Chuẩn bị RabbitMQ lab riêng, data volume có giới hạn, vhost `perf-lab`, user chuyên dùng benchmark và queue name không trùng với ứng dụng.

### 6.1. Biến môi trường và bảo mật kết nối

PerfTest có thể đọc các option từ environment variables tương ứng tên long option (`--confirm-timeout` → `CONFIRM_TIMEOUT`). Để tránh xung đột với biến chung, có thể dùng prefix:

~~~text
RABBITMQ_PERF_TEST_ENV_PREFIX=PERF_TEST_
PERF_TEST_URI=(AMQP URI được đưa từ secret manager)
~~~

Đây là minh họa tên biến, **không** phải file cần lưu secret vào Git. Cung cấp `PERF_TEST_URI` khi chạy qua secret injection của CI/Kubernetes, không in ra logs, không đưa password vào shell command. Nếu dùng TLS, URI dùng `amqps://` và client phải tin cậy certificate/hostname của broker.

**Quyền tối thiểu:** PerfTest có thể tự declare topology, vì thế khi chạy các ví dụ tạo queue cần một account **configure** trên đúng prefix queue/exchange của vhost lab, cùng write/read cần thiết. Nếu chạy với topology provision trước, sử dụng `--predeclared` và account ít quyền hơn.

### 6.2. Soak một quorum queue trong một giờ

~~~bash
# Với PerfTest URI lấy từ PERF_TEST_URI/environment secret:
# 1 producer, 1 consumer, cùng một quorum queue trong vhost lab.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.quorum.q \
  --producers 1 --consumers 1 \
  --rate 500 --consumer-rate 500 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 3600 --id "soak-quorum-500"
~~~

**Giải thích flags quan trọng:**

| Flag | Ý nghĩa | Lý do chọn |
| --- | --- | --- |
| `--quorum-queue` | Khai báo queue type quorum và message persistent theo shortcut của PerfTest | Đo replication semantics phù hợp |
| `--queue` | Tên queue rõ ràng, không phải server-named queue | Quorum yêu cầu tên ổn định |
| `--producers 1`, `--consumers 1` | Số publishers/consumers | Tránh nhầm per-consumer cap |
| `--rate 500` | Tốc độ publish mục tiêu của publisher (với 1 producer) | Mô phỏng ingress ổn định |
| `--consumer-rate 500` | Tối đa 500 deliveries/s **mỗi consumer** | Giới hạn nhịp tiêu thụ |
| `--size 2048` | Kích thước body, byte | Không đồng nghĩa headers/properties cũng 0 |
| `--flag persistent` | Message delivery mode persistent | Không benchmark đường nonpersistent khi production cần durability |
| `--confirm 200` | Publisher confirms, tối đa 200 outstanding | Không tắt safety để lấy throughput ảo |
| `--qos 200` | Prefetch 200 | Giới hạn in-flight unacked deliveries |
| `-z 3600` | Giới hạn thời gian chạy 3.600 giây | Ngăn quá tải vô hạn |
| `--id` | Định danh run trong output | Đối chiếu nhiều experiments |

**Quan trọng:** `--consumer-rate` giới hạn theo **từng consumer**. Hai consumers, mỗi consumer 500/s, có thể đạt tổng tối đa khoảng **1.000 deliveries/s**, không phải 500/s; tốc độ ACK thật còn phụ thuộc work time, prefetch và broker.

### 6.3. Burst bằng variable-rate

PerfTest cho phép lập chu kỳ tốc độ với `--variable-rate RATE:DURATION`, đơn vị message/s và giây:

~~~bash
# Một producer chuyển lần lượt 500/s 10 phút,
# 2500/s 90 giây, rồi 500/s 10 phút.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.burst.q \
  --producers 1 --consumers 1 \
  --variable-rate 500:600 \
  --variable-rate 2500:90 \
  --variable-rate 500:600 \
  --consumer-rate 600 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 1290 --id "burst-quorum-profile"
~~~

**Chú ý:** các `--variable-rate` của PerfTest tạo chuỗi **lặp theo chu kỳ**. `-z 1290` ở đây giới hạn khoảng một chu kỳ (600 + 90 + 600 giây), không để tool tiếp tục bơm tải vô hạn. Nếu kết nối chậm, thời gian chấm dứt thực có thể khác đôi chút; đo timestamp của metrics để xác định ranh giới thực.

Ở ví dụ này consumer rate bị cố định **600/s** suốt ba pha. Nó **không** tái hiện chính xác worked example phần 3 có consumer 450/s → 600/s → 1.100/s. Muốn kiểm thử profile đó, cần **đổi cấu hình consumer theo giai đoạn**, chạy các process PerfTest tách biệt hoặc dùng Java/Spring test harness có điều khiển tốc độ consumer riêng. Không chỉnh phép tính lý thuyết để “khớp” một run có điều kiện khác.

### 6.4. Mô phỏng consumer chậm

PerfTest có:

~~~bash
# Giả lập thêm 2ms xử lý mỗi delivery bằng tool,
# không phải database transaction thật.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.slow.q \
  --producers 1 --consumers 1 \
  --rate 500 --consumer-latency 2000 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 600 --id "slow-consumer"
~~~

`--consumer-latency` nhận **microseconds**, nên `2000` là 2 ms. Với một consumer xử lý tuần tự 2 ms/message, throughput nghiệp vụ không thể kỳ vọng cao hơn ~500/s trước những overhead khác. Nếu có nhiều consumer hoặc asynchronous processing, throughput sẽ khác.

Để thay đổi tốc độ xử lý theo chu kỳ:

~~~bash
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.variable-work.q \
  --producers 1 --consumers 1 \
  --rate 500 \
  --variable-latency 1000:600 \
  --variable-latency 10000:90 \
  --variable-latency 1000:600 \
  --size 2048 --flag persistent \
  --confirm 200 --qos 200 \
  -z 1290 --id "variable-consumer-work"
~~~

Ở đây 1.000 microseconds = 1 ms, còn 10.000 microseconds = 10 ms. Tool đang mô phỏng **thời gian xử lý**, không tạo một DB có lock contention, transaction rollback hay downstream API; vì vậy cần test với **Spring application thật** ở bước sau.

### 6.5. Bơm backlog trước, xả sau

Đây là cách dễ quan sát recovery của queue: bước đầu chỉ publish mà **không có consumer**, sau đó dùng một process khác chỉ consume.

~~~bash
# Pha A: bơm tối đa 100.000 persistent messages, 1KiB/message.
# Không khởi động consumer của queue này.
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.drain.q \
  --producers 1 --consumers 0 \
  --size 1024 --flag persistent \
  --confirm 200 -C 100000 \
  --id "drain-prefill"
~~~

Sau khi publisher đã nhận confirms, ghi lại queue depth và thời điểm bắt đầu recovery:

~~~bash
rabbitmqctl list_queues -p perf-lab \
  name type messages_ready messages_unacknowledged consumers
~~~

~~~bash
# Pha B: chỉ consume từ queue đã có trước, không publish thêm.
java -jar perf-test.jar \
  --predeclared --queue perf.orders.drain.q \
  --producers 0 --consumers 1 \
  --consumer-rate 1000 \
  --qos 200 --flag persistent \
  -z 300 --id "drain-consumer-only"
~~~

Ví dụ này cố ý có **λ_rec = 0**, nên lý thuyết 100.000/1.000 ≈ 100 giây, bỏ qua khởi động và overhead. **Nó không kiểm thử trường hợp traffic vẫn đến**; muốn đánh giá drain dưới tải thực tế, chạy thêm **một producer khác** vào cùng queue với 500/s trong khi consumer đang drain. Khi đó net drain tối đa khoảng 500/s, thời gian lý thuyết **200 giây**.

Với consumers ở process khác, PerfTest mặc định tính latency bằng `System.nanoTime()` được nhúng trong message; nanos không có cùng mốc trên hai processes/hosts. Dùng `--use-millis` **ở cả producer và consumer** nếu cần đo publish-to-consume latency giữa hai processes, và đồng bộ clocks/NTP. Nếu chỉ đọc throughput/queue counters, không cần diễn giải latency cross-process không hợp lệ.

### 6.6. Giới hạn của PerfTest

- PerfTest là **AMQP 0-9-1 broker benchmark**; nó không thay DB work, business validation, JSON serialization cost thật hoặc nghiệp vụ idempotent.
- Một queue đơn có thể không sử dụng hết CPU của cluster; chạy thêm workload nhiều queues nếu topology production như vậy.
- Message default của PerfTest rất nhỏ (12 bytes) nếu không đặt `--size`; throughput với 12 bytes không đại diện events 10 KiB.
- Tắt `--confirm` hoặc dùng auto ACK `-a` có thể đẩy rate cao, nhưng **thay đổi bài toán data safety**.
- Khi chỉ có một consumer trong prefill/drain, kết quả đo không đại diện workload có concurrency, batch ACK hoặc prefetch khác.
- Nếu dùng `--body` để gửi JSON từ file, phải bảo đảm test consumer/latency mode tương thích với payload format; default PerfTest nhúng timestamp vào message để đo latency.
- Với kết quả latency, đồng bộ clock và biết rõ **nó là publish-to-receive client latency**, không tự động là business E2E từ lúc đặt hàng đến DB commit.

### 6.7. Hỗ trợ xuất metrics PerfTest ra Prometheus

~~~bash
java -jar perf-test.jar \
  --quorum-queue --queue perf.orders.prom.q \
  --producers 1 --consumers 1 \
  --rate 500 --size 2048 \
  --flag persistent --confirm 200 --qos 200 \
  --metrics-prometheus \
  --metrics-prometheus-port 8090 \
  -z 600 --id "prometheus-perftest"
~~~

Khi bật flag, PerfTest mở metrics endpoint riêng trên port đã chọn, khác cổng RabbitMQ exporter. Phải scrape **cả PerfTest client và RabbitMQ broker nodes** nếu muốn so sánh desired rate, actual sent/confirmed, deliveries và disk/memory alarms. Mặc định PerfTest dùng port 8080; ví dụ đổi sang 8090 để tránh xung đột.

## 7. Lập ma trận các pha thử có kiểm soát

Không chạy ngay từ 0 lên đỉnh lớn nhất. Một kế hoạch thí nghiệm gợi ý:

| Pha | Kịch bản | Thời lượng ví dụ | Điều đo |
| --- | --- | ---: | --- |
| P0 | Provision, xác minh leader/replicas, metrics hoạt động | Trước chạy | Topology, thời gian, disk free |
| P1 | Warm-up 50% nền | 5 phút | Connections/JIT/cache, baseline |
| P2 | Soak 100% nền | 60 phút hoặc nhiều giờ | Thông lượng ACK, P95/P99, RAM/disk trend |
| P3 | Burst 5× nền | 90 giây | Queue swell, confirm P99, publisher flow/block |
| P4 | Recovery về 100% ingress, tăng consumer capacity | Đến khi đạt drain deadline | Net drain, oldest age, DB latency |
| P5 | Consumer ngừng hoàn toàn | 5 phút lab | Buffering, free disk, ready/unacked |
| P6 | Khôi phục consumer trong khi producer vẫn chạy | Đến khi drain | Requeue, ACK, recovery duration |
| P7 | Một RabbitMQ member lỗi (cluster 3 members thật) | Fault injection riêng | Failover, confirms, duration, duplicate |
| P8 | Cool-down, ngừng publishers, đối soát IDs | Đến terminal outcome | Missing/unroutable/DLQ/duplicate |

**Thực thi P5/P7 chỉ ở môi trường cô lập có giới hạn disk và được phép dừng node.** Không dừng RabbitMQ production hoặc rút volume để “tạo biểu đồ spike”. Với source queue có TTL, length limit hoặc overflow, một backlog có thể **không tăng** vì message bị drop/expired; phải đọc lý do, không hiểu sai thành consumer đang theo kịp.

## 8. Java 17: mô phỏng backlog theo nhiều pha

Trước khi thực hiện load test thực, dùng mô hình đơn giản để **ước tính trần backlog và drain deadline**. Mã dưới đây hoàn toàn độc lập với RabbitMQ; nó **không** tự làm benchmark, chỉ kiểm tra phép tính đầu vào.

~~~java
import java.util.List;

public final class BacklogDrainModel {
    record Phase(
        String name,
        long seconds,
        long incomingPerSecond,
        long acknowledgedPerSecond
    ) {
        Phase {
            if (seconds <= 0 || incomingPerSecond < 0
                    || acknowledgedPerSecond < 0) {
                throw new IllegalArgumentException("Invalid phase");
            }
        }
    }

    private static long updateBacklog(long starting, Phase phase) {
        // Ví dụ này dùng thông số đủ nhỏ để không overflow long.
        long arrivals = Math.multiplyExact(
            phase.incomingPerSecond(), phase.seconds());
        long acknowledgedCapacity = Math.multiplyExact(
            phase.acknowledgedPerSecond(), phase.seconds());

        // Chỉ có thể ACK số công việc có sẵn.
        long available = Math.addExact(starting, arrivals);
        long completed = Math.min(available, acknowledgedCapacity);
        return available - completed;
    }

    public static void main(String[] args) {
        List<Phase> preparation = List.of(
            new Phase("Degraded baseline", 600, 500, 450),
            new Phase("Burst", 90, 2500, 600)
        );

        long backlog = 0;
        for (Phase phase : preparation) {
            backlog = updateBacklog(backlog, phase);
            System.out.printf(
                "%s -> backlog %,d messages%n",
                phase.name(), backlog);
        }

        long recoveryIngress = 500;
        long recoveryAckRate = 1100;
        long netDrain = recoveryAckRate - recoveryIngress;
        if (netDrain <= 0) {
            System.out.println(
                "Cannot drain with the current throughput");
            return;
        }

        long secondsNeeded = backlog / netDrain;
        if (backlog % netDrain != 0) {
            secondsNeeded++;
        }
        System.out.printf(
            "Backlog %,d; net drain %,d msg/s; "
                + "theoretical recovery %,d seconds%n",
            backlog, netDrain, secondsNeeded);
    }
}
~~~

**Kết quả kỳ vọng:**

~~~text
Degraded baseline -> backlog 30,000 messages
Burst -> backlog 201,000 messages
Backlog 201,000; net drain 600 msg/s; theoretical recovery 335 seconds
~~~

Phép chia nguyên ở đây làm tròn lên bằng cách kiểm tra phần dư; dùng được với **Java 17**. Đây là mô hình theo đơn vị giây, không chứng minh runtime có throughput ổn định theo từng giây.

### Hạn chế khi dùng mô hình để dự báo

- `μ_ack` phải đo từ **successful completions**, không lấy số consumers nhân một rate tùy ý.
- Nếu producer tiếp tục gửi message trong recovery, phải trừ ingress; khi producer thay đổi rate theo thời gian, chia nhiều pha.
- Nếu RabbitMQ áp dụng `max-length`/TTL/overflow hoặc DLX, message có thể **rời queue mà không được business commit**; phải tách `ack_success`, `expired`, `dead_lettered`, `dropped`.
- Nếu consumer ACK batch nhiều message cùng lúc, số liệu theo giây có răng cưa nhưng có thể tính trung bình trên cửa sổ đủ dài.
- Độ trễ E2E của những message cũ không về thấp ngay khi throughput tăng. SLO có thể yêu cầu **xử lý xong các message cũ nhất trước deadline**, không chỉ giảm queue depth.

## 9. Java Client: bơm tải theo pha, xác nhận publish

PerfTest nhanh để có baseline, nhưng một producer Java riêng giúp đặt **eventId, business timestamp, routing key, headers** theo đúng hợp đồng của module và kiểm tra tác động với downstream thật.

### 9.1. Chuẩn bị topology ở bước triển khai riêng

Với lab, một account có quyền configure tạo topology trước, sau đó producer chỉ cần write và consumer chỉ cần read:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class LoadLabTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(System.getenv("RMQ_PROVISION_USER"));
        factory.setPassword(System.getenv("RMQ_PROVISION_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("load-lab-provisioner");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "perf.orders.x", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                "perf.orders.quorum.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));
            channel.queueBind(
                "perf.orders.quorum.q",
                "perf.orders.x",
                "order.created");
        }
    }
}
~~~

**Không coi đoạn code là lệnh tạo cluster:** yêu cầu cluster đã có **ba RabbitMQ nodes**, vhost `perf-lab` và quyền test đúng. Nếu queue đã tồn tại với arguments khác, RabbitMQ trả `PRECONDITION_FAILED`; không xóa queue đang chứa business data. `x-quorum-initial-group-size=3` cần đủ nodes, và phải xác minh `quorum_status` sau khi declare.

### 9.2. Producer có các pha rate được giới hạn

Lớp Java 17 dưới đây chạy **ba pha hữu hạn**: 500/s trong 30 giây, 2.500/s trong 10 giây và 500/s trong 30 giây. Để tránh quá tải lab, ví dụ ngắn hơn workload 90 phút/90 giây ở phần 3.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;

public final class PhasedLoadPublisher {
    record Phase(String name, int ratePerSecond, int seconds) {}

    private static final List<Phase> PHASES = List.of(
        new Phase("baseline", 500, 30),
        new Phase("burst", 2500, 10),
        new Phase("recovery-ingress", 500, 30)
    );

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(required("RMQ_PUBLISH_USER"));
        factory.setPassword(required("RMQ_PUBLISH_PASSWORD"));

        AtomicLong returns = new AtomicLong();

        try (Connection connection =
                 factory.newConnection("phased-load-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            channel.addReturnListener(
                message -> returns.incrementAndGet());

            for (Phase phase : PHASES) {
                long startedAt = System.nanoTime();
                long targetCount =
                    (long) phase.ratePerSecond() * phase.seconds();
                long confirmedWindows = 0;

                System.out.printf("Starting phase %s%n", phase.name());
                for (long i = 0; i < targetCount; i++) {
                    long scheduledNanos = startedAt
                        + i * 1_000_000_000L / phase.ratePerSecond();
                    long nanosLeft = scheduledNanos - System.nanoTime();
                    if (nanosLeft > 0) {
                        LockSupport.parkNanos(nanosLeft);
                    }

                    String eventId = UUID.randomUUID().toString();
                    long occurredAtMs = System.currentTimeMillis();

                    // Body có định dạng cố định để benchmark:
                    String body = "order-event:" + eventId;
                    AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .headers(Map.of(
                                "eventType", "order.created",
                                "occurredAtEpochMs", occurredAtMs,
                                "phase", phase.name()))
                            .build();

                    channel.basicPublish(
                        "perf.orders.x", "order.created",
                        true, // mandatory: detect unroutable
                        properties,
                        body.getBytes(StandardCharsets.UTF_8));

                    if ((i + 1) % 200 == 0) {
                        channel.waitForConfirmsOrDie(10_000);
                        confirmedWindows++;
                    }
                }

                channel.waitForConfirmsOrDie(10_000);
                double elapsed = (System.nanoTime() - startedAt)
                    / 1_000_000_000.0;
                System.out.printf(
                    "%s sent %,d messages in %.2f s; "
                        + "confirmed windows %,d; returns %,d%n",
                    phase.name(), targetCount, elapsed,
                    confirmedWindows, returns.get());
            }

            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable publishes: " + returns.get());
            }
        }
    }
}
~~~

**Đọc kết quả đúng cách:**

- Code dùng **một publisher channel**. `Channel` không nên được chia sẻ để nhiều threads cùng publish không đồng bộ mà không có điều phối.
- `LockSupport.parkNanos` chỉ là **rate pacer**, không bảo đảm throughput đạt target nếu broker, disk hoặc client chậm. Cần so sánh **actual published/confirmed** với target, không coi `targetCount / phaseDuration` là kết quả đo.
- Chờ confirms sau mỗi 200 messages giúp giới hạn window, nhưng là **blocking batch confirms**; để đạt throughput cao hơn có thể dùng **asynchronous confirm listeners và bounded outstanding window**. Benchmark cần giữ confirm policy giống production.
- `basicPublish(..., mandatory=true, ...)` cộng với return listener giúp phát hiện unroutable message. Một publish được **RETURN + confirm ACK** vẫn không tới queue; vì thế kiểm tra returns riêng.
- Nếu timeout/crash sau một phần publish nhưng trước confirm, producer có **unknown outcome**. Retry event thật phải dùng lại `eventId` và có idempotency ở consumer; chương trình lab **không tự retry** để tránh tạo duplicate không kiểm soát.
- Mẫu code gửi body ngắn chỉ vài chục bytes. Để đo message 2 KiB/10 KiB phải tạo body với phân phối size tương ứng và tính cả headers/properties.

### 9.3. Điều khiển tốc độ consumer cho drain test

Một consumer có thể mô phỏng xử lý business work sau mỗi delivery rồi ACK **khi xử lý thành công**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class BoundedDrainConsumer {
    public static void main(String[] args) throws Exception {
        int simulatedWorkMs = args.length == 1
            ? Integer.parseInt(args[0]) : 2;
        if (simulatedWorkMs < 0 || simulatedWorkMs > 1000) {
            throw new IllegalArgumentException("workMs must be 0..1000");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("perf-lab");
        factory.setUsername(System.getenv("RMQ_CONSUME_USER"));
        factory.setPassword(System.getenv("RMQ_CONSUME_PASSWORD"));

        AtomicLong acked = new AtomicLong();
        try (Connection connection =
                 factory.newConnection("bounded-drain-consumer");
             Channel channel = connection.createChannel()) {

            channel.basicQos(200);
            DeliverCallback callback = (consumerTag, delivery) -> {
                // CHỈ mô phỏng synchronous work; không có DB commit.
                if (simulatedWorkMs > 0) {
                    try {
                        Thread.sleep(simulatedWorkMs);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new java.io.IOException(
                            "Interrupted before ACK", ex);
                    }
                }
                // Production: commit idempotent transaction trước ACK.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
                acked.incrementAndGet();
            };

            channel.basicConsume(
                "perf.orders.quorum.q", false,
                callback, consumerTag -> {});

            long previousCount = 0;
            for (int second = 1; second <= 120; second++) {
                TimeUnit.SECONDS.sleep(1);
                long nowCount = acked.get();
                System.out.printf(
                    "t=%d s acked_total=%d approx_ack_rate=%d/s%n",
                    second, nowCount, nowCount - previousCount);
                previousCount = nowCount;
            }
        }
    }
}
~~~

**Giới hạn:** một callback chạy đồng bộ, giả lập `Thread.sleep` để điều chỉnh tốc độ xử lý, không đại diện transaction DB thật; các test production-like nên chạy worker thực. Ở cuối 120 giây, đóng connection có thể khiến những delivery chưa ACK redeliver. Nếu muốn test với nhiều consumers, tạo **nhiều instances** và cộng ACK rates, nhưng không giả định tốc độ tăng tuyến tính khi DB pool/queue leader đã bão hòa.

**Không dùng `autoAck=true`** để “đo drain nhanh” với workload cần xử lý tin cậy; đó là thay đổi semantics và có thể che giấu message thất bại.

## 10. Spring AMQP: kiểm thử với xử lý nghiệp vụ thật

PerfTest/Java sample mới đo được độ trễ giao thức và xử lý giả lập. Với một ứng dụng Spring, năng lực thực thường phụ thuộc:

- Database transaction và connection pool.
- HTTP/gRPC downstream, retry/backoff.
- JSON/Avro/Protobuf serialization, validation.
- Prefetch, concurrency, container ack mode.
- Idempotency check và business errors.

### 10.1. Cấu hình listener có headroom nhưng không vô hạn

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 200
        default-requeue-rejected: false
~~~

**Giải thích:**

- `acknowledge-mode: auto` nghĩa là Spring container ACK **khi listener xử lý thành công**, không phải RabbitMQ `autoAck=true`.
- `concurrency`/`max-concurrency` là số consumer channels mà container có thể quản lý. Tăng consumer **không tăng vô hạn** throughput của một queue leader/DB.
- `prefetch: 200` giới hạn delivery in-flight theo consumer; giảm khi message rất lớn hoặc processing memory cao.
- `default-requeue-rejected: false` chỉ thích hợp khi đã cấu hình **DLX/parking** cho message lỗi cần lưu và có retry policy rõ. Không bật tùy tiện trên queue quan trọng nếu không có đường khôi phục.

Đây là **cấu hình lab** cho `SimpleRabbitListenerContainerFactory`. Nếu hệ thống dùng `direct` container, batch listener hoặc custom factory, thuộc tính tương ứng/semantics có thể khác. Trong production phải giữ đúng retry/DLX và ack mode hiện có khi benchmark; đừng thay cấu hình để có throughput đẹp rồi báo là hiệu năng production.

### 10.2. Handler ghi nhận xử lý sau transaction

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class MeasuredOrderConsumer {
    private final OrderWorkService workService;
    private final Counter completedCounter;
    private final Counter duplicateCounter;
    private final Timer processingTimer;

    public MeasuredOrderConsumer(
            OrderWorkService workService,
            MeterRegistry metrics) {
        this.workService = workService;
        this.completedCounter =
            metrics.counter("orders.work.completed",
                "event_type", "order.created");
        this.duplicateCounter =
            metrics.counter("orders.work.duplicate",
                "event_type", "order.created");
        this.processingTimer =
            metrics.timer("orders.work.processing",
                "event_type", "order.created");
    }

    @RabbitListener(queues = "perf.orders.quorum.q")
    public void handle(Message message) {
        long started = System.nanoTime();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Trigger configured failure / DLX path.
                throw new IllegalArgumentException("Missing eventId");
            }

            // Contract: this method commits a durable DB transaction
            // and returns true only for a newly applied event.
            boolean newlyCommitted =
                workService.applyOnce(eventId, message.getBody());

            if (newlyCommitted) {
                completedCounter.increment();
            } else {
                duplicateCounter.increment();
            }
        } finally {
            processingTimer.record(
                System.nanoTime() - started,
                TimeUnit.NANOSECONDS);
        }
    }
}
~~~

~~~java
/**
 * Implementation ở ứng dụng thật phải dùng DB unique constraint
 * hoặc một cơ chế idempotency bền vững, không chỉ in-memory Set.
 * Transaction đã commit trước khi method trả về.
 */
public interface OrderWorkService {
    boolean applyOnce(String eventId, byte[] eventBody);
}
~~~

**Cần xem kỹ thứ tự:** method `applyOnce` commit xong thì mới tăng `completedCounter`; listener return bình thường mới được Spring AUTO ACK. Nếu DB commit xong nhưng kết nối mất trước ACK, RabbitMQ có thể redeliver; `applyOnce` phải nhận diện duplicate và không tạo side effect lần hai.

Counter ở trên là telemetry **best-effort**: pod có thể chết sau DB commit trước khi counter được scrape. Muốn kiểm tra **100% integrity**, dùng bảng completion/idempotency bền vững theo eventId, kết hợp snapshot publisher confirms/outbox, thay vì chỉ so sánh số counter Prometheus.

### 10.3. Business E2E không đồng nghĩa với PerfTest latency

Với một event:

~~~text
Orders DB + outbox commit       t0
Publisher basic.publish         t1
RabbitMQ publisher confirm      t2
Consumer basic.deliver          t3
Inventory DB commit             t4
Consumer ACK                    t5

Business E2E = t4 - t0
PerfTest client latency ≈ receive time - send time
Publisher confirm latency = t2 - t1
Processing latency = t4 - t3
~~~

Một load test có `t2−t1` nhỏ nhưng `t4−t0` cao có thể bị nghẽn ở **consumer DB**, không phải broker publish. Nếu test yêu cầu SLO nghiệp vụ đầu cuối, message cần mang `occurredAtEpochMs` của event gốc, và consumer ghi Timer sau khi DB commit. Giữ timestamp bất biến qua retry/DLQ/re-publish.

## 11. Metrics bắt buộc: đo theo client, queue, node và nghiệp vụ

~~~mermaid
flowchart LR
    PT["PerfTest / Producer<br/>sent, returned, confirmed, latencies"] --> PROM["Prometheus"]
    Q["RabbitMQ broker<br/>ready, unacked, ACKs, disk, alarms"] --> PROM
    APP["Spring Consumer<br/>completion, processing P95,<br/>duplicate/error"] --> PROM
    PROM --> G["Grafana<br/>phase overlays, P50/P95/P99, rates"]
    G --> A["Acceptance + alerts"]
~~~

### 11.1. Một bảng metric tối thiểu

| Nhóm | Metric / nguồn | Chúng ta muốn nhìn |
| --- | --- | --- |
| Desired traffic | Rate profile của PerfTest / schedule | Đã bơm theo kế hoạch chưa? |
| Actual producer | Sent, publisher-confirmed, returned, nacked/timeouts | Broker chấp nhận được bao nhiêu? |
| Queue state | `messages_ready`, `messages_unacknowledged` | Backlog đang chờ và đang xử lý |
| Queue throughput | `publish`, `deliver`, `ack`, `redeliver` counters/rates | Tốc độ ròng, retry/duplicate |
| Consumer | Số consumers, consumer capacity, prefetch | Có capacity giao message và xử lý không? |
| Client latency | PerfTest percentile, confirm percentile | Network/protocol latency |
| Business latency | Timer của handler sau DB commit | P50/P95/P99 E2E/processing |
| Node capacity | CPU, memory high watermark, disk free/limit, IO/IOPS, file handles | Đang saturation ở đâu? |
| Replication | Leader health, quorum members, follower catch-up, elections | Throughput giảm vì Raft/quorum? |
| Failure handling | Retry queue, dead-letter, poison-limit, missing IDs | Backlog giảm do thành công hay bỏ message? |

### 11.2. RabbitMQ Prometheus plugin

~~~bash
# Trong RabbitMQ cluster lab, cấu hình scrape hợp lệ theo hạ tầng.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Endpoint `/metrics` thường xuất metrics tổng hợp, ít overhead. Khi cần dữ liệu riêng từng queue/vhost, `/metrics/detailed` cho phép chỉ chọn families hữu ích:

~~~text
GET /metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=perf-lab&queue=^perf\.orders\.
~~~

Query này dùng **regex queue names**; khi gọi HTTP thực tế phải encode dấu backslash/khoảng trắng theo URI rules. Endpoint `/metrics/per-object` có thể rất tốn kém ở cluster có nhiều queues; **không dùng chỉ để lấy một vài counters**.

Một số tên metric thực tế (với detailed endpoint):

| Metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Message còn chờ delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Delivery chưa ACK |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Tổng số delivery được ACK |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Tổng redeliveries |
| `rabbitmq_detailed_queue_consumers` | Số consumers (tùy family) |
| `rabbitmq_detailed_queue_consumer_capacity` | Năng lực queue deliver ngay (nhóm chi tiết hơn) |

Phải **xác nhận metric có mặt trên phiên bản RabbitMQ và endpoint đang scrape**, chứ không mặc định tất cả xuất từ `/metrics`. Khi muốn metrics theo queue, cần chắc chắn không cộng trùng một queue qua nhiều nodes/scrape targets; xem semantics và labels `node`, `vhost`, `queue`.

### 11.3. PromQL theo dõi drain, ACK và redelivery

Ví dụ backlog work queue:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="perf-lab",
  queue="perf.orders.quorum.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="perf-lab",
  queue="perf.orders.quorum.q"
}
~~~

Consumer ACK throughput trong 5 phút:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="perf-lab",
    queue="perf.orders.quorum.q"
  }[5m])
)
~~~

Redelivery rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="perf-lab",
    queue="perf.orders.quorum.q"
  }[5m])
)
~~~

Nếu có riêng ingress publish count và ACK count, tạo biểu đồ:

~~~text
net_drain_observed = ACK rate - queue ingress rate
estimated_T_drain = current_ready_plus_unacked / net_drain_observed
~~~

Chỉ hiển thị `estimated_T_drain` khi `net_drain_observed > 0` và throughput đủ ổn định. Khi rate thấp, burst, publish bị blocked hoặc queue đang DLX/expired, phép chia rất dễ sai. Nếu output có nhiều copies do queue fanout, tính trên đúng queue chứ không dùng publisher sent tổng.

### 11.4. Soak test cần nhìn slope, không chỉ ảnh chụp cuối

Trong một giờ, nếu queue depth tăng đều 100 messages/giây, cuối run có thể vẫn chưa chạm alarm; nhưng hệ thống **không ổn định** và sẽ hết disk sau một thời gian. Theo dõi:

\[
\frac{\Delta B}{\Delta t},\quad
\frac{\Delta \text{disk used}}{\Delta t},\quad
\frac{\Delta \text{unacked}}{\Delta t}
\]

Phân biệt:

- **Tăng rồi ổn định**: warm-up, page cache, stream đến retention window, WAL/compaction.
- **Tăng tuyến tính mãi**: ingress vượt ACK, retention chưa có giới hạn, consumer lag, compaction chưa theo kịp.
- **Tăng theo bậc thang**: stream segments/WAL snapshots/GC có tính chu kỳ; không lập tức kết luận memory leak.
- **Tăng nhanh sau failover**: replica catch-up, redelivery/retry, queue leader hotspot.

Soak chỉ đạt nếu hệ thống có **steady operating envelope** phù hợp SLO, không báo pass khi backlog/disk đang tăng không giới hạn nhưng test kết thúc sớm.

### 11.5. Percentiles phải đo đúng khoảng thời gian

Tính P95/P99 theo từng pha: warm-up, steady, burst, recovery. Một percentile tổng cho cả 90 phút sẽ **làm loãng** 90 giây burst. Không tính trung bình P95 của các pods; dùng histogram buckets và `histogram_quantile` trên **tổng bucket rates**.

Trong pha recovery, nên xem thêm:

- Oldest outstanding event age (nếu app có dữ liệu eventId/occurredAt).
- E2E latency của event được ACK sau khi bị backlog lâu.
- Tỷ lệ event đáp ứng deadline theo **eventId duy nhất**, kể cả event chưa có success sample.
- `messages_ready` và `unacked` trên cùng biểu đồ, cùng timestamp.
- Phân loại completion success, duplicate, rejected/DLQ/expired; không coi queue giảm là mọi message được xử lý đúng.

## 12. So sánh classic, quorum và stream khi thử tải

Không phải mọi RabbitMQ resource có cùng semantics về ACK, retention và phân bố replicas. **Không dùng số PerfTest của một classic queue không sao chép để kết luận quorum queue ba members đạt cùng mức throughput**.

| Tính chất | Classic queue (RabbitMQ 4.x) | Quorum queue | Stream |
| --- | --- | --- | --- |
| Storage | Không sao chép message giữa nodes | Replicated Raft log, majority | Replicated append-only log/segments |
| Khi ACK | Message được coi là hoàn tất khỏi queue | Message hoàn tất về logic, WAL/compaction có thể trễ | ACK **không xóa record**; offset/retention quyết định khả năng đọc lại |
| Có thể thử drain bằng queue depth? | **Có**, xét ready + unacked | **Có**, kèm Raft WAL/compaction | **Không** theo kiểu work queue; đo lag theo consumer/offset |
| Khi mất node sở hữu/leader | Có thể không phục vụ, không có follower | Leader failover nếu còn majority | Leader/replica failover nếu còn majority |
| Bottleneck điển hình | Queue leader, disk store, consumers | Raft replication, disk WAL, majority, consumers | Log write/chunk, disk/network, consumer lag, retention |
| Dùng PerfTest nào? | RabbitMQ PerfTest AMQP 0-9-1 | RabbitMQ PerfTest AMQP 0-9-1 | Ưu tiên **Stream PerfTest** với native Stream Protocol |
| Báo cáo capacity | Peak backlog + disk footprint | Peak backlog × replica count + WAL/compaction | Log retention window, replicas, offset lag và segment cleanup |

### 12.1. Quorum queue: replication và majority làm throughput thay đổi

Với quorum queue ba members:

- Publisher confirms liên quan đến đồng thuận/replication, không giống classic chỉ có một owner.
- Một leader node có thể bão hòa CPU/disk/network, trong khi các follower cũng cần tài nguyên để bắt kịp.
- Tăng từ một lên nhiều queues phân bố leaders có thể tăng aggregate throughput, nhưng ứng dụng phải hỗ trợ phân hoạch/key ordering.
- Khi chỉ còn hai members đang healthy, queue còn majority nhưng hiệu năng và headroom có thể khác trạng thái bình thường.
- Khi mất **hai trong ba**, queue **không còn majority**, không thể tính `μ_rec` như thể vẫn xử lý bình thường.
- Consumer prefetch trên quorum queue có giới hạn để tránh Raft log tăng vô hạn; đẩy prefetch lên hàng nghìn không tự tăng throughput tương ứng.

**Kế hoạch thử:** đo cùng workload trên (A) cluster đầy đủ, (B) mất một member trong lab, (C) sau khi member quay lại đang catch-up. Báo cáo riêng confirm P95/P99, ACK throughput, disk IO, queue depth và RTO. Không chỉ dùng mức throughput tốt nhất ở trạng thái A.

### 12.2. Classic: không nhầm không replication với kiến trúc tối ưu HA

Classic queue ở RabbitMQ 4.x không có mirrored replication. Nếu bài benchmark classic chạy nhanh hơn quorum trong một mô hình, **không tự chọn classic** cho sự kiện tài chính quan trọng: còn phải cân nhắc mất owner node/storage.

Với classic queue:

- Có thể phù hợp RPC reply, queue tạm/ephemeral hoặc workloads cho phép reconstruct.
- Soak test phải có disk/memory metrics, không chỉ throughput.
- Thử lỗi node sở hữu trên **lab** để xác định ảnh hưởng availability; không tuyên bố cluster ba node tự bảo vệ message của classic queue.
- Nếu message persistent, vẫn cần publisher confirms và consumer ACK để đánh giá data safety ở mức có thể đạt.

### 12.3. Stream: “giải phóng tồn đọng” là theo consumer offset

Một stream giữ record sau khi đọc, nên `ready + unacked` của work queue **không đại diện backlog**:

~~~text
stream current end offset       = 1.200.000
consumer last processed offset  = 1.000.000
offset lag                      =   200.000 records
~~~

Khi Stream consumer xử lý 1.100 record/s và producer tiếp tục append 500 record/s, lý thuyết giảm lag **600 record/s**; thời gian catch-up ≈ **333,3 giây**, nếu tốc độ ổn định và không có gaps/retention expiry. Nhưng log vật lý **không giảm** chỉ vì consumer bắt kịp; retention/segment deletion mới giảm disk.

Với **super streams/partitioned streams**, cần kiểm tra lag **theo partition/consumer group**, độ lệch traffic và order guarantees. Tổng throughput toàn stream có thể đạt nhưng một partition hot key vẫn bị chậm nhiều phút. Native Stream PerfTest phù hợp hơn khi bài toán là throughput/lag của Stream Protocol.

### 12.4. Retry/DLX và delayed messages làm phép tính sai nếu bỏ qua

~~~mermaid
flowchart LR
    P["Producer"] --> MAIN[("Main work queue")]
    MAIN -->|Transient failure| RETRY[("Retry queue / delayed")]
    RETRY -->|Sau backoff| MAIN
    MAIN -->|Permanent failure| PARK[("DLQ / parking")]
    MAIN -->|Success ACK| DB["Business DB"]
~~~

Trong test có retry:

- Một business event có thể được deliver/ACK **nhiều lần**; tổng số deliveries có thể vượt số eventId duy nhất.
- Khi message chuyển sang retry hoặc parking, **main queue giảm** nhưng business completion chưa xảy ra.
- Quorum delivery limit và poison handling cần được đo theo broker version; không bỏ qua redelivery/failed counts.
- DLX at-least-once có thể tạm giữ message ở source khi đích không xác nhận; đó vẫn là disk/backlog cần tính.
- Retry storm có thể làm service overload kéo dài lâu hơn burst publish ban đầu.

Để tính recovery đúng, định nghĩa **hai chỉ số**: (a) main queue drain time và (b) **business outstanding completion time** dựa trên event IDs trên toàn hệ thống. Chỉ số (b) mới phù hợp SLO nghiệp vụ khi có retry/DLX.

## 13. Kiểm thử lỗi, backpressure và trạng thái an toàn

### 13.1. Disk/memory alarm và publisher bị chặn

RabbitMQ có memory và disk alarms. Khi một node trong cluster chạm resource alarm, broker có thể **block publisher connections trên toàn cluster** để bảo vệ tài nguyên, dù một số consumers vẫn được phục vụ.

Trong một bài burst, tình huống thường gặp:

~~~mermaid
sequenceDiagram
    participant P as Load Publisher
    participant Q as RabbitMQ node/cluster
    participant C as Slow consumer
    P->>Q: Publish burst 5x
    Q->>C: Deliver limited by prefetch
    Note over Q: Backlog tăng + disk/memory threshold
    Q-->>P: Connection.Blocked / confirm delays
    C-->>Q: ACK sau DB commit
    Note over Q: Backlog giảm; alarm cleared
    Q-->>P: Connection.Unblocked
~~~

**Các điều cần làm trong test:**

- Ghi số lần và thời lượng publisher bị blocked, latency confirm, số publish chưa được xác nhận.
- Khi confirm timeout, đánh dấu outcome **UNKNOWN**; không giả định message chắc chắn chưa đến broker. Retry nghiệp vụ phải dùng cùng eventId.
- Kiểm tra consumer có thể drain được sau khi producer chậm/dừng, không bị cấu hình queue overflow làm drop event quan trọng.
- Dự phòng disk headroom theo **node đầy trước**, không lấy tổng disk còn trống của cả cluster.
- Test có **stop condition** tự động: nếu free disk gần watermark, alert nguy hiểm, latency tăng vượt mức an toàn hay broker bị unhealthy, dừng producer tạo tải và bảo vệ dữ liệu test.

Không “khắc phục” bằng cách hạ `disk_free_limit` xuống gần 0, xóa queue đang còn business messages hoặc tắt publisher confirms để benchmark có biểu đồ đẹp.

### 13.2. Failure injection an toàn

| Lỗi chủ động trong lab | Điều quan sát | Điều cần tránh |
| --- | --- | --- |
| Dừng một consumer instance | ACK rate giảm, ready tăng | Không nhầm với queue unavailable |
| Tăng DB latency lên 5× | Consumer processing P99 và unacked tăng | Không tự kết luận broker bottleneck |
| Tắt destination của DLX | Pending DLX/retry, source backlog | Không purge message để có queue rỗng |
| Thêm 100 ms network RTT | Publisher confirms, consumer latency | Không suy một latency ngắn từ một run |
| Dừng node leader quorum ba members | Election, reconnect, confirm interruption | Không chạy trên production |
| Mất hai trong ba quorum members | Không còn majority, queue unavailable | Không force single-member writes |
| Giới hạn disk free trong lab | Resource alarm, publisher blocked | Không để thực sự cạn disk của host chia sẻ |
| Kill consumer sau DB commit trước ACK | Redelivery/duplicate | Không bỏ qua idempotency |
| Dừng producer đột ngột | Outstanding confirm outcome chưa rõ | Không coi tất cả unsent/unconfirmed là lost |
| Stream reader offline | Offset lag tăng, log giữ theo retention | Không dùng ready/unacked của queue để mô tả stream lag |

**Bài test không đạt** nếu throughput chỉ đạt nhờ thay đổi business semantics: chuyển sang auto ACK, tắt persistence/replication, drop-head khi đầy, tăng DB pool vượt giới hạn production hoặc lược bỏ xử lý idempotency.

### 13.3. Tình huống sau failover: backlog có thể tăng lại

Một quorum queue còn majority có thể bầu leader mới nhưng client producer/consumer cần reconnect, nên `λ`, `μ` trong khoảng failover **không ổn định**. Sau khi phục hồi:

1. Có thể có **unconfirmed publish retries** tạo duplicate.
2. **Unacked deliveries** ở consumer connection cũ có thể redeliver.
3. New leader/follower catch-up dùng thêm disk/network.
4. Consumer business pool có thể bị **retry burst** ngay khi kết nối trở lại.
5. `μ_rec` thực tế thấp hơn dự báo, kéo dài drain deadline.

Đối với production HA SLO, chạy hai loại test riêng:

- **Steady drain** sau consumer-only failure để đo headroom ứng dụng.
- **Failover + drain** sau mất một quorum member để đo tác động consensus, reconnect và duplicate.

Không gộp hai kết quả thành một con số “RabbitMQ recovery throughput” mà thiếu kịch bản.

## 14. Tạo tiêu chí pass/fail có thể tự động hóa

### 14.1. Một phép đo không đủ để chứng minh thông điệp không mất

Cuối run, phân nhóm event ID:

~~~text
published_attempted:
  Producer đã gọi basic.publish

broker_confirmed:
  Broker đã publisher-confirm ACK (và không bị mandatory return)

business_completed:
  Consumer đã commit nghiệp vụ thành công và ghi durable completion

rejected_or_parked:
  Event có terminal outcome hợp lệ theo chính sách

pending:
  Chưa có terminal outcome tại cutoff

duplicate_delivery:
  Một eventId có nhiều deliveries nhưng chỉ một business side effect
~~~

**Không lấy attempted published làm mẫu số của broker-confirmed** nếu producer timeout/connection dead; cũng không coi pending tại thời điểm burst vừa kết thúc là lost. Định nghĩa **cutoff và thời hạn hoàn tất** trước khi test.

Một phép kiểm tra sau thời gian chờ recovery:

\[
\text{confirmed\_IDs}\;\subseteq\;
\text{completed\_IDs}\;\cup\;\text{terminal\_failure\_IDs}
\]

Với các luồng bắt buộc mọi event hoàn tất thành công, yêu cầu `confirmed_IDs = completed_IDs` sau khi drain; nếu terminal failure được phép, kiểm tra những event đó nằm trong parking/DLQ bền vững và có lý do audit.

### 14.2. Báo cáo kết quả theo pha

| Giai đoạn | Target ingress | Actual confirm rate | ACK success rate | Backlog peak/end | P95/P99 latency | Alarms | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Warm-up | 250/s | Theo đo | Theo đo | Theo đo | Để tham khảo | Kiểm tra | Không tính vào soak SLO |
| Soak | 500/s | Theo đo | Theo đo | Theo đo | Theo đo | Không kỳ vọng | Pass nếu ổn định |
| Burst | 2.500/s | Theo đo | Theo đo | Theo đo | Theo đo | Theo budget | Pass nếu hấp thu an toàn |
| Recovery | 500/s | Theo đo | Mục tiêu 1.100/s | Giảm đến ngưỡng | Theo đo | Không kéo dài | Pass nếu deadline |
| Failure injection | Theo scenario | Theo đo | Theo đo | Theo đo | Theo đo | Theo scenario | Pass nếu recovery/integrity |

Không điền “500/s”, “1.100/s” vào cột **actual** khi chưa có kết quả test. Một producer được đặt rate 2.500/s nhưng chỉ đạt 1.800/s là **không đạt workload profile**; tuyệt đối không tuyên bố hệ thống đã chịu được 2.500/s vì command có flag đó.

### 14.3. Tiêu chí nghiệm thu ví dụ

Một test soak/burst/recovery có thể được coi là đạt nếu **đồng thời**:

1. Bơm đủ workload: actual confirmed publish rate đạt ít nhất ngưỡng hợp đồng ở pha tương ứng.
2. Soak đủ thời gian và không có trend backlog/disk/RAM tăng không kiểm soát ngoài expected retention.
3. Burst không làm broker unhealthy, vượt disk watermark hoặc buộc drop message.
4. Backlog đạt high-water mark có thể giải thích bằng `λ−μ` và message size.
5. Recovery đạt `B≤B_target` trong deadline đã công bố; xác nhận cả ready và unacked hoặc stream offset lag.
6. Consumer processing/E2E P95/P99 trong SLO riêng từng pha; lỗi tạm thời có alert và phục hồi trong RTO cho phép.
7. Các eventId đã broker-confirmed có outcome cuối cùng đầy đủ sau cutoff, không có missing IDs và chỉ có một business side effect khi duplicate delivery.
8. Node disks/CPU/IOPS/network có headroom đủ cho một member failure nếu yêu cầu HA.
9. Script benchmark đã ngừng hoàn toàn; không để producer/consumer test giữ kết nối hay message không mong muốn trong môi trường chung.

Nếu một điều kiện không đạt, kết luận **FAILED theo tiêu chí đó**, kèm biểu đồ và bước tái hiện. Không chỉ tính trung bình các tiêu chí thành một “điểm hiệu năng” rồi bỏ qua dữ liệu thất lạc.

## 15. Runbook chẩn đoán khi tải kéo dài hoặc burst không đạt

~~~mermaid
flowchart TD
    S["Soak / burst / drain FAILED"] --> PROF{"Producer có thật sự<br/>đạt target rate?"}
    PROF -->|Không| PC["Kiểm tra PerfTest JVM/CPU/network,<br/>confirms, credentials, publisher blocked"]
    PROF -->|Có| Q{"Queue ready/unacked<br/>có tăng?"}
    Q -->|Ready tăng| C["ACK thấp hơn ingress:<br/>consumer/DB/prefetch/leader"]
    Q -->|Unacked tăng| W["Handler/DB processing chậm,<br/>prefetch quá cao, ACK chưa đến"]
    Q -->|Không tăng| I{"Business completed IDs<br/>có đủ không?"}
    I -->|Không| LOSS["Xem mandatory returns, TTL,<br/>overflow, DLX, missing eventId"]
    I -->|Có| LAT["Đo P99 latency và resource headroom"]
    C --> NODE["Node CPU/disk/alarms,<br/>quorum health, retry storm"]
    W --> NODE
    PC --> NODE
    LOSS --> NODE
    LAT --> REPORT["Chốt nguyên nhân + tái kiểm thử"]
    NODE --> REPORT
~~~

### 15.1. Khi producer không đạt tốc độ đã yêu cầu

1. Kiểm tra **actual sent, confirmed, nacked, returned** từ PerfTest; target rate chỉ là lệnh điều khiển, không phải kết quả.
2. Kiểm tra CPU/JVM của chính load generator, GC, network interface, TLS handshake và số publishers/threads.
3. Kiểm tra publisher confirm window: đồng bộ chờ từng message thường giảm throughput; compare với asynchronous bounded confirms có cùng safety semantics.
4. Kiểm tra RabbitMQ connection blocked/flow control, disk alarm/memory alarm, queue length overflow, quyền hoặc routing.
5. Kiểm tra server disk write latency và quorum replication; nếu cluster đã đạt giới hạn, tăng load generator không giải quyết được.

**Không tắt publisher confirms** để đạt target rồi ghi nhận đó là kết quả của workload persistent có confirms.

### 15.2. Khi producer đạt target nhưng ACK rate thấp

Phân loại bằng đồ thị `ready` và `unacked`:

| Ready | Unacked | Giải thích thường gặp | Bước kế |
| --- | --- | --- | --- |
| Tăng | Ổn định thấp | Consumer capacity không bắt kịp | Scale consumers phù hợp hoặc giảm work time |
| Ổn định thấp | Tăng cao | Consumer giữ nhiều in-flight, commit/ACK chậm | Kiểm tra DB pool, prefetch, latency |
| Cả hai tăng | Tăng | Kết hợp quá tải và consumer bị treo/timeout | Kiểm tra connection, thread pool, server flow |
| Cả hai giảm nhưng completion thiếu | Có thể message bị TTL/drop/DLX hoặc metrics sai | Đối soát IDs, DLQ, mandatory returns |
| Ready bằng 0, unacked cao | Không rỗng thật; message đã dispatch nhưng chưa ACK | Đếm `ready+unacked` và business outcomes |

**Đặc biệt với prefetch:** RabbitMQ khuyến nghị thử các giá trị vừa phải (thường 100–300) thay vì mặc định càng cao càng tốt. Prefetch `0` là không giới hạn theo AMQP 0-9-1 (subject to queue type constraints); nó có thể làm consumer heap đầy, tăng redelivery burst sau reconnect. `basic.qos` không điều khiển số delivery trong `basic.get` polling theo cùng cách.

### 15.3. Khi backlog giảm rất chậm sau recovery

Đừng vội tăng consumers từ 2 lên 200:

1. Xác nhận `μ_ack > λ` bằng số đo trong cửa sổ 1–5 phút, không chỉ nhìn queue size có vài điểm giảm.
2. Quan sát **DB throughput/transactions/sec**, lock wait và connection pool; nếu DB đã bão hòa, thêm consumers có thể làm ACK rate **giảm** do contention.
3. Kiểm tra retry/backoff và dead-lettering làm một event quay lại nhiều lần; đo business completion IDs thay vì deliveries.
4. Kiểm tra quorum leader CPU/disk IO, follower sync và node placement, không chỉ tổng CPU cluster.
5. Tính lại `T_drain_estimated` với tốc độ ròng hiện tại; nếu deadline không khả thi, áp dụng load shedding đã được phê duyệt, throttle publisher, batch business work hoặc scale downstream.
6. Với stream, kiểm tra lag trên **partition/consumer group**, không dùng ready/unacked để kết luận catch-up.

**Ví dụ quyết định:** nếu backlog còn 300.000, ingress thực 700/s và ACK 800/s, net drain chỉ 100/s → khoảng **50 phút**. Muốn hết trong 10 phút, cần net drain ít nhất `300.000/600=500/s` → ACK mục tiêu **1.200/s** khi ingress 700/s; phải xác minh DB/queue leader có headroom trước khi scale.

### 15.4. Khi disk/RAM tăng trong soak test

**Có hai loại tăng trưởng khác nhau:**

- Tăng do **retention/backlog có lý do**: stream giữ 24 giờ log, consumer ACK chậm, retry/DLQ tích dữ liệu, quorum compaction chưa kịp.
- Tăng do **rò rỉ/không ổn định**: số consumers, connections, unacked, heap, file handles tăng bất thường khi traffic/retention đã ổn định.

Kiểm tra disk free **từng node**, log sizes/compaction phases, stream segment deletion, quorum WAL/replica catch-up. Không xóa trực tiếp file WAL/stream segments trong RabbitMQ data directory; làm vậy có thể phá dữ liệu/consensus.

### 15.5. Khi P99 cao nhưng average vẫn đẹp

Các nguyên nhân phổ biến:

- Một số message lớn bất thường cần nhiều disk/network/serialization.
- DB transaction/GC pause/tài nguyên bị tranh chấp trong thời gian ngắn.
- Raft leader election hoặc follower catch-up sau failover.
- Publisher confirms bị dồn vào batches khi disk flush chậm.
- Retry/backoff làm một số event cũ rất lâu mới commit.
- Message timestamp lệch giờ giữa producer và consumer.

Dùng histograms, trace theo eventId, phases overlay, message size buckets và node IO latency. Không kết luận “P99 RabbitMQ latency” từ **P99 của handler DB** hoặc trộn P99 của steady+burst thành một.

## 16. Tổ chức một thí nghiệm có thể tái lập

### 16.1. Test manifest / worksheet

Trước mỗi run, ghi:

~~~yaml
experiment:
  id: perf-orders-soak-burst-drain-001
  environment: isolated-lab
  rabbitmq_version: "<version thực tế>"
  perf_test_version: "<version thực tế>"
  vhost: perf-lab
  queue: perf.orders.quorum.q
  queue_type: quorum
  queue_members_expected: 3
  publisher_confirms: true
  consumer_ack_mode: manual
  prefetch: 200
  payload_size_bytes: 2048
  phases:
    - name: warmup
      ingress_messages_per_second: 250
      duration_seconds: 300
    - name: steady
      ingress_messages_per_second: 500
      duration_seconds: 3600
    - name: burst
      ingress_messages_per_second: 2500
      duration_seconds: 90
    - name: recovery
      ingress_messages_per_second: 500
      until: "ready_plus_unacked_below_target"
  success_criteria:
    recovery_deadline_seconds: 480
    confirmed_event_id_integrity: true
    no_disk_or_memory_alarm: true
~~~

Manifest là **minh họa tài liệu**, không phải một file riêng cần tạo trong workspace theo nhiệm vụ này. Tham số `rabbitmq_version`/`perf_test_version` phải điền **bằng giá trị đo được tại môi trường chạy**, không thay bằng một phiên bản được giả định.

### 16.2. Cách đọc kết quả theo “failure budget”

Giả sử SLO chỉ cho phép tối đa **8 phút** recovery sau burst:

~~~text
Backlog peak measured      201.000 messages
Ingress during recovery      500 messages/s
ACK rate observed          1.100 messages/s
Net drain observed           600 messages/s
Theoretical drain time       335 seconds
Actual drain time            390 seconds
Recovery deadline           480 seconds
~~~

Nếu metrics chứng minh **390 giây** là thời điểm ready+unacked giảm về ngưỡng và integrity check đủ, drain deadline đạt; chênh lý thuyết 55 giây có thể đến từ reconnect, scheduling, uneven ACK throughput, DB latency hoặc polling interval. Cần giữ các số đo **actual** minh họa tách biệt với kết quả chạy thật.

Nếu actual 550 giây, test **FAILED về recovery deadline**, dù throughput trung bình cả ngày vẫn lớn hơn 500/s. Báo cáo thêm net drain trong các cửa sổ, thời gian gap sau failover và event age để giải thích.

### 16.3. Trình tự bảo đảm tính lặp lại

1. Snapshot cấu hình cluster, queue type, members, vhost ACL, policies và disk baseline **trước khi test**.
2. Đảm bảo queue names không chứa backlog từ run trước. Chỉ xóa/khôi phục **tài nguyên test đã được phép**, không purge queue chung hoặc đang lưu business data.
3. Đồng bộ clocks/NTP; ghi ISO timestamps cho phase starts/ends và thay đổi tải.
4. Warm-up đủ thời gian, xác nhận metrics scrape và load generator hoạt động.
5. Chạy soak và burst với **giới hạn thời gian / tổng messages / disk budget**; không bỏ rate limiter.
6. Bật/scale consumers để drain, vẫn cho producers gửi theo workload yêu cầu.
7. Chờ đạt condition theo độ sâu queue **và** business completion, timeout hữu hạn.
8. Đối soát confirmed eventIds với completed/terminal failures, ghi duplicate/retry/return.
9. Lưu report phase-by-phase và artifact cấu hình; chỉ sau đó dọn **queue/vhost lab riêng** có thể bỏ.

### 16.4. Ngăn load generator là bottleneck

Một publisher duy nhất có giới hạn CPU/network/confirm window. Đừng kết luận RabbitMQ broker chỉ đạt 30.000/s khi PerfTest JVM bị GC, container bị CPU throttling hoặc client đường mạng đang bão hòa.

Đo load generator cùng với broker:

- CPU sử dụng, JVM GC pauses, heap, native memory.
- Network sent/received bytes, socket retries.
- Target vs actual publishes, confirms/nacks/returns.
- TLS overhead, number of producers/connections/channels.
- Burst scheduling accuracy, clock synchronization và sampling interval.

**Thực hành:** chạy thêm một PerfTest client trên host khác (trong lab) và so sánh nếu broker còn headroom; dùng nhiều PerfTest instances để mô phỏng nhiều workloads/queues thay vì tăng một queue duy nhất vô hạn.

## 17. Ma trận bài kiểm thử thực hành

| ID | Kịch bản | Workload cụ thể | Điều kiện kiểm tra |
| --- | --- | --- | --- |
| T01 | Warm-up ngắn | 250/s trong 5 phút | Tách khỏi kết quả steady |
| T02 | Soak một queue | 500/s trong 1 giờ | Queue depth ổn định, không alarm, P95/P99 đạt |
| T03 | Burst 5× | 2.500/s trong 90 s | Đúng actual publish rate, theo dõi peak backlog |
| T04 | Consumer 450/s khi ingress 500/s | 600 s | Backlog tăng khoảng 30.000 nếu không drop/expire |
| T05 | Consumer 600/s khi burst 2.500/s | 90 s | Backlog tăng thêm khoảng 171.000 |
| T06 | Recovery ACK 1.100/s khi ingress 500/s | Đến khi drain | Net drain khoảng 600/s, lý thuyết 335 s |
| T07 | Recovery ACK bằng ingress | Bắt đầu với backlog lớn | Backlog không giảm; test kết luận không đạt |
| T08 | Producer dừng hoàn toàn | Xả backlog không có ingress | Phân biệt drain `B/μ` với `B/(μ−λ)` |
| T09 | Thay prefetch 1/50/200/500 | Giữ workload giống nhau | Tìm throughput plateau và unacked/heap |
| T10 | Message size 1 KiB/10 KiB/100 KiB | Giữ số message/s | So sánh disk/network/confirm P99 |
| T11 | Soak nhiều queues | Phân bố leaders/consumers | Kiểm tra cluster utilization, không suy từ single queue |
| T12 | DB latency tăng gấp 5 | App consumer thật | Processing P99, ACK rate, backlog và recovery |
| T13 | Quorum mất một member | Cluster ba members thật | Failover/RTO, confirms, redelivery, catch-up |
| T14 | Lỗi destination DLX | Retry/parking queue lab | Không che dữ liệu mất sau khi main queue giảm |
| T15 | Disk alarm trong lab | Threshold cô lập, workload hạn chế | Publisher bị blocked, không mất confirmed events |
| T16 | Crash consumer sau DB commit | Fault injection | Redelivery duplicate, một business effect |
| T17 | Stream reader chậm/replay | Native Stream Protocol | Offset lag giảm, log vẫn theo retention |
| T18 | Ngừng PerfTest abrupt | Một số confirms unknown | Dùng eventId/idempotency, không kết luận mất hết |
| T19 | Chỉ một load generator bão hòa | Đo JVM/CPU/network | Phân biệt bottleneck client với broker |
| T20 | Soak + burst + failover tổng hợp | Kết hợp theo kịch bản được duyệt | Đánh giá recovery deadline thực sau sự cố |

**Chạy theo từng case có định danh riêng**; không thay đổi nhiều biến (message size, prefetch, queue type, consumer concurrency) trong cùng một test rồi quy kết nguyên nhân. Khi cần thử 5× traffic, giới hạn duration và capacity budget để không làm môi trường lab hết disk.

### Lab A — Xây dựng baseline tải kéo dài

1. Provision `perf.orders.quorum.q` trên cluster lab ba node, kiểm tra membership và disk free.
2. Chạy PerfTest một producer/một consumer, message 2.048 byte, confirms, manual ACK, prefetch 200, 500/s trong 60 phút.
3. Xem actual confirmed publish rate, ACK rate, ready+unacked sau mỗi phút và P95/P99 confirm/consumer latency.
4. Biểu diễn slope của `messages_ready`, `messages_unacknowledged`, disk used và RSS/JVM memory.
5. Kết luận chỉ đạt soak khi hệ thống ổn định, không chỉ vì broker còn sống đến hết giờ.

**Đầu ra cần nộp:** manifest, biểu đồ bốn metrics chính, queue member status, accepted/ACK totals, SLO pass/fail.

### Lab B — Burst và mô hình backlog

1. Chạy mô hình `BacklogDrainModel` bằng Java 17, ghi kết quả 30.000 + 171.000 = 201.000.
2. Dùng PerfTest `--variable-rate` để tạo 500/s → 2.500/s → 500/s với thời lượng phù hợp.
3. Dùng consumer process/ứng dụng có khả năng thay đổi work time hoặc concurrency theo từng pha để khớp giả định 450/s → 600/s → 1.100/s. **Không dùng một consumer-rate cố định** rồi báo so sánh đúng mô hình.
4. Kiểm tra backlog peak đo thực tế. Nếu khác, phân tích actual sent/confirmed, ACK, redelivery, TTL và sampling.
5. Tính lại drain theo **actual** net drain và ghi sai số so với lý thuyết.

**Đầu ra cần nộp:** biểu đồ có đánh dấu phase boundaries, `B_peak`, `T_drain_actual`, `T_drain_theoretical`, lý do sai khác.

### Lab C — Drain có traffic mới

1. Prepopulate 100.000 persistent messages vào một **queue test riêng** mà consumer chưa chạy.
2. Chạy consumer-only 1.000/s, không có producer; thời gian lý tưởng ≈100 giây.
3. Lặp lại với producer tiếp tục đưa 500/s và consumer ACK được 1.000/s; thời gian lý tưởng ≈200 giây.
4. Kiểm tra cả `ready` và `unacked`, không chỉ queue ready.
5. Ghi lại `eventId`/terminal outcomes; làm rõ vì sao một message bị DLX/TTL không phải là business completed.

**Đầu ra cần nộp:** so sánh hai drain curves và tính toán `B/(μ−λ)` bằng tốc độ đo.

### Lab D — Consumer prefetch và database bottleneck

1. Dùng Spring listener với `prefetch=1`, `50`, `200`, `500`; giữ số consumers, message size và producer rate giống nhau.
2. Đo actual ACK throughput, `unacked`, CPU/heap của consumers, database transaction latency và duplicate count.
3. Tăng concurrency từ 2 lên 4 rồi 8 (nếu hạ tầng cho phép), **không** tăng vô hạn.
4. Xác định điểm throughput ngừng tăng vì database pool hoặc quorum leader saturation.
5. Chọn prefetch/concurrency có latency/headroom tốt nhất, không tự chọn giá trị lớn nhất.

### Lab E — Failover, retry và integrity

1. Với quorum queue ba members healthy, publish một tập events có `eventId` duy nhất, bật confirms.
2. Dừng một member/leader **chỉ trên cluster lab**, đo gián đoạn confirms, redelivery và thời gian consumers tiếp tục ACK.
3. Khôi phục member và quan sát follower catch-up, disk IO, recovery drain time.
4. Gây consumer crash sau DB commit nhưng trước ACK, kiểm tra event redelivered và không tạo business side effect trùng.
5. Đối soát confirmed IDs với completed/terminal failures trước khi dọn dữ liệu test.

**Đầu ra cần nộp:** bảng failure interval, RTO, confirm P99, số duplicate deliveries và kết quả idempotency.

### Lab F — Stream offset lag

1. Tạo stream lab với retention đã đặt và replica membership xác minh.
2. Dùng **Stream PerfTest/native Stream Client**, đưa producer rate cao hơn consumer processing rate một khoảng thời gian.
3. Đo offset lag **theo consumer/partition**, sau đó tăng consumer capacity hoặc giảm ingress để lag giảm.
4. Tính catch-up time theo tốc độ ròng; không dùng `messages_ready` như work queue.
5. Xác nhận record vẫn giữ theo retention sau khi consumer bắt kịp; kiểm tra nguy cơ retention xóa record trước khi consumer đọc.

## 18. Câu hỏi tự đánh giá

1. Soak test khác burst test và backlog recovery test ở mục tiêu đo nào?
2. Vì sao `publisher confirm ACK` không được dùng thay `consumer ACK` trong tính tốc độ xả tồn đọng?
3. Một queue nhận 900/s, consumer hoàn tất 650/s trong 8 phút; backlog tăng bao nhiêu?
4. Backlog đang là 150.000, producer vẫn gửi 700/s và consumers ACK 1.000/s; drain lý tưởng mất bao lâu?
5. Nếu `μ_rec=λ_rec` thì tăng thời gian chạy test có làm backlog về 0 được không?
6. Tại sao `messages_ready=0` chưa chắc đã drain xong?
7. `--consumer-rate` của PerfTest được giới hạn theo **mỗi consumer** hay tổng mọi consumers?
8. Vì sao không so sánh benchmark persistent+confirms với nonpersistent+autoAck như hai cấu hình có cùng data safety?
9. Khi publisher process và consumer process khác nhau, tại sao PerfTest cần `--use-millis` nếu muốn tính latency?
10. Vì sao một quorum queue ba members có throughput/availability khác classic queue ở cluster ba node?
11. Tại sao stream log còn dữ liệu sau khi consumer đã bắt kịp offset cuối?
12. Một DLX làm main queue giảm sâu nhưng business completion không tăng; nên báo “drain thành công” không?
13. Vì sao tốc độ ACK 1.100/s không có nghĩa có thể drain 201.000 messages trong 183 giây khi producer vẫn gửi 500/s?
14. Soak queue depth ổn định nhưng RAM của một pod tăng dần không hồi phục; test nên được đánh giá thế nào?
15. Vì sao tăng concurrency lên 100 có thể làm DB throughput giảm so với 8 consumers?
16. Chỉ số nào phân biệt load generator bị nghẽn với RabbitMQ broker bị nghẽn?
17. Một nhóm events đã publisher-confirmed nhưng thiếu completion sau cutoff; cần tìm ở đâu trước khi gọi là mất message?
18. Vì sao recovery deadline cần định nghĩa trước khi load test và đo riêng từng pha?

## 19. Checklist trước khi chấp nhận kết quả performance test

1. **Phạm vi đúng:** RabbitMQ version, queue type, replica membership, topology, vhost, policies và downstream giống kịch bản cần kiểm thử.
2. **Tải đúng:** desired/actual rates đã đối chiếu, message sizes/headers thực tế, fan-out per-queue chính xác.
3. **Safety đúng:** persistent messages, publisher confirms, manual ACK, retry/DLX và idempotency giống production.
4. **Các pha rõ:** warm-up, steady soak, burst, recovery, cool-down và fault injection có start/end timestamps.
5. **Thời gian đủ:** soak đủ dài để thấy backlog, memory, disk và compaction/retention behavior.
6. **Metrics đầy đủ:** client sent/confirmed/returned, queue ready/unacked/acked/redelivered, node disk/memory/CPU/network, app business completions.
7. **Latency đúng:** P95/P99 theo từng pha, cross-process clocks đồng bộ và phân biệt protocol latency với business E2E.
8. **Drain đúng:** dùng `B/(μ_ack−λ)` với tốc độ đo, tính cả traffic mới; report theoretical vs actual.
9. **Failure đúng:** test redelivery, restart, network/blocking và node fault **chỉ ở lab** với timeout/stop condition.
10. **Integrity đúng:** confirmed eventIds có terminal outcomes, không missing ID, duplicate không tạo nhiều business effects.
11. **Capacity đúng:** không kích hoạt disk/memory alarms ngoài scenario, có headroom cho peak và replica catch-up.
12. **Đưa ra quyết định:** pass/fail cho từng SLO; nêu bottleneck và cấu hình tối ưu có thể tái lập.

## 20. Tài liệu tham khảo chính thức

- [RabbitMQ — PerfTest](https://perftest.rabbitmq.com/): `--rate`, `--variable-rate`, `--consumer-rate`, `-z`, confirms, prefetch, pre-population, latency và export Prometheus.
- [RabbitMQ — Performance Testing](https://www.rabbitmq.com/docs/perf-tuning): tổng quan các yếu tố ảnh hưởng throughput/latency và cách benchmark với topology thật.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics` và `/metrics/detailed`, queue coarse/delivery metrics, scrape overhead.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): messages ready/unacked, rates, health, memory và disk alarms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, prefetch, publisher confirms và redelivery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): phạm vi `basic.qos`, consumer prefetch và tradeoffs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, asynchronous confirmations, returns và flow control.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free watermark và publisher blocking.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và tác động toàn cluster.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue 4.x, storage semantics và performance.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, members, replication, delivery limit, prefetch và recovery.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets, retention, Stream Protocol và throughput-oriented workloads.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): outages, unknown publish outcomes, client recovery và duplicate handling.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel, basicPublish, confirms, consume, basicAck, recovery.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch, concurrency, ACK modes và xử lý consumer errors.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): đo business processing và publication timing trong Spring.

> **Ghi nhớ:** **Soak** chứng minh tải ổn định lâu dài, **burst** chứng minh khả năng hấp thu đỉnh, **drain** chứng minh khả năng hoàn tất nợ công việc sau khi hồi phục. Với work queue, backlog tăng khi `λ > μ_ack` và chỉ giảm khi `μ_ack > λ`; thời gian xả gần đúng là `B/(μ_ack−λ)`, **không phải `B/μ_ack` khi producers vẫn chạy**. Chỉ chấp nhận benchmark khi data safety, duplicate/idempotency, P95/P99, queue depth, disk alarms và business outcomes đều được đo trên **cùng một workload đúng nghĩa**.
