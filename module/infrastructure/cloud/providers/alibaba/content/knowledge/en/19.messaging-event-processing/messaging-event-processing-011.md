# Backpressure, backlog và mở rộng consumer trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **message backlog**, **consumer lag**, **backpressure**, **throughput**, **processing latency**, **end-to-end latency** và **queueing time**; hiểu vì sao những chỉ số này không thay thế nhau.
2. Mô hình hóa tốc độ producer–consumer bằng **arrival rate, service rate, concurrency, backlog growth và drain time**, tính capacity sơ bộ cho traffic bình thường và traffic tăng đột biến.
3. Đọc các metric phù hợp với **ApsaraMQ for Kafka**, **ApsaraMQ for RocketMQ 5.x**, **Simple Message Queue (formerly MNS)** và **EventBridge**; phân biệt consumer group, queue, partition và event stream.
4. Tăng consumer replicas, concurrency, partition/shard hoặc resource capacity **đúng chỗ** mà không làm quá tải RDS, Tair, OSS, Elasticsearch hay HTTP downstream.
5. Thiết kế **bounded concurrency, rate limiting, adaptive polling, pause/resume, prefetch/batch limits, circuit breaker và retry backoff** để tạo backpressure có kiểm soát.
6. Xử lý **retry, poison messages, dead-letter queues, ordered messages, visibility/invisible duration và idempotency**; tránh mất dữ liệu và double side effects.
7. Triển khai ví dụ **Spring Boot consumer trên ECS/ACK**, hiểu các bẫy của Kafka offset commit, max.poll.interval.ms, Kafka partition rebalance và RocketMQ consumer callback.
8. Thiết lập **monitoring, alerting, runbook, autoscaling, budget và thử nghiệm tải** cho pipeline xử lý sự kiện an toàn, có thể kiểm chứng.

## 1. Bối cảnh của bài học trong kiến trúc Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng Spring Boot triển khai trên **ECS/ACK**, lưu đơn hàng trong **ApsaraDB RDS MySQL**, lưu ảnh ở **OSS**, dùng **Tair** cho cache và **ALB** để nhận HTTP requests. Một đơn hàng thanh toán thành công có thể phát sinh nhiều công việc nền:

- Gửi email hoặc thông báo giao hàng.
- Tạo hóa đơn và trừ tồn kho.
- Cập nhật chỉ số analytics bằng Flink/Hologres.
- Đồng bộ dữ liệu tới search index.
- Gọi webhook tới hệ thống bên thứ ba.

Thay vì để HTTP request chờ mọi thao tác, ứng dụng phát **event/message** vào một broker như **ApsaraMQ for RocketMQ hoặc ApsaraMQ for Kafka**. Worker độc lập đọc và xử lý message, sau đó **ACK/commit** đúng theo ngữ nghĩa của hệ thống đang dùng.

~~~mermaid
flowchart LR
    USERS["Ứng dụng / API clients"] --> ALB["ALB"]
    ALB --> API["Spring Boot Orders API - ACK"]
    API --> DB["RDS MySQL: đơn hàng"]
    API --> OUTBOX["Transactional outbox"]
    OUTBOX --> MQ["RocketMQ / Kafka broker"]
    MQ --> C1["Consumer Pod A"]
    MQ --> C2["Consumer Pod B"]
    MQ --> C3["Consumer Pod C"]
    C1 --> DOWN["RDS / OSS / Email / HTTP services"]
    C2 --> DOWN
    C3 --> DOWN
    MQ --> OBS["Consumer lag + broker metrics"]
    C2 --> APPMON["ARMS/SLS + app metrics"]
~~~

Đường phát message từ API sang broker cần độ tin cậy. **Ghi RDS và publish MQ trong hai lời gọi rời rạc không tự atomic**: DB đã commit nhưng publish thất bại có thể làm mất event, còn publish thành công trước DB rollback làm phát event không đúng. Một **transactional outbox** hoặc một cơ chế transaction/event được sản phẩm hỗ trợ là lựa chọn phổ biến để khắc phục.

**Vấn đề của bài:** Khi cửa hàng tăng từ **1.000 lên 20.000 orders/phút**, các consumer không xử lý kịp. Message vẫn được broker giữ trong phạm vi **retention, quota và chính sách delivery**, nhưng độ trễ gửi email, cập nhật hóa đơn và đồng bộ báo cáo tăng. Nếu chỉ tăng Pod liên tục mà RDS vẫn chỉ nhận 1.000 writes/s, hàng trăm Pod mới có thể khiến cả hệ thống sập nhanh hơn.

### 1.1. Queue là bộ đệm, không phải vô hạn

Message broker tạo **decoupling** giữa producer và consumer, hấp thụ burst trong một khoảng nhất định. Nhưng:

- Retention có giới hạn; message có thể **hết hạn** trước khi được xử lý.
- Storage, broker read/write TPS, partitions và consumer groups có quota.
- Một broker nhận được 50.000 messages/s chưa chứng minh workers xử lý được 50.000 side effects/s.
- Retries và DLQ cũng tạo I/O, traffic và công việc vận hành.
- Số message tồn đọng bằng 0 **không tự chứng minh** không mất dữ liệu nếu ứng dụng ACK/commit sai.

## 2. Khái niệm: backlog, lag, backpressure và latency

### 2.1. Tại sao phải tách ba hiện tượng?

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Backlog / message accumulation** | Messages đã được broker nhận nhưng consumer group chưa xử lý/xác nhận xong | 300.000 orders chờ tạo invoice |
| **Consumer lag (offset)** | Kafka: chênh giữa latest broker offset và committed consumer offset theo partition | Topic có 12 partitions, tổng lag 60.000 |
| **Consumer lag time / message age** | Thời gian chờ hoặc thời gian từ message sẵn sàng tới lúc vẫn chưa được xác nhận | Oldest unacknowledged message đã 8 phút |
| **Backpressure** | Downstream chậm khiến upstream phải giảm tốc, chờ hoặc bị từ chối có kiểm soát | RDS pool đầy, worker giảm số concurrent writes |
| **Throughput** | Tốc độ messages xử lý thành công/giây, thường theo trạng thái committed | 4.000 messages/s thành công |
| **Processing latency** | Thời gian xử lý nghiệp vụ một message sau khi bắt đầu | P95 xử lý invoice 180 ms |
| **End-to-end latency** | Từ khi event được tạo/accepted đến khi side effect được ghi bền và quan sát được | Order paid → invoice persisted: 2 phút |
| **In-flight** | Message đang được consumer giữ và chưa xác nhận | 200 messages đang xử lý đồng thời |
| **Poison message** | Message lỗi cố định, retry bao nhiêu lần cũng thất bại nếu chưa sửa | JSON không khớp schema |
| **DLQ** | Dead-letter queue/topic chứa message đã thất bại vượt chính sách retry | 23 messages cần xử lý thủ công |

**Backpressure** là cơ chế kiểm soát tốc độ; **backlog** là tồn kho việc chưa hoàn thành. Chúng có thể tồn tại cùng nhau: một downstream chậm kích hoạt giới hạn concurrency, làm backlog tăng. Mục tiêu không phải loại bỏ mọi backlog tức thì mà là **giữ độ trễ và an toàn dữ liệu trong SLO**.

### 2.2. Backlog là trạng thái quan sát tại thời điểm, không phải lỗi riêng của broker

~~~mermaid
flowchart LR
    P["Producer: 10.000 msg/s"] --> B["Broker backlog: tăng"]
    B --> C["Consumer max: 6.000 msg/s"]
    C --> DB["RDS giới hạn writes/s"]
    DB -. "Slow SQL / locks" .-> C
    C -. "Bounded concurrency / throttle" .-> B
~~~

Nếu producer gửi nhanh hơn consumer xử lý **trong một khoảng**, backlog tăng. Điều tra cần xem **gốc nghẽn**: có thể là producer burst, partition skew, business SQL chậm, retry storm hoặc endpoint downstream lỗi. Broker không nhất thiết đang hỏng.

### 2.3. Bốn thời điểm của một message

~~~text
10:00:00.000  Producer tạo OrderPaid
10:00:00.050  Broker xác nhận nhận message (enqueue time)
10:00:12.000  Consumer bắt đầu xử lý (dequeue/receive time)
10:00:12.450  RDS transaction + side effect hoàn tất
10:00:12.500  Consumer ACK/commit thành công

Queueing time  ~= 11.95 s
Business time  ~= 0.45 s
ACK overhead   ~= 0.05 s
End-to-end     ~= 12.50 s
~~~

Các con số là **giả lập**, không phải benchmark của Alibaba Cloud. **Event timestamp theo clock của producer** có thể lệch; khi đo cần phân biệt broker enqueue time, event time và consumer start time. Với RocketMQ scheduled/delayed messages, **ready time** có thể muộn hơn store time.

## 3. Mô hình tính tải và backlog

### 3.1. Producer arrival rate và consumer completion rate

Ký hiệu:

- \(\lambda\): tốc độ events được nhận hợp lệ vào broker, messages/giây.
- \(\mu\): tốc độ **xử lý hoàn tất và xác nhận thành công** của một consumer instance ở tải ổn định.
- \(N\): số consumer instances **thực sự có công việc được phân phối**.
- \(C_{\mathrm{effective}}\): tổng tốc độ tiêu thụ hiệu dụng, có thể nhỏ hơn \(N\mu\) vì partitions, downstream, CPU và quotas.
- \(B(t)\): số messages tồn đọng của consumer group tại thời điểm \(t\).

Nếu bỏ qua message expiry, retry amplification và biến thiên tức thời:

\[
\frac{dB(t)}{dt} \approx \lambda(t)-C_{\mathrm{effective}}(t)
\quad \text{khi }B(t)>0.
\]

Khi \(B(t)=0\), backlog không thể âm. Nếu \(\lambda>C_{\mathrm{effective}}\) liên tục, backlog tăng; nếu \(C_{\mathrm{effective}}>\lambda\), consumer có thể giảm backlog về 0.

### 3.2. Ví dụ backlog tăng nhanh

Giả sử một giờ sale:

~~~text
Producer                 12,000 msg/s
Consumer completions       8,000 msg/s
Net backlog growth         4,000 msg/s
Duration                     15 minutes = 900 seconds

New backlog ≈ 4,000 × 900 = 3,600,000 messages
~~~

Nếu message retention là 1 giờ, backlog 3,6 triệu còn có thể được xử lý về sau nếu capacity đủ; **không khẳng định an toàn** khi chưa xét tuổi message cũ nhất, broker storage, max retry, DLQ và mức tăng trưởng tiếp theo.

### 3.3. Tính thời gian xả backlog

Sau đợt sale, \(\lambda=2.000\) msg/s; hệ consumer xử lý 8.000 msg/s:

\[
T_{\mathrm{drain}}
\approx \frac{B_0}{C_{\mathrm{effective}}-\lambda}
=\frac{3{,}600{,}000}{8{,}000-2{,}000}
=600\ \mathrm{s}=10\ \mathrm{phút}.
\]

**Điều kiện bắt buộc:** \(C_{\mathrm{effective}}>\lambda\). Nếu consumer capacity chỉ bằng producer rate, backlog **không giảm**, dù hàng nghìn messages/s vẫn được xử lý. Công thức giả định throughput ổn định, không có retries/mất phân vùng và backlog ban đầu đã được xác định đúng.

### 3.4. Dung lượng cần để xả trong một deadline

Với backlog \(B_0=900.000\), producer tiếp tục gửi \(\lambda=3.000\) msg/s, và SLO muốn hết backlog trong **300 giây**:

\[
C_{\mathrm{required}}
\ge \lambda+\frac{B_0}{T_{\mathrm{target}}}
=3{,}000+\frac{900{,}000}{300}
=6{,}000\ \mathrm{msg/s}.
\]

Nếu một instance benchmark **500 successful msg/s**, con số lý thuyết là **12 instances**. Nhưng Kafka topic chỉ có 8 partitions → **12 consumers trong cùng group không cho 12 consumer instances cùng làm việc trên topic 8 partitions**. Và nếu RDS sink chỉ có 4.000 writes/s, thêm Pod vẫn không đạt 6.000 completions/s.

### 3.5. Little's Law: concurrency theo độ trễ xử lý

Đối với hệ thống ổn định, \(\text{InFlight}\approx \text{completion rate}\times\text{average processing time}\).

Ví dụ cần **2.000 completions/s**, average processing time là **0,1 giây**:

\[
L\approx 2{,}000\times0.1=200\ \mathrm{in\!-\!flight\ messages}.
\]

Đây là lượng công việc **trung bình đang xử lý**, không phải số Kafka partitions hay số TCP connections cần bằng 200. Phải chọn thread pool, batching và DB pool theo driver/concurrency model, memory và p95/p99. Nếu 10% events mất 10 giây do downstream timeout, average có thể che tail latency rất nguy hiểm.

### 3.6. Retry amplification làm sai bài toán capacity

Giả sử 20% messages fail tạm thời và mỗi message được thử lại trung bình hai lần:

~~~text
Logical new events:      5,000/s
Delivery/processing attempts có thể >5,000/s
Additional HTTP/SQL traffic do retries
   → RDS/third-party service chậm hơn
   → Backlog tiếp tục tăng
~~~

Không tính retries là “free”. Theo dõi **attempt rate, success rate, retry rate, DLQ rate**, và capacity dựa trên **successful business completions**, không chỉ count messages được poll.

## 4. Lựa chọn dịch vụ: Kafka, RocketMQ, Simple Message Queue, EventBridge

### 4.1. Không áp dụng một mô hình ACK/lag cho mọi dịch vụ

| Dịch vụ | Đơn vị phân phối chính | Xác nhận tiến độ | Cách nhìn backlog | Ràng buộc scale nổi bật |
| --- | --- | --- | --- | --- |
| **ApsaraMQ for Kafka** | Topic **partitions** trong consumer group | **Committed offsets** theo partition | Latest offset − consumer offset và per-partition lag | Consumer instances hoạt động hữu ích giới hạn bởi partitions |
| **ApsaraMQ for RocketMQ 5.x** | Topic, queues, consumer group và delivery mode | PushConsumer return result hoặc SimpleConsumer ACK | Consumer lag count/time, ready queue, local buffer metrics | Delivery order, queue distribution, group/SDK mode, downstream |
| **Simple Message Queue (formerly MNS)** | Queue messages; polling clients | **DeleteMessage bằng ReceiptHandle** sau xử lý | Visible/invisible messages, oldest age, processing rate | Polling/visibility timeout/queue quotas/downstream |
| **EventBridge** | Event bus/rules/streams → targets | Delivery result/retry theo target integration | Delivery failures, retries, event stream/task state, target lag | Target API quotas/fault tolerance, không giống Kafka offset group |

**Không coi EventBridge là một Kafka consumer group.** EventBridge cung cấp routing/integration, retry và fault-tolerance của event delivery. Nếu target là RocketMQ/Kafka, backlog có thể nằm **ở downstream broker**, cần giám sát cả hai hops.

### 4.2. Chọn nền tảng theo nhu cầu

- **Kafka:** cần replay theo retention/offsets, high-throughput event log, nhiều consumer groups và tích hợp Flink/analytics.
- **RocketMQ:** cần message types, ordered/FIFO theo thiết kế, scheduled/delayed messages, retries/DLQ và các nhóm consumers ứng dụng.
- **Simple Message Queue:** cần queue đơn giản kiểu receive/process/delete với visibility timeout, long polling, retry logic ở client.
- **EventBridge:** cần event routing đa nguồn/đích, filter/transform/integration; xem retry policy và DLQ ở event stream/rule.

Không chọn Kafka vì nhìn thấy 12 partitions mặc định, hoặc RocketMQ vì tên “Push”: phải xét **delivery semantics, order requirements, retention, cost, team skill và downstream capacity**.

## 5. Kafka consumer lag, partitions và rebalance

### 5.1. Lag là chênh offset được commit, không phải số records thực sự xử lý

Với **ApsaraMQ for Kafka**, mỗi partition có offset tăng dần. Consumer group lưu **committed offset**, phản ánh vị trí nhóm xác nhận đã xử lý hoặc quyết định có thể bỏ qua.

~~~mermaid
flowchart LR
    P0["Partition 0: latest 100,000"] --> C1["Consumer 1: committed 96,000"]
    P1["Partition 1: latest 120,000"] --> C2["Consumer 2: committed 119,000"]
    P2["Partition 2: latest 50,000"] --> C3["Consumer 3: committed 50,000"]
    C1 --> L["Lag p0=4,000"]
    C2 --> L2["Lag p1=1,000"]
    C3 --> L3["Lag p2=0"]
~~~

Tổng consumer group lag ở ví dụ là **5.000 records**. Tên **latest offset** thường là **log end offset (offset của record kế tiếp)** chứ không nhất thiết offset của record cuối cùng; khi trừ committed offset phải sử dụng **cùng quy ước next offset**, không trộn hai cách định nghĩa.

Theo tài liệu Kafka 2026, backlog là:

\[
B_{\mathrm{Kafka}}
=\sum_{p\in\mathrm{assigned\ partitions}}
\max(0,\mathrm{LEO}_p-\mathrm{CommittedOffset}_p).
\]

Điều quan trọng: **Kafka lag tính từ committed offsets**. Nếu code xử lý xong 10.000 records nhưng chưa commit, console vẫn có thể báo lag lớn. Ngược lại, nếu code commit trước khi RDS transaction thành công, dashboard có thể báo lag rất nhỏ nhưng **message đã bị bỏ lỡ về mặt nghiệp vụ**.

### 5.2. Consumer group, partitions và upper bound cho scale

Trong **một Kafka consumer group**, mỗi topic partition được giao cho tối đa **một consumer member đang active** tại một thời điểm ở mô hình subscription tiêu chuẩn. Ví dụ topic có **6 partitions**:

| Consumer instances | Partition distribution | Ý nghĩa |
| --- | --- | --- |
| 1 | 6+0+0... | Một client xử lý sáu partitions |
| 2 | 3 + 3 | Có thể tăng throughput nếu bottleneck do client |
| 3 | 2 + 2 + 2 | Phân bổ đều |
| 4 | 2 + 2 + 1 + 1 | Có thể lệch tải |
| 6 | Mỗi consumer một partition | Tận dụng hết giới hạn song song theo partition |
| 8 | Sáu consumers có partition, hai consumers rảnh | **Thêm Pod không tăng số partitions active** |

Alibaba Cloud khuyến nghị tăng **partition count từng bước**, kiểm tra throughput và rebalance, vì Kafka **không thể giảm partition count đã tăng** theo tài liệu quản trị hiện hành. Partition count có thể ảnh hưởng broker metadata, network, client resource và thứ tự messages.

**Kafka còn có thể xử lý records song song bên trong một consumer** nếu ứng dụng tự offload an toàn và quản lý ordering/commits từng partition; “số consumers ≤ partitions” là giới hạn **partition assignments** trong group, không phải luật cấm mọi worker threads. Parallel processing không đúng cách có thể commit vượt một message chưa thành công.

### 5.3. Vì sao số Pod tăng nhưng lag vẫn tăng?

1. **Partition cap:** 4 partitions, 20 Pods; 16 Pods idle.
2. **Key skew:** 80% messages có cùng order/account key, dồn vào một partition.
3. **Slow downstream:** RDS connections/SQL locks giới hạn 2.000 writes/s.
4. **Rebalance storm:** scale lên/xuống quá nhanh khiến group liên tục dừng xử lý để phân phối partition.
5. **Slow poll loop:** xử lý đồng bộ 1.000 records mất hơn max.poll.interval.ms.
6. **Misleading commits:** app xử lý nhanh nhưng commit không đều khiến lag trông cao.
7. **Broker quota/network:** consumer fetch/read capacity, disk hoặc broker throttling đã chạm ngưỡng.

Theo tài liệu **View rebalance details** (2026), rebalance có thể do thêm/bớt consumer, thay subscription/partitions, heartbeat/session timeout, hoặc consumer không gọi poll trong **max.poll.interval.ms** (thường mặc định 5 phút theo Kafka client). Không tùy tiện tăng max.poll.interval.ms lên 1 giờ để che một handler blocking; cần giảm batch, tách worker, cải thiện DB và giữ heartbeat/poll tiến triển.

### 5.4. Rebalance không phải message loss nhưng có thể gây duplicate

~~~mermaid
sequenceDiagram
    participant B as Kafka broker
    participant A as Consumer A
    participant D as RDS
    participant C as Consumer B
    B->>A: Assign partition 3
    A->>D: Process order event 100
    D-->>A: COMMIT succeeded
    Note over A,B: A crashes before Kafka offset commit
    B->>C: Rebalance: assign partition 3
    B->>C: Re-deliver event 100
    C->>D: Check event_id / idempotency ledger
    D-->>C: Already applied, no duplicate side effect
    C->>B: Commit next offset
~~~

**At-least-once**: cùng record có thể được xử lý lại nếu DB side effect thành công nhưng Kafka offset chưa commit. **Commit-before-work** có nguy cơ mất side effect. Cách xử lý đúng là **idempotent database transaction** hoặc inbox ledger trước khi commit offset, cùng error classification.

### 5.5. Các thông số Kafka phải hiểu

| Thông số / hành vi | Tác động | Bẫy thường gặp |
| --- | --- | --- |
| **max.poll.records** | Số records tối đa mỗi poll | Batch quá lớn, handler không kịp |
| **max.poll.interval.ms** | Thời gian tối đa giữa các poll | Quá thời gian thì consumer rời group/rebalance |
| **session.timeout.ms** | Broker nhận biết member mất heartbeat | Điều chỉnh sai gây false eviction |
| **heartbeat.interval.ms** | Nhịp heartbeat tùy protocol/client | Không thay business processing limit |
| **enable.auto.commit** | Client tự commit offsets định kỳ | Có thể commit trước durable business outcome |
| **auto.offset.reset** | Khi không có offset hợp lệ, chọn earliest/latest/none | Reset sai gây replay hoặc gap |
| **fetch.min.bytes / max.poll.records** | Throughput/latency/memory trade-off | Fetch quá lớn gây OOM |
| **group.instance.id** | Static membership ở client tương thích | Cần unique member ID và lifecycle đúng |
| **partition.assignment.strategy** | Cách redistribute partitions | Chuyển strategy cần compatibility |
| **pause/resume** | Tạm ngừng fetch partitions ở client | Không tự chuyển assigned partitions sang member khác |

Các tên trên thuộc Kafka client APIs; tùy SDK/protocol/version mà option được hỗ trợ và mặc định khác. Không sửa 10 tham số cùng lúc khi chưa có baseline.

### 5.6. Xem lag bằng Alibaba Cloud console

Quy trình theo **ApsaraMQ for Kafka → Instances → Groups → Group Details → Consumer Status / Consumer Details**:

1. Chọn đúng Region/instance/group/topic.
2. So **latest offset, consumer/committed offset, accumulated messages** trên **từng partition**.
3. Xem **Client ID / Assigned member**, partitions có bị idle/skew không.
4. So message input rate, group consumption rate, broker CPU/disk/network.
5. Xem **Rebalance Details**: số lần, khoảng thời gian, nguyên nhân.
6. Xác minh commit policy trong code Spring Boot; so application processed count với committed offset.
7. Đặt alert cho **lag count + lag age** và tốc độ tăng, không chỉ một tổng offset.

**Lưu ý giám sát:** Tài liệu CloudMonitor Kafka năm 2026 nêu metrics có thể được tổng hợp theo 1 phút và cập nhật trễ khoảng 1 phút; một số alert về expired offsets có thể khác số trên console. Với incident phải xem time window và per-partition details trước khi quyết định reset offsets.

### 5.7. Thận trọng với tăng Kafka partitions

Khi tăng partition count của topic:

- Kafka phân phối thêm partitions, có **consumer rebalance**.
- Key hashing có thể đưa **events mới cùng key** vào partition khác với events cũ; nếu luồng đòi ordering theo key xuyên thời điểm thay đổi, phải kiểm tra tác động.
- Một phần dữ liệu vẫn nằm ở partitions cũ; hotspot cũ **không tự phân tán ngay**.
- Broker/storage/metadata và consumer capacity tăng chi phí.
- Không thể giảm partition count trực tiếp bằng thao tác ngược đơn giản theo tài liệu, thường phải tạo topic mới/migration nếu muốn giảm.

Không nâng partitions trong giờ sale khi chưa test producer key routing, consumer ordering và rollback plan.

## 6. RocketMQ 5.x: backlog theo nhóm, PushConsumer và SimpleConsumer

### 6.1. Một consumer group không phải tự động scale vô hạn

Trong **ApsaraMQ for RocketMQ 5.x**, một **consumer group** gắn với delivery order/retry policy. Consumer type và client concurrency tác động trực tiếp đến tốc độ xử lý:

- **PushConsumer**: SDK quản lý fetch, local buffer, concurrency, retry; ứng dụng đăng ký listener và trả kết quả thành công/thất bại.
- **SimpleConsumer**: ứng dụng tự gọi receive, kiểm soát concurrency và **acknowledgement**; xử lý linh hoạt hơn nhưng phải quản lý invisible duration, fetch batch và retry.
- Tùy topic/ordered delivery model, các consumer clients phân chia queues/message groups; concurrency hữu ích còn phụ thuộc **message group hot spots**, khả năng broker phân tải và downstream.

**Không áp dụng trực tiếp luật “một Kafka partition ↔ một consumer” sang RocketMQ.** Cần xem **RocketMQ queue distribution, delivery order, consumer type, broker limits và SDK version**.

### 6.2. RocketMQ lag và queueing latency

Theo **RocketMQ Dashboards (2026)**, hai nhóm metric đặc biệt hữu ích:

| Metric | Diễn giải | Cách đọc |
| --- | --- | --- |
| **Ready message queue time** | Now − ready time của ready message cũ nhất | Consumer có lấy message sẵn sàng kịp không? |
| **Consumer lag time** | Now − ready time của unacknowledged message cũ nhất | Mức chậm end-to-end phía consumer |
| **Consumer lag count** | Số messages còn tồn theo thống kê group | Tốc độ backlog tích lũy |
| **Local buffer message count/size** | PushConsumer SDK giữ messages đã fetch nhưng chưa xử lý | Prefetch có quá nhiều không? |
| **Message wait time in local buffer** | Thời gian message nằm tại SDK queue | Chậm do threadpool/handler |
| **DLQ messages per minute** | Messages vượt retry gửi DLQ | Poison messages hoặc downstream lỗi |

**Ready message queue time thấp nhưng consumer lag time cao** có thể chỉ ra messages đã được fetch nhưng xử lý/ACK chậm, đặc biệt khi **PushConsumer local buffer** lớn. Đừng nhìn một metric “broker queue empty” rồi kết luận business processing xong.

### 6.3. PushConsumer: SDK quản lý concurrency, app quản lý side effect

~~~mermaid
flowchart LR
    B["RocketMQ broker queues"] --> FETCH["PushConsumer SDK fetch"]
    FETCH --> BUF["Local bounded buffer"]
    BUF --> T1["Listener worker 1"]
    BUF --> T2["Listener worker 2"]
    BUF --> T3["Listener worker 3"]
    T1 --> DB["RDS transaction"]
    T2 --> DB
    T3 --> DB
    T3 -. "Listener SUCCESS/FAILURE" .-> ACK["Broker consume result"]
~~~

**PushConsumer không có nghĩa broker đẩy vô hạn không có buffer.** SDK thường fetch/caches messages cục bộ và gọi listener. Theo **RocketMQ 5.x Usage Limits (2026)**, một số cấu hình mặc định của PushConsumer gồm **20 threads**, local cache **1.024 messages/64 MB**; các giới hạn này có thể được tùy chỉnh theo client/edition. Chúng là **giá trị tài liệu theo sản phẩm**, không phải thông số nên copy nguyên vào mọi deployment.

Khi downstream RDS chậm:

- Giảm/giới hạn listener concurrency phù hợp RDS pool, không để 500 threads tranh 20 DB connections.
- Giới hạn local cache/prefetch để không giữ quá nhiều unacknowledged messages trong RAM.
- Trả failure khi xử lý thất bại có thể retry; **không trả success trước khi durable business commit**.
- Tránh listener chờ HTTP vô hạn; timeout, circuit breaker và bulkhead.

### 6.4. SimpleConsumer: invisible duration và ACK

~~~mermaid
sequenceDiagram
    participant S as SimpleConsumer
    participant B as RocketMQ Broker
    participant D as Downstream DB
    S->>B: receive(maxMessages, invisibleDuration)
    B-->>S: Message + receipt handle
    S->>D: Process with idempotency key
    alt Durable business commit succeeded
      D-->>S: Success
      S->>B: acknowledge(message)
    else Processing failed or timed out
      D-->>S: Error / timeout
      Note over S,B: No success ACK; message eligible for retry
    end
~~~

SimpleConsumer cho phép ứng dụng điều khiển số messages nhận mỗi batch và invisible duration; đây là chỗ tạo **bounded concurrency**. Theo RocketMQ 5.x Usage Limits, invisible duration SimpleConsumer có khoảng quy định, thường **10 giây đến 12 giờ** và là tham số bắt buộc khi receive.

**Nếu processing lâu hơn invisible duration**, một message có thể được redeliver khi worker trước vẫn đang chạy. Dùng heartbeat/change invisible duration được API hỗ trợ khi cần, nhưng vẫn phải dùng **idempotency** vì timeout/ack failure có thể gây duplicate.

### 6.5. Ordered message và thông lượng

Một shop muốn xử lý trạng thái đơn hàng:

~~~text
Order 123:
  CREATED -> PAID -> SHIPPED -> CANCELLED/RETURNED
~~~

Nếu messages thuộc cùng **message group/ordering key**, RocketMQ ordered delivery có thể giữ thứ tự tương ứng theo cơ chế broker/SDK, nhưng:

- Một **hot message group** cần xử lý tuần tự → tăng 100 workers không làm 100 updates của **cùng order** chạy đồng thời đúng thứ tự.
- Một poison message trong ordered group có thể **chặn messages phía sau** hoặc làm retry kéo dài.
- Số lượng message groups/queues phân tán mới tạo song song hữu ích.
- Phải giữ idempotency và state-transition validation ở RDS vì duplicate deliveries vẫn có thể xảy ra.

Chỉ dùng ordered delivery khi nghiệp vụ thực sự cần; đối với gửi email độc lập, **concurrent delivery** thường scale dễ hơn.

### 6.6. Retry khác nhau giữa Push và Simple

Theo tài liệu **Consumption retries** (RocketMQ 5.x, 2026):

- **PushConsumer unordered:** retry backoff theo các bậc thời gian; policy ở consumer group hoặc cách config theo version.
- **PushConsumer ordered:** thường retry theo khoảng cố định, thứ tự có thể bị chặn trong lúc retry.
- **SimpleConsumer:** thời điểm message nhận lại chịu ảnh hưởng **invisible duration** và thời gian xử lý; không copy bảng backoff của Push sang Simple.
- **Max retries** theo consumer group, tùy policy; tài liệu nêu ví dụ mặc định **16 retries** ở một số edition/mode. Kiểm tra actual console/config.
- Khi vượt retry và DLQ retention được bật, message đi vào **dead-letter topic**. Nếu không bật cơ chế lưu DLQ, có thể bị discard theo policy.

**Đừng nói “RocketMQ tự retry đúng 16 lần” như một quy tắc tuyệt đối.** Broker version 3.x/4.x, RocketMQ 5.x, Push/Simple và SDK cũ có cấu hình/semantics khác; cần tra đúng docs và consumer group.

### 6.7. Thiết kế RocketMQ consumer group để scale

| Quyết định | Hệ quả |
| --- | --- |
| Một consumer group cho một business function | Dễ độc lập deploy/scale/retry |
| Cùng group dùng một delivery order policy | Tránh xung đột semantics |
| Nhiều apps nghiệp vụ khác nhau dùng cùng group | Có thể chia messages không như mong muốn |
| Hai consumer groups khác nhau subscribe cùng topic | Mỗi group nhận dòng messages riêng theo subscription semantics |
| Tăng listener threads | Tăng concurrency đến giới hạn RDS/downstream |
| Tăng Pod replicas | Tăng clients, nhưng phải có queues/message groups và capacity |
| Dùng một message group cho mọi orders | Hot serial bottleneck |
| Bật retry/DLQ có giám sát | Bảo vệ lỗi tạm thời và poison messages |

**Consumer group là một đơn vị ownership xử lý**. Nếu có **inventory-service**, **email-service**, **analytics-service**, thường chúng cần **các groups riêng** chứ không dùng chung một group chỉ vì cùng subscribe **order-events**.

## 7. Simple Message Queue (formerly MNS): visible, invisible và polling

### 7.1. MNS không có Kafka offset commit

**Simple Message Queue (SMQ, trước đây gọi MNS)** sử dụng **ReceiveMessage → business processing → DeleteMessage(receipt handle)**. Khi receive, message chuyển từ **Visible/Active** sang **Invisible/Inactive** trong một thời gian gọi là **visibility timeout**.

~~~mermaid
stateDiagram-v2
    [*] --> Visible: Producer sends
    [*] --> Delayed: Producer sends with delay
    Visible --> Invisible: Consumer receives
    Invisible --> Deleted: Process succeeded / DeleteMessage
    Invisible --> Visible: Visibility timeout expires
    Delayed --> Visible: Delay expires
    Visible --> Expired: Retention exceeded
    Deleted --> [*]
    Expired --> [*]
~~~

**Không dùng message ID để DeleteMessage**; MNS yêu cầu **receipt handle** gắn với lần receive cụ thể. Nếu message hết visibility và được receive lại, receipt handle có thể thay đổi. Đây là điểm rất khác với Kafka offset commit.

### 7.2. Metrics không thể chỉ nhìn số Visible

| Chỉ số MNS | Ý nghĩa | Bẫy |
| --- | --- | --- |
| **Visible messages** | Messages đang sẵn để receive | Giảm vì bị lấy vào Inactive, chưa chắc xử lý xong |
| **Invisible/Inactive messages** | Messages đã receive nhưng chưa delete | Có thể đang xử lý hoặc bị worker treo |
| **Oldest message age** | Tuổi message chờ xử lý | Tiếp cận retention gây rủi ro |
| **Receive/Delete rates** | Tốc độ fetch/xác nhận | Delete mới gần với successful completion |
| **Visibility timeout events** | Messages bị redeliver khi chưa delete | Cần idempotency và kiểm tra processing duration |
| **Delay/retention** | Message chưa tới hạn hoặc đã hết hạn | Không nhầm delayed message với backlog lỗi |

MNS có cấu hình **VisibilityTimeout** (tài liệu nêu mặc định 30 giây cho một số phiên bản). Nếu một tác vụ tạo PDF mất 90 giây nhưng visibility timeout chỉ 30 giây, nó có thể bị consumer khác nhận lại trước khi worker đầu kết thúc. Điều đó có thể gây **hai file giống nhau/hai email** nếu không có idempotency.

### 7.3. Gia hạn visibility có điều kiện

Tài liệu **ChangeMessageVisibility** nêu khi một message đang xử lý quá lâu, client có thể gọi API thay đổi timeout, sử dụng receipt handle hiện tại và khoảng thời gian mới:

~~~text
00s: Receive message, invisible 60s
15s: Processing chưa xong
15s: ChangeMessageVisibility(new timeout 30s)
45s: Message có thể visible trở lại nếu vẫn chưa Delete
~~~

**Timeout mới bắt đầu từ thời điểm gọi ChangeMessageVisibility**, không cộng dồn lên deadline cũ. Không set visibility timeout 12 giờ chỉ để tránh duplicate: nếu worker chết ngay, mất nhiều giờ mới được retry.

**Cách an toàn:** Chọn visibility gần p99 processing + margin, định kỳ extend khi cần, đặt max processing deadline, và **idempotent side effects**. Luôn delete message sau durable success; không delete trước khi gửi email/RDS commit xong.

### 7.4. Long polling và bounded receive

MNS có thể dùng **long polling**, giữ receive request chờ một khoảng thời gian để giảm empty polls. Một consumer loop tốt:

1. Kiểm tra bounded worker pool còn capacity.
2. Chỉ receive tối đa số messages mà pool có thể xử lý.
3. Không tạo hàng nghìn asynchronous tasks chưa có chỗ thực thi.
4. Process với deadline, idempotency, metric và tracing.
5. Thành công → DeleteMessage bằng **receipt handle hiện hành**.
6. Thất bại → phân loại retryable/permanent, để visibility expire hoặc thay policy theo điều kiện.
7. Handle delete/network timeout; một DeleteMessage thất bại có thể làm message xuất hiện lại, nên handler vẫn phải idempotent.

**Bẫy:** Tăng số polling clients nhưng không tăng downstream RDS capacity sẽ đẩy nhiều messages vào Invisible hơn mà không tăng durable throughput. Giám sát **DeleteMessage rate và oldest age**, không chỉ Receive rate.

### 7.5. MNS delayed messages và retries

**Delayed message** cố tình chưa visible cho tới thời điểm được cấu hình. Nó không nhất thiết là backlog lỗi. Ví dụ unpaid order cancellation event được đặt delay 15 phút, khi tới hạn worker kiểm tra RDS: nếu order đã PAID thì không cancel.

Không nhầm delay để hẹn giờ với retry backoff do lỗi; hai cơ chế có thể cùng tồn tại. Chỉ khi message đã visible, chưa được xử lý/ACK trong SLO mới nên gọi backlog đáng quan tâm. Message retention tính theo chính sách queue, và có thể **hết hạn trước khi thành công** nếu xử lý trễ quá lâu.

## 8. EventBridge: target delivery, retry policy và dead-letter

### 8.1. EventBridge không đồng nhất với broker consumer

EventBridge có **event bus, event rules và event streams**, thu thập events và định tuyến tới Alibaba Cloud services hoặc HTTP endpoints. Một event stream chuyển dữ liệu Kafka/SLS/OSS/RocketMQ tới target có thể bị tắc do **target quota, IAM, endpoint timeout, transform lỗi hoặc retry policy**.

~~~mermaid
flowchart LR
    SRC["RDS CDC / SLS / SaaS event"] --> EB["EventBridge event rule / stream"]
    EB --> TARGET["Function Compute / RocketMQ / HTTP target"]
    TARGET -. "429/5xx/timeouts" .-> RETRY["EventBridge retry policy"]
    RETRY --> TARGET
    RETRY --> DLQ["DLQ when retries exhausted"]
~~~

Khi đích là RocketMQ, consumer lag phát sinh **sau** EventBridge. Khi EventBridge đang retry HTTP target, message chưa vào broker đích và Kafka lag không có ý nghĩa cho hop đó. Phải đo **per-hop delivery latency/error**.

### 8.2. Chính sách EventBridge năm 2026

Tài liệu **Retry policies and dead-letter queues** (2026) mô tả với EventBridge **event streams/message integration**:

| Policy | Mô tả | Sự cố có thể gặp |
| --- | --- | --- |
| **Backoff retry** | Mặc định retry vài lần, khoảng cách ngắn; docs nêu tối đa 3 retries, 10–20 giây | Target chậm lâu hơn window sẽ hết retries |
| **Exponential decay retry** | Khoảng cách tăng theo cấp số nhân; docs nêu tối đa 176 retries trong một ngày | Recovery kéo dài và tăng event-to-visible latency |
| **Fault tolerance allowed** | Sau khi hết retries, tiếp tục những events khác | **Có thể discard event nếu không bật DLQ** |
| **Fault tolerance prohibited** | Dừng/chặn stream khi không thể giao event | Backlog tăng, cần operator xử lý |
| **DLQ** | Giữ event không giao được để kiểm tra/replay | Phải cấu hình, giám sát và kiểm soát replay |

**Quan trọng:** Đây là chính sách cho loại **event stream/message integration** được tài liệu nêu, không được áp lên mọi EventBridge rule/trigger hay coi giống RocketMQ PushConsumer retry. Cần xem **exact task type, policy và edition** trên console.

### 8.3. Giao sự kiện sai và dữ liệu nhạy cảm

- **Non-retryable 4xx do permission/schema:** sửa IAM/target config, không tăng retries vô hạn.
- **429/503 do rate limit:** giảm sending rate, áp backoff/circuit breaker; có thể cần target quota.
- **Target accepts but response lost:** EventBridge có thể retry; target phải idempotent.
- **DLQ contains raw payload:** có thể chứa PII/token, cần RAM/retention/masking.
- **Fault tolerance allowed + no DLQ:** có thể làm mất events sau khi exhausted retries; chỉ chấp nhận theo chính sách kinh doanh.

## 9. Chẩn đoán backlog: phải tìm nút nghẽn trước khi scale

### 9.1. Pipeline có nhiều giới hạn năng lực nối tiếp

~~~mermaid
flowchart LR
    PRODUCER["Producer 12k/s"] --> NETWORK["Network ingress"]
    NETWORK --> BROKER["Broker write/read quotas"]
    BROKER --> FETCH["Consumer fetch / prefetch"]
    FETCH --> CPU["CPU parse / decrypt"]
    CPU --> POOL["Worker concurrency"]
    POOL --> DBPOOL["Hikari / RDS connection pool"]
    DBPOOL --> DB["RDS writes/locks/IOPS"]
    DB --> HTTP["External Email/Payment API"]
~~~

Throughput thực tế bị giới hạn bởi **nút nghẽn đang hoạt động**, không phải phép cộng capacity các tầng. Nếu bottleneck ở email API **200 requests/s**, thêm 100 Kafka consumers không làm tăng số email thành công/s; chỉ làm HTTP 429 và retries/DLQ tăng.

### 9.2. Phân loại năm nguồn gây backlog

| Nhóm | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| **Traffic spike** | Producer msg/s tăng, consumer throughput giữ ngang | Queue age, retention headroom, burst budget |
| **Consumer capacity** | Consumer CPU cao, threads bận, broker khỏe | Profile JSON/crypto/UDF, scale nếu partitions đủ |
| **Downstream bottleneck** | RDS/HTTP p95 tăng, timeouts, connection pool chờ | SQL/locks/quotas, bulkhead, batching an toàn |
| **Skew/ordering** | Một Kafka partition hoặc RocketMQ message group rất hot | Key distribution, hot group, partition assignments |
| **Failure/retry storm** | Attempts cao, success thấp, DLQ/429/5xx tăng | Poison records, auth, schema, exponential backoff |

Trong thực tế nhiều nguyên nhân chồng nhau: producer tăng 4×, RDS đang maintenance, retry attempts nhân 2 và ACK timeout khiến messages redelivered. Không quyết định tăng Pod dựa trên một biểu đồ CPU.

### 9.3. Cây chẩn đoán

~~~mermaid
flowchart TD
    A["Consumer backlog / lag tăng"] --> B{"Producer rate tăng?"}
    B -- "Có" --> C["Xác định burst duration, retention, drain target"]
    B -- "Không" --> D["So consume success rate với baseline"]
    C --> D
    D --> E{"Broker throttling/IO quota?"}
    E -- "Có" --> F["Broker class/capacity, quota, partitions/network"]
    E -- "Không" --> G{"Consumer CPU/memory cao?"}
    G -- "Có" --> H["Profile consumer, bounded scale"]
    G -- "Không" --> I{"Downstream latency/error tăng?"}
    I -- "Có" --> J["Rate-limit, bulkhead, fix RDS/HTTP target"]
    I -- "Không" --> K{"One partition/group hot? Rebalance? Retry?"}
    K -- "Có" --> L["Per-partition/group investigation"]
    K -- "Không" --> M["Trace commits/ACK, clocks and hidden workers"]
~~~

### 9.4. Quan sát theo từng hop

Tại cùng timestamp (UTC), hãy ghi:

1. Producer accepted/failed sends, message size, p95 publish latency.
2. Broker ingress/egress messages/s, bytes/s, throttle/errors/storage.
3. Consumer group lag count/age và tốc độ thay đổi trong 5–15 phút.
4. Active consumer members, Kafka assignments/rebalance hoặc RocketMQ queue distribution.
5. Worker process CPU, memory, GC, thread pool queue, in-flight messages.
6. Application **success commits/ACKs per second** và retries.
7. Downstream RDS QPS/CPU/locks/Hikari pending; external HTTP 429/5xx.
8. DLQ growth, oldest message age, retention remaining.
9. Business SLO: event created → invoice/email persisted, duplicates/missing events.

### 9.5. Tách lỗi consumer và lỗi downstream

~~~text
Case A:
  Broker produce 4,000/s
  Consumer process 2,000/s
  Consumer CPU 90%, RDS CPU 20%
  → Consumer-bound; tối ưu parsing/concurrency, scale có điều kiện.

Case B:
  Broker produce 4,000/s
  Consumer process 2,000/s
  Consumer CPU 15%, RDS CPU 100%, Hikari pending high
  → RDS-bound; tăng consumers có thể tệ hơn.

Case C:
  Broker produce 4,000/s
  Consumer processed 4,000/s
  Kafka lag vẫn cao, committed offsets không nhúc nhích
  → Có thể offset commit bug hoặc long-running uncommitted batch.

Case D:
  RocketMQ ready queue time thấp
  Consumer lag time cao, local buffer wait high
  → Messages đã fetch nhưng local listener xử lý chậm.
~~~

**Đó là ví dụ giả lập để suy luận**, không phải ngưỡng Alibaba Cloud. Nếu dashboard broker cho thấy 0 lag nhưng finance ledger thiếu invoice, phải điều tra **ACK/commit-before-business-outcome**, không mở scale như một cách sửa dữ liệu thiếu.

## 10. Mở rộng consumer an toàn: scale-out, scale-up và giữ ordering

### 10.1. Khi nào nên scale-out?

**Scale-out** thêm instances/Pods hoạt động trong một consumer group. Hợp lý khi:

- Backlog tăng bền vững hoặc SLO oldest message age bị vi phạm.
- **Consumer-bound**: CPU/GC/JSON parsing hoặc local worker pool đang bão hòa.
- Broker còn read capacity, partition/queue assignments có thể phân tán.
- Downstream RDS/API còn capacity sau khi kiểm tra quota, locks, p95.
- Có cách scale-in/rolling restart tránh mất work và rebalance storm.

**Không scale-out** chỉ vì backlog một phút tăng trong burst ngắn nếu nó sẽ được xả trong SLO với capacity sẵn có; scale Pod cũng mất warm-up, gây rebalances và tăng phí.

### 10.2. Scale-up và scale concurrency khác scale-out

| Phương án | Tăng gì? | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **Scale-out Pods/ECS** | Nhiều consumer instances | Tăng workload song song khi có assignments | Rebalance, pool connections, costs |
| **Scale-up instance** | CPU/RAM/network mỗi worker | Parse/encrypt/heavy transform nhanh hơn | Single hot key/partition vẫn serial |
| **Tăng listener threads** | Song song trong cùng process | Tốt với I/O-bound tasks | Thread contention, OOM, downstream 429 |
| **Tăng Kafka partitions** | Số đơn vị giao việc song song | Thêm capacity assignments | Key ordering/rebalance/metadata, khó giảm |
| **Tăng RocketMQ queues/keys** | Phân bố message groups theo khả năng | Giảm hot queue nếu có nhiều groups | Ordering/SDK/instance limits |
| **Tăng RDS spec/SQL efficiency** | Nâng throughput ở sink | Giải quyết root bottleneck | Chi phí, replication, locks |
| **Batch writes** | Giảm round trips | Hữu ích nếu idempotent/transaction boundary rõ | Lô lớn làm timeout/retry phức tạp |
| **Giảm producer rate** | Giảm input | Bảo vệ toàn hệ | Mất request nếu không queue/reject đúng |

### 10.3. Sizing tổng kết nối DB khi scale

Ví dụ:

~~~text
Consumer Pods = 20
Hikari maximumPoolSize = 16 / Pod
Potential app DB connections = 20 × 16 = 320

If scaled to 80 Pods:
  Potential app DB connections = 80 × 16 = 1,280
  + API Pods + monitoring + DTS + DBA connections
~~~

Không có nghĩa tất cả 1.280 sockets đều đang hoạt động, nhưng rollout đồng thời có thể tạo **connection storm**. Đặt per-Pod concurrency theo DB pool và tổng DB max connections có headroom; nếu RDS chỉ đáp ứng 2.000 writes/s, limit workers theo throughput đó.

### 10.4. Bounded concurrency là điểm mấu chốt

Một worker có **fixed-size pool + bounded queue**:

~~~mermaid
flowchart LR
    BROKER["Message broker"] --> RECEIVE{"Có worker slot?"}
    RECEIVE -- "Có" --> POOL["Bounded worker pool"]
    POOL --> DB["RDS / HTTP"]
    RECEIVE -- "Không" --> STOP["Pause fetch / wait / backoff"]
    POOL --> ACK["ACK only after durable success"]
~~~

**Anti-pattern:** Poll 10.000 messages rồi submit toàn bộ vào một unbounded executor queue. Dù có 20 threads, 9.980 messages nằm trong memory, visibility/retry timer chạy, ACK chậm và quá trình deploy/drain khó xử lý.

**Thực hành:**

1. Chọn số in-flight tối đa K theo RDS/HTTP capacity và memory.
2. Chỉ fetch batch mới khi còn worker slots.
3. Cho công việc lâu một deadline và cancellation policy.
4. Thành công durable → ACK/commit; transient failure → retry có backoff.
5. Không giữ 1.000 records chưa commit trong Kafka partition nếu chỉ một record đầu chưa hoàn tất.
6. Ghi metric **pool_active, pool_queued, in_flight, processing_duration**.

### 10.5. Semaphores và bulkhead

~~~java
// Mẫu Java tối giản: điều tiết số tác vụ cùng lúc.
// Không phải RocketMQ/Kafka listener hoàn chỉnh.
final Semaphore dbWritePermits = new Semaphore(8);

boolean acquired = dbWritePermits.tryAcquire(
    100, TimeUnit.MILLISECONDS);
if (!acquired) {
    // Không ACK thành công. Trả retryable outcome/bounded backoff
    // theo client API của broker.
    throw new TransientOverloadException("RDS capacity exhausted");
}
try {
    persistIdempotently(event);
} finally {
    dbWritePermits.release();
}
~~~

Semaphore là **giới hạn trong một process**. Với 10 Pods mỗi Pod có 8 permits vẫn có thể có 80 RDS writes cùng lúc; nếu cần limit toàn cluster, dùng **centralized rate limiter, admission controller, token bucket hoặc quota** với failure semantics phù hợp. Không dùng Redis counter đơn giản thiếu TTL/atomicity cho correctness tài chính.

### 10.6. Producer throttling và backpressure ngược

Trong một số kiến trúc có thể kiểm soát producer:

- Giới hạn events/giây theo tenant hoặc endpoint.
- Cấp **HTTP 429 Retry-After** cho requests không quan trọng khi vượt quota.
- Ghi vào **durable outbox/queue** rồi trả accepted nếu đã lưu bền và có kế hoạch xử lý.
- Ưu tiên queues nghiệp vụ quan trọng như payment/inventory trước analytics/email.
- Áp **token bucket/leaky bucket** với burst size và sustained rate rõ ràng.
- Giảm nguồn tăng bất thường từ cron/backfill/replay jobs.

Không trả HTTP 200 cho payment event nếu request mới chỉ nằm trong **process memory** và chưa được durable persisted. Nếu broker down và API không có durable outbox, phải xác định hành vi **fail closed/fail open** theo business policy, không giả vờ đã nhận.

### 10.7. Time budgets trên mỗi hop

| Hop | Timeout/giới hạn cần có | Khi vượt |
| --- | --- | --- |
| Broker fetch/poll | Poll wait, batch size | Backoff/throttle, không busy-spin |
| JSON decode/validation | Payload size, schema validation | DLQ/quarantine khi permanent |
| RDS acquire connection | Hikari connectionTimeout | Retryable overload hoặc circuit breaker |
| SQL transaction | Statement/deadline, deadlock retry policy | Rollback transaction, report outcome |
| External HTTP | Connect/read/overall deadline | Retry có giới hạn theo status |
| Message ACK/commit | Acknowledge timeout và retry/resume semantics | Có thể redeliver, đòi idempotency |
| Pod termination | Drain grace period | Không kill trước khi in-flight xử lý xong |

Timeout ở một hop phải phù hợp với **Kafka max.poll.interval.ms**, RocketMQ consumption/invisible duration hoặc MNS visibility timeout; không kéo dài 30 phút ở client khi broker có thể giao lại message sau 30 giây.

### 10.8. Ordering và partition/key design

Giả sử order 123 có **PAID** và **SHIPPED**:

- Với Kafka, dùng **order_id làm producer key** giúp các messages cùng key thuộc cùng partition theo partitioner hiện hành, từ đó bảo đảm order theo offset trong partition khi có một processing stream.
- Với RocketMQ ordered messages, đặt **message group** theo order ID và dùng cùng delivery policy trong group.
- Với MNS standard queue, **không giả định global FIFO ordering** chỉ vì có một queue. Nếu nghiệp vụ cần thứ tự, thiết kế sequence check/idempotent state machine hoặc chọn FIFO/ordered capability được sản phẩm hỗ trợ.

**Quan trọng:** Retry có thể thay đổi thứ tự thực thi nếu consumer tự offload đa luồng. Dùng optimistic locking/version trong RDS:

~~~sql
-- Minh họa business state transition có version check.
UPDATE shop_lab.orders_lab
SET status = 'SHIPPED',
    version = version + 1
WHERE order_id = 123
  AND status = 'PAID'
  AND version = 7;
~~~

**Nếu affected rows = 0**, có thể event đến sai thứ tự, bị trùng hoặc order không ở trạng thái cho phép. Đừng ACK như success nếu business outcome chưa được xác định; phân loại pending, duplicate hay invalid transition theo policy. Cột **version** phải thực sự tồn tại trong schema đã thiết kế.

### 10.9. Tăng consumer group hay thêm group mới?

Một topic **OrderPaid** có hai mục tiêu: gửi email và cập nhật kho. Nếu dùng Kafka:

~~~text
order-paid topic: 12 partitions

Group email-service:
  6 members → mỗi member xử lý khoảng 2 partitions

Group inventory-service:
  3 members → mỗi member xử lý khoảng 4 partitions
~~~

**Thêm members vào email-service** chia công việc email trong **cùng group**. **Tạo thêm group mới** không chia backlog cũ của email-service; group mới nhận/đọc một stream riêng theo offsets/subscribe config và có thể **tăng double side effects** nếu cùng chức năng.

Tương tự RocketMQ, nhiều consumer groups subscribe cùng topic thường có **subscription relationships độc lập**; không tạo group mới để “giúp xả” một backlog cũ mà không hiểu hậu quả.

## 11. Retry, poison messages, DLQ và idempotency

### 11.1. Ba loại lỗi cần xử lý khác nhau

| Loại lỗi | Ví dụ | Chiến lược |
| --- | --- | --- |
| **Transient** | RDS timeout, HTTP 503, rate limit 429 | Bounded retry với exponential backoff + jitter |
| **Permanent/poison** | JSON không parse được, schema incompatible, thiếu required business key | Quarantine/DLQ, sửa dữ liệu hoặc code trước replay |
| **Ambiguous outcome** | DB COMMIT xong nhưng socket reset, HTTP side effect đã làm nhưng response mất | Query idempotency record/business state trước khi retry |

**Không ACK thành công chỉ vì không muốn bị retry.** Với poison message đã được chuyển vào DLQ bền và có tracking, main consumer có thể tiến tiếp theo policy; nhưng phải kiểm tra DLQ write/transaction boundary để không mất message trong khoảng chuyển.

### 11.2. Exponential backoff và jitter

Một policy tham khảo:

~~~text
attempt 1: ngay khi nhận
attempt 2: ~ 1 s + jitter
attempt 3: ~ 2 s + jitter
attempt 4: ~ 4 s + jitter
attempt 5: ~ 8 s + jitter
then: DLQ / operator review
~~~

Đây là **policy giả định do ứng dụng đề xuất**, không phải retry schedule mặc định của Kafka/RocketMQ/MNS/EventBridge. **RocketMQ PushConsumer** và **EventBridge** có retry mechanisms riêng; không thêm vòng retry bên trong listener cộng với broker retry vô hạn, vì có thể tạo **retry amplification**.

### 11.3. Không được reset retry count để giấu poison message

Một message thất bại do SQL column bị drop:

~~~text
Retry #1 -> SQL error: Unknown column
Retry #2 -> SQL error: Unknown column
Retry #3 -> SQL error: Unknown column
...
~~~

Tăng 100 consumer replicas không giúp. Cần:

1. Tạm dừng group/partition có ảnh hưởng khi chính sách yêu cầu order nghiêm ngặt.
2. Phân loại lỗi **schema drift**.
3. Giữ raw message trong DLQ/quarantine có access control.
4. Sửa consumer/schema/transform.
5. Replay theo thứ tự và có idempotency.
6. Kiểm tra backlog và kết quả business reconcile.

### 11.4. DLQ phải là một quy trình vận hành đầy đủ

Một DLQ không chỉ là tên một topic:

| Hạng mục | Câu hỏi |
| --- | --- |
| **Routing** | Message đi DLQ khi nào? Có bị discard nếu DLQ không bật không? |
| **Retention** | Có đủ lâu cho on-call nhận ticket? |
| **Schema** | Giữ original payload, event_id, attempt count, error type? |
| **Security** | Payload có token/PII không? RAM/ACL? |
| **Monitoring** | Ai nhận alert khi DLQ depth > 0? |
| **Ownership** | Team nào xử lý từng event type? |
| **Replay** | Có dry run, throttling và idempotency không? |
| **Success criteria** | Sau replay có chứng minh DB/invoice correct không? |
| **Cleanup** | Khi nào xóa/release message đã xử lý? |

**Không republish toàn bộ DLQ vào giờ cao điểm** chỉ để “xóa alert”. Replay có thể kích hoạt email/payment/webhook lần hai và thêm backlog gấp bội nếu chưa sửa nguyên nhân gốc.

### 11.5. Idempotency với inbox table trong RDS

Để xử lý duplicate deliveries, consumer lưu một **business event ID** duy nhất:

~~~sql
-- Schema ví dụ cho RDS MySQL LAB.
CREATE TABLE consumer_inbox (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE invoice_lab (
  invoice_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  amount DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (invoice_id),
  UNIQUE KEY uk_invoice_event_id (event_id)
) ENGINE=InnoDB;
~~~

Consumer xử lý trong **một RDS transaction**:

1. **INSERT INTO consumer_inbox** với khóa **(consumer_name,event_id)**.
2. Nếu unique key conflict, event này có thể đã được commit trước; xác minh status/outcome và không tạo side effect lặp.
3. Nếu mới, cập nhật business rows và invoice trong **cùng transaction**.
4. **COMMIT**.
5. Chỉ sau durable commit mới **Kafka offset commit / RocketMQ ACK / MNS DeleteMessage**.

Nếu transaction rollback, record inbox và invoice đều không có (theo InnoDB transaction). Nếu broker ACK thất bại sau COMMIT, event có thể được redeliver nhưng **unique key** ngăn tạo invoice thứ hai.

### 11.6. Ví dụ race và ambiguous commit

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant R as RDS
    B->>C: OrderPaid(event_id=e-42)
    C->>R: BEGIN + inbox INSERT + invoice INSERT + COMMIT
    R-->>R: Commit successful
    Note over R,C: TCP reset before COMMIT response
    C-->>B: No ACK / timeout
    B->>C: Redeliver e-42
    C->>R: Check inbox primary key e-42
    R-->>C: Already processed and invoice exists
    C->>B: ACK success
~~~

**Exactly-once business effect** đạt được nhờ **idempotent transaction/constraints**, không chỉ nhờ consumer SDK. Nếu side effect là gửi email/HTTP payment bên ngoài RDS, thêm **outbox/inbox ở bên nhận**, provider-side idempotency key hoặc reconciliation để bảo đảm không gửi lại ngoài ý muốn.

### 11.7. Transaction scope và ACK offset order

Trong Kafka, nếu partition có events theo thứ tự offsets **100, 101, 102** và record 101 chưa được xử lý:

~~~text
offset 100: done
offset 101: processing failed
offset 102: done

Committing offset 103 = báo đã xử lý tất cả offsets < 103
→ offset 101 có thể bị bỏ qua nếu restart.
~~~

Do đó nếu xử lý song song trong một partition, phải **commit contiguous completed offset** (101 trong ví dụ), không commit offset cao nhất vừa finish. Có thể chọn xử lý tuần tự theo partition để đơn giản hoặc dùng một **ack tracker** theo partition và pause/resume đúng cách.

**Không commit Kafka offsets trong thread khác tùy tiện** nếu consumer client không thread-safe. Theo Kafka Java Consumer API, poll/commit/seek/assignment nên do một poll thread điều phối; workers trao trạng thái qua bounded queue và có lifecycle khi rebalance.

### 11.8. Poison message và ordered stream

Nếu một order có ba transitions **CREATED → PAID → FULFILLED**, message PAID bị lỗi:

- **Ordered queue/message group:** thường nên dừng/retry PAID trước khi xử lý FULFILLED, vì bỏ qua PAID phá business order.
- **Concurrent delivery:** PAID có thể được đưa DLQ và các messages khác tiếp tục, nhưng state machine ở RDS phải phát hiện FULFILLED không hợp lệ nếu thiếu PAID.
- **DLQ replay:** không phát lại FULFILLED trước PAID theo thứ tự sai, trừ khi business logic đã dùng version checks/compensation.

**Không gắn tất cả orders vào cùng ordering key** chỉ để dễ giữ thứ tự: nó biến mọi đơn thành một luồng tuần tự duy nhất và gây head-of-line blocking. Partition theo **order_id/business aggregate** với đủ key diversity.

### 11.9. Retention là deadline xử lý, không phải chỉ là storage setting

Nếu backlog tăng đến **2 triệu messages** nhưng oldest unprocessed age gần **Kafka retention 24 giờ**, đội vận hành có thể mất dữ liệu sớm dù tốc độ xả backlog đang tốt hơn hôm qua.

Cần quan sát:

- Tuổi record chưa xử lý cũ nhất so với retention/expiry.
- Tốc độ xả backlog, projected time-to-zero và projected expiry.
- DLQ retention, retry schedule, visibility timeout.
- Dự phòng khi broker/consumer bị outage lâu.
- Có phương án **replay từ durable source** (outbox/RDS CDC/OSS) hay không.

Khi retention sắp hết, xử lý như một **data-loss incident có deadline**, không chỉ một cảnh báo capacity thông thường.

## 12. Spring Boot consumer: cấu hình và vòng đời xác nhận

### 12.1. Spring Boot với ApsaraMQ for Kafka

Một Spring Boot application dùng **spring-kafka** (phù hợp Spring Boot/Apache Kafka client version). Kafka broker đặt trong **ApsaraMQ for Kafka instance/VPC**, không hardcode SASL password trong source code.

~~~xml
<!-- Fragment pom.xml, phiên bản được quản lý bởi Spring Boot BOM. -->
<dependency>
  <groupId>org.springframework.kafka</groupId>
  <artifactId>spring-kafka</artifactId>
</dependency>
~~~

~~~yaml
# application.yml – ví dụ lab, thay endpoint và secret đúng instance.
spring:
  kafka:
    bootstrap-servers: kafka-broker-1.lab.internal:9092,kafka-broker-2.lab.internal:9092
    consumer:
      group-id: invoice-worker-lab
      enable-auto-commit: false
      auto-offset-reset: earliest
      max-poll-records: 100
      properties:
        max.poll.interval.ms: 300000
        session.timeout.ms: 45000
    listener:
      ack-mode: manual_immediate
      concurrency: 3
~~~

**Các giá trị chỉ minh họa:** Không dùng earliest cho production group hiện hữu mà chưa tính replay. **session.timeout.ms** có thể bị ràng buộc bởi broker/client protocol, phải kiểm tra giới hạn; không tùy tiện đặt 45 giây. **listener concurrency 3** tạo nhiều Kafka consumer threads/containers trong một application instance; với **4 Pods × 3 = 12 group members**, cần tương quan số Kafka partitions, không tưởng chỉ có bốn consumers.

### 12.2. Listener với manual acknowledgement

~~~java
// Ví dụ Java Spring Kafka theo API phổ biến; giả định có:
// OrderPaidEvent, InvoiceService, dependencies và imports tương ứng.
@Component
public class InvoiceKafkaListener {
    private final InvoiceService invoiceService;

    public InvoiceKafkaListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @KafkaListener(
        topics = "shop-order-paid-lab",
        groupId = "invoice-worker-lab")
    public void receive(
            ConsumerRecord<String, OrderPaidEvent> record,
            Acknowledgment acknowledgment) {
        OrderPaidEvent event = record.value();

        // processIdempotently thực hiện RDS transaction trong service bean.
        // Khi method trở về, transaction phải đã COMMIT thành công.
        invoiceService.processIdempotently(event);

        // Chỉ commit/ack offset sau durable business success.
        acknowledgment.acknowledge();
    }
}
~~~

**Không dùng đoạn này như production listener hoàn chỉnh**: cần cấu hình JSON deserializer/trusted types hoặc schema registry, error handler, rebalance behavior, telemetry, TLS/SASL, key validation và DLQ. Khi **processIdempotently** ném exception, listener không được ACK thành công; **Spring Kafka DefaultErrorHandler** phải được cấu hình có chủ đích để xử lý retry/backoff, seek/commit behavior và DLT.

**Giới hạn:** **Acknowledgment.acknowledge()** trong Spring Kafka là xác nhận theo **offset/partition**; không phải transaction đồng bộ với RDS. Nếu ack fail sau DB commit, record có thể redeliver và **idempotency** là lớp bảo vệ cuối.

### 12.3. Transactional service với unique event ID

~~~java
// Pseudocode gần Java thật; Repository/exception classifier chưa triển khai.
@Service
public class InvoiceService {
    private final InboxRepository inbox;
    private final InvoiceRepository invoices;

    @Transactional
    public void processIdempotently(OrderPaidEvent event) {
        // INSERT inbox (consumer_name, event_id) với PRIMARY KEY.
        // Nếu đã tồn tại, xác minh invoice/outcome và return.
        if (!inbox.tryInsertUnique("invoice-worker", event.eventId())) {
            ensurePreviouslyCompleted(event);
            return;
        }

        invoices.insertOnceByEventId(
            event.orderId(), event.eventId(), event.amount());
        // Transaction commit sau khi method thoát thành công.
    }
}
~~~

**Lưu ý về JPA/SQL:** Một INSERT vi phạm unique constraint có thể đánh dấu transaction hiện tại là rollback-only. Production không chỉ catch DataIntegrityViolationException rồi tiếp tục dùng cùng transaction; có thể cần INSERT IGNORE/database upsert được kiểm soát, nhánh transaction riêng hoặc đọc trạng thái đã xử lý theo mô hình repository phù hợp. **Không gọi tryInsertUnique là primitive có sẵn** trong Spring Data: đây là phương thức ứng dụng cần triển khai đúng semantics.

### 12.4. Kafka backpressure với pause/resume

Khi RDS lỗi tạm:

- Giảm **max.poll.records** hoặc listener concurrency trong một phạm vi có kiểm chứng.
- Với Spring Kafka **ConcurrentMessageListenerContainer**, container có API **pause()/resume()** theo version để tạm không phát thêm records cho listener, trong khi cơ chế poll/heartbeats vẫn được điều phối bởi container.
- Đừng gọi **Thread.sleep(600000)** trong Kafka listener để “đợi DB hồi”; có thể vượt max.poll.interval.ms và trigger rebalance.
- Nếu dùng offload async, phải giữ việc commit offset có thứ tự và thread-safety theo container APIs.

**Pause không phải commit.** Một partition bị pause vẫn còn backlog trên broker và offset retention vẫn áp dụng; pause kéo dài hơn retention có thể gây data gap khi resume.

### 12.5. Spring Boot với RocketMQ 5.x

SDK ApsaraMQ for RocketMQ 5.x cung cấp **PushConsumer** với MessageListener và **SimpleConsumer** với receive/acknowledge APIs. Dưới đây là **pseudocode khái niệm**, không phụ thuộc một SDK release cụ thể:

~~~java
// PSEUDOCODE: rà soát SDK 5.x, builder, credentials, endpoint.
RocketMQPushConsumer consumer = buildPushConsumer(
    endpointFromConfig,
    consumerGroupFromConfig,
    topicFromConfig,
    message -> {
        try {
            OrderPaidEvent event = decodeAndValidate(message.body());
            invoiceService.processIdempotently(event);
            return ConsumeResult.SUCCESS;   // Chỉ sau RDS commit
        } catch (TransientDownstreamException e) {
            return ConsumeResult.FAILURE;   // SDK/broker retry
        } catch (PermanentSchemaException e) {
            // Route/quarantine theo supported DLQ strategy;
            // không vô tình ACK để vứt bỏ message.
            return ConsumeResult.FAILURE;
        }
    });
~~~

**RocketMQ 5.x API/class thực** cần lấy từ documentation và Java SDK version đã chốt, không có class bắt buộc tên **RocketMQPushConsumer** hay helper **buildPushConsumer** trong mọi SDK. Trong code thật, class từ tài liệu như **PushConsumer**, **MessageListener**, **ConsumeResult** và **ClientServiceProvider** có vai trò tương ứng; cấu hình **consumer group, filter, credential provider, TLS/VPC endpoint** đúng sản phẩm.

### 12.6. SimpleConsumer polling pattern

~~~text
while running:
  available = permits.availablePermits()
  if available == 0:
      wait briefly, do not receive more
      continue

  batch = simpleConsumer.receive(
      maxMessages=min(available, configuredBatchLimit),
      invisibleDuration=p99ProcessingTimePlusMargin)

  for each message:
      acquire bounded permit
      try:
          processIdempotently(message)
          acknowledge only after business durable commit
      catch retryable:
          do not report success; let retry policy apply
      finally:
          release permit
~~~

Nếu xử lý batch song song, phải bảo đảm mỗi message có **receipt handle/ack context** riêng, invisible duration còn hiệu lực và worker không bị mất task khi Pod shutdown. Không dùng unlimited CompletableFuture list để gom hàng chục nghìn messages vào heap.

### 12.7. MNS polling pattern và receipt handle

~~~text
message = mnsQueue.receiveMessage(longPolling)
try:
    processIdempotently(message.body, event_id)
    mnsQueue.deleteMessage(message.receiptHandle)
except TemporaryFailure:
    # Không delete. Message trở lại Visible khi hết visibility.
    # Có thể ChangeMessageVisibility để gia hạn nếu job vẫn tiến triển.
except PermanentFailure:
    # Chuyển/quarantine theo workflow đã thiết kế và xác nhận bền.
    # Không silently delete để giấu lỗi.
~~~

Đây là **pseudocode**, không phải các methods cụ thể của một phiên bản Java MNS SDK. MNS **DeleteMessage bằng ReceiptHandle**, Kafka **commit offset**, RocketMQ 5.x **ACK/return consume result**: những thao tác này **không thể đổi tên qua lại** mà giữ nguyên semantics.

### 12.8. Graceful shutdown trên ACK/ECS

Khi Kubernetes rolling update/scale-in:

1. Nhận **SIGTERM** và chuyển readiness sang trạng thái không nhận công việc mới theo service.
2. **Stop/pause fetching** broker messages và không nhận batch mới.
3. Chờ in-flight tasks đang xử lý thành công hoặc vượt grace deadline.
4. Commit/ACK những messages thực sự đã durable processed.
5. Những messages chưa xong phải được broker **redeliver** theo retry/visibility policy.
6. Đóng Kafka consumer/RocketMQ client và HikariCP gọn.

~~~yaml
# Trích đoạn Kubernetes Deployment LAB, không phải manifest đầy đủ.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: invoice-worker
          image: registry.example.invalid/shop/invoice-worker:lab-v1
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
~~~

**Grace period 90 giây không tự bảo đảm xử lý xong** nếu event mất 5 phút. Cần chọn visibility/invisible duration, max processing time, bounded batch, app shutdown hooks và SDK close behavior đồng bộ. Trong trường hợp worker chết đột ngột, idempotency giải quyết redelivery.

### 12.9. Đối soát HTTP side effects

Đối với gửi email, nếu provider **đã gửi** nhưng response timeout, consumer không biết có nên gửi lại. Dùng:

- **notification_id/event_id** unique trong DB.
- Provider idempotency API khi có.
- Outbox worker với status và request ID.
- Nếu provider không có idempotency, thiết kế **at-least-once vs at-most-once business semantics** có chủ ý; không hứa exactly-once delivery chỉ nhờ broker.

Với payment, cần **giao thức idempotency/reconciliation của payment provider**, không chỉ dùng Redis lock hoặc Kafka key. Nếu API trả 503 khi provider đã capture, việc retry vô hạn có thể tạo nhiều khoản charge.

## 13. Autoscaling consumer trên ACK: HPA và custom queue metrics

### 13.1. CPU HPA không tự hiểu queue lag

ACK là dịch vụ Kubernetes managed của Alibaba Cloud. **Horizontal Pod Autoscaler (HPA)** theo CPU/memory có thể hữu ích khi consumer CPU-bound, nhưng không tự đọc được:

- Kafka consumer group lag per partition.
- RocketMQ consumer lag time/local buffer.
- MNS visible/invisible message counts.
- SLO oldest message age và RDS downstream headroom.

Nếu worker chờ RDS/HTTP (CPU thấp) trong khi backlog tăng, **CPU HPA sẽ không scale đúng**. Để scale theo queue metrics cần một **metrics adapter/external metrics provider** hoặc một giải pháp event-driven autoscaling tương thích (ví dụ **KEDA** triển khai và kiểm tra trong môi trường ACK). Đây là **thành phần bổ sung**, không nên khẳng định tất cả ACK clusters mặc định tích hợp sẵn mọi broker scaler.

### 13.2. Điều kiện để autoscaling có ích

**Một autoscaler chỉ nên scale đến mức capacity thực sự hữu ích**:

~~~text
maxUsefulKafkaConsumers = total assigned topic partitions
maxRDSConsumers         = floor(RDS write throughput budget / per-consumer rate)
maxBudgetConsumers      = giới hạn từ cost/resource quota
maxSafeConsumers        = min(maxUsefulKafkaConsumers,
                              maxRDSConsumers,
                              maxBudgetConsumers)
~~~

Đây là **mô hình khái niệm**. Với group subscribe nhiều topics/assignments, số consumer hữu ích phụ thuộc tổng partition assignments và distribution chứ không lấy một topic đơn. Với RocketMQ/MNS không có ràng buộc đúng bằng Kafka partition count, nhưng vẫn giới hạn bởi queues, key ordering và downstream.

### 13.3. Backlog-per-Pod scaling có rủi ro

Một rule thường được nghĩ đến:

\[
N_{\mathrm{desired}}
\approx \left\lceil\frac{B}{B_{\mathrm{target/pod}}}\right\rceil.
\]

Ví dụ backlog 60.000, muốn tối đa 5.000 messages/Pod → **12 Pods**. Nhưng rule này **không biết tốc độ xử lý**: 12 Pods mỗi Pod chỉ xử lý 100 msg/s sẽ xả chậm; nếu RDS chỉ chịu 300 msg/s thì 12 Pods có thể gây quá tải.

Một rule đầy đủ hơn phải xét:

- **Backlog growth rate** và deadline xả.
- Successful completion rate per healthy Pod.
- Kafka partition/ordering upper bound.
- Downstream quotas và observed p95.
- Startup warm-up time và rebalance overhead.
- Retry rate, DLQ growth và retention headroom.

### 13.4. Scale-up/scale-down stabilization

Theo dõi một window đủ dài thay vì thay replicas mỗi vài giây:

| Điều kiện | Hành vi autoscaler tham khảo |
| --- | --- |
| Backlog đang tăng 10 phút, worker CPU cao, downstream khỏe | Tăng 1–2 Pods từng đợt |
| Kafka rebalance diễn ra liên tục | Giữ replicas ổn định, điều tra |
| RDS error/latency tăng | Giảm/tạm đóng consumer fetch, xử lý bottleneck |
| Backlog gần 0 nhưng còn scheduled messages | Giữ min replicas nếu SLO yêu cầu |
| Backlog giảm và rất thấp 30 phút | Scale-in dần, drain safely |
| DLQ tăng do schema invalid | Dừng scale, sửa poison/producer schema |

**Số phút và Pods là ví dụ policy**, không phải thông số HPA mặc định. HPA behavior có thể cấu hình stabilization windows/rate limits; phải đo với broker client rebalances và workload.

### 13.5. KEDA hoặc external metrics: triển khai có điều kiện

Ví dụ thiết kế, không phải manifest cài đặt KEDA hoàn chỉnh:

~~~yaml
# PSEUDOCONFIG cho policy autoscale; không apply trực tiếp.
workload: invoice-worker
metric_source: kafka_consumer_group_lag
consumer_group: invoice-worker-lab
min_replicas: 2
max_replicas: 8
target_lag_per_replica: 3000
scale_out_cooldown: 120s
scale_in_stabilization: 600s
require_downstream_healthy: true
requires_kafka_partition_count_check: true
~~~

Khi sử dụng KEDA thực:

1. Kiểm tra **ACK Kubernetes version, KEDA version, scaler/provider support**, IAM/RAM và network reachability.
2. Cấu hình Kafka/RocketMQ metric adapter đúng type/credentials và group.
3. Tránh truyền password trong ScaledObject/plain YAML commit vào Git; dùng secret provider.
4. Test **lag zero, broker outage, high lag, rebalance, scale to zero** trước production.
5. Giới hạn maxReplicas theo **partitions, RDS connections, security groups và budget**.
6. Chọn minReplicas thích hợp nếu cold start/scale-to-zero làm vượt processing SLO.
7. Có cảnh báo khi metric provider unavailable: HPA có thể giữ hoặc thay đổi replicas theo policy, không tự đảm bảo desired capacity.

### 13.6. Mở rộng Flink consumer khác Spring worker

Nếu sự kiện được xử lý bởi **Realtime Compute for Apache Flink**, backpressure và scaling nằm ở **Flink operators/task parallelism, checkpoints/state rescaling và sink throughput**. Không dùng Pod HPA cho một managed Flink deployment như cho Spring Kafka listener. Với Flink phải xem:

- Source partitions, operator busy/backpressured/idle.
- Kafka offset lag, watermark, checkpoint alignment/duration.
- Keyed state skew, state TTL và savepoint compatibility.
- Resource CUs, resource queues và sink capacity.

**Một Kafka consumer group là source của Flink job** có thể cần scale Flink deployment, không phải tăng số Spring Boot Pods.

## 14. Monitoring, alerting và SLO cho event processing

### 14.1. Theo dõi năm lớp cùng lúc

~~~mermaid
flowchart LR
    P["Producer accept/reject rates"] --> DASH["Messaging health dashboard"]
    B["Broker throughput/storage/lag"] --> DASH
    C["Consumer active/inflight/retry"] --> DASH
    D["RDS/HTTP downstream latency"] --> DASH
    E["Business completion SLO"] --> DASH
    DASH --> ONCALL["SRE / Messaging / App / DBA on-call"]
~~~

| Lớp | Metrics cần có | Câu hỏi |
| --- | --- | --- |
| **Producer** | send success/error, latency, producer retry, msg size | Broker có nhận được events không? |
| **Broker** | ingress/egress, topic/group backlog, throttle, disk, quota | Broker có giữ events an toàn không? |
| **Consumer** | active members, in-flight, success/attempt rates, processing p95/p99, rebalance count | Handler có xử lý/ACK kịp không? |
| **Downstream** | RDS CPU/IOPS/locks, Hikari pending, HTTP 429/5xx, OSS TPS | Có bottleneck ngoài broker không? |
| **Business** | order→invoice age, email delivery, duplicate/missing side effects, DLQ count | Người dùng có nhận kết quả đúng hạn và đúng một lần không? |

### 14.2. Kafka metrics theo console và CloudMonitor

Theo **ApsaraMQ for Kafka CloudMonitor**:

- **Consumer group accumulation** và từng topic/partition lag.
- Producer/consumer message rates, network throughput.
- Instance CPU/disk/storage tùy instance type.
- Consumer group online count, rebalance details.
- Alert khi quota/disk pressure hoặc backlog tăng.

CloudMonitor data có **aggregation/refresh delay**; khi incident cần kiểm tra đúng timestamp/Region/group và xem consumer group detailed offsets. Một số metrics về lag dựa trên **committed consumer offset** nên có thể báo sai nghiệp vụ nếu code commit không đúng.

### 14.3. RocketMQ metrics theo Dashboard/ARMS

Theo **RocketMQ 5.x Dashboards (2026)**:

- **Ready message queue time**: chờ fetch.
- **Consumer lag time**: chờ xử lý/xác nhận hoàn tất.
- **PushConsumer local buffer queue size/bytes/wait time**.
- **DLQ messages per minute**, consume retry count, consumer rates.
- Topic/group metrics và phân bố theo client nếu được hỗ trợ.

Metrics có thể được xuất qua **Prometheus-compatible dashboards** hoặc sản phẩm quản trị liên quan tùy edition/Region. Không tự suy tất cả RocketMQ 4.x tên metric giống RocketMQ 5.x.

### 14.4. MNS và EventBridge metrics

| Nguồn | Quan sát |
| --- | --- |
| **MNS** | Active/Inactive message count, oldest age, Receive/Delete call success và queue retention |
| **EventBridge** | Event delivery success/fail, retry/exhausted, DLQ count, stream/task state |
| **Function Compute target** | Invocations, concurrency/throttling, duration, 4xx/5xx |
| **RDS target** | Connections, QPS, CPU, slow queries, locks |

Không lấy **ReceiveMessage calls/s** của MNS làm successful business completions; chỉ **DeleteMessage sau xử lý bền** mới gần với complete throughput. Tương tự EventBridge delivery thành công tới Kafka không chứng minh consumer downstream đã thực hiện side effect.

### 14.5. SLO theo tuổi message, không chỉ số lượng

Ví dụ SLO cho **invoice**:

~~~text
99% OrderPaid → InvoicePersisted within 60 seconds
99.9% OrderPaid → InvoicePersisted within 5 minutes
No confirmed duplicate successful invoice per event_id
No lost accepted OrderPaid events
DLQ messages reviewed within 30 minutes
~~~

Đây là **SLO học tập**, không phải cam kết dịch vụ Alibaba Cloud. Theo dõi histogram end-to-end từ producer event ID → RDS invoice write timestamp; nếu clock không được đồng bộ, cần dùng timestamps đáng tin/broker times để suy độ trễ.

**Lag=0** không đảm bảo SLO nếu consumer đã commit trước khi RDS insert; **latency=100ms** không đảm bảo business không tạo hóa đơn trùng nếu idempotency không đúng.

### 14.6. Alert matrix và action owner

| Trigger minh họa | Severity | Chủ sở hữu | Hành động |
| --- | --- | --- | --- |
| Oldest unprocessed message age > 60s trong 10 phút | P1 | App consumer owner | Inspect lag growth/latency |
| Kafka lag tăng > 100k trong 5 phút | P1/P2 | Messaging + app | Check producer spike/assignments |
| RocketMQ local buffer wait > 30s | P1/P2 | App owner | Check listener/threadpool/RDS |
| RDS p95/CPU cao khi consume rate tăng | P1 | DBA + app | Throttle, DB optimize |
| DLQ depth > 0 cho payment/invoice | P0/P1 | Business/on-call | Reconcile, stop unsafe retry |
| Kafka rebalance count tăng liên tục | P1/P2 | App/platform | Check poll interval/churn |
| Message age sắp vượt retention | P0 | Data/on-call | Mitigate data-loss deadline |
| EventBridge target delivery 429/5xx | P1/P2 | Integration team | Backoff, target capacity |
| MNS Invisible count lớn không giảm | P1/P2 | Worker team | Visibility timeout/failed deletes |

Ngưỡng là ví dụ, không thay alert definitions của hệ thống thật. Luôn có **time window, escalation, runbook link và on-call ownership**, tránh alert noisy do queue có scheduled messages hoặc traffic theo mùa.

### 14.7. Tracing và correlation ID

Message payload/envelope nên có:

~~~json
{
  "event_id": "evt-order-000123",
  "event_type": "OrderPaid",
  "schema_version": 2,
  "order_id": 123,
  "correlation_id": "req-8e2b",
  "event_time_utc": "2026-11-29T04:10:00Z"
}
~~~

Từ một event_id có thể trace:

~~~text
Orders API (COMMIT)
  → Outbox publisher (Broker ACK)
  → Kafka/RocketMQ delivery
  → Consumer attempt (count, error code, Pod)
  → RDS invoice COMMIT
  → Consumer ACK/commit
~~~

Không log raw token, địa chỉ, email hay payload PII không cần thiết. Correlation ID không phải secret, nhưng phải sanitize inputs và đặt retention theo chính sách dữ liệu.

### 14.8. Burn-rate và backlog trend

Đặt **SLO time budget** và theo dõi tỷ lệ messages vượt 60 giây trong rolling window. Một queue có backlog 100.000 nhưng consumer xả nhanh, oldest age 3 giây có thể ít đáng lo hơn queue chỉ 1.000 messages mà oldest đã **3 giờ**.

Vì vậy khi cảnh báo:

- Dùng **backlog count** để đo thể tích công việc.
- Dùng **oldest age / consumer lag time** để đo trải nghiệm và rủi ro retention.
- Dùng **backlog derivative** để biết xu hướng.
- Dùng **successful completion throughput** để biết khả năng phục hồi.
- Dùng **business correctness** để xác nhận work đã hoàn tất đúng.

## 15. Bảo mật, tính sẵn sàng và kiểm soát chi phí

### 15.1. Bảo mật đường đi producer–broker–consumer

~~~mermaid
flowchart LR
    API["ECS / ACK Producer"] --> VPC["VPC private endpoint"]
    VPC --> MQ["RocketMQ / Kafka / MNS"]
    MQ --> ACL["RAM / ACL / authentication"]
    ACL --> POD["ACK Consumer Pod"]
    POD --> RDS["RDS private endpoint"]
    MQ -. "CloudMonitor / audit" .-> SEC["Security + observability"]
~~~

Checklist:

1. Dùng **VPC/private endpoints**, đúng Region, VPC/vSwitch, route và security groups theo loại sản phẩm.
2. Cấu hình **SASL/SSL/TLS** ở Kafka khi được hỗ trợ; RocketMQ client credentials, TLS/endpoint theo edition; MNS request signature/RAM policy.
3. Không mở broker Internet endpoint/whitelist 0.0.0.0/0 chỉ để chữa network timeout.
4. Dùng **RAM least privilege**: producer có quyền publish vào đúng topic; consumer có quyền subscribe/receive; admin tạo/xóa topics là role khác.
5. Không hardcode AccessKey/SASL password hoặc database password trong Java/YAML/Git/SLS logs. Dùng Secrets Manager/ACK secrets/credential provider được duyệt.
6. Định nghĩa **DLQ security** riêng, vì DLQ có thể lưu raw message chứa PII.
7. Quản lý **message schema validation**, max payload size, encoding, compression, retention và topic access.
8. Theo dõi **ActionTrail/control-plane audit** khi thay topic/group/permissions/retention; với business audit phải dùng message trace và ứng dụng.

### 15.2. Consumer group là boundary nghiệp vụ, không phải IAM tự đủ

Consumer group giúp quản lý subscription/offsets/retries, nhưng **không tự thay permission**. Một team khác có credential đọc group/topic có thể tiếp cận dữ liệu nếu ACL/RAM không chặn. Thiết kế quyền:

| Identity | Quyền tối thiểu | Không nên có |
| --- | --- | --- |
| Orders API producer | Publish topic order-events | Delete topic, reset consumer offsets |
| Invoice consumer | Subscribe/read order-events, ghi RDS invoices | Read toàn database/customer PII |
| Analytics Flink service | Consume topic, write Hologres/OSS | Payment capture credentials |
| DLQ replayer | Read DLQ và publish có rate limit tới target | Admin broker toàn account |
| SRE operator | Read metrics/traces, scale deployment | DML tự do trên payment ledger |
| Security auditor | Read audit events theo scope | Decrypt raw payment payload không cần |

### 15.3. Data residency, masking và retention

- Không đưa **số thẻ thanh toán, password, token, hồ sơ khách hàng** nguyên vẹn vào message nếu downstream không cần.
- Dùng **schema contract**, payload encryption/tokenization khi cần.
- Message retention là một **chính sách dữ liệu**: có thể giữ raw payload nhiều ngày, không phải chỉ setting tối ưu storage.
- Với cross-Region routing, xem chính sách data residency/egress và yêu cầu compliance.
- Nếu gửi message tới DLQ, tuân thủ retention/xóa dữ liệu sau khi xử lý; có audit ai đọc/replay.
- Không coi Kafka topic compacted hoặc MNS expiry là cơ chế “right to erasure” đầy đủ cho các bản sao downstream.

### 15.4. Cost drivers theo dịch vụ

| Hạng mục | Kafka | RocketMQ | MNS | EventBridge |
| --- | --- | --- | --- | --- |
| Broker/instance specification | Có thể theo instance capacity/edition | Theo instance/edition/quota | Theo tính phí request/storage tùy sản phẩm | Theo event/delivery/task và loại tích hợp |
| Message count/throughput | Ingress/egress và quota | Message processing/storage và instance limits | Send/receive/delete calls | Events ingested/delivered |
| Partition/queue count | Resource/metadata/throughput | Queue/group/consumer overhead | Queue count/API activity | Rules/streams/targets |
| Retention | Broker disk/storage | Broker retained message storage | Message retention | Replay/DLQ storage tùy target |
| Retries | Extra consumption/network/CPU | Retry deliveries + DLQ | Extra receive requests | Retry attempts và target calls |
| Cross-zone/cross-region | Network/DR | Network/DR | Network/data transfer | Cross-region routing |
| Consumers on ECS/ACK | Compute Pods, network, logs | Tương tự | Tương tự | Target/Function Compute cost |

**Không gán một mức giá cố định cho mọi Region/edition**. Giá Alibaba Cloud thay đổi theo instance class, billing mode, throughput quota, traffic, storage và dịch vụ. Cần dùng pricing calculator/billing console thực, tách broker bill khỏi ECS/ACK/RDS/CloudMonitor/ARMS/SLS.

### 15.5. Hidden costs khi scale vội

~~~text
Initial:
  4 consumer Pods × 1 CPU request
  Kafka topic 8 partitions
  RDS can handle 2,000 writes/s

Emergency scaling:
  32 consumer Pods × 1 CPU request
  Only 8 assigned partitions, 24 Pods mostly idle
  Hikari pools / logging / networking cost tăng
  RDS quota vẫn 2,000 writes/s

Net gain can be ≈ 0, net cost increases.
~~~

Con số giả định. **TCO của backlog incident** gồm:

\[
C_{\mathrm{total}}
=C_{\mathrm{broker}}+C_{\mathrm{consumer\ compute}}
+C_{\mathrm{network}}+C_{\mathrm{logs}}
+C_{\mathrm{downstream}}+C_{\mathrm{retries/DLQ}}.
\]

Cost guardrails:

- Tags **project, environment, owner, costcenter** cho broker/consumer deployments.
- Giới hạn **maxReplicas**, burst concurrency, Hikari max connections.
- Đặt alert chi phí và capacity, theo dõi retained bytes/consumer lag.
- Dừng lab workers, release tài nguyên theo quyền sở hữu và retention policy.
- Chỉ tăng partition/broker class khi profile chứng minh cần.
- Kiểm tra log ingestion: log từng message ở 10.000 msg/s có thể tạo SLS bill lớn và PII exposure.

### 15.6. Availability không tương đương lossless event processing

Broker high availability, multi-zone ECS/ACK và RDS multi-zone nâng uptime, nhưng vẫn có thể mất business event do:

- Producer không kiểm tra send result.
- DB commit không có outbox, publish MQ lỗi.
- Consumer ACK/commit trước business transaction.
- Retention hết trước khi backlog được xả.
- Retry exhausted và DLQ bị tắt.
- DLQ replay bỏ sai hoặc không có operator.
- Schema/parser silently drop invalid records.

Để có business reliability, cần **producer durable acceptance, consumer idempotency, retry/DLQ và reconciliation**, không chỉ mua thêm AZ.

## 16. Runbook xử lý backlog tăng trong production

### 16.1. Mục tiêu và mức độ ưu tiên

**Mục tiêu số một là không mất dữ liệu hoặc tạo side effects trùng.** Sau đó là phục hồi SLO và giảm backlog. Với một hệ thống đơn hàng:

| Priority | Hạng mục | Nguyên tắc |
| --- | --- | --- |
| P0 | Payment/inventory correctness | Không ACK sai hoặc replay trùng |
| P1 | Retention/deadline data loss | Giữ nguồn bền, phục hồi trước expiry |
| P1 | Downstream outage | Giảm ingest/consume rate để bảo vệ RDS |
| P2 | Email/analytics freshness | Xả backlog trong window cho phép |
| P2 | Chi phí/scale | Scale đúng bottleneck |

### 16.2. Phân vai

| Role | Trách nhiệm |
| --- | --- |
| Incident Commander | Chọn mitigation, GO/NO-GO, timeline |
| Messaging operator | Broker/quota/lag/retention, group/partition details |
| App consumer owner | Concurrency, ACK/idempotency, deployments/retries |
| DBA/Downstream owner | RDS/API TPS, locks, HTTP limits |
| Data/Business owner | Reconcile accepted vs processed events, DLQ |
| SRE/Platform | ACK HPA, monitoring, cost/rate limits |
| Security owner | Credentials/ACL/PII, audit nếu cần |

### 16.3. Mười hai bước incident response

1. **Xác nhận hiện tượng:** backlog count và oldest age tăng bao lâu? Một group hay toàn instance?
2. **Ghi scope:** Region, instance, topic, consumer group, phiên bản SDK, timestamp UTC, earliest affected event.
3. **Đánh giá data-loss deadline:** retention còn bao lâu, DLQ enable chưa, accepted events có durable source khác không?
4. **Đo rates:** producer accepted rate, consumer successful completion rate, retries và DLQ.
5. **Kiểm tra broker:** errors, quota/throttle, CPU/disk/network, partition distribution.
6. **Kiểm tra consumer:** active members, Kafka rebalance, RocketMQ local buffer, MNS invisible count; CPU/GC/threads.
7. **Kiểm tra downstream:** RDS SQL/locks/Hikari, email API/FC 429, network latency.
8. **Phân loại nguyên nhân:** spike, consumer-bound, broker-bound, downstream-bound, poison, skew/rebalance.
9. **Chọn mitigation nhỏ nhất:** throttling/pausing, fix poison/schema, repair downstream, then scale appropriately.
10. **Theo dõi hiệu quả:** lag derivative âm, oldest age giảm, completion throughput tăng, p95 và RDS không suy giảm.
11. **Reconcile business:** số event accepted vs invoice/payment rows vs DLQ/pending; xử lý duplicates.
12. **Post-incident:** rollback config tạm, cập nhật capacity model, retry budget, alerts và cost report.

### 16.4. Khi downstream RDS đang quá tải

**Không tăng workers ngay.**

1. Giới hạn fetch concurrency và RDS write permits.
2. Giữ messages trong broker (trong phạm vi retention), không fetch quá nhiều vào local unbounded queue.
3. Đo slow queries/locks và chọn SQL/index fix hoặc scale RDS được phép.
4. Tách work critical và optional; email/analytics có thể xử lý sau payment.
5. Giảm retries và thêm jitter; tránh 429/503 storms.
6. Khi RDS hồi phục, nâng dần consumption rate, quan sát p95/CPU/locks.
7. Chỉ đóng incident khi queue age và business correctness đạt SLO.

### 16.5. Khi Kafka lag tăng do rebalance

Kiểm tra:

- Rebalance details trong ApsaraMQ console; số lần và lý do.
- HPA/Pod autoscaler có dao động 5→20→5 Pods liên tục không.
- Batch processing có vượt max.poll.interval.ms không.
- Heartbeat/network giữa Pod và broker có timeout không.
- Consumer member IDs, startup/shutdown, assignor/protocol compatibility.

Mitigation:

1. Giữ replicas ổn định và giảm batch/blocking handler.
2. Chỉnh **max.poll.records, deadlines, poll thread/offload** đúng client.
3. Dùng static membership/cooperative rebalance **chỉ nếu version/protocol hỗ trợ** và đã test.
4. Xác nhận partitions được giao trở lại và offsets không bị reset sai.
5. Theo dõi duplicate deliveries/idempotency sau rebalance.

### 16.6. Khi RocketMQ ordered message bị kẹt

Nếu một **message group** hot bị một poison message chặn:

- Tìm message bằng **trace/message ID/order business key**.
- Xác định lỗi permanent hay transient.
- Không chỉ tăng PushConsumer threads; ordered group có giới hạn serial.
- Sửa schema/side effect hoặc chọn **DLQ/recovery theo policy** có giám sát.
- Nếu bỏ qua event, phải có business owner chấp nhận tác động và state correction.
- Sau repair, đo oldest ready/consumer lag time và kết quả các transitions theo thứ tự.

### 16.7. Khi MNS Invisible count cao

1. Xem số Receive và DeleteMessage; có delete failure không?
2. So processing time p95/p99 với visibility timeout.
3. Nếu timeout quá ngắn, messages có thể redeliver và tăng duplicate work.
4. Nếu quá dài, worker crash làm message bị hidden lâu.
5. Cấu hình ChangeMessageVisibility đúng khi long-running tasks; không gia hạn vĩnh viễn.
6. Kiểm tra receipt handle hiện hành; không delete theo message ID.
7. Xem oldest age và retention, xác minh successful business completions.

### 16.8. Khi EventBridge target lỗi

- 429/503: target rate limit/circuit breaker, backoff và target capacity.
- 401/403: IAM/credential, không retry vô hạn.
- Message/schema mismatch: transform/validation, dùng DLQ/quarantine.
- Fault tolerance allowed + không DLQ: có thể discard sau retry; đánh giá data loss.
- Fault tolerance prohibited: stream blocked, cần khôi phục task/config.
- Nếu target Kafka/RocketMQ, kiểm tra **downstream consumer lag** riêng; EventBridge send success chỉ kết thúc hop đầu.

### 16.9. Rollback khi scale thất bại

Nếu tăng từ 6 lên 24 consumer Pods làm RDS latency xấu:

1. **Stop autoscale oscillation**; giữ desired replicas theo change owner.
2. Giảm bounded concurrency/Pod, ramp-down Pods có graceful drain.
3. Không kill Pods đang làm payment transaction ngoài deadline/chính sách.
4. Đo lại RDS p95, locks, max connections và message success rate.
5. Khi ổn, chọn tối ưu SQL/batch/RDS resource trước scale lại.
6. Không reset Kafka offsets để xóa backlog “cho đẹp”.
7. Postmortem thông số before/after và số business events affected.

### 16.10. Incident communication

Một bản tóm tắt cần nêu:

~~~text
UTC start:                 2026-11-29T04:00:00Z (example)
Affected group:            invoice-worker
Broker:                    ApsaraMQ for Kafka lab
Producer rate:             8,000 msg/s
Successful completion:     5,000 msg/s
Backlog now:               1,200,000 records
Oldest unprocessed age:    8 minutes
Downstream issue:          RDS p95 2.5s, Hikari pending high
Mitigation:                pause optional group, SQL fix, bounded ramp
Retained/event loss risk:  within window; monitor oldest age
DLQ risk:                  0 messages currently, not proof no loss
Current writer/ACK policy: ack after durable idempotent transaction
Next gate:                 rate > arrival, age decrease and ledger matches
~~~

Các số hoàn toàn minh họa. Không báo “resolved” chỉ vì backlog giảm nếu vẫn còn invoices missing hoặc DLQ poison messages không được xử lý.

## 17. Bài thực hành: đo backlog và mở rộng consumer xử lý đơn hàng

### 17.1. Phạm vi và điều kiện an toàn

Lab có thể chạy trên **ApsaraMQ for Kafka hoặc ApsaraMQ for RocketMQ** được cấp quyền, cùng **Spring Boot consumer** trên ECS/ACK và RDS MySQL **lab**. Nếu không có môi trường cloud/budget, hãy lập **sơ đồ, pseudocode, bảng quan sát dự kiến và câu trả lời tình huống**, không bắt buộc tạo tài nguyên có phí.

**Không được:** phát traffic test vào topic production, reset offset của group đang dùng, xóa broker messages, giảm retention làm mất dữ liệu thật, tăng partitions không có approval, kill RDS/broker production, hoặc chạy job thanh toán thật.

Mục tiêu:

| Mục tiêu | Giá trị giả định |
| --- | --- |
| Producer baseline | 100 msg/s |
| Producer burst | 600 msg/s trong 3 phút |
| Consumer baseline | 3 instances × 100 successful msg/s |
| Initial backlog | 0 |
| Max message age mong muốn | Dưới 60 giây khi ổn định |
| Idempotency | Một event_id tạo tối đa một invoice |
| Allowed DLQ | Chỉ messages malformed cần operator xem |
| Broker retention | Dài hơn toàn bộ test + recovery budget |
| RDS | Thử trên database riêng, không dùng payment thật |
| Cleanup | Chỉ release resources lab có owner |

### 17.2. Kiến trúc lab

~~~mermaid
flowchart LR
    GEN["Synthetic OrderPaid producer"] --> TOPIC["Kafka topic / RocketMQ topic LAB"]
    TOPIC --> GROUP["Consumer group invoice-worker-lab"]
    GROUP --> A["Consumer Pod A"]
    GROUP --> B["Consumer Pod B"]
    GROUP --> C["Consumer Pod C"]
    A --> RDS["RDS MySQL shop_lab"]
    B --> RDS
    C --> RDS
    GROUP --> DLQ["DLQ / quarantine LAB"]
    TOPIC --> MON["CloudMonitor + App metrics"]
    RDS --> MON
~~~

**Đừng dùng Kafka và RocketMQ cùng lúc trong một phép đo rồi so throughput như thể cùng API.** Chọn một broker trước, ghi version/instance spec/topic partitions, rồi có thể làm lab so sánh thứ hai với điều kiện giống nhau.

### 17.3. Nhiệm vụ A — Chọn broker và ghi giới hạn

| Thuộc tính | Giá trị cần điền |
| --- | --- |
| Service | ApsaraMQ for Kafka hoặc RocketMQ 5.x |
| Region/VPC/private endpoint | ... |
| Instance type/quotas | ... |
| Topic | shop-order-paid-lab |
| Kafka partitions / RocketMQ message groups | ... |
| Consumer group | invoice-worker-lab |
| Retry mode | Push/Simple hoặc Kafka handler/DLT |
| Ordered/concurrent | ... |
| Retention | ... |
| DLQ | ... |
| Consumer SDK version | ... |
| RDS capacity | ... |
| Budget/owner | ... |

Với Kafka topic lab, ví dụ **6 partitions** cho phép so **1, 2, 3, 6, 8** members trong cùng group; với 8 members có thể có hai consumers idle. Với RocketMQ ordered topic, có thể thử nhiều **order_id/message groups** khác nhau để đo hiệu quả phân tải.

### 17.4. Nhiệm vụ B — Tạo RDS lab tables và seed events

Trên **MySQL lab**:

~~~sql
CREATE DATABASE IF NOT EXISTS shop_messaging_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE shop_messaging_lab;

CREATE TABLE consumer_inbox (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE invoice_lab (
  invoice_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  event_id VARCHAR(120) NOT NULL,
  amount DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (invoice_id),
  UNIQUE KEY uk_event (event_id)
) ENGINE=InnoDB;
~~~

Ví dụ JSON events:

~~~jsonl
{"event_id":"evt-101","order_id":101,"event_type":"OrderPaid","amount":"250000.00","currency":"VND"}
{"event_id":"evt-102","order_id":102,"event_type":"OrderPaid","amount":"180000.00","currency":"VND"}
{"event_id":"evt-102","order_id":102,"event_type":"OrderPaid","amount":"180000.00","currency":"VND"}
{"event_id":"evt-bad-1","order_id":null,"event_type":"OrderPaid","amount":"abc","currency":"VND"}
~~~

**Dòng thứ ba duplicate event_id** để kiểm idempotency. **Dòng thứ tư malformed** để thử quarantine/DLQ; không được tạo invoice sai hoặc làm mất cả queue vì poison message. Tất cả là dữ liệu giả.

### 17.5. Nhiệm vụ C — Bật metrics và baseline

1. Tạo Spring Boot consumer với bounded concurrency và idempotent RDS transaction.
2. Ghi Kafka group/offset commit policy hoặc RocketMQ consumer type/ACK.
3. Chạy ở **100 msg/s trong 5 phút** (lab, giới hạn traffic).
4. Ghi send ack rate, success processing rate, p50/p95/p99, backlog count/age, RDS CPU/locks.
5. Kiểm tra một bản ghi **invoice_lab** cho mỗi event_id hợp lệ.
6. Gửi lại evt-102, xác minh không tạo invoice thứ hai.
7. Gửi evt-bad-1, xác minh được phân loại/lưu quarantine theo policy và không silently discard.

Một bảng nộp:

| Metric | Baseline |
| --- | --- |
| Produced/s | Điền |
| Durable processed/s | Điền |
| Consumer members | Điền |
| Backlog (count) | Điền |
| Oldest age (seconds) | Điền |
| RDS writes/s | Điền |
| Hikari pending | Điền |
| Processing p95 (ms) | Điền |
| Retry attempts/s | Điền |
| DLQ messages | Điền |
| Duplicate invoice count | Kỳ vọng 0 |

### 17.6. Nhiệm vụ D — Tạo backlog có kiểm soát

Trong môi trường lab, tăng producer lên **600 msg/s trong 3 phút** trong khi consumers chỉ xử lý **300 msg/s**.

\[
B_{\mathrm{new}}
\approx(600-300)\times180=54{,}000\ \mathrm{messages}.
\]

Quan sát:

- Broker accept rate có thực 600/s hay đã bị throttle?
- Consumer successful rate có 300/s hay tụt vì RDS pressure?
- Backlog count/oldest age có tăng đúng xu hướng không?
- Kafka per-partition lag có phân bố đều không?
- RocketMQ local buffer và consumer lag time thay đổi thế nào?
- DLQ/retry có tăng, làm kết quả khác tính toán không?

**Không kỳ vọng đúng chính xác 54.000** nếu producer send fails, retries, partition imbalance, broker buffering hoặc consumer capacity dao động.

### 17.7. Nhiệm vụ E — Scale consumer Pods khi downstream còn khỏe

Với Kafka **6 partitions** và RDS lab đủ capacity:

1. Chạy 1 consumer member, ghi successful msg/s.
2. Tăng 2 members, đo cùng workload.
3. Tăng 3 rồi 6 members, theo dõi rebalance count và per-partition lag.
4. Tăng lên 8 members, xác minh có idle members và throughput không tăng theo tỉ lệ 8/6.
5. Ghi RDS CPU, Hikari pending và p95 trong mỗi bước.
6. Scale về số members có hiệu quả, graceful drain.

Với RocketMQ: thay bằng tăng **PushConsumer client replicas/concurrency**, so ready queue time, consumer lag time và local buffer. Thử ordered message groups khác nhau; không tăng số threads rồi mặc định một hot group sẽ song song được.

### 17.8. Nhiệm vụ F — Mô phỏng downstream chậm

**Không cố tình làm hỏng RDS production.** Trong lab, thêm delay giả lập an toàn vào handler:

~~~java
// PSEUDOCODE cho latency injection ở test profile duy nhất.
if (testProfileEnabled && event.shouldDelay()) {
    Thread.sleep(150);
}
processIdempotently(event);
~~~

So kết quả trước/sau delay:

- Consumer p95 tăng; successful completions/s giảm.
- Backlog count và oldest age tăng.
- Kafka max.poll.interval.ms có bị chạm ở batch synchronous không?
- RocketMQ local buffer/visibility có tạo redeliver không?
- MNS Invisible messages có trễ quá timeout không?

Sau đó thử **bounded concurrency/semaphore** thay vì mở rộng Pod vô hạn. Giải thích vì sao tăng Pods lúc RDS bị bão hòa có thể giảm reliability.

### 17.9. Nhiệm vụ G — Poison message, retry và DLQ

1. Gửi **evt-bad-1** với amount không thể parse; ghi permanent error type.
2. Chọn retry budget nhỏ trong lab và cấu hình DLQ khi nền tảng hỗ trợ.
3. Quan sát attempt count, backoff/visibility, DLQ entry.
4. Xác minh các events hợp lệ khác vẫn được xử lý hoặc có giải thích nếu ordered group bị chặn.
5. Sửa payload/schema trong test, đưa message ra khỏi DLQ qua **replay tool** có giới hạn.
6. Xác minh đúng một business side effect, không double invoice.
7. Ghi DLQ retention/permissions và replay audit.

Không sửa trực tiếp message broker production để “chứng minh” DLQ chạy; đủ dùng lab với schema lỗi giả.

### 17.10. Nhiệm vụ H — Consumer crash và duplicate delivery

Chỉ ở lab:

1. Consumer nhận **evt-103**, RDS transaction commit thành công.
2. Mô phỏng disconnect/ACK timeout trước khi broker nhận confirm.
3. Khi broker redeliver, handler truy inbox event_id và xác minh invoice đã có.
4. ACK/commit sau khi xác nhận duplicate đã xử lý đúng.
5. So invoice_lab count và amount trước/sau.

**Không hứa exact timing của redelivery**: Kafka cần rebalance/offset commit behavior; RocketMQ retry phụ thuộc consumer policy; MNS phụ thuộc visibility timeout. Từng service có deadline khác.

### 17.11. Nhiệm vụ I — Tính drain time

Giả sử cuối burst còn backlog 54.000; producer trở về **100/s**, scaled consumers đạt **600 successful msg/s**:

\[
T_{\mathrm{drain}}
\approx\frac{54{,}000}{600-100}
=108\ \mathrm{s}.
\]

Người học so số **108 giây theo mô hình** với thời gian thực tế, rồi giải thích sai lệch do rebalance, warm-up, retries, broker I/O hoặc RDS locks.

Nếu scaled consumers chỉ đạt **100/s**, backlog không giảm dù CPU có thể thấp. Nếu producer tiếp tục **700/s** trong lúc consumer tối đa 600/s, backlog vẫn tăng.

### 17.12. Nhiệm vụ J — MNS visibility hoặc RocketMQ SimpleConsumer

Chọn một trong hai bài tùy dịch vụ có sẵn:

**MNS:**

- Tạo queue lab, visibility timeout ngắn hơn thời gian xử lý giả lập.
- ReceiveMessage, đợi timeout, kiểm tra redelivery và receipt handle mới.
- Dùng ChangeMessageVisibility đúng khi job đang tiến triển; DeleteMessage sau success.
- Ghi Visible/Invisible counts, duration, duplicate handling.

**RocketMQ SimpleConsumer:**

- Receive với invisible duration trong giới hạn sản phẩm.
- Nếu chưa ACK khi hết invisible duration, ghi redelivery.
- Chỉnh batch size theo bounded worker slots; đảm bảo ACK sau commit.
- So với PushConsumer local buffer và listener concurrency.

### 17.13. Nhiệm vụ K — Thiết kế autoscaling ACK

Không cần cài KEDA nếu không có quyền; chỉ cần policy:

~~~yaml
# Bản thiết kế, không apply trực tiếp.
queue_metric: kafka_group_lag_and_oldest_age
min_consumer_pods: 2
max_consumer_pods: 6
scale_up_if:
  backlog_growth_positive_for: "5m"
  rds_healthy: true
  consumer_cpu_high_or_queueing_high: true
scale_down_if:
  backlog_near_zero_for: "30m"
  no_inflight_critical_work: true
protect:
  kafka_partitions: 6
  graceful_drain: true
  max_rds_connections: "within-approved-budget"
~~~

Người học giải thích:

- Vì sao **minReplicas=2** nếu có SLO cold start.
- Vì sao **maxReplicas=6** cho topic 6 partitions.
- Vì sao cần downstream health guard.
- Khi nào dùng **CPU HPA** và khi nào cần **external/custom metrics adapter/KEDA**.
- Vì sao không cần scale thêm nếu lag giảm nhanh trong retention.

### 17.14. Nhiệm vụ L — Quan sát chi phí và cleanup

| Hạng mục | Quantity | Pricing input | Estimated cost |
| --- | --- | --- | --- |
| Broker instance/topic | Điền | Region, edition, throughput/storage | Điền |
| Consumer ACK Pods | Pod-hours/CPU/RAM | ACK worker/ECS cost | Điền |
| RDS lab | Instance-hours/IOPS/storage | RDS pricing | Điền |
| Data transfer | GB/Region | Network pricing | Điền |
| CloudMonitor/ARMS/SLS | Metrics/log volume | Product bill | Điền |
| Retry/DLQ/storage | Messages, days | Broker/queue pricing | Điền |

Sau test, chỉ dừng/release **topic, group, Pods, RDS và metrics resources thuộc lab có ownership rõ**. Không xóa event data hoặc queue shared khác. Kiểm tra billing console vì stop consumer Pods **không tự ngừng broker instance charges**.

### 17.15. Tiêu chí nộp bài

| Deliverable | Tiêu chí |
| --- | --- |
| Sơ đồ kiến trúc | Có producer/broker/group/Pods/RDS/DLQ |
| Công thức capacity | Arrival, service, backlog, drain |
| Baseline/load results | Số liệu thật hoặc ghi rõ giả lập |
| Kafka/RocketMQ/MNS semantics | Commit/ACK/visibility đúng dịch vụ |
| Scaling benchmark | Before/after Pods và downstream metrics |
| Retry/DLQ | Event malformed, attempts, replay audit |
| Idempotency | Không double invoice sau duplicate/ACK failure |
| Monitoring | Lag count/age, completion, errors, p95, DLQ |
| Autoscaling policy | Có partition/quota/downstream/cost guards |
| Cleanup | Tài nguyên có owner, không phá production |

**Nếu không có tài khoản cloud**, báo cáo cần nêu mọi giá trị theo mô hình là **expected/simulated**, không gọi chúng là kết quả load test trên Alibaba Cloud.

## 18. Case study: backlog đơn hàng tăng trong đợt sale

### 18.1. Bối cảnh

Website của cửa hàng nhận lượng đơn lớn trong một chiến dịch:

~~~text
Normal period:
  Producer 2,000 OrderPaid messages/s
  Invoice consumer group 8 Kafka partitions
  4 ACK consumer Pods
  Durable invoice processing capacity 3,000/s

Sale spike for 20 minutes:
  Producer 5,000 messages/s
  Consumer processing capacity drops to 3,000/s
  RDS p95 rises due to batch invoices and index contention
~~~

Sau 20 phút, backlog mô hình:

\[
B=(5{,}000-3{,}000)\times1{,}200
=2{,}400{,}000\ \mathrm{messages}.
\]

**Tất cả số liệu trong case study là giả định.** Cần xác minh broker đã accepted đủ messages, không có producer send fails, và retention còn đủ trước khi dùng backlog calculation làm bằng chứng an toàn.

### 18.2. Một phương án sai

Operator thấy Kafka lag tăng và lập tức:

1. Scale **4 → 32 Pods**.
2. Tăng Hikari maximum pool size từ 16 lên 64 mỗi Pod.
3. Đổi max.poll.records từ 500 lên 5.000.
4. Tăng retry count của email/HTTP target.

**Hậu quả có thể xảy ra:**

- Chỉ có **8 partitions**, nên tối đa khoảng 8 consumer members active trên topic trong group; nhiều Pods idle.
- Hàng trăm Hikari connections đến RDS tạo connection storm.
- Batch quá lớn kéo dài poll, tăng rebalance và heap pressure.
- Retries tăng khi RDS/HTTP tiếp tục chậm.
- Consumer lag không giảm, Kafka retention clock vẫn chạy.

Vì vậy **scale count không phải công tắc “xả backlog nhanh”**.

### 18.3. Điều tra đúng

Dashboard cho thấy (giả định):

| Chỉ số | Trước sale | Trong sự cố | Hướng diễn giải |
| --- | --- | --- | --- |
| Producer msg/s | 2.000 | 5.000 | Burst thật |
| Consumer durable msg/s | 3.000 | 3.000 | Capacity giữ ngang |
| Kafka group lag | 0 | 2,4 triệu | Tăng 2.000/s |
| Active Kafka partitions | 8 | 8 | Partition cap |
| Consumers | 4 | 4 | Có thể thử tăng tối đa 8 |
| RDS CPU | 50% | 95% | Sink gần bão hòa |
| RDS SQL p95 | 50ms | 900ms | Query/index/locks cần xử lý |
| ACK worker CPU | 40% | 32% | Không chủ yếu CPU-bound |
| Hikari pending | 0 | Cao | RDS bottleneck |
| Kafka rebalances/hour | 1 | 1 | Chưa phải vấn đề chính |
| DLQ | 0 | 0 | Không chứng minh mọi event đúng |

**Kết luận:** Nút nghẽn chính là **RDS invoice write path**, không phải thiếu consumers thuần túy.

### 18.4. Biện pháp khắc phục có kiểm soát

1. **Giữ replicas ổn định** trong khi điều tra; hạn chế Hikari/worker concurrent transactions.
2. Tối ưu SQL insert/upsert, index unique theo event ID, giảm lock contention.
3. Tách nhóm **invoice payment-critical** khỏi notification analytics nếu chưa tách.
4. Khi RDS có capacity, tăng consumer Pods **4→6→8** từng đợt, theo dõi consumer completion và DB p95.
5. Không vượt Kafka partition upper bound nếu không có chiến lược tăng partition được phê duyệt.
6. Áp rate limiting/backoff để không làm nổ retries khi RDS tắc.
7. Kiểm tra retention headroom; nếu có nguy cơ hết hạn, ưu tiên giữ durable source và kích hoạt incident data protection.
8. Sau xử lý, chạy **reconciliation**: accepted OrderPaid events, inbox records và invoices persisted.

### 18.5. Tính thời gian phục hồi sau tối ưu

Giả sử sau sale:

~~~text
Producer trở lại:       2,000/s
New safe consumer rate:  8,000/s (after DB optimization)
Net drain rate:          6,000/s
Backlog:                 2,400,000
Estimated drain:         400 seconds ≈ 6 min 40 sec
~~~

Nhưng nếu RDS sau tối ưu chỉ thực tế cho **4.000/s**, thời gian xả:

\[
T_{\mathrm{drain}}
=\frac{2{,}400{,}000}{4{,}000-2{,}000}
=1{,}200\ \mathrm{s}=20\ \mathrm{phút}.
\]

**Điểm quan trọng:** Phải đo **new safe consumer rate sau tối ưu**; không dùng theoretical rate của 8 Pods như đã đạt được. Nếu message lag/oldest age vẫn tăng hoặc retry amplification có mặt, cần tính lại.

### 18.6. Khi một partition vẫn hot

Giả sử topic 8 partitions nhưng **partition 3 chứa 65% events** do producer key luôn dùng một **shop_id=42**:

- Tăng 8 consumer members vẫn để partition 3 xử lý nặng hơn các partitions khác.
- Nếu cần per-order ordering, producer nên key theo **order_id** thay vì shop_id khi business rules cho phép.
- Việc đổi producer key/partition count trong stream có dữ liệu cũ có thể ảnh hưởng ordering; cần tạo versioned topic hoặc migration plan phù hợp.
- Nếu không thể phân tán vì business cần strict global order, phải chấp nhận serial capacity hoặc thiết kế lại aggregate.

**Không đổi key/hash ngay giữa đợt sale** chỉ để giảm lag, vì có thể tạo out-of-order events trong lifecycle đơn hàng.

### 18.7. Postmortem

| Nội dung | Dữ liệu cần lưu |
| --- | --- |
| UTC start/end incident | Đúng mốc timestamps |
| Topic/group/Region/instance | Resource IDs không chứa secrets |
| Peak backlog/count and age | Per partition, group totals |
| Producer accepted vs failed | Thống kê và audit |
| Successful completions / retry attempts | Phân biệt thành công và thử |
| Root cause | RDS p95/locks/throughput vs partition skew |
| Changes made | Pods, Hikari, SQL, quota, retry settings |
| Before/after SLO | OrderPaid → InvoicePersisted p95/p99 |
| DLQ/poison events | Đã sửa và replay chưa? |
| Duplicate/missing invoices | Business reconciliation |
| Costs | ACK/EC2 equivalent, broker, RDS, logs |
| Follow-up | Partition design, load test, autoscaling limits |

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Thấy lag tăng là tăng Pod ngay | Thêm tải DB/quota, tăng bill | Profile bottleneck và downstream trước |
| Tưởng broker queue là vô hạn | Message hết retention/data loss | Monitor age và retention headroom |
| Chỉ nhìn số messages tồn | Bỏ qua một message 3 giờ chưa xử lý | Kết hợp lag count + oldest age |
| Coi Kafka offset commit là nghiệp vụ đã hoàn tất | Có thể ACK trước RDS commit | Commit sau durable idempotent transaction |
| Poll xong bỏ records vào unbounded executor | OOM/visibility timeout | Bounded worker queue và backpressure |
| Giữ Kafka listener block hơn max.poll.interval | Rebalance storm | Giảm batch, offload đúng semantics |
| Tăng consumer group thay vì member cùng group | Mỗi group đọc messages riêng | Tăng members có partition assignment |
| Kafka 4 partitions chạy 40 consumers | 36 consumers idle | Sizing theo partitions và CPU |
| Tăng partitions mà không kiểm tra ordering | Cùng key có thể đổi partition | Versioned migration/key test |
| Dùng một message group cho mọi orders | Global serial bottleneck | Partition theo order/aggregate |
| Đổi RocketMQ ordered sang concurrent tùy tiện | Out-of-order business transitions | Giữ group delivery semantics |
| Coi PushConsumer là không có local cache | Prefetched messages tồn chờ lâu | Xem local buffer count/wait |
| Áp RocketMQ Push retry policy cho SimpleConsumer | Redelivery timing sai | Dùng invisible duration/ACK đúng loại |
| Dùng MNS MessageId để Delete | Delete fail/duplicate | Dùng ReceiptHandle mới nhất |
| MNS visibility quá ngắn | Hai workers xử lý cùng message | Chọn timeout + extension và idempotency |
| MNS visibility quá dài | Crash rồi message bị ẩn lâu | Timeout có giới hạn, không kéo quá mức |
| Coi MNS Receive rate là success rate | Invisible tăng nhưng DB chưa ghi | Đo Delete/Business COMMIT |
| EventBridge Fault Tolerance Allowed không DLQ | Event có thể bị discard | Bật DLQ và monitor |
| Tăng retry vô hạn | Retry storm, 429, tốn tiền | Budget retry/backoff/jitter/DLQ |
| Không phân loại poison | Một key/message chặn cả group | Schema validation/quarantine |
| Replay toàn DLQ ngay | Duplicate payment/email | Throttle, dry run, idempotency |
| ACK trong finally dù handler lỗi | Mất message | ACK chỉ sau success hoặc DLQ durably routed |
| Commit Kafka offset lớn nhất async done | Bỏ qua offsets chưa xử lý | Commit contiguous completed offset |
| Không kiểm soát side effects ngoài DB | Email/payment gửi lại sau retry | Provider idempotency/outbox |
| Dùng Redis lock làm bảo đảm tài chính duy nhất | Lock lease/failover không chắc | DB unique constraints/ledger |
| HPA CPU scale worker bị I/O-bound | CPU thấp dù backlog tăng | Queue external metrics và downstream health |
| KEDA custom scaler coi như ACK có sẵn | Triển khai lỗi/thiếu permission | Kiểm tra installation/version/adapter |
| Scale xuống không graceful drain | In-flight redelivery không kiểm soát | Pause intake, drain, close client đúng |
| Tăng Hikari pool cùng lúc tăng Pods | RDS max connections bị vượt | Global DB connection budget |
| Ghi raw message và token vào SLS | Lộ PII, tăng chi phí | Redact/correlation ID |
| Không giám sát retention | Mất events trước khi catch up | Alert oldest age và data-loss deadline |
| Alert Kafka lag nhưng commit policy sai | False healthy/false backlog | App business-completion metrics |
| Không tách critical/non-critical consumers | Email outage chặn inventory | Nhóm/queues riêng, prioritization |
| Dừng consumer nghĩ đã dừng broker fees | Broker vẫn chạy và tính phí | Billing cleanup đúng ownership |

## 20. Câu hỏi tự kiểm tra

**1. Backlog và backpressure khác nhau như thế nào?**

Backlog là **khối lượng công việc chưa được xử lý/xác nhận**, còn backpressure là **cơ chế/tình trạng downstream chậm khiến upstream phải giảm tốc hoặc chờ**. Backpressure có thể cố ý giới hạn tải để bảo vệ RDS; backlog có thể tăng trong khi cơ chế đó hoạt động đúng.

**2. Vì sao lag count bằng 0 không chứng minh hóa đơn đã được tạo?**

Vì Kafka consumer có thể commit offset trước khi RDS transaction thành công; cần thêm successful business completions/inbox ledger và error/duplicate metrics.

**3. Nếu producer gửi 5.000 msg/s và consumer chỉ xử lý 3.000 msg/s trong 10 phút, backlog tăng bao nhiêu?**

\((5{,}000-3{,}000)\times600=1{,}200{,}000\) messages, bỏ qua retries/expiry/biến thiên.

**4. Có 900.000 backlog, producer tiếp tục 1.000/s và consumer 4.000/s, cần bao lâu để xả?**

\(900{,}000/(4{,}000-1{,}000)=300\) giây, nếu rate giữ ổn định.

**5. Nếu completion rate bằng arrival rate thì backlog có giảm không?**

Không. Trong mô hình ổn định, hai rate bằng nhau làm backlog giữ nguyên; cần consumer capacity **lớn hơn producer arrival rate** để xả backlog.

**6. Kafka consumer lag dựa vào offset nào?**

Từ **latest/log end offset** trừ **committed consumer offset** theo partition. Nó không tự kiểm chứng kết quả business ở DB.

**7. Kafka topic có 4 partitions, thêm 20 consumers cùng group sẽ tăng throughput 5 lần không?**

Không. Trong subscription tiêu chuẩn chỉ khoảng bốn consumers active assignments, các consumers còn lại idle; downstream có thể giới hạn hơn.

**8. Thêm Kafka consumer group khác có làm giảm backlog group hiện hữu không?**

Không. Group mới có offsets/subscription riêng và có thể làm lại side effects nếu dùng cùng business function.

**9. Tại sao max.poll.interval.ms quan trọng?**

Nếu consumer poll loop bị block quá lâu, group có thể xem member không hợp lệ và rebalance, tạo gián đoạn/duplicate deliveries. Giảm batch/latency, không chỉ tăng timeout.

**10. Kafka rebalance có tự làm mất message không?**

Không mặc định. Nhưng record đã xử lý mà chưa commit offset có thể được giao lại và chạy lại, nên cần idempotency và correct offset commit.

**11. Nếu processing offsets 100 và 102 đã xong nhưng 101 chưa xong, được commit offset 103 không?**

Không, vì commit 103 có nghĩa mọi offsets nhỏ hơn 103 đã hoàn tất. Chỉ commit contiguous processed next offset, tránh bỏ 101 khi restart.

**12. Vì sao tăng Kafka partitions cần review ordering?**

Producer key hashing/partition assignment có thể đổi, khiến events mới cùng key không nhất thiết đi cùng partition cũ; còn dữ liệu lịch sử và consumer replay có thể phá order assumptions.

**13. RocketMQ PushConsumer khác SimpleConsumer ở điểm nào?**

PushConsumer SDK quản lý fetch/listener concurrency/retry; SimpleConsumer app tự nhận message và ACK, quyết định batch/invisible duration và scheduling.

**14. RocketMQ ready queue time thấp nhưng consumer lag time cao nói lên điều gì?**

Messages có thể đã được fetch khỏi ready queue nhưng vẫn chờ local buffer/handler/ACK; cần kiểm tra local cache wait, processing p95 và RDS.

**15. RocketMQ ordered message group có song song xử lý tất cả events cùng group khi tăng threads không?**

Không. Ordered delivery yêu cầu giữ thứ tự trong group, hot group có thể thành serial bottleneck hoặc bị poison message chặn.

**16. Retry schedule của PushConsumer có giống invisible duration của SimpleConsumer không?**

Không. Push retry theo group policy/SDK version; Simple consumer redelivery chịu invisible duration và ack behavior.

**17. DLQ của RocketMQ 5.x có phải luôn lưu messages tự động không?**

Không. Theo tài liệu 5.x, dead-letter message **có thể bị discard nếu chưa bật retention policy/DLQ target**. Phải kiểm tra group config và test.

**18. MNS DeleteMessage dùng ID nào?**

Dùng **ReceiptHandle** của lần receive hiện hành, không dùng MessageId.

**19. Nếu MNS visibility timeout 30 giây nhưng task 90 giây thì xảy ra gì?**

Message có thể trở lại Visible và bị nhận lần nữa trong lúc worker đầu còn chạy, làm duplicate work. Cần gia hạn visibility/điều chỉnh timeout và idempotent handler.

**20. ChangeMessageVisibility cộng thêm vào deadline ban đầu hay bắt đầu tính từ lúc gọi?**

Thời lượng mới được tính từ lúc **gọi ChangeMessageVisibility**, không đơn giản cộng lên thời gian ban đầu.

**21. Vì sao MNS Receive rate cao chưa chắc throughput cao?**

Messages chuyển sang Invisible khi Receive nhưng chưa chắc xử lý xong và Delete thành công; cần đo durable business completion và delete success.

**22. EventBridge Fault Tolerance Allowed + no DLQ có rủi ro gì?**

Event delivery thất bại sau khi exhausted retries có thể bị discard; cần DLQ/giám sát hoặc chọn policy chặn theo yêu cầu dữ liệu.

**23. Có nên tăng retry count với HTTP 401/403 do credential sai không?**

Không. Đây thường là cấu hình/permission lỗi cần sửa, retry vô hạn làm trễ backlog và tăng chi phí.

**24. Poison message khác transient error thế nào?**

Poison message thất bại lặp lại do payload/schema/business rule cố định; transient error như 503 hoặc timeout có thể hồi phục sau backoff.

**25. ACK trước khi RDS COMMIT là nguy hiểm thế nào?**

Broker có thể không redeliver dù transaction thất bại, khiến sự kiện nghiệp vụ bị mất. ACK/commit sau durable processing.

**26. Vì sao inbox table với unique event_id hữu ích?**

Khi broker redeliver do ACK timeout, unique key ngăn apply invoice/event side effect nhiều lần, nếu thao tác inbox và invoice nằm cùng DB transaction.

**27. Unique inbox table có bảo đảm HTTP payment provider được gọi đúng một lần tuyệt đối không?**

Không tự động. External side effect cần idempotency hỗ trợ từ provider, outbox và reconciliation riêng vì DB commit không atomic với HTTP call.

**28. Bounded concurrency giúp gì?**

Ngăn consumer nhận/giữ quá nhiều messages vượt capacity xử lý, bảo vệ RAM, timeout và RDS connections, tạo backpressure có kiểm soát.

**29. Vì sao 20 Pods × Hikari pool 16 có thể trở thành vấn đề?**

Tối đa khoảng 320 connections chỉ từ worker pods, cộng các app khác; tăng Pods có thể vượt max connections/IOPS của RDS dù broker lag còn lớn.

**30. CPU HPA có giải quyết backlog khi worker chờ RDS không?**

Không chắc: CPU thấp nhưng backlog tăng do I/O. Cần queue lag/age external metrics hoặc metrics provider khác và downstream health guard.

**31. KEDA có mặc định trong mọi ACK cluster không?**

Không nên giả định. Cần kiểm tra cài đặt, scaler, version, credentials và metric adapter; đây là giải pháp tùy chọn.

**32. Vì sao không scale-in Kafka Pods quá nhanh?**

Scale-in kích hoạt rebalance và có thể làm tăng duplicate work/in-flight retries nếu chưa graceful drain.

**33. Một message broker đang nhận 10.000 messages/s nhưng RDS chỉ xử lý được 2.000 invoice writes/s. Bottleneck nằm ở đâu?**

Với mỗi event tạo một invoice write, **RDS/downstream** giới hạn durable completion; tăng broker/consumer capacity không khắc phục nếu RDS không đổi.

**34. Nên ưu tiên backlog count hay oldest message age?**

Cần **cả hai**: backlog đo khối lượng, oldest age đo delay và retention risk. Một backlog nhỏ với message quá cũ có thể nguy hiểm hơn một backlog lớn đang được xả nhanh.

**35. Khi nào nên dùng roll-forward thay vì tăng consumer replicas?**

Khi vấn đề do bug/schema/credential/downstream, sửa application hoặc config/SQL ở nơi đang chạy thường hiệu quả hơn tăng replicas tạo thêm failures.

**36. Tại sao DLQ replay cần throttling và audit?**

Replay có thể tạo side effects trùng và dội traffic vào downstream; phải sửa root cause, giữ event IDs, thử trên lab, giới hạn rate và kiểm tra kết quả.

**37. Nếu 60% messages thuộc một Kafka key, thêm partitions có khắc phục tức thì không?**

Không. Hot key thường vẫn đi về một partition; có thể cần thay đổi key strategy/business aggregate và kế hoạch migration bảo toàn ordering.

**38. CloudMonitor Kafka lag có thể trễ/khác console không?**

Có. Metrics có aggregation/refresh lag và trường hợp expired offsets; xem per-partition current offset và cùng time window khi điều tra.

**39. Tại sao cần producer outbox nếu đã có consumer inbox?**

Inbox giúp dedup sau delivery, còn outbox giúp **không mất event khi DB COMMIT thành công nhưng publish MQ thất bại**; hai cơ chế giải quyết hai phía khác nhau.

**40. Điều kiện đóng incident backlog là gì?**

Không chỉ lag giảm: phải có backlog/oldest age trong SLO, retries/DLQ được xử lý, downstream ổn định, accepted events được đối soát với business completions, và autoscaling/chi phí trở về mức kiểm soát.

## 21. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Producer** | Thành phần phát message/event |
| **Broker** | Hệ thống lưu và chuyển message |
| **Consumer** | Thành phần nhận và xử lý message |
| **Consumer Group** | Nhóm consumers chung tiến độ/subscription theo semantics broker |
| **Topic** | Kênh/stream messages trong Kafka/RocketMQ |
| **Partition** | Đơn vị phân đoạn log Kafka, giới hạn assignment parallelism |
| **Queue** | Đơn vị messages chờ giao trong broker hoặc MNS |
| **Message Group** | Khóa nhóm messages dùng ordering trong RocketMQ |
| **Offset** | Vị trí record trong Kafka partition |
| **Committed Offset** | Mốc Kafka consumer group đã xác nhận tiến độ |
| **Log End Offset (LEO)** | Offset kế tiếp tại cuối Kafka partition log |
| **Consumer Lag** | Khoảng chênh giữa tiến độ broker và tiến độ group |
| **Backlog / Accumulation** | Công việc còn chưa được xử lý/xác nhận |
| **Backpressure** | Hạn chế tốc độ upstream do downstream chậm |
| **Throughput** | Số records hoàn tất/giây |
| **Arrival Rate (lambda)** | Tốc độ events được accepted |
| **Service Rate (mu)** | Tốc độ xử lý thành công/consumer |
| **Drain Time** | Thời gian ước tính xả backlog |
| **Message Age** | Thời gian message chờ/không được xác nhận |
| **In-flight** | Message đang được xử lý nhưng chưa ACK |
| **Prefetch/Local Buffer** | Messages client đã nhận sớm và giữ ở memory |
| **ACK** | Xác nhận xử lý thành công theo broker API |
| **ReceiptHandle** | Handle MNS dùng để DeleteMessage sau Receive |
| **Visibility Timeout** | Thời gian MNS giữ message Invisible |
| **Invisible Duration** | Thời gian RocketMQ SimpleConsumer message chưa được giao lại |
| **PushConsumer** | RocketMQ consumer SDK quản lý fetch/listener/retry |
| **SimpleConsumer** | RocketMQ consumer app tự receive/ACK |
| **DLQ** | Dead-letter queue/topic cho xử lý thất bại |
| **Poison Message** | Message luôn lỗi khi retry nếu chưa sửa nguyên nhân |
| **Retry Backoff/Jitter** | Lùi lịch retry có độ trễ và ngẫu nhiên |
| **Rebalance** | Kafka phân phối lại partitions giữa group members |
| **Max Poll Interval** | Giới hạn thời gian giữa poll của Kafka consumer |
| **Idempotency** | Lặp thao tác không tạo side effect trùng |
| **Transactional Outbox** | Ghi business data và event record cùng DB transaction |
| **Consumer Inbox** | Ledger event ID đã xử lý trong DB |
| **Ambiguous Commit** | DB COMMIT có thể thành công dù response mất |
| **Bounded Queue/Pool** | Hàng đợi/worker pool có giới hạn capacity |
| **Semaphore/Bulkhead** | Giới hạn concurrency, cô lập nguồn lực |
| **Rate Limiting** | Hạn chế tốc độ theo policy |
| **Circuit Breaker** | Tạm ngắt gọi downstream lỗi liên tục |
| **HPA** | Kubernetes Horizontal Pod Autoscaler |
| **KEDA** | Event-driven autoscaler tùy chọn cho Kubernetes |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **RDS** | ApsaraDB RDS transaction database |
| **Tair** | Managed Redis OSS-compatible data/cache service |
| **SLS/ARMS** | Logging và Application Real-Time Monitoring |
| **CloudMonitor** | Metrics và alerting của Alibaba Cloud |
| **EventBridge** | Event routing/integration service |
| **Simple Message Queue (MNS)** | Managed receive/process/delete queue service |
| **RocketMQ** | Managed message broker hỗ trợ nhiều message types |
| **Kafka** | Partitioned append-log streaming broker |
| **SLO / p95 / p99** | Mục tiêu dịch vụ và phân vị latency |
| **Retention** | Khoảng broker giữ dữ liệu trước expiry/purge |
| **Message Trace** | Lịch sử gửi/nhận/ACK theo message ID |
| **Graceful Drain** | Ngừng nhận mới và hoàn thành in-flight khi shutdown |
| **Head-of-Line Blocking** | Một message/task chậm chặn messages phía sau |
| **Data Reconciliation** | Đối soát events được nhận và business effects thực tế |

## Tài liệu tham khảo chính thức

Các nguồn sau thuộc **Alibaba Cloud Documentation Center** và được tham chiếu cho thực hành năm **2026**. Hãy đối chiếu đúng **RocketMQ 5.x hay 4.x**, Kafka **serverless/V2/reserved** và MNS/EventBridge **event bus hay event stream**, vì metrics, mặc định, quotas, SDK và giá có thể khác theo edition/Region/version.

### A. ApsaraMQ for Kafka

1. [ApsaraMQ for Kafka – Message accumulation and consumer lag](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking).
2. [ApsaraMQ for Kafka – Best practices for consumers](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers).
3. [ApsaraMQ for Kafka – View consumer status and per-partition details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-consumption-details).
4. [ApsaraMQ for Kafka – View rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details).
5. [ApsaraMQ for Kafka – Why partitions show uneven consumption progress](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-are-messages-in-different-partitions-consumed-at-different-points-in-time-with-an-obvious-lag).
6. [ApsaraMQ for Kafka – CloudMonitor metrics and alerting](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting).
7. [ApsaraMQ for Kafka – Monitoring and alerting FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting-faq).
8. [ApsaraMQ for Kafka – Configure topic partition counts](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a).
9. [ApsaraMQ for Kafka – Resolve partition skew](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/what-do-i-do-if-partition-skew-exists-in-a-cluster).

### B. ApsaraMQ for RocketMQ 5.x

10. [RocketMQ – Consumer types: PushConsumer and SimpleConsumer](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types).
11. [RocketMQ – Consumer behavior and group semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumers).
12. [RocketMQ – Consumer groups and delivery order](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups).
13. [RocketMQ – Consumer retry and redelivery rules](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).
14. [RocketMQ – Dead-letter messages and retention](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages).
15. [RocketMQ – Dashboards, consumer lag time and local buffer metrics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards).
16. [RocketMQ – Quotas, Push concurrency and SimpleConsumer invisible duration](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits).
17. [RocketMQ – Message lifecycle and retention attributes](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages).
18. [RocketMQ – Message tracing for diagnostics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces).
19. [RocketMQ – Producer sending retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling).
20. [RocketMQ 4.x – Handling accumulated messages (version-specific)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/use-cases/how-do-i-handle-accumulated-messages).

### C. Simple Message Queue (MNS) và EventBridge

21. [Simple Message Queue – Visibility and message lifecycle](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages).
22. [Simple Message Queue – Prevent loss and duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time).
23. [Simple Message Queue – ChangeMessageVisibility API](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).
24. [Simple Message Queue – Queue concepts and ReceiptHandle](https://www.alibabacloud.com/help/en/mns/product-overview/queue-related-terms).
25. [Simple Message Queue – Delayed messages](https://www.alibabacloud.com/help/en/mns/developer-reference/delayed-messages).
26. [Simple Message Queue – Message tracing](https://www.alibabacloud.com/help/en/mns/user-guide/message-track).
27. [EventBridge – Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter).
28. [EventBridge – Default retry and DLQ policies for message integration](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues).

**Ghi nhớ:** **Backlog là triệu chứng của chênh lệch giữa message arrival và successful completion, còn backpressure là cách giới hạn tốc độ để bảo vệ các tầng phía sau.** Không tăng consumer replicas khi chưa xem **Kafka partition assignments hoặc RocketMQ group/ordering, RDS/HTTP throughput và retry rate**. Phải giám sát **backlog count, oldest message age, local buffer, successful business commits, DLQ và retention deadline**, xử lý message **idempotently**, rồi mới scale theo capacity thực. Một hệ thống nhanh nhưng **ACK sớm, mất message hoặc tạo invoice trùng** vẫn là hệ thống không đạt yêu cầu.
