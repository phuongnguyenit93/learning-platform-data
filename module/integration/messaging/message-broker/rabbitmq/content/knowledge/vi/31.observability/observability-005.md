# Consumer capacity, số consumer và phát hiện thiếu năng lực xử lý

> **Chương:** Quan sát hệ thống  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, classic/quorum queues, Java và Spring AMQP. Tập trung vào chỉ số **consumer capacity**, số consumer, số consumer đang hoạt động, prefetch, delivery/ACK rate, `messages_ready`, `messages_unacknowledged`, backlog age, xác định nút thắt xử lý, scaling, cảnh báo Prometheus và thực hành kiểm thử tải. Các chỉ số của stream protocol/offset lag được phân biệt riêng.

## 1. Tình huống: 20 consumer kết nối nhưng đơn hàng vẫn tồn đọng

Một ứng dụng đặt hàng publish sự kiện vào RabbitMQ với tốc độ trung bình 240 message/giây. Dashboard cho thấy:

- `orders.created.q` có **20 consumers** được đăng ký.
- `messages_ready` tăng từ 5.000 lên 20.000 trong vài phút.
- `messages_unacknowledged` thường xuyên gần giới hạn prefetch.
- `consumer capacity` thấp hơn nhiều so với 100%.
- Số lần ACK thành công/giây không tăng tương ứng với tốc độ publish.
- Database downstream tăng thời gian chờ connection pool.

Nhìn vào “20 consumers” rồi kết luận hệ thống có đủ năng lực là sai. Số consumer chỉ cho biết có **bao nhiêu đăng ký nhận message**, chứ không nói mỗi consumer xử lý được bao nhiêu message/giây, bao nhiêu consumer thực sự active, hay database có trở thành nút thắt chung không.

Ngược lại, một queue có **2 consumers**, capacity 100% và không có backlog có thể hoàn toàn khỏe khi traffic thấp. **Consumer count cao không đồng nghĩa throughput cao; capacity 100% không đồng nghĩa business latency luôn đạt SLO.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đúng ý nghĩa `consumer capacity` (trước đây gọi là `consumer utilisation`).
2. Phân biệt số **registered consumers**, `active` consumers, concurrency của Spring, threads, channels và pods.
3. Đọc `ready`, `unacked`, arrival/delivery/ACK rate và processing latency **cùng nhau**.
4. Phân tích prefetch, ACK mode, database/HTTP latency, retries, redelivery và Single Active Consumer (SAC).
5. Ước lượng throughput và nhu cầu mở rộng consumer từ số liệu đo được và headroom mục tiêu.
6. Lấy metrics qua Management UI/API, CLI, RabbitMQ Prometheus plugin và Micrometer.
7. Tạo dashboard và alert có điều kiện giảm false positives.
8. Thực hiện kiểm thử tải, kiểm chứng scaling và lập runbook khi queue xử lý không kịp.

## 2. Consumer trong RabbitMQ là gì?

Một **consumer** là một đăng ký nhận message từ một queue, thường được tạo bằng `basic.consume` hoặc framework tương ứng. Broker quản lý một `consumer tag` cho mỗi đăng ký. Đăng ký đó liên kết với **channel**, và channel thuộc một **connection**.

```mermaid
flowchart TD
    APP[Spring Boot application pod] --> CONN[AMQP TCP connection]
    CONN --> CH1[Channel 1]
    CONN --> CH2[Channel 2]
    CH1 --> C1[Consumer registration C1]
    CH2 --> C2[Consumer registration C2]
    C1 --> Q[(orders.created.q)]
    C2 --> Q
    Q --> DB[(Downstream database)]
```

| Đơn vị | Ý nghĩa | Có bằng nhau không? |
| --- | --- | --- |
| Pod/VM/process | Một instance triển khai ứng dụng | Không nhất thiết có một consumer |
| Connection | Một kết nối TCP/AMQP tới broker | Có thể có nhiều channels |
| Channel | Luồng logic multiplexed trên connection | Có thể có consumer registration |
| Consumer | Đăng ký nhận deliveries từ queue | Không nhất thiết tương ứng một OS thread cố định |
| Consumer thread | Thread thực thi callback/listener | Do client/framework quản lý |
| **Active consumer** | Consumer hiện có thể được chọn giao message theo mode/queue state | Có thể ít hơn total consumers |
| Business worker | Đơn vị làm side effect thực sự | Có thể là DB/API/worker pool ngoài callback |

Vì vậy **20 registered consumers** không chắc tương đương **20 tác vụ nghiệp vụ đang xử lý song song**, nhất là khi listener submit sang executor, có Single Active Consumer, có khóa phân tán hoặc downstream chỉ cho phép vài concurrent requests.

### Định nghĩa đếm consumer

RabbitMQ Management UI/API thường hiển thị `consumers` theo từng queue. Đây là **registered consumers**, không phải số message/giây. Một consumer có thể:

- Rảnh vì không có message.
- Đang chờ xử lý vì prefetch đã đầy.
- Giao message nhanh nhưng business side effect bị kẹt.
- Được đăng ký nhưng **inactive** với Single Active Consumer.
- Bị consumer cancellation hoặc connection/channel failure trong quá trình recovery.

Không đánh đồng consumer count với replica count của quorum queue. **Ba queue replicas** là cơ chế đồng thuận lưu message; **ba consumers** là số ứng dụng đăng ký nhận. Hai khái niệm giải quyết hai vấn đề khác nhau.

## 3. Consumer capacity là gì?

RabbitMQ Management UI và monitoring endpoints có một chỉ số gọi là **consumer capacity**, tên cũ **consumer utilisation**. Theo tài liệu RabbitMQ, đây là **tỷ lệ thời gian queue có thể ngay lập tức phân phối message cho consumer**. Nó là tín hiệu để xem queue có thể giao message nhanh hơn khi thêm consumers, rút ngắn xử lý hoặc điều chỉnh prefetch hay không.

```text
consumer capacity ≈
  fraction of observed time that the queue could immediately
  deliver to a consumer when delivery is needed

Dashboard Management UI thường hiển thị dưới dạng 0%..100%.
Prometheus thường xuất giá trị phân số 0..1: 0.75 ≈ 75%.
```

**Không** diễn giải theo cách sau:

- “Capacity = 75% nghĩa là CPU consumer sử dụng 75%” → **sai**.
- “Capacity = 75% nghĩa là broker có thể tăng throughput đúng 25%” → **sai**.
- “Capacity = 100% nghĩa là đã đạt tối đa throughput” → **sai**.
- “Capacity = 100% nghĩa là consumer đang xử lý mọi message đúng hạn” → **sai**.

### Các trường hợp dễ gây hiểu nhầm

| Trạng thái | Consumer capacity có thể hiển thị | Cách diễn giải đúng |
| --- | --- | --- |
| **0 consumer** | **0%** | Queue không có người đăng ký nhận |
| Có consumer, **không có message flow** | **100%** | Consumer sẵn sàng nhưng chưa được kiểm thử dưới tải |
| Có messages, consumer nhận ngay | Gần **100%** | Queue ít bị chặn ở bước giao message, **chưa khẳng định business success** |
| Consumer bận, prefetch đầy | Thấp hơn **100%** | Queue thường phải chờ slot delivery |
| Consumer nhận nhanh nhưng ACK trước business COMMIT | Có thể cao | Chỉ số đẹp nhưng semantics xử lý có thể không an toàn |
| Broker/disk/quorum/routing gặp sự cố | Tùy trạng thái và đường message | Capacity riêng lẻ **không chỉ ra nguyên nhân** |

RabbitMQ coi consumer capacity là **gợi ý quan sát**, không phải SLA độc lập. Nó không thay thế metrics về xử lý thực tế của ứng dụng.

### Vì sao cần nhìn theo cửa sổ thời gian?

Giá trị capacity tại một thời điểm bị ảnh hưởng bởi traffic burst và trạng thái queue. Ví dụ trong một phút ít message, capacity có thể đạt 100% dù consumer không đủ sức chịu burst 10 phút tiếp theo. Hãy xem trend dưới tải ổn định, áp dụng rolling average và đối chiếu queue depth/ACK rate.

## 4. Số consumer, active consumer và Single Active Consumer

RabbitMQ có cờ `active` cho từng consumer trong Management UI và `rabbitmqctl list_consumers`. Với cơ chế **Single Active Consumer (SAC)**, nhiều consumers có thể đăng ký nhưng **chỉ một consumer active** để nhận message tại một thời điểm; các consumer còn lại chờ thay thế.

```mermaid
flowchart LR
    Q[(Queue with SAC enabled)] --> C1[Consumer A: active]
    Q -.-> C2[Consumer B: waiting]
    Q -.-> C3[Consumer C: waiting]
    C1 --> DB[(Business DB)]
```

| Queue mode | Registered consumers | Active consumers | Ý nghĩa khi scale |
| --- | ---: | ---: | --- |
| Competing consumers bình thường | 5 | Thường gần 5 nếu khỏe | Có thể tăng parallelism |
| SAC | 5 | Thường **1** | Thêm 4 consumer chỉ tăng standby/failover, không tăng throughput đồng thời |
| Consumer priority | 5 | Có thể cùng đăng ký nhưng thứ tự giao không đều | Ưu tiên cao có thể nhận phần lớn tải |
| Connection vừa failover | 5 theo snapshot cũ | Có thể thay đổi khi cancel/recover | Kiểm tra reconnect và thời gian metric |
| Queue tạm ngừng giao vì prefetch đầy | 5 | Có thể vẫn là 5 theo flag active | `active` không đo free processing slots |

**Cờ active không phải đồng hồ bấm thời gian xử lý**. Với quorum queue, trạng thái active còn phản ánh một số tình huống node kết nối consumer bị nghi ngờ offline. Cần xem semantics theo queue mode/version.

### Ràng buộc thứ tự nghiệp vụ

Một số workflow cần xử lý tuần tự cho một `aggregateId`. Khi đã bật SAC hoặc serialize theo khóa, việc tăng `concurrency` có thể không tăng tốc. Muốn throughput cao hơn cần thay đổi thiết kế: nhiều queues/partitions theo aggregate, xử lý dữ liệu song song có giới hạn, hoặc tối ưu thao tác phía consumer. Đó là quyết định về **business ordering**, không chỉ RabbitMQ tuning.

## 5. Những metric cần xem cùng consumer capacity

| Metric | Ý nghĩa | Khi tăng/giảm cần hỏi gì? |
| --- | --- | --- |
| `consumers` | Số đăng ký consumer trên queue | Có consumer biến mất hay scale mới không? |
| `active` | Trạng thái hoạt động của từng consumer | Có SAC, priority hoặc node lỗi không? |
| `consumer capacity` | Khả năng queue giao ngay cho consumer theo thời gian | Có thiếu slot giao, prefetch thấp hay consumer xử lý chậm không? |
| `messages_ready` | Message có thể được giao nhưng đang chờ | Backlog tăng do thiếu throughput hay tăng traffic? |
| `messages_unacknowledged` | Message đã giao và chưa ACK | Worker đang xử lý, bị treo hay ACK bị chậm? |
| `messages` | Tổng ready + unacked | Đừng coi ready bằng 0 là hết công việc |
| Publish/arrival rate | Message đang đi vào queue | Đầu vào có tăng đột biến không? |
| Delivery rate | Broker giao message cho consumer | Có deliver được nhưng ACK không theo kịp không? |
| ACK rate | Số delivery được broker ACK/giây | Có thể không bằng business success |
| Redelivery rate | Message được giao lại | Retry loop hoặc connection churn? |
| Consumer processing duration | Thời gian xử lý thực trong app | DB/API/CPU bottleneck? |
| Business commit rate | Logical events thành công lần đầu | Có duplicate/retry làm inflated ACK rate không? |
| Oldest pending age | Event cũ nhất chưa hoàn tất | Có vi phạm SLA không? |
| Retry/DLQ depth | Message lỗi đang nằm ở đâu | Processing failure có bị giấu khỏi queue chính? |

**Chỉ dùng một số đơn lẻ dễ dẫn tới quyết định sai.** Ví dụ:

- `ready=0` và `unacked=10.000`: queue không trống về công việc, worker có thể đang giữ hết deliveries.
- `consumers=10` và `capacity=100%` khi không có traffic: chưa chứng minh chịu được tải peak.
- `ACK rate=2.000/s` nhưng `business commit rate=500/s`: có thể là duplicate deliveries, ACK sớm hoặc consumer làm sai ranh giới transaction.
- `capacity=60%` nhưng CPU cao ở database: thêm consumers có thể làm DB nghẽn nặng hơn.

## 6. Đọc `ready`, `unacked`, ACK và backlog age theo kịch bản

| Ready | Unacked | ACK rate | Capacity | Khả năng nguyên nhân |
| --- | --- | --- | --- | --- |
| Tăng mạnh | Thấp | Thấp | 0%, consumers = 0 | Consumer deployment chết/chưa subscribe |
| Tăng mạnh | Gần tổng prefetch | Thấp | Thấp | Worker chậm, DB/API block, prefetch hết slot |
| Cao | Cao | Tương đối cao nhưng thấp hơn arrival | Thấp/trung bình | Throughput không theo kịp input |
| Gần 0 | Cao | Rất thấp | Tùy | Worker nhận hết message rồi treo |
| Gần 0 | Gần 0 | Gần 0 | 100% nếu còn consumer | **Có thể chỉ là idle bình thường** |
| Gần 0 | Gần 0 | Cao | Gần 100% | Hệ thống có thể khỏe, vẫn cần business SLO |
| Tăng | Dao động | Redelivery rate cao | Tùy | Retry storm, NACK/requeue, client reconnect |
| Không tăng | Thấp | Thấp | Có thể 100% | Publisher không route đúng, upstream dừng |
| Thấp | Thấp | Thấp | 0%, consumers = 0 | Không có consumers nhưng cũng không có tải; chỉ alert nếu queue cần luôn sẵn sàng |

Đây là **mẫu phân tích**, không phải biểu đồ quyết định tuyệt đối. Một queue quorum mất majority có thể không deliver được dù còn đăng ký consumers. Nếu cluster có resource alarm, disk pressure hoặc network partition, nguyên nhân có thể nằm ở broker trước khi thuộc consumer application.

### Queue depth giảm chưa chắc nghiệp vụ tốt lên

Message có thể rời queue chính vì:

- Consumer ACK sau xử lý đúng.
- Consumer **ACK sớm** hoặc nuốt exception.
- Message bị dead-letter sang DLQ/retry queue.
- TTL hết hạn hoặc overflow policy loại message.
- Operator purge/delete queue.
- Queue được drain sang nơi khác.

Báo cáo năng lực xử lý phải có **business completion** và luồng lỗi/DLQ; không lấy việc `ready` giảm về 0 làm “đã xử lý xong”.

## 7. Nền tảng throughput: tốc độ đến và tốc độ hoàn tất

Ký hiệu:

- `λ` (*lambda*): tốc độ **logical events** đi vào queue, message/giây.
- `μ` (*mu*): thông lượng **một consumer** đạt được trong điều kiện đo, logical events thành công/giây.
- `N`: số consumers thực sự có khả năng xử lý song song.
- `C_actual`: throughput toàn pipeline đo được, có thể nhỏ hơn `N×μ` vì broker, DB, CPU hoặc API là bottleneck.

Ước lượng cơ bản khi mọi thứ ổn định:

```text
capacity_nominal = N × μ  (messages/second)
backlog_growth ≈ max(0, λ - C_actual)

Nếu λ > C_actual đủ lâu:
  số message đang chờ sẽ tăng,
  thời gian chờ của message cũ tăng,
  cuối cùng có thể vi phạm SLA và retention.
```

**Không** nhầm throughput của broker **delivery** với throughput của **business commit**. Nếu cùng message bị nhận 10 lần rồi ACK nhiều lần, delivery/ACK rate có thể cao trong khi chỉ một logical event được xử lý thành công.

### Ví dụ số liệu

Giả sử:

- `λ = 240` sự kiện/giây.
- Mỗi consumer xử lý độc lập trung bình `μ = 35` sự kiện/giây trong thử nghiệm tải đại diện.
- Muốn vận hành không quá **80%** năng lực hữu ích để có headroom.

```text
N_required ≈ ceil( λ / (μ × 0.8) )
           = ceil(240 / 28)
           = 9 active workers

N = 9 => nominal throughput ≈ 9 × 35 = 315/s
Headroom instantaneous ≈ 75/s ở giả định throughput tuyến tính.
```

Phép tính chỉ là **capacity planning sơ bộ**; nếu cả 9 workers dùng chung database có giới hạn 200 commits/giây, throughput thực vẫn không thể là 315/s. Khi đó không nên tự động scale lên 30 consumers chỉ để thấy `capacity` cao.

### Một bài toán drain backlog

Giả sử backlog có 18.000 logical events và ứng dụng xử lý được **315/s** trong khi dòng vào vẫn **240/s**:

```text
net_drain_rate = 315 - 240 = 75 messages/s
estimated_drain_time = 18,000 / 75 = 240 seconds = 4 minutes
```

Nếu `λ ≥ C_actual`, backlog không giảm bền vững và công thức drain time không còn hữu ích. Nếu tốc độ đến/đi thay đổi, dùng rate thực tế theo cửa sổ thời gian và ước lượng lại; đừng đưa “4 phút” thành SLO mặc định.

## 8. Little's Law và số message đang xử lý

Little's Law trong hệ thống ổn định:

```text
L ≈ λ_effective × W

L: số công việc trung bình đang nằm trong phần hệ thống đo
λ_effective: throughput logic của phần đó
W: thời gian trung bình mỗi công việc ở phần đó
```

Ví dụ mỗi consumer xử lý 0,2 giây/message, một worker serial chỉ có thể xử lý khoảng 5 msg/s nếu không overlap I/O. Khi tăng concurrent workers và xử lý độc lập, throughput có thể tăng tới khi gặp nút thắt chung.

Không dùng Little's Law để suy ra consumer count chỉ từ `messages_ready` một lần: phải biết điểm đo (queue wait hay cả xử lý), tính ổn định và tốc độ xử lý thực. Messages có thể bị redeliver, retry hoặc dead-letter làm “throughput hữu ích” khác “delivery rate”.

### Một dự báo nhanh từ tuổi backlog

Nếu backlog hiện 10.000 messages và throughput hoàn tất khoảng 100/s, **thời gian tối thiểu để tiêu hết backlog** (khi không có arrivals mới) là khoảng 100 giây, chưa gồm retry/transaction variance.

Nếu arrivals vẫn 90/s, tốc độ giảm ròng chỉ 10/s và thời gian gần **1.000 giây**. Cùng “10.000 messages” nhưng SLA hoàn toàn khác. Vì vậy đo **oldest pending event age** quan trọng hơn threshold queue depth cố định.

## 9. Prefetch quyết định số deliveries đang giữ

Với AMQP 0-9-1 manual acknowledgements, `basic.qos(prefetch)` đặt trần số message **unacknowledged** được broker cho phép in-flight. RabbitMQ áp dụng prefetch theo **mỗi consumer** khi dùng `global=false` (một điểm khác với cách diễn giải thuần AMQP theo channel).

```mermaid
flowchart LR
    Q[(orders.created.q)] -->|delivery 1..10| C1[Consumer A prefetch=10]
    Q -->|delivery 1..10| C2[Consumer B prefetch=10]
    C1 --> DB[(Database)]
    C2 --> DB
    DB -->|COMMIT| ACK[ACK releases available credit]
    ACK --> Q
```

Ví dụ `prefetch=10` và `concurrency=5` có thể cho phép **khoảng 50 unacked deliveries** ở container nếu mỗi consumer đăng ký đúng và các giới hạn khác không bó hẹp. Đây không phải guarantee luôn có 50 message: có thể queue rỗng, SAC, channel/global QoS và framework settings làm số thực khác.

| Prefetch | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| 1 | Fairness và giới hạn unacked nhỏ; thuận tiện workload nhạy thứ tự | RTT/ACK round-trip có thể giới hạn throughput |
| 10–50 | Cho phép pipeline processing với buffer vừa phải | Cần đo memory, độ trễ, khả năng redelivery |
| Rất cao | Có thể giảm chờ credit trong vài workload | Unacked bùng nổ, một consumer giữ nhiều message, failover redelivery storm |
| 0 (không giới hạn ở AMQP) | Bỏ giới hạn client | Rủi ro memory; một số queue type áp dụng giới hạn riêng |

RabbitMQ quorum queues áp trần prefetch consumer (tài liệu hiện hành nêu **2.000**); tăng từ vài trăm lên vài nghìn thường không cải thiện throughput đáng kể. **Đừng dùng unlimited prefetch như giải pháp mặc định**.

### Prefetch không phải concurrency

- **Prefetch**: bao nhiêu deliveries consumer/channel có thể giữ chưa ACK.
- **Concurrency**: bao nhiêu listener invocations/công việc có thể xử lý cùng lúc.
- **Threads**: tài nguyên thực thi của process; không nhất thiết bằng consumers.
- **Max in-flight downstream calls**: còn bị giới hạn bởi DB pool, HTTP connection pool, semaphores và rate limits.

Nâng prefetch lên 1.000 trong một listener đồng bộ chỉ có một thread **không tạo 1.000 business workers**. Nó có thể đơn giản làm broker đẩy nhiều message vào buffer của client.

### ACK và khoảng trống credit

Khi consumer xử lý xong và ACK, broker có thể giao message tiếp theo. Nếu ứng dụng giữ ACK đến cuối một transaction dài, prefetch credit bị chiếm. Đây có thể là hành vi đúng để bảo đảm xử lý an toàn; cần tối ưu transaction hoặc mở concurrency vừa phải, không chuyển bừa sang auto-ack.

## 10. ACK mode ảnh hưởng phép đo năng lực như thế nào?

Trong RabbitMQ Java client:

- `autoAck=true`: delivery được broker coi đã ACK ngay khi gửi, không có bảo đảm worker đã xử lý.
- `autoAck=false`: ứng dụng gửi `basic.ack`/`basic.nack` sau xử lý.

Trong Spring AMQP:

- `AcknowledgeMode.AUTO`: **Spring container tự ACK sau khi listener synchronous hoàn tất thành công**.
- `AcknowledgeMode.MANUAL`: listener code gửi `basicAck`/`basicNack`.
- `AcknowledgeMode.NONE`: broker automatic acknowledgement.

Không được nhầm **Spring AUTO** với **AMQP autoAck=true**. Đối với ứng dụng cần đảm bảo xử lý, ưu tiên ACK sau business COMMIT và idempotency.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Listener
    participant D as Database
    Q->>C: Deliver order event
    C->>D: Transactional business update
    D-->>C: COMMIT
    C-->>Q: Consumer ACK
    Note over Q,C: Prefetch credit becomes available again
```

Nếu ứng dụng chỉ đưa job vào executor rồi listener return ngay, `AcknowledgeMode.AUTO` có thể ACK **trước khi job chạy xong**. Điều đó làm ready/unacked trông “đẹp” hơn nhưng có nguy cơ mất side effect khi process chết.

### Chậm ACK có phải lỗi không?

Không nhất thiết. Một message lớn cần xử lý 20 giây có thể hợp lệ. Vấn đề là **thời gian chờ đó có vượt SLO**, có gây cạn prefetch slots và làm backlog tăng, hay có rủi ro consumer acknowledgement timeout?

Trong RabbitMQ 4.3, delivery acknowledgement timeout chỉ áp dụng cho **quorum queues** theo tài liệu hiện hành. Với version cũ, phạm vi áp dụng có thể khác. Không coi một cấu hình timeout cố định là đúng cho mọi queue type và mọi RabbitMQ version.

## 11. Phân biệt bottleneck ở consumer, broker và downstream

```mermaid
flowchart TD
    START[Queue backlog / oldest age rising] --> CONS{Registered consumers > 0?}
    CONS -->|No| DEP[Check deployment / auth / listener startup]
    CONS -->|Yes| U{Unacked near available prefetch slots?}
    U -->|Yes| LAT[Inspect processing latency / DB / HTTP / locks]
    U -->|No| BROKER[Check delivery rate / quorum / CPU / network]
    LAT --> SCALE{Downstream has spare capacity?}
    SCALE -->|Yes| TUNE[Tune concurrency and prefetch carefully]
    SCALE -->|No| FIX[Fix downstream / rate-limit / batch / circuit breaker]
    BROKER --> S[Check queue leader, alarms, routing, consumers active]
    TUNE --> VERIFY[Measure business throughput and backlog age]
    FIX --> VERIFY
    S --> VERIFY
```

Một checklist chẩn đoán theo thứ tự:

1. **Traffic đến có tăng?** So sánh incoming logical event rate với baseline.
2. **Consumers có còn đăng ký?** Xem `consumers`, `active`, pod readiness, logs, authentication failures.
3. **Queue có còn quorum/leader không?** Với quorum queue, kiểm tra membership và node health, không chỉ port mở.
4. **Unacked gần giới hạn prefetch?** Nếu có, xem listener blocked/slow.
5. **ACK rate và business commit rate ra sao?** Nếu chênh lớn, xem retries/duplicates/ACK sớm.
6. **CPU, memory, GC, thread pools, DB pool, HTTP 429/5xx?** Đây thường là nút thắt downstream.
7. **Redelivery/requeue/DLQ tăng?** Poison messages có thể làm hệ thống liên tục xử lý lại.
8. **Có Single Active Consumer?** Nếu có, tăng consumers không tăng parallel processing.
9. **Chỉ một queue leader bị giới hạn CPU?** Có thể cần sharding thay vì thêm vô hạn consumers.
10. **Thử thay đổi một biến và đo lại.** Không tăng đồng thời concurrency, prefetch và DB pool rồi kết luận biến nào giúp ích.

## 12. Tình huống A — Không có consumer

Giả sử:

```text
queue=orders.created.q
consumers=0
consumer_capacity=0%
messages_ready=12,000 and increasing
messages_unacknowledged=0
publish_rate=80/s
ack_rate=0/s
```

Các giả thuyết ưu tiên:

- Deployment consumer bị scale về 0, crash loop hoặc không được scheduler chạy.
- Spring `@RabbitListener` không được đăng ký do bean profile/feature flag.
- Sai tên vhost/queue hoặc chưa có permission `read`.
- AMQP/TLS credentials hết hạn; connection/channel không được tái lập.
- Queue declare thất bại (queue type/arguments mismatch).
- Consumer bị cancel do queue delete, policy hoặc timeout.
- Application startup phụ thuộc DB/HTTP và chưa khởi động listeners.

Hướng xử lý: khôi phục consumer **sau khi xác minh nguyên nhân**. Không restart RabbitMQ broker khi chỉ có một deployment consumer bị lỗi. Nếu app cần luôn có ít nhất một consumer, tạo alert trên **consumers=0 + backlog>0** trong vài phút thay vì alert bất cứ khi nào consumers=0.

## 13. Tình huống B — Nhiều consumer nhưng thiếu throughput

Giả sử:

```text
consumers=12
consumer_capacity=0.42
ready=48,000 (growing)
unacked=120
prefetch=10 / consumer
acks=65/s
incoming=190/s
DB connection pool active=100%, pending requests rising
```

`unacked≈consumers×prefetch`, capacity thấp và ACK rate thấp hơn incoming cho thấy deliveries thường chờ consumer giải phóng slot. Nhưng **nguyên nhân gốc nhiều khả năng là DB pool**, không phải số consumers.

**Tăng 12 → 24 consumers** có thể khiến database phải xếp hàng thêm; throughput business có thể vẫn quanh 65/s, ACK latency tăng, timeout và redelivery nhiều hơn.

Thứ tự cải thiện:

1. Đo database query duration, connection pool wait, lock contention, slow queries.
2. Tối ưu transaction, index và khối lượng I/O.
3. Nếu DB có spare capacity, tăng concurrency theo từng nấc (12 → 16 → 20), đo lại.
4. Điều chỉnh prefetch để tránh starvation nhưng kiểm tra unacked memory.
5. Dùng rate limiter/traffic smoothing nếu upstream vượt năng lực bền vững.
6. Nếu chỉ một hàng đợi trở thành nút thắt broker, xem xét sharding.
7. Đối chiếu kết quả với **business commit rate và oldest pending age**, không chỉ capacity.

## 14. Tình huống C — Capacity 100% nhưng SLA vẫn thất bại

Ví dụ:

```text
consumer_capacity=1.0
consumers=6
ready≈0
unacked≈0
ack_rate≈0
business_success≈0
publisher_returns↑
```

Capacity 100% có thể do **không có message được giao**. Nếu producer đang publish sai routing key, queue không có traffic và consumer vẫn rảnh. Dashboard “100% capacity” lúc này chỉ trả lời rằng queue sẵn sàng giao ngay **nếu có message**, không chứng minh hệ thống gửi đúng.

Hãy kiểm tra:

- Producer publisher confirms/mandatory returns.
- Exchange, bindings, vhost và routing keys.
- Upstream event generation rate và outbox backlog.
- RabbitMQ queue message ingress, không chỉ consumer metric.
- Synthetic end-to-end probe có event ID riêng và business completion.
- Nếu dùng federation/Shovel, link state và message flow qua biên hệ thống.

**Bài học:** consumer capacity là chỉ báo phía queue, không thay thế xác minh toàn bộ pipeline.

## 15. Tình huống D — Retry storm và throughput ảo

Một consumer nhận message lỗi schema, xử lý không thành công, `basic.nack(requeue=true)` và lặp ngay. Broker có thể ghi nhận delivery và re-delivery rate rất cao, nhưng không có event nào được xử lý thành công.

| Tín hiệu | Có thể thấy |
| --- | --- |
| Delivery rate | Cao |
| Redelivery rate | Rất cao |
| ACK rate | Có thể thấp, hoặc cao nếu handler bắt lỗi rồi ACK |
| Business commit rate | Thấp/gần 0 |
| Queue ready/unacked | Dao động, không phản ánh tiến độ thật |
| Consumer CPU | Tăng do giải mã/exception/logging |
| DLQ | Có thể bằng 0 nếu requeue vô hạn |

Không “sửa” bằng cách thêm consumers. Cần phân loại lỗi **transient** với **permanent**, bounded retry, DLX/DLQ, backoff và dead-letter strategy phù hợp. Với quorum queues, delivery limit/poison-message behavior phụ thuộc version/policy; phải đặt chính sách rõ và test.

Một pipeline đáng tin cậy cần đo:

```text
useful_success_rate = unique logical event IDs committed/s
retry_delivery_rate = redelivered attempts/s
failure_ratio = failed attempts / attempted deliveries
```

**Consumer capacity cao, delivery rate cao không tự chứng minh useful throughput cao.**

## 16. Cách xem các chỉ số qua CLI và Management API

Trong môi trường có quyền quản trị trên đúng broker/vhost:

```bash
# Thống kê queue tại vhost orders.
rabbitmqctl list_queues -p orders \
  name type state consumers messages_ready \
  messages_unacknowledged messages

# Đọc danh sách consumer registrations.
rabbitmqctl list_consumers -p orders \
  queue_name channel_pid consumer_tag ack_required prefetch_count active

# Đối với quorum queue, kiểm tra leader/member:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Một số trường CLI/định dạng output thay đổi theo RabbitMQ version. Nếu một field không được hỗ trợ, xem `rabbitmqctl help list_queues` hoặc `help list_consumers` và Management API tương ứng. Các lệnh này dùng Erlang distribution/CLI cookie; **CLI không kết nối được chưa đủ để kết luận ứng dụng AMQP bị hỏng**.

### Management HTTP API

Với `rabbitmq_management` được bật:

```text
GET /api/queues/{vhost}/{name}
GET /api/queues/{vhost}
GET /api/consumers/{vhost}
```

Ví dụ nội dung **minh họa** từ queue detail response:

```json
{
  "name": "orders.created.q",
  "vhost": "orders",
  "consumers": 6,
  "consumer_capacity": 0.64,
  "messages_ready": 5400,
  "messages_unacknowledged": 60,
  "messages": 5460
}
```

Các field khác còn có thể xuất hiện và một số field tùy queue type/version. Vhost/tên queue trong URL phải **percent-encode** theo đúng path segment; ví dụ vhost `/` không được chèn thô vào path.

Ví dụ gọi API qua HTTPS, credential cất trong file cấu hình curl do hạ tầng cấp:

```bash
curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  'https://mq-monitor.example.net:15671/api/queues/orders/orders.created.q'
```

Không đưa password vào shell history hoặc tắt TLS certificate verification bằng `-k` để tiện chẩn đoán production. API có thể thiếu một vài trường ở queue không active/không có statistics collection; phải kiểm tra data freshness.

## 17. Prometheus: thu thập hiệu quả mà không làm quá tải broker

RabbitMQ có plugin `rabbitmq_prometheus`, endpoint mặc định `15692`. Phải scrape **mọi node cần quan sát**, nhưng không nhất thiết scrape **mọi metric của mọi queue/channel** ở độ phân giải 1 giây.

```bash
# Chỉ trên node test/đã được cấp quyền.
rabbitmq-plugins enable rabbitmq_prometheus

# Endpoint mặc định, thường giới hạn trong private network.
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

Theo tài liệu RabbitMQ, có các endpoint:

| Endpoint | Cách dùng |
| --- | --- |
| `/metrics` | Metrics tổng hợp, thường rẻ hơn, phù hợp baseline monitoring |
| `/metrics/per-object` | Nhiều metrics từng entity; đắt khi số queues/channels lớn |
| `/metrics/detailed` | Chọn metric families và lọc vhost/queue; phù hợp dashboards chi tiết |

`/metrics/detailed` **không tự trả metric families nào nếu không chỉ định**. Ví dụ:

```text
GET /metrics/detailed?vhost=orders&family=queue_coarse_metrics&family=queue_consumer_count
```

Lệnh trên cho `ready`, `unacked`, `messages` và consumer count. Nếu cần capacity cùng delivery/ACK rates:

```text
GET /metrics/detailed?vhost=orders&queue=^orders[.]created[.]q$&family=queue_metrics&family=queue_delivery_metrics
```

**Lưu ý hiệu năng:** `queue_metrics` có thể tốn tài nguyên hơn `queue_coarse_metrics` và `queue_consumer_count`. Chỉ scrape capacity cho các queues quan trọng hoặc giảm tần suất; trên cluster hàng chục nghìn queues, đừng bật `per-object` toàn bộ chỉ để lấy một tín hiệu.

### Tên metric chính thức cần biết

| Metric với `/metrics/detailed` | Family | Ý nghĩa |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | `queue_coarse_metrics` | Messages ready |
| `rabbitmq_detailed_queue_messages_unacked` | `queue_coarse_metrics` | Messages unacknowledged |
| `rabbitmq_detailed_queue_messages` | `queue_coarse_metrics` | Tổng ready + unacked |
| `rabbitmq_detailed_queue_consumers` | `queue_consumer_count` hoặc `queue_metrics` | Registered consumers |
| `rabbitmq_detailed_queue_consumer_capacity` | `queue_metrics` | Consumer capacity theo phân số |
| `rabbitmq_detailed_queue_consumer_utilisation` | `queue_metrics` | Tên tương đương legacy |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | `queue_delivery_metrics` | Deliveries với manual acknowledgement |
| `rabbitmq_detailed_queue_messages_delivered_total` | `queue_delivery_metrics` | Deliveries với automatic acknowledgement |
| `rabbitmq_detailed_queue_messages_acked_total` | `queue_delivery_metrics` | ACKs từ consumers |
| `rabbitmq_detailed_queue_messages_redelivered_total` | `queue_delivery_metrics` | Redeliveries |

Không cộng `delivered_ack_total` và `delivered_total` mà không hiểu nghĩa manual/auto acknowledgement. Với listener Spring AUTO, broker vẫn dùng **manual acknowledgement** ở giao thức, nên delivery thường thuộc family `delivered_ack_total`.

Các tên trên có trong tài liệu RabbitMQ cho detailed metrics; khi viết query production cần xác nhận **metric và labels thực sự xuất hiện ở broker version đó**. Prometheus có thể scrape từ nhiều node và dùng cùng vhost/queue names, nên cần nhãn **cluster/environment** để tránh trộn dữ liệu nhiều cụm.

## 18. Prometheus scrape config và truy vấn minh họa

```yaml
scrape_configs:
  - job_name: rabbitmq-queue-coarse
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      family: [queue_coarse_metrics, queue_consumer_count]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod

  - job_name: rabbitmq-consumer-detailed
    scrape_interval: 60s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      queue: ["^orders[.]created[.]q$"]
      family: [queue_metrics, queue_delivery_metrics]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod
```

Ví dụ dành cho môi trường private network, nơi RabbitMQ Prometheus listener đã có bảo vệ tương ứng; **không expose port metrics công khai**. Nếu dùng Kubernetes, có thể thay bằng ServiceMonitor/PodMonitor và cấu hình TLS/auth theo hạ tầng.

### PromQL: consumer count theo queue

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_consumers{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.q"
  }
)
```

### PromQL: ready/unacked

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

**Vì sao dùng `max by` trong ví dụ?** Với metrics queue per-node được thu thập từ nhiều RabbitMQ nodes, không được cộng mọi giá trị per-queue trên các nodes một cách mù quáng. `max` được dùng như ví dụ bảo thủ để không nhân đôi các gauge có thể xuất hiện trùng. Nhưng khi queue leader chuyển, scrape stale hoặc replica reporting khác nhau, cần hiểu **nơi metric được xuất**; dashboard production nên map theo queue leader/metric ownership đúng version và chỉ tổng hợp khi có căn cứ. Không áp `max` lên mọi counter/rate mà không kiểm tra semantics.

### PromQL: consumer capacity

```promql
max by (cluster, vhost, queue) (
  rabbitmq_detailed_queue_consumer_capacity{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }
)
```

Trong Grafana có thể hiển thị `0.64` thành **64%** bằng unit percent (0–1). Tránh nhân 100 rồi lại chọn unit percent 0–1, vì sẽ xuất hiện giá trị 6.400%.

### PromQL: ACK rate (đếm deliveries được ACK)

```promql
sum by (cluster, vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    cluster="orders-prod", vhost="orders", queue="orders.created.q"
  }[5m])
)
```

**Cảnh báo về double count và leader migration:** đây là ví dụ cách lấy rate từ một counter. Trước khi sử dụng `sum by` trên metrics queue được scrape từ nhiều nodes, phải xác minh counter chỉ xuất trên một node/leader cho queue ở mỗi thời điểm và xử lý reset/leader change. Nếu cùng counter được báo trên nhiều nodes, phép cộng sẽ nhân đôi; cần dedup theo ownership hoặc recording rules tương ứng.

### Lấy ingress rate từ đâu?

Ưu tiên app instrument **logical publish confirmed events** theo business ID, thay vì suy mỗi publish attempt là một event mới. RabbitMQ có các counter publish theo queue/exchange/channel tùy metric family, nhưng có thể có duplicates, returns, TTL/overflow và nhiều đường routing. Bài test capacity nên dùng **observed enqueue rate + business commit rate** với cách đếm nhất quán.

## 19. Alerting: phát hiện thiếu năng lực mà không gây alarm giả

Chỉ cảnh báo `consumer capacity < 80%` là quá đơn giản: một queue có traffic ngắt quãng và capacity thấp nhất thời chưa chắc vi phạm SLA; một queue idle có capacity 100% vẫn có thể có lỗi routing.

Một cảnh báo có hành động thường kết hợp:

1. **Có backlog hoặc backlog age tăng.**
2. **Tốc độ hoàn tất thấp hơn tốc độ đến** trong một cửa sổ đủ dài.
3. **Consumer count/active count/capacity** cho biết điểm nghi vấn.
4. **Business SLO** đã hoặc sắp bị vi phạm.
5. Có ownership/on-call và runbook rõ.

### Alert A — Queue quan trọng có backlog nhưng không có consumers

```yaml
groups:
  - name: rabbitmq-consumer-capacity
    rules:
      - alert: RabbitMQQueueHasBacklogButNoConsumers
        expr: |
          (
            max by (cluster,vhost,queue) (
              rabbitmq_detailed_queue_messages_ready{
                cluster="orders-prod",vhost="orders",queue="orders.created.q"
              }
            ) > 0
          )
          and on (cluster,vhost,queue)
          (
            max by (cluster,vhost,queue) (
              rabbitmq_detailed_queue_consumers{
                cluster="orders-prod",vhost="orders",queue="orders.created.q"
              }
            ) == 0
          )
        for: 5m
        labels:
          severity: warning
          team: orders
        annotations:
          summary: "RabbitMQ queue has pending messages but no consumers"
          description: "Inspect listener deployment, permissions and recovery."
```

Alert này cần cả hai metric families `queue_coarse_metrics` và `queue_consumer_count`. Nếu metric **vắng hẳn** vì scrape lỗi hoặc queue bị xóa, biểu thức so sánh với 0 có thể không bắt được; cần alert target down/missing queue riêng.

### Alert B — Capacity thấp và backlog đang tăng

```promql
(
  avg by (cluster,vhost,queue) (
    avg_over_time(rabbitmq_detailed_queue_consumer_capacity{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[10m])
  ) < 0.8
)
and on (cluster,vhost,queue)
(
  max by (cluster,vhost,queue) (
    delta(rabbitmq_detailed_queue_messages_ready{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[10m])
  ) > 0
)
```

Đây là **biểu thức khởi đầu**: `delta` là ước lượng biến động gauge qua cửa sổ, không phải tốc độ event chính xác, và có thể nhiễu khi queue leader chuyển hoặc metric thưa. Cần hiệu chỉnh khoảng thời gian/ngưỡng và đo latency nghiệp vụ; khi có nhiều series duplicate từ nodes, phải normalize trước khi average/delta.

### Alert C — SLO age bị vi phạm

Nếu ứng dụng xuất metric riêng `app_orders_oldest_pending_age_seconds` (định nghĩa chính xác: tuổi sự kiện chờ xử lý lâu nhất):

```promql
max by (cluster, service) (
  app_orders_oldest_pending_age_seconds{service="orders-consumer"}
) > 300
```

Đây là **metric do ứng dụng tự tạo**, không phải RabbitMQ metric có sẵn. Ví dụ SLA 5 phút chỉ là minh họa. Có thể có message head timestamp trong detailed queue metrics, nhưng không nên coi nó luôn phản ánh **business enqueue age** hay mọi dạng retry/DLQ. Đối với nghiệp vụ quan trọng, đo bằng event/outbox ledger.

### Có nên alert capacity bằng một ngưỡng cố định?

Chỉ sau khi biết baseline/peak load. Ví dụ `capacity=70%` nhưng oldest age vẫn 0,05 giây, arrival rate ổn định và database có headroom thì chưa chắc cần can thiệp. Ngược lại capacity 95% nhưng backlog age vượt SLA trong burst có thể vẫn cần scale hoặc admission control.

## 20. Spring Boot listener concurrency: cấu hình và phép đo

Ví dụ `SimpleRabbitListenerContainerFactory` do Spring Boot auto-configured:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_consumer
    password: ${RABBITMQ_CONSUMER_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 12
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Giải thích:**

- `concurrency=4` là số consumer ban đầu cho Simple listener container, phụ thuộc số queue/container.
- `max-concurrency=12` cho phép container điều chỉnh số consumers trong phạm vi đó theo điều kiện tăng/giảm động của **SMLC**.
- `prefetch=20` là số unacked deliveries tối đa theo consumer trong semantics RabbitMQ thông dụng, không phải 20 threads.
- `acknowledge-mode=auto` là Spring container ACK sau khi listener hoàn tất thành công.
- `default-requeue-rejected=false` có thể reject không requeue khi listener lỗi; cần **DLX/DLQ đã provision** để tránh silent discard.
- Kết nối AMQPS và password nên inject qua secrets; không lưu plain password ở Git.

### Simple vs Direct listener container

| Đặc điểm | SimpleMessageListenerContainer | DirectMessageListenerContainer |
| --- | --- | --- |
| Concurrency | `concurrentConsumers` và `maxConcurrentConsumers` | `consumersPerQueue` |
| Cơ chế thực thi | Container quản lý consumers và executors | Consumer dispatch được gắn trực tiếp với client threads |
| Điều chỉnh | Có cơ chế scaling nội bộ theo activity | Có thể cấu hình consumers/queue và thay đổi |
| Tuning | Chú ý task executor và batch/ACK settings | Chú ý executor client, số queues và consumer registrations |

Với Boot property `spring.rabbitmq.listener.type=direct`, cần dùng nhóm `spring.rabbitmq.listener.direct.*` thay vì giả định `simple.concurrency` còn tác dụng. Kiểm tra **phiên bản Spring Boot** và effective container type; không chỉ nhìn file YAML.

### SMLC max concurrency không phải autoscaling toàn hệ thống

Container có thể tăng consumers bên trong một pod khi workload tăng, nhưng:

- Không tự tạo thêm Kubernetes pods.
- Không mở rộng DB connections không giới hạn.
- Không nâng năng lực broker queue leader.
- Có thể cạnh tranh CPU/heap với chính process app.
- Dynamic consumer scaling có thời gian phản ứng và điều kiện activity riêng.

Đo `queue consumers` sau khi deploy để xác minh cấu hình thực sự có hiệu lực, thay vì chỉ tin vào `max-concurrency=12`.

## 21. Spring AMQP: đo thời gian xử lý và business outcomes

RabbitMQ metrics cho biết queue, nhưng không biết toàn bộ tác vụ nghiệp vụ. Dùng **Micrometer** trong Spring Boot để đo thời gian và outcome của listener, kết hợp trace/correlation ID.

Ví dụ listener gọi service transactional, chỉ đếm **business success sau khi service hoàn tất**:

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private static final String QUEUE = "orders.created.q";

    private final OrderEventService service;
    private final MeterRegistry meters;
    private final Timer processingTimer;

    public OrderEventListener(OrderEventService service,
                              MeterRegistry meters) {
        this.service = service;
        this.meters = meters;
        this.processingTimer = Timer.builder(
                "app.rabbitmq.consumer.processing.duration")
                .tag("queue", QUEUE)
                .description("End-to-end synchronous handler processing")
                .register(meters);
    }

    @RabbitListener(queues = QUEUE)
    public void onEvent(OrderCreated event) {
        try {
            // service.processOnce là public @Transactional method
            // của bean khác, commit trước khi method return.
            processingTimer.record(() -> service.processOnce(event));

            meters.counter(
                    "app.rabbitmq.consumer.processed",
                    "queue", QUEUE,
                    "outcome", "success"
            ).increment();

            // Spring AUTO ACK khi listener return bình thường.
        } catch (RuntimeException ex) {
            meters.counter(
                    "app.rabbitmq.consumer.processed",
                    "queue", QUEUE,
                    "outcome", "failure"
            ).increment();

            // Propagate để container retry/NACK/DLQ theo policy.
            throw ex;
        }
    }
}
```

Đoạn code giả định `OrderCreated` có converter tương thích và `OrderEventService.processOnce` là bean transactional xử lý đồng bộ. Nếu business service là async, cần chờ completion/thiết kế ACK tương ứng; không đo timer chỉ đến lúc submit task rồi coi là xử lý xong.

### Đo idempotency riêng

Trong `processOnce`, cần một `eventId` ổn định và bảng unique constraint `processed_events` hoặc idempotency store. Khi duplicate đến:

- Không làm lại side effect.
- Vẫn ACK message hợp lệ sau khi xác định đã xử lý.
- Ghi metric `outcome=duplicate` riêng, tránh đếm duplicate là **new business success**.
- Không dùng `deliveryTag` hoặc cờ `redelivered` làm khóa dedup toàn hệ thống.

Nếu một workflow có external HTTP side effect ngoài transaction DB, phải dùng idempotency key ở API đích hoặc outbox/saga; RabbitMQ không bảo đảm exactly-once business processing.

### Cardinality của metrics

Các tags nên có số giá trị giới hạn: `queue` trong danh sách quản lý, `service`, `outcome`, `region`. **Không** tag `eventId`, order ID, customer ID, dynamic routing keys hoặc exception message vào metrics. Chúng làm Prometheus series bùng nổ. Tracing/logs có thể giữ correlation ID được kiểm soát quyền/PII riêng.

## 22. Java RabbitMQ client thuần: basicQos và manual ACK

Ví dụ Java client thuần:

```java
package com.example.orders.consumer;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

public class BasicConsumerExample {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("orders-consumer");
        Channel channel = connection.createChannel();

        channel.basicQos(10, false); // Per-consumer prefetch theo RabbitMQ.

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                // Xử lý đồng bộ và lưu trạng thái nghiệp vụ bền vững.
                processBusinessEvent(delivery.getBody());

                // Chỉ ACK sau khi việc xử lý hoàn tất thành công.
                channel.basicAck(tag, false);
            } catch (Exception failure) {
                // Cần DLX/DLQ hoặc retry phù hợp; không requeue vô hạn.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume("orders.created.q", false, callback, tag -> {});

        // Đây là ví dụ minh họa; process thực tế giữ connection sống,
        // thực hiện graceful shutdown và đóng channels khi kết thúc.
    }

    private static void processBusinessEvent(byte[] body) {
        // Implementation có transaction, idempotency và metrics.
    }
}
```

**Giới hạn ví dụ:** không có TLS/credential production, storage/idempotency implementation hoặc thread lifecycle thực. `Channel` không được chia sẻ để thao tác đồng thời không kiểm soát giữa nhiều threads. Nếu consumer callback chạy lâu, chú ý callback dispatch và executor của Java client. Đối với dự án Spring, ưu tiên để `@RabbitListener` container quản lý concurrency/ACK thay vì tự tạo channel.

## 23. Autoscaling: khi nào tăng consumers là đúng?

Có ba cách cải thiện throughput:

1. **Scale up trong ứng dụng:** thêm consumers/threads trong cùng pod/process nếu CPU, heap và DB có headroom.
2. **Scale out ứng dụng:** tăng số pods/instances, mỗi pod có giới hạn consumers/prefetch rõ.
3. **Thay đổi kiến trúc:** chia một hot queue thành nhiều queues/shards, batch xử lý, partition theo aggregate ID, tối ưu database, giảm cost/message.

```mermaid
flowchart TD
    M[Queue backlog and age rising] --> D{Downstream has headroom?}
    D -->|Yes| Q{Single active consumer or ordering limit?}
    Q -->|No| S[Scale consumers/pods gradually]
    Q -->|Yes| P[Partition by key or redesign ordering]
    D -->|No| B[Fix DB/API bottleneck, admission control]
    S --> V[Recheck useful commit rate, age and errors]
    P --> V
    B --> V
```

### Một queue không scale vô hạn

Một queue RabbitMQ có giới hạn về mức song song xử lý ở **queue process/leader**. Khi nhiều consumers đã có đầy đủ credit và broker CPU/disk/network trở thành nút thắt, tăng consumers thêm nữa không chắc giúp ích. Với workload throughput rất cao, RabbitMQ khuyến nghị xem xét **nhiều queues/partitioning**, hoặc stream/partitioned streams khi phù hợp use case, thay vì chỉ nâng prefetch vô hạn.

### Autoscaling dựa trên queue depth

KEDA/HPA hoặc controller khác có thể scale theo queue length, nhưng cần:

- **Minimum replicas** nếu phải tránh consumer count = 0 ở hệ thống nhạy latency.
- **Maximum replicas** theo DB/API capacity, tránh scale làm nghẽn hạ tầng phụ thuộc.
- **Cooldown/stabilization windows** để tránh oscillation.
- **Backlog age/SLO** thay vì chỉ số message.
- **Message processing cost** thay đổi theo payload type.
- **Retry/DLQ traffic** để không nhầm lỗi độc hại với tải hữu ích.
- **SAC/ordering**: tăng pods không tăng active consumers.
- **Graceful shutdown**: xử lý in-flight và requeue có kiểm soát.

Không chạy autoscaling trực tiếp từ `consumer_capacity < 0.8` mà không xét business throughput và giới hạn downstream. Capacity thấp không chứng minh thêm consumers sẽ giải quyết được nút thắt.

## 24. Capacity planning theo peak và khả năng chịu lỗi

Lập kế hoạch không chỉ cho traffic bình quân. Cần tính cả:

- Peak `λ` theo giờ/ngày, burst kéo dài bao lâu.
- Consumer processing p95/p99, không chỉ average.
- Retry ratio và poison-message volume.
- Phần headroom khi một pod/availability zone thất bại.
- Database connections, CPU/memory limits, broker queue throughput.
- Độ dài backlog cho phép và **RTO để drain**.
- SLA thời gian xử lý của message cũ nhất.
- Quorum queue node loss/leader failover và consumer reconnect.

### Ví dụ khi mất một availability zone

Nếu deployment 3 AZ có tổng 12 active consumers (4 mỗi AZ), mỗi consumer xử lý ổn định 25 msg/s:

```text
normal capacity ≈ 12 × 25 = 300/s

lose one AZ:
remaining consumers = 8
remaining capacity ≈ 8 × 25 = 200/s

peak arrival = 240/s
backlog growth during incident ≈ 40 msg/s
```

Hệ thống có thể đáp ứng bình thường nhưng **thiếu khả năng xử lý khi mất AZ**. Capacity planning đúng cần dự báo thời gian outage, retention TTL và tốc độ xử lý sau khi phục hồi. Nếu chỉ nhìn tổng consumers khi cluster bình thường, sẽ bỏ qua trường hợp này.

### Workload có chi phí không đồng đều

Nếu 90% events xử lý 10 ms nhưng 10% cần call API 5 giây, throughput phụ thuộc vào phân phối thời gian xử lý và fairness. Một consumer bị giữ bởi “slow events” có thể làm ACK latency p99 tăng. Có thể dùng queue riêng cho slow jobs, classifier, prefetch thấp cho workload mất cân đối hoặc worker pool có semaphore; không dùng một trung bình duy nhất để xác định capacity.

## 25. Dashboard quan sát consumer capacity

Một dashboard thực dụng chia thành các nhóm:

| Khu vực | Panels | Câu hỏi |
| --- | --- | --- |
| **Business SLO** | Oldest pending age, p95/p99 end-to-end, unique success rate | Khách hàng có được phục vụ đúng hạn không? |
| **Queue backlog** | Ready, unacked, total, DLQ/retry | Công việc đang chờ ở đâu? |
| **Flow rates** | Publish/enqueue, deliver, ACK, redelivery | Tốc độ vào/ra có cân bằng? |
| **Consumers** | Registered, active count, capacity | Thiếu consumers hay slots giao? |
| **Application** | Handler p95/p99, transaction failures, DB pool waits, CPU/heap | Nút thắt nằm ở worker hay dependency? |
| **Broker** | Quorum leader/members, disk/memory alarms, connection churn | Node/cluster có khỏe không? |
| **Recovery** | Reconnects, consumer cancellations, duplicate hits | Khả năng phục hồi có làm tăng tải? |

### Ba hình phải xem cùng

```mermaid
flowchart LR
    A[Incoming logical event rate λ] --> DIFF{Compare to business throughput}
    B[Unique successful business rate μ_total] --> DIFF
    DIFF --> G[Backlog growth and oldest age]
    C[Consumer capacity + consumers + prefetch] --> R[Locate delivery bottleneck]
    D[DB pool + p99 latency + errors] --> R
    G --> DEC[Capacity and SLO decision]
    R --> DEC
```

Không dùng consumer capacity thay mọi biểu đồ khác. Nó đặc biệt hữu ích khi queue có traffic và có consumers; còn khi không có message flow, hãy ưu tiên pipeline/producer metrics và synthetic probes.

### Hiển thị metric 0..1 cho chính xác

Nếu Prometheus trả `rabbitmq_detailed_queue_consumer_capacity=0.42`, panel phải ghi **42%**. Với Grafana unit “Percent (0.0–1.0)” thì giữ nguyên 0.42; với unit “Percent (0–100)” mới nhân 100. Đặt label “Consumer capacity (delivery availability, not CPU)” để người trực không hiểu sai.

## 26. Runbook khi phát hiện queue xử lý không kịp

### Bước 1 — Xác minh cảnh báo và phạm vi

- Queue, vhost và cluster nào?
- Bắt đầu từ khi nào, có release/scale/cert rotation gần đây không?
- Oldest pending age hay p99 SLA đã bị vi phạm chưa?
- Incoming logical events và successful business commit rate thay đổi ra sao?
- Có các retries/duplicates làm méo metric không?

### Bước 2 — Đối chiếu consumer và queue

```bash
rabbitmqctl list_queues -p orders \
  name consumers messages_ready messages_unacknowledged messages

rabbitmqctl list_consumers -p orders \
  queue_name consumer_tag ack_required prefetch_count active

rabbitmq-diagnostics -q alarms
rabbitmq-queues quorum_status -p orders orders.created.q
```

Đồng thời xem app deployments, logs và Actuator/Micrometer. Nếu consumer count bằng 0, điều tra startup/auth/queue trước. Nếu count lớn và unacked cao, nhìn processing/downstream.

### Bước 3 — Xác định giới hạn thực

- CPU/GC/thread pool có đầy?
- Database pool waiting, locks, slow SQL?
- HTTP downstream có timeouts/`429`/`5xx`?
- Prefetch có làm consumer giữ nhiều message hơn năng lực xử lý?
- SAC hoặc business serialisation giới hạn chỉ một active worker?
- RabbitMQ queue leader CPU/disk hoặc quorum bị nghẽn?
- Retry loop/DLQ tăng?
- Có consumer group/stream offset lag khác queue AMQP thường không?

### Bước 4 — Can thiệp ít rủi ro nhất

1. Nếu consumer chết: khôi phục app, không restart broker vô cớ.
2. Nếu downstream nghẽn: khắc phục dependency, giảm admission/parallelism nếu cần.
3. Nếu đủ headroom: tăng concurrency/pods từng bước.
4. Tuning prefetch có kiểm soát, không đặt unlimited.
5. Với poison messages: áp dụng bounded retry/DLQ và sửa schema.
6. Khi cần throughput cao hơn single queue: phân vùng/partition theo aggregate key.
7. Theo dõi backlog drain và ID được business commit đúng.
8. Rollback scaling nếu latency/timeout/DB lock tăng.

### Bước 5 — Chứng minh đã phục hồi

Không chỉ kiểm tra `consumer_capacity=100%`. Cần:

- Arrival và useful business throughput cân bằng trong traffic bình thường.
- Ready/unacked ổn định hoặc giảm đúng kỳ vọng.
- Oldest event age về dưới SLO.
- Retry/DLQ, duplicate rate không tăng ngoài baseline.
- DB/API error, GC/CPU và connection pool trở về vùng an toàn.
- Đối soát logical event IDs nếu đã có in-doubt/replayed events.

## 27. Thiết kế kiểm thử tải tái tạo thiếu consumer capacity

**Lưu ý an toàn:** chỉ chạy tải/chaos test trên RabbitMQ lab hoặc môi trường performance được cấp riêng. Không bơm hàng trăm nghìn message vào vhost production để “xem capacity có lên 100% không”.

Một setup gợi ý:

- Broker test có exchange `orders.events` và queue `orders.created.q` đã tạo đúng type.
- Producer lưu event IDs, dùng publisher confirms.
- Consumer Spring AMQP đồng bộ, ACK sau transaction.
- Database test có unique constraint để chống duplicate.
- Micrometer/Prometheus đo processing p95, success/failure, backlog age.
- Script phát event theo rate cố định rồi tăng dần.

### Test 1 — Idle baseline

1. Start 2 consumers và xác minh đã subscribe.
2. Không publish message trong một khoảng ngắn.
3. Ghi `consumers=2`, capacity có thể **100%**.
4. Ghi business throughput = 0 đúng vì không có traffic.
5. Giải thích vì sao capacity 100% ở đây **không chứng minh** khả năng xử lý peak.

### Test 2 — Tăng tải vượt throughput

1. Publish 100 msg/s khi app chỉ xử lý ~50 msg/s.
2. Đo `ready` tăng, unacked, capacity, ACK/s và business commits/s.
3. Ước lượng backlog growth ~50 msg/s trong giả định ổn định.
4. Xác minh oldest pending age tăng.
5. Kiểm tra alert có nhận diện “consumer dưới năng lực yêu cầu” không.

### Test 3 — Điều chỉnh prefetch

1. Giữ consumer count và traffic cố định.
2. Thử prefetch lần lượt 1, 10, 50.
3. Đo throughput, memory, unacked, p99 processing và redelivery khi restart.
4. Chọn giá trị cân bằng không làm consumer giữ quá nhiều deliveries.
5. Không kết luận prefetch=50 luôn tốt hơn 10 nếu bottleneck là DB.

### Test 4 — Tăng concurrency

1. Từ 2 active consumers tăng lên 4 rồi 8 theo nấc.
2. Giữ nguồn traffic, database và payload workload ổn định.
3. Kiểm tra active consumer count, throughput hữu ích, CPU/DB pool.
4. Nếu throughput plateau nhưng DB latency tăng, ghi rõ bottleneck downstream.
5. Đảm bảo idempotency, ACK và DLQ behavior vẫn đúng.

### Test 5 — Single Active Consumer

1. Trên queue test riêng, bật SAC khi tạo queue.
2. Đăng ký 5 consumers.
3. Xác minh chỉ một consumer active theo flag và delivery.
4. Tăng replicas/pods; xác nhận throughput không tăng tuyến tính.
5. Thử active consumer failover và nhận diện duplicate/redelivery.

### Test 6 — Consumer crash và redelivery

1. Cho listener nhận message với prefetch xác định.
2. Kill consumer test trước ACK.
3. Kiểm tra unacked messages trở lại trạng thái có thể redeliver khi connection đóng.
4. Khôi phục consumer, đo duplicate deliveries và drain time.
5. Xác minh không có duplicate business side effects.

### Test 7 — Downstream DB bottleneck

1. Giới hạn database pool hoặc tạo query chậm có kiểm soát trong lab.
2. Quan sát consumer capacity giảm nếu prefetch slots bị chiếm, unacked tăng.
3. Tăng consumers trong giới hạn an toàn, đo DB wait/timeout.
4. Chứng minh “thêm consumer không tự tăng throughput nếu bottleneck chung”.
5. Khôi phục DB, đo thời gian xử lý backlog.

### Test 8 — Alert và telemetry failure

1. Dừng consumer và để queue có backlog: alert “no consumers” phải xuất hiện.
2. Bỏ scrape một RabbitMQ node: target down alert hoạt động, không báo sai capacity=0.
3. Gây một spike ngắn dưới cửa sổ `for`: không cần kích hoạt pager.
4. Khôi phục metrics và consumer, xác minh alert tự resolve đúng.
5. Đối chiếu dashboard với business ledger, không dùng metric stale.

## 28. Bài thực hành tổng hợp: sizing cho dịch vụ xử lý đơn hàng

**Yêu cầu:** một hệ thống nhận trung bình 180 events/s, peak 300 events/s trong 10 phút. Một consumer ở tải đại diện đạt 30 unique business commits/s; DB chịu tối đa khoảng 250 commits/s; backlog tuổi tối đa 5 phút theo SLO.

### Phần A — Ước lượng sơ bộ

1. Tính số consumers để chịu trung bình 180/s ở 80% headroom.
2. Tính số consumers để chịu peak 300/s theo cùng giả định.
3. So sánh `N×μ` với DB cap 250/s.
4. Giải thích tại sao tăng consumer không đạt được 300/s khi DB cap 250/s.
5. Với peak kéo dài 600 giây và DB cap 250/s, ước lượng backlog tăng khoảng `(300-250)×600=30.000` events nếu input ổn định và không có backpressure.
6. Nếu sau peak incoming quay lại 180/s, tốc độ drain tối đa ~70/s theo giả định; 30.000 events cần ~429 giây để hết backlog, có thể ảnh hưởng SLO.
7. Đề xuất capacity tăng ở downstream, giảm admission/giới hạn peak hoặc đặt thiết kế phù hợp backlog age SLO.

### Phần B — Kiểm thử thực tế

1. Triển khai queue test, consumer và DB có số liệu kiểm chứng.
2. Tạo tải 180/s, ghi `consumers`, `capacity`, ready/unacked, p95/p99.
3. Tạo peak 300/s trong thời gian giới hạn phù hợp lab.
4. Đo throughput thực và backlog age; so với phép tính.
5. Điều chỉnh consumer concurrency/prefetch và **một biến mỗi lần**.
6. Kiểm tra business commit vs ACK và redelivery/DLQ.
7. Viết kết luận: giới hạn ở consumer, broker hay DB? Mức tăng capacity phù hợp và rủi ro scaling.

### Phần C — Báo cáo chuẩn

Báo cáo cần:

- Thông số cluster/queue type và số consumers active/registered.
- Prefetch, ACK mode, container type, pods và resource requests/limits.
- Incoming rate, delivery rate, ACK rate và **unique business success**.
- Consumer capacity trend với đúng đơn vị 0..1 hoặc %.
- Ready/unacked/backlog age và thời gian drain.
- CPU, heap, DB pool wait, downstream errors, retries/DLQ.
- Số event IDs thành công/trùng/thất bại, khả năng khôi phục.
- Kịch bản mất một pod/AZ và ước lượng headroom.
- SLO đạt/không đạt, đề xuất có bằng chứng, rollback plan.

### Tiêu chí đạt

Người học **không** chỉ nói “consumer capacity dưới 100% thì tăng consumer”. Phải dùng các metric và business evidence để xác định bottleneck, giải thích khi nào capacity 100% vẫn không đủ, biết lúc nào SAC/prefetch/downstream giới hạn và chọn cải thiện dựa trên SLO.

## 29. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Consumer count = số threads đang làm việc | Ước lượng concurrency sai | Phân biệt subscriptions/channels/threads |
| Capacity 80% = CPU consumer 80% | Chẩn đoán sai | Hiểu là khả năng queue giao ngay |
| Capacity 100% = performance tối ưu | Có thể chỉ queue rỗng | Xem traffic, ACK, business success |
| Consumers=0 luôn là incident | Queue có thể intentionally idle | Kết hợp backlog/SLO |
| Thấy 10 consumers nên nghĩ có 10 active workers | SAC có thể chỉ 1 active | Kiểm tra active flag/queue mode |
| Chỉ xem `messages_ready` | Bỏ qua unacked, DLQ | Ready + unacked + business ledger |
| ACK rate cao = business throughput cao | Duplicate/ACK sớm có thể che lỗi | Đếm unique committed IDs |
| Delivery rate cao = xử lý tốt | Requeue storm có thể inflate delivery | Theo dõi redelivery/failure |
| Tăng prefetch để tăng thread count | Không tạo concurrency, tăng unacked | Điều chỉnh consumers/worker pool riêng |
| Prefetch=0 cho mọi workload | Rủi ro memory/in-flight | Prefetch hữu hạn theo tải |
| Chỉ tăng consumer khi DB nghẽn | Tăng lock/connection contention | Fix downstream hoặc backpressure |
| Scale vô hạn một queue | Queue leader/broker có giới hạn | Sharding/partition hoặc stream |
| Hard-code consumer count theo số pods | Một pod có thể tạo nhiều subscriptions | Quan sát đăng ký thực |
| Đem app Rabbit health vào liveness | Broker outage làm pods restart storm | Liveness app nhẹ; monitoring riêng |
| Alert capacity thấp trong 1 scrape | Alert nhiễu | Rolling window + backlog age |
| Dùng per-object metrics toàn cluster 1s | Overhead lớn | Detailed filtered endpoint |
| Gộp metrics cùng queue name từ hai clusters | Trộn dữ liệu | Gắn cluster/vhost labels |
| Sum gauges qua nodes khi cùng queue xuất hiện nhiều nơi | Đếm đôi | Xác định owner và dedup |
| Không xử lý leader migration/stale metrics | Dashboard rate/alert sai | Data freshness và ownership-aware rules |
| Nuốt exception trong listener | Spring AUTO ACK sai | Propagate exception và DLQ |
| Dùng message ID làm Prometheus label | Cardinality explosion | Tags low cardinality |
| Chỉ tune average processing time | p99 chậm và slow jobs bị bỏ sót | Percentiles, histogram, backlog age |
| Retry vô hạn để “giữ message” | Redelivery loop và DB overload | Bounded retry, DLQ, backoff |
| Chạy stress test vào broker chung | Gây ảnh hưởng dịch vụ khác | Lab/performance cluster riêng |
| Tăng consumers dù business cần ordering | Phá ngữ nghĩa per-key | SAC/partition theo aggregate ID |

## 30. Câu hỏi tự kiểm tra

1. Consumer capacity là gì? Vì sao nó không phải CPU utilisation?
2. Capacity 100% khi queue rỗng có chứng minh chịu được peak không?
3. Capacity bằng 0 khi nào?
4. Consumer count, active consumers, channels, threads và pods khác nhau thế nào?
5. Single Active Consumer ảnh hưởng mối quan hệ giữa consumer count và throughput như thế nào?
6. `messages_ready` khác `messages_unacknowledged` ở đâu?
7. Vì sao `ready=0` nhưng `unacked=10.000` vẫn có thể là incident?
8. Vì sao phải so delivery/ACK rate với unique business commit rate?
9. Prefetch khác concurrency ra sao?
10. RabbitMQ `basicQos(10,false)` áp dụng giới hạn theo consumer như thế nào?
11. Tại sao prefetch rất lớn có thể gây vấn đề khi consumer chết?
12. Spring `AcknowledgeMode.AUTO` có đồng nghĩa AMQP autoAck=true không?
13. Khi nào tăng consumer không cải thiện throughput?
14. Nếu database connection pool đã bão hòa, điều chỉnh gì trước?
15. Một queue có giới hạn song song ở broker như thế nào?
16. Tại sao cần quan sát oldest pending event age thay vì queue depth một mình?
17. Ý nghĩa của công thức `N≈ceil(λ/(μ×utilisation_target))` là gì?
18. Với λ=240/s, μ=35/s, target load 80%, số workers ước lượng là bao nhiêu?
19. Tại sao `/metrics/detailed` cần truyền `family`?
20. `queue_coarse_metrics` khác `queue_metrics` về chi phí thu thập thế nào?
21. Những metric nào giúp phát hiện no-consumer và capacity bottleneck?
22. Vì sao không được cộng queue gauges từ nhiều nodes tùy tiện?
23. Vì sao cần label cluster trong Prometheus khi có nhiều RabbitMQ clusters?
24. Thế nào là một alert “consumer thiếu năng lực” có ích thay vì chỉ threshold 80%?
25. Khi nào nên dùng DLQ/poison handling thay vì tăng consumer count?
26. Khi scaling consumer, cần kiểm chứng điều gì về ordering/idempotency?
27. Metrics stream consumer lag khác queue consumer capacity ra sao?
28. Khi nào nên dùng sharding hoặc streams thay vì chỉ thêm consumers?
29. Vì sao một lần retry thành công không chứng minh business exactly-once?
30. Báo cáo capacity phải chứa những bằng chứng nào để nhóm vận hành tin cậy?

## 31. Phân biệt queue consumer capacity với stream offset lag

Bài này chủ yếu áp dụng cho **RabbitMQ queues với AMQP consumers**. Với RabbitMQ Streams/partitioned streams, consumer position/offset, retention và **offset lag** mới là tín hiệu chủ đạo để theo dõi tiến độ xử lý. Ví dụ RabbitMQ Prometheus exporter có `rabbitmq_detailed_stream_consumer_max_offset_lag` trong family liên quan stream consumer metrics.

Không lấy `consumer capacity` của một queue AMQP để kết luận stream consumer đang bắt kịp head offset. Tùy protocol và consumer group/offset tracking, cần xem rate ingest, committed offsets, stream age, phân vùng và business processing.

Ngay cả với streams, event ID và idempotency vẫn cần khi ứng dụng có retry hoặc side effects. Broker/stream offset không tự làm business transaction trở thành exactly-once.

## 32. Ghi nhớ

**Consumer capacity** cho biết tỷ lệ thời gian RabbitMQ queue có thể **giao message ngay cho consumers**, không phải phần trăm CPU hay số message đã xử lý thành công. Capacity bằng 0 khi không có consumers; có consumers nhưng không có message flow thì capacity có thể 100%. Vì vậy đọc chỉ số này **cùng số registered/active consumers, ready, unacked, incoming rate, delivery/ACK, redelivery, business commit rate và oldest pending age**.

Số consumers chỉ là lượng đăng ký; throughput phụ thuộc prefetch, concurrency thực, queue leader, SAC/ordering và khả năng của database/API. Khi thiếu năng lực, đừng tăng consumers một cách máy móc: **xác định bottleneck, tính headroom, thử từng thay đổi và đo lại SLO**. Prefetch quá lớn có thể giữ nhiều unacked deliveries; ACK sớm có thể tạo metric đẹp nhưng làm sai ngữ nghĩa xử lý. Retry loop cũng có thể nâng delivery rate trong khi business success gần bằng 0.

Một hệ thống quan sát tốt sử dụng **RabbitMQ Management/CLI và Prometheus** cho queue/cluster metrics, **Micrometer/Actuator** cho Java/Spring AMQP outcomes, alerts có điều kiện và runbook dựa trên tác động người dùng. Mọi kết luận cần gắn với traffic, fault model, retention và **bằng chứng nghiệp vụ**, không chỉ một gauge màu xanh.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Consumers (Consumer Capacity Metric)](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ Java Client Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP Reference — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
