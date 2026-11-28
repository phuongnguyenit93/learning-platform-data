# Điều chỉnh prefetch, concurrency và số queue dựa trên số đo

Một RabbitMQ consumer có thể xử lý chậm dù broker còn CPU rảnh, và ngược lại, hàng trăm consumer có thể cùng tranh giành một queue khiến độ trễ tăng nhưng throughput gần như không đổi. Ba nút điều chỉnh thường bị dùng theo cảm tính là **prefetch**, **concurrency** và **số queue**. Chúng can thiệp ở ba tầng khác nhau: prefetch quyết định **bao nhiêu delivery đang chờ ACK**, concurrency quyết định **bao nhiêu tác vụ có thể xử lý song song**, còn số queue quyết định **bao nhiêu đường xử lý queue độc lập có thể được phân tán trên các node/CPU**. Tăng cả ba cùng lúc không phải tuning; đó là một thử nghiệm không thể xác định nguyên nhân.

Bài thuộc chương **Hiệu năng và dung lượng** của module RabbitMQ. Chúng ta xây một quy trình **đo → đặt giả thuyết → thay một biến → đo lại → quyết định/rollback** cho hệ thống messaging bất đồng bộ dùng Java/Spring AMQP, exchange, queue, binding và routing. Bài liên hệ publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, giới hạn tải, bảo mật, cluster và quan sát hệ thống. Các con số về throughput hay prefetch dưới đây là **ví dụ có giả định**, không phải giá trị cấu hình “tối ưu chung” cho mọi RabbitMQ workload.

> **Kết luận định hướng:** Nếu một consumer đói dữ liệu vì chờ round trip/ACK, hãy thử **prefetch**. Nếu các handler độc lập có thể xử lý thêm nhưng chưa đủ worker, hãy thử **concurrency**. Nếu một queue/queue leader đã bão hòa và tăng consumer không tăng throughput, hãy đo và cân nhắc **chia tải qua nhiều queue**. Nếu bottleneck thật là database, disk, downstream API hoặc network, tăng ba thông số này có thể làm hệ thống tệ hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `basic.qos(prefetch)`, `messages_unacknowledged`, prefetch theo **consumer**, consumer concurrency và queue parallelism.
2. Xây baseline bằng **publish/enqueue/deliver/ACK rates**, queue Ready/Unacked, oldest message age, consumer capacity, p95/p99 latency, memory/disk và CPU.
3. Áp Little's Law `L = λ × W` để **ước lượng** số in-flight cần thiết và phân biệt steady state với backlog tăng không ổn định.
4. Lập phép đo prefetch từ nhỏ đến vừa, tránh `prefetch=0` vô hạn hay prefetch lớn khi handler dùng nhiều RAM.
5. Chọn số concurrent consumers theo CPU-bound/I/O-bound workload, thread/DB pool/downstream quotas, đồng thời giữ manual ACK/idempotency.
6. Hiểu giới hạn **single-queue hot path** và vì sao nhiều queues có thể giúp broker sử dụng thêm cores và phân tán quorum queue leaders.
7. Chia queue theo key có chủ đích (tenant/order ID), bảo vệ ordering, tránh hot shard và kiểm soát số queue tăng quá mức.
8. Cấu hình `SimpleMessageListenerContainer` và `DirectMessageListenerContainer` bằng Spring Boot 3.5, hoặc `basicQos` bằng Java Client.
9. Chạy benchmark an toàn, so sánh ma trận prefetch × concurrency × queue count và quyết định bằng **SLO + cost + data correctness**.
10. Viết runbook điều chỉnh/rollback và kiểm thử dưới tải, failover, redelivery và retry.

## 2. Ba biến chỉnh ở ba nơi khác nhau

```mermaid
flowchart LR
    P["Publishers\nλ_in events/s"] --> EX["Exchange + bindings"]
    EX --> Q1["orders.q.0\nqueue leader"]
    EX --> Q2["orders.q.1\nqueue leader"]
    EX --> Q3["orders.q.2\nqueue leader"]
    Q1 --> C1["Consumer C1\nprefetch P"]
    Q1 --> C2["Consumer C2\nprefetch P"]
    Q2 --> C3["Consumer C3\nprefetch P"]
    Q3 --> C4["Consumer C4\nprefetch P"]
    C1 --> DB["DB / downstream API"]
    C2 --> DB
    C3 --> DB
    C4 --> DB
```

| Biến | Tác động trực tiếp | Không tự giải quyết | Cái giá phải trả |
|---|---|---|---|
| **Prefetch P** | Giới hạn deliveries **chưa ACK** trên mỗi consumer; giúp pipeline không bị đói vì chờ lô kế tiếp | Handler CPU chậm, DB hết connection, broker single-queue bottleneck | In-flight RAM, unfair dispatch, redelivery lớn khi crash |
| **Concurrency C** | Số consumer/subscription/handler có thể tiến hành độc lập | Queue leader đã bão hòa, DB quá tải, tính tuần tự bắt buộc | Channels/threads/connections, contention, downstream load |
| **Queue count Q** | Nhiều queue leaders/hot paths có thể phân phối trên nhiều cores/nodes | Producer key skew, consumer logic sai, thiếu RAM/disk | Metadata, queue processes, replicas, routing, vận hành/ordering |
| **Replica count R** | HA/durability của quorum queue và overhead đồng thuận | Throughput đơn queue một cách mặc định | Disk/network/Raft consensus, failover complexity |

**Cảnh báo:** `prefetch=100` không có nghĩa một consumer có thể chạy **100 business handlers song song**. Nó chỉ cho phép broker gửi nhiều deliveries chưa ACK tới consumer. Concurrency thực tế còn tùy listener thread model và cách xử lý asynchronous, còn prefetch cao có thể chỉ làm **một thread giữ hàng trăm messages chờ**.

## 3. Một message đi qua đâu khi ta đo?

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer/handler
    participant D as DB/API
    P->>B: basic.publish(eventId)
    B->>Q: enqueue nếu routing khớp
    B-->>P: publisher confirm ACK
    Q->>C: deliver (tính vào Unacked)
    C->>D: xử lý nghiệp vụ
    D-->>C: commit / kết quả
    C-->>B: basic.ack (từ channel nhận)
    Note over P,C: Không được suy business success từ publisher confirm
```

Điều cần biết:

- `messages_ready` là message **chưa được giao**, còn `messages_unacknowledged` là message **đã giao nhưng consumer chưa ACK**.
- `publisher confirm` phản ánh broker chấp nhận publish theo semantics queue; **không chứng minh** consumer đã xử lý.
- Một publish có thể fanout tới nhiều queue, nên **queue ingress rate không nhất thiết bằng publisher operations rate**.
- `basic.nack(requeue=true)` hoặc mất connection có thể tạo redelivery. Redelivery count không bằng số business events mới.
- Với `acknowledge-mode=auto` của **Spring AMQP**, container ACK khi handler thành công; nó **khác AMQP autoAck=true**, vốn settle delivery ngay không chờ xử lý.
- `prefetch` thường chỉ có ý nghĩa khi cần tracking ACK; với AMQP auto-ack, broker không giữ outstanding delivery tới lúc consumer xử lý xong.

## 4. Bắt đầu bằng SLO và đơn vị đo, không bằng YAML

Một tuning experiment cần tối thiểu:

| Nhóm | Chỉ số | Cách đọc |
|---|---|---|
| **Lưu lượng vào** | Publish attempts/s, broker confirmed/s, queue ingress/s | Phân biệt attempts/confirm/queue fanout |
| **Lưu lượng ra** | Consumer deliveries/s, ACK/s, redelivery/s, DLQ ingress/s | ACK/s chỉ đo settle, không thay business success |
| **Backlog** | Ready, Unacked, tổng, oldest eligible message age | Phân biệt chờ và đang xử lý |
| **Khả năng cung cấp** | Consumers, consumer capacity, prefetch, active handlers | Capacity là gợi ý về khả năng giao ngay, không phải CPU% |
| **Độ trễ** | End-to-end p50/p95/p99, handler duration p95/p99, confirm p95/p99 | Tail latency có thể xấu dù throughput tăng |
| **Broker** | CPU/scheduler, RSS/memory alarm, disk free/I/O, leader locations | Queue leader có thể nghẽn dù tổng CPU node thấp |
| **Ứng dụng** | CPU, GC, threads, heap, DB pool utilisation, HTTP quotas | Concurrency chỉ tốt khi downstream có headroom |
| **Độ đúng** | Duplicate side effects, idempotency hits, errors, requeues | Tăng throughput mà mất dữ liệu không phải thành công |

### Một hợp đồng đo tham khảo

```text
Business case: orders.created.v1 (event trung bình 2 KiB)
Peak input target    : 2.000 events/s
End-to-end p95 target: < 2 s trong steady state
Backlog recovery     : xử lý hết 1.000.000 events trong 30 phút
Durability           : quorum queue 3 members, publisher confirms
Correctness          : business eventId idempotent, không double-charge
Service budget       : DB tối đa 2.500 writes/s
Experiment window    : 10 phút warmup + 20 phút ổn định
```

**Các giá trị trên chỉ là dữ liệu giả** để hướng dẫn thiết kế thí nghiệm. Chỉ chọn cấu hình khi đáp ứng **cả throughput, latency, correctness, resource headroom và chi phí**.

## 5. Ba tình huống có cùng queue depth nhưng quyết định khác nhau

| Snapshot | Giả thuyết đầu tiên | Thử tiếp |
|---|---|---|
| Ready tăng, Unacked thấp, consumer capacity thấp, handler CPU thấp | Consumer bị đói delivery hoặc prefetch quá nhỏ | Tăng prefetch một bước; quan sát ACK rate/p95 |
| Ready tăng, Unacked gần `C × P`, handler p99 cao, DB pool 100% | Downstream/handler đã nghẽn | Điều tra DB, giảm cạnh tranh, không tăng concurrency |
| Ready tăng, ACK rate không tăng dù tăng C, broker queue leader core bão hòa | **Single-queue bottleneck** | Kiểm tra queue topology, cân nhắc shard nhiều queues |
| Ready=0, Unacked cao, consumer lag lớn | Phần lớn messages đã nằm trong handler/consumer buffer | Giảm prefetch/in-flight, xem long-running work |
| Ready tăng, consumer_count=0 | Consumer không chạy, permission/vhost sai | Khôi phục consumer, chưa cần tuning |
| Ready thấp nhưng lost business events | Routing/TTL/overflow/consumer correctness | Mandatory returns, DLQ, app audit; không "tăng tốc" |

**Không suy diễn capacity 100% là consumer đủ nhanh.** RabbitMQ tính consumer capacity là phần thời gian queue có thể giao ngay cho consumer; queue có consumer nhưng **không có message traffic** vẫn có thể báo capacity 100%.

## 6. Prefetch: ý nghĩa thật của basic.qos

RabbitMQ AMQP 0-9-1 dùng `basic.qos` để giới hạn số **deliveries chưa được ACK**; so với định nghĩa per-channel trong AMQP 0-9-1, RabbitMQ thường áp `prefetch_count` **cho mỗi consumer** trên channel.

```java
// RabbitMQ Java Client, trong channel của một consumer manual-ACK.
channel.basicQos(20); // Per-consumer prefetch mặc định của RabbitMQ.
channel.basicConsume("orders.created.q", false, deliverCallback, tag -> {});
```

Nếu channel có hai consumer và `basicQos(20)`:

```text
consumer A: tối đa ~20 deliveries chưa ACK
consumer B: tối đa ~20 deliveries chưa ACK

Tổng có thể tới ~40, không phải giới hạn chung 20.
```

Đây là đặc điểm triển khai RabbitMQ; **không mang cùng diễn giải này sang broker AMQP khác**. `basicQos(0)` thường là **không giới hạn**, cực kỳ rủi ro nếu client tiếp nhận nhanh hơn xử lý. Từ **RabbitMQ 4.3**, global/channel-wide prefetch cũ đã **deprecated và disabled mặc định**; không dựa vào `basicQos(n, true)` cho thiết kế mới. Ưu tiên per-consumer prefetch.

### Prefetch không bằng batch size

| Thiết lập | Mục đích |
|---|---|
| `prefetch=20` | Broker có thể giao tối đa khoảng 20 deliveries chưa ACK cho mỗi consumer |
| `batchSize=10` trong SMLC | Spring container có thể gom/ACK theo batch theo cấu hình; **có thể tăng prefetch nếu prefetch nhỏ hơn batchSize** |
| Concurrency=5 | Năm consumer có thể làm việc song song theo container |
| `messages_unacknowledged=100` | Snapshot có thể gần `5 × 20` nếu cả năm consumer full prefetch |
| Message batch ở publisher | Một tập logical events trong payload/transport; có semantics khác QoS |

Với Spring AMQP, prefetch và batch/transaction controls có thể tương tác; đừng giả định đặt `prefetch=1` luôn có hiệu lực nếu `batchSize` hoặc transaction size lớn hơn.

## 7. Prefetch thấp, vừa và quá cao

| Prefetch | Tác động dự kiến | Dùng khi |
|---|---|---|
| **1** | Bảo thủ, công bằng hơn, ít in-flight; có thể giảm throughput do round trips | Công việc rất nặng, yêu cầu giữ memory nhỏ, xử lý từng tác vụ |
| **5–20** | Giảm starvation nhưng giữ backlog phía client ở mức vừa | Handler có I/O, payload lớn hoặc muốn giới hạn blast radius |
| **50–100** | Có thể tăng throughput cho workload ACK thường xuyên, handler nhỏ | Đã đo memory và queue latency |
| **100–300** | RabbitMQ docs ghi nhận thường cho throughput tốt ở nhiều workload | **Chỉ dùng sau đo** với payload/handler phù hợp, có headroom |
| **1.000+** | Diminishing returns; unfair dispatch/in-flight memory lớn | Trường hợp đặc biệt được benchmark, không phải mặc định |
| **0 (unlimited)** | Không giới hạn số unacked theo consumer | **Tránh** trong hệ thống cần backpressure/độ tin cậy |

Không có **“prefetch tốt nhất”**. Với message body 1 MiB và 50 consumers, prefetch 1.000 có thể cho phép tới 50.000 deliveries chưa ACK, gây áp lực RAM/lưu lượng/copy object đáng kể. Ngược lại, payload chỉ vài trăm byte và handler ít I/O có thể chịu prefetch lớn hơn nhưng không nhất thiết chạy nhanh hơn.

### Công bằng giữa consumers

Khi prefetch cao, một consumer có thể nhận trước lượng lớn message rồi xử lý chậm, trong khi consumer khác nhanh hơn lại thiếu message. Với workload mà service times biến thiên mạnh (job 10 ms xen job 30 s), prefetch quá cao làm **head-of-line blocking** trong buffer và tăng tail latency. Giảm prefetch đôi khi **tăng throughput hữu ích hoặc giảm p99**, dù broker gửi ít message hơn mỗi lần.

## 8. Ước lượng prefetch bằng Little's Law và giới hạn tài nguyên

**Little's Law** cho hệ thống ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số tác vụ trung bình **đang ở trong một phạm vi đo xác định**;
- \(\lambda\): throughput hoàn tất trung bình (message/s) **của phạm vi đó**;
- \(W\): thời gian tác vụ đi qua **chính phạm vi đó**, đo bằng giây.

Nếu một consumer xử lý trung bình \(\lambda_c=50\) messages/s và mỗi delivery giữ trạng thái in-flight trung bình \(W=0{,}10\) giây, thì:

\[
L_c \approx 50 \times 0{,}10 = 5
\]

Giá trị này chỉ gợi ý **số in-flight trung bình**. Một phép thử có thể chọn prefetch 5, 10, 20 để giữ buffer và chấp nhận biến thiên; **không khẳng định prefetch=5 tối ưu**. Với handler đơn luồng, \(L\) của *đang thực sự chạy business code* có thể chỉ là 1; phần delivery chưa ACK còn lại **đang đợi trong client buffer**. Muốn ước tính prefetch tránh network starvation, cần đo **delivery/ACK round trip và tốc độ tiêu thụ** riêng, không gộp mù quáng queue waiting time của toàn hệ thống vào \(W\).

### Giới hạn mềm bằng RAM

Giả sử có:

- \(C\): số consumers đang hoạt động đồng thời;
- \(P\): prefetch mỗi consumer;
- \(B_{95}\): kích thước payload p95;
- \(K\): hệ số overhead bộ nhớ ứng dụng (object headers, deserialisation, framework, buffer);
- \(M_\text{budget}\): bộ nhớ ứng dụng **cho riêng deliveries in-flight**.

Một **upper-envelope thô**:

\[
M_\text{in-flight} \lesssim C \cdot P \cdot B_{95} \cdot K
\]

Đây không phải một upper bound toán học chính xác: p95 **không chặn các payload lớn hơn**, còn compression, off-heap và internal buffering có thể khác. Với payload có đuôi dài, phải đo **max message size** và heap snapshots/GC thực tế.

Ví dụ \(C=20\), \(P=50\), \(B_{95}=16\,KiB\), \(K=2\) cho kết quả khoảng **31,25 MiB** cho phần ước tính này; phải cộng nhiều loại memory khác và chừa headroom. Không đặt prefetch chỉ theo số messages mà bỏ qua kích thước bodies.

### Giới hạn prefetch theo tổng tải

Một guardrail dễ kiểm tra:

\[
\text{Outstanding}_{max,\text{theory}} \approx
\text{Pods} \times \text{Consumers per pod} \times \text{Prefetch}
\]

Với 8 pods × 5 consumers/pod × prefetch 100, lý thuyết có thể có **4.000 deliveries chưa ACK**. Nếu một consumer crash, những deliveries chưa ACK của nó có thể redeliver, làm tăng khối lượng retry. Hãy đo **blast radius** và idempotency trước khi tăng P.

## 9. Concurrency là số tác vụ xử lý, không phải số connection

Trong AMQP 0-9-1, một **connection TCP** có thể chứa nhiều channels; nhiều consumer subscriptions thường sử dụng channels riêng. Spring AMQP listener container quản lý consumers/channels thay cho ứng dụng. Thêm concurrency tạo thêm đường xử lý, nhưng **không đòi một TCP connection mới cho mỗi consumer**.

Phân biệt:

| Khái niệm | Ví dụ | Ghi chú |
|---|---|---|
| Pods/instances | 4 replicas của `order-consumer` | Nhân cùng cấu hình listener |
| Listeners | Một `@RabbitListener` cho một hoặc nhiều queues | Có thể có nhiều listeners trong một JVM |
| Consumer concurrency | 5 consumers trên mỗi pod | Tổng có thể 20 consumers cho listener |
| Channels | Thường ít nhất một channel cho mỗi active consumer | Dùng resources Erlang/Java |
| Processing threads | Tùy SMLC/DMLC và executor | Không luôn bằng queue count hay channel count |
| Prefetch | 20 per consumer | Tổng in-flight lý thuyết có thể đạt 400 |
| DB connections | Pool tổng cộng 40 connections | Nếu 20 consumers cùng ghi DB, cần tính pool và transaction time |

### Giới hạn cơ bản theo CPU-bound và I/O-bound

Với handler chủ yếu tính toán CPU (JSON transformation rất nặng, mã hóa, rule engine), tăng consumer từ 4 lên 32 trên pod có **4 CPU cores** có thể không cải thiện throughput mà tăng context switches/GC. Khi phần lớn thời gian handler chờ I/O (DB/API), có thể tăng concurrency cao hơn core count **nếu** downstream pool/quota và memory còn headroom.

Một công thức heuristic thường gặp:

\[
C_\text{threads} \approx N_\text{cores}
\left(1+\frac{W_\text{wait}}{W_\text{compute}}\right)
\]

Đây **không phải mục tiêu cứng** để cấu hình Spring listener. Nó chỉ định hướng khi workloads có đo được thời gian chờ/CPU. Các giới hạn thực tế — database pool, API rate limit, transaction contention, thread memory và consumer callback model — thường chặn trước mức công thức dự đoán.

### Ảnh hưởng downstream

Giả sử service có DB pool 20 connections và mỗi consumer giữ DB connection trong phần lớn thời gian xử lý. Nếu chạy 4 pods × 10 consumers, tức tối đa 40 consumers đồng thời tìm cách dùng DB pool, phần lớn có thể **đợi connection**, tăng p99 và Unacked. Nếu thêm 10 pods, tình trạng còn nặng hơn, thậm chí broker queue backlog có thể tăng vì retries.

Hãy đo:

- DB active/idle/pending connection, lock waits, query p95/p99.
- Số handler đang chạy đồng thời, thread states, JVM heap/GC.
- API rate limits/HTTP 429/503 và circuit breaker/retry.
- RabbitMQ Ready/Unacked, ACK rate, consumer capacity.
- Broker queue leader CPU, disk/IO và alarms.

**Tuning consumer phải tôn trọng capacity của downstream.** Backpressure, admission control và retry có delay thường tốt hơn một lượng consumer vô hạn.

## 10. Công thức sizing concurrency ban đầu

Nếu mỗi consumer thực sự xử lý tuần tự một handler và **service time trung bình** là \(S\) giây/message, thông lượng xử lý lý tưởng mỗi consumer là xấp xỉ \(1/S\) message/s. Để đạt throughput mục tiêu \(\lambda_\text{target}\):

\[
C_\text{ideal} = \lceil \lambda_\text{target} \times S \rceil
\]

Ví dụ target 500 messages/s, handler trung bình 40 ms:

\[
C_\text{ideal} = \lceil 500 \times 0{,}04 \rceil=20
\]

Con số 20 chỉ là **mức sàn lý tưởng theo trung bình**, chưa tính biến thiên p95/p99, network, ACK, GC, retries, batching và downstream pool contention. Có thể thử 20, 24, 32 consumers **nếu** DB/API đủ năng lực; nếu không, cần tối ưu handler hoặc tăng downstream capacity trước.

### Vì sao không lấy p99 để nhân thẳng?

Nhân \(\lambda_\text{target}\) với handler p99 có thể phóng đại concurrency rất lớn. Capacity sizing cần distribution thật và load testing: p99 chủ yếu phản ánh tail SLA, còn **throughput** phụ thuộc mix công việc, queueing và downstream saturation. Đo cả mean, p95, p99 và saturation, dùng mô phỏng/benchmark thay vì một công thức duy nhất.

### Số consumer toàn hệ thống

```text
Pod replicas          = 6
SMLC concurrentConsumers mỗi pod = 4
Active consumer count ≈ 6 × 4 = 24
Prefetch mỗi consumer = 30
Outstanding deliveries theoretical ≈ 24 × 30 = 720
```

Đây là tính cho **một listener/queue**. Nếu có hai `@RabbitListener` với concurrency tương tự hoặc DMLC theo nhiều queues, tổng consumer count **lớn hơn**. Đọc số consumers thực tế từ Management UI/Prometheus sau rollout, không chỉ đoán từ cấu hình.

## 11. Spring AMQP: SimpleMessageListenerContainer

Với **Spring Boot 3.5** (Spring AMQP 3.x), `SimpleMessageListenerContainer` (**SMLC**) có một worker thread cho mỗi consumer và sử dụng queue nội bộ để chuyển delivery từ RabbitMQ Client thread tới consumer thread. Nó hỗ trợ concurrency cố định hoặc phạm vi min/max có điều kiện scale.

Ví dụ baseline có kiểm soát:

```yaml
spring:
  application:
    name: order-consumer
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    dynamic: false
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
        batch-size: 1
        default-requeue-rejected: false
```

Ý nghĩa:

- `concurrency: 3` là số consumers **ban đầu/tối thiểu** của mỗi listener SMLC.
- `max-concurrency: 6` cho phép SMLC tăng số consumers dựa vào các trigger activity/idle khi tải đủ lâu, **không bảo đảm luôn chạy 6**.
- `prefetch: 20` giới hạn số unacked theo consumer.
- `batch-size: 1` tránh tương tác tự tăng prefetch do container gom ACK/batch.
- `acknowledge-mode: auto` trong Spring nghĩa là **framework gửi ACK sau handler thành công**, không phải RabbitMQ autoAck.
- `default-requeue-rejected: false` là lựa chọn minh họa để tránh requeue loop; cần **DLX hoặc error strategy** đã cấu hình để không mất message thất bại. Không copy vào production khi chưa thiết kế retry/DLQ.
- `dynamic: false` ngăn Boot auto-create AmqpAdmin mặc định; topology phải được provision trước, runtime service chỉ cần read queue.

Nếu muốn **thử fixed concurrency 6** để so sánh công bằng, đặt cả `concurrency: 6` và `max-concurrency: 6`, không dùng 3–6 rồi đo như thể chắc chắn có 6 consumers.

### Auto concurrency không phải autoscaling theo CPU

SMLC quyết định thêm/giảm consumers theo mức hoạt động và timeout của container, các properties `consecutiveActiveTrigger`, `consecutiveIdleTrigger`, `startConsumerMinInterval`, `stopConsumerMinInterval`. Nó không tự đọc Prometheus, DB pool và SLO. Dùng fixed concurrency để benchmark trước; chỉ bật auto scale khi đã biết trigger dynamics và đảm bảo không chạm downstream quota.

### @RabbitListener ghi đè concurrency

```java
@RabbitListener(
    id = "order-listener",
    queues = "orders.created.q",
    concurrency = "4-8")
public void onOrder(String payload) {
    process(payload);
}
```

Với SMLC, `"4-8"` đặt min/max cho listener này và **có thể ghi đè factory configuration**. Đừng chẩn đoán một pod có 8 consumers bằng cách chỉ mở `application.yml` rồi bỏ qua `@RabbitListener(concurrency=...)`.

## 12. Spring AMQP: DirectMessageListenerContainer

`DirectMessageListenerContainer` (**DMLC**) có callback listener chạy **trên thread RabbitMQ Java Client**, không qua queue chuyển giao nội bộ kiểu SMLC. Concurrency được điều chỉnh bằng **consumersPerQueue**, và với nhiều queues số consumer instances có thể là **số queues × consumersPerQueue**.

Ví dụ:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        consumers-per-queue: 2
        prefetch: 25
        default-requeue-rejected: false
```

Với listener DMLC subscribe bốn queue và `consumers-per-queue: 2`, có thể có **8 consumer subscriptions** cho listener đó. DMLC cần thread pool của Java Client/connection factory đủ lớn; nếu thiếu thread, tăng consumersPerQueue chưa chắc tăng actual parallel handler execution.

| Đặc điểm | SMLC | DMLC |
|---|---|---|
| Handler execution | Listener invoker threads, nhận từ internal queue | Trực tiếp trên Java Client dispatch thread |
| Tuning concurrency | `concurrency`, `max-concurrency` hoặc `@RabbitListener("m-n")` | `consumers-per-queue` hoặc integer trên `@RabbitListener` |
| Nhiều queues | Worker có thể tiêu thụ từ nhiều queue | Consumer subscriptions theo từng queue |
| Thread pool cần quan sát | SMLC taskExecutor + Java client dispatch | **Java Client dispatch executor** đặc biệt quan trọng |
| Scale up/down | SMLC có dynamic min/max logic | Điều chỉnh số consumers per queue |
| Khi benchmark | Cố định min=max rồi đổi từng biến | Ghi số queues × consumersPerQueue |

**Không so throughput SMLC concurrency=4 với DMLC consumersPerQueue=4 khi một listener nghe 10 queues rồi gọi là cùng “4 workers”**. Hai cấu hình có số subscriptions, threads, channels và fairness khác nhau.

## 13. Java Client: điều khiển prefetch và manual ACK đúng cách

Ví dụ đơn giản tạo consumer với prefetch 20 và ACK sau khi xử lý. Topology `orders.created.q` giả định đã có:

```java
package example.rabbitcapacity;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.concurrent.atomic.LongAdder;

public final class ManualAckConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "localhost"));
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/");
        factory.setAutomaticRecoveryEnabled(true);

        Connection conn = factory.newConnection("capacity-consumer");
        Channel channel = conn.createChannel();
        channel.basicQos(20);
        LongAdder processed = new LongAdder();

        channel.basicConsume("orders.created.q", false,
            (consumerTag, delivery) -> {
                try {
                    // TODO: thay bằng logic idempotent + DB commit.
                    processBusinessEvent(delivery.getBody());
                    channel.basicAck(
                            delivery.getEnvelope().getDeliveryTag(), false);
                    processed.increment();
                } catch (Exception failure) {
                    // Demo: từ chối không requeue; topology phải có
                    // DLX/DLQ nếu muốn giữ lại message để điều tra.
                    channel.basicNack(
                            delivery.getEnvelope().getDeliveryTag(),
                            false, false);
                }
            },
            consumerTag -> System.out.println(
                    "Consumer cancelled: " + consumerTag));
        System.out.println("Consumer ready. Stop process gracefully.");
        // Ví dụ listener sống theo vòng đời process;
        // production cần shutdown hooks và lifecycle management.
    }

    private static void processBusinessEvent(byte[] body) {
        // No-op lab handler. Không log raw payload có PII.
    }
}
```

**Giới hạn:** Đây là mã minh họa lifecycle; khi ứng dụng thoát phải quản lý đóng channel/connection sạch, và không dùng `System.exit` để cắt giữa ACK/DB commit. ACK/NACK phải dùng **delivery tag trên chính channel nhận message**. Đối với callback chạy song song, phải xử lý concurrency/thread-safety của channel; không tự multi-thread ACK `multiple=true` nếu các worker hoàn thành không theo thứ tự.

### Không đổi manual ACK lấy throughput “ảo”

AMQP `autoAck=true` có thể tạo delivery throughput cao nhưng message được coi đã xử lý ngay khi giao; khi app crash trước xử lý, dữ liệu có thể mất. So sánh benchmark phải giữ **ack semantics như production**, nếu không mọi số throughput đều sai phạm vi đảm bảo dữ liệu.

## 14. Thử tăng concurrency bằng đường cong throughput

Một ma trận giả định (cùng workload 2 KiB, persistent messages, manual ACK, quorum queue, 3 node cluster, prefetch cố định 50):

| Consumers C | ACK/s quan sát | Handler p95 | Unacked trung bình | DB pool | Nhận xét |
|---:|---:|---:|---:|---:|---|
| 2 | 150 | 20 ms | 20 | 5% | Thiếu consumers |
| 4 | 290 | 25 ms | 35 | 12% | Gần scale tuyến tính |
| 8 | 535 | 30 ms | 70 | 25% | Còn tốt |
| 16 | 780 | 55 ms | 150 | 52% | Bắt đầu diminishing returns |
| 32 | 805 | 190 ms | 410 | 95% | DB bottleneck, tail xấu |
| 64 | 770 | 650 ms | 970 | 100% | Over-concurrency |

**Bảng là số liệu dựng để học cách phân tích**, không phải kết quả benchmark RabbitMQ. Điểm tốt có thể là **C=8 hoặc C=16** tùy SLO throughput/latency và headroom. C=32 có throughput cao hơn C=16 rất ít nhưng DB saturation/p95 tăng mạnh; C=64 vừa chậm hơn vừa tốn hơn.

### Quy trình dừng tăng C

1. Giữ nguyên payload, prefetch, số queue, durability, producer pattern và số app pods.
2. Tăng C theo từng bậc (1, 2, 4, 8, 16, ...) trong giới hạn an toàn.
3. Mỗi bậc chạy warm-up, steady-state và recovery; ghi ACK/s, business errors, p95/p99, queue Ready/Unacked, consumer capacity.
4. Kiểm tra **điểm gối**: throughput tăng chậm lại nhưng p99/memory/DB pressure tăng nhanh.
5. Chọn cấu hình có **headroom** thay vì absolute peak số message/s.
6. Rollback nếu retry/DLQ, latency SLO hoặc downstream quota không đạt, dù ACK/s tăng.

**Tăng concurrency trước prefetch có thể là sai thứ tự** khi consumer chỉ chờ delivery với Unacked thấp. Ngược lại, nếu Unacked đang đầy và handler CPU 100%, tăng prefetch trước cũng sai.

## 15. Vì sao nhiều consumers không biến một queue thành nhiều queue?

Một RabbitMQ queue là một tài nguyên có trạng thái; với quorum queue, **leader replica** điều phối các thay đổi và sao chép qua Raft tới followers. Tài liệu RabbitMQ nêu rằng **đường xử lý nóng của một queue replica bị giới hạn bởi một CPU core**. Điều này không có nghĩa queue không thể dùng nhiều Erlang processes hoặc chạy trên máy nhiều cores, mà nghĩa là khi hot path của **một queue** trở thành bottleneck, thêm 100 consumers không làm phần việc ấy chia đều lên 100 cores.

```mermaid
flowchart TB
    X["Publisher 100k events/s"] --> E["Exchange orders.events"]
    E --> Q["Một queue orders.created.q\nleader hot path"]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    Q --> C4["Consumer ... 100"]
    Q -.->|"Giới hạn throughput tại queue"| BOT["Thêm consumers có thể không giúp"]
```

Để phân biệt bottleneck:

| Dấu hiệu | Ý nghĩa có thể | Xác minh |
|---|---|---|
| ACK/s không tăng khi C tăng 8→16→32 | Một bước pipeline đã bão hòa | Handler/DB/queue leader p95/CPU |
| Node tổng CPU 25% trên máy 8 cores, một queue hoạt động rất cao | Một queue hot path có thể đã dùng hết một core | Erlang scheduler/process/queue metrics, perf test |
| Consumer handler nhàn, capacity cao hoặc không có message | Không phải thiếu consumers | Queue ingress/leader/transport |
| Quorum disk I/O, confirm p99 cao | Disk/replication có thể giới hạn | Per-node disk latency, quorum members |
| Queue Ready tăng, consumer Unacked thấp dù có nhiều consumers | Queue dispatch/leader/network có thể nghẽn | Consumer capacity, queue process/load |
| Queue Ready tăng, Unacked đầy và DB pool 100% | Downstream bottleneck | DB/query spans, không cần chia queues ngay |

**Thêm queue không phải phương án mặc định cho mọi backlog.** Nếu phần nghẽn là database, bốn queues có thể chỉ giúp bốn luồng cùng dồn tải xuống một DB đã bão hòa.

## 16. Tăng số queue để tạo thêm parallelism

Thay một queue nóng bằng \(Q\) queues độc lập, ví dụ `orders.created.q.0` tới `orders.created.q.3`. Mỗi queue có processing path/leader và consumer group riêng, có thể được phân tán trên các node/CPU. Đây là **sharding/partitioning** workload, không phải fanout bản sao một event tới tất cả queues.

```mermaid
flowchart LR
    P["Producer với orderId"] --> ROUTER["Stable partition\nhash(orderId) % 4"]
    ROUTER -->|"shard.0"| Q0["orders.q.0\nleader mq-a"]
    ROUTER -->|"shard.1"| Q1["orders.q.1\nleader mq-b"]
    ROUTER -->|"shard.2"| Q2["orders.q.2\nleader mq-c"]
    ROUTER -->|"shard.3"| Q3["orders.q.3\nleader mq-a"]
    Q0 --> C0["Worker group 0"]
    Q1 --> C1["Worker group 1"]
    Q2 --> C2["Worker group 2"]
    Q3 --> C3["Worker group 3"]
```

**Mỗi event phải được route tới đúng một shard** nếu bài toán là **work distribution**. Nếu dùng fanout exchange gửi một message tới **cả bốn queues**, tổng công việc bị nhân lên 4 lần, không phải cân tải.

| Thay đổi | Tác dụng tốt | Đánh đổi |
|---|---|---|
| 1 → 4 queues | Nhiều queue hot paths/leader processes | Thêm queue processes/metadata và routing |
| 4 → 16 queues | Có thể cân tải nhiều cores/nodes hơn | Nhiều consumers/channels/monitoring series |
| 16 → 1.000 queues | Có thể cô lập workload đặc thù | Overhead metadata/quorum replicas/management lớn |
| 1.000 → 100.000 queues | Không phải "miễn phí" | Scheduler processes, memory, Raft/disk, startup/recovery, cardinality |

**Không chọn Q chỉ bằng số CPU cores.** Với quorum queues, mỗi shard có **nhiều replicas**: Q=64 và 3 members/queue có thể tạo 192 queue replica members, cộng metadata/CPU/disk/IO. Queue count tăng throughput trong một phạm vi, sau đó giảm do overhead.

### Leader placement và locality

Tạo 16 queues nhưng mọi queue leader nằm trên **một node** có thể không tận dụng cả cluster. Với quorum queue, kiểm tra leader/members trên các nodes bằng `rabbitmq-queues quorum_status` và các số liệu leader distribution; dùng policy `queue-leader-locator` hoặc rebalance theo tài liệu phiên bản đang chạy khi phù hợp.

Đừng tự kết luận **mỗi node của cluster có tất cả bản message của mọi queue**: replication phụ thuộc loại queue và member placement. Với classic queue, data locality khác quorum; với RabbitMQ Streams/Super Streams, cách partition/offets/consumer groups khác AMQP work queues.

## 17. Ba cách phân chia messages

### Cách A: app tự chọn shard theo stable business key

Producer giữ `orderId`, tính `shard = hash(orderId) mod Q`, publish tới một **direct exchange** với routing key `shard.0` .. `shard.Q-1`. Ưu điểm: dễ thấy logic sharding, kiểm soát partition key. Nhược điểm: **thay Q sẽ đổi mapping nhiều keys**, cần migration/cutover.

```java
// Ví dụ đơn giản cho Java-only lab; cùng rule cho mọi publishers.
static int shardOf(String orderId, int queueCount) {
    return Math.floorMod(orderId.hashCode(), queueCount);
}

// Không dùng timestamp/random làm partition key nếu muốn
// events của cùng order đi cùng queue.
String key = "shard." + shardOf(orderId, 4);
rabbitTemplate.convertAndSend("orders.sharded", key, payload);
```

`String.hashCode()` ổn định cho cùng chuỗi trong Java nhưng **không phải contract hash đa ngôn ngữ/đa hệ thống**. Với producer Java/Go/Node hoặc cần đổi Q, chuẩn hóa algorithm (Murmur3/xxHash v.v.), encoding, signedness, seed, version và ownership; cân nhắc **rendezvous hashing/consistent hashing** để giảm số keys bị chuyển khi thêm shard.

### Cách B: consistent-hash exchange plugin

RabbitMQ có plugin `rabbitmq_consistent_hash_exchange` hỗ trợ exchange type `x-consistent-hash`, dùng routing key/headers để hash rồi phân phối tới queues theo bindings/weights. Có thể giảm logic hash trong app, nhưng:

- Plugin phải được bật và vận hành trên các node phù hợp.
- Binding weights, thay đổi queue membership và hashing algorithm có thể ảnh hưởng mapping.
- Phải thử nghiệm ordering, retry/replay, failover và version compatibility.
- **Không đảm bảo mọi shard đều nhận tải bằng nhau** nếu một customer/order hot key chiếm 80% traffic.

Chọn cách này khi workload và cluster hỗ trợ; không gọi plugin là bắt buộc.

### Cách C: nhiều topic routing keys đã có sẵn

Nếu nghiệp vụ có ranh giới độc lập như `payments.eu`, `payments.us`, `billing.batch`, có thể dùng những queue riêng, bind đúng routing keys. Đây là partition **theo domain/region/priority**, không nhất thiết cần hash. Tránh dùng topic bindings chồng lấn khiến một event đi vào nhiều queue nếu mục tiêu là shared work distribution.

## 18. Ordering, fairness và idempotency khi shard

Một queue đảm bảo các semantics về **thứ tự enqueue/deliver** theo điều kiện; **không đồng nghĩa thứ tự business side effects** nếu có nhiều consumers, retries hoặc redelivery. Khi shard, các keys nằm khác queue có thể xử lý **song song và hoàn thành đảo thứ tự**.

| Yêu cầu | Thiết kế gợi ý | Đánh đổi |
|---|---|---|
| Orders độc lập, cần scale cao | Hash theo `orderId` | Các orders khác nhau có thể chạy song song |
| Events trong **cùng một order** phải xử lý theo thứ tự | Route cùng shard, thiết kế **một active consumer per shard** hoặc sequence guard | Per-shard throughput có thể bị giới hạn |
| At-least-once delivery và side effect | Idempotent inbox theo `eventId` | DB transaction/cost |
| Có một tenant cực lớn | Dedicated shard/queue cho tenant hot | Chênh lệch quy mô các queues |
| Workload công bằng giữa tenants | Fair scheduling/app queues, quota/admission control | Vận hành phức tạp |
| Cần một consumer hoạt động tại mỗi thời điểm | Single Active Consumer (**SAC**) trên queue | Tăng consumers dự phòng **không tăng parallel execution trong queue SAC** |

**Một lưu ý lớn:** Với Single Active Consumer, chỉ một consumer hoạt động cho một queue tại một thời điểm; các consumers còn lại là dự phòng. Nếu mục tiêu là tăng throughput của một SAC queue, tăng `consumers-per-queue` không có tác dụng tương ứng — phải cân nhắc **nhiều shard mỗi shard có SAC**, miễn bảo vệ business ordering và khả năng chuyển trạng thái.

### Khi số shards thay đổi

Với công thức `hash(key) mod Q`, đổi từ Q=4 sang Q=8 có thể đưa **cùng orderId** tới shard khác. Nếu event cũ vẫn nằm ở queue cũ trong khi event mới vào queue mới, **ordering theo order** bị phá.

Các phương án an toàn hơn:

1. **Versioned routing topology:** `orders.v1.q.0..3` và `orders.v2.q.0..7`.
2. **Drain rồi cutover:** ngừng phát cũ, chờ inbox/outbox/ACK hoàn tất, bắt đầu mapping mới theo điều phối.
3. **Fencing/sequence numbers:** consumer từ chối áp event cũ đè state mới.
4. **Consistent hashing với kế hoạch di chuyển keys:** giảm lượng remap nhưng vẫn phải điều phối in-flight messages.
5. **Số shards cố định lớn vừa đủ** với leader balancing, mở rộng consumers trước khi tăng số shards.

Không "thêm một queue" trực tiếp vào hash ring đang phục vụ payment traffic mà chưa kiểm thử old/new in-flight sequencing.

## 19. Mối quan hệ Q × C × P: tưởng nhỏ nhưng tích lũy lớn

Giả sử:

```text
Q = 12 shards (12 queues)
C = 3 consumers/queue
P = 40 prefetch/consumer
R = 3 quorum members/queue

Consumer subscriptions ≈ 12 × 3 = 36
Max outstanding deliveries (ước lượng) ≈ 36 × 40 = 1.440
Quorum queue replica members ≈ 12 × 3 = 36
```

Nếu scale application từ 1 pod lên **5 pods**, mỗi pod subscribe cả 12 queues với C=3/queue:

```text
Total consumers ≈ 5 × 12 × 3 = 180
Total in-flight ceiling ≈ 180 × 40 = 7.200 deliveries
```

**Nguy cơ:** Con số per-pod YAML trông thấp nhưng toàn cluster có hàng nghìn deliveries Unacked và hàng trăm channels. Nếu body p95 64 KiB, 7.200 × 64 KiB đã tương đương khoảng **450 MiB chỉ riêng raw body** ở cấp in-flight, chưa tính bản sao, deserialisation, heap, prefetch queues và broker memory. Trong thực tế có thể có phần buffer/byte representation khác; phải đo.

### Chọn số queue theo benchmark

| Queue shards Q | ACK/s minh họa | Broker p95 enqueue latency | Queue leaders trên 3 nodes | Diễn giải |
|---:|---:|---:|---|---|
| 1 | 2.000 | 14 ms | 1 leader | Single queue nóng |
| 2 | 3.400 | 16 ms | 2 leaders | Thêm parallelism |
| 4 | 5.200 | 18 ms | 4 leaders | Có lợi rõ |
| 8 | 6.100 | 25 ms | 8 leaders | Bắt đầu diminishing returns |
| 16 | 6.150 | 40 ms | 16 leaders | Gần trần downstream |
| 32 | 5.900 | 75 ms | 32 leaders | Overhead hơn lợi ích |

**Đây là số liệu giả để dạy cách đánh giá**, không phải benchmark RabbitMQ. Nếu downstream DB chỉ xử lý 6.000 writes/s, thêm 32 shards không biến DB thành 10.000 writes/s. Phải đối chiếu CPU per queue leader, node load, disks, handler, ACK rate và SLO.

## 20. Quorum queue, classic queue và streams có mục tiêu khác

| Loại | Điểm mạnh/giới hạn liên quan tuning | Nên đo |
|---|---|---|
| **Classic queue** | Không phải replicated quorum data; có thể phù hợp một số workload nhưng mất node lưu data có rủi ro | Node locality, disk IO, Ready/Unacked, durability |
| **Quorum queue** | Raft leader+followers, durable replicated queue; write/ACK có chi phí disk/replication | Leader placement, quorum status, disk IO, confirm latency, members count |
| **Stream** | Append-only log với retention/replay và consumer offsets; phù hợp event streams high-throughput | Offset lag, segments/retention, stream replicas/clients |
| **Super Stream** | Partitioned stream logic để song song hơn, dựa trên stream partitions | Partition skew, per-partition lag, stream consumer load balancing |

**Không so classic non-persistent auto-ack queue với quorum durable + publisher confirms rồi kết luận quorum "quá chậm".** Đó là so hai bảo đảm dữ liệu khác nhau. Với quorum queue, nhiều replicas tăng tính sẵn sàng nhưng thường làm tăng công việc consensus/disk/network; giữ replica count theo availability requirement, **không giảm replication tùy tiện để tăng số messages/s**.

RabbitMQ 4.1+ có các tối ưu thêm cho quorum queues; con số performance của RabbitMQ 3.x hoặc mirrored classic queues cũ không còn là baseline tương đương cho 4.x. Classic queue mirroring đã bị loại ở RabbitMQ 4.0.

### Tác động của single queue hot path

Tài liệu RabbitMQ nhấn mạnh khi queue throughput cực cao, có thể cân nhắc **streams hoặc partitioned streams** (RabbitMQ Stream Protocol) thay vì ép một work queue AMQP thành một event log vô hạn. Việc chọn loại dữ liệu phải theo **semantics cần có**: retry/work queue và consumer ACK của AMQP khác retention/offset/replay của streams.

## 21. Queue count cũng có chi phí vận hành

Tăng Q có thể kéo theo:

- Thêm exchange bindings, queue metadata, Erlang processes, file descriptors và metrics time series.
- Với quorum queues: thêm group/replica log, disk writes, leader elections, membership monitoring và recovery.
- Tăng effort cho provisioning IaC, permission regex, DLX/retry queues, TTL/policies, backup/cutover.
- Consumer subscriptions nhân theo **queues × consumers-per-queue × app replicas**.
- Management UI/HTTP API/Prometheus per-object scrape nặng hơn, đặc biệt khi queue count cao.
- Một số shard nóng vẫn nghẽn nếu partition keys lệch; số queues tăng không bảo đảm load cân.
- Phức tạp khi mở rộng shard map trong lúc còn messages in-flight.

**Giải pháp:** Đặt **budget cho số shards**, số replica members, channels, consumers, metric series và peak memory; xem đó là các resource có giới hạn, giống database connections.

### Không dùng “mỗi user một queue” làm tuning mặc định

Tạo một queue cho mỗi customer hoặc mỗi order khi có hàng trăm nghìn entities có thể làm management/metadata/consumer orchestration quá tải. Chỉ dùng queue-per-tenant nếu cần isolation rõ và số tenant nằm trong ngân sách đã benchmark. Phần lớn workload hiệu năng cao phù hợp **một số lượng shards cố định**, định tuyến qua key, có consumer groups chia sẻ work.

## 22. Phương pháp benchmark: một biến tại một thời điểm

Thứ tự thử khuyến nghị:

1. **Định nghĩa mục tiêu**: sustained business throughput, p95/p99, maximum time-to-drain backlog, allowed error/retry rates, memory/disk/CPU budget.
2. **Chọn workload đại diện**: phân phối message sizes, routing keys, hot-key skew, CPU vs I/O mix, downstream pool, durability, ACK semantics.
3. **Đo baseline** với queue count cố định, concurrency cố định, prefetch cố định, cùng cluster/node type.
4. **Quét prefetch** trong lúc giữ concurrency/queue count và tải ổn định.
5. Khóa prefetch hợp lý rồi **quét concurrency**; kiểm tra DB/API saturation và tail latency.
6. Nếu vẫn bão hòa tại queue hot path chứ không phải downstream, **quét Q** với chính sách routing/shard key đã được thiết kế.
7. **Chạy lại phép đo phối hợp** gần điểm tốt nhất; các biến có tương tác, nên kết quả “tốt nhất riêng lẻ” chưa chắc tốt khi kết hợp.
8. Thêm **peak-burst**, failover, consumer crash/redelivery, retry, DLQ và backlog drain tests.
9. Kiểm tra topology/ACL/TLS/thông lượng ở đúng RabbitMQ version/queue type của production.
10. Canary rollout, so metrics với control group và rollback nếu vượt SLO.

### Những yếu tố phải giữ nguyên giữa các lần đo

| Yếu tố | Vì sao phải giữ |
|---|---|
| RabbitMQ version, Erlang/OTP, hardware/container quotas | Các bản nâng cấp và limits thay đổi throughput |
| Queue type, durable/persistent, quorum members, policy | Khác reliability sẽ cho tốc độ khác |
| Publisher confirms/mandatory returns | Không bỏ xác nhận để có số đẹp |
| Consumer ack mode, retry, idempotency | Không biến xử lý an toàn thành at-most-once |
| Payload p50/p95/p99, fanout và routing | Độ lớn dữ liệu là yếu tố hiệu năng lớn |
| Producer rate, message burst distribution | Không so 100 msg/s với 10.000 msg/s |
| Downstream DB schema/pool, API quotas | Dễ đo nhầm broker với DB bottleneck |
| Connection count, channels, client version | Thay đổi resource usage và recovery |
| Warm-up, test duration, scrape interval | Tránh đo cold start hoặc sampling ngắn |
| Data set / queue backlog trước run | Không đo lẫn messages tồn từ run trước |

### Vì sao “messages/s” không đủ?

Một cấu hình có thể đạt **5.000 deliveries/s** nhưng có **4.000 redeliveries/s** và chỉ **1.000 successful business commits/s**. Nếu báo cáo “throughput=5.000” dựa trên deliveries, bạn đã hiểu sai thành công. Cần ghi riêng:

```text
Publisher attempted/s
Publisher confirmed/s
Publisher returned/unroutable/s
Queue enqueued/s
Consumer delivered/s
Consumer ACKed/s
Consumer redelivered/s
Business processed-success/s
Business duplicate-suppressed/s
Business error/retry/DLQ/s
```

**Một business event có thể tạo nhiều deliveries** vì fanout hoặc retry. Chuẩn hóa cùng eventId và tính số unique successful events khi so hiệu năng nghiệp vụ.

## 23. Lab kiểm chứng bằng Docker và Spring Boot

**Phạm vi lab:** một RabbitMQ **node đơn** với **classic durable queues** để minh họa prefetch/concurrency/queue sharding trong điều kiện đơn giản, **không đại diện cho HA**. Để chọn production quorum queue, lặp lại toàn bộ benchmark trên **cluster ít nhất ba node** với quorum queues và disks/network/replicas đúng yêu cầu.

### 23.1. Bật broker local và Prometheus exporter

```bash
docker run --rm -d \
  --name rabbitmq-capacity-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=bench_user \
  -e RABBITMQ_DEFAULT_PASS=bench_local_only \
  rabbitmq:4-management

docker exec rabbitmq-capacity-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-capacity-lab rabbitmq-diagnostics status
docker exec rabbitmq-capacity-lab rabbitmq-diagnostics alarms
```

- AMQP endpoint: `127.0.0.1:5673`.
- Management UI: `http://127.0.0.1:15673`.
- Prometheus exporter: `http://127.0.0.1:15693/metrics`.
- Cổng đều bind **loopback**; password demo chỉ dành cho **container local disposable**. Không copy vào shared/prod.
- `--rm` không gắn named volume: khi dừng container, dữ liệu lab mất. **Không dùng với môi trường cần lưu dữ liệu**.

### 23.2. Topology: một direct exchange, N queues cho N shards

Tạo Java class `BenchTopology.java` trong project phụ trợ có dependency `com.rabbitmq:amqp-client` (version dùng BOM):

```java
package example.rabbitcapacity;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class BenchTopology {
    public static final String EXCHANGE = "lab.orders.sharded";

    public static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        f.setVirtualHost("/");
        return f;
    }

    public static void main(String[] args) throws Exception {
        int q = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_QUEUE_COUNT", "1"));
        if (q < 1 || q > 32) {
            throw new IllegalArgumentException("Lab Q must be 1..32");
        }
        try (Connection connection = factory().newConnection();
             Channel ch = connection.createChannel()) {
            ch.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            for (int i = 0; i < q; i++) {
                String queue = "lab.orders.q." + i;
                ch.queueDeclare(
                        queue, true, false, false,
                        Map.of("x-queue-type", "classic"));
                ch.queueBind(queue, EXCHANGE, "shard." + i);
                System.out.println("Provisioned: " + queue);
            }
        }
    }
}
```

**Chạy provisioning trước producer/consumer**, với `BENCH_QUEUE_COUNT` bằng Q của lần đo. Tạo tối đa 32 queues cho lab này. Trong production, nên tách provisioning credentials với runtime read/write, dùng quorum queue khi HA/durability yêu cầu và tránh active redeclare xung đột queue type/x-args.

Nếu đổi từ Q=1 sang Q=4, các queue Q=1 trước đó vẫn còn nếu broker chưa reset; để so công bằng, dùng **một broker lab mới hoặc dọn đúng queue demo đã có chủ đích**, không tính lẫn backlog từ thí nghiệm trước.

### 23.3. Producer Java gửi có batched publisher confirms

Tạo `BenchPublisher.java`, nhập `BENCH_MESSAGES` và `BENCH_QUEUE_COUNT` qua environment. Producer hash theo một nhóm order IDs để mô phỏng key distribution; giữ seed/number of distinct keys cố định giữa các runs.

```java
package example.rabbitcapacity;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class BenchPublisher {
    public static void main(String[] args) throws Exception {
        int q = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_QUEUE_COUNT", "1"));
        int n = Integer.parseInt(
                System.getenv().getOrDefault("BENCH_MESSAGES", "10000"));
        if (q < 1 || q > 32 || n < 1 || n > 1_000_000) {
            throw new IllegalArgumentException("Use lab limits");
        }
        AtomicInteger returns = new AtomicInteger();

        try (Connection c = BenchTopology.factory().newConnection();
             Channel ch = c.createChannel()) {
            ch.confirmSelect();
            ch.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Không dump body hoặc credentials vào log.
            });
            long started = System.nanoTime();
            for (int i = 0; i < n; i++) {
                String orderId = "ORDER-" + (i % 10_000);
                int shard = Math.floorMod(orderId.hashCode(), q);
                String eventId = "BENCH-" + i;
                byte[] body = (
                        eventId + "," + orderId + ",synthetic-payload")
                        .getBytes(StandardCharsets.UTF_8);
                ch.basicPublish(
                        BenchTopology.EXCHANGE,
                        "shard." + shard,
                        true, // mandatory=true: detect unroutable.
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        body);
                if ((i + 1) % 500 == 0) {
                    ch.waitForConfirmsOrDie(30_000);
                }
            }
            ch.waitForConfirmsOrDie(30_000);
            double seconds = (System.nanoTime() - started) / 1e9;
            System.out.printf(
                    "attempted=%d, confirm_waits_completed=true, returned=%d,"
                  + " elapsed=%.3fs, publishRate=%.1f/s%n",
                    n, returns.get(), seconds, n / seconds);
            if (returns.get() > 0) {
                throw new IllegalStateException(
                        "Messages returned as unroutable");
            }
        }
    }
}
```

**Quan trọng về phép đo:** `publishRate` ở đây là **producer-side rate khi gửi N messages và chờ confirms theo lô 500**, không phải “consumer business throughput”. Sự chênh lệch với ACK/DB commit phải được báo riêng. `mandatory=true` kèm ReturnCallback phát hiện no-route. Nếu kết nối mất trước confirm, outcome có thể **UNKNOWN**; ví dụ lab không có transactional outbox để reconcile, nên **không dùng chương trình này làm publisher dữ liệu thật**.

Với q=1, mọi message vào `lab.orders.q.0`. Với q=4, các order IDs được phân theo 4 queues nhưng **mỗi event chỉ vào một queue**. Phân phối có thể không tuyệt đối đều do key set/hash; đo per-queue ingress/Ready để phát hiện skew.

### 23.4. Spring Boot consumer listener để đo C và P

Tạo Spring Boot 3.5 project (Java 17+) có dependencies `spring-boot-starter-amqp`, `spring-boot-starter-actuator` và `micrometer-registry-prometheus`. Trong một dự án dùng Spring Boot parent/BOM, các dependency có thể khai báo:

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

Ứng dụng phải được chạy với **một cấu hình cụ thể** cho mỗi benchmark run. Dùng **DMLC** để C được hiểu rõ là consumers-per-queue.

```yaml
spring:
  application:
    name: capacity-bench
  rabbitmq:
    host: 127.0.0.1
    port: 5673
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    dynamic: false
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: ${BENCH_PREFETCH:20}
        consumers-per-queue: ${BENCH_CONSUMERS_PER_QUEUE:1}
        default-requeue-rejected: false

benchmark:
  queue-count: ${BENCH_QUEUE_COUNT:1}
  handler-delay-ms: ${BENCH_HANDLER_DELAY_MS:25}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Không trộn** các biến `BENCH_PREFETCH`, `BENCH_CONSUMERS_PER_QUEUE`, `BENCH_QUEUE_COUNT` giữa các tiến trình trong một run; tất cả producers/consumers phải thống nhất Q, routing contract và broker.

Tạo danh sách queue động dựa trên Q:

```java
package example.rabbitcapacity;

import java.util.stream.IntStream;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class CapacityBenchApplication {
    public static void main(String[] args) {
        SpringApplication.run(CapacityBenchApplication.class, args);
    }

    @Bean("benchQueueNames")
    String[] benchQueueNames(
            @Value("${benchmark.queue-count:1}") int count) {
        if (count < 1 || count > 32) {
            throw new IllegalArgumentException("Lab Q must be 1..32");
        }
        return IntStream.range(0, count)
                .mapToObj(i -> "lab.orders.q." + i)
                .toArray(String[]::new);
    }
}
```

```java
package example.rabbitcapacity;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class BenchOrderListener {
    private final MeterRegistry registry;
    private final long delayMillis;

    public BenchOrderListener(
            MeterRegistry registry,
            @Value("${benchmark.handler-delay-ms:25}") long delayMillis) {
        this.registry = registry;
        this.delayMillis = delayMillis;
    }

    @RabbitListener(queues = "#{@benchQueueNames}")
    public void handle(String payload) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            // Chỉ mô phỏng I/O-bound handler trong lab.
            // Production: validate eventId, transaction + idempotency.
            Thread.sleep(delayMillis);
            registry.counter(
                    "lab.rabbitmq.business.processed",
                    "outcome", "success").increment();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            outcome = "failure";
            throw new IllegalStateException(
                    "Lab handler interrupted", interrupted);
        } finally {
            sample.stop(Timer.builder("lab.rabbitmq.handler.duration")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

**Không nhầm artificial `Thread.sleep(25)` với database benchmark.** Nó tạo chờ I/O giả và đo concurrency mechanics; để đánh giá production phải dùng workload/DB/API và data distributions đại diện. `default-requeue-rejected=false` trong lab có thể reject/drop một message thất bại nếu không có DLX, nên **chỉ dùng payload giả**. Production phải có retry/DLQ và bằng chứng business commit/ACK.

`@RabbitListener(queues = "#{@benchQueueNames}")` dùng SpEL lấy bean danh sách queues lúc container khởi tạo, tránh phải hard-code bốn queue names. Với DMLC Q=4 và `consumers-per-queue=2`, tổng số consumer subscriptions có thể là **8**. Cần đảm bảo **RabbitMQ Java Client dispatch executor** đủ threads; nếu cgroup giới hạn CPU/threads khiến callback thiếu worker, tăng C không phản ánh trên throughput.

### 23.5. Thu metrics của lab

```bash
# Node metrics aggregated:
curl --fail \
  'http://127.0.0.1:15693/metrics'

# Per-queue metrics, với family filter:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count'

# Delivery/ACK/redelivery per queue:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_delivery_metrics'

# RabbitMQ CLI snapshot:
docker exec rabbitmq-capacity-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Application metrics nếu Actuator expose trên localhost:8080:
curl --fail 'http://127.0.0.1:8080/actuator/prometheus'
```

**Lưu ý:** `/metrics` RabbitMQ mặc định aggregated theo node và **không phải per-queue**. Muốn biểu đồ theo queue phải scrape `/metrics/detailed` đúng family hoặc dùng Management HTTP API; đừng đọc một time series bị thiếu thành 0. Kiểm tra metric names thật trước khi viết PromQL, đặc biệt giữa các phiên bản RabbitMQ/Prometheus plugin.

### 23.6. Trình tự chạy có thể lặp lại

1. Khởi chạy broker local ở bước 23.1.
2. Thiết lập biến môi trường **theo từng terminal** (ví dụ trên Linux/macOS shell; PowerShell dùng `$env:...`):

   ```bash
   export RABBITMQ_USERNAME=bench_user
   export RABBITMQ_PASSWORD=bench_local_only
   export BENCH_QUEUE_COUNT=1
   export BENCH_MESSAGES=10000
   export BENCH_PREFETCH=20
   export BENCH_CONSUMERS_PER_QUEUE=1
   export BENCH_HANDLER_DELAY_MS=25
   ```

3. Chạy `BenchTopology.main()` để tạo exchange/queue/binding; có thể chạy qua IDE, hoặc Java command nếu project đã build đúng classpath (Spring Boot app và helper classes nằm cùng package).
4. Khởi chạy `CapacityBenchApplication`; kiểm tra logs không có `NOT_FOUND`, `ACCESS_REFUSED` hay channel errors.
5. Kiểm tra **actual** consumers ở Management UI và `list_queues` trước khi publish.
6. Chạy `BenchPublisher.main()`. Quan sát xác nhận batches, returned count, message count, ACK rate, Queue Ready/Unacked và application processed count.
7. Chờ queue **drain về 0** và xác minh tổng business successes/unique event IDs. Nếu có lỗi, ghi rõ rejected/dropped count; synthetic lab không có production DLQ.
8. Ghi kết quả và **reset broker disposable/queue lab theo quy trình** trước khi chạy cấu hình khác; đừng trộn hai runs với backlog cũ.
9. Thay **chỉ một biến**, lặp lại cùng lượng/burst/payload. Ghi machine CPU load để tránh benchmark trên laptop đang chịu nhiều workload không kiểm soát.

**Đây là ví dụ thao tác lab, chưa phải một bộ benchmark tự động**. Java publisher đẩy một burst và chờ confirms; để đo sustained throughput ở một arrival rate cố định, dùng công cụ tạo tải có rate control (ví dụ [RabbitMQ PerfTest](https://rabbitmq.github.io/rabbitmq-perf-test/stable/htmlsingle/)) hoặc harness tích hợp có pacing/thời gian test rõ. Không dùng tốc độ của một burst 10.000 message làm số chứng minh có thể chịu peak 24 giờ.

### 23.7. Ma trận thí nghiệm tối thiểu

Giữ nguyên test data, same RabbitMQ instance/version, ack mode và producer behavior. Các thử nghiệm sau chỉ là khởi điểm:

| Phase | Q | Consumers/queue trong **một pod** | Prefetch | Mục đích |
|---|---:|---:|---:|---|
| Baseline | 1 | 1 | 1 | Mức tối thiểu, an toàn RAM |
| Prefetch scan | 1 | 1 | 5, 20, 50, 100 | Tìm bậc giảm starvation |
| Concurrency scan | 1 | 1, 2, 4, 8 | Chốt 20 từ phase trên | Đo speedup và downstream pressure |
| Queue scan A | 1 | 8 | 20 | Tổng consumers ≈ 8 |
| Queue scan B | 2 | 4 | 20 | Tổng consumers ≈ 8 |
| Queue scan C | 4 | 2 | 20 | Tổng consumers ≈ 8 |
| Queue scan D | 8 | 1 | 20 | Tổng consumers ≈ 8 |
| Interaction | 4 | 2 | 10, 20, 50 | Kiểm tra P và Q có tương tác |
| Burst/failover | Chọn Q tốt nhất | Chọn C tốt nhất | Chọn P tốt nhất | Chứng minh độ tin cậy và recovery |

**Chỉ thay Q mà đồng thời nhân tổng consumers từ 8 lên 64** khiến bạn không biết throughput tăng do thêm queues hay thêm consumers. Ở queue scan, giữ **tổng consumers xấp xỉ cố định** để tách yếu tố. Khi chuyển sang 3-node quorum cluster, lại cần thử leader placement/replication, không coi kết quả lab một node là production SLO.

### 23.8. Bảng ghi kết quả mẫu

```text
Run ID           : capacity-lab-Q4-C2-P20
Timestamp UTC    : ...
RabbitMQ version : ...
Queue type       : classic (local lab only)
Message body     : synthetic ~40 B, persistent
Publishing mode  : mandatory + batched confirms
Q / C / P        : 4 / 2-per-queue / 20
Actual consumers : 8 (read from broker)
Published        : ...
Returns          : ...
Consumer ACKed   : ...
Business successes / unique events : ...
Redeliveries/DLQ : ...
Drain time       : ...
ACK rate p50/p95 : ...
Handler p95/p99  : ...
Node CPU / RSS   : ...
Ready max/Unacked max : ...
DB pool/API quota: not applicable in synthetic sleep lab
SLO pass? / Why? : ...
```

**Đừng lưu password/secret hoặc raw message bodies vào benchmark report**. Có thể ghi hash của test fixture/schema version và config commit để tái hiện an toàn.

### 23.9. Dọn lab

```bash
# Chỉ dừng container được tạo riêng cho bài học.
docker stop rabbitmq-capacity-lab
```

Container có `--rm` và không gắn volume persistent, nên dữ liệu demo được xóa cùng container. Với production, không chạy `purge`, `delete_queue`, `reset` hoặc dừng broker để “chuẩn bị benchmark”; cần broker test cách ly và quản trị theo thay đổi được phê duyệt.

## 24. Prometheus/Management API để đo đúng P, C và Q

RabbitMQ có sẵn metrics cấp node/connection/channel/queue. Khi đo tuning, tối thiểu xem:

| Metric | Nguồn | Khi nào có ích |
|---|---|---|
| `messages_ready` | Queue gauge | Producer nhanh hơn consumer hay queue leader lag |
| `messages_unacknowledged` | Queue/channel gauge | C × P có làm nhiều in-flight không |
| `consumers` | Queue gauge | Kiểm tra actual concurrency sau deploy |
| Consumer capacity | Queue UI/API | Queue có thể giao ngay cho consumer hay đang thiếu khả năng nhận |
| Delivered/ACK/redelivered counters | Queue detailed metrics | Distinguish useful throughput vs retries |
| Confirmed/unroutable returned | Exchange/app metrics | Publish thành công và routing đúng chưa |
| Resource alarms, memory/disk, FD/channels | Node/cluster metrics | Tuning có gây backpressure không |
| Queue leader status/quorum | CLI/Management | Một queue mất majority không thể được "tăng consumer" để phục hồi |
| Handler duration, DB/API timers | App Actuator/Micrometer | Downstream bottleneck thực tế |

**RabbitMQ Prometheus plugin** chạy mặc định trên cổng 15692 trong container. Endpoint `/metrics` thường trả aggregated node series; `/metrics/detailed` trả theo queue/family khi yêu cầu filter.

Ví dụ PromQL:

```promql
# Per-queue Ready (scrape /metrics/detailed?family=queue_coarse_metrics).
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}

# Per-queue Unacked; đối chiếu với C*P đang cấu hình.
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Actual consumer registrations.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}

# Per-queue ACK throughput trung bình 5 phút.
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

# Redelivery rate 5 phút, phát hiện retry/requeue storm.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)
```

Các tên metric theo tài liệu RabbitMQ Prometheus hiện hành; kiểm tra endpoint/version/labels thực tế. **Không lấy `rate()` của Ready/Unacked gauge để gọi đó là ACK/s**, và không cộng cluster-wide metric của ba nodes thành triple-count. Nếu một queue metric được xuất trên nhiều replicas/nodes, xác định quy tắc export/dedup trước khi `sum by (queue)`.

### Bảng điều tra khi “tuning không có tác dụng”

| Tín hiệu đo | Nghi ngờ | Chọn hành động |
|---|---|---|
| Ready > 0, Unacked ≈ 0, consumers online | Prefetch/consumer starvation, nhận message không đều | Xem capacity, callbacks/connection/network, thử P |
| Unacked ≈ consumers × prefetch | Full in-flight budget | Kiểm tra handler/DB p99 trước khi tăng P |
| Ready tăng, handler CPU 20%, queue leader hot | Single queue bottleneck | Test Q>1 với C total cố định |
| Ready tăng, DB 100% saturation | Downstream bottleneck | Tối ưu DB/admission control; không thêm Q/C |
| ACK/s tăng nhưng business success/s không | Retry/duplicate/ACK-before-commit | Sửa correctness/monitoring |
| P từ 100→500 nhưng throughput không đổi, Unacked tăng 5 lần | Diminishing returns | Giảm P, giữ cấu hình p99 tốt hơn |
| C từ 8→32 nhưng confirm p99 tăng | Broker/disk contention hoặc shared downstream | Xem queue leader/IO/DB, cân bằng tải |
| Q từ 4→16 nhưng tất cả leaders cùng node | Placement/locality không cân | Kiểm tra leader distribution/chính sách |

## 25. Backlog, arrival rate và thời gian drain

Nếu queue không dùng TTL/dead-letter, không có duplicate và đang ở trạng thái ổn định gần đúng:

\[
\Delta B/\Delta t \approx \lambda_\text{enqueue} - \mu_\text{remove}
\]

Trong đó \(B\) là queue backlog, \(\lambda_\text{enqueue}\) là queue enqueues/s và \(\mu_\text{remove}\) là tốc độ queue loại message khỏi backlog (ACK hoặc các paths khác như reject/purge/TTL — cần **phân biệt** khi làm bài toán business). Với một work queue bình thường chủ yếu xử lý thành công, có thể dùng **successful ACK/commit rate** làm approximation cho năng lực drain.

Ví dụ:

```text
Queue backlog đầu kỳ = 1.000.000 events
Producer vẫn enqueue 2.000 events/s
Consumer success/ACK rate = 2.500 events/s
Net drain ≈ 500 events/s
Time to drain ≈ 1.000.000 / 500 = 2.000s ≈ 33 phút 20 giây
```

Nếu SLO yêu cầu drain trong **30 phút**, tốc độ success cần xấp xỉ:

\[
\mu_\text{required} \gtrsim
2000 + \frac{1{,}000{,}000}{1800}
\approx 2556\ \text{events/s}
\]

Tăng prefetch có ích chỉ khi nó làm **useful throughput** đạt tới mức trên; nếu bottleneck là DB tối đa 2.500 writes/s, tuning RabbitMQ không thể đáp ứng mục tiêu 30 phút nếu không đổi downstream capacity/rate input.

### Cẩn thận với backlog snapshot

- `Ready` có thể giảm vì message **được deliver thành Unacked** chứ chưa xử lý.
- `messages=Ready+Unacked` có thể giảm vì TTL/overflow/purge/DLX, không phải success.
- Redelivery/cancel/reconnect có thể làm Ready tăng vọt dù không có message mới.
- Multiple queues cần cộng theo **đúng namespace/bindings**, tránh fanout double count.
- Backlog drain cần được kiểm bằng **unique successful event IDs**, không chỉ queue count.

### Little's Law khi backlog đã tăng vô hạn

Little’s Law áp dụng tốt nhất với steady state ổn định, lưu lượng qua hệ và phạm vi đo nhất quán. Khi \(\lambda_\text{in} > \mu_\text{out}\) kéo dài, backlog tăng và độ trễ queue không có steady state; **không dùng một số W cố định** để suy prefetch/concurrency lúc hệ thống đang tích lũy vô hạn. Trước tiên cần giảm arrival, tăng useful service capacity hoặc có plan xử lý backlog.

## 26. Autoscaling theo backlog: đặt guardrail trước

Một HPA/KEDA/custom autoscaler có thể tăng số consumer pods khi queue Ready hoặc lag tăng. Tuy nhiên cần hiểu:

```mermaid
flowchart TD
    B["Ready / oldest age tăng"] --> D{"Bottleneck ở đâu?"}
    D -->|"Consumers thiếu, DB/API còn headroom"| SCALE["Scale consumer pods/C có giới hạn"]
    D -->|"Queue leader hot path"| SHARD["Đánh giá Q và leader placement"]
    D -->|"DB/API đã nghẽn"| FIX["Fix downstream / giảm arrival / backpressure"]
    D -->|"Broker disk/memory alarm"| BROKER["Khôi phục broker resource"]
    SCALE --> VERIFY["Quan sát ACK/s, p99, DLQ, duplicate, cost"]
    SHARD --> VERIFY
    FIX --> VERIFY
    BROKER --> VERIFY
```

### Guardrails bắt buộc khi scale

1. **Max replicas/consumers:** không nhân vô hạn số subscriptions.
2. **Total in-flight budget:** \(Pods \times C \times P\) phải nằm trong giới hạn RAM/duplicate/DB.
3. **Downstream quota:** scale không vượt connection pool, API rate limit hoặc database writes/s.
4. **Cooldown/stabilization:** tránh scale lên/xuống mỗi 10 giây làm reconnect/churn.
5. **Oldest message age/SLO:** 10.000 messages nhỏ có thể không khẩn như 100 payments chờ 20 phút.
6. **Useful throughput:** scale chỉ được giữ nếu processed successes/s tăng và p95/p99 không xấu vượt SLO.
7. **Quorum availability:** scale consumer không giải quyết queue mất majority.
8. **SAC/ordering:** thêm pod dự phòng cho một SAC queue không tăng số active consumers trên queue đó.
9. **Safe shutdown:** drain/cancel consumer hợp lý; đóng channel làm Unacked redeliver, cần inbox/idempotency.
10. **Scale-down backlog:** không scale về 0 khi còn in-flight/critical consumer demand nếu ứng dụng yêu cầu online processing.

### Vì sao autoscaler không được tối ưu chỉ theo Ready?

Nếu prefetch rất cao, messages chuyển từ Ready sang Unacked **trước khi handler xử lý**. Autoscaler nhìn chỉ Ready có thể thấy 0 rồi scale down, dù hàng nghìn deliveries đang chờ trong các consumers. Kết hợp **Ready + Unacked + oldest age + ACK throughput + handler latency**, nhưng đừng cộng tất cả thành một số rồi gọi là business lag.

## 27. Ba case study và cách chọn tham số

### Case A — I/O-bound Email Service

**Quan sát:**

```text
Incoming: 800 messages/s
Consumer service time mean: 50 ms
8 consumers; prefetch=1
CPU < 30%; DB/API quota còn 60%
Ready tăng, Unacked thường ≤ 8
Consumer capacity thấp
```

**Lập luận:** Các consumers có thể bị ảnh hưởng bởi giao nhận/ACK/roundtrip, và mỗi handler chờ external API. Với \(\lambda S \approx 800 \times 0.05=40\) concurrent operations ở mức lý tưởng, 8 consumers tuần tự khó đạt target, kể cả prefetch cao. 

**Thử nghiệm:** tăng prefetch 1→10 trên cùng C=8 để đo starvation; sau đó tăng C=8→16→32→48 **nếu** API quota, CPU/heap và thread pool cho phép. Đo actual successful emails/s, p95 external HTTP, Unacked, returned/timeout/retry. Không chỉ tin consumer capacity.

**Quyết định:** nếu C=32 đạt 700 successes/s mà API 429 tăng, không tiếp tục C=64; tối ưu API rate limiting/backoff, dùng queue để hấp thụ burst và điều chỉnh incoming rate. Số queue không phải nút đầu tiên khi node leader chưa bão hòa.

### Case B — CPU-bound JSON Signature Validation

**Quan sát:** Pod 4 vCPU, mỗi handler tốn CPU 15 ms, C=32, prefetch=200, GC CPU cao, p99 tăng, Ready tăng nhưng broker queue leader bình thường.

**Lập luận:** CPU lý tưởng xử lý tối đa khoảng \(4 / 0.015 \approx 267\) messages/s trên pod nếu mọi thời gian là CPU handler và không có overhead. C=32 không tạo thêm 32 cores. Prefetch 200 tạo tối đa 6.400 in-flight deliveries nếu một listener với 32 consumers, làm tăng memory/GC.

**Thử nghiệm:** cố định Q=1, giảm P về 10–50, giảm C gần 4–8 và đo throughput/CPU/GC/p99. Nếu cần tổng throughput cao hơn, tăng **pods/CPU quota** hoặc tối ưu validation; chỉ shard queue khi chứng minh queue hot path nghẽn sau khi app CPU được giải phóng.

### Case C — Một queue leader đạt giới hạn

**Quan sát:** Cluster ba node, quorum queue ba members. Producer confirm latency p99 tăng khi input > 10.000/s, tăng C=8→64 không làm ACK rate tăng, handlers/DB còn headroom, một queue leader quá nóng, nodes còn CPU rảnh.

**Lập luận:** Single queue hot path giới hạn throughput; tăng consumers tạo nhiều channels nhưng không thêm leader hot paths. Thử Q=2/4/8, route theo stable `orderId`, phân bố leaders trên cluster, giữ tổng consumers và durability tương đương.

**Kết quả mong đợi:** throughput có thể tăng nếu queue leader là bottleneck thật, nhưng phải đo returned/unroutable, shard skew, p95 processing latency, quorum replication/disk IO và tính đúng của ordering. Nếu Q=8 làm DB bão hòa hoặc tăng end-to-end lag, phải dừng và tối ưu downstream.

### Case D — Poison message và retry loop

**Quan sát:** Delivery rate rất lớn, ACK/s thấp, redelivery/s gần delivery/s, DLQ tăng, Ready nhảy lên/xuống. 

**Kết luận:** Không phải thiếu prefetch hay queues. Consumer đang gặp lỗi lặp; tăng C có thể tạo thác retry làm hỏng DB/API.

**Hành động:** kiểm tra error class/exception, retry backoff, giới hạn attempts/delivery-limit, DLX binding và idempotency. Tách queue lỗi hoặc pause problematic consumer theo runbook; sau khi sửa mới benchmark hiệu năng.

## 28. Runbook thay đổi cấu hình production

### Bước 1 — Xác lập baseline

Ghi rõ RabbitMQ version/queue type/member count, app version, SLO, peak inputs, payload sizes, p50/p95/p99, queue Ready/Unacked, consumer capacity, confirmations, redeliveries, DB pool, broker node resources và routing topology.

### Bước 2 — Lập giả thuyết và điều kiện thành công

Ví dụ:

> “Nếu tăng prefetch từ 10 lên 40 trong khi C=8 và Q=4 giữ nguyên, ACK successes/s sẽ tăng ít nhất 15%, p99 không vượt 500 ms, Unacked không vượt 1.280, DLQ không tăng và node RSS còn trên 30% headroom.”

**Chỉ đổi một biến đầu tiên**, ghi rõ lý do, giá trị cũ/mới, phạm vi pods/queue/vhost và dự kiến thời gian đánh giá.

### Bước 3 — Chạy canary có giám sát

- Một nhóm pods nhỏ hoặc một tập shards đã định, không đổi toàn cluster ngay.
- Đảm bảo app có graceful shutdown, readiness/liveness đúng, consumer cancel/restart không tạo storm.
- Quan sát ít nhất qua warm-up và peak window tương đương.
- Ghi cả control group; không so trước/sau ở hai thời điểm traffic khác nhau rồi khẳng định do tuning.
- Không đổi đồng thời DB pool, broker version, message format hoặc quorum members nếu muốn cô lập biến.

### Bước 4 — Quy tắc rollback

Rollback nếu:

- P95/p99 latency hoặc age of oldest message vượt SLO.
- Publish confirms/returns báo lỗi hoặc business processing success giảm.
- Redelivery/DLQ tăng ngoài ngưỡng, có duplicate side effects.
- JVM heap/GC, DB pool/API quotas, broker memory/disk alarms xấu đi.
- Queue/shard mất consumer, thiếu quorum, ordering vi phạm.
- Tăng throughput không đủ bù CPU/memory/operational cost.

**Không rollback bằng cách `purge` queue.** Trở về cấu hình cũ, để consumers drain/recover, reconcile in-flight/outbox/inbox, và điều tra duplicated/redelivered events. Khi thay **số queue/shard**, rollback phải có **routing map/migration plan**, không chỉ đổi một biến YAML.

### Bước 5 — Kết luận có số liệu

```text
Change ID            : PERF-42
Before Q/C/P          : 4 / 2 per queue / 10
After Q/C/P           : 4 / 2 per queue / 40
Samples               : 3 runs / 20-min steady state each
Confirmed publish/s   : before ... ; after ...
Successful events/s   : before ... ; after ...
End-to-end p95/p99    : before ... ; after ...
Unacked max           : before ... ; after ...
Redeliver/DLQ         : before ... ; after ...
DB pool p95 / CPU/GC  : before ... ; after ...
Broker alarms         : none
Decision              : keep / rollback / next experiment
Owner and date        : ...
```

**Công việc tuning phải tạo kết quả có thể review**, không phải chỉ "hệ thống có vẻ nhanh hơn".

## 29. Những lỗi tuning thường gặp

| Anti-pattern | Vì sao sai | Cách tốt hơn |
|---|---|---|
| Mỗi khi Ready tăng thì đặt prefetch=1000 | Prefetch không tăng CPU/DB capacity, tăng Unacked/memory | Đọc Unacked/consumer capacity/handler first |
| Dùng prefetch=0 trên consumer manual ACK | Không có giới hạn in-flight | Đặt cap dựa RAM và retry blast radius |
| Nhầm prefetch=100 với 100 thread xử lý | Prefetch là delivery window, không phải concurrency | Đo active handlers/thread model |
| Đặt global `basicQos(n,true)` trên RabbitMQ 4.3+ | Deprecated/disabled mặc định | Dùng per-consumer prefetch |
| Tăng 100 Spring listeners khi DB pool có 10 | Downstream saturation, timeouts | Budget C theo DB/API quotas |
| Tăng C mà không kiểm tra actual consumer registrations | Config khác thực tế (override, thread pool, crashed consumers) | Management UI/metrics |
| Dùng DMLC `consumersPerQueue=10` trên 30 queues rồi gọi “10 consumers” | Có thể tạo 300 subscriptions/pod | Tính Q×C×Pods |
| Đổi Q, C, P đồng thời | Không xác định nguyên nhân | A/B từng biến rồi interaction test |
| Tăng queue Q bằng fanout | Nhân công việc và double side effects | Hash/directed routing tới một shard |
| Đổi `hash(key)%Q` mà không drain | Events cùng key chia queues, mất ordering | Versioned topology/cutover/fencing |
| Tin mỗi `queue.messages=0` | TTL/purge/drop có thể làm queue rỗng | Theo dõi successful business events |
| Tin publisher confirm là consumer commit | Broker ACK không là business ACK | Outbox/inbox/DB audit |
| Test nonpersistent autoAck rồi áp cho quorum/manual ACK | So khác reliability semantics | Giữ delivery guarantees giống prod |
| Tăng số queues vô hạn để dùng CPU | Metadata/replica/process/cardinality overhead | Tìm điểm gối Q vs throughput/cost |
| Bỏ qua SAC khi tăng consumers | Chỉ một active consumer per SAC queue | Nhiều shards + SAC mỗi shard nếu cần |
| Thấy redelivery tăng thì tăng prefetch | Retry storm có thể còn nặng hơn | Sửa poison message/backoff/DLQ |
| Autoscale chỉ theo Ready | Messages có thể chuyển sang Unacked và chờ xử lý | Thêm oldest age, ACK rate, p99 và cap |
| Chọn throughput cực đại thay vì SLO | Tail latency/duplicates/cost có thể xấu | Multi-objective scorecard |
| Thử mất quorum trên production để đo | Rủi ro mất availability/dữ liệu | Cluster test tách biệt/DR drill được duyệt |

## 30. Câu hỏi tự kiểm tra

1. Prefetch, concurrency và queue count tác động ở ba tầng nào?
2. RabbitMQ áp `basicQos(20)` như thế nào nếu một channel có hai consumers?
3. `basicQos(0)` có nghĩa gì và vì sao nguy hiểm?
4. RabbitMQ 4.3+ có thay đổi gì về global/channel-wide QoS?
5. `prefetch=200` có bảo đảm một consumer xử lý 200 business operations song song không?
6. Vì sao queue Ready tăng nhưng Unacked thấp có thể gợi ý prefetch starvation?
7. Khi Unacked gần C×P và DB p99 cao, nên tăng C hay điều tra downstream trước?
8. Little's Law `L=λW` yêu cầu điều kiện và phạm vi đo nào?
9. Với handler trung bình 40 ms, target 500/s, concurrency lý tưởng ban đầu là bao nhiêu?
10. Vì sao không lấy p99 handler nhân target throughput để chốt C ngay?
11. SMLC và DMLC khác nhau ở thread model/concurrency?
12. Với DMLC có 4 queues, 2 consumers/queue, 3 pods, có thể có bao nhiêu subscriptions?
13. Spring `acknowledge-mode=auto` khác AMQP `autoAck=true` thế nào?
14. Tại sao một queue replica hot path có thể giới hạn hiệu năng dù node còn nhiều CPU?
15. Queue count Q tăng có bảo đảm linear throughput tăng không?
16. Nhiều queues giúp sử dụng CPU nhưng đồng thời thêm những overhead nào?
17. Khi tăng Q từ 4 lên 8, công thức `hash(orderId)%Q` gây rủi ro gì?
18. Single Active Consumer có thay đổi giá trị của việc tăng consumers như thế nào?
19. Publisher confirm ACK nói gì về consumer business commit?
20. `queue.messages=0` có chứng minh không mất dữ liệu không?
21. Những chỉ số nào phân biệt queue backlog và consumer in-flight?
22. Khi một publisher fanout tới 3 queues, số queue enqueues có thể khác publish count ra sao?
23. Vì sao benchmark một-node classic queue không thể suy ra throughput quorum ba node?
24. Nếu backlog 1.000.000, incoming 2.000/s, ACK success 2.500/s, drain mất khoảng bao lâu?
25. Vì sao autoscaler chỉ theo Ready có thể scale sai?
26. Nếu increase C tạo nhiều 429 từ API downstream, nên làm gì?
27. Vì sao cần giữ Q, C, P, durability và payload đều được ghi trong report?
28. Khi quyết định Q, vì sao phải xem leader placement và hot-key skew?
29. Rollback queue sharding có giống rollback thay prefetch không?
30. Thế nào là một phép tuning thành công ngoài “message/s cao hơn”?

**Đáp án gợi ý:** (1) delivery window, handler concurrency, queue parallelism; (2) theo mỗi consumer, tối đa ~40 Unacked; (3) unlimited, memory risk; (4) global mode deprecated/disabled mặc định; (5) không; (6) consumer chưa giữ nhiều delivery, có thể waiting; (7) downstream; (8) steady state, cùng population/thời gian; (9) 20; (10) p99 không quyết định mean capacity; (11) SMLC worker threads vs DMLC Java Client threads, khác config; (12) ~24; (13) Spring ACK sau handler, AMQP auto ack ngay khi deliver; (14) hot path single core; (15) không; (16) metadata/replica/IO/channels/metrics; (17) remap order keys, ordering; (18) chỉ một active trên mỗi SAC queue; (19) chỉ broker publish acceptance; (20) không; (21) Ready, Unacked, consumers, capacity, ACK; (22) có thể 3 lần; (23) HA/replication/IO khác; (24) ~33 phút 20 giây; (25) nhiều delivery chuyển từ Ready sang Unacked; (26) rate limit/backoff và không tăng C; (27) reproducibility; (28) cân bằng hot paths; (29) cần migration/routing cutover; (30) đạt SLO latency, throughput, correctness và budget.

## 31. Ghi nhớ

- **Điều chỉnh theo số đo**, không theo một “giá trị prefetch chuẩn” chung. Baseline trước, đổi một biến, đo lại, so SLO và cost.
- **Prefetch** là số deliveries được phép **chưa ACK trên mỗi consumer**; không phải số threads. Prefetch quá cao tăng in-flight memory, unfair dispatch và redelivery blast radius.
- **Concurrency** tăng khả năng xử lý song song khi handler/downstream còn headroom; một DB pool/API đã bão hòa sẽ không nhanh hơn chỉ nhờ thêm consumers.
- **Số queue** tăng queue processing paths/leaders để tận dụng thêm CPU, nhưng đòi stable routing, partition key, ordering strategy, idempotency, leader balance và ngân sách metadata/replicas.
- **RabbitMQ single queue hot path** có giới hạn parallelism; với tải cực cao có thể chọn sharded queues hoặc RabbitMQ Streams/Super Streams khi semantics phù hợp.
- Với Spring AMQP, **SMLC** dùng `concurrency/max-concurrency`, **DMLC** dùng `consumers-per-queue`; nhớ nhân số consumers theo queues và số pods.
- Giữ **manual ACK semantics, publisher confirms/returns, idempotency, retry/DLQ** trong benchmarks; nếu bỏ các bảo đảm này, số throughput không còn so sánh được.
- Quorum queue 3 members là replicated resource có chi phí Raft/disk/leader placement; lab classic một node không thay capacity test production.
- Đo **Ready, Unacked, oldest age, consumer capacity, ACK successes, redelivery/DLQ, p95/p99, DB pool, node resources** cùng nhau.
- Kết luận tốt nhất là **thông lượng nghiệp vụ bền vững đạt SLO, với latency/correctness/cost/resource headroom được kiểm chứng**.

## Tài liệu tham khảo

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): RabbitMQ per-consumer QoS semantics, `prefetch=0`, global-prefetch deprecation từ 4.3.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirm, prefetch throughput và redelivery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity, concurrency, queue parallelism, Single Active Consumer.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): single-queue hot code path/CPU core, queue performance và sharding implications.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/member placement, performance/cost of replicas, consumer prefetch.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): log/offset/retention và workloads khác AMQP work queues.
- [RabbitMQ — Super Streams](https://www.rabbitmq.com/docs/streams#super-streams): partitioned streams để tăng parallelism.
- [RabbitMQ — Consistent Hash Exchange Plugin](https://github.com/rabbitmq/rabbitmq-server/tree/main/deps/rabbitmq_consistent_hash_exchange): routing sharding trên broker khi plugin phù hợp.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue Ready/Unacked, consumer capacity, channel/node metrics.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, family filters, collection/cardinality.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): backpressure publishers khi node thiếu tài nguyên.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicQos`, channel lifecycle, callbacks, publisher confirms/returns.
- [RabbitMQ — PerfTest](https://rabbitmq.github.io/rabbitmq-perf-test/stable/htmlsingle/): tạo tải có rate control/benchmark dùng AMQP.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC min/max/auto scaling và DMLC consumers-per-queue.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC execution model.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, batch size, executor, concurrency interactions.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.listener.simple.*` và `listener.direct.*`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator performance telemetry.
