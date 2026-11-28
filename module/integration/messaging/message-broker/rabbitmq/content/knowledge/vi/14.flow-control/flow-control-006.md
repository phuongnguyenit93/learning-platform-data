# Phân biệt consumer prefetch với broker flow control trong RabbitMQ

## 1. Mở đầu: hai nút điều tiết ở hai đầu của broker

Một dịch vụ bán hàng phát sự kiện `OrderCreated` liên tục. Publisher gửi vào **exchange**, RabbitMQ dùng **binding** và **routing key** để chuyển đến `orders.process.q`, còn các Java hoặc Spring AMQP consumers đọc queue, ghi database rồi mới ACK.

Giả sử publisher gửi 5.000 message/giây nhưng tổng năng lực xử lý của consumers chỉ 600 message/giây. Trên RabbitMQ Management UI, `Ready` tăng nhanh. Một developer thử tăng `basicQos(1)` thành `basicQos(100)`, kỳ vọng broker sẽ tự chặn publisher. Thực tế, **prefetch chỉ thay đổi số delivery được phép giao mà consumer chưa ACK**. Message chưa giao vẫn có thể tiếp tục tích trong queue.

Khi broker chịu áp lực về tốc độ ghi, bộ nhớ hoặc đĩa, RabbitMQ có những cơ chế **flow control và resource alarms** tác động tới đường **publisher → broker**. Chúng không phải là `basic.qos`, không có cùng tín hiệu và cũng không tự bảo đảm business database luôn theo kịp.

**Thông điệp chính:** consumer prefetch hạn chế số công việc đã giao nhưng chưa xác nhận ở phía nhận; broker flow control hạn chế tốc độ nạp vào hệ thống khi broker hoặc thành phần xử lý của broker chịu áp lực. Để bảo vệ hệ thống đầu-cuối còn cần **bounded publishing, admission control, publisher confirms, consumer acknowledgements, queue limits, retry/DLQ và giám sát**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả dòng chảy `publish → exchange → queue Ready → delivery Unacked → consumer ACK`.
2. Hiểu `basic.qos`/`prefetch`: phạm vi theo consumer trong RabbitMQ, giá trị 0, tác động đến memory và concurrency.
3. Phân biệt **connection state `flow`**, **resource alarm `blocked`** và **AMQP `connection.blocked`/`connection.unblocked`**.
4. Giải thích vì sao một consumer có prefetch thấp **không tự làm publisher chậm lại**.
5. Cấu hình ví dụ Java Client và Spring AMQP, kết hợp backpressure ứng dụng với publisher confirms.
6. Kiểm thử trên lab, diễn giải `Ready`/`Unacked`, nhận biết điểm nghẽn và bảo vệ hệ thống trong overload.

## 2. Mô hình dòng dữ liệu và vị trí điều tiết

```mermaid
flowchart LR
    SRC["Nguồn sự kiện<br/>API / batch / outbox"] --> P["Publisher<br/>bounded pending confirms"]
    P -->|"basic.publish"| X{"RabbitMQ<br/>Exchange"}
    X -->|"binding + routing key"| Q[("Queue<br/>Ready")]
    Q -->|"basic.deliver<br/>prefetch credit"| C["Consumer<br/>Unacked / xử lý"]
    C -->|"commit nghiệp vụ"| DB[("Business DB")]
    C -.->|"consumer basic.ack"| Q
    X -.->|"publisher confirm<br/>ACK/NACK"| P
    F["Broker flow control<br/>và resource alarms"] -.->|"làm chậm/chặn đường publish"| P
```

Sơ đồ cho thấy **hai cơ chế phản hồi khác nhau**:

- **Credit giao message cho consumer:** `basic.qos(prefetch)` và consumer acknowledgements quyết định consumer còn có thể nhận thêm bao nhiêu delivery.
- **Khả năng nhận publish của broker:** internal flow control và memory/disk resource alarms điều chỉnh tốc độ phía publisher khi hạ tầng RabbitMQ không còn nhận tải một cách an toàn.

Publisher confirm ACK **không phải** consumer ACK. Publisher confirm cho biết broker đã nhận trách nhiệm với publish theo semantics queue/exchange; consumer ACK cho biết consumer đã hoàn tất delivery theo hợp đồng ứng dụng. Cả hai đều không tự xác thực database đã commit nếu ứng dụng ACK sai thời điểm.

### 2.1. Ba vùng tích backlog khác nhau

| Vùng backlog | Vị trí | Dấu hiệu chính | Thứ thực sự giới hạn nó |
|---|---|---|---|
| **Chờ publish / chờ confirm** | RAM/outbox của ứng dụng publisher | Executor queue, in-flight futures, confirm latency tăng | Bounded executor, count/byte window, rate limit, outbox |
| **Ready** | Queue của RabbitMQ | `messages_ready` tăng | Năng lực consumer, queue TTL/max length/overflow, chính sách nguồn phát |
| **Unacked** | Broker theo dõi delivery đã giao, consumer đang giữ/xử lý | `messages_unacknowledged` tăng | Consumer prefetch, concurrency, tốc độ xử lý/ACK |

**Không có một tham số duy nhất** kiểm soát cả ba vùng. Đặt prefetch = 1 không giới hạn số message Ready; đặt `x-max-length` không giới hạn bộ nhớ executor ở publisher; broker memory alarm không thay thế chính sách rate limit theo tenant.

## 3. Consumer prefetch là gì?

### 3.1. `basic.qos` là hạn mức delivery chưa ACK

Với RabbitMQ Java Client, ví dụ:

```java
channel.basicQos(10);
channel.basicConsume(
    "orders.process.q",
    false, // manual consumer acknowledgement
    deliverCallback,
    cancelCallback
);
```

Trong sử dụng thông thường với RabbitMQ, `basicQos(10)` giới hạn số message **đã giao nhưng chưa được ACK** tới **mỗi consumer** được tạo sau lời gọi này trên channel theo semantics RabbitMQ. Khi consumer đó giữ đủ 10 delivery chưa ACK, broker không gửi thêm cho nó cho đến khi một số delivery được ACK/NACK hoặc điều kiện tương ứng thay đổi.

| Prefetch count | Ý nghĩa đối với consumer dùng manual ACK | Lưu ý |
|---:|---|---|
| `1` | Một delivery Unacked tại một thời điểm cho mỗi consumer trong cấu hình thông thường | Dễ kiểm chứng, có thể giảm throughput khi xử lý rất nhanh |
| `10` | Tối đa khoảng 10 delivery chưa ACK | Pipeline sâu hơn nhưng cũng giữ nhiều work/byte hơn |
| `100` | Có thể giữ rất nhiều message chưa ACK | Phải xét RAM, concurrency và độ trễ xử lý |
| `0` | Không đặt giới hạn theo `prefetch_count` | Không đồng nghĩa “không được nhận message”; có rủi ro mất cân bằng tải |

**Phân biệt các khái niệm:**

- `prefetch` **không** đặt số byte, không giới hạn tổng số message trong queue và không phải tốc độ `messages/second`.
- `prefetch` **không** là số thread xử lý. Một consumer callback chạy tuần tự vẫn có thể được broker giao nhiều message đang chờ ACK tùy cách client/framework dispatch.
- `basic.qos` **không** điều khiển publisher confirm hay TCP send buffer của producer.
- Một delivery đã gửi và chưa ACK vẫn thuộc trách nhiệm của broker; khi consumer/channel/connection đóng, broker có thể đưa nó về queue để giao lại, tùy queue và policy.

### 3.2. Prefetch mặc định và phạm vi theo consumer

Trong AMQP 0-9-1, `basic.qos` xuất phát từ mô hình QoS theo channel; RabbitMQ áp dụng semantics thực tế khác với cách diễn giải channel-shared của đặc tả trong những cấu hình phổ biến:

- `channel.basicQos(10)` tương đương prefetch `global=false` trong cách dùng Java Client thông thường và áp dụng **hạn mức riêng cho từng consumer mới** trên channel.
- `channel.basicQos(15, true)` yêu cầu hạn mức **chia sẻ trên channel**. Nếu đồng thời cấu hình cả giới hạn per-consumer và global trên cùng channel, RabbitMQ có thể thực thi cả hai; chia sẻ credit qua nhiều queue/consumer trên channel có thêm chi phí điều phối.
- Nếu một channel có ba consumers, mỗi consumer prefetch 10, tổng Unacked của ba consumer này **có thể lên khoảng 30**, không tự bị chặn ở mức 10 nếu bạn không thiết lập giới hạn channel-shared.
- Broker cũng có thể áp dụng **default consumer prefetch** từ cấu hình nếu client không đặt giá trị; framework Spring AMQP có default riêng tùy phiên bản. Trong bài thực hành hãy đặt tường minh.

Ví dụ minh họa hai phạm vi (không nhất thiết phải cấu hình cả hai trong lab):

```java
channel.basicQos(10);         // per-consumer trong RabbitMQ thông thường
channel.basicQos(15, true);   // hạn mức chia sẻ cho channel
```

Nếu có nhiều consumers trên một channel, cần hiểu cả **điều phối delivery** lẫn vấn đề sử dụng channel từ nhiều thread. Trong production thường đơn giản hơn khi mỗi consumer worker được container quản lý channel và đặt prefetch rõ ràng, thay vì tự chia một channel phức tạp.

### 3.3. Prefetch và ACK có quan hệ trực tiếp

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant C as Consumer prefetch=2
    Q->>C: Deliver A
    Q->>C: Deliver B
    Note over Q,C: 2 deliveries Unacked, hết credit
    Note over Q: Còn 10 message Ready vẫn chờ
    C-->>Q: ACK A sau business commit
    Q->>C: Deliver C
    Note over Q,C: B + C vẫn có thể Unacked
    C-->>Q: ACK B
```

ACK tạo thêm credit; broker có thể tiếp tục giao nếu có message Ready và consumer đang sẵn sàng. Nếu consumer ngừng ACK vì downstream chậm, `Unacked` đạt giới hạn prefetch, rồi `Ready` có thể tăng theo tốc độ publisher.

**Spring `AcknowledgeMode.AUTO` khác AMQP `autoAck=true`.** Với Spring listener container, `AUTO` thường làm container ACK khi listener **trả về thành công**; còn AMQP `autoAck=true` không chờ kết quả xử lý. Dùng manual ACK hoặc Spring AUTO đúng nghĩa khi cần xử lý đáng tin cậy.

### 3.4. Vì sao prefetch không bảo đảm công bằng hay thứ tự?

Nếu có hai consumers `A`/`B`, `prefetch=100`, `A` có thể được giao nhiều message trước khi `B` khởi động. Khi `A` đang giữ nhiều Unacked, `B` không thể “lấy lại” các delivery đã giao cho `A` chỉ bằng cách giảm prefetch.

Prefetch nhỏ có thể giảm lượng message bị giữ bởi consumer chậm và giúp các consumers khác có cơ hội nhận, nhưng **không bảo đảm mỗi worker/tenant được 50% việc**, cũng không bảo đảm thứ tự commit khi có nhiều consumers. Consumer priority `x-priority`, Single Active Consumer, routing theo tenant và scheduling fairness là các khái niệm khác.

### 3.5. Prefetch và auto ACK

Trong chế độ `autoAck=true`, broker coi message là đã được ACK khi giao, nên **prefetch theo số delivery chưa ACK không tạo hiệu ứng kiểm soát tương tự manual ACK**. Một consumer rất chậm vẫn có thể nhận quá nhiều work trong memory/framework buffers. Nếu mục tiêu là giới hạn công việc đang xử lý, hãy dùng manual ACK/Spring container semantics phù hợp và bounded executor.

## 4. Broker flow control là gì?

Broker flow control là cơ chế RabbitMQ **giảm tốc đường tiếp nhận dữ liệu** khi một thành phần nội bộ hoặc queue không theo kịp publisher, nhằm giảm nguy cơ broker quá tải. Nó không cần consumer gọi `basic.qos` và không phụ thuộc trực tiếp vào một consumer cụ thể.

### 4.1. Trạng thái connection `flow`

RabbitMQ có thể hiển thị publisher connection ở trạng thái `flow` khi cơ chế flow control nội bộ đang áp dụng. Broker sẽ gây áp lực ngược lên kết nối gửi để tốc độ message đi vào không vượt quá khả năng chuyển tiếp/xử lý của các thành phần liên quan.

- Trạng thái `flow` có thể **xuất hiện thoáng qua**, chuyển đổi nhanh giữa `running` và `flow` ở workload cao.
- `flow` **không tự có nghĩa** broker hết bộ nhớ/đĩa; có thể do nút nghẽn của pipeline/queue process nội bộ.
- Flow control có thể phản ánh publisher bị làm chậm; không phải **consumer prefetch được thay đổi**.
- Ứng dụng vẫn phải quan sát confirms, pending count, latency, network, CPU và tình trạng queue để xác định bottleneck thật.

Vì cơ chế lưu trữ/thực thi có thay đổi giữa classic, quorum và stream, không nên đoán một ngưỡng chung “đến X Unacked thì broker chuyển flow”. Đó **không phải công thức của RabbitMQ**.

### 4.2. Memory/disk resource alarms và connection `blocked`

RabbitMQ còn có **resource alarms** khi bộ nhớ hoặc dung lượng đĩa còn trống vượt qua/ngấp nghé ngưỡng bảo vệ được cấu hình. Khi alarm kích hoạt, broker có thể **chặn kết nối đang publish** để tránh nhận thêm dữ liệu làm tình hình tệ hơn. Trong cluster, alarm có thể ảnh hưởng các publisher trên những node khác qua cơ chế điều phối resource alarms của RabbitMQ.

| Tình huống | Thứ bị ảnh hưởng chính | Điều cần làm |
|---|---|---|
| Internal `flow` state | Publisher bị giảm tốc theo pipeline/queue process | Đo ingress vs egress, confirm latency, queue/node capacity |
| Memory alarm | Publish bị block đến khi broker giảm áp lực | Kiểm tra node memory, backlog, consumers, policies; không chỉ tăng RAM bừa |
| Disk free alarm | Publish bị block để bảo vệ dữ liệu | Kiểm tra disk free limit, filesystem, retention, queue growth |
| Consumer hết prefetch credit | **Consumer đó** không được giao thêm delivery | Đo Unacked, DB latency, ack/nack, concurrency |

Broker memory/disk alarms **không phải một phương án thay thế cho rate limit ở ingress**. Nếu publisher cứ đưa công việc vào hàng đợi RAM vô hạn trong lúc connection bị blocked, ứng dụng có thể hết heap ngay cả khi broker đang tự bảo vệ.

### 4.3. `connection.blocked`/`connection.unblocked` là tín hiệu riêng

RabbitMQ có **connection.blocked** notifications dành cho client hỗ trợ extension này khi broker chặn publisher do resource alarm. Khi điều kiện alarm hết, broker có thể gửi **connection.unblocked**.

Tuy nhiên:

- Client nhận `connection.blocked` không có nghĩa mọi delivery consumer đều dừng; thông thường broker vẫn có thể phục vụ consumers để giải phóng backlog.
- **Không phải mọi lần xuất hiện `flow` đều phát `connection.blocked`.** Đây là hai cơ chế/tín hiệu khác nhau.
- `connection.unblocked` không bảo đảm broker đã khỏe hoàn toàn hoặc throughput đã bằng trước lỗi.
- Nếu network đã mất, notification có thể không được giao đến app; cần timeout, heartbeat và connection lifecycle monitoring.

**Đừng đồng nhất `connection.flow` của đặc tả AMQP với status `flow` do RabbitMQ quan sát.** RabbitMQ không dùng lệnh `channel.flow` như cơ chế chính để điều tiết publisher trong thực tế. Với Java Client, `BlockedListener` phản ánh **resource-based blocking**, không phải một callback cho từng nhịp internal flow control.

### 4.4. Áp lực ngược có thể lan qua TCP và client

Khi broker đọc socket chậm hoặc chặn publish, các buffer ở TCP/client có thể đầy; lời gọi publish, gửi frame hoặc chờ confirms sẽ chậm lại. Nhưng **gọi `basicPublish` trả về** không phải bằng chứng broker đã ghi message; cần publisher confirms.

Với publisher bất đồng bộ, hãy giới hạn cả:

```text
pendingConfirmCount  <= MAX_PENDING_MESSAGES
pendingPayloadBytes  <= MAX_PENDING_BYTES
ingressQueuedTasks   <= MAX_QUEUED_TASKS
```

Nếu không còn slot, giảm tốc nguồn, trả overload có kiểm soát hoặc ghi vào **durable outbox có quota**. Không đổi một bộ đệm vô hạn ở broker thành một bộ đệm vô hạn trong JVM.

## 5. Bảng so sánh prefetch và các dạng broker-side throttling

| Khía cạnh | Consumer prefetch | Broker internal flow control | Broker resource-based blocking |
|---|---|---|---|
| Mục tiêu trực tiếp | Giới hạn delivery **chưa ACK** của consumer | Giảm tốc khi các bộ phận nội bộ không theo kịp dữ liệu vào | Bảo vệ broker khi vượt ngưỡng bộ nhớ/đĩa |
| Cấu hình/nguồn kích hoạt | `basic.qos(prefetch)`, listener container | Broker tự điều tiết theo áp lực pipeline | `vm_memory_high_watermark`, `disk_free_limit` và ngưỡng alarm tương ứng |
| Đầu nào chịu tác động? | Broker **giao tới consumer** | Broker **nhận từ publisher** | Broker **nhận từ publisher** |
| Tín hiệu dễ quan sát | `Unacked` gần prefetch; `Ready` tích tụ | Connection có thể ở trạng thái `flow` | Connection có thể ở `blocked`, `connection.blocked` notification |
| Tạo thay đổi ngay cho consumer ACK? | Không; ACK của ứng dụng vẫn phải được gửi | Không tự ACK bất cứ message nào | Không tự ACK bất cứ message nào |
| Là hạn mức theo tenant không? | Không | Không | Không |
| Có tự ngăn publisher giữ hàng đợi RAM vô hạn không? | Không | Không; app vẫn cần bounded input/confirm | Không; app vẫn cần bounded input/confirm |
| Có làm broker tự mở thêm consumer không? | Không | Không | Không |
| Có thể xuất hiện khi queue Ready=0? | Có, khi consumer còn ít Unacked hoặc không có message mới | Có thể, do đường publish/internal processes khác | Có thể, vì alarm ở node/cluster không nhất thiết do queue đang xem |

**Cách nhớ:** prefetch là giới hạn **broker cấp việc cho người nhận**; flow control là **broker tự giảm tiếp nhận nguồn gửi**; resource alarm là **phanh bảo vệ khi tài nguyên thấp**.

### 5.1. Cùng gọi là “backpressure” nhưng phạm vi khác nhau

Thuật ngữ *backpressure* mô tả cơ chế gây áp lực ngược lên nguồn khi downstream không theo kịp. Có thể có nhiều tầng:

```text
HTTP/API admission control
    ↓
Bounded publisher in-flight window
    ↓
RabbitMQ internal flow / memory-disk alarm
    ↓
Queue Ready backlog / max length / TTL
    ↓
Consumer prefetch credit
    ↓
DB connection pool / external API rate limit
```

Nếu downstream DB chậm, tín hiệu đó không tự động điều khiển tốc độ HTTP ingress chỉ vì đã đặt prefetch thấp. Muốn bảo vệ đầu-cuối phải **truyền thông tin overload** tới producer/rate limiter hoặc kiểm soát backlog bền vững trong một công suất đã được dự tính.

## 6. Các tình huống kết hợp: vì sao quan sát thường gây nhầm?

### 6.1. Tình huống A — Consumer chậm, broker chưa bị alarm

Giả sử:

```text
Publisher rate = 1.000 msg/s
Consumer count = 2
Processing rate mỗi consumer = 50 msg/s
Prefetch = 5 mỗi consumer
```

Sau khi hai consumer đã nhận tổng cộng tối đa khoảng 10 delivery chưa ACK, các delivery mới vẫn có thể ở `Ready`. Năng lực xử lý tổng khoảng **100 msg/s**, thấp hơn tốc độ gửi tới **900 msg/s** nên queue backlog có xu hướng tăng nhanh nếu workload ổn định và chưa có giới hạn/TTL/overflow.

**Không phải vì prefetch = 5 mà publisher được gửi tối đa 10 message.** Publisher vẫn có thể tiếp tục publish và nhận confirm tùy khả năng broker. Khi backlog làm tài nguyên nội bộ/đĩa/memory bị áp lực, broker mới có thể flow/throttle/block publisher ở tầng riêng.

```mermaid
flowchart LR
    P["Publisher<br/>1000 msg/s"] --> Q[("Queue Ready tăng")]
    Q --> C1["Consumer A<br/>prefetch=5"]
    Q --> C2["Consumer B<br/>prefetch=5"]
    C1 --> DB[("DB: xử lý chậm")]
    C2 --> DB
    Q -.->|"Backlog có thể tăng"| AL["Resource pressure<br/>nếu kéo dài"]
```

### 6.2. Tình huống B — Publisher bị flow nhưng consumer chưa hết prefetch

Giả sử broker đang xử lý nhiều queue hoặc có storage replication chậm, một publisher connection hiển thị trạng thái `flow`. Queue `orders.process.q` có `Ready=0`, consumer chỉ giữ một message Unacked dù prefetch=20.

Điều này **không mâu thuẫn**: flow control có thể đến từ năng lực xử lý đường publisher/broker hoặc workload khác, không phải do prefetch của consumer cụ thể đang xem.

Không nâng prefetch để chữa `flow` khi queue không có backlog tiêu thụ. Hãy đo connection state, confirm latency, node disk/memory, queue types/replication, network và các queue khác.

### 6.3. Tình huống C — Memory alarm làm publisher bị blocked

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant R as RabbitMQ node
    participant C as Consumer
    P->>R: basic.publish ...
    Note over R: Memory/disk resource alarm kích hoạt
    R-->>P: connection.blocked(reason)
    Note over P: Ngừng/giảm publish, giữ bounded pending
    R->>C: Delivery đang cho phép theo prefetch
    C-->>R: ACK sau khi xử lý
    Note over R: Tài nguyên phục hồi, alarm được gỡ
    R-->>P: connection.unblocked
    P->>R: Tiếp tục có kiểm soát
```

Đây là **sơ đồ ý nghĩa**, không bảo đảm mọi frame và callback diễn ra ngay tức thời. Một số frame có thể đã nằm trong socket/client buffer khi broker bắt đầu block. Connection mất mạng có thể khiến publisher không nhận notification. Chỉ resume với kiểm soát tải, không tuôn toàn bộ message đã tích RAM.

### 6.4. Tình huống D — Tăng prefetch làm Unacked tăng nhưng throughput không đổi

Consumer gọi DB mất 200 ms/message và xử lý **tuần tự**. Tăng prefetch từ 1 lên 100 có thể cho broker gửi trước nhiều deliveries, tăng `Unacked` và RAM. Nhưng nếu không có xử lý song song hoặc pipelining hữu ích, throughput business vẫn bị giới hạn bởi ~5 message/giây trên consumer đó.

Với nhiều concurrent workers, prefetch lớn hơn 1 có thể giúp giảm thời gian rỗng do round-trip/network latency. Tuy nhiên đừng chọn theo công thức “lớn nhất là tốt nhất”; đo throughput, latency và GC khi thay đổi.

### 6.5. Tình huống E — Prefetch = 0 không cứu được producer

`prefetch=0` nghĩa là **không giới hạn số delivery chưa ACK theo count** trong AMQP QoS, chứ không phải tắt nhận. Một consumer chậm hoặc có bộ đệm nội bộ lớn có thể bị giao quá nhiều message, làm bộ nhớ/độ trễ tăng và khó phân phối lại giữa các consumers.

Ngay cả khi RabbitMQ chưa memory alarm, ứng dụng nhận có thể OOM vì giữ quá nhiều payload in-flight. Bởi vậy phải dùng **prefetch hữu hạn**, xử lý bounded và ACK đúng thời điểm.

## 7. Tính capacity và chọn prefetch bằng số liệu

### 7.1. Giới hạn gần đúng Unacked theo consumer count

Nếu có `C` consumers, mỗi consumer prefetch `P` và không có thêm giới hạn global hoặc điều kiện loại queue đặc biệt:

\[
\text{Unacked}_{\max} \approx C \times P.
\]

Ví dụ 8 consumers, prefetch 25: broker có thể giữ tới khoảng **200 delivery chưa ACK** cho nhóm đó. Nếu payload trung bình 256 KiB, riêng dữ liệu payload của 200 deliveries đã tương đương khoảng **50 MiB** nếu các consumer/client buffers phải giữ toàn bộ; memory thực tế còn gồm object overhead, deserialization và công việc downstream.

**Lưu ý:** đây là giới hạn delivery trong điều kiện đang xét, không phải một hợp đồng bộ nhớ chính xác cho JVM; có overhead, batching, network buffers, framework allocations và nhiều consumer groups/queue khác.

### 7.2. Quan hệ throughput, processing latency và in-flight work

Theo Little's Law, khi hệ thống ổn định:

\[
L \approx \lambda \times W.
\]

Trong đó `L` là số công việc đang xử lý/chờ hoàn tất, `λ` là số message hoàn thành/giây và `W` là thời gian từ nhận đến ACK (giây).

Ví dụ hệ thống cần xử lý 400 message/giây, thời gian từ nhận đến ACK trung bình 0,05 giây:

```text
L ≈ 400 × 0,05 = 20 in-flight deliveries
```

Một tổng prefetch 20 có thể là mốc tham khảo ban đầu **nếu** workload ổn định, xử lý đủ đồng thời và không có tail-latency quá lớn. Nhưng để phục vụ burst và latency p95/p99, cần đo thực tế, không áp dụng máy móc (L) trung bình thành một con số prefetch tối ưu.

### 7.3. Prefetch và processing concurrency khác nhau

Giả sử một Spring listener container có:

```text
concurrentConsumers=4
prefetchCount=20
```

Đây thường là **bốn consumers** và có khả năng nhận tối đa khoảng **80 delivery chưa ACK** (mỗi consumer 20), **không** phải 80 threads xử lý song song. Với synchronous listener, mỗi consumer thường chạy một lời gọi handler tại một thời điểm; các message khác đã được giao trước có thể chờ trong buffer/client.

Nếu business cần xử lý đồng thời 40 DB operations, cần thiết kế **concurrency thực** (và DB pool/CPU đủ), không thể đạt chỉ bằng cách nâng prefetch từ 20 lên 200.

### 7.4. Một bài toán giới hạn tải đầu-cuối

Cho các thông số giả định:

| Thành phần | Giới hạn |
|---|---:|
| HTTP ingress accepted | 1.200 event/s |
| Publisher confirm window | 200 attempts |
| RabbitMQ queue | Có thể giữ backlog, chịu TTL/overflow theo policy |
| Consumer workers | 5 |
| Consumer prefetch | 10/worker |
| Consumer xử lý thực tế | 100 msg/s mỗi worker |

Tổng capacity consumer khoảng **500 msg/s**, thấp hơn ingress **700 event/s**. Tăng publisher window từ 200 lên 2.000 không giải quyết chênh lệch này; chỉ làm tăng in-flight attempts và khả năng bộ nhớ tăng. Nếu nguồn gửi duy trì lâu, cần:

1. Scale và tối ưu consumer/downstream khi khả thi.
2. Giảm ingress hoặc làm chậm outbox dispatcher.
3. Có queue/backlog capacity và retention được tính toán.
4. Đặt cảnh báo age của message, backlog, disk/memory alarm.
5. Thiết kế chính sách overload nếu tải vượt SLA lâu dài.

## 8. Ví dụ RabbitMQ Java Client: manual ACK với prefetch thay đổi được

Ví dụ chạy với **Java 17+**, RabbitMQ Java Client (`com.rabbitmq:amqp-client` 5.x) và broker/vhost lab. Mã tạo queue classic durable, mở **một consumer/channel**, đặt prefetch từ tham số dòng lệnh, giả lập xử lý chậm và ACK sau khi xong.

### 8.1. Consumer demo hoàn chỉnh

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class PrefetchConsumerLab {
    private static final String QUEUE = "lab.flow.orders.q";

    public static void main(String[] args) throws Exception {
        int prefetch = args.length == 0
            ? 1 : Integer.parseInt(args[0]);
        if (prefetch < 0) {
            throw new IllegalArgumentException("prefetch phải >= 0");
        }

        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);

        try (Connection connection =
                 factory.newConnection("prefetch-lab-consumer");
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );

            channel.basicQos(prefetch);
            System.out.println("Consumer prefetch=" + prefetch);

            channel.basicConsume(
                QUEUE,
                false, // manual ack: broker chờ xử lý hoàn tất
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String text = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        // LAB: giả lập xử lý chậm. Production phải
                        // gọi service/transaction và commit trước ACK.
                        Thread.sleep(800);
                        System.out.println("Processed: " + text);
                        channel.basicAck(tag, false);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        // LAB: trả lại delivery khi worker bị ngắt.
                        // Production cần retry hữu hạn/backoff/DLQ.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, true);
                        }
                    }
                },
                consumerTag ->
                    System.out.println("Consumer canceled")
            );

            new CountDownLatch(1).await(); // giữ process chạy
        }
    }
}
```

**Cách đọc ví dụ:**

1. `basicQos(prefetch)` được gọi **trước `basicConsume`** để đặt giới hạn cho consumer sắp tạo.
2. `autoAck=false` nghĩa broker giữ Unacked cho đến khi client ACK hoặc delivery được xử lý theo channel lifecycle.
3. `Thread.sleep(800)` chỉ để tạo hiệu ứng quan sát; trong production, ACK **sau** khi transaction/side effect đã hoàn tất an toàn.
4. Nếu process crash trước ACK, broker có thể redeliver. Consumer business thật phải **idempotent**, không dùng `redelivered` làm bằng chứng xử lý xong.
5. Cùng một callback đang ngủ có thể khiến client dispatch chậm; **đừng dùng số message `Unacked` quan sát được để suy ra concurrency xử lý thực tế**.
6. `prefetch=0` trong bài lab thể hiện trường hợp không đặt count limit; không chạy lâu với payload lớn hoặc trên cluster production.

### 8.2. Những điều ví dụ không tuyên bố

- Không có database/transaction thật: log `Processed` chỉ chứng minh code đã chạy qua bước giả lập, chưa đại diện cho business commit.
- Không có DLX/DLQ trong topology này; nếu consumer liên tục bị ngắt và requeue, có thể tạo hot retry loop. Chỉ dùng để kiểm tra prefetch trong lab cô lập.
- Không hiển thị broker internal `flow` trực tiếp; chương trình chỉ cấu hình **consumer QoS**.
- Không biến consumer thành publisher; nên dùng một publisher program riêng để mô phỏng ingress và đo flow.

## 9. Java Client: publisher có bounded confirms và BlockedListener

Một chương trình publisher phù hợp cho lab cần giải quyết **hai vấn đề độc lập**:

1. Khi broker confirm chậm, **không** giữ vô hạn lượt gửi trong JVM.
2. Khi broker phát `connection.blocked`, không tiếp tục đẩy thêm một lượng lớn publish từ ứng dụng như thể connection vẫn khỏe.

Đoạn code sau chỉ gửi **message nhỏ** và tổng cộng 200 message, **tối đa 32 attempts chưa confirm**. Nó dùng connection khác với consumer ở phần 8. `BlockedListener` chỉ cập nhật state và metric nhanh; code **không chạy thao tác chặn trong callback**.

### 9.1. Chương trình minh họa

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedFlowPublisherLab {
    private static final String EXCHANGE = "lab.flow.orders.x";
    private static final String QUEUE = "lab.flow.orders.q";
    private static final int TOTAL = 200;
    private static final int MAX_IN_FLIGHT = 32;

    private static void settle(
        long deliveryTag,
        boolean multiple,
        boolean ack,
        ConcurrentNavigableMap<Long, String> pending,
        Semaphore credits,
        CountDownLatch done,
        AtomicInteger nacks
    ) {
        List<Long> sequences = multiple
            ? new ArrayList<>(
                pending.headMap(deliveryTag, true).keySet()
              )
            : List.of(deliveryTag);

        for (Long sequence : sequences) {
            String id = pending.remove(sequence);
            if (id != null) {
                if (!ack) {
                    nacks.incrementAndGet();
                    // Production: mark attempt NACKED/reconcile.
                }
                credits.release();  // chỉ khi xóa được pending
                done.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(10_000);
        factory.setRequestedHeartbeat(30);

        // Giữ mô hình lab đơn giản: không recovery channel tự động
        // khi những sequence đang pending chưa được đối soát.
        factory.setAutomaticRecoveryEnabled(false);

        AtomicBoolean blocked = new AtomicBoolean(false);
        Semaphore credits = new Semaphore(MAX_IN_FLIGHT);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
        CountDownLatch done = new CountDownLatch(TOTAL);
        AtomicInteger nacks = new AtomicInteger();
        AtomicInteger returns = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("bounded-flow-publisher");
             Channel channel = connection.createChannel()) {

            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    blocked.set(true);
                    System.err.println("Broker BLOCKED: " + reason);
                }

                @Override
                public void handleUnblocked() {
                    blocked.set(false);
                    System.out.println("Broker UNBLOCKED");
                }
            });

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            channel.confirmSelect();
            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    tag, multiple, true,
                    pending, credits, done, nacks
                ),
                (tag, multiple) -> settle(
                    tag, multiple, false,
                    pending, credits, done, nacks
                )
            );
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Không log body chứa dữ liệu nhạy cảm.
                // Production: ghép return theo attemptId.
            });

            for (int i = 1; i <= TOTAL; i++) {
                // Giảm tốc khi thấy resource alarm;
                // time bound để không chờ vô hạn.
                long deadline = System.nanoTime() +
                    TimeUnit.SECONDS.toNanos(15);
                while (blocked.get()) {
                    if (System.nanoTime() >= deadline) {
                        throw new IllegalStateException(
                            "Broker bị blocked quá lâu"
                        );
                    }
                    Thread.sleep(100); // ngoài callback
                }

                if (!credits.tryAcquire(
                    10, TimeUnit.SECONDS
                )) {
                    throw new IllegalStateException(
                        "In-flight confirm window đã đầy"
                    );
                }

                String eventId = "evt-flow-" + i;
                byte[] body = (
                    "{\"eventId\":\"" + eventId + "\"}"
                ).getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                long seq = -1;
                boolean registered = false;
                try {
                    // Chỉ một thread gửi trên channel này.
                    seq = channel.getNextPublishSeqNo();
                    pending.put(seq, eventId);
                    registered = true;
                    channel.basicPublish(
                        EXCHANGE, "orders.created",
                        true, props, body
                    );
                } catch (Exception publishError) {
                    // Có thể đã gửi frame trước khi exception.
                    // Stop lab; production ghi UNKNOWN + reconcile.
                    if (!registered) {
                        credits.release();
                    } else if (pending.remove(seq) != null) {
                        credits.release();
                    }
                    throw publishError;
                }
            }

            if (!done.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout confirm; pending=" + pending.size()
                );
            }
            if (nacks.get() > 0 || returns.get() > 0) {
                throw new IllegalStateException(
                    "NACK=" + nacks.get() +
                    ", unroutable=" + returns.get()
                );
            }

            System.out.println(
                "Đã confirm " + TOTAL +
                " publishes; max pending=" + MAX_IN_FLIGHT
            );
        }
    }
}
```

### 9.2. Code minh họa đúng điều gì?

- `Semaphore(MAX_IN_FLIGHT)` giới hạn **số lượt publish chưa confirm**. Trước mỗi publish phải lấy một permit; confirm callback `ack`/`nack` xóa pending entry rồi giải phóng permit **đúng một lần**.
- Callback xử lý `multiple=true` bằng cách duyệt mọi sequence chưa hoàn tất tới tag broker xác nhận. Đây là khác biệt giữa **publisher confirm sequence** và **consumer delivery tag**.
- `BlockedListener` ghi trạng thái resource block; vòng `while (blocked.get())` chạy ở **publisher thread**, không trong callback. Có timeout để tránh đợi vô hạn.
- `mandatory=true` và return listener giúp nhận biết message không route được, **khác** với memory/disk resource alarms; return không có nghĩa broker đang blocked.
- `factory.setAutomaticRecoveryEnabled(false)` được đặt **chỉ cho lab** để không lẫn publisher confirm sequence của channel cũ với channel recovery. Production cần supervisor/outbox và chiến lược connection recovery đúng phiên bản.
- Publisher và consumer nên dùng **kết nối riêng** khi cần cô lập áp lực publish đối với quá trình receive/ack; hai channel trên cùng một connection không tạo cô lập transport hoàn toàn.

### 9.3. Giới hạn của ví dụ

1. Window 32 chỉ giới hạn **số message**, không giới hạn tổng byte. Ví dụ dùng payload rất nhỏ; production cần `MAX_PAYLOAD_BYTES`, `MAX_PENDING_BYTES` và bounded ingress queue.
2. Khi `connection.blocked` đến giữa hai bước kiểm tra state, một số publish có thể đã bắt đầu; không thể giả định tuyệt đối không còn frame đang bay. **Không thay thế** bounded confirms bằng một boolean duy nhất.
3. Khi confirm timeout hoặc connection chết, các attempts đang pending có kết quả **UNKNOWN**. Code lab dừng và đóng connection; production không retry mù, phải reconcile/outbox và consumer idempotency.
4. `connection.blocked` **không được phát cho mọi trạng thái internal `flow`**. Quan sát internal flow bằng Management UI/CLI/metrics riêng.
5. Không tạo được memory/disk alarm chỉ bằng 200 message nhỏ; việc không thấy blocked callback **không chứng minh** BlockedListener không hoạt động.
6. Lệnh `basicPublish` trả về không chứng minh broker đã xử lý; chương trình vẫn đợi publisher confirms.

### 9.4. Vì sao không nên sleep/retry trong callback?

Các callback confirm và blocked thường chạy trên đường dispatch của client, nên cần xử lý **nhanh và không chặn**. Nếu callback gọi `credits.acquire()` hoặc chờ một thao tác I/O phụ thuộc vào chính connection đó, có thể tạo deadlock/đình trệ.

**Không retry ngay trong confirm callback** bằng cách publish trở lại cùng channel rồi chờ confirm. Ghi nhận failure trong outbox/queue tác vụ **có giới hạn**, để một publisher worker riêng quyết định khi nào retry. Giữ nguyên `eventId` qua retry để consumer khử trùng.

## 10. Spring AMQP: prefetch thuộc listener container, không thuộc RabbitTemplate

Với Spring AMQP, cấu hình prefetch thường nằm ở **listener container** tạo consumers. Còn `RabbitTemplate` là thành phần **publish**, cần thiết lập publisher confirms, returns và backpressure riêng nếu muốn kiểm soát độ tin cậy và số message đang gửi.

### 10.1. Bean container factory có prefetch hữu hạn

Ví dụ Spring Boot/Spring AMQP với `ConnectionFactory` đã kết nối broker đúng vhost:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitConsumerFlowConfig {
    @Bean("boundedPrefetchFactory")
    public SimpleRabbitListenerContainerFactory factory(
        ConnectionFactory connectionFactory
    ) {
        SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        f.setPrefetchCount(5);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setDefaultRequeueRejected(false);
        return f;
    }
}
```

Ở đây có **hai consumers** với prefetch **5 mỗi consumer** theo cách RabbitMQ áp dụng QoS thông thường; một nhóm listener có thể giữ **tối đa khoảng 10 delivery chưa ACK** trong điều kiện đơn giản, chưa tính consumer groups/instances khác.

`AcknowledgeMode.AUTO` của Spring **không** là AMQP `autoAck=true`: container thường ACK sau khi method listener hoàn thành. Với công việc tin cậy, cần commit transaction business trước khi method trả về và dùng idempotency chống redelivery.

### 10.2. Listener tương ứng

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowOrdersListenerLab {
    @RabbitListener(
        queues = "lab.flow.orders.q",
        containerFactory = "boundedPrefetchFactory"
    )
    public void receive(Message message) throws Exception {
        String event = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // Chỉ mô phỏng xử lý chậm trong LAB.
        // Production: validate + @Transactional service
        // + idempotent commit rồi mới method return.
        Thread.sleep(800);
        System.out.println("Handled " + event);
    }
}
```

Với ví dụ này, cần khai báo `lab.flow.orders.q` trong **đúng vhost** trước khi start listener hoặc quản lý bằng `RabbitAdmin`/deployment provisioning; topology có thể được chia sẻ với Java lab (nhưng không dùng đồng thời nhiều consumers nếu cần kết quả đo đơn giản).

`defaultRequeueRejected=false` là lựa chọn để lỗi listener bị reject không requeue theo mặc định trong các tình huống container áp dụng, **không phải** retry policy hoàn chỉnh. Message chỉ đến DLQ nếu có DLX/binding hợp lệ. Trong production nên phân loại lỗi tạm thời/vĩnh viễn, có retry với backoff/giới hạn thay vì một cấu hình mặc định áp dụng mọi trường hợp.

### 10.3. Đặt qua Spring Boot application.yml

Trong các phiên bản Spring Boot dùng container `simple`, bạn cũng có thể cấu hình:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 5
        concurrency: 2
        max-concurrency: 2
        acknowledge-mode: auto
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Hai nhóm cấu hình phục vụ hai hướng khác nhau:**

- `listener.simple.prefetch`, `concurrency`: ảnh hưởng **consumer delivery/ACK**.
- `publisher-confirm-type`, `publisher-returns`, `template.mandatory`: ảnh hưởng **publisher confirms và routing feedback**.

Bật correlated confirms **không tự đặt hạn mức in-flight**. Một hệ thống dùng Spring `RabbitTemplate` vẫn phải giới hạn số futures/correlation objects chưa hoàn tất và tổng bytes trong hàng đợi ứng dụng.

### 10.4. Bounded publishing từ Spring không được nhầm với listener prefetch

Một Spring publisher minh họa:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CorrelationData correlation =
    new CorrelationData(UUID.randomUUID().toString());

// Đăng ký callback TRƯỚC khi publish.
correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null || confirm == null) {
        // UNKNOWN: timeout/connection lỗi, cần reconcile.
    } else if (!confirm.isAck()) {
        // NACKED: cần workflow lỗi/retry có giới hạn.
    } else if (correlation.getReturned() != null) {
        // UNROUTABLE: mandatory return, sai exchange/binding.
    } else {
        // Broker đã confirm với ít nhất một queue route.
    }
});

rabbitTemplate.convertAndSend(
    "lab.flow.orders.x",
    "orders.created",
    jsonPayload,
    correlation
);
```

Đoạn này là **fragment minh họa trong service đã có `RabbitTemplate` và biến `jsonPayload`**, không phải publisher hoàn chỉnh: callback đã được đăng ký **trước khi gửi** để không bỏ lỡ confirm đến sớm; trong code production còn phải giữ slot count/byte trước `convertAndSend`, giải phóng sau kết quả và xử lý publish exception. Ngoài ra, `getFuture()` không đồng nghĩa có timeout/retry sẵn và callback không nên làm I/O chậm.

Khi thiết kế một service vừa publish vừa consume, cân nhắc **tách đường kết nối gửi và nhận** nếu publisher có nguy cơ bị resource alarm/block. Việc tách hai `Channel` trên cùng connection chưa tạo ra transport isolation hoàn toàn; cần cân nhắc separate connections/connection factories và quản lý lifecycle.

## 11. Bài thực hành so sánh hai cơ chế

### 11.1. Chuẩn bị

Sử dụng **RabbitMQ lab riêng**, Management UI (thường `http://localhost:15672`), quyền tạo exchange/queue/binding trong vhost lab và Java Client. Không thử làm đầy bộ nhớ, đĩa hoặc cố tình tạo resource alarm trên cluster production.

Đặt `RABBITMQ_URI` bằng URI AMQP đã encode đúng vhost:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

Trong URI ví dụ, `%2F` đại diện cho default vhost `/`; credential là placeholder, không được sử dụng như secret thật. Nếu broker cần TLS, phải dùng listener/CA/hostname verification phù hợp.

Topology:

```text
Exchange: lab.flow.orders.x    (direct, durable=true)
Queue:    lab.flow.orders.q    (classic, durable=true)
Binding:  orders.created → lab.flow.orders.q
```

Chạy `PrefetchConsumerLab` hoặc `SlowOrdersListenerLab` để nhận, và `BoundedFlowPublisherLab` để gửi. Nếu chưa từng chạy publisher, hãy khai báo exchange/binding trước trong Management UI; publisher code cũng có thể khai báo topology tương ứng.

### 11.2. Thử nghiệm A — Không có consumer

1. Dừng tất cả consumers của queue lab.
2. Chạy publisher gửi 200 message, đợi publisher confirms.
3. Quan sát queue `Ready` tăng (khi chưa có TTL/overflow/consumer khác).
4. Quan sát số `Unacked=0` vì chưa có delivery tới consumer.

**Kết luận:** publisher vẫn có thể gửi message vào queue **dù không có consumer**. Không có giá trị prefetch nào đang “chặn publisher” trong thí nghiệm này.

### 11.3. Thử nghiệm B — Prefetch = 1

1. Tạo queue mới sạch cho lượt thử hoặc dọn backlog **lab** có kiểm soát.
2. Chạy một instance `PrefetchConsumerLab 1` trước khi gửi.
3. Chạy publisher 200 message.
4. Quan sát `Unacked` thường xấp xỉ **1** trong khi handler ngủ 800 ms, `Ready` tăng/tồn tại và giảm dần theo ACK.
5. So sánh thời điểm publisher hoàn tất confirms với thời điểm consumer hoàn tất 200 business tasks.

**Kết luận:** publisher có thể được broker confirm hết 200 publish trong khi consumer còn xử lý, tùy capacity broker. Prefetch=1 chỉ giữ một delivery đang chờ ACK tại consumer.

### 11.4. Thử nghiệm C — Prefetch = 10 hoặc 50

1. Khởi động lại consumer với `PrefetchConsumerLab 10` (và lần khác `50`), đảm bảo queue lab sạch hoặc có thông số so sánh nhất quán.
2. Giữ nguyên số message, payload, broker, CPU và delay handler 800 ms.
3. Đo max `Unacked`, tốc độ ACK, heap usage ở consumer và tổng thời gian xử lý.

**Kết luận:** Unacked có thể cao hơn khi prefetch tăng, nhưng vì một callback lab xử lý tuần tự, **business throughput chưa chắc tăng**. Tăng prefetch quá mức còn giữ nhiều message trong consumer/client buffers.

### 11.5. Thử nghiệm D — Consumer chậm lâu dài

1. Cho publisher gửi nhiều đợt vừa phải, mỗi đợt tối đa 200 message theo sample, khi consumer có throughput thấp hơn ingress.
2. Theo dõi `Ready`, `Unacked`, tỷ lệ publish/ACK và độ trễ xử lý qua thời gian.
3. Kiểm tra rằng prefetch nhỏ **không làm tổng số message Ready bị chặn ở cùng giá trị**.
4. Dừng gửi nếu backlog/đĩa vượt ngưỡng lab đã định; không thử bằng cách để queue chiếm hết đĩa.

**Kết luận:** có thể tồn tại backlog broker lớn mà chưa có resource alarm. Để bảo vệ cluster phải có rate limit/queue limits, capacity planning và tiêu chí overload.

### 11.6. Thử nghiệm E — Quan sát `flow` hoặc blocked mà không gây alarm nguy hiểm

Trong broker lab có workload vừa đủ, có thể quan sát connection states:

```text
rabbitmqctl list_connections name state channels
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
rabbitmq-diagnostics alarms
```

Các lệnh trên được chạy **trên môi trường có RabbitMQ CLI và quyền phù hợp**, không phải code Java hoặc lệnh để worker bài học tự thực thi. Tùy RabbitMQ version, Management UI cũng cho biết connection state và resource alarm.

- Nếu publisher connection hiện `flow` nhưng `rabbitmq-diagnostics alarms` không báo memory/disk alarm, điều đó có thể là **internal flow control**, không phải blocked notification.
- Nếu quan sát thấy resource alarm và connection `blocked` trong một thử nghiệm được phép, `BlockedListener` có thể phát thông báo tương ứng.
- Nếu không thấy `flow` hoặc `blocked` trong các đợt nhỏ, **đó là kết quả bình thường**. Không phải mọi lab nhỏ đều tái tạo được broker pressure.
- **Không chỉnh memory watermark xuống cực thấp hoặc làm đầy disk** trên cluster dùng chung để ép state; cần lab fault-injection cô lập và kế hoạch rollback do operator phê duyệt.

### 11.7. Thử nghiệm F — Spring listener prefetch

1. Dừng Java consumer, chỉ chạy Spring listener với `boundedPrefetchFactory`.
2. Đặt `concurrentConsumers=2`, `prefetch=5`; publish cùng số message thử nghiệm.
3. Quan sát tối đa khoảng 10 Unacked với hai consumers trong trường hợp đơn giản.
4. Đổi prefetch xuống 1, giữ concurrency 2. So sánh Unacked, ACK rate và memory.
5. Nếu muốn đo riêng broker flow, **không** đổi cả publisher và prefetch cùng lúc; mỗi lần thử chỉ chỉnh một nhóm biến.

### 11.8. Bảng ghi kết quả

| Phép thử | Prefetch/consumers | `Ready` kỳ vọng | `Unacked` kỳ vọng | Broker flow/alarm |
|---|---|---|---|---|
| A | Không có consumer | Có thể tăng | 0 | Có thể không xuất hiện |
| B | 1 consumer × prefetch 1 | Chờ giảm theo ACK | Khoảng 1 khi đang xử lý | Không do prefetch trực tiếp |
| C | 1 consumer × prefetch 10/50 | Theo tốc độ xử lý | Có thể tới 10/50 | Độc lập với con số prefetch |
| D | Ingress > xử lý lâu dài | Tăng qua thời gian | Giới hạn bởi prefetch | Có thể xuất hiện khi broker chịu áp lực |
| E | Quan sát publisher connection | Tùy tải | Tùy consumers | `flow`/alarm/`blocked` là tín hiệu riêng |
| F | 2 consumers × prefetch 5 | Tùy tải | Tối đa khoảng 10 trong ví dụ | Không suy ra từ `Unacked=10` |

**Lưu ý:** UI cập nhật theo khoảng thời gian, consumer có thể ACK giữa hai lần refresh và những queue policies khác có thể thay đổi kết quả. Đọc số liệu theo xu hướng và trong bối cảnh đầy đủ, không viết assertion đòi `Unacked` đúng tuyệt đối tại mọi thời điểm.

## 12. Metrics và biểu đồ nào giải thích đúng nút nghẽn?

### 12.1. Đo từ publisher

| Chỉ số | Ý nghĩa | Hành động khi bất thường |
|---|---|---|
| Publish attempts/second | Nhu cầu gửi đang tăng hay giảm | So với năng lực broker và consumers |
| Confirm ACK/NACK rate | Broker đang xác nhận được bao nhiêu publish | Điều tra khi NACK tăng hoặc ACK chậm |
| Confirm latency p50/p95/p99 | Tốc độ broker xác nhận publish | Kiểm tra node/queue replication/storage/network |
| Pending confirm count | Số attempts chưa confirm ở JVM | Đặt count window, không chờ vô hạn |
| Pending confirm bytes | Dung lượng payload/metadata outstanding | Đặt byte budget riêng |
| Ingress/bounded executor queue depth | Công việc chờ publish phía ứng dụng | Reject/backpressure hoặc durable outbox theo quota |
| `connection.blocked` events | Publisher bị resource alarm block | Đo memory/disk alarms, giảm đầu vào |
| Connection state `flow` | Broker điều tiết đường ingest | Đo internal bottleneck và throughput |
| Mandatory returns/`NO_ROUTE` | Publish không route tới queue nào | Điều tra exchange, binding, routing key |
| Publisher timeout/unknown attempts | Mất khả năng kết luận kết quả publish | Reconcile outbox, không retry mù |

Đây là **nhóm metric cần có**, không phải tuyên bố mọi tên đều có sẵn trong một exporter. Những tên tự đặt như `publisher.pending.bytes` hoặc `publisher.confirm.timeout` phải được ứng dụng ghi nhận có kiểm soát. Không dùng mỗi `eventId` làm label metric vì cardinality lớn.

### 12.2. Đo từ RabbitMQ queue và node

| Chỉ số | Điều nó trả lời | Giới hạn diễn giải |
|---|---|---|
| `messages_ready` | Bao nhiêu message đang chờ được giao? | Không cho biết producer buffer trong RAM |
| `messages_unacknowledged` | Broker còn chờ ACK của bao nhiêu deliveries? | Không trực tiếp cho biết bao nhiêu CPU threads thực đang chạy |
| Consumer count / capacity | Có đủ consumers và chúng có đủ năng lực nhận không? | Con số consumer cao không có nghĩa DB đủ capacity |
| Deliver/ack/redeliver/nack rates | Tốc độ giao, xử lý, giao lại | ACK có thể đến sau commit hoặc được gửi quá sớm nếu code sai |
| Queue depth/age | Backlog gây trễ SLA bao nhiêu? | Phải xét TTL/overflow và retry |
| Connection states (`running`, `flow`, `blocked`) | Broker đang điều tiết hoặc block đường gửi? | Không được đồng nhất `flow` và `blocked` |
| Memory/disk alarms | Có chạm ngưỡng tài nguyên bảo vệ không? | Alarm không nói consumer nào gây bottleneck |
| Node memory/disk, CPU, I/O, network | Hạ tầng đang bão hòa chỗ nào? | Tăng RAM không sửa được DB bottleneck |
| Quorum queue leaders/replicas | Có replication/majority/leader transition không? | Khác với delivery credit của consumer |

Một số công thức hữu ích (định tính):

```text
queue_backlog_growth_rate
    ≈ enqueue_rate - successful_dequeue_rate

publisher_window_utilization
    = publisher_pending_confirm_count / publisher_max_pending_count

consumer_prefetch_utilization
    = consumer_unacked_count / configured_consumer_prefetch_count
```

Các công thức chỉ là phép đo gần đúng trong điều kiện tương ứng: delivery ACK, reject, DLX, TTL, nhiều bindings và consumer cancellation có thể làm tốc độ thực tế khác phép trừ đơn giản. Nếu `prefetch=0`, **không** tính utilization bằng chia cho 0.

### 12.3. Ma trận triệu chứng thường gặp

| Quan sát | Giả thuyết ưu tiên | Hướng điều tra |
|---|---|---|
| `Ready` tăng, `Unacked` gần `C×P` | Consumers/downstream chậm, hết credit | Processing latency, DB pool, consumer ACK, prefetch, concurrency |
| `Ready` tăng, `Unacked=0` | Không có consumer hoặc consumer chưa subscribe/blocked do lỗi | Consumer count, queue/vhost, channel logs |
| `Ready` thấp, publisher connection `flow` | Broker đang điều tiết ingest/internal pipeline | Node I/O, queue type, network, confirm latency |
| `Ready` thấp, connection `blocked` | Memory/disk alarm có thể đến từ workload khác | Broker alarms toàn node/cluster, disk free, memory |
| `Unacked` cao nhưng CPU consumer thấp | Prefetch lớn, callback/DB blocked hoặc worker chờ | Thread dump, DB/API latency, GC, executor queue |
| Confirm latency p99 tăng, pending window đầy | Broker/storage/network chậm hoặc bị blocked | Publish rate, I/O, queue replication, alarms |
| Publisher heap tăng mà broker queue nhỏ | Bounded window/queue chưa đúng, futures/payload bị giữ | Heap profile, pending count/bytes, executor depth |
| Publisher confirm ACK nhưng business queue trống | Consumer đã ACK, TTL/overflow hoặc routing không như mong đợi | Mandatory returns, binding, AE, delivery/ack metrics |
| Nhiều redeliver sau scale-down | Delivery chưa ACK khi consumer đóng/crash | Graceful shutdown, idempotency, prefetch, ACK timing |
| Tăng prefetch không tăng throughput | Bottleneck không ở delivery pipeline | DB, thread concurrency, CPU, batch transaction |

### 12.4. Quy trình chẩn đoán trong một incident

Khi một service báo “RabbitMQ bị chậm”, đừng bắt đầu bằng tăng prefetch:

1. **Xác định luồng bị chậm:** publisher gọi publish/chờ confirm, queue đang giữ backlog, hay consumer xử lý business chậm?
2. **Đo Ready/Unacked:** nhiều Ready nhưng ít Unacked khác với Unacked đang sát prefetch.
3. **Kiểm tra connection state:** `flow` khác `blocked`; đối chiếu với memory/disk alarms trên broker.
4. **Đo confirm latency:** publisher window đã đầy? Còn bao nhiêu bytes pending?
5. **Đo consumer latency:** DB/API có chậm hơn? Worker có ACK sau commit và có retry loop không?
6. **Kiểm tra queue type/cluster:** quorum replication, leader, disk flush, network, vhost limits, TTL/overflow policies.
7. **Tính cân bằng tải dài hạn:** ingress có vượt năng lực xử lý bền vững không?
8. **Triển khai giảm tải có kiểm soát:** giới hạn nguồn, giảm batch, tăng downstream capacity nếu có căn cứ, quản lý backlog/outbox.

Một dashboard chỉ hiển thị `Ready` mà không có `Unacked`, confirm latency, queue age và resource alarms sẽ dễ dẫn tới kết luận sai.

## 13. Kiến trúc backpressure đầu-cuối cần những thành phần nào?

### 13.1. Tại publisher: bảo vệ RAM và kết quả chưa rõ

Một publisher tin cậy cần:

- **Publisher confirms** để biết broker chấp nhận publish; khi mất confirm, đánh dấu `UNKNOWN`.
- **`mandatory=true` + returns** để phát hiện message không đến queue nào; confirm ACK **có thể có** ngay cả khi unroutable.
- **Giới hạn số message và bytes in-flight**, không chỉ một `Executor` có 2 thread nhưng queue chứa hàng triệu `Runnable`.
- **Admission control** trước khi deserialize/giữ body lớn; nếu không còn credit, từ chối hoặc giảm tốc nguồn.
- **Transactional outbox** nếu business transaction đã commit và sự kiện không được phép mất khi publisher process crash.
- **Idempotent consumer** vì publisher retry sau mất confirm có thể tạo bản publish trùng.

Ví dụ pipeline:

```mermaid
flowchart TD
    API["Business API"] --> AUTH["Validate / tenant authorization"]
    AUTH --> TX["DB transaction + outbox event"]
    TX --> D["Bounded outbox dispatcher"]
    D --> C{"Còn in-flight count<br/>và byte budget?"}
    C -->|Không| PAUSE["Giảm tốc, chờ credit<br/>không buffer vô hạn RAM"]
    PAUSE --> C
    C -->|Có| PUB["RabbitMQ publisher"]
    PUB --> CONF{"Confirm + routing result"}
    CONF -->|ACK, có route| SENT["Mark broker accepted"]
    CONF -->|NACK/RETURN/UNKNOWN| ERR["Reconcile/retry có giới hạn"]
```

Một `connection.unblocked` không nên làm dispatcher đọc **toàn bộ outbox backlog** vào heap. Hãy resume tăng dần trong window đã đo.

### 13.2. Tại broker: queue limits và resource alarms không phải SLA

RabbitMQ có TTL, max length, max bytes, overflow behavior và policies để bảo vệ queue khỏi phát triển vô hạn. Nhưng chúng có **semantics kinh doanh**:

- `drop-head` có thể làm message cũ bị loại khi chạm giới hạn (dead-letter tùy cấu hình).
- `reject-publish` có thể từ chối publish khi queue đạt limit, ảnh hưởng publisher confirm/outcome.
- TTL có thể khiến message hết hạn trước khi được xử lý.
- Dead-letter đến DLQ còn phụ thuộc DLX/binding và chính sách, không phải cứ đặt `x-max-length` là mọi message được giữ an toàn.

Với workload quan trọng, quyết định overflow/drop/TTL là **quyết định sản phẩm và độ tin cậy**, không đơn thuần tuning. Không xóa backlog để chữa memory alarm nếu các message chưa có đường phục hồi hợp lệ.

### 13.3. Tại consumer: prefetch phù hợp và ACK sau commit

Consumer cần:

- Prefetch hữu hạn theo kích thước message, xử lý concurrency và memory budget.
- Business transaction/idempotency, **ACK sau commit**.
- Retry hữu hạn với backoff và dead-letter cho poison message; `basicNack(requeue=true)` liên tục có thể tạo **hot loop**.
- Theo dõi consumer acknowledgement timeout; nếu giữ Unacked quá lâu, broker có thể đóng channel và redeliver.
- Graceful shutdown để giảm số message phải redeliver khi deploy/scale-down.
- Tách incoming deliveries khỏi các executor queues **không giới hạn**; prefetch không tự kiểm soát mọi buffer downstream của ứng dụng.

### 13.4. Quorum queue và replication không xóa prefetch

Quorum queue dùng replication/leader/majority để tăng độ bền/HA khi đủ node, nhưng consumers vẫn cần kiểm soát delivery outstanding. Prefetch giúp giảm lượng message đang giữ ở client/consumer; flow control/resource alarms vẫn có thể xảy ra vì replication, disk I/O hoặc áp lực publisher.

Việc tăng prefetch **không tăng majority** của quorum, không chữa leader không khả dụng và không làm replica sync nhanh hơn. Một quorum queue có delivery limit/poison-message behavior theo phiên bản/policy; redelivery quá nhiều có thể dẫn đến dead-letter/drop tùy cấu hình. Cần kiểm tra loại queue và RabbitMQ version triển khai trước khi đặt các kỳ vọng.

### 13.5. RabbitMQ streams có flow-control semantics riêng

RabbitMQ **stream** là mô hình append-only log với offset/replay/retention, không phải queue xóa message ngay khi consumer ACK. Stream protocol có **credit-based consumption** và offset tracking theo API/consumer model; không nên giả định `basicQos(prefetch)` của classic/quorum AMQP 0-9-1 có y hệt semantics khi dùng stream-native client.

Nếu workload cần replay, dùng mô hình stream và credit/offset phù hợp; nhưng vẫn phải xác định business commit vs offset checkpoint để tránh duplicate effect. Một giá trị prefetch của listener classic/quorum không được coi là câu trả lời cho mọi loại queue.

### 13.6. Multi-tenant fairness và security

Một queue chung có nhiều tenant có thể được consumer với prefetch hữu hạn đọc an toàn về số delivery, nhưng **prefetch không cấp quota theo tenant**. Một tenant gửi phần lớn traffic có thể làm backlog ảnh hưởng tenant khác.

Điều tiết phù hợp có thể gồm:

- Rate limiting ở producer/API theo tenant; quỹ in-flight per tenant.
- Queue riêng theo nhóm SLA hoặc một số shard queues cố định.
- Fair scheduling/worker pools khi thật sự cần minimum share.
- Tenant context đã xác thực và idempotency key theo tenant, không tin JSON tự nhận tenant.
- Permissions theo vhost/queue/exchange và TLS/secret management.

Không dùng `x-priority` của consumer để “sửa” thiếu quota theo tenant: nó ưu tiên **consumer nào được nhận**, không tự phân phối fairness theo tenant ID của message.

## 14. Những lỗi thiết kế và suy luận cần tránh

| Nhận định/thiết kế sai | Hậu quả | Điều đúng |
|---|---|---|
| “Prefetch = 10 nên broker chỉ nhận tối đa 10 message.” | Queue Ready vẫn tăng, có thể đầy đĩa | Prefetch giới hạn **Unacked của consumer**, không trực tiếp giới hạn publish |
| “Prefetch = 0 nghĩa là tắt consumer.” | Consumer có thể nhận rất nhiều delivery | 0 nghĩa **không có giới hạn count** theo QoS |
| “Ba consumers trên một channel, prefetch 10 thì tổng tối đa là 10.” | Có thể giữ khoảng 30 Unacked | RabbitMQ thông thường áp dụng per-consumer khi `global=false` |
| “Prefetch 100 nghĩa là chạy song song 100 threads.” | RAM/Unacked tăng nhưng throughput không tăng | Prefetch là credit; concurrency là vấn đề khác |
| “Broker `flow` đồng nghĩa memory alarm.” | Chẩn đoán sai node/queue | Internal flow control có thể xuất hiện không cần resource alarm |
| “Thấy `flow` thì Java `BlockedListener` luôn chạy.” | Ứng dụng không nhận callback như mong đợi | `BlockedListener` phản ánh resource-based `connection.blocked`, không phải mọi `flow` state |
| “Broker `blocked` thì consumers chắc chắn dừng hẳn.” | Không tận dụng được drain backlog | Resource alarms chủ yếu bảo vệ đường publish; consumer-side có semantics riêng, nên tách connection khi cần |
| “Kết nối `unblocked` rồi cứ gửi bù mọi message trong RAM.” | Burst mới làm broker lại overload | Resume có hạn mức, đo confirm latency và queue age |
| “Queue max length đã bảo vệ heap producer.” | Publisher có thể OOM bởi executor/correlation futures | Bounded ingress và in-flight count/bytes ở **ứng dụng** |
| “Publisher confirm ACK chứng minh consumer đã ACK.” | Đánh dấu business hoàn tất sai | Publisher confirms và consumer ACK **độc lập** |
| “ACK ngay sau khi nhận giúp giải phóng credit an toàn.” | Crash trước commit gây mất công việc | ACK sau transaction hoặc handoff bền vững |
| “Nack requeue vô hạn sẽ tự hồi phục database.” | Hot retry loop gây thêm tải | Retry backoff/giới hạn, DLQ, circuit breaker |
| “Tăng prefetch để sửa disk alarm.” | Không giảm backlog dài hạn nếu consumer chậm | Tìm bottleneck thật, giảm ingress/scale downstream đúng chỗ |
| “Một `RabbitTemplate` có confirms thì không thể mất event.” | Có thể crash sau DB commit trước publish | Dùng transactional outbox với retries an toàn |
| “Consumer prefetch tự phân phối công bằng giữa tenant.” | Noisy neighbor vẫn chiếm queue | Rate limit/scheduler/queue isolation theo tenant |

### 14.1. Cẩn thận với cơ chế giới hạn vô tình làm mất dữ liệu

Trong overload, có người sửa queue bằng `x-message-ttl` rất ngắn hoặc `x-max-length` rất nhỏ. Điều đó có thể làm `Ready` giảm và alarm biến mất, nhưng **có thể vì message bị loại**, không phải do consumer đã xử lý.

Đối với event quan trọng, cần trả lời:

- Bản ghi bị loại có được dead-letter sang nơi lưu bền và có người theo dõi không?
- DLQ có dung lượng, retention và quyền truy cập phù hợp không?
- Publisher có nhận negative confirms/returns hoặc tín hiệu overload khác không?
- Có audit trail để biết event nào chưa hoàn tất nghiệp vụ không?
- Nếu retry sau timeout, consumer có idempotency để chống duplicate không?

**“Hệ thống hết backlog” không đồng nghĩa “hệ thống đã xử lý xong backlog”.** Đối chiếu thành công nghiệp vụ, ACK rate và trạng thái outbox/inbox trước khi kết luận.

### 14.2. Resource alarm không phải một công cụ autoscaling

Nếu memory/disk alarm phát liên tục, broker đang cố bảo vệ chính nó. Đừng xây autoscaling chỉ dựa vào `connection.blocked`; cũng đừng chờ đến khi alarm mới scale consumers. Hãy cảnh báo **queue age, backlog growth, consumer utilization, confirm latency và resource headroom** sớm hơn.

Nếu throughput producer duy trì vượt tổng năng lực xử lý, dù thêm 10 consumer với DB pool không đổi cũng không giải quyết được. Capacity cần được đánh giá xuyên suốt exchange/queue, RabbitMQ node/storage, Java listener, database, API ngoài và quota.

## 15. Checklist cấu hình và vận hành

### 15.1. Consumer

- [ ] `basic.qos(prefetch)` hoặc `listener.simple.prefetch` được đặt **tường minh**, hiểu 0 là không giới hạn.
- [ ] Biết `prefetch` theo **consumer** hay **channel/global** trong cách cấu hình đang dùng.
- [ ] Đếm **số consumer thực tế** (instances × concurrency), không chỉ số class `@RabbitListener`.
- [ ] ACK sau khi transaction nghiệp vụ hoàn tất; có idempotency khi redelivery.
- [ ] Có prefetch/heap budget dựa trên kích thước message thực tế.
- [ ] Có retry hữu hạn/backoff và DLX/DLQ phù hợp; không nack requeue nóng.
- [ ] Đã kiểm thử loss of connection và graceful shutdown với Unacked deliveries.

### 15.2. Publisher

- [ ] Dùng publisher confirms (và returns với mandatory khi cần) để phân loại outcomes.
- [ ] Giới hạn **pending confirm count và bytes**, không tạo executor queue vô hạn.
- [ ] `BlockedListener` cập nhật trạng thái nhanh; không sleep/publish/retry trong callback.
- [ ] Có timeout, trạng thái `UNKNOWN`, outbox/reconciliation khi confirm thất lạc.
- [ ] Khi broker báo blocked/flow hoặc confirm latency tăng, giảm ingress có kiểm soát.
- [ ] Không coi `basicPublish` trả về là broker đã nhận và consumer đã xử lý.
- [ ] Cân nhắc tách connection publisher/consumer nếu cần giảm tác động của resource blocking.

### 15.3. Broker và SLA

- [ ] Theo dõi `Ready`, `Unacked`, queue age, deliver/ACK rates theo workload.
- [ ] Theo dõi connection `flow`, `blocked`, memory/disk alarms **như các tín hiệu riêng**.
- [ ] Theo dõi CPU, I/O, disk free, network, queue leader/replicas/quorum health.
- [ ] Queue TTL, max length/bytes, overflow, DLX/DLQ được quyết định theo **độ quan trọng của message**.
- [ ] Đo consumer capacity và downstream DB/API, không giả định tăng prefetch sẽ tăng throughput.
- [ ] Có rate limits theo tenant/SLA và quy trình ứng phó overload không làm lộ dữ liệu nhạy cảm.
- [ ] Đã thực hành trên broker lab, không ép memory/disk alarm trên cluster chia sẻ.

## 16. Tự đánh giá qua các tình huống

### Câu 1 — Prefetch = 1, publisher gửi 10.000 message

Một consumer đặt `basicQos(1)` và ACK sau khi xử lý. Publisher có thể publish hơn một message trước khi consumer ACK message đầu không?

**Đáp án:** Có. Prefetch=1 chỉ giới hạn consumer đang giữ **một delivery Unacked**; các message khác có thể được broker nhận và để `Ready`, tùy resource capacity và queue policies.

### Câu 2 — Chuyển prefetch từ 10 sang 100

Hệ thống một consumer xử lý tuần tự một message trong 500 ms. Tăng prefetch 10 → 100 có chắc tăng business throughput 10 lần?

**Đáp án:** Không. Nếu bottleneck là một handler/DB operation tuần tự 500 ms, throughput vẫn gần 2 message/giây; prefetch lớn chỉ có thể tăng delivery buffered/Unacked và RAM. Phải đo concurrency và latency.

### Câu 3 — `flow` nhưng không memory alarm

Management UI báo connection publisher ở `flow`, còn `rabbitmq-diagnostics alarms` không báo memory/disk alarm. Có mâu thuẫn không?

**Đáp án:** Không. Internal flow control có thể làm chậm publisher mà **không** có resource alarm. Cần đo pipeline/storage/replication, confirm latency và queue/node metrics.

### Câu 4 — Không thấy BlockedListener callback

Broker hiển thị trạng thái `flow` nhưng Java client không nhận `handleBlocked`. Code chắc chắn sai?

**Đáp án:** Không. `BlockedListener` xử lý `connection.blocked` khi publisher connection bị **resource-based blocking**, không phải mọi nhịp internal flow control.

### Câu 5 — Bốn consumers, prefetch 20

Không có global channel limit; bốn consumers mỗi người prefetch 20. Tổng delivery chưa ACK của nhóm có thể lên bao nhiêu?

**Đáp án:** Khoảng **80** trong trường hợp thông thường, không phải 20. Nhưng số đó không có nghĩa có 80 threads xử lý song song.

### Câu 6 — `prefetch=0`

Trong RabbitMQ, cấu hình `basicQos(0)` có nghĩa broker sẽ không giao message nữa?

**Đáp án:** Không. Nó có nghĩa **không đặt giới hạn count** theo QoS. Đây có thể là cấu hình rủi ro đối với consumer chậm hoặc message lớn.

### Câu 7 — Queue Ready tăng, Unacked sát giới hạn

Hai consumers prefetch=5, mỗi consumer xử lý 1 msg/s, producer 100 msg/s. `Ready` tăng liên tục. Phải xử lý ở đâu?

**Đáp án:** Đầu vào vượt năng lực xử lý khoảng 98 msg/s, nên backlog tăng. Cần tăng năng lực xử lý thực/giảm ingress/đặt quota và backlog policy; **không phải** chỉ nâng prefetch để broker tự ngừng publish.

### Câu 8 — Broker blocked và consumer ACK

Memory alarm đang block publisher. Có nên tắt toàn bộ consumers để “giảm tải” ngay?

**Đáp án:** Không mặc định. Consumers có thể giúp **drain backlog** và giải phóng tài nguyên. Hãy kiểm tra sức khỏe downstream, backlog/Unacked và connection layout; một connection vừa publish vừa consume có thể chịu tác động, nên tách khi cần.

### Câu 9 — Thêm buffer trong JVM khi broker blocked

Một service xử lý `connection.blocked` bằng cách đẩy vô hạn các `Runnable` publish vào `LinkedBlockingQueue` mặc định. Hệ thống đã được bảo vệ chưa?

**Đáp án:** Chưa. Buffer vô hạn làm JVM có thể OOM. Cần bounded executor/input, payload limit, pending confirm window và durable outbox/quota.

### Câu 10 — Publisher confirm ACK khi consumer chậm

Publisher nhận ACK cho 500 message, nhưng consumer chỉ xử lý được 10 message. Có phải broker ACK sai?

**Đáp án:** Không. Publisher confirm không chờ consumer ACK. Nếu các message được route hợp lệ, chúng có thể ở `Ready` hoặc `Unacked`, và broker đã nhận trách nhiệm với publish theo semantics của queue.

### Câu 11 — Quorum queue chuyển leader

Một quorum queue mất leader tạm thời, confirm latency tăng. Tăng consumer prefetch từ 10 lên 100 có xử lý nguyên nhân không?

**Đáp án:** Không trực tiếp. Phải kiểm tra replica/majority/leader/network/disk, chứ không dùng consumer prefetch để sửa replication path.

### Câu 12 — Message lớn

Mỗi message 2 MiB, 20 consumers có prefetch=50. Tối đa theo số message có thể tương đương bao nhiêu payload chưa ACK nếu mọi delivery được giữ đầy đủ?

**Đáp án:** `20 × 50 = 1.000 deliveries`; payload lý thuyết tới khoảng **2.000 MiB (~1,95 GiB)**, chưa tính object overhead và client/network buffers. Phải đặt memory budget và prefetch phù hợp với kích thước thật.

### Bài tập tổng hợp

Một ứng dụng Spring Boot có 3 pods, mỗi pod tạo 4 consumers với prefetch=25. Publisher phát 2.000 message/giây, tổng consumer completion rate khoảng 700 message/giây. Sau 10 phút:

1. Ước lượng số delivery Unacked tối đa **theo prefetch** trong mô hình đơn giản.
2. Ước lượng backlog Ready tăng thêm nếu bỏ qua TTL/overflow và rate ổn định.
3. Tăng prefetch gấp đôi có giải quyết chênh lệch throughput bền vững không?
4. Các tín hiệu nào cho biết broker đang `flow` hoặc `blocked`?
5. Phía publisher cần làm gì để không giữ vô hạn dữ liệu trong RAM?

**Gợi ý đáp án:** (1) `3 × 4 × 25 = 300` Unacked tối đa theo giới hạn đơn giản; (2) `(2000−700) × 600 = 780.000` message tăng thêm trong 10 phút nếu không bị giới hạn/mất message; (3) không nếu downstream vẫn chỉ xử lý 700 msg/s; (4) connection state `flow`, `blocked`/BlockedListener và node memory/disk alarms cần phân biệt; (5) bounded pending count/bytes, admission control, durable outbox, timeout/reconcile và giảm tốc.

## 17. Tài liệu tham khảo và kết luận

Các tài liệu RabbitMQ/Spring AMQP chính thức nên được dùng để đối chiếu với **phiên bản triển khai thực tế**:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): khác biệt RabbitMQ so với channel QoS, prefetch theo consumer và global limit.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): internal flow control, trạng thái connection `flow` và điều tiết publisher.
- [RabbitMQ — Memory Alarms](https://www.rabbitmq.com/docs/memory): memory thresholds, resource alarms và publishing flow protection.
- [RabbitMQ — Disk Free Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit` và hành vi broker khi disk thấp.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connections, resource-based blocking và theo dõi kết nối.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK của consumer và publisher khác nhau như thế nào.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): retries, acknowledgements và lỗi mạng.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleRabbitListenerContainerFactory`, prefetch và acknowledgement modes.

**Tổng kết:** `consumer prefetch` là **credit của phía giao message**, giới hạn số delivery chưa ACK mỗi consumer; `broker flow control` là **áp lực ngược đối với đường publish** khi broker không kịp xử lý dữ liệu; còn memory/disk alarms có thể **block publisher connections** để bảo vệ tài nguyên. `flow` và `blocked` không phải cùng một trạng thái, và `connection.blocked` callback không thay thế việc theo dõi internal flow.

Một hệ thống RabbitMQ dùng Java/Spring AMQP chịu tải tốt cần **prefetch và ACK đúng ở consumer**, **bounded in-flight + confirms/returns ở publisher**, **giới hạn backlog/TTL/DLX phù hợp ở broker**, cùng **outbox, idempotency, bảo mật và quan sát node/cluster**. Chỉ tăng prefetch hoặc chỉ chờ broker tự flow-control không giải quyết được khi nhu cầu đầu vào vượt năng lực xử lý lâu dài.
